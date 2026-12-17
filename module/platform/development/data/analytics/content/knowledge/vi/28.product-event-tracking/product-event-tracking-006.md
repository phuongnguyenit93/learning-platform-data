# Xác định ranh giới phiên khi người dùng đổi thiết bị hoặc quay lại sau gián đoạn

Trong một ứng dụng thuê chỗ ở, khách mở tin trên Web, năm phút sau tiếp tục trên điện thoại và đặt phòng thành công. Đó là **một hành trình khách**, **một phiên sử dụng sản phẩm** hay **hai phiên trên hai thiết bị**? Nếu khách đóng App rồi quay lại đúng 30 phút sau thì sao? Nếu khách xem tin khi chưa đăng nhập rồi đăng nhập để đặt phòng, có được gộp toàn bộ sự kiện thành phiên của tài khoản vừa đăng nhập không?

Không có câu trả lời chung cho mọi hệ thống. Kết quả phụ thuộc vào **đơn vị phiên được định nghĩa, chính sách định danh, nguồn thời gian và quy tắc kết thúc phiên**. Một thay đổi trong tracking có thể làm số phiên tăng/giảm dù hành vi thực tế của người dùng không đổi; từ đó làm sai phân tích funnel, thời lượng sử dụng, tỷ lệ booking trên phiên hoặc đánh giá A/B test.

Bài thuộc chương **Theo dõi sự kiện sản phẩm**, trong module **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và đưa ra khuyến nghị có căn cứ. Nội dung hướng dẫn lập **session contract**, ghi nhận và nối sự kiện theo thời gian, xử lý chuyển thiết bị/đăng nhập/gián đoạn, kiểm tra độ nhạy với ngưỡng bất hoạt, và bàn giao định nghĩa KPI để nhóm sản phẩm ra quyết định đúng.

**Toàn bộ người dùng, thiết bị, sự kiện, booking và thời điểm trong bài là dữ liệu giả định**, không phải log người dùng thật. Mã Python chỉ phục vụ người học tự thực hành; lượt biên soạn này **không thực thi Python hoặc chạy bước QA học thuật chuyên môn**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **event, activity, session, journey, device visit, account visit** và **booking outcome**.
2. Viết định nghĩa **analytics session theo tài khoản** và **device-scoped session**; giải thích vì sao số phiên khác nhau.
3. Chọn chính sách **timeout sau bất hoạt** và xác định rõ quy tắc ở biên: **khoảng cách ≥30 phút bắt đầu phiên mới**.
4. Giải thích sự khác biệt giữa **event time**, **received/ingestion time** và **thời điểm xử lý lại dữ liệu**.
5. Đánh giá cách ghép Web–App khi có **cùng user_id được xác thực**, và cách xử lý **anonymous ID → login** theo một chính sách bảo vệ quyền riêng tư.
6. Tách **sự kiện tạo/duy trì phiên** khỏi **sự kiện outcome** phát sinh muộn ở backend.
7. Tạo session ID từ sự kiện đã chống trùng, sắp thứ tự và gắn **actor_key**, không dùng thứ tự log đến pipeline làm thứ tự hành vi.
8. Tính và đối soát **số phiên, số sự kiện hợp lệ, số thiết bị mỗi phiên, thời điểm bắt đầu/kết thúc và conversion theo phiên**.
9. Phát hiện **đếm đôi retry**, missing activity, timestamp lệch, out-of-order, late events, identity changes và rủi ro session ID bị tái đánh số khi backfill.
10. Thực hiện **sensitivity analysis** với ngưỡng 15/30/60 phút và giải thích tác động lên KPI.
11. Lập kế hoạch versioning, monitoring, kiểm thử biên, watermark và báo cáo tác động khi thay đổi định nghĩa phiên.
12. Nêu rõ những kết luận **không thể suy ra** từ sessionization: không tự đo attention, không tự xác nhận một người thật, không chứng minh nhân quả.

## 2. Bốn khái niệm cần tách trước khi tính KPI

| Khái niệm | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Event** | Bản ghi của một hiện tượng tại một thời điểm | `listing_view`, `checkout_clicked`, `booking_confirmed` |
| **Qualified activity** | Event được hợp đồng tracking cho phép **khởi tạo/duy trì phiên** | Trang đã mở, tin đã được xem, thao tác checkout |
| **Session** | Một chuỗi qualified activities của một **phạm vi định danh** theo quy tắc ranh giới thời gian đã chốt | Chuỗi xem tin trong cùng lần sử dụng |
| **Journey** | Hành trình giải quyết mục tiêu có thể đi qua **nhiều phiên, nhiều thiết bị, nhiều ngày** | Tìm chỗ ở → so sánh → hỏi chủ nhà → đặt thành công |

**Một journey không nhất thiết chỉ có một session.** Một booking có thể đến từ chuỗi tìm kiếm nhiều ngày; nếu KPI là **booking per session**, cần quy tắc attribution riêng. Không tùy tiện gộp mọi event liên quan một booking thành “một phiên dài nhiều ngày”.

### 2.1. “Phiên” không phải là một đối tượng có sẵn trong tự nhiên

Phiên là **quy ước đo lường**. Hai công cụ analytics có thể cho hai số phiên khác nhau nếu dùng:

- khóa định danh khác nhau: browser cookie, device ID, account ID;
- timeout khác nhau: 15, 30, 60 phút;
- quy tắc reset lúc nửa đêm khác nhau;
- cách tính event foreground, background, heartbeat;
- cách xử lý đổi campaign/source hoặc app relaunch;
- cách nối sự kiện trước/sau login;
- xử lý late events và out-of-order không giống nhau.

Vì vậy báo cáo **“session giảm 8%”** chỉ có ý nghĩa khi session definition nhất quán giữa hai kỳ, hai nhóm A/B và các bản triển khai.

### 2.2. Phân biệt session, visit và thời lượng

- **Session count:** số chuỗi hoạt động theo contract.
- **Event count:** số sự kiện logic hợp lệ; retry của một event không phải hành vi mới.
- **Active span:** thời gian giữa **qualified activity cuối và đầu** trong phiên.
- **Engaged time:** thời gian tương tác thực, cần tín hiệu foreground/visibility/focus hợp lệ; **không tự bằng active span**.
- **Session conversion:** tỷ lệ phiên được gắn với ít nhất một booking theo attribution rule; **không tự bằng conversion theo user hoặc theo exposure**.

Nếu phiên chỉ có một activity, active span theo cách tính `last-first` bằng **0 phút**, nhưng không suy ra người đó không đọc trang. Muốn đo thời gian xem cần một instrumentation khác.

## 3. Hai cấp độ ranh giới phiên khi người dùng đổi thiết bị

### 3.1. Device-scoped session

Một phiên theo thiết bị được xác định từ chuỗi activity trên **cùng thiết bị trong cùng phạm vi định danh**. Khi khách chuyển từ Web sang App, phiên Web và App **được tách**.

Ví dụ:

~~~text
09:00  Web / user:u1   page_view
09:07  Web / user:u1   listing_view
09:12  App / user:u1   listing_view
09:20  App / user:u1   checkout_clicked

Device-scoped:
- user:u1 + Web: phiên D1 (09:00–09:07)
- user:u1 + App: phiên D2 (09:12–09:20)
~~~

Cách này hữu ích khi phân tích **trải nghiệm theo thiết bị hoặc bề mặt sản phẩm**. Nhưng nếu quản lý muốn biết “một lần ghé ứng dụng của người dùng”, nó có thể chia một hành trình liền mạch thành hai phiên.

### 3.2. Account-scoped analytics session

Nếu cả Web và App đều có **cùng user_id đã xác thực**, và chính sách cho phép nối hoạt động đa thiết bị, ta có thể dùng **user_id** làm phạm vi định danh để phân phiên trên timeline hợp nhất.

~~~text
09:00  Web / user:u1
09:07  Web / user:u1      gap 7 phút
09:12  App / user:u1      gap 5 phút — vẫn cùng phiên
09:20  App / user:u1      gap 8 phút — vẫn cùng phiên

Account-scoped:
- user:u1: một phiên U1 (09:00–09:20), có 2 thiết bị
~~~

Đây là **một phiên analytics theo tài khoản**, không bảo đảm người thật chỉ sử dụng một thiết bị tại một thời điểm. Nếu cùng account được dùng đồng thời trên hai thiết bị, việc hợp nhất hoạt động có thể tạo một phiên dài hơn, không phù hợp với KPI “thời gian trên mỗi thiết bị”.

### 3.3. Một câu hỏi kinh doanh có thể cần cả hai KPI

| Câu hỏi | Phạm vi phiên phù hợp hơn | Vì sao |
| --- | --- | --- |
| Bao nhiêu lần trải nghiệm được mở trên App? | Device-scoped/App-scoped | Đếm đúng visit theo bề mặt |
| Một tài khoản đã có bao nhiêu đợt tương tác liên tiếp? | Account-scoped, có user ID xác thực | Có thể nối Web–App |
| Một giao dịch phát sinh qua hành trình nào? | Journey/transaction attribution | Có thể vượt qua nhiều session |
| Phiên nào có crash? | Device/app-scoped, crash event | Crash gắn thiết bị/vòng đời app |
| Conversion theo người dùng trong A/B test randomize bằng account? | **User-level ITT**, không thay mẫu số bằng session | Giữ đơn vị randomization |
| Booking trên 100 phiên App? | App-scoped session và attribution nhất quán | Đơn vị KPI là phiên App |

**Không so trực tiếp** số phiên account-scoped với device-scoped như thể cả hai có cùng mẫu số. Nên đặt tên metric rõ, chẳng hạn `account_sessions_30m_v1` và `device_sessions_30m_v1`.

## 4. Hợp đồng đo lường của ví dụ

Bài chọn quy tắc chính:

> **Phiên theo actor:** mọi qualified activity có cùng actor đã được xác định đáng tin cậy, được xếp theo **event time**. Một phiên mới bắt đầu ở event đầu tiên của actor hoặc khi khoảng cách từ **qualified activity trước đó** đến event hiện tại **lớn hơn hoặc bằng 30 phút**. **Đổi thiết bị không tự tách phiên** nếu actor là cùng tài khoản đã xác thực. Đổi actor từ anonymous sang authenticated **tách phiên** theo chính sách mặc định của bài.

