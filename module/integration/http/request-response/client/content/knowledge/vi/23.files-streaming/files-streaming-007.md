# Đối chiếu checksum để kiểm tra dữ liệu tải về

Tải một file thành công qua HTTP không có nghĩa dữ liệu nhận được chắc chắn đúng. Kết nối có thể bị ngắt giữa chừng, proxy hoặc cache có thể trả nhầm nội dung, quá trình resume có thể ghép sai các byte, hoặc file bị thay đổi sau khi tải. Để phát hiện những sai lệch đó, client cần **tính checksum/digest trên chính dữ liệu nhận được** rồi đối chiếu với một giá trị kỳ vọng đáng tin cậy.

Kiểm tra checksum không chỉ là gọi SHA-256 trên một mảng byte. Với file lớn, phải xử lý theo luồng để không đưa toàn bộ file vào heap; chỉ công bố file sau khi đã xác minh; hiểu digest áp dụng cho byte nào; và phân biệt **integrity** (dữ liệu không bị thay đổi ngoài ý muốn) với **authenticity** (giá trị kỳ vọng đến từ nguồn đáng tin).

Bài thuộc chương **File và streaming** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Nội dung hướng dẫn kiểm tra dữ liệu tải về qua JDK HttpClient và Spring WebClient, dùng SHA-256, HTTP digest fields, file tạm, tải tiếp tục, giới hạn kích thước, xử lý lỗi và kiểm thử.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích checksum, hash digest và mục tiêu kiểm tra integrity.
2. Chọn SHA-256 hoặc SHA-512 thay vì các thuật toán hash đã lỗi thời cho mục đích bảo mật.
3. Tính digest theo luồng với bộ nhớ hữu hạn khi tải file lớn.
4. Đối chiếu digest với manifest hoặc HTTP digest field đúng phạm vi.
5. Phân biệt Content-Digest, Repr-Digest, ETag, Content-Length và Content-Range.
6. Xử lý content encoding, partial response và resume mà không ghép nhầm byte.
7. Chỉ publish file sau khi checksum khớp và dữ liệu đã được ghi hoàn chỉnh.
8. Kết hợp checksum với TLS, chữ ký số, quyền truy cập và giới hạn kích thước.
9. Thiết kế kiểm thử cho mismatch, truncation, corruption, cancellation và tải lại.

## 2. Checksum, hash và integrity

**Checksum** là giá trị được tính từ nội dung dữ liệu để hỗ trợ phát hiện thay đổi. Trong ứng dụng, checksum thường là kết quả của một hàm băm như SHA-256:

\[
digest = SHA256(fileBytes)
\]

Nếu chỉ một bit thay đổi, digest đầu ra có xác suất rất cao khác hoàn toàn. Với SHA-256, đầu ra có độ dài 256 bit (32 byte), thường biểu diễn bằng 64 ký tự hexadecimal hoặc 44 ký tự Base64 có padding.

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Checksum** | Giá trị đối chiếu để phát hiện lỗi dữ liệu | SHA-256 của file tải về |
| **Cryptographic hash** | Hàm một chiều tạo digest có tính chống va chạm theo mức bảo mật của thuật toán | SHA-256, SHA-512 |
| **Integrity** | Dữ liệu nhận được đúng với dữ liệu được tham chiếu | File sau tải có digest giống manifest |
| **Authenticity** | Xác định nguồn dữ liệu hoặc manifest là đáng tin | Manifest được ký số bởi nhà phát hành |
| **Digital signature** | Xác minh tính toàn vẹn và nguồn ký dựa trên khóa công khai | Chữ ký Ed25519/RSA của manifest |

**Hash không mã hóa dữ liệu.** Không thể dùng SHA-256 để khôi phục nội dung gốc; cũng không nên dùng hash thay cho encryption, HMAC hay chữ ký số.

### Checksum phát hiện được gì?

- File bị truncate do mạng ngắt giữa chừng.
- Một phần dữ liệu bị thay đổi trong lưu trữ hoặc truyền tải.
- Client ghép sai các chunk khi resume.
- File tải về không khớp artifact được công bố trong manifest.
- Cache/proxy trả một representation khác với artifact mong đợi.

### Checksum không tự chứng minh điều gì?

- File đến từ đúng nhà phát hành.
- Nội dung không độc hại.
- File đúng phiên bản nghiệp vụ nếu manifest cũng bị thay thế.
- Nội dung đã được server lưu bền vững.
- Một request có side effect chưa được server xử lý.

Nếu kẻ tấn công thay cả file và checksum trên cùng một kênh không đáng tin, phép so sánh vẫn có thể thành công. **Giá trị kỳ vọng phải được xác thực** qua TLS đúng hostname, manifest ký số, HMAC hoặc kênh tin cậy khác.

## 3. Chọn thuật toán digest

Với checksum của file tải về, nên chọn thuật toán hash mật mã hiện đại:

| Thuật toán | Độ dài digest | Khuyến nghị |
| --- | ---: | --- |
| **SHA-256** | 256 bit | Lựa chọn mặc định tốt cho hầu hết artifact và file download |
| **SHA-512** | 512 bit | Phù hợp khi hệ thống chuẩn hóa SHA-512 hoặc cần digest dài hơn |
| SHA-384 | 384 bit | Có thể dùng cho manifest/application contract nếu các bên hỗ trợ |
| SHA-1 | 160 bit | Không dùng cho yêu cầu chống giả mạo mới |
| MD5 | 128 bit | Không dùng cho integrity bảo mật |

MD5 hoặc CRC32 đôi khi vẫn xuất hiện trong hệ thống legacy để phát hiện lỗi ngẫu nhiên, nhưng không phù hợp để chống hành vi cố ý tạo nội dung có cùng digest. Khi thiết kế API mới, ưu tiên SHA-256 hoặc thuật toán được tổ chức phê duyệt.

