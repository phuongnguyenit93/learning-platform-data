# Giới hạn kích thước request, payload và kết quả truy vấn

Một request có thể trông nhỏ ở tầng HTTP nhưng tạo ra lượng object rất lớn trong JVM. Ví dụ, một JSON body vài megabyte có thể được chuyển thành hàng trăm nghìn object; một truy vấn trả về hàng trăm nghìn hàng có thể tạo danh sách entity, chuỗi, collection và object liên kết; một file nén nhỏ có thể bung thành dữ liệu lớn hơn nhiều lần. Nếu ứng dụng đọc toàn bộ dữ liệu vào byte array, String, List hoặc object graph trước khi kiểm tra kích thước, heap đã chịu áp lực trước khi giới hạn nghiệp vụ được áp dụng.

**Giới hạn kích thước** là một phần của quản lý heap và cấp phát đối tượng. Ứng dụng cần đặt trần cho request body, payload sau giải nén, số phần tử, kích thước từng trường, file upload, số hàng truy vấn và tổng dữ liệu được giữ đồng thời. Các giới hạn phải được thực thi trước hoặc trong lúc đọc và tạo object, đồng thời kết hợp với giới hạn concurrency, timeout và backpressure.

Bài học thuộc phạm vi **RUNTIME_RESOURCE_MANAGEMENT**: kiểm soát CPU, heap và off-heap, thread, file, socket, connection pool và buffer; theo dõi chỉ số JVM/container để tránh nghẽn hoặc rò rỉ. Trọng tâm ở đây là ngăn một request, một payload hoặc một kết quả truy vấn chiếm quá nhiều bộ nhớ, làm ảnh hưởng đến các công việc khác trong cùng tiến trình.

## 1. Vì sao phải giới hạn kích thước?

Kích thước dữ liệu đầu vào không tương đương trực tiếp với lượng heap mà ứng dụng sử dụng. Một JSON chứa nhiều object nhỏ có thể tạo ra:

- Byte buffer dùng để nhận dữ liệu.
- String và mảng ký tự/byte sau khi giải mã.
- Object cho từng phần tử, field và collection.
- Object trung gian trong quá trình parse, validate, map và deserialize.
- Bản sao dữ liệu khi chuyển từ DTO sang entity hoặc model nghiệp vụ.
- Buffer và object được giữ bởi log, trace, retry queue hoặc tác vụ bất đồng bộ.

Kết quả truy vấn cũng có chi phí tương tự. Một hàng dữ liệu có thể trở thành nhiều object, quan hệ entity, collection và chuỗi. ORM có thể giữ entity trong persistence context; ứng dụng lại sao chép chúng sang DTO hoặc danh sách kết quả. Vì vậy, giới hạn số hàng là cần thiết nhưng chưa đủ nếu mỗi hàng có kích thước biến động lớn.

Không đặt giới hạn có thể dẫn đến:

- Heap tăng đột biến và GC chạy dày hơn.
- Full GC kéo dài hoặc OutOfMemoryError.
- Container bị OOMKilled dù heap chưa chạm Xmx do buffer/native memory tăng.
- Request lớn giữ worker, connection và buffer lâu hơn.
- Queue chứa payload lớn làm backlog trở thành bộ nhớ bị giữ.
- Một tenant hoặc một request chiếm tài nguyên, làm giảm capacity của toàn hệ thống.

Giới hạn kích thước là một phần của admission control: chỉ nhận công việc mà hệ thống có khả năng xử lý trong ngân sách tài nguyên.

## 2. Phân biệt các lớp kích thước

Một payload đi qua nhiều bước và có thể có kích thước khác nhau ở mỗi bước. Nên xác định rõ đang giới hạn đại lượng nào.

| Lớp dữ liệu | Đại lượng cần giới hạn | Ví dụ |
|---|---|---|
| HTTP request | Tổng byte body nhận từ mạng | JSON body, multipart upload |
| Payload sau giải nén | Byte sau khi giải mã content-encoding | Gzip body bung ra lớn hơn nhiều lần |
| Multipart | Tổng byte request, byte mỗi file, số file, kích thước field | Form upload nhiều file |
| Cấu trúc đã parse | Độ sâu lồng nhau, số token, số phần tử, độ dài chuỗi | JSON array rất lớn hoặc object lồng sâu |
| Dữ liệu nghiệp vụ | Số bản ghi, số item trong batch, số trường được phép | Một request tạo tối đa 500 đơn hàng |
| Kết quả truy vấn | Số hàng, byte/row ước lượng, tổng byte, page size | Truy vấn báo cáo |
| Dữ liệu đang giữ | Số request đồng thời và bộ nhớ mỗi request | Nhiều request cùng tải file hoặc parse JSON |

