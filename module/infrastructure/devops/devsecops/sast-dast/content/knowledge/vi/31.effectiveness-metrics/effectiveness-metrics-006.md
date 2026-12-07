# Đo tỷ lệ ngoại lệ quá hạn và mức tuân thủ thời hạn xử lý

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích **ngoại lệ bảo mật (security exception)** là gì, vì sao ngoại lệ có thời hạn, và phân biệt nó với cảnh báo thô, false positive, suppression, chấp nhận rủi ro và việc đã sửa lỗ hổng.
- Thiết kế **vòng đời ngoại lệ** có người yêu cầu, người phê duyệt, phạm vi, rủi ro, biện pháp giảm thiểu, ngày hết hiệu lực, ngày xử lý và bằng chứng đóng.
- Đo hai chỉ số khác nhau: **tỷ lệ ngoại lệ còn mở đã hết thời hạn chấp nhận** và **mức tuân thủ thời hạn khắc phục**; tránh gộp hai đồng hồ này vào một tỷ lệ mơ hồ.
- Xác định đúng tử số, mẫu số, tập trường hợp đủ điều kiện, mốc thời gian, múi giờ và quy tắc xử lý ngoại lệ đang chờ duyệt, gia hạn, đóng, mở lại.
- Phân biệt **SLA tuân thủ theo tập có hạn đến hạn (due-date cohort)** với tỷ lệ đóng đúng hạn trong kỳ; giải thích sai lệch do chỉ chọn những việc đã đóng.
- Đọc bảng dữ liệu mẫu, tự tính tỷ lệ, phân tầng theo severity, team và tuổi tồn đọng, nhận diện những tín hiệu bị làm đẹp do thay đổi thời hạn hoặc xóa cảnh báo.
- Thiết kế dữ liệu sự kiện và truy vấn SQL minh họa để tính chỉ số có thể tái lập, xác minh tính toàn vẹn của từng ngoại lệ và truy vết lịch sử phê duyệt.
- Dùng kết quả SAST **Semgrep, CodeQL** và DAST **OWASP ZAP** để theo dõi remediation, ngoại lệ và CI/CD quality gates, mà không đánh đồng **scanner không còn báo** với **rủi ro đã xử lý**.
- Đề xuất dashboard, ngưỡng cảnh báo, quy tắc escalation, audit log và bài kiểm thử đánh bại các trường hợp “xanh giả”.

## 1. Bài toán đo lường trong DevSecOps

Module **DEVSECOPS_SAST_DAST** giúp phân biệt phân tích mã nguồn tĩnh (**SAST**) với kiểm thử động trên ứng dụng đang chạy (**DAST**), đọc và xác minh các phát hiện lỗ hổng, đồng thời tích hợp các công cụ như **Semgrep, CodeQL, OWASP ZAP** vào CI/CD. Khi quét liên tục, đội ngũ không thể chỉ đếm số cảnh báo: cần biết **rủi ro đã được khắc phục kịp thời hay đang được chấp nhận tạm thời đúng thẩm quyền**.

Ví dụ hệ thống báo cáo có một finding về khả năng đọc chéo dữ liệu khách hàng:

~~~text
Finding: SEC-142 — nghi vấn BOLA tại GET /api/reports/{id}
Nguồn: CodeQL + API integration/DAST test trên staging
Owner: team-reports
Severity theo quy trình triage: HIGH
Trạng thái: đã xác minh, chưa khắc phục
Kế hoạch: sửa kiểm tra owner/tenant trước khi đọc dữ liệu
Ngoại lệ tạm thời: chỉ cho phép có điều kiện trong môi trường xác định
~~~

Nếu nhóm không thể triển khai bản sửa ngay vì phụ thuộc hệ thống khác, họ có thể **đề nghị một ngoại lệ được phê duyệt**, có phạm vi, thời hạn và biện pháp giảm thiểu. Tuy nhiên, **ngoại lệ không xóa lỗ hổng** và không biến rủi ro thành an toàn. Khi thời hạn kết thúc mà finding còn tồn tại hoặc chưa được tái phê duyệt hợp lệ, trạng thái vận hành phải hiện rõ.

Một dashboard chỉ báo “tỷ lệ findings còn mở = 20%” không trả lời:

1. Có bao nhiêu **ngoại lệ đã hết hiệu lực** mà rủi ro vẫn chưa xử lý?
2. Bao nhiêu trường hợp **đến hạn phải khắc phục** nhưng đang trễ?
3. Nhóm có **đóng đúng hạn** các trường hợp đã đến hạn không?
4. Những trường hợp được gia hạn nhiều lần có bị ẩn khỏi chỉ số?
5. Dữ liệu được tính trên cùng công cụ, phạm vi dự án, risk policy và thời gian không?

### 1.1. Hai đồng hồ cần theo dõi song song

| Đồng hồ | Câu hỏi | Ví dụ |
|---|---|---|
| **Hiệu lực ngoại lệ** | Cho tới khi nào tổ chức còn chấp nhận rủi ro này với các điều kiện phê duyệt? | Ngoại lệ chỉ có hiệu lực tới hết ngày 03/12 |
| **Thời hạn xử lý** | Tới lúc nào finding hoặc hành động remediation phải hoàn thành và được xác minh? | Sửa và xác minh phải xong trước hết ngày 05/12 |

Đây có thể là **hai mốc khác nhau**. Một ngoại lệ đã hết hạn nhưng hạn sửa chưa tới vẫn phải được **escalate hoặc yêu cầu quyết định rủi ro mới**. Ngược lại, một ngoại lệ còn hiệu lực không có nghĩa nhóm được quyền bỏ qua thời hạn sửa đã cam kết.

### 1.2. Không coi “0 findings mới” là thành công

~~~mermaid
flowchart TD
    A[SAST/DAST finding] --> B[Triaging: trùng lặp, false positive hay rủi ro thật?]
    B --> C{Rủi ro cần xử lý?}
    C -->|Không, có bằng chứng| D[Đóng theo quy trình review]
    C -->|Có| E[Owner + SLA remediation]
    E --> F{Có cần ngoại lệ tạm thời?}
    F -->|Không| G[Fix + test + verification]
    F -->|Có| H[Risk acceptance được phê duyệt có thời hạn]
    H --> I[Giám sát điều kiện, expiry, due date]
    I --> J{Đã xử lý có bằng chứng?}
    J -->|Có| K[Close finding/exception với evidence]
    J -->|Chưa| L{Đã quá một trong các thời hạn?}
    L -->|Có| M[Overdue / expired, escalation, gate]
    L -->|Chưa| I
    M --> I
    G --> K
~~~

### 1.3. Phân biệt số đo hiệu quả với quyết định rủi ro

**Một chỉ số tốt** làm lộ điểm cần hành động; nó **không tự quyết định** việc có được release hay không. Có thể một ngoại lệ được phê duyệt đúng thời hạn nhưng bản thân rủi ro vẫn quá lớn để triển khai ở môi trường production. Ngược lại, một finding HIGH chưa xác minh không tự tương đương với một confirmed vulnerability. Quyết định cuối phải theo chính sách rủi ro, phạm vi triển khai và bằng chứng cụ thể.

## 2. Định nghĩa và phân loại ngoại lệ

### 2.1. Ngoại lệ bảo mật là gì?

Trong bài học này, một **security exception case** là bản ghi quản trị cho một **nghĩa vụ bảo mật chưa đáp ứng theo quy định** được phép trì hoãn hoặc xử lý khác trong **phạm vi có giới hạn** sau khi được người có thẩm quyền đánh giá và phê duyệt. Một case có thể liên kết một hoặc nhiều findings đã được khử trùng lặp, nhưng vẫn cần đủ thông tin để không che đi từng rủi ro.

Nội dung tối thiểu:

- **Finding/requirement** nào đang bị ảnh hưởng, đã được xác minh tới mức nào?
- **Tài sản, môi trường, nhánh/release, endpoint hoặc component** nào được bao phủ?
- **Rủi ro, tác động, lý do**, và ai sở hữu việc sửa?
- **Người yêu cầu và người phê duyệt độc lập** theo quy định là ai?
- **Biện pháp giảm thiểu tạm thời**, điều kiện giám sát và kế hoạch sửa là gì?
- **Ngày bắt đầu, ngày hết hiệu lực ngoại lệ, hạn xử lý**, và người cần được thông báo khi đến hạn?
- Những gì cần kiểm tra trước khi đóng case hoặc gia hạn?

### 2.2. Không gộp các trạng thái thành “ngoại lệ”

| Khái niệm | Ý nghĩa | Có nên đưa vào mẫu số ngoại lệ đã phê duyệt? |
|---|---|---|
| **Alert chưa triage** | Công cụ báo một khả năng | Không, phải đi qua review ban đầu |
| **Confirmed vulnerability** | Có bằng chứng đủ theo policy | Chỉ khi thực sự có case ngoại lệ liên kết |
| **False positive** | Cảnh báo không ứng với vấn đề theo bằng chứng | Không nên giả dạng ngoại lệ chấp nhận rủi ro |
| **Duplicate alert** | Nhiều tín hiệu cùng root cause | Gộp canonical finding có truy vết, tránh đếm trùng |
| **Risk acceptance / exception** | Chấp nhận tạm thời theo phạm vi, người duyệt và thời hạn | Có, khi trạng thái phê duyệt hợp lệ |
| **Suppression/ignore rule** | Ẩn hoặc không hiển thị một tín hiệu trong tool | Không tự chứng minh có ngoại lệ hợp lệ |
| **Remediated + verified** | Đã sửa và kiểm chứng theo yêu cầu | Đóng case, vẫn giữ lịch sử |
| **Pending exception request** | Đề nghị chưa được phê duyệt | Theo dõi riêng, **không được coi đang có hiệu lực** |
| **Rejected/revoked exception** | Ngoại lệ bị từ chối hoặc thu hồi | Không thuộc tập phê duyệt còn hiệu lực; rủi ro vẫn cần xử lý |

Một **Semgrep ignore** hoặc **CodeQL alert dismissal** không nên tự tạo một case ngoại lệ hợp lệ; cần workflow quản trị có evidence, owner, expiry và approval. Đối với **ZAP**, việc scanner không quét được private API do thiếu session cũng không phải lý do hợp lệ để miễn trừ remediation.

### 2.3. Vòng đời của một ngoại lệ có kiểm soát

~~~text
REQUESTED
  -> UNDER_REVIEW
  -> APPROVED_ACTIVE
     -> EXPIRING_SOON
     -> EXPIRED (nếu chưa đóng và hết hiệu lực)
     -> EXTENSION_REQUESTED
     -> EXTENDED (sau phê duyệt mới đúng thẩm quyền)
     -> CLOSED_VERIFIED (đã xử lý và có bằng chứng)

UNDER_REVIEW -> REJECTED
APPROVED_ACTIVE -> REVOKED (khi thay đổi rủi ro/điều kiện)
CLOSED_VERIFIED -> REOPENED (nếu phát hiện sửa chưa đạt)
~~~

Đây là **mô hình nghiệp vụ minh họa**, không phải enum bắt buộc của một hệ thống ticket. Một case có thể có đồng thời hai thuộc tính độc lập: *remediation open/closed* và *exception approval active/expired*. Khi triển khai, tốt hơn **tính nhãn expired từ thời điểm và lịch sử phê duyệt**, không chỉ dựa vào một trường trạng thái do người dùng tự sửa.

### 2.4. Những trường hợp cần tách tuyến phê duyệt

Không mọi lỗ hổng được phép ngoại lệ. Tổ chức có thể cấm hoặc hạn chế risk acceptance đối với rủi ro nhất định, như lộ dữ liệu cá nhân hàng loạt, bypass xác thực nghiêm trọng hoặc control bắt buộc theo quy định. Nếu ngoại lệ chỉ được phép **ở staging** thì nó **không tự hợp lệ ở production**.

Trong mọi trường hợp, quyền đề xuất khác quyền phê duyệt. **Owner không tự gia hạn ngoại lệ của mình** nếu policy đòi phê duyệt độc lập; việc gia hạn phải được ghi nhận trước thời điểm hết hiệu lực hoặc theo một quy trình xử lý quá hạn rõ.

## 3. Chuẩn hóa thời gian, phạm vi và trạng thái trước khi tính

### 3.1. Sáu mốc thời gian quan trọng

| Trường | Định nghĩa | Ví dụ |
|---|---|---|
| **first_detected_at** | Lần đầu hệ thống quan sát finding theo evidence/trace | 01/11 |
| **triage_confirmed_at** | Lần xác nhận rủi ro đủ điều kiện đưa vào SLA | 03/11 |
| **exception_approved_at** | Khi một phê duyệt hợp lệ có hiệu lực | 04/11 |
| **exception_valid_until** | Mốc kết thúc quyền chấp nhận rủi ro | Hết 03/12 |
| **remediation_due_at** | Mốc phải có fix và bằng chứng xác minh | Hết 05/12 |
| **resolved_verified_at** | Khi việc sửa được xác minh đạt theo policy | 04/12 hoặc chưa có |

Ngoài ra nên lưu **requested_at**, **approval_revoked_at**, **first_due_at**, **current_due_at**, **reopened_at**, thời điểm cập nhật owner/severity, và **snapshot_as_of** của báo cáo.

Không sử dụng **scanner first-seen** thay thế mặc định cho thời điểm bắt đầu SLA: rule mới được bật hôm nay có thể phát hiện một lỗ hổng đã có từ tháng trước. Chọn mốc SLA theo chính sách và ghi rõ mốc đó.

### 3.2. Một bản ghi case không thay được lịch sử sự kiện

