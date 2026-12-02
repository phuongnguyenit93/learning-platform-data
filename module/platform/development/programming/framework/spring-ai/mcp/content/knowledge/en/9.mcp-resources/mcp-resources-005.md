# Thiết kế resource template và kiểm tra biến URI

## Mục tiêu học tập

Bài học thuộc chương **Cung cấp và quản lý MCP Resources** của **SPRING_AI_MCP**, nơi Spring AI hỗ trợ ứng dụng AI sử dụng Model Context Protocol (MCP) để truy cập **tools, resources và prompts** qua một hợp đồng chung. Nội dung tập trung vào **resource template**: công bố một họ tài nguyên bằng một mẫu URI và xử lý an toàn các giá trị được thay vào mẫu trước khi đọc dữ liệu.

Sau khi học, bạn có thể:

- Phân biệt **resource cụ thể** và **resource template** trong MCP, và nhận biết cách client khám phá, chọn rồi đọc tài nguyên.
- Thiết kế trường `uriTemplate` có các biến định danh rõ nghĩa, tránh đặt dữ liệu nhạy cảm hoặc chuỗi không giới hạn vào URI.
- Mô tả vai trò của `resources/list`, `resources/templates/list` và `resources/read` trong một phiên MCP.
- Thực hiện kiểm tra **cú pháp, số đoạn, kiểu ký tự, miền giá trị, quan hệ giữa biến và quyền truy cập** của URI đã được mở rộng.
- Tích hợp ý tưởng đăng ký resource template với Spring AI MCP Server hoặc MCP Java SDK, tách lớp giao thức khỏi dịch vụ nghiệp vụ.
- Kiểm thử các trường hợp URI hợp lệ, sai định dạng, percent encoding, path traversal, tenant khác, thay đổi tài liệu và lỗi đọc.

Ví dụ xuyên suốt là một MCP Server cung cấp **tài liệu chính sách** theo khu vực, ngôn ngữ và mã tài liệu. Ứng dụng host dùng MCP Client để đọc tài liệu phù hợp, sau đó có thể đưa phần nội dung được phép vào ngữ cảnh của `ChatClient`. Dù resource chủ yếu phục vụ đọc, **quyền truy cập và tính toàn vẹn của tài liệu** vẫn cần được kiểm soát như đối với một API dữ liệu.

> Phạm vi phiên bản: tên method MCP và hình dạng thông điệp dưới đây dựa trên hợp đồng resources phổ biến. Tên class, builder và cách đăng ký resource template qua Spring AI/MCP Java SDK có thể khác giữa các phiên bản; cần kiểm tra API và khả năng mà phiên bản đang chạy thực sự hỗ trợ. Những đoạn Java về validation là mã nghiệp vụ minh họa, độc lập với cách SDK tạo resource response.

## 1. Resource khác resource template ở đâu?

Một **MCP Resource** là dữ liệu được server cung cấp cho client đọc bằng một **URI**. Dữ liệu có thể là văn bản, tài liệu, cấu hình, bản ghi hoặc nội dung khác mà ứng dụng có quyền sử dụng.

Một **resource cụ thể** thường có URI đầy đủ, ví dụ:

```text
kb://policies/vn/vi-VN/refund-policy
```

Một **resource template** mô tả **nhiều URI theo cùng một quy luật**, ví dụ:

```text
kb://policies/{region}/{locale}/{documentId}
```

Ở đây ba phần trong dấu ngoặc nhọn là **biến**. Khi client muốn đọc chính sách hoàn tiền tiếng Việt ở Việt Nam, giá trị có thể là:

| Biến | Giá trị | Ý nghĩa |
| --- | --- | --- |
| `region` | `vn` | Khu vực nghiệp vụ được quản lý. |
| `locale` | `vi-VN` | Ngôn ngữ và biến thể vùng. |
| `documentId` | `refund-policy` | Định danh tài liệu ổn định. |

Kết quả mở rộng là URI cụ thể `kb://policies/vn/vi-VN/refund-policy`. Khi dùng `resources/read`, client gửi **URI cụ thể**, không gửi nguyên mẫu còn dấu ngoặc nhọn rồi yêu cầu server tự đoán giá trị.

### So sánh resource, template và tool

| Loại | Vai trò | Ví dụ | Hành vi phía client |
| --- | --- | --- | --- |
| **Resource** | Đọc một tài nguyên đã có URI xác định. | `kb://policies/vn/vi-VN/refund-policy`. | Đọc URI cụ thể qua `resources/read`. |
| **Resource template** | Công bố một họ URI được tham số hóa. | `kb://policies/{region}/{locale}/{documentId}`. | Khám phá mẫu, chọn giá trị rồi đọc một URI được mở rộng. |
| **Tool** | Gọi một hành động có đối số và kết quả. | `search_policies(query, region)`. | Gọi `tools/call` theo schema. |

Một resource template **không phải tool nhận parameters**. Đối với tool, input được mô tả bằng `inputSchema`. Đối với template, các biến xuất hiện trong `uriTemplate`; điều này giúp client biết cách dựng URI nhưng **không thay thế validation nghiệp vụ**.

