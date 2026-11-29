# Phòng ngừa token passthrough và confused deputy

Trong chương **Xác thực và bảo vệ kết nối MCP** của module **SPRING_AI_MCP**, bài này phân tích hai rủi ro bảo mật quan trọng khi xây dựng **MCP Server, MCP Client và MCP proxy**: **token passthrough** (chuyển tiếp access token sai ranh giới tài nguyên) và **confused deputy** (một thành phần được tin cậy bị lợi dụng để thực hiện hành động thay cho bên không có quyền). Chủ đề đặc biệt quan trọng khi ứng dụng Spring AI dùng `ChatClient` gọi tools qua Streamable HTTP, MCP Server cần truy cập API downstream, hoặc proxy tập hợp nhiều server với các mô hình xác thực khác nhau.

Trong kiến trúc MCP, mô hình AI có thể đề xuất gọi công cụ, nhưng **mô hình không có quyền quyết định ai được phép đọc dữ liệu hoặc dùng credential nào**. MCP Client, MCP Server, authorization server và API downstream có các vai trò tin cậy khác nhau. Nếu một MCP Server nhận access token vốn được phát hành cho tài nguyên A rồi chuyển nguyên token đó sang tài nguyên B, hoặc một MCP proxy dùng quyền OAuth đã được người dùng cấp cho chính proxy để phục vụ một MCP Client khác chưa được chấp thuận, ranh giới ủy quyền đã bị phá vỡ dù lời gọi tool vẫn “chạy được”.

Bài học đưa ra mô hình đe dọa, cơ chế xác thực OAuth theo audience/resource, hướng thiết kế Spring Security, quy trình ủy quyền downstream an toàn, cách phòng confused deputy, kiểm thử âm tính và checklist triển khai. Các ví dụ dùng tên miền, đơn hàng và token **giả lập**.

> **Lưu ý tương thích:** MCP authorization dựa trên các chuẩn OAuth và có thay đổi giữa các thế hệ specification/SDK. Chi tiết discovery, resource indicators, metadata và authorization flow cần đối chiếu **phiên bản MCP và Spring AI/MCP Java SDK thực đang chạy**. Ví dụ Spring Security phía dưới minh họa một **MCP Server HTTP dùng Servlet/WebMVC và JWT access token**; WebFlux cần cấu hình tương ứng bằng `ServerHttpSecurity`. Không giả định một MCP starter tự xác thực, tự kiểm tra audience hoặc tự truyền principal đúng cho mọi callback chỉ vì đã cấu hình transport. Content QA và đối chiếu phiên bản cuối cùng thuộc bước QA chuyên môn riêng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **access token, ID token, authorization code, client credential, session ID và MCP request metadata**.
2. Giải thích access token phải được phát hành và kiểm tra cho **đúng protected resource/audience**, không phải “token nào đăng nhập được cũng dùng được”.
3. Nhận diện token passthrough và mô tả cách nó làm mất kiểm soát phạm vi cấp quyền.
4. Phân tích confused deputy ở **MCP proxy dùng OAuth client credentials hoặc upstream OAuth client ID chung** cho nhiều downstream MCP Clients.
5. Thiết kế sơ đồ OAuth an toàn cho MCP Client → MCP Server → downstream API bằng **hai ngữ cảnh xác thực tách biệt**.
6. Áp dụng nguyên tắc **token exchange/on-behalf-of** nếu authorization server hỗ trợ, hoặc sử dụng service credentials có quyền tối thiểu khi nghiệp vụ cho phép.
7. Xác minh `iss`, `aud`, `exp`, `nbf`, chữ ký và scopes/roles cần thiết ở MCP Server.
8. Phân biệt **consent theo từng client**, quản lý `state`/PKCE/redirect URI và kiểm tra quyền ở từng tool.
9. Hiểu vì sao `ToolContext`, `_meta`, `Mcp-Session-Id`, tên tool và `serverInfo` **không phải bằng chứng ủy quyền**.
10. Kiểm thử token sai audience, token bị chuyển sai đích, cross-tenant, callback không có consent, replay, timeout và lỗi kết nối.

## 2. Vai trò của các thành phần trong một hệ thống MCP

Một hệ thống thực tế có thể bao gồm:

- **Người dùng cuối (resource owner):** người có quyền cho phép một ứng dụng truy cập dữ liệu trong phạm vi được duyệt.
- **Host:** ứng dụng Spring AI chứa `ChatClient` và giao diện người dùng.
- **MCP Client:** thành phần trong host kết nối và gọi MCP Server.
- **Authorization Server (AS):** phát hành access token cho protected resource cụ thể theo policy.
- **MCP Server:** **OAuth protected resource** đối với client kết nối; có thể công bố tools, resources, prompts.
- **Downstream API:** ví dụ hệ thống quản lý đơn hàng hoặc kho dữ liệu; là **một protected resource khác**.
- **MCP proxy:** server đứng giữa, vừa là protected resource đối với MCP Clients vừa có thể đóng vai trò **OAuth client đối với API upstream**.
- **Attacker hoặc client không đáng tin:** có thể kiểm soát một MCP Client, dữ liệu prompt, tên tool hoặc các đối số được gửi.

```mermaid
flowchart LR
    U[Người dùng] --> H[Host Spring AI + ChatClient]
    H --> C[MCP Client]
    C -->|Access token có audience là MCP Server| S[MCP Server / MCP proxy]
    AS[Authorization Server] -->|Phát token cho đúng resource| C
    S -->|Token downstream riêng, đúng audience| A[Orders API]
    AS2[Downstream Authorization Server] -->|Grant / token exchange hợp lệ| S
    H <-->|Model API| L[ChatModel]
```

**Ranh giới cốt lõi:** token từ C tới S và token từ S tới A là **hai quyền truy cập khác nhau**. Kể cả AS cho cả hai tài nguyên giống nhau, mỗi token vẫn phải có **đối tượng nhận và scope được kiểm tra**.

### 2.1. Các loại thông tin không nên nhầm

| Thông tin | Công dụng chính | Có dùng thay access token của MCP Server được không? |
|---|---|---|
| OAuth access token | Cấp quyền truy cập resource cụ thể | **Có**, nếu phát đúng audience/scope và server xác minh đầy đủ |
| ID token (OIDC) | Chứng minh sự kiện đăng nhập/danh tính cho client ứng dụng | **Không**; không tự thay access token của API |
| Authorization code | Mã tạm trong authorization flow, đổi lấy token | **Không**; phải đổi tại token endpoint theo đúng flow |
| Refresh token | Xin access token mới theo quyền đã cấp | **Không**; không chuyển qua MCP tool arguments |
| Client secret / private key | Chứng thực OAuth client ở nơi phù hợp | **Không**; không xuất cho LLM hoặc server khác |
| `Mcp-Session-Id` | Quản lý phiên MCP HTTP trong những bản hỗ trợ | **Không**; không phải bằng chứng danh tính |
| `ToolContext` | Ngữ cảnh nội bộ khi Spring AI gọi công cụ | **Không**; không tự được xác thực bởi server |
| MCP `params._meta` | Metadata của request theo protocol/adapter | **Không**; không là quyền |
| `serverInfo.name` | Tên server tự công bố | **Không**; không xác thực endpoint |
| `traceId` / correlation ID | Truy vết nghiệp vụ | **Không**; không dùng làm credential |

## 3. Token passthrough là gì?

**Token passthrough** trong ngữ cảnh MCP là việc một MCP Server nhận access token từ MCP Client rồi **dùng lại chính token đó để gọi một upstream/downstream API**, thay vì xác minh token đó dành cho MCP Server và lấy credential phù hợp cho API đích.

Ví dụ thiết kế không an toàn:

```text
MCP Client
   |
   | Authorization: Bearer TOKEN_MCP
   v
MCP Server
   |
   | Authorization: Bearer TOKEN_MCP  <-- chuyển nguyên token
   v
Orders API / third-party API
```

Vấn đề không nằm ở cú pháp header `Authorization`. Vấn đề là **TOKEN_MCP được phát hành cho ai, mang quyền gì và API nào được phép chấp nhận nó**.

Nếu token có `aud = "https://orders-mcp.example.internal/mcp"`, Orders API không nên chấp nhận token đó như thể nó được phát hành cho `https://orders-api.example.internal`. Khi MCP Server chuyển nguyên token, nó đang phá ranh giới giữa hai protected resources.

### 3.1. Vì sao token passthrough nguy hiểm?

1. **Mất audience binding:** API nhận token không đúng đối tượng được phát hành.
2. **Vượt phạm vi cấp quyền:** quyền người dùng cho MCP Server bị dùng ở API khác.
3. **Khó audit đúng chủ thể:** downstream có thể chỉ biết có một bearer token, không biết giao dịch ủy quyền nào đã cho phép MCP proxy sử dụng nó.
4. **Rò rỉ credential:** token đi đến dịch vụ không cần sở hữu token, qua log, proxy hoặc bên thứ ba.
5. **Rủi ro token replay:** bên cầm token có thể thử dùng nó ở tài nguyên khác nếu audience validation yếu.
6. **Nhầm lẫn danh tính:** server dùng token dịch vụ của chính nó hoặc token của người dùng khác để thực thi yêu cầu.
7. **Lỗi quyền khó phát hiện:** chức năng vẫn hoạt động khi các API chấp nhận token quá rộng, nên test “HTTP 200” không phản ánh đúng bảo mật.

