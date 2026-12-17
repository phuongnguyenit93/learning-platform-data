# Phân tích trend, seasonality, cycle và phần dư

Một nền tảng cho thuê thiết bị nhìn vào số lượng **booking được xác nhận** từng tháng. Tháng 7 cao, tháng 12 thấp; tổng năm sau cao hơn năm trước. Liệu nhu cầu đang thực sự tăng dài hạn, chỉ có tính mùa vụ, đang trải qua một chu kỳ mở rộng–thu hẹp, hay chỉ là dao động ngẫu nhiên? Nếu dự báo kỳ tiếp theo chỉ bằng cách kéo dài đường thẳng, hệ thống có thể tuyển quá nhiều nhân sự vào mùa thấp điểm. Nếu chỉ so tháng này với tháng trước, đội kinh doanh có thể báo “tăng trưởng mạnh” cho một mức tăng vốn lặp lại vào mùa cao điểm.

Bài **“Phân tích trend, seasonality, cycle và phần dư”** thuộc chương **Phân tích chuỗi thời gian**, học phần **DATA_ANALYTICS**. Học phần này hướng tới chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài tập trung vào bốn kiểu biến động trong chuỗi: **xu hướng dài hạn (*trend*)**, **mùa vụ lặp theo lịch (*seasonality*)**, **dao động dài hạn không nhất thiết gắn với lịch (*cycle*)** và **phần dư sau khi đã giải thích những thành phần đã chọn (*residual*)**.

**Tất cả dữ liệu, ID, đơn vị và bối cảnh kinh doanh trong bài đều là ví dụ hư cấu phục vụ học tập, không phải dữ liệu hoặc chính sách thực tế của Rental App.** Bộ dữ liệu chính có **48 quan sát tháng từ 01/2022 đến hết 12/2025**, theo định nghĩa **số booking được xác nhận trong tháng**, giả định mỗi tháng đã hoàn tất và số liệu cuối kỳ đã được đối soát. Chúng ta tự tạo chuỗi theo **bốn thành phần đã biết** để có thể kiểm toán số học; sau đó đóng vai analyst chỉ nhìn thấy giá trị quan sát để thử phân rã. Điều đặc biệt quan trọng là **không nhầm các thành phần “sự thật do người tạo dữ liệu đưa vào” với những gì một thuật toán có thể xác định chắc chắn từ chuỗi quan sát**.

**Trọng tâm tư duy:** việc phân rã một chuỗi không phải tìm ra bốn “nguyên nhân thật” vốn luôn tách biệt sẵn trong dữ liệu. Nó là **một mô hình biểu diễn có giả định**. Phần dư không tự là nhiễu trắng; cycle có thể bị trộn vào trend; mùa vụ có thể đổi theo thời gian; và cả một phép phân rã mô tả hoàn hảo cũng **không chứng minh nguyên nhân nhân quả** của biến động booking.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Đặt câu hỏi kinh doanh trước khi chọn phương pháp phân rã chuỗi thời gian.
2. Xác định **tần suất**, grain, thời điểm sự kiện, thời điểm ghi nhận và đơn vị đo cho một chuỗi.
3. Phân biệt tăng trưởng trend với biến động theo lịch và biến động không đều dài hơn một năm.
4. Viết mô hình **additive** \(Y_t=T_t+S_t+C_t+R_t\) và giải thích từng thành phần.
5. Viết mô hình **multiplicative** \(Y_t=T_tS_tC_tR_t\), nêu điều kiện sử dụng và giới hạn với dữ liệu bằng 0/âm.
6. Phân biệt **cycle dài hạn** với **mùa vụ 12 tháng** và với **thay đổi cấu trúc**.
7. Nhận diện vấn đề **không duy nhất** khi tách trend khỏi cycle.
8. Tính trend, seasonal, cycle và residual **đã được đặt sẵn** trong bộ dữ liệu mô phỏng.
9. Giải thích vì sao so MoM trực tiếp có thể lẫn mùa vụ và so YoY vẫn có thể lẫn cycle.
10. Ước lượng phân rã **STL** và hiểu nó thường cho **trend, seasonal, remainder**, không tự tách cycle độc lập.
11. Đọc biểu đồ gốc, rolling averages, seasonal subseries và các đồ thị của thành phần STL.
12. Kiểm autocorrelation/periodicity có giới hạn, tránh biến ACF/periodogram thành bằng chứng về nguyên nhân.
13. Phân biệt **phần dư nhỏ** với **phần dư độc lập, trung bình 0, không còn cấu trúc dự báo**.
14. Nhận diện missing periods, zeros, outliers, backfills, ngày hoạt động và thay đổi định nghĩa metric.
15. Không dùng centered moving average hoặc STL fit trên toàn dữ liệu làm đặc trưng dự báo ở thời điểm quá khứ.
16. Thiết kế **temporal holdout, rolling-origin evaluation** và baseline naïve/seasonal-naïve.
17. Kiểm consistency, diagnostic, bias, MAE/RMSE, sample size và horizon.
18. Biết khi nào cần xử lý nhiều seasonalities, biến ngoài lịch, change points và structural breaks.
19. Phân biệt dự báo mô tả với **tác động nhân quả** của một chương trình marketing/giá.
20. Viết nhận định vận hành có độ tin cậy, giới hạn và quyết định hợp lý.

## 2. Đầu tiên: chuỗi thời gian đang đo điều gì?

### 2.1. Một số biến trông tương tự nhưng không cùng nghĩa

| Metric | Grain | Khi nào ghi nhận? | Có thể dùng để hỏi gì? |
|---|---|---|---|
| Booking confirmed | Một booking ID duy nhất | Khi confirmed theo event có thẩm quyền | Nhu cầu được xác nhận |
| Booking created | Một booking ID duy nhất | Khi người dùng tạo yêu cầu | Nhu cầu đầu vào |
| Booking completed | Một booking được thực hiện xong | Khi fulfilled | Năng lực thực hiện/giá trị đã cung ứng |
| Active users | User ID duy nhất trong kỳ | Khi có sự kiện đủ điều kiện | Quy mô tham gia |
| Gross booking value | Tiền và currency theo order | Theo chính sách giao dịch | Giá trị đặt thuê, không luôn là revenue |
| Recognized revenue | Dòng ghi nhận doanh thu | Theo chuẩn kế toán/policy | Doanh thu kế toán |
| Refund count | Refund event | Theo thời điểm hoàn | Chất lượng/chính sách hậu giao dịch |

Bài này dùng **confirmed bookings trên một tháng**. Không tự thay bằng lượt truy cập trang, doanh thu hoặc số yêu cầu mới, dù chúng có thể có cùng hình dạng mùa vụ.

### 2.2. Grain của dữ liệu là một hàng trên một tháng

Trong ví dụ:

- `period` là tháng YYYY-MM, timezone báo cáo giả định **Asia/Ho_Chi_Minh**.
- `confirmed_bookings` là **số nguyên đếm**, không phải tỷ lệ và không cộng các bản ghi duplicate.
- Dãy có đúng **48 tháng liên tiếp**, không bỏ tháng nào.
- Tháng 01/2022 đến 12/2025 đều **đầy đủ và đã chốt**.
- Mỗi tháng là tổng các booking confirmed theo kỳ, không là số lượng đang active cuối tháng.
- Một booking được tính đúng một lần theo event business đã định nghĩa.

**Không ghép count theo tháng với revenue theo ngày rồi lấy rolling mean tùy ý.** Một chuỗi cần có định nghĩa đo và lịch lấy mẫu nhất quán trước khi mô hình hóa.

### 2.3. Khoảng thời gian và trạng thái đủ trưởng thành

Nếu hôm nay mới đến 15/12/2026, **tháng 12/2026 chưa đầy đủ**. So count tháng 12 đến ngày 15 với tháng 11 đầy đủ sẽ tạo giảm giả. Những lựa chọn phù hợp gồm:

1. Chỉ dùng **tháng đã đóng kỳ** cho báo cáo month-over-month.
2. Nếu cần MTD, so với **cùng số ngày/cùng mức phasing** và ghi rõ khác biệt ngày làm việc.
3. Nếu cần dự báo tháng hiện tại, gắn nhãn **nowcast/forecast**, không ghi như actual hoàn chỉnh.
4. Khi dữ liệu đến trễ/backfill, lưu **snapshot version** để có thể tái lập bảng đã công bố.

Ví dụ sử dụng 48 tháng đã hoàn tất đến **12/2025** nên không phải giải bài toán partial month. Mọi ngày là giả định của dữ liệu học tập, không là khẳng định tình trạng vận hành thật.

## 3. Bốn thành phần của chuỗi thời gian

Trong mô hình additive:

\[
\boxed{Y_t=T_t+S_t+C_t+R_t}.
\]

| Thành phần | Ý nghĩa | Biểu hiện minh họa | Cần tránh |
|---|---|---|---|
| **Trend \(T_t\)** | Hướng/mức nền thay đổi tương đối dài hạn | Mức booking nền tăng 10 mỗi tháng | Coi xu hướng đã qua sẽ tiếp diễn mãi |
| **Seasonality \(S_t\)** | Biến động lặp theo lịch/tần suất có quy luật | Mùa tháng 7 cao, tháng 12 thấp | Gọi mọi dao động là mùa vụ |
| **Cycle \(C_t\)** | Dao động trung/dài hạn; độ dài thường ít cứng theo lịch | Sóng thị trường/nguồn cung nhiều năm | Khẳng định chu kỳ khi chỉ có một gợn |
| **Residual \(R_t\)** | Phần còn lại sau những thành phần đã chọn | Sai lệch mỗi tháng không giải thích bằng mô hình | Mặc định residual là “nhiễu trắng” |

**Lưu ý tính nhận dạng:** nếu không hạn chế cấu trúc của các thành phần, một chuỗi có thể có **nhiều cách phân rã**. Chẳng hạn thêm một đường cong chậm vào trend rồi trừ chính đường cong đó khỏi cycle vẫn giữ nguyên \(Y_t\). Vì vậy phải công bố **phương pháp, cửa sổ, loại phân rã và giả định**.

### 3.1. Trend không phải tăng đều từng tháng

Trend là **thành phần mức nền** có thể tăng, giảm, đổi dốc hoặc gãy cấu trúc. Dù trend đang tăng, chuỗi quan sát vẫn có thể giảm giữa hai tháng do seasonality/cycle/residual. Cần phân biệt:

- **Level trend:** mức trung bình thay đổi.
- **Slope trend:** tốc độ tăng/giảm của mức nền.
- **Change point:** một biến đổi chế độ, như thay định nghĩa confirmed hoặc mở thêm nguồn cung.
- **Random walk/drift:** các quá trình ngẫu nhiên có thể trông như trend nhưng dự báo cần mô hình khác.

Không xem đường trung bình động tăng lên là bằng chứng có một can thiệp **gây** tăng booking.

### 3.2. Seasonality lặp theo lịch, không chỉ “nhìn có sóng”

Với chuỗi **tháng**, mùa vụ thường xét chu kỳ **12 tháng**. Với dữ liệu **ngày**, có thể có **7 ngày/tuần, lễ hội, ngày trả lương**; với dữ liệu **giờ**, có thể có **24 giờ và 7 ngày** đồng thời.

Một mẫu mùa vụ đáng tin cần:

- Nhiều vòng lặp đã quan sát và định nghĩa thời gian đủ ổn định.
- Có cơ sở phân biệt với trend/cycle.
- Không do thay đổi chiều dài tháng, số ngày mở cửa hoặc cách ingest.
- Cho phép mùa vụ thay đổi theo năm nếu bối cảnh biến động.

**Không mặc định tháng 2 thấp vì nhu cầu:** tháng 2 có ít ngày hơn nhiều tháng khác. Có thể dùng count per open day để kiểm hiệu ứng ngày quan sát.

### 3.3. Cycle là khái niệm khó nhận dạng hơn seasonality

Một dao động dài hai năm trong dữ liệu không tự là **business cycle** có cơ chế rõ. Nó có thể do:

- Biến động nhu cầu/nguồn cung kéo dài.
- Campaign dài hạn, thay chính sách hoặc giá.
- Một lần mở rộng vùng phục vụ.
- Dữ liệu backfill và thay đổi định nghĩa metric.
- Dao động ngẫu nhiên tần số thấp.
- Một dạng seasonal pattern nhiều năm nếu gắn lịch thực sự.

Trong bộ mô phỏng, người tạo dữ liệu **cố ý cài một sóng lặp 24 tháng** vào \(C_t\), nên biết nó tồn tại **theo cấu trúc tạo dữ liệu**. Nhưng nếu nhà phân tích chỉ nhìn 48 tháng thì mới có **hai vòng** 24 tháng; không đủ để khẳng định một chu kỳ thực tế sẽ lặp đúng 24 tháng trong tương lai.

### 3.4. Residual là phần chưa giải thích theo mô hình, không là “sai số vô hại”

Residual của một decomposition ước lượng:

\[
\widehat R_t
=Y_t-\widehat T_t-\widehat S_t
\]

nếu mô hình chỉ có trend và seasonality. Nó có thể chứa **cycle chưa mô hình**, outliers, calendar effects, structural break, noise và đo sai. Cần kiểm:

- Mean/median residual gần 0?
- Có autocorrelation chưa giải thích?
- Variance có đổi theo thời gian/level không?
- Có pattern theo ngày lễ/campaign không?
- Có outlier hoặc consecutive residual cùng dấu?
- Phân bố có heavy tail/heteroskedasticity không?

Một thuật toán luôn có thể gán phần còn lại thành residual, nhưng **không đảm bảo residual là white noise**.

## 4. Additive và multiplicative

### 4.1. Additive: biên độ mùa vụ theo đơn vị tuyệt đối

\[
Y_t=T_t+S_t+C_t+R_t.
\]

Phù hợp khi độ lệch theo mùa **xấp xỉ cố định tính theo đơn vị booking**. Ví dụ tháng 7 có khoảng **+130 booking so với mức nền**, bất kể nền là 1.000 hay 1.400.

Trong ví dụ chính, **mọi giá trị dương** và các thành phần cố định được thiết kế theo phép cộng. Đây là **một lựa chọn mô hình tạo dữ liệu**, không phải kết luận mọi booking count nên dùng additive.

### 4.2. Multiplicative: độ lệch mùa vụ theo tỷ lệ

\[
Y_t=T_t S_t C_t R_t.
\]

Ví dụ mức nền 1.000 booking với seasonal factor **1,20** → 1.200; mức nền 2.000 với cùng factor **1,20** → 2.400, tức biên độ tuyệt đối tăng cùng mức nền. Các hệ số thường không âm và được chuẩn hóa phù hợp.