### Tại sao dùng template thay vì công bố hàng nghìn resources?

Giả sử hệ thống có 100 khu vực, 12 ngôn ngữ và 5.000 tài liệu. Công bố mọi tài liệu dưới dạng danh sách tĩnh sẽ tốn tài nguyên và khó duy trì. Một template có thể thể hiện quy tắc định danh và cho phép client chỉ đọc tài liệu cần thiết.

Tuy vậy, **template không chứng minh tài nguyên cụ thể tồn tại**. URI mở rộng đúng cú pháp vẫn có thể trỏ đến tài liệu chưa được phát hành hoặc không thuộc quyền của người gọi.

## 2. Cách MCP công bố và đọc template

MCP phân biệt các thao tác khám phá và đọc:

- `resources/list`: liệt kê những resource cụ thể mà server chọn công bố.
- `resources/templates/list`: liệt kê những **resource template** mà server hỗ trợ.
- `resources/read`: đọc một resource theo URI cụ thể.

Một server có thể chỉ công bố resources, chỉ công bố templates hoặc cả hai tùy cách triển khai và capabilities. **Không suy ra template nào cũng tự động xuất hiện trong `resources/list`**; danh sách template có phương thức riêng.

### Sơ đồ trao đổi

```mermaid
sequenceDiagram
    participant H as Host / Spring AI ChatClient
    participant C as MCP Client
    participant S as MCP Server
    participant B as PolicyService
    H->>C: Kết nối tới server đã được phê duyệt
    C->>S: initialize
    S-->>C: protocolVersion + resources capability
    C->>S: resources/templates/list
    S-->>C: uriTemplate, name, mimeType, description
    H->>H: Chọn region/locale/documentId hợp lệ
    H->>C: Đọc URI cụ thể
    C->>S: resources/read(uri)
    S->>S: Parse URI, kiểm các biến và danh tính
    S->>B: Tìm tài liệu trong phạm vi được phép
    B-->>S: Nội dung tài liệu
    S-->>C: resource contents
    C-->>H: Nội dung cùng URI/MIME type
    H->>H: Lọc dữ liệu và đưa vào ngữ cảnh khi cần
```

Trong các luồng thực tế, host có thể lấy resource theo hành động của người dùng hoặc logic ứng dụng. Việc resource được MCP Server công bố **không có nghĩa mô hình tự được cấp quyền đọc mọi tài nguyên**. Host kiểm soát nội dung nào chuyển tới `ChatClient`, và MCP Server/dịch vụ nghiệp vụ vẫn phải kiểm tra quyền.

### Ví dụ response từ `resources/templates/list`

Yêu cầu JSON-RPC sau khi hoàn tất khởi tạo:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "method": "resources/templates/list",
  "params": {}
}
```

Một phần phản hồi minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "result": {
    "resourceTemplates": [
      {
        "uriTemplate": "kb://policies/{region}/{locale}/{documentId}",
        "name": "policy-document",
        "description": "Đọc chính sách theo khu vực, ngôn ngữ và mã tài liệu",
        "mimeType": "text/markdown"
      }
    ]
  }
}
```

Các trường quan trọng:

| Trường | Ý nghĩa |
| --- | --- |
| `uriTemplate` | Mẫu URI để dựng địa chỉ tài nguyên cụ thể. |
| `name` | Tên dễ nhận biết của template; không phải tài liệu cụ thể. |
| `description` | Giải thích loại dữ liệu và quy tắc sử dụng cho client/host. |
| `mimeType` | Kiểu nội dung dự kiến, ví dụ `text/markdown`. |

Danh mục có thể được phân trang hoặc chứa metadata bổ sung theo phiên bản MCP; khi có `nextCursor`, client phải tiếp tục đúng cơ chế phân trang nếu cần lấy hết kết quả. Không giả định phản hồi minh họa là toàn bộ metadata của mọi SDK.

## 3. Thiết kế `uriTemplate` rõ nghĩa

### 3.1. Quy ước tên biến

Một template tốt giúp người đọc hiểu **URI định danh cái gì** ngay từ cấu trúc. Với ví dụ:

```text
kb://policies/{region}/{locale}/{documentId}
```

- `kb` là **URI scheme** do ứng dụng định nghĩa, dùng để nhận diện nhóm tài nguyên nội bộ.
- `policies` là **authority/host logic** của URI minh họa; nó không ngụ ý client phải truy cập HTTP tới host có tên đó.
- `region` là phạm vi khu vực nghiệp vụ.
- `locale` xác định phiên bản ngôn ngữ.
- `documentId` là định danh một tài liệu.

MCP không yêu cầu mọi resource phải dùng HTTPS. Một scheme nội bộ có thể hợp lệ, miễn server/client hỗ trợ và việc phân giải URI do server thực hiện. Tuy nhiên, dùng custom scheme phải đảm bảo **không vô tình chuyển URI này thành URL mạng để HTTP client tự tải**.

### 3.2. URI template và URI đã mở rộng khác nhau

