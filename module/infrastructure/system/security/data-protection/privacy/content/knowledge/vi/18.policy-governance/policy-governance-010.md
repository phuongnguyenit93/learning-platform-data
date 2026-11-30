# Liên kết chính sách với kiểm soát kỹ thuật

## 1. Vì sao chính sách quyền riêng tư phải trở thành hành vi của hệ thống?

Một tổ chức có thể viết trong chính sách: “Chúng tôi chỉ thu thập dữ liệu cần thiết, bảo vệ quyền của chủ thể dữ liệu và xóa khi hết mục đích”. Nhưng nếu giao diện vẫn yêu cầu số điện thoại không cần thiết, SDK tự động gửi sự kiện sang đối tác, log ghi toàn bộ nội dung biểu mẫu và job xóa không chạy, thì lời cam kết **chưa được biến thành kiểm soát vận hành**.

**Liên kết chính sách với kiểm soát kỹ thuật** là quá trình chuyển những nguyên tắc và nghĩa vụ được tổ chức phê duyệt thành **yêu cầu có thể thực thi, cấu hình, kiểm thử, giám sát và chứng minh** trên hệ thống thật. Mỗi nghĩa vụ quan trọng phải có câu trả lời rõ: *ai chịu trách nhiệm, hệ thống nào áp dụng, hành vi nào được cho phép hoặc bị chặn, kiểm thử thế nào và bằng chứng nằm ở đâu?*

Ví dụ trong nền tảng học trực tuyến, chính sách nội bộ quy định: **Không được đưa dữ liệu sức khỏe của người học vào sự kiện analytics.** Một triển khai tốt sẽ có schema allowlist cho sự kiện, bộ lọc tại nguồn, kiểm thử payload thực trước phát hành, cảnh báo nếu xuất hiện trường không được duyệt, quy trình xử lý ngoại lệ và bằng chứng kiểm thử. Chỉ dặn kỹ sư “đừng gửi dữ liệu sức khỏe” là chưa đủ.

Bài **Liên kết chính sách với kiểm soát kỹ thuật** thuộc chương **Quản trị chính sách** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**. Nội dung kết nối các hoạt động bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, Privacy by Design, chia sẻ, lưu giữ/xóa, quyền của chủ thể dữ liệu và đánh giá tác động.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **chính sách, tiêu chuẩn, quy trình, kiểm soát, cơ chế thực thi và bằng chứng**.
2. Xây một **chuỗi truy vết (traceability)** từ yêu cầu chính sách đến code/cấu hình, kiểm thử và owner.
3. Chuyển câu cam kết chung thành các **control objectives và acceptance criteria** có thể kiểm chứng.
4. Phân biệt **kiểm soát phòng ngừa, phát hiện, khắc phục** và kiểm soát tổ chức so với kỹ thuật.
5. Áp dụng liên kết này cho **thu thập dữ liệu, consent, quyền, phân quyền, log, retention, nhà cung cấp, dữ liệu AI và PIA/DPIA**.
6. Thiết kế **policy-as-code**, data contracts, CI/CD gates và giám sát thực tế mà không nhầm code với toàn bộ nghĩa vụ pháp lý.
7. Xây **control catalog, RACI, risk register, exception register và evidence pack**.
8. Kiểm tra hiệu quả bằng tình huống sai lệch, kết quả kiểm thử, chỉ số vận hành và quy trình cải tiến.
9. Lập kế hoạch xử lý khi chính sách thay đổi nhưng một số hệ thống chưa cập nhật.

> **Lưu ý về pháp lý:** GDPR được dùng làm khung tham khảo về nguyên tắc, trách nhiệm giải trình và các biện pháp kỹ thuật/tổ chức. Pháp luật Việt Nam, hợp đồng, tiêu chuẩn ngành và yêu cầu của từng khu vực cần được xem **theo văn bản đang có hiệu lực và hoạt động thực tế**. Không lấy một control mẫu, deadline hay căn cứ theo GDPR làm nghĩa vụ chung ở mọi nước; cũng không coi việc test pass là kết luận hợp pháp cho một hoạt động xử lý.

## 2. Sáu tầng từ lời cam kết đến bằng chứng

Một kiến trúc quản trị hiệu quả thường phân biệt sáu tầng liên quan nhưng không đồng nhất.

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **1. Chính sách (policy)** | Tổ chức cam kết hoặc yêu cầu điều gì? | Chỉ thu dữ liệu cần thiết cho mục đích đã xác định |
| **2. Tiêu chuẩn (standard)** | Một yêu cầu phải đạt mức kỹ thuật/vận hành nào? | Sự kiện analytics chỉ có những trường được duyệt |
| **3. Quy trình (procedure)** | Ai làm, khi nào, theo thứ tự nào? | Thêm event mới phải có review dữ liệu và phê duyệt |
| **4. Kiểm soát (control)** | Làm gì để phòng ngừa/phát hiện/sửa sai? | Strict schema ở collector, chặn trường lạ |
| **5. Triển khai (implementation)** | Kiểm soát nằm ở đâu và hoạt động ra sao? | Validator API, cấu hình SDK, CI job, IAM policy |
| **6. Bằng chứng (evidence)** | Chứng minh nó hoạt động trong thực tế thế nào? | Kết quả test, log thay đổi, kết quả scan payload, thống kê chặn |

Không nên gộp mọi thứ thành “policy document” hoặc “security checklist”. Một văn bản có tiêu đề rất đầy đủ nhưng không chỉ ra **điểm áp dụng thực tế** sẽ khó kiểm soát sự sai lệch giữa cam kết và hành vi hệ thống.

### 2.1. Chính sách không phải code

Chính sách nêu **ý định và quy tắc quản trị**. Code chỉ thực hiện một phần quy tắc trong ngữ cảnh cụ thể. Những câu hỏi như “mục đích này có hợp pháp không?” hoặc “ngoại lệ xóa này có áp dụng không?” cần đánh giá pháp lý và trách nhiệm của con người; không thể được chứng minh chỉ bằng một phép so sánh boolean.

### 2.2. Code không thay trách nhiệm giải trình

Một gateway có thể từ chối field không nằm trong allowlist, nhưng vẫn thu **quá nhiều trường ngay trong allowlist** nếu thiết kế ban đầu chưa đánh giá cần thiết. Ngược lại, một policy đúng có thể chưa được enforcement ở SDK chạy ngoài gateway. Cần cả **quyết định đúng** và **thực thi đúng**.

## 3. Chuỗi truy vết chuẩn: policy → control → evidence

~~~mermaid
flowchart TD
    A[Nguyên tắc và nghĩa vụ pháp lý] --> B[Chính sách được phê duyệt]
    B --> C[Yêu cầu và control objective]
    C --> D[Control được thiết kế]
    D --> E[Enforcement point: UI/API/SDK/job/IAM]
    E --> F[Kiểm thử và giám sát]
    F --> G[Bằng chứng và người chịu trách nhiệm]
    G --> H[Đánh giá sai lệch, ngoại lệ và cải tiến]
    H --> B
~~~

Mối liên kết phải đi **hai chiều**:

- Từ chính sách xuống: một yêu cầu về xóa dữ liệu dẫn tới những job, adapter, vendor và phép kiểm tra nào?
- Từ hệ thống lên: một chức năng mới thu trường “device_identifier” phục vụ mục đích gì, được phê duyệt dựa trên yêu cầu nào, và đã cập nhật thông báo chưa?

### 3.1. Một ví dụ hoàn chỉnh

**Chính sách:** Dữ liệu phục vụ gợi ý tùy chọn không được xử lý khi chưa có điều kiện hợp lệ cho mục đích đó.

**Control objective:** Mọi điểm phát sinh sự kiện gợi ý phải kiểm tra trạng thái lựa chọn và căn cứ tương ứng trước khi gửi hoặc xử lý.

**Kiểm soát:** Purpose gate ở client và server, SDK không khởi tạo ngoài điều kiện, job queue kiểm tra lại khi thực thi.

**Test:** Người dùng chưa lựa chọn hoặc đã rút đồng ý thì số sự kiện cho mục đích đó phải bằng 0 trong luồng kiểm thử đã định nghĩa.

**Evidence:** Test report, bản cấu hình phiên bản, danh sách điểm phát sinh sự kiện, kết quả kiểm tra lưu lượng, nhật ký thay đổi.

**Owner:** Product owner chịu trách nhiệm mục đích; privacy/legal đánh giá điều kiện; engineering thực thi; nhóm kiểm thử/giám sát xác minh.

### 3.2. Vì sao cần liên kết hai chiều?

Không có chiều từ code lên policy, một nhóm kỹ thuật có thể thêm trường cho analytics mà không biết cần cập nhật mục đích/notice. Không có chiều từ policy xuống code, người làm quản trị có thể không biết nghĩa vụ đang phụ thuộc vào một job cũ đã ngừng chạy.

## 4. Bắt đầu từ nghĩa vụ chính xác, không từ công cụ

Trước khi chọn công cụ, tổ chức phải xác định **nguồn nghĩa vụ và phạm vi**:

- Pháp luật và điều kiện áp dụng theo khu vực, vai trò, loại dữ liệu và mục đích.
- Quyết định và chính sách được tổ chức phê duyệt.
- Cam kết trong thông báo quyền riêng tư gửi người dùng.
- Hợp đồng với khách hàng, processor, đối tác và nhà cung cấp.
- Nghĩa vụ theo tiêu chuẩn/chứng nhận nếu tổ chức áp dụng.
- Quy định lưu giữ/chứng cứ và các ngoại lệ hợp lệ.
- Kết luận PIA/DPIA, risk acceptance và biện pháp đã cam kết.

### 4.1. GDPR làm ví dụ tham chiếu

Những điều khoản thường liên quan khi xây catalog kiểm soát:

| Tham chiếu GDPR | Nội dung cần xem | Ví dụ control family |
| --- | --- | --- |
| Điều 5 | Nguyên tắc xử lý, gồm mục đích, tối thiểu, lưu giữ và trách nhiệm giải trình | Purpose register, data contracts, retention |
| Điều 6 và khi liên quan Điều 9 | Cơ sở/điều kiện xử lý | Purpose gate và legal review |
| Điều 7(3) | Rút đồng ý khi hoạt động dựa trên đồng ý | Consent ledger và ngừng hoạt động liên quan |
| Điều 12–22 | Quyền và quy trình đáp ứng theo điều kiện | DSAR workflow, verification, export/delete |
| Điều 24 | Trách nhiệm controller và biện pháp thích hợp | Ownership, đánh giá/kiểm tra hiệu quả |
| Điều 25 | Data protection by design/default | Default privacy, minimize và access restriction |
| Điều 28 | Ràng buộc quan hệ controller–processor | Vendor review, DPA, hỗ trợ quyền |
| Điều 30 | Hồ sơ hoạt động xử lý khi áp dụng | Data mapping/ROPA |
| Điều 32 | An toàn xử lý dựa trên rủi ro | IAM, mã hóa, bảo mật, kiểm thử |
| Điều 35 | DPIA khi có điều kiện rủi ro cao | Risk gate và biện pháp theo DPIA |

Đây là **bản đồ gợi ý**, không phải ánh xạ một-một bắt buộc. Một yêu cầu pháp lý có thể cần nhiều kiểm soát; một kiểm soát có thể hỗ trợ nhiều nghĩa vụ; pháp luật khác có cấu trúc riêng.

### 4.2. Không dùng citation pháp lý như một thẻ kỹ thuật

