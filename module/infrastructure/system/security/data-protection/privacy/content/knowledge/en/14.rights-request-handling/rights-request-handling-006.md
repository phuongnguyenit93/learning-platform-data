# Tìm dữ liệu trên nhiều hệ thống

Một học viên gửi yêu cầu: “Cho tôi biết nền tảng đang lưu những dữ liệu nào về tôi.” Nhân viên hỗ trợ mở bảng hồ sơ, tìm thấy email và tên, rồi trả lời rằng chỉ có hai trường đó. Tuy nhiên, cùng học viên còn có bài làm trong object storage, kết quả kiểm tra ở một dịch vụ riêng, lịch tương tác trong kho phân tích, ticket hỗ trợ, sự kiện trong hàng đợi và một số dữ liệu đã gửi tới nhà cung cấp thông báo. **Tìm được một bản ghi đúng không có nghĩa đã tìm đủ dữ liệu liên quan đến yêu cầu.**

Bài thuộc chương **Tiếp nhận và xử lý yêu cầu** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Trọng tâm là **tìm dữ liệu cá nhân trên nhiều hệ thống** (*cross-system personal data discovery*) để phục vụ xử lý quyền của chủ thể dữ liệu: truy cập, yêu cầu cung cấp, chỉnh sửa, hạn chế, phản đối, xóa và những quyền khác theo luật áp dụng. Bài liên hệ với mục đích xử lý, tối thiểu hóa, thông báo minh bạch, *Privacy by Design*, quản lý chia sẻ, lưu giữ và đánh giá tác động quyền riêng tư.

> **Nguyên tắc:** Muốn đáp ứng một yêu cầu quyền, trước hết phải biết **dữ liệu có thể đang tồn tại ở đâu và liên kết với chủ thể bằng khóa nào**. Việc tìm kiếm phải **đúng người, đúng phạm vi, đủ các đích liên quan, có bằng chứng và không tạo thêm bản sao dữ liệu cá nhân không cần thiết**. “Không có kết quả” chỉ có ý nghĩa khi biết mình đã tìm **ở những nguồn nào, bằng cách nào và với giới hạn gì**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích tại sao tìm dữ liệu trong một database không đủ cho yêu cầu quyền ở kiến trúc phân tán.
2. Xác định phạm vi tìm kiếm theo **chủ thể, quyền, mục đích xử lý, hoạt động, hệ thống, bên nhận, thời gian và pháp luật áp dụng**.
3. Sử dụng data inventory, sơ đồ luồng dữ liệu và data lineage để lập kế hoạch khám phá dữ liệu.
4. Giải quyết nhiều loại khóa định danh: account ID, student ID, external ID, tenant-scoped ID, email cũ, pseudonym, session và khóa liên kết.
5. Thiết kế truy vấn có giới hạn để tìm dữ liệu trong database, object storage, search index, event/log, warehouse và dữ liệu không cấu trúc.
6. Phân biệt tìm thấy, có thể truy xuất, có liên quan, thuộc phạm vi đáp ứng và được phép tiết lộ.
7. Điều phối các connector và nhà cung cấp, quản lý retry, snapshot, đối soát và bằng chứng.
8. Phát hiện lỗ hổng phạm vi, false negative, ID nhầm chủ thể và rủi ro trong dữ liệu dẫn xuất.
9. Xây kiểm thử nhiều hệ thống và tiêu chí hoàn thành mà không tuyên bố bao phủ tuyệt đối thiếu căn cứ.

## 2. Tại sao dữ liệu của một người nằm ở nhiều nơi?

Trong một hệ thống học trực tuyến, mỗi tính năng có thể có kho riêng:

| Hoạt động xử lý | Nơi dữ liệu có thể xuất hiện | Khóa liên kết điển hình |
| --- | --- | --- |
| Ghi danh | Identity DB, Enrollment DB, email service | `accountId`, `studentId`, `email` |
| Học và nộp bài | Learning DB, object storage, grading service | `studentId`, `submissionId` |
| Gửi thông báo | Notification DB, queue, mail provider | `recipientId`, `email`, `messageId` |
| Hỗ trợ | Helpdesk SaaS, ticket storage, file đính kèm | `ticketId`, `requesterId` |
| Phân tích tiến độ | Event bus, ETL, warehouse, BI, feature store | `eventSubjectId`, `pseudonymId` |
| Chống gian lận | Log xác thực, hệ thống cảnh báo, thiết bị | `accountId`, `sessionId`, `deviceId` |
| Thanh toán | Payment provider, hóa đơn, sổ giao dịch | `customerId`, `transactionId` |
| Tiếp thị nếu có | CRM, danh sách nhận tin, marketing SDK | `contactId`, `email`, `advertisingId` |

Dữ liệu không chỉ được **sao chép**. Nó còn có thể được **biến đổi**: email → mã người nhận; sự kiện học → tỷ lệ hoàn thành; bài làm → điểm; lịch sử hoạt động → nhãn dự đoán. Một bản đồ chỉ liệt kê nguồn gốc nhưng không biết dữ liệu dẫn xuất sẽ khiến tìm kiếm thiếu phạm vi.

### 2.1. Ba tình huống “không tìm thấy” khác nhau

- **Không có dữ liệu tại đích đã kiểm tra:** connector hoạt động, truy vấn đúng scope và kết quả bằng không.
- **Không thể xác định có dữ liệu hay không:** đích không truy cập được, bộ lọc chưa đủ, không có khóa liên kết hoặc vendor chưa phản hồi.
- **Không thuộc phạm vi phải xử lý của yêu cầu cụ thể:** dữ liệu có tồn tại nhưng quyền, loại dữ liệu hoặc điều kiện pháp luật cần được phân tích trước khi cung cấp/thao tác.

Không được gộp ba tình huống thành `not_found` rồi đóng hồ sơ.

## 3. Tìm dữ liệu là bước khám phá, không phải quyết định đáp ứng quyền

Một yêu cầu người dùng có thể nêu:

- “Cho tôi xem dữ liệu về tôi.”
- “Email cũ của tôi đang ở đâu để sửa?”
- “Hãy xóa dữ liệu khi tôi đóng tài khoản.”
- “Đừng dùng tiến độ học của tôi để quảng cáo.”
- “Tại sao trường đối tác lại có điểm của tôi?”

Cùng một kết quả tìm kiếm có thể dẫn đến **hành động khác nhau**.

| Giai đoạn | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Discovery** | Dữ liệu liên quan có thể ở đâu? | Có hồ sơ trong `learning_db` và CRM |
| **Identity matching** | Bản ghi có đúng người này không? | Mapping `studentId` đến `accountId` |
| **Scope assessment** | Dữ liệu nào liên quan đến quyền yêu cầu? | Một ticket chứa dữ liệu ba người |
| **Legal/policy assessment** | Có ngoại lệ hoặc điều kiện nào? | Chứng từ phải lưu theo nghĩa vụ riêng |
| **Execution** | Cần xem, sửa, hạn chế, xóa hay thông báo bên nhận? | Xóa mục đích tiếp thị, giữ phần hợp lệ |
| **Reconciliation** | Có thể chứng minh kết quả không? | DB đã cập nhật, vendor còn pending |
| **Response** | Phản hồi gì cho chủ thể? | Kết quả đúng phạm vi, ngoại lệ có lý do |

**Tìm thấy dữ liệu không đồng nghĩa được phép xuất bản hoặc xóa ngay.** Người xử lý phải kiểm tra quyền, danh tính, dữ liệu người khác và các giới hạn có thể áp dụng.

## 4. Bắt đầu từ yêu cầu: chủ thể, quyền và phạm vi

Trước khi chạy truy vấn trên hàng chục hệ thống, cần lập **search scope**.

| Thuộc tính | Cần xác định | Ví dụ |
| --- | --- | --- |
| Chủ thể | Người nào thực hiện quyền? | Học viên có mã tham chiếu được xác minh |
| Người đại diện | Có người được ủy quyền hợp lệ không? | Phụ huynh/người đại diện theo điều kiện áp dụng |
| Loại yêu cầu | Truy cập, cung cấp, sửa, xóa, hạn chế... | `access` |
| Phạm vi hoạt động | Tất cả hoạt động liên quan hay một mục đích? | Chỉ `marketing_personalization` |
| Phạm vi tổ chức | Đơn vị kiểm soát và tenant nào? | Nền tảng A / tổ chức đào tạo B |
| Khoảng thời gian | Có điều kiện thời gian phù hợp không? | Tài khoản từ lúc đăng ký |
| Pháp luật | Những quy định nào thực sự áp dụng? | Đánh giá theo nơi và hoạt động |
| Độ tin cậy xác minh | Đủ để tìm/tiết lộ hoặc sửa dữ liệu chưa? | Đã xác minh trước khi cho xuất |
| Kênh phản hồi | Cách gửi dữ liệu an toàn | Cổng người dùng đã xác thực |

### 4.1. Xác minh trước khi hành động nhạy cảm

Một người chỉ biết email của học viên khác không được phép tải toàn bộ điểm, bài làm hoặc lịch hỗ trợ của người đó. Để bảo vệ tính riêng tư:

