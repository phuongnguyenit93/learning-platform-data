# Định nghĩa cohort theo thời điểm gia nhập hoặc hành vi quan trọng

Một nền tảng cho thuê muốn trả lời hai câu hỏi: **“Những người đăng ký trong tuần 5/1 có còn quay lại sau hai tuần không?”** và **“Những người vừa gửi yêu cầu thuê hợp lệ đầu tiên có quay lại sau một tuần không?”**. Cả hai đều là phân tích cohort, nhưng **không có cùng mốc bắt đầu, mẫu số hay ý nghĩa quyết định**. Nếu lấy ngày tạo yêu cầu thuê làm ngày bắt đầu cho câu hỏi giữ chân người mới đăng ký, ta đã loại khỏi nhóm những người chưa bao giờ tạo yêu cầu — chính là các trường hợp có thể thất bại trong kích hoạt.

Bài **“Định nghĩa cohort theo thời điểm gia nhập hoặc hành vi quan trọng”** thuộc chương **Cohort và giữ chân** của module **DATA_ANALYTICS**. Phạm vi module là chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Để làm được điều đó, người phân tích cần xác định chính xác **ai gia nhập cohort, từ lúc nào, dựa trên hành vi gì và có đủ thời gian theo dõi hay không**, trước khi lập bảng retention hoặc kết luận sản phẩm hiệu quả.

Bài dùng một bộ **dữ liệu giả định** về đăng ký tài khoản, phiên tương tác có ý nghĩa và yêu cầu thuê được server xác nhận. Dữ liệu, ID, thời điểm và hành vi đều phục vụ minh họa, không phải dữ liệu thật của tổ chức.

**Nguyên tắc xuyên suốt:** Cohort là một **tập đơn vị có chung điều kiện và mốc thời gian được định nghĩa trước**. Retention/activation là **outcome đo sau mốc ấy**; không được dùng chính outcome tương lai để quyết định ai thuộc nhóm, trừ khi đó là một **cohort dựa trên hành vi** được công bố rõ và câu hỏi thực sự nhắm tới nhóm đã thực hiện hành vi đó.

## Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt cohort theo **thời điểm gia nhập** với cohort theo **lần đầu đạt hành vi/milestone quan trọng**.
2. Viết **cohort contract** gồm đơn vị, tiêu chí gia nhập, `t0`, timezone, cửa sổ quan sát, outcome, mẫu số và chính sách tái gia nhập.
3. Phân biệt **signup cohort**, **first-purchase/first-request cohort**, **calendar activity cohort** và **segment**, tránh dùng lẫn thuật ngữ.
4. Tính cohort retention theo **tuần kể từ mốc** mà không nhầm với tuần lịch.
5. Tính **7-day activation**, **week-1 returning retention**, **week-2 retention** và **continuous retention** với mẫu số tương ứng.
6. Xây behavioral cohort từ **first valid event** trên nguồn server, xử lý sự kiện lặp, hủy, backfill và cùng user có nhiều hành vi.
7. Đọc ma trận cohort theo từng hàng và nhận ra ảnh hưởng của cohort size, sample mix và right censoring.
8. Nhận diện **immortal-time bias, survivor/selection bias và post-treatment conditioning** khi chuyển mốc từ signup sang hành vi.
9. Xây dữ liệu người dùng–sự kiện và tính cohort bằng **SQL, Python pandas hoặc R** trên ví dụ tự chứa.
10. Đề xuất phân tích tiếp theo và khuyến nghị sản phẩm với giả định, giới hạn và bước kiểm tra dữ liệu rõ ràng.

## 1. Cohort là gì và vì sao mốc bắt đầu quan trọng?

**Cohort** là tập các đơn vị thỏa một quy tắc gia nhập đã xác định, thường cùng thời điểm hoặc cùng sự kiện mốc. Khi vẽ retention, mỗi người được đặt lên một trục **thời gian tương đối tính từ mốc của họ**, thay vì chỉ một trục ngày lịch chung.

Ví dụ:
- **Signup cohort:** Những user đăng ký trong tuần bắt đầu **05/01/2026**. `t0` của mỗi user là **thời điểm đăng ký**.
- **First-request cohort:** Những user tạo **yêu cầu thuê đầu tiên được server chấp nhận** trong tuần bắt đầu **19/01/2026**. `t0` của mỗi user là **thời điểm của yêu cầu đầu tiên**.
- **First-value cohort:** Những user lần đầu đạt một milestone giá trị được định nghĩa trước, ví dụ nhận phản hồi hợp lệ đầu tiên từ chủ tài sản. `t0` là thời điểm milestone đó được xác minh.
- **Subscription-start cohort:** Những tài khoản bắt đầu trả phí trong cùng tháng. Nếu đơn vị là account, mẫu số là **tài khoản**, không phải người dùng cá nhân.

Tên cohort không phải nhãn trang trí. Nó quyết định người **chưa bao giờ đạt milestone** có nằm trong mẫu số hay không, so sánh giữa cohort có còn hợp lý không, và liệu một tỷ lệ “giữ chân” đang đo **retention sau đăng ký** hay **retention sau một lần thành công ban đầu**.

### 1.1. Ba thành phần của một cohort contract

| Thành phần | Câu hỏi phải trả lời | Ví dụ |
| --- | --- | --- |
| **Eligibility / membership** | Ai có thể vào cohort, ở grain nào? | Một user đăng ký hợp lệ; loại test/bot theo quy tắc đã chốt |
| **Anchor `t0`** | Đếm thời gian từ sự kiện nào? | `signup_at` hoặc `first_accepted_request_at` |
| **Outcome / follow-up** | Đo hành vi nào sau `t0`, trong bao lâu? | Có phiên tìm tài sản có ý nghĩa trong tuần tuổi 1 |

Không được xây cohort bằng việc chọn “những người còn hoạt động ở tuần 2” rồi báo 100% week-2 retention: đó là **chọn mẫu theo outcome**.

### 1.2. Cohort và phân khúc không đồng nghĩa

**Phân khúc (segment)** nhóm người có một thuộc tính như plan, khu vực hoặc nguồn đăng ký; **cohort** thường thêm quy tắc **mốc gia nhập**. Có thể phân tích *signup cohort tuần 05/01 × thiết bị tại đăng ký*; hai chiều đó phục vụ hai mục đích khác nhau.

Một phân khúc cũng có thể biến đổi theo thời gian: user nâng cấp gói hoặc đổi khu vực. Để so retention theo plan ban đầu, hãy dùng **plan tại `t0`** chứ không vô tình chia nhóm bằng trạng thái sau khi biết ai còn hoạt động.

## 2. Hai họ cohort chính: mốc thời gian gia nhập và mốc hành vi

| Thuộc tính | Cohort theo thời điểm gia nhập | Cohort theo hành vi quan trọng |
| --- | --- | --- |
| **Quy tắc vào nhóm** | Gia nhập sản phẩm, đăng ký, cài đặt, bắt đầu subscription | Lần đầu gửi yêu cầu hợp lệ, thanh toán, đạt milestone giá trị |
| **Mốc `t0`** | `signup_at` / `first_seen_at` được chốt | `first_valid_behavior_at` |
| **Mẫu số** | Mọi đơn vị gia nhập đủ điều kiện và đủ thời gian quan sát | Chỉ những đơn vị **đã đạt hành vi** đủ điều kiện |
| **Người không bao giờ đạt hành vi** | **Vẫn nằm trong signup cohort** | **Không vào behavioral cohort** |
| **Tác vụ phù hợp** | Activation, user onboarding, new-user retention | Post-milestone engagement, repeat action, vòng đời sau giá trị đầu tiên |
| **Rủi ro chính** | Bot/test account, signup source drift, cohort mới chưa trưởng thành | Survivor selection, immortal-time bias, thay đổi định nghĩa milestone |
| **Không nên kết luận** | “Signup gây ra retention” nếu chỉ mô tả cohort | “Hành vi mốc làm tăng retention” nếu không có thiết kế nhân quả |

**Ví dụ nghiệp vụ:** Nếu câu hỏi là “Tỷ lệ người mới tạo yêu cầu trong bảy ngày đầu là bao nhiêu?”, mẫu số phải gồm **tất cả người đăng ký**, kể cả người **chưa từng tạo yêu cầu**. Nếu câu hỏi là “Sau yêu cầu đầu tiên, người dùng quay lại tìm tài sản tuần kế tiếp không?”, mẫu số tự nhiên là những người **đã có yêu cầu đầu tiên**, và cần nói rõ đây là nhóm được chọn theo hành vi.

### 2.1. Định nghĩa milestone “quan trọng”

Một milestone nên:
- Liên quan một **giá trị hoặc bước chuyển có nghĩa nghiệp vụ**, không chỉ click dễ phát.
- Có điều kiện **xác minh**: server accepted, payment settled, response validated...
- Có **business ID**/schema và timestamp đáng tin.
- Phân biệt **attempt** với **success**, tránh coi thao tác thất bại là kích hoạt.
- Có chính sách cho hủy, hoàn trả, chuyển trạng thái hoặc hành vi bị phát trùng.
- Được định nghĩa đủ ổn định để so các cohort theo thời gian.

Nếu thay “gửi yêu cầu thuê hợp lệ” thành “nhấn nút gửi”, phải đổi tên metric/cohort hoặc version contract. Hai sự kiện có thể có tỷ lệ và ý nghĩa rất khác.

## 3. Đơn vị, grain và quyền gia nhập cohort

Một cohort có thể tính theo **user, account, workspace, tổ chức, listing, yêu cầu thuê hoặc subscription**. Grain của cohort và grain của outcome có thể khác nhau, nhưng phép tổng hợp phải đưa về cùng đơn vị trước khi tính tỷ lệ.

Ví dụ:
- **User signup retention:** Một user = một đơn vị, dù có 10 phiên tìm kiếm.
- **Account payment retention:** Một account = một đơn vị, dù có 20 nhân viên.
- **Listing reactivation:** Một listing = một đơn vị, dù một người sở hữu nhiều listing.
- **First-request user cohort:** Một user gia nhập khi có yêu cầu đầu tiên, dù sau đó tạo thêm nhiều request.

### 3.1. Membership độc nhất hay tái gia nhập?

Cần quyết định từ trước:
- **First-ever cohort:** Mỗi user có **một mốc đầu tiên** vĩnh viễn. Phù hợp new-user activation và first successful request.
- **First-in-window cohort:** Lần đầu trong một khoảng lịch/nhóm điều kiện; có thể bỏ sót lịch sử trước khoảng nếu chưa kiểm tra.
- **Recurrent episode cohort:** Một user có thể vào nhiều đợt sau khi churn rồi quay lại, cần một `episode_id`/`cycle_id` và phân tích tương quan theo user.

**Không dùng “first request trong dữ liệu đang có” thay cho “first request ever”.** Nếu log chỉ bắt đầu tháng Một, người dùng đã có request từ tháng Mười Hai có thể bị gán sai là “first-ever” khi xuất hiện lại. Cần nguồn lịch sử hoàn chỉnh hoặc chỉ rõ đây là **first observed in available history**.

### 3.2. Khi identity thay đổi

Một người có thể đăng nhập từ hai thiết bị, đổi email, hoặc chuyển từ anonymous ID sang user ID. Nếu một cá nhân bị tách thành hai ID, cohort size và repeat retention có thể sai. Ngược lại, gộp nhầm hai người vào một ID sẽ làm hành vi của người này xuất hiện như retention của người kia.

Identity stitching cần có chính sách rõ ràng, được kiểm toán, không ép mọi anonymous events vào một user dựa trên suy đoán. Các chỉ số nên gắn với **identity graph version** nếu có thay đổi đáng kể.

## 4. Hai đồng hồ thời gian: lịch và tuổi cohort

Mỗi sự kiện có hai tọa độ thời gian:

1. **Calendar time:** ngày/tuần thực sự của sự kiện, ví dụ tuần bắt đầu 19/01/2026.
2. **Cohort age:** số ngày/tuần **kể từ `t0` của từng user**.

Với thời gian UTC và các khoảng tuần 7 ngày, có thể đặt:

\[
\mathrm{age\_week}_{i,e}
=
\left\lfloor
\frac{\mathrm{event\_at}_{i,e}-t_{0,i}}
{7\text{ ngày}}
\right\rfloor.
\]

Chỉ tính các sự kiện `event_at ≥ t0` cho outcome sau gia nhập. Quy ước:
- **Tuần tuổi 0 (W0):** \([t_0,\ t_0+7d)\).
- **Tuần tuổi 1 (W1):** \([t_0+7d,\ t_0+14d)\).
- **Tuần tuổi 2 (W2):** \([t_0+14d,\ t_0+21d)\).
- **Tuần tuổi 3 (W3):** \([t_0+21d,\ t_0+28d)\).

**W1 không có nghĩa tuần lịch thứ nhất của năm**. Nó là **tuần thứ hai theo cách đánh số từ W0**, bắt đầu sau khi người dùng đã trải qua đủ 7 ngày kể từ mốc.

### 4.1. Calendar-week cohort khác rolling 7-day windows

Một user đăng ký **Thứ Tư ngày 07/01**, vẫn thuộc cohort lịch **tuần bắt đầu 05/01** nếu quy tắc là tuần bắt đầu Thứ Hai. Nhưng W1 theo tuổi user bắt đầu **14/01**, không phải cứ tới Thứ Hai 12/01 là W1.

Nếu dùng `date_trunc('week', event_at) - date_trunc('week', signup_at)` để gán tuổi tuần, sẽ đo **khoảng cách giữa các tuần lịch**, không phải các cửa sổ 7 ngày đủ chiều dài cho mỗi user. Cả hai có thể hữu ích; phải chọn và đặt tên đúng. Bài chọn **rolling 7-day age windows** cho retention; nhãn cohort theo **tuần lịch của mốc gia nhập**.