### 4.1. Bảng contract

| Trường/Quy tắc | Định nghĩa áp dụng |
| --- | --- |
| `event_id` | Khóa **sự kiện logic** dùng chống retry, ổn định qua gửi lại |
| `event_name` | Tên sự kiện nằm trong event taxonomy có version |
| `event_at_utc` | Thời điểm event thật sự xảy ra, chuẩn UTC theo nguồn đáng tin |
| `received_at_utc` | Thời điểm pipeline nhận log; dùng theo dõi lateness, **không dùng thay event time mặc định** |
| `user_id` | ID tài khoản **đã xác thực**, khi có |
| `anonymous_id` | ID giả danh/cookie/installation, có phạm vi và thời hạn riêng |
| `device_id` | ID thiết bị/installation đã giảm nhận dạng, theo chính sách phù hợp |
| `actor_key` | `user:<id>` nếu đã xác thực; ngược lại `anon:<id>` |
| **Activity events** | `page_view, listing_view, checkout_clicked, app_opened, login_success` |
| **Outcome event** | `booking_confirmed`, được gắn attribution nhưng **không làm mới đồng hồ phiên** |
| **Ngưỡng timeout** | **30 phút**, tính giữa hai qualified activities liên tiếp của cùng actor |
| **Ranh giới đúng 30 phút** | Khoảng cách **≥30 phút** → **phiên mới** |
| **Tự động tách lúc nửa đêm?** | **Không** trong contract chính; chỉ tách theo timeout/identity |
| **Tự động tách khi chuyển Web ↔ App?** | **Không** với cùng `user_id` xác thực trong account-scoped |
| **Tách lúc anonymous → login?** | **Có** trong ví dụ; không nối ngược không có policy/consent |
| **Một hàng trong bảng kết quả** | Một **qualified activity** gắn `session_id`; có bảng tóm tắt một hàng/session |
| **Quy tắc attribution demo** | Booking được gắn phiên của **qualified activity gần nhất trước nó trong vòng dưới 30 phút**, cùng actor |
| **Bản đo** | `account_sessions_30m_v1`; phải version hóa khi đổi luật |

Quy tắc attribution cuối cùng chỉ nhằm minh họa kỹ thuật. Trong hệ thống thật, booking thường có thể được xác nhận **bất đồng bộ** nhiều phút/giờ sau khi checkout, vì vậy cần **booking_id, checkout_attempt_id, journey_id hoặc attribution window riêng**, không nên ép tất cả outcome vào quy tắc 30 phút nếu không hợp lý.

### 4.2. Đặt timeout theo activity hợp lệ, không phải mọi event

Một `page_view`, `listing_view` hoặc `checkout_clicked` phản ánh sự kiện tương tác được contract chấp nhận. Ngược lại:

- `booking_confirmed` có thể là callback từ server dù khách đã rời App;
- heartbeat tự động của SDK có thể tiếp tục ngay cả khi người dùng không thao tác;
- background sync, push notification delivery hay telemetry network có thể không phản ánh tương tác;
- app_foreground tự phát do hệ điều hành có thể khác `app_opened` do khách thật sự chủ động.

**Nếu mọi event làm mới timeout**, một booking callback sau 29 phút có thể giữ phiên sống lâu hơn, rồi sinh sai “một phiên dài” khi khách quay lại. Contract nên **định nghĩa whitelist hoạt động** và kiểm tra cơ chế phát của từng event. Trong ví dụ, `app_opened` được giả định **do người dùng chủ động mở App**, không phải một foreground event tự động.

### 4.3. Thời gian ở biên phải thống nhất

Giả sử qualified activity cuối ở **09:20:00**:

| Activity tiếp theo | Khoảng cách | Theo timeout **≥30 phút** |
| --- | ---: | --- |
| 09:49:59 | 29 phút 59 giây | **Cùng phiên** |
| **09:50:00** | **30 phút đúng** | **Phiên mới** |
| 09:50:01 | 30 phút 1 giây | **Phiên mới** |

Việc chọn **≥30** hay **>30** là quyết định contract cần ghi rõ. Với dữ liệu sát biên, hai cách có thể cho số phiên khác nhau. Bài dùng **≥30** xuyên suốt.

## 5. Ví dụ 17 event: đổi thiết bị, đúng 30 phút và đăng nhập

### 5.1. Timeline của ba người dùng/actor minh họa

Có ba tài khoản giả định `u1, u2, u3` và một anonymous ID `a99`. **Không được suy số actor = số người thật**: `a99` có thể là trạng thái chưa đăng nhập của người sau đó sử dụng tài khoản `u3`, nhưng ví dụ **không tự nối ngược**.

| Event | Thời điểm UTC | Actor | Thiết bị | Tên event | Vai trò |
| --- | --- | --- | --- | --- | --- |
| E001 | 01/11 09:00 | user:u1 | web01 | page_view | Activity |
| E002 | 01/11 09:07 | user:u1 | web01 | listing_view | Activity |
| E003 | 01/11 09:12 | user:u1 | app01 | listing_view | Activity, **đổi thiết bị** |
| E004 | 01/11 09:20 | user:u1 | app01 | checkout_clicked | Activity |
| E005 | 01/11 09:21 | user:u1 | app01 | booking_confirmed | **Outcome**, không reset timeout |
| E006 | **01/11 09:50** | user:u1 | app01 | app_opened | Activity, **30 phút từ E004** |
| E007 | 01/11 09:54 | user:u1 | app01 | listing_view | Activity |
| E008 | 02/11 08:00 | user:u1 | web01 | page_view | Activity, quay lại hôm sau |
| E009 | 01/11 10:00 | user:u2 | web02 | page_view | Activity |
| E010 | 01/11 10:29 | user:u2 | web02 | listing_view | Activity, sau 29 phút |
| E011 | **01/11 10:59** | user:u2 | web02 | listing_view | Activity, **30 phút từ E010** |
| E012 | 01/11 11:05 | user:u2 | web02 | checkout_clicked | Activity |
| E013 | 01/11 11:11 | user:u2 | web02 | booking_confirmed | **Outcome** |
| E014 | 01/11 12:00 | anon:a99 | app99 | app_opened | Activity chưa đăng nhập |
| E015 | 01/11 12:10 | anon:a99 | app99 | listing_view | Activity chưa đăng nhập |
| E016 | 01/11 12:12 | **user:u3** | app99 | login_success | Activity sau xác thực; **actor đổi** |
| E017 | 01/11 12:15 | user:u3 | app99 | booking_confirmed | **Outcome** |

Tất cả thời điểm đều thuộc **năm 2026**. Outcome E005, E013, E017 được định nghĩa có thể quy về hành động ngay trước đó để minh họa attribution; **không cho outcome làm activity**. Chuỗi ở E016 lưu cả anonymous ID cũ và user ID đã xác thực trong event để audit, nhưng actor chính **sau login** là `user:u3`.

### 5.2. Kết quả theo account-scoped (actor) với timeout 30 phút

| Actor | Phiên | Qualified activities | Bắt đầu → kết thúc activity | Số thiết bị |
| --- | --- | --- | --- | ---: |
| user:u1 | S01 | E001, E002, E003, E004 | 01/11 09:00 → 09:20 | **2** |
| user:u1 | S02 | E006, E007 | 01/11 09:50 → 09:54 | 1 |
| user:u1 | S03 | E008 | 02/11 08:00 | 1 |
| user:u2 | S01 | E009, E010 | 01/11 10:00 → 10:29 | 1 |
| user:u2 | S02 | E011, E012 | 01/11 10:59 → 11:05 | 1 |
| anon:a99 | S01 | E014, E015 | 01/11 12:00 → 12:10 | 1 |
| user:u3 | S01 | E016 | 01/11 12:12 | 1 |
| **Tổng** | **7 phiên** | **14 activity events** | | |

Đối soát:

- 17 event logic = **14 qualified activities + 3 outcome events**.
- `u1` có **3 account-scoped sessions**.
- `u2` có **2 sessions**.
- Anonymous `a99` và tài khoản `u3` **mỗi actor 1 session**, do không nối ngược ở login.
- Có **3 booking confirmed**, trong ví dụ được gắn vào ba phiên khác nhau.

**E006 tách phiên u1:** đồng hồ hoạt động cuối ở E004 **09:20**, không phải E005 **09:21**, nên E006 09:50 cách activity trước đúng **30 phút**. Nếu nhầm coi E005 là activity, gap từ 09:21 đến 09:50 là **29 phút** và phiên bị **gộp sai**.

### 5.3. Nếu đo theo thiết bị, cùng dữ liệu thành tám phiên

Với khóa **(actor, device_id)**:

- `u1 / web01`: hai phiên (01/11 sáng và 02/11 sáng).
- `u1 / app01`: hai phiên (09:12–09:20 và 09:50–09:54).
- `u2 / web02`: hai phiên.
- `a99 / app99`: một phiên.
- `u3 / app99`: một phiên.

Tổng **8 device-scoped sessions** so với **7 actor-scoped sessions**.

Không có hành vi mới nào được thêm vào. **Chỉ định nghĩa đơn vị phiên khác nhau** tạo chênh lệch KPI. Nếu tính 3 phiên có booking trên 7 phiên theo actor, tỷ lệ là \(3/7\approx42{,}86\%\). Trên 8 phiên device-scoped của cùng ví dụ, nếu 3 outcome được gắn đúng về thiết bị chứa hành động checkout/login, tỷ lệ là \(3/8=37{,}50\%\).

Sự khác biệt **42,86% và 37,50%** là **chênh định nghĩa mẫu số**, không phải hiệu suất sản phẩm đột nhiên giảm khi đổi cách phân tích.

## 6. Định danh qua nhiều thiết bị: điều gì được nối, điều gì không?

### 6.1. User ID xác thực là cơ sở mạnh hơn device ID

Nếu user đăng nhập Web và App bằng **cùng tài khoản**, nền tảng có thể xác định đó là **cùng account**. Theo contract account-scoped, các activity được gộp lên timeline của account và áp quy tắc timeout 30 phút.

