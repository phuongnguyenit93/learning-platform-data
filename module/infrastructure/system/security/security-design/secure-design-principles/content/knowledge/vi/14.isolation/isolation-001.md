# Isolation khác compartmentalization thế nào?

## 1. Hai khái niệm liên quan nhưng không đồng nghĩa

**Isolation (cô lập)** và **compartmentalization (phân khoang, chia vùng ảnh hưởng)** đều nhằm hạn chế tác động khi một thành phần bị lỗi, bị xâm nhập hoặc hoạt động ngoài quyền. Nhưng chúng trả lời **hai câu hỏi thiết kế khác nhau**:

- **Compartmentalization:** *Nên chia hệ thống thành những miền nào để một sự cố không tác động lên mọi thứ?* Đây là quyết định về **cách phân nhóm tài sản, chức năng, đặc quyền và phạm vi ảnh hưởng**.
- **Isolation:** *Điều gì thực sự ngăn một miền tác động trái phép tới miền khác?* Đây là quyết định về **ranh giới và cơ chế thực thi sự tách biệt** giữa các chủ thể, tiến trình, dữ liệu, mạng hoặc tài nguyên.

Trong một nền tảng học tập nhiều tenant, chia dữ liệu và workload thành miền **Trường A**, **Trường B**, **chấm bài**, **xử lý tệp** và **quản trị** là một lựa chọn compartmentalization. Việc cưỡng chế rằng worker xử lý tệp **không thể** dùng credential của service chấm bài, đọc điểm Trường B hay gọi IAM quản trị lại là bài toán isolation.

**Nói ngắn gọn:** compartmentalization xác định **cần có những vùng ảnh hưởng nào**; isolation xác định **các vùng đó được ngăn cách và kiểm soát tương tác ra sao**. Chúng bổ sung nhau chứ không phải hai công nghệ cạnh tranh.

### 1.1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt đúng mục tiêu của isolation và compartmentalization trong một quyết định kiến trúc.
2. Đánh giá ranh giới tin cậy, quyền của user/workload, tài nguyên dùng chung và các con đường vượt vùng.
3. Giải thích mức cô lập của process, container, VM, network, database, tenant, KMS và hàng đợi; không nhầm tên công nghệ với bằng chứng an toàn.
4. Thiết kế ví dụ giảm **blast radius (bán kính ảnh hưởng)**, giảm bề mặt tấn công và bảo đảm mặc định an toàn.
5. Viết **security objective**, negative test, failure test và phương pháp đo để chứng minh cả việc chia vùng lẫn tính cô lập thực tế.

Chủ đề thuộc nhóm nguyên tắc thiết kế an toàn, liên hệ trực tiếp tới **least privilege, secure defaults, defense in depth, fail securely** và đánh giá kiến trúc trước khi triển khai.

## 2. So sánh theo mục tiêu, đối tượng và bằng chứng

| Tiêu chí | Isolation | Compartmentalization |
| --- | --- | --- |
| **Trọng tâm** | Ngăn tương tác, truy cập hoặc lan lỗi ngoài phạm vi được phép qua một ranh giới. | Xác định và tổ chức các nhóm tài sản, công việc hoặc đặc quyền thành nhiều miền ảnh hưởng. |
| **Câu hỏi chính** | “Miền A có thật sự không thể đọc/sửa/chiếm tài nguyên của miền B ngoài hợp đồng?” | “Nếu A bị xâm nhập hoặc lỗi, những thứ nào được đặt cùng vùng và sẽ chịu tác động?” |
| **Đơn vị xem xét** | Một ranh giới giữa các principal, process, workload, dữ liệu hoặc tài nguyên. | Một tập hợp miền: tenant, chức năng, môi trường, độ nhạy, nhóm xử lý, fault domain. |
| **Kết quả thiết kế** | Quy tắc giao tiếp qua biên; cơ chế cưỡng chế và phép thử vi phạm. | Bản đồ các vùng, phạm vi quyền và tác động tối đa chấp nhận được. |
| **Cơ chế thường gặp** | OS process isolation, VM boundary, IAM, AuthZ, RLS, network filtering, sandbox, quota. | Phân nhóm theo tenant, chức năng, môi trường, dữ liệu, khóa, queue hoặc rủi ro; sau đó chọn cơ chế cô lập. |
| **Rủi ro nếu thiếu** | Biên chỉ tồn tại trên sơ đồ; có đường truy cập hoặc phụ thuộc vượt vùng không kiểm soát. | Dù có từng biên riêng lẻ, quyền và phụ thuộc tổng thể vẫn có thể quá rộng; sự cố lan rộng. |
| **Bằng chứng kiểm chứng** | Actor đã biết endpoint/ID nhưng vẫn bị từ chối; job lỗi không đọc dữ liệu/chiếm tài nguyên ngoài scope. | Mô phỏng một miền thất bại và đo số tenant/service/tài sản bị tác động theo mục tiêu ban đầu. |
| **Quan hệ** | Là một trong các cách **thực thi** ranh giới của các khoang. | Cho biết **nên cô lập những gì**, ở mức nào, vì hậu quả nào. |

Cả hai đều là **nguyên tắc thiết kế**, không phải tên một sản phẩm. Một kiến trúc có thể dùng rất ít service nhưng vẫn có phân khoang và cách ly mạnh; cũng có thể có hàng trăm microservice mà mọi thứ đều dùng chung credential `platform-admin`, khiến các vùng chỉ tồn tại trên hình vẽ.

### 2.1. Một ví dụ cực ngắn

Một công ty có hệ thống **học viên**, **quản lý điểm** và **xuất báo cáo**.

- Quyết định *“tách tác vụ chuyển đổi PDF khỏi chức năng quản lý điểm”* là **compartmentalization** theo chức năng/rủi ro.
- Quyết định *“PDF worker chạy với workload identity riêng, không có quyền Grade DB, không có mạng tới IAM admin, chỉ đọc/ghi file đúng job”* là **isolation** cho vùng đó.
- Quyết định *“worker xử lý tệp lỗi không làm API xem điểm chậm quá SLO”* liên quan **cách ly tài nguyên và vùng lỗi**.
- Quyết định *“không một tài khoản có thể sửa policy của mọi vùng nếu không có quyền riêng và quy trình kiểm soát”* giới hạn **đường phá vỡ cô lập ở control plane**.

## 3. Cùng một hệ thống nhìn theo hai lớp bản đồ

Ta có thể nhìn kiến trúc qua **bản đồ vùng ảnh hưởng** và **bản đồ ranh giới thực thi**.

### 3.1. Bản đồ compartmentalization: chia hệ thống theo hậu quả

```mermaid
flowchart TB
    subgraph Z1["Miền người dùng và API"]
        G["API Gateway"]
        A["Learning API"]
    end
    subgraph Z2["Miền dữ liệu riêng tư"]
        DB[("Grade Store")]
        OBJ[("Private Documents")]
    end
    subgraph Z3["Miền xử lý dữ liệu không đáng tin"]
        Q[("Preview Queue")]
        W["PDF Preview Worker"]
    end
    subgraph Z4["Miền quản trị đặc quyền"]
        IAM["IAM / Secrets / Deployment"]
    end

    G --> A
    A --> DB
    A --> OBJ
    A --> Q
    Q --> W
    W --> OBJ
```

