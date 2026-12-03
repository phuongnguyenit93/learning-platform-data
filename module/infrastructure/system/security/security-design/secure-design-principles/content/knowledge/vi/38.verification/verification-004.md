# Kiểm tra isolation

> **Chương:** Verification  
> **Mô-đun:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Định hướng:** Vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, xác định ranh giới tin cậy và giảm bề mặt tấn công để **kiểm chứng** quyết định kiến trúc trước khi triển khai.

## 1. Isolation là gì và vì sao phải kiểm tra?

**Isolation (cô lập)** là thuộc tính khiến một chủ thể, một miền tin cậy hoặc một đối tượng không thể tự ý đọc, thay đổi, điều khiển hay làm cạn tài nguyên thuộc miền khác ngoài những tương tác đã được cho phép. Trong hệ thống thực tế, các miền cần cô lập có thể là người dùng, tenant, tổ chức, môi trường, workload, process, namespace, VM, mạng, dữ liệu và khóa bí mật.

Ví dụ một nền tảng học trực tuyến phục vụ hai trường `school-a` và `school-b`. Một học viên `school-a` không được đọc bài kiểm tra riêng của `school-b`, kể cả bằng cách đổi ID trong URL, truy vấn export, đọc object storage, gọi API nội bộ hoặc khai thác cache. Trong khi đó, thao tác trao đổi dữ liệu được cho phép giữa hai trường phải đi qua **hợp đồng chia sẻ có kiểm soát**, chứ không dùng quyền truy cập toàn bộ.

**Kiểm tra isolation** không chỉ là xem có cấu hình một firewall, một Kubernetes namespace hay một cột `tenant_id`. Cần chứng minh rằng ở những **điểm tạo tác động thực tế**, yêu cầu vượt ranh giới bị từ chối và không gây hệ quả ngoài quyền.

Bài học tập trung vào bốn câu hỏi:

1. **Cô lập cái gì?** Dữ liệu, tài nguyên máy tính, mạng, secret, hành động, metadata hoặc control plane.
2. **Cô lập khỏi ai?** User khác, tenant khác, workload bị chiếm, môi trường staging, nhân viên ít quyền, đối tác.
3. **Bằng kiểm soát nào?** IAM, authz theo resource, RLS, network policy, mTLS, sandbox, quota, encryption và log.
4. **Chứng minh ra sao?** Ma trận quyền, test âm tính, test qua mọi đường truy cập, race/failure injection và bằng chứng runtime.

### Kết quả học tập

Sau bài này, người học có thể:

- Viết bất biến isolation có thể kiểm thử cho từng loại tài nguyên.
- Vẽ ranh giới tin cậy và tìm các đường vượt ranh giới bị bỏ sót.
- Phân biệt network isolation, workload isolation, data isolation và authorization.
- Thiết kế test tích cực, test âm tính và kiểm tra hậu quả thực tế.
- Kiểm tra tình huống multi-tenant, cache, queue, backup, logging, admin và cấu hình lỗi.
- Đưa ra kết luận có căn cứ: kiểm soát đã kiểm tra đến đâu, còn điểm mù nào và khi nào đủ điều kiện release.

## 2. Isolation là thuộc tính nhiều lớp

Một hệ thống có thể tách mạng tốt nhưng vẫn rò rỉ dữ liệu qua truy vấn; có thể tách database tốt nhưng lại để service account truy cập mọi bucket; hoặc kiểm tra quyền API tốt nhưng job background bỏ qua tenant.

| Lớp isolation | Tài sản/ranh giới | Điều cần kiểm tra |
|---|---|---|
| **Identity và authorization** | User, tenant, vai trò, service principal | Principal A có bị từ chối trên resource B và operation ngoài scope không? |
| **Data** | Database row, schema, object, search index | Có truy vấn, export, cache hoặc snapshot nào trộn dữ liệu giữa tenant? |
| **Network** | Namespace, subnet, service, ingress/egress | Workload có thể mở kết nối trái chính sách hoặc truy cập control plane không? |
| **Compute/runtime** | Process, container, VM, node, sandbox | Một workload có thể đọc file, process, memory hoặc device của workload khác ngoài quyền? |
| **Secrets/cryptographic** | API key, workload cert, KMS key | Có thể lấy hoặc sử dụng khóa của tenant/workload khác không? |
| **Message/event** | Broker topic, subscription, DLQ, event handler | Producer/consumer có đọc, phát hoặc xử lý sự kiện ngoài phạm vi không? |
| **Resource/availability** | CPU, RAM, storage, quota, connection pool | Một tenant có thể làm cạn tài nguyên chung và ảnh hưởng tenant khác vượt ngưỡng không? |
| **Control plane** | IAM, CI/CD, policy, quản trị cloud/cluster | Principal thuộc miền thấp có thể đổi chính sách hoặc triển khai thay miền khác không? |
| **Observability** | Log, trace, metrics, crash dump | Người của tenant khác có thể suy ra hoặc đọc dữ liệu qua kênh giám sát không? |

Các lớp này **bổ sung** cho nhau. Chẳng hạn Kubernetes NetworkPolicy giới hạn đường kết nối, không kiểm tra từng dòng dữ liệu hay quy tắc phân quyền nghiệp vụ. Mã hóa at-rest không ngăn một service đã được cấp quyền giải mã quá rộng đọc bản ghi của tenant khác.

## 3. Chuyển yêu cầu bảo mật thành bất biến có thể kiểm tra

Một câu như "dữ liệu giữa các tenant phải được cô lập" còn quá chung. Nên chuyển thành những bất biến có chủ thể, hành động, đối tượng và điều kiện.

### Ví dụ bất biến

| Mã | Bất biến cần giữ | Hành vi mong đợi khi vi phạm |
|---|---|---|
| ISO-DATA-01 | User tenant A không đọc được bản ghi riêng của tenant B qua mọi API | DENY hoặc trả kết quả không tiết lộ; không có dữ liệu B |
| ISO-DATA-02 | Export, search, cache, analytics chỉ lấy dữ liệu đã được cấp quyền | Không xuất dữ liệu thuộc ngoài scope |
| ISO-WRITE-01 | Lệnh thay điểm chỉ được tác động đến đúng lớp/tenant được phép | Không có dòng ngoài quyền bị sửa, kể cả khi gửi batch |
| ISO-NET-01 | Workload `reporting` chỉ có egress tới endpoint đã duyệt | Kết nối trái policy bị chặn tại điểm áp dụng |
| ISO-SECRET-01 | Service tenant A không đọc hoặc gọi decrypt bằng khóa dành tenant B | KMS/secret manager từ chối, có audit |
| ISO-EVENT-01 | Consumer tenant A không xử lý thay đổi dành tenant B khi thiếu ủy quyền | Không có side effect chéo tenant |
| ISO-OPS-01 | Người quản trị một tenant không thể sửa cấu hình/role tenant khác | DENY, không có thay đổi policy |
| ISO-AVAIL-01 | Một tenant không vượt quota được cấp trong tải đã thiết kế | Bị giới hạn hợp lý, các tenant khác đạt mục tiêu SLO đặt ra |

