# Theo dõi mức sử dụng và nhận diện rào cản tiếp nhận

> **Chương:** Tiếp nhận sử dụng  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt người được cấp quyền, người đã đăng nhập, người dùng hoạt động và người dùng tạo ra giá trị nghiệp vụ.
- Xây dựng adoption funnel từ đủ điều kiện sử dụng đến hành vi phân tích có ý nghĩa.
- Định nghĩa DAU, WAU, MAU, activation, retention, stickiness và feature adoption nhất quán.
- Phân tích mức sử dụng theo vai trò, phòng ban, use case, workspace và cohort.
- Thu thập usage telemetry với mục đích rõ ràng và bảo vệ quyền riêng tư.
- Kết hợp usage analytics với khảo sát, phỏng vấn và quan sát quy trình để tìm rào cản.
- Phân biệt vấn đề nhận biết, quyền truy cập, kỹ năng, chất lượng dữ liệu, hiệu năng và mức phù hợp nghiệp vụ.
- Thiết kế dashboard adoption và chương trình cải thiện có owner, mục tiêu và thời hạn.
- Đo lường thay đổi trước/sau và liên hệ adoption với kết quả kinh doanh.
- Tránh các chỉ số phù phiếm hoặc cách theo dõi người dùng gây mất niềm tin.

## 2. Adoption BI là gì?

User adoption là mức độ người dùng mục tiêu thực sự chấp nhận và sử dụng sản phẩm BI trong công việc. Adoption không chỉ là số tài khoản đã tạo hoặc số license đã cấp. Một người có license nhưng chưa từng mở báo cáo chưa được xem là người dùng hoạt động; một người mở dashboard một lần nhưng không hiểu hoặc không dùng kết quả cũng chưa chứng minh BI đã được tiếp nhận thành công.

Cần phân biệt bốn lớp:

1. **Eligibility:** người có nhu cầu và đủ điều kiện được sử dụng.
2. **Access/provisioning:** người đã được cấp tài khoản, license và quyền phù hợp.
3. **Usage:** người thực hiện hành vi sử dụng có ý nghĩa trong khoảng thời gian xác định.
4. **Value/outcome:** thông tin BI được dùng để thay đổi hoặc hỗ trợ một quyết định, quy trình hay kết quả nghiệp vụ.

### 2.1. Adoption không đồng nghĩa với login

Ví dụ:

- Nhân viên đăng nhập portal nhưng không mở report: có login, chưa có meaningful usage.
- Người dùng mở dashboard rồi thoát vì số liệu không tin cậy: có view event nhưng adoption yếu.
- Analyst dùng Explore, drill và export để lập kế hoạch tồn kho: có hành vi phân tích.
- Quản lý dùng KPI chuẩn trong họp điều hành và điều chỉnh phân bổ hàng: có bằng chứng về giá trị sử dụng.

Do đó, cần xác định hành vi có ý nghĩa cho từng use case thay vì coi mọi lần mở trang là adoption.

### 2.2. Adoption phải gắn với mục đích BI

Với BUSINESS_INTELLIGENCE, sản phẩm BI được xây để chuẩn hóa chỉ số, mô hình dữ liệu, báo cáo và dashboard phục vụ quyết định. Mức adoption cần trả lời:

- Đúng nhóm người cần BI đã tiếp cận được chưa?
- Họ có tìm thấy báo cáo liên quan công việc không?
- Họ có hiểu KPI và tin cậy dữ liệu không?
- Họ có sử dụng báo cáo lặp lại trong quy trình không?
- Có quyết định hoặc kết quả nào được cải thiện không?

## 3. Xây dựng adoption funnel

Adoption funnel mô tả hành trình từ đối tượng mục tiêu đến người dùng lặp lại và tạo giá trị.

~~~text
Eligible audience
       |
       v
Provisioned / Access granted
       |
       v
First meaningful use
       |
       v
Activated user
       |
       v
Repeat / Retained usage
       |
       v
Workflow adoption
       |
       v
Business outcome
~~~

### 3.1. Định nghĩa từng bước

| Giai đoạn | Định nghĩa cần thống nhất | Ví dụ |
|---|---|---|
| Eligible | Người thuộc nhóm có nhu cầu/use case được xác định | 200 quản lý cửa hàng |
| Provisioned | Đã cấp tài khoản, license và quyền | 180 người |
| First meaningful use | Đã thực hiện hành vi nghiệp vụ có ý nghĩa lần đầu | Mở Sales report và chọn Store được giao |
| Activated | Hoàn thành hành vi activation trong cửa sổ quy định | 140 người trong 14 ngày đầu |
| Repeat user | Quay lại sử dụng theo nhịp phù hợp use case | 110 người dùng ở ít nhất 2 tuần |
| Workflow adopted | BI được dùng trong quy trình chính thức | Báo cáo được dùng trong họp vận hành |
| Outcome observed | Có kết quả nghiệp vụ được theo dõi | Giảm thời gian chuẩn bị báo cáo |

### 3.2. Chọn hành vi activation

Activation không giống nhau giữa các vai trò:

- Executive: xem KPI trọng yếu và mở drill-down cần thiết trước cuộc họp.
- Store Manager: xem Sales/Inventory của Store mình và sử dụng bộ lọc ngày.
- Analyst: tạo phân tích từ semantic model đã được chứng nhận.
- Finance: đối soát actual với budget và lưu kết quả theo quy trình.
- Sales: xem pipeline hoặc performance của nhóm được giao.

