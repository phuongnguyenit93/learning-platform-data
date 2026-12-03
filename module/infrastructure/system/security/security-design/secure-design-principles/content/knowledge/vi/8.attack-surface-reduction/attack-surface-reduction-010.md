# Kiểm tra attack surface sau thay đổi

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao một thay đổi nhỏ trong mã, cấu hình, hạ tầng hoặc tích hợp có thể làm **bề mặt tấn công (attack surface)** mở rộng ngoài phạm vi chức năng dự kiến.
2. Thiết lập **trạng thái nền (baseline)** và kiểm tra **chênh lệch (delta)** trước/sau thay đổi ở các điểm vào, luồng dữ liệu, danh tính, quyền và thành phần phụ thuộc.
3. Chỉ ra các **ranh giới tin cậy** mới hoặc thay đổi, đánh giá khả năng đi vòng qua xác thực, phân quyền và kiểm soát dữ liệu.
4. Tạo kế hoạch kiểm thử gồm kiểm tra cấu hình, kiểm chứng runtime từ nhiều vị trí, thử quyền âm và kiểm tra tác động phụ.
5. Đưa bằng chứng kiểm tra vào quy trình review, triển khai và giám sát sau phát hành; xử lý được phát hiện sai lệch hoặc rollback chưa đầy đủ.

## 1. Một thay đổi tính năng có thể mở thêm những gì?

**Attack surface** là tập hợp những điểm mà chủ thể bên ngoài hoặc thành phần đã bị chiếm quyền có thể tương tác với hệ thống, dữ liệu hoặc quyền hạn. Nó bao gồm nhiều thứ hơn các URL công khai: API nội bộ, listener mạng, webhook, worker, tài khoản dịch vụ, quyền cloud, kho tệp, dependency, giao diện quản trị và cơ chế cấu hình cũng là những phần của bề mặt tấn công.

Ví dụ, nhóm phát triển tính năng **xuất đơn hàng ra CSV**. Bản thay đổi chỉ thêm một nút “Xuất báo cáo” trên giao diện, nhưng để phục vụ nút đó, nhóm có thể đã:

- Thêm `POST /api/exports` và `GET /api/exports/{id}`.
- Thêm một worker đọc dữ liệu nhiều tenant và một queue nhận job.
- Cấp quyền đọc dữ liệu cho worker, quyền ghi vào object storage và quyền tạo URL tải.
- Cấp endpoint callback/webhook mới để nhận tín hiệu hoàn tất từ dịch vụ thứ ba.
- Bật tính năng `DEBUG_EXPORT=true` để chẩn đoán.
- Sửa ingress hoặc security group để một dịch vụ nền được gọi từ bên ngoài.
- Đưa thêm thư viện xử lý CSV và SDK cloud vào image.

Ngay cả khi chức năng nghiệp vụ đúng, mỗi thay đổi trên có thể mở đường truy cập mới. Một worker vô tình có quyền đọc tất cả tenant tạo ra **mức thiệt hại tiềm năng** khác với một endpoint chỉ trả báo cáo của người dùng hiện tại.

Vì vậy, câu hỏi review sau thay đổi không chỉ là **“tính năng mới có chạy không?”** mà còn là:

> **“Sau thay đổi, ai có thể tiếp cận thành phần nào, thực hiện hành động nào, với dữ liệu và quyền gì, qua những đường chưa tồn tại trước đây?”**

Trong module về nguyên tắc thiết kế an toàn, việc kiểm tra này kết nối **mặc định an toàn**, **đặc quyền tối thiểu**, **phòng vệ chiều sâu** và **xử lý lỗi an toàn**: chỉ mở đúng khả năng cần thiết, giữ kiểm soát độc lập tại mỗi ranh giới và từ chối thao tác nhạy cảm khi không chứng minh được quyền.

## 2. Khi nào phải kiểm tra lại attack surface?

Không nên chỉ rà soát bề mặt tấn công khi phát hành chức năng lớn. Những thay đổi sau thường đủ để yêu cầu kiểm tra:

| Nhóm thay đổi | Ví dụ | Điều có thể vô tình mở |
|---|---|---|
| **API và chức năng** | Thêm endpoint, đổi method, bật feature flag, thêm upload/export | Route thiếu phân quyền, dữ liệu có thể xuất hàng loạt, giao diện debug |
| **Triển khai và mạng** | Thêm LoadBalancer, Ingress, NodePort, DNS, security group, proxy | Listener nội bộ trở thành public, đường gọi đi vòng gateway |
| **Danh tính và IAM** | Đổi service account, policy, role, secret, trust relationship | Đọc nhiều tenant, quyền quản trị, danh tính ngoài tổ chức có thể assume role |
| **Dữ liệu** | Thêm bảng, search index, cache, object storage, bản sao báo cáo | Dữ liệu nhạy cảm xuất hiện ở vị trí chưa có chính sách truy cập tương đương |
| **Kết nối bên ngoài** | Thêm webhook, SaaS connector, egress tới API đối tác | Đầu vào giả mạo, gửi dữ liệu tới đích không được kiểm soát |
| **Phần mềm và runtime** | Nâng framework, thêm plugin/dependency, đổi base image | Route/daemon mới được bật mặc định, lỗ hổng ở dependency |
| **Quản trị và quan sát** | Thêm dashboard, health/metrics, profiler, remote debugging | Lộ nội dung cấu hình, dữ liệu vận hành, cổng điều khiển |
| **Khôi phục hoặc rollback** | Khôi phục snapshot, chuyển vùng, rollback Helm/IaC | Cấu hình cũ mở lại endpoint, quyền đã thu hồi hoặc listener không mong muốn |