Đối với HTTP digest fields theo RFC 9530, client còn phải kiểm tra thuật toán có được đăng ký và hỗ trợ trong hợp đồng hay không. SHA-256 và SHA-512 là các lựa chọn Active ban đầu; MD5 và SHA-1 ở trạng thái Deprecated. Không tự gửi một token thuật toán tùy ý chỉ vì JVM có MessageDigest tương ứng.

### Độ dài và cách biểu diễn

| Cách biểu diễn | SHA-256 | Ví dụ hình thức |
| --- | ---: | --- |
| Byte array | 32 byte | Giá trị nhị phân |
| Hexadecimal | 64 ký tự | a1b2... |
| Base64 | 44 ký tự thường có dấu = cuối | obI...= |
| HTTP Structured Field byte sequence | Base64 nằm giữa dấu hai chấm | sha-256=:obI...=: |

Không so sánh digest Base64 với chuỗi hex hoặc bỏ dấu padding một cách tùy tiện. Chuẩn hóa theo đúng encoding mà hợp đồng quy định.

## 4. Nguồn nào cung cấp digest kỳ vọng?

Client cần biết **expected digest** trước khi chấp nhận file. Một số nguồn phổ biến:

1. **Manifest phát hành đã ký:** artifact và SHA-256 được nhà phát hành ký bằng khóa tin cậy.
2. **Metadata API đã xác thực:** service trả digest trong response header hoặc metadata, qua HTTPS và hostname verification đúng.
3. **Cơ sở dữ liệu nội bộ đáng tin:** checksum được lưu cùng version artifact trong hệ thống kiểm soát.
4. **Kênh phân phối độc lập:** checksum được công bố qua kênh được xác thực khác với kênh tải file.

Không lấy checksum từ một response tùy ý rồi xem nó là bằng chứng chống giả mạo nếu cùng response đó có thể bị thay thế. TLS bảo vệ nội dung trên kết nối tới đúng endpoint; chữ ký số giúp kiểm tra manifest ngay cả khi artifact được phân phối qua CDN hoặc mirror.

### Manifest ví dụ

~~~json
{
  "artifact": "client-sdk-4.2.1.zip",
  "version": "4.2.1",
  "size": 18342011,
  "digest": {
    "algorithm": "sha-256",
    "encoding": "hex",
    "value": "9f86d081884c7d659a2feaa0c55ad015..."
  }
}
~~~

Đây là schema minh họa; giá trị digest rút gọn ở ví dụ không phải digest hoàn chỉnh để dùng tải thật. Manifest thực cần chứa đủ 64 ký tự hex cho SHA-256, kích thước chính xác và chữ ký/xác thực phù hợp.

### Kiểm tra version và kích thước cùng checksum

Checksum chỉ xác nhận nội dung khớp với expected digest. Nếu artifact đúng checksum nhưng sai version hoặc sai tên, client vẫn có thể tải nhầm gói hợp lệ. Hãy đối chiếu đồng thời:

- Artifact identifier và version.
- Expected size nếu có.
- Digest algorithm và digest value.
- Nguồn phát hành/manifest signature.
- Platform/architecture nếu artifact phụ thuộc môi trường.

## 5. HTTP digest fields: Content-Digest và Repr-Digest

RFC 9530 định nghĩa các field HTTP digest hiện đại:

- **Content-Digest:** digest của message content trong HTTP message.
- **Repr-Digest:** digest của representation data được chọn.

Hai field này dùng cú pháp **HTTP Structured Fields**. Ví dụ SHA-256 có dạng:

~~~http
HTTP/1.1 200 OK
Content-Type: application/zip
Content-Digest: sha-256=:47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU=:
~~~

Giá trị Base64 ở đây là ví dụ digest của nội dung rỗng, chỉ để minh họa cú pháp. Trong response thật, digest phải được tính từ đúng byte scope của message.

RFC 9530 thay thế RFC 3230 và obsoletes các field cũ Digest và Want-Digest. Với API mới, ưu tiên Content-Digest, Repr-Digest, Want-Content-Digest và Want-Repr-Digest theo hợp đồng thay vì tự đặt ngữ nghĩa cho field Digest cũ.

### Vì sao có hai field?

Hai field này không thể thay thế tùy ý cho nhau:

| Field | Phạm vi |
| --- | --- |
| **Content-Digest** | Byte của message content trong response hiện tại, sau khi HTTP transfer framing đã được xử lý |
| **Repr-Digest** | Toàn bộ selected representation data của resource, kể cả khi response chỉ mang một phần representation |

Với GET 200 trả đầy đủ representation và không có biến đổi theo method/range, hai digest thường có cùng đầu vào. Với GET 206, Content-Digest được tính trên phần byte trong response 206, còn Repr-Digest được tính trên toàn bộ selected representation. Với HEAD, message content rỗng nên Content-Digest là digest của chuỗi rỗng, trong khi Repr-Digest vẫn có thể mô tả representation của resource.

Content-Encoding cũng ảnh hưởng dữ liệu representation. Nếu server trả gzip hoặc Brotli, byte body có thể là byte đã mã hóa. Một HTTP client tự giải nén trước khi đưa body cho ứng dụng sẽ cung cấp byte khác với byte message content được dùng để tính Content-Digest. Vì vậy phải biết transport có auto-decompress hay không và chọn đúng digest scope; không giả định mọi digest đều được tính trên byte sau giải nén.

Không hash HTTP/1.1 chunk framing hoặc HTTP/2 frame headers như thể đó là nội dung file. HTTP client đã xử lý framing ở tầng transport. Cần hiểu content coding và hành vi tự giải nén của client để byte được hash đúng với phạm vi field.

### Structured Field không phải chuỗi tùy ý

Giá trị như:

~~~http
Content-Digest: sha-256=:BASE64_DIGEST:
~~~

là dictionary theo Structured Fields, trong đó digest dùng byte sequence được bao bởi dấu hai chấm. Có thể có nhiều thuật toán hoặc nhiều thành phần; không nên dùng split dấu phẩy đơn giản để parse header. Dùng parser tương thích Structured Fields theo RFC 9651 và kiểm tra algorithm mà ứng dụng cho phép.

