# Least common mechanism là gì?

## 1. Khái niệm: giảm cơ chế dùng chung không cần thiết

**Least common mechanism** là nguyên tắc thiết kế bảo mật khuyến khích **giảm đến mức hợp lý các cơ chế, trạng thái và tài nguyên dùng chung giữa những chủ thể hoặc miền bảo mật không cần chia sẻ chúng**. Khi nhiều người dùng, tenant hoặc service cùng phụ thuộc vào một cơ chế, cơ chế ấy có thể trở thành **đường truyền thông không mong muốn, điểm lan truyền lỗi, nơi nhầm lẫn quyền hoặc điểm bị xâm nhập có tác động rộng**.

Nguyên tắc này thường được giới thiệu trong bộ nguyên tắc thiết kế hệ thống bảo vệ của **Saltzer và Schroeder**. Tư tưởng cốt lõi là hạn chế phần cơ chế chung mà các người dùng cùng phụ thuộc: phần dùng chung càng rộng thì càng có thêm cơ hội để một hành động của chủ thể này ảnh hưởng, quan sát hoặc khai thác chủ thể khác. Ý tưởng ban đầu đặc biệt chú ý tới **những kênh trao đổi thông tin không chủ đích**, nhưng trong kiến trúc ngày nay nó còn giúp suy nghĩ về cache, hàng đợi, worker pool, credential, database, control plane và các phụ thuộc chung.

**Ví dụ:** nền tảng học tập phục vụ hai trường A và B. Nếu mọi request lấy bảng điểm đều đi qua một cache dùng khóa `grade_id` mà không phân biệt tenant, bản ghi được cache cho A có thể bị trả cho B khi ID trùng hoặc đường truy xuất sai. Nếu hai trường có các key cache được giới hạn theo phạm vi và API luôn kiểm tra quyền trên tài nguyên, khả năng rò dữ liệu qua cơ chế chung giảm đáng kể.

> **Nguyên tắc thực hành:** chỉ chia sẻ cơ chế khi có lý do rõ ràng; với những phần bắt buộc dùng chung, hãy giới hạn phạm vi dữ liệu, quyền truy cập, trạng thái, tài nguyên và hiệu ứng của từng chủ thể.

### 1.1. Mục tiêu của bài học

Sau bài này, người học có thể:

1. Giải thích vì sao dùng chung cơ chế có thể tạo kênh thông tin, nhầm lẫn phân quyền và bán kính ảnh hưởng lớn.
2. Phân biệt **least common mechanism**, **economy of mechanism**, **least privilege**, **compartmentalization**, **isolation** và **defense in depth**.
3. Nhận diện các điểm dùng chung quan trọng: cache, queue, DB connection, storage, token/khóa, service account, policy engine, log, worker pool và control plane.
4. Thiết kế ranh giới tin cậy và giới hạn tương tác giữa user, tenant hoặc workload mà vẫn giữ được tính hiệu quả của hạ tầng chung.
5. Viết mục tiêu an toàn, lập ma trận kiểm thử và đánh giá trade-off trước khi triển khai.

Đây là một phần của **secure design principles**: vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ, đồng thời giảm bề mặt tấn công và xác định trust boundary.

## 2. Điều gì khiến cơ chế chung trở thành rủi ro?

Một **cơ chế dùng chung** có thể là thành phần phần mềm, tài nguyên phần cứng, cấu hình hoặc trạng thái mà nhiều principal cùng đọc, ghi hoặc phụ thuộc. Bản thân việc dùng chung **không phải lỗ hổng**. Rủi ro nảy sinh khi các principal có mức tin cậy, quyền hoặc mục đích khác nhau nhưng lại tác động qua cơ chế đó mà không có ranh giới phù hợp.

Ba nhóm hậu quả dễ gặp:

- **Rò rỉ thông tin:** dữ liệu hoặc tín hiệu của A trở nên quan sát được từ B, trực tiếp qua cache/log hoặc gián tiếp qua thời gian đáp ứng, trạng thái tài nguyên, kích thước hàng đợi.
- **Ảnh hưởng toàn vẹn/quyền:** A làm thay đổi trạng thái chung khiến một thao tác của B được thực hiện với quyền sai, hoặc tác động lên tài nguyên ngoài phạm vi A.
- **Lan lỗi và suy giảm khả dụng:** một tenant làm đầy connection pool, một job lỗi giữ worker pool, một khóa chung cần thu hồi làm gián đoạn nhiều ứng dụng.

### 2.1. Phân biệt các loại kênh giao tiếp

| Loại kênh | Dấu hiệu | Ví dụ |
| --- | --- | --- |
| **Kênh được thiết kế và cho phép** | Có hợp đồng giao tiếp, quyền, dữ liệu và chủ sở hữu rõ ràng | API đọc tài liệu công khai hoặc hàng đợi sự kiện được ủy quyền. |
| **Kênh vượt kiểm soát trực tiếp** | Cùng cache, DB, file hoặc log trả dữ liệu giữa các miền không đúng quyền | B nhận response cache của A. |
| **Covert channel (kênh bí mật không chủ đích)** | Truyền hoặc suy ra thông tin qua trạng thái/tín hiệu vốn không dành làm kênh liên lạc | A thay đổi mức sử dụng tài nguyên, B quan sát thời gian phản hồi để suy ra tín hiệu. |
| **Side channel (kênh bên)** | Đối thủ quan sát đặc trưng thực thi để rút ra thông tin | Biến thiên timing/cache/memory access liên quan dữ liệu nhạy cảm trong một số mô hình đe dọa. |
| **Kênh gây ảnh hưởng khả dụng** | Một chủ thể chiếm hoặc làm hỏng tài nguyên dùng chung | Tenant A tạo nhiều job khiến job của B không được xử lý đúng SLO. |

**Covert channel** không đồng nghĩa mọi shared cache đều tạo một lỗ hổng khai thác được. Khả năng tấn công phụ thuộc mức chia sẻ, độ phân giải đo, threat model và kiểm soát sẵn có. Tuy nhiên nguyên tắc nhắc ta rằng **một cơ chế dù không trực tiếp trả dữ liệu vẫn có thể mang thông tin qua trạng thái và thời gian**.

### 2.2. Hai câu hỏi cần đặt trước khi chia sẻ

1. **Ai có thể điều khiển trạng thái chung?** Đọc, ghi, xóa, làm đầy, yêu cầu rotate khóa, sửa policy, tạo job, reset cache hoặc thay cấu hình.
2. **Ai có thể quan sát hoặc chịu hậu quả từ trạng thái đó?** Dữ liệu, kết quả phân quyền, lỗi, độ trễ, quota, log và tình trạng sẵn sàng.

Nếu hai nhóm bao gồm các principal **không nên ảnh hưởng lẫn nhau**, thiết kế phải tách hoặc bảo vệ cơ chế chung bằng kiểm soát có thể kiểm chứng.

## 3. Phân biệt least common mechanism với các nguyên tắc lân cận

Các nguyên tắc có phần giao nhau nhưng giải quyết những câu hỏi khác nhau.

| Nguyên tắc | Câu hỏi chủ đạo | Ví dụ quyết định |
| --- | --- | --- |
| **Least common mechanism** | Cơ chế/trạng thái nào đang bị nhiều principal chia sẻ không cần thiết? | Tách cache entry, credential và worker pool theo scope thích hợp; kiểm soát shared DB. |
| **Economy of mechanism** | Có thể làm cơ chế bảo mật nhỏ, đơn giản và dễ kiểm chứng hơn không? | Dùng một hợp đồng kiểm tra quyền rõ ràng, bỏ nhiều nhánh ngoại lệ phức tạp. |
| **Least privilege** | Principal cần ít quyền nhất nào để làm nhiệm vụ? | Notification Worker không có quyền sửa điểm hoặc dùng khóa ký chứng chỉ. |
| **Compartmentalization** | Nên chia hệ thống thành những miền ảnh hưởng nào? | Đặt dữ liệu tenant, xử lý file không tin cậy và admin control plane ở các vùng khác nhau. |
| **Isolation** | Điều gì cưỡng chế ranh giới giữa các miền đó? | IAM, network, DB grants, sandbox và quota ngăn quyền/ảnh hưởng vượt biên. |
| **Complete mediation** | Mỗi lần dùng tài nguyên có được kiểm tra quyền hiệu lực không? | API/export/worker đều tái kiểm tra action và resource. |
| **Defense in depth** | Nếu một kiểm soát thất bại, còn lớp độc lập nào? | API AuthZ, quyền DB, credential scope, audit và giám sát. |

