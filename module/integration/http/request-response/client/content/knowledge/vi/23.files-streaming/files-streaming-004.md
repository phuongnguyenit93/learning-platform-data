# Giới hạn dung lượng, kiểm tra Content-Type và tên file từ máy chủ

Một HTTP client tải hóa đơn từ Billing API:

~~~http
GET /api/invoices/inv-682/document HTTP/1.1
Host: billing.example
Accept: application/pdf
Authorization: Bearer <access-token>
~~~

Server trả về `200 OK` kèm `Content-Type: application/pdf`, `Content-Length: 1048576` và `Content-Disposition: attachment; filename="invoice.pdf"`. Nếu ứng dụng tin hoàn toàn những header này rồi ghi thẳng response body vào đường dẫn lấy từ `filename`, nó có thể bị tấn công bằng **file lớn hơn khai báo, nội dung khác loại, tên file chứa traversal, file giả dạng, hoặc việc ghi đè file hợp lệ**. Các lỗi này không chỉ gây vấn đề bảo mật: stream không được đóng, disk đầy, connection pool cạn và việc tải một nửa file bị coi là thành công đều có thể gây sự cố vận hành.

Bài thuộc chương **File và streaming** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Trong mục tiêu thiết kế HTTP client đáng tin cậy (URI, header, method, response, xác thực, timeout, retry, kết nối, quan sát và kiểm thử lỗi mạng), chúng ta tập trung vào ba quyết định khi nhận file từ máy chủ: **giới hạn dung lượng**, **kiểm tra Content-Type** và **xử lý tên file do server cung cấp**. Ví dụ sử dụng JDK `HttpClient`, Spring `RestClient` và `WebClient`, với chính sách kiểm thử và lưu trữ phù hợp môi trường production.

> **Nguyên tắc:** Header HTTP chỉ là **metadata được khai báo**. Không lấy `Content-Length` làm bằng chứng số byte thực nhận, không lấy `Content-Type` hoặc đuôi file làm bằng chứng duy nhất về nội dung, và **không bao giờ dùng nguyên tên file trong `Content-Disposition` làm đường dẫn lưu trữ**. Đọc theo luồng với byte budget, xác minh payload, lưu tạm trong khu vực riêng rồi mới công bố file.

Các địa chỉ `*.example`, tên hóa đơn và thông số dung lượng đều là ví dụ. Giả định Java 17+, Spring Framework 6.1+/WebFlux và những thư viện HTTP tương ứng; cần đối chiếu chữ ký API theo phiên bản thực tế.

## 1. Threat model của một response file

Nguồn rủi ro không nhất thiết là một kẻ tấn công kiểm soát trực tiếp Billing API. Response có thể đi qua CDN, proxy, object storage, endpoint nhận upload từ bên thứ ba, hoặc một service đã bị khai thác. **Client không được chuyển quyền tin cậy cho bất cứ header nào chỉ vì kết nối sử dụng HTTPS**: TLS xác minh máy chủ và bảo vệ đường truyền, không chứng minh nội dung máy chủ cung cấp là an toàn cho file system hoặc trình xem file.

~~~mermaid
flowchart TD
    A["Business request: tải invoice PDF"] --> B["HTTPS Billing response"]
    B --> C{"HTTP status/headers hợp lệ?"}
    C -->|Không| X["Dừng, đóng stream, phân loại lỗi"]
    C -->|Có| D["Đọc body từng chunk với byte quota"]
    D --> E{"Đủ byte, không quá limit?"}
    E -->|Không| X
    E -->|Có| F["Kiểm MIME + signature/format + policy"]
    F -->|Không| X
    F -->|Có| G["Quarantine/temp file ở directory được kiểm soát"]
    G --> H["Atomic publish + safe generated name"]
    H --> I["Lưu metadata, kiểm quyền truy cập"]
~~~

### 1.1. Bốn cách response đánh lừa người nhận

| Trường hợp | Response có thể khai báo | Nguy cơ nếu client tin mù quáng |
| --- | --- | --- |
| Khai nhỏ, gửi lớn | `Content-Length: 1048576` nhưng body thực tế khác hoặc không khai size | Heap/disk đầy nếu không có giới hạn khi đọc |
| Đánh tráo MIME | `Content-Type: application/pdf` nhưng body là HTML/ZIP/script | Parser/preview không phù hợp, nguy cơ thực thi nội dung |
| Tên file độc hại | `filename="../../config.yml"` hoặc `filename="invoice.exe"` | Traversal, ghi đè, file nguy hiểm |
| Body bị cắt | Server đóng socket trước EOF / gửi sai framing | File thiếu byte vẫn bị publish như thành công |

**Ranh giới phạm vi:** client chịu trách nhiệm tiếp nhận và lưu file an toàn; bên tiêu thụ file (PDF viewer, image renderer, ZIP extractor, email attachment service) còn phải áp dụng chính sách xử lý riêng. Một file có magic bytes hợp lệ vẫn có thể chứa nội dung độc hại.

## 2. Bảng quyết định trước khi nhận file

Thay vì viết một method `download(String url)` không biết loại dữ liệu, hãy thiết kế **operation contract**:

| Thông số | Ví dụ hóa đơn PDF | Quy tắc |
| --- | --- | --- |
| Endpoint | `GET https://billing.example/api/invoices/{id}/document` | Origin/path cố định, ID validate |
| HTTP status | `200 OK` | `206 Partial Content` chỉ khi dùng range resume có kiểm soát |
| Media type | `application/pdf` | Allowlist exact type; tham số charset không làm đổi bản chất |
| Max body bytes | 10 MiB = 10 × 1024 × 1024 | Enforcement cả trước đọc và trong vòng đọc |
| Content-Encoding | `identity` hoặc không khai | Reject gzip/br nếu pipeline chưa định nghĩa giới hạn giải nén |
| Tên file | Metadata gợi ý từ `Content-Disposition` | Không làm storage path |
| Storage | Private staging directory + generated ID | Không overwrite, không lưu thẳng webroot |
| Integrity | SHA-256 hoặc expected digest từ nguồn tin cậy khi có | Không tin một checksum tùy ý cùng response là xác thực nguồn |
| Timeout | Connect, response, read idle và total budget | Không để stream đọc vô thời hạn |
| Failure policy | Xóa temp, đóng body, báo lỗi | Không publish partial file |

**MiB khác MB:** 10 MiB = 10.485.760 bytes; 10 MB thập phân = 10.000.000 bytes. Chính sách và metrics phải dùng rõ đơn vị để tránh “tăng limit” ngoài ý muốn.

## 3. Ba loại độ lớn không nên đánh đồng

Một response file có thể xuất hiện ít nhất ba kích thước:

1. **Kích thước được khai trong HTTP header** — `Content-Length` khi hợp lệ.
2. **Số byte thực sự được truyền/đọc bởi application** — phụ thuộc transport và xử lý `Content-Encoding`.
3. **Kích thước sau xử lý** — khi decompress ZIP, gzip, image decode, PDF render hoặc convert tài liệu.

~~~text
         Content-Length (header, tùy có)
                     |
                     v
HTTP framing -> encoded representation bytes -> optional decompression
                     |                                |
                     v                                v
             network/body budget               decoded bytes budget
                                                      |
                                                      v
                                             parser output/render memory
~~~

| Thước đo | Ví dụ | Nên đặt limit? |
| --- | --- | --- |
| Network/representation bytes | Response dùng HTTP chunked truyền 8 MiB | Có, theo số byte đã đọc từ stream |
| Decoded payload bytes | gzip 2 MiB giải thành 200 MiB | Có, giới hạn **sau giải nén** |
| ZIP entries tổng | File ZIP 5 MiB giải ra 1 GiB | Có, tổng entries/size/depth/ratio |
| Image pixels | PNG 1 MiB nhưng render 25.000 × 25.000 pixels | Có, dimensions/pixels và parser memory |
| PDF trang/objects/scripts | PDF 3 MiB với cấu trúc phức tạp | Có, parser limits và sandbox/timeout |
| Storage quota | Một file 9 MiB nhưng 10.000 downloads đồng thời | Có, quota toàn instance/tenant/volume |

**Giới hạn một file 10 MiB không đủ** để bảo vệ 1.000 concurrent downloads. Cần thêm concurrency limit, disk quota, số files/tenant và backpressure.

## 4. Content-Length: kiểm sớm được, nhưng không đủ

`Content-Length` là kích thước được khai trong **bytes** theo HTTP semantics. Trong một response hợp lệ với `Content-Length`, HTTP framing có quy tắc về đúng số bytes; nhưng client không được dựa vào một giá trị header để bỏ giới hạn trên stream, vì:

- Header có thể **vắng mặt**, ví dụ response truyền theo HTTP/1.1 chunked hoặc cơ chế framing khác.
- Header có thể bị upstream/proxy sinh sai hoặc bị parse bất thường; HTTP engine có thể báo lỗi framing.
- Response có thể bị ngắt giữa body; không được publish file một phần.
- Nếu có `Content-Encoding` hoặc giải nén trong HTTP stack, số byte ở layer ứng dụng có thể **khác số byte được khai**.
- Kích thước sau unzip/parse có thể lớn hơn rất nhiều so với representation bytes.

### 4.1. Những response cần phân biệt

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 1048576
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Transfer-Encoding: chunked
~~~

~~~http
HTTP/2 200
content-type: application/pdf
~~~

Ở ví dụ HTTP/1.1 chunked, `Content-Length` thường không được gửi cùng `Transfer-Encoding` và các chunks dùng framing riêng. HTTP/2 không dùng HTTP/1.1 `Transfer-Encoding: chunked`; kích thước body không nhất thiết được công bố trước. Cả ba trường hợp đều phải có **hạn mức số byte thực nhận**.

### 4.2. Không dùng một `Content-Length` bất thường để cấp phát array

~~~java
// ANTI-PATTERN: kích thước do peer khai báo có thể quá lớn/sai.
long length = response.headers()
        .firstValueAsLong("Content-Length")
        .orElse(0);

byte[] allBytes = new byte[(int) length]; // Tràn ép kiểu/OOME.
~~~

Ngay cả khi header hợp lệ, `(int) length` có thể tràn; nếu header absent, `orElse(0)` cũng không có nghĩa file rỗng. Không dùng `ByteArrayOutputStream` hay `BodyHandlers.ofByteArray()` cho file kích thước chưa được kiểm soát nếu cần **hard cap ngay trong quá trình nhận**.

### 4.3. Hai chốt giới hạn dung lượng

1. **Early rejection:** Nếu `Content-Length` hợp lệ và lớn hơn limit, đóng response body và từ chối **trước khi ghi file**.
2. **Streaming enforcement:** Với **mọi response**, cộng từng `n` bytes thực đọc vào bộ đếm và dừng **trước khi vượt limit**, kể cả khi header thiếu/khai nhỏ.

Với contract chỉ chấp nhận identity encoding và body không bị transform, có thể so `actualBytes == declaredBytes` sau EOF như một kiểm tra nhất quán bổ sung. Sự khác biệt phải coi là lỗi/truncated response, nhưng **không được dùng so sánh đó thay parser/framing validation**.

## 5. Streaming: giới hạn ngay khi đọc, không đợi sau khi lưu

Khác biệt giữa hai cách tải:

~~~java
// KHÔNG phù hợp cho file chưa biết size/hard cap:
byte[] bytes = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray()).body();
if (bytes.length > maxBytes) {
    throw new IllegalArgumentException("Too large"); // Quá muộn.
}
~~~

~~~java
// Hướng streaming: response headers có trước khi đọc hết body.
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    // Kiểm status/headers trước; đọc theo các chunk hữu hạn.
    // Dừng trước khi vượt maxBytes và bảo đảm close body.
}
~~~

JDK `BodyHandlers.ofInputStream()` trả về response sau khi có headers, **không đợi toàn body tải xong**. Caller phải đọc tới EOF hoặc **đóng `InputStream`** để giải phóng tài nguyên HTTP exchange; đóng sớm có thể khiến connection không được reuse (đây là cái giá cần chấp nhận để giới hạn rủi ro).

### 5.1. Hàm copy có hard cap, không overflow số byte

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public final class BoundedCopy {
    private BoundedCopy() {}

    public static long copy(
            InputStream source, OutputStream target, long maxBytes)
            throws IOException {
        if (maxBytes < 1) {
            throw new IllegalArgumentException("maxBytes must be positive");
        }

        byte[] buffer = new byte[64 * 1024];
        long total = 0;
        while (true) {
            int n = source.read(buffer);
            if (n == -1) {
                break;
            }
            if (n == 0) {
                continue;
            }
            // So với phần còn lại để tránh total + n bị overflow.
            if ((long) n > maxBytes - total) {
                throw new IOException(
                        "Download exceeds maximum allowed bytes");
            }
            target.write(buffer, 0, n);
            total += n;
        }
        return total;
    }
}
~~~

Đặc điểm:

- Memory cho buffer có kích thước **cố định**, không tăng theo file.
- Chỉ ghi chunk khi vẫn trong ngân sách, không ghi thêm byte vượt ngưỡng.
- So sánh `maxBytes - total` tránh cộng số lớn rồi tràn `long`.
- Caller chịu trách nhiệm **đóng source, sink** và xóa temp nếu có exception.
- Nếu `InputStream.read` trả `0` liên tiếp bất thường, code chưa có bộ đếm idle hay deadline; production phải thêm deadline/transport read-timeout và test slow stream.

**Không** dùng `source.transferTo(output)` rồi kiểm file size sau khi method trả về: lúc đó nguồn có thể đã gửi hàng chục GiB.

### 5.2. Đặt cap bao gồm cả phần được đọc để nhận diện file

Nếu code đọc 8 bytes signature trước khi gọi `BoundedCopy.copy`, cần trừ 8 bytes khỏi ngân sách hoặc đếm qua một wrapper/stream duy nhất. Đừng vô tình cho phép `maxBytes + signaturePeekBytes`. Cách dễ audit hơn là **ghi toàn bộ tới temp bằng bounded copy**, sau đó mở lại **temp file đã giới hạn dung lượng** để kiểm signature; overhead I/O nhỏ là chấp nhận được với file 10 MiB.

## 6. Content-Encoding, compression và decompression bombs

`Content-Encoding` mô tả content coding của representation, ví dụ:

~~~http
Content-Encoding: gzip
Content-Type: application/pdf
~~~

Các lớp cần phân biệt:

- **Transfer framing**: chunked, DATA frames trong HTTP/2, v.v. không đồng nghĩa nén payload.
- **Content-Encoding**: gzip/br/deflate có thể biến payload representation cần giải nén để dùng.
- **File format compression**: ZIP hoặc PNG/PDF bên trong response có cấu trúc/nén riêng, không phụ thuộc `Content-Encoding`.

Nếu HTTP library tự decompress, `Content-Length` upstream có thể phản ánh **encoded body bytes**, còn app nhận **decoded bytes**. Đừng tự khẳng định JDK/OkHttp/HC5/Netty có cùng chính sách automatic decompression; phải kiểm phiên bản/connector và `Accept-Encoding` thực tế.

### 6.1. Chính sách đơn giản cho bài lab: identity only

Với một Billing API chỉ phục vụ PDF hoặc PNG, có thể yêu cầu:

~~~http
Accept-Encoding: identity
~~~

và từ chối khi response chứa content encoding ngoài identity:

~~~text
Content-Encoding: gzip    -> REJECT nếu pipeline chưa hỗ trợ decompress
Content-Encoding: br      -> REJECT nếu chưa có giải mã/cap sau decode
Content-Encoding: identity -> Chấp nhận xét tiếp
Content-Encoding absent    -> Chấp nhận xét tiếp
~~~

**Quan trọng:** `Accept-Encoding: identity` là yêu cầu/đàm phán với server, **không phải bảo đảm an ninh**; peer có thể gửi encoding khác hoặc một HTTP connector có thể tự xử lý decoding. Cần kiểm tra thực tế response và hợp đồng transport, chứ không chỉ thêm header rồi tin rằng payload là raw PDF.

### 6.2. Nếu buộc phải hỗ trợ gzip/br

Đặt **ít nhất hai budgets**:

\[
B_{\text{encoded}} \le 10\ \text{MiB}, \qquad
B_{\text{decoded}} \le 40\ \text{MiB}
\]

Đồng thời giới hạn tỷ lệ giải nén, thời gian CPU, số objects/entries nếu là archive. Cần xác định chính xác layer nào đếm encoded/decoded bytes. Nếu HTTP engine đã decompress, đừng tưởng `InputStream` hiện tại là encoded stream; mất khả năng đo encoded bytes ở layer đó.

**Ví dụ rủi ro:** gzip representation 100 KiB giải ra 200 MiB. Chỉ giới hạn kích thước mạng 10 MiB vẫn có thể khiến parse/preview dùng nhiều memory/disk. Với ZIP/TAR, còn phải giới hạn tổng uncompressed bytes, số entries, nesting depth, file path trong archive và không extract vào directory tùy ý.

## 7. Content-Type chỉ là tuyên bố của nguồn gửi

`Content-Type` theo HTTP cho biết **media type được khai báo**:

~~~http
Content-Type: application/pdf
~~~

hoặc:

~~~http
Content-Type: image/png
~~~

Nếu response thật là HTML/error page, script hoặc một binary format khác, client không nên lưu thành `.pdf` rồi đưa tới PDF parser chỉ vì header nói vậy. Một server đáng tin về TLS vẫn có thể gặp bug, trả trang proxy error với status 200 hoặc bị xâm nhập.

### 7.1. Policy whitelist MIME theo operation

| Operation | Media type mong đợi | Không nên chấp nhận |
| --- | --- | --- |
| Tải hóa đơn | `application/pdf` | `text/html`, `application/zip`, `application/octet-stream` nếu contract không cho |
| Tải logo PNG | `image/png` | `image/svg+xml` nếu pipeline không xử lý script/active content |
| Tải ảnh JPEG | `image/jpeg` | `application/pdf` hoặc HTML |
| Tải JSON metadata | `application/json` | File binary, HTML lỗi |
| Tải file archive theo contract riêng | `application/zip` | Các format khác; cần kiểm tra archive structure trước extract |

`application/octet-stream` nghĩa là binary chung, **không chứng minh** file là PDF hoặc PNG. Chỉ chấp nhận khi API contract thực sự cần và có pipeline nhận diện/scan/giới hạn phù hợp.

### 7.2. Media type có parameters

~~~http
Content-Type: application/pdf
Content-Type: application/pdf; version=1
Content-Type: text/plain; charset=UTF-8
~~~

Media type names là case-insensitive theo HTTP/MIME conventions, nhưng parameters cần được parse theo cú pháp thay vì `startsWith("application/pdf")`. Ví dụ `application/pdf-malicious` **không** phải `application/pdf`. Có thể dùng Spring `MediaType.parseMediaType(...)` hoặc MIME parser có contract rõ; nếu upstream gửi parameters không nằm trong allowlist, quyết định rõ reject/ignore thay vì âm thầm chấp nhận.

### 7.3. Header trống, lặp hoặc sai cú pháp

| Trường hợp | Chính sách bảo thủ |
| --- | --- |
| Không có `Content-Type` | Reject khi operation yêu cầu PDF/PNG |
| `Content-Type: application/pdf` duy nhất | Xét tiếp magic/format |
| `Content-Type: text/html` | Reject, không lưu HTML thành PDF |
| Hai values Content-Type mâu thuẫn | Reject; tránh parser disagreement |
| Header không parse được | Reject với error category rõ |
| Header đúng nhưng bytes sai | Reject sau kiểm signature/format |

Đừng cố “sửa” HTML error page bằng cách đổi đuôi thành PDF. Nếu download từ đối tác không đảm bảo header đúng, xây một contract riêng kiểm định payload và có review bảo mật, không tắt toàn bộ kiểm tra MIME cho mọi dependency.

## 8. Magic bytes, file signature và kiểm tra định dạng thực

**File extension** và `Content-Type` đều có thể bị ghi sai hoặc giả mạo. Một lớp khác là kiểm tra **file signature** (*magic bytes*) hoặc dùng format parser đã được harden.

| Loại | Chữ ký phổ biến ở phần đầu | Hạn chế |
| --- | --- | --- |
| PNG | 8 bytes `89 50 4E 47 0D 0A 1A 0A` | Chỉ nhận diện header; chưa xác minh CRC, chunks, dimensions |
| PDF | ASCII `%PDF-` ở đầu file trong policy minh họa | Chưa chứng minh mọi objects/trailer hợp lệ hoặc file vô hại |
| JPEG | Bắt đầu `FF D8 FF` | Cần parser xử lý segments, dimensions, EXIF |
| ZIP | Thường bắt đầu `50 4B 03 04` | Các biến thể ZIP khác; cần inspect entries/central directory |
| GIF | `GIF87a` hoặc `GIF89a` | Có thể chứa nhiều frames/animations |
| HTML | Có thể bắt đầu `<!DOCTYPE html>`/`<html` | Có nhiều encoding/whitespace/variants, không dùng prefix đơn giản làm detector chắc chắn |

Một file có thể **cố tình chứa signature hợp lệ nhưng payload độc hại hoặc polyglot**, chẳng hạn một nội dung được hai parser diễn giải theo hai cách. Vì vậy magic bytes là **một lớp xác minh**, không đủ để quyết định an toàn tuyệt đối.

### 8.1. Hàm xác minh PNG/PDF phạm vi hẹp

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

public final class FileSignature {
    private FileSignature() {}

    private static final byte[] PNG = new byte[] {
            (byte) 0x89, 0x50, 0x4E, 0x47,
            0x0D, 0x0A, 0x1A, 0x0A
    };
    private static final byte[] PDF =
            "%PDF-".getBytes(StandardCharsets.US_ASCII);

    public static void requirePng(Path file) throws IOException {
        try (InputStream in = Files.newInputStream(file)) {
            byte[] prefix = in.readNBytes(PNG.length);
            if (!Arrays.equals(PNG, prefix)) {
                throw new IOException("PNG signature mismatch");
            }
        }
    }

    public static void requirePdf(Path file) throws IOException {
        try (InputStream in = Files.newInputStream(file)) {
            byte[] prefix = in.readNBytes(PDF.length);
            if (!Arrays.equals(PDF, prefix)) {
                throw new IOException("PDF signature mismatch");
            }
        }
    }
}
~~~

Đây là **kiểm tra signature tối thiểu**, cố tình yêu cầu PDF bắt đầu ngay bằng `%PDF-` để contract chặt chẽ. Một số PDF parsers có thể chấp nhận prefix ở offset khác; nếu nghiệp vụ cần tương thích, phải dùng validator có giới hạn và kiểm thử riêng, không tự search signature trong hàng trăm MiB để mặc định chấp nhận.

**Quan trọng:** hàm không phải antivirus, không chứng minh PDF được render an toàn và chưa xác minh PNG chunks/image dimensions. Sau signature, cần parser chuyên dụng và chính sách mở/xem/scan thích hợp, đặc biệt với file từ người dùng hoặc bên thứ ba.

### 8.2. Apache Tika và loại nội dung “được phát hiện”

Apache Tika hoặc thư viện nhận diện định dạng tương tự có thể kết hợp **magic bytes, container metadata, content sniffing** để đưa ra media type được dự đoán. Khi tích hợp:

- Cấp file trong staging dưới quota, không nạp toàn file vào heap nếu API không yêu cầu.
- Dùng phiên bản parser được duy trì, kiểm soát dependencies và CVEs.
- Đặt timeout/process isolation cho file parsing phức tạp; không gọi parser không giới hạn CPU/heap trên WebFlux event loop.
- Kết quả `detectedType` là một **tín hiệu**; so với type mà operation mong đợi.
- Khi detection không chắc chắn/`application/octet-stream`, từ chối hoặc cách ly theo policy, không đoán từ đuôi tên file.

Đừng dùng `Files.probeContentType(path)` như bằng chứng cuối cùng: trên nhiều runtime, nó dựa vào extension, hệ điều hành hoặc file-type detectors cài đặt. Với security boundary, luôn xem xét **actual bytes + parser validation**.

### 8.3. Vì sao không cho HTML/SVG chỉ vì HTTP trả 200?

`text/html` và `image/svg+xml` có thể mang nội dung active như scripts, external references hoặc kích hoạt những behavior không phù hợp khi hiển thị trong browser. Nếu nghiệp vụ chỉ cần invoice PDF/PNG, từ chối HTML/SVG. Nếu thật sự cần SVG hoặc HTML:

- Dùng sanitizer/renderer sandbox có chính sách cụ thể.
- Kiểm MIME/header và format, chặn external resource fetching/SSRF.
- Khi phục vụ cho browser, dùng `Content-Security-Policy` và `X-Content-Type-Options: nosniff` ở nơi phù hợp, không xem headers là sanitizer.
- Không cho trình duyệt render file dưới cùng origin chứa session cookies/quyền admin khi chưa có thiết kế isolation.

## 9. Content-Disposition: server gợi ý tên, không cấp quyền ghi file

Server có thể gửi:

~~~http
Content-Disposition: attachment; filename="invoice-682.pdf"
~~~

hoặc theo [RFC 6266](https://www.rfc-editor.org/rfc/rfc6266) với `filename*` cho tên Unicode:

~~~http
Content-Disposition: attachment;
 filename="invoice-682.pdf";
 filename*=UTF-8''h%C3%B3a%20%C4%91%C6%A1n-682.pdf
~~~

`filename` là quoted-string/token tùy ngữ pháp; `filename*` dùng extended parameter encoding (tham chiếu RFC 5987), cho phép biểu diễn Unicode theo charset/language/percent-encoded bytes. Khi **cả hai** tồn tại và parse hợp lệ, RFC 6266 khuyến nghị client hiểu chuẩn ưu tiên `filename*` so với `filename`. Nhưng **cả hai vẫn chỉ là gợi ý**, không phải đường dẫn lưu trữ đã được tin cậy.

### 9.1. Không nhầm Content-Disposition với request multipart

Trong response download:

~~~http
Content-Disposition: attachment; filename="invoice.pdf"
~~~

Trong một **part** của multipart form upload:

~~~http
Content-Disposition: form-data; name="file"; filename="upload.pdf"
~~~

Đây là hai vị trí dùng header khác nhau. Với response file, `attachment`/`inline` ảnh hưởng cách user agent có thể hiển thị/lưu, nhưng **không chứng minh file an toàn**; một backend Java tự lưu file vẫn cần kiểm soát path và metadata bất kể `attachment` hay `inline`.

### 9.2. Tên file có thể cố tình chứa đường dẫn

~~~text
../../config/application.yml
..\..\Windows\System32\drivers\etc\hosts
/etc/passwd
C:\temp\report.pdf
\\server\share\invoice.pdf
invoice/../../admin.txt
invoice.pdf/another
~~~

Không làm:

~~~java
// ANTI-PATTERN: server filename biến thành đường dẫn ghi tùy ý.
Path target = downloadDirectory.resolve(serverFilename);
Files.copy(responseBody, target);
~~~

`Path.resolve` không xác thực rằng `serverFilename` là tên file đơn, cũng không tự chặn `..`, dấu `/` và `\\`. Hơn nữa, kiểm `target.normalize().startsWith(root)` vẫn chưa bảo vệ hoàn toàn trước **symlink/TOCTOU** nếu directory do attacker sửa được giữa check và write.

**Cách mạnh nhất cho file lưu trữ nội bộ:** **bỏ qua filename do server đưa trong việc quyết định storage path**. Tạo ID từ ứng dụng hoặc hệ thống quản lý file, lưu dưới một tên generated an toàn với đuôi do **verified content type** quyết định; tên gốc nếu cần chỉ làm metadata hiển thị đã được làm sạch.

### 9.3. Tên file bị nguy hiểm bởi những gì?

| Nhóm | Ví dụ | Rủi ro |
| --- | --- | --- |
| Path traversal | `../secret.txt` | Thoát storage root |
| Đường dẫn tuyệt đối | `/etc/hosts`, `C:\\Windows\\...` | Ghi ngoài vùng cho phép |
| Windows device names | `CON`, `NUL`, `PRN`, `AUX`, `COM1`, `LPT1` | Tên đặc biệt, lỗi/behavior bất thường |
| Ký tự điều khiển | Newline, NUL, tab | Log forging, parser/file-system errors |
| Dấu cách/dấu chấm đầu/cuối | `report.pdf. ` | Trùng tên/chuẩn hóa khác theo OS |
| Unicode control/bidi | U+202E (Right-to-Left Override) | Che đuôi file hoặc gây hiểu nhầm UI |
| Unicode confusables/normalization | Nhiều dạng nhìn giống nhau | Collision/spoofing |
| Đuôi kép | `invoice.pdf.exe` | Người dùng nhầm loại file |
| Casing/collision | `Report.pdf` và `report.PDF` | Hệ thống file case-insensitive ghi đè |
| Dấu `%xx` | `report%2Eexe` | Một thành phần khác decode ngoài dự kiến |
| Độ dài cực lớn | Tên 100.000 ký tự | Memory/log/file-system denial of service |

Không tin filename chỉ vì nó có đuôi `.pdf`. Nếu `Content-Type` là `image/png` nhưng filename `report.pdf`, chính sách phải **không** lưu file dưới đuôi do server chọn. Có thể reject inconsistency hoặc dùng generated `.png` theo file type đã kiểm, tùy contract.

### 9.4. Vì sao tách basename vẫn chưa đủ?

RFC 6266 đề cập một biện pháp là chỉ giữ **segment cuối cùng** theo cả slash/backslash. Điều này giúp loại bỏ một số traversal, nhưng:

- `CON.pdf` vẫn có thể là special filename trên Windows.
- `report.pdf.exe` vẫn nguy hiểm nếu type dựa vào extension cuối cùng.
- Unicode bidi vẫn có thể che extension.
- Filename có thể dài hoặc gây collision.
- Directory writable bởi attacker vẫn có symlink race.

Tách basename chỉ là một bước trong **safe display name processing**; không đủ làm storage path. Khi không có nhu cầu hiển thị tên gốc, **bỏ qua hẳn header** là lựa chọn ít rủi ro.

## 10. Cách parse filename* và trường hợp header bất thường

**Không dùng** `header.split(";")` rồi tách `filename=`, vì tên file quoted-string có thể chứa dấu chấm phẩy hoặc ký tự escape:

~~~http
Content-Disposition: attachment; filename="report; draft.pdf"
~~~

Những trường hợp parser phải xử lý hoặc từ chối:

- `filename="a.pdf"; filename*=UTF-8''b.pdf`: ưu tiên `filename*` nếu hợp lệ theo RFC.
- `filename="a;draft.pdf"`: dấu `;` bên trong quotes không kết thúc parameter.
- `filename*=UTF-8''h%C3%B3a%20%C4%91%C6%A1n.pdf`: decode theo encoding của extended-value.
- `filename="../../config.yml"`: không dùng làm file path.
- Lặp `filename` hoặc `filename*` nhiều lần: có thể là header không hợp lệ.
- `filename*=UTF-8''%ZZbad.pdf`: percent-encoding không hợp lệ.
- Header chứa CR/LF hoặc các controls bị chặn ở HTTP engine: không tái tạo filename bằng cách cố parse nội dung đã bị từ chối.
- Header quá dài: giới hạn header size/metadata length, tránh CPU/memory quá mức.

### 10.1. Spring ContentDisposition parser

Spring Framework có `HttpHeaders.getContentDisposition()` và `ContentDisposition.getFilename()`:

~~~java
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;

HttpHeaders headers = response.getHeaders();
ContentDisposition disposition = headers.getContentDisposition();
String suggested = disposition.getFilename(); // nullable

// suggested chỉ dùng cho display metadata sau validation.
// KHÔNG: Path output = root.resolve(suggested);
~~~

Đây là snippet trong ngữ cảnh Spring `ClientHttpResponse`. Parser thư viện giúp xử lý ngữ pháp header hơn tự `split`, nhưng **không tự biến filename thành một path an toàn**. Với header không hợp lệ, áp dụng policy fail closed hoặc ignore metadata; không catch mọi exception rồi cố salvage path theo parser tự viết.

### 10.2. JDK HttpClient có parser Content-Disposition tích hợp không?

`java.net.http.HttpClient` cung cấp `HttpHeaders` chứa các giá trị headers, nhưng không có một helper chuẩn tích hợp cao cấp tương đương Spring `ContentDisposition.parse` cho RFC 6266. Có thể dùng một thư viện parser được kiểm thử, hoặc **bỏ qua server filename** và sinh tên an toàn từ application. Trong ví dụ JDK chi tiết ở phần sau, chúng ta chọn hướng thứ hai để giảm bề mặt tấn công.

### 10.3. Header có nhiều dòng hoặc nhiều giá trị

`Content-Disposition` có grammar riêng và một policy có thể yêu cầu **đúng một** giá trị hợp lệ. Nếu upstream gửi nhiều header values mâu thuẫn hoặc có duplicate parameters, tránh chọn bừa first/last rồi làm storage path. Đặc biệt, HTTP libraries/proxies có thể gộp/chuẩn hóa headers theo phiên bản khác nhau, nên việc dùng parser một cách nhất quán là điều kiện vận hành.

## 11. Chính sách tên file: tên lưu trữ và tên hiển thị là hai khái niệm

Ví dụ file hóa đơn:

~~~text
Server filename hint:    "Hóa đơn inv-682.pdf"
Application file ID:     "c10e8e9c-3f19-4fa0-9d7e-0bb8263b9520"
Verified media type:     "application/pdf"
Stored filename:         "c10e8e9c-3f19-4fa0-9d7e-0bb8263b9520.pdf"
Display label:           "Hóa đơn inv-682.pdf" (sau kiểm tra)
~~~

Storage key **không** lấy trực tiếp từ label. Một file có thể có nhiều labels (tiếng Việt, tiếng Anh, phiên bản) nhưng một storage ID bất biến. User chỉ tải file qua API có authorization, không truy cập thẳng `/storage/{raw-filename}` do máy chủ bên ngoài đặt.

### 11.1. Khi cần giữ tên gốc để hiển thị

Một safe display-name policy có thể:

1. Giới hạn độ dài raw header/filename trước decode và Unicode code points sau decode.
2. Xóa/từ chối control chars, Unicode bidi controls, NUL.
3. Từ chối slash/backslash và mọi path separator; nếu business buộc giữ basename, parse cả hai loại separator rồi sanitize.
4. Từ chối `.`, `..`, Windows reserved names, leading/trailing dot hoặc whitespace bất thường.
5. Chuẩn hóa Unicode (ví dụ NFC) để so/cảnh báo trùng, không dùng nó làm access control chính.
6. Bỏ đuôi server và **gắn đuôi được quyết định bởi validated media type**, hoặc giữ label gốc nhưng thêm nhãn loại file rõ và không cho OS dùng filename để suy kiểu thực thi.
7. Nếu input không hợp lệ, dùng tên **do ứng dụng sinh** như `download-<id>.pdf`.

Chính sách cụ thể tùy OS và nơi file được mở. Chẳng hạn S3 object key không phải đường dẫn NTFS, nhưng object key tùy ý vẫn có thể gây confusion khi file được đồng bộ xuống Windows hoặc xuất thành ZIP. Nên thiết kế một bộ quy tắc an toàn **theo toàn chuỗi xử lý**.

### 11.2. Một helper display name chủ ý hẹp

Nếu chỉ hỗ trợ ASCII label đơn giản do đối tác gửi:

~~~java
import java.util.regex.Pattern;

public final class DisplayNamePolicy {
    private static final Pattern BASE =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9 _-]{0,59}");

    private DisplayNamePolicy() {}

    public static String safeLabel(
            String suggested, String generatedId, String extension) {
        if (suggested == null) {
            return "download-" + generatedId + extension;
        }
        String suffix = extension.toLowerCase(java.util.Locale.ROOT);
        String candidate = suggested.strip();

        if (!candidate.toLowerCase(java.util.Locale.ROOT)
                .endsWith(suffix)) {
            return "download-" + generatedId + extension;
        }

        String basename =
                candidate.substring(0, candidate.length() - suffix.length());
        if (!BASE.matcher(basename).matches()) {
            return "download-" + generatedId + extension;
        }
        return basename + extension;
    }
}
~~~

