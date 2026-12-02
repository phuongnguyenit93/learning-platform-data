# Tích hợp MCP hoặc giao thức mới theo tài liệu phiên bản

## 1. Mục tiêu và phạm vi

Model Context Protocol (MCP) cho phép ứng dụng AI truy cập công cụ và nguồn dữ liệu qua một giao thức chung. Khi một MCP server có thể đọc hồ sơ khách hàng, tra cứu đơn hàng hoặc thực hiện hoàn tiền, việc kết nối thành công mới là bước đầu. Hệ thống còn phải xác định ai cấp quyền, token dành cho dịch vụ nào, người dùng được gọi công cụ nào và quyền đó hết hiệu lực khi nào.

Trong kiến trúc này, Keycloak cung cấp nền tảng danh tính tập trung: realm, người dùng, group, role, đăng nhập, MFA và phiên. Bài học tập trung vào cách đặt nền tảng đó vào luồng ủy quyền của MCP qua HTTP, đồng thời xây dựng phương pháp đánh giá những giao thức mới theo đúng phiên bản. Các ví dụ dùng HTTP, JSON và mã giả, áp dụng độc lập với ngôn ngữ hay framework của ứng dụng.

Sau bài học, người học có thể:

- Phân chia trách nhiệm giữa MCP client, MCP server và Keycloak.
- Đọc ma trận tương thích, phân biệt hỗ trợ chính thức với tính năng thử nghiệm.
- Thiết kế discovery, Authorization Code với PKCE, audience và scope cho một MCP server.
- Chọn đăng ký client trước, Client ID Metadata Documents hoặc Dynamic Client Registration phù hợp.
- Xây dựng kiểm thử liên thông và phương án vận hành trước khi mở quyền cho công cụ thực tế.