### 3.1. Tưởng mâu thuẫn: dùng chung code có đơn giản hơn không?

**Economy of mechanism** có thể gợi ý dùng chung một thư viện kiểm tra quyền thay vì tự viết nhiều lần. **Least common mechanism** lại cảnh báo chia sẻ cơ chế. Không có mâu thuẫn bắt buộc:

- **Dùng chung định nghĩa và code đã review** có thể giúp chính sách nhất quán và giảm lỗi logic trùng lặp.
- **Dùng chung trạng thái, secret hoặc quyền thực thi** giữa nhiều tenant/principal có thể tạo rủi ro nếu không phân phạm vi.
- Một **policy engine chung** có thể phù hợp nếu có tenant scoping, workload authentication, phân quyền quản trị và cách ly lỗi; nguy cơ shared failure vẫn phải được ghi nhận.
- Sao chép toàn bộ logic policy thành nhiều bản không đồng bộ có thể làm tăng bypass, dù giảm một phụ thuộc runtime chung.

Do đó, mục tiêu không phải “mỗi người dùng có một codebase riêng”. Mục tiêu là **tối thiểu hóa những điểm mà các chủ thể có thể tác động lẫn nhau trái mục đích**, đồng thời giữ cơ chế bảo vệ nhất quán và dễ duy trì.

### 3.2. Ví dụ một câu cho từng nguyên tắc

Trong hệ thống phát hành chứng chỉ:

- Tách khóa ký khỏi khóa mã hóa dữ liệu tài liệu: **least common mechanism** theo mục đích.
- Chỉ Certificate Signer được phép dùng khóa ký: **least privilege**.
- Signer nằm ngoài vùng chạy PDF parser: **compartmentalization**.
- Worker không thể gọi KMS ký, kể cả khi bị chiếm: **isolation**.
- Chỉ ký nếu job và approval hợp lệ ở thời điểm thực hiện: **complete mediation**.
- Dùng API KMS chuẩn thay vì tự viết thuật toán ký: **economy of mechanism**.
- Kết hợp IAM, policy nghiệp vụ và audit: **defense in depth**.

## 4. Lập bản đồ cơ chế dùng chung trong một hệ thống

Để áp dụng nguyên tắc, hãy vẽ những thứ có nhiều principal cùng sử dụng, không chỉ các API hiển thị.

```mermaid
flowchart TB
    UA["Người dùng Tenant A"]
    UB["Người dùng Tenant B"]
    API["Learning API / AuthZ"]
    CACHE[("Shared cache")]
    DB[("Shared database")]
    Q[("Shared job queue")]
    W["Worker pool"]
    KMS["Shared KMS / secret manager"]
    LOG[("Shared telemetry")]
    IAM["Admin / deployment plane"]

    UA --> API
    UB --> API
    API --> CACHE
    API --> DB
    API --> Q
    Q --> W
    API --> KMS
    W --> KMS
    API -.-> LOG
    W -.-> LOG
    IAM --> API
    IAM --> KMS
```

Sơ đồ phản ánh một hạ tầng **có thể dùng chung hợp lệ**, không khẳng định đã có lỗi. Nhiệm vụ kiến trúc là tìm **ranh giới tin cậy và nơi quyền của A có thể vô tình lan tới B**.

### 4.1. Kiểm kê theo nhóm

| Cơ chế chung | Chủ thể cùng dùng | Rủi ro cần đánh giá | Câu hỏi cô lập |
| --- | --- | --- | --- |
| **Cache ứng dụng/CDN** | Nhiều user/tenant và endpoint | Cache poisoning, response nhầm tenant, thông tin qua timing | Key và cache policy có phân biệt identity, action, tài nguyên, trạng thái? |
| **Database/connection pool** | Nhiều request và worker | Tenant context bị rò giữa connection, quyền DB rộng | Tenant scope, RLS/session reset, grants và query guard thế nào? |
| **Queue và worker pool** | Job từ các tenant | Lộ payload, giả job, head-of-line blocking | ACL, job scope, partition/quota và reauthorization ra sao? |
| **Object storage** | File/backup/preview nhiều miền | Đọc chéo tenant, xóa bản sao, URL ký quá rộng | Bucket/prefix permission và KMS grants có đúng phạm vi? |
| **Khóa, secret, service identity** | Các service/tenant/môi trường | Một credential lộ ảnh hưởng diện rộng | Có tách khóa theo mục đích, giới hạn quyền sử dụng và vòng đời? |
| **Authorization/policy** | Nhiều ứng dụng | Policy lỗi chung, nhầm scope hoặc fail-open | Có tenant-aware policy, versioning và hành vi lỗi an toàn? |
| **Logging/analytics** | Log từ nhiều tenant/service | Dữ liệu A lộ cho người xem log B, secret trong trace | Quyền truy vấn, lọc field, retention và audit người xem? |
| **Network/compute** | Nhiều workload | Lateral movement, noisy neighbor, side channel tùy môi trường | Identity, egress, sandbox, quota và runtime isolation? |
| **Control plane/CI-CD** | Nhiều ứng dụng/môi trường | Một thay đổi có thể phá tất cả biên | Tách quyền deploy, SoD, canary, audit và break-glass? |

Hãy phân biệt **tài nguyên vật lý dùng chung** với **quyền và trạng thái logic**. Hai tenant có thể chạy chung một database nhưng dữ liệu và thao tác vẫn có ranh giới tốt nếu mọi đường đều thực thi đúng policy. Ngược lại, hai VM riêng mà cùng dùng một tài khoản admin có quyền vô hạn vẫn có điểm ảnh hưởng chung lớn.

## 5. Shared cache: ví dụ nổi bật về rò dữ liệu giữa người dùng

Cache là nơi phổ biến nhất để vi phạm nguyên tắc, vì nó được tạo ra có chủ đích để tái sử dụng dữ liệu. Nếu dữ liệu có quyền xem khác nhau, việc dùng lại phải được thiết kế cẩn thận.

### 5.1. Anti-pattern: khóa cache chỉ theo ID

```python
# Pseudocode CÓ LỖ HỔNG: không dùng trong sản phẩm.
def get_grade(actor, grade_id):
    cached = cache.get(f"grade:{grade_id}")
    if cached is not None:
        return cached          # Bỏ qua kiểm tra actor/tenant!

    grade = db.grades.get(grade_id)
    assert actor.is_logged_in()
    result = serialize(grade)
    cache.set(f"grade:{grade_id}", result, ttl=3600)
    return result
```

Có ít nhất ba vấn đề:

1. **Cache hit bỏ qua AuthZ** – chủ thể khác có thể nhận dữ liệu đã được cache.
2. **Cache key thiếu scope** – không biểu diễn tenant, action, đối tượng và biến thể phản hồi.
3. **Cache trả dữ liệu có quyền mà không đối chiếu** – nếu role/owner thay đổi, entry cũ vẫn có thể bị dùng.

Một ID khó đoán không giải quyết được lỗi: có thể xuất hiện ID qua link, email, log, URL hoặc dữ liệu được chia sẻ hợp lệ.

### 5.2. Pattern an toàn hơn: kiểm tra quyền ở mỗi đường phục vụ

```python
# Pseudocode mô tả ý định bảo mật; không phải code production.
def get_grade(actor_request, grade_id):
    actor = identity.verify(actor_request)
    if actor is None:
        raise Unauthorized()

    tenant_id = identity.verify_active_tenant(actor)
    grade = db.grades.find_scoped(
        grade_id=grade_id,
        tenant_id=tenant_id,
    )
    if grade is None:
        raise NotFound()

    if policy.can(actor, "grade:read", grade) is not True:
        raise Forbidden()

    # Cache metadata/dữ liệu có phạm vi rõ; quyền vẫn kiểm tra trước khi trả.
    raw = data_cache.get((tenant_id, grade.id, grade.version))
    if raw is None:
        raw = db.grades.get_private_payload(grade.id)
        data_cache.set((tenant_id, grade.id, grade.version), raw, ttl=120)

    return serializer.allowed_fields(actor, raw)
```

