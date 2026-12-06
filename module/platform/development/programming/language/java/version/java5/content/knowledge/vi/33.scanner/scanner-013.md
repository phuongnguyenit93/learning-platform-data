# ioException và lỗi đọc của nguồn

## 1. Vì sao cần kiểm tra lỗi đọc sau khi Scanner kết thúc?

`Scanner` cung cấp cách đọc token và chuyển đổi dữ liệu thuận tiện, nhưng cách nó báo lỗi đọc khác với nhiều API I/O khác. Khi `Readable` bên dưới ném `IOException`, Scanner xem tình huống đó như đã tới cuối input và lưu exception để caller truy vấn bằng `ioException()`.

Điều này có nghĩa vòng lặp đọc có thể kết thúc bình thường theo bề ngoài dù nguồn đã gặp lỗi giữa chừng. Nếu chỉ dựa vào `hasNext()` trả `false`, chương trình có thể nhầm một lần đọc thất bại với EOF thực sự và xử lý dữ liệu chưa đầy đủ như một file hoàn chỉnh.

Cần tách bạch các tình huống:

- **EOF bình thường:** nguồn đã hết dữ liệu; `ioException()` thường là `null`.
- **Lỗi I/O khi đang đọc:** Scanner dừng đọc như thể input đã kết thúc; `ioException()` trả về `IOException` đã ghi nhận.
- **Lỗi chuyển đổi token:** ví dụ `nextInt()` gặp token không phải số; đây là `InputMismatchException`, không phải lỗi I/O.
- **Lỗi vòng đời hoặc cấu hình:** ví dụ gọi phương thức sau `close()` hoặc truyền charset không hợp lệ; chúng có exception riêng.

Bài thuộc chương **Scanner** của module `JAVA_VERSION_JAVA5`, tập trung vào hợp đồng `ioException()`, cách phát hiện dữ liệu đọc dở dang, xử lý lỗi nguồn và bảo vệ tính toàn vẹn khi đọc file hoặc stream. `Scanner` và `ioException()` là API chuẩn từ Java 5, vẫn được duy trì trong Java hiện đại.

## 2. Hợp đồng của Scanner.ioException()

Phương thức:

```java
IOException failure = scanner.ioException();
```

trả về `IOException` cuối cùng được ném bởi `Readable` bên dưới Scanner, hoặc `null` nếu không có IOException nào được ghi nhận.

Scanner xử lý IOException trong quá trình đọc theo cách đặc thù:

1. Scanner gọi `read()` trên nguồn `Readable`.
2. Nguồn có thể trả số ký tự đã đọc, trả `-1` để báo EOF hoặc ném `IOException`.
3. Khi nguồn ném `IOException`, Scanner ghi nhận exception.
4. Scanner xem input như đã kết thúc và không tiếp tục đọc nguồn theo cách thông thường.
5. Caller kiểm tra `ioException()` để biết việc kết thúc có do lỗi I/O hay không.

Do đó, `ioException()` là bước kiểm tra cần thiết sau khi hoàn tất vòng quét nếu ứng dụng phải phân biệt EOF với lỗi đọc.

### 2.1. ioException() không thay thế các exception khác

| Tình huống | Cách nhận biết |
| --- | --- |
| Lỗi đọc từ `Readable` trong lúc quét | Kiểm tra `scanner.ioException()` |
| Token không chuyển đổi được sang số | `InputMismatchException` hoặc `hasNextInt()` trả `false` |
| Không còn token để gọi `next()` | `NoSuchElementException` |
| Scanner đã đóng | `IllegalStateException` |
| Không mở được file khi tạo Scanner | Constructor có thể ném `FileNotFoundException` |
| Charset name không hợp lệ/không được hỗ trợ | Constructor có thể ném `IllegalArgumentException` |

Không bắt `InputMismatchException` rồi mong thấy cùng lỗi trong `ioException()`. Hai lỗi xảy ra ở hai tầng khác nhau: một lỗi thuộc phân tích token, một lỗi thuộc đọc nguồn.

### 2.2. hasNext() trả false chưa đủ để kết luận đọc thành công

