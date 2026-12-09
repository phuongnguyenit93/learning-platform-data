# Đánh giá vai trò của truy cập tệp bất đồng bộ

Khi ứng dụng cần đọc hoặc ghi tệp, cách đơn giản nhất là gọi thao tác đồng bộ: luồng hiện tại chờ cho đến khi thao tác hoàn tất rồi mới tiếp tục. Cách này dễ hiểu và phù hợp với nhiều tác vụ lưu trữ. Tuy nhiên, nếu ứng dụng phải xử lý nhiều yêu cầu I/O hoặc cần giữ luồng giao diện và luồng phục vụ luôn phản hồi, việc chờ I/O có thể làm giảm khả năng đáp ứng.

Java NIO cung cấp **AsynchronousFileChannel** để thực hiện đọc và ghi tệp bất đồng bộ tại các vị trí byte cụ thể. Ứng dụng gửi yêu cầu I/O rồi nhận kết quả sau qua **Future** hoặc **CompletionHandler**. Cách tiếp cận này có thể giúp chồng lấp thời gian chờ I/O với công việc khác, nhưng cũng làm tăng độ phức tạp về điều phối, vòng đời tài nguyên, đồng bộ dữ liệu và xử lý lỗi.

Các ví dụ dùng API có trong Java 11 trở lên, bao gồm **Path.of** và **Set.of**.

Bài học thuộc phạm vi **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ bền vững bằng tệp trong Java qua **Path**, **Files**, định dạng bản ghi và tổ chức thư mục. Truy cập bất đồng bộ là một công cụ để cải thiện khả năng đáp ứng và xử lý nhiều thao tác I/O; nó không tự động làm dữ liệu an toàn hơn, không thay thế khóa và không bảo đảm dữ liệu đã bền vững sau sự cố.

## 1. Truy cập đồng bộ và bất đồng bộ khác nhau ở đâu?

Với truy cập đồng bộ, luồng gọi chờ thao tác hoàn tất. Ví dụ, **Files.readAllBytes** trả về sau khi dữ liệu đã được đọc hoặc phát sinh lỗi. Nếu thiết bị lưu trữ mất nhiều thời gian, luồng gọi phải chờ trong khoảng thời gian đó.

Với truy cập bất đồng bộ, ứng dụng gửi yêu cầu rồi nhận kết quả thông qua một cơ chế hoàn tất. Luồng gọi có thể tiếp tục công việc khác trong khi thao tác đang chờ. Khi kết quả sẵn sàng, Java cung cấp giá trị hoặc gọi callback.

| Tiêu chí | Truy cập đồng bộ | Truy cập bất đồng bộ |
|---|---|---|
| Luồng gọi | Chờ thao tác hoàn tất | Có thể tiếp tục công việc khác |
| Cách nhận kết quả | Giá trị trả về hoặc ngoại lệ | Future hoặc CompletionHandler |
| Điều phối | Thường đơn giản | Cần quản lý callback, trạng thái và lỗi |
| Khả năng xử lý nhiều yêu cầu | Có thể cần nhiều luồng chờ I/O | Có thể giữ nhiều thao tác đang chờ cùng lúc |
| Độ phức tạp | Thường thấp hơn | Cao hơn, nhất là khi thao tác phụ thuộc nhau |
| Tính bền vững | Phụ thuộc cách ghi và đồng bộ | Vẫn phụ thuộc cách ghi và đồng bộ |
| Trường hợp phù hợp | Tệp nhỏ, tác vụ tuần tự, mã đơn giản | Nhiều I/O đồng thời, tải cao hoặc yêu cầu phản hồi nhanh |

Điểm khác biệt chính là **cách ứng dụng chờ và nhận kết quả**. Bất đồng bộ không có nghĩa thiết bị luôn đọc hoặc ghi song song thật sự. Provider có thể dùng cơ chế I/O của hệ điều hành, một nhóm luồng nội bộ hoặc executor để thực hiện thao tác.

## 2. Truy cập theo vị trí byte

**AsynchronousFileChannel** đọc và ghi tại vị trí byte do ứng dụng cung cấp. Vị trí được truyền vào từng thao tác, thay vì dựa vào một con trỏ vị trí dùng chung như khi đọc tuần tự.

Ví dụ, một tệp chứa các bản ghi có kích thước cố định:

~~~text
Tệp dữ liệu
+----------------+----------------+----------------+
| Bản ghi 0      | Bản ghi 1      | Bản ghi 2      |
| byte 0..127    | byte 128..255  | byte 256..383  |
+----------------+----------------+----------------+
       ^                ^                ^
       |                |                |
    offset 0         offset 128       offset 256
~~~

Nếu mỗi bản ghi dài 128 byte, vị trí của bản ghi thứ n có thể tính bằng:

\[
offset(n) = headerSize + n \times recordSize
\]

Trong Java, nên dùng phép toán kiểm tra tràn số khi tính offset:

~~~java
static long recordOffset(long headerSize, long recordSize, long index) {
    if (headerSize < 0 || recordSize <= 0 || index < 0) {
        throw new IllegalArgumentException("Tham số vị trí không hợp lệ");
    }
    return Math.addExact(headerSize, Math.multiplyExact(recordSize, index));
}
~~~

Vị trí truyền vào **AsynchronousFileChannel.read** hoặc **write** là vị trí byte, không phải chỉ số ký tự. Với văn bản UTF-8, một ký tự có thể chiếm nhiều byte. Không được tính offset bằng số ký tự Java nếu định dạng tệp được đánh địa chỉ theo byte.

Truy cập theo vị trí hữu ích khi cần đọc một bản ghi độc lập mà không phải đọc toàn bộ tệp, hoặc khi nhiều yêu cầu có thể đọc các vùng khác nhau. Nó cũng giúp định nghĩa định dạng tệp có header, bảng chỉ mục và vùng dữ liệu.

## 3. AsynchronousFileChannel cung cấp những gì?

**AsynchronousFileChannel** là API trong gói **java.nio.channels** dành cho đọc và ghi tệp bất đồng bộ. Những thao tác chính gồm:

- **read(ByteBuffer, long):** gửi yêu cầu đọc vào buffer tại offset đã cho và nhận về Future.
- **read(ByteBuffer, long, attachment, CompletionHandler):** gửi yêu cầu đọc và nhận kết quả qua callback.
- **write(ByteBuffer, long):** gửi yêu cầu ghi tại offset và nhận về Future.
- **write(ByteBuffer, long, attachment, CompletionHandler):** gửi yêu cầu ghi và nhận kết quả qua callback.
- **force(boolean):** yêu cầu đồng bộ các cập nhật của tệp; đây là thao tác đồng bộ, không phải một yêu cầu I/O bất đồng bộ.
- **close():** đóng channel và giải phóng tài nguyên.

API cho phép có nhiều thao tác đọc hoặc ghi đang chờ trên cùng channel. Mỗi thao tác có offset riêng, vì vậy ứng dụng có thể điều phối các vùng dữ liệu độc lập.

Một số thao tác có thể được triển khai khác nhau tùy hệ điều hành và FileSystem provider. Không nên suy luận rằng mọi lời gọi đều được chuyển trực tiếp thành I/O bất đồng bộ ở cấp thiết bị.

## 4. Mở channel và quản lý ExecutorService

Có thể mở **AsynchronousFileChannel** với một **ExecutorService** do ứng dụng quản lý. Executor là nơi provider có thể dùng để thực hiện hoặc điều phối các thao tác và callback.

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.nio.channels.AsynchronousFileChannel;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

Path file = Path.of("data", "records", "users.dat")
                .toAbsolutePath()
                .normalize();

ExecutorService ioExecutor = Executors.newFixedThreadPool(4);

try (AsynchronousFileChannel channel = AsynchronousFileChannel.open(
        file,
        Set.of(StandardOpenOption.READ),
        ioExecutor)) {
    // Gửi các thao tác đọc bất đồng bộ tại đây.
} finally {
    ioExecutor.shutdown();
}
~~~

Đoạn mã minh họa cách mở channel để đọc. Tệp phải tồn tại và tài khoản chạy ứng dụng phải có quyền đọc. Nếu cần ghi, mở channel với các tùy chọn như **WRITE** và **CREATE** theo chính sách dữ liệu.

Một số nguyên tắc về executor:

- Chọn số luồng dựa trên tải I/O, khả năng của thiết bị và số thao tác đồng thời dự kiến.
- Tránh tạo một executor mới cho từng yêu cầu nhỏ; thường nên dùng một pool được quản lý ở cấp dịch vụ.
- Không gọi **shutdown** trên executor dùng chung khi một channel riêng lẻ đóng.
- Chỉ đóng executor do thành phần hiện tại sở hữu, thường trong giai đoạn dừng dịch vụ.
- Dùng hàng đợi hoặc cơ chế giới hạn số yêu cầu đang chờ để tránh tích lũy quá nhiều buffer và callback.
- Không chạy xử lý CPU nặng hoặc chờ khóa lâu trong callback I/O.

Nếu dùng overload mở channel không truyền executor, provider sẽ chọn cơ chế thực thi mặc định. Khi cần kiểm soát tải và vòng đời luồng, truyền executor riêng giúp hành vi dễ dự đoán hơn.

## 5. Đọc bất đồng bộ bằng Future

Một cách nhận kết quả là dùng **Future**. Lời gọi read trả về ngay một Future đại diện cho thao tác đang thực hiện. Khi cần kết quả, ứng dụng gọi **get()**.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Set;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

static byte[] readFirstBlock(Path file) throws IOException {
    ExecutorService executor = Executors.newFixedThreadPool(2);

    try (AsynchronousFileChannel channel = AsynchronousFileChannel.open(
            file,
            Set.of(StandardOpenOption.READ),
            executor)) {

        ByteBuffer buffer = ByteBuffer.allocate(4096);
        Future<Integer> pending = channel.read(buffer, 0L);

        try {
            int count = pending.get();

            if (count < 0) {
                return new byte[0];
            }
            if (count == 0) {
                throw new IOException("Lần đọc không nhận được byte nào");
            }

            buffer.flip();
            byte[] result = new byte[buffer.remaining()];
            buffer.get(result);
            return result;
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IOException("Đã bị ngắt khi chờ đọc tệp", ex);
        } catch (ExecutionException ex) {
            throw new IOException("Đọc tệp bất đồng bộ thất bại", ex.getCause());
        }
    } finally {
        executor.shutdown();
    }
}
~~~

Ví dụ đọc tối đa một khối 4096 byte từ đầu tệp. Một lần đọc có thể trả về ít byte hơn dung lượng buffer; kết quả trả về là số byte thực tế đã đọc. Giá trị âm cho biết đã tới cuối tệp. Buffer cần được **flip()** trước khi đọc dữ liệu vừa nhận.

Cần hiểu rằng **Future.get()** chặn luồng gọi cho đến khi thao tác hoàn tất. Vì vậy, cách dùng Future chỉ giúp luồng gọi không phải chờ ở thời điểm gửi yêu cầu; nếu gọi get ngay lập tức trên luồng giao diện hoặc event loop, ứng dụng vẫn bị chặn.

Có thể dùng **get(timeout, unit)** để giới hạn thời gian chờ. Hết thời gian chờ không đồng nghĩa thao tác I/O đã bị hủy hoặc không còn có thể hoàn tất. Cần xử lý trạng thái Future và vòng đời channel cẩn thận.

### 5.1. Xử lý kết quả Future

Các trường hợp cần xử lý:

- **ExecutionException:** thao tác bất đồng bộ thất bại; nguyên nhân nằm trong **getCause()**.
- **InterruptedException:** luồng đang chờ bị ngắt; thường nên khôi phục cờ ngắt bằng **Thread.currentThread().interrupt()** rồi chuyển lỗi lên tầng gọi.
- **CancellationException:** Future đã bị hủy.
- **TimeoutException:** thời gian chờ đã hết nếu dùng get có timeout.

Không nên coi timeout là bằng chứng thao tác đã dừng. Nếu thao tác có thể đã ghi một phần dữ liệu, cần xác định trạng thái tệp và quy trình phục hồi trước khi thử lại.

## 6. Đọc bất đồng bộ bằng CompletionHandler

Với **CompletionHandler**, ứng dụng không cần gọi get để lấy kết quả. Provider gọi một trong hai phương thức:

- **completed(result, attachment):** thao tác hoàn tất thành công.
- **failed(exception, attachment):** thao tác thất bại.

Ví dụ đọc một khối dữ liệu tại offset cụ thể:

~~~java
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.channels.CompletionHandler;