Helper này **từ chối** tên Unicode và nhiều tên hợp lệ ngoài phạm vi do business contract minh họa, chứ không phải định nghĩa “tên file Unicode an toàn trên mọi OS”. `extension` phải đến từ enum media type đã verify (ví dụ `.pdf`/`.png`), `generatedId` phải do ứng dụng sinh và chỉ chứa ký tự an toàn. **Chỉ dùng kết quả cho nhãn hiển thị; không đưa nó vào `Path.resolve` để lưu file**. Nếu nghiệp vụ cần Unicode labels, dùng thư viện/policy Unicode được kiểm thử, không nới regex mù.

## 12. Đường dẫn file: root được kiểm soát, temp file và công bố nguyên tử

Một download an toàn nên có hai trạng thái:

~~~text
Private staging:  /.staging/download-UUID.part   (chưa tin/không phục vụ)
                        |
                        | Size + MIME + signature + scan PASS
                        v
Private ready:    /ready/UUID.pdf                (được phép dùng)
~~~

Hai thư mục cần:

- Thuộc **tài khoản ứng dụng**, không writable bởi end user hoặc process khác không đáng tin.
- Được tạo/cấu hình bởi deployment và có permission/ACL phù hợp.
- Không đặt trong webroot; nếu có object storage, dùng private bucket với ACL/IAM kiểm soát.
- Tồn tại trên **cùng filesystem** nếu muốn dùng `Files.move(..., ATOMIC_MOVE)`. Cross-filesystem move không đảm bảo atomic.
- Có quotas cho dung lượng, số temp files, tuổi thọ temp và cleanup của downloads bị ngắt.
- Không dùng filename/relative path server làm thành phần path trên filesystem.

### 12.1. Tại sao không ghi thẳng file cuối?

Nếu đang streaming mà process crash sau 2 MiB của PDF 8 MiB, file `invoice.pdf` có thể tồn tại và service khác nhầm là file hợp lệ. Staging + validation + atomic publication giúp **không lộ file chưa hoàn chỉnh như thành công**.

### 12.2. Tại sao phải chú ý symlink/TOCTOU?

Ngay cả khi `root.resolve(name).normalize().startsWith(root)` cho kết quả đúng, một attacker có quyền sửa directory có thể thay component thành symbolic link giữa lúc check và lúc open. **Giải pháp ưu tiên là không cho attacker ghi vào staging/ready**, dùng generated names/secure file creation và không chấp nhận path từ bên ngoài. Với storage multi-user có attacker cùng ghi, cần API xử lý path an toàn hơn, secure directory streams/dirfd-like operations, atomic reservations và các bảo đảm của filesystem; chỉ `normalize()` là chưa đủ.

### 12.3. Atomic move không tự tạo uniqueness/ACL

`Files.move(source, target, ATOMIC_MOVE)` bảo đảm move nguyên tử khi provider hỗ trợ, nhưng hành vi nếu **target đã tồn tại** có thể phụ thuộc provider; không coi `ATOMIC_MOVE` là một lựa chọn `CREATE_NEW` chống ghi đè. Production cần:

- Generated **unique file ID** và ownership rõ trong database/repository.
- Namespace ready chỉ do ứng dụng quản lý, không có writer không đáng tin.
- Tránh name collision, duplicate request và concurrent publishes cùng ID bằng metadata lock/unique constraint.
- Kiểm soát atomic move availability; nếu không được hỗ trợ, không tự fallback sang copy rồi publish partial mà không có giao thức trạng thái riêng.

Trên Windows, network filesystem, S3/object storage và POSIX filesystem, các bảo đảm “rename atomic”/“write object” khác nhau. Thiết kế phải bám đúng storage provider, không suy từ một demo local filesystem.

## 13. JDK HttpClient: một downloader PDF với giới hạn cứng

Ví dụ sau tải invoice PDF qua một **HTTPS origin cố định**, nhận `200` và `application/pdf`, không chấp nhận `Content-Encoding` ngoài identity, kiểm `Content-Length` nếu có và kiểm byte thực tế bằng `BoundedCopy`. File được ghi vào staging riêng, kiểm chữ ký rồi move sang ready với generated name. Đây là pattern kết hợp cả ba mục tiêu của bài, không phải generic URL downloader.

### 13.1. Hàm kiểm headers trước khi tạo file

~~~java
import java.io.IOException;
import java.net.http.HttpHeaders;
import java.util.List;

public final class DownloadHeaders {
    private DownloadHeaders() {}

    public static long requirePdfHeaders(
            HttpHeaders headers, long maxBytes)
            throws IOException {

        List<String> types = headers.allValues("Content-Type");
        if (types.size() != 1
                || !"application/pdf".equalsIgnoreCase(
                        types.get(0).trim())) {
            throw new IOException("Unexpected Content-Type");
        }

        // Demo có contract rõ: không chấp nhận gzip/br hoặc
        // bất kỳ codings nào khác identity.
        List<String> encodings =
                headers.allValues("Content-Encoding");
        if (!encodings.isEmpty()
                && (encodings.size() != 1
                    || !"identity".equalsIgnoreCase(
                            encodings.get(0).trim()))) {
            throw new IOException("Unsupported Content-Encoding");
        }

        List<String> lengths = headers.allValues("Content-Length");
        if (lengths.isEmpty()) {
            return -1L; // Không khai: vẫn đọc theo bounded stream.
        }
        if (lengths.size() != 1) {
            throw new IOException("Ambiguous Content-Length");
        }

        String raw = lengths.get(0).trim();
        if (!raw.matches("[0-9]{1,19}")) {
            throw new IOException("Invalid Content-Length");
        }

        final long declared;
        try {
            declared = Long.parseLong(raw);
        } catch (NumberFormatException overflow) {
            throw new IOException("Content-Length overflow", overflow);
        }

        if (declared == 0 || declared > maxBytes) {
            throw new IOException("Declared length not permitted");
        }
        return declared;
    }
}
~~~

**Giải thích và giới hạn:**

- MIME được so đúng với `application/pdf`, **không** chấp nhận thêm parameters. Đây là contract bảo thủ của ví dụ, không phải quy tắc mọi PDF đều phải không có parameters.
- Mọi `Content-Length` không rõ/duplicate bị từ chối; một số HTTP libraries/intermediaries đã xử lý/gộp header trước khi application nhìn thấy. Layer HTTP framing vẫn phải chịu trách nhiệm phát hiện các message malformed theo RFC 9110.
- `maxBytes` phải được validate là số dương ở constructor gọi hàm; nếu đặt `maxBytes=0`, hợp đồng sẽ không hợp lệ.
- `Content-Length` thiếu ⇒ trả `-1` để báo “không biết”, **không** coi là zero.
- Header báo `Content-Length` hợp lệ vẫn **không** bỏ giới hạn streaming.
- Với một HTTP stack tự giải nén/biến đổi body và sửa headers, chính sách cần xác minh behavior thực tế; ví dụ giả định identity representation bytes.

### 13.2. Luồng tải đầy đủ với staging → atomic move

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.time.Duration;
import java.util.Objects;
import java.util.UUID;
import java.util.regex.Pattern;

public final class SecureInvoiceDownloader {
    private static final Pattern INVOICE_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private static final long MAX_PDF_BYTES =
            10L * 1024L * 1024L; // 10 MiB.

    public record DownloadedFile(
            Path storagePath, long bytes, String mediaType) {}

    private final HttpClient http;
    private final Path stagingDir;
    private final Path readyDir;

    public SecureInvoiceDownloader(
            HttpClient http, Path stagingDir, Path readyDir) {
        this.http = Objects.requireNonNull(http);
        this.stagingDir = requirePrivateDirectory(stagingDir);
        this.readyDir = requirePrivateDirectory(readyDir);
    }

    private static Path requirePrivateDirectory(Path path) {
        Objects.requireNonNull(path, "path");
        if (!Files.isDirectory(path, LinkOption.NOFOLLOW_LINKS)
                || Files.isSymbolicLink(path)) {
            throw new IllegalArgumentException(
                    "Directory must exist and must not be symlink");
        }
        // Quyền owner-only/ACL và same FileStore phải
        // được áp dụng/kiểm tra trong deployment.
        return path.toAbsolutePath().normalize();
    }

    public DownloadedFile download(String invoiceId)
            throws IOException, InterruptedException {

        if (invoiceId == null
                || !INVOICE_ID.matcher(invoiceId).matches()) {
            throw new IllegalArgumentException("Invalid invoice ID");
        }

        URI target = URI.create(
                "https://billing.example/api/invoices/"
                        + invoiceId + "/document");

        HttpRequest request = HttpRequest.newBuilder()
                .uri(target)
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/pdf")
                .header("Accept-Encoding", "identity")
                .GET()
                .build();

        HttpResponse<InputStream> response = http.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        // Đóng body ngay cả khi status/header validation lỗi.
        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException(
                        "Unexpected Billing status "
                                + response.statusCode());
            }

            long declared = DownloadHeaders.requirePdfHeaders(
                    response.headers(), MAX_PDF_BYTES);

            Path temp = Files.createTempFile(
                    stagingDir, "invoice-", ".part");
            boolean published = false;

            try {
                long actual;
                try (OutputStream out = Files.newOutputStream(
                        temp, StandardOpenOption.WRITE,
                        StandardOpenOption.TRUNCATE_EXISTING)) {
                    actual = BoundedCopy.copy(
                            body, out, MAX_PDF_BYTES);
                }

                if (actual == 0
                        || (declared >= 0 && declared != actual)) {
                    throw new IOException(
                            "Empty or incomplete invoice body");
                }

                FileSignature.requirePdf(temp);
                // Ví dụ còn phải chạy PDF parser/scan phù hợp
                // khi file đến từ nguồn không hoàn toàn tin cậy.

                Path destination = readyDir.resolve(
                        UUID.randomUUID() + ".pdf");
                Files.move(
                        temp, destination,
                        StandardCopyOption.ATOMIC_MOVE);
                published = true;

                return new DownloadedFile(
                        destination, actual, "application/pdf");
            } finally {
                if (!published) {
                    Files.deleteIfExists(temp);
                }
            }
        }
    }
}
~~~