Ghi “Control SEC-42 = GDPR Điều 32” quá mơ hồ. Cần biết **nguy cơ gì, nhóm dữ liệu nào, kiểm soát nào, mức hiệu quả nào và bằng chứng gì**. Điều khoản pháp lý không thay đặc tả kỹ thuật.

## 5. Viết yêu cầu có thể kiểm tra từ lời văn chung

Một chính sách tốt phải được **phân rã thành câu có chủ thể, hành vi, điều kiện, phạm vi và kết quả**.

### 5.1. Mẫu câu kiểm soát

~~~text
Đối với <nhóm dữ liệu / hoạt động / người dùng>
khi <điều kiện, mục đích, vùng, rủi ro>,
<hệ thống hoặc vai trò> PHẢI / KHÔNG ĐƯỢC <hành vi>,
trong <phạm vi và thời hạn>,
và <cách kiểm chứng kết quả>.
~~~

Ví dụ từ “Bảo vệ dữ liệu cá nhân khỏi truy cập không được phép”:

- Backend **phải** kiểm tra subject và tenant cho mỗi yêu cầu tải bản sao.
- Nhân viên support **không được** đọc dữ liệu nhạy cảm chỉ vì có quyền xem trạng thái ticket.
- Quyền tạm **phải** tự hết hạn theo policy; việc cấp quyền có owner và audit.
- API tải **phải** từ chối khi package recipient khác người đã xác thực.

### 5.2. Tiêu chí đạt/không đạt cần rõ

“Bảo vệ tốt”, “định kỳ xóa” hoặc “chỉ gửi khi cần” chưa đủ để viết test. Thay bằng:

- Trường nào được phép trong payload?
- Điều kiện nào cho phép gửi?
- Ai có thẩm quyền phê duyệt?
- Sự kiện nào bắt đầu kết thúc retention?
- Đường dữ liệu nào phải được kiểm soát?
- Hệ thống dừng hay cảnh báo khi sai lệch?
- Bằng chứng thu được ở đâu?

Khi chưa có thời hạn cụ thể do owner đánh giá/phê duyệt, **không tự điền một con số giả làm chính sách thật**.

## 6. Phân biệt control objective, control implementation và test

Một lỗi quản trị hay gặp là ghi một “control” bằng tên công cụ: “Sử dụng hệ thống DLP”. Tên công cụ không cho biết tiêu chí kiểm soát đã đạt chưa.

| Thành phần | Nội dung đúng |
| --- | --- |
| **Risk statement** | Dữ liệu sức khỏe có thể lọt vào analytics SDK rồi tới đối tác |
| **Control objective** | Không truyền dữ liệu sức khỏe cho mục đích analytics không được phép |
| **Preventive control** | Không thu field ở UI; event allowlist; chặn SDK ngoài điều kiện |
| **Detective control** | Test network/payload và cảnh báo schema drift |
| **Corrective control** | Ngắt event, thu hồi dữ liệu không phù hợp, điều tra bên nhận |
| **Implementation** | Đoạn code, cấu hình SDK, collector, pipeline, CI |
| **Test** | Gửi dữ liệu giả lập có trường bị cấm, xác nhận không phát sinh/chuyển tiếp |
| **Evidence** | Kết quả test và cấu hình đã phát hành |
| **Owner** | Product/data owner và engineering owner phân định trách nhiệm |
| **Review trigger** | Thay SDK, mục đích, field, vendor hoặc điều kiện processing |

Một control objective tốt phải còn đúng nếu đổi nhà cung cấp DLP hoặc framework; **implementation** có thể thay nhưng mục tiêu bảo vệ vẫn giữ.

## 7. Ba loại kiểm soát và cách kết hợp

| Loại | Vai trò | Ví dụ privacy |
| --- | --- | --- |
| **Phòng ngừa (preventive)** | Ngăn hành vi sai trước khi xảy ra | Backend authorization, schema allowlist, purpose gate |
| **Phát hiện (detective)** | Phát hiện sai lệch hoặc thất bại | Payload monitor, audit, alert truy cập ngoài scope |
| **Khắc phục (corrective)** | Dừng tổn hại, đưa hệ thống về phạm vi phù hợp | Thu hồi link, xóa bản sao thừa, rollback SDK |

Nhiều nguyên tắc privacy cần cả ba:

- **Consent:** không gửi event khi chưa đủ điều kiện; phát hiện event sai; dừng và xử lý dữ liệu đã gửi khi cần.
- **Retention:** TTL/lifecycle; báo cáo dữ liệu quá hạn; purge/reconcile và xử lý bản sao.
- **Access:** chặn đọc ngoài quyền; alert truy cập bất thường; revoke quyền và xử lý sự cố.
- **Transparency:** đưa thay đổi dữ liệu qua review; phát hiện notice lệch thực tế; sửa notice/hoạt động và thông báo khi cần.

Chỉ có control phát hiện sẽ chấp nhận tổn hại có thể đã xảy ra. Chỉ có control phòng ngừa thiếu giám sát dễ bị vô hiệu do thay đổi hoặc lỗi cấu hình.

## 8. Catalog kiểm soát: đơn vị quản trị trung tâm

Một **control catalog** giúp tránh mỗi nhóm tự đặt cách diễn giải chính sách, nhưng phải cho phép đặc thù từng hệ thống.

### 8.1. Những trường nên có

| Trường | Nội dung |
| --- | --- |
| Control ID | Mã ổn định, không phụ thuộc đường dẫn code |
| Policy requirement | Câu yêu cầu và phiên bản/nguồn |
| Risk / harm | Tổn hại nào được ngăn |
| Control objective | Hành vi mong muốn có thể đo |
| Scope | Dataset, môi trường, tenant, mục đích, vùng |
| Control type | Preventive, detective, corrective |
| Implementation point | API, SDK, DB, IAM, job, vendor hoặc quy trình |
| Owner/accountable | Người chịu trách nhiệm chính |
| Operator | Người triển khai/vận hành |
| Evidence | Cấu hình, log, test, review, kết quả job |
| Frequency | Khi thay đổi, mỗi release, định kỳ hoặc thời gian thực |
| Acceptance criteria | Điều kiện PASS/FAIL |
| Exceptions | Ngoại lệ có căn cứ, hạn, owner |
| Dependencies | Điều kiện/phụ thuộc bên ngoài |
| Residual risk | Rủi ro còn lại sau kiểm soát |
| Last test / next review | Tính cập nhật của hiệu lực |

### 8.2. Ví dụ control record

~~~yaml
# Ví dụ minh họa; placeholder cần được thay khi triển khai.
control_id: PRV-MIN-API-001
policy_reference: PRIVACY-DATA-MINIMIZATION-v2
requirement: only_approved_fields_may_be_collected_for_progress
control_objective: reject_unapproved_personal_fields_at_progress_api
risk: unnecessary_data_collection_and_secondary_exposure
scope:
  system: learning_api
  endpoint: save_progress
  data_categories:
    - learning_progress
type:
  - preventive
  - detective
implementation:
  primary: strict_schema_validator
  secondary: event_and_log_payload_tests
accountable_owner: learning_data_owner
implementation_owner: platform_engineering
acceptance:
  - unapproved_fields_not_stored_or_forwarded
  - no_raw_sensitive_request_payload_in_logs
evidence:
  - approved_contract_version
  - ci_test_results
  - runtime_schema_violation_metrics
exception:
  allowed_only_with_approved_expiry_and_scope: true
review_triggers:
  - new_field
  - sdk_or_api_change
  - new_purpose
  - incident
~~~

Catalog chỉ có giá trị nếu **được cập nhật và có đường liên kết tới hệ thống đang vận hành**. Không dùng YAML mẫu làm bằng chứng một control thực tế đang chạy.

## 9. Bản đồ kiểm soát theo vòng đời dữ liệu

~~~mermaid
flowchart LR
    A[Purpose và legal review] --> B[Thu thập tối thiểu]
    B --> C[Xử lý theo purpose]
    C --> D[Lưu trữ/phân quyền]
    D --> E[Chia sẻ/bên nhận]
    E --> F[Retention và xóa]
    B --> G[Minh bạch và lựa chọn]
    C --> H[Quyền chủ thể và giải trình]
    D --> H
    E --> H
    F --> H
    H --> I[Evidence, risk review, cải tiến]
    I --> A
~~~

Một nguyên tắc chỉ được áp dụng ở một tầng chưa chắc bao phủ toàn bộ dữ liệu. Ví dụ chính sách yêu cầu “xóa khi hết hạn”, nhưng nếu chỉ có TTL ở database chính, các bản sao ở **queue, cache, logs, warehouse, backup, export và processor** vẫn cần được đánh giá.

### 9.1. Mapping theo mục đích thay vì theo công nghệ

Một dataset có thể phục vụ **tiến độ học** và **thống kê tùy chọn**. Hai mục đích có thể khác nhau về căn cứ, lựa chọn, người nhận, retention. Không gán một nhãn “đã được xử lý hợp pháp” chung cho toàn bảng rồi dùng cho mọi luồng.

### 9.2. Kiểm soát xuyên vòng đời

Một dữ liệu cá nhân có thể bị sao chép, đổi định dạng hoặc tạo suy diễn. Control mapping cần xem **nguồn, dữ liệu dẫn xuất và bản sao**, không chỉ bản ghi gốc.

## 10. Data inventory và data flow là nền cho việc thực thi chính sách

Để biết phải thực thi một yêu cầu ở đâu, cần biết **dữ liệu nằm và chảy qua đâu**.

| Trường trong inventory | Vì sao quan trọng cho control mapping |
| --- | --- |
| Dataset/source | Xác định nơi control cần áp dụng |
| Personal data categories | Chọn rule theo loại dữ liệu |
| Data subject scope | Biết cá nhân, trẻ em, nhóm liên quan |
| Purpose ID | Xác định điều kiện và mức thu theo mục đích |
| Legal basis/conditions | Cơ sở được đánh giá, không chỉ cờ kỹ thuật |
| Controller/processor role | Trách nhiệm với các bên |
| Recipient/subprocessor | Điểm chia sẻ và kiểm soát bên nhận |
| Retention | Các điểm cần xóa/hết hạn |
| Identifiers/joins | Khả năng liên kết, rủi ro suy diễn và DSAR |
| Access roles | Ai đọc, sửa, xuất hoặc quản trị |
| Logs/queues/backups | Những bản sao thường bị bỏ sót |
| Control IDs | Liên kết dataset với yêu cầu và kiểm chứng |
| Owner/last verified | Ai cập nhật, bằng chứng còn mới không |

**Không thể quản trị điều không biết đang tồn tại.** Nhưng data discovery cũng cần giới hạn truy cập; không tạo kho tổng hợp toàn bộ dữ liệu cá nhân không cần thiết chỉ để làm inventory.

### 10.1. Sơ đồ học tập minh họa

~~~mermaid
flowchart TD
    U[Người học] --> UI[Web/mobile]
    UI --> ID[(Account)]
    UI --> LP[(Learning progress)]
    UI --> SDK[Analytics SDK]
    LP --> WH[(Warehouse)]
    LP --> REC[Recommendation service]
    ID --> ESP[Email processor]
    UI --> LOG[(Logs/traces)]
    ID --> BK[(Backup)]
    LP --> BK
    ID --> DSAR[Rights workflow]
    LP --> DSAR
    WH --> DSAR
    ESP --> DSAR
~~~

