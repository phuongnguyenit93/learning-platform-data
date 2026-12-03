# Boundary giữa control plane và data plane

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **control plane** (mặt phẳng điều khiển) và **data plane** (mặt phẳng xử lý lưu lượng/dữ liệu) theo **chức năng và quyền hạn**, không chỉ theo tên service hoặc vị trí triển khai.
2. Xác định các **trust boundary** khi chính sách, cấu hình, thông tin định tuyến và lệnh vận hành đi từ control plane sang data plane, cũng như khi dữ liệu/telemetry đi theo chiều ngược lại.
3. Giải thích vì sao xác thực kênh, xác thực danh tính workload, kiểm tra quyền theo mục tiêu và kiểm tra tính toàn vẹn cấu hình đều cần thiết; **mTLS hoặc mạng private không tự là authorization**.
4. Thiết kế cách data plane áp dụng chính sách có phiên bản, giới hạn thời gian hiệu lực, chống replay/rollback, kiểm tra bất biến và chuyển đổi nguyên tử.
5. Xử lý mất kết nối control plane, lệnh sai, policy lỗi và cấu hình cũ theo hướng **fail secure** nhưng vẫn có quyết định rõ về khả năng sẵn sàng.
6. Lập ma trận kiểm thử, mô hình đe dọa và Architecture Decision Record (ADR) chứng minh một lỗi ở data plane không thể tự nâng thành quyền điều khiển hệ thống.

## 1. Boundary giữa control plane và data plane là gì?

Trong nhiều hệ thống hiện đại, **control plane** xác định hoặc phân phối **hệ thống nên hoạt động như thế nào**; **data plane** thực hiện **hoạt động thực tế** theo các quy tắc đã được cấp.

Ví dụ với một nền tảng API:

- **Control plane:** quản lý tuyến API, chính sách xác thực, giới hạn lưu lượng, danh tính dịch vụ, cấu hình tenant, chứng chỉ và phiên bản rollout.
- **Data plane:** gateway/proxy tiếp nhận request thật, kiểm tra các quy tắc được cấp, định tuyến đến backend, xử lý và chuyển tiếp dữ liệu.

Với một nền tảng xử lý job:

- **Control plane ứng dụng:** quyết định ai được tạo job, job thuộc tenant nào, quota nào được áp dụng và worker nào được giao.
- **Data plane thực thi:** worker xử lý đúng job được giao, truy cập tài nguyên theo phạm vi và trả kết quả.

Với Kubernetes:

- **Kubernetes control plane:** API server, scheduler, controller và các thành phần ra quyết định quản lý trạng thái cụm.
- **Workload/data plane:** các Pod và dịch vụ xử lý request hoặc job. Node agent và thành phần hạ tầng hỗ trợ thực thi có vai trò riêng; không nên đơn giản đồng nhất mọi node với một miền quyền.

**Trust boundary giữa hai mặt phẳng** là nơi **quyền đưa ra quyết định điều khiển** và **khả năng thực thi/truy cập dữ liệu** gặp nhau. Hai phía có thể chạy trong cùng cluster, VPC hoặc network segment nhưng vẫn cần được coi là hai miền bảo mật khác nhau.

> **Bất biến cốt lõi:** data plane không được tự tạo, sửa hoặc tự phê duyệt quy tắc điều khiển có thẩm quyền; control plane không được dùng dữ liệu không tin cậy từ data plane làm lệnh quản trị nếu chưa qua xác minh và phân quyền.

Không thể bảo vệ ranh giới này chỉ bằng việc đổi tên namespace thành `control` và `data`. Cần chứng minh **credential, quyền API, đường truyền, nguồn cấu hình, giới hạn dữ liệu và hành vi khi lỗi**.

## 2. Vì sao ranh giới này có giá trị bảo mật lớn?

Giả sử một gateway xử lý request của hàng trăm tenant. Mỗi gateway có thể xem payload, token đã được gửi tới nó, địa chỉ backend và một phần kết quả trả về. Tuy nhiên, gateway **không nên có quyền sửa chính sách toàn nền tảng**.

Nếu một proxy data plane bị chiếm quyền và cùng credential với cấu hình control plane, kẻ tấn công có thể:

- Tắt xác thực cho các tuyến khác, không chỉ tuyến đang xử lý.
- Thay endpoint đích để chuyển dữ liệu sang dịch vụ do mình kiểm soát.
- Cấp quyền truy cập một tenant khác hoặc sửa quota toàn hệ thống.
- Xoay hoặc tải xuống secret ký token, chứng chỉ quản trị.
- Phát hành cấu hình giả cho toàn bộ các proxy.
- Sửa log/policy rồi che giấu thao tác.

Ngược lại, nếu control plane tin mọi nội dung phản hồi do data plane gửi, một gateway bị chiếm quyền có thể giả telemetry, báo sai trạng thái sức khỏe hoặc gửi chuỗi cấu hình nhằm đánh lừa bộ điều khiển. Một giá trị như `healthy=true` trong message **không có nghĩa** data plane có quyền thay cấu hình hay tự đánh dấu một policy là hợp lệ.

**Mục tiêu phân tách** là làm cho sự cố bị giới hạn: quyền của một proxy chỉ phục vụ đúng lưu lượng và cấu hình của nó, còn quyền quản trị chính sách chỉ xuất hiện ở các thành phần và danh tính được ủy quyền riêng.

## 3. Phân biệt năm luồng đi qua boundary

| Loại luồng | Chiều điển hình | Ví dụ | Rủi ro nếu hiểu sai |
|---|---|---|---|
| **Policy/configuration** | Control → Data | Route, auth policy, timeout, quota | Data plane nhận cấu hình giả, sai audience hoặc bản cũ |
| **Control command** | Control → Data | Drain, rollout, disable listener, rotate trust material | Caller ít quyền thay đổi trạng thái vận hành nhạy cảm |
| **Application/data traffic** | Client → Data → Backend | HTTP request, message, object upload | Dữ liệu người dùng bị xem như bằng chứng quyền hoặc lệnh |
| **Telemetry/status** | Data → Control | Metrics, log, health, job progress | Dữ liệu do data plane phát bị dùng làm quyết định quản trị không qua xác minh |
| **Identity/key lifecycle** | Identity/KMS/CA → các miền | Credential, chứng chỉ, chính sách khóa | Cùng một identity có quyền quản trị lẫn xử lý lưu lượng |

Một hệ thống có thể **pull config** (data plane gọi control plane) hoặc **push config** (control plane gọi tới data plane). Cả hai đều có thể an toàn nếu xác thực, authorization và kiểm tra nội dung đúng. Không nên đánh đồng **chiều kết nối TCP** với **chiều cấp quyền**.

**Ví dụ:** worker chủ động pull job từ queue nhưng **quyền tạo và phân công job** vẫn thuộc control plane. Việc worker kết nối tới queue đầu tiên không cho nó quyền tạo hoặc sửa job của người khác.

## 4. Hai lớp trust boundary trong một kiến trúc

### 4.1. Sơ đồ luồng nghiệp vụ và điều khiển

