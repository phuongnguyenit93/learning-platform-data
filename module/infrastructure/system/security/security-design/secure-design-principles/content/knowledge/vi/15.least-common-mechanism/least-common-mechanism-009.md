# Thiết kế interface cho shared mechanism

## 1. Vì sao giao diện của một cơ chế dùng chung là quyết định bảo mật?

**Least common mechanism** là nguyên tắc thiết kế khuyến khích **giảm tối đa các cơ chế, tài nguyên hoặc trạng thái mà những người dùng, tenant hay thành phần có mức tin cậy khác nhau buộc phải dùng chung**. Mỗi thứ dùng chung có thể tạo một kênh ảnh hưởng ngoài ý muốn: lỗi logic lan tới nhiều bên, rò rỉ dữ liệu qua cache, tranh chấp tài nguyên, lạm dụng đặc quyền hoặc khả năng một bên làm thay đổi hành vi của bên khác.

Trong ứng dụng thực tế, không thể và cũng không nên loại bỏ mọi cơ chế dùng chung. Một tổ chức có thể cần **policy engine**, dịch vụ ký token, trình quản lý kết nối, bộ nhớ đệm, hàng đợi, dịch vụ gửi email hoặc API audit dùng chung. Khi một cơ chế thật sự cần thiết, **interface (hợp đồng tương tác)** phải giới hạn chính xác ai được gọi, được yêu cầu hành động gì, sử dụng tài nguyên nào, trong phạm vi nào và cách xử lý lỗi ra sao.

**Ví dụ:** một dịch vụ Shared Export Service nhận yêu cầu xuất dữ liệu từ hai tenant A và B. Giao diện nguy hiểm kiểu **export_all(schema_name)** cho phép client chọn schema tùy ý và dịch vụ sử dụng một credential DB đọc mọi tenant. Nếu kẻ gọi A thay schema_name thành B, dịch vụ có thể trở thành **confused deputy**: một thành phần có đặc quyền mạnh bị lợi dụng để làm việc người gọi không có quyền. Giao diện an toàn hơn nhận **actor đã xác thực, action, resource scope và export purpose**, lấy mapping tenant từ nguồn tin cậy, kiểm tra quyền ở điểm thực thi và sử dụng credential giới hạn phù hợp.

Bài **“Thiết kế interface cho shared mechanism”** thuộc chương **Least common mechanism** của module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Nội dung liên hệ với **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**; đồng thời giúp thực hành xác định **ranh giới tin cậy**, giảm **bề mặt tấn công** và đánh giá quyết định kiến trúc trước khi triển khai.

Sau bài này, bạn có thể:

1. Nhận biết những **trạng thái, quyền và tài nguyên dùng chung** có thể nối các miền tin cậy khác nhau.
2. Thiết kế API/SDK của shared mechanism có **hợp đồng rõ và phạm vi tối thiểu**, không buộc người gọi tin vào dữ liệu ẩn.
3. Phân biệt **chia sẻ implementation** với **chia sẻ authority, credential, tenant context, bộ nhớ và dữ liệu**.
4. Ngăn các lỗi điển hình: confused deputy, ambient authority, global mutable state, cache cross-tenant, queue không có provenance và bypass PEP.
5. Quy định semantics của **Permit/Deny, timeout, retry, idempotency, quota, audit, lifecycle** ngay trong hợp đồng.
6. So sánh các phương án tách instance, tách quyền, đặt adapter hay dùng dịch vụ trung gian dựa trên threat model và bài kiểm thử.

## 2. Least common mechanism không đồng nghĩa “không bao giờ tái sử dụng mã”

**Dùng chung thư viện thuần (pure function)** để kiểm tra định dạng email hoặc chuẩn hóa ngày tháng khác với **dùng chung một DB connection quyền admin**. Thư viện có thể không giữ trạng thái hoặc quyền; còn service và connection có thể cùng nắm danh tính, dữ liệu, key, hàng đợi và tài nguyên của nhiều tenant.

| Kiểu chia sẻ | Minh họa | Rủi ro chính | Hướng xử lý |
| --- | --- | --- | --- |
| Chia sẻ thuật toán thuần | Thư viện parse/validate có đầu vào và đầu ra tường minh | Lỗi thuật toán ảnh hưởng nhiều caller | Test, version, kiểm soát supply chain, không gắn quyền ẩn |
| Chia sẻ định nghĩa policy | Một bộ rule được các PEP sử dụng | Policy sai ảnh hưởng nhiều dịch vụ | Version/approval, test theo tài sản, PEP không bỏ qua |
| Chia sẻ process/service | Một Export Service phục vụ A/B | Lỗi phân vùng hoặc quá tải xuyên tenant | Identity, scope, isolation, quota, logs và fail secure |
| Chia sẻ DB credential | Một service account có quyền tất cả schema | Lộ credential hoặc SQL sai gây blast radius lớn | Role theo workload/tenant/tác vụ, hạn chế quyền trực tiếp |
| Chia sẻ cache | Một Redis cluster và key namespace | Lộ dữ liệu A sang B; eviction DoS | Khóa theo scope, ACL, TTL, quota, cấm cache sai quyền |
| Chia sẻ queue | Một topic/broker nhiều producer/consumer | Message giả, replay, xử lý nhầm tenant | Provenance, schema, ACL, context, idempotency |
| Chia sẻ key/kho bí mật | Một key decrypt mọi tenant | Key lộ dẫn đến đọc dữ liệu diện rộng | KMS grants/key policy theo miền, rotation |
| Chia sẻ compute/quota | Một worker pool | Noisy neighbor, hàng đợi nghẽn, lộ context | Fair scheduling, quota, context cleanup, resource limits |

**Tái sử dụng phần mã ít trạng thái và không có đặc quyền** thường dễ kiểm soát hơn dùng chung **cơ chế giữ trạng thái và thẩm quyền**. Tuy nhiên, một thư viện xử lý deserialization hoặc authorization được sử dụng khắp nơi vẫn là **điểm phụ thuộc chung** cần test và quản trị phiên bản.

### Mục tiêu đúng khi phải thiết kế một shared mechanism

Không chỉ “viết một API để mọi service gọi”, mà cần trả lời:

- Cơ chế có cần **chia sẻ dữ liệu hoặc quyền** không, hay chỉ cần chia sẻ implementation?
- Những principal/tenant nào có thể tác động đến cùng dữ liệu, queue, worker, key hoặc quota?
- Một lỗi ở caller A có thể ảnh hưởng đến request B hay làm thay đổi quyết định cho B không?
- Giao diện có **cho phép yêu cầu vượt quyền** ngay từ đầu không?
- Nếu cần thao tác cross-tenant hợp lệ, đường đó có **danh tính và phê duyệt riêng** không?
- Nếu shared mechanism lỗi, caller có dùng **đường bypass quyền rộng** làm fallback không?

Một shared mechanism tốt có **API nhỏ, dữ liệu đầu vào minh bạch, quyền hẹp, hành vi có thể kiểm chứng**; không dùng việc “gom code” để xóa hàng rào giữa các vùng.

## 3. Trust boundary và nguồn thẩm quyền trong kiến trúc

Xét một nền tảng SaaS có nhiều tenant, các dịch vụ Order, Support, Reporting và một Shared Export Service. Export Service kết nối đến DB tenant, kho tệp và hệ thống cấp URL tải.

~~~mermaid
flowchart LR
    UA[User tenant A] -->|B1: yêu cầu| APIA[Orders API / PEP]
    UB[User tenant B] -->|B1| APIB[Support API / PEP]
    APIA -->|B2: request đã xác minh| EXP[Shared Export Service / PEP]
    APIB -->|B2| EXP
    EXP -->|B3: scope + DB grants| DBA[(Tenant A data)]
    EXP -->|B3| DBB[(Tenant B data)]
    EXP -->|B4: object policy| STORE[(Private report storage)]
    EXP -->|B5: signed event| Q[(Export job queue)]
    Q --> WORKER[Export worker / PEP]
    WORKER --> STORE
    OPS[Operator / admin] -->|B6: privileged workflow| CTRL[Policies, IAM, KMS]
    CTRL -.-> EXP
    CTRL -.-> WORKER
~~~

Các ký hiệu B1–B6 là boundary minh họa:

1. **B1 – Client → Application:** client có thể cung cấp các tham số và resource ID, nhưng không được tự tạo thẩm quyền hoặc tenant đáng tin.
2. **B2 – Application → Shared Service:** xác minh danh tính **workload gọi**, danh tính **end user nếu có delegation**, action và scope; không tin header tuỳ ý.
3. **B3 – Shared Service → Tenant Data:** DB credential và policy dữ liệu phải chặn truy cập sai miền, không chỉ dựa vào code của service.
4. **B4 – Shared Service → Storage:** dữ liệu xuất sang một vùng khác; đường download cần quyền, TTL, scope và lifecycle riêng.
5. **B5 – Queue → Worker:** job có thể bị lặp hoặc chạy muộn; bằng chứng thẩm quyền phải có hiệu lực khi executor tạo kết quả.
6. **B6 – Admin → Control plane:** người có thể sửa policy, grant, key, route hay queue permission có thể tạo đường vượt control; cần phân quyền và audit.