Đối với mỗi cạnh, cần biết **trường gì được truyền, mục đích, điều kiện, quyền, bên nhận, thời hạn và control ID**. Sơ đồ đẹp mà thiếu các thuộc tính đó chưa đủ làm bằng chứng.

## 11. Chính sách tối thiểu hóa → allowlist từ giao diện đến backend

**Policy requirement:** Chỉ thu dữ liệu cần thiết và phù hợp với mục đích đã xác định.

**Control objective:** API lưu tiến độ chỉ nhận những trường cần thiết, không lưu hoặc truyền hồ sơ người dùng đầy đủ.

### 11.1. API thiếu giới hạn

~~~json
{
  "learner": {
    "id": "learner-101",
    "email": "learner@example.invalid",
    "birth_date": "2000-01-01",
    "health_note": "private-example"
  },
  "lesson_id": "intro-1",
  "checkpoint": 0.75
}
~~~

Ngay cả khi backend không dùng health_note, dữ liệu đã đến gateway, logs, monitoring và có thể bị replay.

### 11.2. API với hợp đồng tối thiểu

~~~json
{
  "lesson_id": "intro-1",
  "checkpoint": 0.75
}
~~~

Backend lấy người dùng từ **ngữ cảnh xác thực đáng tin**, kiểm tra tenant và quyền với bài học. Chỉ chấp nhận trường có trong strict schema; giám sát log để không ghi raw request body.

### 11.3. Mẫu đặc tả điều kiện PASS

~~~text
Given: authenticated learner A and approved progress API contract
When: the client submits extra field health_note
Then:
  request is rejected or the field is removed according to reviewed design
  field is not persisted, forwarded or logged
  schema violation is observable without recording sensitive value
And:
  the normal progress use case still works
~~~

### 11.4. Tránh bẫy “backend đã lọc”

Nếu một SDK chạy trực tiếp trên thiết bị và gửi cho đối tác, backend sẽ **không thấy luồng đó**. Cần kiểm tra client và network, không chỉ API của tổ chức.

## 12. Giới hạn mục đích → purpose gates và khả năng thực thi lựa chọn

Chính sách có thể nêu: “Dữ liệu marketing không được dùng cho analytics khác khi không đủ điều kiện xử lý”. Việc cài đặt phải đi xuống **collector, data pipeline, job, vendor và downstream API**.

### 12.1. Không gộp mục đích vào một cờ

~~~text
core_learning_progress      -> điều kiện riêng của dịch vụ
optional_marketing          -> lựa chọn/điều kiện riêng
optional_analytics          -> lựa chọn/điều kiện riêng
optional_recommendations    -> lựa chọn/điều kiện riêng
security_event_logging      -> mục đích và giới hạn riêng
~~~

Một cờ **tracking_enabled** có thể quá mơ hồ để ngăn sự kiện từ mục đích đã bị rút nhưng vẫn giữ hoạt động cần thiết khác.

### 12.2. Control mapping

| Chính sách | Điểm thực thi | Test |
| --- | --- | --- |
| Không khởi tạo SDK tùy chọn khi chưa đủ điều kiện | SDK init/client | Không có kết nối/event ngoài điều kiện |
| Không xử lý event marketing khi trạng thái không hợp lệ | Collector/server gate | Event bị chặn đúng purpose |
| Không phát lại event đã không còn được phép | Queue/job execution gate | Retry/offline không gửi event sai |
| Không dùng dữ liệu cho mục đích mới ngoài phê duyệt | Warehouse/API/model purpose gate | Truy vấn mục đích ngoài scope bị từ chối |
| Rút đồng ý dễ thực hiện khi áp dụng | UI và consent service | Rút có hiệu lực theo trạng thái/version |

### 12.3. Kiểm soát race condition

Người dùng rút đồng ý lúc một queue vẫn có hàng nghìn event. Nếu job chỉ kiểm tra trạng thái **tại thời điểm tạo event** hoặc luôn tin dữ liệu trong queue, hoạt động tương lai có thể tiếp tục ngoài phạm vi. Cần chính sách rõ về thời điểm và điều kiện áp dụng, **kiểm tra phù hợp tại xử lý**, event version, idempotency và quy trình xử lý dữ liệu đã gửi.

### 12.4. Không tự quyết căn cứ bằng code

Một hàm trả về **consent=true** không chứng minh đồng ý hợp lệ theo luật. Cần nội dung thông báo, điều kiện đồng ý, khả năng rút, phạm vi mục đích và bằng chứng phù hợp do chính sách và review quy định.

## 13. Chính sách minh bạch → đồng bộ notice với hành vi thật

**Policy requirement:** Cá nhân được thông tin rõ, đúng lúc và đủ về hoạt động xử lý theo luật áp dụng.

### 13.1. Những điểm nối cần thiết

- Mỗi hoạt động có **Purpose ID** liên kết tới thông báo đang có hiệu lực.
- Data inventory ghi nhóm dữ liệu, nguồn và bên nhận thực tế.
- Tính năng mới thêm SDK, vendor hoặc profiling phải kích hoạt **notice review**.
- Version notice/consent có thể được truy vết với thời điểm người dùng chọn.
- Test mạng và data contracts giúp phát hiện **dữ liệu thực gửi khác mô tả**.
- Quy trình thay đổi có owner quyết định thời điểm thông báo lại hoặc xin lựa chọn mới nếu điều kiện yêu cầu.

### 13.2. Test sai lệch

Một trang thông báo ghi “không thu vị trí chính xác”, nhưng app mới bật SDK GPS chạy nền. Control phát hiện cần chỉ ra **sai lệch và nơi phát sinh**, không đơn thuần ghi nhận “notice đã được đăng”.

### 13.3. Nội dung minh bạch không thay quyền hạn

Việc công bố một hoạt động không tự làm hoạt động đó có căn cứ hoặc cần thiết. Một release gate tốt kiểm tra **purpose, legal assessment, necessity, notice và control** như các điều kiện riêng, không cho “đã cập nhật notice” thay cho các bước khác.

## 14. Chính sách quyền truy cập/xóa → DSAR workflow và service adapters

Các quyền của chủ thể dữ liệu cần được chuyển thành **quy trình điều phối đa hệ thống**.

### 14.1. Từ chính sách tới hành vi

| Cam kết chính sách | Kiểm soát cần có | Bằng chứng |
| --- | --- | --- |
| Tiếp nhận yêu cầu quyền | Kênh intake, case ID, owner và mốc thời gian | Ticket timeline và phân loại |
| Không giao cho sai người | Xác minh tương xứng, kiểm tra quyền đại diện, recipient binding | Kết quả xác minh và access test |
| Tìm dữ liệu liên quan | Inventory, adapters, identity mapping có kiểm soát | Nguồn được tra và kết quả |
| Bảo vệ quyền người khác | Redaction, review ngoại lệ khi áp dụng | Review record và test bản xuất |
| Phản hồi an toàn | Cổng xác thực, link giới hạn, backend authorization | Delivery audit tối thiểu |
| Xóa/giới hạn xử lý khi có nghĩa vụ | Retention/rights orchestrator, downstream actions | Job outcome và xác minh |
| Hỗ trợ quyền qua processor | Contract, request API, kênh an toàn | Phản hồi và bằng chứng từ vendor |

### 14.2. Một workflow tham khảo

~~~mermaid
flowchart TD
    A[DSAR intake] --> B[Identity & authority verification]
    B --> C[Scope/legal decision]
    C --> D[Data discovery và adapters]
    D --> E[Review nội dung/quyền người khác]
    E --> F[Package hoặc action theo quyền]
    F --> G[Independent check nếu rủi ro yêu cầu]
    G --> H[Secure delivery / execution]
    H --> I[Evidence và cleanup]
~~~

### 14.3. Không biến việc thực hiện quyền thành công cụ thu thêm dữ liệu

Đòi mọi người gửi hộ chiếu trong khi phiên xác thực hiện tại đủ an toàn là một ví dụ **control không tương xứng**. Xác minh cần dựa trên rủi ro và nghi ngờ hợp lý theo luật; công cụ DSAR không nên lưu bản sao định danh thừa lâu dài.

### 14.4. Đừng đo bằng “ticket closed” duy nhất

Một ticket có trạng thái Closed nhưng job xóa ở vendor thất bại hoặc link trả dữ liệu chưa được cấp đúng người **không chứng minh quyền đã được thực hiện**. Test cần bao phủ **kết quả cuối và các nguồn liên quan**.

## 15. Chính sách retention → lifecycle rules và deletion verification

**Policy requirement:** Không giữ dữ liệu cá nhân lâu hơn mức cần thiết hoặc nghĩa vụ/ngoại lệ hợp lệ; có quy trình xử lý dữ liệu khi hết hạn.

### 15.1. Những thành phần kỹ thuật

1. **Retention register** theo tập dữ liệu/mục đích.
2. **Time trigger**: bắt đầu tính hạn khi nào (tạo, hoàn thành khóa, kết thúc hợp đồng…).
3. **Lifecycle/TTL jobs** cho kho có hỗ trợ.
4. **Downstream deletion propagation** tới cache, queue, export, warehouse và processor khi cần.
5. **Backup and restore policy** để tránh tái kích hoạt dữ liệu phải xóa.
6. **Legal hold/exception checks** cho trường hợp cần giữ theo luật.
7. **Verification and reconciliation** để nhận ra bản ghi quá hạn hoặc tác vụ thất bại.

### 15.2. Retention rule minh họa

~~~yaml
dataset: optional_analytics_events
purpose: approved_analytics
retention:
  trigger: event_received_at
  duration: configured_from_approved_schedule
  deletion_method: delete_or_effectively_anonymize_when_permitted
scope:
  - primary_event_store
  - processing_queue
  - derived_exports_as_applicable
  - processor_copies_as_applicable
exceptions:
  - documented_legal_hold_if_applicable
evidence:
  - policy_version
  - deletion_job_results
  - overdue_record_check
  - vendor_confirmation_when_required
~~~

Giá trị **configured_from_approved_schedule** không phải thời hạn thực, mà buộc người chịu trách nhiệm nhập một lịch **đã phê duyệt**. Không tự đặt chung “30 ngày” hay “5 năm” cho mọi tập dữ liệu.

### 15.3. Tách chủ thể phê duyệt và thực thi

Người có thẩm quyền đặt/duyệt retention policy; job thực thi theo phạm vi được khóa; người/kiểm soát khác xác minh kết quả. Không nhất thiết phải xin chữ ký thủ công mỗi đêm cho một job đã được duyệt.

### 15.4. Restore là điểm thử bị bỏ quên

Nếu backup khôi phục dữ liệu đã xóa, control cần có cơ chế reconciliation theo trạng thái mới nhất hoặc quy trình phù hợp, không coi “purge job trả success” là đủ.

## 16. Chính sách hạn chế truy cập → IAM, ABAC, SoD và JIT

**Policy requirement:** Dữ liệu chỉ được xem/sử dụng bởi người và hệ thống có thẩm quyền, trong phạm vi cần thiết.

### 16.1. Dịch sang công nghệ

- **RBAC:** role theo nhiệm vụ (support, educator, data operator).
- **ABAC:** ràng buộc theo tenant, mục đích, loại dữ liệu, thời gian, owner.
- **Least privilege:** không cấp quyền admin toàn kho cho người chỉ cần trạng thái một case.
- **JIT access:** quyền nhạy cảm có hạn khi cần.
- **Separation of Duties:** người đề nghị cấp quyền không tự phê duyệt truy cập nhạy cảm của chính mình.
- **Audit và access review:** phát hiện vai trò lỗi thời hoặc truy cập sai.

