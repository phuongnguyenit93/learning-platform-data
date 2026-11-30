# Từ inventory đến kiểm soát kỹ thuật

## 1. Từ danh sách dữ liệu đến biện pháp bảo vệ thực tế

Một tổ chức có danh sách hệ thống chứa dữ liệu cá nhân: Account Service, CRM, nền tảng học tập, analytics, email provider, data warehouse và backup. Danh sách ghi tên hệ thống, nhóm dữ liệu và owner. Tuy nhiên, khi hỏi “email của người dùng đi từ đâu đến đâu?”, “ai có thể tải nội dung ticket?”, “khi người dùng yêu cầu xóa thì bản sao ở analytics và nhà cung cấp được xử lý thế nào?”, nhóm vẫn chưa trả lời được.

**Inventory** cho biết tổ chức có những tài sản và dữ liệu nào. **Data mapping** cho biết dữ liệu di chuyển, được tạo ra và được sử dụng như thế nào. **Risk assessment** xác định hoạt động nào có thể gây tác động tới cá nhân. **Technical controls** là các biện pháp cụ thể trong kiến trúc, code, cấu hình và vận hành nhằm giảm những rủi ro đó. Một lộ trình triển khai tốt nối được bốn phần này bằng owner và bằng chứng.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, chương **Tổng kết và lộ trình áp dụng** chuyển các nguyên tắc bảo vệ quyền riêng tư thành công việc thực thi xuyên suốt vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, minh bạch, Privacy by Design, chia sẻ có kiểm soát, lưu giữ/xóa, thực hiện quyền của cá nhân và đánh giá tác động quyền riêng tư.

### Kết quả học tập

Sau bài này, bạn có thể:

- Xây dựng inventory và data map đủ tin cậy để ra quyết định.
- Gắn dữ liệu và luồng xử lý với mục đích, căn cứ, chủ thể dữ liệu, bên nhận và retention.
- Chuyển phát hiện inventory thành kịch bản rủi ro và ưu tiên xử lý.
- Thiết kế control kỹ thuật có vị trí thực thi, owner, test và bằng chứng.
- Lập roadmap theo giai đoạn, phụ thuộc, điều kiện phát hành và chỉ số đo.
- Kiểm tra hiệu lực kiểm soát sau triển khai và cập nhật khi dữ liệu/hệ thống thay đổi.

## 2. Chuỗi công việc tổng thể

~~~mermaid
flowchart TD
    A[Business context và mục đích] --> B[System/data inventory]
    B --> C[Data flow mapping và lineage]
    C --> D[Purpose, owner, recipient, retention]
    D --> E[Privacy risk assessment / DPIA screening]
    E --> F[Control objectives và design]
    F --> G[Implementation: code, config, process]
    G --> H[Testing và evidence]
    H --> I[Release decision và operational handover]
    I --> J[Monitoring, review, improvement]
    J -->|Thay đổi hoặc phát hiện mới| B
~~~

Đây là vòng lặp, không phải một dự án làm xong một lần. Thêm SDK, mở API mới, đổi mục đích, chuyển cloud, tích hợp AI hoặc mở rộng nhóm người dùng đều có thể làm inventory và risk assessment cần cập nhật.

| Đầu ra | Trả lời điều gì? | Ví dụ |
| --- | --- | --- |
| Inventory | Có tài sản, dữ liệu và thành phần nào? | Database, API, bucket, queue, SDK, model artifact |
| Data map | Dữ liệu đi đâu và biến đổi ra sao? | Form → API → DB → analytics → vendor |
| Processing register | Vì sao và theo điều kiện nào dữ liệu được xử lý? | Purpose, data category, subject, recipient, retention |
| Risk register | Tác hại nào có thể xảy ra với cá nhân? | Lộ hồ sơ, theo dõi ngoài mong đợi, lưu quá hạn |
| Control design | Cần đạt kết quả kiểm soát nào, ở đâu? | Field authorization, event minimization, deletion orchestration |
| Implementation evidence | Control đã được triển khai và kiểm thử chưa? | Code/config version, test report, audit result |
| Operational ownership | Ai vận hành và xử lý ngoại lệ? | Service owner, privacy owner, runbook, escalation |

Một bảng inventory không thay thế data map; một control checklist không chứng minh kiểm soát đang có hiệu lực. Các đầu ra cần liên kết bằng ID hoặc đường dẫn tham chiếu có quản lý phiên bản.

## 3. Bước 1 — Xác định phạm vi, mục đích và owner

Trước khi kiểm kê, chọn một phạm vi đủ rõ để có thể hoàn thành và xác minh. Phạm vi có thể là một sản phẩm, một luồng dữ liệu, một tính năng, một nền tảng dùng chung hoặc một thay đổi lớn.

Ghi tối thiểu:

- Sản phẩm/dịch vụ và nhóm người sử dụng;
- Kết quả nghiệp vụ mong muốn;
- Các tổ chức, đơn vị nội bộ và nhà cung cấp tham gia;
- Hệ thống và môi trường nằm trong phạm vi;
- Những dữ liệu cá nhân có khả năng được thu thập, tạo ra hoặc suy luận;
- Các luồng vào/ra, báo cáo, export, backup và xử lý thứ cấp;
- Phần loại trừ và lý do, cùng nơi lưu hồ sơ liên quan nếu có.

Đừng chọn phạm vi chỉ theo sơ đồ service. Ví dụ, “Customer API” còn có thể bao gồm mobile SDK, CRM, hệ thống gửi email, công cụ hỗ trợ và export cho đối tác.