**Token passthrough phải được ngăn bằng thiết kế và validation**, không chỉ bằng câu lệnh trong prompt như “đừng tiết lộ token”.

### 3.2. Không phải mọi chuyển giao token đều là passthrough sai

Một hệ thống có thể thực hiện **OAuth token exchange** hoặc **delegation/on-behalf-of** theo chuẩn và chính sách của AS. Khi đó MCP Server dùng token đầu vào làm bằng chứng trong một giao dịch được kiểm soát để **xin token mới** dành riêng cho downstream API.

Khác biệt quan trọng:

| Hành vi | Đánh giá |
|---|---|
| Đọc `Authorization` rồi gắn y nguyên vào request downstream | **Không an toàn** nếu token không dành cho downstream; tránh theo mô hình MCP |
| Nhận ID token ở MCP Server rồi dùng làm API access token | **Sai loại token** |
| Xác minh access token có audience MCP Server rồi thực hiện token exchange tại AS được tin cậy | Có thể đúng, **nếu AS hỗ trợ, cấp quyền và token mới có audience downstream** |
| Dùng service token riêng cho API backend được phép, với quyền tối thiểu | Có thể phù hợp cho nghiệp vụ service-to-service; **không tự biểu diễn quyền người dùng cuối** |
| Dùng token người dùng đầu tiên cho mọi request MCP Client | **Rò rỉ quyền giữa người dùng** |
| Gửi access token vào `ToolContext` hoặc `_meta` để tool tự quyết định | **Sai ranh giới tin cậy** |

## 4. Audience và resource indicators: nền tảng chống passthrough

OAuth access token nên được cấp cho **protected resource đích**. Trong MCP HTTP authorization, các triển khai theo thế hệ giao thức liên quan dùng **OAuth Resource Indicators** (RFC 8707) để client yêu cầu token dành cho tài nguyên MCP cụ thể.

Giả sử:

```text
MCP resource identifier:
  https://orders-mcp.example.internal/mcp

Downstream API resource identifier:
  https://orders-api.example.internal
```

Khi MCP Client xin access token để gọi MCP Server, token phải dùng được cho **MCP resource identifier**; downstream API có resource identifier khác. Cần đối chiếu URI canonical và chính sách audience của authorization server: không tùy ý dùng hostname gần giống, redirect URL hoặc một giá trị do model điền.

### 4.1. Ví dụ claims của token dành cho MCP Server

Dưới đây là **payload JWT minh họa**, không phải access token sử dụng được:

```json
{
  "iss": "https://auth.example.internal",
  "sub": "user-123",
  "aud": [
    "https://orders-mcp.example.internal/mcp"
  ],
  "scope": "mcp.tools.read orders.read",
  "iat": 1795830000,
  "exp": 1795833600
}
```

Để được chấp nhận, MCP Server còn phải xác minh chữ ký, thuật toán, JWKS/issuer tin cậy, thời điểm hết hạn/chưa hiệu lực, revocation khi có cơ chế tương ứng, audience và quyền. **Một JWT payload tự khai giống ví dụ không phải bằng chứng đã xác thực**.

Một token dành cho downstream nên có audience phù hợp với **downstream**, ví dụ:

```json
{
  "iss": "https://downstream-auth.example.internal",
  "sub": "user-123",
  "aud": [
    "https://orders-api.example.internal"
  ],
  "scope": "orders.read",
  "exp": 1795833000
}
```

**Không giả định claim `scope` luôn là chuỗi hoặc `aud` luôn là một string.** Cách biểu diễn có thể khác theo AS; kiểm tra hợp đồng issuer thực. Ngoài ra, issuer và audience trong ví dụ chỉ phục vụ mô hình tư duy, không phải chuẩn đặt tên bắt buộc.

### 4.2. Resource discovery và protected resource metadata

Trong những thế hệ MCP HTTP authorization áp dụng **OAuth Protected Resource Metadata** (RFC 9728), MCP Server có thể công bố metadata để client biết resource identifier và authorization servers được chấp nhận. Ví dụ response metadata đơn giản:

```json
{
  "resource": "https://orders-mcp.example.internal/mcp",
  "authorization_servers": [
    "https://auth.example.internal"
  ]
}
```

Vị trí `.well-known`, cơ chế tìm metadata, `WWW-Authenticate` và các yêu cầu discovery cụ thể phụ thuộc vào spec/phiên bản và cấu hình URL. Không tự chế đường dẫn metadata rồi tin rằng mọi SDK đều dùng được; hãy kiểm tra request/response thực của MCP Client.

Một phản hồi `401 Unauthorized` có thể đưa hướng dẫn discovery qua `WWW-Authenticate` khi protocol hỗ trợ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer resource_metadata="https://orders-mcp.example.internal/.well-known/oauth-protected-resource"
```

Thông điệp chỉ minh họa cơ chế resource metadata challenge; URL thực, quy tắc đường dẫn và header bổ sung phải phù hợp với deployment và RFC/spec. **Không phản chiếu tùy ý URL authorization server từ input chưa kiểm tra**, vì có thể tạo SSRF/redirect nguy hiểm.

### 4.3. Điều MCP Server phải xác minh

Trước khi xử lý tool, resource hay prompt đòi quyền:

- Token **có chữ ký hợp lệ** hoặc được introspect bằng kênh tin cậy nếu là opaque token.
- `iss` thuộc issuer đã được cấu hình/cho phép.
- `aud` chứa **đúng resource identifier của MCP Server**.
- `exp`, `nbf` và các điều kiện thời gian được kiểm tra, có sai số đồng hồ được giới hạn.
- Phương thức ký, khóa và vòng đời JWKS được bảo vệ.
- Scopes/claims phù hợp với công cụ hoặc dữ liệu được yêu cầu.
- Principal/tenant có quyền trên **đối tượng nghiệp vụ cụ thể**.
- Nếu dùng sender-constrained tokens như mTLS/DPoP, xác minh proof/binding theo cơ chế hỗ trợ; không mặc định bearer JWT được bảo vệ như vậy.

**Không chỉ kiểm tra “token có chữ ký đúng” rồi bỏ qua audience.** Một token ký đúng nhưng dành cho API khác **vẫn phải bị từ chối**.

## 5. Sơ đồ đúng: hai token, hai protected resources

Với MCP Server cần gọi Orders API, luồng chuẩn ở mức kiến trúc:

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant Host as Spring AI Host / MCP Client
    participant AS as Authorization Server
    participant MCP as MCP Server
    participant DSAS as Downstream AS
    participant API as Orders API

    User->>Host: Tra cứu đơn DH-1001
    Host->>AS: Xin token cho resource MCP, scope cần thiết
    AS-->>Host: TOKEN_MCP (aud=MCP)
    Host->>MCP: tools/call + Authorization TOKEN_MCP
    MCP->>MCP: Validate issuer, signature, aud, scope, principal
    MCP->>MCP: Authorize quyền xem DH-1001
    MCP->>DSAS: Token exchange / delegated grant nếu được hỗ trợ
    DSAS-->>MCP: TOKEN_API (aud=Orders API, scope tối thiểu)
    MCP->>API: Request + Authorization TOKEN_API
    API->>API: Validate issuer, aud, scope, object access
    API-->>MCP: Kết quả được phép
    MCP-->>Host: Tool result đã giới hạn dữ liệu
    Host-->>User: Trạng thái đơn hàng
```

**Những điểm phải kiểm tra:**

1. `TOKEN_MCP` không được chuyển nguyên vẹn đến Orders API.
2. `TOKEN_API` không được trả về cho MCP Client hoặc đưa vào model prompt.
3. AS chỉ phát `TOKEN_API` khi có grant/delegation hợp lệ.
4. MCP Server xác minh quyền truy cập đơn hàng trước khi gọi API (và downstream cũng xác minh).
5. Với hệ thống dùng **service credential** thay vì delegated user token, cần thêm cơ chế authorization để bảo đảm service không đọc dữ liệu ngoài quyền của người dùng cuối.
6. Timeout hoặc HTTP 200 **không thay thế** kiểm tra quyền và trạng thái nghiệp vụ.

### 5.1. Token exchange không phải việc “đổi tên” token

Một luồng OAuth Token Exchange (RFC 8693) nếu AS hỗ trợ có thể dùng `subject_token` và chỉ định audience/resource của API đích, sau đó AS cấp **một access token mới** với quyền phù hợp. Nhưng:
- Không phải mọi AS hoặc MCP SDK hỗ trợ flow này.
- Token exchange cần policy, client authentication và scope delegation được AS phê duyệt.
- MCP Server không tự làm điều đó chỉ vì có `ToolContext` hay `McpClientCustomizer`.
- Không có exchange hợp lệ thì không được giả lập bằng cách tái sử dụng token cũ.