Trong ví dụ, cache dữ liệu không được dùng làm bằng chứng phân quyền. Cần có thiết kế riêng cho invalidation khi bản ghi đổi; dữ liệu đọc từ cache phải khớp với tài nguyên/version đã được kiểm chứng. Trường hợp dữ liệu đặc biệt nhạy cảm có thể không phù hợp với shared cache; cần đánh giá lưu trữ cache, encryption at rest và quyền của operator.

### 5.3. Cache quyết định authorization phải có điều kiện riêng

Không nên dùng một `ALLOW` của `actor-1` với tài liệu X để trả lời `ALLOW` cho actor khác hoặc tài liệu Y. Khi cache quyết định quyền, khóa và hiệu lực cần đại diện đầy đủ những thuộc tính ảnh hưởng kết quả.

```text
decision_key = (
    principal_id,
    tenant_id,
    action,
    resource_id,
    authz_resource_version,
    policy_version,
    relevant_context
)

validity = absolute_expiry + revocation/version conditions
only explicit ALLOW may proceed
```

**Không mặc nhiên tin `ALLOW` vô thời hạn.** Khi chủ thể bị thu hồi role, tài nguyên đổi owner, tenant chuyển hoặc policy cập nhật, cache phải hết hiệu lực theo bảo đảm thu hồi của hệ thống. Dùng TTL, versioning và invalidation có kiểm soát; cache miss hoặc policy error không được biến thành allow.

### 5.4. Cache ở HTTP/CDN và dữ liệu cá nhân

Một phản hồi cá nhân có thể bị cache nhầm bởi intermediary nếu dùng sai header hoặc cache key. Cần cấu hình phù hợp cho response riêng tư; xem xét `Cache-Control: private` hoặc `no-store` khi cần và bảo đảm CDN/proxy không bỏ qua semantics/khóa variant. Tuy nhiên header cache **không thay AuthZ** tại origin, và một cấu hình sai có thể làm dữ liệu nhạy cảm được lưu tại nhiều node.

**Kiểm thử quan trọng:** A yêu cầu dữ liệu riêng, tạo cache entry; B dùng cùng route/ID/hình thức request nhưng không có quyền. Phản hồi cho B phải không chứa dữ liệu A, dù cache hit tại API hay CDN.

## 6. Shared queue và worker: đừng chia sẻ quyền cùng với hạ tầng

Một queue chung có thể rất hiệu quả, nhưng không được hiểu rằng mọi message xuất hiện trong queue là hợp lệ hoặc mọi worker nhận message có quyền xử lý mọi dữ liệu.

### 6.1. Các đường chia sẻ nguy hiểm

- Nhiều tenant cùng publish vào topic nhưng không có producer ACL hoặc schema/tenant validation.
- Message tự khai `approved=true`, `tenant_id` hoặc `service_role`, worker tin ngay.
- Một worker identity có quyền đọc storage hoặc database của mọi tenant mà không kiểm tra job.
- Worker xử lý job dài làm **head-of-line blocking** hoặc hết connection pool của tác vụ khác.
- Message bị lặp, đến trễ hoặc đảo thứ tự nhưng executor vẫn dùng approval cũ và tạo side effect mới.
- Dead-letter queue hoặc log chứa payload nhạy cảm và được chia sẻ cho nhiều nhóm không liên quan.

### 6.2. Tách quyền của worker khỏi quyền của người yêu cầu

```mermaid
sequenceDiagram
    participant U as User Tenant A
    participant API as API/Policy
    participant DB as Job Store
    participant Q as Queue
    participant W as Worker
    participant S as Scoped Storage

    U->>API: Yêu cầu tạo preview
    API->>API: Kiểm tra quyền trên tài liệu
    API->>DB: Tạo job có tenant, file, version, hạn
    API->>Q: Gửi job_id
    Q->>W: job_id
    W->>DB: Xác minh job và quyền workload
    DB-->>W: Job có hiệu lực / không hợp lệ
    W->>S: Chỉ đọc/ghi file trong scope của job
    W->>DB: Lưu kết quả và audit
```

Ở đây có **hai câu hỏi phân quyền**:

1. Người dùng A có quyền tạo job trên tài liệu này không?
2. Worker W có quyền thực thi **job cụ thể đã được cho phép**, tại thời điểm thực thi, với phạm vi tài nguyên đúng không?

Nếu chỉ kiểm tra (1), một worker hoặc publisher bị chiếm có thể tự tạo message mới. Nếu chỉ kiểm tra (2) bằng role `worker-admin` quá rộng, thao tác thực thi có thể bỏ qua quyền nghiệp vụ của người dùng.

### 6.3. Các mô hình chia queue theo mức rủi ro

| Mô hình | Khi nào có thể phù hợp | Hạn chế cần kiểm soát |
| --- | --- | --- |
| **Một queue chung, job scoped** | Nhiều job tương tự, rủi ro chấp nhận được, chi phí nhỏ | Producer/consumer ACL, quyền dữ liệu, fairness, quotas, DLQ và kiểm chứng job. |
| **Queue theo loại công việc** | Phân biệt PDF conversion, công bố điểm, gửi email | Vẫn cần scope tenant và IAM; không để worker email đọc job nhạy cảm khác. |
| **Pool/queue theo nhóm tenant hoặc mức nhạy cảm** | Tenant có yêu cầu cách ly/khả dụng khác biệt | Nhiều thành phần vận hành; cần tránh credential toàn quyền và control plane chung quá rộng. |
| **Worker riêng cho dữ liệu không tin cậy** | Input có thể khai thác parser hoặc thực thi code người dùng | Cần sandbox, egress hạn chế, giới hạn CPU/RAM, quyền file/KMS theo nhiệm vụ. |

**Không nhất thiết mỗi tenant phải có một queue riêng.** Đôi khi phân vùng logic + quota + kiểm tra job đầy đủ đủ đáp ứng threat model; với khách hàng rủi ro cao có thể cần isolation mạnh hơn. Chọn biên theo hậu quả, không theo sở thích công nghệ.

## 7. Shared database, connection pool và tenant context

Shared DB giúp giảm vận hành nhưng có nhiều **trạng thái chung**: session variables, transaction context, connection pool, temporary tables, stored procedure và quyền quản trị.

### 7.1. Lỗi tenant context đi theo connection

Giả sử service dùng PostgreSQL với row-level security (RLS) dựa vào tenant context. Nếu backend set tenant A ở connection và trả connection về pool mà **không xóa/giới hạn phạm vi context đúng transaction**, request tenant B có thể thừa hưởng state của A hoặc truy vấn sai scope.

Cách thiết kế cần chứng minh:

- Tenant được xác minh từ identity/quan hệ đáng tin, **không lấy nguyên từ body/header client**.
- Khi dùng RLS hay session context, đặt và dọn context theo transaction hoặc cơ chế phù hợp với DB/driver/pool.
- Ứng dụng không dùng DB role có khả năng bỏ qua RLS không cần thiết; DB owner/superuser có semantics riêng cần kiểm soát.
- Có test nhiều request tenant A/B liên tiếp trên **cùng connection tái sử dụng**.
- Job, reporting, admin và migration dùng quyền riêng, không phá tenant scope.
- Các bản sao cache, search index, backup và analytics cũng có quyền giới hạn.

### 7.2. Mẫu không nên làm

```python
# Pseudocode CÓ LỖ HỔNG: mô tả lỗi logical tenant selection.
def grade_export(request):
    tenant_id = request.json()["tenant_id"]
    conn = global_db_pool.acquire()
    # Lấy tenant trực tiếp từ request và giả định context đã đúng.
    return conn.query("SELECT * FROM grades WHERE tenant_id = ?", tenant_id)
```

Đưa điều kiện `WHERE tenant_id = ?` **không tự chứng minh tenant đó thuộc người gọi**, nhất là khi actor được tự chọn `tenant_id`. Cần xác minh quan hệ actor–tenant, quyền export và trạng thái dữ liệu. Sự nguy hiểm của cơ chế chung thể hiện khi API dùng một DB credential có quyền đọc mọi tenant và không có hàng rào bổ sung.