| Vai trò | Trách nhiệm trong lộ trình |
| --- | --- |
| Business/Product Owner | Xác nhận mục đích, tính cần thiết, nhóm người dùng và quyết định sản phẩm |
| Data Owner | Xác nhận loại dữ liệu, quyền sử dụng, retention và chất lượng inventory |
| System/Service Owner | Xác định thành phần kỹ thuật, luồng, quyền truy cập và vận hành |
| Privacy/DPO hoặc đầu mối privacy | Hướng dẫn đánh giá tác động, quyền cá nhân, minh bạch và quản trị rủi ro |
| Security/Platform | Thiết kế và kiểm tra control bảo vệ, logging, identity, encryption, incident response |
| Data/ML Owner | Theo dõi dataset, feature, model, lineage và các bản sao phân tích |
| Vendor/Procurement Owner | Quản lý bên nhận, hợp đồng, subprocessor và việc xóa dữ liệu |
| QA/Control Tester | Xác minh control theo tiêu chí và lưu evidence |
| Risk/Executive Approver | Quyết định rủi ro tồn dư và nguồn lực theo thẩm quyền |

Một người có thể kiêm nhiều vai trò trong tổ chức nhỏ, nhưng phải xác định rõ ai chịu trách nhiệm cuối cùng và ai có quyền phê duyệt hoặc chuyển cấp.

## 4. Bước 2 — Lập system inventory và data inventory

### 4.1. Kiểm kê hệ thống trước, rồi đi sâu vào dữ liệu

Nên bắt đầu từ nhiều nguồn:

- Danh mục ứng dụng, repository và service catalog;
- Cloud account, storage bucket, database, queue, API gateway và network;
- CMDB, sơ đồ kiến trúc, deployment manifest và IaC;
- Danh sách SDK, integration, webhook, scheduled job;
- Data warehouse, BI, experiment tracker và model registry;
- Backup, archive, disaster recovery và các môi trường test;
- Hợp đồng, vendor register, quy trình hỗ trợ và ticket vận hành.

Không chỉ hỏi nhóm phát triển. Dữ liệu cá nhân thường xuất hiện ở công cụ mà product team không sở hữu, như analytics, APM, CRM, support platform hoặc dịch vụ gửi email.

### 4.2. Trường metadata của inventory

| Trường | Nội dung cần ghi |
| --- | --- |
| Asset ID | Mã duy nhất cho hệ thống, kho hoặc thành phần |
| Asset name/type | Tên và loại tài sản: API, DB, file store, queue, SDK, report |
| Environment | Development, test, staging, production, analytics, backup |
| Business purpose | Hoạt động nghiệp vụ sử dụng tài sản |
| Data categories | Nhóm dữ liệu cá nhân và dữ liệu dẫn xuất |
| Data subjects | Người dùng, trẻ em, phụ huynh, nhân viên, khách hàng hoặc nhóm khác |
| Source/owner | Nguồn phát sinh và Data Owner |
| System owner | Nhóm chịu trách nhiệm kỹ thuật |
| Location | Vùng/lãnh thổ lưu trữ và xử lý khi biết |
| Recipients | Service, bên nhận, vendor và subprocessor |
| Access model | Vai trò, service account, quyền theo object/field |
| Retention/deletion | Thời hạn, trigger, ngoại lệ và đường xóa |
| Evidence/version | Nguồn xác nhận, ngày rà soát và phiên bản tài liệu |

**Không cần đưa giá trị dữ liệu cá nhân thật vào inventory.** Thông thường chỉ cần loại trường và nơi lưu. Việc sao chép một email hoặc số định danh vào spreadsheet inventory có thể tạo ra một kho nhạy cảm mới và mở rộng số người truy cập.

### 4.3. Mẫu inventory rút gọn

| Asset ID | Thành phần | Dữ liệu | Purpose | Owner | Bên nhận |
| --- | --- | --- | --- | --- | --- |
| AST-01 | Account API | Login identifier, credential verifier | Tạo và xác thực tài khoản | Identity Owner | Account DB, security audit |
| AST-02 | Customer DB | Hồ sơ, trạng thái tài khoản | Cung cấp dịch vụ | Customer Data Owner | API, backup |
| AST-03 | Analytics SDK | Event và metadata thiết bị cần thiết | Đo chất lượng tính năng | Product Analytics Owner | Analytics vendor |
| AST-04 | Support Platform | Nội dung yêu cầu hỗ trợ | Giải quyết yêu cầu | Support Owner | Support vendor |
| AST-05 | APM/Log | Event kỹ thuật, trace và lỗi | Vận hành/an ninh | Platform Owner | Observability provider |

Đây là ví dụ giả định. Trong thực tế, mỗi asset cần được đối chiếu với cấu hình, traffic và hợp đồng, thay vì chỉ dựa trên tên trong tài liệu.

## 5. Bước 3 — Vẽ data flow và lineage

Inventory cho biết những thành phần tồn tại. Data flow cho biết một dữ liệu hoặc nhóm dữ liệu **đi qua các thành phần đó như thế nào**.

### 5.1. Cách vẽ

1. Chọn một hoạt động xử lý cụ thể, ví dụ tạo tài khoản hoặc gửi yêu cầu xóa.
2. Xác định nguồn dữ liệu và mục đích tại nguồn.
3. Vẽ các hệ thống nhận, biến đổi, lưu, truy vấn, xuất hoặc xóa.
4. Ghi trường dữ liệu theo từng cạnh, không chỉ ghi “PII”.
5. Đánh dấu trust boundary, vùng xử lý, vendor và môi trường.
6. Ghi quyền truy cập, cơ chế bảo vệ, retention và bản sao.
7. Xác định luồng phụ: retry, dead-letter queue, cache, log, backup, report và export.
8. Xác nhận sơ đồ với owner của từng thành phần.

~~~mermaid
flowchart LR
    U[Người dùng] --> WEB[Web / Mobile]
    WEB --> API[API Gateway]
    API --> S[Business Service]
    S --> DB[(Operational DB)]
    S --> Q[Event Queue]
    Q --> A[Analytics]
    S --> V[External Vendor]
    S --> LOG[Logs / APM]
    DB --> BI[Warehouse / BI]
    DB --> B[Backup]
    A --> AV[Analytics Provider]
    V --> VP[Provider Systems]
