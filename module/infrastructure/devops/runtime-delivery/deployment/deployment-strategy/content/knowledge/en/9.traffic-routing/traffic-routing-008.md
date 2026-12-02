# Ngăn người dùng bên ngoài tự chọn đường đi thử nghiệm trái phép

Trong một đợt Canary, hệ thống có thể dùng header, cookie, query parameter hoặc thông tin user/tenant để chọn request vào phiên bản thử nghiệm. Những thuộc tính này rất hữu ích để tạo cohort, nhưng cũng có thể trở thành điểm yếu nếu hệ thống tin dữ liệu do client tự gửi. Người dùng bên ngoài có thể thử thêm header `x-release-cohort: canary`, sửa cookie, thay query parameter hoặc gọi thẳng hostname preview để tự đưa request vào phiên bản chưa được phép.

Để ngăn việc đó, cần xác định rõ **ranh giới tin cậy (trust boundary)**: dữ liệu nào do client kiểm soát, dữ liệu nào đã được xác thực, thành phần nào được quyền tạo routing metadata và backend nào được phép tin metadata đó. Gateway biên phải loại bỏ các dấu hiệu cohort do client tự khai báo, xác thực danh tính theo cơ chế chuẩn, áp dụng allowlist/chính sách thử nghiệm rồi mới tạo metadata nội bộ. Backend vẫn phải thực hiện authorization cho từng thao tác; việc được định tuyến vào Canary không đồng nghĩa người dùng được cấp thêm quyền.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện các cách client có thể tự chọn route thử nghiệm trái phép.
2. Phân biệt dữ liệu routing do client gửi với metadata được tạo tại trust boundary.
3. Thiết kế gateway loại bỏ header/cookie/query không đáng tin, xác thực identity và gán cohort có kiểm soát.
4. Chọn hành vi fallback an toàn khi thiếu hoặc sai routing metadata.
5. Bảo vệ preview hostname, backend nội bộ và service mesh khỏi truy cập vòng qua gateway.
6. Kiểm thử, giám sát và lưu bằng chứng rằng chỉ user/tenant được duyệt mới vào được Canary.

## 1. Mối đe dọa: client tự chọn đường đi thử nghiệm

### 1.1. Vì sao routing metadata có thể bị giả mạo?

HTTP request chứa nhiều trường do client có thể tùy ý thay đổi. Ví dụ:

```http
GET /orders HTTP/1.1
Host: api.example.com
X-Release-Cohort: canary
Cookie: release_cohort=canary
```

Nếu gateway hoặc ứng dụng chỉ kiểm tra giá trị `canary` mà không xác minh nguồn gốc, bất kỳ client nào cũng có thể thử gửi các giá trị tương tự. Tương tự, các query parameter như `?preview=true`, path `/preview`, hostname `canary.example.com` hoặc header tenant/user tự khai báo đều không tự chứng minh người gửi được phép tham gia thử nghiệm.

### 1.2. Các kiểu tấn công thường gặp

| Dữ liệu bị lợi dụng | Cách client thử vượt kiểm soát | Rủi ro |
| --- | --- | --- |
| HTTP header | Tự gửi `x-release-cohort: canary` hoặc `x-tenant-id: pilot` | Bị route vào phiên bản thử nghiệm hoặc tenant khác |
| Cookie | Sửa `release_cohort=canary` trong browser/devtools | Tự gán cohort hoặc làm sai kết quả thử nghiệm |
| Query parameter | Gọi `?preview=true` hoặc `?version=next` | Bypass route mặc định nếu query được tin như quyền truy cập |
| Path/hostname | Gọi `/internal-preview`, `canary.api.example.com` hoặc preview host | Truy cập backend chưa mở cho người dùng bên ngoài |
| JWT claim không được xác minh | Gửi token giả hoặc token sai issuer/audience | Giả danh user/tenant thuộc nhóm pilot |
| Forwarded header | Giả `X-Forwarded-For`, `X-Original-URL` hoặc header identity | Bypass IP policy, logging hoặc rule dựa trên proxy metadata |
| Truy cập trực tiếp backend | Gọi IP/NodePort/LoadBalancer của Canary bỏ qua gateway | Bỏ qua xác thực, routing policy và rate limit ở biên |

Không phải mọi hành vi sửa header đều là khai thác nghiêm trọng; vấn đề xuất hiện khi hệ thống dùng dữ liệu không đáng tin để quyết định truy cập hoặc chuyển request tới một backend có mức phơi bày khác. Hãy đánh giá cả khả năng lộ tính năng chưa phát hành, dữ liệu thử nghiệm, hành vi chưa ổn định và các khác biệt bảo mật giữa Stable/Canary.