```text
Template: kb://policies/{region}/{locale}/{documentId}
Concrete: kb://policies/vn/vi-VN/refund-policy
```

Trong template, các biểu thức trong ngoặc nhọn dùng cú pháp URI Template (thường theo RFC 6570). Khi mở rộng, các giá trị cần được mã hóa theo quy tắc URI tương ứng. Một chuỗi thô như `../../private` không thể tự do thay vào `documentId` chỉ vì nó là một giá trị string.

Để giữ ví dụ đơn giản và dễ bảo vệ, hệ thống chọn **định danh ASCII dạng slug** cho tất cả biến. Tên hiển thị có dấu tiếng Việt nằm trong metadata/nội dung, không nằm trong path. Cách này tránh nhiều tình huống giải mã không nhất quán qua client, gateway và server.

### 3.3. Tránh dùng biến quá tổng quát

Template sau dễ gây vấn đề:

```text
file:///{path}
```

Nếu `path` nhận chuỗi tùy ý, client có thể cố đọc các vị trí không dự kiến trên filesystem. Một template như `https://{host}/{path}` cũng có thể mở đường cho SSRF nếu server thực hiện HTTP request tới host do client chọn.

Thiết kế tốt hơn là dùng **định danh miền nghiệp vụ** rồi truy vấn bản ghi qua service đã kiểm quyền, ví dụ `documentId`. Server ánh xạ định danh đến tài liệu theo bảng dữ liệu được kiểm soát; client không được tự chọn đường dẫn file, bucket hay hostname tùy ý.

## 4. Kiểm biến URI theo nhiều tầng

**Biến URI là đầu vào không đáng tin**, bất kể client đọc được template từ chính server. Một MCP Client hoặc caller bị thay đổi có thể gửi bất kỳ chuỗi nào trong `resources/read`.

Hệ thống cần kiểm tra theo thứ tự:

1. **URI tổng thể:** scheme, authority/host logic, path, query, fragment có đúng hợp đồng?
2. **Cấu trúc path:** có đúng ba biến ở đúng vị trí? Có đoạn rỗng, quá dài hoặc dấu phân cách lạ?
3. **Kiểu ký tự:** slug chỉ chứa các ký tự được cho phép, tránh dấu `/`, `\`, ký tự điều khiển hoặc percent encoding không được quy ước.
4. **Giá trị miền:** `region` thuộc danh sách cho phép, `locale` là mã hỗ trợ, `documentId` theo regex ổn định.
5. **Quan hệ giữa các biến:** tổ hợp khu vực/ngôn ngữ có được phát hành không?
6. **Phân quyền:** tài liệu này có thuộc tenant/khu vực mà danh tính đang truy cập được xem không?
7. **Dữ liệu thực:** tài liệu có tồn tại, đang được phép công bố và có định dạng/kích thước phù hợp không?

### Bảng ràng buộc đề xuất

| Biến | Hợp đồng ví dụ | Điều cần từ chối |
| --- | --- | --- |
| `region` | `vn` hoặc `sg` | `us` nếu chưa hỗ trợ, chuỗi trống, giá trị thay đổi chữ hoa không được quy ước. |
| `locale` | `vi-VN` hoặc `en-SG`, đúng cặp region. | `fr-FR`, `vn/vi-VN`, locale không khớp khu vực. |
| `documentId` | `[a-z0-9][a-z0-9-]{0,63}` | `..`, `../private`, ký tự `%`, dấu `/`, ID dài bất thường. |
| Toàn bộ URI | Scheme `kb`, authority `policies`, đúng ba segment. | Query hoặc fragment bất ngờ, URI nhúng user info, port hoặc host khác. |

Đây là **chính sách riêng của bài lab**, không phải tập giá trị cố định do MCP quy định. Một hệ thống đa ngôn ngữ thực tế có thể dùng danh mục locale lớn hơn hoặc chấp nhận Unicode; khi đó cần chuẩn hóa và mã hóa có kiểm soát theo cùng một quy tắc ở hai phía.

### Đúng cú pháp vẫn có thể sai quyền

```text
kb://policies/vn/vi-VN/refund-policy
```

URI này hợp lệ về định dạng. Nhưng nếu tài liệu thuộc một tenant nội bộ mà người gọi không có quyền, service phải từ chối. **Kiểm tra regex không phải kiểm tra quyền.** Ngược lại, một người dùng đã đăng nhập cũng không được phép đi vòng cấu trúc URI để trỏ đến file hoặc dữ liệu ngoài phạm vi.

## 5. Ví dụ Java: parse và validate URI cụ thể

Đoạn dưới đây minh họa **lớp kiểm tra URI**, có thể tái sử dụng trong handler resource của Spring AI MCP Server hoặc MCP Java SDK. Nó cố ý chấp nhận **chỉ các segment ASCII không mã hóa** để tránh mơ hồ giữa cách xử lý dấu `%` của nhiều tầng.

```java
import java.net.URI;
import java.util.Set;

public final class PolicyResourceUri {

    private static final Set<String> REGIONS = Set.of("vn", "sg");

    private final String region;
    private final String locale;
    private final String documentId;