Nếu \(Y_t>0\) và mọi thành phần hợp lệ:

\[
\log Y_t
=\log T_t+\log S_t+\log C_t+\log R_t.
\]

**Nhưng:** log transform không dùng trực tiếp với \(Y_t=0\) hoặc âm; thêm hằng số tùy tiện làm đổi ý nghĩa. Với counts hiếm/zero-inflated, cân nhắc mô hình count (Poisson/negative binomial với link phù hợp), offset exposure và uncertainty. Không nhân thẳng số residual additive âm vào multiplicative model.

### 4.3. Chọn mô hình dựa trên dữ liệu, không dựa vào tên

Một lộ trình:

1. Vẽ giá trị theo thời gian, dùng trục cùng đơn vị.
2. Quan sát độ rộng dao động có tăng khi level tăng không.
3. Kiểm variance và outliers, định nghĩa zero.
4. Nếu biên độ tương đối ổn định hơn biên độ tuyệt đối, thử log/Box–Cox **khi hợp lệ**.
5. Đánh giá residual diagnostics và backtest trên tương lai, không chọn chỉ vì chart “đẹp”.
6. Ghi rõ biến đổi và cách back-transform; kỳ vọng trên thang log không tự bằng kỳ vọng trên thang gốc sau exp (Jensen/bias).

## 5. Dữ liệu tự chứa: 48 tháng 2022–2025

Bộ chính cố ý dùng bốn thành phần có thể kiểm bằng tay:

\[
\boxed{
Y_t=1000+10t+S_{t\bmod12}+C_{t\bmod24}+R_t
}
\qquad (t=0,\ldots,47).
\]

- \(Y_t\): số booking confirmed mô phỏng.
- \(T_t=1000+10t\): mức nền **tăng 10 booking mỗi tháng**, đúng theo quy tắc sinh.
- \(S_m\): chỉ số mùa vụ **theo tháng 1–12**, tổng 12 chỉ số bằng 0.
- \(C_k\): **sóng hai năm** mô phỏng bằng bảng 24 giá trị, tổng 24 giá trị bằng 0.
- \(R_t\): 48 số chênh lệch **đặt sẵn** để học; không khẳng định là sample iid noise.
- \(t=0\) ứng với **2022-01**, \(t=47\) ứng với **2025-12**.

**Không cộng 48 booking với doanh thu giả định nào khác**: đây là một case đếm booking thống nhất.

### 5.1. Mùa vụ 12 tháng

| Tháng | \(S_m\), booking | Ý nghĩa |
|---|---:|---|
| 01 | **−100** | Thấp hơn mức nền 100 |
| 02 | **−80** | Thấp hơn 80 |
| 03 | **−40** | Thấp hơn 40 |
| 04 | **+10** | Cao hơn 10 |
| 05 | **+50** | Cao hơn 50 |
| 06 | **+90** | Cao hơn 90 |
| 07 | **+130** | Cao hơn 130 |
| 08 | **+110** | Cao hơn 110 |
| 09 | **+40** | Cao hơn 40 |
| 10 | **−10** | Thấp hơn 10 |
| 11 | **−70** | Thấp hơn 70 |
| 12 | **−130** | Thấp hơn 130 |
| **Tổng** | **0** | Chuẩn hóa mức mùa vụ cộng dồn |

Nếu dùng chuẩn hóa mùa vụ additive \(\sum_{m=1}^{12}S_m=0\), seasonal components không tự làm thay đổi mức trung bình trọn một chu kỳ 12 tháng.

### 5.2. Sóng 24 tháng được **cài sẵn** trong dữ liệu

| Vị trí trong vòng 24 tháng | \(C_k\) | Vị trí | \(C_k\) |
|---|---:|---|---:|
| 0 | +50 | 12 | −50 |
| 1 | +48 | 13 | −48 |
| 2 | +43 | 14 | −43 |
| 3 | +35 | 15 | −35 |
| 4 | +25 | 16 | −25 |
| 5 | +13 | 17 | −13 |
| 6 | 0 | 18 | 0 |
| 7 | −13 | 19 | +13 |
| 8 | −25 | 20 | +25 |
| 9 | −35 | 21 | +35 |
| 10 | −43 | 22 | +43 |
| 11 | −48 | 23 | +48 |

Giá trị tháng \(t\) là \(C_{t\bmod24}\). Tổng đúng **0** trên 24 tháng. Đây là một **dạng sóng gần hình sin do người viết cố ý cài**, **không phải kết quả dò ra tự động**. Hai vòng đủ để minh họa tính toán nhưng **không đủ chứng minh business cycle 24 tháng ngoài đời**. Chu kỳ nhiều năm không gắn cố định với lịch có thể dài ngắn khác nhau; nếu một dao động dài 24 tháng thật sự lặp chính xác theo lịch, việc gọi là “seasonal hai năm” hoặc “cycle” còn phụ thuộc mục tiêu và mô hình.

### 5.3. Phần dư đã được đặt sẵn

Phần dư theo thứ tự \(t=0,\ldots,47\):

~~~text
2022: -12, +9, +3, -6, +11, -9, +4, -3, +8, -5, +1, -1
2023: +6, -8, +5, +13, -4, +2, -10, +9, -7, +4, -2, -8
2024: +3, +7, -11, +4, -1, +12, -5, +6, -6, +2, -12, +1
2025: +10, -3, +7, -9, +5, -4, +8, -11, 0, +9, -7, -5
~~~

48 giá trị này có **tổng bằng 0** và dao động nhỏ so với mức booking. **Tổng 0 không đảm bảo độc lập, phân phối chuẩn hoặc white noise.** Chúng được gán thủ công để mô phỏng sai lệch không giải thích bởi ba thành phần còn lại.

### 5.4. Bảng ví dụ từng tháng tính tay

| Kỳ | t | \(T_t\) | \(S_t\) | \(C_t\) | \(R_t\) | \(Y_t\) |
|---|---:|---:|---:|---:|---:|---:|
| **2022-01** | 0 | 1.000 | −100 | +50 | −12 | **938** |
| 2022-02 | 1 | 1.010 | −80 | +48 | +9 | **987** |
| **2022-07** | 6 | 1.060 | +130 | 0 | +4 | **1.194** |
| **2022-12** | 11 | 1.110 | −130 | −48 | −1 | **931** |
| **2023-01** | 12 | 1.120 | −100 | −50 | +6 | **976** |
| **2023-07** | 18 | 1.180 | +130 | 0 | −10 | **1.300** |
| **2023-12** | 23 | 1.230 | −130 | +48 | −8 | **1.140** |
| **2024-01** | 24 | 1.240 | −100 | +50 | +3 | **1.193** |
| **2024-07** | 30 | 1.300 | +130 | 0 | −5 | **1.425** |
| **2024-12** | 35 | 1.350 | −130 | −48 | +1 | **1.173** |
| **2025-01** | 36 | 1.360 | −100 | −50 | +10 | **1.220** |
| **2025-07** | 42 | 1.420 | +130 | 0 | +8 | **1.558** |
| **2025-12** | 47 | 1.470 | −130 | +48 | −5 | **1.383** |

Đối chiếu ví dụ đầu tiên:

\[
Y_{2022-01}=1000-100+50-12=\boxed{938}.
\]

Tháng 7/2025:

\[
Y_{2025-07}=1420+130+0+8=\boxed{1558}.
\]

**Không xem 1.558 tháng 7/2025 là “tăng 558 booking do trend”:** ngoài mức nền, còn có mùa vụ +130 và phần dư +8; mốc tham chiếu phải được định nghĩa.

## 6. Tổng năm và các phép so sánh cơ bản

| Năm | Số tháng | Tổng \(Y\) | Trung bình tháng | Min tháng | Max tháng |
|---|---:|---:|---:|---:|---:|
| **2022** | 12 | **12.710** | 1.059,17 | 931 | 1.194 |
| **2023** | 12 | **14.050** | 1.170,83 | 976 | 1.322 |
| **2024** | 12 | **15.590** | 1.299,17 | 1.173 | 1.425 |
| **2025** | 12 | **16.930** | 1.410,83 | 1.220 | 1.558 |
| **Tổng** | **48** | **59.280** | **1.235,00** | **931** | **1.558** |

Từ dữ liệu mô phỏng:

\[
\sum_{t=0}^{47}Y_t=\boxed{59.280},\quad
\bar Y=59.280/48=\boxed{1.235}.
\]

Năm 2023 vượt 2022 **1.340 booking**, năm 2024 vượt 2023 **1.540**, năm 2025 vượt 2024 **1.340**. Dù trend được đặt **+10 mỗi tháng**, biến động annual totals còn phản ánh trạng thái cycle và residual trong từng năm. Không gọi chênh annual bookings là **pure trend effect**.

### 6.1. Month-over-month (MoM) có thể đổi dấu dù trend tăng

\[
\mathrm{MoM}_t=\frac{Y_t}{Y_{t-1}}-1
\]

khi \(Y_{t-1}>0\), và **không đồng nhất với tốc độ trend**.

Ví dụ từ 2022-07 **1.194** đến 2022-08 **1.164**:

\[
\Delta_{\mathrm{MoM}}=-30,\qquad
\mathrm{MoM}\approx-2,51\%.
\]

Trend vẫn tăng \(T_7-T_6=10\). Giá trị quan sát giảm do thay đổi mùa vụ, cycle và residual. Không kết luận “trend đã đảo chiều” từ một MoM âm.

### 6.2. Year-over-year (YoY) giảm nhiễu mùa vụ **nếu mùa vụ ổn định**

\[
\mathrm{YoY}_t=\frac{Y_t}{Y_{t-12}}-1.
\]

So hai tháng 1:

\[
Y_{2023-01}-Y_{2022-01}=976-938=\boxed{38}.
\]

Theo decomposition thật đã cài:

\[
\Delta T=+120,\quad
\Delta S=0,\quad
\Delta C=-100,\quad
\Delta R=+18.
\]

Tổng \(120-100+18=38\). Mùa vụ cùng tháng đã triệt tiêu, nhưng **cycle và residual vẫn còn**. Không nói “YoY là tốc độ xu hướng thuần”.

So tháng 1/2024 với 1/2022 (cách nhau 24 tháng):

\[
1193-938=\boxed{255}
=240+0+0+15.
\]

Tại khoảng cách 24 tháng, cycle đặt sẵn lặp đúng pha nên triệt tiêu **trong mô hình giả định này**. Với cycle thật có độ dài thay đổi hoặc dữ liệu không ổn định, điều đó **không được bảo đảm**.

## 7. Trung bình trượt và các ngộ nhận

### 7.1. Moving average giải nhiễu nhưng làm mờ đặc điểm

Một moving average của \(k\) điểm:

\[
MA_t(k)=\frac{1}{k}\sum_{j=0}^{k-1}Y_{t-j}
\]

là **trailing average**, chỉ dùng hiện tại và quá khứ, phù hợp cho dashboard realtime.

Với tháng, \(k=12\) có thể làm dịu phần mùa vụ lặp đều trong 12 tháng. Nhưng:

- Nó có **độ trễ** so với mức hiện tại khi trend tăng.
- 12 tháng đầu có ít quan sát; dùng `min_periods` đúng.
- Nếu monthly seasonal pattern **không ổn định**, không triệt tiêu hoàn toàn.
- Cycle 24 tháng vẫn có thể còn trong rolling-12.
- Đây là phép làm mượt **mô tả**, không tự là một model forecast.

### 7.2. Centered moving average dùng dữ liệu tương lai quanh điểm t

Centered average 12 tháng lấy các giá trị ở cả **trước và sau** tháng được ước lượng. Nó có ích khi phân tích **lịch sử đầy đủ** nhưng sẽ **rò rỉ tương lai** nếu đưa vào features dự báo tại thời điểm trước khi tương lai xảy ra.

**Luật backtest:** bất kỳ đặc trưng dùng để dự báo tháng \(t\) phải được tính chỉ từ thông tin **đã sẵn có tại forecast origin**. Trừ khi đề bài là mô tả ex post, đừng dùng centered smoothing trên toàn bộ 48 tháng để “dự báo” 2024.

## 8. Phân rã cổ điển: moving-average decomposition

Phân rã cổ điển có thể ước lượng seasonal pattern sau khi ước lượng trend bằng moving average. Quy trình additive thường là:

1. Làm mượt trend-cycle bằng moving average dài một chu kỳ mùa vụ (ví dụ 12 tháng).
2. Lấy \(Y_t-\widehat T_t\) để xem biến động theo tháng.
3. Gom các giá trị theo tháng trong năm và chuẩn hóa seasonal indices tổng gần 0.
4. Lấy remainder \(Y-\widehat T-\widehat S\).
5. Kiểm lỗi và tính ổn định của mùa vụ qua các năm.

**Cảnh báo:** moving average thường tạo **thiếu giá trị ở hai đầu**, hoặc phải dùng extrapolation có giả định. Khi trend và cycle chưa phân biệt được, \(\widehat T\) thường là **trend-cycle**, không phải xu hướng sạch khỏi cycle.

### 8.1. Tại sao 12-month average có thể khó đọc?

Dữ liệu có 12 seasonal effects tổng 0. Trong một cửa sổ đủ 12 tháng, tổng seasonal contributions bằng 0 **nếu các tháng xuất hiện đúng một lần mỗi tháng** và seasonality cố định. Nhưng:

- Trend tăng trong cửa sổ.
- Cycle 24 tháng không triệt tiêu hoàn toàn trong cửa sổ 12 tháng.
- Residual còn lại.
- Centered 12-month averages phải xử lý tháng giữa hai quan sát, tạo bất đối xứng nếu không căn đúng.

Vì vậy MA12 cho một **đường làm mượt hữu ích**, không tự bằng \(T_t\) biết trước trong mô phỏng.

## 9. STL: phân rã trend, seasonal và remainder

**STL** là viết tắt của *Seasonal and Trend decomposition using LOESS*. Với mô hình additive ở một frequency và period đã chọn, ta nhận:

\[
Y_t
=\widehat T_t+\widehat S_t+\widehat R_t.
\]

STL thường **không tự sinh cột cycle độc lập**. Với dữ liệu có sóng dài 24 tháng nhưng chỉ định `period=12`, dao động 24 tháng có thể:

- Bị **hấp thụ vào \(\widehat T\)** do trend smoother.
- Còn lại một phần trong **\(\widehat R\)**.
- Ảnh hưởng \(\widehat S\) nếu seasonal windows/điều kiện biên không đủ phù hợp.