Chọn một hoặc vài hành vi có ý nghĩa và có thể quan sát được. Không định nghĩa activation bằng một thao tác hình thức chỉ để tăng tỷ lệ.

## 4. Định nghĩa các chỉ số adoption

Mỗi chỉ số phải có metric contract: tên, mục đích, tử số, mẫu số, cửa sổ thời gian, timezone, loại sự kiện, điều kiện loại trừ và owner.

### 4.1. Active users

| Chỉ số | Định nghĩa tham khảo |
|---|---|
| DAU | Số user duy nhất có meaningful activity trong một ngày |
| WAU | Số user duy nhất có meaningful activity trong 7 ngày gần nhất |
| MAU | Số user duy nhất có meaningful activity trong 30 ngày gần nhất |
| Average DAU | Trung bình số DAU của các ngày trong kỳ |
| Returning users | User đã active trước đó và tiếp tục active trong kỳ hiện tại |

Phải ghi rõ cửa sổ rolling hay calendar. WAU rolling 7 ngày khác với WAU theo tuần lịch; MAU rolling 30 ngày khác với MAU theo tháng lịch.

### 4.2. Activation rate

~~~text
Activation Rate
  = Activated Eligible Users / Eligible Provisioned Users * 100
~~~

Tổ chức có thể chọn mẫu số là toàn bộ eligible audience hoặc người đã được provision. Phải ghi rõ cách chọn. Không thay mẫu số giữa các kỳ khi so sánh xu hướng.

### 4.3. Adoption rate

~~~text
Adoption Rate
  = Meaningfully Active Target Users / Eligible Target Users * 100
~~~

Chỉ số này trả lời tỷ lệ nhóm mục tiêu đang dùng BI có ý nghĩa. Người dùng bị loại khỏi phạm vi, nghỉ việc hoặc chưa có use case cần được xử lý theo quy tắc mẫu số.

### 4.4. Retention rate

Một cách tính cohort retention:

~~~text
Retention Rate at Period N
  = Users in Cohort Active in Period N / Users in Original Cohort * 100
~~~

Cần xác định cohort theo tuần/tháng activation, kỳ N là tuần hay tháng sau activation và hành vi nào được coi là active.

### 4.5. Stickiness

~~~text
Stickiness
  = Average DAU / MAU * 100
~~~

Chỉ số này thể hiện tỷ lệ MAU sử dụng trung bình mỗi ngày. Phù hợp hơn với sản phẩm có nhu cầu dùng thường xuyên. Với báo cáo tháng hoặc báo cáo quý, DAU/MAU thấp có thể hoàn toàn hợp lý; không nên dùng một benchmark chung cho mọi BI use case.

### 4.6. Feature adoption

~~~text
Feature Adoption
  = Eligible Active Users Using Feature / Eligible Active Users * 100
~~~

Ví dụ: tỷ lệ Analyst có dùng drill-down, export được phê duyệt, filter hoặc certified dataset. Chỉ tính người có quyền và có nhu cầu sử dụng tính năng đó.

### 4.7. Time to first value

Đo thời gian từ khi người dùng được provision hoặc bắt đầu onboarding đến hành vi đầu tiên tạo giá trị. Có thể dùng median và percentile thay vì chỉ dùng average để tránh một số trường hợp kéo dài làm lệch kết quả.

## 5. Xây metric contract cho adoption

Một chỉ số không có định nghĩa ổn định sẽ khiến các nhóm báo cáo adoption khác nhau.

### 5.1. Ví dụ metric definition

~~~yaml
metric_id: monthly_meaningful_adoption
display_name: Monthly Meaningful Adoption
description: Eligible users with at least one meaningful BI action in the rolling 30-day window
numerator: distinct eligible user_id with qualifying activity
denominator: distinct eligible users with active account/employment status in audience registry
window: rolling_30_days
timezone: Asia/Ho_Chi_Minh
exclude:
  - service_accounts
  - test_users
  - disabled_users
owner: BI Product Owner
version: 1
~~~

Đây là cấu trúc minh họa. Tổ chức cần định nghĩa chính xác trạng thái eligible, user identity, hành vi qualifying và chính sách xử lý tài khoản dùng chung.

### 5.2. Phân biệt meaningful event

Có thể chia event thành:

- **Navigation:** mở trang, mở workspace.
- **Consumption:** xem dashboard, mở report, áp dụng filter.
- **Analysis:** drill, truy vấn Explore, phân tích dữ liệu, dùng slicer có mục đích.
- **Action:** export được phép, lưu view, gửi báo cáo vào workflow.
- **Outcome evidence:** ghi nhận quyết định hoặc hành động đã sử dụng insight.

Không nhất thiết mọi event đều được tính adoption. Ví dụ, auto-refresh, bot, embedded frame reload hoặc tab được mở nền không phải lúc nào cũng phản ánh hành vi chủ động.

## 6. Thu thập usage telemetry có kiểm soát

Telemetry giúp hiểu hành vi tổng thể, nhưng việc theo dõi phải có mục đích, phạm vi và quyền truy cập rõ ràng.

### 6.1. Event schema tối thiểu