- Dùng định danh của **người đã xác minh**, không tin vào `studentId` do client tự nhập.
- Tách quyền **tìm metadata nội bộ** với quyền **đọc nội dung/tiết lộ dữ liệu**.
- Dùng xác minh tương xứng với rủi ro, tránh đòi giấy tờ nhạy cảm cho mọi yêu cầu đơn giản.
- Khi người yêu cầu không còn tài khoản, có quy trình xác minh thay thế phù hợp.
- Đối với trẻ em/người đại diện, cần phân tích thẩm quyền và phạm vi theo luật áp dụng.

Việc xác minh là cổng an toàn, nhưng không được dùng như trở ngại vô lý để không tiếp nhận yêu cầu.

## 5. Data inventory, data map và lineage: bộ ba để lập kế hoạch

Ba nguồn thông tin này trả lời các câu hỏi khác nhau:

1. **Data inventory:** Tổ chức có những tập dữ liệu nào, ở hệ thống nào, do ai quản trị?
2. **Data-flow map:** Dữ liệu đi từ nguồn đến đích, qua những bên nào, với mục đích gì?
3. **Data lineage:** Một trường/bảng dẫn xuất được hình thành từ nguồn nào và qua biến đổi nào?

Ví dụ sơ đồ:

```mermaid
flowchart LR
    U["Học viên"] --> W["Learning Web"]
    W --> ID[("Identity DB")]
    W --> L[("Learning DB")]
    L --> O["Object Storage: bài nộp"]
    L --> E["Event Bus"]
    E --> A["ETL / Stream Processor"]
    A --> WH[("Analytics Warehouse")]
    WH --> BI["Dashboard / Derived Score"]
    ID --> N["Email Provider"]
    ID -. "Nếu có và được phép" .-> C["CRM"]
    L --> T["Support Ticket Service"]
```

Nếu yêu cầu liên quan đến dữ liệu học tập, chỉ tìm `Learning DB` là thiếu. Cần theo dấu `Event Bus → ETL → Warehouse → Dashboard`, đồng thời xem dữ liệu bài nộp nằm trong object storage và có thể đã chia sẻ cho đối tác.

### 5.1. Metadata tối thiểu mỗi hệ thống cần cung cấp

| Trường | Mục đích |
| --- | --- |
| `systemId` | Định danh ổn định của hệ thống |
| `owner` | Người chịu trách nhiệm kỹ thuật/nghiệp vụ |
| `purposeIds` | Các hoạt động xử lý liên quan |
| `dataClasses` | Nhóm dữ liệu có thể xuất hiện |
| `subjectLookupKeys` | Khóa tra chủ thể có thể sử dụng |
| `tenantBoundary` | Cách dữ liệu được phân vùng |
| `lineageLinks` | Nguồn và đích của dữ liệu |
| `searchConnector` | Phương thức truy vấn an toàn |
| `retentionRuleRef` | Thời hạn/tiêu chí lưu giữ |
| `rightsActions` | Những quyền/hành động được hỗ trợ |
| `recipientRole` | Processor, controller độc lập hoặc vai trò liên quan |
| `lastVerifiedAt` | Lần đối chiếu với hệ thống thực tế |
| `evidenceRef` | Bằng chứng, phiên bản kiểm tra |

Không nên tự tạo một danh mục chỉ dựa vào sơ đồ kiến trúc cũ. **Bản đồ lỗi thời có thể là nguyên nhân chính khiến tìm kiếm bỏ sót dữ liệu.**

## 6. Xây đồ thị khóa định danh (*identity resolution*)

Một cá nhân có thể có nhiều định danh:

- `accountId` tại Identity Service;
- `studentId` tại Learning Service;
- `enrollmentId` theo từng khóa;
- `externalLearnerId` của trường đối tác;
- `paymentCustomerId` của nhà thanh toán;
- `supportRequesterId` tại helpdesk;
- `recipientId` của nhà cung cấp email;
- `analyticsPseudonymId` trong warehouse;
- email/điện thoại **hiện tại hoặc từng dùng trước đây**.

Khi tìm kiếm, không nên chỉ `WHERE email = currentEmail`. Học viên có thể đã đổi email, nhiều người cùng dùng địa chỉ liên hệ hoặc dữ liệu cũ được lưu dưới email trước đó.

### 6.1. Khóa nào đáng tin?

| Loại khóa | Giá trị sử dụng | Giới hạn/rủi ro |
| --- | --- | --- |
| ID nội bộ bất biến theo người và tenant | Tra cứu chính xác trong phạm vi xác định | Có thể bị tái sử dụng hoặc liên kết sai nếu thiết kế kém |
| ID tài khoản | Tốt cho dữ liệu gắn tài khoản | Một người có thể có nhiều tài khoản |
| Enrollment ID | Tìm dữ liệu của một lần tham gia | Không bao trùm toàn bộ hồ sơ |
| External ID | Liên kết đến processor/đối tác | Cần mapping, owner và hợp đồng |
| Email | Dễ hiểu, hữu ích để tra cứu bổ sung | Thay đổi, trùng, alias, dùng chung, có thể bị tái cấp |
| Điện thoại | Có thể hỗ trợ xác minh/tra cứu | Dễ đổi chủ sở hữu và không duy nhất toàn cầu |
| Device/cookie ID | Phát hiện dữ liệu sự kiện nhất định | Có thể dùng chung thiết bị, đổi qua thời gian |
| Pseudonym ID | Tìm dữ liệu có thể liên kết | Không phải dữ liệu đã ẩn danh |
| Tên/họ và ngày sinh | Gợi ý đối soát thủ công khi phù hợp | Tỷ lệ trùng cao, rủi ro nhầm người |

**Quy tắc an toàn:** Dùng khóa chuẩn đã xác minh và **phép nối được quản trị**. Không tự suy “hai bản ghi có cùng tên là cùng người”; cũng không tự kết luận “khác email thì chắc chắn không liên quan”.

### 6.2. Bảng mapping có kiểm soát

```yaml
subjectRef: verified-subject-demo
tenantScope: learning-tenant-A
aliases:
  - systemId: identity_service
    keyType: account_id
    valueRef: secure-key-ref-001
    confidence: verified
  - systemId: learning_service
    keyType: student_id
    valueRef: secure-key-ref-002
    confidence: verified
  - systemId: email_provider
    keyType: recipient_id
    valueRef: secure-key-ref-003
    confidence: validated_mapping
  - systemId: analytics
    keyType: pseudonym_id
    valueRef: secure-key-ref-004
    confidence: requires_lineage_check
mappingVersion: 12
lastVerifiedAt: "YYYY-MM-DD"
```

Giá trị `valueRef` ở đây là **tham chiếu giả lập tới khóa được bảo vệ**, không phải lời khuyên lưu tất cả ID và email thô vào một file YAML công khai. Bảng ánh xạ có thể cho phép tái định danh, nên cần giới hạn quyền, mã hóa khi phù hợp, audit và retention.

## 7. Độ tin cậy của phép nối: tránh ghép nhầm người

Một phép nối định danh cần có **nguồn, phương thức và độ tin cậy**. Ví dụ:

- **Đã xác minh (verified):** khóa phát từ một hệ thống danh tính đáng tin, mapping có kiểm soát.
- **Đã đối chiếu (validated):** một external ID được đối soát thông qua quan hệ đã kiểm tra.
- **Giả thuyết (candidate):** email cũ hoặc tên trùng có thể cùng người nhưng chưa đủ chứng cứ.
- **Không thể quyết định (unresolved):** thiếu dữ liệu hoặc có xung đột.

Khi tìm dữ liệu, có thể **ghi nhận candidate** trong phạm vi điều tra được phân quyền; nhưng không được tự đưa candidate vào file trả cho người yêu cầu hoặc xóa dữ liệu candidate chỉ vì “có vẻ đúng”.

### 7.1. Ví dụ sự cố do nhầm identity

Học viên A và B từng dùng chung email liên hệ của gia đình. Hệ thống phân tích có event gửi kèm email này nhưng không có student ID. Nếu truy vấn mọi event theo email rồi xuất cho A, dữ liệu của B có thể bị lộ.

Cách xử lý phù hợp:

1. Xác nhận account/student IDs của A theo phạm vi tenant.
2. Kiểm tra nguồn event có bản ánh xạ theo thời gian và người dùng không.
3. Phân loại event chưa xác minh thành `unresolved`.
4. Không tiết lộ hoặc thao tác trên event của người khác; điều tra trong phạm vi được phép.
5. Ghi giới hạn bằng chứng vào kết quả rà soát thay vì giả định thiếu dữ liệu là đã tìm đủ.

## 8. Lập kế hoạch tìm kiếm theo đồ thị dữ liệu

Từ bản đồ và bộ định danh, tạo **search plan** gồm các đích bắt buộc, phương thức tra, rủi ro và cách xác minh.

| Thành phần kế hoạch | Ví dụ |
| --- | --- |
| `requestId` | `DSAR-EXAMPLE-2026-006` |
| `subjectRef` | ID được xác minh nội bộ |
| `rightsScope` | Truy cập dữ liệu học tập và tài khoản |
| `systemsToCheck` | Identity, Learning, Object, Support, Warehouse, Email |
| `lookupMethod` | ID có kiểm chứng → mapping → truy vấn đã duyệt |
| `timeScope` | Phạm vi phù hợp với yêu cầu và luật |
| `expectedDataClasses` | Hồ sơ, kết quả, bài làm, ticket, sự kiện |
| `evidenceLevel` | Kết quả truy vấn, số bản ghi, version, chủ đích |
| `responseFormat` | Chỉ sau khi đánh giá phạm vi/ngoại lệ |
| `fallback` | Điều tra có kiểm soát khi mapping thiếu hoặc connector lỗi |