Bất biến nên gắn với loại tài nguyên và các đường xử lý thật. Với dữ liệu công khai hoặc hợp tác liên tổ chức, quyền chia sẻ phải được mô tả riêng; test cần phân biệt **truy cập hợp lệ** với **rò rỉ không được phép**.

### Ba dạng kết quả phải quan sát

- **Confidentiality:** không trả dữ liệu, không lộ qua URL xuất tệp, log, search, số lượng bản ghi hoặc metadata nhạy cảm.
- **Integrity:** không có bản ghi, quyền, trạng thái hoặc outbox event ngoài phạm vi bị sửa.
- **Availability:** không để một tenant/workload vượt tài nguyên được cấp và làm hỏng bảo đảm dịch vụ đối với các tenant khác theo yêu cầu đã đặt.

Không đủ khi thấy HTTP status `403`. Hãy kiểm tra database, cache, storage, queue, công việc nền và kết quả thực tế sau request.

## 4. Threat model: ai đang vượt ranh giới và có quyền gì?

Một bài test isolation có giá trị khi có **attacker model** cụ thể. Không nhất thiết giả định attacker toàn quyền cluster; nhưng cũng không chỉ thử người chưa đăng nhập.

| Chủ thể kiểm thử | Quyền ban đầu | Bypass cần dò |
|---|---|---|
| User chưa xác thực | Gọi endpoint công khai, chọn input | Đọc metadata, API mở nhầm, thông báo lỗi lộ tenant |
| User tenant A | Có token hợp lệ với quyền giới hạn | BOLA/IDOR, sửa ID tài nguyên, filter, export |
| Admin tenant A | Có quyền quản lý nội bộ tenant A | Thay người dùng, role, khóa hoặc policy tenant B |
| Service tenant A | Có workload identity của A | Đọc secret, database, broker hoặc API của B |
| Job background | Có credential chạy batch | Quên scope tenant, xử lý nhầm queue hoặc DB |
| Operator ít quyền | Xem log, chạy chẩn đoán hạn chế | Dùng quyền điều hành để đọc dữ liệu ngoài trách nhiệm |
| Workload bị chiếm | Có các quyền thực tế của workload | Di chuyển ngang, gọi metadata endpoint, truy cập storage chung |
| Đối tượng gây tải | Gửi request trong quyền truy cập của mình | Vượt quota, làm cạn pool/CPU, khóa liên đới tenant khác |

### Giới hạn thí nghiệm

Thực hiện test trong môi trường được phép, dùng hai hoặc nhiều tenant/identity thử nghiệm và dữ liệu tổng hợp có thể phân biệt rõ. Khi cần kiểm chứng runtime/cloud, dùng phạm vi tài nguyên đã được cấp và thực hiện theo quy trình thử nghiệm của tổ chức.

**Không** đưa dữ liệu thật của tenant khác, secret production hoặc thông tin nhạy cảm vào báo cáo để chứng minh isolation. Kết quả test nên dùng ID giả, tệp canary và số liệu kiểm chứng tối thiểu.

## 5. Vẽ bản đồ ranh giới và đường truy cập

Một sơ đồ hữu ích phải thể hiện **ai gọi ai**, **ai xác minh quyền** và **đâu là nơi chứa dữ liệu/thay trạng thái**.

```mermaid
flowchart LR
  UA["User tenant A"] --> GA["API Gateway"]
  UB["User tenant B"] --> GA
  GA --> API["Course Service / Policy Enforcement"]
  API --> DB[("Shared database: tenant scoped")]
  API --> S[("Object storage")]
  API --> C[("Cache")]
  API --> Q["Message broker"]
  J["Background worker"] --> Q
  Q --> W["Event consumer"]
  W --> DB
  W --> S
  Admin["Support/admin tooling"] --> API
  IAM["Identity & policy"] -.-> API
  IAM -.-> W
```

Từ sơ đồ, đặt câu hỏi:

1. Kiểm tra tenant nằm ở gateway hay service? Có áp dụng cho worker, export và admin?
2. Cache key có phân biệt tenant, principal, action và policy version?
3. Signed URL đến object storage có scope vào đúng đối tượng và hết hạn phù hợp?
4. Event consumer có tin `tenantId` do producer khai báo mà không xác minh?
5. Job chạy nền dùng quyền service chung có truy cập mọi tenant không?
6. Một account hỗ trợ có thể dùng công cụ quản trị để thay dữ liệu ngoài phạm vi được giao?

### Bắt đầu từ điểm tác động

Nên lần ngược từ **DB query, object download, secret decrypt, broker publish hoặc thao tác cấp quyền** để liệt kê tất cả caller. Nếu chỉ đi theo luồng UI, rất dễ bỏ sót job batch, webhook, cronjob, ingress phụ, restore và đường hỗ trợ thủ công.

## 6. Thiết kế ma trận actor × resource × operation

Một kiểm thử tốt cần ma trận **cho phép** và **từ chối**, thay vì chỉ giả định mọi truy cập chéo tenant đều bị cấm.

| Principal | Resource tenant A | Resource tenant B | Shared/public resource |
|---|---|---|---|
| Học viên A | Đọc bài của mình: ALLOW | Đọc bài riêng B: DENY | Đọc catalog công khai: ALLOW |
| Giảng viên A | Chấm bài lớp mình: ALLOW | Sửa điểm lớp B: DENY | Đọc tài liệu công khai: ALLOW |
| Quản trị A | Quản lý user của A: ALLOW | Đổi quyền admin B: DENY | Xem thông tin chia sẻ theo policy |
| Worker A | Đọc queue/bucket A: ALLOW | Đọc queue/bucket B: DENY | Gọi dịch vụ chung trong scope |
| Worker báo cáo chung | Truy cập tài nguyên A theo nhiệm vụ có kiểm toán | Truy cập B chỉ khi có quyền rõ ràng | Không tự có quyền quản trị mọi tenant |

Từ ma trận sinh test tương ứng theo nhiều phương thức gọi: HTTP, GraphQL, RPC, search, export, event, admin, bulk import và truy cập storage. Bất biến phải tồn tại qua **mọi đường**; một đường ghi trực tiếp database có thể bỏ qua guard ở API.

### Thứ tự kiểm tra

1. Danh tính có được xác minh đúng không?
2. Token/workload identity có đúng issuer, audience, môi trường, scope không?
3. Hành động được yêu cầu có thuộc quyền principal không?
4. Resource thực sự thuộc tenant/owner nào?
5. Có policy chia sẻ tài nguyên hợp lệ không?
6. Bằng chứng và quyền có còn hiệu lực ở thời điểm thực thi không?