Không viết \(\widehat R=R_t\) của bộ mô phỏng, cũng không kết luận \(\widehat T=T_t\) chỉ vì STL cho chart trông hợp lý.

### 9.1. Các tham số quan trọng

| Thành phần cấu hình | Ý nghĩa | Lưu ý |
|---|---|---|
| `period=12` | Chu kỳ seasonal 12 quan sát cho monthly series | Không dùng 12 cho weekly series một cách máy móc |
| `seasonal=13` | Cửa sổ LOESS seasonal (odd integer) | Mức linh hoạt của pattern seasonal theo thời gian |
| `trend=25` | Cửa sổ LOESS trend (odd integer đủ lớn) | Ảnh hưởng phân tách sóng chậm vào trend |
| `robust=True` | Giảm ảnh hưởng outliers trong fitting | Không biến outlier thành dữ liệu đúng |
| `remainder` | Quan sát trừ trend và seasonal đã fit | Có thể còn autocorrelation/cycle |

**Đừng chọn tham số chỉ để residual nhỏ nhất trên toàn bộ 48 tháng.** Fit quá linh hoạt có thể “nuốt” biến động cần được dự báo, và tiêu chí residual in-sample không phản ánh forecast performance.

### 9.2. Seasonally adjusted series

\[
Y^{SA}_t=Y_t-\widehat S_t.
\]

Nó giúp đọc mức nền và biến động không theo lịch, nhưng vẫn chứa **cycle, residual, structural breaks và sai số ước lượng seasonal**. Seasonally adjusted bookings **không phải counterfactual** “nếu không có mùa vụ” theo nghĩa nhân quả; đó là một phép hiệu chỉnh thống kê.

## 10. Nhận diện cycle với sự thận trọng

Một số dấu hiệu có thể gợi ý dao động trung/dài hạn:

- Đường seasonally-adjusted xoay quanh một mức trend chậm.
- ACF/PACF hoặc phổ tần có đặc điểm ở lags dài.
- Một số pha mở rộng/thu hẹp lặp trên nhiều năm.
- Có thông tin ngoại sinh về cầu, cung ứng, vĩ mô hoặc cạnh tranh.

**Không có dấu hiệu nào tự chứng minh cycle cố định 24 tháng.** Với **48 điểm** và chỉ **hai vòng tạo dữ liệu giả định**, ước lượng tần số thấp có độ bất định đáng kể; việc thử nhiều periods rồi chọn cái phù hợp nhất trên toàn bộ dữ liệu cũng tạo **selection bias/overfitting**.

### 10.1. Một kỹ thuật mô tả để khám phá

Có thể tạm dựng:

\[
Z_t=Y_t-\widehat T_t-\widehat S_t
\]

rồi quan sát đường làm mượt \(Z_t\), ACF hoặc periodogram. Nhưng nếu \(\widehat T\) đã chứa sóng 24 tháng, \(Z_t\) sẽ **không còn thể hiện rõ cycle**. Ngược lại, cố đưa một thành phần điều hòa 24 tháng vào regression có thể “tìm ra chu kỳ” do chính mình đã áp vào mô hình.

**Nhận diện cycle là vấn đề joint modeling/assumptions**: cần dùng đủ thời gian, các yếu tố ngoại sinh, so nhiều cấu hình và backtest. Trong ví dụ, ta biết C do mã sinh dữ liệu, không phải vì STL/ACF chứng minh.

### 10.2. Cycle và event-driven structural break

Nếu số booking tăng vọt từ tháng có mở một khu vực mới và **giữ mức cao lâu dài**, đó có thể là **level shift**, không phải nửa trên của một chu kỳ. Nếu đối tác đóng dịch vụ ba tháng rồi hoạt động lại, đó có thể là **calendar/exogenous intervention** chứ không phải seasonal năm. Nên gắn **event metadata** và làm change-point analysis thích hợp trước khi cưỡng ép một sóng điều hòa.

## 11. Phần dư và diagnostics

Một residual **trên cùng thang đo với \(Y\)**:

\[
\widehat R_t=Y_t-\widehat Y^{\mathrm{component}}_t,
\]

với \(\widehat Y^{\mathrm{component}}\) thường là trend+seasonal (và cycle nếu mô hình có).

Khi xem residual, hỏi:

1. Trung bình phần dư có gần 0 không? Có bias theo tháng không?
2. ACF phần dư còn đỉnh tại lag 12/24 không?
3. Các giá trị âm/dương dài liên tiếp có phản ánh omitted trend/change point không?
4. Có heteroskedasticity khi level tăng không?
5. Có outliers đúng ngày release/campaign/system outage không?
6. Có missing/late events bị điền zero tạo residual âm giả không?
7. Residual bị phụ thuộc theo user/region/product mix không?
8. **Forecast errors out-of-sample** có phân bố tương tự residual in-sample không?

**Residual nhỏ không đủ chứng minh model tốt**. Một decomposition linh hoạt đến mức gần như tái hiện chính xác từng điểm có thể cho residual rất nhỏ nhưng forecast không tốt.

### 11.1. Residual của bộ dữ liệu đã tạo khác remainder STL

Trong mô phỏng, \(R_t\) được đưa vào từ một danh sách 48 số với tổng 0. Ta có thể **khôi phục đúng** nếu biết T, S, C gốc:

\[
R_t=Y_t-T_t-S_t-C_t.
\]

Trong dữ liệu thật, T/S/C **không quan sát trực tiếp**, nên remainder ước lượng không được mặc định là “nhiễu thật”. Cần tách **oracle decomposition** (biết cơ chế tạo dữ liệu) và **statistical decomposition** (chỉ có \(Y\)) trong bài thực hành.

## 12. Những ngộ nhận trước khi viết code

| Ngộ nhận | Hậu quả | Cách sửa |
|---|---|---|
| Cứ tăng YoY là trend “thuần” tăng | Cycle/mix và residual chưa bị loại | Chia thành phần dưới giả định, kiểm nhiều năm |
| “Mùa vụ” là mọi dao động lên xuống | Nhầm cycle/outlier | Phân tích lịch lặp có đủ vòng |
| Có hai vòng 24 tháng nên chắc chắn cycle tương lai 24 tháng | Ngoại suy quá mức | Khoảng bất định/backtesting |
| STL luôn trả đủ trend, seasonality, cycle, residual | STL mặc định chỉ 3 thành phần | Nêu trend-cycle identification |
| STL remainder chính là residual thật | Cycle có thể bị hút vào trend hoặc còn trong remainder | So oracle và estimated |
| MoM giảm là nhu cầu suy giảm dài hạn | Mùa vụ trong tháng | Đọc trend và YoY có caveat |
| MA12 là “trend đúng” | Smoothing có trễ, cycle còn | Diễn giải as smoother |
| Centered MA dùng cho forecast historical | Look-ahead leakage | Trailing features theo origin |
| Lấy 12 months thôi đã có seasonality vững | Chỉ một vòng lặp | Nhiều vòng và uncertainty |
| Chỉ số mùa vụ tổng 0 là một luật tự nhiên | Đây là ràng buộc chuẩn hóa additive | Nêu convention |
| Residual trung bình 0 là white noise | Có thể autocorrelated | Kiểm ACF, tails, heteroskedasticity |
| Lọc outliers để trend đẹp hơn | Xóa sự kiện thật | Phân loại data errors vs shocks |
| Tăng booking nghĩa là cải tiến gây ra tăng | Correlation ≠ causation | Experiment/causal design |
| Forecast điểm đúng tuyệt đối nếu fit đẹp | In-sample không là tương lai | Rolling-origin evaluation |

## 13. Kế hoạch phân tích cho một yêu cầu kinh doanh

Giả sử đội vận hành cần dự trù nguồn cung quý sau và hỏi: “Booking tháng nào cao, xu hướng mức nền có tăng không, có sóng dài hạn đáng chú ý không?”

Một kế hoạch ngắn:

1. **Định nghĩa outcome:** confirmed booking count, không phải request/GMV.
2. **Time grain:** monthly, Asia/Ho_Chi_Minh, kỳ đóng sổ.
3. **Scope:** các sản phẩm/vùng so được giữa các kỳ, ghi ngày bắt đầu dịch vụ mới.
4. **Coverage:** 48 tháng không gap; nếu có gap, điều tra trước khi fill.
5. **EDA:** raw series, yearly table, seasonal subseries, rolling 12 months.
6. **Components:** thử STL period 12, so với oracle decomposition trong bài.
7. **Diagnostics:** ACF, periodogram thận trọng, residuals, outliers, change points.
8. **Forecast baseline:** naïve/seasonal-naïve, rolling-origin, MAE và bias.
9. **Decision:** nhu cầu năng lực/stock với khoảng bất định, guardrail chi phí.
10. **Limitations:** 48 điểm, hai vòng 24-month giả định, không đủ kết luận cycle thật hay tác động nhân quả.

Từ đây đi vào notebook tự chứa, sau đó sang lỗi thường gặp, so sánh dự báo và bài tập.

## 14. Notebook Python: tạo đúng bộ dữ liệu 48 tháng

Các khối code dưới đây tạo một chuỗi trong bộ nhớ. Người học không cần CSV, warehouse, API hay dữ liệu thật. **Không thực thi** ví dụ như code truy cập công ty; đây là chương trình Python minh họa cách phân tích **một case độc lập**.

### 14.1. Khai báo thành phần biết trước

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

periods = pd.period_range(
    start="2022-01",
    periods=48,
    freq="M",
)

t = np.arange(48, dtype=int)

season_12 = np.array([
    -100, -80, -40, 10, 50, 90,
    130, 110, 40, -10, -70, -130,
], dtype=int)

cycle_24 = np.array([
    50, 48, 43, 35, 25, 13,
    0, -13, -25, -35, -43, -48,
    -50, -48, -43, -35, -25, -13,
    0, 13, 25, 35, 43, 48,
], dtype=int)

resid_48 = np.array([
    # 2022
    -12, 9, 3, -6, 11, -9,
    4, -3, 8, -5, 1, -1,

    # 2023
    6, -8, 5, 13, -4, 2,
    -10, 9, -7, 4, -2, -8,

    # 2024
    3, 7, -11, 4, -1, 12,
    -5, 6, -6, 2, -12, 1,

    # 2025
    10, -3, 7, -9, 5, -4,
    8, -11, 0, 9, -7, -5,
], dtype=int)

true_trend = 1000 + 10*t
true_seasonal = season_12[t % 12]
true_cycle = cycle_24[t % 24]
true_residual = resid_48

bookings = (
    true_trend
    + true_seasonal
    + true_cycle
    + true_residual
)

assert len(periods) == 48
assert len(season_12) == 12
assert len(cycle_24) == 24
assert len(resid_48) == 48

assert int(season_12.sum()) == 0
assert int(cycle_24.sum()) == 0
assert int(resid_48.sum()) == 0

assert np.issubdtype(bookings.dtype, np.integer)
assert (bookings > 0).all()
assert int(bookings.sum()) == 59280
assert int(bookings.min()) == 931
assert int(bookings.max()) == 1558
~~~

Dữ liệu **không giả vờ tạo 48 giá trị observed rồi mới phát hiện quy tắc**; ngược lại, ta công bố **quy tắc sinh** để kiểm toán. Trong tình huống thực, analyst chỉ có `bookings` và lịch, không có bốn cột `true_*`.

### 14.2. Tạo bảng để phân tích và kiểm khóa thời gian

~~~python
frame = pd.DataFrame({
    "period": periods,
    "t": t,
    "bookings": bookings,
    "true_trend": true_trend,
    "true_seasonal": true_seasonal,
    "true_cycle": true_cycle,
    "true_residual": true_residual,
})

frame["year"] = frame["period"].dt.year
frame["month_of_year"] = frame["period"].dt.month

assert len(frame) == 48
assert frame["period"].is_unique
assert frame["period"].is_monotonic_increasing
assert frame["bookings"].notna().all()
assert frame["year"].nunique() == 4
assert frame["month_of_year"].nunique() == 12

full_month_index = pd.period_range(
    start=frame["period"].min(),
    end=frame["period"].max(),
    freq="M",
)

assert len(full_month_index) == len(frame)
assert frame["period"].tolist() == (
    full_month_index.tolist()
)

print(frame.head(12).to_string(index=False))
~~~

`pd.period_range` biểu diễn **tháng** như một period thay vì một thời điểm bất kỳ. Nếu dữ liệu nguồn là event UTC, phải đổi timestamp về timezone kinh doanh và gán period **trước khi groupby**, theo định nghĩa báo cáo. Không dùng local midnight của hệ thống máy chủ làm quy tắc ngầm.

### 14.3. Kiểm các mốc và toàn bộ các thành phần

~~~python
expected_values = {
    "2022-01": 938,
    "2022-02": 987,
    "2022-07": 1194,
    "2022-12": 931,
    "2023-01": 976,
    "2023-07": 1300,
    "2023-12": 1140,
    "2024-01": 1193,
    "2024-07": 1425,
    "2024-12": 1173,
    "2025-01": 1220,
    "2025-07": 1558,
    "2025-12": 1383,
}

by_period = frame.set_index(
    frame["period"].astype(str)
)

for month, expected in expected_values.items():
    assert int(
        by_period.loc[month, "bookings"]
    ) == expected

assert np.array_equal(
    frame["bookings"].to_numpy(),
    frame[
        [
            "true_trend", "true_seasonal",
            "true_cycle", "true_residual",
        ]
    ].sum(axis=1).to_numpy(),
)
~~~

Đây là **golden test** cho dữ liệu tự tạo. Kể cả khi bảng tổng năm có số đúng, một dòng kỳ sai vẫn có thể khiến seasonal/cycle analysis sai; vì vậy cần cả kiểm **row-level**.

## 15. EDA: nhìn series gốc, tổng năm và thay đổi theo thời gian

### 15.1. Tổng năm và trung bình

~~~python
yearly = (
    frame.groupby("year")
    .agg(
        months=("bookings", "size"),
        total_bookings=("bookings", "sum"),
        mean_month=("bookings", "mean"),
        min_month=("bookings", "min"),
        max_month=("bookings", "max"),
    )
)

assert yearly["months"].tolist() == [
    12, 12, 12, 12,
]

assert yearly["total_bookings"].tolist() == [
    12710, 14050, 15590, 16930,
]

assert int(yearly["total_bookings"].sum()) == 59280
assert np.isclose(
    frame["bookings"].mean(), 1235
)

print(yearly.to_string())
~~~

