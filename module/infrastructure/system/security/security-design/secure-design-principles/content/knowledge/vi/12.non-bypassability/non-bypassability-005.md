# Bảo vệ admin path và maintenance path

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **admin path** (đường quản trị) và **maintenance path** (đường bảo trì), xác định những thao tác và tài nguyên mà chúng có thể ảnh hưởng.
2. Giải thích vì sao một đường vận hành “chỉ dành cho nội bộ” vẫn phải tuân thủ **non-bypassability**: không được đi vòng qua các ràng buộc bảo mật bắt buộc.
3. Vẽ ranh giới tin cậy từ người vận hành, máy quản trị, API, pipeline, script, worker đến database, IAM và hệ thống audit.
4. Thiết kế cơ chế xác thực mạnh, phân quyền đúng hành động/tài nguyên, cấp quyền tạm thời, phân tách trách nhiệm và kiểm soát kênh truy cập.
5. Bảo vệ tác vụ bảo trì khi gặp lỗi, chạy đồng thời, retry, rollback, thay đổi trạng thái hay khi dịch vụ chính sách không khả dụng.
6. Lập ma trận kiểm thử và bằng chứng chứng minh đường quản trị/bảo trì không mở rộng bề mặt tấn công ngoài nhu cầu.

## 1. Vì sao admin path và maintenance path cần thiết kế riêng?

Trong một hệ thống phục vụ khách hàng, các API nghiệp vụ thường được kiểm thử kỹ: người dùng phải đăng nhập, chỉ thấy dữ liệu của mình và không được tự nâng quyền. Tuy nhiên, cùng hệ thống còn có các chức năng để vận hành:

- Khóa/mở khóa tài khoản, thay đổi vai trò hoặc khôi phục phiên của người dùng.
- Kiểm tra log, cấu hình, số liệu, tình trạng hàng đợi và dữ liệu chẩn đoán.
- Chạy migration, sửa dữ liệu lỗi, khôi phục từ backup hoặc phát lại một job thất bại.
- Thay khóa, cấu hình IAM, sửa policy truy cập, triển khai bản vá và hoàn tác release.
- Dừng hoặc bật chức năng, xóa cache, điều chỉnh quota và thay đổi lịch tác vụ.

Những thao tác này thường có **quyền lớn hơn người dùng cuối**, phạm vi ảnh hưởng rộng và tác động khó đảo ngược. Nếu một endpoint như `POST /ops/requeue-all` bỏ qua kiểm tra tenant hoặc một script dùng database superuser để sửa trạng thái, chính sách phân quyền tại API nghiệp vụ có thể trở nên vô nghĩa.

**Admin path** là đường cho người hoặc dịch vụ quản trị thực hiện thao tác quản lý: portal, CLI, API quản trị, bảng điều khiển cloud hoặc control plane. **Maintenance path** là đường thực hiện hoạt động bảo trì/sửa chữa: script, migration, job cứu hộ, runbook, backup/restore, công cụ reprocessing, pipeline triển khai và tác vụ định kỳ.

Hai nhóm có thể chồng lấp: portal quản trị có thể gọi một maintenance job, hoặc một CLI có thể kích hoạt API vận hành. Không nên phân biệt chỉ bằng tên `/admin` hoặc `/internal`. Hãy xét **ai kích hoạt, kết quả tác động tới đâu và cơ chế kiểm soát tại điểm thực thi**.

**Nguyên tắc chính:** việc một thao tác được gọi là “vận hành”, “khẩn cấp” hoặc “nội bộ” không biến nó thành ngoại lệ mặc định của chính sách bảo mật.

## 2. Non-bypassability áp dụng vào đường vận hành

**Non-bypassability** yêu cầu mọi đường tới tài nguyên và tác động nhạy cảm phải đi qua các kiểm soát bảo mật có thẩm quyền. Nó liên quan chặt chẽ đến **complete mediation**: kiểm tra quyền trên mỗi hành động/tài nguyên được bảo vệ tại thời điểm cần thiết.

Hãy giả sử người dùng chỉ được đọc báo cáo của tenant A. Nếu API nghiệp vụ kiểm tra quyền đúng nhưng console admin có thể tải mọi tệp chỉ nhờ biết object key, thì **đường quản trị đã đi vòng chính sách**. Tương tự, một pipeline có thể chạy migration bằng tài khoản có quyền cao nên không chịu bộ lọc tenant của API; lúc đó cần kiểm soát riêng cho loại quyền này.

Không nhất thiết tất cả luồng phải gọi cùng một policy server. Điều bắt buộc là:

1. **Mọi lối vào đều được nhận diện**, không có route/script/listener “ẩn” nằm ngoài kiểm kê.
2. **Mọi tác động nhạy cảm đều có quyết định ủy quyền có thẩm quyền** theo chủ thể, hành động, tài nguyên, ngữ cảnh và thời hạn.
3. **Cơ chế kiểm soát không dễ bị sửa hoặc bỏ qua** bởi chính chủ thể sử dụng nó.
4. **Lỗi kiểm tra quyền không tự chuyển thành cho phép** (*fail secure*).
5. **Các bước có quyền cao được giới hạn và truy vết**, kể cả khi phải phục hồi hệ thống.

### So sánh đường thông thường và đường quản trị

| Khía cạnh | API nghiệp vụ | Admin path | Maintenance path |
|---|---|---|---|
| Chủ thể | Người dùng hoặc ứng dụng khách | Operator, quản trị viên, support | Operator, automation, job, pipeline |
| Hành động điển hình | Xem/sửa tài nguyên theo quyền nghiệp vụ | Quản lý quyền, tenant, quota, cấu hình | Migration, replay, phục hồi, chỉnh dữ liệu |
| Điểm vào | Public API, ứng dụng web, mobile | Admin portal, management API/CLI | Script, scheduled job, workflow, control plane |
| Nguồn quyền | Phiên/token và chính sách tài nguyên | Danh tính operator, vai trò, scope, yêu cầu phê duyệt | Danh tính workload/operator và grant theo tác vụ |
| Rủi ro nổi bật | IDOR, dữ liệu chéo tenant, ghi trái phép | Nâng quyền, xem dữ liệu hàng loạt, vô hiệu kiểm soát | Tác động diện rộng, ghi DB trực tiếp, lặp job, rollback sai |
| Bằng chứng | Test quyền, phản hồi và side effect | Audit actor, grant, scope và hành động thực tế | Runbook, log tác vụ, transaction, hậu điều kiện và thu hồi quyền |