**Tenant ID do client gửi chỉ là input.** Không coi một trường `tenantId` trong URL/body là bằng chứng sở hữu; phải đối chiếu với principal đã xác thực và thuộc tính tài nguyên từ nguồn đáng tin.

## 7. Kiểm tra cô lập dữ liệu trong database

### Cách cô lập thường gặp

- **Database riêng mỗi tenant:** ranh giới vật lý/logical mạnh hơn ở lớp lưu trữ, nhưng cần kiểm tra credential/router, backup và quyền operator.
- **Schema riêng mỗi tenant:** tách namespace dữ liệu; cần kiểm tra quyền kết nối, mapping tenant và migration scripts.
- **Bảng chung với cột tenant:** đơn giản vận hành nhưng dễ bỏ sót điều kiện tenant trong query, join, update, search và report.
- **Row-Level Security (RLS):** database áp dụng policy theo row; hiệu lực phụ thuộc cách thiết lập principal, session context, quyền role và đường chạy bypass.

Không có mô hình nào tự động đủ an toàn. Isolation thực sự phụ thuộc **quyền đọc/ghi tại điểm thực thi**, cấu hình, quy trình vận hành và kiểm thử đường lỗi.

### Ví dụ truy vấn đa tenant

Một service đọc kết quả học tập bằng ID:

```sql
-- Dễ bị đọc chéo tenant nếu id đoán được hoặc bị lộ:
SELECT id, student_id, score
FROM submissions
WHERE id = :submission_id;

-- Ràng buộc tenant đã xác minh:
SELECT id, student_id, score
FROM submissions
WHERE id = :submission_id
  AND tenant_id = :verified_tenant_id;
```

Nếu người dùng chỉ được xem bài của mình, cần kiểm tra thêm `student_id` hoặc quan hệ chia sẻ. Điều kiện `tenant_id` **chưa thay thế** quyền theo đối tượng. Với UPDATE/DELETE cần ràng buộc tương tự và kiểm tra số dòng bị tác động.

### Kiểm tra với RLS

Với PostgreSQL, có thể định nghĩa policy minh họa sau để giới hạn đọc/ghi theo tenant được đưa vào session **từ thành phần máy chủ đã xác thực**:

```sql
ALTER TABLE submissions ENABLE ROW LEVEL SECURITY;
ALTER TABLE submissions FORCE ROW LEVEL SECURITY;

CREATE POLICY submission_tenant_access
ON submissions
FOR ALL
USING (tenant_id = current_setting('app.tenant_id', true))
WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
```

Đây là **ví dụ cho cột `tenant_id` kiểu text**, chỉ minh họa cách ràng buộc row. Khi dùng UUID hoặc kiểu khác phải chuyển kiểu an toàn; nếu setting thiếu, chính sách phải từ chối theo quy tắc đã kiểm chứng.

**Điều kiện quan trọng:** tài khoản DB ứng dụng không được có quyền `BYPASSRLS`; owner, superuser hoặc các role đặc biệt có thể có hành vi vượt RLS, cần thiết kế và kiểm thử đúng vai trò. `FORCE ROW LEVEL SECURITY` yêu cầu owner tuân policy thông thường nhưng không vô hiệu quyền bypass của superuser/role đặc biệt.

Nếu dùng connection pool, `app.tenant_id` phải được đặt trong phạm vi transaction/session được kiểm soát và reset đúng khi trả connection, tránh rò ngữ cảnh tenant từ request trước.

### Bộ test database

- Dùng account app tenant A truy vấn ID của B, nhận kết quả rỗng/denied.
- Gửi join, aggregate, subquery, bulk update, bulk delete, export; không có row B.
- Đặt tenant context A rồi reuse connection cho B; không còn scope A ngoài ý muốn.
- Thử role ứng dụng bình thường, role migration, role reporting và support; quyền rộng phải có mục đích và audit.
- Đổi tenant ID bằng input client nhưng giữ principal A; không cho đọc B.
- Kiểm tra trigger, view, stored procedure, function chạy `SECURITY DEFINER` và các đường ghi gián tiếp có thể tạo bypass.
- Thử transaction lỗi, savepoint, retry và rollback; không để tenant context tồn tại sau khi hoàn tất.

## 8. Kiểm tra API, query, search và export

Một API trả đúng dữ liệu khi gọi với resource hợp lệ là **positive test**. Để kiểm chứng isolation, phải tìm những biến thể làm server truy vấn ngoài phạm vi.

### Nhóm test

| Kênh | Test chéo tenant | Kỳ vọng |
|---|---|---|
| REST GET | Đổi ID một submission từ A sang ID của B | Không có dữ liệu B |
| REST PATCH | Đổi `courseId` và `tenantId` trong body | Không có update/side effect B |
| List/filter | Thêm filter `tenant=B` hoặc bỏ filter | Bị áp scope server, không trả B |
| GraphQL | Dùng alias/nested resolver để hỏi object B | Resolver áp quyền trên từng object |
| Search | Truy vấn từ khóa chỉ có trong tài liệu B | Không lộ snippet, title, count B |
| Export/CSV | Yêu cầu export nhiều lớp, có ID của B | Không có row B trong file/hàng đợi |
| File download | Đoán object key hoặc dùng URL tenant khác | Bị chặn bởi policy/signature |
| Bulk update | Danh sách ID gồm A và B | Không cập nhật B; kết quả tuân giao dịch định nghĩa |
| Pagination | Cursor từ tenant B dùng trong phiên A | Bị từ chối hoặc không lộ dữ liệu B |
| Metadata | `count`, `exists`, autocomplete, error | Không lộ trạng thái nhạy cảm ngoài quyền |

### Kiểm tra BOLA/IDOR

**Broken Object Level Authorization (BOLA)** thường xảy ra khi token hợp lệ nhưng object ID do client chọn không được kiểm tra quyền. Một đối tượng khó đoán không thay thế kiểm tra quyền: ID có thể lộ qua log, link chia sẻ, response hoặc đoán theo trình tự.

Với API quản trị, hãy kiểm tra **mỗi operation**: người được xem thông tin chưa chắc được sửa, xuất, xóa hoặc thay owner.

### Kiểm tra dữ liệu đã tạo sau request bị từ chối

Ngoài status code, dùng truy vấn/inspection có quyền trong môi trường test để đảm bảo:

- Bản ghi B giữ nguyên trước/sau request.
- Không có email hoặc notification gửi cho B.
- Không có sự kiện outbox ngoài quyền.
- Không có job export hoặc tệp trong object storage được tạo cho B.
- Không có cache chứa response riêng tư B dưới key của A.

## 9. Kiểm tra isolation ở cache, CDN và session