Không dùng số ký tự để thay thế byte. Một chuỗi UTF-8 có thể dùng số byte khác nhau tùy ký tự. Không dùng Content-Length làm bằng chứng duy nhất vì request có thể dùng transfer encoding dạng chunked hoặc header không phản ánh toàn bộ kích thước sau giải nén. Hãy kiểm tra Content-Length để từ chối sớm khi có thể, sau đó vẫn đếm số byte thực tế trong lúc đọc.

## 3. Đặt giới hạn từ đầu vào đến tầng ứng dụng

Giới hạn nên được áp dụng ở nhiều lớp có trách nhiệm rõ ràng:

1. **Reverse proxy hoặc API gateway:** chặn body vượt giới hạn chung trước khi chuyển tiếp vào ứng dụng; áp dụng giới hạn header, thời gian nhận body và tốc độ gửi.
2. **HTTP server/framework:** đặt max request size, multipart size, số phần và giới hạn buffer phù hợp.
3. **Application boundary:** kiểm tra kích thước thực tế khi đọc stream, kể cả khi Content-Length thiếu hoặc không đáng tin.
4. **Parser/deserializer:** giới hạn độ sâu, số token, kích thước chuỗi, số phần tử và kiểu dữ liệu được phép.
5. **Business validation:** giới hạn số item, số bản ghi, số điều kiện lọc hoặc kích thước batch theo nghiệp vụ.
6. **Database/query layer:** giới hạn page size, max rows, thời gian truy vấn và cách lấy dữ liệu.
7. **Concurrency layer:** giới hạn số request nặng được xử lý đồng thời và tổng payload đang được giữ.

Giới hạn ở proxy giúp giảm tải sớm nhưng không thay thế kiểm tra trong ứng dụng. Ứng dụng có thể được gọi nội bộ, chạy sau một gateway khác hoặc nhận body có kích thước không xác định trước. Ngược lại, chỉ kiểm tra ở controller có thể đã quá muộn nếu framework đã đọc toàn bộ body vào bộ nhớ trước khi gọi controller.

Hãy tìm điểm sớm nhất mà hệ thống có thể đếm byte thực tế và đặt giới hạn tại đó. Đồng thời bảo đảm mọi đường vào như HTTP, message consumer, file import và internal API đều tuân theo ngân sách tương ứng.

## 4. Content-Length và giới hạn byte thực tế

Content-Length có thể dùng để từ chối request sớm nếu giá trị lớn hơn giới hạn. Đây là một tối ưu hữu ích, nhưng không đủ để bảo vệ heap:

- Request có thể không gửi Content-Length.
- Body có thể được truyền theo chunked transfer encoding.
- Header có thể không khớp với lượng dữ liệu thực tế do client hoặc intermediary.
- Content-Encoding có thể khiến dữ liệu sau giải nén lớn hơn nhiều so với byte nhận từ mạng.
- Framework có thể buffer hoặc deserialize body trước khi code nghiệp vụ chạy.

Do đó, phải đếm byte trong lúc đọc. Nếu body vượt giới hạn, dừng đọc và trả lỗi phù hợp, thường là HTTP 413 Payload Too Large. Không tiếp tục đọc hết body chỉ để phát hiện request quá lớn nếu việc đó làm tăng tài nguyên hoặc thời gian giữ kết nối.

### 4.1. Ví dụ stream có giới hạn

Với dữ liệu nhỏ có thể được xử lý trong bộ nhớ, một wrapper giới hạn số byte đọc giúp ngăn code phía sau vượt quá ngân sách:

~~~java
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;

final class PayloadTooLargeException extends IOException {
    PayloadTooLargeException(long limit) {
        super("Payload vượt giới hạn " + limit + " byte");
    }
}

final class LimitedInputStream extends FilterInputStream {
    private final long maxBytes;
    private long bytesRead;