Nhưng cùng account **không bảo đảm cùng một người thật** nếu có chia sẻ tài khoản. Cần mô tả rõ **“theo tài khoản”**, tránh khẳng định “theo cá nhân” khi không có cơ sở.

### 6.2. Anonymous ID không tự nối được đa thiết bị

Cookie của Web có thể khác installation ID của App. Không có xác thực hoặc một liên kết deterministic đáng tin, **không được đoán** hai anonymous ID là cùng người dựa vào IP, vị trí, fingerprint hoặc thời gian gần nhau.

Những phương pháp phỏng đoán danh tính có thể:

- nối nhầm hai người vào một phiên;
- tạo sai conversion attribution;
- phát sinh rủi ro quyền riêng tư, chính sách và pháp lý;
- làm KPI thiếu tính tái lập khi thuật toán nhận diện thay đổi.

Ưu tiên **định danh đã được cho phép, ít dữ liệu nhất cần thiết, access control và retention rõ**. Không dùng dữ liệu nhạy cảm hoặc kỹ thuật fingerprint chỉ để “làm đẹp” session count.

### 6.3. Anonymous → login: hai chính sách hợp lệ, nhưng phải chọn một

**Chính sách A — không nối ngược (bài đang dùng):**

~~~text
12:00  anon:a99   app_opened   → anonymous session A1
12:10  anon:a99   listing_view → vẫn A1
12:12  user:u3    login_success → authenticated session U1
12:15  user:u3    booking_confirmed → outcome thuộc U1
~~~

Ưu điểm: hạn chế nối lại lịch sử chưa xác thực và dễ audit. Nhược điểm: một hành trình liên tục có thể thành hai session ở cấp actor. **Số phiên có thể tăng vì chuyển định danh**, không phải vì khách nghỉ 30 phút.

**Chính sách B — nối ngược có kiểm soát:** nếu backend cung cấp mapping xác thực, có quyền xử lý phù hợp và định nghĩa rõ **khoảng thời gian được gắn lại**, có thể liên kết event anonymous gần login với account. Khi đó phiên có thể được gộp, nhưng phải xác minh:

- bằng chứng mapping thuộc **cùng identity context** và không có nhiều tài khoản dùng chung thiết bị;
- giới hạn phạm vi thời gian retroactive, tránh nối toàn bộ lịch sử của một thiết bị chia sẻ;
- quy tắc hủy liên kết, logout, chuyển account và quyền riêng tư;
- metric version, recompute và rủi ro **session_id thay đổi khi stitch**.

**Không xem hai chính sách là cách hiển thị khác nhau của cùng KPI.** Nếu sản phẩm chuyển từ A sang B, cần đổi phiên bản metric và cung cấp bảng bridge trước/sau.

### 6.4. Logout và chuyển tài khoản trên cùng thiết bị

Khi một thiết bị logout account `u1` và login `u2`, tuyệt đối không để session theo device vô tình gộp hai tài khoản thành một actor nếu mục đích là **account session**. Với khóa actor, identity change tự tạo hai dòng phiên khác nhau.

Nếu cần metric “số lần mở App trên một thiết bị” thuần túy, có thể dùng khóa device không kèm account; nhưng metric đó **không phù hợp cho conversion theo account** và có rủi ro nhập nhằng dữ liệu nếu thiết bị dùng chung.

## 7. Event time, ingestion time và thứ tự sự kiện

### 7.1. Đừng phiên hóa theo thứ tự log đến pipeline

Một event có thể xảy ra ở 09:12 nhưng tới server sau event 09:20 vì kết nối mạng yếu hoặc retry. Nếu xếp theo `received_at_utc` và tạo session từ thứ tự nhận log, tính khoảng thời gian sẽ sai.

Thủ tục chuẩn:

1. Chốt **nguồn event timestamp được tin cậy** và cách xử lý clock skew.
2. Thu thập `event_id` đủ để loại retry; phát hiện payload mâu thuẫn cùng ID.
3. Sắp theo **actor, event_at_utc**, dùng tie-break deterministic khi timestamp trùng.
4. Xác định **qualified activity events**.
5. Tính khoảng cách từ activity liền trước **trong cùng scope**.
6. Gán session và xuất bảng kết quả **có version**.

### 7.2. Client clock drift

Nếu điện thoại sai đồng hồ +10 phút, một `app_opened` có thể được ghi **sau một event thực sự xảy ra muộn hơn**. Biện pháp:

- ưu tiên timestamp server có semantics phù hợp khi có;
- lưu cả client event time, server receipt time và clock offset nếu hệ thống hỗ trợ;
- quarantine thời điểm “trong tương lai” bất thường;
- đối soát session boundary qua thiết bị với clock skew;
- không sửa event time không có chứng cứ hoặc âm thầm chọn timestamp thuận lợi.

**Nhiều nguồn thời gian trộn không nhất quán** có thể khiến chính sự kiện chuyển Web→App bị tách sai.

### 7.3. Ranh giới ngày và múi giờ

Trong contract này không có rule “qua 00:00 phải tách”. Nếu qualified activity ở **23:58** và tiếp ở **00:05 hôm sau** cùng actor, gap 7 phút nên **cùng phiên**. Nếu báo cáo theo ngày, hãy chọn quy tắc rõ:

- gắn session vào **ngày bắt đầu** (session-start attribution);
- hoặc tách các khoảng hoạt động để tính metrics theo ngày, nhưng **không tái định nghĩa số session**;
- múi giờ báo cáo là UTC hay địa phương, nhất quán qua các kỳ.

Việc dashboard theo ngày hiển thị một phiên bắt đầu hôm qua nhưng có hoạt động hôm nay **không phải lỗi** nếu đã chọn ngày bắt đầu làm chiều thống kê.

## 8. Event nào kéo dài phiên, event nào chỉ được gắn vào phiên?

| Event | Qualified activity trong ví dụ? | Lý do |
| --- | --- | --- |
| `page_view` | **Có** | Trang được mở bởi người dùng theo rule |
| `listing_view` | **Có** | Tin được xem |
| `checkout_clicked` | **Có** | Hành động có chủ đích |
| `app_opened` | **Có** | Chỉ ghi khi người dùng thực sự mở App |
| `login_success` | **Có**, sau khi xác thực | Bắt đầu activity trong actor mới |
| `booking_confirmed` từ backend | **Không** | Outcome có thể xảy ra bất đồng bộ |
| `heartbeat` | **Không** theo rule đơn giản | Có thể là tín hiệu tự động không phản ánh engagement |
| `push_delivered` | **Không** | Delivery không phải người dùng tương tác |
| `background_sync` | **Không** | Tác vụ hệ thống |
| `crash_reported` | **Không** | Guardrail, có thể nhận sau khi App đóng |

**Ghi chú:** `booking_success_viewed` do UI render có thể là **activity riêng** nếu hệ thống ghi nhận thật, nhưng **không đồng nhất** event này với trạng thái `booking_confirmed` từ backend.

### 8.1. Gắn booking đúng với hành trình

Trong notebook, ba booking đều đến gần sau action, nên dùng một quy tắc minh họa:

> Với mỗi booking, lấy **qualified activity gần nhất của cùng actor ở hoặc trước event time**, cách booking **dưới 30 phút**, rồi gán outcome vào session chứa activity ấy.

Đây là một **nearest-prior-activity attribution heuristic**, không có nghĩa phiên tạo ra booking. Trong hệ thống thật nên ưu tiên mapping theo **transaction ID/checkout ID** hoặc event chain xác thực; nếu booking confirm sau nhiều giờ, cần outcome window riêng và trạng thái **“unattributed”**, không ép vào phiên gần nhất bất kỳ.

### 8.2. Không trộn session conversion với user conversion

- **User conversion**: số account có booking / số account đủ điều kiện; yêu cầu định nghĩa người dùng và thời gian.
- **Session conversion**: số phiên có booking được quy / số phiên phù hợp; phụ thuộc session contract và attribution.
- **Booking count per session**: tổng booking được quy / số phiên; khác xác suất phiên có ít nhất một booking.

Một account có thể tạo **3 phiên tìm kiếm và 1 booking**, vậy conversion per session khác conversion per account. Nếu A/B randomize theo user, primary ITT không nên đổi thành **session-conversion** chỉ vì chart theo phiên đẹp hơn.

## 9. Tại sao backfill có thể thay đổi cả session_id?

Giả sử tại lúc báo cáo, chuỗi `u1` đã có:

~~~text
09:20  checkout_clicked  [session 1]
09:50  app_opened        [session 2]  (gap 30 phút)
~~~

Sau đó một `listing_view` xảy ra lúc **09:40** nhưng **đến pipeline muộn**:

~~~text
09:20  checkout_clicked  [session 1]
09:40  listing_view      [session 1]  (gap 20 phút)
09:50  app_opened        [session 1]  (gap 10 phút)
~~~

Sự kiện 09:40 **nối cầu** hai đoạn: từ **hai phiên trở thành một phiên**. Nếu session ID được tính bằng thứ tự `actor/s01, actor/s02...`, phiên cũ `s02` bị nhập vào `s01`, và các phiên phía sau có thể **đổi số thứ tự**.

Vì thế:

- sessionization phải có **event-time watermark/allowed lateness** phù hợp;
- nếu hỗ trợ backfill, phải có chiến lược **versioning hoặc ánh xạ lại session IDs**;
- bảng booking attribution, funnel và dashboard downstream phải được **recompute đồng bộ**;
- log thay đổi số phiên trước/sau backfill thay vì coi đó là thay đổi hành vi người dùng;
- không gắn session ID suy ra theo thứ tự vào hồ sơ vĩnh viễn như một danh tính bất biến.

**Một hệ thống production có thể cấp session token từ client/server** để tạo ID ổn định hơn, nhưng vẫn cần kiểm tra timeout, session reuse, logout, đa thiết bị và tình huống client offline; token không tự giải quyết mọi vấn đề ranh giới.

## 10. Thực hành Python: dựng dữ liệu và so hai cách phiên hóa

Bộ mã dùng **pandas và NumPy**. Cùng một bảng 17 sự kiện giả định, người học tạo hai KPI:

- `account_sessions_30m_v1`: phân phiên theo `actor_key`; Web và App có thể cùng phiên nếu cùng account đã xác thực.
- `device_sessions_30m_v1`: phân phiên theo `actor_key + device_id`; đổi thiết bị tách phiên.

Các ô có assertion để đối soát, nhưng **mã không được chạy ở lượt biên soạn**. Nếu môi trường pandas có khác biệt phiên bản, cần kiểm chứng khi học/Content QA; không dùng số liệu dựng để tuyên bố KPI của một sản phẩm thực.

### Ô 1 — Cấu hình và bảng 17 event

~~~python
import numpy as np
import pandas as pd

INACTIVITY_TIMEOUT = pd.Timedelta(minutes=30)
SESSION_DEFINITION_VERSION = "account_sessions_30m_v1"

ACTIVITY_EVENTS = {
    "page_view",
    "listing_view",
    "checkout_clicked",
    "app_opened",
    "login_success",
}
OUTCOME_EVENTS = {"booking_confirmed"}

event_rows = [
    # event_id, time (UTC), user_id, anonymous_id, device_id, event_name
    ("e001", "2026-11-01T09:00:00Z", "u1", None, "web01", "page_view"),
    ("e002", "2026-11-01T09:07:00Z", "u1", None, "web01", "listing_view"),
    ("e003", "2026-11-01T09:12:00Z", "u1", None, "app01", "listing_view"),
    ("e004", "2026-11-01T09:20:00Z", "u1", None, "app01", "checkout_clicked"),
    ("e005", "2026-11-01T09:21:00Z", "u1", None, "app01", "booking_confirmed"),
    ("e006", "2026-11-01T09:50:00Z", "u1", None, "app01", "app_opened"),
    ("e007", "2026-11-01T09:54:00Z", "u1", None, "app01", "listing_view"),
    ("e008", "2026-11-02T08:00:00Z", "u1", None, "web01", "page_view"),

    ("e009", "2026-11-01T10:00:00Z", "u2", None, "web02", "page_view"),
    ("e010", "2026-11-01T10:29:00Z", "u2", None, "web02", "listing_view"),
    ("e011", "2026-11-01T10:59:00Z", "u2", None, "web02", "listing_view"),
    ("e012", "2026-11-01T11:05:00Z", "u2", None, "web02", "checkout_clicked"),
    ("e013", "2026-11-01T11:11:00Z", "u2", None, "web02", "booking_confirmed"),

    ("e014", "2026-11-01T12:00:00Z", None, "a99", "app99", "app_opened"),
    ("e015", "2026-11-01T12:10:00Z", None, "a99", "app99", "listing_view"),
    # Login event lưu anonymous_id cũ cho audit nhưng actor là user:u3.
    ("e016", "2026-11-01T12:12:00Z", "u3", "a99", "app99", "login_success"),
    ("e017", "2026-11-01T12:15:00Z", "u3", None, "app99", "booking_confirmed"),
]

events = pd.DataFrame(event_rows, columns=[
    "event_id", "event_at_utc",
    "user_id", "anonymous_id", "device_id", "event_name",
])
events["event_at_utc"] = pd.to_datetime(
    events["event_at_utc"], utc=True
)
events["received_at_utc"] = (
    events["event_at_utc"]
    + pd.to_timedelta(
        np.where(events["event_name"].isin(OUTCOME_EVENTS), 5, 1),
        unit="m",
    )
)
events["source"] = np.where(
    events["event_name"].isin(OUTCOME_EVENTS),
    "booking_backend",
    "product_client",
)
events["schema_version"] = 1

assert len(events) == 17
assert events["event_id"].is_unique
assert events["event_name"].isin(
    ACTIVITY_EVENTS | OUTCOME_EVENTS
).all()
assert events["event_at_utc"].notna().all()
assert events["received_at_utc"].notna().all()
assert events["device_id"].notna().all()
print(events[["event_id", "event_at_utc", "event_name"]])
~~~

Ở production, `booking_confirmed` cần thêm `booking_id`, thời điểm trạng thái confirmed có hiệu lực và quy tắc chống đếm trùng **booking logic**. `event_id` chỉ đủ để xử lý retry cùng một event logic; nếu hệ thống sinh **hai event ID cho một booking**, phải dedupe bằng khóa nghiệp vụ.

### Ô 2 — Mô phỏng retry và log đến không đúng thứ tự

~~~python
retry = events.loc[
    events["event_id"].eq("e003")
].copy()

# Retry giữ nguyên event ID, nội dung và event time,
# nhưng đến pipeline muộn hơn 8 phút.
retry["received_at_utc"] += pd.Timedelta(minutes=8)

raw_events = (
    pd.concat([events, retry], ignore_index=True)
    .sample(frac=1, random_state=7)
    .reset_index(drop=True)
)

assert len(raw_events) == 18
assert raw_events["event_id"].duplicated().sum() == 1

canonical = (
    raw_events
    .sort_values(["received_at_utc", "event_id"],
                 kind="mergesort")
    .drop_duplicates("event_id", keep="first")
    .reset_index(drop=True)
)

assert len(canonical) == 17
assert canonical["event_id"].is_unique

print("Raw log rows:", len(raw_events))
print("Canonical events:", len(canonical))
~~~

**Chống trùng theo event ID trước sessionization.** Không dùng `COUNT(*)` trên log retry để suy số activity; sự kiện retry E003 không phải lần xem tin mới.

Nếu hai bản ghi có **cùng event ID nhưng payload xung đột**, hệ thống production nên quarantine/điều tra, không đơn giản chọn bản đầu/đến sớm là đúng.

### Ô 3 — Kiểm tra payload, identity và thời gian

~~~python
# Một event ID logic có payload chính nhất quán giữa các lần retry.
payload_fields = [
    "event_at_utc", "event_name",
    "user_id", "anonymous_id", "device_id", "source",
]
payload_variants = raw_events.groupby(
    "event_id", dropna=False
)[payload_fields].nunique(dropna=False)

assert payload_variants.le(1).all().all()

# Một event cần có ít nhất một định danh hợp lệ theo contract.
assert (
    canonical["user_id"].notna()
    | canonical["anonymous_id"].notna()
).all()

assert canonical["received_at_utc"].ge(
    canonical["event_at_utc"]
).all()
assert canonical["schema_version"].eq(1).all()

# Trong ví dụ, chỉ E016 có cả account và anonymous ID.
dual_identity = canonical.loc[
    canonical["user_id"].notna()
    & canonical["anonymous_id"].notna()
]
assert dual_identity["event_id"].tolist() == ["e016"]

print("Event contract checks: PASS")
~~~

Trong sản phẩm thật, **received_at < event_at** có thể xảy ra do clock skew, không nên sửa âm thầm. Hãy xác định ngưỡng sai lệch được phép, quarantine, sử dụng timestamp nguồn đáng tin và ghi lại số event bị loại.

### Ô 4 — Sinh actor key, tách identity trước và sau login

~~~python
canonical["actor_key"] = np.where(
    canonical["user_id"].notna(),
    "user:" + canonical["user_id"].fillna(""),
    "anon:" + canonical["anonymous_id"].fillna(""),
)

assert set(canonical["actor_key"]) == {
    "user:u1", "user:u2", "anon:a99", "user:u3"
}

login_row = canonical.loc[
    canonical["event_id"].eq("e016")
].iloc[0]
assert login_row["actor_key"] == "user:u3"
assert login_row["anonymous_id"] == "a99"

before_login = canonical.loc[
    canonical["event_id"].eq("e015")
].iloc[0]
assert before_login["actor_key"] == "anon:a99"

print(canonical[[
    "event_id", "user_id", "anonymous_id",
    "device_id", "actor_key",
]].sort_values("event_id").to_string(index=False))
~~~

Trong contract **không nối ngược**, login thay đổi actor key nên tạo **phiên authenticated mới** dù chỉ cách hoạt động anonymous 2 phút. Sự kiện E016 giữ `anonymous_id` để audit sự chuyển tiếp, nhưng không tự gộp lịch sử.

### Ô 5 — Chỉ activity đủ điều kiện mới được phiên hóa

~~~python
canonical["is_qualified_activity"] = (
    canonical["event_name"].isin(ACTIVITY_EVENTS)
)

activity = canonical.loc[
    canonical["is_qualified_activity"]
].copy()

outcomes = canonical.loc[
    canonical["event_name"].isin(OUTCOME_EVENTS)
].copy()

assert len(activity) == 14
assert len(outcomes) == 3
assert len(activity) + len(outcomes) == len(canonical)
assert not activity["event_id"].isin(
    outcomes["event_id"]
).any()

assert set(outcomes["event_id"]) == {
    "e005", "e013", "e017"
}

print(activity["event_name"].value_counts())
~~~

Đây là **bước định nghĩa chính sách**, không chỉ là lọc dữ liệu kỹ thuật. Nếu đổi whitelist và đưa outcome backend/heartbeat vào activity, số phiên sẽ đổi; phải version metric và so sánh trước/sau.

### Ô 6 — Hàm gán session theo khóa phạm vi bất kỳ

~~~python
def assign_sessions(frame, partition_keys, timeout_minutes=30):
    """Sessionize qualified activities, bắt đầu phiên khi gap >= timeout."""
    if not partition_keys:
        raise ValueError("Cần khóa phạm vi phiên")
    if timeout_minutes <= 0:
        raise ValueError("Timeout phải dương")
    if frame.empty:
        raise ValueError("Demo này cần ít nhất một activity")

    order_cols = list(partition_keys) + [
        "event_at_utc", "event_id"
    ]
    work = (
        frame.sort_values(order_cols, kind="mergesort")
        .copy()
    )

    previous = (
        work.groupby(partition_keys, dropna=False)[
            "event_at_utc"
        ].shift(1)
    )
    gap = work["event_at_utc"] - previous

    work["previous_activity_at_utc"] = previous
    work["gap_minutes"] = gap.dt.total_seconds() / 60
    work["starts_new_session"] = (
        previous.isna()
        | gap.ge(pd.Timedelta(minutes=timeout_minutes))
    )
    work["session_seq"] = (
        work.groupby(partition_keys, dropna=False)[
            "starts_new_session"
        ].cumsum()
        .astype(int)
    )

    # ID deterministic với snapshot và quy tắc hiện tại.
    # KHÔNG bảo đảm giữ nguyên sau khi late event được backfill.
    prefix = (
        work[partition_keys].astype(str)
        .agg("|".join, axis=1)
    )
    work["session_id"] = (
        prefix
        + "/s"
        + work["session_seq"].astype(str).str.zfill(2)
    )

    assert work["session_id"].notna().all()
    assert work["session_seq"].ge(1).all()
    return work