`hasNext()` trả `false` khi Scanner không còn token để cung cấp. Điều đó có thể do EOF bình thường hoặc do IOException khiến Scanner coi nguồn đã kết thúc.

Mẫu kiểm tra:

```java
while (scanner.hasNext()) {
    String token = scanner.next();
    process(token);
}

IOException readFailure = scanner.ioException();

if (readFailure != null) {
    reportReadFailure(readFailure);
} else {
    reportInputCompleted();
}
```

Nếu không kiểm tra `ioException()`, nhánh cuối có thể báo hoàn tất dù file chỉ được đọc một phần.

## 3. Lỗi mở nguồn và lỗi đọc nguồn khác nhau

Lỗi có thể xảy ra ở nhiều giai đoạn:

| Giai đoạn | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Tạo Scanner/mở nguồn | File không tồn tại, không có quyền mở | Xử lý exception từ constructor |
| Đang đọc nguồn | Stream bị ngắt, thiết bị hoặc file system báo lỗi | Kiểm tra `ioException()` sau khi quét |
| Phân tích token | Token `abc` được yêu cầu đọc bằng `nextInt()` | Xử lý `InputMismatchException` |
| Đọc sau khi đóng | Gọi `next()` sau `close()` | Sửa vòng đời, tránh dùng Scanner đã đóng |

Ví dụ constructor đọc file:

```java
Scanner scanner = new Scanner(
        new File("events.log"),
        "UTF-8"
);
```

Constructor trên có thể ném `FileNotFoundException` nếu không mở được file. Đây là lỗi mở nguồn, xảy ra trước vòng đọc; không chờ đến `ioException()` để phát hiện.

Sau khi mở thành công, lỗi phát sinh khi Scanner đọc dữ liệu từ nguồn được ghi nhận và có thể truy vấn bằng `ioException()`.

### 3.1. Đừng gom mọi lỗi thành một nhánh EOF

EOF là điều kiện kết thúc hợp lệ theo giao thức dữ liệu. Lỗi mở file, lỗi đọc giữa chừng và token sai cần được báo cáo riêng để caller có thể quyết định retry, quarantine dữ liệu hoặc dừng pipeline.

Đặc biệt với import dữ liệu, không nên commit trạng thái "đã nhập toàn bộ" chỉ vì vòng `hasNext()` đã kết thúc. Chỉ xác nhận hoàn tất sau khi kiểm tra lỗi đọc và các quy tắc xác thực dữ liệu.

## 4. Đọc file và kiểm tra ioException()

Ví dụ sau đọc token từ file. Token số được xử lý như số nguyên; token không phải số được ghi nhận riêng. Sau vòng quét, chương trình kiểm tra lỗi I/O.

```java
import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.util.Scanner;

public class ScanFileWithIoCheck {

    public static void main(String[] args) {
        Scanner scanner = null;

        try {
            scanner = new Scanner(
                    new File("measurements.txt"),
                    "UTF-8"
            );

            while (scanner.hasNext()) {
                if (scanner.hasNextInt()) {
                    int value = scanner.nextInt();
                    processValue(value);
                } else {
                    String invalid = scanner.next();
                    reportInvalidToken(invalid);
                }
            }

            IOException readFailure = scanner.ioException();

            if (readFailure != null) {
                reportIncompleteRead(readFailure);
            } else {
                reportSuccessfulRead();
            }

        } catch (FileNotFoundException ex) {
            reportOpenFailure(ex);
        } finally {
            if (scanner != null) {
                scanner.close();
            }
        }
    }

    private static void processValue(int value) {
        System.out.println("value=" + value);
    }

    private static void reportInvalidToken(String token) {
        System.err.println("invalid token=" + token);
    }

    private static void reportOpenFailure(Exception ex) {
        System.err.println("cannot open input: " + ex);
    }

    private static void reportIncompleteRead(IOException ex) {
        System.err.println("input ended because of I/O failure: " + ex);
    }

    private static void reportSuccessfulRead() {
        System.out.println("input reached normal end");
    }
}
```

