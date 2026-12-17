# Giới thiệu survival analysis khi thời gian rời bỏ bị kiểm duyệt

> **Ý chính:** Trong cohort analytics, tài khoản chưa rời bỏ ở thời điểm chốt số liệu có thể vẫn rời bỏ sau đó. **Không quan sát được sự kiện** không đồng nghĩa **sự kiện sẽ không bao giờ xảy ra**. Survival analysis (*phân tích thời gian tới sự kiện*) giữ lại thời gian đã theo dõi của mỗi đơn vị và phân biệt **đã xảy ra sự kiện** với **bị kiểm duyệt (censored)** để mô tả phân phối thời gian rời bỏ có căn cứ hơn.

Đây là bài thuộc chương **Cohort và giữ chân** của module **DATA_ANALYTICS**. Module hướng tới chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Survival analysis đặc biệt quan trọng khi các cohort được theo dõi trong **những khoảng thời gian dài ngắn khác nhau**.

**Mục tiêu học tập:** Sau bài này, bạn có thể: (1) xác định `t0`, event, duration, censoring và risk set; (2) tính tay đường Kaplan–Meier; (3) đọc survival, cumulative event probability, hazard, median và restricted mean survival time; (4) nhận diện giới hạn do censoring mang thông tin, dữ liệu thiếu, cohort mix, left truncation và competing risks; (5) thực hành Python/pandas và R/survival; (6) phân biệt phân tích mô tả thời gian rời bỏ với tác động nhân quả của sản phẩm.

**Toàn bộ dữ liệu, người dùng và mốc ngày trong bài đều là giả định nhằm học tập**, không phản ánh hệ thống hay khách hàng thật. Mã minh họa chưa được chạy trên dữ liệu production.

## 1. Một bài toán giữ chân không đủ thông tin nếu chỉ nhìn số đã rời bỏ

Giả sử một nền tảng cho thuê có tính năng **lưu tìm kiếm và nhận thông báo listing**. Người dùng chủ động bật dịch vụ; một số người sau đó **tắt dịch vụ lưu tìm kiếm**. Đội sản phẩm hỏi:

> “Bao nhiêu người vẫn chưa tắt dịch vụ sau 7 ngày, 9 ngày? Thời gian trung vị tới lần tắt đầu tiên là bao lâu?”

Khi chốt số ngày 15/12, một user đã bật dịch vụ 12 ngày nhưng chưa tắt, trong khi user khác mới bật 3 ngày cũng chưa tắt. Cả hai có trạng thái “chưa tắt” tại snapshot, nhưng **thông tin về khả năng duy trì tới ngày 9 khác nhau**.

Nếu chỉ lấy `số người đã tắt / tổng người đã bật`, ta trộn các độ dài follow-up, có thể đánh giá sai nguy cơ rời bỏ ở một mốc thời gian cụ thể. Survival analysis đo **thời gian tính từ cùng một loại mốc bắt đầu**, đồng thời xử lý người mà thời gian sự kiện thật chưa quan sát đủ.

### 1.1. Sự kiện là gì? Phải định nghĩa trước

*Survival* có nghĩa **chưa xảy ra sự kiện đã được định nghĩa**, không phải chỉ dùng cho sinh tồn y khoa.

| Câu hỏi | `t=0` hợp lý | Event | Ý nghĩa `S(t)` |
|---|---|---|---|
| Thời gian tới hủy dịch vụ saved search | Khi bật dịch vụ | Tắt dịch vụ lần đầu | Xác suất chưa tắt |
| Thời gian tới đóng tài khoản | Khi đủ điều kiện/onboard | Đóng tài khoản được backend xác nhận | Xác suất chưa đóng |
| Thời gian tới booking đầu tiên | Khi đăng ký hoặc vào cohort | Booking hợp lệ đầu tiên | Xác suất **chưa booking** |
| Thời gian tới thất bại thanh toán | Khi bắt đầu checkout | Lỗi có trạng thái nghiệp vụ | Xác suất chưa gặp lỗi theo định nghĩa |

Sự kiện **không phải lúc nào cũng xấu**. Với time-to-booking, `1-S(t)` có thể là xác suất đã booking tới `t` dưới các giả định phù hợp; với time-to-churn, `1-S(t)` phản ánh xác suất đã rời bỏ.

### 1.2. Không nên lấy “ngày hoạt động cuối” tùy tiện làm churn time

Một user không hoạt động 4 ngày rồi quay lại không nhất thiết đã churn. Nếu định nghĩa churn là **7 ngày liên tiếp không có meaningful action** thì phải quy định: (a) sự kiện được xác nhận khi đủ 7 ngày im lặng hay gán hồi tố về ngày cuối hoạt động; (b) user cuối kỳ có đủ 7 ngày theo dõi không; (c) tái kích hoạt được xử lý thế nào. Cách gán hồi tố dễ tạo **look-ahead bias**, vì cần chờ tương lai để kết luận quá khứ.

Để minh họa censoring mà không lẫn với inactivity, bài này dùng event trực tiếp có nguồn backend: **lần đầu người dùng chủ động tắt dịch vụ saved search**, chưa tính bật lại.

## 2. Hợp đồng đo lường: đơn vị, cửa sổ và thời điểm

| Thành phần | Quy ước của bộ ví dụ | Kiểm tra cần có |
|---|---|---|
| Population | 10 tài khoản đã bật tính năng, một episode/tài khoản | Bao gồm cả người **chưa tắt** |
| Thời điểm bắt đầu `t0` | `saved_search_enabled_at` | Không dùng ngày nhận event vào warehouse |
| Event | `first_saved_search_disabled_at` đã xác nhận | Lần đầu, có trạng thái commit hợp lệ |
| Chân trời theo dõi | Tới **15/12/2026 00:00 +07:00** | Đây là snapshot/cutoff, không phải sự kiện |
| Đơn vị thời gian | Ngày trôi qua = 86.400 giây | Timestamp timezone-aware |
| Censoring chính | Chưa thấy event trước cutoff, còn theo dõi được | Phân biệt với mất logging |
| Grain | Một dòng/tài khoản | Không nhân dòng bởi nhiều lần gửi event |

Ký hiệu `T_i` là **thời gian tới sự kiện thật** của user `i` và `C_i` là **thời gian tới khi ngừng quan sát**. Ta chỉ nhìn thấy:

\[
\boxed{Y_i=\min(T_i,C_i)},\qquad
\boxed{\delta_i=\mathbf 1(T_i\le C_i)}.
\]

Trong đó:

- `Y_i`: thời gian đã biết, tới sự kiện hoặc tới censoring.
- `\delta_i=1`: sự kiện xảy ra và được quan sát trong thời gian theo dõi.
- `\delta_i=0`: **right-censored** — biết người đó chưa xảy ra event trong khoảng đã theo dõi, không biết chính xác `T_i` sau đó.

Ví dụ: user A hủy sau 5 ngày có `Y=5,\delta=1`. User B mới bật 6 ngày và vẫn chưa hủy tại cutoff có `Y=6,\delta=0`. **Không đặt B có `T=\infty` và cũng không coi B đã hủy ngày 6.**

### 2.1. Censoring không phải “không có dữ liệu”

Người `Y=6,\delta=0` vẫn cung cấp **6 ngày đã sống sót**, tức thông tin có giá trị về tình trạng **chưa hủy** trước thời điểm 6. Một estimator phù hợp nên dùng thông tin này, thay vì xóa người đó hoặc coi họ chưa bao giờ có event.

## 3. Dữ liệu chính: 10 tài khoản, 5 event và 5 censor

Tất cả ngày đều thuộc năm **2026** và được chọn ở **00:00 theo Asia/Ho_Chi_Minh**. Cutoff chung là **15/12/2026 00:00 +07**. Trong bộ ví dụ, mọi account được theo dõi từ lúc bật dịch vụ; những ngày signup khác nhau không tạo left truncation theo **tuổi dịch vụ**.