| Trường | Mục đích |
|---|---|
| event_id | Chống ghi trùng |
| event_timestamp | Thời điểm event |
| pseudonymous_user_id | Định danh giả danh nếu phù hợp |
| role_group | Nhóm vai trò |
| department_or_tenant | Nhóm phân tích được phép |
| asset_id | Report, dashboard, model hoặc Explore |
| event_type | View, drill, query, export hoặc action |
| environment | Production, test hoặc dev |
| session_id | Phân biệt phiên nếu cần |
| source_platform | Power BI, Tableau, Looker, Excel hoặc portal |

Chỉ thu thập trường cần cho mục tiêu adoption. Tránh ghi nội dung truy vấn có dữ liệu cá nhân, giá trị filter nhạy cảm, token, password hoặc nội dung file.

### 6.2. Nguyên tắc riêng tư

- Thông báo minh bạch mục đích telemetry.
- Chỉ thu thập mức dữ liệu cần thiết.
- Giới hạn ai được xem dữ liệu chi tiết.
- Dùng aggregation hoặc pseudonymization khi phù hợp.
- Đặt retention cho usage log.
- Không dùng adoption analytics để giám sát cá nhân ngoài mục đích đã thông báo.
- Không xếp hạng cá nhân để gây áp lực sử dụng.
- Áp dụng ngưỡng nhóm tối thiểu khi hiển thị số liệu có nguy cơ nhận diện.
- Tuân thủ chính sách nội bộ và quy định pháp lý liên quan.

### 6.3. Data quality của telemetry

- Loại bot, service account và test user theo danh sách kiểm soát.
- Deduplicate event theo event_id hoặc khóa phù hợp.
- Xác định timezone và xử lý event đến muộn.
- Kiểm tra event mất do ad blocker, cookie policy hoặc connector.
- Phân biệt embedded view với người dùng tương tác thực.
- Kiểm tra danh sách eligible audience và trạng thái tài khoản.
- Ghi source_as_of và độ bao phủ telemetry.

Không diễn giải giảm usage là người dùng rời bỏ nếu hệ thống tracking vừa thay đổi hoặc event ingestion đang lỗi.

## 7. Phân tích theo vai trò, phòng ban và use case

Tổng MAU toàn công ty có thể che giấu nhóm adoption rất thấp. Phân tích cần theo phân khúc có ý nghĩa nghiệp vụ.

### 7.1. Các chiều phân tích

- Role: Executive, Manager, Analyst, Viewer, Sales, Finance.
- Department/business unit.
- Region, Store hoặc tenant.
- Use case: sales performance, inventory, finance close, customer retention.
- Cohort: ngày/tuần/tháng được onboard.
- Tenure: thời gian từ khi được cấp quyền.
- Asset: report, dashboard, semantic model.
- Access type: web, mobile, embedded, Excel connection.

### 7.2. So sánh công bằng

Một Store Manager có thể cần xem dashboard mỗi ngày; một Finance Manager chỉ cần dùng báo cáo vào cuối tháng. So sánh MAU thô giữa hai vai trò sẽ dẫn đến kết luận sai.

Đặt target theo cadence của quy trình:

- Daily operational use case: đo meaningful activity theo ngày/tuần.
- Weekly review: đo việc quay lại theo tuần.
- Monthly close: đo sử dụng trong cửa sổ chốt kỳ.
- Quarterly planning: đo theo quý và milestone lập kế hoạch.

### 7.3. Tránh so sánh nhóm nhỏ

Khi một nhóm chỉ có vài người, tỷ lệ có thể biến động lớn và dễ nhận diện cá nhân. Gộp nhóm, ẩn số liệu dưới ngưỡng hoặc dùng khoảng thời gian rộng hơn theo chính sách riêng tư.

## 8. Phân tích cohort và hành vi quay lại

Cohort analysis cho biết người dùng bắt đầu sử dụng ở cùng một khoảng thời gian có tiếp tục quay lại hay không.

### 8.1. Ví dụ cohort

| Cohort onboard | Eligible users | Active tuần 0 | Active tuần 1 | Active tuần 2 | Active tuần 4 |
|---|---:|---:|---:|---:|---:|
| Tuần 1 | 40 | 32 | 27 | 24 | 20 |
| Tuần 2 | 35 | 28 | 24 | 21 | 18 |
| Tuần 3 | 45 | 36 | 30 | 27 | Chưa đủ kỳ |

Retention tuần 4 của cohort tuần 1 = 20 / 32 = 62,5% nếu cohort denominator là người đã activation ở tuần 0. Nếu dùng eligible users làm mẫu số thì 20 / 40 = 50%. Cần nêu rõ định nghĩa.

### 8.2. Cách đọc cohort

- Rơi mạnh sau tuần đầu: onboarding có thể chưa giúp người dùng tìm thấy giá trị.
- Activation tốt nhưng retention thấp: báo cáo có thể không phù hợp nhịp công việc hoặc dữ liệu thiếu tin cậy.
- Cohort mới tốt hơn cohort cũ: training, UX hoặc sản phẩm có thể đã cải thiện; cần kiểm tra yếu tố khác.
- Một role có retention thấp: có thể thiếu use case, quyền hoặc hướng dẫn riêng.

Cohort mô tả tương quan theo thời gian; không tự chứng minh nguyên nhân. Cần phỏng vấn hoặc thử nghiệm để xác định yếu tố tạo ra khác biệt.

