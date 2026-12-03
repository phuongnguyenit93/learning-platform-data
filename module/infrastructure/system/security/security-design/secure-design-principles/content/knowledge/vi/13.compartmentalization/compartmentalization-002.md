# Chia hệ thống thành vùng ảnh hưởng

## 1. Mục tiêu của compartmentalization

**Compartmentalization (phân khoang, phân vùng ảnh hưởng)** là nguyên tắc thiết kế hệ thống theo đó dữ liệu, quyền truy cập, quy trình xử lý và tài nguyên được đặt trong **những miền có ranh giới kiểm soát rõ ràng**. Nếu một thành phần bị xâm nhập, cấu hình sai hoặc gặp sự cố, tác động lý tưởng sẽ **bị giới hạn trong phạm vi miền được giao**, thay vì lan sang toàn bộ hệ thống.

Một nền tảng đào tạo có nhiều trường học (tenant) có thể có người dùng, điểm số, tài liệu, worker chuyển đổi file, hệ thống lưu trữ và khóa mã hóa. Nếu tất cả worker cùng sử dụng một credential quản trị có quyền đọc toàn bộ điểm số của tất cả tenant, một worker bị xâm nhập có thể khiến dữ liệu của nhiều tổ chức bị lộ. Khi worker chỉ được xử lý một loại job, có danh tính riêng và chỉ truy cập dữ liệu trong phạm vi cần thiết, **bán kính ảnh hưởng (blast radius)** sẽ giảm đáng kể.

**Chia hệ thống thành vùng ảnh hưởng** không chỉ là tạo nhiều subnet hoặc nhiều container. Một vùng có ý nghĩa khi ranh giới của nó được **thực thi** bằng những cơ chế phù hợp như IAM, phân quyền đối tượng, cô lập dữ liệu, danh tính dịch vụ, kiểm soát mạng, quota, quản lý khóa và giám sát.

### 1.1. Các câu hỏi quan trọng

Khi xem xét kiến trúc, hãy tự hỏi:

1. Nếu **một tài khoản** bị chiếm quyền, actor có thể xem, sửa hoặc xóa những tài nguyên nào?
2. Nếu **một service hoặc worker** bị khai thác, nó có thể gọi những API nội bộ, đọc secret hoặc di chuyển ngang đến đâu?
3. Nếu **một tenant** gửi lượng request bất thường, các tenant còn lại có bị cạn tài nguyên hay không?
4. Nếu **một khóa mã hóa, token hoặc tài khoản quản trị** bị lộ, phạm vi dữ liệu chịu ảnh hưởng là gì?
5. Nếu **một cluster, vùng triển khai hoặc dịch vụ phụ thuộc** ngừng hoạt động, lỗi có lan sang những chức năng khác không?
6. Ai có quyền **thay đổi ranh giới phân vùng**, và bản thân quyền đó được bảo vệ ra sao?
7. Khi cần khôi phục, có thể **cô lập, thu hồi, phục hồi riêng một miền** mà không dừng toàn bộ hệ thống không?

Không có một con số “số vùng càng nhiều càng tốt”. Mục tiêu là chọn các vùng vừa đủ để đáp ứng **mô hình đe dọa, yêu cầu nghiệp vụ và khả năng vận hành**.

## 2. Vùng ảnh hưởng là gì và vì sao cần đặt ranh giới?

**Vùng ảnh hưởng** là phạm vi mà một lỗi, hành vi trái phép hoặc sự cố có thể tác động với những quyền và phụ thuộc đang tồn tại. Đây là khái niệm về **tác động thực tế**, không nhất thiết trùng một mạng, một namespace hay một service.

Ví dụ:

- Vùng dữ liệu: hồ sơ và điểm số của **tenant A**, không bao gồm tenant B.
- Vùng quyền: tài khoản `preview-worker` chỉ có thể đọc file nguồn của job và ghi bản preview, không có quyền cập nhật điểm.
- Vùng tính toán: nhóm worker xử lý tệp đính kèm dùng giới hạn CPU/RAM, không chiếm hết tài nguyên của API chấm bài.
- Vùng bí mật: khóa ký chứng chỉ không dùng chung với khóa mã hóa tài liệu; quyền giải mã chỉ cấp cho service phù hợp.
- Vùng thay đổi: bản triển khai một chức năng hoặc tenant có thể rollback mà không cần thay đổi toàn bộ hệ thống.
- Vùng lỗi: quá tải queue chuyển đổi video không chặn đường xem kết quả học tập.

### 2.1. Phân biệt các khái niệm gần nhau

| Khái niệm | Câu hỏi trọng tâm | Liên hệ với chia vùng ảnh hưởng |
| --- | --- | --- |
| **Compartmentalization** | Nếu một miền bị ảnh hưởng, tác động lan đến đâu? | Phân chia các miền và kiểm soát giao tiếp giữa chúng. |
| **Least privilege** | Một principal cần quyền tối thiểu nào? | Mỗi miền giới hạn quyền người dùng và workload. |
| **Network segmentation** | Kết nối nào được đi qua mạng? | Một lớp ranh giới, không tự thay thế phân quyền nghiệp vụ. |
| **Fault isolation / failure domain** | Lỗi kỹ thuật nào có thể lan truyền? | Giảm lỗi chung qua tài nguyên, quota và dependency. |
| **Defense in depth** | Nếu một lớp bảo vệ thất bại, còn lớp nào? | Đặt các kiểm soát bổ sung cả bên trong và tại biên miền. |
| **Non-bypassability** | Có đường nào đi vòng qua kiểm soát hay không? | Mọi đường vào miền phải tuân thủ quy tắc giao tiếp. |
| **Complete mediation** | Mỗi lần truy cập có kiểm tra quyền hiệu lực không? | Ranh giới không chỉ được kiểm tra lúc bắt đầu phiên. |
| **Separation of duties** | Một người có thể tự thực hiện cả chuỗi tác động lớn không? | Chức năng đề xuất, duyệt và thực thi có miền quyền độc lập. |

Một cluster được chia thành nhiều namespace **không tự động** tạo các miền bảo mật độc lập. Nếu tất cả pod cùng được phép lấy một secret quản trị hoặc cùng truy cập database bằng root credential, các namespace có thể chỉ tạo phân nhóm quản lý.

### 2.2. Hai chiều ảnh hưởng cần đánh giá

**Ảnh hưởng bảo mật:** tính bí mật, toàn vẹn và quyền kiểm soát có thể bị phá vỡ; ví dụ một worker bị xâm nhập đọc dữ liệu tenant khác.

**Ảnh hưởng khả dụng/vận hành:** một lỗi, tấn công từ chối dịch vụ, deploy lỗi hoặc phụ thuộc hỏng làm bao nhiêu chức năng và khách hàng không hoạt động.

