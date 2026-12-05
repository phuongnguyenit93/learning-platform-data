# Gia hạn token trong OAuth 2.0

## 1. Vì sao access token cần được gia hạn?

Trong OAuth 2.0, **access token** là bằng chứng cho phép Client gọi một **Resource Server (RS)** với những quyền đã được cấp. Để hạn chế tác hại khi token bị lộ, Authorization Server (AS) thường phát hành access token có **thời hạn sử dụng hữu hạn**. Hết thời hạn, RS phải từ chối token, kể cả khi Client vẫn cần tiếp tục làm việc.

Ví dụ: một ứng dụng quản trị đang hiển thị báo cáo. Người dùng đăng nhập lúc 09:00 và được cấp access token tồn tại 10 phút. Đến 09:10, ứng dụng phải có cách lấy token mới nếu muốn tiếp tục gọi API. Việc bắt người dùng nhập lại mật khẩu sau mỗi 10 phút sẽ làm giảm trải nghiệm và cũng không cần thiết nếu AS đã cấp quyền cho một phiên dài hơn.

**Gia hạn token** là quy trình Client lấy **access token mới** sau một khoảng sử dụng mà không nhất thiết buộc người dùng tương tác xác thực lại. Trong triển khai thông dụng, Client sử dụng **refresh token** tại token endpoint. Tuy nhiên, không phải Client hoặc luồng OAuth nào cũng được cấp refresh token: một số Client phải thực hiện lại authorization flow, còn Client dùng `client_credentials` thường chỉ cần yêu cầu access token mới bằng chính grant đó.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, cần đặc biệt phân biệt:

- **Hết hạn access token:** RS không được tiếp tục chấp nhận token đã hết hạn.
- **Lấy token mới:** Client trao đổi với AS, thường sử dụng refresh token nếu được cấp.
- **Xác minh token mới:** với opaque access token, RS thường dựa vào **introspection** để xác minh hiệu lực, scope, audience, thời hạn và trạng thái thu hồi.
- **Thu hồi:** AS có thể chấm dứt hiệu lực của token hoặc quyền đã cấp trước thời điểm hết hạn; việc gia hạn phải tôn trọng trạng thái đó.

Gia hạn đúng là sự phối hợp giữa **trải nghiệm liên tục**, **giới hạn quyền truy cập**, **an toàn khi token bị đánh cắp** và **khả năng chịu lỗi của hệ thống**.

## 2. Phân biệt ba loại thông tin trong vòng đời token

| Thành phần | Mục đích | Ai sử dụng? | Điểm cần chú ý |
| --- | --- | --- | --- |
| **Access token** | Gọi API được bảo vệ | Client gửi đến RS | Thời hạn ngắn; RS phải xác minh token trên mỗi yêu cầu theo chính sách |
| **Refresh token** | Yêu cầu AS cấp access token mới, nếu được cấp | Client gửi **chỉ đến token endpoint của AS** | Bí mật có giá trị cao; cần lưu trữ an toàn, giới hạn vòng đời, phát hiện sử dụng lại |
| **Authorization grant/quyền đã cấp** | Cơ sở pháp lý và kỹ thuật để AS phát hành token | AS quản lý | Có thể bị thu hồi, hết hạn hoặc thay đổi; refresh token không tạo quyền vô hạn |

Hai thời hạn **không nhất thiết bằng nhau**. Chẳng hạn, AS có thể cấp access token 10 phút và cho phép một refresh token duy trì phiên lâu hơn, nhưng giới hạn tối đa thời gian gia hạn, thời gian không hoạt động và quy trình xác thực lại theo chính sách.

**Không suy từ một access token ngắn hạn rằng refresh token phải tồn tại lâu vô hạn.** Refresh token có thể không được cấp, có thể chỉ dùng một lần, bị quay vòng, hết hạn, bị thu hồi hoặc bị ràng buộc với một Client cụ thể.

### Opaque và JWT có ảnh hưởng đến việc gia hạn không?

*Opaque* và *JWT* mô tả cách biểu diễn access token; **refresh token grant là cơ chế OAuth 2.0**, không phải tính năng riêng của một định dạng access token. AS có thể phát hành access token opaque mới sau khi Client dùng refresh token, hoặc phát hành JWT access token mới tùy cấu hình hệ thống. Client không nên quyết định cách gia hạn bằng cách tự phân tích cấu trúc của access token.

