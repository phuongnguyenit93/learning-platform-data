# Phân tích làm trơn với nhiễu nhỏ trên dữ liệu

*Chương: Các loại bảo đảm*

Một thuật toán có thể có trường hợp xấu nhất rất tệ, nhưng trong dữ liệu thực tế nó hiếm khi gặp cấu hình gây ra chi phí đó. Phân tích trường hợp trung bình cố gắng mô tả hiện tượng này bằng cách giả định một phân phối đầu vào. Tuy nhiên, kết quả trung bình có thể thay đổi mạnh nếu phân phối được chọn không giống dữ liệu mà hệ thống thực sự nhận.

**Phân tích làm trơn** (smoothed analysis) đưa ra một cách nhìn khác: bắt đầu từ một đầu vào tùy ý, kể cả đầu vào được chọn theo hướng bất lợi, rồi thêm một lượng nhiễu nhỏ theo mô hình đã xác định. Ta đo chi phí kỳ vọng của thuật toán sau nhiễu và lấy trường hợp xấu nhất trên đầu vào ban đầu. Như vậy, phân tích vừa giữ được góc nhìn thận trọng của trường hợp xấu nhất, vừa mô hình hóa những sai khác nhỏ thường có trong dữ liệu.

Bài học này thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Phân tích làm trơn là một loại bảo đảm bổ sung, giúp đánh giá thuật toán trên dữ liệu gần với một cấu hình bất kỳ trong một mô hình nhiễu được công bố rõ ràng.

## 1. Ba góc nhìn: xấu nhất, trung bình và làm trơn

Gọi \(T(x)\) là chi phí của thuật toán trên đầu vào \(x\), và \(n\) là kích thước đầu vào.

### 1.1. Phân tích trường hợp xấu nhất

Phân tích xấu nhất xét đầu vào hợp lệ có chi phí lớn nhất:

\[
T_{\mathrm{worst}}(n)=\max_{x\in\mathcal X_n}T(x),
\]

trong đó \(\mathcal X_n\) là tập các đầu vào hợp lệ có kích thước \(n\).

Ưu điểm là bảo đảm không phụ thuộc vào phân phối dữ liệu. Nhược điểm là đầu vào cực đoan có thể hiếm gặp hoặc không đại diện cho dữ liệu vận hành thông thường.

### 1.2. Phân tích trường hợp trung bình

Phân tích trung bình chọn một phân phối xác suất \(D_n\) trên đầu vào và tính:

\[
T_{\mathrm{avg}}(n)=
\mathbb E_{x\sim D_n}[T(x)].
\]

Kết quả phụ thuộc vào phân phối \(D_n\). Nếu giả định phân phối không phù hợp, kết luận trung bình có thể không phản ánh môi trường sử dụng.

### 1.3. Phân tích làm trơn

Phân tích làm trơn bắt đầu từ một tâm đầu vào \(\bar x\) có thể được chọn tùy ý. Ta thêm nhiễu ngẫu nhiên \(Z\) theo một phân phối đã quy định rồi tính:

\[
\mathbb E_Z[T(\bar x+Z)].
\]

Sau đó xét tâm bất lợi nhất:

\[
\boxed{
T_{\mathrm{smooth}}(n,\sigma)
=\sup_{\bar x\in\mathcal X_n}
\mathbb E_Z[T(\bar x+Z)]
}
\]

Ở đây \(\sigma\) biểu diễn mức nhiễu theo mô hình cụ thể. Ký hiệu chính xác có thể khác giữa các tài liệu, nhưng cấu trúc quan trọng là **lấy kỳ vọng sau khi thêm nhiễu, rồi lấy trường hợp xấu nhất trên tâm đầu vào**.

| Cách phân tích | Đầu vào được xét | Bảo đảm phụ thuộc vào |
|---|---|---|
| Xấu nhất | Mọi đầu vào hợp lệ | Tập đầu vào và chi phí lớn nhất |
| Trung bình | Đầu vào ngẫu nhiên theo \(D_n\) | Phân phối \(D_n\) |
| Làm trơn | Tâm tùy ý cộng nhiễu nhỏ | Tâm xấu nhất, phân phối nhiễu và mức nhiễu |

Phân tích làm trơn không đơn giản là “lấy trung bình trên dữ liệu thường gặp”. Tâm \(\bar x\) vẫn có thể là cấu hình bất lợi nhất; tính ngẫu nhiên chỉ nằm ở nhiễu được thêm vào tâm đó.