    LimitedInputStream(InputStream input, long maxBytes) {
        super(input);
        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes phải không âm");
        }
        this.maxBytes = maxBytes;
    }

    @Override
    public int read() throws IOException {
        if (bytesRead == maxBytes) {
            int extra = in.read();
            if (extra == -1) {
                return -1;
            }
            throw new PayloadTooLargeException(maxBytes);
        }

        int value = in.read();
        if (value != -1) {
            bytesRead++;
        }
        return value;
    }

    @Override
    public int read(byte[] buffer, int offset, int length)
            throws IOException {
        if (buffer == null) {
            throw new NullPointerException("buffer");
        }
        if (offset < 0 || length < 0 || length > buffer.length - offset) {
            throw new IndexOutOfBoundsException();
        }
        if (length == 0) {
            return 0;
        }

        if (bytesRead == maxBytes) {
            int extra = in.read();
            if (extra == -1) {
                return -1;
            }
            throw new PayloadTooLargeException(maxBytes);
        }

        int allowed = (int) Math.min((long) length, maxBytes - bytesRead);
        int count = in.read(buffer, offset, allowed);
        if (count > 0) {
            bytesRead += count;
        }
        return count;
    }

    @Override
    public long skip(long amount) throws IOException {
        if (amount <= 0) {
            return 0;
        }

        byte[] discard = new byte[(int) Math.min(8192L, amount)];
        long skipped = 0;
        while (skipped < amount) {
            int count = read(
                    discard, 0,
                    (int) Math.min((long) discard.length, amount - skipped));
            if (count == -1) {
                break;
            }
            skipped += count;
        }
        return skipped;
    }

    @Override
    public boolean markSupported() {
        return false;
    }

    @Override
    public synchronized void reset() throws IOException {
        throw new IOException("mark/reset không được hỗ trợ");
    }
}
~~~

Wrapper đếm byte khi đọc và thử đọc thêm một byte để phân biệt body đúng bằng giới hạn với body vượt giới hạn. Parser phải đọc đến EOF hoặc ứng dụng phải chủ động kiểm tra phần dữ liệu còn lại; nếu code dừng sau một phần body thì không thể biết phần chưa đọc có vượt giới hạn hay không. Khi sử dụng trong HTTP server, cần phối hợp với cơ chế đóng/drain request body của server để tránh giữ socket hoặc làm sai trạng thái kết nối.

Ví dụ này giới hạn byte đọc qua stream. Nó không giới hạn số object mà parser tạo ra, độ sâu JSON, kích thước sau giải nén hoặc tổng bộ nhớ do nhiều request đồng thời giữ. Các giới hạn đó cần được áp dụng riêng.

## 5. Kiểm soát dữ liệu nén và giải nén

Nếu request dùng gzip hoặc một content encoding khác, giới hạn byte trên mạng không đủ. Một payload nén nhỏ có thể giải nén thành dữ liệu rất lớn, tạo ra áp lực heap hoặc CPU.

Hãy áp dụng ít nhất hai giới hạn:

- **Compressed-byte limit:** số byte nhận từ mạng hoặc sau khi giải mã transfer framing nhưng trước khi giải nén content.
- **Decompressed-byte limit:** số byte đầu ra sau giải nén mà parser có thể tiêu thụ.

Có thể thêm giới hạn tỷ lệ giải nén và thời gian xử lý. Tỷ lệ cao không tự động là tấn công, nhưng kết hợp với payload lớn và thời gian giải nén kéo dài có thể tạo rủi ro. Đặt giới hạn theo workload hợp lệ và từ chối khi vượt ngân sách.

Luồng xử lý nên đếm byte ở cả hai phía:

~~~text
HTTP body
   |
   v
Giới hạn byte nhận từ mạng
   |
   v
Giải nén có giới hạn đầu ra
   |
   v
Giới hạn cấu trúc parser
   |
   v
Validate nghiệp vụ và xử lý
~~~

Không gọi hàm giải nén tạo toàn bộ byte array trước rồi mới kiểm tra độ dài. Hãy đọc theo stream, giới hạn đầu ra trong khi giải nén và dừng ngay khi vượt ngưỡng.

## 6. Giới hạn cấu trúc payload sau khi parse

