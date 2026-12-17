# Thiết kế báo cáo nhân sự theo quyền riêng tư và phạm vi sử dụng

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Xác định mục đích, người dùng và quyết định được phép hỗ trợ bằng báo cáo nhân sự.
2. Phân loại dữ liệu nhân sự theo mức nhạy cảm và rủi ro khi kết hợp dữ liệu.
3. Áp dụng nguyên tắc tối thiểu hóa dữ liệu, giới hạn mục đích và thời hạn lưu giữ.
4. Thiết kế mô hình dữ liệu nhân sự đúng grain, có lịch sử hiệu lực và lineage.
5. Chuẩn hóa các chỉ số headcount, FTE, turnover, absence và tuyển dụng.
6. Chọn mức tổng hợp phù hợp, nhận diện small-cell disclosure và nguy cơ suy luận ngược.
7. Thiết kế row-level security (RLS), column-level security (CLS) và quyền theo vai trò.
8. Kiểm soát export, download, subscription, chia sẻ file và dữ liệu self-service.
9. Kiểm thử quyền bằng persona đại diện và xác minh người dùng chỉ thấy dữ liệu thuộc phạm vi.
10. Công bố báo cáo nhân sự có định nghĩa, giới hạn, trạng thái dữ liệu và cơ chế kiểm tra định kỳ.

## 1. Vì sao báo cáo nhân sự cần kiểm soát riêng?

Báo cáo nhân sự (HR reporting/People Analytics) có thể giúp tổ chức lập kế hoạch nhân lực, theo dõi tuyển dụng, quản lý năng lực và hiểu xu hướng nghỉ việc. Tuy nhiên, dữ liệu nhân sự thường liên quan trực tiếp tới từng cá nhân và có thể ảnh hưởng tới cơ hội nghề nghiệp, thu nhập, quan hệ lao động hoặc quyền lợi của người lao động.

Một dashboard có thể hữu ích cho HR Director nhưng không phù hợp để mọi quản lý xem cùng một mức chi tiết. Ví dụ:

- Ban điều hành cần xu hướng headcount và chi phí nhân sự theo khối.
- HR Business Partner cần phân tích trong phạm vi đơn vị phụ trách.
- Line Manager cần số lượng nhân viên, vacancy và lịch nghỉ trong nhóm được giao.
- Recruiter cần pipeline ứng viên của requisition mình phụ trách.
- Payroll/Compensation cần dữ liệu lương theo nhiệm vụ được phân quyền.
- Nhân viên chỉ cần xem thông tin cá nhân hoặc quyền lợi của chính mình qua hệ thống phù hợp.

Nếu mọi người đều nhận cùng một file có dữ liệu chi tiết, việc “ẩn cột” hoặc đặt password cho sheet không tạo ra kiểm soát truy cập đầy đủ. File có thể được copy, tải xuống, gửi tiếp hoặc mở bằng công cụ khác.

Phạm vi module BUSINESS_INTELLIGENCE là: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Với báo cáo nhân sự, hệ thống BI cần giúp đúng người dùng trả lời đúng câu hỏi, đồng thời hạn chế dữ liệu cá nhân và chi tiết nhạy cảm được hiển thị hoặc chia sẻ.

## 2. Bắt đầu từ mục đích và phạm vi sử dụng

Trước khi chọn biểu đồ hoặc tạo semantic model, hãy viết rõ báo cáo dùng để làm gì.

### 2.1. Xác định câu hỏi nghiệp vụ

Ví dụ câu hỏi hợp lệ ở mức tổng hợp:

- Headcount theo khối, địa điểm và tháng thay đổi thế nào?
- Tỷ lệ nghỉ việc tự nguyện theo quý có xu hướng ra sao?
- Tuyển dụng mất bao nhiêu ngày từ lúc mở requisition đến khi nhận việc?
- Bộ phận nào có vacancy kéo dài vượt ngưỡng vận hành?
- Nhu cầu nhân lực dự kiến có phù hợp kế hoạch ngân sách không?
- Tỷ lệ vắng mặt theo nhóm vận hành có vượt ngưỡng cần xem xét không?

Các câu hỏi có thể cần dữ liệu chi tiết trong quy trình HR được ủy quyền, nhưng dashboard phổ thông nên ưu tiên số liệu tổng hợp. Không thu thập trường nhạy cảm chỉ vì “có thể hữu ích sau này”.

### 2.2. Viết purpose statement

Mẫu:

> Báo cáo [tên] hỗ trợ [nhóm người dùng] theo dõi [chỉ số/phạm vi] để [quyết định hoặc hành động]. Báo cáo chỉ hiển thị [mức chi tiết] trong [phạm vi tổ chức]. Dữ liệu [nhạy cảm] chỉ được truy cập bởi [vai trò được phê duyệt]. Báo cáo không dùng cho [mục đích ngoài phạm vi].

Ví dụ:

> Workforce Overview hỗ trợ Executive và HR Leadership lập kế hoạch nhân lực theo tháng ở mức khối và địa điểm. Báo cáo hiển thị headcount, FTE, hires, exits và vacancy ở mức tổng hợp. Thông tin lương cá nhân, hồ sơ sức khỏe, kỷ luật và đánh giá cá nhân không thuộc phạm vi dashboard này.

### 2.3. Xác định đối tượng, hành động và mức chi tiết