Một thiết kế có thể cách ly dữ liệu tốt nhưng vẫn dùng **một shared queue không có quota**, khiến một tenant quá tải làm tất cả tenant chậm. Ngược lại, có thể phân vùng tài nguyên tính toán tốt nhưng mọi service vẫn dùng khóa giải mã chung. Cần xem cả hai chiều.

## 3. Từ trust boundary đến bản đồ vùng ảnh hưởng

**Trust boundary (ranh giới tin cậy)** là nơi danh tính, dữ liệu hoặc thẩm quyền đi từ miền này sang miền khác. Bản đồ vùng ảnh hưởng phải cho thấy cả **đường gọi hợp lệ** và **đường lan tác động nếu một miền bị chiếm quyền**.

```mermaid
flowchart LR
    U["User / Internet"]
    G["Gateway"]
    A["Learning API"]
    P["AuthZ Service"]
    D1[("Dữ liệu Tenant A")]
    D2[("Dữ liệu Tenant B")]
    Q[("Job Queue")]
    W["Conversion Worker"]
    OBJ[("Object Storage")]
    LOG[("Audit")]

    U --> G --> A
    A --> P
    A -->|"Kiểm tra đúng tenant"| D1
    A -->|"Kiểm tra đúng tenant"| D2
    A -->|"Tạo job có scope"| Q
    Q --> W
    W -->|"Đọc/ghi theo job"| OBJ
    A -.-> LOG
    W -.-> LOG
```

Sơ đồ là **mô hình khái niệm**, không phải khẳng định dùng một database hay nhiều database. Hai khối “Dữ liệu Tenant A/B” là hai **miền logic**; chúng có thể cùng hạ tầng vật lý nhưng cần bảo đảm tách dữ liệu bằng cơ chế đã chọn. Worker không có đường cần thiết để sửa điểm hoặc đọc mọi tenant chỉ vì có thể kết nối mạng.

### 3.1. Lập bảng vùng và giao diện qua biên

| Miền | Tài sản | Caller được phép | Hành động qua biên | Không được phép |
| --- | --- | --- | --- | --- |
| **Client** | Phiên người dùng, dữ liệu nhập | Người dùng đã xác thực | Gửi request qua Gateway | Tự cấp `is_admin` hoặc tenant. |
| **Learning API** | API bài nộp, điểm, enrollment | Gateway và caller được định danh | Đọc/sửa theo action, resource, tenant | Gọi chức năng admin không đúng quyền. |
| **AuthZ/policy** | Quyết định quyền, quan hệ | Các PEP được ủy quyền | Trả quyết định có hiệu lực | Trả `ALLOW` cho thông tin thiếu hoặc không xác minh được. |
| **Conversion Worker** | Job và tệp cần xử lý | Scheduler/queue được kiểm soát | Đọc input, ghi preview đúng job | Truy cập bảng điểm, khóa ký, secret khác. |
| **Tenant data** | Hồ sơ/điểm/tài liệu riêng | Service có quyền đối tượng phù hợp | Truy vấn/ghi trong scope | Truy cập chéo tenant bằng ID hoặc query tùy ý. |
| **Control plane/ops** | IAM, deploy, secret, policy | Nhân sự/automation có thẩm quyền | Thay đổi có phê duyệt, audit | Một worker nghiệp vụ tự cấp quyền quản trị. |

Một biên có thể được **đi qua hợp lệ**, ví dụ Learning API cần đọc dữ liệu của nhiều tenant để phục vụ request đúng quyền. Mục tiêu không phải chặn tất cả giao tiếp mà là **giới hạn điều kiện, phạm vi, danh tính và hành động** tại mỗi lần đi qua.

## 4. Chọn cách chia vùng dựa vào tài sản và rủi ro

Có nhiều trục chia vùng. Không nên chọn chỉ một trục (như subnet) rồi suy ra rằng mọi rủi ro đã được cô lập.

| Trục | Ví dụ | Kiểm soát có thể áp dụng | Rủi ro còn lại |
| --- | --- | --- | --- |
| **Tenant/khách hàng** | Tổ chức A và B | Scope tenant, authorization ở API, giới hạn truy vấn, DB policy hoặc DB riêng | Service có đặc quyền toàn bộ dữ liệu vẫn là điểm lan tác động. |
| **Độ nhạy dữ liệu** | Hồ sơ công khai và hồ sơ tài chính | Phân loại dữ liệu, quyền đọc/ghi, mã hóa/khóa riêng theo phạm vi | Log/backup/search index có thể tạo bản sao ngoài vùng. |
| **Chức năng nghiệp vụ** | Chấm điểm, thông báo, phát hành chứng chỉ | API permission riêng, workload identity riêng | Một service chung có thể làm confused deputy. |
| **Môi trường** | Dev, staging, production | Tài khoản cloud/project, secret, IAM và network tách biệt | Dùng chung credential hoặc CI/CD có quyền mọi môi trường. |
| **Mức đặc quyền** | API thường và admin/control plane | Phân quyền quản trị, SoD, JIT/break-glass, audit | Superuser hoặc key quản trị chung vượt mọi vùng. |
| **Tài nguyên/khả dụng** | Queue video và API điểm | Quota, backpressure, pool/queue riêng khi cần | Database, IdP hoặc mạng chung còn là điểm lỗi. |
| **Khu vực/pháp lý** | Dữ liệu theo vùng địa lý | Data residency, truy cập theo region và chính sách lưu/backup | Luồng sao chép, support, analytics có thể vượt vùng. |
| **Vòng đời khóa** | Khóa chứng chỉ và khóa mã hóa tài liệu | Key ownership/scope, KMS grants, rotation và revoke | Quyền gọi KMS quá rộng có thể ảnh hưởng nhiều tập dữ liệu. |

### 4.1. Không phân vùng theo sơ đồ tổ chức một cách máy móc

Tổ chức có thể có ba phòng ban, nhưng một workflow cần dùng dữ liệu của cả ba. Ngược lại, một phòng ban có thể vận hành dữ liệu công khai và dữ liệu cực nhạy. **Ranh giới nên phản ánh tài sản, mối đe dọa, quyền thực thi và hậu quả khi bị xâm nhập**, thay vì chỉ phản ánh cơ cấu nhân sự hoặc sở thích triển khai.

### 4.2. Định nghĩa phạm vi vỡ trận (*blast radius*) trước khi chọn công nghệ

Ví dụ mục tiêu:

> **OBJ-ISOLATION-01:** Nếu `preview-worker` của môi trường production bị chiếm quyền trong giới hạn năng lực của service account, actor không thể đọc/sửa điểm số, sử dụng khóa ký chứng chỉ hoặc truy cập dữ liệu tenant ngoài phạm vi job đã được ủy quyền.

> **OBJ-ISOLATION-02:** Khi một tenant tạo lượng job chuyển đổi lớn hơn mức cho phép, hệ thống phải giới hạn tác động lên queue và worker, không làm API tra cứu điểm của tenant khác mất khả dụng vượt mức SLO đã quy định.

