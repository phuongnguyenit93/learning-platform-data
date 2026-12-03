# Boundary giữa service và database

## 1. Vì sao đường nối service–database là một trust boundary?

**Trust boundary (ranh giới tin cậy)** là vị trí mà dữ liệu, danh tính hoặc thẩm quyền đi giữa hai miền có giả định bảo mật khác nhau. Khi một **service** gửi truy vấn đến **database**, nó không đơn thuần gọi một hàm lưu trữ: nó chuyển từ lớp thực thi nghiệp vụ sang lớp nắm giữ dữ liệu, quyền đọc/ghi, transaction và những cơ chế có thể gây tác động rộng.

Ví dụ nền tảng học tập có `Grade Service` quản lý điểm của nhiều trường. Một request `GET /grades/{id}` đi qua API. Service đọc `grade_id` và yêu cầu database lấy bản ghi. Nếu service kiểm tra sai tenant hoặc sử dụng database credential có toàn quyền, một yêu cầu từ trường A có thể truy cập điểm của trường B. Ngược lại, nếu service bị khai thác qua lỗi xử lý request, quyền database quá rộng có thể biến một sự cố ở một endpoint thành rò rỉ hoặc sửa dữ liệu toàn hệ thống.

**Boundary giữa service và database** buộc người thiết kế hỏi:

- Ai thật sự kết nối tới database: người dùng, service account, worker hay một tài khoản dùng chung?
- Service được phép **làm gì, với bảng/bản ghi/tài nguyên nào**, hay database đang tin toàn bộ logic của ứng dụng?
- Dữ liệu `tenant_id`, `owner_id`, `approved`, trạng thái workflow và role đến từ **nguồn nào**? Chúng có thể bị người gọi tự khai không?
- Truy vấn đã được bảo vệ trước đầu vào không đáng tin chưa? Có đường batch, queue, admin hoặc migration đi vòng logic API không?
- Quyền, trạng thái và transaction có nhất quán ở **thời điểm dữ liệu được đọc/ghi** không?
- Khi mất kết nối, cache lỗi hoặc query bị timeout, ứng dụng có **fail securely** hay tự động bỏ kiểm tra?

Trong thiết kế an toàn, **database không nên mặc nhiên tin mọi truy vấn đến từ subnet nội bộ**, còn service cũng không được mặc định coi mọi dữ liệu truy xuất là hợp lệ với người dùng đang yêu cầu.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Vẽ luồng dữ liệu qua boundary giữa API/service, connection pool, database, read replica, cache, worker và công cụ vận hành.
2. Giải thích vai trò của **authentication, authorization, least privilege, TLS, network isolation, input handling, row-level security (RLS)** và audit tại ranh giới này.
3. Nhận diện lỗi **SQL injection, Broken Object Level Authorization (BOLA/IDOR), truy cập chéo tenant, lộ credential, session context bị rò, race/TOCTOU** và bypass qua đường phụ.
4. Thiết kế hợp đồng truy vấn, quyền database, consistency và hành vi lỗi bảo vệ hệ thống.
5. Viết security objectives và ma trận positive/negative/failure/concurrency tests để kiểm chứng trước khi triển khai.

Bài học phục vụ phạm vi **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**: vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi an toàn, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc.

## 2. Hai phía của ranh giới và những giả định phải kiểm chứng

Một service có thể chạy trong container, VM hoặc serverless function; database có thể là một máy riêng, cluster dùng chung hoặc dịch vụ quản lý. **Việc chia hạ tầng không tự tạo phân quyền an toàn**. Cần mô tả rõ bên gọi, nơi ra quyết định và tài sản có thể bị tác động.

| Thành phần | Nhiệm vụ chính | Điều không được mặc định tin |
| --- | --- | --- |
| **Client / caller** | Yêu cầu xem/sửa dữ liệu qua API | `user_id`, `tenant_id`, role, object ID hoặc trạng thái do client tự khai không chứng minh quyền. |
| **API / domain service** | Xác thực principal, áp policy nghiệp vụ, tổ chức transaction | Việc caller đã đăng nhập không cho phép xem mọi object; role trong token có thể cũ. |
| **Data-access layer / ORM** | Tạo query có tham số, áp scope, mapping dữ liệu | ORM không tự ngăn BOLA, quyền DB quá rộng hoặc raw query sai. |
| **Connection pool / driver** | Quản lý kết nối, session, transaction, timeout | Một connection được tái sử dụng có thể còn session state hoặc transaction lỗi từ request trước. |
| **Database engine** | Lưu dữ liệu, xử lý query, transaction, grants, constraints, RLS nếu dùng | Query từ mạng riêng chưa chắc được ủy quyền; DB role có thể vượt phạm vi nghiệp vụ. |
| **DB admin / migration** | Thay schema, quyền, dữ liệu và phục hồi | Tài khoản triển khai có thể có đặc quyền lớn; không phù hợp cho traffic ứng dụng thường ngày. |
| **Replica / backup / analytics** | Phục vụ đọc, khôi phục hoặc báo cáo | Bản sao có thể lộ cùng dữ liệu dù primary đã được bảo vệ. |

### 2.1. Database là nguồn dữ liệu có thẩm quyền, không phải nguồn của mọi quyết định

Một database có thể biết bản ghi `grade_id` thuộc tenant nào, đã khóa hay chưa. Nhưng nó không nhất thiết biết giảng viên nào được phân công lớp nào, phê duyệt nào còn hiệu lực, hoặc một request có hoàn thành xác thực tăng cường. **Quyền nghiệp vụ có thể cần dữ liệu từ nhiều nguồn**.

Do đó, không nên gán toàn bộ trách nhiệm cho “database có RLS” hoặc “API có JWT”. **Service** phải xác minh quyền/ngữ cảnh nghiệp vụ; **database** nên giới hạn những khả năng thực tế mà service credential được phép thực hiện, tùy theo mô hình cô lập đã chọn.

### 2.2. Service có thể bị xâm nhập

Threat model nên bao gồm:

- Lỗi input/serialization khiến service thực hiện truy vấn ngoài ý định.
- RCE hoặc lộ credential của một worker.
- Request hợp lệ về cấu trúc nhưng sai quyền đối tượng hoặc sai tenant.
- Lỗi ứng dụng tạo SQL không có điều kiện giới hạn, hoặc bỏ quên đường export/admin.
- Một service tin field `approved=true` từ message queue.
- Tài khoản DB bị cấp quyền owner/superuser vì “đỡ lỗi permission”.
- Cấu hình network, TLS, KMS hoặc policy bị sai/đến chậm.

Khi giả định một service đã bị chiếm quyền, **các DB grants, data scopes, ranh giới workload và audit** là những lớp giúp giảm bán kính ảnh hưởng; không phải bảo đảm rằng mọi hành động trái phép đều bất khả thi.

## 3. Data Flow Diagram: request, identity và dữ liệu đi qua đâu?

```mermaid
flowchart TD
    USER["Người dùng / client"]
    GATE["Gateway: kênh và identity boundary"]
    API["Grade API: business PEP"]
    POL["Policy / entitlement"]
    POOL["DB connection pool"]
    DB[("Grade database")]
    WORK["Export Worker: workload identity"]
    JOB[("Authorized Job Store")]
    REPL[("Read replica / analytics")]
    BACK[("Backup")]
    AUD[("Audit / Alerts")]

    USER --> GATE --> API
    API -->|"subject/action/resource"| POL
    API -->|"Query scoped + authenticated DB identity"| POOL
    POOL --> DB
    API -->|"Create job có quyền"| JOB
    JOB --> WORK
    WORK -->|"Kiểm tra job rồi đọc đúng scope"| DB
    DB --> REPL
    DB --> BACK
    API -.-> AUD
    WORK -.-> AUD
```

Các mũi tên ở đây là **luồng dự kiến**, chưa chứng minh có kiểm soát thực tế. Cần phân biệt ít nhất những ranh giới sau:

1. **Client → Gateway/API:** thông tin do người dùng tự kiểm soát trở thành dữ liệu cần xác thực và kiểm tra.
2. **API → policy/resource state:** service lấy quyết định quyền từ nguồn đáng tin; policy có thể thay đổi theo thời gian.
3. **Service/driver → database:** danh tính kết nối, câu lệnh, transaction, grants và phiên TLS có hiệu lực.
4. **API → queue → worker → database:** worker là principal khác; một job không tự chứng minh được người khởi tạo có quyền.
5. **Primary DB → replica/backup/analytics:** dữ liệu đi sang các bản sao có vùng quyền và mục đích riêng.
6. **Ops/control plane → database:** schema migration, restore và thay quyền không đi cùng security objective của request thông thường.

**Mọi đường đọc/ghi dữ liệu nhạy cảm đều phải có điểm thực thi bảo vệ phù hợp**, không chỉ đường REST công khai.

### 3.1. Bảng giao tiếp qua boundary

