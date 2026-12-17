# Xây dựng dashboard và báo cáo khuyến nghị cho một nhóm người dùng cụ thể

## Mục tiêu và sản phẩm thực hành

Một dashboard có thể chứa hàng chục biểu đồ nhưng vẫn không giúp ai quyết định điều gì. Trưởng nhóm Customer Success (CS) cần biết **khách hàng mới nào đang gặp khó khăn khi bắt đầu sử dụng sản phẩm, cần liên hệ ai trước và nên làm gì trong lần hỗ trợ tiếp theo**. Ban điều hành lại cần một góc nhìn tổng hợp để biết chương trình onboarding có đang đạt mục tiêu hay không. Hai nhóm dùng cùng dữ liệu nhưng cần cách trình bày, mức chi tiết và hành động khác nhau.

Trong chương **Dự án thực hành**, bài này hướng dẫn xây dựng dashboard và báo cáo khuyến nghị cho một nhóm người dùng cụ thể. Tình huống chọn là **nhóm CS phụ trách onboarding khách hàng B2B của một sản phẩm SaaS**. Đây là một dự án thuộc **DATA_ANALYTICS**: bắt đầu từ quyết định kinh doanh, định nghĩa chỉ số, chuẩn hóa dữ liệu, thiết kế dashboard, rồi chuyển phát hiện thành khuyến nghị có người chịu trách nhiệm và cách kiểm tra kết quả.

Sau bài học, người học có thể:

1. Xác định người dùng chính, câu hỏi và quyết định mà dashboard cần hỗ trợ.
2. Phân biệt nhu cầu của người quản lý với nhu cầu của nhân viên thực thi.
3. Viết metric contract có numerator, denominator, grain, time window và điều kiện đủ dữ liệu.
4. Thiết kế KPI, funnel, trend, segment breakdown và danh sách hành động.
5. Chọn biểu đồ phù hợp với câu hỏi, tránh dashboard vanity metrics.
6. Tạo dataset phân tích ở grain account và dựng các chỉ số onboarding.
7. Dùng SQL và Python/pandas để tính KPI và ưu tiên account cần can thiệp.
8. Viết báo cáo khuyến nghị gắn với bằng chứng, độ tin cậy và giới hạn.
9. Thiết kế phân quyền, lịch cập nhật, data-quality checks và quy trình phản hồi.
10. Đánh giá dashboard bằng khả năng hỗ trợ hành động, không chỉ bằng lượt xem.

**Tất cả customer, account, số liệu, ngày, mục tiêu và ngưỡng trong bài đều là dữ liệu giả lập để học tập.** Chúng không phải benchmark ngành hoặc số liệu của một doanh nghiệp thật. Mục tiêu 70% activation và các ngưỡng ưu tiên là giả định minh họa cần được chủ sở hữu nghiệp vụ phê duyệt trước khi áp dụng thực tế.

## 1. Bắt đầu từ người dùng và quyết định

### 1.1. Nhóm người dùng được chọn

**Người dùng chính:** Trưởng nhóm Customer Success phụ trách onboarding khách hàng B2B mới.

Họ có trách nhiệm:

- Giúp account hoàn thành quy trình cốt lõi đầu tiên.
- Phát hiện account bị chậm activation hoặc ít sử dụng.
- Phân bổ thời gian CS theo mức độ cần hỗ trợ.
- Theo dõi kết quả can thiệp trong tuần.
- Báo cáo với Head of CS về tiến độ onboarding và rủi ro.

**Người dùng phụ:** CS manager/Head of CS cần xem xu hướng theo cohort, phân khúc và owner; họ không cần đọc toàn bộ event của từng account trên trang tổng quan.

Không thiết kế một trang duy nhất để mọi vai trò cùng xem mọi chi tiết. Dashboard tổng hợp có thể dẫn tới danh sách account; người dùng chỉ thấy những account thuộc phạm vi được cấp quyền.

### 1.2. Câu hỏi kinh doanh

Dashboard cần trả lời năm câu hỏi:

1. Trong cohort khách hàng mới đã đủ thời gian quan sát, bao nhiêu account hoàn thành giá trị cốt lõi trong 14 ngày?
2. Account mất bao lâu để đạt giá trị cốt lõi đầu tiên?
3. Những account nào chưa đạt activation hoặc đang có tín hiệu sử dụng thấp?
4. Tình trạng khác nhau ra sao theo CS owner, plan và cohort start month?
5. Tuần này CS nên liên hệ account nào, với hành động nào, và kiểm tra kết quả vào lúc nào?

### 1.3. Quyết định được hỗ trợ

| Quyết định | Người thực hiện | Nhịp |
|---|---|---|
| Chọn account cần hỗ trợ trước | CS team lead | Hằng ngày |
| Chọn playbook onboarding | CS owner | Sau khi xem blocker |
| Chuyển account sang technical support | CS owner/Support lead | Khi có lỗi kỹ thuật |
| Phân bổ lại workload | CS manager | Hằng tuần |
| Điều chỉnh chương trình onboarding | Head of CS/Product | Hằng tháng |

Mỗi chỉ số phải có một quyết định hoặc câu hỏi gắn với nó. Nếu một chart không làm rõ điều gì cần làm tiếp theo, hãy xem xét bỏ chart đó.

### 1.4. User story và tiêu chí thành công

**User story:** “Là trưởng nhóm CS, tôi muốn thấy account mới nào chưa đạt giá trị cốt lõi trong 14 ngày và nguyên nhân khả dĩ, để phân bổ hỗ trợ đúng lúc.”

Tiêu chí chấp nhận:

- Có bộ lọc cohort, owner, plan và trạng thái activation.
- Chỉ cohort đủ 14 ngày quan sát mới được đưa vào activation rate.
- Có thể drill down từ KPI tổng hợp tới account trong phạm vi quyền truy cập.
- Danh sách ưu tiên hiển thị lý do, dữ kiện, owner và next action.
- Mỗi chart có định nghĩa, thời điểm cập nhật và trạng thái chất lượng dữ liệu.
- Người dùng có thể xác định account cần xử lý mà không phải xuất CSV rồi tự lọc lại.

## 2. Chuyển câu hỏi thành metric contract

### 2.1. Định nghĩa activation

Trong dự án này, một account được coi là **activated** khi hoàn thành ít nhất một workflow cốt lõi đã được Product và CS thống nhất: ví dụ tạo một workspace có dữ liệu thật và hoàn tất lần đầu một quy trình nghiệp vụ đầu-cuối. Login, mở ứng dụng hoặc xem trang hướng dẫn không được tính là activation.

Activation trong 14 ngày:

\[
Activation_{14d}=
\frac{\text{Số account có core-value event trong 14 ngày từ ngày bắt đầu}}
{\text{Số account mới đủ 14 ngày quan sát}}.
\]

Chỉ account có đủ cửa sổ 14 ngày mới nằm trong denominator. Account vừa bắt đầu hôm qua chưa thể bị tính là “chưa activated” cho một metric 14 ngày hoàn chỉnh.

### 2.2. Metric dictionary

| Metric | Định nghĩa | Grain/denominator | Quyết định |
|---|---|---|---|
| New accounts | Account bắt đầu onboarding trong kỳ | Distinct account | Quy mô cohort |
| Activation within 14d | Core-value event trong 14 ngày kể từ start | Account đủ 14 ngày | Chất lượng onboarding |
| Time to first value (TTV) | Ngày core-value event đầu tiên trừ ngày start | Account có event | Tìm điểm nghẽn |
| No-value accounts | Account đủ 14 ngày nhưng chưa có core-value event | Account | Ưu tiên hỗ trợ |
| Active days, last 28d | Số ngày có meaningful product activity | Account trong 28 ngày trước snapshot | Đánh giá adoption |
| Seat adoption | Active licensed seats / purchased seats | Tổng seat ở các account được chọn | Mở rộng sử dụng |
| Core feature breadth | Số nhóm tính năng cốt lõi được dùng có ý nghĩa | Account | Độ rộng adoption |
| Support tickets | Ticket hỗ trợ liên quan onboarding trong kỳ | Account/ticket | Tìm friction |
| Late activation | Có first-value event nhưng sau ngày 14 | Account đủ cửa sổ | Chẩn đoán trễ |

Metric contract cần ghi thêm owner, source table, refresh cadence, timezone, treatment của test/demo account, internal account, duplicate, account merged và event bị replay. Không thay đổi định nghĩa giữa các tháng mà không version hóa.

### 2.3. Định nghĩa time-to-value

Với account \(i\):

\[
TTV_i=first\_core\_value\_at_i-onboarding\_start_i.
\]

Đo bằng số ngày hoặc giờ, nhưng phải chọn một đơn vị nhất quán. TTV thường chỉ tính trên account có first-value event; vì vậy dashboard phải hiển thị song song tỷ lệ chưa có event. Chỉ báo median TTV của nhóm đã activated có thể trông tốt dù nhiều account chưa bao giờ đạt value.