Với JWT, RS thường kiểm tra chữ ký và claim `exp`. Với opaque, RS thường kiểm tra qua introspection; AS có thể trả các metadata như `active`, `exp`, `scope`, `aud`. Dù xác minh theo cách nào, **một access token đã hết hạn không được kéo dài tuổi thọ bằng cách sửa nội dung, tái sử dụng bản cache cũ hoặc bỏ qua kiểm tra**.

## 3. Refresh token grant diễn ra như thế nào?

Giả sử người dùng đã cấp quyền thông qua Authorization Code Flow với PKCE và AS quyết định cấp refresh token cho Client. Khi access token gần hết hạn hoặc đã hết hạn:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant A as Authorization Server
    participant R as Resource Server
    U->>C: Đã đăng nhập và dùng ứng dụng
    Note over C: Access token sắp hết hạn
    C->>A: POST /token, grant_type=refresh_token
    Note over A: Xác thực Client nếu cần, kiểm tra refresh token<br/>và quyền đã cấp
    A-->>C: Access token mới, thời hạn mới<br/>và có thể có refresh token mới
    C->>R: Gọi API với access token mới
    R->>A: Introspection nếu token là opaque và RS sử dụng cơ chế này
    A-->>R: Trạng thái, scope, audience, exp...
    R-->>C: Phản hồi nếu token và quyền đều hợp lệ
```

Đây là bước **Client ↔ AS**, không phải bước **RS ↔ AS**. Introspection giúp RS **kiểm tra** access token; nó **không gia hạn** token cho Client. RS không được nhận refresh token trong lời gọi API thông thường.

Yêu cầu theo RFC 6749, giả định một **confidential Client** dùng phương thức xác thực phù hợp tại token endpoint:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_example_current
```

Một phản hồi thành công minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "otk_example_next",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read",
  "refresh_token": "rt_example_next"
}
```

Các giá trị trên chỉ dùng để học, **không phải token thật**. Trường `expires_in` biểu thị số giây access token mới dự kiến còn hiệu lực theo phản hồi của AS. `refresh_token` trong phản hồi **có thể có hoặc không**, tùy AS và chính sách quay vòng. Client cần xử lý cả hai trường hợp; nếu nhận refresh token mới thì bảo vệ và chuyển sang dùng đúng token mới theo hợp đồng của AS.

Một **public Client** (ví dụ ứng dụng di động hoặc SPA chạy trên trình duyệt) không thể bảo vệ một `client_secret` nhúng trong mã nguồn như confidential Client. Nó phải dùng phương thức và chính sách AS hỗ trợ cho public Client, không sao chép nguyên cách dùng HTTP Basic của ví dụ trên.

### AS kiểm tra những gì trước khi phát hành token mới?

AS phải áp dụng chính sách phù hợp để xác định:

1. Refresh token có thật, còn hạn, chưa bị thu hồi và có đúng trạng thái sử dụng không.
2. Refresh token có được cấp cho **Client đang yêu cầu** hay không; có thỏa ràng buộc sender-constraining nếu được áp dụng không.
3. Authorization grant liên quan vẫn còn hợp lệ; người dùng, Client, phiên, consent hoặc chính sách tổ chức có bị vô hiệu hóa không.
4. Scope mới có vượt quyền đã cấp không. Với refresh token grant, Client **không được dùng yêu cầu gia hạn để mở rộng scope vượt quyền ban đầu**.
5. Nếu token có audience/resource restriction, access token mới phải tuân thủ những ràng buộc AS đã xác lập.
6. Có cần quay vòng refresh token, phát hành token mới, hoặc yêu cầu người dùng xác thực lại không.

RS vẫn phải kiểm tra token mới trên từng yêu cầu: việc AS phát hành thành công **không loại bỏ** trách nhiệm kiểm tra scope, audience và quyền trên từng tài nguyên cụ thể.

## 4. Khi nào nên bắt đầu gia hạn?

Client có hai cách phổ biến:

| Chiến lược | Cách làm | Ưu điểm | Rủi ro/đánh đổi |
| --- | --- | --- | --- |
| **Chủ động (proactive)** | Đổi token trước khi hết hạn, ví dụ khi còn khoảng 60 giây | Giảm nguy cơ API request đang chạy gặp token hết hạn | Có thể phát sinh lượt gia hạn không cần thiết khi người dùng không còn hoạt động |
| **Khi cần (on demand)** | Trước yêu cầu API, kiểm tra hạn dự kiến và gia hạn nếu token đã hoặc sắp hết hạn | Giảm số lượt refresh khi ứng dụng ít hoạt động | Request đầu tiên sau thời gian rảnh phải chờ token endpoint |
| **Phản ứng với lỗi xác thực** | Khi RS trả lỗi token hết hiệu lực, Client thử gia hạn theo chính sách rồi gửi lại yêu cầu nếu an toàn | Xử lý được token bị chấm dứt sớm hoặc đồng hồ lệch | Cần phân biệt lỗi xác thực, chống lặp vô hạn và tránh gửi lại thao tác không idempotent |

Thực tế có thể kết hợp **on demand + chủ động gần hạn**, kèm xử lý lỗi `401` có giới hạn. Không nên refresh theo vòng lặp liên tục chỉ vì một API trả `403 Forbidden`: thiếu quyền là vấn đề chính sách, token mới chưa chắc giải quyết được.

### Tính thời điểm token sắp hết hạn

Giả sử AS trả `expires_in = 600`. Client lưu thời điểm nhận token dựa trên **đồng hồ đơn điệu** khi có thể (để đo thời gian đã trôi qua), rồi gia hạn trước hạn với một khoảng đệm:

```text
issued_at_mono = monotonic_now()
expires_in_seconds = 600
skew_buffer_seconds = 60      # ví dụ cấu hình, không phải chuẩn OAuth

