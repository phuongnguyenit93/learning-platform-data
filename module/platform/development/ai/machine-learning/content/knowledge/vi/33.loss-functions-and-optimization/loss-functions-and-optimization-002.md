# Squared loss, absolute loss, Huber loss và quantile loss

## 1. Hàm mất mát quyết định mô hình học điều gì

Trong bài toán hồi quy, mô hình nhận đặc trưng \(x\) và dự đoán một giá trị liên tục \(\hat y=f_\theta(x)\). Để huấn luyện, ta cần đo mức độ khác nhau giữa dự đoán và giá trị thực tế \(y\). Hàm đo sai khác đó là **loss function** hay hàm mất mát.

Với một mẫu, ký hiệu sai số dự đoán:

\[
e=\hat y-y.
\]

Hàm mất mát biến sai số thành một con số không âm:

\[
\ell(y,\hat y).
\]

Với tập huấn luyện gồm \(n\) mẫu, mục tiêu phổ biến là tối thiểu hóa mất mát trung bình:

\[
\boxed{
\mathcal{L}(\theta)
=
\frac{1}{n}\sum_{i=1}^{n}
\ell(y_i,f_\theta(x_i))
}
\]

Việc chọn loss ảnh hưởng đến:

- Mô hình ưu tiên giảm loại sai số nào.
- Mức độ nhạy với ngoại lai.
- Đại lượng thống kê mà mô hình ước lượng.
- Gradient hoặc subgradient dùng trong tối ưu.
- Cách diễn giải kết quả và metric đánh giá.

Bốn hàm mất mát thường gặp trong hồi quy là:

- **Squared loss**: phạt bình phương sai số, tương ứng với MSE khi lấy trung bình.
- **Absolute loss**: phạt trị tuyệt đối sai số, tương ứng với MAE khi lấy trung bình.
- **Huber loss**: kết hợp dạng bình phương ở vùng sai số nhỏ và dạng tuyến tính ở vùng sai số lớn.
- **Quantile loss**: phạt bất đối xứng để ước lượng một phân vị có điều kiện, thay vì chỉ ước lượng trung bình hoặc trung vị.

Không có hàm mất mát tốt nhất cho mọi bài toán. Cần chọn theo chi phí sai số, phân phối dữ liệu, mức độ ngoại lai và câu hỏi mà dự báo cần trả lời.

Trong mô-đun **AI_MACHINE_LEARNING**, việc chọn loss là một phần của quá trình chuyển bài toán thực tế thành mô hình học máy, huấn luyện, so sánh và phân tích sai số. Người học cần hiểu cả công thức lẫn ý nghĩa quyết định mà mỗi loss mã hóa.

Sau bài học, bạn có thể:

- Viết công thức và diễn giải squared, absolute, Huber và quantile loss.
- Phân biệt mean, median và conditional quantile mà mỗi loss hướng tới.
- Tính gradient hoặc subgradient theo dự đoán.
- Giải thích vì sao squared loss nhạy với ngoại lai hơn absolute loss.
- Chọn ngưỡng Huber phù hợp với thang đo của target.
- Hiểu quantile loss trong dự báo bất đối xứng và khoảng dự báo.
- Phân biệt loss dùng để huấn luyện với metric dùng để báo cáo.
- Triển khai và so sánh các mô hình bằng Python, scikit-learn.

## 2. Ký hiệu và cách đọc sai số

### 2.1. Sai số dự đoán

Trong bài này, ta thống nhất:

\[
e=\hat y-y.
\]

- \(e>0\): mô hình dự đoán cao hơn thực tế, tức overprediction.
- \(e<0\): mô hình dự đoán thấp hơn thực tế, tức underprediction.
- \(e=0\): dự đoán đúng.

Một số tài liệu dùng residual \(r=y-\hat y\), dấu ngược với quy ước ở đây. Khi đổi quy ước, công thức gradient và diễn giải dấu phải đổi tương ứng.

### 2.2. Loss của một mẫu và empirical risk

Loss của một mẫu là \(\ell(e)\). Empirical risk trên tập dữ liệu là trung bình:

\[
\mathcal{L}=\frac{1}{n}\sum_{i=1}^{n}\ell(e_i).
\]

Ta có thể cộng thêm regularization:

\[
\mathcal{J}(\theta)
=
\frac{1}{n}\sum_{i=1}^{n}\ell(e_i)
+\lambda\Omega(\theta).
\]

Trong đó \(\Omega(\theta)\) là penalty lên tham số, chẳng hạn L1 hoặc L2. Regularization và loss là hai thành phần khác nhau: loss mô tả sai số dự đoán, regularization kiểm soát độ phức tạp của mô hình.

### 2.3. Loss không phải lúc nào cũng là metric báo cáo

Một mô hình có thể được huấn luyện bằng Huber loss nhưng được báo cáo bằng MAE và RMSE. Điều đó hợp lệ nếu được nêu rõ.

Cần phân biệt:

- **Training loss**: đại lượng được tối ưu trực tiếp.
- **Validation metric**: đại lượng dùng chọn mô hình và siêu tham số.
- **Test metric**: đại lượng báo cáo cuối cùng trên dữ liệu chưa dùng để chọn mô hình.

Nếu liên tục điều chỉnh mô hình theo test metric, tập test không còn là đánh giá độc lập.

## 3. Squared loss — phạt bình phương sai số

### 3.1. Công thức

Squared loss của một mẫu:

\[
\boxed{
\ell_{\text{sq}}(y,\hat y)
=
(\hat y-y)^2=e^2
}
\]

