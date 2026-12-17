# Sai lầm loại I, loại II và statistical power

Trong **DATA_ANALYTICS**, kiểm định giả thuyết giúp chuyển một câu hỏi kinh doanh như “Giao diện gửi yêu cầu liên hệ mới có làm thay đổi tỷ lệ người gửi liên hệ không?” thành **giả thuyết, phép đo và quy tắc ra quyết định**. Nhưng kiểm định không bảo đảm kết luận luôn đúng: đôi khi nó báo có thay đổi khi thực tế không có; đôi khi nó không phát hiện được một thay đổi có thật.

Bài thuộc chương **Kiểm định giả thuyết cơ bản** này làm rõ **sai lầm loại I (Type I error)**, **sai lầm loại II (Type II error)** và **statistical power (độ mạnh kiểm định)**. Ta học cách diễn giải các đại lượng này **theo nhiều lần lặp giả định của một thiết kế**, hiểu vì sao một kết quả `p > 0,05` không chứng minh “không có hiệu ứng”, và dùng Python hoặc R để kiểm tra một ví dụ có dữ liệu, ước lượng cỡ mẫu và đánh giá các rủi ro trước khi đưa ra khuyến nghị.

Ví dụ xuyên suốt sử dụng **một nền tảng cho thuê giả định** thử nghiệm giao diện gửi yêu cầu liên hệ. Mọi số người, số chuyển đổi và thông số thiết kế đều là **dữ liệu học tập tổng hợp**; chúng **không phải** số liệu hay kết luận của một thử nghiệm thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Viết đúng **giả thuyết không `H_0`** và **giả thuyết đối `H_1`** cho một chỉ số có grain, kỳ và tập đủ điều kiện rõ ràng.
2. Phân biệt **“bác bỏ `H_0`”** với **“không bác bỏ `H_0`”**; không dùng `p > \alpha` để tuyên bố `H_0` đúng.
3. Định nghĩa sai lầm loại I bằng `\alpha` và loại II bằng `\beta`, với điều kiện **trạng thái thực của tổng thể**.
4. Giải thích **power = `1-\beta`** đối với **một hiệu ứng cụ thể, thiết kế cụ thể và quy tắc kiểm định cụ thể**.
5. Tính một **kiểm định hai tỷ lệ độc lập** bằng công thức z gần đúng, xác định p-value, hiệu số tỷ lệ, khoảng tin cậy và giới hạn.
6. Hiểu vai trò của **mức ý nghĩa, cỡ mẫu, phương sai, MDE, phân bổ nhóm, kiểm định một/hai phía và nhiều phép thử** đối với power và sai lầm.
7. Phân biệt **ý nghĩa thống kê** với **ý nghĩa kinh doanh**, và phân biệt **random sampling** với **random assignment**.
8. Chuẩn bị kế hoạch kiểm định có thể kiểm toán: đo lường đúng, pre-registration, kiểm soát “nhìn kết quả nhiều lần”, kiểm tra đơn vị ngẫu nhiên và báo cáo cả hiệu ứng lẫn bất định.

## 2. Bài toán xuyên suốt và hợp đồng chỉ số

Đội sản phẩm giả định thử một giao diện mới giúp người đang tìm thuê dễ gửi yêu cầu liên hệ với người đăng tin. Mục tiêu kinh doanh là **tăng tỷ lệ người dùng gửi được ít nhất một yêu cầu liên hệ hợp lệ**.

| Thành phần | Định nghĩa minh họa |
| --- | --- |
| **Đơn vị ngẫu nhiên hóa** | **Một người dùng đủ điều kiện**, `user_id` duy nhất |
| **Nhóm kiểm soát (C)** | Giao diện hiện tại |
| **Nhóm thử nghiệm (T)** | Giao diện mới |
| **Cửa sổ kết quả** | Trong **7 ngày kể từ lần tiếp xúc đầu tiên** với phiên bản được gán |
| **Biến kết quả** | `converted_user = 1` nếu người dùng có **ít nhất một** yêu cầu liên hệ hợp lệ trong cửa sổ, nếu không là `0` sau khi cửa sổ hoàn tất |
| **Grain dữ liệu phân tích** | **Một dòng mỗi `user_id` được phân nhóm**, không phải mỗi phiên hay mỗi lần nhấn |
| **Tham số quan tâm** | `\Delta=p_T-p_C`, chênh lệch **xác suất chuyển đổi tuyệt đối** giữa nhóm T và C |
| **Hướng kiểm định chính** | **Hai phía:** giao diện mới có thể làm tỷ lệ cao hơn hoặc thấp hơn |
| **Mức ý nghĩa được chọn trước** | `\alpha=0,05` |
| **Mức thay đổi đáng quan tâm khi thiết kế** | **+3 điểm phần trăm**, giả sử `p_C=10\%` và `p_T=13\%` |

**Tại sao dùng một dòng mỗi người?** Nếu giao diện được phân ngẫu nhiên theo người nhưng người A có 15 phiên và người B có 1 phiên, đếm các phiên như 16 quan sát độc lập sẽ khiến người A có trọng số lớn hơn và sai số chuẩn có thể quá nhỏ. Phải tổng hợp cờ chuyển đổi từ phiên/event về **người đã được phân ngẫu nhiên** theo cửa sổ đo trước khi kiểm định.

**Phân biệt các thước đo:** từ 10% lên 13% là tăng **3 điểm phần trăm** (`13\%-10\%=3` điểm), hay tăng **30% tương đối** so với mức 10% (`3/10=30\%`). Không dùng “tăng 3%” nếu muốn diễn đạt 3 điểm phần trăm.

**Lưu ý về suy luận:** phép chọn người vào thử nghiệm và phép **ngẫu nhiên gán giao diện** là hai bước khác nhau. Nếu việc gán nhóm được thực hiện đúng và không có nhiễu xuyên nhóm, một kiểm định thiết kế phù hợp có thể hỗ trợ suy luận nhân quả **trong tập được thử nghiệm**. Việc suy rộng đến tất cả người dùng còn phụ thuộc dân số, tính đại diện và môi trường triển khai.

## 3. `H_0`, `H_1` và quy tắc quyết định

Gọi `p_C` là tỷ lệ chuyển đổi thật của nhóm kiểm soát trong điều kiện thử nghiệm, `p_T` là tỷ lệ thật của nhóm giao diện mới. Ta xác định:

\[
H_0:\quad p_T-p_C=0,
\qquad
H_1:\quad p_T-p_C\ne0.
\]

Ở bài này, `H_1` là **hai phía**: một mức giảm đáng kể cũng là thay đổi có thể quan trọng về sản phẩm và an toàn trải nghiệm.

Quy tắc kiểm định thông thường đã chọn trước:

1. Tính thống kê kiểm định và **p-value theo `H_0`** với giả định, thiết kế và dữ liệu phù hợp.
2. Nếu `p\le\alpha=0,05`, **bác bỏ `H_0`** theo quy tắc này.
3. Nếu `p>0,05`, **không bác bỏ `H_0`** vì dữ liệu chưa cung cấp đủ bằng chứng theo ngưỡng đã chọn.

Quy tắc này **không có lựa chọn “chấp nhận `H_0` đúng”**. Một thử nghiệm nhỏ có thể **không bác bỏ** dù thay đổi 3 điểm phần trăm là có thật trong tổng thể.

### 3.1. “Có khác biệt” không phải “nên triển khai”

Kiểm định thống kê tập trung vào sự tương thích của dữ liệu với giả thuyết không. Quyết định triển khai còn phải xét:

- Hiệu ứng có **đủ lớn để mang lại giá trị kinh doanh** hay chỉ nhỏ nhưng có ý nghĩa thống kê?
- Có ảnh hưởng xấu đến **tỷ lệ khiếu nại, chất lượng liên hệ, spam, thời gian phản hồi, trải nghiệm người bán** không?
- Chi phí phát triển, bảo trì, vận hành và rủi ro có tương xứng với hiệu ứng không?
- Dữ liệu có thực sự phản ánh cùng điều kiện triển khai, cùng thị trường và cùng nhóm người không?

Do đó, **ngưỡng `\alpha`** và **ngưỡng lợi ích kinh doanh tối thiểu** là hai khái niệm khác nhau, đều nên được chốt trước khi quan sát kết quả.

## 4. Sai lầm loại I: bác bỏ `H_0` trong khi `H_0` thực sự đúng

**Sai lầm loại I (Type I error, false positive)** xảy ra khi **thực tế không có khác biệt theo `H_0`**, nhưng kiểm định cho tín hiệu đủ mạnh để **bác bỏ `H_0`**.

Trong ví dụ: giao diện mới **thực tế không thay đổi tỷ lệ chuyển đổi**, nhưng mẫu ngẫu nhiên có thể tình cờ có nhiều người gửi liên hệ ở nhóm T hơn ở nhóm C, dẫn đến `p\le0,05` và nhóm phân tích tuyên bố “có khác biệt”.

Mức ý nghĩa danh nghĩa:

\[
\alpha
=\Pr(\text{bác bỏ }H_0\mid H_0\text{ đúng}).
\]

Với kiểm định đã được hiệu chỉnh đúng, `\alpha=0,05` có nghĩa: **nếu `H_0` thật sự đúng, qua rất nhiều lần lặp độc lập theo cùng một thiết kế và quy tắc phân tích, xác suất bác bỏ nhầm xấp xỉ hoặc không vượt mức 5% theo quy ước kiểm định**.

Nếu làm **1.000 lần kiểm định hợp lệ độc lập**, tất cả đều có `H_0` đúng và mỗi kiểm định có xác suất báo dương giả đúng bằng 5%, số báo dương giả **kỳ vọng** là:

\[
1.000\times0,05=50\ \text{lần}.
\]

**Không phải** cứ 1.000 lần thì chính xác có 50 lần sai. Đây là **kỳ vọng trên nhiều lần lặp**, không phải danh sách lỗi chắc chắn sẽ xảy ra.

### 4.1. Điều `\alpha=5\%` không có nghĩa

- **Không** có nghĩa “có 5% xác suất `H_0` đúng sau khi thấy `p\le0,05`”.
- **Không** có nghĩa “95% xác suất giao diện mới thực sự tốt hơn”.
- **Không** có nghĩa một công ty chạy 20 phép thử sẽ có đúng một kết luận sai.
- **Không** tự bảo đảm tỷ lệ báo động giả vẫn 5% nếu xem kết quả mỗi ngày, thử nhiều chỉ số hoặc thay kiểm định sau khi thấy dữ liệu.

`\alpha` là một **tỷ lệ sai lầm có điều kiện trên `H_0` đúng** và phụ thuộc vào **toàn bộ quy trình kiểm định**. Nếu dữ liệu có lỗi, ngẫu nhiên hóa bị phá hoặc kiểm định không phù hợp với grain, mức sai lầm thực tế có thể khác ngưỡng danh nghĩa.

## 5. Sai lầm loại II: không bác bỏ `H_0` khi một hiệu ứng thực sự tồn tại

**Sai lầm loại II (Type II error, false negative)** xảy ra khi **một trạng thái cụ thể của `H_1` là thật**, nhưng kiểm định **không bác bỏ `H_0`**.

Trong ví dụ, giả sử ở cấp tổng thể `p_C=10\%` và `p_T=13\%` — tức giao diện mới thực sự tăng **3 điểm phần trăm**. Một lần rút mẫu có thể cho chênh lệch nhỏ, hoặc biến động ngẫu nhiên lớn, khiến `p>0,05`. Nếu chỉ vì vậy mà nhóm kết luận “giao diện không có hiệu quả”, họ đã **diễn giải quá mức** một trường hợp không bác bỏ.

Ký hiệu:

\[
\beta(\Delta)
=\Pr(\text{không bác bỏ }H_0
\mid \text{hiệu ứng thật là }\Delta).
\]

Ta viết rõ `\beta(\Delta)` vì **xác suất bỏ sót phụ thuộc vào hiệu ứng thật là bao nhiêu**. Không có một con số `\beta` duy nhất áp dụng cho mọi hiệu ứng khác 0.

### 5.1. Vì sao khó biết mình vừa mắc loại II?

Trong một lần thử nghiệm thật, **trạng thái tổng thể không được quan sát trực tiếp**. Khi `p=0,18`, người phân tích biết quy tắc đã **không bác bỏ `H_0`**, nhưng **không biết chắc** liệu `H_0` đúng hay tồn tại một hiệu ứng mà nghiên cứu chưa đủ sức phát hiện.

Vì vậy:

- **`p>0,05` không chứng minh hiệu ứng bằng 0**.
- **“Không có bằng chứng đủ mạnh”** không đồng nghĩa với **“bằng chứng không có hiệu ứng”**.
- Muốn chứng minh hiệu ứng đủ nhỏ để coi là tương đương về mặt kinh doanh, cần **ngưỡng tương đương được chốt trước** và một thiết kế kiểm định/ước lượng tương đương phù hợp, không chỉ lấy `p>0,05` từ kiểm định khác biệt.

## 6. Statistical power: khả năng phát hiện một hiệu ứng có thật

**Statistical power (độ mạnh kiểm định)** là xác suất kiểm định **bác bỏ `H_0` khi một hiệu ứng cụ thể thật sự tồn tại**, với cỡ mẫu, mức ý nghĩa, phân phối dữ liệu, thiết kế và quy tắc kiểm định đã xác định.

\[
\operatorname{Power}(\Delta)
=\Pr(\text{bác bỏ }H_0
\mid \text{hiệu ứng thật là }\Delta)
=1-\beta(\Delta).
\]

Nếu một kiểm định có **power 80% để phát hiện mức tăng từ 10% lên 13%**, nghĩa là: **trong những lần lặp giả định mà mức tăng thật là 3 điểm phần trăm, khoảng 80% phép thử sẽ bác bỏ `H_0` theo quy tắc đã chọn**, và khoảng 20% sẽ **không bác bỏ** dù hiệu ứng đó có thật.

**Power 80% không có nghĩa**:

- Hiệu ứng có **80% xác suất tồn tại** trong thí nghiệm đã làm.
- Nếu có `p>0,05` thì `H_0` có xác suất đúng 20%.
- Mọi hiệu ứng nhỏ hơn hay lớn hơn 3 điểm phần trăm đều có power 80%.
- Một kết quả có ý nghĩa thống kê sẽ được **lặp lại với xác suất chính xác 80%** trong mọi hoàn cảnh.

Power là **đặc tính của thiết kế dưới giả định về hiệu ứng thật**, không phải một con số chứng minh tính đúng/sai của giả thuyết sau khi đã nhìn dữ liệu.

### 6.1. Vì sao power khác nhau theo hiệu ứng?

Với cùng `n` và `\alpha`, một chênh lệch **+8 điểm phần trăm** thường dễ phát hiện hơn **+1 điểm phần trăm**, vì tín hiệu so với biến động ngẫu nhiên lớn hơn. Để phát hiện hiệu ứng nhỏ, ta thường cần nhiều quan sát hơn, một biến đo ổn định hơn hoặc một thiết kế giảm nhiễu.

Trong một kiểm định **hai phía**, power tăng khi **độ lớn tuyệt đối của hiệu ứng** tách xa `0`, không chỉ khi hiệu ứng theo chiều tích cực. Dấu của hiệu ứng dùng để diễn giải việc giao diện mới tốt hơn hay tệ hơn.

## 7. Ma trận hai loại sai lầm

Quyết định được đưa ra từ **dữ liệu**, trong khi trạng thái thực **không thể nhìn thấy hoàn toàn**:

| Trạng thái thực của tổng thể | **Bác bỏ `H_0`** (p ≤ α) | **Không bác bỏ `H_0`** (p > α) |
| --- | --- | --- |
| **`H_0` đúng**: không có hiệu ứng | **Sai lầm loại I**, xác suất `\alpha` | **Quyết định đúng**, xác suất `1-\alpha` |
| **Một `H_1` cụ thể đúng**: có hiệu ứng `\Delta` | **Phát hiện đúng theo kiểm định**, xác suất **power `1-\beta(\Delta)`** | **Sai lầm loại II**, xác suất `\beta(\Delta)` |

**Đọc theo hàng, không đọc như xác suất hậu nghiệm.** `\alpha` và `\beta` là xác suất của **quyết định khi đã điều kiện hóa vào sự thật**, không tự cho biết xác suất sự thật nào đúng sau khi thấy quyết định.

### 7.1. Một hình dung bằng 1.000 lần lặp

Hai tình huống phải được xem **riêng**, không gộp thành một tập dữ liệu:

1. Nếu **không có hiệu ứng**, làm 1.000 phép kiểm định hợp lệ với `\alpha=5\%` thì **kỳ vọng** khoảng **50 lần bác bỏ nhầm**.
2. Nếu **hiệu ứng thật là +3 điểm phần trăm** và thiết kế có **power ≈80%** cho hiệu ứng ấy, làm 1.000 phép kiểm định thì **kỳ vọng** khoảng **800 lần bác bỏ** và **200 lần bỏ sót**.

Không thể suy từ hai con số 50 và 200 sang “xác suất một kết quả có ý nghĩa là thật” khi chưa có thông tin về **tỷ lệ giả thuyết thật/sai**, quy trình lựa chọn thử nghiệm và phương pháp suy luận phù hợp.

## 8. Ví dụ dữ liệu: 400 người mỗi nhóm

Một lần chạy thử nghiệm giả định đã hoàn thành 7 ngày theo dõi cho **800 người**, phân ngẫu nhiên cân bằng:

| Nhóm | Số người | Gửi liên hệ hợp lệ ≥1 lần | Không gửi | Tỷ lệ |
| --- | ---: | ---: | ---: | ---: |
| **Control (C)** | **400** | **40** | **360** | **10,00%** |
| **Treatment (T)** | **400** | **52** | **348** | **13,00%** |
| **Tổng** | **800** | **92** | **708** | **11,50%** |

Quan sát thấy:

\[
\widehat p_C=\frac{40}{400}=0,10,\quad
\widehat p_T=\frac{52}{400}=0,13,
\]

\[
\widehat\Delta=\widehat p_T-\widehat p_C
=0,03=3\ \text{điểm phần trăm}.
\]

**Câu hỏi kiểm định:** với cỡ mẫu 400 người mỗi nhóm, chênh lệch +3 điểm phần trăm quan sát được có đủ lớn so với biến động ngẫu nhiên để bác bỏ giả thuyết **hai tỷ lệ thật bằng nhau** ở `\alpha=0,05` hay không?

Để tập trung vào Type I/II/power, ta giả định **ngẫu nhiên hóa hợp lệ**, mỗi người vào một nhóm, kết quả nhị phân đã được chốt đầy đủ, không có người trùng và không có tương quan phức tạp do thiết kế cụm. Nếu các điều kiện ấy không đúng, cần phương pháp phân tích thích hợp chứ không áp công thức độc lập một cách máy móc.

## 9. Tính kiểm định z cho hai tỷ lệ độc lập

### 9.1. Tỷ lệ gộp theo `H_0`