| User | Bật dịch vụ | Thời điểm hủy / chốt | Duration `Y` (ngày) | Event `\delta` |
|---|---|---|---:|---:|
| u01 | 20/11 | 22/11 | **2** | **1** |
| u02 | 25/11 | 28/11 | **3** | **1** |
| u03 | 12/12 | 15/12 | **3** | **0** |
| u04 | 27/11 | 02/12 | **5** | **1** |
| u05 | 09/12 | 15/12 | **6** | **0** |
| u06 | 30/11 | 07/12 | **7** | **1** |
| u07 | 07/12 | 15/12 | **8** | **0** |
| u08 | 03/12 | 12/12 | **9** | **1** |
| u09 | 05/12 | 15/12 | **10** | **0** |
| u10 | 03/12 | 15/12 | **12** | **0** |

**Đối soát:**

- 10 tài khoản hợp lệ, **5 lần tắt quan sát được**: u01/u02/u04/u06/u08, ở ngày 2/3/5/7/9.
- **5 right-censored**: u03/u05/u07/u09/u10, ở ngày 3/6/8/10/12.
- u02 và u03 có **cùng duration=3** nhưng **khác trạng thái**. Nếu bỏ `event`, không thể phân biệt.
- Mỗi user có **một duration, một flag**, và `Y\ge0`.
- Tại ngày 3 có **một event và một censor cùng mốc**: phải xử lý đúng `n_j,d_j,c_j`.

### 3.1. Vì sao đây không phải một cohort cùng ngày lịch?

Các tài khoản bật dịch vụ vào **nhiều ngày lịch khác nhau**, rồi được căn về **tuổi sử dụng** từ `t0=0`. Việc gộp để ước lượng một đường survival giả định rằng sự khác nhau về ngày signup/mùa vụ không làm phép gộp sai đáng kể hoặc đã được giải quyết qua phân tầng/mô hình. Nếu tháng 11 và tháng 12 có sự thay đổi tính năng, giá hoặc kênh marketing, cần kiểm tra **calendar-cohort effects**.

### 3.2. Duration theo ngày trôi qua không phải chênh ngày lịch tùy tiện

Với timestamp đầy đủ:

\[
duration\_days=
\frac{observed\_end\_at-enabled\_at}{86.400\ \mathrm{giây}}.
\]

Hai event lúc 23:59 và 00:01 hôm sau cách nhau **2 phút**, không phải “1 ngày sống sót”. Trong bộ ví dụ, mọi mốc ở 00:00 nên số nguyên trong bảng là thời gian thực trôi qua đúng.

## 4. “5/10 đã rời bỏ” khác xác suất rời bỏ ở một ngày xác định

Một dashboard đơn giản báo:

\[
\frac{\text{người đã hủy tới cutoff}}{\text{toàn bộ cohort}}
=\frac5{10}=\boxed{50\%}.
\]

Đây là **tỷ lệ đã thấy event ở snapshot**. Nó **không** tự là tỷ lệ churn 7-day hay 9-day vì:

- u03 mới được quan sát **3 ngày**.
- u05 mới **6 ngày**.
- u07 mới **8 ngày**.
- Chỉ u09 và u10, trong nhóm censored, có theo dõi ít nhất **9 ngày**.
- Người đã hủy tại ngày 2 và người hủy ngày 9 có thời gian tới sự kiện khác nhau.

Nếu bỏ 5 người censored và báo “5/5 người còn lại hủy = 100%” thì còn sai hơn, vì chọn lọc chỉ những người được quan sát xảy ra event. Survival analysis sử dụng **toàn bộ thời gian còn nguy cơ** trong mẫu.

## 5. Hàm sống sót, biến cố tích lũy và hazard

Gọi `T` là thời gian tới **lần tắt dịch vụ đầu tiên**.

**Survival function:**

\[
\boxed{S(t)=P(T>t)}.
\]

**Cumulative event probability khi chỉ có một loại sự kiện cần xét và không có competing risks:**

\[
\boxed{F(t)=P(T\le t)=1-S(t)}.
\]

**Hazard tức thời** trong mô hình thời gian liên tục:

\[
\boxed{
h(t)=\lim_{\Delta t\downarrow0}
\frac{P(t\le T<t+\Delta t\mid T\ge t)}
{\Delta t}
}.
\]

Hazard có đơn vị `1/\text{thời gian}`, **không phải** tỉ lệ tích lũy đã hủy. Quan hệ thường dùng:

\[
H(t)=\int_0^t h(u)\,du,\qquad
\boxed{S(t)=e^{-H(t)}}.
\]

Trong bộ số thời điểm rời rạc, `d_j/n_j` tại mỗi event time là **xác suất xảy ra event có điều kiện còn nguy cơ ngay trước t**, không nên gọi là hazard liên tục một cách tùy tiện.

**Quan trọng:** Ở đây `S(7)` là xác suất **chưa chủ động tắt dịch vụ sau 7 ngày**. Nó **không bằng** D7 active retention (có meaningful action đúng ngày 7) nếu người dùng vẫn bật dịch vụ nhưng không hề mở app.

## 6. Kaplan–Meier: sử dụng tập nguy cơ thay vì denominator cố định

Với mỗi thời điểm xảy ra event hoặc censor:

- `n_j`: số người **còn nguy cơ ngay trước** thời điểm `t_j`;
- `d_j`: số event quan sát tại `t_j`;
- `c_j`: số censored tại `t_j`.

Ước lượng Kaplan–Meier:

\[
\boxed{
\widehat S(t)=
\prod_{t_j\le t}
\left(1-\frac{d_j}{n_j}\right).
}
\]

Chỉ `d_j>0` mới làm đường `S(t)` giảm. Censor không được coi là event, nhưng khiến risk set **từ các mốc sau** nhỏ đi.

### 6.1. Khi event và censor cùng một ngày

Ngày thứ **3** có u02 hủy và u03 censored. Theo quy ước KM cho tied times:

- Ngay trước `t=3`, cả hai vẫn thuộc risk set `n_3`.
- Dùng **`d_3=1`** để cập nhật survival.
- Sau ngày 3, rút **cả event lẫn censor** khỏi tập nguy cơ cho những ngày tiếp theo.

Nếu timestamps bị làm tròn về ngày, phải kiểm tra độ phân giải và policy ordering; không tự tạo thứ tự nhân quả chỉ từ ngày làm tròn.

## 7. Tính Kaplan–Meier thủ công: bảng risk sets

Bảng theo **số ngày kể từ bật dịch vụ**, không theo lịch. `\widehat S(t)` là survival ngay **sau mốc t**.

| `t` | Risk set `n_j` | Event `d_j` | Censor `c_j` | Survival sau t |
|---:|---:|---:|---:|---:|
| 0 | 10 | 0 | 0 | **1,0000** |
| **2** | **10** | **1** | 0 | **0,9000** |
| **3** | **9** | **1** | **1** | **0,8000** |
| **5** | **7** | **1** | 0 | **0,6857** |
| 6 | 6 | 0 | **1** | **0,6857** |
| **7** | **5** | **1** | 0 | **0,5486** |
| 8 | 4 | 0 | **1** | **0,5486** |
| **9** | **3** | **1** | 0 | **0,3657** |
| 10 | 2 | 0 | **1** | **0,3657** |
| 12 | 1 | 0 | **1** | **0,3657** |

**Bước 2:** Một event trên 10 at-risk:

\[
\widehat S(2)=1\times\frac9{10}=\boxed{0{,}9}.
\]

**Bước 3:** Trước mốc có 9 at-risk, 1 event và 1 censor:

\[
\widehat S(3)=0{,}9\times\frac89
=\boxed{0{,}8}.
\]

Sau mốc 3 còn `9-1-1=7` người. **Không** tính censor vào tử số event.

**Bước 5:**

\[
\widehat S(5)
=0{,}8\times\frac67
=\boxed{\frac{24}{35}\approx0{,}6857}.
\]

