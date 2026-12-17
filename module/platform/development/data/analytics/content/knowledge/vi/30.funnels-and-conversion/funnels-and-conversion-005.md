# Tính conversion rate, drop-off và thời gian giữa các bước

Một báo cáo funnel thường hiển thị chuỗi số giảm dần: 1.500 → 1.350 → 1.200 → 900 → 630 → 600. Nếu chỉ nhìn hình chiếc phễu, người phân tích có thể kết luận “bước rơi nhiều nhất là bước cần sửa trước”. Nhưng **số người bỏ dở**, **tỷ lệ bỏ dở**, **thời gian chờ** và **khả năng cải thiện bằng sản phẩm** là bốn đại lượng khác nhau. Cùng một hành trình, chặng mất nhiều người nhất chưa chắc có tỷ lệ bỏ dở cao nhất; những người hoàn tất nhanh cũng không đại diện cho những người còn đang chờ.

Trong chương **Funnel và chuyển đổi** của **DATA_ANALYTICS**, bài này biến câu hỏi “người dùng chuyển đổi ở đâu, rơi ở đâu và mất bao lâu giữa các bước?” thành một kế hoạch phân tích có thể kiểm tra. Người học sẽ tính tỷ lệ chuyển đổi chặng, tỷ lệ lũy kế từ cohort gốc, tỷ lệ bỏ dở, thời gian chuyển bước, p50/p90, đồng thời phân biệt funnel **theo thứ tự nghiêm ngặt**, funnel **theo tập sự kiện**, các đường đi thay thế và **dữ liệu chưa đủ thời gian quan sát**. Bài dùng Python/pandas để dựng dữ liệu, xác minh số học và đưa ra đề xuất cần kiểm chứng.

Ví dụ chính là một **nền tảng đặt dịch vụ giả định**. Có **1.500 người dùng mới** đăng ký trong một tuần. Sau 14 ngày, **600 người** đã đi theo đúng chuỗi đăng ký → tìm kiếm → xem chi tiết → bắt đầu đặt chỗ → thanh toán thành công → xác nhận đặt chỗ. Tỷ lệ chuyển đổi toàn chuỗi là **600/1.500 = 40,00%**. Những con số này minh họa phương pháp, **không phải dữ liệu thật của bất kỳ doanh nghiệp nào**.

> **Quy ước học tập:** các sự kiện là trạng thái nghiệp vụ do backend xác nhận, mỗi người mới có một `user_id` ổn định, và mỗi bước tính **tối đa một lần/người** khi họ đạt đúng thứ tự và thời hạn. Mọi dữ kiện về phương án A/B, thời gian trễ và hành trình thay thế được phân biệt rõ với số liệu quan sát chính. Không sử dụng các con số trong bài để khẳng định tác động nhân quả nếu chưa có thiết kế kiểm chứng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Chọn đúng **đơn vị phân tích**, tập đủ điều kiện, cohort, thời gian gốc và **cửa sổ chuyển đổi**.
2. Phân biệt **strict sequential funnel**, **unordered/open funnel** và funnel có **nhánh**.
3. Tính **stage conversion rate**, **cumulative conversion rate**, **drop-off count**, **conditional drop-off rate** và chuyển đổi đầu–cuối.
4. Giải thích vì sao so sánh theo **số bỏ dở** và **tỷ lệ bỏ dở** có thể đưa ra thứ hạng khác.
5. Tính thời gian giữa hai bước bằng **event timestamps đúng thứ tự**, mô tả bằng **median, p90** và phân phối.
6. Nhận biết thiên lệch khi chỉ đo thời gian của người **đã hoàn tất**, và biết khi nào cần phân tích **time-to-event/survival**.
7. Dùng **pandas** tạo một bảng **một người/một chặng hợp lệ**, tránh nhân bản khi có event lặp hoặc retry.
8. Kiểm tra thiếu dữ liệu, sự kiện đến muộn, thứ tự sai, thay đổi định nghĩa, tài khoản đa thiết bị và cohort chưa trưởng thành.
9. Phân tích funnel theo nguồn/thiết bị mà không nhầm **tương quan** với **tác động**.
10. Đề xuất thay đổi có căn cứ, có **primary KPI**, metric cơ chế, guardrail và kế hoạch đánh giá.

## 2. Bắt đầu từ câu hỏi kinh doanh và giá trị cốt lõi

Giả sử đội sản phẩm muốn tăng số **người dùng mới hoàn tất đặt dịch vụ trong 14 ngày kể từ đăng ký**. Họ cần biết:

- Trong số người đăng ký mới, có bao nhiêu người **thực sự tìm kiếm**?
- Sau khi xem một lựa chọn, bao nhiêu người **bắt đầu đặt chỗ**?
- Khi đã bắt đầu đặt, bao nhiêu người **thanh toán thành công**?
- Có người thanh toán xong nhưng **không nhận xác nhận đặt chỗ** không?
- Những chặng nào tiêu tốn nhiều **giờ** nhất trong số người đi tiếp?
- Điểm rơi có khác theo thiết bị, loại dịch vụ hay nguồn khách không?
- Nên kiểm tra sửa nội dung trang chi tiết, quy trình checkout hay lỗi thanh toán trước?

Một sơ đồ đơn giản:

~~~text
Người dùng mới đăng ký
        │
        ▼
Tìm kiếm dịch vụ
        │
        ▼
Xem chi tiết một lựa chọn
        │
        ▼
Bắt đầu quy trình đặt chỗ
        │
        ▼
Thanh toán thành công
        │
        ▼
Đặt chỗ được xác nhận
~~~

**Điểm cuối có ý nghĩa kinh doanh** trong ví dụ là `booking_confirmed`, không phải `payment_button_clicked`. Người dùng có thể thanh toán thành công nhưng quy trình xác nhận gặp lỗi; 30 người ở tình huống này cần được theo dõi vận hành, hoàn tiền hoặc xử lý trạng thái theo chính sách, không gọi họ là đã có đặt chỗ xác nhận.

## 3. Bốn quyết định cần khóa trước khi đếm

### 3.1. Đơn vị phân tích: người, phiên hay giao dịch?

Trong bài, đơn vị là **`user_id` người dùng mới**, đếm một lần khi đạt từng chặng. Lý do:

- Một người có thể tìm kiếm **10 lần** nhưng chỉ là **1 người đã tìm kiếm**.
- Một người có thể mở **5 trang chi tiết** nhưng chỉ là **1 người đã xem chi tiết**.
- Một người có thể thử thanh toán **3 lần**, thất bại hai lần và thành công một lần.
- Một người có thể tạo **hai đặt chỗ**; funnel **first booking** vẫn chỉ ghi nhận **một người chuyển đổi**.

Nếu câu hỏi là **tỷ lệ thành công của payment attempts**, đơn vị sẽ là `payment_attempt_id`, không phải người dùng. Nếu câu hỏi là **số giao dịch được xác nhận**, đơn vị có thể là `booking_id`. **Không trộn** những mẫu số này trong một funnel.

### 3.2. Cohort gốc và eligibility

**Cohort chính:** 1.500 `user_id` có `account_created` thành công trong khoảng **05/10/2026 00:00 UTC đến trước 12/10/2026 00:00 UTC**. Quy tắc:

- Chỉ lấy **lần đăng ký thành công đầu tiên** của mỗi người.
- Tài khoản test/bot hoặc tổ chức nội bộ bị loại theo tiêu chí định trước.
- Người dùng có thể xuất hiện trong nhiều session nhưng không trở thành nhiều người.
- Dữ liệu chỉ được xem là **đã trưởng thành** khi mọi người có đủ **14 ngày từ lúc đăng ký**, cộng độ trễ nạp event.

Người đã có tài khoản trước 05/10 không nằm trong cohort này, dù họ tìm kiếm hay thanh toán trong cùng tuần.

### 3.3. Thời hạn và thứ tự

Trong bài:

| Chặng | Sự kiện canonical | Deadline từ `account_created` |
| --- | --- | --- |
| S0 — Đăng ký | `account_created` | Mốc gốc \(t_0\) |
| S1 — Tìm kiếm | `search_performed` | **Trước \(t_0+2\) ngày** |
| S2 — Xem chi tiết | `listing_viewed` | **Trước \(t_0+4\) ngày** |
| S3 — Bắt đầu đặt chỗ | `booking_started` | **Trước \(t_0+7\) ngày** |
| S4 — Thanh toán thành công | `payment_succeeded` | **Trước \(t_0+10\) ngày** |
| S5 — Đặt chỗ được xác nhận | `booking_confirmed` | **Trước \(t_0+14\) ngày** |

Mỗi event phải xảy ra **sau chặng trước** và trước deadline tuyệt đối tính từ \(t_0\). Ví dụ:

\[
t_0 < t_{\mathrm{search}} < t_0+2\text{ ngày},
\]

\[
t_{\mathrm{search}} < t_{\mathrm{view}} < t_0+4\text{ ngày}.
\]

Khi cần xử lý các event ghi cùng timestamp do độ phân giải hệ thống, quy tắc thứ tự phải dựa trên **thời điểm nghiệp vụ có thẩm quyền hoặc thứ tự transaction** đã thống nhất; không dùng một phép sắp xếp tùy ý để tạo trình tự giả.

### 3.4. Funnel có phải con đường duy nhất không?

Trong sản phẩm thật, người dùng có thể mở trực tiếp một link chi tiết mà **không tìm kiếm**, hoặc lưu lựa chọn từ phiên trước rồi mới đặt. Đây là **đường đi hợp lệ của sản phẩm**, nhưng sẽ **không thuộc strict funnel** ở bài này nếu thiếu S1.

Do đó nên đo **hai KPI song song**:

1. **Strict funnel completion**: đạt S0→S1→S2→S3→S4→S5 trong đúng thứ tự/cửa sổ.
2. **Any first booking confirmed within 14 days**: mọi người mới có một `booking_confirmed` hợp lệ trong 14 ngày, **không bắt buộc** theo con đường S1→S4.

Trong **bộ dữ liệu học tập chính**, mọi người confirmed đều thuộc strict path, nên hai số tình cờ bằng nhau. **Không giả định điều này đúng cho dữ liệu production**.

## 4. Bảng dữ liệu minh họa cho 1.500 người dùng