**Đừng dùng annual totals để tách trend/cycle thuần túy.** Mùa vụ additive tổng 0 mỗi năm trong case, nhưng cycle hai năm tạo biến động giữa các annual totals. Nếu calendar/reporting policy thay đổi, annual comparison còn cần kiểm thêm seasonality và completeness.

### 15.2. Raw line chart

~~~python
date_index = frame[
    "period"
].dt.to_timestamp()

fig, ax = plt.subplots(figsize=(12, 5))

ax.plot(
    date_index,
    frame["bookings"],
    marker="o",
    markersize=3,
    label="Confirmed bookings (giả định)",
)

ax.set_title(
    "Booking tháng: 48 kỳ mô phỏng 2022–2025"
)
ax.set_ylabel("Booking confirmed / tháng")
ax.set_xlabel("Tháng")
ax.grid(alpha=.25)
ax.legend()

plt.tight_layout()
plt.show()
~~~

Khi xem biểu đồ, lưu ý: trend tăng nhưng có đỉnh/trũng lặp; **một đồ thị chưa đủ xác định cơ chế**. Cần tách các thành phần và xem phân khúc, lịch, sự kiện bên ngoài.

### 15.3. Biểu đồ mỗi năm một đường theo tháng

~~~python
seasonal_grid = frame.pivot(
    index="month_of_year",
    columns="year",
    values="bookings",
)

fig, ax = plt.subplots(figsize=(10, 5))
seasonal_grid.plot(
    ax=ax, marker="o",
)

ax.set_xlabel("Tháng trong năm")
ax.set_ylabel("Booking")
ax.set_title(
    "Seasonal subseries — mô phỏng"
)
ax.set_xticks(range(1, 13))
ax.grid(alpha=.25)

plt.tight_layout()
plt.show()
~~~

Trong biểu đồ theo tháng, **mỗi năm có level khác nhau** do trend và cycle; không so trực tiếp biên độ đường để suy seasonal 12 tháng được ước lượng đúng. Có thể de-trend/seasonally adjust, xem mùa vụ theo từng năm và độ ổn định của pattern.

## 16. Đọc MoM, YoY và sai lệch so với trend đã biết

### 16.1. Tính tăng trưởng quan sát

~~~python
frame["delta_mom"] = (
    frame["bookings"].diff()
)

frame["pct_mom"] = (
    frame["bookings"].pct_change()
)

frame["delta_yoy"] = (
    frame["bookings"].diff(12)
)

frame["pct_yoy"] = (
    frame["bookings"]
    / frame["bookings"].shift(12)
    - 1
)

jan_2022 = int(
    by_period.loc["2022-01", "bookings"]
)

jan_2023 = int(
    by_period.loc["2023-01", "bookings"]
)

jan_2024 = int(
    by_period.loc["2024-01", "bookings"]
)

assert jan_2023-jan_2022 == 38
assert jan_2024-jan_2022 == 255

assert int(
    by_period.loc["2022-07", "bookings"]
    - by_period.loc["2022-08", "bookings"]
) == 30

print(frame[[
    "period", "bookings",
    "delta_mom", "pct_mom",
    "delta_yoy", "pct_yoy",
]].tail(18).to_string(index=False))
~~~

`pct_change` trả **tỷ lệ**, không phải số phần trăm. Muốn hiển thị “−2,51%”, phải nhân 100 và format thích hợp. Với tháng đầu tiên hoặc 12 tháng đầu của YoY, giá trị **NaN là đúng** vì thiếu mốc quá khứ, không tự lấp bằng 0%.

### 16.2. Kiểm MoM tháng 7→8/2022

~~~python
jul = int(
    by_period.loc["2022-07", "bookings"]
)

aug = int(
    by_period.loc["2022-08", "bookings"]
)

mom = aug/jul - 1

assert (jul, aug) == (1194, 1164)
assert np.isclose(
    mom, -30/1194
)

print(
    f"Jul to Aug MoM: {100*mom:.2f}%"
)
~~~

MoM âm trong khi \(T_{t}\) tăng từ 1.060 lên 1.070 booking: đây là minh họa **không được lấy hướng tháng liên tiếp làm trend**.

## 17. Chứng minh decomposition gốc bằng phép trừ chính xác

Vì chúng ta biết quy tắc tạo dữ liệu, có thể tính **oracle residual**:

~~~python
frame["recovered_residual"] = (
    frame["bookings"]
    - frame["true_trend"]
    - frame["true_seasonal"]
    - frame["true_cycle"]
)

assert np.array_equal(
    frame["recovered_residual"].to_numpy(),
    resid_48,
)

assert int(
    frame["recovered_residual"].sum()
) == 0

frame["oracle_seasonally_adjusted"] = (
    frame["bookings"]
    - frame["true_seasonal"]
)

frame["oracle_trend_removed"] = (
    frame["bookings"]
    - frame["true_trend"]
)

frame["oracle_cycle_plus_residual"] = (
    frame["bookings"]
    - frame["true_trend"]
    - frame["true_seasonal"]
)

assert np.array_equal(
    frame["oracle_cycle_plus_residual"].to_numpy(),
    (true_cycle+true_residual),
)
~~~

Các cột `oracle_*` chỉ dùng khi **chính người tạo dữ liệu biết T/S/C thật**. Trong dự báo thực tế, không có lý do để có `true_trend` hay `true_cycle`. Dùng chúng như features khi thử dự báo sẽ là **rò rỉ nhãn/cơ chế tạo dữ liệu** và khiến đánh giá không trung thực.

### 17.1. Vẽ bốn thành phần **thật do người tạo dữ liệu đặt vào**

~~~python
components = [
    ("bookings", "Quan sát Y"),
    ("true_trend", "True trend T (oracle)"),
    ("true_seasonal", "True seasonal S (oracle)"),
    ("true_cycle", "True cycle C (oracle)"),
    ("true_residual", "True residual R (oracle)"),
]

fig, axes = plt.subplots(
    len(components), 1,
    figsize=(12, 11),
    sharex=True,
)

for ax, (column, label) in zip(axes, components):
    ax.plot(
        date_index,
        frame[column],
    )
    ax.set_ylabel(label)
    ax.grid(alpha=.2)

axes[-1].set_xlabel("Tháng")
fig.suptitle(
    "Bốn thành phần biết trước: mô phỏng, không phải STL"
)

plt.tight_layout()
plt.show()
~~~

So với STL ở bước sau, biểu đồ này là **ground truth nội bộ của phép sinh**. STL có thể không khôi phục chính xác năm đường này, đặc biệt trend/cycle.

## 18. Rolling average và leakage

### 18.1. Trailing 12 và centered 12

~~~python
frame["ma12_trailing"] = (
    frame["bookings"].rolling(
        window=12,
        min_periods=12,
    ).mean()
)

frame["ma12_centered"] = (
    frame["bookings"].rolling(
        window=12,
        center=True,
        min_periods=12,
    ).mean()
)

assert frame["ma12_trailing"].isna().sum() == 11

# Centered trung bình 12 kỳ sẽ có thiếu ở hai đầu,
# không dùng cho dự báo tại điểm giữa nếu chưa thấy tương lai.
assert frame["ma12_centered"].isna().sum() == 11
~~~

Lưu ý độ dài vùng NaN và cách gán nhãn ở `center=True` phụ thuộc quy ước căn cửa sổ chẵn của pandas; điều quan trọng là **centered sử dụng cả quan sát sau t**. Nếu phân tích lịch sử đầy đủ thì điều này là bình thường, nhưng trong backtest phải cấm feature tương lai.

### 18.2. Vẽ series so hai đường làm mượt

~~~python
fig, ax = plt.subplots(figsize=(12, 5))

ax.plot(
    date_index,
    frame["bookings"],
    label="Raw booking",
    alpha=.45,
)

ax.plot(
    date_index,
    frame["ma12_trailing"],
    label="Trailing MA12",
)

ax.plot(
    date_index,
    frame["ma12_centered"],
    label="Centered MA12 — chỉ mô tả ex post",
    linestyle="--",
)

ax.set_ylabel("Booking")
ax.set_title("Làm mượt không đồng nghĩa phân rã đúng")
ax.grid(alpha=.25)
ax.legend()

plt.tight_layout()
plt.show()
~~~

**Đừng diễn giải đường centered thấp hơn/higher tại thời điểm t là một chỉ số có sẵn cho đội vận hành lúc t**, vì kết quả dùng quan sát tháng sau.

## 19. STL: chỉ dùng chuỗi observed như analyst thực tế

### 19.1. Xây series DatetimeIndex đều tháng

~~~python
from statsmodels.tsa.seasonal import STL

observed = pd.Series(
    frame["bookings"].to_numpy(dtype=float),
    index=pd.DatetimeIndex(
        frame["period"].dt.to_timestamp()
    ),
    name="bookings",
)

assert len(observed) == 48
assert not observed.isna().any()
assert observed.index.is_monotonic_increasing

stl_fit = STL(
    observed,
    period=12,
    seasonal=13,
    trend=25,
    robust=True,
).fit()

stl_trend = np.asarray(
    stl_fit.trend, dtype=float
)

stl_seasonal = np.asarray(
    stl_fit.seasonal, dtype=float
)

stl_remainder = np.asarray(
    stl_fit.resid, dtype=float
)

assert np.allclose(
    observed.to_numpy(),
    stl_trend+stl_seasonal+stl_remainder,
    atol=1e-8,
)
~~~

Đồng nhất thức sau `.fit()` là **tính chất tái dựng trên cùng mẫu**; **không phải test mô hình dự báo**. STL biết toàn bộ 48 quan sát trong cách fit này, nên chỉ dùng để **mô tả ex post** 2022–2025.

### 19.2. Đối chiếu STL với thành phần đã cài

~~~python
comparison = pd.DataFrame({
    "period": frame["period"].astype(str),
    "observed": observed.to_numpy(),
    "true_trend": true_trend,
    "stl_trend": stl_trend,
    "true_seasonal": true_seasonal,
    "stl_seasonal": stl_seasonal,
    "true_cycle": true_cycle,
    "true_residual": true_residual,
    "stl_remainder": stl_remainder,
})

comparison["trend_estimation_error"] = (
    comparison["stl_trend"]
    - comparison["true_trend"]
)

comparison["seasonal_estimation_error"] = (
    comparison["stl_seasonal"]
    - comparison["true_seasonal"]
)

print(comparison.head(12).round(2).to_string(index=False))
~~~

**Không đặt assertion `stl_trend == true_trend` hoặc `stl_remainder == true_residual`**. Chúng thường không bằng nhau, bởi STL không được cho biết cycle 24 tháng và vì boundary smoothing/robust weighting khác quy tắc gốc.

### 19.3. Vẽ decomposition STL

~~~python
fig = stl_fit.plot()
fig.set_size_inches(12, 9)
fig.suptitle(
    "STL trên 48 monthly bookings giả định"
)

plt.tight_layout()
plt.show()
~~~

STL plot thể hiện **observed, trend, seasonal và resid**. Mặc định không có panel “cycle”; đừng tự dán nhãn bất kỳ residual wave nào là “business cycle 24 tháng”.

### 19.4. Seasonally adjusted do STL ước lượng

~~~python
comparison["stl_seasonally_adjusted"] = (
    comparison["observed"]
    - comparison["stl_seasonal"]
)

fig, ax = plt.subplots(figsize=(12, 5))
ax.plot(
    date_index,
    comparison["observed"],
    label="Raw",
    alpha=.45,
)
ax.plot(
    date_index,
    comparison["stl_seasonally_adjusted"],
    label="STL seasonally adjusted",
)
ax.plot(
    date_index,
    comparison["stl_trend"],
    label="STL trend (có thể hấp thụ cycle)",
)

ax.set_ylabel("Booking")
ax.set_title("Hiệu chỉnh mùa vụ không loại mọi dao động")
ax.grid(alpha=.25)
ax.legend()

plt.tight_layout()
plt.show()
~~~

**Không gọi `stl_seasonally_adjusted` là \(\mathrm{booking}\) “nếu không có mùa vụ” theo nghĩa nhân quả**. Nó là phép trừ seasonal component ước lượng, hữu ích cho đọc mức nền/cycle.

## 20. So STL và phân rã cổ điển

~~~python
from statsmodels.tsa.seasonal import seasonal_decompose

classic = seasonal_decompose(
    observed,
    model="additive",
    period=12,
    extrapolate_trend=0,
)

classic_trend = np.asarray(
    classic.trend, dtype=float
)

classic_seasonal = np.asarray(
    classic.seasonal, dtype=float
)

classic_resid = np.asarray(
    classic.resid, dtype=float
)

valid = (
    np.isfinite(classic_trend)
    & np.isfinite(classic_seasonal)
    & np.isfinite(classic_resid)
)

assert valid.any()

assert np.allclose(
    observed.to_numpy()[valid],
    (
        classic_trend
        + classic_seasonal
        + classic_resid
    )[valid],
    atol=1e-8,
)

print(
    "Classical decomposition valid periods:",
    int(valid.sum()),
)
~~~

Khi `extrapolate_trend=0`, classic decomposition có **NaN ở đầu/cuối** do trend moving average không đủ dữ liệu. Đó là một lựa chọn **trung thực hơn** so với tự điền giá trị biên bằng số 0 (sẽ làm residual giả). STL cho ước lượng tại biên nhưng có thể **boundary effects**.

**Không suy rằng thuật toán nào “đúng” chỉ vì có đủ 48 estimated values.** Hãy hỏi mục tiêu, giả định, độ trễ, độ nhạy outlier, độ ổn định mùa vụ và hiệu suất dự báo trên future holdout.

## 21. ACF, seasonality và cycle: kiểm tra có điều kiện

### 21.1. Xem autocorrelation, nhưng tránh raw trend gây sai diễn giải

Autocorrelation ở lag \(k\):

\[
\rho(k)=\mathrm{Corr}(Y_t,Y_{t-k})
\]

giữa giá trị và bản trễ của nó, nếu ước lượng trong các điều kiện phù hợp.

- Lag **12 tháng** có thể gợi ý mùa vụ năm.
- Lag **24 tháng** có thể gợi ý thành phần hai năm.
- Trend làm nhiều lag raw ACF cùng cao, không nhất thiết có chu kỳ riêng.
- 48 tháng chỉ cho **24 cặp lag24**, ít dữ liệu ở lags dài.
- Nhiều phép dò lag làm tăng rủi ro chọn đỉnh tình cờ.

~~~python
from statsmodels.graphics.tsaplots import plot_acf

fig, axes = plt.subplots(
    2, 1,
    figsize=(10, 7),
)

plot_acf(
    observed,
    lags=24,
    ax=axes[0],
)

