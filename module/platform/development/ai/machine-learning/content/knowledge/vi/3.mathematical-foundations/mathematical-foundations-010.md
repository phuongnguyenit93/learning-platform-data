# Ước lượng, lấy mẫu, khoảng tin cậy và kiểm định giả thuyết

## Vì sao học máy cần thống kê suy luận?

Trong **AI_MACHINE_LEARNING**, một mô hình được xây dựng từ dữ liệu hữu hạn nhưng thường được kỳ vọng hoạt động trên những quan sát chưa từng thấy. Bên cạnh việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, xây dựng đặc trưng và so sánh mô hình học máy cổ điển, chúng ta cần trả lời một câu hỏi nền tảng: **con số đo được trên mẫu đáng tin đến đâu khi dùng để kết luận về một tập lớn hơn?**

Ví dụ, một mô hình phân loại đạt độ chính xác 90% trên 100 khách hàng được chọn để kiểm tra. Con số 90% là **ước lượng từ mẫu**, chưa tự động bảo đảm mô hình đạt 90% trên mọi khách hàng tương lai. Mẫu có thể không đại diện cho môi trường triển khai, các quan sát có thể phụ thuộc lẫn nhau và ngay cả một mẫu được chọn tốt cũng có sai số ngẫu nhiên.

Bài học này tập trung vào bốn công cụ liên quan chặt chẽ:

1. **Lấy mẫu:** chọn quan sát nào và theo cơ chế nào để suy ra đặc điểm của quần thể?
2. **Ước lượng:** dùng dữ liệu mẫu để ước lượng một đại lượng chưa biết.
3. **Khoảng tin cậy:** diễn đạt mức bất định của ước lượng khi lặp lại quy trình lấy mẫu.
4. **Kiểm định giả thuyết:** đánh giá mức độ tương thích của dữ liệu với một giả thuyết thống kê, ví dụ hai phương án có cùng tỷ lệ chuyển đổi.

Sau bài học, bạn có thể chọn đúng đơn vị lấy mẫu, tính một số ước lượng và sai số chuẩn cơ bản, giải thích khoảng tin cậy và giá trị `p`, thực hiện kiểm định hai tỷ lệ, đồng thời tránh những sai lầm phổ biến khi đánh giá và so sánh mô hình.

## 1. Quần thể, mẫu và đại lượng cần ước lượng

### 1.1. Phân biệt đúng thuật ngữ

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Quần thể** (*population*) | Toàn bộ đơn vị mà kết luận hướng tới, theo phạm vi được định nghĩa rõ | Tất cả khách hàng đủ điều kiện nhận ưu đãi trong một tháng |
| **Khung lấy mẫu** (*sampling frame*) | Danh sách hoặc quy trình có thể tiếp cận các đơn vị để chọn mẫu | Danh sách khách hàng đủ điều kiện trong hệ thống tại ngày chốt |
| **Mẫu** (*sample*) | Tập đơn vị thực sự được quan sát | 500 khách hàng được chọn |
| **Tham số** (*parameter*) | Đại lượng mô tả quần thể, thường chưa biết; ký hiệu `\mu`, `p`, `\sigma^2`... | Tỷ lệ chuyển đổi thực sự của toàn bộ khách hàng đủ điều kiện |
| **Thống kê mẫu** (*statistic*) | Đại lượng tính từ mẫu; dùng làm ước lượng của tham số | 100/500 = 20% khách trong mẫu chuyển đổi |
| **Ước lượng điểm** (*point estimate*) | Một con số ước lượng tham số | `\hat p = 0{,}20` |
| **Sai số chuẩn** (*standard error, SE*) | Độ phân tán của **ước lượng** qua những lần lấy mẫu giả định lặp lại | Mức dao động của tỷ lệ chuyển đổi ước lượng khi lấy các mẫu mới |

**Quần thể phải tương ứng với câu hỏi nghiệp vụ.** Nếu muốn đánh giá mô hình cho khách hàng mới trong tháng tới, chỉ lấy mẫu từ khách hàng thân thiết trong tháng trước có thể không phản ánh đúng nhóm sẽ phục vụ. Nếu muốn đánh giá khả năng dự đoán hỏng máy, một máy phát 10.000 bản ghi cảm biến không đồng nghĩa có 10.000 máy độc lập.

Một **ước lượng thống kê** như `\hat p` mô tả một tham số chưa biết của quần thể. Nó khác với **dự đoán của mô hình** `\hat y_i = f(x_i)` dành cho từng quan sát, dù mô hình có thể sử dụng các tham số cũng được ước lượng từ dữ liệu.

### 1.2. Chọn mẫu: ngẫu nhiên không đồng nghĩa với đại diện tuyệt đối

| Phương pháp | Cách làm | Khi nào phù hợp và cần lưu ý |
|---|---|---|
| Ngẫu nhiên đơn (*simple random sampling*) | Chọn `n` đơn vị từ quần thể với cơ hội được chọn như nhau | Thuận tiện để suy luận khi có khung mẫu đầy đủ; vẫn có sai số ngẫu nhiên |
| Phân tầng (*stratified sampling*) | Chia quần thể thành nhóm có ý nghĩa, rồi chọn ngẫu nhiên trong từng nhóm | Bảo đảm nhóm hiếm được quan sát; cần dùng **trọng số** khi tỷ lệ lấy mẫu giữa các tầng khác nhau |
| Theo cụm (*cluster sampling*) | Chọn các cụm, chẳng hạn cửa hàng hoặc bệnh viện, rồi quan sát các đơn vị trong cụm | Tiết kiệm chi phí; các đơn vị cùng cụm thường có tương quan nên SE cần điều chỉnh |
| Hệ thống (*systematic sampling*) | Chọn một vị trí bắt đầu ngẫu nhiên rồi lấy mỗi `k` đơn vị trong danh sách | Đơn giản; dễ sai lệch nếu danh sách có chu kỳ trùng với bước lấy |
| Thuận tiện (*convenience sampling*) | Lấy dữ liệu dễ tiếp cận, ví dụ người tự nguyện trả lời | Dễ bị **thiên lệch chọn mẫu**; không nên mặc nhiên suy luận cho toàn quần thể |