Giới hạn tổng byte vẫn chưa đủ để kiểm soát số object. Một JSON nhỏ có thể chứa nhiều phần tử rỗng hoặc cấu trúc lồng sâu; parser có thể tạo lượng object lớn so với kích thước nguồn.

Nên kiểm soát:

- Độ sâu lồng nhau tối đa.
- Tổng số token hoặc node được parse.
- Số phần tử tối đa trong array/list.
- Số field tối đa trong object.
- Độ dài tối đa của từng string và tên field.
- Kích thước số hoặc giá trị text nếu parser có thể giữ biểu diễn lớn.
- Số file và số field multipart.
- Kiểu dữ liệu được phép và các trường không được chấp nhận.

Parser JSON có thể cung cấp cấu hình giới hạn nesting depth, string length, number length hoặc stream constraints tùy thư viện và phiên bản. Cần kiểm tra khả năng của parser đang dùng. Nếu parser không có giới hạn cần thiết, hãy dùng streaming parser hoặc lớp đếm token trước khi materialize thành object graph.

Không nên deserialize trực tiếp một payload tùy ý thành graph phức tạp rồi mới kiểm tra số phần tử. Hãy xác thực cấu trúc trong quá trình parse hoặc đọc thành từng phần nhỏ.

### 6.1. Giới hạn theo nghiệp vụ

Kích thước byte không thay thế giới hạn nghiệp vụ. Ví dụ, một API tạo đơn hàng theo lô có thể giới hạn:

- Tối đa 200 đơn hàng trong một request.
- Tối đa 100 dòng hàng cho mỗi đơn.
- Tối đa 64 KiB cho một ghi chú.
- Tối đa 20 trường lọc trong một truy vấn.
- Tối đa 50 mã định danh trong một thao tác bulk lookup.

Các giới hạn giúp dự đoán số object và lượng công việc. Nên đặt cả giới hạn từng phần tử và giới hạn tổng, vì một request có thể chứa nhiều phần tử nhỏ nhưng cộng lại vẫn vượt ngân sách.

## 7. Giới hạn multipart và file upload

Upload cần nhiều loại giới hạn đồng thời:

| Giới hạn | Mục đích |
|---|---|
| Tổng request bytes | Chặn toàn bộ multipart body quá lớn |
| Per-file bytes | Giới hạn kích thước từng file |
| Số file tối đa | Tránh một request tạo quá nhiều file |
| Số field và kích thước field | Tránh form có quá nhiều metadata hoặc field lớn |
| Header/part metadata | Giới hạn tên file, content type và header của từng part |
| Thời gian nhận body | Tránh giữ socket và worker quá lâu |
| Dung lượng lưu tạm | Bảo vệ disk hoặc vùng lưu trữ tạm |

Không mặc định upload sẽ được ghi xuống disk. Một số framework có thể giữ file nhỏ trong memory hoặc buffer một phần trước khi chuyển sang disk. Kiểm tra cấu hình threshold, temporary directory, quota disk và cách cleanup file tạm.

Với file lớn, nên stream trực tiếp đến vùng lưu trữ có quota thay vì đọc toàn bộ vào byte array. Có thể ghi vào file tạm hoặc object storage theo chunk, tính checksum trong lúc truyền và chỉ xác nhận hoàn tất khi toàn bộ dữ liệu hợp lệ. Nếu upload thất bại, phải xóa file tạm và giải phóng buffer theo đúng vòng đời.

Đừng tin tên file, phần mở rộng hoặc Content-Type do client gửi để quyết định nội dung an toàn. Kiểm tra loại dữ liệu theo nhu cầu nghiệp vụ, giới hạn giải nén archive nếu ứng dụng xử lý zip/tar, và giới hạn số entry cũng như tổng byte sau giải nén.

## 8. Giới hạn số hàng và kích thước kết quả truy vấn

Truy vấn không giới hạn có thể đưa quá nhiều dữ liệu vào heap. Một trang kết quả có thể gồm entity, DTO, String, collection và quan hệ được ORM tải thêm. Giới hạn số hàng là lớp bảo vệ cơ bản:

~~~sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = ?
ORDER BY created_at DESC, id DESC
LIMIT ?;
~~~

Ứng dụng cần kiểm tra page size do client gửi và áp dụng maximum page size ở server. Không cho client yêu cầu một page size tùy ý lớn chỉ vì tham số có kiểu integer.

