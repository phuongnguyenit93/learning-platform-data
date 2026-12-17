# Tính DAU, WAU và MAU từ người dùng duy nhất có hành vi đủ điều kiện

Một đội sản phẩm cho thuê thiết bị muốn trả lời: **“Mỗi ngày, mỗi tuần, mỗi tháng có bao nhiêu người thật sự tương tác với sản phẩm?”** Dashboard hiện tại báo **3.200 lượt hoạt động** trong một ngày, nhưng mỗi khách có thể mở ứng dụng nhiều lần; một phần log đến từ màn hình tự tải, push notification, bot kiểm thử hoặc backend xác nhận đơn sau khi khách đã rời ứng dụng. Nếu cộng tất cả số lượt sự kiện, con số có thể rất cao mà **không nói được có bao nhiêu người dùng duy nhất đã thực sự hoạt động**.

Ba chỉ số phổ biến để mô tả quy mô người dùng hoạt động là:

- **DAU — Daily Active Users:** số người dùng duy nhất có ít nhất một **hành vi đủ điều kiện** trong **một ngày**.
- **WAU — Weekly Active Users:** số người dùng duy nhất có ít nhất một hành vi đủ điều kiện trong **một tuần**, hoặc **bảy ngày gần nhất** nếu dashboard chọn định nghĩa rolling.
- **MAU — Monthly Active Users:** số người dùng duy nhất có ít nhất một hành vi đủ điều kiện trong **một tháng lịch**, hoặc **30 ngày gần nhất** nếu dashboard chọn định nghĩa rolling.

Chữ **“active” không tự có nghĩa**. Nó phải được xác định từ **sự kiện nào đủ điều kiện**, **đơn vị nhận diện người dùng**, **quần thể được tính**, **múi giờ**, **quy tắc loại trừ**, **cửa sổ thời gian** và **độ đầy đủ dữ liệu**. Cùng một kho log, hai cách định nghĩa khác nhau có thể tạo hai DAU khác nhau mà cả hai đều tính đúng về mặt kỹ thuật — nhưng chỉ một cách phù hợp với câu hỏi kinh doanh đã chọn.

Bài **“Tính DAU, WAU và MAU từ người dùng duy nhất có hành vi đủ điều kiện”** thuộc chương **Kích hoạt và tương tác**, học phần **DATA_ANALYTICS**. Học phần hướng tới việc chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo nhằm đưa ra khuyến nghị có căn cứ. Trong bài, chúng ta đi từ **metric contract** đến phép tính trên **pandas và SQL**, sau đó kiểm các sai lầm về event, identity, bộ lọc, lịch và diễn giải.

**Toàn bộ ID, ngày, số lượng sự kiện và kết quả tính trong bài là dữ liệu mô phỏng dành cho học tập**, không phải DAU/WAU/MAU hoặc quy tắc event tracking đang dùng thực tế tại Rental App.

**Nguyên tắc cốt lõi:** `DAU/WAU/MAU = COUNT DISTINCT người dùng có ít nhất một sự kiện đủ điều kiện trong cửa sổ đã định`, **không phải** số sự kiện, số session, số đơn hoặc tổng DAU của các ngày.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Nêu rõ **quần thể người dùng**, **đơn vị identity** và **danh sách hành vi đủ điều kiện** trước khi tính DAU, WAU và MAU.
2. Phân biệt **event count**, **session count**, **unique active users**, **new users**, **activated users** và **retained users**.
3. Viết định nghĩa DAU, WAU và MAU theo **ngày/tuần/tháng lịch** với quy tắc múi giờ, ranh giới và tuần bắt đầu được chốt.
4. Phân biệt **calendar WAU** với **trailing 7-day active users** và **calendar MAU** với **trailing 30-day active users**.
5. Khử log **retry**, lọc event không đủ điều kiện, loại traffic test/bot theo quy tắc đã công bố và nhận diện thiếu khóa người dùng.
6. Gom dữ liệu về **một hàng người dùng–ngày** trước khi tổng hợp, tránh đếm lặp do nhiều event hoặc join one-to-many.
7. Tính DAU/WAU/MAU trong pandas, đối soát kết quả với dữ liệu mô phỏng bằng assertion và kiểm tra tập người dùng.
8. Viết SQL khung với `COUNT(DISTINCT user_id)`, `DATE_TRUNC`, timezone conversion và logic dedupe.
9. Xử lý **ngày không có log**, dữ liệu đến muộn, tuần/tháng chưa kết thúc, client event so với server event và thay đổi identity.
10. Diễn giải **DAU/MAU stickiness** đúng mức, không nhầm tỷ lệ này với retention, thời lượng phiên hoặc bằng chứng nhân quả.
11. Thiết kế dashboard và kiểm tra data quality khi metric thay đổi đột ngột.
12. Viết một báo cáo ngắn có **định nghĩa metric, phạm vi, số người, cửa sổ, so sánh hợp lệ và giới hạn**.

## 2. Định nghĩa “người dùng hoạt động” trước khi chọn công thức

### 2.1. Một ngày có nhiều event không có nghĩa nhiều người

Giả sử trong cùng một ngày:

- U01 gửi yêu cầu tìm kiếm **3 lần**.
- U01 chủ động xem trang chi tiết **2 lần**.
- U02 bắt đầu một lượt checkout **1 lần**.
- U03 chỉ nhận push notification **1 lần**.

Nếu định nghĩa **chỉ ba hành vi chủ động** là đủ điều kiện, thì:

| Đại lượng | Kết quả |
|---|---:|
| Tổng event của bốn dòng hành vi trên | 7 |
| Số event đủ điều kiện | 6 |
| Số người có event đủ điều kiện | **2: U01 và U02** |
| Số người được gửi thông báo nhưng không có hành vi đủ điều kiện | 1: U03 |

**DAU của ví dụ = 2**, không phải 6 hoặc 7. Cùng U01 tạo năm sự kiện nhưng chỉ đóng góp **một lần** vào DAU ngày đó.

Nếu người ta muốn hỏi “người dùng có ít nhất một lần mở app?”, cần định nghĩa **app opener** khác và không gọi lẫn đó là “meaningfully active user” nếu chỉ bật app rồi đóng.

### 2.2. Một bộ quy tắc active-user contract minh họa

Trong tình huống học tập, chỉ tính **tài khoản người dùng đã có `user_id` hợp lệ**, event thuộc **production**, không phải traffic nội bộ, và có ít nhất một hành vi đủ điều kiện:

| Event name | Đủ điều kiện? | Lý do |
|---|---|---|
| `rental_search_submitted` | **Có** | Người dùng chủ động gửi yêu cầu tìm kiếm |
| `rental_listing_viewed` | **Có, theo trigger được định nghĩa** | Người dùng chủ động mở trang chi tiết, **không phải prefetch tự động** |
| `rental_checkout_started` | **Có** | Người dùng đã bắt đầu quy trình checkout |
| `app_opened` | **Không** | Mở app có thể do thao tác rất ngắn hoặc khởi chạy tự động |
| `screen_viewed` | **Không** | Có thể là màn hình tự tải hoặc navigation không phản ánh giá trị |
| `notification_delivered` | **Không** | Push được gửi tới thiết bị, không chứng minh người dùng chủ động tương tác |
| `rental_booking_confirmed` | **Không, trong hợp đồng DAU này** | Trạng thái backend có thể chuyển sang confirmed khi người dùng không hiện diện |
| Traffic staging / internal / bot | **Không** | Không phải quần thể người dùng thật cần đo |
| Event chỉ có `anonymous_id` | **Không, với định nghĩa registered-user** | Chưa có khóa `user_id` được chốt; cần metric anonymous riêng nếu muốn đo |

**Quan trọng:** đây là **một lựa chọn nghiệp vụ được công bố**, không phải chân lý. Nếu định nghĩa “người dùng truy cập trang” thì `app_opened` có thể hợp lý. Nếu tính **booking-active users**, `rental_booking_confirmed` có thể là biến sự kiện cần quan sát, nhưng phải nói rõ **server-side confirmation không đồng nghĩa người dùng đang hiện diện trong ngày đó**.

### 2.3. Các câu hỏi quyết định event có được tính hay không

Với mỗi event, yêu cầu business và analytics owner làm rõ:

1. **Ý nghĩa nghiệp vụ:** hành động có thể hiện tương tác có giá trị hay chỉ tải trang/tự động?
2. **Trigger:** event phát khi người dùng hành động, hay sau một quá trình backend độc lập?
3. **Nguồn:** client, server, SDK, webhook, hệ thống marketing?
4. **Tính ổn định:** sau khi đổi UI, event vẫn phát với cùng nghĩa hay bị đổi trigger?
5. **Khả năng quan sát:** có sự khác biệt logging giữa web/app, phiên bản ứng dụng hoặc người dùng không?
6. **Lọc bot/test:** có cờ phân loại đủ tin cậy và được định nghĩa trước không?
7. **Identity:** event gắn `user_id`, `anonymous_id` hay một khóa không bền?
8. **Privacy:** ID có được phép dùng cho mục đích đo lường này theo chính sách dữ liệu không?

Thay event allowlist có thể làm metric **nhảy bậc vì đổi định nghĩa**, không phải vì khách hành xử khác. Bất kỳ lần sửa danh sách event đều cần được ghi trong **metric version/change log**.

## 3. Phân biệt metric: sự kiện, phiên, người và đơn

| Chỉ số | Grain cần đếm | Ví dụ ý nghĩa |
|---|---|---|
| **Event count** | Logical event occurrence | Tổng số lượt tìm kiếm đã gửi |
| **Session count** | Session ID / phiên truy cập | Số phiên có hành vi xác định |
| **Unique active users** | User ID duy nhất trong cửa sổ | Số người hoạt động |
| **Checkout starts** | Checkout ID duy nhất | Số lượt bắt đầu checkout |
| **Bookings confirmed** | Booking ID/transition theo hợp đồng | Số đơn được xác nhận |
| **New signups** | Tài khoản đăng ký mới | Số tài khoản được tạo |
| **Activated users** | Người đạt **mốc kích hoạt được định nghĩa** | Số user hoàn tất hành vi giá trị đầu tiên |
| **Retained users** | Người trong cohort ban đầu **quay lại** với hành vi đủ điều kiện ở kỳ sau | Tỷ lệ giữ chân theo cohort |

**DAU không phải “số khách kích hoạt mới”**: một khách cũ có thể góp vào DAU mỗi ngày nhiều lần trong tháng nhưng chỉ kích hoạt lần đầu một lần theo logic activation.

