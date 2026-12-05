# Cấp quyền consent trong Authorization Server

Trong chương **Authorization Server** thuộc module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài này giải thích **consent** trong OAuth 2.0: Authorization Server (AS) làm thế nào để người dùng biết ứng dụng nào đang yêu cầu quyền gì, đồng ý hoặc từ chối, và làm thế nào quyết định đó được sử dụng khi cấp **opaque access token**. Bài học còn liên hệ consent với **scope, audience, thời hạn, thu hồi, token introspection, caching** và yêu cầu chịu lỗi khi thiết kế hệ thống xác thực, phân quyền an toàn.

Bài học giúp trả lời bốn câu hỏi thực tế:

1. Consent khác việc đăng nhập và khác quyết định API có cho phép truy cập hay không như thế nào?
2. AS cần kiểm tra và hiển thị những thông tin gì trước khi người dùng đồng ý?
3. Một lần chấp thuận được lưu, sử dụng lại, giới hạn, thay đổi hoặc thu hồi ra sao?
4. Khi chấp thuận bị thu hồi, những access token đã cấp — đặc biệt là opaque token có introspection — chịu tác động thế nào?

## 1. Consent là gì?

**Consent** (sự đồng ý cấp quyền) là quyết định của chủ thể có thẩm quyền, thường là **Resource Owner**, cho phép một OAuth client truy cập những tài nguyên hoặc thực hiện những hành động xác định trong một phạm vi đã được trình bày rõ. Trong giao diện OAuth, consent thường xuất hiện dưới dạng màn hình hỏi: “Ứng dụng X muốn đọc danh sách đơn hàng của bạn. Cho phép không?”.

Ví dụ: người dùng đang sử dụng ứng dụng **Expense Reporter**, ứng dụng yêu cầu quyền `orders:read` đối với **Orders API** để thống kê chi tiêu. AS có thể xác thực người dùng, xác minh danh tính client, đối chiếu chính sách rồi hiển thị màn hình cho người dùng chọn **Cho phép** hoặc **Từ chối**.

**Consent không đồng nghĩa với authentication**:

- **Authentication**: AS kiểm tra *người đang đăng nhập là ai*, ví dụ bằng phiên SSO, mật khẩu, MFA hoặc phương thức khác.
- **Consent**: sau khi xác định chủ thể, AS kiểm tra *người đó có đồng ý cấp phạm vi truy cập được yêu cầu cho client hay không*.
- **Authorization tại Resource Server**: khi client gọi API, RS đánh giá *token có hợp lệ, dành cho API này, có scope phù hợp và có quyền với tài nguyên cụ thể hay không*.

Việc bấm **Cho phép** không biến mọi API request thành hợp lệ. Ngay cả khi AS ghi nhận consent, client vẫn cần được AS cấp token đúng scope/audience; RS phải xác minh token và thực thi chính sách truy cập tài nguyên.

### Consent không phải lúc nào cũng có màn hình

OAuth 2.0 cho phép AS xác định sự ủy quyền của Resource Owner thông qua **tương tác trực tiếp hoặc bằng các cơ chế khác**, miễn là cơ chế đó phù hợp với chính sách bảo mật và thỏa thuận hệ thống. Ví dụ:

- **Ứng dụng bên thứ ba** xin đọc dữ liệu cá nhân thường cần một màn hình consent rõ ràng.
- **Ứng dụng nội bộ đáng tin cậy** có thể được chính sách tổ chức cho phép mà không hiện prompt mỗi lần, khi quyền đã được cấu hình hợp lệ.
- **Ứng dụng đã có consent còn hiệu lực** có thể không cần hiện lại màn hình nếu yêu cầu hiện tại nằm trong phạm vi đã được chấp thuận và chính sách cho phép tái sử dụng.
- **Client Credentials Grant** là mô hình cấp quyền cho workload; trong luồng cấp token không có người dùng tương tác để bấm consent. Quyền được cấu hình bằng chính sách/ủy quyền trước đó.

Do đó, cần phân biệt **quyết định cấp quyền đã được hợp lệ hóa** với **màn hình xin consent**. Không có prompt không có nghĩa là AS bỏ qua phân quyền.

## 2. Vai trò của Authorization Server trong consent

AS là nơi điều phối quyết định cấp quyền trước khi phát hành token. Trong bài này:

| Thành phần | Vai trò trong luồng consent |
| --- | --- |
| **Resource Owner** | Người hoặc chủ thể có quyền quyết định cho client truy cập tài nguyên tương ứng |
| **OAuth Client** | Ứng dụng xin quyền truy cập; khai báo phạm vi/resource theo hợp đồng OAuth |
| **Authorization Server** | Xác thực Resource Owner khi cần, nhận diện client, áp dụng chính sách, hỏi/ghi nhận quyết định consent, phát hành authorization code và token |
| **Resource Server** | Cung cấp API và bảo vệ dữ liệu; kiểm tra token, audience, scope và quyền thực tế |
| **Consent store / Grant store** | Lưu phạm vi đồng ý và trạng thái ủy quyền để AS tra cứu/tái sử dụng/thu hồi |

AS cần trả lời đồng thời các câu hỏi:

1. Client có được đăng ký, còn hoạt động và được phép dùng OAuth grant này không?
2. Người đang đăng nhập có quyền cấp loại truy cập đó không?
3. Scope và resource/audience được yêu cầu có nằm trong phạm vi AS cho phép không?
4. Đã có quyết định consent phù hợp và còn hiệu lực chưa?
5. Có quy tắc bắt buộc hiện prompt lại không, ví dụ xin scope mới hoặc chính sách bảo mật thay đổi?
6. Nếu người dùng đồng ý, AS sẽ lưu bằng chứng và giới hạn token được phát hành như thế nào?

**AS không nên cấp quyền chỉ vì client tự gửi một tập scope.** Scope trong authorization request là **yêu cầu**, còn scope được cấp phải qua cả chính sách AS, thẩm quyền của Resource Owner và consent (khi áp dụng).