Mỗi hàng là cohort theo **ngày đăng ký**. Các cột S1–S5 là số **người duy nhất** đã đạt chuỗi sự kiện đến chặng tương ứng, theo đúng thứ tự và deadline. Tất cả ngày trong bảng thuộc **năm 2026, UTC**.

| Ngày signup | S0 Đăng ký | S1 Tìm kiếm | S2 Xem chi tiết | S3 Bắt đầu đặt | S4 Thanh toán | S5 Xác nhận |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **05/10** | 180 | 162 | 144 | 108 | 76 | 70 |
| **06/10** | 200 | 180 | 160 | 120 | 84 | 78 |
| **07/10** | 220 | 198 | 176 | 132 | 92 | 90 |
| **08/10** | 210 | 189 | 168 | 126 | 88 | 79 |
| **09/10** | 240 | 216 | 192 | 144 | 101 | 97 |
| **10/10** | 220 | 198 | 176 | 132 | 92 | 91 |
| **11/10** | 230 | 207 | 184 | 138 | 97 | 95 |
| **Tổng** | **1.500** | **1.350** | **1.200** | **900** | **630** | **600** |

Kiểm tra thứ tự:

\[
1500\ge1350\ge1200\ge900\ge630\ge600.
\]

Tỷ lệ chuyển đổi toàn hành trình:

\[
\boxed{
\mathrm{SignupToBooking}_{14d}
=\frac{600}{1500}
=40{,}00\%.
}
\]

Số người chưa đi đến xác nhận trong cửa sổ:

\[
1500-600=\boxed{900\text{ người}}.
\]

**900 người này không nhất thiết “rời bỏ sản phẩm vĩnh viễn”**. Họ chỉ **chưa đạt strict confirmation 14 ngày** theo quy tắc đã định; họ có thể đi đường khác, hoàn tất sau deadline, tiếp tục hoạt động hoặc bỏ dùng sản phẩm.

### 4.1. Khi nào đủ dữ liệu để chốt cohort?

Người cuối tạo tài khoản trong ngày **11/10/2026**. Mốc 14 ngày của người đăng ký muộn nhất rơi vào ngày **25/10/2026**, theo giờ thực tế. Bảng minh họa được đọc vào **28/10/2026**, giả định quá trình backfill đã hoàn tất theo SLA.

Nếu đọc ngày **16/10**, người dùng mới đăng ký ngày 11/10 chỉ có khoảng năm ngày quan sát; phân loại họ là “không xác nhận trong 14 ngày” sẽ **làm thấp giả conversion rate**.

## 5. Stage conversion rate: tỷ lệ đi tiếp có điều kiện

Gọi \(N_k\) là số người đạt đến chặng \(k\) trong strict funnel, với \(N_0=1500\). Tỷ lệ chuyển bước:

\[
\boxed{
c_k=\frac{N_k}{N_{k-1}},\qquad k=1,\ldots,5.
}
\]

Tính lần lượt:

\[
c_1=1350/1500=\boxed{90{,}00\%},
\]

\[
c_2=1200/1350\approx\boxed{88{,}89\%},
\]

\[
c_3=900/1200=\boxed{75{,}00\%},
\]

\[
c_4=630/900=\boxed{70{,}00\%},
\]

\[
c_5=600/630\approx\boxed{95{,}24\%}.
\]

Diễn giải chính xác:

- **75,00%** của **1.200 người đã xem chi tiết đúng funnel** bắt đầu đặt chỗ đúng hạn.
- **70,00%** của **900 người đã bắt đầu đặt chỗ** có thanh toán thành công đúng hạn.
- **95,24%** của **630 người đã thanh toán thành công** nhận xác nhận đúng hạn.

Đây là các **tỷ lệ có điều kiện trên những người đã đạt chặng trước**. Không viết “70% người đăng ký đã thanh toán” vì **mẫu số 900 khác 1.500**.

### 5.1. Vì sao tỷ lệ chặng thay đổi khi thay thứ tự?

Nếu định nghĩa mới đặt `listing_viewed` trước `search_performed`, tập người đạt chặng có thể khác. Funnel **không chỉ là danh sách tên sự kiện**; nó còn bao gồm **thứ tự**, **deadline**, **điều kiện đủ**, và **cách xử lý sự kiện lặp**.

Không được thay quy tắc thứ tự sau khi nhìn kết quả chỉ để có tỷ lệ cao hơn mà không ghi rõ đây là một metric khác.

## 6. Cumulative conversion: tỷ lệ trên cohort gốc

Tỷ lệ lũy kế:

\[
\boxed{
C_k=\frac{N_k}{N_0}.
}
\]

| Chặng | Người đạt | Stage conversion | Cumulative conversion |
| --- | ---: | ---: | ---: |
| S0 Đăng ký | **1.500** | — | **100,00%** |
| S1 Tìm kiếm | **1.350** | **90,00%** | **90,00%** |
| S2 Xem chi tiết | **1.200** | **88,89%** | **80,00%** |
| S3 Bắt đầu đặt | **900** | **75,00%** | **60,00%** |
| S4 Thanh toán | **630** | **70,00%** | **42,00%** |
| S5 Xác nhận | **600** | **95,24%** | **40,00%** |

Hai số **70%** ở S4 và **42%** ở S4 không mâu thuẫn:

- **70%** = xác suất quan sát một người đã bắt đầu đặt tiếp tục thanh toán, trong quần thể chặng S3.
- **42%** = tỷ lệ **toàn cohort signup** đi đủ các chặng tới thanh toán.

### 6.1. Quan hệ tích xác suất có điều kiện

Vì các tập strict funnel được lồng nhau:

\[
\begin{aligned}
C_5
&=c_1c_2c_3c_4c_5\\
&=\frac{1350}{1500}
\times\frac{1200}{1350}
\times\frac{900}{1200}
\times\frac{630}{900}
\times\frac{600}{630}\\
&=\frac{600}{1500}
=\boxed{40{,}00\%}.
\end{aligned}
\]

Đây là **đẳng thức số học** của các tập lồng nhau, không phải một mô hình nhân quả. Nếu có nhánh hoặc điều kiện khác nhau, cần định nghĩa lại phân rã thay vì nhân bừa các tỷ lệ khác mẫu số.

## 7. Drop-off: số lượng và tỷ lệ rơi

Với hai chặng kề nhau:

\[
\boxed{
D_k=N_{k-1}-N_k
}
\]

là **số người chưa đạt chặng tiếp**; tỷ lệ:

\[
\boxed{
d_k=\frac{D_k}{N_{k-1}}=1-c_k.
}
\]

| Chuyển bước | Người vào bước | Người qua bước | Bỏ dở (người) | Drop-off rate |
| --- | ---: | ---: | ---: | ---: |
| Đăng ký → Tìm kiếm | 1.500 | 1.350 | **150** | **10,00%** |
| Tìm kiếm → Chi tiết | 1.350 | 1.200 | **150** | **11,11%** |
| Chi tiết → Bắt đầu đặt | 1.200 | 900 | **300** | **25,00%** |
| Bắt đầu đặt → Thanh toán | 900 | 630 | **270** | **30,00%** |
| Thanh toán → Xác nhận | 630 | 600 | **30** | **4,76%** |

### 7.1. Hai cách xếp hạng khác nhau

**Theo số người bỏ dở lớn nhất**, chặng **chi tiết → bắt đầu đặt** đứng đầu: **300 người**.

**Theo tỷ lệ bỏ dở lớn nhất**, chặng **bắt đầu đặt → thanh toán** đứng đầu: **30,00%**, trong khi chặng chi tiết → bắt đầu đặt là **25,00%**.

Nếu chỉ nhìn **số lượng**, nhóm sản phẩm có thể ưu tiên trang chi tiết; nếu chỉ nhìn **tỷ lệ**, họ có thể ưu tiên thanh toán. Cần xem **cả hai**, rồi kiểm tra cơ chế lỗi, chi phí cải tiến, giá trị mỗi chuyển đổi và giả định hành vi downstream.

### 7.2. Drop-off toàn hành trình không bằng tổng các drop-off rates

Số người chưa đạt đích:

\[
150+150+300+270+30
=\boxed{900}.
\]

Tỷ lệ toàn cohort:

\[
\frac{900}{1500}
=\boxed{60{,}00\%}.
\]

Nhưng không lấy \(10\%+11{,}11\%+25\%+30\%+4{,}76\%\) rồi gọi là 60%: **mẫu số mỗi tỷ lệ khác nhau**.

### 7.3. Vì sao “rơi” không đồng nghĩa “lỗi kỹ thuật”?

Một người xem chi tiết rồi không đặt có thể:

- Chưa phù hợp mức giá hoặc lịch.
- Đang so sánh lựa chọn.
- Không đủ điều kiện theo chính sách.
- Chưa tin thông tin về dịch vụ.
- Chọn đường đặt khác không đi qua sự kiện `booking_started`.
- Gặp lỗi UI/API, hoặc event tracking bị thiếu.

Funnel chỉ chỉ ra **điểm cần điều tra**, không xác định được nguyên nhân từ **tỷ lệ**.

## 8. Các định nghĩa dễ nhầm: lượt, người và lần chuyển đổi

Một bảng event thô có thể như sau:

| `user_id` | Event | Số event quan sát |
| --- | --- | ---: |
| U1 | `search_performed` | 5 |
| U1 | `listing_viewed` | 8 |
| U1 | `booking_started` | 2 |
| U1 | `payment_succeeded` | 1 |
| U1 | `booking_confirmed` | 1 |
| U2 | `search_performed` | 2 |
| U2 | `listing_viewed` | 4 |

Ở grain **sự kiện**, U1 có **5 lần tìm kiếm** và U2 có **2**. Ở grain **người**, có **2 người đã tìm kiếm**. Nếu mục tiêu là conversion của **người dùng mới**, mẫu số chặng phải là **số người duy nhất**, không phải \(5+2=7\) search events.

Một người thử thanh toán ba lần không có nghĩa có **ba người checkout**, cũng không có nghĩa có ba hóa đơn trả thành công.

### 8.1. Metric thay đổi khi thay đơn vị