### 8.1. Phân trang có giới hạn

Một API phân trang nên có:

- Page size mặc định và page size tối đa.
- Thứ tự sắp xếp ổn định, có khóa phân biệt duy nhất làm tie-breaker.
- Bộ lọc có giới hạn số lượng và kích thước.
- Projection chỉ lấy cột cần thiết.
- Giới hạn thời gian truy vấn và số hàng trả về.
- Cơ chế tiếp tục trang không yêu cầu materialize toàn bộ tập kết quả.

Offset pagination dễ hiểu nhưng offset rất lớn có thể làm database phải quét hoặc bỏ qua nhiều hàng trước khi trả trang. Với tập dữ liệu lớn hoặc tăng liên tục, keyset pagination thường phù hợp hơn:

~~~sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = ?
  AND (created_at, id) < (?, ?)
ORDER BY created_at DESC, id DESC
LIMIT ?;
~~~

Cursor tiếp theo mang giá trị của hàng cuối trang trước. Điều kiện và cú pháp tuple phụ thuộc database; có thể viết thành biểu thức so sánh nhiều cột nếu hệ quản trị không hỗ trợ cú pháp trên. Thứ tự phải ổn định và có index phù hợp để tránh quét dữ liệu quá rộng.

### 8.2. Không dùng LIMIT thay cho mọi giới hạn

LIMIT giới hạn số hàng trả về nhưng không đảm bảo mỗi hàng nhỏ. Một cột BLOB, JSON lớn hoặc text dài có thể khiến một trang nhỏ vẫn chiếm nhiều heap. Hãy:

- Chỉ chọn các cột cần thiết, tránh SELECT *.
- Không tải BLOB/CLOB nếu màn hình chỉ cần metadata.
- Đặt giới hạn kích thước trường ở tầng ghi dữ liệu nếu nghiệp vụ cho phép.
- Stream nội dung lớn thay vì materialize thành String hoặc byte array.
- Giới hạn tổng byte hoặc tổng nội dung được xử lý khi xuất báo cáo.

Nếu cần tải file lớn, trả metadata và một luồng tải riêng có giới hạn thay vì nhúng toàn bộ nội dung vào kết quả truy vấn thông thường.

### 8.3. ORM và persistence context

Các ORM có thể giữ entity trong persistence context hoặc first-level cache. Dù truy vấn có page size, code có thể vô tình gom nhiều trang vào một List hoặc giữ entity lâu trong một transaction.

Khi xử lý dữ liệu lớn:

- Dùng projection/DTO nếu không cần entity đầy đủ.
- Giới hạn page size và xử lý từng trang rồi giải phóng tham chiếu.
- Với ORM có persistence context dài, cân nhắc clear/detach theo API và ranh giới transaction phù hợp.
- Tránh eager loading quan hệ không cần thiết gây N+1 hoặc object graph lớn.
- Kiểm tra driver và ORM có thực sự stream/fetch theo batch hay vẫn buffer toàn bộ.

Một API Stream trong Java không tự động có nghĩa dữ liệu được tải từng hàng từ database. Driver có thể buffer kết quả, ORM có thể giữ entity trong context và code phía ứng dụng có thể gọi collect(toList()). Cần kiểm tra hành vi thực tế của driver, fetch size, cursor và transaction.

## 9. Đọc kết quả theo batch hoặc streaming

Khi xử lý hàng trăm nghìn bản ghi, nên chia thành batch hữu hạn hoặc đọc theo cursor thay vì tạo một List khổng lồ.

Mô hình batch:

~~~java
int pageSize = 500;
long cursor = 0L;

while (true) {
    List<OrderRow> page = repository.fetchAfter(cursor, pageSize);
    if (page.isEmpty()) {
        break;
    }

    for (OrderRow row : page) {
        process(row);
        cursor = row.id();
    }
}
~~~

Ví dụ minh họa keyset pagination theo ID tăng dần. Repository phải thực sự giới hạn số hàng và dùng điều kiện ID lớn hơn cursor; thứ tự và cursor phải phù hợp với nghiệp vụ. Nếu xử lý lỗi giữa batch, cần xác định điểm checkpoint và tính idempotent để chạy lại an toàn.