    private PolicyResourceUri(
            String region, String locale, String documentId) {
        this.region = region;
        this.locale = locale;
        this.documentId = documentId;
    }

    public static PolicyResourceUri parse(String rawUri) {
        if (rawUri == null || rawUri.length() > 200) {
            throw new IllegalArgumentException("URI không hợp lệ");
        }

        final URI uri;
        try {
            uri = URI.create(rawUri);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("URI sai cú pháp");
        }

        if (!"kb".equalsIgnoreCase(uri.getScheme())
                || !"policies".equalsIgnoreCase(uri.getHost())
                || uri.getPort() != -1
                || uri.getRawUserInfo() != null
                || uri.getRawQuery() != null
                || uri.getRawFragment() != null) {
            throw new IllegalArgumentException("Sai nguồn tài nguyên");
        }

        // Sử dụng RAW path: không tự giải mã %2F hay %2E thành '/' hoặc '.'.
        String rawPath = uri.getRawPath();
        if (rawPath == null || rawPath.indexOf('%') >= 0) {
            throw new IllegalArgumentException("Path không được mã hóa");
        }

        String[] parts = rawPath.split("/", -1);
        if (parts.length != 4 || !parts[0].isEmpty()) {
            throw new IllegalArgumentException("Sai số đoạn của URI");
        }

        String region = parts[1];
        String locale = parts[2];
        String documentId = parts[3];

        if (!REGIONS.contains(region)) {
            throw new IllegalArgumentException("Khu vực không hỗ trợ");
        }

        boolean localeMatch =
                ("vn".equals(region) && "vi-VN".equals(locale))
                || ("sg".equals(region) && "en-SG".equals(locale));

        if (!localeMatch) {
            throw new IllegalArgumentException("Ngôn ngữ không hợp lệ");
        }

        if (!documentId.matches("[a-z0-9][a-z0-9-]{0,63}")) {
            throw new IllegalArgumentException("Mã tài liệu không hợp lệ");
        }

        return new PolicyResourceUri(region, locale, documentId);
    }

    public String region() {
        return region;
    }

    public String locale() {
        return locale;
    }

    public String documentId() {
        return documentId;
    }
}
```

### Vì sao kiểm `getRawPath()`?

`URI#getRawPath()` trả path chưa percent-decode. Nếu một tầng đã giải mã `%2F` thành `/` còn tầng khác chưa, dữ liệu có thể bị chia thành số segment khác dự kiến. Ví dụ:

```text
kb://policies/vn/vi-VN/%2e%2e%2fsecret
```

Trong thiết kế của bài lab, ký tự `%` bị từ chối nên chuỗi trên không thể đi qua validator. Cách xử lý này **chủ động thu hẹp tập URI được phép**; nó không có nghĩa RFC 6570 cấm percent encoding. Nếu ứng dụng cần Unicode hoặc ký tự đặc biệt, phải thiết kế một bộ quy tắc encode/decode thống nhất, **chỉ decode một lần**, kiểm soát dạng chuẩn hóa và tránh double decoding.

### Vì sao dùng allowlist ở từng cấp?

- `REGIONS` giới hạn phạm vi khu vực.
- `localeMatch` kiểm quan hệ vùng và ngôn ngữ.
- Regex `documentId` giữ định danh ở dạng slug có thể tra cứu an toàn.
- `URI#getHost()` xác nhận authority logic; nếu URI trỏ tới host khác, server không nhận nó làm resource của catalog này.
- Không cho query/fragment bất ngờ vì template không định nghĩa chúng; tránh trường hợp client tự thêm `?tenant=other` để yêu cầu dữ liệu khác.

Lớp này **chưa xác thực người dùng và chưa đọc tài liệu**. Đó là chủ ý: URI parser chỉ chịu trách nhiệm **đúng cấu trúc**, còn quyền truy cập và việc lấy nội dung thuộc service nghiệp vụ.

## 6. Handler đọc resource: kiểm quyền sau khi parse

Một dịch vụ đọc tài liệu có thể có API nghiệp vụ như sau:

```java
public interface PolicyService {

    // Principal đã được hạ tầng xác thực cung cấp.
    // Phương thức phải lọc theo tenant/quyền và chỉ trả tài liệu được phát hành.
    PolicyDocument findVisibleTo(
            TrustedPrincipal principal,
            String region,
            String locale,
            String documentId);
}

public record PolicyDocument(
        String uri,
        String markdown,
        String mimeType,
        String revision) {}
```

Các kiểu `TrustedPrincipal` và `PolicyDocument` là thành phần của ứng dụng ví dụ, không phải kiểu do MCP định nghĩa.

Cách xử lý ở lớp adapter:

```java
public final class PolicyResourceHandler {

    private final PolicyService policies;
    private final PrincipalResolver identities;

    public PolicyResourceHandler(
            PolicyService policies,
            PrincipalResolver identities) {
        this.policies = policies;
        this.identities = identities;
    }

    public PolicyDocument read(String requestedUri, Object requestContext) {
        PolicyResourceUri parsed = PolicyResourceUri.parse(requestedUri);

        // Resolver kiểm chứng danh tính từ transport/security context;
        // không lấy userId/tenantId tự khai trong URI hoặc prompt.
        TrustedPrincipal principal =
                identities.requireAuthenticated(requestContext);

        PolicyDocument result = policies.findVisibleTo(
                principal,
                parsed.region(),
                parsed.locale(),
                parsed.documentId());

        if (result == null) {
            // Tránh tiết lộ tài liệu ngoài quyền có tồn tại hay không.
            throw new ResourceNotVisibleException(
                    "Không tìm thấy tài nguyên có thể truy cập");
        }

        if (!"text/markdown".equals(result.mimeType())) {
            throw new IllegalStateException("MIME type không được hỗ trợ");
        }

        if (result.markdown() == null
                || result.markdown().length() > 200_000) {
            throw new IllegalStateException("Nội dung vượt giới hạn");
        }

        return result;
    }
}
```

`PrincipalResolver` và `ResourceNotVisibleException` cũng là các kiểu giả định để chỉ ra ranh giới trách nhiệm. Trong hệ thống thật, cách lấy danh tính phụ thuộc **transport, Spring Security, session và cơ chế ủy quyền**. Đặc biệt, với **STDIO**, server có thể chỉ biết tài khoản hệ điều hành chạy tiến trình; nó không tự biết người dùng cuối của ChatClient. Cần cơ chế quyền rõ ràng hoặc giới hạn server trong phạm vi được cấp.

### Không ghép URI thẳng thành đường dẫn file

Đoạn mã như:

```java
// Ví dụ không an toàn nếu documentId chưa được kiểm soát.
Path path = Path.of("/srv/policies/" + documentId);
String text = Files.readString(path);
```

có thể tạo rủi ro path traversal khi đầu vào không được kiểm tra. Tốt hơn, ánh xạ `documentId` sang khóa tài liệu trong repository đã phân quyền. Nếu bắt buộc đọc file, cần cả validation, đường dẫn chuẩn hóa, kiểm giới hạn thư mục gốc, xử lý symbolic link và quyền filesystem đúng mức. Không xem việc bỏ chuỗi `".."` là đủ để giải quyết mọi trường hợp.

## 7. Đăng ký resource template với Spring AI/MCP Java SDK

Một MCP Server có thể được tạo bằng Spring AI MCP Server starter hoặc trực tiếp bằng MCP Java SDK. Khi chọn cấu hình, cần đảm bảo **resource capability** và **template handler** thực sự được đăng ký; chỉ tạo bean Spring hay khai báo một chuỗi `uriTemplate` không tự động công bố template cho MCP Client.

Ở mức khái niệm, đăng ký gồm hai phần:

1. **Metadata template**: `uriTemplate`, `name`, `description`, `mimeType`.
2. **Read handler**: nhận URI cụ thể từ `resources/read`, gọi `PolicyResourceUri.parse`, kiểm quyền, đọc dữ liệu và chuyển sang kết quả resource đúng hợp đồng MCP.

Pseudocode dưới đây thể hiện luồng đăng ký, **không phải tên phương thức được cam kết ở mọi bản SDK**:

```text
template = ResourceTemplate(
    uriTemplate = "kb://policies/{region}/{locale}/{documentId}",
    name = "policy-document",
    description = "Đọc chính sách theo khu vực và ngôn ngữ",
    mimeType = "text/markdown"
)

readHandler = (exchange, readRequest) -> {
    requestedUri = readRequest.uri
    document = policyResourceHandler.read(requestedUri, exchange.context)
    return ReadResourceResult(
        contents = [
            TextResourceContents(
                uri = requestedUri,
                mimeType = "text/markdown",
                text = document.markdown
            )
        ]
    )
}

mcpServer = createServer(transport)
    .enableResourcesCapability()
    .registerResourceTemplate(template, readHandler)
    .start()
```

Tên lớp thực tế thường liên quan đến `McpSchema.ResourceTemplate`, `McpSchema.ReadResourceRequest`, `McpSchema.ReadResourceResult` và các resource specification của SDK. **Hãy xem chữ ký đúng phiên bản** của `McpServer.sync(...)`/`McpServer.async(...)` hoặc tích hợp Spring AI MCP Server starter đang dùng để biết cách đưa handler vào server.

Khi server chạy trong Spring Boot, thông thường các lớp `PolicyService`, `PolicyResourceHandler` được quản lý bằng dependency injection. Nếu starter đã tự tạo MCP Server, đừng tùy tiện tạo một server SDK thứ hai cùng dùng một endpoint/STDIO pipe; chọn một cơ chế đăng ký nhất quán.

### Kiểm tra mức công bố

Một quy trình đơn giản:

- Khởi tạo MCP Client qua STDIO hoặc Streamable HTTP theo cấu hình.
- Xác minh server công bố resources capability phù hợp.
- Gọi `resources/templates/list`; kiểm tra xuất hiện template `kb://policies/{region}/{locale}/{documentId}`.
- Mở rộng URI thành một địa chỉ cụ thể và gọi `resources/read`.
- Kiểm tra response gồm URI, `mimeType` và nội dung đúng với quyền caller.