Ví dụ một bản ghi có **due date hiện tại** 20/12 chưa đủ để biết ban đầu đã cam kết 05/12 hay không. Nếu muốn báo cáo gia hạn, số ngày trễ hoặc SLA theo kỳ, cần biết **ai đã sửa mốc, sửa khi nào, lý do, approval và mốc trước đó**.

~~~yaml
# Schema nghiệp vụ minh họa; không phải cấu hình native của Semgrep/CodeQL/ZAP.
case_id: EX-101
finding_ids: [SEC-142]
status: OPEN
asset: reports-api
environment: staging
owner_team: team-reports
risk_level: HIGH
approval:
  approved_by: security-risk-owner
  valid_through_local_date: "2026-12-03"
remediation:
  original_due_local_date: "2026-12-05"
  current_due_local_date: "2026-12-05"
  verified_closed_local_date: null
mitigations:
  - "Giới hạn endpoint trong môi trường test"
  - "Giám sát quyền truy cập và dùng dữ liệu giả"
evidence_refs:
  - "SEC-142-triage"
  - "staging-api-test-c120"
~~~

Trường **mitigations** là mô tả kiểm soát tạm thời; không có nghĩa nguy cơ đã hết. Các reference ở ví dụ là ký hiệu giả, không phải link thật.

### 3.3. Quy ước thời gian và ngưỡng

Trong bài tập số, sử dụng:

~~~text
Reporting time T: 00:00 ngày 08/12/2026, Asia/Ho_Chi_Minh
Reporting date: 08/12/2026
Một hạn ghi 05/12 có giá trị đến hết ngày 05/12 theo giờ địa phương.
Vào 00:00 ngày 06/12, hạn đó được coi đã qua.
Đóng cùng ngày hạn được coi đúng hạn trong bài tập.
~~~

Trong hệ thống thực, lưu thời điểm theo **UTC/timestamptz** và policy deadline cụ thể; chỉ chuyển sang múi giờ báo cáo để hiển thị, không so các chuỗi ngày theo locale. Xác định rõ boundary **nhỏ hơn T hay nhỏ hơn hoặc bằng T**, thời điểm cắt số liệu và lịch làm việc/ngày nghỉ khi SLA sử dụng *business days*.

Ví dụ:

- Hạn **2026-12-05 23:59:59+07** đã quá tại T = **2026-12-08 00:00+07**.
- Hạn **2026-12-08 23:59:59+07** chưa quá tại T.
- Nếu SLA là **5 ngày làm việc**, phải có lịch nghỉ và quy tắc đếm được phê duyệt; không thay bằng phép cộng 5 ngày lịch.

### 3.4. Chọn đơn vị đếm và phạm vi báo cáo

Ba lựa chọn thường gặp:

1. **Theo ngoại lệ (exception case)**: một dòng cho một đơn đề nghị/approval có phạm vi cố định.
2. **Theo canonical finding**: một lỗi thực có thể có nhiều alert/tool references; hữu ích để tránh nhân đôi rủi ro.
3. **Theo tài sản/release**: cùng lỗi ở nhiều asset hoặc môi trường có thể có phê duyệt khác nhau.

Không lấy số **alerts của Semgrep + CodeQL + ZAP** làm mẫu số ngoại lệ: một BOLA có thể xuất hiện ở cả ba nơi, hoặc một ZAP alert có nhiều request cùng root cause. Cần định nghĩa **case key**, dedup và scope rõ ràng.

Một ngoại lệ chỉ áp dụng cho **reports-api/staging** nhưng finding còn tồn tại ở production phải có trạng thái rủi ro riêng cho production. Đổi tên branch hoặc loại findings khỏi quét không được phép xóa lịch sử ngoại lệ tương ứng.

## 4. Định nghĩa tỷ lệ ngoại lệ quá hạn

### 4.1. Quy tắc bắt buộc: nói rõ ngoại lệ “quá hạn” theo đồng hồ nào

Trong thực tế, cụm **ngoại lệ quá hạn** có thể dùng để chỉ ít nhất hai sự kiện khác nhau:

- **Ngoại lệ hết hiệu lực** (*expired risk acceptance*): thời gian phê duyệt chấp nhận rủi ro kết thúc, nhưng nghĩa vụ/rủi ro trong phạm vi vẫn đang mở.
- **Việc xử lý liên quan ngoại lệ đã quá hạn** (*overdue remediation*): chưa sửa và xác minh tới hạn remediation, dù phê duyệt ngoại lệ còn hiệu lực hay đã hết.

Không nên trộn hai khái niệm nếu muốn báo cáo có thể kiểm toán. Bài học sử dụng **tỷ lệ ngoại lệ đã hết hiệu lực còn mở** làm thước đo chính về *ngoại lệ quá hạn*, và trình bày riêng **tỷ lệ remediation quá hạn**. Một tổ chức có thể chọn quy ước khác, nhưng phải công bố định nghĩa, dữ liệu và tên metric tương ứng.

### 4.2. Tập trường hợp đủ điều kiện

Tại một thời điểm chốt báo cáo **T**, gọi:

- **O(T)**: tập ngoại lệ **đã được phê duyệt ít nhất một lần**, thuộc phạm vi báo cáo, với nghĩa vụ remediation **chưa được đóng và xác minh** tại T, **không ở trạng thái revoked/rejected**. Đây là cohort của các approval còn hiệu lực hoặc đã hết hiệu lực tự nhiên.
- **X(T)**: tập con của O(T) có **approval_valid_until** đã qua tại T và **không có quyết định gia hạn hợp lệ mới** bao phủ T.
- **D(T)**: tập con của O(T) có **remediation_due_at** đã qua tại T và chưa có bằng chứng đóng đúng theo policy.

Các trường hợp **REQUESTED/UNDER_REVIEW** chưa được phê duyệt không thuộc O(T); chúng cần chỉ số **pending approval aging** riêng. Những case đã **REJECTED** hoặc **REVOKED** phải được theo dõi như rủi ro chưa có acceptance hợp lệ, không ẩn chúng bằng việc tính như một ngoại lệ “được duyệt”.

### 4.3. Công thức chính

\[
\text{Tỷ lệ ngoại lệ hết hiệu lực còn mở tại }T
=\frac{|X(T)|}{|O(T)|}\times100\%
\]

\[
\text{Tỷ lệ remediation quá hạn trong ngoại lệ còn mở}
=\frac{|D(T)|}{|O(T)|}\times100\%
\]

Nếu chỉ muốn đếm tất cả case có **một trong hai vấn đề**:

\[
\text{Tỷ lệ có ít nhất một cảnh báo quá hạn}
=\frac{|X(T)\cup D(T)|}{|O(T)|}\times100\%
\]

**Không cộng trực tiếp** hai tỷ lệ X và D vì nhiều case có thể vừa hết hiệu lực vừa trễ remediation. Dùng phép hợp tập để tránh đếm đôi.

### 4.4. Mẫu số bằng không không phải 0%

Nếu **O(T) = 0**, tỷ lệ không xác định: báo **N/A — không có ngoại lệ đã được phê duyệt còn mở**, không tự điền 0% rồi tuyên bố chính sách đạt. Có thể hiển thị tổng **0 case** bên cạnh trạng thái N/A.

Với dashboard, nên công bố **tử số/mẫu số** cùng phần trăm:

~~~text
Expired-open exceptions: 4 / 7 = 57.1%
Remediation-overdue exceptions: 4 / 7 = 57.1%
Either expired or remediation overdue: 5 / 7 = 71.4%
~~~

Các con số này sẽ được chứng minh từng dòng bằng bảng dữ liệu mẫu ở phần sau; đây không phải số liệu thực tế của một doanh nghiệp.

### 4.5. Ngoại lệ hết hiệu lực nhưng hạn sửa còn ở tương lai

Ví dụ:

~~~text
EX-03:
  Risk acceptance valid through 05/12
  Remediation due 09/12
  Open at reporting date 08/12
~~~

Tại T, **approval đã hết hiệu lực** nhưng **remediation chưa trễ**. Cần xin **gia hạn/chấp nhận rủi ro mới đúng thẩm quyền**, thu hồi điều kiện triển khai hoặc áp quyết định containment theo policy. Không thể xóa nhãn expired chỉ vì hạn sửa còn sau đó.

### 4.6. Ngược lại, còn phê duyệt nhưng đã trễ kế hoạch sửa

~~~text
EX-04:
  Risk acceptance valid through 20/12
  Remediation due 05/12
  Open at reporting date 08/12
~~~

Case này **chưa expired approval** nhưng **đã remediation overdue**. Nó cần escalation về kế hoạch xử lý và cập nhật risk owner; không được xem là tuân thủ remediation SLA chỉ vì giấy chấp nhận rủi ro vẫn có hiệu lực.

### 4.7. Ngoại lệ đang chờ duyệt: một chỉ số riêng

Đề nghị chưa được duyệt không được biến thành acceptance mặc định:

\[
\text{Pending approval vượt ngưỡng review}
=\frac{\text{Số request chưa duyệt vượt review due}}{\text{Tổng pending requests có review due}}\times100\%
\]

Trong trường hợp pending request không có thời hạn review rõ, cần **gắn due theo policy trước**, không loại im lặng khỏi dashboard. Việc chờ duyệt lâu có thể làm tăng thời gian tồn tại rủi ro mà chưa có ai chịu trách nhiệm chấp nhận.

### 4.8. Ngoại lệ bị thu hồi

Nếu approval bị **revoke** vì điều kiện mitigation không còn đúng, điều này không tương đương “expired naturally”. Nên có một flag **approval_invalid/revoked** riêng và cảnh báo tức thời. Nếu chính sách yêu cầu báo một tỷ lệ rộng về **uncovered open risk**, có thể đưa cả expired, revoked, pending-unapproved vào một metric bổ sung—nhưng phải:

1. Định nghĩa tập nguồn và quy tắc chống trùng.
2. Không gọi metric rộng này là *expired approved exceptions*.
3. Lưu lý do từng case để phân biệt tự hết hạn, vi phạm điều kiện và từ chối cấp phép.

## 5. Đo mức tuân thủ thời hạn xử lý

### 5.1. Xác định “xử lý xong” theo evidence

**Resolved** trong bài này là đã **khắc phục và xác minh** theo quy trình có thẩm quyền, không chỉ developer chuyển ticket sang Done. Ví dụ đối với một BOLA:

- Đã sửa kiểm soát owner/tenant trong code và deploy đúng bản.
- Có regression test dương/âm cho user được phép và user không được phép.
- Có kết quả chạy trên artifact/revision liên quan và reviewer chấp thuận.
- Không còn lỗ hổng trên các deployment trong phạm vi case hoặc có các case riêng cho deployment còn tồn tại.

Với SAST Semgrep/CodeQL, một finding biến khỏi scan có thể do **đổi rule, exclusion, thiếu source hoặc sửa code**. Với DAST ZAP, một alert biến mất có thể do **mất session, sai seed hoặc không vào được private endpoint**. Do đó **verified closure** cần evidence và scan-health đáng tin.

### 5.2. Tỷ lệ đóng đúng hạn trong kỳ — dễ hiểu nhưng có thiên lệch

Một metric thường dùng:

\[
\text{On-time trong những case đã đóng kỳ }P
=\frac{\text{Case đóng trong }P\text{ với }resolved\_at\le due\_at}
{\text{Tổng case đóng trong }P\text{ có hạn hợp lệ}}\times100\%
\]

Metric này trả lời: “Trong các case đóng kỳ này, bao nhiêu được đóng đúng hạn?” Tuy nhiên, nó **không nhìn thấy các case quá hạn vẫn đang mở**. Khi team chỉ đóng các việc dễ/đúng hạn mà bỏ những việc khó quá hạn trong backlog, tỷ lệ này có thể **đẹp giả**.

Vì vậy phải báo **open overdue backlog** và một metric SLA theo **due-date cohort**.

### 5.3. SLA compliance theo tập đến hạn

Chọn một kỳ báo cáo **P = [ngày bắt đầu, ngày kết thúc)** và chỉ đánh giá sau khi tất cả due trong kỳ đã chín hạn. Gọi:

- **C(P)**: tất cả case trong scope có hạn remediation hợp lệ **rơi trong kỳ P**, bao gồm cả case còn mở và case đóng muộn.
- **S(P)**: tập con C(P) được **verified closed không muộn hơn due_at**.

\[
\text{Mức tuân thủ thời hạn xử lý (due cohort)}
=\frac{|S(P)|}{|C(P)|}\times100\%
\]

Case vẫn **OPEN sau hạn** ở mẫu số và **không** ở tử số. Case đóng trễ cũng vẫn ở mẫu số, không ở tử số. Cách này không làm các nghĩa vụ quá hạn biến mất chỉ vì team chưa đóng chúng.

**Không đánh giá trọn một kỳ chưa qua hết hạn.** Ví dụ report ngày 05/12 mà kỳ là 01–31/12 sẽ có nhiều case chưa đến hạn; không được coi tất cả những case chưa đóng là vi phạm SLA.

### 5.4. SLA gốc hay SLA đã gia hạn?

Phải duy trì **ít nhất hai góc nhìn**:

| Metric | Deadline sử dụng | Mục đích |
|---|---|---|
| **Original SLA compliance** | Due theo policy/cam kết đầu tiên | Đo kỷ luật thực, không bị xóa trễ bằng đổi deadline |
| **Approved current SLA compliance** | Due sau quyết định gia hạn hợp lệ theo quy tắc | Đo việc đáp ứng kế hoạch đã được governance điều chỉnh |
| **Extension rate** | Số case phải gia hạn / case đủ điều kiện | Phát hiện xu hướng trì hoãn |
| **Late days vs original** | Chênh thời gian thực tế từ due đầu | Đo độ trễ tồn đọng |