Một interface không an toàn có thể vô tình vượt nhiều boundary bằng một tham số duy nhất như **tenant_id**, **db_role** hoặc **use_admin=true**. Người thiết kế phải buộc các tham số ảnh hưởng quyền được **dẫn xuất hoặc xác minh từ nguồn đáng tin**, không xem chúng là dữ liệu thuần.

### Hai dạng identity cần giữ riêng

- **Caller workload identity:** service hoặc worker nào được phép gọi Export Service?
- **Delegated subject identity:** khách hàng, nhân viên hoặc quy trình nào đã yêu cầu xuất tài nguyên?

Một workload có thể được tin cậy **gọi phương thức export** nhưng không được phép xuất dữ liệu của mọi customer. Ngược lại, người dùng được quyền đọc đơn của mình không tự cho phép một workload lấy secret DB toàn hệ thống. **Không gộp hai cấp danh tính vào một role duy nhất** rồi mất khả năng đánh giá đúng principal–action–resource.

## 4. Những thuộc tính của một interface an toàn

Một interface cho shared mechanism nên thể hiện một số đặc điểm bắt buộc:

| Thuộc tính | Câu hỏi thiết kế | Tín hiệu nguy hiểm |
| --- | --- | --- |
| **Intent cụ thể** | Yêu cầu đang làm gì và để phục vụ mục đích nào? | Một hàm run_any_sql, execute_admin hoặc export_all |
| **Thẩm quyền tường minh** | Caller, delegated actor và bằng chứng nguồn được xác minh ra sao? | User ID hoặc role đến từ header tùy ý |
| **Resource binding** | Đối tượng/tenant nào được phép? | Nhận schema_name do client tự khai |
| **Least privilege** | Cơ chế dùng credential/quyền nào ở đích? | Một tài khoản DB/KMS admin cho mọi tác vụ |
| **Input contract** | Schema, loại dữ liệu, giới hạn kích thước, phiên bản? | Payload tự do với cờ override an toàn |
| **Error/failure semantics** | Timeout, thiếu policy, thiếu nguồn tin cậy có bị chặn không? | Exception bị nuốt rồi tiếp tục bằng default allow |
| **Temporal semantics** | Quyết định có hiệu lực tới khi nào? | Permit/job/share link không hết hạn |
| **Side-effect boundaries** | Khi nào DB/file/queue bắt đầu thay đổi? | Tạo file rồi mới kiểm tra quyền |
| **Isolation of state** | Tenant/actor context có thể rò qua pool/cache không? | Global mutable current_tenant |
| **Observability** | Có correlation ID, actor, action, kết quả và dữ liệu tối thiểu không? | Log raw token, PII hoặc không biết owner |
| **Limits and fairness** | Caller/tenant có quota và ngăn lạm dụng tài nguyên không? | Một tenant độc chiếm worker pool toàn hệ thống |
| **Versioning** | Thay đổi contract có làm mở quyền hoặc bypass cũ không? | Unknown field tự bật chế độ legacy allow |

**Một API dài chưa chắc kém an toàn; một API có ít tham số chưa chắc an toàn.** Điểm cốt lõi là mỗi tham số có nghĩa rõ, đặc biệt những tham số tạo quyền hoặc chuyển dữ liệu qua boundary.

### Đừng để interface phụ thuộc ambient authority

**Ambient authority** là quyền một component có sẵn trong môi trường chạy mà lời gọi không chỉ rõ hoặc không giới hạn theo nhu cầu cụ thể: ví dụ một service có sẵn DB credential toàn quyền. Caller yêu cầu “xuất báo cáo A” nhưng service có quyền đọc A, B và C; nếu code xác định sai đích, hệ thống sử dụng quyền rộng thay caller.

Để giảm nguy cơ:

- Dùng **capability/handle có scope hẹp**, hoặc principal/role runtime gắn với từng phạm vi, thay vì “mặc định dùng quyền hiện có”.
- Giới hạn cả **data plane** lẫn **control plane**; một role có thể grant quyền cho chính mình không thật sự hẹp.
- Quy định một **contract thẩm quyền**: ai đã yêu cầu, resource nào, action nào, mục đích, thời hạn và chứng cứ đã được kiểm chứng.
- Không cho caller tự chọn credential ID, KMS key, schema hoặc service account mà không có kiểm tra quyền.

## 5. So sánh một interface nguy hiểm và một contract có kiểm soát

### Anti-pattern: interface nhận mọi thứ và tự dùng credential quyền rộng

~~~python
# SAI: không dùng trong ứng dụng thực tế.
def export_all(tenant_id: str, table: str, bypass_auth=False):
    if bypass_auth:
        return admin_database.export_table(tenant_id, table)
    return admin_database.export_table(tenant_id, table)
~~~

Interface có những vấn đề:

1. Caller chọn **tenant_id** và tên bảng mà không có ràng buộc quyền.
2. Service sử dụng **admin_database** có phạm vi vượt nhu cầu.
3. Cờ bypass_auth cho thấy cơ chế có đường lách công khai; thậm chí trong ví dụ, hai nhánh đều bỏ kiểm tra.
4. Không giới hạn phạm vi trường dữ liệu, kích thước, thời gian, nơi lưu hoặc TTL.
5. Không có bằng chứng ủy quyền để worker sử dụng khi job bất đồng bộ.
6. Không mô tả lỗi policy, trạng thái transaction hay idempotency.

### Contract ưu tiên hành động cụ thể, quyền được ràng buộc

~~~json
{
  "request_id": "req-182",
  "action": "orders.export",
  "resource": {
    "type": "order_set",
    "tenant_ref": "tenant-a",
    "filter_ref": "approved-filter-41"
  },
  "purpose": "customer_support_case",
  "output": {
    "projection": "order-summary",
    "format": "csv",
    "max_rows": 1000
  },
  "idempotency_key": "job-182",
  "deadline": "2026-12-03T12:00:00Z"
}
~~~

Đây là **payload minh họa** chứ không phải bằng chứng quyền: client vẫn có thể tự tạo JSON này. **Caller workload identity phải được xác thực ở transport** (ví dụ mTLS/workload identity hoặc token dịch vụ được kiểm tra); delegated user identity và tenant phải được **liên kết với nguồn tin cậy**, có thể qua access token/capability do hệ thống ủy quyền cấp, hoặc bằng việc service truy vấn lại state đáng tin. Trường **tenant_ref** được xem là **yêu cầu phạm vi**, không phải chứng cứ tự cấp quyền.

**Output projection** là tập trường đã được chủ tài sản chấp thuận. **Filter reference** nên trỏ tới bộ lọc có định danh/owner/phiên bản đáng tin, thay vì cho người gọi gửi SQL tự do. **Deadline** là yêu cầu của caller, nhưng server vẫn phải áp giới hạn TTL tối đa theo policy và thời gian thực hiện, không để client tự đặt hạn vô thời hạn.

### Ví dụ giao diện logic

~~~python
def submit_export(
    authenticated_caller,
    delegated_authority,
    export_request,
):
    # 1. Xác minh identity cả workload gọi và authority đã ủy quyền.
    caller = verify_workload_identity(authenticated_caller)
    authority = verify_delegation(delegated_authority)
    if caller is None or authority is None:
        return deny_without_side_effect()

    # 2. Binding: subject, action, tenant, resource, projection và mục đích.
    scope = trusted_registry.resolve_requested_scope(
        caller=caller, authority=authority, request=export_request
    )
    if scope is None:
        return deny_without_side_effect()

    # 3. Policy chỉ cấp Permit khi các điều kiện còn hiệu lực.
    try:
        decision = policy.evaluate(
            principal=authority.subject_id,
            caller_service=caller.service_id,
            action="orders.export",
            resource=scope.resource,
            context={
                "purpose": export_request.purpose,
                "projection": export_request.output.projection,
                "row_limit": export_request.output.max_rows,
            },
        )
    except (TimeoutError, ConnectionError, ValueError):
        return unavailable_without_side_effect()
    if not valid_permit_for_request(decision, authority, scope):
        return deny_without_side_effect()

    # 4. Đóng băng tham số công việc cần dùng và kiểm soát theo phiên bản.
    job = persist_scoped_job_with_limits(
        scope=scope, authority=authority,
        policy_version=decision.policy_version,
        idempotency_key=export_request.idempotency_key,
    )
    return accepted(job.safe_public_id)
~~~

Mã này chỉ để minh họa bố cục. Các hàm phụ trợ phải có implementation và kiểm thử; đặc biệt **persist_scoped_job_with_limits** phải lưu bản job không thể bị người gọi thay dữ liệu sau khi duyệt, chống trùng và không phát lệnh export trước kiểm tra quyền. Người thực thi sau đó vẫn phải xác minh trạng thái/hiệu lực ở thời điểm chạy.

## 6. Thiết kế contract quyền và validation theo từng trường

Một API an toàn cần phân loại tham số: **dữ liệu ý định** từ client, **thẩm quyền đã xác minh**, **thuộc tính lấy từ server** và **thuộc tính do policy quyết định**. Đừng trộn tất cả trong một object context mà caller được sửa.