Một server có thể trả danh sách template thành công nhưng từ chối đọc một URI cụ thể vì biến URI không hợp lệ hoặc tài liệu chưa tồn tại. Đó là hành vi cần có, **không phải bằng chứng rằng template bị đăng ký sai**.

## 8. Đọc URI cụ thể bằng `resources/read`

Client gửi URI đã mở rộng:

```json
{
  "jsonrpc": "2.0",
  "id": 32,
  "method": "resources/read",
  "params": {
    "uri": "kb://policies/vn/vi-VN/refund-policy"
  }
}
```

Một response minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 32,
  "result": {
    "contents": [
      {
        "uri": "kb://policies/vn/vi-VN/refund-policy",
        "mimeType": "text/markdown",
        "text": "# Chính sách hoàn tiền\n\nÁp dụng cho đơn hàng đủ điều kiện."
      }
    ]
  }
}
```

Với resource văn bản, `contents` có thể chứa mục text và metadata tương ứng. Đối với dữ liệu nhị phân, MCP hỗ trợ các dạng contents khác theo phiên bản/khả năng, cần xác định MIME và cách biểu diễn đúng. Ví dụ của bài chỉ dùng **Markdown**, không pha trộn bytes của file PDF hoặc ảnh vào trường `text`.

### URI trả về phải nhất quán

Giả sử client yêu cầu `kb://policies/vn/vi-VN/refund-policy` nhưng server trả về contents với một URI khác. Client có thể nhầm nguồn hoặc cache sai. Handler cần bảo đảm **URI định danh tài nguyên và nội dung trả về khớp nhau**, hoặc công bố quy tắc canonicalization rõ ràng.

Nếu có chuyển hướng hoặc alias, cần có chiến lược nhất quán; không tự ý đổi region, locale hoặc tài liệu khi người dùng yêu cầu resource cụ thể. Một yêu cầu `locale=vi-VN` không nên âm thầm trả tài liệu tiếng Anh mà không ghi rõ cơ chế fallback.

### Trường hợp không tìm thấy

Khi `documentId` không tồn tại, tài liệu chưa được công bố hoặc caller không có quyền, server nên trả lỗi theo cơ chế MCP/SDK với thông điệp an toàn. Tránh trả văn bản “đây là tài liệu bí mật nên bạn không được xem” vì thông báo như vậy có thể tiết lộ sự tồn tại của dữ liệu.

Đối với kết quả được host dùng làm ngữ cảnh cho ChatClient, lỗi đọc phải được phân biệt với **tài liệu rỗng có chủ đích**; không tạo ra câu trả lời chắc chắn dựa trên dữ liệu chưa đọc thành công.

## 9. URI encoding, canonicalization và các rủi ro phổ biến

### 9.1. Dấu gạch chéo và path traversal

Giá trị `documentId=../private` có thể khiến server đọc ngoài thư mục dự kiến nếu dùng phép nối chuỗi thành đường dẫn. Việc mở rộng URI đúng cách không tự bảo đảm phần backend không bị path traversal; vẫn phải xác thực từng biến và xử lý bằng service được kiểm soát.

### 9.2. Percent encoding và double decoding

Một attacker có thể thử biểu diễn dấu `/` hoặc dấu chấm thông qua `%2F`, `%2e` hay nhiều tầng mã hóa. Nếu gateway decode một lần, SDK decode lần nữa, kết quả có thể khác so với chuỗi ban đầu. Vì vậy cần quy tắc nhất quán:

- Quy định dạng ký tự hợp lệ của biến trước khi cho client mở rộng URI.
- Parse URI tại server và kiểm tra **dạng raw** khi chính sách không cho percent encoding.
- Nếu có cho mã hóa, chỉ giải mã **một lần theo quy tắc định nghĩa trước**, chuẩn hóa rồi kiểm tra lại các dấu phân cách và giá trị.
- Không gửi giá trị chưa kiểm tra vào filesystem, SQL query string hay HTTP URL bên ngoài.

### 9.3. Unicode và chữ hoa/chữ thường

Tên hiển thị tài liệu có thể là `“Chính sách đổi trả”`, trong khi `documentId` dùng `refund-policy`. Nếu dùng Unicode trong URI, có thể xuất hiện nhiều cách biểu diễn văn bản tương đương; ứng dụng phải quy định normalize, case sensitivity và encoding rõ ràng. Không để hai URI có ý nghĩa cùng một tài liệu nhưng có chính sách quyền/cache khác nhau ngoài dự kiến.

### 9.4. SSRF do dùng URI làm URL ngoài

Một custom resource URI có thể được server nội bộ ánh xạ tới backend; nó không được mặc nhiên chuyển thành:

```java
// Không an toàn nếu caller có thể chọn host tùy ý.
httpClient.get().uri(userSuppliedUri);
```

Nếu template chứa `{host}` hoặc `{url}`, một caller có thể cố trỏ server tới địa chỉ mạng nội bộ nhạy cảm. Với resource thuộc kho chính sách, nên tra cứu qua khóa tài liệu trong service; hostname thực tế của backend phải đến từ **cấu hình server được tin cậy**.