Quy tắc gia hạn phải xác định rõ: **đã được duyệt trước hạn hay sau hạn**, có được thay đổi SLA hồi tố không, áp dụng cho finding/asset nào, và ai có quyền. Không sửa **original_due_at** để che miss cũ.

### 5.5. Gia hạn đã duyệt có làm một case cũ đúng hạn trở lại?

Không phải lúc nào cũng vậy. Ví dụ:

~~~text
Original due: 05/12
At 06/12: still OPEN, original SLA missed
On 07/12: approved extension to 15/12
At 08/12: current plan deadline not overdue
~~~

**Original SLA vẫn bị miss.** Metric kế hoạch sau gia hạn có thể cho thấy case **not currently overdue**, nhưng không được sửa lịch sử rằng case đã tuân thủ hạn 05/12. Báo cả **original breach**, **current plan status** và **extension event**.

### 5.6. Mức độ trễ và số ngày quá hạn

Một tỷ lệ đơn lẻ không phản ánh ngoại lệ trễ một ngày khác ngoại lệ trễ ba tháng:

~~~text
Open overdue days = max(0, reporting_time - original_due_time)
Closed late days = max(0, verified_closed_time - original_due_time)
~~~

Trong ví dụ dùng ngày trọn vẹn, có thể đếm số ngày lịch đã qua từ sau due date tới ngày báo cáo hoặc ngày đóng. Với hệ thống thực, dùng duration/định nghĩa business calendar rõ và tránh làm tròn kiểu có lợi tùy ý.

Các metric hữu ích: **p50/p90/p95 overdue age**, số case quá hạn **1–7, 8–30, trên 30 ngày**, tổng **risk-weighted overdue days** nếu policy định nghĩa trọng số, và **oldest critical exception**. Tuy nhiên không nên lấy trung bình làm thứ tự ưu tiên khi một case critical cực lâu có thể bị che bởi hàng trăm case nhỏ.

### 5.7. Quy tắc gắn severity và SLA

Ví dụ chính sách **giả định để học cách tính**, không phải tiêu chuẩn pháp lý hoặc SLA mặc định của một tổ chức:

| Severity sau triage | Hạn khắc phục ví dụ | Cấp cần phê duyệt ngoại lệ |
|---|---|---|
| CRITICAL | 3 ngày lịch | Security/risk executive theo policy |
| HIGH | 14 ngày lịch | Security risk owner |
| MEDIUM | 30 ngày lịch | Security owner và service owner |
| LOW | 90 ngày lịch | Delegated approver nếu được phép |

Trong thực tế, thời hạn có thể dựa trên **SLA theo giờ, ngày làm việc, loại dữ liệu, exposure, deployment và quy định**. Không sao chép bảng minh họa làm policy CI thực tế. Nếu severity được đổi, phải lưu **ai đổi, khi nào, bằng chứng** và SLA được tái tính ra sao, không tự thay lịch sử.

## 6. Ví dụ tính toán đầy đủ trên một tập dữ liệu

### 6.1. Định nghĩa bài tập và thời điểm chốt số

Giả sử hệ thống có **12 ngoại lệ đã từng được phê duyệt**, mỗi ngoại lệ gắn với một nghĩa vụ remediation không trùng, và thuộc cùng phạm vi báo cáo. Tại **00:00 ngày 08/12/2026**, giờ Việt Nam:

- **Open** nghĩa là finding/case chưa được đóng và xác minh ở thời điểm chốt số.
- **Closed** nghĩa là đã sửa và được xác minh vào ngày ghi ở cột Verified.
- **Approval tới** và **Remediation due** là **ngày cuối còn hiệu lực** (hết ngày theo giờ địa phương).
- Không case nào có gia hạn hoặc thu hồi trong bảng này; các ngày due là **hạn gốc**.
- Dấu **—** ở Verified nghĩa là chưa có bằng chứng đóng vào T.

| Case | Trạng thái tại T | Approval tới | Remediation due | Verified closed | Severity |
|---|---|---|---|---|---|
| EX-01 | OPEN | 03/12 | 04/12 | — | HIGH |
| EX-02 | OPEN | 21/12 | 15/12 | — | MEDIUM |
| EX-03 | OPEN | 05/12 | 09/12 | — | MEDIUM |
| EX-04 | OPEN | 20/12 | 05/12 | — | HIGH |
| EX-05 | OPEN | 01/12 | 06/12 | — | CRITICAL |
| EX-06 | OPEN | 12/12 | 10/12 | — | LOW |
| EX-07 | CLOSED | 12/12 | 05/12 | 04/12 | MEDIUM |
| EX-08 | CLOSED | 12/12 | 05/12 | 07/12 | HIGH |
| EX-09 | CLOSED | 12/12 | 06/12 | 06/12 | LOW |
| EX-10 | CLOSED | 03/12 | 06/12 | 02/12 | MEDIUM |
| EX-11 | OPEN | 03/12 | 07/12 | — | HIGH |
| EX-12 | CLOSED | 20/12 | 06/12 | 07/12 | MEDIUM |

**Bảng này chỉ là số liệu giả lập để học tính chỉ số.** Ví dụ EX-10 đã đóng trước khi approval hết hạn, nên không được đưa vào tồn đọng expired tại T.

### 6.2. Tính tỷ lệ ngoại lệ đã hết hiệu lực còn mở

Tập **O(T)** gồm 7 case:

~~~text
EX-01, EX-02, EX-03, EX-04, EX-05, EX-06, EX-11
~~~

Trong số đó, approval đã hết ngày hiệu lực trước T là:

~~~text
X(T) = {EX-01, EX-03, EX-05, EX-11}
|X(T)| = 4
~~~

Do vậy:

\[
\text{Expired open exception rate}=\frac{4}{7}\times100\%\approx57{,}1\%
\]

### 6.3. Tính remediation overdue rate

Trong 7 case còn mở, due đã qua trước T là:

~~~text
D(T) = {EX-01, EX-04, EX-05, EX-11}
|D(T)| = 4
~~~

\[
\text{Remediation overdue open rate}=\frac{4}{7}\times100\%\approx57{,}1\%
\]

Hai tỷ lệ bằng nhau trong ví dụ này **không có nghĩa bốn case cùng nhau**: EX-03 expired nhưng chưa quá hạn sửa; EX-04 quá hạn sửa nhưng approval còn hiệu lực.

### 6.4. Hợp tập không đếm trùng

~~~text
Expired X(T) = {01,03,05,11}
Overdue D(T) = {01,04,05,11}
Both         = {01,05,11}
Either       = {01,03,04,05,11}
~~~

Theo công thức hợp tập:

\[
|X\cup D|=|X|+|D|-|X\cap D|=4+4-3=5
\]

\[
\text{Either-condition alert rate}=\frac{5}{7}\times100\%\approx71{,}4\%
\]

Không cộng 57,1% + 57,1% rồi công bố “114,2% ngoại lệ quá hạn”; đó là lỗi mẫu số và đếm đôi.

### 6.5. Tính SLA compliance theo due-date cohort

Chọn kỳ **01/12 đến hết 07/12/2026**, tức khoảng ngày **[01/12, 08/12)**. Những case có remediation due trong kỳ:

~~~text
C(P) = {EX-01, EX-04, EX-05, EX-07, EX-08,
        EX-09, EX-10, EX-11, EX-12}
|C(P)| = 9
~~~

Đóng đúng hoặc trước hạn: **EX-07** (04 so với 05), **EX-09** (06 so với 06) và **EX-10** (02 so với 06). EX-08, EX-12 đóng muộn; EX-01, EX-04, EX-05, EX-11 vẫn mở.

\[
\text{Due-cohort SLA compliance}=\frac{3}{9}\times100\%=33{,}3\%
\]

**Còn mở nhưng quá hạn vẫn phải ở mẫu số.** Đây là lý do 33,3% phản ánh nghĩa vụ đến hạn tốt hơn việc chỉ đếm các ticket đã đóng.

### 6.6. Tính on-time trong nhóm đã đóng

Có 5 case CLOSED tại T, gồm EX-07, 08, 09, 10, 12. Trong đó 3 đóng đúng hạn:

\[
\text{Closed-only on-time rate}=\frac{3}{5}\times100\%=60\%
\]

So sánh:

| Chỉ số | Kết quả | Ý nghĩa |
|---|---:|---|
| Expired approved exceptions đang mở | 4/7 = **57,1%** | Số approval đã hết hạn nhưng rủi ro chưa đóng |
| Remediation overdue đang mở | 4/7 = **57,1%** | Số nghĩa vụ sửa đang trễ |
| Ít nhất một cảnh báo trong hai nhóm | 5/7 = **71,4%** | Số case cần hành động vì một trong hai đồng hồ |
| SLA compliance của due cohort | 3/9 = **33,3%** | Các nghĩa vụ đến hạn đã hoàn thành đúng hạn |
| Closed-only on-time | 3/5 = **60%** | Tỷ lệ đúng hạn **chỉ trong nhóm đã đóng** |

Nếu dashboard chỉ hiển thị **60%**, nó bỏ qua 4 case đã đến hạn nhưng chưa đóng. Không được dùng 60% thay 33,3% mà không giải thích rằng **mẫu số khác**.

### 6.7. Ưu tiên xử lý từ bảng dữ liệu

Không xếp hạng chỉ theo số ngày trễ: **EX-05** có severity CRITICAL, vừa expired approval vừa trễ remediation, có thể cần escalation cao hơn EX-01 dù số ngày trễ ít hơn. Ngược lại, cần biết exposure, active exploitation và mitigating controls trước khi ưu tiên cuối cùng.

Một thứ tự hành động hợp lý theo policy có thể là:

1. Escalate các case **không còn risk acceptance hợp lệ**, đặc biệt EX-05.
2. Xem case quá hạn remediation nhưng còn approval (EX-04) và cập nhật kế hoạch xử lý.
3. Theo dõi EX-03 đã expired approval nhưng due sửa chưa đến, quyết định có cần containment/gia hạn không.
4. Kiểm tra EX-02 và EX-06 về khả năng đáp ứng hạn sắp tới.
5. Giữ các case CLOSED trong lịch sử để phân tích SLA, không xóa khỏi cohort.

## 7. Những bẫy khi diễn giải tỷ lệ và so sánh theo thời gian

### 7.1. Tỷ lệ tồn đọng có thể giảm dù không sửa case nào

Giả sử:

~~~text
Tuần A:  4 expired / 7 open approved exceptions = 57,1%
Tuần B:  4 expired / 20 open approved exceptions = 20,0%
~~~

Tỷ lệ ở tuần B giảm, nhưng **số case expired tuyệt đối vẫn là 4**. Nếu 13 ngoại lệ mới còn xa ngày hết hạn được thêm, mẫu số tăng đã làm phần trăm đẹp lên mà **không xử lý một rủi ro quá hạn nào**.

Vì vậy luôn hiển thị **numerator, denominator, phần trăm, xu hướng số lượng và severity mix**. Đối với nguy cơ HIGH/CRITICAL, số lượng tuyệt đối thường quan trọng hơn một tỷ lệ đẹp.

### 7.2. Nợ rủi ro có thể chuyển từ expired sang renewed

Một ngoại lệ được gia hạn trước hoặc sau khi hết hiệu lực có thể **không còn nằm trong X(T)** tại snapshot mới. Điều này không chứng minh finding đã được sửa.

~~~text
EX-01 on 08/12: expired, open
EX-01 on 09/12: approved extension through 31/12, still open
Expired count decreases by 1
Verified fixes added: 0
~~~

Dashboard phải có một trục khác: **số lần gia hạn, ngày trễ gốc, tổng tuổi finding, số ngày risk acceptance, lý do gia hạn và mức độ tiến triển remediation**. Nếu không, việc gia hạn liên tục trở thành cách quản lý số liệu thay vì quản lý rủi ro.

### 7.3. “Stop the clock” phải là chính sách công khai

Một số tổ chức cho phép tạm dừng tính SLA khi:

- Chờ bản vá từ vendor và đã có mitigation được phê duyệt;
- Môi trường không thể kiểm chứng do sự cố được ghi nhận;
- Một yêu cầu bảo mật chính thức được phân loại lại và owner độc lập xác nhận.

Không tự trừ thời gian chờ khỏi SLA chỉ vì ticket có nhãn **BLOCKED**. Nếu có cơ chế pause, cần lưu **pause_started_at, pause_ended_at, reason, approver, eligible categories** và chỉ tính theo policy được duyệt. Bên cạnh **adjusted SLA**, vẫn nên hiển thị **calendar age/original due breach** để tránh che kéo dài rủi ro.

### 7.4. Các tập cohort khác nhau không được so trực tiếp

| Tập báo cáo | Câu hỏi trả lời | Điểm cần cảnh giác |
|---|---|---|
| **Open at snapshot** | Hiện còn bao nhiêu ngoại lệ overdue/expired? | Nhạy với inflow và đóng case |
| **Due in period** | Trong các nghĩa vụ có hạn ở kỳ này, bao nhiêu đạt SLA? | Cần kỳ đã chín hạn |
| **Closed in period** | Trong các case đóng trong kỳ, bao nhiêu đúng hạn? | Không bao gồm việc còn mở |
| **Created in period** | Các case phát sinh trong kỳ được xử lý thế nào theo thời gian? | Nhiều case chưa đến hạn, right-censored |
| **Approved in period** | Ngoại lệ mới được phê duyệt có chất lượng/phạm vi gì? | Không đo riêng tồn đọng cũ |