~~~

Trên sơ đồ thực tế, nên ghi tên trường hoặc nhóm trường trên từng mũi tên, ví dụ accountRef, eventCode, contactEmail, messageBody. Tên một mũi tên là “customer data” thường quá chung để xác định có thể bỏ trường nào hoặc cần hạn chế ở đâu.

### 5.2. Lập data lineage

Lineage trả lời dữ liệu gốc được sao chép, biến đổi hoặc suy luận thành dữ liệu nào:

| Dữ liệu nguồn | Biến đổi | Dữ liệu dẫn xuất | Nơi sử dụng |
| --- | --- | --- | --- |
| Ngày đăng nhập | Đếm theo tuần | Login frequency | Analytics |
| Lịch sử khóa học | Tính tiến độ | Completion score | Learning dashboard |
| Nội dung ticket | Trích category | Support topic label | Báo cáo vận hành |
| Giao dịch | Tổng hợp theo tháng | Spending band | Fraud/risk analytics |

Dữ liệu dẫn xuất vẫn có thể liên quan đến cá nhân hoặc cho phép suy luận về họ. Không loại nó khỏi inventory chỉ vì không còn nguyên giá trị nguồn.

### 5.3. Kiểm tra các bản sao ít được chú ý

- Cache và CDN;
- Queue retry/dead-letter;
- Search index và vector database;
- Export CSV/PDF và file tạm;
- APM, crash report, debug log;
- Notebook, local workspace và experiment tracker;
- Backup, snapshot và disaster recovery;
- Nhà cung cấp và nhà thầu phụ.

Nếu không thể xác nhận một đường dữ liệu, ghi trạng thái **unknown**, owner và thời hạn điều tra. Không giả định “không thấy trong sơ đồ” có nghĩa “không tồn tại”.

## 6. Bước 4 — Gắn mục đích, chủ thể và điều kiện xử lý

Một inventory kỹ thuật không tự trả lời tổ chức có được xử lý dữ liệu theo cách đó hay không. Cần kết hợp với processing register để liên kết mục đích cụ thể, căn cứ hoặc điều kiện xử lý được xác định theo quy định áp dụng, nhóm cá nhân liên quan, loại dữ liệu cần thiết, bên quyết định, bên xử lý, bên nhận, thông báo, lựa chọn, retention, xóa và quyền được hỗ trợ.

### Mẫu purpose-to-data mapping

| Purpose ID | Mục đích | Dữ liệu cần | Cá nhân | Thành phần | Bên nhận | Retention |
| --- | --- | --- | --- | --- | --- | --- |
| P-01 | Đăng nhập | Định danh đăng nhập, credential verifier | Người dùng | Identity service | DB, security tooling | Theo chính sách tài khoản |
| P-02 | Cung cấp khóa học | Account reference, tiến độ | Học viên | Learning service | Backup, báo cáo cần thiết | Theo vòng đời dịch vụ |
| P-03 | Gửi thông báo | Contact endpoint, loại thông báo | Người dùng | Notification service | Email provider | Theo mục đích và hợp đồng |
| P-04 | Đo chất lượng tính năng | Event code, timestamp cần thiết | Người dùng | Analytics pipeline | Analytics vendor | Theo chính sách analytics |

Ví dụ không xác định thay căn cứ pháp lý. Mỗi mục đích cần được đánh giá theo khu vực, vai trò các bên, loại dữ liệu và hoạt động thực tế. Một trường có thể được dùng cho nhiều mục đích, nhưng phải ghi rõ từng mục đích và điều kiện riêng thay vì gộp chung.

### Kiểm tra data minimization

Với từng trường:

1. Có thực sự cần để đạt mục đích?
2. Có thể dùng mã tham chiếu hoặc dữ liệu tổng hợp?
3. Có thể hỏi muộn hơn, khi tính năng cần?
4. Có thể giảm độ chính xác, thời gian hoặc độ chi tiết?
5. Có thể chỉ xử lý tại nguồn, không gửi sang dịch vụ khác?
6. Có thể bỏ khỏi log, export hoặc report?

Nếu câu trả lời cho “vì sao cần” không rõ, tạo action để Product/Data Owner quyết định trước khi triển khai hoặc mở rộng xử lý.

## 7. Bước 5 — Đánh giá rủi ro và ưu tiên

Rủi ro quyền riêng tư nên mô tả tác động có thể xảy ra **đối với cá nhân**, không chỉ đối với tài sản kỹ thuật hoặc khả năng bị phạt.

Một kịch bản tốt gồm: **nguyên nhân/điều kiện → sự kiện xử lý → dữ liệu/người liên quan → tác hại có thể → biện pháp hiện tại → điểm chưa được kiểm soát**.

Ví dụ: một analytics SDK được cấu hình gửi email và nội dung màn hình cùng event. Nhân viên vendor có quyền truy cập workspace rộng hơn nhu cầu. Nếu dữ liệu được xem hoặc tái sử dụng ngoài mục đích, người dùng có thể mất kiểm soát thông tin liên hệ và nội dung riêng tư.

| Mức ưu tiên minh họa | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| Critical | Đang lộ dữ liệu nhạy cảm/quy mô lớn hoặc ảnh hưởng nghiêm trọng | Khoanh vùng ngay, chuyển cấp, quyết định khẩn |
| High | Có đường truy cập sai quyền hoặc thiếu control quan trọng | Ưu tiên trong đợt triển khai gần nhất, có biện pháp tạm |
| Medium | Control tồn tại nhưng thiếu coverage, bằng chứng hoặc review | Lập kế hoạch và theo dõi thời hạn |
| Low | Rủi ro hạn chế, có control phù hợp và bằng chứng | Duy trì kiểm tra định kỳ |

Đây chỉ là thang minh họa; áp dụng thang và ngưỡng đã được tổ chức phê duyệt. Không dùng điểm số đơn giản để hạ thấp tác động nghiêm trọng đến trẻ em hoặc trường hợp dữ liệu khó thu hồi.