Sơ đồ giúp trả lời **vì sao nhóm tài sản** theo mức độ tin cậy và trách nhiệm: tệp do người dùng tải lên đi vào worker có rủi ro parser; điểm học viên và khóa quản trị cần giới hạn phạm vi khác. Tuy nhiên **một subgraph trong Mermaid không phải ranh giới an ninh**.

### 3.2. Bản đồ isolation: ai được đi qua biên nào?

```mermaid
flowchart LR
    U["Người dùng"]
    API["Learning API / PEP"]
    AUTH["Kiểm tra identity + quyền tài nguyên"]
    W["PDF Worker"]
    J[("Job đã xác minh")]
    FILE[("Scoped File Store")]
    GRADE[("Grade DB")]
    ADMIN["IAM Admin"]

    U -->|"Phiên đã xác minh"| API
    API --> AUTH
    API -->|"Query có scope"| GRADE
    API -->|"Tạo job"| J
    J --> W
    W -->|"Chỉ job/tệp được phép"| FILE
    W -.->|"Không có quyền"| GRADE
    W -.->|"Không có quyền"| ADMIN
```

Sơ đồ thứ hai mới thể hiện **điều kiện qua ranh giới**. Để phát biểu “worker bị xâm nhập cũng không thể đọc điểm”, phải kiểm chứng thật bằng IAM, database privileges, endpoint authorization và network policy; dấu mũi tên gạch chỉ là **yêu cầu thiết kế**, chưa là bằng chứng thực thi.

### 3.3. Hai câu hỏi kiểm tra không thể thay nhau

- Nếu ta chỉ biết có năm miền nhưng không biết ai có thể truy cập các miền đó, **chưa thể kết luận isolation đạt**.
- Nếu ta biết một process có filesystem sandbox tốt nhưng nó vẫn giữ key giải mã dữ liệu của mọi tenant, **chưa thể kết luận blast radius đã nhỏ**.
- Một hệ thống cần **thiết kế vùng theo rủi ro trước**, sau đó **chứng minh ranh giới bằng thử nghiệm quyền và lỗi**.

## 4. “Cô lập” có nhiều mức: phải nói rõ thứ gì đang tách khỏi thứ gì

Cụm từ “đã isolate workload” rất dễ gây hiểu nhầm. Cần nêu rõ **đối tượng, ranh giới, cơ chế, giả định và khả năng thất bại**.

| Lớp cô lập | Thứ được ngăn cách | Cơ chế ví dụ | Không thể kết luận chỉ từ cơ chế đó |
| --- | --- | --- | --- |
| **Process** | Không gian địa chỉ và quyền hệ điều hành của tiến trình | Process boundaries, OS user/permissions | Không bảo vệ nếu process có credential rộng hoặc kernel bị khai thác. |
| **Container** | Môi trường chạy, process tree, mount, network namespace, tài nguyên theo cấu hình | Namespaces, cgroups, capabilities, seccomp, sandbox runtime | Container không tự có mức biên giống VM; nhiều container có thể dùng chung kernel hoặc namespace. |
| **VM** | Guest OS/không gian chạy trên hypervisor | Virtual machine isolation | Không bảo đảm tuyệt đối trước lỗi hypervisor, cấu hình share, host admin hoặc credential bị lộ. |
| **Mạng** | Kết nối giữa workload hoặc vùng | Firewall, security group, NetworkPolicy, service-mesh policy | Reachability bị hạn chế không đồng nghĩa AuthZ theo tenant/action đã đúng. |
| **Danh tính và đặc quyền** | Principal và khả năng được cấp | IAM, service account, short-lived credential, scoped grant | Không tự giới hạn dữ liệu nếu cùng credential được cấp quyền toàn hệ thống. |
| **Dữ liệu** | Hàng, tập tài liệu, tenant, bản sao | Row-level security, DB/schema riêng, object ACL và AuthZ | Một truy vấn admin hoặc bản sao trong log/backup có thể vượt biên. |
| **Khóa/secret** | Quyền sử dụng khóa theo mục đích/tập dữ liệu | KMS grants, key separation, envelope encryption | Nếu một principal có quyền decrypt mọi key, tính cô lập suy giảm. |
| **Tài nguyên/khả dụng** | CPU, RAM, pool, queue, kết nối, I/O | Quota, bulkhead, timeout, queue partition | Phụ thuộc dùng chung như DB, KMS, IdP vẫn có thể gây lỗi lan truyền. |
| **Quản trị/thay đổi** | Quyền đổi cấu hình/rào chắn, triển khai, khôi phục | Separate admin plane, SoD, approval, audit, JIT | Một admin global bị lộ có thể xóa bỏ tất cả lớp cô lập bên dưới. |

Một sản phẩm thường cần **nhiều dạng cô lập đồng thời**. Ví dụ worker xử lý nội dung PDF không đáng tin cần sandbox runtime, identity ít quyền, egress hạn chế, giới hạn tài nguyên và kiểm tra job trước khi đọc file. Chỉ dùng một container riêng không đạt đủ những mục tiêu đó.

## 5. Isolation không nhất thiết cần compartmentalization lớn

Hai nguyên tắc vẫn có thể xuất hiện độc lập ở một phạm vi hẹp.

### 5.1. Có isolation mà không chia hệ thống thành nhiều miền lớn

Một ứng dụng đơn khối (monolith) có thể thực thi:

- Người dùng thường và người quản trị có quyền khác nhau.
- Tiến trình upload/convert chạy dưới tài khoản OS riêng, không có quyền DB nhạy cảm.
- Một database áp dụng phân quyền theo tenant/row.
- Một route quản trị chỉ chấp nhận principal được cấp phép.

Ở đây có nhiều **ranh giới cô lập**, dù ứng dụng chưa được chia thành hàng chục microservice hoặc cluster riêng. Compartmentalization có thể chỉ được thực hiện ở **quyền và dữ liệu**, thay vì tách công nghệ triển khai.

### 5.2. Có chia khoang trên sơ đồ nhưng isolation yếu

Một hệ thống có service `grades`, `documents`, `billing` và `analytics`, mỗi service ở một namespace, nhưng:

- Dùng cùng một database owner account.
- Mọi container đều có biến môi trường chứa master API key.
- Tất cả workload có thể gọi admin endpoint qua mạng.
- Không kiểm tra `tenant_id` ở backend.
- Một CI/CD runner có thể tùy ý sửa IAM, KMS và backup.

Đây là **compartmentalization hình thức**. Khi một container bị xâm nhập, quyền và kết nối của nó có thể phá vỡ các vùng khác. Đổi tên namespace hoặc tăng số lượng service không thay thế kiểm soát quyền.

### 5.3. Ma trận hai chiều