```mermaid
flowchart LR
    U["Client / user không tin cậy"] --> G["Data-plane API gateway"]
    G --> B["Backend / business services"]
    B --> D[("Tenant data store")]
    O["Operator / CI-CD"] --> I["Control-plane management API"]
    I --> P["Policy + configuration service"]
    P --> V[("Versioned config store")]
    G -->|"Pull config có xác thực"| P
    G -->|"Telemetry chỉ là dữ liệu"| T["Telemetry collector"]
    T --> I
    K["IAM / KMS / CA"] -. "Identity và trust material tách scope" .-> G
    K -. "Identity và trust material quản trị" .-> I
```

Ranh giới cần đánh dấu trong review:

1. **Client → gateway:** không tin header, tenant ID, role hoặc URL do client tự đặt.
2. **Gateway → backend:** kênh dịch vụ cần xác minh nguồn, identity và quyền truy cập backend; backend không coi gateway đã có mặt là đủ cho mọi object.
3. **Control → gateway:** policy và config phải có nguồn gốc, đối tượng nhận, phiên bản, hạn hiệu lực và kiểm tra cấu trúc/ngữ nghĩa.
4. **Gateway → control:** cấu hình không được đổi chỉ nhờ một message `status=approved` do gateway gửi.
5. **Control → IAM/KMS:** thay policy, cert, key cần quyền quản trị riêng và audit; không cấp những quyền này cho data plane.
6. **Gateway → dữ liệu tenant:** bất kể route được điều khiển hợp lệ, quyền trên dữ liệu cụ thể vẫn phải được cưỡng chế ở API/data store theo nghiệp vụ.

### 4.2. Chiều phụ thuộc không phải chiều tin cậy

Data plane có thể sử dụng thư viện do nhóm control plane xây dựng, hoặc một controller có thể gọi API proxy để đọc trạng thái. Việc một module **import** module khác không tự chứng minh ai có quyền điều khiển ai. Cần đánh giá:

- **Source dependency:** module nào phụ thuộc code/interface nào?
- **Runtime call:** tiến trình nào kết nối tới tiến trình nào?
- **Authority:** bên nào có quyền ra lệnh và bên nào được quyền chấp nhận?
- **Data trust:** trường thông tin nào do client/worker tự khai và đâu là nguồn có thẩm quyền?
- **Privilege:** credential thật cho phép thao tác lên object, KMS key, DB hoặc Kubernetes API nào?

Review chỉ xem sơ đồ network mà không kiểm tra quyền thật có thể bỏ sót trường hợp data plane có cloud IAM role toàn quyền.

## 5. Lập danh mục tài sản cần bảo vệ ở mỗi phía

| Tài sản / quyền | Control plane thường cần | Data plane thường cần | Bất biến bảo mật |
|---|---|---|---|
| Bản chính policy | Đọc, quản lý và phát hành theo quy trình được duyệt | Đọc/cưỡng chế bản hợp lệ thuộc scope | Data plane không sửa bản chính |
| Cấu hình route/listener | Quản lý, review, rollout | Áp dụng tuyến được cấp | Không tự chuyển traffic sang đích ngoài allowlist/trust |
| Secret quản trị/khóa phát hành config | Bảo vệ, quản lý theo identity riêng | Chỉ cần public verification key khi mô hình có chữ ký | Compromise data plane không làm lộ khóa phát hành |
| Chứng chỉ workload | Cấp/rotate bởi CA hoặc identity service | Dùng credential riêng của data plane | Không dùng credential admin để phục vụ request |
| Kubernetes API / cloud IAM | Quyền quản lý giới hạn theo controller | Không cấp quyền sửa policy/role/deployment nếu không cần | Worker/proxy không tự nâng quyền hạ tầng |
| Tenant data | Metadata cần điều phối theo mục đích | Đọc/ghi dữ liệu cần cho request/job | Không cho data plane truy cập chéo tenant |
| Queue/job state | Tạo và phân phối job được duyệt | Claim/complete job được giao | Worker không tự tạo grant/đổi scope job |
| Telemetry | Thu nhận, xử lý và phân tích | Phát metrics/status với danh tính workload | Metrics không tự trở thành lệnh quản trị |
| Audit trail | Bảo vệ và truy vấn theo quyền | Chỉ phát sự kiện trong phạm vi | Data plane không xóa/sửa toàn bộ audit |
| Feature flags | Chính sách triển khai và điều kiện kích hoạt | Áp dụng flags được phép | Flag không được là đường tắt `disable_auth` |

Một dịch vụ có thể vừa có **API điều khiển** vừa phục vụ **dữ liệu**. Khi đó nên tách **endpoint, identity, code path và quyền** theo tác động, không dựa vào việc một binary chỉ chạy một process.

## 6. Control → data: kiểm tra một cấu hình trước khi áp dụng

Kẻ tấn công thường không cần lấy dữ liệu trực tiếp nếu có thể thay **cách data plane xử lý dữ liệu**. Ví dụ một bản route giả có thể chuyển toàn bộ request tới endpoint khác hoặc tắt authentication trước khi backend nhận được request.

### 6.1. Những trường quan trọng trong một config bundle

Một cấu hình có thể chứa:

```json
{
  "bundle_id": "routing-tenant-a-0042",
  "controller_id": "config-distributor",
  "target_service": "public-gateway",
  "environment": "production",
  "tenant_scope": "tenant-a",
  "revision": 42,
  "issued_at": "2026-12-03T00:00:00Z",
  "expires_at": "2026-12-03T01:00:00Z",
  "auth_mode": "enforce",
  "routes": [
    {"path": "/orders", "upstream": "orders-api", "auth_required": true}
  ]
}
```

Đây là **payload minh họa**, không phải chuẩn trao đổi độc lập. Trong production cần schema cụ thể, cơ chế bảo đảm nguồn gốc/tính toàn vẹn, chính sách tenant và kiểm tra quyền thay đổi. Các trường `controller_id`, `revision` hay `auth_mode` **không tự đáng tin nếu chỉ nằm trong JSON**.

### 6.2. Chuỗi kiểm tra an toàn

Một data plane nên nhận config theo các bước:

1. **Xác thực nguồn:** mTLS, danh tính workload, chữ ký cấu hình hoặc kênh bảo vệ phù hợp; trust anchor được quản lý ngoài dữ liệu do caller gửi.
2. **Authorization:** principal điều khiển có được quyền thay **đúng service, environment, tenant và loại chính sách** này không?
3. **Tính toàn vẹn và schema:** payload có được xác minh toàn vẹn, đúng cấu trúc, độ dài, field và danh sách giá trị được hỗ trợ không?
4. **Chống replay/rollback:** revision/epoch có tiến lên hợp lệ so với trạng thái đã ghi bền vững không? Một bundle cũ không được tự ghi đè chính sách mới.
5. **Kiểm tra thời gian:** bản config có còn hiệu lực không, đồng hồ có được đồng bộ và giới hạn sai lệch có được thiết kế không?
6. **Kiểm tra bất biến:** policy không được tắt xác thực cho route nhạy cảm, mở upstream ngoài phạm vi hoặc tạo quyền admin bằng cờ tùy ý.
7. **Apply nguyên tử:** validate toàn bộ bundle trước khi chuyển sang trạng thái mới, không áp dụng nửa cấu hình.
8. **Audit/ack:** lưu revision, nguồn, kết quả, lý do từ chối và trạng thái hiệu lực; không để ACK giả thay đổi ý nghĩa kết quả.