Ở ngày 6 chỉ có censor nên `S(6)=S(5)`, nhưng risk set trước ngày 7 chỉ còn **5**.

**Bước 7:**

\[
\widehat S(7)
=\frac{24}{35}\times\frac45
=\boxed{\frac{96}{175}\approx0{,}5486}.
\]

**Bước 9:** Censor ở ngày 8 làm risk set trước ngày 9 còn **3**:

\[
\widehat S(9)
=\frac{96}{175}\times\frac23
=\boxed{\frac{64}{175}\approx0{,}3657}.
\]

Xác suất hủy ước lượng tới ngày 9:

\[
\widehat F(9)=1-\widehat S(9)
=1-\frac{64}{175}=\frac{111}{175}
\approx\boxed{63{,}43\%}.
\]

**So sánh:** `63,43\%` là ước lượng **cumulative event probability** tại ngày 9 theo KM và giả định kiểm duyệt; `50\%` là tỷ lệ **event nhìn thấy trong snapshot** có follow-up không đồng đều. Không nói “63,43% của mười người này thực sự đã hủy”.

### 7.1. Vì sao đường survival không giảm ở các mốc censor?

Ngày 6/8/10/12 chỉ có censor. Họ **chưa hủy trong quãng đã quan sát**, vì vậy không có thêm nhân tử `(1-d_j/n_j)` khác 1. Song họ bị rút khỏi risk set cho các thời điểm tiếp theo.

### 7.2. Đường phẳng sau ngày 9 không chứng minh ai sẽ ở lại mãi

`S(10)=S(12)=S(9)` vì sau ngày 9 không có event mới được quan sát. Đến mốc 12, `10-5-5=0` người còn được theo dõi sau đó. **Không có dữ liệu** để tuyên bố `S(30)=0,3657`; tuyệt đối không ngoại suy 30 ngày từ đường phẳng trong mẫu chỉ theo dõi tối đa 12 ngày.

## 8. Median survival time và sự khác biệt với median của nhóm đã hủy

Ước lượng **median time-to-event** là mốc đầu tiên đường KM xuống `\le0{,}5`:

\[
\widehat t_{50}
=\inf\{t:\widehat S(t)\le0{,}5\}.
\]

Ở ngày 7: `S(7)\approx0{,}5486>0{,}5`. Ngày 9: `S(9)\approx0{,}3657\le0{,}5`. Do đó:

\[
\boxed{\widehat t_{50}=9\text{ ngày}}.
\]

Trong khi đó, **median chỉ trên các event quan sát** từ `(2,3,5,7,9)` là **5 ngày**. Đây là mô tả **có điều kiện đã hủy trước cutoff**, dễ thiên lệch về người hủy sớm, **không phải KM median**.

Nếu một cohort khác chỉ giảm survival tới 0,6 trước khi hết follow-up, **median chưa đạt (not reached)**. Không tự đặt median bằng ngày cuối hoặc bằng 0.

## 9. Restricted mean survival time: thời gian chưa hủy trong một chân trời

Một cách tóm tắt có đơn vị **ngày** là **restricted mean survival time (RMST)** đến `\tau`:

\[
\boxed{
\operatorname{RMST}(\tau)
=\int_0^\tau S(t)\,dt
=E[\min(T,\tau)].
}
\]

Với `\tau=10` ngày, KM là hàm bậc thang:

| Khoảng | Chiều rộng | `S(t)` trên khoảng | Diện tích |
|---|---:|---:|---:|
| [0,2) | 2 | 1 | 2,0000 |
| [2,3) | 1 | 0,9 | 0,9000 |
| [3,5) | 2 | 0,8 | 1,6000 |
| [5,7) | 2 | 24/35 | 1,3714 |
| [7,9) | 2 | 96/175 | 1,0971 |
| [9,10) | 1 | 64/175 | 0,3657 |
| **Tổng** | **10** | — | **7,3343** |

\[
\widehat{\operatorname{RMST}}(10)
=2+0{,}9+1{,}6+2\tfrac{24}{35}
+2\tfrac{96}{175}+\tfrac{64}{175}
\approx\boxed{7{,}33\text{ ngày}}.
\]

Đây là **số ngày trung bình chưa hủy được giới hạn tới ngày 10**, không phải mọi user dùng dịch vụ 7,33 ngày. Không tính mean survival không giới hạn khi tail chưa quan sát; hãy chọn `\tau` gắn với chân trời kinh doanh và có follow-up đủ hỗ trợ.

**Điểm thiết kế:** Hai nhóm A/B phải dùng **cùng `\tau`**, có risk set và độ chín dữ liệu phù hợp; không chọn `\tau` sau khi nhìn kết quả để tạo câu chuyện thuận lợi.

## 10. Độ bất định: số người còn nguy cơ quan trọng hơn đường đẹp

Survival `S(t)` được ước lượng từ mẫu và chịu **sampling uncertainty**, nhất là ở tail. Công thức Greenwood:

\[
\widehat{\operatorname{Var}}(\widehat S(t))
\approx \widehat S(t)^2
\sum_{t_j\le t}\frac{d_j}{n_j(n_j-d_j)}.
\]

Trong ví dụ tại ngày 9 có các event risk sizes `10,9,7,5,3` (mỗi lần một event):

\[
G(9)=
\frac1{10\cdot9}+\frac1{9\cdot8}
+\frac1{7\cdot6}+\frac1{5\cdot4}
+\frac1{3\cdot2}
\approx0{,}26548.
\]

\[
SE(\widehat S(9))
\approx\frac{64}{175}\sqrt{0{,}26548}
\approx\boxed{0{,}188}.
\]

Sai số chuẩn lớn so với `S(9)\approx0,366`. Đây chỉ là **xấp xỉ** trên một bộ dữ liệu 10 người. CI KM thường dùng biến đổi **log–log** hoặc phương pháp phù hợp để giới hạn kết quả trong [0,1]; không tự lấy `S\pm1,96SE` ở tail rồi diễn giải như khoảng chắc chắn.

Một đồ thị KM để ra quyết định nên có:

- Trục x: **ngày kể từ bật dịch vụ**; trục y: **xác suất chưa hủy**.
- **Đường bậc thang**, không nối đường chéo như time series bình thường.
- Dấu tick tại **thời điểm censor**, không làm đường giảm.
- **Số còn nguy cơ (number at risk)** dưới các mốc thời gian.
- CI phù hợp, định nghĩa event, cutoff, timezone, nguồn và phiên bản snapshot.

Ở ngày 9 chỉ **3 tài khoản còn nguy cơ**; cần cảnh giác với diễn giải đuôi đường cong.

## 11. Những dạng censoring khác và left truncation

| Cơ chế | Ta biết gì về sự kiện | Ví dụ |
|---|---|---|
| **Right-censoring** | Chưa xảy ra event trong `[0,C]`, sau đó không biết | User vẫn bật saved search tại cutoff |
| **Left-censoring** | Event đã xảy ra **trước** thời điểm biết, không rõ lúc nào | Import dữ liệu cũ cho biết account đã hủy, thiếu ngày hủy |
| **Interval-censoring** | Event trong `(L,R]`, không biết chính xác bên trong | Ngày 4 còn bật, ngày 8 phát hiện đã tắt |
| **Left truncation/delayed entry** | Chỉ được vào mẫu khi còn sống/đủ điều kiện tới một tuổi sử dụng `L` | Chọn chỉ account vẫn hoạt động vào ngày bắt đầu nghiên cứu, bỏ người hủy trước đó |

**Left truncation khác left-censoring.** Ở left truncation, những người không vượt qua thời điểm bắt đầu quan sát có thể **không được đưa vào mẫu**. Risk set phải xét **entry time** (ví dụ biểu diễn `(entry, exit, status)`), không giả định mọi người đều theo dõi từ 0.

