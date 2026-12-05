# Thứ tự đóng và suppressed exceptions khi xảy ra nhiều lỗi

## Mục tiêu

Khi một thao tác sử dụng nhiều tài nguyên, lỗi có thể xảy ra ở phần xử lý chính và đồng thời ở bước thu hồi tài nguyên. Ví dụ, chương trình đọc dữ liệu từ một file, ghi kết quả ra một file khác rồi đóng cả hai. Việc đọc có thể thất bại, trong khi thao tác đóng writer hoặc reader cũng phát sinh lỗi. Nếu chỉ giữ lại một exception, thông tin về các lỗi còn lại có thể biến mất và việc điều tra sự cố trở nên khó khăn.

Trong module quản lý tài nguyên runtime, các API cleanup cần bảo đảm file, stream, socket, connection, buffer và tài nguyên native được thu hồi theo đúng thứ tự, kể cả khi nhiều thao tác đóng cùng thất bại. Bài học này giúp người học:

- Hiểu thứ tự khởi tạo và thứ tự đóng của nhiều resource trong try-with-resources.
- Phân biệt exception chính với suppressed exceptions.
- Đọc và ghi nhận lỗi cleanup bằng Throwable.getSuppressed().
- Xử lý trường hợp khởi tạo resource thất bại hoặc nhiều thao tác close() cùng phát sinh lỗi.
- Thiết kế AutoCloseable và code cleanup để không che mất nguyên nhân lỗi ban đầu.

## 1. Vì sao thứ tự đóng quan trọng?

Một tài nguyên thường phụ thuộc vào tài nguyên khác. Reader có thể bọc một InputStream; BufferedWriter có thể bọc một OutputStream; Statement và ResultSet được sử dụng thông qua Connection. Nếu tài nguyên nền bị đóng trước wrapper hoặc tài nguyên con, thao tác cleanup có thể thất bại hoặc không còn thực hiện được đúng cách.

Nguyên tắc là **đóng tài nguyên theo thứ tự ngược với thứ tự tạo**. Tài nguyên được tạo sau thường phụ thuộc vào tài nguyên được tạo trước, vì vậy cần kết thúc tài nguyên con trước rồi mới kết thúc tài nguyên nền.

Ví dụ:

~~~text
Tạo:
InputStream
  -> InputStreamReader
       -> BufferedReader

Đóng:
BufferedReader
  -> InputStreamReader
       -> InputStream
~~~

Đóng wrapper trước giúp wrapper có cơ hội flush hoặc hoàn tất công việc cần thiết trước khi stream nền ngừng hoạt động. Một số wrapper tự đóng tài nguyên nền khi close(); cần hiểu hợp đồng của từng API để tránh đóng lặp không cần thiết.

Thứ tự đóng cũng quan trọng với các tài nguyên ngoài JVM:

- Hoàn tất ResultSet và Statement trước khi trả Connection về pool.
- Dừng task đang sử dụng buffer trước khi trả buffer về pool.
- Đóng socket hoặc channel trước khi giải phóng thành phần quản lý phụ thuộc vào nó.
- Dừng executor và chờ task kết thúc trước khi đóng client hoặc pool mà các task đang sử dụng.

## 2. Thứ tự đóng trong try-with-resources

Java hỗ trợ try-with-resources từ Java 7. Resource được khai báo trong phần đầu của câu lệnh try phải triển khai **AutoCloseable**. Khi luồng điều khiển rời khỏi block, Java tự gọi close() cho các resource đã khởi tạo thành công.

Các resource được khởi tạo từ trái sang phải và đóng từ phải sang trái:

~~~java
try (Resource first = openFirst();
     Resource second = openSecond();
     Resource third = openThird()) {
    process(first, second, third);
}
~~~

Trình tự là:

1. Gọi openFirst() và gán resource first.
2. Gọi openSecond() và gán resource second.
3. Gọi openThird() và gán resource third.
4. Chạy phần thân try.
5. Đóng third, sau đó second, cuối cùng first.

Java vẫn cố gắng đóng các resource còn lại nếu một lần close() phát sinh exception. Một lỗi đóng không làm cho các bước đóng trước đó bị bỏ qua.

### Resource khởi tạo không thành công