| Metric | Tử số | Mẫu số |
| --- | --- | --- |
| `signup_to_booking_14d` | Người mới có first confirmed booking hợp lệ trong 14 ngày | Người mới đủ điều kiện signup cohort |
| `search_to_view` | Người đã tìm kiếm rồi xem chi tiết đúng cửa sổ | Người đã tìm kiếm theo strict funnel |
| `payment_attempt_success` | Số **payment attempts thành công** | Tổng **payment attempts đủ điều kiện** |
| `confirmed_bookings_count` | Số **booking_id** được xác nhận | Không nhất thiết là tỷ lệ |
| `revenue_per_booker` | Tổng doanh thu được định nghĩa | Người đã đặt thành công |

Không đưa tất cả metric vào một phễu rồi gắn chung nhãn “conversion rate”; tên chỉ số cần thể hiện **grain và điều kiện**.

## 9. Strict funnel, open funnel và đường đi thay thế

### 9.1. Strict sequential funnel

Một người chỉ đạt S3 nếu đã đạt **S0→S1→S2→S3** đúng thứ tự và thời hạn. Một `booking_started` trước `listing_viewed` không được tính làm S3 cho strict funnel, dù booking đó có thể hợp lệ theo sản phẩm.

Ưu điểm: đo chính xác **một hành trình được chọn**. Giới hạn: có thể bỏ qua **đường đi ngắn hơn hoặc quay lại từ deep link**.

### 9.2. Unordered / “ever did event”

Một báo cáo khác có thể hỏi: “Trong số người đăng ký, bao nhiêu từng tìm kiếm, từng xem, từng thanh toán trong 14 ngày?” Khi đó từng event có thể được tính **không yêu cầu thứ tự**.

Kết quả unordered có thể **cao hơn strict** vì người dùng không cần đi qua các bước trước. Nếu các tập không còn lồng nhau, không thể coi chênh giữa số người ở hai cột bất kỳ là drop-off tuần tự.

### 9.3. Open funnel

Một số công cụ hỗ trợ funnel cho phép người dùng **bắt đầu ở bất kỳ bước nào**. Đây là một câu hỏi khác với funnel **từ signup cohort**. Ví dụ khách cũ đi thẳng từ link chi tiết vào checkout có thể được tính trong open funnel nhưng **không thuộc tập người mới của bài**.

### 9.4. Funnel có nhánh

Nếu có luồng **đặt chỗ không cần thanh toán ngay**, người dùng có thể được xác nhận trước khi thu tiền. Khi ấy strict funnel `payment_succeeded` → `booking_confirmed` **không đại diện cho toàn bộ hành trình**. Cần:

- Tách funnel **trả trước** và **trả sau** theo điều kiện đủ đã chốt.
- Hoặc dùng KPI cuối `any valid booking_confirmed` với các nhánh được phân loại.
- Không ép mọi người qua một chặng không áp dụng cho họ.

**Định nghĩa đường đi là một quyết định phân tích**, cần thống nhất với product và backend trước khi dashboard được dùng để ra quyết định.

## 10. Thời gian giữa các bước: mốc nào trừ mốc nào?

Với người \(i\), nếu đã đi đúng chặng \(k-1\) và \(k\), thời gian chuyển bước:

\[
\boxed{
\Delta t_{i,k}
=t_{i,k}^{(\text{first valid})}
-t_{i,k-1}^{(\text{first valid})}.
}
\]

Đối với các mốc:

- Signup → Search: `search_at - signup_at`.
- Search → Detail: `listing_viewed_at - search_at`.
- Detail → Booking start: `booking_started_at - listing_viewed_at`.
- Booking start → Payment: `payment_succeeded_at - booking_started_at`.
- Payment → Confirmation: `booking_confirmed_at - payment_succeeded_at`.

Tất cả timestamp dùng **UTC** và được ràng buộc **thứ tự hợp lệ**. Nếu \(\Delta t<0\), phải kiểm tra clock, time zone, duplicate, pipeline và thứ tự transaction; **không lấy trị tuyệt đối** để làm thời gian dương.

### 10.1. Giữa bước và từ signup tới đích là hai thước đo khác nhau

Thời gian **giữa hai bước** đo ma sát của một chặng. Thời gian **từ đăng ký tới xác nhận** đo toàn hành trình:

\[
\mathrm{TimeToBooking}_i
=t_{i,\mathrm{booking\ confirmed}}-t_{i,\mathrm{signup}}.
\]

Với **cùng một người hoàn tất mọi chặng**, tổng năm độ trễ bằng độ trễ signup→confirm. Nhưng **median của tổng không bằng tổng các median** nói chung; các median có thể được tính trên **những tập người khác nhau** và chịu tương quan giữa các độ trễ.

## 11. Median, p90 và vì sao trung bình có thể không đủ

Giả sử các thời gian chuyển chặng theo giờ là:

\[
[1,\ 2,\ 3,\ 4,\ 30].
\]

Trung bình:

\[
\bar t=(1+2+3+4+30)/5=\boxed{8\text{ giờ}}.
\]

Median (p50):

\[
\boxed{3\text{ giờ}}.
\]

Giá trị **30 giờ** làm trung bình tăng mạnh, dù phần lớn hoàn tất trong 4 giờ. Với dữ liệu thời gian **lệch phải** thường gặp, nên xem:

- **p50/median**: một nửa người **đã hoàn tất chặng** mất thời gian không quá mức này.
- **p90**: 90% người **đã hoàn tất chặng** có thời gian không quá mốc đó, theo quy tắc percentile được sử dụng.
- **Tỷ lệ hoàn tất trước một mốc cố định**: ví dụ `% account đạt thanh toán trong 24 giờ kể từ checkout`; đây là thước đo thường bao phủ cả người chưa thành công khi đã đủ cửa sổ.
- **Phân phối/histogram** hoặc các nhóm thời gian: thấy đuôi dài, khoảng dừng hoặc đường đi bất thường.

Khi báo p90 cần ghi **đơn vị, n, cửa sổ và phương pháp percentile**; các thư viện có thể nội suy percentile khác nhau trên mẫu nhỏ.

### 11.1. Vì sao p90 của người thành công không nói về tất cả?

Nếu 900 người vào checkout mà **chỉ 630 người thanh toán thành công**, median thời gian checkout→payment được tính trên **630 người thành công**, không bao gồm thời gian chờ chưa biết của **270 người không thành công trong cửa sổ**.

Một phiên bản sản phẩm có thể khiến chỉ những người rất quyết tâm đi tiếp; median của nhóm thành công sẽ giảm nhưng **tổng conversion lại giảm**. Không được coi median nhanh hơn là bằng chứng tổng hành trình tốt hơn nếu không xem **tỷ lệ thành công**.

## 12. Thời gian minh họa trên dữ liệu event cá nhân

Để bài thực hành **kiểm tra được bằng mã**, các account của bảng 1.500 người được sinh event với độ trễ giả định biến đổi theo chỉ số account. Sự kiện vẫn giữ cùng tổng số người theo chặng nhưng thời gian **được xây dựng nhân tạo**, không đại diện phân phối thực tế:

| Cặp bước | Quy tắc độ trễ được dùng để sinh fixture |
| --- | --- |
| Signup → Search | \(2+(i\bmod20)\) giờ |
| Search → Detail | \(1+(i\bmod18)\) giờ |
| Detail → Booking start | \(4+(i\bmod45)\) giờ |
| Booking start → Payment | \(0{,}5+0{,}75(i\bmod8)\) giờ |
| Payment → Confirmation | \(0{,}25+0{,}25(i\bmod6)\) giờ |

Ở đây \(i=0,1,\ldots\) là chỉ số **trong mỗi ngày signup**, dùng để minh họa các độ trễ khác nhau. Mọi giá trị đều dương và đủ ngắn để các event đạt deadline đã chốt.

Nếu tính percentile theo cách nội suy tuyến tính mặc định của pandas, nhận được:

| Thời gian giữa bước | Số người có đủ hai mốc đúng funnel | Median | p90 |
| --- | ---: | ---: | ---: |
| Signup → Search | **1.350** | **11 giờ** | **19 giờ** |
| Search → Detail | **1.200** | **9 giờ** | **17 giờ** |
| Detail → Booking start | **900** | **24,5 giờ** | **43 giờ** |
| Booking start → Payment | **630** | **2,75 giờ** | **5,75 giờ** |
| Payment → Confirmation | **600** | **0,75 giờ** | **1,5 giờ** |
| Signup → Confirmation | **600** | **49,25 giờ** | **69,25 giờ** |

Nhìn vào **median thời gian của người hoàn tất**, chặng **xem chi tiết → bắt đầu đặt chỗ** lâu nhất (**24,5 giờ**) trong fixture. Nhưng nó có **25% drop-off**, còn checkout→payment có **30% drop-off**. “Chặng chậm nhất” và “chặng có tỷ lệ rơi cao nhất” không phải luôn cùng chặng.

**Cảnh báo:** thời gian được tạo bằng công thức minh họa, không nên suy hành vi khách hàng hay ưu tiên kinh doanh từ các con số này. Bộ số liệu này chủ yếu phục vụ học cách tính nhất quán.

## 13. Thời gian chờ chưa hoàn tất: right censoring

Đối với một người chưa thanh toán vào lúc báo cáo:

- Không biết họ có **vĩnh viễn không thanh toán** hay sẽ thanh toán ngày mai.
- Chỉ biết trong khoảng đã quan sát, sự kiện **chưa xảy ra**.
- Nếu thời gian theo dõi chưa đủ 14 ngày, họ **chưa thể** được phân loại là không chuyển đổi trong 14 ngày.

Trong phân tích time-to-event, đây là **right censoring** tại thời điểm quan sát cuối; nếu dùng mô hình sống sót cần giả định phù hợp về việc mất dấu/censoring.

### 13.1. Đường tỷ lệ hoàn tất theo thời gian

Thay vì chỉ báo p50/p90 của người thành công, có thể hiển thị:

\[
F(t)=P(\mathrm{booking\ confirmed\ trước\ }t
\mid\mathrm{signup\ cohort}).
\]

Ví dụ câu hỏi: “Đến **24 giờ, 72 giờ và 14 ngày**, bao nhiêu phần trăm người mới đã có booking confirmed hợp lệ?”.