| Người dùng | Quyết định/nhiệm vụ | Mức dữ liệu phù hợp |
|---|---|---|
| Executive | Lập kế hoạch lực lượng lao động và ngân sách | Tổng hợp theo khối, địa điểm, tháng |
| HR Director | Theo dõi xu hướng và ưu tiên chương trình nhân sự | Tổng hợp theo domain, nhóm nhân sự |
| HRBP | Tư vấn cho đơn vị được giao | Tổng hợp theo phạm vi phụ trách; chi tiết khi có nhiệm vụ được phê duyệt |
| Line Manager | Phân công nguồn lực trong team | Headcount/vacancy và dữ liệu công việc cần thiết của team trực tiếp |
| Recruiter | Theo dõi ứng viên và requisition được giao | Chi tiết ứng viên thuộc requisition được phân quyền |
| Payroll/Compensation | Thực hiện nghiệp vụ lương | Chi tiết lương theo quyền nghiệp vụ chuyên biệt |
| Employee | Xem thông tin của bản thân | Self-service qua hệ thống được chỉ định |

Quyền phải dựa trên vai trò, quan hệ quản lý có hiệu lực và nhiệm vụ được phê duyệt. Chức danh cao hơn không tự động có quyền xem mọi trường nhạy cảm.

## 3. Phân loại dữ liệu nhân sự

Phân loại cần dựa trên chính sách dữ liệu của tổ chức và quy định áp dụng. Tên nhóm dưới đây là khung thiết kế; Data Owner, Privacy/Security Owner và HR cần phê duyệt cách phân loại cụ thể.

### 3.1. Các nhóm dữ liệu thường gặp

| Nhóm | Ví dụ | Rủi ro khi sử dụng |
|---|---|---|
| Workforce structure | Department, job family, location, grade band | Có thể nhận diện cá nhân ở nhóm nhỏ |
| Employment | Employee ID, hire date, status, manager | Liên kết trực tiếp với cá nhân |
| Compensation | Salary, bonus, allowance, equity | Rất nhạy cảm, có thể gây tổn hại nếu lộ |
| Performance | Rating, promotion, disciplinary status | Có thể ảnh hưởng nghề nghiệp |
| Attendance | Leave, absence, overtime, shift | Có thể tiết lộ hoàn cảnh cá nhân |
| Recruitment | CV, contact, interview notes, assessment | Chứa dữ liệu ứng viên và đánh giá |
| Health/Accommodation | Health-related leave, accommodation details | Nhạy cảm cao; cần giới hạn đặc biệt |
| Engagement/Survey | Survey response, free-text comments | Có nguy cơ nhận diện người trả lời |
| Learning | Course, certification, completion | Có thể tiết lộ hồ sơ phát triển cá nhân |

Không phải mọi trường trong cùng bảng đều có cùng mức nhạy cảm. Employee ID có thể là mã giả danh nhưng vẫn có thể liên kết lại với danh tính; salary không trở thành dữ liệu vô hại chỉ vì được đưa vào một bảng tổng hợp nhỏ.

### 3.2. Mức phân loại tham khảo

- **Public:** được phép công bố rộng rãi theo chính sách.
- **Internal:** chỉ dùng nội bộ, không chứa chi tiết nhạy cảm.
- **Confidential:** giới hạn theo nhóm công việc hoặc bộ phận.
- **Restricted/Highly Sensitive:** cần quyền chuyên biệt, logging và kiểm soát xuất dữ liệu nghiêm ngặt.

Phân loại phải áp dụng cho cả dataset, cột, report, export và bản sao được tạo ra. Khi một bảng tổng hợp chứa trường nhạy cảm hoặc cho phép suy ra cá nhân, không nên tự động hạ mức phân loại chỉ vì số dòng ít hơn.

### 3.3. Metadata cần ghi

Mỗi dataset/metric nên có:

- Data Owner và technical owner.
- Purpose và consumer scope.
- Classification.
- Grain và khóa.
- Trường nhạy cảm và quy tắc xử lý.
- Lineage và nguồn.
- Retention period.
- Quyền truy cập và cách phê duyệt.
- Data quality rules.
- Hạn chế sử dụng và ngày review.

## 4. Nguyên tắc bảo vệ quyền riêng tư

### 4.1. Tối thiểu hóa dữ liệu

Chỉ đưa vào báo cáo trường cần thiết cho câu hỏi nghiệp vụ. Nếu dashboard chỉ cần số lượng nhân viên theo phòng ban, thường không cần Employee Name, Email, Phone, Address hoặc Salary.

Trước khi thêm cột, hỏi:

1. Quyết định nào cần trường này?
2. Người dùng nào cần xem?
3. Có thể dùng nhóm tổng hợp hoặc band thay cho giá trị chi tiết không?
4. Có nguồn ít nhạy cảm hơn để trả lời câu hỏi không?
5. Khi nào trường này không còn cần thiết?

### 4.2. Giới hạn mục đích

Dữ liệu được thu thập cho payroll hoặc quản lý phúc lợi không tự động được phép tái sử dụng cho mọi phân tích hiệu suất. Mục đích mới cần được xem xét theo chính sách, cơ sở xử lý, thông báo và phê duyệt áp dụng.

### 4.3. Giảm khả năng nhận diện