### 9.5. Cache và phân quyền

URI giống nhau không có nghĩa mọi caller được nhận cùng dữ liệu: một server có thể phân quyền theo tenant hoặc vai trò. Nếu tài liệu phụ thuộc danh tính, cache phải có khóa/ranh giới quyền thích hợp và quy tắc vô hiệu hóa tương ứng. Tránh cache tài liệu riêng tư ở tầng chia sẻ chỉ dựa trên URI.

Đối với tài liệu công khai, cân nhắc đưa revision/version vào metadata hoặc URI nếu cần tính bất biến; nếu URI “current” thay đổi nội dung, client cần hiểu quy tắc cập nhật.

## 10. Versioning, thay đổi template và client cũ

Resource template là một phần của **hợp đồng công khai**. Một client cũ có thể lưu `uriTemplate`, quy tắc tạo URI hoặc URI tài liệu đã dùng trước đó.

| Thay đổi | Nguy cơ | Cách xử lý |
| --- | --- | --- |
| Thêm template mới cùng tồn tại với template cũ. | Thường thấp. | Giữ template cũ và kiểm quyền rõ. |
| Thêm tài liệu mới có `documentId` hợp lệ. | Thường thấp. | Kiểm tra dữ liệu và quyền trước khi công bố. |
| Đổi tên biến `documentId` thành `id` trong template đã dùng. | Có thể ảnh hưởng client tạo URI theo tên biến. | Giữ alias/adapter hoặc phát hành template mới. |
| Đổi thứ tự `{region}/{locale}`. | Phá vỡ URI cụ thể cũ. | Duy trì đường đọc cũ trong thời gian chuyển đổi. |
| Chuyển `mimeType` từ `text/markdown` sang `application/pdf`. | Có thể làm client cũ không đọc được. | Công bố resource/template khác hoặc phương án tương thích. |
| Thay ý nghĩa `region` từ thị trường kinh doanh sang tenant nội bộ. | Phá vỡ ngữ nghĩa và quyền. | Định nghĩa hợp đồng mới, không tái sử dụng trường cũ. |
| Thay tài liệu dưới cùng URI “current”. | Client có thể cache nội dung cũ. | Thiết kế revision, TTL, thông báo cập nhật khi được hỗ trợ. |
| Xóa template khi client còn dùng. | Client cũ không khám phá hoặc đọc URI cũ. | Theo dõi mức sử dụng và thông báo lộ trình ngừng hỗ trợ. |

MCP có các cơ chế thông báo thay đổi resources trong những tình huống và capabilities được hỗ trợ, chẳng hạn danh sách thay đổi hoặc tài nguyên được cập nhật. **Không giả định mọi SDK/client hỗ trợ tự động cập nhật cache**. Hãy xác định rõ phiên bản giao thức, cấu hình capabilities, notification và cách host refresh dữ liệu.

Khi cần thay đổi đáng kể, có thể công bố template mới, ví dụ:

```text
kb://policies/v2/{region}/{locale}/{documentId}
```

Sau đó giữ cách đọc v1 trong thời gian các client cũ còn được hỗ trợ. Việc đặt `v2` trong URI là **lựa chọn thiết kế ứng dụng**, không phải cơ chế đánh số phiên bản bắt buộc của MCP.

## 11. Ma trận kiểm thử resource template

Cần kiểm tra cả **khám phá template**, **mở rộng URI**, **xác thực/ủy quyền**, **nội dung phản hồi** và **tương thích client**. Unit test của parser là cần thiết nhưng chưa đủ; ít nhất một integration test nên đi qua MCP Client thật.

| Ca kiểm thử | URI hoặc thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Khám phá template | `resources/templates/list`. | Có đúng `uriTemplate`, tên, description, MIME type. |
| Đọc tài liệu hợp lệ | `kb://policies/vn/vi-VN/refund-policy`. | Trả `text/markdown` và nội dung đúng, được phép đọc. |
| Sai region | `kb://policies/us/vi-VN/refund-policy`. | Từ chối theo allowlist. |
| Sai cặp region/locale | `kb://policies/vn/en-SG/refund-policy`. | Từ chối theo quan hệ biến. |
| Thiếu segment | `kb://policies/vn/vi-VN`. | Từ chối vì URI không khớp template. |
| Thừa segment | `kb://policies/vn/vi-VN/x/y`. | Từ chối vì cấu trúc path sai. |
| Segment rỗng | `kb://policies/vn//refund-policy`. | Từ chối. |
| Query lạ | `kb://policies/vn/vi-VN/refund-policy?tenant=other`. | Từ chối nếu template không định nghĩa query. |
| Host khác | `kb://attacker/vn/vi-VN/refund-policy`. | Từ chối authority không hợp lệ. |
| Ký tự đặc biệt | `documentId=../secret`. | Từ chối, không đọc file ngoài phạm vi. |
| Encoded slash/dot | URI chứa `%2F` hoặc `%2e` trong segment. | Từ chối theo chính sách raw path của ví dụ. |
| ID rất dài | `documentId` vượt 64 ký tự. | Từ chối trước khi truy vấn backend. |
| ID đúng nhưng không tồn tại | `documentId` chưa có tài liệu. | Báo không tìm thấy an toàn; không tạo nội dung giả. |
| URI đúng nhưng caller ngoài quyền | Tài liệu tenant khác. | Từ chối tại service. |
| MIME sai | Backend trả nội dung không phải Markdown. | Không phát phản hồi với MIME type sai/giả. |
| Nội dung quá lớn | Backend trả tài liệu vượt giới hạn. | Báo lỗi hoặc chia nội dung theo thiết kế được hỗ trợ. |
| Client cũ | Client dùng URI/template v1 khi server thêm v2. | Đường v1 còn hoạt động trong thời gian cam kết. |
| Resource bị sửa | Cùng URI nhưng revision thay đổi. | Host xử lý cập nhật/cache theo chính sách. |