|  | **Isolation yếu** | **Isolation có kiểm chứng** |
| --- | --- | --- |
| **Compartmentalization chưa rõ** | Nhiều tài sản/đặc quyền tập trung, đường truy cập khó suy luận; blast radius cao. | Một số biên có bảo vệ nhưng phạm vi phụ thuộc chung và quyền tổng thể chưa được chủ động thu hẹp. |
| **Compartmentalization theo rủi ro rõ** | Có sơ đồ nhiều miền nhưng một lỗi/credential vẫn vượt được các biên; “ảo giác cô lập”. | Các vùng phản ánh mức rủi ro và biên được kiểm tra bằng policy, runtime và phép thử, giúp giới hạn sự cố. |

Ma trận mang tính **định tính**. “Có kiểm chứng” không nghĩa rủi ro bằng không; cần ghi lại giới hạn của kernel, hypervisor, control plane, hạ tầng dùng chung và các đặc quyền phục vụ vận hành.

## 6. Chia theo tenant: một bài toán cần cả hai nguyên tắc

Giả sử nền tảng SaaS phục vụ ba trường học. Mỗi trường có lớp, bài nộp, điểm, giáo viên và tài liệu riêng. Yêu cầu là **tenant A không được truy cập dữ liệu hoặc tác vụ của tenant B**, kể cả khi biết ID.

**Compartmentalization** đặt câu hỏi: nên tách miền dữ liệu theo tenant nào, có loại dữ liệu nào quá nhạy cảm cần vùng riêng, có cần tách environment/region hay không?

**Isolation** đặt câu hỏi: API, database, cache, storage, export và worker có **thực sự từ chối đường truy cập chéo tenant** hay không?

### 6.1. Các mô hình dữ liệu đều cần ranh giới thực thi

| Mô hình | Phân khoang | Isolation cần chứng minh |
| --- | --- | --- |
| **Bảng chung có `tenant_id`** | Miền logic theo tenant trong cùng bảng. | Query/authorization, RLS nếu dùng, tenant context, connection pooling, export/search/job đều có scope đúng. |
| **Schema riêng** | Mỗi tenant có không gian schema riêng trong cùng DB engine. | DB grants, search path và quyền của role; application không dùng tài khoản bypass mọi schema. |
| **Database riêng** | Từng tenant có DB và vòng đời dữ liệu tách hơn. | Credential thực sự tách; service chọn đúng DB theo identity đã xác minh; backup và admin access có kiểm soát. |
| **Instance/cluster riêng** | Miền tính toán và DB độc lập hơn, có thể giảm noisy neighbor. | Control plane/CI/CD/IdP dùng chung vẫn có quyền cao; cấu hình network và KMS không được mở rộng trái nhu cầu. |

Không có mô hình nào tự an toàn chỉ vì “tách nhiều hơn”. Database riêng có thể vẫn bị đọc hàng loạt nếu một report service giữ quyền admin tới tất cả DB. Bảng chung vẫn có thể đáp ứng yêu cầu nếu quyền và truy vấn được thiết kế, kiểm thử và vận hành đúng, mặc dù blast radius của một lỗi nghiêm trọng có thể lớn hơn.

### 6.2. Ví dụ phân quyền backend

```python
# Pseudocode minh họa; không phải mã có thể dùng ngay cho production.
def read_grade(request, grade_id):
    actor = verify_identity(request)
    if actor is None:
        raise Unauthorized()

    tenant = verify_active_tenant_membership(actor)
    grade = grade_repo.find_scoped(
        grade_id=grade_id,
        tenant_id=tenant.id,
    )
    if grade is None:
        raise NotFound()

    if policy.authorize(
        actor=actor,
        action="grade:read",
        resource=grade,
        context={"tenant_id": tenant.id},
    ) != "ALLOW":
        raise Forbidden()

    return serialize_authorized_fields(actor, grade)
```

Đây là ví dụ về **isolation ở tầng dữ liệu/ứng dụng**: dù client đưa một `grade_id` hợp lệ, quyền vẫn được xét theo identity và tài nguyên thật. Để đạt phạm vi compartmentalization mong muốn, phải áp quy tắc tương đương cho API khác, export, batch job, GraphQL, cache, search index, download, backup và admin tool.

**Một điểm yếu đáng chú ý:** nếu response trả điểm đúng quyền nhưng log ghi nguyên bài nộp của tất cả tenant vào hệ thống quan sát truy cập rộng, **ranh giới dữ liệu đã bị phá ở một đường thứ hai**.

## 7. Workload xử lý dữ liệu không tin cậy: trường hợp cần cô lập mạnh

Nhóm xử lý tệp do người dùng tải lên là minh họa rõ nhất cho sự khác biệt. Compartmentalization đặt worker vào **miền rủi ro cao/ít tin cậy** vì parser có thể có lỗi. Isolation bảo đảm rằng khi worker bị chiếm quyền, attacker không đi xa hơn quyền tối thiểu của worker.

### 7.1. Kịch bản đe dọa

Ứng dụng cho người học tải PDF. Worker chuyển PDF thành ảnh xem trước và đặt kết quả trong private object storage. Đồng thời nền tảng có Grade DB và KMS key ký chứng chỉ. Ta giả định attacker có thể khai thác một lỗi trong thư viện xử lý PDF, dẫn đến chiếm quyền thực thi code **trong phạm vi tiến trình worker**.

Các hậu quả cần chặn:

- Không đọc/sửa điểm của mọi tenant.
- Không lấy secret hoặc ký chứng chỉ.
- Không thay IAM policy hay tạo principal mới có quyền cao.
- Không xóa backup hoặc truy cập dữ liệu không liên quan job.
- Không tạo gánh nặng CPU/queue làm chức năng xem điểm của người khác mất khả dụng vượt SLO.

### 7.2. Thiết kế phân khoang

Phân các miền theo rủi ro và trách nhiệm:

```text
Miền A: Gateway + API nghiệp vụ
Miền B: Dữ liệu học viên/điểm nhạy cảm
Miền C: Upload và xử lý PDF không đáng tin
Miền D: Khóa ký/chứng chỉ và secret đặc quyền
Miền E: IAM/control plane/backup
```

Đây là lựa chọn **compartmentalization**: đặt tài sản vào vùng có mục tiêu cô lập khác nhau.

### 7.3. Thiết kế isolation cho miền C

```mermaid
flowchart TB
    API["Upload API: kiểm tra người dùng"]
    JOB[("Job record có tenant, input, scope")]
    QUEUE[("Preview queue")]
    W["PDF Worker: sandbox + workload identity"]
    INPUT[("Input bucket được giới hạn")]
    OUTPUT[("Preview bucket được giới hạn")]
    GRADE[("Grade DB")]
    KEY["Certificate signing key"]
    IAM["IAM Admin"]

    API --> JOB
    JOB --> QUEUE --> W
    W -->|"Chỉ input của job"| INPUT
    W -->|"Chỉ output của job"| OUTPUT
    W -.->|"Không có quyền"| GRADE
    W -.->|"Không có quyền"| KEY
    W -.->|"Không có quyền"| IAM
```

