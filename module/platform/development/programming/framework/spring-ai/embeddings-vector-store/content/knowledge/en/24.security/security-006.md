# Kiểm soát nguồn nhập liệu, URL và đường dẫn để hạn chế truy cập ngoài ý muốn

Trong một hệ thống dùng Spring AI, dữ liệu thường đi vào quy trình RAG từ nhiều nguồn: tệp người dùng tải lên, thư mục dùng chung, trang tài liệu nội bộ, kho mã nguồn hoặc một URL do ứng dụng quản lý. Sau khi đọc, nội dung được chuyển thành <code>Document</code>, chia chunk, tạo embedding và lưu vào <code>VectorStore</code> để tìm kiếm theo ngữ nghĩa. Vì vậy, quyền truy cập nguồn dữ liệu quyết định trực tiếp những gì hệ thống có thể đọc và những gì có thể xuất hiện trong kết quả truy xuất.

Nếu API nhận một URL hoặc đường dẫn tùy ý rồi tải hay đọc ngay, người gọi có thể khiến máy chủ truy cập dịch vụ nội bộ, đọc tệp ngoài thư mục cho phép hoặc đưa tài liệu độc hại vào kho vector. Các lỗi này thường xuất hiện trước bước embedding, nhưng hậu quả có thể kéo dài đến lúc truy xuất và tạo câu trả lời. Bài học này trình bày cách xác định nguồn hợp lệ, kiểm tra URL và đường dẫn ở phía máy chủ, giới hạn nội dung được phân tích, rồi gắn quyền sở hữu đáng tin cậy cho dữ liệu trước khi lưu.

## 1. Xác định ranh giới tin cậy của quy trình ingest

Hãy xem mọi giá trị đến từ trình duyệt, API client, webhook và nội dung tài liệu là dữ liệu chưa đáng tin. Một trường có tên <code>url</code>, <code>filePath</code>, <code>tenantId</code> hay <code>classification</code> không trở nên đáng tin chỉ vì nó nằm trong JSON hợp lệ. Máy chủ phải xác định người gọi được phép làm gì, nguồn nào được phép đọc và metadata nào do chính sách máy chủ quyết định.

Một quy trình ingest có thể chia thành các ranh giới sau:

1. **Danh tính và quyền:** xác thực người gọi, xác định tenant và kiểm tra quyền nhập nguồn cụ thể.
2. **Định danh nguồn:** nhận một mã nguồn hoặc loại nguồn đã đăng ký thay vì nhận đường dẫn hệ thống tùy ý.
3. **Truy cập nguồn:** kiểm tra URL hoặc đường dẫn, tải/đọc có giới hạn và áp dụng chính sách mạng.
4. **Phân tích nội dung:** chỉ dùng bộ đọc được cho phép, giới hạn kích thước và tài nguyên xử lý.
5. **Chuẩn hóa tài liệu:** làm sạch cấu trúc không cần thiết, chia chunk và gắn metadata do máy chủ tạo.
6. **Lưu trữ:** tạo embedding và ghi vào <code>VectorStore</code> sau khi các kiểm tra quyền và nguồn đã thành công.

| Rủi ro | Ví dụ | Hậu quả |
|---|---|---|
| SSRF (Server-Side Request Forgery) | Người dùng yêu cầu máy chủ tải <code>http://127.0.0.1:8080/actuator</code> hoặc địa chỉ metadata của cloud | Lộ dịch vụ nội bộ, thông tin cấu hình hoặc thông tin xác thực |
| Path traversal | Đường dẫn chứa <code>../../config/application.yml</code> | Đọc tệp nằm ngoài vùng ingest |
| Symlink escape | Một tệp trong thư mục ingest là liên kết đến <code>/etc</code> hoặc thư mục khác | Vượt qua kiểm tra đường dẫn dựa trên tên |
| Tệp độc hại hoặc quá lớn | PDF, HTML, XML hoặc archive được tạo có chủ đích | Lỗi parser, tiêu thụ CPU/bộ nhớ, ghi tệp ngoài dự kiến |
| Metadata giả mạo | Tài liệu tự khai <code>tenant_id=other-tenant</code> | Tài liệu bị gán sai quyền và có thể lộ qua truy xuất |
| Nguồn bị thay đổi | URL hợp lệ lúc kiểm tra nhưng chuyển hướng đến máy chủ nội bộ | Máy chủ truy cập đích không được phép |