### 8.1. Không chỉ có danh sách hệ thống

Một search plan tốt phải nêu cả **đường dẫn dữ liệu dẫn xuất**:

```text
account_id
  ├─ student_id -> enrollments -> submissions -> object files
  │                        └-> assessments -> certificates
  ├─ support_requester_id -> tickets -> attachments
  ├─ analytics_subject_id -> events -> features -> reports
  ├─ notification_recipient_id -> message history
  └─ payment_customer_id -> payment transactions
```

Đường đi thực tế phụ thuộc nền tảng. Không nên đưa một nhánh vào kết luận là “đã kiểm tra” nếu connector hoặc phương thức truy xuất nhánh đó chưa tồn tại.

### 8.2. Phạm vi theo mục đích

Nếu học viên chỉ muốn ngừng dùng dữ liệu cho **mục đích tiếp thị**, vẫn cần tìm những kho, job và bên nhận phục vụ tiếp thị. Không nhất thiết truy xuất toàn bộ nội dung bài nộp để thực hiện mỗi thao tác; nhưng cần xem dữ liệu bài nộp có được sao chép **sang pipeline tiếp thị** hay không. Điều này giúp **giảm tiếp xúc dữ liệu** khi xử lý quyền.

## 9. Nguyên tắc tìm kiếm tối thiểu, an toàn và có thể kiểm chứng

Tìm dữ liệu để bảo vệ quyền riêng tư cũng là một **hoạt động xử lý**. Nếu đội vận hành tải toàn bộ database và tệp hỗ trợ về một laptop dùng chung, hoạt động “đi tìm dữ liệu” có thể làm rủi ro tăng lên.

Ưu tiên:

1. **Tìm metadata trước:** tồn tại/không tồn tại, loại dữ liệu, đường dẫn, số bản ghi, mốc thời gian và mã tham chiếu.
2. **Tách quyền tìm và quyền đọc:** connector có thể trả chỉ số/locator; chỉ người được phép mới truy xuất nội dung sau đánh giá.
3. **Tra theo ID đã xác minh:** giới hạn đúng tenant/đơn vị, mục đích và quyền.
4. **Giới hạn trường trả về:** không dùng `SELECT *` để tìm tồn tại nếu chỉ cần khóa và số lượng.
5. **Không ghi payload vào log:** lưu kết quả trạng thái và bằng chứng kiểm tra có kiểm soát.
6. **Quản lý tệp tạm:** mã hóa, phân quyền, thời hạn xóa, hạn chế sao chép và export.
7. **Đối soát bằng bằng chứng:** biết đã tìm ở đâu, bằng connector/query version nào, trạng thái nào.
8. **Xem điểm mù:** dữ liệu không cấu trúc, môi trường phụ, bên nhận và hệ thống cũ.

Một truy vấn không tìm thấy **không phải bằng chứng không có dữ liệu ở các kho chưa kiểm tra**.

## 10. Database có cấu trúc: truy vấn đúng định danh và tenant

Ở hệ thống quan hệ, nguyên tắc quan trọng là **truy vấn có tham số và kiểm soát phạm vi ở backend**. Ví dụ PostgreSQL mang tính giáo dục:

```sql
-- Bước tìm metadata theo ID học viên đã được xác minh.
SELECT
    enrollment_id,
    course_id,
    created_at
FROM enrollments
WHERE tenant_id = :authorized_tenant_id
  AND student_id = :verified_student_id
ORDER BY created_at;

-- Tìm bài nộp liên quan qua khóa quan hệ đã kiểm chứng.
SELECT
    s.submission_id,
    s.object_storage_key,
    s.submitted_at
FROM submissions AS s
JOIN enrollments AS e
  ON e.enrollment_id = s.enrollment_id
 AND e.tenant_id = s.tenant_id
WHERE e.tenant_id = :authorized_tenant_id
  AND e.student_id = :verified_student_id;
```

**Lưu ý kỹ thuật:**

- Các biến `:authorized_tenant_id` và `:verified_student_id` phải lấy từ ngữ cảnh backend tin cậy, không chấp nhận tùy ý từ URL.
- Kết quả có `object_storage_key` là **locator**, chưa phải tệp nên được tiết lộ ngay.
- Nếu một bảng không có `tenant_id`, kiểm tra quan hệ sở hữu bằng khóa/permission khác; không tự thêm điều kiện giả.
- Với quyền truy cập hoặc xuất dữ liệu, cần thêm bước đánh giá phạm vi dữ liệu người khác, quyền và ngoại lệ.
- Hệ thống phân tán có thể chứa dữ liệu trong bảng soft-delete, audit, versioned history hoặc archive; quyết định có tra chúng hay không dựa vào phạm vi yêu cầu và luật.
- Tránh quét toàn bảng bằng email hoặc wildcard khi có khóa đã xác minh và chỉ mục thích hợp.

### 10.1. Kiểm tra dữ liệu có nhiều phiên bản

Bảng `student_profiles` có thể có email hiện hành, bảng history có email trước đây, bảng event giữ thông tin tại thời điểm phát sinh. Khi tìm theo email mới, các bản ghi cũ có thể không xuất hiện. Dùng **quan hệ từ subject ID và versioned mapping**, không coi email hiện hành là định danh duy nhất.

## 11. Object storage, tệp đính kèm và dữ liệu không cấu trúc

Không phải mọi dữ liệu cá nhân đều ở cột database. Có thể nằm trong:

- Bài nộp PDF/Word, hình ảnh, video, ghi âm và bản scan;
- File đính kèm ticket, chat và email;
- Log văn bản tự do;
- CSV export, báo cáo của giảng viên, danh sách điểm;
- Bucket chứa đầu ra AI hoặc bản trích xuất tài liệu;
- Tệp cũ ở môi trường staging, kho lưu trữ hoặc vùng chuyển đổi.

### 11.1. Tìm theo metadata trước

Ưu tiên tra:

```text
object owner / subjectRef
  -> enrollmentId / submissionId
  -> object metadata (key, class, version, size, owner)
  -> kiểm tra chính sách truy cập
  -> chỉ đọc nội dung khi cần xác định phạm vi quyền
```

Nếu object storage không có metadata người sở hữu, sử dụng lineage từ bảng tham chiếu hoặc manifest upload. Việc quét tất cả tệp bằng regex/AI để tìm email có thể tạo **false positive, false negative và dữ liệu phát sinh mới**, nên cần một quy trình scan được phê duyệt, phạm vi giới hạn và đánh giá rủi ro.

### 11.2. Tệp chứa dữ liệu nhiều người

Một bài tập nhóm có tên, hình ảnh hoặc câu trả lời của nhiều học viên. Việc tìm thấy tệp thông qua `submissionId` của A không tự chứng minh **toàn bộ nội dung** đều được cung cấp hoặc xóa theo yêu cầu của A. Cần tách:

- Người sở hữu bản ghi;
- Những chủ thể được đề cập trong nội dung;
- Quyền của người khác và nghĩa vụ lưu giữ;
- Biện pháp che, trích đoạn hoặc xử lý một phần khi phù hợp.

**Tìm thấy ≠ được phép tiết lộ toàn bộ.**

## 12. Search index và cache: những bản sao dễ bị quên

Search index có thể lưu tên, trích đoạn ticket và thông tin hồ sơ để tìm kiếm nhanh. Cache có thể lưu bản tóm tắt hoặc phiên bản cũ. Chúng có thể là dữ liệu cá nhân nếu liên kết được với chủ thể.

Kiểm tra:

- Index nào chứa trường dữ liệu cá nhân, dữ liệu gì và khóa truy vấn là gì?
- Bản ghi có bị lưu riêng cho từng tenant không?
- Có mối liên hệ tới nguồn có thẩm quyền và version không?
- Khi source sửa/xóa/hạn chế, index/cache được cập nhật như thế nào?
- Có bản cache ở CDN, service edge hoặc ứng dụng cục bộ trong phạm vi trách nhiệm không?
- Một search index cũ có còn trả dữ liệu không được phép nữa không?

Không nên truy vấn mọi cache key tùy ý nếu cách đặt key có thể làm lộ dữ liệu người khác. Cần **manifest dữ liệu và chính sách cache** để biết phần nào thuộc scope.

## 13. Log, telemetry và hệ thống sự kiện

Log và event thường bị bỏ quên vì không phải “bảng hồ sơ người dùng”. Tuy nhiên, chúng có thể chứa:

- Account ID, email, IP, device ID, session ID;
- Sự kiện truy cập bài học hoặc tải tài liệu;
- Nội dung request/response bị log quá mức;
- Dữ liệu trong retry queue, dead-letter queue, audit pipeline;
- Correlation ID liên kết được tới hành vi người dùng.

### 13.1. Độ tìm kiếm khác nhau theo hệ thống