| Luồng | Chủ thể trực tiếp | Bằng chứng đáng tin | Điểm cưỡng chế |
| --- | --- | --- | --- |
| API đọc điểm | `grade-api-prod` thay mặt user | User identity đã xác minh, tenant membership, quan hệ với lớp | API AuthZ và DB scope/grants. |
| Worker xuất báo cáo | `export-worker-prod` | Workload identity, job record có action/tenant/revision | Worker policy + quyền đọc DB và output store. |
| Scheduler báo cáo định kỳ | `report-scheduler` | Lịch/job được ủy quyền, scope nghiệp vụ | Job executor + DB read role riêng. |
| Admin migration | `migration-runner` | Change approval, role/schema scope, thời gian triển khai | Pipeline/policy và DB role đặc biệt. |
| Backup/restore | `backup-agent` | Chính sách khôi phục, danh tính workload chuyên dụng | DB/backup grants + audit và restore guard. |
| Analytics/read replica | `analytics-reader` | Chấp thuận tập dữ liệu, quyền query/tenant | Replica/data warehouse permissions + privacy controls. |

## 4. Security objectives cho boundary service–database

Một security objective tốt mô tả **ai được làm gì trên dữ liệu nào và trong điều kiện nào**, không chỉ nói “database nằm trong subnet private”.

> **OBJ-DB-01 – Phân quyền đối tượng:** User hoặc workload không thể đọc/sửa bản ghi điểm ngoài tenant và quan hệ được cấp quyền, kể cả khi biết ID hợp lệ hoặc gọi endpoint phụ.

> **OBJ-DB-02 – Giới hạn service credential:** Nếu credential của `preview-worker-prod` bị lộ, principal đó không thể cập nhật bảng điểm, đọc secret quản trị hoặc thực hiện thao tác DDL ngoài nhiệm vụ.

> **OBJ-DB-03 – Tính toàn vẹn khi cập nhật:** Chỉ các bản ghi có trạng thái/version hợp lệ và phê duyệt còn hiệu lực mới bị sửa; một điều kiện được kiểm tra trước đó không cho phép ghi sau khi trạng thái thay đổi.

> **OBJ-DB-04 – Không mở quyền khi lỗi:** Khi không xác minh được identity, tenant, policy hoặc trạng thái bản ghi, hệ thống không trả dữ liệu riêng tư hoặc ghi trái quyền.

> **OBJ-DB-05 – Bản sao dữ liệu:** Quyền và vòng đời bảo vệ được áp dụng cho dữ liệu ở primary, replica, export, backup và analytics; không để đường phụ làm lộ dữ liệu ngoài phạm vi.

### 4.1. Điều kiện kiểm chứng không thể chỉ là “đã kết nối bằng TLS”

Một bài test TLS thành công có thể chứng minh kênh được bảo vệ theo cấu hình, nhưng **không chứng minh** service account có ít quyền, user có quyền trên record, hoặc một transaction không bỏ qua trạng thái workflow. Mỗi mục tiêu phải gắn với **cơ chế và bằng chứng riêng**, đồng thời kiểm tra sự phối hợp của chúng.

## 5. Lớp danh tính: service kết nối DB bằng principal nào?

Database thường không nhìn thấy người dùng web; nó nhìn thấy **database role / credential** của service. Nếu mọi endpoint, worker và maintenance script đều dùng chung một tài khoản `db_admin`, database mất khả năng phân biệt hoạt động theo chức năng và một lộ credential có thể tác động rộng.

### 5.1. Phân vai DB role theo nhiệm vụ

| Principal | Cần quyền gì? | Không nên có gì? |
| --- | --- | --- |
| `grade_api_reader` | `SELECT` trên tập bảng/view cần đọc, scope phù hợp | `UPDATE` điểm, `DROP` schema, quản lý role. |
| `grade_api_writer` | `SELECT/UPDATE` những bảng/cột cần thiết để ghi điểm theo nghiệp vụ | Quyền sửa IAM, xoá database hoặc đọc secret. |
| `export_worker_reader` | Đọc tập dữ liệu export đúng nhiệm vụ | DDL, cập nhật điểm, đọc mọi tenant ngoài job. |
| `preview_worker` | Thường không cần kết nối Grade DB | Credential đọc/sửa bảng điểm. |
| `schema_migrator` | Thay schema trong thời điểm/phạm vi phê duyệt | Quyền luôn hoạt động trong runtime của API. |
| `backup_agent` | Quyền tạo backup/khôi phục theo cơ chế chuyên dụng và phạm vi cần | Quyền nghiệp vụ ngoài chức năng và quyền xóa backup tùy tiện. |
| `security_auditor` | Đọc metadata/audit được phê duyệt | Sửa log, cập nhật dữ liệu nghiệp vụ hoặc tự cấp quyền. |

Các quyền cụ thể phụ thuộc vào engine, cơ chế triển khai và threat model. Một DB không hỗ trợ giới hạn theo bảng/cột/row ở mức mong muốn có thể cần bổ sung enforcement trong service, tách database hoặc dùng những đặc quyền khác phù hợp.

### 5.2. Xác thực kết nối khác với phân quyền nghiệp vụ

- **Database authentication:** chứng minh principal kết nối DB và xác định database role.
- **Transport security:** bảo vệ đường truyền và xác minh peer theo cấu hình.
- **DB authorization:** quyết định role được thao tác với schema, bảng, cột hoặc hàng nào.
- **Business authorization:** quyết định user/workload được thực hiện action nào với bản ghi cụ thể trong trạng thái hiện tại.

Cả bốn có thể cần đồng thời. Một `SELECT` được DB cho phép vì service role có quyền đọc bảng **không có nghĩa user cuối đã được phép xem bản ghi**.

### 5.3. Không nhúng quyền quản trị vào ứng dụng thường ngày

Lưu credential trong secret manager có kiểm soát; khi nền tảng hỗ trợ, ưu tiên danh tính workload hoặc credential ngắn hạn phù hợp. Không hardcode mật khẩu DB trong source, image, code client, tài liệu, command line được log hoặc file cấu hình công khai. Cần kế hoạch rotation/revocation, audit và cập nhật connection pool khi credential đổi.

**Service identity riêng** có ích ngay cả khi nhiều service cùng dùng một DB cluster, vì DBA/policy có thể phân quyền và truy vết theo nhiệm vụ.

## 6. Network và TLS: bảo vệ kênh nhưng không cấp quyền dữ liệu

Kết nối service–database là một bề mặt cần được giới hạn:

- Chỉ workload cần thiết mới được phép mở kết nối đến DB endpoint/port.
- Quản trị và migration không mặc nhiên dùng cùng đường hoặc principal với runtime.
- Khi dùng TLS, cần xác thực server certificate/hostname hoặc cơ chế trust được cấu hình đúng; không dùng `verify=false` chỉ để “chạy được”.
- Tránh lộ dữ liệu nhạy cảm qua traffic hoặc thông báo lỗi trên mạng không phù hợp.
- Ghi nhận và cảnh báo kết nối ngoài dự kiến, thay đổi security groups, firewall, NetworkPolicy hoặc identity.
- Đánh giá DNS, proxy, service discovery và đường direct DB access trong trust model.

**Private IP, VPC, subnet, Kubernetes namespace và mTLS đều không tự thay thế DB grants hoặc authorization theo object.** Network policy hạn chế ai *có đường kết nối*; sau khi kết nối, một principal hợp lệ vẫn có thể gửi query sai scope.

### 6.1. Hai cấp kiểm soát có ý nghĩa khác nhau

| Tình huống | Network/TLS giúp gì? | Còn phải kiểm gì? |
| --- | --- | --- |
| Workload không liên quan cố kết nối Grade DB | Hạn chế đường kết nối từ workload đó | DB role nếu có đường khác, API authorization và IAM. |
| Grade API kết nối hợp lệ tới DB | Bảo vệ kênh, xác minh endpoint | Quyền `SELECT/UPDATE`, tenant scope và state guard. |
| Một proxy thay đổi đường DB | Có thể phát hiện/cản khi xác minh certificate đúng | Phân quyền truy vấn và quản lý trust store. |
| Preview Worker bị chiếm quyền | Egress hạn chế có thể chặn DB | Không cấp credential DB/KMS có quyền thừa ngay cả nếu egress lỗi. |
| DB port bị lộ do ingress drift | Network baseline và cảnh báo hỗ trợ phát hiện | DB phải từ chối principal thiếu xác thực/quyền. |

### 6.2. Mạng riêng không giải quyết dịch chuyển ngang

Nếu service A có quyền gọi service B và B có credential DB toàn quyền, kẻ tấn công chiếm A có thể lừa B thực hiện thao tác ngoài quyền (*confused deputy*). Vì vậy cần kiểm soát **cả đường trực tiếp lẫn đường gián tiếp qua service quyền cao**, thay vì chỉ xác nhận A không có kết nối thẳng đến DB.