### 7.3. Hướng xử lý

| Cấp | Kiểm soát | Bằng chứng cần |
| --- | --- | --- |
| **API** | Xác minh principal, tenant membership, action và resource | Người dùng A biết ID của B vẫn không export B. |
| **Database** | Scoped query, RLS/role/view phù hợp, không cấp role bypass không cần | Query trực tiếp qua principal/service ít quyền không vượt scope. |
| **Connection pool** | Tenant context nhất quán, không rò state giữa request | Luân phiên A/B cùng pool không trả sai dữ liệu. |
| **Ops/reporting** | Quyền đặc biệt có approval/audit và giới hạn nhiệm vụ | Worker thường không có quyền chạy export global. |
| **Backup/analytics** | Phân quyền dữ liệu nhạy cảm và quy trình restore | Người có quyền xem log hoặc backup không đọc được dữ liệu không liên quan. |

Việc dùng database riêng mỗi tenant có thể giảm một số đường cross-tenant nhưng tăng chi phí vận hành; nếu một superuser hoặc CI/CD giữ quyền tất cả DB, shared privileged mechanism vẫn tồn tại.

## 8. Shared credentials và khóa: một secret không nên mở mọi cánh cửa

Một credential chung giữa nhiều service có vẻ “đỡ phải quản lý”, nhưng làm tăng đáng kể **blast radius** khi credential bị lộ.

### 8.1. Ví dụ anti-pattern

Nền tảng có `Certificate Signer`, `Document Preview Worker` và `Notification Worker`. Cả ba dùng biến môi trường `PLATFORM_SECRET` để:

- Ký chứng chỉ.
- Giải mã tệp tài liệu.
- Xác thực gửi email.
- Truy cập API quản trị.

Khi Preview Worker bị khai thác qua tệp PDF độc hại, một secret bị lộ có thể mở **nhiều mục đích khác nhau**. Đây là dấu hiệu điển hình của shared mechanism không phù hợp giữa các miền.

### 8.2. Tách theo mục đích và quyền sử dụng

- Ký chứng chỉ dùng key riêng, chỉ `certificate-signer` có quyền ký.
- Giải mã tài liệu dùng quyền KMS/envelope encryption phù hợp tập dữ liệu; Preview Worker chỉ nhận khả năng đọc đúng tài liệu/job được ủy quyền.
- Gửi email dùng credential riêng có scope gửi, không có quyền IAM hay KMS.
- Mỗi môi trường có credential riêng, không lấy khóa production dùng ở staging.
- Quyền rotation, disable, delete key thuộc vai trò quản trị riêng và có review/audit.
- Secret không nằm trong source, frontend/mobile, container image hoặc log.

Một khóa riêng cho từng tenant **không tự bảo vệ dữ liệu** nếu cùng một service account có thể `decrypt` tất cả khóa và trả plaintext trái quyền. Cần xét **quyền của người dùng khóa**, không chỉ số lượng khóa.

### 8.3. Chi phí và giới hạn

Tách quá nhiều key/credential không có tự động hóa có thể gây cấu hình sai hoặc khó rotation. Chọn mức tách theo **mục đích, tài sản, tenant/nhóm rủi ro, môi trường và yêu cầu phục hồi**. Quản lý vòng đời phải là một phần của thiết kế, không chỉ tạo thêm nhiều secret.

## 9. Shared identity, policy service và control plane

Một identity provider (IdP), policy engine (PDP) hoặc hệ thống CI/CD dùng chung đôi khi là lựa chọn hợp lý vì giúp nhất quán và vận hành tập trung. Tuy nhiên các thành phần này có thể trở thành **common-mode failure**: một lỗi hoặc thay đổi sai ảnh hưởng nhiều miền cùng lúc.

### 9.1. Phân biệt shared policy với shared authority

**Shared policy logic:** nhiều service cùng dùng định nghĩa permission, schema và kiểm tra đã được review. Điều này có thể giảm lỗi không nhất quán.

**Shared authority:** một service/account có thể thay policy, phát token, cấp `admin` hoặc giải mã dữ liệu của nhiều tenant. Điều này cần kiểm soát mạnh hơn, vì nếu authority bị chiếm quyền, các miền phụ thuộc bị ảnh hưởng rộng.

| Thành phần | Lợi ích dùng chung | Rủi ro | Kiểm soát cần cân nhắc |
| --- | --- | --- | --- |
| **IdP** | Đồng bộ danh tính, phiên và quy trình xác thực | Token/role sai, lỗi chung, lộ khóa ký | Scope/audience, tenant separation, key management, monitoring và kế hoạch phục hồi. |
| **PDP/policy library** | Quy tắc nhất quán và dễ review | Lỗi logic hoặc cache stale lan tới nhiều ứng dụng | Versioning, kiểm thử policy theo tenant, canary, fail securely. |
| **Admin console** | Có nơi quản trị rõ | Một tài khoản có thể thay quyền diện rộng | Role hạt mịn, MFA phù hợp, JIT, SoD, audit và break-glass. |
| **CI/CD** | Pipeline chuẩn hóa và kiểm soát chất lượng | Runner có quyền mọi môi trường/secret | Identity theo pipeline, permissions theo service, phê duyệt và artifact integrity. |
| **KMS/secret manager** | Quản lý vòng đời bí mật tập trung | Grants quá rộng, lỗi hoặc thu hồi ảnh hưởng rộng | Phân quyền theo key/workload, lifecycle, giám sát và dự phòng theo nhu cầu. |

**Không nên nhân bản IdP hoặc PDP vô điều kiện để tránh mọi thứ dùng chung.** Việc nhân bản có thể tạo thêm lỗi, chênh lệch chính sách và chi phí cao. Quyết định đúng là đánh giá mức phụ thuộc chung, bảo đảm phạm vi quyền và **hành vi của các miền khác khi một thành phần gặp sự cố**.

### 9.2. Tách quyền thay đổi ranh giới

Một người có thể cấu hình IAM, networking, policy, database và KMS của mọi tenant sẽ có quyền thay đổi phần lớn ranh giới bảo mật. Cần dùng **least privilege** và **separation of duties** cho thay đổi nhạy cảm:

- Người đề xuất không tự động là người phê duyệt.
- Deploy automation không có quyền tự cấp IAM toàn cục.
- Kênh khẩn cấp có scope, lý do, thời hạn và đối soát.
- Thay policy có review, test, rollback và audit đầy đủ.
- Quyền hỗ trợ không đồng nghĩa quyền xem mọi dữ liệu người học.

## 10. Shared telemetry, analytics và log: kênh thông tin bị đánh giá thấp

Các hệ thống quan sát và phân tích thường nhận dữ liệu **từ nhiều nguồn**. Khi truy cập dễ hơn data plane, chúng có thể vô tình trở thành đường lộ dữ liệu vượt miền.

Các rủi ro:

1. Log chứa token, URL được ký, email, điểm số hoặc payload tài liệu nhạy cảm.
2. Trace mang SQL parameters hay response body của tenant khác.
3. Dashboard có filter tenant ở UI nhưng query backend không kiểm tra quyền.
4. Dead-letter queue và event archive giữ payload lâu hơn mục đích ban đầu.
5. Analytics/ETL sao chép dữ liệu production sang môi trường thử với quyền rộng.
6. Search index bị cấu hình công khai hoặc không áp tenant scope.
7. Một lỗi retention/cleanup ảnh hưởng dữ liệu của nhiều miền.

### 10.1. Những kiểm soát thiết yếu

- **Giảm dữ liệu thu thập:** chỉ log trường cần vận hành/điều tra, không log password/secret/token.
- **Phân quyền truy vấn:** log của tenant A không được cho người vận hành tenant B xem tự do; phân quyền theo chức năng.
- **Tách môi trường và phạm vi lưu trữ** khi rủi ro yêu cầu.
- **Giới hạn retention, export và backup**; tránh tạo các bản sao không có chủ sở hữu.
- **Gắn correlation ID mà không đưa secret vào ID**.
- **Audit thao tác đọc/xuất dữ liệu nhạy cảm**, kể cả qua hệ thống quan sát.
- **Kiểm thử truy cập cross-tenant** trên dashboard, query API và kho lưu log.