Hai mục tiêu tạo cơ sở cho IAM, network policy, quyền database, quota, giám sát và **kiểm thử thực tế**, thay vì khẩu hiệu “tách worker sang namespace khác”.

## 5. Phân vùng danh tính và đặc quyền

Quyền thường là con đường khiến tác động **vượt qua ranh giới mạng**. Một credential dùng chung có thể mở toàn bộ vùng chỉ bằng một lần bị lộ.

### 5.1. Các vai trò nên được tách

- **Người dùng cuối:** quyền theo tenant, lớp, dự án, đối tượng, action và trạng thái.
- **Service nghiệp vụ:** quyền gọi API nội bộ đúng chức năng, không có quyền sửa IAM hoặc đọc toàn bộ secret.
- **Worker:** quyền xử lý queue/job và dữ liệu cần thiết, không thừa quyền của API chính.
- **Operator:** quyền quan sát và thao tác vận hành được phân phạm vi, không tự động có quyền đọc dữ liệu cá nhân.
- **Deployment automation:** quyền deploy đúng service/môi trường, không giữ một master credential dùng chung cho mọi ứng dụng.
- **Security administrator:** quản lý policy/khóa theo phân cấp và kiểm soát phê duyệt phù hợp.
- **Break-glass principal:** quyền đặc biệt cho sự cố, có điều kiện kích hoạt, thời hạn, audit và hậu kiểm.

### 5.2. Bảng quyền minh họa

| Principal | Cho phép | Không cho phép |
| --- | --- | --- |
| `learning-api-prod` | Gọi policy; truy xuất bảng học tập qua quyền DB được giới hạn | Đọc khóa ký chứng chỉ hoặc sửa IAM global. |
| `preview-worker-prod` | Nhận `preview-job`, đọc input đã được cấp, ghi output đã định | Sửa điểm, export toàn bộ tenant hoặc delete backup. |
| `grade-publisher-prod` | Công bố điểm của job đã duyệt và đúng phạm vi | Tự tạo approval hoặc cấp role `admin`. |
| `notification-worker-prod` | Gửi thông báo theo event được ủy quyền | Giải mã nội dung nhạy cảm ngoài template cần gửi. |
| `audit-reader` | Đọc bản ghi audit được phép để điều tra | Xóa/sửa audit hoặc tự thay policy nguồn. |

Quyền cần được kiểm tra ở **cả hai đầu**: caller có thể kết nối và được xác thực, nhưng server vẫn cần biết caller có được phép thực hiện **action trên resource này** không. Một header `X-Service-Name` tự khai hoặc private IP không phải bằng chứng quyền.

### 5.3. Giảm quyền leo thang chéo miền

Đặc biệt kiểm tra các đường từ workload ít đặc quyền sang control plane:

- Service account có thể đọc/ghi secret của principal khác không?
- Có quyền tạo service account, attach role, sửa policy hoặc chạy container privileged không?
- CI/CD có quyền thay đổi production ngoài phạm vi dự án không?
- Có thể yêu cầu một service quyền cao thực hiện thao tác thay actor chưa đủ quyền (*confused deputy*) không?
- Audit có ghi **initiating actor** và **effective workload identity** khi thực hiện thay mặt không?

Mục tiêu là tránh trường hợp một miền nhỏ bị chiếm quyền rồi **tự cấp quyền đi tới tất cả miền khác**.

## 6. Phân vùng dữ liệu và bảo vệ chéo tenant

Ở ứng dụng nhiều tenant, câu hỏi quan trọng là **ranh giới dữ liệu có được thực thi trên mọi đường truy cập không**. Có thể dùng database riêng cho tenant, schema riêng hoặc các bảng chung có `tenant_id`. Mỗi lựa chọn có chi phí và đặc tính cách ly khác nhau.

### 6.1. Các mô hình triển khai

| Mô hình | Lợi ích | Rủi ro/công việc cần giải quyết |
| --- | --- | --- |
| **Database riêng mỗi tenant** | Có cơ hội tách credential, backup, cấu hình và tài nguyên rõ hơn | Nhiều database cần lifecycle, migration, giám sát; control plane/admin dùng chung vẫn có thể vượt miền. |
| **Schema riêng mỗi tenant** | Có thể giới hạn cấu trúc, quyền và phạm vi trên cùng DB engine | Cần kiểm tra search path, grants, migration và quyền cross-schema. |
| **Bảng chung có tenant key** | Tận dụng vận hành và tài nguyên chia sẻ, phù hợp nhiều ứng dụng SaaS | Mỗi đường truy vấn/write phải thực thi tenant scope; một lỗi query/ORM có thể gây cross-tenant. |
| **Phân vùng dữ liệu theo độ nhạy** | Tách dữ liệu học tập cơ bản khỏi thông tin đặc biệt nhạy cảm | Các bảng join, bản sao cache/index/analytics dễ tái trộn dữ liệu. |

**Một database riêng không tự bảo đảm an toàn** nếu ứng dụng dùng chung một credential có quyền truy cập tất cả. **Một database chung không tự động không an toàn** nếu hệ thống có cơ chế phân quyền theo tenant chắc chắn và được kiểm chứng. Quyết định cần dựa trên threat model, yêu cầu cô lập, vận hành và khả năng phục hồi.

### 6.2. Anti-pattern: truy vấn không scope

```python
# Pseudocode CÓ LỖ HỔNG: không dùng trong thực tế.
def get_grade(request, grade_id):
    actor = verify_user(request)
    if actor is None:
        raise Unauthorized()

    # Biết ID là xem được dù grade thuộc tenant khác.
    return db.grades.find_by_id(grade_id)
```

Thiết kế phù hợp hơn:

```python
# Pseudocode minh họa, không phải implementation production.
def get_grade(request, grade_id):
    actor = verify_user(request)
    if actor is None:
        raise Unauthorized()

    active_tenant = verify_tenant_membership(actor)
    grade = db.grades.find_scoped(
        grade_id=grade_id,
        tenant_id=active_tenant.id,
    )
    if grade is None:
        raise NotFound()

    decision = policy.evaluate(
        subject=actor,
        action="grade:read",
        resource=grade,
        context={"tenant_id": active_tenant.id},
    )
    if decision != "ALLOW":
        raise Forbidden()

    return serialize_allowed_grade_fields(actor, grade)
```

Đoạn thứ hai có **hai lớp bổ sung**: truy vấn đã giới hạn tenant và phân quyền nghiệp vụ theo actor/resource. Nhưng phải áp dụng cùng tiêu chí cho **export, batch, GraphQL, search, file download, job, admin tool và cache**. Một đường truy vấn vô tình bỏ `tenant_id` có thể phá thiết kế.

### 6.3. Bảo vệ tại database, không chỉ trong API