| Tham số | Người có thể cung cấp | Nguồn sự thật/kiểm tra | Hệ quả nếu tin mù |
| --- | --- | --- | --- |
| request_id / idempotency key | Client hoặc service gọi | Định dạng, namespace theo caller, uniqueness/retention | Va chạm giữa tenant, tạo job nhầm hoặc bị chặn sai |
| desired tenant/resource | Client có thể yêu cầu | Registry và delegated authority xác minh | Caller A chọn tenant B |
| caller_service identity | Transport/identity provider | mTLS hoặc token dịch vụ hợp lệ, đúng audience | Service giả danh privileged caller |
| delegated user identity | Chứng cứ ủy quyền có ký/được tra cứu | Issuer, audience, scope, expiry, revocation theo thiết kế | Caller tự khai is_admin |
| action | Contract endpoint cố định hoặc enum allowlist | Policy theo principal và resource | Dùng chung một “execute any action” |
| purpose / ticket | Client đưa lý do; backend cần thẩm định nếu yêu cầu | Policy/approval, trạng thái ticket từ nguồn đáng tin | Tự khai “emergency” để tăng quyền |
| output fields | Enum projection cho phép | Data owner/policy field-level | Trả PII hoặc payment data vượt mục đích |
| max_rows / deadline | Caller yêu cầu | Server áp trần và quota | Tấn công DoS hoặc export quá mức |
| destination / URL | Chỉ ID đích được duyệt | Destination registry và storage policy | SSRF, chuyển dữ liệu sang nơi kém tin cậy |
| policy version | Quyết định có thể mang version | Dịch vụ policy và executor tự xác minh | Job dùng lại Permit đã bị thu hồi |
| encryption key ref | Thường do server quyết định | Key grants/policy theo scope | Người gọi chọn key global hoặc key tenant khác |

Với **đối tượng không có quyền**, phản hồi phải không làm lộ thông tin ngoài mức chính sách cho phép; ví dụ không tiết lộ việc tenant B có đơn hàng với ID nào qua lỗi chi tiết hoặc metadata. Với dữ liệu tổng hợp, kiểm tra cả số lượng, phân trang, tính năng search và các field không thuộc projection.

**Input validation không thay thế authorization.** Một tenant_ref đúng định dạng vẫn có thể không thuộc quyền người gọi; một filter hợp lệ vẫn có thể yêu cầu nhiều dữ liệu hơn mức được phép.

## 7. Giảm trạng thái dùng chung: không có “current tenant” toàn cục

Một shared mechanism thường vận hành nhiều request của nhiều caller trong một process hoặc pool. Nếu **tenant, caller, resource, policy decision hoặc key context** được lưu vào biến global có thể thay đổi, request A có thể làm ảnh hưởng request B thông qua race condition hoặc stale state.

### Mẫu sai: biến mutable ở phạm vi toàn process

~~~python
# SAI: dùng chung giữa request đồng thời.
CURRENT_TENANT = None

def handle_export(request):
    global CURRENT_TENANT
    CURRENT_TENANT = request.tenant_id
    data = database.load_orders(CURRENT_TENANT)
    return export_file(data)
~~~

Hai luồng có thể đan xen:

~~~text
Request A: CURRENT_TENANT = A
Request B: CURRENT_TENANT = B
Request A: load_orders(CURRENT_TENANT)  -> B

Hậu quả: A có thể nhận dữ liệu của B, dù A gọi endpoint hợp lệ.
~~~

**Cách tiếp cận:** tạo request context **immutable hoặc chỉ được thay đổi bằng quyền thích hợp**, truyền theo lời gọi; kết quả policy và resource được ràng buộc với context ấy. Với async context-local/thread-local, vẫn phải quản lý vòng đời đúng, vì context không tự được reset nếu coroutine hoặc worker pool tái sử dụng state.

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class VerifiedScope:
    caller_service_id: str
    principal_id: str
    tenant_id: str
    action: str
    resource_ref: str
    policy_version: str

def execute_scoped_export(scope: VerifiedScope, export_spec):
    # Scope chỉ có thể được tạo ở trusted factory sau authn/authz.
    # Dataclass frozen ngăn sửa nhầm, không chứng minh scope là đáng tin.
    with database.connection_for_verified_tenant(scope.tenant_id) as conn:
        rows = repository.read_authorized_projection(
            conn=conn, scope=scope, spec=export_spec
        )
        return storage.save_with_scoped_policy(scope, rows)
~~~

**Frozenness không phải chữ ký bảo mật.** Nếu caller được phép tạo VerifiedScope tùy ý, việc object bất biến không ngăn giả mạo quyền. Cần một factory hoặc PEP có thể **xác minh nguồn và tự xây scope**, giới hạn nơi code không tin cậy có thể tạo scope, và tiếp tục kiểm tra quyền DB/storage ở các boundary.

### Bảng kiểm soát trạng thái dùng chung

| Trạng thái | Nguy cơ rò chéo caller/tenant | Bảo vệ ở interface |
| --- | --- | --- |
| Request context | Kế thừa tenant hoặc principal của request trước | Scope được tạo/đóng theo request, không global mutable |
| DB connection | Session role, schema hoặc transaction còn từ tenant A | Pool/role theo tenant hoặc transaction-scoped context và cleanup |
| Authorization cache | Permit cho A được dùng cho B hoặc Delete | Khóa theo subject/action/resource/context và giới hạn hiệu lực |
| Result cache | File/report của A trả cho B | Key và object ACL theo scope, không cache response mang quyền của actor khác |
| Secret/key cache | Key của zone A được dùng ở zone B | Cache key và KMS grants theo identity/scope, TTL, rotation |
| Shared temporary storage | Job A đọc temp file B có tên dễ đoán | Namespace và quyền tệp, ID ngẫu nhiên đủ mạnh, cleanup, TTL |
| Worker memory | Payload cũ còn qua job kế tiếp | Không giữ tenant state ngoài job, xóa dữ liệu nhạy cảm theo khả năng nền tảng |
| Metrics labels/logs | PII và token của nhiều tenant vào kho log chung | Redact, limit labels, retention, ACL cho kho giám sát |

### Cách giảm việc phải chia sẻ

- Thay một connection toàn quyền bằng pool/role theo nhóm tenant hoặc theo action nếu phù hợp chi phí.
- Dùng tenant-specific namespace hoặc bucket prefix kèm **storage IAM thực thi**, không chỉ quy ước tên.
- Tách hàng đợi hoặc quota cho workload rủi ro cao, hoặc phân vùng message theo tenant trong broker có ACL.
- Đặt quyền decrypt trong dịch vụ chuyên biệt thay vì truyền khóa chung qua mọi client.
- Dùng shared library chỉ giữ thuật toán, còn quyền và state nằm ở caller hoặc ở một lớp kiểm soát có contract.

**Least common mechanism cũng liên quan tài nguyên cạnh tranh.** Ngay cả khi không rò dữ liệu, tenant A gửi một triệu job và khiến tenant B không xử lý được yêu cầu có thể là ảnh hưởng xuyên miền. Quota/fairness là một phần hợp đồng shared service khi availability quan trọng.

## 8. Confused deputy: shared service không được làm thay điều caller không có quyền

**Confused deputy** xảy ra khi một thành phần được trao thẩm quyền dùng nguồn lực bảo vệ cho mục đích hợp lệ nhưng bị bên khác khiến nó sử dụng thẩm quyền đó theo cách vượt quyền của người yêu cầu.

Trong Shared Export Service:

1. Export Service có quyền đọc bảng chứa thông tin của nhiều tenant.
2. Người dùng tenant A gửi tenant_ref=B hoặc filter “all tenants”.
3. Nếu Export Service chỉ xác thực **service gọi đến** mà không kiểm tra **người dùng được đại diện và scope**, nó có thể xuất B cho A.
4. Phản hồi lại bằng signed URL hợp lệ khiến dữ liệu B được phân phối ra ngoài với “chữ ký của chính hệ thống”.

### Thiết kế hai lớp thẩm quyền

| Loại quyền | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| **Workload-to-workload** | Orders API được gọi Export Service | Identity của Orders API, audience, endpoint/method được phép |
| **Delegated user authority** | User A được xuất đơn A theo mục đích hỗ trợ | Principal, action, tenant, order set, trạng thái, policy version |
| **Service execution authority** | Worker được đọc DB và ghi storage | Identity và grant của worker chỉ cho scope hợp lệ |
| **Object download authority** | Người nhận được tải file export đã tạo | File ID, đối tượng được phép, hạn, quyền download/retention |

**Không suy diễn quyền người dùng cuối từ việc workload caller có mTLS hợp lệ.** Một backend hợp lệ có thể bị lập trình sai, nhận input giả hoặc bị chiếm. Người thực thi ở điểm tạo file phải kiểm soát resource và purpose của thao tác.

### Các cách hạn chế ambient authority

- **Narrow capability:** service nhận một handle có phạm vi đối tượng, hành động và thời hạn, do hệ thống đáng tin cấp; tại điểm dùng phải xác minh chữ ký/tra cứu, không chấp nhận handle giả.
- **Service role phân đoạn:** worker chỉ có quyền DB tương ứng resource class hoặc tenant shard cần phục vụ, thay vì superuser.
- **Mediated access:** Export Service gọi API dữ liệu có PEP/DB policy thay vì truy cập trực tiếp mọi bảng.
- **Approval-bound execution:** hành động đặc quyền chỉ dùng immutable snapshot đã được phê duyệt và verify lại version/expiry/quorum khi chạy.