Nếu khởi tạo resource thứ ba thất bại, phần thân try không chạy. Các resource đã khởi tạo thành công trước đó vẫn được đóng theo thứ tự ngược: second rồi first. Exception từ quá trình khởi tạo thứ ba là exception chính; các exception phát sinh khi đóng second hoặc first được gắn vào exception chính dưới dạng suppressed exceptions.

Resource mà quá trình khởi tạo thất bại chưa được gán thành công vào biến resource của câu lệnh try nên try-with-resources không thể gọi close() trên nó. Nếu constructor hoặc factory đã cấp phát một phần tài nguyên rồi mới thất bại, chính constructor/factory phải tự giải phóng phần tài nguyên đã cấp phát trước khi ném exception.

### Resource có giá trị null

Nếu biểu thức resource trả về null, try-with-resources bỏ qua thao tác close() cho resource đó. Điều này giúp xử lý một số API có thể trả về null, nhưng không nên dùng null để thay thế hợp đồng ownership rõ ràng.

## 3. Exception chính và suppressed exceptions

**Exception chính (primary exception)** là lỗi được giữ làm kết quả thất bại chính của câu lệnh try-with-resources. **Suppressed exception** là lỗi bổ sung xảy ra trong quá trình đóng resource khi đã có một exception chính, hoặc khi một lần đóng resource trước đó đã thất bại.

Có ba trường hợp cần phân biệt.

### Trường hợp A: phần thân try thất bại và close() cũng thất bại

Nếu phần thân try ném exception, exception đó được giữ làm exception chính. Các lỗi từ close() được thêm vào danh sách suppressed theo thứ tự các lần đóng xảy ra.

Với hai resource first và second:

~~~text
Phần thân try: ném WorkException
Đóng second: ném CloseSecondException
Đóng first: ném CloseFirstException

Exception chính: WorkException
Suppressed:
  1. CloseSecondException
  2. CloseFirstException
~~~

Lỗi nghiệp vụ hoặc lỗi xử lý ban đầu vẫn là nguyên nhân chính để người gọi xử lý. Các lỗi cleanup được giữ lại để điều tra vì sao tài nguyên không đóng bình thường.

### Trường hợp B: phần thân try thành công nhưng close() thất bại

Nếu phần thân try hoàn tất bình thường, exception từ lần close() đầu tiên thất bại trở thành exception chính. Các lỗi từ những lần close() tiếp theo được thêm vào exception chính dưới dạng suppressed.

Với hai resource:

~~~text
Phần thân try: hoàn tất bình thường
Đóng second: ném CloseSecondException
Đóng first: ném CloseFirstException

Exception chính: CloseSecondException
Suppressed:
  1. CloseFirstException
~~~

Điều này có nghĩa một phương thức định trả về kết quả vẫn có thể kết thúc bằng exception nếu việc đóng resource thất bại. Java phải báo lỗi cleanup thay vì âm thầm coi thao tác hoàn tất thành công.

### Trường hợp C: khởi tạo resource thất bại

Nếu biểu thức khởi tạo resource tiếp theo ném exception, exception khởi tạo là exception chính. Những resource đã khởi tạo trước đó được đóng và mọi lỗi đóng được thêm vào exception chính.

~~~text
Khởi tạo first: thành công
Khởi tạo second: ném OpenSecondException
Đóng first: ném CloseFirstException

Exception chính: OpenSecondException
Suppressed:
  1. CloseFirstException
~~~

Đây là lý do constructor/factory của resource cần tự xử lý phần cấp phát dở dang của chính nó. try-with-resources chỉ quản lý các resource đã được khởi tạo thành công và đưa vào phạm vi quản lý.

## 4. Ví dụ quan sát thứ tự đóng và suppressed exceptions

Ví dụ sau tạo hai resource. Phần thân try ném IOException, và cả hai thao tác close() cũng ném IOException để có thể quan sát đầy đủ thứ tự:

~~~java
import java.io.IOException;

public class SuppressedDemo {
    static class DemoResource implements AutoCloseable {
        private final String name;

        DemoResource(String name) {
            this.name = name;
        }

        @Override
        public void close() throws IOException {
            System.out.println("close " + name);
            throw new IOException("close failed: " + name);
        }
    }