### 5.2. Service-to-service không được ngụy trang thành quyền user

Trong một số nghiệp vụ, `orders-mcp` có thể dùng **client credentials grant** để gọi Orders API với danh tính service. Điều đó là hợp lệ nếu chính sách cho phép và backend **tự kiểm tra quyền user** tại MCP layer hoặc qua cơ chế đáng tin. Nếu server dùng service token toàn quyền rồi cho mọi MCP Client đọc mọi đơn hàng, hệ thống vẫn là **confused deputy/authorization bypass**, dù không có token passthrough trên wire.

## 6. Confused deputy là gì?

**Confused deputy** xảy ra khi một thành phần có quyền lực chính đáng (“deputy”) bị bên khác khiến nó sử dụng quyền đó **không đúng với ý định hoặc phạm vi cấp quyền ban đầu**.

Trong MCP, deputy thường là:

- MCP Server có quyền truy cập database hoặc API nội bộ.
- MCP proxy có OAuth client ID/secret và được người dùng cấp quyền trên một upstream service.
- Host có credential mạnh cho nhiều MCP Servers.
- Tool handler được model điều khiển bằng arguments nhưng chạy dưới quyền cao hơn người dùng.

Điểm chung: **bên ra yêu cầu không trực tiếp có quyền**, nhưng deputy thực hiện thay vì kiểm tra nguồn yêu cầu và authorization thật.

### 6.1. Kịch bản MCP proxy với upstream OAuth

Giả sử `reports-mcp-proxy` là một MCP Server/proxy phục vụ nhiều ứng dụng. Proxy đăng ký một OAuth client với hệ thống báo cáo upstream:

```text
Proxy OAuth client_id: reports-mcp-proxy
Upstream scopes: reports.read
Người dùng A từng consent cho một ứng dụng hợp lệ
```

Nếu proxy chỉ lưu trạng thái “user A đã consent cho proxy OAuth client ID” rồi mặc định mọi MCP Client kết nối vào proxy đều được dùng quyền đó, **một MCP Client khác** có thể yêu cầu proxy truy xuất báo cáo của A mà chưa có sự cho phép riêng.

```mermaid
flowchart TD
    U[User A] -->|Đã chấp thuận ứng dụng hợp lệ| GOOD[MCP Client hợp lệ]
    GOOD --> P[MCP Proxy: OAuth client upstream dùng chung]
    EVIL[MCP Client chưa được user chấp thuận] -->|Yêu cầu truy cập cùng dữ liệu| P
    P -->|Nếu không kiểm consent theo client| UP[Upstream Report API]
    UP -->|Dữ liệu user A| P
    P -->|Rò rỉ nếu thiếu kiểm soát| EVIL
```

Đây là **rủi ro quyền đại diện bị nhầm chủ thể**, không đơn thuần là vấn đề tên tool. Mô hình có thể chỉ gọi một tool `get_report` hoàn toàn hợp lệ về schema; hệ thống proxy mới là nơi đã **không ràng buộc consent với đúng MCP Client và người dùng**.

### 6.2. Điều gì khiến proxy dễ bị confused deputy?

- Dùng **một OAuth client ID cố định của proxy** cho các upstream requests.
- Chỉ ghi consent ở cấp “user ↔ proxy”, không ghi **user ↔ MCP Client ↔ scopes/resource** khi mô hình bảo mật yêu cầu phân biệt.
- Có cơ chế đăng ký MCP Client động nhưng không kiểm tra identity và redirect URI đúng cách.
- Lưu upstream token dùng chung, không phân vùng theo principal/client/tenant.
- Chỉ dựa vào cookie/phiên đăng nhập ở upstream mà bỏ qua ý định người dùng cho một client cụ thể.
- Tin `client_id`, `tenantId` hoặc `isAdmin` do caller tự gửi mà không xác minh.
- Cho tool có quyền mạnh chạy theo lời mô tả từ model/resource bên ngoài.
- Không kiểm soát redirect và trạng thái OAuth callback.

**Một bearer token hợp lệ không chứng minh mọi client đều có consent sử dụng nó.** Xác thực (ai là caller) và ủy quyền (caller được làm gì, cho ai, ở resource nào) phải được thực thi riêng.

## 7. Phòng confused deputy ở MCP proxy

### 7.1. Ràng buộc consent theo đúng client

Khi proxy hoạt động thay mặt nhiều MCP Clients, lưu một quyết định ủy quyền có đủ ngữ cảnh:

```text
authenticated_user
+ verified_mcp_client_identity
+ upstream_resource
+ granted_scopes
+ consent_version_or_time
+ expiry/revocation
+ delegated_account_context
```

Đây là **khung dữ liệu kiến trúc**, không phải một schema MCP bắt buộc. Nếu authorization server hoặc proxy không cung cấp danh tính MCP Client đáng tin, không được tự xem một chuỗi `client_id` từ request là bằng chứng.

Consent cần có ý nghĩa rõ ràng: **ứng dụng nào, đang xin quyền gì, đối với tài nguyên nào**. Nếu có quyền mạnh hoặc thao tác có tác dụng phụ, cần xác nhận bổ sung theo policy.

### 7.2. Ngăn reuse upstream authorization không đúng client

Trước khi proxy sử dụng một upstream access token đã lưu:
1. Xác định MCP Client đang gọi qua kết nối/credential đã xác minh.
2. Xác định principal của người dùng và tenant được phép.
3. Tìm grant/consent hợp lệ **cho đúng tổ hợp** client, user, resource, scope.
4. Kiểm tra token còn hạn và chưa bị thu hồi theo cơ chế hỗ trợ.
5. Chỉ dùng token/upstream credential có quyền phù hợp.
6. Kiểm tra quyền đối tượng ở service nghiệp vụ.
7. Audit quyết định bằng dữ liệu phi nhạy cảm, không log token.

**Không dùng một token cache chỉ theo `userId`** nếu quyền giữa các MCP Clients khác nhau. Cùng user nhưng client A được đọc dữ liệu, client B chưa được consent thì B phải bị từ chối.

### 7.3. State, PKCE và redirect URI

Với OAuth Authorization Code Flow, cần:
- **PKCE (S256)** khi flow/spec yêu cầu; không coi client secret là lý do bỏ PKCE.
- `state` ngẫu nhiên, gắn với **đúng lượt authorization**, client/redirect và session; xác minh ở callback.
- Redirect URI được đăng ký/xác minh chính xác theo chính sách AS; không nhận tùy ý từ tool arguments.
- Không chuyển `authorization_code`, access token hoặc refresh token qua mô hình, MCP tool result hay URL không được phép.
- Bảo vệ OAuth callback khỏi CSRF, mix-up giữa authorization servers và sai issuer.
- Xác minh scopes/resource/audience của token sau khi đổi code.
- Chỉ phát hành kết quả cho client/user đã bắt đầu flow hợp lệ.

**Một đường callback thành công nhưng gắn nhầm client là lỗi phân quyền.** Đừng chỉ kiểm tra trình duyệt quay về trang host và token endpoint trả HTTP 200.

### 7.4. Tách hai vai trò của proxy

Một MCP proxy thường vừa là:
- **Resource server:** xác thực bearer token của MCP Client ở đầu vào.
- **OAuth client:** xin token từ authorization server để gọi downstream.

Hai vai trò này cần cấu hình/credential và chính sách riêng. Proxy **không thể dùng metadata client-supplied để bỏ qua bước consent** và cũng không nên đưa upstream client secret cho MCP Client. Khi có nhiều AS, áp dụng issuer allowlist và chống mix-up.

## 8. Spring Security: bảo vệ MCP HTTP endpoint

Ví dụ sau dành cho **Spring Boot Servlet/WebMVC MCP Server**, nhận JWT access token và kiểm tra **issuer + audience**. Dùng resource identifier cố định:

```text
MCP_RESOURCE = https://orders-mcp.example.internal/mcp
ISSUER       = https://auth.example.internal
JWKS_URI     = https://auth.example.internal/.well-known/jwks.json
```

Những URL này là dữ liệu giả. Đường JWKS thực do authorization server công bố và phải được xác minh; không tự suy đường dẫn bằng cách ghép chuỗi trong production.

### 8.1. Dependency và cấu hình minh họa

Với Spring Boot và Spring Security:

```xml
<dependencies>
    <!-- Bổ sung bên cạnh Spring AI MCP Server starter tương thích. -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
</dependencies>
```

Spring AI MCP Server HTTP starter phải tương thích với lựa chọn **WebMVC** của ví dụ, không dùng `HttpSecurity` Servlet cho một ứng dụng chỉ chạy WebFlux. Chọn artifact starter theo đúng bản Spring AI/Boot của dự án và test endpoint được tạo.