Đừng nhầm **lấy mẫu ngẫu nhiên** với **phân bổ ngẫu nhiên**. Lấy mẫu ngẫu nhiên hỗ trợ khả năng suy luận về quần thể đã định nghĩa; phân bổ ngẫu nhiên người tham gia vào nhóm A/B hỗ trợ so sánh nhân quả giữa các phương án, với các giả định thiết kế phù hợp. Một thí nghiệm phân bổ ngẫu nhiên trên nhóm người tình nguyện vẫn có thể khó khái quát hóa sang toàn bộ người dùng.

**Các nguồn sai lệch cần kiểm tra trước khi tính khoảng tin cậy:**

- **Thiên lệch bao phủ:** khung lấy mẫu bỏ sót một nhóm, ví dụ người chỉ dùng ứng dụng di động.
- **Không phản hồi hoặc dữ liệu thiếu:** người không phản hồi có thể khác có hệ thống với người phản hồi.
- **Phụ thuộc giữa quan sát:** cùng một khách hàng xuất hiện ở nhiều hàng hoặc nhiều thiết bị thuộc một nhà máy.
- **Biến đổi theo thời gian:** dữ liệu mùa khuyến mãi hoặc mô hình cũ có thể không đại diện cho kỳ triển khai sau.
- **Định nghĩa sai đơn vị:** lấy từng lượt nhấp làm một mẫu khi kết luận cần áp dụng ở cấp khách hàng.

Tăng số hàng dữ liệu không loại bỏ được các thiên lệch này. Có nhiều bản ghi vẫn có thể chỉ là rất ít **đơn vị độc lập**.

## 2. Ước lượng điểm và phân phối lấy mẫu

### 2.1. Ước lượng trung bình, phương sai và tỷ lệ

Với `n` quan sát định lượng `x_1,\ldots,x_n`, trung bình và phương sai mẫu được tính bằng:

\[
\bar x = \frac{1}{n}\sum_{i=1}^{n}x_i,
\qquad
s^2 = \frac{1}{n-1}\sum_{i=1}^{n}(x_i-\bar x)^2.
\]

Nếu `x_i\in\{0,1\}` cho biết đơn vị `i` có chuyển đổi hay không, tỷ lệ mẫu là:

\[
\hat p = \frac{\text{số đơn vị chuyển đổi}}{n}
= \frac{1}{n}\sum_{i=1}^{n}x_i.
\]

Với hai nhóm độc lập A và B, chênh lệch tỷ lệ được ước lượng bằng `\hat\Delta = \hat p_B-\hat p_A`. Cần ghi rõ hướng trừ: `B-A` dương có nghĩa tỷ lệ ở B cao hơn A.

Ví dụ, trong một mẫu ngẫu nhiên 400 khách hàng có 84 người chuyển đổi, ta có `\hat p=84/400=0{,}21`, tức 21%. **21% là tỷ lệ quan sát được trên mẫu**, còn tỷ lệ thực của quần thể chưa biết chính xác.

### 2.2. Độ lệch, phương sai và sai số chuẩn

Với một bộ ước lượng `\hat\theta` của tham số `\theta`:

\[
\operatorname{Bias}(\hat\theta)
=\mathbb E[\hat\theta]-\theta,
\qquad
\operatorname{MSE}(\hat\theta)
=\operatorname{Var}(\hat\theta)+\operatorname{Bias}(\hat\theta)^2.
\]

**Độ lệch** cho biết ước lượng có xu hướng lệch hệ thống khỏi giá trị cần biết; **phương sai** cho biết nó dao động ra sao qua các mẫu; **MSE** kết hợp hai loại sai số. Trong học máy, sự khác biệt giữa độ lệch và độ biến động cũng giúp hiểu vì sao một mô hình có thể ổn định nhưng sai có hệ thống, hoặc có kết quả rất khác nhau giữa các tập huấn luyện.

Với quan sát **độc lập, cùng phân phối** và có phương sai hữu hạn, sai số chuẩn ước lượng cho trung bình và tỷ lệ lần lượt là:

\[
\widehat{\operatorname{SE}}(\bar x)
=\frac{s}{\sqrt n},
\qquad
\widehat{\operatorname{SE}}(\hat p)
=\sqrt{\frac{\hat p(1-\hat p)}{n}}.
\]

| Đại lượng | Phản ánh độ biến thiên của | Câu hỏi |
|---|---|---|
| Độ lệch chuẩn (*SD*) | Các giá trị **quan sát riêng lẻ** | Các khách hàng chi tiêu khác nhau bao nhiêu? |
| Sai số chuẩn (*SE*) | **Ước lượng** qua các mẫu lặp lại | Trung bình chi tiêu ước lượng thay đổi bao nhiêu nếu lấy một mẫu khác? |

