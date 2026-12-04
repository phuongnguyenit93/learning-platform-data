# Không chuyển token tới dịch vụ khác ngoài audience

Access token được cấp để truy cập một hoặc nhiều resource server cụ thể. Khi một API nhận token rồi gọi tiếp sang dịch vụ khác, việc chuyển nguyên token đó sang dịch vụ đích có thể làm lộ quyền vượt quá mục đích ban đầu. Dịch vụ đích có thể chấp nhận một token không được phát hành cho nó, hoặc một dịch vụ trung gian có thể vô tình trở thành **confused deputy**: dùng quyền của người gọi để thực hiện hành động tại một tài nguyên mà token ban đầu không nhắm tới.

Nguyên tắc quan trọng là **chỉ gửi access token tới resource server nằm trong audience mà token được cấp cho**. Nếu dịch vụ A cần gọi dịch vụ B thay mặt người dùng, hãy dùng cơ chế delegation/token exchange được authorization server hỗ trợ để lấy token mới dành cho B, với scope và audience tối thiểu. Nếu A gọi B bằng quyền riêng của workload, hãy dùng danh tính dịch vụ riêng. Không chuyển tiếp ID Token để gọi API; ID Token dành cho OIDC client xác minh đăng nhập, không phải access token.

Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, audience restriction giúp giới hạn phạm vi sử dụng token trong kiến trúc nhiều API, gateway và microservice. Các nguyên tắc dưới đây áp dụng chung cho web, mobile và dịch vụ, không phụ thuộc Java, Spring hay Spring Security.

## 1. Audience xác định token dành cho ai

Trong access token, audience (`aud`) xác định resource server hoặc tập tài nguyên mà token hướng tới. Resource server phải kiểm tra token có được cấp cho chính nó hay không trước khi sử dụng các quyền khác trong token.

Ví dụ, authorization server phát hành JWT access token cho Orders API:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-184",
  "aud": "https://orders.api.example",
  "scope": "orders.read orders.submit",
  "exp": 1796385600
}
```

Token này dành cho `https://orders.api.example`. Nếu Orders API gọi Inventory API, token không tự động trở thành token hợp lệ cho Inventory API. Inventory API cần token có audience của chính nó, ví dụ `https://inventory.api.example`.

Audience là ranh giới của nơi token có thể được sử dụng; scope là quyền bên trong ranh giới đó. Hai kiểm tra bổ sung cho nhau:

- **Audience:** token có được cấp cho API này không?
- **Scope/authorization:** token có quyền thực hiện hành động cụ thể tại API này không?

Một token có `orders.read` nhưng `aud` là Inventory API không được dùng tại Orders API. Tương tự, token có đúng audience Orders API nhưng chỉ có `orders.read` không được dùng để xóa đơn hàng nếu thao tác đó yêu cầu quyền khác.

## 2. Rủi ro khi chuyển tiếp bearer token

Bearer access token có thể được sử dụng bởi bất kỳ bên nào nắm giữ nó, miễn là token còn hợp lệ và bên đó đáp ứng các điều kiện kiểm tra. Nếu dịch vụ A chuyển token của người dùng tới B, token có thể bị lộ qua log, trace, proxy, lỗi mạng hoặc một thành phần trung gian. Nếu B chấp nhận token chỉ vì chữ ký hợp lệ mà không kiểm tra audience, token có thể được sử dụng ngoài mục đích ban đầu.

Ví dụ kiến trúc:

```mermaid
flowchart LR
    U[Người dùng] -->|Token aud = Orders API| A[Orders API]
    A -->|Chuyển nguyên token| B[Inventory API]
    B -->|Không kiểm tra aud hoặc aud quá rộng| D[Truy cập sai ranh giới]
```

Các rủi ro chính:

1. **Token leakage:** token xuất hiện ở hệ thống không cần biết token, chẳng hạn log của dịch vụ downstream hoặc tracing collector.
2. **Audience confusion:** API B chấp nhận token dành cho API A vì chỉ xác minh chữ ký và thời hạn.
3. **Privilege propagation:** B nhận toàn bộ scope của token gốc dù chỉ cần một quyền hẹp.
4. **Confused deputy:** A có thể truy cập B bằng quyền của người dùng mà người dùng hoặc AS chưa cấp cho A/B trong ngữ cảnh đó.
5. **Lateral movement:** token bị đánh cắp từ một dịch vụ có thể được thử tại nhiều API nếu audience và authorization không được giới hạn.

Chỉ chuyển token qua HTTPS không giải quyết được các vấn đề trên. TLS bảo vệ dữ liệu trên đường truyền; audience restriction và authorization xác định nơi token được phép dùng và hành động nào được phép thực hiện.

## 3. Mỗi resource server phải tự kiểm tra audience

Không dựa vào việc gateway hoặc dịch vụ phía trước đã xác minh token. Mỗi resource server cần có chính sách xác minh token rõ ràng cho chính API của mình.

Với JWT access token, resource server thường cần:

1. Chỉ chấp nhận issuer đã cấu hình tin cậy.
2. Xác minh chữ ký bằng khóa công khai lấy từ nguồn tin cậy và áp dụng allowlist thuật toán.
3. Kiểm tra `exp`, `nbf` nếu có và các giới hạn thời gian liên quan.
4. Kiểm tra `aud` chứa định danh chính xác của resource server hiện tại.
5. Kiểm tra scope/claim quyền phù hợp với endpoint và hành động.
6. Kiểm tra sender constraint nếu token được ràng buộc với chứng thư hoặc khóa, chẳng hạn mTLS hoặc DPoP.
7. Áp dụng authorization nghiệp vụ: tenant, quyền sở hữu tài nguyên, trạng thái tài khoản và điều kiện dữ liệu.

Nếu `aud` là một mảng, API phải xác minh định danh của chính nó nằm trong tập audience được phép theo profile token đang dùng. Không chấp nhận token chỉ vì audience có một dịch vụ khác trong cùng hệ thống. Với opaque token, resource server có thể dùng introspection và kiểm tra audience/metadata mà AS trả về theo hợp đồng tích hợp.

### Không được bỏ qua audience vì token đã được gateway xác minh

Gateway có thể xác minh token đầu vào và định tuyến request. Nhưng nếu backend nhận token gốc, backend vẫn phải biết token dành cho API nào. Nếu gateway truyền các header nội bộ như `X-User`, `X-Scope` hoặc `X-Authenticated`, backend chỉ được tin các header đó khi gateway xóa giá trị do client gửi và kết nối gateway-backend được xác thực, giới hạn nguồn truy cập. Cách này là một trust boundary riêng, cần được thiết kế và kiểm thử rõ ràng.

## 4. Không dùng ID Token làm access token

OIDC bổ sung lớp xác thực người dùng cho OAuth 2.0. ID Token là assertion về kết quả xác thực dành cho OIDC client; audience của ID Token thường là `client_id` của ứng dụng đã thực hiện đăng nhập.