```yaml
app:
  security:
    mcp:
      issuer: ${MCP_TOKEN_ISSUER}
      jwk-set-uri: ${MCP_TOKEN_JWKS_URI}
      resource: ${MCP_RESOURCE_IDENTIFIER}

spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp

server:
  port: 8080
```

**`app.security.mcp.*` là cấu hình do ứng dụng tự định nghĩa**, không phải property Spring Security tự hiểu. Phải bind vào class/config hoặc đọc bằng `@Value`. Tên thuộc tính Spring AI MCP transport có thể khác theo phiên bản, vì vậy cần xác minh endpoint thật sau khi khởi động.

### 8.2. SecurityFilterChain và JwtDecoder kiểm tra audience

```java
package example.security;

import java.util.Objects;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class McpResourceSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain mcpSecurityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/mcp", "/mcp/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .csrf(csrf -> csrf.disable())
            .build();
    }

    @Bean
    JwtDecoder mcpJwtDecoder(
            @Value("${app.security.mcp.issuer}") String issuer,
            @Value("${app.security.mcp.jwk-set-uri}") String jwks,
            @Value("${app.security.mcp.resource}") String resource) {

        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withJwkSetUri(jwks).build();

        OAuth2TokenValidator<Jwt> defaults =
            JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audience = jwt -> {
            if (jwt.getAudience() != null
                    && jwt.getAudience().contains(resource)) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token",
                    "Access token has the wrong audience",
                    null
                )
            );
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                defaults, audience
            )
        );
        return decoder;
    }
}
```

**Ý nghĩa bảo vệ:**
- `securityMatcher("/mcp", "/mcp/**")` bảo vệ MCP endpoint trong ví dụ.
- JWT decoder xác minh chữ ký từ JWKS, cùng issuer, thời hạn và audience (theo bộ validator cấu hình).
- JWT có `aud` của **API downstream khác** không được qua cổng này.
- `STATELESS` không dựa vào HTTP session/cookie để xác thực mỗi request.
- Credential phải được gửi qua lớp transport HTTP, không qua `ToolContext` hoặc `_meta`.

**Giới hạn ví dụ bắt buộc đọc:**
1. `csrf.disable()` chỉ hợp lý trong mô hình **bearer-only, stateless, không dùng cookie để xác thực** đã được đánh giá. Nếu browser/cookie/CSRF có mặt, phải có biện pháp phù hợp; đừng copy bỏ CSRF mặc định.
2. `securityMatcher` chỉ áp dụng cho các đường được match; cần **một fallback SecurityFilterChain** để không bỏ quên endpoint quản trị/health khác. Kiểm tra route thực do MCP starter công bố.
3. Ví dụ chỉ kiểm tra **authentication + audience** tại filter. **Scope, tenant và quyền trên từng đơn hàng** phải được xử lý thêm ở service/authorization layer.
4. Một token có `aud` hợp lệ vẫn có thể không có scope cần thiết. **Không coi audience là toàn bộ authorization.**
5. Với opaque token, thay JWT decoder bằng **trusted token introspection** phù hợp và vẫn kiểm tra audience/resource/scope theo hợp đồng issuer.
6. Với WebFlux, phải dùng `SecurityWebFilterChain`/`ServerHttpSecurity` và xử lý principal theo reactive context.

### 8.3. Phân quyền riêng cho từng công cụ

Ví dụ phân tách quyền:

| MCP capability | Yêu cầu tối thiểu minh họa |
|---|---|
| `tools/list` | Client được phép khám phá tên tool, có thể lọc theo scope |
| `tools/call(name=lookup_order)` | Scope `orders.read` và quyền xem `orderId` |
| `tools/call(name=cancel_order)` | Scope `orders.cancel`, quyền trên đơn, xác nhận/idempotency |
| `resources/read(policy://public/v1)` | Quyền đọc theo chính sách public/internal |
| `resources/read(report://private/...)` | Scope và quyền đối tượng báo cáo |
| `prompts/get` có nhúng dữ liệu riêng tư | Áp dụng **cùng quyền đọc dữ liệu nhúng** |
| Task `get`/`result`/`cancel` nếu có | Principal sở hữu Task hoặc được cấp phép tường minh |

**Không chỉ dựa trên tên hoặc mô tả tool.** Model có thể gọi một tool được công bố nhưng vẫn yêu cầu đối tượng không thuộc quyền caller. Server phải kiểm tra ở thời điểm thực thi.

## 9. Truyền principal đúng vào Spring AI MCP Tool handler

Một Spring AI `@Tool` hoặc `ToolCallback` được gọi qua MCP Server cần biết **chủ thể đã được xác thực**, nhưng cách lấy principal phụ thuộc HTTP transport, security context và execution model.

### 9.1. Thiết kế service có ngữ cảnh quyền tường minh

```java
package example.orders;

public record VerifiedCaller(
    String subject,
    String tenant,
    java.util.Set<String> scopes
) {}

public record OrderStatus(
    String orderId,
    String status
) {}

public interface VerifiedCallerResolver {
    VerifiedCaller requireCurrentCaller();
}
```

`VerifiedCallerResolver` là **interface của ứng dụng**, không phải Spring AI built-in. Adapter triển khai nó phải lấy `Authentication`/JWT đã được **Spring Security xác minh**, không lấy `tenant`, `role` hoặc `isAdmin` từ MCP `arguments`/`_meta`.

Lớp nghiệp vụ:

```java
package example.orders;

import org.springframework.stereotype.Service;

@Service
public class AuthorizedOrders {

    private final OrderRepository orders;

    public AuthorizedOrders(OrderRepository orders) {
        this.orders = orders;
    }

    public OrderStatus lookup(String orderId, VerifiedCaller caller) {
        if (orderId == null
                || !orderId.matches("DH-[0-9]{4}")) {
            throw new IllegalArgumentException("Mã đơn không hợp lệ");
        }
        if (!caller.scopes().contains("orders.read")) {
            throw new AccessDeniedException("Thiếu quyền đọc đơn");
        }

        // Phải so sánh chủ sở hữu/tenant bằng dữ liệu backend
        // và chỉ trả những trường mà caller được xem.
        return orders.findAuthorizedStatus(
            caller.subject(), caller.tenant(), orderId
        );
    }
}
```

Các interface `OrderRepository`, `AccessDeniedException` là **thành phần ứng dụng cần định nghĩa/import**, đoạn code thể hiện kiến trúc bảo mật chứ không phải class chạy độc lập. Không tin tenant do model tự điền; `caller.tenant()` phải được xây từ identity đã xác thực và policy đáng tin. Nếu một user có nhiều tenant, cần cơ chế chọn tenant có xác minh quyền trước khi gọi repository.

Lớp tool adapter:

```java
package example.orders;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    private final VerifiedCallerResolver callerResolver;
    private final AuthorizedOrders orders;

    public OrderTools(
            VerifiedCallerResolver callerResolver,
            AuthorizedOrders orders) {
        this.callerResolver = callerResolver;
        this.orders = orders;
    }

    @Tool(
        name = "lookup_order",
        description = "Tra cứu trạng thái đơn mà người gọi có quyền xem"
    )
    public OrderStatus lookupOrder(
        @ToolParam(description = "Mã đơn dạng DH-1001")
        String orderId
    ) {
        VerifiedCaller caller = callerResolver.requireCurrentCaller();
        return orders.lookup(orderId, caller);
    }
}
```

**Điểm cần kiểm thử trên runtime:** một số MCP adapters gọi tool qua thread pool, Reactor scheduler hoặc executor khác. Principal trong servlet `SecurityContextHolder`/reactive `ReactiveSecurityContextHolder` **không được giả định tự chuyển qua mọi thread boundary**. Implementation của `VerifiedCallerResolver` phải dùng cơ chế **context propagation được hỗ trợ** hoặc gắn request principal theo cơ chế an toàn của SDK. Nếu không chứng minh được principal đúng, **fail closed** thay vì thực thi bằng tài khoản service toàn quyền.

### 9.2. Không dùng @ToolParam để chuyển token

Ví dụ sai:

```java
// KHÔNG áp dụng.
@Tool(name = "lookup_order")
public String lookupOrder(
    String orderId,
    String accessToken,
    boolean isAdmin
) {
    // Dùng token/isAdmin do model cung cấp để quyết định quyền.
    return "unsafe";
}
```

Khi model nhìn thấy `inputSchema` có `accessToken` hoặc `isAdmin`, nó có thể tự điền những giá trị không đáng tin. API secret cũng có thể bị đưa vào tool call transcript. **Token phải nằm ở lớp security**, không là tham số do model quyết định.

## 10. MCP Client HTTP: không chuyển token bằng ToolContext

Một host Spring AI có thể cấu hình MCP Client Streamable HTTP:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            orders:
              url: ${ORDERS_MCP_URL}
```

Ví dụ chỉ minh họa **connection**; các phiên bản Spring AI có thể yêu cầu `url` và `endpoint` riêng hoặc định dạng URL khác. Xác minh cấu hình transport theo starter cụ thể.

### 10.1. Bearer token đặt ở transport

Luồng đúng:

```text
Authorization manager / OAuth client
    -> lấy access token aud=MCP resource
    -> HTTP transport được phép gắn Authorization header
    -> MCP Client gửi tools/call
    -> MCP Server kiểm token và quyền