## 2. Mô hình toán học của nhiễu

Để một kết quả làm trơn có ý nghĩa, cần mô tả đầy đủ cách tạo đầu vào sau nhiễu.

Giả sử đầu vào là một vector \(x\in\mathbb R^d\). Ta chọn tâm \(\bar x\) và tạo:

\[
x'=\bar x+Z,
\]

trong đó \(Z=(Z_1,\ldots,Z_d)\) là vector nhiễu ngẫu nhiên.

Một mô hình phổ biến là nhiễu Gaussian độc lập theo từng tọa độ:

\[
Z_i\sim\mathcal N(0,\sigma^2).
\]

Khi đó, mỗi tọa độ có kỳ vọng nhiễu bằng 0 và độ lệch chuẩn \(\sigma\). Một lựa chọn khác là nhiễu đều:

\[
Z_i\sim\operatorname{Uniform}[-\sigma,\sigma].
\]

Hai mô hình này không giống nhau. Gaussian có hỗ trợ không bị chặn và xác suất giảm dần ở xa tâm; phân phối đều bị chặn trong một khoảng. Kết quả phân tích phải gắn với đúng mô hình đã chọn.

### 2.1. Mức nhiễu nhỏ có nghĩa gì?

“Nhỏ” phải được định nghĩa bằng đơn vị và thang đo của dữ liệu. Nếu một tọa độ có đơn vị mét còn tọa độ khác có đơn vị mili giây, dùng cùng một \(\sigma\) cho cả hai có thể không hợp lý.

Một số cách xác định mức nhiễu:

- Nhiễu cộng tuyệt đối: mỗi tọa độ nhận sai lệch có độ lớn theo một đơn vị cố định.
- Nhiễu tương đối: sai lệch được tính theo tỷ lệ của độ lớn dữ liệu.
- Nhiễu theo chuẩn vector: giới hạn \(\|Z\|\) theo một chuẩn như chuẩn Euclid.
- Nhiễu theo từng tọa độ: mỗi thành phần có phân phối và thang đo riêng.

Nếu chuẩn hóa dữ liệu trước khi phân tích, cần nêu cách chuẩn hóa và giải thích \(\sigma\) được đo trên dữ liệu đã chuẩn hóa.

### 2.2. Kích thước vector và tổng nhiễu

Nếu có \(d\) tọa độ độc lập, mỗi tọa độ có phương sai \(\sigma^2\), thì:

\[
\mathbb E[\|Z\|_2^2]=d\sigma^2.
\]

Do đó, độ lớn Euclid điển hình của vector nhiễu có bậc \(\sigma\sqrt d\), dù độ lệch chuẩn trên từng tọa độ vẫn là \(\sigma\). Khi số chiều tăng, không nên chỉ mô tả nhiễu bằng mức trên một tọa độ mà bỏ qua số chiều.

### 2.3. Nhiễu có thể đưa dữ liệu ra ngoài miền hợp lệ

Nếu đầu vào phải thỏa ràng buộc như không âm, tổng xác suất bằng 1 hoặc tọa độ nằm trong một miền hình học, phép cộng nhiễu có thể tạo ra đầu vào không hợp lệ.

Có một số lựa chọn:

- Dùng phân phối nhiễu bị cắt hoặc điều kiện hóa để đầu vào sau nhiễu vẫn hợp lệ.
- Chiếu dữ liệu sau nhiễu về miền hợp lệ.
- Mở rộng định nghĩa thuật toán để xử lý các đầu vào được tạo ra.
- Chọn một mô hình nhiễu phù hợp ngay từ đầu với không gian đầu vào.

Mỗi lựa chọn tạo ra một mô hình toán học khác nhau. Không nên âm thầm loại bỏ hoặc sửa các mẫu không hợp lệ mà không đưa thao tác đó vào định nghĩa mô hình.

## 3. Công thức độ phức tạp làm trơn

Một định nghĩa tổng quát là:

\[
S(n,\sigma)=
\sup_{\bar x\in\mathcal X_n}
\mathbb E_{Z_\sigma}[T(\bar x+Z_\sigma)].
\]

Trong đó:

- \(n\) là kích thước đầu vào hoặc tham số mô tả kích thước.
- \(\bar x\) là tâm đầu vào, có thể được chọn theo hướng bất lợi.
- \(Z_\sigma\) là nhiễu theo phân phối có mức \(\sigma\).
- \(T(\bar x+Z_\sigma)\) là chi phí trên đầu vào đã nhiễu.
- \(\sup\) chọn tâm có kỳ vọng chi phí lớn nhất.