### 16.2. Ví dụ điều kiện cho phép

~~~text
allow_read(requester, record, purpose) only when:
    requester.is_authenticated
    requester.has_authorized_role_for(purpose)
    requester.tenant_scope_contains(record.tenant)
    requester.subject_scope_contains(record.subject)
    purpose in record.approved_purposes
    access_not_expired
    no_applicable_restriction_or_hold_blocks_action
~~~

Điều kiện là **mô tả**, không phải policy hoàn chỉnh. Những hoạt động như phục vụ quyền truy cập, điều tra bảo mật hoặc nghĩa vụ pháp lý có thể có đường xử lý riêng, được thiết kế và giám sát.

### 16.3. Test ranh giới

A có role school_admin của trường X thử xem hồ sơ trường Y: backend phải từ chối dù ID biết trước. Một operator muốn export dữ liệu sức khỏe nhưng chỉ có quyền xem trạng thái DSAR: phải bị chặn. Kiểm tra ở **backend và data source**, không chỉ ẩn nút trên UI.

## 17. Chính sách log và telemetry → instrumentation an toàn

Một câu “không log dữ liệu nhạy cảm” cần chuyển thành **log contract, kiểm soát tại nguồn, lint/test và giám sát**.

### 17.1. Trường nên tránh ghi mặc định

- Mật khẩu, OTP, access token, cookie phiên và secret.
- Full Authorization header.
- Raw request/response chứa nội dung biểu mẫu.
- Full URL với query nhạy cảm.
- Email và số điện thoại trong metric labels khi không cần.
- Nội dung trò chuyện, bài nộp hoặc ghi chú sức khỏe ngoài mục đích log.
- Trace baggage mang định danh dùng xuyên dịch vụ không cần thiết.

### 17.2. Log mẫu giới hạn

~~~json
{
  "service": "learning-api",
  "route_template": "/lessons/{id}/progress",
  "error_code": "PROGRESS_WRITE_FAILED",
  "status": 500,
  "request_ref": "request-example-123",
  "deployment": "v3"
}
~~~

Vẫn cần xem request_ref có thể liên kết tới người dùng không và retention phù hợp. Không kết luận “không có email” nghĩa là log vô danh.

### 17.3. Control evidence

- Schema logging tiêu chuẩn và kết quả lint.
- Test dùng payload giả chứa trường nhạy cảm.
- Kiểm tra network/log thực từ một bản release.
- Retention và access của log store.
- Alert khi phát hiện key/field bị cấm.
- Bằng chứng xử lý khi phát hiện leak.

### 17.4. Không tắt log an toàn vô điều kiện

Có thể phải lưu sự kiện xác thực hoặc thay đổi quyền cho mục đích bảo mật/nghĩa vụ. Thay vì “không log gì”, chính sách tốt đặt **mục đích, trường cần, quyền và thời gian lưu riêng**.

## 18. Chính sách bên nhận/nhà cung cấp → vendor controls và data contracts

Tổ chức không thể chỉ tuyên bố “bên xử lý tuân thủ” mà bỏ qua dữ liệu thực được gửi.

### 18.1. Mapping trách nhiệm

| Nghĩa vụ/cam kết | Kiểm soát kỹ thuật | Kiểm soát tổ chức |
| --- | --- | --- |
| Chỉ chia sẻ cho bên đã duyệt | Destination allowlist/API gateway, credential scope | Danh sách vendor và phê duyệt |
| Chỉ gửi dữ liệu cần thiết | Contract field allowlist, payload test | Necessity review |
| Không dùng mục đích thứ cấp ngoài phạm vi | Purpose gate, hạn chế API/dataset | DPA/điều khoản và đánh giá vai trò |
| Bảo mật khi truyền/nhận | TLS, quyền đối tác, xác thực endpoint | Quy trình xác minh recipient |
| Hỗ trợ quyền chủ thể | Export/delete adapters, request interface | SLA và cách phối hợp DSAR |
| Có lifecycle ở vendor | Deletion requests và reconciliation | Retention obligations, xác nhận phù hợp |
| Thay subprocessor đúng điều kiện | Chỉ kết nối đích được duyệt | Change notification và review |

### 18.2. Không nhầm processor với controller độc lập

Một nhà cung cấp có thể xử lý thay mặt hoặc quyết định mục đích riêng tùy hoạt động. Chính sách và hợp đồng cần xác định vai trò thực tế, không gán mọi đối tác vào cùng một nhóm rồi để hệ thống tự động chia sẻ như nhau.

### 18.3. Thử payload thực

Dùng dữ liệu giả lập để kiểm tra SDK/API đang truyền trường nào, địa chỉ đích, thời điểm khởi tạo và hành vi khi người dùng thay lựa chọn. **Hợp đồng đúng không thay kiểm thử luồng gửi**.

## 19. Chính sách AI/profiling → feature, output và decision gates

Một tổ chức có thể cam kết **không dùng dữ liệu suy luận để quyết định bất lợi ngoài mục đích đã được đánh giá**. Để thực thi:

- **Feature store:** chỉ nguồn và trường được phê duyệt.
- **Training/inference:** phân biệt mục đích, dữ liệu và điều kiện.
- **Model registry:** phiên bản, owner, đánh giá rủi ro, giới hạn dùng.
- **Output contract:** nhãn/điểm và độ tin cậy với hạn sử dụng phù hợp.
- **Decision API:** chỉ hệ thống có mục đích hợp lệ được đọc điểm.
- **Human oversight:** review có thẩm quyền khi cần, không chỉ nút “Approve”.
- **Audit:** theo dõi việc dùng điểm cho hành động nào.
- **Rights:** nhận diện dữ liệu suy diễn, khiếu nại/sửa khi luật áp dụng.
- **Retention:** không giữ nhãn “nguy cơ cao” vĩnh viễn.

### 19.1. Ví dụ quyền truy cập vào điểm suy diễn

Một điểm “cần hỗ trợ thêm” được phép hiển thị cho nhóm học vụ để **mời hỗ trợ tự nguyện** không tự được dùng bởi bộ phận xét học bổng để **loại ứng viên**. API hoặc data warehouse phải có **purpose restriction**, không dựa duy nhất vào một câu chính sách.

### 19.2. Kiểm soát không chỉ là fairness metric

Chênh lệch kết quả, proxy, dữ liệu thiếu, sai nhãn và cách dùng dự đoán đều cần xem xét. Một mô hình có accuracy cao vẫn có thể thu dữ liệu không cần hoặc được dùng ngoài mục đích. PIA/DPIA có thể cần đánh giá rủi ro **tổn hại thực tế tới con người**, không chỉ benchmark mô hình.

## 20. Chính sách bảo vệ dữ liệu trẻ em và dữ liệu đặc biệt

Khi xử lý dữ liệu trẻ em, hỗ trợ tiếp cận hoặc các loại nhạy cảm, tổ chức có thể cần kiểm soát tăng cường theo bối cảnh và luật áp dụng.

### 20.1. Mapping theo rủi ro

- **Data classification:** đánh dấu đúng nhóm, không tự biến mọi hành vi thành nhãn sức khỏe.
- **Collection gate:** chỉ thu khi mục đích, điều kiện và độ cần thiết được phê duyệt.
- **Role restriction:** giới hạn giáo viên, support, vendor và đội phân tích theo nhiệm vụ.
- **Consent/authority:** xem độ tuổi và thẩm quyền đại diện trong những trường hợp cần.
- **Disclosure control:** che dữ liệu người khác, dùng kênh giao an toàn.
- **AI restriction:** không suy diễn đặc điểm nhạy cảm khi không có nhu cầu/điều kiện.
- **Retention:** lịch lưu và quyền riêng cho dữ liệu nhạy cảm.
- **Incident priority:** đánh giá hậu quả nghiêm trọng khi tiết lộ nhầm.

### 20.2. Không dùng phân loại để tự mở quyền

Một tài liệu gắn nhãn “confidential” không đủ nếu thư mục vẫn chia sẻ công khai. Phải map nhãn phân loại thành **ACL, encryption, export control, access review và alert**. Ngược lại, gắn nhãn quá rộng có thể làm khó thực hiện quyền của người có dữ liệu; cần tiêu chí có thể kiểm tra.

## 21. Policy-as-code: lợi ích, giới hạn và kiến trúc

**Policy-as-code** nghĩa là biểu diễn một số quy tắc có thể máy thực thi dưới dạng code/cấu hình có version, review, test và deployment. Nó phù hợp nhất với **điều kiện rõ và kiểm tra được**: role, tenant, field, destination, trạng thái phê duyệt, TTL và quy tắc release.

~~~mermaid
flowchart TD
    A[Policy và quyết định được duyệt] --> B[Control specification]
    B --> C[Policy/config repository]
    C --> D[Lint, unit, integration tests]
    D --> E[Review và release gate]
    E --> F[Runtime policy engine / validators]
    F --> G[Metrics, audit và exceptions]
    G --> H[Control owner / privacy review]
    H --> B
~~~

### 21.1. Quy tắc có thể chuyển thành code

- Người yêu cầu không tự phê duyệt export nhạy cảm của chính mình.
- API chỉ nhận các trường của contract hiện hành.
- Một tenant không xem dữ liệu tenant khác.
- Endpoint xử lý tùy chọn không chạy khi purpose gate chặn.
- Job purge chỉ dùng chính sách retention đã duyệt.
- Link DSAR hết hạn và kiểm tra quyền tại thời điểm tải.
- Pipeline deploy không cho thêm analytics destination ngoài danh sách.

### 21.2. Quy tắc không thể chỉ dùng code để kết luận

- Cơ sở pháp lý xử lý đã thực sự phù hợp chưa?
- Sự đồng ý có tự nguyện, cụ thể, được thông tin đầy đủ không?
- Một ngoại lệ xóa có hợp lệ trong vụ việc hay không?
- Một hành động dùng AI có tạo bất lợi trái luật hoặc không tương xứng?
- Có nên chấp nhận rủi ro còn lại sau DPIA?
- Một thông báo có đủ dễ hiểu với nhóm người dùng cụ thể không?

Code có thể **bắt buộc có kết quả review hợp lệ và version**, nhưng không tự tạo chất lượng cho đánh giá chuyên môn.

## 22. Ví dụ policy rules và enforcement tại backend

### 22.1. Pseudocode áp dụng cho một thao tác xuất dữ liệu

~~~text
function authorizeDataExport(actor, request, approval):
    require actor.authenticated
    require request.subject_verified
    require request.scope_bounded
    require actor.allowed_to_execute(request.action)

    if request.risk_tier.requires_independent_approval:
        require approval.status == APPROVED
        require approval.approver_person != request.requester_person

    require approval.version == request.immutable_version
    require approval.not_expired
    require approval.scope == request.scope
    require approval.recipient == request.recipient
    require actor.tenant_scope.contains(request.tenant)

    return short_lived_execution_authorization(request)
~~~

### 22.2. Kiểm tra lại lúc dùng

Một token đã được phát để tải bản sao có thể vẫn nguy hiểm nếu **người nhận bị thay đổi, đại diện hết quyền hoặc package bị ghi đè**. Cần kiểm tra quyền ở endpoint download, không chỉ khi tạo gói.

### 22.3. Ràng buộc policy version

