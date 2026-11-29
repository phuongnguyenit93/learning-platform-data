# Kiểm tra hội tụ, độ chính xác và khả năng tái lập kết quả

Một thuật toán số có thể trả về cùng một con số nhiều lần mà vẫn chưa cho câu trả lời đáng tin cậy. Dãy lặp có thể ngừng thay đổi do làm tròn; phần dư có thể nhỏ trong khi sai số nghiệm còn lớn; hai lần chạy có thể khác nhau ở các chữ số cuối dù đều đáp ứng yêu cầu ứng dụng.

Để đánh giá một kết quả, cần tách ba câu hỏi:

1. **Hội tụ:** quá trình tính có tiến tới một giới hạn thích hợp khi tiếp tục lặp hoặc tinh chỉnh hay không?
2. **Độ chính xác:** kết quả hiện tại cách đại lượng cần tìm bao xa?
3. **Khả năng tái lập:** với dữ liệu và quy trình được mô tả, người khác có thể tạo lại kết quả ở mức nào?

Ba câu hỏi liên quan nhưng không thay thế nhau. Bài học này xây dựng các tiêu chí kiểm tra từ mô hình toán học, chỉ rõ điều gì được bảo đảm và điều gì mới là bằng chứng thực nghiệm.

## 1. Xác định đại lượng đích và các nguồn sai số

Gọi \(x^*\) là đại lượng toán học cần tìm và \(\widehat{x}\) là kết quả máy tính. Sai số có thể đến từ nhiều tầng:

- Dữ liệu đầu vào đã có sai lệch hoặc được làm tròn.
- Mô hình toán học chỉ gần đúng hệ thống đang quan tâm.
- Bài toán liên tục được thay bằng một bài toán rời rạc.
- Thuật toán lặp được dừng trước khi đạt nghiệm chính xác của bài toán rời rạc.
- Các phép toán trên máy chịu sai số biểu diễn và làm tròn.

Ví dụ, khi tính gần đúng một tích phân, tăng số lần lặp của một bước xử lý nội bộ không tự loại bỏ sai số do chia miền tích phân quá thưa. Ngược lại, chia miền rất nhỏ có thể không cải thiện kết quả khi sai số làm tròn hoặc sai số dữ liệu đã chiếm ưu thế.

Nếu các đại lượng trung gian được xác định phù hợp, bất đẳng thức tam giác có thể cho một cận tổng sai số bằng tổng các cận thành phần. Nhưng không được tự cộng những con số mang ý nghĩa khác nhau, hoặc xem các sai số độc lập khi chưa có giả thiết hỗ trợ.

Trước khi chạy thuật toán, cần ghi rõ: đại lượng đích, đơn vị, độ chính xác cần đạt và nguồn sai số nào đang được phân tích.

## 2. Hội tụ là một tính chất của cả dãy

Dãy \((x_k)\) hội tụ tới \(x^*\) nếu:

\[
\forall\varepsilon>0,\ \exists K\in\mathbb N_0,\
\forall k\ge K:\ |x_k-x^*|<\varepsilon.
\]

Với vectơ, thay trị tuyệt đối bằng một chuẩn đã chọn, chẳng hạn:

\[
\|\mathbf v\|_\infty=\max_i|v_i|.
\]

Định nghĩa này nói về mọi sai số yêu cầu và mọi chỉ số đủ lớn. Một vài giá trị gần nhau chưa chứng minh dãy hội tụ.

### Hội tụ chưa đồng nghĩa hội tụ tới mục tiêu

Dãy hằng \(x_k=3\) hội tụ tới \(3\). Nếu mục tiêu là nghiệm của \(x^2=2\), tính hội tụ của dãy này không giúp xác nhận nghiệm đúng.

Vì vậy, một phân tích thuật toán lặp thường cần hai phần:

- Chứng minh hoặc cung cấp bằng chứng rằng dãy tiến tới một giới hạn.
- Chứng minh giới hạn đó đáp ứng bài toán cần giải.