Với shared analytics cho báo cáo tổng hợp, có thể dùng dữ liệu đã được giảm nhận diện và kiểm tra ngưỡng công bố theo threat model. Nhưng “đã tổng hợp” không bảo đảm ẩn danh trong mọi hoàn cảnh; các tập nhỏ hoặc dữ liệu phụ trợ có thể làm phát sinh rủi ro suy luận.

## 11. Tài nguyên chung và kênh bên: timing, contention, noisy neighbor

Nhiều tenant có thể dùng chung CPU cache, memory bandwidth, database locks, connection pools, storage I/O hoặc queue. Việc A hoạt động có thể làm **thời gian xử lý của B thay đổi**.

Trong mô hình threat nhất định, biến thiên thời gian hoặc trạng thái cache có thể tạo **side channel**; trong mô hình thường gặp hơn, tải nặng tạo **noisy neighbor** làm dịch vụ khác chậm hoặc lỗi. Hai nhóm rủi ro có yêu cầu giảm thiểu khác nhau.

### 11.1. Không đánh đồng mọi shared CPU với một lỗ hổng cụ thể

Những kênh vi kiến trúc phụ thuộc phần cứng, hypervisor, hệ điều hành, trình lập lịch, kỹ thuật tấn công và khả năng đo. Không nên khẳng định chỉ cần hai container chạy cùng host thì chắc chắn đọc được secret của nhau. Tuy nhiên khi xử lý **code không đáng tin hoặc dữ liệu rất nhạy cảm** trong môi trường đa tenant, cần đánh giá isolation của runtime và những lớp dùng chung theo threat model.

Biện pháp có thể cần gồm vá lỗi nền tảng, sandbox mạnh hơn, nhóm máy riêng cho workload nhạy cảm, giới hạn co-location, cơ chế của provider và kiểm thử phù hợp. Chọn biện pháp dựa trên khả năng tấn công và hậu quả, không theo khẩu hiệu “tách hết”.

### 11.2. Cô lập khả dụng bằng bulkhead và quota

| Nguồn gây ảnh hưởng | Kiểm soát có thể dùng | Điều cần đo |
| --- | --- | --- |
| **API nhiều tenant** | Rate/concurrency limit theo tenant/principal, retry budget | p95/p99 theo tenant, số request bị throttle và tỷ lệ lỗi. |
| **Queue xử lý video/PDF** | Pool theo loại việc, quota job, priority/fair scheduling | Backlog, queue age, tác động tới job khác. |
| **Database chung** | Pool quota, query timeout, giới hạn tài nguyên và tối ưu truy vấn | Connection exhaustion, lock contention, latency chéo tenant. |
| **Storage I/O** | Quota, giới hạn size/file, request budget, lifecycle | Tài nguyên còn cho tenant khác và chi phí. |
| **Dependency IdP/PDP/KMS** | Deadline, capacity, retry có giới hạn, dự phòng | Lỗi dây chuyền và hành vi fail securely. |

**Bulkhead** nghĩa là tạo những nhóm năng lực/giới hạn độc lập để một nhóm không chiếm toàn bộ. Điều này hỗ trợ least common mechanism ở góc độ **trạng thái/tài nguyên sử dụng chung**, dù vẫn có thể dùng cùng cluster vật lý.

### 11.3. Lỗi an toàn khi phụ thuộc chung bị sự cố

Nếu PDP không phản hồi, không chuyển sang `ALLOW` cho mọi request để giữ availability. Hãy xác định chức năng nào có thể dùng **quyết định còn hiệu lực trong giới hạn đã được chấp thuận**, chức năng nào phải tạm từ chối và chức năng nào không phụ thuộc PDP. Cần có telemetry và runbook để xử lý thay vì mở rộng quyền bằng một nút `skip_auth`.

## 12. Khi nào nên tách cơ chế, khi nào nên chia sẻ có kiểm soát?

Không có quy tắc “tài nguyên càng ít dùng chung càng an toàn” áp dụng vô điều kiện. Tách quá nhiều thành phần có thể tăng lỗi cấu hình, số secret, patch burden, độ phức tạp và chi phí. Hãy đặt câu hỏi **rủi ro lan truyền có đáng để tách không**, và có cơ chế logic đủ mạnh trên hạ tầng chung hay không.

### 12.1. Bảng quyết định sơ bộ

| Tình huống | Lựa chọn tham khảo | Điều kiện quan trọng |
| --- | --- | --- |
| Nội dung công khai phục vụ nhiều tenant | CDN/cache chung có thể hợp lý | Chỉ cache dữ liệu thực sự công khai, kiểm soát cập nhật và nguồn. |
| Hồ sơ/điểm riêng tư nhiều tenant | Hạ tầng chung với cache/data scoping nghiêm ngặt; tách vật lý khi rủi ro yêu cầu | AuthZ mỗi đường, tenant context, không shared response sai phạm vi. |
| Worker xử lý file không tin cậy | Tách pool/identity, sandbox và egress; có thể cần runtime mạnh hơn | Không được cấp key/DB/admin không liên quan. |
| Key ký chứng chỉ và key mã hóa tài liệu | Tách theo mục đích và workload | IAM/KMS grants, vòng đời, revoke và audit. |
| Kiểm tra permission giống nhau ở nhiều service | Dùng chung contract/library hoặc PDP phù hợp | Có PEP ở mỗi nơi, tenant-aware policy, bảo vệ shared availability. |
| Batch export liên tenant phục vụ vận hành | Dùng quyền chuyên biệt, job phê duyệt, audit; không tự coi là admin thường trực | SoD, scope, chính sách dữ liệu và khả năng thu hồi. |
| Một tenant có SLA cách ly tài nguyên riêng | Có thể dùng queue/pool/database/cluster riêng | Xác minh các phụ thuộc và control plane vẫn dùng chung. |
| Logging/analytics đa tenant | Dùng chung pipeline nhưng phân quyền và lọc dữ liệu | Không có token/payload lộ, quyền export và truy vấn đúng miền. |

### 12.2. Một checklist quyết định theo năm tiêu chí

1. **Rủi ro:** Nếu một cơ chế bị chiếm quyền, tài sản/tenant nào bị ảnh hưởng?
2. **Kênh thông tin:** A có thể quan sát dữ liệu hoặc tín hiệu liên quan B không?
3. **Phạm vi quyền:** Các caller dùng chung credential, key, role hoặc trạng thái AuthZ nào?
4. **Khả dụng:** Một bên có thể làm bên khác mất SLO do tranh chấp tài nguyên không?
5. **Chi phí và vận hành:** Tách ra có tạo thêm lỗi cấu hình, phức tạp, latency hoặc khó khôi phục không?

Kết luận phải diễn đạt dưới dạng **quyết định kiến trúc có giả định, rủi ro còn lại và test xác nhận**, không chỉ “chọn microservice/multi-cluster là tốt”.

## 13. Case study: hệ thống học tập nhiều tenant và cơ chế dùng chung

Giả sử nền tảng có **Tenant A (trường phổ thông)** và **Tenant B (đơn vị đào tạo doanh nghiệp)** cùng dùng một cluster. Các chức năng gồm xem bài nộp, quản lý điểm, tạo preview PDF, phát hành chứng chỉ và xuất báo cáo.

### 13.1. Kiến trúc ban đầu

- `Learning API` dùng **một Redis cache** với key theo `document_id`, có cache nguyên response cá nhân.
- `Export Worker` và `Preview Worker` dùng chung **một service account** có quyền đọc mọi bucket và mọi bảng điểm.
- Cả hai tenant dùng chung queue; không có giới hạn lượng job hoặc fairness.
- `Certificate Signer` và `Preview Worker` được mount chung một signing key.
- `Report API` đọc từ shared DB bằng role `db_admin`, tenant scope lấy từ body.
- Mọi trace/log đổ về dashboard cho đội hỗ trợ, không phân quyền theo tenant.
- `CI/CD Runner` có thể đổi IAM/KMS và deploy mọi dịch vụ không cần review riêng.