function should_refresh():
    age = monotonic_now() - issued_at_mono
    return age >= expires_in_seconds - skew_buffer_seconds
```

Khoảng đệm cần xét đến latency, hàng đợi, thời gian chạy request, tình trạng mạng và sai lệch đồng hồ. Nếu `expires_in` nhỏ hơn khoảng đệm, cần dùng chính sách phù hợp và tránh vòng lặp refresh ngay sau khi vừa được cấp token. Không trông chờ RS bỏ qua `exp` chỉ vì phía Client chưa kịp refresh.

Với browser SPA, timer chạy nền có thể bị trình duyệt tạm dừng. Vì thế kiểm tra trước API request và khi tab hoạt động trở lại thường đáng tin cậy hơn một timer duy nhất. Nếu người dùng đã rời ứng dụng, không có lý do mặc định phải duy trì việc gia hạn mãi mãi.

## 5. Rotation: vì sao phải bảo vệ refresh token nghiêm ngặt?

Access token thường tồn tại ngắn và được gửi tới API. Refresh token có thể cho phép lấy nhiều access token mới, nên nếu bị lộ, kẻ tấn công có thể kéo dài quyền truy cập hơn nhiều so với thời hạn của một access token riêng lẻ.

**Refresh token rotation** là kỹ thuật AS phát hành refresh token mới sau một lần sử dụng hợp lệ và vô hiệu hóa refresh token trước đó. Ví dụ:

```text
AS cấp lần đầu:          access_1 + refresh_1
Client dùng refresh_1:   access_2 + refresh_2   (refresh_1 hết hiệu lực)
Client dùng refresh_2:   access_3 + refresh_3   (refresh_2 hết hiệu lực)
...                      ...
```

Nếu một kẻ tấn công sao chép `refresh_1` rồi dùng lại sau khi nó đã bị tiêu thụ, AS có thể phát hiện **reuse/replay**. Tùy chính sách, AS có thể chấm dứt toàn bộ *refresh-token family* hoặc grant liên quan và yêu cầu xác thực lại. Mục tiêu là giảm giá trị của token bị đánh cắp và phát hiện tranh chấp quyền sở hữu token.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp lệ
    participant A as Authorization Server
    participant X as Kẻ tấn công
    C->>A: Dùng refresh_1
    A-->>C: access_2 + refresh_2, vô hiệu refresh_1
    X->>A: Dùng lại refresh_1 bị đánh cắp
    A->>A: Phát hiện token đã bị dùng lại
    A-->>X: Từ chối (ví dụ invalid_grant)
    Note over A: Có thể thu hồi token family/grant theo chính sách
    C->>A: Dùng refresh_2 sau sự kiện replay
    A-->>C: Có thể bị từ chối, phải xác thực lại
```

Theo các khuyến nghị bảo mật OAuth hiện đại, refresh token được cấp cho **public Client** cần dùng rotation **hoặc** cơ chế *sender-constraining* (ràng buộc token với một khóa/bên gửi) để phát hiện hoặc ngăn replay, tùy khả năng hệ thống. Sender-constrained refresh token như mTLS hoặc DPoP (khi phù hợp) khiến chỉ bên có khóa hợp lệ mới có thể dùng token, nhưng không thay thế việc bảo vệ khóa và kiểm soát vòng đời.

**Rotation không đồng nghĩa mỗi lần gia hạn là một phiên mới**. Nó là thay đổi vật mang quyền trong cùng phạm vi grant được cho phép, chịu giới hạn thời hạn tối đa, thời gian không hoạt động và chính sách AS.

