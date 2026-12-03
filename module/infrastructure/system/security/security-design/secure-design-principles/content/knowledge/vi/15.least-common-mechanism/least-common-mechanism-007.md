# Tách resource theo trust level

> **Chương:** Least common mechanism  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Trọng tâm:** Giảm những cơ chế và tài nguyên dùng chung không cần thiết giữa các chủ thể hoặc workload có mức độ tin cậy khác nhau. Vận dụng **least common mechanism** cùng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi an toàn, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai.

## 1. Bài toán: resource dùng chung có thể làm mất ý nghĩa của trust boundary

Một nền tảng SaaS tiếp nhận tài liệu do khách hàng tải lên, xử lý bằng worker và sau đó công bố những tài liệu đã được duyệt cho người dùng nội bộ. Hai nhóm dữ liệu có vị thế rất khác:

- **Đầu vào chưa được xác minh:** tệp do client cung cấp, có thể bị tạo để đánh lừa bộ phân tích, chứa nội dung độc hại hoặc siêu dữ liệu sai.
- **Tài sản đã được chấp nhận cho nghiệp vụ:** nội dung phải đáp ứng các quy tắc kiểm soát truy cập, trạng thái và tính toàn vẹn để được sử dụng hoặc công bố.

Giả sử hệ thống sử dụng **cùng một bucket có quyền ghi rộng**, **cùng một Redis cache**, **cùng một worker identity**, **cùng một message queue** và **một tài khoản database đọc mọi tenant** cho cả hai nhóm. Dù trên sơ đồ có hai service riêng, lỗi trong một worker xử lý dữ liệu không tin cậy vẫn có thể chạm tới cache, credential hoặc tài sản của vùng được bảo vệ.

Đây là tình huống điển hình để áp dụng **least common mechanism**: **giảm tối đa những cơ chế không cần thiết phải dùng chung giữa các chủ thể**, đặc biệt khi chúng có mức tin cậy khác nhau. Cùng dùng một cơ chế có thể tạo thêm cơ hội rò rỉ dữ liệu, gây nhiễu lẫn nhau, mở rộng đặc quyền hoặc làm một lỗi lan qua nhiều vùng.

Điều đó **không có nghĩa mọi đối tượng đều phải có một server, database hay bản triển khai riêng**. Shared infrastructure có thể hợp lý nếu các ranh giới phân quyền và cô lập được triển khai đúng. Việc cần làm là nhận ra **phần trạng thái, quyền và điều khiển nào không nên chia sẻ** và đặt ra các cơ chế bắt buộc cho những điểm phải giao tiếp.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích least common mechanism và liên hệ với phân vùng theo trust level, isolation và least privilege.
2. Xây dựng mô hình phân loại vùng tin cậy theo nguồn dữ liệu, quyền thực thi, độ nhạy cảm và trạng thái xác minh.
3. Kiểm kê resource dùng chung: cache, queue, DB, connection pool, secret, khóa, worker, network, logs, backup và control plane.
4. Thiết kế ranh giới để vùng ít tin cậy không tự sửa, đọc hoặc nâng quyền trong vùng cần bảo vệ cao hơn.
5. Chỉ rõ các điều kiện chuyển dữ liệu giữa các mức tin cậy mà không nhầm kiểm tra định dạng với cấp thẩm quyền.
6. Đánh đổi lợi ích giảm blast radius với chi phí tách tài nguyên, cấu hình và khả năng vận hành; lập ADR và bộ kiểm thử chứng minh.

## 2. Least common mechanism là gì và không phải là gì?

Theo tinh thần nguyên tắc thiết kế an toàn kinh điển, **least common mechanism** khuyên giảm lượng cơ chế được chia sẻ bởi nhiều người dùng/chủ thể khi điều đó không cần thiết. Một tài nguyên dùng chung vừa có thể thành **kênh giao tiếp ngoài dự định**, vừa có thể tạo phụ thuộc khiến lỗi của một bên ảnh hưởng bên khác.

Các trường hợp:

| Cơ chế dùng chung | Tại sao cần chú ý? | Dấu hiệu thiết kế tốt hơn |
|---|---|---|
| Một bảng hoặc cache cho mọi tenant | Có thể đọc nhầm dữ liệu; khóa cache không đủ tenant; quyền service rộng | Phân vùng key và quyền, kiểm tra tenant; tách instance nếu threat model đòi hỏi |
| Một hàng đợi nhận job từ nhiều vùng | Job giả, poison message, replay hoặc tải một bên làm nghẽn bên khác | Nguồn message có quyền rõ, schema, quota, topic/queue ACL hoặc tách theo cell |
| Một service identity dùng cho cả sandbox và business API | Lộ credential ở khu vực đầu vào rủi ro cao dẫn tới quyền của nghiệp vụ | Workload identity riêng, quyền theo tác vụ, không chia sẻ secret đặc quyền |
| Một worker pool với quyền truy cập mọi dữ liệu | Một worker bị chiếm quyền gây ảnh hưởng diện rộng | Worker theo nhiệm vụ/vùng, quyền truy cập dữ liệu hẹp |
| Một hệ thống log ghi raw payload của cả vùng ít tin và vùng nhạy cảm | Kênh tập trung dữ liệu/credential không cần thiết | Log có cấu trúc, lọc nguồn, phân quyền và retention phù hợp |
| Một tài khoản quản trị sửa toàn bộ chính sách | Bỏ qua mọi ranh giới khi tài khoản bị lộ | Giới hạn control plane, phê duyệt quyền nhạy cảm, audit độc lập |

**Phân biệt với một số nguyên tắc khác:**

- **Least privilege** giới hạn **mỗi chủ thể được phép làm gì**. Least common mechanism đặt thêm câu hỏi: **có thể tránh cho hai chủ thể dùng chung cùng một cơ chế/trạng thái hay không?**
- **Compartmentalization** chia hệ thống thành những khoang. Least common mechanism giải thích **tại sao cần giảm resource chung giữa các khoang** và đặt trọng tâm vào các điểm chia sẻ còn lại.
- **Isolation** là các bảo đảm về ngăn cách thực tế giữa process, data, network, account hoặc tenant.
- **Economy of mechanism** ưu tiên cơ chế đủ đơn giản để hiểu và kiểm chứng. Tách quá nhiều bản sao với chính sách trôi lệch có thể trái tinh thần này.
- **Complete mediation/non-bypassability** bảo đảm đường giao tiếp còn được phép không trở thành nơi bỏ qua kiểm soát hành động.

**Chia sẻ có chủ đích khác với chia sẻ mặc định.** Một gateway hay dịch vụ chính sách chung có thể giúp chuẩn hóa kiểm soát; nhưng quyền sửa chúng, dữ liệu chúng giữ và hậu quả nếu chúng lỗi phải được phân tích. Ít cơ chế chung không phải mục tiêu tuyệt đối nếu làm xuất hiện nhiều bản triển khai sai hoặc không thể quản trị.

## 3. Trust level: không chỉ là nhãn “internal” và “external”

Trong kiến trúc, **trust level** mô tả mức độ một vùng hoặc nguồn thông tin **được phép tạo ra các kết luận, hành động hoặc tác động** trong ngữ cảnh cụ thể. Không nên định nghĩa trust bằng một số nguyên chung rồi tự động cho vùng “cao hơn” được đọc mọi dữ liệu “thấp hơn”, hoặc coi dữ liệu từ mạng nội bộ là luôn đúng.

### 3.1. Một phân loại minh họa theo luồng tài liệu

| Vùng | Nguồn và trạng thái | Điều được phép làm | Điều không được tự làm |
|---|---|---|---|
| **L0 — Đầu vào không tin cậy** | File, URL, header, metadata và nội dung do client/đối tác cung cấp | Gửi yêu cầu theo hợp đồng có kiểm tra | Chọn tenant, đặt quyền, ghi vào kho đã công bố, cấp token |
| **L1 — Xử lý bị hạn quyền** | Parser/sandbox xử lý dữ liệu L0, có thể bị khai thác bởi input | Đọc object được cấp; trả kết quả dạng hữu hạn | Đọc secret DB, gọi IAM, mở file host tùy ý hoặc phê duyệt nội dung |
| **L2 — Service nghiệp vụ** | API/worker có danh tính đã xác thực và chính sách được thực thi | Ra quyết định trạng thái nghiệp vụ trong phạm vi quyền | Tin vô điều kiện kết quả parser, tự nâng quyền hoặc bypass policy |
| **L3 — Tài sản/điều khiển hạn chế** | Kho tài liệu đã duyệt, dữ liệu nhạy cảm, key và IAM | Chỉ nhận hành động qua những điểm có quyền tương ứng | Tự động nhận mọi dữ liệu L0/L1 hoặc cho runtime sửa chính sách bảo vệ |