Trong ví dụ, dùng median TTV của account có event; activation rate 14 ngày vẫn dùng toàn bộ cohort đủ maturity.

### 2.4. Adoption và hỗ trợ

- **Active day:** ngày có ít nhất một hành động nghiệp vụ có ý nghĩa; loại login nền, bot và health check.
- **Active seat:** user seat có ít nhất một meaningful activity trong cửa sổ đo.
- **Purchased seat:** seat đã cấp phép tại snapshot, không phải số user từng đăng nhập.
- **Core feature breadth:** số nhóm workflow cốt lõi có sử dụng; mỗi nhóm chỉ tính một lần/account trong cửa sổ.
- **Onboarding support ticket:** ticket có tag hoặc liên kết onboarding đã được chuẩn hóa; không đếm comment nội bộ thành ticket mới.

Các định nghĩa này phải thống nhất với event taxonomy. Nếu một người dùng thao tác 100 lần trong cùng ngày, active days vẫn là 1 ngày.

## 3. Dataset giả lập cho dự án

### 3.1. Thời điểm và điều kiện quan sát

- Cohort: 10 account B2B bắt đầu onboarding từ 01/10 đến 18/10/2026.
- Snapshot: hết ngày 30/11/2026.
- Activation window: 14 ngày từ `onboarding_start_at`.
- Adoption window: 28 ngày trước snapshot.
- Tất cả account đã có đủ 14 ngày follow-up tại snapshot.
- Mỗi account có một CS owner và một plan trong ví dụ.

Vì account đầu tiên bắt đầu từ đầu tháng 10, cửa sổ adoption 28 ngày trước 30/11 không bị cắt ngắn do account chưa tồn tại. Trong dự án thực tế, cần kiểm tra cohort maturity và event ingestion watermark.

### 3.2. Account-level dataset

| Account | CS owner | Plan | Start date | First value date | Days to value | Active days/28d | Core features | Active seats / licensed | Tickets |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| A01 | CS-A | Pro | 01/10 | 04/10 | 3 | 18 | 3 | 8 / 10 | 1 |
| A02 | CS-B | Team | 02/10 | 20/10 | 18 | 6 | 1 | 2 / 8 | 3 |
| A03 | CS-C | Pro | 03/10 | 08/10 | 5 | 15 | 3 | 7 / 8 | 0 |
| A04 | CS-B | Basic | 04/10 | — | — | 0 | 0 | 1 / 5 | 4 |
| A05 | CS-A | Team | 06/10 | 18/10 | 12 | 8 | 2 | 3 / 6 | 2 |
| A06 | CS-C | Pro | 08/10 | 10/10 | 2 | 20 | 4 | 9 / 10 | 1 |
| A07 | CS-B | Basic | 10/10 | 29/10 | 19 | 4 | 1 | 1 / 4 | 2 |
| A08 | CS-A | Basic | 12/10 | — | — | 1 | 1 | 1 / 5 | 5 |
| A09 | CS-C | Team | 15/10 | 25/10 | 10 | 10 | 2 | 4 / 6 | 1 |
| A10 | CS-B | Team | 18/10 | 05/11 | 18 | 6 | 1 | 2 / 5 | 1 |

`Days to value` được tính từ ngày start đến ngày first value. A04 và A08 chưa có event ở thời điểm snapshot; không tự gán TTV bằng 0 hoặc 14. Dữ liệu account-level trong bảng là bản tóm tắt đã tổng hợp, không chứa tên cá nhân, email hoặc nội dung ticket.

### 3.3. Tính KPI từ dataset

**Activation within 14 days:** A01, A03, A05, A06, A09 đạt value trong 14 ngày.

\[
Activation_{14d}=5/10=50\%.
\]

**Activation status:**

- On-time: 5 account (50%).
- Late: A02, A07, A10 — 3 account (30%).
- No first value by snapshot: A04, A08 — 2 account (20%).

**Time to first value:** tám account đã có event có TTV lần lượt 3, 18, 5, 12, 2, 19, 10 và 18 ngày. Sau khi sắp xếp \(2,3,5,10,12,18,18,19\), median:

\[
Median\ TTV=(10+12)/2=11.5\text{ ngày}.
\]

Median này chỉ mô tả 8 account đã đạt value; phải đọc cùng tỷ lệ 20% chưa có first value và 30% activated muộn.

**Engaged accounts:** nếu quy ước minh họa là ít nhất 8 active days trong 28 ngày, A01, A03, A05, A06, A09 đạt ngưỡng:

\[
Engaged\ rate=5/10=50\%.
\]

Ngưỡng 8 ngày là giả định của dự án, không phải chuẩn ngành. Nên xác thực bằng quan hệ giữa usage và outcome dài hạn.

**Seat adoption:**

\[
\frac{8+2+7+1+3+9+1+1+4+2}
{10+8+8+5+6+10+4+5+6+5}
=\frac{38}{67}\approx56.7\%.
\]

Đây là tỷ lệ seat có hoạt động trên tổng seat đã cấp phép, weighted theo seat. Không lấy trung bình đơn giản của 10 tỷ lệ account nếu muốn đo adoption trên toàn bộ seat.

**Core feature breadth:** tổng số feature groups đã dùng là 18; trung bình 1,8 nhóm/account. Có 5/10 account dùng ít nhất 2 nhóm cốt lõi.

**Support tickets:** tổng 20 ticket, trung bình 2 ticket/account. Có 3 account có từ 3 ticket trở lên (A02, A04, A08).

### 3.4. Giới hạn của mẫu

Mười account chỉ đủ minh họa cách tính và cách thiết kế dashboard. Không dùng 50% activation ở mẫu này để kết luận chương trình onboarding của doanh nghiệp thực tế đang kém hoặc khác biệt có ý nghĩa thống kê. Với dữ liệu thật cần theo dõi nhiều cohort, quy mô đủ lớn, phân khúc và thay đổi quy trình theo thời gian.

## 4. Chọn cấu trúc dashboard theo nhiệm vụ

### 4.1. Từ câu hỏi đến vùng thông tin

| Câu hỏi | Thành phần dashboard | Hành động sau khi xem |
|---|---|---|
| Activation có đạt mục tiêu? | KPI card + target + trend | Kiểm tra cohort và owner |
| Mất bao lâu để đạt value? | Median TTV + distribution | Xác định bước onboarding chậm |
| Account nào cần hỗ trợ? | Action queue có priority | Giao owner và next action |
| Khác nhau theo segment? | Bar/heatmap theo plan/owner/cohort | Kiểm tra chênh lệch và sample size |
| Can thiệp có hiệu quả? | Before/after hoặc cohort follow-up | Đánh giá outcome sau hành động |

### 4.2. Wireframe cho CS team lead

~~~text
+------------------------------------------------------------------+
| ONBOARDING HEALTH             Snapshot: 30 Nov 2026 | Freshness   |
| Filters: Cohort | CS owner | Plan | Activation status             |
+----------------+----------------+----------------+---------------+
| New accounts   | Activation 14d | Median TTV      | Engaged rate  |
|      10        |    50% / 70%   |   11.5 days     |      50%      |
+----------------+----------------+----------------+---------------+
| Activation status              | Adoption                         |
| On-time 5 | Late 3 | No value 2 | Seat adoption 38/67 = 56.7%    |
| Cohort trend by start week     | Active days / feature breadth   |
+--------------------------------+---------------------------------+
| PRIORITY ACTION QUEUE                                            |
| Account | Status | Evidence | Suggested next step | Owner | Due   |
| A04     | No value | 0 days, 4 tickets | Technical setup | ...   |
| A08     | No value | 1 day, 5 tickets | Workflow review | ...   |
| A02     | Late     | 18d, 6 active days, 25% seats | ...          |
+------------------------------------------------------------------+
| Definitions | Data quality | Last refresh | Metric version       |
+------------------------------------------------------------------+
~~~

Wireframe chỉ mô tả thứ tự thông tin; giao diện thực cần đủ khoảng trắng, font dễ đọc và không nhồi tất cả chart vào một màn hình. Bảng action queue là phần quan trọng đối với người thực thi.

### 4.3. Trang tổng hợp và trang chi tiết

**Trang 1 — Team overview**

- Activation 14d và target.
- Cohort trend theo tuần/tháng.
- TTV distribution.
- Adoption: active days, seat adoption, feature breadth.
- Breakdown theo CS owner và plan.
- Số account theo priority status.

**Trang 2 — Account worklist**

- Account ID/tên hiển thị theo quyền.
- Onboarding start date và days since start.
- Activation status và first-value date.
- Active days, seat adoption, feature breadth.
- Ticket count và blocker category đã chuẩn hóa.
- Suggested next action, owner, due date, last contact.

**Trang 3 — Account detail (drill-through)**