Ví dụ, ID Token có thể có:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-184",
  "aud": "web-client-42",
  "exp": 1796385600
}
```

`aud` ở đây là `web-client-42`, không phải Orders API hay Inventory API. Không gửi ID Token trong header `Authorization: Bearer` để gọi API. Resource server phải nhận access token được cấp cho audience của chính nó và xác minh theo profile access token.

Không nên suy luận rằng ID Token hợp lệ đồng nghĩa người dùng được phép gọi API. ID Token chứng minh thông tin xác thực cho client; access token thể hiện quyền truy cập resource. Quyền nghiệp vụ vẫn cần được kiểm tra ở resource server.

## 5. Khi dịch vụ A cần gọi dịch vụ B thay mặt người dùng

Đây là trường hợp delegation: người dùng đăng nhập vào ứng dụng, ứng dụng gọi API A, sau đó A cần gọi B để hoàn thành một thao tác thay mặt người dùng. Token ban đầu có thể chỉ dành cho A. A không nên chuyển nguyên token đó cho B nếu audience không bao gồm B và AS không chủ ý cấp quyền theo mô hình đó.

Giải pháp phù hợp là dùng **OAuth 2.0 Token Exchange** (RFC 8693) hoặc cơ chế delegation tương đương mà AS hỗ trợ:

1. Client gửi access token dành cho A đến A.
2. A xác minh token và kiểm tra người dùng có quyền thực hiện thao tác ban đầu.
3. A xác thực chính mình với AS/STS bằng client authentication được đăng ký.
4. A yêu cầu đổi token đầu vào thành token mới dành cho B, với scope cần thiết và audience/resource của B.
5. AS xác minh token đầu vào, client A, quan hệ delegation và policy; AS chỉ cấp token nếu được phép.
6. A gọi B bằng token mới.
7. B xác minh issuer, chữ ký hoặc introspection, audience của B, thời hạn, scope và quyền nghiệp vụ.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Client
    participant A as Orders API (A)
    participant AS as Authorization Server / STS
    participant B as Inventory API (B)
    U->>C: Thực hiện thao tác đặt hàng
    C->>A: Request + token aud=A
    A->>A: Xác minh token và quyền tại A
    A->>AS: Token exchange: subject_token, audience=B, scope hẹp
    AS->>AS: Kiểm tra delegation và policy
    AS-->>A: Access token mới aud=B
    A->>B: Request + token aud=B
    B->>B: Xác minh aud, scope và quyền tại B
    B-->>A: Kết quả
    A-->>C: Kết quả nghiệp vụ
```

Token mới giới hạn quyền tại B, thay vì mang toàn bộ quyền của token ban đầu. AS có thể giữ thông tin subject và actor/delegation context theo profile hỗ trợ để B biết yêu cầu được thực hiện thay mặt ai và bởi workload nào.

## 6. Token Exchange và các tham số cần hiểu

RFC 8693 định nghĩa Token Exchange, trong đó client có thể gửi token đầu vào và yêu cầu token đầu ra theo một ngữ cảnh khác. Tùy policy và profile của AS, request có thể dùng:

| Tham số | Vai trò |
| --- | --- |
| `grant_type` | Giá trị Token Exchange: `urn:ietf:params:oauth:grant-type:token-exchange`. |
| `subject_token` | Token đại diện cho subject, ví dụ access token người dùng đã được cấp cho A. |
| `subject_token_type` | Loại token đầu vào. |
| `actor_token` | Token đại diện cho actor thực hiện delegation, nếu flow sử dụng. |
| `actor_token_type` | Loại actor token. |
| `requested_token_type` | Loại token đầu ra client muốn nhận, nếu cần chỉ định. |
| `audience` hoặc `resource` | Resource server mà token mới hướng tới, tùy AS/profile. |
| `scope` | Quyền tối thiểu cần cho thao tác tại dịch vụ đích. |

Ví dụ request minh họa:

```http
POST /token HTTP/1.1
Host: identity.example.com
Authorization: <client-authentication>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<access-token-for-orders-api>&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
audience=https%3A%2F%2Finventory.api.example&
scope=inventory.read
```

Đây là ví dụ rút gọn; cách xác thực client, audience/resource, scope và response phụ thuộc cấu hình AS. Không giả định mọi authorization server đều hỗ trợ RFC 8693 hoặc chấp nhận cùng một tham số. Một số nền tảng dùng tên gọi “on-behalf-of” cho mô hình delegation riêng; cần hiểu rõ semantics và giới hạn của nhà cung cấp.

### Subject và actor

Trong delegation, cần phân biệt:

- **Subject:** người dùng hoặc chủ thể mà quyền được đại diện.
- **Actor:** client/service đang thực hiện hành động thay mặt subject.