axes[0].set_title(
    "ACF raw: chứa trend, seasonality, cycle"
)

plot_acf(
    pd.Series(stl_remainder),
    lags=24,
    ax=axes[1],
)

axes[1].set_title(
    "ACF STL remainder: còn cấu trúc nào?"
)

plt.tight_layout()
plt.show()
~~~

Các confidence bands trên plot ACF phụ thuộc giả định ước lượng và không phải phép chứng minh cycle/seasonality có ý nghĩa nhân quả. Với dữ liệu thật có structural break, outliers, nhiều seasonalities hoặc clustered observations, cần diagnostics phù hợp.

### 21.2. Periodogram trên **oracle de-trended, de-seasonalized** để minh họa

Vì bài **biết sẵn** T và S, ta có thể lấy \(C+R\) và xem tín hiệu khoảng 24 tháng. Đây **không phải** workflow mà một analyst dữ liệu thực tự có, vì T/S chưa biết.

~~~python
from scipy.signal import periodogram

oracle_lowfreq = (
    frame["bookings"].to_numpy()
    - true_trend
    - true_seasonal
)

assert np.array_equal(
    oracle_lowfreq,
    true_cycle + true_residual,
)

frequencies, power = periodogram(
    oracle_lowfreq,
    fs=1.0,
    detrend="constant",
    scaling="spectrum",
)

nonzero = frequencies > 0

max_frequency = frequencies[
    nonzero
][np.argmax(power[nonzero])]

candidate_period = 1/max_frequency

assert np.isclose(
    candidate_period, 24.0
)

print(
    "Peak period (oracle residualized):",
    candidate_period,
    "months",
)
~~~

Trong dữ liệu **được cài chu kỳ 24 tháng**, có đỉnh tại 24 tháng là **điều ta mong đợi**. Nhưng:

- Tần số của periodogram bị giới hạn bởi **độ dài quan sát (48)** và sample interval.
- Hai chu kỳ quan sát không đủ để chứng minh tần số bền vững.
- Nếu de-trend/deseason bằng estimate thay oracle, đỉnh có thể khác.
- Nhiều chu kỳ/structural breaks có thể tạo spectral leakage.
- Chọn period tối ưu bằng chính series rồi đánh giá cùng series là **data snooping**.
- Một đỉnh phổ **không nói nguyên nhân kinh tế hoặc công đoạn vận hành**.

### 21.3. Nếu cần một biến cycle trong mô hình dự báo

Có thể đưa một giả thuyết sóng 24 tháng vào regression hoặc state-space model, **đặt period trước hoặc chỉ tune trên training data** và kiểm dự báo tương lai. Ví dụ harmonic terms:

\[
C_t \approx
a\cos(2\pi t/24)+b\sin(2\pi t/24).
\]

Với dữ liệu thật, period có thể không cố định hoặc có đổi pha/biên độ. Một sóng đẹp trên training không đảm bảo tốt trên test.

## 22. Regression minh họa với trend + seasonal dummies + harmonic 24 tháng

Mã dưới đây chỉ dùng **36 tháng đầu (2022–2024)** để ước lượng, giữ **2025 làm holdout**. Period 24 là **giả thuyết cố tình được cung cấp từ cơ chế tạo dữ liệu**, nên đây là bài diễn giải mô hình chứ **không phải chứng minh period24 đã được phát hiện khách quan**.

### 22.1. Tạo đặc trưng chỉ dựa vào lịch và vị trí t

~~~python
# Các đặc trưng tại forecast origin đều được biết
# nếu calendar đã được xác định trước.
x_t = np.arange(48, dtype=float)

month_index = (
    frame["month_of_year"]
    .to_numpy(dtype=int)
)

# 11 tháng (Feb-Dec) làm dummy; January là baseline.
month_dummy = np.column_stack([
    (month_index == m).astype(float)
    for m in range(2, 13)
])

X = np.column_stack([
    np.ones(48),
    x_t,
    month_dummy,
    np.cos(2*np.pi*x_t/24),
    np.sin(2*np.pi*x_t/24),
])

y_values = frame["bookings"].to_numpy(dtype=float)

assert X.shape == (48, 15)

train_end = 36

# Hoàn toàn không dùng y của 2025 khi fit.
coef, *_ = np.linalg.lstsq(
    X[:train_end],
    y_values[:train_end],
    rcond=None,
)

fitted_train = X[:train_end] @ coef
pred_test = X[train_end:] @ coef

assert pred_test.shape == (12,)
assert np.isfinite(pred_test).all()
~~~

**Điểm mạnh:** việc sử dụng tháng và \(t\) tại tương lai là hợp lệ vì lịch đã biết; tham số regression chỉ fit từ 36 tháng đầu. **Điểm hạn chế:** chọn sóng 24 tháng nhờ biết cách tạo dữ liệu là **oracle hypothesis**, không là phương pháp tìm cycle không thiên lệch trên dữ liệu thật. Đừng tuyên bố model đã phát hiện “business cycle”.

### 22.2. Đánh giá trên 2025, không chỉnh tham số theo holdout

~~~python
test_actual = y_values[train_end:]

harmonic_mae = np.mean(
    np.abs(pred_test-test_actual)
)

harmonic_rmse = np.sqrt(
    np.mean(
        (pred_test-test_actual)**2
    )
)

print(
    "Illustrative harmonic MAE:",
    round(float(harmonic_mae), 2),
)

print(
    "Illustrative harmonic RMSE:",
    round(float(harmonic_rmse), 2),
)
~~~

Bài **không khẳng định các giá trị MAE/RMSE chưa chạy**. Khi thực hành, hãy so với baseline rõ ràng, ghi hạn chế sample size và kiểm xem harmonic model có thực sự hơn baseline ở test không. Nếu đã thử nhiều periods/hyperparameters rồi chọn bằng 2025, cần **một holdout mới** hoặc nested rolling evaluation.

## 23. Baselines và rolling-origin backtesting

### 23.1. Không chia random train/test các tháng

Với series tháng, một random split có thể đưa tháng 2025 vào train rồi kiểm prediction tháng 2023; điều đó làm giả bài toán dự báo vì đã dùng thông tin tương lai. Dùng **temporal holdout**:

- Train ban đầu: **2022-01 → 2024-12**, 36 tháng.
- Test: **2025-01 → 2025-12**, 12 tháng.
- Dự báo một bước tại mỗi origin, khi tháng trước đã quan sát và chốt.
- Với mô hình cần fit, tái fit theo expanding/rolling train nếu muốn **true one-step rolling origin**; không fit một lần trên cả test.
- Phân biệt **rolling one-step** với **dự báo cả 12 tháng tại origin 2024-12**, vì available information khác.

### 23.2. Naïve một bước và seasonal-naïve

**Naïve một bước:**

\[
\widehat Y^{naive}_{t|t-1}=Y_{t-1}.
\]

**Seasonal-naïve một bước (m=12):**

\[
\widehat Y^{snaive}_{t|t-1}=Y_{t-12}.
\]

Cả hai chỉ dùng quan sát quá khứ đã có ở thời điểm dự báo. Seasonal-naïve không mặc định tốt hơn naïve nếu trend/cycle và level thay đổi mạnh.

~~~python
test_positions = np.arange(36, 48)

rolling_naive = np.array([
    y_values[i-1] for i in test_positions
])

rolling_seasonal_naive = np.array([
    y_values[i-12] for i in test_positions
])

actual_2025 = y_values[test_positions]


def error_metrics(actual, forecast):
    actual = np.asarray(actual, dtype=float)
    forecast = np.asarray(forecast, dtype=float)

    assert actual.shape == forecast.shape

    error = forecast-actual

    return {
        "MAE": float(np.mean(np.abs(error))),
        "RMSE": float(np.sqrt(
            np.mean(error**2)
        )),
        "mean_error": float(np.mean(error)),
    }


naive_metrics = error_metrics(
    actual_2025, rolling_naive
)

seasonal_metrics = error_metrics(
    actual_2025, rolling_seasonal_naive
)

assert np.isclose(
    naive_metrics["MAE"],
    46.6666666666667,
)

assert np.isclose(
    seasonal_metrics["MAE"],
    111.6666666666667,
)

print("One-step naive:", naive_metrics)
print("One-step seasonal-naive:", seasonal_metrics)
~~~

Kết quả mô phỏng: **MAE naïve≈46,67 booking**, **MAE seasonal-naïve≈111,67 booking** trên 2025. Seasonal-naïve yếu hơn trong case này vì level trend/cycle khác tháng cùng tên năm trước. Điều đó **không chứng minh naïve luôn tốt hơn seasonal-naïve**; cần xem chuỗi và horizon.

### 23.3. Bảng forecast cụ thể theo tháng

| Target | Actual | Naïve \(Y_{t-1}\) | Seasonal-naïve \(Y_{t-12}\) |
|---|---:|---:|---:|
| **2025-01** | **1.220** | 1.173 | 1.193 |
| 2025-02 | 1.239 | 1.220 | 1.225 |
| 2025-03 | 1.304 | 1.239 | 1.252 |
| 2025-04 | 1.356 | 1.304 | 1.319 |
| 2025-05 | 1.430 | 1.356 | 1.354 |
| 2025-06 | 1.483 | 1.430 | 1.405 |
| **2025-07** | **1.558** | 1.483 | 1.425 |
| 2025-08 | 1.542 | 1.558 | 1.413 |
| 2025-09 | 1.505 | 1.542 | 1.329 |
| 2025-10 | 1.484 | 1.505 | 1.287 |
| 2025-11 | 1.426 | 1.484 | 1.215 |
| **2025-12** | **1.383** | 1.426 | 1.173 |

**Bảng naïve ở tháng 2025-12 dùng actual 2025-11**. Đây là **rolling one-month-ahead forecast**: sau mỗi tháng, hệ thống nhận actual mới và dự báo tháng kế tiếp. Nếu tại **2024-12** cần dự báo cả 12 tháng 2025 từ một origin, không được dùng actual tháng 2025-11 cho tháng 2025-12. Cần mô hình **multi-step forecast** hợp lệ và so riêng theo horizon.

### 23.4. Diagnostic sai số baseline

~~~python
baseline_eval = pd.DataFrame({
    "period": frame.loc[
        test_positions, "period"
    ].astype(str).to_numpy(),
    "actual": actual_2025,
    "naive": rolling_naive,
    "seasonal_naive": rolling_seasonal_naive,
})

for name in ["naive", "seasonal_naive"]:
    baseline_eval[f"err_{name}"] = (
        baseline_eval[name]
        - baseline_eval["actual"]
    )

print(baseline_eval.to_string(index=False))
~~~

Sai số được định nghĩa **forecast−actual**:

- Âm = dự báo thấp hơn thực tế.
- Dương = dự báo cao hơn thực tế.
- **Mean error** biểu thị bias theo định nghĩa này, không thể thay cho MAE.
- RMSE nhạy với điểm lệch lớn hơn MAE.
- MAPE yêu cầu actual khác 0 và có thể rất bất ổn với counts nhỏ; không dùng như metric duy nhất.
- Với mô hình intermittent demand, cân nhắc metrics theo giá trị hoạt động và chi phí dự báo sai.

## 24. Decomposition và forecasting là hai nhiệm vụ khác nhau

### 24.1. Ex-post decomposition

Khi chỉ muốn **hiểu lịch sử** 2022–2025, có thể fit STL trên toàn bộ 48 tháng và so các thành phần. Kết quả có thể thay đổi khi ta thêm tháng 2026 và **re-fit**, đặc biệt ở biên cuối. Vì vậy nên lưu decomposition version và thời điểm as-of nếu dùng để giải thích một báo cáo đã công bố.

### 24.2. Forecasting

Khi dự báo tháng tương lai:

- Chỉ dùng values tới **forecast origin**.
- Seasonal indices/STL trend phải được học **từ training window** tương ứng.
- Hướng dẫn extrapolate trend và seasonal cần model cụ thể; STL bản thân không phải một hệ forecast đầy đủ.
- Cycle dài hạn không tự dự báo được chỉ bằng việc nhìn đỉnh của nó.
- Ngoại sinh (giá, supply, campaign) chỉ được đưa vào nếu **giá trị tương lai đã biết hoặc được dự báo riêng**.
- So với baseline seasonal-naïve/naïve và mô hình không chứa cycle để tránh mô hình phức tạp không đem lại giá trị.
- Nêu **prediction intervals** hoặc scenario/uncertainty thay vì chỉ con số điểm.

Nếu quyết định là “cần dự trù 100 bộ thiết bị?”, sai số dự báo **khi đánh giá trên booking count** còn cần quy đổi sang nhu cầu kho qua thời lượng thuê, vòng quay và nguồn cung; đừng tự coi booking forecast là đơn vị tồn kho.

## 25. Trực quan hóa forecast error và giới hạn biểu đồ

~~~python
fig, ax = plt.subplots(figsize=(11, 5))

test_dates = date_index.iloc[36:]

ax.plot(
    test_dates,
    actual_2025,
    label="Actual 2025",
    marker="o",
)

ax.plot(
    test_dates,
    rolling_naive,
    label="Naïve 1-step",
    linestyle="--",
)

ax.plot(
    test_dates,
    rolling_seasonal_naive,
    label="Seasonal-naïve 1-step",
    linestyle=":",
)

ax.set_title(
    "Rolling one-step forecasts trên holdout 2025"
)
ax.set_ylabel("Booking")
ax.set_xlabel("Target month")
ax.grid(alpha=.25)
ax.legend()

plt.tight_layout()
plt.show()
~~~

Không đặt các đường forecast 2025 vào cùng chart rồi viết “chúng được dự báo từ 2024-12” nếu một đường sử dụng actual của tháng ngay trước target trong 2025. **Mốc thông tin** là phần quan trọng nhất của một biểu đồ backtest.

### 25.1. Phân tích sai số theo mùa và theo level

~~~python
baseline_eval["month"] = pd.PeriodIndex(
    baseline_eval["period"], freq="M"
).month

baseline_eval["abs_err_naive"] = (
    baseline_eval["err_naive"].abs()
)

baseline_eval["abs_err_snaive"] = (
    baseline_eval["err_seasonal_naive"].abs()
)

print(baseline_eval[[
    "period", "month",
    "abs_err_naive", "abs_err_snaive",
]].to_string(index=False))
~~~

Trong case này, 2025 có **12 tháng test**, nên chỉ một quan sát cho mỗi month-of-year trên holdout; không thể suy metric ổn định “tháng 7 dự báo tốt/xấu hơn tháng 1” từ một năm test. Muốn đo hiệu suất theo tháng/mùa cần rolling backtest qua nhiều năm và mô hình phù hợp độ trưởng thành dữ liệu.