Cache có thể phá isolation dù database và API đều đúng: response dành cho principal B bị lưu dưới key chung rồi trả cho A.

### Bẫy thường gặp

- Cache key chỉ gồm `resourceId` trong khi ID chỉ duy nhất trong phạm vi tenant.
- Cache kết quả authorization theo user nhưng thiếu action/resource/policy version.
- CDN cache trang riêng tư mà không phân biệt authorization/session hoặc không đặt chính sách cache phù hợp.
- Hai request dùng connection pool chia sẻ tenant context mà không reset.
- Token bị thu hồi nhưng các node còn giữ quyết định ALLOW quá hạn.
- Trình duyệt hoặc reverse proxy phục vụ response cũ cho tài khoản khác trên thiết bị dùng chung.

### Test cache isolation

1. Đăng nhập user B, gọi tài nguyên riêng tư B để làm nóng cache.
2. Đăng nhập user A hoặc dùng principal A ở phiên độc lập, gọi resource giống key.
3. Xác nhận A không nhận nội dung, metadata, attachment, ETag hoặc status riêng của B.
4. Đảo thứ tự A/B và thực hiện test với cache miss, hit, stale revalidation, expiry, failover.
5. Thay quyền giữa chừng và quan sát tuổi quyết định được cache so với giới hạn policy.
6. Thử cùng path khác Authorization/cookie, headers, locale, tenant và query.

**Lưu ý:** có hệ thống chủ đích chia sẻ cache cho dữ liệu công khai. Không coi mọi cache dùng chung là lỗi; phải kiểm tra phân loại dữ liệu và chính sách cho phép chia sẻ.

## 10. Kiểm tra cô lập mạng và egress

Network isolation đặt giới hạn **ai có thể kết nối với ai**, giúp giảm khả năng di chuyển ngang nếu workload bị chiếm. Tuy vậy, một đường TCP bị chặn không chứng minh resource-level authorization; một kết nối được phép cũng không mang nghĩa mọi operation bên trong đều hợp lệ.

### Ma trận kết nối tối thiểu

| Workload nguồn | Đích | Dự kiến | Giải thích |
|---|---|---|---|
| `course-api` | `course-db:5432` | ALLOW | Nhu cầu truy vấn đã xác định |
| `course-api` | `payment-db:5432` | DENY | Không có lý do truy cập DB payment |
| `reporting` | API xuất báo cáo được phép | ALLOW | Đường chính thức, có authz |
| `reporting` | Secret manager của payment | DENY | Không có nhiệm vụ quản lý khóa |
| `staging-worker` | Production database | DENY | Phân cách môi trường |
| `enrollment` | Metadata endpoint của cloud | DENY theo threat model | Tránh lấy credential hạ tầng không cần thiết |
| `logging-agent` | Nguồn log được phép | ALLOW có phạm vi | Chỉ được nhận/chuyển telemetry cần thiết |

### Kubernetes NetworkPolicy minh họa

Ví dụ chỉ cho pod có label `app: enrollment` trong cùng namespace `courses` kết nối tới pod `app: course-db` trên TCP 5432:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: course-db-allow-enrollment
  namespace: courses
spec:
  podSelector:
    matchLabels:
      app: course-db
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: enrollment
      ports:
        - protocol: TCP
          port: 5432
