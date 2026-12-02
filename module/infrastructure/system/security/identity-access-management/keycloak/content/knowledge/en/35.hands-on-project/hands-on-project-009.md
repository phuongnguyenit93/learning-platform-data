# Thiết kế chính sách quyền trên tài nguyên mẫu

Bài thực hành này dùng Keycloak Authorization Services để mô hình hóa quyền đọc, sửa và xuất bản tài liệu. Bạn sẽ tạo resource, authorization scope, policy và permission, đánh giá các ca cho phép hoặc từ chối, rồi xác định chính xác phần nào API phải thực thi.

Mục tiêu là biến một yêu cầu nghiệp vụ thành quyết định có thể kiểm chứng: người dùng đúng chức năng và đúng tenant mới được yêu cầu thao tác trên tài liệu. Những điều kiện liên quan đến tác giả và trạng thái tài liệu được kiểm tra tại API, nơi có dữ liệu giao dịch tin cậy. Ví dụ độc lập với Java và Spring Security.

## 1. Đề bài và các ranh giới cần bảo vệ

Hệ thống có hai tenant `tenant-a`, `tenant-b`. Mỗi tài liệu thuộc một tenant, có tác giả và trạng thái `draft`, `in_review` hoặc `published`.

Các quy tắc:

1. Người đọc chỉ đọc tài liệu trong tenant được phân công.
2. Người sửa cần quyền sửa; trong bài chỉ tác giả được sửa tài liệu của mình khi tài liệu còn là bản nháp.
3. Người xuất bản cần quyền xuất bản, đúng tenant, tài liệu đang được duyệt và không phải do chính mình tạo.
4. Không có permission phù hợp thì từ chối.
5. ID tài liệu, resource ID hoặc scope do trình duyệt tự khai không được dùng để bỏ qua kiểm tra tại API.
6. Tài khoản nghiệp vụ không được nhận quyền quản trị Keycloak.

Phân chia trách nhiệm của lab:

| Quy tắc | Nơi kiểm tra |
|---|---|
| Chức năng đọc, sửa, xuất bản | Policy dựa trên client role ở Keycloak |
| Thành viên tenant | Policy dựa trên group ở Keycloak |
| Resource tương ứng với tài liệu nào | Ánh xạ tin cậy tại API và quy trình provisioning |
| Tác giả, trạng thái hiện tại | Dữ liệu và chính sách tại API |
| Chữ ký, issuer, audience, thời gian của token | Middleware xác thực của API |
| Chỉ thực hiện thao tác khi mọi điều kiện đạt | Điểm thực thi tại API |

Không đưa mọi dữ liệu động vào Keycloak chỉ vì hệ thống có Authorization Services. Việc đặt `owner_id` hoặc `tenant_id` vào thuộc tính resource không tự tạo ra điều kiện so sánh; phải có policy sử dụng chúng thì chúng mới ảnh hưởng quyết định.

## 2. Bốn khái niệm của Authorization Services

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Resource | Đang bảo vệ cái gì? | Tài liệu `doc-a-101` |
| Authorization scope | Muốn làm gì với resource? | `document:read` |
| Policy | Điều kiện nào phải thỏa? | Có role đọc; thuộc group tenant-a |
| Permission | Policy nào áp dụng cho resource và scope nào? | Đọc doc-a-101 cần cả hai policy trên |

Authorization scope trong phần này là hành động trên tài nguyên, không đồng nhất với tham số OAuth scope như `openid`, `profile` hoặc `email`. Thêm `document:publish` vào một chuỗi do trình duyệt gửi lên không tự cấp quyền xuất bản.

```mermaid
flowchart LR
    A[Access token của người gọi] --> B[API xác minh token]
    B --> C[Tải tài liệu và resource ID tin cậy]
    C --> D[Keycloak đánh giá resource + scope]
    E[Client role] --> D
    F[Group tenant] --> D
    D --> G{Được phép ở lớp nền tảng?}
    G -->|Không| H[Từ chối]
    G -->|Có| I[API kiểm tra tác giả và trạng thái]
    I --> J{Đủ điều kiện nghiệp vụ?}
    J -->|Không| H
    J -->|Có| K[Thực hiện thao tác và ghi sự kiện]
```