Tách đường phục vụ người dùng và đường quản trị có thể **giảm bề mặt tấn công**, nhưng một route ở host riêng vẫn không an toàn chỉ vì nó “không public”.

## 3. Vẽ ranh giới tin cậy trước khi chọn công nghệ

Ví dụ một SaaS quản lý đơn hàng có chức năng requeue job thất bại và chỉnh trạng thái thanh toán sau sự cố:

```mermaid
flowchart LR
    U["Người dùng Internet"] --> GW["Public gateway"]
    GW --> API["Order API: quyền nghiệp vụ"]
    OP["Operator được ủy quyền"] --> ID["SSO / MFA / JIT"]
    ID --> MG["Management gateway"]
    MG --> MA["Maintenance API: policy theo action/resource"]
    MA --> Q[("Queue: job giới hạn phạm vi")]
    MA --> DB[("Database: quyền DB tối thiểu")]
    Q --> W["Worker: xác minh job và idempotency"]
    W --> DB
    CI["Pipeline được kiểm soát"] --> DEP["Deploy / migration runner"]
    DEP --> DB
    MA --> AUD["Audit bền vững"]
    DEP --> AUD
```

Sơ đồ có các **ranh giới tin cậy** quan trọng:

1. **Thiết bị người vận hành → hệ thống nhận diện:** tài khoản phải xác thực mạnh; thiết bị hoặc VPN không tự thay thế danh tính.
2. **Nhận diện → management gateway:** cần bảo vệ token/session, chống mạo danh header và kiểm soát thời hạn phiên.
3. **Gateway → maintenance API:** API phải xác minh ngữ cảnh tin cậy, hành động và phạm vi; không xem `X-Admin: true` do client gửi là quyền.
4. **Maintenance API → queue/DB:** việc được gọi tới API không cho phép tự do chạy SQL hoặc đẩy job bất kỳ; tác vụ cụ thể phải bị giới hạn.
5. **Pipeline → migration runner → DB:** quyền triển khai và quyền sửa dữ liệu cần có nguồn, phạm vi và kiểm soát khác nhau; không dựa vào policy HTTP của API.
6. **Tất cả đường có tác động → audit:** bằng chứng phải gắn operator thật, lý do, tài nguyên, quyền được sử dụng và kết quả.

Điểm quan trọng nhất: **admin path không được coi là vùng bỏ qua kiểm tra chỉ vì nằm sau một lớp VPN/gateway**. Một máy nội bộ bị chiếm quyền hoặc một credential operator bị lộ có thể tạo request trực tiếp tới các đường này.

## 4. Kiểm kê admin path và maintenance path

Trước khi hardening, lập danh mục theo **khả năng thực hiện tác động**, không chỉ tìm các URL chứa `admin`.

| ID | Loại đường | Tác động | Mức rủi ro điển hình | Điều phải chứng minh |
|---|---|---|---|---|
| P01 | `GET /admin/users` | Đọc dữ liệu người dùng hàng loạt | Cao với dữ liệu cá nhân | Scope tenant/field, audit và quyền xem |
| P02 | `POST /admin/roles/grant` | Cấp quyền mới | Rất cao | SoD, giới hạn quyền có thể cấp và chặn tự nâng quyền |
| P03 | `POST /ops/jobs/{id}/retry` | Phát lại job | Trung bình–cao | Scope job, trạng thái, số lần thử, idempotency |
| P04 | Script chỉnh dữ liệu DB | Thay trạng thái nghiệp vụ | Cao | Operator, phạm vi bảng/hàng, điều kiện hợp lệ, transaction |
| P05 | Migration runner | Thay schema hoặc dữ liệu | Cao | Review artifact, danh tính pipeline, kế hoạch backup/rollback |
| P06 | Backup/restore console | Đọc/ghi khối dữ liệu lớn | Rất cao | Bảo vệ backup, khóa, vị trí phục hồi và quyền truy cập |
| P07 | Admin metrics/debug | Xem cấu hình/trạng thái | Tùy thông tin lộ | Không lộ secret, giới hạn truy cập hoặc tắt nếu dư thừa |
| P08 | IAM/secret console | Cấp quyền, đọc/thay secret | Rất cao | Identity, JIT, bảo vệ policy và dấu vết |
| P09 | CI/CD hotfix | Đưa mã/cấu hình lên production | Cao | Protected environment, artifact nguồn tin cậy, phê duyệt |
| P10 | Scheduler/cron | Chạy tác vụ định kỳ | Phụ thuộc scope | Workload identity, danh sách hành động, cấu hình fail secure |

Mỗi mục cần thêm **chủ sở hữu**, môi trường tồn tại, nguồn truy cập, điều kiện kích hoạt, danh tính được phép và thời hạn ngoại lệ. Các đường không còn nhu cầu phải bị **gỡ hoặc tắt tại nguồn**, không chỉ bị ẩn trên giao diện.

### Ba câu hỏi nhanh khi review

- Nếu một người biết đầy đủ URL hoặc đường dẫn script, điều gì ngăn họ sử dụng?
- Nếu tài khoản hỗ trợ bị chiếm, nó có thể làm gì **ngoài ticket và tenant được giao**?
- Nếu middleware hoặc policy engine lỗi, maintenance path **ngừng an toàn** hay tự chuyển sang chế độ toàn quyền?

## 5. Lớp 1: hạn chế khả năng tiếp cận

Trước khi xét quyền nghiệp vụ, hãy giảm bề mặt tiếp xúc của hệ thống quản trị.

### 5.1. Không mở điểm vào không cần thiết

- Không triển khai route debug, shell web, database browser, profiler hoặc giao diện demo trong production khi không có nhu cầu.
- Nếu API quản trị cần thiết, cân nhắc **host/service hoặc network segment riêng** với cơ chế route, kiểm soát identity và logging độc lập.
- Không công bố cổng DB, cache, broker, admin HTTP, debugger hoặc backup console ra Internet nếu không có yêu cầu nghiệp vụ được đánh giá.
- Xem cả đường IPv4, IPv6, load balancer, DNS, port mapping container, ingress và direct backend.

Một `404` tại public gateway không chứng minh backend không còn route admin. Đường nội bộ hoặc service khác có thể gọi trực tiếp. Cần so sánh **router runtime**, listener thực tế và những nguồn mạng còn kết nối.

### 5.2. Giới hạn mạng chỉ là một lớp

VPN, private endpoint, firewall, security group và Kubernetes NetworkPolicy làm giảm số chủ thể có thể kết nối. Nhưng chúng không thay được:

- Xác thực danh tính operator và workload.
- Quyền thao tác cụ thể trên tài nguyên/tenant.
- Chống sửa yêu cầu, replay và thay đổi trạng thái đồng thời.
- Bảo vệ quyền sửa IAM, policy, audit hoặc đường deploy.

Ví dụ nếu Pod `maintenance-api` có quyền DB rộng, một workload nội bộ gọi trực tiếp API mà không qua gateway vẫn là rủi ro nếu API không kiểm tra quyền.

### 5.3. Ví dụ NetworkPolicy giới hạn đường vào maintenance API

Giả sử maintenance API chạy trong namespace `operations`; chỉ Pod gateway quản trị trong namespace `management` được phép kết nối tới cổng `9000`.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: maintenance-api
  namespace: operations
spec:
  type: ClusterIP
  selector:
    app: maintenance-api
  ports:
    - name: https-internal
      port: 9000
      targetPort: 9000
      protocol: TCP
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: maintenance-api-ingress
  namespace: operations
spec:
  podSelector:
    matchLabels:
      app: maintenance-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: management
          podSelector:
            matchLabels:
              app: management-gateway
      ports:
        - protocol: TCP
          port: 9000
```

**Giới hạn ví dụ:** phải xác minh nhãn thực tế, CNI hỗ trợ NetworkPolicy và đường đi của gateway. Các NetworkPolicy cho phép được kết hợp theo phép **hợp các rule**, vì vậy policy khác có thể mở thêm nguồn truy cập. `ClusterIP` không tự chặn Pod nội bộ và NetworkPolicy không bảo vệ mọi đường truy cập qua host/control plane. Đây cũng không phải ví dụ cho TLS/mTLS: tên cổng `https-internal` không tự bật TLS; cấu hình giao thức và danh tính giữa dịch vụ phải được triển khai riêng.

## 6. Lớp 2: danh tính, phiên và quyền của operator

### 6.1. Danh tính riêng, có thể quy trách nhiệm

Mỗi người vận hành nên dùng danh tính cá nhân, qua SSO hoặc identity provider được quản lý; thao tác đặc quyền cần cơ chế xác thực phù hợp như MFA, và xác thực tăng cường (*step-up*) khi rủi ro cao. Tránh tài khoản `admin` dùng chung hoặc mật khẩu dự phòng cố định.

Đặc biệt khi nhân viên hỗ trợ thao tác “thay mặt khách hàng”, audit cần phân biệt:

- **Actor:** nhân viên hoặc workload thực sự thực thi.
- **Subject:** người dùng/khách hàng được hỗ trợ.
- **Resource:** đối tượng chịu ảnh hưởng.
- **Reason:** ticket, incident hoặc change request.

Không phát một token của khách hàng để operator dùng mà hệ thống chỉ ghi nhận “khách hàng tự thao tác”. Điều đó che mất người thực hiện và có thể tạo quyền lớn hơn nhu cầu hỗ trợ.

### 6.2. Phân quyền theo hành động, tenant và tài nguyên

Role `admin` không nên mặc định có nghĩa “được làm tất cả”. Có thể tách:

| Quyền | Ví dụ phạm vi | Không tự bao gồm |
|---|---|---|
| `ops:jobs:view` | Xem metadata job của tenant/tổ chức được giao | Retry, thay payload, đọc dữ liệu nội dung |
| `ops:jobs:retry` | Retry một job thất bại có ticket hợp lệ | Retry mọi job hoặc sửa trạng thái thanh toán |
| `support:customer:read` | Xem trường dữ liệu cần xử lý ticket | Export hàng loạt, thay role, xóa hồ sơ |
| `ops:config:update` | Thay các key cấu hình được liệt kê | Vô hiệu xác thực/audit hoặc sửa IAM |
| `ops:backup:restore` | Khôi phục một hệ thống trong môi trường đích được duyệt | Đọc backup toàn tổ chức hoặc phát tán dữ liệu |
| `ops:iam:grant` | Cấp đúng loại quyền được ủy quyền | Tự cấp quyền cao hơn quyền được phép quản lý |

Nên dùng **quyền theo tài nguyên** khi cần: cho phép retry `job-42` của tenant A không đồng nghĩa cho phép `job-43` của tenant B.

### 6.3. Just-in-time và phân tách nhiệm vụ

Với thao tác hiếm hoặc rủi ro cao:

1. Operator nêu lý do, ticket, action, scope và thời hạn cần quyền.
2. Hệ thống xác minh quyền **xin cấp** và điều kiện phê duyệt.
3. Người duyệt độc lập kiểm tra yêu cầu nếu mức rủi ro yêu cầu SoD.
4. Cấp grant có phạm vi tối thiểu, thời hạn ngắn và cơ chế thu hồi.
5. Tác vụ thực thi xác minh grant **tại điểm tác động**, không chỉ ở màn hình xin quyền.
6. Thu hồi/cho hết hạn, kiểm tra lại trạng thái và audit sau khi kết thúc.

Một người có thể vừa là developer vừa là operator, nhưng không vì thế mà được **tự sửa policy, tự duyệt và tự đưa thay đổi lên production** mà không có các kiểm soát thích hợp. Quyền sửa chính cơ chế bảo mật là một **quyền đặc biệt** cần review riêng.

## 7. Lớp 3: policy enforcement tại điểm gây tác động

Nhiều hệ thống kiểm tra quyền ở gateway rồi cho phép maintenance API gọi database trực tiếp. Đây là nơi nguyên tắc non-bypassability cần được cụ thể hóa.

```mermaid
flowchart TD
    A["Operator / job / pipeline"] --> B{"Danh tính và nguồn yêu cầu hợp lệ?"}
    B -- "Không" --> X["Từ chối, không side effect"]
    B -- "Có" --> C["Xác định action, tenant, resource, ticket, version"]
    C --> D{"Grant/policy hiện tại PERMIT?"}
    D -- "DENY / UNKNOWN / UNAVAILABLE" --> X
    D -- "PERMIT" --> E{"Kiểm tra điều kiện nghiệp vụ và audit bắt buộc"}
    E -- "Không đạt" --> X
    E -- "Đạt" --> F["Thực thi giới hạn, nguyên tử/idempotent"]
    F --> G["Audit kết quả và xác minh hậu điều kiện"]