Với cùng mức biến thiên và giả định độc lập phù hợp, khi `n` tăng gấp 4, SE thường giảm khoảng một nửa. Nhưng nếu các hàng có tương quan, **thay `n` bằng số hàng thô sẽ đánh giá quá thấp bất định**. Ví dụ, 1.000 lượt đo của cùng 10 máy không tương đương 1.000 máy độc lập.

**Phân phối lấy mẫu** (*sampling distribution*) là phân phối của một thống kê qua các lần lấy mẫu theo cùng thiết kế. Định lý giới hạn trung tâm giúp phân phối trung bình mẫu tiến gần phân phối chuẩn khi mẫu đủ lớn dưới những điều kiện thích hợp. Điều này giải thích cách dựng nhiều khoảng tin cậy và kiểm định tiệm cận, chứ không khẳng định mọi dữ liệu gốc đều có phân phối chuẩn.

### 2.3. Nếu mẫu có thiết kế phức tạp?

Các công thức SE đơn giản ở trên cần được thay đổi khi dữ liệu có trọng số, lấy mẫu theo cụm, lặp theo cá nhân hoặc nối tiếp theo thời gian. Ví dụ:

- **Mẫu phân tầng không cân đối:** ước lượng tỷ lệ chung bằng trung bình có trọng số theo quy mô từng tầng, rồi tính phương sai đúng với thiết kế lấy mẫu.
- **Mẫu theo bệnh viện/cửa hàng:** dùng phương sai robust theo cụm hoặc bootstrap **cả cụm**, không bootstrap từng hàng như thể chúng độc lập.
- **Chuỗi thời gian:** cân nhắc phương sai có điều chỉnh tự tương quan, lấy mẫu theo khối (*block bootstrap*) hoặc đánh giá trên các khoảng thời gian độc lập phù hợp.

Nếu lấy một phần đáng kể quần thể hữu hạn theo cách ngẫu nhiên đơn *không hoàn lại*, còn có hệ số hiệu chỉnh quần thể hữu hạn. Công thức SE thông thường cho quần thể rất lớn sẽ không nhất thiết là lựa chọn chính xác nhất.

## 3. Khoảng tin cậy: diễn đạt bất định của ước lượng

### 3.1. Ý nghĩa của khoảng tin cậy 95%

Khoảng tin cậy (*confidence interval, CI*) là một khoảng được tính bằng **quy trình thống kê có tỷ lệ bao phủ mục tiêu**, chẳng hạn 95%, khi lặp lại việc lấy mẫu và dựng khoảng trong những điều kiện giả định đã nêu.

Ví dụ, quy trình CI 95% hợp lệ có nghĩa: nếu lặp đi lặp lại việc chọn mẫu và dựng khoảng theo cùng quy trình, **xấp xỉ 95% các khoảng tạo ra sẽ chứa tham số quần thể cố định**. Theo cách diễn giải tần suất này, không nói “xác suất tham số cố định nằm trong khoảng đã tính là 95%”; xác suất 95% thuộc về **quy trình trước khi quan sát mẫu**, không phải xác suất hậu nghiệm của tham số.

Dạng khoảng gần đúng thường gặp:

\[
\text{ước lượng điểm} \ \pm\ \text{giá trị tới hạn}\times\text{SE}.
\]

Ví dụ, khi một ước lượng có phân phối lấy mẫu xấp xỉ chuẩn và SE được ước lượng phù hợp, khoảng 95% có thể dùng giá trị tới hạn `z_{0{,}975}\approx1{,}96`.

### 3.2. Khoảng tin cậy cho trung bình

Khi quan sát độc lập, quần thể có phân phối gần chuẩn (đặc biệt quan trọng khi `n` nhỏ) và phương sai quần thể chưa biết, khoảng tin cậy hai phía cho trung bình thường dùng phân phối Student:

\[
\bar x\ \pm\ t_{1-\alpha/2,\ n-1}\frac{s}{\sqrt n}.
\]

**Ví dụ:** dữ liệu thời gian xử lý một yêu cầu (phút) là `[10,11,12,13,14]`. Ta tính được:

- `n=5`, `\bar x=12` phút.
- `s=\sqrt{2{,}5}\approx1{,}581` phút, `SE\approx0{,}707` phút.
- Với mức tin cậy 95% và 4 bậc tự do, `t_{0{,}975,4}\approx2{,}776`.
- Khoảng 95%: `12\pm 2{,}776\times0{,}707\approx[10{,}04;\ 13{,}96]` phút.

Khoảng khá rộng vì chỉ có 5 quan sát. Ví dụ số học này **giả định** các quan sát độc lập và phân phối tổng thể gần chuẩn; nếu dữ liệu có đuôi nặng hoặc tính lệch mạnh, cỡ mẫu nhỏ cần được xem xét thận trọng.

**Khoảng tin cậy của trung bình không phải khoảng dự đoán cho một yêu cầu mới.** Khoảng dự đoán (*prediction interval*) cho một quan sát tương lai thường rộng hơn vì phải bao gồm cả biến thiên giữa các quan sát cá thể.

### 3.3. Khoảng cho tỷ lệ và chênh lệch tỷ lệ

Với các đơn vị Bernoulli độc lập và cỡ mẫu đủ lớn, có thể dùng gần đúng chuẩn cho tỷ lệ:

\[
\hat p\ \pm\ z_{1-\alpha/2}
\sqrt{\frac{\hat p(1-\hat p)}{n}}.
\]

