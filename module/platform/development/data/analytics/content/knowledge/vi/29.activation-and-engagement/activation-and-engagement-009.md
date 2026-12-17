# Tách mức độ sử dụng theo tần suất, số hành động và số ngày hoạt động

> **Nguyên tắc chính:** Không thể đánh giá “người dùng tương tác nhiều” chỉ bằng một số đếm event. Một người mở ứng dụng **nhiều phiên**, một người thực hiện **nhiều hành động trong một phiên**, và một người **quay lại nhiều ngày khác nhau** có ba kiểu sử dụng khác nhau. Cần tách **tần suất truy cập (sessions/visits)**, **khối lượng hành động có ý nghĩa (meaningful actions)** và **số ngày hoạt động phân biệt (distinct active days)**, rồi luôn ghi rõ **đơn vị, thời gian, mẫu số và quy tắc hoạt động**.

Bài thuộc chương **Kích hoạt và tương tác** của module **DATA_ANALYTICS**. Mục tiêu của module là chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Phân tách đúng ba chiều sử dụng là nền tảng để theo dõi hành vi, tìm phân khúc cần hỗ trợ, đánh giá trải nghiệm và tránh đưa ra quyết định chỉ từ một chỉ số “engagement” mơ hồ.

**Sau bài này, bạn có thể:**

1. Viết định nghĩa vận hành của **số phiên**, **số hành động**, **số ngày hoạt động** và tỷ lệ người dùng hoạt động.
2. Phân biệt chỉ số **trên người đủ điều kiện**, **trên người đã hoạt động**, **trên phiên** và **trên ngày có hoạt động**.
3. Phân tích một bộ số liệu tự chứa gồm **8 người dùng, 7 ngày, 26 người–ngày có hoạt động, 31 phiên và 132 hành động**.
4. Giải thích tại sao hai người có cùng tổng hành động vẫn có **nhịp quay lại** khác nhau.
5. Xây phân khúc đa chiều mà không đánh đồng “ít ngày nhưng dồn nhiều hành động” với “đều đặn mỗi ngày”.
6. Tránh lỗi đếm retry/heartbeat, inner join bỏ người không hoạt động, lệch múi giờ, chưa đủ cửa sổ theo dõi và chỉ số điều kiện hóa hậu can thiệp.
7. Tái tạo kết quả bằng **Python/pandas**, **R**, **SQL** và diễn giải bằng biểu đồ phù hợp.

Toàn bộ người dùng, phiên và con số bên dưới là **giả định để thực hành**, không phải thông tin thực tế của một công ty. Các ví dụ A/B về sau là **thí nghiệm độc lập**, không cộng dữ liệu vào bộ 8 người dùng.

## 1. Chỉ một từ “engagement” không đủ cho quyết định

Một nhóm sản phẩm cho thuê có thể hỏi:

> “Tuần này người dùng dùng ứng dụng nhiều hơn chưa? Chúng ta nên cải thiện onboarding, đề xuất listing hay quy trình booking?”

Ba người dùng có thể có cùng 20 hành động trong tuần, nhưng:

- Người A thực hiện 20 hành động trong **một phiên, một ngày** để tìm nhà rồi thôi.
- Người B thực hiện 20 hành động qua **bốn phiên, bốn ngày** để so nhiều listing.
- Người C thực hiện 20 hành động qua **mười phiên, bảy ngày**, có thể đang tạo thói quen quay lại hoặc gặp trở ngại cần mở ứng dụng nhiều lần.

Nếu chỉ báo **20 actions/user**, cả ba trông như nhau. Nhưng quyết định phù hợp có thể rất khác: giảm ma sát checkout cho A, hỗ trợ lưu và so sánh listing cho B, cải thiện điều hướng hoặc kiểm tra lỗi cho C.

### 1.1. Một chỉ số có thể phản ánh nhiều cơ chế

Số lần quay lại cao **không luôn tốt**. Người thuê có thể phải mở lại 10 lần vì trang thanh toán lỗi. Nhiều lần click **không luôn có giá trị** nếu người dùng bị buộc phải nhấn đi nhấn lại. Số ngày hoạt động cao **không nhất thiết là retention bền vững** nếu cả bảy ngày thuộc một chiến dịch đẩy thông báo đặc biệt.

Vì vậy, ba chiều đo là **mô tả hành vi**. Muốn nói hành vi có ích cần đặt cạnh **hành động giá trị, kết quả kinh doanh, mức độ hài lòng và guardrails**.

### 1.2. Phân biệt activation và engagement

- **Activation:** người dùng đạt một mốc *first-value* được định nghĩa trước, ví dụ lần đầu lưu listing phù hợp hoặc gửi một yêu cầu đặt chỗ hợp lệ trong vòng bảy ngày kể từ signup. Đó là câu hỏi **đã chạm tới giá trị ban đầu chưa?**
- **Engagement:** tần suất và cách người dùng tiếp tục sử dụng sau khi đủ điều kiện quan sát. Đó là câu hỏi **sử dụng bao nhiêu, vào những ngày nào, bằng hành động gì?**
- **Retention:** người dùng có quay lại trong một kỳ tương lai đã định, ví dụ active ở tuần thứ tư sau signup. Đó là câu hỏi **có tiếp tục hiện diện ở mốc sau không?**

Một người có 7 active days trong tuần đầu không tự được coi là D7 retention, vì **D7 retention** cần định nghĩa mốc/ngày thứ bảy và cohort cụ thể. Cũng không thể suy người đó đã activation nếu họ chưa thực hiện hành động tạo giá trị đã định.

## 2. Tách ba chiều đo thành ba định nghĩa không chồng lấp

Trong bài, ta dùng **cửa sổ bảy ngày cố định**, bắt đầu 00:00 ngày 01/12/2026 và kết thúc trước 00:00 ngày 08/12/2026, theo múi giờ **Asia/Ho_Chi_Minh**:

\[
W=[2026\text{-}12\text{-}01\ 00{:}00,\;
2026\text{-}12\text{-}08\ 00{:}00).
\]

Đơn vị phân tích primary là **người dùng đủ điều kiện trong toàn cửa sổ**, gồm cả người không dùng ứng dụng. Mỗi người có thể đóng góp nhiều phiên, nhiều hành động và nhiều ngày.

| Chiều sử dụng | Định nghĩa trong bài | Cách tính theo người `u` | Câu hỏi trả lời |
|---|---|---|---|
| **Tần suất truy cập** (*frequency*) | Số **session hợp lệ** trong 7 ngày | `S_u=\operatorname{COUNT DISTINCT}(session\_id)` | Người dùng mở/tiếp tục một phiên sử dụng bao nhiêu lần? |
| **Khối lượng hành động** (*action volume*) | Số **meaningful actions** logic được ghi nhận, sau dedup | `A_u=\operatorname{COUNT}(action\_id\ \text{duy nhất})` | Người dùng thực hiện bao nhiêu thao tác có ý nghĩa? |
| **Số ngày hoạt động** (*active days*) | Số **ngày địa phương phân biệt** có ít nhất một meaningful action | `D_u=\operatorname{COUNT DISTINCT}(local\_date)` | Người dùng xuất hiện ở bao nhiêu ngày khác nhau? |

**Lưu ý về thuật ngữ:** “Frequency” trong nhiều công ty cũng có thể chỉ số lần action/tuần, số ngày active/tuần hoặc số tuần quay lại. Để ba chiều **không đếm trùng khái niệm**, bài này **quy ước rõ frequency = số phiên trong bảy ngày**. Nếu dùng định nghĩa khác, phải đổi tên metric và hợp đồng dữ liệu, không chỉ giữ nhãn “frequency”.

### 2.1. Hành động nào đủ để gọi một ngày là active?

Trong ví dụ, **meaningful action** có thể gồm:

- `listing_opened` do người dùng chủ động xem chi tiết;
- `listing_saved`;
- `availability_checked` do người dùng thực hiện;
- `booking_request_submitted`;
- `message_sent` tới chủ nhà, hoặc một tương tác được xác minh tương tự.

**Không tự mặc định** `app_heartbeat`, `background_sync`, `push_delivered`, `auto_refresh` hoặc một lần retry là “người dùng hoạt động”. Một màn hình chỉ được render tự động cũng có thể không thể hiện tương tác chủ động.

Danh sách sự kiện này phải được thống nhất với product team và version hóa. **Hành động có ý nghĩa** không tự đồng nghĩa **hành động giá trị cao**: một tin nhắn được gửi chưa chắc tạo ra booking hợp lệ.

### 2.2. Session được xác định thế nào?

Trong hệ thống thật, `session_id` có thể do SDK hoặc backend cấp. Nếu phải sessionize từ event log, có thể định nghĩa **phiên mới sau hơn 30 phút không có tương tác**, sau logout, hoặc theo policy khác. Khi đó cần ghi rõ:

- session boundary;
- cách xử lý nhiều tab/thiết bị;
- liệu session qua nửa đêm có được chia ngày không;
- session có ít nhất một meaningful action hay chỉ cần screen open;
- source và version của `session_id`.

**Giả định riêng của bộ số liệu bài này:** mỗi session bắt đầu và kết thúc **trong cùng một ngày địa phương**, có **ít nhất một meaningful action**, và không lặp session ID trong cùng user-day. Nhờ đó:

\[
0\le D_u\le S_u\le A_u
\]

đúng **cho dữ liệu minh họa**. Trong production, một session kéo qua nửa đêm có thể tạo activity ở **hai ngày** trong khi vẫn là **một session**; khi đó bất đẳng thức `D_u\le S_u` không còn là định luật. Không áp assert này cho mọi bộ dữ liệu.

## 3. Đơn vị, mẫu số và cửa sổ theo dõi

Trước khi tính tổng, lập **metric contract**:

| Thành phần | Quy ước trong ví dụ | Kiểm tra |
|---|---|---|
| Quần thể | 8 user `u01`–`u08` đủ điều kiện từ trước ngày 01/12 | Có đủ danh sách kể cả người không tạo event |
| Kỳ | Bảy ngày địa phương từ 01/12 đến hết 07/12/2026 | Khoảng nửa mở `[start,end)`, không lấy data 08/12 |
| Grain bảng nguồn minh họa | Một dòng **user_id × local_day** có activity | Không có cặp khóa trùng |
| Session count | Sessions hợp lệ, mỗi session có meaningful action | Không nhân đôi do page events hoặc retry |
| Action count | Hành động logic sau dedup, không tính heartbeat | Cùng taxonomy giữa người/nhóm |
| Active day | Ngày có ≥1 meaningful action | Ngày có zero action không được gọi active |
| Ngày đủ kỳ | Tất cả user được quan sát đủ cả bảy ngày | Không nhầm missing/unmatured với zero |
| Timezone | `Asia/Ho_Chi_Minh` cho mọi ngày | Timestamp parse UTC → chuyển local trước lấy date |
| Denominator primary | **8 user đủ điều kiện**, không chỉ 7 active | Giữ người `u06` có kết quả 0 |

**Khác biệt đặc biệt quan trọng:** bảng giao dịch/event thường chỉ có **người đã tương tác**. Nếu dùng bảng ấy làm population, `u06` biến mất và mọi chỉ số bình quân trên user bị **tăng giả**. Cần có bảng eligible users độc lập làm **spine**, rồi **left join** các tổng từ bảng hoạt động.

## 4. Dữ liệu giả định: 26 người–ngày có tương tác

Bảng này đã được tổng hợp ở grain **user × ngày địa phương**. Cột `sessions` và `actions` được tính từ ID đã khử trùng và event taxonomy nhất quán. Ngày `D1` tương ứng **01/12**, `D7` tương ứng **07/12**.

| User | Ngày | Sessions | Meaningful actions |
|---|---|---:|---:|
| **u01** | D1 | 1 | 6 |
| u01 | D2 | 1 | 5 |
| u01 | D3 | 2 | 10 |
| u01 | D4 | 1 | 4 |
| u01 | D5 | 2 | 8 |
| u01 | D6 | 1 | 7 |
| u01 | D7 | 1 | 5 |
| **u02** | D1 | 1 | 12 |
| u02 | D7 | 1 | 8 |
| **u03** | D1 | 1 | 4 |
| u03 | D3 | 1 | 4 |
| u03 | D5 | 1 | 3 |
| u03 | D7 | 1 | 3 |
| **u04** | D2 | 3 | 15 |
| u04 | D3 | 2 | 10 |
| **u05** | D4 | 1 | 2 |
| **u07** | D2 | 1 | 3 |
| u07 | D4 | 1 | 4 |
| u07 | D6 | 1 | 5 |
| **u08** | D1 | 1 | 2 |
| u08 | D2 | 1 | 2 |
| u08 | D3 | 1 | 2 |
| u08 | D4 | 1 | 2 |
| u08 | D5 | 1 | 2 |
| u08 | D6 | 1 | 2 |
| u08 | D7 | 1 | 2 |

**Người `u06` đủ điều kiện nhưng không có hành động hợp lệ trong bảy ngày**, vì vậy **không có dòng** trong bảng hoạt động. Người đó phải xuất hiện ở bảng kết quả sau khi left join, với `sessions=0`, `actions=0`, `active_days=0`.

### 4.1. Vì sao chỉ có 26 dòng?

Số **user–days có activity**:

\[
7+2+4+2+1+0+3+7=\boxed{26}.
\]

**Không phải 26 người dùng** và không phải 26 session: một người có thể ở nhiều ngày, một ngày có thể chứa nhiều phiên.

### 4.2. Kiểm tra tính nhất quán đơn giản

Trong từng dòng ví dụ:

\[
sessions_{u,d}\ge1,\qquad
actions_{u,d}\ge sessions_{u,d}.
\]

Vì mỗi session trong dữ liệu giả định có ít nhất một hành động thuộc taxonomy và không kéo sang ngày khác. Một dòng như `sessions=3,actions=1` sẽ vi phạm **giả định dựng ví dụ**, nhưng **không luôn là lỗi trong hệ thống thực** nếu session không cần meaningful action.

Đừng dùng một giả định cục bộ làm quy tắc dữ liệu phổ quát.

## 5. Tổng hợp về một dòng trên mỗi eligible user

Sau khi gom theo user và **left join** với danh sách tám người đủ điều kiện:

| User | Active days `D_u` | Sessions `S_u` | Actions `A_u` | Actions/session |
|---|---:|---:|---:|---:|
| u01 | **7** | **9** | **45** | **5,00** |
| u02 | **2** | **2** | **20** | **10,00** |
| u03 | **4** | **4** | **14** | **3,50** |
| u04 | **2** | **5** | **25** | **5,00** |
| u05 | **1** | **1** | **2** | **2,00** |
| u06 | **0** | **0** | **0** | **Không xác định** |
| u07 | **3** | **3** | **12** | **4,00** |
| u08 | **7** | **7** | **14** | **2,00** |
| **Tổng** | **26 người–ngày** | **31 phiên** | **132 hành động** | **132/31≈4,26** |

Ví dụ người `u01`:

\[
\begin{aligned}
D_{u01}&=7,\\
S_{u01}&=1+1+2+1+2+1+1=9,\\
A_{u01}&=6+5+10+4+8+7+5=45.
\end{aligned}
\]

\[
actions\_per\_session_{u01}=\frac{45}{9}=5.
\]

Người `u06` có `S=0`, nên `A/S=0/0` là **không xác định**, không phải 0. Có thể dùng `NULL/NA` cho ratio và vẫn giữ người đó ở các metric **đếm trên eligible user**.

### 5.1. Tần suất, hành động và ngày hoạt động không cộng trực tiếp

Ba cột dùng **ba đơn vị khác nhau**:

- Sessions: số **phiên**.
- Actions: số **hành động logic**.
- Active days: số **ngày phân biệt**.

Không thể viết “mức engagement = sessions + actions + active_days” rồi diễn giải như một đơn vị đo tự nhiên. Một composite score đòi hỏi chuẩn hóa, trọng số, phân tích độ nhạy và bằng chứng score dự báo/giúp quyết định; nó không thay thế báo cáo ba thành phần gốc.

## 6. Đọc các tổng đúng mẫu số

Với tám eligible users, bảy người hoạt động ít nhất một ngày:

\[
N_{\mathrm{eligible}}=8,\qquad
N_{\mathrm{active}}=7.
\]

### 6.1. Active-user rate trong kỳ

\[
\text{7-day active-user rate}
=\frac{7}{8}
=\boxed{87{,}5\%}.
\]

Mẫu số gồm **u06**, dù user không có dòng hoạt động.

### 6.2. Sessions và actions trên eligible user

\[
\overline S_{\mathrm{eligible}}
=\frac{\sum_u S_u}{8}
=\frac{31}{8}
=\boxed{3{,}875\text{ phiên/user/7 ngày}}.
\]

\[
\overline A_{\mathrm{eligible}}
=\frac{\sum_u A_u}{8}
=\frac{132}{8}
=\boxed{16{,}5\text{ hành động/user/7 ngày}}.
\]

### 6.3. Số ngày hoạt động trên eligible user

\[
\overline D_{\mathrm{eligible}}
=\frac{\sum_u D_u}{8}
=\frac{26}{8}
=\boxed{3{,}25\text{ active days/user/7 ngày}}.
\]

Tỷ phần các **cơ hội người–ngày** có tương tác trong cohort đủ kỳ là:

\[
\frac{26}{8\times7}
=\frac{26}{56}
\approx\boxed{46{,}43\%}.
\]

Đây là tỷ phần **user–days active trên mọi user–days đủ quan sát**, không phải DAU/WAU và cũng không phải 7-day active-user rate.

### 6.4. Metrics chỉ trên người hoạt động là một câu hỏi khác

Nếu chỉ chọn bảy active users:

\[
\overline S_{\mathrm{active}}
=\frac{31}{7}
\approx\boxed{4{,}43\text{ phiên/active user}},
\]

\[
\overline A_{\mathrm{active}}
=\frac{132}{7}
\approx\boxed{18{,}86\text{ hành động/active user}},
\]

\[
\overline D_{\mathrm{active}}
=\frac{26}{7}
\approx\boxed{3{,}71\text{ ngày/active user}}.
\]

Những số này **không sai**, nhưng có mẫu số **khác**. Khi báo cáo, phải ghi rõ “per eligible user” hay “per active user”. Nếu khả năng trở thành active thay đổi, giá trị trung bình **có điều kiện trên active** cũng đổi thành phần mẫu.

### 6.5. Trung bình tỷ số và tỷ số của tổng không bằng nhau

Tỷ số tổng:

\[
\frac{\sum_u A_u}{\sum_u S_u}
=\frac{132}{31}
\approx\boxed{4{,}26\text{ actions/session}}.
\]

Trung bình các tỷ số `A_u/S_u` của **bảy người có phiên**:

\[
\frac{5+10+3{,}5+5+2+4+2}{7}
=\frac{31{,}5}{7}
=\boxed{4{,}5}.
\]

**4,26 actions/session** đặt trọng số theo **số phiên**; **4,50** đặt trọng số **mỗi active user bằng nhau**. Không thể gọi cả hai là “trung bình mỗi phiên” mà không chỉ rõ định nghĩa. `u06` có tỷ số không xác định, nên không được tự điền `0` để làm thay đổi giá trị trung bình tỷ số.

## 7. DAU, WAU và “stickiness” không thay cho ba chiều