Trong bộ ví dụ 10 tài khoản, các ngày signup khác nhau nhưng **tất cả được theo dõi từ lúc bật** và quy về `duration_since_enable`, do đó không có left truncation theo tuổi dịch vụ.

### 11.1. Điều gì khiến censoring có thông tin?

Nếu user mất tracking vì gỡ app, còn việc gỡ app liên quan mạnh với ý định rời bỏ, thì nhóm censored có thể có nguy cơ churn cao hơn người vẫn quan sát được. **Independent/non-informative censoring** không còn hợp lý, Kaplan–Meier thông thường có thể bị bias.

Administrative censoring tại một cutoff chung thuận lợi hơn, nhưng **không tự bảo đảm** non-informative nếu user gia nhập gần cutoff khác rất mạnh về mục đích, chiến dịch hoặc mùa vụ. Cần phân tầng, mô hình hoặc phân tích độ nhạy khi cần.

## 12. Những giả định tối thiểu trước khi tin đường KM

1. **t0 và event được đo đúng:** event tắt dịch vụ có trạng thái backend, xảy ra sau enable, không phải click chưa commit.
2. **Một đơn vị đúng grain:** một account/episode, không nhân hàng do join hoặc retries; time-to-first-event chỉ dùng sự kiện đầu.
3. **Censoring phù hợp:** trong nhóm có điều kiện quan sát tương tự, thời điểm mất theo dõi không mang thêm thông tin về time-to-event, hoặc phương pháp đã xử lý sự phụ thuộc đó.
4. **Quy định clock:** thời gian trôi qua tính trên timestamp timezone-aware; sự kiện đến muộn/backend reconciliation không làm thay đổi event flag sai.
5. **Cohort composition hợp lý:** không trộn người gia nhập sau release với trước release rồi coi hazard không đổi nếu lịch sử khác nhau.
6. **Có hỗ trợ tại thời điểm báo cáo:** không suy survival tới ngày 30 khi dữ liệu mới đạt 12 ngày.
7. **Outcome maturity:** nếu churn định nghĩa bằng bảy ngày im lặng, các user mới chỉ có ba ngày không thể bị coi là retained trọn bảy ngày.
8. **Không giả nhân quả:** KM chỉ là ước lượng survival, không nói giá, tính năng hay thông báo **gây ra** việc người dùng tắt dịch vụ.

**Kết luận phần nền tảng:** Hãy giữ `duration` **cùng** `event flag`, tính risk set trước mỗi mốc, và chỉ diễn giải survival ở chân trời có dữ liệu cùng giả định kiểm duyệt rõ ràng.

## 13. So survival với cohort retention thông thường

| Chỉ số | Định nghĩa | Câu hỏi |
|---|---|---|
| **D7 activity retention** | User có meaningful action đúng ngày tuổi thứ 7 / cohort đủ quan sát | Ai thật sự quay lại vào D7? |
| **Rolling retention** | User có activity tại hoặc sau một mốc tuổi | Ai quay lại từ mốc đó trở đi? |
| **`S(7)` time-to-disable** | Ước lượng xác suất chưa hủy saved search sau 7 ngày | Ai chưa có first-disable event? |
| **Event count / cohort size** | Người đã có event được quan sát / tổng người ở snapshot | Bao nhiêu event nhìn thấy ở thời điểm chốt? |
| **RMST(10)** | Diện tích survival trong 10 ngày | Trung bình bao nhiêu ngày chưa hủy, giới hạn ở ngày 10? |

Một tài khoản còn bật saved search nhưng không mở app ở D7 **đóng góp survival**, song **không đóng góp D7 active retention**. Đừng thay hai định nghĩa cho nhau.

### 13.1. Staggered signup và calendar-cohort effects

Người bật dịch vụ tháng 11 và tháng 12 đều được căn về `t=0` theo tuổi dịch vụ. Tuy nhiên, nếu sản phẩm/giá/kênh acquisition đổi giữa hai tháng, hazard có thể khác. Cần kiểm tra **cohort signup, thị trường, app version và nguồn traffic** trước khi diễn giải một đường gộp.

**Staggered entry theo ngày lịch không tự là left truncation**: ở bộ dữ liệu chính, tất cả được theo dõi từ thời điểm bật dịch vụ. Left truncation xảy ra khi nghiên cứu chỉ tuyển những người **đã sống sót tới một tuổi dịch vụ nhất định**, bỏ người đã hủy trước thời điểm nhập nghiên cứu.

## 14. Khi bài toán không phải một event một lần

### 14.1. Tái kích hoạt

Nếu có `enabled → disabled → enabled_again → disabled_again`, KM time-to-**first**-disable chỉ dùng **lần tắt đầu tiên**. Để nghiên cứu tổng thời gian dịch vụ đang bật hay nhiều lần tắt, cần mô hình **multi-state/recurrent events**, không cộng các lần hủy của cùng người như những cá thể độc lập.

### 14.2. Competing risks

**Kịch bản độc lập:** Một quy trình tìm nhà kết thúc với **booking thành công** hoặc **bỏ cuộc không booking**, hai trạng thái cuối loại trừ nhau. Nếu muốn xác suất tích lũy của **bỏ cuộc**, censor những người đã booking thành công rồi tính `1-\mathrm{KM}` có thể **ước lượng cao hơn cumulative incidence thực tế**. Dùng **cumulative incidence function (CIF)** hoặc competing-risk model phù hợp.

Không mặc định booking thành công là competing risk của **đóng tài khoản**: user vẫn có thể đóng tài khoản sau booking. Cần xem **state machine** và câu hỏi nghiên cứu.

### 14.3. Interval censoring

Nếu ngày 4 còn bật dịch vụ và tới ngày 8 mới thấy đã tắt, nhưng không có timestamp tắt thực, ta chỉ biết:

\[
T\in(4,8].
\]

Đây là **interval-censoring**; không nhập `T=8` như event exact chỉ vì ngày 8 là lần kiểm tra đầu tiên thấy trạng thái đã tắt.

## 15. Python: dựng input với đầy đủ censored users

Mã dùng **Python 3 + pandas/NumPy**, tạo lại 10 người trong bảng. Các mốc là nửa đêm theo `Asia/Ho_Chi_Minh`, nên duration theo ngày nguyên.

```python
import pandas as pd
import numpy as np

raw = pd.DataFrame([
    ("u01", "2026-11-20", "2026-11-22"),
    ("u02", "2026-11-25", "2026-11-28"),
    ("u03", "2026-12-12", None),
    ("u04", "2026-11-27", "2026-12-02"),
    ("u05", "2026-12-09", None),
    ("u06", "2026-11-30", "2026-12-07"),
    ("u07", "2026-12-07", None),
    ("u08", "2026-12-03", "2026-12-12"),
    ("u09", "2026-12-05", None),
    ("u10", "2026-12-03", None),
], columns=["user_id", "enabled_date", "disabled_date"])

tz = "Asia/Ho_Chi_Minh"
cutoff = pd.Timestamp("2026-12-15 00:00:00", tz=tz)
raw["enabled_at"] = (
    pd.to_datetime(raw["enabled_date"]).dt.tz_localize(tz)
)
raw["disabled_at"] = (
    pd.to_datetime(raw["disabled_date"], errors="coerce")
      .dt.tz_localize(tz)
)

assert len(raw) == 10 and raw["user_id"].is_unique
assert raw["enabled_at"].notna().all()
assert (raw["enabled_at"] < cutoff).all()
assert (
    raw["disabled_at"].isna()
    | (
        (raw["disabled_at"] >= raw["enabled_at"])
        & (raw["disabled_at"] < cutoff)
    )
).all()

raw["event"] = raw["disabled_at"].notna().astype(int)
raw["observed_end"] = raw["disabled_at"].fillna(cutoff)
raw["duration_days"] = (
    (raw["observed_end"] - raw["enabled_at"])
      .dt.total_seconds() / 86400
)

assert np.allclose(
    raw["duration_days"], [2, 3, 3, 5, 6, 7, 8, 9, 10, 12]
)
assert raw["event"].tolist() == [1,1,0,1,0,1,0,1,0,0]

cohort = raw[["user_id", "duration_days", "event"]].copy()
print(cohort.to_string(index=False))
```

