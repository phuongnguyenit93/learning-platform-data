# Phân rã biến động doanh thu theo giá, lượng, cơ cấu và nhóm khách hàng

## Mục tiêu học tập

Doanh thu nền tảng tháng này tăng so với tháng trước. Tăng trưởng đến từ **nhiều đơn thuê hơn**, **đơn giá doanh thu trên mỗi đơn cao hơn**, **tỷ trọng các loại đơn thuê thay đổi**, hay **nhiều đơn đến từ nhóm khách hàng quay lại**? Chỉ nhìn tổng doanh thu và giá trị trung bình mỗi đơn không trả lời được câu hỏi này.

Bài học thuộc chương **Bán hàng và doanh thu** của dịch vụ **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành một kế hoạch phân tích có cấu trúc; dùng SQL, Python hoặc R để kiểm tra dữ liệu, phân rã biến động, đánh giá độ nhạy rồi đưa ra khuyến nghị có căn cứ.

Sau khi hoàn thành, người học có thể:

1. Khóa định nghĩa doanh thu: **GMV khác doanh thu của nền tảng**, và doanh thu khác biên đóng góp/lợi nhuận.
2. Thiết kế bảng so sánh **hai kỳ × nhóm khách hàng × loại sản phẩm** ở đúng grain của đơn đặt thuê.
3. Tính mức biến động tuyệt đối, tốc độ tăng trưởng và doanh thu bình quân mỗi đơn mà không nhầm đơn vị.
4. Phân rã biến động doanh thu thành **bốn cấu phần có tổng đúng bằng chênh lệch thực**: tổng lượng đơn, cơ cấu nhóm khách hàng, cơ cấu loại đơn bên trong nhóm và đơn giá doanh thu thực thu.
5. Giải thích **thứ tự phân rã có ảnh hưởng đến kết quả** do tương tác giữa giá–lượng–cơ cấu; biết dùng một cầu nối có thứ tự được công bố hoặc **Shapley decomposition**.
6. Xử lý các vấn đề thực tế: hủy/hoàn, số lượng đơn, phân nhóm khách mới/quay lại, thay đổi thời gian kỳ, sản phẩm mới/biến mất, missing prices, tiền tệ và công thức có mẫu số 0.
7. Tạo dữ liệu tổng hợp, tính contribution từng yếu tố và đối soát bằng **SQL PostgreSQL, Python/pandas và R base**.
8. Đưa ra nhận định kinh doanh thận trọng: **phần tăng giá trị doanh thu bình quân không tự chứng minh chính sách tăng giá thành công**, và phân rã kế toán không tự là phân tích tác động nhân quả.

**Tất cả số liệu, khách hàng, loại đơn thuê và thời gian trong bài là giả định phục vụ đào tạo**, không phải dữ liệu hay kết quả nội bộ thực tế. Ví dụ sử dụng **VND doanh thu thuần của nền tảng trên mỗi booking hợp lệ**, tuyệt đối không coi đó là toàn bộ tiền thuê nhà (*gross merchandise value*, GMV).

## 1. Đặt đúng câu hỏi kinh doanh và đơn vị đo

### 1.1. Câu hỏi “vì sao doanh thu tăng?” có nhiều tầng

Một dashboard có thể chỉ ghi:

> “Doanh thu tháng 10 là 36,312 triệu VND, tăng 24,36% so với tháng 9.”

Thông tin này **đúng về biến động tổng**, nhưng chưa nói được:

- Có thêm bao nhiêu **booking hợp lệ**?
- Booking chuyển từ **Phòng** sang **Căn hộ** có làm tăng doanh thu bình quân?
- Tỷ trọng booking từ **khách quay lại** có tăng hay giảm?
- Đơn giá doanh thu bình quân **bên trong từng ô nhóm × loại đơn** có đổi không?
- Tăng trưởng do thay đổi giá niêm yết, giảm khuyến mại, thay đổi phí nền tảng, hay do cấu trúc booking bên trong ô?
- Kỳ so sánh có số ngày khác nhau không?

Ta cần tách **mô tả cấu trúc của biến động** khỏi **giả thuyết nguyên nhân**, rồi chỉ đề xuất hành động sau khi xác minh dữ liệu và bối cảnh.

### 1.2. GMV, doanh thu thuần, margin và lợi nhuận

Trong nền tảng cho thuê:

| Thuật ngữ | Ý nghĩa minh họa | Vì sao không thay cho nhau? |
|---|---|---|
| **GMV / gross booking value** | Tổng giá trị giao dịch thuê theo quy tắc đã chốt | Có thể gồm tiền chảy đến chủ nhà, không thuộc doanh thu nền tảng. |
| **Platform revenue** | Phí dịch vụ/hoa hồng/doanh thu nền tảng được ghi nhận | Có thể khác GMV rất lớn. |
| **Net platform revenue** | Doanh thu của nền tảng sau các điều chỉnh doanh thu đã xác định | Cần một chính sách cụ thể cho discount, refund, tax và thời điểm ghi nhận. |
| **Contribution margin** | Net revenue trừ các chi phí biến đổi được đưa vào chính sách margin | Không bằng revenue; phụ thuộc phí thanh toán, hỗ trợ, khuyến mại... |
| **Profit** | Lợi nhuận sau các chi phí thuộc phạm vi kế toán tương ứng | Không thể suy ra chỉ từ booking revenue. |

**Định nghĩa duy nhất dùng xuyên suốt ca chính:** `net_platform_revenue_vnd` là **doanh thu nền tảng đã đối soát cho mỗi booking hợp lệ**, đã loại/điều chỉnh các khoản giảm trừ doanh thu theo chính sách giả định, nhưng **chưa trừ mọi chi phí biến đổi và chi phí cố định**. Bài không có dữ liệu đủ để kết luận lợi nhuận.

### 1.3. Grain: một booking chứ không phải một event

Các log `listing_viewed`, `booking_clicked`, `payment_attempted` hay webhook hoàn tiền có thể tạo nhiều bản ghi cho một giao dịch. Nếu JOIN trực tiếp các event vào bảng booking, doanh thu có thể bị nhân đôi.

**Grain chuẩn của bài:** một `canonical_booking_id` hợp lệ chỉ xuất hiện một lần trong dữ liệu doanh thu mỗi kỳ; giá trị là doanh thu thuần đã ghi nhận cho đơn đó. Sau đó mới tổng hợp theo:

\[
(\text{kỳ},\ \text{nhóm khách hàng},\ \text{loại đơn thuê}).
\]

Một người có thể có nhiều booking; **booking count không đồng nghĩa unique customers**. Điều này đặc biệt quan trọng khi phân tích cơ cấu nhóm khách hàng.

### 1.4. Định nghĩa khách mới và khách quay lại

Trong ca giả định:

- **Mới:** booking hợp lệ đầu tiên trong lịch sử của một `canonical_user_id`, xét thông tin có hiệu lực **tại thời điểm booking**.
- **Quay lại:** booking hợp lệ thứ hai trở đi của user đó.

Một user có thể đóng góp **một đơn Mới rồi một đơn Quay lại** trong cùng kỳ nếu họ đặt hai lần theo trình tự thời gian. Do đó, tỷ trọng dưới đây là **tỷ trọng booking theo trạng thái khách tại lúc đặt**, **không phải** tỷ trọng số người duy nhất.

Trong dữ liệu thực, cần xác minh trạng thái lifecycle dựa trên **lịch sử đủ dài** và quy tắc hoàn/hủy. Không được lấy `ROW_NUMBER()` chỉ trên các booking của riêng tháng 10 rồi coi booking đầu tháng của mọi người là “khách mới”.

### 1.5. Phân loại sản phẩm

Hai loại booking minh họa:

- **Phòng:** booking thuộc danh mục phòng thuê.
- **Căn hộ:** booking thuộc danh mục căn hộ.

Mỗi booking chỉ thuộc **một loại** ở thời điểm ghi nhận. Nếu một listing đổi danh mục, cần chính sách lưu **loại tại thời điểm booking** hoặc mapping lịch sử; không dùng taxonomy hiện tại để âm thầm thay đổi báo cáo kỳ trước.

## 2. Bộ dữ liệu giả định: tháng 9 và tháng 10 năm 2026

### 2.1. Kỳ, đơn vị và các giả định

- **Kỳ gốc `t=0`:** 01/09/2026 00:00 đến trước 01/10/2026 00:00 (30 ngày) theo `Asia/Ho_Chi_Minh`.
- **Kỳ so sánh `t=1`:** 01/10/2026 00:00 đến trước 01/11/2026 00:00 (31 ngày).
- **Số lượng `q`:** số booking hợp lệ, đã dedup ở booking grain.
- **Đơn giá `p`:** **doanh thu thuần thực thu bình quân trên một booking**, không phải giá thuê niêm yết hay mức phí cố định.
- **Đơn vị trong bảng:** `p` và `R` tính bằng **nghìn VND**. Ví dụ `p=100` nghĩa **100.000 VND/booking**.
- Mọi ô nhóm × loại đều có booking ở **cả hai kỳ**, nên `p=R/q` xác định.
- Dữ liệu hai kỳ được giả định đã **đủ thời gian chốt hủy/hoàn**, theo cùng chính sách ghi nhận doanh thu và cùng danh mục sản phẩm.
- Không có loại đơn thứ ba; không có doanh thu ngoài các booking hợp lệ trong scope của ví dụ.

**Tháng 10 có 31 ngày còn tháng 9 có 30 ngày.** Vì thế, tăng 10% tổng booking **không đồng nghĩa tăng 10% booking trên một ngày**. Bài sẽ kiểm tra hiệu ứng khác độ dài kỳ ở phần sau.

### 2.2. Bảng 8 ô — dữ liệu nguồn cần nhớ

| Nhóm khách tại lúc booking | Loại booking | Tháng 9 `q_0` | Tháng 9 `p_0` (nghìn VND) | Tháng 9 `R_0=q_0p_0` (nghìn VND) | Tháng 10 `q_1` | Tháng 10 `p_1` | Tháng 10 `R_1=q_1p_1` |
|---|---|---:|---:|---:|---:|---:|---:|
| **Mới** | **Phòng** | **80** | **100** | **8.000** | **70** | **105** | **7.350** |
| **Mới** | **Căn hộ** | **20** | **250** | **5.000** | **30** | **260** | **7.800** |
| **Quay lại** | **Phòng** | **60** | **110** | **6.600** | **66** | **112** | **7.392** |
| **Quay lại** | **Căn hộ** | **40** | **240** | **9.600** | **54** | **255** | **13.770** |
| **Tổng** | — | **200** | — | **29.200** | **220** | — | **36.312** |

Ví dụ kiểm tra một ô:

\[
R_{1,\mathrm{Quay\ lại,Căn\ hộ}}
=54\times255
=13.770\text{ nghìn VND}
=13.770.000\text{ VND}.
\]

**Không lấy trung bình cộng bốn mức `p` trong bảng** để tính giá trên mỗi booking toàn kỳ: lượng booking của các ô khác nhau, nên cần bình quân gia quyền theo `q`.

### 2.3. Tổng doanh thu và tăng trưởng

\[
R_0=8.000+5.000+6.600+9.600
=\boxed{29.200\text{ nghìn VND}}.
\]

\[
R_1=7.350+7.800+7.392+13.770
=\boxed{36.312\text{ nghìn VND}}.
\]

\[
\boxed{
\Delta R=R_1-R_0=7.112\text{ nghìn VND}
=7.112.000\text{ VND}
}.
\]

Tăng trưởng so kỳ gốc:

\[
\boxed{
g_R=\frac{R_1-R_0}{R_0}
=\frac{7.112}{29.200}
\approx24{,}36\%
}.
\]

**Báo cáo ngắn đúng:** “Doanh thu thuần nền tảng tăng **7,112 triệu VND**, tương đương khoảng **+24,36%** so với tháng 9, trên bộ số liệu giả định.”

### 2.4. Số lượng booking và doanh thu bình quân một booking

\[
Q_0=80+20+60+40=\boxed{200},
\quad
Q_1=70+30+66+54=\boxed{220}.
\]

\[
\boxed{
g_Q=(220-200)/200=+10\%
}.
\]

Bình quân doanh thu thuần trên booking:

\[
\bar p_0=\frac{29.200}{200}
=\boxed{146\text{ nghìn VND/booking}}.
\]

\[
\bar p_1=\frac{36.312}{220}
\approx\boxed{165{,}055\text{ nghìn VND/booking}}.
\]

Thay đổi bình quân:

\[
\Delta\bar p\approx+19{,}055
\text{ nghìn VND/booking},
\]

tương đương khoảng **+13,05%**. **Đây không phải “hiệu ứng tăng giá thuần”** vì `\bar p` thay đổi cả khi **cơ cấu các nhóm/loại booking** thay đổi dù đơn giá từng ô giữ nguyên.

Một đồng nhất thức tổng quát luôn đúng khi `R=Q\bar p`:

\[
\frac{R_1}{R_0}
=\frac{Q_1}{Q_0}
\times\frac{\bar p_1}{\bar p_0}.
\]

Trong toy, `1{,}10\times1{,}13051\approx1{,}24356`. Tuy nhiên, **thừa số `\bar p_1/\bar p_0` chưa tách riêng thay đổi đơn giá với thay đổi cơ cấu**. Đó là lý do cần mô hình bốn yếu tố.

## 3. Mô hình hóa doanh thu bằng bốn yếu tố

### 3.1. Ký hiệu có thể kiểm tra được

Gọi:

- `t\in\{0,1\}`: kỳ tháng 9 và tháng 10.
- `g\in G=\{\text{Mới},\text{Quay lại}\}`: nhóm khách hàng tại lúc booking.
- `k\in K=\{\text{Phòng},\text{Căn hộ}\}`: loại booking.
- `q_{tgk}`: số booking ở ô `t,g,k`.
- `p_{tgk}`: doanh thu thuần bình quân trên booking trong ô.
- `Q_t=\sum_g\sum_k q_{tgk}`: tổng số booking.
- `s_{tg}=\sum_kq_{tgk}/Q_t`: tỷ trọng **booking theo nhóm khách hàng**.
- `m_{t,k\mid g}=q_{tgk}/\sum_jq_{tgj}`: tỷ trọng **loại booking bên trong nhóm `g`**.

Khi `Q_t>0` và mỗi nhóm trong mô hình có `Q_{tg}>0`:

\[
\sum_gs_{tg}=1,\qquad
\sum_km_{t,k\mid g}=1.
\]

Doanh thu có thể viết thành:

\[
\boxed{
R_t
=\sum_g\sum_kq_{tgk}p_{tgk}
=Q_t
\sum_gs_{tg}
\sum_km_{t,k\mid g}p_{tgk}
}.
\]

Đây là **đồng nhất thức kế toán**: toàn bộ `R_t` được dựng lại từ lượng, cơ cấu nhóm, cơ cấu loại trong nhóm và đơn giá thuần.

### 3.2. Vì sao phân cơ cấu thành hai tầng?

Trong dashboard, thay đổi tỷ trọng **Quay lại** có thể làm tăng doanh thu bình quân vì họ có **cơ cấu căn hộ khác nhóm Mới**. Nhưng trong chính nhóm Quay lại, tỷ trọng Căn hộ cũng có thể tăng theo thời gian.

Nếu chỉ nói “mix cải thiện” thì chưa biết:

- **Customer mix:** tổng booking dịch từ nhóm Mới sang Quay lại.
- **Product mix within group:** trong mỗi nhóm, booking dịch từ Phòng sang Căn hộ.

Hai tầng phải được định nghĩa rõ để tránh **đếm hiệu ứng mix hai lần**. Trong bài:

1. `s` thay đổi = hiệu ứng **cơ cấu nhóm khách**.
2. `m` thay đổi = hiệu ứng **cơ cấu loại thuê có điều kiện trên nhóm**.

Không được đồng thời dùng một “overall product share effect” nữa rồi **cộng thêm** nếu nó đã chứa thay đổi cơ cấu nhóm.

### 3.3. Tính tỷ trọng từ bảng 8 ô

Tháng 9:

\[
Q_{0,\mathrm{Mới}}=80+20=100,
\quad Q_{0,\mathrm{Quay\ lại}}=60+40=100.
\]

\[
s_0=(0{,}50;\ 0{,}50).
\]

Tỷ trọng loại trong nhóm:

\[
m_{0,\cdot\mid\mathrm{Mới}}=(0{,}80;\ 0{,}20),
\quad
m_{0,\cdot\mid\mathrm{Quay\ lại}}=(0{,}60;\ 0{,}40).
\]

Tháng 10:

\[
Q_{1,\mathrm{Mới}}=70+30=100,
\quad Q_{1,\mathrm{Quay\ lại}}=66+54=120.
\]

\[
s_1=(100/220;\ 120/220)
\approx(45{,}45\%;\ 54{,}55\%).
\]

\[
m_{1,\cdot\mid\mathrm{Mới}}=(0{,}70;\ 0{,}30),
\quad
m_{1,\cdot\mid\mathrm{Quay\ lại}}=(0{,}55;\ 0{,}45).
\]

Hai thay đổi đáng chú ý:

- Tỷ trọng booking Quay lại tăng từ **50% lên khoảng 54,55%**.
- Tỷ trọng Căn hộ tăng **20% → 30%** trong Mới và **40% → 45%** trong Quay lại.

Trong toy, Căn hộ tạo doanh thu bình quân cao hơn Phòng ở cả hai nhóm. Vì vậy, **chuyển mix sang Căn hộ có thể kéo mức doanh thu bình quân lên ngay cả khi không tăng bất kỳ đơn giá nào**.

### 3.4. Đơn giá trong cùng một nhóm cũng không hoàn toàn là “giá bán”

Các `p_{tgk}` là:

\[
p_{tgk}
=\frac{
\sum_{\text{booking trong ô }(t,g,k)}
\operatorname{net\_platform\_revenue}
}{
\#\text{booking hợp lệ trong ô}
}.
\]

Do đó `p` có thể đổi vì:

- Phí nền tảng/hoa hồng thay đổi.
- Khuyến mại, miễn phí hoặc cách ghi nhận discount thay đổi.
- Doanh thu trung bình booking tăng do thời hạn thuê hay giá trị đơn thay đổi.
- Mix listing/địa bàn thay đổi **ngay bên trong ô Phòng hoặc Căn hộ**.
- Các khoản refund hoặc chính sách ghi nhận doanh thu thay đổi.

**Vì vậy, cấu phần sẽ được gọi là “hiệu ứng đơn giá doanh thu thực thu trong ô”**, không mặc định là hiệu ứng causal của việc **tăng bảng giá**.

## 4. Cầu nối có thứ tự: lượng → nhóm khách → loại booking → đơn giá

### 4.1. Khóa thứ tự để tránh residual không giải thích được

Định nghĩa hàm:

\[
R(Q,s,m,p)
=Q\sum_gs_g\sum_km_{k\mid g}p_{gk}.
\]

Ta đi theo **bốn bước**:

**Mỗi bước chỉ thay một nhóm đầu vào, giữ tất cả nhóm khác đúng như trạng thái vừa đạt ở bước trước.**

1. **Gốc:** `R(Q_0,s_0,m_0,p_0)=R_0`.
2. **Lượng:** thay `Q_0\to Q_1`, giữ `s_0,m_0,p_0`.
3. **Nhóm khách:** thay `s_0\to s_1`, giữ `Q_1,m_0,p_0`.
4. **Loại booking trong nhóm:** thay `m_0\to m_1`, giữ `Q_1,s_1,p_0`.
5. **Đơn giá thuần trong ô:** thay `p_0\to p_1`, đạt `R_1`.

Nhờ chuỗi này:

\[
\boxed{
\Delta R
=E_Q+E_s+E_m+E_p
}
\]

**không có residual** nếu số liệu đầu vào đầy đủ, nhất quán và tính đủ độ chính xác. **Đây là một quy ước phân rã theo thứ tự**, không phải duy nhất về mặt toán học.

### 4.2. Bước 1 — Hiệu ứng lượng booking

Tháng 9 có bình quân `146` nghìn VND/booking ở **mix và đơn giá tháng 9**. Nếu chỉ tăng số booking từ 200 lên 220, mọi cơ cấu/đơn giá giữ nguyên:

\[
R_Q=R(Q_1,s_0,m_0,p_0)
=220\times146
=\boxed{32.120\text{ nghìn VND}}.
\]

\[
\boxed{
E_Q=32.120-29.200
=+2.920\text{ nghìn VND}
}.
\]

**Diễn giải:** Nếu có thêm 20 booking nhưng giữ cấu trúc và giá thực thu tháng 9, doanh thu tăng **2,920 triệu VND**. Không được diễn giải rằng “các nỗ lực tăng trưởng tạo thêm 2,920 triệu” vì không có thiết kế nhân quả.

### 4.3. Bước 2 — Hiệu ứng chuyển nhóm khách hàng

Đơn giá doanh thu bình quân **theo nhóm ở mix loại tháng 9**:

Mới:

\[
\bar p_{0,\mathrm{Mới}}
=0{,}80(100)+0{,}20(250)
=\boxed{130}.
\]

Quay lại:

\[
\bar p_{0,\mathrm{Quay\ lại}}
=0{,}60(110)+0{,}40(240)
=\boxed{162}.
\]

Sau khi đã giữ **tổng 220 booking**, chuyển cơ cấu nhóm tháng 9 (100/100 trên 200) sang tháng 10 (100/120 trên 220), nhưng giữ loại booking và đơn giá tháng 9:

\[
\begin{aligned}
R_{QS}
&=220\left[
\frac{100}{220}(130)
+\frac{120}{220}(162)
\right]\\
&=100(130)+120(162)\\
&=\boxed{32.440\text{ nghìn VND}}.
\end{aligned}
\]

\[
\boxed{
E_s=32.440-32.120
=+320\text{ nghìn VND}
}.
\]

**Diễn giải:** Trong quy ước **lượng trước, nhóm sau**, cơ cấu booking chuyển thêm sang nhóm Quay lại (có doanh thu bình quân gốc cao hơn) đóng góp **+0,320 triệu VND**. Đây là **cơ cấu booking**, không phải số người quay lại thực tế tăng bao nhiêu.

### 4.4. Bước 3 — Hiệu ứng đổi cơ cấu loại booking trong từng nhóm

Giữ `Q_1=220`, `s_1` và mức giá **tháng 9**, nhưng áp dụng tỷ trọng loại booking **tháng 10 trong mỗi nhóm**:

Mới, mix tháng 10 ở mức giá tháng 9:

\[
0{,}70(100)+0{,}30(250)
=\boxed{145\text{ nghìn VND/booking}}.
\]

Quay lại, mix tháng 10 ở mức giá tháng 9:

\[
0{,}55(110)+0{,}45(240)
=\boxed{168{,}5\text{ nghìn VND/booking}}.
\]

\[
\begin{aligned}
R_{QSM}
&=100(145)+120(168{,}5)\\
&=14.500+20.220\\
&=\boxed{34.720\text{ nghìn VND}}.
\end{aligned}
\]

\[
\boxed{
E_m=34.720-32.440
=+2.280\text{ nghìn VND}
}.
\]

**Diễn giải:** Cơ cấu chuyển từ Phòng sang Căn hộ **bên trong mỗi nhóm** đóng góp **+2,280 triệu VND** ở giá thuần gốc, sau khi đã tính lượng và mix nhóm ở bước trước.

### 4.5. Bước 4 — Hiệu ứng đơn giá doanh thu thực thu

Đến đây, **số booking của từng ô đã bằng tháng 10**; giữ chúng và cập nhật `p_0\to p_1`.

\[
\begin{aligned}
E_p
&=\sum_{g,k}q_{1,g,k}(p_{1,g,k}-p_{0,g,k})\\
&=70(105-100)+30(260-250)\\
&\quad+66(112-110)+54(255-240)\\
&=350+300+132+810\\
&=\boxed{1.592\text{ nghìn VND}}.
\end{aligned}
\]

Tổng cuối:

\[
34.720+1.592
=\boxed{36.312\text{ nghìn VND}}
=R_1.
\]

**Diễn giải:** Sau khi giữ số booking và cơ cấu đúng tháng 10, biến động doanh thu bình quân **trong từng ô nhóm × loại booking** giải thích **+1,592 triệu VND**. Không gọi đây là toàn bộ hiệu quả “tăng giá niêm yết” nếu thiếu dữ liệu discount/tenure/cấu trúc đơn.

### 4.6. Đối soát toàn cầu

| Bước | Trạng thái giả định | Doanh thu (nghìn VND) | Chênh so với bước trước (nghìn VND) |
|---|---|---:|---:|
| **0** | Gốc tháng 9 `Q_0,s_0,m_0,p_0` | **29.200** | — |
| **1** | Chỉ cập nhật tổng lượng `Q_1` | **32.120** | **+2.920** |
| **2** | Cập nhật cơ cấu nhóm `s_1` | **32.440** | **+320** |
| **3** | Cập nhật loại booking trong nhóm `m_1` | **34.720** | **+2.280** |
| **4** | Cập nhật đơn giá thực thu `p_1` | **36.312** | **+1.592** |
| **Tổng** | Tháng 10 thực tế | **36.312** | **+7.112** |

\[
\boxed{
2.920+320+2.280+1.592
=7.112
}.
\]

**Tổng phải cộng đúng bằng `R_1-R_0`.** Nếu không, cần kiểm tra kiểu dữ liệu, rounding, ô thiếu, định nghĩa đơn vị, kỳ, điều kiện lọc hoặc công thức. Không tạo một hạng “other” lớn rồi mặc định coi residual là hành vi khách hàng.

### 4.7. Tỷ trọng đóng góp vào **mức tăng tuyệt đối**

| Yếu tố | Tăng thêm (triệu VND) | Tỷ trọng trong `\Delta R=7{,}112` triệu |
|---|---:|---:|
| Lượng | **+2,920** | **≈41,06%** |
| Cơ cấu nhóm khách | **+0,320** | **≈4,50%** |
| Cơ cấu loại booking trong nhóm | **+2,280** | **≈32,06%** |
| Đơn giá thuần trong ô | **+1,592** | **≈22,38%** |
| **Tổng** | **+7,112** | **100%** |

Các tỷ trọng này dùng **mẫu số là mức tăng 7,112 triệu**, không phải tổng doanh thu tháng 10. Nếu `\Delta R` nhỏ, bằng 0 hoặc âm, tỷ trọng tương đối theo mức tăng có thể rất khó diễn giải; lúc đó ưu tiên số tiền tuyệt đối và tác động trên mẫu số doanh thu gốc.

## 5. Không có một cách phân rã duy nhất: tương tác và thứ tự

### 5.1. Tại sao đổi thứ tự sẽ đổi phần “đóng góp” của từng yếu tố?

Doanh thu là **tích** giữa lượng, các tỷ trọng và đơn giá. Nếu hai biến cùng tăng, có một phần doanh thu được tạo bởi **tương tác** của chúng. Khi xây cầu nối theo thứ tự, yếu tố được thay sau thường nhận một phần tương tác đã tích lũy.

Ví dụ với một ô booking:

\[
\Delta(qp)=q_1p_1-q_0p_0.
\]

Nếu thay **lượng trước, giá sau**:

\[
\Delta(qp)
=(q_1-q_0)p_0+q_1(p_1-p_0).
\]

Nếu thay **giá trước, lượng sau**:

\[
\Delta(qp)
=q_0(p_1-p_0)+(q_1-q_0)p_1.
\]

Cả hai đều đúng, nhưng phần “giá” là `q_1\Delta p` ở cách thứ nhất và `q_0\Delta p` ở cách thứ hai. Chênh lệch giữa chúng là `(q_1-q_0)(p_1-p_0)`, tức **tương tác giá × lượng**.

### 5.2. Kiểm tra ngay trên dữ liệu bài

Ở cầu nối **giá cuối cùng**, price effect là:

\[
E_p^{\mathrm{price\ last}}
=70(5)+30(10)+66(2)+54(15)
=\boxed{1.592\text{ nghìn VND}}.
\]

Nếu lấy **mức giá tháng 10 áp trước lên lượng của từng ô tháng 9**, price effect đầu tiên là:

\[
\begin{aligned}
E_p^{\mathrm{price\ first}}
&=80(5)+20(10)+60(2)+40(15)\\
&=400+200+120+600\\
&=\boxed{1.320\text{ nghìn VND}}.
\end{aligned}
\]

Hai số khác nhau:

\[
1.592-1.320=\boxed{272\text{ nghìn VND}}.
\]

**Không phải lỗi tính**: 272 nghìn là phần tương tác giữa thay đổi số booking ở mỗi ô và thay đổi doanh thu thuần/booking, được gán cho yếu tố khác nhau khi đổi thứ tự. Trong mô hình đầy đủ còn có tương tác giữa `Q,s,m,p`.

### 5.3. Quy ước “cầu nối có thứ tự” nên được ghi ngay đầu báo cáo

Một tuyên bố đủ rõ:

> “Revenue bridge dùng thứ tự **tổng booking → cơ cấu khách hàng → cơ cấu loại booking trong từng nhóm → doanh thu thuần bình quân trong ô**. Tất cả lượng và cơ cấu được thay về kỳ sau trước khi thay đơn giá; hiệu ứng tương tác được phân bổ theo thứ tự ấy.”

Với quy ước này, **+2,920/+0,320/+2,280/+1,592 triệu** là câu trả lời chính xác và có thể tái lập.

Nhưng nó **không mang tính bất biến theo thứ tự**. Nếu hai bộ phận dùng cầu nối khác thứ tự rồi so từng “price effect”, họ có thể tranh luận dù **cả hai đối soát được ΔR**. Cần thống nhất method version trước khi so sánh.

### 5.4. Phân bổ đối xứng bằng Shapley decomposition

Nếu muốn một cách **không ưu tiên cố định bất kỳ yếu tố nào trong bốn yếu tố**, có thể tính trung bình contribution trên **mọi `4!=24` thứ tự thay biến**. Đây là nguyên tắc **Shapley decomposition**, dùng ở đây như một **phép chia phần chênh lệch theo quy ước đối xứng**, không phải ước lượng causal effect.

Đặt tập các yếu tố:

\[
F=\{Q,s,m,p\}.
\]

Với một tập `A\subseteq F`, đặt `v(A)` là doanh thu khi các yếu tố thuộc `A` dùng giá trị **kỳ sau**, các yếu tố còn lại dùng giá trị **kỳ gốc**.

Đóng góp Shapley của yếu tố `f`:

\[
\boxed{
\phi_f
=\sum_{A\subseteq F\setminus\{f\}}
\frac{|A|!\,(|F|-|A|-1)!}{|F|!}
\left[v(A\cup\{f\})-v(A)\right]
}.
\]

Tính trên **cùng bảng 8 ô**, với giá trị chính xác trước khi làm tròn:

| Yếu tố | Bridge có thứ tự (nghìn VND) | Shapley đối xứng (nghìn VND, xấp xỉ) |
|---|---:|---:|
| **Tổng booking `Q`** | **2.920** | **3.109,701** |
| **Nhóm khách `s`** | **320** | **270,549** |
| **Loại booking trong nhóm `m`** | **2.280** | **2.278,110** |
| **Đơn giá thực thu `p`** | **1.592** | **1.453,640** |
| **Tổng** | **7.112** | **7.112,000** |

Ví dụ Shapley lượng:

\[
\phi_Q\approx3.109{,}701\text{ nghìn VND}.
\]

Hai phương pháp đều có:

\[
\boxed{\sum_f E_f=\sum_f\phi_f=\Delta R=7.112}.
\]

**Những số Shapley là kết quả toán học trên dữ liệu giả định và bốn yếu tố đã định nghĩa**. Không suy rằng “sự đóng góp thật của giá” đã được xác định khách quan ngoài mô hình, vì chính lựa chọn nhóm khách, loại booking, đơn giá thực thu và thứ tự/chiến lược phân bổ tương tác là một quyết định phân tích.

### 5.5. Khi nào dùng bridge, khi nào dùng Shapley?

| Nhu cầu | Cách thường phù hợp | Phải công bố |
|---|---|---|
| Executive waterfall dễ kiểm tra | **Bridge có thứ tự** | Thứ tự, kỳ gốc, kỳ sau, xử lý dữ liệu thiếu và residual. |
| Phân chia tương tác đối xứng giữa nhiều yếu tố | **Shapley** | Định nghĩa factors, hàm revenue, các trạng thái counterfactual giả lập, 24 permutations. |
| Theo dõi tác động của thay đổi giá **causal** | **Thiết kế thí nghiệm/nhân quả** | Assignment, counterfactual, guardrails, margin và sensitivity. |
| Giám sát tăng trưởng hàng tháng | **Bridge + KPI quality** | Cùng taxonomy, snapshot, định nghĩa revenue và so sánh có điều chỉnh thời gian. |

Trong bài này, để thống nhất bài tập và SQL/Python/R, **bridge có thứ tự Q→s→m→p là phương pháp chính**. Shapley dùng để minh họa **độ nhạy với việc phân bổ tương tác**.

### 5.6. Không tự tạo một “giá trung bình” để lấp ô mất sản phẩm

Nếu tháng 9 một nhóm chưa hề có booking Căn hộ:

\[
q_{0,g,\mathrm{Căn\ hộ}}=0,
\]

thì:

\[
p_{0,g,\mathrm{Căn\ hộ}}
=R_{0,g,\mathrm{Căn\ hộ}}/0
\]

**không xác định**. Cầu nối yêu cầu `p_0` ở ô ấy sẽ không có input hợp lệ. Không được tự gán **0 VND/booking**: đó là một giả định kinh tế khác và có thể làm phồng price effect.

Các hướng xử lý, tùy bài toán:

- Tạo nhóm **“sản phẩm mới” / “sản phẩm ngừng bán”** với hạng giải thích riêng.
- Sử dụng một **reference unit value** được công bố (ví dụ định giá tương đương có khả năng so sánh), đồng thời báo sensitivity theo reference.
- Gộp các loại sản phẩm với lý do rõ ràng để bảo đảm common support.
- Dùng phương pháp chỉ số hoặc decomposition xử lý entry/exit hợp lệ.

**Không gộp một cell q=0 với missing tracking thành cùng một trường hợp**. `0 booking thực` khác `chưa có dữ liệu đáng tin`.

## 6. Hai góc nhìn bổ sung: theo nhóm, theo sản phẩm và theo ngày

### 6.1. Đóng góp tăng doanh thu của từng nhóm khách

Tổng hợp trực tiếp theo **nhóm khách**:

| Nhóm | Doanh thu tháng 9 (nghìn VND) | Doanh thu tháng 10 | Chênh lệch |
|---|---:|---:|---:|
| **Mới** | 8.000+5.000 = **13.000** | 7.350+7.800 = **15.150** | **+2.150** |
| **Quay lại** | 6.600+9.600 = **16.200** | 7.392+13.770 = **21.162** | **+4.962** |
| **Tổng** | **29.200** | **36.312** | **+7.112** |

**Nhóm Quay lại giải thích 4,962 triệu VND của mức chênh theo góc nhìn phân chia khách hàng**, nhưng **không đồng nghĩa customer-mix effect là 4,962 triệu**.

Tại sao?

- `+4.962` bao gồm **thay đổi lượng Quay lại**, **mix Phòng/Căn hộ trong Quay lại**, và **đơn giá ở hai loại**.
- `+0.320` trong bridge là hiệu ứng **chỉ đổi tỷ trọng hai nhóm** khi giữ các yếu tố khác theo thứ tự quy định.

**Đừng cộng +4,962 triệu theo nhóm với +0,320 triệu theo yếu tố**, vì chúng là **hai cách cắt cùng một biến động 7,112 triệu**, sẽ double count.

### 6.2. Đóng góp tăng doanh thu của từng loại booking

| Loại | Doanh thu tháng 9 | Doanh thu tháng 10 | Chênh lệch |
|---|---:|---:|---:|
| **Phòng** | 8.000+6.600 = **14.600** | 7.350+7.392 = **14.742** | **+142** |
| **Căn hộ** | 5.000+9.600 = **14.600** | 7.800+13.770 = **21.570** | **+6.970** |
| **Tổng** | **29.200** | **36.312** | **+7.112** |

Số booking Căn hộ:

\[
q_{0,\mathrm{Căn\ hộ}}=20+40=60,
\quad
q_{1,\mathrm{Căn\ hộ}}=30+54=84.
\]

Tỷ trọng tổng số booking Căn hộ tăng:

\[
60/200=30\%
\longrightarrow84/220\approx38{,}18\%.
\]

**Tăng 6,970 triệu doanh thu Căn hộ không phải hiệu ứng mix loại booking +2,280 triệu**: 6,970 đã chứa tăng lượng lẫn thay đổi `p` và nhóm khách. Trong khi +2,280 chỉ là một thành phần của bridge bốn yếu tố.

### 6.3. Tháng 9 có 30 ngày, tháng 10 có 31 ngày

Booking/ngày:

\[
\operatorname{BookingsPerDay}_0
=200/30\approx6{,}667,
\]

\[
\operatorname{BookingsPerDay}_1
=220/31\approx7{,}097.
\]

Tăng booking/ngày:

\[
\frac{220/31}{200/30}-1
=\frac{6600}{6200}-1
\approx\boxed{+6{,}45\%}.
\]

Trong khi **tổng booking tăng 10%**, tốc độ theo ngày chỉ tăng khoảng **6,45%**. **Hiệu ứng lượng +2,920 triệu của bridge lịch tháng** có thể bao gồm một phần do tháng 10 dài hơn, chứ không thể tự xem là nhu cầu trên mỗi ngày tăng 10%.

Doanh thu/ngày:

\[
\frac{29.200}{30}
\approx973{,}333\text{ nghìn VND/ngày},
\]

\[
\frac{36.312}{31}
\approx1.171{,}355\text{ nghìn VND/ngày}.
\]

Tăng doanh thu/ngày:

\[
\frac{36.312/31}{29.200/30}-1
\approx\boxed{+20{,}34\%}.
\]

**Đây là một chỉ số chuẩn hóa thời gian khác với tăng tổng doanh thu +24,36%**. Cả hai có thể đúng, tùy mục tiêu báo cáo. Với nghiên cứu nhu cầu và hành động tăng trưởng, nên xem cả **số ngày, ngày trong tuần, seasonality và holiday mix**, không tự khẳng định phần chênh là tác động của quảng cáo hoặc giá.

### 6.4. Nếu cần so một “tháng 30 ngày tương đương”

Chỉ như một phép **rescale mô tả**, nhân kết quả tháng 10 với `30/31`:

\[
R_{1,\mathrm{30d\ equivalent}}
=36.312\times\frac{30}{31}
\approx35.140{,}645\text{ nghìn VND}.
\]

So với tháng 9:

\[
35.140{,}645-29.200
=\boxed{5.940{,}645\text{ nghìn VND}}.
\]

**Đây không phải doanh thu thực của một tập đơn tháng 10 đã rút xuống 30 ngày**, mà chỉ là chuẩn hóa theo trung bình ngày với giả định mỗi ngày có giá trị tương tự nhau. Nếu tuần cuối tháng có hành vi khác, cần so theo ngày/tuần/seasonality và dùng mô hình thích hợp.

### 6.5. Nhóm khách quay lại và hiệu quả kinh doanh

Trong toy, nhóm Quay lại có revenue/booking gốc:

\[
16.200/100=162\text{ nghìn VND},
\]

và tháng 10:

\[
21.162/120=\boxed{176{,}35\text{ nghìn VND}}.
\]

Nhóm Mới có:

\[
13.000/100=130,
\quad
15.150/100=\boxed{151{,}5}.
\]

Những số này cho thấy khác biệt **mô tả** trong revenue per booking. Không kết luận:

- Khách quay lại có **CLV tăng**: cần dữ liệu dài hạn, chi phí giữ chân và rủi ro bỏ đi.
- Chiến dịch giữ chân **gây ra** +4,962 triệu: chưa có holdout.
- Cần ưu tiên khách quay lại bất chấp quyền tiếp cận sản phẩm hoặc fairness: cần guardrails.

**Một phân khúc có doanh thu cao hơn không đồng nghĩa một đồng chi tiêu marketing cho phân khúc ấy sẽ tạo nhiều giá trị tăng thêm hơn.**

## 7. Chuẩn bị dữ liệu thật: từ booking ledger đến bảng bốn yếu tố

### 7.1. Khóa mục tiêu đo trước khi truy vấn

Một yêu cầu phân tích mẫu:

> “Phân rã **net platform revenue gắn với booking hợp lệ phát sinh trong tháng 9 và tháng 10/2026**, được quyết toán ở cùng một snapshot, theo số booking, tỷ trọng booking khách Mới/Quay lại, tỷ trọng Phòng/Căn hộ bên trong nhóm và net revenue bình quân mỗi booking.”

**Không ngầm coi số revenue gắn với tháng booking là doanh thu kế toán được công nhận trong tháng.** Nếu một booking xảy ra ngày 30/09 nhưng phí nền tảng chỉ được ghi nhận trong tháng 10, phân tích **booking-cohort revenue** và phân tích **P&L recognized revenue by recognition date** sẽ khác nhau. Bài giả định ***booking-date cohort revenue*** có net value được chốt tại snapshot chung. Nếu câu hỏi là P&L, phải chọn `recognized_at`, bút toán ledger và chính sách ghi nhận doanh thu phù hợp.

### 7.2. Các bảng nguồn đề xuất

| Nguồn | Grain cần thiết | Vai trò |
|---|---|---|
| `bookings` | Một canonical booking | Booking ID, user ID, booking time, loại đơn tại thời điểm đặt. |
| `booking_revenue_snapshot` | Một booking × một as-of snapshot | Net platform revenue VND, trạng thái valid/refund, phiên bản chính sách. |
| `customer_booking_lifecycle` | Một booking × một phiên bản lifecycle | Số thứ tự booking hợp lệ **trong toàn lịch sử**, để xác định Mới/Quay lại tại thời điểm đơn. |
| `product_type_history` | Listing/type có hiệu lực theo thời gian | Tránh dùng category hiện tại sửa hồi tố. |
| `fx_rates` (nếu nhiều tiền tệ) | Tiền tệ × ngày/giờ theo policy | Quy đổi VND có căn cứ. |

**Nguyên tắc:** Mỗi nguồn cần được đưa về một bản ghi **trên `canonical_booking_id`** trước khi tổng hợp. Không JOIN trực tiếp booking với lịch sử refund events và product type updates rồi `SUM(revenue)`; join fan-out có thể nhân số tiền.

### 7.3. Các quality gates cần đạt

- **Canonical booking uniqueness:** một booking ID duy nhất trên scope/snapshot.
- **Status nhất quán:** chỉ xét booking đúng định nghĩa `VALID`; hoàn/hủy hoặc refund đến muộn cần cùng chính sách as-of.
- **Net revenue identity:** biết revenue đã trừ những khoản gì; không trừ voucher/refund lần hai.
- **Currency:** tất cả doanh thu được đưa về VND bằng một chính sách thống nhất, không cộng các số tiền nguyên trạng khác currency.
- **Segment lifecycle:** nhãn Mới/Quay lại lấy từ lịch sử **trước và tại booking**, không dùng future outcome hoặc chỉ đếm đơn trong một kỳ.
- **Product taxonomy:** Phòng/Căn hộ loại trừ nhau và bao phủ mọi booking của scope; có category **Unknown** nếu cần điều tra, không im lặng loại.
- **Time zone và window:** dùng khoảng đóng–mở `[from,to)` để không trùng đơn ở biên tháng.
- **Price/revenue per booking:** không tính trung bình price từ các dòng ledger installment thay vì booking.
- **Coverage/maturity:** số booking chưa hoàn tất quyết toán được báo riêng, không coi missing margin/revenue là zero.

### 7.4. Ví dụ tại sao JOIN thô nhân doanh thu

Một booking tạo **2 payment attempts** và **3 events hỗ trợ**. Nếu JOIN cả hai bảng thô theo booking ID:

\[
1\text{ booking}\times2\text{ payment rows}
\times3\text{ support rows}
=6\text{ joined rows}.
\]

Nếu booking có net revenue **100.000 VND**, `SUM(booking_revenue)` sau join có thể thành **600.000 VND**, dù booking chỉ tạo 100.000. **Không thể sửa bằng cách thêm `DISTINCT` tùy ý** khi hai booking hợp lệ cùng số tiền. Phải aggregate từng bảng ở grain đúng trước join, hoặc chọn snapshot đã được curated.

## 8. SQL PostgreSQL: tái tạo bridge từ chính 8 ô giả định

Các truy vấn mục này là **SQL tự chứa** dùng `VALUES`, không đọc bất kỳ bảng thật nào. Đơn vị `unit_rev_k` là **nghìn VND/booking**, `r_k` là **nghìn VND**. Chạy độc lập trong PostgreSQL; các ví dụ dài hơn có thể đặt trong cùng một phiên để đối chiếu.

### 8.1. Dữ liệu 8 ô và tổng doanh thu

```sql
WITH cells(period, customer_group, booking_type, q, unit_rev_k) AS (
    VALUES
      ('2026-09','Moi','Phong',80,100::numeric),
      ('2026-09','Moi','Can_ho',20,250::numeric),
      ('2026-09','Quay_lai','Phong',60,110::numeric),
      ('2026-09','Quay_lai','Can_ho',40,240::numeric),
      ('2026-10','Moi','Phong',70,105::numeric),
      ('2026-10','Moi','Can_ho',30,260::numeric),
      ('2026-10','Quay_lai','Phong',66,112::numeric),
      ('2026-10','Quay_lai','Can_ho',54,255::numeric)
)
SELECT
    period,
    SUM(q) AS bookings,
    SUM(q * unit_rev_k) AS revenue_k_vnd,
    SUM(q * unit_rev_k) / NULLIF(SUM(q),0)
      AS weighted_rev_per_booking_k_vnd
FROM cells
GROUP BY period
ORDER BY period;
```

Kết quả kỳ vọng:

| Period | Bookings | Revenue (nghìn VND) | Weighted unit revenue (nghìn VND) |
|---|---:|---:|---:|
| `2026-09` | **200** | **29.200** | **146** |
| `2026-10` | **220** | **36.312** | **≈165,054545** |