- Với cohort **đã đủ 14 ngày**, có thể tính tỷ lệ thực nghiệm tại các mốc.
- Với cohort còn **censored**, cần phương pháp phù hợp như Kaplan–Meier cho time-to-event khi giả định có thể biện minh, và chú thích số người còn theo dõi.
- Nếu có **sự kiện cạnh tranh** như account bị xóa vĩnh viễn hoặc booking không thể thực hiện, phân tích competing risks có thể cần thiết; không tự xem mọi trạng thái đó là censoring vô hại.

### 13.2. Time-to-event không phải p90 của converter

**p90 trên 600 người thành công** trả lời: “90% **người đã confirmed** đạt trong bao lâu?”.

**90th percentile của thời gian từ signup tới booking trên toàn cohort** có thể **không xác định trong 14 ngày** vì chỉ **40%** người đạt đích. Phải ghi rõ quần thể của phân vị để không đánh tráo.

## 14. Event time khác thời điểm hệ thống nhận sự kiện

Một event có ít nhất hai mốc:

- `event_time`: thời điểm nghiệp vụ thật sự xảy ra.
- `received_at`: thời điểm collector/warehouse nhận bản ghi.

Ví dụ một payment thành công **23:58 UTC** nhưng webhook đến **00:10 UTC** ngày hôm sau. Nếu dựng funnel theo `received_at`, payment có thể bị gán sai ngày, sai thứ tự tương đối với `booking_confirmed` và thậm chí bị loại vì deadline.

**Nguyên tắc:** dùng timestamp nghiệp vụ canonical đáng tin để phân tích hành trình, dùng độ trễ **`received_at - event_time`** để theo dõi freshness, báo cohort hoàn chỉnh sau một **watermark/backfill SLA**.

### 14.1. Những lỗi cần xử lý trước khi tính time

| Vấn đề | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| Time zone không thống nhất | Event client giờ địa phương, backend UTC | Chuẩn hóa UTC và lưu zone gốc khi cần. |
| Clock client sai | Event có `event_time` trong tương lai | Ưu tiên nguồn backend, kiểm tra lệch đồng hồ, quarantine. |
| Webhook đến trễ | `received_at` sau event nhiều giờ | Theo dõi delay, cập nhật cohort bằng backfill. |
| Retry lặp | Cùng `event_id` xuất hiện nhiều lần | Dedup theo khóa logic, kiểm tra payload mâu thuẫn. |
| Event ngược thứ tự | `payment` trước `booking_started` theo timestamp | Kiểm tra đường đi khác, transaction order, clock hoặc bug. |
| Thiếu event giữa chặng | Booking confirmed nhưng không có listing view | Kiểm tra strict path có thật sự bắt buộc và coverage của tracking. |

**Không** dùng `abs(payment_time - booking_time)` để che thứ tự ngược. Nếu có đường đi hợp lệ khác, cần định nghĩa **nhánh**; nếu lỗi dữ liệu, cần sửa dữ liệu.

## 15. Python: tạo bảng cohort và tính funnel

Các đoạn Python dưới đây sử dụng **pandas và NumPy**, có thể chạy tuần tự trong cùng một phiên Python. Dữ liệu học tập được tạo tại chỗ, không tải dữ liệu ngoài.

### 15.1. Nhập bảng bảy ngày

~~~python
import numpy as np
import pandas as pd

daily = pd.DataFrame(
    [
        ("2026-10-05", 180, 162, 144, 108,  76, 70),
        ("2026-10-06", 200, 180, 160, 120,  84, 78),
        ("2026-10-07", 220, 198, 176, 132,  92, 90),
        ("2026-10-08", 210, 189, 168, 126,  88, 79),
        ("2026-10-09", 240, 216, 192, 144, 101, 97),
        ("2026-10-10", 220, 198, 176, 132,  92, 91),
        ("2026-10-11", 230, 207, 184, 138,  97, 95),
    ],
    columns=[
        "signup_date", "registered", "searched", "viewed",
        "booking_started", "payment_succeeded", "booking_confirmed",
    ],
)
daily["signup_date"] = pd.to_datetime(
    daily["signup_date"], utc=True
)

stages = [
    "registered", "searched", "viewed",
    "booking_started", "payment_succeeded", "booking_confirmed",
]
totals = daily[stages].sum()
expected = [1500, 1350, 1200, 900, 630, 600]

np.testing.assert_array_equal(totals.to_numpy(), expected)
assert len(daily) == 7
assert daily["signup_date"].is_unique
assert (daily[stages] >= 0).all().all()
assert (
    daily[stages].diff(axis=1).iloc[:, 1:] <= 0
).all().all()

print(totals)
~~~

Kiểm tra các tập lồng nhau ở ví dụ này là hợp lệ vì **bảng đã biểu diễn strict funnel**; không áp điều kiện giảm dần cho các sự kiện thuộc nhiều nhánh không nằm trên cùng một con đường.

### 15.2. Conversion, drop-off, cumulative

~~~python
funnel = pd.DataFrame({
    "stage": stages,
    "users": totals.to_numpy(),
})
funnel["previous_users"] = funnel["users"].shift(1)
funnel["stage_conversion_rate"] = (
    funnel["users"] / funnel["previous_users"]
)
funnel["drop_count"] = (
    funnel["previous_users"] - funnel["users"]
)
funnel["drop_rate"] = (
    1 - funnel["stage_conversion_rate"]
)
funnel["cumulative_rate"] = (
    funnel["users"] / funnel["users"].iloc[0]
)

assert np.isclose(
    funnel.loc[funnel.stage == "booking_started",
               "stage_conversion_rate"].iloc[0], 0.75
)
assert np.isclose(
    funnel.loc[funnel.stage == "payment_succeeded",
               "stage_conversion_rate"].iloc[0], 0.70
)
assert np.isclose(
    funnel.loc[funnel.stage == "booking_confirmed",
               "cumulative_rate"].iloc[0], 0.40
)
assert (
    funnel.loc[funnel.stage == "booking_started",
               "drop_count"].iloc[0] == 300
)
assert (
    funnel.loc[funnel.stage == "payment_succeeded",
               "drop_count"].iloc[0] == 270
)

print(funnel.to_string(index=False))
~~~

Hàng S0 không có **chặng trước**, nên `stage_conversion_rate` và `drop_rate` của hàng đầu là `NaN`, **không phải 0%**. Nếu dashboard muốn hiển thị “100% đầu funnel”, đó là **cumulative_rate=100%**, không phải conversion rate từ một bước chưa có.

## 16. Python: tạo event log có độ trễ khác nhau

Để kiểm tra thời gian và phép chọn **first qualifying event**, phần này tạo **1.500 người** từ bảng ngày. Mỗi người ở các vị trí đầu của ngày đạt được các chặng tiếp theo; các vị trí sau rơi ở một chặng. Đây là cách sinh fixture kiểm thử, **không phải quy luật hành vi thực tế**.

### 16.1. Sinh mốc thời gian cho từng bước

~~~python
accounts_rows = []
events_rows = []

event_names = [
    "search_performed",
    "listing_viewed",
    "booking_started",
    "payment_succeeded",
    "booking_confirmed",
]
stage_to_column = dict(zip(event_names, stages[1:]))

def put_event(user_id, event_name, at, suffix="first"):
    events_rows.append({
        "event_id": f"{user_id}:{event_name}:{suffix}",
        "user_id": user_id,
        "event_name": event_name,
        "event_time": at,
        "received_at": at + pd.Timedelta(minutes=2),
        "environment": "prod",
        "schema_version": 1,
        "source_system": "product_backend",
    })

for row in daily.itertuples(index=False):
    t0 = row.signup_date + pd.Timedelta(hours=12)
    for i in range(row.registered):
        user_id = (
            f"u_{row.signup_date.strftime('%Y%m%d')}_{i + 1:04d}"
        )
        accounts_rows.append({
            "user_id": user_id,
            "signup_at": t0,
        })

        t_search = t0 + pd.Timedelta(hours=2 + i % 20)
        t_view = t_search + pd.Timedelta(hours=1 + i % 18)
        t_booking = t_view + pd.Timedelta(hours=4 + i % 45)
        t_payment = t_booking + pd.Timedelta(
            hours=0.5 + 0.75 * (i % 8)
        )
        t_confirm = t_payment + pd.Timedelta(
            hours=0.25 + 0.25 * (i % 6)
        )

        times = {
            "search_performed": t_search,
            "listing_viewed": t_view,
            "booking_started": t_booking,
            "payment_succeeded": t_payment,
            "booking_confirmed": t_confirm,
        }
        for name in event_names:
            if i < getattr(row, stage_to_column[name]):
                put_event(user_id, name, times[name])

accounts = pd.DataFrame(accounts_rows)
events = pd.DataFrame(events_rows)

assert len(accounts) == 1500
assert accounts["user_id"].is_unique
assert events["event_id"].is_unique
assert events["event_time"].dt.tz is not None
assert events["user_id"].isin(accounts["user_id"]).all()
assert events["source_system"].notna().all()
assert (events["received_at"] >= events["event_time"]).all()
assert events["environment"].eq("prod").all()
assert (
    events.groupby("event_name").size().reindex(event_names)
    .to_list() == [1350, 1200, 900, 630, 600]
)
~~~

Mọi event đều nằm trong deadline để tái hiện bảng. Trong sản phẩm thật, người dùng có thể **lặp lại search, view, booking** hoặc làm các bước qua nhiều session; cần event ID ổn định cho từng business event logic, không chỉ một event cố định/chặng như fixture này.

### 16.2. Thêm một event trước thứ tự và một event retry

Để kiểm tra mã không nhầm “event đầu tiên bất kỳ” với “event đầu tiên hợp lệ”, thêm **một `listing_viewed` quá sớm** cho một người đã có search hợp lệ, và thêm **một bản nhận lại** của `payment_succeeded` với cùng `event_id`.

~~~python
first_user = accounts["user_id"].iloc[0]
first_signup = accounts["signup_at"].iloc[0]

extra_view = pd.DataFrame([{
    "event_id": f"{first_user}:listing_viewed:early",
    "user_id": first_user,
    "event_name": "listing_viewed",
    "event_time": first_signup + pd.Timedelta(minutes=30),
    "received_at": first_signup + pd.Timedelta(minutes=31),
    "environment": "prod",
    "schema_version": 1,
    "source_system": "product_backend",
}])

