# Privacy metrics là gì

## 1. Mục tiêu học tập và bối cảnh

Sau khi hoàn thành bài học, người học có thể:

- Giải thích **privacy metrics** là gì và phân biệt chúng với số liệu vận hành, chỉ số bảo mật thông tin, KPI tuân thủ và chỉ số rủi ro.
- Thiết kế phép đo có **mục đích, phạm vi, tử số, mẫu số, kỳ đo, nguồn dữ liệu, người sở hữu, tiêu chí hành động và giới hạn diễn giải** rõ ràng.
- Chọn chỉ số cho các hoạt động **giảm thu thập, giới hạn mục đích, minh bạch, quản lý lựa chọn, đáp ứng quyền chủ thể dữ liệu, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư**.
- Phân biệt chỉ số đo **việc thực hiện kiểm soát** với chỉ số đánh giá **hiệu quả thực tế** và **hậu quả đối với con người**.
- Xây dựng dashboard, cảnh báo và chu trình cải tiến liên tục mà không tạo một hệ thống thu thập dữ liệu cá nhân dư thừa để phục vụ việc đo lường.
- Nhận diện các lỗi thường gặp: mẫu số sai, chọn chỉ số dễ làm đẹp, “100% tuân thủ” không có bằng chứng, trộn lẫn chỉ số bảo mật với quyền riêng tư và bỏ qua nhóm dễ bị tổn thương.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, quyền riêng tư cần được bảo vệ trong toàn bộ vòng đời dữ liệu cá nhân: **xác định mục đích, giảm thu thập, thông báo minh bạch, quản lý chia sẻ, lưu giữ, xóa dữ liệu, quyền của chủ thể dữ liệu, Privacy by Design và đánh giá tác động**. Chương **Đo lường và cải tiến** giải quyết một câu hỏi thực tiễn: *làm sao biết những cam kết và kiểm soát đó đang hoạt động hiệu quả, và phải cải tiến ở đâu?*

**Tình huống mở đầu:** một nhóm sản phẩm báo cáo “tháng này không có sự cố lộ dữ liệu”. Điều đó chưa chứng minh sản phẩm đang bảo vệ quyền riêng tư tốt. Có thể vẫn tồn tại cookie được bật ngoài lựa chọn, dữ liệu giữ quá lâu, API trả trường không cần thiết, yêu cầu xóa chưa hoàn tất hoặc hệ thống thiếu khả năng phát hiện sự cố. Để quản trị rủi ro, cần nhiều chỉ số bổ trợ cho nhau.

> **Ý chính:** privacy metrics không chỉ đếm hoạt động. Chúng tạo **bằng chứng có thể kiểm tra** về phạm vi xử lý dữ liệu, mức thực thi kiểm soát, hiệu quả giảm rủi ro và khả năng cải tiến.

## 2. Privacy metrics là gì?

**Privacy metrics (chỉ số đo lường quyền riêng tư)** là những đại lượng hoặc quan sát được định nghĩa có hệ thống để theo dõi **hoạt động xử lý dữ liệu cá nhân, các biện pháp bảo vệ, rủi ro và kết quả liên quan đến quyền riêng tư**.

Một chỉ số có thể là:

- **Tỉ lệ:** phần trăm tập dữ liệu đã được phân loại hoặc số yêu cầu quyền được xử lý trong phạm vi áp dụng.
- **Số lượng:** số trường dữ liệu cá nhân mới xuất hiện ngoài danh sách cho phép.
- **Thời gian:** thời gian từ khi nhận yêu cầu xóa hợp lệ đến khi hoàn tất những bước cần thiết.
- **Độ bao phủ:** phần trăm các hệ thống xử lý dữ liệu cá nhân nằm trong data inventory.
- **Trạng thái:** số rủi ro cao còn mở sau hạn, các luồng chia sẻ chưa có owner.
- **Đánh giá định tính có cấu trúc:** mức dễ hiểu của thông báo quyền riêng tư dựa trên kiểm thử với người dùng hoặc chuyên gia.
- **Phép thử kỹ thuật:** tỉ lệ ca kiểm chứng consent-gating, retention, field allowlist hoặc quyền truy cập đạt yêu cầu.

Không có một con số đơn lẻ đo được “mức độ riêng tư của toàn doanh nghiệp”. **Quyền riêng tư là tập hợp nhiều quyền, kỳ vọng và rủi ro**, phụ thuộc loại dữ liệu, mục đích, người bị ảnh hưởng và hoàn cảnh xử lý.

### 2.1. Phân biệt với các loại chỉ số liên quan

| Loại chỉ số | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Business KPI** | Sản phẩm có đạt mục tiêu kinh doanh không? | Số người dùng hoạt động, chuyển đổi, doanh thu. |
| **Security metric** | Hệ thống có chống truy cập hoặc hành vi gây hại được không? | Tỉ lệ bật MFA, lỗ hổng chưa vá, thời gian phát hiện xâm nhập. |
| **Privacy metric** | Dữ liệu có được xử lý **đúng mục đích, đúng phạm vi, đúng quyền và vòng đời** không? | Tỉ lệ sự kiện tracking không có field ngoài allowlist; mức hoàn tất xóa tại mọi nơi nhận. |
| **Compliance metric** | Các nghĩa vụ/quy trình áp dụng có được đáp ứng không? | Tỉ lệ hoạt động thuộc diện cần đánh giá đã hoàn tất quy trình được quy định. |
| **KRI (Key Risk Indicator)** | Dấu hiệu nào cho thấy rủi ro có thể gia tăng? | Số luồng dữ liệu nhạy cảm chưa có kiểm soát mục đích; yêu cầu xóa tồn đọng quá hạn. |
| **Control effectiveness metric** | Biện pháp bảo vệ có hoạt động khi bị thử hay không? | Tỉ lệ phép thử đọc chéo tenant bị từ chối ở API. |

Một chỉ số có thể thuộc nhiều nhóm. Ví dụ, thời gian từ phát hiện sự cố đến cô lập là chỉ số phản ứng an ninh **và** có ý nghĩa quyền riêng tư khi sự cố liên quan dữ liệu cá nhân. Tuy nhiên, **một hệ thống mã hóa tốt vẫn có thể thu thập quá nhiều dữ liệu hoặc sử dụng sai mục đích**.

## 3. Đo để ra quyết định, không chỉ để báo cáo

Một metric hữu ích phải gắn với **quyết định hoặc hành động**.

~~~mermaid
flowchart LR
    A["Mục đích xử lý và kỳ vọng quyền riêng tư"] --> B["Rủi ro / nghĩa vụ / kiểm soát"]
    B --> C["Câu hỏi quản trị"]
    C --> D["Metric được định nghĩa"]
    D --> E["Dữ liệu đo và kiểm tra chất lượng"]
    E --> F["Dashboard / cảnh báo"]
    F --> G["Quyết định và hành động cải tiến"]
    G --> H["Kiểm chứng thay đổi"]
    H --> B
~~~

Ví dụ:

| Câu hỏi cần trả lời | Metric phù hợp | Hành động nếu không đạt |
| --- | --- | --- |
| SDK có thu dữ liệu ngoài nhu cầu không? | Số event/property ngoài allowlist, phân theo nguồn và phiên bản SDK. | Chặn schema vi phạm, kiểm payload, sửa SDK. |
| Yêu cầu xóa có thực sự tới nhà cung cấp? | Tỉ lệ yêu cầu thuộc diện chuyển tiếp đã có xác nhận từ từng bên nhận. | Kiểm tra integration, retry, liên hệ vendor và đối soát. |
| Dữ liệu có bị giữ quá hạn không? | Tỉ lệ dataset thuộc diện retention có bản ghi quá hạn theo chính sách. | Sửa job xóa, thiết lập owner và xác minh bản sao. |
| Quyền truy cập dữ liệu nhạy cảm có bị mở rộng? | Số trường hợp truy cập ngoài chính sách trong test và audit đã xác minh. | Thu hẹp quyền, sửa authorization, điều tra. |
| Nhóm triển khai có đánh giá tác động trước khi phát hành không? | Tỉ lệ thay đổi thuộc tiêu chí review đã được review **trước** rollout. | Bổ sung kiểm soát CI/CD, xác định ownership. |

Không đo thêm địa chỉ IP, lịch sử hành vi hay định danh người dùng chỉ để làm đẹp dashboard nếu **số đếm tổng hợp** đã đủ cho quyết định.

## 4. Các góc nhìn đo lường bổ trợ cho nhau

### 4.1. Leading indicators và lagging indicators

- **Leading indicators (chỉ số dẫn dắt):** phản ánh điều kiện hoặc kiểm soát có thể giúp hạn chế rủi ro trong tương lai, như tỉ lệ API được kiểm thử phân quyền trước phát hành.
- **Lagging indicators (chỉ số kết quả sau):** phản ánh sự kiện hoặc hậu quả đã xảy ra, như số sự cố rò dữ liệu đã xác minh hoặc số yêu cầu xóa quá hạn.

Chỉ số dẫn dắt tốt **không bảo đảm** không có sự cố; chỉ số kết quả bằng 0 **không chứng minh** hệ thống không có rủi ro.