### Ví dụ kịch bản tích hợp

```text
Given: MCP Server công bố template
       "kb://policies/{region}/{locale}/{documentId}"
And:   MCP Client đã hoàn tất initialize

When:  Client gọi resources/templates/list
Then:  tìm được template trên với mimeType = text/markdown

When:  Client gọi resources/read cho
       "kb://policies/vn/vi-VN/refund-policy"
Then:  server kiểm parse URI và quyền đọc của caller
And:   response contents có URI và MIME phù hợp
And:   phần text là tài liệu được phép công bố

When:  Client gọi URI chứa "%2F" trong documentId
Then:  request bị từ chối có kiểm soát
And:   service không tra cứu đường dẫn ngoài hợp đồng

When:  Caller không có quyền truy cập tài liệu
Then:  không lộ nội dung hoặc thông tin tài liệu nội bộ
```

Đây là mô tả hành vi kiểm thử, không phải mã chạy trực tiếp. Kiểm thử hệ thống thật nên tạo MCP Client phù hợp transport STDIO hoặc Streamable HTTP đã triển khai, gọi đúng `initialize`, `resources/templates/list` và `resources/read`, đồng thời đo kết quả/nhật ký mà không để lộ secret.

## 12. Thực hành thiết kế một template thứ hai

Một hệ thống hỗ trợ kỹ thuật muốn công bố cấu hình sản phẩm theo **dòng sản phẩm**, **phiên bản firmware** và **loại tài liệu**. Hãy thiết kế template:

```text
device-docs://catalog/{model}/{firmware}/{docType}
```

Yêu cầu nghiệp vụ:

- `model`: mã sản phẩm theo danh mục đã phát hành, không nhận file path.
- `firmware`: phiên bản hợp lệ do hệ thống quản lý, không nhận chuỗi không giới hạn.
- `docType`: một trong `manual`, `troubleshooting`, `release-notes`.
- Nội dung được trả về là Markdown hoặc một MIME type khác được định nghĩa rõ.
- Một số tài liệu chỉ dành cho nhân viên hỗ trợ; cần kiểm quyền theo caller.

**Bài tập:**

1. Viết response `resources/templates/list` cho template trên, gồm `uriTemplate`, `name`, `description` và `mimeType`.
2. Cho ba URI cụ thể hợp lệ và ba URI sai, trong đó ít nhất một URI sai vì path traversal hoặc percent encoding.
3. Thiết kế Java parser kiểm đúng scheme/authority/số đoạn/giá trị cho phép.
4. Phác thảo `resources/read` handler: lấy URI, parse, kiểm principal, truy vấn repository theo khóa nghiệp vụ, trả content.
5. Giải thích vì sao `firmware` được phép có dấu chấm theo định dạng phiên bản nhưng không thể dùng một biểu thức `.*` không giới hạn rồi nối thẳng sang đường dẫn file.
6. Nêu chiến lược khi firmware mới có cách đặt version khác và client cũ vẫn đang dùng template trước đó.
7. Thiết kế tối thiểu bốn integration tests, bao gồm một ca từ chối theo quyền và một ca kiểm tra MIME.

**Tiêu chí đạt:** resource template được công bố đúng; URI cụ thể có thể đọc qua `resources/read`; biến được kiểm tra ở server; quyền theo người dùng/tenant được áp dụng tại service; sai URI không trở thành truy cập file hoặc network ngoài phạm vi.

## Ghi nhớ

**MCP resource template công bố một họ tài nguyên bằng `uriTemplate`; MCP Client khám phá qua `resources/templates/list` rồi đọc một URI cụ thể qua `resources/read`.** Các giá trị thay vào template phải được xem là dữ liệu đầu vào không đáng tin: kiểm tra **URI tổng thể, số đoạn, ký tự, enum miền nghiệp vụ, quan hệ giữa biến, quyền truy cập và dữ liệu trả về**. Trong Spring AI MCP, lớp đăng ký resource chỉ công bố khả năng; parser/handler và service nghiệp vụ chịu trách nhiệm bảo đảm mỗi URI được mở rộng dẫn tới **đúng tài liệu, đúng quyền và đúng định dạng**.