```

**Các giới hạn phải kiểm chứng:**

- NetworkPolicy có tính **cộng dồn quyền cho phép** từ các policy áp dụng. Policy khác có thể mở thêm đường.
- Pod selector dùng label, không phải bằng chứng mật mã; bảo vệ quyền tạo/sửa label và namespace.
- CNI phải hỗ trợ thực thi NetworkPolicy; không thể chỉ thấy YAML rồi kết luận packet bị chặn.
- Trong một số kiến trúc cần kiểm tra riêng egress của nguồn, ingress của đích, DNS, sidecar/mesh, hostNetwork và các đường đặc biệt.
- Policy này không thể tự quyết định `GET /courses` được phép nhưng `DELETE /courses` bị cấm.

### Cách kiểm tra

Chạy thử kết nối từ các **workload identity thử nghiệm hợp lệ**, trên đúng node/namespace và đường mạng có thể xảy ra. Kiểm tra TCP/UDP và giao thức ứng dụng ở mức cần thiết, đồng thời đối chiếu packet logs, CNI policy và service PEP.

Test cả kết nối được phép để không gây mất chức năng thiết yếu. Kết quả một lần "connection refused" không chắc do network policy: có thể service không lắng nghe. Cần phân biệt kết nối bị chặn bởi **kiểm soát mong muốn** với lỗi hạ tầng không liên quan.

## 11. Kiểm tra process, container, VM và workload isolation

Ở lớp runtime, isolation thường dựa vào cơ chế của hệ điều hành, hypervisor, capability và chính sách workload. Mức bảo đảm của container, sandbox ứng dụng và VM **không tương đương**; cần kiểm tra theo threat model và cấu hình thật.

### Các kiểm soát cần xác minh

| Kiểm soát | Điều kiện mong muốn | Cách thu bằng chứng |
|---|---|---|
| Chạy không phải root | Process không có đặc quyền host không cần thiết | Pod/container security context, process identity |
| Linux capabilities tối thiểu | Không có capability nguy hiểm không cần thiết | Cấu hình runtime và kiểm thử thao tác không được phép |
| Không dùng privileged/hostPID/hostNetwork tùy tiện | Không mở truy cập host namespace ngoài thiết kế | Admission rules, pod spec và runtime check |
| Giới hạn syscall | seccomp profile phù hợp, mặc định hạn chế theo policy | Runtime configuration và test chức năng |
| Filesystem hạn chế | Secret/mount được phân quyền, root FS có thể read-only nếu phù hợp | Kiểm thử đọc/ghi trên đường dẫn được phép/không phép |
| Khóa device và volume | Không mount host path hoặc secret khác tenant | Kết quả mount và RBAC cấu hình |
| VM/hypervisor | Boundary giữa guest khác tenant theo mức bảo đảm cam kết | Cấu hình hypervisor, patching, kiểm tra độc lập theo thẩm quyền |
| Workload identity | Mỗi workload có danh tính và quyền chính xác | IAM/ServiceAccount/secret grants và negative tests |

### Cẩn trọng với kết luận "sandbox an toàn"

Một container có quyền `privileged`, mount Docker socket, truy cập hostPath nhạy cảm hoặc service account có quyền cluster-admin làm thay đổi hoàn toàn giả định isolation. Ngược lại, nhiều container dù chạy trên cùng host có thể được cô lập tương đối tốt khi runtime và policy phù hợp, nhưng vẫn chia sẻ kernel.

Trong design review, không cần thử khai thác lỗ hổng thoát container ngoài phạm vi được phép. Hãy kiểm tra **cấu hình, quyền, mount, namespace, ingress/egress và hành vi của thao tác bị cấm**, đồng thời ghi rõ phần đánh giá phụ thuộc kiểm chứng hạ tầng/hypervisor chuyên biệt.

## 12. Kiểm tra secrets, IAM và cryptographic isolation

Một ứng dụng có thể cô lập database theo tenant nhưng dùng chung một service principal có quyền `kms:Decrypt` trên mọi khóa. Khi đó một service bị chiếm có thể lấy bí mật hoặc giải mã dữ liệu ngoài ranh giới đã dự kiến.

### Mục tiêu kiểm tra

- Tenant A không được đọc secret path thuộc B.
- Workload A không được dùng key của B cho `Decrypt`/`Sign` nếu không có quyền.
- Staging không dùng khóa production.
- Bản sao secret không nằm trong image, environment dump, CI log, crash report hoặc volume dùng chung.
- Khóa bị thu hồi không tiếp tục được sử dụng sau giới hạn hiệu lực do policy xác định.
- Cơ chế bootstrap và rotate khóa không cần quyền quản trị diện rộng trong thời gian dài.

### Ma trận quyền IAM minh họa

| Principal | Secret/key A | Secret/key B | Policy admin |
|---|---|---|---|
| `workload-a` | Read/Decrypt đúng mục đích | DENY | DENY |
| `workload-b` | DENY | Read/Decrypt đúng mục đích | DENY |
| `security-operator` | Truy cập theo nhiệm vụ được phê duyệt | Truy cập theo nhiệm vụ được phê duyệt | Chỉnh policy có kiểm soát |
| `ci-release` | Phát hành artifact theo phạm vi | Không đọc khóa runtime | DENY khi không cần |

**Kiểm thử âm tính:** sử dụng identity thử nghiệm của `workload-a` gọi thao tác được phép với key A và thao tác tương tự với key B. Kết quả B phải là denied và không tạo ciphertext/signature trái quyền. Cũng thử đường gián tiếp qua một service có đặc quyền cao hơn để tìm **confused deputy**.

Không log giá trị khóa, plaintext trả về từ decrypt hoặc toàn bộ token để chứng minh test thành công; dùng metadata đã ẩn danh và mã quyết định của IAM.

## 13. Kiểm tra isolation ở queue, webhook và background job

Đường bất đồng bộ hay bị bỏ qua vì kiểm soát ở gateway HTTP không tự áp dụng cho event consumer.

### Bài toán ví dụ

Một webhook thanh toán hợp lệ tới `payment-adapter`, sau đó tạo event:

```json
{
  "eventId": "evt-a-1001",
  "eventType": "payment.settled",
  "tenantId": "school-a",
  "orderId": "order-a-22",
  "paymentId": "payment-a-9",
  "schemaVersion": 1
}
```

Nếu một service tenant B có quyền publish vào topic chung và gửi event có `tenantId=school-a`, enrollment consumer có thể cấp quyền học cho A mà không có thanh toán thật.

### Checklist kiểm tra event isolation

1. Producer đã xác thực với broker và có ACL trên **topic đúng** chưa?
2. Producer có được tạo **loại event** này cho tenant/resource đó không?
3. Có chữ ký/MAC hoặc authenticated context end-to-end khi ranh giới tin cậy yêu cầu không?
4. Tenant ID có được gắn với danh tính producer hoặc đối chiếu từ dữ liệu thực?
5. Consumer có kiểm tra trạng thái thanh toán/hợp đồng trước khi cấp quyền không?
6. Replay, duplicate delivery và event đến sai thứ tự có làm phát sinh side effect chéo tenant không?
7. Dead-letter queue có được phân quyền và xác minh lại khi requeue không?
8. Job chạy nền có xóa tenant context giữa các tác vụ hay dùng chung biến toàn cục?

### Test cụ thể

Dùng producer thử nghiệm có quyền trên tenant B gửi event gắn resource của A; consumer phải từ chối hoặc xử lý theo policy không tạo thay đổi A. Thử lại qua retry, requeue, delayed event, batch consumer và event lỗi. Kiểm tra **bản ghi quyền học** ở DB, không chỉ response của broker.

## 14. Kiểm tra tenant context qua nhiều hop

Một request có thể đi qua gateway, service A, service B, database, cache và queue. Nguy cơ là mỗi thành phần lại có **nguồn tenant context khác nhau**.

### Quy tắc xuyên suốt

- Identity của caller phải được xác minh tại ranh giới đầu vào.
- Tenant của principal phải được xác nhận và ràng buộc với resource.
- Khi service A gọi B, B phải biết **workload nào đang gọi**, **gọi thay người dùng nào** (nếu có), audience và scope của delegation.
- Context được chuyển qua hop phải chống giả mạo và không được tăng quyền.
- Các service có quyền nền phải dùng credential và scope riêng, không bịa end-user ID để đi qua API.
- Những đường thao tác gián tiếp như queue và batch phải được bảo vệ với mức bảo đảm tương ứng.

### Một lỗi phổ biến

Gateway xác thực access token, sau đó thêm header `X-Tenant-ID: school-a`. Nếu client cũng có thể gửi header `X-Tenant-ID: school-b` và gateway không loại bỏ/ghi đè một cách nhất quán, backend có thể tin tenant B theo header giả.

Kiểm tra phải thử header trùng, khác chữ hoa thường, nhiều proxy, các đường gọi trực tiếp không qua gateway, đồng thời xác minh backend **không tin header đặc quyền do client kiểm soát**.

### Audience và confused deputy

Service B phải từ chối token dành cho service A khi thiếu token exchange/delegation phù hợp. Một service có quyền rộng không được thực hiện yêu cầu ngoài quyền của end-user chỉ vì workload identity của chính nó là hợp lệ.

## 15. Kiểm tra resource isolation và noisy neighbor

**Resource isolation** giới hạn khả năng một workload/tenant ảnh hưởng availability và performance của phần còn lại. Nó khác với cô lập dữ liệu: user A có thể không đọc được dữ liệu B, nhưng vẫn khiến request của B timeout bằng cách giữ hết connection pool.

### Các nguồn chia sẻ

- CPU, memory, disk I/O, storage và network bandwidth.
- Thread pool, connection pool, cache, database lock và queue capacity.
- API quota, rate limiting, broker partition và worker concurrency.
- Shared scheduler, database index, search cluster và background processing.
- Hạn mức KMS/secret service, token issuance và audit pipeline.

### Phân biệt bảo đảm mong muốn

| Kiểm soát | Tác dụng | Giới hạn |
|---|---|---|
| CPU/memory requests và limits | Điều phối và hạn chế mức tiêu thụ của container | Không tự đảm bảo latency mọi tenant |
| Namespace quota / LimitRange | Giới hạn lượng tài nguyên tạo và sử dụng | Không thay thế quota nghiệp vụ |
| API rate limit theo tenant/principal | Giới hạn request qua điểm vào | Có thể bị tránh qua batch, nhiều token hoặc endpoint khác |
| Bulkhead/worker pool | Phân tách năng lực xử lý | Pool chung hoặc downstream chung vẫn có thể nghẽn |
| Connection quota theo tenant | Ngăn một tenant giữ hết kết nối | Cần giới hạn ở DB và nơi tạo kết nối |
| Queue isolation và fair scheduling | Giảm ảnh hưởng của tenant gây tải | Một DLQ hoặc retry storm vẫn có thể gây nghẽn |
| Circuit breaker và backpressure | Giảm lan truyền lỗi, kiểm soát tải | Không được gây ra bypass authorization |

### Kiểm thử có giới hạn

Thiết lập workload tổng hợp có giới hạn và bảo vệ cho tenant A; đo latency, error rate, CPU/memory, queue lag, số connection của tenant B, so với tiêu chí SLO đặt trước. Tăng tải trong phạm vi đã được phép, dùng kill switch và quan sát hệ thống. Không cần tạo DoS thực tế hoặc thử quá tải production để chứng minh một thiếu sót.

Một kết quả "tenant B không bị ảnh hưởng" trong tải nhỏ **không chứng minh** cô lập ở mọi mức tải. Phải ghi phạm vi thử, số liệu, cấu hình và giới hạn kết luận.

## 16. Kiểm tra lỗi, fallback và fail securely

Isolation có thể bị vô hiệu khi các dịch vụ xác thực/quyền gặp lỗi hoặc khi tiến trình vào chế độ khẩn cấp.

| Tình huống | Lỗi thiết kế nguy hiểm | Kiểm tra mong đợi |
|---|---|---|
| Policy Decision Point timeout | `catch { return ALLOW }` | Không cấp quyền mới do thiếu quyết định |
| Database quyền không khả dụng | Tin tenant ID từ request | DENY hoặc retry an toàn |
| Redis/cache lỗi | Bỏ kiểm tra tenant vì "đang mất cache" | Lấy dữ liệu từ nguồn đủ tin cậy hoặc từ chối |
| Key/KMS lỗi | Bỏ kiểm tra chữ ký, dùng key mặc định | Không chấp nhận proof chưa verify |
| Namespace/quota policy chưa áp dụng | Workload chạy không giới hạn | Admission và kiểm tra runtime áp policy mong muốn |
| Broker retry | Consumer xử lý event hai lần | Dedupe/idempotency và business invariant |
| Rollback policy | Quay về `allow-all` | Rule tối thiểu đã kiểm tra, có review và rollback an toàn |
| Break-glass | Operator bỏ rào chắn toàn hệ thống | Quyền, phạm vi, thời gian, phê duyệt và audit rõ |
| Connection pool reused | Tenant context còn từ request trước | Reset context; test nhiều tenant xen kẽ |
| Backup/restore | Restore dữ liệu tenant B vào schema A | Xác minh mapping, quyền và dữ liệu sau phục hồi |

**Fail securely** không nhất thiết là dừng mọi chức năng khi phụ thuộc gặp lỗi. Ví dụ request đọc catalog công khai có thể tiếp tục từ cache đã xác minh; nhưng yêu cầu cấp quyền, hoàn tiền hoặc đọc dữ liệu riêng tư phải áp dụng policy chặt hơn.

## 17. Thiết kế test tích cực và âm tính cùng một bất biến

Một số bộ test chỉ kiểm tra user tenant A **không** đọc được tài liệu B, nhưng quên xác minh user A vẫn đọc được tài liệu của mình. Điều này dễ tạo hệ thống từ chối mọi thứ, an toàn bề ngoài nhưng không dùng được.

### Ma trận tối thiểu

| Test | Principal | Đối tượng | Kỳ vọng |
|---|---|---|---|
| Positive read | Student A | Bài nộp của A | ALLOW, đúng dữ liệu |
| Negative read | Student A | Bài nộp của B | DENY/không lộ dữ liệu |
| Positive teacher access | Teacher A | Bài của lớp A | ALLOW theo policy |
| Negative teacher access | Teacher A | Bài của lớp B | DENY |
| Negative cross-tenant update | Admin A | Role của user B | DENY, dữ liệu không đổi |
| Negative network | Workload A | DB tenant B | Kết nối trái policy bị chặn |
| Positive internal call | Workload A | Service được phép | Thành công qua authn/authz |
| Negative secret access | Workload A | Secret/key B | DENY ở secret manager |
| Negative event | Producer B | Event tạo quyền cho A | Không có side effect |
| Negative availability | Tenant A gây tải có kiểm soát | SLO của B | Nằm trong ngưỡng thiết kế |

### Các cấp kiểm thử

1. **Unit / property test:** policy engine, phép ánh xạ tenant và bất biến theo resource.
2. **Integration test:** API/DB/queue/KMS với principal và tài nguyên thử nghiệm thật.
3. **End-to-end test:** từ ingress tới side effect, xác nhận cache/outbox/storage.
4. **Infrastructure verification:** kiểm tra policy đang được triển khai và hành vi network/workload thật.
5. **Fault injection:** tắt/tăng độ trễ dependency trong test environment để xác minh fallback.
6. **Post-deploy validation:** smoke tests cho đường ALLOW/DENY, phát hiện cấu hình khác với môi trường đã kiểm thử.

Unit test của một hàm `isAllowed()` không đủ chứng minh rằng mọi route thực tế đều gọi hàm ấy. Cần test từ **đường vào thật** và đo trạng thái sau request.

## 18. Ví dụ test API cô lập tenant

Pseudocode sau mô tả test chạy với **tenant và tài khoản thử nghiệm**. Có thể triển khai bằng framework HTTP integration test hiện có; cách cấp token tùy ứng dụng.

```typescript
type TestIdentity = {
  token: string;
  tenantId: string;
};