### 4.2. Đo thiết kế, thực thi, hiệu quả và tác động

| Tầng đo lường | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Thiết kế** | Có chính sách/kiểm soát đúng để đáp ứng rủi ro không? | Tỉ lệ mục đích xử lý được định nghĩa, có data inventory và retention. |
| **Triển khai** | Kiểm soát đã được đưa vào hệ thống chưa? | Tỉ lệ endpoint nhạy cảm có kiểm quyền resource/tenant. |
| **Hiệu quả** | Kiểm soát có hoạt động trên đường dữ liệu thực tế không? | Test chéo tenant bị từ chối; raw event không lộ field cấm. |
| **Kết quả** | Rủi ro/hậu quả có thực sự giảm không? | Ít sự cố tiết lộ ngoài mục đích hơn, ít yêu cầu tồn đọng hơn. |
| **Trải nghiệm chủ thể dữ liệu** | Người dùng có hiểu và thực thi quyền một cách khả dụng không? | Thời gian hoàn thành yêu cầu, khả năng tìm thấy lựa chọn và mức dễ hiểu của thông báo. |

**Lỗi dễ gặp:** “100% ứng dụng có chính sách retention” chỉ đo **sự hiện diện của tài liệu**; chưa chứng minh 100% dữ liệu thực sự được xóa đúng lúc.

## 5. Bản đồ privacy metrics theo vòng đời dữ liệu

| Giai đoạn | Câu hỏi cần đo | Ví dụ nhóm chỉ số |
| --- | --- | --- |
| **Xác định mục đích** | Mọi hoạt động xử lý có mục đích và owner rõ ràng không? | Purpose coverage; luồng xử lý chưa gắn mục đích. |
| **Thu thập** | Có thu đúng dữ liệu tối thiểu không? | Field allowlist coverage; số trường không có lý do sử dụng. |
| **Thông báo và lựa chọn** | Người dùng được thông tin và các lựa chọn có hiệu lực không? | Notice coverage; consent-gating tests; lỗi thay đổi lựa chọn. |
| **Sử dụng** | Dữ liệu có được dùng đúng mục đích, đúng quyền không? | Purpose policy enforcement; access test; xử lý ngoài phạm vi. |
| **Chia sẻ** | Bên nhận có được kiểm kê và chỉ nhận dữ liệu phù hợp không? | Destination coverage; hợp đồng và mapping; xác nhận xóa. |
| **Lưu giữ** | Dữ liệu có được giữ đúng thời hạn không? | Retention rule coverage; dữ liệu quá hạn chưa xử lý. |
| **Xóa và quyền chủ thể** | Yêu cầu hợp lệ có được đáp ứng đầy đủ không? | Tỉ lệ xử lý theo hạn áp dụng; deletion propagation. |
| **Thay đổi/đánh giá tác động** | Các thay đổi có được xem xét rủi ro không? | DPIA/PIA review coverage; residual-risk actions còn mở. |
| **Sự cố** | Phát hiện, cô lập và giảm tác động có hiệu quả không? | Time to detect/contain; số chủ thể có thể bị ảnh hưởng; biện pháp khắc phục. |
| **Cải tiến** | Các vấn đề được giải quyết và không tái diễn không? | Recurrence rate; remediation completion; control test trend. |

Bản đồ này giúp phát hiện **điểm mù**. Ví dụ chỉ đo incident count và MFA coverage nhưng không có metric nào về data minimization, quyền chủ thể hoặc chia sẻ bên thứ ba.

## 6. Cấu trúc chuẩn của một metric

Một chỉ số chưa có **định nghĩa vận hành** dễ bị các nhóm tính theo cách khác nhau.

### 6.1. Mẫu metric specification

| Thuộc tính | Nội dung cần ghi |
| --- | --- |
| Metric ID/tên | Định danh ổn định, ví dụ PRIV-RET-01. |
| Mục tiêu/rủi ro | Quyết định hoặc rủi ro mà chỉ số hỗ trợ. |
| Đơn vị đo | %, số lượng, ngày, giờ, mức phân loại hoặc giá trị kiểm chứng. |
| Tử số | Sự kiện/đơn vị nào được coi là đạt hoặc vi phạm. |
| Mẫu số | Tập nào thực sự thuộc phạm vi đo, có bao gồm các trường hợp chưa đến hạn không? |
| Kỳ đo và cohort | Theo ngày/tuần/tháng; nhận trong kỳ hay đến hạn trong kỳ? |
| Điều kiện bao gồm/loại trừ | Môi trường, ứng dụng, tenant, loại yêu cầu, trạng thái hợp lệ. |
| Nguồn dữ liệu | Registry, workflow engine, audit metadata, kiểm thử pipeline. |
| Chất lượng dữ liệu | Mức đầy đủ, trễ đồng bộ, dữ liệu thiếu, khả năng đối soát. |
| Ngưỡng cảnh báo | Mức do tổ chức lựa chọn dựa trên rủi ro, không giả làm ngưỡng pháp lý. |
| Owner và người sử dụng | Ai chịu trách nhiệm định nghĩa/khắc phục và ai ra quyết định. |
| Giới hạn diễn giải | Điều gì metric **không chứng minh được**. |
| Hành động khi xấu | Ai điều tra, kiểm thử gì, khi nào chuyển cấp. |

### 6.2. Ví dụ định nghĩa dưới dạng YAML

~~~yaml
metric_id: PRIV-RET-01
name: Tỷ lệ dataset áp dụng retention có vi phạm quá hạn
objective: Phát hiện dữ liệu cá nhân giữ vượt thời hạn đã phê duyệt
unit: percent
numerator: >
  Số dataset trong phạm vi có ít nhất một bản ghi quá hạn
  chưa được xử lý hợp lệ tại thời điểm chốt kỳ.
denominator: >
  Tổng dataset có quy tắc retention đang có hiệu lực
  và đủ dữ liệu để kiểm chứng tại thời điểm chốt kỳ.
period: calendar_month
source:
  - data_catalog
  - retention_job_evidence
  - retention_exception_registry
owner: data-governance
reviewers:
  - privacy
  - engineering
limitations:
  - Không đo đầy đủ bản sao ở đối tác khi chưa có bằng chứng
  - Không chứng minh mọi bản ghi đã xóa nếu chỉ kiểm tra bằng sampling
action_if_worse: Kiểm tra dataset, job xóa, ngoại lệ và bản sao
~~~

Đây là ví dụ học tập, không phải schema cấu hình bắt buộc. **Dataset thiếu dữ liệu kiểm chứng không được tự coi là tuân thủ**; cần chỉ số độ bao phủ hoặc báo cáo phần chưa xác minh riêng.

## 7. Công thức tính và cách chọn mẫu số

### 7.1. Tỉ lệ hoàn thành/bao phủ

Một công thức phổ biến:

\[
\text{Coverage (\%)}=\frac{\text{Số đối tượng đạt điều kiện}}{\text{Tổng đối tượng thuộc phạm vi}}\times100
\]

Ví dụ: tổ chức có 50 data flow đang hoạt động và 40 flow đã có owner, mục đích, loại dữ liệu và bên nhận được xác minh. Khi đó **coverage = 40/50 × 100 = 80%**.

Nhưng con số 80% chỉ đúng **trong phạm vi danh sách 50 flow đã được kiểm kê**. Nếu còn nhiều flow chưa được phát hiện, kết quả có thể lạc quan sai. Cần đo riêng **data inventory discovery coverage** hoặc ghi rõ mức bất định.

### 7.2. Tỉ lệ vi phạm

\[
\text{Violation rate (\%)}=\frac{\text{Số đơn vị vi phạm}}{\text{Tổng đơn vị được kiểm}}\times100
\]

Ví dụ: 12 trong 6.000 event kiểm tra có trường ngoài allowlist, tỉ lệ **0,2%**. Nhưng không nên xem 0,2% là mức chấp nhận được khi 12 sự kiện chứa dữ liệu sức khỏe nhạy cảm. **Độ nhạy và mức nghiêm trọng** phải được xem song song với tần suất.

### 7.3. Tỉ lệ xử lý đúng hạn

Có ít nhất hai phép đo khác nhau:

- **Completion among due cases:** trong số yêu cầu **đến hạn trong kỳ**, có bao nhiêu yêu cầu hoàn tất theo tiêu chí đúng hạn?
- **Timely completion among closed cases:** trong số yêu cầu **đã đóng trong kỳ**, bao nhiêu yêu cầu hoàn tất đúng hạn?

Không được trộn hai mẫu số. Nếu chỉ xét yêu cầu đã đóng, các yêu cầu khó xử lý còn tồn đọng có thể bị **loại khỏi báo cáo** và tạo kết quả đẹp giả tạo.

### 7.4. Time-to-completion

Có thể đo trung vị (median), phân vị 90 (p90), phân vị 95 (p95) và số lượng tồn đọng theo tuổi yêu cầu. Chỉ nhìn **thời gian trung bình** dễ che các trường hợp tồn tại rất lâu.