Nếu AS hỗ trợ actor context, token đầu ra có thể mang thông tin cho phép B phân biệt người dùng được đại diện và dịch vụ thực hiện yêu cầu. Không tự tạo claim `act` hoặc diễn giải claim tùy ý nếu profile/AS không định nghĩa nó. B cần biết issuer nào có quyền phát hành thông tin actor và cách kiểm tra tính toàn vẹn.

## 7. Khi nào dùng danh tính dịch vụ thay vì delegation?

Không phải mọi lời gọi từ A sang B đều cần mang danh tính người dùng. Nếu A thực hiện một tác vụ nền độc lập với người dùng, ví dụ đồng bộ danh mục định kỳ, A nên gọi B bằng danh tính workload/client riêng.

| Ngữ cảnh | Cơ chế phù hợp | B cần biết gì? |
| --- | --- | --- |
| A gọi B thay mặt người dùng đang thao tác | Token exchange/delegation nếu AS hỗ trợ | Subject người dùng, actor A, audience B và scope được phép. |
| A chạy tác vụ nền không gắn với người dùng | Client credentials hoặc workload identity | Danh tính dịch vụ A và quyền service-level tối thiểu. |
| A chỉ chuyển request mà không cần truy cập dữ liệu B | Không cần gửi token tới B | B không nhận credential không cần thiết. |
| A gọi nhiều API với các quyền khác nhau | Token riêng theo resource/audience | Mỗi API xác minh token dành cho chính nó. |

Không dùng refresh token của người dùng làm credential chung cho tác vụ nền. Cũng không dùng client credentials để giả lập quyền người dùng nếu nghiệp vụ yêu cầu kiểm tra quyền theo từng người. Chọn mô hình dựa trên chủ thể chịu trách nhiệm và quyền cần thiết.

## 8. Chỉ cấp audience và scope cần thiết

Khi yêu cầu token cho dịch vụ downstream, client hoặc token exchange request nên chỉ định resource/audience và scope tối thiểu. AS cần áp dụng policy, không chỉ tin tham số client gửi.

Ví dụ một giao dịch đặt hàng:

| Dịch vụ | Audience | Scope cần thiết |
| --- | --- | --- |
| Orders API | `https://orders.api.example` | `orders.submit` |
| Inventory API | `https://inventory.api.example` | `inventory.read`, có thể `inventory.reserve` nếu nghiệp vụ yêu cầu |
| Payment API | `https://payments.api.example` | `payments.authorize` |

Orders API không cần token `payments.admin` chỉ vì nó có thể gọi Payment API. AS cần giới hạn delegation theo client A, subject, resource B, scope, tenant và các điều kiện nghiệp vụ đã đăng ký.

Nếu AS phát hành một token đa audience theo thiết kế được phê duyệt, mọi resource server trong tập audience vẫn phải xác minh token và áp dụng scope/authorization của riêng mình. Tuy nhiên, token đa audience làm tăng phạm vi nơi token có thể được sử dụng; ưu tiên token dành cho một resource khi kiến trúc hỗ trợ.

## 9. Ngăn token forwarding tới URL tùy ý

Một rủi ro khác là dịch vụ A chuyển token đến URL do request, cấu hình không tin cậy hoặc dữ liệu người dùng cung cấp. Nếu A có chức năng gọi webhook, URL tùy ý hoặc proxy, kẻ tấn công có thể khiến A gửi bearer token đến máy chủ của họ.

Biện pháp:

- Chỉ gọi downstream service từ danh sách endpoint được cấu hình và phê duyệt.
- Không gắn access token vào request đến URL do người dùng cung cấp.
- Tách HTTP client/credential theo resource server; không có một interceptor tự động gắn cùng token vào mọi host.
- Kiểm tra redirect: không tự động chuyển Authorization header sang origin khác. Khi theo redirect, áp dụng chính sách origin rõ ràng và loại bỏ credential nếu đích thay đổi.
- Chặn SSRF và kiểm soát DNS/IP/egress theo kiến trúc; không để API proxy truy cập metadata endpoint hoặc mạng nội bộ ngoài dự kiến.
- Giới hạn log và trace để token không xuất hiện ở downstream hoặc hệ thống quan sát.