**Không dùng `AVG(unit_rev_k)`**: đó là trung bình bốn ô, không phải **trung bình mỗi booking**. Công thức đúng là `SUM(q*unit_rev_k)/SUM(q)`.

### 8.2. Truy vấn bridge bốn bước đầy đủ

Để tránh phụ thuộc truy vấn trước, đoạn sau **tự khởi tạo dữ liệu lại bằng CTE**. Nó pivot 8 dòng thành 4 ô (`q0,p0,q1,p1`), tính tổng theo nhóm và tổng toàn kỳ, rồi lần lượt xây bốn trạng thái.

```sql
WITH cells(period, customer_group, booking_type, q, unit_rev_k) AS (
    VALUES
      ('2026-09','Moi','Phong',80,100::numeric),
      ('2026-09','Moi','Can_ho',20,250::numeric),
      ('2026-09','Quay_lai','Phong',60,110::numeric),
      ('2026-09','Quay_lai','Can_ho',40,240::numeric),
      ('2026-10','Moi','Phong',70,105::numeric),
      ('2026-10','Moi','Can_ho',30,260::numeric),
      ('2026-10','Quay_lai','Phong',66,112::numeric),
      ('2026-10','Quay_lai','Can_ho',54,255::numeric)
),
cell_pair AS (
    SELECT
        customer_group,
        booking_type,
        MAX(q) FILTER (
            WHERE period='2026-09'
        )::numeric AS q0,
        MAX(q) FILTER (
            WHERE period='2026-10'
        )::numeric AS q1,
        MAX(unit_rev_k) FILTER (
            WHERE period='2026-09'
        ) AS p0,
        MAX(unit_rev_k) FILTER (
            WHERE period='2026-10'
        ) AS p1
    FROM cells
    GROUP BY customer_group,booking_type
),
segment_totals AS (
    SELECT
        customer_group,
        SUM(q0) AS q0_g,
        SUM(q1) AS q1_g
    FROM cell_pair
    GROUP BY customer_group
),
overall AS (
    SELECT
        SUM(q0) AS q0_total,
        SUM(q1) AS q1_total
    FROM cell_pair
),
stages AS (
    SELECT
        SUM(c.q0*c.p0) AS r0,
        SUM(c.q0*c.p0)
          * (t.q1_total / NULLIF(t.q0_total,0))
            AS after_volume,
        SUM(
            s.q1_g
            * (c.q0 / NULLIF(s.q0_g,0))
            * c.p0
        ) AS after_customer_mix,
        SUM(c.q1*c.p0)
            AS after_type_mix,
        SUM(c.q1*c.p1) AS r1
    FROM cell_pair c
    JOIN segment_totals s
      ON s.customer_group=c.customer_group
    CROSS JOIN overall t
    GROUP BY t.q0_total,t.q1_total
)
SELECT
    r0,
    after_volume,
    after_customer_mix,
    after_type_mix,
    r1,
    after_volume-r0 AS effect_volume,
    after_customer_mix-after_volume
        AS effect_customer_mix,
    after_type_mix-after_customer_mix
        AS effect_type_mix,
    r1-after_type_mix AS effect_unit_revenue,
    r1-r0 AS actual_change,
    (
        (after_volume-r0)
        +(after_customer_mix-after_volume)
        +(after_type_mix-after_customer_mix)
        +(r1-after_type_mix)
    )-(r1-r0) AS reconciliation_residual
FROM stages;
```

**Kỳ vọng theo đơn vị nghìn VND:**

| Trường | Giá trị |
|---|---:|
| `r0` | **29.200** |
| `after_volume` | **32.120** |
| `after_customer_mix` | **32.440** |
| `after_type_mix` | **34.720** |
| `r1` | **36.312** |
| `effect_volume` | **+2.920** |
| `effect_customer_mix` | **+320** |
| `effect_type_mix` | **+2.280** |
| `effect_unit_revenue` | **+1.592** |
| `actual_change` | **+7.112** |
| `reconciliation_residual` | **0** |

**Chỉ áp dụng truy vấn này khi** mỗi cặp `(customer_group,booking_type)` có đúng một dòng trong mỗi kỳ và `q0_g>0`. Trường hợp ô tháng gốc thiếu/đơn giá không xác định sẽ sinh `NULL` hoặc số sai nếu ép giá 0; phải có **quality gate** và chiến lược hỗ trợ sản phẩm mới như mục 5.6, không coi `MAX()` là cách xử lý duplicate bất kỳ.

### 8.3. Kiểm tra tính duy nhất và tính đầy đủ trước khi pivot

```sql
WITH cells(period, customer_group, booking_type, q, unit_rev_k) AS (
    VALUES
      ('2026-09','Moi','Phong',80,100::numeric),
      ('2026-09','Moi','Can_ho',20,250::numeric),
      ('2026-09','Quay_lai','Phong',60,110::numeric),
      ('2026-09','Quay_lai','Can_ho',40,240::numeric),
      ('2026-10','Moi','Phong',70,105::numeric),
      ('2026-10','Moi','Can_ho',30,260::numeric),
      ('2026-10','Quay_lai','Phong',66,112::numeric),
      ('2026-10','Quay_lai','Can_ho',54,255::numeric)
)
SELECT
    customer_group,booking_type,
    COUNT(*) AS rows_across_periods,
    COUNT(*) FILTER (
        WHERE period='2026-09'
    ) AS rows_in_base,
    COUNT(*) FILTER (
        WHERE period='2026-10'
    ) AS rows_in_current,
    MIN(q) AS min_bookings_in_any_row,
    COUNT(*) FILTER (
        WHERE unit_rev_k IS NULL
    ) AS null_unit_revenue_rows
FROM cells
GROUP BY customer_group,booking_type
HAVING COUNT(*) <> 2
    OR COUNT(*) FILTER (
        WHERE period='2026-09'
    ) <> 1
    OR COUNT(*) FILTER (
        WHERE period='2026-10'
    ) <> 1
    OR MIN(q) <= 0
    OR COUNT(*) FILTER (
        WHERE unit_rev_k IS NULL
    ) > 0;
```

**Kỳ vọng: không có hàng lỗi**. Trong production, những ô không có booking ở kỳ gốc cần chính sách xử lý riêng; **không xóa ô để chỉ giữ các sản phẩm sống sót mà không báo coverage**.

### 8.4. SQL minh họa lấy booking-grain từ bảng curated

Ví dụ này là **khung logic**, không thể chạy nếu chưa có các bảng và trường đúng tên. Giả định bảng `booking_revenue_snapshot` đã bảo đảm **một dòng trên `(tenant_id,canonical_booking_id,as_of_at)`**, và chứa sẵn nhãn vòng đời tại thời điểm booking:

```sql
-- Khung logic: THAY schema theo hệ thống đã QA.
WITH scoped_bookings AS (
    SELECT
        b.canonical_booking_id,
        b.canonical_user_id,
        b.booked_at,
        b.product_type_at_booking,
        b.booking_sequence_asof,
        b.net_platform_revenue_vnd,
        CASE
            WHEN b.booked_at <
              TIMESTAMPTZ '2026-10-01 00:00:00+07'
            THEN '2026-09'
            ELSE '2026-10'
        END AS period,
        CASE
            WHEN b.booking_sequence_asof = 1 THEN 'Moi'
            ELSE 'Quay_lai'
        END AS customer_group
    FROM booking_revenue_snapshot b
    WHERE b.tenant_id = :tenant_id
      AND b.as_of_at =
          TIMESTAMPTZ '2026-11-15 00:00:00+07'
      AND b.final_status = 'VALID'
      AND b.booked_at >=
          TIMESTAMPTZ '2026-09-01 00:00:00+07'
      AND b.booked_at <
          TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND b.product_type_at_booking IN ('Phong','Can_ho')
      AND b.booking_sequence_asof >= 1
),
cells AS (
    SELECT
        period,
        customer_group,
        product_type_at_booking AS booking_type,
        COUNT(*) AS q,
        SUM(net_platform_revenue_vnd)::numeric
            AS revenue_vnd
    FROM scoped_bookings
    GROUP BY period,customer_group,product_type_at_booking
)
SELECT
    period,customer_group,booking_type,
    q,revenue_vnd,
    revenue_vnd/NULLIF(q,0)
        AS realized_unit_revenue_vnd
FROM cells
ORDER BY period,customer_group,booking_type;
```

**Ghi chú quan trọng:** Đây là **booking-date cohort revenue tại cùng một as-of snapshot**, không mặc nhiên là báo cáo accounting `recognized_at`. Mốc **15/11** trong SQL chỉ là **mốc giả định**; nếu hoàn tiền trong thực tế mất lâu hơn thì dữ liệu có thể chưa mature. Với tổng booking có thuế/phí khác currency hoặc margin âm, phải sửa công thức và data contract trước khi phân rã.

### 8.5. Tại sao không tính “khách quay lại” bằng dữ liệu hai tháng?

Một SQL dễ sai:

```sql
-- SAI về mặt định nghĩa lifecycle nếu lịch sử bị cắt:
-- ROW_NUMBER() OVER (
--   PARTITION BY canonical_user_id
--   ORDER BY booked_at
-- ) chỉ tính các booking nằm trong Sep/Oct.
```

Khách đã từng đặt thuê tháng 5 nhưng booking đầu tiên xuất hiện trong dataset cắt tháng 9 sẽ bị đánh nhãn **Mới** sai.

Đúng hơn phải:

- Tính thứ tự booking từ lịch sử đủ dài theo canonical identity và cùng quy tắc “hợp lệ”.
- Định nghĩa xử lý **nhiều đơn cùng timestamp** và hủy/hoàn.
- Hoặc sử dụng một bảng `booking_sequence_asof` được quản trị và QA, biết rõ có bao phủ lịch sử hay không.

**Không dùng future repeat bookings để gắn nhãn “quay lại” cho một booking xảy ra trước đó**.

## 9. Python/pandas: tái tạo bridge bốn yếu tố

Các đoạn Python dưới **không cần file ngoài** nếu môi trường có `pandas`, `numpy` và `matplotlib` (chỉ dùng để vẽ). Mã tạo đúng bảng 8 ô giả định. Chạy theo thứ tự và đối chiếu các `assert`; bài này **không thực thi Python hay thao tác vào kho dữ liệu**.

### 9.1. Khởi tạo dữ liệu có đơn vị rõ ràng

```python
import numpy as np
import pandas as pd

rows = [
    # period, customer group, booking type, quantity,
    # net platform revenue per valid booking: thousand VND
    ("2026-09", "Moi",      "Phong",  80, 100),
    ("2026-09", "Moi",      "Can_ho", 20, 250),
    ("2026-09", "Quay_lai", "Phong",  60, 110),
    ("2026-09", "Quay_lai", "Can_ho", 40, 240),
    ("2026-10", "Moi",      "Phong",  70, 105),
    ("2026-10", "Moi",      "Can_ho", 30, 260),
    ("2026-10", "Quay_lai", "Phong",  66, 112),
    ("2026-10", "Quay_lai", "Can_ho", 54, 255),
]

df = pd.DataFrame(
    rows,
    columns=[
        "period", "group", "type",
        "q", "unit_revenue_k_vnd",
    ],
)
df["revenue_k_vnd"] = (
    df["q"] * df["unit_revenue_k_vnd"]
)

assert len(df) == 8
assert not df.duplicated(
    ["period", "group", "type"]
).any()
assert df["q"].gt(0).all()
assert df["unit_revenue_k_vnd"].notna().all()
assert df["unit_revenue_k_vnd"].ge(0).all()
assert df["revenue_k_vnd"].notna().all()

period_totals = df.groupby(
    "period", as_index=True
).agg(
    bookings=("q", "sum"),
    revenue_k_vnd=("revenue_k_vnd", "sum"),
)

assert (
    period_totals.loc["2026-09", "bookings"]
    == 200
)
assert (
    period_totals.loc["2026-10", "bookings"]
    == 220
)
assert (
    period_totals.loc["2026-09", "revenue_k_vnd"]
    == 29_200
)
assert (
    period_totals.loc["2026-10", "revenue_k_vnd"]
    == 36_312
)

print(df)
print(period_totals)
```

**Quan trọng:** Giá trị `36_312` ở đây có đơn vị **nghìn VND**, tương ứng **36.312.000 VND**, không phải 36.312 VND. Đừng trộn unit revenue VND với revenue thousand VND trong cùng phép nhân.

### 9.2. Chuyển 8 ô thành hai ma trận cùng thứ tự

```python
groups = ["Moi", "Quay_lai"]
types = ["Phong", "Can_ho"]

index = pd.MultiIndex.from_product(
    [groups, types],
    names=["group", "type"],
)

base = (
    df.loc[df["period"].eq("2026-09")]
    .set_index(["group", "type"])
    .reindex(index)
)
current = (
    df.loc[df["period"].eq("2026-10")]
    .set_index(["group", "type"])
    .reindex(index)
)

assert base["q"].notna().all()
assert current["q"].notna().all()
assert base["unit_revenue_k_vnd"].notna().all()
assert current["unit_revenue_k_vnd"].notna().all()

# Hai ma trận 2x2: row = customer group,
# column = booking type, fixed order as above.
q0 = base["q"].to_numpy(dtype=float).reshape(2, 2)
q1 = current["q"].to_numpy(dtype=float).reshape(2, 2)
p0 = (
    base["unit_revenue_k_vnd"]
    .to_numpy(dtype=float).reshape(2, 2)
)
p1 = (
    current["unit_revenue_k_vnd"]
    .to_numpy(dtype=float).reshape(2, 2)
)

assert np.array_equal(
    q0, [[80, 20], [60, 40]]
)
assert np.array_equal(
    q1, [[70, 30], [66, 54]]
)
assert np.array_equal(
    p0, [[100, 250], [110, 240]]
)
assert np.array_equal(
    p1, [[105, 260], [112, 255]]
)

print("q0:", q0, "q1:", q1, sep="\n")
print("p0:", p0, "p1:", p1, sep="\n")
```

**Không dựa vào thứ tự hàng ngẫu nhiên sau JOIN**. Hai ma trận phải có **cùng thứ tự nhóm × loại**; nếu không, phép nhân `q_1p_0` có thể ghép sai sản phẩm mà tổng vẫn là một số có vẻ hợp lý.

### 9.3. Tính `Q`, `s`, `m` và kiểm tra tổng tỷ trọng

```python
Q0 = float(q0.sum())
Q1 = float(q1.sum())

s0 = q0.sum(axis=1) / Q0
s1 = q1.sum(axis=1) / Q1

m0 = q0 / q0.sum(axis=1, keepdims=True)
m1 = q1 / q1.sum(axis=1, keepdims=True)

assert Q0 == 200
assert Q1 == 220
assert np.allclose(s0, [.5, .5])
assert np.allclose(s1, [100/220, 120/220])
assert np.allclose(
    m0, [[.8, .2], [.6, .4]]
)
assert np.allclose(
    m1, [[.7, .3], [.55, .45]]
)
assert np.isclose(s0.sum(), 1)
assert np.isclose(s1.sum(), 1)
assert np.allclose(m0.sum(axis=1), [1, 1])
assert np.allclose(m1.sum(axis=1), [1, 1])

print("s0", s0, "s1", s1)
print("m0", m0, "m1", m1)
```

**Chỉ dùng phân chia `m=q/q_g` khi `q_g>0` trong từng nhóm/kỳ.** Với nhóm chỉ xuất hiện kỳ sau, tỷ lệ loại của nhóm ở kỳ gốc không xác định và phải có phương án xử lý riêng.

### 9.4. Hàm doanh thu bốn yếu tố và waterfall

