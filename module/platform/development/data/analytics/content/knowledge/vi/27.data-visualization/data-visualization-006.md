# Trình bày dữ liệu lệch bằng log scale cùng giải thích rõ ràng

> **Chương:** Trực quan hóa dữ liệu  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Khi một giá trị lớn khiến cả biểu đồ trở nên khó đọc

Giả sử nhóm phân tích của một nền tảng cho thuê cần trình bày **giá trị đặt thuê gộp (gross booking value, GBV)** của từng đơn hoàn tất trong một cohort minh họa. Phần lớn đơn có giá trị dưới vài triệu đồng, nhưng xuất hiện một đơn có giá trị **80 triệu VND**.

Trên biểu đồ tuyến tính từ 0 đến 80 triệu:

- Các đơn 200.000, 500.000, 1.000.000 và 2.000.000 VND bị dồn sát đầu trục.
- Khoảng cách từ 5 đến 80 triệu chiếm hầu hết phần hiển thị.
- Người xem khó nhận ra cấu trúc của **phần lớn đơn**.
- Nếu âm thầm bỏ đơn 80 triệu để “đẹp biểu đồ”, báo cáo có thể che mất một phần quan trọng của kinh doanh.

**Thang logarit (log scale)** là một lựa chọn để biểu diễn rõ sự khác biệt **theo tỷ lệ nhân**, chẳng hạn x2, x10 hoặc x100, trong khi **giữ các giá trị gốc** ở vị trí tương ứng trên trục.

Nhưng log scale cũng có thể bị hiểu sai: hai khoảng bằng nhau trên trục log **không tương đương hai khoản tiền tăng thêm bằng nhau**, và giá trị bằng 0/âm **không thể đặt trực tiếp lên trục log thông thường**.

**Mục tiêu của bài:** biết khi nào dùng trục log, vẽ đúng và **giải thích bằng ngôn ngữ kinh doanh** để người xem không nhầm tỷ lệ nhân với chênh lệch tuyệt đối, cũng không quên giá trị lớn vẫn có ảnh hưởng đến tổng tiền.

**Tất cả dữ liệu và tên nghiệp vụ trong bài chỉ là giả định học tập, không phải số liệu thực của doanh nghiệp.**

### Sau bài học, người học có thể

1. Mô tả phân phối **lệch phải**, đuôi dài và giá trị ngoại lệ trên dữ liệu dương.
2. Tính trung bình, trung vị, percentiles, tỷ trọng đuôi và giải thích vì sao chúng cần được báo cùng biểu đồ.
3. Diễn giải đúng trục `log10`: khoảng cách bằng nhau biểu diễn cùng **hệ số nhân**.
4. Chọn **biểu đồ điểm, histogram với các khoảng log, scatter** và lựa chọn tuyến tính đối chứng.
5. Phân biệt **đặt trục ở log scale** với **biến đổi dữ liệu bằng log** trước khi tính toán.
6. Xử lý dữ liệu 0, âm, thiếu, sai đơn vị hoặc không hợp lệ **mà không âm thầm xóa**.
7. Chú thích trục, ticks, đơn vị, mẫu số, cửa sổ thời gian và giới hạn diễn giải một cách kiểm toán được.
8. Tái tạo biểu đồ và phép đối soát bằng Python, R, đồng thời trả lời câu hỏi nghiệp vụ phù hợp.

## 2. Dữ liệu xuyên suốt: 20 đơn thuê với đuôi phải rất dài

Cohort giả định có **20 đơn thuê ở trạng thái `COMPLETED`**, mỗi đơn có đúng một giá trị GBV chuẩn hóa theo **triệu VND**. Để dễ đối chiếu, dữ liệu đã được sắp tăng dần:

| Mã đơn | GBV (triệu VND) | Mã đơn | GBV (triệu VND) |
| --- | ---: | --- | ---: |
| O01 | 0,2 | O11 | 1,2 |
| O02 | 0,3 | O12 | 1,3 |
| O03 | 0,4 | O13 | 1,4 |
| O04 | 0,5 | O14 | 1,5 |
| O05 | 0,6 | O15 | 1,6 |
| O06 | 0,7 | O16 | 2,0 |
| O07 | 0,8 | O17 | 3,0 |
| O08 | 0,9 | O18 | 5,0 |
| O09 | 1,0 | O19 | 15,0 |
| O10 | 1,1 | O20 | 80,0 |

Quy ước:

- **Grain:** một đơn `COMPLETED` hợp lệ; `order_id` là khóa duy nhất.
- **Đơn vị lưu trình bày:** triệu VND (0,2 nghĩa là **200.000 VND**; 80,0 nghĩa là **80.000.000 VND**).
- **Giá trị sử dụng trên biểu đồ log:** đều **lớn hơn 0**.
- **Thời điểm:** một cohort giả định đã chốt; không pha lẫn đơn của kỳ khác.
- **Phạm vi:** chỉ **20 đơn trong ví dụ**, không tự gọi là toàn bộ đơn, người dùng hay doanh thu công ty.
- **Mục tiêu:** khám phá **phân phối giá trị đơn**, không đánh giá nhân quả của chiến dịch.
- **Tập nguồn:** được cho sẵn dưới dạng bảng học tập; không cần đọc nguồn ngoài.

**Điểm quan trọng về nghiệp vụ:** GBV là giá trị đặt thuê gộp theo định nghĩa ví dụ, **không mặc định là doanh thu thuần hay lợi nhuận**. Trước khi dùng biểu đồ thật, phải chốt cách xử lý hoàn tiền, thuế, phí, tiền tệ và thời điểm ghi nhận.

## 3. Đối soát số học trước khi vẽ: hình dạng dữ liệu không thay đổi tổng tiền

Với 20 giá trị ở mục 2:

- Từ **0,2 đến 1,6** triệu, có 15 giá trị cách nhau 0,1; tổng:

\[
S_{1:15}=\frac{15(0{,}2+1{,}6)}{2}
=\boxed{13{,}5\ \text{triệu VND}}.
\]

- Năm giá trị còn lại: \(2+3+5+15+80=\boxed{105}\) triệu VND.
- **Tổng GBV:**

\[
\boxed{S=13{,}5+105=118{,}5\ \text{triệu VND}}.
\]

- **Trung bình cộng trên mỗi đơn:**

\[
\boxed{\bar x=118{,}5/20=5{,}925\ \text{triệu VND/đơn}}.
\]

- **Trung vị:** thứ 10 là 1,1, thứ 11 là 1,2:

\[
\boxed{\mathrm{median}=(1{,}1+1{,}2)/2=1{,}15\ \text{triệu VND}}.
\]

- **Nhỏ nhất:** 0,2 triệu; **lớn nhất:** 80 triệu, tức **400 lần** nhỏ nhất.

### Trung bình lớn hơn trung vị không phải lỗi tính

Trong ví dụ:

\[
5{,}925/1{,}15\approx5{,}15.
\]

Trung bình cộng lớn gấp khoảng **5,15 lần** trung vị do phần đuôi giá trị cao đóng góp nhiều vào tổng. Đây là đặc trưng dễ gặp của dữ liệu **lệch phải mạnh**; nhưng không có định luật “mọi dữ liệu lệch phải đều phải có tỷ lệ này”.

Vì vậy, báo cáo chỉ ghi “giá trị đơn trung bình 5,925 triệu” có thể khiến người đọc hình dung sai về một **đơn điển hình**. Báo cùng trung vị, các quantiles, cỡ mẫu và đuôi phân phối sẽ đúng ngữ cảnh hơn.

## 4. Đuôi phân phối ảnh hưởng gì đến KPI kinh doanh?

Đơn lớn nhất, **O20 = 80 triệu**, chiếm:

\[
\boxed{\frac{80}{118{,}5}\times100\%\approx67{,}51\%}
\]

của **tổng GBV** trong cohort.

Hai đơn lớn nhất, **15 và 80 triệu**, chiếm:

\[
\boxed{\frac{15+80}{118{,}5}\times100\%\approx80{,}17\%}.
\]

Trong khi đó:

- **18/20 đơn = 90%** có giá trị **không quá 5 triệu**.
- Chỉ **2/20 đơn = 10%** có giá trị **trên 10 triệu**, nhưng chiếm khoảng **80,17%** GBV.
- Nếu chỉ để minh họa **độ nhạy với đơn lớn nhất**, tổng 19 đơn còn lại là \(118{,}5-80=38{,}5\) triệu, nên trung bình của 19 đơn còn lại:

\[
38{,}5/19\approx\boxed{2{,}026\ \text{triệu/đơn}}.
\]

**Không xóa O20 khỏi báo cáo chỉ để trung bình hoặc biểu đồ trông “bình thường”.** Phép “không có O20” ở đây là **kịch bản kiểm tra độ nhạy**, không phải sửa dữ liệu nguồn hoặc thống kê chính.

Trước một giá trị cực lớn, phải kiểm tra **đơn có thật không, đúng currency và đơn vị không, có ghi hai lần không, có phải hoàn tiền/điều chỉnh không**. Một đơn lớn **hợp lệ** là thông tin quan trọng, không phải tự động là điểm dữ liệu sai.

## 5. Percentiles phản ánh “đơn điển hình” và phần đuôi tốt hơn một số đơn lẻ

Để thống nhất, dùng **nội suy tuyến tính kiểu 7** (*type 7* của R; `method="linear"` của NumPy hiện đại):

Với \(n=20\) giá trị đã sắp xếp, vị trí phần trăm \(q\) trong quy ước này được tính từ chỉ số không gốc \(h=(n-1)q\).