Các kỹ thuật có thể gồm:

- Tổng hợp theo nhóm đủ lớn.
- Pseudonymization: thay mã định danh trực tiếp bằng mã giả, giữ bảng ánh xạ ở nơi kiểm soát riêng.
- Generalization: dùng age band, salary band hoặc nhóm địa lý rộng thay vì giá trị chính xác khi phù hợp.
- Suppression: không hiển thị ô có số lượng quá nhỏ.
- Rounding: làm tròn số liệu theo quy tắc được phê duyệt.
- Giới hạn dimension/filter có thể kết hợp để suy ra cá nhân.

Pseudonymization không đồng nghĩa anonymization. Nếu có thể dùng bảng ánh xạ hoặc kết hợp với nguồn khác để xác định người cụ thể, dữ liệu vẫn cần được bảo vệ.

### 4.4. Giới hạn thời gian lưu giữ

Giữ dữ liệu chi tiết trong thời gian cần thiết cho mục đích được duyệt. Sau đó áp dụng xóa, archive hoặc aggregate theo retention policy. Không giữ bản export cá nhân vô thời hạn chỉ vì có thể cần điều tra trong tương lai.

### 4.5. Kiểm soát truy cập và audit

- Least privilege: chỉ cấp quyền tối thiểu.
- Deny by default: mặc định từ chối khi chưa có quyền.
- Separation of duties: tách người phát triển, phê duyệt và quản trị dữ liệu nhạy cảm khi phù hợp.
- Access review: rà soát quyền định kỳ và khi thay đổi vai trò.
- Audit logging: ghi nhận truy cập, export, thay đổi quyền và thao tác quản trị phù hợp.
- Secure sharing: dùng workspace/folder được quản lý thay vì gửi file đính kèm tùy tiện.

## 5. Thiết kế mô hình dữ liệu nhân sự đúng grain

HR analytics có nhiều bảng theo các cấp độ khác nhau. Nếu nối trực tiếp các bảng chi tiết, số liệu có thể bị nhân hoặc lịch sử bị diễn giải sai.

### 5.1. Các fact table phổ biến

| Bảng | Grain tham khảo | Dữ liệu chính |
|---|---|---|
| Fact Workforce Snapshot | Một nhân viên tại một ngày snapshot | Employment status, department, location, FTE |
| Fact Employment Event | Một sự kiện nhân sự | Hire, transfer, promotion, leave, termination |
| Fact Absence | Một khoảng/ngày nghỉ theo quy tắc chuẩn | Absence type, duration, approval status |
| Fact Recruitment Application | Một ứng viên cho một requisition hoặc một application | Stage, source, timestamps |
| Fact Requisition | Một requisition theo snapshot hoặc sự kiện | Open date, close date, status, approved headcount |
| Fact Compensation Snapshot | Một nhân viên tại một kỳ hiệu lực | Salary/compensation, currency, pay basis |
| Fact Learning Activity | Một hoạt động học tập của một nhân viên | Course, enrollment, completion |

Fact Compensation Snapshot cần kiểm soát quyền riêng; không nên đưa vào semantic model phổ thông nếu dashboard không cần trường này.

### 5.2. Dimension và lịch sử

- Dim Date.
- Dim Organization.
- Dim Department.
- Dim Job Family/Job Level.
- Dim Location.
- Dim Employment Type.
- Dim Requisition.
- Dim Channel/Recruitment Source.

Tổ chức thường xuyên đổi tên phòng ban, chuyển nhân viên hoặc thay đổi manager. Nếu cần báo cáo lịch sử, phải xác định dùng cơ cấu tại thời điểm phát sinh hay cơ cấu hiện tại.

### 5.3. Sơ đồ logic

~~~mermaid
flowchart TD
    D[Dim Date] --> W[Fact Workforce Snapshot]
    O[Dim Organization] --> W
    E[Dim Employment Type] --> W
    D --> H[Fact Employment Event]
    O --> H
    D --> A[Fact Absence]
    O --> A
    D --> R[Fact Recruitment Application]
    Q[Dim Requisition] --> R
    S[Dim Recruitment Source] --> R
    D --> C[Fact Compensation Snapshot]
    O --> C
    P[Privacy and Access Policy] --> M[Semantic Model / Reports]
    W --> M
    H --> M
    A --> M
    R --> M
~~~

Đây là sơ đồ khái niệm. Quyền truy cập cần được thực thi trong lớp dữ liệu/semantic hoặc nền tảng có kiểm soát, không chỉ bằng filter ở giao diện.

### 5.4. Tránh join fanout

Ví dụ một nhân viên có nhiều dòng absence trong tháng và nhiều employment events. Join hai bảng trực tiếp theo Employee ID có thể nhân dòng và làm tăng số ngày nghỉ hoặc số sự kiện.

Giải pháp:

- Giữ fact ở grain tự nhiên.
- Tổng hợp từng fact về grain chung trước khi join.
- Dùng dimension dùng chung và measure riêng.
- Xác định rõ snapshot date và effective date.
- Kiểm tra cardinality và khóa trước khi công bố.

Không dùng DISTINCT để che lỗi fanout nếu chưa hiểu grain. Cách đó có thể loại bỏ các bản ghi hợp lệ.

## 6. Chuẩn hóa chỉ số nhân sự