~~~

Công thức cơ bản cho activity \(e_j\) sau khi sắp cùng actor:

\[
\text{new\_session}_j
=
\begin{cases}
1, & j=1\text{ của actor},\\
1, & t_j-t_{j-1}\ge30\text{ phút},\\
0, & t_j-t_{j-1}<30\text{ phút}.
\end{cases}
\]

Khi đổi actor hoặc thay partition keys, xử lý bắt đầu từ **một nhóm khác** nên có session mới, không cần thêm điều kiện “identity changed” thủ công vào cùng nhóm.

### Ô 7 — Account-scoped session và kiểm tra đúng 30 phút

~~~python
account_activity = assign_sessions(
    activity, ["actor_key"], timeout_minutes=30
)

account_session_counts = (
    account_activity.groupby("actor_key")["session_id"]
    .nunique()
    .to_dict()
)

assert account_session_counts == {
    "anon:a99": 1,
    "user:u1": 3,
    "user:u2": 2,
    "user:u3": 1,
}
assert account_activity["session_id"].nunique() == 7

# E006 cách hoạt động E004 đúng 30 phút: session mới.
e004 = account_activity.loc[
    account_activity["event_id"].eq("e004")
].iloc[0]
e006 = account_activity.loc[
    account_activity["event_id"].eq("e006")
].iloc[0]

assert np.isclose(e006["gap_minutes"], 30.0)
assert bool(e006["starts_new_session"])
assert e004["session_id"] != e006["session_id"]

# E010 đến từ E009 sau 29 phút: vẫn cùng session.
e010 = account_activity.loc[
    account_activity["event_id"].eq("e010")
].iloc[0]
assert np.isclose(e010["gap_minutes"], 29.0)
assert not bool(e010["starts_new_session"])

# E011 sau E010 đúng 30 phút: session mới.
e011 = account_activity.loc[
    account_activity["event_id"].eq("e011")
].iloc[0]
assert np.isclose(e011["gap_minutes"], 30.0)
assert bool(e011["starts_new_session"])

print(account_activity[[
    "event_id", "actor_key", "device_id",
    "gap_minutes", "session_id",
]].sort_values("event_id").to_string(index=False))
~~~

Điểm cần đối soát: E006 cách **activity** E004 đúng 30 phút. Nếu tính theo outcome E005 lúc 09:21 thì kết quả sai vì E005 không phải sự kiện duy trì phiên.

### Ô 8 — So trực tiếp account-scoped và device-scoped

~~~python
device_activity = assign_sessions(
    activity, ["actor_key", "device_id"],
    timeout_minutes=30,
)

assert account_activity["session_id"].nunique() == 7
assert device_activity["session_id"].nunique() == 8

# Với account scope, E002 (Web) và E003 (App) cùng session.
account_by_event = account_activity.set_index("event_id")
assert (
    account_by_event.loc["e002", "session_id"]
    == account_by_event.loc["e003", "session_id"]
)

# Với device scope, cùng hai event bị tách vì khác thiết bị.
device_by_event = device_activity.set_index("event_id")
assert (
    device_by_event.loc["e002", "session_id"]
    != device_by_event.loc["e003", "session_id"]
)

print("Account-scoped sessions:",
      account_activity["session_id"].nunique())
print("Device-scoped sessions:",
      device_activity["session_id"].nunique())
~~~

Lưu ý khóa device mode vẫn kèm `actor_key`. Vì thế E015 (anonymous) và E016 (authenticated) trên **cùng app99** vẫn thuộc **hai phiên khác nhau**, theo chính sách bảo vệ chuyển identity của bài.

### Ô 9 — Tóm tắt một hàng trên mỗi phiên

~~~python
session_table = (
    account_activity.groupby(
        ["actor_key", "session_id"],
        as_index=False,
    )
    .agg(
        session_start_utc=("event_at_utc", "min"),
        last_activity_utc=("event_at_utc", "max"),
        n_activity_events=("event_id", "nunique"),
        n_distinct_devices=("device_id", "nunique"),
    )
)

session_table["activity_span_minutes"] = (
    session_table["last_activity_utc"]
    - session_table["session_start_utc"]
).dt.total_seconds() / 60

assert len(session_table) == 7
assert int(session_table["n_activity_events"].sum()) == 14
assert np.isclose(
    session_table["activity_span_minutes"].sum(), 69.0
)
assert (
    session_table["n_distinct_devices"] >= 1
).all()

u1_cross_device = session_table.loc[
    session_table["actor_key"].eq("user:u1")
    & session_table["n_distinct_devices"].eq(2)
]
assert len(u1_cross_device) == 1

print(session_table.to_string(index=False))
~~~

**Tổng 69 phút** ở đây là **tổng active spans** của bảy phiên, không phải thời gian khách thực sự nhìn màn hình, không phải tổng engagement time, cũng không phải thời gian giữa tất cả các event đầu/cuối kể cả outcome. Phiên một activity có span 0 vẫn được đếm là một phiên.

### Ô 10 — Đối soát ranh giới thời gian và giờ UTC

~~~python
# Không session nào chứa hai activity liên tiếp cách >= timeout.
account_sorted = account_activity.sort_values([
    "actor_key", "event_at_utc", "event_id"
]).copy()

same_session_previous = (
    account_sorted.groupby("actor_key")["session_id"]
    .shift(1)
)
gap_m = account_sorted["gap_minutes"]

assert (
    gap_m.loc[
        same_session_previous.eq(account_sorted["session_id"])
    ] < 30
).all()

# Session start là qualified activity đầu tiên của mỗi session.
starts = account_sorted.loc[
    account_sorted["starts_new_session"]
]
assert len(starts) == 7
assert starts["session_id"].nunique() == 7

# Các timestamp đều là timezone-aware UTC.
assert str(
    account_sorted["event_at_utc"].dt.tz
) == "UTC"

print("Temporal boundary checks: PASS")
~~~

Kiểm tra biên cần chạy trên **event time đã chuẩn hóa**, không trộn ISO UTC và giờ địa phương không có timezone. Nếu báo cáo ngày theo Asia/Ho_Chi_Minh, hãy **chuyển múi giờ ở lớp reporting**, không sửa timestamp lịch sử trong dữ liệu gốc.

### Ô 11 — Gắn booking backend bằng activity gần nhất, không kéo dài phiên

~~~python
# Chỉ lấy activity để tìm anchor của booking.
right_activity = (
    account_activity[[
        "actor_key", "event_at_utc", "session_id"
    ]]
    .rename(columns={
        "event_at_utc": "activity_at_utc"
    })
    .sort_values("activity_at_utc")
)

left_bookings = (
    outcomes[[
        "event_id", "actor_key", "device_id", "event_at_utc"
    ]]
    .sort_values("event_at_utc")
)

booking_attribution = pd.merge_asof(
    left_bookings,
    right_activity,
    left_on="event_at_utc",
    right_on="activity_at_utc",
    by="actor_key",
    direction="backward",
    tolerance=INACTIVITY_TIMEOUT,
    allow_exact_matches=True,
)

# Tolerance của merge_asof là <=30 phút;
# contract attribution yêu cầu <30 phút.
eligible_link = (
    booking_attribution["activity_at_utc"].notna()
    & (
        booking_attribution["event_at_utc"]
        - booking_attribution["activity_at_utc"]
    ).lt(INACTIVITY_TIMEOUT)
)
booking_attribution["session_id"] = (
    booking_attribution["session_id"]
    .where(eligible_link)
)

assert len(booking_attribution) == 3
assert booking_attribution["session_id"].notna().all()
assert booking_attribution["session_id"].nunique() == 3

assert booking_attribution.set_index("event_id").loc[
    "e005", "session_id"
] == account_by_event.loc["e004", "session_id"]

print(booking_attribution.to_string(index=False))
~~~

Trong ví dụ, E005 được gắn với activity E004, E013 với E012 và E017 với E016. Không ai dùng sự kiện booking từ backend để reset timeout. Nếu outcome đến sau 30 phút hoặc có nhiều luồng checkout đồng thời, cách này có thể trả **NA** hoặc gắn nhầm; production cần transaction/checkout ID và **attribution policy riêng**.

### Ô 12 — KPI chuyển đổi theo phiên, lưu định nghĩa

~~~python
booked_session_ids = set(
    booking_attribution["session_id"].dropna()
)

session_table["has_attributed_booking"] = (
    session_table["session_id"].isin(booked_session_ids)
)

n_sessions_account = int(len(session_table))
n_booked_sessions_account = int(
    session_table["has_attributed_booking"].sum()
)
session_conversion_account = (
    n_booked_sessions_account / n_sessions_account
)

assert n_sessions_account == 7
assert n_booked_sessions_account == 3
assert np.isclose(session_conversion_account, 3 / 7)

print("Metric version:", SESSION_DEFINITION_VERSION)
print("Sessions:", n_sessions_account)
print("Booked sessions:", n_booked_sessions_account)
print("Session conversion:", round(
    100 * session_conversion_account, 2
), "%")
~~~

Con số **42,86%** là một tỷ lệ **theo phiên account-scoped** của bộ log rất nhỏ, không phải tỷ lệ user converted. Khi thay ngưỡng timeout, identity policy hoặc attribution, cả mẫu số và tử số có thể thay đổi. **Ghi version và phân tích độ nhạy** trước khi so với kỳ trước.

### Ô 13 — So 15, 30 và 60 phút trên cùng sự kiện

~~~python
sensitivity_rows = []

for timeout in [15, 30, 60]:
    res = assign_sessions(
        activity, ["actor_key"],
        timeout_minutes=timeout,
    )
    sensitivity_rows.append({
        "inactivity_timeout_min": timeout,
        "account_sessions": int(
            res["session_id"].nunique()
        ),
        "qualified_events": len(res),
    })