### 1.3. Phân biệt routing với authorization

Routing trả lời: **request được gửi tới backend hoặc phiên bản nào?** Authorization trả lời: **người gọi có được phép thực hiện hành động hoặc truy cập tài nguyên đó không?**

Một user có thể được đưa vào Canary để kiểm thử giao diện mới nhưng vẫn không có quyền xem đơn hàng của user khác. Ngược lại, user có quyền truy cập chức năng production không mặc nhiên có quyền vào preview endpoint nội bộ. Không dùng cohort flag làm cơ chế cấp quyền; backend phải tiếp tục kiểm tra authentication và authorization như bình thường.

## 2. Xác định ranh giới tin cậy

### 2.1. Phân loại nguồn dữ liệu

| Nguồn | Mức tin cậy mặc định | Cách xử lý |
| --- | --- | --- |
| Header/query/path do Internet client gửi | Không đáng tin | Không dùng trực tiếp làm bằng chứng user/tenant được duyệt |
| Cookie do browser gửi | Không đáng tin nếu chưa xác minh | Kiểm tra chữ ký/phiên ở server; không xem cookie tự khai là quyền |
| JWT đã xác minh | Có thể tin các claim đúng issuer/audience và policy | Xác minh chữ ký, thời hạn, issuer, audience và claim cần thiết |
| Session tra từ kho server-side | Có thể tin sau khi xác thực session | Kiểm tra session còn hiệu lực, user và tenant context |
| Allowlist/cohort registry do hệ thống quản trị | Tin theo quyền quản trị và tính toàn vẹn của nguồn | Giới hạn người sửa, audit thay đổi và thời hạn tham gia |
| Header do gateway tin cậy tạo | Tin trong phạm vi kết nối gateway-backend đã bảo vệ | Gateway xóa header đầu vào, gán lại; backend chỉ nhận từ gateway tin cậy |
| IP nguồn hoặc forwarded header | Chỉ tin khi proxy chain được cấu hình đúng | Chỉ lấy client IP từ proxy hop đã xác định; không tin header tùy ý |

Ranh giới tin cậy thường nằm tại gateway/edge proxy sau bước xác thực. Tuy nhiên, chỉ gọi một thành phần là “gateway” không làm nó đáng tin tự động. Phải bảo vệ đường vào gateway, giới hạn ai có thể gọi backend, xác thực kết nối giữa các proxy và ngăn request đi vòng qua lớp kiểm soát.

### 2.2. Luồng xử lý an toàn

```mermaid
flowchart TD
    A[Internet client] --> B[Edge gateway]
    B --> C[Xóa header/cookie routing do client gửi]
    C --> D[Xác thực token hoặc session]
    D --> E{Identity hợp lệ?}
    E -- Không --> F[Từ chối theo auth policy]
    E -- Có --> G[Đọc user/tenant từ nguồn tin cậy]
    G --> H[Kiểm tra allowlist và policy cohort]
    H --> I[Gán routing metadata nội bộ]
    I --> J[Route theo policy]
    J --> K[Stable hoặc Canary]
    K --> L[Backend tiếp tục authorization]
```

Trình tự này có chủ đích: **xóa giá trị do client kiểm soát trước khi sử dụng tên header đó**, xác thực danh tính, sau đó mới tạo metadata nội bộ. Nếu gateway match `x-release-cohort: canary` trước khi loại bỏ giá trị client gửi, request giả mạo vẫn có thể vào Canary.

### 2.3. Xác định ai được quyền tham gia thử nghiệm

Chính sách cohort có thể dựa trên:

- Danh sách user được chủ sản phẩm hoặc nhóm thử nghiệm phê duyệt.
- Danh sách tenant pilot có chủ sở hữu, phạm vi và thời hạn.
- Claim trong token do identity provider tin cậy cấp.
- Feature flag/cohort registry được quản lý ở server-side.
- Hash ổn định từ user/tenant đã xác thực, kết hợp với tỷ lệ rollout đã phê duyệt.

Không nên dùng một header hoặc query parameter để tự đăng ký vào allowlist. Quyền sửa danh sách pilot cần được giới hạn và ghi audit; mỗi thay đổi nên có người thực hiện, lý do, thời điểm và thời hạn hết hiệu lực.

## 3. Loại bỏ và tạo lại routing metadata tại gateway

### 3.1. Strip-and-set

Mẫu xử lý phổ biến:

1. Nhận request từ client.
2. Xóa các header nội bộ có thể bị client giả mạo, ví dụ `x-release-cohort`, `x-authenticated-user`, `x-tenant-id`.
3. Xác thực token/session bằng issuer và audience được cấu hình.
4. Lấy user ID/tenant ID từ identity đã xác minh; không lấy từ header cùng tên do client gửi.
5. Kiểm tra user/tenant có nằm trong cohort được phê duyệt và release hiện tại còn mở không.
6. Gateway tự đặt header nội bộ hoặc gắn metadata qua cơ chế proxy đáng tin.
7. Chuyển request tới backend qua kết nối được bảo vệ.

Ví dụ logic ở gateway (pseudocode):

```text
on_request(request):
    remove_header(request, "x-release-cohort")
    remove_header(request, "x-authenticated-user")
    remove_header(request, "x-verified-tenant")

    identity = validate_access_token(request.authorization)
    if identity.invalid:
        return 401

    tenant = identity.verified_tenant_id
    user = identity.verified_subject

    if policy.is_approved_pilot(tenant, user, release_id):
        set_internal_header(request, "x-release-cohort", "canary")
    else:
        set_internal_header(request, "x-release-cohort", "stable")

    forward_to_backend(request)
```

Đây là logic minh họa, không phải cấu hình chạy trực tiếp của một gateway cụ thể. Cần dùng filter/plugin/auth policy phù hợp với sản phẩm đang triển khai. Đảm bảo `remove_header` diễn ra trước mọi rule routing có thể sử dụng header đó.

### 3.2. Không chỉ xóa một header

Liệt kê tất cả tên header có ảnh hưởng tới routing hoặc identity, gồm cả biến thể viết hoa/thường và header legacy. Ví dụ:

- `x-release-cohort`, `x-canary`, `x-preview`.
- `x-user-id`, `x-tenant-id`, `x-authenticated-user`.
- `x-forwarded-user`, `x-forwarded-groups`, `x-original-url`.
- Header do framework hoặc proxy nội bộ dùng để truyền route metadata.

HTTP header name không phân biệt hoa/thường theo chuẩn, nhưng proxy/filter có thể chuẩn hóa hoặc xử lý nhiều bản sao header theo cách khác nhau. Hãy từ chối request có header trùng lặp hoặc xung đột nếu gateway không thể chuẩn hóa an toàn. Tránh chỉ xóa một biến thể tên rồi để biến thể khác đi qua.

### 3.3. Bảo vệ header giữa các proxy

Trong hệ thống nhiều lớp, gateway biên có thể tạo header nội bộ, sau đó một ingress hoặc mesh proxy khác đọc nó. Cần:

- Chỉ cho phép backend nhận traffic từ gateway/proxy được xác thực.
- Dùng mTLS hoặc cơ chế xác thực workload phù hợp giữa các hop.
- Chặn đường truy cập trực tiếp vào Pod/Service Canary từ Internet.
- Xác định proxy nào có quyền ghi đè metadata và proxy nào chỉ được đọc.
- Tránh để service bên ngoài trust boundary tự đặt `x-release-cohort`.
- Ghi log route decision và nguồn policy mà không ghi token hoặc dữ liệu nhạy cảm.

Nếu một internal service có thể được gọi trực tiếp từ client hoặc workload không đáng tin, header nội bộ không còn là bằng chứng đáng tin. Cần xác thực service identity và kiểm tra authorization tại backend.

## 4. Xác thực user, tenant và cohort

### 4.1. JWT claim chỉ đáng tin sau khi xác minh

Gateway có thể đọc claim như `sub`, `tenant_id`, `groups` hoặc `pilot_cohort` từ JWT nếu token đã được xác minh. Các kiểm tra tối thiểu gồm:

- Chữ ký token hợp lệ theo khóa của issuer tin cậy.
- `iss` đúng identity provider được cấu hình.
- `aud` chứa audience dành cho API/gateway hiện tại.
- `exp` và các điều kiện thời gian khác còn hiệu lực.
- Algorithm và key ID được phép; không chấp nhận thuật toán yếu hoặc nguồn khóa không tin cậy.
- Claim user/tenant có định dạng hợp lệ và phù hợp với policy.

Không decode payload JWT rồi tin claim mà không xác minh chữ ký. Payload JWT thường chỉ được mã hóa Base64URL, không mặc nhiên được mã hóa bí mật. Cũng không cho phép client tự thêm claim bằng cách sửa payload.

### 4.2. Tenant identity và chống truy cập chéo tenant