Ví dụ `84/400=21\%`, SE xấp xỉ `\sqrt{0{,}21\times0{,}79/400}=0{,}0204`, nên CI chuẩn 95% xấp xỉ `[17{,}0\%;25{,}0\%]`.

Đây là **khoảng Wald**, dễ tính nhưng có thể có độ bao phủ kém khi `n` nhỏ hoặc tỷ lệ sát 0 hay 1. Trong các trường hợp đó, khoảng **Wilson** (hoặc phương pháp khoảng phù hợp khác) thường đáng tin hơn; không nên cố dùng công thức Wald cho mọi tỷ lệ.

Với **hai nhóm độc lập** A và B, khoảng gần đúng 95% cho chênh lệch tỷ lệ tuyệt đối `\Delta=p_B-p_A` là:

\[
\hat\Delta\ \pm\ 1{,}96
\sqrt{\frac{\hat p_A(1-\hat p_A)}{n_A}
      +\frac{\hat p_B(1-\hat p_B)}{n_B}}.
\]

Khoảng này là gần đúng chuẩn khi số lượng thành công/thất bại trong các nhóm đủ lớn. Nếu cùng các đối tượng được đo **trước–sau** hoặc cùng bộ dữ liệu được chấm bởi **hai mô hình**, hai ước lượng **có liên hệ cặp**: không áp dụng công thức dành cho hai mẫu độc lập.

### 3.4. Bootstrap cho thống kê phức tạp

Khi một chỉ số không có SE dễ tính, như chênh lệch F1-score giữa hai mô hình, bootstrap có thể ước lượng độ biến thiên:

1. Chọn một **đơn vị lấy mẫu hợp lệ** và giữ nguyên tính cặp nếu có (ví dụ cùng khách hàng, kèm dự đoán của cả hai mô hình).
2. Lấy mẫu **có hoàn lại** các đơn vị, với cỡ mẫu bằng mẫu gốc; lặp nhiều lần.
3. Tính lại chỉ số hoặc chênh lệch chỉ số cho từng mẫu bootstrap.
4. Dùng phân phối các kết quả để ước lượng SE hoặc dựng CI (ví dụ percentile hoặc BCa khi phù hợp).

Bootstrap **không cứu được mẫu thiên lệch** và không tự bảo đảm CI đúng khi quan sát phụ thuộc hoặc chỉ số có phân phối bất thường. Nếu một khách hàng có nhiều giao dịch, hãy bootstrap ở **cấp khách hàng** khi mục tiêu suy luận ở cấp khách hàng; nếu phụ thuộc theo thời gian, cần phương án lấy mẫu bảo toàn cấu trúc thời gian.

## 4. Kiểm định giả thuyết: dữ liệu có mâu thuẫn với giả thuyết gốc?

### 4.1. Từ giả thuyết nghiệp vụ đến giả thuyết thống kê

**Kiểm định giả thuyết** đặt ra một giả thuyết gốc `H_0`, một giả thuyết đối `H_1`, rồi đánh giá một thống kê kiểm định dưới mô hình xác suất tương ứng với `H_0`.

Ví dụ khi so sánh tỷ lệ chuyển đổi giữa phương án B và A:

\[
H_0:p_B-p_A=0,
\qquad
H_1:p_B-p_A\ne0.
\]

Giả thuyết hai phía phù hợp khi quan tâm đến cả tăng và giảm. Nếu chỉ muốn kiểm tra tăng, có thể đặt giả thuyết một phía **từ trước khi xem kết quả**, cùng với quy tắc quyết định thích hợp; không đổi từ hai phía sang một phía chỉ vì kết quả quan sát được thuận lợi.

Quy trình:

1. **Định nghĩa trước** tham số cần kiểm tra, đơn vị độc lập, `H_0`, `H_1`, mức ý nghĩa `\alpha` (ví dụ 0,05) và quy tắc thu thập dữ liệu.
2. Chọn thống kê kiểm định phù hợp với **thiết kế mẫu và giả định**, ví dụ thống kê `t`, `z` hoặc thống kê hoán vị.
3. Tính **giá trị `p`** dưới `H_0`; với kiểm định hai phía, xét độ cực đoan ở cả hai hướng theo định nghĩa thống kê kiểm định.
4. Nếu `p\le\alpha`, **bác bỏ `H_0`** theo quy tắc định trước; nếu `p>\alpha`, **chưa đủ bằng chứng để bác bỏ `H_0`**.
5. Báo cáo kèm **ước lượng hiệu ứng, CI, cỡ mẫu, giả định và ý nghĩa nghiệp vụ**.

**Giá trị `p` không phải xác suất `H_0` đúng.** Nó là xác suất, **giả sử `H_0` cùng các giả định kiểm định đúng**, thu được thống kê cực đoan ít nhất như đã quan sát. `p=0{,}03` không có nghĩa “có 3% khả năng giả thuyết gốc đúng” và cũng không có nghĩa “97% xác suất giải pháp mới tốt hơn”.

### 4.2. Hai loại sai lầm và lực kiểm định

| Thực tế | Bác bỏ `H_0` | Không bác bỏ `H_0` |
|---|---|---|
| `H_0` đúng | **Sai lầm loại I**, xác suất thiết kế tối đa thường ký hiệu `\alpha` | Quyết định phù hợp |
| `H_0` sai | Phát hiện đúng sự khác biệt | **Sai lầm loại II**, xác suất ký hiệu `\beta` |