Mỗi KPI cần có metric contract: tên, mục đích, grain, tử số, mẫu số, ngày hiệu lực, quy tắc bao gồm/loại trừ, đơn vị, owner và giới hạn sử dụng.

### 6.1. Headcount

Headcount là số nhân viên đáp ứng điều kiện employment status tại một thời điểm snapshot.

\[
\text{Headcount}_{t}=\text{COUNT DISTINCT Employee}
\]

Điều kiện bao gồm phải được thống nhất: active, paid leave, long-term leave, contractor, intern hay contingent worker. Không tự cộng tất cả nhóm lao động nếu câu hỏi chỉ hỏi employee headcount.

### 6.2. Full-Time Equivalent (FTE)

FTE quy đổi thời lượng làm việc theo chuẩn toàn thời gian:

\[
\text{FTE}=\sum_i
\frac{\text{Contracted Hours}_i}
{\text{Standard Full-Time Hours}}
\]

Ví dụ nhân viên làm 20 giờ/tuần trong khi chuẩn là 40 giờ/tuần tương đương 0,5 FTE. Quy tắc tính FTE cần xác định cách xử lý nghỉ dài hạn, hợp đồng thay đổi giữa kỳ và nhân sự theo ca.

### 6.3. Turnover rate

Một định nghĩa tham khảo:

\[
\text{Turnover Rate}=
\frac{\text{Số nhân viên rời tổ chức trong kỳ}}
{\text{Headcount bình quân trong kỳ}}\times100\%
\]

Headcount bình quân có thể tính bằng trung bình đầu kỳ/cuối kỳ hoặc trung bình snapshot theo ngày/tháng. Phải ghi rõ phương pháp. Có thể tách voluntary, involuntary, retirement và end-of-contract nếu chính sách báo cáo cho phép.

### 6.4. Absence rate

Một định nghĩa tham khảo:

\[
\text{Absence Rate}=
\frac{\text{Số giờ/ngày vắng mặt thuộc phạm vi}}
{\text{Tổng giờ/ngày làm việc theo kế hoạch}}\times100\%
\]

Loại nghỉ nào được tính phải được HR Policy Owner phê duyệt. Tránh công bố chi tiết loại nghỉ có thể tiết lộ tình trạng cá nhân nếu không cần thiết.

### 6.5. Time to Fill và Time to Hire

- **Time to Fill:** thời gian từ khi requisition được phê duyệt/mở đến khi vị trí được lấp đầy, theo mốc đã định nghĩa.
- **Time to Hire:** thời gian từ một mốc trong hành trình ứng viên (thường từ khi ứng tuyển) đến khi ứng viên chấp nhận offer hoặc mốc kết thúc được thống nhất.

Hai chỉ số có thể dùng start/end date khác nhau. Không so sánh nếu chưa chuẩn hóa cách tính và cách xử lý requisition tạm dừng.

### 6.6. Các KPI khác

| KPI | Định nghĩa cần chốt |
|---|---|
| Vacancy Rate | Vị trí trống / tổng vị trí được duyệt |
| Offer Acceptance Rate | Offer được chấp nhận / offer hợp lệ đã gửi |
| Cost per Hire | Chi phí tuyển dụng trong phạm vi / số hire đủ điều kiện |
| Internal Mobility Rate | Số nhân viên có dịch chuyển nội bộ / population đủ điều kiện |
| Training Completion | Người hoàn tất / người được giao học |
| Span of Control | Số direct reports trên một manager theo snapshot |
| Retention Rate | Tỷ lệ nhân viên còn lại trong cohort sau thời gian xác định |

Không suy diễn hiệu suất cá nhân từ một KPI tổng hợp. Các chỉ số nhân sự phản ánh cấu trúc và xu hướng, không tự giải thích nguyên nhân hoặc đánh giá giá trị của một nhân viên.

## 7. Tổng hợp và bảo vệ nhóm có quy mô nhỏ

### 7.1. Small-cell disclosure

Một ô báo cáo có ít người có thể làm lộ danh tính hoặc thuộc tính của họ. Ví dụ, nếu một nhóm chỉ có hai nhân viên và dashboard hiển thị số người nghỉ việc là một, người xem có thể suy ra ai đã nghỉ.

Tổ chức có thể đặt ngưỡng hiển thị tối thiểu, chẳng hạn không hiển thị số đếm hoặc tỷ lệ khi nhóm có ít hơn một ngưỡng được phê duyệt. Ngưỡng cụ thể phải dựa trên đánh giá rủi ro và chính sách, không có một con số phù hợp cho mọi tổ chức.

### 7.2. Suppression và complementary suppression

- **Primary suppression:** ẩn ô trực tiếp có số lượng nhỏ.
- **Complementary suppression:** ẩn thêm một hoặc nhiều ô khác để người xem không thể suy ra ô đã ẩn bằng phép trừ từ tổng.

Ví dụ:

| Department | Exits |
|---|---:|
| Sales | 12 |
| Finance | Suppressed |
| HR | 8 |
| Total | 23 |

Giả sử Finance có 3 exits, thấp hơn ngưỡng 5. Nếu chỉ ẩn Finance nhưng vẫn hiển thị Sales, HR và Total, người xem tính được Finance = 23 - 12 - 8 = 3. Vì vậy, có thể cần ẩn thêm một ô hoặc tổng theo chính sách complementary suppression.