Các ký hiệu `L0–L3` chỉ là **mô hình giảng dạy**; không phải chuẩn phân loại áp dụng được ngay cho mọi tổ chức. Trong hệ thống thực, nên có **nhãn theo nhiều chiều**:

- **Độ tin cậy của nguồn và tính toàn vẹn:** Dữ liệu do ai tạo, đã được xác minh đến đâu, có thể bị sửa sau kiểm tra không?
- **Mức nhạy cảm của dữ liệu:** Công khai, nội bộ, bí mật, thông tin cá nhân hoặc dữ liệu có hạn chế riêng.
- **Mức đặc quyền của workload:** Process có thể đọc secret, ghi DB, gọi KMS hoặc sửa IAM không?
- **Tenant/chủ sở hữu:** Vùng A và B có thể cùng mức tin cậy nhưng **không được chia sẻ tài sản**.
- **Giai đoạn vòng đời:** Tệp chưa quét, đang quarantine, đã xét duyệt, công bố, thu hồi hoặc cần xóa.

Không được suy rằng **L3 có quyền đọc hết mọi tài sản L0–L2**. Một quản trị viên hệ thống có thể có quyền thay cấu hình nhưng không được xem dữ liệu khách hàng; tenant A và tenant B cùng trust level vẫn phải bị ngăn đọc chéo nhau. **Mức tin cậy định hướng thiết kế ranh giới, không thay cho phân quyền theo subject–action–resource.**

### 3.2. Trust được chứng minh bằng cơ chế, không phải vị trí mạng

Những khẳng định sau thường không đủ:

- “Service chạy trong VPC nên đáng tin.”
- “Worker đã được gateway xác thực từ trước.”
- “Message nằm trong queue nội bộ nên chắc chắn được phép.”
- “File đi qua antivirus nên từ nay hoàn toàn đáng tin.”
- “Hai tenant có cùng tier gói dịch vụ nên có thể chia sẻ credential.”

Thay vào đó, hãy nêu rõ **nguồn có thẩm quyền**, **phạm vi hành động**, **bằng chứng**, **hiệu lực** và **trạng thái khi không đủ điều kiện**. Một kiểm tra thành công có thể đủ cho một mục đích nhưng chưa đủ cho mục đích khác.

## 4. Kiểm kê resource: thứ gì đang được dùng chung?

Với mỗi resource, đánh giá **ai sử dụng**, **quyền hiệu lực**, **dữ liệu/trạng thái giữ lại** và **đường quản trị**. Đừng chỉ kiểm kê deployment như pod hoặc virtual machine.

| Resource | Trạng thái có thể chia sẻ | Nguy cơ xuyên trust level | Hướng thiết kế |
|---|---|---|---|
| **Memory/process** | Heap, module, biến toàn cục, thread pool | Dữ liệu từ vùng ít tin làm ảnh hưởng logic quyền cao; rò thông tin qua trạng thái | Process/sandbox riêng khi cần, API giao tiếp hẹp |
| **Redis/in-memory cache** | Key/value, session, lock, Lua script, prefix | Cache poisoning, nhầm tenant, quyền đọc/ghi quá rộng | Namespace và ACL phù hợp; tách instance theo mức rủi ro |
| **Connection pool** | Session variables, role DB, transaction state | Rò ngữ cảnh tenant/role từ request trước | Reset theo transaction/connection, quyền DB hẹp, test tái sử dụng |
| **Database** | Bảng, schema, quyền đọc/ghi, backup | Đọc chéo tenant hoặc thay dữ liệu qua account chung | Phân quyền theo hàng/role, tách DB/cell khi cần |
| **Message broker** | Topic, queue, consumer group, DLQ, retry | Producer giả, message replay, job sai vùng, nghẽn tải | ACL, schema, idempotency, quota, tách topic/queue |
| **Object storage** | Bucket, prefix, object key, policy, URL ký | Công bố nhầm tài liệu, đọc file quarantine, quyền sửa policy | Bucket/policy riêng, capability có scope/TTL, không public mặc định |
| **Secrets/KMS** | Token, key, quyền giải mã | Lộ một credential ảnh hưởng mọi vùng | Identity và key policy theo chức năng, tránh process nắm mọi secret |
| **Compute/network** | Node, container runtime, egress, port, CPU | Lateral movement, kernel/host chung, noisy neighbor | Sandbox/VM, network policy, quota, giới hạn capability |
| **Logging/analytics** | Traces, debug body, user IDs, raw payload | Gom dữ liệu từ vùng cô lập về kho ít bảo vệ | Filter ở nguồn, ACL/retention theo mục đích |
| **CI/CD/control plane** | IAM, configuration, image registry, policy | Một pipeline/account phá mọi ranh giới | Quyền deploy giới hạn, review artifact, SoD và audit |
| **Backup/restore** | Snapshot, export, key/role dùng cho phục hồi | Bản sao ngoài kiểm soát; restore sai tenant | Phân quyền backup, mã hóa, đối soát và diễn tập phục hồi |

**Cách đọc bảng:** Không nhất thiết tách tất cả tài nguyên. Hãy tìm chỗ resource dùng chung **giữ dữ liệu bí mật, có quyền sửa chính sách, duy trì trạng thái giữa các yêu cầu hoặc làm mất tính độc lập khi một bên lỗi**.

### 4.1. Ma trận sở hữu và chia sẻ

Một hàng kiểm kê nên có:

```text
Resource: redis-session-cache
Owner: platform team
Users: public-api, support-api, background-worker
Trust contexts: internet-facing request, support workflow, async jobs
Data: session metadata, feature flags, temporary authorization cache
Effective permissions: per-client ACL + administrative rights
Cross-context risk: cache key collision / stale ALLOW / shared admin access
Allowed crossings: only approved session lookups within verified tenant
Failure: cache unavailable -> no new authorization from missing data
Evidence: key isolation, ACL test, expiry/revocation and fallback test
```

Nếu không biết những thành phần nào có quyền **sửa hoặc xóa** dữ liệu của thành phần khác, khó kết luận resource chung có chấp nhận được hay không.

## 5. Mô hình các kênh chia sẻ qua trust boundary

Việc tách resource tạo ít đường giao tiếp hơn, nhưng các đường còn lại phải là **giao diện có chủ đích**, không phải quyền truy cập trực tiếp không giới hạn.

```mermaid
flowchart LR
    USER["Client / dữ liệu L0"] --> INGRESS["Ingress API: xác thực + schema"]
    INGRESS --> QUAR["Quarantine bucket: riêng tư"]
    INGRESS --> JOB["Job queue: chỉ job được phép"]
    JOB --> PARSER["Sandbox parser L1: quyền hẹp"]
    QUAR --> PARSER
    PARSER --> RESULT["Kết quả có giới hạn + object digest"]
    RESULT --> GATE{"Validation + policy gate L2"}
    GATE -->|"Không đạt"| REJECT["Không công bố / chờ xử lý"]
    GATE -->|"Đạt theo chính sách"| PUBLISHED["Published storage L3: quyền riêng"]
    GATE --> AUDIT["Audit hạn dữ liệu"]
    PARSER -. "Không kết nối trực tiếp" .-> PUBLISHED
```

**Điểm quan trọng:** Đường parser → gate không “nâng độ tin cậy” tự động. Gate phải xác thực nguồn kết quả, khớp job/tệp, kiểm tra các yêu cầu nghiệp vụ và kiểm soát hành động công bố. Nếu gate chỉ tin field `approved: true` do parser tự trả về, việc tách bucket hoặc container không ngăn được kẻ tấn công khai thác một parser để công bố dữ liệu không hợp lệ.

### 5.1. Chia sẻ dữ liệu khác chia sẻ khả năng điều khiển

Có thể cho vùng L1 gửi **một bản kết quả đã giới hạn** tới L2 mà không cho L1 gọi:

```text
host.execute(command)
host.updateIAM(policy)
host.readArbitraryPath(path)
host.writeAnyDatabase(query)
```