    public static void main(String[] args) {
        try (DemoResource first = new DemoResource("first");
             DemoResource second = new DemoResource("second")) {
            throw new IOException("work failed");
        } catch (IOException primary) {
            System.out.println("primary: " + primary.getMessage());

            for (Throwable secondary : primary.getSuppressed()) {
                System.out.println(
                    "suppressed: " + secondary.getMessage()
                );
            }
        }
    }
}
~~~

Kết quả dự kiến:

~~~text
close second
close first
primary: work failed
suppressed: close failed: second
suppressed: close failed: first
~~~

Kết quả cho thấy:

- second được đóng trước first.
- Exception từ phần thân try vẫn là exception chính.
- Hai lỗi đóng được lưu theo đúng thứ tự xảy ra trong mảng suppressed.

Không nên chỉ ghi log thông báo của exception chính rồi bỏ qua danh sách suppressed. Một lỗi đóng file, socket hoặc connection có thể là manh mối quan trọng để phát hiện tài nguyên bị hỏng, trạng thái pool không nhất quán hoặc lỗi I/O thứ cấp.

## 5. Đọc suppressed exceptions bằng API

Mọi đối tượng Throwable cung cấp phương thức **getSuppressed()**:

~~~java
try {
    runOperation();
} catch (Exception primary) {
    System.err.println("Primary failure: " + primary);

    for (Throwable suppressed : primary.getSuppressed()) {
        System.err.println("Cleanup failure: " + suppressed);
    }

    throw primary;
}
~~~

getSuppressed() trả về một mảng Throwable chứa các exception đã bị suppress trên chính đối tượng được gọi. Mảng này không bao gồm cause của exception. Cause và suppressed là hai quan hệ khác nhau:

| Quan hệ | Ý nghĩa | API |
| --- | --- | --- |
| Cause | Một lỗi được dùng để giải thích nguyên nhân của lỗi khác | getCause() |
| Suppressed | Lỗi bổ sung xảy ra trong khi xử lý hoặc thu hồi tài nguyên | getSuppressed() |

Một exception có thể vừa có cause vừa có suppressed exceptions. Ví dụ, một tầng dịch vụ có thể bọc IOException thành ServiceException, trong khi IOException ban đầu vẫn giữ các lỗi đóng resource trong danh sách suppressed của nó.

### Đọc stack trace

Khi gọi printStackTrace() hoặc dùng logger ghi toàn bộ Throwable, Java thường hiển thị các lỗi suppressed với nhãn **Suppressed:** bên dưới stack trace của exception chứa chúng.

~~~java
try {
    runOperation();
} catch (Exception error) {
    error.printStackTrace();
}
~~~

Khi ghi log, truyền chính đối tượng Throwable cho logger thay vì chỉ truyền error.getMessage(). Ghi mỗi thông báo có thể làm mất stack trace, cause và suppressed exceptions. Hãy kiểm tra định dạng của logging framework để bảo đảm nó in toàn bộ cây exception.

### Suppressed không phải danh sách cause

Không dùng getCause() để tìm lỗi đóng resource. Trong ví dụ phần thân try thất bại, getCause() có thể trả về null nếu exception gốc không có cause, trong khi getSuppressed() chứa các lỗi close(). Ngược lại, một exception được bọc bởi tầng khác có thể xuất hiện ở chuỗi cause và có suppressed riêng trên từng nút.

Khi điều tra, hãy duyệt cả cause chain và suppressed exceptions ở từng throwable nếu cần tái dựng đầy đủ chuỗi lỗi.

## 6. Điều gì xảy ra khi nhiều close() cùng thất bại?

Giả sử phần thân try hoàn tất bình thường và có ba resource được khai báo theo thứ tự first, second, third. Java đóng third trước:

- Nếu third.close() thất bại, exception của third trở thành exception chính tạm thời.
- Java tiếp tục gọi second.close(). Nếu thao tác này thất bại, lỗi của second được thêm vào suppressed của lỗi third.
- Java tiếp tục gọi first.close(). Nếu thao tác này thất bại, lỗi của first cũng được thêm vào suppressed.

Nếu phần thân try đã ném exception, exception của phần thân tiếp tục là exception chính; cả ba lỗi đóng được thêm vào suppressed theo thứ tự third, second, first.