## 26. Lỗi dữ liệu có thể giả làm trend, seasonal, cycle hoặc residual

| Lỗi/thay đổi | Trông giống gì? | Kiểm tra |
|---|---|---|
| Đổi định nghĩa confirmed giữa hai năm | Trend/level shift giả | Metric contract/version |
| Đổi timezone hoặc calendar cutoff | Peak theo tháng/ngày giả | Event UTC→local→period logic |
| Tháng 02 ít ngày hơn | Seasonal thấp giả | Per open day/operating-day rate |
| Thiếu event trong một kỳ | Negative residual/outlier | Ingestion watermark và completeness |
| Duplicate booking IDs | Positive outlier/step | Unique IDs and dedup |
| Backfill diễn ra sau close | Historical trend thay đổi | Snapshot/as-of version |
| Cửa hàng đóng một đợt | Cycle/shock | Operational calendar/closure |
| Chuyển traffic từ web sang app | Segment trend khác | Tổng + từng channel |
| SKU mới được mở bán | Structural break/growth | Product mix and launch dates |
| Campaign lặp lại tháng cố định | Seasonality hoặc event effect | Marketing calendar, intervention flags |
| Promo chỉ một năm | Outlier/level impact | Known campaign/event metadata |
| Chỉ tính business days | Seasonal shape đổi | Exposure/denominator and offsets |
| Missing bị fill 0 | Seasonal trough giả | Distinguish missing vs true zero |
| Count âm trong data | Không hợp lý nếu pure booking count | Returns/events type mapping |
| Đơn hàng canceled hồi tố | Historical count reclassification | Snapshot and booking state definition |
| Nhầm booking-value với booking-count | Biên độ và đơn vị sai | Metric type/unit QA |

### 26.1. Missing không phải zero

Một tháng **không có record** có thể là:

- **True zero:** có xác nhận hệ thống hoạt động và không có booking.
- **Missing observation:** job không chạy, nguồn chưa trả hoặc bảng chưa cập nhật.
- **Partial month:** kỳ mới đi được một phần.
- **Not applicable:** dịch vụ/sản phẩm chưa mở hoặc đã đóng.

Không tự dùng `fillna(0)` trên chuỗi missing rồi gọi là “tháng thấp điểm”. Nếu cần imputation, ghi lý do và độ bất định, **không dùng thông tin tương lai trong backtest**.

### 26.2. Một kiểm tra dữ liệu tháng đơn giản

~~~python
month_index = pd.period_range(
    frame["period"].min(),
    frame["period"].max(),
    freq="M",
)

observed_periods = pd.PeriodIndex(
    frame["period"], freq="M"
)

missing_months = month_index.difference(
    observed_periods
)

assert len(missing_months) == 0
assert len(observed_periods.unique()) == 48

assert frame["bookings"].ge(0).all()
assert frame["bookings"].map(
    lambda v: isinstance(v, (int, np.integer))
).all()
~~~

Trong production, **bảng tổng tháng** có thể đã impute hoặc làm tròn trước. Để QA sâu phải kiểm event lineage, timezone, trạng thái confirmed và completeness tại nguồn, không chỉ tin dãy 48 số cuối.

## 27. Calendar effects và điều chỉnh đơn vị quan sát

Một count theo tháng chịu tác động của số ngày:

\[
\mathrm{BookingPerOpenDay}_t
=\frac{\mathrm{Booking}_t}
{\mathrm{OperatingDays}_t},
\]

nếu operating days được đo đúng. Có thể phân tích song song count và daily rate:

- Count quan trọng khi dự trù **tổng năng lực** của tháng.
- Rate giúp so mức hoạt động khi tháng có 28/30/31 ngày hoặc số ngày nghỉ khác.
- Nếu chỉ một phần tháng mở dịch vụ, rate có thể bất thường và cần chú thích.
- Rate không thay booking count trong việc tính tổng confirmed transactions.
- Nếu số ngày hoạt động bằng 0, rate **không xác định**; phải nói dịch vụ không mở, không gán giá trị tùy ý.

### 27.1. Minh họa phụ về hiệu ứng chiều dài tháng

Hai tháng hư cấu **độc lập với bộ 48 tháng chính**:

- Tháng A có **280 booking/28 ngày mở**, tức **10 booking/ngày**.
- Tháng B có **310 booking/31 ngày mở**, cũng **10 booking/ngày**.

Tổng count B cao hơn A **30 booking**, nhưng **rate không đổi**. Nếu đặt nhiệm vụ là “tăng trưởng nhu cầu theo ngày có tăng không?”, đọc count raw là chưa đủ. **Không cộng 280 hay 310 vào tổng 59.280** của case chính.

## 28. Nếu có nhiều mùa vụ cùng lúc

Với series theo **giờ**, có thể đồng thời có:

- Mùa trong ngày: **24 giờ**.
- Mùa trong tuần: **168 giờ**.
- Mùa theo tháng/năm: không cố định số giờ tuyệt đối vì lịch.
- Lễ tết, ngày nghỉ, campaign/giá và sự kiện đặc biệt.

Một STL `period=24` không mô hình đầy đủ cả weekly effect. Có thể cân nhắc:

- **MSTL** (multi-seasonal STL) nếu công cụ/version hỗ trợ và dữ liệu đủ dài.
- Regression với Fourier/calendar terms cho nhiều frequencies.
- SARIMAX/structural time series với exogenous regressors.
- TBATS hoặc các mô hình hỗ trợ complex seasonality.
- Hourly/day-of-week/holiday dummy với kiểm sample size.
- Count models và offsets nếu count nhỏ hoặc exposure biến thiên.

**Đừng trộn 12 với 7 một cách vô nghĩa:** period là **số quan sát** trên một vòng mùa vụ, không là “12 tháng bất kể grain”. Monthly series=12 cho năm, daily series≈7 cho tuần, hourly series≈24 cho ngày. Yearly seasonality trên daily cần xử lý ngày nhuận, lịch nghỉ và nhiều biến calendar.

## 29. Structural break có thể vô hiệu hóa mô hình phân rã lịch sử

Một ví dụ giả định:

- Từ 01/2024, sản phẩm mở vùng mới, confirmed booking count tăng **200/tháng**.
- Nếu không lưu metadata launch, decomposition có thể đưa phần tăng này vào trend.
- Một mô hình extrapolate trend có thể nhầm **bước nhảy cố định** với **tốc độ tăng mới**.
- Một mẫu “cao trong 2024–2025” không tự chứng minh cycle 24 tháng.

Giải pháp:

1. Ghi event/change-point metadata có thời điểm hiệu lực.
2. Kiểm cùng scope/segment trước và sau.
3. Xem piecewise trend/intervention terms khi có căn cứ.
4. Test trên các thời điểm sau break, không chỉ fit trước break.
5. Dùng scenario cho thay đổi supply/policy chưa chắc chắn.
6. Đánh giá chất lượng dự báo sau khi định nghĩa metric đã đổi.

Thực tế một **cycle** có thể biến thiên biên độ/chu kỳ, và một **break** có thể làm mô hình cũ không còn thích hợp. Đừng ép mọi dao động dài vào một thành phần cố định.

## 30. Từ decomposition tới khuyến nghị vận hành

Giả sử bộ dữ liệu 48 tháng chỉ là công cụ demo. Một memo phù hợp cho đội vận hành nên nói:

> Trong chuỗi **booking confirmed hư cấu 2022–2025**, tổng là **59.280**, trung bình **1.235/tháng**. Quy tắc sinh dữ liệu đặt mức nền tăng **10 booking/tháng**, cộng mùa vụ cao tháng 7 (**+130**), thấp tháng 12 (**−130**), một sóng 24 tháng được cài sẵn và phần dư nhỏ. Các bảng tổng theo năm tăng từ **12.710 (2022)** lên **16.930 (2025)**, nhưng không phải toàn bộ chênh theo năm là trend thuần. Khi đóng vai analyst chỉ thấy dữ liệu quan sát, STL với period 12 mô tả được trend/seasonal/remainder nhưng **không tách riêng cycle có bảo đảm**; hai vòng 24 tháng không đủ chứng minh business cycle thật. Backtest một bước trên 2025 cho naïve MAE khoảng **46,67 booking**, seasonal-naïve MAE khoảng **111,67** trong đúng bộ ví dụ; không khẳng định baseline đó sẽ thắng cho series khác. Trước khi lập kế hoạch kho/nguồn cung, cần kiểm calendar days, thay đổi phạm vi sản phẩm, outliers, khả năng backfill và prediction uncertainty theo horizon.

Memo này tách **sự thật mô phỏng**, **ước lượng từ quan sát** và **hành động thật cần dữ liệu**. Không lấy biểu đồ decomposition làm cơ sở tuyên bố một chiến dịch marketing gây tăng trưởng.

### 30.1. Các bước hành động có thể triển khai khi có dữ liệu thật

1. Data engineering định nghĩa **event confirmed**, UTC→local period, duplicate logic và snapshot.
2. Analytics dựng một bảng **monthly cohort** có các dimension ổn định.
3. EDA kiểm trend, seasonal, calendar days, structural events và outliers.
4. Dùng STL/MA/seasonal subseries làm **lớp mô tả**, không thần thánh hóa cycle.
5. Product/Operations cung cấp metadata về campaign, inventory, supply change và pricing.
6. Forecasting so baselines và models trên **rolling origins**, theo horizon cần quyết định.
7. Planning chuyển forecast booking thành nhu cầu supply theo **durations/utilization**, có scenario và safety stock.
8. Finance/Operations kiểm chi phí của over/under-supply, không chỉ MAE.
9. Theo dõi prediction intervals, actual error, drift, delayed-data và model retraining.
10. Với câu hỏi tác động của campaign/price, dùng **causal design** riêng, không suy từ decomposition.

## 31. SQL minh họa: tạo chuỗi tháng từ event grain

Ở phần Python, 48 monthly bookings được **sinh trực tiếp** để học decomposition. Trong sản phẩm thật, nhà phân tích thường bắt đầu từ **event-level booking records**. SQL dưới đây là **minh họa với schema giả định**, không khẳng định đây là bảng hiện có:

- `demo.booking_events` có `event_id, booking_id, event_name, occurred_at`.
- `occurred_at` là `TIMESTAMPTZ` có timezone semantics rõ.
- `booking_confirmed` có thể phát trùng/retry nên cần xác định **first authoritative confirmed** theo policy.
- Một booking chỉ được tính **một lần** trong kỳ confirmed đầu tiên theo contract của câu hỏi.
- Không tự dự đoán từ schema này cách xử lý re-confirmation, cancellation, refund, partial fulfillment hay doanh thu.

### 31.1. Từ events sang tháng địa phương, giữ missing khác true zero