### Digest có thể nằm trong trailer

Một số server gửi digest trong **trailer** sau khi body đã truyền xong. Client chỉ có thể xác minh khi đã đọc hết body và lấy được trailer. Hỗ trợ truy cập trailers khác nhau giữa JDK, Apache, OkHttp và Reactor Netty; phải kiểm tra API của transport/version cụ thể. Nếu client không thể đọc trailer, dùng manifest hoặc digest header có sẵn trước body theo hợp đồng.

**Không xác minh trước khi stream hoàn tất** nếu digest nằm ở trailer.

## 6. Content-Digest không phải ETag

Các HTTP metadata thường bị nhầm:

| Header | Mục đích | Có phải checksum mật mã của file? |
| --- | --- | --- |
| **Content-Digest** | Digest của message content | Có, theo thuật toán được khai báo |
| **Repr-Digest** | Digest của representation data | Có, theo thuật toán được khai báo |
| **ETag** | Validator nhận diện một phiên bản representation | Không nhất thiết |
| **Last-Modified** | Thời điểm resource được sửa gần nhất | Không |
| **Content-Length** | Số byte của message content | Không |
| **Content-Range** | Mô tả byte range trong response 206 | Không |
| **Accept-Ranges** | Tín hiệu server hỗ trợ range request | Không |

ETag có thể là hash trong một số implementation, nhưng HTTP không yêu cầu nó phải là checksum mật mã. Multipart upload, compression, object storage hoặc cách tính ETag riêng có thể khiến ETag không bằng SHA-256 của file.

### Strong và weak ETag

~~~http
ETag: "artifact-v17"
~~~

là strong validator theo cú pháp ETag nếu không có tiền tố weak. Ví dụ:

~~~http
ETag: W/"artifact-v17"
~~~

là weak validator. Weak ETag biểu thị tương đương về mặt ngữ nghĩa representation, không đảm bảo byte-for-byte identity. Khi resume bằng If-Range, cần **strong validator** nếu dùng ETag để bảo vệ việc ghép byte.

**Không dùng ETag làm expected SHA-256** trừ khi API contract nói rõ ETag được tính theo thuật toán, encoding và phạm vi byte nào.

## 7. Tính digest theo luồng, không tải toàn bộ file vào RAM

Đối với file lớn, không dùng cách:

~~~java
byte[] all = response.body();
byte[] digest = MessageDigest.getInstance("SHA-256").digest(all);
~~~

Nếu file 2 GB, cách này cần một vùng nhớ lớn và có thể gây OutOfMemoryError. Thay vào đó:

1. Đọc từng chunk nhỏ từ response stream.
2. Ghi chunk vào file tạm.
3. Cập nhật MessageDigest với đúng các byte vừa đọc.
4. Khi EOF, hoàn tất digest.
5. So sánh với expected digest.
6. Chỉ sau khi khớp mới publish file.

~~~text
HTTP response stream
        |
        v
  Read 64 KiB chunk
        |
        +------------------+
        |                  |
        v                  v
  MessageDigest.update   Write temp file
        |                  |
        +--------+---------+
                 |
          Read next chunk
                 |
          End of stream?
                 |
                 v
         digest() / compare
                 |
           +-----+-----+
           |           |
         Match       Mismatch
           |           |
           v           v
       Atomic move   Delete temp
           |
           v
      Publish file
~~~

Với buffer 64 KiB, bộ nhớ dùng cho việc copy gần như không tăng theo kích thước file. Ngoài ra, cần giới hạn tổng byte để tránh server gửi nội dung vô hạn hoặc quá lớn.

## 8. Ví dụ JDK HttpClient: tải và xác minh SHA-256 trước khi publish

Ví dụ sau dùng Java 11+ và stream response vào file tạm cùng thư mục với file đích. Expected checksum được truyền từ manifest/kênh tin cậy.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;

public final class VerifiedDownload {
    private VerifiedDownload() {}

    public static Path download(
            HttpClient client,
            URI uri,
            Path destination,
            String expectedSha256Hex,
            long maxBytes)
            throws IOException, InterruptedException {

        if (maxBytes <= 0) {
            throw new IllegalArgumentException("maxBytes phải dương");
        }

        byte[] expected = parseSha256Hex(expectedSha256Hex);
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofMinutes(5))
                .header("Accept-Encoding", "identity")
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException(
                        "Download thất bại, HTTP " + response.statusCode());
            }

            String contentEncoding = response.headers()
                    .firstValue("Content-Encoding")
                    .orElse("identity");
            if (!"identity".equalsIgnoreCase(contentEncoding)) {
                throw new IOException(
                        "Response có Content-Encoding ngoài identity");
            }

            long declaredLength = response.headers()
                    .firstValueAsLong("Content-Length")
                    .orElse(-1L);
            if (declaredLength > maxBytes) {
                throw new IOException("Content-Length vượt giới hạn");
            }

            Path target = destination.toAbsolutePath();
            Path parent = target.getParent();
            if (parent == null) {
                throw new IOException("Destination không có parent directory");
            }
            Files.createDirectories(parent);

            if (Files.exists(target)) {
                throw new IOException(
                        "Destination đã tồn tại; dùng versioned path hoặc publish có khóa");
            }

            Path temp = Files.createTempFile(parent, ".download-", ".part");
            boolean published = false;
            try {
                MessageDigest digest = sha256();
                long total = 0L;
                byte[] buffer = new byte[64 * 1024];

                try (OutputStream output = Files.newOutputStream(
                        temp,
                        StandardOpenOption.WRITE,
                        StandardOpenOption.TRUNCATE_EXISTING)) {
                    int count;
                    while ((count = body.read(buffer)) != -1) {
                        if (count > maxBytes - total) {
                            throw new IOException("Download vượt maxBytes");
                        }
                        total += count;
                        digest.update(buffer, 0, count);
                        output.write(buffer, 0, count);
                    }
                }

                if (declaredLength >= 0 && total != declaredLength) {
                    throw new IOException("Số byte thực tế không khớp Content-Length");
                }

                byte[] actual = digest.digest();
                if (!MessageDigest.isEqual(expected, actual)) {
                    throw new IOException("SHA-256 không khớp expected digest");
                }

                // Temp và target cùng thư mục để có cơ hội atomic rename.
                try {
                    Files.move(temp, target,
                            StandardCopyOption.ATOMIC_MOVE);
                } catch (AtomicMoveNotSupportedException unsupported) {
                    throw new IOException(
                            "Filesystem không hỗ trợ atomic move", unsupported);
                }

                published = true;
                return target;
            } finally {
                if (!published) {
                    Files.deleteIfExists(temp);
                }
            }
        }
    }

    private static MessageDigest sha256() {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("JVM không hỗ trợ SHA-256", impossible);
        }
    }

    private static byte[] parseSha256Hex(String hex) {
        if (hex == null || hex.length() != 64) {
            throw new IllegalArgumentException("SHA-256 hex phải có 64 ký tự");
        }
        byte[] result = new byte[32];
        for (int i = 0; i < result.length; i++) {
            int high = hexValue(hex.charAt(i * 2));
            int low = hexValue(hex.charAt(i * 2 + 1));
            if (high < 0 || low < 0) {
                throw new IllegalArgumentException("SHA-256 hex không hợp lệ");
            }
            result[i] = (byte) ((high << 4) | low);
        }
        return result;
    }

    private static int hexValue(char value) {
        if (value >= '0' && value <= '9') return value - '0';
        if (value >= 'a' && value <= 'f') return value - 'a' + 10;
        if (value >= 'A' && value <= 'F') return value - 'A' + 10;
        return -1;
    }
}
~~~