## 7. Query boundary: đầu vào không đáng tin phải trở thành câu lệnh an toàn

Một trong các nguy cơ cổ điển khi qua boundary service–database là **SQL injection**: dữ liệu do caller ảnh hưởng được ghép thành cấu trúc câu lệnh và làm database diễn giải một phần input như cú pháp thay vì giá trị.

### 7.1. Anti-pattern: nối chuỗi SQL từ input

```python
# Pseudocode CÓ LỖ HỔNG – chỉ dùng để nhận diện, không triển khai.
def find_grade(request):
    grade_id = request.query["grade_id"]
    sql = "SELECT * FROM grades WHERE id = '" + grade_id + "'"
    return db.execute(sql)
```

Lỗi nằm ở **cách tạo câu lệnh**, không chỉ ở việc input “trông có vẻ nguy hiểm”. Nếu input được gắn vào cấu trúc SQL, DB có thể hiểu sai ý định. Tự lọc một vài ký tự hoặc cố thoát chuỗi thủ công không thay thế cơ chế parameterization.

### 7.2. Parameterized query – tách câu lệnh và giá trị

```python
# Pseudocode minh họa: placeholder/driver tùy công nghệ.
def find_grade(request, actor):
    actor = identity.verify(actor)
    tenant = identity.active_tenant(actor)

    sql = """
        SELECT id, student_id, score, status
        FROM grades
        WHERE id = :grade_id AND tenant_id = :tenant_id
    """
    rows = db.execute(
        sql,
        {"grade_id": request.path["grade_id"], "tenant_id": tenant.id},
    )
    return enforce_object_authorization(actor, rows)
```

Ưu điểm chính: **cấu trúc truy vấn cố định, dữ liệu được truyền qua tham số do driver xử lý**, đồng thời query có điều kiện tenant lấy từ nguồn đáng tin. Tuy vậy, code vẫn phải xác minh actor có quyền **đọc bản ghi** – parameterization không sửa BOLA hoặc quyền nghiệp vụ sai.

### 7.3. Các điểm parameterization không tự giải quyết

- **Tên bảng/cột, chiều sắp xếp** thường không thể thay bằng value placeholder như giá trị thông thường. Nếu hỗ trợ sort linh hoạt, dùng **allowlist** xác định các định danh hợp lệ, không ghép trực tiếp từ input.
- **ORM/query builder** giúp tách dữ liệu và cấu trúc ở nhiều trường hợp, nhưng raw query, expression động, stored procedure hoặc API escape hatch có thể vẫn tạo lỗ hổng.
- **Input validation** cần bảo đảm kiểu, phạm vi và định dạng phù hợp nghiệp vụ; một UUID hợp lệ vẫn có thể trỏ tới object ngoài quyền.
- **Stored procedure** không tự an toàn nếu nó xây dynamic SQL từ chuỗi đầu vào mà không kiểm soát.
- **Quyền DB** nên giới hạn thiệt hại nếu một query ngoài ý định được thực thi; `db_admin` là lựa chọn rủi ro cao.

### 7.4. Cho phép lựa chọn sort bằng allowlist

```python
# Pseudocode: định danh SQL lấy từ mapping server-owned.
SORTS = {
    "date": "created_at",
    "score": "score",
}
DIRECTIONS = {"asc": "ASC", "desc": "DESC"}

def build_grades_query(sort_input, direction_input):
    column = SORTS.get(sort_input)
    direction = DIRECTIONS.get(direction_input)
    if column is None or direction is None:
        raise BadRequest("unsupported sort")

    sql = (
        "SELECT id, score FROM grades "
        "WHERE tenant_id = :tenant_id "
        "ORDER BY " + column + " " + direction
    )
    return sql  # tenant_id vẫn được bind bằng parameter.
```

Ở đây phần ghép vào SQL chỉ đến từ mapping cố định ở server. Trong hệ thống thật vẫn cần xử lý phân trang, quyền cột, nguồn tenant đáng tin, giới hạn số dòng và tránh trả dữ liệu không được phép.

## 8. Tenant boundary: cùng database không có nghĩa được xem dữ liệu của nhau

Ứng dụng SaaS nhiều tenant có thể dùng:

1. **Bảng chung** với `tenant_id`.
2. **Schema riêng** theo tenant.
3. **Database riêng** theo tenant.
4. **Cluster riêng** cho các nhóm có yêu cầu cô lập cao.

Mỗi mô hình có trade-off về isolation, vận hành, migration, phục hồi và chi phí. Quan trọng nhất là **cơ chế thực thi và credential thực tế**: database riêng cũng vô ích nếu một service account bị chiếm có quyền tới mọi database.

### 8.1. Chọn tenant từ nguồn đã xác minh

Anti-pattern:

```python
# Pseudocode CÓ LỖ HỔNG.
def list_grades(request):
    tenant_id = request.query["tenant_id"]
    return db.execute(
        "SELECT * FROM grades WHERE tenant_id = :tenant",
        {"tenant": tenant_id},
    )
```

Có `WHERE tenant_id = ...` nhưng actor được tự khai tenant. Điều kiện này có thể dẫn tới **truy cập chéo tenant**.

Hướng tốt hơn:

```python
# Pseudocode minh họa kiểm tra đối tượng.
def list_grades(request):
    actor = verify_identity(request)
    tenant = verify_membership_and_active_tenant(actor)
    if not policy.can_list_grades(actor, tenant):
        raise Forbidden()

    rows = db.execute(
        """
        SELECT id, student_id, score
        FROM grades
        WHERE tenant_id = :tenant_id
        LIMIT :limit
        """,
        {"tenant_id": tenant.id, "limit": validated_page_size(request)},
    )
    return filter_authorized_fields(actor, rows)
```

**Chưa đủ nếu policy yêu cầu quyền chi tiết trên từng lớp/bản ghi.** Một user thuộc tenant B không đồng nghĩa được xem mọi điểm B. Cần kiểm tra quan hệ với lớp/học viên và dữ liệu trả ra theo quyền.

### 8.2. RLS – hàng rào dữ liệu hữu ích nếu hiểu đúng phạm vi

**Row-Level Security (RLS)** ở một số DB engine có thể giới hạn những hàng được trả/được sửa dựa trên policy. Ví dụ khái niệm theo PostgreSQL:

```sql
-- Ví dụ khái niệm; cần review grants/owner và môi trường cụ thể.
ALTER TABLE grades ENABLE ROW LEVEL SECURITY;

CREATE POLICY grade_tenant_select
ON grades
FOR SELECT
TO grade_reader
USING (
    tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
```

Để có ý nghĩa, ứng dụng phải:

- Xác minh tenant từ danh tính/quyền có thẩm quyền.
- Đặt tenant context trong **phạm vi transaction** một cách nhất quán, tránh rò qua connection pooling.
- Dùng DB role không có quyền **BYPASSRLS** hoặc các đặc quyền owner/superuser phá mục tiêu cô lập.
- Kiểm tra chính sách cho `SELECT`, `UPDATE`, `INSERT` và `DELETE` tương ứng; điều kiện đọc không đương nhiên kiểm soát đầy đủ mọi đường ghi.
- Kiểm tra quyền qua reporting, job, stored procedure, function bảo mật, views và migration.
- Viết test về truy vấn thiếu `tenant_id`, truy vấn chéo tenant, transaction lỗi và reuse connection.

**Giới hạn quan trọng:** nếu application role có thể tự đặt một session variable `app.tenant_id` tùy ý, policy dựa hoàn toàn vào biến đó **không thể tự chống lại một service bị chiếm quyền hoàn toàn hoặc SQL injection cho phép thay session state**. Nó có thể giúp ngăn **lỗi vô ý bỏ tenant filter** khi service đặt context đúng, nhưng khả năng chống kẻ tấn công kiểm soát service cần ranh giới mạnh hơn, ví dụ DB identities/roles khác nhau, phạm vi credential nhỏ hơn hoặc tách dữ liệu theo risk.

### 8.3. Connection pooling và state bị rò qua request

Nếu session của request A đặt `tenant_id=A`, trả connection về pool, rồi request B mượn lại connection còn context cũ, B có thể đọc dữ liệu sai phạm vi. Cơ chế cần thiết phụ thuộc driver và database, nhưng nguyên tắc là:

- Phạm vi session/transaction state rõ ràng; không để dữ liệu request trước trở thành state mặc định của request sau.
- Nếu dùng `SET LOCAL` hoặc cơ chế tương đương, phải bảo đảm hoạt động trong transaction phù hợp, commit/rollback đúng.
- Không để kết nối với transaction lỗi, role thay đổi hoặc `search_path` không mong muốn được tái sử dụng mà không reset phù hợp.
- Test **A → B → A** trên cùng pool/connection, kể cả lỗi giữa chừng, concurrent requests và retry.
- Phân biệt read pool, write pool, admin pool và credential nếu mức quyền khác nhau.