Trong sơ đồ, Keycloak đóng vai trò quyết định chính sách cho phần được giao; API là nơi thực thi. Chỉ bật Authorization Services trong client không khiến các route HTTP của API tự được bảo vệ.

## 3. Chuẩn bị realm, client và người dùng

Chọn một phiên bản Keycloak cụ thể, ghi lại cấu hình triển khai và tạo realm `resource-policy-lab`. Các bước giao diện có thể khác tên giữa các phiên bản; cần kiểm tra cấu hình hiệu lực.

### 3.1. Client tài nguyên `documents-api`

Tạo OpenID Connect client `documents-api`, bật Client authentication và Authorization Services theo cơ chế của phiên bản đang chạy. Đây là client đại diện resource server, không phải public client của trình duyệt.

Không dùng luồng đăng nhập người dùng trực tiếp cho client tài nguyên trong bài. Nếu dùng service account để provisioning qua Protection API, giới hạn quyền và giữ credential ở phía máy chủ. Bài tạo tài nguyên bằng Admin Console nên không cần đưa credential này cho người học ở trình duyệt.

Trong phần Authorization settings:

- Chọn chế độ thực thi `Enforcing`.
- Chọn decision strategy `Unanimous` cho mô hình của bài.
- Rà soát resource, policy và permission mẫu được tạo sẵn, nếu có.
- Loại bỏ hoặc thay thế những cấu hình mặc định cho phép rộng trước khi kiểm thử.

Không giữ một permission cho phép mọi người truy cập mọi resource rồi kỳ vọng permission hẹp sẽ luôn phủ định nó. Phải hiểu tập permission áp dụng và kiểm tra kết quả thực.

### 3.2. Client đăng nhập `documents-web`

Chuẩn bị public client `documents-web` cho ứng dụng kiểm thử. Dùng Authorization Code với PKCE `S256`, redirect URI và web origin chính xác, tắt các luồng không sử dụng. Không truyền secret của `documents-api` cho client này.

Đảm bảo access token của web có audience `documents-api` qua mapper phù hợp và có client role nghiệp vụ theo hợp đồng. Tham số audience khi xin quyết định quyền không thay thế kiểm tra audience trong middleware API.

Nếu chưa có ứng dụng web, bạn vẫn làm được các bước tạo cấu hình và đánh giá chính sách bằng chức năng Evaluate của Keycloak. Phần gọi quyết định qua HTTP cần một access token người dùng thật lấy từ luồng đăng nhập đã cấu hình; không dùng password grant để rút ngắn bài.

### 3.3. Role và group

Tạo client role trong `documents-api`:

```text
documents-read
documents-edit
documents-publish
```

Tạo các group chức năng:

| Group | Client role mapping |
|---|---|
| `/functions/readers` | `documents-read` |
| `/functions/editors` | `documents-read`, `documents-edit` |
| `/functions/publishers` | `documents-read`, `documents-publish` |

Tạo các group tenant độc lập:

```text
/tenants/tenant-a
/tenants/tenant-b
```

Không gán role nghiệp vụ lên group cha `/functions` hoặc `/tenants`. Quyền từ group cha có thể được kế thừa và làm mở rộng kết quả ngoài dự kiến.

### 3.4. Tài khoản kiểm thử

| Người dùng | Group chức năng | Group tenant |
|---|---|---|
| alice | readers | tenant-a |
| bob | editors | tenant-a |
| carol | publishers | tenant-b |
| dave | publishers | tenant-a |
| erin | Không có | tenant-a |
| mallory | editors | tenant-b |

Dùng mật khẩu riêng cho tài khoản lab. Kiểm tra không có role trực tiếp, composite hoặc default role cấp thêm quyền ngoài bảng. Trong bài, tenant dựa trên group được quản trị tại Keycloak, không dựa trên một thuộc tính người dùng tự sửa.

## 4. Khai báo scope và resource mẫu

### 4.1. Authorization scope

Trong Authorization Services của `documents-api`, tạo:

```text
document:read
document:edit
document:publish
```