DAU (daily active users) theo ngày, trên **cùng danh sách eligible users**:

| Ngày | Active users | Số lượng DAU |
|---|---|---:|
| D1 | u01, u02, u03, u08 | **4** |
| D2 | u01, u04, u07, u08 | **4** |
| D3 | u01, u03, u04, u08 | **4** |
| D4 | u01, u05, u07, u08 | **4** |
| D5 | u01, u03, u08 | **3** |
| D6 | u01, u07, u08 | **3** |
| D7 | u01, u02, u03, u08 | **4** |
| **Tổng DAU qua bảy ngày** | **Lượt user–day** | **26** |

WAU (weekly active users) trên tuần này là **7**, vì `u01,u02,u03,u04,u05,u07,u08` hoạt động ít nhất một ngày.

DAU trung bình:

\[
\overline{DAU}=\frac{4+4+4+4+3+3+4}{7}
=\frac{26}{7}\approx\boxed{3{,}71}.
\]

Một biến thể **weekly stickiness** với cohort/cửa sổ này:

\[
\frac{\overline{DAU}}{WAU}
=\frac{26/7}{7}
=\frac{26}{49}
\approx\boxed{53{,}06\%}.
\]

Đẳng thức tương đương:

\[
\frac{\text{active days trung bình của một WAU}}{7}
=\frac{26/7}{7}\approx53{,}06\%.
\]

**Không nhầm** `53,06\%` với `46,43\%` ở mục 6.3: mẫu số của stickiness ở đây chỉ gồm **7 weekly active users**, còn tỷ lệ user–days active trên eligible tính cho **8 eligible users**.

### 7.1. “DAU/MAU” trong dashboard thực có giới hạn

DAU/MAU thường được dùng như tín hiệu stickiness, nhưng:

- DAU và MAU phải có **định nghĩa active thống nhất**.
- Chọn **một ngày cụ thể** chia cho MAU khác **DAU trung bình cả kỳ** chia cho MAU.
- 28 ngày, 30 ngày và tháng lịch có độ dài khác nhau.
- Người mới tham gia giữa kỳ có **ít cơ hội hoạt động**, nên tỷ lệ không phản ánh “thói quen” một cách thuần túy.
- Một user có 20 action trong một ngày và một user có 20 action trong 10 ngày có **khác biệt active days** dù tổng action bằng nhau.

Vì vậy, DAU/WAU/MAU nên là **lớp tổng quan**, không thay báo cáo phân phối tần suất, actions và active days theo người.

## 8. Những cặp hành vi cùng tổng nhưng khác ý nghĩa

### 8.1. Cùng bảy active days, khác độ sâu

`u01` và `u08` đều có:

\[
D=7.
\]

Nhưng:

| Chỉ số | u01 | u08 |
|---|---:|---:|
| Active days | 7 | 7 |
| Sessions | 9 | 7 |
| Actions | 45 | 14 |
| Actions/session | 5,00 | 2,00 |
| Sessions/active day | 9/7≈1,29 | 7/7=1,00 |
| Actions/active day | 45/7≈6,43 | 14/7=2,00 |

Cả hai **đều đặn hằng ngày**, nhưng `u01` có **khối lượng hành động lớn hơn**. Không thể chỉ từ số action kết luận `u01` nhận nhiều giá trị hơn: có thể đang so nhiều listing hữu ích, nhưng cũng có thể đang gặp ma sát.

### 8.2. Cùng 14 actions, khác nhịp quay lại

`u03` và `u08` đều có:

\[
A=14.
\]

Nhưng:

- `u03`: **4 active days, 4 sessions, 14 actions** → 3,5 actions/session.
- `u08`: **7 active days, 7 sessions, 14 actions** → 2 actions/session.

Nếu câu hỏi là “người dùng quay lại nhiều ngày?”, `u08` nổi bật. Nếu câu hỏi là “số tương tác trên mỗi lần mở app?”, `u03` cao hơn. **Không có một thứ tự engagement tuyệt đối** nếu chưa xác định mục tiêu kinh doanh.

### 8.3. Cùng hai active days, khác số phiên

`u02`: 2 ngày, 2 phiên, 20 actions.

`u04`: 2 ngày, 5 phiên, 25 actions.

Người `u04` có **nhiều phiên tập trung trong hai ngày**, còn `u02` có **một phiên mỗi ngày nhưng hành động sâu hơn trong mỗi phiên** (10 so với 5 actions/session). Đây có thể là các nhu cầu sản phẩm khác nhau.

### 8.4. Tổng lớn không thay cho phân phối

Trung bình actions trên eligible user là **16,5**, nhưng phân phối tám user là:

\[
(0,2,12,14,14,20,25,45)
\]

sau khi sắp xếp. Trung vị:

\[
\operatorname{median}(A_u)=\frac{14+14}{2}
=\boxed{14}.
\]

Người `u01` có **45 actions**, cao hơn nhiều người khác và đẩy mean lên. Nếu dùng một trung bình duy nhất, cần thêm **median, percentiles, tỷ lệ zero và top-heavy concentration**.

## 9. Phân khúc theo nhiều chiều, không ép thành một nhãn “tích cực”

Có thể tạo một phân khúc **mô tả** dựa trên số ngày và số hành động trong tuần, với ngưỡng minh họa đã chọn **trước khi xem kết quả triển khai**:

| Điều kiện theo thứ tự ưu tiên | Nhóm mô tả | Người dùng |
|---|---|---|
| `D=0` | **Chưa hoạt động** | u06 |
| `D\geq5` | **Quay lại thường xuyên** | u01, u08 |
| `3\leq D\leq4` | **Hoạt động nhiều ngày** | u03, u07 |
| `1\leq D\leq2` và `A\geq15` | **Tập trung hành động trong ít ngày** | u02, u04 |
| `1\leq D\leq2` và `A<15` | **Tương tác nhẹ** | u05 |

Số người mỗi nhóm: **1 + 2 + 2 + 2 + 1 = 8**.

### 9.1. Vì sao điều kiện phải có thứ tự?

`u01` có nhiều ngày và nhiều action, nhưng theo quy tắc trên ưu tiên nhóm “quay lại thường xuyên”, **không** đồng thời đếm thêm vào nhóm “tập trung ít ngày”. Phân khúc dạng **mutually exclusive** dùng để thống kê người dùng phải có thứ tự áp quy tắc hoặc mô tả rõ vùng loại trừ.

Tuy nhiên, để phân tích sâu hơn có thể dùng **nhãn nhiều chiều không độc quyền**:

- Tần suất cao hay thấp theo `S`.
- Độ sâu hành động cao hay thấp theo `A/S`.
- Độ đều đặn cao hay thấp theo `D/7`.

Với cách này, không được cộng tổng các nhãn chồng lấn như số người duy nhất.

### 9.2. Không mặc định ngưỡng “5 ngày” là chuẩn ngành

Ngưỡng **5 active days trong 7 ngày** và **15 actions** chỉ là quy tắc học tập. Với ứng dụng đặt chỗ, **một booking thành công** có thể khiến người dùng ít cần quay lại trong tuần; đó có thể là kết quả **tốt**, không phải “kém engagement”.

Cần chọn ngưỡng dựa trên:

1. Chu kỳ nhu cầu thật của sản phẩm.
2. Phân phối người dùng đủ điều kiện và từng cohort/segment.
3. Hành động có giá trị, booking hợp lệ và chất lượng trải nghiệm.
4. Khả năng dự báo retention/LTV **trên dữ liệu ngoài mẫu** nếu dùng làm tín hiệu mô hình.
5. Tính bền vững của ngưỡng khi thay đổi event taxonomy hoặc UI.

Một phân khúc tốt giúp **đặt câu hỏi tiếp theo**, không tự là kết luận về giá trị khách hàng.

## 10. Bẫy mẫu số: eligible, active, session và active day

Cùng một tổng **132 actions** có thể sinh ra nhiều tỷ số:

| Metric | Công thức | Giá trị | Diễn giải |
|---|---|---:|---|
| Actions/eligible user/7d | 132/8 | **16,50** | Khối lượng trên tất cả người đủ điều kiện |
| Actions/active user/7d | 132/7 | **18,86** | Khối lượng trong số người có ít nhất một action |
| Actions/session | 132/31 | **4,26** | Độ sâu trên một phiên |
| Actions/active user-day | 132/26 | **5,08** | Độ sâu mỗi ngày có hoạt động |
| Actions/eligible user-day | 132/(8×7) | **2,36** | Bình quân trên mọi cơ hội người–ngày |
| Sessions/active user-day | 31/26 | **1,19** | Mật độ phiên trong ngày có hoạt động |
| Sessions/eligible user/7d | 31/8 | **3,875** | Frequency bình quân trong quần thể đủ điều kiện |

**Không lấy mẫu số theo sự tiện lợi của bảng dữ liệu.** Một join chỉ giữ user có event sẽ đổi `8` thành `7`, làm actions/user từ **16,5** thành **18,86** và đổi estimand.

### 10.1. Không biến NA thành zero sai chỗ

- User đủ điều kiện, dữ liệu đủ kỳ, không action → **A=S=D=0** hợp lệ.
- User có **S=0** thì `A/S` = **NA/undefined**, không phải 0.
- User chưa đủ cửa sổ hoặc log bị mất → kết quả có thể **missing/unmatured**, không tự gán A=S=D=0.
- Event bị server suppress theo quyền riêng tư → không được coi là hành động không xảy ra.

### 10.2. Mean of ratios ≠ ratio of sums

Trong ví dụ, `132/31≈4,26` khác trung bình bảy tỷ số user-level `4,5`. Một user có nhiều phiên đóng góp nhiều trọng số hơn trong **ratio of sums**.

