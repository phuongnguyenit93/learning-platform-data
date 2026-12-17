# Lập kế hoạch ghi nhận exposure và kết quả đo lường

Một A/B test có thể được chia nhóm ngẫu nhiên đúng nhưng vẫn cho kết quả không thể tin cậy nếu dữ liệu đo lường sai: có khách được phân treatment nhưng không thấy tính năng; một màn hình phát cùng sự kiện exposure nhiều lần; booking được ghi trước khi người dùng có cơ hội thấy biến thể; hoặc mẫu số bị thu nhỏ chỉ còn những người “có tương tác”.

Với **DATA_ANALYTICS**, việc chuyển câu hỏi kinh doanh thành kế hoạch phân tích không bắt đầu ở p-value. Nó bắt đầu ở **hợp đồng đo lường**: xác định ai được phép vào thí nghiệm, khi nào được phân nhóm, khi nào thực sự tiếp xúc với trải nghiệm, outcome nào được tính, cửa sổ ghi nhận bao lâu và dữ liệu sẽ được đối soát ra sao. Từ hợp đồng đó, Python hoặc R mới có thể hỗ trợ khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm và đưa ra khuyến nghị có căn cứ.

Bài thuộc chương **Thiết kế A/B test cơ bản**, tập trung vào việc **lập kế hoạch ghi nhận exposure và kết quả đo lường** trước khi lập trình tính toán hiệu quả. Đây là phần thiết kế instrumentation và phân tích, không phải hướng dẫn “đợi có dữ liệu rồi xem metric nào tăng”.

**Toàn bộ tên tính năng, khách hàng, số sự kiện, booking và thời gian trong bài là dữ liệu giả định phục vụ học tập**, không phải dữ liệu của một tổ chức thực tế. Các đoạn Python để người học tự thực hành; bước biên soạn tài liệu không chạy Python hay Content QA chuyên môn.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **eligibility, assignment, exposure, interaction, outcome** và **ingestion**, không gộp chúng thành một sự kiện duy nhất.
2. Thiết kế sơ đồ dòng sự kiện bảo đảm **mỗi đơn vị được phân nhóm nhất quán**, exposure được ghi ở **điểm tiếp xúc thực** và không phụ thuộc vào việc người dùng có chuyển đổi.
3. Định nghĩa KPI chính, guardrail, mẫu số, đơn vị phân tích, cửa sổ đo, múi giờ và thời điểm khóa dữ liệu **trước khi chạy test**.
4. Phân biệt phân tích **intention-to-treat (ITT)** với phân tích **chỉ trên khách đã exposure** và hiểu thiên lệch chọn mẫu hậu phân bổ.
5. Viết một **event contract** cho assignment, exposure, booking confirmed và crash: khóa định danh, thời gian, variant, version, nguồn dữ liệu và tính idempotent.
6. Xây đường dữ liệu **event log → deduplicate → xác minh assignment/exposure → gắn outcome → bảng phân tích một hàng/khách**.
7. Kiểm tra **Sample Ratio Mismatch (SRM)** đúng trên tập được phân bổ, đồng thời kiểm tra **exposure coverage** riêng, không đánh đồng hai vấn đề.
8. Phát hiện sự kiện trùng, đảo thứ tự thời gian, mất event, user bị nhiều variant, log đến muộn, outcome chưa đủ thời gian theo dõi và dữ liệu không hợp lệ.
9. Tính đối soát KPI theo **assigned cohort**, **exposed subset** và guardrail; giải thích rõ giới hạn của mỗi cách tính.
10. Lập checklist trước launch, trong rollout và trước khi đọc kết quả, cùng định dạng báo cáo có thể kiểm chứng.

## 2. Tình huống xuyên suốt: thử nghiệm luồng xác nhận booking

Giả sử một ứng dụng thử màn hình xác nhận booking mới. Thiết kế có hai nhánh:

- **Control:** luồng xác nhận hiện tại.
- **Treatment:** luồng xác nhận mới, được dự định hiển thị tại cùng một điểm trong hành trình.

**Đơn vị randomization là khách hàng** (một `user_id` ổn định), không phải phiên, lượt xem hay booking. Người dùng đã được xác định đủ điều kiện **trước thời điểm phân nhóm** sẽ được gán một nhánh theo tỷ lệ thiết kế **50:50**.

### 2.1. Kịch bản số học giả định

| Chỉ số, trên cùng một tập phân tích | Control | Treatment |
| --- | ---: | ---: |
| Khách đủ điều kiện và được phân nhóm | **5.000** | **5.000** |
| Khách thực sự có exposure hợp lệ trong 24 giờ đầu | **4.500** | **4.350** |
| Khách có booking confirmed trong 7 ngày tính từ assignment | **550** | **610** |
| Trong số khách đã exposure, khách có booking confirmed cùng cửa sổ | **500** | **540** |
| Khách **không** exposure nhưng có booking confirmed qua đường khác | **50** | **70** |
| Khách có ít nhất một sự cố crash được ghi nhận trong 7 ngày | **60** | **85** |

**Tập đủ điều kiện trong ví dụ có 10.000 khách**, đã được chia thành hai cohort 5.000–5.000 để dễ đối soát. Đây là **mẫu tổng hợp được dựng sẵn**, không phải bằng chứng một thuật toán randomization ngoài đời đã hoạt động đúng.

Định nghĩa outcome quan trọng: **“khách có ít nhất một booking confirmed trong 7 ngày kể từ assignment”**. Cả người được exposure và không được exposure đều có thể hoàn tất booking qua **luồng thay thế**; vì vậy người **không exposure vẫn có thể có outcome=1**.

Trong dữ liệu minh họa, một khách chỉ có tối đa một booking được tạo để giữ phép tính đơn giản. Trong hệ thống thật, có thể có nhiều booking/khách; KPI chính vẫn là **cờ 0/1 sau khi gộp về khách**, không phải số event booking.

### 2.2. Chốt lịch đo lường

Trong notebook giả định, toàn bộ khách được phân nhóm tại **01/11/2026 09:00 UTC**:

- Exposure xảy ra **20 phút sau assignment** ở những khách thực sự được hiển thị màn hình.
- Outcome booking confirmed, nếu có, được tạo **48 giờ sau assignment**.
- Crash được tạo **24 giờ sau assignment** cho các khách thuộc tập crash minh họa.
- **Cửa sổ primary outcome:** từ assignment (bao gồm) đến **trước assignment + 7 ngày**.
- **Cửa sổ exposure:** từ assignment (bao gồm) đến **trước assignment + 24 giờ**.
- **Thời điểm chốt dữ liệu:** **10/11/2026 09:00 UTC**, khi tất cả khách minh họa đã đủ 7 ngày theo dõi.

Dữ liệu thật thường có nhiều ngày enrollment, không cùng một giờ; khi đó mỗi khách có **cửa sổ riêng**. Việc chọn một mốc chung ở đây chỉ để minh họa các phép đối soát dễ hiểu.

## 3. Năm mốc không được đánh đồng

### 3.1. Eligibility: ai đủ điều kiện được cân nhắc?

**Eligibility** phải được chốt bằng các tín hiệu **có trước assignment**. Ví dụ: khách đã đăng nhập, ứng dụng có phiên bản hỗ trợ, thuộc thị trường được bật test, chưa nằm trong một thử nghiệm xung đột.

Không được định nghĩa nhóm đủ điều kiện bằng một điều kiện chỉ biết **sau khi thấy treatment** hoặc bị treatment ảnh hưởng, rồi gọi đó là toàn bộ người được randomize.

Cần lưu:

- tiêu chí đủ điều kiện, thời gian đánh giá và phiên bản rule;
- ID của đơn vị randomization;
- môi trường app, nền tảng, phân khúc hoặc thị trường hợp lệ;
- lý do loại trừ đã được quyết định trước;
- cơ chế chống đưa cùng người vào nhiều lần không chủ ý.

### 3.2. Assignment: người dùng được gán nhánh nào?

**Assignment** là kết quả của việc gán control/treatment, kể cả khi màn hình chưa được mở hoặc event exposure chưa phát. Assignment nên được thực hiện bởi một dịch vụ hoặc hàm bucketing **ổn định theo cùng experiment_id, user_id và salt/version**.

Đặc tính cần kiểm chứng:

1. **Tính ổn định:** cùng người và cùng phiên bản thí nghiệm được gán đúng **một variant** trong thời gian có hiệu lực.
2. **Độc lập với outcome:** không dùng việc đã booking, hành vi sau assignment hoặc kết quả mong muốn để quyết định nhánh.
3. **Tỷ lệ thiết kế:** dự kiến 50:50, nhưng mẫu hữu hạn có thể dao động ngẫu nhiên.
4. **Tách biệt thử nghiệm:** tránh một người bị gán các biến thể xung đột khi thiết kế không cho phép.
5. **Thời điểm assignment:** phải rõ ràng và xảy ra **trước khi phân tích outcome được ghi nhận**.

**Bảng assignment/cohort là nguồn chuẩn để tạo mẫu số ITT.** Không lấy bảng exposure làm mẫu số toàn thí nghiệm.

### 3.3. Exposure: người dùng thực sự thấy trải nghiệm?

**Exposure** là sự kiện người dùng **đã được tiếp xúc với biến thể tại điểm kích hoạt được định nghĩa**. Trong bài:

> Exposure hợp lệ xảy ra khi vùng giao diện xác nhận booking tương ứng với variant **đã được render và hiển thị** trong phiên hợp lệ. Client ghi sự kiện sau khi render thành công, gắn `experiment_id`, `user_id`, `variant`, `event_id` và thời điểm sự kiện.

Lựa chọn event “rendered/visible” là **hợp đồng đo lường cụ thể của bài**, cần có khả năng kỹ thuật để kiểm chứng. Nếu hệ thống chỉ log server-side decision hoặc API response, đó có thể là **delivery/decision**, **không bảo đảm người dùng đã nhìn thấy UI**. Phải đặt tên event theo thứ thực sự đo, không gắn nhãn “exposed” quá mức.

**Control cũng phải có điểm exposure tương ứng**, ví dụ khi màn hình hiện tại xuất hiện ở cùng điểm kích hoạt. Nếu chỉ treatment bắn exposure, không thể đối soát hai nhóm một cách đối xứng.

### 3.4. Interaction: hành động tiếp theo

Nhấp nút xác nhận, scroll, điền form hoặc tương tác với giao diện là **interaction event**. Interaction xảy ra **sau exposure**, có thể bị ảnh hưởng trực tiếp bởi variant.