- Timeline các milestone onboarding.
- Core-value events và usage summary.
- Ticket category/severity (không phơi bày nội dung nhạy cảm mặc định).
- CS notes/action history theo quyền.
- Metric definitions và link tới source record nếu người dùng được phép.

Không hiển thị email, số điện thoại, nội dung hội thoại hoặc thông tin nhạy cảm trên trang tổng hợp nếu không cần cho quyết định. Với bảng overview, account ID hoặc alias đủ để điều phối; mở chi tiết mới áp dụng quyền truy cập tương ứng.

### 4.4. Bộ lọc và tương tác

Các bộ lọc cần thiết:

- Cohort start date hoặc cohort month.
- CS owner/team.
- Plan/edition.
- Activation status: on-time, late, no value.
- Account segment (nếu đã có định nghĩa).

Quy tắc tương tác:

1. Filter áp dụng đồng bộ cho các KPI/charts trong cùng phạm vi.
2. Hiển thị rõ filter đang bật; có nút reset.
3. Click một bar/segment sẽ lọc action queue tương ứng.
4. Click account mở trang chi tiết trong phạm vi quyền.
5. Export chỉ cho role được phép và phải ghi audit log nếu chứa dữ liệu account-level.
6. Không mặc định lưu filter của người này rồi khiến người khác hiểu nhầm phạm vi.

### 4.5. Chọn biểu đồ đúng câu hỏi

| Dạng câu hỏi | Biểu đồ phù hợp | Tránh |
|---|---|---|
| KPI hiện tại so với target | Big number + target marker | Gauge nhiều màu khó đọc |
| Trend theo cohort/time | Line chart | Pie chart cho chuỗi thời gian |
| Phân bổ TTV | Histogram/box plot | Chỉ hiển thị median |
| So sánh owner/plan | Horizontal bar có denominator | Bar không sắp xếp hoặc thiếu sample size |
| Activation funnel | Funnel hoặc step conversion | Cộng các bước có denominator khác nhau |
| Account cần xử lý | Sortable table/action queue | Pie chart cho danh sách công việc |
| Seat adoption | Bullet/bar hoặc tỷ lệ có numerator/denominator | Donut chart lặp lại nhiều lần |

Không dùng màu đỏ/xanh như tín hiệu duy nhất. Kèm nhãn văn bản/icon, dùng palette có độ tương phản và kiểm tra khả năng đọc với người mù màu.

## 5. Thiết kế KPI cards và cách diễn giải

### 5.1. KPI card cần có ngữ cảnh

Một KPI card hữu ích có:

- Tên chỉ số ngắn.
- Giá trị hiện tại.
- Target hoặc baseline được phê duyệt.
- Thay đổi so với kỳ/cohort so sánh.
- Numerator/denominator hoặc tooltip định nghĩa.
- Thời gian dữ liệu và trạng thái freshness.

Ví dụ:

| Card | Hiển thị |
|---|---|
| New accounts | 10 account |
| Activation within 14d | 5/10 = 50%; target giả định 70% |
| Median TTV | 11,5 ngày; 8/10 account có first value |
| Engaged rate | 5/10 = 50%; ngưỡng minh họa ≥8 active days |
| Seat adoption | 38/67 = 56,7% |
| No first value | 2 account |

Không hiển thị riêng “Median TTV = 11,5 ngày” mà giấu số account chưa từng đạt value. Không hiển thị “50%” mà không cho biết denominator chỉ gồm account đã đủ 14 ngày.

### 5.2. So sánh target

Target 70% trong bài chỉ là **giả định do nhóm lãnh đạo đặt ra cho bài thực hành**. Trong triển khai thật, target phải dựa trên baseline lịch sử, phân khúc, unit economics và khả năng vận hành; không lấy con số ví dụ làm benchmark thị trường.

Nếu activation thực tế 50% và target giả định 70%, gap là −20 điểm phần trăm. Không gọi là “giảm 20%” vì đó là đơn vị khác.

### 5.3. Hiển thị xu hướng đúng

Activation theo cohort cần denominator đã mature:

\[
Activation_{14d,cohort}=
\frac{\text{Account activated by day 14}}
{\text{Account in cohort with complete 14-day follow-up}}.
\]

Nếu cohort tuần hiện tại chỉ có 4 ngày quan sát, hiển thị “pending maturity” hoặc tách khỏi tỷ lệ hoàn chỉnh. Không gán các account chưa đủ 14 ngày thành chưa activated.

### 5.4. Hiển thị phân bố TTV

Median giúp giảm ảnh hưởng của outlier nhưng không cho biết toàn bộ hình dạng phân bố. Nên xem thêm:

- P25/P50/P75.
- Histogram theo bucket 0–3, 4–7, 8–14, 15+ ngày.
- Tỷ lệ chưa có first value.
- Phân tách theo plan/owner khi đủ sample.

Không chỉ lọc account đã activated rồi kết luận onboarding nói chung nhanh; tỷ lệ chưa activated là một phần quan trọng của outcome.

## 6. Thiết kế action queue và quy tắc ưu tiên

### 6.1. Status onboarding

Trong dataset minh họa, mỗi account được phân loại:

| Status | Điều kiện | Số account |
|---|---|---:|
| On-time | First value trong 14 ngày | 5 |
| Late | Có first value sau 14 ngày | 3 |
| No value | Chưa có first value tại snapshot | 2 |

### 6.2. Priority không phải xác suất churn

Action queue dùng quy tắc vận hành minh bạch, không phải mô hình dự báo churn. Ví dụ:

- **P1 — cần xử lý ngay:** đủ 14 ngày nhưng chưa có first-value event.
- **P2 — cần xem xét blocker:** đã activated muộn, hoặc adoption thấp đi kèm nhiều ticket.
- **On track:** activated trong 14 ngày và usage đang theo ngưỡng theo dõi.

Trong ví dụ, A04 và A08 là P1. A02, A07 và A10 là nhóm late activation cần review. Priority chỉ định thứ tự xem xét; CS owner vẫn cần đọc blocker và xác nhận hành động phù hợp.

### 6.3. Bảng action queue mẫu

| Account | Status | Bằng chứng | Hành động gợi ý |
|---|---|---|---|
| A04 | P1 — No value | 0 active days, 0 core features, 4 tickets | Gọi cùng technical support; xác minh lỗi setup/quyền truy cập |
| A08 | P1 — No value | 1 active day, 1 feature, 5 tickets | Review blocker theo ticket; đặt buổi hướng dẫn workflow đầu-cuối |
| A02 | P2 — Late | TTV 18 ngày, 6 active days, 2/8 seats | Kiểm tra adoption sau first value; mời thêm user chủ chốt |
| A07 | P2 — Late | TTV 19 ngày, 4 active days, 1/4 seats | Xác định use case và người bảo trợ; lập kế hoạch sử dụng tuần tới |
| A10 | P2 — Late | TTV 18 ngày, 6 active days, 2/5 seats | Xem lý do activation trễ và kiểm tra usage tiếp diễn |

Không gán nguyên nhân như “thiếu đào tạo” hoặc “sản phẩm lỗi” chỉ từ số ticket/active days. Đó là giả thuyết để owner xác minh qua blocker category, ticket tags và trao đổi với khách hàng.

### 6.4. Action phải có vòng phản hồi

Mỗi action queue row nên lưu:

- `priority_reason` — quy tắc khiến account được đưa vào queue.
- `evidence_at_snapshot` — số liệu và thời điểm quan sát.
- `recommended_action` — bước tiếp theo có thể thực hiện.
- `owner_id` và `due_at` — người nhận và hạn xử lý.
- `action_status` — open, contacted, in_progress, resolved, escalated.
- `outcome_at` và `outcome_note` — kết quả sau can thiệp, theo quyền.

Dashboard nên hiển thị thời điểm cập nhật action. Nếu account đã được xử lý, không tiếp tục đưa vào danh sách ưu tiên như thể chưa có ai liên hệ.

## 7. SQL: tạo dataset phục vụ dashboard

Các truy vấn dùng PostgreSQL và schema giả định. Cần ánh xạ sang warehouse thật, kiểm tra grain và áp dụng quyền truy cập trước khi triển khai.

### 7.1. Nguồn dữ liệu và grain

| Bảng nguồn | Grain | Trường cần thiết |
|---|---|---|
| `accounts` | Một account | account_id, onboarding_start_at, owner_id, plan_id, account_status |
| `product_events` | Một product event | account_id, user_id, event_name, event_at, feature_group |
| `account_seats` | Một licensed seat/account snapshot | account_id, user_id, snapshot_date, is_licensed, active_last_28d (derived from meaningful activity) |
| `support_tickets` | Một ticket | ticket_id, account_id, created_at, category, status |
| `onboarding_actions` | Một action | account_id, action_status, owner_id, due_at, outcome_at |

Event contract phải phân biệt core-value event với login, page view và system-generated event. Nếu product event bị replay, deduplicate theo event ID trước khi tính. Một event của một user không được nhân account count khi join với nhiều ticket hoặc seat.