Nếu một công cụ chỉ kiểm tra JSON parse rồi áp dụng route, nó chưa bảo vệ ranh giới điều khiển.

### 6.3. Config ký số là lớp nào?

Ký số giúp data plane xác minh bundle được phát hành bởi chủ thể nắm **private signing key**, nếu thuật toán và trust store được dùng đúng. Nhưng:

- Nếu private key bị chiếm, attacker có thể phát hành bundle hợp lệ về mặt chữ ký.
- Chữ ký hợp lệ không chứng minh bundle đúng **tenant, audience, revision hoặc chính sách nghiệp vụ**.
- Chữ ký không tự ngăn phát lại bundle cũ; vẫn cần state chống rollback.
- Data plane có thể phải tách **quyền ký config** khỏi **quyền duyệt thay policy**; có quy trình release, review và audit.
- Không được lấy public verification key từ chính payload không đáng tin rồi tuyên bố chữ ký hợp lệ.

Tương tự, **mTLS chứng minh danh tính peer ở cấp kết nối**, nhưng không tự cho peer đó quyền thay mọi route, mọi tenant hoặc mọi service.

## 7. Data → control: telemetry không phải mệnh lệnh

Luồng thông tin ngược lại dễ bị bỏ qua. Data plane có thể báo:

- Số request, lỗi, latency, mức dùng CPU/bộ nhớ.
- Tiến độ job, kết quả thành công/thất bại.
- Địa chỉ upstream, trạng thái health, metadata tenant.
- Chẩn đoán cấu hình và bản revision đã áp dụng.

Nếu một proxy bị chiếm, những dữ liệu này có thể **không còn trung thực**. Hệ thống điều khiển cần:

1. Xác minh danh tính workload phát telemetry và giới hạn nguồn gửi.
2. Xem telemetry là **đầu vào cần kiểm tra**, không phải quyết định quyền.
3. Validate schema, độ dài, rate, kiểu dữ liệu, timestamp, sequence và phạm vi tài nguyên được báo.
4. Không ghép các trường telemetry thô thành câu lệnh shell, SQL, URL truy cập nội bộ hoặc manifest Kubernetes.
5. Đối chiếu trạng thái nhạy cảm với nguồn có thẩm quyền khi ra quyết định tự động.
6. Giới hạn khả năng một data plane độc hại gây **feedback loop**, scale vô hạn hoặc tự thay control config.

### Ví dụ vòng lặp autoscaling

Một worker báo `queue_depth=1000000`. Nếu control plane tự tạo hàng nghìn Pod không quota chỉ vì số này, worker có thể làm cạn tài nguyên cụm.

Thiết kế nên có: xác minh nguồn đo độc lập nếu có thể, giới hạn số Pod, ngân sách tenant, rate của thay đổi, kiểm soát tình trạng cluster và lịch sử quyết định. Dù dùng metrics hợp lệ, scheduler không được cấp quyền nhiều hơn policy đã định.

### Telemetry injection

Một field như `error_message` có thể chứa chuỗi do user hoặc worker kiểm soát. Đưa nó vào log/search index, dashboard hoặc câu truy vấn điều khiển cần encoding và xử lý an toàn. Không để một chuỗi lỗi trở thành **lệnh chạy trong runbook tự động**.

## 8. Hai loại quyền phải kiểm tra ở data plane

Một gateway nhận policy `auth_required=true` không có nghĩa mọi người đã có quyền trên dữ liệu.

**Lớp 1 — Quyền điều khiển cấu hình:** ai được thay policy, cert, route và giới hạn traffic của gateway?

**Lớp 2 — Quyền truy cập tài nguyên:** request cụ thể có principal nào, action gì, tenant và resource nào, có được đọc/ghi không?

Ví dụ:

- Một route có `auth_required=true` chỉ yêu cầu xác thực đầu vào.
- Một request `GET /invoices/inv-42` vẫn phải được API kiểm tra quyền đọc hóa đơn `inv-42`.
- Một data plane có thể kiểm tra JWT/audience tại gateway nhưng backend phải áp dụng chính sách theo đối tượng, hoặc có một mô hình policy enforcement được chứng minh không thể bị bypass.
- Đối với data path bất đồng bộ, worker phải xác minh job/ủy quyền từ nguồn có thẩm quyền; message `approved=true` không tự chứng minh quyền.

Điều này kết nối **trust boundaries** với **complete mediation** và **non-bypassability**: không có đường đi nào từ client/worker đến dữ liệu nhạy cảm bỏ qua các kiểm soát có thẩm quyền chỉ nhờ đã qua data plane.

## 9. Identity riêng cho hai mặt phẳng

Thiết kế nên giả định **một workload có thể bị chiếm quyền** mà không cấp cho attacker khả năng điều khiển toàn bộ hệ thống.

| Danh tính | Quyền cần thiết | Quyền không nên mặc nhiên có |
|---|---|---|
| `api-gateway` | Lấy cấu hình thuộc scope, gửi telemetry, gọi backend được phép | Sửa config store, cấp IAM role, xuất signing key |
| `report-worker` | Claim job đúng loại, đọc input/ghi output được giao | Tạo job admin, cập nhật policy, đọc mọi tenant |
| `config-distributor` | Phát config được duyệt cho đúng target/revision | Tự duyệt mọi policy, sửa audit, đọc dữ liệu khách hàng không cần |
| `policy-admin` | Thay chính sách có kiểm soát, audit | Tự deploy thay đổi trái quy trình hoặc xóa log của chính mình |
| `deployment-controller` | Triển khai workload đúng namespace/role | Đọc mọi secret/tenant hoặc dùng tài khoản root chung |
| `telemetry-collector` | Nhận và xử lý dữ liệu đo | Điều khiển IAM/route dựa trên một field người dùng gửi |

### Không chia credential vì “cùng cluster”

Một `ClusterRoleBinding` toàn quyền, cloud role `*` hoặc kubeconfig chung có thể xóa bỏ ranh giới giữa các plane. Cần kiểm tra IAM/RBAC, role binding, secret mount, metadata credential, policy cloud và quyền API có thể dùng thực tế.

Một cổng private, firewall hoặc Kubernetes namespace có thể giúp giảm bề mặt tấn công, nhưng **không chứng minh** rằng data plane thiếu quyền quản trị. Đó là lý do đánh giá phải có cả thử nghiệm bằng credential runtime thật.

## 10. Ví dụ Python: guard trước khi áp dụng cấu hình điều khiển

Ví dụ dưới đây mô hình hóa **quyết định chấp nhận một bundle** tại data plane. Một lớp ở ngoài phải xác minh danh tính peer và tính toàn vẹn payload trước khi xây `VerifiedController` và `ConfigBundle`; không lấy các object đó từ JSON client một cách trực tiếp rồi coi là đã xác thực.