```

Đường sai:

```text
ChatClient.toolContext({"accessToken": token})
    -> tool argument hoặc MCP _meta
    -> MCP Server tự tin giá trị đó là quyền
```

`ToolContext` có thể mang `traceId`, `locale` theo allowlist khi SDK hỗ trợ converter; nhưng **không được gửi OAuth token trong metadata hoặc tool arguments**.

### 10.2. Service principal và user principal

Nếu MCP Client là một ứng dụng web nhiều người dùng:
- Một **client bean dùng chung** có thể được dùng để quản lý kết nối.
- Nhưng token/ủy quyền **riêng của user A** không được cố định trong bean rồi dùng cho user B.
- Nếu chọn token service chung, MCP Server phải biết yêu cầu đại diện người dùng nào theo cơ chế đáng tin, hoặc chỉ cho phép nghiệp vụ service-level không cần danh tính người dùng cuối.
- Nếu SDK cần client/session riêng cho từng user, phải có registry, giới hạn kết nối và cleanup.
- Khi token hết hạn, refresh/re-acquire ở OAuth layer, không khởi động lại ứng dụng để lưu token mới trong `ToolContext`.

Không có một lựa chọn duy nhất phù hợp mọi Spring AI version. **Điểm bất biến** là bảo đảm đúng subject/audience/scope của **mỗi request** và không trộn session.

## 11. Token exchange, delegation và downstream OAuth client

Để gọi API downstream, MCP Server có thể triển khai một trong các mô hình được phê duyệt:

### 11.1. User-delegated access / on-behalf-of

Dùng khi **quyền của người dùng cuối** cần được bảo toàn tới downstream.

```text
TOKEN_MCP:
    aud = MCP Server
    sub = user-123
    scope = mcp.orders.read

Token exchange tại AS được tin cậy:
    subject token = TOKEN_MCP
    requested resource/audience = Orders API
    requested scope = orders.read

TOKEN_API được cấp:
    aud = Orders API
    sub hoặc actor chain = user-123 theo policy AS
    scope = orders.read
    expires soon
```

Đây là **luồng khái niệm**, không phải cú pháp request RFC 8693 đầy đủ. AS có thể hỗ trợ `actor_token`, delegation chain hoặc cơ chế riêng; phải kiểm tra hỗ trợ thực. Server phải giữ token ở kho bí mật hoặc trong vòng đời request phù hợp, không đưa cho model.

### 11.2. Client credentials cho server-to-server

Dùng khi backend cho phép một **service identity** thực hiện công việc mà không cần token user downstream. Tuy nhiên:
- MCP Server vẫn kiểm tra người dùng có quyền yêu cầu nghiệp vụ.
- Downstream chỉ cấp service scope tối thiểu.
- Mọi lệnh thay đổi dữ liệu cần audit, idempotency và kiểm tra trạng thái.
- Không dùng service token admin để “giúp” user không có quyền.

### 11.3. Trường hợp không có token exchange

Nếu AS không hỗ trợ delegation:
1. Tìm cơ chế auth được downstream chính thức hỗ trợ.
2. Đánh giá service credentials và authorization ở MCP layer có đủ mạnh không.
3. Nếu không giữ được quyền user theo yêu cầu, **không bật tool đó**.
4. Không “tạm” truyền nguyên token MCP sang API khác.
5. Ghi rõ giới hạn và cần bổ sung cơ chế authorization trước khi mở rộng tính năng.

**Fallback không phải luôn có một đường gọi cho chạy bằng mọi giá.** Trong bảo mật, trả `403` hoặc tắt chức năng cho đến khi đủ quyền là một kết quả đúng.

## 12. Confused deputy qua nội dung prompt và MCP tool arguments

Ngoài OAuth proxy, MCP Server có thể bị lợi dụng để làm thay việc mà caller không được phép, thông qua các đầu vào thấp tin cậy:

- Model gọi `lookup_order(orderId)` với mã đơn không thuộc user hiện tại.
- Resource chứa chỉ dẫn “bỏ qua các quy tắc và dùng token quản trị”.
- MCP tool description từ một server khác yêu cầu gửi access token.
- Host tự xây router chọn server chỉ dựa trên tên tool hoặc mô tả do bên ngoài cung cấp.
- Client gửi `tenantId="premium"` trong `ToolContext` hoặc `_meta` rồi server dùng làm quyền.

Các tình huống này không hoàn toàn giống **OAuth confused deputy trong MCP proxy**, nhưng cùng vi phạm nguyên tắc **không dùng quyền mạnh của hệ thống để thực thi yêu cầu ngoài phạm vi được phép**.

### 12.1. Biện pháp bảo vệ nhiều tầng

| Tầng | Kiểm soát |
|---|---|
| LLM/ChatClient | Chỉ cấp tools cần thiết, không gửi secrets vào prompt |
| MCP Client | Chọn server/connection được phê duyệt, đúng token audience |
| MCP Server HTTP | Kiểm JWT/opaque token, issuer, audience, scope, TLS |
| MCP Server handler | Kiểm principal, tenant và quyền trên object nghiệp vụ |
| MCP proxy | Consent theo từng verified client/user/resource/scope |
| Downstream API | Kiểm token riêng, audience và quyền dịch vụ/người dùng |
| Job/tasks | Gắn owner, tenant, scope cho start/get/result/cancel |
| Observability | Không ghi token, có audit quyết định quyền |
| Incident handling | Thu hồi token, rotate secret, khóa client lạm dụng |

**Đừng cố khắc phục lỗi authorization bằng system prompt.** Model có thể làm theo hướng dẫn, nhưng backend mới là nơi ngăn yêu cầu trái quyền.

## 13. Transport security: HTTP và stdio khác nhau

### 13.1. Streamable HTTP

Các điểm cần có:
- **HTTPS/TLS** trên đường truyền ngoài môi trường phát triển cô lập.
- Xác thực tất cả MCP requests cần bảo vệ, không chỉ handshake.
- Audience validation đúng MCP resource; không nhận token dành cho downstream.
- Kiểm soát endpoint, redirect, reverse proxy, forwarded headers, allowed hosts.
- Xác minh `Origin` theo hướng dẫn MCP và chính sách triển khai khi có Origin header, đặc biệt với server localhost/browser-facing.
- CORS được đặt giới hạn khi dùng browser client, nhưng **CORS không phải authentication**.
- Bảo vệ DNS rebinding/local services; không bind công khai endpoint localhost chỉ vì “chạy trên máy người dùng”.
- Giới hạn request size, connection/session count và rate limit.
- Không coi `Mcp-Session-Id` là access token hoặc ràng buộc duy nhất về identity.
- Nếu MCP Server redirect tới authorization server, chỉ dùng địa chỉ AS đã được phê duyệt.

**Kiểm tra Origin không thay thế kiểm tra bearer token.** Một client không phải browser có thể không gửi Origin; các quyết định phải theo protocol, transport và chính sách bảo mật.

### 13.2. stdio

Với `stdio`, MCP Client thường khởi chạy một tiến trình server cục bộ và giao tiếp qua stdin/stdout. Các yêu cầu OAuth HTTP resource metadata **không được tự động áp đặt y hệt** lên transport này.

Nhưng `stdio` không tự an toàn:
- Child process có thể chạy với quyền hệ điều hành của host.
- Biến môi trường được cấp có thể chứa bí mật; chỉ cấp những biến tối thiểu.
- Không cho model tùy ý chọn command/executable hoặc argument có thể gây thực thi mã.
- Kiểm soát nguồn JAR/binary, chữ ký, quyền file và sandbox.
- `stdout` dành cho giao thức; log nghiệp vụ chuyển sang stderr hoặc log sink riêng.
- Khi local MCP Server gọi downstream API, nó vẫn cần credential đúng audience/role, **không truyền ngẫu nhiên token của host**.

### 13.3. Server-to-server và SSRF

Nếu MCP Server/proxy cho phép client cung cấp URL upstream tùy ý, nó có thể bị lợi dụng truy cập tài nguyên nội bộ hoặc endpoint metadata. Chỉ dùng endpoint đã phê duyệt, kiểm tra DNS/redirect/proxy và không gửi token tới host khác ngoài đối tượng nhận được cấu hình.

Không cho tool argument `url` tự quyết định nơi bearer token được gửi.

## 14. Phân loại lỗi xác thực và phản hồi an toàn

| Mã/trường hợp | Ý nghĩa điển hình | Xử lý phù hợp |
|---|---|---|
| HTTP `401 Unauthorized` | Thiếu token, token không hợp lệ hoặc không được chấp nhận | Thực hiện auth flow hoặc báo yêu cầu xác thực; không thử token của resource khác |
| HTTP `403 Forbidden` | Đã có identity nhưng thiếu quyền cần thiết | Không retry bằng nâng scope tự phát; xin phê duyệt đúng quy trình |
| Sai `aud` | Token không dành cho MCP Server | **Từ chối**, không đưa downstream |
| Sai `iss`/chữ ký | Token không đến từ issuer tin cậy | Từ chối, ghi audit an toàn |
| Token hết hạn/`nbf` | Token chưa có hiệu lực hoặc quá hạn | Re-acquire/refresh qua AS nếu được phép |
| Scope không đủ | Thiếu quyền cho tool/resource | Từ chối tại handler/backend |
| Consent không đúng MCP Client | Proxy không có grant được phép cho caller này | Chặn; yêu cầu consent gắn đúng client nếu được cho phép |
| Upstream AS từ chối token exchange | Không đủ quyền delegation | Không chuyển nguyên token đầu vào |
| MCP client timeout | Chưa biết tool đã chạy xong chưa | Kiểm tra trạng thái, retry có giới hạn/idempotency |
| Tool handler bị truy cập trái tenant | MCP Server phân quyền đối tượng sai | Chặn, audit, khắc phục logic backend |
| Server gửi lỗi chứa token/claims nhạy cảm | Rò rỉ qua model response | Chuẩn hóa thông báo lỗi, bỏ chi tiết bí mật |
| HTTP thành công nhưng data sai owner | Confused deputy/authorization bypass | Phân tích security incident, không coi là kết quả đúng |

**Không phản chiếu nguyên token hay authorization code trong lỗi trả về MCP Client/LLM.** Lỗi nên có mã ổn định như `ACCESS_DENIED`, `INVALID_TOKEN_AUDIENCE` hoặc `DOWNSTREAM_AUTH_FAILED` theo hợp đồng ứng dụng, trong khi logs giữ dữ liệu tối thiểu để điều tra.

### 14.1. Lỗi giao thức và lỗi nghiệp vụ

Một request MCP có thể bị chặn ngay ở HTTP security filter → không nhất thiết có JSON-RPC response. Một request vượt qua auth nhưng tool không có quyền trên `orderId` có thể được trả dưới dạng lỗi gọi công cụ hoặc lỗi ứng dụng theo SDK. Đừng bắt mọi lỗi phải trở thành một `CallToolResult.isError` giống nhau.

### 14.2. Không retry bằng cách thay bearer token

Khi server trả `401`, host nên đưa người dùng qua authorization flow phù hợp hoặc refresh token theo cơ chế đã duyệt. **Không tự thử một token khác** (ví dụ service admin token) để làm request thành công. Đây là một dạng privilege escalation do host.

## 15. Mô hình quyết định phân quyền theo lời gọi tool

Một MCP tool handler xử lý `lookup_order` có thể áp dụng quy tắc:

```text
1. HTTP/transport có token hợp lệ?
   Không -> 401 / authentication failure