**Mốc tài liệu:** bài đối chiếu tài liệu chính thức ngày 30/11/2026; trang release notes đang có Keycloak 26.8.0. Ví dụ chọn MCP `2026-07-28`. Đây là mốc của bài, không phải cam kết rằng mọi bản Keycloak 26.x hay mọi MCP client đều có cùng khả năng. Khi triển khai, ghi lại chính xác phiên bản Keycloak, SDK, client và feature flags đã kiểm chứng. [Release notes Keycloak](https://www.keycloak.org/docs/latest/release_notes/index.html)

## 2. Phân định đúng các vai trò

| Thành phần | Trách nhiệm trong ví dụ | Không nên suy diễn |
| --- | --- | --- |
| Người dùng | Đăng nhập và cho phép ứng dụng thực hiện tác vụ trong phạm vi được cấp | Đăng nhập thành công không đồng nghĩa có mọi quyền nghiệp vụ |
| MCP client | Khám phá cơ chế ủy quyền, khởi tạo luồng OAuth, giữ token và gọi MCP server | Ứng dụng desktop không giữ được một client secret dùng chung một cách đáng tin cậy |
| Keycloak | Xác thực danh tính, áp dụng chính sách đăng nhập, cấp token | Bật một feature flag không tạo ra endpoint công cụ nghiệp vụ |
| MCP server | Cung cấp công cụ, xác minh token, kiểm tra quyền và quyền sở hữu dữ liệu | Nhận một JWT có chữ ký hợp lệ chưa đủ để cho phép hành động |
| API phía sau | Bảo vệ dữ liệu và hành động thuộc miền nghiệp vụ | Không mặc nhiên chấp nhận token vốn chỉ dành cho MCP server |

MCP server được bảo vệ đóng vai trò OAuth resource server; MCP client là OAuth client; Keycloak đảm nhiệm authorization server. Phần authorization của MCP áp dụng cho HTTP. Với `stdio`, mô hình cấp credentials thuộc môi trường chạy cục bộ và không được bê nguyên sơ đồ OAuth qua HTTP sang áp dụng. [Vai trò và phạm vi MCP Authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as MCP client
    participant M as MCP server
    participant K as Keycloak
    C->>M: Yêu cầu được bảo vệ, chưa có token
    M-->>C: 401 + địa chỉ metadata của resource
    C->>M: Đọc Protected Resource Metadata
    M-->>C: Resource URI + authorization_servers
    C->>K: Đọc metadata của authorization server
    K-->>C: Issuer, endpoints và khả năng OAuth
    C->>K: Authorization Code + PKCE + resource + scope
    K->>U: Đăng nhập, MFA và chấp thuận theo cấu hình
    K-->>C: Authorization code qua redirect đã đăng ký
    C->>K: Đổi code với code_verifier và resource
    K-->>C: Access token
    C->>M: Yêu cầu MCP + Bearer access token
    M->>M: Kiểm tra token và quyền nghiệp vụ
    M-->>C: Kết quả trong phạm vi được phép
```

Sơ đồ đã lược bớt các thông điệp khởi tạo MCP để làm rõ ủy quyền. Khi hiện thực, SDK vẫn phải thực hiện lifecycle và transport đúng phiên bản MCP đã chọn.

## 3. Đọc ma trận phiên bản trước khi cấu hình

Một câu như “Keycloak hỗ trợ MCP” chưa đủ cho quyết định triển khai. Cần hỏi: phiên bản MCP nào, yêu cầu bắt buộc nào, khả năng nào của Keycloak đang bật và client thực tế có dùng được chúng hay không?

Tại mốc tài liệu của bài, hướng dẫn Keycloak phân loại:

| Phiên bản MCP | Mức tương thích được hướng dẫn Keycloak công bố |
| --- | --- |
| `2025-03-26` | Supported |
| `2025-06-18` | Experimental |
| `2025-11-25` | Experimental |
| `2026-07-28` | Experimental |

`resource-indicators` và `cimd` được hướng dẫn MCP của Keycloak đánh dấu experimental. RFC 9728 thuộc trách nhiệm MCP server. [Ma trận tương thích Keycloak–MCP](https://www.keycloak.org/securing-apps/mcp-authz-server)

Đọc các từ khóa chuẩn một cách chính xác:

- **MUST**: yêu cầu bắt buộc của phiên bản giao thức.
- **SHOULD**: kỳ vọng mạnh; cần hiểu lý do và hệ quả trước khi chọn ngoại lệ.
- **MAY**: khả năng tùy chọn; không thể giả định hai sản phẩm đều triển khai.

Một thử nghiệm chỉ chứng minh người dùng đăng nhập và gọi được công cụ chưa chứng minh toàn bộ yêu cầu của giao thức đã được đáp ứng. Ngược lại, việc một khả năng đang experimental cũng không có nghĩa luồng thử nghiệm chắc chắn thất bại. Nó làm thay đổi mức bảo đảm và cách quản lý thay đổi của hệ thống.

Khi dùng feature flags, chỉ bật tính năng cần thiết và lưu cấu hình cùng bản triển khai. Keycloak cho phép chọn tên feature có phiên bản; tên không gắn phiên bản có thể được ánh xạ khác sau khi nâng cấp. Không dùng việc bật hàng loạt tính năng preview như một cách xử lý thiếu khả năng chưa xác định. [Cơ chế feature và versioning](https://www.keycloak.org/server/features)

## 4. Bài toán mẫu: trợ lý tra cứu đơn hàng

Doanh nghiệp muốn một ứng dụng trợ lý tra cứu đơn hàng của nhân viên hỗ trợ. Một số nhân viên có thêm quyền hoàn tiền. Nhóm hạ tầng giữ Keycloak làm nơi quản lý danh tính, còn nhóm nghiệp vụ vận hành MCP server.

Các định danh giả định của bài:

| Thuộc tính | Giá trị mẫu | Ý nghĩa |
| --- | --- | --- |
| Realm | `workforce` | Miền danh tính của nhân viên |
| Issuer | `https://sso.example.com/realms/workforce` | Nơi phát hành token được tin cậy |
| MCP resource URI | `https://orders-tools.example.com/mcp` | Tài nguyên mà client xin quyền truy cập |
| Client đại diện resource server | `orders-mcp-resource` | Đối tượng cấu hình trong Keycloak |
| MCP client đăng ký trước | `support-assistant` | Ứng dụng khởi tạo OAuth |
| Redirect URI | `https://assistant.example.com/oauth/callback` | Nơi nhận authorization code |
| Scope đọc | `orders:read` | Quyền yêu cầu đọc dữ liệu |
| Scope hoàn tiền | `orders:refund` | Quyền yêu cầu thao tác hoàn tiền |

Đây là tên do hệ thống mẫu tự thiết kế, không phải scope chuẩn bắt buộc của MCP. Tên client trong Keycloak, URL tài nguyên và audience là những khái niệm khác nhau dù có thể được cấu hình liên hệ với nhau.

Thiết kế phân quyền ban đầu:

| Hành động | Điều kiện tối thiểu trong ví dụ |
| --- | --- |
| `get_order` | Token dành cho MCP server, có `orders:read`, người dùng được phép xem đơn hàng thuộc tenant tương ứng |
| `refund_order` | Các điều kiện nhận diện hợp lệ, có `orders:refund`, role nghiệp vụ cho phép hoàn tiền, đơn hàng đáp ứng quy tắc tài chính |

Group giúp quản trị tập hợp nhân viên; role thể hiện một số quyền nghiệp vụ; scope thể hiện phạm vi cấp cho lần truy cập của ứng dụng. Không dùng chúng thay thế hoàn toàn cho nhau. Một scope có mặt trong token không tự chứng minh người dùng được hoàn tiền mọi đơn hàng.

## 5. Discovery gồm hai loại metadata

### 5.1. Metadata của tài nguyên tại MCP server

Ví dụ tài liệu Protected Resource Metadata do MCP server hoặc lớp bảo vệ phía trước nó phục vụ:

```http
GET /.well-known/oauth-protected-resource HTTP/1.1
Host: orders-tools.example.com
```

```json
{
  "resource": "https://orders-tools.example.com/mcp",
  "authorization_servers": [
    "https://sso.example.com/realms/workforce"
  ],
  "scopes_supported": [
    "orders:read",
    "orders:refund"
  ],
  "bearer_methods_supported": ["header"]
}
```

Các URL trong tài liệu này là ví dụ thiết kế. `resource` phải nhất quán với tài nguyên được bảo vệ; `authorization_servers` chứa issuer được chấp nhận, không phải token endpoint hay trang đăng nhập. Metadata công khai mô tả cách xin quyền; nó không chứa credentials và không cấp quyền truy cập dữ liệu. [OAuth Protected Resource Metadata, RFC 9728](https://datatracker.ietf.org/doc/html/rfc9728)

Một challenge giúp client tìm metadata:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer resource_metadata="https://orders-tools.example.com/.well-known/oauth-protected-resource", scope="orders:read"
Cache-Control: no-store
```

Với tài nguyên có path, không tự nối `/.well-known` vào cuối URL. Discovery phải theo quy tắc của phiên bản MCP và RFC tương ứng. MCP hiện mô tả cả cách tìm từ header lẫn well-known URI; client cần xử lý chúng theo thứ tự quy định. [Authorization Server Discovery của MCP](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/authorization-server-discovery)

### 5.2. Metadata của máy chủ ủy quyền tại Keycloak

Keycloak có OIDC Discovery theo realm:

```text
https://sso.example.com/realms/workforce/.well-known/openid-configuration
```

Client đọc các trường như `issuer`, `authorization_endpoint`, `token_endpoint`, `jwks_uri`, các phương thức xác thực token endpoint và phương thức PKCE được công bố. Tránh cố định các endpoint bằng cách suy đoán từ URL nội bộ, nhất là khi có reverse proxy hoặc một path gốc được cấu hình riêng. [Các endpoint OIDC của Keycloak](https://www.keycloak.org/securing-apps/oidc-layers)

Authorization Server Metadata theo RFC 8414 mô tả endpoint và khả năng của authorization server. Khi issuer có path, vị trí well-known của RFC 8414 có quy tắc riêng; không mặc định nó giống vị trí well-known của OIDC. [OAuth Authorization Server Metadata, RFC 8414](https://datatracker.ietf.org/doc/html/rfc8414)

Đối với triển khai mẫu, nhóm cần kiểm chứng ba điều riêng biệt:

1. Tài liệu resource trỏ đúng issuer công khai.
2. Tài liệu của issuer trả đúng `issuer` và những endpoint truy cập được từ vị trí MCP client.
3. MCP client hỗ trợ cơ chế discovery mà phiên bản giao thức yêu cầu.

Discovery thành công không biến issuer vừa đọc thành issuer được tin cậy cho mọi hệ thống. Trust policy của môi trường vẫn phải giới hạn các máy chủ và tài nguyên được phép kết nối.

## 6. Cấu hình mẫu với client đăng ký trước

Cách đăng ký trước phù hợp với thử nghiệm nội bộ có một ứng dụng đã biết. Nó giúp tách lỗi discovery, token và phân quyền khỏi lỗi đăng ký client động.

### 6.1. Chuẩn bị realm và ứng dụng

Trong realm `workforce`, tạo một OIDC client `support-assistant` dùng Authorization Code. Đăng ký chính xác redirect URI mẫu; yêu cầu PKCE `S256`. Nếu đó là ứng dụng có backend giữ bí mật, cấu hình client authentication phù hợp và giữ credentials ở backend. Nếu là ứng dụng desktop hoặc mã chạy hoàn toàn trên máy người dùng, chọn mô hình public client tương ứng.

Tạo các client scope cần thiết, liên kết với client và kiểm tra phạm vi xuất hiện trong access token. Với scope tùy chọn, client phải yêu cầu scope đó. Chỉ đưa scope cần thiết vào lần truy cập; tách luồng đọc thông thường khỏi quyền hoàn tiền nếu trải nghiệm ứng dụng cho phép.

Client scopes và protocol mappers của Keycloak quyết định dữ liệu phát hành trong token. Audience mapper có thể thêm audience của dịch vụ; resource server vẫn phải tự kiểm tra audience nhận được. Có thể dùng chức năng Evaluate để quan sát token dự kiến của một tổ hợp user, client và scope. [Client scopes và audience của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_client_scopes)

### 6.2. Xử lý `resource` theo hướng dẫn phiên bản

Ví dụ sau chỉ bổ sung feature cho môi trường đã có cấu hình database, hostname và TLS phù hợp:

```text
bin/kc.sh start --features=resource-indicators
```

Trên Windows dùng `bin\kc.bat` tương ứng. Đây là cấu hình thử nghiệm theo mốc tài liệu, không phải lệnh dựng một hệ thống production hoàn chỉnh.

Trong cấu hình client đại diện MCP server, thuộc tính cần đối chiếu là:

```json
{
  "clientId": "orders-mcp-resource",
  "protocol": "openid-connect",
  "attributes": {
    "resource_url": "https://orders-tools.example.com/mcp"
  }
}
```

Đây là một mảnh ClientRepresentation để giải thích cấu hình, không phải file realm import đầy đủ. Với client đăng ký trước, cấu hình Audience mapper của client gọi trỏ tới resource-server client. Khi xử lý `resource`, Keycloak kiểm tra URI đã cấu hình; URI không hợp lệ dẫn tới `invalid_target`. `resource` ở token request phải khớp authorization request. [Thiết lập Resource Indicators trong Keycloak](https://www.keycloak.org/securing-apps/mcp-authz-server)

Không suy rằng bật flag sẽ tự cấu hình mọi quan hệ audience, scope hoặc bắt buộc mọi request phải có `resource`. Nhóm triển khai phải xem request thực tế và token thực tế.

### 6.3. Nếu phiên bản chưa xử lý Resource Indicators

Có thể thiết kế client scope với audience cố định để token chỉ dùng được ở MCP server đã chọn. Đây là một biện pháp giới hạn token hữu ích, nhưng phải ghi rõ giới hạn: ánh xạ scope sang audience không chứng minh authorization server đã thực thi RFC 8707.

Nếu phiên bản MCP đang dùng yêu cầu client gửi `resource`, không bỏ tham số này ở client để làm cho bản tích hợp cũ chạy được. Cũng không bỏ kiểm tra `aud` tại MCP server. Các lựa chọn có thể xem xét là nâng cấp, dùng một lớp authorization broker thực sự triển khai phần còn thiếu, hoặc giới hạn hệ thống ở môi trường thử nghiệm với ngoại lệ được mô tả rõ. Broker thêm một ranh giới tin cậy và công việc vận hành; nó cần được đánh giá như một thành phần danh tính.

## 7. Quan sát luồng Authorization Code với PKCE

### 7.1. Authorization request

Ví dụ các tham số trước khi URL-encode:

```text
response_type=code
client_id=support-assistant
redirect_uri=https://assistant.example.com/oauth/callback
scope=openid orders:read
state=<giá-trị-ngẫu-nhiên-gắn-với-lần-khởi-tạo>
code_challenge=<BASE64URL-SHA256-của-code_verifier>
code_challenge_method=S256
resource=https://orders-tools.example.com/mcp
```

`openid` được thêm vì ứng dụng mẫu cũng cần đăng nhập OIDC. Truy cập MCP được bảo vệ dùng access token; ID token phục vụ ứng dụng đăng nhập và không được thay vào chỗ access token của resource server.

Với PKCE, client tạo `code_verifier` riêng cho giao dịch, gửi giá trị biến đổi ở bước authorization và chứng minh sở hữu verifier khi đổi code. PKCE giảm rủi ro kẻ khác lấy authorization code rồi đổi lấy token. Nó không thay thế kiểm tra callback, quản lý giao dịch đăng nhập hoặc bảo vệ token sau khi được cấp. [PKCE, RFC 7636](https://datatracker.ietf.org/doc/html/rfc7636)

### 7.2. Token request

Mẫu HTTP đã lược bỏ dữ liệu động và rút gọn bằng cách xuống dòng phần form cho dễ đọc; request thực tế phải dùng form URL-encoded đúng chuẩn:

```http
POST /realms/workforce/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

 grant_type=authorization_code
 &client_id=support-assistant
 &code=<authorization-code>
 &redirect_uri=https%3A%2F%2Fassistant.example.com%2Foauth%2Fcallback
 &code_verifier=<verifier-của-cùng-giao-dịch>
 &resource=https%3A%2F%2Forders-tools.example.com%2Fmcp
```

Mẫu minh họa public client; confidential client phải bổ sung cơ chế xác thực token endpoint đã đăng ký. Không sao chép client secret vào MCP config được phân phối cho người dùng.

`resource` trả lời câu hỏi token nhằm truy cập tài nguyên nào; `scope` mô tả phạm vi truy cập yêu cầu. Đây là hai trục khác nhau. Một giá trị `resource` đúng không tự cấp quyền hoàn tiền, và `orders:read` không tự chỉ định dịch vụ nhận token. [Resource Indicators, RFC 8707](https://datatracker.ietf.org/doc/html/rfc8707)

### 7.3. Access token mong đợi

Payload sau là dữ liệu minh họa sau khi xác minh JWT, không phải token có thể sử dụng:

```json
{
  "iss": "https://sso.example.com/realms/workforce",
  "sub": "user-42",
  "aud": "https://orders-tools.example.com/mcp",
  "scope": "openid orders:read",
  "tenant_id": "tenant-a"
}
```

Token thật còn có thời hạn, chữ ký và các claim theo cấu hình. `tenant_id` là claim do hệ thống mẫu thiết kế; cần một nguồn dữ liệu đáng tin cậy và mapper được quản trị. Không cho client tự gửi tenant rồi biến nó thành claim tin cậy mà không đối chiếu quyền thành viên.

Không đánh giá bảo mật bằng việc decode payload rồi thấy các trường có vẻ đúng. Việc decode chỉ giúp quan sát; xác minh là một bước xử lý khác.

## 8. MCP server phải kiểm tra cả token lẫn hành động

Có thể tổ chức xử lý thành hai bước rõ ràng:

```text
verify_access_token(request):
    lấy Bearer token từ Authorization header
    xác minh bằng thư viện OAuth/JWT đã được duy trì
    chỉ dùng issuer và nguồn khóa nằm trong cấu hình tin cậy
    kiểm tra thuật toán được cho phép, chữ ký, exp và nbf nếu có
    kiểm tra iss bằng issuer được cấu hình
    kiểm tra aud chứa đúng resource URI của MCP server
    trả về ngữ cảnh danh tính đã được xác minh

authorize_tool(identity, tool_name, arguments):
    tìm chính sách cho tool_name từ cấu hình phía server
    kiểm tra scope đã được cấp và role nghiệp vụ cần thiết
    xác định tenant và quyền đối với đối tượng từ dữ liệu tin cậy
    kiểm tra trạng thái nghiệp vụ của thao tác
    chỉ thực thi khi tất cả điều kiện đều đạt
```

Đây là mã giả kiến trúc, không phải hướng dẫn tự viết bộ xác minh mật mã. Cache JWKS cần hỗ trợ việc xoay khóa và giới hạn truy xuất lại; không lấy URL khóa tùy ý từ một token chưa xác minh. Đồng hồ và độ lệch thời gian cho phép phải được kiểm soát.

Một số quyết định quan trọng của hệ thống mẫu:

- `aud` có thể là một chuỗi hoặc mảng; thư viện phải kiểm tra đúng tập giá trị theo hợp đồng. `azp` hoặc `client_id` không thay thế audience.
- Tên tool và scope cần thiết do server ánh xạ; đối số `required_scope` do client cung cấp không được quyết định quyền.
- Yêu cầu `get_order(order_id=...)` phải kiểm tra quyền trên đơn hàng cụ thể, kể cả khi đã có `orders:read`.
- MCP session identifier giúp quản lý phiên transport; nó không thay cho access token.
- Token phải được kiểm tra trên các HTTP request được bảo vệ, không chỉ ở lần thiết lập kết nối đầu tiên.

Không có token hoặc token không hợp lệ thường dẫn tới `401`; có danh tính hợp lệ nhưng thiếu scope có thể dẫn tới `403` và Bearer challenge thích hợp. Với lỗi phát sinh ở cấp tool, dùng hình thức phản hồi mà phiên bản MCP và SDK hỗ trợ. Client không nên tự lặp đăng nhập vô hạn khi nguyên nhân là quyền nghiệp vụ bị từ chối. [Token usage và xử lý lỗi của MCP](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)

OAuth chỉ giúp giới hạn điều ứng dụng được phép yêu cầu. Nó không bảo đảm mô hình AI diễn giải đúng ý người dùng. Với hành động như hoàn tiền, quy tắc hạn mức, kiểm tra dữ liệu và xác nhận nghiệp vụ phải tồn tại ở lớp ứng dụng theo mức rủi ro của sản phẩm.

## 9. Chọn cơ chế nhận diện và đăng ký MCP client

### 9.1. Đăng ký trước

Phù hợp khi tổ chức kiểm soát ứng dụng và đã biết redirect URI, cách xác thực client, phạm vi truy cập. Đổi lại, mỗi ứng dụng mới cần được đưa vào quy trình quản trị. Đây thường là cách dễ quan sát cho thử nghiệm tích hợp đầu tiên.

### 9.2. Client ID Metadata Documents — CIMD

Với CIMD, `client_id` là URL HTTPS của một tài liệu metadata. Authorization server dùng tài liệu đó để tìm cấu hình client thay vì đòi hỏi trước một client ID dạng tên nội bộ. URL này không phải access token và bản thân tài liệu công khai không chứng minh ứng dụng được cấp mọi quyền. [Client Registration của MCP](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/client-registration)

Ví dụ tài liệu do một ứng dụng mẫu công bố:

```json
{
  "client_id": "https://assistant.example.com/oauth/client-metadata.json",
  "client_name": "Support Assistant",
  "redirect_uris": [
    "https://assistant.example.com/oauth/callback"
  ],
  "grant_types": ["authorization_code"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "none"
}
```

Đây là ví dụ public client, chỉ phù hợp khi ứng dụng và authorization server đều hỗ trợ đúng hợp đồng CIMD đã chọn. Cần kiểm tra các trường bắt buộc của draft và chính sách phía server tại phiên bản triển khai.

Trong Keycloak, đường tích hợp CIMD cần feature `cimd` và client policy/profile tương ứng; tên executor là `client-id-metadata-document`. Với Resource Indicators, cấu hình danh sách resource URI được phép trong executor. [Cấu hình CIMD trong hướng dẫn Keycloak](https://www.keycloak.org/securing-apps/mcp-authz-server)

Nhóm triển khai nên ghi lại riêng:

| Chính sách | Câu hỏi cần trả lời |
| --- | --- |
| URL được tin cậy | Tổ chức chấp nhận tài liệu metadata từ nhà phát hành nào? |
| Redirect URI | Callback có khớp metadata và mô hình ứng dụng không? |
| Truy xuất metadata | Có ngăn kết nối tới mạng nội bộ, địa chỉ nhạy cảm và redirect ngoài chính sách không? |
| Cache | Khi metadata hoặc redirect thay đổi, bao lâu cấu hình mới được nhìn thấy? |
| Resource | Client chỉ được xin token cho MCP server nào? |
| Scope | Quyền nào ứng dụng được yêu cầu, và người dùng nào thực sự được cấp? |

Với ứng dụng desktop có callback loopback, hostname của callback có thể khác hostname tài liệu metadata. Phải đọc hướng dẫn riêng của client và kiểm tra cơ chế callback; không mở rộng toàn bộ danh sách URL tin cậy để xử lý một lỗi redirect chưa rõ nguyên nhân.

### 9.3. Dynamic Client Registration — DCR

DCR gửi yêu cầu đăng ký tới registration endpoint để nhận cấu hình client. Cơ chế này khác CIMD. MCP `2026-07-28` giữ DCR cho tương thích ngược và đã đánh dấu deprecated. Không tự động chọn DCR chỉ vì một SDK cũ làm như vậy. [Các lựa chọn đăng ký MCP client](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/client-registration)

Nếu vẫn cần DCR, phải xác định ai được đăng ký, những scope nào được phép, giới hạn số client và cách dọn client không còn sử dụng. Việc sửa CORS có thể cho trình duyệt gửi request được, nhưng không thay thế chính sách cho phép đăng ký. Quan sát riêng lỗi trình duyệt, lỗi chính sách registration và lỗi authorization để tránh giải quyết nhầm lớp.

## 10. Kết nối tới API phía sau và nhiều tenant

### 10.1. Không chuyển nguyên token sang mọi dịch vụ

Giả sử token chỉ có audience `https://orders-tools.example.com/mcp`. MCP server không được coi token đó là quyền gọi một API thanh toán có audience khác. API thanh toán cũng phải từ chối token không dành cho nó.

Một kiến trúc có thể dùng token exchange hoặc cơ chế ủy quyền phía sau đã được thiết kế riêng để lấy token dành cho API đích. Trước khi chọn, kiểm tra phiên bản Keycloak, loại exchange, client được phép, scope và cách bảo toàn danh tính người dùng. Nếu dùng service account, cần hiểu quyền thực thi lúc này có thể là quyền của dịch vụ và phải ràng buộc riêng với người dùng gốc.

Không biến một credential quản trị mạnh thành công cụ giải quyết mọi lỗi token ở MCP server. Ranh giới giữa công cụ đọc đơn hàng và quản trị realm phải được giữ rõ trong thiết kế.

Token passthrough và confused deputy là các rủi ro MCP đã được tài liệu chính thức phân tích. Một MCP server nhận yêu cầu từ client cần kiểm soát quyền của chính client và người dùng trước khi dùng quyền của mình ở hệ thống khác. [MCP Security Best Practices](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices)

### 10.2. Chọn ranh giới tenant

Nếu nhiều tenant dùng chung realm, cần một cách xác định tenant có nguồn đáng tin cậy và kiểm tra quyền thành viên cho từng hành động. Không coi `tenant_id` trong đối số tool là tenant đã được xác thực.

Nếu mỗi tenant có realm riêng, mỗi realm có issuer riêng. MCP server cần ánh xạ issuer được cho phép tới chính sách và nguồn khóa đúng. Không đọc `iss` tùy ý trong token rồi tự tải discovery từ bất kỳ URL nào xuất hiện ở đó.

Bài toán nâng cao nằm ở sự thống nhất của ba lớp:

```text
issuer được tin cậy
    -> danh tính và tenant được xác minh
        -> quyền trên tài nguyên nghiệp vụ cụ thể
```

Tách hai issuer nhưng dùng chung một bảng dữ liệu không tự tạo ra cách ly tenant. Ngược lại, một realm chung vẫn có thể cung cấp cách ly nghiệp vụ nếu chính sách và việc kiểm tra đối tượng được thiết kế, thực thi và kiểm thử đầy đủ.

## 11. Kiểm thử liên thông theo các bất biến

Không chỉ thử luồng thành công. Hãy dùng một tenant thử nghiệm và dữ liệu tổng hợp để kiểm tra các điều kiện mà hệ thống phải luôn duy trì.

| Tình huống | Kết quả cần quan sát |
| --- | --- |
| Thiếu Bearer token | Request được bảo vệ bị từ chối, client tìm được metadata từ challenge |
| Chữ ký sai hoặc token hết hạn | Bị từ chối trước khi tool chạy |
| Issuer của realm khác | Bị từ chối nếu issuer đó không nằm trong chính sách của resource |
| Token của MCP server A gửi sang server B | B bị từ chối do audience không phù hợp |
| `resource` không được cấu hình | Đường Resource Indicators đang bật trả lỗi phù hợp, không cấp token cho URL tùy ý |
| Authorization request và token request khác `resource` | Không hoàn tất đổi code theo hợp đồng cấu hình |
| Client bỏ `resource` | Đánh dấu không đạt yêu cầu client của profile MCP đã chọn; không chỉ nhìn việc đăng nhập có chạy hay không |
| Thiếu `orders:refund` | Công cụ hoàn tiền bị chặn |
| Đủ scope nhưng đơn hàng thuộc tenant khác | Bị chặn tại chính sách dữ liệu |
| Code đã dùng hoặc PKCE verifier sai | Không đổi code lấy token được |
| Redirect URI ngoài đăng ký/metadata được chấp nhận | Không phát code về địa chỉ đó |
| URL metadata client ngoài chính sách | Không được dùng để mở rộng phạm vi tin cậy |
| Khóa ký được xoay | Token hợp lệ tiếp tục xác minh theo thời gian và chính sách chuyển khóa đã định |
| Người dùng bị thu hồi quyền | Đo thời gian hệ thống còn chấp nhận quyền cũ theo thiết kế token và phiên |

Hàng cuối đặc biệt dễ bị hiểu sai. Access token JWT được xác minh cục bộ có thể tiếp tục được chấp nhận tới khi hết hạn. Đăng xuất hoặc sửa role không tự thông báo cho mọi resource server rằng phải xóa mọi JWT đã phát hành. Nếu sản phẩm cần thu hồi nhanh hơn, phải thiết kế thời hạn token, kiểm tra trạng thái hoặc cơ chế thu hồi phù hợp và đo hành vi thực tế.

Lưu chứng cứ thử nghiệm bằng mã lỗi, phiên bản, cấu hình liên quan và correlation ID. Không đưa access token, refresh token, authorization code, client secret hoặc toàn bộ dữ liệu khách hàng vào log hay báo cáo.

## 12. Vận hành và chẩn đoán

| Hiện tượng | Hướng kiểm tra đầu tiên |
| --- | --- |
| Client liên tục báo cần đăng nhập | Discovery, challenge, callback và cache token của client |
| Đăng nhập xong nhưng MCP trả `401` | Issuer, audience, thời hạn, nguồn khóa và loại token |
| Trả `invalid_target` | URI `resource`, cấu hình resource server và sự nhất quán giữa hai request OAuth |
| Đọc được nhưng thao tác nhạy cảm bị chặn | Scope đã cấp, role, quyền đối tượng và quy tắc nghiệp vụ |
| Chỉ trình duyệt gặp lỗi | CORS tại đúng endpoint và origin thực tế; không suy thành lỗi JWT |
| CIMD không được chấp nhận | Feature, policy/profile, URL metadata và điều kiện tin cậy |
| Chỉ lỗi sau nâng cấp | Feature flags, thay đổi mặc định, version SDK và dữ liệu metadata đang cache |
| Chỉ lỗi ở một node | Đồng hồ, cấu hình issuer/hostname, khóa và đường mạng của node đó |

Giám sát nên trả lời được “lỗi ở bước nào” mà không lộ credentials: discovery, authorization, đổi code, xác minh token hay kiểm tra quyền tool. Đối với tool ghi dữ liệu, ghi lại danh tính đã xác minh, client, tenant, tên thao tác, đối tượng và kết quả theo chính sách lưu trữ của tổ chức.

MFA thuộc luồng xác thực do Keycloak thực thi. MCP server chỉ được dựa vào mức xác thực khi đã có hợp đồng claim và chính sách rõ ràng; không suy người dùng đã MFA chỉ vì token được Keycloak cấp. Khi cần nâng mức xác thực cho thao tác nhạy cảm, xác định ứng dụng khởi tạo lại luồng như thế nào và server kiểm chứng kết quả bằng gì.

Trước khi nâng cấp một môi trường có tính năng experimental, dựng lại ma trận tương thích, chạy bộ kiểm thử bất biến và thử đường quay lui. Sao lưu hay export cấu hình cần theo đúng khả năng phiên bản đang dùng; đừng coi export một phần client là bản sao lưu hoàn chỉnh của hệ thống danh tính.

## 13. Áp dụng phương pháp cho giao thức mới khác

MCP là một ví dụ của nguyên tắc tích hợp theo bằng chứng phiên bản. Có thể dùng quy trình sau khi Keycloak bổ sung một tiêu chuẩn mới:

1. **Xác định vai trò.** Keycloak là issuer, broker, resource server hay bên cung cấp quyết định? Thành phần nào thực thi chính sách cuối cùng?
2. **Chọn bản đặc tả.** Ghi số RFC, phiên bản spec hoặc draft; trích các yêu cầu bắt buộc ảnh hưởng tới hệ thống.
3. **Kiểm tra triển khai.** Đọc hướng dẫn và release notes cùng phiên bản Keycloak; ghi trạng thái supported, preview, experimental hoặc deprecated.
4. **Đối chiếu các bên.** Kiểm tra khả năng của client, SDK, gateway và dịch vụ đích. Một bên hỗ trợ chưa tạo ra liên thông.
5. **Dựng thử nghiệm tối thiểu.** Một issuer, một client, một resource và một hành động đọc; quan sát request thực tế.
6. **Kiểm tra từ chối.** Thử sai audience, sai issuer, thiếu quyền, metadata không tin cậy và các trường hợp đặc thù của giao thức.
7. **Đưa vào vận hành có kiểm soát.** Ghi cấu hình, giới hạn quyền, theo dõi lỗi, quản lý nâng cấp và định nghĩa rõ tiêu chí quay lui.

Ví dụ, một giao thức cấp chứng thực số cần xem xét cả vòng đời chứng thực; một giao thức quyết định phân quyền cần xem bên nào cung cấp dữ liệu cho quyết định; giao thức cấp phát tài khoản cần xem quyền quản trị và đồng bộ. Không ép tất cả thành cùng một luồng “đăng nhập OIDC rồi gọi API”.

## 14. Bài thực hành

Thiết kế thử nghiệm cho trợ lý tra cứu đơn hàng đã mô tả, chưa dùng dữ liệu sản xuất:

1. Viết một bảng gồm issuer, resource URI, client, redirect URI, scope và tenant.
2. Tạo hoặc mô phỏng Protected Resource Metadata và challenge của MCP server.
3. Chọn client đăng ký trước cho lần thử đầu; ghi lý do chọn public hoặc confidential client.
4. Lập danh sách cấu hình Keycloak cần có theo phiên bản thật, bao gồm các khả năng experimental nếu sử dụng.
5. Quan sát một luồng Authorization Code với PKCE; đối chiếu `resource` ở authorization request, token request và audience được cấp.
6. Cho phép `get_order` với dữ liệu đúng tenant; từ chối một đơn hàng tenant khác và một yêu cầu `refund_order` thiếu quyền.
7. Nếu mở rộng CIMD, bổ sung trust policy cho URL metadata và chứng minh URL ngoài chính sách bị chặn.
8. Viết kết quả kiểm thử bằng dữ liệu đã loại bỏ credentials, nêu rõ những khả năng chưa được kiểm chứng.

Một thiết kế đạt yêu cầu phải giải thích được vì sao token chỉ dùng ở resource dự kiến, vì sao người dùng chỉ thực hiện được hành động được phép, và phiên bản nào của từng thành phần đã chứng minh điều đó. Đây là cơ sở để mở rộng tích hợp mà vẫn giữ Keycloak là nền tảng quản lý danh tính có ranh giới rõ ràng.