Tùy công nghệ, có thể cân nhắc **row-level security (RLS)**, view có quyền phù hợp, DB role tách biệt và kiểm soát transaction context. Ví dụ khi dùng RLS, cần đặc biệt lưu ý:

- Tenant context phải do service xác minh và gắn với DB session/transaction đúng cách, không lấy trực tiếp từ input client.
- Quyền owner, superuser hoặc vai trò bypass RLS phải được kiểm soát; **không cho ứng dụng thường dùng role có thể vượt RLS**.
- Connection pooling cần tránh **rò context của request trước sang request sau**.
- Truy vấn background/reporting cần cơ chế scope và quyền riêng.
- Dữ liệu ở backup, search index, cache, object store và analytics cũng cần ranh giới tương ứng.

Không xem RLS là giải pháp duy nhất: lỗi ở chính sách RLS, cấp nhầm quyền DB hoặc thay đổi dữ liệu qua đường không thuộc RLS vẫn cần kiểm soát bổ sung.

## 7. Phân vùng mạng và danh tính dịch vụ

Network segmentation hữu ích để giảm số service có thể **liên lạc** với một miền nhạy cảm. Nhưng mạng **không quyết định đủ quyền nghiệp vụ**.

```mermaid
flowchart TB
    subgraph edge["Edge zone"]
      G["Gateway"]
    end
    subgraph app["Application zone"]
      API["Learning API"]
      POLICY["Policy Service"]
    end
    subgraph workers["Untrusted-content processing"]
      Q["Conversion Queue"]
      W["File Conversion Worker"]
    end
    subgraph data["Sensitive data zone"]
      DB[("Grade DB")]
      STORE[("Private File Store")]
    end
    G --> API
    API --> POLICY
    API --> DB
    API --> Q
    Q --> W
    W -->|"Chỉ file/job đúng scope"| STORE
```

**Mũi tên là những đường được thiết kế cần kiểm tra**, không phải chứng nhận rằng những đường còn lại chắc chắn bị chặn ở hạ tầng.

Có thể đặt các quy tắc như:

- Conversion Worker **không cần** đường đến Grade DB hoặc IAM admin API.
- Grade DB chỉ nhận kết nối từ service được chỉ định, dùng DB role giới hạn.
- Worker nhận input qua job đã được cấp quyền, không chấp nhận URL tùy ý gây kết nối đến control plane.
- mTLS hoặc workload identity xác minh peer; API vẫn kiểm tra action và đối tượng.
- Network egress mặc định hạn chế khi phù hợp, thêm allowlist những kết nối thực sự cần.

### 7.1. “Cùng namespace” không phải quan hệ tin cậy

Trong hệ thống container, namespace, pod, VPC, subnet hoặc tên service có thể được dùng để nhóm triển khai. Cần đọc đúng semantics của công nghệ:

- NetworkPolicy của Kubernetes phụ thuộc plugin hỗ trợ và selector hiệu lực.
- Các container cùng pod thường chia sẻ network namespace; tách container trong pod **không tương đương** với cách ly mạng giữa chúng.
- Container sharing kernel không có tính cô lập tuyệt đối như một hệ điều hành vật lý khác; workload xử lý dữ liệu không đáng tin có thể cần sandbox mạnh hơn theo threat model.
- Mọi workload có đường mạng đến service vẫn cần **xác thực và phân quyền tại service**.

### 7.2. Kiểm tra dịch chuyển ngang (*lateral movement*)

Một actor đã kiểm soát một worker có thể cố dùng các quyền hợp lệ sẵn có để gọi service khác. Đánh giá:

1. Identity của worker có quyền gọi chức năng ngoài nhiệm vụ không?
2. Worker có credential, secret hoặc token của service khác không?
3. Network egress cho phép đến admin plane/metadata service hoặc DB nhạy cảm không?
4. Internal API có tin private IP hoặc header tự khai không?
5. Worker có thể tạo job giả khiến một service quyền cao thực thi thay không?
6. Có cảnh báo cho các kết nối hoặc quyết định bị từ chối bất thường không?

Đây là đánh giá **đường quyền và đường dữ liệu**, không chỉ kiểm tra firewall.

## 8. Phân vùng dữ liệu bí mật và khóa mật mã

Một ứng dụng có thể chia network và IAM hợp lý nhưng vẫn bị ảnh hưởng diện rộng nếu dùng **một khóa/secret chung cho toàn bộ dữ liệu** hoặc cấp `decrypt` cho nhiều principal không cần thiết.

### 8.1. Khóa dùng chung và khóa theo miền

Ví dụ nền tảng có dữ liệu tenant A/B và hai loại tài sản là file riêng tư, chứng chỉ đã ký. Thiết kế dùng một secret toàn cục cho mã hóa, ký và truy cập tích hợp tạo rủi ro:

- Lộ secret ở một worker có thể ảnh hưởng cả hai tenant và nhiều chức năng.
- Cần rotation khi sự cố xảy ra sẽ tác động rộng.
- Quyền KMS/secret manager khó phân biệt ai cần ký, ai chỉ cần giải mã.

Hướng cải thiện:

- **Tách khóa theo mục đích** khi thích hợp: mã hóa dữ liệu và ký chứng chỉ không chia sẻ cùng một khóa.
- **Giới hạn quyền sử dụng khóa** theo workload/nhóm dữ liệu; app bình thường không cần quyền `key-admin`.
- **Cân nhắc phân tách khóa theo miền hoặc envelope encryption** dựa trên yêu cầu quản trị và độ nhạy.
- Đảm bảo công cụ backup, audit, export và thao tác khôi phục không mở quyền decrypt toàn bộ không cần thiết.
- Định nghĩa vòng đời: sinh, cấp quyền, rotation, revoke, phục hồi và xử lý dữ liệu cũ.

**Lưu ý:** khóa riêng cho từng tenant không tự ngăn leak nếu một principal có quyền sử dụng tất cả khóa hoặc API trả plaintext cho actor trái quyền. Ranh giới mật mã phải đi cùng ranh giới danh tính và dữ liệu.

### 8.2. Không để secret vượt vùng khi triển khai

Kiểm tra cách secret đi qua CI/CD, biến môi trường, log, crash dump và file cấu hình. Một ứng dụng frontend hoặc mobile không được mang master secret phía server. Với tài khoản chạy job, ưu tiên credential phạm vi hẹp, có thời hạn và cơ chế thu hồi khi nền tảng hỗ trợ.

## 9. Cô lập tài nguyên và vùng lỗi vận hành

Compartmentalization còn nhằm chặn **noisy neighbor**: một tenant hoặc workload sử dụng quá nhiều CPU, RAM, kết nối, queue, I/O hay quota downstream, làm suy giảm dịch vụ của người khác.

### 9.1. Các cơ chế có thể sử dụng