## 9. Nhận diện rào cản tiếp nhận

Adoption thấp là tín hiệu cần điều tra, không phải kết luận người dùng thiếu kỹ năng hoặc không muốn thay đổi.

### 9.1. Nhóm rào cản thường gặp

| Nhóm | Dấu hiệu | Câu hỏi chẩn đoán |
|---|---|---|
| Awareness | Không biết report tồn tại | Người dùng biết báo cáo ở đâu không? |
| Access | Không đăng nhập hoặc thiếu quyền | Quy trình cấp quyền có rõ và nhanh không? |
| Relevance | Report không giải quyết công việc | KPI có gắn với quyết định hằng ngày không? |
| Findability | Có nhiều dashboard, khó tìm | Tên, catalog và navigation có dễ hiểu không? |
| Trust | Không tin số liệu | Metric definition, freshness và nguồn có rõ không? |
| Data quality | Thiếu/sai dữ liệu | Có kiểm soát và owner dữ liệu không? |
| Performance | Chậm, timeout | Thời gian tải có phù hợp công việc không? |
| Skills | Không biết filter, drill hoặc diễn giải | Hướng dẫn có theo vai trò và tác vụ không? |
| Workflow | Phải quay lại Excel/email | BI có nằm trong quy trình hiện tại không? |
| Accessibility | Khó đọc hoặc khó thao tác | Màu sắc, bàn phím, thiết bị và ngôn ngữ có phù hợp không? |
| Leadership | Quản lý không dùng KPI chuẩn | Lãnh đạo có làm gương và yêu cầu cùng định nghĩa không? |
| Governance | KPI trùng tên hoặc nhiều phiên bản | Có metric owner và catalog chính thức không? |

### 9.2. Dùng bằng chứng để xác định rào cản

Kết hợp:

- Usage funnel và cohort.
- Search terms hoặc navigation path ở mức được phép.
- Ticket hỗ trợ và yêu cầu cấp quyền.
- Thời gian tải, lỗi refresh và freshness.
- Phỏng vấn người dùng theo vai trò.
- Khảo sát mức tin cậy, dễ dùng và mức phù hợp.
- Quan sát tác vụ thực tế.
- Phản hồi từ manager và BI champion.

Không suy ra nguyên nhân chỉ từ một chỉ số. Ví dụ MAU thấp có thể do lịch báo cáo theo tháng chứ không phải dashboard khó dùng.

## 10. Khảo sát, phỏng vấn và usability testing

Telemetry cho biết người dùng đã làm gì; nghiên cứu định tính giúp hiểu vì sao.

### 10.1. Câu hỏi khảo sát

Dùng câu hỏi ngắn, trung lập và gắn với công việc:

- Bạn dùng báo cáo nào để hoàn thành công việc gần nhất?
- Bạn có tìm được KPI cần thiết không?
- Bạn tin mức độ chính xác và độ mới của dữ liệu đến đâu?
- Việc mở báo cáo hoặc lọc dữ liệu có khó không?
- Bạn còn phải làm thủ công bước nào sau khi xem dashboard?
- Bạn cần hướng dẫn hoặc quyền truy cập nào?
- Nếu không dùng báo cáo, lý do chính là gì?

Tránh câu hỏi dẫn dắt như “Bạn có đồng ý dashboard mới rất hữu ích không?”.

### 10.2. Phỏng vấn theo tác vụ

Yêu cầu người dùng mô tả một quyết định gần đây:

1. Họ cần quyết định điều gì?
2. Họ tìm dữ liệu ở đâu?
3. Họ chọn KPI và filter nào?
4. Điều gì làm họ tin hoặc nghi ngờ kết quả?
5. Họ phải xuất sang Excel hoặc hỏi người khác ở bước nào?
6. Điều gì sẽ giúp hoàn thành công việc nhanh và chính xác hơn?

### 10.3. Usability testing

Quan sát người dùng thực hiện tác vụ đại diện:

- Tìm dashboard phù hợp.
- Lọc đúng Region/Store/kỳ.
- Tìm định nghĩa KPI.
- Drill từ tổng đến chi tiết.
- Xác định source_as_of.
- Export hoặc chia sẻ theo quyền được phép.

Ghi tỷ lệ hoàn thành, thời gian, lỗi, điểm dừng và câu hỏi người dùng đặt ra. Không hướng dẫn quá nhiều trong lúc đo nếu mục tiêu là kiểm tra khả năng tự sử dụng.

## 11. Xây dashboard adoption

Dashboard adoption cần giúp BI Product Owner và business owner biết nhóm nào đã tiếp cận, nhóm nào quay lại, rào cản ở đâu và hành động nào cần ưu tiên.

### 11.1. Các trang nên có

**Executive overview**

- Eligible audience.
- Provisioned users.
- Activated users.
- Meaningful adoption rate.
- Retention/returning rate.
- Business outcome indicators.

**Adoption funnel**

- Eligible → provisioned → first meaningful use → activated → repeat → workflow adopted.
- Tỷ lệ chuyển đổi giữa các bước.
- Thời gian từ provision đến activation.

**Segment and cohort**

- Adoption theo role, department, region và use case.
- Cohort retention theo tuần/tháng.
- Nhóm có adoption thấp hơn mục tiêu.

**Barrier analysis**