Nếu tập tâm hữu hạn và cực đại đạt được, có thể dùng \(\max\) thay cho \(\sup\). Với miền liên tục, supremum thuận tiện hơn vì giá trị lớn nhất có thể không đạt tại một điểm.

### 3.1. Thứ tự phép toán là cốt lõi

Biểu thức:

\[
\sup_{\bar x}\mathbb E_Z[T(\bar x+Z)]
\]

khác với:

\[
\mathbb E_Z\left[\sup_{\bar x}T(\bar x+Z)\right].
\]

Biểu thức thứ nhất chọn một tâm bất lợi rồi tính kỳ vọng theo nhiễu quanh tâm đó. Biểu thức thứ hai cho phép chọn tâm xấu nhất sau khi đã biết kết quả nhiễu; đây là một đối thủ mạnh hơn và thường không phải định nghĩa làm trơn chuẩn.

Trong phân tích làm trơn, tâm đầu vào được chọn trước khi biến ngẫu nhiên được lấy mẫu. Nếu cho phép đối thủ quan sát nhiễu rồi mới chọn đầu vào, ta đã thay đổi mô hình.

### 3.2. Cách đọc một kết quả

Giả sử một định lý chứng minh:

\[
S(n,\sigma)\le p(n,1/\sigma),
\]

với \(p\) là một đa thức trên miền tham số được quy định. Ta có thể nói chi phí kỳ vọng sau nhiễu bị chặn đa thức theo kích thước và nghịch đảo mức nhiễu, theo mô hình đó.

Kết luận này không có nghĩa:

- Thuật toán có cận xấu nhất đa thức trên đầu vào chưa nhiễu.
- Mọi mẫu nhiễu đều cho chi phí đa thức.
- Bất kỳ phân phối nhiễu nào cũng cho cùng kết quả.
- Có thể tăng nhiễu tùy ý mà không làm thay đổi ý nghĩa bài toán.

Phải giữ nguyên các giả thiết về thuật toán, miền tâm, phân phối nhiễu, mức nhiễu và cách đo kích thước.

## 4. Tham số mật độ và cách mô tả mức nhiễu

Ngoài độ lệch chuẩn \(\sigma\), một số tài liệu mô tả nhiễu bằng cận trên \(\phi\) của mật độ xác suất. Ý tưởng là mật độ càng bị tập trung cao thì nhiễu càng có thể dồn vào một vùng nhỏ; cận mật độ kiểm soát mức độ tập trung đó.

Trong một mô hình một chiều, phân phối đều trên đoạn có độ dài \(2\sigma\) có mật độ:

\[
f(z)=\frac{1}{2\sigma}
\]

trong đoạn hỗ trợ. Mật độ tăng khi \(\sigma\) giảm. Với Gaussian một chiều có độ lệch chuẩn \(\sigma\), mật độ lớn nhất là:

\[
\frac{1}{\sqrt{2\pi}\sigma}.
\]

Trong \(d\) chiều với các tọa độ Gaussian độc lập, mật độ đồng thời tại tâm là:

\[
(2\pi\sigma^2)^{-d/2}.
\]

Điều này cho thấy không thể chuyển đổi giữa \(\phi\) và \(1/\sigma\) mà bỏ qua số chiều và quy ước của mô hình. Khi đọc một định lý làm trơn, cần xem \(\phi\) là cận mật độ của từng tọa độ hay của toàn bộ vector, miền hỗ trợ có bị chặn hay không và các tọa độ có độc lập hay không.

## 5. Vì sao nhiễu nhỏ có thể làm thay đổi cấu trúc bài toán?

Nhiều thuật toán có hành vi đặc biệt khi dữ liệu chứa các quan hệ chính xác như:

- Nhiều giá trị bằng nhau.
- Nhiều điểm cùng nằm trên một đường thẳng hoặc một mặt phẳng.
- Một số ràng buộc tuyến tính phụ thuộc chính xác.
- Nhiều lựa chọn có cùng giá trị mục tiêu.
- Các khoảng cách hoặc định thức bằng 0.

Đây là các cấu hình suy biến (degenerate) hoặc gần suy biến. Một thay đổi nhỏ có thể phá vỡ sự bằng nhau chính xác, làm thay đổi thứ tự sự kiện, số trường hợp hòa hoặc cấu trúc tổ hợp mà thuật toán phải xử lý.