| Tầng | Cơ chế | Cần lưu ý |
| --- | --- | --- |
| **Ingress/API** | Rate limit, concurrency limit theo tenant/workload | Ngưỡng phải phân biệt traffic hợp lệ và hành vi bất thường; tránh chặn nhầm. |
| **Compute** | CPU/memory requests và limits, process isolation, resource pool | Không đủ nếu downstream dùng chung không có quota. |
| **Queue** | Queue/topic/consumer pool theo loại job hoặc tenant khi cần, fair scheduling | Một queue chung có thể bị backlog và head-of-line blocking. |
| **Database** | Connection quota/pool, query timeout, workload management | Truy vấn nặng của một tenant vẫn có thể chiếm I/O hoặc lock chung. |
| **Storage** | Quota dung lượng, số request, giới hạn size/file và vòng đời | Một tenant không được làm đầy vùng lưu chung mà không cảnh báo. |
| **Outbound dependency** | Bulkhead, deadline, retry budget, circuit breaker | Cần tránh retry storm và lan lỗi tới mọi miền. |
| **Triển khai** | Canary/rollout theo nhóm, rollback có kiểm soát | Một thay đổi chính sách chung có thể ảnh hưởng cả các nhóm chưa rollout. |

**Bulkhead pattern** dùng các nhóm tài nguyên hoặc giới hạn đồng thời riêng để ngăn một nhóm tác vụ giữ hết năng lực. Ví dụ, API xem điểm và job chuyển đổi video không dùng cùng pool worker hoặc cùng queue xử lý dài. Khi conversion service quá tải, API điểm có thể tiếp tục phục vụ tùy thuộc các tài nguyên chung còn lại.

### 9.2. Đo khả năng cô lập thay vì đo một service đơn lẻ

Những chỉ số quan trọng:

- Tỷ lệ request hợp lệ thành công, p95/p99 latency **theo tenant và loại chức năng**, không chỉ toàn hệ thống.
- CPU/memory và connection pool ở từng miền.
- Queue age, backlog, thời gian xử lý và số lần retry theo nguồn tải.
- Tỷ lệ reject/throttle, false-positive và hỗ trợ người dùng.
- Phụ thuộc dùng chung: database, IdP, KMS, DNS, message broker, network.
- Thời gian cô lập miền sự cố, thời gian phục hồi và sai lệch SLO.

Một dashboard tổng thể vẫn “xanh” có thể che việc một tenant bị ảnh hưởng nghiêm trọng. Số liệu cần thể hiện phạm vi tác động và bên nào đang gánh chi phí.

## 10. Những điểm phá vỡ phân vùng: shared services và control plane

Không phải mọi thành phần đều cần nhân bản, nhưng **dịch vụ dùng chung có thể trở thành đường lan ảnh hưởng** giữa các vùng.

| Phụ thuộc chung | Kịch bản lan tác động | Biện pháp cân nhắc |
| --- | --- | --- |
| **Identity provider** | IdP lỗi khiến nhiều tenant không đăng nhập được | Dự phòng, SLO, capacity và hành vi fail securely; không dùng bypass đăng nhập. |
| **Authorization/policy service** | Quy tắc sai hoặc PDP timeout ảnh hưởng nhiều service | Kiểm thử policy, rollout có kiểm soát, giám sát version và dự phòng phù hợp. |
| **Database cluster** | Một truy vấn nặng hoặc lệnh quản trị ảnh hưởng tenant khác | Quota/pool, query guard, backup và phạm vi role; tách cluster nếu yêu cầu. |
| **Shared queue/broker** | Backlog hoặc sự kiện giả ảnh hưởng mọi worker | Topic/ACL, quota, phân luồng công việc và kiểm tra quyền job. |
| **KMS/secret service** | Lộ quyền decrypt hoặc KMS không khả dụng | Quyền theo khóa/workload, hạn mức, dự phòng và kế hoạch khôi phục. |
| **Control plane/CI/CD** | Một pipeline cấp quyền hoặc triển khai đồng loạt sai | IAM tối thiểu, phê duyệt thay đổi, canary và audit. |
| **Audit/monitoring pipeline** | Quá tải log, mất tín hiệu phát hiện hoặc lộ dữ liệu nhiều miền | Quota, bảo vệ log, thiết kế lưu trữ và kế hoạch điều tra. |

Một điểm dùng chung có thể được chấp nhận nếu rủi ro và chi phí không biện minh cho tách hoàn toàn; nhưng phải ghi nhận **giả định, tác động khi hỏng và các lớp bù trừ**. “Đã chia từng tenant thành namespace riêng” không đủ nếu control plane chung có quyền sửa tất cả namespace và không có kiểm soát.

### 10.1. SoD trong control plane

Đường sửa IAM, policy, network rule hoặc KMS grants có khả năng **thay đổi ranh giới vùng**. Cần:

- Phân quyền và phê duyệt cho thay đổi nhạy cảm theo mức rủi ro.
- Tách người đề xuất, người phê duyệt và executor khi phù hợp.
- Ưu tiên thay đổi có thể review, theo dõi và rollback.
- Ghi lại actor, lý do, phạm vi, trạng thái trước/sau.
- Thiết kế break-glass thật sự có kiểm soát; không dùng admin account dùng chung cho tác vụ thường ngày.

Nếu actor có thể tự cấp quyền đọc toàn bộ dữ liệu hoặc vô hiệu network policy, các vùng dữ liệu/compute trở nên yếu đi dù đã được vẽ tách biệt.

## 11. Tình huống điển hình: worker chuyển đổi tài liệu bị xâm nhập

Nền tảng học tập nhận tệp do người dùng tải lên; `Document Conversion Worker` biến chúng thành preview. Vì xử lý input không đáng tin, đây là vị trí có nguy cơ khai thác parser hoặc thư viện chuyển đổi. Ta muốn thiết kế sao cho **worker bị xâm nhập không dẫn tới lộ điểm số, xóa backup hay thay IAM**.

### 11.1. Thiết kế kém cách ly

```mermaid
flowchart LR
    Q[("Upload Queue")]
    W["Conversion Worker"]
    S[("Shared Secret Store")]
    DB[("Tất cả Tenant Data")]
    K["Admin API"]
    O[("Object Storage")]

    Q --> W
    W --> S
    W --> DB
    W --> K
    W --> O
```

Trong mô hình này, worker được cấp nhiều kết nối và đặc quyền hơn nhiệm vụ. Một lỗi parser trong worker có thể trở thành điểm khởi đầu để truy cập hệ thống khác.

### 11.2. Thiết kế chia vùng và giới hạn ảnh hưởng

```mermaid
flowchart LR
    API["Upload API: kiểm tra quyền"]
    J[("Authorized Job Store")]
    Q[("Preview Queue")]
    W["Isolated Conversion Worker"]
    IN[("Input scoped storage")]
    OUT[("Preview output storage")]
    D[("Grade DB")]
    IAM["IAM control plane"]

    API --> J --> Q --> W
    W -->|"Chỉ input của job"| IN
    W -->|"Chỉ output của job"| OUT
    W -.->|"Mặc định không có đường/quyền"| D
    W -.->|"Mặc định không có quyền"| IAM
```