Đặt tên nhất quán với hành động API. Không tạo scope chung `all` nếu bạn chưa có yêu cầu rõ ràng về việc ai được thực hiện mọi hành động.

### 4.2. Resource

Tạo hai resource:

| Thuộc tính | Resource A | Resource B |
|---|---|---|
| Name | `doc-a-101` | `doc-b-201` |
| Type | `urn:lab:document` | `urn:lab:document` |
| URI minh họa | `/documents/101` | `/documents/201` |
| Scopes | read, edit, publish | read, edit, publish |
| Thuộc tính tenant minh họa | `tenant-a` | `tenant-b` |

Các scope trong bảng là tên đầy đủ đã tạo ở trên. Ghi lại ID nội bộ do Keycloak cấp cho từng resource, không chỉ tên hiển thị.

URI là thông tin mô hình hóa; nó không khiến Keycloak tự chặn request đến `/documents/101`. Trong thiết kế gọi quyết định trực tiếp của bài, API chọn resource ID và scope theo route và dữ liệu đã tải.

Tại database ứng dụng, lưu ánh xạ:

```text
Document 101 -> tenant-a -> Keycloak resource ID của doc-a-101
Document 201 -> tenant-b -> Keycloak resource ID của doc-b-201
```

Không lấy resource ID từ request body. Nếu API tải tài liệu của tenant-b nhưng xin quyền trên resource của tenant-a, quyết định của Keycloak có thể đúng cho resource được hỏi mà API vẫn làm lộ dữ liệu sai. Tính đúng của ánh xạ là một phần của bảo vệ tài nguyên.

### 4.3. Phân biệt hai nghĩa của owner

Resource owner trong cơ chế UMA của Keycloak không tự động là tác giả trong database nghiệp vụ. Resource được tạo dưới quyền client tài nguyên có thể gắn với owner theo mô hình quản lý của client.

Trong bài, trường `authorSubject` của tài liệu được API quản lý và là căn cứ cấm tự xuất bản. Không suy ra tác giả từ owner mặc định của resource, và không bật cơ chế chia sẻ do resource owner quản lý khi bài chưa thiết kế luồng đó.

## 5. Tạo policy nhỏ, rõ và có thể kết hợp

Dùng các policy tích hợp sẵn dựa trên role và group. Bài không yêu cầu tải lên script hoặc bật cơ chế chạy mã tùy ý ở máy chủ danh tính.

### 5.1. Role policy

Tạo ba role policy, logic `Positive`:

| Policy | Client role được kiểm tra |
|---|---|
| `has-document-read` | `documents-api:documents-read` |
| `has-document-edit` | `documents-api:documents-edit` |
| `has-document-publish` | `documents-api:documents-publish` |

Chọn role trong đúng namespace client. Một realm role hoặc role của client khác có cùng tên không được coi là tương đương.

Mỗi policy chỉ chọn một role trong lab để loại bỏ sự mơ hồ về kết hợp nhiều role. Nếu thêm nhiều role vào một policy, phải kiểm tra lại cách cấu hình required role và điều kiện đạt của loại policy đó.

### 5.2. Group policy

Tạo hai group policy, logic `Positive`:

| Policy | Group |
|---|---|
| `member-of-tenant-a` | `/tenants/tenant-a` |
| `member-of-tenant-b` | `/tenants/tenant-b` |

Không chọn group cha `/tenants`. Nếu phiên bản có tùy chọn áp dụng cho group con, cấu hình chủ đích và ghi lại; không bật kế thừa rộng khi chưa cần.

Group policy kiểm tra membership được hệ thống quản lý. Nó không đọc một header như `X-Tenant` rồi tin đó là tenant của người dùng.

## 6. Tạo scope permission với điều kiện AND

Tạo các scope-based permission sau, mỗi permission gắn đúng một resource, một scope và hai policy:

| Permission | Resource | Scope | Policy bắt buộc |
|---|---|---|---|
| `a-read` | doc-a-101 | document:read | has-document-read AND member-of-tenant-a |
| `a-edit` | doc-a-101 | document:edit | has-document-edit AND member-of-tenant-a |
| `a-publish` | doc-a-101 | document:publish | has-document-publish AND member-of-tenant-a |
| `b-read` | doc-b-201 | document:read | has-document-read AND member-of-tenant-b |
| `b-edit` | doc-b-201 | document:edit | has-document-edit AND member-of-tenant-b |
| `b-publish` | doc-b-201 | document:publish | has-document-publish AND member-of-tenant-b |

Đặt decision strategy của từng permission là `Unanimous`, để cả policy chức năng và policy tenant đều phải đạt trong cấu hình này.

Nếu chọn `Affirmative`, một policy cho phép có thể đủ để permission đạt. Khi đó người có role đọc nhưng sai tenant, hoặc người đúng tenant nhưng không có role, có thể được cho phép ngoài thiết kế. Đây là một lỗi cần kiểm thử trực tiếp, không chỉ kiểm tra bằng mắt tên policy.

Decision strategy ở cấp resource server và ở cấp permission có vai trò trong các tầng kết hợp khác nhau. Việc đặt đúng strategy không thay thế kiểm tra những permission khác cũng áp dụng cho cùng resource và scope. Bài giữ mỗi cặp resource/scope có một permission rõ ràng để hạn chế chồng lấn.

## 7. Đánh giá chính sách trong Admin Console

Dùng chức năng Evaluate của Authorization Services, chọn người dùng, resource và scope cần kiểm tra. Đọc cả quyết định cuối và chi tiết policy thành công hoặc thất bại.

Ma trận mong đợi ở lớp Keycloak:

| Người dùng | A read | A edit | A publish | B read | B edit | B publish |
|---|---:|---:|---:|---:|---:|---:|
| alice | Cho phép | Từ chối | Từ chối | Từ chối | Từ chối | Từ chối |
| bob | Cho phép | Cho phép | Từ chối | Từ chối | Từ chối | Từ chối |
| carol | Từ chối | Từ chối | Từ chối | Cho phép | Từ chối | Cho phép |
| dave | Cho phép | Từ chối | Cho phép | Từ chối | Từ chối | Từ chối |
| erin | Từ chối | Từ chối | Từ chối | Từ chối | Từ chối | Từ chối |
| mallory | Từ chối | Từ chối | Từ chối | Cho phép | Cho phép | Từ chối |

Các ca quan trọng nhất:

- `alice` đọc A đạt nhưng đọc B bị chặn dù có cùng role đọc.
- `erin` thuộc tenant-a vẫn không đọc được A vì thiếu role.
- `bob` sửa A đạt ở Keycloak nhưng chưa có nghĩa mọi trạng thái của tài liệu đều được API cho sửa.
- `carol` có quyền xuất bản B ở Keycloak nhưng API còn phải cấm tự xuất bản nếu carol là tác giả.

Chức năng Evaluate kiểm tra cấu hình chính sách, không chứng minh API đã gọi nó hoặc đã xác minh token người dùng. Cần tiếp tục kiểm thử trên đường request thật.

## 8. Xin quyết định quyền qua token endpoint

Trong lab, API có thể hỏi trực tiếp quyết định cho một resource và scope bằng UMA grant với `response_mode=decision`. Người gọi phải cung cấp access token người dùng hợp lệ; không thay bằng service account token của API nếu mục tiêu là xét quyền của người dùng đó.

Dạng yêu cầu minh họa:

```http
POST /realms/resource-policy-lab/protocol/openid-connect/token
Authorization: Bearer <USER_ACCESS_TOKEN>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:uma-ticket
&audience=documents-api
&permission=<RESOURCE_ID>%23document%3Aread
&response_mode=decision
```

Body thực tế phải được URL-encode đúng. Ký tự `#` phân cách resource và scope trong giá trị permission; không ghép thủ công rồi để nó bị hiểu như fragment URL.

Khi cho phép, chế độ decision trả kết quả dạng:

```json
{
  "result": true
}
```

Yêu cầu bị từ chối không được coi là thành công chỉ vì kết nối HTTP tới Keycloak thực hiện được. Kiểm tra status, nội dung phản hồi và hợp đồng của phiên bản đang chạy.