| Nguồn | Có thể tìm bằng gì? | Giới hạn đặc thù |
| --- | --- | --- |
| Authentication logs | Account ID, session, thời gian | Rotating logs, thời hạn ngắn, bảo mật cao |
| API logs | Request ID, token reference, subject ID | Payload có thể bị giảm hoặc loại bỏ |
| Event bus | Partition key, message ID, subject ref | Không phải broker nào hỗ trợ truy vấn lịch sử |
| Dead-letter queue | Message/correlation ID | Dữ liệu lỗi có thể chứa payload ngoài dự kiến |
| Tracing | Trace/span ID liên kết request | Có thể không gắn định danh chủ thể trực tiếp |
| Security alerts | Tài khoản/thiết bị/sự kiện | Có thể chứa thông tin người khác hoặc dữ liệu điều tra |

“Không tìm được trong log” có thể do **log đã hết hạn hoặc không có chỉ mục theo chủ thể**, không phải chứng cứ rằng sự kiện chưa từng xảy ra. Ghi rõ phạm vi thời gian và khả năng tìm kiếm.

### 13.2. Giữ đúng mục đích an ninh

Log an ninh có thể cần bảo vệ đặc biệt, và nội dung cung cấp/xóa có thể phụ thuộc quyền, ngoại lệ hoặc nghĩa vụ áp dụng. Không dùng việc tìm log cho yêu cầu quyền để tạo một kho xuất log thô chứa thông tin nhiều người. Chỉ trích thông tin thuộc phạm vi đã đánh giá, có kiểm soát redaction và bảo vệ kênh.

## 14. Analytics, warehouse và dữ liệu dẫn xuất

Warehouse thường có dữ liệu được biến đổi hoặc tổng hợp. Một hàng không có email chưa chắc là ẩn danh:

- `student_id` được thay bằng mã giả danh ổn định;
- Điểm và tiến độ được nối với event thiết bị;
- Tập dữ liệu có một người hoặc nhóm rất nhỏ;
- Feature `dropout_risk_score` được suy luận từ lịch sử học;
- Bảng tổng hợp theo khóa vẫn có mã lớp hiếm có thể liên kết tới cá nhân.

### 14.1. Truy vết bằng lineage

```mermaid
flowchart LR
    S["Learning DB: student_id"] --> E["LearningEvent"]
    E --> P["Pseudonymization mapping"]
    P --> W[("Raw Event Warehouse")]
    W --> F["Feature Pipeline"]
    F --> D["Derived engagement score"]
    W --> G["Aggregate Report"]
    D --> M["Marketing/Support model nếu áp dụng"]
```

Khi có yêu cầu của một học viên, cần tìm cả dữ liệu dẫn xuất **có thể liên kết về họ**, nếu thuộc phạm vi cần xử lý. Đồng thời cần phân biệt **kết quả tổng hợp thực sự không còn liên kết với cá nhân** với dữ liệu chỉ đã bỏ tên.

### 14.2. Truy vấn giảm tiếp xúc

Thay vì xuất toàn bộ warehouse, ưu tiên:

- Lấy `subjectRef` đã xác minh và mapping pseudonym được quản trị;
- Tra metadata: bảng, cột, data class, version, lượng bản ghi, owner;
- Chỉ lấy các trường cần đánh giá quyền hoặc thực hiện thao tác;
- Đối chiếu pipeline dẫn xuất và ngày tính toán;
- Xem liệu một yêu cầu sửa/xóa ở nguồn có cần tính lại dữ liệu dẫn xuất không;
- Kiểm tra data retention, job backfill/replay và luồng chia sẻ kết quả.

**Một job backfill sau yêu cầu xóa có thể tái tạo dữ liệu cá nhân** nếu nguồn sự kiện cũ và rule loại trừ không được cập nhật.

## 15. Pseudonymization, anonymization và khả năng nối lại định danh

**Pseudonymization (giả danh hóa)** thay thông tin định danh trực tiếp bằng mã hoặc kỹ thuật khác, nhưng dữ liệu có thể vẫn liên kết tới cá nhân thông qua bảng ánh xạ hoặc nguồn bổ trợ.

**Anonymization (ẩn danh hóa thực sự)** đòi hỏi đánh giá khả năng nhận diện còn lại theo phương tiện và hoàn cảnh phù hợp. Không nên xem `SHA256(email)` là ẩn danh một cách tự động.

| Dạng dữ liệu | Có cần xem xét tìm theo chủ thể? | Ví dụ |
| --- | --- | --- |
| Email, số điện thoại, tên | Có khả năng liên kết trực tiếp | `email_provider` |
| Student ID nội bộ | Có thể liên kết qua mapping | `learning_db` |
| Pseudonym ổn định | Có thể liên kết khi có bảng ánh xạ | `analytics_warehouse` |
| Hash email không có salt hoặc có thể đối chiếu | Có thể tái nhận dạng | `marketing_export` |
| Feature cá nhân có ID | Có thể là dữ liệu cá nhân dẫn xuất | `risk_score_by_student` |
| Thống kê tổng hợp đủ bảo vệ và không còn khả năng nhận diện hợp lý | Cần đánh giá thực tế | `monthly_completion_count` |

Đừng vừa tuyên bố dữ liệu “đã ẩn danh” vừa giữ một bảng mapping cho phép nhận diện ngay bằng ID. Cần mô tả đúng **phương pháp biến đổi, nguồn bổ trợ và rủi ro liên kết**.

## 16. Backup, snapshot, archive và khả năng khôi phục

Backup thường không được thiết kế cho truy vấn nhanh theo từng chủ thể. Điều đó không có nghĩa nó không tồn tại hoặc không cần được ghi nhận trong bản đồ vòng đời.

Đối với yêu cầu quyền, cần xác định:

- Những hệ thống nào được sao lưu, bao gồm object storage và các kho dẫn xuất;
- Loại backup/snapshot, thời gian giữ, khả năng tra theo bản ghi;
- Dữ liệu có thể được restore vào môi trường nào và dưới quyền ai;
- Có quy trình ngăn **khôi phục trạng thái cũ** sau khi đã sửa/xóa/hạn chế dữ liệu không;
- Điều kiện và ngoại lệ pháp lý liên quan đến sao lưu, lưu giữ hoặc chứng từ.

### 16.1. “Không truy vấn được snapshot” phải ghi đúng trạng thái

Ví dụ manifest tìm kiếm:

```text
target=backup_archive
data_class=identity_and_learning
searchability=not_record_indexed
coverage=snapshots_of_identity_and_learning
retention_rule=BACKUP-RETENTION-APPROVED
rights_handling=restricted_restore_and_reapply_rights_events
verification=backup_inventory_reviewed
```

Đây không phải bằng chứng đã đọc từng bản ghi trong snapshot. Nó mô tả **phạm vi sao lưu và biện pháp kiểm soát vòng đời**. Tính đáp ứng đối với một quyền cụ thể phải được đánh giá theo luật và cấu trúc backup thực tế.

### 16.2. Diễn tập restore là phép thử bản đồ

Trong môi trường kiểm thử dùng dữ liệu giả lập:

1. Tạo hồ sơ và sự kiện.
2. Tạo snapshot.
3. Thực hiện sửa hoặc xóa theo phạm vi đã duyệt.
4. Restore snapshot trong môi trường cô lập.
5. Phát lại quyền/quy tắc sau snapshot trước khi cho hệ thống phục vụ truy vấn.
6. Kiểm tra hồ sơ không quay về trạng thái không còn hợp lệ.

Chỉ dựa vào bảng tác vụ có nhãn `completed` mà không kiểm tra restore có thể bỏ sót lỗi nghiêm trọng.

## 17. Bên xử lý, đối tác và hệ thống SaaS

Một email provider, helpdesk SaaS, CRM hoặc nhà xử lý thanh toán có thể giữ bản sao dữ liệu mà tổ chức không truy cập trực tiếp được bằng SQL.

Cần ghi trong data map:

| Nội dung | Ví dụ |
| --- | --- |
| Tên/ID bên nhận | `notification_processor` |
| Vai trò và mục đích | Gửi thông báo theo chỉ dẫn |
| Trường dữ liệu được chuyển | Email và mã template cần thiết |
| ID bên nhận | `providerContactId` |
| Khả năng tìm kiếm | API/export theo đối tượng đã định danh |
| Kênh yêu cầu quyền | API hoặc đầu mối hợp đồng |
| Cách đối soát | Kết quả xử lý và bằng chứng xác nhận |
| Lưu giữ/kết thúc hợp đồng | Theo thỏa thuận và luật áp dụng |

**Đã gửi yêu cầu tìm kiếm ≠ vendor đã trả đủ dữ liệu.** Cần phân biệt `requested`, `acknowledged`, `search_completed`, `verified` và `failed`.

### 17.1. Phân biệt processor và controller độc lập

Nếu bên nhận xử lý theo chỉ dẫn của tổ chức, cơ chế phối hợp có thể thực hiện thông qua hợp đồng/quy trình processor. Nếu họ tự quyết định mục đích và phương tiện xử lý cho hoạt động riêng, họ có thể là bên kiểm soát độc lập với trách nhiệm riêng.

Không tự hứa “chúng tôi có thể trực tiếp tìm/xóa mọi dữ liệu ở tất cả đối tác” nếu thực tế không kiểm soát được. Nhưng cũng không viện lý do “đối tác độc lập” để bỏ qua việc đánh giá trách nhiệm, minh bạch và phối hợp cần thiết.

## 18. Hệ thống cũ, SaaS không có API và tìm kiếm thủ công

Trong thực tế không phải nguồn nào cũng có connector. Có thể có:

- Excel/CSV lưu bởi nhóm học vụ;
- Tệp báo cáo đặt trong một thư mục có quyền hạn;
- Công cụ hỗ trợ cũ không có API;
- Báo cáo xuất định kỳ tới đối tác;
- Dịch vụ đã chấm dứt hợp đồng nhưng dữ liệu chưa được trả/xóa;
- Hệ thống có metadata thiếu owner hoặc không có khóa theo chủ thể.

### 18.1. Phương án điều tra có kiểm soát

1. Xác định chủ sở hữu nguồn và phạm vi có thể liên quan.
2. Lấy metadata/danh mục tệp, không tải toàn bộ nội dung khi không cần.
3. Dùng công cụ hoặc thủ tục tìm kiếm đã được phê duyệt và giới hạn quyền.
4. Ghi bằng chứng: nguồn, thời điểm, quy tắc tìm kiếm và độ tin cậy.
5. Phân biệt chưa tìm thấy với chưa thể tìm.
6. Nếu tồn tại điểm mù rủi ro cao, báo người phụ trách để lập kế hoạch khắc phục.
7. Cập nhật data inventory và khả năng tra cứu phục vụ yêu cầu sau này.

**Việc không có API không làm dữ liệu biến mất.** Nó cho thấy chi phí thực hiện quyền đã tăng và kiến trúc cần được cải thiện.

## 19. Kiến trúc điều phối tìm kiếm xuyên hệ thống

Một *rights request orchestrator* có thể tạo kế hoạch tìm kiếm và giao tác vụ đến connector, rồi tổng hợp trạng thái.

```mermaid
flowchart TD
    A["Yêu cầu chủ thể"] --> V["Xác minh và xác định scope"]
    V --> M["Data Map + Identity Alias Registry"]
    M --> P["Search Plan có phiên bản"]
    P --> D["Dispatch / Job Queue"]
    D --> C1["Identity + Learning connectors"]
    D --> C2["Object + Search connectors"]
    D --> C3["Event + Analytics connectors"]
    D --> C4["Vendor / Manual task connectors"]
    C1 --> R["Metadata results + evidence"]
    C2 --> R
    C3 --> R
    C4 --> R
    R --> Q{"Coverage, identity và lỗi đã rõ?"}
    Q -->|"Chưa"| X["Điều tra, retry, bổ sung mapping"]
    X --> P
    Q -->|"Rõ"| S["Scope/legal assessment cho từng kết quả"]
    S --> F["Thực thi quyền và phản hồi"]
```

### 19.1. Thiết kế trạng thái cho từng đích

| Trạng thái | Ý nghĩa |
| --- | --- |
| `planned` | Đích đã được xác định trong kế hoạch |
| `queued` | Tác vụ đang chờ chạy |
| `running` | Connector đang thực thi |
| `found` | Có locator/bản ghi phù hợp đã xác minh |
| `searched_no_match` | Đã tìm đúng phạm vi nhưng không có kết quả |
| `identity_unresolved` | Không đủ bằng chứng nối dữ liệu với người này |
| `partial_search` | Chỉ tìm được một phần, có giới hạn rõ |
| `failed` | Không thể tìm do lỗi kỹ thuật/hợp đồng |
| `not_searchable` | Nguồn được xác định nhưng hiện không có phương thức tra từng người |
| `not_applicable` | Đã xác minh đích không liên quan đến scope |
| `verified` | Kết quả/giới hạn và bằng chứng đã được người hoặc quy tắc tin cậy kiểm tra |

**Không nên đánh dấu toàn bộ `completed` chỉ vì một đích trả `searched_no_match`**. Điều phối phải tính các đích đã dự kiến và những đích mới phát hiện trong quá trình tìm.

### 19.2. Cơ chế chống lỗi phân tán

- Job có `requestId`/`planVersion` để tránh chạy nhầm phạm vi.
- Connector idempotent hoặc có khóa dedupe.
- Retry với giới hạn, phân loại lỗi tạm thời và lỗi cần can thiệp.
- Không cho thông điệp cũ ghi đè kết quả đã xác minh của phiên bản mới.
- Mỗi connector chỉ có quyền đọc dữ liệu trong hệ thống và mục đích cần thiết.
- Tách kết quả tìm metadata và kết quả thao tác chỉnh sửa/xóa.
- Có người chịu trách nhiệm theo dõi exception và phần chưa thể xác minh.

## 20. Hợp đồng connector: tìm locator, không tự xuất dữ liệu thô

Một interface connector tốt nên trả **danh sách tập dữ liệu và trạng thái tìm kiếm** trước khi thực hiện hành động quyền.

Ví dụ khái niệm:

```ts
type SearchStatus =
  | "found"
  | "searched_no_match"
  | "identity_unresolved"
  | "partial_search"
  | "failed"
  | "not_searchable";

type SubjectKey = {
  systemId: string;
  keyType: string;
  secureValueRef: string;
  confidence: "verified" | "validated_mapping";
};

type SearchScope = {
  requestId: string;
  planVersion: number;
  tenantId: string;
  purposeIds: readonly string[];
  approvedSystemIds: readonly string[];
  subjectKeys: readonly SubjectKey[];
};

type SearchFinding = {
  dataClass: string;
  locatorRef: string;
  recordCount?: number;
  containsOtherSubjects?: boolean;
  sourceVersion?: string;
};

type SearchResult = {
  systemId: string;
  status: SearchStatus;
  findings: readonly SearchFinding[];
  evidenceRef: string;
  limitations: readonly string[];
  searchedAt: string;
};

interface PersonalDataSearchConnector {
  readonly systemId: string;
  search(scope: SearchScope): Promise<SearchResult>;
}
```

**Lưu ý:** Đây là hợp đồng giáo dục, không yêu cầu trả `locatorRef` có thể đọc trộm được. Locator nên là opaque reference, thời hạn/hạn quyền phù hợp. Những trường như `planVersion` và `purposeIds` phải được lấy từ kế hoạch **đã được backend phê duyệt**, không dựa trên payload client.

## 21. Ví dụ TypeScript: điều phối và không che giấu lỗi

Đoạn mã sau minh họa cách thực hiện đồng thời nhiều connector trong danh sách đã phê duyệt và **giữ trạng thái lỗi thay vì trả nhầm “không tìm thấy”**.

```ts
type ConnectorOutcome =
  | { systemId: string; ok: true; result: SearchResult }
  | { systemId: string; ok: false; errorCategory: "connector_failed" };

async function searchSystems(
  scope: SearchScope,
  connectors: readonly PersonalDataSearchConnector[],
): Promise<ConnectorOutcome[]> {
  const allowed = new Set(scope.approvedSystemIds);
  const selected = connectors.filter((c) => allowed.has(c.systemId));

  const outcomes = await Promise.all(
    selected.map(async (connector): Promise<ConnectorOutcome> => {
      try {
        const result = await connector.search(scope);
        if (result.systemId !== connector.systemId) {
          return {
            systemId: connector.systemId,
            ok: false,
            errorCategory: "connector_failed",
          };
        }
        return { systemId: connector.systemId, ok: true, result };
      } catch {
        // Không ghi payload, email, token hoặc stack nhạy cảm ra ngoài.
        return {
          systemId: connector.systemId,
          ok: false,
          errorCategory: "connector_failed",
        };
      }
    }),
  );
  return outcomes;
}

function needsInvestigation(
  expectedSystemIds: readonly string[],
  outcomes: readonly ConnectorOutcome[],
): boolean {
  const known = new Map(outcomes.map((o) => [o.systemId, o]));

  return expectedSystemIds.some((id) => {
    const outcome = known.get(id);
    if (!outcome || !outcome.ok) return true;
    const status = outcome.result.status;
    return (
      status === "identity_unresolved" ||
      status === "partial_search" ||
      status === "failed" ||
      status === "not_searchable"
    );
  });
}
```

**Giới hạn của đoạn mã:**

- Chưa triển khai xác thực, kiểm tra tenant và quyền theo đối tượng; điều này phải có trước khi gọi connector.
- Chưa quản lý timeout, rate limit, số lượng đích đồng thời, phân trang, retry, batching hoặc nhật ký bền vững.
- Danh sách connector được cấu hình có thể **thiếu đích**; phải so với data map để phát hiện lỗ hổng trước khi chạy.
- Một `found` vẫn có thể là kết quả **candidate** hoặc thiếu dữ liệu; cần xác minh identity và scope.
- `searched_no_match` phải có bằng chứng truy vấn và phạm vi đủ tin cậy; không được tạo trạng thái đó khi connector lỗi.
- Không nên lưu `SearchResult` mãi mãi; metadata cũng có thể liên kết được tới chủ thể.
- Không gọi trực tiếp interface này từ frontend hoặc cho client tự chọn danh sách hệ thống muốn quét.

Mục đích của ví dụ là **giữ được trạng thái chưa chắc chắn**, một nguyên tắc quan trọng hơn việc làm UI luôn hiện dấu xanh.

## 22. Evidence ledger: chứng minh đã tìm ở đâu

Một bản ghi kết quả có thể có:

```yaml
requestId: DSAR-DEMO-006
planVersion: 3
subjectRef: verified-subject-demo
scope:
  tenantId: learning-tenant-A
  rightsType: access
  purposeFilter: all_relevant_purposes_under_review
searchWindow:
  startedAt: "2026-11-20T08:00:00Z"
  completedAt: "2026-11-20T09:00:00Z"
targets:
  - systemId: identity_service
    status: found
    locatorCount: 1
    evidenceRef: evidence-identity-006
  - systemId: learning_service
    status: found
    locatorCount: 12
    evidenceRef: evidence-learning-006
  - systemId: analytics
    status: partial_search
    limitations:
      - pseudonym_mapping_under_review
    evidenceRef: evidence-analytics-006
  - systemId: email_provider
    status: failed
    limitations:
      - provider_api_unavailable
    evidenceRef: evidence-vendor-006
overallStatus: investigation_required
```

Ở ví dụ này, **không thể tuyên bố “đã tìm đủ”**, vì analytics chỉ tìm một phần và vendor bị lỗi. Đây là cấu trúc minh họa với dữ liệu giả lập; nguồn thực tế cần ghi version truy vấn/connector, chủ sở hữu, thời điểm và bằng chứng với quyền bảo vệ phù hợp.

### 22.1. Chứng cứ tốt và chứng cứ yếu

| Bằng chứng | Hỗ trợ kết luận gì? | Giới hạn |
| --- | --- | --- |
| Truy vấn có tham số, scope và số kết quả | Đã tìm theo bộ khóa tại một DB/version | Không bao quát hệ thống khác |
| Versioned map và manifest connector | Danh sách đích dự kiến | Map có thể lỗi thời |
| Mapping identity được xác minh | Bản ghi gắn đúng người hơn | Có thể có dữ liệu không mang khóa mapping |
| Kết quả vendor kèm phạm vi | Vendor đã tìm/đáp ứng một yêu cầu | Không tự chứng minh tất cả subprocessor |
| Scan dữ liệu không cấu trúc | Phát hiện dấu hiệu dữ liệu trong tệp | Có false positive/negative |
| Test restore sau yêu cầu quyền | Dữ liệu không tái xuất hiện ở diễn tập cụ thể | Không chứng minh mọi backup đều có cùng hành vi |
| “Không ai nhớ còn dữ liệu” | Chỉ là nhận định chủ quan | Không đủ để kết luận không có dữ liệu |

Nên ghi rõ những điều **chưa thể kiểm chứng** và kế hoạch khắc phục, không biến giới hạn của công cụ thành khẳng định về bản chất dữ liệu.

## 23. Đo độ bao phủ của kế hoạch tìm kiếm

Có thể dùng các chỉ số quản trị:

- **Planned coverage:** số hệ thống/luồng có liên quan đã được đưa vào kế hoạch so với inventory đã duyệt.
- **Search execution coverage:** tỷ lệ đích được truy vấn thành công trong phạm vi.
- **Identity resolution coverage:** tỷ lệ đích có khóa định danh đủ tin cậy.
- **Data-class coverage:** nhóm dữ liệu nào đã được kiểm tra, nhóm nào còn điểm mù.
- **Vendor response coverage:** những bên nhận nào đã trả lời/được xác minh.
- **Evidence completeness:** tỷ lệ tác vụ có bằng chứng query/connector version và kết quả.
- **Search latency:** thời gian từ tiếp nhận đến kết quả có thể đánh giá.
- **Reopened findings:** số trường hợp tìm thêm được dữ liệu sau khi đã phản hồi.
- **Drift findings:** nguồn mới phát hiện không có trong bản đồ.

### 23.1. Tỷ lệ 100% không có nghĩa “mọi dữ liệu trong thế giới đã được tìm”

Nếu inventory mới chỉ biết 10 hệ thống và tất cả đã trả kết quả, chỉ số thực thi có thể đạt 100% **trên 10 hệ thống đã biết**, không chứng minh không có hệ thống thứ 11. Phải đánh giá **độ đầy đủ của inventory**, trigger sản phẩm mới, export thủ công và các bên nhận ngoài danh mục.

Một kết luận trung thực nên có dạng:

> Đã hoàn thành đối soát các hệ thống được liệt kê trong kế hoạch phiên bản X, gồm A, B, C. Những giới hạn về dữ liệu không cấu trúc, alias chưa xác minh hoặc bên nhận chưa phản hồi được ghi trong hồ sơ và tiếp tục xử lý.

Không dùng câu “không còn dữ liệu nào khác” trừ khi có nền tảng kiểm chứng phù hợp với phạm vi khẳng định.

## 24. Từ kết quả tìm kiếm sang thực hiện các quyền khác nhau

Một danh sách locator nên được chuyển qua **policy assessment** trước khi thực thi.

| Loại quyền/yêu cầu | Sau khi tìm dữ liệu, cần làm gì? |
| --- | --- |
| Truy cập / cung cấp | Lọc đúng dữ liệu liên quan, bảo vệ người khác, định dạng và kênh cung cấp |
| Chỉnh sửa | Xác định source of record, bằng chứng dữ liệu sai, các đích cập nhật và version |
| Xóa | Đánh giá căn cứ/ngoại lệ, thiết kế xóa/hạn chế, theo dõi đích và dữ liệu tái xuất hiện |
| Hạn chế | Tìm các pipeline đang sử dụng dữ liệu và chặn/giảm xử lý đúng phạm vi |
| Phản đối | Xác định mục đích và quyền áp dụng, xem luồng dữ liệu cần ngừng hay đánh giá |
| Rút đồng ý | Tìm tất cả hoạt động phụ thuộc consent và các bên nhận liên quan, không dừng nhầm mục đích khác |
| Yêu cầu giải thích chia sẻ | Xác định bên nhận, payload, mục đích và vai trò, tra lịch sử và hợp đồng khi phù hợp |

Dữ liệu đã tìm thấy có thể bị **giữ lại theo nghĩa vụ và điều kiện hợp lệ**, nhưng không được dùng lý do đó để tiếp tục một mục đích khác đã hết căn cứ.

### 24.1. Không giữ bản sao kết quả tìm kiếm quá lâu

Một hồ sơ xử lý quyền có thể cần bằng chứng để giải trình, nhưng không cần thiết phải lưu vô hạn **toàn bộ nội dung hồ sơ cá nhân được tìm**. Lưu locator, metadata, quyết định và kết quả tối thiểu; hạn chế file xuất có nội dung, kiểm soát quyền và xóa tệp tạm theo chính sách.

## 25. Bảo mật quy trình tìm kiếm: tránh biến DSAR thành cửa hậu

Tìm dữ liệu nhiều hệ thống có thể cần quyền mạnh; nếu thiết kế kém, đây trở thành API truy vấn toàn bộ dữ liệu cho nhân viên hoặc người dùng giả mạo.

### 25.1. Những kiểm soát bắt buộc phải xem xét

- **Tách nhiệm vụ:** người xác minh danh tính khác quyền tùy ý duyệt xuất dữ liệu nhạy cảm khi cần kiểm soát tăng cường.
- **Least privilege:** connector chỉ truy vấn phạm vi dữ liệu của hệ thống và hành động đã phê duyệt.
- **Per-record/tenant isolation:** kiểm tra ở backend và tầng dữ liệu; không chỉ dùng bộ lọc UI.
- **Purpose binding:** kế hoạch tìm dữ liệu gắn mã yêu cầu và mục đích xử lý quyền.
- **Query allowlist và tham số hóa:** hạn chế truy vấn tự do hoặc lệnh từ người dùng.
- **Rate limit và giám sát:** phát hiện quét dữ liệu hàng loạt hoặc lạm dụng.
- **Secure evidence/export:** mã hóa, TTL và kênh phản hồi tin cậy khi thích hợp.
- **Không log payload:** tránh đưa email, token, điểm, dữ liệu nhạy cảm vào log điều phối.
- **Quản lý credential và scope vendor:** không chia sẻ token quản trị ra file ticket.
- **Quy trình rà soát lỗ hổng:** xem các đích dữ liệu chưa có owner hoặc connector không hoạt động.

**Không bao giờ dùng `WHERE email LIKE '%...%'` trên mọi tenant rồi gửi tất cả kết quả về hệ thống hỗ trợ** như một giải pháp thay thế xác minh chủ thể.