Thay đổi **giảm** bề mặt tấn công cũng cần kiểm chứng: xóa một rule ingress chưa chắc làm listener biến mất; gỡ nút UI chưa chắc loại bỏ API; thay IAM role chưa chắc thu hồi token/phiên đã cấp trước đó.

### Định nghĩa phạm vi theo luồng, không chỉ theo file đã sửa

Nếu PR chỉ thay một file router nhưng tạo ra endpoint xuất dữ liệu, phạm vi review vẫn phải bao gồm **dịch vụ thực thi, cơ sở dữ liệu, hàng đợi, kho tệp và quyền tải**. Ngược lại, một PR không thay mã ứng dụng nhưng đổi `Service` từ `ClusterIP` sang `LoadBalancer` có thể là thay đổi bảo mật quan trọng nhất của đợt phát hành.

## 3. Lập baseline có thể so sánh

Một baseline là mô tả có bằng chứng về những khả năng đang tồn tại **trước** thay đổi. Cần biết **phiên bản, môi trường và thời điểm** của baseline; không so sánh cấu hình staging cũ với production mới rồi kết luận toàn bộ chênh lệch là do bản cập nhật.

### 3.1. Bảy nhóm cần ghi nhận

| Nhóm | Thuộc tính quan trọng | Nguồn bằng chứng |
|---|---|---|
| **Điểm vào HTTP/RPC** | Host, path, method, phiên bản API, người gọi được phép, handler | Router runtime, API specification, gateway/ingress |
| **Listener và đường mạng** | Giao thức, IP bind, port, nguồn/đích được phép, public/private | Tiến trình, socket, Service, firewall, security group, load balancer |
| **Danh tính và quyền** | Principal/workload identity, vai trò, action, resource, điều kiện, thời hạn | IAM policy, service account, DB role, secret manager |
| **Dữ liệu và bản sao** | Loại dữ liệu, nơi lưu, tenant, chính sách truy cập, thời hạn giữ | Sơ đồ dữ liệu, DB, cache, bucket, search index, export |
| **Luồng tích hợp** | Nguồn/đích, chiều kết nối, giao thức, xác thực, chữ ký, egress | Webhook configuration, queue/broker, proxy, DNS |
| **Thành phần phần mềm** | Artifact, dependency, plugin, daemon, image, quyền runtime | SBOM/danh mục dependency, manifest/image và runtime |
| **Điểm quản trị** | Dashboard, console, debug, metrics, đường vận hành, người chịu trách nhiệm | Cấu hình app, control plane, access policy, audit |

Trong bảng kiểm kê, một endpoint có thể có cùng path nhưng **đổi quyền truy cập**; đó vẫn là thay đổi bề mặt tấn công. Tương tự, `443` vẫn mở như cũ nhưng host/path mới có thể chuyển tới một backend chứa dữ liệu nhạy cảm.

### 3.2. Thêm bối cảnh rủi ro, không chỉ đếm cổng

Với mỗi mục, nên ghi:

1. **Tài sản và phân loại dữ liệu:** dữ liệu công khai, nội bộ, cá nhân, bí mật kinh doanh hay quyền vận hành quan trọng.
2. **Người gọi:** Internet, đối tác, người dùng đã đăng nhập, workload cùng cụm, người quản trị.
3. **Ranh giới tin cậy:** dữ liệu hoặc quyền đi từ miền nào sang miền nào; ai xác minh nguồn.
4. **Điểm kiểm soát:** lớp nào xác thực, phân quyền, giới hạn tải, kiểm tra nội dung và ghi audit.
5. **Chủ sở hữu và lý do tồn tại:** nhóm nào chịu trách nhiệm và mục đích có còn hợp lệ không.
6. **Trạng thái cho phép:** mở, giới hạn, chỉ nội bộ, tắt, hoặc cần phê duyệt ngoại lệ.

Đếm số lượng endpoint giảm từ 50 xuống 45 **không chứng minh rủi ro giảm** nếu một endpoint mới cho phép đọc toàn bộ dữ liệu không có kiểm soát.

## 4. So sánh trước/sau theo sơ đồ luồng dữ liệu

Một quy trình hiệu quả bắt đầu bằng trạng thái **trước** và **sau** của cùng một luồng nghiệp vụ.

Ví dụ, trước thay đổi Order API chỉ truy vấn DB và trả dữ liệu theo từng đơn. Sau thay đổi xuất CSV, luồng mới có thể là:

```mermaid
flowchart LR
    U["Người dùng Internet"] -->|"HTTPS"| G["Gateway"]
    G --> A["Order API"]
    A -->|"Query có phạm vi tenant"| D[("Order DB")]
    A -->|"Job xuất mới"| Q[("Queue mới")]
    Q --> W["Report worker mới"]
    W -->|"Đọc dữ liệu"| D
    W -->|"Ghi CSV"| S[("Object storage mới")]
    A -->|"Tạo liên kết có kiểm soát"| S
    P["Webhook/đối tác mới"] -. "Nếu được thêm" .-> A
```

Những **ranh giới tin cậy cần đánh dấu lại**:

- **Client → Gateway → API:** endpoint xuất phải xác thực và phân quyền hành động `reports:export` trên đúng tenant/tài nguyên; UI không phải nguồn chứng minh quyền.
- **API → Queue → Worker:** một message chứa `tenantId` không tự chứng minh người gọi có quyền. Worker cần xác minh nguồn, cấu trúc, phạm vi và điều kiện thực thi theo kiến trúc.
- **Worker → DB:** service account của worker có quyền gì? Nếu worker dùng tài khoản quản trị hoặc bỏ qua RLS, một lỗi ở worker có thể đọc nhiều tenant.
- **Worker → Storage:** tệp CSV là **bản sao dữ liệu**; chính sách private, thời gian lưu, quyền đọc và khả năng thu hồi phải được thiết kế riêng.
- **Webhook → API:** nếu endpoint được thêm, phải xác minh nguồn và chống phát lại theo giao thức đã chọn; không suy ra tính hợp lệ từ đường dẫn khó đoán.

Việc thay đổi có thể tạo **đường đi vòng**: API chính đã kiểm tra quyền đúng, nhưng worker hoặc endpoint tải tệp không thực thi tương đương. Đó là lý do cần so sánh toàn bộ đường dữ liệu.

### Một danh sách chênh lệch (*delta*) mẫu

| Đối tượng | Trước thay đổi | Sau thay đổi | Đánh giá ban đầu |
|---|---|---|---|
| Route public | Chỉ đọc đơn theo ID | Có thêm `POST /exports` | Cần xác thực, phân quyền theo tenant và giới hạn tài nguyên |
| Thành phần nền | Không có report worker | Có worker nhận message từ queue | Cần danh tính riêng và xác minh ngữ cảnh job |
| IAM | Order API chỉ đọc/ghi DB cần thiết | Worker có `storage:write` | Kiểm tra phạm vi bucket/prefix, quyền chia sẻ và thu hồi |
| Dữ liệu | Chỉ trong DB | Có bản sao CSV trên storage | Kiểm tra quyền đọc, TTL, audit, xóa an toàn |
| Kết nối egress | API gọi DB/queue | Worker gọi storage và có thể gọi đối tác | Cần danh sách đích được phép, hạn chế kết nối ngoài nhu cầu |
| Điểm quản trị | Không có debug export | Bổ sung flag debug tạm | Không được bật mặc định ở production |

Danh sách chỉ có ý nghĩa khi chỉ ra **đối tượng mới, tác động bảo mật, người chịu trách nhiệm và bằng chứng phải kiểm tra**.

## 5. Quy trình kiểm tra sau mỗi thay đổi

### Bước 1 — Xác định chính xác thay đổi và baseline

Ghi commit/phiên bản image, IaC revision, namespace/môi trường, thời điểm, feature flags và loại dữ liệu thử. Thu thập baseline từ cấu hình dự kiến và runtime trước khi triển khai hoặc từ bản deploy đã biết an toàn.

Không dùng một bản sơ đồ kiến trúc cũ làm bằng chứng duy nhất: cấu hình thực tế có thể đã lệch sau nhiều lần hotfix.

### Bước 2 — Tìm tất cả chênh lệch liên quan đến bề mặt tấn công

So sánh tối thiểu:

- **Route/API:** path, method, host, handler, WebSocket/RPC, tài liệu API, upload/download, admin, debug và webhook.
- **Network:** listener, IP bind, cổng publish, ingress/egress, security group, network policy, DNS, load balancer.
- **Identity/permission:** IAM, tài khoản CSDL, service account, quyền secret, trust relationship và vai trò quản trị.
- **Data movement:** bảng, queue, cache, search index, bucket, CDN, bản sao/tệp xuất, luồng gửi dữ liệu ra ngoài.
- **Runtime/dependency:** image, framework, plugin/daemon, dependency mới, endpoint hoặc mặc định thay đổi khi nâng cấp.

Đừng bỏ qua **khả năng đã bị xóa**. Nếu PR xóa một endpoint nhưng runtime vẫn đăng ký route vì có instance cũ, trạng thái sau triển khai chưa đúng yêu cầu.

### Bước 3 — Xếp hạng rủi ro theo thay đổi

Một cách xếp hạng đơn giản:

| Mức cần ưu tiên | Tín hiệu | Hành động review |
|---|---|---|
| **Cao** | Điểm vào public mới; quyền IAM rộng; dữ liệu nhạy cảm tạo bản sao; đường quản trị mới | Review kiến trúc và quyền; test âm và bằng chứng runtime trước phát hành |
| **Trung bình** | Endpoint nội bộ mới; thêm queue/worker; dependency xử lý đầu vào không tin cậy | Kiểm tra ranh giới, cấu hình, quyền, đường đi vòng và chế độ lỗi |
| **Thấp có điều kiện** | Sửa nội dung tĩnh không có thay đổi quyền, route hoặc dữ liệu | Xác minh không có tác động bất ngờ đến cấu hình và thực thi |

Mức trên chỉ là **quy tắc sàng lọc**, không thay mô hình rủi ro chính thức. Một thay đổi nội bộ vẫn có thể rất nguy hiểm nếu nó liên quan đến khóa ký, tài khoản quyền cao hoặc dữ liệu cực kỳ nhạy cảm.

### Bước 4 — Xác nhận quyết định kiến trúc

Với từng chênh lệch, trả lời:

- Mở khả năng mới để đạt mục tiêu nghiệp vụ gì? Có cách ít quyền/ít điểm vào hơn không?
- Ai được gọi, từ vùng mạng nào và cần quyền gì? Nguồn danh tính có đáng tin không?
- Nếu gateway, policy engine, secret manager hoặc worker lỗi, hành động có bị **từ chối an toàn (fail secure)** không?
- Lớp nào hạn chế tác động khi một lớp khác bị cấu hình sai? Chúng có độc lập về nguồn tin cậy không?
- Có thể kiểm chứng bằng test, trạng thái runtime hoặc chính sách tự động nào?
- Khi rollback, khả năng và quyền mới có bị thu hồi toàn bộ không?