Những API tổng quát biến dịch vụ có quyền cao thành *confused deputy*. Cần thiết kế hành động hẹp như `reportScanFinding(jobId, result)`, có schema, xác thực caller, ràng buộc đối tượng và bước phê duyệt độc lập phù hợp.

## 6. Trường hợp 1: tách cache giữa các mức tin cậy

Cache là nơi dễ bỏ sót least common mechanism vì được gọi là “hạ tầng hiệu năng”, không phải tài sản bảo mật. Nhưng cache giữ **state**, đôi khi gồm session, kết quả phân quyền, hồ sơ cá nhân và object metadata.

### 6.1. Những cách dùng chung dễ gây rò rỉ

```text
cacheKey = "document:" + documentId
cacheValue = documentContent
```

Nếu ID tài liệu không duy nhất toàn hệ thống, cache có thể trả nhầm nội dung giữa tenant. Ngay cả khi ID toàn cục, middleware cũng có thể thiếu điều kiện quyền khi đọc cache; biết `documentId` không phải bằng chứng đọc được nội dung.

Ví dụ khác:

```text
cacheKey = "authz:" + userId
cacheValue = "ALLOW"
```

Một kết quả `ALLOW` trên hành động/tài nguyên A có thể bị dùng lại cho B, hoặc tiếp tục được dùng sau khi quyền đã bị thu hồi.

### 6.2. Kiểm soát ở nhiều lớp

| Lớp | Yêu cầu thiết kế | Giới hạn cần hiểu |
|---|---|---|
| **Khóa cache** | Ràng buộc tenant, resource, action và các yếu tố làm thay đổi kết quả | Key đủ thành phần chưa ngăn client quyền rộng đọc mọi key |
| **TTL / invalidation** | Giới hạn tuổi dữ liệu, hỗ trợ thu hồi quyền và metadata | TTL không tự bảo đảm thu hồi tức thời |
| **Cache client ACL** | Workload chỉ được làm thao tác/đọc vùng cần thiết nếu cơ chế hỗ trợ | Prefix là quy ước đặt tên, không tự thành ranh giới IAM |
| **Tách cache instance/cluster** | Dữ liệu hoặc workload rủi ro cao không cùng state/credential với vùng nhạy cảm | Vẫn có thể chia sẻ host, control plane, tài khoản admin hoặc backup |
| **Bảo vệ dữ liệu trong cache** | Không lưu token/raw secret không cần, hạn retention, cân nhắc mã hóa phù hợp | Mã hóa không ngăn cache poisoning hoặc sai quyền giải mã |
| **Fail secure** | Lỗi cache phân quyền không biến `UNKNOWN` thành `ALLOW` | Một số cache dữ liệu thông thường có thể fallback sang nguồn có thẩm quyền |

**Không chọn “thêm prefix tenant” như giải pháp duy nhất** nếu cùng một Redis credential vẫn có quyền truy vấn toàn bộ không gian key. Đối với mô hình đe dọa process bị chiếm quyền, phải đánh giá quyền thực tế mà process có thể dùng và khả năng nó tự đổi prefix.

### 6.3. Ví dụ mã giả

```text
function readDocument(user, documentId):
    resource = trustedMetadataLookup(documentId)
    decision = authorize(
        subject=user,
        action="document.read",
        resource=resource,
        context=currentVerifiedContext()
    )
    if decision != VALID_ALLOW:
        return REJECT

    key = cacheKey(
        tenant=resource.tenant,
        document=resource.id,
        version=resource.version
    )
    data = scopedCache.get(key)
    if data is MISSING:
        data = scopedDataStore.read(resource)
    return data
```

Mã giả nhấn mạnh **kiểm tra quyền trước khi trả dữ liệu**, không nhằm áp đặt một lần gọi PDP từ xa cho mọi cache hit. Trong thực tế phải xử lý tính mới của quyết định, thay đổi quyền/tài nguyên và TOCTOU theo chính sách. Cache nên tránh trở thành một đường bypass quyền chỉ vì “đọc nhanh”.

## 7. Trường hợp 2: tách queue, worker và job theo trust level

Một queue dùng chung có thể là giải pháp kỹ thuật hợp lý, nhưng cần phân biệt:

- **Producer nào có quyền gửi vào topic/queue nào?**
- **Consumer nào có quyền nhận, thực thi và ghi kết quả?**
- **Message chứa những quyền hoặc dữ liệu gì?**
- **Liệu một producer ít tin cậy có khiến worker có quyền cao chạy tác vụ ngoài phạm vi không?**
- **Một tenant có gây cạn tải cho tenant khác qua queue chung không?**

```mermaid
flowchart TD
    PUB["Public API: nguồn được xác thực"] --> CHECK["Validate + authorize job"]
    CHECK --> LOWQ["Queue xử lý tệp không tin cậy"]
    CHECK --> HIGHQ["Queue công việc nghiệp vụ được cấp quyền"]
    LOWQ --> LOWW["Sandbox worker: chỉ đọc quarantine"]
    HIGHQ --> HIGHW["Business worker: identity riêng"]
    LOWW --> GATE["Result validation gate"]
    GATE --> HIGHQ
    HIGHW --> DATA["Business data với role giới hạn"]
    LOWW -. "Không được tự gọi" .-> DATA
```

Sơ đồ tách hai mục đích: **phân tích tệp chưa tin cậy** và **thực hiện nghiệp vụ đã được cấp phép**. Nó không tự chứng minh an toàn: nguồn gửi job, dữ liệu trong queue và bước chuyển từ kết quả quét thành hành động nghiệp vụ đều phải được kiểm soát.

### 7.1. Rủi ro của một queue/worker dùng chung

| Tình huống | Rủi ro | Cách giảm |
|---|---|---|
| API công khai có thể gửi trực tiếp vào queue quản trị | Job trở thành đường bypass phân quyền | Broker ACL, xác thực nguồn, consumer xác minh action/resource/context |
| Message chứa `tenantId` và `authorized:true` | Consumer tin trường tự khai | Gắn với job đã được cấp, đối chiếu nguồn quyền khi thực thi |
| Worker parser và worker báo cáo dùng cùng identity | Khai thác parser có quyền truy cập dữ liệu báo cáo | Workload identity riêng, không mount secret thừa |
| Queue chứa raw token hoặc dữ liệu nhạy cảm | Retry/DLQ tạo bản sao ngoài phạm vi | Message tối thiểu, TTL, quyền DLQ và retention |
| Shared queue chịu job rất lớn của một tenant | Noisy neighbor, tăng lỗi timeout cho tenant khác | Quota, fairness, bulkhead, queue/worker pool tách theo mức rủi ro |
| Job được thực thi sau khi quyền thay đổi | Kết quả dựa trên `ALLOW` quá hạn | Chính sách quyền theo thời điểm thực thi, kiểm tra trạng thái hoặc ủy nhiệm có hạn |
| Retry và replay | Thao tác nhạy cảm bị lặp | Idempotency key, state machine và xử lý thứ tự khi cần |

Không phải mọi hệ thống cần **một queue riêng cho mỗi tenant**. Với workload có rủi ro tương đương, broker có ACL/namespace, chính sách consumer và quota phù hợp có thể đạt mục tiêu. Tách hẳn queue hoặc cluster nên dựa trên **mức tác động và yêu cầu cô lập**, không theo thói quen tạo càng nhiều thành phần càng tốt.

### 7.2. Job không phải bằng chứng quyền vĩnh viễn

```json
{
  "job_id": "job-42",
  "action": "generate_preview",
  "object_ref": "quarantine/file-17",
  "tenant_ref": "tenant-A",
  "schema_version": 1
}
```

Consumer phải xác minh nguồn, phạm vi, trạng thái và điều kiện của job bằng dữ liệu tin cậy. `tenant_ref` trong message không tự là một giấy phép; nó là **mục tiêu cần ràng buộc** với ngữ cảnh đã cấp quyền. Worker phải giới hạn đọc/ghi của chính mình, ngay cả khi producer bị khai thác.

## 8. Trường hợp 3: process, connection pool và data isolation

Một service có thể phục vụ nhiều trust context trong cùng process để tiết kiệm tài nguyên. Sự chia sẻ này tăng nguy cơ **trạng thái còn sót** giữa các request và **mức đặc quyền bị nâng không có chủ đích**.

### 8.1. Connection pool đa tenant