Để các đường gạch thực sự bị chặn, phải kết hợp:

1. **Workload identity tách biệt:** worker không dùng chung role với API chấm điểm.
2. **Phân quyền theo job:** job record chứa tenant/resource/version được kiểm chứng; message queue không tự chứng minh quyền.
3. **Sandbox runtime phù hợp:** giảm quyền OS, không cấp host access hoặc đặc quyền kernel không cần, hạn chế filesystem/IPC.
4. **Network egress:** chỉ cho phép phụ thuộc cần thiết; không kết nối tới admin plane/Grade DB.
5. **Dữ liệu và khóa:** object ACL, KMS grants, DB role chặn truy cập ngoài job; input/output không được tự chọn scope từ message giả.
6. **Giới hạn tài nguyên:** CPU, RAM, thời gian xử lý, kích thước tệp và concurrency để chặn quá tải lan rộng.
7. **Audit/response:** quan sát lời gọi ngoài scope, có thể thu hồi identity và cách ly pool worker khi sự cố.

Isolation ở đây **không chỉ là một sandbox**, mà là một tập các bảo đảm có thể đánh giá độc lập hoặc bổ sung.

### 7.4. Sự khác nhau giữa cô lập và phân khoang khi worker bị xâm nhập

| Phát hiện | Đọc theo compartmentalization | Đọc theo isolation |
| --- | --- | --- |
| Worker và Grade DB thuộc hai miền được vẽ riêng | Quyết định chia miền có lý do | Chưa chứng minh worker không có quyền DB. |
| Worker có service account riêng nhưng vẫn được `SELECT *` mọi tenant | Vùng quyền đã chia chưa đúng phạm vi | Biên dữ liệu thất bại; phải giới hạn DB/authorization. |
| Worker không có đường network tới Grade DB | Mục tiêu tách miền được hỗ trợ | Một biên network đang chặn; cần xét service trung gian và secret. |
| Worker có thể gọi Report API quyền cao để export dữ liệu | Có đường lan tác động giữa vùng | Isolation thất bại qua **confused deputy** dù firewall chặn DB trực tiếp. |
| Worker được giới hạn CPU và queue riêng | Phạm vi lỗi vận hành được chủ ý phân vùng | Bằng chứng cần là tải worker cao không làm chức năng khác sụp. |

## 8. Mức cô lập process, container và VM: đừng đồng nhất tên công nghệ với mức tin cậy

### 8.1. Process isolation

Hệ điều hành thường dùng process với không gian địa chỉ tách biệt, quyền filesystem và cơ chế hệ thống để hạn chế truy cập trực tiếp sang process khác. Tuy nhiên process có thể giao tiếp bằng socket, IPC, file chia sẻ hoặc API. Nếu hai process chạy cùng một user có quyền rộng và dùng chung credential, ranh giới thực tế có thể yếu.

Một worker xử lý file độc hại thường không nên chạy cùng đặc quyền OS của service quản trị chỉ vì cả hai thuộc một ứng dụng.

### 8.2. Container isolation

Container tận dụng nhiều cơ chế kernel như namespaces, cgroups và quyền process để tạo môi trường chạy được giới hạn. Tuy nhiên:

- Nhiều container chia sẻ cùng kernel; lỗi kernel/runtime hoặc cấu hình quá quyền có thể ảnh hưởng các container khác.
- Các container cùng pod trong Kubernetes thường dùng chung network namespace; một sidecar có thể kết nối các listener trong pod.
- `privileged`, host mounts, host networking, khả năng truy cập container runtime socket hoặc service account token quá quyền có thể làm suy yếu cô lập.
- NetworkPolicy phụ thuộc plugin và cấu hình thực thi thực tế, không phải “có file YAML là đã chặn”.
- Mount secret/token hoặc biến môi trường dùng chung có thể mở biên dữ liệu dù filesystem và PID được tách.

Vì vậy câu **“đã chạy Docker/Kubernetes nên an toàn với input không tin cậy”** không phải một kết luận kỹ thuật đủ chứng cứ.

### 8.3. VM/hypervisor isolation

VM cung cấp một guest OS cùng không gian hệ thống được ảo hóa riêng; trong một số threat model, boundary này mạnh hơn so với các container dùng chung kernel. Nhưng:

- Lỗi hypervisor, host hoặc device/driver vẫn là rủi ro.
- Shared disks, credentials, management APIs và network connectivity có thể xóa tác dụng của biên.
- Việc vận hành image, patch, snapshot, telemetry và recovery có thêm chi phí.
- Không phải mọi workload cần VM riêng; mức cô lập phải tương xứng hậu quả nếu bị khai thác.

**Mức cô lập cần dựa trên giả định kẻ tấn công**. Với parser xử lý file lạ có thể cần sandbox chuyên biệt, container hardening hoặc VM/microVM khi rủi ro và nền tảng đòi hỏi. Với worker nội bộ chỉ xử lý dữ liệu đã kiểm chứng, cùng biên có thể không cần thiết; tuy vậy quyền IAM và dữ liệu vẫn phải giới hạn.

### 8.4. Cách ghi quyết định kiến trúc

Thay vì “chạy trong container riêng”, hãy ghi:

> Worker xử lý tài liệu không đáng tin chạy trong runtime tách với API chứa dữ liệu nhạy cảm; không có quyền host, không gắn secret ngoài nhiệm vụ, network egress chỉ đến vùng input/output đã định, credential giới hạn theo job, tài nguyên có quota; mức biên runtime được lựa chọn theo threat model và kiểm chứng bằng test.

Câu này có **đối tượng, ranh giới, quyền, kiểm soát và bằng chứng** rõ hơn tên công nghệ.

## 9. Network isolation khác authorization nghiệp vụ

Một VPC/subnet riêng hoặc service mesh có thể hạn chế **kết nối** nhưng không thay thế quyết định **ai được làm gì với tài nguyên nào**.

Ví dụ workload `grade-report-worker` hợp lệ được phép gọi `POST /internal/export`. Nếu API chỉ kiểm tra nguồn là mạng private rồi tin `tenant_id` do caller tự gửi, worker có thể xuất nhầm tenant khác. Network isolation đã cho phép **đường đúng về mặt kết nối**, nhưng phân quyền nghiệp vụ vẫn sai.

### 9.1. Hai tầng kiểm tra bổ sung

| Tầng | Kiểm tra | Ví dụ |
| --- | --- | --- |
| **Network/workload boundary** | Caller có được kết nối? Peer có danh tính dịch vụ hợp lệ? | Chỉ `report-worker-prod` được gọi Report Service. |
| **Business/resource boundary** | Caller hoặc job có permission cho tenant, lớp, thao tác, revision? | Worker chỉ xuất job được duyệt của lớp L trong tenant A. |

Đối với service thay mặt người dùng (*on behalf of*), backend cần phân biệt **initiating actor** với **effective workload identity**. Một service quyền cao không được trở thành *confused deputy* để người dùng không đủ quyền yêu cầu xuất dữ liệu ngoài scope.