### Bước 5 — Thực hiện test và lưu bằng chứng

Kiểm thử từ **đúng góc nhìn có khả năng tấn công**, không chỉ trên máy lập trình viên. Nên dùng dữ liệu tổng hợp và danh tính được cấp quyền trong môi trường cô lập, sau đó đối chiếu lại runtime production bằng các phép kiểm tra an toàn.

### Bước 6 — So sánh thực tế sau deploy

Sau rollout, thu thập trạng thái đang chạy: router, listener, chính sách mạng/IAM, service account, bucket policy, job, feature flag và đường tải dữ liệu. So sánh với trạng thái dự kiến đã duyệt. Nếu xuất hiện sai lệch, có quy trình xử lý theo mức rủi ro: sửa, vô hiệu hóa tính năng hoặc rollback.

## 6. Tự động phát hiện delta trong CI/CD

Một pipeline có thể trích xuất một **snapshot đã chuẩn hóa** của những khả năng quan trọng từ manifest, API specification, IAM và công cụ kiểm tra runtime. So sánh hai snapshot giúp người review tập trung vào phần đã thay đổi.

Ví dụ snapshot đã được chuẩn hóa dưới dạng JSON (đây là dữ liệu minh họa, không phải định dạng chuẩn của Kubernetes/IAM):

```json
{
  "version": "after-change",
  "entries": [
    {
      "kind": "http_route",
      "id": "orders.example.test:POST:/v1/exports",
      "exposure": "public",
      "principal": "authenticated_user",
      "capability": "export_orders"
    },
    {
      "kind": "iam_permission",
      "id": "report-worker:object-store:write:reports-private",
      "exposure": "internal",
      "principal": "report-worker",
      "capability": "write_report"
    }
  ]
}
```

Mỗi entry cần đủ trường để phân biệt host, method, route hoặc action/resource; tránh chỉ so tên `/exports` vì hai host có thể có chính sách khác nhau. Nếu quyền IAM thay từ bucket cụ thể sang `*`, bộ chuẩn hóa phải giữ phần phạm vi đó để phát hiện sự mở rộng.

### Ví dụ Python: so sánh hai snapshot

```python
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class SurfaceEntry:
    kind: str
    entry_id: str
    exposure: str
    principal: str
    capability: str


def compare_surface(
    before: Iterable[SurfaceEntry],
    after: Iterable[SurfaceEntry],
) -> tuple[set[SurfaceEntry], set[SurfaceEntry]]:
    before_set = set(before)
    after_set = set(after)
    return after_set - before_set, before_set - after_set


def needs_security_review(entry: SurfaceEntry) -> bool:
    # Heuristic sàng lọc, không phải phép kết luận an toàn.
    return (
        entry.exposure == "public"
        or entry.kind in {"iam_permission", "webhook", "admin_endpoint"}
        or entry.capability in {"export_orders", "read_secret", "grant_role"}
    )


before = {
    SurfaceEntry(
        "http_route",
        "orders.example.test:GET:/v1/orders/{id}",
        "public",
        "authenticated_user",
        "read_own_order",
    ),
}

after = before | {
    SurfaceEntry(
        "http_route",
        "orders.example.test:POST:/v1/exports",
        "public",
        "authenticated_user",
        "export_orders",
    ),
    SurfaceEntry(
        "iam_permission",
        "report-worker:object-store:write:reports-private",
        "internal",
        "report-worker",
        "write_report",
    ),
}

added, removed = compare_surface(before, after)
assert len(added) == 2
assert len(removed) == 0
assert any(needs_security_review(item) for item in added)
```

Một mục thay đổi thuộc tính, chẳng hạn `exposure: internal` thành `public`, sẽ xuất hiện như **mục cũ bị loại và mục mới được thêm**. Người review cần ghép chúng theo định danh và phân tích là **thay đổi mức phơi lộ**, thay vì nghĩ rằng hai tài nguyên không liên quan.

Đoạn code **không tự đọc Kubernetes, không phát hiện mọi tài nguyên và không xác minh quyền thật**. Chất lượng kết quả phụ thuộc phần xuất snapshot, cách chuẩn hóa và danh sách loại dữ liệu đã đưa vào. Cần kiểm thử bộ thu thập dữ liệu để không bỏ sót loại tài nguyên mới; các thay đổi khó mô hình hóa vẫn phải được review thủ công.

### Đừng dùng “không thấy delta” làm bằng chứng đủ

Không thấy chênh lệch có thể do:

1. Snapshot không chứa webhook, IAM condition, object policy hoặc route tạo động.
2. Công cụ chỉ phân tích manifest, trong khi điều khiển thực tế bị sửa thủ công.
3. Cùng một URL nhưng handler hoặc chức năng nghiệp vụ đổi sang trả nhiều dữ liệu hơn.
4. Dịch vụ được nâng cấp và mở một endpoint mặc định không được công cụ nhận diện.
5. Tài khoản/secret bị lộ hoặc quyền được cấp ngoài quy trình deploy.

**Diff giúp chọn nơi kiểm tra sâu**, không thay thế kiểm tra ranh giới tin cậy, tác động nghiệp vụ và trạng thái runtime.

## 7. Kiểm tra ở nhiều lớp và nhiều góc nhìn

### 7.1. Kiểm tra thiết kế và cấu hình

Review code/router, API specification, IaC, ingress, network policy, security group, IAM, secret manager, bucket policy, pipeline và cấu hình SDK. Mục tiêu là biết **cơ chế nào được dự kiến hoạt động**.

Ở tầng này phải phân biệt:

- **Không đăng ký endpoint**: không tồn tại handler tại ứng dụng.
- **Chặn endpoint ở gateway**: có thể vẫn gọi được backend qua đường nội bộ.
- **Giữ endpoint nhưng phân quyền**: chức năng tồn tại và cần test quyền theo hành động/tài nguyên.
- **Không public port**: listener vẫn có thể dùng trong mạng nội bộ, vì vậy cần kiểm soát danh tính và kết nối.

### 7.2. Kiểm tra runtime

Sau thay đổi, xác minh những gì thực sự đang chạy: route được đăng ký, IP/port đang lắng nghe, phiên bản instance, egress, tài khoản đang sử dụng, bucket ACL/policy và object được tạo. Đặc biệt chú ý **rollout từng phần**: instance cũ và mới có thể có tập endpoint khác nhau.

Một `404` từ public gateway không chứng minh backend đã gỡ endpoint. Tương tự, không thấy port trong một lượt kiểm tra bên ngoài không chứng minh nó không mở ở subnet khác hoặc qua IPv6.

### 7.3. Kiểm tra kết nối từ nhiều vùng

| Vị trí thực hiện phép thử | Điều cần chứng minh |
|---|---|
| Internet qua tên miền đã công bố | Chỉ route public được duyệt mới truy cập được; endpoint quản trị/debug không lộ |
| Workload cùng mạng/namespace | Không thể bỏ qua gateway để truy cập dữ liệu hoặc thao tác ngoài quyền |
| Workload ở vùng không được cấp phép | Network boundary từ chối các kết nối không được duyệt |
| Danh tính dịch vụ có quyền đúng | Đường nghiệp vụ hợp lệ vẫn hoạt động với quyền tối thiểu |
| Kênh vận hành được ủy quyền | Chức năng giám sát/cứu hộ cần thiết vẫn truy cập được và có audit |
| Người dùng tenant khác hoặc không có quyền | API, worker và artifact không trả dữ liệu/không tạo side effect trái quyền |

Kết hợp phép thử **âm** (không được truy cập) với phép thử **dương** (truy cập đúng vẫn hoạt động). Đóng nhầm đường health check, DNS hoặc secret manager có thể tăng rủi ro vận hành dù giảm số cổng mở.

### 7.4. Kiểm tra dữ liệu và tác động phụ

Với chức năng tạo dữ liệu hoặc ghi trạng thái, chỉ kiểm tra HTTP status là chưa đủ. Hãy kiểm tra xem yêu cầu sai quyền có tạo ra job, message, database row, tệp xuất, URL ký tạm hoặc quyền chia sẻ nào không.

Nếu `POST /exports` trả `403` nhưng worker vẫn nhận job do API đã enqueue trước khi kiểm tra quyền, **bất biến bảo mật đã bị vi phạm**.

### 7.5. Kiểm tra khi một lớp bảo vệ bị lỗi

Sau khi thêm đường đi mới, chủ động mô phỏng timeout/không phản hồi của hệ thống phân quyền, secret manager, webhook verifier hoặc policy engine trong môi trường thử. Thao tác nhạy cảm phải **từ chối hoặc dừng an toàn**, không tự cho phép vì một lớp phụ thuộc gặp lỗi. Kiểm tra cả trạng thái sau khi phụ thuộc phục hồi và khi worker retry.

## 8. Ma trận kiểm thử sau thay đổi

Với ví dụ thêm tính năng xuất CSV, bộ kiểm thử tối thiểu có thể gồm:

| ID | Tình huống | Kết quả mong đợi và bằng chứng |
|---|---|---|
| A01 | Endpoint mới được gọi bởi người dùng có quyền, đúng tenant | Tạo job/tệp đúng phạm vi, phản hồi hợp lệ; audit đầy đủ |
| A02 | Không có token hoặc token không hợp lệ gọi `POST /exports` | Bị từ chối; DB/queue/storage không có side effect |
| A03 | Tenant A yêu cầu xuất dữ liệu tenant B | Bị từ chối ở API và các đường worker/storage; không có dữ liệu B |
| A04 | Người cùng tenant nhưng thiếu quyền `reports:export` | Bị từ chối dù token và tenant hợp lệ |
| A05 | Gọi trực tiếp API nội bộ bỏ qua gateway | API vẫn xác thực/phân quyền; network policy chỉ cho nguồn được phép |
| A06 | Policy service timeout hoặc trả kết quả không hợp lệ | Không tự `allow`; không tạo job; ghi lỗi có thể quan sát |
| A07 | Worker nhận message giả, thiếu scope hoặc bị phát lại | Từ chối/kiểm tra lại theo chính sách; không trả kết quả sai người |
| A08 | Worker có lỗi query hoặc mất ngữ cảnh tenant | Lớp dữ liệu ngăn đọc chéo tenant; kiểm tra tài khoản DB thực tế |
| A09 | Storage upload lỗi một phần hoặc ACL sai | Không công bố tệp; nội dung chưa hoàn chỉnh không public |
| A10 | Người không được cấp quyền cố đọc tệp CSV hoặc URL hết hạn | Không tải được, kể cả biết object key |
| A11 | Từ Internet và mạng nội bộ thử đến các listener/debug mới | Chỉ các đường trong danh mục cho phép hoạt động |
| A12 | IAM của worker thử đọc secret/bucket ngoài phạm vi | Bị từ chối bởi chính sách quyền thực tế |
| A13 | Flag debug không được cấp hoặc nhận giá trị sai | Endpoint debug không tự xuất hiện ở production |
| A14 | Triển khai lại/rollback bản trước | Không còn route, quyền, policy, bucket public hoặc job dư không được phép |