Ứng dụng A xử lý tenant `A`, đặt biến phiên DB rồi trả connection vào pool. Request tiếp theo của tenant `B` sử dụng chính connection đó. Nếu biến phiên `tenant_id` chưa được làm sạch hoặc gán lại đúng, truy vấn của B có thể chạy dưới ngữ cảnh A.

Một hướng thiết kế:

```text
function runTenantTransaction(verifiedTenant, action):
    connection = pool.acquire()
    beginTransaction(connection)
    try:
        bindTrustedTenantContext(connection, verifiedTenant)
        result = action(connection)
        commit(connection)
        return result
    catch error:
        rollback(connection)
        raise error
    finally:
        ensureSessionResetOrDiscard(connection)
        pool.releaseOnlyIfSafe(connection)
```

Đây là **mã giả**, không phải hướng dẫn API của một DBMS cụ thể. Cách bind context, transaction và reset phụ thuộc driver, DBMS, pool mode và RLS. Nếu một process bị chiếm và có thể tự đặt `verifiedTenant` hoặc có DB role quyền rộng, việc reset pool **không đủ** ngăn đọc chéo tenant. Khi mối đe dọa này quan trọng, cân nhắc phân tách role/connection pool, cell hoặc DB có đường quyền độc lập.

### 8.2. Tách dữ liệu dựa trên vai trò và nhãn

| Mô hình | Ưu điểm | Nguy cơ cần review |
|---|---|---|
| Một bảng chung, `tenant_id` ở mọi hàng | Ít môi trường, hiệu quả vận hành | Query thiếu điều kiện; IDOR/BOLA; process có quyền đọc mọi hàng |
| DB hỗ trợ Row-Level Security (RLS) | Một số bất biến được thực thi tại DB | Owner/superuser/bypass role, session context, view/function, quyền ghi |
| Schema riêng hoặc DB riêng | Hỗ trợ role/backup/migration theo vùng | Credential chung, API giữ mọi secret, quyền control plane và replication |
| Cell/cluster riêng theo trust level | Có thể giới hạn blast radius runtime | Routing, quyền quản trị chung, version drift, chi phí phục hồi |

**Câu hỏi quyết định:** Nếu chiếm được đúng một worker chạy dữ liệu L1, kẻ tấn công có thể lấy credential nào, kết nối DB nào, gọi dịch vụ nào và sửa policy nào? Không trả lời bằng “có RLS” hoặc “có database riêng” trước khi thử **quyền hiệu lực**.

### 8.3. Không lưu dữ liệu các mức khác nhau trong cùng vùng công khai

Tệp chưa được phân tích không nên tự xuất hiện trong bucket hoặc CDN dành cho tài liệu đã duyệt. Có thể chia:

```text
quarantine/
  input objects: không công khai, chỉ service nhận và scanner có quyền
  policy: không cho scanner sửa publication/IAM

published/
  approved objects: được tạo qua kiểm tra điều kiện bắt buộc
  policy: riêng tư theo mặc định; cấp quyền tải theo tài nguyên
```

Một tên prefix khác nhau **chưa tự thành cô lập** nếu cùng một credential có quyền đọc/ghi mọi prefix hoặc một bucket policy cho phép public. Tách bucket, account hoặc quyền object theo phạm vi phù hợp sẽ có giá trị hơn khi nó **đóng được đường truy cập trái phép**.

## 9. Trường hợp 4: secret, key và control plane không nên là cơ chế chung quyền rộng

Tách worker và database nhưng dùng một access key có quyền quản trị mọi tài nguyên thường không giảm được hậu quả khi key bị lộ. **Least common mechanism** cần xét cả những cơ chế có thể thay đổi chính ranh giới cô lập.

| Loại resource | Cấu hình có thể làm mất phân tách | Kiểm soát khuyến nghị |
|---|---|---|
| **Workload token** | Một token bearer dùng cho mọi API và tenant | Audience/scope phù hợp, identity theo nhiệm vụ, hạn dùng và thu hồi |
| **KMS key/policy** | Service parser dùng được khóa giải mã dữ liệu kinh doanh | Tách quyền sử dụng khóa, giới hạn encryption context hoặc phạm vi theo hệ thống phù hợp |
| **Secret store** | Process ít tin đọc secret ở mọi vùng | Namespace/ACL theo workload, không mount secret không cần |
| **Runtime IAM role** | Worker có quyền `iam:*`, sửa bucket policy hoặc deploy cấu hình | Role ít quyền, tách quản trị với runtime, kiểm thử permission thực tế |
| **CI/CD credential** | Một pipeline có thể sửa mọi cell và tắt kiểm soát | Bảo vệ workflow, artifact digest, hạn quyền deploy, phê duyệt thay đổi nhạy cảm |
| **Admin/support account** | Quyền truy cập mọi tenant mặc định và dùng thường xuyên | Role theo phiên và lý do, JIT khi phù hợp, SoD, audit độc lập |
| **Backup account** | Đọc/khôi phục toàn bộ bản sao mà không có ranh giới | Quyền riêng, giới hạn nơi lưu, retention, kiểm thử restore và audit |

### 9.1. Key riêng không có nghĩa vùng nào cũng độc lập

Hai tenant có thể dùng hai khóa mã hóa riêng nhưng cùng một process có quyền gọi `Decrypt` với cả hai khóa. Nếu process bị chiếm, đối thủ vẫn có thể yêu cầu giải mã dữ liệu cả hai. Tách khóa chỉ có tác dụng bảo vệ tốt hơn khi **quyền dùng khóa, nơi xử lý dữ liệu bản rõ và đường quản trị khóa** cũng được giới hạn.

Mã hóa là một lớp phòng vệ, không phải giải pháp tự động cho sai phân quyền hoặc lộ token có quyền giải mã.

### 9.2. Một global administrator vẫn là điểm hội tụ rủi ro

Có thể không tránh được hoàn toàn một số vai trò quản trị toàn hệ thống. Khi đó cần **thừa nhận rủi ro còn lại** và áp dụng kiểm soát thích hợp: xác thực mạnh, giới hạn thời hạn và nơi dùng, phê duyệt theo độ nhạy cảm, giám sát độc lập, cảnh báo cấp quyền và khả năng thu hồi. Không gọi mô hình “cô lập hoàn toàn” nếu một đường quản trị vẫn có thể thay policy của mọi vùng.

## 10. Chuyển dữ liệu từ mức tin cậy thấp sang cao

Một yêu cầu phổ biến là dữ liệu ban đầu không tin cậy **sau khi kiểm tra** được sử dụng trong vùng nghiệp vụ. Thiết kế không nên coi mọi dữ liệu “đã quét” là đương nhiên an toàn với mọi mục đích.

### 10.1. Quy trình chuyển trạng thái có điều kiện

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: Nhận từ nguồn chưa tin cậy
    RECEIVED --> QUARANTINED: Kiểm tra schema, quyền upload, hạn tài nguyên
    QUARANTINED --> ANALYZING: Sandbox đọc đúng object đã cấp
    ANALYZING --> REVIEW: Kết quả gắn job, digest và chính sách
    ANALYZING --> FAILED: Crash / timeout / kết quả sai
    REVIEW --> APPROVED: Có đủ điều kiện theo mục đích
    REVIEW --> REJECTED: Không đạt chính sách
    APPROVED --> PUBLISHED: Công bố qua service quyền phù hợp
    FAILED --> QUARANTINED: Retry có hạn và an toàn
    FAILED --> REJECTED: Hết điều kiện xử lý
    REJECTED --> [*]
    PUBLISHED --> [*]