**Lực kiểm định** (*power*) là `1-\beta` cho một độ lớn hiệu ứng và mô hình giả định cụ thể. Lực kiểm định phụ thuộc vào cỡ mẫu, mức nhiễu, độ lớn hiệu ứng thực, mức `\alpha` và loại kiểm định. Chọn trước **hiệu ứng nhỏ nhất có ý nghĩa thực tiễn** (ví dụ tăng ít nhất 3 điểm phần trăm) sẽ giúp tính cỡ mẫu cần thiết, thay vì chỉ chạy thử rồi xem `p`.

Không bác bỏ `H_0` **không chứng minh hai phương án tương đương**. Nếu mục tiêu là chứng minh mức chênh lệch không vượt một biên nghiệp vụ cho phép, cần thiết kế **kiểm định tương đương** hoặc **không kém hơn** với biên xác định trước.

### 4.3. Chọn kiểm định phù hợp

| Câu hỏi | Gợi ý phương pháp | Điều kiện cần lưu ý |
|---|---|---|
| Trung bình một nhóm khác mốc tham chiếu? | `t` một mẫu | Quan sát độc lập; giả định chuẩn hoặc xấp xỉ phù hợp |
| Trung bình hai nhóm **độc lập** khác nhau? | `t` Welch | Không cần giả định phương sai hai nhóm bằng nhau; vẫn cần thiết kế và phân phối phù hợp |
| Trung bình **trước–sau cùng đối tượng**? | `t` ghép cặp trên **hiệu số từng đối tượng** | Các cặp độc lập với nhau; xem xét phân phối hiệu số |
| Tỷ lệ hai nhóm A/B **độc lập** khác nhau? | Kiểm định `z` hai tỷ lệ, hoặc kiểm định chính xác khi cần | Kiểm tra số thành công/thất bại và cơ chế phân bổ |
| Hai bộ dự đoán phân loại trên **cùng tập kiểm tra** có tỷ lệ đúng khác nhau? | McNemar cho kết quả đúng/sai ghép cặp | Tập trung vào các mẫu mà hai mô hình bất đồng |
| Không muốn dựa mạnh vào phân phối tham số? | Kiểm định hoán vị có thiết kế phù hợp | Tính trao đổi được dưới `H_0` phải hợp lý; bảo toàn tính cặp/cụm |

Không phải lúc nào “dùng kiểm định `t`” cũng đúng chỉ vì có hai con số trung bình. Tùy thuộc vào **đơn vị quan sát, quan hệ phụ thuộc, mục tiêu kiểm định và cách tạo mẫu**.

## 5. Ví dụ hoàn chỉnh: A/B test tỷ lệ chuyển đổi

### 5.1. Định nghĩa bài toán

Một trang thương mại điện tử phân bổ **ngẫu nhiên theo người dùng** vào hai phiên bản trang đăng ký. Mỗi người dùng chỉ đóng góp **một** kết quả nhị phân (có đăng ký trong thời gian theo dõi hay không). Giả sử không có mất dữ liệu, các đơn vị độc lập, không có can thiệp chéo giữa các nhóm và thời gian theo dõi đã đủ để biết kết quả.

| Nhóm | Số người dùng | Đăng ký thành công | Tỷ lệ mẫu |
|---|---:|---:|---:|
| A — phiên bản hiện tại | 500 | 100 | 20% |
| B — phiên bản mới | 500 | 130 | 26% |

**Ước lượng điểm:**

\[
\hat p_A=\frac{100}{500}=0{,}20,\quad
\hat p_B=\frac{130}{500}=0{,}26,\quad
\hat\Delta=\hat p_B-\hat p_A=0{,}06.
\]

Nhóm B có tỷ lệ chuyển đổi quan sát được cao hơn **6 điểm phần trăm** (*percentage points*), tương ứng mức tăng tương đối `0{,}06/0{,}20=30\%` so với A. **Tăng 6 điểm phần trăm không có nghĩa tăng tương đối 6%.**

### 5.2. Khoảng tin cậy 95% cho hiệu ứng tuyệt đối

Với hai nhóm độc lập, sai số chuẩn ước lượng cho chênh lệch là:

\[
\widehat{\mathrm{SE}}(\hat\Delta)
=\sqrt{\frac{0{,}20(0{,}80)}{500}
      +\frac{0{,}26(0{,}74)}{500}}
=\sqrt{0{,}0007048}
\approx0{,}02655.
\]

Khoảng chuẩn 95% gần đúng:

\[
0{,}06\pm1{,}96\times0{,}02655
\approx[0{,}008;\ 0{,}112].
\]

Đọc theo đơn vị nghiệp vụ: khoảng có đầu mút xấp xỉ **+0,8 đến +11,2 điểm phần trăm**. Khoảng này khá rộng: dù dữ liệu gợi ý B tốt hơn A, độ lớn lợi ích thực tế vẫn còn đáng kể bất định.

### 5.3. Kiểm định không khác biệt

Đặt `H_0:p_A=p_B` và `H_1:p_A\ne p_B` với `\alpha=0{,}05`. Khi kiểm định hai tỷ lệ dưới `H_0`, ước lượng tỷ lệ gộp là:

\[
\hat p_{\mathrm{pool}}=\frac{100+130}{500+500}=0{,}23.
\]

Sai số chuẩn **dưới giả thuyết gốc** và thống kê kiểm định:

\[
\mathrm{SE}_0
=\sqrt{0{,}23(1-0{,}23)
\left(\frac1{500}+\frac1{500}\right)}
\approx0{,}02662,\qquad
z=\frac{0{,}06}{0{,}02662}\approx2{,}25.
\]

Giá trị `p` hai phía tương ứng xấp xỉ **0,024**. Do `0{,}024<0{,}05`, với giả định và quy tắc đã nêu, ta **bác bỏ `H_0`**. Kết luận thống kê này không tự trả lời liệu triển khai B có hiệu quả kinh tế: cần xem số người dùng, doanh thu, chi phí, các chỉ số phụ, thời gian theo dõi và tác động ở nhóm khách khác nhau.

**Vì sao có hai công thức SE?** CI trên dùng tỷ lệ ước lượng **riêng của từng nhóm**. Kiểm định `z` dùng tỷ lệ **gộp dưới `H_0`**. Với hai mẫu đủ lớn, cách tính tương ứng cho CI và kiểm định hai phía thường cho kết quả gần nhất quán, nhưng hai giá trị SE không nhất thiết bằng nhau.

### 5.4. Mã Python tái lập phép tính

Ví dụ sau dùng thư viện `scipy` để tính phân vị phân phối chuẩn và giá trị `p`; các phép toán còn lại được trình bày trực tiếp.

```python
from math import sqrt
from scipy.stats import norm

n_a, converted_a = 500, 100
n_b, converted_b = 500, 130
alpha = 0.05

p_a = converted_a / n_a
p_b = converted_b / n_b
effect = p_b - p_a  # chênh lệch tuyệt đối B - A

# Khoảng tin cậy chuẩn gần đúng cho chênh lệch hai tỷ lệ độc lập
se_effect = sqrt(
    p_a * (1 - p_a) / n_a
    + p_b * (1 - p_b) / n_b
)
z_critical = norm.ppf(1 - alpha / 2)
ci_low = effect - z_critical * se_effect
ci_high = effect + z_critical * se_effect

# Kiểm định z hai phía với tỷ lệ gộp khi H0: p_A == p_B
p_pooled = (converted_a + converted_b) / (n_a + n_b)
se_h0 = sqrt(
    p_pooled * (1 - p_pooled) * (1 / n_a + 1 / n_b)
)
z_stat = effect / se_h0
p_value = 2 * norm.sf(abs(z_stat))

print(f"A = {p_a:.1%}; B = {p_b:.1%}")
print(f"Chênh lệch = {effect:+.1%} (6 điểm phần trăm)")
print(f"CI 95% = [{ci_low:.3f}, {ci_high:.3f}]")
print(f"z = {z_stat:.3f}; p = {p_value:.3f}")
```

Kết quả dự kiến: `A=20{,}0\%`, `B=26{,}0\%`, `\hat\Delta=+6{,}0\%` (6 điểm phần trăm), CI khoảng `[0{,}008;0{,}112]`, `z\approx2{,}254` và `p\approx0{,}024`. Đây là ví dụ thống kê cho hai tỷ lệ Bernoulli độc lập; với tỷ lệ rất thấp, số lượng mẫu nhỏ hoặc đo lặp theo người dùng, cần phương pháp khác phù hợp thiết kế.

## 6. Ứng dụng khi so sánh mô hình học máy

### 6.1. Chỉ số trên tập kiểm tra cũng là ước lượng

Một mô hình đạt accuracy 90% trên mẫu test **không đồng nghĩa** accuracy thực của quần thể bằng đúng 90%. Để gắn CI cho accuracy, cần xác định:

- **Quần thể đích:** trường hợp sử dụng tương lai nào? Ví dụ các yêu cầu đến tuần sau, hay chỉ dữ liệu đã có trong quý trước?
- **Đơn vị độc lập:** một bệnh nhân, một khách hàng hay một giao dịch? Nếu nhiều dòng thuộc cùng đối tượng, xử lý tương quan đúng cấp.
- **Thiết kế chọn mẫu:** test có đại diện cho quần thể đích và được giữ độc lập với việc chọn mô hình không?
- **Thống kê mục tiêu:** accuracy, recall, precision, F1, AUC, tổn thất trung bình hay chênh lệch giữa hai mô hình? Các chỉ số khác nhau có cách tính SE/CI khác nhau.

Nếu test gồm `n` trường hợp độc lập đại diện, mỗi trường hợp được tính đúng/sai một lần, accuracy có thể được xem là ước lượng tỷ lệ Bernoulli. CI Wilson thường thích hợp hơn Wald trong nhiều tình huống. Tuy nhiên, **không dùng khoảng nhị thức đơn giản cho mọi metric** hoặc mọi dữ liệu test: F1, AUC và dữ liệu phân cụm có cấu trúc bất định riêng.

### 6.2. So sánh hai mô hình trên **cùng** tập test

Khi hai mô hình A và B dự đoán trên cùng 200 khách hàng, kết quả của chúng là **ghép cặp**. Những trường hợp cả hai cùng dự đoán đúng hoặc cùng sai cho biết accuracy tổng thể, nhưng bằng chứng phân biệt hai mô hình phụ thuộc đặc biệt vào những trường hợp **một mô hình đúng, mô hình kia sai**.

Với phân loại đúng/sai, lập bảng:

|  | B đúng | B sai |
|---|---:|---:|
| **A đúng** | `a` | `b` |
| **A sai** | `c` | `d` |