### Các điểm cần hiểu trong ví dụ

- **HTTP status:** ví dụ chỉ chấp nhận 200. Nếu dùng 206 Partial Content, phải xác minh Content-Range và logic ghép file riêng.
- **Content-Length:** chỉ là kiểm tra bổ sung. Client vẫn đếm byte thật vì header có thể thiếu, sai hoặc không áp dụng như dự kiến.
- **Accept-Encoding: identity:** yêu cầu representation không nén; ví dụ còn từ chối response có Content-Encoding khác identity để bảo đảm byte được hash là byte ghi ra file.
- **MessageDigest.update:** cập nhật digest theo từng chunk; không giữ toàn bộ file trong bộ nhớ.
- **MessageDigest.isEqual:** so sánh hai byte array của digest; expected phải đến từ nguồn tin cậy.
- **Temporary file:** file chưa xác minh không xuất hiện dưới tên đích cuối cùng.
- **Atomic move:** nếu filesystem không hỗ trợ atomic move, ví dụ fail closed và xóa file tạm. Ví dụ yêu cầu destination chưa tồn tại; nếu cần thay thế artifact hiện có, dùng versioned path hoặc khóa publish và kiểm thử hành vi filesystem cụ thể.
- **Response InputStream:** phải đóng stream ngay cả khi status sai, checksum mismatch hoặc đọc lỗi.

**Lưu ý timeout:** JDK HttpClient với BodyHandlers.ofInputStream() có thể trả HttpResponse sau khi nhận headers, trong khi caller vẫn đang đọc body. HttpRequest.timeout không nên được xem là bảo đảm duy nhất cho toàn bộ thời gian đọc InputStream. Cần giới hạn body read/deadline và cơ chế cancellation phù hợp với ứng dụng.

## 9. Content-Length và giới hạn kích thước

Content-Length là số byte của message content khi field có mặt và áp dụng cho response đó. Nó không chứng minh nội dung đúng; nó chỉ giúp phát hiện một số trường hợp thiếu/thừa byte.

Một client an toàn cần:

1. Kiểm tra Content-Length trước khi tải nếu có.
2. Giới hạn số byte thực tế đọc được.
3. Dừng khi vượt maxBytes ngay cả khi server khai báo Content-Length nhỏ hoặc không khai báo.
4. Kiểm tra số byte thực tế sau EOF nếu Content-Length có mặt và byte scope tương ứng.
5. Chỉ xác minh checksum sau khi stream hoàn tất.

Không dựa duy nhất vào Content-Length để cấp dung lượng đĩa. Server có thể không gửi header, gửi response streaming, hoặc nội dung được giải nén lớn hơn nhiều so với kích thước truyền tải.

### Giới hạn cả file và thời gian

Checksum không ngăn server gửi file cực lớn. Nên kết hợp:

- maxBytes theo loại artifact.
- Read/idle timeout.
- Overall download deadline.
- Giới hạn số download đồng thời.
- Disk quota và dung lượng còn trống.
- Hủy stream khi caller cancel hoặc deadline hết.
- Chính sách retry có thể tiếp tục từ byte đã xác minh nếu server hỗ trợ.

## 10. Content-Encoding và byte nào cần được hash?

HTTP response có thể dùng content coding:

~~~http
HTTP/1.1 200 OK
Content-Type: application/zip
Content-Encoding: gzip
Content-Length: 1048576
~~~

Client library có thể tự giải nén gzip trước khi đưa body cho ứng dụng. Khi đó:

- Byte nhận từ API stream có thể là **decoded representation**.
- Content-Length có thể mô tả byte đã mã hóa trong message content, không bằng số byte ứng dụng ghi ra sau giải nén.
- Digest của message content và digest của representation data có thể khác nhau theo phạm vi HTTP.

**Đừng so sánh digest của byte đã giải nén với digest được tính trên byte gzip**, hoặc ngược lại. Hãy xác định hợp đồng digest đang dùng, content coding được phép, và client transport có auto-decompress hay không.

Với artifact cần lưu đúng nguyên byte do nhà phát hành phát hành, cách đơn giản thường là yêu cầu Accept-Encoding: identity, kiểm tra response không có content coding ngoài hợp đồng, rồi hash byte body ghi ra file. Nếu cần nén, hãy dùng đúng digest field/manifest scope đã thống nhất.

## 11. Content-Digest và Repr-Digest trong client