Với streaming result, giữ cursor, statement và connection mở trong thời gian đọc. Cần đóng chúng bằng try-with-resources, đặt query timeout và tránh để luồng downstream chậm giữ connection vô hạn. Một pipeline streaming vẫn có thể tạo backlog nếu consumer chậm hơn producer; dùng queue có giới hạn hoặc backpressure.

Không nên:

~~~java
List<OrderRow> allRows = repository.fetchAll();
byte[] report = serialize(allRows);
return report;
~~~

Đoạn code trên giữ toàn bộ hàng và kết quả serialize trong heap cùng lúc. Với báo cáo lớn, đọc theo batch và ghi từng phần ra OutputStream hoặc file tạm; chỉ giữ một lượng dữ liệu hữu hạn trong bộ nhớ.

## 10. Ước lượng ngân sách heap cho request và query

Một mô hình ước lượng đơn giản:

\[
\text{Heap held by work}
\approx
\text{concurrency}
\times
\text{retained bytes per work}
\]

Trong đó retained bytes per work nên được đo bằng heap profiling hoặc thử tải đại diện. Không dùng kích thước body trên mạng làm giá trị thay thế vì parser và object graph có overhead.

Ví dụ giả sử:

- Một request JSON 1 MiB tạo ra khoảng 4 MiB object và dữ liệu trung gian.
- Cho phép tối đa 20 request loại này chạy đồng thời.
- Phần heap tham khảo cho nhóm request là khoảng 80 MiB.

Đây chỉ là phép ước lượng ban đầu. Cần cộng buffer nhận dữ liệu, response, cache, thread context, object dùng chung và overhead của framework; cũng cần xem p95/p99 kích thước request chứ không chỉ trung bình.

Với truy vấn:

\[
\text{Query result memory}
\approx
\text{rows materialized}
\times
\text{retained bytes per row}
\]

Nếu mỗi hàng sau mapping giữ trung bình 2 KiB và một trang có 500 hàng, phần dữ liệu hàng có thể khoảng 1 MiB cho một query đang xử lý. Nếu 30 query như vậy chạy đồng thời và mỗi request giữ một trang, phần dữ liệu tham khảo khoảng 30 MiB. Quan hệ entity, collection, duplicate object và buffer có thể làm mức thực tế cao hơn.

Hãy tính ngân sách theo tổng công việc đồng thời, không chỉ theo một request đơn lẻ. Một giới hạn 10 MiB/request có thể vẫn nguy hiểm nếu hàng trăm request được phép xử lý cùng lúc.

## 11. Kết hợp giới hạn kích thước với concurrency và timeout

Giới hạn body hoặc page size giúp giảm chi phí mỗi công việc, nhưng không đủ nếu số công việc đồng thời không bị giới hạn. Nên kết hợp:

- Max request body bytes.
- Max decompressed bytes.
- Max số phần tử hoặc hàng.
- Max page size và batch size.
- Max concurrent request nặng.
- Giới hạn queue theo số phần tử và tổng byte.
- Timeout nhận body, parse, query và xử lý.
- Rate limit theo client hoặc tenant.

Ví dụ, một endpoint import có thể cho phép body tối đa 5 MiB, tối đa 1.000 record, nhưng chỉ cho phép 4 import đồng thời trên mỗi instance. Request thứ năm có thể bị từ chối sớm hoặc đưa vào queue nhỏ có giới hạn.

Không giữ payload lớn trong queue chỉ để chờ worker. Nếu cần xếp hàng lâu, hãy lưu dữ liệu vào storage có quota và đưa metadata/đường dẫn vào queue. Kiểm soát vòng đời file/object storage và thời gian hết hạn để tránh chuyển rò rỉ từ heap sang disk.

Timeout phải bao gồm thời gian đọc, parse, chờ tài nguyên và truy vấn theo deadline nghiệp vụ. Nếu chỉ đặt query timeout mà request vẫn giữ worker và payload trong lúc chờ, heap và thread vẫn bị chiếm. Khi timeout hoặc client ngắt kết nối, hủy công việc có thể hủy an toàn, đóng cursor/stream và giải phóng tài nguyên.

## 12. Hành vi khi vượt giới hạn

Ứng dụng cần phản hồi nhất quán và dễ chẩn đoán khi dữ liệu vượt ngân sách:

| Tình huống | Hành vi phù hợp |
|---|---|
| HTTP body vượt max bytes | Từ chối sớm, thường trả 413 Payload Too Large |
| Multipart có file quá lớn | Từ chối upload, xóa dữ liệu tạm đã tạo |
| JSON quá sâu hoặc quá nhiều phần tử | Trả lỗi validation rõ ràng, không tiếp tục materialize |
| Page size vượt maximum | Từ chối hoặc chuẩn hóa về mức tối đa theo hợp đồng API |
| Query vượt max rows/timeout | Dừng truy vấn, đóng cursor/statement/connection đúng vòng đời |
| Queue byte budget đầy | Backpressure, từ chối hoặc lưu bền vững theo nghiệp vụ |
| Concurrency budget hết | Trả lỗi quá tải có thể retry hoặc đưa vào queue hữu hạn |

Không tự động retry request quá lớn. Retry cùng payload sẽ lặp lại chi phí và không làm dữ liệu nhỏ đi. Với lỗi quá tải tạm thời, nếu cho phép retry, cung cấp tín hiệu retry phù hợp và khuyến nghị backoff; không retry vô hạn.

Lỗi trả về cho client không nên chứa stack trace, tên class nội bộ hoặc chi tiết cấu hình. Log nội bộ có thể ghi loại giới hạn bị vượt, giá trị quan sát được và ngưỡng cấu hình, nhưng tránh ghi toàn bộ payload hoặc dữ liệu nhạy cảm.

## 13. Đo lường và cảnh báo

Để biết giới hạn có phù hợp hay không, theo dõi cả kích thước dữ liệu lẫn tác động lên runtime.

| Nhóm | Metric gợi ý |
|---|---|
| Request | Body bytes, decompressed bytes, số request bị từ chối do size |
| Parser | Số token/node, độ sâu tối đa, phần tử/field, parse duration |
| Multipart | Tổng bytes, file count, bytes/file, dung lượng file tạm |
| Query | Rows returned, page size, bytes/row ước lượng, query duration, timeout |
| Concurrency | Request nặng active, import active, query active |
| Queue | Queue depth, queued bytes, tuổi phần tử lâu nhất, rejection |
| Heap | Allocation rate, heap used/committed, live heap sau GC, GC pause |
| Container | RSS/working set, memory limit, OOM/restart, CPU throttling |

Nên ghi histogram cho request bytes, payload bytes, page size, rows returned và query duration. Histogram giúp thấy p95/p99 và phân bố dữ liệu; giá trị trung bình có thể che khuất một nhóm request rất lớn.

Đặt cảnh báo khi:

- Tỷ lệ request bị từ chối do kích thước tăng bất thường.
- Kích thước p95/p99 tiến gần giới hạn thường xuyên.
- Queue byte hoặc tuổi phần tử tăng liên tục.
- Allocation rate, live heap sau GC hoặc RSS tăng theo workload.
- Query duration, connection pending hoặc timeout tăng cùng lúc với page size.
- Nhiều request lớn chạy đồng thời làm latency của request nhỏ tăng.

Không đưa user ID, request ID, tên file tự do hoặc giá trị payload vào nhãn metric vì cardinality cao. Dùng route template, operation, tenant tier hoặc loại dữ liệu đã chuẩn hóa; chi tiết từng request nên tra cứu qua trace/log có kiểm soát.

## 14. Quy trình thiết lập giới hạn

Có thể xây dựng bộ giới hạn theo các bước sau:

1. **Liệt kê đường dữ liệu:** HTTP, upload, message, batch import, query, report và internal API.
2. **Đo kích thước thực tế:** thu thập phân bố body bytes, decompressed bytes, số phần tử, page size, rows và kích thước trường.
3. **Đo hệ số mở rộng heap:** dùng JFR/heap profiler để so sánh byte đầu vào với allocation và retained memory sau parse/mapping.
4. **Xác định ngân sách tổng:** xem heap, native/off-heap, RSS, số request đồng thời, worker, queue và headroom.
5. **Đặt giới hạn nhiều lớp:** gateway, server, stream reader, parser, validation, query layer và concurrency.
6. **Chọn hành vi quá giới hạn:** từ chối, backpressure, pagination, streaming hoặc lưu bền vững theo yêu cầu nghiệp vụ.
7. **Thử tải dữ liệu biên:** payload đúng ngưỡng, lớn hơn một byte, chunked body, compressed body, JSON sâu, array lớn, multipart nhiều file và query nhiều hàng.
8. **Thử tải đồng thời:** nhiều request kích thước lớn chạy cùng lúc, kết hợp request nhỏ và tác vụ nền.
9. **Quan sát heap/container:** kiểm tra allocation rate, live heap, GC, RSS, queue và latency; điều chỉnh ngưỡng dựa trên số liệu.
10. **Ghi rõ hợp đồng API:** công bố giới hạn request, page size, số item và phản hồi khi vượt ngưỡng.