### Hai tình huống khó trong rotation

**Gọi refresh đồng thời:** nếu năm request cùng phát hiện token gần hạn và đều gửi `refresh_1`, chỉ một request có thể thành công; bốn request còn lại có thể bị AS coi là reuse. Hệ thống cần cơ chế **single-flight** hoặc khóa theo phiên để bảo đảm chỉ một yêu cầu refresh dùng token hiện hành.

**Mất phản hồi từ AS:** AS có thể đã tiêu thụ `refresh_1`, phát hành `refresh_2`, nhưng phản hồi bị mất vì mạng lỗi. Client không biết token mới. Gửi lại `refresh_1` một cách mù quáng có thể bị coi là replay và làm mất cả phiên. Cần thiết kế theo hành vi đã được AS công bố (cơ chế tránh trùng lặp, cửa sổ chuyển tiếp rất ngắn khi AS hỗ trợ và kiểm soát rủi ro, hoặc xác thực lại). **Không giả định retry cùng refresh token luôn an toàn.**

Một khoảng chuyển tiếp (*grace period*) cho rotation nếu AS hỗ trợ có thể giảm lỗi tranh chấp, nhưng cũng mở cửa sổ cho việc sử dụng lại token bị đánh cắp; cần cân nhắc và đo đạc.

## 6. Quản lý gia hạn đồng thời tại Client

Trong ứng dụng thật, nhiều API request thường xuất phát cùng lúc. Một cách triển khai là gom các request refresh lại thành **một promise đang chạy**, các request khác cùng chờ kết quả:

```javascript
// Giả mã minh họa; không xử lý đầy đủ lưu trữ, HTTP, lỗi hay CSRF.
let currentAccessToken = null;
let tokenExpiresAt = 0;
let refreshInFlight = null;

async function getUsableAccessToken() {
  if (currentAccessToken && Date.now() < tokenExpiresAt - 60_000) {
    return currentAccessToken;
  }
  if (refreshInFlight) return refreshInFlight;

  refreshInFlight = (async () => {
    // Hàm này gọi AS; việc đọc/lưu refresh token phải bảo mật,
    // và nếu AS trả refresh token mới thì thay thế nguyên tử.
    const result = await refreshAtAuthorizationServer();
    currentAccessToken = result.access_token;
    tokenExpiresAt = Date.now() + result.expires_in * 1000;
    return currentAccessToken;
  })();

  try {
    return await refreshInFlight;
  } finally {
    refreshInFlight = null;
  }
}
```

Đoạn trên chỉ minh họa **single-flight trong một tiến trình**. Nếu ứng dụng chạy nhiều tab, nhiều tiến trình hoặc nhiều instance backend, cần phối hợp phù hợp với kiến trúc, ví dụ khóa theo session, hàng đợi hay kho trạng thái dùng chung. Không thể chỉ dùng biến toàn cục như ví dụ để ngăn race giữa các instance khác nhau.

Thao tác cập nhật refresh token khi rotation phải **nguyên tử ở cấp phiên**: nếu nhận `refresh_2`, không được để một tiến trình khác tiếp tục dùng `refresh_1` do dữ liệu cũ. Nếu lỗi hoặc mất phản hồi làm trạng thái không còn xác định, hệ thống cần chiến lược khôi phục theo hợp đồng của AS.

### Gửi lại request API sau khi gia hạn

Nếu RS trả `401 Unauthorized` do access token đã hết hạn, Client có thể lấy token mới rồi **thử lại tối đa một lần** nếu phù hợp. Cần đặc biệt cẩn thận với request thay đổi dữ liệu:

- Chỉ retry tự động khi biết chắc request trước **chưa được thực hiện**, hoặc thao tác có **idempotency key**/cơ chế chống lặp được API hỗ trợ.
- Nếu request tạo thanh toán/đơn hàng có kết quả không rõ, trước tiên phải tra cứu trạng thái hoặc dùng idempotency key; không gửi lại mù quáng.
- Nếu refresh thất bại vì `invalid_grant`, không tiếp tục lặp refresh với token cũ.
- Không dùng `403 Forbidden` như tín hiệu chung để refresh; có thể là thiếu scope hoặc không đủ quyền trên dữ liệu.

## 7. Quyền và audience khi gia hạn token

Refresh token cho phép Client yêu cầu access token mới **trong giới hạn grant đã được cấp**, không phải cơ chế xin thêm quyền.