Nếu server hỗ trợ RFC 9530, client có thể nhận:

~~~http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Repr-Digest: sha-256=:BASE64_REPRESENTATION_DIGEST:
Content-Digest: sha-256=:BASE64_MESSAGE_CONTENT_DIGEST:
~~~

Client cần:

1. Parse Structured Field đúng chuẩn.
2. Xác định algorithm được hỗ trợ và được policy cho phép.
3. Xác định byte scope theo field.
4. Đọc hết response body và cập nhật digest đúng byte scope.
5. Nếu digest nằm trong trailer, lấy trailer sau khi body hoàn tất.
6. So sánh digest với giá trị nhận được.
7. Vẫn dùng TLS/manifest signature nếu cần xác thực nguồn của digest.

### Không dùng parser tự viết bằng split

Một header có thể chứa nhiều dictionary members và byte sequence. Structured Fields có quy tắc quoting, escaping và parsing riêng. Không nên tách header bằng dấu phẩy rồi giả định phần tử thứ nhất là SHA-256. Dùng parser Structured Fields được kiểm thử theo RFC 9651 hoặc một thư viện tương thích, sau đó chỉ chấp nhận các thuật toán được ứng dụng hỗ trợ.

### Digest header sai hoặc không có

| Trường hợp | Hành vi |
| --- | --- |
| Header hợp lệ, algorithm được chấp nhận | Tính và đối chiếu |
| Header không có thuật toán client hỗ trợ | Báo không thể xác minh theo contract hoặc dùng manifest đã xác thực |
| Header có cú pháp sai | Không bỏ qua rồi coi file đã verified |
| Header thiếu trong khi contract bắt buộc | Từ chối publish |
| Digest mismatch | Xóa file tạm, ghi metric/log và báo integrity failure |
| Digest ở trailer nhưng client không truy cập được trailer | Không tuyên bố verified; dùng cơ chế khác hoặc fail |

Nếu checksum chỉ là tùy chọn, ứng dụng có thể tải file nhưng phải biểu diễn trạng thái **UNVERIFIED** và không dùng cho tác vụ yêu cầu integrity bắt buộc.

## 12. Tải tiếp tục (resume) và checksum toàn file

Với file lớn, tải lại từ đầu sau một lần mất kết nối rất tốn thời gian. HTTP Range cho phép yêu cầu một phần representation:

~~~http
GET /artifacts/big-file.tar HTTP/1.1
Range: bytes=1048576-
If-Range: "release-42"
~~~

Server có thể trả:

~~~http
HTTP/1.1 206 Partial Content
Content-Range: bytes 1048576-2097151/8388608
Content-Length: 1048576
ETag: "release-42"
~~~

Client phải kiểm tra:

- Status là **206 Partial Content** cho range response.
- Content-Range bắt đầu đúng offset đang cần nối.
- Tổng kích thước representation không đổi so với metadata đã xác nhận.
- Strong ETag/If-Range hoặc validator thích hợp bảo đảm các đoạn thuộc cùng representation.
- Byte range nhận được có độ dài phù hợp Content-Range/Content-Length khi áp dụng.
- Không append response 200 vào file partial như thể đó là phần tiếp theo.

### Khi server trả 200 thay vì 206

Nếu Range không được hỗ trợ hoặc validator không còn khớp, server có thể trả toàn bộ representation với 200. Client cần xử lý như một lần tải mới, truncate file partial hoặc tạo file tạm mới; không append toàn bộ response vào phần đã có.

### Kiểm tra checksum sau khi resume

Cách an toàn và dễ hiểu:

1. Resume các chunk vào file tạm theo đúng offset.
2. Kiểm tra từng response range và validator.
3. Khi đã đủ toàn bộ file, đọc tuần tự file tạm để tính SHA-256 toàn file, hoặc duy trì trạng thái digest có thể khôi phục an toàn.
4. So sánh với expected digest của **toàn artifact**.
5. Chỉ publish sau khi digest toàn file khớp.

Không nối các digest SHA-256 của từng chunk rồi coi kết quả là SHA-256 toàn file:

\[
SHA256(chunk_1 \parallel chunk_2)
\neq
SHA256(SHA256(chunk_1) \parallel SHA256(chunk_2))
\]

Đó là hai phép tính khác nhau. Nếu cần xác minh từng chunk độc lập, dùng manifest có chunk hashes/Merkle tree theo giao thức được định nghĩa rõ.

## 13. Merkle tree và kiểm tra từng chunk

Với artifact rất lớn hoặc tải song song, có thể dùng manifest chứa hash từng chunk. Một thiết kế kiểu Merkle tree tính leaf hash và kết hợp thành root hash:

~~~text
              Root hash
              /       \
          Hash AB     Hash CD
          /   \       /   \
       Hash A Hash B Hash C Hash D
         |      |      |      |
       Chunk A Chunk B Chunk C Chunk D
~~~

Client có thể kiểm tra từng chunk với hash đã xác thực hoặc xác minh inclusion proof theo root hash tin cậy. Lợi ích:

- Phát hiện chunk lỗi ngay khi tải.
- Tải song song và retry riêng từng chunk.
- Không cần đọc lại toàn bộ file để phát hiện chunk sai nếu manifest/proof đã xác thực.
- Hỗ trợ cache chunk và tải phân tán.

Nhưng Merkle tree cần **định nghĩa chính xác** kích thước chunk, thứ tự, cách encode length, domain separation và thuật toán hash. Không tự ghép các digest theo cách tùy ý. Root hash cần đến từ manifest/kênh tin cậy.

## 14. Spring WebClient: stream DataBuffer và cập nhật digest

Với file lớn, tránh dùng bodyToMono(byte[].class) vì nó có thể giữ toàn bộ body trong memory. WebClient cho phép nhận từng DataBuffer và xử lý theo luồng.

Ví dụ sau minh họa phần cốt lõi của pipeline: cập nhật digest trên một ByteBuffer duplicate trước khi buffer được ghi, ghi các buffer ra file tạm, giải phóng buffer sau khi ghi, rồi xác minh digest. API DataBufferUtils và hành vi resource cần được đối chiếu theo Spring Framework version của dự án.