**MAU không phải “số đăng ký mới trong tháng”**: khách đăng ký năm trước nhưng có hành vi đủ điều kiện tháng này vẫn nằm trong MAU. Khách đăng ký tháng này nhưng chưa có hành vi đủ điều kiện thì **không tự nằm** trong MAU theo hợp đồng đã chọn.

**WAU không bằng số đơn trong tuần**: một người có thể có nhiều đơn và vẫn chỉ được đếm một lần; đồng thời có người tìm kiếm nhưng chưa xác nhận đơn.

## 4. Đơn vị identity và quần thể đo lường

### 4.1. “Một người” nghĩa là khóa nào?

Trong bài này:

\[
\boxed{\text{Người dùng duy nhất} = \text{một `user_id` hợp lệ}}
\]

Giả định:

- Một `user_id` đại diện một tài khoản hợp lệ.
- Khóa ổn định qua các phiên và thiết bị trong phạm vi thống kê.
- Dữ liệu có thể mang `anonymous_id`, nhưng **không tự nối** anonymous với registered nếu chưa có identity mapping được chấp thuận.
- Traffic nội bộ/bot/test **được loại trước phép đếm**.
- `user_id` không phải `event_id`, `session_id` hay `booking_id`.

Đối với người chưa đăng nhập, một sản phẩm có thể đo **anonymous active devices/browsers** riêng. Tuy nhiên, cookie và thiết bị không bảo đảm đại diện **một người thật**. Nếu muốn một chỉ số hợp nhất, cần thiết kế chính sách identity stitching, quyền riêng tư, đồng bộ cross-device và mức bất định; không thể gọi tất cả `anonymous_id` là người dùng duy nhất một cách vô điều kiện.

### 4.2. Thay đổi identity có thể tạo “tăng trưởng” giả

Một người trước đây dùng `U01`, sau migration có `U01_new`; nếu không có mapping được phê duyệt, hệ thống tính thành **hai người** trong MAU. Ngược lại, nếu hai người bị gắn cùng `user_id` do lỗi kỹ thuật, MAU có thể **thấp giả**.

Khi theo dõi DAU/WAU/MAU cần kiểm:

- Tỷ lệ event không có registered `user_id`.
- Tỷ lệ từ anonymous chuyển sang registered, theo platform.
- Tỷ lệ `user_id` trùng nhiều thiết bị bất thường.
- Thay đổi login flow, consent hoặc SDK.
- Account merge/split hoặc chuyển hệ thống định danh.
- Những trường hợp dùng chung tài khoản (một account không nhất thiết một cá nhân).

**Tên metric trong dashboard nên ghi rõ “registered active accounts”** nếu chỉ đo tài khoản; không phóng đại thành “unique human beings” khi chính sách định danh chưa hỗ trợ điều đó.

## 5. Công thức DAU theo ngày địa phương

Gọi:

- \(E\) là tập **logical events sau dedupe**.
- \(Q(e)\) là điều kiện `event` thuộc **production**, từ người được phép đo, có `user_id` hợp lệ và `event_name` trong allowlist.
- \(u(e)\) là `user_id` của event \(e\).
- \(d(e)\) là **ngày địa phương** của `occurred_at`, sau chuyển timezone.
- \(D\) là một ngày lịch.

Tập người hoạt động trong ngày:

\[
A_D
=
\left\{
u(e):
e\in E,\ Q(e),\ d(e)=D
\right\}.
\]

Do đây là **tập hợp**, một user dù tạo mười event vẫn xuất hiện một lần:

\[
\boxed{\mathrm{DAU}(D)=|A_D|}.
\]

Ví dụ U01 tìm kiếm ba lần và U02 bắt đầu checkout một lần, trong cùng ngày: \(\mathrm{DAU}=|\{U01,U02\}|=2\).

### 5.1. Vì sao không dùng `COUNT(event_id)`?

\[
\operatorname{COUNT}(event\_id)
\]

đếm số **sự kiện**, không phải người. Dedupe theo `event_id` chỉ loại **retry**, không loại **những hành động khác nhau thật sự của cùng user**.

Để tính DAU, sau khi lọc event và chuẩn hóa ngày, dùng ý tưởng:

~~~sql
COUNT(DISTINCT user_id)
~~~

theo **mỗi ngày địa phương**.

### 5.2. Ngày theo UTC khác ngày kinh doanh địa phương

Một event xảy ra lúc **00:15 ngày 30/03/2026** theo giờ Việt Nam (`+07:00`) có timestamp UTC là **17:15 ngày 29/03/2026**.

- Theo **giờ Việt Nam**: nằm vào **thứ Hai 30/03**, tuần bắt đầu 30/03.
- Theo **UTC**: nằm vào **Chủ nhật 29/03**, tuần bắt đầu 23/03 nếu dùng tuần thứ Hai–Chủ nhật.

Không chuyển timezone trước khi lấy `DATE` có thể **chuyển người dùng sang một ngày hoặc tuần khác**, đặc biệt tại ranh giới tuần và tháng. Phải chốt một quy tắc: ngày theo **múi giờ thị trường**, theo **múi giờ user**, hay theo **UTC chung**; tránh đổi qua các trang dashboard.

Trong ví dụ bài này, mọi sự kiện được thống kê theo `Asia/Ho_Chi_Minh`, không theo máy chạy code.

## 6. Công thức WAU và MAU theo lịch

### 6.1. WAU theo tuần lịch

Quy ước tuần của bài: **thứ Hai 00:00 đến trước thứ Hai kế tiếp 00:00**, giờ Việt Nam. Ví dụ tuần bắt đầu **23/03/2026** bao gồm mọi ngày **23–29/03/2026**.

Với \(W\) là tập ngày thuộc cùng một tuần:

\[
\boxed{
\mathrm{WAU}_{\mathrm{calendar}}(W)
=
\left|\bigcup_{D\in W}A_D\right|
}.
\]

**Không cộng DAU để lấy WAU.** Nếu U01 hoạt động cả thứ Hai và thứ Ba, U01 phải được đếm **một lần trong WAU tuần đó**.

### 6.2. MAU theo tháng lịch

Quy ước tháng: từ **ngày 01 00:00 đến trước ngày 01 tháng sau 00:00**, giờ Việt Nam.

Với \(M\) là tập ngày trong tháng:

\[
\boxed{
\mathrm{MAU}_{\mathrm{calendar}}(M)
=
\left|\bigcup_{D\in M}A_D\right|
}.
\]

Ví dụ U01 hoạt động cả tháng Ba và tháng Tư:

- Được đếm **một lần** trong MAU tháng Ba.
- Được đếm **một lần** trong MAU tháng Tư.
- **Không bị trừ đi** khỏi tháng Tư chỉ vì đã được đếm ở tháng Ba.

### 6.3. Mỗi window lại dedupe từ đầu

Người dùng có thể:

- Đóng góp một lần vào DAU của **nhiều ngày** khác nhau.
- Đóng góp một lần vào WAU của **nhiều tuần** khác nhau.
- Đóng góp một lần vào MAU của **nhiều tháng** khác nhau.

Đây **không phải trùng sai dữ liệu**. Quy tắc unique áp dụng **bên trong từng cửa sổ**.

\[
\sum_{d\in W}\mathrm{DAU}(d)
\ge
\mathrm{WAU}(W),
\]

và thường lớn hơn khi người dùng quay lại nhiều ngày. Với cùng một tập ngày, quan hệ tổng DAU ≥ số unique là tất yếu; nhưng **\(\mathrm{WAU} = \mathrm{MAU}/4\)** hay **\(\mathrm{MAU} = 30\times\mathrm{DAU}\)** không phải công thức đúng.

## 7. Calendar WAU/MAU khác rolling 7/30 ngày

Nhiều dashboard ghi “WAU” nhưng thật ra hiển thị **số active trong 7 ngày gần nhất**, cập nhật mỗi ngày. Một báo cáo khác ghi “WAU” theo **tuần thứ Hai–Chủ nhật**. Hai số có thể **khác nhau rất lớn** tại ranh giới tuần.

### 7.1. Trailing seven-day active users

Đặt \(t\) là ngày tính đến hết ngày, với cửa sổ **bao gồm ngày \(t\)** và sáu ngày trước:

\[
\boxed{
\mathrm{WAU}_{7}(t)
=
\left|
\bigcup_{k=0}^{6}A_{t-k}
\right|
}.
\]

Ví dụ \(\mathrm{WAU}_{7}(07/04)\) bao phủ từ **01/04 đến 07/04**, không phải tuần 06–12/04.

### 7.2. Trailing thirty-day active users

\[
\boxed{
\mathrm{MAU}_{30}(t)
=
\left|
\bigcup_{k=0}^{29}A_{t-k}
\right|
}.
\]

\(\mathrm{MAU}_{30}(07/04)\) bao phủ từ **09/03 đến 07/04** (30 ngày, hai biên bao gồm).

**Không đồng nhất “30 ngày” với “tháng này”.** Tháng Hai có 28/29 ngày; tháng Ba có 31 ngày; một cửa sổ 30 ngày thường **cắt qua hai tháng lịch**.

### 7.3. Bảng phân biệt bốn metric

| Tên rõ ràng | Kỳ được dùng | Cập nhật |
|---|---|---|
| `DAU_calendar` ngày 07/04 | Chỉ **07/04** | Theo ngày |
| `WAU_calendar` tuần 06/04 | **06–12/04**; tính tới 07/04 chỉ có hai ngày | Theo tuần; có thể là *week-to-date* |
| `WAU_trailing_7d` tính tới 07/04 | **01–07/04** | Theo ngày |
| `MAU_calendar` tháng 04 | **01–30/04**; tính tới 07/04 là *month-to-date* | Theo tháng |
| `MAU_trailing_30d` tính tới 07/04 | **09/03–07/04** | Theo ngày |

**Đặt tên đầy đủ trong metric contract**. Khi trình bày bảng một cột “WAU”, phải ghi rõ **calendar hay trailing**, timezone, as-of date và hoàn thiện kỳ hay chưa.

### 7.4. Vấn đề tuần/tháng đang chạy

Nếu hôm nay là ngày 07/04, “WAU tuần 06/04” mới có ngày 06 và 07. So nó với **WAU tuần 30/03–05/04 đủ bảy ngày** thường tạo ra một “giảm mạnh” chỉ vì **khác số ngày được quan sát**.

Cách làm:

- So các **tuần lịch đã hoàn tất** với nhau.
- Hoặc so **week-to-date với cùng số ngày** của tuần trước.
- Hoặc dùng **trailing 7-day WAU** cho dashboard vận hành cập nhật mỗi ngày.
- Với MAU, so **month-to-date cùng ngày thứ n của tháng** nếu thật sự muốn so tiến độ, và nêu khác biệt chu kỳ/ngày trong tuần.
- Không gọi “MAU tháng Tư” là kết quả tháng hoàn thiện vào ngày 07/04.

## 8. Chuẩn bị bài thực hành: phạm vi và giả định

Ta tạo một nguồn log **giả định** cho khoảng **01/03 đến 07/04/2026**. Bộ dữ liệu cố ý có ít hoạt động trong phần đầu để dễ thấy tác động của các cửa sổ và nhận diện một người hoạt động tháng trước nhưng không còn hoạt động tháng này.

**Giả định quan trọng của thực hành:** pipeline đã được xác minh **bao phủ mọi ngày 01/03–07/04**, kể cả ngày **không có sự kiện**, và tất cả event thời kỳ này đã qua độ trễ ingest cần thiết. Vì vậy trong **bài mô phỏng**, một ngày không có event eligible được phép biểu diễn bằng **0**. Với dữ liệu thật, nếu không có bằng chứng partition/log đầy đủ, **không được tự `fillna(0)` cho ngày mất dữ liệu**.

### 8.1. Những gì bộ dữ liệu minh họa

| Thành phần | Quy tắc |
|---|---|
| Giai đoạn dữ liệu đã hoàn thiện | 01/03–07/04/2026, **38 ngày lịch** |
| Timezone | `Asia/Ho_Chi_Minh` |
| Registered accounts có hoạt động đủ điều kiện | `U01` đến `U14` |
| Raw messages | **45** lượt nhận log |
| Logical events sau dedupe event ID | **44** |
| Logical events đủ điều kiện theo contract | **38** |
| Người–ngày duy nhất đủ điều kiện | **37** |
| Sự kiện không đủ điều kiện và loại trừ | Event passively generated, staging, internal/bot, anonymous-only |
| Trùng event do retry | Một event ở U02 ngày 23/03 được nhận hai lần với **cùng `event_id`** |
| Hành động hợp lệ khác cùng ngày | U02 còn có **hai event khác nhau** ngày 23/03, vẫn chỉ một active user |
| Dữ liệu business thật | **Không có**, toàn bộ là mô phỏng |

### 8.2. Bảng hoạt động hợp lệ theo người

Mỗi ngày trong bảng dưới đại diện **ít nhất một event đủ điều kiện**, không phải toàn bộ raw events. Bảng là phần lõi để tự đối chiếu dù không chạy Python.

| User | Các ngày có hoạt động đủ điều kiện theo giờ Việt Nam |
|---|---|
| **U01** | 23/03, 24/03, 30/03, 01/04, 06/04 |
| **U02** | 23/03, 29/03, 31/03, 06/04 |
| **U03** | 25/03, 30/03, 02/04 |
| **U04** | 27/03, 31/03, 05/04, 07/04 |
| **U05** | 29/03, 01/04 |
| **U06** | 30/03, 01/04, 06/04 |
| **U07** | 31/03, 02/04 |
| **U08** | 03/04, 05/04, 07/04 |
| **U09** | 24/03, 04/04 |
| **U10** | 28/03, 30/03, 07/04 |
| **U11** | 01/04, 03/04 |
| **U12** | 05/04, 06/04 |
| **U13** | 20/03 |
| **U14** | 05/03 |

Theo bảng này:

- **14 registered accounts** có ít nhất một ngày hoạt động trong toàn bộ phạm vi.
- **37 cặp user–day** hợp lệ.
- Từng ngày U02 ngày 23/03 vẫn chỉ có **một lần** trong tập user–day dù có thêm event khác và một delivery retry.

**Lưu ý:** U13 hoạt động ngày 20/03, nên được tính ở **MAU tháng Ba** và **trailing 30 ngày tới 07/04**, nhưng không trong **MAU tháng Tư**. U14 chỉ hoạt động ngày 05/03: có trong **MAU tháng Ba**, nhưng **ngoài trailing 30 ngày tới 07/04**.

## 9. Sinh log mô phỏng bằng Python

Đoạn code tự chứa dùng **pandas và NumPy không bắt buộc**; không cần CSV, API hay truy cập dữ liệu công ty. Tất cả ID và thông điệp được tạo cho mục đích học.

### 9.1. Tạo 37 cặp user–day, thêm event thứ hai và retry

~~~python
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"

# Những hành vi chủ động đủ điều kiện cho registered-active.
ACTIVE_EVENTS = {
    "rental_search_submitted",
    "rental_listing_viewed",
    "rental_checkout_started",
}

activity_dates = {
    "U01": ["2026-03-23", "2026-03-24", "2026-03-30",
            "2026-04-01", "2026-04-06"],
    "U02": ["2026-03-23", "2026-03-29", "2026-03-31",
            "2026-04-06"],
    "U03": ["2026-03-25", "2026-03-30", "2026-04-02"],
    "U04": ["2026-03-27", "2026-03-31", "2026-04-05",
            "2026-04-07"],
    "U05": ["2026-03-29", "2026-04-01"],
    "U06": ["2026-03-30", "2026-04-01", "2026-04-06"],
    "U07": ["2026-03-31", "2026-04-02"],
    "U08": ["2026-04-03", "2026-04-05", "2026-04-07"],
    "U09": ["2026-03-24", "2026-04-04"],
    "U10": ["2026-03-28", "2026-03-30", "2026-04-07"],
    "U11": ["2026-04-01", "2026-04-03"],
    "U12": ["2026-04-05", "2026-04-06"],
    "U13": ["2026-03-20"],
    "U14": ["2026-03-05"],
}

event_choices = [
    "rental_search_submitted",
    "rental_listing_viewed",
    "rental_checkout_started",
]

rows = []

for user_id, dates in activity_dates.items():
    for j, day in enumerate(dates):
        # Một event sát ranh giới UTC / tuần địa phương.
        early = (
            user_id == "U06"
            and day == "2026-03-30"
        )
        hhmmss = "00:15:00" if early else "10:15:00"
        recv_hhmmss = (
            "00:16:00" if early else "10:16:00"
        )

        rows.append({
            "event_id": f"ev_{len(rows)+1:03d}",
            "user_id": user_id,
            "anonymous_id": None,
            "event_name": event_choices[j % 3],
            "occurred_at": f"{day}T{hhmmss}+07:00",
            "received_at": f"{day}T{recv_hhmmss}+07:00",
            "environment": "production",
            "is_internal": False,
        })

# Một event THỨ HAI thật sự của U02 ngày 23/03:
# tăng event count nhưng không tăng DAU.
second_action = {
    "event_id": "ev_038",
    "user_id": "U02",
    "anonymous_id": None,
    "event_name": "rental_listing_viewed",
    "occurred_at": "2026-03-23T13:00:00+07:00",
    "received_at": "2026-03-23T13:00:01+07:00",
    "environment": "production",
    "is_internal": False,
}
rows.append(second_action.copy())

# Retry nhận lại cùng logical event:
# event_id giữ nguyên, received_at mới.
retry = second_action.copy()
retry["received_at"] = (
    "2026-03-23T13:05:00+07:00"
)
rows.append(retry)

assert sum(len(days) for days in activity_dates.values()) == 37
assert len(rows) == 39
~~~

**Cách tạo dữ liệu không phải cơ chế instrumentation thật.** `event_id` ở đây là chuỗi có thứ tự để dễ đọc; production cần ID đúng contract/uniqueness. `received_at` ở hệ thống thực phải được ghi bởi collector theo thời gian nhận, không tự lấy từ client.

### 9.2. Thêm sáu bản ghi phải xử lý bằng chính sách

~~~python
def add_excluded_example(
    event_id, user_id, day, event_name,
    environment="production",
    is_internal=False,
    anonymous_id=None,
):
    rows.append({
        "event_id": event_id,
        "user_id": user_id,
        "anonymous_id": anonymous_id,
        "event_name": event_name,
        "occurred_at": f"{day}T10:15:00+07:00",
        "received_at": f"{day}T10:16:00+07:00",
        "environment": environment,
        "is_internal": is_internal,
    })

# Không được tính trong định nghĩa "tương tác có chủ đích".
add_excluded_example(
    "noise_001", "U01", "2026-04-02", "app_opened"
)
add_excluded_example(
    "noise_002", "U09", "2026-04-03",
    "notification_delivered",
)
add_excluded_example(
    "noise_003", "U03", "2026-04-04",
    "rental_booking_confirmed",
)

# Event tương tác nhưng không thuộc population production.
add_excluded_example(
    "noise_004", "U16", "2026-04-02",
    "rental_search_submitted",
    environment="staging",
)
add_excluded_example(
    "noise_005", "U99", "2026-04-01",
    "rental_checkout_started",
    is_internal=True,
)

# Anonymous-only: không thuộc metric REGISTERED active user.
add_excluded_example(
    "noise_006", None, "2026-04-02",
    "rental_listing_viewed",
    anonymous_id="anon_001",
)

raw = pd.DataFrame(rows)

raw["occurred_at"] = pd.to_datetime(
    raw["occurred_at"], utc=True
)
raw["received_at"] = pd.to_datetime(
    raw["received_at"], utc=True
)

assert len(raw) == 45
assert raw["event_id"].duplicated().sum() == 1

print(raw[[
    "event_id", "user_id", "event_name",
    "environment", "is_internal",
]].tail(8).to_string(index=False))
~~~

Trong thực tế, `rental_booking_confirmed` **có thể là sự kiện sản phẩm hợp lệ** phục vụ phân tích funnel, nhưng bài này không tính vào **active-user hành vi chủ động** do nó có thể được phát ở backend. Không nên gọi nó là “log rác”; chỉ là **không thuộc định nghĩa metric đang xét**.

### 9.3. Đảm bảo các ID trùng là retry thực sự

Trước khi `drop_duplicates("event_id")`, kiểm liệu hai delivery có cùng thông tin nghiệp vụ. Nếu cùng ID mà **user/event/time khác nhau**, đó là sự cố integrity phải điều tra, không được lấy bản đầu rồi quên phần còn lại.

~~~python
business_fields = [
    "user_id", "anonymous_id", "event_name",
    "occurred_at", "environment", "is_internal",
]

conflicts = (
    raw.groupby("event_id")[business_fields]
       .nunique(dropna=False)
       .gt(1)
       .any(axis=1)
)

assert not conflicts.any(), (
    "Có event_id mang payload nghiệp vụ mâu thuẫn"
)

