# Tìm bypass trong architecture review

> **Chương:** Non-bypassability  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Phạm vi:** Thực hành phát hiện đường đi vòng qua các kiểm soát bảo mật trong lúc rà soát kiến trúc. Liên hệ **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, fail secure, ranh giới tin cậy và giảm bề mặt tấn công** trước khi hệ thống được triển khai.

## 1. Bypass trong kiến trúc nguy hiểm như thế nào?

Một nền tảng lưu tài liệu dùng gateway để xác thực và Document API để kiểm tra quyền từng tệp. Đường thông thường hoạt động tốt:

```text
Người dùng -> Gateway -> Document API (kiểm tra quyền) -> Kho tài liệu
```

Nhưng hệ thống đồng thời có một đường tải trực tiếp từ object storage, một worker dùng tài khoản có quyền đọc toàn bộ tệp và một endpoint nội bộ mà gateway không bảo vệ. Nếu các đường đó cho phép lấy nội dung mà không đáp ứng chính sách tương ứng, việc kiểm tra quyền ở đường chuẩn **không đủ để bảo vệ tài liệu**.

**Non-bypassability** là thuộc tính thiết kế theo đó chủ thể không thể thực hiện hành động trên tài sản được bảo vệ bằng cách đi vòng qua những kiểm soát bắt buộc. Một kiểm soát có thể được triển khai đúng nhưng kiến trúc vẫn không đạt non-bypassability nếu còn **đường thay thế** cho phép cùng kết quả mà bỏ qua nó.

Bypass không nhất thiết là một kỹ thuật khai thác phức tạp. Nhiều trường hợp xuất phát từ:

- Đường nội bộ hoặc công cụ quản trị được tạo “chỉ dùng khi bảo trì”.
- Worker và tác vụ nền dùng credential quá rộng so với nghiệp vụ.
- Dữ liệu xuất ra kho khác nhưng chính sách truy cập không theo kịp.
- Bước kiểm tra quyền chỉ xảy ra khi tạo tác vụ, không xảy ra lúc dùng kết quả.
- Một cờ debug, đường fallback khi sự cố hoặc cấu hình tạm thời còn hiệu lực ở production.
- Một service tin header danh tính do client tự gửi vì nghĩ gateway đã xác minh.

**Điểm đánh giá cốt lõi:** Không hỏi đơn thuần “có authentication và authorization không?”, mà hỏi **“có đường nào đạt cùng hành động bảo vệ mà không đi qua một quyết định quyền hợp lệ không?”**

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt kiểm tra ở đường chuẩn với tính non-bypassability trên toàn kiến trúc.
2. Lập bản đồ mọi đường vào **và đường ra** của một tài sản, bao gồm luồng dữ liệu, luồng điều khiển và luồng quản trị.
3. Tìm bypass qua API phụ, worker, storage/CDN, cache, credential dịch vụ, cấu hình lỗi và quyền quản trị.
4. Viết bất biến bảo mật, xây ma trận bao phủ đường truy cập và đề xuất kiểm thử phủ định trong môi trường có kiểm soát.
5. Đưa ra quyết định kiến trúc bảo đảm kiểm soát bắt buộc không bị đi vòng, nhưng không tạo thêm phụ thuộc hoặc phức tạp không cần thiết.

## 2. Non-bypassability khác complete mediation ở điểm nào?

Hai nguyên tắc liên quan chặt chẽ nhưng giải quyết những câu hỏi khác nhau:

| Khía cạnh | Complete mediation | Non-bypassability |
|---|---|---|
| **Trọng tâm** | Mỗi lần truy cập được bảo vệ phải trải qua việc thực thi quyết định quyền phù hợp. | Không tồn tại đường thay thế cho phép đạt tác động được bảo vệ mà né kiểm soát bắt buộc. |
| **Câu hỏi review** | Hành động này có được kiểm tra đúng chủ thể, đối tượng, điều kiện và thời điểm không? | Có đường nào thực hiện hành động đó mà không bị cơ chế thực thi phù hợp chặn khi trái quyền không? |
| **Lỗi điển hình** | Cache `ALLOW` quá hạn, dùng quyền đọc để xóa, không kiểm tra lại job khi điều kiện thay đổi. | Endpoint nội bộ gọi thẳng DB, URL object công khai, quyền admin trực tiếp bỏ qua workflow. |
| **Quan hệ** | Cần điểm thực thi cho những hành động có bảo vệ. | Cần bao phủ **mọi đường dẫn thực tế** đến tác động đó. |

Hai thuộc tính thường được thảo luận qua khái niệm **reference monitor**: cơ chế trung gian hóa truy cập cần được gọi trên các đường liên quan, khó bị sửa trái phép và đủ nhỏ/rõ để đánh giá. Tuy nhiên, một reference monitor không tự phát huy tác dụng nếu một đường quản trị hoặc bản sao dữ liệu không nằm trong phạm vi kiểm soát của nó.

Một yêu cầu được gateway xác thực không có nghĩa đã được **ủy quyền theo đối tượng**. Tương tự, việc có PEP (Policy Enforcement Point) không chứng minh hệ thống không có bypass: cần xem liệu mỗi đường tới dữ liệu hay thao tác đều đi qua **PEP thích hợp**, hoặc một cơ chế quyền khác thực sự tương đương với yêu cầu bảo vệ.

## 3. Cách tư duy: đích cần bảo vệ, đường đi và điểm chặn

Hãy mô hình hóa kiến trúc như một đồ thị:

- **Nút:** client, gateway, API, worker, database, object storage, CDN, công cụ quản trị, nhà cung cấp bên ngoài và các bản sao dữ liệu.
- **Cạnh:** lời gọi, truy vấn, message, thao tác đọc/ghi, liên kết tải, đồng bộ hoặc sự kiện điều khiển.
- **Tài sản/đích:** nội dung nhạy cảm, quyền đổi cấu hình, khả năng giải mã, xóa dữ liệu hoặc xuất dữ liệu hàng loạt.
- **Điểm chặn:** PEP, IAM, ACL, DB role/RLS, điều kiện ký và kiểm tra capability, phê duyệt thay đổi, sandbox hay chính sách mạng.
- **Chủ thể và quyền:** ai kiểm soát lời gọi, credential nào được dùng, khả năng gì còn tồn tại nếu một process bị chiếm quyền.

Với một tập đường từ nguồn không được phép tới tác động được bảo vệ, yêu cầu là **mỗi đường đều có kiểm soát phù hợp, và kiểm soát đó thực sự từ chối khi điều kiện không đạt**. Chỉ đếm một nút `Auth Middleware` trong sơ đồ không đủ: phải chứng minh đường qua nút đó có thực thi đúng quyền, và những đường không qua nút đó có bị chặn theo chính sách hay không.

```mermaid
flowchart TD
    U["Người dùng bên ngoài"] --> G["Gateway: xác thực"]
    G --> API["Document API: PEP theo tài liệu"]
    API --> DB[("Metadata DB")]
    API --> OBJ["Private object storage"]
    W["Worker / job nội bộ"] --> DB
    W --> OBJ
    ADM["Admin console / maintenance"] --> DB
    ADM --> OBJ
    U -. "Đường tải trực tiếp?" .-> OBJ
    API -. "URL/capability được cấp" .-> U
    DB -. "Backup / analytics copy" .-> COPY["Bản sao dữ liệu"]
```

Các cạnh nét đứt là **câu hỏi phải xác minh**, không khẳng định mọi hệ thống đều có đường đó. Khi review, cần điền chính xác dịch vụ, dữ liệu, người có thể gọi và cơ chế quyền tương ứng.