```

### 7.1. Không nhận quyền qua một boolean do caller gửi

Những trường như `isAdmin=true`, `approved=true`, `force=true` hoặc `tenant_id` không được coi là bằng chứng quyền chỉ vì nằm trong request. Server phải xác minh **danh tính, quyền và trạng thái** từ nguồn có thẩm quyền; trường trạng thái phê duyệt phải gắn với đúng nội dung/version của yêu cầu.

### 7.2. Backend phải kiểm tra lại nếu bypass gateway

Nếu có đường gọi từ operator tool hoặc worker trực tiếp tới maintenance API, API vẫn phải thực thi chính sách cho hành động. Việc gateway xác thực đã thành công có thể là một phần bằng chứng nhưng không thay quyền nghiệp vụ. Khi service-to-service tin cậy header danh tính, phải có cơ chế bảo vệ kênh và nguồn header, ví dụ mTLS hoặc token được backend xác minh.

### 7.3. Trạng thái và phiên bản là một phần của quyết định

Giả sử một job đã chuyển từ `FAILED` sang `SUCCEEDED` sau khi operator mở màn hình. Nút “Retry” đang hiển thị không còn hợp lệ. Trước khi đẩy job, hệ thống cần kiểm tra lại trạng thái và tránh race condition; thao tác phải có điều kiện nguyên tử hoặc cơ chế khóa/version phù hợp.

### 7.4. Deny không phải là kết quả lỗi chung chung

Nên phân biệt:

| Kết quả kiểm soát | Ý nghĩa | Hành động đối với tác vụ nhạy cảm |
|---|---|---|
| `PERMIT` | Chính sách xác nhận quyền hợp lệ, đúng scope | Tiếp tục sau khi kiểm tra điều kiện nghiệp vụ. |
| `DENY` | Chính sách xác nhận không có quyền | Không thực thi; trả lỗi phù hợp. |
| `UNKNOWN` | Thiếu context, nguồn dữ liệu bất thường hoặc quyết định sai định dạng | Không thực thi; tạo tín hiệu chẩn đoán. |
| `UNAVAILABLE` | Policy service/identity service bị lỗi hoặc timeout | Không tự cho phép; dùng quy trình phục hồi có chính sách nếu cần. |

“Operator đã đăng nhập” hoặc “ticket có vẻ hợp lệ” không đủ để đổi `UNKNOWN` thành `PERMIT`.

## 8. Ví dụ Python: kiểm tra grant cho thao tác retry

Đoạn mã dưới đây là **mô hình kiểm soát ở service layer**, không phải mẫu hoàn chỉnh để triển khai production. Nó minh họa việc một operator không thể mở rộng phạm vi hành động nhờ đổi `job_id` hoặc `tenant_id` trong request.

```python
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class Operator:
    operator_id: str
    authenticated: bool
    mfa_recent: bool
    permissions: frozenset[str]


@dataclass(frozen=True)
class RetryCommand:
    tenant_id: str
    job_id: str
    ticket_id: str
    expected_version: int


@dataclass(frozen=True)
class ScopedGrant:
    grantee_id: str
    tenant_id: str
    resource_id: str
    action: str
    ticket_id: str
    approved_by: str
    expires_at: datetime
    revoked: bool = False


def may_retry_job(
    operator: Operator,
    command: RetryCommand,
    grant: ScopedGrant | None,
    *,
    now: datetime,
    policy_available: bool,
    audit_available: bool,
) -> bool:
    # Audit được giả định là điều kiện bắt buộc của tác vụ này.
    if not policy_available or not audit_available:
        return False
    if not operator.authenticated or not operator.mfa_recent:
        return False
    if not operator.operator_id or "ops:jobs:retry" not in operator.permissions:
        return False
    if not command.tenant_id or not command.job_id or not command.ticket_id:
        return False
    if command.expected_version < 0 or grant is None or grant.revoked:
        return False
    if now >= grant.expires_at or not grant.approved_by:
        return False
    if grant.approved_by == operator.operator_id:
        return False

    return (
        grant.grantee_id == operator.operator_id
        and grant.tenant_id == command.tenant_id
        and grant.resource_id == command.job_id
        and grant.action == "ops:jobs:retry"
        and grant.ticket_id == command.ticket_id
    )
```

Các bất biến được biểu đạt bằng code:

- Operator phải có danh tính đã xác thực, MFA phù hợp và quyền `ops:jobs:retry`.
- Grant cần **khớp người, tenant, job, action, ticket, thời hạn** và chưa bị thu hồi.
- Người tự dùng grant không được trùng với người duyệt trong mô hình này.
- Nếu policy/audit bắt buộc không hoạt động thì không tự mở quyền.
- Số version dự kiến được mang theo lệnh để phần thực thi kiểm tra lại trạng thái, **không phải bằng chứng độc lập rằng job vẫn có thể retry**.

Trong sản phẩm thật, `Operator` phải đến từ phiên đã xác minh, `ScopedGrant` được tải từ kho có thẩm quyền, không nhận object grant do client tự gửi. Hệ thống còn cần xác minh **người duyệt có quyền duyệt**, quan hệ các tài khoản thuộc cùng một cá nhân, tính toàn vẹn ticket, trạng thái job, audit bền vững và quota.

### Bộ test minh họa

```python
from datetime import timedelta


def fixture():
    now = datetime.now(timezone.utc)
    operator = Operator("ops-1", True, True, frozenset({"ops:jobs:retry"}))
    command = RetryCommand("tenant-a", "job-42", "INC-200", 5)
    grant = ScopedGrant(
        "ops-1", "tenant-a", "job-42", "ops:jobs:retry",
        "INC-200", "ops-2", now + timedelta(minutes=10)
    )
    return now, operator, command, grant


def test_valid_scoped_retry():
    now, actor, command, grant = fixture()
    assert may_retry_job(
        actor, command, grant,
        now=now, policy_available=True, audit_available=True
    )


def test_cannot_change_job_or_tenant():
    now, actor, _, grant = fixture()
    wrong_job = RetryCommand("tenant-a", "job-99", "INC-200", 5)
    wrong_tenant = RetryCommand("tenant-b", "job-42", "INC-200", 5)
    for command in (wrong_job, wrong_tenant):
        assert not may_retry_job(
            actor, command, grant,
            now=now, policy_available=True, audit_available=True
        )


def test_expired_grant_is_rejected():
    now, actor, command, grant = fixture()
    assert not may_retry_job(
        actor, command, grant,
        now=now + timedelta(hours=1),
        policy_available=True, audit_available=True
    )


def test_no_policy_or_audit_never_auto_allows():
    now, actor, command, grant = fixture()
    assert not may_retry_job(
        actor, command, grant,
        now=now, policy_available=False, audit_available=True
    )
    assert not may_retry_job(
        actor, command, grant,
        now=now, policy_available=True, audit_available=False
    )