### Liên kết với DPIA/PIA

Inventory và mapping là đầu vào quan trọng cho DPIA/PIA: mô tả hoạt động, mục đích, luồng, nhóm dữ liệu, bên nhận và bối cảnh. Kết quả risk assessment chỉ ra control nào cần thực hiện, ai chịu trách nhiệm và điều kiện nào phải đạt trước khi phát hành. Khi dữ liệu, công nghệ, mục đích, quy mô hoặc bên nhận thay đổi đáng kể, phải xem xét lại sàng lọc DPIA và hồ sơ hiện có theo quy định/chính sách áp dụng.

## 8. Bước 6 — Chuyển rủi ro thành mục tiêu kiểm soát

Không bắt đầu bằng việc chọn công cụ. Bắt đầu bằng **kết quả kiểm soát cần đạt**.

| Rủi ro | Control objective | Control kỹ thuật có thể dùng |
| --- | --- | --- |
| API trả dữ liệu của tenant khác | Người gọi chỉ đọc được đối tượng và trường được phép | Tenant isolation, object/field authorization, DTO allowlist |
| SDK gửi trường thừa | Chỉ event và trường được phê duyệt rời khỏi ứng dụng | Event schema, egress filter, consent/purpose gate khi áp dụng |
| Log ghi nội dung ticket | Log không chứa raw personal payload không cần thiết | Structured logging allowlist, redaction, marker scan |
| Export công khai | File xuất riêng tư theo mặc định và chỉ người được phép tải | Private storage, short-lived access, policy-as-code |
| Dữ liệu hết hạn còn trong cache/index | Bản sao hết hạn được xử lý trong mọi kho liên quan | TTL, deletion workflow, downstream reconciliation |
| Vendor giữ dữ liệu quá hạn | Bên nhận tuân thủ retention và yêu cầu xóa theo thỏa thuận | Vendor API/process, contractual control, deletion evidence |

### Chọn đúng lớp thực thi

| Lớp | Ví dụ control | Khi nào hữu ích |
| --- | --- | --- |
| Product/UX | Form tối thiểu, lựa chọn riêng, thông báo theo ngữ cảnh | Ngăn thu thập và sử dụng ngoài kỳ vọng |
| API/application | Authorization, DTO allowlist, purpose gate | Kiểm soát request/response và hành động |
| Database/storage | RBAC, row/column policy, encryption, private bucket | Bảo vệ dữ liệu lưu và bản xuất |
| Pipeline/analytics | Schema contract, field filtering, retention | Ngăn dữ liệu thừa lan sang kho phụ |
| Identity/keys | Least privilege, short-lived credentials, key rotation | Hạn chế truy cập và tác động khi bí mật bị lộ |
| Observability | Log allowlist, masking, restricted traces | Không biến log thành kho dữ liệu thứ hai |
| Vendor | Data contract, access boundary, retention/deletion | Quản lý rủi ro ở bên nhận |
| Governance/operations | Approval, runbook, review, escalation | Duy trì kiểm soát khi hệ thống thay đổi |

Một control có thể cần nhiều lớp. Ví dụ, không đưa email vào analytics nên được thực hiện ngay ở event producer và kiểm tra lại ở egress/schema validation; chỉ dựa vào vendor cam kết xóa trường không xử lý được việc gửi thừa ngay từ đầu.

## 9. Bước 7 — Thiết kế control kỹ thuật có thể kiểm thử

### 9.1. Tối thiểu hóa response và phân quyền API

Ví dụ Java/Spring:

~~~java
public record CustomerSummary(
    String accountRef,
    String displayName,
    String accountStatus
) {}

@Service
public class CustomerQueryService {
    private final CustomerRepository repository;
    private final CustomerPolicy policy;

    public CustomerQueryService(
        CustomerRepository repository,
        CustomerPolicy policy
    ) {
        this.repository = repository;
        this.policy = policy;
    }

    public CustomerSummary getSummary(
        CallerContext caller,
        String accountRef
    ) {
        Customer customer = repository
            .findByTenantAndId(caller.tenantId(), accountRef)
            .orElseThrow(NotFoundException::new);

        if (!policy.canReadSummary(caller, customer)) {
            throw new NotFoundException();
        }

        return new CustomerSummary(
            customer.getId(),
            customer.getDisplayName(),
            customer.getAccountStatus()
        );
    }
}
~~~

Đoạn code minh họa ý tưởng **kiểm tra tại server và trả DTO chỉ gồm trường cần thiết**. Repository, principal và policy phải được triển khai phù hợp. Trong hệ thống thực, nên dùng projection để không tải các cột nhạy cảm nếu không cần; kiểm thử thêm export, search, nested object và các endpoint khác. Không tin vào việc giao diện chỉ ẩn trường.

### 9.2. Event schema allowlist

Ví dụ event analytics tối thiểu:

~~~json
{
  "eventName": "course.started",
  "accountRef": "synthetic-account-42",
  "courseCategory": "language",
  "occurredAt": "2026-11-30T03:00:00Z"
}
~~~

Không gửi email, tên, nội dung học viên, token hoặc ID nội bộ có thể truy cập trực tiếp nếu không cần. Mã tham chiếu vẫn có thể liên kết tới cá nhân; cần kiểm soát khả năng liên kết và retention.

Schema cần danh sách event/field được duyệt, mục đích và owner, validation ở producer/consumer hoặc egress, versioning, quy trình review khi thêm trường, test từ chối event ngoài allowlist và theo dõi SDK, server-side event cùng retry queue.

### 9.3. Logging an toàn

Sự kiện audit có thể chỉ cần:

~~~json
{
  "eventType": "customer.record.view",
  "actorRef": "staff-182",
  "resourceRef": "synthetic-account-42",
  "outcome": "allowed",
  "purposeCode": "CUSTOMER_SUPPORT",
  "occurredAt": "2026-11-30T03:00:00Z"
}
~~~