Điều này bảo đảm việc thu hồi các resource còn lại vẫn được thử thực hiện. Tuy nhiên, chương trình không thể bảo đảm tài nguyên đã được giải phóng thành công nếu chính close() thất bại. Cần ghi nhận lỗi và có phương án vận hành phù hợp, chẳng hạn loại connection lỗi khỏi pool hoặc đánh dấu client không còn khả dụng theo hợp đồng của thư viện.

### Kiểm tra toàn bộ danh sách lỗi

Một cách kiểm tra tổng quát là duyệt danh sách suppressed:

~~~java
static void logCleanupFailures(Throwable primary) {
    for (Throwable cleanupFailure : primary.getSuppressed()) {
        System.err.println(
            "Resource cleanup failed: " + cleanupFailure
        );
    }
}
~~~

Nếu suppressed exception tự có cause hoặc suppressed riêng, cần duyệt sâu khi điều tra sự cố phức tạp. Không giả định danh sách chỉ có một phần tử.

## 7. Thiết kế AutoCloseable an toàn

Một lớp triển khai AutoCloseable cần định nghĩa rõ điều gì xảy ra khi close() được gọi. Các nguyên tắc sau giúp cleanup có thể dự đoán:

1. **Giải phóng theo thứ tự phụ thuộc**: đóng thành phần con trước thành phần nền.
2. **Đặt trạng thái đóng rõ ràng**: sau khi đóng thành công, đối tượng không tiếp tục cấp phát hoặc sử dụng tài nguyên.
3. **Xử lý gọi close nhiều lần**: nếu hợp đồng cho phép, close nên idempotent để lần gọi sau không làm hỏng trạng thái.
4. **Không bỏ qua lỗi cleanup**: nếu giải phóng thất bại, ném exception phù hợp để bên gọi ghi nhận.
5. **Xử lý cấp phát dở dang**: constructor hoặc factory phải giải phóng phần tài nguyên đã tạo nếu quá trình khởi tạo thất bại trước khi trả đối tượng.
6. **Tránh giữ tham chiếu ngoài scope**: sau khi close, không để callback hoặc task tiếp tục sử dụng tài nguyên đã thu hồi.

Ví dụ một wrapper quản lý hai resource con:

~~~java
public class CombinedResource implements AutoCloseable {
    private final AutoCloseable first;
    private final AutoCloseable second;
    private boolean closed;

    public CombinedResource(
            AutoCloseable first,
            AutoCloseable second) {
        this.first = first;
        this.second = second;
    }

    @Override
    public void close() throws Exception {
        if (closed) {
            return;
        }
        closed = true;

        Throwable failure = closeAndCollect(second, null);
        failure = closeAndCollect(first, failure);

        if (failure instanceof Exception) {
            throw (Exception) failure;
        }
        if (failure instanceof Error) {
            throw (Error) failure;
        }
        if (failure != null) {
            throw new AssertionError(failure);
        }
    }

    private static Throwable closeAndCollect(
            AutoCloseable resource,
            Throwable failure) {
        try {
            resource.close();
        } catch (Throwable closeFailure) {
            if (failure == null) {
                return closeFailure;
            }
            if (failure != closeFailure) {
                failure.addSuppressed(closeFailure);
            }
        }
        return failure;
    }
}
~~~

Đây là ví dụ minh họa việc một wrapper tự đóng nhiều resource con. Nó giữ lỗi đóng đầu tiên làm exception chính và gắn lỗi đóng tiếp theo bằng addSuppressed(). Cờ closed được đặt trước khi gọi resource con để ngăn một lần đóng lặp hoặc gọi lại do reentrant; vì vậy ví dụ này chọn chính sách thử đóng mỗi resource một lần. Nếu close thất bại, trạng thái bên trong resource có thể chưa xác định và wrapper không tự retry. Một lớp production có thể cần theo dõi trạng thái từng resource và quy định rõ cách phục hồi. Ví dụ cũng giả định close() được điều phối tuần tự; nếu nhiều thread có thể gọi close đồng thời, cần đồng bộ hóa trạng thái. Không nên tự viết cơ chế này nếu có thể dùng try-with-resources trực tiếp.