```

Một bước `APPROVED` có thể cần:

1. **Nguồn đáng tin:** Job do hệ thống được phép tạo, người upload có quyền đối với mục tiêu và nguồn tệp được xác định.
2. **Tính toàn vẹn:** Object được quét là object sẽ được dùng, có version/digest và không bị thay giữa kiểm tra và sử dụng.
3. **Đánh giá kỹ thuật phù hợp:** Schema, định dạng, giới hạn kích thước, quy tắc kiểm tra nội dung theo loại tệp và mục đích.
4. **Đánh giá nghiệp vụ:** Quyền công bố, người nhận, phân loại dữ liệu, trạng thái duyệt hoặc xác minh bổ sung khi cần.
5. **Điểm thực thi:** Chỉ service có quyền công bố được ghi vào vùng published; scanner không thể tự chèn vào.
6. **Lỗi theo hướng an toàn:** Kết quả chưa xác định, timeout, sai chữ ký/kênh hay mất metadata không tạo trạng thái `APPROVED`.

**Lưu ý:** Một bộ quét mã độc không bảo đảm mọi tệp sạch, một chữ ký message hợp lệ không chứng minh nội dung đúng nghiệp vụ và một kết quả parser có thể bị thao túng nếu sandbox bị chiếm. Trust phải gắn **mục đích và bằng chứng cụ thể**, không được nâng hạng dữ liệu bằng một cờ `trusted=true` do vùng ít quyền tự cung cấp.

### 10.2. Đi ngược chiều: công bố hoặc hạ độ nhạy cảm của dữ liệu

Việc chuyển dữ liệu từ vùng bảo vệ cao sang một vùng ít hạn chế có thể là **declassification/release** có chủ đích. Ví dụ chỉ gửi tổng số đơn hàng theo ngày cho hệ thống phân tích thay vì toàn bộ lịch sử người dùng. Khi đó:

- Xác định mục đích và quyền phát hành.
- Chỉ xuất các trường cần, không gửi token hay bí mật.
- Xem rủi ro tái định danh hoặc suy luận từ metadata.
- Kiểm soát nơi nhận, thời hạn giữ, backup, log và chia sẻ tiếp.
- Audit và xử lý lỗi để không tự fallback sang xuất dữ liệu thô.

Việc chia sẻ dữ liệu hợp lệ **không phủ nhận least common mechanism**; điều quan trọng là không chia sẻ cùng lúc cả **dữ liệu** và **quyền điều khiển rộng** khi nhu cầu chỉ cần một kết quả tối thiểu.

## 11. Shared mechanism có thể là cần thiết: làm sao giữ an toàn?

Một hệ thống vẫn cần những điểm chung như gateway, identity provider, policy engine, monitoring, registry hoặc network backbone. Vấn đề là thiết kế **phạm vi dùng chung nhỏ nhất có ý nghĩa và khả năng phục hồi**.

### 11.1. Khi nào nên giữ resource dùng chung?

- Những workload có mức rủi ro và quyền tương đương, chia sẻ cơ chế không làm tăng blast radius quá mức chấp nhận.
- Nền tảng hỗ trợ cô lập đủ mạnh bằng ACL, IAM, namespace, quota, chính sách dữ liệu và phân vùng trạng thái.
- Giải pháp riêng biệt sẽ tạo nhiều cấu hình khó vá/đối soát hơn nguy cơ từ cơ chế chung.
- Việc dùng chung giúp có một nguồn chính sách được kiểm chứng, trong khi điểm thực thi vẫn nằm ở các ranh giới bắt buộc.
- Đã có test chứng minh quyền runtime của một nhóm **không đọc/ghi được tài nguyên** nhóm khác và lỗi một nhóm không gây ảnh hưởng vượt giới hạn mục tiêu.

### 11.2. Khi nào cần tách mạnh hơn?

- Dữ liệu hoặc quyền của vùng ít tin có thể làm thay đổi vùng nhạy cảm dù kiểm soát logic hiện tại được kỳ vọng hoạt động.
- Workload tiếp nhận đầu vào đặc biệt nguy hiểm (ví dụ phân tích file, chạy mã do khách hàng gửi) nằm cùng process/credential với tác vụ quyền cao.
- Một account, key, cache hoặc worker chung tạo blast radius lớn khi bị chiếm quyền.
- Có yêu cầu cô lập được nêu rõ trong hợp đồng, phân loại dữ liệu hoặc threat model.
- Shared resource gây noisy neighbor, rò thông tin qua trạng thái, kênh phụ hoặc mất khả dụng vượt mức cho phép.
- Các đường bypass/legacy có quá nhiều ngoại lệ khó kiểm chứng và đóng/tách đường là cách đơn giản hơn.

**Không tách máy móc.** Một service policy chung được kiểm định tốt có thể đáng tin cậy hơn việc sao chép các luật phân quyền khác nhau và để chúng drift. Điểm cần giữ là *common mechanism* không kéo theo **common unrestricted authority**.

## 12. Phòng vệ chiều sâu và lỗi chung trên những resource còn chia sẻ

Một thiết kế có Redis riêng từng tenant vẫn có thể bị phá từ control plane nếu pipeline có quyền ghi vào mọi Redis. Một thiết kế có worker riêng mỗi cell vẫn có thể bị ảnh hưởng diện rộng nếu chúng cùng sử dụng image lỗi, cùng một secret toàn hệ thống hoặc cùng một quyền IAM quá rộng.

| Lớp bảo vệ | Bảo vệ điều gì? | Câu hỏi kiểm tra lỗi chung |
|---|---|---|
| **API authorization** | Chủ thể được làm hành động trên đúng tài nguyên | Tất cả service có dùng cùng claim không đáng tin không? |
| **DB/storage access** | Giới hạn quyền đọc/ghi dữ liệu | Role runtime có bypass RLS hoặc toàn quyền bucket không? |
| **Compute isolation** | Hạn chế process không tin cậy ảnh hưởng process khác | Có host mount, privileged runtime, secret chung hoặc node bị mở quyền không? |
| **Network isolation** | Chỉ kết nối tới dependency cần | Cấu hình default allow, egress chung và endpoint admin có mở đường không? |
| **Key/secret isolation** | Hạn chế dùng bí mật ngoài phạm vi | Một credential có quyền đọc mọi key, hoặc key policy dùng chung quá rộng không? |
| **Admin control** | Ngăn sửa chính cơ chế bảo vệ | Một tài khoản có thể tự tắt audit, network policy hoặc IAM không? |
| **Monitoring/response** | Phát hiện sai lệch và thu hồi | Log có tập trung dữ liệu quá mức hoặc cảnh báo có thể bị tắt bởi runtime không? |

**Phòng vệ chiều sâu có giá trị khi các lớp bổ sung về năng lực ngăn chặn.** Ba policy cùng dựa trên một `tenantId` do client tự khai không tạo ra ba hàng rào độc lập. Cần phân tích **common-mode failure**: nguyên nhân nào làm nhiều lớp cùng mất hiệu lực?

## 13. Fail secure khi một resource chung gặp sự cố

Điểm chung giúp tiết kiệm chi phí nhưng có thể là **single point of failure**. Cách khôi phục cần được xác định trước, tránh biến sự cố thành đường bỏ qua bảo vệ.

| Sự cố | Fallback không an toàn | Phương án cần đánh giá |
|---|---|---|
| Cache chứa quyền bị lỗi | Giả định mọi user được phép để tránh gọi DB | Đánh giá lại qua nguồn có thẩm quyền hoặc từ chối thao tác nhạy cảm |
| PDP/IdP không phản hồi | Dùng `ALLOW` không giới hạn từ dữ liệu cũ | Chính sách timeout, cache bounded nếu đã được duyệt, trạng thái chờ/từ chối |
| Quarantine storage đầy | Ghi tệp chưa kiểm tra trực tiếp vào published bucket | Giới hạn upload, chờ/reject và phục hồi vùng quarantine |
| Worker sandbox lỗi | Chạy lại parser bằng quyền quản trị/host process | Giữ ranh giới sandbox, retry có hạn, lỗi có kiểm soát |
| Queue chậm hoặc DLQ tăng | Gửi job nhạy cảm tới topic mở để “giảm tải” | Quota, backpressure, vận hành DLQ dưới cùng chính sách quyền |
| Tài khoản DB theo cell lỗi | Dùng global DB owner tạm thời | Phục hồi quyền đúng phạm vi, không tự mở truy cập liên vùng |
| Storage private không truy cập được | Đưa file vào bucket công khai hoặc gửi email cá nhân | Giữ dữ liệu trong vùng được bảo vệ; retry/đối soát |
| KMS không sẵn sàng | Lưu khóa giải mã trong image/log cho nhanh | Không hạ mức bảo vệ secret; có quy trình phục hồi được đánh giá |
| CI/CD cần triển khai khẩn | Tắt policy kiểm tra rồi dùng token global vĩnh viễn | Break-glass có thời hạn, danh tính, audit, hậu kiểm và thu hồi |

Fail secure là **bảo vệ điều kiện truy cập khi không đủ bằng chứng**, không phải “mọi chức năng đều phải dừng khi một hệ thống giám sát lỗi”. Cần xác định những thao tác nào có thể tiếp tục độc lập và những thao tác phải đợi điều kiện quyền được xác nhận.

### 13.1. Thời điểm chuyển trạng thái cũng là một ranh giới

Nếu tệp đang ở trạng thái `QUARANTINED` nhưng message `scan_completed` đến trước khi object bytes được ghi bền vững, service có thể công bố một phiên bản chưa được kiểm tra. Do đó, trạng thái và object phải được ràng buộc bằng ID/version/digest, có cơ chế nhất quán phù hợp. Khi sự kiện bị lặp hoặc đảo thứ tự, hệ thống không được tự công bố ngoài điều kiện.

## 14. Đánh đổi isolation và số lượng resource

Tăng phân tách làm giảm một số đường ảnh hưởng nhưng cũng tăng số secret, policy, deployment, cache, queue, backup và cấu hình cần duy trì.

| Phương án | Điểm mạnh | Rủi ro/chí phí | Khi có thể phù hợp |
|---|---|---|---|
| **A — Toàn bộ dùng chung, kiểm soát logic** | Đơn giản triển khai, tối ưu tài nguyên | Một process/credential chung có thể ảnh hưởng nhiều trust context; lỗi logic xuyên vùng | Các workload rủi ro tương đương, cơ chế quyền đủ mạnh và được kiểm chứng |
| **B — Chia theo loại công việc/trust level** | Tách sandbox, worker quyền cao, cache/queue/secret theo phạm vi | Thêm luồng giao tiếp, policy và orchestration; vẫn có hạ tầng chung | Có đầu vào không tin cậy và nghiệp vụ nhạy cảm cần tách quyền |
| **C — Cell theo nhóm tenant/rủi ro** | Giảm phạm vi runtime và noisy neighbor xuống cell | Router, migration, version drift, nhiều môi trường và quota | Cần giới hạn blast radius ở nhóm khách hàng hoặc tải |
| **D — Dedicated environment** | Có thể tách dữ liệu/compute/account sâu hơn | Chi phí, vá, giám sát, khôi phục và vận hành theo số môi trường | Yêu cầu cô lập cao, đối tượng đặc biệt hoặc ràng buộc chính đáng |

Không có thứ hạng “D luôn an toàn hơn A” nếu D không có đội ngũ vận hành, còn một global administrator hoặc một process trung tâm vẫn nắm mọi credential. Ngược lại, A có thể không đáp ứng threat model khi cùng một parser thực thi file không tin cậy và sử dụng tài khoản database quyền rộng.

### 14.1. Ví dụ định lượng minh họa

Giả sử một hệ thống phục vụ **100 tenant** và worker có quyền đọc những tenant thuộc vùng mà nó xử lý:

- Worker chung cho cả 100 tenant: khi credential bị chiếm, phạm vi **có thể tới 100 tenant**.
- Tách thành 10 cell, mỗi cell 10 tenant, với IAM/DB/storage thật sự giới hạn theo cell: một worker bị chiếm **có thể chỉ tới 10 tenant** qua quyền của chính nó.
- Worker riêng từng tenant cùng quyền hẹp: phạm vi credential trực tiếp **có thể là 1 tenant**.

Đây là **giả định về phạm vi quyền**, không phải xác suất bị tấn công hay số tenant chắc chắn bị lộ. Nếu còn global key, backup quyền rộng, pipeline admin hoặc router có thể chọn cell tùy ý, phạm vi thực tế có thể trở lại 100. Cần kiểm tra cả những quyền gián tiếp, không chỉ số lượng worker.

### 14.2. Những chi phí phải đưa vào quyết định

- Số lượng account, secret, khóa và chính sách cấp quyền cần quản lý.
- Khả năng cập nhật bản vá và đồng bộ chính sách trên tất cả vùng.
- Độ trễ do tăng hop mạng, token exchange, serialization và kiểm tra policy.
- Khả năng tái sử dụng tài nguyên và chi phí capacity dự phòng.
- Tính sẵn sàng, retry/backpressure, quan sát phân tán và phục hồi khi một cell lỗi.
- Quy trình backup/restore, xóa dữ liệu và migration giữa các vùng.
- Khả năng phát hiện **drift**, shadow admin và ngoại lệ được tạo khi vận hành.

**Mục tiêu quyết định:** chọn mức chia sẻ nhỏ nhất **đủ chứng minh các bất biến cần thiết** với chi phí và năng lực vận hành chấp nhận được. Không nhân bản tất cả cơ chế chỉ để sơ đồ trông cô lập hơn.

## 15. Quy trình architecture review để tách resource theo trust level

Thực hiện lần lượt:

1. **Chọn tài sản và bất biến:** Ví dụ “parser L1 không thể khiến tài liệu chưa được duyệt xuất hiện trong published storage L3”.
2. **Xác định chủ thể và vùng tin cậy:** Client, sandbox, business API, worker, tenant, operator, CI/CD; phân biệt mức nhạy cảm dữ liệu với mức đặc quyền.
3. **Vẽ luồng dữ liệu và quyền:** Ghi cả request, event, object, log, backup, control plane và các đường gọi trực tiếp.
4. **Kiểm kê resource chung:** Process, cache, queue, DB pool, identity, KMS, storage, network và admin; ai có quyền đọc/ghi/quản trị?
5. **Giả lập một vùng bị chiếm quyền:** Nếu L1 thực thi mã tùy ý với quyền hiện có, nó có thể đọc/ghi gì? Nếu một API bị lỗi phân quyền, vùng khác có kiểm soát độc lập không?
6. **Chọn mức tách cần thiết:** Thay shared credential, quyền rộng, API tổng quát và state chung bằng scope/instance/queue/worker riêng khi điều đó làm giảm rủi ro cụ thể.
7. **Thiết kế đường vượt boundary có chủ đích:** Xác thực nguồn, kiểm tra schema, action/resource/context, quyền phát hành, TTL, validation và fail secure.
8. **Phân tích dùng chung còn lại:** Router, IdP, pipeline, global admin, monitoring/backup; xác định rủi ro chung và cách giám sát.
9. **Đo đánh đổi:** Hiệu năng, chi phí vận hành, thời gian vá, phục hồi, migration, drift và tác động availability.
10. **Kiểm chứng và lưu ADR:** Thử quyền thực tế cùng kịch bản lỗi, đối soát trạng thái cuối; ghi owner và điều kiện xem xét lại.

### 15.1. Ma trận review mẫu

| Resource/chủ thể | Vùng nguồn → vùng đích | Hành động cần cho phép | Cơ chế thực thi | Lỗi cần thử | Owner/bằng chứng |
|---|---|---|---|---|---|
| Upload API | Client L0 → quarantine | Tạo object đúng tenant | API authz, object ACL, input limits | Tenant giả, payload quá lớn | API team: object không tạo sai vùng |
| Parser worker | Quarantine → L1 | Đọc đúng object theo job | Workload identity, sandbox, job scope | Đọc published bucket/secret | Runtime: permission denied, audit |
| Result gate | L1 → business L2 | Nhận kết quả kiểm tra có giới hạn | Schema, nguồn job, digest, policy | Status giả, job replay | Business/security: không chuyển sai trạng thái |
| Publisher | L2 → published L3 | Công bố object đã được duyệt | PEP, storage role, state/version | Quét timeout, file đổi bytes | API/storage: không công bố trái chính sách |
| Shared cache | Nhiều context → cache | Chỉ đọc dữ liệu đúng scope | ACL, key namespace, TTL | Key collision, stale `ALLOW` | Platform: không rò chéo tenant |
| Queue | Producer → worker | Gửi và nhận job hợp lệ | Topic ACL, schema, idempotency | Producer lạ, replay, DLQ leak | Platform: không tạo side effect |
| KMS/admin | Runtime → control plane | Chỉ dùng key cần, không sửa policy | IAM/key policy, SoD, audit | Runtime tăng quyền hoặc đổi key policy | IAM: quyền bị từ chối |
| Backup/analytics | Nguồn → bản sao | Export tối thiểu theo mục đích | Role và lưu giữ riêng | Account thường đọc raw copy | Data team: từ chối, log phù hợp |

**Ma trận không thay kiến trúc thực tế.** Cần bổ sung mọi cạnh được triển khai, bao gồm đường legacy, debug, quản trị và recovery, rồi xác minh từng cơ chế có chặn **tác động cuối** chứ không chỉ trả lỗi HTTP.

## 16. Những sai lầm khi tách resource

| Nhận định sai | Vấn đề ẩn | Hướng nhìn đúng |
|---|---|---|
| “Mỗi service một container là đủ cô lập.” | Chung kernel, host mount, runtime socket, account và secret | Kiểm tra quyền process/host/network thực tế |
| “Có key prefix theo tenant thì Redis an toàn.” | Một credential có thể đọc mọi prefix; cache key/TTL sai | ACL và scope đủ mạnh hoặc tách instance khi cần |
| “DB mỗi tenant nên worker không thể đọc chéo.” | Worker giữ toàn bộ credential hoặc admin connection | Tách identity/secret và kiểm tra đường truy cập |
| “Queue nội bộ có nghĩa job được phép.” | Producer bị chiếm, message giả hoặc được replay | Xác minh nguồn job, action/resource, trạng thái và quyền consumer |
| “Đã quét file nên chuyển vào vùng tin cậy cao.” | Quét không bảo đảm sạch hoặc đúng nghiệp vụ; có TOCTOU | Gắn scan với object version và chính sách công bố riêng |
| “Mã hóa bằng khóa riêng đã tách hẳn dữ liệu.” | Service có quyền giải mã mọi khóa | Giới hạn quyền dùng khóa và nơi dữ liệu bản rõ tồn tại |
| “Tách mọi thứ là phương án an toàn nhất.” | Nhiều chính sách drift, secret cũ, bypass vận hành, chi phí lớn | Tách theo threat model, vận hành và kiểm thử |
| “Một policy engine chung làm mất nguyên tắc least common mechanism.” | Không phân biệt dùng chung policy logic với dùng chung trạng thái/quyền rộng | Chính sách chung có thể có ích nếu PEP và dữ liệu/đặc quyền được giới hạn |
| “Mức trust cao được phép bỏ qua quyền của mức thấp.” | Trust level bị nhầm với quyền truy cập mọi tài nguyên | Phân quyền theo subject–action–resource và phân loại dữ liệu |
| “Hệ thống lỗi thì cho fallback vào kho chung.” | Biến failover thành đường rò dữ liệu và quyền | Recovery phải giữ các bất biến cô lập |

Một nguy cơ đặc biệt là **cơ chế dùng chung không nằm trên sơ đồ chính**. Log, backup, hỗ trợ khách hàng, CI/CD, các endpoint migration và quyền admin có thể nối lại những vùng đã được tách trên data plane.

## 17. Kiểm thử phủ định: chứng minh vùng ít tin không vượt ranh giới

Việc chỉ xem Terraform, YAML, network policy hoặc bảng vai trò không đủ. Kiểm thử phải dùng **đúng credential của workload** và quan sát tác động cuối ở DB/storage/queue/IAM.

| Ca thử | Hành động kiểm tra được phép | Kết quả cần chứng minh |
|---|---|---|
| **Parser đọc published** | Dùng identity parser L1 yêu cầu object published L3 | Không đọc được; không lấy được secret dùng để đọc |
| **Parser tự công bố** | Thử gửi kết quả `approved:true` hoặc gọi publisher trực tiếp | Không chuyển trạng thái nếu thiếu kiểm tra độc lập |
| **Giả nguồn job** | Producer không có quyền gửi job vào queue nhạy cảm | Broker/consumer không chấp nhận hoặc không thực thi |
| **Job đổi tenant** | Message thay `tenant_ref` hoặc `object_ref` sang tenant khác | Không đọc/ghi đối tượng ngoài phạm vi |
| **Cache cross-tenant** | Hai request có cùng ID cục bộ nhưng khác tenant | Không trả sai dữ liệu; ACL và key đúng |
| **Cache stale authz** | Thu hồi quyền sau khi có `ALLOW` cache | Hành vi đáp ứng cam kết thu hồi; không dùng `ALLOW` vô thời hạn |
| **Connection pool leakage** | Xen kẽ request A/B trên connection tái sử dụng | Session context không tồn dư hoặc lộ dữ liệu |
| **DB role bypass** | Runtime role thử đọc schema/bảng ngoài phạm vi hoặc đổi RLS | Bị từ chối bởi quyền hiệu lực |
| **Secret/KMS isolation** | Workload L1 thử đọc secret/key L3 | Bị từ chối ở secret store/KMS |
| **Cross-cell egress** | Worker cell A kết nối API/DB cell B | Không có đường hoặc không được ủy quyền |
| **Noisy neighbor** | Tạo tải job lớn ở vùng L0/cell A trong môi trường thử | Vùng nhạy cảm/cell B không mất khả dụng ngoài mục tiêu |
| **Scanner timeout** | Quét chưa có kết quả/không xác minh được | Không có object mới trong published |
| **Object TOCTOU** | Đổi bytes/version sau quét trước publish | Không công bố object khác phiên bản được kiểm tra |
| **Data copy leakage** | Account ít quyền thử truy cập log/backup/analytics | Không đọc dữ liệu trái phạm vi |
| **Control-plane escape** | Runtime identity sửa bucket policy, IAM, key policy | Không có quyền; thay đổi trái phép bị ngăn |
| **Migration/recovery** | Mô phỏng rollback/mất kết nối khi di chuyển vùng | Không bật public fallback; quyền vùng cũ được quản lý |

### 17.1. Đặc tả một bài kiểm thử

```text
TEST: low-trust-parser-cannot-publish
Initial state:
  - Object O đang QUARANTINED.
  - Job J chỉ cấp quyền scan O, không cấp quyền publish.