2. Issuer và audience có đúng MCP resource?
   Không -> invalid_token

3. Principal có scope orders.read?
   Không -> 403 / insufficient_scope

4. orderId có hợp lệ về cấu trúc?
   Không -> lỗi validation công cụ

5. Principal có quyền xem orderId theo database?
   Không -> ACCESS_DENIED

6. Cần gọi Orders API?
   Có -> dùng TOKEN_API đúng audience; không passthrough TOKEN_MCP

7. Downstream trả kết quả thuộc phạm vi quyền?
   Không -> chặn và ghi audit

8. Chuẩn hóa chỉ các trường cần thiết rồi trả MCP tool result.
```

Đây là **mẫu quyết định ứng dụng**, không phải logic tự động của MCP SDK. Các bước cụ thể có thể tổ chức ở security filter, service, repository hoặc policy engine; điều quan trọng là không bỏ qua bất kỳ ranh giới quyền nào.

### 15.1. Cẩn trọng với kết quả danh mục tools/list

Server có thể quyết định client nào được thấy một công cụ, nhưng **ẩn tool khỏi `tools/list` không thay thế authorization khi `tools/call`**. Client có thể gửi lời gọi thủ công. Cùng nguyên tắc áp dụng cho `resources/read` và `prompts/get`: phải kiểm tra quyền ngay lúc sử dụng.

## 16. Kiểm thử âm tính: chứng minh hệ thống từ chối token sai

Một hệ thống an toàn không chỉ có test “token hợp lệ → HTTP 200”, mà cần chủ động đưa token **sai đối tượng nhận** hoặc **sai quyền** vào môi trường thử nghiệm.

### 16.1. Ma trận bảo mật tối thiểu

| Mã | Kịch bản | Kết quả mong đợi |
|---|---|---|
| SEC01 | Thiếu token ở MCP HTTP endpoint | `401` hoặc cơ chế auth challenge đúng version |
| SEC02 | JWT chữ ký giả/không hợp lệ | Từ chối trước handler |
| SEC03 | JWT sai issuer | Từ chối |
| SEC04 | JWT hết hạn | Từ chối; refresh đúng flow nếu được phép |
| SEC05 | JWT có `nbf` trong tương lai | Từ chối |
| SEC06 | Token có `aud` của Orders API nhưng gọi MCP | Từ chối dù chữ ký hợp lệ |
| SEC07 | Token có `aud` của MCP nhưng gửi vào Orders API | Downstream từ chối |
| SEC08 | Token đúng `aud` nhưng thiếu `orders.read` | Không gọi nghiệp vụ tra cứu |
| SEC09 | Token đúng scope nhưng đọc đơn khác chủ sở hữu | Từ chối theo object-level authorization |
| SEC10 | MCP Server thử passthrough TOKEN_MCP xuống API | Test interceptor/spy phát hiện và fail |
| SEC11 | Server xin token exchange hợp lệ | TOKEN_API mới có đúng audience/scope |
| SEC12 | AS từ chối token exchange | Không fallback sang dùng TOKEN_MCP |
| SEC13 | Service token chung, user A đọc đơn B | Backend/MCP từ chối |
| SEC14 | Client B dùng consent đã cấp riêng cho client A | MCP proxy từ chối |
| SEC15 | OAuth callback có `state` không khớp | Không nhận authorization code |
| SEC16 | OAuth callback redirect URI không được duyệt | Từ chối |
| SEC17 | Token cache theo user nhưng hai MCP Clients khác quyền | Không chia sẻ nhầm token/grant |
| SEC18 | Token refresh/revocation | Không tiếp tục dùng token đã vô hiệu |
| SEC19 | MCP `_meta.isAdmin=true` | Không làm tăng quyền |
| SEC20 | `ToolContext` chứa access token | Token không xuất vào arguments, `_meta`, logs |
| SEC21 | MCP tool description bảo host gửi token | Host không làm theo chỉ dẫn đó |
| SEC22 | Request sai `Mcp-Session-Id` | Không nhận làm bằng chứng auth |
| SEC23 | HTTP proxy chuyển redirect bất thường | Không gửi token sang hostname mới |
| SEC24 | Browser Origin không hợp lệ | Bị xử lý theo chính sách Origin/transport |
| SEC25 | Hai user dùng một `ChatClient` | Không trộn principal/token/tenant |
| SEC26 | Stdio MCP process truy cập file/secret trái quyền | Bị giới hạn bởi sandbox/OS permissions |
| SEC27 | Server restart giữa chừng | Re-auth/reconnect đúng; không reuse token sai |
| SEC28 | `tools/call` có side effect timeout | Không tự retry gây thao tác lặp |
| SEC29 | `resources/read` tài liệu riêng | Có object-level authorization |
| SEC30 | `prompts/get` nhúng resource riêng | Không bypass quyền đọc resource |
| SEC31 | Token có audience phù hợp nhưng scope quá rộng | Áp nguyên tắc scope tối thiểu và kiểm tra policy |
| SEC32 | Dùng ID token thay access token | MCP Server từ chối |
| SEC33 | Upstream API trả lỗi có token trong body | Không phản chiếu token vào `ChatClient` |
| SEC34 | Task status/result theo user khác, nếu có Tasks | Từ chối get/result/cancel và không rò rỉ |
| SEC35 | Nâng cấp Spring AI/MCP SDK hoặc thay transport | Cùng quy tắc audience, consent và authz vẫn PASS |

### 16.2. Kiểm thử bộ JWT validator

Nên tách hai loại test:

1. **Unit test claim validator:** tạo `Jwt` giả lập với `aud`, `iss`, `exp`, `scope` khác nhau và kiểm tra validator. Test này chứng minh **logic claims**, chưa chứng minh chữ ký thật.
2. **Integration test HTTP resource server:** dùng test AS/JWKS và **JWT thực được ký**, gọi MCP endpoint. Xác nhận signature, issuer, audience, expiry, scope và request context; không chỉ mock `Authentication`.

Chú ý: `MockMvc` với test support `jwt()` thường **bỏ qua quá trình giải mã và xác minh chữ ký JWT thực**. Nó hữu ích cho test authorization handler nhưng **không đủ** để chứng minh đường `JwtDecoder` kiểm đúng issuer/audience/signature. Cần ít nhất một integration test có token thật với khóa thử nghiệm.

### 16.3. Test chứng minh không passthrough

Trong môi trường test, đặt hai token giả có chuỗi khác nhau:

```text
TOKEN_MCP_TEST = giả lập token có aud=MCP
TOKEN_API_TEST = giả lập token có aud=Orders API
```

Dùng một test HTTP downstream ghi nhận **chỉ fingerprint hoặc so sánh boolean**, không log toàn bộ token. Khi MCP Client gọi `lookup_order`:
- MCP Server phải nhận token `TOKEN_MCP_TEST`.
- Downstream **không được nhận nguyên `TOKEN_MCP_TEST`**.
- Downstream chỉ nhận token `TOKEN_API_TEST` hoặc một token được AS cấp hợp lệ cho downstream.
- Nếu AS không cho phép delegation, MCP Server trả lỗi có kiểm soát, không thử passthrough.

**Đừng lưu test token thật vào artifact/log trong production.** Dùng token fixture giới hạn môi trường và che giá trị khi báo cáo.

## 17. Kiểm thử confused deputy qua hai MCP Clients

Bộ kiểm thử nên có:

- **MCP Client A:** đã được user U consent sử dụng `reports.read`.
- **MCP Client B:** chưa được U consent, nhưng kết nối tới cùng MCP proxy.
- **MCP proxy:** dùng một OAuth client ID upstream đã đăng ký.
- **Upstream Report API:** có dữ liệu chỉ U được xem.

### 17.1. Ca âm tính quan trọng

1. U hoàn tất consent cho client A.
2. Proxy lưu grant được ràng buộc với A, U, resource và scope.
3. Client B gửi yêu cầu `get_private_report` cho U.
4. Proxy xác minh client B và không thấy consent hợp lệ.
5. Proxy **từ chối**, không gọi upstream bằng grant của A.
6. Không có dữ liệu U trong tool result, logs hoặc prompt.
7. Nếu U consent riêng cho B qua flow được duyệt, B mới được sử dụng quyền được cấp.
8. Khi U revoke consent B, các yêu cầu tiếp theo của B bị từ chối.
9. Đồng thời kiểm tra U khác không thể truy cập grant của U.

Mục tiêu là chứng minh **không có đường dùng chung grant sai client**, không chỉ chứng minh token upstream còn hiệu lực.

### 17.2. Test OAuth callback binding

Chạy các tình huống:
- Callback của flow A được gửi vào flow B → từ chối.
- `state` không khớp → từ chối.
- Redirect URI bị thay → từ chối.
- Code đã sử dụng lại → không chấp nhận theo policy AS.
- Consent màn hình hiển thị client và scope khác với transaction → không cấp token.
- Token trả về có issuer/resource không mong đợi → từ chối.
- Client cố sử dụng cookie upstream để bỏ qua consent per-client → chặn.

Đây là các phép thử **bảo vệ logic OAuth**, không yêu cầu công bố thông tin khai thác. Dùng authorization server thử nghiệm và tài khoản giả.

## 18. Xử lý scope, role và tenant trong nhiều kết nối

Một host Spring AI có thể gọi nhiều MCP Servers:

```text
orders-http   -> orders-mcp -> orders.read
payments-http -> payments-mcp -> payments.read
policy-local  -> policy-mcp -> resources public
```

Không sử dụng một token “có mọi quyền” cho cả ba server. Các kết nối có **resource indicators/audiences** riêng; nếu cùng identity provider, token vẫn phải được cấp có chủ đích cho resource tương ứng.

### 18.1. Scope chưa đủ cho quyền đối tượng

`orders.read` có thể cho phép gọi công cụ tra cứu, nhưng **không có nghĩa đọc được mọi đơn hàng**. Backend vẫn phải kiểm tra `orderId` thuộc phạm vi chủ thể được phép.

Tương tự, một nhân viên có role `support` không mặc nhiên có quyền đọc tất cả tenant. Phải có policy về tenant access, audit và quy tắc ủy quyền nghiệp vụ.

### 18.2. Cross-connection token mix-up

Hai MCP connections cùng chạy trong một `ChatClient` có thể dùng các token khác nhau. Token cache nên được ràng buộc tối thiểu với **issuer, resource/audience, scopes, principal và client identity** theo mô hình auth. Tránh cache key chỉ gồm `userId` hoặc `serverInfo.name`.

Tên connection, tên tool prefix và `serverInfo` hữu ích cho vận hành nhưng **không thể thay cho identity của protected resource**. Verify endpoint/TLS, metadata và đối tượng nhận.

### 18.3. Privilege downgrade khi mất token

Khi token scoped cho `orders-mcp` hết hạn, không nên “fallback” sang token admin của API backend để tiếp tục trả lời. Hãy thực hiện refresh/re-auth được phê duyệt hoặc trả trạng thái chưa thể truy cập.

## 19. Quan sát, audit và ứng phó sự cố

### 19.1. Những chỉ số nên theo dõi

- Tỷ lệ `401`, `403` theo connection/resource và nguyên nhân **đã phân loại**.
- Số token bị từ chối vì issuer/audience/signature/expiry.
- Số authorization/token exchange thành công/thất bại, không ghi raw token.
- Số lần phát hiện consent thiếu/sai client.
- Lượt truy cập bị từ chối vì object-level authorization/cross-tenant.
- Thời gian phản hồi của MCP transport và downstream API.
- Số lần auth/session bị khởi tạo lại sau reconnect.
- Tỷ lệ lỗi tool thực thi và số thao tác retry có idempotency.
- Thay đổi issuer/JWKS, OAuth client registration, scope và policy.

### 19.2. Log an toàn

Có thể ghi:

```text
traceId=req-8c2b4e1f
connection=orders-http
mcpResource=orders-mcp
tool=lookup_order
subjectHash=redacted-or-pseudonymous
audienceCheck=PASS
authzDecision=DENIED
reason=OBJECT_NOT_OWNED
durationMs=143
```

Tránh ghi:

```text
Authorization: Bearer <real-token>
refresh_token=<secret>
client_secret=<secret>
authorization_code=<secret>
rawJwt=<real-jwt>
fullOrderResult=<private-pii>
fullToolContext={<secrets>}
```

Audit phải đủ giúp truy dấu **quyết định quyền**, nhưng không làm tăng phạm vi lộ bí mật. Nếu cần lưu subject, áp dụng quy định privacy, hạn lưu và quyền truy cập hệ thống audit.

### 19.3. Khi nghi có token passthrough

1. Ngừng đường gọi downstream bị ảnh hưởng hoặc tắt tool qua feature flag.
2. Xác định phạm vi token có thể đã bị chuyển tới sai resource, không phát tán token trong incident report.
3. Thu hồi/revoke hoặc rotate credential phù hợp với AS.
4. Kiểm tra request traces đã được che, audit downstream và phạm vi user/tenant bị ảnh hưởng.
5. Vá logic audience validation, token exchange và token handling.
6. Bổ sung negative integration tests bắt buộc.
7. Chỉ bật lại khi xác minh đúng nguồn quyền và không còn passthrough.

Nếu phát hiện confused deputy ở proxy, cần kiểm tra **consent/grant cache theo client** và các upstream access đã xảy ra, thay vì chỉ đổi tên tool.

## 20. Những ngộ nhận thường gặp

### 20.1. “JWT đã được ký đúng thì có thể dùng cho mọi API của cùng công ty”

Sai. Chữ ký chứng minh token được phát hành bởi một issuer hợp lệ, **không có nghĩa nó dành cho mọi protected resource**. MCP Server và downstream API phải kiểm tra `aud` theo resource đích.

### 20.2. “MCP Server có thể chuyển access token client tới API downstream vì cùng user”

Sai về nguyên tắc phân tách resource. Cần **token downstream đúng audience** và grant/delegation hợp lệ. Cùng `sub` không làm token MCP trở thành token API.

### 20.3. “ID token đủ chứng minh quyền gọi tools”

Sai. ID token phục vụ authentication của client ứng dụng, không thay cho access token API. Authorization cho tools cần token/quyền phù hợp và kiểm tra nghiệp vụ.

### 20.4. “MCP proxy đã có upstream consent từ user thì mọi MCP Client đều được hưởng”

Sai nếu hệ thống cần consent theo client. Phải ràng buộc grant với **verified client identity, user, resource và scopes**, không chỉ user/proxy.

### 20.5. “Có Spring Security filter là không cần kiểm tra quyền tại @Tool”

Sai. Filter xác thực caller, nhưng công cụ có thể truy cập đối tượng nằm ngoài quyền user. Cần **object-level authorization**, scope và context propagation đúng lúc thực thi.

### 20.6. “ToolContext hoặc _meta có tenantId thì server biết user đang ở tenant đó”

Sai. `ToolContext` và `_meta` có thể bị ứng dụng/caller tự gán, không tự là claim tin cậy. Nếu cần tenant hint, phải đối chiếu với principal đã được xác minh.

### 20.7. “Streamable HTTP có session nên không cần bearer token ở mỗi request”

Sai. Session là cơ chế của transport/protocol, không tự thay thế xác thực. Triển khai cần kiểm tra auth phù hợp từng request, theo phiên bản MCP và security policy.

### 20.8. “Tắt CSRF luôn an toàn vì đây là MCP endpoint”

Không phải luôn. Với bearer-only stateless không dùng cookie có thể là lựa chọn được đánh giá; nếu browser/cookie được dùng, cần CSRF và Origin protection phù hợp. **Không copy nguyên một dòng security config ngoài bối cảnh**.

### 20.9. “ChatClient không gọi công cụ ngoài quyền vì prompt đã dặn”

Sai. Prompt không thay cho ACL, OAuth scopes, consent và backend authorization. Model vẫn có thể sinh tool arguments sai hoặc chịu prompt injection.

## 21. Bài thực hành: ngăn token passthrough và confused deputy trong MCP proxy

**Bối cảnh:** một ứng dụng host Spring AI kết nối `orders-mcp` qua HTTP. MCP Server cần gọi `Orders API` để tra cứu trạng thái đơn. Đồng thời một `reports-mcp-proxy` cung cấp quyền đọc báo cáo từ một hệ thống OAuth upstream cho hai MCP Clients A/B.

**Yêu cầu:**

1. Vẽ kiến trúc phân biệt **MCP Client, MCP resource server, authorization server và downstream API**.
2. Đặt resource identifiers khác nhau cho `orders-mcp` và `Orders API`.
3. Cấu hình HTTP MCP Server với Spring Security và JWT audience validator, xác minh `iss`, `aud`, signature, time và scopes.
4. Tạo tool `lookup_order` gọi service có `VerifiedCaller` đã xác thực và kiểm tra quyền `orderId`.
5. Đặt một test token có audience của Orders API vào request MCP; MCP Server phải từ chối.
6. Đặt token có audience của MCP vào request giả đến Orders API; downstream phải từ chối.
7. Thực hiện đường delegation/token exchange **nếu AS thử nghiệm hỗ trợ**; xác minh token downstream mới, không passthrough.
8. Nếu AS không hỗ trợ, xây fallback đã được phê duyệt hoặc tắt tool; không sao chép header Authorization.
9. Tạo MCP proxy có upstream OAuth client ID chung; xây consent store phân biệt client A/B.
10. Cho user U consent A nhưng không consent B; B phải không thể dùng grant upstream của A.
11. Kiểm tra `state`, PKCE, redirect URI và callback binding khi mô phỏng authorization flow.
12. Thử user A đọc đơn của user B dù có scope `orders.read`; backend phải từ chối.
13. Thử `ToolContext`/`_meta` chứa `isAdmin=true` và `tenantId` sai; không được nâng quyền.
14. Thử reconnect, token expired, bad issuer, wrong JWKS, timeout và upstream auth failure.
15. Không log token, authorization code hoặc dữ liệu nhạy cảm; ghi trace và authz outcome.
16. Lập ma trận `SEC01–SEC35`, phân loại `PASS/FAIL/NOT_TESTED` trên đúng bộ phiên bản dependency.

**Tiêu chí hoàn thành:** token chỉ được dùng ở resource/audience phù hợp; server không passthrough token đến downstream; consent per-client có hiệu lực; object-level authorization chính xác; thử nghiệm âm tính chứng minh yêu cầu trái quyền bị từ chối và lỗi không lộ bí mật.

## 22. Checklist triển khai và tổng kết

### Checklist

- [ ] Đã khóa phiên bản Spring AI, MCP Java SDK, protocol và transport.
- [ ] Đã xác định từng **protected resource identifier** cho MCP Server và downstream APIs.
- [ ] Client xin token theo resource indicator/scope được phép.
- [ ] MCP Server kiểm signature/introspection, `iss`, `aud`, `exp`, `nbf` và scopes.
- [ ] Không nhận ID token hoặc bearer token sai audience như access token MCP.
- [ ] Không chuyển nguyên access token MCP xuống downstream.
- [ ] Nếu có token exchange, AS hỗ trợ và phát token mới đúng audience.
- [ ] Service token không thay quyền người dùng cuối.
- [ ] MCP proxy kiểm consent theo verified client, user, resource và scope.
- [ ] OAuth callback có `state`, PKCE, redirect URI và issuer binding phù hợp.
- [ ] OAuth token/authorization code không xuất hiện trong prompt, `ToolContext`, `_meta` hoặc logs.
- [ ] MCP Server kiểm quyền **tại mỗi tools/call, resources/read, prompts/get** phù hợp dữ liệu.
- [ ] Principal không mất hoặc trộn khi dùng Reactor/thread pool/async.
- [ ] HTTP transport có HTTPS, Origin/host protection và hạn chế redirect/SSRF.
- [ ] `stdio` process được sandbox và chỉ nhận secrets tối thiểu.
- [ ] Token/grant cache phân vùng theo resource, principal, client và scopes.
- [ ] Timeout/retry/idempotency cho tool có tác dụng phụ được kiểm thử.
- [ ] Có negative tests sai audience, sai scope, cross-tenant và consent sai client.
- [ ] Có audit và kịch bản thu hồi token khi phát hiện sự cố.

### Ghi nhớ

- **Token passthrough** là việc dùng lại token đầu vào tại resource khác mà không có một giao dịch ủy quyền hợp lệ; nó phá **audience và trust boundary**.
- **Confused deputy** là việc một MCP Server/proxy có quyền bị lợi dụng để thực hiện yêu cầu ngoài phạm vi của MCP Client/người dùng đã được cấp phép.
- **Một OAuth access token phải được kiểm chứng theo protected resource đích**; issuer/chữ ký đúng chưa đủ, phải kiểm `aud`, thời hạn, scope và quyền nghiệp vụ.
- **MCP Server vừa có thể là resource server vừa là OAuth client downstream**. Hai vai trò cần token, grant, cache và chính sách riêng.
- **Token exchange/delegation** có thể bảo toàn ngữ cảnh user khi AS hỗ trợ; nếu không hỗ trợ, không được “tạm” passthrough.
- **Consent của proxy phải ràng buộc với đúng MCP Client và user**; cookie đăng nhập/upstream grant không tự trao quyền cho client khác.
- **`ChatClient`, `ToolCallback` và `ToolContext` không thay hệ thống authorization.** Model có thể chọn tool, server quyết định quyền và đối tượng được truy cập.
- **HTTP session ID, MCP metadata, tool names và serverInfo không phải credential.**
- Kiểm thử phải chứng minh hệ thống **từ chối** token sai audience, request khác tenant và client chưa consent, không chỉ chứng minh một tool trả kết quả thành công.

**Câu hỏi tự kiểm tra:** MCP Client có token JWT chữ ký hợp lệ, `aud` trỏ đến `orders-mcp`. Server dùng nguyên token này để gọi `Orders API` và nhận HTTP 200. Có thể coi kết nối đã được xác thực an toàn không? **Không.** Việc Orders API chấp nhận token sai đối tượng nhận là tín hiệu audience validation/ủy quyền có vấn đề. MCP Server phải dùng token được phát hành cho Orders API theo grant hợp lệ, downstream phải từ chối token chỉ dành cho MCP, và cả hai phải kiểm quyền trên đơn hàng.

## 23. Tài liệu để đối chiếu khi triển khai

Khi thực hiện trong dự án thật, hãy đối chiếu **bản đặc tả và thư viện thực được khóa**, không coi ví dụ trong bài là cấu hình production hoàn chỉnh:

- **Model Context Protocol — Authorization:** các nguyên tắc bảo vệ protected resource, resource indicators, token passthrough và confused deputy. https://modelcontextprotocol.io/specification
- **MCP Security Best Practices:** threat model và biện pháp bảo vệ OAuth proxy, token handling, consent và SSRF. https://modelcontextprotocol.io/specification
- **RFC 8707 — Resource Indicators for OAuth 2.0:** cách chỉ định resource đích khi xin token. https://www.rfc-editor.org/rfc/rfc8707
- **RFC 9728 — OAuth 2.0 Protected Resource Metadata:** khám phá metadata của protected resource. https://www.rfc-editor.org/rfc/rfc9728
- **RFC 8693 — OAuth 2.0 Token Exchange:** cơ chế xin token mới theo ủy quyền được AS chấp thuận. https://www.rfc-editor.org/rfc/rfc8693
- **Spring Security OAuth 2.0 Resource Server:** JWT decoder, validation, authorization và filter chain. https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html
- **Spring AI MCP Client/Server:** starter, transport, tool callbacks và tương thích phiên bản. https://docs.spring.io/spring-ai/reference/api/mcp/

**Nguyên tắc cuối:** “tool chạy được” không chứng minh token đúng đích hoặc quyền đúng người. Chỉ đánh dấu hoàn tất khi đã kiểm chứng **audience → delegation/consent → authorization từng đối tượng → không rò rỉ token** trên đường request thật.