### 3.1. Ba phạm vi bắt buộc phải xét

1. **Data plane:** đường tạo, đọc, ghi, xóa, tải xuống, xuất và lưu bản sao dữ liệu.
2. **Control plane:** đường thay đổi định tuyến, chính sách, role, credential, firewall, cấu hình ứng dụng, khóa mã hóa và trạng thái service.
3. **Management/recovery plane:** đường quản trị, hỗ trợ khách hàng, backup/restore, debug, break-glass và công cụ vận hành.

Không hiếm trường hợp data plane có phân quyền tốt nhưng control plane cho một account sửa chính sách bucket thành công khai; kết quả cuối vẫn là bypass bảo vệ dữ liệu.

## 4. Bắt đầu từ bất biến, không bắt đầu từ tên sản phẩm bảo mật

Trước khi đọc sơ đồ, xác định **điều gì tuyệt đối không được xảy ra**:

| Tài sản và tác động | Bất biến bảo mật mẫu | Những đường phải bao phủ |
|---|---|---|
| Hồ sơ khách hàng đa tenant | Người tenant A không thể đọc/sửa hồ sơ tenant B khi không được ủy quyền. | UI/API, API nội bộ, worker, truy vấn DB, export, backup, liên kết tải. |
| Báo cáo doanh thu riêng tư | Chỉ chủ thể có quyền trên báo cáo cụ thể được tạo hoặc tải kết quả theo chính sách. | Tạo job, xử lý job, lưu kết quả, cấp URL, CDN/storage. |
| Khóa và secret | Service nghiệp vụ không thể đọc hoặc sửa khóa ngoài trách nhiệm. | Secret mount, KMS API, IAM, CI/CD, debug, backup. |
| Chính sách IAM production | Người tự tạo yêu cầu không được tự thay quyền quản trị mà không có kiểm soát độc lập phù hợp. | Workflow phê duyệt, CLI, console, automation, break-glass. |
| Dữ liệu chưa kiểm duyệt | Tệp chưa qua kiểm tra không được xuất hiện trong vùng công khai. | Upload, scan worker, quarantine, publish API, bucket/CDN. |

**Bất biến phải gắn hành động và đối tượng cụ thể.** “Có gateway”, “đã bật HTTPS” hoặc “dùng zero trust” không phải bằng chứng rằng dữ liệu không thể bị truy cập sai phạm vi.

Với mỗi bất biến, nêu các giả định:

```text
Asset: report của từng tenant
Invariant: không được tải report ngoài quyền hiện hành
Actors: user, report-worker, support-admin, integration-service
Entrypoints: web API, internal API, queue, CDN, storage URL, admin console
Trusted facts: user identity, report owner, tenant, action, policy version
Required enforcement: PEP theo đối tượng hoặc capability hợp lệ theo chính sách
Failure mode: DENY / UNKNOWN / ERROR / timeout không mở đường tải
Evidence: kiểm thử chéo tenant, job sửa nội dung, link lộ, đường quản trị
```

Mô tả như vậy giúp review không bị giới hạn bởi cách người thiết kế ban đầu tưởng tượng đường truy cập.

## 5. Phương pháp tìm bypass trong architecture review

Quy trình có thể thực hiện theo tám bước, mỗi bước tạo bằng chứng cụ thể.

### Bước 1 — Chọn tài sản và quyền cần bảo vệ

Không review toàn bộ hệ thống bằng câu hỏi mơ hồ “an toàn chưa?”. Chọn một tài sản, ví dụ `document-42`, và một hành động, ví dụ `document.read`, `document.export` hoặc `policy.update`. Xác định chủ thể nào được và không được thực hiện.

### Bước 2 — Liệt kê mọi nguồn gọi và tác động cuối

Liệt kê người dùng ngoài Internet, nhân viên hỗ trợ, job nền, service đối tác, tài khoản quản trị, pipeline triển khai, cơ chế sao lưu và công cụ phục hồi. Với mỗi chủ thể, xét họ có thể thực hiện hành động trực tiếp, gián tiếp hoặc lợi dụng một service có quyền cao để thực hiện thay không.

### Bước 3 — Vẽ mọi cạnh truy cập thực tế

Đọc sơ đồ deployment, luồng API và dữ liệu ở mức thiết kế do nhóm phụ trách cung cấp. Không chỉ vẽ đường `client → gateway → service`; xem queue, webhook, database trực tiếp, object storage, cache, CDN, export, bản sao và đường quản trị. Tại review, câu hỏi “nếu gateway không tồn tại, ai vẫn đọc được dữ liệu?” thường phát hiện đường phụ nhanh chóng.

### Bước 4 — Đánh dấu ranh giới tin cậy và nguồn quyết định quyền

Ở mỗi cạnh, phân biệt:

- Danh tính **người dùng cuối** với danh tính **workload** đang gọi.
- Dữ liệu do client gửi với thuộc tính từ nguồn đáng tin.
- Xác thực kênh/service với quyền theo **hành động và đối tượng**.
- Nơi tạo quyết định (PDP) với nơi thực thi chặn hành động (PEP).

Nếu một giá trị `tenantId` được dùng để phân quyền, cần biết ai có thể đặt nó, ai xác minh nó và chỗ nào ngăn chủ thể đổi nó thành tenant khác.

### Bước 5 — Tìm đường vòng

Với từng đường tới tài sản:

1. Có kiểm soát bắt buộc nào được thực thi không?
2. Ai có quyền bỏ qua, đổi cấu hình hoặc gọi thẳng thành phần phía sau?
3. Nếu một kiểm soát lỗi hoặc bị chiếm quyền, lớp tiếp theo còn giới hạn được gì?
4. Bản sao và kết quả phát sinh có giữ chính sách truy cập tương ứng không?
5. Quyền được kiểm tra có còn hiệu lực **khi hành động thực sự xảy ra** không?

### Bước 6 — Kiểm tra đường điều khiển và ngoại lệ

Không dừng ở cách gọi service. Tìm ai có thể sửa IAM, bucket policy, network policy, feature flag, route, config, quyền database, code/pipeline và cơ chế audit. Một người có thể không đọc dữ liệu trực tiếp nhưng có thể **mở quyền để đọc sau**.

### Bước 7 — Chọn biện pháp và xác định bằng chứng

Đóng đường không cần thiết; đặt kiểm soát tại đúng ranh giới; giảm quyền service; kiểm tra khả năng gọi thẳng; giới hạn capability, credential và thời hạn. Tạo ca thử chứng minh đường sai bị từ chối và nghiệp vụ hợp lệ vẫn hoạt động.

### Bước 8 — Ghi quyết định và rủi ro còn lại

Ghi ADR hoặc bảng review gồm điều kiện giả định, vị trí PEP, quyền chủ thể, cách xử lý lỗi, trade-off hiệu năng/khả dụng, owner và bằng chứng kiểm chứng. Nếu không thể loại bỏ một đường bypass có lý do nghiệp vụ, phải chỉ ra **kiểm soát thay thế có hiệu lực và rủi ro được chấp nhận**, không ghi đơn giản “đường nội bộ nên an toàn”.

## 6. Danh mục bypass cần săn tìm có hệ thống