Khi trình bày xu hướng, mỗi đường biểu đồ phải dùng **cùng công thức, cùng scope và cùng cách xử lý thay đổi policy**. Nếu chuyển từ closed cohort sang due cohort, thay đổi methodology phải được chú thích như **khởi tạo lại chuỗi**, không vẽ thành một mức cải thiện đột ngột.

### 7.5. Right-censoring và dữ liệu chưa đủ chín hạn

Một finding được tạo hôm qua, due sau 14 ngày, đang OPEN **chưa vi phạm** SLA. Không được chấm nó là “đúng hạn” hoặc “trễ” trong due cohort đã hoàn tất vì kỳ hạn chưa tới.

Khi so các nhóm finding mới phát sinh, có thể dùng **age bands**, tỷ lệ đang open, và phân tích thời gian xử lý có xử lý kiểm duyệt phải (*right-censoring*) nếu đội ngũ có năng lực thống kê. Tránh tính **mean time to remediate (MTTR)** chỉ trên case đã closed rồi kết luận backlog không có vấn đề: các case lâu nhất vẫn open nên chưa nằm trong mẫu.

### 7.6. Phân tầng severity, team và deployment

Một dashboard tổng có thể che rằng nhóm CRITICAL đang quá hạn:

| Phân khúc | Open approved | Expired | Tỷ lệ |
|---|---:|---:|---:|
| CRITICAL | 2 | 2 | 100% |
| HIGH | 8 | 3 | 37,5% |
| MEDIUM | 25 | 4 | 16% |
| LOW | 65 | 1 | 1,5% |
| **Tổng** | **100** | **10** | **10%** |

Mặc dù tổng chỉ 10%, **2/2 critical hết hiệu lực** là tín hiệu cần escalation. Nên cắt theo **severity, owner team, asset criticality, internet exposure, môi trường, loại control và tuổi trễ**; không phân mảnh đến mức mẫu số chỉ có một case rồi so xếp hạng các đội một cách thiếu ngữ cảnh.

### 7.7. Sự kiện đổi owner và sửa SLA

Nếu finding được chuyển owner từ team A sang B sau khi quá hạn, cần quyết định rõ **gán trách nhiệm theo owner hiện tại hay owner tại thời điểm due**. Hai cách phục vụ mục đích khác nhau:

- **Owner hiện tại** phục vụ hành động tiếp theo.
- **Owner tại thời điểm due** phục vụ audit về việc tuân thủ cam kết.

Không được chuyển case qua lại để “xóa” lịch sử trễ khỏi dashboard. Lưu change history và công bố cách tính trong báo cáo.

### 7.8. Những trường hợp không được tự loại khỏi mẫu số

- Ngoại lệ đã vượt hạn rồi được gia hạn **hồi tố** không thể xóa vi phạm original SLA.
- Ticket còn mở nhưng scanner hiện không báo do bị **exclude** không được tự coi đã sửa.
- Case có trạng thái **Blocked by vendor** không được tự pause nếu policy không cho.
- Case đang chờ xác minh sau khi merge code chưa đạt trạng thái **verified closed**.
- Case reopened do regression cần quy tắc xử lý lịch sử, không tạo thêm nhiều bản ghi trùng không kiểm soát.
- Exception đã hết hiệu lực nhưng có request gia hạn **chưa duyệt** vẫn là expired, trừ khi chính sách quy định một điều kiện chuyển tiếp rõ ràng.

## 8. Dữ liệu nguồn và phép tính tái lập

### 8.1. Mô hình event và snapshot

Để tính đúng lịch sử, nên lưu **append-only event log** hoặc một cơ chế audit tương đương:

~~~text
CASE_CREATED
FINDING_CONFIRMED
OWNER_ASSIGNED
REMEDIATION_DUE_SET
EXCEPTION_REQUESTED
EXCEPTION_APPROVED
EXCEPTION_EXTENDED
EXCEPTION_EXPIRED (derived event/alert)
EXCEPTION_REVOKED
FIX_SUBMITTED
FIX_VERIFIED
CASE_CLOSED
CASE_REOPENED
~~~

Mỗi event cần **case_id, occurred_at, recorded_at, actor, event_type, before/after values, approval evidence reference, source revision và event ID**. Sự kiện *derived* từ thời gian có thể được tính thay vì lưu, nhưng việc phát thông báo phải có dấu vết. Nếu dữ liệu đến muộn, snapshot lịch sử cần được **restatement có version**, không lặng lẽ sửa một bảng cũ.

### 8.2. Những trường dữ liệu tối thiểu

| Field | Vai trò |
|---|---|
| case_id | Khóa định danh bền vững cho ngoại lệ |
| canonical_finding_id / finding_refs | Liên kết Semgrep/CodeQL/ZAP và trường hợp khử trùng |
| asset, environment, release_scope | Phạm vi approval và quy trách nhiệm |
| risk_level, risk_policy_version | Severity/rule đang áp dụng, lưu lịch sử thay đổi |
| approval_state, approved_by | Chỉ có phê duyệt hợp lệ mới được coi là acceptance |
| approval_valid_until | Mốc hết hiệu lực, có lịch sử gia hạn |
| original_remediation_due_at | Due gốc không bị ghi đè |
| approved_current_due_at | Due mới nếu đã có phê duyệt đúng quy trình |
| verified_closed_at | Mốc có đủ evidence xác minh fix |
| reopened_at, revocation_at | Điều chỉnh trạng thái dựa trên sự kiện |
| owner_team, owner_at_due | Đầu mối hành động và audit |
| evidence_refs, remediation_sha | Truy vết việc sửa và kiểm chứng |
| snapshot_as_of, extraction_version | Đảm bảo phép tính tái lập được |

Không lưu **mật khẩu, bearer token, cookie session hoặc dữ liệu khách hàng** trong record metric. Báo cáo chỉ cần **references tới bằng chứng có phân quyền**.

### 8.3. Khóa, sự kiện và chống đếm đôi

Nếu một finding SEC-142 được phát hiện bởi:

~~~text
Semgrep: rule spring.authz.missing-owner-check
CodeQL: query object-access-control review
ZAP/API integration: MEMBER_B receives RPT-A
~~~

Chúng có thể cùng liên kết tới **một canonical vulnerability** và **một exception case**, miễn là **scope, root cause, owner và rủi ro được chấp nhận** tương đồng. Không tự gộp hai lỗ hổng khác tenant hoặc release chỉ vì cùng CVE/CWE/rule.

Những lần chạy scanner lặp lại trên commit khác cũng không được tạo thêm “ngoại lệ mới” cho cùng nghĩa vụ còn tồn tại. Dùng **fingerprint + triage + evidence**, không chỉ một chuỗi URL/line number làm khóa duy nhất.

### 8.4. Bảng snapshot mô phỏng cho SQL

Giả sử pipeline ETL đã tạo **một dòng/case tại mỗi report_date** trong bảng logic **exception_case_snapshot**:

~~~text
report_date DATE
case_id TEXT
in_metric_scope BOOLEAN
approved_once BOOLEAN
case_state TEXT               -- OPEN or CLOSED
approval_valid_through DATE   -- last valid local day
original_due_date DATE       -- last allowable remediation day
verified_closed_date DATE    -- NULL when not verified
owner_team TEXT
risk_level TEXT
policy_version TEXT
~~~

Ví dụ này không mô tả cấu trúc bảng thực của Semgrep, CodeQL, ZAP, PostgreSQL hay ticket system nào. **Snapshot phải được tái dựng từ event history với quyền/phạm vi đúng**; đừng tạo bảng trực tiếp từ những field mutable rồi giả định lịch sử nguyên vẹn.

### 8.5. SQL minh họa: ngoại lệ quá hạn ở một snapshot

Với **PostgreSQL** và những cột như trên, truy vấn minh họa:

~~~sql
WITH open_approved AS (
    SELECT case_id, approval_valid_through, original_due_date
    FROM exception_case_snapshot
    WHERE report_date = DATE '2026-12-08'
      AND in_metric_scope = TRUE
      AND approved_once = TRUE
      AND case_state = 'OPEN'
)
SELECT
    COUNT(*) AS open_cases,
    COUNT(*) FILTER (
        WHERE approval_valid_through < DATE '2026-12-08'
    ) AS approval_expired_open,
    COUNT(*) FILTER (
        WHERE original_due_date < DATE '2026-12-08'
    ) AS remediation_overdue_open,
    COUNT(*) FILTER (
        WHERE approval_valid_through < DATE '2026-12-08'
           OR original_due_date < DATE '2026-12-08'
    ) AS either_overdue_open,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE approval_valid_through < DATE '2026-12-08'
        ) / NULLIF(COUNT(*), 0), 1
    ) AS expired_rate_pct
FROM open_approved;
~~~

Với bộ dữ liệu mục 6, kết quả mong đợi là:

~~~text
open_cases=7
approval_expired_open=4
remediation_overdue_open=4
either_overdue_open=5
expired_rate_pct=57.1
~~~

**Giả định:** Dữ liệu đã đảm bảo một row/case/snapshot; các case approved_once có **last valid approval** được áp từ event history, **không có gia hạn, rejected hay revoked** trong dữ liệu mẫu. Đối với dữ liệu thật, phải thêm bộ lọc approval state để loại revoked/rejected khỏi mẫu số này và theo dõi chúng trong chỉ số **uncovered risk** riêng. NULL approval/due không bị coi là “chưa quá hạn an toàn”: phải **kiểm tra missing dates và missing approval record**, đưa vào data-quality exception thay vì để NULL lặng lẽ trôi khỏi tử số.

### 8.6. SQL minh họa: compliance theo hạn đến kỳ

~~~sql
WITH matured_due_cases AS (
    SELECT
        case_id,
        case_state,
        original_due_date,
        verified_closed_date
    FROM exception_case_snapshot
    WHERE report_date = DATE '2026-12-08'
      AND in_metric_scope = TRUE
      AND approved_once = TRUE
      AND original_due_date >= DATE '2026-12-01'
      AND original_due_date <  DATE '2026-12-08'
)
SELECT
    COUNT(*) AS due_cases,
    COUNT(*) FILTER (
        WHERE case_state = 'CLOSED'
          AND verified_closed_date <= original_due_date
    ) AS verified_on_time,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE case_state = 'CLOSED'
              AND verified_closed_date <= original_due_date
        ) / NULLIF(COUNT(*), 0), 1
    ) AS due_cohort_sla_pct
FROM matured_due_cases;
~~~

Kết quả mong đợi: **due_cases = 9, verified_on_time = 3, due_cohort_sla_pct = 33,3**.

Điều quan trọng là **không đặt điều kiện WHERE case_state = CLOSED** trước khi tính cohort, vì nó sẽ loại các trường hợp chưa xử lý khỏi mẫu số.

### 8.7. SQL minh họa: tỷ lệ đóng đúng hạn chỉ trong các case đã đóng

Để so sánh khái niệm khác:

~~~sql
SELECT
    COUNT(*) AS closed_cases,
    COUNT(*) FILTER (
        WHERE verified_closed_date <= original_due_date
    ) AS closed_on_time,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE verified_closed_date <= original_due_date
        ) / NULLIF(COUNT(*), 0), 1
    ) AS closed_only_on_time_pct
FROM exception_case_snapshot
WHERE report_date = DATE '2026-12-08'
  AND in_metric_scope = TRUE
  AND approved_once = TRUE
  AND case_state = 'CLOSED'
  AND verified_closed_date IS NOT NULL;
~~~

Kết quả theo bảng: **5 closed, 3 on-time, 60%**. Query này lấy nhóm *đã đóng tính đến snapshot*, **không tự là “đóng trong riêng kỳ 01–07/12”** nếu dữ liệu lớn có case đóng từ trước; muốn metric theo kỳ phải thêm bộ lọc verified_closed_date trong kỳ.

### 8.8. SQL không thay thế kiểm định nghiệp vụ

Các truy vấn trên cố ý đơn giản để thấy công thức. Trên hệ thống thực cần thêm:

- **As-of reconstruction:** case bị đóng rồi mở lại phải xác định chính xác trạng thái tại T; không lấy trạng thái mới nhất để viết lại báo cáo cũ.
- **Revisions của due:** original/current due và approval events cần tách, kèm chính sách về gia hạn và pause.
- **One row/case:** kiểm tra uniqueness để một case có ba scan refs không bị đếm thành ba.
- **Policy-specific scope:** loại case không cùng đối tượng đo theo tiêu chí được duyệt, không theo tiện lợi.
- **Data integrity:** mốc ngày thiếu, resolution trước detection, approval không có người duyệt, ngày ngược thứ tự, duplicate event ID và ticket không có owner.
- **Timezone và precision:** lưu timestamp thật, chuyển sang local chỉ theo rule; ngày cuối hiệu lực phải được tính nhất quán.
- **Historical restatement:** log dữ liệu sửa sau khi report công bố, có dataset/report version và lý do.

Ví dụ nếu **verified_closed_date là NULL**, PostgreSQL sẽ không đếm vào điều kiện so sánh; đó là hợp lý cho một case chưa đóng nhưng có thể che lỗi **đóng thiếu bằng chứng**. Vì vậy phải chạy **data quality test** trước truy vấn chứ không để SQL tự quyết tính hợp lệ của ticket.

### 8.9. Kiểm thử dữ liệu trước khi phát dashboard

Một bộ assertion logic (không phải YAML chạy được):