**Điều kiện sử dụng quan trọng:** `http` phải là client riêng của Billing, có `followRedirects(HttpClient.Redirect.NEVER)`, TLS hostname verification bật và proxy/egress theo policy. Constructor chỉ kiểm đường dẫn có tồn tại và không là symlink ở thời điểm kiểm; **không xác thực ACL/ownership hoặc parent-directory symlinks**. Môi trường triển khai phải tạo `stagingDir`/`readyDir` dưới đường dẫn tin cậy, không writable bởi untrusted users, cùng FileStore để `ATOMIC_MOVE` hoạt động, có disk quota và policy cleanup.

**Về collision:** mã đích dùng UUID ngẫu nhiên và private namespace. `ATOMIC_MOVE` **không tự bảo đảm không replace target trên mọi provider**; production cần unique storage key/DB constraint và điều phối các writers, hoặc atomic reservation/publish protocol phù hợp filesystem. Khi move không hỗ trợ atomic, code **fail closed** và xóa temp, không âm thầm copy một file dở dang sang ready.

**Về tính toàn vẹn:** nếu `Content-Length` hợp lệ và khác bytes đã đọc ở identity mode, reject. Nếu không khai length, EOF hợp lệ và signature đúng là điều kiện cần nhưng chưa đủ để chứng minh file nghiệp vụ đầy đủ; cần trusted checksum/size metadata nếu contract yêu cầu. Một file PDF có prefix `%PDF-` vẫn có thể hỏng ở cuối và phải qua parser validation.

### 13.3. Tại sao phải đóng stream cả trên đường lỗi?

~~~mermaid
flowchart TD
    A["HttpClient.send ofInputStream"] --> B{"HTTP 200?"}
    B -->|Không| C["Đóng InputStream\nkhông tạo file"]
    B -->|Có| D{"Headers hợp lệ?"}
    D -->|Không| C
    D -->|Có| E["Tạo staging temp, copy giới hạn"]
    E --> F{"Copy + signature thành công?"}
    F -->|Không| G["Đóng body/output\nxóa temp"]
    F -->|Có| H["Move atomic sang ready"]
    H --> I["Trả DownloadedFile"]
~~~

`try-with-resources` đóng `InputStream` khi status không hợp lệ, headers sai, body vượt quota, signature sai hoặc move thất bại. `OutputStream` đóng trước kiểm signature và move. Khi body bị cắt, HTTP engine có thể ném `IOException`; temp bị xóa. **Không** coi `close()` sớm là kết nối được reuse: transport có thể bỏ connection để dọn phần body chưa đọc.

### 13.4. Vì sao không dùng BodyHandlers.ofFile trực tiếp?

JDK cung cấp `BodyHandlers.ofFile(...)` để stream trực tiếp xuống file. Nó hữu ích cho **download tin cậy đã có policy**, nhưng với URL/response có thể độc hại:

- Client cần kiểm status, Content-Type, Content-Length **trước khi bắt đầu ghi file**.
- Cần giới hạn số bytes trong quá trình nhận, không chỉ kiểm size sau khi hoàn thành.
- Cần quyết định filename an toàn, staging location và cleanup khi lỗi.

Sử dụng `ofInputStream()` giúp business layer có cơ hội kiểm headers trước khi mở output file và thực thi hard cap dễ audit. Nếu performance yêu cầu `ofFile` hoặc custom `BodySubscriber`, phải triển khai **header-based handler selection + bounded body subscriber** và có tests tương đương; đừng mặc định `ofFile` tự bảo vệ khỏi unlimited response.

### 13.5. Ở đâu thêm Authorization?

Trong snippet trên không hard-code bearer token. Production nên lấy token từ credential provider **sau khi URI/operation được xác thực** và chỉ gắn cho Billing origin:

~~~java
HttpRequest request = HttpRequest.newBuilder()
        .uri(target)
        .header("Accept", "application/pdf")
        .header("Accept-Encoding", "identity")
        .header("Authorization", "Bearer " + billingToken)
        .GET()
        .build();
~~~

`billingToken` là placeholder cho dữ liệu bí mật thuộc Billing scope. Không log request headers, không dùng token Billing cho URL nhận từ `Content-Disposition` hoặc redirect `Location`. Sử dụng TLS certificate verification và hạn chế redirect theo chính sách outbound.

## 14. Download integrity: size, checksum, ETag và chữ ký số

Một file có thể đủ size và đúng PDF magic nhưng **không đúng hóa đơn mong đợi**. Phân biệt các kiểm tra:

| Kiểm tra | Phát hiện | Không chứng minh |
| --- | --- | --- |
| `Content-Length` so bytes | Body bị thiếu/dư khi header đáng tin theo framing | Tệp thực sự thuộc invoice ID đúng |
| SHA-256 hash | Bytes giống expected digest | Nguồn cung cấp digest đáng tin nếu digest đi cùng payload |
| `ETag` | Identifier/validator theo HTTP resource semantics | ETag không mặc định là SHA-256 hay chữ ký toàn vẹn |
| `Content-MD5` legacy | Một dạng checksum khi được cung cấp | Không phải xác thực nguồn; MD5 yếu trước collision |
| Digital signature | Identity + integrity tùy trust/key policy | Không tự bảo đảm file không có mã độc/active content |
| Parser validation | Format/structure hợp lệ | Không bảo đảm nội dung vô hại hoặc đúng người dùng |

### 14.1. Digest phải đến từ nguồn tin cậy

Nếu Billing cung cấp expected SHA-256 qua một **signed manifest** hoặc metadata API đã được xác minh độc lập, client có thể tính SHA-256 trong quá trình copy:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.security.MessageDigest;

static long copyAndHash(
        InputStream in,
        OutputStream out,
        long maxBytes,
        MessageDigest digest) throws IOException {

    byte[] buffer = new byte[64 * 1024];
    long total = 0;
    int n;
    while ((n = in.read(buffer)) != -1) {
        if (n == 0) {
            continue;
        }
        if (n > maxBytes - total) {
            throw new IOException("Byte budget exceeded");
        }
        digest.update(buffer, 0, n);
        out.write(buffer, 0, n);
        total += n;
    }
    return total;
}
~~~

Caller tạo `MessageDigest.getInstance("SHA-256")`, sau copy lấy `digest.digest()` và so constant-time với expected digest khi cần tránh timing leaks cho giá trị nhạy cảm. Một SHA-256 **được server độc hại gửi cùng response** chỉ khẳng định nó tính trên chính dữ liệu đó; không tạo độc lập một trust chain. Không dùng checksum làm thay thế TLS, authorization hay file format validation.

### 14.2. ETag không nên bị coi là checksum

`ETag: "v13"` hoặc `ETag: W/"abc"` có thể là version/timestamp/hash tùy server. **Weak ETag** có semantics khác strong validator; đừng lấy bất kỳ ETag nào rồi giả định là hash SHA-256 của payload. Với HTTP Range/resume, có thể dùng strong validators/`If-Range` theo RFC 9110/9111 để bảo đảm các đoạn thuộc cùng representation; nhưng phải có state machine riêng như phần 15.

## 15. Status 200, 206, 304, redirect và download resume

Không được coi mọi status 2xx là một file PDF đầy đủ.

| Status | Ý nghĩa điển hình | Chính sách với full download |
| --- | --- | --- |
| `200 OK` | Full response representation | Cho qua kiểm headers + streaming + signature |
| `206 Partial Content` | Một hoặc nhiều ranges | Từ chối nếu không thực hiện resume có kiểm soát |
| `204 No Content` | Không có response body | Không được coi là file rỗng thành công |
| `304 Not Modified` | Caching conditional response | Không có full payload; cần cache validator logic |
| `301/302/303/307/308` | Redirect theo semantics | Tắt follow hoặc revalidate origin, path, credentials |
| `400/401/403/404` | Lỗi request/auth/not found | Đóng body, không lưu error JSON/HTML thành PDF |
| `429/500/502/503/504` | Rate limit/upstream failure | Retry bounded theo contract, không publish partial |

### 15.1. Khi resume bằng Range cần làm gì?

Download resume không chỉ là “đã có 5 MiB thì gửi `Range: bytes=5242880-`”. Nó cần:

1. Lưu trạng thái của representation và **strong validator** khi có, ví dụ ETag phù hợp.
2. Gửi `Range`/`If-Range` đúng ngữ nghĩa, xử lý `206` với `Content-Range` hợp lệ.
3. Kiểm start/end/total size, no overlaps/gaps và tất cả limits.
4. Không append nếu server trả `200` toàn file; phải restart từ đầu hoặc theo policy riêng.
5. Không trộn bytes từ hai phiên bản file khi origin cập nhật.
6. Giữ staging file chưa publish cho tới khi toàn representation được xác minh.
7. Mọi range/read vẫn chịu deadline, retry budget và byte quota tổng.

Ví dụ request:

~~~http
GET /api/invoices/inv-682/document HTTP/1.1
Range: bytes=5242880-
If-Range: "strong-etag-from-previous-response"
~~~

Các operations có resume phải thiết kế riêng. **Bài lab này chỉ chấp nhận 200**, không tự xử lý 206.

### 15.2. Gặp một 302 có download URL mới

Một số API trả redirect đến presigned object storage URL. URL trong `Location` là dữ liệu của server, không tự tạo quyền gửi Billing credentials sang storage. Nếu cần follow:

- Kiểm scheme HTTPS, allowed host/port/path, signature query token theo policy.
- Giới hạn redirect hops, size, timeout và credential scope cho **mỗi hop**.
- Không mang `Authorization` của Billing sang object storage.
- Phân biệt response `Content-Disposition` của final hop và metadata gốc; cả hai vẫn chưa tin cho storage path.

Chỉ vì tên file “invoice.pdf” xuất hiện trong `Location` hoặc query, không cho phép chuyển sang host mới không được duyệt.

## 16. Timeout và cancellation khi body được stream

Đặt `HttpRequest.timeout(Duration.ofSeconds(8))` trong JDK **không nên được suy luận máy móc** rằng mọi `InputStream.read` sau khi response headers đã trả về đều sẽ dừng đúng 8 giây trong mọi JDK/version. Với streaming handler, thời điểm completion của `send` khác thời điểm body hoàn tất. Cần xác minh behavior transport và **đặt deadline cho toàn chuỗi streaming** (đọc/chuyển/scan/publish), cùng read-idle timeout hoặc watchdog được thiết kế phù hợp.

~~~text
T=0.0s  Open HTTP request
T=0.5s  Receive 200 + headers, return InputStream
T=0.5s  Start bounded copy
T=1.0s  Receive first 64 KiB
T=1.5s  No further body bytes
T=...   Without read-idle/deadline, download can stall
~~~

### 16.1. Timeout cần tách lớp

| Limit | Giai đoạn | Khi vượt |
| --- | --- | --- |
| DNS/connect | Resolve + TCP connect | Transport failure, không tạo temp |
| TLS handshake | TLS cert/key exchange | Fail closed, không hạ cấp HTTP |
| Pool acquire | Chờ connection slot | Reject/timeout theo budget |
| Response headers timeout | Chờ status/headers | Hủy exchange, không lưu file |
| **Read idle timeout** | Quá lâu không có bytes mới | Hủy/đóng stream, xóa temp |
| **Absolute download deadline** | Tổng request + stream + validation | Hủy; không publish |
| Scan/parse timeout | Xử lý format/AV | Quarantine hoặc reject, không publish |
| Queue wait timeout | Chờ worker/capacity | Không giữ hàng đợi vô hạn |

Không thực hiện blocking file I/O hoặc antivirus scan nặng trên Reactor Netty event loop. Nếu dùng Spring WebClient, kiểm soát scheduler và quotas để không tạo một `boundedElastic` queue khổng lồ.

### 16.2. Cancellation là best effort nhưng cleanup phải chắc chắn

Khi client dừng giữa chừng:

- Dùng `try-with-resources` đóng JDK `InputStream`/Spring `ClientHttpResponse`.
- Trong Reactor, cancel subscription sẽ yêu cầu upstream ngừng phát; luôn release `DataBuffer` theo contract.
- Xóa temp chưa publish và giải phóng disk reservation.
- Không phát tín hiệu business “download succeeded” chỉ vì đã nhận `200`.
- Nếu server còn gửi bytes hoặc connection bị đóng, đó là behavior transport; không cần cố drain gigabytes chỉ để reuse một socket.

### 16.3. Thử lại một download có thể bắt đầu từ đâu?

Nếu trước đó tải 5 MiB rồi timeout, một retry thông thường với `GET` từ đầu sẽ **tạo file staging mới** và kiểm tra size/MIME/signature lại. Không append vào file đã hỏng trừ khi triển khai resume state machine với validators như phần 15. Với file lớn, không retry vô hạn vì nhiều attempts cùng bytes có thể làm quá tải mạng/disk/upstream.

## 17. Spring RestClient: `exchange()` để đọc response stream tại đúng thời điểm

Spring `RestClient` là client blocking. Với file streaming cần phân loại status/headers trước body và copy theo quota, API `exchange((request, response) -> ...)` cho phép truy cập `ClientHttpResponse` trực tiếp:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Path;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class BillingRestDownloader {
    private static final long MAX = 10L * 1024 * 1024;

    private final RestClient client;
    private final Path stagingDir;
    private final Path readyDir;

    public BillingRestDownloader(
            RestClient client, Path stagingDir, Path readyDir) {
        this.client = client;
        this.stagingDir = stagingDir;
        this.readyDir = readyDir;
    }

    public Path fetchPdf(String invoiceId) {
        if (invoiceId == null
                || !invoiceId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid invoiceId");
        }

        return client.get()
                .uri("/api/invoices/{id}/document", invoiceId)
                .accept(MediaType.APPLICATION_PDF)
                .header(HttpHeaders.ACCEPT_ENCODING, "identity")
                .exchange((request, response) -> {
                    if (response.getStatusCode().value() != 200) {
                        throw new IOException("Unexpected HTTP status");
                    }

                    HttpHeaders headers = response.getHeaders();
                    MediaType type = headers.getContentType();
                    if (type == null
                            || !"application".equals(type.getType())
                            || !"pdf".equals(type.getSubtype())) {
                        throw new IOException("Invalid Content-Type");
                    }

                    String encoding = headers.getFirst(
                            HttpHeaders.CONTENT_ENCODING);
                    if (encoding != null
                            && !"identity".equalsIgnoreCase(
                                    encoding.trim())) {
                        throw new IOException("Encoding denied");
                    }

                    long declared = headers.getContentLength();
                    if (declared == 0 || declared > MAX) {
                        throw new IOException("Size denied");
                    }

                    // PdfStaging.store định nghĩa ngay bên dưới.
                    try (InputStream body = response.getBody()) {
                        return PdfStaging.store(
                                body, declared, MAX,
                                stagingDir, readyDir);
                    }
                });
    }
}
~~~

Trong code mẫu, `RestClient` phải được dựng với `baseUrl("https://billing.example")`, request factory có TLS verification, redirect disabled, timeout và scope credentials đúng Billing. Các kiểm tra trên chỉ là **subset** của header policy; muốn từ chối duplicate/invalid Content-Length hoặc nhiều Content-Type values ở layer Java, phải kiểm danh sách headers và behavior của HTTP engine tương ứng.