Kiểm định **McNemar** xem xét hai số bất đồng `b` và `c`. Dưới giả thuyết hai mô hình có cùng xác suất đúng ở mức biên và với các cặp độc lập, số bất đồng theo hai hướng được so sánh với tỷ lệ kỳ vọng 1:1. Với `b+c` đủ lớn, thống kê xấp xỉ có thể viết:

\[
\chi^2 = \frac{(b-c)^2}{b+c},
\]

với 1 bậc tự do (dạng không hiệu chỉnh liên tục). Nếu số bất đồng ít, cân nhắc kiểm định McNemar **chính xác** dựa trên nhị thức. Nếu muốn CI cho **chênh lệch accuracy**, có thể bootstrap **cặp** dự đoán theo đúng đơn vị độc lập.

**Không dùng kiểm định hai tỷ lệ độc lập** cho accuracy A và B khi cùng test trên từng khách hàng. Tương tự, nếu so sánh tổn thất giữa hai mô hình trên cùng tập quan sát, nên xét hiệu số tổn thất theo từng đơn vị rồi chọn công cụ phân tích cặp phù hợp.

### 6.3. Chia dữ liệu và tránh tự làm tăng ý nghĩa thống kê

Trong quy trình chuẩn bị dữ liệu, huấn luyện và đánh giá khả năng khái quát hóa:

1. Dùng **train** để khớp mô hình và các bước tiền xử lý có học tham số; dùng **validation** để chọn đặc trưng, siêu tham số, ngưỡng quyết định.
2. Chỉ dùng **test** dành riêng để đánh giá cuối, sau khi đã chốt quy trình. Liên tục thử nhiều phương án rồi chọn kết quả test đẹp nhất gây **thiên lệch do lựa chọn**.
3. Với dữ liệu theo thời gian, sử dụng chia tập phản ánh thứ tự triển khai; với nhiều mẫu cùng người dùng, tách nhóm nếu mục tiêu là khái quát sang người dùng mới.
4. Không coi các điểm số từ các fold cross-validation thông thường là những quan sát hoàn toàn độc lập để áp dụng máy móc kiểm định `t` đơn giản: tập huấn luyện giữa các fold có chồng lấp, tạo phụ thuộc.
5. Đánh giá thêm **độ lớn hiệu ứng** và chi phí sai số trong từng lớp quan trọng; khác biệt có ý nghĩa thống kê chưa chắc hữu ích khi triển khai.

**Thử nhiều giả thuyết** cũng làm tăng khả năng phát hiện “có ý nghĩa” chỉ do may mắn. Nếu thử 20 chỉ số độc lập đều với ngưỡng 0,05 và tất cả giả thuyết gốc đều đúng, xác suất có **ít nhất một** kết quả dương tính giả xấp xỉ `1-0{,}95^{20}\approx64\%`. Trong nghiên cứu nhiều phép thử, cân nhắc điều chỉnh Bonferroni để kiểm soát xác suất sai lầm gia đình hoặc Benjamini–Hochberg để kiểm soát tỷ lệ phát hiện sai, tùy mục đích và giả định.

Đừng **xem `p` mỗi giờ và dừng thí nghiệm khi `p<0{,}05`** nếu kiểm định được thiết kế cho cỡ mẫu cố định. Cách dừng theo kết quả này làm sai lệch mức lỗi loại I. Nếu cần giám sát và dừng sớm, phải chọn thiết kế kiểm định tuần tự hoặc phương pháp kiểm soát lỗi phù hợp **trước khi thu thập dữ liệu**.

## 7. Báo cáo kết quả sao cho có thể kiểm tra

Một báo cáo ngắn nhưng đủ ý cho thống kê suy luận trong học máy nên ghi:

| Cần ghi | Ví dụ A/B |
|---|---|
| **Quần thể và phạm vi suy luận** | Người dùng đủ điều kiện tham gia thí nghiệm trong giai đoạn xác định |
| **Đơn vị và thiết kế** | Người dùng, phân bổ ngẫu nhiên theo người dùng, hai nhóm độc lập |
| **Tham số cần ước lượng** | Chênh lệch tỷ lệ chuyển đổi `p_B-p_A` |
| **Số mẫu và ước lượng** | A: 100/500 = 20%; B: 130/500 = 26%; `\hat\Delta=+6` điểm phần trăm |
| **Bất định** | CI chuẩn 95% gần đúng cho chênh lệch: +0,8 đến +11,2 điểm phần trăm |
| **Giả thuyết và kết quả** | `H_0:\Delta=0`; kiểm định hai phía `z\approx2{,}254`; `p\approx0{,}024` |
| **Giới hạn suy luận** | Giả định độc lập, theo dõi đầy đủ; tác động ở môi trường hoặc giai đoạn khác chưa được kiểm tra |
| **Quyết định nghiệp vụ** | Đối chiếu mức cải thiện với chi phí, ảnh hưởng đến người dùng và chỉ số rủi ro |

Một kết luận tốt không dừng ở câu “có ý nghĩa thống kê”. Cần nêu **ước lượng lớn bao nhiêu, bất định đến đâu, kết quả áp dụng cho ai, dựa vào giả định nào** và những dữ liệu nào vẫn chưa đủ để đưa ra quyết định.

## 8. Luyện tập và tự đối chiếu