## 3. Consent trong Authorization Code Flow

Luồng phổ biến nhất có tương tác người dùng là **Authorization Code Grant**, thường kết hợp **PKCE**. OAuth client chuyển người dùng đến authorization endpoint của AS để thực hiện đăng nhập và đồng ý trước khi nhận authorization code.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as OAuth Client
    participant AS as Authorization Server
    participant CS as Consent / Grant Store
    participant RS as Resource Server

    U->>C: Chọn kết nối tài khoản
    C->>AS: Authorization request + scope + resource + PKCE + state
    AS->>AS: Kiểm tra client, redirect_uri, chính sách và phiên đăng nhập
    AS->>CS: Tra cứu consent còn hiệu lực
    alt Consent còn hiệu lực và có thể tái sử dụng
        AS->>AS: Áp dụng phạm vi đã được chấp thuận và chính sách hiện hành
    else Chưa có consent hoặc cần hỏi lại
        AS-->>U: Hiển thị client, scope/resource và lựa chọn
        U->>AS: Cho phép hoặc Từ chối
        alt Từ chối
            AS-->>C: Redirect error=access_denied + state
        else Cho phép
            AS->>CS: Lưu quyết định consent/grant
        end
    end
    opt Chỉ khi AS phê duyệt yêu cầu ủy quyền
        AS-->>C: Redirect authorization code + state
        C->>AS: Đổi code tại token endpoint + PKCE verifier
        AS->>AS: Kiểm tra code, client, PKCE, scope và chính sách
        AS-->>C: Opaque access token với quyền được cấp
        C->>RS: API request + access token
        RS->>AS: Token introspection
        AS-->>RS: active và metadata được phép
        RS->>RS: Kiểm tra audience, scope và policy tài nguyên
        RS-->>C: Kết quả được phép hoặc từ chối
    end
```

Sơ đồ minh họa một con đường phổ biến. Trong thực tế, nếu consent đã được ghi nhận và được phép tái sử dụng, AS có thể không hiển thị prompt; nếu phiên đăng nhập hết hạn, AS có thể phải xác thực lại trước khi hỏi consent.

### Bước 1 — Client gửi authorization request

Ví dụ rút gọn, được biểu diễn nhiều dòng cho dễ đọc:

```http
GET /authorize?response_type=code
    &client_id=expense-reporter
    &redirect_uri=https%3A%2F%2Fexpense.example.test%2Fcallback
    &scope=orders%3Aread
    &resource=https%3A%2F%2Forders.example.test%2F
    &state=<unpredictable-state>
    &code_challenge=<pkce-code-challenge>
    &code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

Các dòng trên chỉ trình bày tham số; **request HTTP thật phải được nối thành URL hợp lệ trên một dòng**, được mã hóa URL đúng quy tắc. Các giá trị trong dấu ngoặc nhọn là placeholder, không phải khóa/token thật.

Các tham số chính:

| Tham số | Ý nghĩa |
| --- | --- |
| `response_type=code` | Yêu cầu Authorization Code Flow |
| `client_id` | Định danh OAuth client đã đăng ký |
| `redirect_uri` | Nơi AS trả authorization response; phải được kiểm tra theo đăng ký |
| `scope` | Quyền mà client đề nghị, ví dụ `orders:read` |
| `resource` | Chỉ định Resource Server đích theo RFC 8707 khi AS hỗ trợ |
| `state` | Giá trị ngẫu nhiên do client tạo để liên kết response với request, hỗ trợ chống CSRF |
| `code_challenge`, `code_challenge_method=S256` | Dữ liệu PKCE để ràng buộc authorization code với client khởi tạo luồng |

**AS phải xác minh client và redirect URI trước khi dùng URI đó để điều hướng**. Nếu `redirect_uri` không hợp lệ, không được gửi authorization code hoặc thông tin lỗi/token đến URL tùy ý mà kẻ tấn công chọn.

### Bước 2 — AS xác thực người dùng và kiểm tra ngữ cảnh

AS cần đảm bảo phiên đăng nhập đủ độ tin cậy theo chính sách của tài nguyên. Nếu người dùng chưa đăng nhập, AS xác thực họ. Nếu phạm vi xin cấp có rủi ro cao, AS có thể yêu cầu xác thực lại hoặc MFA.

Việc người dùng vừa đăng nhập thành công **chưa chứng minh người đó đã đồng ý** để Expense Reporter đọc đơn hàng. Đây là hai quyết định tách biệt.

### Bước 3 — AS đánh giá yêu cầu trước khi hiển thị

Trước khi trình bày màn hình, AS thường phải tính tập quyền **có thể được cấp**:

```text
requested_scopes = {orders:read, orders:write}
registered_scopes = {orders:read}
owner_allowed_scopes = {orders:read}
policy_allowed_scopes = {orders:read}

grantable_scopes =
  requested_scopes
  INTERSECT registered_scopes
  INTERSECT owner_allowed_scopes
  INTERSECT policy_allowed_scopes
```

Ví dụ cho thấy AS không thể cho người dùng cấp `orders:write` nếu client chưa được đăng ký hoặc chính sách không cho phép. Tùy hợp đồng, AS có thể **từ chối toàn bộ yêu cầu** hoặc yêu cầu client xin lại phạm vi phù hợp. Nếu AS cho phép phạm vi hẹp hơn, giao diện và token response phải phản ánh **quyền được cấp thực tế**, tránh khiến người dùng hiểu nhầm.

## 4. Thiết kế màn hình consent rõ ràng và an toàn

Màn hình consent là nơi người dùng đưa ra quyết định có ý nghĩa. AS nên trình bày bằng ngôn ngữ dễ hiểu nhưng vẫn chính xác về phạm vi quyền.

Ví dụ:

> **Expense Reporter muốn truy cập dữ liệu trong Orders**
>
> Ứng dụng: **Expense Reporter** — được đăng ký bởi **Example Software**.
>
> **Quyền yêu cầu:** Đọc lịch sử đơn hàng (`orders:read`).
>
> Ứng dụng có thể xem đơn hàng mà tài khoản của bạn được phép truy cập. Ứng dụng không được phép sửa hoặc xóa đơn hàng bằng quyền này.
>
> **Cho phép** / **Từ chối**

Giao diện thực tế có thể cung cấp đường dẫn chính sách riêng tư, thông tin nhà phát triển, thời hạn hiệu lực, cách thu hồi quyền và cách liên hệ hỗ trợ.

### Những điều cần thể hiện

1. **Đúng ứng dụng đang xin quyền:** tên, tổ chức phát hành và danh tính client lấy từ bản ghi đăng ký mà AS đã kiểm soát, không tin nguyên văn nhãn do request tùy ý khai.
2. **Quyền cụ thể:** chuyển scope kỹ thuật thành câu mô tả hành động và mức độ truy cập. Ví dụ `orders:read` → “Đọc lịch sử đơn hàng”.
3. **Đích truy cập:** khi nhiều API, có thể chỉ ra hệ thống/resource liên quan; tránh gom quyền của nhiều resource thành một mô tả mơ hồ.
4. **Chủ thể đang đồng ý:** tài khoản đang đăng nhập, tenant hoặc tổ chức đang được đại diện, đặc biệt nếu người dùng có nhiều tài khoản.
5. **Tùy chọn rõ ràng:** Cho phép và Từ chối đều dễ hiểu, không dùng thiết kế ép người dùng cho phép.
6. **Quyền hiện có và quyền mới:** nếu client chỉ xin thêm scope, làm nổi bật scope mới thay vì khiến người dùng phê duyệt lại toàn bộ mà không phân biệt.
7. **Thông tin rủi ro:** quyền có thể ảnh hưởng đến dữ liệu nhạy cảm hoặc tác vụ ghi cần được diễn đạt đủ rõ.

### Những điều không nên làm

- Hiển thị câu “Ứng dụng có toàn quyền truy cập” cho một scope rất hẹp, hoặc ngược lại ghi “chỉ đọc” khi token còn được cấp quyền ghi.
- Để ứng dụng tự cung cấp HTML consent, redirect hoặc chuỗi mô tả quyền mà AS không kiểm soát.
- Dùng logo/tên miền dễ gây giả mạo, tên client gần giống ứng dụng tin cậy mà không xác minh.
- Tự chọn **Cho phép** làm mặc định hoặc che lựa chọn Từ chối.
- Dùng màn hình consent để thu thập mật khẩu/secret của ứng dụng thứ ba hoặc yêu cầu người dùng sao chép access token.
- Biến consent thành sự bảo đảm rằng ứng dụng không bao giờ truy cập sai mục đích. OAuth consent xác định phạm vi ủy quyền; việc sử dụng dữ liệu còn phụ thuộc chính sách và thực thi bên ngoài giao thức.

**Đây là một quyết định bảo mật lẫn trải nghiệm người dùng.** Nội dung không rõ hoặc lạm dụng prompt có thể khiến người dùng đồng ý theo thói quen mà không hiểu họ đang cấp quyền gì.

## 5. Consent khác scope và audience như thế nào?

**Scope** mô tả loại hành động/API access, còn **audience** xác định API hoặc resource mà token được dành cho. **Consent** là quyết định cấp quyền đối với những phạm vi đó trong ngữ cảnh chủ thể và client.

Giả sử Expense Reporter yêu cầu:

```text
client_id = expense-reporter
scope     = orders:read invoices:read
resource  = Orders API và Billing API
```

AS cần kiểm tra cả hai resource có được phép không; tùy profile và yêu cầu bảo mật, có thể cấp **token riêng cho từng resource**. Việc một client được phép đọc đơn hàng không có nghĩa token tương ứng được dùng ở Billing API.

| Yếu tố | Nó trả lời câu hỏi | Không thay thế được |
| --- | --- | --- |
| Consent | Người có thẩm quyền đã đồng ý cấp quyền này cho client chưa? | Xác thực người dùng, chính sách AS/RS |
| Scope | Token cho phép loại thao tác nào? | Audience, kiểm tra trên bản ghi |
| Audience / resource | Token dành cho Resource Server nào? | Scope, quyền trên tenant |
| Expiry | Token còn hiệu lực trong bao lâu? | Revocation, quyền nghiệp vụ |
| Object/tenant policy | Chủ thể được truy cập đúng dữ liệu này không? | Consent và scope |

Ví dụ người dùng đã cho Expense Reporter scope `orders:read`. Nếu ứng dụng gọi `GET /orders/123` nhưng đơn hàng 123 thuộc tài khoản khác, RS vẫn phải từ chối.

**Consent không phải là quyết định phân quyền cuối cùng cho mọi đối tượng dữ liệu.** Một người dùng không thể “đồng ý” cấp cho ứng dụng quyền xem dữ liệu mà chính họ không sở hữu hoặc không được phép xem.

## 6. Lưu và tái sử dụng quyết định consent

AS thường cần biết một client đã được chủ thể cho phép những phạm vi nào để tránh hỏi lại vô ích. Có thể lưu quyết định trong **consent store** hoặc **authorization grant store**.

Một lược đồ dữ liệu minh họa:

| Trường | Mục đích |
| --- | --- |
| `consent_id` | Định danh bản ghi consent |
| `subject_id` | Chủ thể đã đưa ra quyết định hoặc được đại diện |
| `client_id` | Client được cấp quyền |
| `tenant_id` / `organization_id` nếu có | Ngữ cảnh tổ chức mà quyết định có hiệu lực |
| `resource_ids` / `audiences` | Những tài nguyên/API được phép truy cập |
| `granted_scopes` | Phạm vi đã chấp thuận |
| `obtained_at` | Thời điểm chấp thuận |
| `expires_at` nếu có | Hạn hiệu lực của quyết định consent |
| `revoked_at` | Thời điểm consent bị thu hồi |
| `policy_version` / `display_version` | Phiên bản chính sách và mô tả đã được trình bày |
| `grant_id` | Liên kết consent với authorization grant, token hoặc refresh token liên quan |