Khi so hai thị trường hay nhóm A/B, luôn định nghĩa **đơn vị mục tiêu**: trung bình trên **mỗi eligible user**, hay trung bình trên **mỗi session** do chính nhóm ấy tạo ra? Hai loại trả lời câu hỏi khác nhau.

## 11. Ngày hoạt động phải được chuẩn hóa theo múi giờ và độ dài kỳ

Giả sử có hai event:

```text
2026-12-01T23:59:50+07:00
2026-12-02T00:00:20+07:00
```

Chúng cách nhau 30 giây nhưng thuộc **hai ngày địa phương**. Theo metric “distinct local active days” có thể tính **D=2** nếu cả hai là meaningful actions cùng user. Nếu tính ngày UTC, chúng đều rơi vào **01/12 UTC** và chỉ có **một UTC date**.

Vì vậy, việc chọn **ngày theo timezone nghiệp vụ** là một phần định nghĩa metric, không phải thao tác trang trí khi vẽ chart.

### 11.1. Chọn mốc cửa sổ

Có ít nhất ba kiểu cửa sổ:

- **Calendar week:** Thứ Hai–Chủ nhật theo timezone; phù hợp lịch vận hành.
- **Rolling seven days:** `[t-7d,t)` tại một thời điểm chốt; tốt cho dashboard gần thời gian thực nhưng cohort có thể thay đổi mỗi ngày.
- **Age-based/cohort week:** ngày 0–6 kể từ `signup_at`, `first_value_at` hoặc `assigned_at`; phù hợp so hành vi của các cohort ở cùng tuổi.

**Không so** người đăng ký hôm qua với người có đủ bảy ngày rồi kết luận người mới “ít active days” theo cùng denominator 7 ngày.

### 11.2. Chuẩn hóa khi người dùng có thời gian phơi nhiễm khác nhau

Khi không thể chỉ lấy cohort đủ kỳ, có thể tạo số ngày **đủ điều kiện và quan sát được** `E_u`:

\[
0<E_u\le7.
\]

Một chỉ số mô tả:

\[
active\_day\_share_u=\frac{D_u}{E_u},
\]

khác với `D_u/7`. Tuy nhiên, nếu thời gian quan sát hoặc việc “đủ điều kiện” bị hành vi/treatment ảnh hưởng, so share có thể gây selection. Với A/B, nên chốt **matured cohorts** hoặc kế hoạch phân tích dữ liệu kiểm duyệt phù hợp, không linh hoạt chọn denominator sau khi xem kết quả.

### 11.3. Session qua nửa đêm

Nếu một session bắt đầu 23:58 và tiếp tục có meaningful action lúc 00:02:

- Số **session** có thể vẫn bằng **1**.
- Số **local active days** có thể bằng **2**.

Lúc này không thể yêu cầu `D\le S` cho mọi user. Cần ghi riêng **session start date** và **event local date**; không ép mọi action trong session về ngày bắt đầu nếu mục tiêu là số **ngày có hành động**.

## 12. Chất lượng hành động quan trọng không kém số lượng

Một event như `search_results_rendered` có thể phát tự động nhiều lần; một event `booking_request_submitted` có thể xảy ra một lần nhưng mang giá trị nghiệp vụ cao hơn.

### 12.1. Từ event count tới action taxonomy

| Nhóm sự kiện | Ví dụ | Có nên là meaningful action? |
|---|---|---|
| **Hành động chủ động tìm kiếm** | `listing_opened`, `filter_applied` | Có thể; kiểm tra spam/re-render |
| **Hành động thể hiện ý định** | `listing_saved`, `availability_checked` | Thường có ý nghĩa nếu dedup đúng |
| **Hành động hướng tới giao dịch** | `booking_request_submitted` | Có; nhưng kiểm tra yêu cầu hợp lệ |
| **Kết quả nghiệp vụ** | `booking_confirmed` từ backend | Nên báo **outcome riêng**, không chỉ cộng vào engagement |
| **Tác vụ nền** | `heartbeat`, `background_sync` | **Không**, nếu đo chủ động |
| **Thay đổi UI tự động** | `screen_rendered`, `auto_refresh` | Có thể không; phụ thuộc contract |
| **Retry cùng event_id** | Một `listing_saved` gửi hai lần | Đếm **một** action logic |
| **Sự kiện lỗi** | `payment_failed` | Theo dõi guardrail; nhiều lỗi không phải “tốt” |

**Nên tách** action volume khỏi các outcome như booking success, lỗi thanh toán và số lần liên hệ hỗ trợ. Một phiên có 20 failed attempts không nên được thưởng điểm engagement cao một cách mù quáng.

### 12.2. Chống inflating do instrumentation

Các tình huống nguy hiểm:

- App update đổi cách phát `listing_opened` từ một lần mỗi screen thành mỗi lần component render.
- Một `session_id` reset khi background rồi foreground, khiến sessions tăng dù hành vi không đổi.
- Retry network tạo nhiều `action_id` mới cho **cùng một thao tác logic**.
- Logging nhiều hơn trên Treatment làm event count tăng nhưng **không** do người dùng sử dụng nhiều hơn.
- Bot hoặc tác vụ nội bộ tạo hành động không phải người thật.
- Người dùng chuyển thiết bị, mapping guest→account nhân đôi identity.

Muốn kết luận mức sử dụng thực tăng, nên đối soát taxonomy, version, ID, nguồn log và các outcome có giá trị.

## 13. Cách trực quan hóa ba chiều mà không gây hiểu lầm

### 13.1. Bảng user-level có cột độc lập

Một bảng có `user_id`, `S`, `A`, `D`, ratio và phân khúc là điểm khởi đầu tốt để kiểm thử grain. Tuy nhiên không nên chỉ trình bày **mean**; thêm median, phân vị, tỷ lệ zero và phân phối theo cohort.

### 13.2. Scatterplot: ngày hoạt động × hành động

- **Trục x:** `active_days` từ 0 tới 7.
- **Trục y:** `meaningful_actions` từ 0 trở lên.
- **Kích thước/nhãn điểm:** `sessions` hoặc ID đã ẩn danh, nếu cần.
- **Mỗi điểm:** một eligible user, gồm cả `u06=(0,0)`.

Trên biểu đồ:

- `u03` và `u08` nằm cùng mức `A=14` nhưng khác x `D=4` và `D=7`.
- `u01` và `u08` có cùng x `D=7` nhưng khác y.
- `u04` có `D=2,S=5,A=25` thể hiện hành động dồn trong ít ngày.

Khi có hàng triệu người, dùng hexbin, 2D histogram, sample minh bạch hoặc phân vị; không in danh tính cá nhân trên hình.

### 13.3. Heatmap user × ngày

Với hàng là user và cột D1–D7, màu thể hiện **số actions trong ngày**:

- `u01` có activity cả bảy ô, màu đậm nhạt khác nhau.
- `u08` có hoạt động cả bảy ngày, mỗi ngày 2 actions.
- `u02` chỉ hoạt động D1 và D7.
- `u06` không có ô active.

**Giữ một color scale chung**, không tự chuẩn hóa riêng từng hàng nếu mục tiêu so mức action. Màu ở ngày có **0 action quan sát đầy đủ** khác màu dành cho **missing/unmatured**.

### 13.4. Small multiples theo thị trường/cohort

Nếu chia nhóm, nên dùng ba biểu đồ nhỏ cùng quy ước:

1. Phân phối sessions/eligible user.
2. Phân phối actions/eligible user.
3. Phân phối active days/eligible user.

Đừng ép cả ba vào một trục y chung vì chúng **khác đơn vị**. Giữ cùng cách định nghĩa population, cửa sổ, zero, phân vị và trạng thái dữ liệu. Với số ngày hoạt động trong 7 ngày, miền trục `0–7` là tự nhiên.

### 13.5. Biểu đồ cần dẫn tới câu hỏi

Ví dụ `u04` nhiều phiên tập trung hai ngày không có nghĩa “cần làm tính năng retention” trước tiên. Nên hỏi: Đó là một nhiệm vụ tìm và đặt nhà hoàn thành trong hai ngày? Hay nhiều phiên do lỗi/đăng xuất? Quan sát thêm **booking outcome**, complaint và hoàn tất tác vụ mới quyết định được.

## 14. So sánh activation và engagement giữa hai nhóm A/B

**Ví dụ độc lập**, không liên quan tám user ở mục 4. Giả sử một A/B test gán ngẫu nhiên **500 người đủ điều kiện mỗi nhánh**, theo `user_id`, sticky assignment và mọi user có **đủ bảy ngày quan sát**.

| Metric trong bảy ngày theo assignment | Control | Treatment |
|---|---:|---:|
| Eligible users được gán | **500** | **500** |
| Có ≥1 meaningful action | **200** | **220** |
| Tổng active user–days | **440** | **528** |
| Tổng sessions | **600** | **770** |
| Tổng meaningful actions | **1.500** | **2.100** |

### 14.1. Tách chỉ số trên eligible users

Active-user rate:

\[
p_C=\frac{200}{500}=40\%,\quad
p_T=\frac{220}{500}=44\%,\quad
\widehat\Delta_p=\boxed{+4\ \text{điểm phần trăm}}.
\]

Sessions/assigned user:

\[
\overline S_C=\frac{600}{500}=1{,}20,\quad
\overline S_T=\frac{770}{500}=1{,}54,\quad
\widehat\Delta_S=\boxed{+0{,}34}.
\]

Actions/assigned user:

\[
\overline A_C=\frac{1500}{500}=3{,}00,\quad
\overline A_T=\frac{2100}{500}=4{,}20,\quad
\widehat\Delta_A=\boxed{+1{,}20}.
\]

Active days/assigned user:

\[
\overline D_C=\frac{440}{500}=0{,}88,\quad
\overline D_T=\frac{528}{500}=1{,}056,\quad
\widehat\Delta_D=\boxed{+0{,}176\text{ ngày}}.
\]

Đây là **ước lượng điểm minh họa**. Chưa có phân phối trên từng user, sai số chuẩn, CI, kiểm định, SRM hay guardrail; **không được tuyên bố “có ý nghĩa thống kê”** chỉ dựa trên bảng tổng.

### 14.2. Conditional metric có thể bị chọn lọc

Sessions/active user:

\[
600/200=3{,}00,\qquad770/220=3{,}50.
\]

Actions/active user:

\[
1500/200=7{,}50,\qquad2100/220\approx9{,}55.
\]

Nhưng những “active users” ở hai nhánh là nhóm được xác định **sau can thiệp**. Nếu treatment khiến một số user trước đây không active bắt đầu hoạt động, thành phần active ở hai arm khác nhau. **So trực tiếp actions/active user không tự là ITT causal effect** cho người dùng đủ điều kiện.

Để đánh giá tác động trên population gán ngẫu nhiên, ưu tiên **per assigned eligible user**, gồm cả số 0 có dữ liệu đầy đủ, rồi báo conditional metrics như phân tích phụ được gắn nhãn đúng.

### 14.3. Đơn vị ngẫu nhiên hóa quyết định suy luận

- Randomize theo user → phương sai và CI phải tính đúng **đơn vị user**, không xem từng action/phiên là một mẫu độc lập.
- Randomize theo account/host → cần tính phụ thuộc và số **cụm được gán**.
- Người có nhiều ngày/phiên trong cửa sổ → cần tổng hợp về outcome per randomized unit hoặc mô hình repeated observations thích hợp.
- Có nhiều metrics thử nghiệm và nhiều lần xem → cần kế hoạch multiplicity/sequential inference.
- Nếu treatment đổi cách logging hoặc sessionization → các chênh lệch có thể do **instrumentation**, không phải tăng tương tác thực.

**Không đánh đồng “actions tăng” với “sản phẩm tốt hơn”** nếu thời gian hoàn thành booking, lỗi hoặc hỗ trợ cũng tăng. Một thao tác bị loại bỏ nhờ trải nghiệm tốt hơn có thể làm số click **giảm** và giá trị người dùng **tăng**.

## 15. Python: dựng bảng user–day và giữ người không hoạt động

Ví dụ dùng **Python 3, pandas và NumPy**. Mã tự chứa, không đọc file hay gọi API. Bảng ngày đã được chuẩn hóa theo timezone nghiệp vụ và action taxonomy của ví dụ; trong hệ thống thực phải QA raw events **trước** bước tổng hợp này.

```python
import numpy as np
import pandas as pd

# Population cố định; u06 không có event nhưng vẫn đủ điều kiện.
eligible_users = [f"u{i:02d}" for i in range(1, 9)]

# (user_id, ngày trong cửa sổ 1..7, sessions, meaningful_actions)
rows = [
    ("u01", 1, 1, 6),
    ("u01", 2, 1, 5),
    ("u01", 3, 2, 10),
    ("u01", 4, 1, 4),
    ("u01", 5, 2, 8),
    ("u01", 6, 1, 7),
    ("u01", 7, 1, 5),
    ("u02", 1, 1, 12),
    ("u02", 7, 1, 8),
    ("u03", 1, 1, 4),
    ("u03", 3, 1, 4),
    ("u03", 5, 1, 3),
    ("u03", 7, 1, 3),
    ("u04", 2, 3, 15),
    ("u04", 3, 2, 10),
    ("u05", 4, 1, 2),
    ("u07", 2, 1, 3),
    ("u07", 4, 1, 4),
    ("u07", 6, 1, 5),
    ("u08", 1, 1, 2),
    ("u08", 2, 1, 2),
    ("u08", 3, 1, 2),
    ("u08", 4, 1, 2),
    ("u08", 5, 1, 2),
    ("u08", 6, 1, 2),
    ("u08", 7, 1, 2),
]
daily = pd.DataFrame(
    rows,
    columns=["user_id", "day", "sessions", "actions"],
)

assert len(daily) == 26
assert not daily.duplicated(["user_id", "day"]).any()
assert daily["user_id"].isin(eligible_users).all()
assert daily["day"].between(1, 7).all()
assert daily[["sessions", "actions"]].notna().all().all()
assert (daily["sessions"] >= 1).all()
assert (daily["actions"] >= daily["sessions"]).all()

# Tổng hợp từng user từ bảng ngày không trùng.
observed = (
    daily.groupby("user_id", as_index=False)
    .agg(
        active_days=("day", "nunique"),
        sessions=("sessions", "sum"),
        actions=("actions", "sum"),
    )
)

# LEFT JOIN từ danh sách ELIGIBLE, để u06 có đủ 3 số 0.
user_metrics = pd.DataFrame(
    {"user_id": eligible_users}
).merge(observed, on="user_id", how="left", validate="one_to_one")

cols = ["active_days", "sessions", "actions"]
user_metrics[cols] = user_metrics[cols].fillna(0).astype(int)

assert len(user_metrics) == 8
assert user_metrics["user_id"].is_unique
assert user_metrics.set_index("user_id").loc[
    "u06", cols
].tolist() == [0, 0, 0]

# Không gọi 0/0 là "0 actions/session".
user_metrics["actions_per_session"] = (
    user_metrics["actions"]
    / user_metrics["sessions"].replace(0, np.nan)
)
user_metrics["sessions_per_active_day"] = (
    user_metrics["sessions"]
    / user_metrics["active_days"].replace(0, np.nan)
)

expected = {
    "u01": (7, 9, 45),
    "u02": (2, 2, 20),
    "u03": (4, 4, 14),
    "u04": (2, 5, 25),
    "u05": (1, 1, 2),
    "u06": (0, 0, 0),
    "u07": (3, 3, 12),
    "u08": (7, 7, 14),
}
lookup = user_metrics.set_index("user_id")
for user_id, values in expected.items():
    assert tuple(lookup.loc[user_id, cols]) == values

assert user_metrics["active_days"].sum() == 26
assert user_metrics["sessions"].sum() == 31
assert user_metrics["actions"].sum() == 132

print(user_metrics.to_string(index=False))
```

### 15.1. Kiểm tra gốc: vì sao cần danh sách eligible riêng?

`daily` chỉ có **bảy user**; người `u06` không xuất hiện. Nếu viết:

```python
wrong_mean_actions = observed["actions"].mean()
right_mean_actions = user_metrics["actions"].mean()

assert np.isclose(wrong_mean_actions, 132 / 7)
assert np.isclose(right_mean_actions, 132 / 8)
print("Chỉ trên active:", wrong_mean_actions)
print("Trên eligible:", right_mean_actions)
```

Cả hai kết quả là phép tính hợp lệ nhưng **đo hai estimand khác nhau**. Lỗi thường gặp là dùng “chỉ trên active” nhưng ghi tên dashboard “actions/user” khiến người đọc tưởng denominator bao gồm tất cả eligible users.

## 16. Python: tổng hợp KPI, DAU/WAU và phân khúc

```python
N = len(user_metrics)  # 8 eligible users
N_active = int((user_metrics["active_days"] > 0).sum())
D = int(user_metrics["active_days"].sum())
S = int(user_metrics["sessions"].sum())
A = int(user_metrics["actions"].sum())
days_in_window = 7

kpis = {
    "eligible_users": N,
    "weekly_active_users": N_active,
    "active_user_rate": N_active / N,
    "sessions_per_eligible": S / N,
    "actions_per_eligible": A / N,
    "active_days_per_eligible": D / N,
    "active_user_day_share": D / (N * days_in_window),
    "actions_per_session": A / S,
    "actions_per_active_user_day": A / D,
    "actions_median_per_eligible": user_metrics["actions"].median(),
}

assert N == 8 and N_active == 7
assert D == 26 and S == 31 and A == 132
assert np.isclose(kpis["active_user_rate"], 0.875)
assert np.isclose(kpis["sessions_per_eligible"], 3.875)
assert np.isclose(kpis["actions_per_eligible"], 16.5)
assert np.isclose(kpis["active_days_per_eligible"], 3.25)
assert np.isclose(kpis["active_user_day_share"], 26 / 56)
assert np.isclose(kpis["actions_median_per_eligible"], 14.0)

dau = (
    daily.groupby("day")["user_id"].nunique()
    .reindex(range(1, 8), fill_value=0)
)
assert dau.tolist() == [4, 4, 4, 4, 3, 3, 4]
assert int(dau.sum()) == D

average_dau = float(dau.mean())  # 26/7
weekly_stickiness = average_dau / N_active  # 26/49
assert np.isclose(weekly_stickiness, 26 / 49)

# Hai định nghĩa ratio KHÁC nhau.
ratio_of_sums = A / S
mean_user_ratio = user_metrics["actions_per_session"].mean()
assert np.isclose(ratio_of_sums, 132 / 31)
assert np.isclose(mean_user_ratio, 4.5)
assert not np.isclose(ratio_of_sums, mean_user_ratio)

print("KPI:", kpis)
print("DAU D1..D7:", dau.to_dict())
print("Average DAU:", average_dau)
print("Average DAU / WAU:", weekly_stickiness)
print("Ratio of sums:", ratio_of_sums)
print("Mean user-level ratio:", mean_user_ratio)
```

### 16.1. Phân khúc theo các quy tắc minh họa