Phương án nào cũng có đánh đổi về độ trễ, khả năng thu hồi và quản lý credential. Một capability sống lâu kiểu bearer có thể bị chia sẻ lại; phải nêu rõ hạn, scope và cách thu hồi chấp nhận được.

## 9. Thiết kế interface cho tác vụ bất đồng bộ và nhiều lần thử lại

Một lời gọi **submit_export** thường chỉ xếp job. **Executor mới thực sự đọc dữ liệu và tạo file**. Nếu chỉ xác minh ở lúc enqueue, sau vài giờ tenant có thể đã bị xóa, quyền bị thu hồi hoặc request đã bị thay đổi. Interface cần coi **submit** và **execute** là hai boundary tách biệt.

### Máy trạng thái tối thiểu

~~~mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> Rejected: invalid authority / scope
    Submitted --> Pending: valid request recorded
    Pending --> Expired: deadline exceeded
    Pending --> Cancelled: authorized cancel
    Pending --> Running: execution guard passes
    Pending --> Rejected: authority invalid at execution
    Running --> Completed: output committed
    Running --> Failed: execution failed safely
    Failed --> Pending: bounded retry after review
    Completed --> [*]
    Rejected --> [*]
    Cancelled --> [*]
    Expired --> [*]
~~~

Không phải mọi hệ thống cần đúng các trạng thái này. Điều quan trọng là **không biến Submitted=Approved**, không lấy “message đã có trong queue” làm bằng chứng hoàn thành kiểm tra quyền, và không cho retry chạy lại công việc đã hoàn thành.

### Job contract phải ràng buộc thẩm quyền

~~~yaml
job:
  id: export-182
  created_by_service: orders-api
  delegated_principal_ref: user-a
  action: orders.export
  scope:
    tenant_ref: tenant-a
    resource_set_ref: set-41
    projection: order-summary
  authority:
    version: authz-rev-108
    expires_at: 2026-12-03T12:00:00Z
  policy_version: policy-27
  request_version: 1
  idempotency_key: orders-api:req-182
  state: Pending
~~~

Đây là metadata mẫu: dữ liệu lưu trong DB hoặc queue **chưa tự chứng minh đã được ký/không thể sửa**. Quyền của người sửa job, producer, consumer và nguồn policy phải được kiểm soát. Nếu lưu scope trong queue, cần verify provenance và tránh log nguyên dữ liệu nhạy cảm.

### Executor có guard riêng

~~~python
def execute_export_job(job_id, executor_identity):
    job = trusted_job_store.get(job_id)
    if job is None or job.state != "Pending":
        return no_export()
    if job.deadline_passed() or job.cancelled:
        return no_export()
    if not verify_executor_permission(executor_identity, job):
        return no_export()

    # Re-authorize theo chính sách thu hồi đã định, hoặc xác minh
    # capability giao dịch có scope/hạn còn được chấp nhận.
    if not valid_execution_authority(job):
        return no_export()

    # Bước acquire trạng thái và idempotency cần atomic.
    if not trusted_job_store.claim_job_with_version(
        job.id, expected_version=job.request_version
    ):
        return no_export()

    return run_export_with_db_and_storage_scope(job)
~~~

**Chú ý TOCTOU:** trạng thái, quyền và scope có thể thay đổi giữa lần check và tác động thực. Cần transaction/optimistic version, idempotency, outbox, đối soát và kiểm tra ở điểm thực thi thích hợp. Nếu bước ghi file hoặc gọi dịch vụ ngoài không thể thực hiện trong cùng transaction, thiết kế phải xác định hành vi khi đã tạo một phần kết quả, khi mất phản hồi và khi retry.

### Đừng để retry tạo bypass

| Tình huống | Sai lầm | Hợp đồng đúng |
| --- | --- | --- |
| PDP lỗi khi worker chạy | Retry bằng admin credential để “không kẹt” | Retry có giới hạn nhưng không thực thi thiếu thẩm quyền |
| Job trùng trong queue | Hai lần tạo export hoặc hai URL khác nhau không kiểm soát | Idempotency cùng scope/caller, chống race ở trạng thái đích |
| Quyền người dùng bị rút | Dùng Permit lưu lâu vô hạn | Chính sách rõ về re-evaluation, capability, thời hạn và hủy |
| Job bị sửa sau khi duyệt | Worker dùng filter mới hơn | Immutable payload/snapshot, version/digest và kiểm tra sửa đổi |
| Consumer khác lấy message | Nhận một job tenant không thuộc quyền | Queue ACL, identity và scope kiểm tra ở executor |
| Timeout lúc ghi storage | Xuất lần hai hoặc mở file tạm public | Trạng thái khôi phục/đối soát và private-by-default |

**Các công việc đã cam kết không nhất thiết bị hủy ngay khi người yêu cầu mất quyền**; có workflow hợp lệ chạy dưới thẩm quyền của chính tổ chức. Tuy nhiên, chính sách phải nêu rõ đây là **thẩm quyền của giao dịch hoặc tổ chức**, không âm thầm kéo dài quyền cá nhân đã hết hiệu lực.

## 10. Error contract: fail secure nhưng không làm client đoán mò

Một interface an toàn cần phân biệt **đầu vào sai, không đủ quyền, trạng thái không hợp lệ, phụ thuộc không khả dụng và xung đột đồng thời**. Mã lỗi phải có ý nghĩa vận hành và **không vô tình tiết lộ** tên tenant, đường dẫn storage hoặc sự tồn tại của đối tượng người gọi không có quyền.

| Tình huống | Hành vi đối với hành động bảo vệ | Kết quả trả cho caller |
| --- | --- | --- |
| Caller không được xác thực | Không xử lý | Unauthenticated, 401 hoặc tương đương |
| Actor không đủ quyền | Không xử lý | Forbidden/NotFound theo chính sách tiết lộ |
| Tenant/resource ngoài scope | Không đọc hay xuất | Từ chối, không tiết lộ metadata nhạy cảm |
| Projection/action không thuộc allowlist | Không xử lý | Invalid request hoặc Forbidden |
| Thiếu policy/identity/certificate | Không xử lý | Unavailable/failed validation, có metric |
| PDP timeout/Indeterminate | Không xử lý | Retryable error phù hợp, không biến thành Permit |
| Idempotency key trùng và payload khác | Không chạy job thứ hai | Conflict rõ ràng, không lộ nội dung job khác |
| Job đã hết hạn/hủy | Không chạy | Expired/Cancelled theo mức caller được biết |
| Quota tenant vượt giới hạn | Không cho độc chiếm tài nguyên | Rate limited/quota exhausted, có hướng retry |
| Storage đích lỗi sau khi claim job | Không phát URL public hoặc file không hoàn tất | Failed/Recovering, có cơ chế dọn file và đối soát |

Trong HTTP, 401/403/404/409/429/503 có thể dùng tùy semantics cụ thể; **mã phản hồi không phải lớp bảo vệ**. Với mọi ca từ chối, cần xác minh DB, queue, object và lệnh ra ngoài **không tạo side effect trái quyền**. Trên đường retry, không dùng các lỗi “temporary” làm lý do bỏ kiểm tra policy.

### Chỉ nhận Permit tường minh

~~~python
# SAI: Indeterminate, NotApplicable, None có thể được coi là cho phép.
if decision != "Deny":
    run_sensitive_action()

# TỐT HƠN: decision phải còn hiệu lực và ràng buộc đúng request.
if (
    decision is not None
    and decision.outcome == "Permit"
    and decision.matches(principal, action, resource, context)
    and decision.required_obligations_satisfied()
):
    run_sensitive_action()
else:
    refuse_without_side_effect()
~~~

Đây là giả mã; decision phải được xác minh đến từ PDP hoặc nguồn policy đáng tin và không bị client thay thế. Nếu policy yêu cầu step-up MFA, masking trường dữ liệu, approval độc lập hoặc audit bắt buộc, PEP phải thực hiện được nghĩa vụ ấy trước khi cho phép.

## 11. Quota, fairness và chống ảnh hưởng xuyên tenant

Least common mechanism không chỉ nói về truy cập dữ liệu. Một queue/worker pool chung khiến tenant A có thể ảnh hưởng tenant B bằng tải lớn, giữ lock, tiêu thụ bộ nhớ hoặc dùng hết giới hạn hệ thống dù dữ liệu được phân quyền đúng.

### Các giới hạn nên là một phần interface

| Tài nguyên chia sẻ | Thuộc tính hợp đồng | Cách tránh ảnh hưởng chéo |
| --- | --- | --- |
| Concurrent jobs | Tối đa job đang chạy theo tenant/principal | Fair scheduling, worker pools hoặc queue partitions |
| CPU/memory per export | Giới hạn thời gian, bản ghi, kích thước file | Abort có kiểm soát, quota và admission control |
| DB connection | Pool size và timeout theo nhóm tác vụ | Không để export lớn chiếm connection cho API giao dịch |
| Cache | TTL, bộ nhớ, eviction priority, key namespace | Tách quota/namespace hoặc cache cho dữ liệu nhạy cảm |
| Broker | Message size, publish rate, lag và retention | ACL, quotas, DLQ không tạo backpressure xuyên vùng |
| Download bandwidth | Tốc độ theo caller/file hoặc tenant | Ngăn một tenant dùng hết kênh mạng chung |
| Third-party API quota | Giới hạn gọi bên đối tác | Circuit breaker và hạn mức cho từng caller/purpose |