Đây là **một mô hình triển khai**, không phải schema bắt buộc của OAuth. Bản ghi có thể được mã hóa, phân tách theo tenant hoặc lưu trong cơ chế quản lý grant riêng.

Ví dụ một cấu trúc ứng dụng:

```json
{
  "consent_id": "consent-781",
  "subject_id": "user-123",
  "client_id": "expense-reporter",
  "resource_ids": ["orders-api"],
  "granted_scopes": ["orders:read"],
  "obtained_at": "2030-01-01T10:00:00Z",
  "expires_at": "2030-04-01T10:00:00Z",
  "revoked_at": null,
  "policy_version": "orders-consent-v3"
}
```

Thời điểm trong ví dụ chỉ minh họa. **Hạn consent, hạn authorization grant, hạn refresh token và hạn access token là các khái niệm riêng**; chúng có thể khác nhau đáng kể.

### Khi nào AS có thể tái sử dụng consent?

AS có thể tái sử dụng consent nếu đồng thời:

1. Đúng **chủ thể, client và ngữ cảnh tenant/resource**.
2. Scope yêu cầu nằm trong phạm vi đã được cấp và còn hiệu lực.
3. Client vẫn hợp lệ, không bị khóa và chính sách hiện hành còn cho phép quyền tương ứng.
4. Không có yêu cầu mới về xác thực lại hoặc consent lại vì rủi ro, thay đổi quyền hay quy định.
5. Quyết định consent chưa bị thu hồi và không hết hạn theo chính sách.

Không nên kiểm tra consent bằng điều kiện quá rộng kiểu “user này từng đồng ý một app” mà bỏ qua `client_id` hoặc `resource_ids`.

### Consent một lần và consent kéo dài

Có hệ thống chỉ dùng consent cho **một yêu cầu cấp quyền**, có hệ thống ghi nhận consent dài hạn cho những lần xin token sau. Chính sách cần định nghĩa:

- Quyết định có được lưu lâu dài không?
- Scope nào được phép lưu lâu, scope nào phải hỏi lại?
- Khi đăng xuất khỏi AS, consent có hết hiệu lực không? Không nên mặc định rằng đăng xuất luôn thu hồi mọi consent đã lưu.
- Khi người dùng thay đổi tài khoản/tenant, quyết định cũ có còn phù hợp không?
- Người dùng có thể xem và thu hồi các ứng dụng đã kết nối ở đâu?

## 7. Incremental consent: khi client xin thêm quyền

Ứng dụng có thể bắt đầu bằng quyền nhỏ nhất, sau đó xin thêm quyền khi chức năng mới thật sự cần. Đây là **incremental authorization/consent**.

Ví dụ:

1. Lần đầu: Expense Reporter chỉ xin `orders:read` để thống kê chi tiêu. Người dùng đồng ý.
2. Vài tuần sau, người dùng chọn tính năng đồng bộ hóa ghi chú; ứng dụng xin thêm `orders:write`.
3. AS phải xem `orders:write` là yêu cầu **mở rộng quyền**, kiểm tra client và chính sách, rồi hỏi consent mới nếu áp dụng.
4. Nếu người dùng từ chối scope mới, AS không được tự lặng lẽ cấp `orders:write`. Quyền `orders:read` trước đó có thể tiếp tục hoặc bị điều chỉnh tùy chính sách.

```mermaid
flowchart TD
    A["Client yêu cầu phạm vi truy cập"] --> B["AS kiểm tra client, resource, scope và chính sách"]
    B --> C{"Scope mới có nằm trong consent còn hiệu lực?"}
    C -->|Có và chính sách cho phép| D["Có thể sử dụng consent hiện có"]
    C -->|Không| E["Hiển thị quyền mới cần cấp"]
    E --> F{"Người dùng có chấp thuận?"}
    F -->|Không| G["Từ chối yêu cầu mở rộng quyền"]
    F -->|Có| H["Lưu quyết định consent theo phạm vi được chấp thuận"]
    D --> I["Tiếp tục OAuth flow để cấp quyền/token phù hợp"]
    H --> I
```

**Nguyên tắc quyền tối thiểu**: không xin quyền ghi ngay từ đầu chỉ vì “có thể cần trong tương lai”. Đồng thời, cần cân nhắc số lần hiển thị prompt; quyền xin thêm phải gắn với hành động mà người dùng vừa chủ động thực hiện để bối cảnh dễ hiểu.

## 8. Người dùng từ chối consent thì chuyện gì xảy ra?

Nếu người dùng từ chối hoặc AS quyết định không cấp quyền, AS không được phát hành authorization code hay access token cho quyền bị từ chối.

Trong Authorization Code Flow, nếu authorization request đã vượt qua bước xác minh client và **redirect URI hợp lệ**, AS thường trả kết quả lỗi về callback của client:

```http
HTTP/1.1 302 Found
Location: https://expense.example.test/callback?error=access_denied&state=<original-state>
```

Client phải so sánh `state` trả về với giá trị đã tạo và lưu trước đó; nếu không khớp, không tiếp tục xử lý. Ứng dụng nên thông báo từ chối bằng ngôn ngữ rõ ràng, cho phép người dùng quay lại hoặc chọn chức năng khác.

**Không redirect đến `redirect_uri` chưa được xác minh chỉ để trả lỗi.** Khi chính URL callback không an toàn, AS phải xử lý lỗi tại phía AS thay vì gửi thông tin đến địa chỉ không tin cậy.

Một số tình huống khác cần phân biệt:

| Tình huống | Kết quả phù hợp |
| --- | --- |
| Người dùng bấm Từ chối | Lỗi authorization như `access_denied` khi redirect an toàn |
| Scope vượt quyền hoặc client không được cấp | AS từ chối yêu cầu hoặc xử lý theo chính sách; không cấp quyền vượt |
| Client ID/redirect URI giả mạo | Không redirect đến URL tùy ý; từ chối và ghi sự kiện bảo mật |
| Người dùng rời trang consent | Không tạo quyết định “đồng ý” ngầm; authorization request có thể hết hạn |
| Consent có nhưng chính sách đã thay đổi | Đánh giá lại quyền/nhắc lại consent theo quy định |

## 9. Sau consent: Authorization Server cấp opaque access token

Consent là **đầu vào của quyết định cấp quyền**, không phải access token. Sau khi đã có authorization code hợp lệ và client đổi code đúng quy trình, AS có thể cấp opaque access token.

Ví dụ token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opaque-token-value",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

Trong kiến trúc opaque token có trạng thái, AS thường:

1. Kiểm tra authorization code, client, PKCE verifier và chính sách cấp token.
2. Xác định grant/consent còn hợp lệ tại thời điểm cấp token.
3. Sinh giá trị opaque access token khó đoán bằng CSPRNG.
4. Ghi metadata tin cậy: client, subject, scope, audience, thời hạn, liên kết grant/consent và trạng thái thu hồi.
5. Trả token qua TLS sau khi trạng thái cần thiết đã được ghi nhận theo mô hình nhất quán của hệ thống.

Ví dụ bản ghi trạng thái minh họa:

```text
token_lookup_id = HMAC(server_secret, raw_access_token)
client_id       = expense-reporter
subject_id      = user-123
grant_id        = grant-781
consent_id      = consent-781
scope           = [orders:read]
audience        = [orders-api]
issued_at       = 2030-01-01T10:05:00Z
expires_at      = 2030-01-01T10:20:00Z
revoked_at      = null
```

Việc lưu fingerprint/HMAC thay raw token là **lựa chọn thiết kế** để giảm rủi ro lộ bearer token trong kho dữ liệu, không phải yêu cầu bắt buộc của RFC 6749. Định dạng và metadata cụ thể phụ thuộc AS.

### Consent còn dài hạn nhưng access token chỉ sống 15 phút?

Hoàn toàn có thể. **Consent** thể hiện một quyết định ủy quyền có thể còn hiệu lực lâu hơn, còn **access token** là credential tạm thời để gọi API. Khi access token hết hạn, client chỉ có thể xin token mới theo grant mà AS hỗ trợ và chính sách hiện hành; consent có hiệu lực không có nghĩa client được bỏ qua yêu cầu xác thực/grant khác.

Nếu AS đã cấp refresh token theo chính sách, client có thể dùng refresh token để xin access token mới mà không cần hiển thị consent mỗi lần, miễn grant/consent còn hợp lệ và các điều kiện bảo mật được đáp ứng.

Trong **OpenID Connect**, `offline_access` và một số quy tắc `prompt=consent` ảnh hưởng việc xin quyền offline/refresh token theo OIDC. Đây là **đặc tả mở rộng**, không phải tham số hay scope bắt buộc áp dụng giống nhau trong mọi hệ thống OAuth 2.0 thuần.

## 10. Resource Server tiếp tục xác minh token và quyền

Sau khi được cấp token, Expense Reporter gọi API:

```http
GET /v1/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opaque-token-value
```