Mean Squared Error (MSE) là trung bình squared loss:

\[
\boxed{
MSE=
\frac{1}{n}\sum_{i=1}^{n}
(\hat y_i-y_i)^2
}
\]

Một số cách viết dùng hệ số \(1/2\):

\[
\ell_{\text{half-sq}}=\frac{1}{2}e^2.
\]

Hệ số này không thay đổi nghiệm tối ưu; nó chỉ làm gradient nhỏ đi một nửa. Khi so sánh công thức, cần kiểm tra tác giả đang dùng squared loss hay half-squared loss.

### 3.2. Hình dạng và tác động của sai số

Squared loss tăng theo bình phương độ lớn sai số. Nếu sai số tăng gấp đôi, loss tăng gấp bốn:

| Độ lớn sai số | Squared loss |
| ---: | ---: |
| 1 | 1 |
| 2 | 4 |
| 3 | 9 |
| 5 | 25 |
| 10 | 100 |

Điều này khiến các dự đoán sai rất lớn đóng góp nhiều vào tổng loss. Mô hình có động lực mạnh để tránh các lỗi cực lớn.

### 3.3. Gradient

Với:

\[
\ell(e)=e^2,\qquad e=\hat y-y,
\]

đạo hàm theo dự đoán:

\[
\boxed{
\frac{\partial\ell}{\partial\hat y}=2(\hat y-y)=2e
}
\]

Gradient có độ lớn tăng tuyến tính theo sai số. Sai số càng lớn thì bước cập nhật theo hướng giảm loss càng mạnh, nếu các yếu tố khác như learning rate và gradient tổng hợp giữ nguyên.

Với half-squared loss, gradient là \(e\).

### 3.4. Đại lượng thống kê được ước lượng

Trong hồi quy với squared loss, dự đoán tối ưu theo từng \(x\) là kỳ vọng có điều kiện:

\[
\boxed{
f^*(x)=\mathbb{E}[Y\mid X=x]
}
\]

Trực giác: giá trị trung bình cân bằng tổng bình phương khoảng cách đến các quan sát.

Ví dụ, nếu tại cùng một nhóm đặc trưng, target có các giá trị 2, 3 và 10 thì trung bình là 5. Giá trị 10 kéo trung bình lên đáng kể.

### 3.5. Ưu điểm

- Trơn và khả vi ở mọi điểm.
- Gradient đơn giản, phù hợp với nhiều thuật toán tối ưu.
- Phạt mạnh sai số lớn, hữu ích khi lỗi lớn gây chi phí rất cao.
- Có liên hệ với ước lượng hợp lý cực đại khi giả định nhiễu Gaussian với phương sai cố định.
- Là lựa chọn tự nhiên khi mục tiêu thực sự là ước lượng trung bình có điều kiện.

### 3.6. Hạn chế

- Nhạy với ngoại lai và lỗi đo lường cực lớn.
- Một vài mẫu có residual lớn có thể chi phối quá trình huấn luyện.
- MSE có đơn vị bình phương của target, khó diễn giải trực tiếp; RMSE đưa kết quả về đơn vị ban đầu.
- Nếu chi phí underprediction và overprediction khác nhau, squared loss đối xứng không biểu diễn trực tiếp sự bất đối xứng đó.

## 4. Absolute loss — phạt trị tuyệt đối sai số

### 4.1. Công thức

Absolute loss:

\[
\boxed{
\ell_{\text{abs}}(y,\hat y)
=
|\hat y-y|=|e|
}
\]

Mean Absolute Error (MAE):

\[
\boxed{
MAE=
\frac{1}{n}\sum_{i=1}^{n}
|\hat y_i-y_i|
}
\]

Loss tăng tuyến tính theo độ lớn sai số. Sai số gấp đôi làm loss gấp đôi.

### 4.2. So sánh với squared loss

| Độ lớn sai số | Absolute loss | Squared loss |
| ---: | ---: | ---: |
| 1 | 1 | 1 |
| 2 | 2 | 4 |
| 3 | 3 | 9 |
| 5 | 5 | 25 |
| 10 | 10 | 100 |

Ở sai số nhỏ, hai loss có giá trị tương đương tại 1. Khi sai số lớn, squared loss tăng nhanh hơn nhiều.

### 4.3. Subgradient

Absolute loss không khả vi tại \(e=0\). Với \(e\neq0\):

\[
\frac{\partial |e|}{\partial\hat y}
=
\begin{cases}
1,&e>0,\\
-1,&e<0.
\end{cases}
\]

Tại \(e=0\), subgradient là một khoảng:

\[
\boxed{
\partial_{\hat y}|e|\big|_{e=0}=[-1,1]
}
\]

Subgradient cho phép các thuật toán tối ưu xử lý hàm lồi nhưng không khả vi tại một số điểm.

### 4.4. Đại lượng thống kê được ước lượng

Tối thiểu hóa kỳ vọng absolute loss cho ra median có điều kiện:

\[
\boxed{
f^*(x)=\operatorname{Median}(Y\mid X=x)
}
\]

Nếu phân phối có nhiều median, nghiệm có thể không duy nhất. Nhưng mọi median có điều kiện đều là nghiệm tối ưu của absolute loss.

Ví dụ, với các giá trị:

\[
2,\ 3,\ 10
\]

trung vị là 3. Một giá trị cực lớn như 10 ít kéo nghiệm hơn so với mean.

### 4.5. Ưu điểm