### 8.4. Chọn DB model theo rủi ro, không theo khẩu hiệu

| Mô hình | Điểm mạnh | Điều cần kiểm chứng |
| --- | --- | --- |
| Bảng chung với tenant scope | Đơn giản vận hành, tận dụng hạ tầng chung | Tất cả đường query, RLS/role và bản sao đều có kiểm soát đúng. |
| Schema riêng | Phân tổ chức rõ hơn, có thể tách grants | `search_path`, migration, stored procedure và quyền cross-schema. |
| Database riêng | Dễ phân scope backup/credential theo tenant hơn | Client chọn đúng DB, không giữ một credential toàn quyền mọi DB. |
| Cluster riêng | Giảm shared failure/resource contention trong một số trường hợp | Vẫn có IAM, CI/CD, KMS, network và admin plane dùng chung. |

## 9. DB privileges: thực thi least privilege ở tầng dữ liệu

Một service có thể cần đọc và cập nhật điểm; điều đó không có nghĩa credential phải có quyền `CREATE ROLE`, `DROP SCHEMA`, `TRUNCATE` mọi bảng hoặc truy xuất dữ liệu thanh toán.

### 9.1. Role grants theo chức năng

```sql
-- Ví dụ minh họa ý định; cần điều chỉnh schema/role thật.
GRANT USAGE ON SCHEMA learning TO grade_reader;
GRANT SELECT (id, tenant_id, student_id, score, status)
ON TABLE learning.grades TO grade_reader;

-- Một role ghi riêng có thể được giới hạn thao tác/cột:
GRANT USAGE ON SCHEMA learning TO grade_writer;
GRANT SELECT (id, tenant_id, status, version)
ON TABLE learning.grades TO grade_writer;
GRANT UPDATE (score, version)
ON TABLE learning.grades TO grade_writer;
```

**Cảnh báo:** SQL minh họa không bảo đảm policy hoàn chỉnh. Quyền `UPDATE` theo cột không tự bảo đảm actor được sửa **đúng hàng, đúng tenant, đúng trạng thái**; cần RLS/guard và kiểm tra workflow. Trong PostgreSQL, có thể còn các grants, sequence, triggers, function, ownership hoặc policy khác quyết định quyền hiệu lực.

### 9.2. Quyền cần theo đường nghiệp vụ thực

| Luồng | Yêu cầu | Quyền DB minh họa |
| --- | --- | --- |
| API xem điểm | Đọc điểm thuộc quyền actor | Read role + scoping + AuthZ ở API. |
| API sửa điểm nháp | Cập nhật khi trạng thái mở và có phân công | Write role giới hạn bảng/cột + conditional update. |
| Worker xuất báo cáo | Chỉ đọc dữ liệu theo job đúng scope | Read-only role riêng, không được update/publish. |
| Notification Worker | Đọc metadata tối thiểu để gửi email | View hoặc API giới hạn, thường không cần Grade DB trực tiếp. |
| Preview Worker | Chuyển đổi file do user tải | Không cần quyền Grade DB. |
| Schema migration | Thay cấu trúc DB | Role riêng, có phê duyệt và chỉ dùng trong pipeline kiểm soát. |
| Backup/recovery | Sao lưu và phục hồi | Role và quy trình khôi phục chuyên dụng, không cấp tùy tiện cho API. |

### 9.3. Stored procedure và `SECURITY DEFINER`

Một stored procedure có thể chạy với quyền của chủ sở hữu thay vì caller, tùy DB và cách định nghĩa. Điều này có ích để cung cấp một thao tác có kiểm soát, nhưng cũng là đường **leo thang quyền** nếu procedure chấp nhận tham số không đáng tin, dynamic SQL hoặc `search_path` nguy hiểm.

Cần review quyền `EXECUTE`, chủ sở hữu, phạm vi dữ liệu, validation, thời gian thực thi và audit. Không coi “đã chuyển logic vào stored procedure” là đã tự động giải quyết AuthZ.

## 10. Transaction và TOCTOU: điều kiện phải còn đúng lúc ghi

**Time of Check to Time of Use (TOCTOU)** xuất hiện khi một điều kiện được kiểm tra nhưng đổi trước lúc sử dụng. Với database, nguy cơ thường nằm ở những thao tác:

- Kiểm tra quyền cập nhật từ API rồi chờ người dùng một lúc mới ghi.
- Đọc `status=OPEN` nhưng một transaction khác vừa khóa kỳ chấm.
- Kiểm tra approval cho revision cũ, rồi worker thực thi payload mới.
- Chuyển owner/tenant song song với request đọc hoặc export.
- Retry lặp làm tạo side effect nhiều lần.

### 10.1. Sơ đồ race

```mermaid
sequenceDiagram
    participant T as Teacher
    participant API as Grade API
    participant DB as Database
    participant ADM as Admin

    T->>API: Update score, expected_version=7
    API->>DB: Read grade status OPEN, version 7
    DB-->>API: OPEN / 7
    ADM->>DB: Lock grade => CLOSED / 8
    API->>DB: Attempt update for version 7
    DB-->>API: Reject due to version/status guard
    API-->>T: Conflict / denied
```

Nếu API chỉ kiểm tra `OPEN` lúc người dùng mở trang, hoặc chỉ trước lần ghi nhưng không có cơ chế consistency thích hợp, một trạng thái có thể đổi trong khoảng trống đó.

### 10.2. Conditional write

```sql
-- Giả định đã kiểm tra actor và quyền cập nhật ở lớp nghiệp vụ.
UPDATE learning.grades
SET score = :new_score,
    version = version + 1
WHERE id = :grade_id
  AND tenant_id = :tenant_id
  AND status = 'OPEN'
  AND version = :expected_version;
```

Ứng dụng kiểm tra **số hàng được cập nhật**: nếu 0, không được mặc định coi đã ghi thành công; cần trả lỗi/đánh giá lại theo trạng thái. Điều kiện `tenant_id` phải đến từ identity đã xác minh, không từ client tự khai.

Giới hạn quan trọng: query có điều kiện trên hàng điểm chưa đảm bảo **quan hệ phân công hoặc policy ở DB/service khác** không đổi đồng thời. Với rủi ro cao, cần transaction isolation, khóa/version của các quan hệ liên quan, fencing token, snapshot/approval binding hoặc thiết kế nhất quán giữa hệ thống. Không thể bảo đảm nguyên tử trên nhiều service chỉ bằng một câu `UPDATE`.

### 10.3. Transaction phải phù hợp với trust model

- Kiểm tra quy tắc nghiệp vụ ở thời điểm có đủ ngữ cảnh và ràng buộc trạng thái được kiểm tra với dữ liệu sẽ ghi.
- Cân nhắc database isolation level, locking, optimistic concurrency và retry semantics theo tác vụ.
- Không tạo transaction kéo dài hàng phút không cần thiết hoặc giữ lock khi gọi mạng ra ngoài nếu tránh được.
- Với side effect ngoài DB, xác định điểm cam kết và cách xử lý retry/compensation.
- Khi lỗi transaction, rollback an toàn, không trả về thành công giả hoặc phát event đã được xem là committed.
- Log đủ thông tin cho điều tra nhưng không ghi payload riêng tư hay credential.

## 11. Đường bất đồng bộ: worker không được mượn quyền vô thời hạn của API

Một API tạo job lúc 09:00 có thể được phép, nhưng đến 10:00 quyền đã bị thu hồi hoặc tài nguyên đổi owner. **Job message** không tự mang một thẩm quyền vĩnh viễn.

```mermaid
flowchart LR
    USER["Teacher request"]
    API["Export API: authN/AuthZ"]
    JOB[("Job store: actor, action, tenant, scope, revision")]
    QUEUE[("Queue")]
    W["Export Worker: workload authN + job AuthZ"]
    DB[("Grade DB: read-only scoped role")]
    OUT[("Private export")]
    AUD[("Audit")]

    USER --> API --> JOB --> QUEUE --> W
    W -->|"Validate job + scope"| JOB
    W -->|"Scoped SELECT"| DB
    W --> OUT
    API -.-> AUD
    W -.-> AUD
```

Một thiết kế tốt xác định:

1. Ai được tạo job và dữ liệu nào được phép đưa vào job?
2. Message chứa tham chiếu `job_id` hay chứa toàn bộ payload nhạy cảm không cần thiết?
3. Worker xác thực identity của chính mình và giới hạn quyền DB ra sao?
4. Trước khi truy vấn, worker có đọc nguồn job đáng tin và kiểm tra tenant, action, revision, trạng thái, thời hạn hay không?
5. Khi job bị hủy, quyền bị thu hồi hoặc dữ liệu đổi phiên bản, làm gì với job đang chờ và đang chạy?
6. Có idempotency, xử lý message trùng và giới hạn retry để tránh query/side effect lặp không?
7. File export được lưu private, có quyền tải, hạn dùng và lifecycle phù hợp không?