| Thống kê | Kết quả | Diễn giải |
| --- | ---: | --- |
| Min | **0,2 triệu** | Đơn nhỏ nhất quan sát |
| Median (P50) | **1,15 triệu** | Điểm giữa theo thứ tự |
| P75 | **1,70 triệu** | Vị trí phân vị 75% theo quy tắc nội suy |
| P90 | **6,00 triệu** | Nội suy giữa thứ 18 = 5 và thứ 19 = 15 |
| P95 | **18,25 triệu** | Nội suy giữa thứ 19 = 15 và thứ 20 = 80 |
| Max | **80 triệu** | Đơn lớn nhất quan sát |
| Mean | **5,925 triệu** | Tổng chia 20, rất nhạy với đơn lớn |

Ví dụ P90:

\[
h=19\times0{,}90=17{,}1.
\]

Theo chỉ số từ 0, hai vị trí kề là thứ **18 = 5** và thứ **19 = 15** trong thứ tự bắt đầu từ 1:

\[
P90=5+0{,}1(15-5)=\boxed{6\ \text{triệu}}.
\]

Tương tự:

\[
P95=15+0{,}05(80-15)=\boxed{18{,}25\ \text{triệu}}.
\]

**Không diễn giải P90=6 nghĩa là có đơn thực tế đúng 6 triệu.** Đây là một **thống kê nội suy**. Cũng không đổi phương pháp quantile giữa các kỳ/biểu đồ khi so sánh.

Với \(n=20\), P95 đặc biệt nhạy với giá trị lớn nhất; báo **n=20** cùng percentiles là bắt buộc để tránh tạo cảm giác độ chính xác quá mức.

## 6. Thang tuyến tính: khoảng cách trên trục tương ứng phần tiền tăng thêm

Trên trục tuyến tính (linear scale), ánh xạ vị trí là:

\[
x_{\mathrm{plot}}=a+bx,\qquad b>0.
\]

Nghĩa là **mỗi tăng thêm 1 triệu VND** tương ứng một khoảng cách vật lý bằng nhau.

Ví dụ:

- Từ 1 lên 2 triệu: **+1 triệu**.
- Từ 10 lên 11 triệu: **+1 triệu**.
- Hai đoạn có **độ dài bằng nhau trên trục tuyến tính**.

Nhưng nếu x chạy từ **0 đến 80 triệu**:

- 0–2 triệu chỉ chiếm **2/80 = 2,5%** chiều dài trục.
- **16/20 đơn** trong bảng không quá 2 triệu bị dồn vào đoạn đầu 2,5% ấy.
- Một phần rất lớn hình ảnh bị chiếm bởi vùng ít điểm từ vài triệu đến 80 triệu.

Thang tuyến tính vẫn là lựa chọn tốt cho **khoảng chênh tuyệt đối**, **đọc tổng tiền**, và hình dung trực tiếp mức tăng VND. Nó không “sai”; nó chỉ **khó làm rõ cấu trúc tỷ lệ của phần lớn giá trị** trong bộ dữ liệu lệch mạnh này.

Cách làm trung thực là **giữ một phiên bản linear để đối chiếu**, rồi đặt bên cạnh phiên bản log có nhãn rõ.

## 7. Thang log là gì? Bằng nhau về hệ số nhân, không phải số tiền

Với \(x>0\), đặt:

\[
z=\log_b(x),\qquad b>1.
\]

Thông dụng nhất là **log cơ số 10** hoặc **log tự nhiên** \( \ln(x)\). Chúng chỉ khác nhau ở hệ số đổi tỷ lệ trên trục; **thứ tự các điểm không thay đổi**.

Trên log scale:

\[
\log_b(kx)-\log_b(x)=\log_b(k).
\]

Vì vậy, khoảng cách cho **cùng một hệ số nhân \(k\)** là bằng nhau, **bất kể bắt đầu từ giá trị nào**.

Ví dụ trên \(\log_{10}\):

\[
\log_{10}(2)-\log_{10}(1)
=\log_{10}(20)-\log_{10}(10)
=\log_{10}(2)\approx0{,}3010.
\]

Do đó:

- 1 → 2 triệu là **gấp đôi**.
- 10 → 20 triệu cũng là **gấp đôi**.
- Hai đoạn bằng nhau trên trục log10, dù tiền tăng lần lượt **+1 triệu** và **+10 triệu**.

Tương tự, các đoạn:

- **0,1 → 1 triệu**,
- **1 → 10 triệu**,
- **10 → 100 triệu**

đều là **gấp 10 lần**, nên có **độ dài bằng nhau** trên trục \(\log_{10}\).

**Không nói:** “Các khoảng bằng nhau trên log scale thể hiện tăng thêm cùng một lượng tiền.”

**Nên nói:** “Các khoảng bằng nhau thể hiện tăng theo **cùng tỷ lệ nhân**; ví dụ mỗi bậc từ 0,1 đến 1, đến 10, đến 100 triệu đều gấp 10.”

## 8. Chọn tick và nhãn trục sao cho người xem vẫn đọc được VND

Nếu dùng \(\log_{10}\) cho GBV **tính theo triệu VND**, một cấu hình minh họa:

| Tick hiển thị trên trục | Tiền gốc | Log10 của giá trị tính bằng triệu |
| --- | ---: | ---: |
| **0,1** | **100.000 VND** | −1 |
| **1** | **1.000.000 VND** | 0 |
| **10** | **10.000.000 VND** | 1 |
| **100** | **100.000.000 VND** | 2 |

Với các giá trị từ **0,2 đến 80 triệu** trong bảng, dải trục **0,1–100 triệu** là một lựa chọn thuận tiện cho ticks theo lũy thừa 10.

Nhãn nên viết:

> **Giá trị đặt thuê gộp (triệu VND; trục x log10, mỗi vạch chính gấp 10 lần)**

**Không** chỉ viết “GBV” hoặc “log(GBV)” mà để người xem tự đoán đơn vị/ticks. Nếu phần mềm vẽ \(-1,0,1,2\) trên trục thay vì \(0{,}1,1,10,100\), phải ghi rõ đây là **giá trị log đã biến đổi** chứ không phải số triệu VND trực tiếp.

### Chọn dải trục có chủ đích

- Không đặt min=0 cho log scale vì \(\log(0)\) **không xác định**.
- Nếu dùng cùng biểu đồ để so các cohort, giữ **cùng `xlim` và ticks**; thay dải trục giữa panel có thể tạo khác biệt thị giác giả.
- Nếu dữ liệu vượt dải, phải mở rộng hoặc ghi rõ có điểm bị cắt; không để điểm lớn **âm thầm biến mất**.
- Có thể dùng tick phụ tại 2 và 5 trong mỗi bậc 10 nếu giúp đọc, nhưng nhãn chính nên đơn giản để tránh chật.

## 9. Hai cách vẽ cạnh nhau: cùng một bộ dữ liệu, hai câu hỏi thị giác

Với chính 20 đơn thuê:

| Thuộc tính | Trục tuyến tính | Trục log10 |
| --- | --- | --- |
| Khoảng bằng nhau biểu thị | Cùng **mức tăng triệu VND** | Cùng **hệ số nhân** |
| Đọc 0 | Có thể đặt ở gốc trục | **Không thể đặt trực tiếp** |
| Thể hiện 0,2–2 triệu | Dồn gần gốc khi max 80 | Tách rõ hơn |
| Thể hiện khoảng 15→80 triệu | Rất dài theo VND | Dài theo tỷ lệ, 80/15≈5,33 lần |
| Đọc một khoảng tăng 10 triệu | Trực quan | Cần nhìn tỷ lệ nhân/nhãn |
| Trực giác phổ thông | Dễ liên hệ tiền tuyệt đối | Cần chú thích rõ |
| Ưu tiên sử dụng | So tiền cộng, khoảng cách tuyệt đối | Xem phân phối dương nhiều bậc độ lớn |

**Điều không thay đổi sau khi đổi thang:**

- Đơn O20 **vẫn là 80 triệu**, không trở thành “nhỏ”.
- Tổng GBV **vẫn 118,5 triệu**.
- Trung bình cộng **vẫn 5,925 triệu**.
- Trung vị **vẫn 1,15 triệu**.
- Thứ hạng các đơn không thay đổi.
- Không có dữ liệu nào được xóa hoặc “nén” trong bảng nguồn.

Trục log chỉ thay **cách đặt vị trí**, không thay **tính hợp lệ hay tầm quan trọng kinh doanh** của đơn lớn.

### Một thông điệp nên đặt dưới hình

> “Trục x dùng log10 để các mức **gấp 10 lần** được cách đều; điểm vẫn biểu diễn GBV thực tính theo triệu VND. Trong 20 đơn, phần lớn dưới vài triệu, trong khi đơn 80 triệu chiếm khoảng 67,5% tổng GBV. Biểu đồ log giúp thấy phân bố của phần lớn đơn nhưng không làm giảm ảnh hưởng của đuôi cao lên tổng tiền.”

## 10. Những loại biểu đồ phù hợp với log scale

### 10.1. Dot plot / strip plot theo từng đơn

Với 20 quan sát, có thể đặt:

- Trục x = GBV (triệu VND), log10.
- Trục y = thứ tự đơn từ nhỏ đến lớn.
- Mỗi điểm là **một đơn**.

Ưu điểm: không phụ thuộc cách chia bin, cho thấy rõ 15 và 80 triệu là các điểm xa trung tâm, đồng thời giúp phân biệt từng đơn dưới 2 triệu.

### 10.2. Histogram theo khoảng log

Với nhiều đơn hơn, dùng histogram với **các khoảng có độ rộng bằng nhau trên log scale**. Ví dụ \([0{,}1,0{,}316)\), \([0{,}316,1)\) có tỷ lệ cạnh trên/cạnh dưới xấp xỉ \(\sqrt{10}\).