Ví dụ sử dụng `try/finally` để tương thích Java 5. `try-with-resources` chỉ xuất hiện từ Java 7. Scanner được đóng trong `finally` để file được giải phóng kể cả khi xử lý token phát sinh exception.

### 4.1. Vì sao kiểm tra lỗi trước khi đóng?

Hãy kiểm tra `ioException()` sau vòng quét và trước `close()` để xác định kết quả đọc. Việc đóng Scanner thuộc bước quản lý vòng đời nguồn, không nên thay thế bước xác nhận dữ liệu đã được đọc đầy đủ.

Nếu cần báo cáo riêng lỗi đóng tài nguyên, hãy quản lý trực tiếp đối tượng nguồn có thể đóng và quy định rõ cách ghi nhận lỗi đóng. Không suy ra việc đọc thành công chỉ vì `close()` không ném exception.

### 4.2. Token sai không làm ioException xuất hiện

Với input `12 abc 34`, `hasNextInt()` trả `false` ở token `abc`, nhưng `ioException()` vẫn có thể là `null`. Đây là dữ liệu không phù hợp schema, không phải lỗi đọc nguồn.

Có thể xử lý token sai và tiếp tục:

```java
while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        processValue(scanner.nextInt());
    } else {
        String invalid = scanner.next();
        reportInvalidToken(invalid);
    }
}

IOException failure = scanner.ioException();
```

Vòng lặp phải tiêu thụ token sai hoặc kết thúc có chủ đích. Nếu chỉ gọi `hasNextInt()` lặp lại trên cùng token, chương trình không tiến triển.

## 5. Minh họa nguồn Readable phát sinh IOException

Có thể kiểm tra hành vi của Scanner bằng một `Readable` tự triển khai. Ví dụ dưới đây cung cấp một vài ký tự rồi ném IOException ở lần đọc tiếp theo.

```java
import java.io.IOException;
import java.nio.CharBuffer;

final class FailingReadable implements Readable {

    private final String data = "10 20 ";
    private int offset;

    public int read(CharBuffer target) throws IOException {
        if (offset == data.length()) {
            throw new IOException("simulated source failure");
        }

        int count = 0;

        while (offset < data.length() && target.hasRemaining()) {
            target.put(data.charAt(offset));
            offset++;
            count++;
        }

        return count;
    }
}
```

Chạy Scanner trên nguồn này:

```java
import java.io.IOException;
import java.util.Scanner;

public class ScannerIoFailureDemo {

    public static void main(String[] args) {
        Scanner scanner = new Scanner(new FailingReadable());

        while (scanner.hasNextInt()) {
            System.out.println(scanner.nextInt());
        }

        IOException failure = scanner.ioException();

        if (failure != null) {
            System.err.println("read failed: " + failure.getMessage());
        } else {
            System.out.println("normal end of input");
        }

        scanner.close();
    }
}
```

Nguồn trả dữ liệu `10 20 ` ở lần đọc đầu và ném IOException khi Scanner yêu cầu thêm dữ liệu. Scanner có thể cung cấp những token đã nhận được, sau đó kết thúc việc quét. `ioException()` giúp phân biệt kết thúc do lỗi nguồn với EOF bình thường.

Đây là ví dụ kiểm thử hành vi, không phải cách tạo lỗi trong ứng dụng thực tế. Trong production, nguồn thường là file, socket, pipe hoặc stream do thư viện khác quản lý.

## 6. Lỗi đọc có thể khiến dữ liệu bị thiếu một phần

Giả sử file chứa một triệu bản ghi nhưng lỗi đọc xảy ra sau bản ghi thứ 600.000. Scanner có thể kết thúc vòng lặp ở điểm đó và trả các token đã đọc trước lỗi. Nếu caller không kiểm tra `ioException()`, 600.000 bản ghi có thể bị hiểu nhầm là toàn bộ file.

Một quy trình import đáng tin cậy nên tách các trạng thái:

- `OPEN_FAILED`: không mở được nguồn.
- `READING`: đang đọc và xử lý dữ liệu.
- `COMPLETED`: đã tới EOF bình thường và không có IOException được ghi nhận.
- `READ_FAILED`: nguồn ném IOException.
- `VALIDATION_FAILED`: có token hoặc bản ghi vi phạm quy tắc dữ liệu.
- `PROCESSING_FAILED`: xử lý nghiệp vụ một bản ghi thất bại.

Đây là các trạng thái nghiệp vụ minh họa. Có thể có cả `READ_FAILED` và `VALIDATION_FAILED` trong cùng một lần import nếu dữ liệu sai đã xuất hiện trước khi nguồn gặp lỗi.

### 6.1. Chỉ commit sau khi xác nhận hoàn tất

Nếu đang nhập dữ liệu vào database:

1. Đọc và xác thực từng bản ghi.
2. Ghi vào staging hoặc transaction phù hợp.
3. Sau khi vòng quét kết thúc, kiểm tra `ioException()`.
4. Chỉ đánh dấu import hoàn tất khi không có lỗi đọc và mọi quy tắc validation bắt buộc đã đạt.
5. Nếu có lỗi, giữ trạng thái thất bại hoặc xử lý dữ liệu một phần theo chính sách rõ ràng.

Không phải hệ thống nào cũng cần rollback toàn bộ dữ liệu đã xử lý. Với file rất lớn, staging theo batch và checkpoint có thể phù hợp hơn. Điều cần tránh là công bố dữ liệu như một bản import hoàn chỉnh khi nguồn đã bị cắt giữa chừng.

### 6.2. Retry cần checkpoint và tính idempotent

Sau lỗi đọc, không mặc nhiên tạo Scanner mới rồi đọc lại từ đầu và thực hiện side effect lần nữa. Cách đó có thể tạo bản ghi trùng.

Nếu cần retry:

- Xác định nguồn có thể đọc lại hay không.
- Lưu checkpoint theo offset hoặc khóa bản ghi ổn định nếu định dạng hỗ trợ.
- Thiết kế xử lý idempotent hoặc có cơ chế deduplicate.
- Quyết định có bỏ dữ liệu một phần đã ghi hay tiếp tục từ checkpoint.
- Giới hạn retry và ghi nhận nguyên nhân gốc.

Scanner không cung cấp checkpoint tổng quát cho mọi loại nguồn. Nếu cần resume chính xác, có thể phải dùng API đọc cấp thấp hơn hoặc parser hỗ trợ offset/bản ghi.

## 7. IOException, charset và dữ liệu byte

Scanner thường phân tích ký tự thông qua `Readable`. Khi tạo Scanner trực tiếp từ `InputStream` hoặc `File`, Scanner cần giải mã byte thành ký tự theo charset.

Ví dụ:

```java
Scanner scanner = new Scanner(
        new File("events.txt"),
        "UTF-8"
);
```

Chỉ định charset rõ ràng giúp tránh phụ thuộc charset mặc định của môi trường.

Tuy nhiên, `ioException()` không phải công cụ phát hiện mọi dữ liệu byte không hợp lệ. Cách decoder xử lý chuỗi byte malformed hoặc unmappable phụ thuộc cấu hình decoder. Nếu yêu cầu phải phát hiện và từ chối byte sequence không hợp lệ, hãy tạo `CharsetDecoder` với hành động `REPORT`, bọc trong `InputStreamReader`, rồi đưa reader vào Scanner.

```java
import java.io.FileInputStream;
import java.io.InputStreamReader;
import java.nio.charset.Charset;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CodingErrorAction;
import java.util.Scanner;

CharsetDecoder decoder = Charset.forName("UTF-8").newDecoder();
decoder.onMalformedInput(CodingErrorAction.REPORT);
decoder.onUnmappableCharacter(CodingErrorAction.REPORT);

InputStreamReader reader = new InputStreamReader(
        new FileInputStream("events.txt"),
        decoder
);

Scanner scanner = new Scanner(reader);
```

Với cấu hình này, lỗi giải mã được báo qua IOException từ reader; Scanner ghi nhận nó và caller có thể kiểm tra `ioException()` sau khi quét. Reader và Scanner cần có một chủ sở hữu vòng đời rõ ràng; đóng Scanner sẽ đóng reader underlying vì reader triển khai `Closeable`.