Ví dụ Client đã được cho phép `orders.read` và `profile.read`. Khi refresh, Client có thể yêu cầu scope hẹp hơn nếu AS hỗ trợ, nhưng không thể mặc nhiên thêm `orders.write`:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_example_current&scope=orders.read
```

Theo OAuth 2.0, `scope` ở refresh request là tùy chọn; nếu có thì phạm vi yêu cầu **không được vượt** phạm vi đã cấp ban đầu. Tùy cấu hình, AS có thể trả scope mới đã thu hẹp, từ chối request hoặc áp dụng chính sách riêng trong giới hạn an toàn. Client phải dùng `scope` trong phản hồi nếu có, không tự gắn quyền mà token mới chưa được cấp.

**Audience/resource** cũng cần được quản lý độc lập với scope. Token dành cho `https://orders-api.example.test` không được tự động dùng ở `https://billing-api.example.test` chỉ vì cùng có `orders.read`. Các cơ chế chỉ định resource indicator (ví dụ RFC 8707) và cách AS gắn `aud` có thể khác nhau theo sản phẩm. Việc yêu cầu token cho API khác phải tuân thủ chính sách và những quyền AS đã cấp.

AS có thể thay đổi quyền trong quá trình một phiên đang tồn tại. Nếu người dùng mất quyền `orders.read`, hành vi hợp lý là AS **không tiếp tục phát hành token có quyền đó**; có thể thu hồi hoặc điều chỉnh grant. RS không được dựa vào một cache introspection quá hạn để tiếp tục chấp nhận token cũ.

## 8. Gia hạn khi dùng opaque access token và introspection

Trong kiến trúc token opaque, Client sử dụng access token như một chuỗi không mang metadata mà nó có thể tự kiểm tra đáng tin cậy. **Đừng parse tiền tố token để tính hạn**. Client có thể dựa vào thời hạn do AS cung cấp khi cấp token (ví dụ `expires_in`), còn RS xác minh token theo cơ chế tin cậy:

```mermaid
flowchart TD
    A[Client cần gọi API] --> B{Access token sắp hết hạn?}
    B -- Có --> C[Client yêu cầu AS gia hạn]
    C --> D{Gia hạn thành công?}
    D -- Không --> E[Xử lý lỗi hoặc xác thực lại]
    D -- Có --> F[Dùng access token mới]
    B -- Không --> F
    F --> G[RS nhận bearer token]
    G --> H[RS dùng introspection hoặc cache còn hạn]
    H --> I{Token hợp lệ và đủ quyền?}
    I -- Có --> J[Cho phép thao tác]
    I -- Không --> K[Từ chối]
```

Phân biệt **hai hệ thống cache** dễ gây nhầm lẫn:

| Cache | Chủ sở hữu | Chứa gì? | Điều kiện an toàn |
| --- | --- | --- | --- |
| **Trạng thái token phía Client** | Client | Access token mới, hạn dự kiến và trạng thái refresh đang chạy | Không dùng token đã hết hạn; bảo vệ token và tránh race |
| **Cache introspection phía RS** | RS/gateway | Metadata xác minh `active`, scope, audience, exp... của token đã kiểm tra | TTL giới hạn, không kéo dài quá `exp`, không bỏ qua thu hồi/chính sách |

Khi Client refresh và nhận một opaque token **mới**, RS phải kiểm tra token đó như một giá trị mới. Không được suy ra nó hợp lệ chỉ vì token trước cùng Client đã từng hợp lệ. RS cũng cần tránh nhầm lẫn cache giữa token, issuer, tenant hoặc ngữ cảnh RS.

Gia hạn **không đồng nghĩa token cũ lập tức mất hiệu lực**: AS có thể cho phép các access token đang còn hạn tiếp tục hoạt động, hoặc thu hồi chúng theo chính sách. Nếu cần chặn quyền ngay, phải thiết kế quy trình thu hồi và cơ chế RS nhận biết trạng thái mới; đổi refresh token đơn thuần không bảo đảm các access token cũ biến mất.

## 9. Xử lý lỗi tại token endpoint và RS

Hệ thống cần nhận diện nguyên nhân thất bại để quyết định **retry, yêu cầu xác thực lại hay thông báo sự cố**:

| Tình huống | Phản hồi/hành vi điển hình | Cách Client/RS xử lý |
| --- | --- | --- |
| Access token hết hạn khi gọi RS | Thường `401 Unauthorized`, có thể kèm `WWW-Authenticate: Bearer error="invalid_token"` | Client cân nhắc refresh một lần rồi gửi lại request an toàn |
| Refresh token hết hạn/đã thu hồi/sai Client hoặc grant không còn hợp lệ | Token endpoint thường trả `invalid_grant` | Xóa trạng thái token không còn tin cậy, bắt đầu lại authorization flow khi cần |
| Client confidential xác thực thất bại tại AS | Lỗi `invalid_client` theo phương thức xác thực | Kiểm tra cấu hình/secret, không lặp request vô hạn |
| Grant không được AS hỗ trợ | `unsupported_grant_type` | Sửa cấu hình/tích hợp theo grant được hỗ trợ |
| Token endpoint timeout hoặc `5xx` | Không biết request refresh có được xử lý hay chưa | Retry theo chính sách AS và nhận thức rủi ro rotation; tránh reuse mù quáng |
| Token mới thiếu scope cần thiết | RS có thể trả `403 Forbidden` và `insufficient_scope` | Yêu cầu cấp quyền đúng qua authorization flow nếu được phép; refresh không tự tăng quyền |
| RS không gọi được introspection và không có cache hợp lệ | Không thể xác minh access token opaque | RS từ chối an toàn, có thể trả lỗi dịch vụ `503` theo hợp đồng |

Không phải mọi `401` đều do hết hạn; có thể token sai audience, chữ ký không hợp lệ, token bị thu hồi hoặc Client đang gửi token tới sai RS. Trước khi tự động refresh, Client nên phân biệt tín hiệu lỗi mà API cung cấp và giới hạn số lần thử. Khi AS hoặc RS đang gặp sự cố, nhiều Client retry cùng lúc có thể gây **retry storm**. Cần backoff, jitter, rate limit/circuit breaker và giới hạn concurrency khi phù hợp.

### Đường đi an toàn khi phiên gia hạn kết thúc

Khi refresh token bị từ chối vì mất quyền hoặc hết hạn không thể khôi phục, ứng dụng cần chấm dứt việc gọi API bằng access token không còn tin cậy, xóa bí mật phù hợp khỏi vị trí lưu trữ, và đưa người dùng về bước xác thực/cấp quyền lại. Trải nghiệm cần giải thích đơn giản rằng phiên cần được xác nhận lại, không hiển thị refresh token hoặc chi tiết bí mật trong thông báo lỗi.

## 10. Lưu refresh token ở đâu?

Không có một cách lưu chung cho mọi loại Client. Nguyên tắc là **giảm khả năng đánh cắp và phạm vi sử dụng bí mật**.

| Môi trường | Hướng xử lý | Rủi ro cần kiểm soát |
| --- | --- | --- |
| **Backend/confidential Client** | Lưu refresh token phía máy chủ trong kho bí mật hoặc dữ liệu được mã hóa với quyền truy cập hạn chế | Rò rỉ database, log, secret, kiểm soát phiên và phân quyền nội bộ |
| **Browser SPA** | Ưu tiên kiến trúc backend-for-frontend khi phù hợp để giữ token nhạy cảm phía server; nếu public Client nhận refresh token thì tuân thủ chính sách AS, rotation/sender-constraining và phòng vệ XSS | XSS, mã JavaScript bên thứ ba, lưu trữ trình duyệt, CSRF khi dùng cookie phiên |
| **Ứng dụng di động** | Sử dụng vùng lưu trữ bảo mật do nền tảng hỗ trợ và Authorization Code + PKCE | Thiết bị bị xâm nhập, sao lưu bí mật, đồng bộ nhiều phiên |
| **Dịch vụ máy tới máy dùng client_credentials** | Thường xin access token mới bằng `client_credentials` thay vì giữ refresh token | Bảo vệ client credential/private key và giới hạn quyền dịch vụ |

**Không nhúng client secret vào ứng dụng có thể tải về hoặc mã JavaScript trình duyệt** rồi coi đó là confidential Client. Cần phân biệt loại Client theo khả năng bảo vệ bí mật thực tế.

Các biện pháp nền tảng:

- Chỉ truyền refresh token tới AS qua HTTPS; không gửi trong URL, query log, analytics, trace hoặc gọi RS.
- Hạn chế khả năng truy cập token trong bộ nhớ và nơi lưu trữ; không ghi thẳng token vào lỗi ứng dụng hay báo cáo giám sát.
- Dùng refresh token rotation hoặc sender-constraining cho public Client theo yêu cầu bảo mật thích hợp.
- Thiết lập **idle timeout**, **absolute lifetime**, giới hạn phiên và cơ chế revoke khi đăng xuất hoặc mất thiết bị nếu AS hỗ trợ.
- Khi đăng xuất, xóa trạng thái Client và gửi yêu cầu thu hồi qua AS khi khả dụng; RFC 7009 định nghĩa token revocation endpoint. Việc xóa token **chỉ ở Client** không tự bảo đảm token bị đánh cắp cũng hết hiệu lực.
- Phân biệt yêu cầu lấy token cho phiên người dùng với quyền của dịch vụ; không chia sẻ một refresh token giữa nhiều người dùng.