### 7.3. Kiểm soát suy luận qua filter

Ngay cả khi mỗi ô đều đạt ngưỡng, người dùng có thể lọc liên tiếp:

- Toàn bộ phòng ban.
- Trừ một phòng ban.
- Một địa điểm.
- Một job level.
- Một khoảng tuổi hoặc nhóm thâm niên.

So sánh các kết quả có thể làm lộ số liệu nhóm nhỏ. Vì vậy:

- Giới hạn số dimension có thể kết hợp.
- Không cho phép filter tạo nhóm cực nhỏ nếu không cần.
- Áp dụng suppression nhất quán ở mọi visual, export và API.
- Kiểm tra chênh lệch giữa truy vấn tổng và truy vấn đã loại một nhóm.
- Theo dõi query patterns có nguy cơ differencing.

### 7.4. Generalization và banding

Thay giá trị chi tiết bằng nhóm rộng khi mục đích cho phép:

- Age band thay vì ngày sinh.
- Salary band thay vì mức lương chính xác.
- Tenure band thay vì ngày bắt đầu làm việc.
- Region lớn thay vì địa điểm quá nhỏ.
- Job family thay vì chức danh hiếm.

Banding làm giảm độ chi tiết nhưng vẫn hỗ trợ phân tích xu hướng. Cần kiểm tra nhóm hiếm và tổ hợp nhiều dimension.

### 7.5. Rounding và giới hạn tỷ lệ

Làm tròn số đếm hoặc tỷ lệ có thể giảm khả năng suy ra chính xác, nhưng không thay thế suppression khi rủi ro cao. Rounding cũng có thể gây tổng các nhóm không bằng tổng chung; cần giải thích trong report.

## 8. Thiết kế quyền truy cập theo vai trò và tổ chức

### 8.1. Role-based access

Phân quyền theo nhiệm vụ:

- Executive: chỉ xem tổng hợp được phê duyệt.
- HR Leadership: xem các domain tổng hợp và drill-down được duyệt.
- HRBP: xem phạm vi đơn vị phụ trách.
- Line Manager: xem dữ liệu công việc cần thiết của nhóm trực tiếp.
- Recruiter: xem ứng viên thuộc requisition được giao.
- Compensation/Payroll: xem trường lương theo nghiệp vụ chuyên biệt.
- Employee: chỉ xem dữ liệu của bản thân qua kênh phù hợp.
- BI Developer: phát triển trong môi trường được kiểm soát; không tự động có quyền production restricted data.

Không cấp quyền chỉ dựa trên tên chức danh. Dùng group/role được quản lý và xác minh quan hệ tổ chức có hiệu lực.

### 8.2. RLS theo manager hierarchy

RLS có thể dựa trên:

- User identity/UPN.
- Bảng ánh xạ user-to-organization.
- Manager hierarchy có effective_from/effective_to.
- Scope HRBP hoặc business unit được phê duyệt.

Khi nhân viên chuyển đơn vị hoặc manager thay đổi, quyền phải phản ánh đúng thời điểm. Cần xác định báo cáo lịch sử dùng hierarchy hiện tại hay hierarchy tại thời điểm snapshot.

### 8.3. CLS và trường nhạy cảm

CLS hạn chế khả năng xem một số cột, ví dụ:

- Salary amount.
- Bonus/Equity.
- Personal contact details.
- Sensitive absence category.
- Individual performance rating.

Ẩn cột trong visual hoặc sheet không thay thế CLS ở lớp dữ liệu. Kiểm tra cả query, export, semantic model và API.

### 8.4. Deny by default và kiểm thử negative access

Kiểm tra hai hướng:

- Positive test: người được phép có thể truy cập đúng dữ liệu.
- Negative test: người không được phép không thể truy cập qua bất kỳ đường nào.

Ví dụ:

| Persona | Dữ liệu được xem | Negative test |
|---|---|---|
| Manager North | Tổng hợp và thông tin công việc của team trực tiếp | Không thấy team South |
| HRBP North | Phạm vi đơn vị được giao | Không xem compensation nếu role không cho phép |
| Recruiter A | Ứng viên requisition A | Không xem hồ sơ requisition B |
| Executive | Tổng hợp workforce | Không truy cập employee-level salary |
| Employee | Hồ sơ của chính mình | Không truy cập hồ sơ đồng nghiệp |

Test bằng tài khoản thật hoặc test identity có cùng group/attribute. Không dùng Admin để kết luận RLS đúng vì quyền quản trị có thể bỏ qua một số bộ lọc.

## 9. Kiểm soát export, chia sẻ và lưu giữ

Một dashboard được bảo vệ tốt vẫn có thể bị lộ dữ liệu qua file export, email subscription hoặc bản sao.

### 9.1. Export và download

Xác định:

- Ai được export summarized data?
- Ai được export underlying/detail data?
- Có được tải workbook hoặc PBIX không?
- File có chứa dữ liệu Restricted không?
- Có watermark/classification label không?
- File export được lưu ở đâu và trong bao lâu?
- Có audit log và quy trình thu hồi không?

Tắt hoặc giới hạn export khi không cần cho nhiệm vụ. Nếu cần export, ưu tiên dữ liệu đã tổng hợp và kiểm soát quyền trên vị trí lưu trữ.

