# Kiểm tra liệu thay đổi tương tác có đi cùng cải thiện giữ chân và giá trị sử dụng

> **Chương:** Kích hoạt và tương tác  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Vì sao tương tác tăng chưa chắc sản phẩm tốt hơn?

Một nhóm sản phẩm của nền tảng cho thuê nhìn dashboard và thấy tỷ lệ người dùng tương tác trong tuần đầu tăng từ **38% lên 57%**. Cùng lúc, tỷ lệ quay lại ở tuần thứ năm tăng từ **22% lên 38%**, và giá trị đặt thuê gộp trên mỗi người dùng mới tăng từ **250.000 lên 470.000 VND**.

Một kết luận vội là:

> “Chúng ta đã làm người dùng tương tác nhiều hơn, vì vậy họ ở lại lâu hơn và tạo ra nhiều giá trị hơn.”

Có ít nhất ba câu hỏi bị gộp trong lời khẳng định này:

1. **Mô tả:** Trong cùng quần thể và cùng định nghĩa, tương tác, giữ chân và giá trị sử dụng có tăng hay không?
2. **Mối liên hệ:** Người tương tác sớm nhiều hơn có xu hướng giữ chân và tạo ra giá trị ở giai đoạn sau không?
3. **Nhân quả:** Chính một thay đổi sản phẩm làm tương tác tăng đã **gây ra** việc giữ chân/giá trị tăng hay không?

Hai câu đầu có thể kiểm tra bằng dữ liệu quan sát và phân tích cohort nếu thiết kế đúng. Câu thứ ba thường đòi hỏi **A/B test**, thực nghiệm ngẫu nhiên hoặc thiết kế suy luận nhân quả phù hợp; đồng biến không tự chứng minh quan hệ nhân quả.

Bài này dùng một tình huống tổng hợp cho **DATA_ANALYTICS** để thực hành đủ chuỗi: đặt câu hỏi kinh doanh → chuẩn hóa metric và cửa sổ → dựng cohort → kiểm tra thay đổi theo phân khúc → phát hiện đổi cơ cấu → đánh giá mối liên hệ có độ trễ → nêu giới hạn và khuyến nghị.

**Toàn bộ bảng dữ liệu, người dùng, đơn thuê, tỷ lệ và ngày tháng dưới đây là dữ liệu học tập giả định, không đại diện cho một sản phẩm hoặc doanh nghiệp thực tế.**

### Kết quả học tập

Sau bài, người học có thể:

- Định nghĩa rõ **activation**, **early engagement**, **D28 retention**, **value per eligible user** theo cùng cohort.
- Giữ đúng **đơn vị user**, mốc thời gian `t0`, cửa sổ quan sát và điều kiện **maturity**.
- Tính tỷ lệ, chênh lệch **điểm phần trăm** và GBV/user, phân biệt GBV với lợi nhuận.
- Phân tích xem mức tăng tổng thể có do **thay đổi tỷ trọng kênh Organic/Paid** hay do cải thiện **trong từng nhóm**.
- Tính tỷ lệ chuẩn hóa theo một cơ cấu cố định và phân rã thay đổi thành **mix effect + within-segment effect**.
- Phân biệt tương quan ở cấp cohort với quan hệ ở cấp user; tránh **ecological fallacy** và **selection bias**.
- Dùng Python, R và SQL để tái lập các phép tính trên dữ liệu tự chứa hoặc schema minh họa.
- Viết một khuyến nghị vừa đủ mạnh về bằng chứng, có kế hoạch kiểm chứng bằng thực nghiệm khi cần.

## 2. Câu hỏi cần được đóng thành một hợp đồng đo lường

Câu hỏi được dùng xuyên suốt:

> “Giữa cohort người đăng ký tháng 07/2026 và tháng 08/2026, tỷ lệ tương tác trong 7 ngày đầu có thay đổi cùng chiều với khả năng quay lại ở ngày 28–34 và giá trị đặt thuê phát sinh ngày 28–55 hay không? Những thay đổi đó còn giữ khi cố định cơ cấu kênh thu hút khách không?”

Để trả lời, cần chốt **một mẫu số nhất quán**: toàn bộ **user đăng ký mới hợp lệ** trong mỗi cohort, không chỉ user đã mở app, tìm kiếm, mua hàng hoặc quay lại.

Các thành phần:

| Thành phần | Quy tắc trong bài |
| --- | --- |
| **Đơn vị phân tích** | Một `user_id` hợp lệ được tính **một lần** tại signup đầu tiên |
| **Mốc t0** | `signup_at` của user, timestamp có timezone |
| **Cohort** | Tháng của `signup_at` theo `Asia/Ho_Chi_Minh`: 07/2026 hoặc 08/2026 |
| **Phân khúc ban đầu** | `acquisition_channel` ghi tại signup: **Organic** hoặc **Paid** |
| **Activation** | Có ≥1 hành động có ý nghĩa trong **[t0, t0+7 ngày)** |
| **Early engagement** | Có hành động có ý nghĩa trong **≥2 ngày hoạt động khác nhau** thuộc **[t0, t0+7 ngày)** |
| **D28–D34 retention** | Có ≥1 hành động có ý nghĩa trong **[t0+28 ngày, t0+35 ngày)** |
| **Value window** | Tổng GBV của đơn `COMPLETED` hợp lệ trong **[t0+28 ngày, t0+56 ngày)** |
| **Giá trị trên người dùng** | Tổng GBV value window chia **toàn bộ user hợp lệ** của cohort, kể cả user có 0 GBV |
| **Trạng thái số liệu** | Event/đơn đủ thời gian quan sát và pipeline hoàn chỉnh tại cutoff |
| **Mục tiêu phân tích** | Mô tả thay đổi, kiểm tra mối liên hệ; **không tự suy diễn tác động nhân quả** |

**Hành động có ý nghĩa** trong bài là một event hợp lệ `qualified_listing_viewed` hoặc `booking_started`. Không tính `app_opened`, `push_delivered`, heartbeat hay event trùng do SDK retry thành tương tác có giá trị.

Cửa sổ đều dùng khoảng **nửa mở `[start, end)`**; một event đúng bằng ranh giới kết thúc thuộc cửa sổ tiếp theo, không bị tính hai lần.

## 3. Định nghĩa “ngày hoạt động” để không lệch vì đăng ký sát nửa đêm

Một user đăng ký lúc 23:58 và mở sản phẩm 23:59 rồi 00:01 có hành vi vào **hai ngày lịch** khác nhau nhưng chỉ cách nhau **hai phút**. Nếu đếm lịch địa phương, kết quả early engagement có thể bị ảnh hưởng bởi giờ signup.

Trong bài, quy ước **ngày tương đối theo mốc t0**:

\[
\mathrm{relative\_day}(e,u)
=\left\lfloor
\frac{e.\mathrm{event\_at}-u.\mathrm{signup\_at}}
{24\ \mathrm{giờ}}
\right\rfloor.
\]

Với event hợp lệ trong \([t0,t0+7\times24h)\), chỉ số ngày tương đối thuộc **0–6**. Người dùng là **engaged** nếu có hành động có ý nghĩa trong **ít nhất hai giá trị `relative_day` khác nhau**.

Ví dụ:

- Event vào `t0+2 giờ` và `t0+26 giờ` → hai ngày tương đối **0 và 1**, user engaged.
- Event vào `t0+1 giờ` và `t0+2 giờ` → cả hai thuộc ngày 0, user **đã activation nhưng chưa đủ engagement**.
- Một event được gửi lại ba lần cùng `event_id` → vẫn là **một logical event**, không tạo thêm ngày hoạt động.

Đây là **lựa chọn cụ thể** để đo tần suất hoạt động trải trên nhiều ngày. Nếu doanh nghiệp muốn dùng **ngày lịch địa phương**, vẫn có thể làm, nhưng phải ghi rõ và áp dụng nhất quán giữa cohort, thiết bị và múi giờ.

## 4. Định nghĩa activation, engagement, retention và value độc lập

### 4.1. Activation không phải số lượt mở app

\[
A_i=\mathbf 1\{\exists\ \text{hành động có ý nghĩa ở D0–D6}\}.
\]

Activation cho biết user đã thực hiện **ít nhất một bước có giá trị sản phẩm** sau đăng ký. Chỉ số này không đo “người dùng đã trung thành” hay “đã thanh toán”.

### 4.2. Early engagement phải đo hành vi nhiều ngày, không đếm raw events