**Tại sao `fillna(cutoff)`?** Chỉ vì ví dụ giả định trạng thái backend được theo dõi **đầy đủ tới cutoff** và `NA` trong `disabled_at` thật sự có nghĩa chưa hủy. Trong production, missing event có thể do lỗi logging hoặc mất khả năng quan sát sớm; cần `last_observable_at` riêng và kiểm tra informative censoring. Không lấy bảng chỉ chứa **5 user đã hủy** làm population, vì như vậy mất toàn bộ censored users.

## 16. Python: tính Kaplan–Meier từng mốc và đối soát

```python
times = sorted(cohort["duration_days"].unique())
records = []
S = 1.0
greenwood = 0.0

for t in times:
    n = int((cohort["duration_days"] >= t).sum())
    at_t = cohort["duration_days"] == t
    d = int((at_t & (cohort["event"] == 1)).sum())
    c = int((at_t & (cohort["event"] == 0)).sum())

    if d > 0:
        S *= (1 - d / n)
        assert n > d
        greenwood += d / (n * (n - d))

    records.append({
        "time": t, "at_risk": n,
        "events": d, "censored": c,
        "survival": S,
        "greenwood_se": S * np.sqrt(greenwood),
    })

km = pd.DataFrame(records)
assert km["time"].tolist() == [2,3,5,6,7,8,9,10,12]
assert km["at_risk"].tolist() == [10,9,7,6,5,4,3,2,1]
assert km["events"].tolist() == [1,1,1,0,1,0,1,0,0]
assert km["censored"].tolist() == [0,1,0,1,0,1,0,1,1]

def survival_at(t):
    known = km.loc[km["time"] <= t, "survival"]
    return float(known.iloc[-1]) if len(known) else 1.0

assert np.isclose(survival_at(2), 0.9)
assert np.isclose(survival_at(3), 0.8)
assert np.isclose(survival_at(5), 24/35)
assert np.isclose(survival_at(7), 96/175)
assert np.isclose(survival_at(9), 64/175)
assert np.isclose(1-survival_at(9), 111/175)

median_km = float(
    km.loc[km["survival"] <= 0.5, "time"].iloc[0]
)
assert median_km == 9

print(km.to_string(index=False))
print("S(7):", survival_at(7))
print("S(9):", survival_at(9))
print("Median:", median_km)
```

**Cách đọc:** Ngày 3 có `n=9,d=1,c=1`, `S(3)=0,8`. Ngày 9 còn `n=3` và có `d=1`, nên `S(9)=64/175`. Các mốc chỉ có censor **không làm đường survival giảm**.

## 17. Python: biểu đồ bậc thang, censor marks và RMST

```python
import matplotlib.pyplot as plt

x = np.r_[0.0, km["time"].to_numpy()]
y = np.r_[1.0, km["survival"].to_numpy()]
fig, ax = plt.subplots(figsize=(8, 5))
ax.step(x, y, where="post", label="Kaplan-Meier")

censored = km.loc[km["censored"] > 0]
ax.plot(
    censored["time"], censored["survival"],
    linestyle="None", marker="+", markersize=10,
    label="Right-censored",
)
ax.axhline(0.5, linestyle="--", linewidth=1)
ax.axvline(9, linestyle=":", linewidth=1)
ax.set(xlim=(0, 12), ylim=(0, 1.05))
ax.set_xlabel("Ngày kể từ bật dịch vụ")
ax.set_ylabel("Xác suất chưa hủy S(t)")
ax.set_title("Time-to-first-disable — toy cohort")
ax.legend()
ax.grid(alpha=0.2)
plt.show()
```

Để ước lượng `RMST(10)`, tính **diện tích hình chữ nhật** của KM, không dùng hình thang trên một đường nối điểm thẳng:

```python
bounds = np.array([0, 2, 3, 5, 7, 9, 10], dtype=float)
levels = np.array([
    1.0, survival_at(2), survival_at(3),
    survival_at(5), survival_at(7), survival_at(9)
])
rmst_10 = float(np.sum(np.diff(bounds) * levels))
assert np.isclose(rmst_10, 7.334285714285714)
print("RMST(10) =", rmst_10, "days")
```

Nếu môi trường đã cài sẵn **lifelines**, có thể đối soát với một estimator thư viện:

```python
from lifelines import KaplanMeierFitter

fitter = KaplanMeierFitter(alpha=0.05)
fitter.fit(
    cohort["duration_days"],
    event_observed=cohort["event"],
    label="Saved-search demo",
)
assert np.isclose(fitter.predict(7), 96/175)
assert np.isclose(fitter.predict(9), 64/175)
assert np.isclose(fitter.median_survival_time_, 9.0)
print(fitter.survival_function_)
print(fitter.confidence_interval_)
```

Thư viện không tự chứng minh giả định **kiểm duyệt không mang thông tin**; confidence interval cần được hiểu trong bối cảnh mô hình và kích thước risk set.

## 18. R: dùng survival::Surv và survfit

Đoạn R base cùng package `survival` dựng đúng 10 dòng. Trong `Surv(time,event)`, `event=1` biểu thị đã thấy event; `event=0` là **right-censored**, không phải user không bao giờ churn.

```r
library(survival)

cohort <- data.frame(
  user_id = sprintf("u%02d", 1:10),
  duration_days = c(2, 3, 3, 5, 6, 7, 8, 9, 10, 12),
  event_observed = c(1, 1, 0, 1, 0, 1, 0, 1, 0, 0)
)

stopifnot(
  nrow(cohort) == 10L,
  !anyDuplicated(cohort$user_id),
  all(cohort$duration_days >= 0),
  all(cohort$event_observed %in% 0:1),
  sum(cohort$event_observed) == 5L
)

fit <- survfit(
  Surv(duration_days, event_observed) ~ 1,
  data = cohort,
  conf.type = "log-log"
)

print(fit)
print(summary(fit))

requested <- summary(
  fit,
  times = c(2, 3, 5, 6, 7, 8, 9, 10)
)
expected <- c(
  0.9, 0.8, 24/35, 24/35,
  96/175, 96/175, 64/175, 64/175
)
stopifnot(isTRUE(all.equal(
  as.numeric(requested$surv),
  expected,
  tolerance = 1e-10
)))

plot(
  fit,
  xlab = "Ngày kể từ bật dịch vụ",
  ylab = "Xác suất chưa hủy S(t)",
  main = "Kaplan-Meier (dữ liệu giả định)",
  mark.time = TRUE,
  conf.int = TRUE,
  xlim = c(0, 12), ylim = c(0, 1)
)
abline(h = 0.5, lty = 2)
abline(v = 9, lty = 3)

bounds <- c(0, 2, 3, 5, 7, 9, 10)
levels <- c(1, 0.9, 0.8, 24/35, 96/175, 64/175)
rmst_10 <- sum(diff(bounds) * levels)
stopifnot(isTRUE(all.equal(
  rmst_10, 7.334285714285714,
  tolerance = 1e-10
)))
print(rmst_10)
```

**Lưu ý:** `conf.type="log-log"` yêu cầu dạng biến đổi cho confidence interval, không thay thế kiểm tra định nghĩa sự kiện và giả định censoring. Mẫu 10 tài khoản, 5 event chỉ dùng **minh họa**; không đủ để xây mô hình survival nhiều predictors và kết luận sâu.

## 19. SQL: xây một dòng/account với event và thời gian quan sát

Trong production, bắt đầu từ **bảng tài khoản eligible**, sau đó **left join** event backend. Không bắt đầu từ bảng chỉ chứa user đã hủy, vì mất những người censored.

Giả định:

- `enabled_accounts(user_id, enabled_at)` một dòng/episode.
- `disabled_events(user_id, disabled_at, disable_event_id)` là backend event hợp lệ đã dedup.
- `:cutoff_ts` là timestamp có timezone, ví dụ `2026-12-15 00:00:00+07:00`.
- Không có reactivation trong phạm vi bài tập.
- SQL là **pseudocode phong cách PostgreSQL**, phải hiệu chỉnh cú pháp và types theo engine thật.

```sql
WITH first_disable AS (
    SELECT
        e.user_id,
        MIN(d.disabled_at) AS first_disabled_at
    FROM enabled_accounts AS e
    LEFT JOIN disabled_events AS d
      ON d.user_id = e.user_id
     AND d.disabled_at >= e.enabled_at
     AND d.disabled_at < :cutoff_ts
    GROUP BY e.user_id
),
survival_input AS (
    SELECT
        e.user_id,
        e.enabled_at,
        f.first_disabled_at,
        COALESCE(f.first_disabled_at, :cutoff_ts)
            AS observed_end_at,
        CASE WHEN f.first_disabled_at IS NULL
             THEN 0 ELSE 1 END AS event_observed
    FROM enabled_accounts AS e
    LEFT JOIN first_disable AS f
      ON e.user_id = f.user_id
    WHERE e.enabled_at < :cutoff_ts
)
SELECT
    user_id,
    EXTRACT(EPOCH FROM (
        observed_end_at - enabled_at
    )) / 86400.0 AS duration_days,
    event_observed
FROM survival_input;
```

**Hạn chế bắt buộc ghi rõ:** Nếu có `last_observable_at<cutoff` do mất tracking, logic `COALESCE(...,cutoff)` có thể tạo thời gian theo dõi **không có thật**. Để dùng thực tế, cần kiểm tra nguồn trạng thái còn quan sát được; nếu không, cắt tại mốc cuối có thể xác minh, đánh dấu dropout và đánh giá liệu dropout có informative không. Nếu event đến muộn, phải lưu cả `event_time` lẫn `as_of_ingested_at` để giải thích snapshot được restate.

### 19.1. Kiểm tra dữ liệu trước khi fit

```sql
-- Một account có nhiều episode ngoài dự định?
SELECT user_id, COUNT(*) AS rows_per_user
FROM enabled_accounts
GROUP BY user_id
HAVING COUNT(*) > 1;

-- Disable trước enable có thể là join sai hoặc trạng thái cũ.
SELECT e.user_id, e.enabled_at, d.disabled_at
FROM enabled_accounts e
JOIN disabled_events d
  ON d.user_id = e.user_id
WHERE d.disabled_at < e.enabled_at;
```

Bổ sung QA: `duration_days≥0`, `event\in\{0,1\}`, timezone, cutoff, source xác nhận disable, identity remapping, retry, snapshot completeness và event trước t0. Đầu ra cần **một dòng/user**, bao gồm cả những người chưa hủy.

## 20. So sánh hai nhóm: log-rank, Cox và RMST

Khi vẽ KM theo cohort, thị trường hoặc A/B arm, phải dùng **cùng định nghĩa t0, event, censoring, đơn vị user và timezone**, cùng chân trời so sánh, có risk table và CI.

### 20.1. Log-rank test

**Log-rank test** kiểm tra bằng chứng về khác biệt time-to-event giữa hai hay nhiều nhóm dưới các giả định thích hợp. Nó có thể thiếu độ nhạy nếu các survival curves **cắt nhau** hoặc hazard ratio thay đổi mạnh theo thời gian.

Một p-value nhỏ **không chứng minh nhân quả** nếu nhóm quan sát khác nhau về acquisition, mùa vụ, tính năng hay user intent. Phải nêu effect size, CI, risk sets và tính hữu ích kinh doanh. Censoring độc lập/phù hợp cần được xem trong **mỗi nhóm**.

### 20.2. Cox proportional hazards

Mô hình Cox PH thường có dạng:

\[
\boxed{h(t\mid X)=h_0(t)\exp(\beta^\top X)}.
\]

Với biến nhị phân nhóm, `HR=e^\beta` là **hazard ratio**, không phải tỉ số xác suất churn tích lũy `F(t)`. Với event “hủy dịch vụ”, `HR<1` thường gắn với hazard hủy thấp hơn nếu mô hình và giả định phù hợp.

**Proportional hazards** giả định hazard ratio ổn định theo thời gian trong mô hình cơ bản. Cần diagnostics (residual, phân tầng/time-varying effects); nếu không phù hợp, cân nhắc **RMST difference** tại một `\tau` định trước hoặc mô hình khác. **Không fit Cox nhiều biến với bộ 10 người/5 events** của bài này.

### 20.3. RMST difference dễ giải thích với doanh nghiệp

Trong một **kịch bản độc lập**, giả sử hai arm có đủ follow-up tới `\tau=30` ngày và:

\[
\operatorname{RMST}_T(30)-
\operatorname{RMST}_C(30)=+2\text{ ngày}.
\]

Điều này mô tả Treatment có **thêm 2 ngày trung bình chưa xảy ra event trong 30 ngày đầu**, theo định nghĩa estimand. Cần uncertainty và phương pháp phù hợp; **không** phải kết quả từ bộ 10 user.

## 21. A/B test, immortal time và lựa chọn hậu can thiệp

Một A/B gán theo user nên xác định `t0`, event và censoring trước khi mở thử nghiệm:

- Giữ **mọi user được gán** theo estimand ITT nếu mục tiêu là tác động trên population được gán, không chỉ người đã dùng tính năng sau assignment.
- Nếu randomization unit là user, số ngày hoặc số session lặp của user **không** trở thành những đơn vị randomization độc lập.
- Nếu treatment thay cách tracking/khả năng quan sát, censoring có thể khác hai arm; cần QA và sensitivity analysis.
- Một user chưa đủ 30 ngày follow-up không được gán **chưa churn đến ngày 30** chỉ vì chưa có event ở snapshot ngày 12.
- Cần xem SRM, guardrails, outcome maturity và multiplicity/sequential inference khi có nhiều metrics/lần xem.

### 21.1. Immortal time bias

Giả sử phân nhóm user thành **“đã activation trong 7 ngày”** và **“chưa activation”** bằng thông tin xảy ra **sau signup**, rồi so survival **từ signup**. Để vào nhóm “đã activation”, user phải sống sót và được quan sát đủ tới thời điểm activation; khoảng trước activation có thể trở thành một **immortal time** theo cách phân nhóm, làm đường survival của nhóm ấy đẹp giả.

Cách tiếp cận tùy mục tiêu:

1. So **nhóm gán ngẫu nhiên tại baseline** khi đo treatment effect ITT.
2. Nếu activation là thuộc tính **thay đổi theo thời gian**, dùng phân tích time-varying covariate phù hợp.
3. Có thể dùng **landmark analysis** ở một mốc chốt trước, nhưng phải nêu rõ population chỉ gồm người còn nguy cơ tại landmark và không gọi đó là effect cho toàn cohort ban đầu.

## 22. Những sai lầm hay gặp