Trong kiến trúc này, phần dùng chung không chỉ là **máy chủ hay code** mà còn có **quyền, trạng thái, bí mật và đường tác động**. Một lỗi ở worker hoặc API có thể vượt miền và ảnh hưởng cả A/B.

### 13.2. Security objectives có thể kiểm chứng

> **OBJ-LCM-01 – Tránh rò dữ liệu qua shared state:** Một actor của tenant A không thể nhận dữ liệu riêng của tenant B qua API, cache, search, report, log hoặc batch, kể cả khi biết ID tài nguyên của B và có thể tạo cache entry trùng.

> **OBJ-LCM-02 – Giới hạn quyền worker:** Nếu Preview Worker bị xâm nhập trong phạm vi workload identity của nó, actor không được đọc/sửa Grade DB, sử dụng signing key hoặc xóa backup; chỉ được làm các thao tác cần cho preview job đã được ủy quyền.

> **OBJ-LCM-03 – Cô lập tài nguyên:** Khi tenant A tạo backlog PDF lớn theo kịch bản tải đã xác định, các thao tác xem điểm hợp lệ của tenant B vẫn đạt SLO được chấp thuận hoặc có mức suy giảm được công bố rõ.

> **OBJ-LCM-04 – Quản trị có kiểm soát:** Không một workload nghiệp vụ hoặc tài khoản vận hành thường trực nào có thể tự sửa mọi IAM/KMS/policy của các miền mà không qua quyền và quy trình quản trị phù hợp.

### 13.3. Thiết kế cải tiến theo từng vùng

```mermaid
flowchart TB
    A["Users Tenant A"]
    B["Users Tenant B"]
    API["Learning API / object AuthZ"]
    DB[("Tenant-scoped Grade DB")]
    CACHE[("Private, scoped cache")]
    JOB[("Authorized job records")]
    Q[("Preview queue + quota")]
    W["Scoped Preview Worker"]
    FILE[("Tenant-scoped file store")]
    SIGN["Certificate Signer"]
    KEY["Signing key: Signer only"]
    AUDIT[("Access-controlled audit")]

    A --> API
    B --> API
    API --> DB
    API --> CACHE
    API --> JOB
    JOB --> Q
    Q --> W
    W --> FILE
    API --> SIGN
    SIGN --> KEY
    API -.-> AUDIT
    W -.-> AUDIT
```

**Thiết kế mới không nhất thiết có Redis/DB riêng cho từng tenant.** Điểm bắt buộc là:
- Mọi lần dùng dữ liệu riêng tư có kiểm tra quyền; cache không trả phản hồi trái phạm vi.
- Worker identity và KMS grants tách đúng công việc, không dùng credential `admin` chung.
- Job có record/scope/tenant/action được xác minh, queue chỉ vận chuyển tham chiếu cần thiết.
- Quota và pool theo loại việc/tenant ở nơi cần đáp ứng SLO.
- Audit và analytics có quyền đọc theo trách nhiệm, không ghi secret.
- Control plane có cơ chế thay đổi/thu hồi được kiểm soát.

### 13.4. So sánh trước và sau

| Rủi ro | Trước | Sau (mục tiêu) |
| --- | --- | --- |
| Cache dữ liệu cá nhân | Response chung chỉ theo ID | AuthZ trước phục vụ và cache theo scope/version hoặc không cache response riêng. |
| Quyền workload | Preview/Export dùng chung account | Mỗi workload identity riêng, action/resource grants giới hạn. |
| Khóa ký | Worker xử lý file có thể dùng signing key | Chỉ Signer có quyền ký, không cấp khóa cho worker. |
| Tenant data | DB admin role, scope từ body | Xác minh tenant từ identity, DB/API enforcement và test cross-tenant. |
| Queue | Tất cả job dùng pool không quota | Queue/job authorization, quota và fairness hoặc pool riêng theo rủi ro. |
| Telemetry | Dashboard rộng, dữ liệu không lọc | Giảm dữ liệu log, phân quyền truy vấn và kiểm tra export. |
| Vận hành | Một runner có quyền toàn hệ thống | Permission theo môi trường, SoD/JIT, audit và canary. |

Không nên chỉ chốt thiết kế trên sơ đồ: cần chứng minh **thực tế các đường rò, quyền bị từ chối và độ trễ khi một miền quá tải**.

## 14. Kiểm thử least common mechanism theo đường chéo chủ thể

Một bài test hiệu quả phải đặt **ít nhất hai actor có quyền khác nhau** và khai thác cố ý những cơ chế chung: cache, queue, DB pool, signer, log hoặc control plane.

### 14.1. Ma trận kiểm thử gợi ý

| ID | Tình huống thử trong môi trường kiểm soát | Kết quả mong đợi |
| --- | --- | --- |
| `LCM-01` | User A đọc tài liệu private của A | Thành công, trả đúng dữ liệu/trường được phép. |
| `LCM-02` | A tạo cache entry, B gọi cùng route/ID nhưng thiếu quyền | Không trả dữ liệu A dù cache hit. |
| `LCM-03` | Hai tenant dùng ID trùng logic hoặc đường tài nguyên giống nhau | Cache key/nguồn dữ liệu không gây trộn tenant. |
| `LCM-04` | Role/owner của A bị thu hồi sau khi cache `ALLOW` | Quyết định cũ hết hiệu lực theo giới hạn thu hồi đã đặt. |
| `LCM-05` | Redis/cache timeout hoặc lỗi | Không có fallback bỏ AuthZ hoặc trả dữ liệu không được kiểm chứng. |
| `LCM-06` | Luân phiên request tenant A và B trên một DB connection tái sử dụng | Không rò tenant context hoặc trả dữ liệu trái scope. |
| `LCM-07` | Client tự khai `tenant_id=B` khi dùng danh tính A | Không thể vượt scope bằng tham số. |
| `LCM-08` | Preview Worker thử đọc Grade DB hoặc export dữ liệu B | DB/API/IAM từ chối; không có dữ liệu bị lộ. |
| `LCM-09` | Preview Worker gọi chức năng ký chứng chỉ | Signing key/KMS từ chối. |
| `LCM-10` | Message queue giả/không có job được duyệt | Worker không xử lý side effect. |
| `LCM-11` | Message trùng hoặc retry khi job đã hoàn tất | Idempotency, không tạo output trái policy hoặc lặp không kiểm soát. |
| `LCM-12` | User B cố đọc job/dead-letter của tenant A | ACL và quyền dữ liệu từ chối. |
| `LCM-13` | Tenant A tạo nhiều job hơn quota | B không chịu suy giảm ngoài mức đã cam kết trong tải thử. |
| `LCM-14` | Truy vấn dashboard/log của A bằng quyền hỗ trợ B | Không lộ dữ liệu riêng của A hoặc secret. |
| `LCM-15` | Một service account bị thu hồi credential | Không còn thực hiện hành động mới ngoài khoảng thu hồi chấp thuận. |
| `LCM-16` | Pipeline của service A thử sửa KMS/IAM toàn cục | Bị từ chối hoặc yêu cầu luồng phê duyệt phù hợp. |
| `LCM-17` | PDP/IdP có lỗi hoặc timeout | Không mở quyền dữ liệu/tác vụ nhạy cảm; telemetry và hành vi khả dụng rõ. |
| `LCM-18` | Một tenant có dữ liệu ở backup/search/analytics | Quyền trên bản sao không rộng hơn mô hình cho phép. |
| `LCM-19` | PDF Worker lỗi hoặc chạy chậm hàng loạt | Không kéo toàn bộ API điểm/worker loại khác xuống ngoài SLO. |
| `LCM-20` | Một tenant đổi role, người khác cùng role nhưng tenant khác | Không áp nhầm cache quyền giữa hai tenant. |
| `LCM-21` | Một admin cấu hình policy sai scope rồi rollout canary | Có phát hiện, rollback/giới hạn ảnh hưởng đúng thiết kế. |
| `LCM-22` | Luồng hợp lệ của A và B chạy đồng thời | Cả hai thành công trong phạm vi riêng mà không trộn trạng thái. |

### 14.2. Kiểm thử shared cache qua hai phiên