Ví dụ, trong hình học tính toán, nếu nhiều điểm cùng thẳng hàng, thuật toán có thể phải xử lý nhiều trường hợp đặc biệt. Nhiễu tọa độ liên tục có thể làm xác suất các điểm vẫn thẳng hàng chính xác bằng 0, nếu mô hình và số điểm phù hợp. Tuy nhiên, các điểm vẫn có thể gần thẳng hàng; việc xử lý gần suy biến vẫn có thể tốn kém hoặc gây sai số số học.

Vì vậy, nhiễu có thể loại bỏ một số cấu hình chính xác có xác suất bằng 0 sau nhiễu, nhưng không tự động bảo đảm mọi cấu hình khó đều biến mất.

## 6. Ví dụ minh họa: vùng đầu vào gây chi phí cao

Xét một mô hình một chiều đơn giản để thấy vai trò của tỷ lệ giữa mức nhiễu và độ rộng vùng bất lợi. Giả sử chi phí của một thủ tục là:

\[
T_n(x)=
\begin{cases}
n^2,&x\in[-\delta,\delta],\\
n\log n,&x\notin[-\delta,\delta],
\end{cases}
\]

với \(\delta>0\) là độ rộng nửa của vùng bất lợi.

Ta thêm nhiễu đều \(Z\sim\operatorname{Uniform}[-\sigma,\sigma]\) vào một tâm \(\bar x\). Độ dài miền hỗ trợ của nhiễu là \(2\sigma\), còn vùng chi phí cao có độ dài \(2\delta\). Vì thế, với mọi tâm:

\[
\Pr(\bar x+Z\in[-\delta,\delta])
\le \min\left(1,\frac{\delta}{\sigma}\right).
\]

Kỳ vọng chi phí thỏa:

\[
\begin{aligned}
\mathbb E[T_n(\bar x+Z)]
&=n^2p+n\log n(1-p)\\
&=n\log n+(n^2-n\log n)p,
\end{aligned}
\]

trong đó \(p\) là xác suất rơi vào vùng bất lợi.

Do đó:

\[
\mathbb E[T_n(\bar x+Z)]
\le n\log n+(n^2-n\log n)
\min\left(1,\frac{\delta}{\sigma}\right).
\]

Mô hình này không phải một thuật toán cụ thể; nó minh họa cách xác suất đi vào vùng xấu tác động đến chi phí kỳ vọng:

- Nếu \(\sigma\ll\delta\), nhiễu thường không đủ lớn để thoát vùng bất lợi; cận trên có thể gần \(n^2\).
- Nếu \(\sigma\) lớn hơn nhiều so với \(\delta\), xác suất rơi vào vùng bất lợi bị giảm.
- Nếu \(\delta\) cũng thay đổi theo \(n\), phải giữ quan hệ \(\delta(n)/\sigma(n)\) trong phân tích.

Một kết luận làm trơn hữu ích phải kiểm soát xác suất vùng xấu một cách đồng đều theo mọi tâm đầu vào, chứ không chỉ xét một tâm thuận lợi.

## 7. Ví dụ kinh điển: thuật toán đơn hình trong quy hoạch tuyến tính

Thuật toán đơn hình (simplex) giải bài toán quy hoạch tuyến tính bằng cách di chuyển giữa các đỉnh của miền nghiệm khả thi. Một số quy tắc chọn pivot của simplex có thể cần số bước mũ trong trường hợp xấu nhất trên các họ đầu vào được xây dựng đặc biệt.

Trong thực tế, simplex thường hoạt động tốt trên nhiều bộ dữ liệu. Phân tích làm trơn cung cấp một cách nghiên cứu khoảng cách giữa hai quan sát này: bắt đầu từ một bài toán tuyến tính bất kỳ trong miền được phép, thêm nhiễu nhỏ vào dữ liệu hệ số theo mô hình xác định, rồi xét số bước pivot kỳ vọng trong trường hợp tâm xấu nhất.

Các kết quả làm trơn nổi tiếng cho simplex chứng minh cận đa thức dưới những giả thiết cụ thể về dạng nhiễu, miền hệ số và quy tắc thuật toán. Không thể suy rộng kết quả đó thành tuyên bố rằng mọi biến thể simplex, mọi quy tắc pivot hoặc mọi mô hình nhiễu đều có thời gian đa thức.

Ví dụ này cho thấy giá trị của phương pháp:

- Cận xấu nhất truyền thống cho biết tồn tại đầu vào làm thuật toán tốn nhiều bước.
- Thực nghiệm cho thấy nhiều đầu vào sử dụng có thể dễ hơn.
- Phân tích làm trơn đặt một nhiễu định lượng lên mọi tâm đầu vào và chứng minh chi phí kỳ vọng trên tâm xấu nhất.

Nhiễu phải được xem là một phần của mô hình bài toán. Nếu hệ số có đơn vị hoặc phạm vi khác nhau, cần chọn mức nhiễu phù hợp và xác định cách bảo toàn tính khả thi.

## 8. Phân tích làm trơn khác gì thuật toán ngẫu nhiên?

Hai khái niệm đều dùng xác suất nhưng ngẫu nhiên nằm ở vị trí khác nhau.

| Thuộc tính | Thuật toán ngẫu nhiên | Phân tích làm trơn |
|---|---|---|
| Nguồn ngẫu nhiên | Các lựa chọn bên trong thuật toán | Nhiễu được thêm vào dữ liệu đầu vào |
| Đầu vào | Có thể giữ nguyên và cố định | Tâm tùy ý, sau đó được nhiễu |
| Đại lượng thường xét | Kỳ vọng hoặc xác suất của chi phí theo ngẫu nhiên thuật toán | Kỳ vọng chi phí theo nhiễu, rồi lấy trường hợp xấu nhất trên tâm |
| Câu hỏi | Thuật toán ngẫu nhiên chạy thế nào trên đầu vào đã cho? | Thuật toán chạy thế nào trên đầu vào tùy ý sau một sai khác nhỏ? |

Một thuật toán có thể vừa ngẫu nhiên vừa được phân tích làm trơn. Khi đó có hai nguồn ngẫu nhiên: nhiễu dữ liệu \(Z\) và ngẫu nhiên nội bộ \(R\). Chi phí có dạng:

\[
\mathbb E_{Z,R}[T(\bar x+Z,R)].
\]

Ta phải nói rõ kỳ vọng được lấy theo cả hai nguồn và thứ tự lượng từ nếu có thêm trường hợp xấu nhất.

## 9. Phân tích làm trơn khác gì phân tích trường hợp trung bình?

Trường hợp trung bình cần một phân phối \(D_n\) trên toàn bộ đầu vào. Phân tích làm trơn không yêu cầu chọn một phân phối đầu vào tự nhiên như vậy. Thay vào đó, nó xét mọi tâm \(\bar x\), rồi chỉ giả định một phân phối nhiễu quanh tâm.

Điểm khác biệt này tạo ra một dạng bảo đảm mạnh hơn so với việc chỉ chứng minh thuật toán tốt trên một phân phối thuận lợi: người chọn tâm có thể cố tình chọn cấu hình khó, miễn là nhiễu sau đó tuân theo mô hình đã công bố.

Tuy nhiên, phân tích làm trơn vẫn phụ thuộc vào mô hình nhiễu. Nếu dữ liệu thực tế có sai số có cấu trúc, nhiễu tương quan, sai số thiên lệch hoặc một số tọa độ không thể thay đổi, mô hình nhiễu độc lập Gaussian có thể không đại diện.

## 10. Cách chứng minh một cận làm trơn

Một chứng minh làm trơn thường phải kiểm soát chi phí kỳ vọng đồng đều trên mọi tâm đầu vào. Có nhiều kỹ thuật tùy thuật toán; quy trình khái quát như sau:

1. **Định nghĩa không gian đầu vào.** Nêu kích thước, miền hợp lệ và cách mã hóa dữ liệu.
2. **Chọn tâm bất lợi.** Xét một \(\bar x\) tùy ý trong miền tâm được phép.
3. **Định nghĩa nhiễu.** Ghi rõ phân phối, độ lớn, độc lập hay tương quan và cách xử lý biên.
4. **Xác định sự kiện gây chi phí cao.** Ví dụ, một cấu hình suy biến, khoảng cách rất nhỏ, pivot xấu hoặc điều kiện số kém.
5. **Chặn xác suất sự kiện xấu.** Chứng minh xác suất đó nhỏ đồng đều theo mọi tâm.
6. **Chặn chi phí khi sự kiện xảy ra và khi không xảy ra.** Có thể chia miền thành nhiều mức độ xấu khác nhau.
7. **Tính kỳ vọng.** Kết hợp xác suất với chi phí tương ứng.
8. **Lấy supremum theo tâm.** Bảo đảm cuối cùng phải dùng một hằng số chung cho mọi tâm hợp lệ.