- Access issue/ticket.
- Performance and error rate.
- Training completion.
- Trust/relevance survey.
- Search không tìm thấy report hoặc report trùng lặp.

### 11.2. Quy tắc thiết kế

- Hiển thị định nghĩa metric và mẫu số.
- Ghi cửa sổ thời gian, timezone và source timestamp.
- Phân biệt user được cấp quyền với user hoạt động.
- Có bộ lọc theo role/use case nhưng bảo vệ nhóm nhỏ.
- Không xếp hạng cá nhân nếu không có mục đích hợp lệ và phê duyệt.
- Nêu rõ telemetry coverage và dữ liệu còn thiếu.
- Kết nối chỉ số với action owner, không chỉ trình bày biểu đồ.

## 12. Đặt baseline và mục tiêu adoption

Không chọn target chỉ vì một tỷ lệ tròn dễ nhớ. Bắt đầu bằng baseline theo use case, role và cadence.

### 12.1. Thiết lập baseline

1. Xác định eligible audience.
2. Làm sạch user registry và loại service/test account.
3. Chốt meaningful event.
4. Thu thập telemetry đủ một chu kỳ nghiệp vụ đại diện.
5. Đo activation, retention và adoption theo segment.
6. Phỏng vấn nhóm có usage cao/thấp.
7. Ghi các yếu tố gây nhiễu như nghỉ lễ, mùa vụ, thay đổi quyền hoặc tracking.
8. Chốt baseline và ngày đo.

### 12.2. Đặt target SMART

Mục tiêu cần:

- Specific: nhóm và use case rõ.
- Measurable: metric và denominator rõ.
- Achievable: dựa trên baseline và nguồn lực.
- Relevant: gắn với mục tiêu nghiệp vụ.
- Time-bound: có mốc thời gian.

Ví dụ: “Trong 8 tuần sau onboarding, tăng tỷ lệ Store Manager thuộc nhóm eligible có ít nhất một meaningful Sales review mỗi tuần từ baseline 55% lên 70%, đồng thời giữ tỷ lệ báo cáo có freshness đạt SLA ở mức tối thiểu 98%.”

Target này không khuyến khích mở dashboard vô nghĩa; nó gắn hành vi với báo cáo cụ thể và một điều kiện chất lượng.

## 13. Chương trình cải thiện adoption

Mỗi rào cản cần một hành động phù hợp, owner và chỉ số xác minh.

| Rào cản | Hành động | Cách đo |
|---|---|---|
| Không biết report | Onboarding, catalog, link theo vai trò | Tỷ lệ eligible tìm và mở đúng report |
| Thiếu quyền | Đơn giản hóa request/approval | Thời gian cấp quyền, ticket tồn |
| Không tin dữ liệu | Metric dictionary, source_as_of, reconciliation | Trust score, ticket data quality |
| Dashboard chậm | Tối ưu model/query và performance | p95 latency, task completion |
| Không hiểu KPI | Glossary, tooltip, ví dụ | Lỗi diễn giải, câu hỏi hỗ trợ |
| Khó tìm | Chuẩn hóa tên, folder và navigation | Search success, time to find |
| Không phù hợp workflow | Tích hợp vào họp/quy trình | Workflow adoption, manual steps |
| Thiếu kỹ năng | Training theo tác vụ và vai trò | Task success sau đào tạo |
| Nhiều report trùng | Consolidate và retire report cũ | Số report trùng, usage chuyển dịch |

### 13.1. Training theo vai trò

- Executive: đọc KPI, xu hướng, variance và câu hỏi cần đặt ra.
- Manager: filter, drill và so sánh nhóm.
- Analyst: semantic model, metric definition và phân tích sâu.
- Store/Operations: tác vụ hàng ngày, freshness và escalation.
- Finance: reconciliation, kỳ chốt và định nghĩa tài chính.

Đo khả năng hoàn thành tác vụ sau training thay vì chỉ đếm số người tham dự.

### 13.2. Champion network và office hours

Chọn đại diện nghiệp vụ có uy tín và hiểu quy trình để:

- Thu thập feedback.
- Hỗ trợ đồng nghiệp.
- Phát hiện report không phù hợp.
- Chuyển câu hỏi định nghĩa KPI đến đúng owner.
- Thử nghiệm dashboard mới trước khi mở rộng.

Champion không thay thế trách nhiệm của BI team hoặc Data Owner.

## 14. Đo lường tác động đến kết quả kinh doanh

Usage cao không tự động có nghĩa là giá trị cao. Cần nối adoption với outcome và kiểm tra các yếu tố khác có thể ảnh hưởng.

### 14.1. Outcome metrics

Ví dụ:

- Thời gian chuẩn bị báo cáo giảm từ 3 giờ xuống 45 phút.
- Tỷ lệ quyết định phân bổ hàng đúng hạn tăng.
- Tỷ lệ sai sót do nhập tay giảm.
- Thời gian tìm nguyên nhân biến động KPI giảm.
- Tỷ lệ cuộc họp dùng cùng metric definition tăng.
- Forecast accuracy cải thiện theo phương pháp đã thống nhất.

### 14.2. Thiết kế đánh giá

Có thể dùng:

- Before/after với baseline và cùng định nghĩa.
- So sánh cohort hoặc nhóm rollout khác thời điểm.
- Pilot với nhóm tương đồng nếu khả thi.
- Phỏng vấn để giải thích thay đổi.
- Theo dõi outcome trong đủ chu kỳ nghiệp vụ.