Không ghi password, access token, giấy tờ, nội dung ticket hoặc nguyên request/response chỉ để thuận tiện debug. Dùng fixture giả có marker để kiểm tra application log, reverse proxy, APM, crash reporting và dead-letter queue; lưu kết quả scan đã lọc.

### 9.4. Storage mặc định private

Đối với file export hoặc tài liệu chứa dữ liệu cá nhân:

- Private by default;
- Cấp quyền theo identity và phạm vi;
- Link truy cập ngắn hạn khi thực sự cần;
- Tách quyền tạo, đọc, chia sẻ và xóa;
- Policy-as-code chặn cấu hình public không được phê duyệt;
- Quét cấu hình runtime và drift;
- Kiểm thử truy cập ẩn danh, khác tenant, hết hạn và cache/CDN.

### 9.5. Retention và deletion orchestration

~~~mermaid
flowchart TD
    A[Approved deletion request / retention trigger] --> B[Resolve data lineage]
    B --> C[Check valid hold or exception]
    C --> D[Delete or restrict primary DB]
    D --> E[Cache / search / queue / export]
    E --> F[Vendor and downstream systems]
    F --> G[Backup lifecycle and post-restore handling]
    G --> H[Reconcile outcomes]
    H --> I[Record minimal evidence and respond]
    H -->|Failure| J[Retry / escalation / risk review]
    J --> H
~~~

Không phải mọi nền tảng backup đều hỗ trợ xóa một bản ghi riêng lẻ ngay lập tức. Chính sách phải mô tả vòng đời backup, giới hạn truy cập, hạn tồn tại và cách bảo đảm dữ liệu đã xóa không được phục vụ lại sau restore. Ngoại lệ giữ dữ liệu phải có căn cứ, phạm vi và người phê duyệt.

## 10. Bước 8 — Chọn thứ tự triển khai theo rủi ro và phụ thuộc

Roadmap không nên chỉ xếp theo mức dễ làm. Hãy xét tác động tới cá nhân nếu không xử lý, khả năng khai thác hoặc mức phơi lộ, số hệ thống và luồng bị ảnh hưởng, phụ thuộc giữa control, khả năng giảm rủi ro nhanh bằng biện pháp tạm, effort/nguồn lực và điều kiện pháp lý/hợp đồng.

Một control nền tảng như định danh, data contract hoặc logging chuẩn có thể mở đường cho nhiều kiểm soát khác. Tuy nhiên, nếu một đường dữ liệu đang công khai, phải khoanh vùng ngay thay vì chờ hoàn thành chương trình inventory toàn tổ chức.

| Ưu tiên | Ví dụ công việc | Lý do |
| --- | --- | --- |
| P0 — Contain now | Tắt public link, thu hồi token, dừng SDK gửi dữ liệu sai | Ngăn tác hại đang diễn ra |
| P1 — Foundation | Owner, inventory, data map, mục đích, luồng vendor | Tạo nguồn sự thật để thiết kế control |
| P1 — High-risk controls | API authorization, private storage, log redaction, consent/purpose gate | Giảm các đường lộ và dùng sai phổ biến |
| P2 — Lifecycle | Retention, deletion orchestration, DSR workflow, backup restore | Bảo vệ toàn bộ vòng đời |
| P2 — Evidence/automation | CI tests, policy-as-code, monitoring và control report | Phát hiện regression và chứng minh hiệu lực |
| P3 — Optimization | Coverage, automation mở rộng, metrics nâng cao | Duy trì và cải tiến theo quy mô |

Đây là thứ tự tham khảo. Mức ưu tiên thực tế phải dựa trên đánh giá rủi ro và nghĩa vụ của tổ chức, không phải một bảng xếp hạng cố định.

## 11. Lộ trình triển khai theo giai đoạn

### Giai đoạn 0 — Khởi động và xử lý điểm nóng

**Mục tiêu:** thống nhất phạm vi và ngăn những nguy cơ rõ ràng đang diễn ra.

Hoạt động: chỉ định sponsor, Product Owner, Data Owner và privacy/security leads; chọn sản phẩm/luồng ưu tiên; xác định đường public, quyền quá rộng, secret hoặc log đang lộ dữ liệu; containment có kiểm soát khi cần; ghi giả định và phần chưa biết.

Đầu ra: project charter, owner map, danh sách điểm nóng, quyết định xử lý khẩn và phạm vi inventory.

### Giai đoạn 1 — Inventory và mapping

**Mục tiêu:** hiểu dữ liệu, mục đích, hệ thống, bên nhận và bản sao.

Hoạt động: thu thập system inventory từ repository, cloud và vendor; lập data inventory và processing register; vẽ luồng, lineage, trust boundary; xác nhận owner, mục đích, data subjects, recipient và retention; ghi điểm chưa xác minh với owner và hạn điều tra.

Đầu ra: inventory có xác nhận, data-flow map, processing register, vendor register và coverage report.

### Giai đoạn 2 — Risk assessment và control design

**Mục tiêu:** chuyển phát hiện thành tiêu chí kỹ thuật có thể nghiệm thu.

Hoạt động: sàng lọc DPIA/PIA và đánh giá rủi ro; mô tả scenario, tác động cá nhân và control hiện tại; chọn control objective; xác định vị trí thực thi, owner, phụ thuộc và acceptance criteria; phê duyệt thiết kế và rủi ro tồn dư dự kiến.

Đầu ra: risk register, control matrix, kiến trúc mục tiêu, backlog và decision log.

### Giai đoạn 3 — Xây dựng và triển khai

**Mục tiêu:** đưa control vào ứng dụng, nền tảng và quy trình.

Hoạt động: API/field authorization, schema allowlist và minimization; log/telemetry redaction và storage private; consent/purpose state và DSR workflow; retention/deletion jobs, downstream reconciliation; vendor configuration, hợp đồng và egress control; runbook, đào tạo, quyền vận hành và xử lý ngoại lệ.