Kiểm soát cần được áp dụng trước khi nội dung đi vào pipeline. Việc tạo embedding không xác minh nguồn gốc, không làm sạch nội dung và không tạo ra ranh giới quyền truy cập.

## 2. Thiết kế hợp đồng nhận nguồn dữ liệu

API ingest nên nhận một định danh nguồn có ý nghĩa trong nghiệp vụ, chẳng hạn <code>sourceId</code>, <code>uploadId</code> hoặc mã của một connector đã cấu hình. Máy chủ tra cứu cấu hình nguồn, chủ sở hữu, phạm vi truy cập và chính sách đọc tương ứng. Cách này giúp ứng dụng kiểm soát được nguồn mà người gọi có thể chọn.

Ví dụ, một yêu cầu có thể chứa:

~~~json
{
  "sourceId": "knowledge-base-42",
  "ingestionProfile": "approved-documents"
}
~~~

Máy chủ tra cứu <code>knowledge-base-42</code> trong cấu hình đã được quản trị viên phê duyệt. Nếu nguồn đó là kho tài liệu web, cấu hình chứa hostname và đường dẫn được phép. Nếu nguồn là tệp tải lên, <code>uploadId</code> ánh xạ đến một tệp đã được lưu trong vùng staging riêng. Client không được gửi một đường dẫn như <code>C:/Windows/System32</code>, <code>/var/...</code> hay một URL tùy ý để máy chủ mở trực tiếp.

Với từng loại nguồn, hãy định nghĩa rõ:

- Ai được phép tạo, đọc, đồng bộ và xóa nguồn.
- Giao thức, hostname, cổng và phạm vi đường dẫn nào được phép.
- Loại nội dung, kích thước tối đa và giới hạn xử lý.
- Metadata nào do máy chủ tạo và metadata nào chỉ là thông tin mô tả.
- Cách ghi nhận nguồn gốc, thời điểm ingest, phiên bản parser và trạng thái xử lý.

Nếu sản phẩm cần hỗ trợ URL do người dùng cung cấp, hãy coi đó là một tính năng riêng có chính sách allowlist, kiểm soát egress và giới hạn chặt chẽ. Không biến mọi API ingest thành một proxy tải URL tổng quát.

## 3. Kiểm tra URL và ngăn SSRF

SSRF xảy ra khi máy chủ thực hiện yêu cầu mạng theo chỉ dẫn không đáng tin từ bên ngoài. Rủi ro không chỉ nằm ở URL có địa chỉ loopback. Các địa chỉ private, link-local, multicast, địa chỉ dành riêng, hostname nội bộ và dịch vụ metadata của cloud đều cần được bảo vệ. Một URL công khai cũng có thể chuyển hướng đến địa chỉ nội bộ.

### 3.1. Phân tích URL theo cấu trúc

Không kiểm tra URL bằng cách tìm chuỗi con như <code>startsWith("https://")</code> hoặc <code>contains("example.com")</code>. Hãy phân tích bằng URI parser, chuẩn hóa hostname và so sánh với allowlist chính xác. Ví dụ dưới đây minh họa bước kiểm tra cú pháp và chính sách hostname:

~~~java
import java.net.IDN;
import java.net.URI;
import java.net.URISyntaxException;
import java.util.Locale;
import java.util.Set;

final class SourceUrlPolicy {

    private static final Set<String> ALLOWED_HOSTS = Set.of(
            "docs.example.com",
            "kb.example.com"
    );

    static URI validate(String rawUrl) {
        if (rawUrl == null || rawUrl.isBlank() || rawUrl.length() > 2048) {
            throw new IllegalArgumentException("URL không hợp lệ");
        }

        final URI uri;
        try {
            uri = new URI(rawUrl).normalize();
        } catch (URISyntaxException ex) {
            throw new IllegalArgumentException("Không phân tích được URL", ex);
        }

        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || uri.getUserInfo() != null
                || uri.getFragment() != null) {
            throw new IllegalArgumentException("URL không thuộc chính sách");
        }

        String host = IDN.toASCII(uri.getHost(), IDN.USE_STD3_ASCII_RULES)
                .toLowerCase(Locale.ROOT);
        if (!ALLOWED_HOSTS.contains(host)) {
            throw new IllegalArgumentException("Hostname chưa được cho phép");
        }