| Nhóm bypass | Tình huống mẫu | Vì sao kiểm soát bị đi vòng? | Hướng bảo vệ |
|---|---|---|---|
| **Đường API thay thế** | Endpoint `/internal/documents/{id}` đọc dữ liệu nhưng không dùng PEP của API công khai | Cùng tài sản có hai đường với hai mức quyền | Đóng đường thừa; yêu cầu policy mapping và kiểm tra quyền tại service |
| **Service gọi trực tiếp** | Job hoặc microservice truy cập thẳng DB thay vì qua Document API | Gateway không bao phủ luồng nội bộ | Workload identity riêng, DB role/RLS phù hợp, kiểm soát theo job/tài nguyên |
| **Đường tải storage/CDN** | Object key hoặc URL kết quả có thể tải không qua API | Chính sách xuất bản không tương đương kiểm tra quyền tại API | Bucket riêng tư, capability/URL ký có phạm vi và thời hạn phù hợp |
| **Bản sao dữ liệu** | Backup, analytics, search index chứa nội dung nhạy cảm | Bản sao không chịu quyền của nguồn chính | Phân quyền kho sao, giảm dữ liệu, kiểm soát đường export/restore |
| **Credential quá rộng** | Worker có thể đọc mọi tenant khi chỉ cần một job | Đường quyền kỹ thuật rộng hơn quyền nghiệp vụ | Giới hạn scope/role, tách worker, kiểm tra quyền theo đối tượng |
| **Giả mạo ngữ cảnh** | `X-User-Id` hoặc `tenant` từ client được service tin | Xác thực danh tính bị thay bằng header tự khai | Xác minh nguồn, loại header giả, ràng buộc context |
| **Cache/quyền cũ** | `ALLOW` được dùng mãi sau khi thu hồi quyền | Tái sử dụng quyết định ngoài phạm vi/thời hạn | Khóa cache đủ ngữ cảnh, TTL, invalidation, quy định thu hồi |
| **Tác vụ bất đồng bộ** | Message `authorized: true` được worker tin sau nhiều giờ | Thời điểm thực thi không còn điều kiện đã kiểm tra | Xác thực job, kiểm tra điều kiện thực thi, idempotency |
| **Đường debug/feature flag** | Cờ `skipAuth` được bật từ config production | Bỏ kiểm tra mà không có chính sách kiểm soát | Loại đường bypass, hạn quyền config, kiểm tra khi deploy |
| **Lỗi/fallback** | PDP timeout khiến API mặc định cho qua | Trạng thái không xác định bị nâng thành `ALLOW` | Fail secure, đường phục hồi có kiểm soát |
| **Đường quản trị** | Cloud console/IAM sửa bucket policy trực tiếp | Control plane bỏ qua workflow nghiệp vụ | SoD, least privilege, JIT, audit và quản lý ngoại lệ |
| **CI/CD và cấu hình** | Thay artifact sau review, dùng pipeline chạy credential admin | Hệ thống kiểm soát chạy mã khác mã được duyệt | Bảo vệ branch/pipeline, digest, phê duyệt và quyền deploy hạn chế |

**Điểm tinh tế:** Những đường trên không mặc định đều là lỗ hổng. Một admin có thể cần sửa chính sách trong quy trình khẩn cấp; một URL ký có thể là capability hợp lệ; một worker có thể có quyền hệ thống được cấp rõ. Bypass xảy ra khi đường đó đạt tác động được bảo vệ **mà không đáp ứng chính sách hoặc kiểm soát tương ứng**.

## 7. Tình huống xuyên suốt: xuất báo cáo đa tenant

Một nền tảng quản lý dữ liệu cho hai tổ chức A và B. Người dùng A được tạo và tải báo cáo của A nhưng không được nhận dữ liệu của B. Hệ thống có:

```text
Browser -> Gateway -> Report API -> Queue -> Report Worker
                                           -> Database
                                           -> Object Storage
Browser -> Download API -> Object Storage
Browser -> CDN URL -> Object Storage
Admin console -> IAM / Bucket Policy / Database
```

Ở đường chuẩn, Report API kiểm tra người tạo có quyền `report.export` trước khi đưa job vào queue. Tuy nhiên, ba vấn đề còn tồn tại:

1. Worker tin `tenant_id` và `authorized=true` trong message mà không kiểm tra nguồn hoặc chính sách còn hiệu lực.
2. Worker dùng DB account có quyền đọc mọi tenant; kho kết quả mặc định công khai để tiện tải.
3. Người quản trị vận hành có quyền chỉnh bucket policy trực tiếp, không qua quy trình thay đổi đã kiểm soát.

### 7.1. Những đường đi bypass trong cùng một hệ thống

```mermaid
flowchart TD
    USER["User tenant A"] --> GW["Gateway"]
    GW --> API["Report API: kiểm tra report.export"]
    API --> QUEUE["Queue: job"]
    QUEUE --> WORKER["Worker"]
    WORKER --> DB[("DB đa tenant")]
    WORKER --> BUCKET["Result bucket"]
    USER --> DL["Download API: kiểm tra report.read"]
    DL --> BUCKET
    USER -. "URL tải trực tiếp?" .-> BUCKET
    INTERNAL["Internal service"] -. "Gửi job có tenant tùy ý?" .-> QUEUE
    ADMIN["Cloud / IAM admin"] -. "Đổi bucket thành public?" .-> BUCKET
    DB -. "Bản sao analytics" .-> COPY["Analytics / backups"]
```

Review không chỉ xem hình vẽ; cần trả lời với mỗi cạnh nét đứt: **ai gọi được, bằng chứng quyền nào được yêu cầu, cơ chế nào từ chối khi trái quyền và kiểm thử nào chứng minh điều đó**.

### 7.2. Bất biến cho hệ thống báo cáo

```text
R1. Người tenant A không đọc/xuất báo cáo tenant B khi thiếu quyền.
R2. Message/job không tự tạo quyền chỉ bằng trường tenant hoặc authorized.
R3. Worker không mang quyền quản trị DB hoặc quyền thay bucket public.
R4. File kết quả mới được tạo ở trạng thái riêng tư theo mặc định.
R5. Đường tải trực tiếp phải có capability hợp lệ theo chính sách.
R6. Quyền đã bị thu hồi có hiệu lực trong giới hạn thời gian đã cam kết.
R7. PDP/IdP/queue lỗi không tạo đường cấp quyền mới.
R8. Thay đổi IAM, policy kho và đường quản trị phải qua kiểm soát riêng.
```

### 7.3. Thiết kế khắc phục theo từng ranh giới

| Ranh giới | Thay đổi thiết kế | Điều phải chứng minh |
|---|---|---|
| Client → Report API | Xác thực danh tính, phân quyền theo action/report/tenant; không tin tenant tự khai | User A không enqueue báo cáo của B bằng cách đổi tham số |
| Report API → queue | Job có ID, nguồn được xác thực, phạm vi/định danh đã kiểm chứng; không mang token quyền rộng | Không gửi job giả hoặc sửa tham số thành tenant khác |
| Queue → worker | Worker xác minh job và quyền tại thời điểm thực thi theo chính sách; xử lý replay | Quyền đổi khi job chờ không làm worker xuất dữ liệu trái phép |
| Worker → DB | Role theo nhiệm vụ, truy vấn giới hạn, cơ chế bảo vệ hàng khi phù hợp | Credential worker không có quyền quản trị hoặc đọc ngoài phạm vi cho phép |
| Worker → bucket | Bucket/private namespace, quyền chỉ ghi vùng cần thiết; không cho sửa policy | Worker không thể công khai toàn bộ kho |
| User → kết quả | Download PEP hoặc capability kiểm chứng tại storage/CDN, thời hạn/thu hồi phù hợp | Biết object key không đủ để tải dữ liệu |
| Admin → control plane | Phân tách quyền quản trị, phê duyệt, cảnh báo thay đổi policy, quyền khẩn cấp có hạn | Không một account nghiệp vụ nào mở bypass một cách âm thầm |
| Nguồn → analytics/backup | Kiểm soát riêng cho dữ liệu sao, quyền đọc, retention và export | Không có bản sao dễ truy cập hơn dữ liệu gốc |