- Ít nhạy với ngoại lai lớn hơn squared loss.
- Dễ diễn giải theo đơn vị target.
- Phù hợp khi sai số tuyệt đối là cách đo chi phí.
- Ước lượng median có điều kiện, hữu ích khi phân phối lệch hoặc có đuôi dài.

### 4.6. Hạn chế

- Không khả vi tại residual bằng 0.
- Gradient có độ lớn gần như không đổi khi residual khác 0, nên không tăng thêm khi lỗi rất lớn.
- Với một số mô hình và thuật toán, tối ưu có thể phức tạp hơn squared loss.
- MAE không phân biệt lỗi lớn và lỗi vừa theo mức phạt bình phương.

## 5. Huber loss — kết hợp bình phương và tuyến tính

### 5.1. Công thức

Huber loss dùng một ngưỡng dương \(\delta\) để chuyển từ vùng bình phương sang vùng tuyến tính:

\[
\boxed{
\ell_\delta(e)=
\begin{cases}
\frac{1}{2}e^2,
& |e|\leq\delta,\\[4pt]
\delta\left(|e|-\frac{1}{2}\delta\right),
& |e|>\delta.
\end{cases}
}
\]

Trong đó \(\delta>0\) là ngưỡng chuyển tiếp.

- Khi residual nhỏ, loss giống half-squared loss.
- Khi residual lớn, loss tăng tuyến tính như absolute loss, với độ dốc bị chặn bởi \(\delta\).

### 5.2. Vì sao có số hạng trừ \(\delta^2/2\)?

Tại ranh giới \(e=\delta\):

\[
\frac{1}{2}\delta^2
\]

và nhánh tuyến tính cho:

\[
\delta(\delta-\frac{1}{2}\delta)
=\frac{1}{2}\delta^2.
\]

Hai nhánh có cùng giá trị tại ngưỡng. Đạo hàm hai nhánh cũng bằng \(\delta\) tại ranh giới dương và bằng \(-\delta\) tại ranh giới âm. Vì vậy Huber loss liên tục và khả vi bậc một.

### 5.3. Gradient

Với quy ước \(e=\hat y-y\):

\[
\boxed{
\frac{\partial\ell_\delta}{\partial\hat y}
=
\begin{cases}
e,& |e|\leq\delta,\\
\delta\,\operatorname{sign}(e),&|e|>\delta.
\end{cases}
}
\]

Có thể viết gọn:

\[
\frac{\partial\ell_\delta}{\partial\hat y}
=
\operatorname{clip}(e,-\delta,\delta).
\]

Ở vùng residual lớn, gradient không tăng vô hạn. Đây là lý do Huber ít bị một ngoại lai đơn lẻ chi phối hơn squared loss.

### 5.4. Vai trò của ngưỡng delta

- \(\delta\) lớn: nhiều residual nằm trong vùng bình phương; Huber gần squared loss.
- \(\delta\) nhỏ: nhiều residual nằm trong vùng tuyến tính; Huber gần absolute loss sau khi xét hệ số tỷ lệ.
- \(\delta\) quá nhỏ: mô hình có thể phản ứng ít với các lỗi lớn có ý nghĩa thực sự.
- \(\delta\) quá lớn: lợi ích chống ngoại lai giảm.

Ngưỡng phải có cùng đơn vị với residual. Nếu target đo bằng đồng, ngưỡng cũng ở đơn vị đồng. Nếu target được chuẩn hóa, ngưỡng phải được diễn giải trong thang đo đã chuẩn hóa.

### 5.5. Ưu điểm

- Khả vi bậc một, thuận tiện cho gradient-based optimization.
- Giữ độ nhạy bình phương với residual nhỏ.
- Giới hạn độ lớn gradient khi residual rất lớn.
- Có thể là lựa chọn cân bằng khi dữ liệu có một số ngoại lai nhưng vẫn muốn tối ưu dự đoán gần trung tâm.

### 5.6. Hạn chế

- Cần chọn ngưỡng \(\delta\).
- Kết quả phụ thuộc vào thang đo của target.
- Không tự phân biệt ngoại lai do lỗi dữ liệu với sự kiện cực đoan thật.
- Không trực tiếp ước lượng một quantile tùy ý như quantile loss.

### 5.7. Huber và robust estimation

Huber loss là một loss robust theo nghĩa ảnh hưởng của residual lớn lên gradient bị chặn. Tuy nhiên, điều đó không có nghĩa mọi điểm ngoại lai đều bị loại bỏ hoặc không còn ảnh hưởng.

Một điểm cực đoan vẫn có thể đóng góp vào loss và gradient, chỉ là đóng góp không tăng mãi theo độ lớn residual như squared loss.

## 6. Quantile loss — phạt bất đối xứng để dự báo phân vị

### 6.1. Phân vị có điều kiện

Mean và median không phải câu trả lời duy nhất cho dự báo. Trong nhiều bài toán, ta cần một mức phân vị:

- Phân vị 0,1: mức thấp mà khoảng 10% quan sát có thể nằm dưới.
- Phân vị 0,5: median.
- Phân vị 0,9: mức mà khoảng 90% quan sát có thể nằm dưới.

Conditional quantile tại mức \(q\in(0,1)\) là giá trị \(f_q(x)\) thỏa mãn quan hệ phân vị của phân phối \(Y\mid X=x\).

### 6.2. Pinball loss

Đặt residual theo hướng:

\[
u=y-\hat y.
\]

Quantile loss, còn gọi là pinball loss:

\[
\boxed{
\rho_q(u)=
\begin{cases}
q\,u,&u\geq0,\\
(q-1)u,&u<0.
\end{cases}
}
\]

Có thể viết:

\[
\rho_q(u)=u\left(q-\mathbb{1}(u<0)\right).
\]

Khi \(u\geq0\), giá trị thực lớn hơn hoặc bằng dự báo: mô hình dự báo thấp. Loss là \(q(y-\hat y)\).

Khi \(u<0\), giá trị thực nhỏ hơn dự báo: mô hình dự báo cao. Loss là \((1-q)(\hat y-y)\).

### 6.3. Ý nghĩa bất đối xứng

Với \(q=0.9\):

- Underprediction bị phạt với hệ số 0,9.
- Overprediction bị phạt với hệ số 0,1.

Mô hình vì vậy có xu hướng dự báo cao hơn median, hướng tới phân vị 90%.

Với \(q=0.1\), underprediction có hệ số 0,1 và overprediction có hệ số 0,9. Mô hình hướng tới phân vị thấp hơn.

Với \(q=0.5\):

\[
\rho_{0.5}(u)=\frac{1}{2}|u|.
\]

Do đó quantile loss ở mức 0,5 bằng một nửa absolute loss theo quy ước pinball loss này. Hai hàm có cùng nghiệm tối ưu nếu không có khác biệt về regularization hoặc trọng số.

### 6.4. Subgradient

Với \(u=y-\hat y\), khi \(u>0\):

\[
\frac{\partial\rho_q}{\partial\hat y}=-q.
\]

Khi \(u<0\):

\[
\frac{\partial\rho_q}{\partial\hat y}=1-q.
\]

Tại \(u=0\), subgradient theo dự đoán là:

\[
\boxed{[-q,\ 1-q]}
\]

Hàm có điểm gãy tại residual bằng 0 nhưng vẫn là hàm lồi, nên có thể tối ưu bằng phương pháp dựa trên subgradient hoặc solver tối ưu lồi.

### 6.5. Đại lượng thống kê được ước lượng

Tối thiểu hóa kỳ vọng quantile loss cho ra conditional quantile:

\[
\boxed{
f_q^*(x)=Q_q(Y\mid X=x)
}
\]

Với \(q=0.5\), mô hình ước lượng median có điều kiện. Với \(q=0.9\), mô hình ước lượng phân vị 90 có điều kiện.

### 6.6. Ứng dụng

Quantile loss hữu ích khi chi phí hai phía khác nhau:

- Dự báo nhu cầu để quyết định tồn kho: thiếu hàng có thể tốn kém hơn dư hàng.
- Dự báo tải điện: cần một phân vị cao để chuẩn bị công suất.
- Dự báo thời gian giao hàng: cần phân vị 90 để đặt cam kết dịch vụ.
- Dự báo thời gian xử lý: cần phân vị thấp, trung vị và cao để mô tả bất định.
- Dự báo rủi ro: cần mức phân vị đuôi thay vì chỉ giá trị trung bình.

## 7. So sánh bốn hàm mất mát

### 7.1. Bảng tổng hợp

| Đặc điểm | Squared | Absolute | Huber | Quantile |
| --- | --- | --- | --- | --- |
| Công thức chính | \(e^2\) | \(|e|\) | Bình phương rồi tuyến tính | Pinball bất đối xứng |
| Đại lượng hướng tới | Mean có điều kiện | Median có điều kiện | Robust location tùy ngưỡng | Quantile có điều kiện |
| Nhạy với ngoại lai | Cao | Thấp hơn | Trung bình/robust hơn | Tùy mức q, tuyến tính |
| Khả vi | Có | Không tại 0 | Có bậc một | Không tại 0 |
| Gradient residual lớn | Tăng theo \(|e|\) | Độ lớn 1 | Bị chặn ở \(\delta\) | Hằng số theo phía |
| Siêu tham số riêng | Không | Không | \(\delta\) | \(q\) |
| Mục tiêu phù hợp | Phạt lỗi lớn, dự báo mean | Sai số tuyệt đối, median | Cân bằng hiệu quả và robust | Chi phí bất đối xứng, dự báo phân vị |

### 7.2. Hình dung theo residual

- Squared loss có dạng parabol.
- Absolute loss có dạng chữ V.
- Huber loss có vùng cong gần 0 và hai nhánh tuyến tính ở xa.
- Quantile loss có hai độ dốc khác nhau ở hai phía của 0.

### 7.3. Quan hệ giữa các loss

- Squared loss và absolute loss đều đối xứng quanh residual 0.
- Huber loss đối xứng nhưng thay đổi độ cong theo ngưỡng.
- Quantile loss bất đối xứng trừ trường hợp \(q=0.5\).
- Absolute loss tương ứng quantile loss ở median, khác một hệ số 2 theo quy ước pinball.
- Huber không phải phép trộn tùy ý giữa MSE và MAE; nó có công thức từng đoạn được thiết kế để liên tục và có gradient bị chặn.

## 8. Ví dụ tính tay với ngoại lai

Giả sử một mô hình luôn dự báo cùng một giá trị cho bốn quan sát:

\[
y=[0,0,0,10].
\]

Xét hai dự báo hằng:

- Dự báo A: \(\hat y=0\).
- Dự báo B: \(\hat y=2.5\).

### 8.1. Squared loss trung bình

Với A, residual là:

\[
e=[0,0,0,-10].
\]

\[
MSE_A=\frac{0+0+0+100}{4}=25.
\]

Với B:

\[
e=[2.5,2.5,2.5,-7.5].
\]