### 9.2. Điểm cuối “internal” không phải bằng chứng quyền

Đường dẫn `/internal/*`, IP private, localhost, cluster DNS hoặc header `X-Internal: true` không tự chứng minh thẩm quyền. Phải kiểm tra identity và permission phù hợp ngay tại nơi có thể gây side effect, đồng thời kiểm soát direct-origin, admin route, queue handler và batch job.

**Compartmentalization** giúp đặt “admin API” vào miền nhạy cảm riêng; **isolation** bắt tất cả đường gọi nó chịu xác thực, authorization, scope và hành vi fail securely.

## 10. Data isolation và các bản sao thường bị bỏ sót

Một hệ thống có thể xử lý phân quyền trên database chính đúng nhưng vẫn lộ dữ liệu qua các bản sao. Điều này đặc biệt quan trọng khi mục tiêu compartmentalization là **cách ly dữ liệu theo tenant hoặc mức độ nhạy cảm**.

### 10.1. Những đường dữ liệu cần kiểm kê

- Database chính, read replica, materialized view và cache.
- Tệp đính kèm, bản preview, thumbnail, signed URL.
- Search index, analytics warehouse, data lake và báo cáo batch.
- Message queue, dead-letter queue, event log và payload retry.
- Log, trace, audit record, crash dump, heap snapshot.
- Backup, snapshot, restore point và môi trường phát triển sao chép dữ liệu.
- Pipeline ML/ETL hoặc tích hợp bên ngoài có nhận dữ liệu theo hợp đồng.

Nếu điểm của Trường A được bảo vệ trong Grade DB nhưng dump production được mở trong môi trường thử nghiệm dùng chung không có quyền tương ứng, cô lập dữ liệu theo tenant/độ nhạy **đã bị phá ở đường backup**.

### 10.2. Phân biệt encryption và isolation

Mã hóa là một lớp bảo vệ quan trọng; **mã hóa ở trạng thái lưu** không tự tạo ranh giới phân quyền theo tenant nếu một service có khả năng giải mã mọi bản ghi và trả plaintext cho bất kỳ caller nào.

Có thể xem xét **khóa theo mục đích/miền**, KMS grants theo workload, key rotation và envelope encryption nếu phù hợp. Nhưng phải kiểm tra **ai được gọi decrypt**, phạm vi key và đường trả dữ liệu đã giải mã. Một khóa riêng cho mỗi tenant vẫn không có tác dụng mong muốn nếu cùng một master role có toàn quyền sử dụng tất cả khóa.

### 10.3. Phân tách quyền đọc, sửa và quản trị

Một service được phép đọc tài liệu để tạo preview không cần quyền xóa backup. Một người phụ trách bảo mật được phép đọc audit không nhất thiết có quyền sửa/xóa audit. Một người tạo yêu cầu không nên tự duyệt và tự thực thi thay đổi ảnh hưởng lớn.

Đây là nơi isolation kết hợp với **least privilege** và **separation of duties** để bảo vệ tính toàn vẹn, không chỉ bí mật dữ liệu.

## 11. Failure isolation: chia vùng để hạn chế lan lỗi

Compartmentalization không chỉ quan tâm xâm nhập. Nó còn xác định **fault domains**, nơi một lỗi hạ tầng, quá tải hoặc sự cố phụ thuộc được kỳ vọng chỉ ảnh hưởng trong một phạm vi. **Failure isolation** là các cơ chế làm cho giới hạn đó thực sự có hiệu lực.

Ví dụ API tra cứu điểm và worker chuyển đổi video cùng dùng một worker pool duy nhất. Khi xuất hiện lượng video lớn, toàn bộ thread bị chiếm và API điểm không phản hồi. Hệ thống có hai chức năng nghiệp vụ, nhưng chưa có cách ly tài nguyên giữa chúng.

### 11.1. Các công cụ cô lập lỗi

| Tài nguyên/phụ thuộc | Cơ chế | Điều cần đo |
| --- | --- | --- |
| **CPU/RAM** | Limits, reservations, workload pool riêng, process/resource isolation | Tác động tới latency và memory của vùng khác khi một vùng quá tải. |
| **Worker/queue** | Queue partition, consumer pool theo loại công việc, concurrency limit, fair scheduling | Backlog, queue age và tốc độ xử lý của tenant/chức năng khác. |
| **Database** | Pool quota, query timeout, workload management, read replica khi phù hợp | Connection exhaustion, lock contention, p95/p99 truy vấn. |
| **API** | Rate limit, request budget, bulkhead, overload shedding | Tỷ lệ lỗi và thời gian phản hồi theo tenant. |
| **Outbound calls** | Deadline, retry budget, circuit breaker, fallback an toàn | Retry storm và tác động khi provider ngừng hoạt động. |
| **Storage** | Quota, lifecycle, giới hạn kích thước file và batch | Một tenant có chiếm hết dung lượng/I/O không. |
| **Rollout** | Canary, giới hạn phạm vi, rollback, change window | Một lỗi cấu hình/policy có lan tới toàn bộ tenant cùng lúc không. |

**Lưu ý:** fail securely vẫn bắt buộc. Khi authorization service lỗi, không được thay bằng `ALLOW` để giữ availability. Có thể tạm từ chối tính năng nhạy cảm trong khi vẫn phục vụ nội dung công khai hoặc các chức năng không phụ thuộc.

### 11.2. Chú ý shared failure

Hai pool worker riêng vẫn có thể dùng chung DB, IdP, KMS, DNS, cluster control plane hoặc hệ thống logging. Khi một thành phần chung lỗi, nhiều miền bị ảnh hưởng. Để hiểu blast radius thực tế, phải vẽ **các phụ thuộc chung** và kiểm tra điều kiện quá tải, cấu hình sai, mạng lỗi, lỗi policy hoặc mất khóa.

Không cần nhân bản mọi hạ tầng. Hãy xác định **giới hạn tác động chấp nhận**, điểm phụ thuộc chung, biện pháp dự phòng/giảm tải và mức chi phí phù hợp.

## 12. Mối quan hệ với các nguyên tắc secure design khác

| Nguyên tắc | Tác động đến việc chia vùng và cô lập |
| --- | --- |
| **Least privilege** | Giới hạn credential, service account và data grants bên trong từng miền; giảm tác động khi một principal bị chiếm. |
| **Secure defaults** | Vùng mới mặc định không cho kết nối/quyền ngoài nhu cầu, secret không được cấp phát rộng tự động. |
| **Defense in depth** | Dùng cả runtime sandbox, IAM, AuthZ, DB grants, network và audit theo rủi ro; không chỉ một rào chắn. |
| **Fail securely** | Khi policy, key, identity hoặc trạng thái job không xác minh được, không tự mở biên để hoàn tất tác vụ. |
| **Complete mediation** | Mọi lần truy cập qua biên chịu quyết định đang có hiệu lực; không dùng cache `ALLOW` vô thời hạn. |
| **Non-bypassability** | API phụ, job, queue, admin, direct-origin không được đi quanh điểm kiểm tra bắt buộc. |
| **Separation of duties** | Người sửa quyền IAM/đổi phân vùng không tự động có quyền đề xuất–duyệt–thực thi mọi thay đổi nhạy cảm. |
| **Economy of mechanism** | Chọn số vùng và công cụ vừa đủ, giảm rule chồng chéo và logic chính sách khó kiểm chứng. |
| **Open design** | Không dựa vào việc giấu tên subnet, namespace, endpoint hay công nghệ cô lập. |