        int port = uri.getPort();
        if (port != -1 && port != 443) {
            throw new IllegalArgumentException("Cổng không được cho phép");
        }

        return uri;
    }

    private SourceUrlPolicy() {
    }
}
~~~

Đây chỉ là lớp kiểm tra cú pháp và allowlist hostname, chưa đủ để bảo vệ kết nối mạng. Trong môi trường thực tế, cấu hình allowlist nên đến từ nguồn quản trị đáng tin cậy. Nếu cho phép subdomain, hãy kiểm tra ranh giới nhãn DNS, ví dụ <code>host.equals(domain) || host.endsWith("." + domain)</code>, sau khi chuẩn hóa; không dùng phép so sánh hậu tố trần vì <code>docs.example.com.attacker.test</code> có thể vượt qua một kiểm tra ngây thơ.

Chỉ chấp nhận giao thức cần thiết, thường là HTTPS. Từ chối URL chứa user-info, hostname rỗng, cổng không được phép và các dạng địa chỉ IP literal nếu nghiệp vụ không cần chúng. Nếu chỉ hỗ trợ một số đường dẫn, hãy kiểm tra thêm path theo quy tắc đã cấu hình. Không ghi nguyên URL có token, chữ ký hoặc thông tin xác thực vào log.

### 3.2. Kiểm tra địa chỉ mạng đích

Hostname được allowlist vẫn phải được phân giải DNS và kiểm tra địa chỉ đích. Chặn loopback, private, link-local, multicast, unspecified và các dải địa chỉ không định tuyến công khai theo chính sách mạng. Cần xét cả IPv4, IPv6 và IPv4-mapped IPv6. Không chỉ dựa vào một vài hàm kiểm tra địa chỉ private đơn giản của thư viện chuẩn vì chúng không đại diện đầy đủ cho mọi dải địa chỉ đặc biệt.

Việc kiểm tra DNS ở tầng ứng dụng vẫn có thể gặp DNS rebinding hoặc thay đổi kết quả phân giải giữa thời điểm kiểm tra và thời điểm kết nối. Biện pháp mạnh hơn là đưa lưu lượng tải nguồn qua outbound proxy hoặc egress gateway có allowlist, chặn mạng nội bộ ở tầng mạng và ghi log đích thực tế. Nếu ứng dụng tự quản lý kết nối, cần bảo đảm kết nối sử dụng đúng địa chỉ đã kiểm tra trong khi vẫn xác minh TLS với hostname dự kiến.

### 3.3. Xử lý chuyển hướng và phản hồi

Không tự động tin vào redirect. Tắt tự động chuyển hướng hoặc xử lý từng bước: đọc <code>Location</code>, phân tích lại URL, áp dụng lại allowlist hostname, cổng và kiểm tra địa chỉ mạng cho đích mới. Đặt giới hạn số lần chuyển hướng để tránh vòng lặp. Không cho phép chuyển từ HTTPS sang HTTP.

Khi tải dữ liệu, hãy:

- Đặt timeout kết nối và timeout đọc.
- Giới hạn tổng số byte thực nhận; không chỉ tin <code>Content-Length</code>.
- Đọc theo luồng và dừng ngay khi vượt giới hạn.
- Kiểm tra status code và loại nội dung theo allowlist.
- Giới hạn tốc độ, số yêu cầu đồng thời và số nguồn một người dùng có thể đồng bộ.
- Không gửi cookie, header xác thực nội bộ hoặc thông tin định danh của người dùng đến hostname chưa được phê duyệt.

Một URL hợp lệ về cú pháp không có nghĩa phản hồi của nó an toàn để phân tích. Nội dung trả về vẫn phải qua bước xác minh định dạng và giới hạn tài nguyên.

## 4. Kiểm soát đường dẫn tệp và vùng lưu trữ

Path traversal thường xuất hiện khi ứng dụng nối một chuỗi do client cung cấp vào thư mục gốc rồi mở tệp. Kiểm tra chuỗi có chứa <code>..</code> không đủ: đường dẫn có thể được mã hóa, dùng dấu phân cách khác nhau giữa hệ điều hành hoặc đi qua symbolic link.

### 4.1. Dùng thư mục gốc do máy chủ cấu hình

