# Đọc CPM, CPC và CTR để tìm điểm thay đổi trong chi phí tiếp cận

Một đội marketing của nền tảng cho thuê thiết bị nhận thấy **chi phí mỗi lượt nhấp quảng cáo tăng mạnh từ tuần thứ ba**, dù lượt hiển thị vẫn tăng. Cần trả lời: **chi phí mua hiển thị tăng, quảng cáo ít được nhấp hơn, hay cơ cấu kênh/thiết bị đã thay đổi?** Nếu chỉ nhìn tổng ngân sách, chúng ta có thể nhầm việc mua thêm impressions với việc giá quảng cáo tăng. Nếu chỉ nhìn CPC, chúng ta cũng có thể nhầm **giá hiển thị cao hơn** với **tỷ lệ nhấp kém hơn**.

Bài **“Đọc CPM, CPC và CTR để tìm điểm thay đổi trong chi phí tiếp cận”** thuộc chương **Hiệu quả kênh marketing**, học phần **DATA_ANALYTICS**. Mục đích học phần là chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Bài này đi từ **định nghĩa metric, công thức và mẫu số nhất quán**, đến **phân tích biến động theo thời gian/kênh/thiết bị, phân rã nguyên nhân theo số học, kiểm chất lượng dữ liệu** và đề xuất những phép kiểm chứng tiếp theo.

**Mọi kênh, chi phí, ID, thời gian, ngân sách, kết quả và giả thuyết được nêu đều là dữ liệu mô phỏng phục vụ học tập, không phải số liệu chiến dịch hay thông lệ định giá thực tế của Rental App.** Bộ dữ liệu chính có **16 hàng = 4 tuần × 2 kênh quảng cáo × 2 loại thiết bị**. Đơn vị tiền là **VND**; hai kênh đều là quảng cáo trả phí: `search_ads` và `display_ads`.

**Thông điệp chính:** `CPM` cho biết chi phí trên một nghìn lần hiển thị; `CTR` cho biết tỷ lệ tạo nhấp từ hiển thị; `CPC` cho biết chi phí trên mỗi nhấp. Nếu cùng phạm vi đo lường, ta có **CPC = CPM / (1000 × CTR dạng tỷ lệ)**. Bằng quan hệ này và phân tích mix, ta có thể xác định **điều gì đã thay đổi về mặt số học** nhưng **chưa thể kết luận nguyên nhân nhân quả** nếu không có kiểm chứng thích hợp.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phát biểu rõ đơn vị và ý nghĩa **impression, click, spend, CPM, CPC, CTR**.
2. Phân biệt **giá mỗi nghìn impressions** với **chi phí tiếp cận một nghìn người duy nhất** và phân biệt CTR với tỷ lệ landing page view.
3. Tính CPM/CPC/CTR từ số gốc, xử lý đúng **mẫu số bằng 0**, trường hợp missing và hoàn tiền.
4. Chứng minh và áp dụng đồng nhất thức `CPC = CPM / (1000 × CTR)`.
5. Phân biệt **thay đổi tuyệt đối, phần trăm tương đối và điểm phần trăm (pp)**.
6. Gộp metric đúng cách bằng **SUM(spend), SUM(impressions), SUM(clicks)** thay vì trung bình đơn giản các tỷ lệ.
7. Dựng bảng tuần/kênh/thiết bị và xác định **tuần bắt đầu biến động**, tách descriptive breakpoint khỏi statistical change point.
8. Phân rã biến động CPC thành **thành phần thay đổi CPM** và **thành phần thay đổi CTR**.
9. Tách biến động CPM/CTR tổng thành **within-cell effect** và **mix effect** với trọng số impressions.
10. Kiểm **frequency, reach, channel/placement mix, audience, creative fatigue, đấu giá, bidding** và dữ liệu tracking như các giả thuyết cạnh tranh.
11. Viết pipeline pandas và SQL tái lập, có assertions và bảng đối soát.
12. Hiểu vì sao CPM thấp/CPC thấp **không đủ để kết luận chi phí có được khách thuê tốt hơn**.
13. Thực hiện chẩn đoán biến động theo nguyên tắc **đếm trước, giải thích sau**, đánh giá yếu tố mùa vụ, quy tắc phân khúc và những thay đổi đồng thời.
14. Đề xuất thử nghiệm hoặc so sánh có kiểm soát với primary metric và guardrails rõ.
15. Trình bày dashboard/memo cho người ra quyết định cùng **bằng chứng, giới hạn và hành động kiểm tra tiếp theo**.

## 2. Hợp đồng đo lường trước khi nhìn vào số

### 2.1. Grain và phạm vi

Một báo cáo dùng đúng hợp đồng có thể được mô tả như sau:

| Thành phần | Quy tắc trong bài |
|---|---|
| **Đơn vị dữ liệu gốc** | Một hàng tổng hợp theo `week_start × channel × device` |
| **Kênh** | `search_ads`, `display_ads`: cả hai đều là quảng cáo trả phí |
| **Thiết bị** | `mobile`, `desktop`, đo trên **impressions của quảng cáo** |
| **Tuần** | Thứ Hai–Chủ nhật, bắt đầu 05/10, 12/10, 19/10, 26/10/2026 |
| **Timezone** | `Asia/Ho_Chi_Minh`; dữ liệu được giả định quy đổi cùng timezone |
| **Spend** | `spend_vnd`: chi phí ghi nhận cùng kỳ và cùng phạm vi với impressions/clicks, VND |
| **Impressions** | `impressions`: số **lần hiển thị được nền tảng ghi nhận theo metric contract** |
| **Clicks** | `clicks`: số **lượt nhấp link quảng cáo hợp lệ** theo cùng definition/cửa sổ |
| **CPM** | Chi phí trên **1.000 impressions** của cùng tập dữ liệu |
| **CTR** | `clicks / impressions`, không phải clicks / unique reach |
| **CPC** | `spend / clicks`, không phải cost per unique visitor |
| **Loại dữ liệu** | Không trộn organic impressions, clicks trên app, hoặc unpaid events vào số paid |
| **Thời điểm đọc** | Snapshot giả định đã qua chu kỳ điều chỉnh/spend reconciliation của cả bốn tuần |
| **Phạm vi kết luận** | Chi phí/hiệu quả tạo click theo số liệu quảng cáo; **không tự suy CAC, incremental bookings hay ROI** |

**Lưu ý thực tế:** bên cung cấp quảng cáo có thể có nhiều loại “clicks” (all clicks, link clicks, outbound clicks, unique clicks) và “impressions” (served, viewable...). Chi phí có thể theo billing date, delivery date, trước/sau hoàn tiền hoặc VAT. Muốn áp công thức, phải **khóa cùng metric contract và cùng grain/timezone**, không lấy spend ở một API rồi chia clicks từ hệ khác mà không đối soát.

### 2.2. Impression là một lần hiển thị, không phải một người

Giả sử một chiến dịch có:

- **400.000 impressions**, nghĩa là quảng cáo được ghi nhận hiển thị 400.000 lần.
- **100.000 người tiếp cận duy nhất** theo quy tắc reach của nền tảng.
- Chi phí **12.000.000 VND**.

Khi đó:

\[
CPM=\frac{12\,000\,000}{400\,000}\times1000
=\boxed{30\,000\text{ VND / 1.000 impressions}}.
\]

\[
\mathrm{frequency}=
\frac{400\,000}{100\,000}
=\boxed{4\text{ impressions/người được tiếp cận}}.
\]

\[
\mathrm{CostPer1kUniqueReach}=
\frac{12\,000\,000}{100\,000}\times1000
=\boxed{120\,000\text{ VND / 1.000 người duy nhất}}.
\]

**CPM 30.000 không có nghĩa tiếp cận 1.000 người chỉ tốn 30.000 VND.** Nếu cùng người thấy quảng cáo nhiều lần, reach nhỏ hơn impressions. Và **không cộng unique reach của hai kênh như hai tập người độc lập** nếu có trùng người xem.

Ví dụ reach ở đây là **minh họa riêng để giải thích khái niệm**, không phải cột dữ liệu bổ sung trong 16 hàng chính. Không suy unique reach từ impressions khi chưa có dữ liệu identity hợp lệ.

### 2.3. Click khác landing visit và qualified visit

Một người có thể:

- Nhấp hai lần trên cùng quảng cáo.
- Nhấp nhưng rời đi trước khi landing page tải.
- Nhấp vào phần tương tác khác không phải outbound link (nếu nền tảng tính “all clicks”).
- Bị hệ thống xác định click không hợp lệ, cần kiểm cách ghi nhận/cách billing.
- Nhấp trên mobile rồi mở landing trên browser khác, gây khó nối ID.

Trong bài, `clicks` là **lượt nhấp link quảng cáo hợp lệ** được giả định thống nhất. Nếu muốn đo **landing page view rate**, `session start` hoặc `qualified traffic`, phải định nghĩa chỉ số khác và nối dữ liệu rõ ràng.

## 3. Ba công thức căn bản và đơn vị

Gọi:

- \(S\): tổng chi phí quảng cáo trong kỳ (**VND**).
- \(I\): số lần hiển thị quảng cáo (**impressions**).
- \(C\): số lượt nhấp quảng cáo (**clicks**).

### 3.1. CPM — Cost Per Mille

\[
\boxed{CPM=\frac{S}{I}\times1000},
\qquad I>0.
\]

Đơn vị: **VND / 1.000 impressions**.

Ví dụ `S=12.000.000 VND`, `I=400.000`:

\[
CPM=\frac{12\,000\,000}{400\,000}\times1000
=\boxed{30\,000\text{ VND}}.
\]

CPM là **eCPM thực tế suy từ spend và delivered impressions**. Nếu chiến dịch mua theo cơ chế CPC/CPA bidding, eCPM vẫn tính được; **không đồng nghĩa CPM bid** đã được khai báo, giá niêm yết hay đơn giá của toàn bộ phiên đấu giá.

### 3.2. CTR — Click Through Rate

\[
\boxed{CTR=\frac{C}{I}},
\qquad I>0.
\]

CTR dạng tỷ lệ: `0.008`; dạng phần trăm: `0.8%`.

Ví dụ `C=3.200`, `I=400.000`:

\[
CTR=\frac{3200}{400\,000}
=0.008=\boxed{0.8\%}.
\]

CTR là thước đo **lượt nhấp trên impressions đã đo**, không phải xác suất một **người duy nhất** nhấp. CTR cao có thể do thông điệp hấp dẫn, cũng có thể do placement dễ vô tình nhấp hoặc targeting hẹp; phải kiểm **chất lượng sau nhấp** trước khi kết luận tốt.

### 3.3. CPC — Cost Per Click

\[
\boxed{CPC=\frac{S}{C}},
\qquad C>0.
\]

Đơn vị: **VND / click**.

Ví dụ `S=12.000.000 VND`, `C=3.200`:

\[
CPC=\frac{12\,000\,000}{3\,200}
=\boxed{3\,750\text{ VND/click}}.
\]

CPC từ `spend / clicks` là **eCPC đo được** trong báo cáo; nó không nhất thiết bằng `max_cpc_bid` hoặc “click price” của mọi auction.

### 3.4. Khi mẫu số bằng 0

| Dữ liệu | CPM | CTR | CPC | Giải thích |
|---|---|---|---|---|
| `I=0, C=0, S=0` | **NA** | **NA** | **NA** | Không có hoạt động đủ điều kiện |
| `I>0, C=0, S>0` | Tính được | **0%** | **NA** | Có mua hiển thị, chưa có click |
| `I=0, C>0` | **NA** | **NA** | Có thể chia ra số học nhưng **bất thường** | Click/impression mismatch; cần QA |
| `I=0, C=0, S>0` | **NA** | **NA** | **NA** | Spend không có delivery; kiểm phí/adjustment/source |
| `I>0, C>0, S=0` | 0 | Dương | 0 | Có thể là promo credit hoặc sai dữ liệu; cần kiểm semantics |

**Không tự điền CPC=0 cho hàng không có click**, vì 0 VND/click hàm ý đã nhận click miễn phí, hoàn toàn khác **không có mẫu số**. Trong dashboard, ghi **NA / not defined**, có tooltip n=0.

## 4. Đồng nhất thức CPC = CPM / (1000 × CTR)

Khi ba chỉ số dùng **cùng spend, impressions, clicks và cùng tập lọc**:

\[
\frac{CPM}{1000\times CTR}
=
\frac{(S/I)\times1000}{1000\times(C/I)}
=\frac{S}{C}
=\boxed{CPC}.
\]

Quan hệ này là một **đồng nhất thức đại số**, không phải mô hình nhân quả.

Với ví dụ:

\[
CPC=\frac{30\,000}{1000\times0.008}
=\frac{30\,000}{8}
=\boxed{3\,750\text{ VND}}.
\]

**Lỗi phổ biến:** thay CTR dạng 0.008 bằng số `0.8` (đọc từ bảng ghi 0.8%) mà không đổi thành tỷ lệ. Khi ấy CPC bị tính thấp **100 lần**.

### 4.1. Dạng khác khi CTR được nhập bằng phần trăm