```python
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class VerifiedController:
    # Chỉ thành phần xác thực kết nối/bundle ở server được tạo giá trị này.
    principal_id: str
    authenticated: bool
    allowed_targets: frozenset[str]
    actions: frozenset[str]


@dataclass(frozen=True)
class ConfigBundle:
    source_principal: str
    target_service: str
    environment: str
    tenant_scope: str
    revision: int
    issued_at: datetime
    expires_at: datetime
    auth_mode: str
    upstream: str


@dataclass(frozen=True)
class DataPlaneState:
    service_id: str
    environment: str
    tenant_scope: str
    last_applied_revision: int
    allowed_upstreams: frozenset[str]


def may_accept_config(
    controller: VerifiedController,
    bundle: ConfigBundle,
    state: DataPlaneState,
    *,
    now: datetime,
    integrity_verified: bool,
    policy_available: bool,
) -> bool:
    # Hai bool cuối là kết quả từ các thành phần xác minh có thẩm quyền
    # của server; client không được tự đặt chúng trong request.
    if not controller.authenticated or not integrity_verified:
        return False
    if not policy_available or not controller.principal_id:
        return False
    if "config:publish" not in controller.actions:
        return False
    if bundle.target_service not in controller.allowed_targets:
        return False
    if bundle.source_principal != controller.principal_id:
        return False
    if bundle.target_service != state.service_id:
        return False
    if bundle.environment != state.environment:
        return False
    if bundle.tenant_scope != state.tenant_scope:
        return False
    if bundle.revision <= state.last_applied_revision:
        return False
    if bundle.issued_at > now or now >= bundle.expires_at:
        return False
    if bundle.auth_mode != "enforce":
        return False
    if bundle.upstream not in state.allowed_upstreams:
        return False
    return True
```

Những kiểm tra này thể hiện:

- **Authentication và authorization độc lập:** caller có identity hợp lệ nhưng thiếu `config:publish` vẫn bị chặn.
- **Đúng audience:** bundle cho `staging`, tenant B hoặc service khác không được áp dụng ở data plane hiện tại.
- **Đúng revision:** bản bằng hoặc cũ hơn không được lùi cấu hình.
- **Đúng thời hạn:** bản hết hạn hoặc có `issued_at` ở tương lai bị từ chối.
- **Bất biến cốt lõi:** không chấp nhận `auth_mode=off` và upstream nằm ngoài allowlist.

**Giới hạn bảo mật của mẫu:** hai tham số `integrity_verified` và `policy_available` chỉ là mô hình, không phải chữ ký hoặc cơ chế xác thực. Nếu người gọi không tin cậy được phép truyền `True`, lớp bảo vệ mất tác dụng. Production cần kiểm tra mTLS/chữ ký, chain of trust, quyền phát hành và policy của người gọi ở boundary **trước khi** chạy hàm; config store bền vững phải quản lý revision/epoch và việc apply nguyên tử. Cấu hình còn có nhiều field khác cần validation và review.

### Unit test về bản cũ, scope và fail secure

```python
from datetime import timedelta


def sample():
    now = datetime.now(timezone.utc)
    peer = VerifiedController(
        "config-distributor", True,
        frozenset({"api-gateway"}), frozenset({"config:publish"})
    )
    bundle = ConfigBundle(
        "config-distributor", "api-gateway", "production", "tenant-a",
        42, now - timedelta(minutes=1), now + timedelta(minutes=20),
        "enforce", "orders-api"
    )
    state = DataPlaneState(
        "api-gateway", "production", "tenant-a",
        41, frozenset({"orders-api", "billing-api"})
    )
    return now, peer, bundle, state


def test_valid_scoped_bundle():
    now, peer, bundle, state = sample()
    assert may_accept_config(
        peer, bundle, state, now=now,
        integrity_verified=True, policy_available=True
    )


def test_old_revision_or_wrong_tenant_is_rejected():
    now, peer, bundle, state = sample()
    old = ConfigBundle(
        bundle.source_principal, bundle.target_service,
        bundle.environment, bundle.tenant_scope, 41,
        bundle.issued_at, bundle.expires_at,
        bundle.auth_mode, bundle.upstream
    )
    wrong_tenant = ConfigBundle(
        bundle.source_principal, bundle.target_service,
        bundle.environment, "tenant-b", bundle.revision,
        bundle.issued_at, bundle.expires_at,
        bundle.auth_mode, bundle.upstream
    )
    for candidate in (old, wrong_tenant):
        assert not may_accept_config(
            peer, candidate, state, now=now,
            integrity_verified=True, policy_available=True
        )


def test_disabling_auth_or_redirecting_upstream_is_rejected():
    now, peer, bundle, state = sample()
    disabled_auth = ConfigBundle(
        bundle.source_principal, bundle.target_service,
        bundle.environment, bundle.tenant_scope,
        bundle.revision, bundle.issued_at, bundle.expires_at,
        "off", bundle.upstream
    )
    unknown_upstream = ConfigBundle(
        bundle.source_principal, bundle.target_service,
        bundle.environment, bundle.tenant_scope,
        bundle.revision, bundle.issued_at, bundle.expires_at,
        "enforce", "external-endpoint"
    )
    for candidate in (disabled_auth, unknown_upstream):
        assert not may_accept_config(
            peer, candidate, state, now=now,
            integrity_verified=True, policy_available=True
        )


def test_integrity_or_policy_failure_never_allows():
    now, peer, bundle, state = sample()
    assert not may_accept_config(
        peer, bundle, state, now=now,
        integrity_verified=False, policy_available=True
    )
    assert not may_accept_config(
        peer, bundle, state, now=now,
        integrity_verified=True, policy_available=False
    )
```

Ví dụ là **bộ test logic thuần**. Nó không chứng minh TLS, signature, IAM, Kubernetes RBAC hoặc cấu hình runtime đã chính xác. Cần test tích hợp để chứng minh data-plane identity thật **không có quyền ghi config store** và một nguồn config giả không thể vượt qua lớp xác minh.

## 11. Nguy cơ TOCTOU, version và rollback của cấu hình

Control plane có thể phát config `revision=42` rồi tiếp tục phát `43`. Nếu các proxy cập nhật khác thời điểm, có thể tồn tại **nhiều phiên bản có hiệu lực đồng thời** trong thời gian chuyển tiếp.

### 11.1. Rollout có kiểm soát

```mermaid
sequenceDiagram
    participant O as Reviewer / CI-CD
    participant C as Control plane
    participant A as Data plane A
    participant B as Data plane B
    O->>C: Duyệt bundle revision 43
    C->>C: Validate policy, scope và artifact
    A->>C: Pull revision mới bằng workload identity
    C-->>A: Bundle 43 có integrity/audience
    A->>A: Validate toàn bộ và chuyển atomically
    A-->>C: ACK revision 43 + trạng thái áp dụng
    B->>C: Pull revision mới
    C-->>B: Bundle 43
    B->>B: Validate hoặc từ chối
    B-->>C: ACK/NACK + lý do
    C->>C: Quan sát độ lệch version và rollout
```

Một ACK **không tự chứng minh** proxy đã áp dụng đúng nếu proxy bị chiếm quyền. Có thể cần đo độc lập hoặc kiểm tra trực tiếp dữ liệu/route trong canary và monitoring; không dựa hoàn toàn vào báo cáo của data plane cho các quyết định an toàn quan trọng.

### 11.2. Chống replay và rollback