Ví dụ, nếu \(x_{k+1}=g(x_k)\), tính liên tục phù hợp có thể giúp suy ra một giới hạn \(x^*\) thỏa \(x^*=g(x^*)\). Tuy nhiên, trước hết vẫn cần xác lập sự tồn tại của giới hạn và mối liên hệ giữa phương trình điểm bất động với bài toán ban đầu.

### Quan sát giảm không chứng minh hội tụ

Một dãy giảm chỉ được bảo đảm hội tụ trong \(\mathbb R\) khi còn có cận dưới. Một dãy có bước thay đổi nhỏ dần cũng chưa đủ: chẳng hạn các tổng điều hòa tăng với bước \(1/k\to0\) nhưng không hội tụ tới một số thực hữu hạn.

Dấu hiệu từ log tính toán cần được diễn giải dưới các giả thiết toán học thích hợp.

## 3. Sai số tuyệt đối, tương đối và ngưỡng hỗn hợp

Sai số tuyệt đối là:

\[
e_{\mathrm{abs}}=|\widehat{x}-x^*|.
\]

Nếu \(x^*\ne0\), sai số tương đối là:

\[
e_{\mathrm{rel}}=
\frac{|\widehat{x}-x^*|}{|x^*|}.
\]

Sai số tuyệt đối mang cùng đơn vị với đại lượng. Sai số tương đối không có đơn vị nhưng không xác định khi giá trị tham chiếu bằng \(0\), và có thể trở nên rất lớn khi tham chiếu gần \(0\).

Một tiêu chí thực hành thường kết hợp hai mức:

\[
|a-b|\le
\operatorname{atol}
+\operatorname{rtol}\max(|a|,|b|),
\]

trong đó:

- `atol` là ngưỡng tuyệt đối, có cùng đơn vị với dữ liệu.
- `rtol` là ngưỡng tương đối, không có đơn vị.

Ví dụ, so sánh \(10^{-12}\) và \(0\) bằng sai số tương đối thuần túy không phù hợp; cần một thang tuyệt đối có ý nghĩa cho bài toán.

Ngưỡng phải đến từ yêu cầu hoặc phân tích sai số, không chỉ từ việc chọn một con số nhỏ dễ nhớ. Một ngưỡng phù hợp cho đại lượng đo bằng mét không giữ nguyên ý nghĩa khi đổi biểu diễn sang milimét nếu không chuyển đổi phần tuyệt đối tương ứng.

Khi so sánh hai kết quả gần đúng \(a,b\), điều kiện trên chỉ nói chúng gần nhau theo tiêu chí đã chọn. Nó không tự chứng minh cả hai gần đáp án đúng.

## 4. Phần dư khác với sai số nghiệm

Với bài toán giải:

\[
f(x)=0,
\]

phần dư tại \(\widehat{x}\) là \(f(\widehat{x})\). Sai số nghiệm là \(\widehat{x}-x^*\). Hai đại lượng nằm trong những không gian hoặc thang đo có thể khác nhau.

Xét:

\[
f(x)=10^{-8}(x-1).
\]

Nghiệm là \(x^*=1\). Tại \(\widehat{x}=0\):

\[
|f(\widehat{x})|=10^{-8},
\qquad
|\widehat{x}-x^*|=1.
\]

Phần dư tuyệt đối nhỏ không đủ để bảo đảm sai số nghiệm nhỏ. Nhân toàn bộ phương trình với một hằng số nhỏ làm phần dư nhỏ đi nhưng không đổi nghiệm.

Nếu trên miền liên quan có một cận phù hợp:

\[
|f(\widehat{x})|\ge m|\widehat{x}-x^*|,
\qquad m>0,
\]

thì mới suy ra:

\[
|\widehat{x}-x^*|\le\frac{|f(\widehat{x})|}{m}.
\]

Chẳng hạn, một cận dưới thích hợp cho độ lớn đạo hàm trên đoạn nối hai điểm có thể cung cấp quan hệ này qua định lý giá trị trung bình. Cần xác nhận các giả thiết, không chỉ dựa vào một đạo hàm tính tại một điểm tùy ý.

### Ví dụ hệ tuyến tính nhạy

Cho:

\[
A=\begin{bmatrix}1&0\\0&10^{-8}\end{bmatrix},
\qquad
\mathbf b=\begin{bmatrix}1\\10^{-8}\end{bmatrix}.
\]