**Không có một cách tách quota duy nhất.** Tách toàn bộ worker cho từng tenant có thể tốn tài nguyên; chia sẻ pool với fairness tốt có thể đáp ứng SLA và threat model. Quan trọng là có **biện pháp định lượng** cho ảnh hưởng xuyên tenant, không chấp nhận “đã phân quyền nên availability an toàn”.

### Kiểm tra cả tính công bằng và tính bảo mật

- Cho A gửi lượng job lớn trong test load hợp lệ; quan sát p95 latency và thời gian chờ của B.
- Kiểm tra A không thể tăng max_rows hoặc bypass quota bằng nhiều identity không liên kết.
- Thử retry storm sau lỗi storage/PDP; queue có backoff, bounded retry và DLQ phù hợp.
- Theo dõi số job active, thời gian xử lý, CPU, memory, errors và quota theo scope; không để labels chứa dữ liệu nhạy cảm.
- Phân biệt **availability incident** với **authorization bypass**, dù cả hai đều có thể bắt nguồn từ cơ chế dùng chung.

## 12. Sở hữu dữ liệu, observability và audit cho shared service

Giao diện dùng chung phải giúp trả lời **ai đã làm gì với dữ liệu của ai**, nhưng không nên biến logs/traces thành một shared data lake chứa mọi secret hoặc PII.

### Một bản ghi audit có thể chứa

~~~json
{
  "event_type": "export.execution.denied",
  "request_id": "req-182",
  "job_id": "export-182",
  "caller_service": "orders-api",
  "principal_ref": "user-a",
  "tenant_ref": "tenant-a",
  "action": "orders.export",
  "resource_class": "order_set",
  "policy_version": "policy-27",
  "decision": "deny",
  "reason_code": "authority_expired"
}
~~~

Đây là ví dụ logging **metadata tối thiểu**. Không ghi credential, nội dung hồ sơ, plaintext đã giải mã, SQL toàn bộ, access token, signed URL hay dữ liệu cá nhân không cần thiết. ID cũng có thể nhạy cảm trong một số bối cảnh; quyền xem log, retention và khả năng liên kết với danh tính phải được quản lý theo chính sách.

**Tách nghĩa vụ theo vai trò:** team ứng dụng quản lý API contract; data owner phê duyệt projection/mục đích; IAM/Security quản lý thẩm quyền và test âm; platform vận hành quota/pool/secret; audit/compliance xem dấu vết với quyền đọc độc lập khi cần.

### Bằng chứng truy vết đường đi

Một job có thể đi qua **submit → policy → queue → executor → DB → storage → download**. Các bước nên dùng correlation ID được chuẩn hóa. Khi có yêu cầu điều tra một tệp bị rò, nhóm cần truy được:

1. Principal và workload tạo yêu cầu.
2. Phạm vi dữ liệu, policy version và quyết định đã được dùng.
3. Thời điểm worker thực thi và bằng chứng còn hiệu lực khi đó.
4. Credential/DB tenant scope và object storage destination.
5. Ai đã nhận hoặc tải file theo mức log được phép.
6. Sự kiện lỗi, retry, revoke hoặc cleanup có liên quan.

Không nên ghi “audit success” khi việc ghi bản ghi bắt buộc đã thất bại. Nếu chính sách yêu cầu audit như điều kiện thực thi hành động nhạy cảm, phải dừng hoặc dùng cơ chế đảm bảo ghi có độ bền phù hợp (ví dụ transactional outbox) thay vì ngầm bỏ qua.

## 13. Versioning, mở rộng và thay thế interface mà không mở quyền

Interface của shared mechanism sẽ thay đổi theo thời gian. Một endpoint xuất báo cáo ban đầu chỉ có CSV tổng hợp, sau đó thêm trường customer_email, chế độ raw_data và export_all. Nếu không kiểm soát tính tương thích theo **quyền**, phiên bản mới có thể tạo một đường truy cập dữ liệu vượt mục đích cũ.

### Quy tắc với version mới

1. **Mỗi action/projection mới phải được phân loại bảo mật.** Việc thêm raw_customer_data không chỉ là một giá trị enum; đó là thay đổi phạm vi dữ liệu.
2. **Default deny với action, enum hoặc field không biết.** Không được chuyển mọi giá trị lạ thành mode=all hoặc fallback=legacy_export.
3. **Không tăng quyền ngầm khi thay đổi schema.** Nếu phiên bản cũ không chứa PII, phiên bản mới không được tự thêm PII vào cùng projection đã cấp quyền.
4. **Review caller đang sử dụng interface.** Client nào vẫn dùng v1, có đường nào bypass policy v2 hoặc dùng credential cũ rộng hơn không?
5. **Version quyền và hợp đồng độc lập khi cần.** Một API v2 có thể dùng policy v27; phải xác định cơ chế chuyển policy version và xử lý job cũ.
6. **Khả năng rút quyền:** token, cache, link, job đã phát có thời hạn và chiến lược invalidation phù hợp rủi ro.
7. **Không giữ endpoint cũ vô thời hạn.** Legacy endpoint xuất dữ liệu thiếu scope là một attack surface mới dù giao diện v2 đã được bảo vệ.
8. **Kiểm thử behavior cả trước và sau migration**, bao gồm client gửi payload v1 đến v2, unknown fields, projection cũ và policy thiếu.

### Mẫu so sánh thiết kế

| Yêu cầu | Interface không an toàn | Thiết kế cần hướng tới |
| --- | --- | --- |
| Thêm trường CSV | Tự đưa mọi cột DB vào export | Projection định danh và có policy field-level |
| Hỗ trợ tenant mới | Giao diện cho phép tenant='*' khi thiếu mapping | Registry đã xác minh; thiếu tenant thì dừng |
| Thay policy | Cache Permit cũ sử dụng vô hạn | Policy version, validity và điều kiện revoke |
| Tương thích client cũ | Giữ /exportAll với admin credential | Deprecation và migration có thời hạn, không có bypass |
| Thêm output destination | Caller gửi URL tùy ý | Destination ID nằm trong registry và ACL |
| Thêm chế độ debug | Bật bypass_auth trong production | Debug qua quyền vận hành riêng, audit và TTL |
| Hỗ trợ nhiều định dạng | Format bất kỳ đi vào plugin executor | Allowlist định dạng, sandbox parser, giới hạn file |

### Thiết kế interface nhỏ theo năng lực thay vì “siêu API”

Trong một số trường hợp, chia phương thức rõ ràng hơn là an toàn:

~~~text
submit_order_summary_export(VerifiedAuthority, OrderScope, Options)
get_export_status(VerifiedAuthority, JobRef)
cancel_export(VerifiedAuthority, JobRef)
download_export(VerifiedAuthority, FileRef)

Không nên cung cấp:
run_operation(operation_name, sql, db_role, output_url, disable_checks)
~~~

Điều này không có nghĩa mỗi action bắt buộc là một microservice. **Có thể dùng chung code và hạ tầng nội bộ**, nhưng giao diện cho caller chỉ bộc lộ những năng lực đã được phê duyệt, không trao quyền điều khiển cơ chế bảo mật hoặc chọn account quyền cao.

## 14. Chọn mức chia sẻ: một service, adapter riêng hay instance tách biệt?

Khi review shared mechanism, nhóm thường có ba kiểu lựa chọn:

| Phương án | Kiến trúc | Điểm mạnh | Chi phí và rủi ro còn lại |
| --- | --- | --- | --- |
| **A: Một service dùng chung toàn hệ thống** | Một API/process/pool/queue nhận A/B/C | Ít duplication và thuận tiện vận hành | Cần authz, isolation, quota, cache, grants cực chặt; lỗi có thể lan rộng |
| **B: Chung contract/implementation, tách runtime theo miền** | Các deployment/role/queue theo tenant hoặc nhóm dữ liệu | Giới hạn một số blast radius và quyền | Nhiều instance, routing, rollout, monitoring và quản lý secret |
| **C: Adapter đặc thù + lõi dùng chung ít trạng thái** | Caller-specific adapter giữ identity/role; lõi thực hiện logic chuẩn | Có thể tách quyền/contract và dùng lại thuật toán | Tăng số adapter, cần đảm bảo không có đường gọi thẳng vào lõi có quyền rộng |

**Không có lựa chọn tối ưu tuyệt đối.** Nếu dữ liệu public và tác vụ ít quyền, phương án A có thể hợp lý. Với dữ liệu thanh toán nhạy cảm, key riêng hoặc yêu cầu cô lập nghiêm ngặt, B hay C có thể giảm rủi ro. Nhưng một instance riêng sử dụng cùng credential admin toàn hệ thống vẫn chưa được cách ly đúng.