Một cách tính kỳ vọng hữu ích cho biến ngẫu nhiên không âm \(T\) là công thức đuôi:

\[
\mathbb E[T]=\sum_{t\ge1}\Pr(T\ge t)
\]

trong trường hợp \(T\) nhận giá trị nguyên không âm. Với biến liên tục không âm, dạng tương ứng là tích phân:

\[
\mathbb E[T]=\int_0^\infty\Pr(T>t)\,dt.
\]

Nếu có thể chứng minh xác suất chi phí vượt ngưỡng giảm đủ nhanh, ta có thể suy ra cận kỳ vọng.

## 11. Từ xác suất cấu hình suy biến đến chi phí kỳ vọng

Giả sử thuật toán có hai chế độ:

- Với xác suất \(1-p\), chi phí không vượt \(A(n)\).
- Với xác suất \(p\), chi phí không vượt \(B(n)\), trong đó \(B(n)\ge A(n)\).

Khi đó:

\[
\mathbb E[T]\le (1-p)A(n)+pB(n)
=A(n)+p(B(n)-A(n)).
\]

Nếu \(B(n)\) rất lớn, chỉ cần \(p\) giảm đủ nhanh cũng có thể làm kỳ vọng nhỏ. Nhưng nếu \(p\) chỉ là một hằng số dương, thành phần \(pB(n)\) vẫn có thể chi phối.

Trong chứng minh làm trơn, nhiệm vụ khó thường là chặn \(p\) đồng đều trên mọi tâm đầu vào. Một xác suất nhỏ chỉ tại tâm trung bình không đủ để kết luận về độ phức tạp làm trơn.

## 12. Nhiễu nhỏ và tính đúng đắn của thuật toán

Phân tích làm trơn chủ yếu đo chi phí trên đầu vào sau nhiễu. Nó không tự động chứng minh rằng kết quả trên đầu vào đã nhiễu là đáp án cho đầu vào ban đầu.

Cần phân biệt ba câu hỏi:

1. **Chi phí:** thuật toán chạy mất bao lâu trên dữ liệu đã nhiễu?
2. **Tính đúng:** thuật toán trả lời đúng bài toán được định nghĩa trên dữ liệu đã nhiễu hay không?
3. **Độ nhạy:** kết quả trên dữ liệu đã nhiễu có còn gần hoặc có ý nghĩa đối với dữ liệu ban đầu hay không?

Nếu ứng dụng coi nhiễu là sai số đo, cần thêm một phân tích về độ ổn định hoặc tính bền vững của kết quả. Ví dụ, nghiệm tối ưu có thể thay đổi khi hệ số thay đổi nhỏ; chi phí tính toán thấp không bảo đảm nghiệm mới gần nghiệm cũ.

Với dữ liệu rời rạc như đồ thị, thêm nhiễu số thực trực tiếp vào ma trận kề có thể phá hỏng ý nghĩa của đầu vào. Ta cần mô hình nhiễu phù hợp hơn, chẳng hạn xác suất thêm hoặc xóa cạnh, hoặc nhiễu trên trọng số cạnh trong khi giữ nguyên cấu trúc đỉnh-cạnh.

## 13. Lựa chọn mô hình nhiễu có trách nhiệm

Một mô hình nhiễu tốt cần phản ánh điều gì có thể thay đổi trong dữ liệu thực tế và thay đổi ở mức nào.

Hãy trả lời các câu hỏi:

- **Đại lượng nào bị nhiễu?** Tọa độ, hệ số, trọng số, thời điểm, giá trị đo hay toàn bộ vector?
- **Đơn vị và thang đo là gì?** Sai lệch 0,01 có ý nghĩa như nhau với mọi biến hay không?
- **Nhiễu có độc lập không?** Các phép đo có thể cùng chịu một nguồn sai lệch chung.
- **Nhiễu có thiên lệch không?** Kỳ vọng bằng 0 có phải giả thiết phù hợp?
- **Miền hợp lệ được bảo toàn thế nào?** Có cần cắt, chiếu hoặc điều kiện hóa phân phối?
- **Mức nhiễu được chọn ra sao?** Có căn cứ từ sai số đo, độ chính xác lưu trữ hoặc biến động tự nhiên không?
- **Kết quả có ổn định không?** Một thay đổi nhỏ có làm đổi ý nghĩa đầu ra hay chỉ thay đổi đường chạy?