Cần phân biệt **thời gian lịch**, **thời gian xử lý thực tế**, các khoảng tạm dừng hợp lệ theo quy trình và thời hạn áp dụng. Không tự loại bỏ các trường hợp khó chỉ để cải thiện metric.

## 8. Đo data minimization và purpose limitation

**Data minimization** là một mục tiêu thiết kế quan trọng, nhưng khó được đại diện bằng một chỉ số duy nhất.

### 8.1. Một bộ chỉ số gợi ý

| Metric | Định nghĩa gợi ý | Diễn giải cần tránh |
| --- | --- | --- |
| **Purpose mapping coverage** | Tỉ lệ data flow đã xác minh mục đích và owner. | Không chứng minh mục đích nào cũng hợp lệ hoặc tương xứng. |
| **Field justification coverage** | Tỉ lệ field cá nhân có lý do cần thiết được review. | Tài liệu hóa không bảo đảm việc thu dữ liệu thực tế là cần thiết. |
| **Unexpected field count** | Số field mới/không phê duyệt quan sát trong payload. | Số 0 phụ thuộc độ bao phủ giám sát. |
| **Payload allowlist pass rate** | Tỉ lệ request/event thực tế chỉ chứa field được phép. | Không chứng minh quyền xử lý/mục đích luôn hợp lệ. |
| **Raw-to-aggregate transition** | Số luồng đã chuyển từ raw cá nhân sang chỉ số tổng hợp phù hợp. | Tổng hợp nhỏ vẫn có thể liên kết cá nhân. |
| **Identifier necessity review** | Tỉ lệ ID bền vững đã được xem xét nhu cầu và thời hạn. | Không đồng nghĩa mọi identifier đều phải loại. |
| **Unused personal field count** | Số trường cá nhân chưa có mục đích/consumer còn hoạt động được xác minh. | Telemetry về “không dùng” phải có độ bao phủ và thời kỳ quan sát. |

### 8.2. Không lấy số field làm đại diện duy nhất

Giảm từ 20 field xuống 10 field chưa chắc giảm một nửa rủi ro. Một trường **số định danh bền vững** hoặc **ghi chú sức khỏe tự do** có thể mang rủi ro lớn hơn nhiều trường enum không nhận diện.

Nên kết hợp các chiều:

1. Loại và **độ nhạy** dữ liệu.
2. Khả năng **nhận diện hoặc liên kết**.
3. **Mục đích** thực sự cần field.
4. **Số người** và tần suất bị thu.
5. **Độ chi tiết** và thời gian quan sát.
6. **Số nơi nhận** và phạm vi truy cập.
7. Thời hạn giữ và khả năng xóa.

### 8.3. Kiểm thực tế, không chỉ xem schema

Một SDK có thể tự gắn URL, referrer, cookie ID, IP hoặc thiết bị vào event mà tracking plan không đề cập. Vì vậy metric về giảm dữ liệu cần dựa trên **payload thực tế sau collector và destination**, không chỉ dữ liệu mà lập trình viên chủ động truyền trong JSON.

## 9. Đo sự minh bạch và quyền lựa chọn

### 9.1. Những phép đo có thể triển khai

- **Notice coverage:** tỉ lệ luồng xử lý có thông báo được xác định và dễ truy cập đối với đúng nhóm người dùng.
- **Notice change review coverage:** tỉ lệ thay đổi mục đích/bên nhận đã xem xét nhu cầu cập nhật thông tin trước triển khai.
- **Consent/purpose gating test pass rate:** tỉ lệ tình huống được kiểm thử không xử lý dữ liệu khi chưa đáp ứng điều kiện phù hợp.
- **Preference propagation success:** tỉ lệ thay đổi lựa chọn được xác nhận tại các hệ thống/destination thuộc phạm vi.
- **Pre-choice tracking incidents:** số sự kiện tracking không được phép phát sinh trước khi điều kiện áp dụng được đáp ứng.
- **Comprehension test results:** mức người dùng thực sự hiểu thông tin trong các bài kiểm thử khả năng hiểu.

**Không dùng tỉ lệ người nhấn “Đồng ý” càng cao càng tốt làm privacy KPI.** Chỉ số đó có thể khuyến khích thiết kế gây hiểu nhầm hoặc làm khó việc từ chối. Mục đích của privacy metric là **khả năng đưa ra lựa chọn có ý nghĩa và hệ thống tôn trọng lựa chọn**, không tối đa hóa sự đồng ý.

### 9.2. Test matrix theo trạng thái

| Trạng thái | Kiểm tra kỳ vọng |
| --- | --- |
| Chưa có quyết định cho mục đích yêu cầu đồng ý | Không phát hoạt động tracking thuộc phạm vi chưa được phép. |
| Đã từ chối | Không gửi event, không kích hoạt identifier/SDK thuộc mục đích bị từ chối. |
| Đã cho phép hợp lệ | Chỉ gửi field/destination đúng phạm vi mục đích đã xác định. |
| Thu hồi hoặc thay đổi lựa chọn | Dừng hoạt động tương lai, xử lý queue/identifier và dữ liệu trước đó theo quy định áp dụng. |
| Phiên hoặc thiết bị mới | Không áp dụng nhầm lựa chọn của người khác. |
| Trẻ em/người đại diện | Kiểm tra tư cách, quyền và điều kiện theo bối cảnh và quy định áp dụng. |

Những metric này chứng minh **hệ thống áp dụng quyết định theo quy tắc được xác định**; không tự chứng minh mọi yêu cầu pháp lý đã được đáp ứng. Cần nhóm quyền riêng tư/pháp chế đánh giá điều kiện xử lý theo quy định cụ thể.

## 10. Đo quyền của chủ thể dữ liệu (DSAR)

Các yêu cầu của chủ thể dữ liệu có thể gồm truy cập, chỉnh sửa, xóa, hạn chế xử lý, phản đối hoặc những quyền khác **tùy quy định áp dụng**.

### 10.1. Nhóm metric có giá trị

| Metric | Cách dùng |
| --- | --- |
| **Intake completeness** | Yêu cầu được ghi nhận, phân loại, bảo vệ và chuyển đúng quy trình chưa? |
| **Validated request count** | Có bao nhiêu yêu cầu được xác minh đủ điều kiện xử lý; tách khỏi spam, trùng lặp hoặc chưa xác minh. |
| **Pending by age bucket** | Bao nhiêu yêu cầu còn mở dưới 7 ngày, 7–30 ngày, trên 30 ngày, v.v. (nhóm minh họa). |
| **On-time completion rate** | Trong cohort yêu cầu đến hạn, bao nhiêu hoàn tất trong thời hạn áp dụng cho từng trường hợp? |
| **Median/p90 resolution time** | Tốc độ thực hiện thực tế và đuôi chậm. |
| **Deletion propagation coverage** | Yêu cầu xóa hợp lệ đã xử lý ở bao nhiêu đích cần xử lý? |
| **Reopened request count** | Yêu cầu phải mở lại vì còn bản sao, sai phạm vi hoặc phản hồi không đầy đủ. |
| **Requestor experience** | Khả năng tìm kênh yêu cầu, hiểu trạng thái, nhận được thông tin hữu ích. |

### 10.2. Một ví dụ tránh mẫu số sai

Trong tháng minh họa, có 100 yêu cầu được xử lý trong hệ thống:

- 60 yêu cầu đóng trong kỳ, trong đó 57 đúng hạn.
- 30 yêu cầu còn mở nhưng chưa đến hạn.
- 10 yêu cầu còn mở đã vượt hạn áp dụng.

Nếu lấy 57/60 thì được 95% **trong số yêu cầu đã đóng**. Nhưng tỷ lệ này che 10 yêu cầu đang quá hạn. Dashboard nên hiển thị **cả tỉ lệ đúng hạn theo cohort đến hạn**, **số tồn đọng quá hạn** và **tuổi yêu cầu còn mở**. Không được tự coi 30 yêu cầu chưa đến hạn là vi phạm.

### 10.3. Đo quyền xóa ở mức system/destination

Một yêu cầu xóa có thể cần xử lý ở database nguồn, read model, cache, kho sự kiện, data warehouse và đối tác. Metric “người dùng bấm nút xóa thành công” chỉ đo **giao diện**, chưa đo kết quả xóa thực tế.

Cần xác định **đích thuộc phạm vi yêu cầu** và điều kiện hợp lệ: có nơi phải giữ bản ghi vì nghĩa vụ áp dụng; có bản backup được kiểm soát theo vòng đời riêng. Ghi nhận minh bạch trạng thái **hoàn tất, đang xử lý, ngoại lệ được đánh giá, thất bại hoặc chưa xác minh**.

## 11. Đo lưu giữ và xóa dữ liệu

### 11.1. Chỉ số cần phân biệt