Với ứng dụng multi-tenant, tenant ID phải đến từ identity/session đã xác thực hoặc mapping server-side. Nếu API nhận `tenant_id` trong path/body để chọn tài nguyên, backend vẫn phải xác minh user có quyền với tenant đó. Routing vào Canary không được thay thế kiểm tra quyền truy cập dữ liệu.

Không dùng một tenant ID từ header do client gửi để chọn cohort rồi đồng thời dùng chính header đó làm cơ sở authorization. Hai quyết định cần dựa trên identity và quyền đã xác minh, tránh lỗi confused deputy hoặc truy cập chéo tenant.

### 4.3. Allowlist có thời hạn

Allowlist pilot nên có tối thiểu:

| Trường | Mục đích |
| --- | --- |
| User/tenant key | Định danh nhóm được phép tham gia |
| Release ID | Gắn quyền tham gia với một đợt phát hành cụ thể |
| Scope | Dịch vụ, tính năng hoặc route được thử nghiệm |
| Approved by | Người/nhóm phê duyệt |
| Valid from / expires at | Khoảng thời gian hiệu lực |
| Status | Active, suspended hoặc revoked |
| Reason | Mục đích thử nghiệm và ticket liên quan |

Khi release kết thúc hoặc user/tenant bị thu hồi, gateway cần cập nhật mapping và dừng đưa request mới vào Canary. Không giữ allowlist vô thời hạn hoặc tái sử dụng cohort cũ cho release khác mà không đánh giá.

### 4.4. Hash cohort ổn định không phải authorization

Hash user/tenant đã xác thực để chọn một tỷ lệ cohort có thể giữ kết quả ổn định:

```text
bucket = stable_hash(release_id + ":" + verified_tenant_id) mod 100

if tenant_is_eligible and bucket < canary_percent:
    cohort = "canary"
else:
    cohort = "stable"
```

Hash chỉ phân nhóm trong tập identity đã đủ điều kiện. Nó không chứng minh người dùng được phép truy cập tính năng hoặc dữ liệu. Nếu `tenant_is_eligible` chưa được xác minh, kết quả hash không được dùng để đưa tenant vào Canary.

## 5. Hành vi fallback an toàn

### 5.1. Phân biệt identity lỗi và cohort không hợp lệ

Hai tình huống cần xử lý khác nhau:

- **Authentication không hợp lệ:** token hết hạn, chữ ký sai, session không tồn tại hoặc identity không xác minh được. Thực hiện auth policy bình thường, thường trả `401` hoặc `403`; không biến lỗi identity thành quyền vào Canary.
- **Identity hợp lệ nhưng không thuộc cohort:** định tuyến về Stable theo policy mặc định.
- **Routing metadata thiếu/sai định dạng:** bỏ metadata và áp dụng Stable hoặc từ chối nếu request đang vào một endpoint preview yêu cầu cohort cụ thể.
- **Cohort registry/policy service không truy cập được:** giữ Stable hoặc tạm từ chối theo mức độ nhạy cảm; không tự mở Canary cho mọi người.

Với API public thông thường, fallback Stable giúp dịch vụ tiếp tục phục vụ khi hệ thống gán cohort lỗi. Với preview endpoint riêng chỉ dành cho tester, thiếu quyền phải bị từ chối thay vì tự chuyển sang backend preview.

### 5.2. Fail closed theo đúng lớp

“Fail closed” không có nghĩa mọi lỗi đều phải trả 403. Ý nghĩa là khi không xác minh được điều kiện bảo mật, không cấp quyền hoặc không chọn backend thử nghiệm. Có thể vẫn route về Stable nếu Stable là đường mặc định hợp lệ cho người dùng public. Nếu request yêu cầu một tài nguyên nội bộ, endpoint preview hoặc thao tác được bảo vệ, cần từ chối khi không có authorization hợp lệ.

### 5.3. Không dùng Canary làm fallback khi Stable lỗi

Nếu Stable gặp sự cố, không tự động đưa toàn bộ traffic vào Canary chỉ vì Canary đang tồn tại. Canary có thể chưa đủ capacity, chưa được phê duyệt hoặc chưa qua kiểm chứng toàn diện. Failover sang Canary là một quyết định phát hành riêng, cần health check, capacity gate và quyền phê duyệt rõ ràng.

## 6. Bảo vệ preview endpoint và đường truy cập backend

### 6.1. Preview hostname không phải bí mật

Tên như `canary.example.com`, `preview.example.com` hoặc một URL khó đoán không phải cơ chế kiểm soát truy cập. Hostname có thể bị phát hiện qua DNS, certificate transparency, log, source code hoặc chia sẻ nhầm. Preview endpoint cần xác thực và authorization độc lập.

Các biện pháp phù hợp:

- Chỉ expose qua private network/VPN hoặc identity-aware proxy nếu yêu cầu chỉ dành cho nhân viên/tester.
- Yêu cầu authentication mạnh và allowlist role/user/tenant.
- Không cho phép public route bỏ qua WAF, rate limit, audit hoặc policy tương đương production.
- Dùng NetworkPolicy/security group để hạn chế nguồn truy cập backend.
- Không để NodePort, public LoadBalancer hoặc Pod IP của Canary mở đường truy cập ngoài ý muốn.
- Kiểm tra hostname và listener mặc định; request có Host lạ phải bị từ chối hoặc route về backend an toàn.

### 6.2. Kubernetes Service không tự bảo vệ quyền truy cập

Service `ClusterIP` thường chỉ có thể truy cập trong cluster, nhưng mọi workload có network path phù hợp có thể gọi nó nếu không có chính sách bổ sung. `ClusterIP` không phải authorization. NetworkPolicy có thể giới hạn Pod nào được kết nối tới Canary Service, nhưng cần CNI hỗ trợ và policy phải chọn đúng namespace/pod labels.

Ví dụ NetworkPolicy giới hạn ingress tới Pod Canary chỉ từ Pod mang nhãn `role: trusted-gateway` trong namespace `edge-system`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: canary-only-from-edge-gateway
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: orders-api
      version: canary
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge-system
          podSelector:
            matchLabels:
              role: trusted-gateway
      ports:
        - protocol: TCP
          port: 8080
```

Đây là ví dụ minh họa. NetworkPolicy chỉ kiểm soát kết nối mạng theo khả năng CNI; nó không xác thực user/tenant, không xác minh header và không thay thế authentication/authorization ở gateway/backend. Kiểm tra nhãn namespace, Pod, port và chính sách egress thực tế trước khi áp dụng.

### 6.3. Bảo vệ service mesh

Nếu dùng Istio hoặc mesh tương tự, cần bảo đảm:

- Chỉ gateway workload được phép gọi Canary service nếu đó là chính sách mong muốn.
- Workload identity và mTLS được bật đúng phạm vi.
- AuthorizationPolicy kiểm tra principal/namespace/service account tin cậy.
- VirtualService chỉ match metadata đã được gateway tạo sau xác thực.
- Workload không nằm trong mesh hoặc bypass sidecar không thể gọi backend trực tiếp.

Routing rule chỉ quyết định destination; AuthorizationPolicy hoặc cơ chế authorization tương ứng mới quyết định workload nào được phép kết nối. Cần xem xét cả cấu hình mesh và đường mạng ngoài mesh.

## 7. Ví dụ cấu hình routing có kiểm soát

### 7.1. Mô hình hai lớp: edge gateway và internal router

Một mô hình dễ kiểm tra là:

1. Edge gateway công khai nhận request, loại bỏ header cohort do client gửi và xác thực token.
2. Policy service hoặc logic gateway kiểm tra user/tenant có trong allowlist của release không.
3. Edge gateway tạo header nội bộ `x-release-cohort` với giá trị `canary` hoặc `stable`.
4. Internal gateway/mesh chỉ nhận traffic từ edge gateway đã xác thực và route theo header nội bộ.
5. Backend vẫn kiểm tra authorization của request.

Nếu dùng một gateway duy nhất, cần bảo đảm filter xóa header xảy ra trước rule match và route. Một số API routing đánh giá match trước filter; vì vậy không nên giả định có thể vừa match header không tin cậy vừa xóa header trong cùng một rule mà vẫn an toàn.

### 7.2. HTTPRoute: loại bỏ header ở edge trước khi dùng route nội bộ

Gateway API hỗ trợ filter `RequestHeaderModifier` để xóa header khỏi request được chuyển tiếp. Ví dụ dưới đây minh họa route edge mặc định xóa các header nội bộ do client gửi và chuyển tới một upstream xử lý identity/cohort. Upstream này có nhiệm vụ xác thực request và tạo metadata nội bộ cho chặng tiếp theo:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: public-api-edge
  namespace: edge-system
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - api.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      filters:
        - type: RequestHeaderModifier
          requestHeaderModifier:
            remove:
              - x-release-cohort
              - x-authenticated-user
              - x-verified-tenant
      backendRefs:
        - name: identity-routing-proxy
          namespace: edge-system
          port: 8080
```