payment_retry = (
    events.loc[events["event_name"].eq("payment_succeeded")]
          .head(1)
          .copy()
)
payment_retry["received_at"] += pd.Timedelta(minutes=5)

raw = pd.concat(
    [events, extra_view, payment_retry],
    ignore_index=True,
)
assert raw["event_id"].duplicated().sum() == 1
assert raw["event_name"].eq("listing_viewed").sum() == 1201
assert raw["event_name"].eq("payment_succeeded").sum() == 631

# Chỉ khi các bản cùng event_id có payload nghiệp vụ phù hợp
# mới được coi là retry để dedup.
canonical = (
    raw.sort_values(["received_at", "event_id"])
       .drop_duplicates(subset=["event_id"], keep="first")
       .reset_index(drop=True)
)
assert canonical["event_id"].is_unique
assert canonical["event_name"].eq("payment_succeeded").sum() == 630
~~~

Đây là hai tình huống riêng: event **quá sớm** là **business event khác** có ID khác; retry là **bản sao** của cùng event logic. Không được dedup mọi `listing_viewed` của một người chỉ vì cùng tên và ngày, cũng không được giữ cả hai webhook thanh toán như hai lần payment thành công.

## 17. Python: dựng strict funnel bằng first qualifying event

Sai lầm phổ biến là:

1. `pivot_table` lấy `MIN(event_time)` của từng loại event.
2. So các timestamp đầu tiên.
3. Loại cả user nếu họ có một `listing_viewed` **trước search**, dù còn một view **sau search** hoàn toàn hợp lệ.

Đoạn mã dưới đây tìm **event sớm nhất đáp ứng điều kiện sau chặng đã đạt**. Cách viết tuần tự có thể tối ưu thêm khi dữ liệu lớn, nhưng minh họa đúng ý tưởng **first qualifying event**.

### 17.1. Tạo một hàng/user rồi tìm từng chặng

~~~python
journey = accounts.copy()
journey["last_valid_at"] = journey["signup_at"]

contracts = [
    ("search_at", "search_performed", 2),
    ("view_at", "listing_viewed", 4),
    ("booking_at", "booking_started", 7),
    ("payment_at", "payment_succeeded", 10),
    ("confirmed_at", "booking_confirmed", 14),
]

for out_col, name, deadline_days in contracts:
    candidates = (
        canonical.loc[
            canonical["event_name"].eq(name),
            ["event_id", "user_id", "event_time"],
        ].merge(
            journey[["user_id", "signup_at", "last_valid_at"]],
            on="user_id",
            how="inner",
        )
    )
    valid = (
        candidates["last_valid_at"].notna()
        & (candidates["event_time"] > candidates["last_valid_at"])
        & (
            candidates["event_time"]
            < candidates["signup_at"] + pd.Timedelta(days=deadline_days)
        )
    )
    chosen = (
        candidates.loc[valid]
                  .sort_values(["event_time", "event_id"])
                  .drop_duplicates("user_id", keep="first")
                  .set_index("user_id")["event_time"]
    )
    journey[out_col] = journey["user_id"].map(chosen)
    journey["last_valid_at"] = journey[out_col]

observed = [len(journey)] + [
    int(journey[col].notna().sum())
    for col, _, _ in contracts
]
assert observed == [1500, 1350, 1200, 900, 630, 600]
assert journey["user_id"].is_unique

# View "quá sớm" của người đầu không làm họ rớt strict funnel.
u0 = journey.iloc[0]
assert u0["search_at"] < u0["view_at"]
assert u0["view_at"] > first_signup + pd.Timedelta(minutes=30)

print("Strict funnel people by stage:", observed)
~~~

Ở mỗi vòng:

- Nếu người dùng **chưa đạt chặng trước**, `last_valid_at` là `NaT`, họ **không được vào chặng tiếp theo**.
- Nếu có nhiều event hợp lệ, chọn event **sớm nhất sau chặng trước**, không phải event sớm nhất toàn lịch sử.
- Tính deadline trên **`signup_at`** vì hợp đồng bài quy định các thời hạn tuyệt đối kể từ đăng ký.

**Giới hạn sản xuất:** dữ liệu thật có thể có nhiều `booking_id`, nhiều `payment_attempt_id` và `payment_succeeded` cho một booking khác. Ngoài thứ tự timestamp cần **liên kết cùng transaction/booking_id**, lọc trạng thái hợp lệ, hoàn tiền/chargeback và đồng nhất schema. Chỉ dựa trên `user_id` và thứ tự thời gian có thể ghép nhầm payment của đặt chỗ A với confirmation của đặt chỗ B. Fixture này cố ý chỉ có tối đa một hành trình đủ điều kiện/người.

### 17.2. Tính tỷ lệ từ event-level journey

~~~python
stage_summary = pd.DataFrame({
    "stage": stages,
    "users": observed,
})
stage_summary["step_rate"] = (
    stage_summary["users"] / stage_summary["users"].shift(1)
)
stage_summary["drop_count"] = (
    stage_summary["users"].shift(1) - stage_summary["users"]
)
stage_summary["drop_rate"] = 1 - stage_summary["step_rate"]
stage_summary["from_signup"] = (
    stage_summary["users"] / len(journey)
)

np.testing.assert_array_equal(
    stage_summary["users"].to_numpy(), expected
)
assert np.isclose(
    stage_summary.iloc[-1]["from_signup"], 0.40
)
assert stage_summary["drop_count"].iloc[1:].sum() == 900
print(stage_summary.to_string(index=False))
~~~

Phép đối chiếu từ **bảng tổng hợp ngày** và từ **event-level journey** cần cho cùng các tổng. Nếu không, phải kiểm tra lại grain, dedup, cửa sổ, điều kiện đúng thứ tự và cách lọc cohort.

## 18. Python: tính median và p90 giữa các bước

Vì `journey` chứa mốc hợp lệ trên cùng một dòng user, có thể lấy chênh timestamp:

~~~python
timing_pairs = [
    ("signup_to_search", "signup_at", "search_at"),
    ("search_to_view", "search_at", "view_at"),
    ("view_to_booking", "view_at", "booking_at"),
    ("booking_to_payment", "booking_at", "payment_at"),
    ("payment_to_confirm", "payment_at", "confirmed_at"),
    ("signup_to_confirm", "signup_at", "confirmed_at"),
]

timing_rows = []
for label, start_col, end_col in timing_pairs:
    duration_hours = (
        journey[end_col] - journey[start_col]
    ).dt.total_seconds().div(3600).dropna()

    assert (duration_hours > 0).all()
    timing_rows.append({
        "step": label,
        "completed_n": len(duration_hours),
        "median_hours": duration_hours.median(),
        "p90_hours": duration_hours.quantile(0.90),
        "mean_hours": duration_hours.mean(),
    })

timing = pd.DataFrame(timing_rows).set_index("step")
assert timing.loc["signup_to_search", "completed_n"] == 1350
assert timing.loc["view_to_booking", "completed_n"] == 900
assert timing.loc["signup_to_confirm", "completed_n"] == 600
assert np.isclose(
    timing.loc["view_to_booking", "median_hours"], 24.5
)
assert np.isclose(
    timing.loc["booking_to_payment", "median_hours"], 2.75
)
assert np.isclose(
    timing.loc["signup_to_confirm", "median_hours"], 49.25
)
assert np.isclose(
    timing.loc["signup_to_confirm", "p90_hours"], 69.25
)
print(timing.round(2))
~~~

Khi nói “median thời gian từ bắt đầu đặt đến thanh toán là **2,75 giờ**”, phải gắn thêm **“trên 630 người thanh toán thành công đủ điều kiện”**. Không báo như thể 900 người bắt đầu checkout đều đã thanh toán trong 2,75 giờ.

### 18.1. Không cộng median từng chặng để lấy median toàn hành trình

Ví dụ:

\[
11+9+24{,}5+2{,}75+0{,}75
=48\text{ giờ},
\]

nhưng median **signup → confirmation** trong fixture là **49,25 giờ**, không phải 48 giờ. Đây là minh chứng trực tiếp rằng median của tổng **không** nói chung bằng tổng các median; hơn nữa **mẫu người ở các chặng** cũng không giống nhau.

## 19. Python: kiểm tra độ trưởng thành cohort và thời gian đến event

### 19.1. Chỉ kết luận KPI 14 ngày khi cohort đủ theo dõi

~~~python
as_of = pd.Timestamp("2026-10-28T00:00:00Z")
last_eligible_maturity = (
    journey["signup_at"].max() + pd.Timedelta(days=14)
)
assert as_of >= last_eligible_maturity

journey["is_mature_14d"] = (
    journey["signup_at"] + pd.Timedelta(days=14) <= as_of
)
assert journey["is_mature_14d"].all()

# Chỉ tính theo cohort đã đủ kỳ; giả định SLA backfill đã đạt.
final_rate = journey["confirmed_at"].notna().mean()
assert np.isclose(final_rate, 600 / 1500)
print("14-day confirmed booking:", f"{final_rate:.2%}")
~~~

Với pipeline thật, `as_of` chỉ xác nhận đủ **thời gian lịch**; còn phải kiểm tra **watermark và late events**. Nếu 20 event confirmation xảy ra đúng hạn nhưng chưa nạp, dashboard vẫn có thể báo thiếu chuyển đổi.

### 19.2. Tỷ lệ hoàn thành theo các mốc giờ

Nếu muốn biết tỷ lệ trong **toàn cohort đã trưởng thành**, không chỉ trong nhóm successful:

~~~python
hours_to_confirm = (
    journey["confirmed_at"] - journey["signup_at"]
).dt.total_seconds().div(3600)

time_thresholds = [24, 48, 72, 14 * 24]
completion_by_time = {
    f"by_{h}_hours": float(
        hours_to_confirm.le(h).fillna(False).mean()
    )
    for h in time_thresholds
}

assert 0 <= completion_by_time["by_24_hours"] <= 0.40
assert (
    completion_by_time["by_24_hours"]
    <= completion_by_time["by_48_hours"]
    <= completion_by_time["by_72_hours"]
    <= completion_by_time["by_336_hours"]
)
assert np.isclose(
    completion_by_time["by_336_hours"], 0.40
)
print(completion_by_time)
~~~