### addSuppressed() và các giới hạn

Throwable cung cấp **addSuppressed(Throwable)** để thêm một lỗi bổ sung vào throwable chính. Phương thức này được dùng trong cơ chế try-with-resources và có thể hữu ích khi tự điều phối cleanup.

Một số điều cần lưu ý:

- Không được truyền null.
- Không được suppress chính throwable đó vào chính nó; thao tác này gây IllegalArgumentException.
- Throwable có thể được tạo với suppression bị tắt; khi đó các suppressed exception không được lưu như thông thường.
- Không nên sửa danh sách suppressed tùy tiện ở nhiều tầng vì sẽ làm khó việc xác định nơi phát sinh lỗi.

Với phần lớn ứng dụng, hãy để try-with-resources quản lý quan hệ primary/suppressed. Chỉ dùng addSuppressed() trong code quản lý vòng đời tùy chỉnh khi thực sự cần điều phối nhiều tài nguyên trong cùng một phương thức.

## 8. So sánh try-with-resources với try/finally

Một finally block thông thường có thể làm mất exception ban đầu nếu chính cleanup ném exception:

~~~java
Resource resource = openResource();
try {
    performWork(resource);
} finally {
    resource.close();
}
~~~

Nếu performWork() ném WorkException rồi close() ném CloseException, exception từ finally có thể trở thành lỗi được truyền ra ngoài, che khuất WorkException. Điều này làm mất thông tin về nguyên nhân khiến công việc thất bại.

Với try-with-resources:

~~~java
try (Resource resource = openResource()) {
    performWork(resource);
}
~~~

WorkException được giữ làm exception chính và CloseException được ghi nhận trong getSuppressed(). Đây là lý do nên ưu tiên try-with-resources cho tài nguyên triển khai AutoCloseable.

Nếu bắt buộc dùng finally để quản lý tài nguyên không hỗ trợ AutoCloseable, cần lưu exception chính, thử cleanup và gắn lỗi cleanup vào exception chính bằng addSuppressed(). Nếu không có lỗi chính, lỗi cleanup cần được ném ra. Cách làm thủ công phải xử lý cả trường hợp lỗi là Error và bảo đảm không suppress một throwable vào chính nó.

### Vị trí của catch

Vị trí catch ảnh hưởng đến việc exception nào được xem là exception chính:

~~~java
try (Resource resource = openResource()) {
    performWork(resource);
} catch (Exception error) {
    handleFailure(error);
}
~~~

catch bên ngoài chỉ chạy sau khi các resource đã được đóng. Vì vậy error có thể là exception từ phần thân try kèm suppressed exceptions từ close(), hoặc là exception cleanup nếu phần thân đã hoàn tất bình thường.

Nếu bắt và bỏ qua exception bên trong phần thân try, câu lệnh try-with-resources có thể được xem là hoàn tất bình thường. Khi đó lỗi close() có thể trở thành exception chính. Chỉ bắt exception khi thực sự có thể xử lý; nếu cần báo thất bại cho caller, hãy rethrow hoặc chuyển lỗi theo hợp đồng của phương thức.

## 9. Áp dụng vào file, socket và connection pool

### File và stream

Một thao tác copy file thường có stream đầu vào và đầu ra. Nếu khai báo input trước output, output được đóng trước input. Điều này phù hợp vì dữ liệu cần được ghi và flush trước khi đóng nguồn đọc.

~~~java
try (java.io.InputStream input = Files.newInputStream(source);
     java.io.OutputStream output = Files.newOutputStream(target)) {
    byte[] buffer = new byte[8192];
    int count;
    while ((count = input.read(buffer)) != -1) {
        output.write(buffer, 0, count);
    }
}
~~~

Nếu phần copy thất bại và cả hai lần close() cũng lỗi, exception copy là primary; lỗi đóng output rồi input nằm trong suppressed. Nếu copy thành công nhưng output close thất bại, lỗi đóng output là primary và lỗi đóng input được suppress.

### Socket và stream socket