Nghiệm đúng là \(\mathbf x^*=(1,1)^T\). Xét gần đúng \(\widehat{\mathbf x}=(1,0)^T\). Phần dư:

\[
\mathbf r=\mathbf b-A\widehat{\mathbf x}
=\begin{bmatrix}0\\10^{-8}\end{bmatrix}.
\]

Theo chuẩn vô cùng:

\[
\frac{\|\mathbf r\|_\infty}{\|\mathbf b\|_\infty}=10^{-8},
\qquad
\frac{\|\widehat{\mathbf x}-\mathbf x^*\|_\infty}
{\|\mathbf x^*\|_\infty}=1.
\]

Số điều kiện tương ứng là:

\[
\kappa_\infty(A)
=\|A\|_\infty\|A^{-1}\|_\infty=10^8.
\]

Với hệ khả nghịch và \(\mathbf b\ne\mathbf0\), có cận:

\[
\frac{\|\widehat{\mathbf x}-\mathbf x^*\|}
{\|\mathbf x^*\|}
\le
\kappa(A)\frac{\|\mathbf r\|}{\|\mathbf b\|},
\]

khi dùng chuẩn vectơ và chuẩn ma trận cảm sinh tương ứng. Ví dụ cho thấy vì sao độ nhạy của bài toán cần xuất hiện khi chuyển phần dư thành nhận định về sai số nghiệm.

Phần dư còn cho một cách nhìn sai số ngược: \(\widehat{\mathbf x}\) giải chính xác hệ có vế phải \(A\widehat{\mathbf x}\), tức vế phải ban đầu bị thay đổi bởi \(-\mathbf r\). Giải tốt một bài toán gần với đầu vào ban đầu chưa đủ bảo đảm nghiệm gần nếu bài toán quá nhạy.

## 5. Bước thay đổi nhỏ là một tín hiệu, chưa phải chứng nhận

Với dãy lặp, đặt:

\[
\Delta_k=\|x_k-x_{k-1}\|.
\]

Tiêu chí:

\[
\Delta_k\le
\operatorname{atol}+\operatorname{rtol}\|x_k\|
\]

có thể cho biết quá trình ít thay đổi. Nhưng điều đó có thể do:

- Dãy đang gần nghiệm.
- Thuật toán di chuyển rất chậm dù còn xa nghiệm.
- Hệ số bước quá nhỏ.
- Làm tròn khiến hai giá trị liên tiếp giống nhau.
- Một lỗi cài đặt khiến trạng thái không được cập nhật.

Vì vậy, cần đối chiếu với phần dư hoặc một cận sai số có cơ sở.

### Khi nào bước thay đổi cho một cận sai số?

Giả sử một ánh xạ điểm bất động \(g\) đưa một tập đóng phù hợp vào chính nó và là ánh xạ co với hệ số \(0\le q<1\):

\[
\|g(x)-g(y)\|\le q\|x-y\|.
\]

Trong không gian đầy đủ tương ứng, các giả thiết này cho sự hội tụ của phép lặp đến điểm bất động duy nhất trong tập. Với \(k\ge1\), có cận hậu nghiệm:

\[
\|x_k-x^*\|
\le\frac{q}{1-q}\|x_k-x_{k-1}\|.
\]

Lý do là các bước tiếp theo bị chặn bởi một cấp số nhân, và tổng các bước còn lại không vượt quá vế phải.

Điểm khác biệt là hệ số \(q\) có bảo đảm trên miền lặp, không chỉ được suy đoán từ vài tỷ lệ quan sát. Khi thực hiện bằng số học gần đúng, sai số trong từng bước cũng phải được xét nếu muốn duy trì một chứng nhận nghiêm ngặt.

## 6. Ví dụ: Newton cho căn bậc hai của 2

Để giải \(f(x)=x^2-2=0\), phép lặp Newton có dạng:

\[
x_{k+1}=x_k-\frac{x_k^2-2}{2x_k}
=\frac12\left(x_k+\frac2{x_k}\right).
\]

Với \(x_0=1\), một số giá trị là:

| \(k\) | \(x_k\), hiển thị làm tròn | \(|x_k^2-2|\), xấp xỉ |
|---:|---:|---:|
| 0 | 1 | 1 |
| 1 | 1,5 | 0,25 |
| 2 | 1,4166666667 | \(6,9444\times10^{-3}\) |
| 3 | 1,4142156863 | \(6,0073\times10^{-6}\) |
| 4 | 1,4142135624 | \(4,51\times10^{-12}\) |

Phần dư trong bảng được hiểu từ các giá trị lặp trước khi làm tròn để hiển thị. Nếu dùng lại các chữ số hiển thị để tính, phần dư có thể khác.

Ví dụ cho thấy sự cải thiện nhanh trong giai đoạn này. Nó chưa phải chứng minh rằng Newton hội tụ từ mọi điểm đầu cho mọi phương trình. Điểm đầu \(x_0=0\) thậm chí làm công thức trên không xác định.

Khi nghiệm tham chiếu chưa biết, có thể ghi đồng thời:

- Giá trị lặp và số vòng.
- Độ lớn bước thay đổi.
- Phần dư, có xét thang đo của phương trình.
- Những giả thiết dùng để liên hệ các chỉ số đó với sai số nghiệm.

Nếu chỉ in nhiều chữ số nhưng không có phân tích hoặc kiểm tra, số chữ số hiển thị chưa cho biết bao nhiêu chữ số đáng tin cậy.

## 7. Một tiêu chí có cận rõ ràng: phương pháp chia đôi

Giả sử \(f\) liên tục trên \([a_0,b_0]\), \(a_0<b_0\), và hai giá trị đầu mút trái dấu. Theo định lý giá trị trung gian, có ít nhất một nghiệm trong đoạn.

Phương pháp chia đôi giữ một đoạn vẫn chứa nghiệm, rồi chọn nửa đoạn có đổi dấu. Gọi \([a_k,b_k]\) là đoạn sau \(k\) lần thu hẹp, với \(k=0\) là đoạn ban đầu. Trong số học chính xác:

\[
b_k-a_k=\frac{b_0-a_0}{2^k}.
\]

Nếu trả về trung điểm \(m_k=(a_k+b_k)/2\), thì tồn tại nghiệm \(x^*\) trong đoạn sao cho:

\[
|m_k-x^*|\le\frac{b_k-a_k}{2}.
\]

Vì vậy, để bảo đảm sai số tuyệt đối không quá \(\tau>0\), chỉ cần:

\[
\frac{b_0-a_0}{2^{k+1}}\le\tau.
\]

Có thể chọn:

\[
k\ge\max\left(0,
\left\lceil\log_2\frac{b_0-a_0}{2\tau}\right\rceil\right).
\]

Với \(x^2-2=0\), đoạn đầu \([1,2]\) và \(\tau=10^{-6}\), sau \(19\) lần thu hẹp, trung điểm của đoạn còn lại có cận sai số:

\[
2^{-20}\approx9,54\times10^{-7}<10^{-6}.
\]

Cách đếm ở đây gắn với định nghĩa rõ ràng của \(k\). Nếu dùng một quy ước khác cho số lần tính trung điểm, số ghi trong log có thể lệch một đơn vị.

### Giới hạn khi cài đặt

Bảo đảm trên dựa vào việc đoạn luôn chứa nghiệm. Với tính toán gần đúng, cần xét:

- Dấu của giá trị hàm có được xác định đủ tin cậy không?
- Trung điểm có còn nằm giữa hai đầu mút dưới phép làm tròn không?
- Hai đầu mút có trở thành hai số biểu diễn liền kề, khiến không thể thu hẹp thêm không?
- Giá trị hàm hoặc phép tính trung điểm có tạo kết quả không hữu hạn không?

Nếu trung điểm bị làm tròn trùng một đầu mút trước khi đạt ngưỡng, đó là dấu hiệu đình trệ do biểu diễn, không phải bằng chứng tự động rằng ngưỡng độ chính xác đã đạt.

## 8. Điều kiện dừng cần đi kèm lý do dừng

Một chương trình nên phân biệt “đã đạt tiêu chí” với “buộc phải dừng”.