### 7.1. Charset không giống locale

- **Charset** quy định cách byte được giải mã thành ký tự.
- **Locale** quy định cách diễn giải các biểu diễn phụ thuộc vùng, ví dụ dấu thập phân hoặc phân nhóm số.
- **Radix** quy định cơ số khi phân tích số nguyên.

Đổi locale không sửa lỗi UTF-8. Đổi charset cũng không làm dấu phẩy thập phân được hiểu theo locale mong muốn. Cần cấu hình đúng từng lớp.

## 8. Nguồn lỗi và chiến lược xử lý theo loại nguồn

| Nguồn | Lỗi có thể gặp | Hướng xử lý |
| --- | --- | --- |
| File cục bộ | Không mở được, quyền truy cập, lỗi đọc giữa chừng | Bắt lỗi constructor; kiểm tra `ioException()` sau khi quét |
| `InputStream` | Stream bị đóng, thiết bị hoặc mạng báo lỗi | Xác định ai sở hữu stream; kiểm tra lỗi đọc |
| Socket/pipe | Kết nối đóng hoặc lỗi truyền | Dùng timeout và giao thức retry ở tầng mạng; kiểm tra lỗi nguồn |
| `String` | Thường không có lỗi I/O khi đọc chuỗi trong bộ nhớ | Tập trung vào validation và lỗi format |
| Custom `Readable` | Implementation có thể ném IOException | Bảo đảm hợp đồng `read()` và kiểm tra `ioException()` |
| `Reader` có decoder | Lỗi I/O hoặc lỗi giải mã nếu decoder cấu hình REPORT | Chỉ định charset và chính sách malformed input |

Với socket hoặc stream mạng, Scanner không tự cung cấp timeout mạng, retry kết nối hoặc phát hiện mất kết nối theo SLA. Những chính sách đó thuộc socket/client/giao thức bên ngoài. `ioException()` chỉ cho biết Scanner đã ghi nhận IOException từ nguồn đọc.

## 9. Quản lý ownership và đóng nguồn

Scanner triển khai `Closeable`. Khi gọi `close()`, Scanner đóng nguồn underlying nếu nguồn đó cũng triển khai `Closeable`.

Quy tắc thực tế:

- Nếu Scanner mở file cho riêng tác vụ, đóng Scanner khi hoàn tất.
- Nếu Scanner bọc `System.in` dùng chung, không đóng nó trong một hàm tiện ích có thể được gọi nhiều lần.
- Nếu Scanner bọc socket hoặc reader do thành phần khác sở hữu, xác định rõ ai có quyền đóng.
- Không chia sẻ một Scanner cho nhiều thread; Scanner không thread-safe.
- Không gọi phương thức đọc sau khi Scanner đã đóng.

Trong Java 5, dùng `try/finally` để đóng tài nguyên. Không đưa `try-with-resources` vào code yêu cầu biên dịch bằng Java 5 vì cú pháp này được thêm từ Java 7.

```java
Scanner scanner = null;

try {
    scanner = new Scanner(
            new File("events.txt"),
            "UTF-8"
    );

    readAndProcess(scanner);

    IOException failure = scanner.ioException();
    if (failure != null) {
        reportReadFailure(failure);
    }
} catch (FileNotFoundException ex) {
    reportOpenFailure(ex);
} finally {
    if (scanner != null) {
        scanner.close();
    }
}
```

Đoạn code minh họa ownership của Scanner. Nếu `readAndProcess()` ném exception nghiệp vụ, luồng điều khiển đi tới `finally`; chính sách ghi nhận lỗi xử lý nên được thiết kế riêng với lỗi đọc nguồn.

## 10. Logging và quan sát lỗi đọc

Khi ghi nhận lỗi, nên lưu thông tin đủ để xác định nguồn và giai đoạn:

- Định danh file hoặc nguồn logic; tránh log đường dẫn nhạy cảm nếu chính sách không cho phép.
- Thời điểm bắt đầu và kết thúc đọc.
- Số bản ghi hoặc token đã xử lý.
- Charset và locale đã dùng.
- Loại lỗi và exception cause.
- Trạng thái cuối: hoàn tất, lỗi mở, lỗi đọc hay lỗi validation.
- Checkpoint cuối cùng nếu có hỗ trợ.

Không log toàn bộ nội dung token hoặc bản ghi khi có thể chứa dữ liệu cá nhân, bí mật hoặc thông tin xác thực. Log nên mô tả vị trí và nguyên nhân, không sao chép dữ liệu nhạy cảm.

Có thể tạo metric riêng:

| Metric | Mục đích |
| --- | --- |
| `scanner_read_success_total` | Số lượt đọc kết thúc bình thường |
| `scanner_read_failure_total` | Số lượt có IOException được ghi nhận |
| `scanner_open_failure_total` | Số lần không mở được nguồn |
| `scanner_invalid_token_total` | Số token không qua kiểm tra kiểu |
| `scanner_records_processed` | Số bản ghi đã xử lý trước khi kết thúc |
| `scanner_read_duration` | Thời gian đọc nguồn |

Đây là tên metric gợi ý cho ứng dụng, không phải metric có sẵn trong Scanner. Hãy giới hạn label có cardinality cao; không dùng full file path hoặc token làm label.

## 11. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ dựa vào `hasNext()` trả `false` để kết luận EOF bình thường | Bỏ sót IOException và coi dữ liệu một phần là đầy đủ | Kiểm tra `ioException()` sau vòng quét |
| Chờ `ioException()` báo lỗi không mở được file | Lỗi mở xảy ra ở constructor | Bắt `FileNotFoundException` tại nơi tạo Scanner |
| Coi `InputMismatchException` là IOException | Trộn lỗi schema với lỗi nguồn | Xử lý riêng lỗi chuyển đổi token |
| Bắt IOException ở nơi gọi `nextInt()` | Scanner thường lưu lỗi nguồn thay vì ném trực tiếp qua thao tác quét | Kiểm tra `ioException()` |
| Kiểm tra `ioException()` trước khi đã đọc hết phần cần đọc | Lỗi có thể chưa xảy ra nên kết quả `null` chưa chứng minh thành công | Chỉ xác nhận sau khi vòng quét kết thúc |
| Xử lý dữ liệu một phần như import hoàn tất | Dữ liệu thiếu nhưng trạng thái hệ thống báo thành công | Chỉ commit trạng thái hoàn tất sau kiểm tra lỗi |
| Retry đọc lại từ đầu mà không idempotent | Ghi trùng các bản ghi đã xử lý | Dùng checkpoint hoặc deduplicate |
| Nghĩ `ioException()` phát hiện mọi byte sequence sai | Decoder có thể thay thế malformed input tùy cấu hình | Dùng `CharsetDecoder` với `REPORT` khi cần |
| Đóng Scanner dùng chung `System.in` | Thành phần khác mất nguồn input | Quản lý ownership tập trung |
| Dùng Scanner từ nhiều thread | Token và vị trí đọc không nhất quán | Một thread sở hữu Scanner |
| Log toàn bộ dữ liệu tại điểm lỗi | Có thể làm lộ dữ liệu nhạy cảm | Log metadata và vị trí, che dữ liệu |
| Dùng Scanner làm lớp timeout cho socket | Scanner không quản lý timeout mạng | Cấu hình timeout ở socket/client |

## 12. Checklist xác nhận kết quả đọc

Trước khi đánh dấu một lần quét là hoàn tất, hãy kiểm tra:

1. Scanner có được tạo thành công không?
2. Charset đã được chỉ định rõ khi đọc byte stream chưa?
3. Vòng quét đã kết thúc do EOF hay do lỗi nguồn?
4. `ioException()` có trả về exception không?
5. Token không hợp lệ đã được xử lý riêng chưa?
6. Có phân biệt `InputMismatchException` với IOException không?
7. Số bản ghi đã đọc có khớp kỳ vọng hoặc metadata nguồn không?
8. Dữ liệu một phần có được đánh dấu rõ không?
9. Có cần rollback, staging hoặc checkpoint không?
10. Retry có idempotent và có giới hạn không?
11. Scanner có được đóng đúng theo ownership không?
12. Log/metric có đủ thông tin mà không làm lộ dữ liệu không?