Y-axis có thể là **số đơn trong từng khoảng bội số** hoặc **% số đơn**, nhưng phải ghi rõ.

### 10.3. Scatter hai biến dương

Nếu so GBV và số đêm thuê, hoặc GBV và quy mô tài sản, có thể dùng `log x`, `log y` hoặc cả hai nếu câu hỏi quan tâm **hệ số nhân**. Các điểm bằng 0 cần xử lý/biểu diễn riêng.

### 10.4. Boxplot/violin và so sánh nhóm

Có thể dùng boxplot theo phân khúc với trục giá trị **log**; cần chú thích median/quantiles theo **đơn vị gốc**, cỡ mẫu mỗi nhóm và phạm vi giá trị. Violin trên log-transform thể hiện mật độ trong **không gian log**, không tự đồng nghĩa phân phối theo VND gốc.

### Biểu đồ cần cân nhắc kỹ

- **Bar chart tổng tiền bắt đầu từ 0:** trục log không thể có zero baseline; độ dài cột không còn tương ứng tổng VND. Để so các tổng tiền, ưu tiên **linear bars**, hoặc **dot plot** trên log scale có nhãn đơn vị.
- **Stacked bar/area:** phần đóng góp cộng của các thành phần khó đọc đúng nếu trục tổng là log; không dùng log y mà vẫn diễn giải chiều cao từng tầng như lượng tiền cộng.
- **Pie chart:** log-transform từng miếng rồi tính tỷ trọng là **sai đại lượng** nếu mục tiêu là tỷ trọng tiền gốc.
- **Đường thời gian:** có thể dùng log y để nhìn tăng trưởng theo tỷ lệ, nhưng trục có phải 0/âm không và mức tăng tuyệt đối là bao nhiêu vẫn cần báo song song.

## 11. Histogram log bins: chia đều theo độ lớn bội số

Trong bài này, chọn các cạnh khoảng bằng:

\[
b_j=10^{-1+j/2},\quad j=0,1,\ldots,6.
\]

Tức dải từ **0,1 đến 100 triệu**, chia **6 khoảng** có cùng độ rộng **0,5 trên \(\log_{10}\)** và mỗi cạnh sau bằng cạnh trước nhân \(\sqrt{10}\approx3{,}1623\).

Bảng kết quả đếm từ đúng 20 đơn:

| Khoảng GBV (triệu VND; trái đóng, phải mở) | Số đơn | Tỷ lệ số đơn |
| --- | ---: | ---: |
| **[0,1 ; 0,316)** | **2** | **10%** |
| **[0,316 ; 1)** | **6** | **30%** |
| **[1 ; 3,162)** | **9** | **45%** |
| **[3,162 ; 10)** | **1** | **5%** |
| **[10 ; 31,623)** | **1** | **5%** |
| **[31,623 ; 100]** | **1** | **5%** |
| **Tổng** | **20** | **100%** |

Bảng làm tròn các cạnh để dễ đọc; khi tính phải dùng **cạnh số thực đầy đủ**, không dùng cạnh hiển thị đã làm tròn để phân loại. Các giá trị đều không nằm ở cạnh gần gây nhập nhằng trong bộ minh họa.

**Diễn giải:** có **9/20 đơn (45%)** nằm trong khoảng từ **1 đến xấp xỉ 3,16 triệu**; ba khoảng cao hơn xấp xỉ 3,16 triệu lần lượt có 1 đơn.

**Không nói:** “Các cột rộng bằng nhau nên mỗi cột có cùng khoảng tiền.” Chúng có **cùng tỷ lệ nhân**, nhưng khoảng tiền tuyệt đối ngày càng lớn.

### Vì sao chọn độ rộng này?

Nếu chia theo tuyến tính từ 0 đến 100 triệu bằng các khoảng 10 triệu, sẽ có **18/20** đơn dưới 10 triệu nằm chung một cột đầu tiên. Log bins làm rõ hơn phần thân phân phối nhưng **đặt trọng tâm vào quy mô tỷ lệ**, không vào số VND tăng tuyệt đối.

Chọn ranh giới bin **trước khi vẽ/so sánh nhóm** và giữ cố định giữa các kỳ; tùy tiện đổi bin có thể tạo câu chuyện khác nhau từ cùng dữ liệu.

## 12. “Log bins” khác với “đặt trục x ở log” thế nào?

Hai thao tác có thể kết hợp, nhưng **không giống nhau**:

1. **Log bins:** chọn ranh giới \([b_j,b_{j+1})\) theo cấp số nhân, rồi **đếm số quan sát** trong mỗi khoảng.
2. **Log x-axis:** đặt vị trí của các mốc GBV theo \(\log(x)\) khi **vẽ**.

Một histogram tốt để so số đơn theo khoảng nhân có thể dùng **cả hai**:

- Bin edges theo cấp số nhân.
- Trục x chuyển sang `log`, khiến các bin có độ rộng **thị giác bằng nhau**.
- Trục y là **số đơn** hoặc **tỷ lệ đơn trong từng bin**.

### Cảnh báo quan trọng về density

Khi bin có độ rộng **theo VND gốc** khác nhau, cần phân biệt:

- **Counts:** số đơn trong bin.
- **% per bin:** số đơn trong bin / tổng số đơn.
- **Density per VND gốc:** count chia \(n\times\) **độ rộng bin theo VND**, không phải chiều rộng nhìn thấy sau log-transform.
- **Density per log unit:** count chia \(n\times\) **độ rộng bin trong không gian log**.

Hai loại **density** có đơn vị khác nhau, nên không thể gọi tất cả đều là “mật độ” mà bỏ đơn vị. Nếu người học mới bắt đầu, nên hiển thị **counts hoặc % per multiplicative interval**, kèm chú thích, để tránh nhầm cách chuẩn hóa diện tích.

**Không đặt `density=True` trong thư viện rồi mô tả trục y là “% đơn trong mỗi khoảng” nếu chưa xác minh mẫu số và định nghĩa density.**

## 13. Python: dựng dữ liệu gốc, kiểm tra thống kê, không đọc file bên ngoài

Đoạn Python này **tự chứa**; dữ liệu được nhập trực tiếp, không tạo dữ liệu giả random để sửa kết quả. Các số đếm sẽ được dùng nhất quán cho mọi hình.

~~~python
import numpy as np
import pandas as pd

gbv_million = np.array([
    0.2, 0.3, 0.4, 0.5, 0.6,
    0.7, 0.8, 0.9, 1.0, 1.1,
    1.2, 1.3, 1.4, 1.5, 1.6,
    2.0, 3.0, 5.0, 15.0, 80.0,
], dtype=float)

df = pd.DataFrame({
    "order_id": [f"O{i:02d}" for i in range(1, 21)],
    "gbv_million": gbv_million,
})

assert len(df) == 20
assert df["order_id"].is_unique
assert np.isfinite(df["gbv_million"]).all()
assert df["gbv_million"].gt(0).all()
assert df["gbv_million"].is_monotonic_increasing

n = len(df)
total = df["gbv_million"].sum()
mean = df["gbv_million"].mean()
median = df["gbv_million"].median()

# NumPy hiện đại dùng method='linear', tương thích quantile R type=7.
p75, p90, p95 = np.percentile(
    gbv_million, [75, 90, 95], method="linear"
)

assert np.isclose(total, 118.5)
assert np.isclose(mean, 5.925)
assert np.isclose(median, 1.15)
assert np.isclose(p75, 1.70)
assert np.isclose(p90, 6.00)
assert np.isclose(p95, 18.25)

top1_share = 80.0 / total
top2_share = (15.0 + 80.0) / total
mean_without_top1 = (total - 80.0) / 19

assert np.isclose(top1_share, 80 / 118.5)
assert np.isclose(top2_share, 95 / 118.5)
assert np.isclose(mean_without_top1, 38.5 / 19)

print({
    "n": n,
    "total_million": total,
    "mean_million": mean,
    "median_million": median,
    "p75_million": p75,
    "p90_million": p90,
    "p95_million": p95,
    "largest_order_share_percent": 100 * top1_share,
    "top_two_share_percent": 100 * top2_share,
    "mean_without_max_for_sensitivity": mean_without_top1,
})
~~~

**Cần dùng đúng đơn vị:** `gbv_million=80` nghĩa là **80 triệu VND**, không phải **80 VND** hay **80 tỷ**. Nếu dữ liệu thật ở VND, có thể tạo một cột hiển thị `gbv_vnd / 1_000_000` sau khi xác minh đơn vị nguồn.

**Không chạy `np.log10` trực tiếp lên dữ liệu chưa loại trừ 0/âm/missing hoặc trộn nhiều đơn vị.** Việc kiểm tra miền giá trị và định nghĩa metric là bước trước biểu đồ.

## 14. Python/matplotlib: vẽ cùng dữ liệu trên trục tuyến tính và log10

Hình thứ nhất có **hai panel**, cùng 20 điểm, thứ tự đơn từ nhỏ đến lớn theo y. Không chọn lọc điểm nào giữa hai panel.

~~~python
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FuncFormatter
import numpy as np

# Chạy sau khi đã tạo df ở mục 13.
plot_df = df.sort_values("gbv_million").copy()
plot_df["rank"] = np.arange(1, len(plot_df) + 1)

fig, axes = plt.subplots(
    1, 2, figsize=(12, 6), sharey=True, constrained_layout=True
)

for ax in axes:
    ax.scatter(plot_df["gbv_million"], plot_df["rank"])
    ax.set_xlabel("GBV mỗi đơn (triệu VND)")
    ax.set_ylim(0, 21)
    ax.grid(alpha=0.25)