~~~java
import java.nio.ByteBuffer;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Mono<Path> downloadVerified(
        WebClient client,
        String uri,
        Path tempFile,
        byte[] expectedDigest) {

    return client.get()
            .uri(uri)
            .exchangeToMono(response -> {
                if (!response.statusCode().is2xxSuccessful()) {
                    return response.releaseBody()
                            .then(Mono.error(new IllegalStateException(
                                    "HTTP " + response.statusCode().value())));
                }

                return Mono.fromCallable(
                                () -> MessageDigest.getInstance("SHA-256"))
                        .flatMap(digest -> {
                            Flux<DataBuffer> hashed =
                                    response.bodyToFlux(DataBuffer.class)
                                            .doOnNext(buffer -> {
                                                ByteBuffer view = buffer
                                                        .asByteBuffer()
                                                        .duplicate();
                                                digest.update(view);
                                            });

                            return DataBufferUtils.write(
                                            hashed,
                                            tempFile,
                                            StandardOpenOption.WRITE,
                                            StandardOpenOption.TRUNCATE_EXISTING)
                                    .then(Mono.fromCallable(() -> {
                                        byte[] actual = digest.digest();
                                        if (!MessageDigest.isEqual(
                                                expectedDigest, actual)) {
                                            throw new IllegalStateException(
                                                    "SHA-256 mismatch");
                                        }
                                        return tempFile;
                                    }));
                        });
            });
}
~~~

Đây là **pipeline minh họa phần streaming/digest**, chưa phải downloader production hoàn chỉnh. Overload Path của DataBufferUtils.write trả về Mono<Void>, tự quản lý AsynchronousFileChannel và release các DataBuffer đã ghi; không thêm một lần release thứ hai. Với overload nhận channel hoặc OutputStream trực tiếp, ứng dụng phải tự quản lý vòng đời channel/stream và release buffers. Khi tích hợp:

- Tạo file tạm trước subscription, cùng filesystem với đích.
- Xử lý cleanup file tạm khi error, timeout hoặc cancellation.
- Kiểm tra maxBytes trong luồng trước khi ghi vượt giới hạn.
- Đảm bảo API write đã hoàn tất và file được đóng trước khi tính/đối chiếu digest.
- Giải phóng mọi DataBuffer đúng một lần; xử lý cả buffer bị discard khi cancellation/error theo contract của phiên bản Spring.
- Chạy thao tác filesystem blocking trên scheduler phù hợp, không block event loop.
- Đưa thao tác atomic move vào bước cuối sau digest match.
- Đối chiếu status 206/Content-Range riêng nếu tải range.

Trong một ứng dụng thực, nên đóng gói các bước trên thành component có lifecycle được kiểm thử, thay vì chép đoạn code ngắn vào từng controller.

## 15. Tại sao phải ghi vào file tạm?

Nếu ghi trực tiếp vào file đích và checksum cuối cùng mismatch, consumer khác có thể đã nhìn thấy file hỏng. Cách an toàn:

1. Ghi vào file tạm cùng thư mục hoặc cùng filesystem.
2. Flush/close output và hoàn tất digest.
3. Kiểm tra expected digest, expected size và metadata.
4. Atomic move sang tên file cuối cùng.
5. Nếu bất kỳ bước nào thất bại, xóa file tạm.

~~~text
destination.bin (phiên bản đang dùng)

Download mới
     |
     v
.download-123.part
     |
     v
SHA-256 match?
   /       \
 No         Yes
 |           |
 v           v
Delete     Atomic move
temp       to destination.bin
              |
              v
         New file visible
~~~

### Atomic move và filesystem

Atomic move thường chỉ được bảo đảm khi source và destination nằm trên filesystem hỗ trợ thao tác đó, thường cùng filesystem. Tạo file tạm trong thư mục đích giúp tăng khả năng atomic rename. Khi destination đã tồn tại, hành vi thay thế với ATOMIC_MOVE phụ thuộc filesystem/provider; không dựa vào REPLACE_EXISTING để suy ra mọi nền tảng sẽ thay thế nguyên tử giống nhau.

Nếu filesystem không hỗ trợ atomic move, quyết định theo yêu cầu sản phẩm:

- **Yêu cầu atomic publish:** fail và giữ nguyên file đích hiện tại.
- **Chấp nhận non-atomic publish:** dùng move thường, nhưng cần bảo vệ consumer khỏi đọc file đang thay thế.

Không âm thầm chuyển sang ghi trực tiếp vào file đích khi atomic move thất bại.

### Durability khác integrity

Checksum khớp không nhất thiết có nghĩa dữ liệu đã bền vững trước mất điện. Nếu cần durability cao, phải xem xét flush/sync file và thư mục theo hệ điều hành/filesystem, sau đó mới publish. Đây là yêu cầu riêng với integrity; không phải mọi ứng dụng download đều cần fsync.

## 16. Hủy tải, retry và tài nguyên

Khi caller cancel hoặc deadline hết:

- Ngừng đọc response stream.
- Hủy HTTP exchange theo khả năng của client.
- Đóng body stream hoặc giải phóng DataBuffer.
- Đóng file channel/output.
- Xóa file tạm chưa xác minh.
- Không publish file.
- Không để background retry tiếp tục khi workflow đã bị hủy.

Khi retry:

- GET tải file thường có thể phát lại, nhưng phải dùng validator/range đúng.
- Nếu tải lại từ đầu, tạo file tạm mới hoặc truncate có kiểm soát.
- Nếu resume, xác minh ETag/If-Range và Content-Range trước khi append.
- Không retry checksum mismatch một cách vô hạn; mismatch có thể là lỗi nguồn, cache hoặc manifest.
- Giới hạn attempts, backoff và tổng deadline.

**Không retry POST upload chỉ vì response checksum mismatch** nếu server có thể đã lưu object. Upload retry cần idempotency key, upload session ID hoặc cơ chế đối soát.