Quy tắc v3 cho phép gửi dữ liệu thống kê đã được xem xét; v4 mở thêm trường định danh. Không được dùng approval cho v3 để chạy job theo v4. **Approval và artifact phải gắn version/scope**, tránh kiểm soát hình thức.

### 22.4. Không cho sửa policy để né kiểm soát

Người bị chặn tự approve một export không nên có quyền tự đặt **requires_approval=false** rồi thực hiện. Quản trị quyền sửa policy, CI và audit cũng cần SoD hoặc cơ chế bù trừ phù hợp.

## 23. CI/CD: đưa chính sách vào luồng phát hành sản phẩm

Một kiểm soát privacy tốt phải có mặt **trước khi dữ liệu được thu thêm**, không chỉ khi audit cuối năm.

### 23.1. Những cổng kiểm tra hữu ích

| Giai đoạn | Kiểm tra | Dấu vết |
| --- | --- | --- |
| Product proposal | Mục đích, data need, căn cứ và owner | Feature/data-need card |
| Architecture | Data flow, bên nhận, retention, quyền | Sơ đồ và risk review |
| Pull request | Schema/event/IAM rules có thay không? | Diff và reviewer |
| CI | Contract tests, secret/PII tests, authorization tests | Test report |
| Privacy review | Có trigger đánh giá chuyên môn không? | Kết luận và điều kiện |
| Release | Artifact và policy version có khớp approval? | Build/release reference |
| Runtime | Payload và mục đích có đúng? | Telemetry tối thiểu, drift alerts |
| Periodic review | Control còn hiệu quả không? | Assessment, issue tracker |

### 23.2. Ví dụ test pipeline

~~~text
pipeline:
  1. validate_data_contracts()
  2. reject_new_fields_without_approved_purpose()
  3. run_cross_tenant_authorization_tests()
  4. test_optional_tracking_disabled_state()
  5. inspect_synthetic_payloads_for_forbidden_fields()
  6. verify_retention_policy_is_registered()
  7. check_vendor_destinations_against_allowlist()
  8. require_risk_review_for_sensitive_changes()
  9. bind_release_to_approved_artifact_version()
~~~

Đây là **mô tả luồng kiểm thử**, không phải lệnh xây dựng cụ thể cho một nền tảng CI. Mọi test phải có owner, điều kiện fail và hướng xử lý.

### 23.3. Tránh cổng giả

Một checkbox “privacy reviewed” có thể bị tích tự động cho mọi pull request. Nên có **trigger theo thay đổi thực**: field nhạy cảm, endpoint export, SDK mới, vùng xử lý mới, AI feature, retention khác, trạng thái consent hoặc bên nhận mới. Kèm review đúng chuyên môn theo rủi ro.

## 24. Kiểm thử chức năng khác kiểm thử hiệu lực kiểm soát

Một tính năng có thể hoạt động đúng cho người dùng nhưng kiểm soát privacy thất bại.

### 24.1. Ví dụ

Test chức năng: Người dùng hoàn thành bài và checkpoint được lưu thành công.

Test privacy: Khi gửi thêm trường sức khỏe giả lập, API/SDK không thu, lưu hoặc forward; log cũng không chứa giá trị đó.

Test quyền: Người A đổi user_id thành B trong request, backend từ chối.

Test retention: Bản ghi đã hết hạn được xử lý tại kho chính và những bản sao áp dụng theo policy.

Test thay consent: Event tùy chọn không được gửi khi trạng thái không phù hợp và job offline không tự phát lại sai.

### 24.2. Ma trận kiểm thử đa tầng

| Kiểm thử | Phạm vi | Tìm lỗi gì? |
| --- | --- | --- |
| Unit | Một hàm/validator/policy | Lỗi điều kiện cụ thể |
| Integration | Hai hoặc nhiều dịch vụ | Bỏ qua rule khi chuyển dữ liệu |
| End-to-end | Hành vi từ UI đến backend/vendor | SDK hoặc workflow sai dù unit pass |
| Negative/abuse | ID sai, token cũ, payload thêm trường | Enforcement fail-open |
| Configuration | IAM, storage, SDK, retention | Cấu hình mở ngoài dự kiến |
| Runtime observation | Luồng dữ liệu thật với dữ liệu thử | Khác biệt giữa thiết kế và thực tế |
| Recovery/restore | Backup, job retry, event replay | Dữ liệu/đặc quyền cũ sống lại |
| Rights exercise | DSAR thử nghiệm | Không tìm/xóa/chặn đúng nguồn |
| Human process | Approval, review, incident drill | Người phụ trách không làm đúng vai trò |
| Periodic audit | Chứng cứ và hiệu quả theo thời gian | Control lỗi thời, bypass hoặc drift |

### 24.3. Test cần dữ liệu tổng hợp

Tạo tài khoản, tenant, hồ sơ nhạy cảm và vendor endpoint **giả lập** để thử boundary. Không đưa hồ sơ thật của người học vào QA chỉ để chứng minh công cụ phát hiện PII.

## 25. Giám sát liên tục: chính sách không chỉ đạt vào ngày release

Sau phát hành, control có thể bị ảnh hưởng bởi:

- SDK tự thêm event hoặc bật auto-track khi cập nhật.
- Data engineer nối dữ liệu cho báo cáo mới.
- IAM role được cấp tạm nhưng không thu hồi.
- Log parser đổi và ghi raw payload.
- Vendor thêm subprocessor hoặc thay vùng xử lý.
- Queue retry gửi dữ liệu đã bị ngừng.
- Retention job lỗi, dead-letter tích lũy.
- Mô hình AI dùng feature mới hoặc được dùng cho quyết định khác.
- Backup restore khôi phục dữ liệu đã xóa.

### 25.1. Thiết kế continuous control monitoring

Một bộ giám sát có thể theo dõi:

~~~text
Control ID -> Expected state -> Actual observed state
                         -> Difference
                         -> Severity
                         -> Alert / issue
                         -> Assigned owner
                         -> Remediation evidence
                         -> Re-test and closure
~~~

**Không giám sát bằng cách sao chép mọi payload cá nhân vào kho kiểm toán.** Ưu tiên metadata, kết quả schema, rule ID, số lượng lỗi, bản ghi thử và truy xuất hạn chế khi thật sự cần điều tra.

### 25.2. Kiểm soát phát hiện không thay phòng ngừa

Nếu detector báo “50 event chứa email đã tới vendor”, sự cố đã có thể xảy ra. Cần ưu tiên chặn **tại nguồn hoặc trước bên nhận** trong những hoạt động rủi ro cao; monitoring là lớp phát hiện sai lệch còn lại.

## 26. Bằng chứng: chứng minh hoạt động chứ không chỉ có tài liệu

Một hồ sơ chứng cứ nên cho reviewer thấy **policy đã được áp dụng trên phiên bản/điểm thực thi nào và kết quả thế nào**.

### 26.1. Các nhóm evidence

- **Design evidence:** policy version, data flow, contract, đánh giá rủi ro, approval.
- **Implementation evidence:** code review, cấu hình IAM, SDK, retention job, API policy, vendor settings.
- **Operation evidence:** báo cáo job chạy, trạng thái rule, audit event, mẫu kết quả phù hợp.
- **Test evidence:** unit/integration/E2E, network test, abuse tests, restore drill.
- **Exception evidence:** phiếu ngoại lệ, giới hạn, hạn, quyết định và kiểm tra bù trừ.
- **Remediation evidence:** issue, bản sửa, re-test và đóng lỗ hổng.

### 26.2. Bằng chứng phải có ngữ cảnh

Một ảnh chụp dashboard với dòng “0 failed requests” không chứng minh control đang bao phủ tất cả nguồn. Cần biết **khoảng thời gian, phiên bản, tài nguyên, loại request, mức bao phủ và những giới hạn đo lường**.

### 26.3. Tránh hồ sơ audit trở thành data lake thứ hai

Bằng chứng thường chỉ cần **ID case, tên rule, phiên bản, thời điểm, outcome và owner**. Không giữ raw dữ liệu cá nhân hoặc token vô thời hạn chỉ để chứng minh đã kiểm tra.

### 26.4. Chứng cứ không bất biến tuyệt đối chỉ nhờ quyền admin

Người vừa chạy export vừa được sửa/xóa audit có thể làm giảm giá trị bằng chứng. Phải xem **SoD, quyền tách biệt, cơ chế phát hiện thay đổi và retention** của hệ thống evidence.

## 27. RACI và trách nhiệm giữa policy owner, control owner, operator và auditor

Không nên ghi mọi control là trách nhiệm chung của “Privacy team”; việc enforcement thường nằm trong các đội kỹ thuật.

| Hoạt động | Business/data owner | Privacy/legal/DPO phù hợp | Security/IAM | Engineering | Compliance/audit |
| --- | --- | --- | --- | --- | --- |
| Xác định mục đích và nhu cầu | **A/R** | C | C | C | I |
| Đánh giá nghĩa vụ pháp lý | A cho quyết định nghiệp vụ | **R/C** theo vai trò | C | I | I |
| Ban hành policy nội bộ | A theo phân quyền quản trị | **R/C** | C | C | I |
| Đặc tả control kỹ thuật | A cho phạm vi dữ liệu | C | R/C | **R** | I |
| Triển khai API/schema/SDK | I/C | C nếu có trigger | C | **A/R** theo phân công | I |
| Phê duyệt chia sẻ vendor | **A/R** | C | C | C | I |
| Vận hành job retention | A đối với lịch áp dụng | C | C | **R** | I |
| Kiểm chứng hiệu lực control | C | C | R/C | R/C | **A/R** hoặc chức năng review độc lập phù hợp |
| Chấp nhận rủi ro còn lại | **A** trong thẩm quyền | C | C | C | I |
| Theo dõi ngoại lệ | A theo risk/control owner | C | C | R/C | I |

**R – Responsible**, **A – Accountable**, **C – Consulted**, **I – Informed**. Bảng là ví dụ; mỗi tổ chức cần ánh xạ cơ cấu riêng. Vai trò DPO theo luật không mặc nhiên là người phê duyệt mọi sản phẩm và không được rơi vào xung đột với chức năng giám sát độc lập.

### 27.1. Hai loại ownership quan trọng

- **Policy owner:** chịu trách nhiệm văn bản yêu cầu, phiên bản, hiệu lực và quy trình xem lại.
- **Control owner:** chịu trách nhiệm hiệu quả của một kiểm soát ở hệ thống thực, dù operator kỹ thuật khác trực tiếp triển khai.

Khi policy thay đổi, phải có **thông báo nhiệm vụ tới control owner**; khi control không thể thực hiện, owner phải báo khoảng trống và rủi ro lên người có thẩm quyền.

## 28. Quản lý ngoại lệ: khác với tắt kiểm soát vĩnh viễn

Đôi khi một hệ thống legacy không hỗ trợ TTL trực tiếp, hoặc một thao tác khẩn cấp cần quyền cao hơn bình thường. **Exception management** không đồng nghĩa “có thể bỏ qua mọi chính sách”.

### 28.1. Một ngoại lệ hợp lệ cần xác định

1. Yêu cầu/Control ID nào bị ảnh hưởng.
2. Lý do không thể áp dụng chuẩn.
3. Phạm vi dataset, mục đích, tenant, bên nhận, thời gian.
4. Tổn hại/rủi ro còn lại.
5. Biện pháp bù trừ.
6. Người có thẩm quyền quyết định theo quy trình.
7. Ngày hết hạn và trigger đánh giá lại.
8. Owner thực hiện kế hoạch khắc phục.
9. Giám sát trong thời gian ngoại lệ.
10. Bằng chứng đóng ngoại lệ và re-test.