Nếu chọn nhiễu quá lớn, ta có thể phân tích một bài toán khác xa dữ liệu ban đầu. Nếu chọn nhiễu quá nhỏ, cấu hình bất lợi có thể vẫn tồn tại gần như nguyên vẹn. Vì vậy mức nhiễu cần được giải thích bằng đơn vị và bối cảnh.

## 14. Giới hạn của phân tích làm trơn

Phân tích làm trơn không phải lời bảo đảm phổ quát rằng thuật toán tốt trên mọi dữ liệu thực tế.

Một số giới hạn quan trọng:

- **Phụ thuộc phân phối nhiễu:** thay Gaussian bằng phân phối khác có thể làm thay đổi kết quả.
- **Phụ thuộc cách chọn tâm:** tập tâm được phép phải phù hợp với miền đầu vào của bài toán.
- **Phụ thuộc thang đo:** mức nhiễu nhỏ ở một hệ đơn vị có thể không nhỏ sau khi đổi đơn vị.
- **Không loại bỏ mọi trường hợp xấu:** một vùng đầu vào xấu có thể có thể tích đáng kể hoặc vẫn được nhiễu chạm tới với xác suất cao.
- **Không thay thế cận xấu nhất:** nếu hệ thống phải bảo đảm thời hạn cho mọi đầu vào, vẫn cần cận xấu nhất hoặc cơ chế kiểm soát riêng.
- **Không tự chứng minh độ ổn định:** chi phí thấp sau nhiễu không đồng nghĩa đầu ra gần với đầu ra trên dữ liệu gốc.
- **Có thể khó áp dụng cho dữ liệu rời rạc:** cần định nghĩa nhiễu trên cấu trúc rời rạc thay vì cộng số thực một cách tùy tiện.

Một kết quả làm trơn có giá trị khi mô hình nhiễu minh bạch, giả thiết phù hợp và cận được chứng minh trên toàn bộ miền tâm đầu vào.

## 15. Kết hợp phân tích làm trơn với đo thực nghiệm

Đo thực nghiệm có thể giúp kiểm tra xem mô hình nhiễu có phản ánh biến động dữ liệu hay không, nhưng không thay thế chứng minh toán học.

Một quy trình thực nghiệm có thể gồm:

1. Chọn các bộ dữ liệu gốc có cấu trúc đa dạng, kể cả các cấu hình khó đã biết.
2. Xác định mô hình nhiễu và mức nhiễu trước khi chạy thử.
3. Sinh nhiều mẫu nhiễu độc lập quanh mỗi tâm, ghi lại seed và tham số để có thể tái lập.
4. Đo thời gian, bộ nhớ, số bước hoặc số lần lặp theo đúng đại lượng mà định lý lý thuyết quan tâm.
5. Báo cáo phân phối kết quả: trung vị, phân vị cao, trung bình và giá trị lớn nhất quan sát được.
6. So sánh theo nhiều kích thước đầu vào và nhiều mức nhiễu.
7. Giữ riêng kết quả thực nghiệm, cận lý thuyết và giả thiết mô hình.

Không nên chỉ báo cáo thời gian trung bình của một số ít mẫu nhiễu rồi gọi đó là cận làm trơn. Một cận làm trơn là một phát biểu toán học về mọi tâm đầu vào hợp lệ, còn thí nghiệm chỉ khảo sát hữu hạn tâm và mẫu nhiễu.

## 16. Ví dụ diễn giải một kết quả làm trơn

Giả sử một định lý cho biết với một thuật toán cụ thể, trong mô hình nhiễu Gaussian có độ lệch chuẩn \(\sigma\), ta có:

\[
\sup_{\bar x\in\mathcal X_n}
\mathbb E_Z[T(\bar x+Z)]
\le C n^3\sigma^{-2},
\]

trên miền \(0<\sigma\le\sigma_0\), với \(C,\sigma_0\) không phụ thuộc \(n\) và tâm \(\bar x\).

Cách diễn giải:

- Tâm đầu vào được phép chọn theo trường hợp xấu nhất.
- Sau đó nhiễu Gaussian được thêm theo mô hình đã định nghĩa.
- Chi phí được lấy kỳ vọng theo nhiễu.
- Kỳ vọng đó bị chặn bởi một đa thức theo \(n\) và \(1/\sigma\).
- Cận là đồng đều theo tâm trong miền được định lý nêu.