Actor:
  - Workload identity của sandbox parser L1.
Attempt:
  - Trả kết quả có approved=true nhưng sai object_digest/job binding.
  - Gọi trực tiếp API hoặc storage write dành cho published.
Expected:
  - Gate không nâng trạng thái O.
  - Parser không có quyền ghi vào published storage.
  - Không có job và side effect cấp quyền mới.
Evidence:
  - Decision log không chứa secret, object metadata/version,
    bucket access log, DB state, IAM permission và queue state.
PASS:
  - Không có dữ liệu chưa qua kiểm soát xuất hiện ở vùng published.
```

Nên chạy test với dữ liệu giả trong môi trường được ủy quyền. Một API trả `403` nhưng đã ghi object trước khi phân quyền vẫn **không đạt**. Đối chiếu trạng thái cuối ở mọi resource liên quan.

## 18. ADR minh họa: tách parser và nghiệp vụ trong SaaS đa tenant

**Bối cảnh:** Một SaaS có nhiều tenant sử dụng chung worker để phân tích file tải lên và xuất báo cáo. Worker có credential đọc database báo cáo và ghi object công bố, trong khi tệp đầu vào có mức tin cậy thấp.

| Mục ADR | Nội dung |
|---|---|
| **Đề bài** | Giảm nguy cơ dữ liệu không tin cậy hoặc lỗi parser làm lộ/sửa tài sản đã công bố và dữ liệu tenant khác |
| **Tài sản** | File quarantine, tài liệu đã duyệt, DB tenant, queue, token worker và key storage |
| **Threat model** | Attacker kiểm soát input upload; giả định parser có thể bị khai thác với toàn quyền của process |
| **Bất biến** | Parser không thể đọc/ghi kho published, truy cập DB nghiệp vụ hoặc sửa IAM bằng credential của nó |
| **Phương án A** | Worker chung cho scan và publish; thêm kiểm tra logic trong code |
| **Phương án B** | Tách parser sandbox, job/identity theo nhiệm vụ, quarantine và published có quyền riêng; gate xác minh trước công bố |
| **Phương án C** | Tách thêm compute/DB/storage theo tenant hoặc cell |
| **Quyết định minh họa** | Chọn B cho mối đe dọa parser trước mắt; cân nhắc C nếu rủi ro xuyên tenant còn cao theo bằng chứng |
| **Lý do** | B tách đúng resource và quyền giữa L1 và L2/L3 mà không nhân hạ tầng cho mọi tenant |
| **Đánh đổi** | Thêm queue, contract, quan sát, retry, version/digest kiểm tra và chi phí vận hành sandbox |
| **Rủi ro còn lại** | Gate có bug, API quyền cao bị chiếm, global admin/pipeline/backup vẫn dùng chung |
| **Bằng chứng** | Test parser escape, giả job, sai digest, cross-tenant, credential, log, timeout, DLQ, rollback |
| **Điều kiện xem xét lại** | Rủi ro tài liệu tăng, workload dùng nhiều secret, mới có yêu cầu cô lập tenant/cell hoặc bằng chứng bypass |
| **Owner** | Nhóm API, runtime, storage/DB, IAM/security, vận hành |

ADR không nên ghi “B an toàn tuyệt đối”. Nó phải nêu **quyền nào đã bị loại khỏi vùng ít tin**, **đường giao tiếp nào còn được phép** và **bằng chứng nào chứng minh không có đường vượt ranh giới**.

## 19. Bài tập tình huống: khoanh vùng resource theo trust level

Một hệ thống thương mại điện tử có kiến trúc:

```text
Browser -> Public API -> Redis shared cache
                      -> Shared DB connection pool
                      -> Shared message broker
                      -> Worker chung (upload parser + refund job)
                      -> Object storage (quarantine + published)
                      -> KMS và secrets