## 11. Một ví dụ end-to-end: phiên người dùng 45 phút

Giả sử ứng dụng quản lý đơn hàng dùng OAuth 2.0 Authorization Code + PKCE. AS cấp:

```json
{
  "access_token": "otk_example_A",
  "expires_in": 600,
  "token_type": "Bearer",
  "scope": "orders.read orders.write",
  "refresh_token": "rt_example_1"
}
```

Ứng dụng cần duy trì phiên người dùng trong 45 phút nếu quyền vẫn còn hợp lệ. Một diễn biến có thể xảy ra:

| Thời điểm minh họa | Sự kiện | Quyết định |
| --- | --- | --- |
| 09:00 | Nhận access token A hạn 10 phút và refresh token 1 | Lưu token theo chính sách, chuẩn bị kiểm tra trước request |
| 09:09 | Token A gần hạn; người dùng chuẩn bị gọi API | Chỉ một tiến trình gọi AS bằng refresh token 1 |
| 09:09 | AS trả access token B và refresh token 2 | Thay refresh token 1 bằng 2 an toàn; dùng access token B cho request mới |
| 09:15 | RS introspect token B và nhận `active: true`, đúng `aud`, đủ `scope` | RS vẫn kiểm tra quyền với từng đơn hàng |
| 09:25 | Quản trị viên rút quyền `orders.write` của người dùng | AS cập nhật chính sách; cần xem xét thu hồi token đang hoạt động và độ trễ cache |
| 09:28 | Client thử gia hạn với refresh token còn hiệu lực | AS không được cấp thêm quyền ghi ngoài grant/chính sách hiện tại; có thể cấp token scope hẹp hơn hoặc yêu cầu cấp quyền lại |
| 09:45 | Người dùng đăng xuất | Xóa trạng thái Client; gửi yêu cầu revoke thích hợp khi hỗ trợ |

Các con số thời gian chỉ minh họa. Quan trọng là **refresh không được khôi phục quyền đã bị rút**. Với opaque token, RS phải dựa vào introspection/cache hợp lệ để xác minh token mới; việc thu hồi token cũ có độ trễ phụ thuộc chính sách xác minh, không được giả định là tức thời.

### Trường hợp có request đang chạy lúc refresh

Nếu một request bắt đầu với token A ngay trước 09:10, token có thể hết hạn trước khi RS xử lý. Client cần chấp nhận rằng API có thể trả lỗi xác thực dù Client đã kiểm tra hạn dự kiến. Một khoảng đệm trước hạn giúp giảm rủi ro, nhưng không bảo đảm tuyệt đối khi mạng và hàng đợi biến động.

Trong mọi tình huống, không gửi **cả access token A lẫn B** vào một request, không tự điều chỉnh `exp` của JWT, và không sửa metadata introspection để “giữ phiên”.

## 12. Thiết kế gia hạn có thể chịu lỗi và quan sát được

Gia hạn token là một phần của luồng đăng nhập lâu dài nên cần có chỉ số đo lường, nhưng phải tránh ghi giá trị token vào log.

| Chỉ số nên theo dõi | Ý nghĩa |
| --- | --- |
| Tỷ lệ refresh thành công và thất bại theo loại lỗi | Phát hiện lỗi AS, secret sai, token hết hạn và sai cấu hình |
| p50/p95/p99 độ trễ token endpoint | Đánh giá thời gian request API phải chờ trước khi dùng token mới |
| Tỷ lệ `invalid_grant` và sự kiện reuse detection | Phát hiện lỗi rotation/race hoặc khả năng replay cần điều tra |
| Số refresh đồng thời cho cùng phiên | Kiểm tra single-flight và khả năng chia sẻ trạng thái nhiều instance |
| Số lần retry và retry storm khi AS lỗi | Ngăn lỗi dây chuyền khi token endpoint quá tải |
| Tỷ lệ API trả `401` sau khi vừa refresh | Phát hiện lệch thời gian, sai audience, scope hoặc propagation/cache |
| Độ trễ thu hồi đến khi RS từ chối | Kiểm tra yêu cầu an toàn của opaque introspection và cache |

**Kiểm thử tối thiểu theo kịch bản:**