**Kỳ vọng phải phù hợp kiến trúc đã chọn.** Ví dụ, hệ thống có thể chọn xác minh quyền tại lúc tạo job, lúc thực thi và/hoặc lúc cấp URL. Test phải mô tả chính sách về quyền bị thu hồi giữa các thời điểm; không suy diễn rằng một lần kiểm tra lúc tạo job luôn đủ cho mọi loại dữ liệu.

### Bằng chứng cần lưu cho mỗi ca

```text
TEST_ID: A03
CHANGE_ID: release-orders-export-v2
ENVIRONMENT: staging / dữ liệu tổng hợp
BASELINE: phiên bản trước, tenant A và B có dữ liệu độc lập
SECURITY_INVARIANT: người dùng A không thể xuất dữ liệu tenant B
ENTRY_POINT: POST /v1/exports
IDENTITY: user-a thuộc tenant-a, thiếu quyền với tenant-b
EXPECTED: yêu cầu bị từ chối, không có job/file/URL của tenant-b
OBSERVED: <điền sau khi chạy>
EVIDENCE: <kết quả test, DB/queue/storage, trace đã lọc dữ liệu nhạy cảm>
RESULT: <PASS/FAIL>
OWNER: <người chịu trách nhiệm>
```

Không được ghi `PASS` khi chưa chạy test và xem bằng chứng. Tránh đính kèm token thật, credential, dữ liệu khách hàng và đường truy cập nhạy cảm vào báo cáo.

## 9. Đưa kiểm tra vào quy trình CI/CD và phát hành

Một quy trình có thể chia thành các cổng kiểm tra:

| Thời điểm | Việc thực hiện | Điều kiện chuyển bước |
|---|---|---|
| **Trước merge** | Review delta API/IaC/IAM/dependency; cập nhật sơ đồ luồng dữ liệu và kiểm tra quyền | Những khả năng mới có chủ sở hữu, lý do, quyền tối thiểu và test dự kiến |
| **Khi build** | Lint/kiểm tra cấu hình, kiểm tra secret, dependency, chính sách IaC, kiểm thử phân quyền ở mức code | Không phát hiện lỗi chặn phát hành; các ngoại lệ có giải thích và phê duyệt |
| **Ở staging** | Integration test, test mạng, người dùng chéo tenant, worker, storage, fault injection có kiểm soát | Các bất biến bảo mật và chức năng hợp lệ đều đạt |
| **Trước production** | Phê duyệt chênh lệch mức phơi lộ cao, kiểm tra kế hoạch rollout và rollback | Có người chịu trách nhiệm và bằng chứng kiểm tra |
| **Ngay sau rollout** | So sánh route/listener/IAM/storage/policy runtime với danh mục cho phép | Không có mở rộng ngoài dự kiến; trường hợp sai lệch được xử lý |
| **Trong vận hành** | Theo dõi drift, endpoint/role mới, cấu hình public, thay đổi ngoài pipeline | Có cảnh báo, phân loại mức rủi ro, owner và thời hạn khắc phục |

### Ví dụ quy tắc review trên pull request

Một thay đổi được đánh dấu cần security review khi phát hiện ít nhất một mục:

- API public hoặc webhook mới; đường quản trị/debug thay đổi.
- IAM role/trust policy mở rộng; secret hoặc credential có thêm người đọc.
- Thay đổi `ClusterIP` sang `NodePort`/`LoadBalancer`, thêm ingress, mở CIDR hoặc cổng quản trị.
- Dữ liệu nhạy cảm được sao chép vào cache, queue, search index, export hoặc dịch vụ ngoài.
- Dependency xử lý đầu vào chưa tin cậy hoặc sản phẩm nền tảng được nâng cấp làm đổi mặc định.
- Xóa/bỏ qua middleware xác thực, phân quyền, giới hạn tải, kiểm toán hoặc thay đổi hành vi fallback.

Tự động phát hiện giúp không quên review, nhưng **không tự cho phép** một thay đổi vì nó vượt qua scanner. Thay đổi vượt ngưỡng cần người có chuyên môn đánh giá bối cảnh nghiệp vụ và ranh giới tin cậy.

### Phát hiện sai lệch sau deploy

Khi một người chỉnh sửa security group trực tiếp để xử lý sự cố, manifest Git có thể không phản ánh quyền thực tế. Cần định kỳ kiểm tra trạng thái đang chạy và so sánh với danh mục đã duyệt. Một thay đổi hợp lệ nhưng khẩn cấp cần có owner, lý do, thời hạn và đường đưa về trạng thái chuẩn.

Việc khôi phục bằng rollback ứng dụng **không tự thu hồi** IAM permission, DNS, bucket policy, token đã cấp hoặc những tệp xuất còn tồn tại. Vì vậy kế hoạch rollback cần bao gồm tài nguyên ngoài artifact.

## 10. Phân tích đánh đổi: giảm bề mặt tấn công mà vẫn vận hành được