```python
def revenue(Q, segment_shares, type_mix, unit_revenue):
    """Return revenue in thousand VND.

    Q: total bookings
    segment_shares: shape (2,)
    type_mix: shape (2,2), each row sums to 1
    unit_revenue: shape (2,2), thousand VND/booking
    """
    return float(
        Q * np.sum(
            segment_shares[:, None]
            * type_mix
            * unit_revenue
        )
    )

stages = {
    "base": revenue(Q0, s0, m0, p0),
    "after_quantity": revenue(Q1, s0, m0, p0),
    "after_customer_mix": revenue(Q1, s1, m0, p0),
    "after_type_mix": revenue(Q1, s1, m1, p0),
    "current": revenue(Q1, s1, m1, p1),
}

effects = {
    "quantity":
        stages["after_quantity"]-stages["base"],
    "customer_mix":
        stages["after_customer_mix"]
        -stages["after_quantity"],
    "type_mix":
        stages["after_type_mix"]
        -stages["after_customer_mix"],
    "unit_revenue":
        stages["current"]-stages["after_type_mix"],
}

assert np.allclose(
    list(stages.values()),
    [29_200, 32_120, 32_440, 34_720, 36_312],
)
assert np.allclose(
    list(effects.values()),
    [2_920, 320, 2_280, 1_592],
)
assert np.isclose(
    sum(effects.values()),
    stages["current"]-stages["base"],
)
assert np.isclose(
    stages["current"]-stages["base"],
    7_112,
)

print(pd.Series(stages, name="revenue_k_vnd"))
print(pd.Series(effects, name="effect_k_vnd"))
```

**Đọc đúng output:** `quantity=2_920` là **2.920.000 VND**, không phải 2.920 đơn. Các effect cùng đơn vị doanh thu **nghìn VND** và **phải cộng đúng 7_112**.

### 9.5. Kiểm tra price effect theo từng ô

```python
cell_price_effect = q1 * (p1-p0)
assert np.array_equal(
    cell_price_effect,
    [[350, 300], [132, 810]],
)
assert np.isclose(
    cell_price_effect.sum(), 1_592
)

base_quantity_price_effect = q0 * (p1-p0)
assert np.isclose(
    base_quantity_price_effect.sum(), 1_320
)
assert np.isclose(
    cell_price_effect.sum()
    - base_quantity_price_effect.sum(),
    272,
)

print("Price-last cell effects (thousand VND):")
print(cell_price_effect)
```

**Giá cuối cùng** dùng `q_1` theo từng ô; nếu business yêu cầu kiểu phân rã Laspeyres dùng `q_0`, phần giá là 1,320 triệu ở toy, và phải **phân bổ tương tác** nhất quán vào các yếu tố còn lại.

### 9.6. Shapley bốn yếu tố: trung bình 24 thứ tự

```python
from itertools import combinations
from math import factorial

factors = ("Q", "s", "m", "p")

def scenario(changed):
    changed = set(changed)
    return revenue(
        Q1 if "Q" in changed else Q0,
        s1 if "s" in changed else s0,
        m1 if "m" in changed else m0,
        p1 if "p" in changed else p0,
    )

def shapley_contribution(factor):
    others = [
        f for f in factors if f != factor
    ]
    contribution = 0.0
    for count in range(4):
        for subset in combinations(others, count):
            weight = (
                factorial(count)
                * factorial(3-count)
                / factorial(4)
            )
            before = scenario(subset)
            after = scenario(
                set(subset) | {factor}
            )
            contribution += weight * (after-before)
    return contribution

shapley = {
    f: shapley_contribution(f)
    for f in factors
}

assert np.isclose(
    sum(shapley.values()),
    scenario(factors)-scenario(()),
)
assert np.isclose(
    sum(shapley.values()), 7_112,
)
assert np.allclose(
    [shapley[f] for f in factors],
    [
        3109.7007575758,
        270.5492424242,
        2278.1098484848,
        1453.6401515152,
    ],
)

print(pd.Series(
    shapley, name="Shapley_effect_k_vnd"
).round(3))
```

**Diễn giải:** Bốn Shapley effects khác cầu nối do tương tác được chia bình quân theo 24 thứ tự; chúng **không biến mô tả doanh thu thành kết quả nhân quả**. Trước khi so sánh model versions, ghi rõ cách định nghĩa `s` và `m`.

### 9.7. Phân rã theo nhóm và loại để kiểm tra hai cách nhìn

```python
by_group = (
    df.pivot_table(
        index="group",
        columns="period",
        values="revenue_k_vnd",
        aggfunc="sum",
    )
)
by_group["delta"] = (
    by_group["2026-10"]-by_group["2026-09"]
)

by_type = (
    df.pivot_table(
        index="type",
        columns="period",
        values="revenue_k_vnd",
        aggfunc="sum",
    )
)
by_type["delta"] = (
    by_type["2026-10"]-by_type["2026-09"]
)

assert by_group.loc["Moi", "delta"] == 2_150
assert by_group.loc["Quay_lai", "delta"] == 4_962
assert by_type.loc["Phong", "delta"] == 142
assert by_type.loc["Can_ho", "delta"] == 6_970
assert by_group["delta"].sum() == 7_112
assert by_type["delta"].sum() == 7_112

print("Business-group lens")
print(by_group)
print("Booking-type lens")
print(by_type)
```

**Không cộng các dòng phân rã theo nhóm và các dòng theo loại rồi xem đó là tổng đóng góp nhiều hơn 7,112 triệu**. Chúng đều là các phép **chia cùng một chênh lệch** theo chiều khác nhau.

### 9.8. Biểu đồ waterfall không làm tròn quá sớm

```python
import matplotlib.pyplot as plt

factor_names = [
    "Lượng",
    "Nhóm khách",
    "Loại trong nhóm",
    "Đơn giá thực thu",
]
factor_values = np.array([
    effects["quantity"],
    effects["customer_mix"],
    effects["type_mix"],
    effects["unit_revenue"],
])

fig, ax = plt.subplots(figsize=(10, 5))

running = stages["base"]
for label, delta in zip(factor_names, factor_values):
    lower = min(running, running+delta)
    ax.bar(
        label, abs(delta),
        bottom=lower,
    )
    ax.text(
        label, max(running, running+delta),
        f"{delta:+,.0f}",
        ha="center", va="bottom",
    )
    running += delta

ax.axhline(stages["base"], linestyle="--",
           label="Tháng 9: 29.200")
ax.axhline(stages["current"], linestyle=":",
           label="Tháng 10: 36.312")
ax.set(
    ylabel="Doanh thu thuần (nghìn VND)",
    title="Revenue bridge: các hiệu ứng cộng đúng tổng",
)
ax.legend()
plt.xticks(rotation=15)
plt.tight_layout()
plt.show()
```

**Biểu đồ này vẽ hiệu ứng**; nếu muốn một waterfall dễ đọc hơn có cột đầu `R_0` và cột cuối `R_1`, hãy bổ sung hai cột total. Đừng vẽ một biểu đồ có các hiệu ứng +2,920/+0,320/+2,280/+1,592 nhưng để trục tung là “booking”, vì đơn vị không đúng.

### 9.9. Kiểm tra các thay đổi giả định

Giả sử ở tháng 10 **đơn giá thực thu nhóm Quay lại–Căn hộ chỉ là 245**, không phải 255 nghìn VND, còn lượng/mix giữ nguyên:

```python
p1_discount_scenario = p1.copy()
p1_discount_scenario[1, 1] = 245

scenario_revenue = revenue(
    Q1, s1, m1, p1_discount_scenario
)
scenario_price_effect = (
    scenario_revenue-stages["after_type_mix"]
)

assert np.isclose(
    scenario_revenue, 35_772
)
assert np.isclose(
    scenario_price_effect, 1_052
)
assert np.isclose(
    scenario_revenue-stages["current"], -540
)
assert np.isclose(
    sum([
        effects["quantity"],
        effects["customer_mix"],
        effects["type_mix"],
        scenario_price_effect,
    ]),
    scenario_revenue-stages["base"],
)

print({
    "new_revenue_k_vnd": scenario_revenue,
    "new_price_effect_k_vnd": scenario_price_effect,
    "new_total_delta_k_vnd": (
        scenario_revenue-stages["base"]
    ),
})
```

Đây là **sensitivity scenario**, không phải dữ liệu thực: giảm 10 nghìn VND/booking ở ô có 54 booking làm doanh thu giảm **540 nghìn VND**. Vì `Q,s,m` giữ nguyên, chỉ price effect của cầu nối thay từ **1.592 xuống 1.052**, tổng tăng từ **7.112 xuống 6.572 nghìn VND**. Nếu chính sách giảm giá còn **làm thay đổi lượng đặt thuê**, không thể giả định `q` giữ nguyên để đo tác động causal.

## 10. R base: tái tạo cầu nối và Shapley

Các đoạn R dưới dùng **base R**, không cần truy cập file hoặc cài thêm package. **Không chạy R trong nhiệm vụ viết bài này**; người học có thể thực thi trong môi trường thực hành và kiểm tra các `stopifnot`.

### 10.1. Nhập đúng dữ liệu 8 ô

```r
cells <- data.frame(
  period=c(
    rep("2026-09",4),
    rep("2026-10",4)
  ),
  group=rep(
    c("Moi","Moi","Quay_lai","Quay_lai"),
    2
  ),
  type=rep(
    c("Phong","Can_ho","Phong","Can_ho"),
    2
  ),
  q=c(80,20,60,40,70,30,66,54),
  unit_k=c(100,250,110,240,105,260,112,255),
  stringsAsFactors=FALSE
)

cells$revenue_k <- cells$q*cells$unit_k

stopifnot(
  nrow(cells)==8L,
  !anyDuplicated(
    cells[c("period","group","type")]
  ),
  all(cells$q>0),
  all(is.finite(cells$unit_k)),
  sum(cells$q[cells$period=="2026-09"])==200,
  sum(cells$q[cells$period=="2026-10"])==220,
  sum(cells$revenue_k[
    cells$period=="2026-09"
  ])==29200,
  sum(cells$revenue_k[
    cells$period=="2026-10"
  ])==36312
)

print(cells)
```

### 10.2. Tạo state `Q,s,m,p` với thứ tự ô cố định

```r
ordered_keys <- c(
  "Moi|Phong",
  "Moi|Can_ho",
  "Quay_lai|Phong",
  "Quay_lai|Can_ho"
)

make_state <- function(period_label) {
  x <- cells[
    cells$period==period_label,
    ,drop=FALSE
  ]
  observed_keys <- paste(
    x$group,x$type,sep="|"
  )
  idx <- match(ordered_keys,observed_keys)

  if (anyNA(idx)) {
    stop("Missing group/type cell")
  }

  x <- x[idx,,drop=FALSE]
  q <- matrix(x$q,nrow=2,byrow=TRUE)
  p <- matrix(x$unit_k,nrow=2,byrow=TRUE)
  Q <- sum(q)
  group_q <- rowSums(q)

  if (Q<=0 || any(group_q<=0)) {
    stop("Undefined segment share/type mix")
  }

  s <- group_q/Q
  m <- sweep(q,1,group_q,"/")

  list(Q=Q,s=s,m=m,p=p,q=q)
}

base <- make_state("2026-09")
current <- make_state("2026-10")

stopifnot(
  identical(as.numeric(base$Q),200),
  identical(as.numeric(current$Q),220),
  isTRUE(all.equal(
    as.numeric(base$s),c(.5,.5)
  )),
  isTRUE(all.equal(
    as.numeric(current$s),c(100/220,120/220)
  )),
  isTRUE(all.equal(
    unname(base$m),
    matrix(c(.8,.2,.6,.4),nrow=2,byrow=TRUE)
  )),
  isTRUE(all.equal(
    unname(current$m),
    matrix(c(.7,.3,.55,.45),nrow=2,byrow=TRUE)
  ))
)

print(base)
print(current)
```

**Chú ý:** `matrix(...,byrow=TRUE)` cần dùng cùng thứ tự khi tạo `q` và `p`. Nếu dùng một cách sắp xếp khác giữa hai kỳ, phép tính vẫn có thể ra số nhưng không còn ghép đúng loại booking.

### 10.3. Tính bridge trong R

```r
revenue <- function(Q,s,m,p) {
  as.numeric(
    Q*sum(s*rowSums(m*p))
  )
}

stages <- c(
  R0=revenue(
    base$Q,base$s,base$m,base$p
  ),
  after_volume=revenue(
    current$Q,base$s,base$m,base$p
  ),
  after_group_mix=revenue(
    current$Q,current$s,base$m,base$p
  ),
  after_type_mix=revenue(
    current$Q,current$s,current$m,base$p
  ),
  R1=revenue(
    current$Q,current$s,current$m,current$p
  )
)

effects <- c(
  volume=stages[2]-stages[1],
  customer_mix=stages[3]-stages[2],
  type_mix=stages[4]-stages[3],
  realized_unit_revenue=stages[5]-stages[4]
)
names(effects) <- c(
  "volume","customer_mix",
  "type_mix","realized_unit_revenue"
)

stopifnot(
  isTRUE(all.equal(
    unname(stages),
    c(29200,32120,32440,34720,36312)
  )),
  isTRUE(all.equal(
    unname(effects),c(2920,320,2280,1592)
  )),
  isTRUE(all.equal(
    unname(sum(effects)),
    unname(stages[5]-stages[1])
  ))
)

print(stages)
print(effects)
```

**Cần giữ cả stages và differences.** Một waterfall chính xác phải có đầy đủ các bước. Nếu chỉ báo bốn hiệu ứng mà không lưu stage snapshots, việc kiểm tra vì sao một effect thay đổi sẽ khó hơn.

### 10.4. Shapley theo tất cả 24 thứ tự

Ta có thể lấy **trung bình contribution của mỗi factor khi lần lượt đưa chúng từ giá trị kỳ gốc sang kỳ sau** qua mọi hoán vị.

```r
factor_names <- c("Q","s","m","p")

scenario <- function(changed) {
  revenue(
    if ("Q" %in% changed) current$Q else base$Q,
    if ("s" %in% changed) current$s else base$s,
    if ("m" %in% changed) current$m else base$m,
    if ("p" %in% changed) current$p else base$p
  )
}

permutations <- function(x) {
  if (length(x)==0L) {
    return(list(character(0)))
  }
  out <- list()
  for (i in seq_along(x)) {
    for (suffix in permutations(x[-i])) {
      out[[length(out)+1L]] <- c(x[i],suffix)
    }
  }
  out
}

all_orders <- permutations(factor_names)
stopifnot(length(all_orders)==24L)

shapley <- setNames(
  rep(0,length(factor_names)),
  factor_names
)

for (one_order in all_orders) {
  changed <- character(0)
  before <- scenario(changed)

  for (factor in one_order) {
    changed <- c(changed,factor)
    after <- scenario(changed)
    shapley[factor] <- shapley[factor] +
      (after-before)/length(all_orders)
    before <- after
  }
}

stopifnot(
  isTRUE(all.equal(
    unname(sum(shapley)),7112
  )),
  isTRUE(all.equal(
    unname(shapley),
    c(
      3109.7007575758,
      270.5492424242,
      2278.1098484848,
      1453.6401515152
    ),
    tolerance=1e-9
  ))
)

print(round(shapley,3))
```

**Shapley không “phát hiện nguyên nhân kinh doanh”**: nó đưa ra một quy tắc đối xứng để chia phần tương tác giữa bốn biến đã chọn. Đổi định nghĩa nhóm khách, loại booking hay revenue sẽ đổi kết quả Shapley.

### 10.5. Kiểm tra theo nhóm và loại trong R