\[
MSE_B=
\frac{6.25+6.25+6.25+56.25}{4}
=18.75.
\]

Squared loss ưu tiên dự báo B vì dự báo gần mean \(2.5\).

### 8.2. Absolute loss trung bình

Với A:

\[
MAE_A=\frac{0+0+0+10}{4}=2.5.
\]

Với B:

\[
MAE_B=
\frac{2.5+2.5+2.5+7.5}{4}
=3.75.
\]

Absolute loss ưu tiên A, là median của dữ liệu. Một ngoại lai đơn lẻ không kéo median lên mạnh như mean.

### 8.3. Huber loss

Chọn \(\delta=1\) và dùng công thức Huber có hệ số \(1/2\).

Với A, ba residual bằng 0 có loss 0. Residual có độ lớn 10 thuộc vùng tuyến tính:

\[
\ell_1(10)=1(10-\frac12)=9.5.
\]

Loss trung bình:

\[
L_A=\frac{9.5}{4}=2.375.
\]

Với B, ba residual có độ lớn 2.5 và một residual có độ lớn 7.5, đều thuộc vùng tuyến tính:

\[
L_B=
\frac{3(2.5-0.5)+(7.5-0.5)}{4}
=3.25.
\]

Trong ví dụ này Huber ưu tiên A. Khi thay đổi \(\delta\), kết quả có thể thay đổi vì vùng bình phương và tuyến tính thay đổi.

### 8.4. Quantile loss

Xét \(q=0.9\). Với dự báo A = 0:

- Ba quan sát bằng 0 có loss 0.
- Quan sát 10 nằm phía trên dự báo, loss là \(0.9\times10=9\).

Loss trung bình:

\[
L_{0.9,A}=\frac{9}{4}=2.25.
\]

Với dự báo B = 2.5:

- Ba quan sát 0 nằm dưới dự báo, mỗi loss là \(0.1\times2.5=0.25\).
- Quan sát 10 nằm trên dự báo, loss là \(0.9\times7.5=6.75\).

\[
L_{0.9,B}
=
\frac{0.25+0.25+0.25+6.75}{4}
=1.875.
\]

Quantile loss ưu tiên dự báo cao hơn vì mục tiêu là phân vị 90, không phải median.

Ví dụ này cho thấy lựa chọn loss thay đổi định nghĩa của một dự báo tốt.

## 9. Chọn loss theo bài toán thực tế

### 9.1. Khi nào chọn squared loss?

Chọn squared loss khi:

- Mục tiêu cần ước lượng mean có điều kiện.
- Sai số lớn phải bị phạt mạnh.
- Ngoại lai đã được kiểm tra và không chi phối dữ liệu.
- Giả định nhiễu Gaussian là mô hình hóa hợp lý.
- Metric vận hành quan tâm RMSE hoặc MSE.

Không nên chọn chỉ vì MSE phổ biến. Nếu một số điểm cực đoan là lỗi nhập liệu chưa xử lý, squared loss có thể khiến mô hình học lệch.

### 9.2. Khi nào chọn absolute loss?

Chọn absolute loss khi:

- Sai số tuyệt đối là thước đo chi phí phù hợp.
- Dữ liệu có đuôi dài hoặc ngoại lai.
- Median có điều kiện là mục tiêu mong muốn.
- Cần kết quả ít bị kéo bởi một số giá trị rất lớn.

Nếu các lỗi lớn thật sự gây hậu quả đặc biệt nghiêm trọng, MAE có thể phạt chưa đủ mạnh.

### 9.3. Khi nào chọn Huber loss?

Chọn Huber loss khi:

- Muốn gradient trơn ở vùng sai số nhỏ.
- Có một số ngoại lai nhưng không muốn bỏ qua hoàn toàn chúng.
- Cần cân bằng giữa MSE và MAE.
- Có thể xác định ngưỡng \(\delta\) dựa trên thang đo hoặc validation.

Nên thử nhiều ngưỡng trên validation, đồng thời kiểm tra kết quả trên nhóm dữ liệu có residual lớn.

### 9.4. Khi nào chọn quantile loss?

Chọn quantile loss khi:

- Underprediction và overprediction có chi phí khác nhau.
- Cần dự báo phân vị thấp hoặc cao.
- Cần xây dựng khoảng dự báo.
- Phân phối target lệch hoặc có bất định cần mô tả ngoài mean.

Chọn \(q\) từ yêu cầu quyết định. Không nên chọn quantile chỉ vì nó tạo ra dự báo cao hoặc thấp theo mong muốn mà không có căn cứ chi phí.

### 9.5. Ma trận quyết định

| Câu hỏi nghiệp vụ | Loss có thể bắt đầu thử |
| --- | --- |
| Muốn dự báo trung bình và phạt lỗi lớn mạnh | Squared |
| Muốn dự báo trung vị, giảm ảnh hưởng ngoại lai | Absolute |
| Muốn cân bằng độ trơn và khả năng chống ngoại lai | Huber |
| Thiếu hàng đắt hơn dư hàng | Quantile với \(q\) cao |
| Dư công suất đắt hơn thiếu nhẹ | Quantile với \(q\) thấp hơn |
| Muốn khoảng dự báo | Huấn luyện các quantile thấp và cao |

## 10. Quantile regression và khoảng dự báo

### 10.1. Dự báo một phân vị

Một mô hình quantile regression học:

\[
\hat Q_q(x)=f_{\theta_q}(x)
\]

bằng cách tối thiểu hóa tổng pinball loss ở mức \(q\).