Không khẳng định BI gây ra toàn bộ cải thiện nếu còn thay đổi nhân sự, quy trình, thị trường hoặc chính sách cùng lúc.

### 14.3. Adoption-to-value chain

~~~text
Access
  |
  v
Meaningful Usage
  |
  v
Trusted Insight
  |
  v
Decision / Workflow Change
  |
  v
Business Outcome
~~~

Nếu người dùng đã xem dashboard nhưng không thay đổi cách làm, có thể thiếu insight phù hợp, quyền hành động hoặc tích hợp vào quy trình.

## 15. Ưu tiên cải thiện theo tác động và nỗ lực

Không phải mọi dashboard có adoption thấp đều cần làm lại. Ưu tiên theo giá trị use case, quy mô rào cản và chi phí giải quyết.

| Mức ưu tiên | Đặc điểm | Ví dụ hành động |
|---|---|---|
| P1 | Quyết định trọng yếu, adoption thấp do dữ liệu sai hoặc quyền | Khắc phục trust/security trước |
| P2 | Use case quan trọng, rào cản access/performance rõ | Sửa cấp quyền, query hoặc freshness |
| P3 | Adoption trung bình, thiếu hướng dẫn hoặc findability | Training, catalog, UX |
| P4 | Use case ít dùng, giá trị thấp hoặc đã thay thế | Review consolidate/retire |

Đừng ép tăng usage cho report không còn phù hợp. Có thể kết quả đúng là hợp nhất hoặc ngừng một dashboard dư thừa.

## 16. Vận hành chương trình adoption

### 16.1. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| BI Product Owner | Mục tiêu adoption, ưu tiên và roadmap |
| Business Owner | Use case, outcome và target nghiệp vụ |
| Data/Metric Owner | Định nghĩa KPI, chất lượng và độ tin cậy |
| BI Developer | UX, model, performance và telemetry tích hợp |
| Data Analyst/Adoption Analyst | Metric adoption, cohort và insight |
| Change/Training Lead | Onboarding, tài liệu và đào tạo |
| Department Champion | Feedback và hỗ trợ tại nhóm |
| Security/Privacy | Mục đích tracking, quyền và retention |

### 16.2. Nhịp review

- Hàng tuần trong giai đoạn rollout: funnel, lỗi access, performance và feedback.
- Hàng tháng: adoption/retention theo segment, training và outcome.
- Hàng quý: use case, report portfolio, chi phí, giá trị và kế hoạch cải tiến.

Nhịp cụ thể cần theo cadence nghiệp vụ. Báo cáo tháng không nên bị đánh giá theo DAU như một ứng dụng vận hành hàng ngày.

### 16.3. Vòng lặp cải tiến

1. Đo usage và outcome.
2. Xác định segment/use case có rào cản.
3. Xác minh nguyên nhân bằng phỏng vấn hoặc dữ liệu hỗ trợ.
4. Chọn một can thiệp cụ thể.
5. Đặt baseline, target và owner.
6. Thử nghiệm trên nhóm phù hợp.
7. Đo lại cùng định nghĩa.
8. Giữ, điều chỉnh hoặc dừng can thiệp.
9. Ghi kết quả và cập nhật roadmap.

## 17. Áp dụng trên các nền tảng BI

Khả năng telemetry, tên log và chính sách lưu dữ liệu thay đổi theo edition, license và cấu hình. Cần kiểm tra tài liệu/môi trường hiện hành của tổ chức.

### 17.1. Power BI

- Dùng usage metrics và activity/audit data phù hợp quyền quản trị.
- Phân biệt workspace/report view với meaningful interaction.
- Phân tích usage theo workspace, report, app audience và nhóm người dùng.
- Kết hợp refresh history, performance và support tickets để giải thích adoption.
- Kiểm tra quyền truy cập, license và embedded usage.
- Không coi một lượt mở report tự động là bằng chứng người dùng đã dùng KPI để ra quyết định.

### 17.2. Tableau

- Dùng usage/administrative views hoặc dữ liệu activity được phép.
- Theo dõi workbook/view usage, favorite, subscription và extract freshness.
- Phân tích theo site, project, role và nhóm nghiệp vụ.
- Xác định workbook trùng lặp hoặc ít dùng để hợp nhất sau khi hỏi owner.
- Kết hợp usage với performance recording và feedback.

### 17.3. Looker

- Dùng System Activity/usage analytics theo quyền được cấp.
- Phân tích Explore, dashboard, query, scheduled delivery và user attributes ở mức cần thiết.
- Xác định Look hoặc dashboard có usage thấp nhưng là báo cáo định kỳ.
- Theo dõi query performance/PDT và access issue như rào cản adoption.
- Kết hợp content validation và owner mapping để cải thiện danh mục.

### 17.4. Looker Studio

- Theo dõi mức sử dụng report trong phạm vi telemetry sẵn có.
- Kiểm tra quyền chia sẻ, owner, data source và connector.
- Phân biệt report view với hành vi có ý nghĩa trong workflow.
- Dùng survey/feedback nếu không có event chi tiết cần thiết.
- Không tự suy ra danh tính người xem nếu cơ chế chia sẻ không cung cấp dữ liệu đó.