| Metric | Định nghĩa |
| --- | --- |
| **Retention policy coverage** | Tỉ lệ dataset/luồng thuộc phạm vi có retention rule đã phê duyệt. |
| **Retention enforcement coverage** | Tỉ lệ dataset đã áp dụng cơ chế xử lý hết hạn có thể kiểm thử. |
| **Over-retained records** | Số bản ghi được xác minh giữ quá hạn theo chính sách và ngoại lệ áp dụng. |
| **Purge job reliability** | Tỉ lệ đợt xử lý dữ liệu đến hạn thực thi thành công và đối soát đủ. |
| **Deletion verification rate** | Tỉ lệ tác vụ xóa có bằng chứng kiểm ở các nơi thuộc phạm vi. |
| **Backup restore privacy pass rate** | Tỉ lệ diễn tập restore không tái tạo sai dữ liệu đã xử lý xóa hoặc quyền đã thu hồi. |
| **Vendor deletion confirmation gap** | Số trường hợp còn thiếu xác nhận/bằng chứng xử lý tại nhà cung cấp. |

### 11.2. Cách đọc hai con số dễ gây hiểu nhầm

- **100% dataset có retention policy:** chỉ chứng minh đã định nghĩa, chưa bảo đảm dữ liệu bị xóa đúng hạn.
- **100% purge job chạy thành công:** có thể job không bao phủ hệ thống cũ, cache, DLQ hoặc backup.

Do đó nên phối hợp **coverage + execution + verification + exceptions** và ghi mức bao phủ thực tế. Nếu một tập dữ liệu chưa có cách đo hiệu lực, không đưa nó vào nhóm đạt.

### 11.3. Tránh metric kích thích xóa sai

Một mục tiêu “xóa càng nhiều bản ghi càng tốt” có thể dẫn đến xóa dữ liệu cần thiết cho an toàn dịch vụ, nghĩa vụ hợp lệ hoặc yêu cầu chính đáng của người dùng. Metric tốt là **xử lý đúng chính sách vòng đời**, không phải tối đa hóa số lần xóa.

## 12. Đo quản lý chia sẻ và bên thứ ba

Các luồng chuyển dữ liệu cho nhà cung cấp analytics, cloud, thanh toán, hỗ trợ, AI hoặc đối tác có thể làm tăng phạm vi rủi ro. Chỉ đo số hợp đồng đã ký là chưa đủ.

| Metric | Giá trị |
| --- | --- |
| **Destination inventory coverage** | Tỉ lệ nơi nhận dữ liệu được phát hiện, có owner, mục đích và loại dữ liệu. |
| **Approved field mapping coverage** | Tỉ lệ integration đã kiểm field nào được phép gửi sang từng destination. |
| **Vendor review coverage** | Tỉ lệ bên nhận thuộc diện cần review đã qua đánh giá tương ứng trước khi dùng. |
| **Unapproved destination count** | Số luồng gửi dữ liệu tới đích chưa được phê duyệt/phân loại. |
| **Verified deletion response** | Tỉ lệ yêu cầu xử lý dữ liệu tại vendor có bằng chứng phản hồi phù hợp. |
| **Subprocessor change review** | Tỉ lệ thay đổi bên xử lý tiếp theo đã được đánh giá theo quy trình áp dụng. |
| **Unexpected outbound schema fields** | Số field bị phát hiện truyền ngoài mapping được phê duyệt. |

Điều cần phân biệt: bên thứ ba **có nhận dữ liệu** và **được phép dùng dữ liệu cho mục đích nào** là hai câu hỏi khác nhau. Một integration có TLS và chứng chỉ hợp lệ vẫn có thể gửi nhiều thông tin hơn cần thiết.

Đối với chuyển dữ liệu xuyên khu vực pháp lý, cần đánh giá thêm nghĩa vụ và biện pháp áp dụng theo từng bối cảnh; privacy metrics không tự thay thế công việc pháp lý.

## 13. Đo kiểm soát truy cập và quan sát lạm dụng

Nhóm security và privacy có thể cùng sử dụng metric, nhưng phải diễn giải theo quyền riêng tư.

| Metric | Điểm cần hiểu |
| --- | --- |
| **Sensitive endpoint authorization-test coverage** | Bao nhiêu API nhạy cảm đã kiểm quyền theo actor, action, resource, tenant, purpose. |
| **Cross-tenant negative-test pass rate** | Tỉ lệ kịch bản truy cập dữ liệu tenant khác bị từ chối. |
| **Overprivileged principal count** | Số vai trò/service account có quyền vượt nhu cầu đã được xác minh. |
| **Raw-data access review coverage** | Tỉ lệ quyền truy cập dữ liệu thô được review định kỳ. |
| **Unusual bulk export cases** | Số trường hợp xuất bất thường cần điều tra, phân biệt cảnh báo và sự cố đã xác nhận. |
| **Audit coverage** | Tỉ lệ đường truy cập nhạy cảm có audit đủ thông tin và thời hạn phù hợp. |
| **Audit log access violations** | Những lần truy cập log không đúng quyền được phát hiện. |

**Nhiều quyết định DENY không mặc định là xấu.** Chúng có thể cho thấy chính sách đã ngăn nhiều yêu cầu không hợp lệ, hoặc có một cuộc tấn công đang diễn ra. Phải phân tích cùng actor, kịch bản, nguồn thử, tỷ lệ request và trạng thái chính sách.

Không nên tăng số lượng thông tin cá nhân trong audit chỉ để đo hành vi. Thường đủ ghi mã sự kiện, mã tham chiếu được bảo vệ, mục đích, quyền, thời gian, quyết định và kết quả; không log raw bệnh án, token hay nội dung biểu mẫu.

## 14. Đo sự cố và tác động đối với cá nhân

### 14.1. Chỉ số vận hành sự cố

- **Detection latency:** thời gian từ sự kiện (nếu xác định được) tới khi phát hiện.
- **Containment time:** thời gian từ khi bắt đầu ứng phó đến khi đường gây hại được chứng minh đã bị chặn.
- **Scope verification completeness:** những hệ thống/đường dữ liệu có thể bị ảnh hưởng đã được kiểm chứng đến mức nào.
- **Incident recurrence rate:** cùng nhóm nguyên nhân lặp lại sau khi kết thúc khắc phục.
- **Remediation effectiveness:** kết quả kiểm thử ngăn tái diễn trên các đường API, vendor, cache và export.
- **Affected subject estimate:** số người đã hoặc có thể bị ảnh hưởng, **kèm mức bất định**.

### 14.2. Chỉ số về hậu quả không chỉ là số incident

Một sự cố liên quan một hồ sơ sức khỏe nhạy cảm có thể nghiêm trọng hơn nhiều cảnh báo truy cập thử bị chặn. Vì vậy nên báo cáo:

| Chiều | Ví dụ |
| --- | --- |
| **Loại dữ liệu** | Liên hệ, tài chính, sức khỏe, sinh trắc, dữ liệu trẻ em. |
| **Tình trạng bảo vệ** | Dữ liệu thô, giả danh, mã hóa và tình trạng khóa. |
| **Đường phát tán** | Nội bộ sai quyền, bên thứ ba, công khai, file đã tải. |
| **Rủi ro gây hại** | Gian lận, mất an toàn, kỳ thị, theo dõi lâu dài. |
| **Biện pháp giảm tác động** | Thu hồi credential, khóa link, yêu cầu vendor xóa, hỗ trợ người dùng. |
| **Mức chắc chắn** | Đã xác minh, có khả năng, chưa rõ vì thiếu log. |

**Số sự cố bằng 0 là kết quả tốt chỉ khi có khả năng phát hiện phù hợp.** Nếu audit coverage thấp hoặc không nhận thông tin từ vendor, con số 0 có thể phản ánh **thiếu quan sát**.

### 14.3. Không tự lấy metric làm kết luận nghĩa vụ thông báo

Việc xác định có nghĩa vụ thông báo cho cơ quan hoặc chủ thể dữ liệu hay không, thời hạn và nội dung cần căn cứ pháp luật, hợp đồng và vai trò của tổ chức. Thời gian xử lý sự cố có thể được dùng để theo dõi quy trình, nhưng **không có một ngưỡng thông báo chung cho mọi khu vực và mọi hoạt động**.

## 15. Đo việc áp dụng Privacy by Design và DPIA/PIA

### 15.1. Nhóm metric đầu vào và quá trình

| Metric | Câu hỏi |
| --- | --- |
| **Privacy design review coverage** | Các thay đổi thuộc tiêu chí xem xét đã được review **trước** khi release chưa? |
| **DPIA/PIA trigger screening coverage** | Hoạt động có được sàng lọc tiêu chí đánh giá tác động theo chính sách/quy định áp dụng không? |
| **Required assessment completion** | Trong tập thực sự cần DPIA/PIA, bao nhiêu đã hoàn tất bước áp dụng trước xử lý? |
| **High-risk action closure** | Bao nhiêu biện pháp giảm thiểu rủi ro cao đã hoàn thành và kiểm chứng? |
| **Residual-risk approval completeness** | Quyết định rủi ro còn lại có thẩm quyền, bằng chứng và thời điểm xem xét lại không? |
| **Schema/privacy regression test coverage** | Thay đổi DB/API/event có chạy test quyền, field tối thiểu, retention và xóa tương ứng không? |

### 15.2. Phân biệt “xong biểu mẫu” và “rủi ro đã giảm”