axes[0].set_xlim(0, 85)
axes[0].set_title("Tuyến tính: cùng mức tăng VND")
axes[0].set_ylabel("Thứ tự đơn sau khi sắp GBV tăng")

axes[1].set_xscale("log", base=10)
axes[1].set_xlim(0.1, 100)
axes[1].xaxis.set_major_locator(
    FixedLocator([0.1, 1, 10, 100])
)
axes[1].xaxis.set_major_formatter(
    FuncFormatter(lambda x, pos: f"{x:g}")
)
axes[1].set_title("Log10: cùng hệ số nhân")

fig.suptitle("20 đơn thuê giả định — không lọc ngoại lệ")
plt.show()
~~~

### Cách giải thích hình

- **Panel tuyến tính:** các đơn dưới 2 triệu gần trục trái, O20 = 80 triệu nằm xa về phải.
- **Panel log:** 0,1 → 1 → 10 → 100 triệu cách đều; người xem phân biệt được phần lớn đơn mà không bỏ O20.
- **Trục y:** chỉ là **thứ tự đơn sau sắp xếp**, không phải lượt đặt thuê theo thời gian và không phải tỷ lệ hoàn tất.
- **Nhãn và đơn vị:** tick là **giá trị thật tính bằng triệu VND**, dù khoảng cách hiển thị theo log.

**Không nhầm hình này với đồ thị xu hướng thời gian.** Thứ tự đơn O01–O20 đã được sắp theo giá trị và không chứa thông tin ngày giao dịch.

Nếu muốn đặt nhãn giá trị cụ thể cho O19/O20, có thể thêm annotation **15 triệu** và **80 triệu**, nhưng không nên làm chữ chồng lên các điểm thấp.

## 15. Python: histogram với sáu khoảng bội số và trục x log

Mã tiếp tục dùng **cùng** `gbv_million` ở mục 13.

~~~python
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FuncFormatter

# [0.1, 0.3162, 1, 3.1623, 10, 31.6228, 100]
edges = np.logspace(-1, 2, num=7)
counts, actual_edges = np.histogram(gbv_million, bins=edges)

assert counts.tolist() == [2, 6, 9, 1, 1, 1]
assert counts.sum() == len(gbv_million)
assert np.isclose(edges[0], 0.1)
assert np.isclose(edges[-1], 100.0)

fig, ax = plt.subplots(figsize=(10, 5))

# Bề rộng trong đơn vị dữ liệu là không đều,
# nhưng bề rộng nhìn trên trục log là đều.
ax.bar(
    edges[:-1], counts,
    width=np.diff(edges),
    align="edge",
    edgecolor="black",
)

ax.set_xscale("log", base=10)
ax.set_xlim(0.1, 100)
ax.set_ylim(0, max(counts) + 2)
ax.xaxis.set_major_locator(
    FixedLocator([0.1, 1, 10, 100])
)
ax.xaxis.set_major_formatter(
    FuncFormatter(lambda x, pos: f"{x:g}")
)

# Trung điểm NHÂN (geometric midpoint) là vị trí giữa mỗi bin log.
for left, right, count in zip(edges[:-1], edges[1:], counts):
    x_mid_log = np.sqrt(left * right)
    ax.text(
        x_mid_log, count + 0.15,
        str(int(count)), ha="center", va="bottom"
    )

ax.set_title("20 đơn thuê: số đơn theo khoảng GBV nhân")
ax.set_xlabel("GBV (triệu VND; trục x log10)")
ax.set_ylabel("Số đơn trong khoảng (count, không phải density)")
ax.grid(axis="y", alpha=0.25)
plt.show()
~~~

### Đọc biểu đồ

- Cột **[1 ; 3,162)** cao nhất, có **9 đơn**.
- Hai cột cuối cùng chỉ có **1 đơn/cột**, nhưng các đơn ấy vẫn có thể đóng góp rất lớn vào **tổng GBV**.
- **Diện tích hình học của cột trên tọa độ log không được diễn giải như diện tích xác suất theo VND gốc** nếu y đang là counts.
- Dải trục log bắt đầu từ 0,1 triệu, **không phải 0 triệu**; caption phải ghi điều này.

Nếu muốn hiển thị **tỷ lệ đơn trên mỗi khoảng**, đổi y thành `100 * counts / len(gbv_million)` và đổi nhãn trục y thành **% số đơn trong bin**, không đổi nghĩa thành “% tổng GBV”.

## 16. Đọc tỷ lệ đơn và tỷ lệ tổng tiền là hai câu chuyện khác nhau

Histogram trong mục 15 trả lời:

> “Có bao nhiêu **đơn** nằm trong mỗi khoảng giá trị?”

Nó không trả lời trực tiếp:

> “Mỗi khoảng mang lại bao nhiêu **GBV**?”

Trong cohort ví dụ:

- Bin lớn nhất theo **số đơn** là **[1 ; 3,162)** với 9/20 đơn.
- Bin **[31,623 ; 100]** chỉ có **1 đơn**, nhưng đó là **80 triệu**, chiếm **67,51% tổng tiền**.
- Bin **[10 ; 31,623)** cũng chỉ có 1 đơn **15 triệu**.

Do đó nên có **hai phần trình bày bổ sung**:

1. **Histogram log** với y là **số đơn / % số đơn** để hiểu **phân phối**.
2. **Bảng hoặc bar chart tuyến tính** thể hiện **tổng GBV theo khoảng** để hiểu **đóng góp tiền tuyệt đối**.

Nếu làm biểu đồ theo tỷ trọng tổng tiền:

\[
\mathrm{GBVShare}_j
=\frac{\sum_{i:x_i\in \mathrm{bin}_j}x_i}
{\sum_i x_i}.
\]

**Không** lấy \(\log(x_i)\) rồi cộng \(\log(x_i)\) làm tử số; tổng log không phải tổng VND, và tỷ trọng từ tổng log không có nghĩa **tỷ trọng GBV thực**.

Một nhà quản lý muốn ưu tiên xử lý giao dịch giá trị lớn cần biết cả **độ phổ biến** và **đóng góp vào tổng tiền**. Chỉ có một trong hai dễ gây quyết định lệch.

## 17. Log axis và log transformation: cùng công thức, mục tiêu khác nhau

### A. Log scale trong biểu đồ

Ta giữ dữ liệu \(x\) là **GBV gốc** và yêu cầu thư viện:

~~~python
ax.set_xscale("log", base=10)
~~~

Matplotlib tự ánh xạ vị trí. Dữ liệu `df["gbv_million"]` **không thay đổi**. Nhãn trục có thể vẫn là **triệu VND** với tick 0,1/1/10/100.

### B. Tạo biến log để tính hoặc mô hình hóa

Ta tạo một biến mới:

\[
z_i=\log_{10}(x_i).
\]

Ví dụ:

- 0,1 triệu → \(-1\).
- 1 triệu → \(0\).
- 10 triệu → \(1\).
- 100 triệu → \(2\).

Nếu vẽ cột `z` trên trục tuyến tính, label phải là **log10(GBV đo theo triệu VND)**, không thể ghi tick \(-1\) là “-1 triệu VND”.

### C. Thống kê nào thay đổi khi dùng log?

- **Median:** vì log tăng đơn điệu, median của log tương ứng với **log của một vị trí trung tâm thích hợp**; các định nghĩa median của mẫu chẵn có thể tạo khác biệt khi nội suy hai giá trị trung tâm rồi biến đổi, nên cần nêu rõ cách tính.
- **Mean of logs:** \(\overline{\log x}=(1/n)\sum\log x_i\) **không bằng** \(\log(\bar x)\) nói chung.
- **Geometric mean:** \(G=\exp(\frac1n\sum\ln x_i)\) là trung bình nhân, phù hợp khi hỏi về quy mô theo nhân, **không thay trung bình cộng khi cần cộng tiền**.
- **Tổng:** tổng các log **không có nghĩa là tổng GBV**.
- **Độ lệch:** biến đổi log có thể làm hình dạng bớt lệch, nhưng **không bảo đảm** biến thành phân phối chuẩn hay dữ liệu không có ngoại lệ.

**Không tính `np.mean(np.log(gbv))`, rồi gọi đó là “GBV trung bình (triệu VND)”.** Muốn diễn giải trên thang gốc cần biến đổi ngược và biết rõ đại lượng nào đang được ước lượng.

## 18. Vì sao log của trung bình và trung bình của log khác nhau?

Với hai giá trị dương đơn giản \(x=(1,9)\) triệu VND:

- Trung bình cộng:

\[
\bar x=(1+9)/2=\boxed{5\ \text{triệu}}.
\]

- Trung bình của log tự nhiên:

\[
(\ln1+\ln9)/2=\ln3.
\]

- Biến đổi ngược:

\[
\exp[(\ln1+\ln9)/2]=\sqrt{1\cdot9}
=\boxed{3\ \text{triệu}},
\]

chính là **trung bình nhân**, không phải 5 triệu.

Đây là **ví dụ phụ hai điểm để giải thích công thức**, **không cộng thêm vào 20 đơn** ở bài chính.

**Ý nghĩa kinh doanh:**

- Nếu muốn dự đoán **tổng GBV** của 1.000 đơn, dùng trung bình nhân 3 để nhân 1.000 thay cho trung bình cộng 5 có thể làm ước lượng sai về đại lượng cộng cần dự báo.
- Nếu muốn tóm tắt **mức tăng theo tỷ lệ nhân**, trung bình nhân hoặc log-return có thể có nghĩa — khi các giá trị đều dương và câu hỏi phù hợp.