Đầu ra: code/config đã triển khai, runbook, policy, test và evidence.

### Giai đoạn 4 — Xác minh và phát hành

**Mục tiêu:** chứng minh control hoạt động trên phiên bản định phát hành.

Hoạt động: positive/negative tests; kiểm tra API, UI, storage, log, queue, vendor và backup theo phạm vi; kiểm tra retention, quyền cá nhân và phục hồi; rà rủi ro tồn dư, exception và action còn mở; phê duyệt điều kiện phát hành và bàn giao vận hành.

Đầu ra: test/evidence report, sign-off, release decision và danh sách theo dõi.

### Giai đoạn 5 — Theo dõi và cải tiến

**Mục tiêu:** duy trì control khi sản phẩm và hệ sinh thái thay đổi.

Hoạt động: monitor truy cập, export, cấu hình public, log và luồng vendor; đo KPI về inventory coverage, control test, deletion và DSR; rà soát định kỳ và khi có trigger thay đổi; RCA/CAPA sau phát hiện hoặc sự cố; cập nhật Profile/roadmap, ngân sách và owner.

Đầu ra: monitoring report, audit, CAPA, revised inventory và roadmap kỳ tiếp theo.

## 12. Control matrix — nối rủi ro với kỹ thuật

| Risk ID | Control objective | Control | Vị trí | Owner | Test/evidence |
| --- | --- | --- | --- | --- | --- |
| R-01: API trả dữ liệu vượt quyền | Actor chỉ đọc object/field được phép | Tenant + object + field authorization | Service/DB | API Owner | Negative integration tests |
| R-02: Analytics nhận field thừa | Chỉ event allowlist được gửi | Schema validation và egress filter | Client/server event producer | Analytics Owner | Payload scan |
| R-03: Log chứa payload | Không lưu raw PII không cần thiết | Structured logging/redaction | App/APM/proxy | Platform Owner | Synthetic marker scan |
| R-04: Export public | Không truy cập ẩn danh | Private storage và policy enforcement | Object storage/API | Storage Owner | Anonymous/cross-tenant tests |
| R-05: Data retention sai | Dữ liệu hết hạn không tiếp tục phục vụ | Retention + deletion orchestration | DB/cache/index/vendor | Data Owner | Delete/restore reconciliation |
| R-06: DSR bị bỏ sót | Yêu cầu được xử lý đúng quy trình và hạn | Case workflow/deadline/escalation | Privacy Operations | Privacy Ops Owner | Scenario test và case audit |
| R-07: Vendor giữ dữ liệu ngoài phạm vi | Dữ liệu chỉ xử lý trong điều kiện đã duyệt | Contract, access, retention, deletion | Vendor boundary | Vendor Owner | Review và deletion evidence |

Mỗi control nên có Control ID và version, risk/requirement liên quan, kết quả mong đợi, owner và system boundary, cấu hình/code triển khai, test procedure và acceptance criteria, evidence location/classification, frequency/monitoring và xử lý khi fail.

## 13. Bằng chứng và tiêu chí nghiệm thu

Một control chỉ nên được ghi là đã triển khai khi có evidence phù hợp với tuyên bố.

| Tuyên bố | Bằng chứng yếu | Bằng chứng mạnh hơn |
| --- | --- | --- |
| API bảo vệ dữ liệu theo tenant | “Đã thêm annotation bảo mật” | Test với principal khác tenant và object trong fixture; không trả dữ liệu |
| Analytics không thu email | “Đã tắt field trên dashboard” | Payload capture từ client/server và test schema ở egress |
| Log đã được mask | Ảnh cấu hình filter | Synthetic marker scan trên app log, APM và error tracker |
| File export private | “Bucket được tạo private” | Runtime check, anonymous URL, expiry, CDN và quyền khác tenant |
| Xóa dữ liệu thành công | Ticket có trạng thái Done | Đối soát DB/cache/index/queue/vendor trong phạm vi, cùng kiểm thử restore |
| Vendor tuân thủ xóa | Email cam kết chung | Bằng chứng theo phạm vi, thời hạn và nghĩa vụ hợp đồng có thể kiểm tra |

### Điều kiện nghiệm thu mẫu cho API

1. Người được phép xem đúng tập trường đã định nghĩa.
2. Người khác tenant không đọc được object.
3. Người cùng tenant nhưng thiếu quyền không đọc trường hạn chế.
4. Thêm trường vào entity không tự đưa trường đó vào response.
5. Export/search/nested endpoints tuân theo cùng policy.
6. Log không chứa raw response hoặc dữ liệu nhạy cảm không cần thiết.
7. Test chạy trên build và policy version đã ghi.

### Metadata evidence

~~~yaml
evidenceId: "PRIV-EVD-API-014"
controlId: "CTRL-API-01"
riskId: "R-01"
testId: "CROSS-TENANT-NEGATIVE"
applicationVersion: "release-2.4.0"
policyVersion: "authorization-v5"
environment: "staging-synthetic"
executedAt: "2026-11-30T03:00:00Z"
expected: "No customer fields returned"
observed: "Request denied; empty response body"
status: "PASS"
reviewerRole: "privacy-control-reviewer"
limitations:
  - "Production monitoring verified separately"
~~~

Các giá trị chỉ minh họa. Evidence không nên chứa thông tin cá nhân thật, token hoặc raw payload. Dùng fixture tổng hợp và lưu hiện vật ở nơi có phân quyền, retention và tính toàn vẹn phù hợp.

## 14. Quản lý phụ thuộc, thay đổi và exception

### 14.1. Phụ thuộc giữa control

- Không thể kiểm soát retention nếu chưa xác định dữ liệu và bản sao ở đâu.
- Không thể thực hiện deletion end-to-end nếu chưa có lineage và owner của hệ thống downstream.
- Không thể đo analytics minimization nếu chưa có event schema và mục đích.
- Không thể nghiệm thu API authorization nếu chưa có ma trận vai trò/object/field.
- Không thể xác định nghĩa vụ vendor nếu chưa biết dữ liệu thực tế được gửi và bên nhận.