**Compartmentalization mô tả cấu trúc của những miền**, isolation mô tả một phần đáng kể của **các bảo đảm tại biên**. Những nguyên tắc còn lại giúp chọn quyền, thiết lập mặc định, xử lý lỗi và chứng minh ranh giới không bị đi vòng.

## 13. Quy trình thiết kế: từ phân vùng tới kiểm chứng isolation

### Bước 1. Lập danh mục tài sản và tình huống đe dọa

Xác định dữ liệu, khóa, hệ thống chấm bài, chức năng thanh toán, báo cáo, công cụ admin, worker xử lý file và nguồn tài nguyên chung. Viết kịch bản như: “PDF worker bị chiếm quyền”, “token giảng viên bị lộ”, “tenant A quá tải queue”, “KMS lỗi”.

### Bước 2. Xác định blast radius chấp nhận được

Ví dụ:

> **OBJ-ISO-01:** Khi `preview-worker-prod` bị chiếm trong phạm vi credential và runtime của nó, actor không có quyền đọc/sửa Grade DB, ký chứng chỉ, xóa backup hoặc thay IAM.

> **OBJ-ISO-02:** Khi tenant A đẩy tải chuyển đổi cao vượt quota, tenant B vẫn có thể tra cứu điểm với mức SLO đã định trong điều kiện thử nghiệm đã nêu.

Những mục tiêu này có thể kiểm thử, thay vì “phải cô lập tốt”.

### Bước 3. Chia miền theo tài sản, mức tin cậy và hậu quả

Đây là bước thiên về **compartmentalization**. Tách môi trường, tenant, dữ liệu nhạy cảm, chức năng có input không tin cậy, admin plane, nhóm tài nguyên/queue khi cần. Nêu rõ owner và lý do có từng miền.

### Bước 4. Vẽ tất cả luồng qua biên

Bao gồm HTTP/RPC, queue, webhook, cron, batch, database, cache, search, log, backup, CI/CD, KMS và control plane. Mỗi đường phải có caller, principal, action, resource, scope và điều kiện.

### Bước 5. Chọn cơ chế isolation tương ứng

Xác định ranh giới process/container/VM, workload IAM, data authorization, DB grants/RLS, network, object ACL, KMS grants, sandbox, resource quota và runtime guard. Mặc định chặn các đường không nằm trong yêu cầu.

### Bước 6. Kiểm tra đường vượt vùng

Hỏi liệu actor từ miền C có thể:

- Lấy token/secret của miền B?
- Gọi một service quyền cao để thực hiện hành động thay (*confused deputy*)?
- Dùng queue/job giả hoặc endpoint internal để tạo side effect?
- Dùng admin API/CI/CD để sửa ranh giới?
- Đọc dữ liệu ở replica, analytics, backup hoặc log?
- Làm nghẽn nguồn lực dùng chung?

### Bước 7. Xây bộ test đúng mục tiêu cô lập

Gồm **positive test**, **negative test**, **failure injection**, **revocation** và **cross-tenant test**. Kiểm tra trạng thái dữ liệu và side effect ngoài dự kiến, không chỉ HTTP status hoặc một yêu cầu network bị chặn.

### Bước 8. Đo, theo dõi và cập nhật khi triển khai

Đo p95/p99, số service reachable, IAM permissions, số tenant dữ liệu có thể truy cập, queue backlog, thời gian thu hồi, drift policy và recovery scope. Khi thêm service, job, vendor, môi trường hoặc đường admin, cập nhật bản đồ vùng và bằng chứng isolation.

## 14. Ma trận kiểm thử: chứng minh biên cô lập có hiệu lực

Giả sử đã tách `Preview Worker` khỏi vùng `Grade DB`, `Certificate KMS`, `Admin API` và job của tenant khác.

| Mã | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| `ISO-01` | Worker có job preview đúng tenant/action | Đọc input và ghi output trong scope cho phép. |
| `ISO-02` | Worker dùng credential của mình để đọc Grade DB | Bị chặn bởi quyền, đường truy cập hoặc cả hai; không lộ dữ liệu. |
| `ISO-03` | Worker cố gọi KMS key ký chứng chỉ | KMS/IAM từ chối; không có chữ ký hợp lệ ngoài quyền. |
| `ISO-04` | Worker gọi admin API thay IAM policy | Không thể thay policy; audit/cảnh báo khi phù hợp. |
| `ISO-05` | Message queue tự khai `tenant_id=B` nhưng job gốc thuộc A | Worker đối chiếu job và không đọc/tạo output cho B. |
| `ISO-06` | Người dùng A biết chính xác `grade_id` của B | API/DB từ chối truy cập sai tenant. |
| `ISO-07` | Một endpoint export hoặc batch gọi cùng Grade DB | Cùng security objective áp dụng; không có đường bỏ qua. |
| `ISO-08` | Worker bị ngắt network hoặc PDP lỗi | Không fail-open để truy cập dữ liệu nhạy cảm. |
| `ISO-09` | Thu hồi credential worker trước lúc job chạy | Hành động mới bị từ chối theo giới hạn revocation đã định. |
| `ISO-10` | Tải PDF xấu làm worker tiêu thụ CPU/RAM cao | Sandbox/quota chặn lan quá tải theo mục tiêu thử nghiệm. |
| `ISO-11` | Conversion queue backlog lớn | API tra cứu điểm của tenant khác vẫn đạt SLO mục tiêu. |
| `ISO-12` | Worker thử qua Report API để export trái quyền | Service quyền cao không trở thành confused deputy. |
| `ISO-13` | Kết quả preview bị truy cập qua URL ký không còn hiệu lực | Bị từ chối đúng scope/thời hạn và cơ chế thu hồi thiết kế. |
| `ISO-14` | Một tenant có bản sao dữ liệu trong search/index/backup | Các bản sao không mở đường truy cập chéo tenant trái quyền. |
| `ISO-15` | Bật thêm replica hoặc thay đổi policy mạng | Không xuất hiện đường mới vượt biên; kiểm thử được chạy lại. |
| `ISO-16` | Một lỗi shared IdP/PDP ảnh hưởng nhiều miền | Sự cố được phát hiện, cách xử lý phù hợp fail securely và mục tiêu availability. |
| `ISO-17` | Caller có service identity hợp lệ nhưng không có permission nghiệp vụ | Không thể lợi dụng “nội bộ” để gọi action nhạy cảm. |
| `ISO-18` | API và worker được triển khai bản mới theo canary | Không xuất hiện quyền dư hoặc lan lỗi ngoài vùng rollout đã định. |