Đừng gộp “đã nhìn màn hình” và “đã nhấn nút” thành cùng một khái niệm. Nếu định nghĩa exposure bằng **đã click**, ta chỉ giữ người có hành vi mà treatment có thể thay đổi, tạo **selection bias** khi so hai nhóm.

### 3.5. Outcome: điều cần đo để ra quyết định

Outcome trong ví dụ:

\[
Y_i=\mathbf{1}
\{\text{khách }i\text{ có ≥1 booking confirmed trong cửa sổ đo}\}.
\]

Với KPI này, người không booking có `Y=0`, **không phải missing**. Người không exposure nhưng booking qua đường khác vẫn có thể `Y=1`.

Một outcome khác như **doanh thu**, **tổng booking**, **giá trị đơn bình quân** hoặc **số lần crash** có estimand và mẫu số riêng. Không được đổi tên KPI sau khi xem kết quả.

### 3.6. Ingestion: khi hệ thống nhận được log

Sự kiện có ít nhất hai thời điểm:

- `event_at_utc`: lúc sự kiện xảy ra theo nguồn ghi nhận.
- `received_at_utc`: lúc pipeline nhận/ghi sự kiện.

**Thời điểm ingestion không đồng nghĩa thời điểm hành vi.** Nếu event booking xảy ra trước hạn 7 ngày nhưng gửi lên chậm, việc dùng `received_at` để quyết định có thuộc cửa sổ outcome có thể phân loại sai. Ngược lại, timestamp client có thể sai do lệch đồng hồ, nên cần chính sách xác thực nguồn thời gian, xử lý log đến muộn và đối soát với server.

## 4. Sơ đồ tracking từ người dùng đến bảng phân tích

~~~text
Khách đủ điều kiện
      |
      v
Assignment (phân control/treatment)
      |             \
      |              \---- Có thể chưa mở màn hình
      v
Decision/Delivery (server hoặc SDK)
      |
      v
Exposure (màn hình thực sự render/visible)
      |
      +------> Interaction (click, submit, lỗi UI...)
      |
      v
Outcome: booking confirmed trong 7 ngày từ ASSIGNMENT
      |
      +------> Guardrail: crash, lỗi, độ trễ, hủy...
      |
      v
Pipeline sự kiện (event ID, timestamp, nguồn, phiên bản)
      |
      v
Dedupe -> xác minh cohort và variant -> join -> cửa sổ đo
      |
      v
1 hàng/khách được assignment: ITT + exposure flag + outcome + guardrail
~~~

Nhánh “không mở màn hình” **vẫn thuộc cohort ITT**, vẫn có thể phát sinh outcome. Một sơ đồ tracking tốt phải phân biệt rõ **nhánh không exposure** với **thiếu event do logging lỗi**; chỉ nhìn thấy không có event thì chưa biết chắc trường hợp nào xảy ra.

## 5. Event contract tối thiểu phải thống nhất trước launch

Một event contract cần được sản phẩm, kỹ thuật, dữ liệu và người ra quyết định cùng xác nhận.

### 5.1. Bốn loại sự kiện của ví dụ

| Event | Khi nào phát? | Ý nghĩa và nguồn dự kiến |
| --- | --- | --- |
| `experiment_assigned` | Khi hệ thống **gán nhánh** cho khách đủ điều kiện | Ghi phân bổ, không phụ thuộc việc UI đã render |
| `experiment_exposed` | Sau khi UI theo variant **được hiển thị theo rule** | Xác nhận exposure ở điểm kích hoạt đã định nghĩa |
| `booking_confirmed` | Khi booking đổi sang trạng thái confirmed hợp lệ | Outcome; nguồn nên là hệ thống booking có khóa booking |
| `app_crash_reported` | Khi hệ thống ghi nhận crash có liên quan khách/kỳ | Guardrail; có thể được ghi độc lập với luồng booking |

Các event khác như click, latency, payment error, support ticket là **bổ sung theo metric plan**; không nên thu thập vô hạn event không rõ mục tiêu và thời gian lưu.

### 5.2. Trường dữ liệu cốt lõi

| Trường | Bắt buộc ở đâu? | Quy định |
| --- | --- | --- |
| `event_id` | Mọi event | Khóa duy nhất cho một **sự kiện logic**, ổn định khi retry để dedupe |
| `event_name` | Mọi event | Một giá trị trong danh mục đã đăng ký; có version |
| `experiment_id` | Assignment và exposure; gắn qua cohort khi dùng outcome | Không trộn hai thử nghiệm khác nhau |
| `unit_id` | Mọi event sau khi quy đổi về cùng thực thể | ID khách pseudonymous, dùng để join |
| `variant` | Assignment/exposure; có thể được bổ sung từ cohort cho outcome | Control/treatment theo hợp đồng; **không lấy variant ở outcome làm nguồn chuẩn** |
| `event_at_utc` | Mọi event | Timestamp chuẩn UTC của **sự kiện thực** |
| `received_at_utc` | Mọi event | Thời điểm ingestion, dùng kiểm tra độ trễ/lateness |
| `schema_version` | Mọi event | Cho phép phát hiện thay đổi cấu trúc event |
| `source` | Mọi event | Server assignment, client exposure, booking backend, crash reporter... |
| `booking_id` | Booking event | Khóa booking để chống đếm lặp; không thay `event_id` |
| `assignment_version`/`salt_id` | Assignment trong hệ thống thật | Để kiểm tra stable bucketing và rollout |
| `client_version`/`surface_id` | Exposure thực tế khi có ý nghĩa | Để kiểm tra UI/SDK có hỗ trợ và đúng điểm kích hoạt |

Trong notebook rút gọn, dùng một subset trường đủ cho phép tính. Trong production, **event_id không thay thế khóa nghiệp vụ**: retry có thể tạo nhiều `event_id` khác nhau cho **cùng một booking_id** nếu producer triển khai sai. Do đó cần cả kiểm tra theo `event_id` lẫn quy tắc chống đếm trùng theo đối tượng booking.

### 5.3. Quy ước idempotency

Một event có thể gửi lại do mạng yếu. Nếu producer retry **cùng sự kiện logic** thì nên giữ **cùng event_id**, giúp receiver thực hiện dedupe idempotent.

Mục tiêu đo lường: **mỗi khách chỉ có một first exposure hợp lệ cho phân tích theo khách**, dù thực tế có nhiều lần render hợp lệ. Vì thế:

- **Dedupe log vật lý:** loại retry có cùng `event_id`.
- **Chọn first logical exposure:** nếu một khách có nhiều exposure hợp lệ khác nhau, chọn sự kiện đầu tiên đúng contract.
- **Không xóa lịch sử exposure thật:** vẫn có thể giữ các lần exposure khác để đánh giá tần suất, nhưng primary exposure flag chỉ là cờ khách đã thấy trải nghiệm ít nhất một lần.
- **Không dùng `COUNT(*)` của exposure event thay cho số khách exposed.**

### 5.4. Điều kiện thời gian và thứ tự

Một event exposure dùng trong primary tracking phải thỏa:

\[
t_{\mathrm{assignment}}
\le t_{\mathrm{exposure}}
<t_{\mathrm{assignment}}+24\text{ giờ}.
\]

Outcome 7 ngày theo ITT:

\[
t_{\mathrm{assignment}}
\le t_{\mathrm{booking}}
<t_{\mathrm{assignment}}+7\text{ ngày}.
\]

Các bất đẳng thức này là **quy tắc của ví dụ**, không phải quy tắc cố định cho mọi sản phẩm. Nếu doanh nghiệp dùng outcome sau exposure, phải định nghĩa một estimand khác và giải quyết vấn đề người không exposure/selection/khác thời gian khởi đầu.

**Cần nói rõ ở biên:** trong bài dùng cửa sổ **trái đóng, phải mở**. Booking đúng vào `assignment+7 days` nằm **ngoài** cửa sổ; không để mỗi nhóm triển khai dùng một quy tắc ngầm khác.

## 6. Kế hoạch measurement: primary, secondary, guardrail và diagnostic

| Loại | Metric | Đơn vị/mẫu số | Mục đích |
| --- | --- | --- | --- |
| **Primary** | ITT confirmed conversion 7 ngày | **Số khách assigned có booking / tất cả khách assigned đủ điều kiện** | Mục tiêu đã chốt để so treatment–control |
| **Guardrail** | Tỷ lệ khách có crash trong 7 ngày | **Số khách assigned có crash / tất cả khách assigned** | Phát hiện tác hại kỹ thuật |
| **Diagnostic** | Exposure coverage trong 24 giờ | **Số khách assigned có first exposure hợp lệ / số khách assigned** | Kiểm tra delivery/rendering, chênh cơ hội exposure |
| **Diagnostic** | Tracking latency | Độ trễ `received_at - event_at` trên event hợp lệ | Phát hiện log đến muộn/SDK lỗi |
| **Diagnostic** | Tỷ lệ event trùng | Event retry trùng / tổng event raw | Đánh giá idempotency, không phải KPI sản phẩm |
| **Secondary** | Completion latency, booking value, error rate | Đúng grain và cửa sổ tương ứng | Giải thích cơ chế hoặc chi phí/lợi ích |

Một metric có thể có lợi cho **business** nhưng xấu cho **guardrail**. Không được bỏ guardrail chỉ vì primary metric tăng.

### 6.1. Một metric plan cần thêm những gì?

Mỗi metric nên có:

1. **Tên và chủ sở hữu:** một mô tả không thể hiểu thành hai ý.
2. **Estimand:** trên đối tượng nào, điều kiện nào, can thiệp/treatment so với control ra sao.
3. **Grain:** khách, booking, phiên hay tuần.
4. **Tử số và mẫu số:** gồm trường hợp 0, missing và bỏ trống theo quy tắc nào.
5. **Mốc thời gian:** assignment/exposure, cửa sổ, timezone, cutoff và lateness.
6. **Nguồn chuẩn:** bảng booking, assignment registry, telemetry.
7. **Xử lý retry và nhiều lần hành vi:** `DISTINCT user_id`, `booking_id` hay event.
8. **Hướng tốt/xấu và ngưỡng:** tỷ lệ chuyển đổi cao tốt; crash tăng xấu.
9. **Thủ tục thống kê và rủi ro sai lầm:** mức tin cậy, kiểm định nhiều metric, cách xem theo ngày.
10. **Quy tắc dừng/đọc kết quả:** đã định trước hay chỉ để giám sát an toàn.