~~~yaml
# TEST DATA CONTRACT MINH HỌA.
assertions:
  - "Exactly one latest snapshot row per (report_date, case_id)"
  - "Every approved exception has approval actor and validity dates"
  - "Every case in remediation SLA cohort has original_due"
  - "Closed requires verified_closed_date and evidence reference"
  - "Reopened does not erase previous closure history"
  - "Due/approval extension requires event, reviewer and reason"
  - "No risk case is hidden solely by SAST suppression/DAST coverage gap"
  - "Severity and asset scope match approved reporting policy"
on_contract_failure: "HOLD_METRICS_PUBLICATION"
~~~

Đây là **mô hình kiểm định dữ liệu**, không phải cấu hình native của bất kỳ scanner nào. Nếu kiểm định thất bại, công bố **DATA_INCOMPLETE** cùng các lý do, không phát một tỷ lệ “0% quá hạn” do thiếu hàng.

## 9. Tổ chức dashboard đo lường và cảnh báo

### 9.1. Ba lớp trên cùng màn hình

Một dashboard có ích nên chia:

**Lớp 1 — Hiện trạng tại T:**

- Open approved exceptions (mẫu số và số tuyệt đối).
- Approval expired-open exceptions, tỷ lệ %.
- Remediation overdue-open cases, tỷ lệ %.
- Cases có ít nhất một cảnh báo hạn, phân nhóm CRITICAL/HIGH.
- Pending unapproved/REVOKED cases tách riêng.

**Lớp 2 — Tuân thủ theo kỳ:**

- Due cohort size và on-time count.
- Original SLA compliance, current approved plan compliance.
- Closed-only on-time (chỉ phụ trợ, ghi rõ cohort).
- Extension count, late days, số case reopened.

**Lớp 3 — Chất lượng dữ liệu và hiệu quả quét:**

- Cases thiếu owner/due/approval/verified evidence.
- Coverage của Semgrep/CodeQL/ZAP theo đúng code/asset/revision.
- DAST blocked authentication/scope và SAST scanner health errors.
- Nguồn cập nhật, cutoff time, policy version và mức tin cậy.

### 9.2. Ví dụ dashboard dạng bảng

| Metric (ví dụ) | Giá trị | Diễn giải |
|---|---:|---|
| Open approved exceptions | 7 | Mẫu số open exception tại T |
| Approval expired-open | 4/7 — **57,1%** | Cần action về acceptance validity |
| Remediation overdue-open | 4/7 — **57,1%** | Cần action về kế hoạch sửa |
| Either expired or overdue | 5/7 — **71,4%** | Không cộng hai loại |
| Due-cohort original SLA | 3/9 — **33,3%** | Toàn bộ nghĩa vụ đến hạn trong kỳ |
| Closed-only on-time | 3/5 — **60%** | Chỉ những case đã đóng |
| Pending approval cases | Chưa có trong dữ liệu ví dụ | Phải báo NOT_MEASURED, không tự điền 0 |
| Data-quality status | Assumed valid in lab | Trong production phải chạy assertions thật |

Đối với dữ liệu chưa có trong ví dụ, dùng **NOT_MEASURED / N/A**; không tạo số 0 để bảng đẹp.

### 9.3. Thiết kế đồ thị không che severity

Nên có ít nhất:

1. **Trend số lượng và tỷ lệ** expired/overdue cùng trên các kỳ snapshot nhất quán.
2. **Stacked age buckets** cho open overdue: 1–7, 8–30, hơn 30 ngày.
3. **SLA due-cohort trend** theo kỳ (tuần/tháng), luôn hiển thị sample size.
4. **Breakdown theo severity và owner**, có drill-down case/evidence refs.
5. **Extension volume** theo first/second/repeated renewal.
6. **Data-health panel** tách khỏi performance metrics.

Không dùng biểu đồ với trục tung bị cắt hoặc màu chỉ ra “tốt” nếu không có policy threshold rõ. Khi đổi phương pháp tính, phải đánh dấu **break in series**.

### 9.4. Hành động đi cùng từng chỉ số

| Điều kiện | Người nhận | Hành động phù hợp |
|---|---|---|
| Ngoại lệ sắp hết hiệu lực | Owner + risk approver | Xác minh fix status, chuẩn bị quyết định đúng hạn |
| Ngoại lệ đã hết hiệu lực | Security governance + owner | Escalate, xác nhận mitigation và quyền triển khai |
| Remediation due vừa trễ | Engineering owner | Đánh giá blocker, lập kế hoạch xử lý, lưu original breach |
| Critical đã hết hiệu lực | Risk executive theo policy | Xem containment/release restriction tức thời |
| Gia hạn lặp nhiều lần | Risk review board | Review root cause, không coi renewal là fix |
| Thiếu due/approval evidence | Data steward + security | Sửa tính toàn vẹn dữ liệu; dashboard DATA_INCOMPLETE |
| Scanner lỗi hoặc thiếu coverage | CI/DevSecOps owner | Không tự đóng finding, điều tra job và rerun |

Các ngưỡng cảnh báo và người nhận là ví dụ quản trị; trong môi trường thật phải được phê duyệt theo risk policy và tránh gửi dữ liệu nhạy cảm qua kênh thông báo không được bảo vệ.

### 9.5. Leading và lagging indicators

**Leading indicators** giúp ngăn quá hạn:

- Tỷ lệ case có owner và due đầy đủ.
- Số ngoại lệ sắp hết hiệu lực trong 7/14 ngày.
- Pending approval review age.
- Case có fix PR đang chờ review/test.
- Số exception renewal cần duyệt trước expiry.

**Lagging indicators** đo kết quả:

- Expired-open rate, remediation overdue-open rate.
- Due-cohort SLA compliance.
- p90 ngày trễ và longest-open critical case.
- Số case phải reopen sau khi tuyên bố fix.

Chỉ số sớm không thay chỉ số kết quả, và ngược lại. Một team có 100% case được gán owner vẫn có thể có 0% due-cohort compliance.

## 10. Liên kết số đo với quy trình SAST, DAST và CI/CD

### 10.1. Từ công cụ tới canonical finding và nghĩa vụ remediation

Một chuỗi quy trình có thể là:

~~~mermaid
flowchart TD
    A[Semgrep / CodeQL SAST] --> C[Ingest findings + scanner health]
    B[OWASP ZAP DAST / integration tests] --> C
    C --> D[Dedup, triage, verify, canonical finding]
    D --> E[Risk level, owner, asset, original due]
    E --> F{Fix and verify before due?}
    F -->|Có| G[Closed verified with evidence]
    F -->|Chưa| H{Exception requested and approved?}
    H -->|Không| I[Open risk without acceptance]
    H -->|Có| J[Approved scope, expiry and mitigation]
    J --> K[Monitor expiry and remediation due]
    K --> L[Snapshot + SLA cohort + dashboard]
    G --> L
    I --> L
    L --> M[CI/release governance and escalation]
~~~

Mỗi finding cần liên kết với **source revision hoặc deployed build**, scanner rule, bằng chứng và scope. Nhưng không ép mọi scanner alert tạo một ngoại lệ: trước tiên phải review độ tin cậy và xác định một nghĩa vụ xử lý.

### 10.2. Trạng thái quét không phải trạng thái xử lý

| Quan sát công cụ | Có thể kết luận | Không được tự kết luận |
|---|---|---|
| Semgrep không báo issue trong lần quét mới | Không thấy issue theo rule/scope hiện tại | Finding cũ đã được fix, nếu source bị exclude |
| CodeQL finding được dismissed | Có một quyết định phân loại trong workflow CodeQL | Ngoại lệ có approval và hạn hợp lệ |
| ZAP 0 alerts | Không có alert phát hiện được trong phạm vi request đã thử | Các API private đều được kiểm và an toàn |
| ZAP không login được | Có gap về authenticated coverage | Không còn lỗ hổng phân quyền |
| PR fix merged | Thay đổi đã vào một nhánh | Fix đã deploy tới mọi asset và verified |
| Regression test PASS đúng build | Hành vi trong test đã đạt | Mọi rủi ro đã được xử lý ngoài scope test |

Nếu scanner không chạy hoặc quét sai phạm vi, **case ngoại lệ không được tự đóng** theo kết quả trống. Cần có **scan health** độc lập để bảo vệ metrics.

### 10.3. Gắn thời gian fix với bằng chứng thực

Một ví dụ:

~~~text
05/12 23:59: Remediation due
05/12 19:00: Developer merges fix PR
06/12 09:00: Staging deploy c150
06/12 10:00: Negative authz test PASS + reviewer verifies
07/12 14:00: Production deploy c150
~~~

**Resolved date dùng để tính SLA** phụ thuộc vào policy: có thể đòi fix verified trên staging, production, hoặc mọi deployment thuộc scope. Nếu policy yêu cầu **production verified**, không lấy ngày merge 05/12 để tuyên bố đúng hạn. Cần lưu **actual verified closure event** tương ứng phạm vi và cách tính đã công bố.

### 10.4. Ngoại lệ ở CI không phải nút “ignore forever”

Trước khi CI cho phép một finding thuộc ngoại lệ:

1. Matching đúng **canonical finding và scope** (repo/component, environment, asset, đôi khi branch/release).
2. **Approval** hiện còn hiệu lực, đúng người có thẩm quyền và mức rủi ro.
3. Các **biện pháp giảm thiểu hoặc điều kiện** chưa bị vi phạm.
4. Không có dấu hiệu **thay đổi severity/exposure** làm phê duyệt cũ không còn phù hợp.
5. Có **remediation owner, due và evidence reference**.
6. Không dùng wildcard quá rộng khiến finding mới khác bản chất được auto-accepted.
7. Trạng thái grace/expired/revoked được xử lý theo policy, không tự fail-open.

Một finding mới ở endpoint khác nhưng cùng CWE không nên tự đi qua vì ngoại lệ cũ đã được phê duyệt cho một endpoint có phạm vi hẹp.

### 10.5. Mô hình policy gate minh họa

~~~yaml
# POLICY LOGIC MINH HỌA, KHÔNG PHẢI FILE CẤU HÌNH CỦA SCANNER.
required_evidence:
  - "scanner health and expected scope verified"
  - "canonical findings and ownership resolved"
  - "exception approvals with validity and conditions checked"
  - "remediation verified against correct artifact"
decisions:
  - when: "approval expired and risk still open"
    outcome: "HOLD_OR_ESCALATE_PER_POLICY"
  - when: "critical remediation overdue"
    outcome: "RISK_REVIEW_REQUIRED"
  - when: "report inputs missing due/approval/scan health"
    outcome: "DATA_INCOMPLETE"
  - when: "valid bounded exception with all conditions met"
    outcome: "EVALUATE_REMAINING_RELEASE_CONTROLS"
~~~

Các khóa và trạng thái ở đây là ví dụ mô tả nghiệp vụ, **không phải schema chạy được** của GitHub Actions, GitLab, SonarQube hay công cụ khác. Một valid exception không tự cấp quyền release: có thể còn những kiểm soát không được phép ngoại lệ.

### 10.6. Tránh lộ bí mật khi xuất báo cáo

Bản ghi ngoại lệ nên chứa **finding ID, owner, severity, dates, code/build SHA, loại evidence và secured reference**. Không đưa **Authorization, Cookie, token, payload chứa PII hay ảnh chụp dữ liệu khách hàng** vào dashboard công khai. Với DAST ZAP, raw traffic/session phải được lưu có kiểm soát; với CodeQL/Semgrep, lưu phần mã hoặc finding excerpt theo phân quyền repository.

### 10.7. Test cho CI gate

Một evaluator tốt cần có **negative unit tests**:

~~~text
Case A:
  scanner exit 0, report no alerts, DAST auth FAILED
  -> DATA_INCOMPLETE / HOLD if required

Case B:
  accepted exception expires yesterday, risk still OPEN
  -> EXPIRED; cannot silently allow release

Case C:
  fix merged, no verified deployment/test
  -> NOT_VERIFIED_CLOSED

Case D:
  exception valid for staging, build targets production
  -> SCOPE_MISMATCH, not accepted

Case E:
  duplicate Semgrep and CodeQL refs for one finding
  -> one canonical case, both evidence references retained
~~~

Không thử những gate này bằng cách thay đổi trạng thái finding production. Dùng **test records và pipeline sandbox** để bảo đảm logic đánh giá và kết quả branch protection thực sự được áp dụng.

## 11. Điều hành xử lý quá hạn và quản lý gia hạn

### 11.1. Các mốc cảnh báo trước và sau hạn

Một chuỗi nhắc việc minh họa:

~~~text
T - 14 days: thông báo owner, xác minh fix plan/approval scope.
T - 7 days: review blockers, evidence, tiến độ remediation.
T - 3 days: escalation tới lead/security nếu chưa có kế hoạch khả thi.
T = deadline: kiểm tra verified closure hoặc quyết định đúng thẩm quyền.
T + 1 day: ghi expired/overdue event, không tự đổi due.
T + 7 days: escalation sâu hơn theo severity và policy.
T + 30 days: review systemic failure và điều kiện triển khai.
~~~

Các khoảng **14/7/3/1 ngày** chỉ là ví dụ; policy có thể khác cho CRITICAL và môi trường quan trọng. Nhắc việc phải dựa trên **mốc đúng loại**: một nhắc **approval expiry** gửi người duyệt rủi ro, một nhắc **remediation due** gửi người phụ trách sửa.

### 11.2. Điều kiện gia hạn hợp lệ

Một yêu cầu gia hạn nên có:

1. Finding và approval case ID, phạm vi asset/release cần gia hạn.
2. Original due và approval expiry, trạng thái hiện tại.
3. Vì sao chưa sửa: blocker, kế hoạch khả thi, người chịu trách nhiệm và bằng chứng.
4. Rủi ro mới, exploitability, exposure, compensating controls và thay đổi severity.
5. Thời hạn đề xuất **có giới hạn**, không để vô thời hạn.
6. Người phê duyệt có quyền, timestamp và quyết định có trước hay sau khi hết hạn.
7. Biện pháp ngắn hạn nếu approval đã hết hiệu lực, cùng điều kiện release.
8. Lịch nhắc mới và cam kết kiểm chứng fix cuối cùng.

Không coi **“extension requested”** là **“extension approved”**. Nếu một approval hết hạn hôm qua nhưng đơn xin gia hạn hôm nay chưa được chấp thuận, case vẫn là expired theo định nghĩa bài học.

### 11.3. Rủi ro trọng yếu không chờ báo cáo cuối tháng

Với finding có tác động nghiêm trọng, sự kiện **approval expired**, **mitigation failed**, **new exposure** hoặc **active exploitation** cần kích hoạt review ngay theo policy. Không đợi đủ một kỳ để tính tỷ lệ rồi mới xử lý.

Một metric tổng thể có thể báo xu hướng tốt trong khi một case critical duy nhất cần chặn triển khai. Vì vậy **dashboard phục vụ điều hành**, còn **risk decision** dựa vào từng case và nguyên tắc phê duyệt.

### 11.4. Bản ghi triage ngắn gọn và có thể kiểm toán

~~~yaml
# Mẫu ghi quyết định, không phải yêu cầu scanner.
case_id: EX-05
canonical_finding: SEC-CRIT-05
asset: reports-api
environment: staging
as_of_local_date: "2026-12-08"
original_remediation_due: "2026-12-06"
approval_valid_through: "2026-12-01"
verified_closed: false
approval_expired_open: true
remediation_overdue_open: true
risk_level: CRITICAL
decision: ESCALATE_FOR_RISK_REVIEW
owner_team: team-reports
next_actions:
  - "Kiểm tra mitigation và tác động deployment"
  - "Xác minh bản fix và negative authorization test"
  - "Ra quyết định risk acceptance/restriction theo policy"
evidence_refs:
  - SEC-CRIT-05-review
~~~

Đoạn này không tự là quyết định cho phép chạy production; nó là một mẫu **tổng hợp hiện trạng** phục vụ owner/risk reviewer. Các trường không có trong hệ thống thật phải được bổ sung theo governance đã thống nhất, không suy diễn.

### 11.5. Khi nào kiểm tra lại một ngoại lệ trước hạn?

Không chỉ thời gian trôi mới khiến approval không còn đủ:

- Asset chuyển từ private staging thành internet-facing.
- Dữ liệu cá nhân thật được đưa vào thay fixture giả.
- Role/tenant authorization thay đổi theo release.
- Có exploitability mới hoặc public disclosure khiến rủi ro tăng.
- Compensating control bị tắt hoặc không hoạt động.
- Scanner mới phát hiện cùng root cause có phạm vi rộng hơn.
- Thay đổi service owner hoặc kiến trúc khiến mitigation ban đầu không còn đúng.

Trong các trường hợp này, mở **risk re-evaluation** và có thể revoke approval sớm, không chờ ngày expiry.

### 11.6. Phân biệt ngày xử lý và ngày xác minh

Một developer có thể đánh dấu “fixed” khi PR merge, nhưng security team xác minh sau khi có build:

~~~text
05/12  Fix PR merged
06/12  Build c150 deployed
07/12  SAST and negative/positive API checks verified
08/12  Ticket moved to Closed
~~~

Chọn **verified_closed_at** 07/12 nếu policy xác định fix đạt tại bước verification, hoặc 08/12 nếu policy coi một quyết định đóng chính thức là mốc hoàn tất. Không tùy ý chọn 05/12 để đạt SLA, rồi đổi quy tắc khi cần so team khác.

### 11.7. Ngoại lệ không phải tuyến duy nhất để quản lý trễ

Một confirmed finding quá hạn mà **chưa bao giờ được duyệt exception** không nằm trong **tỷ lệ expired approved exceptions**, nhưng vẫn là **open remediation SLA breach**. Vì vậy ngoài chỉ số của bài, dashboard security nên có **tổng confirmed findings quá hạn trên mọi trạng thái risk acceptance**.

Nếu chỉ theo dõi approved exceptions, tổ chức có thể bỏ sót những rủi ro **chưa được chấp nhận**. Nên xây bảng tổng inventory và đặt các metric ngoại lệ vào đúng ngữ cảnh.

## 12. Những kịch bản gây sai lệch và cách xử lý

### 12.1. Kịch bản A — Gia hạn hôm nay, biến mất khỏi tỷ lệ expired

~~~text
EX-A:
  Original due: 05/12
  Approval expired: 05/12
  On 06/12: open, both expired and overdue
  On 07/12: approved extension to 20/12
  On 08/12: still open
~~~

Tại snapshot 08/12, approval hiện hành có thể còn hiệu lực; nhưng **original SLA đã bị vi phạm** ngày 06/12. Kết luận đúng: **current acceptance valid, original deadline missed, risk unresolved, renewal count increased**. Kết luận sai: “đã khắc phục đúng hạn vì expired rate giảm”.

### 12.2. Kịch bản B — Tắt rule làm finding biến khỏi dashboard

~~~text
Before:
  CodeQL/Semgrep indicates vulnerable data flow, finding SEC-20 open.
After:
  Rule disabled or source folder excluded.
  Scanner reports 0 matching alerts.
~~~

Không có bằng chứng remediation, nên **SEC-20 và các exception obligations liên quan vẫn tồn tại**. Cần kiểm tra rule profile, phạm vi source, scanner health, current deployment và evidence fix. Quy tắc “không thấy alert = Closed” là một lỗi integrity nghiêm trọng.

### 12.3. Kịch bản C — ZAP quét nhầm trang login

~~~text
ZAP reports 0 high alerts
Private API authenticated coverage = 0/20
Positive auth control = FAILED
Finding SEC-21 remains unresolved
~~~

Không thể dùng report ZAP này để xác minh SEC-21 đã được sửa hoặc đóng ngoại lệ. Báo **DAST_AUTH_BLOCKED** và tiếp tục theo dõi due/expiry trên finding. Chỉ khi có test hợp lệ trên đúng user/object/build mới xem xét close.

### 12.4. Kịch bản D — Mẫu số tăng, tỷ lệ nhìn tốt hơn

~~~text
Week 1: 5 expired / 10 open = 50%
Week 2: 5 expired / 50 open = 10%
Fixed expired cases: 0
~~~

Tỷ lệ giảm 40 điểm phần trăm do số open mới tăng, **không chứng minh hiệu quả sửa lỗi tăng**. Báo thêm số expired tuyệt đối, số case mới vào inventory, fixed throughput và tuổi quá hạn.

### 12.5. Kịch bản E — Cùng một finding ở ba tool

~~~text
Semgrep alert A
CodeQL alert B
ZAP/integration finding C
Same confirmed root cause: missing owner check in reports API
Exception approved for one specific build/environment
~~~

Nếu cả ba là evidence của cùng **canonical finding** và một nghĩa vụ remediation, chỉ đếm **một case**; vẫn lưu ba source references để triage. Nếu ZAP còn chứng minh **một release production khác** không được approval bao phủ, cần record rủi ro/scope thích hợp, không gộp để tránh trách nhiệm.

### 12.6. Kịch bản F — Sửa deadline trực tiếp trên ticket

~~~text
Original due: 05/12
Report at 08/12: overdue
Owner edits due field to 31/12 without approved event
Next dashboard: overdue count decreases
~~~

Đây là **vi phạm data governance**. Không chấp nhận thay đổi im lặng. Khôi phục/giữ original due, yêu cầu event + independent approval, và hiển thị **unapproved rebaseline** riêng. Nếu phát hiện sau khi báo cáo đã công bố, ghi restatement/version thay vì sửa biểu đồ lịch sử không dấu vết.

### 12.7. Kịch bản G — Closed trước hạn trên ticket nhưng chưa deploy

~~~text
Due: 05/12
PR merged: 04/12
Ticket marked Done: 04/12
Verified production fix: 07/12
~~~

Nếu policy yêu cầu xác minh ở production, **vi phạm SLA** dù ticket Done trước hạn. Nếu scope chỉ là staging và đã verify staging 04/12, có thể đúng hạn trong phạm vi đó. Quyết định phụ thuộc **scope và chính sách đã công bố**, không dựa trên nhãn Done.

### 12.8. Kịch bản H — Ticket được đóng rồi reopen

Một case có lịch sử:

~~~text
Due: 05/12
Closed as verified: 04/12
Reopened: 07/12 because regression was found
As of 08/12: OPEN
~~~

Một dashboard “current state” sẽ thấy case **OPEN và overdue** tại T. Báo cáo SLA lịch sử có thể cần điều chỉnh nếu closure ban đầu **không thực sự hợp lệ**; chính sách phải quyết định **restated breach** hay **separate regression incident**. Không vừa tính closure 04/12 là thành công vĩnh viễn vừa bỏ case reopened ra khỏi backlog.

### 12.9. Kịch bản I — Không có ngoại lệ nào trong scope

~~~text
Open approved exceptions: 0
Expired approved exceptions: 0
~~~

Đúng: **Expired rate = N/A, count = 0**, không tự khẳng định “100% SLA compliance”. Để tính compliance, phải xem cohort các nghĩa vụ đến hạn; nếu cũng không có case đến hạn thì SLA rate kỳ đó **N/A**, không phải 100% không có dữ liệu.

### 12.10. Kịch bản J — Đổi múi giờ làm lệch một ngày

Một approval hết hiệu lực lúc **23:59:59 giờ Việt Nam ngày 05/12**. Hệ thống có thể lưu dưới UTC tương ứng. Nếu tính trên UTC date mà không theo policy timezone, việc case hết hiệu lực có thể bị báo vào ngày khác.

Hướng xử lý: dùng **UTC instant làm nguồn sự thật**, chuyển theo **reporting timezone đã công bố**, có cutoff nhất quán và test boundary **trước, đúng, sau deadline**. Không so chuỗi ngày đã format ở nhiều múi giờ.

## 13. Bài thực hành tổng hợp

### 13.1. Điều kiện bài thực hành

Toàn bộ dữ liệu sau là **giả lập**, không đòi truy cập hệ thống doanh nghiệp, repository hay dashboard thật. Mốc báo cáo dùng **00:00 ngày 08/12/2026 Asia/Ho_Chi_Minh**, các ngày due/approval là ngày cuối còn hiệu lực, trừ khi bài ghi khác. Khi có dấu **—** ở verified closure nghĩa là chưa được xác minh đóng.

### 13.2. Nhiệm vụ A — Phân loại trạng thái thay vì nhìn mã HTTP

Phân loại các trường hợp:

1. CodeQL báo một flow đáng ngờ, chưa có người triage.
2. Finding BOLA đã xác nhận, có owner và original remediation due, chưa đề xuất ngoại lệ.
3. Finding đã được phê duyệt acceptance có thời hạn tới 05/12, vẫn OPEN vào ngày 08/12.
4. Ngoại lệ đã được đề nghị gia hạn, nhưng chưa có người duyệt.
5. Semgrep alert được đánh false positive có code review và evidence.
6. ZAP quét private API nhưng phiên hết hạn và 0 alerts.
7. Đã deploy fix và regression test PASS đúng scope/build, reviewer đóng.

Với từng trường hợp, xác định **có/không thuộc O(T), X(T), D(T)** khi đủ dữ liệu và cần thêm hành động gì. Trường hợp nào không thể phân loại đủ vì thiếu due/scope?

### 13.3. Nhiệm vụ B — Tự tính ba tỷ lệ tồn đọng

Sử dụng bảng 12 case tại phần 6. Không nhìn đáp án, hãy liệt kê:

- Các case thuộc O(T).
- Các case thuộc X(T) vì acceptance đã hết hạn.
- Các case thuộc D(T) vì remediation đã quá hạn.
- Tập **X(T) giao D(T)**.
- Tập **X(T) hợp D(T)**.

Tính **expired-open rate**, **remediation-overdue-open rate**, và **either-condition rate**, nêu tử/mẫu số của từng metric.

### 13.4. Nhiệm vụ C — Tuân thủ SLA theo hai kiểu cohort

Trên cùng bảng dữ liệu:

1. Lấy cohort có original due rơi trong **01–07/12/2026**.
2. Đếm case verified closed đúng hoặc trước hạn.
3. Tính **due-cohort SLA compliance**.
4. Tính **closed-only on-time rate** cho 5 case CLOSED.
5. Giải thích vì sao không được thay chỉ số thứ nhất bằng chỉ số thứ hai khi báo cáo tỷ lệ tuân thủ thời hạn.

### 13.5. Nhiệm vụ D — Gia hạn và lịch sử vi phạm

Một case có:

~~~text
Approval valid through: 04/12
Original remediation due: 05/12
At 06/12: still open
On 07/12: extension approved through 20/12;
             current remediation plan due 15/12
At 08/12: still open, mitigation unchanged
~~~

Hãy nêu:

- Snapshot 06/12 và 08/12 có approval expired không?
- Original SLA đã bị vi phạm chưa?
- Current-plan overdue tại 08/12 có hay không?
- Chỉ số nào phải ghi thêm để đội ngũ không dùng gia hạn che việc trễ hạn?
- Ai có thẩm quyền phê duyệt và cần log gì?

### 13.6. Nhiệm vụ E — Kiểm tra dữ liệu nguồn lỗi

Cho bản ghi:

~~~yaml
case_id: EX-BAD
status: CLOSED
approval_valid_through: null
original_remediation_due: null
verified_closed_date: null
approved_by: null
source: "scanner shows no findings"
~~~