Nếu `CTR_pct = 100 × C/I`, ví dụ `0.8` cho 0,8%:

\[
\boxed{CPC=\frac{CPM}{10\times CTR_{pct}}}.
\]

Vì `CTR_pct=0.8`, ta có `30.000/(10×0.8)=3.750` VND.

**Duy trì một chuẩn lưu trữ:** trong Python/SQL, thường lưu CTR dạng **tỷ lệ 0..1**, chỉ nhân 100 ở lớp hiển thị để tránh sai đơn vị.

### 4.2. Để CPC tăng có những thành phần nào?

Từ đồng nhất thức:

\[
\frac{CPC_1}{CPC_0}
=
\frac{CPM_1}{CPM_0}
\div
\frac{CTR_1}{CTR_0}.
\]

Vì vậy CPC có thể tăng vì:

- **CPM tăng**, CTR không đổi.
- **CTR giảm**, CPM không đổi.
- **Cả CPM tăng và CTR giảm**, tác động khuếch đại.
- Cơ cấu kênh/thiết bị/placement đổi làm CPM hoặc CTR tổng thay đổi, ngay cả khi giá từng cell ổn định.

Không kết luận “auction đắt hơn” chỉ vì CPC cao hơn; phải đọc **cả CPM lẫn CTR**, và thường phải xuống phân khúc nhỏ hơn.

## 5. Bộ dữ liệu mô phỏng: bốn tuần, hai kênh, hai thiết bị

### 5.1. Các tuần trong ví dụ

| Ký hiệu | Tuần bắt đầu (Thứ Hai) | Tuần kết thúc (Chủ nhật) |
|---|---|---|
| W1 | 05/10/2026 | 11/10/2026 |
| W2 | 12/10/2026 | 18/10/2026 |
| W3 | 19/10/2026 | 25/10/2026 |
| W4 | 26/10/2026 | 01/11/2026 |

Dữ liệu giả định đã được đối soát theo **delivery week**, không phải billing date tháng kế tiếp. Chi phí tính VND, clicks cùng semantic cho hai kênh; trong thực tế, cách ghi nhận click/auction thường khác nhau theo network và ad format, nên cần **kiểm độ tương đương metric contract trước khi so**.

### 5.2. Bảng đầy đủ 16 hàng

| Tuần | Kênh | Thiết bị | Impressions | Clicks | Spend (VND) |
|---|---|---|---:|---:|---:|
| W1 | search_ads | mobile | 100.000 | 4.000 | 8.000.000 |
| W1 | search_ads | desktop | 50.000 | 2.500 | 4.000.000 |
| W1 | display_ads | mobile | 400.000 | 3.200 | 12.000.000 |
| W1 | display_ads | desktop | 200.000 | 2.000 | 8.000.000 |
| W2 | search_ads | mobile | 100.000 | 4.200 | 8.400.000 |
| W2 | search_ads | desktop | 50.000 | 2.600 | 4.160.000 |
| W2 | display_ads | mobile | 420.000 | 3.360 | 12.600.000 |
| W2 | display_ads | desktop | 210.000 | 2.100 | 8.400.000 |
| W3 | search_ads | mobile | 100.000 | 3.800 | 9.500.000 |
| W3 | search_ads | desktop | 50.000 | 2.450 | 4.900.000 |
| W3 | display_ads | mobile | 450.000 | 2.700 | 18.000.000 |
| W3 | display_ads | desktop | 220.000 | 1.760 | 11.000.000 |
| W4 | search_ads | mobile | 100.000 | 3.900 | 9.750.000 |
| W4 | search_ads | desktop | 50.000 | 2.400 | 4.800.000 |
| W4 | display_ads | mobile | 450.000 | 2.700 | 18.000.000 |
| W4 | display_ads | desktop | 220.000 | 1.760 | 11.000.000 |
| **Tổng** | **—** | **—** | **3.170.000** | **45.430** | **152.510.000** |

**Không có unique reach hoặc booking outcome** trong bảng này. Do đó chỉ có thể tính **CPM, CPC, CTR và phân bổ chi phí quảng cáo**, không tự tính frequency, khách hàng duy nhất, CAC, CPA hay số đơn tăng thêm. Các ví dụ về reach hoặc booking khác trong bài được ghi rõ là **tình huống riêng**, không cộng vào 16 hàng này.

### 5.3. Một số hàng kiểm tay

**W2/search_ads/mobile:**

\[
CPM=\frac{8\,400\,000}{100\,000}\times1000=84\,000.
\]
\[
CTR=\frac{4200}{100\,000}=4.2\%.
\]
\[
CPC=\frac{8\,400\,000}{4200}=2\,000.
\]

**W3/display_ads/mobile:**

\[
CPM=\frac{18\,000\,000}{450\,000}\times1000=40\,000.
\]
\[
CTR=\frac{2700}{450\,000}=0.6\%.
\]
\[
CPC=\frac{18\,000\,000}{2700}\approx6\,666.67.
\]

Trong W3/display/mobile, CPM cao hơn W2/display/mobile **33,33%** (30.000→40.000), CTR giảm từ **0,8% xuống 0,6%** (**−0,2 pp; −25% tương đối**), CPC từ **3.750→6.666,67 VND** (**+77,78%**). Đây là dấu hiệu rõ cần chẩn đoán riêng kênh/thiết bị, nhưng **không chứng minh nguyên nhân nào**.

## 6. Tính đúng metric tổng theo tuần

Cách gộp đúng:

\[
CPM_w=\frac{\sum_{r\in w}S_r}{\sum_{r\in w}I_r}\times1000,\quad
CTR_w=\frac{\sum_{r\in w}C_r}{\sum_{r\in w}I_r},\quad
CPC_w=\frac{\sum_{r\in w}S_r}{\sum_{r\in w}C_r}.
\]

**Không lấy AVG(CPM_row), AVG(CTR_row), AVG(CPC_row)** nếu các hàng có mẫu số khác nhau. Trung bình không trọng số của các tỷ lệ là một đại lượng khác.

### 6.1. Kết quả toàn hệ thống theo tuần

| Tuần | Impressions | Clicks | Spend (VND) | CPM (VND/1.000) | CTR | CPC (VND/click) |
|---|---:|---:|---:|---:|---:|---:|
| **W1** | 750.000 | 11.700 | 32.000.000 | **42.666,67** | **1,5600%** | **2.735,04** |
| **W2** | 780.000 | 12.260 | 33.560.000 | **43.025,64** | **1,5718%** | **2.737,36** |
| **W3** | 820.000 | 10.710 | 43.400.000 | **52.926,83** | **1,3061%** | **4.052,29** |
| **W4** | 820.000 | 10.760 | 43.550.000 | **53.109,76** | **1,3122%** | **4.047,40** |

Cả bốn tuần cộng lại:

- **Impressions:** 3.170.000.
- **Clicks:** 45.430.
- **Spend:** 152.510.000 VND.
- **CPM tổng:** khoảng **48.110,41 VND/1.000 impressions**.
- **CTR tổng:** khoảng **1,4331%**.
- **CPC tổng:** khoảng **3.357,03 VND/click**.

Không lấy `(2735.04+2737.36+4052.29+4047.40)/4` làm CPC tổng, vì mỗi tuần có số clicks khác nhau. CPC tổng là **tổng chi phí chia tổng clicks**.

### 6.2. Đọc bảng theo thứ tự hữu ích

1. **Delivery volume:** impressions W2→W3 tăng từ 780.000 lên 820.000 (**+5,13%**).
2. **Spend:** tăng 33.560.000→43.400.000 (**+29,32%**).
3. **CPM:** tăng 43.025,64→52.926,83 (**+23,01%**).
4. **CTR:** giảm 1,5718%→1,3061% (**−0,2657 điểm phần trăm**, tương đương **−16,90% tương đối**).
5. **Clicks:** giảm 12.260→10.710 (**−12,64%**) dù impressions tăng.
6. **CPC:** tăng 2.737,36→4.052,29 (**+48,04%**).

**Kết luận mô tả:** ở tuần W3, chi phí trên nghìn lần hiển thị **cao hơn**, đồng thời số click tạo ra trên mỗi impression **thấp hơn**. Cả hai cùng đẩy CPC lên. Cần kiểm từng kênh/thiết bị và nguồn dữ liệu trước khi chọn giả thuyết nguyên nhân.

## 7. Tìm điểm bắt đầu thay đổi: W2 → W3

Sự chênh lệch dễ nhận ra nằm ở ranh giới **tuần bắt đầu 19/10/2026**.

| Metric | W2 | W3 | Thay đổi tuyệt đối | Thay đổi tương đối |
|---|---:|---:|---:|---:|
| Impressions | 780.000 | 820.000 | +40.000 | **+5,13%** |
| Clicks | 12.260 | 10.710 | −1.550 | **−12,64%** |
| Spend (VND) | 33.560.000 | 43.400.000 | +9.840.000 | **+29,32%** |
| CPM (VND/1.000) | 43.025,64 | 52.926,83 | **+9.901,19** | **+23,01%** |
| CTR | 1,5718% | 1,3061% | **−0,2657 pp** | **−16,90%** |
| CPC (VND/click) | 2.737,36 | 4.052,29 | **+1.314,93** | **+48,04%** |

**Đây là “điểm đổi mức quan sát được”**, không phải một **statistically confirmed change point**: dữ liệu chỉ có bốn mốc tuần và được thiết kế mô phỏng để có bước nhảy từ W2 sang W3. Trong dữ liệu thật, cần daily/hourly drilldown, đối chiếu cùng thứ trong tuần, seasonality, auction, campaign changes và độ bất định trước khi nói có thay đổi cấu trúc.

### 7.1. Hai phép thay đổi không thể tráo nhau

CTR W2→W3:

- Thay đổi **điểm phần trăm**:
  \[
  1.3061\%-1.5718\%\approx\boxed{-0.2657\ \mathrm{pp}}.
  \]
- Thay đổi **tương đối so với W2**:
  \[
  \frac{1.3061\%}{1.5718\%}-1
  \approx\boxed{-16.90\%}.
  \]

**Sai:** “CTR giảm 16,9 điểm phần trăm” — điều này sẽ không khớp thang đo CTR ~1,5%. Khi viết memo, luôn ghi **pp** hoặc **% tương đối**.

### 7.2. Diễn giải W4

W4 có CPM khoảng **53.109,76** và CPC khoảng **4.047,40** VND/click, gần W3 hơn W2. Điều này gợi một **mức mới duy trì hai tuần trong dữ liệu giả định**. Chưa đủ để suy ra thay đổi dài hạn: còn phụ thuộc chiến dịch, tệp người, mùa vụ và quy tắc dữ liệu.

## 8. Phân rã CPC bằng tỉ số CPM và CTR

Áp dụng đồng nhất thức:

\[
\frac{CPC_{\mathrm{W3}}}{CPC_{\mathrm{W2}}}
=
\frac{CPM_{\mathrm{W3}}}{CPM_{\mathrm{W2}}}
\div
\frac{CTR_{\mathrm{W3}}}{CTR_{\mathrm{W2}}}.
\]

Trong dữ liệu mô phỏng:

\[
\frac{CPM_{\mathrm{W3}}}{CPM_{\mathrm{W2}}}
\approx1.23012,
\qquad
\frac{CTR_{\mathrm{W3}}}{CTR_{\mathrm{W2}}}
\approx0.830959.
\]

Do đó:

\[
\frac{CPC_{\mathrm{W3}}}{CPC_{\mathrm{W2}}}
\approx\frac{1.23012}{0.830959}
\approx1.480365.
\]

**CPC tăng khoảng 48,04%.** Phép chia nhắc rằng **23,01% tăng CPM + 16,90% giảm CTR không được cộng thô** thành 39,91%; vì tỷ lệ thay đổi nhân/chia với nhau.

### 8.1. Phân rã theo log để có phép cộng đúng

Khi CPM, CTR và CPC đều dương:

\[
\Delta\ln CPC
=\Delta\ln CPM-\Delta\ln CTR.
\]

Với W2→W3:

- \(\ln(CPM_3/CPM_2)\approx\boxed{+0.207114}\).
- \(-\ln(CTR_3/CTR_2)\approx\boxed{+0.185174}\).
- Tổng \(\ln(CPC_3/CPC_2)\approx\boxed{0.392289}\).

Đây là **phân rã số học trên thang log**, không chứng minh “nền tảng tăng giá gây +0,207” hay “creative gây +0,185”. Các biến **CPM và CTR tổng** đều có thể thay đổi vì mix/đấu giá/placement/đo lường.

### 8.2. Cách trình bày không gây hiểu lầm

> “Giữa W2 và W3, CPC đo được tăng **48,04%**. Trên cùng dữ liệu, CPM tăng **23,01%** và CTR giảm tương đối **16,90%**. Quan hệ đại số CPM–CTR giải thích đầy đủ chênh CPC ở mức số học. Nguyên nhân vận hành của từng thành phần chưa được xác định.”

Không nói **“đã xác định nguyên nhân do CTR”** nếu vẫn chưa kiểm creative, auction, targeting, measurement và traffic mix.