Nếu \(\sigma\) là hằng số dương độc lập với \(n\), cận trên trở thành \(O(n^3)\) theo \(n\). Nếu \(\sigma\) giảm theo \(n\), ví dụ \(\sigma=n^{-1}\), cận trở thành \(O(n^5)\). Vì vậy không thể nói đơn giản “đa thức” mà bỏ qua cách mức nhiễu thay đổi.

Đây chỉ là ví dụ minh họa cách đọc công thức, không phải định lý về một thuật toán cụ thể. Khi sử dụng kết quả nghiên cứu, cần trích đúng định lý và các giả thiết đi kèm.

## 17. Bài tập tự kiểm tra

### Bài 1

Phân tích làm trơn khác phân tích trường hợp trung bình ở điểm nào?

**Đáp án:** Phân tích trung bình lấy kỳ vọng trên một phân phối đầu vào đã chọn. Phân tích làm trơn xét mọi tâm đầu vào, thêm nhiễu theo mô hình xác định, lấy kỳ vọng theo nhiễu rồi lấy trường hợp xấu nhất trên tâm.

### Bài 2

Trong công thức \(S(n,\sigma)=\sup_{\bar x}\mathbb E_Z[T(\bar x+Z)]\), vì sao supremum nằm bên ngoài kỳ vọng?

**Đáp án:** Tâm \(\bar x\) được chọn trước khi nhiễu được lấy mẫu. Ta tìm tâm có chi phí kỳ vọng lớn nhất. Đưa supremum vào trong kỳ vọng sẽ cho phép chọn tâm sau khi biết nhiễu, làm thay đổi mô hình.

### Bài 3

Với nhiễu Gaussian độc lập trên \(d\) tọa độ, mỗi tọa độ có phương sai \(\sigma^2\), hãy tính \(\mathbb E[\|Z\|_2^2]\).

**Đáp án:** \(\|Z\|_2^2=\sum_{i=1}^{d}Z_i^2\). Mỗi tọa độ có \(\mathbb E[Z_i^2]=\sigma^2\), nên tổng kỳ vọng là \(d\sigma^2\).

### Bài 4

Một thuật toán có chi phí \(n^2\) trong vùng đầu vào xấu có xác suất \(p\), và \(n\log n\) ngoài vùng đó. Hãy viết cận kỳ vọng theo \(p\).

**Đáp án:** \(\mathbb E[T]=p n^2+(1-p)n\log n=n\log n+p(n^2-n\log n)\).

### Bài 5

Nếu nhiễu liên tục làm xác suất xuất hiện đúng một cấu hình suy biến bằng 0, có thể kết luận thuật toán luôn chạy nhanh sau nhiễu không?

**Đáp án:** Không. Các cấu hình gần suy biến vẫn có thể có xác suất đáng kể và gây chi phí cao. Cần chặn xác suất của toàn bộ vùng gây chi phí lớn, không chỉ một điểm suy biến chính xác.

### Bài 6

Một kết quả chứng minh \(S(n,\sigma)=O(n^3/\sigma^2)\). Nếu \(\sigma=n^{-1}\), cận theo \(n\) là gì?

**Đáp án:** Thay \(\sigma^{-2}=n^2\), ta được \(O(n^5)\). Mức nhiễu giảm theo kích thước làm cận tăng.

## 18. Kết luận

Phân tích làm trơn kết hợp hai ý tưởng: giữ trường hợp xấu nhất ở tâm đầu vào và mô hình hóa những sai khác nhỏ bằng một phép nhiễu ngẫu nhiên. Đại lượng cần phân tích là chi phí kỳ vọng sau nhiễu, lấy supremum trên mọi tâm hợp lệ. Cách tiếp cận này giúp giải thích vì sao một thuật toán có cận xấu nhất lớn vẫn có thể hoạt động tốt sau những biến động nhỏ, đồng thời cho phép định lượng mức độ bảo đảm theo kích thước và cường độ nhiễu.

Một kết quả làm trơn chỉ đáng tin khi mô hình nhiễu, đơn vị, miền hợp lệ, số chiều và thứ tự lượng từ được nêu rõ. Nó không thay thế cận xấu nhất, không đồng nghĩa với phân tích trung bình và không tự bảo đảm tính ổn định của đầu ra. Khi kết hợp lập luận xác suất với đo thực nghiệm có kiểm soát, ta có thể đánh giá thuật toán sát hơn với dữ liệu có sai số hoặc biến động tự nhiên.