**Không nhất thiết mọi job đang chạy phải bị hủy ngay khi quyền requester thay đổi**; có thể có workflow cho phép thực thi một snapshot đã được duyệt với hiệu lực độc lập. Nhưng phải nêu rõ semantics ủy quyền và không cho message tự khai `approved=true` làm bằng chứng duy nhất.

## 12. Cache, replicas, search và bản sao: database boundary không chỉ là primary

Nếu API không truy cập primary mà đọc qua Redis, CDN, read replica, search index hoặc data warehouse, những đường đó **cũng cần cùng security objective**.

### 12.1. Cache kết quả không được vượt quyền

Một anti-pattern:

```python
# Pseudocode CÓ LỖ HỔNG: cache không tính tenant/quyền.
def cached_grade(request, grade_id):
    key = f"grade:{grade_id}"
    value = cache.get(key)
    if value is not None:
        return value
    return query_and_cache_grade(grade_id)
```

User A từng được xem một grade không đồng nghĩa user B có quyền xem kết quả đã cache. Cần kiểm tra AuthZ đúng điểm trả dữ liệu, scoped cache key phù hợp, cache variants theo field-level permission hoặc tránh cache response cá nhân khi khó bảo đảm.

### 12.2. Read replica và độ trễ đồng bộ

Khi quyền hay trạng thái vừa thay đổi trên primary nhưng read replica còn dữ liệu cũ, một quyết định dựa trên replica có thể **không phản ánh trạng thái hiện hành**. Tùy mức rủi ro:

- Với thông tin không nhạy cảm hoặc dữ liệu công khai, có thể chấp nhận consistency trễ đã được mô tả.
- Với thu hồi quyền nhạy cảm hoặc thay trạng thái chặn hành động, cần nguồn/quy trình đánh giá có mức consistency phù hợp.
- Nếu dùng authorization cache hoặc replica, phải nêu **revocation lag** chấp nhận, cách invalidate/version và hành vi khi không bảo đảm.
- Không hứa thu hồi ngay lập tức nếu đường đọc chỉ dựa vào replica chậm mà không có cơ chế đối chiếu khác.

### 12.3. Backup, restore và search index

Dữ liệu được bảo vệ ở primary vẫn có thể bị lộ qua:

- Backup bucket có quyền đọc rộng hoặc bản export không có hạn.
- Snapshot production khôi phục vào staging với credential kém bảo vệ.
- Search index/query API bỏ tenant filter.
- Job archive, dead-letter queue, log và tracing lưu raw PII.
- Replica/reporting role có quyền mọi schema và được cấp cho quá nhiều người.

Một security review cần lập danh mục các bản sao, **ai có thể truy cập/giải mã/xóa**, retention, cách restore và audit. Đặc biệt, backup nên được bảo vệ khỏi quyền xóa của các service nghiệp vụ khi mục tiêu cần chống mất dữ liệu diện rộng.

## 13. Database admin, migration và control plane là một ranh giới riêng

Ứng dụng thường dùng DB để xử lý request; migration/ops có thể phải thay schema, grants hoặc dữ liệu trên phạm vi rộng. **Đây là hai mục đích và hai mức quyền khác nhau**, nên không đặt chung một credential mặc định.

### 13.1. Những thao tác cần quyền đặc biệt

- Thêm/sửa schema, index, policy và constraint.
- Đổi quyền DB role, owner hoặc cách thức xác thực.
- Bulk data correction, data backfill, reindex.
- Backup/restore, replica promotion, đổi encryption key.
- Xóa dữ liệu theo lifecycle hoặc xử lý sự cố.
- Vô hiệu hóa một guard trong tình huống khẩn cấp.

Tất cả có thể tác động đến **nhiều service/tenant cùng lúc**. Cần phân quyền hạt mịn, thời hạn quyền khi phù hợp, phê duyệt, audit, runbook và khả năng rollback/khôi phục.

### 13.2. Đừng cấp quyền migration cho runtime

Nếu `grade-api-prod` chạy cùng tài khoản có quyền `ALTER TABLE` và `DROP` toàn schema, một lỗi ở API có thể phá hoặc thay đổi ranh giới dữ liệu. Nên tách:

- **Runtime identity:** đọc/ghi đúng nghiệp vụ.
- **Migration identity:** thay schema trong phạm vi/thời điểm được phép.
- **Backup identity:** tác vụ sao lưu/khôi phục được ủy quyền.
- **Admin emergency identity:** quyền đặc biệt có điều kiện, audit và hậu kiểm.

Thay đổi schema có thể cần tương thích ngược để không làm các service cùng phiên bản bị lỗi; có thể dùng migration theo giai đoạn và rollout có kiểm chứng.

### 13.3. Shared control plane và separation of duties

Một CI/CD runner có quyền đổi IAM, database grants và KMS keys mọi môi trường là điểm có **blast radius rất lớn**. Việc chia DB thành nhiều instance không làm giảm rủi ro nếu runner đó có thể truy cập tất cả. Cần kiểm soát người đề xuất/phê duyệt/thực thi theo mức độ nhạy cảm và giữ đường break-glass riêng có điều kiện.

## 14. Lỗi kết nối, timeout và fail securely

Một database có thể không phản hồi, timeout, trả lỗi transaction, bị failover hoặc tạo kết quả partial. Ứng dụng phải phân biệt **không thể xác minh** với **được phép**.

| Tình huống | Hành vi an toàn | Hành vi rủi ro |
| --- | --- | --- |
| Không xác minh được user/tenant | Không trả dữ liệu riêng tư | Tin `tenant_id` client tự gửi. |
| Policy/entitlement store timeout | Không thực hiện thao tác nhạy cảm thiếu ALLOW hợp lệ | `allow_on_error` hoặc dùng cache ALLOW không giới hạn. |
| DB query quyền thất bại | Từ chối/đánh dấu không khả dụng tùy chức năng | Giả định “không tìm thấy quyền” là `ALLOW`. |
| Transaction ghi bị rollback | Trả kết quả thất bại, không báo ghi thành công | Publish event hoặc tạo file export rồi coi là committed. |
| Read replica lag sau thu hồi role | Dùng cơ chế consistency/hiệu lực đã cam kết | Dùng quyền cũ và hứa “thu hồi tức thì”. |
| DB connection pool hết quota | Giới hạn tải, timeout và báo lỗi có kiểm soát | Bỏ AuthZ/DB grants để giảm latency. |
| KMS/DB TLS lỗi | Dừng thao tác nhạy cảm khi không bảo vệ được khóa/kênh | Tắt TLS verification hoặc trả plaintext qua đường dự phòng. |
| Audit sink lỗi | Áp chính sách theo mức rủi ro và cơ chế ghi nhận bền vững nếu cần | Khẳng định đã audit trong khi không có bằng chứng. |

### 14.1. Retry và idempotency

Retry có thể giúp phục hồi sau lỗi tạm thời, nhưng cũng có nguy cơ **thực thi lặp** nếu client không biết transaction trước đã commit hay chưa. Với thao tác có side effect, cần idempotency key, điều kiện version, transaction/constraint và cơ chế đối soát phù hợp.

Không nên tự retry vô hạn một transaction bị lỗi logic hoặc deadlock; có giới hạn số lần, backoff và phát hiện retry storm. Nếu policy hoặc dữ liệu quyền thay đổi giữa hai lần retry, quyết định dùng ở lần sau cần còn hiệu lực.

### 14.2. Không lộ chi tiết DB qua thông báo lỗi

Lỗi trả cho client không nên chứa connection string, SQL text nhạy cảm, thông tin schema nội bộ, token hoặc row data của người khác. Log nội bộ vẫn cần thông tin chẩn đoán đủ dùng, nhưng phải bảo vệ và hạn chế dữ liệu cá nhân/secret.

**Không dùng thông báo lỗi chung làm biện pháp phân quyền**: dù client không nhìn thấy SQL, query và quyền vẫn phải được bảo vệ.

## 15. Khả dụng và giới hạn tài nguyên tại ranh giới DB

Một service nhiều tenant có thể có AuthZ đúng nhưng vẫn để một tenant hoặc worker **chiếm hết kết nối, lock, CPU, disk I/O** của DB dùng chung. Đó là tác động chéo boundary về khả dụng.

### 15.1. Những kiểm soát nên cân nhắc

| Nguồn rủi ro | Kiểm soát | Chỉ số |
| --- | --- | --- |
| Connection pool quá lớn hoặc bị leak | Pool limit và timeout theo service, kiểm tra trả connection | Active/idle/waiting connections, queue wait. |
| Query quá chậm | Index, query limit, statement timeout, phân trang | p95/p99 query latency, long-running queries. |
| Query/export kích thước lớn | Batch size, row limit, quota, job offload | Bytes/rows per request, export job backlog. |
| Một tenant gây nhiều tải | Rate/concurrency quota và fair scheduling theo scope | Error/latency theo tenant, throttling. |
| Lock contention | Transaction ngắn phù hợp, lock ordering, concurrency guard | Lock wait, deadlock count, p95 update. |
| Retry storm khi DB lỗi | Retry budget, backoff, circuit breaker có fail-secure semantics | Retry rate, in-flight requests, downstream saturation. |
| Data/backup storage đầy | Storage quota, lifecycle, giám sát và capacity planning | Free space, growth rate, restore readiness. |