Trong sơ đồ, mũi tên nét đứt chỉ **quan hệ cần bị chặn**, không phải đường thực thi được phép.

Kiểm soát được thiết kế theo nhiều lớp:

1. **Job hợp lệ:** Upload API kiểm tra người dùng có quyền trên tài liệu và ghi `job_id`, tenant, input reference, output scope, hạn và trạng thái vào record đáng tin.
2. **Danh tính worker riêng:** worker dùng workload identity dành cho conversion; không có token của Learning API hoặc tài khoản IAM quản trị.
3. **Đầu vào/đầu ra scope hẹp:** chỉ đọc nguồn và ghi preview tương ứng; không tự chỉ định tenant hoặc đường output từ message không tin cậy.
4. **Sandbox:** process chuyển đổi chạy với đặc quyền hạn chế, filesystem tạm phù hợp, không mặc định cấp host access và network egress không cần thiết.
5. **Network/IAM:** không có đường truy cập hoặc quyền cần thiết tới Grade DB, KMS key ký chứng chỉ hay API quản trị.
6. **Giới hạn tài nguyên:** CPU/RAM/time/size/queue quota để tệp lỗi hoặc tải lớn không làm chết service khác.
7. **Audit và phát hiện:** phát hiện worker gọi API lạ, truy cập secret bị từ chối, retry bất thường hoặc kết quả job không đúng.
8. **Phục hồi:** có khả năng vô hiệu workload identity, cách ly worker, xử lý job đang chờ và khởi tạo lại môi trường sạch.

### 11.3. Ma trận kiểm chứng giới hạn ảnh hưởng

| Ca thử | Điều kiện | Kết quả cần đạt |
| --- | --- | --- |
| `COMP-01` | Worker xử lý file/job hợp lệ | Preview được tạo đúng phạm vi, không ảnh hưởng dữ liệu khác. |
| `COMP-02` | Worker thử đọc Grade DB | Không có quyền/đường kết nối phù hợp; không thấy dữ liệu. |
| `COMP-03` | Worker thử dùng key ký chứng chỉ | KMS/IAM từ chối. |
| `COMP-04` | Worker nhận job với tenant khác nhưng message tự khai tenant hiện tại | Đối chiếu job từ nguồn thẩm quyền; không đọc sai phạm vi. |
| `COMP-05` | Một worker bị quá tải | API xem điểm vẫn đáp ứng SLO trong điều kiện kiểm thử đã đặt. |
| `COMP-06` | Worker thử gọi IAM admin API | Bị giới hạn bởi network/identity/permission. |
| `COMP-07` | Job gửi lặp hoặc bị hủy giữa chừng | Không sinh output ngoài phiên bản/phạm vi hợp lệ. |
| `COMP-08` | Thu hồi workload credential | Request nhạy cảm mới không được thực hiện ngoài giới hạn thu hồi cho phép. |
| `COMP-09` | Worker ghi log của file không đáng tin | Log không lộ secret hoặc nội dung riêng tư ngoài nhu cầu. |
| `COMP-10` | Conversion Worker chết hoặc restart liên tục | Queue/worker pool hạn chế lan lỗi; có cảnh báo và khả năng phục hồi. |

Chỉ kiểm tra pod không thấy IP của database là **chưa đủ**: phải kiểm tra credential có quyền gì, những service trung gian có thể bị lừa làm thay (*confused deputy*) hay không, và job có thể tự nâng scope hay không.

## 12. Quy trình thiết kế compartmentalization từng bước

### Bước 1. Xác định tài sản và sự cố cần chứa trong một miền

Liệt kê dữ liệu, khóa/secret, hệ thống nghiệp vụ và các side effect quan trọng: đọc điểm, xuất tài liệu, sửa IAM, publish, xóa backup. Viết các kịch bản: một user bị lộ token; một worker bị khai thác; tenant gửi tải đột biến; một DB/queue hỏng; một policy cập nhật sai.

### Bước 2. Ghi rõ bán kính ảnh hưởng tối đa chấp nhận

Ví dụ: “chiếm worker preview không cấp quyền sửa điểm” hoặc “tenant A không được đọc dữ liệu B ngay cả khi biết ID”. Với tính sẵn sàng, nêu SLI/SLO cho các chức năng còn lại khi một pool/queue gặp sự cố. Tránh mệnh đề mơ hồ như “phải cô lập tốt”.

### Bước 3. Vẽ luồng dữ liệu và bản đồ trust boundary

Ghi đầy đủ public API, RPC, queue, cron, batch, admin, CI/CD, storage, DB, KMS, telemetry và backup. Với mỗi luồng qua biên, nêu danh tính caller, quyền cần, nguồn dữ liệu tin cậy, trạng thái, thời hạn và khả năng gây side effect.

### Bước 4. Chọn các miền theo tác động thật

Nhóm thành phần cùng độ tin cậy và chức năng khi hợp lý; phân vùng rõ nội dung chưa tin cậy, dữ liệu nhạy cảm, quyền quản trị và tài nguyên cần bảo vệ khỏi noisy neighbor. Không tạo hàng chục miền chỉ vì có thể đặt nhiều namespace.

### Bước 5. Cưỡng chế ranh giới bằng kiểm soát phù hợp

Dùng **IAM/service identity, AuthZ theo resource, DB scope, network filtering, key grants, sandbox và quota** theo rủi ro. Mặc định từ chối những đường không được yêu cầu. Đừng coi tên internal hoặc private IP là bằng chứng quyền.

### Bước 6. Xem xét shared dependencies và quyền thay đổi biên

Đánh giá IdP, policy service, DB cluster, queue, KMS, admin plane và CI/CD. Hỏi “nếu thành phần chung bị lỗi hoặc bị chiếm quyền, nó mở được bao nhiêu vùng?” Ghi nhận rủi ro còn lại, cơ chế bù trừ và owner.

### Bước 7. Kiểm thử theo giả định một miền đã thất bại

Thử caller ít quyền truy cập ngoài phạm vi; giả định worker đã bị khai thác trong **môi trường thử**, dùng service identity được cấp để đánh giá quyền thực tế; chèn tải và lỗi vào một pool rồi quan sát vùng khác. Kiểm tra cả trạng thái DB, audit và output, không chỉ HTTP status.

### Bước 8. Duy trì sau triển khai

Giám sát drift IAM/network/DB grants, credential mồ côi, lỗi cross-tenant, quota và backup; review khi thêm service/tenant, đổi sơ đồ dữ liệu, mở endpoint hoặc tích hợp đối tác. Cô lập là **thuộc tính cần được duy trì**, không phải cấu hình xong một lần là vĩnh viễn.

## 13. Đo hiệu quả phân vùng ảnh hưởng