| Lý do dừng | Ý nghĩa có thể báo cáo |
|---|---|
| Cận sai số đã không vượt ngưỡng | Có bảo đảm theo giả thiết của cận và cách tính |
| Phần dư hoặc bước thay đổi đạt ngưỡng thực hành | Đạt tiêu chí theo dõi đã chọn; mức bảo đảm tùy phân tích đi kèm |
| Hết số vòng cho phép | Chưa đạt tiêu chí trong ngân sách đã đặt |
| Giá trị không hữu hạn | Quá trình tính không còn tạo giá trị số hợp lệ trong mô hình sử dụng |
| Đình trệ | Giá trị không tiến triển đủ, có thể do giới hạn biểu diễn hoặc thuật toán |
| Vi phạm tiền điều kiện | Bảo đảm của phương pháp chưa áp dụng được |

Một khung điều khiển cho phương pháp có đoạn bao nghiệm có thể là:

```text
repeat up to maxIterations:
    if certifiedErrorBound <= requestedTolerance:
        return result with status TOLERANCE_MET

    candidate = nextCandidate(currentState)

    if candidate is not finite:
        return current result with status NON_FINITE

    if candidate cannot make progress:
        return current result with status STAGNATED

    if required invariant cannot be maintained:
        return current result with status INVARIANT_FAILED

    currentState = updated state

return current result with status ITERATION_LIMIT
```

Các tên trạng thái là minh họa. Điểm cần giữ là không gộp mọi nhánh thoát thành thành công. Nếu thuật toán dùng một ước lượng thay vì cận được bảo đảm, tên và mô tả kết quả cũng cần thể hiện đúng mức bằng chứng.

Giới hạn số vòng bảo đảm chương trình không chạy vô hạn theo vòng điều khiển, nhưng không chứng minh rằng nghiệm đã đủ chính xác.

## 9. Kiểm tra hội tụ khi tinh chỉnh độ phân giải

Một bài toán có thể có cả số vòng lặp \(k\) và mức rời rạc hóa \(h\). Khi đó cần tách hai phép kiểm tra:

- Giữ \(h\) cố định, tăng \(k\) để giải đủ chính xác bài toán rời rạc.
- Giảm \(h\) để kiểm tra nghiệm rời rạc có tiến tới đại lượng đích không.

Giả sử cùng một đại lượng vô hướng được tính ở ba mức \(h,h/2,h/4\), và trong miền đang xét có mô hình sai số:

\[
u_h=u^*+Ch^p+o(h^p),
\qquad C\ne0,\ p>0.
\]

Khi phần sai số dẫn đầu chiếm ưu thế:

\[
\frac{|u_h-u_{h/2}|}{|u_{h/2}-u_{h/4}|}
\approx2^p.
\]

Từ đó, ước lượng bậc quan sát:

\[
p_{\mathrm{obs}}
=\log_2\left(
\frac{|u_h-u_{h/2}|}{|u_{h/2}-u_{h/4}|}
\right).
\]

Nếu \(p\) đã biết và các giả thiết phù hợp, sai số của kết quả mịn hơn có thể được ước lượng bởi:

\[
|u_{h/2}-u^*|
\approx\frac{|u_h-u_{h/2}|}{2^p-1}.
\]

Dấu xấp xỉ ở đây có ý nghĩa: đây chưa phải cận nghiêm ngặt nếu chưa kiểm soát phần sai số còn lại.

### Khi phép kiểm tra này dễ gây hiểu nhầm

- Các mức chưa đủ mịn để vào miền tiệm cận.
- Nghiệm không đủ đều để mô hình sai số đã giả định đúng.
- Sai số vòng lặp lớn hơn sai số rời rạc hóa đang đo.
- Sai số làm tròn chiếm ưu thế khi \(h\) quá nhỏ.
- Cả ba kết quả cùng mang một sai lệch chung mà hiệu giữa chúng không phát hiện.
- Những đại lượng được so sánh không thực sự cùng ý nghĩa hoặc chưa được đưa về cùng vị trí, cùng miền.

