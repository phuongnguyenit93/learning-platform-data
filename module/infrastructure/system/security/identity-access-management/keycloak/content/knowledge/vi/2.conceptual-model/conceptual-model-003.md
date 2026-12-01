# Client, client authentication và service account

## 1. Ba khái niệm trả lời ba câu hỏi khác nhau

Khi tích hợp ứng dụng với Keycloak, cần phân biệt đối tượng đăng ký, cách ứng dụng chứng minh danh tính và danh tính dùng cho công việc tự động:

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Client | Ứng dụng hoặc dịch vụ nào tương tác với hệ thống danh tính? | `customer-web`, `shipping-worker` |
| Client authentication | Client chứng minh mình là client đã đăng ký bằng cách nào? | Secret hoặc cơ chế dùng khóa được cấu hình |
| Service account | Khi client truy cập bằng danh tính của chính nó, quyền gắn với chủ thể nào? | Tài khoản dịch vụ gắn với `shipping-worker` |

Người dùng đăng nhập và client xác thực là hai sự kiện khác nhau. Một ứng dụng có thể tham gia luồng đăng nhập của người dùng, đồng thời phải chứng minh danh tính của ứng dụng ở một bước khác. Một tác vụ nền lại có thể xin token bằng danh tính dịch vụ mà không có người dùng đang đăng nhập.

Bài học xét client OIDC/OAuth trong Keycloak. Các khái niệm chung về ứng dụng vẫn hữu ích với SAML, nhưng không áp dụng nguyên cơ chế client credentials hoặc token endpoint của OAuth cho client SAML.

## 2. Client là một đăng ký có cấu hình

Client không phải địa chỉ IP của một máy tính và cũng không đồng nghĩa một người dùng. Nó là một đối tượng cấu hình trong realm, mô tả bên tương tác và những khả năng được cho phép.

Một đăng ký có thể có các thông tin như:

- `client_id` để nhận diện client trong giao thức.
- Loại giao thức và các luồng được phép.
- Redirect URI khi ứng dụng dùng luồng qua trình duyệt.
- Cách xác thực client nếu client có thể giữ thông tin xác thực an toàn.
- Client scope và ánh xạ thông tin vào token.
- Vai trò riêng của client nếu mô hình quyền cần tới chúng.