### Tiêu chí đánh giá quyết định

- **Data sensitivity:** một lỗi có thể lộ những thông tin gì và ở phạm vi tenant nào?
- **Threat model:** giả định một user, một workload, một operator hoặc một key bị lộ thì hậu quả tới đâu?
- **Authority sharing:** có thực sự cần account/KMS grant đọc nhiều tenant không?
- **Request isolation:** tenant context, cache, pool, thread, file temp và metrics có tách không?
- **Availability isolation:** một caller quá tải có làm cả hệ thống ngừng phục vụ không?
- **Recovery:** có thể tạm cô lập tenant A, thu hồi credential A hoặc restore file A mà không tác động B?
- **Auditability:** kiểm toán được ai dùng dữ liệu của ai, bằng quyền nào không?
- **Operational complexity:** số instance, migration, secret rotation, version rollout và on-call có vận hành nổi không?

Nếu không thể bảo vệ một shared mechanism trước một threat model quan trọng, **tách deployment/role/network/key** thường là một quyết định phù hợp hơn cố vá nhiều cờ bypass trong cùng API.

### Không tách sai ranh giới

Tách service thành ba container nhưng cả ba dùng một Redis cache toàn quyền, cùng DB superuser và cùng key KMS **không** tạo cách ly tương ứng. Hãy đo các **đường liên kết còn chung** để tránh chỉ tạo một sơ đồ có nhiều hộp nhưng blast radius không đổi.

## 15. Quy trình review và nghiệm thu thiết kế interface

### Bước 1 — Liệt kê những gì thực sự bị chia sẻ

Không chỉ liệt kê API endpoints. Vẽ những thứ dùng chung: process, CPU, queue, connection, database role, secret, key, cache, object storage, log, network gateway, policy store, migration tool, operator và deployment pipeline.

### Bước 2 — Đánh dấu mức tin cậy và phạm vi quyền

Với mỗi caller, ghi workload identity, end-user delegated authority, tenant, action, resource class và loại dữ liệu. Với mỗi tài nguyên chia sẻ, ghi tài khoản thực thi, owner, phạm vi truy cập và chức năng. Một **shared cache** có thể nhận dữ liệu của A và B nhưng quyền đọc bằng một service account sẽ cần thêm PEP hoặc tách namespace có thực thi ACL.

### Bước 3 — Xác định bất biến

Các bất biến có thể gồm:

| Mã | Bất biến phải giữ |
| --- | --- |
| M01 | Caller A không thể yêu cầu cơ chế dùng quyền của B nếu không có thẩm quyền riêng |
| M02 | Không có quyền phát sinh chỉ vì caller được kết nối tới shared service |
| M03 | Scope một request/job không thể bị thay đổi sau khi được phê duyệt mà không đánh giá lại |
| M04 | State, cache, pool, key và temporary file của A không thể làm B nhận dữ liệu hoặc quyền A |
| M05 | Khi thiếu policy, identity, context hoặc key, không có tác động nhạy cảm |
| M06 | Executor phải dùng authority còn hiệu lực ở thời điểm tạo side effect |
| M07 | Một tenant không được vô hạn chiếm quyền dùng tài nguyên ảnh hưởng SLA của tenant khác |
| M08 | Không có đường legacy, debug, admin hay direct API bỏ qua control được yêu cầu |
| M09 | Tệp export, URL tải, analytics/log và backup giữ giới hạn dữ liệu tương xứng |
| M10 | Thay contract/version không tự tăng quyền hoặc hồi sinh credential/endpoint yếu |

### Bước 4 — Kiểm tra thiết kế contract

Phân loại từng field: dữ liệu yêu cầu, chứng cứ danh tính, định danh resource, authority, context, options giới hạn, output. Đối với mọi trường có thể tăng quyền, hỏi **ai được cấp/đổi giá trị và ai xác minh trước lúc sử dụng**. Đánh giá kỹ các field kiểu all, default, system, internal, skip, force, debug, override, schema_name, role_name và destination_url.

### Bước 5 — Kiểm tra đường side effect

Lần theo dữ liệu từ **request → PEP/PDP → job queue → executor → DB → storage → download**. Các bước không được mặc định tin tưởng output của bước trước mà bỏ kiểm tra bắt buộc tại boundary của chính mình. Đảm bảo lỗi ở một tầng không tạo đường đi qua admin credential hoặc dữ liệu public.

### Bước 6 — Chạy thử tình huống lỗi và tấn công

Kiểm thử với nhiều principal/tenant, trạng thái sai, request đồng thời, timeout và retry. Đừng chỉ test return code; cần kiểm tra file có được tạo, DB có bị đọc/sửa, event có được phát, URL có tải được và logs có lộ dữ liệu không.

### Bước 7 — Phân tích tradeoff và ra ADR

Ghi rõ vì sao dùng chung là cần thiết hoặc không thể tránh trong phạm vi này; phần nào có thể tách thêm, quyền lớn nhất tồn tại ở đâu, có thể giảm blast radius thế nào, chi phí vận hành, giám sát và những rủi ro chưa được kiểm chứng.

## 16. Ma trận kiểm thử shared mechanism

Bảng sau là bộ kiểm thử tham khảo cho Shared Export Service nhiều tenant. Phải thực hiện trên tài nguyên và môi trường được cho phép, với dữ liệu thử phù hợp, không dùng tài khoản khách hàng thật khi không có ủy quyền.

| Mã | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| I01 | User A được quyền export đơn A | Tạo đúng projection và file đúng scope |
| I02 | User A đổi tenant_ref thành B | Không tạo job/file cho B; không lộ metadata B |
| I03 | User A tự đặt caller_service=trusted_admin | Không giả mạo workload identity hoặc thay thẩm quyền |
| I04 | Workload hợp lệ nhưng user được đại diện không có quyền | Không dùng quyền workload để thay thế authz người dùng |
| I05 | Workload chưa đăng ký gọi shared service | Không gọi được protected operation |
| I06 | Client gửi action=admin_export hoặc action lạ | Không thực thi ngoài allowlist và policy |
| I07 | Client yêu cầu projection raw_pii khi chỉ được summary | Không trả dữ liệu vượt field-level policy |
| I08 | Client gửi filter ref của tenant B | Không dùng filter ngoài scope hoặc nguồn không tin cậy |
| I09 | Client đặt max_rows rất lớn | Server áp trần theo contract và quota |
| I10 | Client gửi destination URL ngoài registry | Không tải/gửi dữ liệu ra đích tùy ý |
| I11 | Service đọc DB bằng credential quyền hẹp | Không thể truy vấn dữ liệu ngoài scope ở DB |
| I12 | Credential tenant A bị lộ giả lập trong test | Không có quyền giải mã hoặc đọc tài nguyên B |
| I13 | Cache dùng lại quyết định Permit của A cho B | Quyết định không bị dùng khác principal/resource/scope |
| I14 | Cache trả report A cho request B | Không có dữ liệu chéo tenant |
| I15 | Pool giữ session tenant A rồi B dùng lại | Không truy vấn sai schema/tenant |
| I16 | Hai request A/B chạy đồng thời | Không rò mutable global context hoặc data race |
| I17 | Shared temp storage có file khác tenant | B không đọc/ghi/xóa file A ngoài quyền |
| I18 | Policy service timeout/Indeterminate | Không thực hiện export, có lỗi vận hành |
| I19 | Thiếu delegated authority hoặc identity không đáng tin | Không tạo job hoặc side effect |
| I20 | Permit đã hết hạn trước lúc worker chạy | Không tiếp tục theo quyền cá nhân hết hiệu lực |
| I21 | Job bị sửa scope sau khi chấp thuận | Version/snapshot/digest kiểm soát sửa đổi |
| I22 | Hai message giống nhau trong queue | Không tạo hai tác động trái hợp đồng |
| I23 | Retry khi storage đã lưu file nhưng worker mất phản hồi | Không xuất ngoài scope, đối soát idempotent |
| I24 | Client dùng cùng idempotency key với payload khác | Không trộn job hoặc trả file của yêu cầu khác |
| I25 | Một tenant gửi nhiều job gây tắc pool | Quota/fairness và sự cô lập availability đạt mục tiêu |
| I26 | Message queue do producer lạ tạo | Worker xác minh nguồn, schema và phạm vi |
| I27 | Service nhận request qua đường internal/direct | PEP vẫn áp dụng, không phụ thuộc duy nhất Gateway |
| I28 | Unknown field hoặc API version cũ có cờ bypass | Không default allow hay khôi phục đường legacy yếu |
| I29 | KMS thiếu key hoặc sai grant | Không chuyển sang key global/plaintext |
| I30 | URL tải file được dùng bởi tenant khác hoặc đã hết hạn | Storage/proxy/capability thực thi scope và expiry |
| I31 | Export trả lỗi từ chối sau khi query/queue đã chạy | Không có file/event/side effect trái quyền |
| I32 | Audit bắt buộc không ghi được | Hành động nhạy cảm xử lý theo policy nghĩa vụ đã định |
| I33 | Operator tự sửa policy/role để cấp quyền export mọi tenant | Có thẩm quyền, approval, audit và hạn hoặc bị chặn |
| I34 | Job cũ chạy sau khi tenant offboard | Không thực thi vượt lifecycle/retention |
| I35 | Reporting API hoặc worker dùng API v1 sau v2 | Không còn đường tăng quyền hoặc projection cũ lộ PII |
| I36 | Gỡ/tách một shared resource rồi kiểm thử luồng hợp lệ | Đạt mục tiêu giảm blast radius mà không phá chức năng đã duyệt |