Một DPIA/PIA được điền đầy đủ có thể vẫn còn action mở. Thông số “đã thực hiện 20 DPIA” chưa chứng minh 20 rủi ro đã được giảm hiệu quả.

Cần đo **biện pháp cụ thể → trạng thái thực thi → bằng chứng test → rủi ro còn lại → người phê duyệt**. Chỉ tính action “đã hoàn tất” sau khi đáp ứng định nghĩa hoàn thành; không tự coi hành động có ticket đã đóng là đã kiểm chứng.

### 15.3. Kiểm soát sự thay đổi

Một DPIA/PIA không chỉ thực hiện một lần. Đặt trigger rà soát khi thay đổi mục đích, nhóm dữ liệu, người nhận, quy mô, thuật toán, schema hoặc đối tượng sử dụng, nhất là trẻ em và dữ liệu nhạy cảm. Metric về **reassessment timeliness** có thể chỉ ra rủi ro bị bỏ quên sau phát hành.

## 16. Chỉ số trong bối cảnh trẻ em và dữ liệu nhạy cảm

Không nên áp dụng một “điểm trung bình” che lấp rủi ro của một nhóm nhỏ dễ bị tổn thương.

### 16.1. Câu hỏi cần đo riêng

- Có bao nhiêu luồng xử lý dữ liệu **trẻ em, sức khỏe, sinh trắc** đã được phân loại đúng?
- Có phương án ít xâm lấn hơn cho chức năng dùng sinh trắc hay không?
- Quyền của người đại diện và trẻ được kiểm thử theo đúng phạm vi và sự thay đổi theo thời gian không?
- API có chặn truy cập dữ liệu sức khỏe không liên quan đến nhiệm vụ của người gọi không?
- Có giám sát việc dùng dữ liệu nhạy cảm cho phân tích/AI ngoài mục đích được đánh giá không?
- Có ca kiểm chứng xóa raw sample/template/dữ liệu dẫn xuất ở các hệ thống liên quan không?
- Có ghi nhận tác động sai lệch, khả năng từ chối nhầm hoặc khó tiếp cận dịch vụ từ giải pháp xác thực không?

### 16.2. Tránh dashboard làm lộ nhóm nhỏ

Dashboard hiển thị “1 học sinh thuộc nhóm X có tình trạng sức khỏe Y” có thể tự tạo rủi ro. Phải dùng **phân quyền, tổng hợp, làm thô, suppression nhóm nhỏ** hoặc cơ chế thống kê phù hợp. Không công bố breakdown quá chi tiết chỉ vì dữ liệu đã bị bỏ tên.

Metric phải ưu tiên **bảo vệ người bị ảnh hưởng**, không chỉ tạo cảm giác mọi nhóm đều được đo chính xác.

## 17. Metrics cho kỹ thuật tăng cường quyền riêng tư (PETs)

Một số phương pháp có thể giảm rủi ro tái nhận dạng hoặc lượng dữ liệu cá nhân cần xử lý: tổng hợp, rút gọn độ chính xác, pseudonymization, xử lý cục bộ, differential privacy, v.v.

### 17.1. Đo theo cơ chế thực tế

| Kỹ thuật | Có thể theo dõi | Lưu ý |
| --- | --- | --- |
| **Aggregation** | Tỉ lệ báo cáo chỉ dùng tập tổng hợp; số ô bị suppression vì nhóm nhỏ | Nhóm tổng hợp vẫn có thể tiết lộ cá nhân. |
| **Pseudonymization** | Độ bao phủ tách định danh và quyền truy cập bảng ánh xạ | Không phải ẩn danh tuyệt đối. |
| **Bucketing/generalization** | Tỉ lệ field đã giảm độ chính xác phù hợp mục đích | Cần kiểm khả năng tái nhận dạng khi kết hợp. |
| **Differential privacy** | Cấu hình cơ chế, mức ngân sách riêng tư, phép kiểm đầu ra | Không có một epsilon “đúng” cho mọi tình huống; phải xem giả định và cách dùng. |
| **Xử lý trên thiết bị** | Tỉ lệ luồng không cần truyền raw data tới server | Cần kiểm SDK/telemetry, backup, thiết bị bị chiếm quyền. |
| **Mã hóa và quản lý khóa** | Tỉ lệ kho và đường truyền đáp ứng chính sách, quyền giải mã được kiểm tra | Mã hóa không giải quyết xử lý sai mục đích. |

### 17.2. Không đánh giá “ẩn danh” bằng khẩu hiệu

Nếu metric ghi “100% dữ liệu ẩn danh”, cần kiểm rõ:

- Cơ chế biến đổi và threat model.
- Dữ liệu ngoài có thể liên kết để tái nhận dạng không?
- Những nhóm nhỏ hoặc thuộc tính hiếm có bị lộ không?
- Có bảng ánh xạ, key hay dữ liệu gốc còn giữ ở nơi khác không?
- Tập dữ liệu hoặc đầu ra thay đổi có làm tăng rủi ro không?

Một **tỷ lệ tái nhận dạng** đo trong tập thử hữu hạn không chứng minh dữ liệu không thể tái nhận dạng trong mọi bối cảnh. Cần ghi rõ giả định, đối tượng tấn công và giới hạn của phép thử.

## 18. Độ tin cậy của nguồn đo và chất lượng dữ liệu

Metric có thể được tính chính xác về toán học nhưng vẫn **sai về thực tế** nếu nguồn dữ liệu không đầy đủ hoặc được định nghĩa không nhất quán.

### 18.1. Những vấn đề cần kiểm

| Vấn đề | Ví dụ | Cách khắc phục |
| --- | --- | --- |
| **Thiếu bao phủ** | Chỉ biết hệ thống mới, không kiểm kê script export cũ. | Discovery, đối soát data inventory và nguồn phụ. |
| **Sai mẫu số** | Chỉ tính yêu cầu xóa đã đóng, bỏ qua backlog. | Chọn cohort đến hạn và báo tồn đọng riêng. |
| **Trễ cập nhật** | Vendor trả kết quả xử lý sau kỳ báo cáo. | Dùng trạng thái pending, ghi thời điểm chốt và điều chỉnh kỳ sau. |
| **Trùng lặp** | Một yêu cầu xóa tạo 5 tác vụ cho 5 hệ thống. | Phân biệt request-level và task-level metrics. |
| **Thay đổi định nghĩa** | Trước đây “đã xóa” là DB chính, nay là mọi đích. | Version hóa metric, chú thích điểm gãy xu hướng. |
| **Thử nghiệm lẫn production** | Sự kiện từ automated tests tăng tỷ lệ vi phạm. | Phân loại môi trường, không tùy ý loại dữ liệu thật. |
| **Missing data bị coi là đạt** | Dataset chưa kiểm bị gán compliant=true. | Phân biệt PASS / FAIL / UNKNOWN / NOT_APPLICABLE. |
| **Nguồn không đáng tin** | Một service tự khai đã kiểm quyền nhưng chưa test. | Chứng cứ kiểm thử độc lập, audit và owner review. |
| **Sai timezone/kỳ** | Các hệ thống ghi UTC và local time khác nhau. | Chuẩn hóa thời điểm, ghi rõ múi giờ/cohort. |

### 18.2. Theo dõi độ tin cậy cùng với metric chính

Dashboard có thể hiển thị:

- Kết quả chỉ số.
- **Tỷ lệ dữ liệu đủ để tính chỉ số**.
- **Số đối tượng UNKNOWN**.
- Thời điểm cập nhật cuối.
- Phiên bản định nghĩa metric.
- Mức phân tích đã được kiểm chứng và giới hạn quan sát.

Ví dụ “97% bài kiểm thử đạt trên **60% endpoint được kiểm kê**” là một phát biểu khác hẳn “97% hệ thống đã an toàn”.

## 19. Đo quyền riêng tư mà không xâm phạm quyền riêng tư

Đây là nguyên tắc rất quan trọng: **hệ thống privacy measurement tự nó cũng là hoạt động xử lý dữ liệu**. Nếu để chứng minh không theo dõi người dùng trái phép mà lại tạo một kho hành vi chi tiết mới, phép đo có thể phản tác dụng.

### 19.1. Nguyên tắc thu thập dữ liệu cho metric

1. **Bắt đầu từ quyết định cần ra:** có thể dùng số đếm thay vì danh sách định danh không?
2. **Thu metadata tối thiểu:** event type, system ID, category, status, timestamp theo độ hạt cần thiết.
3. **Tách metric aggregate khỏi dữ liệu điều tra:** dashboard cho nhiều người chỉ xem tổng hợp; bằng chứng chi tiết được bảo vệ và chỉ dùng khi cần.
4. **Dùng token tham chiếu hoặc ID phạm vi hẹp:** tránh ID chung nối dữ liệu hành vi xuyên sản phẩm.
5. **Giới hạn retention:** lưu chi tiết đủ cho kiểm chứng, không vô hạn.
6. **Áp dụng kiểm quyền và mục đích:** nhóm analytics không mặc nhiên xem toàn bộ DSAR ticket hoặc nội dung báo cáo sự cố.
7. **Bảo vệ nhóm nhỏ:** suppression, làm thô thời gian/nhóm hoặc hạn chế truy cập.
8. **Kiểm tra SDK và logging:** bản thân dashboard/metric collector không tự gửi URL chứa PII hoặc payload thô sang bên thứ ba.
9. **Định kỳ đánh giá lại:** khi thêm metric mới, phải kiểm xem luồng đo có thay đổi mục đích hoặc đối tác không.