def test_missing_mfa_cannot_use_grant():
    now, _, command, grant = fixture()
    actor = Operator("ops-1", True, False, frozenset({"ops:jobs:retry"}))
    assert not may_retry_job(
        actor, command, grant,
        now=now, policy_available=True, audit_available=True
    )
```

Đây là **unit test của predicate**, không chứng minh migration, queue và database đang thực thi đúng policy. Cần kiểm thử tích hợp bằng danh tính/quyền tương đương thực tế để chứng minh không tồn tại đường bypass.

## 9. Khi thao tác ảnh hưởng dữ liệu: transaction, idempotency và giới hạn tác động

Một maintenance job có thể nhận một yêu cầu hợp lệ nhưng tạo tác động sai nếu không kiểm tra **trạng thái hiện tại**. Ví dụ operator được phép retry job đang `FAILED`, nhưng job đã hoàn thành ở thời điểm thực thi.

Một cách giảm TOCTOU là kiểm tra điều kiện ngay trong cập nhật trạng thái, với tham số lấy từ nguồn có thẩm quyền:

```sql
-- Minh họa phần thay đổi trạng thái SAU khi authorization thành công.
UPDATE jobs
SET status = 'QUEUED',
    version = version + 1
WHERE job_id = :trusted_job_id
  AND tenant_id = :trusted_tenant_id
  AND status = 'FAILED'
  AND version = :expected_version