### 7.2. Tạo account-level summary

~~~sql
WITH params AS (
    SELECT
        TIMESTAMP '2026-11-30 23:59:59' AS snapshot_at,
        TIMESTAMP '2026-10-01 00:00:00' AS cohort_start,
        TIMESTAMP '2026-11-01 00:00:00' AS cohort_end
),
cohort AS (
    SELECT a.*
    FROM accounts a
    CROSS JOIN params p
    WHERE a.onboarding_start_at >= p.cohort_start
      AND a.onboarding_start_at < p.cohort_end
      AND a.onboarding_start_at + INTERVAL '14 days' <= p.snapshot_at
      AND a.account_status <> 'test'
),
value_events AS (
    SELECT
        c.account_id,
        MIN(e.event_at) AS first_value_at,
        MIN(e.event_at) FILTER (
            WHERE e.event_at < c.onboarding_start_at + INTERVAL '14 days'
        ) AS first_value_within_14d
    FROM cohort c
    LEFT JOIN product_events e
      ON e.account_id = c.account_id
     AND e.event_name = 'core_value_completed'
     AND e.event_at >= c.onboarding_start_at
     AND e.event_at <= (SELECT snapshot_at FROM params)
    GROUP BY c.account_id
),
usage_28d AS (
    SELECT
        c.account_id,
        COUNT(DISTINCT e.event_at::date) AS active_days_28d,
        COUNT(DISTINCT e.feature_group) FILTER (
            WHERE e.feature_group IS NOT NULL
        ) AS core_features_28d
    FROM cohort c
    LEFT JOIN product_events e
      ON e.account_id = c.account_id
     AND e.event_name IN (
         'core_workflow_used','collaboration_action','report_created'
     )
     AND e.event_at > (SELECT snapshot_at FROM params) - INTERVAL '28 days'
     AND e.event_at <= (SELECT snapshot_at FROM params)
    GROUP BY c.account_id
),
seat_usage AS (
    SELECT
        c.account_id,
        COUNT(*) FILTER (WHERE s.is_licensed) AS licensed_seats,
        COUNT(*) FILTER (
            WHERE s.is_licensed AND s.active_last_28d
        ) AS active_seats
    FROM cohort c
    LEFT JOIN account_seats s
      ON s.account_id = c.account_id
     AND s.snapshot_date = DATE '2026-11-30'
    GROUP BY c.account_id
),
ticket_counts AS (
    SELECT
        c.account_id,
        COUNT(t.ticket_id) AS onboarding_tickets_28d
    FROM cohort c
    LEFT JOIN support_tickets t
      ON t.account_id = c.account_id
     AND t.created_at > (SELECT snapshot_at FROM params) - INTERVAL '28 days'
     AND t.created_at <= (SELECT snapshot_at FROM params)
     AND t.category IN ('onboarding','setup','product_usage')
    GROUP BY c.account_id
),
account_summary AS (
    SELECT
        c.account_id,
        c.onboarding_start_at,
        c.owner_id,
        c.plan_id,
        v.first_value_at,
        v.first_value_within_14d,
        CASE WHEN v.first_value_at IS NOT NULL
            THEN EXTRACT(EPOCH FROM (
                v.first_value_at - c.onboarding_start_at
            )) / 86400.0
        END AS days_to_value,
        COALESCE(u.active_days_28d, 0) AS active_days_28d,
        COALESCE(u.core_features_28d, 0) AS core_features_28d,
        COALESCE(s.active_seats, 0) AS active_seats,
        COALESCE(s.licensed_seats, 0) AS licensed_seats,
        COALESCE(t.onboarding_tickets_28d, 0) AS onboarding_tickets_28d
    FROM cohort c
    LEFT JOIN value_events v USING (account_id)
    LEFT JOIN usage_28d u USING (account_id)
    LEFT JOIN seat_usage s USING (account_id)
    LEFT JOIN ticket_counts t USING (account_id)
)
SELECT
    *,
    CASE
        WHEN first_value_at IS NULL THEN 'no_value'
        WHEN first_value_within_14d IS NOT NULL THEN 'on_time'
        ELSE 'late'
    END AS activation_status
FROM account_summary;
~~~

Trong truy vấn:

- Cohort chỉ chứa account có đủ 14 ngày follow-up.
- `first_value_at` giữ ngày đạt value đầu tiên bất kể sớm hay muộn.
- `first_value_within_14d` dùng riêng để phân loại on-time.
- Usage, seat và ticket được aggregate riêng về account trước khi join.
- Event và snapshot cutoff được ghi rõ; dự án thực cần tham số hóa ngày snapshot.

Điều chỉnh quan trọng: `active_last_28d` trong bảng seat là trạng thái đã tính từ meaningful events và cần cùng định nghĩa active seat với product analytics. Nếu nguồn chỉ có user login, không dùng login để kết luận seat adoption.

### 7.3. Tạo KPI tổng hợp

Giả sử account summary được materialize thành `onboarding_account_summary`:

~~~sql
SELECT
    COUNT(*) AS mature_new_accounts,
    COUNT(*) FILTER (
        WHERE activation_status = 'on_time'
    ) AS activated_within_14d,
    COUNT(*) FILTER (
        WHERE activation_status = 'late'
    ) AS activated_late,
    COUNT(*) FILTER (
        WHERE activation_status = 'no_value'
    ) AS no_value,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE activation_status = 'on_time'
        ) / NULLIF(COUNT(*), 0),
        1
    ) AS activation_rate_14d_pct,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY days_to_value
    ) FILTER (WHERE days_to_value IS NOT NULL) AS median_ttv_days,
    SUM(active_seats) AS active_seats,
    SUM(licensed_seats) AS licensed_seats,
    SUM(onboarding_tickets_28d) AS onboarding_tickets
FROM onboarding_account_summary;
~~~

Tính seat adoption là `SUM(active_seats) / SUM(licensed_seats)`. Không tính `AVG(active_seats / licensed_seats)` nếu KPI mong muốn là tỷ lệ toàn bộ seat.

### 7.4. Tạo action queue minh bạch

~~~sql
SELECT
    account_id,
    owner_id,
    plan_id,
    activation_status,
    days_to_value,
    active_days_28d,
    active_seats,
    licensed_seats,
    onboarding_tickets_28d,
    CASE
        WHEN activation_status = 'no_value' THEN 'P1'
        WHEN activation_status = 'late' THEN 'P2'
        WHEN active_days_28d < 8
          AND onboarding_tickets_28d >= 3 THEN 'P2_REVIEW'
        ELSE 'ON_TRACK'
    END AS priority,
    CASE
        WHEN activation_status = 'no_value'
            THEN 'Confirm setup blocker and arrange guided core workflow'
        WHEN activation_status = 'late'
            THEN 'Review delayed activation and current adoption'
        WHEN active_days_28d < 8
          AND onboarding_tickets_28d >= 3
            THEN 'Review support friction and adoption'
        ELSE 'Continue standard onboarding'
    END AS suggested_next_step
FROM onboarding_account_summary
ORDER BY
    CASE
        WHEN activation_status = 'no_value' THEN 1
        WHEN activation_status = 'late' THEN 2
        ELSE 3
    END,
    onboarding_tickets_28d DESC,
    active_days_28d ASC;
~~~

Đây là rule ưu tiên minh họa. Ngưỡng và playbook phải được CS owner phê duyệt; action queue cần lưu trạng thái đã xử lý để tránh nhắc lại account đã giải quyết.

## 8. Python/pandas: tính KPI và tạo danh sách hành động

### 8.1. Tạo dataset minh họa

~~~python
import pandas as pd
import numpy as np

df = pd.DataFrame([
    ("A01","CS-A","Pro","2026-10-01","2026-10-04",18,3,8,10,1),
    ("A02","CS-B","Team","2026-10-02","2026-10-20",6,1,2,8,3),
    ("A03","CS-C","Pro","2026-10-03","2026-10-08",15,3,7,8,0),
    ("A04","CS-B","Basic","2026-10-04",None,0,0,1,5,4),
    ("A05","CS-A","Team","2026-10-06","2026-10-18",8,2,3,6,2),
    ("A06","CS-C","Pro","2026-10-08","2026-10-10",20,4,9,10,1),
    ("A07","CS-B","Basic","2026-10-10","2026-10-29",4,1,1,4,2),
    ("A08","CS-A","Basic","2026-10-12",None,1,1,1,5,5),
    ("A09","CS-C","Team","2026-10-15","2026-10-25",10,2,4,6,1),
    ("A10","CS-B","Team","2026-10-18","2026-11-05",6,1,2,5,1),
], columns=[
    "account_id","owner_id","plan_id","start_date","first_value_date","active_days_28d",
    "core_features_28d","active_seats","licensed_seats","tickets_28d"
])

for col in ("start_date","first_value_date"):
    df[col] = pd.to_datetime(df[col], errors="coerce")