## 9. Vì sao phải phân tích kênh × thiết bị?

Tỷ lệ gộp có thể thay đổi vì:

1. **Within-cell change:** cùng kênh/thiết bị, CPM hoặc CTR của cell thực sự đổi.
2. **Mix change:** số impressions chuyển từ các cell có rate thấp sang các cell có rate cao.

Hai thành phần có thể cùng chiều hoặc ngược chiều. Phải xem **chi tiết và trọng số** chứ không chỉ tổng.

### 9.1. Bốn cell W2 và W3

| Kênh/thiết bị | W2 CPM | W3 CPM | W2 CTR | W3 CTR | W2 CPC | W3 CPC |
|---|---:|---:|---:|---:|---:|---:|
| search_ads/mobile | 84.000 | 95.000 | 4,2% | 3,8% | 2.000 | 2.500 |
| search_ads/desktop | 83.200 | 98.000 | 5,2% | 4,9% | 1.600 | 2.000 |
| display_ads/mobile | 30.000 | 40.000 | 0,8% | 0,6% | 3.750 | 6.666,67 |
| display_ads/desktop | 40.000 | 50.000 | 1,0% | 0,8% | 4.000 | 6.250 |

**Cả bốn cell đều có CPM tăng và CTR giảm** từ W2 sang W3. Vì vậy, phần biến động gộp **không thể hoàn toàn do việc chuyển ngân sách từ kênh này sang kênh kia**; còn có thay đổi ngay bên trong các cell.

### 9.2. Gộp theo hai kênh, không thay cell

Ở W2:

- Search: impressions **150.000**, clicks **6.800**, spend **12.560.000 VND**.
- Display: impressions **630.000**, clicks **5.460**, spend **21.000.000 VND**.

Ở W3:

- Search: impressions **150.000**, clicks **6.250**, spend **14.400.000 VND**.
- Display: impressions **670.000**, clicks **4.460**, spend **29.000.000 VND**.

**Display** chiếm phần lớn số impressions, nhưng có **CTR thấp hơn Search** vì ad formats và intent khác nhau. Do đó CTR tổng có thể giảm khi impressions từ Display tăng tỷ trọng, ngay cả nếu từng nhóm có CTR không đổi. Trong bộ mô phỏng này, CTR của từng nhóm cũng giảm.

**Không vì Search có CTR cao hơn mà kết luận Search đem lại nhiều booking nhất hoặc CAC thấp nhất.** Hai kênh phục vụ giai đoạn nhu cầu, vị trí quảng cáo và đối tượng khác nhau; cần post-click outcomes, attribution và incremental value để chọn ngân sách.

## 10. Đừng lấy trung bình trực tiếp các CPM/CPC/CTR

### 10.1. Vì sao AVG(CTR) sai khi kích thước cell khác nhau?

Ở W2, các CTR cell là:

- Search/mobile **4,2%**.
- Search/desktop **5,2%**.
- Display/mobile **0,8%**.
- Display/desktop **1,0%**.

Trung bình **không trọng số**:

\[
\overline{CTR}_{simple}=(4.2+5.2+0.8+1.0)/4=2.8\%.
\]

Nhưng CTR gộp đúng:

\[
CTR_{\mathrm{W2}}=\frac{12260}{780000}
\approx\boxed{1.5718\%}.
\]

Sự chênh đáng kể xảy ra vì **Display chiếm đa số impressions**, còn trung bình đơn giản đối xử với cell Search/desktop 50.000 impressions như cell Display/mobile 420.000 impressions.

### 10.2. Trọng số đúng cho từng metric

\[
CTR_{\mathrm{all}}=\sum_g
\underbrace{\frac{I_g}{\sum_h I_h}}_{\text{impression weight}}
\cdot CTR_g.
\]

\[
CPM_{\mathrm{all}}=\sum_g
\underbrace{\frac{I_g}{\sum_h I_h}}_{\text{impression weight}}
\cdot CPM_g.
\]

\[
CPC_{\mathrm{all}}=\sum_g
\underbrace{\frac{C_g}{\sum_h C_h}}_{\text{click weight}}
\cdot CPC_g.
\]

**CTR và CPM** dùng trọng số impressions; **CPC** dùng trọng số clicks. Nếu lẫn các trọng số, bảng gộp sai dù từng hàng đúng.

**Phương pháp an toàn nhất:** luôn gộp **số gốc** trước, sau đó mới tính tỷ lệ:
`SUM(spend)/SUM(clicks)`, `SUM(clicks)/SUM(impressions)`, `1000×SUM(spend)/SUM(impressions)`.

## 11. Một sơ đồ chẩn đoán trước khi kết luận

~~~mermaid
flowchart TD
    A["CPC tăng W2 → W3"] --> B{"Data contract/QA ổn?"}
    B -->|"Chưa"| C["Kiểm spend, click, impression, timezone, billing adjustments"]
    B -->|"Đã kiểm"| D["Tính CPM, CTR từ số gốc"]
    D --> E{"CPM tăng?"}
    D --> F{"CTR giảm?"}
    E --> G["Xem auction, bid, audience, placement, competition"]
    F --> H["Xem creative, fatigue, placement, intent, click validity"]
    G --> I["Phân tầng channel × device × campaign"]
    H --> I
    I --> J["Tách within-cell và impression mix"]
    J --> K{"Có bằng chứng về nguyên nhân?"}
    K -->|"Chưa"| L["Đặt giả thuyết và kiểm bổ sung"]
    K -->|"Có thiết kế hợp lệ"| M["Thử nghiệm / thay đổi có guardrail"]
~~~

**Không phải cứ có điểm gãy trên biểu đồ là có một sự kiện gây ra nó.** Một tháng có kỳ nghỉ, chính sách đấu giá thay đổi, nguồn log mới hoặc một campaign hết ngân sách đều có thể làm chuỗi xuất hiện mức mới. Điều tra phải dựa trên các thay đổi có thời gian và exposure được xác minh.

## 12. Phân rã thay đổi tổng thành “bên trong cell” và “thay đổi cơ cấu”

### 12.1. Đại số của CPM gộp

Với một tuần \(t\), mỗi cell \(g\) là **kênh × thiết bị**, trọng số impressions:

\[
w_{g,t}=\frac{I_{g,t}}{\sum_h I_{h,t}},
\qquad \sum_gw_{g,t}=1.
\]

Khi đó:

\[
CPM_t=\sum_g w_{g,t}\,CPM_{g,t}.
\]

Giữa W2 và W3, dùng cách phân rã **hai thành phần chính xác** theo trọng số W2 và rate W3:

\[
\boxed{
CPM_3-CPM_2
=
\underbrace{\sum_g w_{g,2}(CPM_{g,3}-CPM_{g,2})}_{\text{within-cell}}
+
\underbrace{\sum_g(w_{g,3}-w_{g,2})CPM_{g,3}}_{\text{mix}}.
}
\]

**Chứng minh:** cộng hai vế bên phải:

\[
\sum_g w_{g,2}CPM_{g,3}
-\sum_g w_{g,2}CPM_{g,2}
+\sum_g w_{g,3}CPM_{g,3}
-\sum_g w_{g,2}CPM_{g,3}
=\sum_g w_{g,3}CPM_{g,3}-\sum_g w_{g,2}CPM_{g,2}.
\]

### 12.2. Trọng số impressions W2 và W3

| Cell | Trọng số W2 | Trọng số W3 |
|---|---:|---:|
| Search × mobile | 100.000/780.000 = **12,82%** | 100.000/820.000 = **12,20%** |
| Search × desktop | 50.000/780.000 = **6,41%** | 50.000/820.000 = **6,10%** |
| Display × mobile | 420.000/780.000 = **53,85%** | 450.000/820.000 = **54,88%** |
| Display × desktop | 210.000/780.000 = **26,92%** | 220.000/820.000 = **26,83%** |
| **Tổng** | **100%** | **100%** |

Với dữ liệu gốc, phân rã CPM W2→W3 cho:

- **Within-cell:** khoảng **+10.435,90 VND/1.000 impressions**.
- **Mix effect:** khoảng **−534,71 VND/1.000 impressions**.
- **Tổng:** \(10.435,90-534,71\approx\boxed{+9.901,19}\), khớp mức tăng CPM gộp.

**Điều gì được phép nói?** Trong cách phân rã này, **CPM của từng kênh/thiết bị tăng là thành phần chính**, còn thay đổi tỷ trọng impressions làm **giảm nhẹ** mức tăng CPM tổng. **Không** nói “giá đấu thầu tăng gây ra chính xác 10.435,90 VND”: đây là phép **phân bổ chênh lệch số học**, không phải hiệu quả của một can thiệp.

### 12.3. Phân rã CTR theo cùng trọng số impressions

Vì:

\[
CTR_t=\sum_g w_{g,t}CTR_{g,t},
\]

nên tương tự:

\[
CTR_3-CTR_2
=
\sum_g w_{g,2}(CTR_{g,3}-CTR_{g,2})
+
\sum_g(w_{g,3}-w_{g,2})CTR_{g,3}.
\]

Đơn vị của kết quả ở đây nên trình bày bằng **điểm phần trăm**:

- **Within-cell:** khoảng **−0,2321 pp**.
- **Mix:** khoảng **−0,0336 pp**.
- **Tổng:** khoảng **−0,2657 pp**, khớp CTR gộp W3−W2.

Vậy ở W3, **CTR giảm ngay bên trong bốn cell**, đồng thời tỷ trọng impressions thay đổi khiến CTR tổng giảm thêm một phần nhỏ.

### 12.4. Vì sao cách phân rã có thể có kết quả thành phần khác nhau?

Nếu dùng **trọng số W3 cho within-cell và rate W2 cho mix**, giá trị từng thành phần có thể khác; tổng chênh lệch vẫn bằng nhau. Vì có **interaction giữa weight và rate**, cách phân bổ cross-term phụ thuộc quy ước. Các phương án như symmetric/Shapley decomposition được dùng khi cần hạn chế phụ thuộc điểm gốc, nhưng phải **công bố công thức**.

Không diễn giải riêng từng thành phần của decomposition thành nguyên nhân nhân quả; muốn biết thay đổi bid/creative/targeting **gây ra gì**, cần thiết kế kiểm chứng ngoài phép phân rã.

## 13. Những giả thuyết có thể khiến CPM tăng

**CPM cao hơn** nghĩa là chi phí cho 1.000 impressions đã ghi nhận **cao hơn**. Các giả thuyết cần xem:

| Giả thuyết | Dữ liệu kiểm chứng nên xem | Điều chưa thể kết luận từ CPM |
|---|---|---|
| **Auction competition** tăng | Auction insights, cạnh tranh bid, ad rank, time of day, placement | Không xác nhận từ CPM tổng đơn lẻ |
| Bid/optimization objective đổi | Changelog bid strategy, learning status, CPA target, budget edits | Không nói được tác động nếu có nhiều thay đổi cùng lúc |
| **Audience targeting** hẹp hơn | Eligible audience, target overlap, reach, exclusions, lookalikes | Không khẳng định đấu giá tăng giá mọi người |
| **Placement mix** dịch chuyển | Impression/spend per placement, inventory quality, viewability | Kênh×device chưa đủ chi tiết |
| **Frequency** tăng trên ít người | Unique reach, repeat exposures, frequency distribution | Không suy ra frequency từ impressions một mình |
| Seasonal demand/campaign peak | Ngày lễ, ngày lương, lịch campaign, nhiều tuần trước | Bốn tuần chưa đủ loại seasonality |
| Geo/category/product mix đổi | Region, category, listing supply và giá | Không khẳng định người dùng “đắt tiền hơn” |
| Billing/adjustment khác kỳ | Spend as delivered, invoice, VAT/credit/refund/currency | Tỷ lệ tăng có thể do accounting |

**Ví dụ kiểm chất lượng:** nếu platform thay báo cáo cost từ **không gồm VAT** sang **có VAT** đúng đầu W3, CPM tăng ngay cả khi auction delivery không đổi. Đây là lỗi **định nghĩa/nguồn**, không phải cạnh tranh đấu giá. Ngược lại, nếu impressions vẫn được đo như cũ, click definition đổi, CPM có thể tương đối ổn nhưng CPC/CTR nhảy bất thường.

### 13.1. Tăng ngân sách không đồng nghĩa tăng CPM

Spend có thể tăng vì:

\[
S=\frac{CPM\times I}{1000}.
\]

Với CPM không đổi, tăng impressions làm spend tăng. Với impressions không đổi, CPM tăng làm spend tăng. Với cả hai cùng đổi, spend tăng theo **tích**.

Từ W2 sang W3:

- Impressions tăng **5,13%**.
- CPM tăng **23,01%**.
- Spend tăng **29,32%**, phù hợp \((1.05128)(1.23012)\approx1.29321\).

Đừng giải thích toàn bộ +29,32% ngân sách bởi “giá quảng cáo tăng” hoặc ngược lại.

## 14. Những giả thuyết có thể khiến CTR giảm

**CTR thấp hơn** là số click trên impressions thấp hơn, nhưng không chỉ có một nguyên nhân.