### 17.1. Helper staging tái sử dụng cho Spring RestClient

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

public final class PdfStaging {
    private PdfStaging() {}

    public static Path store(
            InputStream in,
            long declaredLength,
            long maxBytes,
            Path stagingDir,
            Path readyDir) throws IOException {

        Path temp = Files.createTempFile(
                stagingDir, "pdf-", ".part");
        boolean published = false;

        try {
            long actual;
            try (OutputStream out = Files.newOutputStream(
                    temp, StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                actual = BoundedCopy.copy(in, out, maxBytes);
            }

            if (actual == 0 || (declaredLength >= 0
                    && declaredLength != actual)) {
                throw new IOException(
                        "Empty or inconsistent body length");
            }

            FileSignature.requirePdf(temp);
            // Validate full PDF/scan nếu contract yêu cầu.

            Path target = readyDir.resolve(
                    UUID.randomUUID() + ".pdf");
            Files.move(temp, target,
                    StandardCopyOption.ATOMIC_MOVE);
            published = true;
            return target;
        } finally {
            if (!published) {
                Files.deleteIfExists(temp);
            }
        }
    }
}
~~~

Hàm tái sử dụng `BoundedCopy` và `FileSignature` từ phần 5, 8. Caller phải bảo vệ private directories/same FileStore/collision như phần 12. Không dùng `filename` từ header để tạo `target`. Trong ví dụ, `declaredLength=-1` là “header không khai”; `0`/lớn hơn max bị chặn trước khi gọi helper.

**Chú ý vòng đời response:** `RestClient.exchange(...)` sẽ đóng `ClientHttpResponse` sau khi callback hoàn thành theo contract API. Vì thế **không trả `InputStream` ra ngoài callback** rồi mới đọc; lúc đó response có thể đã đóng. File phải được copy/validated trong callback hoặc phải có một abstraction quản lý resource lifetime rất rõ. Nếu sử dụng `retrieve()`, body-to-byte-array hoặc body-to-`Resource` không tự bảo đảm hard cap theo số bytes thực trước khi buffer.

### 17.2. Parser Content-Disposition của Spring

Nếu muốn lấy tên hiển thị:

~~~java
String suggested = response.getHeaders()
        .getContentDisposition()
        .getFilename();

String label = DisplayNamePolicy.safeLabel(
        suggested,
        generatedId,
        ".pdf");
~~~

`generatedId` là ID riêng của file, do ứng dụng sinh. Không đưa `suggested` hoặc `label` vào storage path. Với `Content-Disposition` không đúng RFC, có thể **bỏ qua label** và dùng tên ứng dụng. Không nên dùng một metadata lỗi để từ chối toàn payload nếu contract không yêu cầu filename và PDF đã được xác minh; nếu contract yêu cầu tên, phải xác định rõ fail/ignore.

## 18. Spring WebClient: streaming DataBuffer và quota trước khi ghi

`WebClient` thường chạy non-blocking I/O; khi nhận file lớn, đừng gọi `bodyToMono(byte[].class)` hoặc `DataBufferUtils.join` không có limit vì chúng có thể gom toàn bộ payload vào memory.

API phù hợp là:

~~~java
Mono<Path> result = client.get()
        .uri("/api/invoices/{id}/document", invoiceId)
        .exchangeToMono(response -> {
            // Đọc status/headers trước, stream DataBuffer từng phần.
            // Không tự subscribe và không block event loop.
        });
~~~

Đoạn trên là **skeleton trình bày luồng**, không phải một lambda trả `Mono` hoàn chỉnh; ví dụ triển khai đầy đủ ở phần kế tiếp.

### 18.1. Một pipeline bounded DataBuffer với usingWhen

Ví dụ dưới đây tập trung vào **lifecycle, byte budget và temp cleanup**. Class có `WebClient client`, `Path stagingDir`, `Path readyDir` đã được cấu hình bằng trusted base URL và private storage:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SynchronousSink;
import reactor.core.scheduler.Schedulers;

public final class ReactivePdfDownloader {
    private static final long MAX = 10L * 1024 * 1024;

    private final WebClient client;
    private final Path stagingDir;
    private final Path readyDir;

    public ReactivePdfDownloader(
            WebClient client, Path stagingDir, Path readyDir) {
        this.client = client;
        this.stagingDir = stagingDir;
        this.readyDir = readyDir;
    }

    public Mono<Path> download(String invoiceId) {
        if (invoiceId == null
                || !invoiceId.matches("[A-Za-z0-9_-]{1,64}")) {
            return Mono.error(new IllegalArgumentException(
                    "Invalid invoice ID"));
        }

        return client.get()
                .uri("/api/invoices/{id}/document", invoiceId)
                .accept(MediaType.APPLICATION_PDF)
                .header(HttpHeaders.ACCEPT_ENCODING, "identity")
                .exchangeToMono(this::handleResponse);
    }

    private Mono<Path> handleResponse(ClientResponse response) {
        if (response.statusCode().value() != 200) {
            return Mono.error(new IOException("Unexpected HTTP status"));
        }

        HttpHeaders h = response.headers().asHttpHeaders();
        MediaType type = h.getContentType();
        String encoding = h.getFirst(HttpHeaders.CONTENT_ENCODING);
        long declared = h.getContentLength();

        if (type == null
                || !"application".equals(type.getType())
                || !"pdf".equals(type.getSubtype())
                || (encoding != null
                    && !"identity".equalsIgnoreCase(encoding.trim()))
                || declared == 0 || declared > MAX) {
            return Mono.error(new IOException("Unsafe response metadata"));
        }

        Mono<Path> newTemp = Mono.fromCallable(() ->
                Files.createTempFile(stagingDir, "rx-", ".part"))
                .subscribeOn(Schedulers.boundedElastic());

        return Mono.usingWhen(
                newTemp,
                temp -> writeVerifyPublish(response, temp, declared),
                this::deleteTemp,
                (temp, failure) -> deleteTemp(temp),
                this::deleteTemp);
    }

    private Mono<Path> writeVerifyPublish(
            ClientResponse response, Path temp, long declared) {

        AtomicLong seen = new AtomicLong();
        Flux<DataBuffer> bounded = response.bodyToFlux(DataBuffer.class)
                .handle((DataBuffer buffer,
                         SynchronousSink<DataBuffer> sink) -> {

                    long size = buffer.readableByteCount();
                    if (size > MAX - seen.get()) {
                        DataBufferUtils.release(buffer);
                        sink.error(new IOException("File too large"));
                        return;
                    }
                    seen.addAndGet(size);
                    sink.next(buffer);
                })
                .doOnDiscard(DataBuffer.class,
                        DataBufferUtils::release);

        return DataBufferUtils.write(
                    bounded, temp,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)
                .then(Mono.fromCallable(() -> {
                    long size = seen.get();
                    if (size == 0 || (declared >= 0
                            && declared != size)) {
                        throw new IOException("Incomplete PDF body");
                    }
                    FileSignature.requirePdf(temp);
                    Path ready = readyDir.resolve(
                            UUID.randomUUID() + ".pdf");
                    Files.move(temp, ready,
                            StandardCopyOption.ATOMIC_MOVE);
                    return ready;
                }).subscribeOn(Schedulers.boundedElastic()));
    }