### 4.2. Timestamp, timezone và ranh giới

- Dùng `event_time`/server accepted time cho mốc nghiệp vụ; `ingested_at` dùng để kiểm tra delay.
- Chuẩn hóa UTC trong các ví dụ. Nếu nghiệp vụ dùng ngày địa phương, định nghĩa vùng giờ và đổi mốc có ý thức.
- Dùng khoảng **nửa mở `[start,end)`**: một event đúng `t0+7d` thuộc W1, không phải W0.
- Khi tính calendar week theo UTC, `date_trunc('week', ts_utc)` lấy Thứ Hai đầu tuần trong PostgreSQL.
- Không cộng “7 × 24 giờ” một cách thiếu suy xét khi metric thực tế dùng **ngày lịch địa phương** qua chuyển giờ DST; phân biệt elapsed 168 giờ và calendar dates nếu thị trường có DST.
- Đổi timestamp từ client có clock skew sang giờ server khi contract cho phép, không bỏ qua chất lượng nguồn.

## 5. Bộ dữ liệu xuyên suốt: 12 người đăng ký theo ba tuần

*Tất cả dữ liệu dưới đây là giả định; mỗi user đăng ký đúng một lần trong phạm vi ví dụ. Để việc tính tay rõ ràng, 12 người đều đăng ký vào đầu ngày Thứ Hai của tuần cohort. Phần 4 đã giải thích rằng dữ liệu thực không nhất thiết có mốc chung như vậy.*

**Thời điểm chốt (as-of):** `2026-02-20T00:00:00Z`. Cả ba signup cohort đều có đủ ít nhất **28 ngày** theo dõi và tất cả first-request cohort trong bảng đủ **14 ngày** theo dõi. Giả sử dữ liệu server đã được đối soát, không có late-arrival ngoài thời hạn chốt.

| User | `signup_at` (UTC) | Signup cohort (tuần bắt đầu) | `first_accepted_request_at` (UTC) | Trạng thái |
| --- | --- | --- | --- | --- |
| **u01** | 05/01/2026 | 05/01 | 07/01 | First request ở W0 |
| **u02** | 05/01/2026 | 05/01 | 13/01 | First request ở W1 |
| **u03** | 05/01/2026 | 05/01 | — | Chưa có request hợp lệ |
| **u04** | 05/01/2026 | 05/01 | 26/01 | First request ở W3 |
| **u05** | 12/01/2026 | 12/01 | 14/01 | First request ở W0 |
| **u06** | 12/01/2026 | 12/01 | 20/01 | First request ở W1 |
| **u07** | 12/01/2026 | 12/01 | — | Chưa có request hợp lệ |
| **u08** | 12/01/2026 | 12/01 | 03/02 | First request ở W3 |
| **u09** | 19/01/2026 | 19/01 | 22/01 | First request ở W0 |
| **u10** | 19/01/2026 | 19/01 | — | Chưa có request hợp lệ |
| **u11** | 19/01/2026 | 19/01 | 02/02 | First request ở W2 |
| **u12** | 19/01/2026 | 19/01 | 20/01 | First request ở W0 |

Giả định `first_accepted_request_at` đã lấy **lần đầu tiên trong lịch sử thực sự**, từ nguồn server accepted và bỏ test/bot theo một contract thống nhất. Bảng thể hiện **một cột hành vi đầu tiên**, không phải đầy đủ các request lặp sau đó. Dữ liệu phiên tương tác để đo retention nằm ở phần 7.

### 5.1. Kiểm tra cohort size

- **Cohort signup 05/01:** u01–u04 = **4 user**.
- **Cohort signup 12/01:** u05–u08 = **4 user**.
- **Cohort signup 19/01:** u09–u12 = **4 user**.
- **Tổng signup:** **12 user**, không trùng.

Nếu một user có nhiều log `signup_completed` vì retry thì không được đưa họ vào hai lần; cần dedup theo user và một business signup timestamp đã xác minh.

## 6. Activation trong signup cohort: đừng loại người chưa từng kích hoạt

Định nghĩa **7-day activation** của ví dụ là: người đăng ký có **≥1 yêu cầu thuê được server chấp nhận** trong khoảng `[signup_at, signup_at+7d)`. Cùng mẫu số của signup cohort, dùng cờ nhị phân cho từng user:

\[
A_i^{(7d)}
=\mathbf 1\left(
\exists\,\mathrm{accepted\_request}_{i}
\text{ ở }[t_{signup,i}, t_{signup,i}+7d)
\right).
\]

Tỷ lệ:

\[
\widehat p_{\mathrm{activate,7d}}(c)
=
\frac{\sum_{i\in C_c}A_i^{(7d)}}{|C_c|}.
\]

| Signup cohort | User signup | First request trong W0 | W1 | W2 | W3 | Chưa bao giờ có request |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **05/01** | **4** | **1** (u01) | 1 (u02) | 0 | 1 (u04) | 1 (u03) |
| **12/01** | **4** | **1** (u05) | 1 (u06) | 0 | 1 (u08) | 1 (u07) |
| **19/01** | **4** | **2** (u09,u12) | 0 | 1 (u11) | 0 | 1 (u10) |
| **Tổng** | **12** | **4** | **2** | **1** | **2** | **3** |

### 6.1. Tỷ lệ kích hoạt trong bảy ngày

\[
p_{05/01}=\frac{1}{4}=\boxed{25\%},
\quad
p_{12/01}=\frac{1}{4}=\boxed{25\%},
\quad
p_{19/01}=\frac{2}{4}=\boxed{50\%}.
\]

Tổng 12 user:

\[
p_{\mathrm{all,7d}}=\frac{1+1+2}{12}
=\frac{4}{12}
=\boxed{33{,}33\%}.
\]

**Điểm ranh giới:** u02 có first request ngày 13/01, **8 ngày** sau signup 05/01, nên là **W1**, không được tính vào W0 dù đã có request “trong cùng tháng”. Tương tự u06 gửi request ngày 20/01 sau signup 12/01 **8 ngày**, nên không kích hoạt 7d.

### 6.2. Tỷ lệ từng đạt mốc trong 28 ngày

Trong dữ liệu đã trưởng thành 28d, **9/12 user** đạt ít nhất một accepted request trong W0–W3:

\[
p_{\mathrm{activate,28d}}
=\frac{9}{12}
=\boxed{75\%}.
\]

Đây là **28-day cumulative activation**, không phải 7-day activation. Việc đổi từ 33,33% sang 75% **không chứng minh cohort “giữ chân tốt hơn”**; ta đơn giản cho người dùng **nhiều thời gian hơn để có hành vi đầu tiên**. Cần so cùng horizon khi đánh giá giữa các cohort, phiên bản hoặc chiến dịch.

### 6.3. Cumulative activation không phải returning retention

Một người lần đầu tạo yêu cầu ở W3 (u04, u08) góp vào **cumulative activation by day 28**, nhưng không nhất thiết **quay lại** một tuần sau khi đã tạo yêu cầu. Activation hỏi **bao giờ đạt milestone đầu**, retention hỏi **có hoạt động vào các kỳ theo dõi hay không**.

Đổi câu hỏi từ “đã có hành vi lần đầu?” sang “có trở lại?” là đổi outcome; không dùng cùng một ma trận mà không ghi rõ định nghĩa.


## 7. Tạo ma trận retention từ cùng signup cohort

Để đo retention, cần định nghĩa **một hoạt động đủ ý nghĩa**. Trong ví dụ này, hoạt động là **`qualified_session`**, nghĩa là người dùng có một phiên tìm tài sản hợp lệ được server ghi nhận, đã thực hiện ít nhất một thao tác tìm kiếm hoặc xem danh sách tài sản; không tính bot, session thử nghiệm hoặc raw pageview vô nghĩa.

Dưới đây là **toàn bộ ngày hoạt động hợp lệ** trong dữ liệu giả định, tách khỏi accepted request ở phần 5–6. Các ngày là **UTC, năm 2026**:

| User | Signup cohort | Những ngày có `qualified_session` |
| --- | --- | --- |
| u01 | 05/01 | 06/01, 13/01, 20/01 |
| u02 | 05/01 | 07/01, 14/01 |
| u03 | 05/01 | 08/01, 21/01 |
| u04 | 05/01 | 09/01, 26/01 |
| u05 | 12/01 | 13/01, 20/01, 27/01 |
| u06 | 12/01 | 14/01, 21/01 |
| u07 | 12/01 | 15/01, 29/01 |
| u08 | 12/01 | 16/01, 02/02 |
| u09 | 19/01 | 20/01, 27/01, 03/02 |
| u10 | 19/01 | 21/01, 28/01, 04/02 |
| u11 | 19/01 | 22/01, 05/02 |
| u12 | 19/01 | 23/01, 09/02 |

Mỗi ngày trong bảng tượng trưng **ít nhất một** phiên hợp lệ. Một user có hai phiên trong cùng tuần vẫn chỉ được đếm **một** ở week-retention user-level.

### 7.1. Quy tắc returning retention theo từng tuần tuổi

Với user \(i\) đăng ký tại \(t_{0,i}\), định nghĩa:

\[
R_{i,k}
=
\mathbf 1\left(
\exists\text{ qualified session của }i
\text{ trong }[t_{0,i}+7k d,\ t_{0,i}+7(k+1)d)
\right).
\]

Với cohort \(C_c\) đủ thời gian quan sát ở tuần tuổi \(k\):

\[
\widehat R_{c,k}
=
\frac{\sum_{i\in C_c}R_{i,k}}{|C_c|}.
\]

Trong ví dụ, các cohort **đều có đủ 28 ngày** theo dõi tại as-of 20/02/2026; do đó mẫu số **không thay đổi giữa các cột W0–W3** của từng cohort. Đây là returning retention: **có hoạt động ở chính tuần \(k\)**, **không bắt buộc** đã hoạt động liên tiếp ở mọi tuần trước.

### 7.2. Tính tay theo cohort signup 05/01

- **W0, 05/01–trước 12/01:** u01, u02, u03, u04 → **4/4 = 100%**.
- **W1, 12/01–trước 19/01:** u01 (13/01), u02 (14/01) → **2/4 = 50%**.
- **W2, 19/01–trước 26/01:** u01 (20/01), u03 (21/01) → **2/4 = 50%**.
- **W3, 26/01–trước 02/02:** u04 (26/01) → **1/4 = 25%**.

**u03 không có W1 nhưng xuất hiện lại W2.** Đây là một trường hợp **resurrection / returning after gap**: user vẫn nằm trong **returning retention W2**, không nằm trong **continuous retention tới W2**.

### 7.3. Ma trận retention của cả ba cohort

| Signup cohort | Số user \(N_0\) | W0: 0–6 ngày | W1: 7–13 ngày | W2: 14–20 ngày | W3: 21–27 ngày |
| --- | ---: | ---: | ---: | ---: | ---: |
| **05/01** | **4** | **4/4 = 100%** | **2/4 = 50%** | **2/4 = 50%** | **1/4 = 25%** |
| **12/01** | **4** | **4/4 = 100%** | **2/4 = 50%** | **2/4 = 50%** | **1/4 = 25%** |
| **19/01** | **4** | **4/4 = 100%** | **2/4 = 50%** | **3/4 = 75%** | **1/4 = 25%** |
| **Gộp cả ba** | **12** | **12/12 = 100%** | **6/12 = 50%** | **7/12 = 58,33%** | **3/12 = 25%** |

**Vì sao W2 gộp 58,33% cao hơn W1 50%?** Vì returning retention cho phép **người vắng W1 quay lại W2**. Điều này **không có nghĩa** những người đã rời sản phẩm được tái sinh về mặt tài khoản; đó là định nghĩa có hoạt động theo kỳ, không phải một đường xác suất sống sót bắt buộc giảm.

**Vì sao W0 =100% ở đây?** Bộ số giả định được thiết kế sao cho cả 12 user có ít nhất một `qualified_session` trong bảy ngày đầu. Đây **không phải quy tắc hiển nhiên** của signup cohort. Trong dữ liệu thật, một tài khoản có thể đăng ký rồi không có session đủ điều kiện; W0 activity có thể dưới 100%. Một số dashboard cố định W0=100% vì định nghĩa đó là **base cohort**, không phải tỷ lệ hoạt động; phải ghi rõ convention.

### 7.4. Ma trận đếm đi cùng ma trận tỷ lệ

Khi vẽ heatmap theo cohort:
- Ô nên giữ **số người thực / số người cohort**, không chỉ màu.
- Không dùng cùng độ đậm màu cho **1/2=50%** và **5.000/10.000=50%** mà bỏ số n khi cần so độ tin cậy.
- Những cohort **chưa đủ tuổi W3** phải để **N/A / chưa trưởng thành**, không tô 0%.
- Số người trong **mẫu số** có thể thay đổi giữa các tuần nếu có cách xử lý kiểm duyệt khác. Nếu dùng denominator động, phải đổi nhãn estimand và giải thích, không gọi cùng một retention rate như bảng cố định.

## 8. Returning, continuous, cumulative và unbounded retention khác nhau

Từ cùng bảng `qualified_session`, có thể định nghĩa ít nhất bốn kiểu tỷ lệ. Nếu hai nhóm dùng kiểu khác nhau mà cùng gọi “retention W2”, so sánh của họ không hợp lệ.

### 8.1. Returning retention (có hoạt động đúng W2)