## 17. Kiểm tra checksum từ file đã tải

Nếu file đã tồn tại trên disk, có thể tính digest bằng streaming:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class FileChecksum {
    private FileChecksum() {}

    public static String sha256(Path file) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (InputStream input = Files.newInputStream(file)) {
                byte[] buffer = new byte[64 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) {
                    digest.update(buffer, 0, count);
                }
            }
            return HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("SHA-256 không khả dụng", impossible);
        }
    }
}
~~~

Ví dụ dùng HexFormat yêu cầu **Java 17+**. Nếu module chạy Java 11, dùng helper chuyển byte array sang hex như ví dụ parse digest ở phần 8, hoặc nâng runtime theo chính sách dự án.

Lệnh kiểm tra độc lập:

~~~bash
sha256sum downloaded-artifact.zip
~~~

Trên Windows PowerShell:

~~~powershell
Get-FileHash -LiteralPath .\downloaded-artifact.zip -Algorithm SHA256
~~~

So sánh output với digest từ manifest đáng tin cậy. Lệnh hash trên máy local chỉ tính giá trị; nó không xác thực manifest hoặc nguồn phát hành.

## 18. Kiểm thử integrity

Nên kiểm thử cả nội dung, transport, file lifecycle và nguồn expected digest:

| Kịch bản | Mô phỏng | Kỳ vọng |
| --- | --- | --- |
| File hợp lệ | Server trả byte đúng và manifest SHA-256 đúng | File được publish |
| Một byte bị đổi | Server trả body khác manifest | Mismatch, xóa temp |
| Body bị truncate | Server đóng socket sớm | Không publish; đọc lỗi hoặc length mismatch |
| Content-Length sai | Header nhỏ/lớn hơn byte thực tế | Dừng hoặc báo mismatch |
| Không có Content-Length | Stream chunked/HTTP2 | Đếm byte thực tế và áp maxBytes |
| File vượt maxBytes | Server stream quá giới hạn | Cancel/dừng, xóa temp |
| Digest header malformed | Content-Digest sai Structured Field | Không tuyên bố verified |
| Thuật toán không hỗ trợ | Server chỉ gửi digest ngoài allowlist | Fail theo policy |
| Content-Encoding gzip | Client auto-decompress | Hash đúng byte scope đã thống nhất |
| Range đúng | Server trả 206 và Content-Range đúng | Append đúng offset |
| Range sai offset | Content-Range bắt đầu khác yêu cầu | Từ chối chunk |
| If-Range mismatch | Server trả 200 representation mới | Tải lại từ đầu, không append |
| ETag weak | Resume dùng weak validator | Không dùng làm byte identity |
| Trailer digest | Digest chỉ xuất hiện sau body | Xác minh sau khi đọc hết và lấy trailer |
| Cancellation | Caller cancel giữa body | Đóng stream, xóa temp, không publish |
| Disk full | Write file thất bại | Không publish; dọn temp nếu có thể |
| Atomic move không hỗ trợ | Filesystem test không hỗ trợ | Fail theo policy, file đích cũ giữ nguyên |
| Manifest bị thay | File và digest cùng bị đổi | Chữ ký manifest phải phát hiện |
| Digest đúng nhưng version sai | Artifact khác có digest hợp lệ | Version/identifier check phải từ chối |

### Test các trường hợp biên

- File rỗng: SHA-256 có giá trị xác định, không phải digest null.
- File đúng bằng maxBytes: chấp nhận nếu các điều kiện khác hợp lệ.
- File vượt maxBytes một byte: từ chối.
- Expected digest viết hoa/thường: parser hex phải chấp nhận cả hai nếu contract cho phép.
- Expected digest sai độ dài hoặc ký tự không phải hex: reject trước khi bắt đầu tải.
- Hai download cùng target: cần lock, versioned temp file hoặc cơ chế publish chống ghi đè lẫn nhau.
- Destination đã tồn tại: chỉ thay thế sau khi file mới verified.

## 19. Quan sát và chẩn đoán

Log/metric hữu ích:

- Artifact identifier/version đã chuẩn hóa.
- Digest algorithm và trạng thái VERIFIED, MISMATCH, UNVERIFIED.
- Expected size và actual bytes.
- Download duration, throughput và số lần retry.
- HTTP status, content coding và range offset.
- Digest source: signed manifest, authenticated metadata hoặc HTTP field.
- Failure reason: truncated, malformed digest, unsupported algorithm, mismatch, max size, disk error.
- Temporary-file cleanup result.

Không ghi toàn bộ file, private token, signed URL hoặc manifest có secret vào log. Với file nhạy cảm, không ghi cả digest nếu digest có thể trở thành định danh có thể tra cứu; dùng artifact ID và trạng thái kiểm tra.

### Alert nên phân biệt lỗi mạng và lỗi integrity

| Chỉ số tăng | Khả năng cần điều tra |
| --- | --- |
| Truncation/connection reset | Mạng, proxy, timeout, upstream stream |
| Digest mismatch | Cache/CDN, artifact publication, corruption, manifest/version mismatch |
| Unsupported digest algorithm | Contract thay đổi hoặc client chưa cập nhật |
| Max-size rejection | Manifest/metadata sai hoặc endpoint trả dữ liệu bất thường |
| Disk write failure | Dung lượng, quyền file, filesystem |
| Resume mismatch | ETag/If-Range/Content-Range và phiên bản representation |

Không tự động thử lại vô hạn khi digest mismatch. Giữ log đủ để đối soát nguồn và artifact version, nhưng không lưu nội dung nhạy cảm.