Đây là **tỷ lệ hoàn tất trước các mốc trong cohort đã trưởng thành**, không phải survival estimator cho cohort censoring. Nếu một phần account **chưa đủ 72 giờ** hoặc **14 ngày**, không được đưa họ vào mẫu số của tất cả mốc như đã biết đầy đủ kết cục.

## 20. SQL: tránh nhân bản khi JOIN nhiều event

Một JOIN trực tiếp:

~~~sql
-- KHÔNG NÊN sử dụng COUNT(*) trên phép nối thô như dưới đây:
SELECT COUNT(*)
FROM signup_users u
JOIN raw_events search
  ON search.user_id = u.user_id
 AND search.event_name = 'search_performed'
JOIN raw_events view_event
  ON view_event.user_id = u.user_id
 AND view_event.event_name = 'listing_viewed';
~~~

Nếu một người có 5 searches và 8 views, JOIN có thể tạo **40 dòng** chỉ cho người đó. Điều này không có nghĩa có 40 người đi từ search sang view.

Một khung gần cú pháp PostgreSQL đáng tin hơn cho **hai bước đầu**:

~~~sql
-- PSEUDOCODE: canonical_events đã dedup theo event_id, schema QA.
WITH cohort AS (
    SELECT user_id, created_at AS signup_at
    FROM users
    WHERE created_at >= TIMESTAMPTZ '2026-10-05 00:00:00+00'
      AND created_at <  TIMESTAMPTZ '2026-10-12 00:00:00+00'
      AND is_test_user = FALSE
),
first_search AS (
    SELECT
        c.user_id,
        MIN(e.event_time) AS search_at
    FROM cohort c
    JOIN canonical_events e
      ON e.user_id = c.user_id
     AND e.event_name = 'search_performed'
     AND e.event_time > c.signup_at
     AND e.event_time < c.signup_at + INTERVAL '2 days'
    GROUP BY c.user_id
),
first_valid_view AS (
    SELECT
        s.user_id,
        MIN(e.event_time) AS view_at
    FROM first_search s
    JOIN cohort c ON c.user_id = s.user_id
    JOIN canonical_events e
      ON e.user_id = s.user_id
     AND e.event_name = 'listing_viewed'
     AND e.event_time > s.search_at
     AND e.event_time < c.signup_at + INTERVAL '4 days'
    GROUP BY s.user_id
)
SELECT
    COUNT(*) AS signed_up,
    COUNT(s.user_id) AS searched,
    COUNT(v.user_id) AS viewed_after_search
FROM cohort c
LEFT JOIN first_search s ON c.user_id = s.user_id
LEFT JOIN first_valid_view v ON c.user_id = v.user_id;
~~~

`MIN(e.event_time)` ở `first_valid_view` lấy **view sớm nhất đáp ứng sau search**, khác `MIN` mọi view toàn lịch sử. Các bước booking/payment/confirmation cần áp dụng logic tương tự, đồng thời ràng buộc **cùng booking_id và payment transaction**. Khung SQL này **chỉ minh họa S0–S2**, không phải truy vấn sản xuất hoàn chỉnh hoặc bộ kiểm tra cho mọi nhánh.

## 21. Dashboard: tách tỷ lệ, số rơi và thời gian

Một dashboard hữu ích nên có **ba lớp**:

### 21.1. Lớp kết quả

- **600/1.500 = 40,00%** người mới đạt strict booking confirmed trong 14 ngày.
- **60,00%** chưa đạt trong cửa sổ (không đồng nghĩa đã mất khách vĩnh viễn).
- Biến động theo **cohort signup tuần/ngày**, chỉ so các cohort đã trưởng thành.

### 21.2. Lớp các bước

Một bảng hoặc funnel bar có:

- Tên chặng và định nghĩa sự kiện.
- **Số người đạt**, **stage conversion**, **cumulative conversion**.
- **Số người chưa qua bước**, **drop-off %**.
- Cửa sổ và trạng thái chất lượng dữ liệu.

Nên đánh dấu khác nhau:

- **300 người** rơi ở **detail → start**: lớn nhất về count.
- **30,00%** rơi ở **start → payment**: lớn nhất về tỷ lệ.

### 21.3. Lớp thời gian và chẩn đoán

- Median, p90 thời gian từng cặp bước, kèm **`n_completed`**.
- Phân phối **thời gian đến booking** cho cohort trưởng thành; với cohort chưa trưởng thành, dùng time-to-event/censoring phù hợp.
- Các lỗi `payment_attempt_failed`, `booking_confirmation_failed`, tracking missing, retries, time lag.
- Nút phân khúc theo thiết bị/nguồn/loại dịch vụ **có mẫu số**; không công bố nhóm quá nhỏ khi có rủi ro riêng tư.

Không trộn **thời gian (giờ)** với **conversion (%)** trên một trục tung hoặc dùng hai trục tùy ý để gợi tương quan.

## 22. Biểu đồ nên dùng thế nào?

### 22.1. Funnel bar hoặc bảng chặng

Một biểu đồ thanh ngang cho số người ở S0–S5 từ **0 tới 1.500**, gắn nhãn **`n` và % trên cohort**. Bảng cạnh bên cho **conversion/drop-off có điều kiện** giúp tránh việc nhìn chiều dài thanh rồi suy tỷ lệ rơi từ chặng trước không đúng.

### 22.2. Bar cho drop-off

Vẽ riêng:

- Drop-off **count** (người) theo chặng.
- Drop-off **rate** (%) theo chặng.

Hai biểu đồ trả lời hai câu hỏi khác nhau và có thể có **chặng đứng đầu khác nhau**.

### 22.3. Distribution/time-to-step

Để hiểu thời gian:

- Box plot/histogram của **duration among completers**: ghi rõ đây là tập đã hoàn tất.
- Cumulative completion curve theo **giờ từ signup**: cho thấy % toàn cohort đạt đích theo mốc thời gian, cần đủ theo dõi.
- Nếu có censoring, dùng biểu đồ sống sót/tích lũy xác suất theo phương pháp phù hợp thay vì coi người chưa hoàn tất là thời gian vô hạn.

Đừng bỏ các duration rất dài chỉ để làm median nhìn nhanh hơn; cần quy tắc loại dữ liệu bất thường dựa trên **lỗi đo và đặc tính nghiệp vụ**, không dựa trên kết quả mong muốn.

## 23. Phân khúc funnel mà không tạo kết luận nhân quả giả

Có thể phân rã theo **thiết bị ban đầu**, nguồn signup, nhóm dịch vụ hoặc loại người dùng, miễn là:

- Phân khúc được định nghĩa trước hoặc ghi rõ là **exploratory**.
- Các nhóm có cùng điều kiện eligible, cửa sổ và metric.
- Hiển thị **tử số/mẫu số** cùng tỷ lệ; không chỉ hiển thị %.
- Kiểm tra khác biệt về **quy mô, mức độ nhu cầu, giá, khu vực, mùa vụ**.
- Không dùng các biến chịu tác động của thay đổi sản phẩm làm điều kiện lọc nếu muốn ước lượng ITT.

### 23.1. Ví dụ độc lập về mẫu số

Giả sử ở một phân tích riêng:

| Thiết bị | Đã bắt đầu đặt | Thanh toán thành công | Success rate |
| --- | ---: | ---: | ---: |
| Desktop | **600** | **450** | **75,00%** |
| Mobile | **300** | **180** | **60,00%** |
| Tổng | **900** | **630** | **70,00%** |

Chênh Desktop–Mobile:

\[
\frac{450}{600}-\frac{180}{300}
=\boxed{+15{,}00\text{ điểm phần trăm}}.
\]

Số người chưa thanh toán trong từng nhóm là:

\[
600-450=150,\qquad300-180=120.
\]

Vậy **Desktop mất 150 người**, **Mobile mất 120 người**. Mặc dù tỷ lệ bỏ dở trên Mobile cao hơn (**40% so với 25%**), số người bỏ dở ở Desktop lại lớn hơn vì có nhiều người đi vào chặng hơn. Điều này minh họa lý do phải đọc **cả count và rate** thay vì chỉ nhìn phần trăm.

Nếu dữ liệu tổng này phù hợp cohort chính, nó vẫn chỉ là **phân nhóm quan sát**: Mobile có thể thu hút người dùng và loại dịch vụ khác Desktop. Không kết luận đổi UI Mobile sẽ tăng success rate đúng **15 pp**.

### 23.2. Tính độ bất định khi có mục tiêu kiểm định

Nếu giả định mỗi người độc lập và tỷ lệ thành công theo Bernoulli, sai số chuẩn xấp xỉ của conversion \(600/1500=0{,}40\):

\[
SE(\hat p)
\approx\sqrt{\frac{0{,}4(1-0{,}4)}{1500}}
\approx0{,}01265.
\]

Khoảng Wald 95% minh họa:

\[
0{,}40\pm1{,}96(0{,}01265)
\approx\boxed{[37{,}52\%;42{,}48\%]}.
\]

Khoảng này chỉ mô tả **bất định lấy mẫu theo giả định độc lập**; nó không tự phản ánh bias do tracking, lựa chọn cohort, missingness, mùa vụ hoặc tương quan giữa các thành viên/tài khoản. Và vì không có A/B, nó **không phải khoảng tin cậy của hiệu ứng một cải tiến sản phẩm**.

## 24. Ưu tiên thay đổi từ số liệu: một kịch bản, không phải dự báo

Giả sử muốn cải thiện chặng **chi tiết → bắt đầu đặt** từ **75% lên 80%** trên 1.200 người đã xem chi tiết, và **giả sử thuần cơ học** các chặng downstream không đổi:

\[
N_{\mathrm{started,new}}
=1200\times80\%
=960.
\]

Sau đó giả sử payment success vẫn **70%**, confirmation sau payment vẫn \(600/630\approx95{,}24\%\):

\[
\begin{aligned}
N_{\mathrm{confirmed,new}}
&\approx960\times0{,}70\times\frac{600}{630}\\
&=\boxed{640}.
\end{aligned}
\]