Về mặt toán, với các số dương, bất đẳng thức **AM ≥ GM** cho biết trung bình cộng không nhỏ hơn trung bình nhân, và sự chênh lệch có thể tăng khi phân tán lớn. Tuy vậy, **không dùng log scale để thay đại lượng tài chính cần cộng**.

## 19. Nếu dữ liệu có giá trị 0: không được để thư viện tự “nuốt” điểm

Trục log chuẩn chỉ định nghĩa với \(x>0\).

Một dữ liệu khác trong analytics có thể là:

- Số đơn của mỗi user: nhiều user có **0 đơn**.
- Doanh thu của một nhóm nhỏ: có **0 VND**.
- Số lần liên hệ hỗ trợ: nhiều **0 lần**.
- Thời gian xử lý khi lỗi hệ thống: có 0 do cách đo (cần kiểm tra có hợp lệ).

Nếu dùng `ax.set_xscale("log")` với giá trị 0, thư viện có thể **không hiển thị** điểm, cảnh báo, mask hoặc xử lý theo cơ chế riêng. Khi ấy **mẫu số thị giác** không còn như dữ liệu nguồn.

### Cách làm khuyến nghị

1. **Đếm giá trị 0** theo đúng quần thể: `n_zero`, `n_total`.
2. Báo riêng **tỷ lệ zero**: `n_zero/n_total`.
3. Dùng **log axis cho phần dương** và ghi rõ `n_positive`.
4. Nếu cần biểu đồ tổng quan, có thể đặt **một cột zero riêng** rồi histogram log cho dương, nhưng phải cho biết hai phần dùng **quy tắc trục khác nhau**.
5. Nếu thật sự muốn dùng một phép biến đổi cho số đếm không âm, cân nhắc \(\log(1+x)\) với **đơn vị rõ** và nhãn phải là biến đã biến đổi.

**Không** tự thay 0 bằng 0,000001 rồi coi đó là “giá trị gần 0 thực”, bởi vị trí log phụ thuộc mạnh vào hằng số do người vẽ tùy chọn.

### Ví dụ phụ độc lập về zero

Giả sử 100 người dùng: **70 người có 0 đơn** và **30 người có ít nhất một đơn**. Chỉ vẽ histogram log của 30 người dương mà ghi “phân phối số đơn của 100 người” sẽ gây hiểu nhầm lớn.

Caption phải ghi:

> “Trong 100 người dùng, 70 có 0 đơn; biểu đồ log bên phải chỉ biểu diễn **30 người có số đơn dương**, không bao gồm 70 trường hợp 0.”

Không trộn bộ ví dụ 100 người này với **20 đơn GBV dương** ở mục 2.

## 20. `log1p(x)`: hữu ích nhưng phụ thuộc đơn vị và câu hỏi

\[
\log1p(x)=\ln(1+x).
\]

Với \(x\ge0\), \(\log1p(0)=0\), nên phép biến đổi này thường được dùng trong mô hình hoặc biểu đồ của **số đếm không âm**.

Nhưng phải cẩn thận khi \(x\) là **tiền**:

- Nếu \(x=1\) nghĩa là **1 VND**, \(\ln(1+x)\) dùng hằng số **1 VND**.
- Nếu đổi x sang **triệu VND**, \(x=1\) nghĩa là **1 triệu VND**, nên cùng công thức \(\ln(1+x)\) dùng hằng số **1 triệu VND**.
- Hai cách biến đổi **không chỉ khác một hằng số cộng trên log** khi gần zero; hình dạng thấp có thể thay đổi đáng kể.

Vì vậy, `log1p` **không phải một “log axis cho mọi thứ” miễn phí**. Hãy ghi rõ phép biến đổi và đơn vị, đồng thời vẫn giữ tỷ lệ zero để người xem hiểu mẫu số.

Khi chỉ cần trình bày **GBV dương** với ticks dễ hiểu, **log axis của giá trị gốc** thường trực quan hơn việc thay đổi các số VND thành \(\log1p\) rồi bắt người đọc tự đổi ngược.

## 21. Với giá trị âm: log thường không dùng được

Có những KPI cho phép số âm:

- Lợi nhuận ròng sau hoàn tiền.
- Chênh lệch giá so với giá niêm yết.
- Dòng tiền thuần, đóng góp sau bù trừ.
- Mức thay đổi **có dấu** giữa hai kỳ.

Với trục log chuẩn:

\[
\log(x)\quad\text{không xác định trên tập số thực khi }x\le0.
\]

**Không** lấy giá trị tuyệt đối \(|x|\) rồi quên dấu để vẽ log, vì \(-5\) triệu và \(+5\) triệu có ý nghĩa kinh doanh **ngược nhau**.

### Lựa chọn an toàn theo câu hỏi

| Dữ liệu | Lựa chọn hiển thị | Điều phải chú thích |
| --- | --- | --- |
| Toàn bộ **dương** trải nhiều bậc | Trục log10 | Ticks gốc, đơn vị, hệ số nhân |
| Có **0**, phần dương trải rộng | Cột zero riêng + panel log dương | Tỷ lệ zero, mẫu số từng panel |
| Toàn bộ **không âm**, số đếm | Linear hoặc biến đổi `log1p` | Phép biến đổi, đơn vị và 0 |
| Có **âm, 0, dương** | Linear, hoặc **symmetric log (symlog)** khi cần | Vùng tuyến tính quanh 0 và các nhánh log |
| KPI tỷ lệ **0–100%** | Linear từ 0–100% thường ưu tiên | Không làm lệch cảm nhận khác biệt nhỏ |
| Số tiền cần so **độ dài cột từ 0** | Linear bar | Log không có gốc 0 |

### Nếu dùng symlog

`symlog` cho phép cả hai dấu bằng cách dùng **vùng gần 0 tuyến tính** và các phần xa hơn theo log. Nhưng người xem dễ nhầm nếu không nêu **ngưỡng `linthresh`**, cách xử lý dấu âm và ticks; không dùng symlog như thủ thuật ẩn phần lỗ.

Trong báo cáo kinh doanh dành cho đông người đọc, đôi khi tốt hơn dùng **hai panel tuyến tính riêng** với chú thích rõ thay vì một symlog khó hiểu.

## 22. Chú ý với trục y log: có những hình dạng dễ đánh lừa

Khi số lượng, doanh thu tổng hoặc một metric dương được đặt trên trục **y log**, phải đánh giá loại biểu đồ.

### 22.1. Line chart theo thời gian

Nếu tỷ lệ tăng theo **hệ số nhân**, ví dụ từ 10 lên 20 rồi 40, đường tăng đều trên log y có thể phản ánh tăng trưởng theo cấp số nhân. Nhưng mức tăng tuyệt đối lần lượt **+10** và **+20**.

Khi trình bày:

> “Trục y log10; các đoạn tăng gấp đôi có độ cao giống nhau; mức tăng tuyệt đối khác nhau.”

Nếu KPI có 0 hoặc âm ở bất kỳ thời điểm nào, cần cách xử lý khác; không âm thầm bỏ tháng.

### 22.2. Bar chart ở y log

Thanh bar thường mã hóa độ lớn bằng **chiều cao từ mốc 0**. Nhưng log y **không có điểm 0**, vì vậy cách vẽ này có thể gây ảo giác: tỷ lệ độ dài thanh không còn bằng tỷ lệ số tiền.

Nếu cần so tổng GBV giữa nhóm, nên dùng:

- **Dot plot** với y log và nhãn giá trị gốc, hoặc
- Bar chart tuyến tính nếu muốn nhấn mạnh **lượng tiền cộng**.

### 22.3. Stacked chart trên log y

Các tầng stack cộng trong không gian số học gốc. Biểu diễn tổng stack qua log y khiến độ cao các tầng không có ý nghĩa cộng trực quan. Tránh kết luận tỷ lệ đóng góp từ chiều cao tầng đã log-transform.

## 23. Nhãn, caption và ghi chú biểu đồ: mẫu tối thiểu cần có

Một biểu đồ log phát hành cho người ra quyết định nên có:

| Thành phần | Ví dụ cho bộ dữ liệu 20 đơn |
| --- | --- |
| **Tiêu đề** | “Phân phối GBV của 20 đơn hoàn tất — cohort giả định” |
| **Trục** | “GBV mỗi đơn (triệu VND; x log10)” |
| **Tick** | 0,1; 1; 10; 100 |
| **Trục số lượng** | “Số đơn trong mỗi khoảng bội số” |
| **Mẫu** | `n=20`, mỗi đơn một quan sát |
| **Phạm vi** | Đơn `COMPLETED`, dữ liệu giả định, đã chuẩn hóa VND |
| **Xử lý dữ liệu** | 20/20 giá trị dương; không loại ngoại lệ |
| **Điểm chính** | 18/20 đơn ≤5 triệu; O20 80 triệu chiếm 67,51% GBV |
| **Giới hạn** | Mẫu nhỏ, histogram phụ thuộc bin; trục log nhấn mạnh hệ số nhân |
| **Nguồn/kỳ** | “Dữ liệu minh họa, không đại diện cho doanh nghiệp thực” |

### Caption có thể dùng trực tiếp

> “Trục x dùng **log10**, nên mỗi khoảng từ 0,1→1→10→100 triệu VND có chiều dài bằng nhau và thể hiện **gấp 10 lần**, không phải tăng cùng số tiền. Biểu đồ gồm 20 đơn COMPLETED giả định, không lọc ngoại lệ. Trung vị GBV là **1,15 triệu VND**, trung bình **5,925 triệu VND**; đơn lớn nhất **80 triệu** chiếm khoảng **67,51%** tổng **118,5 triệu VND**. Dữ liệu phân bố lệch phải mạnh, nên khi đánh giá “đơn điển hình” cần nhìn trung vị/percentiles, còn khi đánh giá tổng tiền phải kiểm tra phần đuôi.”