Không dựa vào hostname do client gửi để quyết định audience. Audience phải xuất phát từ cấu hình tin cậy và policy server-side.

## 10. Gateway và chuỗi nhiều dịch vụ

Trong hệ thống nhiều tầng, gateway có thể nhận token dành cho API công khai rồi chuyển request đến backend. Cần xác định rõ token có được phát hành cho backend hay chỉ dành cho gateway/API edge.

Các mô hình có thể dùng:

1. **Gateway là resource server duy nhất:** gateway xác minh token, áp dụng policy và gọi backend bằng danh tính dịch vụ riêng. Backend chỉ tin gateway qua kết nối nội bộ được xác thực, không nhận token người dùng gốc.
2. **Mỗi backend là resource server:** AS cấp token có audience phù hợp cho backend hoặc gateway exchange token sang audience backend trước khi gọi.
3. **Delegation qua nhiều tầng:** mỗi tầng chỉ nhận token dành cho nó và đổi sang token mới cho tầng tiếp theo theo policy. AS phải kiểm soát actor chain và giới hạn scope.

Không nên dùng một token có quyền rộng cho toàn bộ microservice chỉ để giảm số lần lấy token. Nếu một service bị compromise, token rộng có thể cho phép di chuyển ngang tới nhiều API.

Nếu gateway truyền identity qua header nội bộ, gateway phải xóa mọi header cùng tên do client cung cấp, ghi lại header đã xác minh và bảo vệ kênh gateway-backend bằng xác thực dịch vụ. Backend phải chặn truy cập trực tiếp từ nguồn không tin cậy hoặc tự xác minh token phù hợp.

## 11. Token binding: giảm giá trị của token bị đánh cắp

Audience restriction giới hạn nơi token có thể được dùng. Một lớp bảo vệ bổ sung là ràng buộc token với một khóa hoặc chứng thư do client sở hữu:

- **mTLS-bound access token:** token gắn với chứng thư client; resource server kiểm tra client chứng minh quyền sở hữu private key phù hợp.
- **DPoP-bound access token:** token gắn với khóa DPoP; client gửi proof cho từng request theo cơ chế DPoP và resource server xác minh proof cùng binding.

Token binding làm giảm khả năng kẻ lấy được chuỗi token đơn thuần có thể sử dụng nó từ nơi khác. Nó không thay thế audience restriction, scope hoặc authorization. Khi chuyển token giữa dịch vụ, cần bảo đảm dịch vụ đích có đúng khóa/chứng thư theo binding hoặc lấy token mới gắn với credential của dịch vụ đó.

Không chuyển token sender-constrained sang một dịch vụ khác rồi giả định dịch vụ đích có thể dùng được. Nếu A và B có khóa khác nhau, AS cần cấp token gắn với khóa của B hoặc thiết kế delegation tương ứng.

## 12. Xử lý lỗi và audit

Khi dịch vụ downstream từ chối token, A cần phân biệt lỗi audience, scope, hết hạn, thu hồi và lỗi hệ thống. Không nên thử gửi token gốc nhiều lần hoặc đổi sang một endpoint khác để tìm nơi chấp nhận token.

| Kết quả | Cách xử lý |
| --- | --- |
| B từ chối vì `aud` không khớp | Không gửi lại token gốc; yêu cầu token dành cho B qua AS hoặc kiểm tra cấu hình resource. |
| Token exchange bị từ chối | Dừng thao tác; kiểm tra delegation policy, client registration và quyền người dùng. |
| Scope không đủ | Yêu cầu scope tối thiểu qua luồng được phê duyệt hoặc từ chối tính năng; không nâng quyền ngầm. |
| Token hết hạn/thu hồi | Dùng cơ chế refresh/exchange hợp lệ; không tái sử dụng token cũ. |
| AS/STS không khả dụng | Áp dụng chính sách availability đã định nghĩa; không chuyển token sang B để né AS. |
| B trả 401/403 | Phân biệt credential không hợp lệ với quyền nghiệp vụ không đủ; không log token. |