Nếu hiệu ở mẫu bằng \(0\) hoặc rất nhỏ, tỷ lệ quan sát có thể không xác định hoặc không đáng tin. Không nên ép một giá trị bậc hội tụ từ dữ liệu không hỗ trợ.

## 10. Tái lập có nhiều mức

“Tái lập kết quả” cần gắn với một tiêu chí cụ thể.

### Tái lập từng bit

Các lần chạy tạo cùng biểu diễn nhị phân cho đầu ra. Mức này yêu cầu kiểm soát chặt những yếu tố ảnh hưởng thứ tự và cách thực hiện phép toán.

### Tái lập trong dung sai

Các đầu ra có thể khác ở chữ số cuối nhưng vẫn gần nhau theo chuẩn và ngưỡng đã công bố. Mức này thường phù hợp khi mục tiêu là một kết quả số đủ chính xác.

### Tái lập kết luận thống kê

Với thuật toán ngẫu nhiên, các lần chạy độc lập có thể tạo đầu ra khác nhau. Tiêu chí có thể là một đại lượng ước lượng hoặc kết luận thống kê đáp ứng phương pháp so sánh đã xác định. Không thể yêu cầu mọi lần lấy mẫu ngẫu nhiên phải bằng nhau rồi coi khác biệt là lỗi.

Những mức này trả lời các nhu cầu khác nhau. Một kết quả tái lập từng bit vẫn có thể sai về toán học; hai kết quả không giống từng bit vẫn có thể đều đáp ứng cận sai số yêu cầu.

## 11. Vì sao thứ tự phép toán ảnh hưởng tái lập?

Trong số học chính xác:

\[
(a+b)+c=a+(b+c).
\]

Trong số học có làm tròn, tính kết hợp có thể không còn giữ nguyên.

Xét một mô hình thập phân minh họa giữ \(3\) chữ số có nghĩa và làm tròn sau mỗi phép cộng. Với:

\[
a=10000,\quad b=-10000,\quad c=1,
\]

ta được:

\[
\operatorname{fl}(\operatorname{fl}(a+b)+c)=1.
\]

Nhưng \(b+c=-9999\) bị làm tròn thành \(-10000\), nên:

\[
\operatorname{fl}(a+\operatorname{fl}(b+c))=0.
\]

Đây là ví dụ về cơ chế, không phải mô tả định dạng số cụ thể của một ngôn ngữ.

Trong tính tổng song song, cách chia nhóm và ghép các tổng con có thể thay đổi thứ tự cộng. Những biến đổi của trình biên dịch, cách dùng phép toán kết hợp hoặc thư viện tính toán cũng có thể ảnh hưởng các chữ số cuối.

Vì vậy, để tái lập từng bit, việc chỉ giữ cùng dữ liệu đầu vào có thể chưa đủ. Nếu chỉ cần tái lập trong dung sai, cần ghi rõ phép so sánh và xác nhận độ lệch không phá vỡ yêu cầu độ chính xác.

## 12. Hạt giống ngẫu nhiên là cần thiết trong nhiều phép thử, nhưng chưa đủ

Một hạt giống cố định có thể giúp tái tạo một chuỗi ngẫu nhiên trong một cách cài đặt đã xác định. Tuy nhiên, còn cần biết:

- Bộ sinh ngẫu nhiên và cách khởi tạo nó.
- Cách biến các số sinh ra thành mẫu đầu vào.
- Thứ tự lấy mẫu và số mẫu đã dùng.
- Cách phân chia chuỗi cho nhiều luồng hoặc nhiều tiến trình.
- Các thay đổi mã nguồn có làm tiêu thụ thêm số ngẫu nhiên hay không.

Ngay cả khi chuỗi mẫu giống nhau, phép xử lý số học phía sau vẫn có thể phụ thuộc thứ tự thực hiện.

Một báo cáo tốt phân biệt hai thí nghiệm:

1. Dùng cùng chuỗi mẫu để kiểm tra khả năng lặp lại một lần chạy.
2. Dùng nhiều lần lấy mẫu để đánh giá biến thiên của kết quả ngẫu nhiên.

Lặp mãi một hạt giống duy nhất không cho biết mức biến thiên giữa các mẫu độc lập.

## 13. Hồ sơ đủ để người khác chạy lại