logical = (
    raw.sort_values(["received_at", "event_id"])
       .drop_duplicates("event_id", keep="first")
       .copy()
)

assert len(logical) == 44
assert logical["event_id"].is_unique
~~~

Một retry hợp lệ có thể mang `received_at` mới; đó là lý do `received_at` **không** được dùng làm bằng chứng rằng event mới thực sự xảy ra. Mọi hệ thống cần lưu raw lineage và policy về dedupe.

### 9.4. Lọc theo metric contract

~~~python
eligible = logical.loc[
    logical["event_name"].isin(ACTIVE_EVENTS)
    & logical["environment"].eq("production")
    & ~logical["is_internal"]
    & logical["user_id"].notna()
    & logical["user_id"].ne("")
].copy()

eligible["local_day"] = (
    eligible["occurred_at"]
    .dt.tz_convert(TZ)
    .dt.floor("D")
)

user_days = (
    eligible[["user_id", "local_day"]]
    .drop_duplicates()
    .sort_values(["local_day", "user_id"])
    .reset_index(drop=True)
)

assert len(eligible) == 38
assert len(user_days) == 37
assert user_days["user_id"].nunique() == 14
assert not user_days.duplicated(
    ["user_id", "local_day"]
).any()

print(user_days.head(12).to_string(index=False))
~~~

**Luồng xử lý chuẩn:**

~~~mermaid
flowchart TD
    A["Raw deliveries"] --> B["Kiểm event_id và payload conflict"]
    B --> C["Dedupe logical event_id"]
    C --> D["Lọc production, người hợp lệ và allowlist event"]
    D --> E["Chuyển occurred_at sang timezone kinh doanh"]
    E --> F["Một dòng user_id × local_day"]
    F --> G["DAU: distinct users/ngày"]
    F --> H["WAU: distinct users/tuần hoặc cửa sổ 7 ngày"]
    F --> I["MAU: distinct users/tháng hoặc cửa sổ 30 ngày"]
    G --> J["QA định nghĩa, lịch, coverage, so sánh"]
    H --> J
    I --> J
~~~

**Không được** tính `eligible.groupby("local_day").size()` rồi gọi là DAU; cách đó trả **số event đủ điều kiện** (38 trên toàn tập), không phải **số người–ngày** (37 trên toàn tập).

## 10. Tính DAU bằng pandas

### 10.1. Gom theo ngày, đếm distinct user

~~~python
dau_from_events = (
    eligible.groupby("local_day")["user_id"]
    .nunique()
    .rename("DAU")
    .sort_index()
)

# Cũng có thể đếm sau khi đã tạo user_days:
dau_from_user_days = (
    user_days.groupby("local_day")
    .size()
    .rename("DAU")
    .sort_index()
)

pd.testing.assert_series_equal(
    dau_from_events,
    dau_from_user_days,
)
~~~

Trong `user_days`, mỗi cặp `(user_id,local_day)` đã unique, nên `.size()` đúng **ở đúng grain ấy**. Trong bảng `eligible` vẫn còn hai event hợp lệ của U02 ngày 23/03, phải dùng `.nunique()`.

### 10.2. Các ngày không có activity: kiểm coverage trước khi điền 0

Vì bài giả định dữ liệu đã **đủ mọi ngày từ 01/03 tới 07/04**, có thể tạo chuỗi ngày hoàn chỉnh:

~~~python
all_days = pd.date_range(
    "2026-03-01",
    "2026-04-07",
    freq="D",
    tz=TZ,
)

assert len(all_days) == 38

dau = (
    dau_from_user_days
    .reindex(all_days, fill_value=0)
    .rename("DAU")
)

assert int(dau.sum()) == 37
assert int(dau.loc[
    pd.Timestamp("2026-03-23", tz=TZ)
]) == 2
assert int(dau.loc[
    pd.Timestamp("2026-03-30", tz=TZ)
]) == 4
assert int(dau.loc[
    pd.Timestamp("2026-04-01", tz=TZ)
]) == 4
assert int(dau.loc[
    pd.Timestamp("2026-04-07", tz=TZ)
]) == 3

print(dau.tail(14).to_string())
~~~

**Các giá trị đối soát:**

| Ngày theo giờ Việt Nam | Người hoạt động | DAU |
|---|---|---:|
| 23/03 | U01, U02 | **2** |
| 30/03 | U01, U03, U06, U10 | **4** |
| 01/04 | U01, U05, U06, U11 | **4** |
| 07/04 | U04, U08, U10 | **3** |

Tổng `dau.sum()=37` là **active user-days** (số cặp người–ngày), **không phải 37 người khác nhau**. Trong toàn bộ 38 ngày chỉ có **14 người khác nhau**.

### 10.3. Ngày ranh giới UTC dễ phân loại sai

~~~python
special = pd.Timestamp(
    "2026-03-30T00:15:00+07:00"
)

assert special.tz_convert("UTC").strftime(
    "%Y-%m-%d"
) == "2026-03-29"

assert special.tz_convert(TZ).strftime(
    "%Y-%m-%d"
) == "2026-03-30"
~~~

Nếu dashboard nhóm theo UTC mà nhóm vận hành đọc ngày Việt Nam, hoạt động của U06 sẽ bị đưa về **29/03** thay vì **30/03**, làm lệch cả **tuần lịch**. Cần công bố timezone ngay trên biểu đồ.

## 11. Tính WAU theo tuần thứ Hai–Chủ nhật

### 11.1. Xác định ngày bắt đầu tuần

Trong `pandas`, `.dt.weekday` trả:

- Thứ Hai = 0.
- Thứ Ba = 1.
- …
- Chủ nhật = 6.

Lấy ngày hoạt động trừ đi số ngày tương ứng để đưa về **thứ Hai của cùng tuần**:

~~~python
user_days["week_start"] = (
    user_days["local_day"]
    - pd.to_timedelta(
        user_days["local_day"].dt.weekday,
        unit="D",
    )
)

wau_observed = (
    user_days.groupby("week_start")["user_id"]
    .nunique()
    .sort_index()
)

# Gắn 0 cho tuần không có hoạt động, CHỈ vì source
# đã được giả định có coverage đầy đủ toàn tuần.
complete_week_starts = pd.date_range(
    "2026-03-02",
    "2026-04-06",
    freq="W-MON",
    tz=TZ,
)

wau_calendar = wau_observed.reindex(
    complete_week_starts,
    fill_value=0,
).rename("WAU_calendar")

assert wau_calendar.tolist() == [1, 0, 1, 7, 12, 7]
print(wau_calendar.to_string())
~~~

**Không lấy `W-SUN` hay `W-MON` theo trí nhớ mơ hồ**: trong một số API, ký hiệu resampling `W-MON` chỉ **ngày neo/nhãn khoảng**, không tự biểu diễn quy tắc kinh doanh “tuần bắt đầu thứ Hai” trong mọi phép tính. Bài chọn trực tiếp `week_start = local_day − weekday` để tránh nhầm và dùng `W-MON` chỉ cho danh sách **các ngày thứ Hai**.

### 11.2. Kết quả WAU trên bộ dữ liệu giả định

| Tuần bắt đầu | Kỳ thứ Hai–Chủ nhật | WAU calendar | Đặc điểm |
|---|---|---:|---|
| 02/03 | 02–08/03 | **1** | U14 |
| 09/03 | 09–15/03 | **0** | Giả định log đầy đủ, không event eligible |
| 16/03 | 16–22/03 | **1** | U13 |
| 23/03 | 23–29/03 | **7** | U01, U02, U03, U04, U05, U09, U10 |
| 30/03 | 30/03–05/04 | **12** | U01 đến U12 đều có ít nhất một hoạt động |
| 06/04 | 06–12/04 | **7 tính tới 07/04** | **Tuần chưa hoàn tất**, mới hai ngày |

Tuần **06–12/04** chưa kết thúc trong snapshot **07/04**. Con số 7 là **WAU week-to-date**, **không phải WAU của toàn bộ tuần**, nên không so trực tiếp với tuần 30/03–05/04 có đủ bảy ngày.

### 11.3. Vì sao không thể cộng DAU?

Trong tuần 23–29/03, U01 hoạt động **hai ngày**, U02 cũng hoạt động **hai ngày** và tạo **thêm event cùng ngày**. Nếu cộng DAU, các user đó được đếm theo số ngày hoạt động. WAU vẫn chỉ tính **mỗi người một lần** trong toàn tuần.

Với cùng định nghĩa và cùng cửa sổ:

\[
\mathrm{WAU}_{\mathrm{calendar}}(W)
\le
\sum_{D\in W}\mathrm{DAU}(D).
\]

WAU là **số phần tử của hợp các tập người**, không phải tổng kích cỡ các tập.

## 12. Tính MAU theo tháng lịch

### 12.1. Gắn khóa tháng, giữ nguyên định nghĩa user và event

~~~python
user_days["month"] = (
    user_days["local_day"].dt.strftime("%Y-%m")
)

mau_calendar = (
    user_days.groupby("month")["user_id"]
    .nunique()
    .rename("MAU_calendar")
    .sort_index()
)

assert mau_calendar.to_dict() == {
    "2026-03": 11,
    "2026-04": 12,
}

print(mau_calendar)
~~~

### 12.2. Đọc kết quả đúng phạm vi thời gian

| Tháng | Số người có event đủ điều kiện | Cửa sổ dữ liệu | Trạng thái |
|---|---:|---|---|
| **03/2026** | **11** | 01–31/03 | **Tháng hoàn tất** theo bộ dữ liệu giả định |
| **04/2026** | **12** | 01–07/04 | **Month-to-date**, tháng chưa kết thúc |

**Không kết luận “MAU tháng Tư tăng từ 11 lên 12” như thể hai tháng đã được so sánh đầy đủ.** Tháng Tư chỉ có bảy ngày dữ liệu trong ví dụ. Mặc dù con số đã là 12, những user mới trong phần còn lại của tháng có thể làm tăng MAU tháng Tư.

### 12.3. Vì sao tháng Ba có 11 người?

Tập MAU tháng Ba:

\[
\{
U01,U02,U03,U04,U05,U06,U07,
U09,U10,U13,U14
\}.
\]

U08, U11, U12 chưa có sự kiện đủ điều kiện trong tháng Ba. Sang tháng Tư, **cả U01–U12** đều đã xuất hiện ít nhất một lần trong bảy ngày đầu; U13/U14 chỉ hoạt động ở tháng Ba.

Cách đối soát bằng tập ID giúp phát hiện lỗi mà `COUNT DISTINCT` thuần không giải thích được.