Vì `H_0: p_T=p_C`, trong phép **kiểm định z hai tỷ lệ** ta dùng ước lượng tỷ lệ **gộp** dưới giả thuyết không:

\[
\widehat p_{\mathrm{pool}}
=\frac{40+52}{400+400}
=\frac{92}{800}
=0,115.
\]

Sai số chuẩn **dưới `H_0`**:

\[
\begin{aligned}
SE_0
&=\sqrt{\widehat p_{\mathrm{pool}}
(1-\widehat p_{\mathrm{pool}})
\left(\frac1{n_C}+\frac1{n_T}\right)}\\
&=\sqrt{0,115\times0,885
\left(\frac1{400}+\frac1{400}\right)}\\
&\approx0,02256.
\end{aligned}
\]

Thống kê kiểm định:

\[
z=\frac{\widehat p_T-\widehat p_C}{SE_0}
\approx\frac{0,03}{0,02256}
\approx1,33.
\]

Với giả định gần đúng phân phối chuẩn và kiểm định **hai phía**:

\[
p\text{-value}
=2\Pr(Z\ge|1,33|)
\approx0,184.
\]

Vì **`p≈0,184>0,05`**, kết luận theo quy tắc đã chốt là **không bác bỏ `H_0`**.

### 9.2. Kết quả `p≈0,184` nên được diễn giải thế nào?

Diễn giải phù hợp:

> “Mẫu ghi nhận chênh lệch **+3,00 điểm phần trăm** giữa hai nhóm. Với kiểm định z hai phía ở mức ý nghĩa 5%, dữ liệu **chưa đủ bằng chứng thống kê để bác bỏ giả thuyết hai tỷ lệ thật bằng nhau** (`p≈0,184`).”

**Không viết**:

- “Giao diện mới **không có tác dụng**.”
- “Có **18,4% xác suất** `H_0` là đúng.”
- “Có **81,6% xác suất** giao diện mới tốt hơn.”
- “Chênh lệch +3 điểm phần trăm **chắc chắn là do ngẫu nhiên**.”

**P-value** là xác suất, **giả sử `H_0` và mô hình kiểm định đúng**, thu được thống kê **ít nhất cực đoan như thống kê quan sát** theo quy tắc hai phía. Nó **không** phải xác suất `H_0` đúng sau khi thấy dữ liệu.

## 10. Khoảng tin cậy: điểm ước lượng cần đi cùng độ bất định

Một cách minh họa đơn giản là **khoảng tin cậy Wald gần đúng 95%** cho hiệu số hai tỷ lệ, dùng sai số chuẩn **không gộp**:

\[
SE_{\widehat\Delta}
=\sqrt{
\frac{\widehat p_C(1-\widehat p_C)}{n_C}
+
\frac{\widehat p_T(1-\widehat p_T)}{n_T}
}.
\]

Thay số:

\[
\begin{aligned}
SE_{\widehat\Delta}
&=\sqrt{\frac{0,10(0,90)}{400}
+\frac{0,13(0,87)}{400}}\\
&\approx0,02253.
\end{aligned}
\]

Với hệ số chuẩn khoảng `1,96`:

\[
\begin{aligned}
\mathrm{CI}_{95\%}^{\mathrm{Wald}}
&\approx0,03\pm1,96(0,02253)\\
&\approx[-0,0142;\ 0,0742].
\end{aligned}
\]

Đổi sang **điểm phần trăm**, khoảng gần đúng là **−1,42 đến +7,42 điểm phần trăm**.

**Diễn giải:** dữ liệu còn tương thích với cả một mức giảm nhỏ lẫn một mức tăng có ý nghĩa kinh doanh theo phương pháp khoảng này. **Khoảng chứa 0**, phù hợp với quyết định không bác bỏ `H_0` của ví dụ.

**Đây là khoảng Wald minh họa**, không mặc nhiên là lựa chọn tốt nhất trong mọi thí nghiệm: với cỡ mẫu nhỏ, tỷ lệ sát 0/1 hoặc thiết kế không độc lập, khoảng này có thể có độ phủ kém. Có thể dùng các khoảng cho hiệu hai tỷ lệ như **Newcombe/Wilson** hoặc phương pháp thích hợp với thiết kế khi phân tích thật. Không được trộn p-value của một kiểm định với một khoảng có giả định khác rồi tuyên bố chúng phải luôn khớp chính xác.

### 10.1. Khoảng tin cậy không phải xác suất hậu nghiệm

Theo cách diễn giải tần suất luận thông thường, **quy trình** dựng khoảng 95% có mục tiêu bao phủ tham số cố định trong khoảng 95% lần lặp hợp lệ của thiết kế. Sau khi đã có một khoảng cụ thể, không phát biểu đơn giản “tham số có 95% xác suất nằm trong khoảng này” nếu không sử dụng một phương pháp suy luận có diễn giải xác suất hậu nghiệm phù hợp.

### 10.2. “Không ý nghĩa thống kê” có thể vẫn là bất định lớn

Khoảng **−1,42 đến +7,42 điểm phần trăm** có chiều rộng khoảng **8,84 điểm phần trăm**, rộng hơn mức cải thiện 3 điểm phần trăm mà nhóm sản phẩm quan tâm. Điều này gợi ý cần nhìn lại **cỡ mẫu, biến thiên, phạm vi hiệu ứng kinh doanh và khả năng thu thập thêm dữ liệu theo kế hoạch phù hợp**, thay vì coi kết quả “không ý nghĩa” là chứng cứ để đóng mọi thảo luận.

## 11. Vì sao một hiệu ứng +3 điểm phần trăm có thể bị bỏ sót?

Ta giả định **để lập kế hoạch**, không phải khẳng định thực tế rằng:

\[
p_C=0,10,\qquad
p_T=0,13,\qquad
\Delta=0,03.
\]

Với **400 người mỗi nhóm**, `\alpha=0,05` và kiểm định z **hai phía**, power gần đúng theo mô hình chuẩn chỉ khoảng **26%** cho hiệu ứng +3 điểm phần trăm. Tức **`\beta` khoảng 74%** với đúng giả định về hiệu ứng và mô hình lấy mẫu ấy.

Nhận xét này **không suy ra từ p-value 0,184 của một lần chạy**. Nó là đánh giá **trước hoặc độc lập với kết quả quan sát** của thiết kế khi đặt một hiệu ứng giả định cụ thể.

Một thiết kế có power thấp dễ dẫn đến tình huống:

- Mức tăng có thật nhưng mẫu ngẫu nhiên cho chênh lệch khó phân biệt với 0.
- Kết quả `p>0,05` xuất hiện thường xuyên ngay cả khi hiệu ứng cần phát hiện tồn tại.
- Những ước lượng “có ý nghĩa” hiếm hoi có thể bị lựa chọn vì trị số quan sát quá lớn do dao động ngẫu nhiên (*winner's curse*), nên không thể mặc định rằng chúng ước lượng chính xác mức hiệu ứng thật.

**Chống bỏ sót bằng cách nào?** Xác định mức hiệu ứng có ý nghĩa thực tế từ trước, lên kế hoạch cỡ mẫu và thiết kế, giảm lỗi đo, giữ đúng đơn vị phân nhóm, và không kết luận “không tác dụng” chỉ vì một kiểm định có power thấp không bác bỏ `H_0`.

## 12. Mối quan hệ giữa `\alpha`, `\beta`, power và cỡ mẫu

Giữ **cỡ mẫu, phân phối kết quả, hiệu ứng thật và loại kiểm định** cố định, các thay đổi có xu hướng:

| Điều chỉnh | Tác động điển hình lên xác suất sai lầm và phát hiện |
| --- | --- |
| **Giảm `\alpha` từ 0,05 xuống 0,01** | Khó bác bỏ `H_0` hơn → kiểm soát Type I chặt hơn, nhưng **power thường giảm**, `\beta` tăng |
| **Tăng `\alpha` từ 0,01 lên 0,05** | Dễ bác bỏ hơn → **power tăng**, nhưng chấp nhận rủi ro Type I lớn hơn |
| **Tăng cỡ mẫu hợp lệ** | Sai số ngẫu nhiên thường giảm → **power tăng** cho hiệu ứng khác 0 khi giữ `\alpha` |
| **Hiệu ứng thật lớn hơn về trị tuyệt đối** | Thường dễ phát hiện hơn → **power tăng** |
| **Kết quả ít nhiễu hơn / biến đo chính xác hơn** | Thường tăng khả năng phát hiện hiệu ứng |
| **Ngẫu nhiên hóa lệch 90:10 thay vì 50:50 với cùng tổng n** | Với hai nhóm có phương sai tương tự, thường kém hiệu quả hơn phân bổ cân bằng |
| **Phân tích các event trùng như người độc lập** | Có thể tạo **power giả** do SE quá nhỏ; không phải cải thiện thật |
| **Dùng kiểm định một phía có định trước và phù hợp** | Có thể tăng power cho hướng đã chọn, nhưng không phát hiện/khẳng định hợp lệ ở hướng ngược |
| **Điều chỉnh cho nhiều phép thử** | Thường làm ngưỡng khắt khe hơn, cần cỡ mẫu lớn hơn để giữ cùng power |

**Không có cách “giảm cả hai sai lầm miễn phí” chỉ bằng đổi ngưỡng p-value trên cùng dữ liệu.** Muốn đồng thời giữ `\alpha` thấp và giảm `\beta`, thông thường phải cải thiện **cỡ mẫu, đo lường hoặc thiết kế**.

### 12.1. Một phía hay hai phía?

Với giao diện liên hệ, thay đổi có thể **tăng** hoặc **giảm** chuyển đổi. Bài chọn **hai phía** để cả hai chiều đều là tín hiệu đáng quan tâm. Nếu nghiên cứu chỉ quan tâm một hướng và có cơ sở chọn trước, kiểm định một phía có thể phù hợp, nhưng **không được đổi từ hai phía sang một phía sau khi thấy chênh lệch dương** chỉ nhằm giảm p-value.

Nếu mục tiêu thật là bảo đảm giao diện mới **không làm giảm** chuyển đổi quá một ngưỡng an toàn, đó là bài toán **non-inferiority** với biên đã định trước, **không phải** kiểm định hai phía bằng 0 được đổi tên.

## 13. Lập kế hoạch sample size từ mức hiệu ứng có ý nghĩa

Giả sử nhóm sản phẩm quyết định **mức cải thiện đáng quan tâm tối thiểu khi lập kế hoạch** là từ **10% lên 13%** (tăng 3 điểm phần trăm). Nhóm muốn:

- Kiểm định **hai phía**.
- `\alpha=0,05`.
- **Power mục tiêu 80%** cho hiệu ứng +3 điểm phần trăm, tức `\beta≈0,20`.
- Hai nhóm người được phân độc lập, **số người gần cân bằng**, kết quả nhị phân được đo đầy đủ và không có tương quan cụm.

Với công thức chuẩn gần đúng cho **hai tỷ lệ độc lập**, mỗi nhóm có cỡ mẫu:

\[
n\approx
\frac{
\left[
z_{1-\alpha/2}\sqrt{2\bar p(1-\bar p)}
+
z_{1-\beta}\sqrt{p_C(1-p_C)+p_T(1-p_T)}
\right]^2
}{(p_T-p_C)^2},
\quad
\bar p=\frac{p_C+p_T}{2}.
\]

Thay `p_C=0,10`, `p_T=0,13`, `\alpha=0,05`, power mục tiêu `0,80`, `z_{0,975}≈1,96` và `z_{0,80}≈0,84`:

\[
n\ \text{xấp xỉ}\ 1.770\text{–}1.800
\quad\text{người hợp lệ mỗi nhóm}.
\]

Vì đây là **công thức xấp xỉ**, không nên cố coi một số nguyên duy nhất là “cỡ mẫu chuẩn” cho mọi phần mềm. **1.800 người mỗi nhóm** là một lựa chọn làm tròn minh họa hợp lý dưới các giả định đã nêu, tổng khoảng **3.600 người hợp lệ**.

### 13.1. Khác biệt với thử nghiệm 400 người mỗi nhóm

| Giả định mô hình | `n=400` mỗi nhóm | `n=1.800` mỗi nhóm |
| --- | ---: | ---: |
| `p_C` thật khi lập kế hoạch | 10% | 10% |
| `p_T` thật khi lập kế hoạch | 13% | 13% |
| Hiệu ứng cần phát hiện | +3 điểm % | +3 điểm % |
| Kiểm định | Hai phía, α = 5% | Hai phía, α = 5% |
| **Power gần đúng** | **~26%** | **~81%** |
| **β gần đúng** | **~74%** | **~19%** |

Các tỷ lệ power trên là **dự báo của thiết kế khi hiệu ứng thật đúng bằng 3 điểm phần trăm**, không phải bảo đảm kết quả sau khi triển khai. Nếu tỷ lệ nền, kết quả thật hoặc cấu trúc dữ liệu khác giả định, power thực tế sẽ khác.

### 13.2. Nếu mất 10% kết quả theo dõi thì sao?

Nếu kế hoạch cần **1.800 người có dữ liệu phân tích hợp lệ ở mỗi nhóm** và dự kiến **10% bị mất kết quả**, số người cần tuyển/phân nhóm về mặt số học có thể là:

\[
n_{\mathrm{assigned}}
\approx\frac{1.800}{1-0,10}=2.000
\quad\text{mỗi nhóm}.
\]

Nhưng **tăng số người được gán không tự chữa được thiên lệch do mất kết quả**. Nếu người không gửi liên hệ hoặc người gặp lỗi giao diện thường bị mất log hơn, phân tích chỉ những người có kết quả có thể sai dù cỡ mẫu rất lớn. Trong thử nghiệm thực, nên có kế hoạch **intention-to-treat (ITT)**, đo lường outcome đáng tin, quy tắc xử lý missing được duyệt và kiểm tra attrition trước khi công bố.

### 13.3. MDE là mức cần phát hiện, không phải hiệu ứng được bảo đảm

**Minimum Detectable Effect (MDE)** thường là mức hiệu ứng mà một thiết kế được lên kế hoạch để phát hiện với **power đã chọn** (trên giả định nền và mô hình). Nó **không** có nghĩa:

- Hiệu ứng thật chắc chắn ít nhất bằng MDE.
- Mọi hiệu ứng nhỏ hơn MDE đều “không tồn tại”.
- Nếu p-value không có ý nghĩa, hiệu ứng thật nằm giữa `-MDE` và `+MDE`.

MDE phục vụ **thiết kế**, còn khoảng tin cậy và ước lượng dùng để mô tả **dữ liệu thu được**.

## 14. Xem trực quan vùng báo động giả và vùng bỏ sót

Hình dung có hai phân phối giả định của thống kê chênh lệch tỷ lệ:

- **Khi `H_0` đúng:** chênh lệch dao động quanh **0** do sai số ngẫu nhiên. Hai phần đuôi nằm ngoài ngưỡng bác bỏ tạo ra **sai lầm loại I**; tổng xác suất của chúng được điều khiển ở mức `\alpha`.
- **Khi hiệu ứng thật là `+0,03`:** phân phối dao động quanh **+0,03**. Phần xác suất rơi **bên trong vùng không bác bỏ** là **sai lầm loại II `\beta`**; phần nằm ngoài vùng ấy là **power**.

~~~mermaid
flowchart TD
  A["Chốt H0, H1, alpha, n và quy tắc kiểm định"] --> B{"Trạng thái thực của tổng thể"}
  B -->|H0 đúng| C{"Kết quả có vượt ngưỡng bác bỏ?"}
  C -->|Có| D["Type I: xác suất alpha"]
  C -->|Không| E["Không bác bỏ đúng: xác suất 1-alpha"]
  B -->|Hiệu ứng Delta thật| F{"Kết quả có vượt ngưỡng bác bỏ?"}
  F -->|Có| G["Phát hiện: power = 1-beta"]
  F -->|Không| H["Type II: xác suất beta"]
~~~

**Đừng đọc sơ đồ như thể nhà phân tích biết nhánh “trạng thái thực” sau khi thấy p-value**. Các nhánh là mô tả về **xác suất dưới những tình huống giả định khác nhau**.

## 15. Python: kiểm định, khoảng tin cậy và power gần đúng

Đoạn Python dưới đây **tự chứa**, không truy cập file, web hoặc hệ thống doanh nghiệp. Nó dùng **NumPy** và **SciPy** để tính phép kiểm định z **hai phía**, khoảng tin cậy Wald minh họa và power xấp xỉ theo phân phối chuẩn. Chỉ dùng khi giả định dữ liệu **hai nhóm người độc lập** và số lượng đủ lớn để xấp xỉ phù hợp.

~~~python
import numpy as np
from scipy.stats import norm

# 1. Dữ liệu mô tả của đúng một lần thử nghiệm GIẢ ĐỊNH.
n_control = 400
n_treatment = 400
x_control = 40
x_treatment = 52
alpha = 0.05

assert 0 <= x_control <= n_control
assert 0 <= x_treatment <= n_treatment

p_control = x_control / n_control
p_treatment = x_treatment / n_treatment
observed_diff = p_treatment - p_control

# 2. Kiểm định H0: p_treatment = p_control.
# Sai số chuẩn khi kiểm định dùng tỷ lệ GỘP dưới H0.
p_pooled = (x_control + x_treatment) / (
    n_control + n_treatment
)
se_null = np.sqrt(
    p_pooled * (1 - p_pooled) *
    (1 / n_control + 1 / n_treatment)
)
if se_null == 0:
    raise ValueError("Không dùng công thức z khi SE bằng 0")
z_stat = observed_diff / se_null
p_value_two_sided = 2 * norm.sf(abs(z_stat))
reject_h0 = bool(p_value_two_sided <= alpha)

# 3. Khoảng tin cậy Wald gần đúng: SE KHÔNG gộp.
se_diff = np.sqrt(
    p_control * (1 - p_control) / n_control
    + p_treatment * (1 - p_treatment) / n_treatment
)
z_critical = norm.ppf(1 - alpha / 2)
ci_low = observed_diff - z_critical * se_diff
ci_high = observed_diff + z_critical * se_diff

assert np.isclose(p_control, 0.10)
assert np.isclose(p_treatment, 0.13)
assert np.isclose(observed_diff, 0.03)
assert 0.18 < p_value_two_sided < 0.19
assert ci_low < 0 < ci_high
assert not reject_h0

print("Observed difference (percentage points):",
      100 * observed_diff)
print("z statistic:", z_stat)
print("Two-sided p-value:", p_value_two_sided)
print("Reject H0 at alpha=0.05:", reject_h0)
print("Approx 95% CI (percentage points):",
      (100 * ci_low, 100 * ci_high))

# 4. Power gần đúng cho một hiệu ứng THẬT được giả định.
# Đây là mô hình lập kế hoạch, KHÔNG suy từ p-value đã quan sát.
def approximate_power_two_proportions(
    p_c, p_t, n_per_arm, alpha=0.05
):
    if not (0 < p_c < 1 and 0 < p_t < 1):
        raise ValueError("Cần tỷ lệ giả định trong (0,1)")
    if n_per_arm < 2 or not (0 < alpha < 1):
        raise ValueError("n và alpha không hợp lệ")
    delta = p_t - p_c
    pbar = (p_c + p_t) / 2
    se0 = np.sqrt(2 * pbar * (1 - pbar) / n_per_arm)
    se1 = np.sqrt(
        (p_c * (1 - p_c) + p_t * (1 - p_t)) / n_per_arm
    )
    critical = norm.ppf(1 - alpha / 2) * se0
    return float(
        norm.cdf((-critical - delta) / se1)
        + norm.sf((critical - delta) / se1)
    )

power_400 = approximate_power_two_proportions(
    0.10, 0.13, 400, alpha
)
power_1800 = approximate_power_two_proportions(
    0.10, 0.13, 1800, alpha
)
beta_400 = 1 - power_400
beta_1800 = 1 - power_1800

# Dải kiểm tra rộng vì đây là phép tính XẤP XỈ.
assert 0.24 < power_400 < 0.29
assert 0.78 < power_1800 < 0.84

print("Approx power for 400 per arm:", power_400)
print("Approx beta for 400 per arm:", beta_400)
print("Approx power for 1800 per arm:", power_1800)
print("Approx beta for 1800 per arm:", beta_1800)

# 5. Cỡ mẫu gần đúng từ power mục tiêu 80%.
p0, p1 = 0.10, 0.13
target_power = 0.80
pbar = (p0 + p1) / 2
z_alpha = norm.ppf(1 - alpha / 2)
z_power = norm.ppf(target_power)

n_formula = (
    z_alpha * np.sqrt(2 * pbar * (1 - pbar))
    + z_power * np.sqrt(p0 * (1 - p0) + p1 * (1 - p1))
) ** 2 / (p1 - p0) ** 2
n_rounded = int(np.ceil(n_formula))

assert 1700 < n_rounded < 1850
print("Approx required n per arm:", n_rounded)
~~~

### 15.1. Đọc đầu ra đúng phạm vi

- `p_value_two_sided≈0,184` là **p-value của một mẫu 400+400** theo mô hình kiểm định.
- `ci_low/ci_high` là **khoảng gần đúng cho chênh lệch tỷ lệ thật**, không phải khoảng cho một người.
- `power_400` và `power_1800` là **xác suất phát hiện giả định nếu `p_C=10\%` và `p_T=13\%` đúng**, không phải kết luận rằng hiệu ứng thực tế đã được chứng minh.
- `n_rounded` là **cỡ mẫu kế hoạch xấp xỉ**, chưa cộng thiếu dữ liệu, mất người theo dõi, hiệu ứng cụm hoặc kiểm soát nhiều chỉ số.

Nếu dữ liệu thuộc thử nghiệm ngẫu nhiên hóa theo tòa nhà hoặc nhóm người có tương quan, không thể lấy `n_per_arm` là **số phiên/tin lặp** rồi sử dụng mô hình độc lập này để kết luận độ mạnh kiểm định.

## 16. R: cùng phép kiểm định với hai tỷ lệ

Đoạn R sau dùng **base R**. `prop.test(..., correct=FALSE)` triển khai kiểm định hai tỷ lệ kiểu Pearson/score không hiệu chỉnh liên tục, cho p-value tương đương z-test hai phía trong trường hợp hai nhóm độc lập minh họa. Nếu để mặc định `correct=TRUE` ở một số phiên bản/cách gọi, kết quả có thể khác do **hiệu chỉnh liên tục**, không phải do nhóm nào tính sai dữ liệu.

~~~r
# 1. Một thí nghiệm giả định, một dòng đếm cho mỗi nhóm.
x <- c(control = 40, treatment = 52)
n <- c(control = 400, treatment = 400)
alpha <- 0.05

test <- prop.test(
  x = unname(x),
  n = unname(n),
  alternative = "two.sided",
  correct = FALSE
)
print(test)

p_c <- x["control"] / n["control"]
p_t <- x["treatment"] / n["treatment"]
delta_hat <- as.numeric(p_t - p_c)

# Tự tính khoảng Wald gần đúng cho cùng quy ước minh họa Python.
se_diff <- sqrt(
  as.numeric(p_c * (1 - p_c) / n["control"])
  + as.numeric(p_t * (1 - p_t) / n["treatment"])
)
critical <- qnorm(1 - alpha / 2)
wald_ci <- c(
  low = delta_hat - critical * se_diff,
  high = delta_hat + critical * se_diff
)
print(100 * wald_ci)  # Đơn vị: điểm phần trăm.

stopifnot(
  isTRUE(all.equal(as.numeric(p_c), 0.10)),
  isTRUE(all.equal(as.numeric(p_t), 0.13)),
  test$p.value > 0.18,
  test$p.value < 0.19,
  wald_ci["low"] < 0,
  wald_ci["high"] > 0
)

# 2. Power gần đúng cho hiệu ứng GIẢ ĐỊNH 10% -> 13%.
# Cùng biểu thức chuẩn với phần Python.
approx_power <- function(p_c, p_t, n_per_arm, alpha = 0.05) {
  stopifnot(
    p_c > 0, p_c < 1, p_t > 0, p_t < 1,
    n_per_arm >= 2, alpha > 0, alpha < 1
  )
  delta <- p_t - p_c
  pbar <- (p_c + p_t) / 2
  se0 <- sqrt(2 * pbar * (1 - pbar) / n_per_arm)
  se1 <- sqrt(
    (p_c * (1 - p_c) + p_t * (1 - p_t)) / n_per_arm
  )
  cutoff <- qnorm(1 - alpha / 2) * se0
  pnorm(-cutoff, mean = delta, sd = se1) +
    pnorm(cutoff, mean = delta, sd = se1, lower.tail = FALSE)
}

print(c(
  power_400 = approx_power(0.10, 0.13, 400),
  power_1800 = approx_power(0.10, 0.13, 1800)
))

# 3. Hàm lập kế hoạch có sẵn: có thể dùng để đối chiếu,
# nhưng công thức và giả định có thể khác phần xấp xỉ trên.
print(power.prop.test(
  n = 1800, p1 = 0.10, p2 = 0.13,
  sig.level = 0.05, alternative = "two.sided"
))
~~~

**Chú ý:** khoảng tin cậy `test$conf.int` của `prop.test` có thể dùng quy ước tính khác khoảng **Wald tự tính**. Không được giả định hai khoảng bắt buộc bằng nhau. Nếu làm báo cáo chính thức, hãy thống nhất **kiểm định, phương pháp khoảng tin cậy, phương pháp ước lượng power và giả định**.

## 17. Mô phỏng: sai lầm là chuyện của nhiều lần thử nghiệm

Mô phỏng là một cách trực quan hóa **tần suất các quyết định** dưới các trạng thái giả định khác nhau. Ta tạo ngẫu nhiên số người chuyển đổi bằng phân phối nhị thức trong mỗi nhóm rồi chạy **cùng một kiểm định đã chốt** nhiều lần.

~~~python
# Chạy tiếp phần Python ở mục 15.
# Mô phỏng phục vụ GIẢI THÍCH, không phải kiểm nghiệm hiệu ứng thật.
rng = np.random.default_rng(20261215)
repetitions = 20000

def simulated_rejection_rate(p_c, p_t, n_per_arm, repeats):
    x_c = rng.binomial(n_per_arm, p_c, size=repeats)
    x_t = rng.binomial(n_per_arm, p_t, size=repeats)
    pooled = (x_c + x_t) / (2 * n_per_arm)
    se0 = np.sqrt(
        pooled * (1 - pooled) * (2 / n_per_arm)
    )
    observed = x_t / n_per_arm - x_c / n_per_arm

    # Nếu SE=0 (toàn bộ đều 0 hoặc 1), quy ước KHÔNG bác bỏ.
    z = np.divide(
        observed, se0,
        out=np.zeros_like(observed, dtype=float),
        where=se0 > 0
    )
    pvals = 2 * norm.sf(np.abs(z))
    return float(np.mean(pvals <= alpha))

# Thế giới A: H0 đúng -> tần suất bác bỏ là lỗi loại I.
false_positive_rate = simulated_rejection_rate(
    0.10, 0.10, 400, repetitions
)

# Thế giới B: hiệu ứng 3 điểm phần trăm thật -> tần suất
# bác bỏ là power; 1 - tần suất đó là beta mô phỏng.
power_low_n = simulated_rejection_rate(
    0.10, 0.13, 400, repetitions
)
power_high_n = simulated_rejection_rate(
    0.10, 0.13, 1800, repetitions
)

print("Approx empirical Type I rate under H0:",
      false_positive_rate)
print("Approx empirical power, n=400/arm:", power_low_n)
print("Approx empirical power, n=1800/arm:", power_high_n)
print("Approx empirical Type II rate, n=400/arm:",
      1 - power_low_n)
~~~

Kết quả mô phỏng **không nhất thiết khớp đúng** `0,05`, `0,26` hay `0,81` vì có nhiễu Monte Carlo và phép kiểm định nhị thức rời rạc có thể không đạt chính xác mức danh nghĩa ở mọi cấu hình. Nếu thay seed, số lần mô phỏng hoặc thư viện, các con số ước lượng sẽ dao động.

**Không sử dụng chính mô phỏng giả định `p_C=0,10, p_T=0,13` để tuyên bố giao diện đã gây ra thay đổi 3 điểm phần trăm.** Mô phỏng chỉ nói điều gì xảy ra **nếu** các tham số đầu vào đúng.

## 18. Những lỗi đo lường có thể làm `\alpha` hoặc power mất ý nghĩa

Một thí nghiệm không trở nên đáng tin chỉ nhờ có mã kiểm định đúng.

### 18.1. Đơn vị ngẫu nhiên khác đơn vị phân tích

Nếu một người được gán giao diện cố định nhưng tạo nhiều phiên, các phiên không phải quan sát độc lập cho kết luận cấp người. Đếm **40 chuyển đổi trên 400 phiên** sẽ không tương đương **40 người chuyển đổi trên 400 người**. Cần chốt grain người, biến kết quả có/không cho **ít nhất một** sự kiện hợp lệ, và xem ảnh hưởng của số phiên khác nhau giữa nhóm.

### 18.2. Cửa sổ theo dõi chưa hoàn tất

Nếu một người mới được gán vào ngày hôm qua và biến kết quả yêu cầu **7 ngày theo dõi**, không thể coi họ là không chuyển đổi trong bảy ngày. Đếm các trường hợp **pending** như 0 có thể kéo tỷ lệ xuống, và nếu hai nhóm có cơ cấu thời điểm vào thử nghiệm khác nhau, có thể tạo chênh lệch giả.

### 18.3. Thiếu log hoặc dữ liệu đến muộn

Sự kiện `contact_submitted` có thể được ghi chậm hoặc mất. Cần lưu `event_time`, `ingestion_time`, `data_as_of`, theo dõi backfill và phân biệt:

- **0 thật**: có đủ quan sát để xác định không chuyển đổi.
- **Unknown**: dữ liệu không đầy đủ.
- **Pending**: cửa sổ chưa kết thúc.

Đổi `NULL` thành 0 không giải quyết được missingness.

### 18.4. Randomization và Sample Ratio Mismatch (SRM)

Nếu kỳ vọng phân bổ 50:50 nhưng thấy 700 người ở Control và chỉ 300 người ở Treatment, đó là tín hiệu cần điều tra **phân nhóm, đo lường, loại trừ người, bot hoặc mất log**. SRM là kiểm tra cân bằng quy mô mẫu so với tỷ lệ thiết kế; một độ lệch nhỏ có thể do ngẫu nhiên. Không tuyên bố “ngẫu nhiên hóa hỏng” chỉ vì số người khác nhau vài đơn vị, nhưng cũng không bỏ qua lệch lớn không giải thích được.

### 18.5. Rò rỉ nhóm và can thiệp lẫn nhau

Nếu một người dùng có thể thấy cả hai giao diện qua nhiều thiết bị, hoặc người bán được can thiệp đồng thời cho cả hai nhóm, giả định so sánh độc lập và cách diễn giải hiệu ứng có thể bị ảnh hưởng. Cần log **assignment**, **exposure**, định nghĩa **intention-to-treat**, và xác định sự lan truyền tác động trước khi dùng kết quả.

## 19. Nhiều kiểm định và việc liên tục nhìn kết quả

### 19.1. Kiểm định 20 chỉ số ở mức 5%

Giả sử một nhóm kiểm tra **20 giả thuyết đều có `H_0` đúng**, mỗi giả thuyết có xác suất dương giả bằng `0,05` và **các kiểm định độc lập**. Xác suất có **ít nhất một** kết quả dương giả là:

\[
1-(1-0,05)^{20}
=1-0,95^{20}
\approx64,2\%.
\]

Đây là ví dụ về **family-wise error rate (FWER)**. Nếu các kiểm định **phụ thuộc nhau**, công thức độc lập này không còn áp dụng nguyên dạng; vấn đề sai lầm do lựa chọn nhiều phép thử vẫn cần được xử lý.

Một cách kiểm soát FWER thận trọng là **Bonferroni**, dùng ngưỡng khoảng `0,05/20=0,0025` cho từng phép thử trong gia đình 20 kiểm định. Điều đó thường **giảm power cho từng hiệu ứng** nếu không tăng cỡ mẫu. Các phương pháp khác như Holm hoặc kiểm soát false discovery rate có mục tiêu và điều kiện khác nhau; lựa chọn phải phù hợp quyết định được hỗ trợ.

### 19.2. Nhìn kết quả mỗi ngày rồi dừng khi `p<0,05`

Nếu thiết kế một kiểm định fixed-horizon cho `n=1.800` người/nhóm nhưng mỗi ngày đều tính p-value và **dừng ngay khi kết quả vừa có ý nghĩa**, xác suất bác bỏ nhầm `H_0` có thể **cao hơn 5%**. Các lần nhìn kết quả liên tiếp có tương quan, nên không lấy công thức độc lập ở mục 19.1 để tính chính xác rủi ro của việc nhìn hằng ngày.

Nếu cần quyền dừng sớm, hãy dùng **thiết kế tuần tự** được lập kế hoạch trước, chẳng hạn kiểm định group-sequential với alpha spending, hoặc phương pháp anytime-valid phù hợp. Phải ghi **lịch nhìn, điều kiện dừng, mục tiêu và kiểm soát sai lầm**; không “nhìn thử” vô hạn rồi báo p-value fixed-horizon như thể chỉ kiểm định một lần.

### 19.3. Chọn chỉ số sau khi thấy dữ liệu

Nhóm có thể xem conversion theo nhiều cửa sổ (1 ngày, 3 ngày, 7 ngày), nhiều kênh, nhiều phân khúc, chỉ giữ phép thử cho kết quả đẹp và không công bố các phép còn lại. Đây là một dạng **chọn lọc kết quả** làm tăng nguy cơ dương giả.

Giải pháp thực dụng là chốt trước:

- **Một primary metric** và định nghĩa cửa sổ.
- **Một primary hypothesis** và hướng kiểm định.
- **`\alpha`**, kế hoạch cỡ mẫu và đơn vị phân nhóm.
- Danh sách secondary metrics, guardrails và quy tắc hiệu chỉnh nhiều phép thử nếu cần.
- Quy tắc phân tích khi thiếu dữ liệu, nhóm ngoại lệ và lịch kiểm tra.

Đăng ký trước phân tích (*pre-registration*) không làm biến mất mọi sai lệch, nhưng giảm khả năng điều chỉnh quyết định dựa trên kết quả đã thấy.

## 20. Type I/II và quyết định kinh doanh: chi phí sai lầm không giống nhau

Một ngưỡng `\alpha=0,05` chỉ là lựa chọn thống kê; **chi phí của hai loại sai lầm** có thể rất khác trong từng quyết định.

| Tình huống | Nếu mắc Type I | Nếu mắc Type II | Điều cần cân nhắc |
| --- | --- | --- | --- |
| Giao diện gửi liên hệ mới | Triển khai thay đổi không thực sự có lợi; tốn công sức và rủi ro trải nghiệm | Bỏ lỡ cải thiện thật | Chi phí triển khai, MDE, guardrails và power |
| Phát hiện lỗi hệ thống ảnh hưởng thanh toán | Báo động giả, có thể tạm ngừng giao dịch không cần thiết | Bỏ sót lỗi thật gây tổn thất và mất uy tín | Mức chịu rủi ro, nhiều lớp giám sát, ngưỡng xử lý nghiêm |
| Chọn chiến dịch tiếp thị | Chi ngân sách vào kênh không tốt hơn | Bỏ lỡ kênh có lợi | Chi phí thử nghiệm, lợi nhuận biên, khả năng kiểm tra tiếp |

**Không nên thay đổi `\alpha` tùy hứng sau khi biết kết quả**. Nếu chi phí bỏ sót lớn, có thể lập kế hoạch **cỡ mẫu lớn hơn, theo dõi thêm chỉ số, ngưỡng quyết định rõ ràng hoặc quy trình phản ứng nhiều giai đoạn**, chứ không chỉ tăng `\alpha` và coi kết luận chắc chắn hơn.

### 20.1. Ý nghĩa thống kê khác ý nghĩa kinh doanh

Giả sử thử nghiệm rất lớn ước lượng chênh lệch **+0,2 điểm phần trăm** với `p<0,001`. Nếu lợi ích nhỏ hơn chi phí vận hành và rủi ro, kết quả thống kê có ý nghĩa **vẫn chưa đủ để triển khai**.

Ngược lại, một thử nghiệm nhỏ ước lượng **+3 điểm phần trăm** nhưng `p=0,184` **chưa chứng minh có hiệu ứng**, cũng **không chứng minh không có**. Cần xem **khoảng tin cậy, kế hoạch cỡ mẫu, guardrails và mục tiêu quyết định**.

### 20.2. Không bác bỏ ≠ tương đương

Nếu câu hỏi sản phẩm là “Giao diện mới **không kém hơn** giao diện cũ quá 1 điểm phần trăm”, hãy định nghĩa **biên non-inferiority −1 điểm phần trăm** và chọn thiết kế, kiểm định, khoảng tin cậy phù hợp từ trước. Nếu mục tiêu là “hai giao diện tương đương trong khoảng ±1 điểm phần trăm”, đó là **equivalence testing**; phải cung cấp bằng chứng đủ mạnh rằng hiệu ứng nằm trong biên tương đương, không dùng riêng kết quả **p>0,05** của kiểm định `H_0:\Delta=0`.

## 21. Mẫu báo cáo cho người ra quyết định

Một bản tóm tắt kiểm định nên kết hợp **ước lượng, bất định, quyết định, điều kiện thiết kế và giới hạn** thay vì chỉ in “Significant: TRUE/FALSE”.

| Trường báo cáo | Ví dụ từ thử nghiệm giả định |
| --- | --- |
| **Metric** | Người có ≥1 yêu cầu liên hệ hợp lệ trong 7 ngày |
| **Grain** | Một người được phân nhóm ngẫu nhiên |
| **Nhóm** | Control 400 người; Treatment 400 người |
| **Tỷ lệ** | 10,00% và 13,00% |
| **Chênh lệch quan sát** | **+3,00 điểm phần trăm** |
| **Kiểm định chính** | z-test hai tỷ lệ độc lập, **hai phía**, α = 0,05 |
| **p-value** | **≈0,184** |
| **Khoảng 95% minh họa** | Wald gần đúng **−1,42 đến +7,42 điểm phần trăm** |
| **Quyết định** | **Không bác bỏ `H_0`** ở mức 5% |
| **Power theo giả định lập kế hoạch n=400** | **~26%** cho hiệu ứng từ 10% lên 13%; không phải power suy ra từ p-value |
| **Giới hạn** | Mẫu nhỏ so với hiệu ứng cần phát hiện; chỉ đúng dưới giả định độc lập, đo lường và ngẫu nhiên hóa hợp lệ |

**Mẫu diễn giải có thể dùng trong báo cáo:**

> “Trong thử nghiệm giả định gồm **800 người** được chia đều hai nhóm, tỷ lệ gửi liên hệ hợp lệ trong 7 ngày là **10,0% ở Control** và **13,0% ở Treatment**, chênh lệch **+3,0 điểm phần trăm**. Kiểm định hai phía ở mức 5% cho **p≈0,184**, nên **chưa đủ bằng chứng để bác bỏ giả thuyết không có chênh lệch**. Khoảng tin cậy Wald minh họa 95% trải từ **−1,42 đến +7,42 điểm phần trăm**; thiết kế 400 người/nhóm chỉ có **power khoảng 26%** để phát hiện hiệu ứng thật +3 điểm phần trăm theo giả định. Kết quả **không chứng minh giao diện vô hiệu**, và việc quyết định triển khai phải xét mục tiêu lợi ích, guardrails và thiết kế đo tiếp.”

**Đừng đưa ra khuyến nghị “triển khai ngay” hay “không bao giờ triển khai”** chỉ từ ví dụ này. Các con số được tạo để học cách đọc Type I, Type II và power, không phải bằng chứng từ thử nghiệm thực tế.

## 22. Các lỗi phổ biến khi diễn giải kiểm định

| Cách nói/làm sai | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “`p=0,03` nghĩa là `H_0` đúng 3%” | P-value điều kiện trên `H_0`, không phải xác suất `H_0` | Nói dữ liệu hiếm đến mức nào **nếu `H_0` đúng** |
| “`p>0,05` chứng minh hai nhóm giống nhau” | Không bác bỏ có thể do thiếu power | Báo hiệu ứng, CI, power theo giả định và phạm vi suy luận |
| “`\alpha=5\%` nghĩa là 5% mọi kết quả có ý nghĩa đều sai” | Đó là xác suất loại I **điều kiện `H_0` đúng** | Không diễn giải thành false discovery probability |
| “Power 80% nghĩa là hiệu ứng có thật với xác suất 80%” | Power điều kiện **hiệu ứng thật đã giả định** | Nêu rõ `p_C,p_T,n,\alpha` và loại kiểm định |
| “Không significant thì Type II chắc chắn đã xảy ra” | Không biết trạng thái thật | Nói chỉ **có nguy cơ bỏ sót**, không gán nhãn sai lầm sau một mẫu |
| “Báo cáo +30% vì từ 10% lên 13%” nhưng không ghi thang | Dễ nhầm tương đối với tuyệt đối | Ghi **+3 điểm %**, **+30% tương đối**, đơn vị rõ |
| Dùng `400 phiên` thay `400 người` | Grain không khớp randomization | Tổng hợp theo người và định nghĩa cửa sổ |
| Dùng power tính sau với effect quan sát làm bằng chứng kết quả | Vòng lặp diễn giải, không cung cấp độc lập thông tin mới | Báo power theo **hiệu ứng lập kế hoạch** và CI |
| Chuyển hai phía sang một phía sau khi thấy số dương | Tăng nguy cơ chọn lọc kết quả | Chốt hướng kiểm định trước |
| Kiểm định nhiều KPI cùng α mà không điều chỉnh | Tăng rủi ro ít nhất một dương giả | Chốt primary; dùng kiểm soát multiplicity thích hợp |
| Xem mỗi ngày rồi dừng khi p nhỏ | Vi phạm quy tắc fixed-horizon | Dùng kế hoạch tuần tự được hiệu chỉnh |
| Coi missing conversion thành 0 | Gây sai khác giả, phá giả định | Tách missing/pending/0 thật, kiểm tra dữ liệu |
| So A và B có phân bổ bất thường mà bỏ SRM | Có thể có lỗi assignment/logging | Điều tra trước khi diễn giải |
| Dùng Type I/II để chọn kênh ngay | Kiểm định không thay chi phí/lợi ích | Đặt hiệu ứng kinh doanh tối thiểu và guardrails |
| Dùng CI Wald trong mọi trường hợp | Xấp xỉ có thể sai với nhóm nhỏ, tỉ lệ sát 0/1 | Chọn khoảng và kiểm định phù hợp với dữ liệu |

## 23. Bài tập vận dụng

Các bài tập dựa trên **ví dụ giả định 400 người mỗi nhóm ở mục 8**, trừ khi đề nói rõ một **tình huống khác**. Không cộng số người của những ví dụ độc lập hoặc coi các con số power kế hoạch là kết quả đã quan sát.

### Bài 1 — Đặt `H_0`, `H_1` và quyết định

Hãy viết `H_0` và `H_1` cho kiểm định **hai phía** tỷ lệ người gửi liên hệ trong 7 ngày. Nếu p-value tính được bằng 0,184 và `\alpha=0,05`, cần ghi quyết định thế nào? Có thể kết luận giao diện mới “không có tác dụng” không?

### Bài 2 — Xác định loại sai lầm

Ở **tình huống A**, hai giao diện thật sự có cùng tỷ lệ chuyển đổi nhưng kiểm định bác bỏ `H_0`. Ở **tình huống B**, giao diện mới thật sự tăng 3 điểm phần trăm nhưng kiểm định không bác bỏ `H_0`. Tình huống nào là Type I, tình huống nào là Type II? Viết xác suất điều kiện tương ứng.

### Bài 3 — Kỳ vọng số lần báo động giả

Giả sử có **1.000 kiểm định hợp lệ độc lập**, mọi `H_0` đều đúng, mức Type I đúng bằng `0,05`. Số kết quả bác bỏ nhầm **kỳ vọng** là bao nhiêu? Có phải chắc chắn đúng con số ấy không?

### Bài 4 — Tính z và p-value gần đúng

Với Control `40/400` và Treatment `52/400`, hãy tính `\widehat p_{\mathrm{pool}}`, `SE_0` và `z`. Từ kiểm định z hai phía, kết quả có bác bỏ `H_0` ở `\alpha=0,05` không? Vì sao kiểm định dùng `SE_0` gộp?

### Bài 5 — Đọc khoảng tin cậy

Một khoảng Wald gần đúng 95% cho chênh lệch T−C là **−1,42 đến +7,42 điểm phần trăm**. Nó có chứng minh hiệu ứng bằng 0 không? Có cho phép khẳng định chắc chắn hiệu ứng dương không? Nếu doanh nghiệp muốn loại trừ mức giảm lớn hơn 1 điểm phần trăm, khoảng hiện tại đã đủ chưa?

### Bài 6 — Tính `\beta` từ power

Thiết kế X có power **80%** để phát hiện hiệu ứng thật +3 điểm phần trăm. Với chính hiệu ứng giả định ấy, `\beta` bằng bao nhiêu? Nếu làm 1.000 lần lặp ở thế giới hiệu ứng đó thật, kỳ vọng bao nhiêu lần bác bỏ và bao nhiêu lần không bác bỏ?

### Bài 7 — Trade-off của `\alpha`

Giữ nguyên dữ liệu dự kiến, cỡ mẫu và kiểm định, nếu giảm `\alpha` từ 0,05 xuống 0,01 thì Type I và power thường thay đổi theo hướng nào? Để giữ power 80% khi giảm `\alpha`, hãy nêu một hướng điều chỉnh thiết kế có cơ sở.

### Bài 8 — Lập kế hoạch cỡ mẫu

Với giả định `p_C=10\%`, `p_T=13\%`, kiểm định hai phía `\alpha=5\%` và power mục tiêu 80%, bài gợi ý khoảng bao nhiêu **người hợp lệ mỗi nhóm**? Nếu dự kiến thiếu dữ liệu kết quả ở 10% người, khoảng bao nhiêu người cần phân nhóm mỗi nhóm về mặt số học để còn 1.800 người hợp lệ? Tăng người phân nhóm có tự chữa được thiên lệch do thiếu log không?

### Bài 9 — Nhiều chỉ số

Giả sử 20 kiểm định độc lập đều có `H_0` đúng và mỗi kiểm định có xác suất Type I 5%. Xác suất có ít nhất một kết quả dương giả xấp xỉ bao nhiêu? Ngưỡng Bonferroni để giữ FWER không quá 5% cho 20 phép thử là bao nhiêu? Việc điều chỉnh ảnh hưởng thế nào đến power nếu không tăng n?

### Bài 10 — Câu hỏi “không khác biệt”

Một người quản lý nói: “p-value lớn hơn 0,05 rồi, vậy chúng ta đã chứng minh hai giao diện **tương đương**.” Hãy giải thích ngắn vì sao không đúng, và cần một loại giả thuyết/biên ra sao nếu mục tiêu thật sự là chứng minh không thua kém quá **1 điểm phần trăm**.

### Bài 11 — Nhận diện grain và thiếu dữ liệu

Trong một thử nghiệm được ngẫu nhiên hóa theo `user_id`, người A có 10 phiên, người B có 1 phiên. Bạn có thể coi 11 phiên là 11 người độc lập khi kiểm định Type I/II không? Nếu một số người mới chỉ theo dõi được 2/7 ngày, cờ `converted_user=0` của họ đã đủ điều kiện chưa?

### Bài 12 — Viết kết luận thử nghiệm

Hãy viết đoạn 3–5 câu cho người ra quyết định bao gồm: hai tỷ lệ, chênh lệch **điểm phần trăm**, p-value, quyết định theo `\alpha=0,05`, khoảng tin cậy và một lưu ý về **power**. Không suy luận xác suất `H_0` đúng từ p-value.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** `H_0:p_T-p_C=0`; `H_1:p_T-p_C\ne0`. Vì `0,184>0,05`, **không bác bỏ `H_0`**. Không đủ bằng chứng cho khác biệt theo tiêu chuẩn đã chọn; **không chứng minh** giao diện vô hiệu hoặc hiệu ứng thật bằng 0.

**Bài 2:** A là **Type I**: bác bỏ khi `H_0` đúng, xác suất `\alpha=\Pr(\text{reject }H_0\mid H_0\text{ đúng})`. B là **Type II**: không bác bỏ khi một hiệu ứng `\Delta=+0,03` thật, xác suất `\beta(0,03)=\Pr(\text{not reject }H_0\mid\Delta=0,03)`.

**Bài 3:** Kỳ vọng `1.000\times0,05=50` kết quả dương giả. **Không** bảo đảm chính xác 50 lần trong mọi nhóm 1.000 phép thử; số thực tế dao động.

**Bài 4:** `\widehat p_{\mathrm{pool}}=92/800=0,115`. `SE_0=\sqrt{0,115\times0,885\times(1/400+1/400)}≈0,02256`. `z=(0,13-0,10)/0,02256≈1,33`, p-value hai phía `≈0,184` nên **không bác bỏ**. Dùng pooled SE vì kiểm định giả định **hai tỷ lệ bằng nhau dưới `H_0`**.

**Bài 5:** Khoảng chứa `0`, tương thích với quyết định không bác bỏ `H_0` nhưng **không chứng minh hiệu ứng bằng 0**. Vì khoảng còn chứa giá trị âm, không khẳng định chắc chắn hiệu ứng dương. Khoảng có cận dưới **−1,42 điểm phần trăm**, nên **chưa loại trừ được** mức giảm lớn hơn 1 điểm phần trăm theo cách đọc minh họa; nếu cần quyết định non-inferiority phải lập thiết kế/kiểm định và biên phù hợp.

**Bài 6:** `\beta=1-\text{power}=1-0,80=0,20`. Trên 1.000 lần lặp độc lập với hiệu ứng giả định thật, kỳ vọng **800 lần phát hiện** và **200 lần bỏ sót**; không phải số đếm chắc chắn.

**Bài 7:** Hạ `\alpha` thường **giảm rủi ro Type I** nhưng **giảm power** và tăng `\beta` khi giữ các yếu tố khác. Có thể **tăng cỡ mẫu hợp lệ**, giảm sai số đo hoặc thiết kế tốt hơn để lấy lại power; không thay ngưỡng sau khi đã xem dữ liệu.

**Bài 8:** Cỡ mẫu gần đúng khoảng **1.770–1.800 người hợp lệ/nhóm**; ví dụ làm tròn **1.800/nhóm**. Nếu kỳ vọng chỉ **90%** còn dữ liệu hợp lệ, cần khoảng `1800/0,9=2.000` người được phân/nhóm về mặt số học. **Không** sửa được thiên lệch nếu xác suất thiếu phụ thuộc outcome/nhóm.

**Bài 9:** Khi các kiểm định độc lập, xác suất có ít nhất một dương giả là `1-0,95^{20}≈64,2\%`. Bonferroni `0,05/20=0,0025`. Với mỗi phép thử giữ n, ngưỡng khắt khe hơn thường **giảm power**, nên có thể cần thiết kế lại cỡ mẫu hoặc nhóm câu hỏi chính.

**Bài 10:** Không bác bỏ khác biệt không phải chứng cứ đủ để nói hai giao diện tương đương. Nếu mục tiêu “không kém quá 1 điểm phần trăm”, cần chọn **biên non-inferiority −1 điểm phần trăm**, giả thuyết một phía và phân tích khoảng tin cậy theo thiết kế được xác định trước.

**Bài 11:** Không. Phân ngẫu nhiên theo người thì phải xác định **mỗi người một outcome** (hoặc dùng phương pháp xử lý tương quan/phân nhóm phù hợp) chứ không coi các phiên là người độc lập. Người mới theo dõi 2/7 ngày là **pending/censored** theo quy tắc, không mặc nhiên là chuyển đổi 0 trong cả bảy ngày.

**Bài 12:** Ví dụ: “Trong thử nghiệm giả định, tỷ lệ gửi liên hệ hợp lệ là **10,0% (Control)** và **13,0% (Treatment)**, chênh lệch quan sát **+3,0 điểm phần trăm**. Kiểm định hai phía ở mức 5% cho **p≈0,184**, nên **chưa bác bỏ `H_0`**. Khoảng Wald minh họa 95% cho chênh lệch là **−1,42 đến +7,42 điểm phần trăm**. Thiết kế 400 người/nhóm có **power khoảng 26%** để phát hiện hiệu ứng thật +3 điểm phần trăm theo giả định, nên kết quả không bác bỏ **không chứng minh hiệu ứng bằng 0**.”

</details>

## 24. Checklist trước khi nghiệm thu một kiểm định

- [ ] Câu hỏi kinh doanh, **estimand**, grain, population, cửa sổ outcome và tính đầy đủ dữ liệu đã chốt.
- [ ] `H_0`, `H_1`, hướng một/hai phía và `\alpha` được quyết định **trước khi xem kết quả**.
- [ ] Đơn vị **random assignment** khớp đơn vị phân tích hoặc sai số chuẩn đã phản ánh thiết kế.
- [ ] Chỉ số chuyển đổi là **một cờ/người** theo cửa sổ; không đếm phiên/sự kiện làm người.
- [ ] Đã kiểm tra assignment/exposure, SRM, người trùng ID, bot/test và sự can thiệp chéo.
- [ ] Đã phân biệt **0 thật, pending và thiếu log**; cửa sổ 7 ngày đã hoàn tất.
- [ ] Đã dự kiến **baseline**, MDE có ý nghĩa kinh doanh, power mục tiêu và cỡ mẫu phù hợp.
- [ ] Đã ghi giả định của phép tính power: hiệu ứng, `\alpha`, n, phân bổ nhóm, thiết kế, tỷ lệ thiếu.
- [ ] Không diễn giải `p>0,05` thành `H_0` đúng hay bằng chứng tương đương.
- [ ] Không diễn giải p-value thành xác suất giả thuyết đúng sau dữ liệu.
- [ ] Đã báo **hiệu ứng, đơn vị điểm %, CI, p-value**, không chỉ nhãn significant.
- [ ] Nếu kiểm định nhiều lần/chỉ số/phân khúc, đã ghi **gia đình giả thuyết và cách kiểm soát sai lầm**.
- [ ] Nếu cần dừng sớm, đã dùng **thiết kế tuần tự và quy tắc dừng** phù hợp.
- [ ] Phương pháp kiểm định và khoảng tin cậy phù hợp với tỷ lệ, cỡ mẫu, tính độc lập, cụm và trọng số.
- [ ] Đã xem guardrails, chi phí quyết định, mức lợi ích tối thiểu và phạm vi suy rộng.
- [ ] Đã lưu **phiên bản mã, thời điểm snapshot, seed/phân nhóm, mẫu số và quy tắc loại trừ** để tái lập.
- [ ] Kết luận phân biệt **dữ liệu quan sát**, **giả định lập kế hoạch**, **bất định** và **khuyến nghị**.

## 25. Ghi nhớ

**Sai lầm loại I** là **bác bỏ `H_0` khi `H_0` đúng**; ngưỡng `\alpha` kiểm soát rủi ro này theo **thiết kế và quy tắc kiểm định**. **Sai lầm loại II** là **không bác bỏ `H_0` khi một hiệu ứng cụ thể thực sự tồn tại**; xác suất của nó là `\beta`. **Statistical power = `1-\beta`** là xác suất phát hiện hiệu ứng đó nếu nó thật, không phải xác suất hiệu ứng có thật sau khi xem dữ liệu.

Với ví dụ giả định, **40/400 = 10%** ở Control và **52/400 = 13%** ở Treatment tạo chênh lệch **+3 điểm phần trăm**, nhưng kiểm định hai phía cho **`p≈0,184`** nên **không bác bỏ `H_0`**. Với 400 người mỗi nhóm, một kiểm định ở mức 5% chỉ có **power gần 26%** để phát hiện đúng mức hiệu ứng thật +3 điểm phần trăm theo giả định; tăng lên khoảng **1.800 người hợp lệ mỗi nhóm** sẽ đưa power gần **80%** trong cùng mô hình lập kế hoạch. Vì vậy, một kết quả “chưa đủ bằng chứng” phải được đọc cùng **cỡ mẫu, khoảng tin cậy, giả định, thước đo kinh doanh và rủi ro hai loại sai lầm**.

Trong **DATA_ANALYTICS**, kiểm định có giá trị khi câu hỏi kinh doanh được chuyển thành **một thiết kế có thể tái lập**, có kiểm soát lỗi đo lường, có mục tiêu power hợp lý và có báo cáo trung thực về điều đã biết lẫn điều **chưa thể kết luận**.