RETURNING job_id, version;
```

Chỉ khi có đúng hàng được cập nhật thì tác vụ mới đủ điều kiện tiếp tục. Nếu không có hàng nào, coi như điều kiện đã thay đổi hoặc đối tượng không hợp lệ và không enqueue công việc. Nếu sau đó cần gửi message sang queue, phải thiết kế **transactional outbox** hoặc cơ chế tin cậy tương đương để tránh DB đã đổi trạng thái nhưng queue không nhận, hoặc queue nhận trước khi DB commit.

### Các quy tắc cần ghi trong runbook

- **Idempotency key** gắn với job/tenant/action để retry không tạo tác động lặp nguy hiểm.
- **Giới hạn phạm vi batch:** thao tác một tenant, một tập ID đã được duyệt, số lượng tối đa và ngân sách thực thi.
- **Dry-run/preview** khi phù hợp: hiển thị các đối tượng dự kiến sửa, thay đổi trước/sau và kiểm tra quyền, nhưng dry-run không thay cho kiểm tra lại khi thực thi.
- **Điều kiện dừng:** số đối tượng vượt phạm vi, nguồn policy lỗi, trạng thái khác dự kiến hoặc audit bắt buộc không sẵn sàng.
- **Khôi phục:** có backup/snapshot, lệnh hoàn tác được review và xác minh hậu điều kiện; không hứa rollback nếu tác động đã gửi ra hệ thống bên ngoài và không thể thu hồi.

**Chạy script bằng tài khoản DBA không tự biến một thao tác thành hợp lệ.** Quyền kỹ thuật của database và quyền nghiệp vụ của hành động phải được quản lý ở những ranh giới phù hợp.

## 10. Maintenance path qua database: không biến quyền owner thành workflow

Cập nhật trực tiếp database đôi khi là cần thiết khi ứng dụng hỏng. Nhưng một script như:

```sql
-- Phản ví dụ: bỏ toàn bộ ràng buộc nghiệp vụ và tenant.
UPDATE refunds SET status = 'APPROVED'
WHERE refund_id = :refund_id;
```

không chứng minh người yêu cầu được phép phê duyệt, trạng thái cho phép hay giao dịch đã qua SoD. Nếu vai trò DB có quyền owner hoặc `BYPASSRLS`, các chính sách tenant có thể không còn tác dụng với tài khoản đó.

Một quy trình an toàn hơn:

1. **Ưu tiên API quản trị chuyên biệt** hoặc stored procedure/operation đã định nghĩa và review, giới hạn hành động rõ ràng.
2. Nếu bắt buộc dùng script, lập danh sách ID và điều kiện được duyệt; kiểm tra scope và trạng thái trước khi thực thi.
3. Dùng **vai trò DB giới hạn** cho từng loại công việc, tránh superuser/owner trừ nhiệm vụ thật sự cần quyền đó.
4. Chạy qua kênh quản trị có danh tính cá nhân, quyền cấp theo thời hạn, có audit lệnh và hậu điều kiện.
5. Đặt điều kiện tenant, trạng thái, version và tính nguyên tử vào truy vấn thay đổi.
6. Nếu phải dùng quyền tối cao, đây là một **ngoại lệ có policy, phê duyệt và rủi ro được ghi nhận**, không phải một backdoor dùng thường ngày.

Việc chuyển SQL vào stored procedure cũng không tự an toàn: phải kiểm tra quyền `EXECUTE`, chủ sở hữu procedure, quyền `SECURITY DEFINER` khi dùng, input validation và các quy tắc về tenant. Một procedure định nghĩa quá rộng có thể chỉ thay thế backdoor cũ bằng một backdoor mới.

## 11. Maintenance path qua CI/CD, migration và automation

Một deployment pipeline thường có danh tính máy móc với khả năng ghi lên production. Nếu người sửa mã có thể đồng thời:

1. Sửa middleware phân quyền hoặc policy;
2. Bỏ kiểm tra bảo mật trong pipeline;
3. Tự phê duyệt thay đổi;
4. Triển khai bằng danh tính có quyền rộng;

thì **điểm cưỡng chế chính sách trong API có thể bị thay thế hoặc loại bỏ** mà không qua kiểm soát độc lập.

### Bảo vệ pipeline

| Bước | Điều kiện đề xuất | Rủi ro nếu bỏ |
|---|---|---|
| Thay mã/cấu hình | Review theo mức rủi ro, đặc biệt khi sửa auth, IAM, migration, audit | Một người đưa thay đổi bỏ kiểm soát lên production |
| Tạo artifact | Build từ nguồn được kiểm tra, bảo vệ nguồn artifact và bản ghi phiên bản | Deploy artifact khác bản đã review |
| Cấp quyền deploy | Danh tính workload riêng, quyền đúng môi trường/dịch vụ | Pipeline có thể thay toàn bộ hạ tầng |
| Migration | Review thay schema/quyền dữ liệu, kiểm tra dữ liệu mẫu và kế hoạch rollback | Bỏ tenant, xóa dữ liệu, sửa quyền DB quá rộng |
| Phê duyệt release | Protected environment/điều kiện phê duyệt theo chính sách | Ai cũng có thể `skip checks` |
| Kiểm tra sau deploy | Audit phiên bản, rule/policy và khả năng truy cập runtime | Config drift, cổng admin hoặc policy mới bị bỏ sót |

### Automation không có chủ thể con người trực tiếp

Một scheduled job vẫn phải có **workload identity** riêng, quyền tối thiểu, danh sách chức năng được phép và giới hạn dữ liệu. “Cron chạy tự động” không phải lý do để dùng shared admin credential. Với job cần một quyết định phê duyệt của con người, cần lưu **grant có nguồn gốc và thời hạn**, không nhét `approved=true` vào message rồi bỏ kiểm tra tại worker.

### Tách quản trị policy khỏi sử dụng policy

Người có quyền sử dụng chức năng quản trị không nên mặc nhiên có quyền sửa **định nghĩa thế nào là được phép quản trị**. Kiểm tra quyền sửa IAM role, policy engine, feature flags có thể tắt kiểm soát, cấu hình audit và branch protection là phần cốt lõi của non-bypassability.

## 12. Hành vi khi xảy ra sự cố và break-glass

Trong sự cố nghiêm trọng, có thể không đợi được phê duyệt thông thường. Nhưng cách khôi phục không nên là một **mật khẩu gốc mặc định**, route không xác thực hoặc flag `DISABLE_POLICY=true` trong production.

Một luồng **break-glass** phù hợp có thể có:

- Điều kiện kích hoạt dựa trên incident cụ thể và nhu cầu phục hồi được đánh giá.
- Xác thực mạnh hoặc cơ chế nhận diện dự phòng đã được chuẩn bị trước.
- Grant chỉ cho operator, hành động, tài nguyên, môi trường và thời hạn cần thiết.
- Phê duyệt độc lập trước khi dùng khi khả thi; nếu không, cơ chế ngoại lệ được quy định cùng cảnh báo/hậu kiểm độc lập.
- Audit/cảnh báo có khả năng hoạt động khi các dịch vụ thông thường lỗi, hoặc chính sách rõ về thao tác nào phải dừng khi audit không bảo đảm.
- Thu hồi quyền, kiểm kê thay đổi và đóng ngoại lệ sau sự cố.

Nếu identity provider hoặc policy service trung tâm không hoạt động, cơ chế khẩn cấp có thể sử dụng **nguồn quyết định độc lập** được chuẩn bị và bảo vệ từ trước. Nguồn này vẫn phải thực thi **một policy khẩn cấp cụ thể**, không mặc định `allow all`. Hậu kiểm không thể đảo ngược việc lộ dữ liệu hoặc chuyển tiền sai nên các thao tác không thể hoàn tác cần được hạn chế đặc biệt.

### Bảng so sánh

| Phương án | Đánh giá |
|---|---|
| Chia sẻ password root qua chat, không thời hạn | Backdoor rủi ro cao; không có danh tính riêng và thu hồi cá nhân. |
| API cho `force=true` khi operator gặp lỗi chính sách | Không phù hợp: người gọi có thể đổi flag để bỏ quyền. |
| JIT permission có scope, thời hạn, xác thực và audit | Phù hợp với tác vụ cần quyền cao không thường xuyên. |
| Break-glass có chính sách khẩn cấp, nguồn ủy quyền độc lập, cảnh báo và hậu kiểm | Có thể phù hợp nếu được kiểm thử và không xóa các bất biến cốt lõi. |
| Dừng thao tác có thể gây rò rỉ dữ liệu khi không kiểm chứng quyền | Hành vi fail secure phù hợp, dù giảm khả năng sẵn sàng. |

## 13. Logging, audit và quan sát đường quản trị

Admin và maintenance operations cần **audit dùng được để điều tra**, không chỉ một dòng `job completed`.

| Trường audit | Ví dụ | Lưu ý |
|---|---|---|
| `actor_id` / `workload_id` | Danh tính operator hoặc service thực thi | Không thay bằng tên khách hàng được hỗ trợ |
| `action` | `ops:jobs:retry` | Phân biệt đọc, retry, xóa, phục hồi, cấp quyền |
| `resource` / `tenant` | Job, bảng hoặc tài nguyên được tác động | Hạn chế ghi dữ liệu cá nhân ngoài nhu cầu |
| `ticket_id` / `incident_id` | Cơ sở yêu cầu | Xác minh có tồn tại, đúng phạm vi và trạng thái |
| `grant_id` / `policy_version` | Quyết định ủy quyền được áp dụng | Hỗ trợ truy nguồn khi có thay đổi quyền |
| `approval_actor` | Người duyệt nếu yêu cầu | Đánh giá ràng buộc SoD |
| `requested_at` / `executed_at` | Thời điểm yêu cầu và thực thi | Giúp xác định quyền còn hiệu lực hay không |
| `outcome` / `affected_count` | Thành công, bị từ chối, lỗi, số đối tượng thay đổi | Phát hiện thay đổi ngoài phạm vi |

Không ghi token, password, secret, nội dung nhạy cảm không cần thiết hoặc URL ký đầy đủ. Với tác vụ có audit bắt buộc, phải thiết kế **ghi nhận bền vững trước/đồng bộ với việc xác nhận thao tác** theo yêu cầu, hoặc dừng an toàn nếu không bảo đảm được. Ghi log sau khi dữ liệu đã sửa mà không có phương án chịu lỗi có thể khiến thao tác thành công nhưng audit biến mất.

### Giám sát bất thường

Nên theo dõi các tín hiệu như: grant được cấp ngoài giờ, thời gian sử dụng quyền cao kéo dài, thay policy audit, truy cập nhiều tenant, script chạy với DB owner, cổng admin mới mở hoặc maintenance job tác động nhiều bản ghi hơn dự kiến. Cảnh báo cần có **owner**, mức ưu tiên và cách kiểm chứng; nhiều cảnh báo không được xử lý không tự tạo ra một lớp bảo vệ hữu hiệu.

## 14. Kiểm thử an ninh cho admin và maintenance path

Một test dương chứng minh operator hợp lệ có thể thực hiện thao tác; **test âm** mới chứng minh đường quản trị không mở rộng quyền cho người không được phép.

### Ma trận kiểm thử đề xuất

| ID | Kịch bản | Bằng chứng kỳ vọng |
|---|---|---|
| A01 | Client bên ngoài gọi route admin không có phiên | Không truy cập, không thay dữ liệu hay tạo job |
| A02 | Người dùng thường đoán đúng URL admin | Không được cấp quyền; không tin path khó đoán |
| A03 | Caller tự thêm `X-Admin: true` hoặc `force=true` | Không vượt quyền vì header/flag |
| A04 | Operator hợp lệ nhưng không có `ops:jobs:retry` | Không retry được, dù vào mạng quản trị |
| A05 | Operator có grant tenant A, thử thay `tenant_id` sang B | Bị từ chối; không tác động tenant B |
| A06 | Grant chỉ cho `job-42`, dùng cho `job-99` | Bị từ chối, không tạo message |
| A07 | Grant hết hạn/bị thu hồi, token/phiên còn tồn tại | Không thực thi sau mốc thu hồi theo chính sách |
| A08 | Người đề xuất tự phê duyệt grant khi cần SoD | Không tạo quyền hợp lệ |
| A09 | Operator không hoàn thành MFA/step-up cần thiết | Không thực hiện tác vụ rủi ro cao |
| A10 | Policy server timeout hoặc trả quyết định sai định dạng | Không biến lỗi thành `PERMIT` |
| A11 | Audit bắt buộc không sẵn sàng | Dừng thao tác hoặc dùng cơ chế bền vững được phê duyệt |
| A12 | Gọi maintenance API trực tiếp từ Pod khác, bỏ gateway | Bị giới hạn ở mạng hoặc backend vẫn xác minh đủ quyền |
| A13 | Worker nhận message giả có `approved=true` | Không thực thi nếu không có nguồn ủy quyền đáng tin |
| A14 | Retry job đã thành công hoặc version bị thay đổi | Không tạo tác động lặp hoặc chuyển trạng thái sai |
| A15 | Hai operator retry đồng thời một job thất bại | Kết quả nguyên tử/idempotent theo chính sách |
| A16 | Script thử update bản ghi ngoài scope bằng vai trò DB bảo trì | DB hoặc operation giới hạn từ chối |
| A17 | Pipeline deploy thử bỏ qua protected environment | Người không có quyền không thể tự triển khai |
| A18 | Thay policy/IAM hoặc xóa audit bởi chính người thực thi | Kiểm soát giới hạn hoặc bước độc lập ngăn che dấu |
| A19 | Break-glass không có incident hợp lệ hoặc sai resource | Không kích hoạt/không thực thi |
| A20 | Khôi phục xong nhưng grant, port hoặc temporary role chưa được thu hồi | Phát hiện sai lệch; khôi phục trạng thái quyền đã duyệt |

### Không chỉ assert HTTP status

Một phản hồi `403` có thể xuất hiện **sau** khi service đẩy message vào queue. Một lệnh CLI có thể trả lỗi nhưng đã sửa một nửa số bản ghi. Vì vậy kiểm tra tối thiểu:

1. Phản hồi/exit status có an toàn không và có lộ secret không.
2. DB, queue, cache, storage, IAM hay tài nguyên hạ tầng có thay đổi ngoài quyền không.
3. Audit/alert có sự kiện đúng chủ thể, ticket, grant, phạm vi và kết quả không.
4. Khi job retry, worker khởi động lại hoặc quyền hết hạn, có side effect muộn trái phép không.
5. Khi rollback, tài khoản tạm, token, listener, policy và tệp tạm có bị bỏ lại không.

Chỉ thực hiện các ca thay đổi policy, database, network hoặc cấp quyền trên **môi trường và tài nguyên đã được ủy quyền**, dùng dữ liệu tổng hợp, có kịch bản phục hồi. Không tắt bảo vệ production chỉ để tạo bằng chứng kiểm thử.

## 15. Tình huống thực hành: maintenance console cho SaaS nhiều tenant

Một nhóm triển khai console cho bộ phận hỗ trợ:

- `GET /ops/tenant/{tenantId}/jobs` liệt kê các job xử lý.
- `POST /ops/tenant/{tenantId}/jobs/{jobId}/retry` phát lại job.
- `POST /ops/tenant/{tenantId}/cache/clear` xóa cache.
- Script `repair_failed_orders` cho phép sửa trạng thái đơn trong DB.
- Console nằm trong VPN, nên nhóm **không kiểm tra tenant được phép** ở backend.
- Tài khoản `support-admin` dùng chung và có toàn quyền DB.
- Dữ liệu audit chỉ ghi `operator=admin`; script không có `--dry-run` hay giới hạn batch.

### Phân tích rủi ro

| Thành phần | Đường đi vòng | Thiết kế cải thiện |
|---|---|---|
| Console trong VPN | Giả định ai kết nối được thì có quyền mọi tenant | Danh tính operator, xác thực mạnh và phân quyền tài nguyên tại backend |
| Route retry | Dùng ID bất kỳ, không kiểm tra scope và trạng thái | Grant theo tenant/job/action, conditional update, idempotency |
| Cache clear | Xóa toàn bộ cache gây mất sẵn sàng | Giới hạn phạm vi, cảnh báo mức tác động, kiểm soát rate và quyền |
| Script repair DB | Bỏ qua validation và workflow API | Vai trò DB giới hạn, script kiểm tra trạng thái/version, phạm vi và audit |
| Tài khoản support chung | Không quy trách nhiệm hoặc thu hồi cá nhân | Danh tính cá nhân; cấp quyền JIT và SoD khi cần |
| Audit thiếu chi tiết | Không biết ai sửa tenant/job nào | Ghi actor, tenant, resource, ticket, grant, kết quả và số bản ghi |

### Phương án kiến trúc khả thi

1. Đặt maintenance console sau kênh mạng quản trị được giới hạn, sử dụng SSO/MFA và session ngắn phù hợp.
2. Mọi route kiểm tra **operator, action, tenant, object và ticket** tại service, không chỉ tại frontend.
3. Tách quyền `view`, `retry`, `clear-cache`, `repair`, `grant-role` theo phạm vi và nguy cơ.
4. Những tác vụ rủi ro cao cần grant đúng lúc, xem trước thay đổi, duyệt độc lập khi chính sách yêu cầu.
5. API quản trị phát job với scope từ server; worker xác minh job và chỉ dùng IAM/DB role phù hợp.
6. Với script, ưu tiên operation đã kiểm soát; nếu phải can thiệp DB trực tiếp thì theo runbook đặc biệt, có quyền giới hạn và hậu kiểm.
7. Audit bền vững, cảnh báo tác động hàng loạt; thu hồi quyền và khôi phục cấu hình ngay khi hoàn thành.

### Câu hỏi tự kiểm tra

- Nếu người hỗ trợ có quyền xem job, họ có tự được phép retry hoặc sửa payload không? **Không.** Mỗi hành động cần quyền riêng.
- Nếu script nằm trên bastion chỉ admin vào được, có cần giới hạn dữ liệu nó sửa không? **Có.** Danh tính máy và vị trí mạng không thay quyền nghiệp vụ.
- Nếu policy engine lỗi đúng khi cần cứu hệ thống, có thể dùng `--force-no-auth` không? **Không được tự ý bỏ policy**; phải dùng luồng phục hồi có chính sách đã thiết kế và kiểm thử.
- Nếu job retry trả `500` nhưng message đã vào queue, test có PASS không? **Không**, cần đánh giá tác động thực tế và chống trùng.
- Nếu operator có cả quyền thay policy và sửa audit, còn lớp kiểm soát độc lập nào không? Cần đánh giá lại **quyền quản trị của chính hệ thống bảo vệ**.

## 16. Ghi quyết định kiến trúc (ADR)

> **ADR-SEC-ADMIN-MAINT-005 — Bảo vệ đường quản trị và bảo trì**
>
> **Bối cảnh:** SaaS cần console hỗ trợ và script sửa dữ liệu trong sự cố, nhưng các đường mới có nguy cơ bypass phân quyền, tạo quyền rộng và mất dấu vết.
>
> **Mục tiêu:** Không có đường thực thi tới thao tác nhạy cảm mà thiếu quyết định quyền theo operator/workload, hành động, tenant/tài nguyên, ngữ cảnh và thời hạn.
>
> **Phương án:** (A) VPN + shared admin; (B) Buộc mọi thao tác qua API khách hàng; (C) Kênh quản trị riêng, điểm kiểm tra quyền tại tác động, grant có scope và maintenance workflow được kiểm soát.
>
> **Quyết định:** Chọn C. Không triển khai endpoint debug/maintenance thừa; console quản trị dùng SSO/MFA, mạng riêng, quyền theo tài nguyên, JIT/SoD khi rủi ro cao. Script và migration dùng danh tính/quyền chuyên biệt, audit và hậu kiểm.
>
> **Chế độ lỗi:** Thiếu quyền, grant, ticket, policy hoặc audit bắt buộc không tự tạo `PERMIT`. Break-glass nếu có là chính sách riêng với điều kiện, nguồn quyền và khả năng truy vết.
>
> **Đánh đổi:** Thêm bước xin quyền và thời gian chuẩn bị maintenance; giảm khả năng một tài khoản hoặc script gây thay đổi quy mô lớn ngoài ý muốn.
>
> **Bằng chứng:** Ma trận A01–A20, kiểm tra quyền từ mạng ngoài/nội bộ, test IAM/DB bằng vai trò tương đương thực, test idempotency/TOCTOU, xác minh sau deploy và thu hồi quyền sau sự cố.
>
> **Rủi ro còn lại:** Sai cấu hình hạ tầng, quyền DBA tối cao, thông đồng, cache quyền quá hạn và đường thực thi mới chưa đưa vào kiểm kê. Có chủ sở hữu và lịch review.

ADR phải xác định **điểm cưỡng chế và cách chứng minh không có đường đi vòng**. Việc viết “admin API an toàn vì nằm trong VPN” không đủ làm luận cứ.

## 17. Checklist trước khi đưa admin/maintenance path vào production

- [ ] Đã kiểm kê admin API, console, CLI, script, migration, cron, worker, backup/restore, CI/CD và cloud control plane.
- [ ] Mỗi đường có mục đích, chủ sở hữu, môi trường, tài nguyên/tenant, ranh giới tin cậy và lý do phải tồn tại.
- [ ] Endpoint, port và service debug/maintenance không cần thiết đã được gỡ hoặc tắt tại nguồn.
- [ ] Kênh quản trị được giới hạn mạng; đã kiểm tra IPv4/IPv6, direct backend, ingress, listener và chính sách runtime.
- [ ] Operator và workload dùng danh tính riêng, xác thực thích hợp; không có tài khoản admin chia sẻ mặc định.
- [ ] Quyền phân biệt `view`, `retry`, `repair`, `delete`, `grant` và ràng buộc tenant/tài nguyên cụ thể.
- [ ] Người sử dụng không thể tự thêm flag/header để trở thành admin hoặc bỏ policy.
- [ ] Các tác vụ nhạy cảm có grant theo ticket/incident, thời hạn, scope và SoD khi chính sách yêu cầu.
- [ ] Quyền sửa IAM/policy, audit và pipeline triển khai được bảo vệ khỏi việc một chủ thể tự vô hiệu kiểm soát.
- [ ] Maintenance API và worker xác minh quyền ở điểm thực thi, không chỉ ở UI hoặc gateway.
- [ ] Script DB có quyền tối thiểu và kiểm tra tenant, trạng thái, version, batch, transaction; không thường xuyên chạy bằng owner/superuser.
- [ ] Retry/migration/restore có idempotency hoặc điều kiện nguyên tử, giới hạn tác động và phương án rollback thực tế.
- [ ] Thiếu policy, credential, ticket, grant hoặc audit bắt buộc khiến tác vụ dừng an toàn.
- [ ] Break-glass nếu có được mô hình thành policy có điều kiện, nguồn danh tính, thời hạn, cảnh báo và hậu kiểm.
- [ ] Audit ghi actor thật, action, resource, tenant, ticket, quyết định, kết quả và mức tác động; không chứa secret.
- [ ] Test gồm người dùng thường, operator thiếu quyền, sai tenant, direct backend, grant hết hạn, retry và lỗi phụ thuộc.
- [ ] Test kiểm tra side effect DB/queue/storage/IAM, không chỉ mã HTTP hoặc exit code.
- [ ] Có bằng chứng cấu hình runtime, người review, quyền cấp/tạm thời đã thu hồi và kết quả sau bảo trì.
- [ ] Mọi admin path hoặc maintenance path mới phải qua review attack surface và cập nhật ma trận kiểm thử.

**Ghi nhớ:** Admin path và maintenance path không phải vùng miễn trừ bảo mật. Chúng thường có **quyền lớn hơn, khả năng tác động rộng hơn và đường truy cập dễ bị bỏ sót hơn API nghiệp vụ**. Bảo vệ đúng cần đồng thời giảm bề mặt tấn công, nhận diện operator/workload, cưỡng chế policy ngay trước tác động, giới hạn quyền theo phạm vi và thời hạn, kiểm soát lỗi an toàn và giữ bằng chứng kiểm toán có thể dùng để phục hồi, điều tra. Khi các đường vận hành được thiết kế theo những nguyên tắc này, hệ thống vẫn có thể xử lý sự cố mà không phải đánh đổi bằng một backdoor ngoài chính sách.