static void readBlock(AsynchronousFileChannel channel, long position) {
    ByteBuffer buffer = ByteBuffer.allocate(4096);

    channel.read(buffer, position, position,
        new CompletionHandler<Integer, Long>() {
            @Override
            public void completed(Integer count, Long offset) {
                if (count == -1) {
                    System.out.println("Đã tới cuối tệp tại offset " + offset);
                    return;
                }
                if (count == 0) {
                    reportReadFailure(
                        offset,
                        new IllegalStateException("Đọc không tiến triển")
                    );
                    return;
                }

                buffer.flip();
                processBytes(buffer, count, offset);
            }

            @Override
            public void failed(Throwable error, Long offset) {
                reportReadFailure(offset, error);
            }
        });
}
~~~

Trong ví dụ, **processBytes** và **reportReadFailure** là các hàm xử lý do ứng dụng định nghĩa. Callback nhận số byte đã đọc và offset ban đầu. Nếu muốn đọc toàn bộ bản ghi, cần xác định bản ghi đã đủ byte chưa và gửi yêu cầu tiếp theo ở offset mới.

Không nên giả định một lần read luôn lấp đầy buffer. Đọc tệp lớn hoặc đọc bản ghi có kích thước cố định thường cần lặp lại thao tác cho đến khi đủ số byte mong đợi hoặc gặp EOF. Nếu EOF xảy ra trước khi đủ byte, dữ liệu có thể bị cắt cụt và ứng dụng cần báo lỗi định dạng hoặc bản ghi không hoàn chỉnh.

Callback thường được gọi trên một luồng thuộc executor hoặc nhóm luồng của provider. Vì vậy, callback nên ngắn gọn: kiểm tra kết quả, cập nhật trạng thái và gửi công việc tiếp theo. Xử lý nghiệp vụ nặng nên được chuyển sang executor chuyên biệt.

## 7. Ghi bất đồng bộ và xử lý ghi từng phần

Tương tự đọc, **write** nhận một ByteBuffer và vị trí byte. Một lần ghi có thể chỉ tiêu thụ một phần buffer. Khi đó, ứng dụng phải tiếp tục gửi phần còn lại ở offset mới.

~~~java
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.channels.CompletionHandler;

static void writeBuffer(
        AsynchronousFileChannel channel,
        ByteBuffer buffer,
        long initialPosition) {

    if (!buffer.hasRemaining()) {
        reportWriteComplete(initialPosition, initialPosition);
        return;
    }

    channel.write(buffer, initialPosition, initialPosition,
        new CompletionHandler<Integer, Long>() {
            @Override
            public void completed(Integer count, Long currentPosition) {
                if (count <= 0) {
                    reportWriteFailure(
                        currentPosition,
                        new IllegalStateException("Ghi không tiến triển")
                    );
                    return;
                }

                long nextPosition = currentPosition + count;

                if (buffer.hasRemaining()) {
                    channel.write(buffer, nextPosition, nextPosition, this);
                } else {
                    reportWriteComplete(initialPosition, nextPosition);
                }
            }

            @Override
            public void failed(Throwable error, Long currentPosition) {
                reportWriteFailure(currentPosition, error);
            }
        });
}
~~~

Trong ví dụ, các hàm **reportWriteFailure** và **reportWriteComplete** do ứng dụng cung cấp. Buffer được dùng lại qua các lần ghi tiếp theo; mỗi lần gửi thao tác phải giữ nguyên buffer cho đến khi callback tương ứng hoàn tất.

Offset tiếp theo được tính bằng offset hiện tại cộng số byte vừa ghi. Đây là điểm quan trọng vì **AsynchronousFileChannel** không tự cập nhật một vị trí chung cho các thao tác. Nếu luôn gửi cùng offset, các lần ghi tiếp theo có thể ghi đè lên dữ liệu trước đó.

Khi có nhiều bản ghi, ứng dụng nên cấp vùng byte riêng cho từng bản ghi. Nếu hai thao tác ghi cùng một vùng, kết quả có thể phụ thuộc thứ tự hoàn tất và không nên được dùng làm cơ chế cập nhật an toàn.

## 8. Khi nào truy cập bất đồng bộ có ích?

Truy cập bất đồng bộ hữu ích khi thời gian chờ I/O có thể được chồng lấp với công việc khác hoặc ứng dụng có nhiều yêu cầu tệp độc lập.

Các tình huống phù hợp:

- Máy chủ cần xử lý nhiều yêu cầu đọc/ghi tệp trong khi tránh giữ một luồng riêng bị chặn cho mỗi yêu cầu.
- Ứng dụng cần đọc nhiều vùng độc lập của tệp lớn.
- Dịch vụ xử lý nhiều tệp hoặc nhiều bản ghi tại các offset khác nhau.
- Ứng dụng desktop cần giữ giao diện phản hồi trong khi đọc hoặc ghi tệp lớn.
- Tác vụ nhập/xuất dữ liệu có thể chia thành các khối và xử lý song song.
- Một pipeline có thể tiếp tục giải mã, kiểm tra hoặc xử lý dữ liệu trong khi yêu cầu I/O tiếp theo đang chờ.

Ví dụ, một dịch vụ có thể đọc header của tệp để xác định chỉ mục, sau đó gửi các yêu cầu đọc những vùng dữ liệu khác nhau. Trong lúc các yêu cầu đang chờ, dịch vụ có thể xác thực metadata hoặc phục vụ yêu cầu độc lập khác.

Tuy nhiên, khả năng cải thiện hiệu năng cần được đo trên môi trường thật. Nếu ổ đĩa đã bão hòa, thêm nhiều yêu cầu đồng thời có thể chỉ làm tăng hàng đợi, chuyển động đầu đọc hoặc cạnh tranh cache. Với SSD/NVMe, mức song song có thể có lợi hơn, nhưng vẫn cần giới hạn tải.

## 9. Khi nào không nên dùng bất đồng bộ?

Bất đồng bộ không phải lựa chọn mặc định cho mọi tệp.

Các trường hợp thường không cần:

- Đọc một tệp cấu hình nhỏ khi khởi động.
- Ghi một báo cáo nhỏ trong tác vụ nền đã có luồng riêng.
- Một thao tác tuần tự mà bước sau luôn phải chờ bước trước.
- Công cụ dòng lệnh đơn giản không cần phục vụ yêu cầu khác trong lúc I/O.
- Tác vụ mà chi phí callback, executor và quản lý trạng thái lớn hơn lợi ích giảm thời gian chờ.

Nếu một tệp nhỏ được đọc một lần rồi xử lý ngay, **Files.readString** hoặc **Files.readAllBytes** thường dễ bảo trì hơn. Nếu cần truy cập theo vị trí nhưng không cần bất đồng bộ, **FileChannel.read(buffer, position)** có thể đáp ứng với mô hình đồng bộ đơn giản hơn.

Chọn bất đồng bộ vì có yêu cầu về khả năng đáp ứng hoặc nhiều I/O đang chờ, không chỉ vì API mới hơn.

## 10. Bất đồng bộ không đồng nghĩa với song song và không chặn tuyệt đối

Có ba khái niệm cần tách biệt:

- **Bất đồng bộ:** thao tác được gửi và kết quả được thông báo sau.
- **Song song:** nhiều thao tác thực sự chạy cùng thời điểm trên các tài nguyên xử lý hoặc thiết bị.
- **Không chặn:** luồng gọi không phải chờ thao tác hoàn tất.

Một API có thể bất đồng bộ nhưng provider vẫn dùng nhóm luồng để thực hiện thao tác đồng bộ bên dưới. Một API cũng có thể cho phép nhiều thao tác đang chờ nhưng thiết bị lưu trữ chỉ xử lý một phần trong số đó tại một thời điểm.

Do đó, không nên suy luận từ việc dùng **AsynchronousFileChannel** rằng:

- Mỗi thao tác luôn được thực hiện trực tiếp bởi phần cứng.
- Thời gian hoàn tất chắc chắn ngắn hơn thao tác đồng bộ.
- Mọi thiết bị hoặc hệ thống tệp đều có cùng mức song song.
- Không có luồng nào bị chặn trong quá trình thực thi.
- Tăng số lượng thao tác luôn làm tăng throughput.

Hãy đo latency, throughput, CPU, số luồng, độ dài hàng đợi và mức sử dụng thiết bị trên hệ thống triển khai.

## 11. Đồng thời truy cập cùng một tệp

**AsynchronousFileChannel** cho phép nhiều thao tác đang chờ, nhưng ứng dụng vẫn phải thiết kế quyền sở hữu vùng dữ liệu.