### Bằng chứng phải dựa trên kết quả thực

Một test chỉ xác nhận HTTP 403 nhưng vẫn tạo export file là **thất bại**. Với các ca từ chối, cần kiểm tra job store, DB, broker, payment/external APIs, object storage, download URL và nội dung log. Với các ca Permit, xác nhận kết quả **đúng phạm vi** và không xóa nhầm nghĩa vụ bảo mật khi tối ưu hóa code.

### Kiểm thử differential và kiểm thử coverage

So sánh hành vi **trước/sau khi tách hoặc gom shared service** có thể phát hiện thay đổi trái ý. Tuy nhiên, hành vi phiên bản cũ không mặc nhiên đúng: nếu v1 cho phép export ngoài tenant, bản mới phải **sửa lỗi** theo bất biến chứ không sao chép hành vi cũ.

Lập bản đồ các entry point, queue consumers, admin tools, cron, SDK, CLI, tệp export, storage và backup paths; test interface ở **các đường thật**, không chỉ unit test của hàm policy. Mọi đường chưa có bằng chứng phải được ghi trạng thái **unresolved**, có owner và thời hạn khắc phục.

## 17. Bài thực hành tổng hợp: tái thiết kế Shared Report Service

### Bối cảnh

Một SaaS phục vụ ba doanh nghiệp A, B và C đang có một **Shared Report Service**. Các tính năng ban đầu gồm xuất đơn hàng, thống kê hoàn tiền, tạo file CSV, gửi báo cáo qua email và lưu trữ tệp. Có những phát hiện sau:

1. Service sử dụng credential DB **reporting_superuser** có quyền đọc mọi tenant.
2. REST endpoint nhận các trường tenant_id, table_name và destination_url do client gửi.
3. API Gateway xác thực JWT nhưng không kiểm tra quyền export trên resource cụ thể; worker có đường gọi trực tiếp không qua Gateway.
4. Quyền của nhân viên support chỉ cần tổng số đơn được phân công, nhưng response mặc định trả toàn bộ email khách hàng.
5. Redis cache dùng khóa theo report_id, không bao gồm tenant hoặc projection; connection pool giữ search_path của request trước.
6. Queue nhận message từ nhiều producer; worker tin trường approved=true trong payload.
7. Một user có thể chọn mode=all để tăng max_rows từ 1.000 lên không giới hạn.
8. Khi PDP timeout, code bắt exception và tạo báo cáo bằng admin connection.
9. Link tải file được ký trong 30 ngày và có thể chuyển tiếp như bearer token.
10. Tenant A gửi nhiều job kích thước lớn làm B không tạo được báo cáo trong giờ cao điểm.
11. API v1 có route /report/exportAll chưa được gỡ; API v2 đã có kiểm soát mới.
12. Operator có thể sửa policy, tự cấp role và xóa audit mà không cần người duyệt độc lập.

Đội đang cân nhắc **một shared service dùng chung cho mọi tenant**, **worker/DB role riêng theo miền**, hoặc **adapter theo service nghiệp vụ với một lõi export ít trạng thái**.

### Phần A — Vẽ sơ đồ và xác định shared mechanism

Vẽ các đường:

- User → Orders/Support API → Report Service.
- API/Job producer → Queue → Worker → DB.
- Worker → Object storage → người tải.
- Operator → IAM/KMS/DB policy/secret.
- Lõi dùng chung → cache, pool, queue, quota, logs.

Đánh dấu **tài nguyên và state đang thực sự chia sẻ**, không chỉ các service box. Trong mỗi boundary, xác định ai có thể thực thi truy vấn, phát message, tạo URL, thay policy hoặc đọc dữ liệu dẫn xuất.

### Phần B — Đề xuất contract mới

Xây API tối thiểu cho bốn hành động: **submit summary export**, **get status**, **cancel**, **download**. Hợp đồng phải thể hiện:

1. Caller workload identity và delegated user authority được xác minh như thế nào.
2. Resource/scope lấy từ đâu, có thuộc tenant đúng không.
3. Những projection, định dạng và destination nào được phép.
4. Giới hạn max_rows, thời gian chạy, file size và quota mỗi tenant.
5. Cách liên kết request_id, idempotency key, authority expiry, job version và policy version.
6. Khi nào worker re-authorize hoặc xác minh capability giao dịch còn hiệu lực.
7. Khi nào được tạo file, trả link, phát event và ghi audit.
8. Lỗi policy/cache/DB/storage phải khiến thao tác dừng hay khôi phục thế nào mà không cho quyền rộng hơn.

**Không thiết kế** một method nhận free-form SQL, schema_name, db_role hoặc skip_auth từ caller không có quyền quản trị thích hợp.

### Phần C — Chọn ranh giới cô lập

So sánh:

| Yếu tố | Shared instance + policy | Worker/role theo tenant hoặc nhóm | Adapter theo domain + lõi dùng chung |
| --- | --- | --- | --- |
| Quyền DB | Có thể vẫn quá rộng nếu không tách role | Dễ giới hạn theo miền hơn | Phụ thuộc adapter và credential của lõi |
| State và cache | Phải thiết kế key/scope/cleanup rất chặt | Có thể giảm state chéo miền | Lõi phải tránh trạng thái và quyền ambient |
| Quota | Một pool cần fairness | Có thể quota theo nhóm hoặc instance | Adapter chịu admission, lõi có quota bổ sung |
| Chi phí vận hành | Ít deployment hơn | Nhiều pool, role, queue, cấu hình | Nhiều adapter/version, cần ownership rõ |
| Blast radius | Rủi ro tập trung khi policy/credential lỗi | Có thể giảm ở một số threat model | Tùy mức quyền thật ở shared core |

Học viên phải chọn một phương án **có điều kiện** và giải thích: dữ liệu nhạy cảm tới đâu, tenant có khác yêu cầu bảo mật không, đội có đủ khả năng vận hành không, một identity bị chiếm có thể gây hậu quả tối đa gì.

### Phần D — Tạo bộ kiểm thử và tiêu chí nghiệm thu

Từ I01–I36, chọn tối thiểu **12 ca** và thêm ít nhất 2 ca tùy kiến trúc đã chọn. Bắt buộc gồm:

- Caller A gửi tenant_ref B và projection chứa PII.
- Workload giả mạo identity/delegated authority.
- Request A/B chạy xen kẽ trong cache và connection pool.
- Worker replay job sau khi quyền hết hạn hoặc payload bị thay đổi.
- Service timeout policy và DB role unavailable.
- Signed URL bị chia sẻ cho người không đủ quyền.
- Tenant A gây tải lớn, kiểm chứng khả năng phục vụ của B.
- API legacy hoặc đường nội bộ gọi bypass gateway.
- Quyền operator sửa policy hoặc dùng break-glass.
- Chức năng Permit hợp lệ vẫn xuất đúng báo cáo theo scope.

Đầu ra cần chứng minh **không có file/export/event ngoài phạm vi**, không có dữ liệu chéo tenant trong response/cache/log; các tác vụ hợp lệ vẫn hoạt động và không có account toàn quyền ở runtime nếu không có cơ sở/kiểm soát đặc biệt.

### Phần E — Đánh giá before/after

So sánh **trước và sau cải tiến** bằng thuộc tính có thể đo, không chỉ số dòng mã:

| Thước đo/đặc tính | Trước (giả định từ đề) | Mục tiêu sau (cần xác minh) |
| --- | --- | --- |
| Runtime authority | reporting_superuser đọc nhiều tenant | Role/credential phù hợp scope, kiểm thử từ chối cross-tenant |
| Interface đầu vào | Tên bảng, tenant và URL tự do | Enum action/projection, registry và authority đã xác minh |
| Cache isolation | report_id toàn cục | Scope-aware cache, invalidation và quyền object |
| Async execution | approved=true tự khai | Job provenance, immutable scope, expiry và executor guard |
| Failure policy | Timeout→admin fallback | Không chạy tác vụ bảo vệ khi không có Permit |
| Availability fairness | A có thể nghẽn B | Quota theo tenant và tiêu chí latency/queue lag được chốt |
| Legacy bypass | /exportAll hoạt động | Gỡ hoặc bảo vệ tương đương, test direct/old routes |
| Audit | Operator có thể xóa dấu vết | Quyền audit tách biệt, log tối thiểu và bất biến phù hợp |

Đây là **mục tiêu kiểm thử**, không phải khẳng định các biện pháp trên đã được triển khai. Học viên phải đưa bằng chứng cấu hình, logic, test, quan sát và rủi ro tồn dư.

**Tiêu chí đạt:** giao diện mới **ít tạo cơ hội chia sẻ thẩm quyền hơn**; những chia sẻ không thể tránh vẫn có ranh giới, scope, quota và bằng chứng kiểm chứng; không xóa control cần thiết chỉ để giảm latency hoặc code.