Với opaque token, RS không dựa vào việc “decode” chuỗi. RS gọi introspection theo **RFC 7662** qua kênh bảo mật, dùng credential riêng:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opaque-token-value&token_type_hint=access_token
```

Nếu token đang hoạt động, AS có thể phản hồi:

```json
{
  "active": true,
  "client_id": "expense-reporter",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456900
}
```

Các giá trị chỉ minh họa. Theo RFC 7662, `active` là trường cốt lõi, còn metadata ngoài `active` tùy chính sách AS và quyền xem của RS. RS vẫn phải kiểm tra:

- Token còn hiệu lực và kết quả introspection đến từ AS tin cậy.
- `aud` phù hợp với **Orders API**.
- `scope` chứa quyền `orders:read` mà endpoint cần.
- `user-123` thực sự có quyền đọc đơn hàng số `123` theo chính sách dữ liệu.

**Consent của người dùng không phải bảo đảm rằng mọi đơn hàng đều thuộc quyền truy cập của họ**. RS phải ngăn truy cập chéo người dùng và chéo tenant.

Nếu token bị thu hồi hoặc hết hạn, introspection thường trả `{"active": false}`. Lỗi mạng/HTTP 5xx khi introspect không có nghĩa token hợp lệ; RS phải xử lý an toàn theo chính sách.

## 11. Thu hồi consent và thu hồi token là hai việc cần phối hợp

Người dùng có thể vào trang **Ứng dụng đã kết nối** và chọn “Ngừng cho phép Expense Reporter truy cập Orders”. Đây là việc thu hồi consent hoặc authorization grant theo chính sách AS.

Việc thu hồi consent đặt ra câu hỏi vận hành quan trọng: **những token đã phát hành trước đó có còn hoạt động không?**

Một hệ thống có thể xử lý bằng cách:

1. Đánh dấu consent/grant bị thu hồi trong kho trạng thái.
2. Ngăn client sử dụng grant/refresh token tương ứng để xin access token mới.
3. Vô hiệu hóa những opaque access token đang còn hạn liên kết với grant nếu chính sách yêu cầu chấm dứt quyền sớm.
4. Cập nhật hoặc phát sự kiện xóa cache introspection, nếu hệ thống hỗ trợ.
5. Ghi sự kiện audit đủ để điều tra mà không lộ raw token.

**Không được mặc định rằng xóa consent record tự động thu hồi mọi access token đang còn hạn.** Điều này phụ thuộc cách AS liên kết và đánh giá token, grant và consent. Nếu AS chỉ dùng consent tại thời điểm cấp token mà không kiểm tra khi introspection, token đã cấp có thể tiếp tục hoạt động đến khi hết hạn hoặc bị thu hồi riêng.

### So sánh ba vòng đời

| Đối tượng | Mục đích | Khi hết hạn/thu hồi |
| --- | --- | --- |
| **Consent** | Ghi nhận phạm vi ủy quyền đã được người dùng/chủ thể chấp thuận | Không được tiếp tục dựa vào consent đó để cấp quyền mới |
| **Refresh token** nếu có | Credential để client xin access token mới | Không còn được dùng để xin token mới nếu đã thu hồi/hết hạn |
| **Access token** | Credential để gọi Resource Server | RS phải từ chối sau khi không còn hoạt động, xét tới cache và độ trễ đồng bộ |

### Ví dụ thu hồi và cache

Giả sử:

- 09:00:00: RS introspect token và nhận `active: true`, cache kết quả trong 20 giây.
- 09:00:03: Người dùng thu hồi consent. AS đánh dấu grant revoked và có chính sách vô hiệu hóa access token liên quan.
- 09:00:05: Client gọi lại API. Nếu RS chưa nhận invalidation, cache cũ vẫn **có thể** dẫn tới chấp nhận request.
- Sau khi cache hết hạn hoặc được xóa: RS introspect lại, AS trả `active: false` và RS từ chối.

Như vậy, **độ trễ hiệu lực thu hồi** phụ thuộc TTL cache, propagation của token store và cơ chế invalidation. Không nên hứa “bấm thu hồi là mọi RS chặn ngay tức khắc” nếu hạ tầng có cache.

RFC 7009 định nghĩa token revocation endpoint; việc **xóa consent trong ứng dụng** và việc **gửi token revocation request** là những thao tác có thể liên quan nhưng không đồng nhất về API và phạm vi tác động.

## 12. Consent từ quản trị viên và quyền thay mặt tổ chức

Trong môi trường doanh nghiệp, có thể có **admin consent**: quản trị viên được tổ chức ủy quyền để phê duyệt một số ứng dụng/quyền cho người dùng hoặc tenant.

Tuy nhiên, **admin consent không phải một hành vi chung bắt buộc của OAuth 2.0 core**. Nó là cách hệ thống danh tính/tổ chức triển khai chính sách ủy quyền. AS phải định nghĩa rõ:

- Ai có quyền phê duyệt cho tổ chức? Họ được phê duyệt loại scope/resource nào?
- Quyết định áp dụng cho một người, nhóm người hay toàn tenant?
- Người dùng có được từ chối hoặc thu hồi riêng không?
- Khi quản trị viên mất vai trò hoặc tổ chức đổi chính sách, grant đã phê duyệt còn hiệu lực thế nào?
- Scope nào nhạy cảm đến mức bắt buộc phê duyệt riêng?

Không được suy rằng một admin consent bất kỳ cho `orders:read` tự động cho phép client truy cập mọi tenant hoặc mọi Resource Server. Quyền tổ chức phải có **ranh giới rõ ràng** và RS vẫn kiểm tra quyền trên tài nguyên thực tế.

### Consent và machine-to-machine

Với **Client Credentials Grant**, không có màn hình user consent ngay trong luồng cấp token. Quyền truy cập thường được phê duyệt qua đăng ký client, quản trị IAM, quy trình admin consent hoặc policy preauthorization.

Token cấp bằng client credentials đại diện quyền của client/workload; RS **không được giả định `sub` là một người dùng đang đăng nhập**. Đừng dùng một token máy gọi máy để “thay mặt user” nếu API yêu cầu ngữ cảnh ủy quyền của người dùng cuối.

## 13. Các nguy cơ bảo mật đặc biệt ở bước consent

| Nguy cơ | Cách tấn công hoặc sai sót | Biện pháp |
| --- | --- | --- |
| **Consent phishing** | Client giả tên/logo ứng dụng tin cậy, xin scope nhạy cảm | AS kiểm soát thông tin client, xác minh nhà phát triển, làm rõ quyền |
| **Scope escalation** | Client xin thêm scope không được đăng ký/phê duyệt | Kiểm tra requested scope với allowed scope và chính sách |
| **Redirect URI attack** | Kẻ tấn công điều hướng authorization response sang domain khác | Kiểm tra redirect URI chính xác theo đăng ký và chính sách OAuth |
| **CSRF tại authorization callback** | Client xử lý response không đúng luồng | Dùng `state` ràng buộc request/response, PKCE và session controls phù hợp |
| **Authorization code interception** | Đánh cắp code trước khi client đổi token | Dùng PKCE `S256`, code dùng một lần, thời hạn ngắn, TLS |
| **Clickjacking** | Người dùng bị lừa bấm cho phép trong iframe độc hại | Header chống nhúng như CSP `frame-ancestors`; bảo vệ UI |
| **Consent fatigue / dark pattern** | Hiển thị prompt liên tục hoặc nhấn mạnh nút Cho phép | Xin quyền tối thiểu, ngữ cảnh rõ, nút Từ chối dễ thấy |
| **Cross-tenant consent confusion** | Consent tenant A bị áp dụng cho tenant B | Gắn subject/client/tenant/resource vào decision key |
| **Consent store bị chỉnh sửa** | Kẻ xấu mở rộng scope đã cấp | Bảo vệ DB/backup, phân quyền ghi, audit thay đổi |
| **Revocation không hoàn chỉnh** | Xóa consent nhưng token còn hiệu lực lâu | Thiết kế thu hồi grant/refresh/access token và cache invalidation |
| **Token lộ trong log/callback** | Credential bị sao chép và lạm dụng | HTTPS, giữ code/token khỏi log; bảo vệ redirect/callback |
| **Kết quả introspection lỗi mà RS cho qua** | RS xem outage là token hợp lệ | Fail closed khi không có kết quả cache hợp lệ |

### Ràng buộc consent với authorization request

AS cần ràng buộc quyết định consent với chính request đã được xác thực: `client_id`, redirect URI, Resource Owner, resource, scope, phiên đăng nhập và các dữ liệu quan trọng khác. Không nhận một POST “approve=true” thiếu bảo vệ rồi áp vào một request khác.

Giao diện consent thường sử dụng session và anti-CSRF token riêng. `state` thuộc về luồng giữa OAuth client và AS; nó **không tự thay thế** các cơ chế chống CSRF cho form nội bộ của AS.

### Tránh nhầm với “consent = bảo đảm chính sách sử dụng dữ liệu”

Scope và consent chủ yếu kiểm soát **quyền truy cập qua API**. Chúng không tự thực thi quy định dữ liệu sau khi một ứng dụng đã nhận và lưu bản sao. Việc xóa dữ liệu đã xuất ra, lưu giữ dữ liệu hoặc điều kiện pháp lý có thể cần các cơ chế ngoài OAuth.

## 14. Khả năng chịu lỗi của dịch vụ consent

Màn hình consent, kho grant và token issuance đều có thể nằm trên đường đi quan trọng của authorization flow.

| Sự cố | Cách xử lý hợp lý |
| --- | --- |
| Không đọc được consent store | Không giả định người dùng đã đồng ý; yêu cầu xử lý lại khi hệ thống sẵn sàng |
| Ghi consent thất bại | Không phát authorization code/token dựa trên quyết định chưa được ghi nhận đủ theo thiết kế |
| Ghi consent thành công nhưng response bị mất | Xử lý request retry có kiểm soát; tránh mở rộng quyền hoặc tạo bản ghi trùng không kiểm soát |
| Sự kiện thu hồi chưa tới RS | Chấp nhận giới hạn TTL cache đã định hoặc dùng invalidation có xác nhận nếu yêu cầu rủi ro cao |
| Chính sách scope/audience không truy cập được | Không tự cấp scope mặc định quá rộng |
| AS/introspection gặp sự cố | RS chỉ dùng cache còn hạn theo chính sách; nếu không có thì từ chối truy cập tạm thời |

Các kỹ thuật như timeout, retry có giới hạn, circuit breaker, replication và quan sát trạng thái là cần thiết. **Không retry yêu cầu consent bằng cách tự chọn “Cho phép” thay người dùng**; nếu cần yêu cầu lại quyết định, phải cung cấp đúng màn hình và ngữ cảnh an toàn.

### Nhất quán khi lưu consent và cấp grant

Giả sử AS lưu consent thành công nhưng thất bại trước khi phát authorization code. Quyết định có thể vẫn nằm trong consent store theo chính sách lưu của hệ thống. Điều này không có nghĩa client đã nhận authorization code hay token, và việc retry không được tạo ra quyền rộng hơn đã chấp thuận.

Với các bước nhiều transaction, cần thiết kế idempotency hoặc cơ chế phục hồi phù hợp, đồng thời không cho phép một authorization code bị đổi nhiều lần. **Thao tác consent và phát hành access token có vòng đời riêng**, nhưng phải có liên kết để thu hồi an toàn.

## 15. Ghi log, audit và kiểm chứng consent

Các trường audit hữu ích, tùy yêu cầu bảo vệ dữ liệu:

- Thời điểm sự kiện, request ID và danh tính client.
- Subject/tenant đã được xác minh, phù hợp chính sách dữ liệu cá nhân.
- Resource và scope được yêu cầu so với scope thực sự chấp thuận.
- Kết quả: chấp thuận, từ chối, dùng lại consent, yêu cầu consent lại hoặc thu hồi.
- Version của thông tin đã hiển thị hoặc chính sách quyết định, nếu cần phục vụ giải trình.
- Liên kết tới grant ID/consent ID và tác nhân thực hiện thao tác thu hồi.

**Không ghi** raw authorization code, access token, refresh token, PKCE verifier, client secret, cookie phiên hoặc dữ liệu riêng tư không cần thiết vào log. Nếu cần truy vết, dùng request ID và ID bản ghi nội bộ được kiểm soát.

### Kiểm thử tối thiểu

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Client xin scope ngoài allowed scope | AS từ chối/giới hạn theo chính sách; không cấp quyền vượt |
| Người dùng chọn Từ chối | Không cấp authorization code/token cho yêu cầu đó |
| Người dùng đồng ý `orders:read` | Token phát hành không có `orders:write` khi chưa được phép |
| Consent `orders:read` còn hạn, cùng client/resource | Có thể tái sử dụng nếu policy cho phép |
| Client xin thêm `orders:write` | Cần kiểm tra lại chính sách và consent mới nếu yêu cầu |
| Consent của client A bị dùng cho client B | Không được áp dụng |
| Consent của tenant A bị dùng cho tenant B | Không được áp dụng |
| `redirect_uri` không khớp đăng ký | Không redirect authorization response đến địa chỉ sai |
| Authorization callback có `state` không khớp | Client không xử lý như thành công |
| Form consent thiếu chống CSRF | Request bị từ chối |
| Consent bị thu hồi, client xin token mới theo grant cũ | AS từ chối theo chính sách thu hồi |
| Access token cũ đã thu hồi, RS introspect lại | `active: false` theo chính sách AS |
| Access token cũ đã thu hồi, RS còn cache active | Hành vi trong giới hạn TTL/invalidation đã được thiết kế |
| Consent store mất kết nối | AS không ngầm chấp thuận; trả lỗi phù hợp |
| Token `active: true` nhưng sai audience | RS từ chối |
| Token đúng audience/scope nhưng sai chủ sở hữu đơn hàng | RS từ chối |

## 16. Tình huống xuyên suốt: Expense Reporter kết nối Orders API

**Mục tiêu:** người dùng `user-123` cho phép một ứng dụng bên thứ ba tổng hợp chi tiêu từ đơn hàng, chỉ quyền đọc, tại Orders API.

**Luồng chính:**

1. Expense Reporter bắt đầu Authorization Code Flow với PKCE, yêu cầu `orders:read` và resource Orders API.
2. AS kiểm tra client, redirect URI, phiên người dùng, scope và audience được phép.
3. AS hiển thị consent: “Expense Reporter muốn đọc lịch sử đơn hàng”. Người dùng chọn **Cho phép**.
4. AS ghi consent gắn với `user-123`, `expense-reporter`, `orders-api` và `orders:read`.
5. AS phát authorization code ràng buộc client/PKCE và sau đó cấp opaque access token với TTL 15 phút khi code được đổi hợp lệ.
6. Expense Reporter gọi `GET /v1/orders/123`. Orders API introspect token và kiểm tra `active=true`, audience `orders-api`, scope `orders:read`, sau đó xác nhận order 123 thuộc quyền của `user-123`.
7. Expense Reporter muốn xóa đơn hàng, xin scope `orders:delete`. AS kiểm tra chính sách và consent mới; không tự nâng quyền từ scope đọc sang xóa.
8. Người dùng thu hồi quyền từ trang “Ứng dụng đã kết nối”. AS vô hiệu hóa grant và token liên quan theo chính sách, ngăn xin token mới không được phép.
9. RS từ chối token đã inactive sau khi cache hợp lệ hết hạn hoặc được invalidate. Nếu AS tạm lỗi và RS không còn bằng chứng hợp lệ, RS không tự mở quyền truy cập.

**Trường hợp biên:** Nếu người dùng chọn Từ chối ở bước 3, AS trả authorization error khi có redirect URI an toàn. Nếu người dùng chấp thuận nhưng ghi consent thất bại, AS không được coi thao tác phê duyệt đã hoàn tất để mở quyền ngoài trạng thái có thể kiểm chứng.

## 17. Consent với opaque token so với JWT

| Góc nhìn | Opaque access token + introspection | JWT access token xác minh cục bộ |
| --- | --- | --- |
| Consent diễn ra ở đâu? | Tại AS trong authorization flow | Cũng tại AS trong authorization flow |
| Consent quyết định điều gì? | Phạm vi mà AS được phép cấp cho client | Tương tự; grant không phụ thuộc định dạng token |
| RS lấy scope/audience từ đâu? | Metadata do AS trả qua introspection hoặc hợp đồng xác minh | Claims được ký trong JWT sau khi RS kiểm chứng chữ ký và chính sách |
| Thu hồi consent ảnh hưởng token cũ thế nào? | AS có thể làm token inactive; hiệu lực đến RS theo introspection/cache | JWT đã ký không tự đổi; thường cần TTL ngắn, denylist hoặc tra cứu bổ sung |
| Tính sẵn sàng khi AS lỗi | RS có thể phụ thuộc AS nếu cache introspection hết hạn | RS thường xác minh cục bộ khi còn khóa/cấu hình phù hợp |
| Trách nhiệm phân quyền tài nguyên | RS vẫn cần kiểm tra audience, scope, object/tenant policy | RS vẫn phải kiểm tra tương tự |

**Consent là một phần của quy trình cấp quyền OAuth, không phải tính năng độc quyền của opaque token.** Khác biệt chủ yếu xuất hiện khi thực thi thay đổi hoặc thu hồi: opaque token thường cho phép AS cập nhật trạng thái tập trung được phản ánh tại lần introspection mới, nhưng cache có thể trì hoãn.

## 18. Câu hỏi tự kiểm tra

1. Một người dùng đăng nhập thành công vào AS có đồng nghĩa đã consent cho client bên thứ ba không? Vì sao?
2. Consent `orders:read` có cho phép client gọi endpoint yêu cầu `orders:delete` không?
3. Tại sao AS phải đối chiếu `client_id`, scope và audience với bản ghi đăng ký trước khi hiển thị consent?
4. Nếu client xin quyền mới sau vài tuần, khi nào AS cần yêu cầu incremental consent?
5. Màn hình consent phải lấy tên client và mô tả scope từ nguồn nào để hạn chế consent phishing?
6. Nếu consent đã được thu hồi nhưng opaque token còn được cache tại RS, rủi ro gì phát sinh?
7. Vì sao thu hồi consent, thu hồi refresh token và thu hồi access token có thể cần ba thao tác khác nhau?
8. Admin consent có tự động cho phép client đọc mọi tài nguyên của mọi người dùng trong tổ chức không?
9. AS mất kết nối với consent store thì có thể “mặc định đồng ý” để tăng availability không?
10. Token được AS introspect là `active: true`; RS còn phải kiểm tra những gì?

### Ghi nhớ

**Consent** giúp Resource Owner hiểu và chấp thuận phạm vi truy cập mà một OAuth client đề nghị. **Authorization Server** chịu trách nhiệm xác thực chủ thể khi cần, xác minh client, chính sách scope/audience, lưu và áp dụng quyết định consent trước khi phát hành token. Consent có thể được ghi nhận hoặc tái sử dụng theo chính sách; màn hình tương tác không bắt buộc trong mọi OAuth grant.

Khi dùng **opaque access token**, RS xác minh hiệu lực bằng **introspection**, rồi vẫn phải kiểm tra scope, audience và quyền trên tài nguyên. Thu hồi consent cần được phối hợp với grant, refresh token, access token và cache để thay đổi quyền có hiệu lực trong giới hạn đã thiết kế.

### Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): mô hình Resource Owner, authorization endpoint, authorization code và xử lý lỗi.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): PKCE bảo vệ việc đổi authorization code.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection, `active` và metadata.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách dùng bearer token tại Resource Server.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): giao diện thu hồi token.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience khi xin quyền.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các khuyến nghị bảo mật OAuth hiện đại.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): các tính năng mở rộng liên quan `prompt=consent` và `offline_access` trong OIDC.