Khi kiểm thử giới hạn byte, phải xác minh cả trường hợp body có Content-Length và không có Content-Length. Với dữ liệu nén, kiểm tra giới hạn trước và sau giải nén. Với query, kiểm tra cả page size lẫn cột có dữ liệu lớn.

## 15. Những sai lầm thường gặp

1. **Chỉ kiểm tra Content-Length:** bỏ sót chunked body, header thiếu hoặc dữ liệu sau giải nén.
2. **Đọc toàn bộ body rồi mới kiểm tra:** heap đã bị cấp phát trước khi giới hạn có hiệu lực.
3. **Dùng số ký tự thay cho byte:** dữ liệu đa byte khiến kích thước thực tế khác dự kiến.
4. **Chỉ giới hạn compressed bytes:** payload có thể bung ra lớn hơn nhiều lần.
5. **Chỉ giới hạn số hàng:** một hàng có thể chứa BLOB hoặc JSON lớn.
6. **Dùng LIMIT nhưng sau đó gom mọi trang vào một List:** tổng heap vẫn tăng theo toàn bộ tập dữ liệu.
7. **Tin rằng Stream API luôn stream từ database:** driver hoặc ORM có thể buffer kết quả; cần xác minh fetch/cursor behavior.
8. **Queue chỉ giới hạn số phần tử:** payload có kích thước biến động có thể làm tổng byte vượt ngân sách.
9. **Không giới hạn concurrency:** nhiều request hợp lệ riêng lẻ vẫn có thể làm heap cạn khi chạy đồng thời.
10. **Không đóng cursor, stream hoặc file tạm:** giới hạn bộ nhớ đúng nhưng tài nguyên ngoài heap vẫn bị giữ.
11. **Retry request quá lớn:** lặp lại cùng chi phí và có thể khuếch đại quá tải.
12. **Không kiểm tra dữ liệu biên:** body đúng ngưỡng, lớn hơn một byte hoặc multipart nhiều phần có thể đi qua đường code khác.

## 16. Tiêu chí hoàn thành

Một hệ thống giới hạn kích thước đáng tin cậy cần đáp ứng:

- Có giới hạn tổng byte cho request và giới hạn riêng cho dữ liệu sau giải nén.
- Body được đếm byte thực tế khi đọc; Content-Length chỉ là kiểm tra sớm.
- Parser có giới hạn độ sâu, số token, số phần tử và độ dài trường phù hợp.
- Multipart có giới hạn tổng body, từng file, số file, field và dung lượng lưu tạm.
- API nghiệp vụ giới hạn số item, kích thước batch và page size.
- Query giới hạn số hàng, chỉ lấy cột cần thiết và có timeout.
- Kết quả lớn được xử lý theo batch hoặc streaming; cursor/stream/connection được đóng đúng vòng đời.
- Queue được giới hạn theo số phần tử và tổng byte; concurrency của công việc nặng có trần.
- Hành vi từ chối hoặc backpressure rõ ràng, có metric và log đủ để điều tra.
- Load test xác nhận heap, GC, RSS, latency và connection pool vẫn trong ngân sách khi nhiều request lớn chạy đồng thời.

Giới hạn request, payload và kết quả truy vấn giúp ứng dụng kiểm soát lượng dữ liệu đi vào heap trước khi object graph và buffer tăng vượt dự kiến. Khi đếm byte thực tế, giới hạn cấu trúc parser, phân trang hoặc stream kết quả, đồng thời giới hạn concurrency và queue, hệ thống có thể xử lý dữ liệu lớn trong ngân sách có thể dự đoán và bảo vệ các request khác khỏi bị ảnh hưởng.