```python
def classify(row):
    days = int(row["active_days"])
    actions = int(row["actions"])

    if days == 0:
        return "Chưa hoạt động"
    if days >= 5:
        return "Quay lại thường xuyên"
    if days >= 3:
        return "Hoạt động nhiều ngày"
    if actions >= 15:
        return "Tập trung trong ít ngày"
    return "Tương tác nhẹ"

user_metrics["segment"] = user_metrics.apply(
    classify, axis=1
)

segment_counts = user_metrics["segment"].value_counts()
assert segment_counts.sum() == 8
assert segment_counts["Chưa hoạt động"] == 1
assert segment_counts["Quay lại thường xuyên"] == 2
assert segment_counts["Hoạt động nhiều ngày"] == 2
assert segment_counts["Tập trung trong ít ngày"] == 2
assert segment_counts["Tương tác nhẹ"] == 1

print(user_metrics[
    ["user_id", "active_days", "sessions", "actions", "segment"]
].to_string(index=False))
```

**Các ngưỡng chỉ minh họa logic**, không phải chuẩn phân loại cho mọi ứng dụng. Hãy thử phân khúc theo cohort, loại nhu cầu và outcomes có giá trị; không biến class names thành nhãn phán xét cá nhân.

## 17. Python: vẽ ba chiều và kiểm tra timezone

### 17.1. Scatterplot active days × actions

```python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(8, 5))
ax.scatter(
    user_metrics["active_days"],
    user_metrics["actions"],
    s=30 + 18 * user_metrics["sessions"],
    alpha=0.8,
)

for _, row in user_metrics.iterrows():
    ax.annotate(
        row["user_id"],
        (row["active_days"], row["actions"]),
        xytext=(4, 4),
        textcoords="offset points",
        fontsize=8,
    )

ax.set_xlim(-0.3, 7.5)
ax.set_ylim(-2, 50)
ax.set_xticks(range(0, 8))
ax.set_xlabel("Distinct active days (7-day window)")
ax.set_ylabel("Meaningful actions (7-day window)")
ax.set_title("Frequency/depth/regularity là 3 chiều khác nhau")
ax.grid(alpha=0.2)

# Kích thước điểm biểu diễn số sessions trong ví dụ.
plt.show()
```

Nếu các điểm chồng nhau, có thể làm jitter **chỉ để hiển thị** (ghi rõ), hexbin hoặc biểu đồ phân phối; không được sửa giá trị gốc để “làm đẹp” số liệu.

### 17.2. Heatmap theo user và ngày

```python
heat = (
    daily.pivot(
        index="user_id", columns="day", values="actions"
    )
    .reindex(index=eligible_users, columns=range(1, 8))
)

# Chỉ trong bộ dữ liệu đã xác minh đủ cửa sổ, không event=0.
heat = heat.fillna(0).astype(int)
assert heat.shape == (8, 7)
assert (heat.loc["u06"] == 0).all()

fig, ax = plt.subplots(figsize=(9, 4.5))
image = ax.imshow(
    heat.to_numpy(), aspect="auto", vmin=0, vmax=15
)
ax.set_yticks(range(8), eligible_users)
ax.set_xticks(range(7), [f"D{i}" for i in range(1, 8)])
ax.set_xlabel("Ngày địa phương trong cửa sổ 7 ngày")
ax.set_ylabel("Eligible users")
ax.set_title("Meaningful actions trên mỗi user-day")
fig.colorbar(image, ax=ax, label="Số actions/ngày")
plt.show()
```

**Quan trọng:** `fillna(0)` chỉ hợp lệ **vì ví dụ giả định đủ dữ liệu bảy ngày cho tất cả tám người**. Trong production, `NaN` do missing log, chưa tới kỳ hoặc quyền riêng tư phải có trạng thái riêng, **không** được tô thành 0.

### 17.3. Parse timezone trước khi lấy local date

Đây là **đoạn minh họa riêng**, không tạo thêm dòng trong bộ 26 user–days:

```python
import pandas as pd

sample_events = pd.DataFrame({
    "user_id": ["demo_user", "demo_user"],
    "occurred_at": [
        "2026-12-01T23:59:50+07:00",
        "2026-12-02T00:00:20+07:00",
    ],
})

times_utc = pd.to_datetime(
    sample_events["occurred_at"], utc=True
)
sample_events["local_date"] = (
    times_utc.dt.tz_convert("Asia/Ho_Chi_Minh").dt.date
)

assert sample_events["local_date"].nunique() == 2
assert times_utc.dt.date.nunique() == 1

print(sample_events)
```

Cùng hai event có **hai ngày Việt Nam** nhưng **một ngày UTC**. Đây là lý do business timezone cần được chốt trước khi tính distinct active days.

## 18. R: dựng cùng dữ liệu, giữ người zero và phân khúc

Ví dụ dùng **base R**, không đọc dữ liệu ngoài. Vector ngày và hành động tương ứng chính xác với bảng ở mục 4.

```r
eligible_users <- sprintf("u%02d", 1:8)

daily <- data.frame(
  user_id = c(
    rep("u01", 7),
    rep("u02", 2),
    rep("u03", 4),
    rep("u04", 2),
    "u05",
    rep("u07", 3),
    rep("u08", 7)
  ),
  day = c(
    1:7, 1, 7, 1, 3, 5, 7,
    2, 3, 4, 2, 4, 6, 1:7
  ),
  sessions = c(
    1,1,2,1,2,1,1,
    1,1,
    1,1,1,1,
    3,2,
    1,
    1,1,1,
    1,1,1,1,1,1,1
  ),
  actions = c(
    6,5,10,4,8,7,5,
    12,8,
    4,4,3,3,
    15,10,
    2,
    3,4,5,
    2,2,2,2,2,2,2
  ),
  stringsAsFactors = FALSE
)

stopifnot(
  nrow(daily) == 26L,
  !anyDuplicated(daily[c("user_id", "day")]),
  all(daily$user_id %in% eligible_users),
  all(daily$day %in% 1:7),
  all(daily$sessions >= 1),
  all(daily$actions >= daily$sessions)
)

# Tổng sessions/actions theo user.
counts <- aggregate(
  cbind(sessions, actions) ~ user_id,
  data = daily,
  FUN = sum
)
# Số ngày địa phương phân biệt theo user.
days <- aggregate(
  day ~ user_id,
  data = daily,
  FUN = function(x) length(unique(x))
)
names(days)[names(days) == "day"] <- "active_days"

eligible <- data.frame(
  user_id = eligible_users,
  stringsAsFactors = FALSE
)
user_metrics <- merge(
  eligible, counts, by = "user_id",
  all.x = TRUE, sort = TRUE
)
user_metrics <- merge(
  user_metrics, days, by = "user_id",
  all.x = TRUE, sort = TRUE
)

for (col in c("sessions", "actions", "active_days")) {
  user_metrics[[col]][is.na(user_metrics[[col]])] <- 0
}

user_metrics$actions_per_session <- ifelse(
  user_metrics$sessions > 0,
  user_metrics$actions / user_metrics$sessions,
  NA_real_
)

stopifnot(
  nrow(user_metrics) == 8L,
  sum(user_metrics$sessions) == 31,
  sum(user_metrics$actions) == 132,
  sum(user_metrics$active_days) == 26,
  user_metrics$actions[user_metrics$user_id == "u06"] == 0
)

dau <- vapply(
  1:7,
  function(d) length(unique(
    daily$user_id[daily$day == d]
  )),
  integer(1)
)
stopifnot(
  identical(unname(dau), c(4L,4L,4L,4L,3L,3L,4L)),
  isTRUE(all.equal(mean(dau) / 7, 26 / 49)),
  isTRUE(all.equal(mean(user_metrics$actions), 16.5)),
  isTRUE(all.equal(median(user_metrics$actions), 14))
)

classify <- function(days, actions) {
  if (days == 0) {
    "Chưa hoạt động"
  } else if (days >= 5) {
    "Quay lại thường xuyên"
  } else if (days >= 3) {
    "Hoạt động nhiều ngày"
  } else if (actions >= 15) {
    "Tập trung trong ít ngày"
  } else {
    "Tương tác nhẹ"
  }
}

user_metrics$segment <- mapply(
  classify,
  user_metrics$active_days,
  user_metrics$actions,
  USE.NAMES = FALSE
)
stopifnot(
  length(unique(user_metrics$user_id)) == 8L,
  length(unique(user_metrics$segment)) == 5L
)

print(user_metrics)
print(dau)
print(table(user_metrics$segment))
```

### 18.1. R: so ratio-of-sums với mean-of-ratios

```r
ratio_of_sums <- (
  sum(user_metrics$actions) / sum(user_metrics$sessions)
)
mean_of_user_ratios <- mean(
  user_metrics$actions_per_session,
  na.rm = TRUE
)

stopifnot(
  isTRUE(all.equal(ratio_of_sums, 132 / 31)),
  isTRUE(all.equal(mean_of_user_ratios, 4.5))
)

print(c(
  ratio_of_sums = ratio_of_sums,
  mean_of_user_ratios = mean_of_user_ratios
))
```

**Không thay `na.rm=TRUE` bằng điền zero cho `0/0`:** phép điền đó sẽ làm mean-of-user-ratios trở thành một câu hỏi khác không có ý nghĩa tự nhiên.

## 19. SQL: từ event log tới ba chiều sử dụng

Đoạn SQL dưới là **khung thiết kế**, không phải truy vấn đã chạy trên bộ log thật. Khác biệt `DATE(timestamp,timezone)`, `TIMESTAMPDIFF`, `COUNTIF` và cú pháp generated dates tùy engine. Hãy chuyển mã theo dialect đang dùng và giữ cùng contract.

### 19.1. Hợp đồng bảng và quy tắc lọc

Giả định có:

- `eligible_users(user_id)` chứa toàn bộ population 8 user đủ điều kiện **đủ cửa sổ**.
- `canonical_actions(user_id,action_id,session_id,occurred_at_utc,event_name)` đã **dedup** action logic và loại bot/heartbeat.
- `session_id` ổn định trong một user và một phiên.
- Calendar window theo địa phương: `2026-12-01 00:00` đến trước `2026-12-08 00:00` ở `Asia/Ho_Chi_Minh`.