### 17.5. Excel và Power Query

- Kiểm tra workbook template, file chia sẻ và refresh history trong hệ thống được quản lý.
- Dùng survey hoặc phỏng vấn để nhận diện workbook ngoài catalog.
- Theo dõi adoption của mẫu chuẩn và Power Query connection nếu có telemetry phù hợp.
- Không thu thập nội dung workbook cá nhân nếu không có mục đích và quyền rõ ràng.
- Hợp nhất file trùng chỉ sau khi xác định owner, consumer và nhu cầu lưu lịch sử.

## 18. Ví dụ thực hành: tăng adoption Sales Dashboard cho Store Manager

Một doanh nghiệp có 200 Store Manager đủ điều kiện dùng Sales Dashboard. Sau onboarding:

- 180 người được cấp quyền.
- 160 người đăng nhập ít nhất một lần.
- 140 người hoàn thành meaningful action trong 14 ngày đầu.
- 110 người quay lại dùng ở ít nhất hai tuần khác nhau trong tháng.
- 70 người dùng drill-down theo Product hoặc Category.
- 60 người đã tham dự training.

### 18.1. Tính chỉ số

**Provisioning rate**

180 / 200 × 100 = 90%.

**Login reach trong nhóm eligible**

160 / 200 × 100 = 80%.

**Activation rate trong nhóm đã provision**

140 / 180 × 100 ≈ 77,78%.

**Meaningful adoption trong nhóm eligible**

140 / 200 × 100 = 70%.

**Repeat rate trong nhóm đã activation**

110 / 140 × 100 ≈ 78,57%.

**Feature adoption của drill-down trong nhóm active**

70 / 140 × 100 = 50%.

60 người đã training không có nghĩa training adoption là 60/200 nếu chưa xác định ai bắt buộc học; có thể báo riêng training coverage = 60/180 = 33,33% trong nhóm được provision nếu đó là đối tượng khóa học.

### 18.2. Dữ kiện rào cản

Phỏng vấn và ticket hỗ trợ cho thấy:

- 18 người chưa truy cập được vì thiếu mapping Store trong RLS.
- 22 người nói không biết dashboard mới nằm ở workspace nào.
- 35 người phản ánh dashboard chậm vào đầu giờ sáng.
- Một số người vẫn dùng workbook cũ vì đã có công thức riêng.
- Người dùng không chắc Sales là Gross Sales hay Net Sales.

Các nhóm này có thể chồng lấn; không cộng số lượng thành tổng người bị ảnh hưởng nếu chưa có danh sách định danh đã được phép đối soát.

### 18.3. Kế hoạch cải thiện

| Rào cản | Hành động | Owner | Chỉ số kiểm tra |
|---|---|---|---|
| RLS thiếu mapping | Sửa quy trình provisioning và access mapping | BI Platform/Security | Ticket access và activation |
| Khó tìm dashboard | Đưa link vào portal theo Store/role | BI Product Owner | Time to find, meaningful use |
| Dashboard chậm | Tối ưu model/query và giờ refresh | BI Engineering | p95 latency |
| Workbook cũ | Cung cấp mapping, migration guide và thời hạn hỗ trợ | BI + Department Champion | Tỷ lệ chuyển sang report chuẩn |
| Không rõ định nghĩa Sales | Công bố metric glossary và tooltip | KPI Owner | Trust survey, câu hỏi hỗ trợ |

### 18.4. Mục tiêu thử nghiệm

Trong 6 tuần, đặt mục tiêu tăng meaningful adoption từ 70% lên 80% trong nhóm eligible, tăng repeat rate từ 78,57% lên 85%, đồng thời giữ Sales Dashboard p95 dưới SLO nội bộ và refresh freshness đạt yêu cầu.

Đây là mục tiêu giả định để thực hành. Trước khi áp dụng, cần xác minh baseline, định nghĩa event, nhóm eligible và năng lực hỗ trợ. Không khuyến khích người dùng mở dashboard chỉ để đạt target.

## 19. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| MAU cao nhưng quyết định không thay đổi | Đo login/view thay vì meaningful use | Định nghĩa activation theo use case |
| Adoption thấp ở báo cáo tháng | Dùng cadence daily không phù hợp | Chọn cửa sổ đo theo quy trình |
| Một phòng ban có tỷ lệ thấp | Thiếu quyền, relevance hoặc training | Phân tích theo segment và phỏng vấn |
| User mở report nhưng không quay lại | Dữ liệu thiếu tin cậy hoặc UX kém | Kiểm tra freshness, KPI và usability |
| Nhiều report có usage thấp | Trùng lặp hoặc thiếu catalog | Xác định owner rồi consolidate |
| Training attendance cao nhưng kỹ năng thấp | Đo tham dự, không đo task success | Usability test sau đào tạo |
| Dashboard adoption tăng nhưng latency xấu | Tăng tải gây nghẽn | Kết hợp adoption với capacity monitoring |
| Cohort retention giảm | Onboarding hoặc use case không phù hợp | Phân tích theo cohort và thời điểm |
| Tracking giảm đột ngột | Event ingestion hoặc policy thay đổi | Kiểm tra telemetry coverage |
| User activity bị đếm trùng | Nhiều thiết bị/session hoặc event retry | Deduplicate theo event key |
| Service account bị tính là user | Thiếu exclusion rule | Duy trì account registry |
| Dùng MAU để đánh giá cá nhân | Sai mục đích và gây mất niềm tin | Aggregate theo nhóm và giới hạn truy cập |
| Survey phản hồi tích cực nhưng usage thấp | Thiên lệch mẫu hoặc câu hỏi dẫn dắt | Kết hợp telemetry và phỏng vấn |
| Adoption target bị thao túng | Định nghĩa event quá dễ | Đo meaningful action và outcome |
| Dashboard không có owner | Không có trách nhiệm duy trì | Gán owner hoặc retire sau review |