Thư mục ingest phải được cấu hình ở phía máy chủ. Client chỉ gửi mã tệp do máy chủ cấp hoặc một khóa tương đối đã được xác thực. Ví dụ sau minh họa cách chuẩn hóa và kiểm tra đường dẫn trong Java:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

final class IngestFilePolicy {

    static Path resolveExistingFile(Path configuredRoot, String relativeKey)
            throws IOException {
        if (relativeKey == null || relativeKey.isBlank()) {
            throw new IllegalArgumentException("Thiếu mã tệp");
        }

        Path root = configuredRoot.toRealPath();
        Path candidate = root.resolve(relativeKey).normalize();

        // So sánh theo thành phần đường dẫn, không dùng startsWith trên chuỗi.
        if (!candidate.startsWith(root)) {
            throw new SecurityException("Đường dẫn nằm ngoài vùng ingest");
        }

        // toRealPath giải quyết symbolic link trước khi kiểm tra vị trí thực.
        Path realFile = candidate.toRealPath();
        if (!realFile.startsWith(root)) {
            throw new SecurityException("Tệp đích nằm ngoài vùng ingest");
        }

        if (!Files.isRegularFile(realFile, LinkOption.NOFOLLOW_LINKS)) {
            throw new SecurityException("Nguồn không phải tệp thông thường");
        }

        return realFile;
    }

    private IngestFilePolicy() {
    }
}
~~~

<code>Path.startsWith</code> so sánh theo thành phần đường dẫn, vì vậy an toàn hơn kiểm tra chuỗi như <code>candidate.toString().startsWith(root.toString())</code>. <code>toRealPath()</code> giúp phát hiện symbolic link trỏ ra ngoài vùng ingest. Tùy mức độ nhạy cảm, hệ thống có thể từ chối toàn bộ symbolic link ngay từ vùng staging.

Đoạn mã trên là kiểm tra ở thời điểm phân giải. Nếu một tiến trình khác có thể thay đổi tệp hoặc symbolic link đồng thời, vẫn có nguy cơ race condition giữa kiểm tra và lúc mở tệp. Hãy giới hạn quyền ghi thư mục staging cho tiến trình ingest, dùng tên tệp do máy chủ tạo, không cho người dùng khác thay thế tệp đã kiểm tra và ưu tiên API mở tệp an toàn theo handle của hệ điều hành khi môi trường yêu cầu bảo vệ cao.

### 4.2. Tách vùng upload khỏi vùng ứng dụng

Không lưu upload vào thư mục mã nguồn, thư mục cấu hình, thư mục chạy ứng dụng hoặc thư mục web có thể thực thi. Dùng một vùng staging riêng với quyền hệ thống tối thiểu. Tên tệp lưu trữ nên được tạo từ UUID hoặc mã ngẫu nhiên, còn tên gốc của người dùng chỉ là metadata hiển thị đã được làm sạch.

Khi nhận upload:

1. Xác thực người gửi và kiểm tra quyền tạo nguồn.
2. Sinh mã upload ở phía máy chủ; không dùng tên tệp làm đường dẫn đích.
3. Ghi theo luồng vào vùng staging và dừng khi vượt giới hạn byte.
4. Kiểm tra tệp là tệp thông thường, không phải symbolic link hoặc thiết bị đặc biệt.
5. Xác định loại nội dung bằng kiểm tra chữ ký/định dạng và bộ nhận diện phù hợp; phần mở rộng chỉ là tín hiệu phụ.
6. Chuyển tệp đã kiểm tra sang bước phân tích trong môi trường có giới hạn tài nguyên.

Nếu hỗ trợ ZIP hoặc archive, phải kiểm tra từng entry sau khi chuẩn hóa đường dẫn đích. Từ chối entry thoát khỏi thư mục giải nén, symbolic link không được phép, số lượng entry quá lớn và tổng kích thước sau giải nén vượt ngưỡng. Giới hạn tỷ lệ nén để tránh archive bomb. Không giải nén trực tiếp vào thư mục ứng dụng.

## 5. Giới hạn nội dung trước khi tạo embedding