Không bắt đầu bằng `INNER JOIN canonical_actions`, vì user `u06` sẽ mất.

### 19.2. Truy vấn tính sessions, actions, active days trên eligible users

```sql
-- PSEUDOCODE SQL, hàm local_date() phải thay theo engine.
WITH scoped_actions AS (
    SELECT
        a.user_id,
        a.action_id,
        a.session_id,
        local_date(a.occurred_at_utc, 'Asia/Ho_Chi_Minh')
            AS active_local_date
    FROM canonical_actions AS a
    WHERE a.occurred_at_utc >= :window_start_utc
      AND a.occurred_at_utc <  :window_end_utc
      AND a.event_name IN (
          'listing_opened',
          'listing_saved',
          'availability_checked',
          'booking_request_submitted',
          'message_sent'
      )
),
by_user AS (
    SELECT
        user_id,
        COUNT(DISTINCT session_id) AS sessions,
        COUNT(DISTINCT action_id) AS actions,
        COUNT(DISTINCT active_local_date) AS active_days
    FROM scoped_actions
    GROUP BY user_id
)
SELECT
    e.user_id,
    COALESCE(b.sessions, 0) AS sessions,
    COALESCE(b.actions, 0) AS actions,
    COALESCE(b.active_days, 0) AS active_days
FROM eligible_users AS e
LEFT JOIN by_user AS b
    ON e.user_id = b.user_id;
```

**Đúng để triển khai cần thêm:**

- Các mốc `:window_start_utc`/`:window_end_utc` phải được chuyển **từ hai local timestamps đã chốt** sang UTC đúng timezone.
- Nếu `action_id` chỉ duy nhất trong app/device, cần namespace composite key để tránh gộp nhầm.
- Nếu một session trải qua hai ngày, `COUNT DISTINCT active_local_date` vẫn đếm **hai ngày** trong khi session chỉ đếm một.
- Nếu event thiếu `session_id`, không được để `COUNT DISTINCT` âm thầm loại đi rồi tuyên bố sessions=0 hợp lệ; cần cờ dữ liệu thiếu và policy.
- Nếu một event không tạo meaningful action theo taxonomy, phải lọc **trước khi tính cả ba metric** nếu contract active day và session đều dựa vào hành động có ý nghĩa.

### 19.3. Vấn đề event-time và received-time

Nếu event tới muộn, một lần chạy dashboard sớm có thể đếm thiếu `A,S,D` cho kỳ trước. Muốn tái tạo kết quả phải lưu:

```text
metric_window_start_local
metric_window_end_local
timezone
event_schema_version
eligible_cohort_version
event_snapshot_as_of_received_at
completeness_status = provisional | final | restated
```

Không chỉ lưu ngày chạy query. **Một event xảy ra trong kỳ nhưng chỉ đến sau snapshot** có thể thay đổi active days hoặc số actions, đặc biệt đối với người lần đầu xuất hiện ở ngày đó.

## 20. Chống sai lệch khi so cohort, thị trường hoặc đo hiệu quả chiến dịch

### 20.1. Thay đổi tần suất chưa chắc là thay đổi nhu cầu

Sessions/user tăng có thể do:

- Người dùng thật sự trở lại nhiều hơn.
- Session timeout đổi từ 30 phút xuống 5 phút.
- SDK reset `session_id` khi app chạy nền.
- Traffic từ push notification tăng nhưng không tạo booking.
- Một lỗi buộc người dùng quay lại nhiều lần.
- Thành phần khách mới/cũ hoặc các thị trường trong mẫu thay đổi.

Cần tách **instrumentation effect**, **composition effect** và **behavior effect** trước khi nhận định.

### 20.2. So cohort cùng tuổi

Cohort ký từ `signup_at`:

- Người đăng ký ngày 01/12 có đủ ngày 1–7 tại 08/12.
- Người đăng ký ngày 06/12 chưa đủ ngày 1–7 tại 08/12.
- Không thể đưa người thứ hai vào nhóm “0 active days ngày 6–7” nếu họ chưa đủ thời gian theo dõi.

Để so về engagement, có thể dùng **cohort-age windows** và cutoff maturity thống nhất; nếu có censoring, dùng phương pháp phù hợp với giả định rõ ràng.

### 20.3. Lỗi do chỉ báo người hoạt động

Khi treatment/campaign làm **active-user rate tăng**, actions/active user có thể giảm đơn giản vì nhiều người mới hoạt động nhẹ tham gia. Trường hợp này không nhất thiết xấu; kiểm tra **actions/eligible user** và **active rate** song song.

Ngược lại, nếu active-user rate giảm nhưng chỉ người rất tích cực còn lại, actions/active user có thể tăng trong khi **tổng tác động trên eligible users giảm**.

### 20.4. Theo dõi outcomes và guardrails

| Trục đo | Có thể hữu ích | Cần nhìn kèm |
|---|---|---|
| Sessions/eligible user | Tần suất dùng/đến lại | Lỗi đăng nhập, session resets |
| Actions/eligible user | Khối lượng thao tác có chủ đích | Booking success, số bước/thời gian hoàn tất |
| Active days/eligible user | Nhịp sử dụng theo ngày | Chu kỳ nhu cầu, notification fatigue |
| Active-user rate | Tỷ lệ chạm vào trải nghiệm | Activation milestone, acquisition mix |
| Actions/session | Độ sâu trong phiên | Click ma sát, failed attempts |
| Value actions/eligible user | Tín hiệu ý định mạnh | Tỷ lệ booking hợp lệ, hủy, complaint |
| D7/D28 retention | Quay lại vào mốc sau | Cohort maturity, definition active |

**Không tối ưu tuyệt đối số click** cho sản phẩm giao dịch. Một luồng đặt chỗ tốt có thể cần **ít click hơn**, tạo giá trị cao hơn, còn engagement tổng thể có thể dịch chuyển theo mùa vụ.

## 21. Checklist nghiệm thu và cách báo cáo ngắn gọn

### 21.1. Trước khi phát hành KPI

1. **Population:** Có danh sách eligible users độc lập và bao gồm người không có event?
2. **Time window:** Đúng bảy ngày/rolling/cohort age? Có cùng timezone business và đủ kỳ?
3. **Metric contract:** Frequency chính xác là sessions, app opens hay visits? Có ghi tên rõ?
4. **Sessionization:** Stable ID, 30-minute inactivity rule (nếu dùng), cross-device và midnight policy?
5. **Meaningful actions:** Taxonomy version nào? Có loại heartbeat, retry, bot, auto-render?
6. **Dedup:** `event_id/action_id` có ổn định, version/correction có xử lý?
7. **Active day:** Theo ngày **có meaningful action**, không phải ngày push được gửi?
8. **Grain:** Một dòng user–day hoặc user–window duy nhất; có join nhân dòng?
9. **Zero vs missing:** Dữ liệu đủ kỳ không activity=0; thiếu log/chưa đủ kỳ được gắn trạng thái riêng?
10. **Denominators:** Eligible, active, session, active day có được nêu bên cạnh mọi tỷ số?
11. **Arithmetic:** Tổng sessions/actions/days có khớp user-level, daily DAU và raw layer?
12. **Uncertainty:** Nếu so nhóm/thử nghiệm, có CI/SE/test đúng **đơn vị randomization** không?
13. **Segmentation:** Ngưỡng có được xác nhận là hữu ích và không cherry-pick?
14. **Guardrail:** Tăng actions có đi cùng tăng booking hợp lệ hay phát sinh ma sát?
15. **Lineage:** Snapshot as-of, timezone, pipeline/schema version và late-event policy đã lưu?

### 21.2. Mẫu diễn giải đúng cho bộ 8 người dùng

> “Trong **8 người dùng đủ điều kiện** của cửa sổ bảy ngày 01–07/12/2026 theo giờ Việt Nam, có **7 người** thực hiện ít nhất một meaningful action (**87,5%**). Tổng cộng ghi nhận **31 phiên**, **132 hành động** và **26 lượt người–ngày hoạt động**, tương đương **3,875 phiên**, **16,5 hành động** và **3,25 active days trên eligible user**. DAU theo ngày là **4,4,4,4,3,3,4**; **DAU trung bình/WAU = 26/49≈53,06%** và khác tỷ phần active user-days trên toàn bộ eligible user-days **26/56≈46,43%**. `u03` và `u08` có cùng 14 actions nhưng lần lượt chỉ active **4 ngày** và **7 ngày**, cho thấy không nên gộp ba chiều thành một nhãn engagement. Đây là **mẫu giả định rất nhỏ**, chỉ minh họa phép tính, không suy rộng sang người dùng thực tế hay kết luận nguyên nhân.”

### 21.3. Từ báo cáo tới hành động

- Nếu **sessions cao, active days thấp**: kiểm tra phiên ngắn hoặc vấn đề phải mở lại nhiều lần; không mặc định người dùng trung thành.
- Nếu **active days cao, actions thấp**: tìm hiểu nhu cầu nhanh (check giá/trạng thái), có thể là thói quen hữu ích; không mặc định tương tác “kém”.
- Nếu **actions cao, booking không tăng**: kiểm tra hành vi lặp do ma sát, quality of intent và lỗi thao tác.
- Nếu **cả ba giảm**: kiểm tra data freshness, sessionization, taxonomy, acquisition mix, sản phẩm và yếu tố mùa vụ trước khi kết luận.
- Nếu thử nghiệm muốn tăng **giá trị người dùng**, ưu tiên primary outcome có ý nghĩa nghiệp vụ; engagement là chỉ báo trung gian/secondary metric với giới hạn rõ.