Một sơ đồ nhiều hộp không chứng minh có cô lập. Cần đo bằng số liệu và kiểm thử quan sát được.

| Thước đo | Câu hỏi | Ví dụ bằng chứng |
| --- | --- | --- |
| **Reachable sensitive services** | Một identity/workload có thể gọi bao nhiêu service ngoài nhiệm vụ? | Danh sách quyền, kết quả thử network/IAM và API. |
| **Data exposure scope** | Nếu một credential bị lộ, có thể đọc bao nhiêu tenant/tập dữ liệu? | Negative tests cross-tenant và kiểm kê key/DB grants. |
| **Privilege escalation paths** | Từ worker có thể sửa IAM, secret hoặc cấp role không? | Review policy và kiểm thử đường trực tiếp/qua service trung gian. |
| **Failure propagation** | Lỗi một queue/worker có làm API khác hỏng không? | SLO/p95/p99 theo vùng trong failure injection. |
| **Resource contention** | Một tenant có chiếm hết connection/CPU/queue không? | Quota tests, queue age, resource metrics theo tenant. |
| **Revocation time** | Có thể cô lập principal/worker bị chiếm quyền nhanh đến đâu? | Diễn tập revoke credential và đo request còn được phép sau revoke. |
| **Recovery scope** | Khôi phục một vùng có buộc dừng/rollback vùng khác không? | Restore rehearsal, RTO/RPO theo miền dữ liệu. |
| **Drift** | Cấu hình thực có mở thêm đường ngoài thiết kế không? | So sánh IAM/network/DB policy kỳ vọng với runtime. |
| **Operational overhead** | Có bao nhiêu policy/secret/queue cần duy trì? | Giờ trực, lỗi cấp quyền, complexity và chi phí theo miền. |

### 13.1. Thử tải “noisy neighbor” minh họa

Giả sử có hai tenant A và B dùng chung nền tảng. Mục tiêu kiểm thử (số liệu **giả định để học**) là khi A đẩy workload conversion lên 5 lần tải thông thường, API tra cứu điểm của B vẫn có p95 không vượt **220 ms**, tỷ lệ lỗi vận hành dưới ngưỡng nhóm đặt và không có dữ liệu B xuất hiện trong output của A.

Nếu conversion queue tăng backlog nhưng API điểm B vẫn đáp ứng, đó là bằng chứng hữu ích về một **vùng lỗi vận hành được cô lập**. Tuy nhiên cần đo thêm DB, IdP, cache, log ingestion và network chung; một thử nghiệm không chứng minh toàn hệ thống không có shared failure khác.

### 13.2. Khi rủi ro và chi phí không đồng hướng

Phân vùng sâu hơn có thể tăng:

- Số credential, policy, deploy, queue, database và phiên bản cấu hình cần quản lý.
- Overhead mạng/đồng bộ dữ liệu, độ trễ cross-zone và chi phí vận hành.
- Khó khăn theo dõi một giao dịch đi qua nhiều vùng.
- Rủi ro cấu hình sai nếu không có công cụ kiểm soát và kiểm thử.

Vì vậy **một kiến trúc an toàn hơn không nhất thiết có nhiều service hơn**. Phân vùng theo rủi ro, chuẩn hóa policy, có owner rõ và tránh quyền chung quá rộng thường quan trọng hơn số namespace.

## 14. Sai lầm thường gặp khi chia vùng ảnh hưởng

**“Tách thành microservice là đã cách ly.”** Nếu mọi microservice dùng cùng database admin role và shared secret, việc chia process chỉ thay đổi sơ đồ triển khai. Phải xét quyền và side effect.

**“Tách namespace là đủ.”** Namespace giúp quản lý tài nguyên; khả năng cô lập còn phụ thuộc NetworkPolicy, RBAC, workload identity, pod security, secret scope và cấu hình khác.

**“Chỉ cho qua Gateway nên không thể đi vòng.”** Internal endpoint, RPC, queue, admin và direct-origin có thể gây cùng hành động. Cần non-bypassability ở nơi tài nguyên được truy cập.

**“Mã hóa mọi tenant bằng một khóa là đủ.”** Nếu một key/role có thể giải mã toàn bộ, sự cố khóa tác động rộng. Đánh giá key scope, grants và quyền dùng khóa.

**“Dùng nhiều lớp cùng một claim là phòng vệ độc lập.”** Hai middleware cùng tin `tenant_id` do client gửi có thể cùng thất bại. Ranh giới cần dựa trên nguồn dữ liệu tin cậy và kiểm soát bổ sung.

**“Mỗi tenant một database thì không cần AuthZ.”** Một API có thể kết nối nhiều database; vẫn cần xác minh user, action và tenant trước khi chọn kết nối.

**“Tách tính toán rồi nên không có noisy neighbor.”** Shared DB, KMS, logging, queue hoặc network còn là điểm nghẽn. Cần kiểm tra phụ thuộc chung.

**“Không có kết nối mạng thì không thể lan ảnh hưởng.”** Credential được cấp quá rộng, message giả, CI/CD/IAM hoặc service quyền cao bị lừa vẫn có thể đưa tác động vượt vùng.

**“Có thể từ chối toàn bộ khi một vùng lỗi mà vẫn gọi là thành công.”** An toàn khi lỗi cần đi cùng thiết kế khả dụng rõ; nếu mục tiêu là các chức năng khác tiếp tục chạy, phải thử và đo khả năng đó.

**“Chia càng nhiều vùng càng chắc chắn tốt.”** Độ phức tạp tăng có thể gây policy drift, lỗi vận hành và nhầm trách nhiệm. Chọn phân vùng tối thiểu đủ để kiểm soát rủi ro.

## 15. Bài tập thực hành: phân vùng một nền tảng chấm bài nhiều tenant

Một sản phẩm có:

- `Web Gateway`: nhận request học viên, giảng viên, quản trị viên.
- `Grade API`: đọc/cập nhật điểm của nhiều tenant.
- `Certificate Service`: phát hành chứng chỉ có chữ ký.
- `File Preview Worker`: xử lý PDF được tải lên.
- `Analytics Job`: tạo báo cáo tổng hợp theo lịch.
- `Shared DB`: chứa điểm, tài khoản và metadata.
- `Object Storage`: chứa tài liệu, preview, chứng chỉ và backup.
- `CI/CD Runner`: triển khai tất cả thành phần.

Hiện tại tất cả service dùng một `platform-admin` credential; worker có thể kết nối trực tiếp đến DB; các bucket nằm trong một vùng quyền; mọi job chạy trong một queue; bộ phận hỗ trợ dùng chung quyền `admin`. Khi Conversion Worker xử lý tệp lỗi, CPU/queue tăng và API xem điểm bắt đầu timeout.

### Yêu cầu