### 28.2. Ví dụ hệ thống chưa xóa theo từng user

Nếu một vendor chỉ hỗ trợ xóa theo lô, tổ chức cần đánh giá nghĩa vụ và tính khả thi, sử dụng quy trình hỗ trợ phù hợp, hạn chế quyền, theo dõi hàng chờ, tránh truy cập không được phép và lên kế hoạch nâng cấp. Không tự tuyên bố **mọi yêu cầu xóa có thể chờ vô hạn** vì hệ thống legacy.

### 28.3. Không phê duyệt điều trái luật

Một cấp quản lý có thể chấp nhận rủi ro trong phạm vi được phép, nhưng không thể dùng phiếu ngoại lệ để hợp thức hóa hoạt động bị cấm hoặc bỏ nghĩa vụ pháp lý bắt buộc. Khi không thể đáp ứng, phải **thay thiết kế, tạm dừng hoặc xử lý theo cơ chế pháp lý phù hợp**.

## 29. Break-glass và phê duyệt theo rủi ro

Trong sự cố nghiêm trọng có thể cần thu hồi quyền hoặc dừng rò rỉ ngay. Nếu mọi thao tác đều chờ nhiều chữ ký, hậu quả có thể nặng hơn.

### 29.1. Mô hình thực tế

- Định nghĩa rõ tình huống khẩn cấp.
- Xác thực người được phép dùng break-glass.
- Cấp quyền **JIT** theo phạm vi và hạn.
- Ghi lý do/case reference.
- Cảnh báo cho người giám sát độc lập.
- Ghi audit mà executor không được tự xóa.
- Thu hồi tự động và review sau sự kiện.
- Đánh giá nghĩa vụ thông báo và khắc phục nếu đã xảy ra sự cố.

### 29.2. Không biến cấp cứu thành đường vòng

“Đối tác cần file trong 10 phút” không tự động tạo tình huống khẩn cấp hợp lệ. Quy trình phải có **ngưỡng được định nghĩa và người giám sát**, tránh dùng break-glass để vượt purpose gate hoặc chia sẻ dữ liệu không cần.

### 29.3. Kiểm soát theo mức rủi ro

Một người dùng tải dữ liệu hồ sơ thông thường của chính mình qua cổng đã xác thực có thể được tự phục vụ. Xuất hàng loạt hồ sơ nhạy cảm cho đối tác mới cần review, thẩm quyền phê duyệt, test và bằng chứng cao hơn. **Ít thủ tục cho giao dịch an toàn không có nghĩa bỏ accountability.**

## 30. Sổ khoảng trống chính sách–kiểm soát (control gap register)

Khi rà soát, có thể phát hiện:

- Chính sách tồn tại nhưng **không có control**.
- Control được thiết kế nhưng **chưa triển khai**.
- Đã triển khai nhưng **không có test**.
- Có test nhưng **không chạy trong release/runtime**.
- Control chỉ bao phủ một hệ thống, còn **SDK/vendor/backup** ngoài phạm vi.
- Bằng chứng cũ hoặc không rõ phiên bản.
- Có người sở hữu policy nhưng không có người vận hành kiểm soát.
- Tình trạng ngoại lệ đã hết hạn nhưng chưa được xử lý.
- Chính sách đã đổi nhưng hệ thống tiếp tục dùng phiên bản cũ.

### 30.1. Mẫu gap register

| Gap ID | Yêu cầu | Thiếu ở đâu | Tổn hại | Owner | Ưu tiên | Cách đóng |
| --- | --- | --- | --- | --- | --- | --- |
| GAP-01 | Dừng optional analytics khi rút | SDK offline queue | Tiếp tục xử lý ngoài trạng thái phù hợp | Mobile owner | Theo risk review | Gate queue và test offline |
| GAP-02 | Xóa theo retention | Kho dead-letter | Bản ghi tồn tại quá hạn | Platform owner | Theo risk review | TTL/purge và kiểm chứng |
| GAP-03 | Giới hạn bên nhận | Vendor analytics mới | Truyền trường không được duyệt | Vendor/data owner | Theo risk review | Payload allowlist, contract |
| GAP-04 | Ngăn gửi sai DSAR | Download endpoint | Link không re-check subject | Identity owner | Theo risk review | Backend auth và test |
| GAP-05 | Minh bạch về AI | Tính năng profiling | Notice chưa mô tả mục đích | Product/privacy owner | Theo risk review | Review mục đích/notice và release |
| GAP-06 | Không log PII | APM trace baggage | Email nằm trong span | SRE owner | Theo risk review | Redaction tại nguồn và validation |

Đừng chỉ đếm số gap. Một gap **gây lộ dữ liệu hàng loạt** có thể đáng ưu tiên hơn nhiều thiếu sót tài liệu ít rủi ro.

## 31. Các chỉ số đo hiệu quả và giới hạn của chúng

| Chỉ số | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| Tỷ lệ policy requirements có control mapped | Có yêu cầu nào chưa có đầu ra kỹ thuật? | Map trên giấy chưa chứng minh hoạt động |
| Tỷ lệ control có owner | Khả năng chịu trách nhiệm | Owner danh nghĩa có thể không có quyền sửa |
| Tỷ lệ control có test hiệu lực | Khả năng kiểm chứng | Test pass nhưng không bao phủ runtime |
| Tỷ lệ test pass theo mức rủi ro | Tình trạng hiện tại | Không gộp rủi ro cao và thấp làm một số đẹp |
| Số event ngoài data contract | Phát hiện data creep | Đừng log nội dung nhạy cảm trong cảnh báo |
| Số quyền vượt tenant/subject bị chặn | Hiệu quả authorization | Có thể là tấn công hoặc lỗi ứng dụng |
| Tỷ lệ data quá retention | Hiệu quả lifecycle | Cần xem cả bản sao, vendor |
| Tỷ lệ DSAR đúng hạn và đúng phạm vi | Quyền người dùng có được đáp ứng? | Chỉ đóng ticket không đủ |
| Số ngoại lệ hết hạn | Điểm yếu governance | Phải xem mức nghiêm trọng |
| Tỷ lệ vendor hoàn thành hỗ trợ quyền | Chất lượng bên xử lý | Chứng cứ phải kiểm tra |
| Số policy drift incidents | Sự lệch giữa thiết kế và vận hành | Cần phân tích nguồn gốc |
| Thời gian từ phát hiện tới khắc phục | Khả năng ứng phó | Không tối ưu bằng che dấu sự cố |
| Mức ảnh hưởng thực tế tới người dùng | Hiệu quả bảo vệ quyền | Không thể thay bằng số lỗi kỹ thuật |

### 31.1. Một mô hình coverage minh họa

~~~text
Coverage có trọng số =
  tổng trọng số các yêu cầu được kiểm chứng đạt
  / tổng trọng số các yêu cầu thuộc phạm vi đánh giá
~~~

Điểm số chỉ dùng để **ưu tiên và theo dõi nội bộ**. Các trọng số phải minh bạch, theo tác động và không làm mất những yêu cầu **bắt buộc theo luật**. Không thể “bù” một kiểm soát pháp lý thiếu bằng nhiều control kỹ thuật không liên quan.

### 31.2. Đo hiệu lực chứ không chỉ sự tồn tại

Một control tồn tại trong catalog nhưng chưa chạy thử hoặc đang bị tắt không nên được tính là **fully effective**. Có thể phân biệt: *designed, implemented, tested, operating, effective, exception/failed*.

## 32. Quy trình quản lý thay đổi chính sách

Chính sách có thể đổi do luật, mục đích, công nghệ, rủi ro mới hoặc cam kết với người dùng. Mọi thay đổi phải tạo **impact analysis**.

### 32.1. Luồng đổi policy

~~~mermaid
flowchart TD
    A[Trigger: luật/rủi ro/tính năng] --> B[Policy owner đề xuất sửa]
    B --> C[Legal/privacy và stakeholders đánh giá]
    C --> D[Phê duyệt phiên bản mới]
    D --> E[Truy vết control bị ảnh hưởng]
    E --> F[Tạo change tickets cho system owners]
    F --> G[Triển khai và kiểm thử]
    G --> H[Đồng bộ notice, SOP và training]
    H --> I[Giám sát sau phát hành]
    I --> J[Đóng thay đổi khi có evidence]
~~~

### 32.2. Trường thay đổi cần xét

- Chính sách có hiệu lực từ khi nào?
- Áp dụng cho dữ liệu cũ hay chỉ hoạt động mới trong phạm vi luật?
- Hệ thống nào chưa thể đáp ứng ngay?
- Có cần thông báo hoặc lấy lựa chọn khác với người dùng?
- Vendor và subprocessor phải đổi gì?
- Có quyền, retention hay backup bị ảnh hưởng?
- Cần migration hoặc tắt một tính năng cho tới khi đáp ứng?
- Có ngoại lệ tạm thời nào được phép và ai phê duyệt?

### 32.3. Version và rollback

Rollback code không mặc nhiên hoàn tác hoạt động xử lý đã xảy ra. Nếu một release mới đã gửi dữ liệu đến vendor ngoài phạm vi, quay lại bản cũ **không thu hồi được bản sao đã gửi**; phải điều tra, xử lý bên nhận và nghĩa vụ liên quan.

## 33. Case study: từ chính sách đến hệ thống ở nền tảng học tập

### 33.1. Bối cảnh

Nền tảng giả định **EduGuard** phục vụ nhiều trường, có:

- Tài khoản và tiến độ học.
- Biểu mẫu yêu cầu hỗ trợ tiếp cận.
- SDK analytics, hệ thống email và CRM.
- Kho dữ liệu phân tích.
- Mô hình đề xuất bài học.
- Cổng yêu cầu quyền của chủ thể.
- Hệ thống log, backup và các processor.

Ban lãnh đạo ban hành bốn điều khoản:

**P1.** Chỉ thu dữ liệu cần cho mục đích.

**P2.** Hoạt động analytics tùy chọn phải tôn trọng trạng thái lựa chọn và quyền rút lại.

**P3.** Dữ liệu được cung cấp đúng người có thẩm quyền, không lộ dữ liệu học viên khác.

**P4.** Dữ liệu hết thời hạn phải được xử lý theo lịch và các ngoại lệ hợp lệ.

Đội phát triển đánh dấu “Compliant” vì đã đăng privacy notice và mã hóa database, nhưng chưa có bản đồ control.

### 33.2. Ma trận policy–control cho EduGuard

| Policy | Kiểm soát phòng ngừa | Phát hiện/kiểm thử | Owner |
| --- | --- | --- | --- |
| P1 – Tối thiểu hóa | Form progressive collection, API/event allowlist | CI schema test, network payload inspection | Product/data + engineering |
| P2 – Lựa chọn | Consent/purpose gate, SDK init và queue guard | Test khi chưa đồng ý/rút, monitor event sai | Privacy + mobile/data |
| P3 – Đúng người | Identity/tenant/recipient binding, backend auth | Cross-user, cross-tenant và download tests | Identity/security + DSAR ops |
| P4 – Retention | Policy register, TTL, purge, vendor workflow | Overdue scan, deletion reconciliation, restore test | Data/platform + vendor owner |

### 33.3. Phát hiện vấn đề thứ nhất: analytics SDK

Network test cho thấy SDK được khởi tạo ngay khi mở ứng dụng, trước khi người dùng đưa ra lựa chọn cần thiết cho mục đích đã đánh giá. Một số event có **email trong query string**.