Nêu ít nhất **năm data-quality violations**, trạng thái dashboard thích hợp, và lý do không được tính case này là “đã giải quyết đúng hạn”. Viết một assertion có thể tự động kiểm tra.

### 13.7. Nhiệm vụ F — Dedup alerts từ nhiều công cụ

Một ứng dụng có:

~~~text
Semgrep: 3 alerts
CodeQL: 2 alerts
ZAP: 4 alerts
Triage:
  5 alerts cùng root cause R1 (owner check missing)
  3 alerts cùng root cause R2 (unsafe deserialization)
  1 alert false positive có evidence
Approved exception:
  R1 only, in staging, through 10/12
  R2 has no approved exception
~~~

Hỏi: tổng **scanner alerts**, **confirmed canonical risks**, và **approved exception cases** là bao nhiêu? Có thể dùng approval của R1 để xử lý R2 hoặc production không?

### 13.8. Nhiệm vụ G — Phát hiện tỷ lệ đẹp giả

~~~text
Week 1: open 10, expired 5, verified fixes 0
Week 2: open 40, expired 5, verified fixes 0
~~~

Tính hai tỷ lệ và giải thích thay đổi. Đề xuất ít nhất **bốn chỉ số bổ sung** để báo cáo tiến triển thực, không chỉ sự dịch chuyển mẫu số.

### 13.9. Nhiệm vụ H — Xử lý thời gian và ngày làm việc

Một HIGH finding được xác nhận lúc **16:00 ngày thứ Sáu**; chính sách giả định cho phép **5 ngày làm việc**, không tính cuối tuần và ngày nghỉ của lịch tổ chức. Nhóm lại lấy ngày bắt đầu cộng 5 ngày lịch để tạo SLA.

Hãy giải thích lỗi phương pháp, thông tin lịch/thời điểm nào phải biết trước khi tính, và vì sao ví dụ thực hành dùng ngày lịch không được áp thẳng vào policy doanh nghiệp.

### 13.10. Nhiệm vụ I — Thiết kế release gate

Một CI run ghi:

~~~text
Build SHA: c160
Semgrep results: no findings
Expected source files indexed: unknown
CodeQL: disabled by PR configuration change
ZAP: 0 alerts; authenticated routes tested 0/16
Security exception EX-09: expired yesterday, case open
CI process status: 0
~~~

Đề xuất ba nhóm kết quả: **scan-health**, **exception approval status** và **release decision**. Vì sao **process exit 0** và **0 alerts** không thể tự cho PASS?

### 13.11. Nhiệm vụ J — Viết SQL logic và chống cohort bias

Với bảng logic **exception_case_snapshot** tại mục 8:

- Viết điều kiện chọn case **open, approved, in-scope** tại snapshot.
- Viết điều kiện expired với ngày cuối hiệu lực.
- Viết điều kiện due-cohort kỳ 01–07/12.
- Giải thích tại sao **không** chỉ chọn case CLOSED trong cohort khi tính SLA.
- Xử lý **COUNT = 0**, NULL dates và duplicate row như thế nào?

Không cần truy cập database thật; dùng pseudo-SQL hoặc SQL minh họa.

### 13.12. Nhiệm vụ K — Phân tầng severity

Một dashboard có:

| Severity | Open | Expired |
|---|---:|---:|
| CRITICAL | 3 | 2 |
| HIGH | 7 | 3 |
| MEDIUM | 30 | 4 |
| LOW | 60 | 1 |

Hãy tính **overall expired rate**, **CRITICAL expired rate** và **HIGH expired rate**. Vì sao một con số overall có thể khiến người xem đánh giá thấp rủi ro? Nêu một hành động hợp lý của risk owner.

### 13.13. Nhiệm vụ L — Xây dashboard định hướng hành động

Thiết kế một dashboard tối thiểu cho chương **Đo lường hiệu quả** có:

- Hai chỉ số quá hạn khác nhau và due-cohort SLA.
- Phần numerator/denominator, cutoff/timezone.
- Severity/team/asset filter với khả năng drill-down.
- Tín hiệu extension, missing data, scanner health.
- Danh sách case ưu tiên cần hành động trong 24 giờ.
- Không lộ secrets hoặc dữ liệu cá nhân trong finding evidence.

Đề xuất cách lưu **định nghĩa metric và report version** để người đọc có thể so các kỳ mà không bị thay công thức ngầm.

### 13.14. Nhiệm vụ M — Lộ diện “một case critical lâu ngày”

Nhóm có 99 exception LOW còn hiệu lực và một exception CRITICAL đã hết hạn 45 ngày, vẫn chưa được sửa. Hãy tính expired rate tổng, tỷ lệ CRITICAL khi chỉ có một CRITICAL, và giải thích vì sao **1% overall** không được diễn giải là “an toàn”.

### 13.15. Nhiệm vụ N — Case đóng rồi mở lại

Một finding có hạn 05/12, được ghi CLOSED 04/12 sau kiểm thử thiếu coverage, nhưng ngày 07/12 test đúng build phát hiện lỗ hổng vẫn tồn tại và ticket được reopen.

Tại báo cáo 08/12:

- Case có nên ở open backlog không?
- Có thể giữ on-time closure như kết quả vĩnh viễn không?
- Dữ liệu event nào cần để quyết định restatement hoặc mở một regression case riêng?
- Điều gì cần xác minh ở Semgrep/CodeQL/ZAP trước khi kết luận fix thất bại?

## 14. Đáp án tham khảo

### 14.1. Đáp án A — Phân loại đúng trạng thái

1. **CodeQL chưa triage:** alert chưa xác minh, không được tự đưa vào approved exception cohort; cần triage, dedup và xác định owner/risk.
2. **Confirmed BOLA không có exception:** nghĩa vụ remediation tồn tại nhưng không thuộc O(T). Nếu overdue phải hiện trong **all confirmed overdue findings** chứ không bị ẩn.
3. **Approved tới 05/12 và OPEN ngày 08/12:** thuộc **O(T) và X(T)**. Có thuộc D(T) hay không phải xem **remediation due**, chưa đủ dữ liệu để kết luận.
4. **Gia hạn chưa được duyệt:** nếu case đã có approval cũ thì trạng thái expiry theo approval hợp lệ cuối; request pending không làm biến mất X(T). Nếu đây là đơn exception đầu tiên chưa duyệt thì theo dõi **pending**, không thuộc O(T).
5. **False positive có evidence:** đóng/loại theo chính sách triage, không tạo risk acceptance giả. Nếu sau đó phát hiện sai, có thể reopen.
6. **ZAP session hết hạn:** **BLOCKED_AUTH/SCAN_HEALTH_FAILED**; không suy 0 alerts nghĩa là finding đã sửa, không tự thay đổi ngoại lệ.
7. **Fix deploy và verified theo scope:** có thể CLOSED_VERIFIED; không còn thuộc open O(T) tại T nhưng phải giữ lịch sử để tính SLA cohort.

### 14.2. Đáp án B — Tập hợp và tỷ lệ tồn đọng

~~~text
O = {01,02,03,04,05,06,11}      -> 7
X = {01,03,05,11}               -> 4
D = {01,04,05,11}               -> 4
X intersection D = {01,05,11}   -> 3
X union D = {01,03,04,05,11}    -> 5
~~~

Do vậy: **expired-open = 4/7 = 57,1%**, **remediation-overdue-open = 4/7 = 57,1%**, **either = 5/7 = 71,4%**. Không cộng hai 57,1% vì ba case thuộc cả hai tập.

### 14.3. Đáp án C — Hai cách tính SLA

~~~text
Due 01-07/12:
  01,04,05,07,08,09,10,11,12 = 9

Verified closed on/before own due:
  07,09,10 = 3

Closed at snapshot:
  07,08,09,10,12 = 5
~~~

Tỷ lệ **due-cohort SLA = 3/9 = 33,3%**. Tỷ lệ **closed-only on-time = 3/5 = 60%**. Closed-only bỏ 4 việc đến hạn còn mở, làm mất tín hiệu backlog đang vi phạm; chỉ dùng như metric bổ trợ có nhãn rõ.

### 14.4. Đáp án D — Gia hạn và hai đồng hồ

- Snapshot **06/12**: approval đã hết hạn 04/12, case OPEN; remediation gốc đã qua 05/12 → **X và D**.
- Snapshot **08/12**: nếu approval mới được duyệt hợp lệ ngày 07/12 và đủ scope, **không còn expired theo approval hiện hành**; nhưng **original SLA breach vẫn tồn tại**.
- Hạn hiện hành 15/12 chưa trễ ở 08/12, nên **current-plan overdue = false**.
- Giữ **original_due_at, first_breach_at, extension_count, current_due_at, approval history và verified fix state**.
- Gia hạn phải có risk approver phù hợp, thời điểm quyết định, lý do và cập nhật mitigating controls; owner không tự đổi deadline không có audit.

### 14.5. Đáp án E — Bản ghi dữ liệu lỗi

Ít nhất năm lỗi:

1. CLOSED nhưng thiếu **verified_closed_date**.
2. Không có **evidence reference** chứng minh remediation.
3. Không có **original remediation due** nên không xác định SLA.
4. Không có **approval valid-until** nên không xác định expiry.
5. Không có **approver** để xác minh acceptance có hiệu lực.
6. **“Scanner no findings”** không nói tới scan health, scope và đúng artifact.
7. Không có owner/team, asset/env hoặc status history nếu schema yêu cầu.

Kết luận: **DATA_INCOMPLETE / NEEDS_REVIEW**, không cho case này đóng đúng hạn trong metric. Assertion ví dụ:

~~~text
IF case_state = CLOSED THEN
  verified_closed_at IS NOT NULL
  AND verification_evidence_ref IS NOT NULL
ELSE the row fails data-quality contract.
~~~

### 14.6. Đáp án F — Dedup và phạm vi approval

- **Scanner alerts** = 3 + 2 + 4 = **9**.
- **Confirmed canonical risks** = **2** (R1 và R2); một alert là false positive.
- **Approved exception cases** = **1** (chỉ R1 trên staging với scope cụ thể).

Không dùng approval của R1 để cho phép R2 hoặc production. Nếu production có cùng root cause, cần risk/scope decision riêng, không mặc định gia hạn theo staging.

### 14.7. Đáp án G — Tỷ lệ đẹp lên do mẫu số

Tuần 1: **5/10 = 50%**. Tuần 2: **5/40 = 12,5%**. Số expired tuyệt đối giữ nguyên **5**, số verified fixes bằng **0**. Tỷ lệ giảm là do số case mở mới tăng.

Nên công bố thêm: **expired absolute count**, **open case inflow/outflow**, **verified remediation throughput**, **aging buckets**, **repeated extensions** và **severity breakdown**. Một đường trend phần trăm đơn lẻ không chứng minh chất lượng xử lý tốt hơn.

### 14.8. Đáp án H — SLA theo ngày làm việc

Không thể lấy **ngày xác nhận + 5 ngày lịch** để thay cho **5 ngày làm việc**. Cần biết:

- Chính xác timestamp của **triage confirmation** theo policy, có bắt đầu đếm ngay hay từ ngày làm việc tiếp theo.
- **Timezone và giờ làm việc** áp dụng.
- Lịch cuối tuần, ngày nghỉ lễ, ngày nghỉ theo địa phương/đội trực.
- Giờ cutoff: trước/sau 16:00 có khác nhau không.
- Quy tắc pause, exception và chuyển mức severity nếu có.

Nếu chưa có lịch nghỉ được phê duyệt thì chỉ trình bày **phép tính giả định**, không khẳng định due date thật. Bài tập chính dùng ngày lịch nhằm minh họa mẫu số và thời điểm chốt số, không phải bộ quy tắc SLA của doanh nghiệp.

### 14.9. Đáp án I — CI xanh giả

**Scan-health:** **DATA_INCOMPLETE/SCAN_FAILED_REQUIRED_COVERAGE** vì chưa biết Semgrep index scope, CodeQL bị tắt và ZAP không vào được 16 route authenticated. **Exception status:** EX-09 **EXPIRED_OPEN** khi expiry hôm qua và chưa có renewal hợp lệ. **Release decision:** **HOLD/ESCALATE theo policy**, cần phục hồi scan, xác minh approval và case risk trước khi xét release.

Không dùng **process exit 0** hoặc **0 alerts** để vượt quality gate khi không có bằng chứng quy mô scan hay phiên. Tách pipeline process success khỏi **security verification success**.

### 14.10. Đáp án J — SQL và cohort

Pseudo-SQL:

~~~sql
-- Chọn open case đã approved, đúng scope và không revoked/rejected:
WHERE report_date = DATE '2026-12-08'
  AND in_metric_scope = TRUE
  AND approved_once = TRUE
  AND approval_state IN ('ACTIVE','EXPIRED')
  AND case_state = 'OPEN'

-- Expired tại reporting date:
AND approval_valid_through < DATE '2026-12-08'

-- Với due cohort cần query riêng, không lọc OPEN:
WHERE report_date = DATE '2026-12-08'
  AND original_due_date >= DATE '2026-12-01'
  AND original_due_date < DATE '2026-12-08'
~~~

**ACTIVE/EXPIRED** là các giá trị giả định từ snapshot governance, không phải enum có sẵn của công cụ. Với due cohort, chọn phạm vi confirmed cases có deadline theo policy, bao gồm **OPEN và CLOSED**, và chỉ đếm **verified_closed_date không muộn hơn due** ở tử số. Nếu COUNT = 0, trả **N/A**; NULL critical fields gây **DATA_INCOMPLETE**; duplicate row/case/snapshot phải fail uniqueness test trước khi xuất metric.