    private Mono<Void> deleteTemp(Path temp) {
        return Mono.fromRunnable(() -> {
                    try {
                        Files.deleteIfExists(temp);
                    } catch (IOException e) {
                        throw new UncheckedIOException(e);
                    }
                })
                .subscribeOn(Schedulers.boundedElastic())
                .then();
    }
}
~~~

**Điểm quan trọng của pipeline:**

1. `exchangeToMono` xem status/headers **trước khi** subscribe tới body file. Nếu trả lỗi sớm, WebClient quản lý việc release body chưa được consume sau khi publisher kết thúc theo contract.
2. `handle` kiểm `buffer.readableByteCount()` **trước khi gửi buffer vào writer**, bảo đảm không ghi quá `MAX`. Đếm theo bytes của `DataBuffer` mà codec cung cấp, vì thế phải hiểu content decompression của connector.
3. Buffer vừa bị từ chối được `DataBufferUtils.release(buffer)`; những buffers bị discard do error/cancel được cấu hình `doOnDiscard(...)`.
4. Với overload `DataBufferUtils.write(Publisher<DataBuffer>, Path, ...)`, Spring dùng file channel và release các buffers đã ghi; **khác với** một số overload `write(..., OutputStream/Channel)` trả `Flux` mà caller phải release buffers sau khi ghi.
5. `Mono.usingWhen` dọn temp khi complete/error/cancel. Temp đã move sang ready thì cleanup `deleteIfExists(temp)` không làm mất file hoàn chỉnh.
6. Thao tác file staging/verify/atomic move/delete chạy trên `Schedulers.boundedElastic()`, không chặn Reactor Netty event loop.
7. Không gọi `subscribe()` thủ công hoặc `block()` trong reactive request handler. Nếu muốn API gọi theo sync, chỉ chuyển reactive → blocking **ở boundary được phê duyệt**, không phải trên event loop.

**Giới hạn production:** ví dụ chưa thực thi timeout scan/read idle, disk reservation, virus scan, full PDF format validation, limit về concurrency/queue và trusted digest. Việc cancel bất ngờ khi async file channel vẫn đang đóng có thể khiến cleanup xóa temp thất bại ở một số OS (nhất là Windows); cần janitor/retry cleanup có giám sát. Không tin rằng `usingWhen` một mình thay thế lifecycle process-crash recovery.

### 18.2. Vì sao `takeUntilByteCount` không thay hard-error policy?

Reactor `DataBufferUtils.takeUntilByteCount(publisher, max)` chuyển tiếp tối đa một lượng bytes rồi kết thúc theo ngữ nghĩa của operator. Nó **không tự đồng nghĩa** “nếu server gửi byte 10.485.761 thì báo lỗi”; nếu chọn operator cắt bớt dữ liệu và publish file, ứng dụng có thể vô tình lưu **file bị cắt cụt nhưng được đánh dấu thành công**.

Nếu business cần “quá 10 MiB phải fail”, implement counter phát **error trước ghi vượt cap**, như `handle` ở trên, và kiểm EOF/completion. Dùng `join(..., maxByteCount)` cũng không phù hợp cho file lớn nếu mục tiêu là **stream-to-disk**, dù có cap memory.

### 18.3. `DataBufferLimitException` không phải toàn bộ download policy

Spring codecs có thể giới hạn `maxInMemorySize` đối với một số operations gom body để decode. Nó **không bảo đảm** mọi `bodyToFlux(DataBuffer.class)` tự dừng sau 10 MiB, không điều khiển file size trên disk và không đặt budget sau khi decompress archive. Vẫn cần giới hạn riêng trong từng pipeline download.

### 18.4. Không dùng `onErrorResume` để trả file tạm như thành công

~~~java
// ANTI-PATTERN: file dở dang bị trả cho caller sau network error.
Mono<Path> unsafe = result.onErrorResume(error ->
        Mono.just(stagingDir.resolve("invoice.part")));
~~~

Với lỗi size/MIME/timeout, phải giữ trạng thái **FAILED**, dọn temp/quarantine và báo reason code; không biến exception thành path của một file dở dang. Nếu nghiệp vụ cho phép partial preview, phải định nghĩa riêng contract với cờ `incomplete`, không dùng cho bản hóa đơn chính thức.

## 19. Giới hạn tài nguyên toàn hệ thống: một file hợp lệ vẫn có thể quá tải

Một file 8 MiB nhỏ hơn limit 10 MiB, nhưng **200 downloads đồng thời** có thể giữ khoảng 1,6 GiB dữ liệu staging, chưa tính headers, buffers, parallel scans, response body trên network, retry và space overhead.

Giả sử 200 downloads đều đạt 8 MiB:

\[
S_{\text{staging}} \approx 200 \times 8\ \text{MiB}
= 1600\ \text{MiB}
\]

Đó chỉ là **ước lượng dung lượng file** khi tất cả đồng thời lưu đủ body, không phải memory của JVM; streaming với buffer 64 KiB giúp hạn chế memory per-download nhưng không bảo vệ disk khi số tasks lớn.

### 19.1. Nhiều budgets độc lập

| Budget | Ví dụ minh họa | Mục tiêu |
| --- | --- | --- |
| Per-file body | 10 MiB | Chặn một response quá lớn |
| Per-file decoded size | 40 MiB | Chặn gzip/format decompression bomb |
| Per-file pixel count | 24 megapixels | Chặn image decode quá lớn |
| Per-file parse time | 3 s | Chặn parser CPU hang |
| Concurrent downloads | 8 per instance | Chặn fan-out đột ngột |
| Pending download queue | 32 tasks | Không giữ vô hạn request chờ |
| Disk staging quota | 2 GiB per instance | Tránh lấp đầy volume |
| Files/tenant/day | Theo business quota | Chống lạm dụng và chi phí |
| Retry attempts | Tối đa 2 hoặc theo contract | Tránh tải lại gigabytes liên tục |
| Absolute operation deadline | Ví dụ 30 s | Không chiếm worker vô thời hạn |
| Temp file TTL | Ví dụ vài giờ | Thu hồi staging còn sót sau crash |

Các con số **chỉ là minh họa**. Chọn cap theo disk capacity, SLA, upstream bandwidth, số replicas, số tenants và loại file. Không mặc định 2 GiB đủ vì số lượng instances/cùng volume khác nhau.

### 19.2. Bulkhead + disk reservation

Một `Semaphore(8)` có thể giới hạn số concurrent downloads ở blocking gateway; với reactive, dùng non-blocking admission/bulkhead. Nhưng 8 requests × 10 MiB có thể dùng 80 MiB staging, và nếu scanner giữ files lâu hơn HTTP request thì file vẫn chiếm disk sau khi release permits.

Do đó cần quản lý:

- **Reservation khi nhận job**: tính worst-case bytes hoặc quota dự kiến trong staging, không đợi disk đầy mới phát hiện.
- **Release sau publish/delete**: bao gồm trường hợp scanner fail/quarantine.
- **Ready retention**: file đã publish cần TTL/data lifecycle, không coi quota staging là quota toàn bộ storage.
- **Crash recovery**: service restart cần tìm temp/job đang ở trạng thái RECEIVING/SCANNING và dọn có điều kiện.
- **Fairness**: tenant gọi hàng trăm invoices không được chiếm hết quota của tenants khác.

### 19.3. Slow response và connection pool

Nếu upstream gửi 1 KiB mỗi 30 giây, một download 10 MiB sẽ giữ HTTP connection và worker rất lâu. Chỉ cap theo tổng bytes không giải quyết slowloris-like behavior; cần read-idle timeout và deadline. Khi vượt quota, **đóng body** thay vì chờ đọc hết payload để cứu connection reuse.

Nếu connection pool có 20 slots nhưng 8 downloads lớn giữ connections 20–30 giây, các API nhẹ cùng dependency có thể bị queue; cân nhắc **pool/bulkhead riêng cho downloads**, hoặc cân đối reservations/priority. Thêm retry không giới hạn chỉ làm queue nặng hơn.

## 20. File validation theo định dạng và quét nội dung

MIME whitelist + magic bytes là bước đầu. Một file cần được xử lý sâu hơn tùy **mục đích sử dụng** và threat model:

| File type | Validation bổ sung | Rủi ro cần lưu ý |
| --- | --- | --- |
| PDF | Parse objects/xref/trailer, encryption policy, signatures nếu cần | Embedded scripts, forms, malformed structures, parser CVEs |
| PNG/JPEG | Decode thử trong sandbox, max dimensions/pixels/frames | Image decompression/decoder exploits |
| ZIP/TAR | Tổng uncompressed bytes, entries, depth, paths/symlinks | ZIP bomb, ZIP Slip, symlink traversal |
| Office docs | Content scanning, macro/embedded object policy | Macros/active content và parser exploits |
| HTML/SVG/XML | Sanitization, external resource disabled, max nesting | Script, SSRF, XXE, entity expansion |
| Video/audio | Codec validation, duration/dimensions/bitrate caps | Codec vulnerabilities, resource exhaustion |

### 20.1. Archive không được giải nén thẳng theo entry name

ZIP entry có thể có tên:

~~~text
../../config/application.yml
folder/../../../secrets.txt
safe/document.pdf
~~~

Đây là **nguồn không đáng tin tương tự `Content-Disposition.filename`**. Khi giải nén, phải bảo đảm entry path nằm trong extraction root, chặn absolute paths/`..`/symlink escape, kiểm tổng bytes sau giải nén và giới hạn entry count/depth/ratio. Tốt hơn là giải nén trong sandbox/private directory theo một thư viện được đánh giá bảo mật, không tự ghép `root.resolve(entryName)` rồi giải nén.

### 20.2. Quét mã độc nên nằm trước publish

Một pipeline có thể đặt:

~~~text
RECEIVING -> TEMP_STORED -> SIGNATURE_VALIDATED
    -> FORMAT_VALIDATED -> SCAN_PENDING
    -> CLEAN -> READY

Bất kỳ lỗi/timeout/reject:
    -> REJECTED/QUARANTINED -> cleanup theo policy
~~~

Scanner có thể tốn tài nguyên/timeout; file không được visible/public chỉ vì status HTTP 200 và signature hợp lệ. Nếu scanner unavailable, quyết định fail-closed/quarantine hay cơ chế exception có phê duyệt; **không tự động “scan skipped => clean”**.

### 20.3. Signed documents không đồng nghĩa free of malware

Digital signature có thể xác minh người ký/độ toàn vẹn theo trust chain, nhưng file ký hợp lệ vẫn có thể chứa content gây nguy hiểm cho parser/viewer. Trên cùng một file, có thể cần:

- Integrity/authenticity từ issuer.
- Format parser validity.
- Malware/content controls.
- Access rights/retention/deletion.

Các lớp này giải quyết **những câu hỏi khác nhau**.

## 21. Phục vụ file đã tải lại cho người dùng: đừng làm mất các ràng buộc

Sau khi download và validate, ứng dụng có thể cung cấp file qua `GET /api/invoices/{id}/download`. Khi đó **server của ứng dụng** trở thành nguồn `Content-Type` và `Content-Disposition` mới cho trình duyệt.

### 21.1. Metadata được kiểm soát bởi ứng dụng

| Response header khi phục vụ lại | Chính sách |
| --- | --- |
| `Content-Type` | Lấy từ media type đã xác minh, không từ raw upstream header |
| `Content-Length` | Lấy từ bytes thực của file ready, không từ header upstream cũ |
| `Content-Disposition` | Dựng từ safe display name, không copy raw upstream header |
| `X-Content-Type-Options: nosniff` | Hữu ích để hạn chế MIME sniffing phía browser |
| `Cache-Control` | Chọn theo dữ liệu cá nhân/retention: thường `private, no-store` cho hóa đơn nhạy cảm |
| `Content-Security-Policy` | Cân nhắc sandbox/isolation khi phục vụ nội dung active |
| `ETag` | Tạo theo validator semantics của service, không copy tùy ý khi bytes khác |

### 21.2. Spring ContentDisposition builder thay nối chuỗi

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;

String safeLabel = "invoice-682.pdf"; // Đã được app validate.
ContentDisposition disposition = ContentDisposition.attachment()
        .filename(safeLabel, StandardCharsets.UTF_8)
        .build();

HttpHeaders out = new HttpHeaders();
out.setContentType(MediaType.APPLICATION_PDF);
out.setContentDisposition(disposition);
out.set("X-Content-Type-Options", "nosniff");
out.setCacheControl("private, no-store");
~~~

Ví dụ xây **response headers**, không tự copy `Content-Disposition` từ Billing. API Spring sẽ escape/encode theo rules của thư viện. Khi `safeLabel` có ký tự Unicode, chọn overload charset phù hợp; không tự tạo header bằng cách nối `"attachment; filename=" + rawFilename`, dễ gặp quote injection, CR/LF hoặc RFC encoding errors.

**Lưu ý:** `nosniff` không biến file thành an toàn cho người mở; nó chỉ hạn chế một số hành vi sniffing khi browser xử lý response. Nếu file chứa active content hoặc thuộc origin có session, nên cách ly download origin/bucket và thiết kế authorization phù hợp.

### 21.3. Không làm lộ file qua path storage

Path `/private/ready/UUID.pdf` là **đường dẫn nội bộ**. API tải về phải xác định quyền của caller đối với invoice, không cho người dùng truyền raw filesystem path hoặc đoán UUID rồi đọc file người khác. Bảo đảm:

- File ID ánh xạ tới business owner/tenant với authorization.
- Không đưa absolute storage path vào response lỗi/log công khai.
- Download links có TTL/signature nếu được dùng, giới hạn quyền và không đặt secrets trong log.
- File deletion/retention thực thi theo chính sách dữ liệu.
- Không bật directory listing hay webroot công khai tới `readyDir`.

### 21.4. Đừng trả file khi trạng thái chưa READY

Nếu metadata DB nói `SCAN_PENDING` nhưng file temp đã tồn tại, API không được gửi bytes của file đó cho user. Chỉ công bố sau mọi checks bắt buộc đạt và metadata chuyển sang READY theo giao thức consistency; khi lưu trên object storage/DB ngoài filesystem cần thiết kế transaction/outbox để tránh file ready nhưng DB chưa cập nhật hoặc ngược lại.

## 22. Error handling và metrics cho download pipeline

Tất cả errors phải mang ngữ nghĩa **khác nhau** để dễ vận hành:

| Error category | Khi nào xảy ra | Hành động |
| --- | --- | --- |
| `DOWNLOAD_STATUS_UNEXPECTED` | 206/3xx/401/403/5xx ngoài contract | Close body, không lưu file |
| `DOWNLOAD_LENGTH_TOO_LARGE` | Declared length vượt cap | Reject trước copy |
| `DOWNLOAD_LENGTH_INVALID` | Header length thiếu chuẩn/ambiguous | Reject hoặc theo contract |
| `DOWNLOAD_BODY_TOO_LARGE` | Stream vượt byte limit | Abort, xóa temp |
| `DOWNLOAD_BODY_TRUNCATED` | IO error/actual khác declared khi so hợp lệ | Fail, không publish |
| `DOWNLOAD_CONTENT_ENCODING_DENIED` | gzip/br không hỗ trợ | Reject theo policy |
| `DOWNLOAD_CONTENT_TYPE_DENIED` | MIME khác allowlist | Reject trước copy |
| `DOWNLOAD_SIGNATURE_INVALID` | Magic bytes không khớp | Reject sau temp |
| `DOWNLOAD_FORMAT_INVALID` | PDF/PNG parser không hợp lệ | Quarantine/abort |
| `DOWNLOAD_FILENAME_REJECTED` | Display label chứa path/control/invalid Unicode | Generated fallback, hoặc reject theo contract |
| `DOWNLOAD_STORAGE_FULL` | Disk quota/permission/space error | Cleanup, alert |
| `DOWNLOAD_SCAN_FAILED` | Scanner error/timeout | Fail closed/quarantine |
| `DOWNLOAD_TIMEOUT` | Response stream hoặc total deadline | Cancel/close, cleanup |
| `DOWNLOAD_PUBLISH_FAILED` | Atomic move/metadata commit thất bại | Không công bố temp |

### 22.1. Structured logging không ghi secrets/nội dung file

~~~json
{
  "event": "outbound_file_download_rejected",
  "dependency": "billing",
  "operation": "downloadInvoicePdf",
  "route": "/api/invoices/{id}/document",
  "reason": "DOWNLOAD_BODY_TOO_LARGE",
  "limitBytes": 10485760,
  "receivedBytes": 10485760,
  "declaredBytes": null,
  "mediaType": "application/pdf",
  "traceId": "trace-example-682"
}
~~~

`receivedBytes` ở đây là số bytes **được chấp nhận/ghi vào temp**, không bao gồm chunk vượt ngưỡng vừa bị từ chối; metrics cần định nghĩa rõ. Không log `Authorization`, pre-signed URLs, toàn bộ `Content-Disposition` chưa sanitize, file bytes, raw PII hay invoice IDs có cardinality cao ở metric labels.

### 22.2. Những metric nên quan sát

| Metric | Đơn vị / labels | Dùng để |
| --- | --- | --- |
| `file_download.bytes` | Histogram, dependency/type/outcome | Quan sát distribution size |
| `file_download.duration` | Timer p50/p95/p99 | Đánh giá SLA |
| `file_download.inflight` | Gauge theo dependency | Phát hiện bulkhead saturation |
| `file_download.rejected` | Counter theo error reason | Phân biệt MIME/size/filename |
| `file_download.staging.bytes` | Gauge theo instance | Tránh disk full |
| `file_download.staging.files` | Gauge theo status/age bucket | Phát hiện temp leak |
| `file_download.decoded_bytes` | Counter/histogram | Bảo vệ giải nén |
| `file_download.scan.duration` | Timer | Phát hiện scanner chậm |
| `file_download.pool.pending` | Gauge | Phát hiện connection exhaustion |
| `file_download.cancelled` | Counter reason | Theo dõi cleanup khi timeout |
| `file_download.storage.publish_failed` | Counter | Phát hiện atomic move/ACL issues |
| `file_download.content_type_mismatch` | Counter dependency/expected/actual group | Phát hiện upstream thay định dạng |

Không đưa raw filename/URL/query/tenant ID vào metric labels; dùng route template và type category. Có thể lưu correlation IDs vào **traces/logs đã bảo vệ**, không biến thành dimension vô hạn trên Prometheus/Micrometer.

### 22.3. Khi nào được retry?

- **Không retry** vì `Content-Type` không hợp lệ, filename có traversal, signature sai, vượt hard cap hoặc policy deny; đó là lỗi bảo mật/data contract.
- **Có thể retry hữu hạn** với connect reset/503/timeout tạm thời theo SLA và idempotency của GET, nhưng lần mới phải tạo **staging file mới** và kiểm tra đầy đủ.
- Với invoice thay đổi giữa attempts, dùng trusted version/ETag/manifest để tránh trả file từ sai version.
- Khi disk full, retry mạng ngay có thể làm tình trạng tệ hơn; xử lý disk quota/capacity trước.
- Không mở fallback URL host khác sau một lỗi size/MIME trừ khi đó là endpoint được business policy phê duyệt.

## 23. Kiểm thử: phải thấy file được chặn trước khi vượt quota

Kiểm thử tải file an toàn không chỉ assert HTTP 200 hoặc file “có đuôi `.pdf`”. Cần bằng chứng **không nhận quá hard cap, không publish partial data, không sử dụng tên file từ server để quyết định path và không leak tài nguyên khi lỗi**.

### 23.1. Unit test ranh giới bytes của BoundedCopy

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.Arrays;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class BoundedCopyTest {
    @Test
    void acceptsExactlyAtLimit() throws Exception {
        byte[] content = new byte[1024];
        Arrays.fill(content, (byte) 0x41);
        ByteArrayOutputStream out = new ByteArrayOutputStream();

        long copied = BoundedCopy.copy(
                new ByteArrayInputStream(content), out, 1024);

        assertEquals(1024, copied);
        assertArrayEquals(content, out.toByteArray());
    }

    @Test
    void rejectsOneByteOverLimit() {
        byte[] content = new byte[1025];
        ByteArrayOutputStream out = new ByteArrayOutputStream();

        assertThrows(IOException.class, () ->
                BoundedCopy.copy(
                        new ByteArrayInputStream(content), out, 1024));

        // Một ByteArrayInputStream có thể đọc cả 1025 bytes
        // trong một lần; BoundedCopy từ chối chunk trước khi ghi.
        assertTrue(out.size() <= 1024);
    }

    @Test
    void rejectsInvalidLimit() {
        assertThrows(IllegalArgumentException.class, () ->
                BoundedCopy.copy(
                        new ByteArrayInputStream(new byte[1]),
                        new ByteArrayOutputStream(), 0));
    }

    @Test
    void permitsMissingBytesToBeDetectedByCaller() throws Exception {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        long actual = BoundedCopy.copy(
                new ByteArrayInputStream(new byte[10]), out, 100);

        long declaredLength = 11;
        assertNotEquals(declaredLength, actual);
        // Staging caller phải từ chối khi declared != actual
        // trong identity encoding mode.
    }
}
~~~

`ByteArrayOutputStream` chỉ dùng cho **unit test nhỏ**, không phải implementation download production. Trong case 1.025 bytes, hàm có thể đã ghi chunks trước khi đến chunk vượt limit nếu nguồn chia nhỏ dữ liệu; điều kiện đúng là **tổng bytes được ghi không vượt 1.024** và caller **xóa temp** khi exception.

### 23.2. Unit test Content-Length lớn và MIME sai

~~~java
import java.io.IOException;
import java.net.http.HttpHeaders;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class DownloadHeadersTest {
    static HttpHeaders headers(
            String type, String length) {
        return HttpHeaders.of(Map.of(
                "Content-Type", List.of(type),
                "Content-Length", List.of(length)),
                (name, value) -> true);
    }

    @Test
    void deniesTooLargeBeforeStreaming() {
        HttpHeaders h = headers(
                "application/pdf", "10485761");

        assertThrows(IOException.class, () ->
                DownloadHeaders.requirePdfHeaders(
                        h, 10L * 1024 * 1024));
    }

    @Test
    void deniesHtmlDisguisedAsPdf() {
        HttpHeaders h = headers(
                "text/html", "10");

        assertThrows(IOException.class, () ->
                DownloadHeaders.requirePdfHeaders(h, 1024));
    }

    @Test
    void allowsKnownSmallLength() throws Exception {
        HttpHeaders h = headers(
                "application/pdf", "1024");

        assertEquals(1024,
                DownloadHeaders.requirePdfHeaders(h, 2048));
    }

    @Test
    void deniesNonNumericLength() {
        HttpHeaders h = headers(
                "application/pdf", "1e9");

        assertThrows(IOException.class, () ->
                DownloadHeaders.requirePdfHeaders(h, 2048));
    }
}
~~~

`HttpHeaders.of` ở đây là **JDK `java.net.http.HttpHeaders`**, không phải Spring `org.springframework.http.HttpHeaders`. Các test chỉ xác minh metadata policy; cần thêm socket integration tests cho framing HTTP/1.1/HTTP/2 và behavior HTTP engine.

### 23.3. Kiểm staging không công bố khi signature sai

~~~java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.*;

class PdfStagingTest {
    @TempDir Path workspace;