Tùy mức tái lập cần đạt, nên lưu các thông tin thực sự ảnh hưởng phép tính:

| Nhóm thông tin | Nội dung điển hình |
|---|---|
| Bài toán | Phương trình, đại lượng đích, miền, đơn vị, điều kiện đầu hoặc điều kiện biên |
| Dữ liệu | Dữ liệu đầu vào chính xác, phiên bản hoặc định danh kiểm tra nội dung, các bước tiền xử lý |
| Thuật toán | Phương pháp, điểm đầu, tham số, ngưỡng tuyệt đối/tương đối, giới hạn số vòng |
| Cài đặt | Phiên bản mã nguồn, môi trường thực thi, phiên bản thư viện liên quan |
| Số học | Kiểu số, độ chính xác, các tùy chọn có ảnh hưởng phép toán |
| Thực thi | Mức song song, thứ tự xử lý nếu cần, môi trường phần cứng khi nó ảnh hưởng tiêu chí |
| Ngẫu nhiên | Bộ sinh, hạt giống, cách chia luồng và số mẫu |
| Kết quả | Giá trị trả về, lý do dừng, phần dư, cận hoặc ước lượng sai số, số vòng |
| Tiêu chí đối chiếu | Giống từng bit, gần trong dung sai hay phù hợp theo tiêu chí thống kê |

Việc đóng gói môi trường giúp giảm khác biệt nhưng không tự bảo đảm mọi phần cứng và cách thực thi sẽ tạo kết quả giống từng bit. Mức tái lập phải được kiểm tra theo tiêu chí đã đặt.

Log không cần in toàn bộ trạng thái ở mọi bước. Nó cần đủ để giải thích vì sao thuật toán dừng và để đối chiếu xu hướng hội tụ khi có vấn đề.

## 14. Một quy trình đánh giá kết quả số

### Bước 1 — Đặt yêu cầu

Nêu đại lượng cần tính và ngưỡng chấp nhận. Chẳng hạn: sai số tuyệt đối của một nghiệm thực không vượt \(10^{-6}\), theo một cận có cơ sở.

### Bước 2 — Chọn các chỉ số theo dõi

Kết hợp chỉ số phù hợp: độ rộng đoạn bao nghiệm, phần dư đã xét thang đo, bước thay đổi, sai khác giữa các mức hoặc sai số so với một nghiệm kiểm chứng.

### Bước 3 — Xác nhận giả thiết

Kiểm tra điều kiện áp dụng của phương pháp: tính liên tục, tính khả nghịch, miền của phép lặp, hoặc mô hình sai số rời rạc hóa. Chỉ số nhỏ chỉ mang nghĩa bảo đảm khi các giả thiết liên quan đúng.

### Bước 4 — Tách đạt yêu cầu khỏi các lý do dừng khác

Báo đúng trạng thái như đạt dung sai, hết số vòng, đình trệ hoặc giá trị không hữu hạn. Giữ kết quả gần đúng kèm trạng thái để người dùng đánh giá tiếp.

### Bước 5 — Kiểm tra bằng một nguồn bằng chứng bổ sung

Có thể dùng bài toán có nghiệm biết trước, một phương pháp khác, độ chính xác số học cao hơn hoặc mức rời rạc hóa mịn hơn. Sự đồng ý giữa các cách giúp phát hiện lỗi, nhưng hai cách có chung giả thiết sai vẫn có thể cùng sai.

### Bước 6 — Kiểm tra tái lập theo mức đã chọn

Chạy lại với hồ sơ đã lưu và so sánh bằng tiêu chí công bố. Khi cần khảo sát độ nhạy với môi trường, thay đổi có kiểm soát từng yếu tố và theo dõi ảnh hưởng.

Không cần lặp mọi kiểm tra mãi khi đã đạt mục tiêu. Hãy chọn bằng chứng đủ để hỗ trợ đúng yêu cầu của bài toán.

## 15. Bài tập thực hành

### Bài 1 — Hội tụ hay chỉ đình trệ?

Một phép lặp cho \(x_{k+1}=x_k\) từ vòng thứ \(10\). Có thể kết luận đã tìm được nghiệm của \(f(x)=0\) không?