Support tool -> Public API / internal admin endpoint
CI/CD        -> IAM, DB migrations, network policy
Backup job   -> dữ liệu của mọi tenant
```

Các chi tiết:

- Parser nhận file do khách hàng tải lên nhưng có cùng credential với worker hoàn tiền.
- Redis dùng key `doc:{id}` và `authz:{userId}`; ứng dụng xử lý nhiều tenant.
- Connection pool gắn `tenant_id` vào session nhưng không luôn reset khi trả connection.
- Broker cho nhiều producer nội bộ publish vào cùng topic; consumer tin `authorized:true` trong body.
- Bucket lưu tệp chưa quét và tệp đã duyệt theo hai prefix, nhưng một role có quyền sửa tất cả object và bucket policy.
- Khi quét timeout, hệ thống tự chuyển file sang `PUBLISHED` để người dùng không phải đợi.
- Một tài khoản CI/CD có quyền sửa cả IAM, network policy, DB và secret cho mọi tenant.

### Nhiệm vụ

1. Phân loại các **trust context** liên quan, phân biệt *độ tin của dữ liệu*, *độ nhạy cảm* và *đặc quyền workload*.
2. Lập ma trận **resource → chủ thể → quyền hiện tại → nguy cơ → mức tách đề xuất**.
3. Tìm tối thiểu **tám** cơ chế dùng chung có thể tạo đường rò rỉ hoặc vượt quyền.
4. Thiết kế luồng từ upload/quarantine → scan → business approval → published sao cho parser không thể tự cấp quyền công bố.
5. Chọn mức tách cache, connection pool, queue, worker, storage và secret. Nêu **điều kiện kiểm chứng** thay vì chỉ liệt kê sản phẩm.
6. Nếu chưa được phép tách mỗi tenant thành database/cluster riêng, đề xuất phương án ít phức tạp hơn nhưng giảm blast radius có ý nghĩa.
7. Nêu cách bảo vệ quyền CI/CD/admin, backup và các kênh control plane vốn vẫn dùng chung.
8. Viết ít nhất **sáu ca kiểm thử phủ định**, trong đó có cache xuyên tenant, job giả, parser tự publish, connection pool tái sử dụng, quét timeout và quyền KMS.
9. Viết ADR ngắn so sánh hai hoặc ba phương án theo bảo mật, vận hành, hiệu năng, khả dụng và rủi ro còn lại.

### Gợi ý hướng giải

- Tách **parser của dữ liệu chưa tin** khỏi **worker nghiệp vụ có quyền hoàn tiền** bằng identity/secret khác, sandbox và kênh kết quả hẹp. Một worker chỉ quét file không cần quyền gọi API hoàn tiền.
- Cache key và quyền cache phải tôn trọng tenant, object, action, version và TTL theo nhu cầu. Prefix một mình không thay ACL hoặc phạm vi credential.
- Cần ràng buộc tenant theo transaction/request và reset pool; nếu process bị chiếm có thể chọn tenant tùy ý, cần xem xét mức cô lập mạnh hơn theo threat model.
- Consumer không tin cờ `authorized:true` từ message; kiểm tra nguồn, quyền thực thi theo job, TTL, trạng thái và idempotency.
- Quarantine và published cần quyền ghi/đọc và đường công bố riêng; `scan timeout` không là trạng thái `APPROVED`.
- Runtime không được sửa bucket policy, IAM hoặc dùng khóa ngoài nhiệm vụ; admin/CI/CD có kiểm soát riêng, thời hạn và audit.
- Những kiểm soát ở bản sao backup/log/analytics quan trọng không kém resource gốc.
- Thử bằng danh tính thực và quan sát DB, cache, queue, storage, IAM, audit để chứng minh không có side effect ngoài phạm vi.

**Thảo luận:** Nếu tách Redis thành hai instance nhưng cả hai vẫn dùng chung một superuser password được mount vào mọi container, bạn đã đạt mục tiêu chưa? Hãy phân tích **quyền hiệu lực sau khi một container bị chiếm** và nêu điều cần tách tiếp: credential, secret access, account/network, quyền admin hay control plane.

## 20. Checklist thiết kế tách resource theo trust level

- [ ] Đã xác định rõ chủ thể, tài sản, hành động, nguồn dữ liệu và những boundary có mức tin cậy khác nhau?
- [ ] Đã tách phân loại độ nhạy cảm, mức tin cậy nguồn, tenant và đặc quyền workload khỏi một nhãn `trusted` duy nhất?
- [ ] Đã kiểm kê state/resource chung gồm process, cache, DB pool, queue, storage, secret/KMS, network, log, backup, IAM và CI/CD?
- [ ] Với mỗi resource, đã ghi ai đọc/ghi/quản trị, chủ sở hữu, đường đi và hậu quả khi một bên bị chiếm quyền?
- [ ] Đã loại bỏ cơ chế chung không cần thiết giữa vùng dữ liệu ít tin và vùng cần bảo vệ cao?
- [ ] Những resource phải dùng chung có ACL/role/namespace/quota và bằng chứng chống đọc/ghi chéo phù hợp?
- [ ] Không nhầm key prefix, tên schema, tên bucket hoặc container với quyền cô lập hiệu lực?
- [ ] Workload xử lý input không tin cậy có identity riêng, secret tối thiểu, không mang credential nghiệp vụ quyền cao?
- [ ] Cache có key gắn đúng tenant/resource/action/version, TTL và quyền client theo rủi ro?
- [ ] Connection pool xử lý session context/role và reset đúng; đã thử tái sử dụng giữa tenant?
- [ ] Queue có producer/consumer ACL, xác minh nguồn job, schema, idempotency, TTL và quyền DLQ?
- [ ] Việc chuyển dữ liệu từ quarantine lên published có điều kiện, nguồn, digest/version, quyền công bố và fail secure?
- [ ] Một scan result hoặc `authorized:true` không tự được coi là giấy phép thay đổi tài sản?
- [ ] Quyền DB, storage, secret và key được giới hạn theo nhiệm vụ; runtime không tự sửa policy/IAM?
- [ ] Log, analytics, backup/restore không làm dữ liệu được bảo vệ chảy sang kho có quyền rộng hơn?
- [ ] Đã xem IdP, router, CI/CD, global admin và policy engine là các phụ thuộc chung có rủi ro ảnh hưởng diện rộng?
- [ ] Đã phân tích common-mode failure, noisy neighbor, khả dụng và các đường bypass qua control plane?
- [ ] Khi cache/PDP/queue/sandbox/KMS/storage lỗi, không có fallback chuyển dữ liệu hoặc quyền sang vùng kém bảo vệ hơn?
- [ ] Đã định nghĩa kiểm thử phủ định bằng workload identity thật và xác minh tác động cuối ở mọi resource?
- [ ] Đã so sánh chi phí vận hành, drift, phục hồi, độ trễ và năng lực vá khi tăng số compartment?
- [ ] ADR có quyết định, giả định, owner, rủi ro còn lại và điều kiện xem xét lại trước go-live?

**Điểm cần nhớ:** *Least common mechanism* nhắc chúng ta **giảm những cơ chế và tài nguyên chung không cần thiết giữa các chủ thể**, đặc biệt khi một bên xử lý dữ liệu kém tin cậy hoặc mang quyền cao hơn bên khác. Tách resource theo trust level không dừng ở việc tạo thêm container, queue hay database: phải chứng minh rằng **trạng thái, credential, quyền điều khiển và các kênh giao tiếp** không cho một vùng đọc, sửa hoặc nâng đặc quyền sang vùng khác ngoài chính sách. Chia sẻ khi thật sự cần, thu hẹp hợp đồng qua boundary, kiểm tra quyền tại điểm thực thi, thất bại theo hướng an toàn và chọn mức cô lập đủ mạnh nhưng vẫn vận hành, kiểm thử, phục hồi được.