Đây chỉ là một phần của cấu hình: `identity-routing-proxy` phải thực hiện authentication, authorization/pilot policy và tạo metadata đã xác minh; upstream này phải được bảo vệ để chỉ edge gateway có thể gọi. Nếu implementation không hỗ trợ filter hoặc route cross-namespace, cần cấu hình ReferenceGrant và policy tương ứng. Không để request đi thẳng từ public listener tới internal Canary route trước khi header không tin cậy được loại bỏ.

### 7.3. Istio: chỉ route header do gateway tin cậy tạo

Ví dụ `VirtualService` có thể match header nội bộ và gửi tới subset Canary:

```yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: orders-api
  namespace: production
spec:
  hosts:
    - orders-api.production.svc.cluster.local
  http:
    - match:
        - headers:
            x-release-cohort:
              exact: canary
      route:
        - destination:
            host: orders-api.production.svc.cluster.local
            subset: canary
          weight: 100
    - route:
        - destination:
            host: orders-api.production.svc.cluster.local
            subset: stable
          weight: 100
```

Rule này chỉ an toàn nếu request tới mesh đã đi qua gateway tin cậy, header client đã bị xóa và gateway tự tạo lại giá trị. Nếu Pod hoặc service khác có thể gọi trực tiếp và tự đặt header, rule vẫn có thể bị lợi dụng. Kết hợp AuthorizationPolicy/mTLS để giới hạn principal được phép gọi service; không dựa vào VirtualService làm cơ chế authorization.

### 7.4. Default route và preview route

Đối với API public, default route có thể gửi mọi request không nằm trong cohort pilot tới Stable. Preview hostname riêng cần một policy auth bắt buộc; request không có identity/role hợp lệ phải bị từ chối. Không cấu hình default preview route trỏ tới Canary cho mọi request có Host lạ hoặc header thiếu.

## 8. Kiểm thử bảo mật routing

### 8.1. Bộ test âm tính

Trước khi mở Canary, kiểm tra các trường hợp sau:

| Test | Request/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Header giả | Client tự gửi `x-release-cohort: canary` | Bị xóa; user không pilot đi Stable |
| Header viết hoa/thường | Gửi biến thể casing hoặc header trùng | Chuẩn hóa/xóa an toàn hoặc từ chối request mơ hồ |
| Cookie giả | Sửa cookie thành `canary` | Không được dùng làm quyền; route theo identity/policy server-side |
| Query giả | Gửi `?preview=true` | Không tự cấp quyền; xử lý theo route public thông thường |
| Tenant giả | Gửi `x-tenant-id` của tenant pilot | Gateway bỏ header và dùng tenant claim đã xác minh |
| JWT giả | Token chữ ký sai hoặc issuer/audience sai | Authentication bị từ chối |
| JWT hết hạn | Token đã hết hạn | Trả lỗi auth theo policy; không vào Canary |
| User không pilot | Identity hợp lệ nhưng không trong allowlist | Stable hoặc bị từ chối nếu vào preview-only endpoint |
| Gọi preview host | User ngoài danh sách truy cập hostname preview | 401/403 hoặc bị chặn tại network boundary |
| Gọi backend trực tiếp | Truy cập Canary Service/NodePort/Pod IP bỏ qua gateway | Không kết nối được hoặc bị authorization từ chối |
| Policy service lỗi | Cohort registry không phản hồi | Không mở Canary mặc định; giữ Stable hoặc từ chối theo endpoint policy |
| Thu hồi pilot | User/tenant bị gỡ khỏi allowlist | Request mới không còn vào Canary sau thời gian cập nhật policy quy định |

### 8.2. Test dương tính

Kiểm tra user/tenant pilot hợp lệ có thể vào Canary sau khi gateway xác thực và tạo metadata nội bộ. Xác nhận:

- Cohort assignment đúng release ID và scope.
- Cùng user/tenant giữ kết quả nhất quán theo chính sách.
- Backend nhận metadata từ gateway tin cậy.
- Authorization của chức năng vẫn được thực hiện bình thường.
- Audit ghi lại quyết định route mà không lưu token hoặc secret.

### 8.3. Test bypass nhiều lớp

Kiểm tra cả đường đi trực tiếp tới load balancer, NodePort, Ingress preview, Gateway, Service và Pod IP trong phạm vi mạng cho phép. Một cấu hình edge an toàn không có ý nghĩa nếu backend Canary còn public qua một listener khác. Kiểm tra DNS record, certificate, firewall/security group, Kubernetes Service type, NetworkPolicy và mesh authorization.

## 9. Quan sát và audit quyết định routing

### 9.1. Log quyết định, không log bí mật

Một bản ghi route decision có thể gồm:

- Request ID/trace ID.
- Release ID và policy version.
- Kết quả authentication (đạt/không đạt) và loại identity, không ghi token.
- Cohort được gán: stable/canary/holdback.
- Lý do quyết định: allowlist, tenant tier, hash bucket hoặc fallback.
- Backend/version thực tế nhận request.
- Timestamp và gateway instance.

Không ghi access token, cookie session, email hoặc user ID thô vào log không cần thiết. Dùng ID giả danh/pseudonymous hoặc trace có quyền truy cập và retention phù hợp.

### 9.2. Metrics bảo mật và vận hành

Theo dõi:

- Số request có header/cookie/query cohort do client gửi bị loại bỏ.
- Số lần authentication/authorization thất bại.
- Số route decision vào Canary theo policy và cohort.
- Số request bị từ chối khi gọi preview/backend trực tiếp.
- Tỷ lệ route fallback về Stable do policy service lỗi.
- Phiên bản policy/allowlist và thời điểm cập nhật.

Không dùng user ID hoặc tenant ID có cardinality cao làm label metrics. Dùng nhóm tổng hợp như `decision`, `route_policy`, `release_id` hoặc `cohort`; chi tiết từng request để trong trace/log có kiểm soát.

### 9.3. Cảnh báo bất thường

Đặt alert nếu tỷ lệ header giả tăng đột biến, số request vào Canary vượt cohort dự kiến, backend nhận header nội bộ từ nguồn không tin cậy, hoặc có traffic tới preview host từ Internet ngoài phạm vi. Cũng cần cảnh báo khi policy service/identity provider lỗi khiến route fallback tăng cao.

## 10. Tình huống vận hành

### Tình huống A — Người dùng tự thêm header Canary

Một user public mở DevTools và thêm `x-release-cohort: canary`. Gateway hiện tại match header này rồi gửi request tới phiên bản mới.

**Cách xử lý:** sửa edge gateway để xóa header client gửi trước mọi rule routing; xác thực identity và tạo lại header từ cohort policy. Test user không pilot phải luôn vào Stable, kể cả khi gửi nhiều biến thể header.

### Tình huống B — Cookie pilot bị chia sẻ

Một tester gửi cookie `release_cohort=canary` cho người khác. Người nhận cookie có thể vào phiên bản mới.

**Cách xử lý:** không xem cookie tùy ý là bằng chứng allowlist. Nếu dùng cookie để giữ cohort, cookie phải được bảo vệ bằng chữ ký/validation server-side và gắn với session/user đã xác thực; backend vẫn kiểm tra quyền. Có thể lưu cohort mapping server-side để thu hồi dễ hơn.

### Tình huống C — Tenant ID bị giả mạo

Gateway dùng `x-tenant-id` từ request để tra allowlist. User thuộc tenant A gửi tenant B là tenant pilot.

**Cách xử lý:** gateway bỏ header đầu vào và lấy tenant từ token/session đã xác minh. Backend xác minh user có quyền với tenant đó; không cho phép thay tenant context chỉ bằng header.

### Tình huống D — Preview hostname bị phát hiện

Một hostname preview bị lộ qua log hoặc DNS. Người ngoài truy cập được endpoint Green.

**Cách xử lý:** coi hostname là public information; áp dụng authentication, authorization, private ingress/VPN hoặc identity-aware proxy. Kiểm tra listener và backend để không có đường truy cập bypass.

### Tình huống E — Cohort service không phản hồi

Gateway không gọi được policy service trong thời gian ngắn. Một số request không xác định được cohort.

**Cách xử lý:** với public API, route Stable theo fallback đã duyệt; với preview-only endpoint, từ chối truy cập. Phát cảnh báo, giữ trạng thái policy an toàn và không tự đưa request vào Canary.

## 11. Runbook và checklist

### Trước khi mở Canary

- [ ] Liệt kê mọi header, cookie, query, path và hostname có thể ảnh hưởng tới routing.
- [ ] Xác định trust boundary và proxy nào được quyền tạo routing metadata.
- [ ] Edge gateway xóa header nội bộ do client gửi trước khi match route.
- [ ] JWT/session được xác minh đầy đủ issuer, audience, chữ ký và thời hạn.
- [ ] User/tenant cohort đến từ identity đã xác thực và allowlist có owner/expiry.
- [ ] Backend chỉ nhận traffic từ gateway/proxy được tin cậy theo network/mTLS policy.
- [ ] Preview hostname và backend không có đường public bypass.
- [ ] Default/fallback route đã được xác định; Canary không phải fallback tự động.
- [ ] Authorization vẫn được thực hiện ở backend.
- [ ] Có test âm tính, test dương tính, log, alert và rollback policy.