**Control gap:** Chính sách P1/P2 không được thực thi tại nguồn và bên nhận. Cần xem căn cứ/điều kiện, ngừng luồng không phù hợp, thay cấu hình, kiểm thử, đánh giá dữ liệu đã gửi và khả năng có nghĩa vụ khắc phục khác.

**Bằng chứng đóng:** Test dùng tài khoản giả lập ở các trạng thái lựa chọn, kiểm tra điểm gửi thực và kết quả chặn; không chỉ thay văn bản thông báo.

### 33.4. Phát hiện vấn đề thứ hai: cổng DSAR

Cổng xuất file kiểm tra người dùng khi tạo package nhưng URL tải có thể được người khác sử dụng nếu biết link. Hơn nữa, export job không ràng buộc tenant khi truy vấn kho hỗ trợ.

**Control gap:** P3 chưa được áp dụng cuối luồng. Cần authorization tại download, package–subject–tenant binding, redaction và test sai ID/sai tenant.

**Bằng chứng đóng:** Test A không thể tải gói của B dù biết URL; request khác tenant bị từ chối; gói có dữ liệu người khác được review.

### 33.5. Phát hiện vấn đề thứ ba: deletion job

Database chính có TTL, nhưng dead-letter queue và bản export tạm không có lịch xóa; vendor email có bản sao chưa được đưa vào quy trình quyền.

**Control gap:** P4 chỉ bao phủ một phần vòng đời. Cần inventory, retention register theo nguồn, chính sách queue/export, vendor request và restore/reconciliation.

**Bằng chứng đóng:** Test với dữ liệu giả lập đã hết hạn, xác minh các nơi thuộc phạm vi, kết quả vendor theo nghĩa vụ và báo cáo lỗi.

### 33.6. Kết luận case

EduGuard không cần thêm câu “chúng tôi rất coi trọng privacy”. Cần **control owner, enforcement points, kiểm thử, cảnh báo, quy trình ngoại lệ và evidence**. Các biện pháp phải đi **ngang nhiều hệ thống**, không dừng ở backend chính.

## 34. Case phụ: lời cam kết xóa mọi dữ liệu nhưng thực tế có ngoại lệ

Một chính sách công khai viết “Mọi dữ liệu sẽ bị xóa ngay khi người dùng đóng tài khoản”. Trong thực tế, tổ chức có một số dữ liệu cần giữ theo nghĩa vụ pháp lý, bản sao backup có lifecycle riêng và email provider chưa hỗ trợ xóa tức thì.

### 34.1. Vấn đề ở đâu?

- **Lời cam kết quá tuyệt đối:** Có thể không phản ánh nghĩa vụ và ngoại lệ hợp lệ.
- **Retention không phân loại:** Các tập có mục đích khác nhau.
- **Không mapping hệ thống:** Bản sao không được quản trị.
- **Thiếu kiểm chứng:** Nút Delete thành công không chứng minh mọi bản đã xử lý.

### 34.2. Hướng xử lý

1. Rà soát chính sách/notice với legal/privacy để diễn đạt **trung thực, đúng luật và thực tế**.
2. Phân loại dữ liệu theo mục đích, nghĩa vụ giữ, ngoại lệ và vòng đời.
3. Gán control tại nguồn, vendor, queue, backup và quyền truy cập.
4. Xây job và reconciliation; xác định những giới hạn kỹ thuật cần khắc phục.
5. Chỉ đánh dấu hoàn thành yêu cầu khi các nghĩa vụ/các bước thuộc phạm vi đã được thực hiện hoặc giải thích đúng điều kiện.
6. Lưu bằng chứng đủ giải trình nhưng không giữ raw export không cần.
7. Có quy trình ứng phó nếu trước đây thông báo sai hoặc dữ liệu được xử lý ngoài phạm vi.

Không nên chỉ sửa câu chữ để né lỗi kỹ thuật, cũng không nên tự xóa dữ liệu đang thuộc nghĩa vụ giữ hợp lệ để “đúng lời hứa” mà trái luật.

## 35. Triển khai theo mức trưởng thành và ưu tiên rủi ro

Một tổ chức không nhất thiết phải xây công cụ policy engine đồ sộ ngay ngày đầu. Có thể đi theo lộ trình phù hợp, miễn các yêu cầu bắt buộc được đáp ứng.

| Mức trưởng thành minh họa | Đặc điểm | Ưu tiên tiếp theo |
| --- | --- | --- |
| **Ad hoc** | Policy nằm trong file, mỗi team xử lý khác nhau | Chọn yêu cầu rủi ro cao, gán owner |
| **Documented** | Có control catalog/RACI nhưng test rời rạc | Gắn control vào system và evidence |
| **Implemented** | Có allowlist, IAM, lifecycle và workflow | Kiểm tra E2E và runtime |
| **Measured** | Có CI gate, metrics, exceptions và gap register | Phân tích drift và hiệu quả theo rủi ro |
| **Adaptive** | Control mapping cập nhật khi thay mục đích/SDK/vendor; cải tiến liên tục | Sàng lọc rủi ro mới và đánh giá độc lập |

Không dùng maturity label thay bằng chứng thực tế. Một tổ chức nhỏ có ít công cụ vẫn có thể bảo vệ tốt nếu mục đích đơn giản, dữ liệu ít, quyền chặt và kiểm thử đúng.

### 35.1. Kế hoạch triển khai ba đợt minh họa

**Đợt 1 – Biết yêu cầu và nơi dữ liệu tồn tại**

- Chọn nhóm rủi ro cao: thu nhạy cảm, chia sẻ, access, DSAR, retention.
- Lập policy register, data inventory và owner.
- Viết requirement/control objective và tìm những lỗ hổng nguy hiểm.
- Dừng ngay các luồng rõ ràng thu/chia sẻ ngoài phạm vi khi có căn cứ cần xử lý.

**Đợt 2 – Chặn tại nguồn**

- Data contract, API allowlists, purpose gate, IAM/tenant.
- Retention rules và vendor interfaces.
- CI tests, review triggers và quyền phê duyệt.
- Kiểm tra privacy notice khớp luồng.

**Đợt 3 – Chứng minh liên tục**

- Runtime monitoring và evidence catalog.
- Test restore, retry, offline, vendor, cross-tenant và quyền.
- Exception register, risk review và audit độc lập phù hợp.
- Theo dõi nghĩa vụ mới và các thay đổi hệ thống.

Đây là **trình tự quản lý công việc**, không cho phép trì hoãn nghĩa vụ đang bắt buộc theo luật trong khi đợi “đợt sau”.

## 36. Checklist khi ánh xạ một điều khoản chính sách thành kiểm soát

### A. Nghĩa vụ và mục đích

- [ ] Yêu cầu có nguồn, phiên bản, phạm vi, hiệu lực và owner.
- [ ] Đã xác định luật/điều kiện, hợp đồng hoặc cam kết liên quan.
- [ ] Mục đích xử lý cụ thể và nhóm chủ thể dữ liệu rõ ràng.
- [ ] Đã xem tính cần thiết, độ nhạy, đối tượng và hậu quả.
- [ ] Không có giả định rằng thông báo hoặc mã hóa tự làm hoạt động hợp lệ.
- [ ] Đã xác định control objective có thể kiểm chứng.

### B. Kiến trúc và enforcement

- [ ] Data flow từ source đến bản sao/processor đã được lập bản đồ.
- [ ] Có enforcement point ở nơi dữ liệu thực sự phát sinh hoặc được dùng.
- [ ] Frontend, backend, SDK, queue, warehouse và vendor đều được xem theo phạm vi.
- [ ] Có strict schema/allowlist cho trường dữ liệu cần giới hạn.
- [ ] IAM, subject/tenant và purpose gate được thực thi ở backend.
- [ ] Có cơ chế retention/deletion bao gồm những bản sao thuộc phạm vi.
- [ ] Có quyền rút/chỉnh/xóa/truy cập khi luật yêu cầu và có thể vận hành.
- [ ] Kiểm soát không làm phát sinh kho dữ liệu kiểm toán thừa.

### C. Kiểm thử và bằng chứng

- [ ] Có test pass/fail rõ và test negative/bypass.
- [ ] Đã kiểm tra luồng thực, không chỉ đọc file cấu hình.
- [ ] Có kiểm thử consent offline, queue retry và quyền khi tải khi liên quan.
- [ ] Có test dữ liệu người thứ ba, cross-tenant và redaction khi phù hợp.
- [ ] Có test backup restore và kết quả retention.
- [ ] Evidence gắn đúng artifact version, khoảng thời gian và scope.
- [ ] Không log raw dữ liệu cá nhân/secret để chứng minh control.

### D. Quản trị và thay đổi

- [ ] Policy owner, control owner và operator được phân vai rõ.
- [ ] RACI và SoD được áp dụng theo rủi ro.
- [ ] Có approval khi thêm field/mục đích/vendor/AI hoặc đổi retention.
- [ ] Có quy trình ngoại lệ có hạn và kiểm soát bù trừ.
- [ ] Có gap register, owner khắc phục và escalation.
- [ ] Có runtime monitoring và periodic review.
- [ ] Có kế hoạch xử lý khi policy đổi nhưng code chưa theo.
- [ ] Có đánh giá PIA/DPIA/việc tham vấn theo điều kiện pháp luật khi liên quan.

## 37. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Có privacy policy là đã bảo vệ được dữ liệu.” | Phải có control thực thi, test và evidence. |
| “Policy-as-code tự bảo đảm xử lý hợp pháp.” | Code thực thi điều kiện rõ; căn cứ, fairness và nghĩa vụ cần đánh giá riêng. |
| “Có mã hóa là đủ cho minimization.” | Mã hóa không biến dữ liệu thừa thành cần thiết. |
| “Có allowlist trong backend nghĩa là SDK đã an toàn.” | SDK có thể gửi trực tiếp tới vendor, cần network tests. |
| “Đã viết retention trong văn bản thì dữ liệu tự hết hạn.” | Cần lifecycle job, backup/vendor và kiểm chứng. |
| “Đã có nút xóa nghĩa là xóa mọi bản sao.” | Queue, archive, export và processor cần xét theo phạm vi. |
| “Một DPA ký xong là có thể chia sẻ mọi trường.” | Hợp đồng phải đi với mục đích, scope và payload limits. |
| “Rủi ro đã chấp nhận nên không cần điều kiện pháp lý.” | Approval nội bộ không làm hoạt động trái luật hợp lệ. |
| “Chỉ cần test thành công cho luồng bình thường.” | Phải test sai scope, trạng thái rút, ID khác, retry, restore. |
| “Bằng chứng test pass năm ngoái đủ cho bản release mới.” | Evidence phải gắn version, scope và tính cập nhật. |
| “Một người vừa đề nghị, duyệt, thực thi và xóa audit là bình thường.” | Phải xem SoD và nguy cơ xung đột theo rủi ro. |
| “Control catalog càng dài càng tốt.” | Coverage và hiệu lực quan trọng hơn số dòng. |
| “Có runtime alert là đủ, không cần phòng ngừa.” | Cảnh báo có thể đến sau khi dữ liệu đã gửi. |
| “Dữ liệu đã hash thì không còn chịu chính sách privacy.” | Hash có thể vẫn cho phép liên kết và nhận dạng. |
| “Notice được cập nhật nghĩa là chức năng mới được phép thu.” | Cần căn cứ, necessity, conditions và controls riêng. |
| “Quyền DSAR chỉ cần xử lý ở tài khoản chính.” | Dữ liệu có thể ở log, warehouse, model, backup và vendor. |
| “Reviewer càng xem nhiều dữ liệu càng phê duyệt tốt.” | Need-to-know và minimization cũng áp dụng với người review. |
| “Mỗi lần xóa theo retention phải được duyệt thủ công.” | Policy có thể được duyệt rồi tự động chạy và kiểm chứng. |
| “Càng nhiều KPI compliance càng chứng minh an toàn.” | Chỉ số phải gắn tổn hại và hiệu lực control thực. |
| “Tắt link là chắc chắn file chưa được tải.” | Có thể đã có bản sao trước khi thu hồi. |
| “Một bản PIA/DPIA áp dụng vĩnh viễn cho mọi phiên bản AI.” | Thay feature, mục đích, bên nhận và tác động cần review. |
| “Một lần mapping là xong.” | Data flow thay đổi theo code, SDK, vendor, quyền và vận hành. |