### 14.11. Đáp án K — Severity breakdown

Tổng open = **3 + 7 + 30 + 60 = 100**; tổng expired = **2 + 3 + 4 + 1 = 10**; overall rate = **10/100 = 10%**.

- CRITICAL: **2/3 ≈ 66,7%**.
- HIGH: **3/7 ≈ 42,9%**.
- MEDIUM: 4/30 ≈ 13,3%.
- LOW: 1/60 ≈ 1,7%.

Overall 10% che tín hiệu rằng **hai phần ba critical** đã hết approval. Risk owner cần xem cụ thể hai case critical, mitigating controls và khả năng containment/release restriction, thay vì an tâm vì overall thấp.

### 14.12. Đáp án L — Dashboard tối thiểu

Một cấu trúc hợp lý:

~~~text
Header:
  Reporting as-of: 2026-12-08T00:00:00+07:00
  Scope: DEVSECOPS_SAST_DAST findings with approved exceptions
  Metric definitions: original-due, expired-open, due-cohort
  Policy/report versions: v1

KPI cards (mỗi card luôn có count / denominator / rate):
  Open approved exceptions
  Expired open approvals
  Remediation overdue open
  Due cohort original SLA compliance
  Pending/unapproved risk cases

Details:
  Severity, team, asset, time bucket
  Top critical or oldest overdue cases
  Renewals + original-breach warnings
  Scan-health and data-quality failures
  Evidence references with access controls
~~~

Lưu **metric_definition_version**, **report_as_of**, **data_extract_version**, **policy_version** và **SQL/query or transformation revision** trong metadata. Khi đổi tử/mẫu số, phát hành định nghĩa mới, đánh dấu thay đổi trên biểu đồ và tránh so chuỗi khác định nghĩa như một sự cải thiện.

### 14.13. Đáp án M — Ngoại lệ critical duy nhất

Tổng open = **100**, expired = **1**, expired-open overall = **1/100 = 1%**. Trong nhóm CRITICAL chỉ có một case, expired = **1/1 = 100%**.

Rủi ro cần đánh giá theo **tác động thực, exposure, age 45 ngày, mitigation và quyền triển khai**, không theo một tổng tỷ lệ thấp. Case critical cần owner/risk escalation theo chính sách.

### 14.14. Đáp án N — Reopen sau xác minh sai

Tại snapshot 08/12, finding **OPEN** và đã quá due 05/12. Không nên giữ sự kiện đóng 04/12 là thành công cuối cùng nếu review chứng minh verification khi đó **không đủ hoặc sai phạm vi**.

Audit cần **original due, close event, evidence ban đầu, reviewer, deployment SHA, scanner coverage, reopen event/reason, evidence mới và policy version**. Chính sách sẽ quyết định có **restatement SLA cũ** hay ghi một regression issue mới liên kết; không xóa closure event khỏi lịch sử.

Trước khi kết luận, xác minh source/build thực, Semgrep/CodeQL rule và scope, ZAP đã authenticated đúng user, đúng endpoint/fixture, response và negative/positive controls. Việc “alert tái xuất hiện” có thể là thay đổi ruleset hoặc scan coverage, không tự chứng minh bản fix đã hồi quy.

### 14.15. Tiêu chí hoàn thành thực hành

Người học đạt yêu cầu khi:

- Viết đúng hai công thức **expired-open** và **due-cohort SLA**, có tử/mẫu số và cutoff.
- Tính được kết quả 4/7, 5/7 và 3/9 theo các tập hợp mẫu.
- Phân biệt **đã hết approval**, **trễ remediation** và **đang chờ duyệt**.
- Không dùng tỷ lệ đóng đúng hạn trong nhóm CLOSED để che việc chưa xử lý.
- Giữ original due, extension event và first breach trong audit.
- Tách scanner alerts khỏi canonical findings và approved exception cases.
- Không tính 0% khi denominator bằng 0 hoặc missing data.
- Biết áp policy về scope, approval, deadline, role và SLA calendar.
- Tách **scan health / data health / security findings / release decision**.
- Đề xuất hành động phù hợp cho case critical expired dù overall ratio thấp.

## 15. Checklist triển khai đo lường ngoại lệ và SLA

### 15.1. Chính sách ngoại lệ, quyền và phạm vi

- [ ] Đã có định nghĩa ngoại lệ được phê duyệt theo **finding, asset, environment, release và risk**.
- [ ] **Risk owner, remediation owner, approver** được phân công rõ, có nguyên tắc phân quyền độc lập.
- [ ] Ngoại lệ không có thời hạn hoặc không có người duyệt bị coi là **invalid**, không âm thầm dùng để vượt gate.
- [ ] Đã phân biệt **false positive, duplicate, pending request, accepted risk, expired, revoked, remediated**.
- [ ] Có điều kiện giảm thiểu tạm thời và kiểm tra chúng khi rủi ro/exposure đổi.
- [ ] Pending approval và revoked exceptions được theo dõi riêng, không bị ẩn vì không thuộc expired-open cohort.
- [ ] Có cách escalation cho những rủi ro không được phép chấp nhận ngoại lệ.
- [ ] Không mở rộng ngoại lệ staging sang production bằng một wildcard không được duyệt.

### 15.2. Các mốc thời gian và vòng đời

- [ ] Lưu **first_detected, confirmed_at, approved_at, approval_valid_until, original_due, current_due, verified_closed_at** phù hợp với policy.
- [ ] Báo cáo có **as-of timestamp, timezone và cutoff** không mơ hồ.
- [ ] Định nghĩa rõ ngày cuối còn hiệu lực và cách xử lý đúng tại boundary.
- [ ] Nếu dùng business days, có calendar, holidays và policy pause riêng.
- [ ] **Original due không bị ghi đè** khi gia hạn.
- [ ] Extension có người duyệt, event, lý do, mốc cũ/mới và thời hạn phù hợp.
- [ ] Request gia hạn chưa duyệt không được coi là approval mới.
- [ ] Đóng case đòi bằng chứng xác minh theo asset/release/role, không chỉ nhãn Done.
- [ ] Reopen, revoked, risk re-evaluation và closing được lưu lịch sử.
- [ ] Không tự thay closure date để làm đạt SLA.

### 15.3. Định nghĩa metric và cohort

- [ ] **Expired-open rate** có định nghĩa O(T), X(T) và loại bỏ revoked/rejected theo policy.
- [ ] **Remediation-overdue-open rate** có định nghĩa O(T), D(T) riêng.
- [ ] Nếu cần chỉ số “một trong hai điều kiện”, dùng **hợp tập**, không cộng hai tử số bị trùng.
- [ ] **SLA due-cohort** chứa các case còn OPEN đã đến hạn, không chỉ CLOSED.
- [ ] Chỉ đánh giá những due đã chín hạn trong kỳ báo cáo.
- [ ] **Closed-only on-time rate** được đặt tên khác và ghi rõ thiên lệch.
- [ ] Các case không thuộc cùng scope, asset hoặc trạng thái phải được xử lý theo quy tắc nhất quán.
- [ ] Tử số, mẫu số, phần trăm và count tuyệt đối luôn hiển thị cùng nhau.
- [ ] Mẫu số bằng 0 được hiển thị **N/A**, không tự gán 0% hoặc 100%.
- [ ] Trường dữ liệu thiếu làm report **DATA_INCOMPLETE** theo policy, không biến thành PASS.
- [ ] Chỉ số original SLA, current approved plan và extension rate được tách.

### 15.4. Chống đếm trùng và bảo vệ tính toàn vẹn

- [ ] Có **canonical finding ID**, case ID và mapping đến Semgrep/CodeQL/ZAP alerts.
- [ ] Một case không tự tăng ba lần vì có ba nguồn scanner evidence.
- [ ] Snapshot đúng một dòng/case/time với uniqueness kiểm được.
- [ ] Có audit event cho thay đổi owner, severity, deadline, approval và scope.
- [ ] Có quy tắc xử lý event đến muộn, report restatement và dataset version.
- [ ] Severity thay đổi có evidence và quy tắc tái tính SLA được công bố.
- [ ] Dashboard không ẩn case bởi rule suppression/exclusion mà không có governance.
- [ ] Có kiểm tra data-quality độc lập và người chịu trách nhiệm sửa lỗi dữ liệu.

### 15.5. Tích hợp SAST/DAST và CI/CD

- [ ] Semgrep/CodeQL quét đúng source/commit, không missing files/rules quan trọng.
- [ ] ZAP thử đúng deployed build, account, session, seed và authenticated coverage.
- [ ] Finding không tự đóng chỉ vì scanner trả 0 alerts hoặc exit status 0.
- [ ] Dismiss/suppress trên tool không tự biến thành approved exception.
- [ ] Risk acceptance khi đi qua CI gate được kiểm **scope, expiry, approver, conditions**.
- [ ] Case expired/open hoặc missing evidence có quyết định HOLD/escalate đúng thẩm quyền.
- [ ] CI unit tests đã bao phủ **expired exception, scope mismatch, missing scanner coverage, missing verified closure, duplicate alerts**.
- [ ] DAST raw HTTP request/response và SAST excerpts được bảo vệ, không công khai cookie/token/PII.
- [ ] Report metric gắn revision, artifact, method version và policy version.

### 15.6. Hành động vận hành

- [ ] Có danh sách case hết hạn/đến hạn trong 7/14 ngày, không chỉ xem cuối tháng.
- [ ] CRITICAL/HIGH được ưu tiên theo impact và owner, không dựa vào tỷ lệ tổng.
- [ ] Có ngưỡng nhắc/escalation/phê duyệt gia hạn rõ ràng.
- [ ] Dashboard có age buckets, last approved extension và original breach.
- [ ] Có hành động theo case và người nhận, không chỉ một biểu đồ đẹp.
- [ ] Định nghĩa metric thay đổi được version hóa và có thông báo **break in series**.
- [ ] Báo cáo luôn chỉ ra **phần chưa biết** (unmeasured, data incomplete, scope blocked).

## 16. Bảng quyết định nhanh

| Tình huống | Phân loại đúng | Hành động |
|---|---|---|
| Approval hết hiệu lực, case chưa sửa | **Expired-open** | Escalate risk acceptance, review mitigation |
| Approval còn hiệu lực, sửa đã quá hạn | **Remediation overdue** | Escalate owner, giữ original breach |
| Gia hạn được duyệt sau khi đã miss | **Current plan may be valid; original SLA missed** | Lưu cả hai đồng hồ và extension count |
| Chờ phê duyệt ngoại lệ | **Pending unapproved risk** | Không tự cấp acceptance |
| Còn mở nhưng due chưa tới | **Not yet overdue** | Theo dõi leading indicators |
| Scanner báo trống do mất auth | **SCAN_HEALTH_FAILED** | Không close finding, khôi phục scan đúng scope |
| PR merge fix nhưng chưa verified | **NOT_VERIFIED_CLOSED** | Yêu cầu evidence trên artifact đúng |
| Ba alert cùng root cause | **Một canonical risk nếu triage xác nhận** | Giữ refs, tránh đếm trùng |
| Đã đóng muộn | **Late closure** | Vẫn thuộc due cohort, không được đếm on-time |
| Mẫu số của metric bằng 0 | **N/A** | Hiển thị count=0, không gán phần trăm thắng lợi |
| Critical expired trong overall rate thấp | **High-priority risk** | Review/escalate case cụ thể |
| Thiếu original due hoặc approver | **DATA_INCOMPLETE** | Sửa data contract trước khi publish |

## Tổng kết

**Đo tỷ lệ ngoại lệ quá hạn và mức tuân thủ thời hạn xử lý** đòi hỏi phân biệt rành mạch hai đồng hồ: **hiệu lực của quyết định chấp nhận rủi ro** và **deadline phải khắc phục, xác minh vấn đề bảo mật**. Một approval có thể hết hiệu lực trong khi remediation due chưa đến; một remediation có thể trễ dù approval vẫn còn hiệu lực. Để không đếm đôi, cần xác định riêng tập case **O(T), X(T), D(T)** và sử dụng phép hợp tập khi báo “có ít nhất một điều kiện quá hạn”.

Với **mức tuân thủ SLA**, nên ưu tiên **due-date cohort** có cả những case vẫn mở sau hạn, thay vì chỉ nhìn các ticket đã đóng. Trong ví dụ giả lập, **expired-open = 4/7 = 57,1%**, **either-condition = 5/7 = 71,4%**, **due-cohort SLA = 3/9 = 33,3%**, còn **closed-only on-time = 3/5 = 60%**. Các kết quả khác nhau vì câu hỏi và mẫu số khác nhau, không phải vì công thức nào “đẹp” hơn.

Trong **DEVSECOPS_SAST_DAST**, bằng chứng từ **Semgrep, CodeQL, OWASP ZAP** phải được triage thành **canonical finding**, gắn đúng owner, asset, revision và scope. Một alert bị dismiss, một rule bị exclude, một ZAP scan mất phiên hoặc một PR mới merge **không tự chứng minh đã remediation**. Theo dõi original due, approval validity, gia hạn có thẩm quyền, verified closure và dữ liệu sự kiện giúp chống việc xóa trễ bằng đổi deadline hoặc xóa cảnh báo.

Chỉ số đáng tin cậy cần đi cùng **tử số/mẫu số, snapshot/timezone, severity breakdown, data-health, scan-health và hành động escalation**. Mục tiêu cuối là **nhìn thấy rủi ro còn tồn tại, ngăn chấp nhận rủi ro vô thời hạn và cải thiện khả năng xử lý đúng hạn**, chứ không phải tối ưu màu xanh của dashboard.