Đọc đồng thời các vùng không chồng lấn thường dễ điều phối hơn. Ghi đồng thời các vùng không chồng lấn cũng có thể phù hợp nếu định dạng tệp và metadata đã được thiết kế cho việc đó.

Cần đặc biệt cẩn thận trong các trường hợp:

- Hai writer ghi vào cùng offset.
- Một writer thay đổi header trong khi reader đang đọc index.
- Một thao tác cập nhật bản ghi nhiều bước nhưng reader đọc giữa chừng.
- Một tiến trình truncate tệp khi thao tác khác đang đọc hoặc ghi.
- Hai tiến trình độc lập không dùng cùng quy ước khóa.

Truy cập theo vị trí không tự tạo ra giao dịch. Nếu một bản ghi gồm nhiều trường hoặc nhiều vùng byte, reader có thể quan sát trạng thái trung gian nếu writer cập nhật trực tiếp. Cần dùng tệp tạm và thay thế nguyên tử, version hoặc checksum, cùng cơ chế khóa phù hợp.

Nếu nhiều tiến trình cùng truy cập, **FileLock** có thể giúp phối hợp khi tất cả tiến trình tuân thủ giao thức. Khóa mang tính hợp tác và phụ thuộc hệ thống tệp; không coi nó là cơ chế cưỡng chế đối với writer không tuân thủ.

## 12. Vòng đời ByteBuffer

Một buffer được truyền vào thao tác bất đồng bộ phải được giữ nguyên cho đến khi thao tác hoàn tất. Không được xóa, ghi đè, đọc hoặc tái sử dụng buffer trong lúc provider vẫn đang dùng nó.

Đối với buffer đọc:

1. Tạo buffer ở trạng thái sẵn sàng ghi dữ liệu.
2. Gửi thao tác read.
3. Chờ callback hoặc Future báo hoàn tất.
4. Gọi **flip()** để chuyển sang trạng thái đọc dữ liệu.
5. Xử lý số byte thực tế đã nhận.
6. Gọi **clear()** trước khi tái sử dụng cho lần đọc mới, nếu phù hợp.

Đối với buffer ghi:

1. Ghi dữ liệu vào buffer.
2. Gọi **flip()** để chuẩn bị vùng byte cần gửi.
3. Gửi thao tác write.
4. Chờ hoàn tất.
5. Nếu buffer còn dữ liệu, gửi tiếp ở offset mới.
6. Chỉ tái sử dụng buffer khi không còn thao tác nào tham chiếu đến nó.

Nếu callback xử lý buffer sau khi buffer đã được dùng lại cho yêu cầu khác, dữ liệu có thể bị trộn hoặc thay đổi ngoài dự kiến.

## 13. Lỗi, hủy thao tác và đóng channel

Với API bất đồng bộ, lỗi có thể xuất hiện sau khi phương thức gửi yêu cầu đã trả về. Vì vậy, phải xử lý cả lỗi khi gửi yêu cầu lẫn lỗi trong quá trình hoàn tất.

Với **Future**, cần xem xét:

- **ExecutionException** để lấy nguyên nhân I/O thất bại.
- **InterruptedException** khi luồng chờ bị ngắt.
- **CancellationException** khi thao tác bị hủy.
- **TimeoutException** nếu chờ có thời hạn.

Với **CompletionHandler**, triển khai cả **completed** và **failed**. Không để lỗi bị bỏ qua trong callback vì tầng gọi có thể nghĩ thao tác đã thành công.

Hủy Future không phải rollback. Nếu thao tác ghi đã chuyển một phần byte trước khi hủy, tệp có thể chứa một phần dữ liệu mới. Sau khi hủy hoặc gặp lỗi, hãy xác định trạng thái bản ghi trước khi thử lại.

Không đóng channel khi vẫn còn thao tác đang chờ nếu ứng dụng cần kết quả của chúng. Đóng channel có thể khiến các thao tác chưa hoàn tất thất bại hoặc bị hủy theo hành vi provider. Hãy theo dõi số thao tác đang chờ và chỉ đóng khi công việc đã hoàn tất hoặc khi chính sách dừng dịch vụ quyết định hủy chúng.

## 14. Bất đồng bộ không tự bảo đảm độ bền

Một callback **completed** hoặc Future hoàn tất thành công cho biết thao tác I/O đã hoàn tất theo hợp đồng API. Điều đó không tự động có nghĩa dữ liệu đã được đồng bộ xuống thiết bị lưu trữ ổn định.