## 13. Tính WAU trailing 7 ngày và MAU trailing 30 ngày

### 13.1. Tạo ma trận người × ngày nhị phân

Để diễn giải dễ, tạo một bảng:

- Mỗi hàng = **một ngày địa phương**.
- Mỗi cột = **một user_id**.
- Giá trị **1** nếu user có hành vi đủ điều kiện trong ngày, ngược lại **0** nếu dữ liệu đủ và không có hoạt động.

Bài học dùng 14 user nên có thể pivot trong bộ nhớ. Với hàng triệu user, **không làm ma trận dense khổng lồ**; xem ghi chú về công cụ big data ở cuối mục.

~~~python
activity_panel = (
    user_days.assign(active=1)
    .pivot(
        index="local_day",
        columns="user_id",
        values="active",
    )
    .reindex(all_days)
    .fillna(0)
    .astype("uint8")
)

assert activity_panel.shape == (38, 14)
assert int(activity_panel.to_numpy().sum()) == 37
~~~

Chỉ được `fillna(0)` vì ví dụ đã **xác nhận coverage ngày** và ma trận bao gồm **danh sách user xác định cho kỳ phân tích**. Trong production, ngày mất log không phải 0; nếu không xử lý, rolling metric sẽ **thấp giả**.

### 13.2. Rolling bằng maximum của các chỉ báo theo từng người

Nếu một user có event vào bất kỳ ngày nào trong bảy ngày, rolling maximum của cột người ấy là **1**. Cộng các cột sau rolling max trả về **số user duy nhất** đã hoạt động ít nhất một lần trong cửa sổ.

~~~python
rolling7_by_user = (
    activity_panel.rolling(
        window=7,
        min_periods=7,
    ).max()
)

rolling30_by_user = (
    activity_panel.rolling(
        window=30,
        min_periods=30,
    ).max()
)

# min_count=1 giữ kết quả NaN cho kỳ chưa đủ ngày.
# Nếu dùng sum(axis=1) mặc định, một hàng toàn NaN
# có thể bị biến thành 0 gây hiểu nhầm "không active".
wau_trailing_7d = (
    rolling7_by_user
    .sum(axis=1, min_count=1)
    .rename("WAU_trailing_7d")
)

mau_trailing_30d = (
    rolling30_by_user
    .sum(axis=1, min_count=1)
    .rename("MAU_trailing_30d")
)

assert pd.isna(wau_trailing_7d.iloc[0])
assert pd.isna(mau_trailing_30d.iloc[0])

date_apr1 = pd.Timestamp("2026-04-01", tz=TZ)
date_apr7 = pd.Timestamp("2026-04-07", tz=TZ)

assert int(wau_trailing_7d.loc[date_apr1]) == 9
assert int(mau_trailing_30d.loc[date_apr1]) == 12
assert int(wau_trailing_7d.loc[date_apr7]) == 12
assert int(mau_trailing_30d.loc[date_apr7]) == 13

print(pd.concat([
    dau, wau_trailing_7d, mau_trailing_30d
], axis=1).tail(10))
~~~

**Vì sao `min_periods=30` quan trọng?** Ngày 05/03 chưa có đủ 30 ngày dữ liệu kể từ 01/03, dù ta có event U14. Một phép tính “30-day MAU” tại 05/03 từ dữ liệu chỉ bắt đầu 01/03 **chưa đủ lịch sử**, không được gọi là 30-day fully observed. Trả `NaN` hoặc “insufficient coverage”, không điền 0.

### 13.3. Kết quả rolling trên cùng snapshot

| As-of date | DAU ngày đó | WAU trailing 7 ngày | MAU trailing 30 ngày | Ghi chú |
|---|---:|---:|---:|---|
| **01/04/2026** | **4** | **9** (26/03–01/04) | **12** (03/03–01/04) | Tháng Tư mới có ngày đầu |
| **07/04/2026** | **3** | **12** (01–07/04) | **13** (09/03–07/04) | Có U13 chỉ hoạt động tháng Ba |

So với chỉ số theo lịch:

- \(\mathrm{WAU}_{\mathrm{calendar}}\) của tuần 06/04 **tính tới 07/04 = 7**, còn \(\mathrm{WAU}_{7}(07/04)=12\).
- \(\mathrm{MAU}_{\mathrm{calendar}}\) của tháng Tư **tính tới 07/04 = 12**, còn \(\mathrm{MAU}_{30}(07/04)=13\).
- Tại **01/04**, MAU calendar month-to-date mới có **4** user, trong khi trailing 30-day đã có **12**.

**Cùng một tên “WAU” hoặc “MAU”, số khác nhau vì cửa sổ khác nhau; không có công thức nào sai.** Sai là khi dashboard **không nói rõ định nghĩa**, hoặc người ra quyết định so hai đại lượng không cùng cửa sổ.

### 13.4. Kiểm tra quan hệ tập hợp

Với cùng as-of date, cùng người và cùng allowlist:

\[
\boxed{
\mathrm{DAU}(t)\le
\mathrm{WAU}_{7}(t)\le
\mathrm{MAU}_{30}(t)
}
\]

vì ngày hôm nay là tập con của bảy ngày, và bảy ngày là tập con của 30 ngày.

Ở **07/04**:

\[
\boxed{3\le12\le13}.
\]

~~~python
combined = pd.concat([
    dau, wau_trailing_7d, mau_trailing_30d
], axis=1).dropna()

assert (
    combined["DAU"]
    <= combined["WAU_trailing_7d"]
).all()

assert (
    combined["WAU_trailing_7d"]
    <= combined["MAU_trailing_30d"]
).all()
~~~

**Không áp máy móc bất đẳng thức này cho WAU calendar tuần 30/03–05/04 so MAU calendar tháng Tư**: tuần ấy có cả ngày tháng Ba, nên hai tập thời gian **không lồng nhau**.

### 13.5. Thực hiện ở quy mô dữ liệu lớn

Ma trận dense `ngày × hàng triệu user` tốn bộ nhớ. Trên kho dữ liệu lớn, nên:

- Lưu bảng user-day unique dạng **sparse/tabular**.
- Tính `COUNT(DISTINCT user_id)` theo các cửa sổ được thiết kế.
- Với rolling, dùng window join hoặc stateful aggregation/bitmap/HLL nếu có quy định về độ chính xác.
- Nếu dùng **HyperLogLog (HLL)** hoặc approximate distinct, ghi rõ **ước lượng**, mức sai số và không trình bày như số chính xác tuyệt đối.
- Tách **user metric grain** khỏi event-grain để tránh scan toàn raw events lặp lại.
- Giữ logic timezone, identity, allowlist và bộ lọc **giống nhau** giữa batch/streaming.

Không tối ưu hiệu năng bằng cách thay `COUNT DISTINCT user` thành tổng sự kiện; đó là **đổi estimand**, không phải tối ưu.

## 14. SQL mẫu để tính DAU, WAU, MAU lịch

Đoạn sau dùng **cú pháp PostgreSQL minh họa**, với một bảng giả định `analytics.raw_product_events`. SQL không yêu cầu chạy trên hệ thống thật trong bài này và sẽ cần thay tên bảng/cột theo môi trường sử dụng.

**Giả định kỹ thuật:** `occurred_at`, `received_at` là `timestamptz`; `event_id` dùng để dedupe; `is_internal` là boolean; source có dữ liệu đầy đủ và được phép truy cập.