Đây là cách hỏi quyết định trực tuyến, không phải luồng API nhận một RPT đã được cấp sẵn và kiểm tra permission trong RPT. Hai cách đều có thể được thiết kế, nhưng cách xử lý token và thời gian tồn tại quyết định khác nhau. Bài chọn một cách để đường thực thi rõ ràng.

### 8.1. Hàm gọi quyết định mẫu

Mã dưới dùng `fetch` và `AbortSignal.timeout` trong một phiên bản Node.js có hỗ trợ các API này. Thay issuer bằng URL thật đã cấu hình và tin cậy, không lấy URL từ request người dùng.

```javascript
const ISSUER = 'https://identity.example/realms/resource-policy-lab';
const RESOURCE_SERVER = 'documents-api';
const ALLOWED_SCOPES = new Set([
  'document:read',
  'document:edit',
  'document:publish'
]);

export async function askKeycloakDecision({
  userAccessToken,
  resourceId,
  scope
}) {
  if (!userAccessToken || !resourceId || !ALLOWED_SCOPES.has(scope)) {
    throw new Error('invalid_authorization_request');
  }

  const form = new URLSearchParams({
    grant_type: 'urn:ietf:params:oauth:grant-type:uma-ticket',
    audience: RESOURCE_SERVER,
    permission: `${resourceId}#${scope}`,
    response_mode: 'decision'
  });

  const response = await fetch(
    `${ISSUER}/protocol/openid-connect/token`,
    {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${userAccessToken}`,
        'Content-Type': 'application/x-www-form-urlencoded'
      },
      body: form,
      signal: AbortSignal.timeout(2000),
      redirect: 'error'
    }
  );

  if (response.status === 403) {
    return false;
  }
  if (!response.ok) {
    throw new Error('authorization_service_error');
  }

  const body = await response.json();
  if (body.result !== true) {
    throw new Error('unexpected_authorization_response');
  }
  return true;
}
```

Hàm chỉ trả cho phép khi nhận đúng kết quả cho phép. Timeout, lỗi mạng, chuyển hướng, phản hồi không hợp lệ hoặc lỗi dịch vụ đều không tạo ra quyền mặc định.

API có thể trả lỗi dịch vụ như `503` khi hệ thống quyết định quyền không khả dụng, thay vì nói người dùng chắc chắn thiếu quyền. Điều cần giữ là thao tác không được thực hiện trong tình trạng chưa có quyết định hợp lệ. Log kỹ thuật không chứa access token hoặc toàn bộ header.

Trong ví dụ này, credential client tài nguyên không được dùng để thay danh tính người dùng khi hỏi quyết định. Nếu triển khai có yêu cầu client authentication bổ sung, cần cấu hình theo đúng luồng và phiên bản; secret phải ở máy chủ, không đi qua web.

## 9. Kết hợp quyết định với điều kiện nghiệp vụ

Tài liệu trong database có dạng:

```json
{
  "id": "101",
  "tenantId": "tenant-a",
  "authorSubject": "subject-of-bob",
  "state": "draft",
  "authzResourceId": "resource-id-generated-by-keycloak",
  "version": 7
}
```

Mã kiểm tra phần nghiệp vụ độc lập:

```javascript
export function businessAllows(subject, document, scope) {
  if (!subject || !document) return false;

  switch (scope) {
    case 'document:read':
      return true;

    case 'document:edit':
      return document.state === 'draft' &&
        document.authorSubject === subject;

    case 'document:publish':
      return document.state === 'in_review' &&
        typeof document.authorSubject === 'string' &&
        document.authorSubject.length > 0 &&
        document.authorSubject !== subject;

    default:
      return false;
  }
}
```

Hàm này chỉ là một phần điều kiện; không được gọi riêng rồi bỏ qua Keycloak. Kết quả cuối cùng phải là:

```text
token hợp lệ
AND ánh xạ tài liệu-resource đáng tin
AND Keycloak cho phép resource + scope
AND businessAllows trả true
```

Thứ tự tích hợp cho route xuất bản:

```text
1. Xác minh access token bằng thư viện phù hợp.
2. Kiểm tra issuer, audience documents-api, thuật toán và thời gian hiệu lực.
3. Lấy sub từ token đã xác minh.
4. Tải tài liệu theo ID route; lấy authzResourceId từ database.
5. Hỏi Keycloak đúng resourceId và scope document:publish.
6. Nếu không cho phép, dừng request.
7. Kiểm tra state và tác giả từ dữ liệu tin cậy.
8. Cập nhật bằng giao dịch hoặc điều kiện version/state để tránh dữ liệu đã đổi.
9. Ghi audit event, không ghi token.
```

Không kiểm tra quyền trên version 7 rồi ghi đè version 8 mà không phát hiện thay đổi. Với thao tác nhạy cảm, điều kiện trạng thái và phiên bản cần được kiểm tra trong cách cập nhật có tính nhất quán phù hợp.

## 10. Kiểm thử đủ hai lớp

### 10.1. Điều kiện nghiệp vụ

Dùng cùng resource A và thay đổi trạng thái trong dữ liệu lab:

| Request | Keycloak | Điều kiện API | Kết quả cuối |
|---|---|---|---|
| bob sửa A do bob tạo, A đang draft | Cho phép edit | Đúng tác giả và trạng thái | Cho phép |
| bob sửa A đang in_review | Cho phép edit | Sai trạng thái | Từ chối |
| dave xuất bản A do bob tạo, A đang draft | Cho phép publish | Chưa vào in_review | Từ chối |
| dave xuất bản A do bob tạo, A đang in_review | Cho phép publish | Thỏa | Cho phép |
| carol xuất bản B do carol tạo, B đang in_review | Cho phép publish | Tự xuất bản | Từ chối |
| alice xuất bản A đang in_review | Từ chối publish | Không cần thực hiện thao tác | Từ chối |

API cần trả mã lỗi theo hợp đồng, chẳng hạn `403` khi thiếu quyền và `409` khi trạng thái không còn phù hợp. Không làm lộ nội dung tài liệu tenant khác trong thông báo lỗi.

### 10.2. Thử làm sai ánh xạ và tham số

Trên lab, kiểm tra các request:

- Gửi thêm `scope=document:read` trong body của route xuất bản: API vẫn phải chọn `document:publish` từ route.
- Gửi resource ID của A khi gọi tài liệu B: API phải bỏ qua hoặc từ chối giá trị do người gọi khai.
- Đổi ID đường dẫn sang tài liệu tenant khác: không được trả nội dung ngoài quyền.
- Dùng access token của client khác hoặc realm khác: middleware phải từ chối theo hợp đồng token.
- Dùng ID token của web: không được chấp nhận làm access token cho API.
- Gửi trực tiếp HTTP request không qua giao diện: các kiểm tra vẫn phải hoạt động.

Ẩn nút sửa hoặc xuất bản trên web chỉ hỗ trợ trải nghiệm; người dùng vẫn có thể tạo request trực tiếp.

### 10.3. Thử khi Keycloak không khả dụng

Chặn kết nối từ API tới endpoint quyết định quyền trong môi trường lab, rồi gọi một thao tác cần đánh giá. Kết quả phải không thực hiện thay đổi. Kiểm tra timeout, mã lỗi và log đã lọc bí mật.

Không thêm fallback “tạm cho phép nếu trước đó đã đăng nhập” để chữa lỗi. Nếu dùng cache quyết định trong một thiết kế khác, cần định nghĩa khóa cache đầy đủ, thời hạn, điều kiện vô hiệu và cửa sổ quyền còn tồn tại sau thay đổi.

## 11. Thử thay đổi chính sách và thu hồi

Thực hiện từng thay đổi, lấy access token mới khi cần và ghi lại kết quả:

| Thay đổi | Điều cần kiểm tra |
|---|---|
| Gỡ dave khỏi publishers | Quyết định mới không còn cho xuất bản A |
| Gỡ alice khỏi tenant-a | Không còn đọc A dù vẫn có role đọc |
| Thêm erin vào readers | Chỉ quyền đọc trong tenant-a được mở |
| Đổi permission từ Unanimous sang Affirmative trong lab | Phát hiện được trường hợp chỉ thỏa một policy mà vẫn được cấp |
| Tạo một permission rộng chồng lấn | Bộ kiểm thử phát hiện quyền ngoài dự kiến |
| Xóa hoặc đổi resource A | API không chuyển sang cho phép mặc định khi mapping lỗi |

Vai trò trong token, group membership, cache và cách provider lấy thông tin có thể ảnh hưởng thời gian thay đổi được quan sát. Việc hỏi quyết định trực tuyến không phải bằng chứng tự động rằng mọi thông tin quyền đều được làm mới tức thời. Đo hành vi của phiên bản và cấu hình thực tế.

Nếu chọn thiết kế dùng RPT thay cho decision trực tuyến, cần xét riêng permission đã được ghi trong RPT còn hiệu lực bao lâu. Một RPT đã cấp hoặc một cache quyết định không tự bị chỉnh nội dung khi sửa policy.

## 12. Quản lý vòng đời resource và policy

Lab tạo hai tài nguyên thủ công; hệ thống thật có thể có rất nhiều tài liệu. Trước khi tự động hóa cần quyết định mức chi tiết phù hợp: resource theo từng đối tượng, theo collection hoặc theo loại tài nguyên, kết hợp điều kiện tại ứng dụng.

Resource theo từng tài liệu cho phép gán chính sách cụ thể nhưng làm tăng khối lượng provisioning, đối soát và thu dọn. Không tạo hàng triệu resource nếu yêu cầu chỉ cần policy theo tenant và loại tài liệu, nhưng cũng không gom quá rộng khiến API không còn diễn tả được phạm vi cần bảo vệ.

Với provisioning tự động:

- Chỉ dịch vụ được phép mới tạo, cập nhật hoặc xóa resource qua API bảo vệ tương ứng.
- Secret hoặc token provisioning được giữ ở máy chủ và có quyền tối thiểu.
- Lưu ID resource tại dữ liệu ứng dụng, không liên kết bằng tên hiển thị dễ thay đổi.
- Có cơ chế đối soát resource mồ côi, mapping thiếu và tài liệu đã xóa.
- Nếu tạo tài liệu và resource không cùng giao dịch, trạng thái trung gian phải mặc định không công khai.
- Chuyển tenant của tài liệu phải cập nhật chính sách và mapping một cách có kiểm soát; không chỉ sửa một cột trong database.

Thay đổi policy cần được rà soát như thay đổi mã phân quyền: có người phê duyệt, bản cấu hình trước/sau, kiểm thử phủ định và cách quay lui. Export cấu hình phải được xem xét bí mật trước khi lưu vào kho mã.

## 13. Bằng chứng nghiệm thu

Ghi rõ phiên bản, realm, client, resource ID, policy và decision strategy thực tế. Bằng chứng tối thiểu gồm:

| Nhóm bằng chứng | Nội dung |
|---|---|
| Mô hình | Resource, scope, policy, permission và quy tắc nghiệp vụ |
| Cấu hình | Role/group mapping, strategy, cấu hình mặc định đã rà soát |
| Evaluate | Kết quả từng dòng của ma trận sáu người dùng |
| Đường request thật | API hỏi đúng resource/scope và không bỏ qua quyết định |
| Điều kiện nghiệp vụ | Cấm sửa sai trạng thái và cấm tự xuất bản |
| Ca phủ định | Sai tenant, thiếu role, token sai, tham số bị sửa |
| Vận hành | Lỗi endpoint quyết định không dẫn tới cho phép |
| Thu hồi | Thời gian và điều kiện quyền mới được quan sát sau thay đổi |

Không trình bày kết quả kỳ vọng trong bài như thể đã chạy thành công trên hệ thống của bạn. Lưu kết quả thực, các khác biệt và cách xử lý; tránh đưa token, secret hoặc dữ liệu người dùng thật vào báo cáo.

Bài hoàn thành khi quyết định của Keycloak và điểm thực thi tại API cùng bảo vệ đúng một tài liệu, một hành động và một danh tính, đồng thời những trường hợp vượt quyền đều có bằng chứng bị chặn.