So với 600 hiện tại, tăng **40 booking confirmed** trong cohort 1.500, tương đương:

\[
\frac{640-600}{1500}
=\boxed{+2{,}67\text{ điểm phần trăm toàn cohort}}.
\]

**Đây chỉ là phép tính scenario**, không phải dự báo chắc chắn. Những người mới vào checkout có thể có propensity thanh toán khác, giá dịch vụ có thể đổi, sự cố checkout có thể nặng hơn khi lưu lượng tăng, và cải tiến UI có thể ảnh hưởng cả các chặng trước. Không báo “chỉ cần tăng +5 pp ở bước này sẽ thêm 40 booking” như một kết quả thực nghiệm.

### 24.1. Sửa lỗi kỹ thuật khác với chứng minh uplift

Nếu `payment_attempt_failed` tăng đột biến và hệ thống xác định được lỗi gateway, cần xử lý sự cố theo quy trình vận hành. **Số người gặp lỗi** là phạm vi ảnh hưởng khả dĩ, không tự là **số booking có thể cứu**.

Để chứng minh một thay đổi form checkout **gây tăng conversion**, cần thử nghiệm hoặc thiết kế so sánh hợp lệ, đo primary KPI tới xác nhận và guardrail:

- Payment failure rate, lỗi timeout, phản hồi support.
- Booking confirmation delay và các case **đã thu tiền nhưng chưa xác nhận**.
- Hoàn tiền, chargeback, cancellation, khiếu nại.
- Giá trị booking, lợi nhuận hoặc chất lượng dịch vụ sau xác nhận.

**Đừng chỉ tối ưu lượt bấm “Thanh toán”**: một checkout tạo thêm click nhưng giảm confirmed bookings có thể gây hại.

## 25. Thiết kế A/B để kiểm chứng giả thuyết

Giả sử nhóm sản phẩm muốn thử **hiển thị tổng giá và điều kiện hủy rõ hơn trên trang chi tiết** nhằm tăng tỷ lệ từ xem chi tiết tới đặt chỗ.

| Thành phần | Cách định nghĩa phù hợp |
| --- | --- |
| Đơn vị randomize | `user_id` hoặc đơn vị cao hơn nếu người dùng tương tác/ảnh hưởng lẫn nhau. |
| Đối tượng | Người dùng mới đủ điều kiện được phân bổ **trước outcome**, không lọc sau khi nhìn kết quả. |
| A | Trang chi tiết hiện tại. |
| B | Trang chi tiết hiển thị tổng giá và điều kiện hủy rõ hơn. |
| **Primary KPI** | **Confirmed booking trong 14 ngày / tất cả người được phân bổ đủ điều kiện**. |
| Secondary | View → start, start → payment, time-to-booking, bounce/scroll phù hợp. |
| Guardrail | Hủy/hoàn tiền, hỗ trợ, complaint, thanh toán lỗi, latency, thời gian xác nhận. |
| Cửa sổ | 14 ngày từ signup/assignment theo hợp đồng đã khóa; cộng độ trễ ingestion. |
| QA | SRM theo đơn vị gán, lặp assignment, event coverage, currency, đúng schema. |

### 25.1. Selection bias khi phân tích riêng “đã xem chi tiết”

Nếu B làm thay đổi xác suất **người dùng xem trang chi tiết**, việc so chỉ những người đã xem chi tiết là điều kiện **sau randomization** và có thể làm mất tính so sánh từ gán ngẫu nhiên. Primary nên giữ **intention-to-treat (ITT)** trên toàn quần thể được phân bổ đúng thiết kế; chặng view→start chỉ là **metric cơ chế/thứ cấp** trừ khi thiết kế định trước tập eligible tại trước khi gán.

### 25.2. Thời gian và conversion phải đọc cùng nhau

Một phiên bản có thể:

- Tăng confirmed conversion nhưng median time-to-booking dài hơn do có thêm người cần cân nhắc.
- Giảm median among converters nhưng conversion tổng giảm do chỉ còn những người quyết tâm nhất.
- Giảm checkout duration nhưng tăng payment failures.

Vì vậy quyết định rollout cần xem **chênh confirmed conversion kèm bất định**, **time-to-value** và guardrail; không chọn phiên bản chỉ từ một percentile có điều kiện.

## 26. Chất lượng dữ liệu và những bẫy khó nhận biết

### 26.1. Checklist trước khi tính funnel

| Kiểm tra | Câu hỏi | Rủi ro |
| --- | --- | --- |
| Cohort gốc | `account_created` có đúng người mới, không test/bot? | Mẫu số sai. |
| Unit | Một user hay nhiều phiên/booking? | Đếm trùng người. |
| Maturity | Mọi user đủ 14 ngày + watermark chưa? | Rơi giả ở cohort mới. |
| Canonical events | Thành công từ backend hay click trên UI? | Chuyển đổi ảo. |
| Event ID | Có retry trùng, payload mâu thuẫn không? | Count phóng đại. |
| Strict order | Có first qualifying event đúng thứ tự/deadline? | Funnel sai. |
| Business keys | Payment/confirmation có thuộc **cùng booking_id**? | Nối nhầm giao dịch. |
| Time zone | Mọi timestamp được chuẩn hóa UTC? | Duration âm/sai kỳ. |
| Alternatives | Có deep link, đặt trực tiếp hoặc trả sau? | Strict funnel thiếu đường thật. |
| Sample selection | Có loại người đã không chuyển đổi sau gán? | Selection bias. |
| Tracking completeness | Event missing lệch theo platform? | Rơi giả theo thiết bị. |
| Security/privacy | Có dùng ID giả, giới hạn PII và quyền truy cập? | Rủi ro dữ liệu cá nhân. |
| Schema changes | KPI có đổi nghĩa giữa các cohort? | Xu hướng giả. |

### 26.2. Sự kiện cùng timestamp

Nếu backend ghi `booking_started`, `payment_succeeded` cùng timestamp giây, điều kiện `event_time > previous` trong mã minh họa có thể loại event hợp lệ. Hệ thống thật nên dùng **transaction sequence number** hoặc timestamp chính xác hơn nếu hai trạng thái có quan hệ trước–sau, và đặt chính sách rõ với sự kiện đồng thời. **Không nới điều kiện hậu kiểm** chỉ để tăng số chuyển đổi.

### 26.3. Lượng event giảm không nhất thiết người rời đi

Một thay đổi SDK có thể làm mất `listing_viewed` trên một phiên bản app. Khi đó strict funnel giảm mạnh ở S2 nhưng **booking thật của backend không đổi**. Đối soát event với nguồn nghiệp vụ và so tỷ lệ thiếu ID theo platform giúp phân biệt **giảm sử dụng** với **giảm ghi nhận**.

## 27. Một mẫu báo cáo cho người ra quyết định

> Trong cohort giả định **1.500 người dùng mới** đăng ký **05–11/10/2026**, đã đủ thời gian theo dõi 14 ngày, **600 người (40,00%)** đi đúng chuỗi đăng ký → tìm kiếm → xem chi tiết → bắt đầu đặt → thanh toán → xác nhận. Chặng **xem chi tiết → bắt đầu đặt** mất nhiều người nhất (**300/1.200 = 25,00%**), còn chặng **bắt đầu đặt → thanh toán** có tỷ lệ bỏ dở cao nhất (**270/900 = 30,00%**). Trong fixture thời gian giả định, median **xem chi tiết → bắt đầu đặt** của người hoàn tất chặng là **24,5 giờ**, p90 **43 giờ**; median **từ signup tới confirmation** trong 600 người thành công là **49,25 giờ**. Các độ trễ chỉ mô phỏng phương pháp, chưa phản ánh khách thật. Nhóm sản phẩm nên kiểm tra chất lượng event, lỗi checkout và nhu cầu của người xem chi tiết, rồi dùng A/B hoặc thiết kế đánh giá phù hợp trước khi gắn một con số uplift cho giải pháp.

**Không viết:** “300 người rơi ở trang chi tiết, vì vậy chỉ cần thêm CTA là có thêm 300 booking”. Funnel đo **hành vi quan sát và thời hạn**, không đo sẵn **nguyên nhân**.

## 28. Các sai lầm thường gặp

1. **Coi event count là số người**, bỏ qua tìm kiếm lặp, nhiều bookings và payment retries.
2. **Dùng số người ở S4 chia cho toàn cohort rồi gọi là stage conversion S3→S4**; phải ghi đúng mẫu số.
3. **Cộng các drop-off rates** với mẫu số khác nhau để tính rơi toàn funnel.
4. **Chỉ nhìn chặng rơi nhiều người nhất** mà không nhìn tỷ lệ rơi, mức độ có thể sửa và giá trị đầu ra.
5. **Đếm click “Thanh toán” là payment success**, không đối soát gateway/billing.
6. **Đếm payment success là booking confirmed**, bỏ qua 30 người chưa xác nhận trong ví dụ.
7. **Lấy MIN event time toàn lịch sử** và bỏ người có một sự kiện sớm nhưng còn sự kiện hợp lệ sau đó.
8. **Ghép payment của booking khác** chỉ nhờ `user_id` và thứ tự thời gian, thiếu khóa booking.
9. **Gọi open funnel là strict funnel** hoặc thay quy tắc thứ tự mà không đổi định nghĩa KPI.
10. **Không xử lý cohort chưa đủ 14 ngày**, tạo tỷ lệ conversion thấp giả.
11. **Điền người chưa thanh toán thành duration vô hạn** rồi tính median tùy ý.
12. **Lấy median trên successful users để mô tả tất cả** những người đã bắt đầu checkout.
13. **Cộng median chặng để ước lượng median toàn hành trình**, bất chấp mẫu số và tương quan khác nhau.
14. **Dùng `received_at` thay `event_time`**, tạo duration và thứ tự sai khi webhook đến trễ.
15. **Đổi time zone mà không cập nhật cohort boundaries**.
16. **Không báo n của percentile**, khiến p90 từ 6 người trông chắc chắn như p90 từ 6.000 người.
17. **So mobile/desktop rồi kết luận lỗi UI** mà không xét khác biệt người dùng và tracking.
18. **Chỉ tối ưu click bước giữa**, khiến confirmed bookings hoặc chất lượng giao dịch giảm.
19. **Thấy kết quả có CI nhỏ rồi cho là causal effect** dù chỉ là so sánh quan sát.
20. **Không có guardrail** khi thử thay đổi checkout, dẫn tới nhiều payment errors và hoàn tiền.