Có thể huấn luyện riêng các mô hình cho:

\[
q\in\{0.1,0.5,0.9\}.
\]

Kết quả tương ứng là phân vị thấp, median và phân vị cao có điều kiện.

### 10.2. Tạo khoảng dự báo

Nếu cần một khoảng dự báo trung tâm khoảng 80%, có thể lấy:

\[
[\hat Q_{0.1}(x),\hat Q_{0.9}(x)].
\]

Khoảng này không tự động được bảo đảm có coverage đúng 80% trên dữ liệu mới. Coverage phụ thuộc vào chất lượng hiệu chỉnh, phân phối dữ liệu và cách đánh giá.

Nên kiểm tra empirical coverage trên validation/test:

\[
\widehat{Coverage}
=
\frac{1}{n}
\sum_{i=1}^{n}
\mathbb{1}
\left(
\hat Q_{0.1}(x_i)\leq y_i\leq\hat Q_{0.9}(x_i)
\right).
\]

Cũng cần xem độ rộng khoảng. Một khoảng rất rộng có thể đạt coverage cao nhưng ít hữu ích cho quyết định.

### 10.3. Quantile crossing

Nếu huấn luyện các quantile bằng các mô hình độc lập, có thể xảy ra:

\[
\hat Q_{0.1}(x)>\hat Q_{0.9}(x).
\]

Đây là hiện tượng quantile crossing, vi phạm thứ tự phân vị.

Có thể xử lý bằng:

- Ràng buộc thứ tự trong mô hình nếu thư viện hỗ trợ.
- Hiệu chỉnh thứ tự sau dự báo.
- Dùng phương pháp ước lượng quantile đồng thời.
- Kiểm tra crossing trên validation theo từng vùng đặc trưng.

Sắp xếp lại đầu ra sau dự báo có thể khôi phục thứ tự nhưng không bảo đảm mô hình đã được huấn luyện với cấu trúc phân vị nhất quán.

## 11. Tối ưu hóa và thực hành huấn luyện

### 11.1. Squared loss

Squared loss khả vi, gradient liên tục. Với mô hình tuyến tính, nghiệm có thể tính bằng least squares hoặc tối ưu số. Với mô hình neural network, backpropagation sử dụng gradient trực tiếp.

### 11.2. Absolute và quantile loss

Hai loss này có điểm gãy tại residual bằng 0. Chúng vẫn là hàm lồi theo dự đoán; các solver tối ưu lồi có thể xử lý bằng kỹ thuật chuyên biệt, hoặc thuật toán dựa trên subgradient.

Không nên nhầm "không khả vi tại một điểm" với "không thể tối ưu". Nhiều bài toán lồi không khả vi vẫn có nghiệm và thuật toán phù hợp.

### 11.3. Huber loss

Huber loss khả vi bậc một nên thuận tiện cho gradient-based optimization. Đạo hàm bậc hai thay đổi tại \(|e|=\delta\), nhưng gradient không bị gián đoạn.

### 11.4. Learning rate và thang đo loss

Gradient của squared loss có thể rất lớn khi residual lớn. Nếu target có thang đo hàng triệu, gradient có thể lớn hơn nhiều so với target đo đơn vị nhỏ.

Có thể cân nhắc:

- Chuẩn hóa target bằng thống kê fit trên training data.
- Điều chỉnh learning rate.
- Dùng gradient clipping khi phù hợp.
- Dùng Huber nếu ngoại lai chi phối gradient.
- Kiểm tra scale của loss và gradient trong quá trình huấn luyện.

Nếu chuẩn hóa target, cần chuyển dự báo về đơn vị ban đầu khi báo cáo. Ngưỡng Huber cũng phải được chuyển đổi tương ứng.

### 11.5. Regularization là thành phần riêng

L1/L2 regularization phạt độ lớn hoặc độ phức tạp tham số. Nó không thay thế lựa chọn loss.

Một mô hình có thể dùng:

\[
\mathcal{J}=
\mathcal{L}_{Huber}
+\lambda\|\theta\|_2^2.
\]

Ở đây Huber xác định cách phạt residual, còn L2 kiểm soát tham số. Khi so sánh loss, nên giữ chiến lược regularization và quy trình validation nhất quán.

## 12. Ví dụ Python với NumPy và scikit-learn

### 12.1. Tính bốn loss bằng NumPy

~~~python
import numpy as np

y_true = np.array([0.0, 0.0, 0.0, 10.0])
y_pred = np.array([0.0, 0.0, 0.0, 0.0])

error = y_pred - y_true

squared_loss = error ** 2
absolute_loss = np.abs(error)

delta = 1.0
huber_loss = np.where(
    np.abs(error) <= delta,
    0.5 * error ** 2,
    delta * (np.abs(error) - 0.5 * delta),
)

# Pinball loss dùng residual y_true - y_pred.
q = 0.9
residual = y_true - y_pred
quantile_loss = np.where(
    residual >= 0,
    q * residual,
    (q - 1.0) * residual,
)

print("MSE:", squared_loss.mean())
print("MAE:", absolute_loss.mean())
print("Huber:", huber_loss.mean())
print("Quantile:", quantile_loss.mean())
~~~

Kết quả mong đợi:

- MSE = 25.
- MAE = 2.5.
- Huber với delta = 1 = 2.375.
- Quantile loss với q = 0.9 = 2.25.

### 12.2. Huấn luyện các mô hình hồi quy

scikit-learn cung cấp các estimator khác nhau cho từng mục tiêu. Ví dụ:

~~~python
import numpy as np

from sklearn.linear_model import (
    LinearRegression,
    HuberRegressor,
    QuantileRegressor,
)
from sklearn.metrics import (
    mean_squared_error,
    mean_absolute_error,
)

# X_train, X_test, y_train, y_test đã được chia trước.
# Mọi bước preprocessing cần fit trên training data.

models = {
    "squared": LinearRegression(),
    "huber": HuberRegressor(
        epsilon=1.35,
        alpha=0.0001,
        max_iter=500,
    ),
    "absolute_median": QuantileRegressor(
        quantile=0.5,
        alpha=0.0,
        solver="highs",
    ),
    "quantile_90": QuantileRegressor(
        quantile=0.9,
        alpha=0.0,
        solver="highs",
    ),
}

for name, model in models.items():
    model.fit(X_train, y_train)
    prediction = model.predict(X_test)

    mae = mean_absolute_error(y_test, prediction)
    rmse = np.sqrt(mean_squared_error(y_test, prediction))

    print(name, "MAE:", mae, "RMSE:", rmse)
~~~

### 12.3. Hiểu đúng các estimator trong ví dụ

- LinearRegression tối thiểu hóa tổng bình phương sai số.
- HuberRegressor tối ưu Huber loss với tham số epsilon điều khiển ngưỡng tương đối theo scale nội bộ của estimator; nó không dùng trực tiếp delta tuyệt đối như công thức ở phần lý thuyết.
- QuantileRegressor với quantile bằng 0.5 ước lượng median bằng pinball loss.
- QuantileRegressor với quantile bằng 0.9 ước lượng phân vị 90.

Trong ví dụ, alpha bằng 0 để minh họa loss thuần. Với dữ liệu thực, có thể cần regularization và chọn alpha bằng validation. Solver highs cần phiên bản SciPy phù hợp.

### 12.4. Đọc kết quả

Không nên kết luận mô hình Huber tốt hơn chỉ vì MAE thấp hơn, hoặc mô hình squared tốt hơn chỉ vì RMSE thấp hơn. Cần chọn metric theo chi phí nghiệp vụ.

Nếu mục tiêu là dự báo median, hãy đánh giá thêm MAE và pinball loss ở \(q=0.5\). Nếu mục tiêu là phân vị 90, hãy đánh giá pinball loss ở \(q=0.9\) và coverage liên quan.

## 13. Những lỗi thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Chọn MSE chỉ vì phổ biến | MSE ước lượng mean và nhạy với ngoại lai | Xác định đại lượng thống kê và chi phí sai số |
| Cho rằng MAE hoàn toàn miễn nhiễm ngoại lai | Mọi điểm vẫn đóng góp tuyến tính vào loss | Kiểm tra dữ liệu và residual, không tự động bỏ ngoại lai |
| Dùng Huber nhưng không xem scale target | Delta không còn ý nghĩa phù hợp | Chọn delta theo đơn vị hoặc scale dữ liệu |
| Nhầm Huber với trung bình MSE và MAE | Huber có công thức từng đoạn cụ thể | Dùng đúng công thức và gradient |
| Dùng quantile loss đối xứng cho chi phí bất đối xứng | Không phản ánh mức phạt hai phía | Chọn q theo chi phí under/overprediction |
| Nhầm q = 0.9 với độ tin cậy khoảng 90% | Một quantile đơn không tạo khoảng dự báo | Dùng hai quantile và kiểm tra coverage |
| So sánh giá trị pinball với MAE mà quên hệ số | Pinball tại q = 0.5 bằng một nửa MAE theo quy ước này | Ghi rõ định nghĩa loss |
| Đánh giá chỉ bằng metric khác loss | Có thể chọn mô hình không đúng mục tiêu nghiệp vụ | Báo cáo cả training objective và metric liên quan |
| Fit scaler trên toàn bộ dữ liệu | Rò rỉ thông tin validation/test | Fit preprocessing trên train trong pipeline |
| Tuning q hoặc delta trên test | Test bị dùng để lựa chọn mô hình | Chọn bằng validation, giữ test độc lập |
| Bỏ qua quantile crossing | Các phân vị có thể sai thứ tự | Kiểm tra và hiệu chỉnh thứ tự hoặc dùng mô hình có ràng buộc |
| Cho rằng regularization là loss | Hai thành phần có vai trò khác nhau | Báo cáo riêng loss và penalty |

## 14. Quy trình chọn và kiểm chứng loss

1. **Xác định quyết định:** mô hình dự báo mean, median, phân vị hay một giá trị đại diện khác?
2. **Mô tả chi phí:** underprediction và overprediction có chi phí bằng nhau không?
3. **Khảo sát dữ liệu:** xem phân phối target, residual sơ bộ, ngoại lai và tỷ lệ giá trị thiếu.
4. **Chọn baseline:** huấn luyện một mô hình đơn giản với squared hoặc absolute loss.
5. **Thử Huber:** chọn một số ngưỡng theo scale target và validation.
6. **Thử quantile:** chọn các mức q gắn với yêu cầu quyết định.
7. **Giữ preprocessing nhất quán:** fit scaler và encoder chỉ trên train.
8. **Chọn bằng validation:** dùng metric phản ánh chi phí thật.
9. **Phân tích residual:** xem lỗi theo độ lớn target, nhóm và vùng dự báo.
10. **Kiểm tra calibration:** với quantile, đo coverage và độ rộng khoảng.
11. **Đánh giá test một lần:** sau khi khóa mô hình và siêu tham số.
12. **Theo dõi sau triển khai:** kiểm tra drift, tỷ lệ ngoại lai và thay đổi chi phí sai số.