~~~sql
WITH dedupe_ranked AS (
    SELECT
        event_id,
        user_id,
        event_name,
        occurred_at,
        received_at,
        environment,
        is_internal,
        ROW_NUMBER() OVER (
            PARTITION BY event_id
            ORDER BY received_at ASC
        ) AS delivery_rank
    FROM analytics.raw_product_events
),
logical_events AS (
    SELECT *
    FROM dedupe_ranked
    WHERE delivery_rank = 1
),
eligible_events AS (
    SELECT
        user_id,
        (
            occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS local_day
    FROM logical_events
    WHERE environment = 'production'
      AND is_internal IS FALSE
      AND user_id IS NOT NULL
      AND user_id <> ''
      AND event_name IN (
          'rental_search_submitted',
          'rental_listing_viewed',
          'rental_checkout_started'
      )
),
user_days AS (
    SELECT DISTINCT
        user_id,
        local_day
    FROM eligible_events
)
SELECT
    'DAU_calendar' AS metric,
    local_day AS period_start,
    COUNT(DISTINCT user_id) AS active_users
FROM user_days
GROUP BY local_day

UNION ALL

SELECT
    'WAU_calendar' AS metric,
    DATE_TRUNC(
        'week', local_day::timestamp
    )::date AS period_start,
    COUNT(DISTINCT user_id) AS active_users
FROM user_days
GROUP BY DATE_TRUNC(
    'week', local_day::timestamp
)::date

UNION ALL

SELECT
    'MAU_calendar' AS metric,
    DATE_TRUNC(
        'month', local_day::timestamp
    )::date AS period_start,
    COUNT(DISTINCT user_id) AS active_users
FROM user_days
GROUP BY DATE_TRUNC(
    'month', local_day::timestamp
)::date

ORDER BY metric, period_start;
~~~

**Lưu ý quan trọng:**

- `ROW_NUMBER()` là ví dụ dedupe kỹ thuật; trước nó cần **kiểm event_id collision/payload conflict**. Nếu cùng ID có hai nội dung nghiệp vụ khác nhau, không chọn bản đầu rồi coi mọi thứ hợp lệ.
- Với `is_internal` missing/null, điều kiện `IS FALSE` loại record chưa được phân loại; đó là chính sách **thận trọng** của truy vấn minh họa, cần ghi đo **unknown traffic** riêng.
- Query chỉ đưa ra **kỳ có ít nhất một event**. Để có ngày/tuần **0**, cần join với **calendar table** có coverage đã xác minh.
- `DATE_TRUNC('week',...)` trong PostgreSQL lấy **thứ Hai**; SQL dialect khác có thể dùng tuần bắt đầu Chủ nhật hoặc có cấu hình riêng.
- Muốn tính rolling seven/thirty từ SQL cần truy vấn cửa sổ **trên tập user-day**, không cộng bảy/thirty DAU.
- Truy vấn không tự xử lý **người chưa có user_id**, event đến trễ, consent, version event, join nhiều nguồn hoặc định nghĩa cụ thể về list view; những việc ấy phải được xử lý qua pipeline/contract.

### 14.1. Ví dụ phép đếm sai thường gặp

~~~sql
-- SAI nếu mục tiêu là DAU:
SELECT
    DATE(occurred_at) AS day_utc,
    COUNT(*) AS dau_wrong
FROM analytics.raw_product_events
GROUP BY 1;
~~~

Truy vấn trên vừa:

1. Đếm **event** chứ không distinct user.
2. Dùng **ngày UTC** theo cách diễn giải của database thay cho ngày Việt Nam.
3. Không loại staging/internal.
4. Không lọc danh sách hành vi đủ điều kiện.
5. Không dedupe retry.
6. Có thể tính server notification như active user.

Chỉ cần sửa `COUNT(*)` thành `COUNT(DISTINCT user_id)` vẫn chưa đủ nếu **lọc/quy tắc thời gian** sai.

## 15. DAU/MAU “stickiness”: tính được nhưng phải diễn giải đúng

Một tỷ số thường dùng để mô tả mức độ hoạt động thường xuyên là:

\[
\boxed{
\mathrm{Stickiness}(t)
=
\frac{\mathrm{DAU}(t)}
{\mathrm{MAU}_{30}(t)}
}.
\]

Với **07/04/2026** trong bộ dữ liệu giả định:

\[
\frac{3}{13}
\approx0.2308
=\boxed{23.08\%}.
\]

Ý nghĩa **hạn chế nhưng hữu ích**: trong tập **13 user hoạt động ít nhất một lần trong 30 ngày kết thúc 07/04**, có **3 user hoạt động ngay ngày 07/04**. Đây **không phải** tỷ lệ giữ chân, tỷ lệ chuyển đổi, mức hài lòng, hay lời khẳng định rằng “mỗi người dùng sẽ hoạt động 23,08% số ngày”.

### 15.1. Average DAU / calendar MAU

Với một **tháng lịch đã hoàn tất**, cùng quần thể và cùng định nghĩa event:

\[
\frac{\mathrm{Average\ DAU\ in\ month}}
{\mathrm{MAU}_{\mathrm{calendar}}}
=
\frac{\sum_d\mathrm{DAU}(d)}
{\mathrm{DaysInMonth}\times
\mathrm{MAU}_{\mathrm{calendar}}}.
\]

Trong mô hình này, tử số \(\sum_d\mathrm{DAU}\) là **tổng active user-days**. Chia cho \(\mathrm{MAU}\) cho **trung bình số ngày hoạt động trên mỗi active user trong tháng**, rồi chia số ngày trong tháng là **tỷ lệ ngày hoạt động trung bình** của tập active users trong tháng.

**Công thức khác với DAU của một ngày bất kỳ chia MAU của tháng đó.** Đừng gắn cả hai cùng tên “stickiness” khi một báo cáo lấy single-day DAU còn báo cáo khác lấy average DAU.

### 15.2. Vì sao không suy phẩm chất sản phẩm từ một tỷ số?

- Một ứng dụng nhắn tin có thể kỳ vọng sử dụng hàng ngày.
- Nền tảng đặt thuê thiết bị có thể được sử dụng **theo nhu cầu từng tuần/tháng**, nên DAU/MAU thấp hơn không tự là thất bại.
- Một chiến dịch kéo nhiều người “thử một lần” vào MAU có thể làm ratio **giảm** dù quy mô tăng.
- Một sự cố logging trên một platform có thể làm DAU và MAU thay đổi **khác tốc độ**.
- Một tính năng tăng tiện lợi có thể **giảm số lần phải quay lại** mà không làm giảm giá trị thực tế.

**DAU/MAU là chỉ số tương tác tần suất**, phải đọc cùng activation, retention, booking outcomes, trải nghiệm và mục tiêu sản phẩm.

### 15.3. Không gọi stickiness là retention

**Retention** thường bắt đầu với **một cohort xác định tại thời điểm gốc** (ví dụ user đăng ký tuần 1), sau đó đo tỷ lệ cohort **quay lại có hành vi đủ điều kiện** ở tuần 2, tuần 4, v.v.

**DAU/MAU** đếm **tập người hoạt động trong cửa sổ** mà không theo dõi họ thuộc cohort đăng ký nào. Nó không phân biệt người mới và người cũ, không chỉ ra ai rời bỏ hoặc quay lại.

Nếu cần trả lời “bao nhiêu người kích hoạt tuần trước quay lại tuần này?”, phải dùng **cohort retention**, không dùng DAU chia MAU.

## 16. Phân khúc và vấn đề trùng người giữa các nhóm

### 16.1. Một người có thể xuất hiện trong nhiều kênh

Giả sử U01 dùng cả web và iOS cùng ngày:

- Trong **DAU toàn hệ thống**, U01 đếm **1**.
- Trong **DAU web**, U01 đếm **1**.
- Trong **DAU iOS**, U01 cũng đếm **1**.

Khi đó:

\[
\mathrm{DAU}_{\mathrm{web}}
+
\mathrm{DAU}_{\mathrm{iOS}}
\ge
\mathrm{DAU}_{\mathrm{total}}
\]

nếu người dùng có thể hoạt động trên nhiều platform. **Không cộng unique users theo platform để lấy total** nếu các tập có thể chồng lên nhau.

### 16.2. Phân loại theo first-touch hoặc last-touch?

Nếu dashboard yêu cầu **một platform chính trên mỗi user**, có thể chọn:

- First qualifying platform trong kỳ.
- Last qualifying platform trong kỳ.
- Platform của lần booking đầu.
- Platform đã đăng ký tài khoản.
- Một cách gán trọng số nếu có lý do rõ.

Nhưng mỗi quy tắc trả lời **câu hỏi khác**. Không được dùng last-touch trong tháng này và first-touch trong tháng trước rồi so như thể cùng metric.

### 16.3. Phân khúc có thể đổi trong kỳ

Ví dụ một người chuyển từ “new” sang “returning” giữa tuần. Nếu đếm distinct user trong cả hai nhóm **theo sự kiện**, người đó có thể xuất hiện **hai nhóm**. Khi cần một bảng thành phần cộng đúng tổng, phải xác định **một trạng thái phân khúc tại một thời điểm/chính sách** cho mỗi user trong cùng window.

Tương tự, mức giá, khu vực, subscription plan hoặc thử nghiệm A/B có thể đổi. Cần lưu **assignment timing** và dùng **tiền can thiệp** cho phân khúc nếu so tác động nhân quả.

## 17. Tính hợp lệ của so sánh theo thời gian

### 17.1. Mùa vụ và chu kỳ tuần

DAU thứ Bảy có thể khác thứ Hai. So DAU hôm nay với hôm qua dễ gây báo động giả nếu traffic có nhịp tuần. Một phân tích hữu ích có thể so:

- Cùng thứ trong tuần trước.
- Bảy ngày gần nhất với bảy ngày trước đó.
- Các tuần lịch **đã kết thúc**.
- Cùng kỳ có số ngày và điều kiện chiến dịch tương đương.
- Theo phân khúc/kênh để kiểm composition.

Không tự coi chênh DAU là do chiến dịch marketing: có thể do ngày nghỉ, thiết bị sẵn có, giá, thời tiết hoặc instrumentation.

### 17.2. Thay đổi sự kiện hoặc identity có thể tạo điểm gãy

Một ngày deploy SDK mới có thể khiến:

- `rental_listing_viewed` phát hai lần mỗi lượt xem.
- Event checkout đổi tên.
- Người dùng anonymous trước đây được nối sang registered.
- Staging traffic lẫn production.
- Một SDK app ngừng gửi `user_id`.
- Server events đến trễ hơn bình thường.

Tác động đến **event count** và **unique active users** có thể khác nhau. Cần giám sát **unique users theo platform, event_name, schema_version, ID missing rate, bot/test filters, ingest lag**, và giữ change log.

### 17.3. Có hoạt động không bằng có chất lượng

DAU tăng có thể đến từ:

- Nhiều người mới bắt đầu tìm kiếm thiết bị.
- Khách hiện tại quay lại thường xuyên.
- Người dùng gặp lỗi nên phải thao tác nhiều (event count tăng nhưng DAU không nhất thiết tăng).
- App bị mở tự động hoặc events bị gửi nhầm.
- Chiến dịch kéo traffic kém phù hợp.

Để đánh giá sản phẩm, hãy đặt DAU/WAU/MAU bên cạnh **activation conversion, booking confirmation, abandonment, lỗi thanh toán, retention theo cohort và giá trị kinh tế**, với định nghĩa/mẫu số rõ ràng. Tránh dùng một con số active users để kết luận nguyên nhân.

## 18. QA dữ liệu: khi nào con số có vẻ đúng nhưng không đáng tin?

### 18.1. Quality checklist tại nguồn

| Kiểm tra | Câu hỏi | Nếu sai |
|---|---|---|
| **Event allowlist** | Các event được tính có đúng nghĩa? | Count không còn là meaningful activity |
| **Event retry** | Cùng `event_id` có nhiều deliveries? | Event count bị thổi phồng |
| **User identity** | `user_id` có hợp lệ, ổn định và được phép dùng? | DAU/WAU/MAU tăng/giảm giả |
| **Anonymous coverage** | Tỷ lệ event chỉ có anonymous ID là bao nhiêu? | Registered DAU không đại diện tất cả visitor |
| **Test/internal filter** | Staging, bot, QA account bị loại đúng? | Traffic không thật bị tính |
| **Timestamp** | `occurred_at` có timezone và event time đúng? | Chuyển sai ngày/tuần/tháng |
| **Ingest delay** | Dữ liệu của ngày cuối đã đủ? | DAU ngày gần nhất thấp giả |
| **Missing partitions** | Không có log là 0 hay pipeline hỏng? | Cửa sổ rolling bị thiếu |
| **Join fanout** | Join làm nhân đôi event? | Count hoặc metric downstream phình |
| **Metric change log** | Event allowlist/identity/window có đổi? | So kỳ sai định nghĩa |
| **Schema versions** | Producer cũ/mới có giữ semantic giống nhau? | Mất hoặc tăng người dùng giả |

### 18.2. Chiến lược đo ngày thiếu

Giả sử một ngày bị mất toàn bộ log và dashboard có bước:

~~~python
daily = daily.reindex(all_days, fill_value=0)
~~~

Nếu coverage không được xác minh, code đó **tạo một DAU=0 giả**. Trong sản phẩm thực tế cần ít nhất một **data completeness signal** độc lập:

- Source heartbeat hoặc partition ready.
- Lag event ingestion theo pipeline.
- Bản ghi nguồn giao dịch có thể đối soát.
- Số event theo platform/region.
- Quá trình backfill đã kết thúc hay chưa.

Khi data quality chưa đạt, dashboard nên hiển thị **NA/chưa hoàn thiện**, không nên vẽ 0 rồi giải thích “sản phẩm không có người dùng”.

### 18.3. Một kiểm tra tính nhất quán hữu ích

Nếu cùng cửa sổ và cùng quần thể:

\[
\mathrm{DAU}(t)
\le
\mathrm{WAU}_{7}(t)
\le
\mathrm{MAU}_{30}(t).
\]

Khi bất đẳng thức sai, có thể đã:

- Dùng event allowlist khác nhau.
- Dùng timezone khác nhau.
- Tính user identity khác nhau.
- Lấy snapshot có lag khác nhau.
- Nhầm calendar và trailing window.
- Đếm session/event cho một metric.

**Nhưng một bất đẳng thức đúng không chứng minh toàn bộ hệ thống đúng**: nếu tất cả metric đều bị mất 20% traffic như nhau, chúng vẫn có thể thỏa quan hệ mà đều sai.

## 19. Dashboard DAU/WAU/MAU nên có gì?

### 19.1. Đặt tên metric đủ nghĩa

Thay vì card chỉ ghi `WAU 12`, nên ghi:

> **WAU (tuần lịch thứ Hai–Chủ nhật, registered active users, production, hành vi đủ điều kiện).** Kỳ 30/03–05/04/2026; **12** người, snapshot đủ dữ liệu.

Với rolling:

> **WAU (7 ngày kết thúc 07/04/2026, giờ Việt Nam).** Tính từ 01–07/04/2026; **12** người, cửa sổ hoàn chỉnh.

Với MAU:

> **MAU tháng 04/2026 tính tới hết 07/04: 12 người** — **month-to-date**, không phải MAU tháng hoàn thiện.

### 19.2. Những phần nên xuất hiện cạnh số chính

- **As-of timestamp** và dữ liệu đã trưởng thành tới đâu.
- **Timezone** và lịch tuần bắt đầu ngày nào.
- **Event allowlist version** hoặc link metric definition.
- **Quần thể**: registered accounts, all visitors, active paying users...?
- **Độ đủ dữ liệu** và ngày thiếu nếu có.
- **So sánh tương xứng**: full week vs full week; trailing7 vs trailing7.
- **Phân khúc quan trọng** nếu mẫu số/identity thống nhất.
- **Chú thích thay đổi logging** và chiến dịch bất thường.
- **Bảng số** cho những điểm cần đọc chính xác.

Không cần cho mọi người xem raw `user_id`; dashboard nên trình bày **số tổng hợp** và tuân theo quyền truy cập/bảo mật.

### 19.3. Đồ thị minh họa

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(10, 4.5))