**Tuyệt đối không chọn primary metric sau khi xem bảng cuối kỳ**, vì làm vậy tăng rủi ro chọn một kết quả tình cờ có lợi.

## 7. Assignment không phải exposure: lý do phải ưu tiên ITT

### 7.1. Intention-to-treat (ITT)

Với thí nghiệm được randomize theo khách, một ước lượng so treatment–control cơ bản là:

\[
\widehat p_g^{ITT}
=\frac{\#\{\text{khách được gán nhóm }g\text{ và có outcome trong cửa sổ}\}}
{\#\{\text{khách đủ điều kiện được gán nhóm }g\}},
\]

trong đó \(g\in\{C,T\}\). Chênh:

\[
\widehat\Delta_{ITT}
=\widehat p_T^{ITT}-\widehat p_C^{ITT}.
\]

Đối với dữ liệu minh họa:

\[
\widehat p_C^{ITT}=\frac{550}{5000}=0{,}11
=\boxed{11{,}00\%},
\]

\[
\widehat p_T^{ITT}=\frac{610}{5000}=0{,}122
=\boxed{12{,}20\%}.
\]

Do đó:

\[
\boxed{
\widehat\Delta_{ITT}
=12{,}20\%-11{,}00\%
=+1{,}20\text{ điểm phần trăm (pp)}.
}
\]

Thay đổi tương đối so với control:

\[
\frac{0{,}122-0{,}110}{0{,}110}\times100\%
\approx\boxed{+10{,}91\%}.
\]

**Điều được ước lượng:** hiệu quả của **việc được gán** vào treatment so với control trên outcome, dưới thiết kế/điều kiện thí nghiệm. Nếu treatment không được delivered tới một số người, ITT vẫn tính họ vào nhánh được gán, phản ánh thực tế triển khai và hiệu ứng của **assignment policy**. Nó có thể bị “pha loãng” so với hiệu ứng trên người thật sự nhìn thấy UI, nhưng giữ nền tảng so sánh ngẫu nhiên.

### 7.2. Exposure coverage là KPI chất lượng delivery riêng

Trong ví dụ:

\[
\widehat q_C
=\frac{4500}{5000}
=\boxed{90{,}00\%},
\]

\[
\widehat q_T
=\frac{4350}{5000}
=\boxed{87{,}00\%}.
\]

Chênh coverage treatment − control là:

\[
87{,}00\%-90{,}00\%
=\boxed{-3{,}00\text{ pp}}.
\]

Đây là tín hiệu cần **điều tra delivery, render hoặc instrumentation**, không phải tự động chứng minh treatment gây giảm exposure. Có thể là tác động của thay đổi giao diện, lỗi logging, mức đủ điều kiện tại điểm trigger hoặc khác biệt ngẫu nhiên. Phải xác minh cơ chế.

### 7.3. Nếu chỉ giữ người đã exposure?

Tỷ lệ trong subset exposed:

\[
\widehat p_C^{exposed}
=\frac{500}{4500}
\approx\boxed{11{,}11\%},
\]

\[
\widehat p_T^{exposed}
=\frac{540}{4350}
\approx\boxed{12{,}41\%}.
\]

Chênh exposed subset xấp xỉ **+1,30 pp**. Nó khác ITT **+1,20 pp**.

**Điểm quan trọng:** nhóm exposed là tập được xác định bằng một biến **xảy ra sau assignment** và có thể bị treatment ảnh hưởng. Khi điều kiện hóa trên exposure, ngẫu nhiên hóa ban đầu **không bảo đảm** hai subset exposed còn so sánh công bằng. Vì vậy:

> **Không gọi chênh +1,30 pp trong exposed subset là tác động nhân quả “trên những người đã nhìn thấy”, nếu chưa có thiết kế và giả định bổ sung.**

Trong ví dụ, outcome cho subset exposed vẫn được tính trong **cùng cửa sổ 7 ngày từ assignment** để dễ đối chiếu. Nếu muốn phân tích “booking **sau** exposure”, cần một cửa sổ và estimand khác, xử lý đúng thứ tự event và nguy cơ **immortal time/selection**. Không đổi mốc từ assignment sang exposure rồi so p-value như hai metric thay thế được cho nhau.

### 7.4. Người không exposure không phải dữ liệu “hỏng”

Tổng số khách không exposure:

- Control: **500** khách, có **50** khách vẫn confirmed.
- Treatment: **650** khách, có **70** khách vẫn confirmed.

Nếu xóa họ, ta loại khỏi ITT một phần đối tượng được randomize và có thể thay đổi mức liên hệ. Hãy xem **không exposure** là một trạng thái cần chẩn đoán, phân biệt:

1. người không đi đến màn hình được đo;
2. UI render thất bại;
3. event exposure bị mất/trễ;
4. eligibility/trigger bị thay đổi;
5. người dùng đi booking qua luồng khác.

Các nguyên nhân này có hậu quả sản phẩm và suy luận khác nhau.

## 8. SRM trên assignment khác chênh lệch exposure

**Sample Ratio Mismatch (SRM)** là dấu hiệu số lượng đơn vị ở các nhánh **không khớp tỷ lệ randomization đã định** vượt mức dao động ngẫu nhiên mong đợi.

Với tỷ lệ thiết kế 50:50 và **10.000 khách assigned**, số kỳ vọng là:

\[
E[n_C]=E[n_T]=5000.
\]

Trong ví dụ số quan sát cũng 5000/5000, nên thống kê chi-square SRM là 0 và p-value tương ứng là 1 trong phép kiểm tra cơ bản này. **Điều đó không xác nhận toàn bộ hệ thống phân nhóm đúng**: ID có thể sai, hash không ổn định, variant bị đổi, cohort bị lọc nhầm hoặc một phân khúc cụ thể vẫn có vấn đề.

### 8.1. Không dùng 4.500/4.350 để làm một SRM chuẩn 50:50 mà không suy xét

Tổng exposed là **8.850**, trong đó control 4.500 và treatment 4.350. Không nên lấy hai con số exposed rồi tùy tiện gọi sự khác nhau là **SRM của assignment**, vì:

- denominator đã bị **selection sau randomization**;
- exposure probability có thể khác nhau theo variant vì trigger/UI;
- event exposure có thể bị thiếu tùy nền tảng;
- cùng nhóm assigned có nhiều nguyên nhân không được exposed.

**SRM chính được kiểm tra trên assignment cohort đủ điều kiện**. Còn tỷ lệ exposure theo nhánh là **delivery/trigger diagnostic**; nếu chênh lớn phải điều tra riêng.

### 8.2. Kiểm tra SRM theo phân khúc

Ngoài toàn cục, nên đối soát:

- nền tảng Android/iOS/Web;
- ứng dụng phiên bản hỗ trợ và surface;
- ngày/giờ assignment;
- thị trường, vùng, loại khách;
- experiment version/salt ID.

Nhưng **không quét hàng trăm phân khúc rồi diễn giải mọi p-value nhỏ là lỗi**; cần chốt các phân khúc kiểm tra kỹ thuật quan trọng, xem quy mô và multiplicity, ưu tiên kiểm tra logic assignment/telemetry.

## 9. Kế hoạch đo thời gian: maturity, cutoff và late arrivals

### 9.1. Outcome window phải gắn với anchor rõ ràng

Trong ví dụ, outcome là `booking_confirmed` trong:

\[
[\,t_{\mathrm{assigned}},\quad t_{\mathrm{assigned}}+7\text{ ngày}\,).
\]

Một booking xảy ra **trước assignment** không được tính do treatment. Một booking xảy ra **sau ngày thứ bảy** cũng không thuộc primary outcome. Cùng quy tắc áp dụng cho cả control/treatment.

Không dùng `booking.event_date` theo UTC cho một nhánh và ngày địa phương cho nhánh khác. Chọn một hệ quy chiếu thời gian chuẩn và chuyển đổi chỉ ở lớp hiển thị.

### 9.2. Chỉ đánh giá khách đủ thời gian theo dõi

Nếu dữ liệu được chốt tại `cutoff`, khách được gán tại `assignment_at` chỉ **matured** cho outcome 7 ngày khi:

\[
t_{\mathrm{assignment}}+7\text{ ngày}
\le t_{\mathrm{cutoff}}.
\]

Nếu mới được phân nhóm 2 ngày, việc gán chưa có booking thành **0 sau 7 ngày** sẽ đánh giá thấp conversion vì thời gian quan sát chưa đủ. Giữ toàn bộ cohort nhưng hoãn primary analysis đến khi đủ maturity hoặc dùng chiến lược censoring/survival phù hợp nếu câu hỏi yêu cầu đọc sớm; không âm thầm thay mẫu số.

### 9.3. Late events và watermark

Dữ liệu booking có thể tới pipeline chậm hơn thời điểm sự kiện. Một kế hoạch production nên có:

- mức trễ chấp nhận được (*lateness allowance*);
- watermark/cutoff cố định cho báo cáo;
- đối soát ingestion latency theo variant/source;
- chính sách xử lý event đến sau cutoff;
- dấu vết version của mọi lần tái tính KPI.

Ví dụ: một booking xảy ra trong ngày thứ sáu nhưng được gửi lên ngày thứ tám vẫn thuộc **event-time window** 7 ngày; tuy nhiên có được xuất hiện trong bản báo cáo hay không còn phụ thuộc **cutoff ingestion** đã công bố. Không được thay đổi cutoff theo hướng làm treatment đẹp hơn.

### 9.4. Exposure từ client có clock drift

Sự kiện client có thể ghi sai giờ nếu thiết bị lệch clock. Cần:

- timestamp server nhận sự kiện để chẩn đoán;
- offset client/server khi có cơ chế đáng tin;
- giới hạn thời gian hợp lý;
- quarantine event có timestamp quá khứ/tương lai bất thường;
- phân biệt event thật sự trước assignment và event chỉ sai đồng hồ.

Không tự sửa timestamp không có bằng chứng rồi vẫn gọi đó là log gốc.

## 10. Thực hành Python: dựng log và bảng ITT có thể đối soát

Các ô sau dùng **pandas**, **NumPy** và **SciPy**. Mã tạo toàn bộ dữ liệu minh họa trong notebook, không cần tải file hoặc truy cập API. Các phép kiểm tra cho phép người học theo dõi chuỗi xử lý từ 10.000 người assigned đến KPI cuối cùng.

**Giới hạn:** bộ dữ liệu được dựng sao cho đúng số lượng trong bảng tình huống. Nó **không mô phỏng đầy đủ cơ chế randomization thật**, không chứng minh CI/p-value có tính hợp lệ ngoài thiết kế và không thay thế QA instrumentation production.

### Ô 1 — Chốt hợp đồng đo lường dưới dạng cấu hình

~~~python
import numpy as np
import pandas as pd

EXPERIMENT_ID = "checkout_confirmation_ui_v1"
VARIANTS = ("control", "treatment")
ASSIGNMENT_UTC = pd.Timestamp("2026-11-01T09:00:00Z")
CUTOFF_UTC = pd.Timestamp("2026-11-10T09:00:00Z")

EXPOSURE_WINDOW = pd.Timedelta(hours=24)
OUTCOME_WINDOW = pd.Timedelta(days=7)

MEASUREMENT_PLAN = {
    "randomization_unit": "user_id",
    "allocation": {"control": 0.5, "treatment": 0.5},
    "primary_metric": "confirmed_7d_itt",
    "primary_denominator": "eligible_assigned_users",
    "outcome_anchor": "assignment_at_utc",
    "exposure_event": "experiment_exposed",
    "outcome_event": "booking_confirmed",
    "guardrail_event": "app_crash_reported",
    "timezone": "UTC",
    "window_boundary": "[anchor, anchor + duration)",
    "cutoff_at_utc": str(CUTOFF_UTC),
}

assert sum(MEASUREMENT_PLAN["allocation"].values()) == 1.0
assert EXPOSURE_WINDOW < OUTCOME_WINDOW
assert CUTOFF_UTC >= ASSIGNMENT_UTC + OUTCOME_WINDOW

print(pd.Series(MEASUREMENT_PLAN).to_string())
~~~

**Tại sao phải lưu cấu hình từ trước?** Nếu nhóm kỹ thuật thay thời gian 7 ngày thành 14 ngày sau khi thấy p-value, metric đã đổi đối tượng đo. Trong quy trình thật, plan nên được version hóa, duyệt và giữ lịch sử sửa đổi.

### Ô 2 — Tạo 10.000 khách được phân nhóm theo kịch bản

~~~python
# Các con số được DỰNG SẴN để đối soát; đây không phải
# một thuật toán randomization production.
specs = [
    ("control", 5000, 4500, 500, 50, 60),
    ("treatment", 5000, 4350, 540, 70, 85),
]
# variant, assigned_n, exposed_n, converted_exposed_n,
# converted_unexposed_n, crashed_n

chunks = []
for (
    variant, n_assigned, n_exposed,
    n_converted_exposed, n_converted_unexposed,
    n_crashed,
) in specs:
    pos = np.arange(1, n_assigned + 1)
    exposed = pos <= n_exposed
    converted = (
        (pos <= n_converted_exposed)
        | (
            (pos > n_exposed)
            & (pos <= n_exposed + n_converted_unexposed)
        )
    )
    crashed = pos <= n_crashed

    chunk = pd.DataFrame({
        "user_id": [
            f"{variant[0].upper()}{j:05d}" for j in pos
        ],
        "variant": variant,
        "eligible": True,
        "assigned_at_utc": ASSIGNMENT_UTC,
        "exposed_truth": exposed,
        "converted_truth": converted,
        "crashed_truth": crashed,
    })
    chunks.append(chunk)

cohort = pd.concat(chunks, ignore_index=True)

assert len(cohort) == 10_000
assert cohort["user_id"].is_unique
assert cohort["eligible"].all()
assert cohort["variant"].isin(VARIANTS).all()
assert cohort.groupby("variant").size().to_dict() == {
    "control": 5000,
    "treatment": 5000,
}
assert cohort.groupby("variant")["exposed_truth"].sum().to_dict() == {
    "control": 4500,
    "treatment": 4350,
}
assert cohort.groupby("variant")["converted_truth"].sum().to_dict() == {
    "control": 550,
    "treatment": 610,
}
assert cohort.groupby("variant")["crashed_truth"].sum().to_dict() == {
    "control": 60,
    "treatment": 85,
}
print(cohort.head().to_string(index=False))
~~~

Hai cột `exposed_truth` và `converted_truth` ở đây là **nguồn tạo log giả định** để học đối soát. Khi phân tích một thí nghiệm thật, analyst **không có quyền nhìn ground truth** này: phải suy ra exposure từ event log và outcome từ nguồn booking, rồi xử lý data quality.

### Ô 3 — Tạo event log với event-time và ingestion-time

~~~python
EVENT_SCHEMA_VERSION = 1

def make_event(user_id, variant, event_name, event_at, booking_id=None):
    return {
        "event_id": f"{event_name}:{user_id}",
        "event_name": event_name,
        "experiment_id": EXPERIMENT_ID,
        "unit_id": user_id,
        "variant": variant,
        "event_at_utc": event_at,
        "received_at_utc": event_at + pd.Timedelta(minutes=5),
        "booking_id": booking_id,
        "schema_version": EVENT_SCHEMA_VERSION,
    }

records = []
for row in cohort.itertuples(index=False):
    assignment_at = row.assigned_at_utc

    records.append(make_event(
        row.user_id, row.variant,
        "experiment_assigned", assignment_at,
    ))
    if row.exposed_truth:
        records.append(make_event(
            row.user_id, row.variant, "experiment_exposed",
            assignment_at + pd.Timedelta(minutes=20),
        ))
    if row.converted_truth:
        records.append(make_event(
            row.user_id, row.variant, "booking_confirmed",
            assignment_at + pd.Timedelta(days=2),
            booking_id=f"B-{row.user_id}",
        ))
    if row.crashed_truth:
        records.append(make_event(
            row.user_id, row.variant, "app_crash_reported",
            assignment_at + pd.Timedelta(days=1),
        ))

events = pd.DataFrame.from_records(records)

assert len(events) == 20_155
assert events["event_id"].is_unique
assert events["schema_version"].eq(1).all()
assert events["experiment_id"].eq(EXPERIMENT_ID).all()
assert events["event_at_utc"].notna().all()
assert events["received_at_utc"].notna().all()

expected_counts = {
    "experiment_assigned": 10_000,
    "experiment_exposed": 8_850,
    "booking_confirmed": 1_160,
    "app_crash_reported": 145,
}
assert events["event_name"].value_counts().to_dict() == expected_counts

print(events["event_name"].value_counts())
~~~

Trong ví dụ, các event có cùng `unit_id`/`variant`, nhưng **outcome nên đến từ nguồn booking độc lập**, không tin một biến thể do client tự gắn trên booking event. Khi join, variant chuẩn phải được lấy từ **assignment registry**.

### Ô 4 — Mô phỏng retry trùng event và deduplicate

~~~python
retry_rows = events.loc[
    events["event_name"].eq("experiment_exposed")
].head(3).copy()

# Retry giữ nguyên event_id/event_at nhưng đến pipeline muộn hơn.
retry_rows["received_at_utc"] += pd.Timedelta(minutes=3)

raw_events = pd.concat(
    [events, retry_rows],
    ignore_index=True,
)

assert len(raw_events) == 20_158
assert raw_events["event_id"].duplicated().sum() == 3

canonical_events = (
    raw_events
    .sort_values(["received_at_utc", "event_id"])
    .drop_duplicates("event_id", keep="first")
    .reset_index(drop=True)
)

assert len(canonical_events) == 20_155
assert canonical_events["event_id"].is_unique
assert (
    canonical_events["event_name"].value_counts().to_dict()
    == expected_counts
)

print(
    "Raw events:", len(raw_events),
    "| retry duplicates:",
    raw_events["event_id"].duplicated().sum(),
    "| canonical:", len(canonical_events),
)
~~~

**Lưu ý:** loại retry có cùng `event_id` là bước đầu, không đủ để loại **hai event_id khác nhau của cùng booking_id** hoặc sự kiện có payload mâu thuẫn. Trường hợp event_id trùng nhưng variant/timestamp khác nhau cần **quarantine và điều tra nguồn**, không tùy tiện lấy bản “có kết quả tốt hơn”.

### Ô 5 — Kiểm tra contract và tính nhất quán của variant

~~~python
expected_event_names = set(expected_counts)

assert set(canonical_events["event_name"]) == expected_event_names
assert canonical_events["experiment_id"].eq(EXPERIMENT_ID).all()
assert canonical_events["unit_id"].notna().all()
assert canonical_events["variant"].isin(VARIANTS).all()
assert canonical_events["schema_version"].eq(1).all()

# Không khách nào có nhiều variant trong log giả định.
assert (
    canonical_events.groupby("unit_id")["variant"]
    .nunique().eq(1).all()
)

latency_minutes = (
    canonical_events["received_at_utc"]
    - canonical_events["event_at_utc"]
).dt.total_seconds() / 60

assert latency_minutes.ge(0).all()
assert np.isclose(latency_minutes.max(), 5.0)

bookings = canonical_events.loc[
    canonical_events["event_name"].eq("booking_confirmed")
]
assert bookings["booking_id"].notna().all()
assert bookings["booking_id"].is_unique

print("Contract checks: PASS")
~~~

**Ở dữ liệu production**, có thể phải kiểm tra thêm mọi `booking_id` ở trạng thái confirmed từ **nguồn authoritative** và bản ghi trạng thái thay đổi sau đó. Nếu một booking bị hoàn/hủy, business phải định nghĩa rõ outcome sử dụng **confirmed tại thời điểm nào** và có tính lại về sau không.

### Ô 6 — Dựng assignment registry và first exposure một hàng/khách

~~~python
assignment = (
    canonical_events.loc[
        canonical_events["event_name"].eq("experiment_assigned"),
        ["unit_id", "variant", "event_at_utc"],
    ]
    .rename(columns={"event_at_utc": "assigned_at_utc"})
    .copy()
)

first_exposure = (
    canonical_events.loc[
        canonical_events["event_name"].eq("experiment_exposed"),
        ["unit_id", "event_at_utc"],
    ]
    .sort_values(["unit_id", "event_at_utc"])
    .drop_duplicates("unit_id", keep="first")
    .rename(columns={"event_at_utc": "exposure_at_utc"})
)

assert assignment["unit_id"].is_unique
assert first_exposure["unit_id"].is_unique
assert len(assignment) == 10_000
assert len(first_exposure) == 8_850

analytics = assignment.merge(
    first_exposure,
    on="unit_id",
    how="left",
    validate="one_to_one",
)

assert len(analytics) == len(assignment)
assert analytics["variant"].notna().all()
assert analytics["assigned_at_utc"].notna().all()

print(analytics.head().to_string(index=False))
~~~

**Tập người được gán nhóm** giữ nguyên 10.000 hàng sau LEFT JOIN; nếu dùng INNER JOIN exposure, 1.150 người không thấy màn hình sẽ bị xóa khỏi mẫu số ITT. Đây là một lỗi instrumentation–analysis rất phổ biến.

### Ô 7 — Gắn outcome và guardrail bằng khóa khách

~~~python
def first_event_time(frame, event_name, output_col):
    return (
        frame.loc[
            frame["event_name"].eq(event_name),
            ["unit_id", "event_at_utc"],
        ]
        .sort_values(["unit_id", "event_at_utc"])
        .drop_duplicates("unit_id", keep="first")
        .rename(columns={"event_at_utc": output_col})
    )

first_booking = first_event_time(
    canonical_events, "booking_confirmed", "booking_at_utc"
)
first_crash = first_event_time(
    canonical_events, "app_crash_reported", "crash_at_utc"
)

analytics = analytics.merge(
    first_booking, on="unit_id",
    how="left", validate="one_to_one",
).merge(
    first_crash, on="unit_id",
    how="left", validate="one_to_one",
)

assert len(analytics) == 10_000
assert analytics["unit_id"].is_unique
assert analytics["variant"].notna().all()
assert analytics["booking_at_utc"].notna().sum() == 1_160
assert analytics["crash_at_utc"].notna().sum() == 145
~~~

Ở ví dụ chỉ có **một booking event trên mỗi khách**. Trong hệ thống thật, với metric “ít nhất một booking confirmed” có thể chọn first valid booking của mỗi khách, nhưng nếu metric là **doanh thu** thì cần xử lý từng booking hợp lệ, hoàn/hủy và đơn vị tiền tệ, không sử dụng `first_booking` thay cho tổng giá trị.

### Ô 8 — Áp dụng cửa sổ 24 giờ và 7 ngày, kiểm tra maturity

~~~python
analytics["exposed_24h"] = (
    analytics["exposure_at_utc"].ge(
        analytics["assigned_at_utc"]
    )
    & analytics["exposure_at_utc"].lt(
        analytics["assigned_at_utc"] + EXPOSURE_WINDOW
    )
)

analytics["mature_7d"] = (
    analytics["assigned_at_utc"] + OUTCOME_WINDOW
).le(CUTOFF_UTC)

analytics["confirmed_7d"] = (
    analytics["booking_at_utc"].ge(
        analytics["assigned_at_utc"]
    )
    & analytics["booking_at_utc"].lt(
        analytics["assigned_at_utc"] + OUTCOME_WINDOW
    )
)

analytics["crashed_7d"] = (
    analytics["crash_at_utc"].ge(
        analytics["assigned_at_utc"]
    )
    & analytics["crash_at_utc"].lt(
        analytics["assigned_at_utc"] + OUTCOME_WINDOW
    )
)

assert analytics["mature_7d"].all()
assert analytics["exposed_24h"].sum() == 8_850
assert analytics["confirmed_7d"].sum() == 1_160
assert analytics["crashed_7d"].sum() == 145

# Trong bộ dữ liệu học, mọi converted exposed xảy ra sau exposure.
both = analytics.loc[
    analytics["exposed_24h"] & analytics["confirmed_7d"]
]
assert both["booking_at_utc"].ge(
    both["exposure_at_utc"]
).all()

print(analytics[[
    "variant", "exposed_24h", "confirmed_7d",
    "crashed_7d", "mature_7d",
]].mean(numeric_only=True))
~~~

Với dữ liệu thực, cờ `mature_7d` cần được dùng để **ngăn đọc KPI chính quá sớm**. Chưa đủ bảy ngày quan sát không đồng nghĩa chưa converted sau bảy ngày. Nếu biến động ingestion khiến mất booking trong giai đoạn cuối, còn phải kết hợp watermark/cutoff nguồn.

### Ô 9 — KPI ITT chính và đối soát tử số/mẫu số

~~~python
itt = (
    analytics.groupby("variant")
    .agg(
        n_assigned=("unit_id", "nunique"),
        n_exposed=("exposed_24h", "sum"),
        n_confirmed=("confirmed_7d", "sum"),
        n_crashed=("crashed_7d", "sum"),
    )
    .reindex(VARIANTS)
)

itt["exposure_coverage"] = (
    itt["n_exposed"] / itt["n_assigned"]
)
itt["conversion_itt"] = (
    itt["n_confirmed"] / itt["n_assigned"]
)
itt["crash_rate_itt"] = (
    itt["n_crashed"] / itt["n_assigned"]
)

np.testing.assert_array_equal(
    itt["n_assigned"].to_numpy(), [5000, 5000]
)
np.testing.assert_array_equal(
    itt["n_exposed"].to_numpy(), [4500, 4350]
)
np.testing.assert_array_equal(
    itt["n_confirmed"].to_numpy(), [550, 610]
)
np.testing.assert_array_equal(
    itt["n_crashed"].to_numpy(), [60, 85]
)
np.testing.assert_allclose(
    itt["conversion_itt"].to_numpy(),
    [0.11, 0.122],
)
np.testing.assert_allclose(
    itt["exposure_coverage"].to_numpy(),
    [0.90, 0.87],
)

print(itt.round(4).to_string())
~~~

Đây là bảng KPI phục vụ primary ITT: **mẫu số là 5.000 assigned của mỗi nhánh**, không thay đổi theo tỷ lệ exposure hay số booking.

### Ô 10 — Phân tích exposed subset chỉ làm diagnostic

~~~python
exposed_only = (
    analytics.loc[analytics["exposed_24h"]]
    .groupby("variant")
    .agg(
        n_exposed=("unit_id", "nunique"),
        n_confirmed_exposed=("confirmed_7d", "sum"),
    )
    .reindex(VARIANTS)
)

exposed_only["conditional_conversion"] = (
    exposed_only["n_confirmed_exposed"]
    / exposed_only["n_exposed"]
)

np.testing.assert_array_equal(
    exposed_only["n_confirmed_exposed"],
    [500, 540],
)

exposed_gap_pp = 100 * (
    exposed_only.loc["treatment", "conditional_conversion"]
    - exposed_only.loc["control", "conditional_conversion"]
)

itt_gap_pp = 100 * (
    itt.loc["treatment", "conversion_itt"]
    - itt.loc["control", "conversion_itt"]
)

assert np.isclose(itt_gap_pp, 1.2)
assert 1.2 < exposed_gap_pp < 1.4

print(exposed_only.round(4).to_string())
print("ITT treatment - control:", round(itt_gap_pp, 3), "pp")
print(
    "Exposed subset difference (diagnostic only):",
    round(exposed_gap_pp, 3), "pp",
)
~~~

Subset exposed có thể chịu **selection sau randomization**. Dù chênh mẫu xấp xỉ +1,30 pp, **không được trình nó như một ước lượng ATE/ATT nhân quả của “người thực sự nhìn thấy màn hình”** nếu thiếu thiết kế/giả định bổ sung.

### Ô 11 — Sample Ratio Mismatch trên đúng assignment cohort

~~~python
from scipy.stats import chisquare

assigned_counts = itt["n_assigned"].to_numpy(dtype=float)
total_assigned = assigned_counts.sum()

expected_counts_srm = (
    total_assigned * np.array([0.5, 0.5])
)

srm_result = chisquare(
    f_obs=assigned_counts,
    f_exp=expected_counts_srm,
)

assert np.isclose(srm_result.statistic, 0.0)
assert np.isclose(srm_result.pvalue, 1.0)

exposure_gap_pp = 100 * (
    itt.loc["treatment", "exposure_coverage"]
    - itt.loc["control", "exposure_coverage"]
)

assert np.isclose(exposure_gap_pp, -3.0)

print("Assignment SRM p-value:", srm_result.pvalue)
print(
    "Exposure coverage difference:",
    exposure_gap_pp, "pp",
)
~~~

Trong tình huống sản phẩm thật, SRM đáng chú ý sẽ kích hoạt **điều tra kỹ thuật trước khi diễn giải outcome**. Ngay cả khi SRM không đáng chú ý, không có nghĩa thí nghiệm tự động hợp lệ: phải xem **stable bucketing, eligibility, event loss, variant conflict và cân bằng các tín hiệu trước phân nhóm**.

### Ô 12 — Dẫn nhập khoảng tin cậy cho ITT và kiểm tra guardrail

~~~python
p_c = float(itt.loc["control", "conversion_itt"])
p_t = float(itt.loc["treatment", "conversion_itt"])
n_c = int(itt.loc["control", "n_assigned"])
n_t = int(itt.loc["treatment", "n_assigned"])

delta_itt = p_t - p_c

# Wald normal approximation cho hai nhóm Bernoulli độc lập,
# minh họa một phép so sánh đã định trước.
se_delta = np.sqrt(
    p_c * (1 - p_c) / n_c
    + p_t * (1 - p_t) / n_t
)
lower_95 = delta_itt - 1.96 * se_delta
upper_95 = delta_itt + 1.96 * se_delta

crash_gap_pp = 100 * (
    itt.loc["treatment", "crash_rate_itt"]
    - itt.loc["control", "crash_rate_itt"]
)

assert np.isclose(delta_itt, 0.012)
assert 0.0063 < se_delta < 0.0065
assert lower_95 < 0 < upper_95
assert np.isclose(crash_gap_pp, 0.5)

print(f"ITT conversion lift: {100 * delta_itt:+.2f} pp")
print(
    "Approx. 95% CI (pp):",
    f"[{100 * lower_95:+.2f}, {100 * upper_95:+.2f}]",
)
print(f"Crash rate difference: {crash_gap_pp:+.2f} pp")
~~~

**Kết quả kiểm tra gần đúng:** chênh conversion **+1,20 pp** với CI Wald 95% xấp xỉ **[−0,06; +2,46] pp**; crash tăng **+0,50 pp** ở treatment. Đây là ví dụ **một phép phân tích cố định** dưới giả định khách độc lập và outcome Bernoulli phù hợp, không áp dụng tự động khi xem p-value hàng ngày, có cluster, selection hoặc nhiều phép kiểm định không điều chỉnh.

**Không nên triển khai chỉ vì +1,20 pp dương.** CI còn chứa 0, và guardrail crash tăng cần được đánh giá độ bất định, mức nghiêm trọng và ngưỡng an toàn đã xác định trước. Bài này không tính một quyết định triển khai chính thức.

### Ô 13 — Cửa sổ chưa đủ thời gian và log đến muộn

~~~python
late_assignment = pd.Timestamp("2026-11-09T09:00:00Z")
late_booking_event = late_assignment + pd.Timedelta(days=2)

# Khi chốt 10/11, người này chưa đủ 7 ngày theo dõi.
late_mature = (
    late_assignment + OUTCOME_WINDOW <= CUTOFF_UTC
)
assert not late_mature

# Booking hợp lệ theo event-time có thể đến sau cutoff.
# Không được tự biến người này thành "không converted 7 ngày".
late_event_is_in_window = (
    late_assignment <= late_booking_event
    < late_assignment + OUTCOME_WINDOW
)
assert late_event_is_in_window

# Ví dụ event trong cửa sổ nhưng được ingestion sau cutoff.
event_in_window = ASSIGNMENT_UTC + pd.Timedelta(days=6)
received_after_cutoff = CUTOFF_UTC + pd.Timedelta(hours=3)

assert ASSIGNMENT_UTC <= event_in_window
assert event_in_window < ASSIGNMENT_UTC + OUTCOME_WINDOW
assert received_after_cutoff > CUTOFF_UTC

print("Late entrant is 7-day mature:", late_mature)
print("Event in outcome window:", late_event_is_in_window)
print(
    "Received after analytical cutoff:",
    received_after_cutoff > CUTOFF_UTC,
)
~~~

Sự kiện có event-time hợp lệ nhưng arrival sau cutoff cần **cơ chế watermark/reprocessing được version hóa**, không được tự thêm hoặc bỏ chỉ ở nhánh có kết quả bất lợi. Người chưa mature phải được phân loại **chưa đủ quan sát**, không ép outcome 0 trong primary report.

### Ô 14 — Kiểm tra event mâu thuẫn và bàn giao dữ liệu

~~~python
# Không ghi các bản ghi lỗi vào bảng chuẩn.
# Mô phỏng một event assignment mới cho user cũ nhưng sai variant.
conflicting = canonical_events.loc[
    canonical_events["event_name"].eq("experiment_assigned")
].head(1).copy()

conflicting["event_id"] = "conflicting_assignment_demo"
conflicting["variant"] = "treatment"

# Dòng đầu giả định là control (theo thứ tự user_id).
original_user = conflicting["unit_id"].iloc[0]
assert original_user.startswith("C")
assert conflicting["variant"].iloc[0] == "treatment"

probe = pd.concat(
    [canonical_events, conflicting],
    ignore_index=True,
)

conflicts_per_user = (
    probe.groupby("unit_id")["variant"].nunique()
)
assert (conflicts_per_user > 1).sum() == 1

# Bản ghi xung đột chỉ dùng để chứng minh quy tắc quarantine;
# analytics chuẩn phía trên vẫn dựa vào canonical_events.
print("Users requiring variant-conflict review:",
      int((conflicts_per_user > 1).sum()))
~~~

**Nguyên tắc:** khi cùng một khách có assignment control và treatment trong một experiment/version, **không chọn ngẫu nhiên một dòng rồi tiếp tục phân tích như không có chuyện gì**. Cần điều tra bucketing, assignment version, account linking, SDK cache và tính đúng của event. Phương án quarantine/loại trừ phải được chốt, báo tỷ lệ loại và đánh giá tác động tới estimand.

### Ô 15 — Tạo bảng KPI bàn giao có metric contract

~~~python
report = pd.DataFrame([{
    "experiment_id": EXPERIMENT_ID,
    "randomization_unit": "user",
    "denominator_rule": "eligible assigned users",
    "primary_metric": "any_confirmed_booking_within_7d_of_assignment",
    "assignment_control": n_c,
    "assignment_treatment": n_t,
    "exposure_control": int(itt.loc["control", "n_exposed"]),
    "exposure_treatment": int(itt.loc["treatment", "n_exposed"]),
    "conversion_control": int(itt.loc["control", "n_confirmed"]),
    "conversion_treatment": int(itt.loc["treatment", "n_confirmed"]),
    "conversion_lift_itt_pp": 100 * delta_itt,
    "conversion_ci_lower_95_pp": 100 * lower_95,
    "conversion_ci_upper_95_pp": 100 * upper_95,
    "exposure_coverage_gap_pp": exposure_gap_pp,
    "crash_rate_gap_pp": crash_gap_pp,
    "srm_assignment_p": float(srm_result.pvalue),
    "maturity_cutoff_utc": str(CUTOFF_UTC),
    "causal_effect_as_exposed_proven": False,
}])

assert report.shape == (1, 18)
assert report.loc[0, "assignment_control"] == 5_000
assert report.loc[0, "assignment_treatment"] == 5_000
assert report.loc[0, "conversion_treatment"] == 610
assert np.isclose(
    report.loc[0, "conversion_lift_itt_pp"], 1.2
)
assert not report.loc[
    0, "causal_effect_as_exposed_proven"
]

print(report.round(4).to_string(index=False))
~~~

Đây mới là **bảng đo lường rút gọn**, chưa phải toàn bộ báo cáo khoa học A/B. Báo cáo thật còn phải có nguồn dữ liệu, phiên bản experiment, assignment randomization validation, phiên bản event contract, tracking QA, kế hoạch multiple testing, kiểm tra dữ liệu thiếu, sự phụ thuộc và lịch phân tích/dừng.

## 11. Những kiểm thử instrumentation bắt buộc trước launch

Một **dry run** hoặc A/A test có thể giúp phát hiện nhiều lỗi logging trước khi có tác động sản phẩm thật.

### 11.1. Kiểm tra assignment

- Cùng `user_id/experiment_id/salt` phải ổn định variant qua nhiều session và thiết bị hợp lệ theo chính sách danh tính.
- Không một user được hai variant trong cùng phiên bản thí nghiệm.
- Người không đủ điều kiện không vào registry hoặc phải được đánh dấu rõ.
- Assignment event cần phát **đúng một sự kiện logic** và retry idempotent.
- 50:50 được đối soát theo toàn cục và các phân khúc hạ tầng quan trọng.
- Bảng assignment không được điều kiện hóa trên exposure hay conversion.

### 11.2. Kiểm tra exposure

- Control và treatment đều ghi exposure ở **cùng điểm cơ hội hiển thị**.
- Event phải phản ánh trải nghiệm **thực sự rendered/visible** theo rule, không chỉ API trả về variant.
- Không ghi exposure trước assignment; không ghi exposure của user không thuộc test.
- Retry không tạo nhiều event logic; nhiều render hợp lệ vẫn quy về **first exposure per user** cho cờ exposure chính.
- Kiểm tra tỷ lệ exposure theo variant, thiết bị, app version, surface, ngày, nguồn.
- Nếu treatment làm UI crash trước khi exposure, **mất exposure là một kết quả quan trọng**, không được lọc bỏ người đó khỏi ITT.

### 11.3. Kiểm tra booking/outcome

- Booking confirmed lấy từ nguồn có trạng thái chuẩn, khóa booking và cách xử lý hủy/hoàn đã chốt.
- Một user có nhiều booking được gộp thành **cờ có ít nhất một** nếu KPI là conversion theo khách.
- Xác minh booking sau assignment và trong 7 ngày; kiểm tra boundary tại mốc đúng 7 ngày.
- Kiểm tra event đến muộn, timezone, timestamp client sai và phiên bản tracking.
- Dùng outcome từ mọi luồng booking hợp lệ, **không chỉ luồng được thử nghiệm**, nếu estimand ITT yêu cầu.
- Đối soát tổng booking/khách converted với dashboard authoritative trên cùng cửa sổ và định nghĩa.

### 11.4. Kiểm tra guardrail

- Crash cần định nghĩa nguồn, user attribution và thời gian tương ứng.
- Chốt trước ngưỡng dừng an toàn theo crash, payment failure, latency, refund hay churn.
- Không đánh giá guardrail chỉ trên người **đã click** nếu cần bảo vệ mọi người đã được phân nhóm.
- Với event không gửi được do ứng dụng crash, phải suy xét **missing not at random**: telemetry crash phụ thuộc chính lỗi muốn đo.

### 11.5. Kiểm tra phân tích

- Ước lượng chính trên **assigned population**.
- First exposure chỉ phục vụ diagnostic theo rule đã ghi.
- Các conversion diễn ra trước exposure cần xử lý bằng estimand và logic cụ thể, không tự động bị gán là do exposure.
- Không mở dashboard rồi chọn phiên bản metric có p-value đẹp.
- Cố định kế hoạch thời điểm đọc kết quả, cách dừng thí nghiệm và xử lý nhiều metric.

## 12. Quy trình xử lý các lỗi quan sát được

| Hiện tượng | Giả thuyết nguyên nhân | Hành động kiểm tra |
| --- | --- | --- |
| Assignment 50:50 nhưng exposure 90%/87% | Render error, SDK, trigger hoặc treatment ảnh hưởng điều kiện thấy UI | Đối soát delivery, logs, event loss theo app version và điểm trigger |
| SRM nghiêm trọng ở assignment | Hash, eligibility, rollout, assignment event missing | Dừng diễn giải outcome, audit registry và kỹ thuật |
| Một user hai variant | Stable bucketing lỗi, account merge, experiment version trộn | Quarantine và điều tra deterministic assignment |
| Exposure có timestamp trước assignment | Clock drift, backend race, join sai, event bị phát sớm | So server timestamps, source, order, không sửa âm thầm |
| Event exposure nhiều hơn user nhiều lần | Render lặp/retry hoặc log per pageview | Dedupe event ID, xác định first logical exposure |
| Confirmed booking giảm đột ngột ở một nhánh | Tracking lệch, outcome logic sai, biến thể xấu thật | Đối soát nguồn booking và guardrail |
| Khách vừa được gán hôm qua bị đếm conversion=0 trong 7 ngày | Chưa mature | Hoãn đọc outcome hoặc dùng phương pháp censoring |
| Booking event nằm trong window nhưng ingestion sau cutoff | Log đến muộn | Watermark, reprocess version hóa, không chọn lọc |
| Control không có exposure event | Chỉ treatment được instrument | Instrument đối xứng, chưa dùng exposure comparison |
| Crash tăng nhưng crash logs thiếu trên app lỗi | Missingness phụ thuộc chính sự cố | Nguồn crash độc lập, đối chiếu telemetry/hạ tầng |

Nếu phát hiện lỗi tracking, phải phân biệt **sửa pipeline rồi tái tính có audit trail** với **thay metric/loại quan sát sau khi xem kết quả**. Lần đầu là xử lý chất lượng dữ liệu có thể chính đáng; lần sau có thể tạo bias nếu không có quy tắc được công bố.

## 13. Cách đọc kết quả mà không phóng đại bằng chứng

### 13.1. Bảng dữ liệu cuối kỳ trong ví dụ

| KPI | Control | Treatment | Chênh T − C |
| --- | ---: | ---: | ---: |
| Assigned users | 5.000 | 5.000 | 0 khách |
| Exposure coverage 24h | 90,00% | 87,00% | **−3,00 pp** |
| ITT confirmed conversion 7d | 11,00% | 12,20% | **+1,20 pp** |
| Converted/Exposed, cùng outcome window | 11,11% | 12,41% | **≈+1,30 pp**; **chỉ diagnostic** |
| Crash rate ITT 7d | 1,20% | 1,70% | **+0,50 pp** |

Hai tín hiệu cần đặt cạnh nhau: conversion ITT **tăng 1,20 pp** trong dữ liệu giả định, nhưng exposure **giảm 3 pp** và crash **tăng 0,50 pp**. Trước khi đưa ra quyết định, cần kiểm tra nguyên nhân, độ bất định, mức độ nghiêm trọng và các guardrail định trước.

### 13.2. CI của conversion không quyết định toàn bộ câu chuyện

Trong ví dụ, CI Wald 95% gần đúng cho chênh lệch conversion ITT là khoảng **[−0,06; +2,46] pp** dưới các giả định đã nêu. Khoảng bao gồm 0 nên không nên khẳng định chắc chắn có cải thiện dương theo quy tắc kiểm định hai phía cố định tương ứng.

Tuy nhiên, **“CI bao gồm 0” không chứng minh không có tác động**. Và kể cả khi CI loại 0, cũng phải cân nhắc **lợi ích kinh tế, crash, chính sách an toàn và khả năng suy rộng**. Mức tăng +1,20 pp là **ước lượng điểm**, không phải cam kết rằng rollout toàn hệ thống sẽ tăng chính xác mức ấy.

### 13.3. Cách viết báo cáo cho người kinh doanh

> Trong dữ liệu **giả định** gồm **10.000 khách đủ điều kiện được phân nhóm 50:50**, tỷ lệ có booking confirmed trong 7 ngày từ assignment là **11,00%** ở control và **12,20%** ở treatment, chênh ITT **+1,20 điểm phần trăm** (CI Wald 95% gần đúng **−0,06 đến +2,46 pp** dưới giả định hai nhóm khách độc lập). Tỷ lệ exposure hợp lệ trong 24 giờ là **90,00%** và **87,00%**, chênh **−3,00 pp**; tỷ lệ khách có crash là **1,20%** và **1,70%**. Không nên thay mẫu số bằng **chỉ khách đã exposure**, vì đó là lựa chọn sau randomization. Trước quyết định triển khai cần xác minh sự chênh exposure, độ đầy đủ event, guardrail crash, thời gian outcome đã mature và chính sách phân tích đã định trước.

Câu này có đủ: cohort, mốc đo, chênh, bất định, exposure, guardrail và giới hạn. Nó **không khẳng định kết quả thực** hay đề xuất rollout khi chưa có dữ liệu đáng tin.

## 14. Mở rộng thiết kế cho trường hợp production

### 14.1. Triggered experiment và causal estimand khác

Đôi khi randomization xảy ra **ngay khi khách đi tới điểm trigger**, thay vì phân nhóm trước toàn hành trình. Nếu trigger được xác định **trước khi nhận treatment** và không bị treatment ảnh hưởng, nhóm được randomize tại trigger có thể là **population đích hợp lệ** cho một thí nghiệm riêng.

Nhưng nếu đã randomize từ đầu và chỉ phân tích những người **sau đó đi tới trigger** — trong khi variant có thể thay đổi xác suất đi tới đó — thì việc lọc subset triggered có thể phá randomization.

Do đó, cần làm rõ:

- **Randomize at trigger:** điều kiện trigger là eligibility trước assignment; có thể so toàn bộ người được randomize tại trigger.
- **Randomize before trigger rồi filter:** trigger có thể là biến post-assignment; phân tích chỉ trên người triggered cần giả định/thiết kế phù hợp, không tự là ITT.
- **Exposure** vẫn có thể khác assignment tại trigger nếu delivery/render thất bại.

### 14.2. Cross-device và identity resolution

Một người có thể dùng Web rồi Mobile. Nếu randomize theo `user_id` nhưng cả hai thiết bị khác ID hoặc ID thay đổi khi login, người đó có thể nhận hai variant.

Kế hoạch cần chỉ rõ:

- randomization key là account, anonymous device hay household;
- khi nào hợp nhất anonymous và logged-in IDs;
- precedence của assignment có trước;
- xử lý người có nhiều thiết bị;
- quyền riêng tư và data minimization.

Không tự nối danh tính bằng trường định danh nhạy cảm không được phép. Dùng pseudonymous IDs, kiểm soát truy cập và thời gian lưu phù hợp với chính sách áp dụng.

### 14.3. Nhiều outcome trên cùng khách

Một khách có thể có **nhiều booking** và nhiều crash. Nếu outcome là **cờ converted**, chỉ cần một booking trong cửa sổ. Nếu outcome là **count booking**, phải giữ/đếm tất cả booking hợp lệ sau khi chống trùng. Nếu đo **doanh thu**, cần chuẩn hóa tiền tệ, giá trị hoàn/hủy và khi ghi nhận.

Đừng dùng một bảng event mà không chốt **grain và phép aggregation** rồi chạy `groupby("variant").mean()` trên các hàng event; kết quả có thể là **trung bình event** thay vì khách.

### 14.4. Nhiều lần xem kết quả và thử nghiệm chồng lấp

Một A/B test có thể theo dõi dashboard liên tục để phát hiện lỗi kỹ thuật và guardrail, nhưng việc **nhìn p-value mỗi giờ rồi dừng ngay khi nhỏ hơn 0,05** không tự giữ mức sai lầm loại I như thiết kế fixed-horizon.

Cần phân biệt:

- **Giám sát chất lượng và an toàn:** thường được làm liên tục theo quy tắc đã định.
- **Phân tích hiệu quả chính:** fixed-horizon hoặc sequential method đã chọn.
- **Multiple metrics/segments:** có kế hoạch điều chỉnh, hierarchy/gatekeeping hoặc cách diễn giải khám phá rõ ràng.
- **Experiment overlap:** một người thuộc nhiều thí nghiệm có thể chịu interaction; cần chính sách xung đột và kiểm tra.

### 14.5. Khi assignment hoặc exposure không còn là 1 user = 1 đơn vị

Nếu sản phẩm randomize theo **store, district, host hoặc team**, đơn vị ngẫu nhiên hóa không phải khách. Trong phân tích cần dùng đúng cấp độc lập/cụm cho SE; một triệu event từ vài store không tạo ra một triệu đơn vị ngẫu nhiên độc lập.

Điểm exposure lúc đó cũng có thể xảy ra ở **user trong cluster**, nhưng denominator cho tác động chính sách phải khớp estimand cluster/user-weighted đã định, không tùy tiện đổi unit giữa thiết kế và phân tích.

## 15. Bài tập tự thực hành

**Bài 1 — Phân biệt mốc.** Một khách được gán treatment lúc 09:00 nhưng chưa vào màn hình xác nhận; 20 phút sau UI mới render. Khi nào có assignment, khi nào có exposure? Nếu khách không quay lại, có nên loại khỏi ITT không?

**Bài 2 — ITT.** Với mỗi nhóm có 5.000 assigned, control có 550 khách confirmed, treatment có 610. Tính hai tỷ lệ và chênh theo pp; tính relative lift so với control.

**Bài 3 — Exposure coverage.** Control có 4.500/5.000 exposed, treatment có 4.350/5.000. Tính coverage và gap. Tại sao không được tự gọi chênh này là SRM của assignment?

**Bài 4 — Exposed subset.** Trong số exposed, có 500/4.500 khách control và 540/4.350 treatment confirmed. Tính tỷ lệ mỗi nhóm và chênh pp. So với ITT chênh bao nhiêu? Tại sao không tự gọi đó là causal effect among exposed?

**Bài 5 — Không exposure nhưng vẫn outcome.** Có 50 khách control và 70 khách treatment không exposure nhưng confirmed qua luồng khác. Nếu loại những người này và chỉ so exposed, ta đã đổi mẫu số và estimand ra sao?

**Bài 6 — Sự kiện retry.** Pipeline nhận 20.158 dòng, gồm 3 retry cùng `event_id` và nội dung event gốc. Cần làm gì để còn 20.155 event logic? Nếu hai event khác id nhưng trùng `booking_id`, có được tự đếm cả hai không?

**Bài 7 — Timestamp.** Assignment lúc 01/11 09:00 UTC, booking lúc 08/11 09:00 UTC. Với cửa sổ \([assignment, assignment+7\text{ ngày})\), booking có được tính không? Nếu booking lúc 07/11 nhưng log nhận 11/11, điều gì cần kiểm tra?

**Bài 8 — Maturity.** Khách được gán ngày 09/11, cutoff ngày 10/11. Có thể ghi outcome 7 ngày của người này là 0 không? Đề xuất một cách ghi trạng thái hợp lệ.

**Bài 9 — SRM.** Với assignment 5.000/5.000 và allocation 50:50, giá trị chi-square SRM cơ bản là bao nhiêu? Có được từ đó kết luận hash, event log và identity resolution chắc chắn đúng không?

**Bài 10 — Guardrail.** Có 60/5.000 khách control crash, 85/5.000 treatment crash. Tính tỷ lệ và chênh. Nếu chỉ primary conversion tăng, có được bỏ qua crash không?

**Bài 11 — Event contract.** Liệt kê ít nhất bảy trường cho exposure event để kiểm tra tính đúng đích, timestamp, idempotency và version; phân biệt `event_at` với `received_at`.

**Bài 12 — Trigger.** Phân biệt randomize **tại điểm trigger đã đủ điều kiện** với randomize từ trước rồi lọc các khách triggered sau đó. Vì sao cách thứ hai có thể gây chọn mẫu?

**Bài 13 — Nhiều booking.** Một khách có ba booking confirmed trong 7 ngày. Primary metric của bài nên đếm 1 hay 3? Nếu KPI chuyển sang tổng booking, cần thay đổi cách aggregation như thế nào?

**Bài 14 — Một trang measurement plan.** Viết bảng ngắn gồm experiment_id, unit, eligibility, assignment, exposure, primary, guardrail, cửa sổ, cutoff, dedupe và quy tắc SRM. Chỉ ra ai phê duyệt event contract và khi nào test được quyền bắt đầu.

**Bài 15 — Viết báo cáo.** Từ số liệu minh họa, viết 5–7 câu phân biệt assignment vs exposure, ITT +1,20 pp, exposure gap −3 pp, crash gap +0,50 pp, CI 95% gần đúng và ít nhất hai nguồn sai lệch cần kiểm tra trước rollout.

### Đáp án tự đối chiếu

1. **Bài 1:** Assignment lúc 09:00; exposure khi UI hiển thị theo contract lúc 09:20. Khách không exposure **vẫn được giữ** trong cohort ITT assigned đủ điều kiện.
2. **Bài 2:** Control \(550/5000=11{,}00\%\); treatment \(610/5000=12{,}20\%\); chênh **+1,20 pp**; relative lift \((12{,}2-11)/11\approx\boxed{+10{,}91\%}\).
3. **Bài 3:** Control **90,00%**, treatment **87,00%**, gap **−3,00 pp**. SRM đúng phải kiểm tra **assignment cohort**, trong khi exposure là một biến được xác định sau randomization và có thể bị variant ảnh hưởng.
4. **Bài 4:** Control exposed \(\approx11{,}11\%\), treatment exposed \(\approx12{,}41\%\), chênh khoảng **+1,30 pp**; lớn hơn ITT khoảng **0,10 pp**. Conditioning on exposure có thể gây **selection bias hậu phân bổ**.
5. **Bài 5:** ITT giữ **5.000 khách/nhánh**, còn exposed-only giữ **4.500/4.350**. Loại người không exposure làm thay đổi population đích; kể cả họ không nhìn UI vẫn có thể có outcome từ luồng khác.
6. **Bài 6:** Dedupe theo `event_id` và chính sách idempotent, còn **20.155 event logic**. Nếu khác `event_id` nhưng cùng `booking_id` cần xác minh duplicate logic/booking state, không đếm tất cả như booking độc lập.
7. **Bài 7:** Booking đúng vào **mốc +7 ngày** nằm **ngoài** cửa sổ phải mở. Booking lúc 07/11 nằm trong event-time window, nhưng log nhận 11/11 phải xét **ingestion cutoff, lateness và reprocess policy**.
8. **Bài 8:** **Không.** Chưa đủ 7 ngày theo dõi; gắn `mature_7d=False` hoặc chờ đủ thời gian, không quy outcome=0 một cách âm thầm.
9. **Bài 9:** Chi-square **0**, p-value **1** trong phép kiểm tra 50:50 cơ bản. Không chứng minh thuật toán/ID/telemetry đúng; vẫn cần QA nhiều lớp.
10. **Bài 10:** Crash control **1,20%**, treatment **1,70%**, chênh **+0,50 pp**. Không bỏ qua guardrail; cần đánh giá mức nghiêm trọng, bất định và ngưỡng an toàn.
11. **Bài 11:** Có thể dùng `event_id, event_name, experiment_id, unit_id, variant, event_at_utc, received_at_utc, schema_version, source, surface_id`. Event-time là lúc hành vi xảy ra; received-time là lúc pipeline nhận log.
12. **Bài 12:** Randomize **tại trigger** nghĩa trigger là eligibility trước randomization. Randomize trước rồi lọc triggered có thể điều kiện hóa trên hành vi do treatment ảnh hưởng, gây sai lệch chọn mẫu.
13. **Bài 13:** Primary metric **có ít nhất một booking confirmed** đếm **1 khách converted**; KPI số booking đếm **3 booking hợp lệ** sau dedupe và đúng window.
14. **Bài 14:** Mẫu tối thiểu: “experiment_id=checkout_confirmation_ui_v1; user-level 50:50; eligibility được chốt pre-assignment; exposure=UI visible; primary=any confirmed booking/assigned user trong 7 ngày; crash guardrail/assigned user; first exposure 24h; UTC, cutoff 10/11; dedupe event_id + booking_id; SRM assignment.” Product, engineering và analytics cần xác nhận contract trước rollout, cùng chủ sở hữu an toàn/guardrail theo tổ chức.
15. **Bài 15:** Ví dụ: “Trong thí nghiệm minh họa, 10.000 người được chia 50:50 theo assignment. Chỉ 90% control và 87% treatment có exposure trong 24 giờ, nên cần kiểm tra delivery và tracking. ITT conversion 7 ngày là 11,0% và 12,2%, chênh +1,20 pp (CI Wald 95% gần đúng −0,06 đến +2,46 pp). Crash tăng từ 1,2% lên 1,7%, chênh +0,50 pp. Không thay phân tích ITT bằng exposed-only vì đó là phân nhóm hậu randomization. Trước rollout cần audit event thiếu/trùng, thời gian theo dõi, randomization và guardrail.” Không dùng dữ liệu giả định làm kết luận sản phẩm thực.

## 16. Checklist trước launch và trước chốt báo cáo

### 16.1. Trước khi bật thí nghiệm

- [ ] Có câu hỏi kinh doanh, hypothesis, primary metric và guardrail được chốt trước.
- [ ] Đơn vị randomization, allocation ratio, eligibility và exclusion rules rõ ràng.
- [ ] Assignment ổn định theo user/version/salt, có registry authoritative.
- [ ] Control/treatment có điểm exposure tương ứng, quy tắc “visible/rendered” có thể kiểm chứng.
- [ ] Event contract có `event_id, event_at, received_at, unit_id, variant, experiment_id, schema_version` và nguồn chuẩn.
- [ ] Outcome booking và crash định nghĩa cùng cửa sổ, cùng denominator ITT.
- [ ] Có chính sách dedupe retry, booking_id, account merge và variant conflict.
- [ ] UTC/timezone, window boundary, cutoff, lateness và maturity đã chốt.
- [ ] Tracking QA/A/A, dry run, thử retry, thử crash, thử app background và client clock drift.
- [ ] Có guardrail/kill switch, người sở hữu ngưỡng an toàn và lịch giám sát.
- [ ] Kế hoạch cỡ mẫu, sequential/fixed horizon và multiple comparisons rõ ràng.

### 16.2. Trong rollout

- [ ] Kiểm tra SRM **trên assigned cohort**, không dùng exposed-only thay thế.
- [ ] Kiểm tra exposure coverage và thời điểm exposure theo variant, app version, platform và ngày.
- [ ] Kiểm tra logging loss, event duplicates, timestamp inversion và user nhiều variant.
- [ ] Theo dõi crash/latency/payment guardrails, sử dụng quy tắc can thiệp an toàn đã công bố.
- [ ] Không dùng p-value chưa đủ window và không dừng sớm vì primary metric vừa chuyển dương.
- [ ] Audit mọi thay đổi feature flag, contract, booking state, SDK và eligibility rule.
- [ ] Nếu phát hiện lỗi ảnh hưởng estimand, ghi sự cố và quy tắc tái phân tích trước khi tiếp tục.

### 16.3. Trước khi đọc kết quả cuối

- [ ] Đã khóa dữ liệu, nguồn, cutoff và version.
- [ ] Khách thuộc cohort đã đủ maturity theo cửa sổ outcome, hoặc có phương pháp censoring phù hợp.
- [ ] Assignment registry đối soát với event log và phân nhóm ổn định.
- [ ] Event trùng, mất, đến muộn được xử lý theo quy tắc có audit trail.
- [ ] Bảng phân tích có **một hàng trên mỗi đơn vị randomization**, không mất người không exposure.
- [ ] Tử số, mẫu số của primary/guardrail/diagnostic được đối soát.
- [ ] SRM và độ bao phủ exposure được ghi thành **hai kiểm tra khác nhau**.
- [ ] Dùng kết quả ITT làm primary theo plan; exposed-only ghi nhãn diagnostic nếu có.
- [ ] Khoảng tin cậy, sai số, cách dừng, số lần nhìn dữ liệu và nhiều metric được xử lý đúng.
- [ ] Bảng kết luận nêu cả lợi ích, guardrail và hạn chế, không biến chênh điểm thành lời hứa nhân quả vượt dữ liệu.

## Ghi nhớ

- **Assignment là được phân nhóm; exposure là thực sự tiếp xúc; outcome là kết quả cần đo.** Ba mốc có thể khác nhau về thời gian và số người.
- **Mẫu số ITT lấy từ eligible assigned users**, không từ người đã xem UI, click hoặc đã booking.
- **Exposure phải được định nghĩa bằng một sự kiện thực sự đo được**, có điểm trigger tương ứng cho control và treatment; server response không tự bảo đảm UI visible.
- **Dedupe event ID khác chọn first exposure/user** và khác chống đếm trùng booking ID; mỗi bước có mục đích riêng.
- **Chênh exposure coverage không tự là SRM**: SRM kiểm tra phân bổ trên assignment, còn coverage kiểm tra delivery/trigger/telemetry sau phân bổ.
- **Một outcome 7 ngày chỉ hoàn chỉnh khi khách đủ 7 ngày theo dõi** và log được đối soát theo cutoff/lateness thống nhất.
- **Một khách không exposure vẫn có thể converted** qua hành trình khác; lọc họ khỏi ITT đổi estimand và có thể gây selection bias.
- **Primary tăng không có nghĩa rollout an toàn** nếu crash/guardrail xấu đi hoặc kết quả chưa đủ chính xác.
- **Kế hoạch tracking phải được chốt trước launch**: unit, metric, denominator, event schema, thời gian, QA, phương pháp phân tích và trách nhiệm.

Tư duy **“chốt câu hỏi và estimand → định nghĩa eligibility/assignment → đo exposure đúng điểm kích hoạt → gắn outcome đúng cửa sổ → chống trùng và kiểm tra mẫu số → đối soát ITT, SRM và guardrail → trình bày bất định và giới hạn”** giúp người làm DATA_ANALYTICS chuyển một A/B test từ các event rời rạc thành bằng chứng có thể kiểm chứng, thay vì đưa ra quyết định chỉ từ một tỷ lệ trông có vẻ hấp dẫn.