snapshot_at = pd.Timestamp("2026-11-30 23:59:59")
df["days_to_value"] = (
    df["first_value_date"] - df["start_date"]
).dt.total_seconds() / 86400

assert df["account_id"].is_unique
assert df["start_date"].notna().all()
assert (df["active_seats"] <= df["licensed_seats"]).all()
assert (df["licensed_seats"] >= 0).all()
assert (df["active_days_28d"].between(0, 28)).all()
assert (df["core_features_28d"] >= 0).all()
~~~

### 8.2. Phân loại activation và tính KPI

~~~python
df["first_value_within_14d"] = (
    df["first_value_date"].notna()
    & (df["first_value_date"] < df["start_date"] + pd.Timedelta(days=14))
)

df["activation_status"] = np.select(
    [
        df["first_value_date"].isna(),
        df["first_value_within_14d"],
    ],
    ["no_value", "on_time"],
    default="late",
)

mature_accounts = df.loc[
    df["start_date"] + pd.Timedelta(days=14) <= snapshot_at
].copy()

activation_rate = (
    mature_accounts["activation_status"].eq("on_time").mean()
)
median_ttv = mature_accounts["days_to_value"].median()
engaged_rate = (
    mature_accounts["active_days_28d"].ge(8).mean()
)
seat_adoption = (
    mature_accounts["active_seats"].sum()
    / mature_accounts["licensed_seats"].sum()
)

print({
    "mature_accounts": len(mature_accounts),
    "activation_14d": activation_rate,
    "median_ttv_days": median_ttv,
    "engaged_rate": engaged_rate,
    "active_seats": int(mature_accounts["active_seats"].sum()),
    "licensed_seats": int(mature_accounts["licensed_seats"].sum()),
    "seat_adoption": seat_adoption,
})

assert len(mature_accounts) == 10
assert round(activation_rate, 4) == 0.50
assert round(median_ttv, 2) == 11.50
assert round(engaged_rate, 4) == 0.50
assert round(seat_adoption, 4) == round(38/67, 4)
~~~

### 8.3. Tạo action queue

~~~python
def priority(row):
    if row["activation_status"] == "no_value":
        return "P1"
    if row["activation_status"] == "late":
        return "P2"
    if row["active_days_28d"] < 8 and row["tickets_28d"] >= 3:
        return "P2_REVIEW"
    return "ON_TRACK"

def next_step(row):
    if row["activation_status"] == "no_value":
        return "Verify setup blocker; guide first core workflow"
    if row["activation_status"] == "late":
        return "Review delayed activation and current adoption"
    if row["active_days_28d"] < 8 and row["tickets_28d"] >= 3:
        return "Review support friction and adoption"
    return "Continue standard onboarding"

queue = mature_accounts.copy()
queue["priority"] = queue.apply(priority, axis=1)
queue["suggested_next_step"] = queue.apply(next_step, axis=1)

priority_order = {
    "P1": 1,
    "P2": 2,
    "P2_REVIEW": 3,
    "ON_TRACK": 4,
}
queue["priority_order"] = queue["priority"].map(priority_order)
queue = queue.sort_values(
    ["priority_order","tickets_28d","active_days_28d"],
    ascending=[True,False,True],
)

print(queue[[
    "account_id","activation_status","priority","active_days_28d",
    "active_seats","licensed_seats","tickets_28d","suggested_next_step"
]])

assert set(queue.loc[queue["priority"] == "P1","account_id"]) == {"A04","A08"}
assert set(queue.loc[queue["priority"] == "P2","account_id"]) == {
    "A02","A07","A10"
}
~~~

Đoạn code chỉ tạo gợi ý dựa trên rule. Nó không tự gửi email, không tự gán nguyên nhân và không tự thay thế phán đoán của CS owner. Khi triển khai, lưu priority reason, snapshot time, owner, due date và action status vào workflow có audit.

## 9. Viết báo cáo khuyến nghị cho CS leader

Dashboard hỗ trợ khám phá và theo dõi. Báo cáo khuyến nghị giúp người quản lý hiểu phát hiện, ý nghĩa, lựa chọn hành động và điều kiện đánh giá lại. Không chỉ gửi ảnh chụp dashboard hoặc danh sách KPI.

### 9.1. Cấu trúc báo cáo một trang

1. **Decision needed:** người nhận cần quyết định hoặc phân bổ nguồn lực gì?
2. **Executive finding:** 2–3 phát hiện quan trọng nhất.
3. **Evidence:** numerator/denominator, time window, cohort, trend và segment.
4. **Interpretation:** vì sao phát hiện quan trọng với người dùng.
5. **Recommendation:** hành động, đối tượng, owner, due date.
6. **Expected outcome:** chỉ số nào sẽ thay đổi và trong thời gian nào?
7. **Limitations:** cỡ mẫu, missingness, maturity, bias và giả thuyết chưa xác minh.
8. **Follow-up:** ngày review và tiêu chí tiếp tục/điều chỉnh.

### 9.2. Ví dụ báo cáo khuyến nghị

**Người nhận:** CS Manager / Head of Customer Success  
**Phạm vi:** 10 account B2B bắt đầu onboarding tháng 10/2026, snapshot 30/11/2026  
**Mục tiêu giả định:** activation trong 14 ngày đạt 70%

**Phát hiện 1 — Activation thấp hơn mục tiêu minh họa.** Có 5/10 account đạt core-value event trong 14 ngày, tương đương 50%, thấp hơn mục tiêu giả định 20 điểm phần trăm. Ba account đạt value muộn và hai account chưa có first-value event. Median TTV trong nhóm đã đạt value là 11,5 ngày; chỉ số này không đại diện cho hai account chưa có value.

**Phát hiện 2 — Adoption chưa lan rộng trong account.** Có 38/67 licensed seats hoạt động trong 28 ngày (56,7%). Năm account đạt ít nhất 8 active days; năm account còn lại có mức hoạt động thấp hơn ngưỡng minh họa. Seat adoption là tỷ lệ weighted theo seat; cần xem thêm từng account trước khi quyết định đào tạo thêm người dùng.

**Phát hiện 3 — Hai account chưa đạt giá trị cốt lõi cần được xem xét trước.** A04 không có active day hoặc core feature event và có 4 ticket; A08 có 1 active day, 1 feature và 5 ticket. Các tín hiệu này phù hợp với ưu tiên kiểm tra setup/workflow. Chúng chưa xác định được nguyên nhân gốc; CS owner cần đọc blocker category và xác minh với khách hàng.

**Khuyến nghị:**

| Ưu tiên | Hành động | Owner | Thời hạn minh họa | Cách kiểm tra |
|---|---|---|---|---|
| P1 | Cùng technical support xác minh setup, quyền và dữ liệu đầu vào của A04 | CS owner + Support | 1 ngày làm việc | Ghi blocker đã xác nhận; theo dõi core-value event |
| P1 | Review 5 ticket của A08, đặt buổi hướng dẫn workflow đầu-cuối | CS owner | 2 ngày làm việc | Kiểm tra first-value event và active days sau 7 ngày |
| P2 | Phỏng vấn ngắn A02, A07, A10 về lý do activation trễ; thống nhất use case tuần tới | CS owners | Trong tuần | Theo dõi active days và seat adoption |
| Team | Chuẩn hóa checklist onboarding và điểm kiểm tra ngày 3, 7, 14 | CS lead | Trước cohort tiếp theo | So sánh activation 14d ở các cohort đã mature |

**Quyết định đề nghị:** dành capacity hỗ trợ có hướng dẫn cho A04 và A08 trước; yêu cầu CS owners cập nhật blocker/action status; review cohort tiếp theo sau khi đủ 14 ngày follow-up. Không tuyên bố chương trình onboarding gây ra activation 50% từ mẫu 10 account, và không thay đổi toàn bộ playbook chỉ dựa trên ví dụ này.

### 9.3. Phân biệt bằng chứng, giả thuyết và khuyến nghị

| Loại | Ví dụ trong dự án |
|---|---|
| **Quan sát** | A04 có 0 active days và 4 onboarding tickets |
| **Giả thuyết** | A04 có thể bị chặn ở setup hoặc quyền |
| **Bằng chứng cần kiểm** | Ticket category, integration log, CS call |
| **Khuyến nghị** | Giao CS + Support xác minh setup trong 1 ngày |
| **Outcome** | First-value event xuất hiện hoặc blocker được đóng |

Việc ticket nhiều không chứng minh khách hàng không hài lòng; active days thấp không chứng minh sản phẩm khó dùng. Cần xác minh bằng dữ liệu và trao đổi phù hợp.

### 9.4. Gắn khuyến nghị với expected impact

Không đưa ra một con số tăng activation như lời hứa nếu chưa có thử nghiệm hoặc lịch sử can thiệp đủ tin cậy. Có thể đặt mục tiêu vận hành có điều kiện:

- 100% P1 có owner và next step trong một ngày làm việc.
- 100% action có outcome/status được cập nhật.
- Theo dõi activation 14d của cohort kế tiếp sau khi đủ maturity.
- So sánh với baseline cùng định nghĩa, cùng segment và có sample size.

Đây là service-level goals cho quy trình CS, không phải causal estimate về mức tăng activation.

## 10. Data quality, freshness và metric governance

### 10.1. Kiểm tra trước khi publish

| Kiểm tra | Điều kiện gợi ý | Khi fail |
|---|---|---|
| Account grain | Một account_id duy nhất trong summary | Dừng publish, tìm join fan-out |
| Start date | Không null với cohort onboarding | Đưa vào exception |
| Event identity | event_id duy nhất, replay được deduplicate | Dừng metric activation |
| Event semantics | Core-value event thuộc allowlist | Loại event không hợp lệ |
| Event time | Timestamp hợp lệ, timezone chuẩn | Gắn freshness/quality warning |
| Maturity | Đủ 14 ngày follow-up | Loại khỏi denominator |
| Active days | Trong khoảng 0–28 | Kiểm logic time window |
| Seats | Active seats ≤ licensed seats | Kiểm snapshot seat |
| Ticket count | Không âm, ticket unique | Kiểm ticket join |
| Missingness | Báo tỷ lệ thiếu theo cohort/owner | Hiển thị cảnh báo |
| Refresh | Data watermark đạt cutoff đã công bố | Đánh dấu dữ liệu chưa hoàn chỉnh |

Không che lỗi bằng cách thay null thành 0 một cách đại trà. Ví dụ không có first-value event là trạng thái có ý nghĩa; còn không lấy được event do pipeline lỗi là missing data. Hai trường hợp cần phân biệt.

### 10.2. Freshness và as-of time

Mỗi trang cần hiển thị:

- Snapshot date/time và timezone.
- Last successful refresh.
- Source watermark hoặc ingestion-through timestamp.
- Metric definition version.
- Trạng thái quality: complete, delayed, partial hoặc failed.

Nếu event pipeline trễ, dashboard phải nói rõ dữ liệu tới thời điểm nào. Không ghi “as of today” nếu warehouse mới nhận dữ liệu đến hôm qua.

### 10.3. Metric ownership

| Thành phần | Owner chịu trách nhiệm |
|---|---|
| Activation event definition | Product + CS |
| Event tracking/instrumentation | Engineering/Product Analytics |
| Customer/owner mapping | CS Operations |
| Ticket classification | Support Operations |
| Metric calculation and QA | Analytics |
| Dashboard access | Data/BI admin + business owner |
| Target and action policy | Head of CS |

Mọi thay đổi event name, workflow cốt lõi, account merge hoặc seat logic có thể làm KPI thay đổi. Cần review metric contract trước khi release thay đổi sản phẩm.

### 10.4. Quản lý phiên bản

Lưu:

- Metric definition version.
- SQL/model version và code commit.
- Snapshot date, source watermark và run ID.
- Dashboard release/version.
- Người duyệt target và priority rules.
- Thay đổi filter, role hoặc access policy.

Nếu định nghĩa activation thay đổi từ “hoàn tất workflow A” sang “hoàn tất workflow A hoặc B”, phải version hóa và cân nhắc restate lịch sử để trend không bị đứt gãy.

## 11. Phân quyền, quyền riêng tư và khả năng tiếp cận

### 11.1. Role-based access

- **CS owner:** chỉ xem account được phân công, chi tiết cần cho hỗ trợ.
- **CS team lead:** xem account thuộc team và action queue.
- **Head of CS:** xem số liệu tổng hợp toàn nhóm; drill-through theo business need đã được cấp.
- **Analytics:** truy cập dữ liệu cần thiết để tính KPI, dùng pseudonymous ID khi không cần định danh.
- **BI administrator:** quản trị dashboard và access policy, không mặc nhiên có quyền sử dụng dữ liệu khách hàng ngoài nhiệm vụ.

Row-level security phải áp dụng ở nguồn hoặc semantic layer đáng tin cậy; ẩn cột trên giao diện không thay thế phân quyền dữ liệu.

### 11.2. Data minimization

Dashboard onboarding thường không cần hiển thị nội dung email, số điện thoại, transcript cuộc gọi hoặc nội dung ticket đầy đủ. Chỉ dùng account ID, owner, category, severity và summary đã được phê duyệt. Link tới hồ sơ chi tiết phải kiểm tra quyền lại ở hệ thống đích.

Không export danh sách account sang nơi lưu trữ cá nhân hoặc gửi qua kênh không được phê duyệt. Đặt retention period cho extract và audit export.

### 11.3. Accessible design

- Màu sắc không phải tín hiệu duy nhất; dùng nhãn và biểu tượng kèm theo.
- Contrast đủ cao; font và kích thước chữ dễ đọc.
- Trục chart, đơn vị, denominator và thời gian phải rõ.
- Có bảng dữ liệu thay thế cho chart khi cần.
- Tránh tooltip là nơi duy nhất chứa định nghĩa quan trọng.
- Kiểm tra dashboard trên màn hình nhỏ và khi zoom.
- Dùng ngôn ngữ rõ ràng; tránh viết tắt không được giải thích.

## 12. Refresh, vận hành và đánh giá hiệu quả dashboard

### 12.1. Nhịp cập nhật phù hợp quyết định

| Thành phần | Cadence gợi ý | Lý do |
|---|---|---|
| Action queue | Hằng ngày | CS cần ưu tiên công việc |
| Account usage | Hằng ngày hoặc theo source SLA | Theo dõi adoption |
| Activation cohort | Hằng ngày, nhưng chỉ cohort mature được tính | Tránh sai denominator |
| Team trend | Hằng tuần | Phù hợp review vận hành |
| Program recommendation | Hằng tháng | Cần đủ cohort và bối cảnh |

Không refresh chart mỗi phút nếu nguồn chỉ cập nhật mỗi ngày. Refresh quá dày có thể tăng chi phí mà không cải thiện quyết định.

### 12.2. Quy trình xử lý dashboard

~~~mermaid
flowchart TD
    A[Event and account sources] --> B[Validate keys, timestamps, maturity]
    B --> C[Build account-level summary]
    C --> D[Calculate metrics and priority rules]
    D --> E{Data quality passes?}
    E -- No --> F[Show warning and route exception]
    E -- Yes --> G[Publish overview and action queue]
    G --> H[CS owner reviews account]
    H --> I[Record action, owner and due date]
    I --> J[Observe outcome and refresh]
    J --> K[Weekly CS review]
    K --> L[Update playbook or keep current]
~~~

Nếu quality gate fail, có thể giữ dashboard ở trạng thái delayed/partial theo policy, nhưng không hiển thị KPI như thể hoàn chỉnh. Action queue cần giữ lịch sử và trạng thái để tránh lặp can thiệp.

### 12.3. Đo dashboard có hữu ích không?

Đánh giá bằng kết quả sử dụng:

- Tỷ lệ P1 có owner và next step trong SLA.
- Thời gian từ lúc account trở thành P1 đến lần liên hệ đầu tiên.
- Tỷ lệ action được cập nhật outcome.
- Số lần người dùng phải xuất dữ liệu và xử lý ngoài dashboard.
- Tỷ lệ exception được phát hiện trước khi review.
- Thời gian chuẩn bị báo cáo CS hằng tuần.
- Feedback định tính: chỉ số có giúp ưu tiên đúng account không?

Không dùng số lượt xem hoặc số chart làm thước đo duy nhất. Một dashboard được mở ít nhưng giúp CS xử lý account sớm có thể hữu ích hơn một dashboard được mở thường xuyên nhưng không thay đổi hành động.

### 12.4. Thử nghiệm cải tiến dashboard

Nếu muốn kiểm tra dashboard mới có cải thiện thời gian xử lý P1 hay không, có thể triển khai pilot theo team hoặc theo giai đoạn:

1. Chốt outcome vận hành (ví dụ thời gian từ P1 đến first contact).
2. Chốt baseline và phân nhóm so sánh phù hợp.
3. Định nghĩa assignment unit; tránh một CS owner dùng cả hai quy trình nếu có contamination.
4. Đo guardrail: chất lượng hỗ trợ, workload, escalation và customer experience.
5. Lập analysis plan trước khi xem kết quả.

Nếu chỉ rollout dashboard cho một team rồi so before/after, thay đổi nhân sự, cohort mix và seasonality có thể giải thích một phần kết quả. Không khẳng định causal impact nếu thiết kế không hỗ trợ.