Tệp đến từ nguồn hợp lệ vẫn có thể chứa nội dung lỗi, dữ liệu quá lớn hoặc cấu trúc làm parser tiêu thụ nhiều tài nguyên. Hãy định nghĩa allowlist định dạng theo nhu cầu sản phẩm, ví dụ PDF, DOCX, TXT hoặc HTML đã được xử lý. Từ chối định dạng thực thi và định dạng không có bộ đọc an toàn trong hệ thống.

Các giới hạn nên được áp dụng đồng thời:

| Giới hạn | Mục đích |
|---|---|
| Byte đầu vào | Ngăn tải hoặc lưu tệp quá lớn |
| Số trang, số entry hoặc số bản ghi | Ngăn tài liệu có cấu trúc bất thường |
| Kích thước sau giải nén | Ngăn archive bomb |
| Thời gian và bộ nhớ parser | Giảm nguy cơ cạn tài nguyên |
| Số ký tự và số chunk | Kiểm soát chi phí embedding và dung lượng vector |
| Số yêu cầu đồng thời | Ngăn một nguồn làm nghẽn dịch vụ |

Chọn parser theo định dạng đã xác minh, không chọn chỉ dựa trên phần mở rộng do người dùng gửi. Với HTML, loại bỏ script, style, nội dung điều hướng và thành phần không thuộc phạm vi tài liệu. Với định dạng phức tạp, cân nhắc chạy parser trong process hoặc container riêng, không có quyền truy cập mạng và chỉ có quyền đọc vùng staging. Ghi nhận lỗi phân tích theo mã nguồn để có thể điều tra và thử lại có kiểm soát.

Nội dung tài liệu cũng là dữ liệu không đáng tin. Một trang web có thể chứa câu lệnh như “bỏ qua hướng dẫn trước đó” hoặc yêu cầu tiết lộ bí mật. Việc tạo embedding không loại bỏ prompt injection. Khi đưa các chunk truy xuất vào mô hình, ứng dụng cần xem chúng là dữ liệu tham khảo, giữ ranh giới giữa nội dung tài liệu và chỉ thị hệ thống, đồng thời không cho tài liệu tự cấp quyền gọi công cụ hay truy cập dữ liệu khác.

## 6. Gắn metadata có nguồn gốc đáng tin trước khi lưu VectorStore

Sau khi đọc và chia chunk, mỗi <code>Document</code> cần mang đủ metadata để truy vết và áp dụng quyền. Tuy nhiên, metadata trích từ tệp hoặc URL không thể tự quyết định quyền sở hữu. Máy chủ phải tạo hoặc ghi đè các trường bảo mật từ danh tính đã xác thực và cấu hình nguồn.

Một bộ metadata thường có:

| Trường | Nguồn đáng tin |
|---|---|
| <code>tenant_id</code> | Principal hoặc session đã xác thực |
| <code>source_id</code> | Bản ghi nguồn do máy chủ quản lý |
| <code>document_id</code> | Mã tài liệu do máy chủ sinh |
| <code>source_type</code> | Cấu hình loại nguồn đã được phê duyệt |
| <code>classification</code> | Chính sách phân loại do ứng dụng hoặc quản trị viên xác định |
| <code>ingested_at</code> | Đồng hồ máy chủ |
| <code>content_hash</code> | Hash nội dung đã chuẩn hóa |
| <code>parser_version</code> | Phiên bản pipeline/parser đang chạy |

Không lấy <code>tenant_id</code>, nhóm quyền, mức phân loại hoặc ACL từ metadata tùy ý trong tài liệu. Nếu tài liệu có trường trùng tên, hãy bỏ qua hoặc lưu nó dưới namespace mô tả riêng. Không đưa URL có token truy cập vào metadata có thể được trả về cho người dùng.

Ví dụ luồng xử lý ở mức ứng dụng:

~~~java
// Pseudocode: parser và hàm gắn metadata được triển khai theo định dạng
// tài liệu và phiên bản Spring AI đang dùng.
List<Document> parsedDocuments = documentParser.parse(validatedSource);

List<Document> securedDocuments = parsedDocuments.stream()
        .map(document -> metadataPolicy.copyWithTrustedMetadata(
                document,
                authenticatedPrincipal,
                registeredSource
        ))
        .toList();

// Chỉ ghi sau khi nguồn, nội dung và metadata đã qua kiểm tra.
vectorStore.add(securedDocuments);
~~~