### 9.2. Subscription và email

Trước khi bật lịch gửi:

- Xác minh người nhận và group.
- Xác minh nội dung email/attachment có dữ liệu nhạy cảm không.
- Kiểm tra người nhận thay đổi vai trò hoặc rời tổ chức.
- Hạn chế gửi file detail qua email.
- Kiểm tra link có yêu cầu đăng nhập và enforce quyền hay không.

### 9.3. Excel và file chia sẻ

Không coi Protect Sheet, Hide Column hoặc password workbook là ranh giới bảo mật dữ liệu. Người nhận có thể copy, mở query, tải file hoặc truy cập bản nguồn nếu quyền không được kiểm soát.

Đối với workbook nhân sự:

- Lưu trong SharePoint/OneDrive hoặc kho được quản lý.
- Cấp quyền theo group và kiểm tra kế thừa folder.
- Không gửi file Restricted qua email cá nhân.
- Xóa bản export tạm theo retention policy.
- Không nhúng credential vào Power Query hoặc connection string.
- Kiểm tra hidden sheets, pivot cache và external links trước khi chia sẻ.

## 10. Triển khai theo nền tảng BI

### 10.1. Power BI

Kiểm tra:

1. Workspace role và app audience.
2. Semantic model Read/Build permissions.
3. Dynamic RLS dựa trên identity và mapping table.
4. OLS/CLS hoặc biện pháp bảo vệ cột phù hợp.
5. Export data, Analyze in Excel, download PBIX và sharing settings.
6. Gateway/service identity và quyền nguồn.
7. RLS test bằng Viewer persona, không chỉ Admin/Member.
8. Refresh history và access audit phù hợp.

Workspace role có thể cho phép người dùng chỉnh sửa hoặc quản trị model và không chịu cùng hành vi RLS như Viewer. Cần kiểm tra quyền thực tế theo loại role và cấu hình tenant.

### 10.2. Tableau

Kiểm tra:

- Site role và project/workbook/data source permissions.
- User filters hoặc data policies ở lớp phù hợp.
- Group membership và quyền kế thừa.
- Download Full Data, Download Workbook, Web Edit và Share.
- Tableau Cloud/Server identity mapping.
- Extract chứa trường nhạy cảm và bản tải xuống.

Filter trên worksheet không phải biện pháp bảo mật nếu người dùng có thể truy cập published data source hoặc tải underlying data.

### 10.3. Looker

Kiểm tra:

- Roles, permission sets và model sets.
- Folder/content access.
- User attributes và access_filter.
- access_grant cho dimension/Explore khi phù hợp.
- Quyền download, schedule, API và embed.
- Model SQL và join không vô tình đưa cột Restricted vào Explore.

Kiểm thử bằng user attributes thực tế; không giả định dashboard filter sẽ bảo vệ Explore hoặc API.

### 10.4. Excel và Google Sheets

Kiểm tra:

- Quyền file và folder.
- Quyền nguồn dữ liệu bên ngoài.
- Power Query connection và credentials.
- Hidden sheets, named ranges, Pivot cache và external links.
- Export, copy, print và download.
- Thời hạn lưu và người sở hữu workbook.

Nếu nhiều người cần báo cáo thường xuyên, ưu tiên semantic model có kiểm soát và report được publish thay vì phát tán nhiều workbook chứa bản sao dữ liệu cá nhân.

## 11. Kiểm tra chất lượng và tính đúng của báo cáo nhân sự

### 11.1. Data quality

Các test quan trọng:

- Employee key duy nhất ở đúng grain snapshot.
- Snapshot date không null.
- Employment status thuộc miền hợp lệ.
- Effective date không chồng lấn ngoài quy tắc.
- Department/manager mapping tồn tại.
- Hire/termination events không bị duplicate.
- Compensation table chỉ được cấp cho role có quyền.
- Absence categories được phân loại theo policy.
- Headcount đối soát với HRIS theo cùng cutoff.

### 11.2. Ví dụ SQL headcount theo phòng ban

Giả sử fact_workforce_snapshot có một dòng cho mỗi employee_id tại mỗi snapshot_date và chỉ giữ nhân viên thuộc population được phê duyệt:

~~~sql
SELECT
  snapshot_date,
  department_group,
  COUNT(DISTINCT employee_id) AS headcount,
  SUM(fte_value) AS total_fte
FROM mart.fact_workforce_snapshot
WHERE snapshot_date = DATE '2026-03-31'
  AND employment_status IN ('Active', 'Paid Leave')
GROUP BY snapshot_date, department_group
ORDER BY department_group;
~~~

Không đưa employee_id vào output cho người xem tổng hợp. Query ví dụ cần được chạy trong môi trường có quyền phù hợp và output phải qua small-cell policy trước khi công bố.

### 11.3. Ví dụ SQL suppression

Ví dụ sau minh họa ngưỡng hiển thị tối thiểu 5 nhân viên. Đây chỉ là ngưỡng giả định để học cách triển khai; tổ chức phải phê duyệt ngưỡng và kiểm tra complementary suppression cùng khả năng suy luận qua filter.