Audit log nên ghi request ID, service principal, subject pseudonymous hoặc định danh nội bộ phù hợp, audience đích, scope được yêu cầu, kết quả exchange và API operation. Không ghi access token, refresh token, assertion hoặc Authorization header. Dữ liệu audit cần đủ để điều tra chuỗi delegation mà không tạo thêm kho bearer credential.

## 13. Ví dụ: Orders API gọi Inventory và Payment API

Một người dùng gửi yêu cầu đặt hàng. Client có access token dành cho Orders API với scope `orders.submit`.

1. Orders API xác minh token, audience của chính nó và quyền `orders.submit`.
2. Để kiểm tra tồn kho, Orders API yêu cầu AS exchange token đầu vào sang token có audience Inventory API và scope `inventory.read` hoặc `inventory.reserve` theo nghiệp vụ.
3. AS xác minh client Orders API, subject người dùng, audience và delegation policy rồi cấp token mới dành cho Inventory API.
4. Orders API gọi Inventory API bằng token mới; Inventory API xác minh audience của mình và scope tương ứng.
5. Để yêu cầu thanh toán, Orders API thực hiện một token exchange khác dành cho Payment API với scope `payments.authorize`.
6. Payment API kiểm tra token dành cho chính nó và áp dụng các quy tắc giao dịch, giới hạn số tiền và kiểm soát chống gian lận.
7. Orders API tổng hợp kết quả và trả response cho client.

Trong luồng này, token ban đầu không bị chuyển tiếp sang mọi dịch vụ. Mỗi resource server nhận token phù hợp với audience và quyền của nó. Nếu thao tác nền không cần đại diện người dùng, Orders API có thể dùng workload identity riêng thay vì delegation.

## 14. Checklist không chuyển token sai audience

- [ ] Xác định audience/resource cho từng API và ghi trong cấu hình tin cậy.
- [ ] Mỗi resource server kiểm tra `aud` hoặc metadata audience từ introspection.
- [ ] Không gửi ID Token đến API; chỉ dùng access token được cấp cho resource server.
- [ ] Không chuyển tiếp nguyên bearer token sang dịch vụ khác chỉ vì chữ ký token hợp lệ.
- [ ] Khi cần user delegation, dùng token exchange/on-behalf-of theo cơ chế AS hỗ trợ.
- [ ] Khi không cần ngữ cảnh người dùng, dùng client credentials hoặc workload identity riêng.
- [ ] Yêu cầu audience/resource và scope tối thiểu cho token downstream.
- [ ] Phân biệt subject và actor; kiểm tra actor/delegation context theo hợp đồng AS.
- [ ] Không lấy URL downstream hoặc audience từ dữ liệu người dùng chưa tin cậy.
- [ ] Không tự động chuyển Authorization header qua redirect hoặc sang origin khác.
- [ ] Tách credential và HTTP client theo resource; không tự gắn token cho mọi host.
- [ ] Kiểm tra sender constraint như mTLS/DPoP nếu hệ thống sử dụng.
- [ ] Không fail-open khi token exchange hoặc introspection lỗi.
- [ ] Audit chuỗi delegation mà không ghi token hoặc bí mật vào log.

Audience restriction bảo đảm access token chỉ được sử dụng tại resource server mà AS dự định. Khi một dịch vụ cần gọi dịch vụ khác, hãy lấy token dành cho đích bằng delegation/token exchange hoặc dùng danh tính workload riêng. Mỗi API phải tự xác minh audience, scope và quyền nghiệp vụ; không chuyển tiếp bearer token tới một dịch vụ khác ngoài phạm vi được cấp.