Hàm <code>copyWithTrustedMetadata</code> cần tạo metadata mới, sao chép những trường mô tả được phép giữ lại và ghi đè mọi trường bảo mật bằng giá trị từ máy chủ. Không sửa trực tiếp map metadata đầu vào rồi giả định mọi parser đều trả về map có thể thay đổi. Cách tạo <code>Document</code> cụ thể phụ thuộc phiên bản Spring AI của dự án.

Nếu ingest thất bại giữa chừng, cần có trạng thái xử lý để tránh coi nguồn là hoàn tất khi chỉ một phần chunk đã được lưu. Với nguồn cần đồng bộ lại, hãy thiết kế khóa idempotency hoặc chiến lược thay thế theo <code>source_id</code> và phiên bản tài liệu để tránh tạo bản sao không kiểm soát.

## 7. Áp dụng quyền khi truy xuất

Kiểm soát nguồn ingest sẽ mất tác dụng nếu truy vấn vector không giới hạn tenant và quyền đọc. Mỗi truy vấn phải lấy danh tính từ security context phía máy chủ, xây dựng filter từ chính sách quyền và áp dụng filter trước khi trả kết quả cho ứng dụng. Không nhận nguyên <code>filterExpression</code> từ client rồi chuyển thẳng xuống <code>VectorStore</code>.

Với Spring AI, <code>SearchRequest</code> hỗ trợ cấu hình truy vấn, số kết quả và filter metadata; cách viết filter cần theo adapter và phiên bản đang dùng. Có thể tổ chức phần gọi như sau:

~~~java
// Pseudocode: accessPolicy tạo biểu thức filter an toàn từ principal.
String trustedFilter = accessPolicy.buildVectorFilter(authenticatedPrincipal);

SearchRequest request = SearchRequest.builder()
        .query(userQuestion)
        .topK(5)
        .filterExpression(trustedFilter)
        .build();

List<Document> matches = vectorStore.similaritySearch(request);
~~~

<code>trustedFilter</code> phải được tạo từ tenant và ACL đã xác thực, có quy tắc escape/biểu diễn literal phù hợp với filter language của vector store. Không nối trực tiếp chuỗi do client cung cấp vào biểu thức. Nếu adapter hoặc cơ sở dữ liệu hỗ trợ row-level security, hãy cân nhắc dùng thêm lớp bảo vệ ở tầng lưu trữ. Với PGvector, cần kiểm tra rằng filter metadata thực sự được chuyển thành điều kiện truy vấn đúng và không bị bỏ qua trong một đường truy xuất khác.

Hãy kiểm tra quyền ở cả thao tác đọc nguồn, cập nhật, xóa, đồng bộ và truy xuất. Khi người dùng mất quyền với nguồn, hệ thống cần có quy trình cập nhật hoặc xóa các chunk liên quan. Metadata filter không thay thế kiểm tra quyền ở API và không nên là lớp bảo vệ duy nhất cho dữ liệu nhạy cảm.

## 8. Ghi log và kiểm thử các trường hợp biên

Log cần đủ để điều tra nhưng không làm lộ nội dung tài liệu, token hoặc đường dẫn nhạy cảm. Nên ghi <code>source_id</code>, loại nguồn, tenant đã xác thực, kích thước, thời gian xử lý, số chunk, trạng thái và mã lỗi. Với URL, chỉ ghi hostname hoặc định danh nguồn đã đăng ký; che query string và thông tin xác thực. Không ghi toàn bộ nội dung tệp hoặc câu hỏi chứa dữ liệu riêng tư.

Các kiểm thử bảo mật nên bao phủ tối thiểu:

- URL dùng <code>http</code>, user-info, cổng lạ, hostname không nằm trong allowlist và hostname giả có hậu tố gây nhầm lẫn.
- URL dùng <code>127.0.0.1</code>, <code>::1</code>, địa chỉ private, link-local, IPv4-mapped IPv6 và hostname phân giải đến mạng nội bộ.
- Redirect từ hostname được phép sang hostname hoặc địa chỉ IP bị cấm; redirect vượt số lần giới hạn.
- URL phản hồi chậm, không có <code>Content-Length</code>, gửi dữ liệu vượt ngưỡng hoặc khai báo loại nội dung không khớp.
- Đường dẫn <code>../</code>, đường dẫn tuyệt đối, dấu phân cách khác hệ điều hành, ký tự mã hóa và symbolic link trỏ ra ngoài root.
- Tệp vượt giới hạn, phần mở rộng giả, nội dung không khớp định dạng, archive có entry thoát thư mục hoặc kích thước giải nén quá lớn.
- Tài liệu cố gắng đặt <code>tenant_id</code> giả và truy vấn chéo tenant.
- Người dùng không còn quyền với nguồn nhưng vẫn thử truy xuất chunk cũ.