## 13. Sai lầm thường gặp khi xây dashboard

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Bắt đầu từ chart thay vì người dùng | Dashboard đẹp nhưng không hỗ trợ quyết định | Viết user story và decision first |
| Dùng một trang cho mọi vai trò | Quá nhiều chi tiết hoặc thiếu hành động | Tách overview, worklist và detail |
| Activation chỉ là login | Đánh giá sai giá trị thực nhận | Dùng core-value event đã được duyệt |
| Không kiểm tra cohort maturity | Account mới bị tính là chưa activated | Chỉ đưa account đủ 14 ngày vào denominator |
| Chỉ báo median TTV | Che số account chưa đạt value | Hiển thị no-value và late activation |
| Dùng average seat ratio thay weighted ratio | Sai tỷ lệ toàn nhóm khi account có quy mô khác nhau | Dùng tổng active seats / tổng licensed seats |
| Đếm event thay account | Account dùng nhiều lần bị đếm nhiều | Aggregate về account grain |
| Join event với ticket/seat trước khi aggregate | Fan-out làm tăng count và usage | Aggregate từng nguồn riêng rồi join |
| Gán nguyên nhân từ correlation | CS có thể làm sai hành động | Tách observation, hypothesis và evidence |
| Priority bị coi là churn score | Người dùng hiểu sai rủi ro | Ghi rõ rule-based operational priority |
| Không có owner/due date | Danh sách không chuyển thành công việc | Gắn action workflow |
| Không cập nhật action status | Account đã xử lý vẫn xuất hiện như mới | Lưu status và outcome |
| Target lấy từ benchmark không rõ nguồn | Tạo áp lực sai | Target phải do business owner phê duyệt |
| Hiển thị trend cohort chưa mature | So sánh không công bằng | Gắn maturity status và denominator |
| Chỉ dùng màu để truyền trạng thái | Người mù màu hoặc in xám khó đọc | Kèm nhãn/icon và contrast |
| Thiếu data freshness | Người dùng tin dữ liệu cũ là mới | Hiển thị watermark và last refresh |
| Null bị đổi thành 0 | Missing pipeline bị hiểu thành không có hoạt động | Phân biệt zero, null và unavailable |
| Mở dữ liệu cá nhân cho toàn nhóm | Vi phạm privacy/least privilege | Role/row-level security và minimization |
| Chỉ đo dashboard views | Không biết dashboard có ích không | Đo hành động và thời gian xử lý |
| Kết luận causal từ before/after | Bỏ qua seasonality và cohort mix | Thiết kế đánh giá phù hợp, nêu giới hạn |

## 14. Bộ artifact cần bàn giao

Một dự án dashboard hoàn chỉnh nên bàn giao:

1. **Audience brief:** người dùng chính, quyết định, nhịp sử dụng và quyền.
2. **User stories:** tác vụ và acceptance criteria.
3. **Metric dictionary:** tên, định nghĩa, numerator/denominator, grain, time window, owner.
4. **Event contract:** core-value event, meaningful activity, deduplication và timezone.
5. **Source map:** bảng nguồn, key, lineage, refresh cadence và data owner.
6. **Account-level analytical model:** một dòng/account/snapshot với metric đã aggregate.
7. **SQL/Python code:** query, transformation, parameters và version.
8. **Dashboard wireframe/spec:** page layout, filters, drill-through, chart semantics.
9. **Action queue policy:** priority rules, owner, due date và outcome status.
10. **Data-quality tests:** maturity, uniqueness, missingness, freshness, range và fan-out.
11. **Access matrix:** role, row-level security, export permission và audit.
12. **Recommendation memo:** findings, evidence, action, expected outcome, limitation.
13. **Run manifest:** snapshot, watermark, code commit, metric version và run ID.
14. **User feedback/evaluation plan:** cách đo adoption, task completion và thời gian ra quyết định.

### 14.1. Mẫu metric specification

~~~yaml
metric_name: activation_within_14d
owner: product_analytics
grain: account
numerator: mature_accounts_with_core_value_event_before_day_14
denominator: new_accounts_with_complete_14_day_followup
window:
  start: onboarding_start_at
  end_exclusive: onboarding_start_at_plus_14_days
event_definition: core_value_completed
timezone: business_timezone_normalized
refresh: daily
version: "1.0"
~~~

Đây là mẫu nội dung metric specification trong tài liệu học, không phải file metadata của module. Cần bổ sung source, exclusion, deduplication, late-arriving policy và approver khi triển khai.

### 14.2. Mẫu báo cáo quyết định

~~~text
Audience / decision owner:
Decision required:
Snapshot and cohort maturity:
Metric definition version:
Top findings:
Evidence (numerator / denominator / time window):
Segments and sample sizes:
Data quality / freshness:
Recommendation:
Owner / due date:
Expected operational outcome:
Follow-up date:
Limitations / hypotheses to verify:
~~~

## 15. Bài tập thực hành

Sử dụng dataset giả lập trong mục 3 và các định nghĩa đã nêu. Hãy tự làm trước khi mở đáp án ở mục 16.

### Bài 1 — Chọn người dùng

Vì sao dashboard cho CS team lead cần action queue, trong khi Head of CS có thể cần trend theo cohort? Nêu một quyết định của từng vai trò.

### Bài 2 — Maturity và denominator

Một account bắt đầu onboarding ngày 28/11 và snapshot là 30/11. Account này có được đưa vào denominator activation 14 ngày không? Vì sao?

### Bài 3 — Tính activation

Trong cohort 10 account của tháng 10, có bao nhiêu account activated trong 14 ngày? Tính activation rate.

### Bài 4 — TTV

Tám account có first-value event có TTV: 3, 18, 5, 12, 2, 19, 10 và 18 ngày. Tính median TTV. Nêu hai thông tin cần hiển thị bên cạnh median.

### Bài 5 — Seat adoption

Tổng active seats là 38, licensed seats là 67. Tính seat adoption. Vì sao không nên lấy trung bình đơn giản của tỷ lệ từng account nếu muốn báo cáo tỷ lệ toàn nhóm?

### Bài 6 — Feature breadth và ticket

Tổng core feature groups đã dùng là 18 trên 10 account; tổng ticket là 20. Tính feature breadth trung bình/account và ticket trung bình/account.

### Bài 7 — Phân loại status

Phân loại A01, A02, A04, A07, A08, A10 thành on-time, late hoặc no value.

### Bài 8 — Action priority

Theo rule minh họa, account nào là P1? Account nào là P2? Giải thích bằng dữ liệu.

### Bài 9 — Chọn chart

Chọn loại biểu đồ phù hợp cho: activation theo cohort tháng; phân bố TTV; số account theo priority; so sánh activation giữa CS owners. Nêu thông tin cần đặt cạnh chart để tránh diễn giải sai.

### Bài 10 — KPI card

Thiết kế một KPI card cho activation 14 ngày. Liệt kê ít nhất năm thông tin nên có ngoài con số phần trăm.

### Bài 11 — Phát hiện fan-out

Một query join account với product events và support tickets trước khi aggregate. Account A có 10 events và 3 tickets. Nêu nguy cơ và cách sửa.

### Bài 12 — Null và zero

Một account không có first-value event. Một account khác không có event vì pipeline lỗi. Vì sao không được xem hai trường hợp là cùng một giá trị 0?

### Bài 13 — Viết recommendation

Với A04 (0 active days, 0 feature, 4 tickets) và A08 (1 active day, 1 feature, 5 tickets), viết một hành động ưu tiên cho mỗi account. Phân biệt quan sát với giả thuyết.

### Bài 14 — Access control

CS owner chỉ được xem account mình phụ trách. Nêu cách áp dụng row-level security và vì sao ẩn cột trên dashboard chưa đủ.

### Bài 15 — Freshness

Dashboard hiển thị snapshot 30/11 nhưng product event watermark mới tới 28/11. Nên hiển thị trạng thái gì và ảnh hưởng tới metric nào?

### Bài 16 — Đánh giá dashboard

Đề xuất ba chỉ số đo dashboard có cải thiện công việc CS hay không. Vì sao page views chưa đủ?

### Bài 17 — Pilot và causal claim

Một team dùng dashboard mới trong tháng 12 và activation tăng so với tháng 11. Có thể kết luận dashboard làm activation tăng không? Nêu ít nhất ba yếu tố gây nhiễu.

### Bài 18 — Thiết kế một trang overview

Đề xuất bố cục trang đầu cho CS team lead gồm tối đa sáu vùng thông tin. Giải thích vì sao mỗi vùng cần thiết cho quyết định.

## 16. Đáp án và tự đối chiếu

<details>
<summary>Mở đáp án sau khi tự làm</summary>

**Bài 1 — Chọn người dùng.**

CS team lead điều phối công việc hằng ngày, cần biết account nào cần liên hệ, lý do và owner. Head of CS quản lý chương trình, cần trend activation theo cohort, owner và plan để phân bổ nguồn lực hoặc điều chỉnh playbook.

**Bài 2 — Maturity.**

Không. Từ 28/11 đến 30/11 mới có hai ngày follow-up; account chưa đủ cửa sổ 14 ngày. Để ngoài denominator activation 14d và đánh dấu pending maturity.

**Bài 3 — Activation.**