ax.plot(
    dau.index,
    dau.values,
    marker="o",
    markersize=3,
    label="DAU",
)

ax.set_xlabel("Ngày theo Asia/Ho_Chi_Minh")
ax.set_ylabel("Registered active users (người/ngày)")
ax.set_title(
    "DAU — dữ liệu mô phỏng có coverage ngày đầy đủ"
)
ax.grid(alpha=0.25)
ax.legend()

plt.xticks(rotation=30)
plt.tight_layout()
plt.show()

# Hình thứ hai có thể vẽ riêng WAU7 và MAU30,
# ghi rõ windows và chỉ hiện sau khi đủ lịch sử.
fig, ax = plt.subplots(figsize=(10, 4.5))

ax.plot(
    wau_trailing_7d.index,
    wau_trailing_7d.values,
    label="Active trong 7 ngày gần nhất",
)

ax.plot(
    mau_trailing_30d.index,
    mau_trailing_30d.values,
    label="Active trong 30 ngày gần nhất",
)

ax.set_xlabel("Ngày kết thúc cửa sổ, giờ Việt Nam")
ax.set_ylabel("Người dùng duy nhất (người)")
ax.set_title("WAU7 và MAU30: hai tập thời gian lồng nhau")
ax.legend()
ax.grid(alpha=0.25)

plt.xticks(rotation=30)
plt.tight_layout()
plt.show()
~~~

Biểu đồ phải **không nối chuỗi qua ngày NA do thiếu dữ liệu** như thể vẫn có số hợp lệ. Đường rolling bắt đầu sau khi đủ lịch sử, do đó các ngày đầu `NaN` là đúng.

## 20. Sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| `COUNT(*)` trên raw logs rồi gọi là DAU | Đếm event, bao gồm retry | Dedup event và `COUNT DISTINCT user_id` đúng ngày |
| Dedupe event_id nhưng không dedupe user/day | Nhiều hành động cùng ngày vẫn đếm lặp | Tạo grain `user_id × local_day` |
| Gộp `app_opened` với hành vi có giá trị | “Active” không phản ánh tương tác thực | Event allowlist có owner và trigger rõ |
| Tính push delivery thành hoạt động | Người nhận không nhất thiết hành động | Tách marketing delivery khỏi user action |
| Đếm server confirmation là người đang hoạt động | Server có thể xác nhận khi user offline | Chọn event theo semantics, không theo “conversion tốt” |
| Lấy `session_id` thay `user_id` | Một người nhiều phiên | Chốt đơn vị identity |
| Tự coi anonymous ID là con người unique | Cookie/device có thể khác người thật | Chỉ số anonymous riêng và policy stitching |
| Loại user_id null không ghi tỷ lệ | Mất dữ liệu pre-login che khuất | Báo identity coverage và population |
| Gộp staging/QA/bot vào production | Metric phình | Bộ lọc được duyệt và monitor |
| Lấy ngày UTC cho thị trường Việt Nam | Chuyển event sang ngày/tuần khác | Convert timezone trước khi lấy date |
| `SUM(DAU)` thành WAU | Một user lặp qua nhiều ngày | Union/distinct theo tuần |
| MAU = tổng bốn WAU | User chồng lên nhiều tuần | Distinct theo tháng |
| Gọi trailing30 là “tháng này” | Cửa sổ cắt hai tháng | Label calendar vs trailing |
| So tuần đang chạy hai ngày với tuần đủ bảy ngày | Xu hướng giảm giả | So full weeks hoặc aligned WTD |
| So tháng MTD với tháng trước hoàn tất | Sai kỳ | Align periods, ghi rõ partial |
| Điền 0 cho ngày mất log | Tạo đáy giả, rolling thấp giả | Coverage QA và NA |
| Rolling sớm khi thiếu lịch sử | Under-count và hiểu sai | `min_periods`, window coverage |
| Đếm user sau join one-to-many không kiểm fanout | Event và conversion phình | Kiểm grain trước/sau join |
| Gộp tỷ lệ web+iOS bằng phép cộng | Cross-platform trùng user | Union distinct ở cấp global |
| Lấy số DAU tăng làm bằng chứng retention tốt | Không theo cohort | Dùng retention cohort đúng |
| Lấy DAU/MAU làm satisfaction | Tần suất không phản ánh chất lượng | Thêm outcome, guardrail, nghiên cứu người dùng |
| Thay active-event list rồi so xuyên lịch sử | Gãy định nghĩa | Metric version + backfill/annotation |
| Không xem metadata của SDK/schema | Một platform mất log | Theo dõi event×source×version |
| Dùng approximate distinct mà giấu sai số | Con số bị hiểu là chính xác | Label HLL/precision và kiểm |
| Công bố user_id trong dashboard rộng | Rủi ro privacy | Chỉ xuất tổng hợp, quyền truy cập |
| Giải thích DAU tăng là do tính năng | Tương quan không đủ nhân quả | Thiết kế A/B hoặc phân tích nhân quả |
| Mục tiêu business cần khách “đặt thuê” nhưng metric là “xem listing” | Đo không khớp quyết định | Định nghĩa metric theo câu hỏi nghiệp vụ |

## 21. Bài tập thực hành

### Đề bài

Tất cả dữ liệu trong phần này **mô phỏng**. Dùng bảng user–ngày ở mục 8 hoặc chạy đoạn pandas mục 9–13; không cần tệp ngoài. Mỗi câu đều phải giữ **registered-user policy**, **giờ Việt Nam**, **danh sách event đủ điều kiện** và **điều kiện coverage** như đã công bố, trừ khi câu hỏi yêu cầu thay đổi giả định.

1. Viết một câu định nghĩa DAU có đủ **user ID, hành vi, cửa sổ, timezone, nguồn và bộ lọc**.
2. U01 tạo ba lượt tìm kiếm và hai lượt xem listing cùng một ngày; U02 bắt đầu checkout một lần. DAU của ngày là bao nhiêu nếu tất cả event đều đủ điều kiện?
3. Vì sao `app_opened` hoặc `notification_delivered` không thuộc allowlist “hành vi chủ động” của bài?
4. Vì sao `rental_booking_confirmed` có thể là event quan trọng nhưng không nên tự động tính là DAU của khách đúng ngày backend confirmed?
5. Phân biệt `event_id`, `session_id` và `user_id` khi tính unique active.
6. Trong bộ log, có bao nhiêu **raw deliveries**, **logical events sau dedupe**, **logical qualifying events** và **user–days**?
7. U02 có hai event khác nhau ngày 23/03 và một retry cùng `event_id`. Có mấy lần U02 đóng góp vào **DAU 23/03**?
8. Một event lúc 00:15 ngày 30/03 giờ Việt Nam thuộc ngày nào theo UTC? Nếu group theo UTC, nó có thể bị chuyển sang tuần nào?
9. Tính DAU ngày **23/03**, **30/03**, **01/04** và **07/04**.
10. Vì sao `dau.sum()=37` không có nghĩa 37 người duy nhất trong toàn kỳ?
11. Kể tên user thuộc WAU **tuần 23–29/03**; WAU bằng bao nhiêu?
12. Kể tên user thuộc WAU **tuần 30/03–05/04**; WAU bằng bao nhiêu?
13. WAU calendar tuần bắt đầu 06/04 tính tới hết 07/04 là bao nhiêu? Có được gọi là WAU **toàn tuần 06–12/04** không?
14. Tính MAU **tháng Ba** và MAU **tháng Tư tính tới 07/04**; tại sao không so chúng như hai tháng hoàn chỉnh?
15. Tại sao U13 có trong MAU tháng Ba và trailing30 tới 07/04 nhưng không trong MAU tháng Tư?
16. Tại sao U14 có trong MAU tháng Ba nhưng không trong trailing30 tới 07/04?
17. Trailing seven-day window kết thúc 07/04 gồm những ngày nào? Tính WAU7.
18. Trailing thirty-day window kết thúc 07/04 gồm những ngày nào? Tính MAU30.
19. Tại 01/04, MAU calendar month-to-date có bao nhiêu người? MAU30 có bao nhiêu? Vì sao khác?
20. Giải thích vì sao `DAU(t) ≤ WAU7(t) ≤ MAU30(t)` khi cùng định nghĩa. Cho giá trị tại 07/04.
21. Tính `DAU(07/04) / MAU30(07/04)` và diễn giải **không** dùng từ retention.
22. Nếu toàn bộ log ngày 04/04 bị mất, có nên điền `DAU=0` không? Cần kiểm gì?
23. Nếu một user hoạt động cả web và iOS, vì sao tổng `DAU_web + DAU_iOS` có thể lớn hơn `DAU_all`?
24. Một dashboard đổi event allowlist giữa tháng; số MAU tăng. Nêu ít nhất ba cách kiểm xem tăng là thật hay do instrumentation.
25. Viết SQL/pandas pseudocode để tính unique active theo **tuần bắt đầu thứ Hai** từ bảng user–day.
26. Viết một **metric contract** ngắn cho `WAU_trailing_7d`: tử số, cửa sổ, user population, timezone, exclusion, as-of/coverage.
27. Nêu điểm khác nhau giữa DAU/MAU “stickiness”, activation và cohort retention; một chỉ số nào không thể thay cho các chỉ số kia?
28. Viết đoạn kết luận 5–7 câu cho stakeholder từ bộ dữ liệu: có DAU, WAU, MAU calendar và rolling, cảnh báo partial period và không suy nhân quả.