Một tên client dễ đọc như `customer-web` giúp quản trị nhưng không tự tạo ra quyền. `client_id` là định danh được sử dụng trong yêu cầu, không phải bí mật chứng minh quyền sở hữu client. Khái niệm public/confidential và vai trò của client identifier được định nghĩa trong [RFC 6749](https://www.rfc-editor.org/rfc/rfc6749.html#section-2).

### Ví dụ phân chia đăng ký

Một nền tảng bán hàng giả định có:

| Thành phần | Đăng ký minh họa | Mục đích |
|---|---|---|
| Ứng dụng chạy trên trình duyệt | `customer-spa` | Đăng nhập người dùng theo luồng phù hợp cho ứng dụng không giữ secret |
| Backend của cổng hỗ trợ | `support-web` | Đăng nhập nhân viên với thành phần máy chủ có thể quản lý thông tin xác thực |
| Tác vụ đồng bộ vận chuyển | `shipping-worker` | Truy cập bằng danh tính dịch vụ |
| API đơn hàng | `orders-api` | Tài nguyên đích và không gian vai trò theo thiết kế |

Đây là ví dụ kiến trúc, không phải quy tắc “mỗi API bắt buộc có một client theo cùng cấu hình”. Việc đăng ký API, đặt audience và biểu diễn quyền cần đi theo mô hình tích hợp đã chọn.

Nên tách những client có ranh giới tin cậy, cách lưu thông tin xác thực hoặc vòng đời triển khai khác nhau. Nếu một trình duyệt và một tác vụ nền cùng dùng một secret quản trị, rất khó giới hạn quyền và xác định thành phần gây ra sự cố.

## 3. Client authentication khác xác thực người dùng

Trong luồng có người dùng:

```text
Người dùng chứng minh danh tính với Keycloak
Ứng dụng nhận kết quả theo giao thức
Nếu là confidential client, ứng dụng còn xác thực chính nó ở bước yêu cầu phù hợp
```

Client authentication trả lời “bên đang gọi có sở hữu bằng chứng hợp lệ của client này không?”. Nó không trả lời “người dùng nào đang ngồi trước trình duyệt?” và cũng chưa quyết định mọi quyền truy cập API.

Trong giao diện Keycloak hiện hành, bật **Client authentication** tương ứng với confidential client; tắt tương ứng public client. Bật **Service account roles** là lựa chọn riêng cho khả năng lấy token dành cho client qua client credentials. Xem mục quản lý client trong [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html).

Có ba điều cần tránh đánh đồng:

1. Bật client authentication không tự gán vai trò nghiệp vụ cho service account.
2. Bật service account không có nghĩa nên bật mọi luồng đăng nhập khác.
3. Xác thực client thành công không bảo đảm token sẽ được một API bất kỳ chấp nhận.

## 4. Public client và confidential client

### 4.1. Public client không giữ secret dùng chung một cách đáng tin

Mã ứng dụng chạy trong trình duyệt được gửi tới thiết bị của người dùng. Secret đặt trong mã hoặc cấu hình giao cho trình duyệt có thể bị lấy ra. Ứng dụng cài trên thiết bị người dùng cũng không nên coi một secret tĩnh nhúng chung là bằng chứng bí mật cho mọi bản cài đặt.

Vì vậy, cấu hình public client không có nghĩa “bỏ hết bảo vệ”. Nó cần luồng phù hợp, redirect URI được kiểm soát và các biện pháp bảo vệ giao thức. Với Authorization Code, PKCE là cơ chế quan trọng; **PKCE không biến ứng dụng trình duyệt thành nơi giữ được một client secret chung**. Các yêu cầu bảo vệ luồng OAuth được cập nhật trong [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html).

Nếu một trang web có backend và backend là bên đổi code, giữ token, thì có thể thiết kế backend thành confidential client. Cần xác định thành phần nào thực sự sở hữu thông tin xác thực và thực hiện giao thức, thay vì phân loại chỉ theo việc sản phẩm có giao diện web.

### 4.2. Confidential client có nơi quản lý thông tin xác thực

Một dịch vụ máy chủ có thể sử dụng secret hoặc khóa được bảo vệ trong môi trường vận hành. Khả năng này cần đi cùng quản lý truy cập, cấp phát và thay đổi thông tin xác thực.

Cách xác thực có thể dùng secret hoặc public/private key theo hỗ trợ và cấu hình tương ứng. [Hướng dẫn OIDC của Keycloak](https://www.keycloak.org/securing-apps/oidc-layers) phân biệt khả năng xác thực client với trường hợp client credentials truy cập thay mặt chính client.

Secret không phải cách duy nhất, cũng không phải một mật khẩu của người dùng. Nếu dùng JWT assertion được ký để xác thực client, assertion đó là bằng chứng gửi tới hệ thống danh tính; nó không tự trở thành access token để gọi API nghiệp vụ.

## 5. Service account đại diện cho chính dịch vụ

Giả sử `shipping-worker` chạy mỗi mười phút để cập nhật mã vận đơn. Không có nhân viên cụ thể bấm nút ở từng lần chạy. Tác vụ cần quyền của chính dịch vụ:

```mermaid
sequenceDiagram
    participant W as Shipping worker
    participant K as Keycloak
    participant A as Orders API
    W->>K: Client credentials và bằng chứng xác thực client
    K->>K: Kiểm tra client, cấu hình và quyền service account
    K-->>W: Access token của danh tính dịch vụ
    W->>A: Cập nhật vận đơn kèm access token
    A->>A: Xác minh token, audience và quyền thao tác
    A-->>W: Chấp nhận hoặc từ chối
```

Client Credentials Grant dùng khi client truy cập bằng danh tính của chính nó, thay vì thay mặt một người dùng. Đây là luồng OAuth; nó không phải một cách đăng nhập người dùng OIDC. [Nguồn: Keycloak OIDC guide](https://www.keycloak.org/securing-apps/oidc-layers).

Service account không mang theo ý nghĩa “nhân viên Lan đã đồng ý cập nhật đơn hàng này”. Nếu nghiệp vụ cần hành động thay mặt Lan, phải thiết kế luồng người dùng hoặc ủy quyền thích hợp, không thay token người dùng bằng token dịch vụ rồi coi hai danh tính là tương đương.

## 6. Lấy token ở mức giao thức

Trong một realm giả định tên `commerce`, yêu cầu HTTP minh họa có dạng:

```http
POST /realms/commerce/protocol/openid-connect/token HTTP/1.1
Host: identity.example.com
Authorization: Basic <client-credentials-encoded-for-this-method>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

Các giá trị trong dấu `<...>` là placeholder, không phải secret mẫu có thể dùng trực tiếp. Với phương thức HTTP Basic, client identifier và secret được mã hóa theo quy tắc giao thức. Base64 không phải mã hóa bảo mật; kênh TLS vẫn phải bảo vệ việc truyền dữ liệu.

Token endpoint và grant này được mô tả trong [hướng dẫn service account của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html) và [RFC 6749 §4.4](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.4).

Một phản hồi minh họa:

```json
{
  "access_token": "<access-token>",
  "token_type": "Bearer",
  "expires_in": 300
}
```

`300` chỉ là số minh họa. Ứng dụng phải đọc thời hạn thực tế, quản lý token trong bộ nhớ hoặc kho phù hợp và xin token mới theo cấu hình. Không mặc định client credentials luôn trả refresh token; RFC 6749 nêu rằng phản hồi của grant này không nên có refresh token.

Khi gọi API:

```http
PATCH /orders/order-92/shipment HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{"trackingCode":"TRACK-EXAMPLE-92"}
```

Client secret được dùng với hệ thống danh tính ở cơ chế xác thực đã cấu hình. Access token được dùng với API phù hợp. Không gửi secret cho mọi API để thay thế token.

## 7. Vai trò của service account và phạm vi token

Việc có service account không cấp quyền quản trị mặc định. Cần gán quyền phục vụ đúng công việc và giới hạn thông tin quyền được phép xuất hiện trong token.

Keycloak mô tả vai trò trong access token là phần giao giữa vai trò của service account và role scope mappings áp dụng cho client, bao gồm mapping từ client scope liên kết. [Nguồn: Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html).

Ví dụ tập hợp giả định:

```text
Vai trò gán cho service account:
  shipment:update, order:read, refund:approve

Vai trò được role scope mappings cho phép:
  shipment:update, order:read

Phần giao có thể được đưa vào token qua mapper tương ứng:
  shipment:update, order:read
```

Trong ví dụ này, nên xem lại vì sao service account vận chuyển được gán `refund:approve` ngay từ đầu. Phạm vi token có thể giảm thông tin quyền được đưa ra, nhưng thiết kế gán quyền tối thiểu vẫn giúp giảm nguy cơ thay đổi cấu hình về sau vô tình mở rộng quyền.

Ngoài ra, API phải kiểm tra token dành cho mình và hiểu đúng cấu trúc claim được cấu hình. Gán client role, đưa role vào token và xác định audience là các bước liên quan nhưng không đồng nhất.

Ví dụ, tên `orders-api` có thể là nơi định nghĩa role trong mô hình học tập. Không được suy luận rằng chỉ cần role xuất hiện là mọi token tự có audience đúng cho API. Cần kiểm tra kết quả phát hành và chính sách xác minh thật.

## 8. Phân chia client theo trách nhiệm

Một thiết kế minh họa có thể giới hạn:

| Client | Quyền cần có | Quyền không phục vụ nhiệm vụ |
|---|---|---|
| `shipping-worker` | Cập nhật thông tin vận chuyển theo phạm vi nghiệp vụ | Quản trị realm, hoàn tiền |
| `reporting-worker` | Đọc dữ liệu đã cho phép để lập báo cáo | Sửa người dùng, đổi mật khẩu |
| `identity-provisioner` | Những thao tác quản trị tài khoản thật sự cần | Quyền quản trị tổng nếu chỉ cần một tập thao tác nhỏ |

Tách client cho các công việc khác nhau giúp theo dõi vòng đời secret, giới hạn tác động khi lộ thông tin xác thực và truy vết yêu cầu. Cần tách môi trường thử với production để secret và quyền thử nghiệm không trở thành đường truy cập dữ liệu thật.

Nếu một tác vụ cần gọi Admin REST API, cấp quyền quản trị tương ứng theo chức năng thật. Khả năng lấy token và khả năng gọi một thao tác quản trị vẫn là hai bước kiểm soát riêng.

## 9. Quản lý vòng đời thông tin xác thực

Một client máy chủ cần có người hoặc nhóm chịu trách nhiệm cho toàn bộ vòng đời:

- Cấp phát secret hoặc khóa cho đúng workload.
- Giới hạn nơi có thể đọc thông tin xác thực.
- Thay đổi thông tin xác thực có kế hoạch và kiểm tra tác vụ sau thay đổi.
- Khóa hoặc xóa quyền khi dịch vụ ngừng sử dụng.
- Điều tra việc lộ secret, khóa hoặc access token theo loại sự cố.

Thay secret ngăn bên chỉ có secret cũ xin token mới theo cơ chế đó, nhưng không tự chứng minh mọi access token đã phát hành mất hiệu lực tức thì. Cần phối hợp thời hạn token, cách API xác minh và phương án xử lý sự cố phù hợp.

Nếu dùng signed assertion, cần quản lý cả khóa riêng của client và cấu hình tin cậy khóa công khai. Không ghi secret, khóa riêng hoặc token đầy đủ vào log để làm mã nhận diện; có thể dùng mã client, mã tương quan và thông tin đã được giới hạn thích hợp.

## 10. Chẩn đoán lỗi theo đúng tầng

| Hiện tượng | Hướng kiểm tra |
|---|---|
| Token endpoint từ chối client | Đúng realm, đúng client ID, client còn hoạt động, phương thức và thông tin xác thực có khớp không? |
| Client hợp lệ nhưng grant bị từ chối | Khả năng service account/client credentials đã được cho phép đúng chưa? |
| Có token nhưng thiếu role | Service account roles, role scope mappings và protocol mapper tương ứng |
| API từ chối token | Chữ ký, issuer, audience, thời hạn và loại token theo chính sách API |
| Token hợp lệ nhưng thao tác bị từ chối | Quyền nghiệp vụ, tenant, phạm vi dữ liệu và trạng thái tài nguyên |

Mã lỗi cụ thể có thể phụ thuộc cấu hình và thư viện; không nên sửa bằng cách bật mọi luồng hoặc gán quyền quản trị tổng. Xác định bước thất bại trước rồi kiểm tra đầu vào của đúng bước đó.

## 11. Tự kiểm tra bằng ba tình huống

**Ứng dụng trình duyệt muốn tự chạy tác vụ quản trị bằng secret nhúng trong mã:** secret không còn là bí mật. Cần đặt công việc đặc quyền vào thành phần máy chủ được bảo vệ và thiết kế quyền theo nhiệm vụ.

**Backend đã có client authentication và đăng nhập người dùng thành công nhưng không lấy được token dịch vụ:** cần kiểm tra khả năng service account và grant tương ứng; xác thực client không tự bật mọi khả năng.

**Worker lấy được token nhưng API hoàn tiền từ chối:** đây có thể là kết quả đúng. Danh tính dịch vụ vận chuyển chỉ nên có quyền phục vụ vận chuyển, không mặc nhiên được làm mọi thao tác vì token do cùng một Keycloak phát hành.

Hiểu đúng ba khái niệm giúp xác định ứng dụng nào đang gọi, ứng dụng chứng minh danh tính ra sao và quyền của danh tính dịch vụ được giới hạn ở đâu.