| Sai lầm | Tác hại | Cách sửa |
|---|---|---|
| Lấy 5/10 làm “9-day churn” | Trộn follow-up 3–12 ngày | KM với duration + event flag |
| Xóa người censored | Thiên lệch về người hủy | Cho họ đóng góp risk time |
| Coi censored = không bao giờ churn | Giữ chân tương lai bị phóng đại | Chỉ biết chưa churn tới censor time |
| Coi censor là event | KM giảm sai | Phân biệt `d_j` và `c_j` |
| Ngày 3 có hai exit nên `d_3=2` | Đếm user censored thành churn | `d_3=1,c_3=1` |
| Không rút censored khỏi các risk set sau | Sai mẫu số ở thời gian sau | Risk set đúng theo từng mốc |
| Median chỉ từ 5 event = KM median | Selection bias | KM median = 9; observed-event median = 5 |
| Báo `S(30)` khi chỉ có 12 ngày follow-up | Ngoại suy không có hỗ trợ | Chỉ báo horizon có risk set phù hợp |
| D7 activity = S(7) time-to-disable | Hai biến cố khác nhau | Đặt đúng event definition |
| Censor tại cutoff dù bị mất log từ sớm | Kéo dài follow-up giả | Last-observable time, source QA |
| Dùng KM khi có competing risk như censor thường | `1-KM` có thể vượt CIF | Phương pháp competing risks |
| Dùng KM first-event cho event lặp | Thay estimand, sai dependence | Recurrent-event/multi-state |
| Left truncation bị coi như mọi người entry t0 | Survivorship bias | Điều chỉnh delayed entry |
| HR = churn probability ratio | Diễn giải sai | HR là tỉ số hazard |
| Activation sau signup được xem là nhóm baseline | Immortal-time/post-treatment bias | Time-varying model/landmark/ITT |
| Có đường KM khác nhau nên nói do tính năng | Confounding, selection | A/B hoặc thiết kế nhận diện phù hợp |

## 23. Quy trình QA và checklist trước khi công bố retention survival

```mermaid
flowchart TD
    A["Câu hỏi: thời gian tới event nào?"] --> B["Chốt cohort, đơn vị, t0 và event"]
    B --> C["Xác nhận cutoff, nguồn và timezone"]
    C --> D["Lập eligibility spine đầy đủ"]
    D --> E["Join sự kiện đầu tiên và last observable"]
    E --> F["Duration + event/censor flag"]
    F --> G["QA risk sets, ties, late data và duplicate"]
    G --> H["Kaplan–Meier, CI, median/RMST"]
    H --> I["Đánh giá informative censor và cohort mix"]
    I --> J["Đối chiếu active retention, booking và guardrails"]
    J --> K["Báo cáo giới hạn và quyết định cần kiểm chứng"]
```

**Checklist số học và tính hợp lệ:**

1. **Grain:** một tài khoản/episode nghiên cứu, không có user duplicated do join?
2. **t0:** mốc bật dịch vụ thật, không nhầm signup, receipt-time hoặc processed-time?
3. **Event:** lần hủy đầu hợp lệ; trạng thái backend đã commit, retry đã khử?
4. **Cutoff:** snapshot được ghi rõ theo timezone, mọi event/observed end nằm trong phạm vi?
5. **Censor flag:** chỉ gồm 0/1; censored là chưa thấy event, không phải thiếu toàn bộ lịch sử?
6. **Duration:** `Y\ge0`, không có negative duration, timestamp đã chuẩn hóa về cùng hệ quy chiếu?
7. **Loss of tracking:** đã biết last-observable-at, không kéo dài follow-up giả?
8. **Risk set:** `n_j` đúng ngay trước mỗi mốc; event và censor cùng mốc không bị đếm thành hai event?
9. **Sum:** `\sum d_j+\sum c_j=N` trong bảng minh họa khi mọi user kết thúc theo dõi, tránh bỏ sót?
10. **Support:** risk set còn bao nhiêu tại các horizon báo cáo, đã hết người quan sát khi nào?
11. **Uncertainty:** CI có method, risk table và cảnh báo tail nhỏ?
12. **Assumptions:** censoring có khả năng informative, có calendar-cohort shift và competing risks không?
13. **Identity:** một user nhiều episode hoặc reactivation có được xử lý nhất quán?
14. **Business interpretation:** `S(t)` là “chưa disable”, không tự là “có meaningful activity”?
15. **Reproducibility:** lưu version, cohort query, event schema, time cutoff, snapshot as-of và phương pháp ước lượng?

### 23.1. Vấn đề ở sản phẩm cho thuê

Một user có thể **đã hoàn tất booking** và vì vậy ít cần tương tác thêm; việc họ tắt saved search có thể là **kết quả nhiệm vụ thành công**, không nhất thiết là churn tiêu cực. Hãy đặt đường KM của saved-search disable cạnh **booking outcome, thời gian hoàn tất việc tìm nhà, thông báo bị tắt vì phiền, support issues, cancellations** trước khi chọn mục tiêu sản phẩm.

**Retention cao của một trạng thái** không tự đồng nghĩa trải nghiệm tốt, nhất là khi giữ trạng thái bật thụ động hoặc hành động không còn mang lại giá trị.

## 24. Một đoạn báo cáo mẫu đúng với bộ dữ liệu giả định

> “Chúng tôi phân tích **10 tài khoản giả định** bật dịch vụ lưu tìm kiếm, theo dõi tới **15/12/2026 00:00 +07**. Có **5 sự kiện tắt dịch vụ** được quan sát và **5 tài khoản bị kiểm duyệt phải** tại cutoff, với thời gian quan sát từ **2 tới 12 ngày**. Vì follow-up không bằng nhau, tỷ lệ đã thấy event **5/10=50%** không phải xác suất churn tại ngày 9. Ước lượng Kaplan–Meier cho thấy **S(7)=96/175≈54,86%** và **S(9)=64/175≈36,57%**, tương đương ước lượng xác suất đã hủy tới ngày 9 khoảng **63,43%**, với giả định censoring phù hợp. **KM median time-to-first-disable = 9 ngày** và **RMST(10)≈7,33 ngày**. Tuy nhiên tại ngày 9 chỉ **3 tài khoản còn nguy cơ**; mẫu nhỏ, cohort nhập vào nhiều ngày lịch và giả định kiểm duyệt cần được kiểm tra. Đề nghị xác minh nguồn event và nhóm lý do tắt dịch vụ, sau đó theo dõi trên cohort lớn hơn cùng các chỉ số booking và meaningful activity trước khi khuyến nghị can thiệp.”

**Cần tránh:** “63,43% user thật sự đã hủy ở ngày 9”, “tất cả tài khoản còn lại sẽ ở mãi”, “giảm hazard là do notification redesign” — cả ba đều vượt quá dữ liệu và thiết kế.

## 25. Bài tập thực hành

**Bài 1 — Event contract.** Trong ví dụ chính, `t=0` là gì? Event nào được chọn và vì sao không dùng “ngày cuối có activity” tùy tiện?

**Bài 2 — Right-censor.** u03 có `Y=3,\delta=0`. Ta biết gì và chưa biết gì về thời gian hủy thật của u03?

**Bài 3 — Tổng dữ liệu.** Đếm số người, số event, số censored và liệt kê thời gian sự kiện/censor từ bảng mục 3.

**Bài 4 — Tỷ lệ naive.** Giải thích tại sao `5/10=50\%` không thể gọi ngay là cumulative churn probability tới ngày 9.

**Bài 5 — Risk sets.** Liệt kê `n_j` trước các mốc 2, 3, 5, 6, 7, 8, 9, 10, 12. Tại sao `n_3=9` dù có censored tại ngày 3?

**Bài 6 — Ties.** Tính `d_3,c_3,\widehat S(3)`, giải thích event và censor cùng mốc.

**Bài 7 — Kaplan–Meier ngày 5.** Tính survival qua tích các hệ số tới ngày 5. Sau đó nêu điều gì xảy ra ở ngày 6.

**Bài 8 — Kaplan–Meier ngày 7.** Tính `S(7)` và xác suất hủy tích lũy tại ngày 7 theo KM.

**Bài 9 — Kaplan–Meier ngày 9.** Tính `S(9)` và `F(9)`, nói rõ sự khác nhau so với 50% naive.

**Bài 10 — Đuôi đường cong.** Tại sao `S(10)=S(12)` nhưng không nên báo `S(30)` từ bộ dữ liệu này?

**Bài 11 — Median.** So median KM của toàn cohort với median `(2,3,5,7,9)` chỉ trong nhóm đã quan sát event. Vì sao khác?