| Lựa chọn | Lợi ích | Chi phí / rủi ro | Cách xử lý |
|---|---|---|---|
| Không expose DB/queue ra Internet | Giảm điểm tiếp xúc và truy cập trái phép | Công cụ vận hành không thể kết nối trực tiếp | Dùng kênh quản trị giới hạn, danh tính riêng và audit |
| Chặn egress mặc định | Hạn chế worker bị lợi dụng gửi dữ liệu ra ngoài | Có thể làm hỏng DNS/API đối tác/telemetry cần thiết | Khai báo danh sách đích và kiểm thử kết nối đúng nhu cầu |
| Tắt API debug và export thử | Loại bỏ đường truy cập nhạy cảm dư thừa | Điều tra sự cố khó hơn | Giữ logs/metrics/traces an toàn và kênh debug có kiểm soát |
| Giới hạn IAM theo bucket/prefix | Giảm phạm vi thiệt hại khi worker bị chiếm quyền | Phải quản lý quyền chi tiết khi thêm chức năng | Gắn quyền với workload và tài nguyên, review delta mỗi lần thay |
| Bắt buộc kiểm tra chéo tenant khi export | Tránh rò rỉ dữ liệu nhiều khách hàng | Thêm kiểm thử và chi phí truy vấn | Dùng lớp policy thống nhất, cô lập dữ liệu và test hồi quy |
| Chặn phát hành khi delta nguy hiểm chưa rõ | Tránh mở điểm vào không được đánh giá | Có thể chậm rollout | Quy định mức rủi ro, SLA review và cơ chế ngoại lệ có chủ sở hữu |

Không phải thay đổi nào làm **tăng số lượng điểm vào** cũng sai. Một endpoint mới có thể phục vụ nhu cầu hợp lệ. Điều cần chứng minh là điểm vào đó **có mục đích rõ, quyền tối thiểu, ranh giới được kiểm tra và rủi ro còn lại được chấp nhận**.

## 11. Những sai lầm thường gặp

**Chỉ so số port trước/sau.** Một cổng `443` chứa thêm nhiều route và phương thức nguy hiểm nhưng số port không đổi. Cần xét host, path, method, hành động và dữ liệu.

**Chỉ quét từ bên ngoài.** Gateway chặn route công khai nhưng Pod trong cụm vẫn gọi backend trực tiếp được. Cần kiểm tra đường nội bộ và danh tính dịch vụ.

**Chỉ nhìn diff code.** IAM và bucket policy bị chỉnh trực tiếp ngoài Git có thể tạo quyền rộng; runtime phải được kiểm chứng độc lập.

**Dùng số lượng mục giảm làm KPI an toàn duy nhất.** Xóa năm endpoint ít rủi ro nhưng mở một quyền đọc toàn bộ secret vẫn khiến thiết kế nguy hiểm hơn.

**Cho rằng tính năng tắt bằng UI là đã loại bỏ.** Backend, worker hoặc cờ cấu hình vẫn có thể hoạt động. Kiểm tra route và side effect thực tế.

**Chỉ thử request thành công.** Xuất CSV đúng cho người hợp lệ không chứng minh người khác không thể tạo job hoặc đọc tệp. Test âm và kiểm tra trạng thái sau lỗi là bắt buộc với dữ liệu nhạy cảm.

**Tin cấu hình dự kiến mà không kiểm tra runtime.** CNI không hỗ trợ NetworkPolicy, instance cũ chưa rút khỏi load balancer hoặc firewall bị sửa thủ công có thể làm khác biệt lớn.

**Quên dữ liệu sao chép.** Export, cache, queue, log và search index có thể giữ bản sao nhạy cảm với cơ chế cấp quyền và thời gian lưu khác DB gốc.

**Rollback không đủ phạm vi.** App quay lại bản trước nhưng token mới, webhook, DNS hoặc bucket public vẫn tồn tại. Rollback cần danh sách tài nguyên ngoài ứng dụng.

## 12. Bài tập thực hành: thêm tính năng nhập tệp đối tác

Một nhóm SaaS thêm chức năng đối tác tải tệp CSV để cập nhật danh mục sản phẩm. Thay đổi đề xuất:

1. Thêm `POST /integrations/catalog/import` nhận tệp từ Internet.
2. Tạo webhook callback để đối tác nhận thông báo hoàn tất.
3. Cho worker truy cập bucket tạm và cơ sở dữ liệu nhiều tenant.
4. Mở egress tới một dịch vụ kiểm tra tệp của bên thứ ba.
5. Bật `/debug/imports` ở production để hỗ trợ vận hành.
6. Thêm quyền IAM `s3:*` trên mọi bucket vì chưa biết chính xác worker cần quyền gì.

### Yêu cầu

Hãy xác định ít nhất sáu delta, ranh giới tin cậy của từng delta, yêu cầu bảo mật và phép kiểm chứng. Sau đó đề xuất cách giảm bề mặt tấn công mà vẫn đáp ứng luồng nhập tệp.

### Gợi ý phân tích

| Delta | Quyết định cải thiện | Phép kiểm chứng |
|---|---|---|
| Upload endpoint public mới | Xác thực đối tác, phân quyền tenant, giới hạn loại/kích thước tệp và tốc độ; kiểm soát parser | Gửi tệp sai định dạng/quá giới hạn/sai tenant, xác nhận không cập nhật dữ liệu |
| Webhook callback | Xác minh đích được phép, ràng buộc nội dung và ngữ cảnh, tránh gửi dữ liệu nhạy cảm ngoài nhu cầu | Đích giả/không được duyệt không nhận dữ liệu, retry không thông báo sai |
| Worker truy cập DB | Cấp danh tính riêng và quyền đọc/ghi phạm vi cần thiết; bảo vệ ngữ cảnh tenant | Worker không đọc/ghi tenant khác, kể cả message sai |
| Bucket tạm | Private mặc định, mã hóa phù hợp, giới hạn quyền và thời hạn lưu; không public URL dài hạn | Thử đọc từ danh tính ngoài quyền; xác minh TTL/xóa sau lỗi |
| Egress đến bên thứ ba | Chỉ cho phép đích phục vụ nghiệp vụ; đánh giá dữ liệu gửi đi và cách bên thứ ba xử lý | Test egress ngoài danh sách bị chặn; kiểm tra log không chứa bí mật |
| Endpoint debug | Không đăng ký ở production hoặc dùng kênh vận hành được bảo vệ thay thế | Kiểm tra bảng route runtime và truy cập từ Internet/nội bộ |
| IAM `s3:*` | Thay bằng quyền cụ thể trên bucket/prefix cần thiết; tách đọc, ghi, xóa nếu phù hợp | Dùng workload identity thử thao tác ngoài quyền và xác nhận bị từ chối |