## 15. Bài tập tự luyện

### Bài 1 — Tính squared và absolute loss

Cho target:

\[
y=[2,4,8]
\]

và dự đoán:

\[
\hat y=[3,2,10].
\]

1. Tính residual theo quy ước \(e=\hat y-y\).
2. Tính MSE.
3. Tính MAE.
4. Mẫu nào đóng góp lớn nhất vào MSE?

### Bài 2 — Huber loss

Cho \(\delta=2\) và residual:

\[
e=[-3,-1,0,1,4].
\]

1. Tính Huber loss từng phần tử.
2. Tính Huber loss trung bình.
3. Vì sao residual 4 không có gradient lớn gấp đôi residual 2?

### Bài 3 — Quantile loss

Cho \(q=0.8\), giá trị thực \(y=100\).

Tính pinball loss cho:
1. Dự báo 90.
2. Dự báo 110.

Giải thích vì sao hai lỗi có cùng độ lớn nhưng loss khác nhau.

### Bài 4 — Chọn loss theo mục tiêu

Một đơn vị bán lẻ cần dự báo nhu cầu để quyết định tồn kho. Thiếu hàng gây mất doanh thu và ảnh hưởng khách hàng; dư hàng gây chi phí lưu kho.

1. Squared loss có biểu diễn trực tiếp sự bất đối xứng này không?
2. Quantile loss có thể giúp gì?
3. Cần chọn q dựa trên thông tin nào?

### Bài 5 — Khoảng dự báo

Một mô hình tạo dự báo phân vị 0.1 và 0.9.

1. Khoảng dự báo được tạo như thế nào?
2. Vì sao không thể khẳng định coverage đúng 80% chỉ từ tên hai quantile?
3. Quantile crossing là gì?

### Đáp án tự đối chiếu

**Bài 1:**

\[
e=[1,-2,2].
\]

\[
MSE=\frac{1+4+4}{3}=3.
\]

\[
MAE=\frac{1+2+2}{3}=\frac53\approx1.667.
\]

Hai mẫu thứ hai và thứ ba cùng có squared loss lớn nhất là 4.

**Bài 2:**

Với \(|e|\leq2\), loss bằng \(\frac12e^2\). Với \(|e|>2\), loss bằng \(2(|e|-1)\).

Các giá trị lần lượt:

\[
[4,\ 0.5,\ 0,\ 0.5,\ 6].
\]

Trung bình:

\[
\frac{4+0.5+0+0.5+6}{5}=2.2.
\]

Gradient trong vùng tuyến tính có độ lớn bị chặn ở \(\delta=2\), nên residual rất lớn không làm gradient tăng mãi.

**Bài 3:**

Với dự báo 90, residual \(u=10\), loss:

\[
0.8\times10=8.
\]

Với dự báo 110, residual \(u=-10\), loss:

\[
(0.8-1)(-10)=2.
\]

Mô hình phân vị 0.8 phạt underprediction mạnh hơn overprediction.

**Bài 4:** Squared loss đối xứng nên không biểu diễn trực tiếp chi phí hai phía khác nhau. Quantile loss cho phép phạt thiếu hàng và dư hàng với trọng số khác nhau. Chọn q từ chi phí thiếu hàng, chi phí lưu kho, mức dịch vụ và ràng buộc vận hành.

**Bài 5:** Khoảng là \([\hat Q_{0.1}(x),\hat Q_{0.9}(x)]\). Coverage thực tế phụ thuộc vào hiệu chỉnh và phân phối dữ liệu, cần kiểm tra trên dữ liệu ngoài mẫu. Quantile crossing xảy ra khi dự báo quantile thấp lớn hơn quantile cao.

## 16. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **Squared loss** | Bình phương residual; hướng tới mean có điều kiện. |
| **MSE** | Trung bình squared loss trên tập mẫu. |
| **Absolute loss** | Trị tuyệt đối residual; hướng tới median có điều kiện. |
| **MAE** | Trung bình absolute loss. |
| **Huber loss** | Bình phương ở residual nhỏ, tuyến tính ở residual lớn. |
| **Delta** | Ngưỡng chuyển tiếp của Huber loss. |
| **Quantile loss** | Pinball loss bất đối xứng; hướng tới conditional quantile. |
| **Quantile q** | Mức phân vị cần dự báo, nằm trong khoảng 0 đến 1. |
| **Subgradient** | Tập độ dốc hợp lệ tại điểm hàm lồi không khả vi. |
| **Underprediction** | Dự báo thấp hơn giá trị thực. |
| **Overprediction** | Dự báo cao hơn giá trị thực. |
| **Quantile crossing** | Quantile thấp được dự báo cao hơn quantile cao. |
| **Coverage** | Tỷ lệ quan sát thực nằm trong khoảng dự báo. |
| **Regularization** | Penalty kiểm soát độ phức tạp tham số, tách biệt với loss. |

**Kết luận:** Squared loss hướng tới mean và phạt mạnh sai số lớn; absolute loss hướng tới median và tăng tuyến tính; Huber kết hợp vùng bình phương với vùng tuyến tính để giới hạn gradient; quantile loss phạt bất đối xứng để ước lượng phân vị theo mục tiêu quyết định. Chọn loss cần bắt đầu từ ý nghĩa của dự báo và chi phí sai số, sau đó kiểm chứng bằng validation, phân tích residual và metric phù hợp.