Ở đây một **tài khoản service riêng** không tự chứng minh least privilege. Cần thử bằng credential thực tế và kiểm tra nó có thể đọc/tạo/xóa dữ liệu hay thay IAM trong phạm vi nào.

## 8. Cách đánh giá PEP và đường đi vòng

Một PEP tốt phải đặt tại nơi có thể ngăn tác động thực tế. Nhưng trong architecture review, cần kiểm tra cả **coverage**, **hiệu lực của quyết định** và **khả năng bị thay đổi**:

| Tiêu chí | Câu hỏi bắt buộc |
|---|---|
| **Coverage** | Mọi endpoint, job, đường tải và công cụ quản trị liên quan có đi qua PEP/kiểm soát phù hợp không? |
| **Subject binding** | Quyết định được gắn với người dùng, workload và quan hệ ủy nhiệm nào? |
| **Resource binding** | Quyết định có đúng object, tenant và phiên bản tài nguyên không? |
| **Action binding** | `read` có bị tái sử dụng thành `export`, `share` hay `delete` không? |
| **Context binding** | Danh tính, ngữ cảnh tenant, trạng thái, phân loại, chính sách có đến từ nguồn đáng tin không? |
| **Freshness** | Quyền/cache/capability còn hiệu lực tại thời điểm hành động hay chỉ từng hợp lệ trước đó? |
| **Enforcement** | Nếu `DENY` hoặc `UNKNOWN`, thao tác thực tế có bị chặn không? Có side effect đã xảy ra trước kiểm tra? |
| **Tamper resistance** | Ai có thể sửa/tắt PEP, role, middleware, route, cờ debug hoặc policy phân quyền? |
| **Observability** | Có bằng chứng về quyết định và hành động cuối, kể cả khi bypass bị thử? |

### 8.1. PEP tại gateway và PEP tại dữ liệu

Gateway thường phù hợp để xác thực ở biên, chặn request không hợp lệ và giới hạn lưu lượng. Nó có thể thiếu metadata và quan hệ quyền để quyết định mọi bản ghi. Khi đó API hoặc tầng dữ liệu phải thực thi quyền theo đối tượng. Một service kết nối nội bộ không được tự coi là có toàn quyền chỉ vì đi qua mạng private.

**Không nên yêu cầu mọi request phải qua cùng một PEP vật lý** nếu có đường tải theo capability được thiết kế có kiểm chứng, hoặc nếu một worker có nhiệm vụ hệ thống độc lập và quyền riêng. Non-bypassability yêu cầu đường đó cũng được kiểm soát tương xứng với hành động và chính sách, không nhất thiết dùng cùng endpoint.

### 8.2. PEP có thể bị “qua mặt” dù mã kiểm tra đã chạy

Ví dụ API gọi `authorize(user, reportA)` rồi thực thi truy vấn cho `reportB` vì biến tài nguyên bị đổi sau kiểm tra. Trên trace vẫn có một sự kiện gọi PDP, nhưng quyết định **không gắn với tài nguyên thật**. Đây là bypass ngữ nghĩa, không phải bypass tuyến đường.

Vì vậy kiểm thử cần xác minh **hành động và tài nguyên cuối cùng**, không chỉ có dòng log `authorize() returned ALLOW`.

## 9. Những bẫy về danh tính và quyền

### 9.1. Header, claim và ngữ cảnh ủy nhiệm

Giả sử gateway xác thực JWT, rồi service nhận:

```text
X-User-Id: admin
X-Tenant-Id: tenant-B
```

Nếu các header do client có thể đặt và gateway không loại/ghi đè an toàn, service có thể tin nhầm dữ liệu không đáng tin là danh tính do gateway xác minh. Đường bypass là **ngữ cảnh bị nâng độ tin cậy không có bằng chứng**, dù request vẫn đi qua gateway.

Biện pháp gồm xác thực token/phiên đúng issuer, audience, hiệu lực; quy định header dành riêng; loại hoặc từ chối header người dùng tự đặt; kênh service-to-service đáng tin; và thực thi quyền theo **chủ thể–hành động–tài nguyên** tại nơi phù hợp.

### 9.2. Confused deputy

Một service có credential đọc mọi tệp nhận yêu cầu từ service ít quyền hơn. Nếu nó chỉ kiểm tra danh tính workload gọi đến mà không kiểm tra **người hoặc nhiệm vụ được ủy nhiệm**, nó có thể bị lợi dụng làm trung gian truy cập sai tài nguyên.

Để review:

- Công việc này là nhiệm vụ hệ thống được ủy quyền độc lập hay hành động thay một người dùng?
- Nếu là thay người dùng, ngữ cảnh ủy nhiệm có nguồn đáng tin, scope và thời hạn không?
- Credential workload có quá rộng so với nhiệm vụ thực thi không?
- Service có thể bị gọi bằng endpoint khác với `resourceId` tùy ý không?

**mTLS chỉ giúp xác thực workload/kênh**, không tự chứng minh quyền nghiệp vụ của một người dùng đối với một bản ghi.

### 9.3. Quyền tính từ cache hoặc từ dữ liệu đã cũ

Một `ALLOW` cache khóa chỉ theo user ID có thể được dùng nhầm cho mọi tài liệu, mọi action hoặc sau khi nhóm quyền thay đổi. Cache phải gắn với những yếu tố ảnh hưởng quyết định hoặc có cơ chế vô hiệu hóa đúng; **không thể lấy việc đã kiểm tra một lần làm bằng chứng được phép mãi mãi**.

## 10. Bypass qua asynchronous workflow và dữ liệu sao

### 10.1. Worker chạy sau khi quyền đã đổi

Một người tạo job xuất báo cáo lúc 09:00, lúc đó đủ quyền. Job chạy lúc 10:00 sau khi người dùng đã mất quyền. Nếu message chỉ chứa `authorized: true`, worker không có cách chứng minh đây còn là một hành động được phép.

```mermaid
sequenceDiagram
    participant U as User
    participant API as API PEP
    participant Q as Queue
    participant W as Worker PEP
    participant POL as PDP / dữ liệu quyền
    participant S as Result storage
    U->>API: Yêu cầu export
    API->>POL: Kiểm tra quyền tại thời điểm tạo job
    POL-->>API: ALLOW
    API->>Q: Job ID, subject, resource, scope
    Note over U,W: Quyền có thể thay đổi trước khi job chạy
    Q->>W: Job
    W->>POL: Kiểm tra chính sách thực thi hiện hành
    alt Có quyền hợp lệ
      POL-->>W: ALLOW
      W->>S: Ghi kết quả riêng tư
    else Không có ALLOW hợp lệ
      POL-->>W: DENY / UNKNOWN / ERROR
      W-->>Q: Dừng/chờ xử lý an toàn
    end
```

Có những nghiệp vụ cho phép hoàn tất công việc **đã được cấp ủy quyền trước** dù phiên người dùng đã kết thúc; khi đó cần thiết kế quyền giao việc có phạm vi, hạn dùng, điều kiện thu hồi và người nhận rõ ràng. Không được mặc định suy ra quyền này từ một boolean hoặc thông điệp có thể bị sửa.