sensitivity = pd.DataFrame(sensitivity_rows)

assert sensitivity[
    "inactivity_timeout_min"
].tolist() == [15, 30, 60]
assert sensitivity["account_sessions"].tolist() == [
    8, 7, 5
]
assert sensitivity["qualified_events"].eq(14).all()

print(sensitivity.to_string(index=False))
~~~

| Timeout | Số phiên actor-scoped trong ví dụ | Vì sao |
| --- | ---: | --- |
| **15 phút** | **8** | Khoảng 29 phút trong `u2` cũng tách, các khoảng 30 phút vẫn tách |
| **30 phút** | **7** | Hai khoảng đúng 30 phút tạo phiên mới |
| **60 phút** | **5** | Các khoảng 29/30 phút nối lại; khoảng qua ngày của `u1` vẫn tách |

**Số qualified activity vẫn là 14**. Đổi timeout không làm khách thao tác ít đi; nó chỉ chia các event thành số phiên khác. Vì vậy KPI **events/session** hoặc **bookings/session** thay đổi khi định nghĩa timeout thay đổi, kể cả sản phẩm không có biến động.

### Ô 14 — Kiểm thử điều kiện biên bằng hoạt động giả lập

~~~python
base = pd.Timestamp("2026-11-01T09:20:00Z")
boundary = pd.DataFrame({
    "event_id": ["b001", "b002", "b003"],
    "event_at_utc": [
        base,
        base + pd.Timedelta(minutes=29, seconds=59),
        base + pd.Timedelta(minutes=59, seconds=59),
    ],
    "actor_key": ["test:user"] * 3,
    "device_id": ["test:device"] * 3,
})

# b002 cách b001: 29:59 -> cùng session.
# b003 cách b002: 30:00 -> phiên mới.
boundary_sessions = assign_sessions(
    boundary, ["actor_key"], timeout_minutes=30
)
by_id = boundary_sessions.set_index("event_id")

assert by_id.loc["b001", "session_id"] == (
    by_id.loc["b002", "session_id"]
)
assert by_id.loc["b003", "session_id"] != (
    by_id.loc["b002", "session_id"]
)
assert np.isclose(by_id.loc["b003", "gap_minutes"], 30.0)

print(boundary_sessions[[
    "event_id", "gap_minutes", "session_id"
]].to_string(index=False))
~~~

Test này ngăn lỗi **off-by-one ở ngưỡng 30 phút**. Nếu business chọn `>30` thay vì `>=30`, phải đổi contract lẫn test kỳ vọng, không chỉ sửa một dấu so sánh trong code rồi giữ nguyên tên metric.

### Ô 15 — Backfill một activity “nối cầu” và quan sát session đổi

~~~python
late_event = pd.DataFrame([{
    "event_id": "e018",
    "event_at_utc": pd.Timestamp("2026-11-01T09:40:00Z"),
    "received_at_utc": pd.Timestamp(
        "2026-11-03T08:00:00Z"
    ),
    "user_id": "u1",
    "anonymous_id": None,
    "device_id": "app01",
    "event_name": "listing_view",
    "source": "product_client",
    "schema_version": 1,
    "actor_key": "user:u1",
    "is_qualified_activity": True,
}])

assert late_event.loc[0, "received_at_utc"] > (
    late_event.loc[0, "event_at_utc"]
)
assert late_event["event_id"].eq("e018").all()

activity_after_backfill = pd.concat(
    [activity, late_event],
    ignore_index=True,
)

sessions_after_backfill = assign_sessions(
    activity_after_backfill,
    ["actor_key"],
    timeout_minutes=30,
)

assert len(activity_after_backfill) == 15
assert sessions_after_backfill["session_id"].nunique() == 6
assert (
    sessions_after_backfill.loc[
        sessions_after_backfill["actor_key"].eq("user:u1"),
        "session_id",
    ].nunique()
) == 2

print(
    "Original account sessions:",
    account_activity["session_id"].nunique(),
)
print(
    "After late event backfill:",
    sessions_after_backfill["session_id"].nunique(),
)
~~~

Sự kiện lúc **09:40** nối 09:20 và 09:50 thành một phiên, nên tổng phiên giảm **từ 7 xuống 6** dù chỉ **thêm một event**. Session ID theo sequence của các hoạt động sau đó có thể đổi. Nếu báo cáo cũ đã phát hành, cần chỉ rõ **bản ghi nhận theo watermark nào, bản reprocess nào** và các metric downstream đã được tính lại hay chưa.

### Ô 16 — Bảng QA và bàn giao session contract

~~~python
handoff = pd.DataFrame([{
    "session_definition": "account_sessions_30m_v1",
    "session_scope": "verified user or anonymous actor",
    "timeout_rule": "gap >= 30min between qualified activities",
    "cross_device_authenticated": "merge when same user and gap < 30m",
    "anonymous_to_login": "split; no retroactive stitching",
    "outcome_as_activity": False,
    "event_time_policy": "UTC event time; dedupe before sort",
    "raw_events_in_demo": len(raw_events),
    "canonical_events": len(canonical),
    "qualified_activity_events": len(activity),
    "outcome_events": len(outcomes),
    "account_sessions": int(
        account_activity["session_id"].nunique()
    ),
    "device_scoped_sessions": int(
        device_activity["session_id"].nunique()
    ),
    "booking_attributed_sessions": n_booked_sessions_account,
    "session_conversion_account": session_conversion_account,
    "late_event_recompute_possible": True,
}])

assert handoff.shape == (1, 16)
assert handoff.loc[0, "raw_events_in_demo"] == 18
assert handoff.loc[0, "canonical_events"] == 17
assert handoff.loc[0, "qualified_activity_events"] == 14
assert handoff.loc[0, "outcome_events"] == 3
assert handoff.loc[0, "account_sessions"] == 7
assert handoff.loc[0, "device_scoped_sessions"] == 8
assert handoff.loc[0, "booking_attributed_sessions"] == 3

print(handoff.to_string(index=False))
~~~

Một bảng bàn giao production còn cần **owner**, version client/server schema, danh sách event whitelist, chứng cứ ID mapping, watermark/allowed lateness, timezone hiển thị, cách phân phối dữ liệu người dùng chưa xác thực, nguồn booking, mô hình attribution và ngày áp dụng session definition.

## 11. Thiết kế luồng dữ liệu production có kiểm soát

~~~text
Product/Web/App event producers
     |
     v
Event ingest (event_id, source, event time, received time)
     |
     v
Validation / schema version / clock skew / payload conflicts
     |
     v
Idempotent deduplication by event_id
     |
     v
Identity policy (authenticated account / anonymous actor)
     |
     v
Activity whitelist and event-time reorder/watermark
     |
     +--> Outcomes & guardrails to separate tables
     |
     v
Sessionization at chosen scope, timeout, identity boundary
     |
     v
Session event mapping + session table + definition version
     |
     +--> Attribution by booking_id or separate stated rule
     |
     v
Metrics / QA / dashboards / data contracts
~~~

### 11.1. Đơn vị của từng bảng

| Bảng | Grain | Khóa/kiểm tra chính |
| --- | --- | --- |
| Raw events | Một lần log đến pipeline | ID raw/received timestamp, có thể retry |
| Canonical events | Một **event logic** sau dedupe | `event_id` duy nhất, payload chuẩn |
| Identity mapping | Mapping định danh có thời gian hiệu lực | Không tùy tiện nối lịch sử anonymous |
| Qualified activities | Một qualified event | `event_id` duy nhất, activity whitelist, actor key |
| Sessionized activities | Một qualified event + session ID | Mỗi activity có đúng một phiên trong một metric version |
| Session table | Một phiên | Session ID/version, actor, start/end, n events |
| Outcomes | Một booking logic/trạng thái | `booking_id`, thời điểm business event, không kéo dài session |
| Session outcome attribution | Một outcome → session hoặc unattributed | Attribution rule, transaction/checkout ID nếu có |

**Không** tạo bản tóm tắt session bằng INNER JOIN outcomes rồi quên các phiên không có booking: điều đó khiến **mẫu số conversion chỉ còn phiên có booking**, tạo KPI 100% sai hoàn toàn.

### 11.2. Quy trình xử lý late events

Có ít nhất hai chiến lược vận hành:

**Batch với watermark cố định:** chờ một độ trễ nhất định rồi chốt dữ liệu cho kỳ; các event quá muộn được đưa vào phiên bản tái xử lý hoặc bảng exception.

**Streaming với correction:** liên tục cập nhật session state khi event mới tới, có thể merge/split và phát **upsert/retraction** đến downstream. Cần transactionality, version và kiểm soát metric để tránh double count trên dashboard.

Nếu chỉ tính session ID bằng cách `row_number` trên bản log chưa chốt, việc backfill có thể đổi mã phiên một cách khó truy vết. Cần định nghĩa **session ID là khóa ổn định với event nào và trong phạm vi phiên bản nào**, hoặc có bảng ánh xạ từ phiên cũ sang phiên mới.

### 11.3. Giải quyết nhiều sự kiện có cùng timestamp

Hai event của cùng actor có thể có cùng `event_at_utc`. Nếu dùng thứ tự ngẫu nhiên, session ID hoặc “first touch” có thể thay đổi sau mỗi lần chạy.

Nên dùng tie-break rõ, ví dụ:

1. event time;
2. source-specific sequence number có tính nhất quán nếu có;
3. event ID ổn định.

Với cùng timestamp, gap = 0 nên thông thường **không tạo phiên mới** chỉ vì thứ tự hoán đổi. Nhưng **attribution event-first** hoặc sequence funnel vẫn có thể phụ thuộc vào thứ tự, cần rule riêng.

### 11.4. Device và user activity đồng thời

Một account có thể mở App và Web **cùng lúc**. Account-scoped có thể gộp thành một chuỗi; device-scoped tách. Nếu muốn đo **session engagement trên từng thiết bị**, không dùng active span của account-scoped vì nó có thể lấy activity từ thiết bị khác kéo dài phiên.

Có thể cần cả:

- **account session**: lượt tương tác theo tài khoản;
- **device session**: lượt tương tác trên thiết bị;
- **concurrent session overlap**: thời điểm hoạt động trùng giữa thiết bị;
- **journey ID**: chuỗi bước hướng tới cùng một booking, có logic riêng.

Không đặt một định nghĩa duy nhất làm chuẩn cho mọi metric.

## 12. Các trường hợp dễ sai cần kiểm thử trước launch

### 12.1. Đổi Web ↔ App

**Input:** authenticated account `u1` có event 09:07 Web, 09:12 App.

- Account-scoped: **cùng phiên** vì gap 5 phút.
- Device-scoped: **khác phiên** vì khóa thiết bị khác.

Nếu phân tích khác kỳ dùng một bên account scope và bên kia device scope, session count không còn so sánh trực tiếp.

### 12.2. Quay lại sau gián đoạn đúng timeout

**Input:** activity 09:20, backend outcome 09:21, activity 09:50.

- Đồng hồ từ qualified activity 09:20 → gap **30 phút**.
- Outcome backend không reset đồng hồ.
- Phiên mới bắt đầu 09:50.

Nếu hệ thống trả về cùng phiên, cần kiểm tra có lỡ dùng outcome như activity hoặc dùng dấu `>` thay cho `>=` không.

### 12.3. Người dùng ở trạng thái background

**Input:** khách thực sự tương tác 09:00, App chuyển background 09:05, SDK heartbeat mỗi 5 phút đến 10:00, khách quay lại 10:10.

Nếu heartbeat không được coi là activity, khoảng cách từ activity 09:00 đến 10:10 là **70 phút**: phiên mới. Nếu lấy heartbeat làm activity, phiên có thể bị kéo dài đến 10:10 dù không có tương tác.

Nhưng **heartbeat có thể dùng đo engaged time nếu có contract visibility/focus đáng tin**; loại khỏi session boundary không đồng nghĩa event vô dụng. Mục đích đo khác nhau cần quy tắc khác nhau.

### 12.4. Login trên thiết bị chia sẻ

Nếu một thiết bị `app99` hiển thị activity anonymous rồi login nhiều account khác nhau, nối ngược hết lịch sử thiết bị về account login cuối là **sai và rủi ro quyền riêng tư**.

Quy tắc mặc định của bài split actor. Nếu muốn stitch, phải có mapping deterministic và giới hạn thời gian/ownership; không nối theo thiết bị đơn thuần.

### 12.5. Logout, session token và cookie reset

Người dùng logout nhưng cookie cũ còn, hoặc SDK tạo lại device ID khi cài mới. Có thể sinh **phiên rời** hoặc **phiên nối sai**. Cần phân biệt:

- phiên analytics;
- phiên xác thực (auth session/token);
- vòng đời App;
- phiên cookie trên trình duyệt.

Chúng có thể có ngày hết hạn rất khác nhau; **không sử dụng “session ID” từ một hệ thống khác mà không xác nhận semantics**.

### 12.6. Booking đến muộn

Booking được confirmed ở backend hai giờ sau checkout. Theo contract 30 phút, không nên tự kéo dài analytics session hai giờ chỉ để có booking. Cần quy tắc attribution riêng theo checkout ID/booking ID, có cửa sổ business hợp lý và nhóm **unattributed** khi không nối được.

Đổi attribution rule có thể làm session conversion đổi dù sessionization giữ nguyên.

## 13. Cách đọc KPI sau khi chọn ranh giới phiên

### 13.1. Session count không phải user count

Trong ví dụ có bốn `actor_key`, trong đó một anonymous và ba authenticated, nhưng **không thể kết luận có bốn người thật khác nhau**. Với login, anonymous và account có thể thuộc cùng người; hoặc account dùng chung. KPI **distinct actors** phụ thuộc identity contract.

Đừng tự chia booking theo “bốn người” rồi gọi là tỷ lệ conversion theo người dùng.

### 13.2. Thời lượng phiên có thể bị kéo lệch

`session_end - session_start` cho biết **độ rộng khoảng giữa hai event hoạt động**, không phải thời gian trên màn hình. Một phiên chỉ có event 09:00 và 09:29 được đo span 29 phút dù khách có thể rời màn hình sau 10 giây. Khi cần engagement time, dùng heartbeat có điều kiện foreground/visibility, pause/resume và quy tắc chặn duration lớn.

### 13.3. Một metric version thay đổi cần bảng đối chiếu

Nếu từ 30 phút đổi sang 60 phút, theo ví dụ:

| Chỉ số | 30 phút | 60 phút |
| --- | ---: | ---: |
| Qualified activity events | **14** | **14** |
| Account-scoped sessions | **7** | **5** |
| Activities/session | **2,00** | **2,80** |

Tăng `activities/session` từ 2,00 lên 2,80 **không chứng minh khách tương tác nhiều hơn**; mẫu số phiên giảm vì định nghĩa. Với KPI business, nên tái tính lịch sử theo cùng version hoặc ghi **break in series** và không so trước/sau như một xu hướng thật.

### 13.4. Phiên có booking nhưng không có sự kiện checkout?

Nếu backend ghi booking confirmed nhưng thiếu `checkout_clicked` vì tracking lỗi, heuristic nearest-activity có thể gắn sai phiên. QA phải phân loại:

- booking đúng có transaction chain nối được;
- booking không có activity vì missing instrumentation;
- booking phát sinh qua luồng khác;
- booking đến ngoài attribution window;
- tài khoản đổi identity/thiết bị;
- booking bị hủy hoặc thay trạng thái.

Không xóa outcome không gắn được để làm session conversion đẹp hơn; báo **tỷ lệ attribution coverage** và lý do unattributed.

## 14. Checklist chất lượng dữ liệu và báo cáo

| Kiểm tra | Cảnh báo nếu không đạt | Hướng xử lý |
| --- | --- | --- |
| `event_id` duy nhất sau dedupe | Retry làm tăng activity | Idempotency và kiểm tra payload trùng |
| `event_time` hợp lệ | Gap âm/đảo thứ tự | Nguồn clock, UTC, quarantine |
| Stable user identity | Account đổi ID/sai mapping | Audit auth/anonymous transition |
| Device ID semantics | Reinstall/shared device | Phân biệt device-scoped và actor-scoped |
| Activity whitelist | Heartbeat/backend outcome kéo dài session | Định nghĩa và version event taxonomy |
| Ranh giới timeout | Gap đúng 30 phút bị xử lý khác | Unit test dấu `>=` |
| Cross-device policy | Web–App đếm đôi hoặc gộp sai | Hai metric có tên và unit riêng |
| Anonymous/login policy | Nối nhầm lịch sử thiết bị | Consent, deterministic mapping, không tự retro-stitch |
| Late events | Phiên merge/split sau báo cáo | Watermark, version, reprocess/retractions |
| Booking attribution | Outcome bị gắn nhầm session | Booking/checkout ID, attribution window |
| Session table grain | Một session xuất nhiều dòng do JOIN | Validate 1 row/session |
| KPI denom và num | KPI conversion 100% vì INNER JOIN | LEFT JOIN session table, giữ phiên không booking |
| Timezone/calendar | Session qua nửa đêm tính hai lần | Chốt ngày bắt đầu và timezone |
| A/B test unit | Randomize theo user nhưng phân tích như session độc lập | ITT ở user-level, cluster/SE phù hợp |
| Trước/sau thay đổi logic | Biểu đồ tăng/giảm giả | Backfill cùng version hoặc đánh dấu break |

**Định nghĩa metric là một phần của hợp đồng dữ liệu.** Một thay đổi nhỏ trong code phiên hóa phải đi qua review giống thay đổi business logic có thể ảnh hưởng dashboard và quyết định sản phẩm.

## 15. Bài tập tự thực hành

**Bài 1 — Khái niệm.** Nêu khác biệt giữa một event, qualified activity, session và journey. Một journey có thể kéo dài qua ba phiên không? Cho ví dụ trong hành trình đặt phòng.

**Bài 2 — Ranh giới 30 phút.** Có activity 09:20, booking_confirmed 09:21, activity tiếp theo 09:50. Theo contract, event nào dùng để tính gap? Có tạo session mới lúc 09:50 không?

**Bài 3 — Đổi thiết bị.** Cùng account `u1` xem tin trên Web 09:07 và App 09:12. Tính kết quả cho account-scoped và device-scoped. Nêu một mục tiêu phân tích phù hợp cho mỗi loại.

**Bài 4 — Phiên theo timeline.** Dùng toàn bộ bảng 17 event trong bài để đếm qualified activity và outcome, số phiên actor-scoped theo từng actor và tổng phiên.

**Bài 5 — Anonymous và login.** E015 lúc 12:10 thuộc `anon:a99`, E016 lúc 12:12 thuộc `user:u3`. Tại sao contract chính tách hai phiên dù gap chỉ 2 phút? Khi nào có thể cân nhắc stitch?

**Bài 6 — Retry.** Nếu E003 bị gửi lại với cùng event ID và event time nhưng received time khác, cần xử lý thế nào trước sessionization? Nếu hai bản cùng event ID nhưng device khác nhau thì sao?

**Bài 7 — Event time.** App offline gửi listing_view lúc 09:12 nhưng pipeline chỉ nhận 09:25, sau checkout_clicked xảy ra 09:20. Nếu sort bằng received time, có thể mắc lỗi gì? Cần những timestamp nào?

**Bài 8 — Phiên và engagement.** Một phiên chỉ có page_view lúc 09:00. `active_span` tính bằng last−first là bao nhiêu? Có được kết luận người dùng ở trên trang 0 giây không?

**Bài 9 — Outcome attribution.** Booking đến 2 giờ sau checkout. Nếu session timeout 30 phút, có nên tự kéo dài phiên đến lúc confirmed để giữ booking trong phiên? Đề xuất một khóa attribution tốt hơn.

**Bài 10 — Sensitivity.** Từ 14 qualified activities của ví dụ, số phiên theo actor ở timeout 15, 30, 60 lần lượt là bao nhiêu? `activities/session` ở 30 và 60 bằng bao nhiêu? Vì sao mức tăng không phải cải thiện sản phẩm?