A01, A03, A05, A06 và A09 đạt first value trong 14 ngày:

\[
Activation_{14d}=5/10=50\%.
\]

**Bài 4 — TTV.**

Sắp xếp: 2, 3, 5, 10, 12, 18, 18, 19. Median = \((10+12)/2=11,5\) ngày. Cần hiển thị tỷ lệ/no-value count và số account có first value (8/10); có thể thêm P25/P75.

**Bài 5 — Seat adoption.**

\[
38/67\approx56,7\%.
\]

Trung bình không trọng số cho mỗi account coi account có 4 seat ngang account có 10 seat. Nếu câu hỏi là tỷ lệ seat trên toàn bộ nhóm, phải chia tổng active seats cho tổng licensed seats.

**Bài 6 — Feature breadth và tickets.**

- Feature breadth trung bình = \(18/10=1,8\) nhóm/account.
- Ticket trung bình = \(20/10=2\) ticket/account.

Đây là average; cần xem phân bố để biết có tập trung ở vài account không.

**Bài 7 — Status.**

- On-time: A01.
- Late: A02, A07, A10.
- No value: A04, A08.

A03, A05, A06 và A09 cũng là on-time.

**Bài 8 — Priority.**

- P1: A04 và A08 vì đã đủ maturity nhưng chưa có first-value event.
- P2: A02, A07 và A10 vì có first value sau 14 ngày.

Đây là rule vận hành minh họa, không phải xác suất churn.

**Bài 9 — Chọn chart.**

- Activation theo cohort tháng: line chart hoặc column chart theo thời gian, kèm numerator/denominator và maturity.
- TTV: histogram/box plot, kèm no-value rate và sample size.
- Priority: sortable table/bar count, kèm action owner và next step.
- CS owner: horizontal bar có sample size/denominator; tránh xếp hạng owner khi số account quá nhỏ hoặc cohort mix khác nhau.

**Bài 10 — KPI card.**

Ngoài 50%, nên có numerator 5, denominator 10, target giả định 70%, gap −20 pp, cohort/time window, maturity rule, last refresh và link metric definition.

**Bài 11 — Fan-out.**

Một account với 10 events và 3 tickets có thể tạo 30 rows sau join. COUNT(*) hoặc SUM metric sẽ bị nhân lên. Aggregate events về account trước, tickets về account riêng, sau đó join các bảng account-level; dùng distinct event/ticket ID khi phù hợp.

**Bài 12 — Null và zero.**

No event trong dữ liệu đầy đủ có thể là trạng thái no value. Pipeline lỗi là unavailable/missing measurement; không biết event có xảy ra hay không. Cần data quality flag và freshness watermark, không tự điền 0.

**Bài 13 — Recommendation.**

- A04: Quan sát = 0 active days, 0 feature, 4 tickets. Giả thuyết = setup hoặc quyền truy cập bị chặn. Hành động = CS + Support kiểm tra cấu hình và hướng dẫn workflow đầu-cuối; ghi blocker sau xác minh.
- A08: Quan sát = 1 active day, 1 feature, 5 tickets. Giả thuyết = khách gặp friction trong workflow hoặc chưa hiểu cách sử dụng. Hành động = phân loại ticket, gọi discovery ngắn và lập buổi hướng dẫn có mục tiêu.

Không biến giả thuyết thành nguyên nhân đã được xác nhận.

**Bài 14 — Access control.**

Áp dụng row-level security ở warehouse/semantic layer theo owner/team mapping và xác thực người dùng. Ẩn cột chỉ thay đổi giao diện; người dùng có thể truy cập dữ liệu qua export/API/nguồn khác nếu quyền không được kiểm soát tại data layer.

**Bài 15 — Freshness.**

Hiển thị delayed/partial, ghi watermark 28/11 và cảnh báo snapshot 30/11 chưa hoàn chỉnh. Activation event, active days, feature breadth và seat adoption có thể thiếu hoạt động hai ngày cuối; không phát hành như số cuối kỳ.

**Bài 16 — Đánh giá dashboard.**

Ví dụ: thời gian từ P1 đến first contact; tỷ lệ P1 có owner/next action trong SLA; tỷ lệ action có outcome/status được cập nhật. Page views không cho biết người dùng có tìm được account, làm đúng hành động hay cải thiện quy trình không.

**Bài 17 — Pilot.**

Chưa thể kết luận causal. Yếu tố gây nhiễu có thể gồm: cohort mix khác nhau, mùa vụ/marketing, thay đổi nhân sự hoặc workload CS, pricing/product release, quy trình onboarding đổi cùng lúc và sample size nhỏ. Cần design so sánh phù hợp và analysis plan.

**Bài 18 — Overview.**

Một bố cục hợp lý: (1) bộ lọc cohort/owner/plan; (2) KPI activation và target; (3) TTV distribution kèm no-value; (4) trend cohort đã mature; (5) adoption/seat usage; (6) P1/P2 action queue. Mỗi vùng hỗ trợ lần lượt chọn phạm vi, đánh giá outcome, chẩn đoán tốc độ, theo dõi xu hướng, đánh giá độ sâu sử dụng và hành động.

</details>

## 17. Checklist nghiệm thu trước khi phát hành

### A. Audience và quyết định

- [ ] Có một nhóm người dùng chính và một decision owner được xác định.
- [ ] User story mô tả nhiệm vụ cụ thể của người dùng.
- [ ] Mỗi KPI/chart có câu hỏi hoặc quyết định tương ứng.
- [ ] Overview, worklist và detail có vai trò rõ ràng.
- [ ] Action queue có owner, next step, due date và outcome.

### B. Metric và dữ liệu

- [ ] Activation event là core-value event, không phải login/page view.
- [ ] Denominator activation chỉ gồm account đủ 14 ngày follow-up.
- [ ] TTV hiển thị cùng no-value rate và sample size.
- [ ] Active days, seat và feature breadth có định nghĩa thống nhất.
- [ ] Account summary có grain một account/snapshot.
- [ ] Event/ticket/seat được aggregate riêng trước khi join.
- [ ] Zero, null và unavailable được phân biệt.
- [ ] Freshness watermark và snapshot time hiển thị rõ.

### C. Dashboard và trải nghiệm

- [ ] KPI card có value, numerator/denominator, target/baseline và time window.
- [ ] Chart phù hợp với loại câu hỏi.
- [ ] Segment breakdown có sample size và filter context.
- [ ] Có filter reset, trạng thái filter và drill-through.
- [ ] Không dùng màu làm tín hiệu duy nhất.
- [ ] Có bảng thay thế và typography dễ đọc.
- [ ] Không hiển thị dữ liệu cá nhân không cần thiết.

### D. Recommendation và hành động

- [ ] Báo cáo tách observation, hypothesis và verified cause.
- [ ] Mỗi recommendation gắn evidence, owner, due date và outcome.
- [ ] Priority rule được business owner phê duyệt.
- [ ] Không diễn giải priority thành xác suất churn.
- [ ] Expected impact có điều kiện và cách đo lại.
- [ ] Giới hạn sample size và maturity được nêu.

### E. Governance và vận hành

- [ ] Role/row-level security được kiểm ở data layer.
- [ ] Export và access có audit theo policy.
- [ ] Metric owner, source owner và target approver được ghi.
- [ ] SQL/model/code và metric definition có version.
- [ ] Data-quality checks chạy trước publish.
- [ ] Có delayed/partial state khi source chưa đủ.
- [ ] Có runbook khi event, ticket hoặc seat data bị trễ.
- [ ] Có feedback loop để cập nhật action status và đánh giá dashboard.
- [ ] **STEP 4 chỉ hoàn thành phần viết Knowledge; chưa thực hiện Content QA STEP 6.**

## Ghi nhớ

Dashboard có ích bắt đầu từ **người dùng và quyết định**. Trong dự án này, CS team lead cần ưu tiên account onboarding; vì vậy trang overview phải cho biết activation 14 ngày, time-to-value, adoption và cohort trend, còn action queue phải chỉ ra account, bằng chứng, owner và bước tiếp theo. Với dữ liệu giả lập 10 account, activation 14 ngày là **5/10 = 50%**, median TTV của tám account đã đạt value là **11,5 ngày**, seat adoption là **38/67 = 56,7%**, và có hai account chưa đạt first value. A04 và A08 được ưu tiên kiểm tra, nhưng các tín hiệu usage/ticket chỉ tạo giả thuyết để CS xác minh, không chứng minh nguyên nhân. Denominator phải đủ maturity; KPI phải có metric contract; SQL/Python cần aggregate đúng grain; freshness, quyền truy cập và chất lượng dữ liệu phải hiển thị. Báo cáo cuối cần chuyển phát hiện thành hành động có owner, hạn xử lý và outcome để đánh giá lại. Trong **DATA_ANALYTICS**, thành công của dashboard được đo bằng quyết định và công việc được cải thiện, không phải số lượng biểu đồ hay lượt xem.