**Bài 12 — RMST.** Tính `RMST(10)` bằng các đoạn [0,2), [2,3), [3,5), [5,7), [7,9), [9,10). Đơn vị và ý nghĩa của kết quả?

**Bài 13 — Hazard điều kiện.** Tính `d_9/n_9`. Có phải xác suất một user bất kỳ đã hủy từ ngày 0 đến 9 không?

**Bài 14 — Greenwood.** Viết năm hạng `G(9)`, giải thích vì sao phần cuối tại `n=3` đóng góp lớn vào uncertainty.

**Bài 15 — Các dạng censor.** User chưa hủy trước cutoff sau 6 ngày là loại gì? Event biết xảy ra giữa ngày 4 và 8 là loại gì?

**Bài 16 — Left truncation.** Nghiên cứu tuyển người đang bật dịch vụ ngày 01/12 nhưng bỏ người đã tắt trước đó. Vì sao đây có thể là left truncation chứ không phải left-censoring?

**Bài 17 — Activity retention.** Tại sao `S(7)` time-to-disable không nhất thiết bằng D7 active retention?

**Bài 18 — Informative censoring.** Nếu user gỡ app nên không ghi event và họ có nguy cơ rời bỏ cao hơn, điều gì xảy ra với giả định của KM?

**Bài 19 — Competing risk (kịch bản riêng).** Hành trình tìm nhà kết thúc bằng booking thành công hoặc bỏ cuộc. Khi muốn xác suất bỏ cuộc, vì sao không nên tự censor người booking thành công rồi lấy `1-KM`?

**Bài 20 — Immortal time bias (kịch bản riêng).** Vì sao phân nhóm “đã activation trong 7 ngày” sau signup rồi so survival từ signup có thể sai? Nêu một cách phân tích thay thế.

**Bài 21 — SQL/Python QA.** Đề xuất năm kiểm tra để xác nhận bảng survival input, gồm grain, duration, event flag, source event và cutoff.

**Bài 22 — Báo cáo.** Viết bốn đến sáu câu cho PM gồm cohort, events/censor, S(7)/S(9), median/RMST, cảnh báo risk set nhỏ và một bước kiểm chứng.

## 26. Đáp án và gợi ý tự đối chiếu

1. `t0` khi saved-search service được **bật**; event là **lần chủ động tắt đầu được backend xác nhận**. Ngày cuối activity chưa chắc là churn thật và có thể cần chờ một khoảng im lặng để xác nhận.
2. u03 **chưa hủy trong ba ngày được quan sát**; `T>3` (theo quy ước mốc), chưa biết T chính xác sau thời điểm censored. Không gán `T=\infty`.
3. **10 tài khoản, 5 events** ở `2,3,5,7,9`; **5 censored** ở `3,6,8,10,12`.
4. Vì người chỉ theo dõi 3/6/8 ngày chưa có đủ 9 ngày cơ hội event. `5/10` chỉ là **tỷ lệ event đã thấy tại snapshot**.
5. `n_j=[10,9,7,6,5,4,3,2,1]`. `n_3=9` vì cả u02 (event) và u03 (censor) vẫn còn nguy cơ **ngay trước** mốc 3.
6. `d_3=1,c_3=1,S(3)=0,9(8/9)=0,8`. Censor không làm survival giảm.
7. `S(5)=0,9(8/9)(6/7)=24/35≈68,57\%`. Ở ngày 6 có censor: `S(6)=S(5)`, nhưng risk set về sau giảm.
8. `S(7)=(24/35)(4/5)=96/175≈54,86\%`; `F(7)=79/175≈45,14\%`.
9. `S(9)=(96/175)(2/3)=64/175≈36,57\%`; `F(9)=111/175≈63,43\%`, khác 50% vì risk set/censor.
10. Ngày 10 và 12 chỉ có censor. Sau ngày 12 `n=0` người còn được quan sát, không có hỗ trợ ngoại suy tới 30 ngày.
11. **KM median = 9 ngày** vì survival qua 0,5 tại ngày 9; median trong chỉ 5 observed events là **5 ngày**, bị chọn lọc theo đã xảy ra sự kiện.
12. `RMST(10)=2+0,9+1,6+2(24/35)+2(96/175)+64/175≈7,3343` **ngày**. Đây là số ngày chưa hủy trung bình giới hạn tại 10 ngày, dưới giả định survival.
13. `d_9/n_9=1/3≈33,33\%` là xác suất bước **có điều kiện còn at risk ngay trước 9**, không phải cumulative event risk.
14. `G(9)=1/(10\cdot9)+1/(9\cdot8)+1/(7\cdot6)+1/(5\cdot4)+1/(3\cdot2)≈0,26548`; term cuối `1/6` lớn vì risk set nhỏ.
15. Chưa hủy khi dừng theo dõi là **right-censored**; chỉ biết event trong `(4,8]` là **interval-censored**.
16. Chỉ tuyển người **đã tồn tại tới 01/12**, bỏ người hủy trước đó, tạo **left truncation/delayed entry** nếu tuổi dịch vụ trước nhập quan sát quan trọng. Left-censor là biết event đã xảy ra trước một mốc nhưng không rõ khi nào.
17. User chưa hủy saved-search có thể không thực hiện meaningful action đúng ngày 7; event definitions khác nhau.
18. Censoring có thể **informative** vì nguy cơ rời bỏ liên quan việc mất theo dõi, KM thông thường có thể bias. Cần điều tra nguồn, linkage và sensitivity/model phù hợp.
19. Booking thành công **ngăn trạng thái bỏ cuộc** trong state machine của kịch bản; nên dùng **cumulative incidence/competing risks**, không giả sử booking là censor độc lập.
20. User phải tồn tại/được theo dõi đủ tới activation để có nhãn “đã activation”, gây **immortal-time/post-treatment selection bias**. Dùng assignment baseline cho ITT, hoặc landmark/time-varying analysis phù hợp.
21. Ví dụ: `user_id` duy nhất đúng episode, `duration≥0`, `event∈{0,1}`, first disable backend sau enable, event trước cutoff; thêm timezone, last observable và retry dedup.
22. Cần nêu **10 tài khoản, 5 event, 5 censor**, `S(7)≈54,86\%`, `S(9)≈36,57\%`, median **9 ngày**, `RMST(10)≈7,33` ngày; nhắc **n at risk ngày 9 chỉ có 3**, giả định censoring và kiểm tra nguồn/meaningful activity trước khi quyết định.

## 27. Ghi nhớ

- **Right-censored không có nghĩa “không bao giờ churn”**: user đóng góp thời gian đã được theo dõi nhưng chưa biết chính xác khi nào xảy ra event sau censor.
- Một survival study phải chốt **đơn vị, t0, event, duration, censor flag, timezone, cutoff và last-observable-at** trước khi tính số.
- **Kaplan–Meier** ước lượng `S(t)=P(T>t)` bằng tích `\prod(1-d_j/n_j)`. Censor không làm đường giảm nhưng giảm risk set của các mốc sau.
- Ví dụ **10 user, 5 event, 5 censor**: `S(7)=96/175≈54,86\%`, `S(9)=64/175≈36,57\%`, median KM **9 ngày** và `RMST(10)≈7,33 ngày`. Con số **5/10=50\%`** event đã thấy không thay được ước lượng tại ngày cố định.
- **Cần báo risk set và CI**; sau ngày 12 trong mẫu này không còn ai được theo dõi, nên không kết luận gì đáng tin về ngày 30 chỉ từ đường KM phẳng.
- **Informative censoring, interval censoring, left truncation, competing risks, reactivation và immortal-time bias** đòi hỏi thiết kế/phương pháp riêng.
- **KM time-to-disable không phải D7 active retention**; đặt survival cạnh meaningful activity, booking outcome và trải nghiệm người dùng.
- **Survival analysis không tự chứng minh nguyên nhân**. Muốn khẳng định tác động của thay đổi sản phẩm cần A/B hoặc thiết kế suy luận nhân quả có giả định rõ.