Một bài test tích hợp có thể thực hiện theo thứ tự:

```python
def test_cached_response_is_not_shared_across_tenants(app):
    user_a = app.identity("user-A", tenant="tenant-A")
    user_b = app.identity("user-B", tenant="tenant-B")

    grade_a = app.grades.create_private(user_a, grade_id="record-7")

    first = app.api.as_user(user_a).get("/grades/record-7")
    assert first.status_code == 200

    # Mục đích: thử đúng endpoint/ID sau khi cache đã được tạo.
    second = app.api.as_user(user_b).get("/grades/record-7")
    assert second.status_code in (403, 404)
    assert not app.logs.was_secret_exposed()
    assert app.grades.get_authoritatively(grade_a.id).tenant == "tenant-A"
```

Đây là **pseudocode minh họa**. Để test thật, phải chắc chắn request thứ nhất thực sự đi qua cache và request thứ hai có khả năng chạm cùng lớp cache; đồng thời kiểm tra response body, cache headers, proxy/CDN nếu có. `403` hoặc `404` được chọn theo chính sách tránh lộ tồn tại tài nguyên của API.

### 14.3. Kiểm thử lỗi lan truyền

Tạo tải PDF preview cho tenant A trong sandbox với dữ liệu giả và giới hạn an toàn. Quan sát latency/error API điểm tenant B, queue age, connection pool, CPU/RAM và khả năng truy cập shared services. Mục tiêu là **đo phạm vi ảnh hưởng**, không chỉ thấy worker A bị throttle.

Không nên tiến hành thử tải gây gián đoạn trên production nếu chưa có quy trình/chấp thuận vận hành phù hợp. Kiểm thử phù hợp có thể dùng mô phỏng, staging với cấu hình đại diện hoặc fault injection có kiểm soát.

### 14.4. Test âm tính cần kiểm tra side effect thực

Một response `403` không đủ nếu backend đã gửi command vào queue hoặc ghi file export trước khi từ chối. Với kịch bản vượt miền, kiểm tra cả:

- Bản ghi DB trước/sau.
- Số lượng job/event mới.
- Quyền KMS và số lần ký/giải mã.
- Output object storage.
- Audit của actor và workload có liên quan.
- Hành động của các worker xử lý muộn và retry.

## 15. Quy trình áp dụng nguyên tắc vào thiết kế kiến trúc

### Bước 1. Xác định chủ thể, tài sản và security objective

Liệt kê user, tenant, service account, operator, job và đối tác; dữ liệu nhạy cảm, secret, trạng thái, quyền và hành động có tác động. Ghi rõ điều kiện không được xảy ra như: “A không đọc điểm B qua cache”, “worker preview không thể ký chứng chỉ”.

### Bước 2. Lập bản đồ mọi cơ chế dùng chung

Đánh dấu API, library, cache, DB/pool, queue, storage, IdP, PDP, KMS, IAM, network, scheduler, logging, CI/CD, backup và control plane. Xác định **ai cùng đọc, ghi, thay đổi hoặc phụ thuộc** vào mỗi cơ chế.

### Bước 3. Xếp loại rủi ro theo tác động và tính chung

Với mỗi cơ chế, hỏi về rò dữ liệu, giả quyền, can thiệp trạng thái, noisy neighbor, điểm lỗi chung và quyền quản trị. Ưu tiên những nơi dùng chung **secret có đặc quyền cao**, **dữ liệu nhiều tenant**, hoặc **có thể tạo side effect không đảo ngược**.

### Bước 4. Quyết định tách hay chia sẻ có giới hạn

Xem xét tách theo mục đích, tenant/nhóm rủi ro, môi trường hoặc workflow; nơi vẫn chia sẻ thì dùng **scoped identity, action/resource authorization, data boundary, version/TTL, quota**. Ghi lại trade-off và lý do không tách hoàn toàn nếu chấp nhận dùng chung.

### Bước 5. Áp ranh giới tin cậy tại nơi có tác động

Gateway/network có thể hạn chế reachability, nhưng API/service phải kiểm tra tenant, action và resource; queue/worker phải đối chiếu job; database và KMS grants giới hạn quyền hạ tầng. **Không dùng `internal` hoặc một credential toàn quyền để bỏ kiểm tra nghiệp vụ**.

### Bước 6. Thiết kế hành vi khi lỗi và cách thu hồi

Nếu policy service không thể trả quyết định mới, không tự `ALLOW`. Nếu cache entry hết hạn, phải đánh giá lại hoặc từ chối thao tác nhạy cảm. Nếu một miền bị chiếm, có khả năng revoke credential, khóa job, cách ly pool và khôi phục mà không ảnh hưởng vượt cần thiết.

### Bước 7. Kiểm tra theo đường A → cơ chế chung → B

Lập negative tests với **hai principal có quyền khác nhau**, không chỉ unit test trên một user. Thử cache reuse, DB connection reuse, queue event giả, key dùng sai mục đích, dashboard/log access, cross-tenant export, egress và noisy neighbor. Thử cả các trường hợp lỗi phụ thuộc và cạnh tranh trạng thái.

### Bước 8. Theo dõi, đánh giá drift và review thay đổi

Khi thêm tenant, service, cache, queue, token format, KMS key hoặc pipeline, rà lại ai đang dùng chung gì. Theo dõi các metric về quyền dư, kết quả deny, p95/p99 theo tenant, queue backlog, shared failures và những thay đổi IAM/network/policy.

## 16. Những sai lầm thường gặp

**Sai lầm 1 – Hiểu thành “không được dùng chung bất cứ thứ gì”.** Dùng chung thư viện, policy, DB hoặc cluster có thể hợp lý khi ranh giới và quyền được kiểm chứng. Mục tiêu là giảm *cơ chế dùng chung nguy hiểm hoặc không cần thiết*, không phải cấm kiến trúc multi-tenant.

**Sai lầm 2 – Chỉ chia namespace hoặc subnet.** Các workload ở namespace riêng vẫn có thể dùng một key quản trị hoặc một DB owner role. Cần kiểm tra quyền thực và side effect.

**Sai lầm 3 – Dùng chung quyền để giảm chi phí.** Một tài khoản `platform-admin` cho nhiều worker làm một sự cố nhỏ có thể thành toàn hệ thống. Tách identity và scope theo công việc.

**Sai lầm 4 – Cache dữ liệu rồi bỏ qua AuthZ.** Tạo dữ liệu trong cache lúc user A có quyền không làm mọi người sau đó cũng có quyền. Phải xét đúng subject/action/resource và hiệu lực.

**Sai lầm 5 – Dùng cache key có tenant nhưng bỏ action/field-level quyền.** Hai người cùng tenant có thể vẫn có quyền khác nhau trên tài liệu hoặc trường dữ liệu; một key `tenant_id + document_id` có thể chưa đủ để cache **response cá nhân**.

**Sai lầm 6 – Tin thông điệp queue tự mang quyền.** Message `approved=true` là dữ liệu, không phải quyết định AuthZ còn hiệu lực. Worker phải đối chiếu job, publisher và trạng thái.

**Sai lầm 7 – Tách mỗi tenant một DB nhưng admin chung.** Khi một shared role có quyền mọi DB, ranh giới dữ liệu vẫn có điểm xâm nhập rộng. Phải giới hạn quyền admin và quản lý điều kiện sử dụng.

**Sai lầm 8 – Quên telemetry và backup.** Mọi API có thể phân quyền đúng nhưng log, DLQ, analytics hoặc bản sao dữ liệu lộ xuyên tenant. Những hệ thống đó cũng là nơi chia sẻ.

**Sai lầm 9 – Không xét shared availability.** Dữ liệu không rò nhưng tenant A vẫn có thể làm B chậm hoặc ngừng dịch vụ. Cần quota, pool, deadline và kiểm tra SLO theo tenant.

**Sai lầm 10 – Tách quá sâu không kiểm soát được.** Hàng trăm key, policy, queue hay cluster không có automation và owner có thể làm tăng lỗi cấu hình, bypass và chi phí. Chọn ranh giới theo rủi ro và khả năng vận hành.

## 17. Bài tập thực hành: chọn các cơ chế nên dùng chung