Ngoài kiểm thử từng mục, cần thử **chuỗi xuyên ranh giới**: đối tác gửi tệp → API xác thực → worker nhận job → kiểm tra và cập nhật đúng tenant → lưu/thu hồi tệp tạm → gửi callback đúng đích. Đây là cách phát hiện đường đi vòng mà một phép scan endpoint đơn lẻ khó quan sát.

## 13. Mẫu ghi nhận quyết định sau review

Một bản ghi thay đổi có thể dùng cấu trúc:

> **Change Review — Import Catalog**
>
> **Baseline:** phiên bản trước không nhận tệp đối tác trực tiếp; worker chỉ xử lý sự kiện nội bộ.
>
> **Mục tiêu:** cho phép đối tác được ủy quyền nhập danh mục sản phẩm theo tenant.
>
> **Delta cần phê duyệt:** endpoint upload public, luồng callback, quyền worker, bucket tạm và egress bên thứ ba.
>
> **Quyết định:** chỉ triển khai endpoint được xác thực và giới hạn kích thước; tách workload identity, chỉ cấp quyền bucket/prefix; tắt debug ở production; kiểm tra nội dung tệp trước khi cập nhật dữ liệu.
>
> **Kiểm soát khi lỗi:** lỗi xác thực/quyền, kiểm tra tệp hoặc xác minh phạm vi khiến job không được thực thi; artifact tạm không được công bố; có xử lý retry và idempotency theo nghiệp vụ.
>
> **Bằng chứng trước release:** diff API/IAM/network, test quyền chéo tenant, thử tệp sai, xác minh bucket private, egress và route runtime.
>
> **Rủi ro còn lại:** dịch vụ kiểm tra tệp của đối tác có thể không khả dụng, parser có thể có lỗ hổng, sai cấu hình runtime sau triển khai; có người theo dõi và giới hạn phạm vi.
>
> **Hậu kiểm và rollback:** thu thập snapshot runtime sau rollout; nếu phải rollback thì gỡ endpoint/route, quyền IAM, kết nối ngoài, token/secret không còn cần và đối tượng tạm phù hợp chính sách.

Đây là ví dụ về nội dung review, không phải bằng chứng một hệ thống đã được kiểm tra. Khi áp dụng, từng điều kiện phải gắn kết quả thực tế, người phụ trách và thời điểm xác minh.

## 14. Checklist kiểm tra attack surface sau thay đổi

Trước khi chấp nhận một thay đổi kiến trúc hoặc triển khai:

- [ ] Đã xác định baseline cùng môi trường/phiên bản và phạm vi thay đổi.
- [ ] Đã so sánh API, host/path/method, listener, ingress/egress, IP/port và DNS trước/sau.
- [ ] Đã kiểm tra thay đổi danh tính, IAM, tài khoản CSDL, quyền secret, trust policy và khả năng cấp quyền.
- [ ] Đã tìm các bản sao dữ liệu mới trong queue, cache, search index, storage, CDN, log hoặc export.
- [ ] Đã rà soát dependency/image/plugin và mặc định bảo mật có thể thay đổi sau nâng cấp.
- [ ] Mỗi delta quan trọng có mục đích, chủ sở hữu, phân loại rủi ro và ranh giới tin cậy.
- [ ] Các điểm vào mới chỉ cho đúng nguồn/danh tính, phương thức, hành động và tài nguyên cần thiết.
- [ ] Đã kiểm tra đường nội bộ có thể bypass gateway, middleware hoặc quyền trên tài nguyên.
- [ ] Có test âm cho truy cập không xác thực, thiếu quyền, sai tenant, đầu vào lỗi và timeout phụ thuộc.
- [ ] Kiểm tra cả side effect DB/queue/storage, tệp và URL, không chỉ mã phản hồi HTTP.
- [ ] Các khả năng thừa đã được gỡ/tắt ở nguồn; cấu hình thiếu hoặc sai không tự mở chức năng nhạy cảm.
- [ ] Đã xác minh trạng thái runtime từ những vùng mạng và danh tính phù hợp, kể cả rollout nhiều instance.
- [ ] Các chức năng cần thiết vẫn hoạt động; audit, giám sát và cơ chế khôi phục không bị tắt nhầm.
- [ ] Có bằng chứng diff, kết quả test, người review và quyết định chấp nhận rủi ro còn lại.
- [ ] Kế hoạch rollback bao gồm quyền, network, token, bucket, job và bản sao dữ liệu đã tạo.
- [ ] Có kiểm tra sau phát hành và cơ chế phát hiện cấu hình drift về sau.

**Ghi nhớ:** Attack surface là một trạng thái **thay đổi cùng hệ thống**. Kiểm tra sau thay đổi phải chứng minh cả **điểm vào và quyền nào vừa xuất hiện, đường đi nào có thể vòng qua ranh giới tin cậy, và kiểm soát nào vẫn có hiệu lực tại runtime**. Một delta có chủ đích, được giới hạn quyền, được kiểm thử với cả đường đúng lẫn đường sai và có bằng chứng sau triển khai là cơ sở để đưa thay đổi vào production an toàn hơn.