1. **Đường đi bình thường:** access token gần hết hạn → refresh thành công → RS chấp nhận token mới.
2. **Token hết hạn:** access token cũ bị từ chối; Client refresh và gửi lại request chỉ khi an toàn.
3. **Hai mươi request đồng thời:** chỉ tạo một request refresh cho cùng phiên/token hiện hành.
4. **Rotation:** sau khi dùng token cũ, token mới thay thế; reuse bị xử lý theo chính sách AS.
5. **Mạng mất phản hồi:** client không retry mù quáng token có thể đã bị tiêu thụ.
6. **Thu hồi hoặc thay đổi quyền:** không cấp access token chứa quyền đã rút; RS không tin cache hết hạn.
7. **Token endpoint gián đoạn:** Client backoff có giới hạn, không vô tình tạo retry storm hoặc lộ bí mật.
8. **Đăng xuất và hết hạn phiên tối đa:** không thể tiếp tục refresh vượt chính sách.

Không nên khẳng định “refresh token luôn an toàn vì không gửi tới RS”. Refresh token là một bí mật khác, thường có ảnh hưởng lâu dài hơn access token. Vận hành an toàn đòi hỏi AS quản lý vòng đời token, Client giữ bí mật và chống race, RS xác minh token đúng và hệ thống phản ứng rõ ràng trước lỗi.

## 13. Những nhầm lẫn cần tránh

1. **“Refresh token là access token sống lâu.”** Không. Refresh token là credential dùng tại AS để xin access token mới; không được đưa vào header gọi API của RS.
2. **“Mọi OAuth Client đều có refresh token.”** Không. Cấp refresh token tùy grant, loại Client và chính sách AS.
3. **“Cứ gặp `401` là refresh vô hạn.”** Không. Token có thể bị thu hồi, sai audience, grant đã hết hiệu lực hoặc AS đang lỗi; cần giới hạn retry và xử lý theo nguyên nhân.
4. **“Refresh thành công là có thể mở rộng scope.”** Không. Quyền token mới không thể vượt quyền đã cấp và chính sách hiện hành.
5. **“Rotation chỉ cần ghi đè refresh token là xong.”** Chưa đủ. Cần xử lý đồng thời, phản hồi bị mất, khả năng reuse và cập nhật nguyên tử.
6. **“Gia hạn được access token là token cũ tự động bị thu hồi.”** Không bắt buộc. Hành vi với access token cũ do AS và chính sách liên quan quyết định.
7. **“Opaque token có thể kéo dài bằng cách tăng TTL cache introspection.”** Sai. Cache metadata không được kéo dài hiệu lực của access token hoặc vượt giới hạn thu hồi đã cam kết.
8. **“JWT hết hạn có thể tiếp tục sử dụng vì chữ ký vẫn đúng.”** Sai. Chữ ký hợp lệ không thay thế kiểm tra thời hạn và các claim bắt buộc.

## 14. Câu hỏi tự kiểm tra

1. Vì sao access token thường ngắn hạn nhưng refresh token lại cần bảo vệ nghiêm ngặt hơn?
2. Trong một API dùng opaque access token, đâu là sự khác biệt giữa **token introspection** và **refresh token grant**?
3. Nếu token endpoint đã dùng `refresh_1` nhưng phản hồi bị mất, vì sao retry ngay cùng token có thể nguy hiểm khi dùng rotation?
4. Nếu năm request đồng thời cần gia hạn, Client nên làm gì để tránh AS phát hiện reuse sai?
5. Gia hạn access token có thể tự tăng scope từ `orders.read` lên `orders.write` không? Vì sao?
6. Khi AS thu hồi grant của người dùng, những bộ phận nào phải phối hợp để quyền đó ngừng hoạt động?
7. Một Client dùng `client_credentials` thường xin token mới theo cách nào khi access token cũ hết hạn?
8. Vì sao Client vẫn phải thiết kế xử lý `401` dù đã chủ động refresh trước `expires_in`?

**Ghi nhớ:** Gia hạn token trong OAuth 2.0 thường là việc **Client gửi refresh token tới Authorization Server để lấy access token mới**, không phải kéo dài thời hạn của token cũ tại Resource Server. Thiết kế an toàn phải quản lý được **thời hạn, scope, audience, vòng đời grant, rotation, reuse detection, race condition, xử lý lỗi và thu hồi**. Với **opaque access token**, RS tiếp tục xác minh token mới bằng introspection hoặc cơ chế tin cậy tương đương, áp dụng cache có giới hạn và không cho phép truy cập khi thiếu bằng chứng hợp lệ.