### Gợi ý tự đối chiếu và đáp án

1. Ví dụ: “DAU là số **registered user_id duy nhất** có ít nhất một event trong `rental_search_submitted`, `rental_listing_viewed`, `rental_checkout_started` tại production, không internal/bot, nhóm theo **ngày Asia/Ho_Chi_Minh** của `occurred_at`, sau dedupe theo `event_id` và khi ngày đã đủ log.”
2. **2**: U01 và U02. Các event của U01 không tạo thêm người.
3. Vì mở app/push delivery có thể do tự động hoặc không phản ánh hành động có giá trị. Đây là quyết định **metric contract**, không nói chúng vô ích trong mọi báo cáo.
4. Backend có thể hoàn tất trạng thái khi user offline; nếu định nghĩa active là hành vi chủ động, dùng event do user thực sự thực hiện, hoặc định nghĩa “booking-active” riêng.
5. `event_id`: logical event để dedupe retry; `session_id`: phiên; `user_id`: khóa tài khoản để distinct active.
6. **45 raw**, **44 logical** sau dedupe, **38 logical eligible**, **37 user–days**.
7. **Một** lần trong DAU 23/03; còn các event khác là những hành động, retry không làm tăng active person.
8. UTC là **29/03/2026 17:15**. Nếu dùng tuần thứ Hai–Chủ nhật UTC, sự kiện bị đưa vào **tuần 23–29/03** thay vì **tuần 30/03–05/04** theo Việt Nam.
9. `DAU(23/03)=2`, `DAU(30/03)=4`, `DAU(01/04)=4`, `DAU(07/04)=3`.
10. `37` là **tổng cặp người–ngày**, một user được cộng qua nhiều ngày; toàn bộ chỉ có **14 user khác nhau**.
11. `U01,U02,U03,U04,U05,U09,U10`; **WAU=7**.
12. `U01` tới `U12`; **WAU=12**.
13. **7**, nhưng mới có dữ liệu **06–07/04**; là **week-to-date**, không phải tuần hoàn tất.
14. Tháng Ba **11** (đủ 31 ngày), tháng Tư **12** (mới 01–07/04). Không so trực tiếp hai tháng với độ dài quan sát khác nhau.
15. U13 hoạt động **20/03**, nằm trong 09/03–07/04 nhưng không nằm trong 01–07/04.
16. U14 chỉ hoạt động **05/03**, ngoài cửa sổ 09/03–07/04 nhưng thuộc tháng Ba.
17. **01/04–07/04**, **WAU7=12** (U01 đến U12).
18. **09/03–07/04**, **MAU30=13** (U01–U13).
19. MAU calendar **01/04 chỉ 4** (U01,U05,U06,U11); MAU30 ngày 01/04 là **12**, vì cửa sổ tính cả các hoạt động tháng Ba.
20. Cửa sổ 1 ngày nằm trong 7 ngày, rồi nằm trong 30 ngày, nên tập user lồng nhau; tại 07/04: **3 ≤ 12 ≤ 13**.
21. `3/13≈23,08%`. Đây là tỷ lệ người của tập active 30 ngày có hoạt động **ngày 07/04**, không phải retention hay tần suất cá nhân cố định.
22. **Không.** Kiểm partition heartbeat, ingest lag, backfill, nguồn giao dịch/SDK theo platform; để **NA** nếu chưa đủ coverage.
23. Một người hoạt động ở hai platform được tính vào mỗi platform nhưng chỉ **một** ở total theo user ID; không cộng hai tập unique bị chồng.
24. Kiểm change log/metric version, số event theo tên/schema/platform, tỷ lệ missing user ID, traffic và bot filters; có thể backfill cùng định nghĩa trước/sau deploy.
25. Tạo `week_start=local_day - weekday_days`, nhóm theo week_start, `COUNT(DISTINCT user_id)`; phải dùng timezone trước khi lấy ngày.
26. Ví dụ: “Một user_id registered duy nhất có ≥1 event đủ điều kiện production, không internal trong **7 ngày địa phương** kết thúc as-of date, từ `t-6` tới `t` bao gồm; dùng `occurred_at` theo Asia/Ho_Chi_Minh; chỉ công bố khi đủ 7 ngày history và ingest.”
27. DAU/MAU đo **mức hoạt động của tập cửa sổ**; activation đo **đạt mốc giá trị lần đầu**; retention đo **quay lại theo cohort**. Không suy chỉ số này từ chỉ số kia.
28. Ví dụ: “Trong dữ liệu mô phỏng đã làm sạch, ngày **07/04** có **3 DAU** (U04, U08, U10). Tuần lịch **30/03–05/04** có **12 WAU**, còn tuần lịch bắt đầu **06/04** mới có **7 người tính đến 07/04** nên chưa so như full week. MAU tháng Ba hoàn chỉnh là **11**, trong khi MAU tháng Tư tính tới 07/04 là **12**, chưa phải tháng hoàn chỉnh. Tại 07/04, rolling 7 ngày có **12** người và rolling 30 ngày có **13**, khác các chỉ số lịch do cửa sổ khác. Tất cả số liệu đều đếm **user_id duy nhất** có event nằm trong allowlist, không gồm notification, staging, internal hoặc anonymous-only. Chúng mô tả hoạt động trong dữ liệu giả định, không chứng minh một tính năng gây tăng engagement.”

## 22. Checklist chuẩn bị và công bố DAU, WAU, MAU

- [ ] Câu hỏi kinh doanh được phát biểu rõ: active **người**, phiên, đơn hay thiết bị?
- [ ] Đã chốt **registered/anonymous/all users** và phạm vi identity.
- [ ] User ID có chính sách ổn định, merge/split/anonymous stitching hợp lệ.
- [ ] Event allowlist phản ánh **hành vi đủ điều kiện**, có owner và trigger rõ.
- [ ] Đã phân biệt **active user** với **new signup, activated user, retained user**.
- [ ] Sự kiện backend không được tự tính là người **đang thao tác** nếu không phù hợp.
- [ ] Chỉ tính **production** và loại test/internal/bot theo quy tắc được phê duyệt.
- [ ] Event IDs được dedupe theo logical occurrence; payload collision được kiểm.
- [ ] Nhiều event hợp lệ cùng user/ngày không làm DAU tăng nhiều lần.
- [ ] Đơn vị distinct là **user_id**, không phải event/session/checkout/booking ID.
- [ ] Đã kiểm missing/null/empty user ID và tỷ lệ anonymous-only.
- [ ] Date được lấy từ `occurred_at` sau khi **chuyển timezone**.
- [ ] Lịch tuần bắt đầu **thứ Hai hoặc Chủ nhật** được ghi rõ.
- [ ] MAU là **tháng lịch** hay **trailing 30 days** được đặt tên rõ.
- [ ] WAU là **tuần lịch** hay **trailing seven days** được đặt tên rõ.
- [ ] Rolling 7/30 có đúng **ranh giới bao gồm**, đủ lịch sử và không lấy trùng ngày.
- [ ] WAU/MAU dùng **union distinct**, không cộng DAU/WAU con.
- [ ] Có kiểm **daily coverage**, event ingest lag, backfill và cờ snapshot complete.
- [ ] Ngày mất log được ghi **NA**, không tự coi là 0.
- [ ] Tuần/tháng chưa hoàn tất được gắn **WTD/MTD** hoặc so với kỳ tương ứng.
- [ ] Không so calendar WAU với rolling WAU mà không giải thích.
- [ ] Không so MAU tháng hoàn chỉnh với month-to-date như thể cùng horizon.
- [ ] Khi phân nhóm platform, đã kiểm người thuộc nhiều nhóm và **không cộng unique tùy tiện**.
- [ ] Khi tính tỷ lệ DAU/MAU, tử/mẫu dùng **cùng user population và active rule**.
- [ ] Không gọi DAU/MAU là retention hoặc satisfaction.
- [ ] Không suy tăng trưởng nhân quả từ một line chart DAU.
- [ ] SQL/Python có kiểm grain, distinct, timezone và identity condition.
- [ ] Metric definition và version thay đổi được ghi vào dashboard/change log.
- [ ] Có số liệu QA theo event, schema version, platform và môi trường.
- [ ] Output chỉ hiển thị số tổng hợp phù hợp quyền riêng tư, không phát tán ID raw.
- [ ] Kết luận ghi rõ **định nghĩa, thời gian, số lượng, trạng thái đủ dữ liệu và giới hạn**.

**Ghi nhớ:** DAU, WAU và MAU đo **quy mô tập người dùng duy nhất có hành vi đủ điều kiện trong cửa sổ được định nghĩa**, không đo số lượt event và không tự là bằng chứng về giữ chân hay giá trị kinh doanh. Muốn tính đúng, phải **lọc event hợp lệ, dedupe, xác định ID nhất quán, chuyển timezone trước khi nhóm ngày, rồi đếm distinct user trong từng ngày/tuần/tháng hoặc cửa sổ rolling**. Khi công bố số liệu, hãy ghi đủ **calendar hay rolling, as-of date, quần thể, hành vi, coverage và trạng thái partial period** để mọi quyết định về kích hoạt và tương tác đều có căn cứ.