## 13. Bài tập tự kiểm tra

1. `Scanner.ioException()` trả về loại dữ liệu nào?
2. Khi không có IOException nào từ nguồn, `ioException()` trả về gì?
3. Scanner xử lý thế nào khi `Readable.read()` ném IOException?
4. Vì sao `hasNext()` trả `false` chưa đủ chứng minh đã tới EOF bình thường?
5. Lỗi mở file khác lỗi đọc giữa chừng như thế nào?
6. `InputMismatchException` có được lưu trong `ioException()` không?
7. Khi nào nên kiểm tra `ioException()`?
8. Vì sao không nên xác nhận import thành công ngay khi vòng `hasNext()` kết thúc?
9. Làm thế nào kiểm thử một nguồn `Readable` bị lỗi giữa chừng?
10. Charset và locale khác nhau ở điểm nào?
11. Khi nào cần cấu hình `CharsetDecoder` với `CodingErrorAction.REPORT`?
12. Vì sao retry từ đầu có thể tạo dữ liệu trùng?
13. Ai nên đóng Scanner bọc `System.in`?
14. Scanner có tự cung cấp timeout và retry cho socket không?
15. Nên ghi metric nào để phân biệt lỗi mở, lỗi đọc và token sai?

**Gợi ý đáp án:**

1. Một `IOException` cuối cùng được nguồn `Readable` ném ra, nếu có.
2. `null`.
3. Ghi nhận exception và xem input như đã kết thúc.
4. Vì EOF bình thường và IOException đều có thể làm Scanner không còn token.
5. Lỗi mở phát sinh ở constructor; lỗi đọc xảy ra sau khi nguồn đã được mở.
6. Không. Đây là lỗi chuyển đổi token.
7. Sau khi vòng quét đã kết thúc phần input cần đọc.
8. Vì nguồn có thể đã lỗi giữa chừng và dữ liệu mới chỉ được đọc một phần.
9. Viết `Readable` trả một đoạn ký tự rồi ném IOException ở lần đọc sau.
10. Charset giải mã byte thành ký tự; locale quy định cách diễn giải số và quy ước vùng.
11. Khi dữ liệu byte malformed phải bị từ chối thay vì được decoder thay thế.
12. Vì các bản ghi đã xử lý trước lỗi có thể bị ghi lại lần nữa.
13. Thành phần sở hữu vòng đời standard input của ứng dụng.
14. Không. Timeout/retry thuộc socket hoặc client/giao thức.
15. Open failure, read failure, invalid token, records processed và read duration.

## 14. Tài liệu tham khảo

- [Java SE API — Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html): hành vi khi nguồn ném IOException, `ioException()`, đóng nguồn và các phương thức quét.
- [Java SE API — Readable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Readable.html): hợp đồng đọc ký tự qua `CharBuffer`.
- [Java SE API — IOException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/IOException.html): lỗi I/O checked exception.
- [Java SE API — InputStreamReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStreamReader.html): chuyển byte stream thành character stream theo charset hoặc decoder.
- [Java SE API — CharsetDecoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html): cấu hình hành vi khi gặp malformed/unmappable input.
- [Java SE API — CodingErrorAction](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CodingErrorAction.html): `REPORT`, `REPLACE` và `IGNORE`.

**Ghi nhớ:** Scanner có thể coi IOException từ nguồn như kết thúc input và lưu lỗi để đọc qua `ioException()`. Hãy kiểm tra giá trị này sau vòng quét trước khi xác nhận dữ liệu hoàn chỉnh. Lỗi mở nguồn, lỗi đọc, lỗi chuyển đổi token và lỗi charset là các tình huống khác nhau; xử lý riêng từng loại, quản lý ownership tài nguyên và chỉ commit dữ liệu sau khi đã xác nhận kết quả đọc.
