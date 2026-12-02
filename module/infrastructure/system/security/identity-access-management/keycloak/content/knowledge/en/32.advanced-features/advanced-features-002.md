# Phân biệt triển khai token exchange tiêu chuẩn với cơ chế cũ

Hai request cùng gửi đến token endpoint và cùng mang grant type token exchange không nhất thiết có cùng ý nghĩa trong Keycloak. Cơ chế tiêu chuẩn và cơ chế cũ khác nhau ở mô hình client, cách áp dụng scope, audience, quyền cho phép và những use case được triển khai.

Điều này đặc biệt quan trọng khi nâng cấp một hệ thống đã dùng token exchange từ lâu. Một request vẫn trả HTTP thành công nhưng token mới có thể mang audience, role hoặc vòng đời khác hợp đồng của ứng dụng. Bài học này giúp nhận diện đúng cơ chế, thiết kế request phù hợp và chuyển đổi bằng kiểm thử hành vi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt chuẩn RFC với phạm vi mà một phiên bản Keycloak triển khai.
- Nhận diện Standard Token Exchange V2 và Legacy Token Exchange V1.
- Giải thích vai trò của initial client, requester client, target resource và subject token.
- Phân tích khác biệt scope/audience khi chuyển từ V1 sang V2.
- Không nhầm token exchange với refresh, client credentials, impersonation hoặc đăng nhập liên kết.
- Lập kế hoạch kiểm thử và di chuyển mà không làm rộng quyền ngoài ý muốn.

## 2. Chuẩn giao thức khác với một tính năng sản phẩm

RFC 8693 định nghĩa một grant để yêu cầu token mới dựa trên token được trình bày, cùng các tham số và ngữ nghĩa liên quan. Chuẩn mô tả một khung rộng; việc một sản phẩm hỗ trợ grant này không có nghĩa mọi token type, tham số hoặc kiểu delegation đều được triển khai. [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html)

Vì vậy, luôn đặt ba câu hỏi:

1. Request đang dùng giao thức và tham số nào?
2. Phiên bản Keycloak đang chạy thực hiện nhánh tính năng nào?
3. Hợp đồng đầu ra mà ứng dụng thực sự dựa vào là gì?

Câu “hệ thống dùng RFC 8693” chưa đủ trả lời client nào được đổi, token dành cho tài nguyên nào hoặc có refresh token hay không.

### 2.1 Hai triển khai cần phân biệt