1. Xác định ít nhất **bảy điểm** khiến tác động từ một thành phần có thể lan sang nhiều miền.
2. Chọn những vùng cần bảo vệ riêng và nêu mục tiêu “nếu một vùng thất bại, điều gì không được xảy ra”.
3. Đề xuất workload identities và permission tối thiểu cho Grade API, Certificate Service, Preview Worker, Analytics Job và CI/CD.
4. Thiết kế phân vùng dữ liệu theo tenant (DB riêng, schema riêng hoặc shared tables) và nêu **ít nhất hai rủi ro còn lại**.
5. Đề xuất kiểm soát tài nguyên để conversion overload không làm API điểm chậm vượt SLO đã định.
6. Viết ba negative tests, một failure injection test, một revocation test và một positive test.
7. Xác định tối thiểu ba metric để theo dõi sau triển khai.

### Gợi ý đáp án

| Điểm yếu | Cải tiến đề xuất | Bằng chứng |
| --- | --- | --- |
| Mọi service dùng `platform-admin` | Danh tính riêng, IAM theo nhiệm vụ, bỏ quyền sửa IAM/secret không cần | Worker không dùng được quyền Grade API hoặc CI/CD. |
| Preview Worker có kết nối DB trực tiếp | Chặn đường/permission tới Grade DB; chỉ đọc input và ghi preview theo job | COMP-02/COMP-04 hoặc test tương đương đạt. |
| Certificate Service chia secret toàn nền tảng | Key ký riêng, chỉ signer có quyền ký và không cấp `key-admin` cho worker | Preview Worker/Analytics không thể ký chứng chỉ. |
| Bucket dữ liệu, preview và backup cùng vùng quyền | Tách policy theo tài sản/mục đích, giới hạn ghi/xóa, backup có quyền riêng | Worker không thể xóa backup hoặc đọc file tenant khác. |
| Shared queue không quota | Phân lớp workload/consumer pool và quota theo nhu cầu | Tải conversion cao không làm Grade API suy giảm vượt SLO. |
| DB shared thiếu tenant scope | Kiểm tra AuthZ theo resource, truy vấn scoped, xem xét RLS/DB grants | User hoặc worker tenant A không đọc/sửa tenant B. |
| CI/CD dùng quyền global | Scope deploy đúng service/environment; phê duyệt thay đổi quyền | Runner của một dự án không tự cấp quyền admin global. |
| Support dùng admin chung | Vai trò support hạt mịn, JIT, SoD và audit | Hỗ trợ không có quyền cấp role quản trị hoặc ký chứng chỉ. |

**Security objectives tham khảo:**

- *Khi Preview Worker bị chiếm quyền, principal đó không được đọc/sửa điểm, sử dụng khóa ký chứng chỉ hay xóa backup, kể cả khi biết endpoint và ID tài nguyên.*
- *Mọi truy cập điểm phải giới hạn theo tenant và quan hệ lớp/người học; không có API hoặc job phụ đi vòng.*
- *Khi conversion pool quá tải hoặc lỗi, tính năng xem điểm phải tiếp tục đáp ứng SLO được chủ sở hữu nghiệp vụ đặt trong tải thử nghiệm đã xác định.*

**Negative tests:** worker gọi Grade DB/Grade API trái quyền; tenant A truy xuất điểm tenant B; Analytics Job dùng credential để ký chứng chỉ hoặc xóa backup. **Failure test:** tăng tải conversion trong sandbox, đo p95/p99 API điểm và các tài nguyên chung. **Revocation test:** thu hồi credential Preview Worker, xác minh các lời gọi mới bị từ chối theo giới hạn đã đặt. **Positive test:** worker được phép tạo preview đúng job/tenant, Grade API đọc điểm hợp lệ vẫn hoạt động.

**Rủi ro còn lại:** database và control plane vẫn có thể là phụ thuộc chung; Analytics Job toàn hệ thống có quyền rộng nếu không giới hạn; backup, logs, search index có thể chứa dữ liệu vượt ranh giới. Những rủi ro đó cần được ghi nhận, phê duyệt và có kế hoạch giảm thiểu.

## 16. Checklist review “Chia hệ thống thành vùng ảnh hưởng”

- [ ] Đã xác định tài sản, kịch bản xâm nhập/lỗi và phạm vi ảnh hưởng tối đa được chấp nhận.
- [ ] Các trust boundary quan trọng từ client tới API, DB, queue, worker, KMS và control plane đã được đánh dấu.
- [ ] Các vùng được chọn theo tính nhạy cảm, chức năng, tenant, đặc quyền và nhu cầu chịu lỗi, không chỉ theo cấu trúc triển khai.
- [ ] Mỗi người dùng và workload có danh tính/permission riêng theo nhiệm vụ; không chia sẻ credential admin khi không cần.
- [ ] Những miền nhạy cảm có kiểm tra action, resource, tenant, trạng thái và thời hạn theo nguồn đáng tin.
- [ ] Không có đường internal, admin, batch, job hoặc direct-origin bỏ qua cơ chế cần thiết.
- [ ] Network filtering và service authentication được dùng làm lớp bổ sung, không thay quyền nghiệp vụ.
- [ ] Database, storage, cache, search index, backup và analytics giữ được ranh giới dữ liệu theo yêu cầu.
- [ ] Khóa/secret và quyền KMS được giới hạn theo nhiệm vụ/phạm vi, có rotation và revocation.
- [ ] Workload xử lý file/dữ liệu không đáng tin có sandbox, quota và egress phù hợp.
- [ ] Có kiểm soát noisy neighbor ở CPU/RAM, queue, database, connection pool và các dependency chính.
- [ ] Những dịch vụ dùng chung như IdP, PDP, DB, KMS, CI/CD và audit được đánh giá về shared failure.
- [ ] Quyền thay đổi ranh giới (IAM, policy, network, deploy) có phê duyệt/audit và SoD khi cần.
- [ ] Có positive/negative/failure/revocation tests mô phỏng một miền bị ảnh hưởng mà không tạo rủi ro production.
- [ ] Đo p95/p99, lỗi, queue backlog, quyền dư, data exposure scope và thời gian cô lập/khôi phục theo vùng.
- [ ] Có owner, runbook, quyết định rủi ro còn lại và lịch review drift khi kiến trúc thay đổi.

**Kết luận:** Compartmentalization là thiết kế để **một lỗi hoặc một xâm nhập không tự trở thành lỗi của toàn bộ hệ thống**. Phân vùng chỉ có ý nghĩa khi được thực thi ở quyền, dữ liệu, mạng, khóa, tài nguyên và quy trình vận hành; một subnet hay namespace riêng là chưa đủ. Khi xác định rõ bán kính ảnh hưởng, dùng đặc quyền tối thiểu, mặc định từ chối và các lớp kiểm soát độc lập, nhóm kiến trúc có thể thu hẹp bề mặt tấn công, giới hạn sự cố và chứng minh bằng kiểm thử rằng các miền khác vẫn được bảo vệ.