**Bài tập 1 — Ước lượng và khoảng tin cậy.** Một nhóm chọn ngẫu nhiên đơn 400 khách hàng từ quần thể đủ điều kiện; 84 người chuyển đổi. Tính tỷ lệ mẫu, sai số chuẩn và khoảng 95% gần đúng bằng công thức Wald. Tại sao nên cân nhắc Wilson khi tỷ lệ gần 0 hoặc 1?

**Bài tập 2 — Phụ thuộc giữa quan sát.** Một mô hình phát hiện gian lận có 10.000 giao dịch test, nhưng hầu hết giao dịch thuộc 40 tài khoản. Có hợp lý khi tính CI accuracy bằng công thức Bernoulli với `n=10.000` và giả sử mọi giao dịch độc lập không? Nếu không, cần kiểm tra gì?

**Bài tập 3 — Lựa chọn kiểm định.** Hai mô hình A và B được chấm trên **cùng 100 yêu cầu**. Có 70 yêu cầu cả hai đều đúng, 18 yêu cầu chỉ A đúng, 4 yêu cầu chỉ B đúng, 8 yêu cầu cả hai đều sai. Tính accuracy từng mô hình, số trường hợp bất đồng theo hai hướng và đề xuất kiểm định thích hợp.

**Bài tập 4 — Diễn giải kết quả.** Một thí nghiệm thu được `p=0{,}08` với `\alpha=0{,}05` và CI 95% cho hiệu ứng có cả giá trị âm lẫn dương. Có thể kết luận hai phương án giống hệt nhau không? Muốn chứng minh mức khác biệt nhỏ hơn ±2 điểm phần trăm thì nên thiết kế phân tích nào?

**Bài tập 5 — Kiểm tra thiên lệch.** Đội phát triển chỉ chọn 1.000 ví dụ mà mô hình tự tin nhất để đo accuracy, sau đó dự tính áp dụng kết quả cho toàn bộ lưu lượng. Dù khoảng tin cậy từ 1.000 ví dụ rất hẹp, kết luận chung có vững không? Vì sao?

<details>
<summary>Đáp án gợi ý — chỉ mở sau khi tự giải</summary>

1. `\hat p=84/400=0{,}21`; `SE=\sqrt{0{,}21\times0{,}79/400}\approx0{,}0204`. Khoảng Wald 95%: `0{,}21\pm1{,}96\times0{,}0204\approx[0{,}170;0{,}250]`, tức 17,0–25,0%. Wilson thường có độ bao phủ tốt hơn Wald khi tỷ lệ gần biên hoặc mẫu nhỏ.
2. Không nên mặc nhiên coi 10.000 giao dịch là 10.000 đơn vị độc lập: cùng tài khoản có thể chia sẻ hành vi và đặc trưng. Cần xét mục tiêu suy luận (tài khoản hay giao dịch), mức độ phụ thuộc và cách lấy mẫu. Có thể dùng bootstrap hoặc SE theo cụm tài khoản, hoặc thiết kế test tách theo tài khoản khi muốn đánh giá khả năng khái quát sang tài khoản mới.
3. A đúng `70+18=88` yêu cầu, accuracy 88%; B đúng `70+4=74` yêu cầu, accuracy 74%. Các ô bất đồng là `b=18` và `c=4`. Dùng kiểm định McNemar (có thể xét bản chính xác vì `b+c=22`), thay vì kiểm định hai tỷ lệ độc lập.
4. `p=0{,}08>0{,}05` nên chưa đủ bằng chứng bác bỏ `H_0` theo kiểm định đã chọn; **không** suy ra hai phương án bằng nhau. Để kết luận mức khác biệt nằm trong biên ±2 điểm phần trăm, cần xác định biên tương đương có ý nghĩa nghiệp vụ, đủ cỡ mẫu, và dùng thiết kế/kiểm định tương đương (ví dụ TOST với giả định phù hợp).
5. Không vững: tập dễ nhất mà mô hình tự tin nhất không đại diện cho toàn bộ lưu lượng, đặc biệt các trường hợp khó. CI hẹp chỉ phản ánh bất định ngẫu nhiên *trong cơ chế lấy mẫu đã áp dụng*; nó không loại bỏ thiên lệch chọn mẫu. Cần test trên mẫu đại diện cho lưu lượng mục tiêu, hoặc thiết kế và trọng số cho phép suy luận đúng quần thể.

</details>

## Ghi nhớ cốt lõi

- **Lấy mẫu quyết định phạm vi kết luận.** Chọn sai đối tượng hoặc bỏ qua phụ thuộc giữa các đơn vị có thể làm mọi con số phía sau sai lệch.
- **Ước lượng điểm không đi kèm độ chắc chắn tuyệt đối.** Báo cáo thêm SE hoặc CI và nêu giả định sử dụng.
- **CI 95% nói về tính chất bao phủ của quy trình** lấy mẫu và dựng khoảng; không phải xác suất 95% của tham số cố định sau khi đã có dữ liệu.
- **Giá trị `p` đo mức độ bất thường của dữ liệu dưới `H_0`**; `p` không đo xác suất `H_0` đúng hay độ lớn lợi ích.
- **So sánh mô hình phải khớp thiết kế dữ liệu.** Dữ liệu ghép cặp, phân cụm, có thứ tự thời gian hoặc từng trải qua nhiều vòng chọn mô hình cần cách đánh giá tương ứng.

Nắm vững các nguyên tắc trên giúp bạn thiết kế phép thử có thể kiểm chứng, phân tích sai số và khả năng khái quát hóa của mô hình học máy bằng chứng cứ thống kê có giới hạn rõ ràng.