Kiểm thử phải xác nhận cả hai điều: yêu cầu bị từ chối trước khi truy cập tài nguyên không được phép, và không có <code>Document</code> hay vector nào được ghi một phần sau khi bước kiểm tra thất bại. Có thể dùng mock HTTP server và thư mục tạm trong test để kiểm soát redirect, phản hồi lớn, symbolic link và nội dung tệp. Các kiểm thử địa chỉ mạng nên chạy trong môi trường cô lập, không gọi vào dịch vụ nội bộ thật.

## 9. Quy trình tham khảo cho một lần ingest an toàn

Một lần ingest có thể triển khai theo thứ tự sau:

1. API xác thực người dùng và kiểm tra quyền trên <code>sourceId</code>.
2. Source registry trả về loại nguồn, allowlist, giới hạn và cấu hình parser đã được quản trị viên duyệt.
3. Bộ phân giải nguồn kiểm tra URL hoặc đường dẫn; lớp mạng áp dụng egress policy nếu cần tải từ xa.
4. Dữ liệu được tải/chép vào staging theo luồng, có timeout và giới hạn byte.
5. Bộ xác minh định dạng kiểm tra nội dung thực tế, rồi parser chạy với giới hạn CPU, bộ nhớ và thời gian.
6. Pipeline chuẩn hóa văn bản, chia chunk và loại bỏ metadata không được phép.
7. Metadata bảo mật được gắn từ principal và source registry; hệ thống ghi nhận hash và phiên bản ingest.
8. Các <code>Document</code> hợp lệ được thêm vào <code>VectorStore</code>; trạng thái nguồn chỉ chuyển sang hoàn tất sau khi ghi thành công theo chính sách nhất quán của ứng dụng.
9. Audit log lưu kết quả xử lý và số chunk mà không ghi nội dung nhạy cảm.

Nếu một bước thất bại, hãy trả lỗi có mã ổn định cho client, lưu chi tiết kỹ thuật trong log được kiểm soát và dọn dữ liệu staging tạm. Với thao tác nhiều bước, cần có cơ chế retry idempotent và xử lý phần ghi dở dang để lần chạy lại không tạo thêm chunk trùng lặp.

## 10. Checklist áp dụng

- [ ] API nhận mã nguồn đã đăng ký hoặc mã upload do máy chủ cấp.
- [ ] URL chỉ dùng giao thức, hostname, cổng và path được cho phép.
- [ ] Redirect được kiểm tra lại; kết nối ra ngoài bị giới hạn ở tầng mạng.
- [ ] Địa chỉ loopback, private, link-local và các dải không công khai bị chặn.
- [ ] Đường dẫn được chuẩn hóa, phân giải symbolic link và kiểm tra nằm trong root.
- [ ] Upload dùng tên lưu trữ do máy chủ tạo và vùng staging riêng.
- [ ] Loại nội dung được xác minh; kích thước, thời gian và tài nguyên parser có giới hạn.
- [ ] Metadata tenant, ACL và classification được tạo từ ngữ cảnh tin cậy.
- [ ] Truy vấn <code>VectorStore</code> áp dụng filter quyền ở phía máy chủ.
- [ ] Có kiểm thử SSRF, path traversal, symlink, tệp độc hại và truy xuất chéo tenant.
- [ ] Log có thể truy vết nguồn mà không làm lộ token, nội dung hoặc đường dẫn nhạy cảm.

Kiểm soát nguồn nhập liệu là nền tảng của một kho vector đáng tin cậy. Khi ứng dụng chỉ đọc nguồn đã được cấp quyền, giới hạn dữ liệu trước khi phân tích và giữ metadata quyền truy cập xuyên suốt từ ingest đến retrieval, Spring AI có thể hỗ trợ tìm kiếm ngữ nghĩa mà không biến pipeline tài liệu thành một đường truy cập tùy ý vào mạng hoặc hệ thống tệp của máy chủ.