```r
by_group <- aggregate(
  revenue_k~period+group,
  data=cells,FUN=sum
)
by_type <- aggregate(
  revenue_k~period+type,
  data=cells,FUN=sum
)

group_summary <- reshape(
  by_group,
  idvar="group",
  timevar="period",
  direction="wide"
)
group_summary$delta <- (
  group_summary[["revenue_k.2026-10"]] -
  group_summary[["revenue_k.2026-09"]]
)

type_summary <- reshape(
  by_type,
  idvar="type",
  timevar="period",
  direction="wide"
)
type_summary$delta <- (
  type_summary[["revenue_k.2026-10"]] -
  type_summary[["revenue_k.2026-09"]]
)

stopifnot(
  sum(group_summary$delta)==7112,
  sum(type_summary$delta)==7112,
  setequal(group_summary$delta,c(2150,4962)),
  setequal(type_summary$delta,c(142,6970))
)

print(group_summary)
print(type_summary)
```

**R có thể giữ thứ tự hàng do `aggregate()`/`reshape()` quyết định**, nên kiểm tra dùng `setequal` cho các tập values thay vì giả định Mới luôn nằm ở hàng 1. Nếu dùng bảng thật, nên match theo khóa `group`/`type` khi kiểm tra giá trị từng dòng.

### 10.6. Kiểm tra ngày trong tháng

```r
q0_per_day <- 200/30
q1_per_day <- 220/31
r0_per_day <- 29200/30
r1_per_day <- 36312/31

booking_daily_growth <- q1_per_day/q0_per_day-1
revenue_daily_growth <- r1_per_day/r0_per_day-1

stopifnot(
  isTRUE(all.equal(
    booking_daily_growth,
    400/6200
  )),
  abs(revenue_daily_growth-.2034467521)<1e-7
)

print(c(
  booking_growth_per_day=booking_daily_growth,
  revenue_growth_per_day=revenue_daily_growth
))
```

**Tỷ lệ daily growth và bridge tháng trả lời các câu hỏi khác nhau**. Không gán toàn bộ volume effect +2,920 triệu cho “mỗi ngày bán tốt hơn” khi tháng 10 có thêm một ngày.

## 11. Đưa kết quả thành nhận định kinh doanh có căn cứ

### 11.1. Ba kết luận mô tả được dữ liệu hỗ trợ

Từ bộ số liệu giả định và **cầu nối Q→s→m→p**:

**Kết luận 1 — Lượng đóng góp lớn nhất theo bridge này.**

- Tổng booking **200 → 220**, tăng 20 booking (**+10% tổng tháng**).
- Ở cấu trúc và đơn giá tháng 9, việc thay lượng đầu tiên tương ứng **+2,920 triệu VND**.
- Đây là **41,06% phần tăng doanh thu 7,112 triệu**, nhưng cần cân nhắc khác biệt **30/31 ngày**.

**Kết luận 2 — Cơ cấu có vai trò đáng kể.**

- Tỷ trọng booking Quay lại tăng **50% → khoảng 54,55%**, tạo **+0,320 triệu VND** khi thay nhóm ở bước thứ hai.
- Trong cả Mới và Quay lại, tỷ trọng Căn hộ tăng: **20%→30%** và **40%→45%**, tạo **+2,280 triệu VND** ở bước thứ ba.
- Hai yếu tố mix cộng **+2,600 triệu VND** theo đúng phương pháp bridge, **không phải doanh thu tăng riêng từ một chiến dịch gợi ý Căn hộ**.

**Kết luận 3 — Đơn giá thực thu trong ô cũng tăng.**

- Trong cả bốn ô, `p_1>p_0`.
- Ở lượng/mix tháng 10, thay đổi `p` tạo **+1,592 triệu VND**.
- Giá/booking tăng không nhất thiết do **tăng bảng giá**; còn discount, booking tenure, fee policy và mix listing bên trong từng ô.

### 11.2. Ví dụ một đoạn executive summary

> “Trên dữ liệu **giả định** của nền tảng thuê nhà, net platform revenue của các booking hợp lệ tăng từ **29,200 lên 36,312 triệu VND** trong tháng 10/2026, tức **+7,112 triệu (+24,36%)**. Tổng booking tăng **200 lên 220**, và đơn giá thực thu bình quân tăng từ **146 lên khoảng 165,055 nghìn VND/booking**. Theo cầu nối có thứ tự **lượng → nhóm khách → loại booking trong nhóm → đơn giá**, bốn thành phần lần lượt là **+2,920**, **+0,320**, **+2,280** và **+1,592 triệu VND**, đối soát đúng mức tăng +7,112 triệu. Tỷ trọng booking Quay lại và Căn hộ tăng, góp phần kéo doanh thu bình quân lên. Tuy vậy, tháng 10 có 31 ngày so với tháng 9 có 30 ngày; booking/ngày chỉ tăng khoảng **6,45%**. Cần đối soát chiết khấu, hoàn/hủy, fee policy và cơ cấu listing bên trong từng ô trước khi kết luận nguyên nhân thay đổi giá thực thu. Đây là phân rã mô tả, **không phải chứng minh tác động nhân quả** của chiến dịch hay chính sách tăng giá.”

**Đoạn báo cáo giữ các con số và đơn vị cụ thể, đồng thời nói rõ điều kiện diễn giải.** Tránh viết “price increase đã tạo ra 1,592 triệu” nếu không có dữ liệu giá chính sách và bằng chứng tác động.

### 11.3. Một cách diễn đạt sai, và vì sao sai

> “Khách quay lại tạo thêm 4,962 triệu nên hiệu ứng tăng tỷ trọng khách quay lại chắc chắn là 4,962 triệu.”

**Sai:** +4,962 triệu là tăng doanh thu **của mọi booking thuộc nhóm Quay lại**, chứa cả thay đổi lượng, loại booking và đơn giá. **Customer mix effect của bridge là +0,320 triệu**. Hai con số khác nhau vì **câu hỏi và phép phân rã khác nhau**, không vì một con số sai.

> “Đơn giá bình quân tăng 13,05%, do đó tăng giá bán đã tạo 13,05% doanh thu.”

**Sai:** bình quân `R/Q` chịu tác động của composition; sau khi tách hai lớp mix theo bridge, hiệu ứng `p` là **1,592 triệu**, không phải toàn bộ phần tăng `\bar p` khi giữ các định nghĩa khác.

> “Tháng 10 tăng 10% booking, nên năng suất mỗi ngày tăng 10%.”

**Sai:** tháng 10 có **31 ngày**, booking/ngày chỉ tăng **khoảng 6,45%**.

### 11.4. Điều gì cần phân tích sâu hơn để đưa ra hành động?

| Phát hiện mô tả | Giả thuyết tiếp theo | Kiểm tra cần làm trước khuyến nghị |
|---|---|---|
| Booking tăng | Người dùng có nhu cầu thực tăng hoặc hệ thống cải thiện conversion | Eligible traffic, conversion funnel, supply, ngày/tuần, mùa vụ, event tracking. |
| Tỷ trọng Quay lại tăng | Retention/CRM tốt hơn | Cohorts cố định, rebooking hazard, campaign exposure, holdout nếu muốn causal. |
| Tỷ trọng Căn hộ tăng | Nhu cầu căn hộ tăng, supply đổi, hoặc đề xuất tốt hơn | Listing availability, search intent, price range, market/region mix. |
| `p` tăng cả bốn ô | Fee policy, discount, thời hạn thuê hoặc cấu trúc order thay đổi | Contract terms, discount ledger, revenue policy, booking duration, refunds. |
| Revenue tăng nhưng margin chưa biết | Có thể chi phí khuyến mại/hỗ trợ cũng tăng | Contribution margin, biến phí, chargeback và tổng chi phí tăng thêm. |

**Khuyến nghị hợp lý thường là một kế hoạch kiểm định tiếp theo**, không phải quyết định tăng giá hoặc chi ngân sách chỉ vì bridge có cột dương.

### 11.5. Tại sao doanh thu không tự bằng sức khỏe kinh doanh?

Một doanh nghiệp có thể:

- Tăng revenue nhờ thêm booking **chi phí phục vụ cao**.
- Tăng revenue nhờ tăng fee nhưng conversion và retention giảm về sau.
- Dịch mix sang Căn hộ làm revenue/booking tăng nhưng refund/complaint cũng tăng.
- Tăng revenue vì một số khách quay lại đặt nhiều hơn, nhưng **số khách duy nhất giảm**.

Do đó ngoài `R` nên theo dõi:

- **Bookings/eligible users** và **unique valid booking customers**.
- Repeat booking, activation và customer cohort retention.
- Net revenue, contribution margin và net contribution theo cùng cửa sổ.
- Refund/cancel rates, complaints, supply availability.
- Concentration: top customers, markets, listing types.
- Customer-level distribution để nhận biết giá trị bị tập trung ở vài người dùng.

**Không suy “CLV tăng” từ việc booking thuộc nhóm Quay lại có average revenue cao hơn.** CLV là giá trị dự kiến qua nhiều kỳ sau chi phí, còn bảng đang là revenue của booking trong hai tháng.

## 12. Lập kế hoạch kiểm toán và kiểm tra giả thuyết

### 12.1. Phân tích mô tả khác kiểm định tác động

**Bridge mô tả** trả lời:

> “Trong hai kỳ đã quan sát, chênh doanh thu có thể phân bổ số học vào bốn yếu tố như thế nào?”

**Thí nghiệm nhân quả** trả lời một câu hỏi khác:

> “Nếu thay chính sách phí hoặc hiển thị listing, doanh thu trên nhóm đủ điều kiện sẽ khác so với không thay đổi bao nhiêu?”

Để đo tác động của thay đổi phí, cần xem:

- **Tăng giá ảnh hưởng cả `p` lẫn `q`** như thế nào.
- Tác động lên lựa chọn loại booking, nhóm khách, mức hoàn/hủy.
- Spillover giữa người thuê, chủ nhà và inventory.
- Margin và guardrails, không chỉ revenue.
- Thiết kế A/B, holdout hoặc phương pháp nhân quả thích hợp; không chỉ lấy `E_p` từ bridge làm lift.

**Không có randomization/nhận diện nhân quả trong toy**; mọi số ở đây là kế toán mô tả và phép nhạy giả định.

### 12.2. Thống kê bất định có cần ở đây không?

Nếu **hai bảng là ledger hoàn chỉnh của toàn bộ đơn trong scope**, `R_0`, `R_1` và các hiệu ứng bridge là **giá trị tính chính xác theo dữ liệu và chính sách đã chọn**, không phải trung bình mẫu cần p-value để xem có thật tăng hay không.

Tuy vậy vẫn có bất định:

- **Data uncertainty:** đơn hoàn tiền đến trễ, mapping sai, missing fee, duplicate records.
- **Definition uncertainty:** khác nhau khi dùng revenue booking-date hay recognized-date, product taxonomy và pricing policy.
- **Model allocation uncertainty:** thứ tự bridge hoặc Shapley.
- **Forecast uncertainty:** liệu cấu trúc có lặp lại tháng tiếp theo?
- **Causal uncertainty:** liệu quyết định kinh doanh có làm doanh thu đổi như mục tiêu?

Nếu phân tích **mẫu ngẫu nhiên** thay vì census, ước lượng extrapolation có thể cần CI/SE tương ứng thiết kế mẫu. Nếu phân tích **dự báo**, có thể dùng prediction intervals/backtesting theo thời gian. **Không tự tạo p-value cho một sự thật kế toán chỉ vì quy trình phân tích có chữ “statistics”.**

### 12.3. Một sơ đồ workflow từ data contract đến khuyến nghị

```mermaid
flowchart TD
    A["Câu hỏi: tháng 10 tăng revenue vì đâu?"] --> B["Khóa net platform revenue, booking grain, kỳ, timezone"]
    B --> C["Ledger booking valid as-of + lifecycle + type at booking"]
    C --> D["QA: duplicate, refunds, currency, missing, date boundaries"]
    D --> E["Bảng 8 ô period x group x type: q, revenue, p=R/q"]
    E --> F["Tổng R0=29.200k, R1=36.312k; Q0=200, Q1=220"]
    F --> G["Bridge thứ tự Q → group share → type mix → realized unit revenue"]
    G --> H["Kiểm tra +2.920 +320 +2.280 +1.592 =+7.112k"]
    H --> I["Đối chiếu Shapley/đổi method version và daily normalization"]
    I --> J["Giải thích theo group/type, guardrails và giả thuyết nghiệp vụ"]
    J --> K["Nếu muốn causal decision: thiết kế holdout/thử nghiệm riêng"]
```

### 12.4. Kiểm toán nguồn trước khi phê duyệt dashboard

| Kiểm tra | Kỳ vọng trong toy | Rủi ro nếu bỏ qua |
|---|---|---|
| **Số kỳ** | Đúng 2 kỳ `2026-09` và `2026-10` | So sai cửa sổ. |
| **Số ô** | Đúng 4 ô/kỳ | Thiếu nhóm hoặc loại booking, đổi denominator. |
| **Booking uniqueness** | Booking ID không lặp trong ledger snapshot | Nhân lượng và revenue. |
| **Revenue identity** | `R_{tgk}=q_{tgk}p_{tgk}` | Sai đơn vị hoặc cách bình quân. |
| **Tổng theo nhóm** | 13.000/16.200 và 15.150/21.162 | JOIN segment bị nhân hoặc thiếu. |
| **Tổng theo loại** | 14.600/14.600 và 14.742/21.570 | Mapping product thay giữa kỳ. |
| **Segment shares** | Mỗi kỳ tổng bằng 1 | Mẫu số không đồng nhất. |
| **Within-segment shares** | Mỗi nhóm mỗi kỳ tổng loại bằng 1 | Không phân tầng đúng. |
| **Total booking** | **200 → 220** | Lẫn booking với customers/events. |
| **Total revenue** | **29.200 → 36.312 nghìn VND** | Lẫn GMV, margin, revenue hoặc currency. |
| **Bridge residual** | **0** | Sai toán học, rounding, missing data. |
| **Maturity/snapshot** | Cùng chính sách as-of ở hai kỳ | Revenue kỳ trước bị restate không đối soát. |
| **Calendar** | Tháng 9: 30 ngày; tháng 10: 31 ngày | Quy nhầm biến động calendar vào hành vi. |

### 12.5. Versioning để so sánh nhiều kỳ

Một bảng kết quả production nên lưu:

- `metric_name`: `net_platform_revenue_of_valid_bookings`.
- `metric_version`: định nghĩa refund, fee, currency và công nhận revenue.
- `order_scope`: tenant/market/product eligibility.
- `base_period` và `current_period`.
- `ledger_snapshot_at`, `refund_maturity_cutoff`.
- `customer_lifecycle_version` và `product_taxonomy_version`.
- `decomposition_method`: ordered bridge hay Shapley.
- `factor_order`: `Q>s>m>p` nếu ordered bridge.
- `model_input_cell_count`, `new_or_missing_cells`, `coverage`.
- `reconciliation_residual_vnd`.
- `report_refresh_at` và người chịu trách nhiệm phê duyệt.

**Tỷ trọng Phòng/Căn hộ có thể đổi chỉ vì taxonomy được sửa**, không có hành vi người dùng nào thay đổi. Nếu hai kỳ dùng taxonomy khác nhau, **không chạy decomposition rồi gọi đó là doanh thu đổi vì khách đổi sở thích**.

### 12.6. Kịch bản: số booking đổi, không chỉ đơn giá

Giả sử trong tháng 10, ô **Quay lại–Căn hộ** có **50 booking** thay vì 54 (giữ unit revenue 255 nghìn), mọi ô khác giữ nguyên.