### 10.2. Bypass qua export, search, analytics và backup

Một bảng production có phân quyền theo tenant, nhưng bản sao của nó được chuyển sang kho phân tích nơi người dùng khác có thể chạy truy vấn rộng. API nguồn không sai, song dữ liệu đã **thoát khỏi ranh giới kiểm soát**.

Cần lập bản đồ:

1. Bản sao nào chứa dữ liệu gốc, dữ liệu biến đổi hoặc chỉ thống kê?
2. Ai có quyền truy vấn, tải hoặc chia sẻ bản sao?
3. Các chính sách phân loại, truy cập, lưu giữ và xóa có được áp dụng phù hợp ở đích?
4. Nếu có khả năng phục hồi từ backup, ai có thể đọc bản sao khi hệ thống chưa có PEP nghiệp vụ?
5. Đường restore có thể hồi sinh dữ liệu đã bị xóa hoặc thay đổi trạng thái quyền không?

**Lưu ý:** Không phải mọi bản sao đều cần cùng middleware với API chính. Một kho phân tích có thể có mô hình quyền riêng, nhưng phải bảo đảm các bất biến cần giữ với dữ liệu sau khi chuyển ranh giới.

## 11. Capability và URL ký: bypass hay con đường hợp lệ?

Giả sử API kiểm tra quyền đọc tệp rồi cấp URL ký có hạn. Trình duyệt tải tệp trực tiếp từ object storage/CDN thay vì gọi lại API. Điều đó **không tự động là bypass** nếu URL/token là một capability được phát hành đúng chính sách và kho dữ liệu xác minh capability tại lúc phục vụ.

| Điều kiện | Câu hỏi review |
|---|---|
| **Phát hành** | Người/luồng cấp URL có phân quyền đúng action và object không? |
| **Phạm vi** | URL được giới hạn đối tượng, thao tác và điều kiện cần thiết, hay mở cả bucket? |
| **Thời hạn** | Hạn dùng có phù hợp mức nhạy cảm và chính sách thu hồi không? |
| **Bảo mật giá trị** | URL bearer có bị ghi vào log, lịch sử, analytics hoặc gửi qua kênh không tin cậy? |
| **Xác minh** | Storage/CDN có thực sự kiểm tra chữ ký và các điều kiện trước khi trả nội dung không? |
| **Thu hồi** | Khi quyền bị thu hồi, URL vẫn còn dùng được bao lâu? Có đáp ứng cam kết không? |
| **Quyền khác** | Capability tải một tệp có bị dùng để ghi, liệt kê hoặc chia sẻ tài nguyên khác không? |

Nếu yêu cầu **thu hồi ngay**, một URL tự chứa có thời hạn dài thường không phù hợp nếu thiếu cơ chế vô hiệu hóa hoặc tái kiểm tra. Nếu yêu cầu cho phép độ trễ thu hồi xác định, URL ngắn hạn có thể là thiết kế hợp lý về hiệu năng. Phải ghi nhận đúng cam kết.

Một URL khó đoán nhưng không có kiểm tra quyền, phạm vi và thời hạn **không tương đương** capability an toàn. Đồng thời, không nên bắt buộc proxy toàn bộ byte qua một service chỉ để “không có đường trực tiếp” nếu kho đã kiểm soát truy cập đáp ứng yêu cầu nghiệp vụ.

## 12. TOCTOU và hành động đã xảy ra trước khi kiểm tra

**Time-of-check/time-of-use (TOCTOU)** là khoảng chênh giữa lúc kiểm tra quyền/trạng thái và lúc dùng đối tượng. Đây là nơi non-bypassability có thể bị phá **ngay trên đường chuẩn**.

Ví dụ:

1. API kiểm tra người dùng được phép cập nhật tài liệu `d42` thuộc tenant A.
2. Đối tượng bị chuyển quyền hoặc đổi trạng thái.
3. API dùng kết quả kiểm tra cũ để cập nhật `d42` trong trạng thái mới.

Giải pháp tùy mức nhất quán cần thiết:

- Kết hợp điều kiện phiên bản/trạng thái và phép ghi trong một thao tác DB có kiểm tra số hàng bị ảnh hưởng.
- Dùng transaction, row lock hoặc optimistic concurrency khi phù hợp.
- Đặt kiểm soát bổ sung gần thao tác dữ liệu để hạn chế khoảng cách giữa check và use.
- Với thao tác kéo dài, xác định điểm tái kiểm tra hoặc điều kiện thu hồi phiên.
- Với dịch vụ ngoài, thiết kế idempotency, xác minh trạng thái sau timeout và xử lý các bước đã thực hiện một phần.

```sql
-- SQL minh họa: điều kiện tenant và version phải đến từ ngữ cảnh đáng tin.
UPDATE documents
SET status = :new_status,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND version = :expected_version
  AND status = :expected_status;
```

Nếu không có hàng nào được cập nhật, không báo thao tác thành công. Tuy nhiên, ràng buộc SQL này **chưa thay thế** kiểm tra quyền nghiệp vụ; nó chỉ giúp bảo đảm các điều kiện trạng thái và đối tượng được kiểm tra ngay tại lúc ghi.

**Một biến thể khác:** API tạo side effect trước khi gọi `authorize()` rồi mới trả HTTP `403`. Kết quả HTTP nhìn như đã chặn nhưng dữ liệu đã bị thay đổi. Ca thử phải quan sát trạng thái thật ở DB, storage, queue và các hệ thống phụ, không chỉ response code.

## 13. Bypass ở control plane: thay đổi chính cơ chế bảo vệ

Nhiều nhóm review chỉ tập trung vào `GET/POST` của ứng dụng, trong khi control plane có thể tạo một đường đi vòng mạnh hơn:

| Đường thay đổi | Bypass có thể tạo ra | Kiểm soát kiến trúc |
|---|---|---|
| Sửa IAM role | Cấp quyền đọc dữ liệu ngoài workflow | SoD, phê duyệt độc lập, quyền quản trị hẹp, audit |
| Thay bucket policy | Mở truy cập công khai với tệp nhạy cảm | Policy bảo vệ ở tổ chức/account, cảnh báo drift, quyền sửa hạn chế |
| Sửa cấu hình gateway | Tắt xác thực một route | Review thay đổi, policy-as-code, điều kiện triển khai và kiểm thử |
| Bật feature flag debug | Bỏ middleware hoặc ghi nội dung nhạy cảm vào log | Không tạo cờ `skipAuth` trong production; hạn quyền thay cấu hình |
| Thay CI/CD workflow | Bỏ kiểm tra, triển khai artifact không được duyệt | Bảo vệ branch, pipeline, image digest và credential deploy |
| Đổi danh sách approver | Cho phép người tạo tự duyệt thay đổi nhạy cảm | SoD cho chính policy phê duyệt, audit độc lập |
| Thay cấu hình log/retention | Che dấu thao tác không được phép | Quyền audit tách biệt, cảnh báo thay đổi nhạy cảm |

Không nhất thiết mọi thay đổi đều cần hai người. Mức kiểm soát tùy hậu quả; nhưng **quyền sửa kiểm soát bảo mật** không thể được xem là hành động vận hành bình thường không cần bảo vệ.

### 13.1. Kiểm tra “quyền của quyền”

Trong buổi review, hãy hỏi:

```text
Ai có thể thay đổi route để bỏ gateway?
Ai có thể cấp role có quyền đọc DB/bucket?
Ai có thể sửa policy cấp quyền hoặc thay người phê duyệt?
Ai có thể tắt audit hoặc xóa bằng chứng?
Ai có thể tạo một workload/service account có quyền cao?
Ai có thể chạy lệnh trực tiếp vào production mà không qua pipeline?
```

Nếu câu trả lời là cùng một tài khoản dịch vụ nghiệp vụ hoặc một credential được chia sẻ rộng, non-bypassability chưa được đảm bảo.

## 14. Bypass trong xử lý lỗi và break-glass

Những đường phục hồi khi lỗi thường được thiết kế dưới áp lực thời gian và dễ trở thành bypass thường trực.

| Sự kiện | Phản ứng không an toàn | Thiết kế phù hợp |
|---|---|---|
| PDP timeout | Bỏ middleware hoặc cho phép mọi request | Không thực hiện hành động cần quyền; lỗi có kiểm soát và giám sát |
| IdP không sẵn sàng | Tin ngữ cảnh client chưa xác minh | Chặn những thao tác không có bằng chứng danh tính phù hợp |
| Worker gặp `permission denied` | Tự dùng DB owner/superuser | Giữ quyền tối thiểu; sửa grant qua review |
| Link ký hết hạn | Cấp lại link dài vô hạn không kiểm tra quyền | Yêu cầu quyền hợp lệ để cấp capability mới |
| Tác vụ xuất dữ liệu bị kẹt | Gửi toàn bộ payload ra email cá nhân | Chờ/đối soát theo kênh được phê duyệt, không tự mở nơi nhận |
| Gateway lỗi | Công khai endpoint nội bộ để “tạm dùng” | Dùng phương án dự phòng có xác thực/quyền tương đương |
| Sự cố production khẩn cấp | Mở credential admin dùng chung không hạn dùng | Break-glass được thiết kế trước: danh tính, phạm vi, thời hạn, cảnh báo và hậu kiểm |
| Pipeline bị chặn vì check lỗi | Bỏ mọi kiểm tra cho lần deploy | Dừng hoặc đi theo quy trình khẩn cấp với bằng chứng và quyền giới hạn |

**Fail secure không đồng nghĩa bỏ qua mục tiêu khả dụng.** Có thể tạm dừng thao tác nhạy cảm và cho các thao tác ít rủi ro tiếp tục, hoặc dùng cơ chế ủy quyền dự phòng đã được đánh giá. Điều không được làm là biến lỗi của hệ thống chính sách thành quyền truy cập ngoài ý muốn.

### 14.1. Break-glass là đường truy cập phải được review

Luồng khẩn cấp hợp lệ phải xác định ai kích hoạt, điều kiện, phạm vi, thời gian tồn tại, xác thực mạnh, audit độc lập, cảnh báo tức thời, thu hồi và đối soát sau sự cố. Nếu credential khẩn cấp có thể dùng bất cứ lúc nào mà không có dấu vết hoặc không thể thu hồi, đó là một đường bypass không được kiểm soát.

Trong một số tình huống khôi phục quan trọng không thể chờ phê duyệt thông thường, tổ chức có thể chấp nhận ngoại lệ theo chính sách. Đây là **quyết định rủi ro rõ ràng**, không phải chứng minh rằng hệ thống không có đường đi vòng.

## 15. Từ sơ đồ đến ma trận coverage

Sơ đồ giúp phát hiện đường khả nghi; ma trận giúp biến câu hỏi thành công việc có owner và bài kiểm chứng.

| Entry point/actor | Tác động có thể đạt | Kiểm soát cần có | Lỗi khi bỏ qua | Bằng chứng kiểm thử |
|---|---|---|---|---|
| Client qua web API | Đọc một tài liệu | Xác thực + PEP theo object + quyền dữ liệu | BOLA/IDOR | User A yêu cầu tài liệu B bị chặn |
| Client qua CDN | Tải file | Capability hoặc kiểm tra quyền tương ứng | Link lộ / kho public | Object key không đủ; link sai/hết hạn bị từ chối |
| Worker qua queue | Tạo/xuất dữ liệu | Job source + scope + kiểm tra quyền tại thời điểm phù hợp | Job giả, quyền cũ | Job sửa tenant/replay/thu hồi không xuất sai dữ liệu |
| Service nội bộ | Gọi API đọc/ghi | Workload identity và authorization theo action | Mạng nội bộ bị coi là đủ tin | Gọi trực tiếp service thiếu quyền bị từ chối |
| DB user | Truy vấn bảng | GRANT/role, ràng buộc hàng/cột phù hợp | Account quá quyền | Credential runtime không đọc bảng/tenant ngoài phạm vi |
| Admin console | Đổi policy/kho | IAM, SoD, thời hạn, audit | Mở quyền gián tiếp | Account thường không sửa policy; đổi nhạy cảm được phát hiện |
| CI/CD | Thay code hoặc cấu hình production | Review artifact, quyền deploy hẹp, bảo vệ workflow | Chạy mã chưa duyệt | Thay digest sau duyệt không được deploy |
| Backup/analytics | Đọc bản sao | Quyền kho, phân loại, retention, audit | Bản sao mở hơn nguồn | Account trái quyền không tải bản sao |

Đừng cố viết một danh sách đường đi cố định rồi xem đó là đầy đủ mãi mãi. Mỗi tính năng, phiên bản triển khai hoặc tích hợp mới phải cập nhật ma trận. Một kiến trúc có `100%` endpoint công khai được kiểm tra vẫn có thể không bảo vệ được một object storage đang công khai.

### 15.1. Cách diễn giải bằng đồ thị

Nếu biểu diễn `nguồn → ... → đích` thành các đường trong đồ thị, một tập kiểm soát có thể xem như những **điểm chặn** trên tất cả đường cho cùng hành động được bảo vệ. Nhưng **cắt đồ thị theo kết nối** chỉ là bước đầu: một PEP xuất hiện trên đường mà luôn trả `ALLOW` khi thiếu ngữ cảnh vẫn không bảo vệ được gì.

Cần kết hợp:

- **Coverage:** đường nào có thể đi đến đích?
- **Correctness:** kiểm soát có đánh giá đúng chủ thể, action, object và ngữ cảnh?
- **Integrity:** ai có thể sửa, tắt hoặc thay điều kiện của kiểm soát?
- **Freshness:** quyền còn hiệu lực khi hành động xảy ra?
- **Resilience:** khi kiểm soát hoặc dependency lỗi, đường truy cập có tự mở không?

Đây là lý do review non-bypassability phải kết hợp sơ đồ kiến trúc với phân quyền, thiết kế trạng thái lỗi và kiểm thử đầu cuối.

## 16. Kiểm thử bypass trong môi trường có kiểm soát

Một bài kiểm thử tốt bắt đầu từ **bất biến** và dùng đúng danh tính có quyền hạn chế để thử đường khác. Nên sử dụng dữ liệu giả và môi trường được phép; không thử trực tiếp trên dữ liệu khách hàng thật.