## 29. Bài tập vận dụng

**Bài 1–14** sử dụng chính bộ số liệu **1.500 người/7 ngày** và hợp đồng funnel S0–S5. **Bài 15–20** là tình huống độc lập hoặc câu hỏi thiết kế, không được cộng các ca riêng vào số liệu chính.

1. Định nghĩa đơn vị phân tích và cohort trong bài. Vì sao một người có năm searches không làm mẫu số stage search tăng thêm năm?
2. Viết tên và thứ tự sáu chặng S0–S5; mốc giới hạn của `booking_confirmed` được tính từ đâu?
3. Tính tỷ lệ chuyển bước **S0→S1**, **S1→S2** và **S2→S3**.
4. Tính tỷ lệ chuyển bước **S3→S4** và **S4→S5**.
5. Tính cumulative conversion tại S2, S3, S4, S5 trên cohort S0.
6. Tính drop-off **count** và **rate** ở từng chặng; chặng nào đứng đầu theo count và chặng nào đứng đầu theo rate?
7. Tính drop-off toàn funnel bằng hai cách. Tại sao không cộng các drop-off rates theo chặng?
8. Một user có `listing_viewed` lúc 08:00, `search_performed` lúc 09:00 và `listing_viewed` lần nữa lúc 10:00. Nếu signup hợp lệ trước đó, view nào dùng cho strict S1→S2?
9. Vì sao 630 người payment success không có nghĩa 630 booking đã được xác nhận? 30 người còn lại cần kiểm tra điều gì?
10. Từ bảng timing, median và p90 của **view→booking start** và **booking start→payment** là bao nhiêu? Mẫu số mỗi percentile là gì?
11. Tổng median năm chặng giữa là bao nhiêu giờ? Có bằng median signup→confirmation không, và vì sao?
12. Tại sao không gọi p90 **69,25 giờ của 600 người confirmed** là “90% của cả 1.500 người đã đặt trong 69,25 giờ”?
13. Nếu chặng view→start tăng giả định từ 75% lên 80%, các chặng downstream giữ nguyên, tính số confirmed **kịch bản** và tăng pp trên cohort. Vì sao đây chưa phải dự báo tác động?
14. Nêu ít nhất bốn kiểm tra QA cần chạy trước khi đọc funnel và duration.
15. **Tình huống riêng:** hai phiên của một người đều có `booking_started`, lần đầu payment fail, lần sau payment success. Khi tính KPI theo người và theo payment attempt, số liệu có thể khác thế nào?
16. **Tình huống riêng:** 200 người signup hôm qua, 20 người đã confirmed. Có được báo 180 người thất bại trong 14 ngày không? Cách thể hiện sớm nào trung thực hơn?
17. **Tình huống riêng:** một `payment_succeeded` được webhook gửi lại 4 lần với cùng `event_id`. Raw và canonical chứa bao nhiêu bản sự kiện logic?
18. **Tình huống riêng:** thời gian chuyển bước của năm người là [1, 2, 3, 4, 30] giờ. Tính mean và median; nên báo thêm gì để mô tả đuôi dài?
19. Thiết kế sơ bộ một A/B để cải thiện trang chi tiết: đơn vị gán, primary KPI, secondary, thời hạn, guardrail và rủi ro khi lọc người đã xem chi tiết sau gán.
20. Viết bốn đến sáu câu báo cáo cho quản lý gồm **kết quả toàn funnel, chặng rơi theo count/rate, thời gian, giới hạn và hướng kiểm chứng**.

### Tự đối chiếu

1. Đơn vị là **`user_id` mới**, một người một lần/chặng. Cohort signup thành công **05–11/10/2026 UTC**, đủ điều kiện và được theo dõi 14 ngày. Năm searches chỉ là năm event, vẫn **một người**.
2. S0 `account_created` → S1 `search_performed` → S2 `listing_viewed` → S3 `booking_started` → S4 `payment_succeeded` → S5 `booking_confirmed`. Deadline S5 là **trước \(t_0+14\) ngày** với \(t_0\) là signup, cùng thứ tự.
3. \(1350/1500=\boxed{90,00\%}\), \(1200/1350=\boxed{88,89\%}\), \(900/1200=\boxed{75,00\%}\).
4. \(630/900=\boxed{70,00\%}\), \(600/630\approx\boxed{95,24\%}\).
5. \(1200/1500=\boxed{80,00\%}\); \(900/1500=\boxed{60,00\%}\); \(630/1500=\boxed{42,00\%}\); \(600/1500=\boxed{40,00\%}\).
6. S0→S1: **150/1.500 = 10,00%**; S1→S2: **150/1.350 = 11,11%**; S2→S3: **300/1.200 = 25,00%**; S3→S4: **270/900 = 30,00%**; S4→S5: **30/630 = 4,76%**. Lớn nhất **count: S2→S3 (300)**, **rate: S3→S4 (30%)**.
7. \(1500-600=900\) người, \(900/1500=\boxed{60,00\%}\); hoặc \(1-(0,9\times1200/1350\times0,75\times0,70\times600/630)=60\%\). Không cộng rate vì **mẫu số khác nhau**.
8. Dùng view lúc **10:00**, vì xảy ra **sau search 09:00**; view lúc 08:00 không thỏa strict order. Còn phải xét deadline.
9. Có **30/630** người payment success chưa có confirmation trong strict window. Kiểm tra trạng thái booking/billing có cùng booking ID, sự cố xác nhận, event thiếu, đến muộn, chính sách hoàn/giải quyết.
10. View→start **median 24,5 giờ, p90 43 giờ** trên **900** người đạt S3; start→payment **median 2,75 giờ, p90 5,75 giờ** trên **630** người đạt S4.
11. \(11+9+24,5+2,75+0,75=\boxed{48\text{ giờ}}\), còn median signup→confirmation là **49,25 giờ**; median của tổng **không bằng tổng median** nói chung, mẫu người từng cặp cũng khác.
12. P90 69,25 giờ chỉ xét **600 người confirmed**, không bao gồm **900 người chưa confirmed**; toàn cohort chỉ **40%** đạt đích trong 14 ngày, nên không thể nói 90% toàn cohort đã hoàn tất ở mốc đó.
13. \(1200(0,80)=960\) bắt đầu; \(960(0,70)(600/630)=\boxed{640}\) confirmed, tăng **40** so với 600, tức \(40/1500=\boxed{+2,67\text{ pp}}\). Đây là giả định downstream giữ nguyên, chưa có bằng chứng thay đổi sản phẩm tạo ra uplift như vậy.
14. Ví dụ: cohort đủ 14 ngày và event watermark; uniqueness `user_id`/`event_id`; backend confirmation thay click; timestamp UTC và strict order; thanh toán/confirmation cùng `booking_id`; nhánh khác; xử lý SDK missing.
15. KPI theo **người** có thể đếm **1 người đã bắt đầu đặt và 1 người thanh toán thành công**; KPI theo attempt có **2 attempts, 1 success và 1 failure**, tỷ lệ attempt success **50%**, không đồng nghĩa user conversion 50%.
16. **Không**. Người mới một ngày chưa đủ 14 ngày. Báo **20 xác nhận đã quan sát tính đến ngày 1** và nêu pending; hoặc dùng time-to-event/censoring phù hợp, chờ cohort trưởng thành cho KPI 14 ngày.
17. Raw nhận **4 bản**, canonical **1 business event** nếu cùng ID/payload logic và dedup đúng.
18. Mean \((1+2+3+4+30)/5=\boxed{8\text{ giờ}}\); median là **3 giờ**. Cần thêm p90, histogram/box plot, `n` và giải thích duration 30 giờ.
19. Ví dụ randomize theo **user** trước exposure; primary **confirmed booking/assigned eligible user trong 14 ngày**; secondary view→start và time-to-booking; guardrail payment failure, refund/cancel, latency, complaint. Nếu B ảnh hưởng việc xem trang chi tiết, lọc **đã xem sau gán** tạo selection bias; primary cần ITT trên tập được gán theo thiết kế.
20. Ví dụ: “Cohort giả định gồm **1.500 người dùng mới** đã trưởng thành 14 ngày có **600 người (40,00%)** đi đúng strict funnel tới xác nhận đặt chỗ. Chặng **xem chi tiết → bắt đầu đặt** mất nhiều người nhất (**300/1.200 = 25%**), còn **bắt đầu đặt → thanh toán** có tỷ lệ bỏ dở cao nhất (**270/900 = 30%**). Trong dữ liệu thời gian được dựng để học, median **view→start 24,5 giờ** trên 900 người hoàn tất và median **signup→confirmation 49,25 giờ** trên 600 người thành công; không suy chúng là thời gian của toàn cohort. Cần đối soát event/billing, đường đi thay thế và dữ liệu chưa trưởng thành; sau đó điều tra nguyên nhân và A/B trang chi tiết hoặc checkout theo primary confirmed booking 14 ngày, guardrail rõ.”

## Ghi nhớ

**Funnel không chỉ là các cột giảm dần.** Hãy chốt **cohort, grain, thứ tự sự kiện, deadline và nguồn thành công đáng tin** trước khi tính. **Stage conversion** lấy số qua bước chia người đã đạt bước trước; **cumulative conversion** lấy số qua bước chia cohort gốc; **drop-off count** là chênh số người, còn **drop-off rate** chia cho người vào chặng. Trong ví dụ **1.500 người**, toàn funnel đạt **600/1.500 = 40%**, chặng **xem chi tiết → bắt đầu đặt** mất nhiều người nhất (**300**), còn **bắt đầu đặt → thanh toán** có tỷ lệ bỏ dở cao nhất (**30%**). Với thời gian, phải dùng **first qualifying event**, UTC, duration đúng thứ tự, báo **median/p90 kèm n**, và phân biệt **người đã hoàn tất** với người còn **censored**. Những số liệu này giúp xác định **nơi cần điều tra**, nhưng chỉ một kế hoạch kiểm chứng cùng **quality QA và guardrail** mới giúp đưa ra khuyến nghị tác động đáng tin.