Caption này làm rõ **trục, đơn vị, mẫu và hai câu hỏi khác nhau**, không chỉ viết “dùng log vì dữ liệu lệch”.

### Khi biểu đồ dùng hai panel

Đặt tên rõ **Linear** và **Log10**, giữ dữ liệu và đơn vị giống nhau. Cân nhắc một dòng bổ sung:

> “Hai panel dùng đúng một tập 20 đơn, khác nhau chỉ ở phép ánh xạ vị trí.”

## 24. Những nguy cơ thường gặp khi đổi đơn vị hoặc trục

### 24.1. Đổi VND sang triệu VND nhưng quên đổi nhãn

Điểm **80.000.000 VND** → **80 triệu VND**, nhưng trục vẫn hiển thị 80.000.000 làm số bị sai gấp một triệu lần so với nhãn.

Cần audit `currency`, `unit_scale`, lịch sử thay đổi schema và các giá trị **trước khi plot**.

### 24.2. Dữ liệu có hai đơn vị lẫn nhau

Một nguồn ghi **VND**, nguồn khác ghi **nghìn VND**, khi merge có thể tạo một “đuôi lớn” giả. Log scale có thể khiến hai cụm tách nhau nhưng không sửa lỗi đơn vị.

### 24.3. Chỉ hiển thị log nhưng nói “đã xử lý ngoại lệ”

Chuyển trục chỉ **nén khoảng cách thị giác**. Một lỗi nhập 80.000 triệu thay vì 80 triệu vẫn là lỗi; phải xác minh nguồn.

### 24.4. Không đồng bộ trục khi so vùng/tháng

Nếu panel Bắc có xlim 0,1–100 nhưng Nam có xlim 1–1.000, hai phân phối có thể trông giống nhau dù khác quy mô rất lớn. Dùng **cùng log ticks, dải, bin edges và đơn vị**, báo n từng nhóm.

### 24.5. Cắt dữ liệu ngoài dải mà không ghi

Nếu xlim 0,1–100 và có một đơn 120 triệu, điểm sẽ không hiển thị. Cần mở dải hoặc chú thích cụ thể **số quan sát ngoài phạm vi**, không tiếp tục gọi biểu đồ là “toàn bộ đơn”.

### 24.6. Dùng log10 ticks trên hình nhưng dùng log tự nhiên trong chú giải

Cả hai là thang log, nhưng số \(z\) của phép biến đổi khác. Cần ghi cơ số và giá trị tick; nếu tick là **VND gốc**, người xem không nhất thiết phải biết cơ số để đọc tiền, nhưng caption vẫn nên ghi `log10` theo thiết kế.

### 24.7. Đổi biểu đồ sau khi xem câu chuyện

Chọn linear, log10, log1p và bin width cho đến khi nhóm mình “trông tốt nhất” là cherry-picking trong trực quan hóa. Nếu làm nhiều biểu đồ để khám phá, hãy báo các phiên bản chính và nêu lý do chọn final.

## 25. So sánh phân phối giữa các nhóm: dùng chung bins và cỡ mẫu rõ ràng

Bộ dữ liệu 20 đơn chỉ có một cohort, nhưng khi cần so **hai phân khúc hoặc hai kỳ**, có một số quy tắc:

1. **Giống nhau về metric**: GBV/đơn COMPLETED, đơn vị VND và quy tắc lọc.
2. **Giống nhau về bin edges**, có thể tính dựa vào một dải toàn cục được chốt.
3. **Giống nhau về trục log và ticks**.
4. Nếu n khác nhau, để so **hình dạng phân phối** thì hiển thị **% số đơn/bin**; nếu so **quy mô đơn**, giữ **counts** và báo n.
5. Báo riêng **tỷ lệ zero và thiếu** nếu có.
6. Báo trung vị, P90/P95 và tỷ trọng top tail của mỗi nhóm với định nghĩa giống nhau.
7. Không suy kết luận nhân quả chỉ từ hai histogram; cần thiết kế phù hợp nếu hỏi “một can thiệp làm thay đổi phân phối”.

### Một ví dụ phụ về đọc chênh lệch trên log

Giả sử nhóm A có một mức quan sát **1 triệu**, nhóm B **2 triệu**; một cặp khác A **10 triệu**, B **20 triệu**. Trong cả hai cặp, B gấp **2 lần** A, nên đoạn ngang trên log scale bằng nhau.

Nhưng mức tăng tuyệt đối lần lượt **+1 triệu** và **+10 triệu**. Nếu quyết định phân bổ ngân sách phụ thuộc số VND, phải báo thêm **chênh lệch tuyệt đối**.

Các con số phụ ở đoạn này **không là 4 đơn mới** của bảng chính.

## 26. Log scale và biểu đồ hồi quy: diễn giải hệ số không giống nhau

Trục log dùng cho hình ảnh **không tự đổi mô hình thống kê**. Nếu thực sự mô hình hóa giá trị log, việc diễn giải hệ số cần cẩn trọng:

### 26.1. Log outcome, biến giải thích tuyến tính

\[
\ln(Y)=\alpha+\beta X+\epsilon,
\]

với \(Y>0\). Tăng \(X\) thêm 1 đơn vị liên quan đến thay đổi dự báo trên **thang log** là \(\beta\); dưới cách diễn giải phù hợp, tỷ lệ nhân trên **giá trị hình học/conditional median** là \(e^\beta\).

Phần trăm chính xác trên thang biến đổi là:

\[
100(e^\beta-1)\%.
\]

Với \(\beta\) nhỏ, gần \(100\beta\%\). **Không mặc định** đây là thay đổi chính xác của **trung bình cộng \(E[Y\mid X]\)**, vì đổi ngược log có **retransformation bias** nếu bỏ qua phân phối residual.

### 26.2. Log biến giải thích, outcome tuyến tính

\[
Y=\alpha+\beta\ln(X)+\epsilon.
\]

Khi \(X\) nhân \(k\), giá trị dự đoán \(Y\) thay đổi \(\beta\ln(k)\), **không phải \(\beta k\)**. Cần xác định đơn vị của Y để báo.

### 26.3. Log–log

\[
\ln(Y)=\alpha+\beta\ln(X)+\epsilon.
\]

Trong mô hình này, \(\beta\) là **elasticity** của đối tượng dự báo trên thang log; thay đổi nhỏ 1% của X tương ứng xấp xỉ \(\beta\)% thay đổi của Y, với các điều kiện mô hình phù hợp.

**Cảnh báo phạm vi:** đây chỉ là bối cảnh giúp tránh diễn giải sai khi chuyển từ **log-axis chart** sang **mô hình dùng log-transform**. Bài không kiểm định một mô hình hồi quy trên 20 đơn để đưa ra kết luận thực nghiệm.

## 27. R: kiểm tra số học và vẽ hai trục bằng base R

Đoạn R sau độc lập với Python, dùng cùng 20 giá trị:

~~~r
gbv_million <- c(
  0.2, 0.3, 0.4, 0.5, 0.6,
  0.7, 0.8, 0.9, 1.0, 1.1,
  1.2, 1.3, 1.4, 1.5, 1.6,
  2.0, 3.0, 5.0, 15.0, 80.0
)

stopifnot(
  length(gbv_million) == 20L,
  all(is.finite(gbv_million)),
  all(gbv_million > 0),
  isTRUE(all.equal(sum(gbv_million), 118.5)),
  isTRUE(all.equal(mean(gbv_million), 5.925)),
  isTRUE(all.equal(median(gbv_million), 1.15))
)

# R mặc định quantile type=7, khớp np.percentile method='linear'.
qs <- quantile(
  gbv_million,
  probs = c(0.75, 0.90, 0.95),
  type = 7
)
stopifnot(
  isTRUE(all.equal(as.numeric(qs), c(1.70, 6.00, 18.25)))
)

# Sáu khoảng theo cấp số nhân, log10 từ -1 tới 2.
edges <- 10^seq(-1, 2, length.out = 7)
bins <- cut(
  gbv_million, breaks = edges,
  right = FALSE, include.lowest = TRUE
)
counts <- as.integer(table(bins))
stopifnot(identical(counts, c(2L, 6L, 9L, 1L, 1L, 1L)))

# Cùng dữ liệu, cùng thứ tự đơn, chỉ khác cách đặt trục x.
old_par <- par(mfrow = c(1, 2), mar = c(4, 4, 3, 1))

plot(
  gbv_million, seq_along(gbv_million),
  xlim = c(0, 85),
  xlab = "GBV (triệu VND)",
  ylab = "Thứ tự đơn (đã sắp)",
  main = "Tuyến tính",
  pch = 19
)

plot(
  gbv_million, seq_along(gbv_million),
  xlim = c(0.1, 100),
  log = "x",
  xaxt = "n",
  xlab = "GBV (triệu VND; log10)",
  ylab = "Thứ tự đơn (đã sắp)",
  main = "Log10",
  pch = 19
)
axis(1, at = c(0.1, 1, 10, 100), labels = c("0,1", "1", "10", "100"))

par(old_par)

cat("N:", length(gbv_million), "\n")
cat("Tổng triệu VND:", sum(gbv_million), "\n")
cat("P75/P90/P95:", qs, "\n")
cat("Counts theo sáu log bins:", counts, "\n")
~~~

### Hướng đọc