**Gợi ý.** Chưa. Cần kiểm tra quan hệ với bài toán, chẳng hạn phần dư và một cận sai số. Không thay đổi có thể do làm tròn, lỗi cập nhật hoặc đạt điểm bất động không phù hợp.

### Bài 2 — Phần dư bị thay đổi bởi thang đo

So sánh phần dư của \(x-1=0\) và \(10^{-12}(x-1)=0\) tại \(x=0\). Hai bài toán có nghiệm khác nhau không? Có thể dùng cùng một ngưỡng phần dư tuyệt đối mà không xét thang đo không?

**Gợi ý.** Hai nghiệm đều là \(1\); phần dư có độ lớn lần lượt \(1\) và \(10^{-12}\). Một ngưỡng chung có thể cho kết luận khác nhau về cùng sai số nghiệm.

### Bài 3 — Số lần chia đôi

Một đoạn bao nghiệm có độ rộng ban đầu \(8\). Sau \(k\) lần thu hẹp bằng chia đôi, cần trả trung điểm với cận sai số không vượt \(10^{-3}\). Tìm số nguyên \(k\) nhỏ nhất theo mô hình số học chính xác.

**Gợi ý.** Cần \(8/2^{k+1}\le10^{-3}\), tức \(2^k\ge4000\). Giá trị nhỏ nhất là \(k=12\).

### Bài 4 — Bậc hội tụ quan sát

Giả sử ba kết quả cho cùng đại lượng là \(u_h=1,04\), \(u_{h/2}=1,01\), \(u_{h/4}=1,0025\). Tính bậc quan sát và nêu điều kiện để diễn giải nó.

**Gợi ý.** Hai hiệu có độ lớn \(0,03\) và \(0,0075\), tỷ lệ bằng \(4\), nên \(p_{\mathrm{obs}}=2\). Cách diễn giải cần mô hình sai số dẫn đầu phù hợp và các nguồn sai số khác không chiếm ưu thế.

### Bài 5 — Tái lập và độ chính xác

Hai lần chạy tạo kết quả giống từng bit. Hãy nêu một lý do khiến kết quả vẫn có thể sai. Ngược lại, hai kết quả khác chữ số cuối có nhất thiết vi phạm yêu cầu không?

**Gợi ý.** Cả hai lần có thể dùng cùng một mô hình hoặc công thức sai. Khác chữ số cuối có thể vẫn đáp ứng dung sai; cần đối chiếu tiêu chí đã công bố.

### Bài 6 — Báo cáo lý do dừng

Một bộ giải dừng ở giới hạn \(100\) vòng, trong khi phần dư vẫn trên ngưỡng. Hãy viết trạng thái và câu diễn giải phù hợp.

**Gợi ý.** Báo “hết số vòng cho phép; chưa đạt tiêu chí phần dư”, kèm kết quả hiện tại và các chỉ số. Không gắn nhãn thành công chỉ vì hàm đã trả về một số.

## 16. Mẫu báo cáo kết quả

```text
Bài toán và đại lượng đích:
    ...

Dữ liệu, giả thiết và đơn vị:
    ...

Phương pháp và tham số:
    ...

Kết quả:
    Giá trị gần đúng: ...
    Lý do dừng: ...
    Số vòng hoặc mức rời rạc hóa: ...

Bằng chứng độ chính xác:
    Phần dư: ...
    Cận hoặc ước lượng sai số: ...
    Giả thiết để diễn giải các đại lượng trên: ...

Tái lập:
    Phiên bản dữ liệu, mã nguồn và môi trường: ...
    Thông tin ngẫu nhiên nếu có: ...
    Mức và tiêu chí so sánh kết quả: ...

Giới hạn còn lại:
    Những nguồn sai số hoặc giả thiết chưa được kiểm soát: ...
```

Một kết quả số có thể được đánh giá khi người đọc biết nó tiến tới đâu, hiện chính xác đến mức nào và có thể được tạo lại bằng quy trình nào. Các tiêu chí dừng, phân tích sai số và hồ sơ thực thi cùng cung cấp những phần khác nhau của bằng chứng đó.