Roadmap cần ghi rõ dependency và tránh đánh dấu một control hoàn thành chỉ vì một phần đã triển khai.

### 14.2. Trigger cập nhật

Kích hoạt cập nhật inventory/risk/control khi thêm trường hoặc nhóm người dùng; thay mục đích xử lý; thêm API, SDK, event, model, analytics hoặc nhà cung cấp; chuyển vùng xử lý; kéo dài retention; có sự cố, khiếu nại hoặc phát hiện mới; hoặc có thay đổi pháp luật, hợp đồng và policy nội bộ.

Đưa privacy review vào change management và design review. Không đợi đến đợt audit thường niên mới phát hiện một SDK đã được triển khai từ nhiều tháng trước.

### 14.3. Quản lý ngoại lệ

Nếu chưa thể triển khai control:

1. Ghi control/risk ID và phạm vi ảnh hưởng.
2. Mô tả lý do, thời hạn và lựa chọn thay thế.
3. Đánh giá rủi ro tồn dư đối với cá nhân.
4. Chỉ định owner, người duyệt và mốc hết hạn.
5. Thiết lập biện pháp tạm và monitoring tăng cường nếu phù hợp.
6. Rà soát lại trước ngày hết hạn.

Exception không được tự động gia hạn. Nếu rủi ro nghiêm trọng hoặc quy định không cho phép tiếp tục xử lý trong tình trạng đó, phải hoãn/tắt hoạt động liên quan và chuyển cấp đúng thẩm quyền.

## 15. KPI theo dõi lộ trình và hiệu lực

| Nhóm | KPI gợi ý | Điều cần cẩn trọng |
| --- | --- | --- |
| Inventory | Tỷ lệ asset/flow có owner, purpose và ngày xác nhận | Một file cũ không được tính là inventory đã xác minh |
| Mapping | Tỷ lệ luồng có source, destination, fields và retention | Cần phân biệt confirmed với unknown |
| Vendor | Tỷ lệ bên nhận có review hiện hành | Không chỉ đếm hợp đồng đã ký |
| Risk | Tỷ lệ action ưu tiên cao được hoàn tất và kiểm chứng | Không dùng ticket closed thay evidence |
| Technical control | Tỷ lệ control pass trong lần test gần nhất | Ghi rõ phạm vi, phiên bản và skipped tests |
| Deletion | Tỷ lệ deletion case có đối soát mọi kho trong phạm vi | Không tuyên bố mọi backup đã xóa nếu chưa xác minh |
| DSR | Tỷ lệ yêu cầu hoàn tất đúng hạn theo định nghĩa đã duyệt | Bao gồm yêu cầu quá hạn còn mở trong cohort phù hợp |
| Exceptions | Số exception quá hạn hoặc không owner | Không để ngoại lệ tạm thành vĩnh viễn |
| Training | Tỷ lệ đạt đánh giá tình huống theo vai trò | Completion rate không đo khả năng áp dụng |
| Incidents | Thời gian khoanh vùng, số lỗi tái diễn và CAPA hiệu lực | Không dùng số sự cố thấp như bằng chứng duy nhất |

Mỗi KPI cần định nghĩa tử số, mẫu số, cohort, kỳ, owner, nguồn dữ liệu và quy tắc ngoại lệ. Dashboard chỉ nên hiển thị metadata tối thiểu; tránh công khai tên hoặc nội dung yêu cầu quyền riêng tư tới người không cần biết.

## 16. Ví dụ roadmap 90 ngày

Bảng dưới đây là lịch tham khảo cho một sản phẩm có quy mô vừa; không phải cam kết thời gian hoặc yêu cầu chung.

| Thời gian | Trọng tâm | Hoạt động | Đầu ra |
| --- | --- | --- | --- |
| Tuần 1–2 | Scope và điểm nóng | Chọn hệ thống, owner, rà public exposure, quyền rộng và log | Charter, owner map, urgent actions |
| Tuần 3–4 | Inventory và mapping | Thu asset, data categories, purpose, flow và vendor | Inventory, DFD, processing register |
| Tuần 5–6 | Risk và thiết kế | DPIA screening, risk register, control objectives | Risk/control matrix, design decisions |
| Tuần 7–9 | Control nền tảng | API authorization, event allowlist, log redaction, storage private | Code/config và automated tests |
| Tuần 10–11 | Lifecycle | DSR workflow, retention/deletion và vendor reconciliation | Runbook, deletion evidence |
| Tuần 12–13 | Xác minh và vận hành | Test, reviewer, release decision, dashboard và handover | Evidence pack, KPI baseline, next roadmap |

Nếu phát hiện rủi ro cấp bách ở bất kỳ tuần nào, cần xử lý ngay theo quy trình ứng phó; không chờ đến tuần dự kiến của bảng.

### Mẫu kế hoạch hành động

| Action ID | Control/Risk | Công việc | Owner | Dependency | Due date | Acceptance criteria | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ACT-01 | INV-01 | Xác nhận inventory Account/Support | Data Owner | System list | [Ngày] | Owner và fields được xác nhận | Planned |
| ACT-02 | R-01/CTRL-01 | Thêm tenant/object authorization | API Owner | Role matrix | [Ngày] | Negative tests pass | Planned |
| ACT-03 | R-02/CTRL-02 | Egress schema allowlist | Analytics Owner | Purpose map | [Ngày] | Event ngoài schema bị chặn | Planned |
| ACT-04 | R-03/CTRL-03 | Redact logs | Platform Owner | Log sink inventory | [Ngày] | Marker không xuất hiện ở sink | Planned |
| ACT-05 | R-05/CTRL-05 | Deletion reconciliation | Data Owner | Data lineage | [Ngày] | DB/cache/index/vendor được đối soát | Planned |