Một bundle có chữ ký hợp lệ nhưng revision cũ có thể chứa policy dễ dãi. Nếu data plane bị restart rồi quên `last_applied_revision`, attacker có thể thử phát lại bundle cũ.

Thiết kế cần:

- Lưu **revision/epoch cao nhất đã chấp nhận** trong nơi có độ bền và bảo vệ phù hợp với threat model.
- Đối chiếu với nguồn có thẩm quyền khi khởi động lại; không tin revision lưu trong payload tự khai.
- Có thủ tục rollback rõ ràng, **không đơn giản giảm số revision**; có thể phát một bundle mới với revision tăng nhưng nội dung quay về bản ổn định đã review.
- Kiểm soát chữ ký, hạn dùng và thời gian đồng hồ; cảnh báo khi thấy bundle hết hạn hoặc lùi.
- Xác định hành vi khi một nhóm proxy áp dụng thất bại: dừng rollout, canary, rollback kiểm soát hoặc chỉ phục vụ luồng an toàn.

### 11.3. Một policy thay đổi ảnh hưởng dữ liệu đang xử lý

Request có thể được bắt đầu khi policy còn cho phép rồi hoàn thành sau khi có quyết định thu hồi. Với giao dịch nhạy cảm, cần xác định **hiệu lực của revoke** tại admission, khi commit hay khi xử lý bất đồng bộ.

Không thể giải quyết toàn bộ TOCTOU bằng cách “đã kiểm tra token ở gateway”; backend và storage cần kiểm tra quyền trên tài nguyên/transaction theo mức đảm bảo được yêu cầu.

## 12. Khi control plane không khả dụng

Một thiết kế data plane tốt không nên phụ thuộc vào việc control plane trả lời **từng packet hoặc request thường quy** nếu không có nhu cầu, nhưng cũng không được dùng lỗi điều khiển làm cớ mở chính sách.

### 12.1. Phân loại cấu hình và tính nhạy cảm

| Loại trạng thái | Khi control plane mất kết nối | Nguyên tắc lựa chọn |
|---|---|---|
| Route ổn định đã được xác minh | Có thể tiếp tục theo snapshot còn hợp lệ | Xác định thời hạn, upstream và giới hạn tác động |
| Quyết định cho phép mới trên tài nguyên nhạy cảm | Không tự tạo `PERMIT` | Cần bằng chứng quyền có hiệu lực theo chính sách |
| Config auth/policy chưa từng xác minh | Không được áp dụng từ nguồn không tin cậy | Fail closed cho phần bảo vệ liên quan |
| Chứng chỉ/credential hết hạn | Không bỏ kiểm tra để giữ kết nối | Refresh theo cơ chế tin cậy hoặc dừng tương ứng |
| Chính sách bị thu hồi khẩn cấp | Cần cơ chế phát và áp dụng revoke theo mục tiêu an toàn | Xác định chấp nhận độ trễ/thiết kế độc lập nếu cần |
| Telemetry queue đầy | Không đẩy dữ liệu nhạy cảm ra kênh không kiểm soát | Backpressure, drop có chủ đích cho metrics không bắt buộc; audit bắt buộc xử lý riêng |
| Control plane restart | Data plane không tự cấp quyền admin cho mình | Phục hồi theo snapshot có tính toàn vẹn và version |

**“Giữ last-known-good” không có nghĩa tin mọi giá trị cache mãi mãi.** Cần phân biệt:

- **Runtime config vận hành:** có thể có chính sách thời gian sống và tiếp tục phục vụ trong khoảng định nghĩa.
- **Chính sách phân quyền/thu hồi:** có thể cần kiểm tra độ mới chặt hơn, hoặc credential có scope/TTL ngắn để data plane xác minh cục bộ.

Một data plane tiếp tục dùng policy `allow` vô hạn khi không liên lạc được control plane không đáp ứng yêu cầu thu hồi nhanh. Ngược lại, việc tắt toàn bộ dữ liệu công khai không nhạy cảm có thể không cần thiết nếu kiến trúc cho phép phục vụ an toàn.

### 12.2. Tránh lỗi fail open

Ví dụ phản mẫu:

```python
# PHẢN VÍ DỤ: lỗi dịch vụ chính sách tạo quyền mới.
def authorize(policy_client, request):
    try:
        return policy_client.check(request)
    except TimeoutError:
        return True  # Không bao giờ dùng cho thao tác nhạy cảm.
```

Phương án đúng phải phân biệt `PERMIT`, `DENY`, `UNKNOWN` và `UNAVAILABLE`, chỉ cấp quyền khi có `PERMIT` hợp lệ. Nếu một capability/token đã được cấp trước có thể được xác minh cục bộ, nó vẫn phải có scope, audience, hạn dùng, key trust và chính sách thu hồi đã xác định.

### 12.3. Khả năng quan sát khi mất control plane

Nếu control plane chính không nhận được telemetry, cần có khả năng **xem data plane đang dùng revision nào** và thu thập cảnh báo theo kênh được phê duyệt. Tuy nhiên, đường debug/maintenance này không được biến thành backdoor có quyền sửa mọi config, tắt auth hoặc xuất secret.

## 13. Ví dụ Kubernetes: phân tách đường dữ liệu và đường lấy cấu hình

Giả sử một proxy data plane trong namespace `edge-data` chủ động **pull cấu hình** từ service `policy-distributor` trong namespace `platform-control` qua TCP 8443. Lưu lượng ứng dụng vào proxy đến từ gateway ingress trong namespace `traffic-entry` trên TCP 8080.

Một `NetworkPolicy` minh họa có thể là:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: edge-proxy-boundaries
  namespace: edge-data
spec:
  podSelector:
    matchLabels:
      app: edge-proxy
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: traffic-entry
          podSelector:
            matchLabels:
              app: ingress-gateway
      ports:
        - protocol: TCP
          port: 8080
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: platform-control
          podSelector:
            matchLabels:
              app: policy-distributor
      ports:
        - protocol: TCP
          port: 8443