### 15.2. Đừng biến circuit breaker thành bypass

Circuit breaker có thể tạm dừng gọi DB khi phụ thuộc đang lỗi. Với chức năng đọc dữ liệu **công khai** có thể có fallback phù hợp nếu dữ liệu vẫn công khai và đúng scope. Nhưng với thao tác phụ thuộc dữ liệu quyền hoặc trạng thái, **không thể thay lỗi DB bằng `ALLOW`** hoặc gửi một command khác không chịu kiểm tra.

### 15.3. Shared failure cần ghi nhận

Dù API và Export Worker có connection pool khác nhau, chúng có thể vẫn dùng chung một database cluster, KMS, DNS, network và control plane. Một deployment sai hoặc lỗi DB có thể ảnh hưởng cả hai. Cần nêu **hạn chế của sự cách ly** và kế hoạch phục hồi, không tuyên bố “hai pool = hai miền độc lập”.

## 16. Case study: Grade Service đa tenant và worker xuất báo cáo

### 16.1. Kiến trúc ban đầu

Nền tảng phục vụ Trường A và Trường B. `Grade Service` có API đọc/sửa điểm; `Report Worker` xuất CSV theo yêu cầu. Cả hai dùng `db_admin` của cùng database. Endpoint `GET /grades/{id}` đọc trực tiếp bằng ID, không xác minh tenant. API còn có đường nội bộ `/internal/grades/bulk-export` lấy `tenant_id` từ body và tin rằng “chỉ subnet private mới gọi”.

Một kết nối trong pool cũng lưu tenant context bằng session variable mà không reset đúng khi request hoàn tất. Khi job export đến queue, worker tin `approved=true` trong payload và không kiểm tra job record hay trạng thái hiện tại. Một DB read replica được dùng kiểm tra quyền chia sẻ nhưng có thể lag sau khi quyền bị thu hồi.

**Vấn đề ở nhiều lớp, không chỉ tại database:**

- BOLA/cross-tenant do thiếu resource authorization.
- Lạm dụng network locality thay cho authentication/authorization.
- Credential DB rộng khiến một service bị chiếm quyền đọc/sửa nhiều tenant.
- Connection reuse làm rò trạng thái request trước.
- Queue message dùng như bằng chứng quyền.
- Read replica lag làm quyết định phân quyền stale.
- Bulk export có thể tạo file chứa dữ liệu trái scope, kể cả khi API chính có check tốt.

### 16.2. Thiết kế có ranh giới rõ

```mermaid
flowchart TD
    U["Teacher / authenticated user"]
    API["Grade API: AuthN + object PEP"]
    REL["Enrollment / role / policy"]
    JOB[("Export Job Store")]
    Q[("Export Queue")]
    WORK["Export Worker: scoped DB identity"]
    POOL["DB pool: transaction context"]
    DB[("Grade DB: grants / RLS if applicable")]
    FILE[("Private Export Storage")]
    AUD[("Audit")]

    U --> API
    API --> REL
    API -->|"Authorized query"| POOL
    POOL --> DB
    API -->|"Create authorized job"| JOB
    JOB --> Q
    Q --> WORK
    WORK -->|"Validate job/state"| JOB
    WORK -->|"Scoped read"| DB
    WORK --> FILE
    API -.-> AUD
    WORK -.-> AUD
```

**Security objective áp dụng cho cả hai đường:**

> `OBJ-GRADE-READ`: Một user chỉ đọc được điểm thuộc lớp/tenant mà actor đang được cấp quyền, bất kể truy vấn đi qua API, cache, worker hoặc đường export. Tenant phải được xác minh từ identity/quan hệ đáng tin và các truy vấn có scope tương ứng.

> `OBJ-GRADE-EXPORT`: Mọi export dựa trên job record hợp lệ, có action/scope/tenant, revision và quyền được xác minh; chỉ worker được cấp quyền mới đọc dữ liệu trong scope; file đầu ra không public mặc định.

> `OBJ-GRADE-UPDATE`: Điểm chỉ được sửa khi actor có quyền chấm bài và trạng thái/version cho phép; DB update phải giữ điều kiện được kiểm tra tới điểm ghi.

### 16.3. Luồng đọc điểm tham khảo

```python
# Pseudocode tham khảo, không phải code production.
def get_grade(request, grade_id):
    actor = identity.verify(request)
    tenant = identity.verify_active_tenant(actor)

    grade = repository.get_scoped(
        grade_id=grade_id,
        tenant_id=tenant.id,
    )
    if grade is None:
        raise NotFound()

    decision = policy.authorize(
        subject=actor,
        action="grade:read",
        resource=grade,
        context={"tenant": tenant.id},
    )
    if decision != "ALLOW":
        raise Forbidden()

    return serializer.fields_allowed_for(actor, grade)
```

**Quyền DB của `grade_api_reader` chỉ cho phép các truy vấn cần thiết**; không cấp `DROP` hay quyền đọc mọi schema/secret. Nếu hệ thống dùng RLS với tenant context, cần thiết kế đúng security semantics và không coi nó là bảo đảm chống service bị chiếm khi có quyền đổi context tùy ý.

### 16.4. Luồng cập nhật điểm an toàn hơn

- Actor và quyền trên lớp/tenant được xác minh tại service.
- Domain kiểm tra trạng thái `OPEN`, revision, điều kiện phê duyệt nếu có.
- Ghi bằng transaction/conditional update tại database.
- Nếu điều kiện đổi hoặc policy không xác minh được, **không có write thành công**.
- Audit lưu actor, action, resource, quyết định và kết quả ở mức cần thiết; không ghi toàn bộ điểm, token hoặc secret.
- Export/worker/admin paths dùng quyền và state guard tương đương.

### 16.5. Điều cần nói rõ khi chốt kiến trúc

Có thể chọn **database chung + RLS + workload identities** hoặc database riêng theo tenant; không có đáp án duy nhất. Người review cần thấy:

1. Bằng chứng mỗi đường đều cưỡng chế tenant/action/resource.
2. Quyền thực tế của từng DB role và principal có thể cấp/sửa role.
3. Kiểm thử connection pool reuse và transaction failure.
4. Kế hoạch xử lý stale read, thu hồi quyền và consistency.
5. Phương án khôi phục, backup, audit và giới hạn blast radius.
6. Độ trễ/SLO và chi phí vận hành chấp nhận.

## 17. Kiểm thử boundary service–database

Bộ test nên gồm **người dùng có quyền, user thiếu quyền, service identity ít quyền, admin, trạng thái đổi và đường truy cập bất đồng bộ**. Test chỉ chụp HTTP response chưa đủ; cần kiểm tra dữ liệu cuối, event, output và audit.

### 17.1. Ma trận kiểm thử