## 22. Bài tập thực hành

Trừ bài ghi “kịch bản riêng”, các câu đều dùng **bộ 8 eligible users và 26 user–day rows** ở mục 4. Không trộn dữ liệu A/B độc lập ở mục 14 vào tổng này. Hãy tự tính rồi đối chiếu với phần đáp án.

**Bài 1 — Định nghĩa.** Phân biệt số sessions, meaningful actions và distinct active days trong cửa sổ bảy ngày; mỗi metric trả lời câu hỏi nào?

**Bài 2 — Grain.** Bộ số có 26 dòng user–day. Có bao nhiêu người dùng đủ điều kiện, bao nhiêu người có activity, bao nhiêu ngày hoạt động tổng và bao nhiêu session? Vì sao 26 không phải số users?

**Bài 3 — Tổng người u01.** Tính `D,S,A` của u01 và actions/session.

**Bài 4 — Người zero.** Tại sao u06 không có dòng ở bảng hoạt động nhưng vẫn phải xuất hiện trong bảng user-level? `A/S` của u06 bằng bao nhiêu?

**Bài 5 — Metric trên eligible.** Tính sessions/eligible, actions/eligible và active days/eligible cho toàn bộ tám người.

**Bài 6 — Active-user rate.** Tính tỷ lệ có ít nhất một meaningful action trong cửa sổ.

**Bài 7 — User-days.** Tính tỷ phần user–days active trên tổng eligible user–days: tử, mẫu và phần trăm.

**Bài 8 — DAU.** Xác định DAU D1–D7 từ bảng, tính DAU trung bình và WAU.

**Bài 9 — Stickiness.** Tính DAU trung bình/WAU trong chính tuần này. Vì sao nó khác tỷ phần user–days active trên toàn bộ eligible users?

**Bài 10 — Cùng số actions.** u03 và u08 đều có 14 actions; khác nhau thế nào về sessions, active days và actions/session?

**Bài 11 — Cùng số ngày.** u01 và u08 đều active 7 ngày; hãy tính sessions/active day và actions/active day của mỗi người.

**Bài 12 — Ratio.** Tính `132/31` và mean của bảy tỷ số actions/session theo user. Vì sao hai số khác nhau?

**Bài 13 — Trung bình và trung vị.** Liệt kê tám tổng actions tăng dần, tính median và mean; nêu ý nghĩa của u01.

**Bài 14 — Phân khúc.** Theo quy tắc ở mục 9, u02, u04, u05, u06 và u08 thuộc nhóm nào? Vì sao u02 không gọi là “quay lại thường xuyên”?

**Bài 15 — Múi giờ.** Hai event xảy ra 23:59:50 ngày 01/12 và 00:00:20 ngày 02/12, UTC+07. Có bao nhiêu local active days? Vì sao UTC date có thể khác?

**Bài 16 — Session qua nửa đêm.** Một session có hành động ở hai ngày địa phương; lúc này `D\le S` còn nhất thiết đúng không?

**Bài 17 — Instrumentation.** App version mới phát thêm 5 `screen_rendered` tự động mỗi lần mở. Nếu không lọc, chiều đo nào bị thổi phồng? Cần kiểm tra gì trước khi báo “engagement tăng”?

**Bài 18 — A/B độc lập.** Với 500 người/nhóm, active 200 vs 220, sessions 600 vs 770, actions 1500 vs 2100, tính chênh lệch active rate, sessions/assigned user và actions/assigned user.

**Bài 19 — Chọn mẫu hậu can thiệp.** Vì sao so actions/active user giữa hai arm không tự là causal ITT effect? Metric nào phù hợp hơn để đánh giá tác động lên population được gán?

**Bài 20 — SQL/Python QA.** Nêu bốn kiểm tra bắt buộc trước khi kết luận từ metric: dữ liệu trùng, zero vs missing, window/timezone và denominator.

**Bài 21 — Thiết kế biểu đồ.** Chọn một biểu đồ giúp thấy u03 và u08 có cùng actions nhưng active days khác nhau; mô tả axes và đơn vị.

**Bài 22 — Viết báo cáo.** Viết 4–6 câu cho product team gồm population, ba tổng, tỷ lệ active, ví dụ hai hành vi khác nhau, giới hạn mẫu và một đề xuất điều tra hợp lý.

## 23. Đáp án và gợi ý tự đối chiếu

1. **Sessions** là số phiên hợp lệ/7d, **actions** là số meaningful action logic/7d, **active days** là số ngày địa phương phân biệt có ≥1 action; lần lượt thể hiện tần suất truy cập, khối lượng thao tác và mức độ trải theo ngày.
2. Có **8 eligible**, **7 active**, **26 active user–days**, **31 sessions**, **132 actions**. 26 là số **cặp user–day** có action; user có thể xuất hiện nhiều ngày.
3. u01: `D=7,S=9,A=45`; actions/session `45/9=5`.
4. u06 phải có trong denominator eligible: `D=S=A=0`. `A/S=0/0` **không xác định**, dùng `NA` chứ không điền 0.
5. `S/N=31/8=3,875`; `A/N=132/8=16,5`; `D/N=26/8=3,25`.
6. `7/8=87,5\%`.
7. `26/(8\times7)=26/56\approx46,43\%`.
8. DAU = **4,4,4,4,3,3,4**. Trung bình `26/7≈3,71`; WAU = **7**.
9. `(26/7)/7=26/49≈53,06\%` trên **weekly active users**; `26/56≈46,43\%` trên **eligible user–days** gồm u06.
10. u03: `D=4,S=4,A=14,A/S=3,5`. u08: `D=7,S=7,A=14,A/S=2`. Cùng action nhưng khác mức đều đặn.
11. u01: `S/D=9/7≈1,29`; `A/D=45/7≈6,43`. u08: `S/D=1`; `A/D=2`.
12. Ratio-of-sums `132/31≈4,26`; mean-of-seven-ratios `(5+10+3,5+5+2+4+2)/7=4,5`. Hai cách trọng số (theo phiên vs theo người) khác nhau.
13. `(0,2,12,14,14,20,25,45)`; median **14**, mean **16,5**; u01=45 làm mean lớn hơn median.
14. u02/u04: **Tập trung trong ít ngày**; u05: **Tương tác nhẹ**; u06: **Chưa hoạt động**; u08: **Quay lại thường xuyên**. u02 chỉ có **2 active days**, không đạt ngưỡng ≥5.
15. **2 local active days** theo Asia/Ho_Chi_Minh; cả hai instant có thể thuộc **cùng ngày UTC**.
16. **Không.** Một session trải hai ngày có thể có `S=1,D=2` nếu đều có action; bất đẳng thức `D\le S` chỉ đúng cho giả định session không qua ngày của bộ số chính.
17. **Actions** tăng giả, đôi khi cả ngày active nếu định nghĩa sai; cần lọc auto-render/heartbeat, đối soát taxonomy/version và kết quả có giá trị.
18. Active rate `220/500-200/500=+4` điểm phần trăm; sessions/assigned user `1,54-1,20=+0,34`; actions/assigned user `4,20-3,00=+1,20`.
19. **Active** được định nghĩa sau treatment; treatment có thể thay ai được chọn vào denominator. ITT trên toàn bộ **assigned eligible users** (bao gồm zero có dữ liệu hoàn chỉnh) phù hợp hơn để ước lượng tác động lên population.
20. Ví dụ: khóa `(user_id,local_day)` duy nhất và action/session dedup; phân biệt zero thật với missing; xác định window nửa mở và business timezone; left join eligible users để giữ người không hoạt động.
21. Scatterplot **x=active days (0–7)**, **y=meaningful actions/7d**; điểm u03=(4,14), u08=(7,14); có thể dùng marker size encode sessions.
22. Đáp án nêu **8 eligible, 7 active, 31 sessions, 132 actions, 26 active user–days**; active rate **87,5%**. Ví dụ u03/u08 cùng 14 actions nhưng active 4/7 ngày. Nhắc đây là dữ liệu giả định, không suy nhân quả. Đề xuất kiểm tra hành động giá trị, ma sát và chất lượng tracking trước khi thiết kế can thiệp.

## 24. Ghi nhớ

- **Tần suất truy cập (sessions)**, **khối lượng hành động (meaningful actions)** và **số ngày hoạt động (distinct active days)** là **ba chiều khác nhau**; cùng một tổng actions không có nghĩa cùng nhịp quay lại.
- Chốt **event taxonomy, sessionization, timezone, cửa sổ theo dõi và đơn vị người dùng** trước khi tính. Tránh retry, bot, heartbeat, auto-render và data đến muộn làm metric sai.
- **Giữ cả người đủ điều kiện không hoạt động** bằng user spine và left join. `0` quan sát đầy đủ khác **NA/không đủ kỳ**; `0/0` trong actions/session là **undefined**.
- Trong bộ 8 người dùng minh họa: **7 active, 26 user–days, 31 sessions, 132 actions**. Các mức bình quân trên eligible là **3,25 active days, 3,875 sessions và 16,5 actions/user/7d**.
- **DAU trung bình/WAU = 26/49≈53,06%** khác **active user–days/eligible user–days = 26/56≈46,43%** vì **mẫu số** khác nhau.
- **Ratio-of-sums khác mean-of-ratios**. Luôn ghi “per eligible user”, “per active user”, “per session” hoặc “per active user-day” thay vì nhãn chung chung.
- Phân khúc mô tả giúp thấy **thói quen đều đặn**, **dồn nhiều hành động trong ít ngày** và **tương tác nhẹ**, nhưng không tự đánh giá giá trị khách hàng hay nguyên nhân. Đặt engagement cạnh **booking outcomes, chất lượng trải nghiệm và guardrails** để ra quyết định có căn cứ.