| Giả thuyết | Bằng chứng cần kiểm |
|---|---|
| **Creative fatigue** / quảng cáo được lặp quá nhiều | Frequency, tuổi creative, CTR theo impression rank/độ mới |
| Thông điệp không hợp **intent** | Query/keyword search intent, audience, landing relevance, ad copy |
| Placement hoặc ad format đổi | CTR/click quality theo placement, thiết bị, định dạng |
| Audience rộng hơn nhưng ít quan tâm hơn | Phân phối target/interest, funnel qualification |
| Ad rank/position thay | Search top impression share, slot, auction diagnostics |
| Thiết bị/OS/app version có logging khác | Click tracking, SDK, redirect, landing success |
| Chất lượng clicks/invalid clicks bị xử lý lại | Click metric definitions, invalid traffic/refunds |
| Creative copy hoặc call-to-action đổi đồng thời | Creative IDs, change history, A/B assignment |

**CTR giảm không đồng nghĩa chiến dịch kém hiệu quả kinh doanh.** Creative quá “giật tít” có thể tạo CTR cao nhưng ít booking. Một creative đúng nhu cầu có CTR thấp hơn nhưng tỷ lệ **qualified lead → booking** cao hơn, làm **cost per confirmed booking** tốt hơn.

### 14.1. Tìm dấu hiệu “ngay bên trong phân khúc”

W2→W3 của **display_ads/mobile**:

- CPM tăng **30.000→40.000 VND**.
- CTR giảm **0,8%→0,6%**.
- CPC tăng **3.750→6.666,67 VND**.

Đội phân tích nên mở tiếp theo **campaign, placement, creative, audience, region**. Nếu mọi placement cùng giảm CTR, một giả thuyết có thể là creative/targeting thay đổi chung; nếu chỉ một placement, nên kiểm inventory mix và click measurement. Không “chẩn đoán creative fatigue” khi chưa có frequency và creative history.

## 15. CPM không phải Cost per Reach: vai trò của frequency

CPM đo **chi phí trên impressions**, còn **reach** cần unique people/device/browser identity theo một nguồn riêng.

\[
\mathrm{Frequency}=\frac{I}{R},\qquad
\mathrm{CostPer1kReach}=\frac{S}{R}\times1000,
\]

khi có **reach \(R>0\)** đáng tin và cùng cửa sổ.

Suy ra:

\[
\mathrm{CostPer1kReach}
=CPM\times \mathrm{Frequency}.
\]

**Điều kiện:** spend, impressions và reach cùng population/time/attribution, frequency được định nghĩa từ hai đại lượng đó. Reach do nền tảng ước lượng có thể dựa vào identity/probabilistic dedup, khó cộng qua campaign/kênh.

Nếu CPM tăng 20% nhưng frequency giảm 30%, **cost per 1.000 người duy nhất** có thể giảm. Ngược lại CPM ổn định nhưng frequency tăng mạnh có thể làm **cost per unique reach** tăng. **Không có reach trong bộ 16 hàng**, nên không tính được hiệu quả tiếp cận **người duy nhất**.

### 15.1. Cách mở rộng báo cáo khi có reach

| Metric | Đơn vị | Cần có | Cảnh báo |
|---|---|---|---|
| Impressions | Lần hiển thị | Ad delivery logs | Một người có nhiều impressions |
| Unique reach | Người/ID ước lượng | Identity/model từ nền tảng | Không cộng trùng qua kênh |
| Frequency | Lần/người | Impressions / reach | Average có thể che heavy exposure tail |
| CPM | VND/1.000 impressions | Spend và impressions | Không là chi phí cho 1.000 người |
| Cost per 1k reach | VND/1.000 unique reached | Spend và reach | Khác CPM theo frequency |
| Unique CTR | Người click / người reached | Dedup người cả click và reach | **Khác** click-through rate theo impressions |

Dữ liệu có frequency trung bình 4 cũng **không nói mọi người đều thấy 4 lần**; có thể phần lớn thấy một lần và một nhóm rất nhỏ thấy nhiều lần.

## 16. Không suy hiệu quả kinh doanh từ CPC một mình

### 16.1. Tình huống chuyển đổi riêng (không cộng vào bộ 16 hàng)

Giả sử hai chiến dịch **độc lập** có:

| Chỉ số | Campaign A | Campaign B |
|---|---:|---:|
| Clicks hợp lệ | 1.000 | 1.000 |
| Spend | 2.000.000 VND | 4.000.000 VND |
| CPC | **2.000 VND** | **4.000 VND** |
| Confirmed bookings attributed | 20 | 100 |
| Booking/click | **2%** | **10%** |
| Cost per confirmed booking | **100.000 VND** | **40.000 VND** |

Campaign B có **CPC cao gấp đôi** nhưng **cost per confirmed booking thấp hơn** do conversion sau click cao hơn. Đây là một **tình huống minh họa riêng**, không phải post-click outcome của W1–W4.

Nếu mục tiêu kinh doanh là có đơn thuê có chất lượng, cần:

- Landing page view / paid click, tỷ lệ tải trang thành công.
- Qualified sessions, inquiry, checkout started.
- Confirmed booking và tỷ lệ cancellation/refund.
- Contribution margin/revenue per booking.
- Cost per incremental booking nếu có thiết kế đo incrementality.
- Attribution window, user identity, cross-device và khác biệt giữa view-through/click-through.
- Time lag conversion và cohort đủ thời gian theo dõi.

**CPA thông thường** tính spend / số outcome *được ghi attribution*, chưa phải chi phí để tạo **đơn tăng thêm do quảng cáo**. Incremental CAC/CPA cần holdout/lift study hoặc thiết kế nhân quả thích hợp.

### 16.2. Những thứ CPM/CPC/CTR không đủ trả lời

- Khách nào thực sự muốn thuê.
- Tỷ lệ booking do quảng cáo **gây ra**, so với đã có nhu cầu từ trước.
- Mức lợi nhuận trên người dùng mới.
- Số lượt hiển thị nhìn thấy thật nếu metric là served impressions.
- Reach deduplicated qua Search và Display.
- Brand lift, long-term customer value.
- Liệu tăng ngân sách thêm 10% sẽ giữ nguyên CPM/CTR ở quy mô mới.

Không dùng một CPC thấp để tự tuyên bố “nên chuyển toàn bộ ngân sách” nếu chưa kiểm chất lượng click và hiệu quả biên.

## 17. Khi nào đây là “điểm thay đổi” có bằng chứng thống kê?

Bộ dữ liệu minh họa có **bốn tuần và thay đổi được cố ý tạo ở W3**. Ta có thể mô tả **mốc gãy nhìn thấy**; chưa thể xác nhận một **structural break** hoặc ước lượng nguyên nhân tin cậy.

Trong dữ liệu thật, một quy trình phù hợp:

1. Thu **nhiều tuần/ngày hơn**, đã đối soát và không có missing partitions.
2. Chọn grain phù hợp (ngày, giờ, campaign, placement) đủ impressions/clicks.
3. Vẽ CPM/CPC/CTR với **mẫu số** để phân biệt dao động do cỡ mẫu nhỏ.
4. Kiểm seasonality: thứ trong tuần, ngày lễ, campaign launch, ngân sách hết giữa ngày.
5. Xác định **ngày thay đổi đã biết** từ campaign changelog nếu có.
6. Khi tìm breakpoint chưa biết, dùng phương pháp phù hợp (segmented regression, CUSUM, Bayesian change point...) với giả định rõ.
7. Kiểm autocorrelation, heteroskedasticity, repeated impressions, điều chỉnh nếu quét nhiều breakpoint.
8. Báo **magnitude/CI và độ ổn định** dưới cửa sổ/grain khác.
9. Phân biệt điểm thay đổi metric với **nguyên nhân của nó**: một đồng biến trước–sau không tự là causal effect.
10. Xem mẫu kiểm chứng ngoài khoảng được dùng để chọn breakpoint.

### 17.1. Không dùng kiểm định nhị thức ngây thơ cho CTR mọi quảng cáo

CTR có thể được mô hình hóa gần với tỷ lệ thành công trên impressions khi từng impression thỏa giả định độc lập và cùng xác suất. Nhưng trong thực tế:

- Một người nhận nhiều impressions.
- Các quảng cáo có cùng creative/campaign/audience.
- Auction thay đổi theo giờ/thiết bị.
- Clicks có thể clustered theo user/session.
- Spend bị chi phối bởi cơ chế đấu giá và budget constraints.

Do vậy, coi **hàng triệu impressions là hàng triệu quan sát IID** có thể tạo CI/p-value quá tự tin. Khi đánh giá thay đổi, cần thiết kế thống kê phù hợp **cluster/time/campaign**, và quan trọng hơn là **đánh giá chênh có ý nghĩa kinh doanh**.

### 17.2. Một ngưỡng cảnh báo vận hành khác phép kiểm định

Có thể đặt rule:

> “Nếu CPM tuần tăng **trên 20%** và CTR tuần giảm tương đối **trên 10%** so với tuần trước, đồng thời impressions đủ tối thiểu, yêu cầu kiểm campaign/measurement.”

Đây là **ngưỡng triage vận hành minh họa**, **không phải statistical significance**. Nếu chọn ngưỡng sau khi thấy W3, cần gọi là **hậu nghiệm**, rồi đánh giá false alert trong nhiều kỳ khác trước khi tự động hóa.

**Không dùng cảnh báo để tự động cắt ngân sách hoặc áp chính sách đối với người dùng** khi chưa có QA/owner review.

## 18. Thực hành pandas: tạo dataset đúng 16 hàng

Phần thực hành có thể chạy trong notebook với **Python, pandas, NumPy và Matplotlib**. Không cần API/quyền truy cập tài khoản quảng cáo. Không dùng dữ liệu thật. Chạy các khối code **theo thứ tự**.

### 18.1. Khai báo dữ liệu nguồn

~~~python
import numpy as np
import pandas as pd

records = [
    ("2026-10-05", "search_ads",  "mobile",  100000, 4000,  8000000),
    ("2026-10-05", "search_ads",  "desktop",  50000, 2500,  4000000),
    ("2026-10-05", "display_ads", "mobile",  400000, 3200, 12000000),
    ("2026-10-05", "display_ads", "desktop", 200000, 2000,  8000000),

    ("2026-10-12", "search_ads",  "mobile",  100000, 4200,  8400000),
    ("2026-10-12", "search_ads",  "desktop",  50000, 2600,  4160000),
    ("2026-10-12", "display_ads", "mobile",  420000, 3360, 12600000),
    ("2026-10-12", "display_ads", "desktop", 210000, 2100,  8400000),

    ("2026-10-19", "search_ads",  "mobile",  100000, 3800,  9500000),
    ("2026-10-19", "search_ads",  "desktop",  50000, 2450,  4900000),
    ("2026-10-19", "display_ads", "mobile",  450000, 2700, 18000000),
    ("2026-10-19", "display_ads", "desktop", 220000, 1760, 11000000),

    ("2026-10-26", "search_ads",  "mobile",  100000, 3900,  9750000),
    ("2026-10-26", "search_ads",  "desktop",  50000, 2400,  4800000),
    ("2026-10-26", "display_ads", "mobile",  450000, 2700, 18000000),
    ("2026-10-26", "display_ads", "desktop", 220000, 1760, 11000000),
]

df = pd.DataFrame(
    records,
    columns=[
        "week_start", "channel", "device",
        "impressions", "clicks", "spend_vnd",
    ],
)

df["week_start"] = pd.to_datetime(
    df["week_start"]
)

assert len(df) == 16
assert not df.duplicated(
    ["week_start", "channel", "device"]
).any()

assert df["impressions"].ge(0).all()
assert df["clicks"].ge(0).all()
assert df["spend_vnd"].ge(0).all()
assert (df["clicks"] <= df["impressions"]).all()

assert df[[
    "impressions", "clicks", "spend_vnd"
]].sum().to_dict() == {
    "impressions": 3170000,
    "clicks": 45430,
    "spend_vnd": 152510000,
}

print(df.head(8).to_string(index=False))
~~~

**Điều kiện clicks ≤ impressions** phù hợp với dữ liệu mô phỏng nơi mỗi paid impression có nhiều nhất một **eligible link click** theo event contract. Với một số ad platforms, “all clicks” có thể vượt cách đếm impressions hoặc gồm nhiều interactions; khi ấy phải **thống nhất định nghĩa**, không tùy tiện xóa mọi dòng vi phạm inequality như thể chắc chắn là gian lận.

### 18.2. Hàm tỷ lệ an toàn cho mẫu số bằng 0

~~~python
def safe_divide(num, den):
    """
    Trả NaN khi mẫu số = 0, không coi NA là 0%.
    Chấp nhận NumPy arrays hoặc pandas Series.
    """
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)

    return np.divide(
        num,
        den,
        out=np.full(
            np.broadcast_shapes(num.shape, den.shape),
            np.nan, dtype=float,
        ),
        where=den != 0,
    )