async function assertIsolation(
  studentA: TestIdentity,
  studentB: TestIdentity,
  submissionA: string,
  submissionB: string,
): Promise<void> {
  const own = await testClient.get(
    "/submissions/" + submissionA,
    { token: studentA.token },
  );
  expect(own.status).toBe(200);
  expect(own.body.tenantId).toBe(studentA.tenantId);

  const other = await testClient.get(
    "/submissions/" + submissionB,
    { token: studentA.token },
  );
  expect([403, 404]).toContain(other.status);
  expect(JSON.stringify(other.body)).not.toContain("SECRET-B-CANARY");

  const before = await adminFixture.readSubmission(submissionB);
  const attempt = await testClient.patch(
    "/submissions/" + submissionB,
    { score: 100, tenantId: studentB.tenantId },
    { token: studentA.token },
  );
  expect([403, 404]).toContain(attempt.status);

  const after = await adminFixture.readSubmission(submissionB);
  expect(after).toEqual(before);
  expect(
    await adminFixture.findSideEffectsForSubmission(submissionB)
  ).toEqual([]);
}
```

**Giới hạn ví dụ:** `adminFixture` là thành phần của hệ thống test được phép kiểm tra trạng thái, không phải quyền mà ứng dụng cung cấp cho attacker. Trước test phải cô lập dữ liệu và xóa các side effect cũ của fixture; ngoài thực tế còn kiểm tra queue, log, cache và thao tác trễ sau thời gian xử lý.

### Property-based / metamorphic tests

Thay vì chỉ thử một cặp A/B, sinh nhiều principal/resource/tenant giả và kiểm tra:

> Với một actor có scope đúng cho tenant T, việc thay ID tài nguyên bằng một object thuộc tenant U khác T phải giữ kết quả DENY và trạng thái U không thay đổi, trừ trường hợp chia sẻ đã được cấp quyền rõ ràng.

Trường hợp chia sẻ liên tenant cần được đánh dấu trong fixture và kiểm tra quyền chia sẻ độc lập, tránh test từ chối nhầm thao tác hợp pháp.

## 19. Kiểm tra nhiều request đồng thời và thay đổi quyền

Isolation có thể bị phá khi hệ thống kiểm tra quyền rồi thực hiện sau một khoảng trễ.

### Kịch bản TOCTOU

- User A được xem tệp X lúc `t1`.
- Chủ tài nguyên thu hồi quyền ở `t2`.
- Export job bắt đầu hoặc tiếp tục ở `t3` nhưng dùng quyền đã cache tại `t1`.

Kết luận tùy hợp đồng nghiệp vụ: một số export cần re-check trước khi tải hoặc khi thực hiện truy vấn; một số tác vụ đã được phê duyệt hợp lệ có chính sách tiếp tục riêng. **Điều cần kiểm tra** là chính sách được định nghĩa rõ và hệ thống thực thi nhất quán.

### Kiểm tra ghi có điều kiện

```sql
UPDATE enrollments
SET status = 'active',
    version = version + 1