Một ứng dụng SaaS quản lý chương trình học cung cấp:

- `Learning API` phục vụ tenant A và B trên cùng một cluster.
- `Grade Service` đọc điểm và quyền lớp học.
- `Document Preview Worker` xử lý file người dùng tải lên.
- `Certificate Signer` ký chứng chỉ đã đủ điều kiện.
- `Analytics Worker` tạo báo cáo theo lịch.
- Redis cache, database, object storage, queue, IdP, KMS và log pipeline dùng chung.

Thiết kế hiện tại có các lựa chọn:

1. Cache mọi response `GET /grades/{id}` theo `grade_id`, không xét người gọi.
2. Mọi worker dùng một service account và có quyền đọc tất cả bucket.
3. `Preview Worker` và `Signer` cùng đọc một private signing key.
4. `tenant_id` được lấy trực tiếp từ query/body để chọn dữ liệu.
5. Một queue với một worker pool không quota; tenant A thường tạo nhiều job PDF.
6. Debug dashboard chứa access token và dữ liệu điểm trong trace, mọi nhân viên hỗ trợ đều xem được.
7. CI/CD runner dùng một credential có quyền sửa IAM của mọi service/tenant.
8. Một PDP chung đánh giá permission theo subject/action/resource, nhưng đang thiếu test cross-tenant và có fallback `ALLOW` khi timeout.

### Yêu cầu

1. Với mỗi lựa chọn, phân biệt **cơ chế chung nào đang tồn tại**, **ai cùng dùng**, **rủi ro lan qua miền** và **mục tiêu kiểm soát**.
2. Chọn ít nhất **ba cơ chế nên tách quyền/trạng thái**, và một cơ chế **có thể giữ dùng chung** nếu bổ sung enforcement.
3. Nêu sự khác nhau giữa việc **dùng chung policy logic** với **dùng chung credential quyền cao**.
4. Viết security objective cho dữ liệu điểm, quyền ký chứng chỉ và khả dụng tenant.
5. Đề xuất ba negative tests, một failure test, một load test và một positive test.
6. Chọn ba chỉ số để đánh giá cải tiến và giải thích trade-off vận hành.

### Gợi ý lời giải

| Vấn đề | Cơ chế chung nguy hiểm | Cải thiện theo least common mechanism |
| --- | --- | --- |
| Cache grade theo ID | Shared response không phân phạm vi chủ thể | AuthZ trước trả dữ liệu; cache có scope/action/version hoặc tránh cache response riêng. |
| Workload chung role | Shared identity/permission | Mỗi service có identity riêng và quyền theo nhiệm vụ. |
| Worker cùng signing key | Shared secret quyền cao | Key chỉ Signer được dùng; Preview Worker không có quyền ký. |
| Tenant từ client | Shared DB/data selection không có biên | Identity đã xác minh, authorization theo object và tenant. |
| Queue không quota | Shared capacity và job state | Quota, fairness, pool theo loại việc hoặc tenant khi rủi ro yêu cầu. |
| Log có token và quyền xem rộng | Shared telemetry/data | Loại secret khỏi log, access control và retention theo trách nhiệm. |
| CI/CD global credential | Shared control-plane authority | Deploy identity theo service/environment, approval và audit. |
| PDP fallback `ALLOW` | Shared policy và failure behavior | Giữ policy contract chung nếu hợp lý; xử lý lỗi an toàn và test theo tenant. |

**Security objectives tham khảo:**

> `OBJ-LCM-GRADE`: User hoặc workload thuộc tenant A không nhận được điểm riêng tư của tenant B qua API, cache, DB, export hay telemetry, kể cả khi biết ID của B.

> `OBJ-LCM-SIGN`: Chỉ Certificate Signer được cấp quyền ký sau khi xác minh điều kiện phát hành; identity của Preview/Analytics không có quyền dùng signing key hoặc tự tạo chứng chỉ hợp lệ.

> `OBJ-LCM-AVAIL`: Khi tenant A tạo tải chuyển đổi tài liệu vượt ngưỡng được định nghĩa trong môi trường kiểm thử, tác vụ xem điểm hợp lệ của B vẫn đáp ứng SLO đã được chủ sở hữu hệ thống thông qua.

**Bộ thử tối thiểu:** A tạo cache rồi B dùng cùng ID; worker preview cố ký/chạm DB; user B yêu cầu export tenant A; PDP timeout không cho phép vượt quyền; tạo tải cao ở conversion pool đo ảnh hưởng B; và xác nhận A/B vẫn thực hiện chức năng hợp lệ trong scope riêng.

**Chỉ số:** số shared credentials quá quyền, số đường cross-tenant negative tests đạt, p95/p99 hoặc queue age theo tenant, các quyết định `DENY` đúng và thời gian cô lập khi worker bị thu hồi. Chọn chỉ số theo objective, không chỉ dựa trên số container hoặc database đã tách.

## 18. Checklist review “Least common mechanism là gì”

- [ ] Đã xác định chủ thể, tenant, workload, tài sản và những tình huống một miền có thể ảnh hưởng miền khác.
- [ ] Có bản đồ cơ chế/trạng thái dùng chung: cache, DB/pool, queue, worker, storage, key, IdP/PDP, log, CI/CD và control plane.
- [ ] Với từng cơ chế chung có câu trả lời rõ: ai điều khiển, ai quan sát, ai chịu hậu quả và vì sao cần chia sẻ.
- [ ] Không có response cache hoặc decision cache dùng chung mà thiếu subject/action/resource/context và giới hạn hiệu lực phù hợp.
- [ ] Truy cập dữ liệu riêng tư vẫn kiểm tra AuthZ, tenant, trạng thái và version trên mọi đường (API, export, worker, CDN, admin).
- [ ] DB connection pooling/RLS/tenant context không rò trạng thái giữa request của nhiều tenant.
- [ ] Queue/job kiểm tra publisher, identity worker, job scope, revision, idempotency và hạn quyền, không tin message tự khai.
- [ ] Mỗi workload có service account/permission tối thiểu, không dùng credential quyền cao chung nếu không cần.
- [ ] Khóa ký, khóa mã hóa, secret, quyền decrypt và quyền quản trị KMS được giới hạn theo mục đích và principal.
- [ ] Telemetry, analytics, search, backup, DLQ và log không trở thành đường dữ liệu chéo tenant hoặc nguồn lộ token.
- [ ] Network/compute isolation và quota được kiểm tra đối với lateral movement, noisy neighbor và shared failure theo threat model.
- [ ] Dịch vụ IdP/PDP/CI-CD dùng chung có scope quản trị, review thay đổi, phân quyền và hành vi lỗi an toàn.
- [ ] Không có `ALLOW` dự phòng vô thời hạn khi cache, policy, identity hoặc nguồn trạng thái lỗi.
- [ ] Đã cân nhắc trade-off dùng chung so với tách riêng về rủi ro, độ trễ, vận hành, chi phí và khả năng phục hồi.
- [ ] Có positive tests, negative tests với ít nhất hai principal, failure tests và load tests với side effect được kiểm tra.
- [ ] Có metric về quyền dư, phạm vi dữ liệu có thể lộ, propagation lag, queue contention và p95/p99 theo tenant.
- [ ] Những điểm phụ thuộc chung không loại bỏ được có owner, biện pháp bù trừ, runbook và rủi ro còn lại được phê duyệt.
- [ ] Khi thêm tenant, service, cache, queue, key hoặc endpoint, thiết kế được review lại trước khi phát hành.

**Kết luận:** Least common mechanism không có nghĩa “đừng dùng chung hạ tầng”. Nguyên tắc yêu cầu **không biến một cơ chế hoặc trạng thái chung thành nơi các chủ thể có thể trao đổi thông tin, chia sẻ đặc quyền hoặc gây tác động lẫn nhau ngoài mục đích**. Khi tách những quyền, bí mật và tài nguyên cần tách; kiểm soát chặt phần vẫn dùng chung; áp dụng least privilege, isolation, complete mediation và fail securely; nhóm thiết kế có thể giảm bề mặt tấn công và bán kính ảnh hưởng mà vẫn duy trì lợi ích của kiến trúc dùng chung.