Socket sở hữu các stream đầu vào/đầu ra của nó. Đóng socket sẽ đóng các stream liên quan. Nếu code khai báo cả socket lẫn stream lấy từ socket trong cùng try-with-resources, cần hiểu việc đóng wrapper có thể đóng socket trước khi resource socket được xử lý. Thông thường, chỉ cần quản lý socket ở một scope và dùng các stream trong scope đó; để socket chịu trách nhiệm đóng các stream.

~~~java
try (java.net.Socket socket = new java.net.Socket(host, port)) {
    java.io.InputStream input = socket.getInputStream();
    java.io.OutputStream output = socket.getOutputStream();
    exchange(input, output);
}
~~~

### JDBC và connection pool

Khi dùng JDBC, ResultSet và Statement thường được tạo từ Connection. Có thể lồng try-with-resources để biểu đạt quan hệ phụ thuộc:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement("select id from account");
     ResultSet resultSet = statement.executeQuery()) {
    while (resultSet.next()) {
        processAccount(resultSet.getLong("id"));
    }
}
~~~

Thứ tự đóng là ResultSet, PreparedStatement rồi Connection. Nếu Connection đến từ pool, close() của wrapper Connection thường trả connection về pool. Không gọi close() trên DataSource hoặc pool trong scope của một request.

Nếu ResultSet.close() lỗi, Java vẫn thử đóng statement và connection. Khi phần thân không có lỗi, lỗi đóng ResultSet là primary; lỗi đóng statement và connection được suppress theo thứ tự xảy ra. Nếu phần đọc dữ liệu đã thất bại, lỗi đọc vẫn là primary và mọi lỗi đóng trở thành suppressed.

## 10. Quy trình điều tra lỗi cleanup

Khi log có suppressed exceptions hoặc ứng dụng báo lỗi đóng tài nguyên, thực hiện theo trình tự:

1. **Tìm exception chính**: xác định lỗi từ phần xử lý, khởi tạo hay cleanup.
2. **Đọc suppressed**: lấy toàn bộ kết quả từ getSuppressed(), không chỉ phần tử đầu tiên.
3. **Đối chiếu thứ tự đóng**: dùng thứ tự khai báo resource để xác định lần close() nào phát sinh từng lỗi.
4. **Kiểm tra phụ thuộc**: xác nhận resource con có được đóng trước resource nền hay không.
5. **Kiểm tra trạng thái sau lỗi**: xác định file descriptor, socket, connection hoặc buffer có còn bị giữ không.
6. **Khắc phục theo loại tài nguyên**: loại connection hỏng khỏi pool, đóng client theo lifecycle hoặc sửa wrapper cleanup.
7. **Giữ lại đầy đủ bằng chứng**: log Throwable đầy đủ, bao gồm stack trace, cause và suppressed.

Không nên tự động retry mọi close() thất bại. Một số thao tác đóng không idempotent hoặc trạng thái sau lỗi không xác định. Hãy theo hợp đồng của API và chính sách phục hồi của thư viện.

## 11. Checklist kiểm tra

- [ ] Resource được khai báo theo thứ tự thể hiện quan hệ phụ thuộc.
- [ ] Đã xác nhận thứ tự đóng ngược với thứ tự khai báo.
- [ ] Mọi resource khởi tạo thành công đều được đóng kể cả khi resource tiếp theo khởi tạo thất bại.
- [ ] Exception từ phần thân try được giữ làm primary khi close() cũng thất bại.
- [ ] Các lỗi đóng bổ sung được đọc bằng getSuppressed().
- [ ] Logger ghi toàn bộ Throwable thay vì chỉ ghi message.
- [ ] Code không nhầm suppressed exceptions với cause.
- [ ] Wrapper AutoCloseable đóng resource con đúng thứ tự và không bỏ qua lỗi.
- [ ] Constructor/factory tự cleanup nếu cấp phát dở dang rồi thất bại.
- [ ] Không retry close() khi chưa hiểu hợp đồng và trạng thái tài nguyên.

Khi hiểu thứ tự đóng và suppressed exceptions, người phát triển có thể vừa bảo đảm các resource còn lại vẫn được thu hồi, vừa giữ được nguyên nhân lỗi ban đầu và toàn bộ lỗi cleanup liên quan. Điều này giúp việc xử lý sự cố tài nguyên trong ứng dụng Java chính xác và có thể kiểm chứng hơn.