## 20. Các sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Hash toàn bộ body thành byte[] | Dễ hết heap với file lớn | Hash streaming theo chunk |
| Tin Content-Length là checksum | Chỉ là kích thước, không xác nhận byte | So sánh digest |
| Coi ETag là SHA-256 | ETag không bắt buộc là hash | Dùng digest field/manifest rõ thuật toán |
| Lấy expected digest từ cùng nguồn không xác thực | Attacker có thể thay cả file và digest | TLS đúng endpoint, manifest ký hoặc kênh độc lập |
| Ghi thẳng vào file đích | Consumer có thể đọc file chưa verified | Temp file và atomic publish |
| So sánh hex với Base64 | Encoding khác nhau | Parse về byte array trước khi so sánh |
| Hash byte giải nén với digest byte nén | Sai phạm vi digest | Xác định content coding và digest scope |
| Nối chunk mà không kiểm tra Content-Range | Có thể ghép sai representation | Range validation và strong validator |
| Ghép các chunk hashes để gọi là SHA-256 toàn file | Kết quả không phải SHA-256 concatenated file | Hash toàn file hoặc dùng Merkle protocol |
| Bỏ qua trailer digest | Có thể bỏ lỡ giá trị xác minh cuối cùng | Đọc trailer sau khi body hoàn tất |
| Bỏ qua DataBuffer release | Có thể rò buffer/direct memory | Release đúng lifecycle |
| Retry checksum mismatch vô hạn | Khuếch đại lỗi nguồn hoặc manifest | Giới hạn attempts, điều tra mismatch |
| Không giới hạn maxBytes | Rủi ro disk exhaustion | Kiểm tra header và enforce bytes thực tế |
| Xác minh rồi sửa file sau đó | Checksum không còn mô tả file đã publish | Không thay đổi file sau verify; kiểm tra quyền và lifecycle |

## 21. Checklist production

- [ ] Expected digest đến từ manifest/kênh đã xác thực.
- [ ] Thuật toán được allowlist; ưu tiên SHA-256 hoặc SHA-512.
- [ ] Digest encoding và byte scope được định nghĩa rõ.
- [ ] Không nhầm Content-Digest/Repr-Digest với ETag hoặc Content-Length.
- [ ] Content-Encoding/auto-decompression được kiểm soát.
- [ ] File lớn được xử lý streaming với buffer hữu hạn.
- [ ] Có maxBytes, deadline, idle timeout và disk quota.
- [ ] Đếm byte thực tế; Content-Length chỉ là kiểm tra bổ sung.
- [ ] Response stream, file stream và DataBuffer được đóng/release.
- [ ] File ghi vào temp path và chỉ publish sau digest match.
- [ ] Atomic move hoặc policy non-atomic được quyết định rõ.
- [ ] Range resume kiểm tra 206, Content-Range và strong validator.
- [ ] Digest toàn file được kiểm tra sau khi resume hoàn tất.
- [ ] Cancellation/error dọn temp và không publish.
- [ ] Có test mismatch, truncation, malformed header, content encoding, range và disk failure.
- [ ] Có metric phân biệt network failure, integrity failure và storage failure.

## 22. Câu hỏi tự kiểm tra

1. Checksum khác chữ ký số ở điểm nào?
2. Vì sao SHA-256 phù hợp hơn MD5 cho integrity cần chống giả mạo?
3. Nếu file và checksum cùng được tải từ một nguồn không xác thực, checksum có chống được attacker không?
4. Content-Digest và Repr-Digest khác phạm vi nào?
5. Vì sao ETag không mặc nhiên là SHA-256 của file?
6. Content-Length có thể phát hiện một số lỗi gì và không chứng minh điều gì?
7. Vì sao phải hash theo luồng với file lớn?
8. Vì sao file chưa verified nên được ghi vào file tạm?
9. Atomic move giúp bảo vệ consumer khỏi tình huống nào?
10. Khi client tự giải nén gzip, byte hash có thể khác byte nào?
11. Khi resume, vì sao cần strong ETag/If-Range và kiểm tra Content-Range?
12. Tại sao không thể ghép digest từng chunk để thu được SHA-256 toàn file?
13. Digest ở trailer chỉ có thể xác minh khi nào?
14. Khi WebClient xử lý DataBuffer, vì sao cần quản lý release?
15. Khi checksum mismatch, có nên retry vô hạn không?

**Đáp án gợi ý:** (1) Checksum phát hiện nội dung khác expected; chữ ký xác minh nguồn ký và tính toàn vẹn của dữ liệu được ký. (2) MD5 đã có tấn công va chạm thực tế; SHA-256 là lựa chọn an toàn hơn. (3) Không. (4) Message content và representation data. (5) ETag là validator, cách tạo không bị bắt buộc là hash. (6) Có thể phát hiện thiếu/thừa byte; không xác nhận nội dung đúng. (7) Giữ bộ nhớ gần như cố định. (8) Không để consumer nhìn thấy file chưa xác minh. (9) Tránh công bố file từng phần khi thay thế. (10) Byte content-coded trên message khác byte representation đã giải nén. (11) Để bảo đảm các range thuộc cùng representation và đúng offset. (12) Hash của hash concatenation là phép tính khác. (13) Sau khi body hoàn tất và client truy cập được trailer. (14) DataBuffer có thể dùng pooled/direct memory và cần giải phóng đúng vòng đời. (15) Không; giới hạn retry và điều tra nguồn, version, manifest.

## Tài liệu tham khảo

- [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530): Content-Digest và Repr-Digest trong HTTP.
- [RFC 9651 — Structured Field Values for HTTP](https://www.rfc-editor.org/rfc/rfc9651): cú pháp và cách parse Structured Fields.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): representation, content coding, ETag, Content-Range và range requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): validator và cache behavior.
- [Java MessageDigest API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html): tính và so sánh digest.
- [JDK HttpClient API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): response body handlers và HTTP client.
- [Spring Framework DataBufferUtils](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html): ghi, release và quản lý DataBuffer.

**Ghi nhớ:** Chỉ đánh dấu file **VERIFIED** khi đã đọc hết đúng byte scope, tính digest bằng thuật toán được chấp nhận và đối chiếu với expected value đáng tin cậy. Với file lớn, hash theo luồng vào file tạm, kiểm tra kích thước/metadata, rồi mới publish. Checksum bảo vệ integrity; TLS và chữ ký số bảo vệ niềm tin vào nguồn cung cấp dữ liệu.