Keycloak có các định danh tính năng `token-exchange-standard:v2` và `token-exchange:v1`. Tài liệu tính năng phân biệt feature được hỗ trợ, preview và những feature có version; dùng tên feature không chỉ rõ version có thể dẫn tới lựa chọn khác qua các release. [Quản lý feature của Keycloak](https://www.keycloak.org/server/features)

Standard Token Exchange được đưa vào diện hỗ trợ từ Keycloak 26.2 với phạm vi internal-to-internal. Đây là mốc lịch sử, không phải khẳng định mọi release sau đó có nguyên một bộ hành vi. [Release notes Keycloak 26.2](https://www.keycloak.org/docs/26.5.7/release_notes/#keycloak-26-2-0)

Trong tài liệu token exchange được đối chiếu cho bài học, V2 là triển khai được hỗ trợ và bật mặc định ở server; V1 là cơ chế preview đã deprecated và không bật mặc định. “Bật ở server” vẫn cần phân biệt với việc client được phép sử dụng. [Hai triển khai token exchange](https://www.keycloak.org/securing-apps/token-exchange)

Khi áp dụng, chốt phiên bản phân phối, image và feature hiệu lực của chính môi trường. Không lấy một bài hướng dẫn V1 cũ làm cấu hình cho V2 chỉ vì endpoint giống nhau.

## 3. Các vai trò trong một lần exchange

Giả sử người dùng mở portal, portal gọi Order API và Order API cần gọi Invoice API:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant P as Portal
    participant O as Order API
    participant K as Keycloak
    participant I as Invoice API
    U->>P: Đăng nhập theo flow đã thiết kế
    P->>O: Gọi API bằng token dành cho Order API
    O->>K: Xác thực client và yêu cầu exchange subject token
    K-->>O: Token mới theo policy
    O->>I: Gọi Invoice API bằng token mới
    I->>I: Xác minh token và kiểm tra quyền
    I-->>O: Kết quả
    O-->>P: Kết quả nghiệp vụ
```

| Vai trò | Trong ví dụ | Câu hỏi bảo mật |
|---|---|---|
| Subject | Người dùng có danh tính được thể hiện trong token | Người đó có quyền thực hiện thao tác không? |
| Initial client | Portal khởi đầu việc lấy token | Token ban đầu được phát hành trong ngữ cảnh nào? |
| Requester client | Order API gửi yêu cầu exchange | Nó đã được xác thực và được phép dùng token đầu vào chưa? |
| Target resource/audience | Invoice API nhận token mới | Token có thực sự dành cho API này không? |
| Authorization server | Keycloak | Những policy nào chi phối việc phát hành? |

Một dịch vụ có thể là resource server khi nhận request và là OAuth client khi gọi token endpoint. Hai vai trò cùng tồn tại nhưng không đồng nghĩa dịch vụ được đổi mọi token mà nó tình cờ nhận được.

Subject token là đầu vào của thao tác exchange. Client authentication chứng minh danh tính requester. Không coi possession của subject token là thay thế cho mọi yêu cầu xác thực client.

## 4. Những khác biệt cần nhớ

Bảng dưới đây tập trung những khác biệt ảnh hưởng trực tiếp khi di chuyển. Các mở rộng khác cần đối chiếu riêng theo release.

| Khía cạnh | Standard V2 | Legacy V1 |
|---|---|---|
| Cơ chế cốt lõi | Internal-to-internal theo mô hình mới | Triển khai cũ, gồm thêm use case legacy |
| Requester | Confidential client | Có hỗ trợ public client hạn chế |
| Scope được giải quyết theo | Requester client | Target client |
| Audience request | Có thể nhiều giá trị, dùng lọc | Một target client |
| Quyền FGAP cho exchange | Không dùng quyền V1 | Phụ thuộc FGAP V1 |
| Requested type mặc định | Access token | Refresh token |

Nguồn đối chiếu: [So sánh V2 và V1 của Keycloak](https://www.keycloak.org/securing-apps/token-exchange#comparison-of-standard-token-exchange-and-legacy-token-exchange).

Hệ quả thiết kế là phải xem lại hợp đồng, không chỉ đổi feature flag. Đặc biệt, một ứng dụng trước đây chờ refresh token hoặc đọc role theo client đích có thể cần sửa cả cấu hình và cách xử lý response.

### 4.1 Cùng endpoint không có tham số “chọn V2” phổ quát

Đừng tự thêm `version=2` rồi kỳ vọng endpoint đổi ngữ nghĩa. Phải cấu hình tính năng và client theo tài liệu phiên bản.

Hướng dẫn di chuyển giải thích rằng hai cơ chế có thể cùng bật; lựa chọn xử lý còn phụ thuộc cấu hình client và tham số request. Các tham số không chuẩn như `requested_issuer` hoặc `requested_subject` là dấu hiệu của request legacy. FGAP V2 không thay thế permission exchange của FGAP V1. [Hướng dẫn di chuyển token exchange](https://www.keycloak.org/docs/latest/upgrading/index.html#_migration_changes)

Vì thế, một bài kiểm thử thành công trong môi trường vẫn bật cả hai cơ chế chưa tự chứng minh request đã đi qua V2. Cần kiểm tra request thực tế và chạy lại trong môi trường thử đã loại bỏ nhánh V1 nếu mục tiêu là chứng minh không còn phụ thuộc legacy.

### 4.2 RFC đầy đủ không phải danh sách khả năng của V2

Có thể thấy các khái niệm actor, resource, nhiều token type hoặc impersonation trong chuẩn. Không được gửi tùy ý mọi tham số rồi giả định Keycloak bắt buộc hỗ trợ.

Tương tự, một tính năng delegation riêng ở release mới cần được đánh giá như một tính năng riêng, cùng trạng thái hỗ trợ và policy của nó. Không gán mặc định khả năng đó cho mọi bản V2, và cũng không coi việc V1 hỗ trợ một kiểu impersonation là bằng chứng V2 có cùng hành vi.

## 5. Điều kiện cho một request V2 thông thường

Trong mô hình V2 internal-to-internal đang được tài liệu hóa:

- Requester phải là confidential client và bật Standard Token Exchange ở client.
- Requester xác thực bằng phương thức client authentication đã cấu hình.
- Subject token là access token; requester phải thuộc audience của nó, với ngoại lệ được tài liệu mô tả khi client đổi token phát hành cho chính nó.

Các điều kiện trên cần được đối chiếu với các ràng buộc khác của release, đặc biệt token có proof-of-possession hoặc consent. [Điều kiện Standard Token Exchange](https://www.keycloak.org/securing-apps/token-exchange#token-exchange-additional-details)

### 5.1 Tại sao requester phải là bên nhận hợp lệ?

Xét token chỉ dành cho một dịch vụ khác mà Order API lấy được từ log hoặc từ một request gửi nhầm. Chữ ký đúng chưa có nghĩa Order API được phép dùng nó để xin một token mới.

Ở lớp ứng dụng, Order API vẫn phải xác minh token đầu vào và quyền gọi thao tác trước khi thực hiện exchange. Nếu endpoint của Order API cho người gọi tùy ý chỉ định subject token, target và scope mà không kiểm soát, nó có thể trở thành một dịch vụ trung gian phát hành token ngoài mục đích.

### 5.2 Trách nhiệm phải được chia rõ

| Thành phần | Trách nhiệm trong thiết kế |
|---|---|
| API nhận request ban đầu | Xác minh token đầu vào và quyền thực hiện nghiệp vụ |
| Requester client | Chọn scope/audience theo nhu cầu đã được phép, giữ credential an toàn |
| Keycloak | Thực thi cấu hình phát hành và policy của grant |
| API đích | Tự xác minh token mới và kiểm tra quyền của tài nguyên |
| Nền tảng vận hành | Quản lý secret, log, rate limit và khả năng phục hồi |

Không bỏ kiểm tra ở API đích chỉ vì token đã qua một lần exchange. Token mới vẫn cần được kiểm tra chữ ký, issuer, audience, thời hạn và quyền theo hợp đồng API.

## 6. Scope và audience: thay đổi dễ gây lỗi nhất

### 6.1 Chuyển từ target sang requester

Hướng dẫn di chuyển nhấn mạnh rằng V2 áp client scopes của bên gửi request, thay vì client đích được chỉ ra bởi audience như cơ chế cũ. Public client không gửi request exchange V2; use case downscope của public client cũ cần một thiết kế khác phù hợp, chẳng hạn refresh grant theo điều kiện của nó. [Thay đổi khi chuyển sang V2](https://www.keycloak.org/docs/26.3.5/upgrading/#_migration_changes)

Hệ quả trong ví dụ:

- Không chỉ cấu hình `invoice.read` trên Invoice API rồi giả định Order API exchange sẽ sử dụng nó.
- Phải thiết kế client scopes, role scope mapping và audience của Order API trong vai trò requester.
- Những default scope không cần thiết của requester cũng cần được rà soát.
- Token mong đợi phải được kiểm tra với nhiều người dùng có quyền khác nhau.

Đây là nơi một phép chuyển tên cấu hình từ V1 sang V2 thường không đủ.

### 6.2 Audience không phải quyền gọi mọi tài nguyên

V2 dùng `audience` để lọc những audience có thể được giải quyết từ client scopes hiệu lực; nó không tự thêm một audience chưa được cấu hình. Scope có thể yêu cầu optional client scope, nên exchange không mặc nhiên chỉ lấy tập con claim của subject token. [Scope và audience của V2](https://www.keycloak.org/securing-apps/token-exchange#scopes-and-audiences)

Suy ra cần tách hai câu hỏi:

1. Token được phát hành có dành cho Invoice API không?
2. Chủ thể có quyền đọc hóa đơn cụ thể không?

Audience trả lời nhóm câu hỏi thứ nhất. Role, scope và policy ở API trả lời nhóm câu hỏi thứ hai. Một token có audience đúng nhưng thiếu quyền vẫn phải bị từ chối.

### 6.3 Không tự giả định downscoping tuyệt đối

Trong thiết kế giả định, token đầu vào chỉ dành cho Order API. Token đầu ra cần dành cho Invoice API theo policy của requester. Nếu coi mọi audience đầu ra bắt buộc có sẵn trong token đầu vào, bạn có thể hiểu sai mô hình này.

Ngược lại, không được coi khả năng cấu hình scope mới là quyền cho requester xin bất kỳ quyền nào. Cần giới hạn client scopes, role mapping và policy theo yêu cầu, rồi kiểm thử token đầu ra không có scope/role ngoài hợp đồng.

Nếu tổ chức yêu cầu chỉ giảm quyền so với đầu vào, hãy biểu diễn rõ điều kiện đó và dùng cơ chế policy mà release đang triển khai hỗ trợ; xác minh bằng kiểm thử âm. Đừng lấy tên “token exchange” làm bảo đảm tự động cho yêu cầu này.

## 7. Ví dụ thiết kế request và hợp đồng token

### 7.1 Giả định của ví dụ

Ví dụ sau là một thiết kế giả định để học và kiểm thử:

- Realm `commerce` có Portal, Order API và Invoice API.
- Order API có client bí mật để thực hiện exchange.
- Người dùng mẫu được phép đọc hóa đơn, không được quản trị hóa đơn.
- Cấu hình hiệu lực của requester cho phép tạo token dành cho Invoice API.
- Nhánh exchange được sử dụng là V2 internal-to-internal.
- Client authentication và policy được cấu hình đúng cho môi trường thử.

Các giả định này cần được dựng thật trước khi chạy; một request mẫu không tự tạo role, scope hoặc audience trong realm.

### 7.2 Request minh họa

```http
POST https://id.example.test/realms/commerce/protocol/openid-connect/token
Authorization: <client-authentication-for-order-api>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&subject_token=<validated-input-access-token>
&subject_token_type=urn:ietf:params:oauth:token-type:access_token
&requested_token_type=urn:ietf:params:oauth:token-type:access_token
&scope=invoice.read
&audience=invoice-api
```

Đây là mô tả với placeholder. Header phải được thay bằng phương thức xác thực đã đăng ký; các giá trị form cần được mã hóa đúng. Những tên URN xác định loại grant và loại token theo chuẩn. [Tham số token exchange trong RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html#section-2.1)

Chỉ rõ requested token type giúp hợp đồng dễ kiểm tra hơn việc trông chờ default. Credential của requester và subject token phải được giữ ở backend được phép, không đưa vào mã trình duyệt, log hoặc URL.

### 7.3 Quan sát token đầu vào và đầu ra

Một payload đầu vào giả định:

```json
{
  "iss": "https://id.example.test/realms/commerce",
  "sub": "user-example-42",
  "azp": "portal",
  "aud": ["order-api"]
}
```

Hợp đồng đầu ra mà thiết kế mong muốn:

```json
{
  "iss": "https://id.example.test/realms/commerce",
  "sub": "user-example-42",
  "azp": "order-api",
  "aud": ["invoice-api"],
  "scope": "invoice.read",
  "resource_access": {
    "invoice-api": {
      "roles": ["invoice-reader"]
    }
  }
}
```

Đây là payload rút gọn, không phải JWT hoàn chỉnh hoặc kết quả được bảo đảm cho mọi cấu hình Keycloak. Các claim, tên scope và role là dữ liệu minh họa; những trường thời gian, chữ ký và metadata khác đã được bỏ khỏi hình.

Bài kiểm thử phải xác minh:

- Token thực có chữ ký hợp lệ từ issuer được tin cậy.
- Chủ thể vẫn là người dùng dự kiến.
- Requester được nhận diện theo hợp đồng.
- Audience có đúng Invoice API và không có tài nguyên ngoài nhu cầu.
- Quyền quản trị hóa đơn không xuất hiện.
- API đích chấp nhận thao tác đọc được phép và từ chối thao tác quản trị.

Không chỉ giải mã payload rồi đánh dấu thành công.

### 7.4 Khi request vẫn thành công nhưng hợp đồng sai

Giả sử token đầu ra có audience Invoice API nhưng đồng thời có role quản trị của một client khác do default scopes quá rộng. Đổi token thành công ở mức giao thức chưa chứng minh thiết kế đúng nguyên tắc tối thiểu quyền.

Ngược lại, token có thể thiếu quyền đọc vì optional scope đặt sai trên target thay vì requester. Khi đó cần sửa mô hình scopes, không mở toàn bộ role để “cho chạy”.

Một hợp đồng token nên ghi cả trường bắt buộc và trường không được có, nhất là audience hoặc role nhạy cảm.

## 8. Những use case legacy cần tách khỏi di chuyển cơ học

### 8.1 External-to-internal

Nếu đầu vào do một issuer ngoài phát hành, có thêm quan hệ tin cậy cần thiết kế: issuer nào được chấp nhận, ai sở hữu ánh xạ subject, tài khoản đã tồn tại hay được tạo/liên kết như thế nào và claim nào được tin.

Không coi token bên ngoài là subject token nội bộ chỉ vì cùng định dạng JWT. Chữ ký từ issuer ngoài cần quan hệ tin cậy thích hợp; không có lý do để Keycloak tự tin mọi JWT được gửi tới.

Khi di chuyển một tích hợp legacy kiểu này, cần chọn kiến trúc liên kết hoặc grant assertion được release và mô hình tin cậy hỗ trợ. Việc chuyển internal-to-internal sang V2 không tự chuyển luôn luồng bên ngoài.

### 8.2 Internal-to-external

Nếu ứng dụng cần một token của nhà cung cấp bên ngoài, cần biết ai giữ token đó, quyền nào cho phép truy xuất, vòng đời token và cách thu hồi phía bên ngoài.

Token Keycloak dành cho API nội bộ không tự trở thành token được API của nhà cung cấp chấp nhận. Đây là một bài toán tích hợp khác với thay audience trong cùng realm.

### 8.3 Impersonation và delegation

Impersonation có thể khiến bên nhận thấy danh tính subject mà không có đầy đủ ngữ cảnh người đang hành động. Delegation cần biểu diễn và kiểm soát quan hệ người được đại diện với actor theo thiết kế.

Không dùng một tham số chỉ định username rồi coi ứng dụng đã có quyền hành động thay mọi người. Cần một mô hình quyền, audit và giới hạn cụ thể cho trường hợp được phép.

Nếu một hệ thống legacy đang dùng impersonation cho hỗ trợ người dùng, phải kiểm kê ai khởi tạo được thao tác đó và API đích có biết ngữ cảnh hay không. Không gộp nó vào bộ thử “đổi access token thành access token” thông thường.

Các use case này cần lộ trình riêng, nhất là khi phiên bản mới bổ sung một feature chuyên biệt có trạng thái hỗ trợ khác. Không mặc định bỏ V1 đồng nghĩa mọi nhu cầu đó đã có phần thay thế tương đương.

## 9. Token exchange khác những cơ chế gần giống

| Cơ chế | Câu hỏi chính mà nó giải quyết |
|---|---|
| Authorization code flow | Người dùng đăng nhập và ứng dụng nhận kết quả theo flow tương tác |
| Refresh grant | Client xin token mới theo refresh token và policy vòng đời |
| Client credentials | Client hành động với danh tính/quyền của chính nó |
| Token exchange | Client trình bày token đầu vào để xin token đầu ra theo policy |
| Identity brokering | Liên kết quá trình xác thực với một nguồn danh tính khác |
| Impersonation/delegation | Kiểm soát việc một bên hành động trong ngữ cảnh của bên khác |

Client credentials không phải phương án thay thế tương đương khi nghiệp vụ cần quyền của người dùng cụ thể. Nó có thể đổi hẳn subject và trách nhiệm kiểm toán.

Refresh grant không phải quyền đổi mọi token của client khác. Ngược lại, dùng exchange để kéo dài quyền thay cho một policy session phù hợp có thể tạo vòng đời khó kiểm soát.

Thiết kế nên chọn cơ chế theo chủ thể, ranh giới tin cậy và yêu cầu nghiệp vụ, không chỉ chọn request nào dễ gửi nhất.

## 10. Vòng đời và thu hồi phải kiểm tra riêng

### 10.1 Không suy ra vòng đời chỉ từ tên feature

Có những thay đổi vòng đời giữa các release Standard Token Exchange, bao gồm cách tính thời điểm hết hạn so với subject token và các compatibility mode. Vì vậy cần đối chiếu upgrading guide của đúng đường nâng cấp thay vì lấy một phép đo từ bản cũ làm hợp đồng vĩnh viễn. [Thay đổi khi nâng cấp Keycloak](https://www.keycloak.org/docs/latest/upgrading/index.html)

Đo các tình huống:

- Subject token còn hạn dài và còn hạn rất ngắn.
- Request exchange lặp lại gần thời điểm hết hạn.
- Client không được phép nhận refresh token.
- Client được cấu hình nhận refresh token theo phạm vi đã chấp nhận.
- Subject session đã kết thúc hoặc nguồn token không còn được phép.
- Token mới được dùng tại API xác minh tại chỗ hoặc dùng kiểm tra trạng thái theo kiến trúc.

### 10.2 Thu hồi đầu vào không được mặc định lan truyền tức thời

Token đầu ra là một credential cần policy hiệu lực riêng. Không tuyên bố rằng thu hồi subject token sẽ lập tức làm mọi access token phát sinh bị API từ chối nếu chưa chứng minh cơ chế đó.

Một API kiểm tra chữ ký cục bộ có thể không truy vấn trạng thái mới ở Keycloak cho mỗi request. Thời hạn token, cơ chế session, introspection hoặc cơ chế thu hồi khác cần phối hợp theo yêu cầu thực tế.

Refresh token và access token có thể có quan hệ khác nhau trong một phiên bản. Bộ thử cần tách chúng, không lấy kết quả của một loại token áp cho loại còn lại.

### 10.3 Đừng bật refresh chỉ để tránh sửa client

Một ứng dụng legacy có thể trông chờ refresh token vì hợp đồng cũ. Trước khi bật quyền phát refresh trong thiết kế mới, cần hỏi:

- Requester có thật sự cần tiếp tục hành động khi không còn request người dùng mới?
- Thời gian và phạm vi hành động có chấp nhận được không?
- Credential này được lưu, xoay và thu hồi ở đâu?
- Rủi ro khi requester bị xâm nhập có thay đổi không?
- Có thể thực hiện exchange bằng token đầu vào mới theo mỗi nhu cầu hợp lệ không?

Câu trả lời phải đến từ yêu cầu và policy, không chỉ từ việc response cũ có trường đó.

## 11. Kế hoạch di chuyển từ V1 sang V2

### 11.1 Kiểm kê phụ thuộc hiện tại

Với mỗi requester, ghi:

| Hạng mục | Thông tin cần thu |
|---|---|
| Loại client | Confidential hay public |
| Loại đầu vào | Token nội bộ, token ngoài hoặc trường hợp khác |
| Request thực tế | Grant, token type, scope, audience và tham số legacy |
| Xác thực client | Phương thức và nguồn credential |
| Quyền cho phép | Permission/policy hiện tại và người có thể thay đổi |
| Token đầu ra | Subject, audience, scope, role, token type và vòng đời |
| Bên tiêu thụ | API nào xác minh và dựa vào claim nào |
| Hành vi phụ thuộc | Refresh, thu hồi, session, audit và retry |

Thu request bằng cách đã che token/credential. Không dùng dump toàn bộ HTTP body sản xuất làm tài liệu di chuyển.

### 11.2 Phân loại trước khi sửa

Chia các luồng thành:

1. Internal-to-internal có thể thiết kế lại theo V2.
2. Public client hoặc flow phụ thuộc hành vi cũ cần thay kiến trúc.
3. External token hoặc impersonation cần lộ trình riêng.
4. Tích hợp chưa xác định được hợp đồng, cần đo trước.

Một danh sách “tất cả client đang bật token exchange” không đủ cho phân loại này.

### 11.3 Dựng cấu hình mới trong môi trường thử

Chuẩn bị requester, client authentication, scopes và policy theo hợp đồng mới. Dùng người dùng có các tập quyền khác nhau, không chỉ tài khoản quản trị.

Nếu có thể, dùng client thử riêng để so sánh hai mô hình mà không sửa ngay cấu hình sản xuất. Cấu hình mặc định, client scopes và audience phải được kiểm tra thực tế, không sao chép chỉ theo tên.

Trong bộ thử mục tiêu V2, tắt khả năng fallback legacy theo cách được phiên bản hỗ trợ để bộc lộ request còn phụ thuộc V1. Không bật toàn bộ preview feature như một bước mặc định của di chuyển.

### 11.4 So sánh theo ngữ nghĩa

Không so hai JWT bằng chuỗi ký tự: thời gian, ID token, chữ ký hoặc thứ tự claim có thể khác. So sánh hợp đồng:

- Subject nào đang hành động.
- Requester và audience có đúng.
- Những quyền nào có và không có.
- TTL và cách xử lý hết hạn.
- Có phát refresh token hay không.
- Những trường hợp nào bị từ chối.
- Audit có giữ được trách nhiệm của caller.
- API đích có quyết định truy cập tương đương với yêu cầu mới.

Một kết quả “HTTP 200 ở cả hai” không phải phép so sánh đủ.

### 11.5 Triển khai có phạm vi

Chọn một nhóm tích hợp nhỏ, theo dõi kết quả exchange, lỗi tại API đích và những khác biệt quyền. Không log token thô để debug.

Giữ kế hoạch khắc phục rõ ràng. Nếu cần quay lại cấu hình cũ, xác định các token đã phát hành theo cấu hình mới còn hiệu lực bao lâu và có làm thay đổi trạng thái dài hạn không.

Khi mọi phụ thuộc legacy đã được xử lý, loại bỏ feature và permission cũ không còn dùng. Đồng thời cập nhật tài liệu vận hành để người sau không bật lại V1 vì một bài hướng dẫn cũ.

## 12. Bộ kiểm thử bắt buộc theo hợp đồng

| Ca kiểm thử | Điều muốn chứng minh |
|---|---|
| Request hợp lệ theo thiết kế | Phát đúng loại token, subject, audience và quyền |
| Client không được phép exchange | Không được nhận token trái policy |
| Requester không phù hợp token đầu vào | Không được dùng token ngoài quan hệ đã cho phép |
| Sai credential client | Bị từ chối |
| Subject token hết hạn hoặc chữ ký sai | Bị từ chối |
| Audience không nằm trong tập cấu hình cho phép | Không được tự mở thêm tài nguyên |
| Scope nhạy cảm không được cấp | Không xuất hiện trong token đầu ra |
| User chỉ có quyền đọc | Không nhận hoặc dùng được quyền quản trị |
| Tham số legacy trong bộ thử V2 thuần | Phát hiện phụ thuộc sai nhánh |
| Public client cố gửi exchange V2 | Bị từ chối theo khả năng triển khai |
| Không yêu cầu refresh | Response khớp hợp đồng đã chốt |
| Thu hồi/session kết thúc | Hành vi đúng với loại token và kiến trúc tiêu thụ |
| Token đầu ra gọi API khác | Không được chấp nhận chỉ vì chữ ký hợp lệ |
| Người dùng thuộc tenant khác | Không vượt ranh giới dữ liệu và policy |

Kết quả từ chối phải được kiểm tra cả ở token endpoint và tài nguyên. Một API cấu hình sai audience có thể làm token bị lạm dụng dù Keycloak phát token đúng.

Với hệ thống đa tenant, audience không thay thế toàn bộ policy tenant. API vẫn cần ràng buộc chủ thể và quyền với đối tượng nghiệp vụ được truy cập.

## 13. Quan sát mà không lộ token

Dữ liệu hữu ích cho vận hành gồm thời gian, realm, requester, nhóm target, loại grant, token type được yêu cầu, kết quả chuẩn hóa và correlation ID phù hợp.

Tránh ghi subject token, token đầu ra, client secret, header xác thực hoặc response body đầy đủ. Scope/audience cũng cần kiểm soát nếu tên của chúng tiết lộ thông tin tổ chức nhạy cảm.

Khi điều tra, phân biệt:

- Token endpoint từ chối exchange.
- Exchange thành công nhưng output không khớp hợp đồng.
- Output đúng nhưng API đích cấu hình sai.
- API xác thực token đúng nhưng từ chối thao tác vì thiếu quyền nghiệp vụ.

Bốn nhóm này cần những hướng sửa khác nhau. Nới quyền của requester để giải quyết mọi lỗi là một cách làm dễ tạo quyền dư thừa.

## 14. Tình huống tổng hợp

Một hệ thống dùng V1 để Order API xin token cho Invoice API. Trong cấu hình cũ, nhóm phát triển đặt các client scope cần thiết ở client đích và ứng dụng mặc định đợi refresh token.

Sau khi bật V2 cho requester, request không còn cho token như trước. Nhóm ban đầu định cấp thêm quyền rộng cho Order API.

Phân tích hợp đồng cho thấy hai phụ thuộc riêng: nơi giải quyết scope đã thay đổi và ứng dụng đang dựa vào default token type cũ. Họ sửa cấu hình scopes ở requester theo quyền tối thiểu, chỉ rõ requested access-token type, cập nhật client không trông chờ refresh nếu không cần, rồi thử bằng user chỉ có quyền đọc.

Một luồng khác vẫn dùng tham số legacy để hành động trong ngữ cảnh người khác. Luồng đó được tách khỏi đợt di chuyển internal-to-internal và đánh giá mô hình quyền/audit riêng. Không đánh dấu hoàn tất chỉ vì luồng Order-to-Invoice đã đạt.

Kết quả mong đợi là một tập hợp hợp đồng rõ ràng cho từng use case, thay vì một feature flag được bật cho toàn bộ hệ thống.

## 15. Bài tập áp dụng

Bạn nhận một realm có ba tích hợp:

- Backend A đổi token người dùng để gọi API B trong cùng realm.
- Một SPA public client đang dùng hành vi downscope cũ.
- Một công cụ hỗ trợ dùng request legacy có tham số chọn subject.

Hãy chuẩn bị:

1. Bảng phân loại luồng nào phù hợp V2 internal-to-internal và luồng nào cần lộ trình khác.
2. Cấu hình khái niệm requester, scope và audience cho A-to-B.
3. Hợp đồng token đầu vào/đầu ra, gồm cả quyền không được có.
4. Request mẫu đã che credential và chỉ rõ token type.
5. Cách chứng minh bộ thử không còn đi qua fallback V1.
6. Kịch bản sai audience, scope nhạy cảm, user thiếu quyền và token hết hạn.
7. Chính sách vòng đời/thu hồi cùng cách đo hành vi thực tế.
8. Kế hoạch loại permission và feature legacy khi không còn phụ thuộc.

Một câu trả lời đạt yêu cầu phải giải thích được cơ chế nào xử lý request, scope thuộc client nào, audience được tạo/lọc ra sao và quyền cuối cùng được kiểm tra ở đâu. Những điểm đó quyết định tính đúng của di chuyển từ cơ chế cũ sang triển khai tiêu chuẩn.