| ID | Tình huống trong môi trường kiểm soát | Kết quả mong đợi |
| --- | --- | --- |
| `DBB-01` | Teacher thuộc lớp L đọc điểm của lớp mình | Trả trường được phép, audit theo chính sách. |
| `DBB-02` | User A biết chính xác `grade_id` của tenant B | Không lộ dữ liệu B; từ chối theo semantics 403/404. |
| `DBB-03` | Client A tự khai `tenant_id=B` trong body/query | Service không coi claim đó là bằng chứng quyền. |
| `DBB-04` | User chỉ có quyền đọc cố sửa điểm | API và/hoặc DB grants chặn, điểm không đổi. |
| `DBB-05` | Preview Worker dùng credential của mình gọi Grade DB | Không kết nối/không có quyền đọc/ghi theo thiết kế. |
| `DBB-06` | Report Worker thử cập nhật bảng điểm | Read-only DB role hoặc guard liên quan từ chối. |
| `DBB-07` | Input chứa ký tự đặc biệt và dữ liệu giống cú pháp SQL | Parameterized query giữ input là dữ liệu, không đổi cấu trúc query. |
| `DBB-08` | Tham số sort chứa tên cột không nằm allowlist | Bị từ chối, không ghép vào query. |
| `DBB-09` | Query thiếu tenant filter trong đường test có RLS phù hợp | Không đọc chéo tenant khi context và role được cấu hình đúng. |
| `DBB-10` | RLS/DB role được gán quyền owner/bypass không mong muốn | Test/review phát hiện trước production, không chấp nhận kết quả giả. |
| `DBB-11` | Connection xử lý A rồi B rồi A | Không rò tenant/role/search_path state; mỗi request đúng scope. |
| `DBB-12` | Transaction A gặp lỗi rồi connection được tái sử dụng | Rollback/reset đúng, B không dùng session state của A. |
| `DBB-13` | Tài nguyên chuyển owner/tenant sau khi client mở UI | Backend kiểm tra điều kiện hiện tại, không dựa UI cũ. |
| `DBB-14` | Kỳ chấm chuyển từ OPEN sang CLOSED trước khi ghi | Conditional write hoặc guard phù hợp ngăn sửa sau khóa. |
| `DBB-15` | Approval cho revision 2, executor nhận revision 3 | Không dùng approval cũ để ghi/export nội dung mới. |
| `DBB-16` | Job gửi `approved=true` nhưng Job Store không có phê duyệt | Worker không đọc/xuất dữ liệu nhạy cảm. |
| `DBB-17` | Queue gửi event trùng / worker retry | Không thực hiện side effect vượt thiết kế; có idempotency. |
| `DBB-18` | Service dùng cache chứa dữ liệu tenant A trả lời request B | B không nhận dữ liệu A dù cache hit. |
| `DBB-19` | Read replica trễ sau thu hồi quyền | Quyết định quyền tuân theo freshness/revocation objective đã đặt. |
| `DBB-20` | PDP/DB quyền timeout, thao tác nhạy cảm cần quyết định mới | Fail securely, không có `allow_on_error`. |
| `DBB-21` | TLS DB peer xác minh sai hoặc certificate hết hạn | Kết nối nhạy cảm không tự tắt xác minh hoặc fallback plaintext. |
| `DBB-22` | Migration runner thử dùng credential runtime để đổi schema | Bị DB grants từ chối; migration cần principal riêng. |
| `DBB-23` | Backup/analytics role thử đọc dữ liệu ngoài scope phê duyệt | Quyền dữ liệu và quy trình từ chối. |
| `DBB-24` | Một tenant tạo nhiều query/export khiến connection pool đầy | Quota/timeouts bảo vệ SLO của miền khác trong workload thử. |
| `DBB-25` | Request đọc dữ liệu riêng hợp lệ sau khi hệ thống hồi phục | Chức năng vẫn hoạt động đúng quyền, không bị chặn nhầm vô thời hạn. |
| `DBB-26` | DB trả lỗi chứa tên bảng/SQL/credential trong diagnostic | Client không nhận secret/nội dung nhạy cảm; log được bảo vệ. |

### 17.2. Một test tích hợp cho truy cập chéo tenant

```python
# Pseudocode test, cần điều chỉnh theo test harness của sản phẩm.
def test_grade_id_does_not_cross_tenant(app):
    owner = app.identity(user="teacher-A", tenant="A")
    outsider = app.identity(user="teacher-B", tenant="B")
    grade = app.fixtures.private_grade(owner=owner)

    ok = app.api.as_user(owner).get(f"/grades/{grade.id}")
    assert ok.status == 200

    denied = app.api.as_user(outsider).get(f"/grades/{grade.id}")
    assert denied.status in (403, 404)
    assert grade.private_content not in denied.body

    assert app.database.authoritative_grade(grade.id).tenant == "A"
    assert app.audit.has_no_unauthorized_success(outsider, grade.id)
```

Nếu bài test chỉ chạy từ UI, rất dễ bỏ qua đường REST, export hoặc worker. Dùng client trực tiếp trên môi trường thử, xác minh **quyền người dùng và DB role**, đồng thời chạy lại khi thêm endpoint mới.

### 17.3. Kiểm tra side effect và thông tin rò

Khi API trả `403` hoặc `409`, kiểm tra:

- Bản ghi DB, `version` và trạng thái trước/sau.
- Không có event bất hợp lệ trong queue/outbox.
- Không tạo report hoặc object storage chứa dữ liệu ngoài scope.
- Không có truy vấn KMS/decrypt trái quyền.
- Không lộ dữ liệu qua log, trace, error detail hoặc metrics label.
- Retry, worker chạy muộn và replica không đưa dữ liệu trái quyền ra ngoài.

Một response lỗi **không có nghĩa database chắc chắn chưa bị thay đổi** nếu thao tác ghi hoặc phát sự kiện xảy ra trước khi kiểm tra quyền.

## 18. Quy trình review ranh giới service–database trước khi triển khai

### Bước 1. Xác định tài sản và security objective

Ghi rõ dữ liệu nhạy cảm, tenant, chức năng quản trị, phạm vi backup, quyền sửa/xóa, trạng thái và hậu quả nếu service credential bị lộ hoặc policy sai.

### Bước 2. Vẽ DFD với mọi entry path

Bao gồm public API, admin/internal, cron, queue, worker, batch, ORM, DB pool, replicas, cache, search, analytics, backup, KMS và CI/CD. Nêu rõ caller, trust boundary và nơi dữ liệu được sao chép.

### Bước 3. Kiểm tra identity và nguồn tenant/role

Phân biệt end-user identity, workload identity và database role. Không tin header, ID hoặc role do client tự khai; xác định ai có quyền phát token, thay grant và chọn tenant context.

### Bước 4. Thiết kế query boundary

Parameterized values; allowlist cho SQL identifiers/order; validate input; không tùy tiện ghép raw SQL; bảo đảm domain object authorization và tenant scope ở các đường đọc/ghi/export.

### Bước 5. Áp ít đặc quyền ở DB và hạ tầng

Tách read/write/export/migration/backup roles; grants đủ nhiệm vụ; network và TLS peer validation; secret lifecycle; đánh giá RLS, owner và đường bypass trong DB.

### Bước 6. Xem xét transaction, cache và replication

Kiểm tra race/TOCTOU, isolation level, conditional update, state/revision binding, connection pool reset, decision cache TTL, stale replica và revocation requirement.

### Bước 7. Đánh giá đường side effect phụ

Worker/job, stored procedure, trigger, admin tool, report builder, direct DB access và migration cần cùng security objective hoặc quy trình ngoại lệ được kiểm soát; không được ẩn đường bypass dưới nhãn “nội bộ”.

### Bước 8. Định nghĩa thất bại an toàn và khả dụng

Timeout, retry, pool exhaustion, DB failover, PDP/KMS lỗi và audit unavailable phải có kết quả đã quy định. Phân loại chức năng công khai và nhạy cảm; không bỏ authorization để tăng availability.

### Bước 9. Viết test và đo kết quả

Test positive, negative, concurrency, failover, nhiều replica, credential revocation, query bất thường, leak qua cache/log/backup. Đo trạng thái cuối cùng và SLO, không chỉ HTTP status.

### Bước 10. Đánh giá rủi ro còn lại và giao vận hành

Ghi owner, chính sách grants, sơ đồ trust boundaries, cách rotate/revoke, thủ tục restore, cảnh báo drift, runbook và thời điểm review lại khi thêm tenant, bảng, worker hoặc quyền mới.

## 19. Những anti-pattern thường gặp

**“Database nằm trong VPC nên chỉ cần một mật khẩu chung.”** VPC giới hạn reachability nhưng không phân biệt role nghiệp vụ hoặc phạm vi tác động nếu service bị xâm nhập. Cần identity và quyền theo chức năng.

**“API đã check login nên truy vấn mọi ID đều an toàn.”** Login chỉ xác minh người gọi; quyền đối tượng, tenant và trạng thái vẫn cần kiểm tra.

**“Dùng ORM nên chắc chắn không có SQL injection.”** ORM hỗ trợ parameterization ở nhiều trường hợp, nhưng raw queries và dynamic identifiers vẫn có thể sai. SQL injection cũng khác BOLA.

**“Có RLS thì không cần business AuthZ.”** RLS thường không biết đầy đủ workflow approval, trạng thái nghiệp vụ hoặc các bản sao dữ liệu ngoài DB. RLS dựa trên tenant context do app tự đặt còn phụ thuộc niềm tin vào app/role.

**“Có `WHERE tenant_id` là đủ.”** Nếu tenant lấy từ body do người dùng tự gửi và không kiểm tra membership, đó vẫn là truy cập trái quyền.

**“Connection pool là hạ tầng thuần hiệu năng.”** Pool giữ state/transaction và có thể rò context giữa request. Nó thuộc security review khi có session-dependent authorization.

**“DB role admin giúp tránh lỗi permission.”** Quyền rộng làm tăng blast radius khi một service bị lộ credential hoặc query bị lạm dụng.

**“Chỉ cần check trước khi gửi query.”** Nếu trạng thái hoặc quyền đổi trước commit, có thể cần transaction/conditional write/version. Đừng bỏ qua TOCTOU.

**“Worker lấy message từ queue nội bộ nên được phép.”** Message cần nguồn, job, scope và trạng thái đáng tin; queue không thay identity/authorization.

**“Mã hóa DB xong là dữ liệu riêng tư đã an toàn.”** Service có quyền giải mã vẫn có thể trả plaintext sai user; cần AuthZ trên cả các bản sao.