Số liệu mới:

\[
Q_1'=220-4=\boxed{216}.
\]

\[
R_1'=36.312-4(255)
=\boxed{35.292\text{ nghìn VND}}.
\]

\[
\Delta R'=35.292-29.200
=\boxed{6.092\text{ nghìn VND}}.
\]

**Không được chỉ lấy hiệu ứng lượng gốc `2.920-1.020` và giữ nguyên ba thành phần khác.** Khi số booking giảm trong một ô:

- `Q_1` đổi.
- Tỷ trọng nhóm Quay lại trong toàn bộ booking đổi.
- Tỷ trọng Căn hộ trong nhóm Quay lại đổi.
- Giá thực thu vẫn giữ nguyên, nhưng price effect trong bridge cuối cùng cũng có thể đổi vì trọng số `q_1` đổi.

Phải **tính lại cả bốn stages từ bảng mới**. Đây là điều khác với scenario ở mục 9.9 chỉ đổi đơn giá và giữ mọi quantity/share.

### 12.7. Kịch bản: dịch chuyển loại booking nhưng không đổi lượng

Giả sử tháng 10 trong nhóm Mới có **5 booking chuyển từ Phòng sang Căn hộ**, tức:

- `q_{1,\mathrm{Mới,Phòng}}:70\to65`.
- `q_{1,\mathrm{Mới,Căn\ hộ}}:30\to35`.
- Tổng booking tháng 10 và tổng booking nhóm Mới vẫn là **220 và 100**.
- Mức doanh thu/booking trong từng ô giữ đúng giá tháng 10: **105 và 260 nghìn VND**.

Thay đổi revenue tháng 10:

\[
5(260-105)=\boxed{+775\text{ nghìn VND}}.
\]

\[
R_1''=36.312+775
=\boxed{37.087\text{ nghìn VND}}.
\]

Trong bridge lượng → nhóm → loại → giá:

- `E_Q` **vẫn +2.920** vì tổng `Q_1` không đổi.
- `E_s` **vẫn +320** vì số booking của mỗi nhóm không đổi.
- `E_m` tăng **750 nghìn** vì ở giá tháng 9, Căn hộ 250 so với Phòng 100: `5(250-100)=750`.
- `E_p` tăng **25 nghìn** vì cùng 5 booking chuyển ô có chênh mức tăng đơn giá 10 so với 5: `5[(260-250)-(105-100)]=25`.

Bridge mới:

\[
2.920+320+3.030+1.617
=\boxed{7.887\text{ nghìn VND}}
=37.087-29.200.
\]

**Đây là ví dụ về tương tác giữa mix và đơn giá**: 775 nghìn tăng thực tế của thao tác chuyển loại được bridge theo thứ tự phân thành **750 nghìn mix + 25 nghìn unit-revenue effect**. Không có mâu thuẫn — đó là phương pháp phân bổ đã chốt.

## 13. Những sai lầm thường gặp

| Sai lầm | Vì sao sai? | Cách làm đúng |
|---|---|---|
| Gọi **GMV** là **doanh thu thuần nền tảng** | Tiền thuê nhà có thể chảy cho chủ nhà; phí nền tảng chỉ là một phần | Khóa metric và ledger chính xác trước khi cộng. |
| Gọi revenue là contribution margin/lợi nhuận | Chưa trừ phí dịch vụ, refund, biến phí và chi phí cố định tùy định nghĩa | Báo riêng revenue, margin, profit. |
| `COUNT(*)` trên raw event bằng số booking | Một booking có nhiều events/retry | Dùng canonical booking grain và kiểm tra uniqueness. |
| JOIN nhiều nguồn một–nhiều rồi `SUM(revenue)` | Fan-out nhân giá trị đơn | Dedup/aggregate về một booking trước JOIN. |
| Lấy `AVG(p)` của bốn ô để tính average booking revenue | Mỗi ô có số booking khác nhau | Dùng `SUM(q*p)/SUM(q)`. |
| Dùng `R_1-R_0` mà bỏ trạng thái cancel/refund | Kỳ gốc và kỳ sau không cùng policy | Dùng snapshot và maturation nhất quán. |
| Tính đơn giá `p=R/q` với `q=0` bằng 0 | `p` không xác định khi mẫu số bằng 0 | Có chính sách new/retired cell và reference có công bố. |
| Coi `NULL` là 0 VND thật | Missing data không phải zero booking/revenue | Phân biệt missing, actual zero và loại khỏi scope có ghi nhận. |
| Lấy trung bình khách/quay lại từ dữ liệu chỉ trong tháng | Khách cũ có thể không có lịch sử trong cửa sổ | Tính lifecycle toàn lịch sử tại thời điểm booking. |
| Coi số booking nhóm Quay lại bằng số **unique returning customers** | Một user có thể đặt nhiều lần | Khóa riêng booking count và unique-user count. |
| Nhãn Mới/Quay lại được cập nhật theo trạng thái **hiện tại** | Có thể viết lại lịch sử không đúng thời điểm booking | As-of lifecycle features và immutable history. |
| Tổng booking tăng 10% nghĩa booking/ngày tăng 10% | Hai tháng dài 30 và 31 ngày | Tính riêng booking/ngày **+6,45%**. |
| Doanh thu tăng +24,36% nghĩa demand tăng +24,36% | Revenue chịu lượng, mix, unit revenue và calendar | Đọc cả bốn hiệu ứng và guardrails. |
| Giá bình quân `R/Q` tăng +13,05% nghĩa price effect +13,05% | Product/customer mix cũng đổi | Tách `s,m,p`. |
| Chỉ phân tích overall product share rồi cộng thêm **customer+within mix** | Mix bị đếm lặp giữa hai định nghĩa | Dùng tầng `s_g` và `m_{k|g}` đã định nghĩa. |
| Gọi biến động doanh thu nhóm Quay lại `+4.962` là **customer-mix effect** | Tổng nhóm gồm lượng, loại và unit revenue | Customer-mix bridge là **+320** nghìn VND. |
| Gọi biến động Căn hộ `+6.970` là **product-mix effect** | Có cả quantity, group và price | Product type within-group mix bridge là **+2.280** nghìn VND. |
| Nhân đơn giá tháng 10 với số lượng tháng 9 rồi coi là price effect “duy nhất” | Price-first khác price-last | Công bố thứ tự; price-last **1.592**, price-first **1.320**. |
| Không báo residual | Có thể lệch do missing, rounding, join hoặc công thức | Kiểm tra `Σeffects=R_1-R_0`, residual xấp xỉ 0. |
| Coi residual lớn là “các yếu tố khác” | Có thể che lỗi nguồn và method | QA source/policy/units trước khi thêm hạng other. |
| Làm tròn `s,m,p` trước khi nhân | Tổng revenue bridge có thể lệch | Tính full precision, chỉ làm tròn khi hiển thị. |
| Trộn `100 nghìn` và `100 VND` | Sai hàng nghìn lần | Ghi unit ở cả input và output. |
| Cộng nguyên doanh thu USD và VND | Không có ý nghĩa tiền tệ | Dùng chính sách FX/currency nhất quán. |
| Tính mô hình có một product mới nhưng đặt price kỳ gốc=0 | Không có mức giá quan sát được | Tách entry/exit hoặc reference scenario. |
| Dùng loại listing hiện tại cho lịch sử cả hai kỳ | Taxonomy revision gây giả tạo product mix | Version taxonomy và type-at-booking. |
| Coi revenue/unit effect là causal effect của tăng bảng giá | `p` là realized revenue, có discount và submix | Phân tích fee/discount và thực nghiệm nếu muốn causal. |
| Kết luận revenue tăng là CLV tăng | Không có chi phí, retention và horizon đủ dài | Theo dõi cohort/margin/iCLV riêng. |
| So bridge 2 kỳ khác phân khúc mà không ghi method version | Definition drift khiến số liệu không so sánh được | Khóa customer group policy, type taxonomy, order grain. |
| Dùng 24 permutations Shapley như bằng chứng nhân quả | Shapley chỉ phân bổ interaction theo quy ước | Ghi rõ là accounting decomposition. |
| Dùng Shapley và ordered bridge rồi cộng cả hai | Hai cách chia **cùng một ΔR** | Chọn một làm chính; cách còn lại là sensitivity. |
| Báo tăng trưởng bằng % khi `R_0=0` | Mẫu số 0 → tốc độ tăng trưởng không xác định | Báo thay đổi tuyệt đối, nêu base=0. |
| So 7,112 triệu với 7,112 nghìn không đúng định dạng | Lẫn dấu thập phân và phân nhóm hàng nghìn | Ghi số rõ: **7.112.000 VND = 7.112 nghìn = 7,112 triệu**. |
| Chạy phân rã trên 8 ô giả định rồi nói đã xác minh dữ liệu thực | Toy không phải thực nghiệm/ledger nội bộ | Phân biệt minh họa với sản xuất, chạy QA theo nguồn thật. |

## 14. Bài tập tự luyện

**Bài 1–12, 18–20** dùng đúng **bộ số liệu tám ô ở mục 2**, trừ những kịch bản được đề ghi thay đổi riêng. **Bài 13–15** là các phép thay giả định độc lập, **không cộng dồn các thay đổi**, còn **Bài 16–17** là tình huống quy trình và dữ liệu nguồn độc lập với toy. Người học nên tự tính trước khi mở phần đáp án.

### Bài 1 — Tổng doanh thu hai kỳ

Từ bảng q và p, tính tổng doanh thu tháng 9 và tháng 10 (nghìn VND) cùng chênh lệch tuyệt đối (VND). Tính tốc độ tăng trưởng so với tháng 9.

### Bài 2 — Lượng booking và doanh thu bình quân

Tính `Q_0,Q_1`, mức tăng booking theo %, `R_0/Q_0` và `R_1/Q_1`. Vì sao thay đổi `R/Q` không tự bằng hiệu ứng đơn giá trong cầu nối?

### Bài 3 — Cơ cấu nhóm khách

Tính tỷ trọng booking Mới và Quay lại ở mỗi kỳ. Tỷ trọng Quay lại đổi bao nhiêu điểm phần trăm? Con số đó có phải thay đổi tỷ trọng **người dùng duy nhất** không?

### Bài 4 — Cơ cấu loại booking **trong nhóm**

Tính tỷ trọng Phòng/Căn hộ trong mỗi nhóm ở hai kỳ. Tại sao không được lấy tỷ trọng Căn hộ của toàn kỳ thay thế cho `m_{\mathrm{Căn\ hộ|Mới}}` hoặc `m_{\mathrm{Căn\ hộ|Quay\ lại}}`?

### Bài 5 — Bước hiệu ứng lượng

Với giá và cơ cấu tháng 9, nếu `Q` từ 200 thành 220, doanh thu counterfactual ở stage 1 là bao nhiêu? Tính `E_Q`.

### Bài 6 — Bước hiệu ứng nhóm khách

Giữ 220 booking, loại booking và đơn giá gốc. Tính average revenue/booking của nhóm Mới và Quay lại ở gốc, rồi tính stage 2 và `E_s`.

### Bài 7 — Bước hiệu ứng loại booking

Giữ tổng lượng 220, customer shares tháng 10 và giá tháng 9. Dùng tỷ trọng loại booking tháng 10 trong từng nhóm để tính stage 3 và `E_m`.

### Bài 8 — Bước hiệu ứng đơn giá

Giữ nguyên số booking từng ô tháng 10, thay đơn giá thực thu tháng 9 bằng tháng 10. Tính hiệu ứng giá theo từng ô và tổng `E_p`.

### Bài 9 — Đối soát waterfall

Lập bảng đủ năm trạng thái doanh thu và bốn hiệu ứng; chứng minh tổng effects bằng `R_1-R_0`. Nếu residual khác 0, bạn sẽ kiểm tra những gì trước?

### Bài 10 — Price-first vs price-last

Tính price effect nếu dùng số booking **tháng 9** làm trọng số. So với price effect dùng số booking **tháng 10**. Chênh lệch là bao nhiêu? Vì sao cả hai đều có thể hợp lệ theo những bridge khác nhau?

### Bài 11 — Tăng doanh thu theo nhóm và loại

Tính thay đổi revenue riêng nhóm Mới, Quay lại, Phòng và Căn hộ. Vì sao **không cộng các chênh lệch phân nhóm với bốn effects trong bridge**?

### Bài 12 — Chuẩn hóa ngày

Tháng 9 có 30 ngày và tháng 10 có 31 ngày. Tính booking/ngày và doanh thu/ngày hai kỳ, tốc độ tăng hai KPI theo ngày. Vì sao số này khác +10% booking và +24,36% revenue tổng kỳ?

### Bài 13 — Giảm đơn giá thực thu (kịch bản riêng)

Giả sử đơn giá tháng 10 **Quay lại–Căn hộ** giảm **255→245 nghìn VND**, giữ mọi lượng và cơ cấu. Tính doanh thu mới, `\Delta R` mới và bốn effects theo cầu nối đã chốt.

### Bài 14 — Bớt 4 booking (kịch bản riêng)

Giả sử số booking tháng 10 ở **Quay lại–Căn hộ** là **50** thay vì 54, giữ `p_1=255` và ba ô khác. Tính tổng Q/R tháng 10 mới, và tính lại **cả bốn bước của bridge Q→s→m→p**. Vì sao không chỉ trừ 1.020 nghìn khỏi volume effect cũ?

### Bài 15 — Chuyển 5 booking sang Căn hộ (kịch bản riêng)

Giữ tổng booking tháng 10, nhưng đổi trong nhóm Mới **Phòng 70→65**, **Căn hộ 30→35**, và giữ nguyên đơn giá từng loại. Tính doanh thu tháng 10 mới và bốn effects. Hiệu ứng mix thay bao nhiêu? Hiệu ứng giá thay bao nhiêu?

### Bài 16 — Không có đơn ở kỳ gốc (tình huống độc lập)

Một loại sản phẩm mới không có booking kỳ gốc (`q_0=0`) nhưng có 20 booking kỳ sau. Có thể tính `p_0=R_0/q_0` bằng 0 hay không? Đề xuất hai phương án có thể công bố để xử lý loại mới.

### Bài 17 — Sai do fan-out (tình huống độc lập)

Một booking có doanh thu 100.000 VND và xuất hiện trong bảng 2 payment attempts, 3 support events. JOIN trực tiếp cả hai bảng thô với booking có thể tạo mấy dòng và khiến `SUM(revenue)` thành bao nhiêu? Viết cách tránh.

### Bài 18 — Shapley vs cầu nối theo thứ tự

Trong toy, Shapley quantity contribution khoảng **3.109,701 nghìn VND**, còn cầu nối theo thứ tự là **2.920 nghìn**. Điều đó có mâu thuẫn không? Tại sao không cộng hai số như hai nguồn tăng trưởng riêng?

### Bài 19 — Khách mới, khách quay lại và khả năng suy diễn

Giải thích vì sao **Quay lại có +4.962 nghìn VND doanh thu** nhưng hiệu ứng **customer mix chỉ +320 nghìn**. Những dữ liệu nào cần thêm nếu muốn nói CRM/retention *gây ra* mức tăng doanh thu?

### Bài 20 — Viết đoạn báo cáo 7–9 câu

Viết một executive summary có **định nghĩa metric**, tháng so sánh, `R_0/R_1`, `Q_0/Q_1`, bốn hiệu ứng, tổng residual, lưu ý tháng 31/30 ngày, ít nhất một kiểm tra dữ liệu và một bước điều tra nguyên nhân. Không tự gọi doanh thu tăng là lợi nhuận tăng hay tác động causal của chiến dịch.