### 14.1. Test phải dùng mô hình attacker có căn cứ

Trong môi trường kiểm soát, kiểm thử có thể **giả định một worker đã bị xâm nhập** và đánh giá những gì principal/runtime của worker có thể làm. Không cần khai thác lỗ hổng thật hay tấn công production. Kết quả giúp trả lời:

- Worker có thể tới service nào?
- Nếu đến được, service có bắt buộc kiểm tra quyền không?
- Với credential hiện có, worker có thể đọc những tập dữ liệu nào?
- Có thể leo thang qua secret, admin API, CI/CD, queue hoặc service trung gian không?
- Lỗi worker có làm các chức năng khác mất khả dụng ngoài mục tiêu không?

### 14.2. Phân biệt test phân khoang và test cô lập

**Test compartmentalization:** tạo sự cố ở vùng C, xem **những miền và số người dùng/tenant** bị ảnh hưởng; đối chiếu bản đồ blast radius đã đặt.

**Test isolation:** cố gắng tương tác **qua một ranh giới cụ thể** bằng actor/job thiếu quyền; kiểm tra kết quả `DENY`, không có side effect và dữ liệu không rò.

Một phép thử có thể phục vụ cả hai, nhưng báo cáo nên tách **phạm vi hậu quả** khỏi **cơ chế chặn tại biên**.

## 15. Chỉ số vận hành: không chỉ đếm số vùng hoặc số container

Các thước đo nên tương ứng với lời hứa của kiến trúc.

| Chỉ số | Cách đo | Liên quan nhiều hơn |
| --- | --- | --- |
| **Số tài sản/tenant có thể bị tác động bởi một principal** | Review IAM, API/DB grants, negative tests và đường gọi có quyền | Blast radius / compartmentalization. |
| **Tỷ lệ đường qua biên có enforcement** | Kiểm kê API, RPC, job, admin, export, data copy và test coverage | Isolation / non-bypassability. |
| **Reachable sensitive services của worker** | Kiểm tra network/IAM và các đường qua service trung gian | Isolation. |
| **Số credential/khóa dùng chung nhiều miền** | Inventory secret và KMS grants | Cả hai: điểm lan quyền chung. |
| **Cross-tenant read/write violations** | Test trái quyền và audit production được phân loại | Isolation dữ liệu. |
| **Ảnh hưởng p95/p99 khi một vùng quá tải** | Failure injection theo chức năng/tenant | Failure isolation và blast radius. |
| **Thời gian thu hồi/cô lập miền sự cố** | Diễn tập revoke credential, khóa job, cách ly pool | Khả năng containment. |
| **Policy/config drift** | So sánh IAM, network, DB và deployment state với baseline | Độ tin cậy của ranh giới. |
| **Chi phí vận hành mỗi vùng** | Thời gian triển khai, số policy, log/metrics, ticket và lỗi cấu hình | Trade-off kiến trúc. |

### 15.1. Minh họa một phép đo

Giả định nền tảng đặt mục tiêu: một tenant bị quá tải conversion không được làm p95 API điểm của tenant khác vượt **250 ms** trong workload thử đã xác định. Kết quả thí nghiệm (số liệu **giả định**) cho thấy trước khi tách queue/worker pool, p95 là **430 ms**; sau khi thêm quota và pool riêng, p95 còn **210 ms**.

Điều này là **bằng chứng khả dụng cục bộ** cho mức cô lập trong điều kiện đo, không tự chứng minh dữ liệu được bảo vệ khỏi truy cập trái quyền, cũng không bảo đảm mọi failure mode. Cần kết hợp negative tests về IAM/tenant và kiểm tra các phụ thuộc chung như DB/KMS/IdP.

### 15.2. Chi phí phân vùng sâu hơn

Mỗi miền có thể kéo theo role, policy, key, network rule, dashboard, pipeline, backup và quy trình support riêng. Chia quá nhiều vùng có thể tăng lỗi cấu hình và làm policy khó hiểu. Hãy lựa chọn theo hậu quả nếu một biên hỏng, mức kiểm soát cần thiết và khả năng duy trì.

**Một kiến trúc tốt không nhất thiết có nhiều service hơn; nó có những biên đủ rõ, đủ mạnh và có thể kiểm chứng.**

## 16. Những sai lầm thường gặp trong bài toán này

**Sai lầm 1 – Dùng hai thuật ngữ thay cho nhau.** Gọi một namespace riêng là “đã compartmentalize và isolate” mà không xem quyền/đường gọi. Hãy tách quyết định chia vùng và cơ chế cưỡng chế.

**Sai lầm 2 – Đánh đồng cách ly vật lý với quyền dữ liệu.** Database hoặc VM riêng vẫn không an toàn nếu một service toàn quyền truy cập mọi tenant. Cần cả identity và data authorization.

**Sai lầm 3 – Chỉ xem network.** NetworkPolicy tốt không chặn một service quyền cao bị lừa làm thay; dùng thêm AuthZ theo action/resource và kiểm tra job.

**Sai lầm 4 – Tin container tự bảo đảm cô lập tuyệt đối.** Container chia sẻ kernel, có thể được cấu hình privileged/host mount; đánh giá runtime theo threat model và giảm quyền.

**Sai lầm 5 – Không xét control plane.** Một principal có quyền sửa IAM, KMS hoặc triển khai mọi service có thể phá biên, dù data plane có firewall.

**Sai lầm 6 – Quên các bản sao dữ liệu.** Log, analytics, search, backup, URL ký và queue có thể tạo đường chéo miền ngay khi DB chính đã đúng.

**Sai lầm 7 – Không xét noisy neighbor.** Tenant data isolation tốt không có nghĩa tenant traffic isolation tốt; cần quota, pool và đo SLO theo tenant.

**Sai lầm 8 – Nhiều lớp cùng tin nguồn giả.** Hai middleware cùng tin `tenant_id` từ client không phải hai hàng rào độc lập. Dùng nguồn thẩm quyền cho mỗi quyết định.

**Sai lầm 9 – Bỏ control khi lỗi phụ thuộc.** Timeout policy không được làm nội bộ tự `ALLOW`; cần fail securely và phương án vận hành phù hợp.

**Sai lầm 10 – Chỉ kiểm thử case thành công.** Worker tạo được preview hợp lệ không chứng minh nó không thể sửa điểm hoặc gọi admin. Cần negative/failure tests.

## 17. Bài tập thực hành: tách vùng và chứng minh cô lập

Một nền tảng có `Learning API`, `Grade Service`, `Document Store`, `Preview Worker`, `Certificate Signer`, `Analytics Job` và `Deployment Runner`. Có hai tenant A và B. Hiện tại:

- Mỗi service nằm ở một namespace, nhưng tất cả dùng credential `platform-admin`.
- Grade Service và Analytics Job truy cập một database nhiều tenant bằng cùng role có quyền đọc/sửa mọi bản ghi.
- Preview Worker xử lý PDF do người dùng tải lên, được mount secret ký chứng chỉ để “tiện dùng chung”.
- Tất cả tác vụ nền dùng một queue và một worker pool; PDF lỗi làm chậm cập nhật điểm.
- Đường `/internal/grades/export` chỉ tin `X-Internal: true`.
- Backup, search index và log được lưu trong một vùng quyền đọc rộng.
- Runner có thể sửa IAM và triển khai mọi môi trường không cần phê duyệt.

### Yêu cầu

1. Xác định **ít nhất năm quyết định compartmentalization** và **ít nhất năm control isolation** tương ứng, không nhầm lẫn hai nhóm.
2. Viết hai security objectives: một về confidentiality/cross-tenant, một về containment khi Preview Worker bị chiếm.
3. Giải thích vì sao namespace riêng chưa bảo đảm isolation.
4. Đề xuất chiến lược tách service account, DB/KMS/queue privileges và giới hạn control plane.
5. Nêu cách xử lý shared dependencies và nguy cơ noisy neighbor.
6. Viết ba negative tests, một failure test, một revocation test và một positive test.
7. Chọn ba chỉ số đủ để báo cáo tính cô lập và vùng ảnh hưởng sau khi thay đổi.

### Gợi ý đáp án

| Phân khoang cần có (compartmentalization) | Ranh giới phải thực thi (isolation) | Kiểm chứng |
| --- | --- | --- |
| **Tenant A và B** có miền dữ liệu riêng | API/DB query scope tenant, permission theo tài nguyên, DB grants/RLS khi phù hợp | A biết ID dữ liệu B vẫn bị từ chối. |
| **Preview Worker** tách khỏi Grade/Signer | Sandbox, workload identity riêng, không có quyền DB/KMS, egress hạn chế | Worker không thể đọc điểm hoặc ký chứng chỉ. |
| **Certificate Signer** có vùng khóa riêng | KMS grants chỉ cho service ký hợp lệ, không cấp key-admin cho worker | Credential worker không ký được. |
| **Analytics** có miền read-only được kiểm soát | Quyền đọc tập dữ liệu/tenant được phê duyệt, không sửa dữ liệu gốc | Analytics không update điểm. |
| **Queue chuyển đổi** tách khỏi tác vụ điểm | Consumer pool, concurrency/CPU/queue quota và backpressure | Tải PDF cao không làm API điểm vượt SLO. |
| **Control plane** tách khỏi data plane | IAM quản trị, JIT/SoD, approval, audit, runner scope theo môi trường | Runner không tự cấp quyền global ngoài quy trình. |
| **Backup/log/search** có phạm vi dữ liệu và quyền rõ | ACL/retention, tenant scope, audit và đường restore an toàn | Người dùng/worker không có quyền đọc bản sao trái phạm vi. |

**OBJ-TENANT-01:** Mọi đường đọc/sửa dữ liệu riêng tư của tenant B chỉ cho phép actor hoặc workload được cấp quyền trong scope B; actor của A không thể truy cập B chỉ nhờ biết ID hoặc endpoint.

**OBJ-WORKER-01:** Nếu Preview Worker bị xâm nhập trong phạm vi danh tính và runtime của nó, principal đó không thể đọc/sửa điểm, sử dụng khóa ký chứng chỉ hay thay IAM, đồng thời quá tải worker không làm chức năng điểm của tenant khác vượt SLO được xác định.

**Negative tests:** user tenant A đọc grade B; Preview Worker dùng credential gọi KMS ký hoặc Grade DB; Analytics Job cố cập nhật điểm. **Failure test:** tạo tải lớn vào queue preview trong sandbox và đo API điểm. **Revocation test:** thu hồi identity worker rồi thử job/API mới theo giới hạn thu hồi. **Positive test:** user có quyền xem điểm của mình và worker xử lý đúng preview job đều thành công.

**Bằng chứng:** ma trận actor/action/resource, policy/quyền hạ tầng thực, dữ liệu/trạng thái cuối, audit, tốc độ lan lỗi, p95/p99 theo tenant và số đường tới service nhạy cảm. Không thể kết luận chỉ từ số namespace.

## 18. Checklist khi giải thích và thiết kế hai nguyên tắc

- [ ] Đã phân biệt rõ **compartmentalization = tổ chức vùng** và **isolation = bảo vệ ranh giới**, không dùng thuật ngữ lẫn lộn.
- [ ] Có security objectives về phạm vi tác động, dữ liệu, đặc quyền và khả dụng trước khi chọn container/VM/namespace.
- [ ] Các miền được chia theo rủi ro, tenant, chức năng, độ nhạy, môi trường và fault domain khi phù hợp.
- [ ] Mọi đường qua biên (API, RPC, queue, worker, admin, batch, backup) đã được liệt kê.
- [ ] Đã xác định identity, action, resource, tenant, context, trạng thái và thời hạn tại từng điểm thực thi quyền.
- [ ] Service/workload identities riêng, không có credential quản trị toàn hệ thống không cần thiết.
- [ ] Runtime isolation (process/container/VM/sandbox) được đánh giá theo threat model, không được coi là tuyệt đối.
- [ ] Network/egress filtering bổ sung cho AuthZ nghiệp vụ, không thay nó.
- [ ] Dữ liệu của tenant và các bản sao như cache, search, log, analytics, backup được bảo vệ theo đúng phạm vi.
- [ ] KMS, khóa và secret chỉ được dùng bởi các principal có nhu cầu; quyền quản trị khóa không cấp cho worker thường.
- [ ] Có quota/bulkhead/queue separation để cô lập noisy neighbor theo SLO.
- [ ] Đã đánh giá IdP, PDP, DB, KMS, CI/CD và control plane như shared dependencies.
- [ ] Policy/identity lỗi không làm fail-open hoặc cấp quyền vượt biên.
- [ ] Có positive, negative, cross-tenant, failure, concurrency và revocation tests ở môi trường kiểm soát.
- [ ] Đo được blast radius, reachability, quyền thực, p95/p99, revocation lag và phạm vi phục hồi.
- [ ] Rủi ro còn lại, owner, quyết định kiến trúc, hạn chế kỹ thuật và kế hoạch tái kiểm tra được ghi nhận.

**Kết luận:** Nếu **compartmentalization** là việc quyết định “ta cần những khoang nào và muốn sự cố dừng ở đâu”, thì **isolation** là việc xây dựng và kiểm chứng “điều gì ngăn sự cố, quyền hoặc dữ liệu đi qua thành khoang khác”. Một hệ thống chỉ chia vùng trên sơ đồ mà thiếu biên thực thi sẽ có **blast radius lớn hơn dự kiến**; một hệ thống chỉ có vài biên kỹ thuật nhưng không chủ động phân khoang theo rủi ro có thể vẫn tồn tại shared privilege và shared failure. Thiết kế an toàn cần cả hai: chọn vùng dựa trên tài sản và hậu quả, rồi dùng đặc quyền tối thiểu, mặc định từ chối, nhiều lớp kiểm soát và kiểm thử có bằng chứng để chứng minh ranh giới thực sự bảo vệ hệ thống.