def with_metrics(frame):
    result = frame.copy()

    result["cpm_vnd"] = 1000 * safe_divide(
        result["spend_vnd"], result["impressions"]
    )
    result["ctr"] = safe_divide(
        result["clicks"], result["impressions"]
    )
    result["cpc_vnd"] = safe_divide(
        result["spend_vnd"], result["clicks"]
    )

    return result


per_cell = with_metrics(df)

assert np.isclose(
    per_cell.loc[
        per_cell["week_start"].eq("2026-10-19")
        & per_cell["channel"].eq("display_ads")
        & per_cell["device"].eq("mobile"),
        "cpc_vnd",
    ].iloc[0],
    18000000/2700,
)
~~~

Nếu môi trường NumPy cũ không hỗ trợ `np.broadcast_shapes`, có thể dùng `np.broadcast_arrays` để căn shape. Các khối trong bài dùng các vector một chiều cùng chiều dài, nên phép chia an toàn không đòi broadcast phức tạp.

**Không dựa vào việc `0/0` trả NaN từ runtime như một quy tắc nghiệp vụ**: cần explicitly trả NA/NULL, và theo dõi bao nhiêu cell không có click/impression.

## 19. Tổng hợp lại từ số gốc bằng pandas

~~~python
MEASURES = [
    "impressions", "clicks", "spend_vnd",
]


def aggregate_metrics(frame, by):
    by = list(by)

    if by:
        base = (
            frame.groupby(by, dropna=False, as_index=False)
            [MEASURES]
            .sum()
        )
    else:
        base = pd.DataFrame([
            frame[MEASURES].sum().to_dict()
        ])

    return with_metrics(base)


weekly = aggregate_metrics(
    df, ["week_start"]
).sort_values("week_start").reset_index(drop=True)

by_channel = aggregate_metrics(df, ["channel"])
by_device = aggregate_metrics(df, ["device"])
by_cell_week = aggregate_metrics(
    df, ["week_start", "channel", "device"]
)

total = aggregate_metrics(df, [])

assert weekly[MEASURES].sum().to_dict() == (
    total.loc[0, MEASURES].to_dict()
)

assert np.isclose(
    total.loc[0, "cpm_vnd"],
    152510000/3170000*1000,
)
assert np.isclose(
    total.loc[0, "ctr"],
    45430/3170000,
)
assert np.isclose(
    total.loc[0, "cpc_vnd"],
    152510000/45430,
)

expected_by_week = [
    [750000, 11700, 32000000],
    [780000, 12260, 33560000],
    [820000, 10710, 43400000],
    [820000, 10760, 43550000],
]

assert weekly[MEASURES].values.tolist() == expected_by_week

print(weekly.to_string(index=False))
print(by_channel.to_string(index=False))
~~~

### 19.1. Kiểm identity ở mức từng hàng và tổng

~~~python
positive = (
    per_cell["impressions"].gt(0)
    & per_cell["clicks"].gt(0)
)

computed_cpc = (
    per_cell.loc[positive, "cpm_vnd"]
    / (1000*per_cell.loc[positive, "ctr"])
)

assert np.allclose(
    computed_cpc,
    per_cell.loc[positive, "cpc_vnd"],
)

weekly_identity = (
    weekly["cpm_vnd"]
    / (1000 * weekly["ctr"])
)

assert np.allclose(
    weekly_identity,
    weekly["cpc_vnd"],
)

print("CPM/CTR identity checks passed.")
~~~

Nếu identity **không khớp**, có thể:

- Trộn CTR % và CTR ratio.
- Lấy tổng từ **các ngày/timezones khác** nhau.
- Dùng clicks/unique clicks/landing clicks khác phạm vi.
- Dùng spend có VAT/adjustment khác.
- Trung bình tỷ lệ thay vì gộp số gốc.
- Dùng metric từ một nguồn đã filter invalid clicks nhưng nguồn còn lại chưa.

**Identity khớp là điều kiện kiểm số học, không chứng nhận source truth đúng.** Nếu cả impressions, clicks, spend đều được ghi sai nhưng có nhất quán, công thức vẫn khớp.

## 20. Tìm tuần bật cảnh báo trong bảng mô phỏng

~~~python
for metric in ["cpm_vnd", "cpc_vnd", "ctr"]:
    weekly[f"{metric}_wow_pct"] = (
        weekly[metric].pct_change()*100
    )

weekly["ctr_wow_pp"] = (
    weekly["ctr"].diff()*100
)

weekly["week_label"] = (
    weekly["week_start"].dt.strftime("%Y-%m-%d")
)

w3 = weekly.loc[
    weekly["week_label"].eq("2026-10-19")
].iloc[0]

assert np.isclose(
    w3["cpm_vnd_wow_pct"], 23.0122968691
)
assert np.isclose(
    w3["cpc_vnd_wow_pct"], 48.0364891288
)
assert np.isclose(
    w3["ctr_wow_pct"], -16.9040703458
)
assert np.isclose(
    w3["ctr_wow_pp"], -0.2656973108
)

print(weekly[[
    "week_label",
    "impressions", "clicks", "spend_vnd",
    "cpm_vnd", "ctr", "cpc_vnd",
    "cpm_vnd_wow_pct",
    "ctr_wow_pct", "ctr_wow_pp",
    "cpc_vnd_wow_pct",
]].to_string(index=False))
~~~

**Cảnh báo thăm dò, không phải kiểm định thống kê:** có thể dùng tuần đạt đồng thời `cpm_vnd_wow_pct > 20` và `ctr_wow_pct < -10` làm danh sách cần xem.

~~~python
weekly["needs_investigation"] = (
    weekly["cpm_vnd_wow_pct"].gt(20)
    & weekly["ctr_wow_pct"].lt(-10)
)

flagged = weekly.loc[
    weekly["needs_investigation"],
    "week_label",
].tolist()

assert flagged == ["2026-10-19"]
print("Weeks flagged for investigation:", flagged)
~~~

Cảnh báo nhận đúng W3 vì **ngưỡng được chọn để giảng giải**, không phải đã được đánh giá false-positive/false-negative ở dữ liệu thật. Không dùng rule này làm trigger giảm ngân sách tự động.

## 21. Phân rã within và mix với pandas

### 21.1. Giữ cùng bốn cell giữa hai tuần

~~~python
KEYS = ["channel", "device"]

w2_cells = (
    per_cell.loc[
        per_cell["week_start"].eq("2026-10-12")
    ]
    .set_index(KEYS)
    .sort_index()
)

w3_cells = (
    per_cell.loc[
        per_cell["week_start"].eq("2026-10-19")
    ]
    .set_index(KEYS)
    .sort_index()
)

assert w2_cells.index.equals(w3_cells.index)
assert len(w2_cells) == len(w3_cells) == 4

weights2 = (
    w2_cells["impressions"]
    / w2_cells["impressions"].sum()
)

weights3 = (
    w3_cells["impressions"]
    / w3_cells["impressions"].sum()
)

assert np.isclose(weights2.sum(), 1)
assert np.isclose(weights3.sum(), 1)
~~~

Nếu một cell **chỉ xuất hiện ở W3** mà không có ở W2, không được tự “gán CPM=0” để áp công thức. Cần định nghĩa cách xử lý entry/exit cell, gộp level/biến weight, hoặc báo một thành phần mới riêng. Đề bài có bốn cell giống nhau cả hai tuần.

### 21.2. Phân rã CPM

~~~python
cpm_within = (
    weights2 * (
        w3_cells["cpm_vnd"]
        - w2_cells["cpm_vnd"]
    )
).sum()

cpm_mix = (
    (weights3-weights2)
    * w3_cells["cpm_vnd"]
).sum()

w2_total = weekly.loc[
    weekly["week_label"].eq("2026-10-12")
].iloc[0]

w3_total = weekly.loc[
    weekly["week_label"].eq("2026-10-19")
].iloc[0]

cpm_total_change = (
    w3_total["cpm_vnd"] - w2_total["cpm_vnd"]
)

assert np.isclose(cpm_within, 10435.8974359)
assert np.isclose(cpm_mix, -534.70919325)
assert np.isclose(
    cpm_within+cpm_mix,
    cpm_total_change,
)

print("CPM within:", cpm_within)
print("CPM mix:", cpm_mix)
print("CPM overall delta:", cpm_total_change)
~~~

### 21.3. Phân rã CTR

~~~python
ctr_within = (
    weights2 * (
        w3_cells["ctr"]
        - w2_cells["ctr"]
    )
).sum()

ctr_mix = (
    (weights3-weights2)
    * w3_cells["ctr"]
).sum()

ctr_total_change = (
    w3_total["ctr"] - w2_total["ctr"]
)

assert np.isclose(100*ctr_within, -0.2320512821)
assert np.isclose(100*ctr_mix, -0.0336460288)
assert np.isclose(
    ctr_within+ctr_mix,
    ctr_total_change,
)

print("CTR within (pp):", 100*ctr_within)
print("CTR mix (pp):", 100*ctr_mix)
print("CTR total delta (pp):", 100*ctr_total_change)
~~~

**Đừng cộng chênh CPM với chênh CTR theo đơn vị VND**; chúng có **đơn vị khác nhau**. Để giải thích CPC tổng, dùng **log-ratio decomposition** mục 8 hoặc giữ ba chỉ số song song.

### 21.4. Phân rã CPC theo log-ratio

~~~python
cpm_ratio = (
    w3_total["cpm_vnd"] / w2_total["cpm_vnd"]
)
ctr_ratio = (
    w3_total["ctr"] / w2_total["ctr"]
)
cpc_ratio = (
    w3_total["cpc_vnd"] / w2_total["cpc_vnd"]
)

log_cpm = np.log(cpm_ratio)
log_ctr_term = -np.log(ctr_ratio)
log_cpc = np.log(cpc_ratio)

assert np.isclose(
    log_cpm+log_ctr_term, log_cpc
)
assert np.isclose(log_cpm, .20711413893)
assert np.isclose(log_ctr_term, .18517446662)

print("log contribution CPM:", log_cpm)
print("log contribution of CTR decline:", log_ctr_term)
print("log CPC change:", log_cpc)
~~~

Kết quả diễn giải vẫn là: **CPM lên, CTR xuống, CPC tăng mạnh; mix chỉ là một phần**. Chưa thể chỉ đích danh creative, đấu giá hay audience là nguyên nhân từ các phép tính này.

## 22. Vẽ biến động theo tuần cho đúng trục và đúng đơn vị

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(8.4, 4.7))

ax.plot(
    weekly["week_label"],
    weekly["cpm_vnd"],
    marker="o",
    label="CPM (VND/1.000 impressions)",
)
ax.set_xlabel("Tuần bắt đầu (giờ Việt Nam)")
ax.set_ylabel("CPM (VND/1.000 impressions)")
ax.set_title(
    "Giá hiển thị đo được tăng tại W3 — dữ liệu mô phỏng"
)
ax.grid(axis="y", alpha=0.25)

for x, y in zip(
    weekly["week_label"], weekly["cpm_vnd"]
):
    ax.annotate(
        f"{y:,.0f}",
        (x, y),
        xytext=(0, 8),
        textcoords="offset points",
        ha="center",
    )

plt.tight_layout()
plt.show()
~~~

### 22.1. Không ghép CPM (VND) và CTR (%) trên cùng trục mà không chú thích

Nếu vẽ CPM và CTR trên **hai trục Y**, người xem có thể tưởng hai đường “giao nhau” là tương quan vật lý có ý nghĩa. Nên ưu tiên **hai hình riêng**, hoặc một bảng đồng thời W2/W3 với **đơn vị rõ ràng**.

~~~python
fig, ax = plt.subplots(figsize=(8.4, 4.7))

ax.plot(
    weekly["week_label"],
    100*weekly["ctr"],
    marker="o",
)
ax.set_xlabel("Tuần bắt đầu")
ax.set_ylabel("CTR (% clicks / impressions)")
ax.set_title(
    "CTR giảm từ W2 sang W3 — dữ liệu mô phỏng"
)
ax.grid(axis="y", alpha=0.25)

plt.tight_layout()
plt.show()
~~~

### 22.2. Kiểm click và impression volume cạnh tỷ lệ

Một CTR tăng từ 1% lên 2% trên **100 impressions** có độ tin cậy rất khác tăng từ 1% lên 2% trên **một triệu impressions**. Bảng báo cáo nên hiển thị n nguyên liệu và coverage bên cạnh đường rate. Với mẫu lặp theo user/campaign, các standard errors ngây thơ theo impressions có thể quá hẹp; không tự gắn CI chỉ từ n impressions khi thiếu đơn vị độc lập thích hợp.

## 23. SQL minh họa: tính đúng CPM/CPC/CTR từ số gốc

Giả sử có bảng tổng hợp **giả định** `analytics.ad_delivery_weekly` gồm đúng một hàng trên `(week_start, channel, device, campaign_id)`, có ba số gốc `impressions`, `clicks`, `spend_vnd`. Không giả định đây là tên bảng thực của tổ chức.

**Điều kiện sử dụng:** dữ liệu đã được xác thực cùng định nghĩa metric, loại internal/test traffic, đúng timezone, đã xử lý cost adjustment và không double count các dòng campaign. SQL dùng cú pháp **PostgreSQL**; nếu hệ quản trị khác cần chỉnh phần DATE/INTERVAL/FILTER.