Nếu ứng dụng cần độ bền:

1. Gửi tất cả yêu cầu ghi cần thiết.
2. Chờ mọi thao tác ghi hoàn tất thành công.
3. Xác nhận không còn buffer nào đang được provider sử dụng.
4. Gọi **AsynchronousFileChannel.force(true)** để yêu cầu đồng bộ nội dung và metadata của tệp.
5. Đóng channel sau khi các thao tác bắt buộc đã kết thúc.
6. Chỉ xác nhận bản ghi đã lưu theo mức bảo đảm mà hệ thống triển khai hỗ trợ.

Mặc dù channel có tên bất đồng bộ, **force(boolean)** là thao tác đồng bộ và có thể làm luồng gọi chờ. Nếu cần giữ callback I/O ngắn, có thể gửi bước force sang executor quản lý công việc nền sau khi toàn bộ ghi hoàn tất.

Đồng bộ nội dung tệp cũng không tự động đồng bộ metadata thư mục sau thao tác tạo hoặc đổi tên. Nếu cần khả năng phục hồi sau mất điện nghiêm ngặt, phải thiết kế quy trình tệp tạm, rename, kiểm thử filesystem thực tế và xem xét cơ chế nền tảng chuyên biệt.

## 15. Mẫu điều phối nhiều thao tác

Khi gửi nhiều thao tác đọc độc lập, ứng dụng cần biết khi nào tất cả đã hoàn tất để đóng channel hoặc chuyển sang bước tiếp theo. Có thể dùng **CountDownLatch**, **CompletableFuture** hoặc một bộ đếm trạng thái được bảo vệ bằng cơ chế đồng bộ phù hợp.

Ví dụ khái niệm:

~~~text
Gửi yêu cầu đọc A -----> Hoàn tất A ----\
                                        \
Gửi yêu cầu đọc B -----> Hoàn tất B ------> Đủ kết quả -> Xử lý tiếp
                                        /
Gửi yêu cầu đọc C -----> Hoàn tất C ----/
~~~

Không nên dùng một biến đếm thông thường được cập nhật từ nhiều callback mà không có đồng bộ. Các callback có thể chạy trên các luồng khác nhau. Dùng atomic counter, lock hoặc một cơ chế điều phối thread-safe.

Nếu các thao tác phụ thuộc nhau, hãy tạo chuỗi hoàn tất rõ ràng. Ví dụ, chỉ đọc vùng dữ liệu sau khi đã đọc và xác thực header. Không gửi tất cả thao tác cùng lúc nếu offset hoặc kích thước vùng dữ liệu còn phụ thuộc vào kết quả trước đó.

Cũng cần giới hạn số thao tác đồng thời. Một tệp lớn có thể được chia thành hàng nghìn khối, nhưng gửi tất cả cùng lúc sẽ tiêu thụ nhiều buffer, callback và mục hàng đợi. Hãy dùng cửa sổ giới hạn, ví dụ chỉ cho phép một số lượng khối nhất định đang chờ và gửi khối tiếp theo khi có một khối hoàn tất.

## 16. Kiểm thử và đo hiệu năng

Không nên chọn bất đồng bộ chỉ dựa trên cảm giác. Hãy đo cùng một workload bằng API đồng bộ và bất đồng bộ trên thiết bị và filesystem mà ứng dụng sẽ sử dụng.

| Nhóm kiểm thử | Kịch bản | Kết quả cần xác nhận |
|---|---|---|
| Đọc một vùng | Đọc một khối tại offset cố định | Số byte, nội dung và EOF đúng |
| Đọc từng phần | Đọc bản ghi lớn hơn một khối buffer | Các lần đọc tiếp nối đúng offset và không mất byte |
| Ghi từng phần | Ghi buffer lớn tại offset xác định | Offset tăng theo số byte đã ghi, nội dung cuối chính xác |
| Nhiều vùng độc lập | Gửi nhiều yêu cầu đọc không chồng lấn | Mỗi kết quả thuộc đúng vùng |
| Ghi chồng lấn | Hai writer cùng vùng byte | Ứng dụng có cơ chế khóa hoặc từ chối xung đột |
| Hủy thao tác | Hủy khi I/O đang chờ | Xác định trạng thái buffer và dữ liệu có thể đã ghi một phần |
| Đóng channel | Đóng khi còn yêu cầu đang chờ | Lỗi hoặc hủy được xử lý; không xác nhận thành công sai |
| Executor quá tải | Tăng số yêu cầu vượt khả năng pool | Hàng đợi được giới hạn và hệ thống có backpressure |
| Lỗi lưu trữ | Thiết bị đầy, mất quyền hoặc share mất kết nối | Callback/Future báo lỗi và trạng thái nghiệp vụ được cập nhật |
| Độ bền | Chờ ghi hoàn tất rồi force và mô phỏng sự cố | Quy trình phục hồi đáp ứng mức bảo đảm đã định nghĩa |
| Hiệu năng | So sánh latency và throughput với tải đại diện | Chỉ dùng bất đồng bộ khi có lợi ích đo được |