**Bài 11 — Late event.** Tại sao một listing_view 09:40 đến pipeline trễ có thể nhập session trước 09:20 và session sau 09:50 thành một? Điều gì xảy ra với session IDs đã được phát hành?

**Bài 12 — Kiểm thử biên.** Hai activity cách nhau 29 phút 59 giây và 30 phút đúng. Theo ngưỡng **gap≥30**, trường hợp nào mở phiên mới?

**Bài 13 — Rủi ro A/B.** Một A/B test randomize theo account nhưng dashboard dùng **booking/session** và số phiên khác nhau theo biến thể. Vì sao không được tự thay đó cho KPI ITT user-level? Cần phân tích bổ sung gì?

**Bài 14 — Đề xuất data contract.** Lập bảng ngắn với identity scope, activity whitelist, timeout, event-time, anonymous/login, cross-device, midnight, outcome attribution, late event watermark và metric version.

**Bài 15 — Viết báo cáo.** Dùng dữ liệu 17 event để viết 5–7 câu giải thích vì sao account-scoped có 7 phiên, device-scoped có 8, session conversion 3/7 và 3/8 khác nhau; nêu hạn chế khi diễn giải như engagement hoặc causal impact.

**Bài 16 — Điều tra bất thường.** Sau khi SDK bắt đầu gửi heartbeat thường xuyên, dashboard cho thấy số phiên giảm 25%, thời lượng tăng mạnh nhưng DAU không đổi. Đề xuất ít nhất năm kiểm tra kỹ thuật trước khi kết luận người dùng “gắn bó hơn”.

### Đáp án tự đối chiếu

1. **Bài 1:** Event là bản ghi hiện tượng; qualified activity là event được phép reset timeout; session là nhóm qualified activities theo scope/thời gian; journey là hành trình đạt mục tiêu có thể kéo dài qua nhiều phiên, thiết bị và ngày.
2. **Bài 2:** Tính từ **qualified activity 09:20**, không từ outcome 09:21. Gap đúng **30 phút**, nên **09:50 mở session mới**.
3. **Bài 3:** Account-scoped cùng `user:u1` và gap 5 phút nên **một phiên**; device-scoped khác Web/App nên **hai phiên**. Cái đầu phù hợp đợt tương tác theo tài khoản, cái sau phù hợp visit trên từng bề mặt.
4. **Bài 4:** **14 qualified activities**, **3 booking outcomes**; `u1` 3 phiên, `u2` 2, `anon:a99` 1, `u3` 1, tổng **7**.
5. **Bài 5:** Actor thay đổi và bài dùng policy **không retro-stitch** để tránh gán lịch sử anonymous sai account. Có thể stitch nếu có mapping deterministic, giới hạn phạm vi và quyền xử lý phù hợp, version và audit.
6. **Bài 6:** Retry cùng event ID/payload là **một event logic**, dedupe trước khi phân phiên. Nếu payload xung đột phải **quarantine/điều tra**, không chọn đại bản thuận lợi.
7. **Bài 7:** Received time có thể đảo thứ tự so với hành vi, làm gap/session hoặc attribution sai. Lưu event time nguồn đáng tin, ingestion time, offset/sequence nếu có, xử lý clock drift.
8. **Bài 8:** Span = **0 phút** theo last−first. Không có bằng chứng người dùng rời trang ngay; cần visibility/engagement signals riêng để đo thời gian.
9. **Bài 9:** **Không nên** kéo phiên bằng booking backend. Dùng `checkout_attempt_id`, `booking_id` hoặc journey mapping và attribution window phù hợp, cho phép unattributed.
10. **Bài 10:** 15 phút **8** phiên; 30 phút **7**; 60 phút **5**. `activities/session` lần lượt tại 30 là \(14/7=\boxed{2{,}00}\), tại 60 là \(14/5=\boxed{2{,}80}\). Tử số không đổi, mẫu số giảm vì rule.
11. **Bài 11:** 09:20→09:40 cách 20 phút, 09:40→09:50 cách 10 phút; hai đoạn không còn cách nhau ≥30 phút. Session merge, session IDs theo thứ tự có thể đổi; cần recompute, version, mapping/retractions.
12. **Bài 12:** 29 phút 59 giây: **cùng phiên**; 30 phút đúng: **phiên mới**.
13. **Bài 13:** Session là đơn vị được **sinh sau randomization** và số phiên có thể bị treatment ảnh hưởng. Thay user-level ITT bằng session conversion có thể tạo sai lệch mẫu số/đơn vị độc lập. Giữ ITT theo account và phân tích session KPI thứ cấp với quy tắc/phương sai phù hợp.
14. **Bài 14:** Ví dụ: “`account_sessions_30m_v1`; actor = verified user else anonymous; 5 activity events được whitelist; gap≥30m mở phiên; sort event_at_utc sau dedupe event_id; Web/App merge khi cùng authenticated user; anonymous→login split; không reset nửa đêm; backend booking không reset phiên, attribution qua checkout/booking ID; watermark có version; owner và ngày áp dụng được chốt.”
15. **Bài 15:** Có thể viết: “Trong log giả định gồm 17 sự kiện, sau dedupe có 14 activity và 3 booking outcomes. Theo actor với timeout 30 phút, cùng account có thể nối Web–App, tạo tổng 7 phiên. Theo actor×device, việc đổi thiết bị tách phiên và tạo tổng 8. Ba booking được quy tới ba phiên, nên session conversion là 3/7≈42,86% theo actor và 3/8=37,50% theo device. Chênh này do định nghĩa mẫu số, không chứng minh hiệu năng sản phẩm thay đổi. Active span từ event không trực tiếp đo engaged time; mọi kết luận cần ghi rõ contract, identity policy, cutoff và attribution.” Đây chỉ là dữ liệu dựng.
16. **Bài 16:** Kiểm tra whitelist activity có thêm heartbeat không; background/foreground semantics; session timeout; event_id retry; SDK/version; event-time vs received-time; late events/backfill; số qualified activity và DAU; phân tách Web/App; phân phối active span; A/B tracking consistency; metric version. **Chưa kết luận engagement tăng** trước khi đối soát.

## 16. Checklist trước khi dùng số phiên ra quyết định

### Định nghĩa và quyền riêng tư

- [ ] KPI ghi rõ **account-scoped, device-scoped hay journey**.
- [ ] Scope actor được định nghĩa từ **ID đáng tin và được phép sử dụng**.
- [ ] Anonymous ID có phạm vi, thời hạn, logout và account-switch policy.
- [ ] Chính sách chuyển anonymous→login có quyết định stitch hoặc split, với audit và consent khi cần.
- [ ] Không dùng fingerprint/IP để tự suy cùng người trên hai thiết bị.

### Event và thời gian

- [ ] Event taxonomy và whitelist qualified activity được duyệt, không tùy tiện tính backend outcome/heartbeat.
- [ ] Có event ID và chính sách idempotent retry, kiểm tra payload mâu thuẫn.
- [ ] Event time và received time được ghi tách biệt, chuẩn UTC và xử lý clock drift.
- [ ] Rule timeout, bao gồm **≥ hay >**, được chốt bằng unit test sát biên.
- [ ] Ranh giới ngày/múi giờ và attribution ngày bắt đầu phiên được công bố.
- [ ] Có xử lý out-of-order, watermark và data lateness.
- [ ] Backfill có version, retractions hoặc rekey mapping cho downstream.

### Kết quả và phân tích

- [ ] Bảng session có đúng **một hàng/session**.
- [ ] Mỗi qualified activity được gắn đúng **một session ID trong một version**.
- [ ] Session conversion không làm mất phiên **không có outcome**.
- [ ] Booking attribution có khóa nghiệp vụ và cửa sổ riêng, không dùng event backend reset timeout.
- [ ] Session count, active span, engaged time, user count được trình bày **khác nhau**.
- [ ] Đã xem sensitivity với 15/30/60 phút và theo Web/App/identity.
- [ ] Không so trước/sau thay đổi session contract như một hành vi thật khi chưa chuẩn hóa.
- [ ] Nếu dùng cho A/B, đơn vị suy luận khớp randomization unit và có phương án thống kê phù hợp.
- [ ] Có bảng QA số raw/canonical/qualified/outcome, phiên theo scope và unattributed booking.
- [ ] Người đọc biết nguồn, cửa sổ, cutoff, phiên bản định nghĩa và giới hạn dữ liệu.

## Ghi nhớ

- **Phiên là một quy ước phân tích**, phải định nghĩa trước khi đếm; không mặc định Web–App là một hoặc hai phiên.
- **Account-scoped** có thể nối hoạt động đa thiết bị khi dùng cùng user ID xác thực; **device-scoped** tách hoạt động theo thiết bị.
- **Anonymous → login** cần chính sách nối hoặc tách rõ ràng; bài dùng **tách** để không tự gán lịch sử chưa xác thực.
- **Gap ≥30 phút giữa hai qualified activities** mở phiên mới. Backend booking, heartbeat và background sync **không tự reset** đồng hồ.
- **Event time để sắp hành vi**, received time để kiểm soát pipeline; cần dedupe, clock-skew policy, watermark và backfill.
- **17 event logic → 14 activity + 3 outcome → 7 account sessions hoặc 8 device sessions** trong ví dụ; cùng hành vi nhưng khác định nghĩa phiên.
- **Đổi timeout từ 30 sang 60 phút làm phiên giảm 7→5**, không chứng minh khách gắn bó hơn.
- **Session count, session conversion, account conversion, active span, engaged time và journey** là các KPI khác nhau; không hoán đổi mẫu số.
- **Late events có thể nhập phiên và đổi session IDs**; cần version/recompute/mapping để dashboard đáng tin.

Tư duy **“chốt scope định danh và ý nghĩa phiên → phân biệt activity với outcome → chống trùng và sắp event time → áp timeout có quy tắc biên → đối soát đổi thiết bị/đăng nhập/late events → version KPI và kiểm tra độ nhạy → diễn giải có giới hạn”** giúp người làm DATA_ANALYTICS đo hành vi nhất quán qua Web và App, thay vì nhầm sự thay đổi logic tracking với thay đổi trải nghiệm người dùng.