## 15. Đáp án và tự đối chiếu

<details>
<summary>Mở đáp án sau khi tự làm</summary>

**Bài 1.** Tháng 9: `80(100)+20(250)+60(110)+40(240)=29.200` **nghìn VND** = **29.200.000 VND**. Tháng 10: `70(105)+30(260)+66(112)+54(255)=36.312` nghìn = **36.312.000 VND**. Chênh lệch **+7.112.000 VND**. Tăng trưởng `7.112/29.200≈24,36\%`.

**Bài 2.** `Q_0=200`, `Q_1=220`, tăng `(220-200)/200=10\%`. Bình quân `R_0/Q_0=146` nghìn VND/booking, `R_1/Q_1≈165,055` nghìn. Bình quân tăng khoảng **19,055 nghìn VND**, **13,05% tương đối**, nhưng chứa cả tác động của chuyển **nhóm khách/loại booking** nên không phải pure price effect.

**Bài 3.** Tháng 9 Mới 100/200=**50%**, Quay lại 100/200=**50%**. Tháng 10 Mới 100/220≈**45,45%**, Quay lại 120/220≈**54,55%**. Tỷ trọng Quay lại tăng khoảng **+4,55 điểm phần trăm**. Đó là share **booking**, không phải share unique customers: một người có thể đặt nhiều lần và có thể từ booking đầu tiên thuộc Mới chuyển sang Quay lại.

**Bài 4.** Mới: Phòng/Căn hộ tháng 9 **80%/20%**, tháng 10 **70%/30%**. Quay lại: tháng 9 **60%/40%**, tháng 10 **55%/45%**. Overall apartment share tháng 9 `60/200=30\%`, tháng 10 `84/220≈38,18\%`. Nó **khác** với share Căn hộ *có điều kiện trong một nhóm* vì mẫu số là toàn bộ booking, không phải booking của riêng nhóm.

**Bài 5.** Bình quân gốc `R_0/Q_0=29.200/200=146` nghìn VND. Stage 1: `Q_1×146=220×146=32.120` nghìn. `E_Q=32.120-29.200=\boxed{2.920}` nghìn VND.

**Bài 6.** Bình quân gốc nhóm Mới `(80×100+20×250)/100=130`, Quay lại `(60×110+40×240)/100=162` nghìn VND. Stage 2 tại tổng lượng 220, mix nhóm tháng 10: `100×130+120×162=32.440` nghìn. `E_s=32.440-32.120=\boxed{320}` nghìn.

**Bài 7.** Trong Mới, tỷ trọng loại tháng 10 trên giá tháng 9 tạo bình quân `0,7×100+0,3×250=145`. Trong Quay lại: `0,55×110+0,45×240=168,5`. Stage 3 `100×145+120×168,5=34.720` nghìn. `E_m=34.720-32.440=\boxed{2.280}` nghìn.

**Bài 8.** Theo thứ tự ô:

- Mới–Phòng: `70×(105−100)=350` nghìn.
- Mới–Căn hộ: `30×(260−250)=300` nghìn.
- Quay lại–Phòng: `66×(112−110)=132` nghìn.
- Quay lại–Căn hộ: `54×(255−240)=810` nghìn.

Tổng `E_p=350+300+132+810=\boxed{1.592}` nghìn VND.

**Bài 9.** Các stages: **29.200 → 32.120 → 32.440 → 34.720 → 36.312** nghìn. Differences: **+2.920, +320, +2.280, +1.592**, tổng **7.112**. Residual `(2.920+320+2.280+1.592)-(36.312-29.200)=0`. Nếu lệch, kiểm tra **đúng grain, ngày, đơn vị tiền, mapping nhóm/loại, revenue policy, missing cells, rounding và việc dùng cùng thứ tự bridge**.

**Bài 10.** Price-first theo `q_0`: `80(5)+20(10)+60(2)+40(15)=400+200+120+600=\boxed{1.320}` nghìn. Price-last theo `q_1`: **1.592 nghìn**. Chênh **272 nghìn VND**, do cách gán tương tác `(q_1-q_0)(p_1-p_0)` vào các yếu tố. Cả hai là một phần của những **phân rã có thứ tự khác nhau**, và đều có thể đối soát tổng `\Delta R` nếu các thành phần khác được tính nhất quán.

**Bài 11.** Nhóm Mới: `15.150−13.000=\boxed{+2.150}` nghìn. Quay lại: `21.162−16.200=\boxed{+4.962}` nghìn. Phòng: `14.742−14.600=\boxed{+142}` nghìn. Căn hộ: `21.570−14.600=\boxed{+6.970}` nghìn. Mỗi cặp nhóm và cặp sản phẩm **đều cộng riêng bằng +7.112**, nhưng là những phép cắt chéo cùng một tập revenue; cộng thêm vào effects sẽ **double count**.

**Bài 12.** Booking/ngày tháng 9 `200/30≈6,667`, tháng 10 `220/31≈7,097`; tăng **≈6,45%**. Doanh thu/ngày (nghìn VND) `29.200/30≈973,333` và `36.312/31≈1.171,355`; tăng **≈20,34%**. Tốc độ tổng tháng cao hơn vì tháng 10 có **thêm 1 ngày**; ngoài ra còn có calendar/seasonal composition mà daily average đơn giản không tự điều chỉnh.

**Bài 13.** Ô Quay lại–Căn hộ có 54 booking, giảm `10` nghìn VND/booking làm revenue tháng 10 giảm `54×10=540` nghìn. `R_1'=36.312−540=\boxed{35.772}` nghìn. `\Delta R'=35.772−29.200=\boxed{6.572}` nghìn. Vì số booking/mix giữ nguyên, effects **lượng +2.920, nhóm +320, loại +2.280**, và **đơn giá `1.592−540=+1.052`**. Tổng `2.920+320+2.280+1.052=6.572`.

**Bài 14.** Nếu Quay lại–Căn hộ còn **50** booking, `Q_1'=216`, `R_1'=36.312−4×255=\boxed{35.292}` nghìn, `\Delta R'=6.092` nghìn. Tính lại theo thứ tự:

1. `R_Q'=216×146=\boxed{31.536}`, nên **volume effect +2.336**.
2. Mix nhóm tháng 10 mới Mới **100**, Quay lại **116**. Stage `R_{QS}'=100×130+116×162=\boxed{31.792}`, nên **customer-mix +256**.
3. Loại trong nhóm ở giá gốc: Mới `70×100+30×250=14.500`; Quay lại `66×110+50×240=19.260`. Stage `R_{QSM}'=\boxed{33.760}`, nên **type-mix +1.968**.
4. Stage cuối `35.292`, nên **unit-revenue +1.532**.

Đối soát `2.336+256+1.968+1.532=\boxed{6.092}`. Không trừ một giá trị vào volume effect cũ rồi giữ các mix effects vì thay `q_{1,gk}` làm đổi cả tổng lượng, share nhóm và share loại.

**Bài 15.** Chuyển 5 booking Mới từ Phòng sang Căn hộ, tăng revenue ở giá tháng 10 `5(260−105)=775` nghìn. `R_1''=\boxed{37.087}` nghìn, `\Delta R''=7.887` nghìn. Volume **+2.920**, customer mix **+320**, type mix **+3.030** (tăng 750 từ 2.280) và unit revenue **+1.617** (tăng 25 từ 1.592). Tổng `2.920+320+3.030+1.617=7.887`. 750/25 là cách bridge đã phân bổ **tương tác mix × đơn giá**, không phải hai chính sách tạo riêng 750 và 25.

**Bài 16.** Không được đặt `p_0=0` chỉ vì `q_0=0`: `0/0` không xác định. Có thể **(i)** thêm bucket “new product/entry” và tách contribution riêng hoặc **(ii)** dùng một reference unit revenue có căn cứ/công bố, chạy độ nhạy nhiều reference. Ngoài ra có thể gộp nhóm có common support nếu hợp lý. Phải phân biệt **0 booking thực** với **thiếu tracking**.

**Bài 17.** JOIN `1×2×3=6` rows. Nếu mỗi dòng lặp lại net revenue 100.000, `SUM` có thể thành **600.000 VND** thay vì **100.000 VND**. Cách tránh: đảm bảo một hàng/booking hoặc aggregate payment/support về một hàng/booking trước khi JOIN; kiểm tra `COUNT(DISTINCT canonical_booking_id)` và total revenue trước/sau.

**Bài 18.** Không mâu thuẫn. Ordered bridge gán interaction theo thứ tự **Q→s→m→p** và cho lượng **+2.920 nghìn**. Shapley lấy bình quân 24 thứ tự và cho lượng khoảng **+3.109,701 nghìn**, chênh khoảng **+189,701 nghìn** được bù ở các yếu tố khác. Cả hai tổng **+7.112 nghìn**, nên không thể cộng chúng như hai hiệu ứng tăng trưởng bổ sung.

**Bài 19.** **+4.962 nghìn** là mức tăng revenue **của tất cả booking trong nhóm Quay lại**, gồm tăng quantity, đổi type mix và unit revenue. **+320 nghìn** là hiệu ứng **chỉ đổi customer share** trong bridge tại tổng lượng kỳ sau và loại/giá kỳ gốc. Nếu muốn kết luận CRM/retention tạo tăng trưởng, cần assignment hoặc holdout đáng tin, cohorts baseline, dữ liệu exposures/treatment timing, cùng outcome và chi phí/guardrails, xử lý seasonality và interference.

**Bài 20.** Ví dụ: “Chúng tôi phân tích **net platform revenue theo booking hợp lệ** phát sinh trong hai kỳ, theo cùng chính sách đối soát ledger và đơn vị VND. Trong dữ liệu giả định, revenue tăng từ **29,200 triệu** tháng 9 lên **36,312 triệu** tháng 10, tức tăng **7,112 triệu (+24,36%)**. Số booking tăng **200→220**, tương đương +10% tổng tháng. Theo cầu nối có thứ tự **lượng, nhóm khách, loại booking trong nhóm, đơn giá thuần**, mức đóng góp lần lượt **+2,920, +0,320, +2,280 và +1,592 triệu VND**, tổng đúng +7,112 và residual=0. Tỷ trọng Quay lại và Căn hộ tăng, còn đơn giá thực thu trong bốn ô cũng tăng. Tuy vậy, tháng 10 có 31 ngày, tháng 9 có 30 ngày, nên booking/ngày chỉ tăng khoảng **6,45%**. Trước khi lý giải đơn giá, cần kiểm tra hoàn/hủy, discount, loại listing, lifecycle mapping và time/ledger maturity. Kết quả hiện tại là **phân rã số học**, không chứng minh chính sách giá hoặc CRM gây ra thay đổi; cần thí nghiệm/đối chứng phù hợp nếu muốn ra quyết định nhân quả.”

</details>

## Checklist trước khi công bố revenue bridge

- [ ] Đã xác định **câu hỏi quyết định** và kỳ cơ sở/kỳ so sánh.
- [ ] Đã chọn **net platform revenue**, GMV, recognized revenue hay contribution margin một cách nhất quán.
- [ ] Đã nêu **booking-date vs recognition-date accounting**, timezone và chu kỳ chốt ledger.
- [ ] Mỗi `canonical_booking_id` được tính đúng **một lần** tại cùng một as-of snapshot.
- [ ] Đã kiểm tra cancellation/refund/chargeback, status và các điều chỉnh net revenue.
- [ ] Đã phân biệt **booking count** với **unique customer count**.
- [ ] Đã xác minh lịch sử khách Mới/Quay lại theo thời điểm booking và toàn lịch sử hợp lệ.
- [ ] Đã khóa loại Phòng/Căn hộ **tại thời điểm booking** và taxonomy version.
- [ ] Đã kiểm tra duplicate records, fan-out JOIN và các ô missing.
- [ ] Đã chuẩn hóa VND/currency, đơn vị **nghìn VND** trong code và báo cáo.
- [ ] Tổng `R_t=\sum_{g,k}q_{tgk}p_{tgk}` đối soát với ledger cho cả hai kỳ.
- [ ] Tổng `Q_t=\sum q_{tgk}` và share nhóm `\sum_gs_g=1` chính xác.
- [ ] Trong mỗi nhóm/kỳ, `\sum_km_{k|g}=1` và mẫu số `Q_{tg}>0`.
- [ ] Có chiến lược xử lý **ô kỳ gốc `q_0=0`**, không tự gán price=0.
- [ ] Đã tính `R_0,R_1,\Delta R,g_R` và weighted unit revenue đúng trọng số booking.
- [ ] Đã công bố **thứ tự bridge Q→s→m→p** hoặc một phương pháp khác được version rõ.
- [ ] Các stage 29.200→32.120→32.440→34.720→36.312 có thể tái lập.
- [ ] Các effects +2.920/+320/+2.280/+1.592 cộng đúng +7.112 (nghìn VND).
- [ ] **Reconciliation residual** xấp xỉ 0 ở full precision; không giấu phần chênh.
- [ ] Nếu dùng Shapley, đã ghi rõ factors và 24 permutations; không cộng Shapley với bridge.
- [ ] Không nhầm **tăng revenue theo nhóm** với **customer-mix effect**.
- [ ] Không nhầm **tăng revenue Căn hộ** với **within-segment type-mix effect**.
- [ ] Có kiểm tra khác nhau về **số ngày, seasonality, eligible traffic và supply**.
- [ ] Đã kiểm tra realized price gồm fee/discount/booking duration, không mặc định bằng list price.
- [ ] Báo cáo có cả **kết quả mô tả** và **những giả thuyết chưa được xác minh**.
- [ ] Khi cần quyết định tăng giá/CRM, có thiết kế đo **incremental net value** và guardrails phù hợp.
- [ ] Đã lưu metric version, segment/product taxonomy version, snapshot và thời điểm cập nhật.
- [ ] Không trình bày số liệu giả định như doanh thu thật hoặc công bố đã thực hiện Content QA chuyên môn.

## Ghi nhớ

**Phân rã biến động doanh thu giúp trả lời “phần tăng/giảm đến từ lượng, cơ cấu và đơn giá ở mức độ nào theo một phương pháp đã công bố”, chứ không tự xác định nguyên nhân nhân quả.** Trong bộ dữ liệu giả định gồm hai kỳ, hai nhóm khách (**Mới/Quay lại**) và hai loại đơn (**Phòng/Căn hộ**), tổng booking tăng **200→220**, net platform revenue tăng **29.200→36.312 nghìn VND**, tức **+7.112.000 VND (+24,36%)**. Với cầu nối có thứ tự **tổng booking → cơ cấu nhóm khách → loại booking trong nhóm → đơn giá doanh thu thực thu**, bốn hiệu ứng lần lượt là **+2.920, +320, +2.280 và +1.592 nghìn VND**, đối soát chính xác **+7.112 nghìn VND**. **Thứ tự quan trọng**: price-first cho **+1.320 nghìn**, price-last cho **+1.592 nghìn**; Shapley phân bổ tương tác theo cách đối xứng nhưng vẫn chỉ là một quy tắc kế toán. Vì tháng 10 có 31 ngày còn tháng 9 có 30 ngày, cần xem booking/ngày (**+6,45%**) bên cạnh tăng tổng booking (**+10%**). Trong **DATA_ANALYTICS**, hãy khóa metric, grain, nhóm khách, taxonomy, snapshot và đơn vị tiền; tái tạo bằng SQL/Python/R; công bố residual và giới hạn; rồi mới đề xuất những kiểm tra hoặc thí nghiệm cần thiết trước quyết định giá, CRM hay danh mục sản phẩm.