Khi đo hiệu năng, ghi lại cả độ trễ trung bình và các percentile cao như p95 hoặc p99. Throughput cao nhưng độ trễ đuôi lớn có thể không phù hợp với dịch vụ cần phản hồi ổn định.

Kiểm thử phải bao gồm cả trường hợp lỗi và dừng đột ngột. Không thể dùng một lần callback thành công làm bằng chứng rằng toàn bộ quy trình ghi có thể phục hồi sau mất điện.

## 17. Tiêu chí lựa chọn trong hệ thống lưu trữ bằng tệp

Có thể dùng các câu hỏi sau để quyết định:

- Có nhiều yêu cầu I/O độc lập đang chờ cùng lúc không?
- Luồng gọi có cần tiếp tục xử lý yêu cầu khác trong lúc I/O chưa hoàn tất không?
- Có thể chia dữ liệu thành các vùng byte độc lập không?
- Ứng dụng có đủ cơ chế quản lý executor, buffer, callback và lỗi không?
- Có thể giới hạn số thao tác đang chờ và áp dụng backpressure không?
- Có thể bảo đảm các writer không cập nhật chồng lấn ngoài ý muốn không?
- Có cần force, khóa, version, checksum và quy trình phục hồi riêng không?
- Benchmark trên filesystem triển khai có chứng minh lợi ích không?

Nếu đa số câu trả lời là không, truy cập đồng bộ thường dễ bảo trì và đủ hiệu quả. Nếu ứng dụng có nhiều I/O độc lập và cần giữ luồng phục vụ phản hồi, **AsynchronousFileChannel** có thể là lựa chọn phù hợp.

## 18. Những nguyên tắc cần giữ trong mã nguồn

- Dùng **AsynchronousFileChannel** khi có nhu cầu xử lý nhiều thao tác I/O đang chờ hoặc cần giữ luồng gọi phản hồi.
- Nhớ rằng đọc và ghi của channel sử dụng offset byte tường minh.
- Không giả định một lần read hoặc write luôn xử lý hết buffer.
- Tiếp tục thao tác ở offset mới dựa trên số byte thực tế đã hoàn tất.
- Không tái sử dụng ByteBuffer trước khi callback hoặc Future báo thao tác đã hoàn tất.
- Giữ callback ngắn và chuyển xử lý CPU nặng sang executor phù hợp.
- Quản lý executor theo vòng đời dịch vụ; không đóng pool dùng chung từ một thành phần không sở hữu nó.
- Giới hạn số thao tác đang chờ và số buffer được cấp phát.
- Tránh ghi chồng lấn nếu không có khóa hoặc giao thức phân vùng dữ liệu.
- Xử lý đầy đủ lỗi Future, CompletionHandler, hủy và đóng channel.
- Không xem thao tác hoàn tất là bằng chứng dữ liệu đã bền vững.
- Chờ mọi ghi cần thiết hoàn tất trước khi gọi force(true).
- Đo hiệu năng trên filesystem và workload thực tế trước khi quyết định dùng bất đồng bộ.

Truy cập tệp bất đồng bộ có vai trò rõ ràng khi ứng dụng cần duy trì khả năng đáp ứng và điều phối nhiều yêu cầu I/O độc lập. Giá trị của nó đến từ việc tổ chức thời gian chờ và xử lý đồng thời; độ đúng đắn và độ bền của dữ liệu vẫn phải được bảo đảm bằng định dạng bản ghi, kiểm soát vùng byte, khóa, đồng bộ tệp và quy trình phục hồi.