~~~sql
WITH confirmed_events AS (
    SELECT
        booking_id,
        event_id,
        occurred_at,
        ROW_NUMBER() OVER (
            PARTITION BY booking_id
            ORDER BY occurred_at ASC, event_id ASC
        ) AS rn
    FROM demo.booking_events
    WHERE event_name = 'booking_confirmed'
      AND booking_id IS NOT NULL
      AND event_id IS NOT NULL
      AND occurred_at IS NOT NULL
),
one_confirmed_per_booking AS (
    SELECT
        booking_id,
        occurred_at
    FROM confirmed_events
    WHERE rn = 1
),
month_dim AS (
    SELECT generate_series(
        DATE '2022-01-01',
        DATE '2025-12-01',
        INTERVAL '1 month'
    )::date AS month_start
),
monthly AS (
    SELECT
        DATE_TRUNC(
            'month',
            occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        COUNT(*) AS confirmed_bookings
    FROM one_confirmed_per_booking
    WHERE occurred_at >=
          TIMESTAMPTZ '2022-01-01 00:00:00+07'
      AND occurred_at <
          TIMESTAMPTZ '2026-01-01 00:00:00+07'
    GROUP BY 1
)
SELECT
    d.month_start,
    m.confirmed_bookings,
    (m.month_start IS NOT NULL) AS has_source_row
FROM month_dim d
LEFT JOIN monthly m
  ON m.month_start = d.month_start
ORDER BY d.month_start;
~~~

**Không dùng `COALESCE(m.confirmed_bookings, 0)` ngay khi chưa biết tháng đó có nguồn **hoàn chỉnh** hay không.** Một tháng không có bất kỳ event nào trong bảng tổng có thể là không hoạt động, nhưng cũng có thể là ingestion thiếu. Sau khi event lineage và close/snapshot xác nhận tháng không có booking, mới gán true zero theo contract.

**Không khẳng định query này sẽ trả tổng 59.280** nếu database không chứa 48 tháng dữ liệu giả lập. Bảng `demo.booking_events` chỉ là **mô hình dữ liệu giả định**; 59.280 là tổng được tạo bằng Python trong bài, không phải output từ một database đã được chạy.

### 31.2. Nếu booking có nhiều lần xác nhận

Nếu một booking bị canceled rồi re-confirmed, quy tắc “first confirmation ever” có thể khác với yêu cầu kinh doanh “confirmed bookings active at period end”. Những lựa chọn:

- **First-confirmed count**: booking được xác nhận lần đầu trong tháng.
- **Confirmed event count**: số event confirmation, có thể lớn hơn số booking.
- **Net confirmed at snapshot**: trạng thái được tái dựng sau cancellation/reconfirmation.
- **Final completed count**: booking hoàn tất dịch vụ, một metric khác.

Phải **chọn một định nghĩa** trước khi group; không dùng `DISTINCT booking_id` để che việc đã đổi định nghĩa KPI.

### 31.3. Tại sao không tự diễn giải dữ liệu điểm 0?

Trong series booking, tháng có **0** có thể hợp lệ khi một dịch vụ hoàn toàn mới chưa có khách. Nhưng STL trên count bằng 0, log transform, MAPE và một số percent change cần xử lý riêng. Nếu gán 0 cho một tháng bị gián đoạn log events, model học một “mùa thấp điểm” không có thật.

## 32. Phân biệt decomposition, mô hình dự báo và phân tích nhân quả

Ba nhiệm vụ thường liên quan nhưng **không thay thế nhau**.

| Câu hỏi | Nhiệm vụ | Output phù hợp | Không nên khẳng định |
|---|---|---|---|
| “Booking có pattern tháng 7 cao không?” | **Mô tả/Decomposition** | Seasonal component + số quan sát | “Mùa hè gây tăng 130 booking” |
| “Tháng 7 năm sau bao nhiêu booking?” | **Forecasting** | Distribution/interval forecast | Point forecast chắc chắn |
| “Nếu tăng quảng cáo, số booking tăng bao nhiêu?” | **Causal inference** | Lift với giả định/thử nghiệm | Suy trực tiếp từ STL trend |
| “Một giai đoạn chậm hơn trước có gì bất thường?” | **Monitoring** | Residual/forecast errors và QA | Mọi outlier là gian lận |
| “Nên dự trù bao nhiêu thiết bị?” | **Decision analytics** | Forecast + utilization + costs | Booking forecast = tồn kho cần mua |

### 32.1. Một ví dụ không được kết luận

Sai:

> “STL cho trend tháng 2025 tăng, do đó chiến dịch quảng cáo khởi động tháng 01/2025 đã tạo ra tăng trưởng.”

Không có counterfactual. Cùng lúc còn có mùa vụ, supply change, pricing, competitor, mix khách hoặc một dịch chuyển mức nền tự nhiên. Một mô hình phân rã chỉ **mô tả** chuỗi thực tế.

Cách nói có căn cứ:

> “Đường trend ước lượng của chuỗi mô phỏng tăng trong giai đoạn quan sát, nhưng decomposition không tách được tác động riêng của quảng cáo. Nếu muốn ước lượng tác động, cần thiết kế thực nghiệm/geo-lift hoặc quasi-experiment với giả định được kiểm và outcome cùng scope.”

### 32.2. Dấu hiệu residual có thể giúp phát hiện sự cố nhưng chưa giải thích nguyên nhân

Giả sử residual âm lớn sau một ngày backend lỗi, đây có thể là:

- Giảm booking thật vì trải nghiệm lỗi.
- Thiếu event ingestion nên số booking được ghi giảm.
- Booking được ghi vào tháng sau do clock/settlement delay.
- Mùa vụ chưa được mô hình đúng.
- Một outlier do data migration.

Phải **kiểm lineage trước rồi mới quyết định**. Không phân công đội marketing “chịu trách nhiệm” từ một residual trên dashboard.

## 33. Thiết kế báo cáo và quy trình vận hành

### 33.1. Dashboard nên hiển thị cùng lúc

| Hạng mục | Gợi ý chỉ số/biểu đồ | Ghi chú bắt buộc |
|---|---|---|
| **Level/Trend** | Booking count, rolling 12, STL trend | Unit và mốc close |
| **Seasonality** | Chỉ số tháng theo năm, STL seasonal, seasonal subseries | Mẫu số và period=12 |
| **Cycle/Long wave** | Trend-cycle view, giả thuyết chu kỳ, event annotations | Không khẳng định độ dài chắc chắn |
| **Remainder** | STL resid + diagnostics, outlier table | Có thể còn cycle |
| **Forecast performance** | Rolling MAE/RMSE/bias, error by horizon | Available information at origin |
| **Data quality** | Missing months, duplicates, late/backfilled events | True zero khác missing |
| **Business signals** | Active days, campaign/supply calendar, product mix | Causal caveats |
| **Decision** | Capacity scenarios, bounds, risk tolerances | Forecast uncertainty |

### 33.2. Hành động không dựa duy nhất vào một peak/trough

Nếu booking tháng 7 thường cao theo dữ liệu:

1. Kiểm **số ngày hoạt động** và tình trạng nguồn cung so với năm trước.
2. Xem seasonality ổn định qua nhiều năm và phân khúc.
3. Kiểm giá trị đơn, số ngày thuê, cancellations/returns.
4. Dự báo theo horizon cần lập lịch (1, 3 hay 6 tháng).
5. Chuyển count forecast thành nhu cầu thiết bị/ca trực với thời gian phục vụ.
6. Lập các kịch bản theo bất định của cycle và shocks.
7. Đo cost of under/over-planning, không tối ưu chỉ MAE.
8. Cập nhật khi data close/backfill với version.
9. Đánh giá forecast errors theo tháng và hiệu chỉnh mô hình khi bị drift.
10. Không mô tả kết quả mô phỏng như KPI công ty thật.

### 33.3. Thông điệp cho lãnh đạo

Trong case, **sự thật do người tạo đặt vào** là mức nền tăng 10 booking/tháng, mùa vụ +130 tháng 7 và −130 tháng 12, dao động dài 24 tháng và phần dư 48 số. Trong công việc thực tế, analyst chỉ quan sát 48 booking counts theo tháng, nên cần **ước lượng** và chấp nhận **bất định**. Một thuật toán tốt không thay thế được hiểu biết về **metric, lịch, supply, calendar, campaign và thay đổi cấu trúc**.

## 34. Bài tập thực hành

### Đề bài

Chỉ dùng **48 tháng booking hư cấu 2022–2025** theo công thức \(Y_t=T_t+S_{t\bmod12}+C_{t\bmod24}+R_t\) trong mục 5, trừ khi câu hỏi nêu tình huống **độc lập**. Không cộng ví dụ count 280/310 ngày mở, hồi tố event hoặc giả định launch vùng vào tổng 59.280. Nếu tính phần trăm, ghi rõ mẫu số và nếu có forecast, ghi rõ **origin/horizon**. Với câu hỏi cycle/trend, phân biệt **true components được đặt sẵn** và **ước lượng từ Y**.

1. Trong bài, `confirmed_bookings` được định nghĩa với grain và kỳ như thế nào?
2. Vì sao không thay confirmed bookings bằng revenue hoặc count page views khi so seasonality?
3. Viết công thức additive decomposition bốn thành phần và giải thích \(T,S,C,R\).
4. Tính \(Y\) tháng **2022-01** từ bốn thành phần đã công bố.
5. Tính \(Y\) tháng **2025-07**, ghi rõ \(T,S,C,R\).
6. Tính \(Y\) tháng **2025-12**, phân tích phần lệch khỏi \(T\).
7. Tổng 12 chỉ số mùa vụ \(S_m\) là bao nhiêu? Điều đó có ý nghĩa gì?
8. Tổng 24 giá trị \(C_k\) là bao nhiêu? Điều đó chứng minh được gì và không chứng minh được gì?
9. Tổng/giới hạn min–max của 48 residuals đã đặt sẵn là bao nhiêu?
10. Tính tổng booking toàn bộ 48 tháng và trung bình mỗi tháng.
11. Tính tổng booking các năm 2022, 2023, 2024, 2025.
12. Vì sao trung bình \(Y\) của toàn bộ 48 tháng bằng trung bình \(T\) **trong bộ mô phỏng này**?
13. Tháng nào có booking nhỏ nhất/lớn nhất, theo giá trị đã tạo?
14. Mức true trend tháng đầu và tháng cuối khác nhau bao nhiêu booking?
15. Booking 2022-07 và 2022-08 khác nhau bao nhiêu?
16. Tính MoM từ 2022-07 tới 2022-08, và giải thích vì sao MoM âm không chứng minh trend âm.
17. Tính YoY tuyệt đối và phần trăm 2023-01 so 2022-01.
18. Phân rã chênh 2023-01 và 2022-01 theo \(\Delta T,\Delta S,\Delta C,\Delta R\).
19. Tính chênh 2024-01 với 2022-01; vì sao cycle triệt tiêu?
20. Tính YoY phần trăm 2024-01 so 2023-01; giải thích vì sao tỷ lệ này không là trend growth thuần.
21. Tháng nào có seasonal index cao/thấp nhất và khoảng peak–trough là bao nhiêu?
22. Với \(t=0,12,24,36\), các giá trị true cycle \(C_t\) là gì?
23. Vì sao **48 tháng chỉ chứa hai vòng 24 tháng** chưa đủ để kết luận có business cycle thật ổn định?
24. Phân biệt seasonal calendar và cycle dài hạn; có thể có seasonality nhiều năm không?
25. Một residual có mean=0 có tự là white noise không? Cần kiểm gì?
26. Vì sao tách trend và cycle không duy nhất nếu thiếu ràng buộc mô hình?
27. Moving average trailing 12 tháng tại **2022-12** bằng bao nhiêu?
28. Moving average trailing 12 tháng tại **2025-12** bằng bao nhiêu?
29. Vì sao centered moving average có thể gây look-ahead leakage trong forecasting?
30. Khi fit STL cho chuỗi monthly, dùng period nào cho mùa năm? STL cho mấy thành phần chính?
31. Vì sao STL remainder không nhất thiết bằng true residual \(R_t\) trong ví dụ?
32. Trong mô hình multiplicative, với seasonal factor 1,2 thì level 1.000 và 2.000 cho giá trị sau mùa vụ là bao nhiêu?
33. Vì sao log transform gặp vấn đề với zero booking và count âm?
34. Nêu ít nhất năm residual diagnostics nên kiểm.
35. ACF ở lag12 có thể gợi ý điều gì và vì sao raw ACF có thể gây hiểu lầm?
36. Trên oracle \(Y-T-S=C+R\), peak periodogram giả định ở bao nhiêu tháng? Có chứng minh cause không?
37. Xác định train/test và sample size trong rolling one-step backtest của bài.
38. Dự báo naïve và seasonal-naïve cho **2025-01** là bao nhiêu?
39. Dự báo naïve và seasonal-naïve cho **2025-07** là bao nhiêu?
40. Dự báo naïve và seasonal-naïve cho **2025-12** là bao nhiêu?
41. Tính MAE của baseline naïve và seasonal-naïve trên 2025.
42. Tổng absolute errors của mỗi baseline trên 12 tháng là bao nhiêu?
43. Tính mean error/bias theo quy tắc **forecast−actual** của hai baselines.
44. Tính RMSE xấp xỉ của hai baselines và giải thích vì sao RMSE nhạy với extreme errors.
45. Vì sao seasonal-naïve thua naïve trong đúng bộ mô phỏng nhưng không cho kết luận phổ quát?
46. Tại sao dự báo 2025-12 bằng actual 2025-11 là hợp lệ cho **rolling one-step**, nhưng không hợp lệ cho **12-step forecast từ 2024-12**?
47. Trong event SQL của bài, vì sao phải deduplicate booking_id trước khi aggregate?
48. Vì sao `NULL` ở bảng tháng không được tự chuyển thành số 0?
49. Trong tình huống phụ 280 booking/28 ngày mở và 310 booking/31 ngày mở, per-open-day rates khác nhau không?
50. Nếu từ 01/2024 sản phẩm mở thêm vùng và tăng level 200 booking/tháng, đó có thể là cycle hay một loại thay đổi cấu trúc nào?
51. Với dữ liệu theo giờ, mô tả hai seasonalities thường có và số quan sát mỗi chu kỳ.
52. Nếu đưa campaign spend làm biến exogenous cho forecast, cần kiểm điều gì về thời điểm dữ liệu sẵn có?
53. Một residual âm lớn xuất hiện sau outage. Nêu ít nhất ba giả thuyết và cách kiểm.
54. Một decomposition cho thấy trend tăng sau chiến dịch; có thể kết luận chiến dịch **gây** tăng không? Cần phương pháp nào?
55. Viết memo 7–9 câu cho quản lý vận hành, nêu dữ liệu, bốn thành phần, điểm khó tách cycle, backtest, giới hạn và đề xuất hành động.

## 35. Gợi ý tự đối chiếu và đáp án

Các đáp án dưới đây áp dụng **đúng bộ mô phỏng**. Khi dùng dữ liệu thật, bốn thành phần T/S/C/R **không được biết sẵn** như trong bài; thuật toán có thể chỉ ước lượng một phần và phải kèm bất định.

1. **Một row trên một tháng hoàn chỉnh**, `confirmed_bookings` là số booking IDs được xác nhận lần đầu theo metric contract; tháng theo kỳ báo cáo Việt Nam, từ **2022-01 đến 2025-12**, 48 giá trị.
2. Page views đo traffic, revenue đo tiền và có recognition/currency; không có cùng numerator, grain và thời điểm như booking counts. Seasonality giữa các metric có thể khác.
3. \(Y_t=T_t+S_t+C_t+R_t\): T là xu hướng mức nền, S là mùa vụ gắn lịch, C là dao động dài hạn, R là phần còn lại dưới model. Đây là decomposition theo giả định.
4. \(T_0=1000,S_{01}=-100,C_0=+50,R_0=-12\), nên \(Y_{2022-01}=\boxed{938}\).
5. Tháng 2025-07 có \(t=42\), \(T=1420,S=+130,C=0,R=+8\), nên \(Y=\boxed{1558}\).
6. 2025-12 \(t=47\): \(T=1470,S=-130,C=+48,R=-5\), \(Y=\boxed{1383}\). Phần lệch khỏi trend \(S+C+R=-87\).
7. \(\sum_{m=1}^{12}S_m=\boxed{0}\), là quy ước **chuẩn hóa additive** để seasonal không làm đổi trung bình trong trọn 12 tháng. Không phải luật áp cho mọi dữ liệu thật.
8. \(\sum_{k=0}^{23}C_k=\boxed{0}\). Nó mô tả sóng được xây dựng quanh 0, không chứng minh thị trường thật có chu kỳ 24 tháng hay chu kỳ sẽ lặp.
9. \(\sum_{t=0}^{47}R_t=\boxed{0}\), min **−12**, max **+13**. Tổng 0 chưa chứng minh độc lập, phân phối chuẩn hay white noise.
10. Tổng \(Y=\boxed{59.280}\); mean \(59.280/48=\boxed{1.235}\) booking/tháng.
11. Tổng năm: **2022=12.710, 2023=14.050, 2024=15.590, 2025=16.930**.
12. \(T_0=1000,T_{47}=1470\) nên mean linear trend \((1000+1470)/2=1235\). Bốn vòng 12-month S, hai vòng 24-month C và 48 residuals có tổng 0; do đó mean observed bằng mean T **trong đúng case này**.
13. Min **931 tại 2022-12**; max **1.558 tại 2025-07**.
14. \(T_{47}-T_0=1470-1000=\boxed{470}\) booking. Đó là thay đổi **true trend đã đặt**, không phải toàn bộ thay đổi observed giữa hai tháng.
15. Tháng 07/2022 **1.194** vs 08/2022 **1.164**: giảm **30 booking**.
16. MoM \((1164/1194)-1≈\boxed{-2,51\%}\). Trend vẫn tăng 10 giữa hai tháng; observed giảm do seasonal/cycle/residual hợp lại.
17. Jan2023=976 vs Jan2022=938 → \(\Delta Y=\boxed{+38}\), YoY \(38/938≈\boxed{+4,05\%}\).
18. \(\Delta T=+120,\Delta S=0,\Delta C=-100,\Delta R=+18\); tổng \(120-100+18=\boxed{+38}\).
19. Jan2024=1193 vs Jan2022=938 → \(\Delta Y=\boxed{+255}\) = **+240 trend+0 season+0 cycle+15 residual**. True cycle có period24 nên C ở hai mốc giống nhau.
20. Jan2024 vs Jan2023: \((1193-976)/976=217/976≈\boxed{+22,23\%}\). Ngoài trend còn có C chuyển từ −50 sang +50 và R khác, nên không thuần trend.
21. Seasonal peak **tháng 7 +130**, trough **tháng 12 −130**; chênh peak–trough **260 booking** theo true seasonal component.
22. \(C_0=+50,C_{12}=-50,C_{24}=+50,C_{36}=-50\); chu kỳ được gán lặp hai lần.
23. Mới có hai vòng; một chuỗi tương tự có thể xuất hiện từ trend biến dạng, break, events hoặc noise tần số thấp. Thời gian dài hơn và kiểm ngoài mẫu/ngoại sinh mới giúp tăng độ tin cậy.
24. Seasonality lặp theo lịch/period được biết; cycle thường dao động dài hơn, độ dài/pha không chắc theo lịch. Mẫu lặp hai năm theo lịch ổn định cũng có thể được mô hình như multi-year seasonality; cách gọi cần nhất quán với giả định và mục tiêu.
25. **Không**. Cần kiểm ACF/residual autocorrelation, pattern theo thời gian/mùa, variance theo level, outliers, distribution/tails, sign runs và forecast errors ngoài mẫu.
26. Với một hàm chậm \(h_t\), thay \(T'_t=T_t+h_t\) và \(C'_t=C_t-h_t\) vẫn giữ nguyên \(Y\). Chỉ khi có restrictions/smoothing/prior/exogenous info mới nhận dạng một cách cụ thể.
27. Trailing MA12 tháng 2022-12 = tổng 2022/12 = \(12.710/12≈\boxed{1.059,17}\) booking.
28. Trailing MA12 tháng 2025-12 = tổng 2025/12 = \(16.930/12≈\boxed{1.410,83}\) booking.
29. Centered MA tại t dùng cả quan sát **sau t**, chưa có ở origin khi dự báo t. Nó có thể dùng mô tả ex post, **không làm forecasting features có sẵn trong quá khứ**.
30. Dùng **period=12** với monthly series muốn phân mùa theo năm. STL chuẩn cho **trend, seasonal, remainder**; không tự tách một cycle độc lập.
31. Sóng C 24 tháng có thể bị STL trend smoother hấp thụ hoặc rơi vào remainder; season cũng được **ước lượng**, không biết trước. Nên \(\widehat R\) khác R thật do người tạo dữ liệu đặt.
32. \(1000×1,2=\boxed{1200}\); \(2000×1,2=\boxed{2400}\). Biên độ theo mùa tuyệt đối tăng cùng level, khác additive seasonal +constant.
33. \(\log0\) không xác định, log số âm không thuộc số thực. Cần mô hình/transform phù hợp, không ngầm thêm hằng số rồi giữ nguyên cách diễn giải.
34. Ví dụ residual mean/bias, ACF còn lag12/24, variance theo level, outliers, sign runs, heavy tails, thay đổi cấu trúc, kiểm với event metadata và forecast errors ngoài mẫu.
35. ACF lag12 có thể gợi mùa năm, nhưng **raw trend** làm autocorrelation nhiều lag tăng và cycle/break có thể tạo đỉnh. Dùng detrending/diagnostics và thận trọng với lag dài/sample nhỏ.
36. Periodogram trên **oracle \(Y-T-S=C+R\)** có peak gần **24 tháng** vì người tạo cố ý cài sóng đó. Không chứng minh tác động của yếu tố kinh tế hay chu kỳ tương lai.
37. Train **2022-01 → 2024-12 =36 tháng**; test **2025-01 → 2025-12 =12 tháng**. Với rolling one-step, mỗi target chỉ dùng data tới tháng trước.
38. Target 2025-01 actual **1.220**; naïve = **1.173** (2024-12); seasonal-naïve = **1.193** (2024-01).
39. Target 2025-07 actual **1.558**; naïve = **1.483** (2025-06); seasonal-naïve = **1.425** (2024-07).
40. Target 2025-12 actual **1.383**; naïve = **1.426** (2025-11); seasonal-naïve = **1.173** (2024-12).
41. MAE naive \(≈\boxed{46,67}\) booking; seasonal-naïve \(≈\boxed{111,67}\) trên 12 target tháng 2025 với one-step origins.
42. Tổng absolute errors naïve = **560 booking**, seasonal-naïve = **1.340 booking**; chia 12 ra MAE.
43. Mean error **forecast−actual** naïve = **−17,50 booking**; seasonal-naïve = **−111,67 booking**. Dấu âm thể hiện dự báo thấp hơn actual trung bình trong 2025 theo đúng định nghĩa.
44. RMSE naïve \(≈\boxed{50,57}\), seasonal-naïve \(≈\boxed{132,16}\) booking. Do **bình phương sai số**, một tháng sai rất lớn đóng góp không tương xứng vào RMSE.
45. Trong 2025, level/cycle khiến cùng tháng năm trước thấp hơn actual nhiều, nên seasonal-naïve underforecast liên tục; naïve theo sát level mới hơn. Với series khác có seasonal mạnh và trend ổn định, seasonal-naïve có thể tốt hơn.
46. Rolling one-step tháng 2025-12 được dự báo khi tháng 2025-11 đã có actual. Nếu cố định origin 2024-12 để dự báo 12 bước, actual 2025-11 **chưa biết**; dùng nó là look-ahead leakage.
47. Retry/duplicate confirmation events có thể khiến một booking được đếm nhiều lần; phải khóa booking ID và thời điểm event có thẩm quyền theo **metric contract**, không chỉ COUNT events.
48. NULL có thể là ingestion missing, tháng chưa close hoặc source lỗi, khác true zero. Phải xác minh completeness/snapshot trước khi thay số 0 hoặc impute.
49. \(280/28=\boxed{10}\), \(310/31=\boxed{10}\) booking/ngày mở; rate bằng nhau dù tháng B có total nhiều hơn 30 booking.
50. Tăng mức từ thời điểm mở vùng là **level shift/structural break** có event date, không tự là cycle lặp. Nên có change-point/intervention metadata và test scope.
51. Hourly series thường có **daily seasonality 24 observations** và **weekly 168 observations**; lịch ngày lễ/năm có độ dài không luôn bằng một số giờ cố định.
52. Chỉ dùng campaign spend **đã biết tại forecast origin**, hoặc biến tương lai được lập kế hoạch/dự báo riêng, không chèn actual spend sau khi tháng kết thúc. Cần xác định lag và causal/endogeneity limitations.
53. Ví dụ booking thật giảm do lỗi; missing events do ingestion; event timestamp bị dời kỳ; hoặc model chưa điều chỉnh mùa vụ. Kiểm payment/order truth, event ingestion watermark, UTC→local mapping và incident log theo quyền được phép.
54. **Không.** Decomposition chỉ mô tả chuỗi; cần randomized/geographic lift hoặc quasi-experiment với giả định nhận dạng rõ, baseline và outcome phù hợp, báo uncertainty/guardrails.
55. Ví dụ memo: “Chúng tôi phân tích **48 tháng booking confirmed mô phỏng** từ 2022–2025, tổng **59.280** và trung bình **1.235/tháng**. Cơ chế tạo dữ liệu có **trend tăng 10 booking/tháng**, mùa vụ tháng 7 **+130**, tháng 12 **−130**, một sóng dài 24 tháng và phần dư nhỏ. Tổng theo năm tăng từ **12.710** lên **16.930** nhưng chênh không chỉ do trend. STL với period12 có thể tách seasonal/trend/remainder, song không tách riêng cycle một cách chắc chắn. Hai vòng 24 tháng không đủ chứng minh business cycle bền vững ngoài đời. Trên rolling one-step holdout 2025, naïve có MAE **46,67**, seasonal-naïve **111,67**, riêng trong bộ này. Trước khi lập kế hoạch nguồn cung, cần kiểm tháng đủ kỳ, calendar days, scope sản phẩm, outliers và backfill. Hãy dùng forecast theo đúng horizon với khoảng bất định, không xem decomposition là bằng chứng quảng cáo gây tăng trưởng.”

## 36. Checklist kiểm tra trước khi công bố hoặc dùng kết quả dự báo

### 36.1. Định nghĩa và làm sạch dữ liệu

- [ ] Đã định nghĩa rõ **confirmed booking**, loại trừ duplicate event và chọn thời điểm authoritative.
- [ ] Một dòng tương ứng **một period**; không đếm event records thành booking duy nhất.
- [ ] Timezone và UTC→local period conversion đã kiểm tại ranh giới tháng.
- [ ] Tần suất có ý nghĩa: monthly/weekly/daily/hourly với calendar nhất quán.
- [ ] Không trộn booking count, giá trị đơn, revenue hoặc users.
- [ ] Đã xác định trạng thái tháng đóng kỳ và as-of/snapshot version.
- [ ] Không dùng partial-month actual như full-month observation.
- [ ] Có đúng full grid period, phát hiện missing hoặc duplicated periods.
- [ ] Phân biệt **missing**, **true zero**, **not applicable** và **partial period**.
- [ ] Có QA event lateness, ingestion gaps, backfill và fraud/bot filtering nếu phù hợp.
- [ ] Có unit/metric version và ghi nhận thay đổi phạm vi dịch vụ.
- [ ] Đã chú thích ngày mở cửa, ngày nghỉ, biến động số ngày tháng.
- [ ] Số count không âm/nguyên nếu contract yêu cầu; refunds/cancellations có event model riêng.
- [ ] Không chỉnh/xóa outlier mà thiếu lý do có audit trail.

### 36.2. Phân rã và chẩn đoán

- [ ] Nêu rõ **additive hay multiplicative** và vì sao chọn.
- [ ] Có xử lý rõ \(Y=0\) trước khi dùng log/multiplicative.
- [ ] Nêu seasonality period đúng **số quan sát trên một chu kỳ**.
- [ ] Đã quan sát đủ vòng mùa vụ, ghi uncertainty khi ít chu kỳ.
- [ ] Không gọi mọi dao động theo năm là seasonality.
- [ ] Trend được hiểu là **ước lượng mức nền**, không phải mọi tăng giảm tháng.
- [ ] Không khẳng định cycle nếu chỉ có một hoặc hai gợn dài hạn.
- [ ] Thừa nhận **trend-cycle non-identifiability** và sensitivity của smoothing windows.
- [ ] STL chỉ có trend/seasonal/remainder chuẩn; không bịa cycle panel.
- [ ] Không coi estimated residual luôn bằng noise thật/white noise.
- [ ] Đã kiểm ACF, pattern residual, variance, outliers và structural breaks.
- [ ] Khi dùng oracle data mô phỏng, không đem true components vào forecast features.
- [ ] Đã phân biệt ex-post decomposition với real-time estimation.
- [ ] Có version của smoothing/period/robust settings nếu công bố bảng lịch sử.
- [ ] Không dùng periodogram/ACF như bằng chứng nhân quả.

### 36.3. Đánh giá dự báo và ra quyết định

- [ ] Train/test theo thứ tự thời gian; không random rows tùy tiện.
- [ ] Dự báo theo **forecast origin, horizon và available information** được ghi rõ.
- [ ] Baselines naïve/seasonal-naïve tương ứng đúng cùng horizon.
- [ ] Không dùng centered moving average fit full series để dự báo quá khứ.
- [ ] STL/seasonal indices hoặc regression được fit trên **training only** ở mỗi origin.
- [ ] Không tune hyperparameters/cycle period theo toàn bộ holdout rồi báo test như chưa đụng tới.
- [ ] Với fixed-origin 12-step không dùng actual test months phát sinh sau origin.
- [ ] Có MAE/RMSE/bias và định nghĩa dấu error; không chọn MAPE nếu actual gần 0 mà thiếu caveat.
- [ ] Có đủ test periods cho mỗi tháng/season/horizon để phát biểu có độ tin.
- [ ] Báo uncertainty/prediction interval hoặc scenarios phù hợp quyết định.
- [ ] Khi cần biết tác động campaign/price, dùng causal design riêng.
- [ ] Không đưa biến exogenous tương lai chưa sẵn có vào forecast.
- [ ] Đã chuyển count forecast sang vận hành qua utilization/duration/capacity model riêng.
- [ ] Có chi phí over/under-forecast và safety/quality guardrails.
- [ ] Khi mô hình drift, có quy trình phát hiện, kiểm dữ liệu và retraining.
- [ ] Mọi số liệu học tập được ghi **giả định**, không trình bày như KPI thật của doanh nghiệp.

## 37. Tổng kết

**Trend** cho biết mức nền thay đổi tương đối dài hạn; **seasonality** phản ánh dao động lặp theo lịch; **cycle** là sóng dài hạn cần chứng cứ mạnh để nhận dạng; **residual** là phần chưa giải thích theo lựa chọn mô hình, không tự là noise trắng. Có thể viết một decomposition **additive** \(Y=T+S+C+R\) khi phù hợp, nhưng trong dữ liệu quan sát, bốn thành phần không luôn tách riêng được. STL là công cụ mô tả **trend + seasonal + remainder**, và sóng cycle có thể nằm trong trend hoặc remainder.

Bộ mô phỏng **48 tháng từ 2022 đến 2025** có **59.280 booking**, true trend tăng **10/tháng**, seasonal tháng 7 **+130** và tháng 12 **−130**, một sóng **24 tháng được cài sẵn** và residual tổng bằng 0. Chính nhờ biết công thức sinh, ta kiểm được tất cả giá trị; điều đó **không chứng minh** mô hình có thể phát hiện đúng các thành phần từ một chuỗi ngoài đời hoặc dự báo cycle tương lai. Trong backtest rolling một tháng trên **2025**, naïve MAE≈**46,67** và seasonal-naïve≈**111,67** booking, chỉ có giá trị minh họa cho dữ liệu này.

**Ghi nhớ cuối bài:** bắt đầu từ metric và kỳ báo cáo đáng tin, xem các chu kỳ theo lịch, phân biệt trend-cycle và kiểm residual, sau đó đánh giá dự báo trên thời gian chưa từng dùng để fit. Chỉ khi tách được **dữ kiện quan sát**, **giả định phân rã**, **kết quả ngoài mẫu** và **điều chưa biết về nguyên nhân**, phân tích chuỗi thời gian mới thực sự hữu ích cho lập kế hoạch vận hành và ra quyết định có căn cứ.