### 19.2. Ví dụ sự kiện đo an toàn hơn

~~~json
{
  "metric_event": "privacy.control_test",
  "occurred_day": "2026-11-30",
  "component_code": "checkout-api",
  "control_code": "field_allowlist",
  "environment": "test",
  "result": "fail",
  "violating_field_category": "contact_identifier",
  "schema_version": "v3"
}
~~~

Bản ghi mẫu không có email, IP, họ tên hoặc raw payload. Tuy nhiên tên component và thời điểm vẫn có thể mang thông tin nội bộ cần bảo vệ; các giá trị phải được review theo mục đích và quyền truy cập.

Không lưu nguyên raw event vi phạm vào kho metric để tiện phân tích; có thể xử lý mẫu lỗi trong một kho chứng cứ riêng, giới hạn quyền và thời hạn theo nhu cầu điều tra.

## 20. Kiến trúc thu thập, tổng hợp và hành động

~~~mermaid
flowchart TD
    A["Data catalog / purpose registry"] --> C["Metric normalization"]
    B["Control tests / CI/CD"] --> C
    D["DSAR workflow / deletion jobs"] --> C
    E["Audit metadata / incident tracker"] --> C
    F["Vendor evidence / review records"] --> C
    C --> G["Data quality + scope checks"]
    G --> H[("Kho metric đã giảm dữ liệu")]
    H --> I["Dashboard theo vai trò"]
    H --> J["Cảnh báo / action tracker"]
    I --> K["Privacy + Security + Product review"]
    J --> K
    K --> L["Sửa control / giảm dữ liệu / bổ sung test"]
    L --> B
    L --> A
~~~

### 20.1. Không có một owner cho mọi metric

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| **Privacy/DPO hoặc đầu mối phù hợp** | Xác định mục tiêu quyền riêng tư, phạm vi nghĩa vụ, đánh giá diễn giải và chuyển cấp. |
| **Data Governance** | Data inventory, phân loại, retention, lineage và chất lượng nguồn. |
| **Engineering/SRE** | Instrumentation, kiểm chứng pipeline, test, điều tra lỗi và sửa hệ thống. |
| **Security** | Kiểm quyền, audit, sự cố, điều tra và biện pháp phòng ngừa. |
| **Product/UX** | Tính cần thiết của dữ liệu, trải nghiệm minh bạch/quyền lựa chọn và kết quả cải tiến. |
| **Vendor Management** | Inventory bên nhận, hợp đồng, xác nhận dữ liệu và khắc phục của nhà cung cấp. |
| **Leadership/Risk Owner** | Ưu tiên nguồn lực, chấp nhận rủi ro còn lại theo thẩm quyền và giám sát vấn đề kéo dài. |

Một metric phải có **người hiểu dữ liệu và người có thể hành động**; nếu không, dashboard chỉ là bảng màu không dẫn đến thay đổi.

## 21. Ví dụ SQL tính privacy metrics

Đây là ví dụ trên **dữ liệu giả có cấu trúc tối thiểu** để minh họa phương pháp. Cú pháp dùng phong cách PostgreSQL và có thể cần điều chỉnh theo DBMS.

### 21.1. Tỉ lệ test kiểm soát đạt

Giả sử bảng control_test_results có các trường: control_code, system_code, executed_at, result và test_run_id.

~~~sql
-- Đếm theo kết quả chạy kiểm soát trong kỳ.
-- Đây không phải tỷ lệ bao phủ toàn hệ thống.
SELECT
  control_code,
  COUNT(*) FILTER (WHERE result = 'pass') AS passed,
  COUNT(*) AS executed,
  ROUND(
    100.0 * COUNT(*) FILTER (WHERE result = 'pass')
    / NULLIF(COUNT(*), 0),
    2
  ) AS pass_rate_pct
FROM control_test_results
WHERE executed_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND executed_at <  TIMESTAMP '2026-12-01 00:00:00'
GROUP BY control_code;
~~~

**Lưu ý:** nếu một test thất bại được chạy lại nhiều lần và cuối cùng đạt, công thức trên đếm **mọi lần chạy**. Muốn đo tỷ lệ kiểm soát đã được chứng minh đạt theo phiên bản release, cần định nghĩa **latest validated run per control/release** và giữ số lỗi được phát hiện riêng. Không được chọn cách đếm làm kết quả đẹp hơn mà không nêu rõ.

### 21.2. DSAR tồn đọng quá hạn

Giả sử dsar_requests có request_ref, verified_at, due_at, completed_at, status, current_state và các trường metadata cần thiết.

~~~sql
-- Chụp số yêu cầu đủ điều kiện còn mở và đã quá hạn
-- tại thời điểm báo cáo, theo thời hạn áp dụng đã được xác định.
SELECT COUNT(*) AS overdue_open_requests
FROM dsar_requests
WHERE status = 'validated'
  AND completed_at IS NULL
  AND due_at < TIMESTAMP '2026-12-01 00:00:00';
~~~

Ở hệ thống thật, có thể cần thêm trạng thái được xử lý hợp lệ, thời gian điều chỉnh đã phê duyệt, yêu cầu hủy/trùng và nghĩa vụ cụ thể. **Không dùng một due_at mặc định cho mọi loại yêu cầu** nếu quy định và bối cảnh khác nhau.

### 21.3. Dataset chưa có quy tắc lưu giữ

~~~sql
SELECT
  COUNT(*) FILTER (
    WHERE retention_rule_ref IS NOT NULL
  ) AS governed_datasets,
  COUNT(*) AS in_scope_datasets
FROM data_catalog
WHERE contains_personal_data = TRUE
  AND lifecycle_status = 'active';
~~~

Câu truy vấn chỉ đo **coverage trong data_catalog**. Nếu catalog thiếu dataset, nó không thể phát hiện phần bị bỏ sót. Nên bổ sung đối soát qua hệ thống lưu trữ, dữ liệu thực tế hoặc owner review theo quy trình.

## 22. Dashboard minh họa: cách trình bày để không gây hiểu nhầm

Bảng dưới đây **hoàn toàn là số liệu giả định cho mục đích học tập**, không phải kết quả thực tế, mục tiêu pháp lý hay benchmark ngành.

| Metric | Ví dụ kỳ này | Chú thích cần đi kèm |
| --- | ---: | --- |
| Data flow đã gắn purpose và owner | 84/100 (84%) | Phạm vi là 100 flow đã được phát hiện và xác minh trong inventory. |
| API nhạy cảm được negative-test chéo tenant | 72/80 (90%) | 8 endpoint còn thiếu coverage, chưa thể coi an toàn. |
| Event kiểm tra đúng field allowlist | 9.985/10.000 (99,85%) | 15 event sai phải được phân loại mức nhạy cảm, không bỏ qua. |
| Yêu cầu quyền đang mở quá hạn | 7 | Tính theo due_at hợp lệ; báo thêm tuổi và loại yêu cầu. |
| Dataset có retention rule | 92/110 (83,6%) | Chỉ là quy tắc, không phải bằng chứng xóa đúng hạn. |
| Vendor có mapping field được review | 18/23 (78,3%) | Cần biết 5 bên còn lại nhận loại dữ liệu nào. |
| High-risk mitigation đã xác minh | 14/20 (70%) | 6 biện pháp còn mở cần owner và hạn. |
| Sự cố xác nhận tiết lộ dữ liệu | 0 | Không có nghĩa là rủi ro bằng 0; xem coverage của audit. |

### 22.1. Hiển thị chỉ số như thế nào?

- Đặt **tử số/mẫu số** cạnh phần trăm khi có thể.
- Thể hiện **trạng thái UNKNOWN** và điểm dữ liệu chưa bao phủ.
- Ghi **kỳ đo, thời điểm chốt, phiên bản định nghĩa và nguồn**.
- Gắn đường truy cập có phân quyền đến **bằng chứng và action**; không công khai raw data cho tất cả người xem.
- Dùng xu hướng để theo dõi cải tiến nhưng chú thích thay đổi phạm vi, sample và cách tính.
- Phân nhóm có ý nghĩa theo **hệ thống, mục đích, độ nhạy hoặc bên nhận**; tránh chia quá nhỏ khiến lộ thông tin cá nhân.

Một dashboard tốt cho người quản lý thấy **rủi ro nào cần quyết định**, còn kỹ sư truy cập được bằng chứng kỹ thuật phù hợp với nhiệm vụ.

## 23. Ngưỡng cảnh báo và mục tiêu: không dùng một số cho mọi bối cảnh

Cần phân biệt:

- **Legal/contractual requirement:** yêu cầu cụ thể theo văn bản hoặc thỏa thuận áp dụng, cần xác minh từ nguồn có thẩm quyền.
- **Policy threshold:** ngưỡng tổ chức tự thiết lập dựa trên risk appetite và mục đích.
- **Operational alert:** dấu hiệu cần kiểm tra, không tự động khẳng định vi phạm pháp luật.
- **Improvement target:** mức cải tiến có lộ trình và nguồn lực.

Ví dụ “không có field nhạy cảm ngoài allowlist trong outbound analytics” có thể được coi là điều kiện **fail release**. Trong khi “tăng data inventory coverage từ 75% lên 90% trong quý tới” là mục tiêu vận hành minh họa tùy tổ chức.

Một ngưỡng 99% cho truy cập đúng quyền có thể là **không đủ**, nếu 1% còn lại là quyền đọc chéo tenant. Đừng suy ra rằng sự cố nghiêm trọng được phép tồn tại chỉ vì tổng tỷ lệ cao.

### 23.1. Định nghĩa hành động theo mức tín hiệu

| Trạng thái | Ví dụ hành động |
| --- | --- |
| **Đạt và có bằng chứng** | Tiếp tục theo dõi, định kỳ thử lại. |
| **Đạt nhưng thiếu coverage** | Tăng kiểm tra, ghi giới hạn, không tuyên bố hoàn toàn an toàn. |
| **Vi phạm cảnh báo vận hành** | Mở ticket, xác minh nguồn và tác động, giao owner/hạn. |
| **Rủi ro quyền riêng tư cao hoặc tiết lộ nghiêm trọng** | Kích hoạt quy trình ứng phó, chặn luồng nếu cần, đánh giá tác động và nghĩa vụ áp dụng. |
| **Thay đổi metric definition** | Ghi version, tính lại baseline hợp lệ và chú thích dashboard. |

Một metric nên giúp kích hoạt **hành động phù hợp mức rủi ro**, không khuyến khích trì hoãn ghi nhận vấn đề để giữ biểu đồ xanh.

## 24. Chu trình cải tiến liên tục bằng privacy metrics

Có thể áp dụng vòng lặp:

1. **Plan:** chọn mục tiêu/rủi ro theo sản phẩm, người dùng và vòng đời dữ liệu; định nghĩa metric, owner và cách kiểm chứng.
2. **Do:** triển khai kiểm soát, thu nguồn dữ liệu tối thiểu, chạy test và đối soát.
3. **Check:** xem xu hướng, phân tích nguyên nhân, độ bao phủ, tác dụng phụ và rủi ro chưa quan sát.
4. **Act:** sửa schema, hạn chế quyền, cải tiến quy trình, bổ sung data inventory hoặc thay đổi nhà cung cấp.
5. **Verify again:** kiểm thử hồi quy sau thay đổi và cập nhật rủi ro còn lại.

### 24.1. Ví dụ từ tín hiệu đến hành động

Giả định tỷ lệ event vi phạm allowlist tăng sau một lần nâng cấp SDK:

- **Tín hiệu:** số field lạ mới xuất hiện ở traffic thuộc mục đích analytics.
- **Kiểm tra:** xác định phiên bản SDK, màn hình, collector và nơi nhận, phân loại field có chứa dữ liệu cá nhân không.
- **Cô lập:** tắt auto-capture hoặc chặn mapping vi phạm phía server/destination phù hợp.
- **Khắc phục:** sửa SDK wrapper, cập nhật registry schema và thêm regression tests.
- **Bảo vệ dữ liệu đã gửi:** kiểm raw events và bên nhận, đánh giá tác động nếu có dữ liệu cá nhân bị truyền không phù hợp.
- **Đo lại:** xác minh payload thực tế và tỷ lệ vi phạm sau triển khai.
- **Ngăn tái diễn:** đưa kiểm thử vào CI/CD và điều kiện phát hành SDK.

Cải tiến là **kiểm chứng sau hành động**, không phải chỉ đóng ticket khi code được merge.

## 25. Tình huống tổng hợp: privacy metrics cho nền tảng học trực tuyến

Một nền tảng phục vụ học viên và có thể có người dùng chưa thành niên. Hệ thống có tài khoản, lịch sử học, bài kiểm tra, SDK analytics, thông báo, kho báo cáo và nhà cung cấp cloud. Nhóm muốn dùng metrics để cải thiện quyền riêng tư.

### 25.1. Mô tả rủi ro

1. SDK có thể gửi URL hoặc nội dung câu trả lời sang analytics.
2. Một số nhóm hỗ trợ có quyền đọc hồ sơ học viên rộng hơn nhiệm vụ.
3. Yêu cầu xóa có thể chỉ xử lý database chính, bỏ qua báo cáo xuất và warehouse.
4. Quyền người đại diện cho người dùng chưa thành niên chưa được kiểm thử khi thay đổi trạng thái.
5. Số nhà cung cấp xử lý dữ liệu chưa được kiểm kê đầy đủ.
6. Báo cáo theo lớp rất nhỏ có thể tiết lộ tiến độ học của cá nhân.

### 25.2. Bộ metric tối thiểu đề xuất

| Metric | Nguồn | Owner | Hành động khi xấu |
| --- | --- | --- | --- |
| Tracking event allowlist pass | Collector + kiểm thử SDK | Engineering | Chặn field, kiểm nhà cung cấp và mở regression test. |
| Data purpose coverage | Data catalog + review | Privacy/Data Governance | Xác định owner/mục đích và loại luồng không cần. |
| Sensitive field authorization test | API integration tests | Security/Engineering | Sửa quyền từng hồ sơ, kiểm cache/export. |
| Subject-right propagation verification | DSAR workflow + data lineage | Privacy/Platform | Đối soát warehouse, vendor và các bản sao. |
| Vendor inventory/mapping coverage | Vendor registry + network destinations | Vendor Management | Review đích lạ và giảm chia sẻ. |
| Small-group report suppression coverage | Reporting tests | Data/Analytics | Gộp nhóm, hạn chế quyền xem và kiểm khả năng suy luận. |
| Caregiver/guardian authorization regression | Identity/API tests | Product/Engineering | Cập nhật quan hệ đại diện và test quyền theo thời gian. |
| High-risk mitigation closure | DPIA/PIA action tracker | Risk Owner | Ưu tiên biện pháp chưa xác minh trước release. |

### 25.3. Ví dụ ra quyết định theo kết quả đo

Nhóm đo được dữ liệu giả định:

- 100% tính năng có tài liệu privacy notice.
- 95% kiểm thử tracking hợp lệ; các ca lỗi có URL chứa thông tin bài làm.
- 80% yêu cầu xóa có xác nhận từ các đích thuộc phạm vi.
- 60% báo cáo theo nhóm nhỏ đã được review nguy cơ suy luận.

Mặc dù **notice coverage đạt 100%**, ba metric còn lại chỉ ra kiểm soát hoạt động chưa đạt. Ưu tiên cần xem xét **rò rỉ dữ liệu qua analytics**, **yêu cầu xóa chưa hoàn tất** và **rủi ro tiết lộ từ báo cáo nhóm nhỏ**, thay vì dành nguồn lực chỉ để tăng số thông báo đã xuất bản.

### 25.4. Privacy by Design cho chính hệ thống đo

Dashboard chỉ cần dữ liệu tổng hợp theo phiên bản SDK, loại kiểm soát và trạng thái. Không nên lưu danh sách tên học sinh, nội dung câu trả lời hoặc URL chứa ID để đếm lỗi. Chi tiết cần điều tra được giữ trong môi trường chứng cứ hạn chế, có retention và quyền riêng.