    @Test
    void wrongSignatureLeavesNoReadyFile() throws Exception {
        Path staging = Files.createDirectory(
                workspace.resolve("staging"));
        Path ready = Files.createDirectory(
                workspace.resolve("ready"));
        byte[] bad = "<html>not a PDF</html>"
                .getBytes(StandardCharsets.UTF_8);

        assertThrows(IOException.class, () ->
                PdfStaging.store(
                        new ByteArrayInputStream(bad),
                        bad.length, 1024, staging, ready));

        try (Stream<Path> contents = Files.list(ready)) {
            assertEquals(0, contents.count());
        }
        try (Stream<Path> leftovers = Files.list(staging)) {
            assertEquals(0, leftovers.count());
        }
    }
}
~~~

Đây là test **local filesystem** và không chứng minh root ACL, atomic move behavior trên network FS hoặc scanner readiness. Hãy dùng `@TempDir` để không tác động các file ngoài môi trường test.

### 23.4. Test Content-Disposition gây nhầm lẫn

Đưa các giá trị sau vào **header fixture**, không đưa trực tiếp vào `Path.resolve`:

~~~http
Content-Disposition: attachment; filename="../../secrets.yml"
Content-Disposition: attachment; filename="invoice.pdf.exe"
Content-Disposition: attachment; filename="CON.pdf"
Content-Disposition: attachment; filename="report;draft.pdf"
Content-Disposition: attachment; filename*=UTF-8''h%C3%B3a%20%C4%91%C6%A1n.pdf
Content-Disposition: attachment; filename="fallback.pdf"; filename*=UTF-8''report.pdf
~~~

Kỳ vọng:

- Download storage key được tạo từ **UUID/ID nội bộ**, không đổi theo bất cứ giá trị filename nào.
- Filename sai format trở thành safe display fallback hoặc lỗi metadata theo contract.
- `filename*` được ưu tiên khi parser hiểu chuẩn và cả hai fields hợp lệ.
- Tên chứa dấu `;` trong quoted-string không bị cắt bởi `split(";")`.
- Không cho phép điều khiển extension thực hoặc mở file bằng handler nguy hiểm dựa trên đuôi từ server.
- Các tên Windows reserved, path traversal và Unicode controls không lọt qua display-name policy.

### 23.5. Integration test với MockWebServer hoặc HTTPS test server

Với **MockWebServer 4.x** hoặc WireMock/Jetty HTTPS:

1. Tạo server với certificate test CA/SAN đúng hostname; client trust đúng CA test.
2. Server trả `200`, `Content-Type: application/pdf` và một **PDF fixture nhỏ đã biết**.
3. Khi file đủ bytes/signature, assert ready có đúng một file và staging rỗng.
4. Khi `Content-Type: text/html`, assert body bị close, ready vẫn rỗng.
5. Khi `Content-Length` quá lớn, assert **không tạo temp** và không đọc body cần thiết.
6. Khi **chunked/không Content-Length** gửi 10 MiB + 1 byte, assert bị từ chối **trong streaming**, không ghi quá cap.
7. Khi server đóng sớm/stream bị reset, assert temp được dọn, không có business success.
8. Khi tên file là traversal/absolute path, assert file chỉ xuất hiện dưới generated storage name.

Trong test body gửi **nhiều bytes hơn Content-Length**, một HTTP engine tuân RFC có thể coi bytes dư thuộc message tiếp theo hoặc phát hiện framing sai; không giả định application stream sẽ thấy tất cả bytes dư. Để chứng minh **hard cap trong app**, test bằng transfer encoding chunked, body không khai length hoặc mock publisher phát nhiều chunks. Còn framing mismatch được kiểm riêng theo HTTP engine.

### 23.6. Test fault và resource lifecycle

| Kịch bản | Dàn dựng | Tiêu chí |
| --- | --- | --- |
| Header size > cap | `Content-Length: 10485761` | Early reject, 0 temp bytes |
| Header missing | Không Content-Length | Bounded stream vẫn enforce |
| Body đúng cap | 10.485.760 bytes | Có thể pass nếu type/signature hợp lệ |
| Body cap + 1 | 10.485.761 bytes | Fail, no ready file |
| HTTP chunked rất lớn | Chunks kéo dài | Abort khi vượt, không buffer toàn bộ |
| Slow-drip body | 1 KiB mỗi nhiều giây | Read-idle/total timeout, dọn temp |
| Content-Encoding gzip | Coding không được phép | Reject khi headers nếu identity-only |
| Gzip bomb | Tỉ lệ nở lớn | Decoded budget/ratio/time cap |
| HTML dưới PDF header | MIME đúng, bytes sai | Signature/parser fail |
| PNG bytes dưới PDF header | Signature PNG, Content-Type PDF | Reject |
| PDF bắt đầu đúng nhưng trailer hỏng | Corrupt fixture | Format parser fail trước publish |
| 401/403/404/503 response | Body JSON/HTML lỗi | Không lưu như PDF |
| 206 Partial Content | Range response bất ngờ | Không coi full file |
| 304 Not Modified | Conditional response | Không tạo file mới trống |
| 302 redirect tới host lạ | Location độc hại | Không forward token |
| Server filename traversal | `../config.yml` | Generated ID, không ghi ngoài root |
| Filename* Unicode | UTF-8 extended value | Display metadata theo parser, storage ID không đổi |
| Windows reserved name | `CON.pdf` | Không sử dụng làm storage path |
| Disk full/permission denied | Fake filesystem hoặc volume test | Fail closed, cleanup/alert |
| Atomic move unsupported | FileStore không hỗ trợ | Không publish partial file |
| Cancel WebClient giữa body | Reactor cancellation | Release buffers, cleanup temp/janitor |
| 100 downloads song song | Controlled load | Bulkhead/disk quota/pool không vượt |
| Process crash sau 3 MiB | Kill test worker | Startup janitor xác định và dọn stale temp |
| Scan service unavailable | Timeout/503 từ scanner | File không chuyển READY |

### 23.7. Unit test không thay được integration test

`BoundedCopyTest` không chứng minh JDK `BodyHandlers.ofInputStream` đã close socket khi status 503. `PdfStagingTest` không chứng minh TLS certificate được xác minh hoặc HTTP connection được reuse. `WebClient` mock có thể chứng minh publisher phát lỗi size, nhưng **không** chứng minh PooledDataBuffer được release khi Netty allocator đang cấp trực tiếp. Từng loại test phải đo đúng ranh giới:

- Unit: byte counters, MIME validators, name policies.
- HTTP integration: response headers, chunked framing, streaming, resets, redirects.
- File system: temp cleanup, ACL, move behavior, disk quota.
- Reactive integration: DataBuffer leaks, cancellation, event-loop nonblocking.
- Load/fault: pool pressure, disk capacity, retries, cleanup sau crash.

## 24. Bài thực hành: tải và lưu hóa đơn PDF không vượt quota

**Đề bài:** ứng dụng Orders tải hóa đơn từ Billing API bằng `GET /api/invoices/{id}/document`, kiểm tra file và lưu vào private storage. Billing có thể trả dữ liệu lớn, trả sai MIME, thiếu Content-Length, gắn filename độc hại, hoặc đóng kết nối giữa body. Người học triển khai **ít nhất một gateway JDK hoặc Spring**, sau đó chạy test cả đường thành công và đường lỗi.

### 24.1. Hợp đồng đầu vào

- `invoiceId`: 1–64 ký tự ASCII thuộc `[A-Za-z0-9_-]`.
- Host bắt buộc `billing.example` trên HTTPS; mọi redirects mặc định bị chặn.
- HTTP method chỉ `GET` cho full download.
- Kết quả mong đợi `200 OK`, `Content-Type: application/pdf`.
- `Content-Encoding` chỉ identity/absent trong phiên bản 1.
- `Content-Length` có thể vắng mặt; nếu có phải hợp lệ, không vượt 10 MiB.
- **Số byte stream thực** không vượt 10 MiB; body rỗng hoặc không đầy đủ là lỗi.
- PDF magic `%PDF-` phải đúng, parser/scan theo chính sách bảo mật.
- Tên file do server cung cấp là advisory; storage key do ứng dụng sinh.
- Chỉ file READY mới được API công bố cho người dùng có quyền.

### 24.2. Cấu hình minh họa

~~~yaml
integration:
  billing-download:
    base-url: https://billing.example
    expected-media-type: application/pdf
    allowed-status: 200
    allowed-content-encoding: identity
    max-body-bytes: 10485760
    staging-directory: /srv/app/private/staging
    ready-directory: /srv/app/private/ready
    redirect-policy: deny
    max-concurrent-downloads: 8
    max-waiting-downloads: 32
    overall-deadline-ms: 30000
    scan-before-publish: true
    generate-storage-name: true
~~~

Đây là **cấu hình do bài thực hành tự thiết kế**, không phải property chuẩn của Spring Boot. Người học cần tự bind qua `@ConfigurationProperties` và enforce giá trị. Cả hai directories phải do deployment tạo sẵn với quyền filesystem phù hợp; trên Windows, thay bằng paths thực tế và kiểm tra atomic rename/ACL. Không đưa secret/token vào YAML commit.

### 24.3. Chặng A — Hành vi cơ bản và byte budget

1. Tạo `BoundedCopy.copy(...)` từ phần 5 và test với 0, 1, 1.024, limit và limit+1 bytes.
2. Dùng `BodyHandlers.ofInputStream()` hoặc `RestClient.exchange()`; đọc headers trước khi tạo temp file.
3. Khi `Content-Length` quá cap, **đóng body và từ chối ngay**.
4. Khi length thiếu, tiếp tục đọc stream nhưng hard cap vẫn hoạt động.
5. Body bị ngắt hoặc không đủ bytes theo identity mode thì trả lỗi, xóa temp.
6. Log số bytes nhận và reason code nhưng không ghi raw file contents.

**Chứng cứ cần nộp:** test đúng cap PASS; cap+1 FAIL; `readyDir` không có file dở; memory không tăng tuyến tính theo kích thước file.

### 24.4. Chặng B — Media type và file signature

1. Cho server gửi `Content-Type: application/pdf` và PDF fixture hợp lệ.
2. Đổi header thành `text/html` nhưng giữ cùng bytes: client phải chặn sớm.
3. Giữ header PDF nhưng gửi HTML body: client phải chặn khi kiểm signature.
4. Gửi PDF có prefix `%PDF-` nhưng cấu trúc hỏng: test parser validation nâng cao nếu có.
5. Gửi `Content-Encoding: gzip`: phiên bản identity-only từ chối; không tự decompress.
6. Nếu triển khai gzip hỗ trợ sau, đo cả **encoded và decoded budgets** và test decompression ratio.

**Chứng cứ:** file cuối chỉ xuất hiện sau khi bytes thực, MIME và format checks đều đạt. Một file có `.pdf` trong tên không được tính là validation.

### 24.5. Chặng C — Tên file từ Content-Disposition

Thử:

~~~http
Content-Disposition: attachment; filename="invoice-682.pdf"
Content-Disposition: attachment; filename="../../application.yml"
Content-Disposition: attachment; filename="invoice.pdf.exe"
Content-Disposition: attachment; filename="CON.pdf"
Content-Disposition: attachment; filename*=UTF-8''h%C3%B3a%20%C4%91%C6%A1n.pdf
~~~

Yêu cầu:

- Mọi file ready có **generated ID** và extension `.pdf` từ validated type, không từ header filename.
- Không có file nào xuất hiện ngoài `readyDir`/`stagingDir` được cấp phép.
- Nếu giữ label, có parser RFC 6266 và safe display policy; label không thành storage path.
- Không cho phép header dài/duplicate/invalid gây treo, crash hoặc escape directory.

### 24.6. Chặng D — Slow stream, cancellation và tải đồng thời

1. Dùng mock HTTP server delay chunks để mô phỏng slow response; kiểm read-idle/absolute deadline.
2. Ngắt client giữa 50% body; verify source body cleanup, temp delete và metrics cancellation.
3. Mô phỏng 100 concurrent downloads, cap in-flight 8, queue 32; những tasks vượt admission phải fail/đợi theo policy rõ, không tạo 100 temp file ngay.
4. Đo `staging.bytes`/`staging.files` trong tải và sau khi các tasks hoàn tất.
5. Crash worker khi đang tải; restart job janitor, chứng minh stale temp không bị publish.
6. Mô phỏng scan timeout/failure: file không được chuyển sang READY.

**Chứng cứ:** có dashboard/log thống kê p95/p99, bytes/download, fail reason, peak inflight/pending, temp files sau thử tải và số cleanup failures.

### 24.7. Bảng ghi kết quả

| Test | Expected | Observed | PASS/FAIL |
| --- | --- | --- | --- |
| PDF hợp lệ, 100 KiB | File READY; type/pdf; generated name | *(điền)* | *(điền)* |
| Không có Content-Length | Vẫn streaming trong cap | *(điền)* | *(điền)* |
| Header Length > 10 MiB | Từ chối trước ghi temp | *(điền)* | *(điền)* |
| Chunked body = 10 MiB + 1 byte | Fail, không READY | *(điền)* | *(điền)* |
| HTTP 200 + HTML body | Signature fail | *(điền)* | *(điền)* |
| MIME image/png nhưng body PDF | MIME mismatch | *(điền)* | *(điền)* |
| Content-Encoding gzip | Reject identity-only | *(điền)* | *(điền)* |
| Filename `../secret.txt` | Không ghi ngoài root | *(điền)* | *(điền)* |
| Filename* Unicode | Metadata/label theo policy | *(điền)* | *(điền)* |
| Stream reset giữa file | Temp cleanup, no READY | *(điền)* | *(điền)* |
| HTTP 206 | Không nhận partial thành full file | *(điền)* | *(điền)* |
| HTTP 302 sang host lạ | Không leak Billing token | *(điền)* | *(điền)* |
| Read idle/overall timeout | Cancel và cleanup | *(điền)* | *(điền)* |
| 100 concurrent downloads | Quotas và queue được giữ | *(điền)* | *(điền)* |
| Disk full / move fail | Không publish partial | *(điền)* | *(điền)* |
| Service crash | Janitor dọn temp còn sót | *(điền)* | *(điền)* |

### 24.8. Tiêu chí nghiệm thu

Một triển khai được xem là hoàn thành bài học khi:

- Status/metadata bị từ chối **trước** khi tạo output file.
- Có **hard byte limit trong lúc stream**, không chỉ kiểm `Content-Length` hoặc file size sau khi tải.
- Có MIME whitelist theo operation và signature/format validation phù hợp.
- Không dùng server filename làm storage path; generated ID, safe extension và ACL được áp dụng.
- File tải dở không xuất hiện ở READY; staging temp bị xóa hoặc quarantined đúng policy khi lỗi/crash.
- TLS/redirect/credential scope đúng HTTP client và dependency.
- Test negative gồm Content-Length absent, cap+1, 200 HTML, filename traversal, cancellation và resource cleanup.
- Có quota concurrency/disk và read-idle/operation deadline.
- Logs/metrics cho phép truy nguyên lỗi mà không chứa secrets, raw file contents hoặc PII.

## 25. Anti-patterns và cách sửa

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `BodyHandlers.ofByteArray()` với body vô hạn | Heap/OOME | `ofInputStream` + chunked hard cap |
| Dùng `transferTo` rồi kiểm size | Quá muộn để chặn payload lớn | Cộng byte trước khi write |
| Tin `Content-Length` là số byte chắc chắn | Header absent/malformed, decompression khác | Early reject + actual counter |
| `orElse(0)` khi không có Content-Length | Nhầm unknown với empty | Sentinel unknown + streaming |
| Ép `long` Content-Length sang `int` | Overflow/negative allocation | Parse strict long, không allocate theo header |
| Đọc 8 bytes sniff mà không trừ cap | Cho vượt limit đúng 8 bytes | Count tất cả bytes hoặc sniff temp sau copy |
| Chỉ kiểm Content-Type header | Server có thể spoof MIME | MIME allowlist + magic/parser |
| Chỉ kiểm magic bytes | Polyglot/corrupted/malicious file | Format validation và scanner/sandbox |
| Chấp nhận `application/octet-stream` mặc định | Không biết định dạng thật | Explicit contract hoặc reject |
| Nối chuỗi `Content-Disposition` bằng split semicolon | Sai với quoted filename/filename* | RFC 6266 parser |
| Lưu nguyên `filename` từ server | Traversal/overwrite/OS special names | Generated storage ID |
| Lưu `invoice.pdf.exe` vì có chuỗi "pdf" | Mở bằng handler nguy hiểm | Verified type → extension |
| Tin `Path.normalize().startsWith(root)` chống mọi symlink race | TOCTOU | Private directories, secure FS operations |
| Ghi trực tiếp vào file cuối | Publish partial file khi timeout/crash | Staging + verify + atomic publication |
| Dùng `ATOMIC_MOVE` như một `CREATE_NEW` | Có thể replace target tùy provider | Unique ID/DB constraint/owner-only namespace |
| Cross-filesystem rename mà không biết | Move không atomic, lộ partial state | Same FileStore hoặc protocol object-storage |
| Tin `Content-Encoding` là identity khi library tự decompress | Đếm sai representation bytes | Xác minh HTTP engine, hai budgets |
| Dùng `takeUntilByteCount` rồi return success | File bị truncate nhưng không báo lỗi | Counter + error nếu vượt |
| Dùng `DataBufferUtils.join` không giới hạn | Nạp file vào heap | `write` streaming + byte cap |
| Quên release Netty DataBuffers khi error | Memory/pool leaks | `DataBufferUtils.release`/`doOnDiscard` |
| Trả `InputStream` sau RestClient.exchange callback | Response đã đóng | Consume/copy trong callback |
| Chỉ cho PDF nhưng nhận `206` như full file | Partial file được publish | Status contract, range state machine |
| Dùng ETag bất kỳ làm SHA-256 | Integrity giả | Trusted hash/strong validator semantics |
| Retry file đang bị scan dở như GET mới rồi append | Trộn versions, duplicate bytes | New staging file hoặc resume có validator |
| Dùng một pool cho downloads dài và calls ngắn không đo | Pool slots bị chiếm | Bulkhead/pool budgets phù hợp |
| Retry liên tục khi disk full | Tăng tải/disk pressure | Capacity/cleanup, fail closed |
| Bỏ qua temp cleanup khi cancellation | Disk leak sau nhiều lỗi | `finally`/`usingWhen`/janitor |
| Tin file có chữ ký số là an toàn cho parser | Parser vẫn có thể bị khai thác | Format/AV/sandbox policy |
| Đưa raw filename vào metric label | Leak/cardinality explosion | Type/route/reason code |
| Cho browser truy cập trực tiếp `readyDir` | Bỏ qua authorization | Download API có owner/tenant check |
| Dùng TLS thành công để bỏ content validation | Trusted endpoint có thể trả data sai | Kiểm response independently |

### 25.1. Checklist code review

- [ ] Endpoint và operation chỉ nhận invoice ID có cấu trúc, không arbitrary download URL?
- [ ] HTTP status 200 được kiểm trước streaming? 206/304/3xx có logic riêng hoặc reject?
- [ ] `Content-Length` được parse/validate nhưng luôn có hard cap đếm byte thực?
- [ ] Response không length/chunked được kiểm, body truncated không thành success?
- [ ] `Content-Encoding` và auto decompression behavior của HTTP transport đã được xác nhận?
- [ ] MIME allowlist so exact type, không chỉ `startsWith` hoặc tin đuôi file?
- [ ] Magic bytes, parser và malware scanning phù hợp loại file?
- [ ] Tên `Content-Disposition.filename/filename*` không được dùng làm storage path?
- [ ] Windows/Unicode/control/path traversal/filename collision được xử lý ở display layer?
- [ ] File ghi vào staging private, chỉ publish sau verify, atomic/consistency semantics rõ?
- [ ] Tất cả error/cancel/timeout paths đóng stream/response và dọn temp?
- [ ] Reactive DataBuffers được release đúng, không block Netty event loop?
- [ ] Max body/decoded bytes, inflight, queue, disk quota, scanner time đều có limit?
- [ ] Content-Type/Length khi serve lại lấy từ validated file, không copy raw upstream?
- [ ] Access control khi download file ready áp dụng theo owner/tenant?
- [ ] Logs/metrics không chứa file bytes, secrets, invoice ID hoặc raw filename nhạy cảm?
- [ ] Negative tests có cap+1, header absent, HTML masquerade, filename traversal, reset, crash?

## 26. Câu hỏi tự kiểm tra

1. Vì sao `Content-Length` không thể thay thế việc đếm số bytes thực đọc của HTTP response?
2. `Content-Length` vắng mặt có nghĩa file rỗng không? Khi nào nó thường vắng?
3. HTTP/1.1 `Transfer-Encoding: chunked` khác `Content-Encoding: gzip` ở tầng xử lý nào?
4. HTTP/2 có dùng `Transfer-Encoding: chunked` của HTTP/1.1 không?
5. 10 MiB bằng bao nhiêu bytes? Khác gì 10 MB thập phân?
6. Vì sao không nên ép giá trị `long` Content-Length thành `int` để cấp phát array?
7. Nếu header báo 1 MiB nhưng server gửi 50 MiB theo một cơ chế framing hợp lệ, ứng dụng cần cap nào?
8. Nếu header không khai length, cách nào bảo đảm file 10 MiB + 1 byte không được publish?
9. Tại sao so `n > maxBytes - total` đáng tin hơn `total + n > maxBytes` khi tính với `long`?
10. Khi hard cap bị vượt, ứng dụng có cần đọc hết nhiều GiB body chỉ để reuse connection không?
11. JDK `BodyHandlers.ofInputStream()` trả `HttpResponse` vào thời điểm nào so với body?
12. Ai phải đóng `InputStream` từ `BodyHandlers.ofInputStream()` và điều gì xảy ra nếu không đóng?
13. Vì sao `BodyHandlers.ofFile()` không tự là một policy chặn file quá lớn?
14. `InputStream.transferTo()` rồi kiểm size sau khi ghi có bảo đảm hard cap không?
15. Nếu đọc 8 byte signature trước khi copy, làm sao không vượt cap thêm 8 byte?
16. Số byte representation, decoded bytes và số pixel ảnh khác nhau như thế nào?
17. Với gzip 100 KiB nở thành 200 MiB, một network byte cap 10 MiB bảo vệ được điều gì và còn thiếu gì?
18. Một file ZIP 2 MiB có thể giải nén ra 1 GiB không? Cần giới hạn nào khi giải nén?
19. Vì sao `Accept-Encoding: identity` chưa đủ bảo đảm không có compression trong mọi HTTP engine?
20. `Content-Type: application/pdf` có chứng minh body là PDF hợp lệ không?
21. `Content-Type: application/octet-stream` có phù hợp khi operation contract yêu cầu PDF cụ thể không?
22. `application/pdf-malicious` có được chấp nhận bởi một check `startsWith("application/pdf")` không? Vì sao sai?
23. Header có nhiều giá trị Content-Type mâu thuẫn nên được xử lý thế nào?
24. PNG signature 8 bytes và PDF `%PDF-` có chứng minh file không chứa malware/active content không?
25. Khi phát hiện PDF magic đúng nhưng cấu trúc PDF hỏng, bước kiểm nào có thể phát hiện?
26. Vì sao `Files.probeContentType()` không được coi là phương pháp bảo mật duy nhất?
27. `Content-Disposition: attachment` khác `inline` ở ý nghĩa gì? Có làm thay đổi quyền ghi file không?
28. `filename*` khác `filename` theo RFC 6266 thế nào? Khi cả hai hợp lệ, nên ưu tiên cái nào?
29. Vì sao tự `split(";")` một header Content-Disposition có thể parse sai?
30. Nếu filename là `../../config.yml`, vì sao `root.resolve(filename)` nguy hiểm?
31. Chỉ giữ basename từ server đã chặn được Windows `CON`, Unicode bidi hay filename collision chưa?
32. Vì sao một tên `invoice.pdf.exe` không được quyết định extension từ suffix mà chưa kiểm content type?
33. Hai file `Report.pdf` và `report.pdf` có thể gây rủi ro gì trên case-insensitive filesystem?
34. Storage filename do ứng dụng sinh và display filename từ server khác nhau vì sao?
35. `Path.normalize().startsWith(root)` có chặn mọi symlink race trong directory writable bởi attacker không?
36. Vì sao private staging directory và `ATOMIC_MOVE` hữu ích khi download bị reset giữa chừng?
37. `ATOMIC_MOVE` có tự bảo đảm target không bị ghi đè trên mọi filesystem không?
38. Nếu staging và ready ở hai filesystems, có thể mặc định rename là atomic không?
39. Trong `RestClient.exchange(...)`, vì sao không nên trả response `InputStream` ra khỏi callback rồi mới đọc?
40. Tại sao WebClient `bodyToMono(byte[].class)` không phù hợp với file size chưa biết?
41. Với WebClient `bodyToFlux(DataBuffer.class)`, ai chịu trách nhiệm xử lý pooled buffers khi error/cancel?
42. Vì sao `DataBufferUtils.takeUntilByteCount` không thay thế yêu cầu báo lỗi khi byte cap bị vượt?
43. `DataBufferUtils.write(Path)` khác một số overload `write(OutputStream/Channel)` về buffer release theo contract như thế nào?
44. `Mono.usingWhen` dọn temp ở những terminal signals nào, và vì sao cần thêm janitor sau process crash?
45. `DataBufferLimitException` của codec có tự giới hạn file disk 10 MiB không?
46. Khi HTTP client đã nhận headers 200, làm thế nào bảo đảm response stream không treo mãi?
47. Có thể so raw Content-Length với decoded bytes sau gzip một cách vô điều kiện không?
48. Vì sao `206 Partial Content` không được coi là một full invoice download?
49. Nếu muốn resume download, `If-Range` và strong validator giúp ngăn vấn đề nào?
50. `ETag` có mặc định là SHA-256 hash của file không?
51. Một SHA-256 digest từ chính response của server không đáng tin có chứng minh nguồn gửi đúng không?
52. Vì sao PDF có chữ ký số vẫn cần parser/scan chính sách?
53. Một file đúng size nhưng HTTP 200 chứa HTML có thể bị phát hiện bằng những bước nào?
54. Khi file tải xong nhưng malware scanner unavailable, có nên chuyển trạng thái READY không?
55. Tại sao giới hạn mỗi file 10 MiB vẫn cần thêm per-instance disk quota và concurrency cap?
56. Download 200 files mỗi file 8 MiB có thể chiếm khoảng bao nhiêu MiB staging?
57. Nếu retry GET sau stream reset, nên bắt đầu với temp mới hay append vào temp cũ khi chưa có resume contract?
58. Khi serve file lại cho browser, vì sao Content-Type/Content-Length nên xuất phát từ file đã verify?
59. Vì sao nên dùng Spring `ContentDisposition.attachment().filename(...).build()` thay nối raw header string?
60. Có thể dùng `X-Content-Type-Options: nosniff` làm thay thế signature/format validation không?
61. Downloaded file ID có phải là bằng chứng authorization cho người dùng đang muốn tải về không?
62. Vì sao unit test `BoundedCopyTest` chưa chứng minh WebClient/Netty buffer release đúng?
63. Cần kiểm gì để khẳng định khi response vượt limit không có file READY?
64. Trong log/metrics nên tránh những trường nào để không lộ credentials, PII hoặc tăng cardinality?

## 27. Tài liệu tham khảo chính thức

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): representation metadata, Content-Type/Content-Length, status 200/206/304, ranges, HTTP method và validators.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache semantics và validation với ETag/conditional requests.
- [RFC 6266 — Content-Disposition in HTTP](https://www.rfc-editor.org/rfc/rfc6266): `attachment`/`inline`, `filename`/`filename*`, path traversal, unsafe extensions và cách nhận filename chỉ là advisory.
- [RFC 5987 — Character Set and Language Encoding for HTTP Header Field Parameters](https://www.rfc-editor.org/rfc/rfc5987): encoding của extended parameters được RFC 6266 tham chiếu.
- [RFC 8187 — Indicating Character Encoding and Language for HTTP Header Field Parameters](https://www.rfc-editor.org/rfc/rfc8187): cập nhật cơ chế extended parameter syntax/charset.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URL/URI path, query, percent-encoding và ký tự dành riêng.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): HTTP/1.1 message framing và chunked transfer coding.
- [JDK 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofInputStream`, `ofByteArray`, `ofFile`, streaming response và body lifecycle.
- [JDK 21 — HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): contract đọc hoặc đóng InputStream để giải phóng HTTP exchange.
- [JDK 21 — java.nio.file.Files](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): createTempFile, newOutputStream, move, file safety.
- [JDK 21 — StandardCopyOption](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/StandardCopyOption.html): `ATOMIC_MOVE` và semantics file move.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient.exchange` và response handling.
- [Spring Framework — RestClient.RequestHeadersSpec Javadoc](https://docs.spring.io/spring-framework/docs/6.2.7/javadoc-api/org/springframework/web/client/RestClient.RequestHeadersSpec.html): vòng đời response trong `exchange`.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): streaming response, status handling và `exchangeToMono`.
- [Spring Framework — WebClient.RequestHeadersSpec Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/reactive/function/client/WebClient.RequestHeadersSpec.html): `exchangeToMono` body release semantics.
- [Spring Framework — ContentDisposition Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ContentDisposition.html): parse/builder, filename/filename*.
- [Spring Framework — DataBufferUtils Javadoc](https://docs.spring.io/spring-framework/docs/6.1.11/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html): `write`, `release`, `takeUntilByteCount`, `join`.
- [Spring Framework — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html): pooled buffers, ownership, release và cancellation.
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): file type/extension/signature, filename, size limits, antivirus, storage permission; nguyên tắc tương tự áp dụng cho việc nhận file từ upstream.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): rủi ro đường dẫn không đáng tin và kỹ thuật phòng vệ.
- [OWASP — Server-Side Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): không follow arbitrary URL/redirect, outbound origin/egress policy.
- [Apache Tika — Project Overview](https://tika.apache.org/): thư viện xác định file type/metadata và parse nhiều định dạng; cần dùng với sandbox/limits phù hợp.

**Kết luận:** Khi HTTP client tải file, **ba dữ liệu do server công bố không phải nguồn sự thật duy nhất**: `Content-Length` chỉ giúp từ chối sớm nhưng không thay **đếm byte thực**, `Content-Type` chỉ là khai báo phải đối chiếu với **signature/format validation**, còn `Content-Disposition.filename` là **gợi ý hiển thị** chứ không phải một đường dẫn được quyền ghi. Một pipeline tin cậy phải giới hạn cả encoded/decoded bytes và tổng tài nguyên, đóng stream/giải phóng DataBuffer đúng lifecycle, lưu vào **private staging**, kiểm format/scan rồi **publish nguyên tử bằng storage ID do ứng dụng sinh**. Khi lỗi, timeout, cancellation hoặc body thiếu byte, không được để file dở xuất hiện như một kết quả thành công.