~~~sql
WITH department_counts AS (
  SELECT
    snapshot_date,
    department_group,
    COUNT(DISTINCT employee_id) AS headcount
  FROM mart.fact_workforce_snapshot
  WHERE snapshot_date = DATE '2026-03-31'
    AND employment_status IN ('Active', 'Paid Leave')
  GROUP BY snapshot_date, department_group
)
SELECT
  snapshot_date,
  department_group,
  CASE
    WHEN headcount < 5 THEN NULL
    ELSE headcount
  END AS reportable_headcount,
  CASE
    WHEN headcount < 5 THEN 'Suppressed'
    ELSE 'Visible'
  END AS disclosure_status
FROM department_counts;
~~~

Không hiển thị giá trị null như số 0. Người dùng cần biết ô bị suppression theo policy. Trong hệ thống thực tế, suppression phải được áp dụng nhất quán ở semantic layer, visual, export và API; không chỉ trong một query của dashboard.

Ngưỡng không chỉ áp dụng cho headcount. Nếu một nhóm có ít người, các chỉ số hires, exits, absence, promotion hoặc compensation có thể tiết lộ thông tin tương tự. Ví dụ People Team trong bài thực hành có 3 người, 0 hires và 1 exit; không nên chỉ ẩn headcount rồi vẫn hiển thị hires/exits. Cần áp dụng disclosure policy cho từng measure, numerator, denominator và tỷ lệ, đồng thời kiểm tra khả năng suy luận khi người dùng kết hợp các kỳ.

### 11.4. Complementary suppression

Nếu dashboard hiển thị tổng toàn công ty và tất cả phòng ban trừ một phòng ban nhỏ, người dùng có thể suy ra giá trị bị ẩn. Cần:

- Ẩn thêm ô bổ sung khi cần.
- Không cho phép truy vấn tổng và truy vấn phần bù tạo ra phép trừ đơn giản.
- Kiểm tra các filter combinations.
- Xem xét giới hạn truy vấn lặp và lịch sử truy vấn nếu nền tảng hỗ trợ.
- Review output trước khi cho phép download.

### 11.5. Đối soát KPI

Headcount cần đối soát với HRIS theo:

- Snapshot date và cutoff.
- Population được tính.
- Employment status.
- Loại nhân sự.
- Cách xử lý nghỉ dài hạn, nhân viên mới và nhân viên chấm dứt giữa kỳ.

Turnover cần đối soát số exits và average headcount. Time to Fill cần thống nhất ngày mở requisition và ngày lấp đầy. Không ép dashboard khớp một báo cáo khác nếu hai báo cáo dùng population hoặc cutoff khác nhau; phải giải thích và chuẩn hóa định nghĩa trước.

## 12. Vòng đời cấp quyền và rà soát định kỳ

Quyền nhân sự thay đổi theo tổ chức. Một manager chuyển sang phòng ban khác có thể cần mất quyền xem nhóm cũ và được cấp quyền cho nhóm mới.

### 12.1. Joiner, mover, leaver

- **Joiner:** cấp quyền tối thiểu theo vai trò mới sau phê duyệt.
- **Mover:** cập nhật group, manager hierarchy và phạm vi dữ liệu khi chuyển bộ phận.
- **Leaver:** thu hồi quyền, session, token và subscription liên quan theo quy trình.

Không dựa vào file mapping cập nhật thủ công mà không có owner và lịch đồng bộ.

### 12.2. Rà soát quyền

Đặt lịch review:

- Nhóm Restricted/Highly Sensitive: theo chu kỳ ngắn hơn và khi có thay đổi nhân sự.
- HRBP/Manager scope: khi hierarchy thay đổi và review định kỳ.
- Service accounts: rà soát owner, purpose, scope và credential rotation.
- Export/subscriptions: rà soát người nhận và nội dung.

Tần suất cụ thể do Security/HR Data Owner quyết định theo rủi ro và chính sách tổ chức.

### 12.3. Audit evidence

Lưu:

- Người phê duyệt quyền.
- Role/group được cấp.
- Phạm vi dữ liệu.
- Thời điểm cấp, thay đổi và thu hồi.
- Kết quả positive/negative access tests.
- Export/download events theo chính sách.
- Các exception/waiver và ngày hết hạn.

## 13. Công bố báo cáo nhân sự an toàn

Một báo cáo sẵn sàng sử dụng cần có:

- Purpose statement.
- Owner và contact.
- Consumer scope và role matrix.
- Data classification.
- Metric definitions và population.
- Snapshot date/data-as-of.
- Suppression threshold và giới hạn sử dụng.
- Known limitations.
- Lineage và nguồn tham chiếu.
- Retention và export policy.
- Kênh yêu cầu quyền hoặc báo lỗi.

Trên dashboard, hiển thị ghi chú dễ hiểu như:

> Báo cáo này hiển thị dữ liệu nhân sự ở mức tổng hợp cho mục đích lập kế hoạch lực lượng lao động. Một số nhóm có quy mô nhỏ được ẩn theo chính sách bảo vệ quyền riêng tư. Không sử dụng dữ liệu ngoài phạm vi vai trò được cấp.

Không công bố chi tiết quy tắc bảo mật theo cách giúp người dùng vượt qua kiểm soát. Hướng dẫn người dùng liên hệ owner nếu cần quyền hoặc số liệu ở mức chi tiết hơn.

## 14. Tình huống thực hành: Workforce Overview