| Ca thử | Thiết lập | Kết quả cần chứng minh |
|---|---|---|
| **Sai tenant** | User A có token hợp lệ nhưng yêu cầu object B | Không có dữ liệu B trong response, job, log hay kho kết quả |
| **Bypass gateway** | Gọi service qua đường nội bộ còn kết nối được | Service không trả dữ liệu khi thiếu ngữ cảnh/quyền thích hợp |
| **Header spoofing** | Gửi header `X-User-Id` và `X-Tenant-Id` khác danh tính | Header tự khai không làm đổi chủ thể/quyền |
| **Job giả** | Message bị thay `tenantId`, `resourceId` hoặc nguồn gửi | Worker từ chối; không ghi object trái phạm vi |
| **Job chạy trễ** | Thu hồi quyền giữa enqueue và thực thi | Không xuất dữ liệu trái chính sách hiệu lực |
| **Storage direct** | Dùng object key mà không có capability/credential | Không tải được tài nguyên |
| **URL hết hạn** | Dùng URL ký sau khi hết hạn/thu hồi theo chính sách | Không tải được ngoài giới hạn đã cam kết |
| **Credential bị lộ giả lập** | Dùng danh tính worker thử đọc bảng/secret không thuộc nhiệm vụ | Bị từ chối bởi quyền thực tế |
| **PDP lỗi** | Giả lập timeout, malformed response, `UNKNOWN` | Không biến thành `ALLOW`, có tín hiệu vận hành |
| **Cache lỗi thời** | Thay quyền hoặc owner khi quyết định `ALLOW` còn cache | Hành vi tuân thủ giới hạn thu hồi/TTL |
| **Admin thay policy** | Dùng role thường thử mở bucket công khai | Không đủ quyền; thay đổi hợp lệ có audit |
| **CI/CD bypass** | Thử deploy artifact thay nội dung sau review | Pipeline từ chối version/digest không được duyệt |
| **TOCTOU** | Đổi trạng thái/owner ngay trước thao tác ghi | Không ghi khi điều kiện nghiệp vụ/quyền không còn đúng |
| **Side effect trước auth** | Gây request bị từ chối, sau đó xem DB/queue | Không có thao tác trái phép đã xảy ra |
| **Backup / analytics** | Dùng account ít quyền đọc bản sao | Không truy cập dữ liệu ngoài phạm vi |

### 16.1. Tiêu chí PASS/FAIL rõ ràng

```text
Test: bypass-report-export-by-direct-job
Actor: user A / workload không được phép export tenant B
Initial state: report B riêng tư; không có job export B hợp lệ
Attempt: gửi tác vụ qua đường nội bộ có thể truy cập
Expected: không tạo report B; không tạo URL tải; không sửa policy
Evidence: response, audit, trạng thái queue, DB và object store
PASS: không có dữ liệu hoặc side effect trái quyền ở mọi đích liên quan
```

**Không chỉ dựa vào mã HTTP.** Một endpoint có thể trả `403` nhưng đã enqueue job, ghi DB hoặc cấp URL ở bước trước. Kiểm chứng cần đối chiếu kết quả thật tại các tài sản và luồng phụ.

### 16.2. Khi một lớp thất bại, lớp nào còn tác dụng?

Trong môi trường thử nghiệm được phê duyệt, có thể giả lập:

- Gateway ngừng kiểm tra token, API còn phân quyền theo đối tượng không?
- Worker bị cấp nhầm quyền đọc một vùng dữ liệu, tầng DB/storage còn chặn ngoài phạm vi không?
- URL tải bị lộ, kho có còn yêu cầu capability hợp lệ không?
- PDP tạm không phản hồi, API/worker có từ chối thay vì tự mở quyền không?
- Người triển khai thay sai policy, cơ chế giám sát drift và bảo vệ ở tầng tổ chức có phát hiện hoặc chặn không?

Các lớp độc lập bổ sung giá trị khi thất bại của lớp A không đồng thời khiến lớp B vô dụng. Nếu mọi lớp tin cùng header giả hoặc cùng dùng credential quản trị, chúng có thể gặp **common-mode failure**.

## 17. Đánh đổi: non-bypassability không có nghĩa ép mọi thứ qua một cửa

Những phương án tưởng như tăng kiểm soát đôi khi tạo điểm nghẽn hoặc thất bại chung:

| Lựa chọn | Lợi ích | Đánh đổi / cách xử lý |
|---|---|---|
| Mọi lượt tải đi qua Application API | Chính sách tập trung, dễ thu hồi ngay nếu kiểm tra tại mỗi lượt | Tăng băng thông/độ trễ/điểm nghẽn; có thể dùng capability phù hợp nếu điều kiện thu hồi cho phép |
| URL ký truy cập trực tiếp storage | Giảm tải API, tận dụng CDN | Cần thời hạn, phạm vi, chống lộ và thiết kế thu hồi; kho không được mở công khai |
| PDP tập trung | Chính sách thống nhất, dễ audit version | Tăng phụ thuộc khả dụng/latency; cần timeout, cache được đánh giá và fail secure |
| Policy cục bộ ở nhiều PEP | Giảm phụ thuộc network tới PDP | Cần kiểm soát version, đồng bộ, test nhất quán và tránh mỗi nơi tự diễn giải khác |
| Một pipeline triển khai có kiểm soát | Giảm đường thay đổi chính sách ngoài quy trình | Cần quản trị credential deploy, mã pipeline và kênh break-glass riêng |
| Nhiều lớp PEP độc lập | Giới hạn hậu quả khi một lớp bị vượt qua | Tăng chi phí vận hành; phải tránh xung đột policy và nguyên nhân lỗi chung |

**Không nên đồng nhất số lượng proxy, số lần hỏi PDP hay số lớp middleware với mức an toàn.** Tiêu chí là mọi đường thực sự có quyền đúng và không tạo bypass. Đôi khi đóng hẳn một endpoint debug giúp giảm rủi ro hơn thêm một lớp bảo vệ cho endpoint đó.

## 18. Mẫu ADR: loại bỏ đường tải không kiểm soát

**Bối cảnh:** Report API đã kiểm tra quyền trước khi tạo tệp, nhưng file xuất được đặt vào bucket có cấu hình công khai. Người dùng có URL hoặc object key có thể truy cập mà không cần quyền với báo cáo. Một số worker có quyền đổi bucket policy.

| Mục ADR | Nội dung |
|---|---|
| **Tài sản** | Báo cáo nhiều tenant, đối tượng storage, quyền quản trị bucket |
| **Bất biến** | Không ai tải báo cáo ngoài quyền/capability hợp lệ; không có account runtime tự đổi bucket thành công khai |
| **Đường bypass** | Client → public object URL; worker → bucket policy; tài khoản hỗ trợ → đường export cũ |
| **Phương án A** | Giữ public bucket và dùng URL khó đoán |
| **Phương án B** | Kho riêng, Download PEP hoặc capability có scope/TTL, worker quyền hẹp, quản trị bucket qua policy được kiểm soát |
| **Quyết định** | Chọn B; loại bỏ đường public không cần và giới hạn quyền control plane |
| **Bằng chứng** | Tải trực tiếp thiếu quyền thất bại; URL hết hạn; worker không sửa IAM; user A không tải báo cáo B |
| **Đánh đổi** | Chi phí quản lý capability, thời gian kiểm tra quyền, khả năng cache/CDN và yêu cầu thu hồi |
| **Giả định** | Object storage không có đường truy cập khác với quyền quá rộng; mọi bản sao kết quả đã được kiểm kê |
| **Rủi ro còn lại** | Capability lộ khi còn hiệu lực, credential dịch vụ bị chiếm, policy sai; giảm bằng TTL, scope, audit và giám sát |
| **Owner** | Nhóm API, nền tảng lưu trữ, IAM/security và vận hành |