## 26. Những sai lầm phổ biến

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Dùng “không có breach” làm privacy KPI duy nhất | Không đo thu thập dư, quyền chủ thể hoặc rủi ro không phát hiện. | Kết hợp leading/lagging, lifecycle và coverage. |
| Đếm số chính sách, không đo thực thi | Có tài liệu nhưng không có bằng chứng hệ thống hoạt động. | Thêm control tests và kiểm chứng dữ liệu thực tế. |
| Chỉ báo cáo phần trăm, bỏ tử/mẫu số | Che quy mô, điểm thiếu và sai cohort. | Công khai numerator/denominator, phạm vi và thời điểm. |
| Không tính yêu cầu tồn đọng quá hạn | Tỉ lệ đúng hạn bị thổi phồng vì chỉ xét yêu cầu đã đóng. | Cohort đến hạn và backlog aging riêng. |
| Gộp UNKNOWN thành PASS | Hệ thống không kiểm chứng lại trông như an toàn. | Ghi UNKNOWN, độ bao phủ và kế hoạch kiểm tra. |
| Tối ưu chỉ số “consent acceptance” | Khuyến khích thiết kế ép đồng ý. | Đo quyền lựa chọn có ý nghĩa và gating chính xác. |
| Lấy số field làm mức rủi ro duy nhất | Bỏ qua dữ liệu nhạy cảm/ID bền vững và khả năng liên kết. | Phân loại trường, mục đích, độ nhạy và người nhận. |
| Dùng security metrics thay toàn bộ privacy | Mã hóa không giải quyết giới hạn mục đích, minh bạch hoặc xóa. | Bộ metric đa chiều theo vòng đời dữ liệu. |
| Giám sát bằng raw PII không cần | Tạo thêm kho dữ liệu nhạy cảm và rủi ro chia sẻ. | Aggregate, schema tối thiểu, phân quyền và retention. |
| So sánh kỳ đo khi định nghĩa đã đổi | Xu hướng không còn cùng nghĩa. | Version metric và chú thích khi tính lại baseline. |
| Chỉ đếm vendor có hợp đồng | Không biết field đã truyền, subprocessor hoặc xóa. | Đo data flow, field mapping và bằng chứng thực thi. |
| Tất cả KPI đều là “100%” | Che các rủi ro nghiêm trọng và mục tiêu không thực tế; thiếu thứ tự ưu tiên. | Thiết lập ngưỡng phù hợp từng rủi ro và điều kiện pháp lý. |
| Đóng remediation khi ticket xong | Bằng chứng kiểm chứng có thể chưa tồn tại. | Điều kiện hoàn tất dựa trên test và outcome. |
| Không có owner/hành động | Dashboard chỉ để báo cáo, không dẫn đến cải tiến. | Gắn owner, ngưỡng, SLA nội bộ và quy trình escalation. |
| Dùng điểm privacy tổng hợp che nhóm nhỏ | Tổn hại lớn với nhóm dễ bị tổn thương bị hòa vào trung bình. | Segment theo rủi ro, bảo vệ dữ liệu nhóm nhỏ, trình bày mức nghiêm trọng. |

## 27. Checklist khi bắt đầu xây privacy metrics

- [ ] Đã xác định mục tiêu quyền riêng tư, rủi ro và quyết định mà mỗi metric hỗ trợ.
- [ ] Có danh mục metric cân bằng thu thập, mục đích, minh bạch, quyền, chia sẻ, lưu giữ/xóa, DPIA và sự cố.
- [ ] Mỗi metric có owner, định nghĩa tử số/mẫu số, kỳ, nguồn dữ liệu và điều kiện loại trừ rõ.
- [ ] Đã phân biệt coverage, triển khai, hiệu quả và tác động thực tế.
- [ ] Mẫu số phản ánh đúng đối tượng thuộc phạm vi; không giấu trường hợp khó hoặc chưa đến hạn.
- [ ] Có cách báo UNKNOWN/không đủ dữ liệu; không mặc định thiếu bằng chứng là đạt.
- [ ] Nguồn đo có thể đối soát và được kiểm thử trên dữ liệu thật ở mức quyền phù hợp.
- [ ] Các metric về DSAR bao gồm tồn đọng, tuổi yêu cầu và hoàn tất xuyên hệ thống.
- [ ] Metric retention phân biệt policy coverage, enforcement và kiểm chứng xóa.
- [ ] Metric sharing kiểm dữ liệu thực sự đến bên nhận nào, không chỉ số hợp đồng.
- [ ] Theo dõi nhóm dữ liệu nhạy cảm và trẻ em theo mức rủi ro, không làm lộ nhóm nhỏ.
- [ ] Data collection phục vụ metric cũng đã được đánh giá minimization, mục đích, quyền truy cập và retention.
- [ ] Ngưỡng cảnh báo hoặc mục tiêu được xác định theo bối cảnh, không giả định là ngưỡng pháp lý chung.
- [ ] Có action tracker và tiêu chí kiểm chứng sau khắc phục.
- [ ] Dashboard ghi phạm vi, phiên bản định nghĩa, thời điểm cập nhật và giới hạn diễn giải.
- [ ] Có lịch đánh giá lại khi schema, SDK, mục đích, bên nhận hoặc mô hình xử lý thay đổi.

## 28. Câu hỏi tự kiểm tra

**Câu hỏi 1.** Một doanh nghiệp báo cáo “100% hệ thống có tài liệu retention”. Vì sao chỉ số này chưa chứng minh dữ liệu được xóa đúng hạn? Hãy đề xuất hai metric bổ sung.

*Gợi ý:* đo thực thi purge và xác minh bản sao.

**Câu hỏi 2.** Có 90 yêu cầu xóa được đóng đúng hạn trong 100 yêu cầu đã đóng, nhưng 20 yêu cầu khác vẫn quá hạn. Tại sao không nên tuyên bố “tỷ lệ tuân thủ là 90%” mà không giải thích cohort?

*Gợi ý:* mẫu số yêu cầu đã đóng khác với cohort đến hạn; cần công bố backlog.

**Câu hỏi 3.** Nhóm quảng cáo muốn dùng tỷ lệ người dùng nhấn “Đồng ý tracking” làm privacy KPI. Những hành vi tối ưu sai nào chỉ số này có thể khuyến khích?

*Gợi ý:* dark patterns, lựa chọn khó tìm, trạng thái không được tôn trọng.

**Câu hỏi 4.** Khi không có sự cố bảo mật nào được ghi nhận trong một năm, nhóm privacy có thể kết luận rủi ro thấp không?

*Gợi ý:* audit coverage, hệ thống phát hiện, các rủi ro về mục đích, chia sẻ và quyền chủ thể.

**Câu hỏi 5.** Một dashboard dùng user_id và URL chi tiết cho từng lần từ chối consent để tính metric. Có thể thiết kế phép đo ít xâm lấn hơn không?

*Gợi ý:* dùng số đếm theo loại quyết định, SDK và khoảng thời gian; tách kho điều tra nếu cần.

**Câu hỏi 6.** Tỉ lệ field allowlist đạt 99,9%, nhưng 0,1% còn lại chứa chẩn đoán sức khỏe. Vì sao không thể đánh giá kết quả chỉ theo phần trăm?

*Gợi ý:* độ nhạy, số người, đường phát tán và tác hại có thể xảy ra.

## 29. Bài tập thực hành: thiết kế bộ đo quyền riêng tư

Một ứng dụng hỗ trợ đặt lịch tư vấn có API, mobile SDK, bảng dữ liệu khách hàng, hệ thống gửi nhắc lịch, kho analytics, đối tác cloud và chức năng yêu cầu xóa. Nhóm sản phẩm chuẩn bị phát hành tính năng mới để đo chuyển đổi sau khi người dùng chọn thời điểm đặt lịch.

Hãy thực hiện:

1. Viết **năm rủi ro quyền riêng tư** cụ thể liên quan đến tracking, mục đích, quyền truy cập, lưu giữ/xóa và chia sẻ.
2. Đề xuất **tối thiểu tám privacy metrics**, trong đó có chỉ số leading, lagging, coverage và hiệu quả kiểm soát.
3. Với mỗi metric, ghi **tử số, mẫu số, kỳ đo, nguồn dữ liệu, owner và quyết định khi vượt ngưỡng**.
4. Xác định cách kiểm field allowlist thực tế tại SDK, collector và đối tác; không chỉ xem code phía mobile.
5. Thiết kế cohort cho yêu cầu xóa sao cho không bỏ sót yêu cầu còn mở quá hạn.
6. Phân biệt số dataset có retention policy với số dataset được xác minh đã xử lý dữ liệu quá hạn.
7. Chọn cách thể hiện metric không cần lưu tên, số điện thoại hay nguyên văn nội dung tư vấn trong kho dashboard.
8. Viết ít nhất **bốn giới hạn diễn giải** của các số đo bạn chọn.
9. Xây luồng **cảnh báo → điều tra → khắc phục → kiểm thử lại → đóng action**.
10. Mô tả cách so sánh hai kỳ đo nếu giữa hai kỳ, số lượng hệ thống trong inventory hoặc cách tính metric thay đổi.

**Tiêu chí hoàn thành:** bộ đo phải bao phủ được quyền riêng tư xuyên vòng đời dữ liệu, sử dụng công thức có thể kiểm chứng, hạn chế thu thập để phục vụ việc đo, và dẫn tới hành động có người chịu trách nhiệm thay vì chỉ tạo dashboard đẹp.

## 30. Kết luận

**Privacy metrics** là cách biến nguyên tắc quyền riêng tư thành **những câu hỏi có thể trả lời bằng bằng chứng**. Chúng cho biết tổ chức đã xác định được mục đích dữ liệu hay chưa, có đang thu quá nhiều không, quyền và lựa chọn của người dùng có thực thi được không, dữ liệu được chia sẻ/lưu giữ/xóa đúng phạm vi hay không và những rủi ro nào còn cần xử lý.

Không có một privacy score duy nhất chứng minh mọi thứ đều an toàn. Cách đo đáng tin cần **mục đích rõ, tử số/mẫu số đúng, dữ liệu nguồn đầy đủ, giới hạn diễn giải minh bạch, kiểm soát tác hại cho cá nhân và vòng cải tiến có hành động**. Quan trọng hơn, chính việc đo lường cũng phải tuân theo **Privacy by Design**: chỉ thu thập dữ liệu cần thiết, bảo vệ những gì lưu giữ và thường xuyên xác minh rằng biện pháp cải tiến thực sự giảm rủi ro.