## 20. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Tạo eligible audience | Có định nghĩa và owner |
| **AC-02** | Cấp quyền người dùng | Provisioning được ghi nhận |
| **AC-03** | Login nhưng không có meaningful action | Không tự tính là activated |
| **AC-04** | Meaningful action lần đầu | Activation theo cửa sổ đúng |
| **AC-05** | Tính DAU | Đếm distinct user theo timezone |
| **AC-06** | Tính WAU | Dùng đúng rolling/calendar window |
| **AC-07** | Tính MAU | Dùng đúng rolling/calendar window |
| **AC-08** | Tính adoption rate | Tử số/mẫu số theo metric contract |
| **AC-09** | Tính retention cohort | Cohort và kỳ N được ghi rõ |
| **AC-10** | Tính stickiness | Average DAU chia MAU đúng |
| **AC-11** | Tính feature adoption | Chỉ gồm user eligible cho feature |
| **AC-12** | Loại service/test account | Không làm tăng adoption giả |
| **AC-13** | Event trùng | Deduplicate theo quy tắc |
| **AC-14** | Event đến muộn | Xử lý theo watermark và refresh policy |
| **AC-15** | Telemetry thiếu | Dashboard hiển thị coverage/unknown |
| **AC-16** | Phân tích theo role | So sánh đúng cadence use case |
| **AC-17** | Phân tích cohort | Không nhầm cohort denominator |
| **AC-18** | Nhóm người dùng nhỏ | Áp dụng privacy threshold |
| **AC-19** | Survey | Câu hỏi trung lập và mục đích rõ |
| **AC-20** | Usability test | Ghi task success, time và error |
| **AC-21** | Rào cản access | Có owner và hành động xử lý |
| **AC-22** | Rào cản trust | Có metric definition/freshness review |
| **AC-23** | Rào cản performance | Có latency và SLA evidence |
| **AC-24** | Training | Đo task success sau training |
| **AC-25** | Adoption target | Có baseline, denominator và thời hạn |
| **AC-26** | Outcome metric | Có định nghĩa và owner nghiệp vụ |
| **AC-27** | Before/after | So sánh cùng metric và cohort hợp lý |
| **AC-28** | Platform usage | Phân biệt view với meaningful activity |
| **AC-29** | Privacy review | Không thu thập dữ liệu vượt mục đích |
| **AC-30** | Adoption review | Có insight, action owner và due date |

Mỗi test lưu metric version, kỳ, segment, expected/actual, source timestamp, người thực hiện, bằng chứng và PASS/FAIL. Không đưa PII hoặc nội dung query nhạy cảm vào hồ sơ kiểm thử.

## 21. Checklist và ghi nhớ

### 21.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Audience** | Eligible users và use case được xác định |
| **Funnel** | Provision, activation, repeat và workflow adoption rõ |
| **Metric contract** | DAU/WAU/MAU, adoption, retention có định nghĩa |
| **Meaningful event** | Phù hợp tác vụ của từng vai trò |
| **Telemetry** | Có coverage, deduplication và source timestamp |
| **Privacy** | Mục đích, quyền, retention và aggregation được duyệt |
| **Segmentation** | Role, department, use case và cohort phù hợp |
| **Baseline** | Đo đủ chu kỳ đại diện |
| **Barriers** | Có bằng chứng từ usage, ticket và user research |
| **Intervention** | Có action, owner, target và deadline |
| **Training** | Đo task success, không chỉ attendance |
| **Trust/performance** | Freshness, data quality và latency đạt yêu cầu |
| **Outcome** | Có chỉ số kết quả nghiệp vụ |
| **Review cadence** | Có lịch review và cải tiến |
| **Governance** | Có owner cho metric, report và adoption program |

### 21.2. Ghi nhớ

Theo dõi adoption BI phải đo hành vi có ý nghĩa trong đúng use case, không chỉ đếm login hoặc lượt mở dashboard. Adoption funnel giúp tìm điểm rơi từ eligible đến provision, activation, repeat và workflow adoption. DAU, WAU, MAU, retention và stickiness chỉ hữu ích khi định nghĩa cửa sổ thời gian, mẫu số và meaningful event rõ ràng.

Để nhận diện rào cản, kết hợp telemetry với ticket, khảo sát, phỏng vấn và usability testing. Rào cản có thể nằm ở access, relevance, findability, trust, data quality, performance, kỹ năng hoặc workflow. Chọn can thiệp theo nguyên nhân, đặt baseline và đo lại cùng định nghĩa.

**Adoption thành công khi đúng người dùng tìm thấy thông tin đáng tin cậy, sử dụng nó trong quy trình phù hợp và tạo ra kết quả nghiệp vụ có thể kiểm chứng, đồng thời việc đo lường vẫn tôn trọng quyền riêng tư.**