## 26. Ma trận kiểm thử tìm dữ liệu xuyên hệ thống

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| FIND-01 | Tìm hồ sơ theo account ID đã xác minh | Đúng bản ghi/tenant, có evidence |
| FIND-02 | Chỉ dùng email hiện hành khi người học từng đổi email | Test phát hiện thiếu dữ liệu lịch sử qua alias |
| FIND-03 | Hai học viên cùng email liên hệ | Không tự ghép/tiết lộ dữ liệu của người khác |
| FIND-04 | Một người có hai tài khoản liên quan | Cần mapping có chứng cứ, không tự đoán |
| FIND-05 | User ID bị tái sử dụng hoặc sai tenant | Không truy vấn/ghép sai chủ thể |
| FIND-06 | Learning DB có submission, object storage chứa nội dung | Có lookup đến object, không chỉ metadata DB |
| FIND-07 | Bài nhóm chứa dữ liệu ba người | Kết quả được đánh dấu cần scope/redaction |
| FIND-08 | Ticket support có tệp đính kèm | Tìm cả attachment có liên quan |
| FIND-09 | CRM dùng external ID khác ID nội bộ | Có mapping có kiểm chứng hoặc unresolved |
| FIND-10 | Email provider chỉ trả thông tin một trong nhiều account | Ghi partial, không giả nhận đủ |
| FIND-11 | Warehouse lưu pseudonym | Tra qua crosswalk được quản trị nếu có, tránh suy sai |
| FIND-12 | Dữ liệu đã băm email nhưng có khả năng liên kết | Không mặc định là ẩn danh |
| FIND-13 | Bảng aggregate nhóm rất nhỏ | Đánh giá khả năng suy ra cá nhân |
| FIND-14 | Event bus không hỗ trợ tra lịch sử | Ghi giới hạn, kiểm tra archive/consumer khi phù hợp |
| FIND-15 | DLQ chứa dữ liệu bị lỗi | Phát hiện đích còn dữ liệu cá nhân |
| FIND-16 | Log hết hạn trước khoảng thời gian được hỏi | Ghi giới hạn thời gian thay vì “chưa từng tồn tại” |
| FIND-17 | Search index có dữ liệu cũ | Kiểm tra bản sao và source version |
| FIND-18 | Cache chưa được đưa vào inventory | Phát hiện map drift, cập nhật kế hoạch |
| FIND-19 | Connector lỗi mạng | Kết quả `failed`, không phải `searched_no_match` |
| FIND-20 | Connector trả kết quả chỉ một trang | Dò pagination; không kết luận hoàn tất sớm |
| FIND-21 | Job tìm kiếm chạy trùng | Idempotent, không xuất/lưu dữ liệu thừa |
| FIND-22 | Event kết quả tìm cũ đến sau kết quả phiên bản mới | Không ghi đè kết quả đã đối soát |
| FIND-23 | Vendor báo đã nhận yêu cầu | Chưa coi là đã tìm xong |
| FIND-24 | Bên nhận độc lập có dữ liệu | Phân định vai trò, yêu cầu phối hợp phù hợp |
| FIND-25 | Backup không hỗ trợ truy vấn bản ghi | Ghi searchability và chính sách restore/retention |
| FIND-26 | Restore tạo lại dữ liệu đã chỉnh/xóa | Test đối soát các quyền sau snapshot |
| FIND-27 | File xuất dữ liệu nằm ở máy cá nhân | Phát hiện rủi ro và khắc phục theo chính sách |
| FIND-28 | Nhân viên tìm với từ khóa rộng toàn tenant | Kiểm soát truy vấn và audit phát hiện |
| FIND-29 | Tìm được dữ liệu của người đại diện và trẻ | Xác minh thẩm quyền, giới hạn dữ liệu liên quan |
| FIND-30 | Có dữ liệu nhạy cảm trong ô nhập tự do | Tránh xuất thô; áp dụng đánh giá scope và bảo vệ |
| FIND-31 | Không có data map cho một dịch vụ mới | Kế hoạch chưa đủ, yêu cầu điều tra |
| FIND-32 | Một đích trả zero nhưng query dùng sai key | Test đối soát phát hiện false negative |
| FIND-33 | Quyền yêu cầu là ngừng tiếp thị, hệ thống tìm cả bài thi nhưng bỏ qua CRM | Phạm vi mục đích được hiệu chỉnh, không quét sai trọng tâm |
| FIND-34 | Kết quả thuộc người khác trong file chung | Không tự tiết lộ/xóa bản ghi người khác |
| FIND-35 | Mọi connector thành công nhưng alias còn unresolved | Trạng thái tổng thể cần đánh giá, không tự gọi hoàn tất tuyệt đối |

**Tiêu chí đánh giá:** Mỗi ca cần điều kiện trước, dữ liệu giả lập, phạm vi tenant/quyền, hành động, kết quả dự kiến, bằng chứng và cách xử lý khi thất bại. Không chỉ kiểm tra `HTTP 200` của orchestration API.

## 27. Tình huống tổng hợp: yêu cầu truy cập của một học viên

### 27.1. Bối cảnh

Học viên A đã dùng nền tảng ba năm, đổi email hai lần, học bốn khóa, mở ba ticket, nhận chứng chỉ và được đưa vào hệ thống CRM cho một mục đích tiếp thị riêng khi còn đủ điều kiện.

Các hệ thống:

| Hệ thống | Khóa dữ liệu | Loại dữ liệu |
| --- | --- | --- |
| Identity DB | `accountId` | Hồ sơ và email hiện hành |
| Learning DB | `studentId` | Ghi danh, tiến độ, điểm |
| Object storage | `submissionId` | Bài làm và tệp |
| Support SaaS | `requesterId` / email lúc tạo | Ticket, tệp và nội dung tự do |
| Warehouse | `analyticsSubjectId` | Sự kiện, điểm dẫn xuất |
| Email Provider | `recipientId` | Lịch sử gửi, liên hệ |
| CRM | `contactId` | Phân khúc, chiến dịch |
| Backup | Theo snapshot | Bản sao vòng đời |

### 27.2. Lần tìm kiếm đầu tiên có gì sai?

Đội hỗ trợ truy vấn `accountId` trong Identity DB và `currentEmail` trong Support SaaS. Họ tìm được hồ sơ và một ticket, nhưng:

- Hai ticket được tạo bằng email cũ không xuất hiện.
- Object storage chưa được tìm qua `submissionId`.
- Warehouse dùng mã giả danh chưa có mapping trong ticket.
- CRM API đang lỗi, nhưng UI lại ghi “không có kết quả”.
- Không ai ghi phạm vi backup và các bản sao khác.

Báo cáo “đã tìm đủ mọi dữ liệu” ở giai đoạn này là **không có cơ sở**.

### 27.3. Kế hoạch sửa

1. Xác minh học viên A và tenant, lấy account/student IDs đã tin cậy.
2. Tra bảng mapping có version cho email cũ, requester ID và recipient ID.
3. Lấy danh sách khóa học, bài nộp và tệp theo quan hệ từ Learning DB.
4. Truy vấn Support SaaS theo ID đã xác minh thay vì chỉ email hiện hành.
5. Đánh giá mapping pseudonym của Warehouse; nếu chưa xác minh, ghi trạng thái unresolved và giao người phụ trách.
6. Retry CRM với backoff, kiểm tra owner/vendor thay vì giả định “không có dữ liệu”.
7. Ghi phạm vi backup, khả năng truy vấn và phương án restore/đối soát.
8. Chuyển kết quả vào bước đánh giá phạm vi quyền, che dữ liệu người khác và điều kiện pháp lý.
9. Tạo file phản hồi qua kênh an toàn; không gửi dữ liệu thô vào email chưa được xác minh.
10. Lưu bằng chứng và giới hạn; cập nhật data map vì đã phát hiện hai lỗ hổng.

### 27.4. Bảng kết quả ví dụ

| Đích | Kết quả ban đầu | Sau điều tra | Bằng chứng |
| --- | --- | --- | --- |
| Identity | Found | Verified | ID và scope theo tenant |
| Learning | Not searched | Found | Enrollment/submission locators |
| Object | Not searched | Found | Object metadata và quyền |
| Support | Partial | Found sau alias cũ | Mapping requester theo thời điểm |
| Warehouse | Unresolved | Đợi xác minh pseudonym | Crosswalk review |
| Email | Not searched | Found/zero tùy kết quả thực tế | Provider response |
| CRM | Failed | Retry hoặc tiếp tục failed | Vendor API evidence |
| Backup | Unknown | Inventory reviewed, không tra từng record | Snapshot policy và restore controls |

Nếu warehouse và CRM vẫn chưa được xác minh, trạng thái tổng thể phải thể hiện **công việc chưa hoàn tất/đang điều tra**, không tự coi là đủ chỉ vì đã có nhiều kết quả.

## 28. Phản mẫu thường gặp và cách khắc phục

| Phản mẫu | Nguy cơ | Hướng cải thiện |
| --- | --- | --- |
| “Tìm ở bảng users là đủ” | Bỏ sót học tập, hỗ trợ, analytics và vendor | Data map và search plan xuyên hệ thống |
| “Email là khóa duy nhất của người dùng” | Bỏ sót email cũ hoặc ghép nhầm | Identity mapping theo nguồn/thời gian |
| “Không tìm thấy tức không tồn tại” | False negative khi connector sai key/lỗi | Phân biệt zero, partial, failed |
| “Tìm tất cả bằng `SELECT *`” | Lộ dữ liệu không cần thiết | Truy vấn tối thiểu, metadata trước |
| “Hash email tức đã ẩn danh” | Bỏ sót dữ liệu có thể liên kết | Đánh giá pseudonym/anonymization thực tế |
| “Analytics chỉ có số liệu nên bỏ qua” | Có thể là điểm/nhãn theo cá nhân | Tra lineage và group size |
| “Chỉ có API mới cần kiểm tra” | CSV, tệp, log, SaaS cũ bị bỏ sót | Inventory và quy trình thủ công có kiểm soát |
| “Vendor xác nhận nhận request = xong” | Không có bằng chứng tìm/áp dụng | Theo dõi trạng thái từng bên |
| “Một yêu cầu xem cho phép xuất mọi ticket” | Có dữ liệu người khác | Scope, redaction và bảo vệ quyền |
| “Backup không tra được nên không cần đề cập” | Không đánh giá vòng đời và restore | Document searchability, policy và restore test |
| “100% hệ thống known đã tìm = 100% toàn tổ chức” | Bỏ sót map drift | Đo coverage inventory và giới hạn |
| “Đưa mọi kết quả vào ticket hỗ trợ” | Tạo bản sao dữ liệu nhạy cảm mới | Chỉ lưu metadata/locator, file tạm bảo vệ |
| “Báo cáo không có lỗi = không còn việc” | Alias, data class hoặc bên nhận chưa xác minh | Evidence ledger và trạng thái unresolved |
| “Một người có quyền xem thì có quyền xóa mọi thứ” | Nhầm discovery với execution | Tách đánh giá pháp lý và hành động |