- Panel tuyến tính nhấn mạnh **khoản tiền tuyệt đối**.
- Panel log10 nhấn mạnh **hệ số nhân**.
- Bốn tick chính được gắn nhãn theo **triệu VND gốc**.
- Kết quả `counts = 2, 6, 9, 1, 1, 1` phải khớp Python và bảng ở mục 11.

**Đừng gọi vị trí y là thời gian.** Các điểm đã được sắp theo GBV, không có `order_created_at` trong bộ dữ liệu.

## 28. SQL: chốt đúng grain và đơn vị trước khi đưa vào Python/R

Trong hệ thống giả định, dữ liệu có thể đến từ bảng giao dịch. Mục tiêu truy vấn là đưa ra một **bảng một hàng/đơn** và kiểm tra số tiền dương, không phải “tính log cho đúng”.

Ví dụ PostgreSQL dùng dữ liệu **20 giá trị được nhúng trực tiếp** để người học đối chiếu số học, không cần bảng doanh nghiệp:

~~~sql
WITH sample_values AS (
    SELECT
        ordinality::integer AS order_rank,
        gbv_million::numeric AS gbv_million
    FROM UNNEST(ARRAY[
        0.2, 0.3, 0.4, 0.5, 0.6,
        0.7, 0.8, 0.9, 1.0, 1.1,
        1.2, 1.3, 1.4, 1.5, 1.6,
        2.0, 3.0, 5.0, 15.0, 80.0
    ]::numeric[]) WITH ORDINALITY AS v(gbv_million, ordinality)
)
SELECT
    COUNT(*) AS orders_n,
    SUM(gbv_million) AS total_million_vnd,
    AVG(gbv_million) AS mean_million_vnd,
    MIN(gbv_million) AS min_million_vnd,
    MAX(gbv_million) AS max_million_vnd,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY gbv_million
    ) AS median_million_vnd,
    PERCENTILE_CONT(0.9) WITHIN GROUP (
        ORDER BY gbv_million
    ) AS p90_million_vnd,
    SUM(CASE WHEN gbv_million > 10 THEN 1 ELSE 0 END)
        AS orders_over_10_million
FROM sample_values;
~~~

Kỳ vọng:

- `orders_n=20`
- `total_million_vnd=118.5`
- `mean_million_vnd=5.925`
- `min=0.2`, `max=80`
- `median=1.15`
- `p90=6` theo nội suy tuyến tính phù hợp
- `orders_over_10_million=2`

### Nếu dùng bảng giao dịch thật

1. Chốt **đơn hoàn tất hợp lệ**; không lấy trạng thái hủy hoặc đơn test.
2. Một **order_id duy nhất** trong cohort; không cộng bản ghi trạng thái trùng.
3. Chuyển đơn vị/currency trước khi ghép; không coi VND và nghìn VND như cùng trường.
4. Phân biệt **gross booking value** với **net revenue**, refunds, discount và thuế.
5. Xác minh `gbv_vnd` dương theo hợp đồng metric; nếu có 0/âm thật sự, phải giải thích và xử lý theo quy tắc khác.
6. Lưu `data_as_of`, event cutoff, thời gian ghi nhận và phiên bản định nghĩa.
7. Đối chiếu **count, sum, min/max và percentiles** giữa SQL và Python/R trước khi tạo hình.
8. Khi có một đơn rất lớn, kiểm tra dữ liệu nguồn, không tùy tiện xóa để “ổn định log axis”.

**SQL truy vấn ví dụ chỉ dùng dữ liệu 20 đơn cho học tập; không đại diện cho bảng thật của một doanh nghiệp.**

## 29. Từ biểu đồ đến khuyến nghị kinh doanh có căn cứ

Giả sử người quản lý hỏi:

> “Giá trị đơn trung bình cao; nên thiết kế sản phẩm cho mọi khách như khách đặt đơn 80 triệu không?”

Trả lời hợp lý từ **dữ liệu 20 đơn**:

- Trung bình cộng **5,925 triệu** phản ánh tổng 118,5 triệu/20 đơn, **bị tác động mạnh bởi đuôi lớn**.
- Trung vị **1,15 triệu** phù hợp hơn để mô tả **đơn giữa của mẫu**.
- **18/20 đơn** có giá trị không quá **5 triệu**, nên một trải nghiệm được tối ưu chỉ cho nhóm đơn rất lớn có nguy cơ bỏ qua phần lớn lượt đơn.
- **2/20 đơn** có giá trị trên 10 triệu nhưng chiếm khoảng **80,17% tổng GBV**, nên nhóm đơn lớn vẫn quan trọng cho rủi ro, xác minh và quy trình vận hành.
- Log axis giúp **nhìn thấy cả hai vùng**, nhưng **không xác định** có nên ưu tiên khách nhỏ hay khách lớn. Muốn quyết định cần thêm margin, nhu cầu hỗ trợ, hành vi khách, phân khúc, chi phí và nghiên cứu nhân quả nếu thay đổi sản phẩm.

### Ba cách nói phải tách

- **Mô tả:** “Đuôi phải dài; trung vị thấp hơn nhiều so với trung bình; hai đơn lớn nhất đóng góp 80,17% GBV của mẫu.”
- **Dự đoán:** “Nếu dự báo GBV kỳ sau, cần mô hình và kiểm định ngoài mẫu; thay trục log chưa phải mô hình dự báo.”
- **Nhân quả:** “Nếu thay trải nghiệm dành cho đơn lớn, tác động lên hoàn tất hoặc GBV cần thiết kế so sánh thích hợp; histogram không chứng minh được.”

**Cách vẽ tốt giúp hỏi đúng câu hỏi tiếp theo, nhưng không thay thế kế hoạch phân tích.**

## 30. Lỗi diễn giải thường gặp và cách sửa

| Phát biểu hoặc thao tác sai | Vấn đề | Cách sửa |
| --- | --- | --- |
| “Khoảng 1→10 và 10→100 dài bằng nhau, vậy tăng thêm bằng nhau” | Nhầm tỷ lệ nhân với hiệu tiền | Ghi **gấp 10 lần**, không phải +9 và +90 triệu bằng nhau |
| “Log scale làm đơn 80 triệu bớt quan trọng” | Trục không đổi tổng tiền | Báo **67,51% tổng GBV** của đơn lớn nhất |
| “Giá trị âm/0 cứ cho vào log” | Log chuẩn chỉ cho số dương | Kiểm tra miền và biểu diễn zero/âm riêng |
| “Thêm 0,000001 cho mọi zero là vô hại” | Vị trí phụ thuộc hằng số tùy ý | Báo zero mass; chọn phép biến đổi có ý nghĩa và nêu rõ |
| “Đặt x log đã biến dữ liệu thành log” | Nhầm scale hiển thị với transform | Giữ raw, ghi rõ thao tác |
| “Mean(log x) là trung bình GBV” | Khác trung bình cộng | Phân biệt trung bình nhân và tổng tiền |
| “Log bins đều nhau về triệu VND” | Các bin đều trên log, không đều số tiền | Ghi khoảng nhân và edges |
| “Density=True nghĩa là % mỗi bin” | Density có đơn vị theo độ rộng | Dùng counts/% per bin khi cần |
| “Cắt đơn 80 triệu vì outlier” | Có thể bỏ dữ liệu hợp lệ quan trọng | Audit source, báo sensitivity riêng |
| “Biểu đồ log cần có trục bắt đầu từ zero” | Log(0) không xác định | Tick dương, chú thích và zero panel nếu có |
| “Dùng log bar để tỷ lệ độ dài biểu diễn tổng tiền” | Không có zero baseline | Linear bar hoặc log dot với nhãn |
| “Mỗi panel một log xlim tùy ý” | Dễ tạo chênh lệch thị giác giả | Cùng ticks, xlim, đơn vị, bins |
| “P95 18,25 triệu là đơn thực 18,25 triệu” | Percentile nội suy | Nêu quy tắc và n |
| “Kết quả histogram là dự báo/kết quả nhân quả” | Chỉ mô tả phân phối | Phân biệt ba mục tiêu analytics |
| “Tỷ trọng % số đơn cũng là % GBV” | Mẫu số khác | Báo cả count share và money share |
| “80 triệu là doanh thu thuần” | Metric GBV chưa trừ phí/hoàn tiền | Chốt định nghĩa metric |
| “Cùng hình dạng log nghĩa là tổng tiền bằng nhau” | Scale và n/mức khác nhau | Kiểm tra counts, đơn vị và aggregate |
| “Lệch phải → chắc phải biến đổi log để chạy thống kê” | Không phải định luật mô hình | Xem estimand, mô hình, giả định và độ nhạy |

## 31. Bài tập thực hành: tự đọc trục log và viết caption

### Đề bài

**Chỉ dùng bộ dữ liệu 20 đơn của mục 2**, trừ các câu nói rõ là ví dụ phụ. Không cộng các ví dụ 1/9 triệu hay 100 user có zero vào dữ liệu chính.