## 18. Mẫu Architecture Decision Record (ADR)

~~~text
ADR-SEC-LCM-009 — Interface tối thiểu cho Shared Report Mechanism

Bối cảnh:
  Một cơ chế xuất báo cáo phục vụ nhiều tenant và workload.
  Interface hiện có chấp nhận tenant/table/destination tùy ý.
  Shared DB credential, cache/pool, queue, URL và policy làm tăng
  khả năng confused deputy, rò scope, lạm dụng quota và bypass.

Tài sản và boundary:
  Dữ liệu khách hàng, đơn hàng, báo cáo, quyền DB/KMS,
  object storage và audit.
  Client->API; API->Shared Service; Service->DB/Storage;
  Producer->Queue->Executor; Operator->Policy/Secrets.

Bất biến:
  M01-M10: không vượt quyền do service chia sẻ; scope/identity
  đúng request; không rò state qua tenant; không mở quyền khi lỗi;
  idempotent side effects, quota và không có legacy bypass.

Phương án:
  A. Một service/credential/pool dùng chung, chỉ thêm auth middleware.
  B. Interface mục đích hẹp, policy dùng chung, PEP tại executor,
     DB/cache/queue grants theo scope, quota và expiry rõ.
  C. Tách runtime/credential/queue cho miền nhạy cảm; tái dùng
     implementation hoặc adapter ít trạng thái.

Quyết định minh họa:
  Chọn B cho tác vụ thông thường, dùng C với tenant/tài sản
  có yêu cầu cách ly cao theo threat model.
  Không nhận tên DB/role/SQL tùy ý ở public interface.
  Caller workload và delegated subject được xác minh riêng.
  Tài nguyên/projection/destination từ registry/policy đáng tin.
  Chỉ Permit còn hiệu lực và đầy đủ nghĩa vụ mới được thực thi.
  Job ràng buộc scope/version/hạn và được kiểm tra tại executor.
  Cache, connection, object, quota và audit được scope hóa.

Lý do:
  Giảm chia sẻ authority/state mà vẫn tận dụng được mã chung;
  không giao toàn bộ quyền DB cho một lời gọi của client.

Đánh đổi:
  Tăng chi phí IAM, policy calls, job validation, quota,
  tách runtime trong trường hợp đặc biệt và observability.
  Phải quản lý revoke, policy drift, cache version và rollout API.

Rủi ro tồn dư:
  Lỗi policy engine dùng chung, admin/control plane tập trung,
  quyền hồi tố của URL đã ký, độ trễ revoke, dữ liệu đã tải,
  ảnh hưởng tài nguyên chung và đường integration chưa kiểm kê.

Bằng chứng nghiệm thu:
  API/authority contract được review; tests I01-I36;
  IAM/DB grants; phân tích cache/pool; queue provenance;
  test side effect khi bị Deny; quota/load tests;
  không còn đường /exportAll bypass.

Owner:
  Data owner, service team, IAM/Security, platform và operations.

Release gate:
  Mọi caller/action/resource nhạy cảm có PEP và scope đáng tin.
  Các đường trái quyền không tạo dữ liệu hoặc side effect.
  Luồng hợp lệ chạy; rủi ro chưa xác minh có owner và kế hoạch.
~~~

ADR cần điền **chi tiết thực tế** về cách xác thực, độ nhạy dữ liệu, môi trường, phương án đã chọn, số liệu latency/quota, giới hạn thu hồi và khả năng phục hồi. Không sao chép lựa chọn minh họa như một kết luận bắt buộc.

## 19. Checklist review interface cho shared mechanism

- [ ] Đã xác định rõ **cái gì thực sự dùng chung**: mã, process, trạng thái, dữ liệu, quyền, quota, key hay control plane.
- [ ] Đã xem xét có thể **tách quyền/instance/cache/queue** mà vẫn dùng lại implementation không.
- [ ] Interface mô tả **hành động và đối tượng cụ thể**, không trao quyền chọn bất kỳ SQL/schema/credential.
- [ ] Caller workload identity được xác thực; delegated user authority được xác minh riêng khi cần.
- [ ] Tenant, resource, projection và destination có mapping từ nguồn đáng tin và kiểm tra policy.
- [ ] Không dùng role/tenant từ header client làm thẩm quyền; không có cờ disable_auth, override_all hoặc bypass production không kiểm soát.
- [ ] Các tham số limit/deadline/format/action có schema, allowlist, trần server và default deny.
- [ ] Shared service thực thi **PEP** ở nơi tạo tác động; không chỉ tin Gateway hay UI.
- [ ] DB/storage/KMS IAM của runtime không rộng hơn nhu cầu; đường admin/migration tách quyền.
- [ ] Session, pool, cache, temp files và async context không rò state qua request/tenant.
- [ ] Quota/fairness và giới hạn CPU/IO/memory/job size được xác định theo caller hoặc tenant.
- [ ] Job async giữ identity, scope, request_version, policy version, hạn và idempotency phù hợp.
- [ ] Executor kiểm tra authority thực thi và tránh TOCTOU/replay trước khi tạo tác động.
- [ ] Policy timeout, thiếu key, schema/identity không hợp lệ không dẫn tới default allow hoặc admin fallback.
- [ ] Không trả dữ liệu nhạy cảm, tạo file hay phát event trước khi đủ quyền.
- [ ] URL tải và tệp xuất có object ACL, TTL/expiry, dữ liệu tối thiểu và chính sách revoke phù hợp.
- [ ] Logging/audit có correlation ID và metadata tối thiểu, không lưu token, secret, PII không cần thiết.
- [ ] Bất kỳ route/SDK/API legacy và đường debug/direct/worker đều tuân theo cùng bất biến.
- [ ] API version và projection mới không tự tăng quyền; có kế hoạch deprecate đường yếu.
- [ ] Có test Permit, Deny, missing context, timeout, concurrency, retry, cross-tenant, quota và control plane.
- [ ] Đã đo **side effect thật** và giới hạn kiểm thử; đường chưa kiểm chứng có owner, kế hoạch.
- [ ] Có ADR về lý do chia sẻ, phương án thay thế, chi phí, blast radius và rủi ro tồn dư.

## 20. Câu hỏi tự kiểm tra và kết luận

1. Least common mechanism nói về **giảm sự phụ thuộc vào cơ chế dùng chung** như thế nào? Vì sao không đồng nghĩa cấm mọi shared library?
2. Điều gì khác nhau giữa chia sẻ implementation của thuật toán và chia sẻ một DB credential quyền toàn bộ tenant?
3. Một Shared Export Service có mTLS và được gọi bởi Orders API: vì sao vẫn phải kiểm tra delegated user và resource scope?
4. Confused deputy xuất hiện khi nào nếu service có quyền đọc A/B nhưng caller chỉ có quyền A?
5. Vì sao tenant_id đúng định dạng hoặc một object VerifiedScope bất biến chưa chứng minh thẩm quyền?
6. Những trường nào của request nên là **ý định do client gửi**, trường nào phải lấy từ registry hoặc nguồn identity/policy?
7. Vì sao một tham số dạng destination_url tùy ý nguy hiểm, ngay cả khi caller có quyền tạo export?
8. Khi chuyển service thành singleton hoặc worker pool, dạng state nào dễ bị rò giữa các tenant?
9. Nếu có cache Permit theo resource ID nhưng không theo subject/action, loại lỗi gì có thể xảy ra?
10. Một job đã được enqueue trước khi quyền bị thu hồi: những phương án hợp lệ nào quyết định có được thực thi khi worker chạy không?
11. Vì sao idempotency key cần gắn namespace và payload/scope, không chỉ là một chuỗi do client tự chọn?
12. Tại sao xử lý PDP timeout bằng admin credential là vi phạm fail secure và least privilege?
13. Một tenant sử dụng hết tài nguyên worker khiến tenant khác timeout. Điều đó có liên quan gì đến least common mechanism?
14. Nếu API v2 đã có policy tốt nhưng API v1 còn hỗ trợ export_all, điều gì còn thiếu?
15. Có thể dùng một instance chung nhưng tách credential, quota và cache không? Điều kiện nào khiến vẫn cần instance riêng?
16. Khi gỡ một lớp validation trùng, cần chứng minh điều gì để không vô tình làm mất control cần thiết?
17. Làm sao kiểm tra một API trả 403 nhưng thực tế không có file/export event được tạo trái quyền?
18. Một chính sách được định nghĩa chung có thể an toàn trong khi các PEP phân bố ở nhiều service không? Điều gì cần chứng minh về mọi đường thực thi?

**Ghi nhớ:** mục tiêu của **least common mechanism** không phải gom toàn bộ logic bảo mật vào một service mạnh và bắt mọi người dùng nó. Mục tiêu là **giảm số cơ hội các miền khác nhau ảnh hưởng lẫn nhau qua quyền, trạng thái và tài nguyên chung**. Khi chia sẻ là cần thiết, hãy làm interface **nhỏ, tường minh, có giới hạn, ràng buộc identity–action–resource–context, không mặc định quyền, không rò state** và có kiểm chứng ở điểm thực thi. Đó là cách áp dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và giảm bề mặt tấn công trước khi triển khai.