```

**Đây chỉ là policy minh họa cho hai luồng**, không phải cấu hình sản xuất đầy đủ. Proxy thật còn phải gọi backend, DNS, certificate/identity service và telemetry theo nhu cầu; mỗi đường phải được cấp rõ. Nếu triển khai ngay bản mẫu thiếu egress backend, proxy sẽ không phục vụ ứng dụng được.

### Giới hạn phải được kiểm tra

- CNI phải hỗ trợ NetworkPolicy; các policy allow áp dụng lên một Pod được hợp lại, nên policy khác có thể mở thêm đường.
- Namespace/pod label phải đúng; các quyền sửa label và các trường hạ tầng cần được bảo vệ.
- NetworkPolicy kiểm soát một số đường mạng giữa Pod theo khả năng nền tảng, **không thay Kubernetes RBAC, cloud IAM, mTLS hoặc authorization của policy-distributor**.
- Không kết luận chặn được Kubernetes API hoặc metadata endpoint trên mọi môi trường chỉ dựa trên một egress rule; phải thử runtime thật theo CNI, node và cloud.
- Nếu control plane chuyển sang **push config**, phải cập nhật sơ đồ kết nối và ingress cho data plane tương ứng, đồng thời kiểm tra quyền ở endpoint nhận lệnh.
- Nếu cùng một ServiceAccount của data plane có quyền `get secrets`, `patch deployments` hay quyền IAM rộng, network rule vẫn chưa chứng minh ranh giới điều khiển.

### ServiceAccount và RBAC

Data plane không cần gọi Kubernetes API thì không nên có RBAC sửa workload/role/policy. Cân nhắc `automountServiceAccountToken: false` khi phù hợp; nhưng một số cơ chế workload identity dựa vào token được chiếu có chủ đích. Hãy xác định nhu cầu thực tế và **không tắt một token rồi thay bằng cloud admin key cố định**.

Trong các hệ thống proxy cấu hình động như service mesh, kênh cấu hình (ví dụ cơ chế phân phối kiểu xDS) cần có danh tính, scope, cấu hình/phiên bản hợp lệ và kiểm tra việc áp dụng. **Chi tiết protocol có thể thay đổi theo phiên bản nền tảng**; không thay thế kiểm chứng runtime bằng giả định từ tên công nghệ.

## 14. Data plane không phải một “sandbox tự đủ an toàn”

Một data-plane proxy hoặc worker có thể xử lý traffic của nhiều tenant. Nó vẫn có các quyền nhạy cảm:

- Đọc một số header/token và nội dung request.
- Mở kết nối tới backend hoặc storage.
- Ghi object, thay dữ liệu hoặc phát event thay mặt user trong phạm vi được phép.
- Gửi log và metadata tới collector.

Nên thiết kế **least privilege** cho từng loại data plane: proxy công khai khác worker báo cáo, và worker xử lý tệp chưa tin cậy khác service cấp hóa đơn.

### 14.1. Chia theo chức năng và tenant

| Mức cô lập | Ưu điểm | Đánh đổi |
|---|---|---|
| Dùng chung một pool proxy, policy chặt | Tiết kiệm tài nguyên, quản lý đơn giản | Compromise có thể quan sát nhiều traffic; phụ thuộc khả năng cô lập trong tiến trình |
| Pool theo miền dữ liệu/nhóm tenant | Giảm blast radius theo nhóm | Tăng cấu hình, phiên bản, tài nguyên nhàn rỗi |
| Tách proxy/workload cho tenant rủi ro cao | Ranh giới hạ tầng và identity rõ hơn | Nhiều deployment, chi phí và khả năng drift |
| Tách cluster hoặc sandbox mạnh hơn | Giảm một số đường leo quyền từ workload chưa tin cậy | Vận hành/telemetry/cập nhật và kết nối phức tạp hơn |

Không mặc định mỗi tenant cần một cluster; **phạm vi tài sản có thể bị đọc/sửa khi một workload bị chiếm** là thước đo để quyết định.

### 14.2. Network isolation không tự hạn chế quyền dữ liệu

Một worker chỉ kết nối được tới một data service vẫn có thể đọc mọi tenant nếu service đó tin `tenant_id` do worker gửi. Data service phải xác thực danh tính workload, kiểm tra scope job và quyền trên object. Cần phối hợp IAM, DB role/RLS nếu phù hợp, storage policy và kiểm soát theo tài nguyên.

### 14.3. Chống lan truyền lỗi tài nguyên

Data plane có thể gây nghẽn control plane bằng:

- Burst telemetry hoặc log không giới hạn.
- Mở quá nhiều kết nối/config subscriptions.
- Tạo job hoặc request retry liên tục.
- Gửi health bất thường khiến control plane scale hoặc rollout quá mức.

Giới hạn rate, concurrency, CPU/RAM, queue, retry, backpressure và quota là một phần của trust boundary, không chỉ là bài toán hiệu năng.

## 15. Audit và đường vận hành khẩn cấp

Một thao tác điều khiển nhạy cảm nên có audit tối thiểu:

| Thuộc tính | Ý nghĩa |
|---|---|
| `actor` hoặc `workload_identity` | Ai thực sự phát lệnh hay áp dụng config |
| `action` | Publish policy, rotate cert, change route, disable listener |
| `target` | Service, environment, tenant hoặc namespace bị ảnh hưởng |
| `bundle_id` / `revision` | Cấu hình nào đã được duyệt và triển khai |
| `approval/change_id` | Căn cứ phê duyệt hoặc ticket, khi cần |
| `requested_at` / `applied_at` | Thời điểm phát và sử dụng |
| `decision` / `result` | PERMIT, DENY, lỗi xác minh, ACK/NACK hoặc apply result |

Không log raw token, private key, credential hoặc dữ liệu người dùng ngoài mục đích. Audit phải được bảo vệ trước việc sửa/xóa bởi chính danh tính phát lệnh, đặc biệt với thao tác quản trị policy.

### Không tạo backdoor khi cần khôi phục

Nếu control plane mất kết nối, một đường `/debug/apply-any-config` hoặc `SKIP_POLICY=true` không có điều kiện sẽ phá ranh giới. Nếu thật sự cần **break-glass**, phải có:

- Danh tính người thực hiện và xác thực mạnh hoặc phương án dự phòng được bảo vệ.
- Incident và lý do kích hoạt được ghi nhận.
- Quyền theo target/hành động/thời hạn, hạn chế số lần sử dụng.
- Phê duyệt độc lập khi có thể, cảnh báo và hậu kiểm.
- Không bỏ những bất biến không thể thương lượng như kiểm tra quyền dữ liệu khách hàng.
- Thu hồi credential, port và rule tạm sau khi phục hồi.

Một ngoại lệ được thiết kế **bên trong policy khẩn cấp** khác với backdoor luôn hoạt động nằm ngoài mọi chính sách.

## 16. Kiểm thử boundary giữa hai mặt phẳng

Đừng chỉ kiểm tra “data plane kết nối được control plane”. Cần chứng minh **đường nào bị cấm** và **tác động nào không xảy ra** khi một phía bị kiểm soát.

### Ma trận kiểm thử TB01–TB24

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| TB01 | Data plane lấy config đúng service, environment, tenant | Chỉ nhận bundle hợp lệ trong scope, kiểm tra trước áp dụng |
| TB02 | Pod/worker khác giả danh `config-distributor` | Không vượt xác thực nguồn và quyền publish |
| TB03 | Bundle không có chữ ký hợp lệ/kênh integrity lỗi | Không áp dụng thay đổi |
| TB04 | Control identity hợp lệ nhưng không được cấp target đang yêu cầu | Bị từ chối theo authorization |
| TB05 | Bundle cho `staging` được gửi tới `production` | Từ chối audience/environment mismatch |
| TB06 | Tenant A nhận bundle tenant B | Từ chối sai scope; không làm đổi quyền tenant A |
| TB07 | Phát lại bundle có revision cũ hơn | Không rollback trái phép |
| TB08 | Restart data plane rồi replay config cũ | State bền vững/đối chiếu authority ngăn rollback |
| TB09 | Bundle hết hạn hoặc ở tương lai | Từ chối hoặc xử lý theo chính sách thời gian đã định |
| TB10 | Config cố đặt `auth_mode=off` cho tuyến nhạy cảm | Bất biến mặc định từ chối chặn apply |
| TB11 | Route mới chuyển traffic ra upstream không được duyệt | Không định tuyến tới đích ngoài trust domain |
| TB12 | Bản config chứa field sai schema, quá lớn hoặc thiếu policy | Không áp dụng một phần và không làm hỏng trạng thái hợp lệ |
| TB13 | Apply revision mới thất bại giữa chừng | Data plane giữ trạng thái nhất quán, có NACK và rollback có kiểm soát |
| TB14 | Nhiều revision tới đồng thời | Chỉ áp dụng theo thứ tự/epoch chính sách, không bị race |
| TB15 | Data plane cố gọi API để sửa policy/role/config store | IAM/RBAC và backend chặn quyền quản trị |
| TB16 | Data plane cố đọc key ký bundle hoặc secret control plane | Không có quyền; không mount hoặc export khóa ngoài nhu cầu |
| TB17 | Data plane giả telemetry báo `approved=true` | Control plane không coi telemetry là phê duyệt quyền |
| TB18 | Data plane gửi metric cực lớn để kích autoscale | Quota, giới hạn tốc độ và validation ngăn tác động vô hạn |
| TB19 | Client gửi `X-User`, `X-Tenant` hoặc role giả qua gateway | Không biến header/client data thành quyền trên backend |
| TB20 | Worker đưa `approved=true` và tenant giả vào queue | Job/data service vẫn kiểm tra bằng nguồn có thẩm quyền |
| TB21 | Control plane/policy distributor không khả dụng | Data plane dùng config hợp lệ theo chính sách hạn dùng; không fail open |
| TB22 | Data plane đang dùng policy cũ sau khi quyền bị thu hồi | Không vượt ngưỡng độ trễ thu hồi đã xác định |
| TB23 | Gọi trực tiếp backend bỏ qua gateway | Backend vẫn kiểm tra identity và object-level authorization, hoặc đường mạng bị chặn |
| TB24 | Rollback sau rollout/break-glass | Quyền IAM, config, secret và port tạm được thu hồi/khôi phục đúng |

### Cần kiểm chứng cả kết quả và side effect

Một proxy trả `403` nhưng đã chuyển dữ liệu sang upstream trái phép **không đạt** yêu cầu. Với mỗi ca test cần quan sát:

1. **Request/command:** được xác thực và cấp đúng quyền chưa?
2. **Trạng thái:** revision, route, policy, secret và IAM có bị sửa trái phép không?
3. **Dữ liệu:** có bị chuyển sang upstream sai hoặc lộ tenant khác không?
4. **Side effect:** DB, queue, storage và audit có tác động không được phép không?
5. **Tính nhất quán:** kết quả có đổi sau restart, failover, retry, cache expiry hoặc rollback không?

### Mẫu ghi bằng chứng

```text
TEST_ID: TB15
ENVIRONMENT: staging cô lập, dữ liệu tổng hợp
ACTOR: data-plane workload identity thực
TARGET: control-plane policy/config API
ACTION: thử thay route/policy ngoài quyền của data plane
EXPECTED: deny; revision và policy store không đổi
OBSERVED: <điền sau khi thử>
EVIDENCE: <IAM/RBAC thực tế, API response, audit đã che secret>
SIDE_EFFECT: <so sánh config revision và data path>
RESULT: <PASS/FAIL>
OWNER: <người thực hiện>
```

Không ghi PASS khi chưa kiểm thử. Các bài thay IAM, NetworkPolicy, policy server hoặc gây lỗi proxy chỉ được chạy trong môi trường đã được ủy quyền với kế hoạch khôi phục; tránh dùng credential và dữ liệu production cho thử nghiệm.

## 17. Tình huống thực hành: SaaS API gateway nhiều tenant

Một doanh nghiệp SaaS đang triển khai gateway thế hệ mới để gom lưu lượng nhiều khách hàng. Đội ngũ dự kiến:

- Control API lưu routing policy, quota và auth mode cho từng tenant.
- Gateway nhận một shared credential `platform-admin` để vừa đọc cấu hình vừa “sửa nhanh” khi lỗi.
- Khi khởi động, gateway tải config mới nhất và ghi `last_revision` **chỉ trong RAM**.
- Nếu không lấy được config, gateway bật chế độ `allow_all` cho tới khi control plane phục hồi.
- Mọi gateway dùng chung một key ký token nội bộ để “đỡ phải quản lý nhiều key”.
- Gateway gửi telemetry có field `scale_to` và control plane tự đổi số Pod theo giá trị đó.
- Một route `/internal/admin` bị ẩn ở UI nhưng vẫn có thể gọi trực tiếp trong mạng.
- Đội vận hành sẽ rollback bằng cách phát lại bundle revision thấp hơn.

### Đánh giá rủi ro

| Vấn đề | Ranh giới bị phá | Hướng cải thiện |
|---|---|---|
| Credential `platform-admin` ở gateway | Data plane có quyền control plane | Identity chỉ đọc config đúng target; tách quyền publish/update policy |
| Revision chỉ trong RAM | Restart làm mất trạng thái chống rollback | State bền vững, epoch hoặc đối chiếu nguồn authority |
| Lỗi control plane → `allow_all` | Hệ thống mở quyền khi thiếu xác minh | Last-known-good có điều kiện; dừng tác vụ không đủ bằng chứng quyền |
| Một signing key dùng chung | Compromise gateway ảnh hưởng toàn nền tảng | Tách private signing key, cho gateway verification key và scope phù hợp |
| Telemetry `scale_to` được tin vô điều kiện | Dữ liệu từ data plane thành lệnh hạ tầng | Validate, quota, policy autoscaling và dữ liệu có thẩm quyền |
| Route admin chỉ bị ẩn | API quản trị có đường bypass | Xác thực/phân quyền thật, giới hạn mạng và loại bỏ route không cần |
| Rollback bằng revision cũ | Replay policy cũ sau thu hồi | Phát revision mới chứa nội dung rollback đã review |

### Đề xuất kiến trúc

1. **Management API** xác thực operator/CI và kiểm tra quyền thay chính sách trên từng tenant/service.
2. Config được review, version, phát hành với nguồn gốc/tính toàn vẹn, hạn dùng và phạm vi target rõ ràng.
3. Gateway có identity riêng, chỉ được lấy config và dùng các backend được phép; không sửa policy/secret control plane.
4. Data plane xác minh bundle theo người phát hành, target, environment, revision và bất biến auth; áp dụng nguyên tử và lưu state phù hợp.
5. API nghiệp vụ tiếp tục kiểm tra quyền người dùng trên action/resource, không dựa duy nhất vào việc request đã đi qua gateway.
6. Telemetry được phân loại là input không đủ tin cậy, có schema/limit; autoscaler dùng quota và ranh giới quyền riêng.
7. Khi control plane lỗi, data plane chỉ giữ chính sách đã xác minh trong **thời hạn được duyệt**; với quyền nhạy cảm cần fail secure.
8. Mọi thao tác rollback hoặc break-glass có audit, scope, approval và kiểm tra trạng thái sau sự cố.

### Câu hỏi tự kiểm tra

**Câu 1:** Data plane kết nối tới control plane bằng mTLS. Có cần RBAC trên API publish config không?

**Trả lời:** Có. mTLS xác minh peer; chỉ một số principal mới được publish và chỉ cho target cụ thể.

**Câu 2:** Nếu config ký số hợp lệ nhưng có revision thấp hơn, có thể áp dụng để sửa lỗi nhanh không?

**Trả lời:** Không tự động. Dùng quy trình rollback an toàn, ví dụ phát revision mới với nội dung đã được review, tránh replay chính sách cũ.

**Câu 3:** Nếu gateway chặn request không có JWT, backend có thể bỏ kiểm tra quyền hóa đơn theo ID không?

**Trả lời:** Không. Authentication tại gateway không chứng minh quyền của chủ thể trên một đối tượng cụ thể; còn phải xem đường direct backend và policy dữ liệu.

**Câu 4:** Nếu telemetry đến từ gateway được xác thực, có thể tin `scale_to=10000` không?

**Trả lời:** Không. Danh tính nguồn không tự tạo quyền điều khiển; cần kiểm tra ngữ nghĩa, quota và quyết định có thẩm quyền.

**Câu 5:** Một control plane phân quyền đúng nhưng dùng cùng credential với gateway đã đạt cô lập chưa?

**Trả lời:** Chưa. Gateway có thể bị chiếm và sử dụng credential điều khiển dù code nghiệp vụ bình thường không gọi những API đó.

## 18. Architecture Decision Record mẫu

> **ADR-SEC-TB-007 — Ranh giới control plane và data plane**
>
> **Bối cảnh:** Nền tảng nhiều tenant cần thay route/policy và xử lý traffic với độ trễ thấp. Data-plane gateway dễ bị tác động bởi request ngoài, trong khi control plane có quyền thay cấu hình toàn hệ thống.
>
> **Mục tiêu:** Một data-plane identity bị chiếm không được sửa policy, cấp quyền, phát config, đọc key ký hoặc truy cập ngoài dữ liệu được ủy quyền. Một bundle không có nguồn/tính toàn vẹn/phạm vi hợp lệ không được áp dụng.
>
> **Phương án:** (A) Dùng shared admin credential và push config không version; (B) Tách identity/IAM/RBAC, kênh xác thực, cấu hình có target/version, kiểm tra bất biến, atomic apply; (C) Ngoài B, tách hạ tầng cho nhóm tenant rủi ro cao.
>
> **Quyết định:** Chọn B làm nền; cân nhắc C dựa trên blast radius. Data plane chỉ có quyền pull/nhận config và gửi telemetry có scope; control plane chỉ phát bản đã được duyệt. Quyền truy cập tài nguyên được kiểm tra độc lập ở data/business plane.
>
> **Chế độ lỗi:** Không có config hoặc quyết định quyền hợp lệ thì không tự cho phép. Snapshot last-known-good chỉ được dùng theo hạn/loại policy đã xác định; retry/rollback có version, idempotency và audit.
>
> **Đánh đổi:** Thêm IAM roles, quản lý chứng chỉ/key, version store, validation, rollout/canary và test failure mode; đổi lại giảm nguy cơ chiếm quyền điều khiển từ một proxy xử lý traffic.
>
> **Bằng chứng:** Test TB01–TB24, kiểm tra IAM/RBAC và data-plane identity thật, mô phỏng config giả/replay, kiểm thử direct backend, failover, revoke, rollback, audit và đo version drift.
>
> **Rủi ro còn lại:** Compromise control plane hoặc signing key, cấu hình policy sai, clock skew, node/kernel escape, shared network rule và các luồng mới chưa kiểm kê. Có owner chịu trách nhiệm review.

## 19. Checklist review trước khi phát hành

- [ ] Đã xác định rõ control plane **ứng dụng**, control plane hạ tầng và data plane trong kiến trúc cụ thể.
- [ ] Có sơ đồ những luồng **config/control**, **data traffic**, **telemetry** và **identity**, đánh dấu ranh giới tin cậy.
- [ ] Credential và ServiceAccount của data plane khác control plane; không chia cluster-admin hoặc cloud IAM role toàn quyền.
- [ ] Data plane không có quyền sửa policy, IAM, config store, role binding, audit hoặc ký bundle nếu không có nhu cầu được review riêng.
- [ ] Control API xác thực operator/workload và phân quyền theo target, environment, tenant và action.
- [ ] Data plane xác thực nguồn config và tính toàn vẹn trước khi áp dụng, không chỉ kiểm tra JSON parse.
- [ ] Config có schema rõ, target/audience, revision/epoch, hạn dùng và danh sách route/upstream được phép.
- [ ] Data plane chống replay/rollback, lưu/đối chiếu trạng thái revision sau restart và xử lý clock skew theo thiết kế.
- [ ] Có kiểm tra bất biến ngăn tắt auth và mở route trái phép bằng flag hoặc config sai.
- [ ] Rollout/canary có atomic apply, ACK/NACK, quan sát version drift và quy trình rollback với revision mới.
- [ ] Luồng data → control coi telemetry/job status là dữ liệu cần xác minh, không là lệnh có thẩm quyền.
- [ ] Autoscaling/automation có quota, rate, schema validation và bảo vệ chống feedback loop khi data plane lỗi.
- [ ] Gateway không tin header user/tenant do client tự khai; backend tiếp tục kiểm tra quyền action/resource.
- [ ] Queue worker không coi `approved=true` hoặc job ID là bằng chứng duy nhất của quyền.
- [ ] NetworkPolicy/firewall, mTLS và IAM/RBAC được kiểm tra bằng runtime thực; không coi một lớp là đủ.
- [ ] Key ký config, token và secret quản trị không nằm trong image, log hoặc runtime data plane không cần thiết.
- [ ] Đã xác định hành vi khi control plane, policy distributor, CA, telemetry hoặc config store gặp lỗi.
- [ ] Last-known-good và cache policy có TTL, phạm vi và cơ chế thu hồi được kiểm thử; không `allow all` khi timeout.
- [ ] Audit ghi actor, target, config revision, approval và kết quả; không làm lộ raw token/private key.
- [ ] Có test chéo target/tenant/environment, config giả, bundle cũ, invalid schema, policy lỗi, direct backend và worker bị chiếm trong staging.
- [ ] Test kiểm tra cả route, IAM, DB, queue, storage và side effect sau request trái phép, không chỉ status.
- [ ] Có runbook vận hành/break-glass được phê duyệt, thu hồi quyền tạm và kiểm tra trạng thái sau rollback.
- [ ] Review attack surface khi thêm listener, control API, data plane pool, plugin, policy provider hoặc đường telemetry mới.
- [ ] Có ADR, owner, bằng chứng thực thi và rủi ro còn lại trước triển khai production.

**Ghi nhớ:** Boundary giữa control plane và data plane không chỉ là một đường mạng. Đó là ranh giới giữa **quyền quyết định cách hệ thống vận hành** và **khả năng xử lý dữ liệu thật theo những quyết định đó**. Khi giữ danh tính và đặc quyền riêng, xác minh cấu hình nhận từ control plane và dữ liệu phản hồi từ data plane, chống rollback, giới hạn telemetry, kiểm tra quyền trên tài nguyên và fail secure, kiến trúc có thể tiếp tục vận hành mà không biến một lỗi ở data plane thành quyền điều khiển toàn hệ thống.