## 38. Câu hỏi tự kiểm tra

**Câu 1.** Chính sách nói “chỉ thu dữ liệu cần thiết”, nhưng API vẫn nhận toàn bộ user object rồi bỏ các trường dư trước khi lưu. Đã đủ chưa?

**Gợi ý:** Chưa chắc. Dữ liệu thừa đã đi qua API, gateway, log, buffer. Cần giới hạn tại nguồn, strict schema và kiểm thử luồng.

**Câu 2.** Tại sao phải phân biệt control objective và công cụ?

**Gợi ý:** Mục tiêu kiểm soát tồn tại độc lập với một vendor/framework; công cụ chỉ là cách triển khai.

**Câu 3.** Một bản “CI PASS” có chứng minh luồng SDK không gửi email cho vendor không?

**Gợi ý:** Chỉ nếu CI có test đúng phạm vi; cần kiểm tra payload/network thực, bản build và điều kiện phù hợp.

**Câu 4.** Chính sách nói có thể rút đồng ý, nhưng SDK offline queue gửi event sau khi người dùng rút. Thiếu control nào?

**Gợi ý:** Purpose/state gate ở queue/job và kiểm soát retry/offline, không chỉ giao diện.

**Câu 5.** Vì sao policy-as-code không tự đánh giá căn cứ pháp lý?

**Gợi ý:** Code có thể kiểm tra kết quả review hoặc điều kiện, không tự thay phân tích pháp lý và sự phù hợp của mục đích.

**Câu 6.** DSAR ticket đã đóng nhưng vendor vẫn giữ bản sao ngoài nghĩa vụ và không có chứng cứ hỗ trợ. Có hoàn tất quyền chưa?

**Gợi ý:** Phải đánh giá phạm vi nghĩa vụ, việc thực hiện và kết quả thực tế; Closed không tự chứng minh.

**Câu 7.** Chính sách retention quy định xóa theo thời hạn nhưng bản ghi vẫn ở dead-letter queue. Cần gì?

**Gợi ý:** Mapping bản sao, TTL/purge, reconciliation, test và owner.

**Câu 8.** Một trường học X có admin biết ID học viên trường Y. Vì sao ẩn nút trên UI chưa đủ?

**Gợi ý:** Backend và nguồn dữ liệu phải kiểm tra subject/tenant và quyền, chặn IDOR/BOLA.

**Câu 9.** Nếu privacy notice đã được sửa nhưng code chưa chặn luồng dữ liệu mới, tình trạng governance là gì?

**Gợi ý:** Có policy-to-control gap; phải xác định tác động và khắc phục control, không chỉ cập nhật văn bản.

**Câu 10.** Reviewer có nhất thiết phải tải hồ sơ sức khỏe của mọi người để phê duyệt quyền xuất dữ liệu không?

**Gợi ý:** Không. Dùng metadata và scope khi đủ, hạn chế xem nội dung theo need-to-know.

**Câu 11.** Khi một approver cũng có quyền sửa audit và chính sách approval, rủi ro gì?

**Gợi ý:** Có thể tự hợp thức hóa và che sai lệch; cần SoD/kiểm soát bù trừ và audit độc lập.

**Câu 12.** Control coverage đạt 98% nhưng 2% còn lại là ràng buộc consent của analytics. Có thể kết luận tuân thủ không?

**Gợi ý:** Không. Điểm tổng hợp không bù một nghĩa vụ bắt buộc hoặc rủi ro lớn.

**Câu 13.** Một mô hình AI hỗ trợ học tập được dùng thêm để xét học bổng. Control mapping cần thay đổi gì?

**Gợi ý:** Mục đích, căn cứ/điều kiện, decision gate, fairness, minh bạch, quyền, rủi ro và phê duyệt cần đánh giá lại.

**Câu 14.** Nếu một vendor đổi SDK và tự bật session replay, điều gì phải kích hoạt?

**Gợi ý:** Change trigger, data flow/payload tests, assessment và release control, không chỉ ghi nhận phiên bản package.

## 39. Bài tập tổng hợp: ánh xạ chính sách vào hệ thống thực thi

**Bối cảnh giả định:** Nền tảng **PrivacyCampus** có 40.000 tài khoản học, nhiều trường/tenant, tài khoản phụ huynh/giáo viên, điểm và tiến độ, form hỗ trợ tiếp cận, analytics SDK, CRM, mô hình AI, warehouse, email processor, log, backup và cổng quyền cá nhân.

Chính sách nội bộ nêu:

1. Thu những dữ liệu cần cho từng mục đích.
2. Analytics tùy chọn chỉ chạy khi đủ điều kiện và dừng theo lựa chọn của người dùng.
3. Chỉ những người có thẩm quyền mới xem dữ liệu; không giao sai cá nhân.
4. Chia sẻ cho bên nhận đúng mục đích, tối thiểu trường và có bảo vệ.
5. Có thể thực hiện quyền dữ liệu theo luật áp dụng.
6. Dữ liệu có vòng đời lưu giữ/xóa được quản trị.
7. Dữ liệu nhạy cảm/trẻ em có kiểm soát tăng cường.
8. AI không được dùng suy diễn ngoài mục đích hoặc đưa ra quyết định bất lợi chưa được đánh giá.

**Hiện trạng phát hiện:**

- API tiến độ nhận cả email và thông tin sức khỏe không cần thiết.
- SDK gửi event mở app trước khi chọn điều kiện tùy chọn; một queue offline có event cũ.
- Support role có thể truy vấn tenant khác bằng cách sửa ID.
- Hệ thống DSAR export không kiểm tra lại người nhận tại download.
- CRM tự gửi dữ liệu cá nhân cho đối tác marketing mới.
- Kho log ghi full URL có query chứa token.
- Warehouse có raw event không có retention.
- Một bản backup phục hồi làm hiện lại tài khoản đã xóa.
- Điểm AI phục vụ hỗ trợ được đội xét học bổng dùng lại.
- Audit chỉ lưu “privacy policy approved”, không biết code phiên bản nào.

### Nhiệm vụ

1. **Tách yêu cầu:** Viết lại tám điều khoản thành những control objectives có điều kiện và phạm vi rõ.
2. **Lập inventory:** Xác định nguồn, dataset, chủ thể, mục đích, liên kết và bên nhận.
3. **Phác data flow:** Từ web/app, API, SDK, queue, warehouse, AI, CRM, log, backup và processor.
4. **Xây traceability matrix:** Mỗi policy ID nối tối thiểu một control, enforcement point, test, evidence và owner.
5. **Chọn kiểm soát phòng ngừa:** Đề xuất ít nhất tám điểm chặn tại nguồn hoặc thời điểm thực thi.
6. **Chọn kiểm soát phát hiện:** Đề xuất các payload, quyền, retention, drift và vendor checks.
7. **Thiết kế remediation:** Nêu cách giảm rủi ro với event gửi sai, quyền mở, bản sao quá hạn và nhãn AI dùng sai mục đích.
8. **Lập RACI:** Phân định policy owner, business/data owner, privacy/legal, engineering, security, vendor owner và auditor.
9. **SoD:** Chỉ rõ những hành động cần maker–checker hoặc phê duyệt theo rủi ro; không cản self-service an toàn.
10. **CI/CD:** Đề xuất gate khi thêm field, SDK, tenant scope, model feature hoặc thay retention.
11. **Policy-as-code:** Viết một policy rule hoặc pseudocode chặn ít nhất hai loại sai lệch.
12. **Retention:** Thiết kế rule theo từng mục đích, queue, export, warehouse, vendor và backup/restore.
13. **Rights:** Thiết kế một DSAR test từ xác minh người yêu cầu đến giao hoặc xóa đúng dữ liệu.
14. **PIA/DPIA:** Nhận diện ít nhất năm tổn hại đối với cá nhân và trường hợp phải review chuyên sâu.
15. **Evidence:** Thiết kế bộ chứng cứ không chứa raw dữ liệu cá nhân thừa.
16. **Gap register:** Xếp ưu tiên khoảng trống dựa trên mức tổn hại, không chỉ số lượng.
17. **Exceptions:** Xử lý một hệ thống legacy chưa hỗ trợ TTL bằng giới hạn, owner, expiry và kế hoạch.
18. **Monitoring:** Đặt ít nhất tám chỉ số và mốc báo động gắn với control ID.
19. **Incident drill:** Mô tả phản ứng khi phát hiện một link DSAR gửi nhầm và vendor đã nhận trường nhạy cảm.
20. **Go/no-go:** Chỉ ra trường hợp phải hoãn phát hành hoặc thay thiết kế dù checklist có nhiều mục PASS.

### Tiêu chí đạt

Bản thiết kế phải trả lời với **mỗi cam kết chính sách**: *kiểm soát nào*, *ở đâu*, *ai chịu trách nhiệm*, *điều kiện nào là PASS/FAIL*, *bằng chứng nào mới đủ* và *khi nào phải đánh giá lại*. Không giải bài bằng cách bổ sung một câu thông báo quyền riêng tư hoặc yêu cầu mọi nhóm “cẩn thận hơn”. Bài tốt sẽ chọn **không thu hoặc không chia sẻ** dữ liệu cá nhân khi không chứng minh được tính cần thiết, thay vì xây thêm công cụ bảo vệ cho một hoạt động không cần thiết.

## 40. Ghi nhớ

**Liên kết chính sách với kiểm soát kỹ thuật** là đưa các cam kết, yêu cầu và nghĩa vụ quyền riêng tư vào **kiến trúc, quyền, dữ liệu, code, cấu hình, quy trình, kiểm thử và vận hành** có thể chứng minh. Một chính sách không có kiểm soát là lời hứa khó kiểm chứng; một kiểm soát không có mục đích/nghĩa vụ rõ có thể chặn sai hoặc bỏ sót rủi ro.

Chuỗi cốt lõi là **nguồn nghĩa vụ → chính sách → yêu cầu cụ thể → control objective → enforcement point → test/evidence → owner → giám sát, ngoại lệ và cải tiến**. Nó phải bao phủ **thu thập, xử lý, chia sẻ, quyền, retention/xóa, dữ liệu suy diễn và toàn bộ các bản sao**, đồng thời tuân thủ Privacy by Design. Kết quả cần đạt không phải có nhiều tài liệu hay nhiều chữ ký, mà là **hệ thống thực sự làm đúng điều tổ chức có trách nhiệm phải làm, và có thể chứng minh được điều đó khi công nghệ hoặc hoàn cảnh thay đổi**.