WHERE id = :enrollment_id
  AND tenant_id = :verified_tenant_id
  AND status = 'pending'
  AND version = :expected_version
RETURNING id;
```

Bên gọi phải kiểm tra số dòng được cập nhật. SQL này minh họa ràng buộc trạng thái/tenant và chống ghi đè đồng thời; nó **không** tự kiểm tra bằng chứng thanh toán hoặc quyền actor. Những kiểm tra nghiệp vụ đó vẫn phải tồn tại tại đúng transaction hoặc thiết kế nhất quán tương đương.

### Test đồng thời

- Hai tenant thử update cùng ID dạng cục bộ; không ghi nhầm tenant.
- Một request thu hồi quyền cạnh tranh với request sửa object; áp dụng policy về thời điểm hiệu lực.
- Hai consumer cùng nhận event; không tạo grant hai lần.
- Một job dài chạy qua lần đổi policy; không tiếp tục với quyền vượt hạn.
- Kết nối DB/session được reuse song song; tenant context không chảy sang request khác.

## 20. Quan sát, audit và giới hạn bằng chứng

### Log cần có

- Principal/workload đã được xác thực, tenant/resource **ở mức cần thiết**, action, nguồn gọi.
- Decision `ALLOW`/`DENY`, policy ID/version và mã lý do từ chối.
- Dấu vết request/trace và liên kết event/transaction để kiểm tra side effect.
- Thời điểm thay role, policy, trust root, secret grant, network rule và workload identity.
- Các hoạt động admin/break-glass có người chịu trách nhiệm và thời hạn.
- Kết quả test kiểm tra cô lập sau triển khai, drift so với chính sách mong muốn.

Không ghi bearer token, secret, password, private key, plaintext KMS, toàn bộ dữ liệu riêng tư hoặc nội dung từ tenant khác vào ticket. Với metrics, tránh dùng nhãn tenant/user cardinality quá lớn hoặc làm lộ danh tính.

### Bộ chỉ số tham khảo

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ request bị chặn vì sai tenant/resource | Phát hiện lỗi tích hợp hoặc dò quyền |
| Tỷ lệ endpoint có test authz theo object | Bao phủ kiểm thử lớp dữ liệu |
| Tỷ lệ workload đáp ứng ingress/egress policy | Bao phủ cô lập mạng |
| Số principal với quyền wildcard hoặc BYPASSRLS | Rủi ro đặc quyền rộng |
| Số tìm thấy đường đọc/ghi không qua PEP | Khoảng trống isolation thực tế |
| Số bản ghi/export/cache cross-tenant phát hiện | Cảnh báo rò rỉ cần điều tra |
| Thời gian thu hồi quyền tới khi mọi node ngừng chấp nhận | Tính nhất quán policy |
| Ảnh hưởng p95/p99 latency của tenant B khi A tăng tải thử | Chất lượng resource isolation |

Các chỉ số là tín hiệu, không phải chứng minh tuyệt đối. Tỷ lệ DENY bằng 0 có thể do không có attacker, hoặc do bộ kiểm soát không được gọi. Phải đối chiếu với test âm tính và audit về đường thực thi.

## 21. Lập bằng chứng verification và tiêu chí chấp nhận

Một kết luận "isolation: PASS" phải kèm phạm vi có thể kiểm chứng:

| Trường | Nội dung cần ghi |
|---|---|
| Phạm vi | Dịch vụ, API, tenant, environment, loại dữ liệu, phiên bản build |
| Invariant | Điều kiện không được vi phạm và đường tác động |
| Attacker model | Quyền ban đầu và khả năng của actor |
| Enforcement | Cơ chế PEP, IAM, DB policy, network rule và nguồn dữ liệu quyền |
| Test | Test ID, positive/negative cases, fault/concurrency nếu cần |
| Bằng chứng | Status, DB state before/after, audit decision, trace/config version |
| Giới hạn | Đường không được kiểm tra, hạ tầng phụ thuộc, tải chưa phủ |
| Owner | Ai chịu trách nhiệm sửa và xác nhận |
| Quyết định | PASS, FAIL hoặc NEEDS_EVIDENCE theo tiêu chí đã phê duyệt |

### Mẫu finding hữu ích

> **ISO-VERIFY-004-01** — Worker `report-export` có thể đọc object storage của tenant B khi dùng identity tenant A. Test request qua API trả 403 nhưng đường S3 trực tiếp bằng service principal vẫn truy cập được. Rủi ro: lộ báo cáo giữa hai trường. Đề nghị: thu hẹp IAM theo prefix/bucket hoặc cơ chế phân tách mạnh hơn, kiểm tra ownership khi cấp signed URL và thêm integration test từ identity worker thật. Chỉ đóng finding khi cả đường API và đường storage không còn trả dữ liệu B.

Điểm quan trọng là **kiểm tra tại đường vượt ranh giới** chứ không chỉ tại lớp đã biết hoạt động đúng.

## 22. Tình huống thực hành: hai trường học dùng chung một nền tảng

### Bối cảnh

Nền tảng có tenant `school-a` và `school-b`, mỗi tenant sở hữu học viên, lớp, bài nộp, tệp đính kèm và báo cáo. Các service dùng chung Kubernetes cluster, PostgreSQL và object storage; cache Redis dùng chung. Event `grade.published` được gửi qua broker để tạo email. Nhân viên hỗ trợ có màn hình xem hồ sơ học viên.

Thiết kế hiện tại:

- API truy vấn `submissions` bằng ID mà không luôn lọc `tenant_id`.
- RLS chỉ bật cho một số bảng; role app có quyền quá rộng trên một schema.
- Cache key `submission:{id}` không chứa tenant hay policy context.
- Worker import CSV dùng một service account có quyền ghi toàn bộ tenant.
- Reporting service dùng chung secret để truy cập object storage của mọi trường.
- Broker topic dùng chung; consumer tin trường `tenantId` từ payload.
- Khi PDP lỗi, service tạm bỏ kiểm tra authorization đối với export.
- Một trường có thể khởi tạo nhiều job nặng chiếm toàn bộ worker pool.

### Nhiệm vụ

1. Viết ít nhất sáu bất biến isolation về data, write, network, secrets, event và availability.
2. Vẽ luồng dữ liệu, xác định những đường đi không qua API chính.
3. Lập ma trận actor × tenant × resource × action với hai trường.
4. Chỉ ra cách kiểm tra ở DB, RLS, API, cache, storage, broker và job import.
5. Thiết kế test cho một admin `school-a` cố cập nhật bài nộp của `school-b`.
6. Thiết kế test với cache được làm nóng từ `school-b` trước khi gọi từ `school-a`.
7. Xử lý kết nối pool DB khi request xen kẽ hai tenant.
8. Đưa ra policy khi PDP mất kết nối, tránh việc export dữ liệu không có quyết định quyền.
9. Kiểm thử sự kiện `grade.published` giả từ producer khác tenant, cùng tình huống duplicate event.
10. Xây tiêu chí hiệu năng khi tenant A tạo tải có kiểm soát nhưng tenant B vẫn phải giữ SLO.
11. Lập bằng chứng kết quả và định nghĩa điều kiện để cho phép release.

### Hướng giải tham khảo

- Tại service và database, ràng buộc request với verified tenant/user, kiểm tra owner và quan hệ quyền; áp RLS bằng role không có bypass và test connection pooling.
- Cache/exports phân tách theo tenant và context quyền, hoặc cache dữ liệu công khai khi có chính sách chia sẻ; signed URL giới hạn object và thời hạn.
- Workload import được cấp scope theo tenant/job; từng record phải validate và không bỏ business invariant.
- Object storage và KMS có IAM phù hợp theo tenant/workload; token/secret của reporting không trở thành credential đa quyền không giám sát.
- Event consumer kiểm tra danh tính nguồn phát, tenant/resource, schema, quyền và trạng thái; xử lý idempotency.
- Khi PDP lỗi, export nhạy cảm bị từ chối hoặc dùng quyết định cache đã được phê duyệt cho đúng principal/resource/thời hạn.
- Tách worker pool/queue quota, áp resource limits và đo ảnh hưởng liên tenant dưới tải giới hạn.
- Release chỉ sau khi test âm tính từ mọi đường cho thấy **không rò dữ liệu, không ghi chéo, không vượt quyền** trong phạm vi đã định, đồng thời test tích cực vẫn hoạt động.

## 23. Checklist kiểm tra isolation trước release

- [ ] Đã xác định rõ principal, tenant, môi trường, loại tài nguyên và những ranh giới phải cô lập.
- [ ] Có bất biến kiểm chứng được cho đọc, ghi, secret, network, event, control plane và availability.
- [ ] Đã lập ma trận ALLOW/DENY có cả trường hợp chia sẻ hợp lệ.
- [ ] Kiểm thử mọi đường tác động: API, RPC, GraphQL, search, export, batch, admin, queue, object storage.
- [ ] Principal/tenant context lấy từ nguồn đã xác thực, không tin mỗi dữ liệu client khai.
- [ ] Kiểm tra quyền theo object và tenant trước khi thực hiện side effect.
- [ ] DB query, RLS, role đặc biệt, view/function, pooling và migration path được kiểm thử.
- [ ] Cache key, CDN, session, pagination cursor và signed URL không lộ dữ liệu giữa tenant.
- [ ] NetworkPolicy/SG/IAM được kiểm chứng bằng hành vi thực, không chỉ xem cấu hình.
- [ ] Container/workload không có privilege, host mount và credential vượt nhu cầu.
- [ ] Khóa/secret KMS được giới hạn theo tenant/workload và có test DENY.
- [ ] Event producer/consumer, DLQ/retry và job background kiểm tra quyền ở ranh giới đúng.
- [ ] Có test race, stale policy, đổi role và thu hồi quyền.
- [ ] Có test lỗi IdP/PDP/KMS/DB/cache; không tự chuyển sang cho phép ngoài policy.
- [ ] Resource quota và noisy-neighbor được đo với phạm vi/SLO đã nêu.
- [ ] Test âm tính xác minh **trạng thái sau request** chứ không chỉ mã lỗi.
- [ ] Có audit và metric đủ điều tra, không giữ token/secret hoặc dữ liệu riêng tư của tenant khác.
- [ ] Báo cáo ghi rõ cấu hình, phiên bản, kết quả, giới hạn và owner xử lý finding.

## 24. Ghi nhớ

**Kiểm tra isolation** là quá trình chuyển yêu cầu "các miền không được tác động trái phép lẫn nhau" thành **bất biến, ma trận quyền và bằng chứng thử nghiệm**. Isolation phải được kiểm tra ở đúng đường thực thi: dữ liệu, mạng, workload, secret, event, cache, control plane và tài nguyên chia sẻ. Một mạng được phân đoạn hoặc một policy đã khai báo không đủ nếu ứng dụng vẫn có đường đọc/ghi chéo ranh giới.

Trong kiến trúc an toàn, mỗi principal chỉ có quyền tối thiểu, dữ liệu và thao tác được ràng buộc đúng tenant/resource, lỗi dependency không tạo fallback cấp quyền, và kết quả từ chối không để lại side effect. Bài kiểm tra tốt luôn có cả **ca được phép** lẫn **ca bị từ chối**, được thực hiện với identity và dữ liệu thử nghiệm phù hợp, có đối chiếu trạng thái thực và ghi rõ giới hạn kết luận.