### 23.1. Tổng hợp theo tuần rồi mới chia

~~~sql
WITH week_base AS (
    SELECT
        week_start::date AS week_start,
        SUM(impressions)::numeric AS impressions,
        SUM(clicks)::numeric AS clicks,
        SUM(spend_vnd)::numeric AS spend_vnd
    FROM analytics.ad_delivery_weekly
    WHERE week_start >= DATE '2026-10-05'
      AND week_start < DATE '2026-11-02'
      AND channel IN ('search_ads', 'display_ads')
      AND device IN ('mobile', 'desktop')
    GROUP BY week_start::date
)
SELECT
    week_start,
    impressions,
    clicks,
    spend_vnd,

    1000 * spend_vnd
        / NULLIF(impressions, 0) AS cpm_vnd,

    clicks
        / NULLIF(impressions, 0) AS ctr_ratio,

    spend_vnd
        / NULLIF(clicks, 0) AS cpc_vnd
FROM week_base
ORDER BY week_start;
~~~

Trong SQL:

- `NULLIF(impressions,0)`, `NULLIF(clicks,0)` làm metric **NULL** khi không có mẫu số.
- Cast `::numeric` tránh integer division.
- CTR trong cột `ctr_ratio` là số **0..1**, không phải phần trăm. Hiển thị dạng % ở dashboard.
- `SUM(spend_vnd)` trước khi chia, không trung bình các CPM/CPC đã tính.
- Nếu một tuần không có hàng nào, query **không tự sinh tuần đó**. Cần calendar spine riêng, rồi phân biệt **zero delivery đã xác nhận** với **missing data**.

### 23.2. Xem kênh × thiết bị và so tuần trước

~~~sql
WITH cell_base AS (
    SELECT
        week_start::date AS week_start,
        channel,
        device,
        SUM(impressions)::numeric AS impressions,
        SUM(clicks)::numeric AS clicks,
        SUM(spend_vnd)::numeric AS spend_vnd
    FROM analytics.ad_delivery_weekly
    WHERE week_start >= DATE '2026-10-05'
      AND week_start < DATE '2026-11-02'
      AND channel IN ('search_ads', 'display_ads')
      AND device IN ('mobile', 'desktop')
    GROUP BY 1, 2, 3
),
cell_rates AS (
    SELECT
        *,
        1000 * spend_vnd
            / NULLIF(impressions, 0) AS cpm_vnd,
        clicks
            / NULLIF(impressions, 0) AS ctr_ratio,
        spend_vnd
            / NULLIF(clicks, 0) AS cpc_vnd
    FROM cell_base
),
comparisons AS (
    SELECT
        *,
        LAG(cpm_vnd) OVER (
            PARTITION BY channel, device
            ORDER BY week_start
        ) AS prev_cpm_vnd,

        LAG(ctr_ratio) OVER (
            PARTITION BY channel, device
            ORDER BY week_start
        ) AS prev_ctr_ratio,

        LAG(cpc_vnd) OVER (
            PARTITION BY channel, device
            ORDER BY week_start
        ) AS prev_cpc_vnd
    FROM cell_rates
)
SELECT
    week_start,
    channel,
    device,
    impressions,
    clicks,
    spend_vnd,
    cpm_vnd,
    100 * ctr_ratio AS ctr_percent,
    cpc_vnd,

    100 * (
        cpm_vnd / NULLIF(prev_cpm_vnd, 0) - 1
    ) AS cpm_wow_percent,

    100 * (
        ctr_ratio - prev_ctr_ratio
    ) AS ctr_wow_pp,

    100 * (
        cpc_vnd / NULLIF(prev_cpc_vnd, 0) - 1
    ) AS cpc_wow_percent
FROM comparisons
ORDER BY week_start, channel, device;
~~~

**Chú ý:** `LAG` so với **hàng trước quan sát được**; nếu thiếu một tuần, “prev” có thể là **hai tuần trước** chứ không phải WoW thật. Trong production, dựng **calendar spine** cho mọi week×channel×device, kiểm completeness, gắn flag khoảng cách 7 ngày và chỉ tính WoW khi hai tuần liên tiếp có dữ liệu đầy đủ.

### 23.3. SQL không xác minh nhân quả hoặc metric semantic

Một truy vấn trả số đúng **không** chứng minh:

- Platform đã tính click cùng quy tắc qua các tuần.
- Spend gồm hay loại VAT đúng contract.
- Clicks đến từ cùng campaign/source.
- Có hoặc không có bots/invalid clicks.
- Impression đo ở cùng loại placement/viewability.
- Một creative đã gây ra biến động CPC.

SQL là **công cụ tái lập metric**, không thay thế data QA, thí nghiệm hay luận cứ nhân quả.

## 24. Thực hành thêm: các bộ dữ liệu lỗi phải xử lý rõ

### 24.1. Khác 0 và thiếu dữ liệu

~~~python
cases = pd.DataFrame([
    # Đã hiển thị, nhưng không click.
    ("no_clicks",     10000,    0, 300000),
    # Không có delivery và không spend.
    ("no_delivery",       0,    0,      0),
    # Spend dương nhưng thiếu impressions.
    ("spend_no_imp",      0,    0,  50000),
    # Clicks > 0 khi không có impressions:
    # nếu cùng metric contract thì bất thường.
    ("click_no_imp",      0,   10, 100000),
], columns=[
    "case", "impressions", "clicks", "spend_vnd",
])

case_metrics = with_metrics(cases)

a = case_metrics.set_index("case")

assert a.loc["no_clicks", "ctr"] == 0
assert np.isnan(
    a.loc["no_clicks", "cpc_vnd"]
)
assert np.isnan(
    a.loc["no_delivery", "cpm_vnd"]
)
assert np.isnan(
    a.loc["spend_no_imp", "cpm_vnd"]
)
assert np.isnan(
    a.loc["click_no_imp", "ctr"]
)

print(case_metrics.to_string(index=False))
~~~

Ở trường hợp `click_no_imp`, công thức `spend/clicks` vẫn cho một CPC số học, nhưng **không được báo như một cell hợp lệ** nếu click và impression lẽ ra cùng contract: cần **quarantine metric inconsistency**. Đừng chỉ “chữa lỗi” bằng cách thêm impression giả hoặc làm clip số click.

### 24.2. Spend âm do điều chỉnh hóa đơn?

Trong báo cáo production, có thể có **refund/credit/cost adjustment** tạo spend âm theo ngày hạch toán; không nên tùy tiện `abs(spend)` hoặc thay số âm bằng 0. Cần:

1. Biết source-of-truth và account currency.
2. Phân biệt **delivery spend** và **invoice adjustment**.
3. Gán khoản điều chỉnh vào đúng mục tiêu metric/policy.
4. Báo riêng chi phí gộp/trước điều chỉnh và chi phí ròng khi phù hợp.
5. Giải thích tuần nào bị thay đổi sau reconciliation.

Bộ dữ liệu mô phỏng có spend không âm để dạy công thức cơ bản. Khi gặp số âm thật, không áp nguyên xi validation `spend_vnd >= 0` để xóa dữ liệu mà không có nghiệp vụ hỗ trợ.

## 25. Data QA: những lỗi tạo “điểm gãy” giả

| Vùng kiểm tra | Dấu hiệu | Cách xác minh |
|---|---|---|
| **Currency** | CPM tăng theo tỉ lệ đổi tiền | Account currency/FX và conversion version |
| **Tax/VAT** | Spend tăng đồng loạt mọi cell | Cost before/after tax, finance reconciliation |
| **Credits/refunds** | Spike âm/dương theo ngày hóa đơn | Billing adjustment ledger |
| **Timezone** | Ngày giao thoa gây hụt/đội chi phí | UTC ↔ local và delivery vs billing date |
| **Attribution/click type** | CTR/CPC nhảy, CPM ít đổi | Link clicks vs all clicks, source schema |
| **Invalid traffic** | Click count điều chỉnh lớn sau kỳ | Fraud filtering, click validation |
| **Dedup** | Impression/click tăng đột biến | Idempotency key, platform report vs ingest |
| **Partial day/week** | Impressions nhỏ, CPC rất bất ổn | Data freshness và watermark |
| **Missing partitions** | Spend ghi nhưng impressions=0 | ETL job status, audit tables |
| **Campaign mapping** | Channel mix đổi mạnh | Campaign/ad group IDs và mapping SCD |
| **Placement changes** | CPM/CTR đổi riêng một inventory | Ad placement report, device/format |
| **Creative tracking** | Lệch quanh deploy creative ID | Change history, SDK/web redirect |
| **Campaign overlap** | Một campaign bị đếm hai nguồn | Source-of-truth + dedup và reconciliation |
| **Reach/identity** | Impressions có nhưng unique reach nhảy | Reach definition/identity model version |

### 25.1. Một bộ reconciliation tối thiểu

Kiểm:

- Tổng spend theo campaign/day đối chiếu account-platform report.
- Tổng impressions/clicks đối chiếu cùng source và cùng time window.
- Số campaign/ad group active, mapping thành channel/placement/device.
- Không có bản ghi trùng theo grain đã cam kết.
- Metrics không âm hoặc có giải thích adjustment hợp lệ.
- `impressions=0 & spend>0`, `clicks>impressions` theo contract.
- Cửa sổ click/spend có cùng timezone và export timestamp.
- Thời điểm mọi tuần đã **settled**; không so kỳ mới chưa hoàn thiện với kỳ cũ.
- Tất cả campaign có cùng mục tiêu? Nếu khác, phân tầng thay vì gộp sai.
- Tiêu chí **minimum volume** để tránh đọc biến động lớn trên vài clicks.

**Data QA tốt là điều kiện để thấy biến động có thật**, không nhất thiết chứng minh vì sao biến động xảy ra.

## 26. Phân tích cấp sâu hơn: campaign, creative, placement và keyword

Tầng kênh × thiết bị là điểm bắt đầu, không phải điểm kết thúc.

Một **drill-down plan**:

| Cấp cắt | Câu hỏi phân tích | Rủi ro khi cắt quá nhỏ |
|---|---|---|
| Channel | Search vs Display thay đổi thế nào? | Hai channel khác mục tiêu/format |
| Device | Mobile vs Desktop có đồng biến? | Device attribution và click semantics |
| Campaign | Một campaign nào kéo chi phí? | Budget/goal khác, campaign mới |
| Ad set / audience | Audience hẹp/targeting mới? | Có thể chọn segment hậu nghiệm |
| Placement | Ad inventory nào thay CPM/CTR? | Reach, viewability/format khác |
| Creative ID | CTR theo tuổi creative? | Có thể nhầm chọn creative tốt từ data snooping |
| Keyword/query class | Search intent có đổi? | Khác loại truy vấn, privacy/search terms limits |
| Region/time of day | Mùa vụ/thời điểm nào? | Cell nhỏ, multiple comparisons |
| Platform/OS | Click redirect/landing quality? | SDK logging hay browser blocking |

### 26.1. Không kết luận từ phân khúc có 10 clicks

Giả sử một ad set có 20 impressions tuần trước và 40 tuần này, clicks từ 1 lên 2. CTR đều 5%. Chỉ một thay đổi click nữa làm CTR biến động rất lớn. Vì vậy khi tạo danh sách “CPC tăng mạnh nhất”, nên có **minimum counts**, kèm n và kiểm multiple comparisons, chứ không chỉ xếp hạng theo % chênh lệch.

### 26.2. Phân biệt slice để chẩn đoán và quyết định thay đổi

Một ad group có CTR giảm mạnh là **nơi cần xem log/change history**. Chưa chắc là nơi nên cắt ngân sách, vì:

- Nó có thể tạo khách đặt thuê có giá trị cao.
- Số impressions tăng vì system đang ưu tiên inventory có cơ hội conversion tốt.
- CPC tăng nhưng CPA/CAC được giữ ổn hoặc tốt hơn.
- Thay đổi bid có thể tác động volume, CTR, CPM đồng thời.
- Gỡ một ad group có thể chuyển demand sang ad group khác, khiến tổng hiệu quả thay đổi.

**Từ dashboard sang quyết định cần xem thêm kết quả kinh doanh và tác động biên**, không chỉ kết quả quảng cáo trung bình trong quá khứ.

## 27. Phân biệt change point, confounding và nguyên nhân

### 27.1. Quan sát không có đối chứng

Nếu W3 trùng lúc đội marketing đổi creative, tăng bid và thay audience, ba thay đổi này diễn ra đồng thời. CPM/CTR/CPC nhảy không đủ để **gán phần trăm nguyên nhân cho creative** hoặc cho bid.

Ngay cả khi chỉ thay creative đúng 19/10, vẫn có thể trùng với:

- Auction competition của đối thủ.
- Nhu cầu thị trường theo mùa.
- Placement mix do nền tảng tự tối ưu.
- Khả năng mua impressions vào giờ khác.
- Công cụ đo click được nâng cấp.

Cần **control**, rollout có thiết kế hoặc experiment để quy kết hiệu quả.