1. Nêu **grain, KPI, đơn vị** và quần thể mà histogram chính đang mô tả.
2. Tính tổng GBV của 20 đơn bằng cách nhóm 15 giá trị đầu và 5 giá trị cuối.
3. Tính trung bình cộng, trung vị và tỷ số mean/median.
4. Có bao nhiêu đơn có giá trị **không quá 2 triệu**? Bao nhiêu đơn không quá 5 triệu?
5. Đơn 80 triệu chiếm bao nhiêu phần trăm tổng GBV?
6. Hai đơn 15 và 80 triệu chiếm bao nhiêu phần trăm tổng GBV? Phân biệt với tỷ lệ **số đơn**.
7. Nếu bỏ đơn lớn nhất **chỉ để kiểm tra độ nhạy**, trung bình 19 đơn còn lại là bao nhiêu? Có được đổi KPI chính thành số ấy không?
8. Dùng quy tắc percentiles type 7, tính P75, P90 và P95.
9. Tại sao P90=6 triệu không đòi có một đơn thực đúng 6 triệu?
10. Nếu trục tuyến tính 0–80 triệu, khoảng 0–2 triệu chiếm bao nhiêu phần chiều dài trục?
11. Trên log10, vì sao 1→2 và 10→20 triệu có cùng khoảng cách?
12. So 0,2→2 với 2→20 triệu: cả hai là bao nhiêu lần? Chênh lệch tuyệt đối của mỗi đoạn?
13. Tick 0,1; 1; 10; 100 trên trục **triệu VND** tương ứng tiền gốc nào?
14. Vì sao không thể đặt 0 VND làm min của log axis?
15. Tính số đơn của sáu bin với edges \(10^{-1},10^{-0,5},1,10^{0,5},10,10^{1,5},100\).
16. Vì sao các bin trên có độ rộng **theo VND gốc** không bằng nhau dù hiển thị bằng nhau trên log?
17. Khi y là **counts**, có được gọi hình là “mật độ trên VND” không? Cần thay thế nhãn thế nào?
18. Một người lấy \(\sum_i\log(x_i)\) để tính tỷ trọng GBV ở mỗi bin. Điều gì sai?
19. Nếu một bộ dữ liệu **khác** có 70 zero và 30 giá trị dương trên 100 user, cần caption gì khi chỉ vẽ log phần dương?
20. Phân biệt dùng `ax.set_xscale("log")` với việc tạo `z=np.log10(x)`.
21. Với ví dụ phụ 1 và 9 triệu, tính trung bình cộng và trung bình nhân.
22. Nếu giá trị có thể âm, nêu hai lựa chọn trực quan hóa phù hợp hơn log chuẩn.
23. Nêu bốn điều cần kiểm tra khi một giá trị 80 triệu trông khác thường.
24. Khi so Bắc/Nam có n khác nhau, vì sao cần cùng bin edges và có thể dùng **% đơn/bin**?
25. Viết caption **100–150 từ** cho histogram log của 20 đơn, ghi trục, đơn vị, n, median, mean, top-tail, giải thích “gấp 10 lần” và giới hạn.

### Tự đối chiếu

1. Grain **một order COMPLETED**, KPI **GBV mỗi đơn**, đơn vị **triệu VND**, n=20 đơn giả định; không phải unique user hay toàn công ty.
2. 15 số 0,2…1,6 tổng **13,5 triệu**; năm số 2+3+5+15+80 = **105 triệu**; tổng **118,5 triệu**.
3. Mean **5,925 triệu**, median **1,15 triệu**, tỷ số khoảng **5,15**.
4. Có **16/20 đơn ≤2 triệu**; có **18/20 đơn ≤5 triệu**.
5. \(80/118,5\approx\boxed{67,51\%}\).
6. \((15+80)/118,5\approx\boxed{80,17\%}\) **tổng tiền**, nhưng **2/20=10% số đơn**.
7. \((118,5-80)/19=38,5/19\approx\boxed{2,026\ \text{triệu}}\). Chỉ báo như **sensitivity**, không tự sửa thống kê chính.
8. P75 **1,70**, P90 **6,00**, P95 **18,25 triệu** theo type 7.
9. Percentile có thể là **nội suy** giữa hai quan sát, không nhất thiết trùng một giá trị trong bảng.
10. \(2/80=2,5\%\) chiều dài trục.
11. Cả hai **x2**, nên cùng khoảng log10 bằng \(\log_{10}2\approx0,3010\).
12. Cả hai **x10**; chênh tuyệt đối lần lượt **+1,8 triệu** và **+18 triệu**.
13. **100.000**, **1.000.000**, **10.000.000**, **100.000.000 VND**.
14. Vì \(\log(0)\) không xác định; phải thể hiện zero riêng hoặc chọn phép biến đổi phù hợp, không ngầm bỏ.
15. **2, 6, 9, 1, 1, 1** đơn; tổng 20.
16. Cùng bề rộng **0,5 trên log10** nghĩa là cùng hệ số cạnh \(\sqrt{10}\), nhưng khác mức tăng tuyệt đối ở VND.
17. Không. Y là **số đơn trong khoảng**, hoặc đổi thành **% đơn trong khoảng** bằng count/n.
18. Log của giá trị **không phải giá trị tiền cộng**; tỷ trọng GBV phải dùng \(\sum x_i\) gốc.
19. Ghi rõ **70/100 user = 70% có zero** và histogram log chỉ gồm **30 user có dương**.
20. `set_xscale` chỉ đổi vị trí hiển thị; `log10(x)` tạo biến mới cần giải thích/tính toán khác.
21. Trung bình cộng **5 triệu**, trung bình nhân **3 triệu**.
22. Dùng **trục tuyến tính có dấu**, hoặc **symlog** với `linthresh` và caption đầy đủ; có thể dùng hai panel.
23. Kiểm tra nguồn order, currency/đơn vị, duplicate, trạng thái và điều chỉnh/hoàn tiền; nếu hợp lệ giữ lại.
24. Nếu bins khác, hình dạng không so công bằng. `% số đơn/bin` giúp so **hình dạng** khi n khác; báo n để không che quy mô.
25. Bản đạt phải có **n=20**, GBV dương theo **triệu VND**, trục log10 với tick **0,1→1→10→100 = x10 mỗi bước**, mean **5,925**, median **1,15**, 18/20 đơn ≤5 triệu, đơn 80 triệu **67,51% tổng**, không loại ngoại lệ và cảnh báo mẫu nhỏ/log không đổi tổng.

## 32. Checklist trước khi xuất bản biểu đồ dữ liệu lệch

~~~text
ĐÚNG CÂU HỎI VÀ DỮ LIỆU
[ ] Câu hỏi là phân phối, giá trị đơn điển hình, tổng tiền hay so sánh nhóm?
[ ] Grain rõ ràng (order/user/event), định nghĩa GBV đúng.
[ ] Currency và đơn vị gốc đã xác minh; không trộn VND với nghìn/triệu VND.
[ ] Trạng thái đơn và khung thời gian có quy tắc.
[ ] Không có order trùng, đơn test hoặc lỗi dữ liệu âm thầm.
[ ] Missing, zero, negative được đếm và xử lý có lý do.
[ ] Kiểm tra count, sum, min/max, mean, median, percentiles và tail share.

CHỌN TRỤC VÀ BIỂU ĐỒ
[ ] Tất cả giá trị dùng log axis đều >0.
[ ] Trục log thật sự phù hợp câu hỏi về hệ số nhân.
[ ] Có lựa chọn linear đối chứng nếu cần đọc tiền tuyệt đối.
[ ] Không dùng bar chiều cao từ 0 trên trục log để mô tả tổng.
[ ] Các log bins đã được chốt, có cùng bội số, ranh giới rõ.
[ ] Nếu so nhiều nhóm/kỳ, dùng cùng bins, xlim và ticks.
[ ] Y của histogram là counts, %, hoặc density có đơn vị rõ.
[ ] Không cắt đuôi cao/giá trị ngoài xlim mà không báo.
[ ] Không dùng phép biến đổi log để tự coi là xử lý outlier.

CHÚ THÍCH VÀ KHẢ NĂNG ĐỌC
[ ] Title và trục ghi đơn vị VND/triệu VND.
[ ] Nêu log10 (hoặc cơ số/transform được dùng).
[ ] Ticks hiển thị giá trị gốc và giải thích mỗi bậc là hệ số nhân.
[ ] Nếu plot đã transform log, nhãn không giả vờ còn là giá trị VND thẳng.
[ ] Có n, số lượng zero/negative bị xử lý và phạm vi lọc.
[ ] Có con số median, mean, top-tail bên cạnh hình.
[ ] Giải thích một khoảng bằng nhau trên log không là cùng lượng tiền tăng.
[ ] Không lấy % số đơn thay % tổng GBV.
[ ] Caption nêu hạn chế mẫu, cách chọn bin và định nghĩa metric.

HÀNH ĐỘNG VÀ BÀN GIAO
[ ] Thông điệp chính cân bằng giữa phần thân phân phối và đuôi cao.
[ ] Không suy kết luận dự đoán/nhân quả từ histogram mô tả.
[ ] Có dữ liệu/định nghĩa nguồn và code tái lập được.
[ ] Đối soát Python/R/SQL hoặc cùng một quy trình chuẩn.
[ ] Không cherry-pick scale/bin để củng cố câu chuyện mong muốn.
[ ] Người đọc có thể giải thích chính xác x2, x10 và sự khác biệt pp/% nếu có.
~~~

**Ghi nhớ:** Dữ liệu lệch phải mạnh có thể làm biểu đồ tuyến tính **dồn phần lớn quan sát vào một góc**. Trục **log10** giúp nhìn rõ mức chênh lệch **theo hệ số nhân**, với các tick 0,1→1→10→100 triệu VND có khoảng cách bằng nhau dù mức tăng tiền tuyệt đối rất khác. Nhưng **log scale chỉ thay cách biểu diễn**, không đổi dữ liệu, tổng tiền hay giá trị của các đơn lớn. Trong ví dụ 20 đơn, **trung vị 1,15 triệu**, **trung bình 5,925 triệu** và đơn **80 triệu chiếm 67,51% tổng 118,5 triệu** là ba thông tin phải được đọc cùng nhau. Một biểu đồ đúng cần **đơn vị, mẫu số, quy tắc bins, xử lý zero/âm, ticks dễ hiểu và caption trung thực** — rồi mới trở thành đầu vào đáng tin cho quyết định kinh doanh.