\[
E_i=\mathbf 1\{\#\text{ ngày tương đối có hành động ở D0–D6}\ge2\}.
\]

Với định nghĩa này, **\(E_i=1\Rightarrow A_i=1\)**. Trong dữ liệu sạch phải có `engaged_users <= activated_users <= eligible_users` cho từng nhóm.

### 4.3. Retention ở giai đoạn sau

\[
R_i=\mathbf 1\{\exists\ \text{hành động có ý nghĩa ở D28–D34}\}.
\]

Đây là **window retention** cho khoảng ngày 28–34, **không phải** “retention đúng ngày thứ 28”, “active bất cứ lúc nào sau D28”, hoặc tỷ lệ giữ chân của người đã activation.

### 4.4. Giá trị sử dụng trong một cửa sổ được chốt

\[
V_i=\sum_{\substack{o\ \text{COMPLETED hợp lệ của user }i\\
t0_i+28d\le o.\mathrm{completed\_at}<t0_i+56d}}
\mathrm{gbv\_vnd}(o).
\]

Đơn không completed, đơn test, sự kiện lặp hoặc khoản có currency/đơn vị sai không được cộng tùy tiện. Giá trị có thể bằng **0 VND** khi user không có đơn hợp lệ **và cửa sổ/source đã hoàn chỉnh**.

Bốn chỉ số cấp cohort \(c\), có \(N_c\) người đủ điều kiện:

\[
\mathrm{ActivationRate}_c=\frac{\sum_{i\in c}A_i}{N_c},
\qquad
\mathrm{EngagementRate}_c=\frac{\sum_{i\in c}E_i}{N_c},
\]

\[
\mathrm{RetentionRate}_c=\frac{\sum_{i\in c}R_i}{N_c},
\qquad
\mathrm{GBVPerUser}_c=\frac{\sum_{i\in c}V_i}{N_c}.
\]

**Không thay mẫu số của `GBVPerUser` thành số người mua** nếu câu hỏi là giá trị kỳ vọng trên **mọi user mới**. Chỉ số “GBV trung bình trên người có đơn” là một KPI khác, dễ bị selection khi tỷ lệ người mua thay đổi.

## 5. Vì sao các cửa sổ không được chồng lấp tùy tiện?

Đo early engagement trong **ngày 0–6**, rồi retention ở **ngày 28–34**, giúp đảm bảo rằng **biến giải thích đến trước outcome**. Từ đó có thể kiểm tra *early engagement dự báo retention tương lai*.

Nếu định nghĩa engagement là “số lần mở app trong 30 ngày” nhưng retention là “có mở app ngày 28”, thì một phần retention đã **nằm trong phép tính engagement**. Khi ấy quan hệ có thể tăng một cách cơ học vì dùng chung sự kiện (*target leakage*).

Tương tự, nếu “value” được định nghĩa bằng số đơn completed trong 7 ngày đầu rồi “activation” cũng bằng completed trong 7 ngày đầu, hai KPI có thể chỉ là hai cách gọi cùng hành vi.

Ở bài này:

~~~text
t0 signup              t0+7d                    t0+28d
|----------------------|---------------------------|
| Activation, engagement D0–D6                      |
                                                   |-------- t0+35d
                                                   | Retention D28–D34
                                                   |------------------------- t0+56d
                                                   | GBV D28–D55
~~~

Retention D28–D34 và value D28–D55 **có thể chồng nhau**: chúng là **hai outcome ở giai đoạn sau**, không được coi là hai bằng chứng hoàn toàn độc lập. Early engagement **không chồng** với hai outcome sau.

**Đừng biến co-occurrence thành giả định nhân quả:** ngay cả khi hoạt động sớm trước giữ chân, ý định thuê, giá, thu nhập, chiến dịch quảng cáo và trải nghiệm ban đầu có thể ảnh hưởng cả hai.

## 6. Maturity và cutoff: cohort tháng 8 đã có đủ 56 ngày chưa?

Chọn **`data_as_of = 01/11/2026 12:00:00+07`**, giả định pipeline cần thêm **48 giờ** sau cửa sổ outcome cuối cùng để hoàn chỉnh.

User đăng ký muộn nhất trong cohort tháng 8 là trước **01/09/2026 00:00+07**. Đến hết **56×24 giờ** kể từ mốc ấy là gần **27/10/2026 00:00+07**, rồi thêm 48 giờ là gần **29/10/2026 00:00+07**. Vì cutoff 01/11 xảy ra sau đó, cả hai cohort **đã đủ cửa sổ 56 ngày trong giả định**.

Để dùng dữ liệu thật, cần kiểm tra:

- Source event `qualified_listing_viewed`/`booking_started` đầy đủ tới mỗi `t0+35 ngày`.
- Source completed-order/GBV đầy đủ tới mỗi `t0+56 ngày`, kể cả late arrivals và correction.
- `signup_at` và `completed_at` cùng chuẩn timestamp tuyệt đối.
- Một user có **signup đầu tiên**, không xuất hiện trùng cohort.
- `data_as_of` và snapshot version được lưu, không tự đổi ngày chốt dựa vào kết quả.

**Thiếu event khi chưa đủ maturity không được gán 0.** Nếu thêm cohort tháng 10 khi chưa đủ 56 ngày ở cutoff 01/11, phải giữ trạng thái **incomplete**, chờ nguồn hoặc dùng kỹ thuật survival/censoring phù hợp; không trộn với cohort đã trưởng thành.

## 7. Bộ dữ liệu tổng hợp nhất quán: 400 người dùng mới

Ta giả định có **200 người đăng ký hợp lệ tháng 7** và **200 người tháng 8**, phân theo **kênh tại signup** Organic/Paid. Tất cả đã đủ thời gian đo ở cutoff. Các cột đếm là **số user**, trừ `Completed orders` và `GBV`.

| Cohort | Kênh | User \(N\) | Activated D0–6 | Engaged ≥2 ngày D0–6 | Retained D28–34 | User có GBV D28–55 | Completed orders D28–55 | GBV D28–55 (triệu VND) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **07/2026** | Organic | **40** | **36** | **28** | **20** | **14** | **25** | **30** |
| 07/2026 | Paid | **160** | **104** | **48** | **24** | **12** | **20** | **20** |
| **08/2026** | Organic | **160** | **136** | **104** | **72** | **44** | **80** | **90** |
| 08/2026 | Paid | **40** | **24** | **10** | **4** | **2** | **3** | **4** |

**Dữ liệu này là một bảng tổng hợp được thiết kế cho học tập**, không phải 400 dòng user thật. Vì không có quan sát GBV cấp người, ta **không thể** suy ra phương sai hoặc khoảng tin cậy của GBV trung bình chỉ từ bốn tổng GBV. Các phép tính được trình bày là **số học mô tả**; phần suy luận thống kê cần dữ liệu cấp user.

Quy tắc nhất quán tối thiểu được thỏa:

- Mỗi nhóm: \(\mathrm{engaged}\le\mathrm{activated}\le N\).
- \(\mathrm{retained}\le N\).
- \(\mathrm{users\ with\ GBV}\le N\) và \(\mathrm{completed\ orders}\ge\mathrm{users\ with\ GBV}\).
- Các completed orders đã được khử theo order logic, không phải đếm raw `rental_completed` gửi lại.

**User có GBV** là người có ≥1 completed order trong D28–D55; không được hiểu mặc định rằng họ đều thực hiện hành động meaningful trong riêng D28–D34. Hai outcome có cửa sổ khác nhau.

## 8. Tính KPI tổng thể: ba thước đo cùng tăng

Cohort tháng 7:

\[
N_{\mathrm{Jul}}=40+160=\boxed{200},
\]

\[
A_{\mathrm{Jul}}=36+104=140,\quad
E_{\mathrm{Jul}}=28+48=76,\quad
R_{\mathrm{Jul}}=20+24=44.
\]

\[
\mathrm{ActivationRate}_{Jul}=140/200=\boxed{70\%},
\]

\[
\mathrm{EngagementRate}_{Jul}=76/200=\boxed{38\%},
\quad
\mathrm{RetentionRate}_{Jul}=44/200=\boxed{22\%}.
\]

Số user có GBV là \(14+12=26\), tức **13%** user tháng 7. Số completed orders là \(25+20=45\). Tổng GBV là:

\[
30+20=\boxed{50\ \text{triệu VND}},
\quad
\mathrm{GBVPerUser}_{Jul}=50.000.000/200
=\boxed{250.000\ \text{VND/user}}.
\]

Cohort tháng 8:

\[
N_{\mathrm{Aug}}=160+40=\boxed{200},
\]

\[
A_{\mathrm{Aug}}=136+24=160,\quad
E_{\mathrm{Aug}}=104+10=114,\quad
R_{\mathrm{Aug}}=72+4=76.
\]

\[
\mathrm{ActivationRate}_{Aug}=\boxed{80\%},
\quad
\mathrm{EngagementRate}_{Aug}=\boxed{57\%},
\quad
\mathrm{RetentionRate}_{Aug}=\boxed{38\%}.
\]

User có GBV \(44+2=46\), tức **23%**; completed orders \(80+3=83\); tổng GBV \(90+4=94\) triệu VND; GBV/user:

\[
94.000.000/200=\boxed{470.000\ \text{VND/user}}.
\]

Bảng đối chiếu:

| KPI | 07/2026 | 08/2026 | Chênh tháng 8 − tháng 7 |
| --- | ---: | ---: | ---: |
| **Activation** | **70%** | **80%** | **+10 điểm phần trăm (pp)** |
| **Early engagement** | **38%** | **57%** | **+19 pp** |
| **D28–D34 retention** | **22%** | **38%** | **+16 pp** |
| **User có ≥1 completed D28–D55** | **13%** | **23%** | **+10 pp** |
| **Completed orders** | 45 | 83 | **+38 đơn** |
| **Tổng GBV** | 50 triệu | 94 triệu | **+44 triệu VND** |
| **GBV/user đủ điều kiện** | **250.000 VND** | **470.000 VND** | **+220.000 VND/user (+88% tương đối)** |

Đến đây có thể khẳng định **các KPI tổng thể cùng tăng trong dữ liệu minh họa**. Nhưng vẫn **chưa thể** kết luận rằng “sản phẩm đã tăng engagement dẫn đến retention/value tốt hơn”.

## 9. Điều gì đổi giữa hai cohort ngoài hành vi?

Cơ cấu nguồn acquisition thay đổi rất mạnh:

| Cohort | Organic | Paid | Tổng |
| --- | ---: | ---: | ---: |
| 07/2026 | 40/200 = **20%** | 160/200 = **80%** | 100% |
| 08/2026 | 160/200 = **80%** | 40/200 = **20%** | 100% |

Organic có tỷ lệ tương tác/giữ chân và GBV/user cao hơn Paid trong cả hai kỳ. Khi cơ cấu chuyển từ đa số Paid sang đa số Organic, **chỉ số tổng thể có thể tăng dù hiệu quả trong cả hai phân khúc cùng giảm**.

Đây là tình huống điển hình của **composition effect**, có liên hệ với hiện tượng đảo chiều khi gộp nhóm thường gọi là **Simpson's paradox**. Nó nhắc rằng so sánh tổng thể có thể phản ánh **ai được đưa vào cohort**, không phải hành vi của một đối tượng tương đương đã cải thiện.

Kênh được chốt **tại signup** là một yếu tố phân khúc trước các outcome. Nếu phân khúc bằng “người đã mua sau khi dùng sản phẩm”, đó là một nhóm được xác định **sau kết quả** và có thể gây selection bias.

## 10. Kiểm tra từng phân khúc: cả engagement lẫn retention đều giảm

| Kênh | KPI | 07/2026 | 08/2026 | Chênh trong kênh |
| --- | --- | ---: | ---: | ---: |
| Organic | Activation | 36/40 = **90%** | 136/160 = **85%** | **−5 pp** |
| Organic | Engagement | 28/40 = **70%** | 104/160 = **65%** | **−5 pp** |
| Organic | Retention | 20/40 = **50%** | 72/160 = **45%** | **−5 pp** |
| Paid | Activation | 104/160 = **65%** | 24/40 = **60%** | **−5 pp** |
| Paid | Engagement | 48/160 = **30%** | 10/40 = **25%** | **−5 pp** |
| Paid | Retention | 24/160 = **15%** | 4/40 = **10%** | **−5 pp** |

**Bằng chứng mô tả quan trọng:** trong **mỗi kênh**, activation, engagement và retention đều **giảm 5 pp**, trong khi ở mức gộp chúng lần lượt **tăng 10 pp, 19 pp và 16 pp**.

Bởi vậy, khi hỏi “engagement tăng có đi cùng retention tốt hơn không?”, câu trả lời phải phân biệt:

- **Ở tổng thể:** có, trong bảng tháng 7 → tháng 8, chúng cùng tăng.
- **Với cơ cấu khách tương đương trong từng kênh:** không; ở cả Organic và Paid, cả hai đều giảm.
- **Có chứng minh một thay đổi tính năng gây giảm/tăng?** Không; đây là quan sát theo cohort, chưa random hóa và chưa kiểm soát hết các yếu tố khác.

## 11. Giá trị sử dụng cũng chịu ảnh hưởng của cơ cấu

GBV **trên mọi user hợp lệ** trong từng phân khúc:

| Kênh | 07/2026 | 08/2026 | Chênh |
| --- | ---: | ---: | ---: |
| Organic | 30 triệu / 40 = **750.000 VND/user** | 90 triệu / 160 = **562.500 VND/user** | **−187.500 VND (−25%)** |
| Paid | 20 triệu / 160 = **125.000 VND/user** | 4 triệu / 40 = **100.000 VND/user** | **−25.000 VND (−20%)** |
| **Tổng** | **250.000 VND/user** | **470.000 VND/user** | **+220.000 VND (+88%)** |

Một chỉ số giá trị khác, **completed orders/user**, cũng giảm theo từng kênh:

- Organic: \(25/40=0,625\) → \(80/160=0,50\) đơn/user.
- Paid: \(20/160=0,125\) → \(3/40=0,075\) đơn/user.
- Tổng: \(45/200=0,225\) → \(83/200=0,415\) đơn/user.

**Đừng nhầm đơn vị:** GBV/user là tổng tiền gộp chia **tất cả user**, không phải giá trị một đơn, doanh thu sau hoàn tiền hoặc lợi nhuận. Nó là **proxy cho giá trị sử dụng gắn với giao dịch**, cần đối chiếu margin, hủy, hoàn tiền và hỗ trợ nếu dùng cho quyết định kinh doanh.

Điểm quan sát **ngược chiều giữa mức gộp và trong kênh** tồn tại với cả tỷ lệ giữ chân và giá trị giao dịch, nên đây không đơn thuần là vấn đề tên KPI.
Điểm quan sát **ngược chiều giữa mức gộp và trong kênh** tồn tại với cả tỷ lệ giữ chân và giá trị giao dịch, nên đây không đơn thuần là vấn đề tên KPI.

## 12. Chuẩn hóa theo cơ cấu cố định: so “cùng một loại khách”

Để trả lời liệu hiệu quả có cải thiện **khi cơ cấu Organic/Paid không đổi**, ta chọn cơ cấu tham chiếu **tháng 7**:

\[
w^{ref}_{Organic}=0,20,\qquad
w^{ref}_{Paid}=0,80.
\]

Gọi \(r_{c,s}\) là tỷ lệ hoặc mức GBV/user của cohort \(c\), kênh \(s\). Chỉ số chuẩn hóa của cohort tháng 8 về cơ cấu tháng 7:

\[
\boxed{
M^{std}_{Aug\mid JulMix}
=\sum_s w^{ref}_s M_{Aug,s}.
}
\]

### 12.1. Tương tác sớm

\[
E^{std}_{Aug\mid JulMix}
=0,20(65\%)+0,80(25\%)
=\boxed{33\%}.
\]

Tháng 7 thực tế **38%**, nên nếu giữ mix cũ, **38% → 33%**, tức **−5 pp**, không phải +19 pp như tỷ lệ gộp.

### 12.2. Giữ chân D28–D34

\[
R^{std}_{Aug\mid JulMix}
=0,20(45\%)+0,80(10\%)
=\boxed{17\%}.
\]

Tháng 7 **22%** → **17%** theo cơ cấu cố định: **−5 pp**, khác hoàn toàn việc nhìn mức gộp **22% → 38%**.

### 12.3. Activation

\[
A^{std}_{Aug\mid JulMix}
=0,20(85\%)+0,80(60\%)
=\boxed{65\%}.
\]

So với tháng 7 **70%**, giảm **5 pp** dưới cơ cấu cố định.

### 12.4. Giá trị gộp trên mọi user

\[
\begin{aligned}
V^{std}_{Aug\mid JulMix}
&=0,20(562.500)+0,80(100.000)\\
&=\boxed{192.500\ \text{VND/user}}.
\end{aligned}
\]

Tháng 7 có **250.000 VND/user**, nên chỉ số chuẩn hóa tháng 8 thấp hơn **57.500 VND/user** (giảm **23%** so với 250.000).

### Tóm tắt chuẩn hóa

| KPI | Tháng 7 thực | Tháng 8 thực | Tháng 8 giữ cơ cấu tháng 7 |
| --- | ---: | ---: | ---: |
| Activation | 70% | **80%** | **65%** |
| Engagement | 38% | **57%** | **33%** |
| Retention | 22% | **38%** | **17%** |
| GBV/eligible user | 250.000 | **470.000** | **192.500 VND** |

**Diễn giải:** mức tăng gộp không còn khi chuẩn hóa về cùng cơ cấu kênh. Đây là bằng chứng mạnh rằng **thay đổi mix giải thích phần lớn câu chuyện mô tả**.

**Không được nói** “chuẩn hóa chứng minh tính năng làm giảm retention 5 pp”. Chuẩn hóa chỉ loại bỏ **một yếu tố cơ cấu đã quan sát** (kênh). Trong mỗi kênh vẫn có thể khác về giá thuê, loại tài sản, mùa, thiết bị, khu vực hoặc ý định người dùng.

## 13. Phân rã thay đổi: “mix effect” và “within-segment effect”

Chuẩn hóa theo một nhóm tham chiếu có thể hữu ích, nhưng đôi khi người quản lý muốn biết mức biến động quan sát đã được tạo thành từ hai phần nào. Với một metric tổng hợp bằng trung bình có trọng số:

\[
M_t=\sum_{s}w_{t,s}m_{t,s},\quad \sum_s w_{t,s}=1.
\]

Trong đó:

- \(w_{t,s}\): tỷ trọng user kênh \(s\) của kỳ \(t\).
- \(m_{t,s}\): tỷ lệ hoặc GBV/user của kênh \(s\) trong kỳ \(t\).
- \(t=0\) tháng 7, \(t=1\) tháng 8.

Dùng cách phân rã **đối xứng (Kitagawa/Shapley hai kỳ)**:

\[
\boxed{
M_1-M_0
=\underbrace{\sum_s(w_{1,s}-w_{0,s})
\frac{m_{1,s}+m_{0,s}}{2}}_{\mathrm{Mix}}
+\underbrace{\sum_s(m_{1,s}-m_{0,s})
\frac{w_{1,s}+w_{0,s}}{2}}_{\mathrm{Within}}.
}
\]

Đây là **đồng nhất thức số học**, không là ước lượng “tác động nhân quả của marketing” hay của một tính năng.

### Với retention

Tỷ trọng Organic tăng từ 0,2 → 0,8; Paid giảm 0,8 → 0,2.

\[
\begin{aligned}
\mathrm{Mix}_R
&=(0,8-0,2)\frac{0,50+0,45}{2}
 +(0,2-0,8)\frac{0,15+0,10}{2}\\
&=0,6(0,475)-0,6(0,125)
=\boxed{+0,21=+21\ \mathrm{pp}}.
\end{aligned}
\]

Within effect:

\[
\begin{aligned}
\mathrm{Within}_R
&=\frac{0,2+0,8}{2}(0,45-0,50)
+\frac{0,8+0,2}{2}(0,10-0,15)\\
&=0,5(-0,05)+0,5(-0,05)
=\boxed{-0,05=-5\ \mathrm{pp}}.
\end{aligned}
\]

Tổng:

\[
\boxed{+21\ \mathrm{pp}-5\ \mathrm{pp}=+16\ \mathrm{pp}},
\]

đúng bằng retention gộp **38%−22%**.

### Với engagement

\[
\mathrm{Mix}_E
=0,6\left[\frac{0,70+0,65}{2}
-\frac{0,30+0,25}{2}\right]
=\boxed{+24\ \mathrm{pp}},
\]

\[
\mathrm{Within}_E=0,5(-5\ \mathrm{pp})+0,5(-5\ \mathrm{pp})
=\boxed{-5\ \mathrm{pp}},
\]

\[
\boxed{\Delta E=+24-5=+19\ \mathrm{pp}}.
\]

### Với GBV/user

Số VND/user theo kênh là:

- Organic: **750.000 → 562.500**.
- Paid: **125.000 → 100.000**.

\[
\begin{aligned}
\mathrm{Mix}_V
&=0,6\left[\frac{750.000+562.500}{2}
-\frac{125.000+100.000}{2}\right]\\
&=\boxed{+326.250\ \text{VND/user}}.
\end{aligned}
\]

\[
\begin{aligned}
\mathrm{Within}_V
&=0,5(562.500-750.000)
+0,5(100.000-125.000)\\
&=\boxed{-106.250\ \text{VND/user}}.
\end{aligned}
\]

\[
\boxed{+326.250-106.250=+220.000\ \text{VND/user}},
\]

đúng mức tăng gộp của GBV/user.

| Metric | Mix effect | Within effect | Tổng chênh |
| --- | ---: | ---: | ---: |
| Activation | **+15 pp** | **−5 pp** | **+10 pp** |
| Engagement | **+24 pp** | **−5 pp** | **+19 pp** |
| Retention | **+21 pp** | **−5 pp** | **+16 pp** |
| GBV/user | **+326.250 VND** | **−106.250 VND** | **+220.000 VND** |

**Lưu ý:** `Within=-106.250 VND` ở phân rã đối xứng không mâu thuẫn với chênh **−57.500 VND** khi chuẩn hóa bằng **riêng cơ cấu tháng 7**. Hai cách dùng **bộ trọng số tham chiếu khác nhau** (trung bình trọng số hai kỳ so với trọng số tháng 7); không được trộn chúng trong cùng một phép cộng.

## 14. Simpson's paradox: vấn đề ở mức gộp, không phải phép tính sai

Ta có:

\[
\begin{array}{rcl}
\mathrm{Engagement}_{Jul}&=&38\%,\\
\mathrm{Engagement}_{Aug}&=&57\%,\\
\mathrm{Retention}_{Jul}&=&22\%,\\
\mathrm{Retention}_{Aug}&=&38\%.
\end{array}
\]

Hai KPI gộp **cùng tăng**. Nhưng từng kênh Organic và Paid đều **giảm 5 pp** ở cả hai KPI. Đây là một ví dụ đảo chiều do cơ cấu khi gộp nhóm.

**Không nên quy lỗi cho `GROUP BY` hoặc nói “số tổng thể sai”.** Tổng thể **đúng** cho cohort thực sự gồm nhiều Organic ở tháng 8. Vấn đề là **câu hỏi suy luận**: so hai cohort có cấu trúc khác nhau để đánh giá “cùng loại user có tương tác/retention tốt hơn” sẽ thiếu công bằng.

Cần làm rõ mục đích:

- Nếu hỏi **kết quả kinh doanh của cohort nhận được thực tế**: tỷ lệ gộp 57% và 38% rất đáng quan tâm.
- Nếu hỏi **chất lượng trải nghiệm sản phẩm có tốt hơn với cơ cấu khách như cũ không**: phải xem kết quả theo kênh hoặc chuẩn hóa.
- Nếu hỏi **tác động nhân quả của một tính năng**: chuẩn hóa chỉ là một bước, còn cần thiết kế nhận dạng phù hợp.

Thay đổi trong marketing acquisition có thể là quyết định có giá trị dù within-rate giảm; đó là câu hỏi tối ưu kênh/chi phí chuyển đổi khác, không được trộn với kết luận rằng tương tác do UX đã cải thiện.

## 15. Quan hệ ở cấp người dùng cần một bảng chéo khác

Từ **bốn dòng tổng hợp** ở mục 7, ta biết số engaged và số retained mỗi nhóm, nhưng **chưa biết bao nhiêu người vừa engaged sớm vừa retained muộn**. Không thể suy \(\Pr(R=1\mid E=1)\) chỉ từ hai tổng riêng.

Để kiểm tra liên hệ **ở cấp user**, cần bảng giao nhau. Đây là một **bảng tổng hợp bổ sung được giả định nhất quán** với chính bốn nhóm của ví dụ, không phải cohort mới:

| Cohort / kênh | Engaged & retained | Engaged & không retained | Không engaged & retained | Không engaged & không retained | Tổng |
| --- | ---: | ---: | ---: | ---: | ---: |
| **07 Organic** | **17** | **11** | **3** | **9** | **40** |
| **07 Paid** | **14** | **34** | **10** | **102** | **160** |
| **08 Organic** | **54** | **50** | **18** | **38** | **160** |
| **08 Paid** | **2** | **8** | **2** | **28** | **40** |
| **Tổng** | **87** | **103** | **33** | **177** | **400** |

Kiểm tra:

- Tổng engaged = \(87+103=\boxed{190}\).
- Tổng không engaged = \(33+177=\boxed{210}\).
- Tổng retained = \(87+33=\boxed{120}\).
- Tổng không retained = \(103+177=\boxed{280}\).
- Tổng cohort tháng 7 engaged \(17+11+14+34=76\), retained \(17+3+14+10=44\).
- Tổng tháng 8 engaged \(54+50+2+8=114\), retained \(54+18+2+2=76\).

Những phép tính này **khớp** số đã cho ở mục 7; chúng không tạo thêm 400 người.

## 16. Early engagement có đi cùng retention tốt hơn ở cấp user?

Với bảng chéo trên:

\[
\Pr(R=1\mid E=1)
=\frac{87}{190}
\approx\boxed{45,79\%},
\]

\[
\Pr(R=1\mid E=0)
=\frac{33}{210}
\approx\boxed{15,71\%}.
\]

Chênh lệch quan sát:

\[
\boxed{45,79\%-15,71\%\approx+30,08\ \mathrm{pp}}.
\]

**Diễn giải được:** trong 400 người dùng giả định, người có hoạt động meaningful ở ít nhất hai ngày của tuần đầu **có tỷ lệ quay lại D28–D34 cao hơn** người không đạt tiêu chí.

**Chưa được kết luận:** “Làm user tăng engagement sẽ gây tăng retention 30,08 pp”. Hai nhóm **không được random hóa theo engagement**. Người có nhu cầu thuê mạnh, có tài sản phù hợp, được chăm sóc tốt hoặc ít gặp lỗi cũng có thể vừa tương tác sớm vừa quay lại. Engagement có thể đóng vai trò **chỉ báo** của ý định, không nhất thiết là nguyên nhân.

### Vì sao quan hệ cấp user khác quan hệ cấp cohort?

- Mức gộp cohort: tháng có **engagement cao** cũng có **retention cao**.
- Mức cá nhân: **người engaged sớm** có retention cao hơn **người không engaged**.
- Mức phân khúc ổn định theo thời gian: **trong cả hai kênh**, engagement và retention đều **giảm qua tháng**.

Ba câu đều có thể đúng cùng lúc. Không được xem một kết quả ở **cấp gộp** như bằng chứng trực tiếp của quan hệ ở **cấp user**, hoặc ngược lại. Đây là vấn đề **ecological fallacy** và thay đổi cơ cấu.

### Maturity/selection vẫn quan trọng

Người không engaged phải được giữ trong mẫu số, kể cả người không mở app hoặc không mua. Nếu chỉ tính retention trên những user đã activation, bạn đã **điều kiện hóa theo hành vi đầu kỳ** và không còn đo retention của toàn cohort đăng ký.

## 17. “Tương tác trước, giữ chân sau” chưa đủ để nói nhân quả

Tách cửa sổ thời gian làm giảm **target leakage**, nhưng không tự khử:

- **Confounding bởi ý định:** người chuẩn bị thuê trong tháng tới thường chủ động tìm kiếm nhiều từ ngày đầu.
- **Giá thuê và nguồn cung:** khu vực có nhiều tài sản phù hợp có thể kích thích cả tìm kiếm và quay lại.
- **Channel mix:** Organic/Paid có mức nhu cầu và hành vi khác nhau.
- **Seasonality:** cuối tuần, kỳ nghỉ, thời điểm thanh toán, thay đổi thị trường.
- **Instrumentation:** thay đổi tên hoặc độ nhạy của event có thể làm engagement “tăng” mà hành vi thực không đổi.
- **Selection/collider bias:** chỉ nhìn user active hoặc “có khả năng gửi log” có thể tạo mối liên hệ giả.
- **Reverse causality gián tiếp:** dù outcome D28 xảy ra sau, **kế hoạch và ý định thuê từ đầu** có thể giải thích cả hai KPI.
- **Interference:** cung tài sản hữu hạn khiến hoạt động của người này ảnh hưởng khả năng hoàn tất của người khác.

**Một mô hình hồi quy có đủ biến nền đo trước t0** có thể làm so sánh có điều kiện rõ hơn, nhưng không thể bảo đảm đã kiểm hết confounder. Đừng gắn nhãn “causal lift” cho chênh retention giữa nhóm engaged và không engaged.

## 18. Kiểm tra cùng chiều qua nhiều cohort: không dùng tương quan với chỉ hai điểm

Nếu chỉ có **hai tháng** và hai KPI đều tăng, hệ số Pearson trên đúng hai cặp điểm khác nhau có thể đạt **+1 về mặt đại số**, bất kể tính bền vững. Điều đó **không phải bằng chứng mạnh** rằng engagement dự báo retention.

Một nghiên cứu đồng biến theo thời gian nên:

1. Dùng **nhiều cohort đã đủ maturity**, ví dụ nhiều tuần/tháng trong thời gian đủ dài.
2. Giữ định nghĩa KPI, event taxonomy, eligibility, timezone và nguồn nhất quán.
3. Đo **early engagement** cho từng cohort rồi so **retention/value tương lai** của đúng cohort ấy.
4. Chuẩn hóa hoặc phân tầng acquisition channel, thiết bị, vùng và các biến nền quan trọng.
5. Kiểm tra **mùa vụ, chiến dịch, giá, supply, app version, tracking coverage**.
6. Quan sát **n, khoảng tin cậy, phân phối, outliers** và tính ổn định theo thời gian.
7. Xem lag nào có nghĩa về hành vi — không thử mọi độ trễ đến khi tương quan đẹp.
8. Phân biệt kết quả **dự báo** trên dữ liệu ngoài mẫu với hiệu ứng nhân quả.

**Không lấy hai chuỗi theo calendar month** gồm “số lượt tương tác tháng 7” và “số user active tháng 8” rồi nói đó là retention cohort. Calendar activity phụ thuộc số người mới, người cũ, số ngày của tháng, exposure và mix.

## 19. Độ bất định: không bỏ qua n và sự phân tán của tiền

Với retention tổng:

\[
\hat p_{Jul}=44/200=0,22,\quad
\hat p_{Aug}=76/200=0,38,\quad
\hat\Delta=+0,16.
\]

Nếu **tạm giả định** hai cohort là các mẫu độc lập của Bernoulli user-level, sai số chuẩn **không điều chỉnh cơ cấu**:

\[
SE(\hat\Delta)\approx
\sqrt{\frac{0,22(0,78)}{200}
+\frac{0,38(0,62)}{200}}
\approx\boxed{0,0451}.
\]

Một Wald CI hai phía 95% minh họa:

\[
0,16\pm1,96(0,0451)
\approx \boxed{[+7,16;\ +24,84]\ \mathrm{pp}}.
\]

**Khoảng này chỉ mô tả sampling uncertainty của chênh retention gộp theo giả định đơn giản.** Nó **không điều chỉnh channel mix**, không phản ánh sai lệch tracking, dependence, lựa chọn cohort, confounding hay biến động kinh doanh. CI loại trừ 0 **không chứng minh UX làm tăng retention**, vì hai cohort khác nhau về thành phần.

Với **GBV/user**, bốn tổng GBV **không cung cấp phương sai cấp user**. Không được tự tạo CI cho +220.000 VND chỉ từ totals và n. Cần user-level GBV (bao gồm **nhiều số 0** và đuôi giá trị cao) để dùng bootstrap cấp user hoặc phương pháp thống kê phù hợp.

Nếu user được random theo vùng/cửa hàng hoặc tác động supply gây phụ thuộc theo cụm, tính bất định theo user độc lập có thể quá lạc quan.
Nếu user được random theo vùng/cửa hàng hoặc tác động supply gây phụ thuộc theo cụm, tính bất định theo user độc lập có thể quá lạc quan.

## 20. Python/pandas: tái lập số học của bốn nhóm

Code sau **tự chứa**, dùng chính bảng giả định 400 user. Nó tính cohort KPI từ tổng nhóm, tránh lỗi **trung bình của tỷ lệ các nhóm mà bỏ trọng số user**.

~~~python
import numpy as np
import pandas as pd

cells = [
    # cohort, channel, users, activated, engaged,
    # retained, users_with_value, completed_orders, total_gbv_vnd
    ("2026-07", "Organic", 40, 36, 28, 20, 14, 25, 30_000_000),
    ("2026-07", "Paid",   160, 104, 48, 24, 12, 20, 20_000_000),
    ("2026-08", "Organic", 160, 136, 104, 72, 44, 80, 90_000_000),
    ("2026-08", "Paid",    40, 24, 10, 4, 2, 3, 4_000_000),
]
cols = [
    "cohort", "channel", "users", "activated", "engaged",
    "retained", "users_with_value", "completed_orders", "gbv_vnd"
]
df = pd.DataFrame(cells, columns=cols)

assert len(df) == 4
assert not df.duplicated(["cohort", "channel"]).any()
assert (df["users"] > 0).all()
assert (df["engaged"] <= df["activated"]).all()
assert (df["activated"] <= df["users"]).all()
assert (df["retained"] <= df["users"]).all()
assert (df["users_with_value"] <= df["users"]).all()
assert (df["completed_orders"] >= df["users_with_value"]).all()

# Mẫu số chung: mọi user đủ điều kiện.
counts = [
    "users", "activated", "engaged", "retained",
    "users_with_value", "completed_orders", "gbv_vnd"
]
cohorts = (
    df.groupby("cohort", as_index=False)[counts]
      .sum()
      .sort_values("cohort")
      .set_index("cohort")
)

for col in ["activated", "engaged", "retained", "users_with_value"]:
    cohorts[col + "_rate"] = cohorts[col] / cohorts["users"]
cohorts["gbv_per_user_vnd"] = (
    cohorts["gbv_vnd"] / cohorts["users"]
)
cohorts["orders_per_user"] = (
    cohorts["completed_orders"] / cohorts["users"]
)

assert cohorts.loc["2026-07", "users"] == 200
assert cohorts.loc["2026-08", "users"] == 200
assert cohorts.loc["2026-07", "engaged"] == 76
assert cohorts.loc["2026-08", "engaged"] == 114
assert cohorts.loc["2026-07", "retained"] == 44
assert cohorts.loc["2026-08", "retained"] == 76
assert cohorts.loc["2026-07", "gbv_vnd"] == 50_000_000
assert cohorts.loc["2026-08", "gbv_vnd"] == 94_000_000
assert np.isclose(
    cohorts.loc["2026-07", "gbv_per_user_vnd"], 250_000
)
assert np.isclose(
    cohorts.loc["2026-08", "gbv_per_user_vnd"], 470_000
)

print("Cohort KPIs:")
print(cohorts)
~~~

### Đọc kết quả đúng grain

`cohorts["engaged_rate"]` là \(\sum \mathrm{engaged}/\sum N\), **không phải** trung bình không trọng số của tỷ lệ Organic và Paid.

Ví dụ tháng 7: nếu lấy \((70\%+30\%)/2=50\%\), kết quả **sai** so với tỷ lệ gộp 38%, vì Organic chỉ có 40 user nhưng Paid có 160 user.

**Code tổng hợp không tạo dữ liệu user cấp sự kiện**. Nó dùng số liệu đã tính đúng grain từ các nhóm. Để kiểm chứng nguồn, vẫn cần pipeline canonical event, completed order, eligibility và maturity riêng.

## 21. Python: chuẩn hóa và phân rã đúng cùng một bảng

Chạy tiếp sau `df` của mục 20:

~~~python
by = df.set_index(["cohort", "channel"]).sort_index()
july = by.loc["2026-07"].sort_index()
aug = by.loc["2026-08"].sort_index()

# Thứ tự channel của hai tháng phải giống nhau.
assert list(july.index) == ["Organic", "Paid"]
assert list(aug.index) == ["Organic", "Paid"]

w0 = july["users"] / july["users"].sum()
w1 = aug["users"] / aug["users"].sum()
assert np.isclose(w0.loc["Organic"], 0.20)
assert np.isclose(w1.loc["Organic"], 0.80)

def summarize_change(metric_count):
    # Với tỷ lệ: count/user. Với GBV: VND/user.
    m0 = july[metric_count] / july["users"]
    m1 = aug[metric_count] / aug["users"]

    old_actual = float((w0 * m0).sum())
    new_actual = float((w1 * m1).sum())
    new_fixed_old_mix = float((w0 * m1).sum())

    # Phân rã đối xứng, không phải causal attribution.
    mix_effect = float(
        ((w1 - w0) * (m1 + m0) / 2).sum()
    )
    within_effect = float(
        ((m1 - m0) * (w1 + w0) / 2).sum()
    )
    assert np.isclose(
        new_actual - old_actual, mix_effect + within_effect
    )
    return {
        "old": old_actual,
        "new": new_actual,
        "new_at_old_mix": new_fixed_old_mix,
        "delta": new_actual - old_actual,
        "mix_effect": mix_effect,
        "within_effect": within_effect,
    }

a = summarize_change("activated")
e = summarize_change("engaged")
r = summarize_change("retained")
v = summarize_change("gbv_vnd")

assert np.isclose(a["old"], 0.70)
assert np.isclose(a["new"], 0.80)
assert np.isclose(a["new_at_old_mix"], 0.65)

assert np.isclose(e["old"], 0.38)
assert np.isclose(e["new"], 0.57)
assert np.isclose(e["new_at_old_mix"], 0.33)
assert np.isclose(e["mix_effect"], 0.24)
assert np.isclose(e["within_effect"], -0.05)

assert np.isclose(r["old"], 0.22)
assert np.isclose(r["new"], 0.38)
assert np.isclose(r["new_at_old_mix"], 0.17)
assert np.isclose(r["mix_effect"], 0.21)
assert np.isclose(r["within_effect"], -0.05)

assert np.isclose(v["old"], 250_000)
assert np.isclose(v["new"], 470_000)
assert np.isclose(v["new_at_old_mix"], 192_500)
assert np.isclose(v["mix_effect"], 326_250)
assert np.isclose(v["within_effect"], -106_250)

for label, result in [
    ("activation", a), ("engagement", e),
    ("retention", r), ("gbv_per_user", v),
]:
    print(label, result)
~~~

**Tại sao phải giữ nguyên dấu?** \(\Delta=\mathrm{Aug}-\mathrm{Jul}\). Trong ví dụ, mix effect **dương**, within effect **âm**. Nếu chỉ báo “lift 19 pp” mà không cho người đọc thấy hai thành phần, người ra quyết định rất dễ đánh đồng tăng chất lượng sản phẩm với tăng tỷ trọng khách Organic.

## 22. Python: kiểm tra quan hệ giữa early engagement và retention cấp user

Đây là phép đối soát bảng chéo ở mục 15, **không phải dữ liệu log cá nhân**; những ô tổng hợp đã được giả định nhất quán với bốn nhóm.

~~~python
joint = pd.DataFrame([
    # cohort, channel, both, engaged_only, retained_only, neither
    ("2026-07", "Organic", 17, 11, 3, 9),
    ("2026-07", "Paid",    14, 34, 10, 102),
    ("2026-08", "Organic", 54, 50, 18, 38),
    ("2026-08", "Paid",     2, 8, 2, 28),
], columns=[
    "cohort", "channel", "both",
    "engaged_only", "retained_only", "neither"
])

joint["users"] = joint[
    ["both", "engaged_only", "retained_only", "neither"]
].sum(axis=1)
joint["engaged"] = joint["both"] + joint["engaged_only"]
joint["retained"] = joint["both"] + joint["retained_only"]

check = joint.merge(
    df[["cohort", "channel", "users", "engaged", "retained"]],
    how="inner",
    on=["cohort", "channel"],
    validate="one_to_one",
    suffixes=("_joint", "_base"),
)
assert len(check) == 4
for key in ["users", "engaged", "retained"]:
    assert (check[key + "_joint"] == check[key + "_base"]).all()

both = int(joint["both"].sum())
e_only = int(joint["engaged_only"].sum())
r_only = int(joint["retained_only"].sum())
neither = int(joint["neither"].sum())

assert (both, e_only, r_only, neither) == (87, 103, 33, 177)

p_r_given_e = both / (both + e_only)
p_r_given_not_e = r_only / (r_only + neither)
association_pp = 100 * (p_r_given_e - p_r_given_not_e)

assert np.isclose(p_r_given_e, 87 / 190)
assert np.isclose(p_r_given_not_e, 33 / 210)
assert 30 < association_pp < 30.1

print("Retention among early engaged:", 100 * p_r_given_e, "%")
print("Retention among not early engaged:", 100 * p_r_given_not_e, "%")
print("Observational association:", association_pp, "pp")
~~~

**Phải ghi nhãn “observational association”.** Đừng biến `association_pp` thành `treatment_effect_pp`, đừng đưa “+30 pp” vào kế hoạch rollout như tác động dự kiến của một thông báo đẩy.

Nếu muốn khoảng bất định cho chênh retention giữa hai nhóm engagement, cần xem cấu trúc sampling/selection; **độ chính xác không loại bỏ confounding**.

## 23. R: đối soát tổng, cơ cấu và biến động đối xứng

Đoạn base R tự chứa, dùng **cùng bốn dòng** và không cần file ngoài:

~~~r
d <- data.frame(
  cohort = c("2026-07","2026-07","2026-08","2026-08"),
  channel = c("Organic","Paid","Organic","Paid"),
  users = c(40, 160, 160, 40),
  activated = c(36, 104, 136, 24),
  engaged = c(28, 48, 104, 10),
  retained = c(20, 24, 72, 4),
  users_with_value = c(14, 12, 44, 2),
  completed_orders = c(25, 20, 80, 3),
  gbv_vnd = c(30000000, 20000000, 90000000, 4000000)
)

stopifnot(
  nrow(d) == 4L,
  all(d$users > 0),
  all(d$engaged <= d$activated),
  all(d$activated <= d$users),
  all(d$retained <= d$users),
  all(d$completed_orders >= d$users_with_value)
)

sum_cols <- c(
  "users", "activated", "engaged", "retained",
  "users_with_value", "completed_orders", "gbv_vnd"
)
cohort <- aggregate(
  d[sum_cols],
  by = list(cohort = d$cohort),
  FUN = sum
)
cohort <- cohort[order(cohort$cohort), ]
cohort$activation_rate <- cohort$activated / cohort$users
cohort$engagement_rate <- cohort$engaged / cohort$users
cohort$retention_rate <- cohort$retained / cohort$users
cohort$gbv_per_user_vnd <- cohort$gbv_vnd / cohort$users

stopifnot(
  identical(as.numeric(cohort$users), c(200, 200)),
  isTRUE(all.equal(cohort$engagement_rate, c(0.38, 0.57))),
  isTRUE(all.equal(cohort$retention_rate, c(0.22, 0.38))),
  isTRUE(all.equal(cohort$gbv_per_user_vnd, c(250000, 470000)))
)

decompose <- function(metric_name) {
  a <- d[d$cohort == "2026-07", ]
  b <- d[d$cohort == "2026-08", ]
  a <- a[match(c("Organic", "Paid"), a$channel), ]
  b <- b[match(c("Organic", "Paid"), b$channel), ]

  w0 <- a$users / sum(a$users)
  w1 <- b$users / sum(b$users)
  m0 <- a[[metric_name]] / a$users
  m1 <- b[[metric_name]] / b$users

  old <- sum(w0 * m0)
  new <- sum(w1 * m1)
  new_fixed_mix <- sum(w0 * m1)
  mix <- sum((w1 - w0) * (m1 + m0) / 2)
  within <- sum((m1 - m0) * (w1 + w0) / 2)

  stopifnot(isTRUE(all.equal(new - old, mix + within)))
  c(
    old = old, new = new, fixed_old_mix = new_fixed_mix,
    delta = new - old, mix = mix, within = within
  )
}

engagement <- decompose("engaged")
retention <- decompose("retained")
value <- decompose("gbv_vnd")

stopifnot(
  isTRUE(all.equal(engagement["fixed_old_mix"], 0.33)),
  isTRUE(all.equal(engagement["mix"], 0.24)),
  isTRUE(all.equal(retention["fixed_old_mix"], 0.17)),
  isTRUE(all.equal(retention["mix"], 0.21)),
  isTRUE(all.equal(value["fixed_old_mix"], 192500)),
  isTRUE(all.equal(value["within"], -106250))
)

print(cohort)
print(engagement)
print(retention)
print(value)
~~~

**Đối chiếu Python/R:** khi cả hai dùng đúng **mẫu số user**, cùng thứ tự kênh và công thức phân rã, kết quả phải khớp trong sai số làm tròn. Nếu khác, kiểm tra nhầm **trung bình nhóm không trọng số**, dấu \(\Delta\), hoặc đã đổi `GBV/user` thành `GBV/buyer`.

## 24. SQL: dựng bảng một hàng/user, đo ba cửa sổ đúng thời gian

Trong hệ thống giả định, ta có ba bảng đã chuẩn hóa:

- `users_first_signup(user_id, signup_at, acquisition_channel_at_signup, is_test)`: **một hàng/user**, signup đầu hợp lệ, kênh đo **trước hành vi outcome**.
- `canonical_product_events(event_id, user_id, event_name, event_at)`: sự kiện logic đã **khử retry/xung đột** và có dữ liệu đầy đủ tới `as_of`.
- `canonical_completed_orders(order_id, user_id, completed_at, gbv_vnd)`: một hàng/đơn COMPLETED hợp lệ, VND, không trùng trạng thái.

**Ví dụ PostgreSQL** dưới đây mô tả phép đo. Nó không khẳng định các bảng này đã tồn tại trong một hệ thống thực. Trước khi chạy, phải kiểm tra điều kiện **đủ 56 ngày + ingestion lag cho toàn cohort**, không chỉ cắt bỏ những user chưa mature để lấy mẫu số đẹp.

~~~sql
WITH bounds AS (
    SELECT
        TIMESTAMPTZ '2026-07-01 00:00:00+07' AS first_signup,
        TIMESTAMPTZ '2026-09-01 00:00:00+07' AS last_signup,
        TIMESTAMPTZ '2026-11-01 12:00:00+07' AS as_of
),
frame AS (
    SELECT
        u.user_id,
        u.signup_at,
        TO_CHAR(
            u.signup_at AT TIME ZONE 'Asia/Ho_Chi_Minh',
            'YYYY-MM'
        ) AS cohort,
        u.acquisition_channel_at_signup AS channel
    FROM users_first_signup AS u
    CROSS JOIN bounds AS b
    WHERE u.signup_at >= b.first_signup
      AND u.signup_at < b.last_signup
      AND u.is_test = FALSE
      AND u.acquisition_channel_at_signup IN ('Organic', 'Paid')
      -- Guard: không đếm user chưa đủ cửa sổ/độ trễ nguồn.
      AND u.signup_at + INTERVAL '56 days'
                      + INTERVAL '48 hours' <= b.as_of
),
per_user AS (
    SELECT
        u.user_id, u.cohort, u.channel,
        COALESCE(early.active_days, 0) AS early_active_days,
        COALESCE(later.later_events, 0) AS later_events,
        COALESCE(orders.completed_orders, 0) AS completed_orders,
        COALESCE(orders.gbv_vnd, 0) AS gbv_vnd
    FROM frame AS u
    LEFT JOIN LATERAL (
        SELECT
            COUNT(DISTINCT FLOOR(
                EXTRACT(EPOCH FROM (e.event_at - u.signup_at))
                / 86400.0
            )) AS active_days
        FROM canonical_product_events AS e
        WHERE e.user_id = u.user_id
          AND e.event_name IN (
              'qualified_listing_viewed', 'booking_started'
          )
          AND e.event_at >= u.signup_at
          AND e.event_at < u.signup_at + INTERVAL '7 days'
    ) AS early ON TRUE
    LEFT JOIN LATERAL (
        SELECT COUNT(*) AS later_events
        FROM canonical_product_events AS e
        WHERE e.user_id = u.user_id
          AND e.event_name IN (
              'qualified_listing_viewed', 'booking_started'
          )
          AND e.event_at >= u.signup_at + INTERVAL '28 days'
          AND e.event_at < u.signup_at + INTERVAL '35 days'
    ) AS later ON TRUE
    LEFT JOIN LATERAL (
        SELECT
            COUNT(*) AS completed_orders,
            COALESCE(SUM(o.gbv_vnd), 0) AS gbv_vnd
        FROM canonical_completed_orders AS o
        WHERE o.user_id = u.user_id
          AND o.completed_at >= u.signup_at + INTERVAL '28 days'
          AND o.completed_at < u.signup_at + INTERVAL '56 days'
    ) AS orders ON TRUE
)
SELECT
    cohort,
    channel,
    COUNT(*) AS users_n,
    SUM(CASE WHEN early_active_days >= 1 THEN 1 ELSE 0 END)
        AS activated_n,
    SUM(CASE WHEN early_active_days >= 2 THEN 1 ELSE 0 END)
        AS engaged_n,
    SUM(CASE WHEN later_events >= 1 THEN 1 ELSE 0 END)
        AS retained_n,
    SUM(CASE WHEN completed_orders >= 1 THEN 1 ELSE 0 END)
        AS users_with_value_n,
    SUM(completed_orders) AS completed_orders_n,
    SUM(gbv_vnd) AS gbv_vnd_total,
    ROUND(SUM(gbv_vnd)::numeric / NULLIF(COUNT(*), 0), 2)
        AS gbv_per_user_vnd
FROM per_user
GROUP BY cohort, channel
ORDER BY cohort, channel;
~~~

### Phải kiểm tra những gì trước khi tin kết quả SQL?

1. `users_first_signup` thật sự **một hàng/user**, không có đăng ký trùng hoặc bot/test không được lọc.
2. Acquisition channel đã gắn ở **t0**, không bị thay bởi last-touch sau khi mua.
3. `canonical_product_events` khử retry theo event ID và xử lý late arrivals; không đếm SDK resend.
4. `canonical_completed_orders` là **một order hợp lệ**, đúng trạng thái/amount/currency và không duplicate do joins.
5. Cùng timezone và timestamp **tuyệt đối**; `relative_day` tính bằng 24 giờ kể từ t0 theo protocol, không phải theo tên ngày lịch.
6. Khoảng thời gian `[start,end)` và mốc 7/28/35/56 ngày khớp với định nghĩa nghiệp vụ.
7. `COALESCE(...,0)` chỉ được dùng khi **đã xác nhận event/order source hoàn chỉnh**; thiếu vì pipeline lỗi không tự bằng 0.
8. Mọi người trong cohort phải đủ **56 ngày + 48 giờ**: nếu có user chưa đủ, truy vấn trên đã **loại họ** và có thể tạo **partial-cohort bias**. Đúng cách là **QA số lượng user trước/sau maturity**, rồi chỉ công bố cohort hoàn chỉnh; không gọi phần còn lại là toàn cohort.
9. Thời gian **hoàn tất đơn** dùng cho value window. Nếu muốn tính theo `order_created_at`, đó là một metric **khác** và cần đổi protocol.
10. Với đơn hoàn thành có hoàn tiền hoặc phí bổ sung, phải làm rõ `gbv_vnd` là gross, net hay điều chỉnh theo kỳ trước khi báo cáo business value.

**Điểm mấu chốt:** dùng user frame làm bảng gốc và **LEFT JOIN LATERAL** giữ cả những user **không có event hoặc đơn**. Nếu bắt đầu từ bảng completed orders rồi `INNER JOIN` người dùng, bạn sẽ đánh rơi các user có \(V_i=0\) và làm GBV/user bị thổi phồng.
**Điểm mấu chốt:** dùng user frame làm bảng gốc và **LEFT JOIN LATERAL** giữ cả những user **không có event hoặc đơn**. Nếu bắt đầu từ bảng completed orders rồi `INNER JOIN` người dùng, bạn sẽ đánh rơi các user có \(V_i=0\) và làm GBV/user bị thổi phồng.

## 25. Đọc funnel theo cohort mà không thay mẫu số một cách vô tình

Một bảng kiểu “signup → activation → engagement → retention → value” dễ khiến người xem tưởng có một funnel tuyến tính mà mọi bước đều là **tập con của bước trước**.

Trong bài:

- **Early engaged là tập con của activated**, vì cả hai cùng đo hành động meaningful ở D0–D6.
- **Retained D28–D34 không buộc phải là tập con của engaged D0–D6**; người ít hoạt động tuần đầu vẫn có thể quay lại về sau.
- **Có GBV D28–D55 không buộc phải là tập con của retained D28–D34**, vì có người có giao dịch sau D34 nhưng không phát sinh meaningful event trong riêng D28–D34.
- **Completed orders không cùng grain với users**, nên có thể nhiều đơn cho một người.

Vì vậy, khi báo cáo:

| Chỉ số | Mẫu số | Ý nghĩa |
| --- | --- | --- |
| Activation rate | User đăng ký mới hợp lệ | Xác suất có ≥1 hành động meaningful D0–D6 |
| Early engagement rate | **Cùng tập user hợp lệ** | Xác suất có meaningful activity ở ≥2 ngày tương đối |
| D28–D34 retention | **Cùng tập user hợp lệ** | Xác suất quay lại ở tuần thứ năm |
| Users with value rate | **Cùng tập user hợp lệ** | Xác suất có ≥1 completed D28–D55 |
| GBV/user | **Cùng tập user hợp lệ** | Giá trị gộp trung bình, gồm cả giá trị 0 |

Các tỷ lệ điều kiện như:

\[
\Pr(R=1\mid A=1),\quad
\Pr(R=1\mid E=1),\quad
E[V\mid V>0]
\]

có thể là **chỉ số bổ sung**, nhưng phải đặt nhãn **“trong những người đã…”**, và **không thay** tỷ lệ ITT/cohort toàn bộ khi đánh giá chất lượng thu hút và sử dụng sản phẩm.

Ví dụ: “GBV trên người mua” có thể tăng dù tổng GBV/user giảm nếu chỉ còn một số rất ít người đặt đơn lớn. Đây là lý do phải báo cả **tỷ lệ có giá trị** và **giá trị trên mọi người được quan sát**.

## 26. Đừng nhầm tín hiệu đếm event với thay đổi hành vi thật

Engagement là KPI dễ bị ảnh hưởng bởi thay đổi tracking và cách đặt tên event:

- SDK gửi lại `qualified_listing_viewed` khi mất mạng: raw event tăng nhưng logical event không tăng.
- Một lần vuốt qua danh sách tạo nhiều `listing_viewed` do lazy loading: sự kiện tăng mà nhu cầu không đổi.
- UX mới tự động mở trang gợi ý: page view tăng mà user chưa thật sự chủ động tương tác.
- `booking_started` được gọi từ nhiều màn hình sau update nhưng schema version cũ/mới không tương đương.
- Timezone parser đổi khiến một hành động được phân sang ngày tương đối khác.
- Một thiết bị đổi `anonymous_id`/user ID làm người dùng bị đếm trùng.
- Một chiến dịch notification làm `app_opened` tăng nhưng không có thêm completed booking hoặc giữ chân.

### Cổng QA tối thiểu

1. Chốt **event taxonomy** và cách ghi `event_at` cho hành động meaningful.
2. Khử retry theo `event_id`; audit `producer_id`, payload conflict, late arrivals.
3. Loại bot/test bằng tiêu chí được xác định và version hóa trước phân tích.
4. Kiểm tra **một signup đầu tiên/user** và identity stitching không tạo nhiều cohort cho cùng người.
5. So tracking coverage theo `app_version`, OS, acquisition channel và tháng.
6. Phân biệt các user **không tạo event** với **event log bị thiếu nguồn**; không gán 0 khi pipeline lỗi.
7. Đối soát orders với dữ liệu giao dịch nghiệp vụ, refunds và currency.
8. Chốt `data_as_of` và kiểm tra tất cả cửa sổ mature, gồm độ trễ sự kiện.
9. Xác định thời điểm đổi taxonomy/schema; nếu hai cohort bị đo bằng định nghĩa khác nhau, không so trực tiếp.
10. Báo số user bị loại, số event conflict, số order bị điều chỉnh và ảnh hưởng tới KPI.

**Tăng số lần bấm không nhất thiết tốt.** Nếu người dùng phải nhấn nút đặt thuê nhiều lần vì lỗi giao diện, activity có thể tăng cùng lúc **trải nghiệm xấu hơn**. Engagement phải gắn với **hành động có ý nghĩa**, không phải tối đa hóa traffic event.

## 27. Suy luận thống kê trong từng nhóm: tỷ lệ giảm 5 pp còn bất định

Hai bảng nhỏ trong dữ liệu giả định có nhóm chỉ **40 user**. Mức giảm 5 pp theo điểm ước lượng không có nghĩa chắc chắn tỷ lệ thật giảm ở quần thể.

Chẳng hạn Organic retention:

\[
\hat p_{Jul}=20/40=50\%,\quad
\hat p_{Aug}=72/160=45\%,\quad
\hat\Delta=-5\ \mathrm{pp}.
\]

Với giả định lấy mẫu độc lập và dùng xấp xỉ Wald:

\[
SE=\sqrt{\frac{0,50(0,50)}{40}
+\frac{0,45(0,55)}{160}}
\approx0,0883.
\]

Khoảng xấp xỉ hai phía 95%:

\[
-0,05\pm1,96(0,0883)
\approx\boxed{[-22,3;\ +12,3]\ \mathrm{pp}}.
\]

Khoảng rất rộng và chứa 0, cho thấy **không đủ độ chính xác để khẳng định suy giảm thật 5 pp** chỉ từ hai nhóm Organic này. Paid cũng có nhóm 40 user nên cần thận trọng.

Hai thông điệp có thể cùng đúng:

- **Số quan sát trong bảng:** within-channel rate tháng 8 thấp hơn tháng 7.
- **Suy luận quần thể:** còn bất định cao; chưa chắc hiệu ứng nền trong kênh thật sự âm.

Tương tự, phân rã mix/within là **tách số liệu quan sát**, không giải quyết mọi sai số lấy mẫu hay confounding. Để kết luận sản phẩm tốt/xấu hơn, cần dữ liệu, thiết kế và độ chính xác tương ứng.

## 28. Từ liên hệ dự báo đến bằng chứng nhân quả: nên dùng thiết kế nào?

Tùy quyết định cần hỗ trợ, chọn phương pháp khác nhau.

| Câu hỏi | Bằng chứng phù hợp | Giới hạn |
| --- | --- | --- |
| Cohort nào có early engagement/retention tốt? | Tỷ lệ theo cohort và phân khúc | Mô tả, chịu ảnh hưởng mix |
| Engagement sớm có dự báo retention muộn? | User-level models, train/test theo thời gian | Association/prediction, có confounding |
| Thay đổi UX có tăng engagement? | A/B random hóa UX, ITT trên event meaningful | Cần guardrails và tracking tin cậy |
| Thay đổi UX có làm retention/value tốt hơn? | A/B với follow-up đủ 56 ngày, ITT trên R và V | Cần power, maturity, không suy từ proxy |
| Chính engagement gây retention tăng bao nhiêu? | Mediation/IV/experiments chuyên biệt với giả định nhận dạng | Không tự suy từ A/B có tăng cả hai |
| Đổi kênh Organic/Paid có làm tăng giá trị ròng? | Thử nghiệm kênh/incrementality, CAC + margin + cannibalization | Attribution marketing có thể sai lệch |

### Mô hình dự báo có kiểm soát điều kiện

Một kế hoạch **dự báo**, không tự coi là nhân quả, có thể:

\[
\mathrm{logit}\Pr(R_i=1)
=\alpha+\beta E_i+\gamma^\top X_i,
\]

trong đó \(X_i\) gồm các biến **biết được tại hoặc trước t0**: kênh acquisition, khu vực, thiết bị, nhóm nhu cầu được xác định hợp lệ, cohort thời gian.

Để tránh leakage khi làm dự báo tại **ngày 7**, chỉ đưa vào mô hình những đặc trưng sẵn có **đến ngày 7**; nhãn R đo ở D28–D34. Chia train/test **theo thời gian hoặc cohort** để đánh giá hiệu năng ngoài mẫu và calibration. Không chọn người có outcome trước rồi mô phỏng “dự đoán ngày 7”.

Hệ số \(\beta\) không tự là tác động của việc ép user engaged. Một mô hình dự báo tốt có thể phân nhóm người có ý định cao, nhưng chưa trả lời “gửi thêm push có giữ chân tốt hơn không?”.

## 29. Thiết kế A/B để kiểm tra một thay đổi thật của sản phẩm

Giả sử đội sản phẩm muốn thử một hướng dẫn tìm tài sản phù hợp trong tuần đầu (gọi là **B**), so với onboarding hiện tại **A**.

Một protocol minh họa:

1. **Đơn vị random:** `user_id` đủ điều kiện tại signup; sticky assignment A/B 1:1.
2. **Quần thể:** user mới hợp lệ; phân tầng hoặc kiểm tra cân bằng theo kênh Organic/Paid.
3. **Treatment:** có/không hiển thị hướng dẫn tại thời điểm được thiết kế; log assignment và exposure riêng.
4. **Primary outcome:** chọn **D28–D34 retention** hoặc **GBV/user D28–D55** theo quyết định kinh doanh; nếu có nhiều primary phải xử lý multiplicity.
5. **Secondary diagnostic:** activation, early engagement D0–D6, time-to-first-value.
6. **Guardrails:** lỗi đặt thuê, tỷ lệ hủy, số liên hệ hỗ trợ/user, thời gian tải, sự cố riêng tư.
7. **Lịch:** cố định tuyển mẫu và chờ outcome của **mọi user đủ 56 ngày** cộng độ trễ nguồn; không nhìn p ở ngày 7 rồi dừng efficacy.
8. **Phân tích chính:** **ITT theo assignment**, giữ user không mở hướng dẫn, không tương tác và không có đơn trong mẫu số.
9. **Phân khúc:** xác định trước Organic/Paid, new/returning theo eligibility, khu vực và cơ chế cân bằng; phân biệt exploratory.
10. **Quyết định:** xem **effect size, CI, KPI bảo vệ và giá trị ròng**, không chỉ p của engagement.

### Cái gì được kết luận nếu B tăng cả engagement và retention?

Nếu randomization hợp lệ và phân tích theo plan, có thể nói **phân bổ UX B gây thay đổi** engagement và retention (mỗi kết quả theo estimand/kiểm định của nó) trong quần thể thử nghiệm.

**Chưa được tự nói:** toàn bộ cải thiện retention **được trung gian hóa bởi engagement**. UX B có thể đồng thời làm thông tin sản phẩm rõ hơn, giảm lỗi, tăng niềm tin hoặc ảnh hưởng các kênh khác. Ước lượng mediation cần giả định và thiết kế riêng; nhóm “đã engaged” vẫn là một nhóm hậu random.

Nếu muốn chứng minh một hành vi thật là cơ chế nhân quả, có thể xem **randomized encouragement**, thiết kế yếu tố hoặc phương pháp trung gian với các giả định nhận dạng được trình bày; không mặc định công cụ thử nào cũng đáp ứng điều kiện IV/exclusion.

## 30. Khi giữ chân và GBV cùng tăng, vẫn phải đánh giá giá trị ròng

Ngay cả nếu một thí nghiệm thật cho thấy B tăng tỷ lệ retained và GBV/user:

- GBV có thể tăng do **giá thuê cao hơn**, không phải nhiều giao dịch có ích hơn.
- Lợi nhuận biên có thể thấp nếu có discount, hoàn tiền hoặc chi phí đối tác.
- Tăng đơn có thể làm **nguồn cung tài sản thiếu**, tạo tác động chéo khi rollout toàn bộ.
- Chi phí hỗ trợ có thể tăng mạnh ở nhóm đơn giá trị cao.
- Một nhóm user mới có thể không đại diện cho kỳ tiếp theo hoặc phân khúc khác.
- Một đuôi đơn giá trị rất lớn có thể làm **GBV/user trung bình** dao động; nên báo percentiles, top-tail share và phân tích nhạy cảm.

Để quyết định, nên báo tối thiểu:

\[
\mathrm{ExpectedContributionPerUser}
=\mathrm{GBVPerUser}\times\mathrm{take\_rate}
-\mathrm{variable\ costs\ per\ user}
\]

**chỉ khi** take rate và chi phí đã được xác minh cùng kỳ, có xử lý fee/refund và double counting. Không lấy GBV làm lợi nhuận.

Ngoài mean GBV/user, hãy báo **tỷ lệ có đơn**, **orders/user**, **phân phối GBV của user có đơn**, **GBV trên mọi user** và mức độ nhạy với đơn lớn. Tất cả phải được giải thích cùng mẫu số.

## 31. Mẫu decision memo dựa trên dữ liệu giả định

> **Câu hỏi:** Tương tác D0–D6 tăng có đi cùng giữ chân D28–D34 và GBV D28–D55 cải thiện giữa cohort 07/2026 và 08/2026 không?  
> **Định nghĩa:** 200 user đăng ký mới đủ điều kiện mỗi cohort; event có ý nghĩa `qualified_listing_viewed`/`booking_started`; outcome đủ 56 ngày và nguồn hoàn chỉnh tại cutoff giả định.  
> **Quan sát gộp:** Engagement **38% → 57%** (+19 pp); retention **22% → 38%** (+16 pp); GBV/user **250.000 → 470.000 VND** (+88% tương đối).  
> **Yếu tố cơ cấu:** Organic tăng tỷ trọng **20% → 80%**. Trong cả Organic và Paid, engagement/retention **đều thấp hơn 5 pp** ở cohort tháng 8. GBV/user cũng thấp hơn trong cả hai kênh.  
> **So sánh cơ cấu cố định:** Với mix tháng 7, engagement tháng 8 chỉ **33%**, retention **17%**, GBV/user **192.500 VND**.  
> **Quan hệ cấp user:** Người engaged sớm có retention quan sát **87/190 = 45,79%**, người không engaged **33/210 = 15,71%**; đây là association, không phải causal lift.  
> **Khuyến nghị:** **Không kết luận tính năng/UX đã cải thiện retention hoặc giá trị sử dụng chỉ dựa trên số gộp.** Audit tracking và acquisition mix; theo dõi các cohort đủ maturity; nếu muốn thay đổi UX, thiết kế A/B với retention và GBV/user là outcomes cùng guardrails, đánh giá đủ 56 ngày.  
> **Giới hạn:** Số liệu học tập tổng hợp, nhóm nhỏ 40 user, thiếu dữ liệu cấp user về GBV để tính CI, có thể còn confounding và giá trị gộp chưa phản ánh lợi nhuận.

**Không đề nghị giảm Paid hoặc tăng Organic ngay chỉ vì tương quan**. Quyết định marketing phải tính **CAC, incrementality, mục tiêu số lượng khách, chất lượng traffic, lợi ích biên và ảnh hưởng cannibalization**; bảng ở đây chưa có các biến ấy.

## 32. Các lỗi diễn giải thường gặp

| Kết luận/thao tác sai | Vì sao có vấn đề? | Cách làm đúng |
| --- | --- | --- |
| “Engagement tăng nên retention chắc do engagement” | Co-movement khác causal effect | A/B thay đổi UX hoặc thiết kế nhận dạng phù hợp |
| “+19 pp nghĩa tăng 19% tương đối” | Nhầm pp với % thay đổi tương đối | Engagement 38→57 là **+19 pp**, tăng **50% tương đối** so với 38 |
| “Tỷ lệ gộp đủ nói UX tốt hơn” | Cơ cấu Organic/Paid đổi 20/80 → 80/20 | Phân tầng, chuẩn hóa hoặc phân rã |
| “Từng kênh giảm 5 pp nên tính năng chắc làm xấu đi” | Confounding và n=40 làm CI rộng | Báo mô tả và bất định, không tự kết luận nhân quả |
| “Chỉ giữ user đã activation để tính retention” | Mẫu số selection sau t0 | Giữ mọi user đủ điều kiện cho cohort retention |
| “Engagement = tổng `app_opened`” | App open có thể không biểu thị giá trị | Chốt meaningful event, active days và QA |
| “Hai lần event do retry là hai ngày active” | Duplicate raw delivery | Dedup event_id và nhóm theo event time |
| “Signup cuối tháng chưa có value nên gán 0” | Window 56d chưa mature | Chờ đủ horizon và logging completeness |
| “Dùng retention D28 để dự báo engagement D0–D6” | Đảo chiều mục tiêu, gây leakage | Biến giải thích phải có trước thời điểm dự báo |
| “GBV/user = GBV trên người mua” | Bỏ người 0 làm méo KPI | Total GBV / tất cả user hợp lệ |
| “Vì correlation cohort = 1 nên rất đáng tin” | Hai cohort không đủ để đánh giá bền vững | Nhiều cohort, stratification, out-of-time test |
| “GBV +88% nghĩa lợi nhuận +88%” | GBV là gross, không phải contribution | Audit take rate, refunds, costs |
| “Tính mean của hai tỷ lệ Organic/Paid” | Bỏ trọng số user | Dùng ratio of sums |
| “Chỉ điều chỉnh Organic/Paid là đã hết confounding” | Các yếu tố nền khác còn khác | Causal design và sensitivity |
| “A/B tăng engagement chứng minh engagement là mediator” | A/B random hóa UX, không random hóa mediator | Phân biệt ITT treatment effect và mediation |
| “Sự kiện không ghi được = user không hoạt động” | Pipeline backlog tạo số 0 giả | Kiểm tra event source completeness |

## 33. Bài tập thực hành — phân biệt đồng biến và nguyên nhân

Dùng **bốn nhóm user tháng 7/tháng 8** ở mục 7 và bảng chéo ở mục 15. Tất cả phép tính liên quan GBV dùng đơn vị VND. Không tạo thêm cohort ngoài bảng.

1. Chỉ ra mốc `t0`, grain, timezone, ba cửa sổ **D0–D6**, **D28–D34** và **D28–D55**.
2. Phân biệt activation và early engagement theo số ngày hoạt động.
3. Vì sao user chỉ có event trong ngày tương đối 0 vẫn có thể activation nhưng không engaged?
4. Tính số activated, engaged, retained tháng 7 và mẫu số.
5. Tính số activated, engaged, retained tháng 8 và mẫu số.
6. Tính thay đổi của engagement và retention **theo pp** và engagement theo **% tương đối**.
7. Tính tỷ lệ user có giá trị và orders/user của từng tháng.
8. Tính GBV/user của từng tháng và tăng tương đối từ tháng 7.
9. Organic chiếm bao nhiêu phần cohort mỗi tháng? Vì sao đây là biến quan trọng?
10. Tính engagement Organic ở tháng 7/tháng 8 và chênh pp.
11. Tính engagement Paid ở hai tháng và chênh pp.
12. Tính retention Organic và Paid ở hai tháng; kiểm tra dấu chênh.
13. Tính GBV/user Organic và Paid ở cả hai tháng.
14. Tính engagement tháng 8 **chuẩn hóa theo cơ cấu tháng 7**.
15. Tính retention tháng 8 **chuẩn hóa theo cơ cấu tháng 7**.
16. Tính GBV/user tháng 8 nếu giữ mix 20% Organic, 80% Paid.
17. Dùng phân rã đối xứng, tính mix effect và within effect của retention. Tổng có khớp +16 pp không?
18. Dùng phân rã đối xứng, tính mix effect và within effect của engagement.
19. Tại sao trong phân rã GBV/user, within effect −106.250 VND không bằng chênh chuẩn hóa −57.500 VND?
20. Từ bảng chéo, tính số user engaged, retained và số vừa engaged vừa retained.
21. Tính \(\Pr(R=1\mid E=1)\) và \(\Pr(R=1\mid E=0)\) trên 400 user.
22. Chênh gần +30 pp ở câu 21 có thể gọi là “tác động nhân quả của engagement” không?
23. Tại sao không tính hệ số tương quan có ý nghĩa chỉ bằng hai cohort?
24. Vì sao chưa tính được CI đáng tin cho **GBV/user** từ chỉ bốn tổng GBV?
25. Nếu event bị SDK gửi lại, điều gì có thể sai ở active-day count? Cần khử theo khóa nào?
26. Vì sao retained D28–D34 và value D28–D55 có thể chồng nhau nhưng không phải cùng KPI?
27. Nếu muốn kết luận UX B cải thiện retention, thiết kế thí nghiệm và mẫu số nào phù hợp?
28. Viết một decision memo 120–180 từ: **số gộp + số theo kênh + chuẩn hóa + giới hạn nhân quả + bước tiếp theo**.

## 34. Tự đối chiếu bài tập

1. Grain **user đăng ký đầu hợp lệ**, `t0=signup_at`, timezone `Asia/Ho_Chi_Minh`; các cửa sổ **[0,7), [28,35), [28,56)** ngày tương đối.
2. Activation là ≥1 meaningful action trong D0–D6; engagement là hoạt động ở **≥2 ngày tương đối khác nhau** trong cùng cửa sổ.
3. Nhiều event trong cùng bucket 24 giờ chỉ tính **một ngày active**.
4. Tháng 7: **N=200, activated=140, engaged=76, retained=44**.
5. Tháng 8: **N=200, activated=160, engaged=114, retained=76**.
6. Engagement **38%→57%=+19 pp**, tăng tương đối \(19/38=\boxed{50\%}\); retention **22%→38%=+16 pp**.
7. Value users **26/200=13% → 46/200=23%**; orders/user **45/200=0,225 → 83/200=0,415**.
8. GBV/user **50.000.000/200=250.000** → **94.000.000/200=470.000**, tăng **220.000 VND**, tương đối **88%**.
9. Organic **20%→80%**; là nhóm có baseline cao hơn Paid, đủ để làm chỉ số gộp đổi mạnh.
10. Organic engagement **28/40=70%** → **104/160=65%**, **−5 pp**.
11. Paid engagement **48/160=30%** → **10/40=25%**, **−5 pp**.
12. Organic retention **20/40=50%** → **72/160=45%**; Paid **24/160=15%** → **4/40=10%**; cả hai **−5 pp**.
13. Organic **750.000→562.500 VND/user**; Paid **125.000→100.000 VND/user**.
14. \(0,2(0,65)+0,8(0,25)=\boxed{33\%}\).
15. \(0,2(0,45)+0,8(0,10)=\boxed{17\%}\).
16. \(0,2(562.500)+0,8(100.000)=\boxed{192.500\ \text{VND/user}}\).
17. Retention mix **+21 pp**, within **−5 pp**, tổng **+16 pp**.
18. Engagement mix **+24 pp**, within **−5 pp**, tổng **+19 pp**.
19. Vì phân rã đối xứng dùng **trọng số trung bình của hai cohort**, còn chuẩn hóa cố định dùng riêng tỷ trọng **tháng 7**.
20. Engaged **190**, retained **120**, vừa engaged vừa retained **87**.
21. \(\Pr(R=1\mid E=1)=87/190\approx45,79\%\); \(\Pr(R=1\mid E=0)=33/210\approx15,71\%\); chênh **+30,08 pp**.
22. **Không.** Engagement là hành vi tự chọn, bị confounding bởi nhu cầu, kênh, môi trường và nhiều biến khác.
23. Với **2 cặp quan sát**, Pearson ±1 là hệ quả hình học và không phản ánh quan hệ bền; cần nhiều cohort mature và kiểm soát mix.
24. Không có **phân phối GBV cấp user**, phương sai hoặc covariance; tổng và n chưa đủ để dựng CI GBV/user đáng tin.
25. Raw events tăng, có thể tạo ngày active giả nếu timestamp/ID sai; dedup theo **event_id trong namespace**, xét event time.
26. Retention là cờ meaningful activity trong D28–D34, value là GBV completed D28–D55; hai outcome có thể liên quan nhưng không đồng nhất.
27. Random hóa UX A/B theo **user**; đo **ITT** retention/GBV trên toàn bộ user được phân bổ hợp lệ với horizon đủ, guardrails và plan thống kê chốt trước.
28. Memo đạt nếu nêu đủ ba mức kết luận: **gộp cùng tăng**, **trong kênh cùng giảm theo điểm quan sát**, **không suy nhân quả**; đề xuất audit nguồn và thử nghiệm xác nhận nếu cần.

## 35. Checklist trước khi tuyên bố “engagement cải thiện retention”

~~~text
ĐỊNH NGHĨA VÀ GRAIN
[ ] Câu hỏi mô tả, dự báo hay nhân quả được viết rõ.
[ ] Đơn vị phân tích là unique user, không phải raw event/order.
[ ] Signup đầu, eligibility và attribution channel có thời điểm rõ.
[ ] Activation, engagement, retention và GBV có công thức/mẫu số riêng.
[ ] Early engagement không chồng cửa sổ với outcome late.
[ ] Active days dùng một quy ước tương đối hoặc lịch nhất quán.
[ ] Retention D28–D34 không bị đổi thành “active bất cứ lúc nào”.
[ ] GBV/user gồm cả người có 0 đơn khi cửa sổ đã mature.

CỬA SỔ VÀ QA
[ ] Mỗi user đủ 56 ngày follow-up và nguồn đã hoàn chỉnh.
[ ] Có data_as_of, timezone, latency budget và metric version.
[ ] Event meaningful không bị nhân do retry hoặc thay taxonomy.
[ ] Orders completed không bị nhân bởi event state/joins.
[ ] Không dùng missing log làm outcome 0 khi pipeline lỗi.
[ ] Không loại user chưa tương tác khỏi mẫu số retention.
[ ] Kiểm tra duplicate signup/identity stitching, test/bot/currency.
[ ] Guardrail tracking coverage được so giữa cohort.

PHÂN TÍCH
[ ] Báo n và tử số trước tỷ lệ, pp và thay đổi % tương đối.
[ ] So sánh cùng cohort gốc cho engagement và late outcomes.
[ ] Báo acquisition mix Organic/Paid và mọi segment quan trọng.
[ ] Có tỷ lệ theo từng phân khúc, không chỉ tỷ lệ gộp.
[ ] Nếu dùng chuẩn hóa, ghi rõ bộ trọng số tham chiếu.
[ ] Nếu phân rã, chỉ rõ mix/within và phương pháp đối xứng.
[ ] Không coi phân rã mô tả là causal attribution.
[ ] Bảng chéo engaged x retained được tính từ đúng cấp user.
[ ] Phân biệt association, prediction và causal effect.
[ ] Báo bất định; không dựng CI GBV từ tổng khi thiếu user-level data.
[ ] Không lạm dụng correlation với 2 cohort hoặc nhiều lag thử chọn.

QUYẾT ĐỊNH
[ ] Mô tả đúng số gộp tăng nhưng within-segment có thể giảm.
[ ] Không khẳng định UX gây thay đổi nếu chưa có thiết kế nhận dạng.
[ ] Kiểm tra giá trị gộp, margin, phí, refund, cancellation, support.
[ ] Nếu thử UX, có A/B ITT và outcome đủ dài.
[ ] Có guardrails, chính sách dừng, rollout/rollback và người duyệt.
[ ] Báo giới hạn sample nhỏ, seasonality, confounding và scale effect.
[ ] Decision memo có khuyến nghị, bước xác minh và dữ kiện còn thiếu.
~~~

## 36. Kết luận: kiểm tra cả đồng biến và tính bền khi giữ cơ cấu ổn định

Trong bộ dữ liệu 400 người dùng giả định, tháng 8 có **engagement 57% so với 38%**, **retention 38% so với 22%** và **GBV/user 470.000 so với 250.000 VND** của tháng 7. Nhìn toàn bộ cohort, ba KPI **đúng là cùng tăng**.

Nhưng tỷ trọng Organic tăng từ **20% lên 80%**. Trong từng kênh Organic/Paid, engagement và retention **đều thấp hơn 5 pp theo điểm quan sát**, còn GBV/user cũng giảm. Nếu cố định cơ cấu tháng 7, engagement tháng 8 chỉ là **33%**, retention **17%**, GBV/user **192.500 VND** — không phải một sự cải thiện cùng loại người dùng.

Bảng chéo cấp user cũng cho thấy retention **45,79% trong nhóm engaged sớm**, so với **15,71% trong nhóm không engaged**, nhưng **chênh quan sát +30,08 pp không phải causal lift** của việc ép tương tác tăng.

**Bài học cuối:** Hãy xem **cohort đủ maturity, thời gian trước–sau, đúng mẫu số, kênh/nhóm nền, bất định và giá trị kinh doanh** cùng nhau. Từ đó có thể nói điều gì **đồng biến**, điều gì **bền trong từng nhóm**, và điều gì **chưa thể kết luận nguyên nhân**. Khi quyết định về một thay đổi sản phẩm thực sự quan trọng, thiết kế thí nghiệm có KPI giữ chân/giá trị, guardrails và theo dõi đủ dài thay vì tối ưu chỉ số tương tác đơn lẻ.