\[
R^{return}_{c,2}
=
\frac{\#\{i\in C_c:\ R_{i,2}=1\}}{|C_c|}.
\]

Trong tổng 12 người:

\[
R^{return}_{\mathrm{all},2}
=\frac{7}{12}
=\boxed{58{,}33\%}.
\]

u03, u07 và u11 được tính W2 vì có session ở W2, dù họ không xuất hiện W1.

### 8.2. Continuous retention (hoạt động ở W1 **và** W2)

Định nghĩa minh họa cần có session ở **mọi tuần W1, W2** sau signup:

\[
R^{continuous}_{c,2}
=
\frac{\#\{i\in C_c:\ R_{i,1}=1,\ R_{i,2}=1\}}{|C_c|}.
\]

Từ bảng:
- Cohort 05/01: u01 → **1/4**.
- Cohort 12/01: u05 → **1/4**.
- Cohort 19/01: u09, u10 → **2/4**.
- Tổng **4/12 = 33,33%**.

**Returning W2 = 7/12** và **continuous through W2 = 4/12** đều đúng trong ví dụ; chúng đo **hai loại duy trì hành vi** khác nhau. Continuous retention theo cách này chỉ cần W1 và W2 (không yêu cầu W0 vì cohort thành lập bằng signup), còn nếu product định nghĩa khác thì phải ghi riêng.

### 8.3. Cumulative activation (đã đạt milestone trước mốc)

Nếu lấy accepted request làm milestone, `9/12=75%` trong bốn tuần là **tỷ lệ tích lũy đã từng đạt mốc trong 28 ngày**, không phải returning retention. Cumulative activation của cùng cohort khi mở rộng horizon sẽ **không giảm** trong dữ liệu không bị sửa lịch sử, vì người đã đạt milestone vẫn được tính.

### 8.4. Unbounded / on-or-after retention

Một số hệ thống gọi “retained at W2” nếu user có hoạt động **bất cứ lúc nào từ đầu W2 trở đi**, không chỉ trong W2. Đây là `on-or-after W2`, khác cả returning W2 và continuous retention. Nếu chỉ quan sát tới một ngày chốt cố định, hai cohort ở tuổi khác nhau có **thời gian để quay lại sau W2 khác nhau**, gây lệch. Cần cùng horizon và maturity hoặc một phương pháp kiểm duyệt phù hợp.

### 8.5. Cách ghi KPI để người khác không đoán

Thay vì “W2 retention = 58,3%”, hãy ghi:

> “Trong signup cohort đã đủ 21 ngày theo dõi, **7/12 user (58,33%)** có ít nhất một `qualified_session` trong **ngày tuổi 14–20 sau signup**; được phép không hoạt động ở ngày tuổi 7–13.”

Nếu báo continuous:

> “Trong cùng cohort, **4/12 user (33,33%)** có ít nhất một phiên hợp lệ ở **cả W1 lẫn W2**.”

## 9. Cohort theo hành vi đầu tiên: nhóm nào bắt đầu từ `first_accepted_request_at`?

Bây giờ thay mốc: **đúng user** nhưng chỉ user đã tạo **yêu cầu thuê hợp lệ đầu tiên** được vào behavioral cohort. Trong bảng phần 5, có **9 user** đạt milestone, còn **u03, u07, u10** không gia nhập behavioral cohort.

Quy tắc:
- **Một user — một `first_accepted_request_at`** từ server, chọn lần sớm nhất trong lịch sử đã được xác minh.
- **Behavior cohort** là tuần lịch bắt đầu Thứ Hai chứa timestamp yêu cầu đầu tiên.
- **Behavior age W0/W1** là các cửa sổ 7 ngày tính **từ yêu cầu đầu tiên của từng user**.
- Outcome sau milestone ở ví dụ là **có qualified session trong W1 sau first request**, không đồng nhất với repeat request.

### 9.1. Nhóm theo tuần có first request

| First-request cohort | User có first request trong tuần | N |
| --- | --- | ---: |
| **05/01** | u01 | **1** |
| **12/01** | u02, u05 | **2** |
| **19/01** | u06, u09, u12 | **3** |
| **26/01** | u04 | **1** |
| **02/02** | u08, u11 | **2** |
| **Tổng** | **9 user** | **9** |

Cùng user có thể thuộc **signup cohort tuần 05/01** nhưng **first-request cohort tuần 26/01** (u04). Đó là điều bình thường vì hai cohort dùng hai mốc độc lập.

### 9.2. Returning session trong W1 sau first request

Với mỗi người đã đạt mốc, xét `[first_request_at+7d, first_request_at+14d)`.

| User có first request | Ngày first request | Qualified session có trong W1 sau request? | Lý do |
| --- | --- | --- | --- |
| **u01** | 07/01 | **Có** | Session 20/01 nằm 13 ngày sau first request |
| u02 | 13/01 | Không | Session 14/01 mới 1 ngày sau; không có W1 |
| u04 | 26/01 | Không | Session 26/01 ở W0; không có W1 |
| **u05** | 14/01 | **Có** | Session 27/01 nằm 13 ngày sau first request |
| u06 | 20/01 | Không | Session 21/01 ở W0 |
| u08 | 03/02 | Không | Session 02/02 diễn ra **trước** first request |
| **u09** | 22/01 | **Có** | Session 03/02 nằm 12 ngày sau first request |
| u11 | 02/02 | Không | Session 05/02 ở W0 |
| u12 | 20/01 | Không | Session 09/02 ở W2 kể từ first request |

Có **3/9 user** có một qualified session ở **W1 sau first accepted request**:

\[
R_{\mathrm{post\ request},W1}
=\frac{3}{9}
=\boxed{33{,}33\%}.
\]

Theo từng behavior cohort, các tỷ lệ W1 là:
- 05/01: **1/1** (u01).
- 12/01: **1/2** (u05).
- 19/01: **1/3** (u09).
- 26/01: **0/1**.
- 02/02: **0/2**.

**Không so trực tiếp 3/9=33,33% với signup W1 returning retention 6/12=50% rồi kết luận milestone “làm retention giảm”.** Hai tỷ lệ khác **mốc bắt đầu, quần thể, độ tuổi sản phẩm, lịch tác động và điều kiện chọn vào mẫu số**. Chúng trả lời hai câu hỏi khác nhau, không phải hai nhánh ngẫu nhiên của một experiment.

### 9.3. Vì sao outcome không nhất thiết là repeat request?

Sau khi tạo yêu cầu thuê đầu tiên, người dùng có thể quay lại **xem kết quả, nhắn tin, lưu tìm kiếm** thay vì tạo yêu cầu thứ hai. Nếu mục tiêu nghiệp vụ là **giữ sự tham gia sau bước quan trọng**, qualified session có thể hợp lý. Nếu mục tiêu là **repeat transaction**, phải định nghĩa outcome là accepted request thứ hai hợp lệ trong cửa sổ tương ứng; không lấy session làm proxy rồi viết “tái giao dịch”.

## 10. First event và recurrent episodes: tránh đếm sai thành viên cohort

### 10.1. First-ever không phải minimum trong dữ liệu thiếu lịch sử

Khi tính first meaningful behavior:

\[
t_{0,i}^{behavior}=\min\{t_e: e\text{ là accepted request hợp lệ của user }i\}.
\]

Điều này chỉ là **first-ever** nếu nguồn có lịch sử đủ xa và identity được giữ ổn định. Nếu log bắt đầu ngày 01/01 nhưng user đã có request tháng 12 trước, `MIN(event_at)` trong log là **first observed since 01/01**, không phải first-ever.

Biện pháp:
- Dùng **nguồn nghiệp vụ canonical** có lịch sử đầy đủ hoặc cờ first-ever từ hệ thống đáng tin.
- Nếu chỉ có log trong cửa sổ, ghi **lookback window** và giới hạn.
- Nếu làm “first within 90 days”, cần định nghĩa có phải **90-day washout/re-activation episode** không.
- Không gọi người dùng lâu năm là “mới kích hoạt” khi họ chỉ mới có event trên hệ thống tracking mới.

### 10.2. Retry và nhiều hành vi hợp lệ

| Tình huống | Có thêm người vào cohort lần nữa? | Cách xử lý |
| --- | --- | --- |
| Một request được gửi lại ba event `request_created` do retry | Không | Dedup theo business `request_id`/source-of-truth |
| User có ba accepted requests **khác request_id** | Không trong **first-request cohort** | Lấy request đầu tiên; request khác là outcome lặp |
| User có hai account được xác minh thuộc một người | Tùy unit contract | Identity stitching theo chính sách; không tự gộp bằng phỏng đoán |
| Một account có nhiều user được phân quyền | Có nhiều user nếu grain=user | Không đổi sang account-level bất chợt |
| User churn rồi quay lại sau 90 ngày | Chỉ thêm episode nếu contract cho phép | `episode_id`, washout, denominator và inference theo cụm |
| Request bị từ chối nhưng client bắn success event | Không | Chỉ server accepted mới là milestone |
| Request accepted rồi sau đó canceled | Tùy contract milestone | Có thể vẫn là “ever accepted” hoặc phải yêu cầu completed; version rõ |

### 10.3. Cohort theo hành vi có thể định nghĩa lại dân số mục tiêu

Một milestone khó đạt (ví dụ hợp đồng thuê hoàn tất) sẽ chọn nhóm người khác với milestone dễ đạt (ví dụ mở trang chi tiết). Khi so retention của hai milestone, khác biệt có thể do:
- Mức nhu cầu của người dùng.
- Thời gian để đạt mốc.
- Các bước lọc/chọn tự nhiên trước mốc.
- Tính chất giá trị của mốc.
- Khả năng được quan sát trong dữ liệu.

Không dùng sự khác nhau trong retention của hai nhóm đã chọn để khẳng định milestone này **gây ra** sự giữ chân tốt hơn milestone kia.

## 11. Right censoring và ma trận cohort hình tam giác

Tại thời điểm báo cáo, cohort gần đây có **ít thời gian quan sát** hơn cohort cũ. Nếu không làm rõ, một heatmap có thể tô 0% cho những ô mà thực ra **chưa có cơ hội xảy ra**.

### 11.1. Một ví dụ chốt quá sớm

Giả sử có cohort mới đăng ký **ngày 16/02/2026** và dữ liệu chốt **20/02/2026 00:00 UTC**:

- Mỗi user mới có chưa tới **7 ngày** theo dõi.
- **W0 chưa hoàn tất**, vì W0 cần `[16/02,23/02)`.
- **W1 chưa bắt đầu**; W1 cần `[23/02,02/03)`.
- **W2/W3 càng chưa có**.

Không hiển thị W1=0% hoặc activation 7d=0% cho cohort này. Hãy hiển thị **N/A, not mature, insufficient follow-up** hoặc dùng một phương pháp survival được thiết kế cho **right-censoring**.

### 11.2. Quy tắc trưởng thành minh bạch

Một ô retention ở tuổi tuần \(k\) được coi là **đủ quan sát** khi:

\[
t_{0,i}+7(k+1)\text{ ngày}+\mathrm{ingestion\ grace}
\le \mathrm{as\_of}.
\]

Nếu cohort chứa người đăng ký ở **nhiều thời điểm khác nhau trong cùng tuần lịch**, điều kiện trưởng thành có thể khác từng người. Đối với heatmap dùng **mẫu số cố định**, một lựa chọn bảo thủ là **đợi mọi user trong cohort đủ cửa sổ** trước khi mở ô Wk. Nếu chỉ dùng các user đã trưởng thành trong một cohort chưa đầy đủ, phải ghi **mẫu số thực tế của từng ô** và cảnh báo selection theo thời điểm trong tuần.

### 11.3. Retention với denominator động phải có tên riêng

Nếu tại as-of có 100 user đăng ký nhưng chỉ 60 người đủ W2, tính `retained_W2/60` cho nhóm trưởng thành có thể là một **ước lượng retention conditional on observed maturity**, không phải tỷ lệ của cả cohort 100 người. Nếu 60 người đầu tuần khác 40 người cuối tuần về hành vi, phép tính còn có thể thiên lệch.

Trong một số phân tích time-to-event, có thể dùng **Kaplan–Meier, cumulative incidence hoặc hazard** khi bài toán và giả định censoring phù hợp. Nhưng **returning activity trong từng tuần** không tự là một bài toán survival đơn sự kiện hấp thụ: user có thể tạm ngưng rồi quay lại. Không ép dữ liệu có resurrection vào mô hình “đã churn vĩnh viễn” nếu khái niệm churn chưa được định nghĩa rõ.

## 12. Immortal-time bias, survivor bias và look-ahead khi chọn behavioral cohort

Một lỗi thường gặp: chia người tại signup thành **“những người cuối cùng có accepted request”** và **“những người chưa bao giờ có request”**, rồi so retention W1 theo hai nhóm và tuyên bố **gửi request khiến họ giữ chân tốt hơn**.

### 12.1. Vì sao có vấn đề?

Trong nhóm “cuối cùng có request”, để đạt mốc vào ngày thứ 21 người dùng phải còn tồn tại/được quan sát và có cơ hội hoạt động tới lúc đó. Khoảng **từ signup tới first request** có thể trở thành **immortal time** nếu sai cách gán trạng thái “đã kích hoạt” cho cả quãng thời gian trước khi thực sự kích hoạt.

Ngoài ra, nhóm được xác định bằng **hành vi xảy ra sau signup** có thể khác biệt từ đầu về nhu cầu, ý định, mức tương tác và kênh tuyển. Nếu chọn theo một sự kiện tương lai rồi phân tích outcome ở quá khứ, đã có **look-ahead bias**; nếu so dưới chính sách A/B, còn có thể gây **post-treatment selection**.

### 12.2. Ví dụ trong bộ số 12 user

- u04 đăng ký 05/01, chỉ có first accepted request vào **26/01** (W3).
- Nếu tại signup gắn u04 vào nhóm “activated” chỉ vì biết tương lai ngày 26/01, nhóm W1 “activated” đang bao gồm người **chưa kích hoạt ở W1**.
- Nếu chỉ so “người từng request” với “người chưa từng request” theo activity W1, chúng ta đang **chọn người bằng outcome tương lai** và bỏ qua khác biệt tự chọn.

Báo đúng:
- **Signup-cohort activation:** Trong 4 user của tuần 05/01, **1 người** đạt request đầu tiên trong bảy ngày.
- **Behavior-cohort post-request retention:** Trong tất cả người có first request, **3/9** có qualified session ở W1 **sau mốc hành vi**.
- **Không suy ra causal effect** của first request lên retention từ sự khác nhau giữa hai số này.

### 12.3. Cách cải thiện nhận diện nếu mục tiêu là nhân quả

Tùy câu hỏi và khả năng thiết kế:
- **Randomize một can thiệp trước hành vi**, như hỗ trợ onboarding, rồi đo downstream retention trên **toàn cohort được randomize**.
- Nếu muốn mô tả tác động theo trạng thái thời gian, dùng **time-varying covariate** đúng thứ tự thời gian, không tính một người là “đã request” trước khi request xảy ra.
- Trong nghiên cứu quan sát, có thể cân nhắc **landmark analysis, target trial emulation, inverse probability weighting** hoặc mô hình time-dependent với giả định được kiểm tra; các phương pháp này không tự loại hết confounding.
- Nếu chỉ cần mô tả, báo **hai cohort và hai estimand** riêng, không ép thành một phép so nhân quả.

**Quy tắc an toàn:** Cohort theo hành vi rất hữu ích để hiểu **vòng đời sau milestone**, nhưng bản thân việc một người đạt milestone không phải bằng chứng milestone **gây ra** khả năng giữ chân.


## 13. Kiểm tra chất lượng dữ liệu trước khi dựng cohort

Cohort analysis là một dạng phân tích **nhạy cảm với timestamp, ID và thiếu dữ liệu**. Một dashboard có phần trăm trông hợp lý vẫn có thể sai hệ thống nếu signup source thay đổi, sự kiện thành công bị gửi trùng hoặc một nhóm chưa đủ thời gian được coi như không hoạt động.

| Kiểm tra | Dấu hiệu cần xác minh | Sai lệch có thể xảy ra |
| --- | --- | --- |
| **User identity** | `user_id` duy nhất, anonymous→authenticated mapping nhất quán | Một người bị tách hai cohort; retention thấp giả |
| **Signup contract** | Một `signup_at` canonical, không dùng mỗi install/pageview | Cohort size và mốc `t0` sai |
| **First request canonical** | Server accepted, request_id hợp lệ, không chỉ click Submit | Milestone bị thổi phồng bởi attempt/failed requests |
| **Business-key duplicate** | Nhiều event_id cùng request_id do retry | Số request tăng giả, first timestamp có thể méo |
| **History coverage** | Có lịch sử trước kỳ phân tích cho “first-ever” | Người cũ bị coi là first-time |
| **Event time vs ingest time** | Timestamp nghiệp vụ khác thời điểm nhận log | Hoạt động rơi vào tuần tuổi khác |
| **Timezone** | UTC/local và tuần bắt đầu ngày nào | Cohort/age boundaries sai |
| **At-risk / maturity** | `as_of` đủ end window + grace | Cohort mới bị gán 0% sai |
| **Late arrivals** | Theo app/region/network, có backfill | Những tuần gần đây trông kém giả |
| **Bot/test exclusions** | Áp dụng cùng quy tắc qua các cohort | Cohort mới có nhiều tài khoản tự động |
| **Meaningful outcome** | Session có tìm kiếm thật? Có đổi version? | Không so được retention giữa tuần |
| **JOIN fanout** | Một session join nhiều request/plan records | Số user được nhân trong bảng trung gian |
| **Segment snapshot** | Plan/khu vực/nguồn signup lấy tại `t0` | Phân loại bằng biến hậu hành vi |
| **Access/permissions** | User thực sự có thể dùng tính năng ở thời điểm đo | Tỷ lệ hành vi thấp do chưa có quyền |
| **Source coverage** | Web/iOS/Android có tracking và parity | Một cohort thiết bị bị thiếu hoạt động |
| **Experiment assignment** | Không trộn nhánh hoặc lặp user giữa arm | ITT và cohort comparison không hợp lệ |
| **Schema/version drift** | Event đổi tên/trigger, backfill đúng kỳ | Cohort lịch trước và sau đo khác định nghĩa |

### 13.1. Một event “ngoài cohort” cần phân loại, không tùy tiện xóa

Nếu một `qualified_session` xảy ra **trước `signup_at`**:
- Có thể user truy cập trước khi đăng ký, là hành vi hợp lệ nhưng **không thuộc post-signup retention**.
- Có thể signup time sai, ID merge sai hoặc event_time clock skew.
- Cần xác định nó có thuộc **pre-signup activity** hay là **lỗi nguồn**.

Không đổi `signup_at` sang event time đầu tiên chỉ để triệt tiêu số âm, trừ khi câu hỏi được đổi công khai thành **first-seen cohort**.

### 13.2. Đếm unique ở grain của quyết định

Một query `COUNT(*)` sau khi JOIN session với request có thể đếm **nhiều hàng** của một user. Đối với retention, phải tạo cờ một user có **≥1 activity trong tuổi tuần k**, rồi cộng cờ. Một user có 5 phiên W1 chỉ được tính 1 retained user W1.

Đối với repeat accepted requests, cần một business request ID duy nhất. Một người có 3 request hợp lệ vẫn là **một thành viên** trong first-request user cohort, nhưng có thể có **2 repeat requests** nếu metric yêu cầu đếm hành động.

## 14. SQL PostgreSQL: từ signup đến ma trận tuổi tuần

Mã dưới dùng **PostgreSQL**, tất cả dữ liệu ví dụ khai báo bằng `VALUES` và ngày UTC. Để code ngắn, mỗi thời điểm trong fixture là **00:00 UTC của ngày được ghi**; điều này tương đương logic tính tuần tuổi của ví dụ ngày. Trong dữ liệu thật có giờ/phút/giây khác nhau, hãy dùng `timestamptz` và so chính xác các khoảng `[t0+7k d,t0+7(k+1)d)`, không làm tròn thành ngày một cách không chủ đích.

### 14.1. Cohort signup, returning retention và activation 7d

~~~sql
-- PostgreSQL: dữ liệu giả định, mỗi user signup đúng một lần.
WITH
users(user_id, signup_date) AS (
    VALUES
    ('u01', DATE '2026-01-05'),
    ('u02', DATE '2026-01-05'),
    ('u03', DATE '2026-01-05'),
    ('u04', DATE '2026-01-05'),
    ('u05', DATE '2026-01-12'),
    ('u06', DATE '2026-01-12'),
    ('u07', DATE '2026-01-12'),
    ('u08', DATE '2026-01-12'),
    ('u09', DATE '2026-01-19'),
    ('u10', DATE '2026-01-19'),
    ('u11', DATE '2026-01-19'),
    ('u12', DATE '2026-01-19')
),
qualified_sessions(user_id, session_date) AS (
    VALUES
    ('u01', DATE '2026-01-06'),
    ('u01', DATE '2026-01-13'),
    ('u01', DATE '2026-01-20'),
    ('u02', DATE '2026-01-07'),
    ('u02', DATE '2026-01-14'),
    ('u03', DATE '2026-01-08'),
    ('u03', DATE '2026-01-21'),
    ('u04', DATE '2026-01-09'),
    ('u04', DATE '2026-01-26'),
    ('u05', DATE '2026-01-13'),
    ('u05', DATE '2026-01-20'),
    ('u05', DATE '2026-01-27'),
    ('u06', DATE '2026-01-14'),
    ('u06', DATE '2026-01-21'),
    ('u07', DATE '2026-01-15'),
    ('u07', DATE '2026-01-29'),
    ('u08', DATE '2026-01-16'),
    ('u08', DATE '2026-02-02'),
    ('u09', DATE '2026-01-20'),
    ('u09', DATE '2026-01-27'),
    ('u09', DATE '2026-02-03'),
    ('u10', DATE '2026-01-21'),
    ('u10', DATE '2026-01-28'),
    ('u10', DATE '2026-02-04'),
    ('u11', DATE '2026-01-22'),
    ('u11', DATE '2026-02-05'),
    ('u12', DATE '2026-01-23'),
    ('u12', DATE '2026-02-09')
),
accepted_first_requests(user_id, first_request_date) AS (
    VALUES
    ('u01', DATE '2026-01-07'),
    ('u02', DATE '2026-01-13'),
    ('u04', DATE '2026-01-26'),
    ('u05', DATE '2026-01-14'),
    ('u06', DATE '2026-01-20'),
    ('u08', DATE '2026-02-03'),
    ('u09', DATE '2026-01-22'),
    ('u11', DATE '2026-02-02'),
    ('u12', DATE '2026-01-20')
),
mature_signup_cohort AS (
    SELECT
        u.user_id,
        u.signup_date,
        date_trunc('week', u.signup_date::timestamp)::date
          AS cohort_week
    FROM users u
    WHERE u.signup_date + 28 <= DATE '2026-02-20'
),
user_flags AS (
    SELECT
        c.user_id,
        c.cohort_week,
        EXISTS (
            SELECT 1 FROM qualified_sessions s
            WHERE s.user_id = c.user_id
              AND s.session_date >= c.signup_date
              AND s.session_date < c.signup_date + 7
        ) AS w0,
        EXISTS (
            SELECT 1 FROM qualified_sessions s
            WHERE s.user_id = c.user_id
              AND s.session_date >= c.signup_date + 7
              AND s.session_date < c.signup_date + 14
        ) AS w1,
        EXISTS (
            SELECT 1 FROM qualified_sessions s
            WHERE s.user_id = c.user_id
              AND s.session_date >= c.signup_date + 14
              AND s.session_date < c.signup_date + 21
        ) AS w2,
        EXISTS (
            SELECT 1 FROM qualified_sessions s
            WHERE s.user_id = c.user_id
              AND s.session_date >= c.signup_date + 21
              AND s.session_date < c.signup_date + 28
        ) AS w3,
        EXISTS (
            SELECT 1 FROM accepted_first_requests r
            WHERE r.user_id = c.user_id
              AND r.first_request_date >= c.signup_date
              AND r.first_request_date < c.signup_date + 7
        ) AS activated_7d
    FROM mature_signup_cohort c
)
SELECT
    cohort_week,
    COUNT(*) AS signup_users,
    SUM(w0::int) AS active_w0,
    SUM(w1::int) AS active_w1,
    SUM(w2::int) AS active_w2,
    SUM(w3::int) AS active_w3,
    SUM(activated_7d::int) AS activated_7d_users,
    SUM((w1 AND w2)::int) AS continuous_through_w2,
    ROUND(AVG(w2::int::numeric), 4) AS returning_w2_rate
FROM user_flags
GROUP BY cohort_week
ORDER BY cohort_week;
~~~

**Kết quả dự kiến:**

| cohort_week | signup_users | active_w0 | active_w1 | active_w2 | active_w3 | activated_7d_users | continuous_through_w2 | returning_w2_rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-01-05 | **4** | 4 | 2 | 2 | 1 | **1** | **1** | 0,5000 |
| 2026-01-12 | **4** | 4 | 2 | 2 | 1 | **1** | **1** | 0,5000 |
| 2026-01-19 | **4** | 4 | 2 | 3 | 1 | **2** | **2** | 0,7500 |

### 14.2. Vì sao dùng `EXISTS` thay cho JOIN nhiều session?

`EXISTS` tạo **một cờ 0/1 mỗi user cho mỗi tuổi tuần**, không nhân dòng khi một user có nhiều session. Nếu JOIN user với events và aggregate trực tiếp `COUNT(*)`, một người có 10 phiên có thể bị đếm thành 10 retained users.

**Không đồng nhất kết quả trong khung code với bảng dữ liệu thật.** Ở production, nguồn `accepted_first_requests` cần được xây từ canonical requests với lịch sử đủ để xác định first-ever, hoặc định nghĩa first observed. Cần dữ liệu timestamp có giờ và nguồn quyền/tracking phù hợp.

### 14.3. SQL cohort hành vi theo first request

Với bảng `canonical_first_request` đã có **một dòng/user và first-ever accepted timestamp**, mẫu query khung sau đo returning activity W1 **sau hành vi mốc**. Các tên quan hệ là **minh họa**, không truy cập hệ thống thật:

~~~sql
-- Template: thay bằng nguồn first-ever đã xác minh và
-- qualified_sessions có timestamp UTC.
WITH behavior_cohort AS (
    SELECT
        r.user_id,
        r.first_accepted_request_at AS behavior_t0,
        date_trunc(
          'week', r.first_accepted_request_at AT TIME ZONE 'UTC'
        )::date AS behavior_cohort_week
    FROM canonical_first_request r
    WHERE r.first_accepted_request_at + INTERVAL '14 days'
          <= TIMESTAMPTZ '2026-02-20 00:00:00+00'
),
per_user AS (
    SELECT
        c.user_id,
        c.behavior_cohort_week,
        EXISTS (
            SELECT 1
            FROM qualified_sessions s
            WHERE s.user_id = c.user_id
              AND s.session_at >= c.behavior_t0 + INTERVAL '7 days'
              AND s.session_at < c.behavior_t0 + INTERVAL '14 days'
        ) AS returned_week1
    FROM behavior_cohort c
)
SELECT
    behavior_cohort_week,
    COUNT(*) AS first_request_users,
    SUM(returned_week1::int) AS returned_w1_users,
    AVG(returned_week1::int::numeric) AS returned_w1_rate
FROM per_user
GROUP BY behavior_cohort_week
ORDER BY behavior_cohort_week;
~~~

Kết quả kỳ vọng trên bộ số đã nêu ở phần 9 là **9 first-request users**, trong đó **3 returned in W1 after request**. Bảng production phải đảm bảo source-of-truth, lịch sử first-ever, identity, timestamp và window maturity đủ mạnh trước khi dùng template này.

## 15. Python pandas: tái tạo activation, ma trận retention và behavioral cohort

Mã sau **tự chứa** cùng 12 user, 28 session dates và 9 first accepted requests. Không gọi API, file hoặc database. Cần Python 3 và pandas.

~~~python
import pandas as pd


# Một signup/user: ba tuần cohort, mỗi tuần 4 người.
users = pd.DataFrame({
    "user_id": [f"u{i:02d}" for i in range(1, 13)],
    "signup_at": (
        ["2026-01-05"] * 4
        + ["2026-01-12"] * 4
        + ["2026-01-19"] * 4
    ),
})
users["signup_at"] = pd.to_datetime(users["signup_at"], utc=True)
assert users["user_id"].is_unique

# Những ngày có qualified_session từ nguồn server trong ví dụ.
session_days = {
    "u01": ["2026-01-06", "2026-01-13", "2026-01-20"],
    "u02": ["2026-01-07", "2026-01-14"],
    "u03": ["2026-01-08", "2026-01-21"],
    "u04": ["2026-01-09", "2026-01-26"],
    "u05": ["2026-01-13", "2026-01-20", "2026-01-27"],
    "u06": ["2026-01-14", "2026-01-21"],
    "u07": ["2026-01-15", "2026-01-29"],
    "u08": ["2026-01-16", "2026-02-02"],
    "u09": ["2026-01-20", "2026-01-27", "2026-02-03"],
    "u10": ["2026-01-21", "2026-01-28", "2026-02-04"],
    "u11": ["2026-01-22", "2026-02-05"],
    "u12": ["2026-01-23", "2026-02-09"],
}
sessions = pd.DataFrame(
    [(uid, day) for uid, days in session_days.items()
                for day in days],
    columns=["user_id", "session_at"]
)
sessions["session_at"] = pd.to_datetime(
    sessions["session_at"], utc=True
)
assert len(sessions) == 28

# First-ever accepted request theo giả định đầy đủ lịch sử.
request_days = {
    "u01": "2026-01-07",
    "u02": "2026-01-13",
    "u04": "2026-01-26",
    "u05": "2026-01-14",
    "u06": "2026-01-20",
    "u08": "2026-02-03",
    "u09": "2026-01-22",
    "u11": "2026-02-02",
    "u12": "2026-01-20",
}
first = pd.DataFrame(
    list(request_days.items()),
    columns=["user_id", "first_request_at"]
)
first["first_request_at"] = pd.to_datetime(
    first["first_request_at"], utc=True
)
assert first["user_id"].is_unique
assert len(first) == 9

as_of = pd.Timestamp("2026-02-20T00:00:00Z")
week = pd.Timedelta(days=7)

# 1) Signup cohort với đầy đủ 4 tuần trưởng thành.
cohort = users.loc[
    users["signup_at"] + 4 * week <= as_of
].copy()
cohort["cohort_week"] = cohort["signup_at"].dt.strftime(
    "%Y-%m-%d"
)

# 2) User-level flags theo cửa sổ 7 ngày kể từ signup.
session_age = sessions.merge(
    cohort[["user_id", "signup_at"]],
    on="user_id", how="inner", validate="many_to_one"
)
session_age["age_week"] = (
    (session_age["session_at"] - session_age["signup_at"])
    .dt.days // 7
)
session_age = session_age.loc[
    session_age["age_week"].between(0, 3)
].copy()

weekly = (
    session_age.drop_duplicates(["user_id", "age_week"])
    .assign(active=1)
    .pivot(index="user_id", columns="age_week", values="active")
    .reindex(index=cohort["user_id"], columns=range(4), fill_value=0)
    .fillna(0)
    .astype(int)
)
weekly.columns = ["w0", "w1", "w2", "w3"]
cohort = cohort.set_index("user_id")
for col in ["w0", "w1", "w2", "w3"]:
    cohort[col] = weekly[col]

cohort["continuous_w2"] = (
    (cohort["w1"] == 1) & (cohort["w2"] == 1)
).astype(int)

# 3) Activation trong 7d và 28d sau signup.
cohort = cohort.join(
    first.set_index("user_id")["first_request_at"],
    how="left"
)
cohort["activated_7d"] = (
    (cohort["first_request_at"] >= cohort["signup_at"])
    & (cohort["first_request_at"] < cohort["signup_at"] + week)
).astype(int)
cohort["activated_28d"] = (
    (cohort["first_request_at"] >= cohort["signup_at"])
    & (cohort["first_request_at"] < cohort["signup_at"] + 4 * week)
).astype(int)

signup_summary = cohort.groupby("cohort_week").agg(
    n=("w0", "size"),
    w0=("w0", "sum"),
    w1=("w1", "sum"),
    w2=("w2", "sum"),
    w3=("w3", "sum"),
    activated_7d=("activated_7d", "sum"),
    activated_28d=("activated_28d", "sum"),
    continuous_w2=("continuous_w2", "sum"),
)
for col in ["w0", "w1", "w2", "w3"]:
    signup_summary[f"rate_{col}"] = (
        signup_summary[col] / signup_summary["n"]
    )
print("Signup cohort matrix:")
print(signup_summary.to_string())

# Các đích kiểm chứng tính tay.
assert signup_summary["n"].tolist() == [4, 4, 4]
assert signup_summary["w1"].tolist() == [2, 2, 2]
assert signup_summary["w2"].tolist() == [2, 2, 3]
assert signup_summary["w3"].tolist() == [1, 1, 1]
assert signup_summary["activated_7d"].tolist() == [1, 1, 2]
assert signup_summary["continuous_w2"].tolist() == [1, 1, 2]
assert cohort["activated_7d"].sum() == 4
assert cohort["activated_28d"].sum() == 9
assert cohort["w2"].sum() == 7

# 4) Behavioral cohort: first accepted request là t0.
behavior = first.loc[
    first["first_request_at"] + 2 * week <= as_of
].copy()
behavior["behavior_cohort"] = (
    behavior["first_request_at"].dt.floor("D")
    - pd.to_timedelta(
        behavior["first_request_at"].dt.weekday,
        unit="D",
    )
).dt.strftime("%Y-%m-%d")

post = sessions.merge(
    behavior[["user_id", "first_request_at"]],
    on="user_id", how="inner", validate="many_to_one"
)
post_age = post["session_at"] - post["first_request_at"]
returned_ids = set(post.loc[
    (post_age >= week) & (post_age < 2 * week), "user_id"
])
behavior["returned_week1"] = (
    behavior["user_id"].isin(returned_ids).astype(int)
)

behavior_summary = behavior.groupby("behavior_cohort").agg(
    n=("user_id", "size"),
    returned_w1=("returned_week1", "sum")
)
behavior_summary["rate_w1"] = (
    behavior_summary["returned_w1"] / behavior_summary["n"]
)
print("Post-first-request cohort:")
print(behavior_summary.to_string())

assert len(behavior) == 9
assert behavior["returned_week1"].sum() == 3
assert behavior_summary["n"].tolist() == [1, 2, 3, 1, 2]
assert behavior_summary["returned_w1"].tolist() == [1, 1, 1, 0, 0]
~~~

### 15.1. Vì sao mã dùng `drop_duplicates(user_id, age_week)`?

Một user có nhiều phiên trong W1 vẫn chỉ đóng góp **một** vào returning retention W1. Mã giữ mọi event để kiểm tra timestamp, sau đó chuyển thành **cờ theo user × age_week** trước khi gộp cohort.

Mã **không lấy** `first_request_at` làm mốc cho signup retention; nó chỉ dùng first request làm **outcome activation**. Khi chuyển sang behavioral cohort, `t0` mới được đổi công khai sang `first_request_at` và mẫu số chỉ còn 9 user đạt milestone.

### 15.2. Vì sao tránh `week = calendar_week(event) - calendar_week(signup)`?

Do tất cả signup trong fixture rơi vào Thứ Hai 00:00, hai cách tính sẽ tình cờ đồng nhất. Nhưng ở dữ liệu thật, user đăng ký Thứ Tư thì tuần tuổi bắt đầu **Thứ Tư kế tiếp**. Mã Python dùng **thời gian trôi qua kể từ signup** để lấy tuổi tuần, thay vì hiệu giữa hai thứ Hai của lịch.

### 15.3. Hạn chế cần nêu khi đưa vào production

- `first` chỉ là danh sách first-request đã được xác minh; trong hệ thống thật phải kiểm tra **lịch sử đầy đủ và status**.
- Nếu có nhiều request hợp lệ, phải lấy **minimum accepted** nhưng vẫn giữ các request tiếp theo cho repeat outcome.
- Timestamp của cohort có thể không ở 00:00; cần logic chính xác theo giờ.
- Nếu có revoke, region/role hoặc quyền feature, phải định nghĩa eligibility theo mốc.
- Nếu một user có nhiều account/workspace, xác định grain và identity.
- Nếu W3 chưa trưởng thành, code hiện loại **toàn user chưa đủ 28d**; không dùng kết quả để vẽ N/A theo từng ô mà không thay logic.
- `pd.to_timedelta` và `.dt.days` đo ngày trôi qua với đơn vị 24 giờ trong UTC; metric ngày lịch địa phương có thể khác.

## 16. R base: tự tạo ma trận cohort từ 12 user và 28 sessions

Ví dụ R dùng **base R**, không đọc file hay cài package. Nó tính signup returning W1/W2, continuous W2, activation 7d và behavioral W1 sau first request trên cùng dataset.

~~~r
users <- data.frame(
  user_id = sprintf("u%02d", 1:12),
  signup_at = as.POSIXct(
    rep(
      c("2026-01-05", "2026-01-12", "2026-01-19"),
      each = 4
    ), tz = "UTC"
  ),
  stringsAsFactors = FALSE
)
stopifnot(length(unique(users$user_id)) == nrow(users))

session_days <- list(
  u01 = c("2026-01-06", "2026-01-13", "2026-01-20"),
  u02 = c("2026-01-07", "2026-01-14"),
  u03 = c("2026-01-08", "2026-01-21"),
  u04 = c("2026-01-09", "2026-01-26"),
  u05 = c("2026-01-13", "2026-01-20", "2026-01-27"),
  u06 = c("2026-01-14", "2026-01-21"),
  u07 = c("2026-01-15", "2026-01-29"),
  u08 = c("2026-01-16", "2026-02-02"),
  u09 = c("2026-01-20", "2026-01-27", "2026-02-03"),
  u10 = c("2026-01-21", "2026-01-28", "2026-02-04"),
  u11 = c("2026-01-22", "2026-02-05"),
  u12 = c("2026-01-23", "2026-02-09")
)
sessions <- do.call(
  rbind,
  lapply(names(session_days), function(uid) {
    data.frame(
      user_id = uid,
      session_day = session_days[[uid]],
      stringsAsFactors = FALSE
    )
  })
)
sessions$session_at <- as.POSIXct(sessions$session_day, tz="UTC")
stopifnot(nrow(sessions) == 28L)

first_days <- c(
  u01 = "2026-01-07", u02 = "2026-01-13",
  u04 = "2026-01-26", u05 = "2026-01-14",
  u06 = "2026-01-20", u08 = "2026-02-03",
  u09 = "2026-01-22", u11 = "2026-02-02",
  u12 = "2026-01-20"
)
first <- data.frame(
  user_id = names(first_days),
  first_request_at = as.POSIXct(
    unname(first_days), tz="UTC"
  ),
  stringsAsFactors = FALSE
)
stopifnot(nrow(first) == 9L)

week_seconds <- 7 * 24 * 60 * 60
as_of <- as.POSIXct("2026-02-20 00:00:00", tz="UTC")

# 1) Signup cohort đủ bốn tuần.
cohort <- users[
  users$signup_at + 4 * week_seconds <= as_of, ,
  drop=FALSE
]
cohort$cohort_week <- format(
  cohort$signup_at, "%Y-%m-%d", tz="UTC"
)

# 2) Tạo user x age-week flags, không nhân bản theo sessions.
joined <- merge(
  sessions, cohort[, c("user_id", "signup_at")],
  by="user_id", all=FALSE
)
joined$age_week <- floor(as.numeric(
  difftime(
    joined$session_at, joined$signup_at,
    units="days"
  )
) / 7)
joined <- subset(
  joined, age_week >= 0 & age_week <= 3
)

flags <- matrix(
  0L, nrow=nrow(cohort), ncol=4,
  dimnames=list(cohort$user_id, paste0("w", 0:3))
)
for (i in seq_len(nrow(joined))) {
  uid <- joined$user_id[i]
  k <- as.integer(joined$age_week[i]) + 1L
  flags[uid, k] <- 1L
}
cohort <- cbind(cohort, flags)
cohort$continuous_w2 <- as.integer(
  cohort$w1 == 1L & cohort$w2 == 1L
)

# 3) 7-day activation theo signup, user không có request = 0.
first_map <- setNames(
  as.numeric(first$first_request_at), first$user_id
)
request_at <- as.POSIXct(
  first_map[cohort$user_id],
  origin="1970-01-01", tz="UTC"
)
cohort$activated_7d <- as.integer(
  !is.na(request_at)
  & request_at >= cohort$signup_at
  & request_at < cohort$signup_at + week_seconds
)

cohort$n <- 1L
summary <- aggregate(
  cbind(n, w0, w1, w2, w3, continuous_w2, activated_7d)
    ~ cohort_week,
  data=cohort, FUN=sum
)
summary$returning_w2_rate <- summary$w2 / summary$n
print(summary)

stopifnot(
  identical(as.integer(summary$n), c(4L, 4L, 4L)),
  identical(as.integer(summary$w1), c(2L, 2L, 2L)),
  identical(as.integer(summary$w2), c(2L, 2L, 3L)),
  identical(as.integer(summary$w3), c(1L, 1L, 1L)),
  identical(as.integer(summary$activated_7d), c(1L, 1L, 2L)),
  identical(as.integer(summary$continuous_w2), c(1L, 1L, 2L))
)

# 4) Behavioral cohort: tuần lịch first request, tuổi W1 sau mốc.
behavior <- first[
  first$first_request_at + 2 * week_seconds <= as_of, ,
  drop=FALSE
]
behavior$behavior_cohort <- as.character(
  as.Date(behavior$first_request_at, tz="UTC")
  - ((as.POSIXlt(behavior$first_request_at, tz="UTC")$wday + 6) %% 7)
)
post <- merge(sessions, behavior, by="user_id", all=FALSE)
post_age <- as.numeric(difftime(
  post$session_at, post$first_request_at, units="days"
))
returned_ids <- unique(post$user_id[
  post_age >= 7 & post_age < 14
])
behavior$returned_w1 <- as.integer(
  behavior$user_id %in% returned_ids
)
behavior$n <- 1L
behavior_summary <- aggregate(
  cbind(n, returned_w1) ~ behavior_cohort,
  data=behavior, FUN=sum
)
behavior_summary$rate_w1 <- (
  behavior_summary$returned_w1 / behavior_summary$n
)
print(behavior_summary)

stopifnot(
  nrow(behavior) == 9L,
  sum(behavior$returned_w1) == 3L,
  identical(as.integer(behavior_summary$n),
            c(1L, 2L, 3L, 1L, 2L)),
  identical(as.integer(behavior_summary$returned_w1),
            c(1L, 1L, 1L, 0L, 0L))
)
~~~

### 16.1. Điểm phải hiểu khi đọc R

- `flags` có một **hàng/user** và bốn cột tuổi W0–W3. Một user có nhiều session ở một tuần chỉ ghi 1.
- `first_days` chỉ gồm 9 người đã đạt mốc, nhưng signup denominator vẫn là 12.
- `request_at` của 3 người không có first request là `NA`, không tự loại họ khỏi signup cohort; họ có `activated_7d = 0` sau khi đã đủ 7 ngày quan sát.
- Khi đổi sang behavioral cohort, mẫu số là **9** người đủ follow-up từ first request và W1 có **3** người hoạt động.

**Về vận hành:** Đây là ví dụ mã tự chứa để học định nghĩa cohort, chưa được thực thi trong bước tạo bài. Khi dùng dữ liệu thật, cần xác minh phiên bản ngôn ngữ/thư viện, timezone và cấu trúc nguồn. Không sao chép các `stopifnot` của bộ giả định như ngưỡng phải đạt trên production.

## 17. Trình bày cohort dashboard để người đọc hiểu đúng

Một heatmap đẹp nhưng không ghi **anchor** và **mẫu số** có thể khiến PM so nhầm signup W1 với post-request W1. Gợi ý bố cục:

### 17.1. Thẻ KPI tách riêng hai câu hỏi

~~~text
SIGNUP COHORT — RETURNING RETENTION W2
58,33%  (7/12 user)
Anchor: signup_at
Outcome: ≥1 qualified_session trong ngày tuổi 14–20
Denominator: tất cả signup users trưởng thành 21d
As-of: 2026-02-20 00:00 UTC
Note: returning, không yêu cầu active liên tục W1

POST-FIRST-REQUEST COHORT — RETURNING W1
33,33%  (3/9 user)
Anchor: first_accepted_request_at
Outcome: ≥1 qualified_session trong ngày tuổi 7–13 sau request
Denominator: user có first accepted request, trưởng thành 14d
As-of: 2026-02-20 00:00 UTC
Note: nhóm được chọn theo milestone, không là ITT
~~~

### 17.2. Nên hiển thị gì trên heatmap?

| Thành phần | Lý do |
| --- | --- |
| **Tên cohort và anchor** | Không nhầm đăng ký với request đầu tiên |
| **Cột W0/W1/W2 có định nghĩa tuổi** | Không nhầm tuần lịch và thời gian từ mốc |
| **Số user ban đầu N** | Chênh 50% của 4 user và 50% của 4.000 user khác độ chính xác |
| **Số retained / N trong mỗi ô** | Tránh chỉ nhìn màu |
| **Các ô chưa mature ghi N/A** | Không tạo đường giảm giả vì cohort mới |
| **Outcome event rõ** | Session, request, payment, qualified activity là khác nhau |
| **As-of và source version** | Biết số liệu có thể tái lập không |
| **Quy tắc timezone/week boundary** | So giữa thị trường, ngày và phiên bản |
| **Segment pre-anchor** | So theo nguồn/plan/thiết bị tại mốc mà không dùng biến hậu hành vi |
| **Chú thích về returning vs continuous** | Không suy tính đơn điệu khi user có thể quay lại |

Trong ví dụ, có thể đặt **hai heatmap cạnh nhau** nếu người đọc cần so vòng đời trước và sau milestone, nhưng tiêu đề phải tách rõ **đơn vị và mốc bắt đầu**, không ghép hai ma trận thành một đường trơn rồi giải thích như cùng một cohort.

### 17.3. Tránh dùng màu thay toàn bộ thông tin

Một ô xanh đậm với 100% nhưng `N=1` không có độ ổn định như 100% với `N=2.000`. Hiển thị `N`, màu có scale nhất quán, nhãn trực tiếp, và bảng thay thế có thể đọc bằng bàn phím/screen reader khi cần. Không dùng độ đậm màu để ngụ ý mức chắc chắn nếu chart chỉ mã hóa giá trị tỷ lệ.

## 18. Khi cohort thành công theo hành vi nhưng signup retention yếu

Một product manager có thể nhận xét:

> “Người đã tạo request đầu tiên thường quay lại; vậy chỉ cần thúc mọi người gửi request là chắc tăng retention.”

Phát biểu này dễ nhầm **mô tả** với **nhân quả**:
- Những người chủ động tạo request có thể sẵn nhu cầu thuê và thời gian rảnh hơn nhóm chưa tạo.
- Người đạt milestone muộn phải có cơ hội sống sót/được quan sát tới lúc đạt mốc.
- UX hoặc seasonality có thể cùng ảnh hưởng cả việc tạo request lẫn việc quay lại.
- Milestone thành công có thể là **chỉ dấu** nhu cầu cao chứ không phải nguyên nhân giữ chân.
- Việc “thúc tạo request” không hợp lệ có thể tạo **request chất lượng thấp, spam đối tác, ticket hoặc phản hồi tiêu cực**.

### 18.1. Định hướng phân tích sản phẩm có căn cứ

Đặt ba lớp câu hỏi:

| Lớp | Câu hỏi | Phương pháp |
| --- | --- | --- |
| **Mô tả** | Signup cohort nào có W1/W2 retention thấp? | Cohort matrix, segment tại signup |
| **Chẩn đoán** | Ai chậm đạt first request, rơi ở bước nào? | Time-to-first-request, funnel, nguồn traffic |
| **Đánh giá can thiệp** | Hướng dẫn tạo request có làm tăng downstream retention không? | A/B test trên pre-entitled/signup cohort, guardrails |

**Thời gian tới milestone (time to first behavior)** có thể được phân tích như một outcome riêng: tỷ lệ đạt request trong 7d/14d/28d hoặc time-to-event với censoring. Nếu muốn dự báo retention dựa trên early behavior, phải thiết kế **prediction time cut-off**: không cho model nhìn hành vi xảy ra sau mốc dự báo.

### 18.2. Lập câu hỏi phân tích tiếp theo

Một tập câu hỏi hữu ích:
- Người signup qua kênh nào dễ đạt first request trong 7 ngày?
- Có bước tìm tài sản hoặc xác nhận nào khiến tỷ lệ thất bại tăng?
- Người tạo request W0 khác W3 về nhu cầu/nguồn cung trước signup không?
- Sau first request, họ quay lại để tìm tài sản hay chỉ xem phản hồi đối tác?
- Hành vi trong W1/W2 có nhạy với lịch thu nhập, ngày trong tuần, mùa vụ không?
- Các thay đổi UX có cải thiện request **hợp lệ** mà không làm tăng spam và ticket không?

Không mở rộng sang mô hình phức tạp khi **metric contract và nguồn** còn chưa đáng tin. Cohort đúng grain/timestamp và có khả năng tái lập là nền tảng trước khi dự báo hay thử nghiệm.


## 19. Quy trình phân tích cohort từ câu hỏi đến khuyến nghị

Một quy trình tốt bắt đầu **trước khi chạy query**. Nếu nhóm báo cáo không chốt anchor, horizon và mẫu số, hai dashboard có cùng nhãn “retention W1” vẫn có thể đo hai đại lượng khác nhau.

### Bước 1 — Viết câu hỏi quyết định

Ví dụ:
- “Trong những người đăng ký tuần này, bao nhiêu người còn tìm tài sản ở tuần tuổi 1?”
- “Những người lần đầu gửi yêu cầu thuê được chấp nhận có còn tương tác tuần sau không?”
- “Cải thiện luồng tạo yêu cầu có làm tăng **retention của tất cả người đăng ký**, không chỉ người đã gửi yêu cầu?”

Hai câu đầu là **mô tả**, câu thứ ba có yếu tố **nhân quả**. Không dùng một so sánh observational giữa signup và first-request cohort để trả lời câu thứ ba.

### Bước 2 — Chốt cohort contract

Một bảng hợp đồng tối thiểu:

| Trường | Signup retention W1 | Post-first-request retention W1 |
| --- | --- | --- |
| **Entity / grain** | User | User |
| **Điều kiện gia nhập** | Signup hợp lệ | ≥1 request server accepted, first-ever đã xác minh |
| **Mốc `t0`** | `signup_at` | `first_accepted_request_at` |
| **Nhóm cohort lịch** | Tuần chứa `signup_at` | Tuần chứa first accepted request |
| **Mẫu số** | Signup users đủ 14 ngày theo dõi | First-request users đủ 14 ngày sau request |
| **Outcome** | Qualified session trong ngày tuổi 7–13 sau signup | Qualified session trong ngày tuổi 7–13 sau first request |
| **Sự kiện không có milestone** | User vẫn trong mẫu số signup | User chưa vào behavioral cohort |
| **Rủi ro diễn giải** | Source và cohort mix | Selection/survival tới milestone |

**Đừng cho tên chỉ số quyết định số liệu.** Định nghĩa trước, đặt tên sao cho người đọc suy được từ tên và chú thích.

### Bước 3 — Chọn nguồn, phiên bản và đơn vị

Cần bảng signup canonical, bảng first accepted request (nếu dùng), bảng qualified sessions/outcomes, cùng identity và timezone. Với mỗi nguồn, ghi:
- Tên nguồn và người sở hữu.
- Khóa định danh; test/bot exclusions.
- Định nghĩa event và trạng thái server.
- Event time so ingestion time, grace/watermark.
- Version của schema và lịch sử coverage.
- Quyền truy cập và nguyên tắc bảo vệ dữ liệu cá nhân.

### Bước 4 — Dựng một dòng trên đơn vị cohort

Đối với signup user cohort, phải có **một dòng/user** chứa `user_id`, `t0` và các thuộc tính tại signup. Từ bảng đó mới JOIN/EXISTS outcomes và tạo cờ `R_i,k` hoặc `A_i^(7d)`. Với episode cohorts, phải có **một dòng/user/episode** và định nghĩa cách xử lý tương quan trong phân tích.

### Bước 5 — Kiểm tra maturity trước mọi phép chia

Một bảng W3 chỉ gồm những user đủ **28 ngày** là một phép đo khác với bảng cố gắng đưa người mới 8 ngày vào W3 như 0. Ghi `as_of`, `horizon` và `ingestion_grace`, hiển thị N/A cho ô không trưởng thành.

### Bước 6 — Mô tả số người, tỷ lệ và bất định

- Cohort size `N` theo tuần.
- Số user có outcome trong Wk.
- Tỷ lệ `retained/N` và quy ước returning/continuous.
- Cumulative first-milestone activation theo cùng horizon.
- Độ bất định khi cần suy rộng, có căn cứ về đơn vị phụ thuộc.
- Theo phân khúc tiền anchor nhưng không phân nhóm bằng outcome tương lai.

### Bước 7 — Chẩn đoán nguyên nhân có thể thay đổi retention

Quan sát W1/W2 không đồng nghĩa nguyên nhân đã biết. Kiểm tra:
- Mix người dùng theo chiến dịch, nguồn traffic và khu vực.
- Mùa vụ, ngày trong tuần, nguồn cung và giá.
- Độ trưởng thành cohort và tracking drift.
- Thay đổi định nghĩa session, accepted request hoặc eligibility.
- Trải nghiệm onboarding, UX và support failures.
- Can thiệp khác triển khai đồng thời.

### Bước 8 — Gắn đề xuất với mức bằng chứng

Ví dụ khuyến nghị đúng mức:

> “Cohort đăng ký tuần 19/01 có W2 returning retention **3/4**, cao hơn hai cohort trước **2/4** trong ví dụ giả định, nhưng mỗi cohort chỉ có bốn user và các nhóm có thể khác về nhu cầu. Cần xem cohort mới với cỡ mẫu lớn hơn, nguồn session/first request có parity và sự thay đổi trong mix người dùng. Chỉ sau đó mới thiết kế thử nghiệm cải thiện onboarding hoặc điều chỉnh trải nghiệm tìm kiếm.”

Không gán chênh lệch 25 điểm phần trăm giữa các tỷ lệ 3/4 và 2/4 là **tác động nhân quả của tuần đăng ký**.

## 20. Những ngộ nhận và tình huống đặc biệt

| Ngộ nhận | Vì sao có vấn đề | Cách sửa |
| --- | --- | --- |
| “Cohort là mọi người hoạt động trong tuần.” | Tập active-week khác cohort gia nhập; người có thể lặp qua tuần | Định nghĩa gia nhập và `t0` riêng |
| “Đổi signup cohort thành first-request cohort không đổi tỷ lệ.” | Người không đạt milestone bị loại khỏi denominator | Ghi quần thể mới và outcome mới |
| “First event trong bảng nghĩa là first-ever.” | Lịch sử có thể bị cắt đầu | Kiểm tra lookback và source chuẩn |
| “W1 là tuần tiếp theo trên lịch sau tuần signup.” | Người đăng ký giữa tuần chưa đủ 7 ngày | Dùng age windows hoặc ghi định nghĩa calendar |
| “Signup W0 luôn 100% hoạt động.” | Chỉ đúng nếu W0 được quy định là base cohort hoặc mọi người thật sự có outcome | Phân biệt base N với W0 activity |
| “Retention phải giảm đều theo Wk.” | Returning retention cho phép resurrection | Phân biệt returning, continuous và survival |
| “Cumulative activation 28d chính là W3 retention.” | Một số người đạt milestone ở W0–W2 nhưng không hoạt động W3 | Chọn đúng outcome và horizon |
| “Lấy những ai có request để đo activation rate.” | Denominator bị chọn theo outcome | Bắt đầu từ signup/access cohort |
| “Nhóm tạo request giữ chân tốt hơn nên request gây giữ chân.” | Selection, immortal time, confounding | Mô tả đúng; muốn nhân quả cần thiết kế |
| “Người mới có 3 ngày theo dõi chưa quay lại nên W1=0.” | Chưa đủ thời gian cho W1 | N/A/maturity hoặc censoring phù hợp |
| “User có 10 sessions được đếm 10 retained users.” | Sai grain | Cờ nhị phân user × age_week |
| “Một user tạo ba request là ba user trong behavioral cohort.” | Cohort first-ever có một mốc/user | Chọn request đầu tiên, request sau là outcomes |
| “Đếm DISTINCT event_id hết duplicate.” | Retry có thể cấp event_id mới | Dedup business key server accepted |
| “Đổi tên event giữ nguyên so sánh lịch sử.” | Schema drift | Metric version, bridge/backfill có chứng cứ |
| “Lấy plan hiện tại để giải thích signup cohort năm trước.” | Plan có thể thay sau t0 | Snapshot biến tại mốc |
| “So retention theo nguồn acquisition đủ để kết luận chiến dịch nào gây hiệu quả.” | Nhóm tự chọn/kênh khác nhau | Nêu mô tả và giả thuyết, thử nghiệm khi cần |
| “Heatmap có phần trăm đủ rồi, không cần n.” | 50% của 2 khác 50% của 20.000 về độ ổn định | Ghi `retained/N` mỗi ô |
| “Có CI nghĩa là dữ liệu tracking đúng.” | CI không chữa missing ID/late events | Data QA trước suy luận |
| “W2 của behavioral cohort so thẳng W2 signup.” | Mốc và dân số khác nhau | Báo hai metric riêng |
| “Chỉ có một tháng log vẫn suy first-ever lifetime được.” | Left truncation | Ghi first observed và lookback |
| “Đồng nhất churn với không hoạt động một tuần.” | Người có thể quay lại; churn có thể là absorbing business event khác | Định nghĩa churn và phân tích repeat/revival riêng |
| “W1 retention tăng khi kỳ này marketing mạnh chứng minh product UX cải thiện.” | Common shocks và cohort mix | Kiểm tra lịch marketing, nguồn và đối chứng |

### 20.1. Phân khúc theo hành vi sau mốc có thể dùng khi nào?

Có thể hữu ích cho **phân tích mô tả có điều kiện** hoặc nghiên cứu dự báo với thời điểm dự báo được chốt rõ. Ví dụ, vào **ngày thứ bảy sau signup**, phân nhóm người đã đạt first request trong 7d và xem hoạt động ở ngày 8–14 có thể là **dự báo cho người đã đi qua bảy ngày đầu**.

Nhưng nếu mục tiêu là tác động **tại signup**, không thể dùng điều kiện từ bảy ngày tương lai mà giả vờ nó đã có ở thời điểm ra quyết định. Phân tích dự báo cần tách thời điểm quan sát feature và thời điểm target outcome, cùng kiểm định ngoài mẫu/ngoài thời gian khi có yêu cầu.

### 20.2. Cohort giữ chân ở marketplace có thể có interference

Nếu nền tảng cho thuê có nguồn cung chung, hành vi của một nhóm khách có thể ảnh hưởng nhóm khác: nhiều request từ một cohort làm chủ tài sản bận hơn, phản hồi chậm cho những cohort khác. Khi đề xuất can thiệp A/B theo user, cần cân nhắc spillover/interference, nguồn cung, guardrails và có thể thiết kế theo cụm nếu phù hợp. Không mặc định mọi user là đơn vị độc lập tuyệt đối trong một marketplace.

### 20.3. Phân tích cohort không thay thế hiểu ngữ cảnh sản phẩm

Một tính năng tìm thuê có thể được sử dụng **theo chu kỳ dài**, như chỉ khi người dùng chuyển nhà. Nếu metric “phiên tìm tài sản mỗi tuần” thấp, sản phẩm vẫn có thể tạo giá trị cao tại khoảnh khắc nhu cầu. Chọn retention outcome nên dựa trên **tần suất nhu cầu thực**, không áp một thang “DAU/WAU phải tăng” cho mọi nghiệp vụ.

Khi hành vi chỉ cần xảy ra một lần nhưng có giá trị lớn, **cumulative success, time-to-value, transaction completion và quality guardrails** có thể phù hợp hơn repeat weekly activity.


## 21. Bài tập độc lập: từ đăng ký tới milestone và retention

*Tình huống dưới đây là một bộ dữ liệu mới, độc lập với ví dụ 12 user phần 5–18. Không cộng số liệu hai tình huống.*

Một ứng dụng cho thuê ghi nhận **8 user đăng ký** trong hai tuần lịch bắt đầu **02/03/2026** và **09/03/2026**. Toàn bộ thời gian là **UTC**, mọi signup trong fixture đều ở **00:00 thứ Hai** của tuần. Thời điểm chốt phân tích là **10/04/2026 00:00 UTC** và dữ liệu đã đối soát đủ, không cần cộng thêm ingestion grace trong bài tập. Signup cohort đã đủ 28 ngày; một số first-request cohorts có thể chưa đủ 14 ngày.

**Event contract:**
- `signup_at` là mốc gia nhập tài khoản hợp lệ.
- `first_request_at` là **yêu cầu thuê đầu tiên được server chấp nhận**, đã đối soát lịch sử.
- `qualified_session` là phiên tìm tài sản có ý nghĩa.
- Returning retention Wk = có ≥1 qualified session trong khoảng `[t0+7k d,t0+7(k+1)d)`.
- Continuous retention through W2 = có qualified session **cả W1 và W2**; không đòi W0 như điều kiện bổ sung.
- 7-day activation = first accepted request xuất hiện **trong W0 tính từ signup**.
- Behavioral returning W1 = có qualified session trong `[first_request_at+7d, first_request_at+14d)`, **chỉ tính những người đã đủ 14 ngày sau first request**.

### 21.1. Bảng người dùng và các sự kiện

| User | `signup_at` | `first_request_at` | Ngày có `qualified_session` |
| --- | --- | --- | --- |
| **v01** | **02/03** | **03/03** | 03/03, 10/03, 18/03 |
| **v02** | **02/03** | **12/03** | 04/03, 19/03, 23/03 |
| **v03** | **02/03** | **—** | 05/03, 12/03 |
| **v04** | **02/03** | **23/03** | 06/03, 26/03 |
| **v05** | **09/03** | **10/03** | 10/03, 17/03, 24/03 |
| **v06** | **09/03** | **17/03** | 11/03, 19/03 |
| **v07** | **09/03** | **—** | 12/03, 26/03 |
| **v08** | **09/03** | **30/03** | 13/03, 20/03, 01/04 |

*Các ngày thuộc năm 2026. Mỗi ngày trong bảng session có ≥1 phiên hợp lệ; không có session nào ngoài danh sách trên. Không có yêu cầu thuê khác trước first request đã liệt kê.*

### Phần A — Định nghĩa cohort và activation

1. Có bao nhiêu **signup cohorts**, những ai thuộc mỗi cohort, mẫu số mỗi cohort là bao nhiêu?
2. Tính 7-day activation riêng từng cohort và gộp. Những user nào đạt first request ở W0?
3. Tính **cumulative activation trong 28 ngày** của 8 user. Vì sao khác tỷ lệ 7d?
4. User **v02** có first request 12/03, sau signup 02/03 bao nhiêu ngày và thuộc **tuần tuổi** nào?
5. User **v08** có first request 30/03, thuộc Wk nào tính từ signup 09/03? Có tính vào 7-day activation không?
6. Viết công thức tính W1 returning retention theo signup và nêu ý nghĩa mẫu số.

### Phần B — Returning và continuous retention

7. Tính W0, W1, W2, W3 **returning retention** riêng cho cohort 02/03.
8. Tính W0, W1, W2, W3 **returning retention** riêng cho cohort 09/03.
9. Tính W1 và W2 returning retention **gộp toàn bộ 8 user**.
10. Tính continuous retention through W2 của từng cohort và gộp.
11. Tìm một người có **session W2 nhưng không có W1**. Vì sao họ vẫn là retained ở W2 nhưng không ở continuous through W2?
12. Với một người đăng ký **Thứ Tư 04/03** và session **Thứ Hai 09/03**, event thuộc calendar week khác signup, nhưng thuộc W0 hay W1 theo quy tắc **7 ngày kể từ chính signup time**?

### Phần C — Cohort theo hành vi và kiểm duyệt

13. Liệt kê những người có first accepted request và nhóm họ theo **tuần lịch chứa first request**.
14. Trong số các user đã có first request, ai **đã đủ 14 ngày theo dõi** tới 10/04? Có user nào chưa đủ?
15. Tính behavioral W1 returning retention trên **mẫu số trưởng thành**, với outcome qualified session ở 7–13 ngày sau first request.
16. Có nên lấy **tất cả 6 user có first request** làm mẫu số rồi coi user chưa đủ thời gian là 0? Vì sao?
17. Tại sao không thể so behavioral W1 ở câu 15 với signup W1 ở câu 9 để suy “gửi yêu cầu đầu tiên gây tăng/giảm retention”?
18. Nếu một user có thêm hai request thành công khác sau first request, họ thuộc bao nhiêu **first-request user cohorts** trong định nghĩa hiện tại?

### Phần D — Kiểm tra dữ liệu và ra quyết định

19. Nếu client gửi lại cùng request với `event_id` mới, nên dùng khóa nào để xác minh first accepted request?
20. Một analyst chỉ có bảng event từ 01/03 và không biết user đã request từ trước. Có được gọi `MIN(request_at)` trong bảng là first-ever không?
21. Nếu cohort cuối chưa đủ W3 và dashboard tô W3=0%, đang có loại sai lệch nào?
22. Nêu hai guardrails hoặc outcome downstream cần theo dõi nếu nhóm muốn tăng first-request activation bằng UX.
23. Viết một đoạn báo cáo ngắn phân biệt **signup activation**, **signup retention** và **behavioral retention**, kèm giới hạn suy luận.

**Tự làm trước khi xem đáp án.** Các phép tính chỉ có thể so sánh khi giữ cùng **đơn vị, mốc bắt đầu, kỳ đo và điều kiện maturity**.

## 22. Lời giải tự đối chiếu và diễn giải

### Đáp án A — Thành viên và hành vi đầu tiên

**1. Có hai signup cohorts.**
- 02/03: **v01, v02, v03, v04**, `N=4`.
- 09/03: **v05, v06, v07, v08**, `N=4`.
- Tổng 8 unique signup users.

**2. 7-day activation.** Trong W0 sau signup:
- Cohort 02/03: **v01** tạo first request 03/03 → **1/4 = 25%**.
- Cohort 09/03: **v05** tạo first request 10/03 → **1/4 = 25%**.
- Gộp: **2/8 = 25%**.

v02 (12/03) và v06 (17/03) **không** thuộc W0 vì sau signup 02/03 hoặc 09/03 đúng **10/8 ngày** tương ứng; v04 và v08 first request ở W3. Chỉ v01, v05 góp vào 7d activation.

**3. Cumulative activation trong 28 ngày.** Những người từng có first request trước `signup+28d` là **v01, v02, v04, v05, v06, v08** = 6/8:

\[
p_{\mathrm{activation,28d}}
=\frac{6}{8}=\boxed{75\%}.
\]

Tỷ lệ cao hơn 7d activation **25%** vì horizon dài hơn, không chứng minh retention tốt hơn.

**4. v02:** Signup 02/03 → first request 12/03 là **10 ngày** sau signup, thuộc **W1** (ngày tuổi 7–13), không phải W0.

**5. v08:** Signup 09/03 → first request 30/03 là **21 ngày** sau signup, thuộc **W3** (ngày tuổi 21–27). Không đóng góp vào 7d activation, nhưng có vào cumulative 28d.

**6. Công thức W1 signup returning:**

\[
R_{c,1}
=\frac{\#\text{signup users cohort }c
\text{ có ≥1 qualified session tại }[t_0+7d,t_0+14d)}
{\#\text{signup users cohort }c\text{ đủ 14 ngày theo dõi}}.
\]

Mẫu số gồm cả người **chưa tạo request**, vì signup retention không điều kiện hóa theo milestone.

### Đáp án B — Ma trận returning và continuous

**7. Cohort 02/03:**
- **W0:** v01, v02, v03, v04 → **4/4 = 100%**.
- **W1 (09/03–trước 16/03):** v01 (10/03), v03 (12/03) → **2/4 = 50%**.
- **W2 (16/03–trước 23/03):** v01 (18/03), v02 (19/03) → **2/4 = 50%**.
- **W3 (23/03–trước 30/03):** v02 (23/03), v04 (26/03) → **2/4 = 50%**.

**8. Cohort 09/03:**
- **W0:** v05, v06, v07, v08 → **4/4 = 100%**.
- **W1 (16/03–trước 23/03):** v05 (17/03), v06 (19/03), v08 (20/03) → **3/4 = 75%**.
- **W2 (23/03–trước 30/03):** v05 (24/03), v07 (26/03) → **2/4 = 50%**.
- **W3 (30/03–trước 06/04):** v08 (01/04) → **1/4 = 25%**.

Ma trận gộp đáp án:

| Signup cohort | N | W0 | W1 | W2 | W3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **02/03** | **4** | **4/4 = 100%** | **2/4 = 50%** | **2/4 = 50%** | **2/4 = 50%** |
| **09/03** | **4** | **4/4 = 100%** | **3/4 = 75%** | **2/4 = 50%** | **1/4 = 25%** |
| **Gộp** | **8** | **8/8 = 100%** | **5/8 = 62,5%** | **4/8 = 50%** | **3/8 = 37,5%** |

**9.** W1 gộp **5/8 = 62,5%**; W2 gộp **4/8 = 50%**. Vì mỗi cohort có N=4, có thể tính từ tổng user retained/trên 8. Với cohort có N khác nhau, vẫn phải **gộp tử số/mẫu số** hoặc dùng trọng số quần thể đích, không lấy trung bình tỷ lệ tùy tiện.

**10. Continuous through W2:**
- 02/03: chỉ **v01** có cả W1 và W2 → **1/4 = 25%**.
- 09/03: chỉ **v05** có cả W1 và W2 → **1/4 = 25%**.
- Gộp: **2/8 = 25%**.

**11. Người quay lại sau khoảng trống:** v02 có **W2 nhưng không có W1**; v07 cũng vậy. Họ được đếm ở **returning retention W2** vì có activity đúng W2, nhưng không thỏa điều kiện **continuous W1 và W2**. Đây không phải lỗi dữ liệu.

**12. Ranh tuần:** User đăng ký 04/03, session 09/03 chỉ **5 ngày** sau signup. Event thuộc **W0** theo tuổi user, dù rơi vào **tuần lịch kế tiếp**. Đây là lý do không lấy calendar-week difference thay rolling 7-day elapsed time mà giữ cùng tên.

### Đáp án C — Behavioral cohort và maturity

**13. Có 6 user đạt first request**, chia theo tuần lịch first request:

| First-request cohort | User | Số |
| --- | --- | ---: |
| **02/03** | v01 | 1 |
| **09/03** | v02, v05 | 2 |
| **16/03** | v06 | 1 |
| **23/03** | v04 | 1 |
| **30/03** | v08 | 1 |
| **Tổng** | **6 user** | **6** |

v03 và v07 không bao giờ có first request trong bộ dữ liệu, nên **không** được đưa vào behavioral cohort này.

**14. Đủ 14 ngày follow-up từ first request đến `as_of=10/04`:** v01, v02, v04, v05, v06 = **5 user**. **v08** có first request 30/03, phải tới **13/04** mới đủ 14 ngày, nên behavioral W1 của họ **chưa trưởng thành**.

**15. W1 sau first request** (chỉ trên 5 user trưởng thành):
- **v01:** first 03/03 → W1 10/03–trước 17/03; có session 10/03 → **1**.
- **v02:** first 12/03 → W1 19/03–trước 26/03; có session 19/03 và 23/03 → **1** user.
- **v04:** first 23/03 → W1 30/03–trước 06/04; không có session → **0**.
- **v05:** first 10/03 → W1 17/03–trước 24/03; có session 17/03 → **1**.
- **v06:** first 17/03 → W1 24/03–trước 31/03; không có session → **0**.

Vậy:

\[
R_{\mathrm{post\ first\ request},W1}
=\frac{3}{5}
=\boxed{60\%}.
\]

Một user có hai session trong W1 (v02) **vẫn chỉ được tính một** ở retention user-level.

**16. Không được dùng 3/6 = 50% như behavioral W1 đã trưởng thành.** v08 chưa có đủ W1 sau first request nên không thể xác nhận họ không quay lại trong khoảng ấy. Đưa v08 vào và gán 0 sẽ tạo **right-censoring bias**; có thể trình bày 3/5 cho **mature subset** với quy tắc rõ hoặc phân tích censoring phù hợp.

**17. Không thể suy nhân quả.** Signup W1 trên 8 user là **5/8 = 62,5%**; post-first-request W1 trên 5 user trưởng thành là **3/5 = 60%**. Mẫu số, anchor và việc chọn người khác nhau; người có request đầu tiên có thể khác về nhu cầu và phải sống sót/được quan sát tới mốc đó. Hai tỷ lệ không phải hai nhóm A/B được randomize.

**18. Một user vẫn chỉ thuộc **một** first-ever-request user cohort**, bất kể sau đó có hai, ba hay nhiều requests khác. Nếu sản phẩm muốn recurrent transaction episodes, cần một contract khác có `episode_id` và xử lý repeated measurements.

### Đáp án D — QA và quyết định

**19.** Kiểm tra **business request_id** ổn định theo nguồn server accepted. `event_id` có thể khác khi retry; dedup theo event_id không bảo đảm một request được đếm một lần. Cần xác minh uniqueness scope (có thể tenant + request ID).

**20.** Không. `MIN(request_at)` trong log chỉ là **first observed** trong dữ liệu có sẵn. Muốn gọi first-ever cần lịch sử nghiệp vụ đầy đủ/đối soát hoặc nêu giới hạn lookback và chuyển nhãn cohort.

**21.** Cohort chưa đủ W3 nhưng bị gán 0 là **right censoring / maturity error**. Cần N/A/ẩn ô hoặc phương pháp xử lý censoring hợp lệ, không làm biểu đồ trông như người mới rời bỏ hàng loạt.

**22.** Guardrails và downstream outcomes có thể gồm: yêu cầu bị từ chối, tỷ lệ spam/không phù hợp gửi cho chủ tài sản, thời gian phản hồi, support tickets, cancel rate, trải nghiệm chủ tài sản, crash/latency, qualified rental matches và retention của **toàn signup cohort**. Không tối ưu “first request” bằng cách gây thêm request chất lượng thấp.

**23. Một đoạn báo cáo phù hợp:**

> “Trong tám người đăng ký ở hai tuần tháng 3, **2/8 (25%)** có accepted request đầu tiên trong bảy ngày, còn **6/8 (75%)** đạt mốc trong 28 ngày. Returning retention W1 tính từ signup là **5/8 (62,5%)**, W2 là **4/8 (50%)**; W2 continuous yêu cầu có hoạt động cả W1 và W2 chỉ **2/8 (25%)**. Ở nhóm first-request đã đủ 14 ngày, **3/5 (60%)** có phiên tìm tài sản hợp lệ trong W1 sau first request; một người có first request muộn chưa đủ follow-up nên không bị tính là không quay lại. Các tỷ lệ này có mẫu số và mốc khác nhau, không thể dùng để kết luận first request gây ra retention. Trước quyết định thay onboarding cần kiểm tra event/identity/maturity, sự khác biệt giữa các cohort và kết quả thử nghiệm có đối chứng nếu muốn ước lượng tác động.”

### Vì sao cần tách bài tập thành bốn phần?

Phần A hỏi **ai thuộc nhóm và lần đầu đạt mốc khi nào**. Phần B hỏi **có hoạt động ở các tuần tuổi cụ thể không**. Phần C hỏi **điều gì xảy ra sau khi milestone đã đạt**. Phần D hỏi **điều gì dữ liệu cho phép và chưa cho phép kết luận**. Tách rõ các lớp này giúp tránh việc một con số “retention” bị dùng cho mọi quyết định.

## 23. Checklist định nghĩa cohort trước khi đo retention

### Quy tắc chọn cohort

- [ ] Câu hỏi kinh doanh và quyết định cần hỗ trợ được viết trước khi tính.
- [ ] Đã xác định entity: user, account, workspace, listing, subscription hay episode.
- [ ] Tiêu chí gia nhập cohort rõ ràng, có eligibility và chính sách test/bot.
- [ ] Cohort là **signup/time-based** hay **behavior/first-milestone-based** được nêu ngay ở tên.
- [ ] `t0` được định nghĩa từ nguồn đáng tin và không lấy từ outcome tương lai nếu mục tiêu là signup cohort.
- [ ] Nếu first-ever milestone, lịch sử đủ hoặc ghi rõ first-observed/lookback.
- [ ] Có quy tắc cho first request thành công, failed attempt, canceled/voided.
- [ ] Có business key và xử lý retry/duplicate.
- [ ] Quy tắc một thành viên/một cohort hoặc tái gia nhập theo episode được chốt.
- [ ] Identity stitching có phạm vi/phiên bản và không gộp sai người.
- [ ] Nếu cohort theo workspace, event và permission có khóa scope phù hợp.

### Thời gian và cửa sổ quan sát

- [ ] Phân biệt **tuần lịch** với **tuần tuổi kể từ `t0`**.
- [ ] Đã chọn W0/W1/W2 theo khoảng `[start,end)` chính xác.
- [ ] Có chuẩn timezone, mốc tuần bắt đầu và cách xử lý ranh giờ.
- [ ] Không tự dùng calendar-week difference khi metric yêu cầu elapsed 7-day windows.
- [ ] Event time và ingestion time được phân biệt.
- [ ] Có `as_of`, ingestion grace và quy tắc cohort trưởng thành.
- [ ] Ô chưa mature được ghi N/A, không coi là 0%.
- [ ] Không chọn người có nhiều thời gian quan sát hơn mà giấu thay đổi mẫu số.
- [ ] Cohort mới và cũ được so **cùng age/horizon**, không so cùng calendar day tùy tiện.

### Outcome, mẫu số và QA

- [ ] Outcome activity có nghĩa sản phẩm, không chỉ raw pageview/click.
- [ ] Tử số dùng unique **đơn vị cohort** có outcome, không dùng số session/event rows.
- [ ] Mẫu số giữ cả người không có outcome trong cửa sổ đã trưởng thành.
- [ ] Có số `retained/N` theo ô; không chỉ màu phần trăm.
- [ ] Có phân biệt **returning retention**, **continuous retention**, **unbounded retention** và **cumulative activation**.
- [ ] W0=100% là giá trị đo hay convention base cohort được ghi rõ.
- [ ] Không bắt returning retention phải giảm đều nếu người dùng có thể quay lại.
- [ ] Có kiểm tra event out-of-order, trước t0, late arrival và missing theo app/region.
- [ ] Có kiểm tra JOIN fanout và trùng membership.
- [ ] Mốc first behavior được xác minh bằng server accepted/business source.
- [ ] Không coi các lần retry của một business event là nhiều lần đạt milestone.
- [ ] Mẫu số behavioral cohort chỉ gồm **người đã đạt mốc**, được giải thích rõ.
- [ ] Những người chưa đạt mốc vẫn có mặt trong **signup-cohort activation denominator**.

### Diễn giải, rủi ro và quyết định

- [ ] Không so signup retention và post-milestone retention như hai arm nhân quả.
- [ ] Đã cân nhắc **immortal-time bias**, survivor selection và look-ahead.
- [ ] Không dùng hành vi xảy ra tương lai để tạo predictor tại signup.
- [ ] Các biến phân khúc theo plan/traffic/region được snapshot tại thời điểm hợp lệ.
- [ ] Có kiểm tra cohort mix, seasonality và thay đổi tracking/definition.
- [ ] Khi so cohort nhỏ, báo n và độ bất định/giới hạn.
- [ ] Không quy chênh cohort rates thành tác động của UX nếu thiếu đối chứng.
- [ ] Nếu A/B, tính trên quần thể được randomize theo ITT, không chỉ người đạt milestone sau treatment.
- [ ] Có outcome downstream và guardrails về chất lượng request, spam, trải nghiệm đối tác.
- [ ] Có metric contract, dữ liệu mẫu/SQL và nguồn có thể tái lập khi được phép.
- [ ] Dashboard hiển thị anchor, horizon, n, as-of và các ô chưa trưởng thành.
- [ ] Kết luận nêu rõ **điều đã quan sát**, **giả thuyết** và **cần kiểm tra tiếp**.

**Ghi nhớ:** Với phân tích **cohort và giữ chân**, hãy hỏi ba câu trước mọi biểu đồ: **Ai được vào mẫu số? Đồng hồ bắt đầu từ sự kiện nào? Outcome được đo vào khoảng thời gian nào sau mốc?** Cohort theo ngày đăng ký giúp hiểu activation và retention của **toàn bộ người gia nhập**. Cohort theo hành vi đầu tiên giúp hiểu vòng đời **sau khi đạt một milestone**, nhưng là quần thể đã được chọn theo hành vi và không được tự diễn giải thành tác động nhân quả. Trong **DATA_ANALYTICS**, một cohort contract rõ, xử lý maturity đúng và dữ liệu có thể đối soát mới là nền tảng để phân tích, thử nghiệm và đưa ra khuyến nghị kinh doanh có căn cứ.