## 29. Checklist trước khi đóng bước tìm kiếm

- [ ] Chủ thể hoặc đại diện được xác minh theo mức phù hợp.
- [ ] Loại quyền, mục đích, phạm vi tenant, tổ chức và luật áp dụng đã được phân loại.
- [ ] Có data inventory, DFD và lineage đủ cho những hệ thống có liên quan.
- [ ] Có ID chính và các alias đã được xác minh, gồm email/ID cũ khi cần.
- [ ] Mapping không suy đồng nhất người chỉ từ tên, email dùng chung hoặc mã thiết bị.
- [ ] Search plan có danh sách đích, query method, owner, phiên bản và bằng chứng.
- [ ] Có xem xét structured DB, object, search index, cache, event/log, analytics và nhà cung cấp.
- [ ] Có xem dữ liệu dẫn xuất/pseudonym có thể còn liên kết với người.
- [ ] Có phương án tìm dữ liệu không cấu trúc, CSV/export và hệ thống không có API.
- [ ] Các truy vấn dùng tham số và quyền backend, cô lập tenant và bản ghi.
- [ ] Có tách quyền tìm metadata khỏi quyền đọc/tiết lộ nội dung.
- [ ] Các đích có trạng thái đúng: found, zero, partial, failed, unresolved hoặc không thể tra.
- [ ] Có xử lý pagination, retry, event cũ, API vendor lỗi và giới hạn thời gian tìm.
- [ ] Có đánh giá backup/restore và những dữ liệu có khả năng được phục hồi.
- [ ] Kết quả có phân biệt dữ liệu của chủ thể và dữ liệu liên quan người khác.
- [ ] Tìm thấy dữ liệu không bị tự động cung cấp/xóa trước scope/legal assessment.
- [ ] File tạm, log và evidence ledger không chứa dữ liệu cá nhân vượt mức cần.
- [ ] Các đích chưa thể xác minh có owner, mức rủi ro, kế hoạch và trạng thái thật.
- [ ] Kết quả tìm kiếm dẫn được đến workflow quyền tương ứng và phản hồi có thể giải trình.
- [ ] Data map đã được cập nhật nếu phát hiện một kho hoặc luồng chia sẻ bị bỏ sót.

## 30. Câu hỏi tự kiểm tra và bài tập thực hành

### Câu hỏi

1. Tại sao một truy vấn thành công ở Identity DB chưa chứng minh đã tìm đủ dữ liệu của học viên?
2. Phân biệt `searched_no_match`, `partial_search`, `failed` và `identity_unresolved`.
3. Vì sao email không nên là khóa liên kết duy nhất khi tìm dữ liệu theo chủ thể?
4. Một học viên đổi email hai lần. Các khóa nào có thể giúp tìm ticket và lịch sử gửi?
5. Dữ liệu trong warehouse đã thay tên bằng pseudonym ID có còn cần đánh giá không?
6. Khi một PDF bài nhóm có dữ liệu ba người, quyền của chủ thể nào cần được xem xét trước khi xuất?
7. Bản đồ dữ liệu lỗi thời ảnh hưởng đến chất lượng search plan như thế nào?
8. Cần ghi gì về backup không hỗ trợ truy vấn theo từng bản ghi?
9. Một vendor API lỗi trả HTTP 500. Vì sao không được ghi “không có dữ liệu”?
10. Tách metadata locator và nội dung dữ liệu thật có lợi ích gì?
11. Vì sao `SELECT *` và export toàn bộ database không phải giải pháp mặc định?
12. Khi nào phải thực hiện đánh giá scope/legal sau khi tìm thấy bản ghi?
13. Thế nào là bằng chứng kết quả tìm kiếm đủ để giải trình; có thể khẳng định “không còn dữ liệu ở bất kỳ đâu” không?
14. Một log chỉ giữ 30 ngày. Truy vấn không thấy sự kiện năm trước nói được điều gì?
15. Khi một job backfill tạo lại dữ liệu đã xóa, cần khắc phục những lớp kiểm soát nào?

### Bài tập

Giả sử nền tảng có:

- `identity_db` — account ID và email hiện hành;
- `learning_db` — student ID, ghi danh, điểm, bài nộp;
- `files_bucket` — tệp theo submission ID;
- `support_saas` — ticket theo requester ID hoặc email lịch sử;
- `analytics_warehouse` — pseudonym ID và feature;
- `notification_provider` — recipient ID;
- `partner_crm` — contact ID;
- `backup_archive` — snapshot bất biến theo lịch.

Học viên A yêu cầu: **“Hãy cung cấp dữ liệu cá nhân về tôi và giải thích các bên nhận.”** Học viên đã từng đổi email, từng học trong hai tổ chức, có bài tập nhóm và một vendor hiện bị lỗi API.

Hãy:

1. Lập **search scope** và danh sách những yếu tố cần xác minh trước khi truy xuất nội dung.
2. Vẽ **identity graph** từ account ID đến student ID, submission ID, support requester ID, pseudonym ID và external IDs.
3. Lập **search plan**: hệ thống, key, truy vấn, phạm vi tenant, owner, mức tin cậy và cách ghi bằng chứng.
4. Chỉ rõ phần dữ liệu nào có thể liên quan người thứ ba và cần scope/redaction.
5. Viết ít nhất **tám ca kiểm thử**, gồm email cũ, hai tenant, pseudonym, bài nhóm, vendor lỗi, object attachment, retry và backup.
6. Thiết kế **evidence ledger** thể hiện phân biệt found, zero, failed, partial và unresolved.
7. Nêu cách tránh tạo bản sao thừa trong quá trình tìm kiếm.
8. Giải thích cách chuyển kết quả sang bước đánh giá quyền và trả lời học viên **mà không kết luận quá phạm vi bằng chứng**.
9. Đề xuất một cải tiến *Privacy by Design* để các yêu cầu lần sau dễ xử lý hơn.

**Tiêu chí đánh giá:** Lời giải tốt cho thấy **dữ liệu có thể ở đâu, vì sao bản ghi gắn với đúng người, kết quả nào đã được tìm/kiểm chứng, điểm mù nào còn tồn tại, cách bảo vệ người khác và bước tiếp theo để xử lý quyền**.

## 31. Ghi nhớ và nguồn tham khảo

- **Tìm dữ liệu cá nhân là tìm một đồ thị**, không chỉ tra một bảng. Mục đích, hệ thống, lineage, bản sao và bên nhận đều quan trọng.
- **Định danh phải có chứng cứ.** Account ID, student ID, email cũ, external ID và pseudonym cần mapping theo phạm vi và thời gian.
- **Tìm thấy chưa có nghĩa được tiết lộ hoặc xóa.** Luôn có bước đánh giá quyền, căn cứ/ngoại lệ và dữ liệu người khác.
- **Không tìm thấy khác không thể tìm.** Phân biệt kết quả zero, partial, failed và unresolved.
- **Metadata và locator trước, nội dung sau.** Truy vấn tối thiểu, quyền hạn hẹp, bảo vệ file tạm và audit.
- **Đối tác, file không cấu trúc và backup không được biến mất khỏi bản đồ** chỉ vì connector khó triển khai.
- **Bằng chứng giải trình phải ghi phạm vi và giới hạn**, không tuyên bố 100% nếu inventory còn điểm mù.
- ***Privacy by Design* giúp tìm dễ và an toàn hơn** bằng ID ổn định, schema có purpose, data lineage, hạn lưu, quyền theo bản ghi và connector sẵn sàng phục vụ chủ thể.

**Tài liệu đối chiếu chính thức:**

1. [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) — quyền của chủ thể dữ liệu và các nghĩa vụ liên quan (Cổng thông tin văn bản Chính phủ Việt Nam).
2. [Nghị định 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) — hướng dẫn thi hành Luật Bảo vệ dữ liệu cá nhân, quy trình xử lý quyền khi áp dụng.
3. [GDPR — Quy định (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) — đặc biệt Chương III về quyền, Điều 5 về nguyên tắc, Điều 28 về processor khi có liên quan.
4. [European Data Protection Board — Data Subject Rights](https://www.edpb.europa.eu/topics/key-gdpr-concepts/data-subject-rights_en) — nguồn hướng dẫn GDPR.

Bài là hướng dẫn học thuật và kiến trúc hệ thống, không phải kết luận pháp lý cho từng yêu cầu thực tế. Khi áp dụng cần kiểm tra luật có hiệu lực, thẩm quyền, vai trò các bên, điều kiện/ngoại lệ và hệ thống dữ liệu thực.

Hãy đặt câu hỏi cuối cùng khi đóng bước tìm kiếm: **“Chúng ta đã truy vết những nơi nào bằng những khóa và bằng chứng nào, biết rõ đích chưa kiểm tra nào, và có đủ cơ sở để chuyển tiếp yêu cầu mà không làm lộ dữ liệu của người khác không?”**