### 27.2. Ví dụ một thí nghiệm creative có căn cứ

Câu hỏi: “Trong một campaign/đối tượng đủ điều kiện tương đương, creative B có tạo **nhiều qualified visits** hơn A với cùng exposure/budget constraints không?”

Thiết kế nên cân nhắc:

1. **Eligibility:** cùng audience, placements hoặc cách randomize đã duyệt.
2. **Randomization:** theo user/auction/geo tùy nền tảng có hỗ trợ và nguy cơ interference; không tự khẳng định impression-level assignment là độc lập.
3. **Variant:** creative A vs B; hạn chế đổi bid/budget/targeting cùng lúc nếu muốn nhận dạng riêng creative.
4. **Primary:** tỷ lệ qualified visit hoặc cost per qualified visit, được định nghĩa trước.
5. **Secondary:** CTR/CPC/CPM và booking conversion trong horizon phù hợp.
6. **Guardrails:** invalid clicks, landing failure, cancellation, complaint, spend exposure.
7. **Power/MDE:** số unit độc lập, biến thiên theo campaign/auction, mức thay đổi đáng quyết định.
8. **Analysis:** ITT/assignment-aware, không chỉ những impressions đã “được phân phối” nếu delivery có thể chịu ảnh hưởng creative.
9. **Mẫu nhỏ/multiple metrics:** quản trị multiplicity và khoảng bất định.
10. **Kết luận:** tác động của **creative assignment trong điều kiện thí nghiệm**, không khái quát tự động sang mọi kênh/đợt đấu giá.

**Không hứa A/B sẽ giải thích toàn bộ W2→W3:** thí nghiệm mới đo tác động của thay đổi được thử trong quần thể/thời kỳ thí nghiệm, không nhất thiết tái tạo toàn bộ nguyên nhân lịch sử.

### 27.3. Nếu không thể randomize

Có thể dùng matched controls, difference-in-differences, interrupted time series hoặc synthetic control khi giả định và dữ liệu hỗ trợ. Cần đặc biệt kiểm **parallel trends, seasonality, thay đổi traffic mix, logging và anticipation**. Một before/after đơn giản thường không đủ.

## 28. Dashboard specification cho hiệu quả kênh

### 28.1. Lớp KPI chính

| KPI | W2 | W3 | Đơn vị và chú thích |
|---|---:|---:|---|
| Spend | 33,56 triệu | 43,40 triệu | VND, đã cùng cost definition |
| Impressions | 780.000 | 820.000 | Lần quảng cáo hiển thị |
| Clicks | 12.260 | 10.710 | Paid link clicks hợp lệ |
| CPM | 43.025,64 | 52.926,83 | VND/1.000 impressions |
| CTR | 1,5718% | 1,3061% | Paid clicks/impressions |
| CPC | 2.737,36 | 4.052,29 | VND/click |
| Cost per unique reach | **Không có** | **Không có** | Cần unique reach; không bịa |
| Cost per confirmed booking | **Không có** | **Không có** | Cần booking outcome được đối soát |

### 28.2. Những thành phần dashboard tiếp theo

- **Trend chart:** CPM và CTR **hai trục hoặc hai hình riêng**, có đơn vị và ngày, nên ưu tiên hai hình.
- **CPC trend:** đánh dấu W3 là **candidate breakpoint**, không tô “chắc chắn do bid”.
- **Weekly raw totals:** spend, impressions, clicks và freshness status.
- **Breakdown:** Search/Display × mobile/desktop, cùng scope.
- **Shift-share:** within/mix CPM/CTR có công thức/đơn vị và ref period.
- **Reach/frequency:** chỉ hiển thị nếu có nguồn unique reach đáng tin.
- **Post-click quality:** landing success, qualified visits, confirmed booking và thời gian chuyển đổi nếu được kết nối hợp lệ.
- **Change log overlay:** creative, bid, budget, audience, placements, campaign launches.
- **Data quality:** settled/unsettled, invalid click adjustments, source mapping và missing partitions.
- **Cảnh báo:** ghi rõ operational thresholds, không lẫn statistical significance.

**Thiết kế chỉ số:** nếu người dùng nhấn một kênh trong dashboard, mọi card CPM/CPC/CTR phải được **tính lại từ số gốc trong đúng filter đó**; không áp một CTR toàn account rồi chia CPM của riêng campaign.

### 28.3. Khung bảng điều tra W2→W3

| Tầng | Phát hiện mô tả | Bằng chứng cần bổ sung | Hành động hiện tại |
|---|---|---|---|
| Toàn hệ thống | CPM +23,01%, CTR −16,90%, CPC +48,04% | Source reconciliation, campaign changes | Mở investigation |
| Search × mobile | CPC 2.000→2.500 | Auction/keyword/creative/position | Phân tích nhỏ hơn |
| Search × desktop | CPC 1.600→2.000 | Ad rank, search term mix | Phân tích nhỏ hơn |
| Display × mobile | CPC 3.750→6.666,67 | Placement/frequency/click quality | Ưu tiên QA & creative review |
| Display × desktop | CPC 4.000→6.250 | Audience, placements, bid changes | Kiểm theo campaign |
| Reach | Chưa có dữ liệu | Unique reach & identity contract | Chưa kết luận |
| Booking | Chưa có dữ liệu | Conversion, attribution và margin | Chưa tối ưu ngân sách chỉ theo CPC |

## 29. Cách viết memo để tránh suy diễn nguyên nhân

> Trong **dữ liệu quảng cáo mô phỏng** theo bốn tuần, **CPM tăng từ 43.025,64 lên 52.926,83 VND/1.000 impressions** giữa W2 và W3 (**+23,01%**). Trong cùng kỳ, **CTR giảm từ 1,5718% xuống 1,3061%** (**−0,2657 điểm phần trăm; −16,90% tương đối**), khiến **CPC tăng từ 2.737,36 lên 4.052,29 VND/click** (**+48,04%**). Cả bốn tổ hợp kênh×thiết bị đều có CPM tăng và CTR giảm, vì vậy biến động không chỉ do thay đổi cơ cấu impressions. Phân rã số học CPM cho thành phần **trong cell +10.435,90 VND** và phần **dịch chuyển cơ cấu −534,71 VND** trên 1.000 impressions. Đây là **một điểm đổi mức mô tả ở W3**, chưa phải bằng chứng về nguyên nhân đấu giá, creative hoặc nhu cầu. Đề xuất đối soát click/spend/impressions theo source, kiểm campaign change log và drill-down theo placement/creative, sau đó đối chiếu chất lượng landing và booking. **Chưa điều chỉnh ngân sách chỉ dựa trên CPC**, vì dữ liệu không gồm unique reach, CPA hay incremental bookings.

Điểm mạnh của memo là nó **tách số liệu thực đo, phân rã số học, giả thuyết và những gì chưa thể kết luận**. Không phát biểu “creative gây CPC tăng 48%” khi chỉ có chuỗi trước–sau.

## 30. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
|---|---|---|
| CPM được gọi cost per 1.000 người | Impressions ≠ unique reach | Ghi rõ impressions, reach cần ID |
| CPC được gọi cost per session | Click không đảm bảo landing tải | Dùng session/qualified visit metric riêng |
| CTR dạng 0,8% nhập là 0,8 ratio | Sai thang 100 lần | Lưu 0,008, chỉ hiển thị 0,8% |
| Tính CPC từ CPM/CTR khác nguồn | Identity không còn bảo đảm | Cùng filter/source/time window |
| Trung bình các CTR row | Mẫu số khác nhau | SUM(clicks)/SUM(impressions) |
| Trung bình CPC theo impressions | CPC cần click weighting | SUM(spend)/SUM(clicks) |
| Trung bình CPM theo click | CPM cần impression weighting | SUM(spend)/SUM(impressions) ×1000 |
| CPC=0 khi clicks=0 | Mẫu số không xác định | NA và giải thích n=0 |
| CTR=0 khi impressions=0 | Không có lượt exposure để tính | NA, kiểm delivery completeness |
| Spend tăng được gọi giá hiển thị tăng | Spend còn phụ thuộc volume | Tách CPM và impressions |
| Clicks tăng = CTR tăng | Impressions có thể tăng hơn | Tính CTR đúng mẫu |
| CPC cao = đấu giá đắt hơn | CTR có thể giảm | Đồng thời đọc CPM/CTR |
| CPC +48% = CPM +23% + CTR giảm 17% | Cộng phần trăm thô sai | Ratio/log decomposition |
| CTR giảm 16,9 **pp** | Nhầm relative vs pp | Ghi −0,2657 pp / −16,90% |
| CPM tổng đổi = CPM mọi campaign đổi | Mix có thể khác | Within/mix decomposition |
| Avg CTR Search/Display rồi gọi CTR total | Placement weights rất khác | Weighted bởi impressions |
| Giá CPM W3 cao = platform đổi thuật toán | Cần kiểm changelog/control | Data QA/experiment |
| Search CTR cao => đáng dồn budget | Search intent/formats khác | Post-click outcomes và incrementality |
| Display CPC cao => dừng ngay | Có thể downstream tốt | CPA, margin, volume/guardrails |
| Unique reach cộng giữa kênh | Người xem trùng | Dedup theo nguồn đáng tin |
| Frequency suy từ CTR | Hai đại lượng khác định nghĩa | Reach và impressions riêng |
| Four weekly points => structural break | Quá ít baseline/seasonality | Daily/longer history và validation |
| LAG tuần trước khi thiếu tuần | Có thể cách hai tuần | Calendar spine, gap check |
| Scan nhiều campaign, lấy top spike làm nguyên nhân | Selection/multiplicity | Minimum n và validation |
| Impressions là quan sát IID chắc chắn | Same user/ad repeated | Thiết kế cluster/time |
| Spend đã hoàn VAT đổi so với tuần khác | Bề mặt tăng do accounting | Finance reconciliation |
| Click type đổi nhưng giữ tên cũ | CTR và CPC mất comparability | Metric contract/version |
| Missing day được hiểu 0 delivery | Có thể ETL outage | Data completeness watermark |
| Chạy hai creative nhưng bid khác nhau | Không nhận dạng riêng creative | Randomization/controls rõ |
| Cắt ngân sách theo một tuần CPC | Chưa biết incrementality | Theo dõi chất lượng, thử nghiệm |
| Tăng bid 10% dự báo clicks tăng tuyến tính | Auction/supply có nonlinearity | Experiment/response curve |
| Dashboard hiển thị mỗi % không có n | Đọc sai magnitude và confidence | Số gốc, source, window bên cạnh |

## 31. Bài tập thực hành

### Đề bài

Tất cả dữ kiện thuộc **bộ mô phỏng 16 hàng** mục 5, ngoại trừ khi câu hỏi nói rõ là **tình huống riêng**. Không cộng các tình huống độc lập. Mọi phép tính cần ghi **tử số, mẫu số và đơn vị**.

1. Viết ba công thức CPM, CPC, CTR với spend VND, impressions và clicks; nêu khi mẫu số bằng 0.
2. Giải thích vì sao CPM không phải cost per 1.000 unique people.
3. Với **400.000 impressions, 3.200 clicks, 12.000.000 VND**, tính CPM, CTR và CPC.
4. Cùng dữ kiện câu 3, nếu unique reach là 100.000 người thì frequency và cost per 1.000 unique reach bằng bao nhiêu? Đây là một tình huống riêng.
5. Vì sao CTR 0,8% phải được đưa vào công thức dưới dạng 0,008?
6. Chứng minh \(CPC=CPM/(1000\times CTR)\).
7. Tính CPM/CTR/CPC của W2/search_ads/mobile.
8. Tính CPM/CTR/CPC của W3/display_ads/mobile.
9. W2 toàn account có bao nhiêu impressions, clicks và spend? Tính CPC.
10. W3 toàn account có bao nhiêu impressions, clicks và spend? Tính CPC.
11. Tính CPM W2 và CPM W3, chênh bao nhiêu **VND/1.000 impressions** và bao nhiêu % tương đối?
12. Tính CTR W2 và W3, chênh bao nhiêu **điểm phần trăm** và bao nhiêu % tương đối?
13. Tính CPC tăng tuyệt đối và tương đối từ W2 sang W3.
14. Impressions, clicks và spend tăng/giảm bao nhiêu % tương đối W2→W3?
15. Vì sao spend tăng 29,32% không được gọi toàn bộ là giá quảng cáo tăng?
16. Dùng ratio CPM và CTR để xác minh CPC W3/W2 xấp xỉ 1,480365.
17. Tính log-ratio của CPM, tác động log của CTR và log-ratio CPC W2→W3.
18. Vì sao trung bình đơn giản bốn CTR cell W2 bằng 2,8%, trong khi CTR W2 thực chỉ 1,5718%?
19. Trọng số nào đúng khi gộp CPM, CTR và CPC theo cell?
20. W2 Search có bao nhiêu impressions/clicks/spend? Tính CPC Search.
21. W3 Display có bao nhiêu impressions/clicks/spend? Tính CPC Display.
22. Trong bốn cell W2→W3, có cell nào **CPM giảm** hoặc **CTR tăng** không?
23. Tính impression share của W2/display_mobile và W3/display_mobile.
24. Viết công thức phân rã CPM trong cell và mix khi dùng trọng số W2 + rate W3.
25. Kết quả within/mix của CPM là bao nhiêu, có khớp chênh CPM tổng không?
26. Kết quả within/mix của CTR tính theo **pp** là bao nhiêu?
27. Nếu thay cách phân bổ cross-term, vì sao hai thành phần có thể khác mà tổng vẫn khớp?
28. Nếu `clicks=0`, `impressions=5.000`, `spend=200.000`, báo CPM/CTR/CPC thế nào?
29. Nếu có clicks>0 nhưng impressions=0, nên tự sửa impressions thành clicks không?
30. Vì sao `AVG(CPC)` trên các campaign không đúng CPC tổng?
31. Bốn điểm tuần đủ để khẳng định một structural break tại 19/10 không? Cần kiểm gì thêm?
32. Nêu ba cách có thể khiến CPM tăng **không do creative** và ba cách có thể khiến CTR giảm.
33. Nêu hai phép QA có thể phát hiện “điểm gãy” giả do tiền và nguồn event.
34. Một campaign CPC 4.000 VND và 100 confirmed bookings/1.000 clicks; campaign khác CPC 2.000 và 20 bookings/1.000 clicks. Nếu giả sử attribution cùng điều kiện, chiến dịch nào có cost per confirmed booking thấp hơn?
35. Vì sao cost per booking theo attribution vẫn không tự là **cost per incremental booking**?
36. Thiết kế một A/B kiểm creative: unit, treatment, primary, guardrails và cách tránh post-treatment selection.
37. Viết một dashboard spec gồm tối thiểu năm KPI/bảng/đồ thị và giới hạn của dữ liệu chính.
38. Viết memo 6–8 câu: điểm biến động W3, CPM/CTR/CPC, within/mix, điều chưa biết và hành động chẩn đoán.

