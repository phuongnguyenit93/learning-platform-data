# Xác định các bước funnel và điều kiện đủ để tham gia

Khi nhìn thấy một báo cáo “chỉ 29% người dùng chuyển đổi”, câu hỏi đầu tiên không phải “nên đổi màu nút nào?”, mà là **“29% của ai, bắt đầu từ đâu, đi qua những bước nào, trong bao lâu, và hệ thống có quan sát được đầy đủ không?”**. Hai dashboard có thể cùng dùng sự kiện `valid_contact_confirmed` nhưng cho kết quả khác nhau nếu một dashboard đếm **mọi người đủ điều kiện**, còn dashboard kia chỉ giữ **người đã xem kết quả tìm kiếm**. Cả hai tỷ lệ có thể đúng về số học nhưng đang trả lời **hai câu hỏi kinh doanh khác nhau**.

Trong chương **Funnel và chuyển đổi** của **DATA_ANALYTICS**, chúng ta học cách biến một câu hỏi kinh doanh thành một **định nghĩa funnel có thể kiểm toán**: đơn vị phân tích, điều kiện đủ để vào cohort, thời điểm bắt đầu, chuỗi sự kiện, thứ tự, thời hạn và cách diễn giải mẫu số. Sau đó, người học có thể dùng **Python hoặc R** để khám phá hành trình, tính chuyển đổi có căn cứ và đưa ra khuyến nghị đúng giới hạn dữ liệu.

Bài sử dụng một **nền tảng cho thuê giả định** với số liệu hoàn toàn tổng hợp. Các sự kiện, tên bảng, tỷ lệ và câu chuyện kinh doanh chỉ phục vụ học tập, **không phản ánh dữ liệu nội bộ hoặc kết quả sản phẩm có thật**.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Giải thích funnel đo **tập đơn vị tiến dần qua các điều kiện**, không chỉ đếm event thô.
2. Tách **eligibility** (điều kiện được tham gia), **entry** (điểm bắt đầu), **stage completion** (đã hoàn thành bước), **outcome** và **exclusion**.
3. Chọn đúng **user, journey, session, account hoặc order** làm đơn vị và tránh trộn grain.
4. Định nghĩa **`t0`**, khoảng quan sát, tiêu chuẩn đủ dữ liệu và điều kiện dừng.
5. Đặt tên và kiểm tra **các bước được instrument**, ý nghĩa event, thứ tự, phiên bản và khả năng đi đường khác.
6. Phân biệt funnel **strict ordered**, **any-order/loose**, **path-based** và **cohort-based**, đồng thời chọn thiết kế đúng câu hỏi.
7. Tính **tỷ lệ chuyển bước**, **tỷ lệ tích lũy**, **drop-off theo số lượng và tỷ lệ**, với mẫu số rõ.
8. Giải thích tại sao thay entry từ “đủ điều kiện” sang “đã chạm bước 1” làm tỷ lệ khác đi.
9. Xử lý **lặp event, quay lại bước cũ, skip, đổi thiết bị, thiếu tracking, right censoring và dữ liệu đến muộn**.
10. Phân nhóm theo đặc điểm **đo trước entry** và nhận diện nguy cơ chọn lọc/Simpson's paradox khi đọc funnel theo nhóm.
11. Dựng funnel giả định tự chứa bằng **pandas**, **base R** và **PostgreSQL**, đối soát số liệu thay vì chỉ vẽ đồ thị.
12. Viết bản **funnel specification** và báo cáo kinh doanh phân biệt quan sát, giả định, độ bất định và gợi ý kiểm tra tiếp theo.

## 2. Từ câu hỏi kinh doanh tới estimand

Tình huống: người tìm thuê trên một nền tảng có thể tìm tin, mở trang chi tiết, mở biểu mẫu liên hệ, nhấn gửi và được máy chủ xác nhận một yêu cầu hợp lệ.

Đội sản phẩm hỏi:

> **“Trong những người tìm thuê đủ điều kiện bắt đầu một hành trình liên hệ, bao nhiêu người gửi được ít nhất một yêu cầu liên hệ hợp lệ trong bảy ngày, và bước nào có nhiều người không tiếp tục nhất?”**

Định nghĩa khái quát:

\[
\text{Conversion rate}_{7d}
=\frac{\#\{\text{đơn vị đủ điều kiện đạt outcome trong 7 ngày}\}}
{\#\{\text{đơn vị đủ điều kiện tại }t_0\}}.
\]

Công thức này chưa đủ để chạy SQL. Cần biết:

- **“Đơn vị”** là một người duy nhất, một phiên hay một hành trình?
- **“Đủ điều kiện”** được xác minh bằng gì và trước hay sau khi người đó thao tác?
- **`t0`** được đặt ở lúc nào?
- **“Đạt outcome”** là click nút gửi hay server xác nhận liên hệ hợp lệ?
- **Bảy ngày** tính theo múi giờ, cửa sổ đóng/mở ra sao?
- Các bước giữa có **bắt buộc** hay có thể bị bỏ qua/đi đường khác?
- Có cần quan sát liên tục toàn kỳ hay một số event có thể thiếu do instrument?

**Funnel specification** chính là bản trả lời có tính kỹ thuật và kinh doanh cho những câu hỏi đó. Một funnel chưa có specification thường dễ bị thay đổi mẫu số sau khi nhìn thấy kết quả.

### 2.1. Chọn đúng câu hỏi trước khi chọn biểu đồ

| Câu hỏi | Metric phù hợp | Mẫu số |
| --- | --- | --- |
| Trong mọi người đủ điều kiện, bao nhiêu người liên hệ thành công? | **End-to-end conversion** | Người đủ điều kiện tại `t0` |
| Trong người đã mở chi tiết tin, bao nhiêu người mở form? | **Conditional stage conversion** | Người đã đạt bước chi tiết theo quy tắc funnel |
| Trong người đã mở form, bao nhiêu người nhấn gửi? | **Open→submit conversion** | Người đã đạt form-open hợp lệ |
| Trong người nhấn gửi, bao nhiêu người được server xác nhận? | **Submit→server-success** | Người có submit theo đường đi đã chốt |
| Bao nhiêu hành trình đi theo một đường nhất định? | **Path-based funnel rate** | Cohort của đường đi được định nghĩa |
| Thay đổi UX có làm tăng conversion không? | **Hiệu ứng thử nghiệm nhân quả** | Các nhóm ngẫu nhiên được định nghĩa trước, không chỉ người tự chọn đến bước sau |

Không có một mẫu số “đúng cho tất cả” nếu mục tiêu khác nhau. Vấn đề là **đặt tên đúng, chốt trước, ghi rõ trên báo cáo và không đánh tráo kết quả**.

## 3. Ba lớp đối tượng: ứng viên, cohort đủ điều kiện và người tiến qua bước

Một funnel đáng tin có ba tập cần phân biệt:

1. **Candidate population:** những bản ghi có khả năng mở đầu hành trình, chưa qua eligibility.
2. **Eligible cohort:** các đơn vị đáp ứng tiêu chí **tại thời điểm `t0`**, tạo **mẫu số gốc `N_0`**.
3. **Stage completers:** tập con của eligible cohort đạt bước 1, bước 2,... theo quy tắc thứ tự/cửa sổ.

Ký hiệu:

\[
E=\{\text{đơn vị đủ điều kiện tại }t_0\},\qquad N_0=|E|.
\]

Với funnel **bắt buộc theo thứ tự**:

\[
E=F_0 \supseteq F_1 \supseteq F_2 \supseteq \cdots \supseteq F_k,
\]

trong đó `F_j` gồm các **đơn vị đã hoàn thành tuần tự mọi bước từ 1 đến j** trong thời hạn. Mỗi đơn vị chỉ được đếm **một lần ở mỗi bước**, cho dù phát event nhiều lần.

Nếu báo cáo không thỏa tính lồng nhau `|F_0|\ge|F_1|\ge\cdots\ge|F_k|` trong một funnel strict, cần điều tra **mẫu số, join, event trùng, thứ tự, loại đường đi và tính đầy đủ**; không tự ép số giảm bằng cách xóa người mà chưa hiểu nguyên nhân.

### 3.1. Eligibility không phải “đã làm bước 1”

Nếu eligibility được định nghĩa là “có `search_results_seen`”, thì người **không nhìn thấy kết quả tìm kiếm** sẽ bị xóa khỏi mẫu số. Điều đó có thể hợp lý cho câu hỏi **“sau khi thấy kết quả, bao nhiêu người liên hệ?”**, nhưng không đo đầy đủ bài toán **“mọi người đủ điều kiện có chuyển đổi được không?”**.

Định nghĩa eligibility theo hành động hậu can thiệp cũng nguy hiểm trong thử nghiệm A/B: nếu giao diện mới tác động tới khả năng thấy bước 1, lọc “chỉ người có bước 1” làm phá cân bằng ngẫu nhiên. Khi cần hiệu ứng **intention-to-treat (ITT)**, giữ người theo assignment và tiêu chí trước can thiệp, không âm thầm loại người không chạm bước sau.

## 4. Xác định điều kiện đủ để tham gia funnel

Một điều kiện đủ tốt cần **rõ ràng, đo được, kiểm tra được, có thời điểm hiệu lực và không phụ thuộc outcome muốn giải thích**.

Đối với ví dụ nền tảng cho thuê:

| Tiêu chí | Quy tắc cụ thể | Biết được khi nào? |
| --- | --- | --- |
| **Đối tượng** | Người tìm thuê có `user_id` hợp lệ theo chính sách dữ liệu | Trước hoặc tại `t0` |
| **Thị trường** | Hành trình trong thị trường sản phẩm đang hỗ trợ | Tại `t0` |
| **Không phải bot/test** | Quy tắc loại traffic tự động đã đăng ký trước | Trước/tại `t0`, không dùng outcome để đoán |
| **Lần tham gia** | **Lần đầu** đủ điều kiện trong kỳ nghiên cứu, một `t0` mỗi `user_id` | Khi lập cohort |
| **Quyền đo lường** | Có nguồn sự kiện cần thiết được phép dùng; trạng thái tracking phải được báo riêng | Theo quy định hợp lệ |
| **Mốc phân tích** | Bắt đầu cửa sổ bảy ngày ngay tại `t0` | Tại enrollment |
| **Outcome** | Ít nhất một `valid_contact_confirmed` trên server trong cửa sổ | **Sau `t0`**, không dùng để định eligibility |

**Không đặt điều kiện “phải nhấn nút gửi”, “phải đăng nhập sau khi thấy UI mới” hoặc “đạt ít nhất một contact” để quyết định ai được vào mẫu gốc**, vì đó là các hành động/outcome xảy ra sau entry; chúng tạo **selection bias** và làm tỷ lệ conversion cao giả.

### 4.1. Một ví dụ về lọc candidate

Giả sử có **1.120 bản ghi ứng viên** ở tầng tiếp nhận, được xử lý theo các quy tắc **không chồng lấn và xác định trước**:

| Bước kiểm tra | Bản ghi bị loại | Còn lại |
| --- | ---: | ---: |
| Candidate requests ban đầu | — | **1.120** |
| Loại 40 bản ghi lặp của cùng người, giữ lần hợp lệ đầu tiên | **40** | **1.080** |
| Loại 50 hồ sơ bot/test đã được nhận diện theo tiêu chí tiền định | **50** | **1.030** |
| Loại 30 người ở thị trường chưa hỗ trợ | **30** | **1.000** |
| **Eligible unique users** | **120** loại tổng cộng | **1.000** |

Các con số này là **phần kiểm tra cohort của cùng ví dụ**, không phải một thử nghiệm độc lập. Sau lọc ta có đúng **1.000 người đủ điều kiện**, chia thành **600 new** và **400 returning** dựa trên hành vi **trước `t0`**.

Nếu tiêu chí bot/test dùng thông tin mới xuất hiện **sau khi một người chuyển đổi**, eligibility không còn là tiền định và có thể gây sai lệch. Trên dữ liệu thực phải kiểm toán **thứ tự lọc, các điều kiện chồng lấn và reason code**; không chỉ báo tổng 120 bị loại.

### 4.2. Eligibility có cần loại người không đồng ý analytics?

Không được coi **thiếu consent** là giấy phép thu thập thêm hoặc suy hành vi cá nhân. Tùy cơ sở pháp lý và định nghĩa cohort, có thể tồn tại một **nguồn vận hành cần thiết được phép dùng** để thống kê tổng số đủ điều kiện trong khi các bước client bị thiếu. Khi đó nên **giữ trạng thái không quan sát được riêng**, không tự gán “không thao tác”.

Nếu **không có cơ sở xử lý hợp pháp** để đưa một tập người vào phân tích, không đưa tập ấy vào cohort; phải ghi rõ **phạm vi mà kết quả đại diện**, thay vì gọi đó là “mọi người dùng”.

## 5. Chọn đơn vị: user, session, journey, account hay listing?

Funnel là phép đếm **đơn vị**, không tự là phép đếm số event. Các đơn vị có ý nghĩa khác nhau:

| Unit | Câu hỏi phù hợp | Lỗi thường gặp |
| --- | --- | --- |
| **`user_id`** | Có bao nhiêu **người** chuyển đổi ít nhất một lần sau khi đủ điều kiện? | Một người gửi 5 contact bị đếm 5 conversions |
| **`session_id`** | Bao nhiêu phiên truy cập đi từ bước 1 đến bước cuối? | Người mở lại ngày hôm sau thành session mới nên strict funnel bị đứt |
| **`journey_id`** | Bao nhiêu **hành trình** được khởi tạo hoàn tất mục tiêu? | Một người có nhiều hành trình, không được diễn giải là unique users |
| **`account_id`** | Bao nhiêu tài khoản tổ chức đạt activation? | Nhiều thành viên làm cùng bước, thiếu quy tắc gộp account |
| **`listing_id`** | Bao nhiêu tin đăng được tạo, duyệt và xuất bản? | User-level event bị nhân bởi nhiều tin của cùng người |
| **`order_id`/`request_id`** | Bao nhiêu yêu cầu đi qua xác nhận và thanh toán? | Một đơn hàng có nhiều lần retry và status changes |

Trong **bài này chọn `user_id` duy nhất** trong cohort `E`. Mỗi người có một `t0` là **lần đầu đủ điều kiện**. Không đếm nhiều phiên/lần nhấp thành nhiều người; một người đạt một bước nhiều lần chỉ xuất hiện **một lần trong `F_j`**.

### 5.1. Hành trình nhiều lần trong kỳ

Giả sử người U10 bắt đầu vào ngày 1, mở form ngày 2, đóng tab, quay lại ngày 4 và gửi thành công. Với **user-level 7-day funnel** của bài, người đó **đạt outcome** nếu mọi bước hợp lệ nằm trong cửa sổ và đúng thứ tự. Với **session-level funnel**, họ có thể được đếm là hai session và **không hoàn tất trong cùng một session**.

**Cả hai không tự sai**, nhưng chúng đo hai estimand khác nhau. Khi đổi từ user sang session, phải đổi **tên metric, mẫu số, SQL và cách diễn giải**.

### 5.2. Khóa kỹ thuật không được đánh tráo thành danh tính chắc chắn

`anonymous_id`, cookie, device ID hoặc `session_id` có thể đổi hoặc bị dùng chung. Ghép danh tính xuyên thiết bị chỉ khi có căn cứ hợp lệ và độ tin cậy đã được kiểm tra; không tự dùng fingerprint để vượt qua lựa chọn quyền riêng tư. Nếu không nối được, ghi **không liên kết được** và nêu giới hạn đo user-level.

## 6. Chốt thời điểm `t0` và cửa sổ chuyển đổi

Trong ví dụ, để dễ đối soát, toàn bộ **1.000 người** có `t0` giả định là **00:00 UTC ngày 01/07/2026**. Cửa sổ:

\[
[t_0,\ t_0+7\ \text{ngày})
=[\text{2026-07-01 00:00 UTC},\ \text{2026-07-08 00:00 UTC}).
\]

Một event đúng lúc `t_0` **được tính** nếu đáp ứng quy tắc entry/stage. Một event đúng lúc **00:00 UTC ngày 08/07/2026** nằm ngoài cửa sổ vì vế phải **mở**. Phân tích giả định dữ liệu đã hoàn tất và kiểm tra tới ngày **10/07/2026**; không còn trạng thái pending cho bộ 1.000 người.

Trong một cohort thực, mỗi người thường có `t0` khác nhau. **Không** dùng một ngày calendar chung làm đầu cửa sổ cho mọi người nếu họ tham gia ở thời điểm khác; cần tạo cửa sổ **theo từng đơn vị**, giữ cùng quy tắc và múi giờ.

### 6.1. Hai cách neo thời gian dẫn tới hai mẫu số

- **Cohort từ thời điểm đủ điều kiện:** `t0` là server xác nhận người dùng đủ điều kiện; mọi người trong cohort có tối đa 7 ngày để chuyển đổi. Đây là định nghĩa chính.
- **Cohort từ một stage:** `t0^\prime` là lúc người dùng **lần đầu thấy kết quả tìm kiếm**; chỉ người thực sự chạm stage này mới có một cửa sổ mới. Nó trả lời câu hỏi **của tập đã chạm stage**, không được thay cho funnel toàn bộ từ `t0`.

Nếu thay `t0` từ eligibility sang lần mở form, người dùng phải ở lại đủ lâu để mở form mới được vào mẫu; đó có thể là một **dạng chọn lọc theo hành vi hậu entry**, gây khó so sánh với funnel ban đầu.

### 6.2. Cửa sổ đủ ngày và sự kiện đến muộn

Một người vào cohort hôm qua chưa có contact **không có nghĩa họ thất bại trong bảy ngày**. Họ là **`PENDING`**. Một event xảy ra hôm nay nhưng tới kho dữ liệu hai ngày sau cần dùng **event time** để xét cửa sổ và **ingestion time/data_as_of** để biết tính đầy đủ.

Nếu không có đủ bảy ngày và watermark dữ liệu, không tự gán `converted=0`. Có thể dùng cohort **đã trưởng thành** (*matured cohort*) hoặc thiết kế phân tích survival khi câu hỏi thật sự cần dữ liệu có kiểm duyệt; khi lọc matured cohort phải giữ rõ đích suy luận và không xóa người vì hành vi sau entry.

## 7. Xây funnel theo bước có ý nghĩa sản phẩm

Với luồng liên hệ **giả định duy nhất** trong bài:

| Cấp | Event hoặc điều kiện | Nguồn | Điều kiện đạt |
| --- | --- | --- | --- |
| **S0** | `eligible_at_t0` | Server/cohort | Đủ điều kiện tại entry, tạo mẫu số gốc |
| **S1** | `search_results_seen` | Client | Kết quả tìm kiếm được hiển thị hợp lệ sau `t0` |
| **S2** | `listing_detail_viewed` | Client | Người dùng mở chi tiết ít nhất một tin **sau S1** |
| **S3** | `contact_form_opened` | Client | Mở biểu mẫu liên hệ **sau S2** |
| **S4** | `contact_submit_clicked` | Client | Nhấn gửi **sau S3** |
| **S5** | `valid_contact_confirmed` | **Server** | Yêu cầu liên hệ hợp lệ được server xác nhận **sau S4** |

Quy tắc của funnel chính là **ordered, user-level, first feasible path**: với mỗi user, chọn sự kiện S1 hợp lệ đầu tiên trong cửa sổ, rồi chọn S2 hợp lệ đầu tiên **sau thời điểm S1 đã chọn**, tiếp tục tới S5. Nếu một event có trước stage trước đó, event ấy **không tự thỏa bước tiếp theo**.

~~~mermaid
flowchart LR
    S0["S0: đủ điều kiện, N=1000"] --> S1["S1: thấy kết quả, 920"]
    S1 --> S2["S2: xem tin, 760"]
    S2 --> S3["S3: mở form, 500"]
    S3 --> S4["S4: nhấn gửi, 340"]
    S4 --> S5["S5: server xác nhận, 290"]
~~~

**S0 là điều kiện nhập funnel, không phải một click. S5 là outcome được server xác minh, không phải chỉ click gửi.**

### 7.1. Vì sao chọn event “nhìn thấy” khác “được gửi đến client”?

`search_results_seen` phải có event contract nói rõ **khi nào được coi là “seen”**: UI thực sự render/hiển thị theo định nghĩa, hay chỉ API trả về danh sách? Hai sự kiện này có thể chênh vì tải chậm, tab nền hoặc phần tử ngoài vùng nhìn. Nếu đo không rõ, funnel có thể suy “drop-off trước khi thấy kết quả” sai vì event được định nghĩa lệch.

### 7.2. Vì sao outcome không nên chỉ là “submit_clicked”?

Người dùng nhấn gửi nhưng server trả lỗi, contact bị từ chối hoặc request trùng thì **chưa chắc có liên hệ hợp lệ**. Vì vậy S4 đo **ý định/thao tác gửi**, còn S5 đo **kết quả nghiệp vụ hợp lệ**. Khoảng S4→S5 có thể giúp điều tra lỗi xác thực, chống spam, mạng, backend hoặc lỗi UI, nhưng không tự chỉ ra nguyên nhân.

### 7.3. Nếu có deep link hoặc đường thay thế?

Funnel S1→S2→S3→S4→S5 chỉ hợp lý nếu sản phẩm **đã định nghĩa đây là tuyến hành vi cần đo**. Một người có thể mở tin từ bookmark và gửi contact thành công **không qua S1**. Trong hệ thống thật, ta phải:

- **Mô hình hóa nhánh** (ví dụ “search flow” và “deep-link flow”) thay vì ép mọi người đi S1.
- Hoặc dùng **loose outcome funnel** chỉ hỏi “đủ điều kiện rồi có contact thành công trong 7 ngày không?” không yêu cầu mọi stage.
- Báo **unmatched-success** nếu server có S5 nhưng không tìm thấy chuỗi client trước đó; điều tra đo lường/đường khác, không tự chèn event giả.

Bộ dữ liệu số học ở mục sau **giả định** tất cả contact thành công trong cohort đều đi qua tuyến S1–S5 có thể quan sát, nên đếm strict path được. Đây là một đặc điểm **của ví dụ học tập**, không phải quy tắc chung cho mọi ứng dụng.

## 8. Bộ dữ liệu 1.000 người: phân khúc trước entry

Quy tắc phân khúc được tính **trước `t0`**:

- **`new`:** 600 người **không có liên hệ hợp lệ** trong giai đoạn baseline đã định trước `t0`.
- **`returning`:** 400 người **có ít nhất một liên hệ hợp lệ** trong **cùng giai đoạn baseline** trước `t0`.

Tất cả các event của ví dụ được coi là **đầy đủ, xác minh được và tuân thứ tự** cho 1.000 người. Một hàng biểu thị **số người đạt tuần tự từ S0 tới stage đó**, không phải số raw event:

| Phân khúc | S0 đủ điều kiện | S1 thấy kết quả | S2 xem tin | S3 mở form | S4 nhấn gửi | S5 server thành công |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **new** | **600** | 540 | 420 | 240 | 150 | 120 |
| **returning** | **400** | 380 | 340 | 260 | 190 | 170 |
| **Tổng** | **1.000** | **920** | **760** | **500** | **340** | **290** |

Đối soát:

\[
600+400=1000;\quad540+380=920;\quad420+340=760;
\]
\[
240+260=500;\quad150+190=340;\quad120+170=290.
\]

Tính lồng nhau giữ trong từng phân khúc:

\[
600\ge540\ge420\ge240\ge150\ge120,
\]
\[
400\ge380\ge340\ge260\ge190\ge170.
\]

Đây là một ví dụ **cohort đầy đủ về tracking**. Trong một tình huống khác có log thiếu, không được coi tất cả “không có event” là drop-off; cần trạng thái `UNKNOWN` tách riêng, giống nguyên tắc thiết kế nguồn dữ liệu.

### 8.1. Vì sao nên có hàng “new/returning”?

Hàng tổng **29%** có thể che khác biệt lớn giữa người mới và người quay lại. Nhưng sự khác biệt theo phân khúc là **mô tả**, không phải bằng chứng việc “là người quay lại” gây thành công; người dùng quay lại có thể có nhu cầu, hiểu sản phẩm và cơ hội chọn tin khác.

## 9. Tính tỷ lệ chuyển bước: mẫu số là bước trước

Với `N_j=|F_j|`, tỷ lệ tiến từ bước `j-1` sang `j`:

\[
\boxed{
c_j=\frac{N_j}{N_{j-1}},\quad j=1,\ldots,5.
}
\]

Từ bảng:

| Transition | Số từ bước trước | Số đạt bước sau | Tỷ lệ chuyển bước `c_j` | Drop-off count |
| --- | ---: | ---: | ---: | ---: |
| S0→S1 | 1.000 | 920 | **92,00%** | **80** |
| S1→S2 | 920 | 760 | **82,61%** | **160** |
| S2→S3 | 760 | 500 | **65,79%** | **260** |
| S3→S4 | 500 | 340 | **68,00%** | **160** |
| S4→S5 | 340 | 290 | **85,29%** | **50** |

Chi tiết:

\[
c_3=\frac{500}{760}\approx0{,}6579=65{,}79\%.
\]

Tỷ lệ **không tiến** ở transition S2→S3:

\[
d_3=1-c_3
=\frac{760-500}{760}
=\frac{260}{760}
\approx\boxed{34{,}21\%}.
\]

Trong ví dụ, **S2→S3 mất 260 người**, lớn nhất về **số tuyệt đối** giữa năm transition; đồng thời là transition có tỷ lệ tiến thấp nhất **65,79%**. Tuy nhiên, điều đó chỉ làm nó thành **ứng viên ưu tiên chẩn đoán**, không tự chứng minh form khó dùng hoặc cải thiện bước ấy sẽ tăng conversion.

### 9.1. Không so count drop-off mà bỏ denominator

S1→S2 mất **160 người trên 920**, drop-off **17,39%**; S3→S4 cũng mất **160 người**, nhưng trên **500**, drop-off là **32,00%**. **Cùng 160 người không có nghĩa cùng tỷ lệ rơi bỏ** hoặc cùng cơ hội cải thiện. Cần báo **cả số lượng và tỷ lệ điều kiện**.

### 9.2. Drop-off thuộc phạm vi nào?

`N_{j-1}-N_j` là số người **chưa đạt bước j theo định nghĩa strict và cửa sổ 7 ngày**, không nhất thiết là những người vĩnh viễn rời sản phẩm. Một người có thể quay lại **ngày thứ 8**, hoặc chuyển đường đi khác. Vì vậy nên ghi “**không hoàn tất transition trong cửa sổ**” thay vì “không còn quan tâm”.

## 10. Tỷ lệ tích lũy và chuyển đổi đầu–cuối

Tỷ lệ tích lũy tới stage `j` tính trên mẫu gốc `N_0`:

\[
\boxed{
C_j=\frac{N_j}{N_0}.
}
\]

| Bước | Số người đạt | Tỷ lệ tích lũy trên 1.000 người đủ điều kiện |
| --- | ---: | ---: |
| S0 eligible | 1.000 | **100,0%** |
| S1 results | 920 | **92,0%** |
| S2 detail | 760 | **76,0%** |
| S3 form | 500 | **50,0%** |
| S4 submit | 340 | **34,0%** |
| S5 success | 290 | **29,0%** |

Do funnel lồng nhau:

\[
\frac{N_5}{N_0}
=\frac{N_1}{N_0}
\times\frac{N_2}{N_1}
\times\frac{N_3}{N_2}
\times\frac{N_4}{N_3}
\times\frac{N_5}{N_4}
=\boxed{0{,}29}.
\]

**Điều kiện:** các `N_j` cùng **một cohort, một đơn vị, một cửa sổ, một quy tắc thứ tự**. Nếu một dashboard tính S1 theo session, S2 theo user, S3 theo số click và S5 theo đơn hàng thì **không thể nhân các tỷ lệ như một funnel**.

### 10.1. Thực hành đọc tỷ lệ đúng

“S3=50%” nghĩa là **500/1.000 người đủ điều kiện đã đi tuần tự tới mở form**. Nó **không** có nghĩa tỷ lệ S2→S3 là 50%; chuyển từ S2 sang S3 là **500/760≈65,79%**. Trong báo cáo nên dùng hai nhãn khác nhau:

- **Stage completion from entry:** `C_j=N_j/N_0`.
- **Step conversion:** `c_j=N_j/N_{j-1}`.

## 11. Định nghĩa lại điểm vào làm tỷ lệ thay đổi thế nào?

Giữ đúng **290 người** đạt server-confirmed contact trong bộ ví dụ, nhưng đổi mẫu số:

| Tên phép đo | Phép tính | Kết quả | Câu hỏi trả lời |
| --- | --- | ---: | --- |
| **End-to-end từ eligibility** | `290/1.000` | **29,00%** | Trong mọi người đủ điều kiện, ai hoàn tất? |
| **Từ người thấy kết quả S1** | `290/920` | **≈31,52%** | Trong người đã tới S1, ai hoàn tất toàn chuỗi sau đó? |
| **Từ người xem tin S2** | `290/760` | **≈38,16%** | Trong người đã tới S2, ai hoàn tất? |
| **Từ người mở form S3** | `290/500` | **58,00%** | Trong người đã tới S3, ai hoàn tất? |
| **Từ người nhấn gửi S4** | `290/340` | **≈85,29%** | Trong người đã tới S4, ai được xác nhận? |

**Tất cả tỷ lệ đều là các điều kiện khác nhau từ cùng 290 successes**, không phải năm kết quả độc lập. Nếu người phân tích đổi từ `290/1000` sang `290/500` rồi nói “conversion được cải thiện từ 29% lên 58%”, đó là **tráo mẫu số**, không phải cải thiện sản phẩm.

### 11.1. Entry theo “trigger” có thể hợp lý khi nào?

Nếu một tính năng **chỉ xuất hiện với người đã có S2**, câu hỏi hiệu quả **sau khi thấy tính năng** có thể cần cohort **có cơ hội được tiếp xúc**. Phải chốt “cơ hội” dựa trên điều kiện trước can thiệp/trước kết quả cần phân tích và phân biệt **được gán**, **được hiển thị**, **đã dùng**.

Trong A/B, điều kiện đủ **được kích hoạt sau assignment** có thể do treatment ảnh hưởng, gây selection bias. Vì vậy cần xác định **triggered analysis** và các giả định của nó từ trước, luôn báo **phạm vi toàn bộ eligible/assigned** khi câu hỏi là hiệu ứng chính sách.

## 12. Strict ordered, loose và đường đi nhiều nhánh

Không phải funnel nào cũng phải có mọi bước theo thứ tự tuyến tính.

| Loại | Quy tắc | Dùng khi | Nguy cơ |
| --- | --- | --- | --- |
| **Strict ordered** | Mỗi bước phải xuất hiện sau bước trước, trong cùng cửa sổ | Một quy trình thực sự tuần tự, đo lỗi tại chuyển tiếp | Loại bỏ hợp lệ nếu có deep link, skip hoặc event thiếu |
| **Any-order presence** | Đơn vị có các sự kiện cần thiết, không yêu cầu thứ tự | Theo dõi adoption của nhiều hành động không bắt buộc thứ tự | Có thể đếm chuỗi không đại diện một hành trình hợp lệ |
| **First-to-last outcome** | Từ eligible tới success, các bước giữa là diagnostic | Conversion theo chính sách, nhiều đường dẫn | Không thể quy success cho một chuyển tiếp cụ thể |
| **Branching/route-based** | Mô hình hóa nhiều đường hợp lệ (search, saved listing, deep link) | Sản phẩm có các điểm vào khác nhau | Dễ đếm trùng người trên nhiều route nếu thiếu quy tắc |
| **Session funnel** | Các event trong cùng phiên | Hành trình ngắn như checkout trong một session | Người quay lại phiên sau bị coi là bỏ cuộc |
| **User cohort funnel** | Người được theo dõi qua phiên trong cửa sổ xác định | Activation/onboarding nhiều ngày | Đòi hỏi ID phù hợp và xử lý theo dõi dài hạn |

### 12.1. Một ví dụ thứ tự quan trọng

Người U25 có event: `contact_form_opened` lúc 09:00, `listing_detail_viewed` lúc 09:05, `contact_submit_clicked` lúc 09:10. Với strict S2→S3→S4, không thể dùng form-open lúc 09:00 làm **S3 sau S2**. Nếu có một form-open mới lúc 09:08, chuỗi hợp lệ có thể là detail 09:05 → open 09:08 → submit 09:10.

Chỉ đếm người có ba event bất kể thứ tự là **loose presence**, không thể trình bày như **strict ordered funnel**. Việc event timestamp sai/đến trễ cũng có thể tạo một chuỗi “sai” dù hành vi thực đúng; cần phân biệt **event_time** và **ingested_at**.

### 12.2. Nếu người quay lại bước trước?

Một người mở nhiều tin, đóng form, xem tin khác rồi mở form lại. Với **first feasible chain**, ta có thể tìm chuỗi hợp lệ đầu tiên và đánh dấu **đã hoàn thành từng bước một lần**. Với **path analysis**, ta có thể muốn lưu số lần lặp hoặc vòng quay lại; nhưng đó là **một phân tích bổ sung**, không đưa số lượt vào mẫu số user funnel.

## 13. Mẫu số, chuyển đổi và drop-off theo phân khúc

Từ bảng mục 8:

| Metric | new (N=600) | returning (N=400) |
| --- | ---: | ---: |
| S0→S1 | `540/600=90,0\%` | `380/400=95,0\%` |
| S1→S2 | `420/540≈77,78\%` | `340/380≈89,47\%` |
| S2→S3 | `240/420≈57,14\%` | `260/340≈76,47\%` |
| S3→S4 | `150/240=62,5\%` | `190/260≈73,08\%` |
| S4→S5 | `120/150=80,0\%` | `170/190≈89,47\%` |
| **End-to-end S5/S0** | **120/600=20,0%** | **170/400=42,5%** |

Chênh lệch end-to-end returning so new:

\[
42{,}5\%-20{,}0\%=\boxed{+22{,}5\text{ điểm phần trăm}}.
\]

**Đó là liên hệ mô tả theo phân khúc, chưa phải tác động nhân quả**. Người quay lại có thể hiểu sản phẩm, biết tìm kiếm, đã có nhu cầu rõ hoặc được phân phối traffic khác người mới. Nếu muốn biết thay đổi hướng dẫn onboarding có cải thiện conversion của người mới không, cần thiết kế **thử nghiệm** hoặc chiến lược phân tích nhân quả riêng.

### 13.1. Tránh Simpson's paradox và so sánh thành phần tập

Nếu tỷ trọng `new/returning` thay đổi giữa các tuần hoặc giữa các biến thể, tỷ lệ tổng có thể tăng/giảm do **cơ cấu mẫu**, dù tỷ lệ trong từng phân khúc không đổi. Chẳng hạn có nhiều returning hơn (baseline conversion cao hơn), tổng conversion có thể tăng mà từng bước UX không cải thiện.

Hãy báo:

- Tỷ lệ theo **cohort tổng** với mẫu số người thật.
- Cơ cấu theo phân khúc **được đo trước `t0`**.
- Tỷ lệ theo nhóm cùng **định nghĩa stage và cửa sổ**.
- Kết quả chuẩn hóa/điều chỉnh cơ cấu **nếu đã định nghĩa câu hỏi và mô hình thích hợp**, không thay số tổng một cách tùy tiện.

### 13.2. Phân khúc hậu entry có thể làm méo funnel

“Người có trên ba lượt xem tin trong tuần” là hành vi **sau eligibility**, có thể chịu tác động của UX và nhu cầu. Lọc người có nhiều lượt xem rồi báo conversion cao hơn có thể chỉ vì **chọn người có động lực hơn**. Đối với so sánh nhân quả, ưu tiên phân khúc baseline, phân biệt rõ phân tích mô tả theo hành vi hậu entry.

## 14. Ưu tiên bước nào: số mất, tỷ lệ mất hay cơ hội kinh doanh?

Transition **S2→S3** mất 260 người trên 760 (34,21%), là điểm có khả năng cải thiện đáng điều tra. Nhưng một ưu tiên sản phẩm cần thêm ít nhất:

1. **Chi phí giải quyết:** UI, kỹ thuật, onboarding, quy trình server.
2. **Hành vi thật:** người không mở form có thể đã đủ thông tin, không muốn liên hệ, hoặc chọn đường khác.
3. **Chất lượng kết quả:** không chỉ tăng click, phải kiểm tra `valid_contact_confirmed` và guardrails.
4. **Tính khả thi/ngoại tác:** mở form nhiều hơn có thể tạo yêu cầu không hợp lệ hoặc gây quá tải người cho thuê.
5. **Bằng chứng nhân quả:** phân tích funnel định vị vấn đề, không tự xác nhận giải pháp.

### 14.1. Dự báo kịch bản có điều kiện (không phải causal uplift)

Giả sử **bằng một cách nào đó** tăng transition S2→S3 thêm **5 điểm phần trăm** trên 760 người đạt S2, *không đổi quần thể và các tỷ lệ downstream*:

\[
\text{Open bổ sung kỳ vọng}=760\times0{,}05=38.
\]

Trong số người đã mở form ở dữ liệu gốc, tỷ lệ đi tới server success là:

\[
\frac{N_5}{N_3}=\frac{290}{500}=58\%.
\]

Nếu có thể ngoại suy 58% đó cho 38 người mới mở form:

\[
\text{Server contacts bổ sung kỳ vọng}
=38\times0{,}58\approx22{,}04.
\]

Kịch bản dự báo end-to-end khoảng `(290+22)/1000≈31,2\%` thay vì 29,0%. **Đây chỉ là phép tính nhạy cảm dựa trên các giả định rất mạnh**, không phải ước lượng hiệu quả của một thay đổi UI. Người được thuyết phục mở form thêm có thể **khác mạnh** người đã tự mở; downstream 58% không nhất thiết giữ nguyên.

## 15. Sự kiện không được ghi nhận khác “người rơi khỏi funnel”

Trong ví dụ 1.000 người, ta **giả định telemetry đầy đủ** cho các bước client và outcome server. Trên dữ liệu thật, một event vắng mặt có thể do:

- Người thật sự **không thực hiện** bước đó.
- Không có event instrument trên một phiên bản app.
- Người không đồng ý analytics hoặc chính sách không cho phép thu.
- Mất mạng, chặn tracker, SDK crash hoặc event không flush.
- Event đến kho dữ liệu **sau snapshot**.
- Người chuyển thiết bị/ID và đường đi bị tách.
- Event bị gán sai tên hoặc schema version.
- Event nằm ngoài cửa sổ hợp lệ, hoặc là duplicate/false positive.

Không được mặc định tất cả = **drop-off 0/1**. Cần ít nhất ba trạng thái:

| Trạng thái | Có thể làm gì? |
| --- | --- |
| **`REACHED`** | Có event hợp lệ theo chuỗi và thời gian |
| **`VERIFIED_NOT_REACHED`** | Đã xác nhận khả năng quan sát đầy đủ, nhưng không có event trong cửa sổ |
| **`UNKNOWN/PENDING`** | Thiếu coverage, chưa đủ follow-up hoặc log chưa chốt; không gán thất bại |

Nếu mất tracking có chọn lọc theo thiết bị, kênh hoặc mức độ tương tác, funnel chỉ trên người có đủ log có thể **khác đáng kể** funnel của toàn bộ người đủ điều kiện. Khi đó cần báo coverage, phân tích độ nhạy, cận và nguồn outcome đáng tin. Không tự khôi phục đường click từng cá nhân hoặc vượt qua consent.

### 15.1. Một ví dụ phụ về sự kiện đến muộn

Giả sử người U50 đủ điều kiện ngày 01/07, click gửi ngày 07/07 và server xác nhận ngày 07/07, nhưng log client click chỉ được ingest ngày 09/07. Báo cáo được chốt **ngày 08/07** có thể thiếu S4; báo cáo chốt **ngày 10/07** mới đầy đủ. Một funnel strict chạy trên ảnh chụp sớm có thể coi U50 chưa tới S4 dù thực tế event xảy ra đúng hạn.

**Không gộp ví dụ phụ này vào số liệu 1.000 người**; nó minh họa vì sao phải lưu cả `event_time`, `ingested_at` và `data_as_of`.

## 16. Funnel cho thử nghiệm A/B: eligibility và assignment phải tách nhau

Nếu thử nghiệm giao diện mới, luồng phân tích có thể là:

~~~mermaid
flowchart TD
    E["Đủ điều kiện trước can thiệp"] --> Z["Randomize A/B theo user_id"]
    Z --> A["Tất cả user assigned: ITT outcome"]
    Z --> F["Các bước funnel sau assignment"]
    F --> D["Diagnostic: reach, drop-off, interaction"]
~~~

Các nguyên tắc:

- **Primary ITT:** giữ người theo nhóm được gán, kể cả người không thấy UI hay không nhấp.
- **Funnel diagnostic:** giải thích *ở đâu* đường đi quan sát khác nhau, nhưng các phân tích chỉ người đạt stage có thể bị **post-treatment selection**.
- **Trigger eligibility:** phải được định nghĩa trước hoặc được bảo vệ bằng thiết kế/giả định phù hợp; không chọn một trigger bị treatment ảnh hưởng rồi tự nói đó là random sample.
- **Outcome:** nên dựa trên nguồn tin cậy, ví dụ server-confirmed contact, không chỉ button click.
- **Mẫu số:** luôn phân biệt số người **assigned**, số người **được tiếp xúc**, số người **chạm stage** và số người **thực sự hoàn tất**.

Trong bài này **không có nhóm A/B thật**; đây là hướng dẫn khi đem funnel specification vào phân tích thử nghiệm. Các 600 new và 400 returning **không phải hai treatment được randomize**.

## 17. Viết “funnel contract” trước khi mở công cụ analytics

Để hai analyst và dashboard tính ra cùng một kết quả, nên lưu một cấu hình/biên bản có các thành phần:

| Trường trong contract | Ví dụ cho bài | Điều cần kiểm chứng |
| --- | --- | --- |
| **`funnel_id`** | `contact_funnel_user_7d_v1` | Version không đổi khi tái lập số |
| **Business question** | Tỷ lệ người đủ điều kiện đạt contact hợp lệ trong 7 ngày | Phân biệt outcome và các stage chẩn đoán |
| **Unit** | `user_id` duy nhất | Quy tắc identity, không đếm phiên/lượt |
| **Cohort source** | Server eligibility roster | Không lấy cohort chỉ từ người đã có S1 |
| **Eligibility rules** | Thị trường hỗ trợ, không bot/test, lần đầu trong kỳ | Trước `t0`; có exclusion reasons |
| **`t0`** | `first_eligible_at` | Một mốc/timezone theo từng user |
| **Time window** | `[t0,t0+7 days)` | Data_as_of/watermark đã đủ |
| **Event order** | S1→S2→S3→S4→S5, strictly increasing timestamps | Chỉ tính chuỗi có thứ tự và cùng user |
| **Repeat events** | Earliest feasible event **sau stage trước** | Không lấy `MIN(event_time)` toàn kỳ rồi mặc định đúng |
| **Success** | Ít nhất một `valid_contact_confirmed` từ server | Đúng trạng thái “hợp lệ” và không trùng |
| **Alternative paths** | Ngoài phạm vi strict search path; báo riêng | Deep link không bị gán “drop-off” sai |
| **Coverage** | 1.000/1.000 complete trong dữ liệu học tập | Unknown/pending không tự bằng 0 |
| **Segments** | `new`, `returning` trước entry | Không lọc hậu treatment không có cơ sở |
| **Output** | `N_j`, `c_j`, `C_j`, `d_j`, counts và denominators | Mỗi metric có công thức, owner, version |
| **Governance** | `analysis_id`, `snapshot`, `metric_owner` | Code và dữ liệu có thể tái lập |

### 17.1. “Đủ điều kiện ở stage j” khác “đủ điều kiện vào cohort”

Trong một số quy trình, **stage-specific eligibility** cũng cần định nghĩa. Ví dụ người đã xem chi tiết tin nhưng tin đã ngừng nhận liên hệ thì **không thể mở form**. Nếu loại những người đó khỏi mẫu số S2→S3, ta đang báo một metric khác: **conversion trong những người có cơ hội mở form**, không còn **strict stage transition của toàn bộ cohort**.

Để tránh nhầm, hãy báo riêng:

- **Funnel transition tổng:** `N_3/N_2`; trong bài **500/760≈65,79%**.
- **Opportunity-adjusted transition:** `N_{3,\mathrm{eligible\ at\ S2}}/N_{2,\mathrm{opportunity}}` nếu có dữ liệu hợp lệ và tiêu chí đã chốt.

Không tự xóa người có tin không còn nhận liên hệ **sau khi thấy họ không nhấn**, vì có thể tạo thiên lệch hậu nghiệm. Ghi cả **tỷ lệ không có cơ hội** và lý do kỹ thuật/supply giúp phân biệt vấn đề hành vi với khả năng thực hiện.

### 17.2. Định nghĩa event không chỉ là một chuỗi tên

`contact_form_opened` cần được định nghĩa **đúng trigger**, chẳng hạn:

> “Sự kiện chỉ phát một lần mỗi lần giao diện form được hiển thị thành công và có thể tương tác; không phát khi API trả một mẫu form nhưng UI không render; bao gồm `user_id` hoặc journey key hợp lệ, `listing_id`, `event_time`, `app_version`, `surface` và `event_id` để khử trùng lặp.”

Khi thay tên hoặc trigger ở phiên bản mới, tăng/giảm stage rate có thể do **thay cách đo**, không do thay hành vi. Cần quản lý **event dictionary/version** và kiểm tra tương thích dữ liệu lịch sử.

## 18. Timestamps và thứ tự: vì sao `MIN` của từng sự kiện có thể sai?

Giả sử người U77 có các event:

| Thời điểm | Event |
| --- | --- |
| 09:00 | `contact_form_opened` |
| 09:05 | `listing_detail_viewed` |
| 09:08 | `contact_form_opened` |
| 09:10 | `contact_submit_clicked` |
| 09:12 | `valid_contact_confirmed` |

Nếu chọn `MIN(event_time)` **độc lập cho từng loại**, “first form open” là 09:00, **trước detail 09:05**, nên một phép so timestamp đơn giản có thể loại sai U77. Với **first feasible chain**, ta chọn **detail 09:05 → form 09:08 → submit 09:10 → success 09:12**.

Ngược lại, nếu chỉ tính `MAX(event_seen)` theo từng event rồi bỏ qua thời gian, người có form-open 09:00 và detail 09:05 **không có form-open nào sau detail** vẫn bị tính là đã hoàn tất S2→S3; đây là **false progression**.

### 18.1. Một thuật toán đủ chặt cho user-level strict funnel

Với mỗi người `i`:

1. Xác định `t0_i` và hạn `deadline_i=t0_i+7d`.
2. Tìm event S1 hợp lệ sớm nhất **trong cửa sổ**.
3. Tìm S2 hợp lệ sớm nhất **sau S1 đã chọn**, không phải sau `t0` đơn thuần.
4. Lặp tương tự S3, S4, S5.
5. Nếu không tìm được một stage, đánh dấu người **chưa đạt stage đó và tất cả stage sau** đối với strict funnel đã định.
6. Đếm mỗi `user_id` một lần tại mỗi stage, dù có nhiều event phù hợp.

Nếu timestamp của nhiều event giống hệt nhau do độ phân giải thấp, phải có **thứ tự sự kiện đáng tin** (sequence number, causality ID, server transaction chain) hoặc quy tắc hòa rõ ràng. Không tùy tiện xem hai event cùng millisecond là có thứ tự đã được xác minh.

### 18.2. Khử trùng lặp không phải xóa mọi thao tác lặp

Hai event có **cùng `event_id`** do retry thường cần hợp nhất thành một bản ghi. Hai event form-open **khác `event_id`** có thể là hai lần mở thật, cần giữ để tìm đường feasible sau một stage trước đó. Nếu xóa mọi lần mở form trừ lần đầu toàn kỳ, U77 có thể mất đường đi hợp lệ 09:08.

## 19. Python/pandas: dựng cohort và bộ dữ liệu tự chứa

Đoạn mã bên dưới tạo **1.000 người giả định** đúng bảng ở mục 8. Các stage flags được thiết kế lồng nhau; mỗi người có tối đa một event thuộc mỗi stage trong dữ liệu học tập. Code không đọc dữ liệu thực, không thao tác trên tài khoản người dùng.

~~~python
import numpy as np
import pandas as pd

T0 = pd.Timestamp("2026-07-01T00:00:00Z")
WINDOW = pd.Timedelta(days=7)
AS_OF = pd.Timestamp("2026-07-10T00:00:00Z")

STAGES = [
    "search_results_seen",
    "listing_detail_viewed",
    "contact_form_opened",
    "contact_submit_clicked",
    "valid_contact_confirmed",
]
SPEC = {
    "new": {
        "n": 600,
        "counts": [540, 420, 240, 150, 120],
    },
    "returning": {
        "n": 400,
        "counts": [380, 340, 260, 190, 170],
    },
}

# Một dòng mỗi user_id, một t0, segment trước t0.
people = []
for segment, setting in SPEC.items():
    n = setting["n"]
    stage_counts = setting["counts"]
    assert all(
        a >= b for a, b in zip(
            [n] + stage_counts[:-1],
            stage_counts,
        )
    )
    for idx in range(n):
        record = {
            "user_id": f"{segment}_{idx + 1:04d}",
            "prior_segment": segment,
            "t0": T0,
            "analysis_complete": True,
        }
        for event_name, number_reached in zip(
            STAGES, stage_counts
        ):
            record[event_name] = int(idx < number_reached)
        people.append(record)

cohort = pd.DataFrame(people)
assert len(cohort) == 1000
assert cohort["user_id"].is_unique
assert cohort["analysis_complete"].all()
assert (AS_OF >= cohort["t0"] + WINDOW).all()
assert set(cohort["prior_segment"]) == {"new", "returning"}

# Chuyển flags thành event log có timestamp tăng dần.
events = []
for row in cohort.itertuples(index=False):
    for stage_index, name in enumerate(STAGES, start=1):
        if getattr(row, name) == 1:
            events.append({
                "user_id": row.user_id,
                "event_id": f"{row.user_id}:{name}",
                "event_name": name,
                "event_time": T0 + pd.Timedelta(
                    minutes=10*stage_index
                ),
                "source": (
                    "server" if stage_index == 5
                    else "client"
                ),
            })

events = pd.DataFrame(events)
assert events["event_id"].is_unique
assert events["event_time"].ge(T0).all()
assert events["event_time"].lt(T0+WINDOW).all()
assert len(events) == sum(
    int(cohort[name].sum()) for name in STAGES
)
assert len(events) == 920 + 760 + 500 + 340 + 290

print("Eligible users:", len(cohort))
print("Raw synthetic events:", len(events))
print("Event count by name:")
print(events["event_name"].value_counts().reindex(STAGES))
~~~

### 19.1. “Một dòng mỗi người” và “một dòng mỗi event” cùng có ích

`cohort` có **1.000 dòng**, mỗi dòng là một người đủ điều kiện. `events` có **2.810 dòng** vì một người có thể đạt nhiều bước. **Không tính conversion bằng 290/2.810**: mẫu số event khác mẫu số user.

Trong hệ thống thật có retry, số event có thể **lớn hơn 2.810** ngay cả khi số người đạt từng stage **không đổi**. Hãy lưu `event_id`, loại bản sao và đếm **distinct user đạt chuỗi**, không nhầm volume event với progress.

## 20. Python: tái dựng strict funnel bằng thứ tự hợp lệ

Đoạn code này đọc `cohort` và `events` vừa tạo, tìm **event đầu tiên đủ điều kiện sau stage trước**. Đây là cách minh họa phù hợp cả khi một user phát nhiều event cùng loại trong thực tế (sau khi đã làm sạch raw events).

~~~python
def strict_reach_for_user(
    user_events: pd.DataFrame,
    t0: pd.Timestamp,
    stages: list[str],
    window: pd.Timedelta,
) -> list[int]:
    """Một user, một cửa sổ, mỗi stage đếm tối đa một lần.

    Stage đầu phải xảy ra >=t0.
    Các stage sau phải xảy ra SAU event stage trước.
    """
    deadline = t0 + window
    previous = t0
    reached = []

    ordered = user_events.sort_values(
        ["event_time", "event_id"]
    )
    for j, stage in enumerate(stages):
        after_previous = (
            ordered["event_time"].ge(previous)
            if j == 0 else
            ordered["event_time"].gt(previous)
        )
        choices = ordered.loc[
            ordered["event_name"].eq(stage)
            & after_previous
            & ordered["event_time"].lt(deadline),
            "event_time",
        ]
        if choices.empty:
            reached.extend([0] * (len(stages)-j))
            break
        previous = choices.iloc[0]
        reached.append(1)
    return reached

# Có thể có retries y hệt event_id: khử bản sao trước.
events_clean = events.drop_duplicates(
    subset=["event_id"], keep="first"
).copy()
grouped = {
    u: frame
    for u, frame in events_clean.groupby("user_id")
}
empty = events_clean.iloc[0:0].copy()

result_rows = []
for user in cohort.itertuples(index=False):
    user_events = grouped.get(user.user_id, empty)
    flags = strict_reach_for_user(
        user_events, user.t0, STAGES, WINDOW
    )
    result_rows.append({
        "user_id": user.user_id,
        "prior_segment": user.prior_segment,
        **{
            f"S{j}": flag
            for j, flag in enumerate(flags, start=1)
        },
    })

funnel_users = pd.DataFrame(result_rows)
assert len(funnel_users) == 1000
assert funnel_users["user_id"].is_unique
COUNTS = [len(funnel_users)] + [
    int(funnel_users[f"S{j}"].sum())
    for j in range(1, 6)
]
assert COUNTS == [1000, 920, 760, 500, 340, 290]

print("Counts from S0 to S5:", COUNTS)

# Đối soát theo phân khúc nền.
by_segment = funnel_users.groupby(
    "prior_segment"
).agg(
    n=("user_id", "size"),
    S1=("S1", "sum"),
    S2=("S2", "sum"),
    S3=("S3", "sum"),
    S4=("S4", "sum"),
    S5=("S5", "sum"),
)
assert by_segment.loc["new"].tolist() == [
    600, 540, 420, 240, 150, 120
]
assert by_segment.loc["returning"].tolist() == [
    400, 380, 340, 260, 190, 170
]
print(by_segment)
~~~

### 20.1. Vì sao logic này tìm được U77 đúng?

Thuật toán giữ `previous` là **thời gian stage đã chọn**, rồi lọc những event của stage mới có thời gian **lớn hơn `previous`**. Vì thế một `contact_form_opened` sớm hơn detail sẽ không được dùng để xác nhận S3; nếu còn một form-open hợp lệ sau detail, nó có thể được chọn.

**Giới hạn học tập:** mã trên giả định các stage chỉ yêu cầu **thứ tự theo cùng user**, không yêu cầu cùng `listing_id`, session hay request lineage. Trong sản phẩm thật, có thể cần thêm **`listing_id`, `flow_id`, `request_id`** để không ghép S2 của tin A với S3 của tin B như thể một hành trình tuyến tính. Nếu business contract yêu cầu cùng listing/flow, phải thêm các điều kiện ấy ngay trong thuật toán.

### 20.2. Một điểm nâng cấp hiệu năng

Loop trên 1.000 người dễ học nhưng có thể chậm trên hàng chục triệu event. Trong hệ thống lớn, nên dùng **SQL window functions, LATERAL joins, state machine, streaming aggregation hoặc công cụ funnel** có quy tắc thứ tự rõ. **Hiệu năng không được đánh đổi bằng thay strict sequence thành `MAX(event_seen)` sai nghĩa**.

## 21. Python: tỷ lệ chuyển bước, tích lũy và drop-off

Chạy tiếp sau mục 20. Mỗi dòng là **một transition** từ cohort/stage trước sang stage kế tiếp:

~~~python
STAGE_LABELS = [
    "S0 eligible",
    "S1 search",
    "S2 detail",
    "S3 form",
    "S4 submit",
    "S5 server success",
]

rows = []
base = COUNTS[0]
for j in range(1, len(COUNTS)):
    n_before = COUNTS[j-1]
    n_after = COUNTS[j]
    rows.append({
        "from": STAGE_LABELS[j-1],
        "to": STAGE_LABELS[j],
        "n_before": n_before,
        "n_after": n_after,
        "transition_rate": n_after/n_before,
        "drop_count": n_before-n_after,
        "drop_rate": (n_before-n_after)/n_before,
        "cumulative_rate": n_after/base,
    })

transition = pd.DataFrame(rows)
assert transition["n_before"].tolist() == [
    1000, 920, 760, 500, 340
]
assert transition["n_after"].tolist() == [
    920, 760, 500, 340, 290
]
assert transition["drop_count"].tolist() == [
    80, 160, 260, 160, 50
]
assert np.isclose(transition["drop_count"].sum(), 710)
assert np.isclose(
    np.prod(transition["transition_rate"]), 0.29
)
assert np.isclose(
    transition["cumulative_rate"].iloc[-1], 0.29
)
assert np.isclose(transition.loc[2, "transition_rate"],
                  500/760)

print(transition.round(4).to_string(index=False))

# Đọc đúng: 290/1000 toàn cohort khác 290/920 của
# cohort đã tới S1, dù tử số cùng là 290.
overall_conversion = COUNTS[-1]/COUNTS[0]
s1_anchored_conversion = COUNTS[-1]/COUNTS[1]
assert np.isclose(overall_conversion, 0.29)
assert np.isclose(s1_anchored_conversion, 290/920)
print({
    "overall_pct": 100*overall_conversion,
    "after_S1_pct": 100*s1_anchored_conversion,
})
~~~

### 21.1. Cách tìm transition lớn nhất cần điều tra

Có thể sắp transition theo **drop_count** hoặc **drop_rate**. Trong bộ này, S2→S3 đứng đầu cả hai về mức mất; nhưng với dữ liệu khác, hai thứ tự có thể khác. Không chọn giải pháp chỉ vì có một cột cao trên dashboard; cần đi từ **chẩn đoán đo lường và cơ hội cải thiện** tới thí nghiệm nếu muốn xác nhận tác động.

## 22. Python: vẽ funnel 2D có mẫu số rõ

Biểu đồ funnel 3D hoặc khối bậc thang nhiều phối cảnh có thể trông bắt mắt nhưng khó so chiều rộng. Một **bar chart ngang 2D** có cùng gốc 0 giúp đọc **cumulative completion** chính xác hơn.

~~~python
import matplotlib.pyplot as plt

stage_counts = COUNTS
fig, ax = plt.subplots(figsize=(9, 5))
bars = ax.barh(
    STAGE_LABELS,
    stage_counts,
)
ax.invert_yaxis()
ax.set_xlim(0, 1100)
ax.set_xlabel("Số người duy nhất đã đạt stage theo thứ tự")
ax.set_title(
    "1.000 người đủ điều kiện → 290 server-confirmed contacts"
)
ax.grid(axis="x", alpha=0.18)

for bar, n in zip(bars, stage_counts):
    ax.text(
        bar.get_width()+12,
        bar.get_y()+bar.get_height()/2,
        f"{n:,} ({100*n/1000:.1f}% từ S0)",
        va="center",
    )

ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
fig.tight_layout()
plt.show()
~~~

Vì mẫu số toàn bộ là **1.000 người**, các nhãn “100%, 92%, 76%, 50%, 34%, 29%” đều là **tích lũy từ entry**. Chúng không thay cho tỷ lệ chuyển bước. Để xem bottleneck theo transition, thêm **một bảng nhỏ** cho `c_j` và `drop_count`, hoặc vẽ một biểu đồ 2D riêng có trục/đơn vị đúng; không chồng hai đại lượng khác mẫu số bằng trục đôi khó đọc.

### 22.1. Không suy funnel chart là bằng chứng nguyên nhân

Thanh S3 ngắn hơn S2 có nghĩa **ít người đạt S3 hơn S2 trong cửa sổ định nghĩa**. Nó không cho biết vì sao: thiếu tin phù hợp, người chưa có nhu cầu liên hệ, form bị lỗi, chiến dịch mang traffic khác, tracking thiếu hay nhiều yếu tố khác. Gợi ý cải thiện là **giả thuyết cần điều tra**, không phải kết quả nhân quả của biểu đồ.

## 23. Base R: dựng lại và tính các tỷ lệ

Đoạn **base R tự chứa** sau tái hiện 1.000 người theo hai phân khúc và năm cột stage flags. Nó minh họa phần **aggregation sau khi đã xác nhận strict ordering**, không thay cho bước kiểm tra timestamp và route trên event log thực.

~~~r
spec <- list(
  new = list(n = 600L,
             counts = c(540L, 420L, 240L, 150L, 120L)),
  returning = list(n = 400L,
                   counts = c(380L, 340L, 260L, 190L, 170L))
)

rows <- lapply(names(spec), function(segment) {
  cfg <- spec[[segment]]
  idx <- seq_len(cfg$n)
  data.frame(
    user_id = sprintf("%s_%04d", segment, idx),
    prior_segment = segment,
    S1 = as.integer(idx <= cfg$counts[1]),
    S2 = as.integer(idx <= cfg$counts[2]),
    S3 = as.integer(idx <= cfg$counts[3]),
    S4 = as.integer(idx <= cfg$counts[4]),
    S5 = as.integer(idx <= cfg$counts[5])
  )
})

people <- do.call(rbind, rows)
rownames(people) <- NULL
stopifnot(
  nrow(people) == 1000L,
  !anyDuplicated(people$user_id),
  all(people$S1 >= people$S2),
  all(people$S2 >= people$S3),
  all(people$S3 >= people$S4),
  all(people$S4 >= people$S5)
)

stages <- paste0("S", 1:5)
counts <- c(
  S0 = nrow(people),
  vapply(stages, function(name) {
    as.numeric(sum(people[[name]]))
  }, numeric(1))
)
stopifnot(isTRUE(all.equal(
  unname(counts), c(1000, 920, 760, 500, 340, 290)
)))

n_before <- head(counts, -1)
n_after <- tail(counts, -1)
step_rate <- unname(n_after/n_before)
drop_count <- unname(n_before-n_after)
cumulative_rate <- unname(n_after/counts[1])

stopifnot(
  isTRUE(all.equal(step_rate[3], 500/760)),
  isTRUE(all.equal(drop_count, c(80, 160, 260, 160, 50))),
  isTRUE(all.equal(prod(step_rate), 0.29)),
  isTRUE(all.equal(tail(cumulative_rate, 1), 0.29))
)

summary <- data.frame(
  from = paste0("S", 0:4),
  to = paste0("S", 1:5),
  n_before = unname(n_before),
  n_after = unname(n_after),
  step_pct = 100*step_rate,
  drop_count = drop_count,
  cumulative_pct = 100*cumulative_rate
)
print(summary)

# Baseline segments: chỉ mô tả, không có randomization new/returning.
by_segment <- aggregate(
  people[stages],
  by = list(prior_segment = people$prior_segment),
  FUN = sum
)
by_segment$n <- as.numeric(
  table(people$prior_segment)[by_segment$prior_segment]
)
by_segment$end_to_end_rate <- by_segment$S5/by_segment$n
print(by_segment)
stopifnot(
  isTRUE(all.equal(
    by_segment$end_to_end_rate[
      by_segment$prior_segment == "new"
    ], 0.20
  )),
  isTRUE(all.equal(
    by_segment$end_to_end_rate[
      by_segment$prior_segment == "returning"
    ], 0.425
  ))
)
~~~

### 23.1. Nếu Python và R ra tỷ lệ khác nhau

Trước khi nghi ngờ phép tính, hãy đối chiếu:

1. Có cùng **cohort 1.000 người** không?
2. Có cùng **đơn vị user** hay bên kia đếm session/event?
3. Có cùng **7-day window và mốc `t0`** không?
4. Có cùng **strict sequence**, hợp lệ event và rule cho repeats không?
5. Có cùng **định nghĩa S5 phía server** không?
6. Có cùng policy cho **unknown/pending/cross-device** không?
7. Có cùng thứ tự nhóm, tiêu chí `new/returning` và cách biểu diễn tỷ lệ không?

**Kết quả giống nhau không chứng minh dữ liệu đầu vào đúng**, nhưng sai khác là tín hiệu cần kiểm tra contract trước khi chạy mô hình hay xây dashboard.

## 24. PostgreSQL: tạo một hàng mỗi user và chọn chuỗi hợp lệ

Mẫu SQL dưới đây minh họa **first feasible chain** bằng `LEFT JOIN LATERAL`, không dùng `MIN` của mọi event độc lập theo từng bước.

**Schema giả định**, không khẳng định có sẵn trong hệ thống thực:

- `funnel_eligible_users(user_id, first_eligible_at, prior_segment, eligible_flag, allowed_for_analytics, full_client_coverage, full_server_coverage)` — **một dòng mỗi người**, eligibility xác định tại entry.
- `product_events(user_id, event_id, event_name, event_at)` — event hợp lệ với timestamp và tên được chuẩn hóa, nhiều dòng mỗi người; `valid_contact_confirmed` chỉ từ nguồn server đã xác nhận.

~~~sql
-- PostgreSQL: S0 là cohort, S1...S5 chọn event tuần tự.
-- Đã giả định event table được deduplicate/QA và user_id hợp lệ.
WITH cohort AS (
  SELECT
    user_id,
    first_eligible_at AS t0,
    prior_segment,
    (
      COALESCE(full_client_coverage, FALSE)
      AND COALESCE(full_server_coverage, FALSE)
    ) AS analysis_complete
  FROM funnel_eligible_users
  WHERE eligible_flag = TRUE
    AND allowed_for_analytics = TRUE
),
ordered_users AS (
  SELECT
    c.user_id, c.prior_segment, c.analysis_complete,
    s1.ts AS t1,
    s2.ts AS t2,
    s3.ts AS t3,
    s4.ts AS t4,
    s5.ts AS t5
  FROM cohort AS c
  LEFT JOIN LATERAL (
    SELECT MIN(e.event_at) AS ts
    FROM product_events AS e
    WHERE e.user_id = c.user_id
      AND e.event_name = 'search_results_seen'
      AND e.event_at >= c.t0
      AND e.event_at < c.t0 + INTERVAL '7 days'
  ) AS s1 ON TRUE
  LEFT JOIN LATERAL (
    SELECT MIN(e.event_at) AS ts
    FROM product_events AS e
    WHERE e.user_id = c.user_id
      AND e.event_name = 'listing_detail_viewed'
      AND s1.ts IS NOT NULL
      AND e.event_at > s1.ts
      AND e.event_at < c.t0 + INTERVAL '7 days'
  ) AS s2 ON TRUE
  LEFT JOIN LATERAL (
    SELECT MIN(e.event_at) AS ts
    FROM product_events AS e
    WHERE e.user_id = c.user_id
      AND e.event_name = 'contact_form_opened'
      AND s2.ts IS NOT NULL
      AND e.event_at > s2.ts
      AND e.event_at < c.t0 + INTERVAL '7 days'
  ) AS s3 ON TRUE
  LEFT JOIN LATERAL (
    SELECT MIN(e.event_at) AS ts
    FROM product_events AS e
    WHERE e.user_id = c.user_id
      AND e.event_name = 'contact_submit_clicked'
      AND s3.ts IS NOT NULL
      AND e.event_at > s3.ts
      AND e.event_at < c.t0 + INTERVAL '7 days'
  ) AS s4 ON TRUE
  LEFT JOIN LATERAL (
    SELECT MIN(e.event_at) AS ts
    FROM product_events AS e
    WHERE e.user_id = c.user_id
      AND e.event_name = 'valid_contact_confirmed'
      AND s4.ts IS NOT NULL
      AND e.event_at > s4.ts
      AND e.event_at < c.t0 + INTERVAL '7 days'
  ) AS s5 ON TRUE
)
SELECT
  prior_segment,
  COUNT(*) AS n_eligible,
  SUM(CASE WHEN analysis_complete THEN 1 ELSE 0 END)
    AS n_full_coverage,
  SUM(CASE WHEN NOT analysis_complete THEN 1 ELSE 0 END)
    AS n_unknown_coverage,
  SUM(CASE WHEN analysis_complete AND t1 IS NOT NULL
           THEN 1 ELSE 0 END) AS n_S1_known,
  SUM(CASE WHEN analysis_complete AND t2 IS NOT NULL
           THEN 1 ELSE 0 END) AS n_S2_known,
  SUM(CASE WHEN analysis_complete AND t3 IS NOT NULL
           THEN 1 ELSE 0 END) AS n_S3_known,
  SUM(CASE WHEN analysis_complete AND t4 IS NOT NULL
           THEN 1 ELSE 0 END) AS n_S4_known,
  SUM(CASE WHEN analysis_complete AND t5 IS NOT NULL
           THEN 1 ELSE 0 END) AS n_S5_known,
  CASE
    WHEN BOOL_AND(analysis_complete)
    THEN SUM(CASE WHEN t5 IS NOT NULL THEN 1 ELSE 0 END)::numeric
         / NULLIF(COUNT(*), 0)
    ELSE NULL
  END AS strict_end_to_end_rate_if_complete
FROM ordered_users
GROUP BY prior_segment
ORDER BY prior_segment;
~~~

### 24.1. Vì sao không dùng `INNER JOIN` từng event?

Nếu chỉ giữ người có S1 bằng `INNER JOIN product_events`, những người **không tiến tới S1** biến mất khỏi cohort và `N_0` giảm 1.000 xuống 920 trong ví dụ. Các `LEFT JOIN LATERAL` giữ tất cả người eligible, đồng thời stage sau chỉ tìm event nếu stage trước **đã có timestamp hợp lệ**.

### 24.2. Vì sao có `analysis_complete`?

Một user chưa đủ 7 ngày, mất log client hoặc server không nên tự được tính là **đã biết thất bại**. Query vẫn đưa họ vào **n_eligible**, nhưng đặt kết quả full-cohort strict conversion thành **NULL** khi còn `analysis_complete=FALSE` trong segment. Các stage counts được báo dưới nhãn **`n_Sj_known`** chỉ tính người có khả năng quan sát đầy đủ. Từ một query như vậy có thể tạo báo cáo **coverage và pending** trước khi công bố tỷ lệ.

**Không dùng `NULL` output như bằng chứng conversion=0%.** Nếu business cần ước lượng trong điều kiện còn missing, phải có kế hoạch missing-data riêng hoặc chờ cohort đủ độ trưởng thành; việc lọc người thiếu ra khỏi mẫu có thể làm thay estimand.

### 24.3. Điều SQL mẫu chưa tự giải quyết

1. `funnel_eligible_users` phải thật sự **một dòng mỗi user**; nếu có nhiều lần đủ điều kiện, cần quy tắc first-eligible và khóa nhất quán **trước JOIN**.
2. `product_events` cần `event_id` được làm sạch, nguồn client/server đúng và thời gian **`event_at` là thời điểm thực** chứ không phải ingestion.
3. Cần xử lý **event timestamp tie**, phiên bản instrument và đường đi không bắt buộc theo thứ tự.
4. Nếu bắt buộc **cùng `listing_id` hoặc `flow_id`**, phải thêm ràng buộc vào mỗi LATERAL, không chỉ cùng user.
5. `analysis_complete` cần được xác minh theo **cửa sổ bảy ngày, watermark và quyền thu thập**; không chỉ vì có một heartbeat hay snapshot sau hạn.
6. Không dùng nguồn server vận hành cho analytics nếu **không được phép xử lý**, dù SQL có thể JOIN kỹ thuật.
7. Funnel strict đo người hoàn tất **đường được mô tả**. Nếu có valid contact từ một đường khác, cần metric **loose server outcome** hoặc các funnel nhánh; không che số success ngoài strict path.

## 25. QA: kiểm tra số học và ngữ nghĩa trước khi công bố

Một funnel đẹp nhưng sai denominator hoặc mất hàng qua JOIN sẽ dẫn tới kết luận sai. Checklist đối soát số học trong bộ dữ liệu:

| Kiểm tra | Công thức/kỳ vọng | Hành động nếu sai |
| --- | --- | --- |
| Eligible distinct users | `N_0=1.000` | Audit candidate/exclusions/dedupe |
| Phân khúc | `600+400=1.000` | Check baseline segment và unknown |
| Stage counts | `1.000≥920≥760≥500≥340≥290` | Audit strict order, join, log missing |
| Tổng drop count | `80+160+260+160+50=710` | Có người bị đếm trùng hoặc mẫu số thay đổi? |
| Success count | `N_5=290` | Check server event validity/idempotency |
| End-to-end | `290/1000=29\%` | Verify cohort definition |
| Product of step rates | `0,92×760/920×500/760×340/500×290/340=0,29` | Không cùng cohort/logic? |
| Segmented S5 | `120+170=290` | Segment duplication hoặc missing mapping |
| Coverage | **1.000 complete** trong bộ học tập | Trong thực tế báo UNKNOWN/PENDING |
| Timestamp order | `t_0≤t_1<t_2<t_3<t_4<t_5<t_0+7d` | Thời gian/route/event contract sai |

### 25.1. Các bất thường rất đáng điều tra

- **S4 > S3** trong một funnel strict: có thể do đếm event thay users, missing S3 hoặc các stage không tương thích.
- **Server success không có submit client**: có thể là đường đi khác, client log thiếu hoặc server xác nhận nhầm; không tự xóa success khỏi metric outcome toàn bộ.
- **Conversion 100% ở một bước** vì analyst vô tình chọn cohort chỉ gồm người đã làm bước đó.
- **Mẫu số thay đổi theo app version** do SDK chỉ chạy ở một số phiên bản.
- **Thời gian chuyển bước âm** khi event_time lẫn ingested_at hoặc thiết bị có clock sai.
- **Một user đạt S5 trước S1**: strict path không hợp lệ trừ khi có một S1 khác sau t0 và chuỗi tương thích, hoặc cần định nghĩa route khác.
- **Số người ở từng bước tăng sau backfill**: có late events, cần quản lý `data_as_of` và version report.
- **Phân khúc new/returning dựa vào hành vi sau entry**: có thể tạo selection bias và biến động giả.

### 25.2. Kiểm tra bằng event-level audit có quyền truy cập phù hợp

Lấy một mẫu **được phép kiểm toán** gồm:

- Người hoàn tất S0→S5.
- Người chỉ hoàn tất tới S1 hoặc S2.
- Người có server-confirmed contact nhưng thiếu client stages.
- Người có nhiều lần mở form và submit.
- Người đổi thiết bị/phiên, nếu được phép liên kết.
- Người mới tham gia chưa đủ follow-up.

Đối chiếu expected sequence và timestamp, idempotency, event version. Không xuất ID cá nhân hoặc nội dung liên hệ nhạy cảm vào tài liệu đào tạo hay dashboard công khai.

## 26. Trình bày một funnel vừa trực quan vừa không đánh lừa

Một dashboard nên tách **quy mô cohort**, **tỷ lệ tích lũy**, **tỷ lệ từng transition** và **tình trạng coverage**:

| Vùng báo cáo | Dữ liệu chính | Câu hỏi được trả lời |
| --- | --- | --- |
| **Thông tin cohort** | 1.000 eligible unique users, cửa sổ 7 ngày | **Ai** thuộc mẫu số? |
| **Funnel 2D** | 1.000→920→760→500→340→290 | Bao nhiêu người tới từng bước? |
| **Conversion đầu–cuối** | 290/1.000 = **29%** | Bao nhiêu người đủ điều kiện hoàn tất? |
| **Transition diagnostics** | 92%; 82,61%; 65,79%; 68%; 85,29% | Bước nào chuyển thấp? |
| **Drop-off counts** | 80; 160; 260; 160; 50 | Bước nào có nhiều người chưa tiếp tục nhất? |
| **Baseline segments** | new 20%; returning 42,5% end-to-end | Kết quả thay đổi thế nào theo cohort composition? |
| **Coverage & maturity** | 1.000/1.000 complete (dữ liệu học tập) | Có thiếu tracking/outcome không? |
| **Caveat** | Mô tả strict search path; không khẳng định nguyên nhân | Người xem được phép kết luận gì? |

### 26.1. Chọn một câu tiêu đề chính

**Phù hợp:** “Trong 1.000 người đủ điều kiện, 290 người đạt liên hệ hợp lệ trong 7 ngày (29%); bước xem tin→mở form có 260 người chưa tiếp tục.”

**Không phù hợp:** “70% người dùng bỏ app vì form khó dùng” — vì 710 người chưa hoàn tất **toàn bộ strict funnel trong bảy ngày**, không chứng minh họ đã rời ứng dụng hay nguyên nhân là form.

### 26.2. Mẫu số trong tooltip hoặc bảng phụ

Không chỉ ghi một thanh “S3 = 65,8%” nếu người đọc không biết đó là:

- **500/760 = 65,79%** của người đã tới S2; hay
- **500/1.000 = 50%** của toàn cohort.

Ghi đầy đủ **tử số, mẫu số, tên metric và cửa sổ** ở bảng/tooltip. Cẩn thận khi hình funnel có độ rộng thanh: độ rộng biểu diễn **số người đạt stage**, không phải từng tỷ lệ điều kiện có mẫu số khác nhau.

### 26.3. Thời gian chuyển bước có thể là một lớp phân tích khác

Funnel chỉ cho biết **đã đạt hay chưa** trong bảy ngày. Nó không cho biết mọi người cần mất bao lâu:

\[
\Delta t_j=t_j-t_{j-1}.
\]

Với người có `t_j` và `t_{j-1}` hợp lệ, có thể trình bày **trung vị, các phân vị P75/P90** thời gian chuyển bước; nhớ đây là **tập đã hoàn tất transition**, thường tự chọn theo hành vi. Người chưa chuyển bước là **censored/unknown theo thời hạn**, không tự biến thành thời gian bằng 0 hoặc lấy trung bình chỉ người thành công rồi khẳng định toàn cohort nhanh.

Nếu mục tiêu là “thời gian tới conversion” trên tất cả eligible users, cần cân nhắc **time-to-event/survival analysis**, kiểm duyệt phải và các giả định phù hợp thay vì chỉ các histogram trong người đã thành công.

## 27. Khi nào nên thay một funnel bằng nhiều funnel nhỏ?

Một đường đi tuyến tính chỉ là cách mô tả phù hợp khi các bước **có tính bắt buộc và nhất quán**. Nếu sản phẩm có nhiều bề mặt:

~~~mermaid
flowchart TD
    E["Người đủ điều kiện"] --> A["Tìm kiếm"]
    E --> B["Danh sách đã lưu"]
    E --> C["Deep link từ thông báo"]
    A --> D["Chi tiết tin"]
    B --> D
    C --> D
    D --> F["Form liên hệ"]
    F --> G["Server contact hợp lệ"]
~~~

Ta có thể báo:

1. **Overall outcome funnel:** eligible→server contact, tất cả đường hợp lệ, **một conversion/user**.
2. **Search path funnel:** eligible→search→detail→form→success.
3. **Saved-list path funnel:** eligible→saved listing→detail→form→success.
4. **Deep-link path funnel:** eligible→notification landing→detail→form→success.

Nhưng nếu một user đi **nhiều route**, các funnel nhánh có thể **trùng người**. Không cộng số người ở các nhánh thành tổng unique users nếu không có quy tắc **first touch, primary path hoặc multi-touch attribution** được định nghĩa.

### 27.1. Phân nhánh trước hay sau entry?

Nếu route được xác định tại entry bởi nguồn traffic hợp lệ (trước hành vi), có thể dùng làm **baseline segmentation**. Nếu route do người dùng lựa chọn sau entry, so tỷ lệ route A với B là **so nhóm tự chọn**, không tự chứng minh route A tốt hơn. Hai kiểu phân khúc này có ý nghĩa nhân quả và khả năng suy rộng khác nhau.

## 28. Một mẫu khuyến nghị kinh doanh có căn cứ

Một báo cáo có thể dùng cấu trúc:

**Quan sát.** “Trong cohort giả định **1.000 người tìm thuê đủ điều kiện**, 290 người đạt ít nhất một contact server hợp lệ trong bảy ngày, tức **29% end-to-end conversion**. Tại chuyển tiếp **xem chi tiết tin→mở form**, có **500/760≈65,79%** người tiến tới form và **260/760≈34,21%** không đạt bước ấy trong cửa sổ.”

**Bối cảnh.** “Người mới có conversion đầu–cuối **20%** (120/600), người quay lại **42,5%** (170/400). Hai nhóm không được ngẫu nhiên hóa; sự khác biệt có thể phản ánh nhu cầu, kinh nghiệm và thành phần người dùng.”

**Giới hạn.** “Funnel chỉ đo **strict search path** với giả định telemetry đủ trong bộ học tập; chưa có bằng chứng cho biết người không mở form bỏ app vì UX hay vì không muốn liên hệ. Các đường deep link/saved listing cần quy tắc riêng nếu xuất hiện trong dữ liệu thật.”

**Đề xuất.** “Ưu tiên **kiểm toán độ chính xác event/timestamp/đường đi**, nghiên cứu lý do người đã xem tin không mở form, so cường độ vấn đề theo thị trường/thiết bị có đủ dữ liệu; sau đó đặt giả thuyết sản phẩm và **thử nghiệm ngẫu nhiên** nếu muốn kết luận thay đổi UI gây tăng valid contacts. Theo dõi guardrails như contact rác, lỗi gửi và trải nghiệm của người cho thuê.”

### 28.1. Đề xuất không nên dựa riêng vào “điểm rơi lớn nhất”

Một bottleneck có thể là **bước chờ suy nghĩ tự nhiên**, không phải một lỗi cần triệt tiêu. Nếu cố giảm drop-off bằng cách ép mọi người mở form, số click có thể tăng nhưng **liên hệ hợp lệ không tăng**, thậm chí chất lượng thấp hơn. Metric cuối nên luôn gắn với **giá trị thực** và guardrails, không chỉ thao tác.

## 29. Các lỗi thường gặp khi xác định bước và eligibility

| Lỗi | Điều bị hiểu sai | Cách làm đúng |
| --- | --- | --- |
| Cohort lấy từ người đã có S1 | Loại mất người đủ điều kiện nhưng chưa chạm S1 | Cohort eligibility độc lập và có mốc `t0` |
| “Người dùng” = số event | Một người nhấn 5 lần thành 5 người | Chọn unit, dedupe theo `user_id` |
| Lấy tỷ lệ S3/S0 gọi là S2→S3 | Tráo mẫu số | Ghi `C_3=N_3/N_0` và `c_3=N_3/N_2` |
| Thay 29% bằng 58% rồi nói cải thiện | `290/1000` khác `290/500` | Đặt tên metric và cohort đầy đủ |
| Event hiện diện bất kể thứ tự = strict funnel | Có thể form trước detail | Áp chuỗi timestamp hợp lệ |
| Chọn `MIN` riêng từng event type | Có thể bỏ một chuỗi hợp lệ sau thao tác lặp | Earliest **feasible** event sau stage trước |
| Đếm mọi contact click như server success | Click không chứng minh yêu cầu hợp lệ | S5 từ server với event contract |
| Một user qua nhiều route vẫn cộng thẳng nhánh | Double count người | Quy tắc attribution và distinct cohort |
| Cửa sổ khác nhau theo bước mà không báo | Phép tích các tỷ lệ không cùng cohort | Một window/logic xuyên suốt hoặc đặt metric riêng |
| Coi người mới vào hôm qua là chưa chuyển đổi | Right censoring | `PENDING`, matured cohort hoặc survival model |
| Coi missing event là VERIFIED_FALSE | Thiếu tracking ≠ bỏ bước | Coverage QA và trạng thái UNKNOWN |
| Dùng `ingested_at` thay `event_time` | Chuỗi bị đảo bởi event tới muộn | Lưu và dùng cả hai với mục đích khác nhau |
| Lọc người “không hoạt động” sau can thiệp khỏi mẫu | Post-treatment selection | Eligibility trước can thiệp, ITT nếu hỏi tác động assignment |
| Segment theo số click trong kỳ rồi suy nguyên nhân | Tự chọn và mediator bias | Baseline segments, ghi exploratory |
| “New có 20%, returning 42,5%” → UX new chắc kém | Khác biệt nền không phải causal effect | Nghiên cứu composition và thử nghiệm riêng |
| Gọi 260 drop-off là 260 người bỏ app | Chỉ là không tới S3 trong 7 ngày | Nêu rõ transition và window |
| Bỏ qua bot/QA rule áp sau outcome | Selection bias từ eligibility | Quy tắc predeclared với reason codes |
| Không xét `listing_id` khi cần cùng flow | Ghép chi tiết tin A với contact tin B | Same-entity/flow constraints |
| Dùng tổng tỷ lệ theo tuần mà không xét mẫu số | Mix cohort khác nhau | Giữ unit và baseline composition |
| Không ghi metric version | Dashboard thay số sau đổi schema | Snapshot, event dictionary, version hóa |
| Vẽ 3D funnel chỉ có kích cỡ cột | Khó so độ lớn và thiếu mẫu số | Bar 2D + bảng step rates |

## 30. Bài tập thực hành

Các bài dưới đây dùng **một bộ 1.000 người đủ điều kiện** và số theo hai phân khúc ở mục 8, trừ khi câu hỏi ghi rõ tình huống phụ về timestamp, đường đi hoặc dữ liệu thiếu. **Không gộp các tình huống giả định phụ vào số liệu chính**. Hãy làm trước khi đọc đáp án.

### Bài 1 — Xác định đơn vị và entry

Viết `unit`, `t0`, cửa sổ outcome và định nghĩa success của funnel chính. Vì sao `contact_submit_clicked` không phù hợp làm success nếu câu hỏi kinh doanh là “liên hệ hợp lệ”?

### Bài 2 — Kiểm tra eligibility

Có 1.120 candidate records. Loại 40 bản ghi lặp, 50 bot/test và 30 thị trường không hỗ trợ theo quy tắc không chồng lấn, xác định trước. Còn bao nhiêu người đủ điều kiện? Vì sao **không được** loại thêm người chỉ vì họ chưa xem kết quả tìm kiếm?

### Bài 3 — Mẫu số S0 tới S5

Từ tổng `(1000,920,760,500,340,290)`, tính tỷ lệ tích lũy của S2, S3 và S5 trên mọi người đủ điều kiện. Viết rõ tử số/mẫu số.

### Bài 4 — Tỷ lệ chuyển bước

Tính tỷ lệ S1→S2, S2→S3, S3→S4 và S4→S5. Đặt tên cho tử số/mẫu số của mỗi phép tính.

### Bài 5 — Drop-off count và drop-off rate

Tính số người và tỷ lệ **không tiếp tục** ở S1→S2 và S3→S4. Vì sao hai transition đều mất **160 người** mà tỷ lệ khác nhau?

### Bài 6 — Tích tỷ lệ điều kiện

Chứng minh bằng số rằng tích tỷ lệ S0→S1→S2→S3→S4→S5 bằng `290/1000`. Điều kiện nào phải giữ để đẳng thức này có ý nghĩa trong một báo cáo thực?

### Bài 7 — Đổi cohort nhưng gọi “uplift”

Một đồng nghiệp nói: “Conversion tăng từ **29%** lên **58%** khi đo người đã mở form, sản phẩm đã cải thiện gấp đôi.” Hãy giải thích sai lầm và viết lại hai metric đúng.

### Bài 8 — Chọn loại funnel

Người dùng có thể mở tin từ deep link, không qua search. Khi nào dùng strict search funnel, khi nào dùng eligible→server-success outcome, và khi nào cần branching funnel?

### Bài 9 — Lặp event và thứ tự

Người U77 có form-open 09:00, detail 09:05, form-open 09:08, submit 09:10, server success 09:12. Nếu S1 đã xảy ra trước đó, bước S2→S3→S4→S5 có thể hợp lệ không? Tại sao `MIN(form_open_time)` của toàn kỳ không đủ?

### Bài 10 — Quy tắc cửa sổ

`t0` là **01/07/2026 00:00 UTC**, cửa sổ `[t0,t0+7d)`. Một event xảy ra **07/07/2026 23:59 UTC** có được tính không? Event lúc **08/07/2026 00:00 UTC** thì sao? Vì sao cần định nghĩa rõ dấu ngoặc?

### Bài 11 — Phân khúc baseline

Tính conversion đầu–cuối của `new` (N=600, success=120) và `returning` (N=400, success=170). Chênh lệch theo điểm phần trăm là bao nhiêu? Có chứng minh “returning gây chuyển đổi cao hơn” không?

### Bài 12 — Phân khúc hậu entry

Một người phân tích chỉ giữ người có ≥3 lần xem tin **sau `t0`** để so hiệu ứng UI A/B, rồi gọi đó là “cohort ngẫu nhiên”. Nêu nguy cơ và cách báo cáo hợp lý.

### Bài 13 — Missing event và right censoring

Người U50 mới đủ điều kiện hôm qua, chưa có S5; người U51 đã đủ bảy ngày nhưng SDK không instrument S3 ở phiên bản app của họ. Có được gọi cả hai là “drop-off” ở S3/S5 không? Cần lưu trạng thái gì?

### Bài 14 — Tối ưu điểm rơi bằng phép chiếu

Nếu transition S2→S3 tăng **5 điểm phần trăm** trên 760 người, giữ nguyên mọi tỷ lệ downstream, bao nhiêu open bổ sung kỳ vọng? Với tỷ lệ từ open→server success **290/500**, dự báo thêm bao nhiêu success? Vì sao đây chưa là causal uplift?

### Bài 15 — Khóa cùng thực thể

Người U20 xem tin A (S2), sau đó mở form của tin B (S3) và gửi tin B (S4/S5). Nếu funnel yêu cầu **cùng một listing_id xuyên suốt**, có được tính U20 hoàn tất S2→S5 không? Cần thêm khóa nào vào xử lý event?

### Bài 16 — Biểu đồ funnel đúng

Bạn phải làm một dashboard có đủ quy mô cohort, tỷ lệ tích lũy và tỷ lệ chuyển bước. Hãy chọn một hình chính, một bảng phụ và ba cảnh báo metadata giúp người quản lý không nhầm mẫu số.

### Bài 17 — Báo cáo quản lý

Viết **4–6 câu** tóm tắt cỡ mẫu, end-to-end, bottleneck, phân khúc, giới hạn mô tả và bước tiếp theo. Không dùng “người dùng rời app vì form” như một kết luận đã chứng minh.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** Unit là **một `user_id` duy nhất** tại lần đầu đủ điều kiện, `t0` là thời điểm eligibility đã xác minh, window **`[t0,t0+7 ngày)`**. Success là **≥1 `valid_contact_confirmed` từ server** trong cửa sổ và, đối với strict funnel, theo chuỗi S1→S5. `contact_submit_clicked` chỉ là hành động phía client; server có thể từ chối hoặc thất bại.

**Bài 2:** `1120-40-50-30=1000` người đủ điều kiện. Việc chưa có S1 là **hành vi sau entry**, không phải điều kiện predeclared; xóa người chưa xem kết quả sẽ thay mẫu số từ 1.000 sang 920 và không trả lời cùng câu hỏi.

**Bài 3:** S2/S0 `760/1000=76\%`; S3/S0 `500/1000=50\%`; S5/S0 `290/1000=29\%`. Đây là **cumulative completion** từ eligibility.

**Bài 4:** S1→S2 `760/920≈82,61\%`; S2→S3 `500/760≈65,79\%`; S3→S4 `340/500=68\%`; S4→S5 `290/340≈85,29\%`. Mẫu số mỗi transition là số người **đã đạt stage trước theo cùng chuỗi strict**.

**Bài 5:** S1→S2 thiếu `920-760=160`, drop-off `160/920≈17,39\%`. S3→S4 thiếu `500-340=160`, drop-off `160/500=32\%`. Số mất bằng nhau nhưng denominator khác, nên tỷ lệ khác.

**Bài 6:** `(920/1000)×(760/920)×(500/760)×(340/500)×(290/340)=290/1000=0,29`. Cần **cùng cohort, một unit, cùng cửa sổ và tính lồng nhau của strict stage completion**; không trộn event count, session count và người dùng.

**Bài 7:** `290/1000=29\%` là conversion trong **mọi người eligible**; `290/500=58\%` là conversion trong **người đã đạt S3 form-open**. Không có thay đổi sản phẩm nào được quan sát từ phép đổi mẫu số; không gọi 29→58 là uplift.

**Bài 8:** Strict search funnel phù hợp để xem hiệu suất **đường search theo thứ tự** khi các bước được xác minh. Eligible→server-success phù hợp cho **conversion tổng quát** khi có nhiều đường hợp lệ. Branching funnel giúp phân biệt search, saved listing, deep link; cần khóa và quy tắc để không đếm trùng người giữa nhánh.

**Bài 9:** Có thể hợp lệ nếu S1 trước detail và chọn **detail 09:05 → form 09:08 → submit 09:10 → success 09:12**. `MIN(form_open_time)=09:00` xảy ra trước detail nên không phải form-open hợp lệ của chuỗi; phải lấy **earliest feasible after previous stage**.

**Bài 10:** Event **07/07 23:59 UTC** nằm trong cửa sổ, **được tính** nếu thỏa chuỗi; event **08/07 00:00 UTC** là đúng mốc kết thúc **không được tính** do khoảng `[t0,t0+7d)` đóng bên trái/mở bên phải. Việc ghi dấu ngoặc và timezone giúp tránh đếm biên khác nhau.

**Bài 11:** `120/600=20\%` new, `170/400=42,5\%` returning; chênh returning−new **+22,5 điểm phần trăm**. Không phải hiệu ứng nhân quả vì phân khúc có đặc điểm nền khác và không được randomize.

**Bài 12:** Số lượt xem sau `t0` có thể bị giao diện A/B ảnh hưởng và liên quan động lực người dùng; lọc theo đó gây **post-treatment selection**. Primary nên giữ cohort eligible/assigned theo thiết kế, dùng funnel chỉ làm phân tích chẩn đoán có nhãn và cân nhắc triggered design nếu đã xác định trước/được bảo vệ.

**Bài 13:** **Không** tự gán 0. U50 là **PENDING_WINDOW** vì chưa đủ thời gian; U51 là **UNKNOWN_NOT_INSTRUMENTED** ở stage S3, có thể vẫn hoàn tất thực tế. Cần QA coverage/version và hoàn tất follow-up trước khi tính tỷ lệ thất bại.

**Bài 14:** `760×0,05=38` form-opens bổ sung kỳ vọng; `38×290/500=38×0,58≈22,04` server contacts bổ sung, tức khoảng **+2,2 điểm phần trăm trên 1.000 người** nếu mọi thứ khác giữ nguyên. Người newly induced có thể khác người tự mở form, chưa có randomization, không được coi là causal uplift.

**Bài 15:** **Không** tự coi là đường cùng tin. Nếu yêu cầu tất cả stage thuộc một tin, phải áp **`listing_id` và/hoặc `flow_id`** xuyên suốt, còn event ở tin B không được ghép với S2 của tin A. Có thể định nghĩa funnel user-level lỏng hơn riêng, nhưng phải ghi đúng.

**Bài 16:** Một **bar ngang 2D** từ 0 cho S0→S5 counts/tỷ lệ tích lũy, một bảng **n_before/n_after/transition_rate/drop_count** cho năm chuyển tiếp; metadata ít nhất gồm **cohort eligibility và unit**, **cửa sổ 7 ngày/t0**, **strict ordering và tracking completeness**. Ghi rõ 29% end-to-end khác 65,79% S2→S3.

**Bài 17:** Ví dụ: “Trong **1.000 người tìm thuê đủ điều kiện** của dữ liệu giả định, **290 người (29%)** đạt liên hệ hợp lệ qua strict funnel trong bảy ngày. Bước **xem tin→mở form** có tỷ lệ tiến **500/760≈65,79%** và **260 người** chưa tiếp tục trong cửa sổ, là một vị trí nên điều tra. Conversion của người mới là **20%**, người quay lại **42,5%**, nhưng hai phân khúc có nền khác nhau. Bộ ví dụ giả định tracking hoàn chỉnh và mọi success đi theo tuyến search; với dữ liệu thật cần kiểm tra đường thay thế và missingness. Đề xuất audit event, nghiên cứu lý do chuyển bước thấp và thử nghiệm thay đổi UI nếu muốn xác nhận tác động tới valid contacts.”

</details>

## 31. Checklist trước khi khóa funnel specification

- [ ] **Câu hỏi kinh doanh** được ghi rõ: đo conversion từ đâu, outcome gì, dùng để quyết định gì?
- [ ] **Unit** là user/session/journey/account/order, không trộn với event counts.
- [ ] **Candidate source, eligibility, exclusions và reason codes** xác định trước hành vi muốn giải thích.
- [ ] **`t0`** có một định nghĩa nhất quán theo từng đơn vị.
- [ ] **Cửa sổ thời gian** nêu rõ `[t0,t0+7d)`, timezone, `data_as_of` và policy late events.
- [ ] Cohort có **một dòng mỗi unit** theo quy tắc first eligible/first activation đã chốt.
- [ ] Có **event contract** cho từng bước: tên, trigger, schema, version và nguồn.
- [ ] Các bước là **cơ hội thực sự có thể đạt**, không đưa event không instrument vào strict funnel mà coi thiếu là bỏ cuộc.
- [ ] Chốt **strict order, any-order, branching hoặc first-to-last outcome** theo đúng câu hỏi.
- [ ] Với strict order, chọn **earliest feasible event after previous stage**, không `MIN` độc lập toàn kỳ.
- [ ] Với bước liên quan một đối tượng/tin/yêu cầu, có **`listing_id`/`flow_id`/`request_id`** phù hợp.
- [ ] **Repeat events** và **retry duplicates** được xử lý tách biệt.
- [ ] Đã đối soát stage counts **không tăng** trong cùng một strict cohort.
- [ ] Đã đối soát **tổng drop count = N0−N_final**.
- [ ] Tỷ lệ **chuyển bước** dùng `N_j/N_{j-1}`; tỷ lệ **tích lũy** dùng `N_j/N_0`.
- [ ] **End-to-end success** dựa trên outcome nghiệp vụ đúng nguồn, không chỉ một click.
- [ ] Ghi rõ **ngoài đường strict** nếu có deep link/saved listing, không tự xóa server success khỏi overall outcome.
- [ ] Có trạng thái **REACHED/VERIFIED_NOT_REACHED/UNKNOWN/PENDING**; không coi thiếu dữ liệu thành thất bại.
- [ ] Tỷ lệ tracking coverage và server outcome completeness được kiểm tra theo phiên bản/thiết bị.
- [ ] Cohort chưa đủ tuổi không bị tự gán **Y=0** hoặc loại bỏ không giải thích.
- [ ] Baseline segments được đo **trước `t0`**, và khác biệt nhóm không bị đọc thành nhân quả.
- [ ] Trong A/B, primary outcome theo **assignment và eligibility đã chốt**, funnel stage chỉ hỗ trợ chẩn đoán nếu không có kế hoạch causal riêng.
- [ ] Đã xem **cỡ mẫu, uncertainty, traffic mix, guardrails và cơ hội cải thiện** trước khi đề xuất sửa bottleneck.
- [ ] Biểu đồ ghi **số người, mẫu số, % theo bước hay theo entry**, đơn vị và cửa sổ.
- [ ] Không tuyên bố “người bỏ app vì form” chỉ vì không thấy event form-open.
- [ ] Lưu `funnel_id`, `metric_version`, `analysis_id`, snapshot và người phê duyệt định nghĩa để tái lập.
- [ ] Tôn trọng **quyền thu thập dữ liệu, consent, minimization và giới hạn liên kết danh tính**.

## 32. Ghi nhớ

**Funnel không bắt đầu từ biểu đồ mà bắt đầu từ định nghĩa.** Phải chốt rõ **ai đủ điều kiện**, họ vào cohort ở thời điểm nào, **đơn vị** được đếm là gì, có bao nhiêu bước, từng event nghĩa gì, thứ tự và cửa sổ thời gian ra sao. Khi đó mới có thể phân biệt **tỷ lệ chuyển bước**, **tỷ lệ tích lũy** và **chuyển đổi đầu–cuối** mà không đánh tráo mẫu số.

Trong bộ dữ liệu học tập, **1.000 người** đủ điều kiện tại `t0`, lần lượt có **920 → 760 → 500 → 340 → 290** người đạt năm bước theo thứ tự. End-to-end conversion là **290/1.000=29%**. Bước **xem tin→mở form** có conversion **500/760≈65,79%** và **260 người** chưa đi tiếp trong bảy ngày. Đổi mẫu số sang chỉ người mở form cho `290/500=58%`, nhưng **đó là câu hỏi khác**, không phải sản phẩm tự cải thiện. Người mới có **20%** và người quay lại **42,5%**; khác biệt ấy chỉ mô tả các cohort không ngẫu nhiên.

Quy trình thực hành của **DATA_ANALYTICS** là **câu hỏi kinh doanh → eligibility và unit → `t0`, cửa sổ và maturity → event contract → quy tắc strict/branching → QA sự kiện và missingness → tính đúng từng mẫu số → khám phá bottleneck → đánh giá giả định/độ bất định → khuyến nghị kiểm chứng bằng thử nghiệm khi cần nhân quả**. Một funnel có ích phải giúp người đọc thấy **điều dữ liệu chứng minh, điều còn không biết và quyết định nào cần bằng chứng bổ sung**.