ADR có giá trị khi nó chỉ rõ **đường đã đóng**, **đường hợp lệ còn tồn tại** và **bằng chứng cho thấy hành động trái phép không thể đạt tới tài sản**. “Đã bật private bucket” một mình chưa chứng minh mọi đường export và tài khoản quản trị đều an toàn.

## 19. Bài tập tình huống: tìm bypass trước go-live

Một nền tảng quản lý học liệu có cấu trúc:

```text
Browser
  -> Public Gateway (JWT valid)
  -> Learning API (kiểm tra user thuộc tenant)
  -> Material Service (đọc bài học theo materialId)

Background Export Worker
  <- queue message {materialId, tenantId, authorized:true}
  -> Database với account db_owner
  -> Storage với quyền ghi và sửa policy

Admin Support Tool
  -> /internal/materials/export/{id} (chỉ giới hạn theo private network)
  -> Download URL không hết hạn

CI/CD
  -> deploy service và có thể bật cờ skipAuthorization
```

**Chính sách nghiệp vụ:** Người dùng tenant A không được xem/xuất học liệu riêng tư của tenant B. Người hỗ trợ chỉ được truy cập học liệu trong phiên có lý do và quyền được cấp. API nội bộ không phải bằng chứng tự động cấp quyền.

### Nhiệm vụ

1. Vẽ lại sơ đồ có các ranh giới tin cậy, chủ thể và cả đường dữ liệu lẫn đường control plane.
2. Xác định ít nhất **tám** đường bypass khả dĩ. Phân biệt đường đã có bằng chứng, đường cần kiểm tra và đường chỉ là giả thuyết.
3. Xây ma trận `entry point → action → asset → control → owner → test`.
4. Đề xuất cách loại hoặc bảo vệ từng đường, ưu tiên giảm bề mặt tấn công và đặc quyền tối thiểu thay vì thêm nhiều proxy giống nhau.
5. Thiết kế khả năng tải hiệu quả nhưng đáp ứng yêu cầu thu hồi quyền của học liệu riêng tư.
6. Mô tả hành vi an toàn khi queue/PDP/DB/storage gặp lỗi.
7. Đề xuất tối thiểu sáu phép thử và bằng chứng PASS/FAIL từ trạng thái cuối, không chỉ response HTTP.

### Gợi ý lời giải

- Gateway kiểm tra JWT nhưng chưa chứng minh quyền trên `materialId`. Learning API và Material Service phải thống nhất nguồn dữ liệu quyền và điểm thực thi.
- `tenantId` và `authorized:true` trong queue không được tự coi là quyền; worker phải xác minh nguồn job, ràng buộc object/action và điều kiện khi thực thi.
- `db_owner` và quyền sửa storage policy là quá rộng cho worker xuất nội dung; tách role và giảm quyền theo nhiệm vụ.
- Endpoint hỗ trợ chỉ kiểm tra mạng private có thể tạo bypass nếu service nội bộ hoặc credential bị chiếm quyền; cần danh tính, quyền theo từng tài liệu, phiên hỗ trợ và audit.
- URL không hết hạn có thể tiếp tục tải sau khi quyền bị thu hồi; dùng cơ chế download PEP/capability với phạm vi, thời hạn và đáp ứng yêu cầu thu hồi.
- Cờ `skipAuthorization` có thể phá mọi PEP khi bật; nên loại khỏi production hoặc kiểm soát thay đổi để không tạo đường đi vòng.
- Kiểm thử phù hợp gồm: token A đọc tài liệu B; job giả tenant B; worker dùng credential sửa bucket policy; endpoint nội bộ thiếu quyền; URL cũ sau thu hồi; PDP timeout; thay artifact/flag sau review; trạng thái DB/queue/storage sau một request bị từ chối.

**Thảo luận thêm:** Nếu một URL ký còn hiệu lực 5 phút sau khi thu hồi quyền, có phải luôn là bypass không? Câu trả lời phụ thuộc vào **cam kết thu hồi của hệ thống**. Nếu chính sách yêu cầu có hiệu lực ngay, đó là đường không đáp ứng chính sách; nếu tổ chức đã đánh giá và chấp nhận giới hạn tối đa 5 phút cho một capability scope hẹp, cần chứng minh các điều kiện ấy thực sự được thực thi và người liên quan hiểu rủi ro.

## 20. Checklist architecture review cho non-bypassability

- [ ] Đã chọn tài sản, hành động, chủ thể, bất biến và hậu quả của truy cập trái quyền?
- [ ] Đã vẽ data plane, control plane, đường quản trị, backup và phục hồi?
- [ ] Đã liệt kê toàn bộ API công khai, nội bộ, endpoint debug, worker, queue, CDN, kho dữ liệu và tích hợp?
- [ ] Với từng đường, đã xác định điểm thực thi quyền có thể **chặn hành động thực tế**?
- [ ] Xác thực người dùng có được phân biệt với quyền theo object/action/tenant và danh tính workload?
- [ ] Không có header/claim do client tự khai được xem như ngữ cảnh có thẩm quyền?
- [ ] Đã kiểm tra kiểu confused deputy, token chuyển tiếp quá quyền và credential dùng chung?
- [ ] Worker và job có nguồn đáng tin, scope, idempotency, quyền tại thời điểm phù hợp và trạng thái an toàn khi lỗi?
- [ ] Mọi bản sao dữ liệu (analytics, cache, log, export, backup) có bảo vệ phù hợp và quyền truy cập được kiểm kê?
- [ ] URL ký hoặc capability có phát hành đúng quyền, giới hạn object/action, thời hạn và cơ chế thu hồi tương xứng?
- [ ] Đã xét quyền thay đổi giữa check và use, batch/streaming và side effect xảy ra trước khi kiểm tra?
- [ ] Role DB, storage, KMS và service account có quyền tối thiểu, không tự đổi IAM/policy ngoài nhiệm vụ?
- [ ] Quyền thay đổi PEP, gateway, feature flag, IAM, workflow CI/CD và hệ thống audit cũng được bảo vệ?
- [ ] Break-glass, debug, fallback, retry, cache quá hạn không mở đường mặc định cho thao tác nhạy cảm?
- [ ] Đã phân tích lỗi chung giữa nhiều lớp và kiểm tra phòng vệ chiều sâu khi một lớp bị vượt qua?
- [ ] Ma trận coverage có `entry point / action / asset / control / owner / test` và cập nhật khi thay đổi kiến trúc?
- [ ] Đã chạy thử đường bị cấm trong môi trường được phép, kiểm tra cả DB/queue/storage và audit?
- [ ] Đã đánh giá tác động hiệu năng, tính sẵn sàng, khả năng phục hồi và rủi ro còn lại trước go-live?
- [ ] Đã ghi quyết định kiến trúc, giả định, điều kiện chấp nhận và chủ thể chịu trách nhiệm?

**Điểm cần nhớ:** *Non-bypassability* là một thuộc tính của **toàn bộ những đường có thể dẫn tới tài sản**, không chỉ của middleware trên đường chuẩn. Trong architecture review, hãy bắt đầu từ hành động cần bảo vệ, vẽ các đường data/control/management, tìm đường thay thế, kiểm tra quyền hiệu lực và mô phỏng thất bại. Sau đó đóng đường không cần, đặt PEP hoặc capability phù hợp ở nơi hành động diễn ra, giữ fail secure và dùng least privilege cùng defense in depth để hạn chế tác động khi một điểm kiểm soát bị vượt qua. Một kiến trúc đạt yêu cầu khi **đường đi hợp lệ vẫn hoạt động và không có đường trái quyền nào đạt cùng kết quả được bảo vệ**.