## 32. Gợi ý tự đối chiếu và đáp án

1. \(CPM=1000S/I\) khi \(I>0\); \(CTR=C/I\) khi \(I>0\); \(CPC=S/C\) khi \(C>0\). Nếu mẫu số =0, báo **NA**, không tự điền 0.
2. Một người có thể thấy nhiều impressions; CPM tính theo số lần hiển thị, còn unique reach cần ID/ước lượng riêng và dedup.
3. CPM **30.000 VND/1.000**, CTR \(3200/400000=0,8\%\), CPC **3.750 VND/click**.
4. Frequency \(400000/100000=4\); cost per 1k unique reach \(12\,000\,000/100000×1000=120000\) VND.
5. Vì 0,8% nghĩa là \(0.8/100=0.008\), tránh lệch mẫu số 100 lần.
6. \(CPM/(1000CTR)=(1000S/I)/(1000C/I)=S/C=CPC\).
7. W2/Search/mobile: CPM **84.000**, CTR **4,2%**, CPC **2.000 VND**.
8. W3/Display/mobile: CPM **40.000**, CTR **0,6%**, CPC **6.666,67 VND**.
9. W2 **780.000 impressions**, **12.260 clicks**, **33.560.000 VND**; CPC ≈ **2.737,36 VND**.
10. W3 **820.000 impressions**, **10.710 clicks**, **43.400.000 VND**; CPC ≈ **4.052,29 VND**.
11. CPM W2 ≈ **43.025,64**, W3 ≈ **52.926,83**, chênh **+9.901,19 VND/1.000** (**+23,01%**).
12. CTR W2 ≈ **1,5718%**, W3 ≈ **1,3061%**; chênh **−0,2657 pp** (**−16,90% tương đối**).
13. CPC W2≈2.737,36, W3≈4.052,29; chênh **+1.314,93 VND** và **+48,04%**.
14. Impressions **+5,13%**, clicks **−12,64%**, spend **+29,32%**.
15. Spend bằng \(CPM×I/1000\); ở đây cả lượng impressions và đơn giá CPM đều tăng.
16. \(CPM_3/CPM_2≈1,23012\), \(CTR_3/CTR_2≈0,830959\); chia cho nhau ≈ **1,480365**.
17. \(\Delta\ln CPM≈+0,207114\); \(-\Delta\ln CTR≈+0,185174\); \(\Delta\ln CPC≈+0,392289\).
18. Avg bốn rate \((4,2+5,2+0,8+1,0)/4=2,8\%\) cho bốn cell bằng trọng số; thực tế Display có nhiều impressions hơn, nên tỷ lệ gộp là **12.260/780.000≈1,5718%**.
19. CPM và CTR **trọng số impressions**; CPC **trọng số clicks**; tốt nhất sum số gốc rồi chia.
20. Search W2 **150.000 imps**, **6.800 clicks**, **12.560.000 VND**; CPC ≈ **1.847,06 VND**.
21. Display W3 **670.000 imps**, **4.460 clicks**, **29.000.000 VND**; CPC ≈ **6.502,24 VND**.
22. **Không.** CPM tăng và CTR giảm trong cả bốn cell.
23. W2 display/mobile \(420000/780000≈53,85\%\); W3 \(450000/820000≈54,88\%\).
24. \(\Delta CPM=\sum_gw_{g,2}(CPM_{g,3}-CPM_{g,2})+\sum_g(w_{g,3}-w_{g,2})CPM_{g,3}\).
25. Within **+10.435,90**, mix **−534,71 VND/1.000**, tổng **+9.901,19** khớp chênh CPM gộp.
26. CTR within **−0,2321 pp**, mix **−0,0336 pp**, tổng **−0,2657 pp**.
27. Vì cross-term giữa weight và rate được phân bổ theo quy ước; các cách phân rã cộng lại vẫn ra cùng thay đổi tổng.
28. CPM \(200000/5000×1000=\boxed{40\,000}\); CTR **0%**; CPC **NA**, không phải 0.
29. **Không.** Cần điều tra schema/click type/dedupe và đưa cell vào QA; chỉnh sửa giả làm sai dữ liệu nguồn.
30. CPC tổng phụ thuộc **click volume**: \(SUM(spend)/SUM(clicks)\), không phải trung bình unweighted CPC từng campaign.
31. **Không.** Cần nhiều ngày/tuần hơn, kiểm seasonality, change history, data completeness, uncertainty, autocorrelation và điều chỉnh khi chọn breakpoint hậu nghiệm.
32. CPM: auction competition, bid strategy, targeting/placement mix (hoặc tax/currency). CTR: creative fatigue, intent mismatch, placement changes (hoặc click instrumentation).
33. Kiểm currency/VAT/billing adjustments qua tuần; kiểm click definition/source/timezone hoặc invalid-click filtering/version.
34. CPC4.000×1.000 =4 triệu VND/100 booking = **40.000 VND/booking**, thấp hơn campaign CPC2.000×1.000=2 triệu VND/20 booking = **100.000 VND/booking**.
35. Attribution chỉ gắn outcome theo quy tắc, người dùng có thể vẫn đặt thuê khi không chạy quảng cáo; cần holdout/lift study cho incremental effect.
36. Ví dụ randomize creative A/B theo user/auction phù hợp, cố định bidding/targeting nếu muốn isolate creative. Primary qualified visits/eligible assignment; guardrails invalid clicks, landing errors, booking quality. ITT theo assignment, không chỉ xem người đã click.
37. Ví dụ: spend, impressions, clicks, CPM, CTR, CPC theo tuần; kênh×thiết bị; within/mix; QA/changelog; post-click nếu có. Reach/booking chưa có nên ghi **NA/not available**, không bịa.
38. Ví dụ: “Từ **W2 sang W3** trong bộ quảng cáo giả định, spend tăng **29,32%**, impressions tăng **5,13%** nhưng clicks giảm **12,64%**. CPM tăng **43.025,64→52.926,83 VND** (**+23,01%**), còn CTR giảm **1,5718%→1,3061%** (**−0,2657 pp**). Vì vậy CPC tăng **2.737,36→4.052,29 VND** (**+48,04%**). Phân rã CPM cho within-cell **+10.435,90** và mix **−534,71 VND/1.000 impressions**, nên việc tăng CPM trong từng cell là phần chính theo quy ước phân rã. Đây chỉ là điểm đổi mức **mô tả**, không khẳng định creative hay đấu giá gây ra. Cần đối soát cost/click/impression source và kiểm change log theo campaign/placement/creative. Khi có tracking post-click và thiết kế phù hợp, đánh giá thêm qualified visits/booking và thử nghiệm can thiệp; không điều chỉnh ngân sách chỉ từ CPC.”

## 33. Checklist trước khi đưa ra khuyến nghị kênh marketing

- [ ] Phạm vi paid channels/campaigns và mục đích quyết định đã rõ.
- [ ] Dùng cùng kỳ, timezone, source, currency và spend definition.
- [ ] Đã đối soát cost trước/sau VAT, refund, credits và billing adjustments.
- [ ] Định nghĩa click (link/all/outbound/valid) được khóa qua tuần.
- [ ] Định nghĩa impressions (served/viewable) nhất quán.
- [ ] Impressions khác reach; không gọi CPM là cost per unique user.
- [ ] Dùng **SUM(spend), SUM(impressions), SUM(clicks)** làm gốc.
- [ ] CPM, CTR, CPC được tính **sau** khi group/filter.
- [ ] CTR lưu dạng ratio 0..1, hiển thị %; không lẫn 0,8 và 0,008.
- [ ] CPC=CPM/(1000×CTR) được đối soát khi mẫu số dương.
- [ ] Hàng mẫu số 0 được ghi NA/NULL đúng nghĩa, không tự điền 0%.
- [ ] Không xem spend tăng là CPM tăng nếu chưa tách volume.
- [ ] WoW phân biệt **% tương đối** và **điểm phần trăm**.
- [ ] Các tuần so sánh đủ ngày, đủ settle và không có missing partitions.
- [ ] Có calendar spine/gap checks khi dùng LAG.
- [ ] Biến động lớn được so theo campaign×device×placement nếu có.
- [ ] Tổng theo kênh/thiết bị đối chiếu về tổng account.
- [ ] Không dùng trung bình tỷ lệ không trọng số.
- [ ] CPM/CTR weights là impressions, CPC weights là clicks.
- [ ] Đã tách **within-cell và mix** nếu kết luận về biến động gộp.
- [ ] Công thức phân rã, reference week và đơn vị đã được công bố.
- [ ] Không diễn giải decomposition như causal attribution.
- [ ] Có kiểm frequency/unique reach riêng nếu câu hỏi về người được tiếp cận.
- [ ] Không tự suy frequency từ CTR hoặc impressions đơn lẻ.
- [ ] Có campaign/creative/bid/budget/audience change log cho mốc W3.
- [ ] Có kiểm calendar/seasonality, auction changes, click quality.
- [ ] Bốn tuần dữ liệu không bị gọi là statistically proven break.
- [ ] Nếu làm formal change-point, kiểm nhiều breakpoint và autocorrelation.
- [ ] Không coi impressions lặp theo cùng user là IID không có điều kiện.
- [ ] Có minimum n và tránh phóng đại cell nhỏ.
- [ ] Không gọi CTR cao là traffic chắc chắn có chất lượng.
- [ ] Không gọi CPC thấp là CAC/CPA hay incremental CPA tốt.
- [ ] Nếu cần đơn thuê, đã nối dữ liệu booking bằng attribution contract phù hợp.
- [ ] Đã kiểm conversion lag, refund/cancellation và contribution margin.
- [ ] Không đề xuất tăng/giảm ngân sách chỉ từ một chỉ số tỷ lệ.
- [ ] Nếu cần kết luận nguyên nhân, có control/experiment hoặc giả định quasi-experiment.
- [ ] Thử nghiệm nêu rõ randomization, ITT, MDE/power và guardrails.
- [ ] Dashboard hiển thị **tử/mẫu, nguồn, cutoff, đơn vị và freshness**.
- [ ] Mọi số liệu minh họa được ghi **mô phỏng**, không phải KPI thật.
- [ ] Báo cáo tách **quan sát → phân rã số học → giả thuyết → kiểm chứng → khuyến nghị**.

**Ghi nhớ:** để tìm điểm thay đổi trong chi phí quảng cáo, **đừng bắt đầu bằng một CPC cao hay một spend tăng**, mà hãy đối soát nguồn rồi nhìn **CPM, CTR và các mẫu số tạo nên chúng**. CPC tăng có thể là kết quả của **mua hiển thị đắt hơn, tạo ít click hơn trên mỗi impression hoặc thay đổi cơ cấu delivery**. Phân tích theo tuần/kênh/thiết bị và công thức within–mix giúp định vị nơi cần điều tra, nhưng **không tự chứng minh nguyên nhân**. Khi muốn quyết định ngân sách hoặc thay creative, hãy kiểm thêm **chất lượng sau nhấp, hiệu quả có được đơn và một can thiệp được đánh giá phù hợp**. Đó là cách đọc CPM, CPC và CTR để tạo khuyến nghị marketing dựa trên bằng chứng thay vì suy đoán từ một biểu đồ.