Các ngày và trạng thái cần thay bằng cam kết của dự án. Không để một action không có owner hoặc acceptance criteria đo được.

## 17. Tình huống thực hành: đưa inventory vào control cho nền tảng học tập

**Bối cảnh:** một nền tảng học trực tuyến xử lý tài khoản học viên, tiến độ học, ticket hỗ trợ và analytics. Hệ thống dùng Java/Spring Boot, PostgreSQL, Redis, queue, email provider và analytics SDK. Một số người dùng là trẻ em.

### 17.1. Inventory phát hiện

- contactEmail nằm trong Account DB và email provider;
- messageBody nằm trong Support DB nhưng cũng đi vào APM do request logging;
- courseProgress được phát trong event queue và warehouse;
- Redis cache giữ dữ liệu hồ sơ lâu hơn vòng đời tài khoản;
- SDK analytics nhận thêm identifier do cấu hình mặc định;
- Vendor support có quyền tải toàn bộ ticket thay vì ticket được phân công.

### 17.2. Phân tích rủi ro

| Finding | Tác động cá nhân có thể có | Ưu tiên |
| --- | --- | --- |
| Nội dung ticket vào APM | Nhân viên/vendor observability tiếp cận nội dung riêng tư không cần thiết | High |
| Event analytics có identifier và tiến độ chi tiết | Liên kết lịch sử học tập ngoài mục đích dự kiến | High |
| Cache không được xóa cùng tài khoản | Dữ liệu còn truy cập sau yêu cầu xóa | High |
| Support vendor có quyền quá rộng | Người không cần thiết đọc nội dung ticket | High |

### 17.3. Control và thứ tự thực hiện

1. **Khoanh vùng log:** ngừng ghi request body, hạn chế quyền APM, rà bản sao đã tồn tại và xác định yêu cầu xử lý.
2. **Event allowlist:** chỉ phát event và thuộc tính cần, đánh giá identifier/consent theo mục đích và quy định áp dụng.
3. **Cache lifecycle:** bổ sung TTL, invalidation và deletion reconciliation có kiểm thử.
4. **Vendor access:** chuyển từ quyền tải rộng sang phân quyền theo ticket/assignment, review subprocessor và retention.
5. **Evidence:** test marker log, payload contract, cache purge, cross-tenant/assignment và vendor review.
6. **Governance:** cập nhật inventory, DPIA nếu cần, policy, owner, runbook và KPI.

### 17.4. Điều kiện đóng

Không đóng action chỉ vì code đã merge. Cần xác nhận control trên build và cấu hình triển khai, có kết quả test, biết rõ phần chưa thể xác minh ở vendor/backup, và có người chịu trách nhiệm với rủi ro tồn dư. Nếu dữ liệu đã rò rỉ trước đó, việc khắc phục kỹ thuật không thay thế đánh giá sự cố và nghĩa vụ thông báo/hỗ trợ cá nhân.

### Câu hỏi tự đánh giá

1. Vì sao một danh sách system inventory chưa đủ để viết deletion workflow?
2. Nếu data map không biết một queue có dead-letter queue, rủi ro nào có thể bị bỏ sót?
3. Khi nào cần control ở producer và khi nào cần thêm kiểm tra ở egress?
4. Tại sao policy “log không được chứa PII” cần owner, test và bằng chứng?
5. Nếu vendor chưa xác nhận đã xóa, action có thể đóng không? Cần ghi giới hạn nào?
6. Một control high-risk chưa kiểm thử có thể được coi là hoàn tất vì đã merge code không?

## 18. Checklist từ inventory đến control

| Hạng mục | Tiêu chí đạt |
| --- | --- |
| Scope | Có sản phẩm, mục đích, nhóm người dùng và phần ngoài phạm vi |
| Owner | Data owner, system owner, privacy/security và người phê duyệt được xác định |
| Inventory | Có asset, data category, subject, purpose, location và version |
| Mapping | Có nguồn/đích/field, biến đổi, trust boundary, vendor và bản sao |
| Processing | Có mục đích, căn cứ được đánh giá, recipient, retention và quyền |
| Risk | Có scenario mô tả tác hại tới cá nhân, priority và owner |
| Control objective | Mỗi risk ưu tiên có kết quả kiểm soát đo được |
| Design | Có vị trí thực thi, dependency, exception và acceptance criteria |
| Implementation | Code/config/process có version, owner và change record |
| Testing | Positive/negative test, scope, fixture và build được ghi |
| Evidence | Metadata, artifact, reviewer, access và retention an toàn |
| Release | Có quyết định, rủi ro tồn dư và điều kiện còn mở |
| Operation | Có runbook, alert, monitoring và escalation |
| Lifecycle | Retention, DSR, deletion, vendor và backup được bao phủ |
| Improvement | KPI, review trigger, RCA/CAPA và roadmap kỳ tiếp theo |

## 19. Ghi nhớ

- **Inventory là điểm bắt đầu, không phải đích đến.** Cần nối tài sản với dữ liệu, mục đích, người liên quan, luồng, bên nhận và retention.
- **Data mapping tìm ra bản sao và điểm mù.** Đừng bỏ qua log, queue, cache, export, backup, feature store và nhà cung cấp.
- **Risk phải mô tả tác động đến cá nhân.** Từ đó mới xác định control objective phù hợp và thứ tự ưu tiên.
- **Control kỹ thuật phải có chỗ thực thi và tiêu chí kiểm thử.** Policy cần thành code, cấu hình, quy trình, owner và bằng chứng.
- **Roadmap phải đi kèm phụ thuộc và quyết định.** Một control chưa có test hoặc bằng chứng chưa nên được tuyên bố hoàn tất.
- **Duy trì bằng monitoring và change trigger.** Khi dữ liệu, mục đích, hệ thống, vendor hoặc quy định thay đổi, inventory và control cần được rà soát lại.