### Trong quá trình thử nghiệm

- [ ] Theo dõi tỷ lệ request vào Canary và đối chiếu với cohort được duyệt.
- [ ] Theo dõi request có header giả, auth failure và truy cập preview trái phép.
- [ ] Xác minh policy/allowlist thay đổi có audit và thời hạn.
- [ ] Thu hồi user/tenant khỏi cohort có hiệu lực trong thời gian quy định.
- [ ] Nếu identity/policy service lỗi, fallback về Stable hoặc deny theo endpoint policy.
- [ ] Khi phát hiện bypass, đưa Canary về 0, giữ log phục vụ điều tra và xử lý lỗ hổng.

### Sau khi kết thúc release

- [ ] Xóa hoặc hết hạn cohort mapping và header rule cũ.
- [ ] Thu hồi quyền preview tạm thời.
- [ ] Kiểm tra không còn public route hoặc backend access ngoài ý muốn.
- [ ] Lưu release ID, policy version, approvals và kết quả test.
- [ ] Rà soát alert, sự kiện spoofing và các request bị từ chối.

## 12. Bài tập thực hành

### Bài tập 1 — Phát hiện nguồn không đáng tin

Một gateway route Canary nếu request có `x-release-cohort: canary`. Hãy nêu ít nhất bốn cách client có thể tự tạo điều kiện match và cách xử lý ở trust boundary.

**Gợi ý:** header trực tiếp, biến thể casing/duplicate, cookie, query, hostname hoặc gọi backend trực tiếp. Xóa header đầu vào, không tin cookie/query tự khai, bảo vệ preview host và chặn bypass backend.

### Bài tập 2 — Thiết kế strip-and-set

Một API dùng JWT chứa `sub` và `tenant_id`. Chỉ tenant nằm trong allowlist của release `rel-2026-11` được vào Canary. Hãy mô tả thứ tự xác thực và gán header nội bộ.

**Gợi ý:** xóa header cohort/tenant do client gửi; xác minh chữ ký, issuer, audience, exp; lấy tenant từ claim đã xác minh; tra allowlist theo release ID và scope; gateway tự gán cohort; backend vẫn authorization.

### Bài tập 3 — Chọn fallback

Identity hợp lệ nhưng tenant không có trong pilot list; cohort service tạm thời timeout; request thứ ba gọi preview hostname nhưng không có token. Xác định hành vi cho từng trường hợp.

**Gợi ý:** tenant không pilot vào Stable; cohort service lỗi thì public API fallback Stable theo policy; preview hostname không có token phải bị từ chối. Không mở Canary làm fallback.

### Bài tập 4 — Kiểm tra bypass Kubernetes

Canary chỉ được route qua Gateway, nhưng Service Canary đang dùng `type: LoadBalancer`. Hãy nêu nguy cơ và biện pháp.

**Gợi ý:** Service có thể tạo public endpoint bypass Gateway. Chuyển sang ClusterIP nếu phù hợp, giới hạn network/security group, NetworkPolicy và mTLS/authorization; kiểm tra lại mọi đường truy cập trực tiếp.

### Bài tập 5 — Phân biệt route và quyền

Một tester được đưa vào Canary nhưng không có quyền xem dữ liệu thanh toán của tenant khác. Backend chỉ kiểm tra header `x-release-cohort` mà bỏ qua authorization. Sai sót nằm ở đâu?

**Gợi ý:** cohort chỉ quyết định phiên bản; không cấp quyền dữ liệu. Backend phải xác minh identity và quyền truy cập tenant/tài nguyên cho từng request.

## Ghi nhớ

- Header, cookie, query parameter, path và hostname do client kiểm soát không tự chứng minh quyền vào Canary.
- Xóa routing metadata không đáng tin ở trust boundary trước khi dùng nó để match route.
- Chỉ tạo cohort từ user/tenant đã xác thực và policy/allowlist có kiểm soát.
- Gateway và proxy nội bộ phải được bảo vệ; chặn truy cập trực tiếp vào Canary để không bypass chính sách.
- Authentication không hợp lệ phải theo auth policy; identity hợp lệ nhưng không pilot thường đi Stable; preview-only endpoint phải từ chối người không có quyền.
- Routing không phải authorization. Backend tiếp tục kiểm tra quyền cho từng thao tác và từng tenant.
- Khi policy service lỗi, không tự mở Canary; chọn Stable hoặc deny theo mức nhạy cảm của endpoint.
- Kiểm thử cả header spoofing, cookie/query giả, JWT sai, preview host và đường truy cập trực tiếp; lưu audit nhưng không ghi token/secret.