**“Read replica không liên quan đến bảo mật.”** Replica lag có thể gây dùng quyền cũ; analytics và backup có thể là đường rò lớn.

**“Database lỗi thì trả cache cũ và cho phép để khỏi gián đoạn.”** Nếu cache thiếu scope/hết hiệu lực, fallback đó có thể cấp quyền ngoài policy. Cần fail securely theo từng chức năng.

## 20. Bài tập thực hành: kiểm tra boundary của hệ thống học tập

Một hệ thống có `Learning Gateway`, `Grade API`, `Grade DB`, `Report Worker`, `Read Replica`, `Redis Cache`, `Audit Pipeline` và `Migration Runner`. Dữ liệu thuộc hai tenant A và B. Thiết kế hiện tại:

1. Grade API và Report Worker dùng chung `db_admin`, có quyền đọc/sửa mọi bảng.
2. Query điểm dùng `WHERE tenant_id = :tenant_id`, nhưng `tenant_id` lấy trực tiếp từ request.
3. Redis lưu response theo `grade_id`, không kiểm tra lại quyền khi cache hit.
4. Connection pool giữ session variable `current_tenant` qua nhiều request.
5. `/internal/export` tin private IP và body `approved=true`.
6. Read Replica dùng để kiểm tra chia sẻ vừa bị thu hồi, không có giới hạn trễ hoặc đối chiếu nguồn.
7. Grade API mang credential schema migration trong container image.
8. Audit Pipeline lưu nguyên SQL query parameters gồm thông tin cá nhân.
9. Khi Policy Service timeout, API dùng `ALLOW` từ cache không giới hạn.
10. Report Worker có thể xóa cả backup bucket.

### Yêu cầu

1. Xác định tối thiểu **tám trust-boundary violations** hoặc giả định không được kiểm chứng; ghi miền nguồn, miền đích và hậu quả.
2. Viết ba security objectives: quyền riêng tư cross-tenant, toàn vẹn cập nhật điểm và phạm vi DB credential khi worker bị xâm nhập.
3. Thiết kế ranh giới **user identity → service policy → DB role/transaction** và phân biệt trách nhiệm mỗi lớp.
4. Đề xuất sơ đồ luồng export hợp lệ có job record, scope/tenant, worker identity và DB read role.
5. Nêu cách sửa Redis key/authorization, DB connection pool state, replica lag và lỗi PDP.
6. Viết ba negative tests, một failure test, một concurrency test, một credential revocation test và một positive test; kiểm tra cả side effect.
7. Chọn tối thiểu bốn metrics giúp chứng minh phương án mới an toàn và vận hành được.

### Gợi ý lời giải

| Vấn đề | Hành động phù hợp | Bằng chứng kiểm tra |
| --- | --- | --- |
| Shared `db_admin` | Tách DB roles read/write/export/migration/backup; grants tối thiểu | Preview/Report Worker không sửa schema hoặc điểm ngoài nhiệm vụ. |
| Tenant từ request | Xác minh actor/tenant từ identity và quan hệ; AuthZ trên resource | User A biết ID của B vẫn không đọc/sửa B. |
| Redis key thiếu scope | Kiểm tra quyền trước khi trả; key/variant có tenant/action/version hoặc không cache response riêng | Cache hit không trả dữ liệu tenant khác. |
| Connection state cũ | Transaction-scoped context, reset/rollback phù hợp | A→B→A cùng pool không rò dữ liệu. |
| Internal export tin IP/flag | Workload authN/AuthZ và job record được ủy quyền | Header/body giả không tạo export. |
| Replica lag | Freshness/revocation objective, dùng nguồn có consistency phù hợp | Sau thu hồi không vượt giới hạn đã cam kết. |
| Migration credential trong API | Identity và secret riêng, chỉ dùng lúc triển khai có kiểm soát | Runtime không đổi schema hoặc grants. |
| Raw SQL parameters trong log | Log tối thiểu; phân quyền telemetry và retention | Không có PII/secret không cần thiết trong trace. |
| PDP fail-open | `ERROR` không biến thành `ALLOW` | Timeout không tạo hành động ngoài quyền. |
| Worker xóa backup | Storage/IAM role tách biệt, backup protection | Worker không thể xóa backup. |

**Security objectives mẫu:**

- `OBJ-A`: User hoặc workload thuộc tenant A không thể đọc/sửa dữ liệu riêng của B qua API, cache, DB, export hay bản sao, dù biết ID hợp lệ.
- `OBJ-B`: Mọi lần cập nhật điểm phải có quyền theo subject/action/resource và điều kiện trạng thái/version còn hiệu lực ở điểm ghi.
- `OBJ-C`: Khi Report Worker bị chiếm quyền trong phạm vi identity của nó, principal không thể sửa điểm, đổi schema, đọc secret quản trị hoặc xóa backup.

**Bộ test tối thiểu:** user A yêu cầu grade B; worker thử dùng read-role để `UPDATE`; caller giả `approved=true` ở internal export; PDP timeout; kỳ chấm đóng giữa check và commit; revoke worker credential và thử request mới; user đúng quyền đọc điểm mình. Nên chạy bổ sung test cache hit, reuse connection và replica lag.

**Metrics:** số quyền DB quá rộng, tỷ lệ test cross-tenant đạt, lỗi/timeout DB/PDP, revocation lag, p95/p99 query và connection pool saturation, backup restore readiness. Các chỉ số phải được đo theo workload/tenant/đường truy cập phù hợp và không ghi dữ liệu cá nhân vào label.

## 21. Checklist review “Boundary giữa service và database”

- [ ] Tài sản, security objectives, chủ thể và tác động khi một service/DB credential bị lộ đã được ghi rõ.
- [ ] DFD bao phủ public API, internal RPC, queue/worker, direct DB, cache, replica, analytics, backup, migration và admin.
- [ ] Đã phân biệt end-user identity, workload identity và database role; không tin header hoặc body tự khai.
- [ ] Mỗi service/worker có DB permission tối thiểu; read/write/export/migration/backup không dùng superuser chung nếu không cần.
- [ ] Kênh kết nối được giới hạn network, xác minh DB peer/TLS đúng cấu hình và có vòng đời secret/credential.
- [ ] Query dùng parameterization cho giá trị, allowlist cho identifier động, validation cho kiểu/phạm vi và tránh raw SQL tùy tiện.
- [ ] API/domain có AuthZ theo subject, action, resource, tenant và trạng thái; một object ID hợp lệ không tự cấp quyền.
- [ ] Tenant context đến từ nguồn đáng tin; truy vấn/view/RLS/DB role được thử ở cả đường đọc và ghi.
- [ ] Nếu dùng RLS, đã hiểu owner/BYPASSRLS, nguồn biến tenant, hạn chế của app có thể đổi context và quyền stored procedure.
- [ ] Connection pool, transaction/session variables, search_path, role và rollback không rò giữa các request/tenant.
- [ ] Các cập nhật nhạy cảm có guard trạng thái/version tại điểm commit, xử lý TOCTOU và retry/idempotency.
- [ ] Cache, search, read replica, export, analytics và backup không cung cấp đường dữ liệu hoặc quyền cũ ngoài phạm vi.
- [ ] Queue/worker kiểm tra identity, job record, tenant, approval, revision và thời hạn trước khi đọc/ghi DB.
- [ ] Runtime không mang migration/admin credential; thay schema/quyền có review, SoD/audit và quy trình phục hồi.
- [ ] Lỗi PDP/DB/KMS/TLS không làm bỏ AuthZ, chuyển plaintext fallback hoặc ghi thành công giả.
- [ ] DB pool/quota, query timeout, retry budget và bulkhead được đo để hạn chế noisy neighbor và lỗi lan truyền.
- [ ] Audit/log/trace không chứa token, credential, SQL parameters nhạy cảm hoặc PII ngoài nhu cầu được kiểm soát.
- [ ] Có positive, negative, failure, concurrency và revocation tests trên mọi đường có side effect quan trọng.
- [ ] Kiểm tra dữ liệu và event cuối cùng, không chỉ HTTP status; có owner của từng policy/role và cảnh báo drift.
- [ ] Rủi ro còn lại của shared DB cluster, IdP, KMS, CI/CD và control plane được ghi nhận trước phát hành.

**Kết luận:** Boundary giữa service và database là nơi **danh tính ứng dụng, quyền nghiệp vụ và quyền hạ tầng gặp nhau**. Thiết kế đúng không chỉ dựa vào một subnet private, một JWT hay ORM; nó yêu cầu truy vấn được tạo an toàn, principal có đặc quyền tối thiểu, tenant và object được xác minh, state/transaction được ràng buộc đến điểm ghi, cùng sự bảo vệ cho cache, worker, replica và backup. Khi một lớp có lỗi hoặc một service bị chiếm, những ranh giới bổ sung phải giới hạn hậu quả và cho phép nhóm kiểm chứng được tính an toàn của kiến trúc trước triển khai.