Một tổ chức muốn triển khai Workforce Overview cho Executive, HRBP và Line Manager. Dashboard cần hiển thị headcount, FTE, hires, exits và turnover rate theo tháng, department group và location.

Dữ liệu giả lập tại snapshot 31/03:

| Department Group | Headcount | FTE | Hires trong tháng | Exits trong tháng |
|---|---:|---:|---:|---:|
| Sales | 42 | 39,5 | 4 | 2 |
| Operations | 28 | 27,0 | 2 | 1 |
| Finance | 8 | 8,0 | 1 | 0 |
| People Team | 3 | 3,0 | 0 | 1 |
| **Total** | **81** | **77,5** | **7** | **4** |

Giả định:

- Headcount gồm Active và Paid Leave tại snapshot date.
- FTE được tính theo contracted hours / standard full-time hours.
- Hires và exits là event trong tháng, không phải snapshot.
- Tổ chức dùng ngưỡng hiển thị tối thiểu 5 người cho ví dụ này.
- Số liệu giả lập không đại diện cho dữ liệu của một tổ chức thực tế.

Yêu cầu:

1. Viết purpose statement và xác định consumer scope cho ba persona.
2. Chọn fact table và grain cho snapshot, hires và exits.
3. Xác định trường nào không cần đưa vào dashboard tổng hợp.
4. Thiết kế RLS scope cho HRBP và Line Manager.
5. Xác định nhóm nào cần suppression.
6. Giải thích vì sao chỉ ẩn People Team nhưng vẫn hiển thị Total có thể làm lộ số liệu.
7. Viết test positive/negative cho Executive, HRBP, Manager và Employee.
8. Đề xuất cách kiểm tra export, subscription và file Excel.
9. Nêu cách đối soát headcount với HRIS.
10. Xác định metadata và evidence cần có trước khi publish.

### Gợi ý tự đối chiếu

- Headcount tổng giả lập = 81.
- FTE tổng giả lập = 77,5.
- People Team có 3 người, thấp hơn ngưỡng minh họa 5 nên không hiển thị số chi tiết.
- Nếu chỉ ẩn People Team nhưng hiển thị tổng 81 và các nhóm còn lại, có thể suy ra People Team = 3.
- Cần complementary suppression hoặc tổng hợp ở cấp cao hơn theo policy.
- Executive chỉ xem tổng hợp; HRBP và Manager chỉ xem phạm vi được phê duyệt.
- Không đưa salary, health details, personal contact hoặc performance rating vào dashboard nếu không cần cho mục đích đã duyệt.

## 15. Checklist trước khi publish

### Purpose và dữ liệu

- [ ] Purpose statement và consumer scope được phê duyệt.
- [ ] Mỗi metric có definition, population, grain và owner.
- [ ] Data classification và lineage được ghi nhận.
- [ ] Chỉ giữ các trường cần thiết cho quyết định.
- [ ] Snapshot date, effective date và data-as-of rõ ràng.
- [ ] Headcount/FTE/turnover/absence/recruitment được đối soát.

### Privacy và disclosure

- [ ] Small-cell threshold được owner phê duyệt.
- [ ] Primary và complementary suppression được kiểm tra.
- [ ] Filter combinations không cho suy luận ngược dễ dàng.
- [ ] Pseudonymization/generalization được áp dụng đúng mục đích.
- [ ] Retention và export policy được xác định.
- [ ] Không hiển thị dữ liệu nhạy cảm ngoài purpose.

### Access và vận hành

- [ ] Role matrix và least privilege được review.
- [ ] RLS/CLS chạy ở lớp bảo vệ phù hợp.
- [ ] Positive và negative tests PASS.
- [ ] Manager hierarchy và joiner/mover/leaver được cập nhật.
- [ ] Export, subscription, API và file sharing được kiểm tra.
- [ ] Audit evidence và owner được lưu.
- [ ] Có quy trình review quyền và xử lý incident.

## Ghi nhớ

**Báo cáo nhân sự tốt phải trả lời đúng câu hỏi nghiệp vụ trong phạm vi quyền được phép.** Hãy xác định purpose và persona trước khi chọn dữ liệu; dùng grain, metric contract và snapshot nhất quán; tổng hợp và suppression để giảm nguy cơ nhận diện; thực thi RLS/CLS ở lớp dữ liệu; kiểm tra export và đường truy cập phụ; rà soát quyền khi tổ chức thay đổi. Một dashboard có số liệu đúng nhưng lộ dữ liệu ngoài phạm vi vẫn chưa phải sản phẩm BI an toàn.

## Tài liệu tham khảo

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework)
- [UK Information Commissioner's Office — Anonymisation](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-sharing/anonymisation/)
- [Microsoft Learn — Row-level security in Power BI](https://learn.microsoft.com/power-bi/enterprise/service-admin-rls)
- [Microsoft Learn — Object-level security](https://learn.microsoft.com/power-bi/enterprise/service-admin-ols)
- [Tableau Help — Data policies](https://help.tableau.com/current/server/en-us/data_policies.htm)
- [Google Cloud — Looker access filters](https://cloud.google.com/looker/docs/access_filters)
- [Google Cloud — Looker access grants](https://cloud.google.com/looker/docs/access-grants)
- [Google Cloud — Looker user attributes](https://cloud.google.com/looker/docs/admin-panel-users-user-attributes)
