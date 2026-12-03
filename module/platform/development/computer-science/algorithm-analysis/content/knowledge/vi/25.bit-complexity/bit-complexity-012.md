# Độ chính xác p như một tham số khi tính toán số học

Khi phân tích thuật toán số học, chỉ đếm số phép cộng, nhân hoặc chia là chưa đủ. Một phép toán trên số nguyên 8 bit thường rẻ hơn phép toán trên số nguyên hàng triệu bit; phép tính với độ chính xác 32 bit cũng có chi phí và sai số khác phép tính với độ chính xác 1.000 bit. Vì vậy, **độ chính xác \(p\)** cần được xem là một tham số đầu vào của bài toán, bên cạnh kích thước dữ liệu \(n\).

Độ chính xác ảnh hưởng đồng thời đến hai mặt:

- **Chi phí tính toán:** số bit cần xử lý trong mỗi phép toán, lượng bộ nhớ cho số trung gian và số bước lặp cần thiết.
- **Chất lượng kết quả:** sai số làm tròn, sai số tích lũy và khả năng phân biệt các giá trị gần nhau.

Một mô hình thường gặp là:

\[
T=T(n,p),\qquad S=S(n,p)
\]

trong đó \(n\) mô tả kích thước dữ liệu hoặc số phép toán, còn \(p\) là số bit độ chính xác. Khi yêu cầu sai số đầu ra giảm, \(p\) thường phải tăng; khi \(p\) tăng, chi phí của phép toán số học cũng tăng. Bài học này trình bày cách mô hình hóa mối quan hệ đó, phân tích chi phí theo bit và chọn \(p\) dựa trên sai số cho phép.

## 1. Vì sao độ chính xác là một tham số?

Xét hai yêu cầu tính toán:

1. Cộng một triệu số nguyên nhỏ, mỗi số vừa trong một từ máy.
2. Tính một hằng số toán học đến 10.000 chữ số thập phân.

Cả hai đều có thể được mô tả bằng một số lượng phép toán, nhưng yêu cầu thứ hai cần biểu diễn số với độ dài bit lớn hơn nhiều. Nếu coi mọi phép cộng và nhân đều có chi phí \(O(1)\), mô hình sẽ bỏ qua phần công việc chính của phép tính độ chính xác cao.

Ta cần phân biệt:

- \(n\): số phần tử, số bước lặp, số chữ số đầu vào hoặc kích thước cấu trúc dữ liệu.
- \(p\): số bit chính xác cần giữ trong các phép tính hoặc kết quả.
- \(L\): độ dài bit của dữ liệu đầu vào, nếu khác với độ chính xác kết quả.

Trong một số bài toán, \(p\) là tham số do người dùng yêu cầu, ví dụ cần \(p\) bit có nghĩa. Trong bài toán khác, \(p\) là độ chính xác làm việc mà thuật toán phải tự chọn để bảo đảm sai số đầu ra không vượt \(\varepsilon\).

## 2. Mô hình đếm phép toán và mô hình độ phức tạp bit

Trong mô hình số học (arithmetic-operation model), ta đếm số phép toán số học như cộng, nhân, chia và so sánh. Mô hình này hữu ích khi các toán hạng có kích thước cố định hoặc khi muốn tập trung vào cấu trúc thuật toán.

Trong mô hình độ phức tạp bit (bit-complexity model), chi phí của một phép toán phụ thuộc độ dài biểu diễn nhị phân của các toán hạng. Chẳng hạn, cộng hai số nguyên \(p\) bit cần xử lý các bit và bit nhớ; nhân hai số nguyên \(p\) bit phải kết hợp nhiều tích từng phần.

| Phép toán trên số nguyên tối đa \(p\) bit | Chi phí bit điển hình |
|---|---:|
| So sánh | \(O(p)\) |
| Cộng hoặc trừ | \(O(p)\) |
| Nhân kiểu phổ thông | \(O(p^2)\) |
| Nhân nhanh | \(M(p)\), với \(M(p)\) là chi phí nhân \(p\)-bit |
| Chia số nguyên | Thường \(O(M(p))\) với thuật toán chia nhanh phù hợp; cách cơ bản có thể lớn hơn |

Hàm \(M(p)\) giúp viết phân tích mà không gắn với một thuật toán nhân cụ thể. Với phép nhân kiểu phổ thông, \(M(p)=O(p^2)\). Các thuật toán nhanh hơn đạt bậc thấp hơn; một số thuật toán hiện đại đạt gần tuyến tính theo \(p\), bỏ qua các thừa số tăng chậm.

Nếu thuật toán thực hiện \(n\) phép nhân trên các toán hạng \(p\) bit, thời gian không đơn giản là \(O(n)\), mà có thể là:

\[
T(n,p)=O(nM(p))
\]

Nếu dùng phép nhân kiểu phổ thông:

\[
T(n,p)=O(np^2)
\]

Đây là khác biệt cốt lõi giữa đếm phép toán số học và đếm bit.

## 3. Độ chính xác p được hiểu như thế nào?

Trong bài học này, \(p\) thường chỉ số bit có nghĩa (significand precision) của số dấu phẩy động hoặc số bit phân số được giữ trong phép tính. Hai cách biểu diễn có quy ước hơi khác nhau, vì vậy phải nêu rõ mô hình trước khi dùng công thức sai số.

### Số dấu phẩy động

Một số dấu phẩy động thường có dạng:

\[
x=(-1)^s\times m\times 2^e
\]

trong đó \(s\) là bit dấu, \(m\) là phần định trị (significand) và \(e\) là số mũ. Độ chính xác \(p\) bit nói đến số bit được giữ trong phần định trị. Số mũ quyết định phạm vi giá trị có thể biểu diễn; tăng số bit định trị cải thiện độ phân giải tương đối, còn tăng số bit số mũ mở rộng phạm vi.

Độ chính xác và phạm vi là hai thuộc tính khác nhau. Một định dạng có thể giữ nhiều bit định trị nhưng vẫn tràn nếu số mũ không đủ lớn.

### Số dấu phẩy cố định

Với biểu diễn cố định có \(p\) bit sau dấu nhị phân, bước lượng tử là:

\[
\Delta=2^{-p}
\]

Nếu làm tròn đến giá trị gần nhất, sai số tuyệt đối của một lần lượng tử hóa thỏa:

\[
|\widehat x-x|\leq\frac{\Delta}{2}=2^{-(p+1)}
\]

Trong phần tiếp theo, khi dùng đơn vị làm tròn \(u=2^{-p}\), ta đang giả sử \(p\) là số bit định trị theo quy ước dấu phẩy động thông dụng. Nếu \(p\) là số bit phân số của số cố định, cần thay bằng cận sai số tuyệt đối theo \(\Delta\) ở trên.

## 4. Sai số tuyệt đối, sai số tương đối và ULP

Gọi \(x\) là giá trị chính xác và \(\widehat x\) là giá trị tính được.

Sai số tuyệt đối:

\[
e_{\mathrm{abs}}=|\widehat x-x|
\]

Sai số tương đối, khi \(x\ne0\):

\[
e_{\mathrm{rel}}=\frac{|\widehat x-x|}{|x|}
\]

Sai số tuyệt đối phù hợp khi cần giới hạn chênh lệch theo một đơn vị cố định. Sai số tương đối phù hợp khi cần kiểm soát tỷ lệ sai lệch so với độ lớn của kết quả.

ULP (unit in the last place) là khoảng cách giữa hai số biểu diễn liên tiếp ở vùng giá trị đang xét. Sai số đo theo ULP giúp mô tả độ chính xác của phép làm tròn ở cấp độ biểu diễn. ULP phụ thuộc số mũ; cùng một định dạng dấu phẩy động có khoảng cách giữa các số biểu diễn khác nhau ở các vùng độ lớn khác nhau.

Không nên dùng sai số tương đối khi kết quả chính xác bằng 0 hoặc rất gần 0 mà không có quy ước bổ sung. Trong trường hợp đó, sai số tuyệt đối thường có ý nghĩa hơn.

## 5. Mô hình làm tròn cho số dấu phẩy động

Với phép toán cơ bản \(\circ\in\{+,-,\times,/\}\), mô hình làm tròn chuẩn thường viết:

\[
\operatorname{fl}(a\circ b)=(a\circ b)(1+\delta),
\qquad |\delta|\leq u
\]

Trong đó \(u\) là unit roundoff. Với \(p\) bit định trị và làm tròn đến gần nhất, có thể lấy:

\[
u=2^{-p}
\]

Mô hình này giả định kết quả không bị tràn, không rơi vào vùng dưới chuẩn gây thay đổi cận, và phép toán được làm tròn đúng theo định dạng đang xét. Một số tài liệu dùng \(p\) để đếm bit phân số thay vì tổng bit định trị; khi đó biểu thức \(u\) có thể lệch một lũy thừa của 2. Điều quan trọng là nêu quy ước.

Mô hình cho thấy mỗi phép toán đưa vào một sai số tương đối nhỏ. Tuy nhiên, khi nhiều phép toán được nối tiếp, sai số có thể tích lũy hoặc bị khuếch đại bởi cấu trúc bài toán.

## 6. Chi phí của phép toán khi p tăng

Giả sử hai số nguyên có tối đa \(p\) bit.

### Cộng và trừ

Phép cộng xử lý từng vị trí bit và truyền bit nhớ:

\[
T_{\mathrm{add}}(p)=O(p)
\]

Phép trừ có chi phí cùng bậc.

### Nhân

Nhân kiểu phổ thông tạo các tích từng phần và cộng chúng:

\[
T_{\mathrm{mul}}(p)=O(p^2)
\]

Nếu dùng thuật toán nhân nhanh, ký hiệu tổng quát là:

\[
T_{\mathrm{mul}}(p)=M(p)
\]

### Chia

Chia số nguyên cần xác định thương và số dư. Thuật toán chia cơ bản có thể tốn \(O(p^2)\); các phương pháp chia nhanh dựa trên nhân nhanh có thể đạt \(O(M(p))\) hoặc cùng bậc với nhân trong những mô hình thích hợp.

### So sánh

So sánh hai số nguyên cùng độ dài có thể cần xét đến \(p\) bit:

\[
T_{\mathrm{cmp}}(p)=O(p)
\]

Vì thế, nếu một thuật toán số học dùng \(n\) phép cộng và \(n\) phép nhân trên số \(p\)-bit, cận thời gian bit có thể là:

\[
O(np+nM(p))
\]

Khi nhân đắt hơn cộng, thành phần \(nM(p)\) thường chi phối.

## 7. Sai số của một phép làm tròn và nhiều phép liên tiếp

Giả sử mỗi phép toán dấu phẩy động tuân theo mô hình:

\[
\operatorname{fl}(a\circ b)=(a\circ b)(1+\delta),
\quad|\delta|\leq u
\]

Sau nhiều phép toán, các hệ số \(1+\delta_i\) được nhân với nhau. Với \(k\) lần làm tròn, một cận thường dùng là:

\[
\prod_{i=1}^{k}(1+\delta_i)=1+\theta_k,
\qquad
|\theta_k|\leq\gamma_k
\]

trong đó:

\[
\gamma_k=\frac{ku}{1-ku},\qquad ku<1
\]

Khi \(ku\) nhỏ, \(\gamma_k\) xấp xỉ \(ku\). Điều này cho thấy nếu số bước tăng, có thể phải tăng độ chính xác \(p\) để giữ sai số tổng thể trong giới hạn.

Đây là một cận tổng quát, không phải dự đoán chính xác sai số của mọi phép tính. Dấu và cấu trúc sai số có thể triệt tiêu hoặc khuếch đại nhau; cận cụ thể cần dựa vào thuật toán.

## 8. Ví dụ: sai số khi cộng nhiều số

Xét tổng:

\[
s=\sum_{i=1}^{n}x_i
\]

Với phép cộng dấu phẩy động tuần tự và giả định không tràn hoặc hụt chuẩn, một cận sai số tuyệt đối tiêu biểu là:

\[
|\widehat s-s|
\leq\gamma_{n-1}\sum_{i=1}^{n}|x_i|
\]

với:

\[
\gamma_{n-1}
=\frac{(n-1)u}{1-(n-1)u}
\]

Nếu \(n u\) nhỏ, ta có xấp xỉ:

\[
|\widehat s-s|
\lesssim(n-1)u\sum_i|x_i|
\]

Nếu tất cả số hạng không âm và tổng không quá nhỏ, sai số tương đối có thể được kiểm soát tương đối tốt. Nếu các số hạng trái dấu và triệt tiêu mạnh, tổng \(s\) có thể rất nhỏ trong khi \(\sum_i|x_i|\) lớn; sai số tương đối khi đó có thể rất lớn.

### Ước lượng số bit cần dùng

Giả sử muốn sai số tuyệt đối không vượt \(\varepsilon\), và biết:

\[
\sum_i|x_i|\leq A
\]

Với \(nu\) nhỏ, điều kiện đủ gần đúng là:

\[
(n-1)2^{-p}A\leq\varepsilon
\]

Suy ra:

\[
\boxed{
p\geq\log_2\left(\frac{(n-1)A}{\varepsilon}\right)
}
\]

Trong triển khai thật, nên cộng thêm một số bit bảo vệ (guard bits) để xử lý các hằng số, sai số của những bước khác và sai khác giữa cận gần đúng với cận chính xác. Nếu tổng có triệt tiêu mạnh, cần phân tích điều kiện của bài toán thay vì chỉ dựa vào công thức này.

## 9. Triệt tiêu số học và điều kiện của bài toán

Triệt tiêu (cancellation) xảy ra khi trừ hai giá trị gần nhau. Ví dụ:

\[
a=1{,}000001,\qquad b=1{,}000000
\]

Hiệu chính xác là \(10^{-6}\). Nếu \(a\) và \(b\) đã bị làm tròn với sai số tuyệt đối lớn so với \(10^{-6}\), các bit có nghĩa của hiệu có thể bị mất.

Độ nhạy của bài toán được mô tả bằng số điều kiện (condition number). Với hàm một biến \(y=f(x)\), số điều kiện tương đối cục bộ thường được viết:

\[
\kappa_{\mathrm{rel}}(x)
=\left|\frac{x f'(x)}{f(x)}\right|
\]

Khi đầu vào bị nhiễu tương đối nhỏ \(\eta\), sai số tương đối của đầu ra ở bậc một có thể vào khoảng:

\[
\frac{|\Delta y|}{|y|}
\approx\kappa_{\mathrm{rel}}(x)\eta
\]

Số điều kiện lớn nghĩa là bài toán nhạy với nhiễu đầu vào. Tăng \(p\) có thể giảm sai số làm tròn, nhưng không thể biến một bài toán vốn rất nhạy thành bài toán ổn định tuyệt đối.

### Ví dụ tổng có triệt tiêu

Với:

\[
s=x_1+x_2+\cdots+x_n
\]

một số điều kiện tương đối tự nhiên là:

\[
\kappa_{\mathrm{sum}}
=\frac{\sum_i|x_i|}{|\sum_i x_i|}
\]

Nếu các số hạng gần triệt tiêu nhau, mẫu số nhỏ và \(\kappa_{\mathrm{sum}}\) lớn. Khi đó sai số tương đối của tổng có thể lớn ngay cả khi từng phép cộng có sai số tương đối rất nhỏ.

## 10. Điều kiện bài toán khác với độ ổn định thuật toán

Hai khái niệm này cần được phân biệt:

- **Conditioning:** mức độ nhạy vốn có của bài toán đối với nhiễu đầu vào.
- **Stability:** cách thuật toán khuếch đại hoặc kiểm soát sai số phát sinh trong quá trình tính.

Một bài toán có điều kiện tốt vẫn có thể được giải bằng thuật toán không ổn định. Ngược lại, một thuật toán ổn định không thể khắc phục hoàn toàn bài toán có điều kiện rất xấu.

Một thuật toán được gọi là ổn định lùi (backward stable) nếu kết quả tính được có thể xem như nghiệm chính xác của một bài toán hơi bị nhiễu ở đầu vào. Tính chất này thường hữu ích vì nó tách sai số do dữ liệu và độ nhạy bài toán khỏi sai số do cách triển khai.

Khi chọn \(p\), cần xét cả số điều kiện và độ ổn định. Nếu chỉ tăng số bit mà giữ nguyên một thuật toán số học không ổn định, kết quả có thể vẫn mất nhiều chữ số chính xác.

## 11. Chọn p từ yêu cầu sai số đầu ra

Giả sử yêu cầu đầu ra \(\widehat y\) phải thỏa sai số tuyệt đối:

\[
|\widehat y-y|\leq\varepsilon
\]

hoặc sai số tương đối:

\[
\frac{|\widehat y-y|}{|y|}\leq\varepsilon
\]

Quy trình chọn \(p\) nên gồm:

1. Xác định loại sai số cần kiểm soát: tuyệt đối, tương đối hay theo ULP.
2. Ước lượng sai số do biểu diễn đầu vào.
3. Phân tích số phép toán và cách sai số tích lũy.
4. Xét số điều kiện của bài toán.
5. Xét độ ổn định của thuật toán.
6. Chọn \(p\) đủ lớn và thêm guard bits.
7. Kiểm tra bằng cận sai số hoặc tính toán khoảng.

Nếu chỉ có một lần làm tròn số cố định với \(p\) bit phân số và làm tròn gần nhất, điều kiện:

\[
2^{-(p+1)}\leq\varepsilon
\]

cho:

\[
p\geq\log_2\frac1{2\varepsilon}
\]

Đây chỉ là trường hợp lượng tử hóa đơn lẻ. Với chuỗi phép toán, cần tính thêm sai số trung gian và khuếch đại do điều kiện.

## 12. Ví dụ: tính căn bậc hai bằng Newton

Cho \(a>0\), cần tính \(y=\sqrt a\). Phương pháp Newton dùng truy hồi:

\[
x_{k+1}=\frac12\left(x_k+\frac a{x_k}\right)
\]

Với giá trị khởi tạo dương phù hợp, sai số giảm nhanh khi \(x_k\) đã gần nghiệm. Trong vùng hội tụ bậc hai, số bit chính xác có thể tăng xấp xỉ gấp đôi sau mỗi vòng lặp.

Nếu mỗi vòng lặp dùng phép chia và các phép toán trên số \(p\)-bit, chi phí một vòng phụ thuộc chi phí số học:

\[
T_{\mathrm{iter}}(p)=O(M(p))
\]

trong mô hình có phép chia nhanh cùng bậc với phép nhân. Với nhân kiểu phổ thông, có thể dùng cận \(O(p^2)\) cho các phép toán chi phối.

Do số vòng lặp để đạt \(p\) bit chính xác thường là \(O(\log p)\) sau khi có một giá trị khởi đầu với độ chính xác cố định, một ước lượng đơn giản là:

\[
T(p)=O(M(p)\log p)
\]

Đây là ước lượng khi giữ độ chính xác \(p\) trong mọi vòng. Nếu tăng độ chính xác theo cấp số nhân (precision doubling), các vòng đầu làm việc ở độ chính xác thấp; dưới các giả định tăng trưởng thông thường của \(M(p)\), tổng chi phí có thể cùng bậc \(O(M(p))\) với vòng cuối, bỏ qua các hệ số và chi phí khởi tạo.

### Mã giả với tăng độ chính xác

    precision = initial_precision
    x = initial_approximation(a, precision)

    while precision < target_precision:
        precision = min(2 * precision, target_precision)
        x = round_to_precision(
            (x + a / x) / 2,
            precision
        )

    return x

Mã giả chỉ minh họa lịch tăng độ chính xác. Một cài đặt có bảo đảm cần kiểm tra điều kiện hội tụ, sai số làm tròn, giá trị khởi tạo, phép chia và trường hợp \(a\) gần biên biểu diễn. Có thể dùng số học khoảng để xác nhận kết quả nằm trong sai số yêu cầu.

## 13. Số học chính xác và sự tăng độ dài bit

Một cách tránh sai số làm tròn là dùng số học chính xác, chẳng hạn phân số:

\[
\frac ab+\frac cd=\frac{ad+bc}{bd}
\]

Tuy nhiên, số học chính xác không có nghĩa chi phí cố định. Nếu tử số và mẫu số có độ dài \(p\) bit, phép nhân chéo tạo các số có thể dài đến khoảng \(2p\) bit; sau nhiều phép toán, độ dài tử và mẫu có thể tăng đáng kể.

Ví dụ, tích của \(n\) số nguyên \(p\)-bit có thể có độ dài lên đến \(O(np)\) bit. Nếu không rút gọn phân số hoặc kiểm soát cấu trúc biểu thức, kích thước số trung gian có thể lớn hơn nhiều so với đầu vào ban đầu.

Vì vậy, phân tích bit-complexity phải theo dõi không chỉ số phép toán mà cả độ dài toán hạng ở từng bước. Một thuật toán có \(O(n)\) phép toán số học vẫn có thể có chi phí bit cao nếu các số trung gian ngày càng dài.

## 14. Tính tổng nhiều số với độ chính xác thích nghi

Giả sử cần tính tổng \(n\) số và yêu cầu sai số tuyệt đối \(\varepsilon\). Một cách đơn giản là chọn \(p\) đủ lớn từ cận tích lũy ở phần trước. Nhưng nếu cận bảo thủ hoặc độ lớn các số hạng khác nhau nhiều, ta có thể dùng chiến lược thích nghi:

1. Bắt đầu với \(p_0\) bit.
2. Tính tổng và một cận sai số.
3. Nếu cận sai số nhỏ hơn \(\varepsilon\), dừng.
4. Nếu chưa đạt, tăng \(p\), chẳng hạn gấp đôi.
5. Tính lại hoặc tiếp tục với trạng thái được bảo đảm hợp lệ.

Một phương pháp chắc chắn hơn là dùng số học khoảng. Mỗi giá trị được biểu diễn bằng đoạn \([L,U]\) chứa giá trị chính xác; phép toán làm tròn hướng ra ngoài để đoạn kết quả vẫn bao chứa nghiệm. Khi độ rộng đoạn không vượt ngưỡng yêu cầu, ta có chứng nhận sai số.

Ưu điểm của tăng độ chính xác thích nghi là tránh dùng \(p\) rất lớn cho mọi trường hợp. Nhược điểm là có thể phải tính lại nhiều lần và chi phí của mỗi lần tăng độ chính xác phải được tính vào tổng thời gian.

## 15. Số chữ số thập phân và số bit

Yêu cầu \(d\) chữ số thập phân có nghĩa thường cần khoảng:

\[
p\approx d\log_2 10
\]

vì:

\[
\log_2 10\approx3{,}32193
\]

Do đó, 100 chữ số thập phân cần khoảng 333 bit có nghĩa, chưa tính bit bảo vệ và sai số của thuật toán.

Ngược lại, \(p\) bit nhị phân có nghĩa tương đương khoảng:

\[
d\approx p\log_{10}2
\approx0{,}30103p
\]

chữ số thập phân. Đây là phép quy đổi độ phân giải, không tự động bảo đảm có đúng \(d\) chữ số thập phân chính xác ở đầu ra; còn cần xét sai số thuật toán và cách làm tròn cuối cùng.

## 16. Tác động của p đến bộ nhớ

Một số nguyên hoặc phần định trị có \(p\) bit cần \(O(p)\) bit lưu trữ. Nếu thuật toán giữ \(n\) giá trị độ chính xác \(p\), bộ nhớ cho các giá trị đó là:

\[
S(n,p)=O(np)\text{ bit}
\]

Nếu còn giữ các ma trận, bảng hoặc nhiều trạng thái trung gian, cần nhân số lượng phần tử với độ dài bit tương ứng. Với số học chính xác, độ dài các phần tử có thể thay đổi theo từng bước, nên phải phân tích tổng độ dài biểu diễn chứ không chỉ số lượng phần tử.

Tăng \(p\) có thể làm tăng:

- Dung lượng mỗi số.
- Chi phí sao chép và di chuyển dữ liệu.
- Số cache line hoặc trang nhớ cần truy cập.
- Chi phí truyền dữ liệu giữa các worker.
- Số bit phải ghi ra tệp hoặc gửi qua mạng.

Vì vậy, độ chính xác có thể ảnh hưởng cả chi phí CPU, bộ nhớ và I/O.

## 17. Độ chính xác trong tính toán ma trận

Xét phép nhân ma trận \(C=AB\), trong đó \(A\) có kích thước \(m\times k\), \(B\) có kích thước \(k\times n\). Theo mô hình số học, số phép nhân và cộng là:

\[
O(mkn)
\]

Nếu mỗi phần tử có \(p\) bit và phép nhân có chi phí \(M(p)\), một mô hình bit đơn giản là:

\[
T(m,k,n,p)=O(mkn\,M(p))
\]

Đây là cận thô cho số học chính xác hoặc phép toán độ dài \(p\)-bit. Với dấu phẩy động phần cứng có độ chính xác cố định, mô hình thời gian thực có thể khác; tuy nhiên, \(p\) vẫn ảnh hưởng sai số số học.

Trong mỗi phần tử kết quả, ta cộng \(k\) tích. Sai số có thể tích lũy theo \(k\), và điều kiện của ma trận có thể khuếch đại sai số khi giải hệ phương trình. Vì thế, chọn \(p\) cần xét kích thước phép tính, sai số cho phép và số điều kiện của bài toán, chứ không chỉ số phép nhân.

## 18. Độ chính xác trong tính toán song song

Khi chia một tổng thành nhiều phần và cộng kết quả theo cây, thứ tự cộng thay đổi. Do phép cộng dấu phẩy động không kết hợp chính xác:

\[
(a+b)+c\ne a+(b+c)
\]

trong một số trường hợp sau khi làm tròn. Hai cách phân chia công việc có thể cho kết quả hơi khác nhau dù dùng cùng \(p\).

Tăng \(p\) thường giảm sai số làm tròn, nhưng để kết quả có thể tái lập giữa các lần chạy, còn cần kiểm soát thứ tự giảm tổng (reduction order), cách gom nhóm, chế độ làm tròn và phần cứng. Nếu cần tính xác định (deterministic), có thể cố định cây giảm tổng hoặc dùng thuật toán cộng bù phù hợp.

Khi phân tích hiệu năng song song, cần tính thêm chi phí xử lý số \(p\)-bit và truyền các giá trị lớn. Không thể giả định phép cộng trên số hàng nghìn bit có chi phí như phép cộng số dấu phẩy động phần cứng.

## 19. Cận thời gian theo n và p

Một thuật toán có \(O(n)\) phép toán số học không nhất thiết có \(O(n)\) thời gian bit. Ví dụ:

| Công việc | Mô hình phép toán | Mô hình bit |
|---|---:|---:|
| Cộng \(n\) số \(p\)-bit | \(O(n)\) phép cộng | \(O(np)\) |
| Nhân hai số \(p\)-bit | \(O(1)\) phép nhân | \(O(M(p))\) |
| Nhân \(n\) cặp số \(p\)-bit | \(O(n)\) phép nhân | \(O(nM(p))\) |
| So sánh \(n\) cặp số \(p\)-bit | \(O(n)\) phép so sánh | \(O(np)\) |

Nếu thuật toán dùng nhiều độ dài toán hạng khác nhau \(p_1,p_2,\ldots\), nên viết tổng:

\[
T_{\mathrm{bit}}=\sum_i T_{\mathrm{op}}(p_i)
\]

thay vì giả sử mọi toán hạng đều có cùng độ dài. Cách này đặc biệt quan trọng trong thuật toán Euclid, phân số liên tục, tính lũy thừa và các thuật toán số học chính xác.

## 20. Những lỗi thường gặp

**Coi mọi phép toán số học là \(O(1)\).** Điều này bỏ qua chi phí xử lý các toán hạng dài \(p\) bit.

**Nhầm số bit định trị với số bit phân số.** Hai quy ước cho công thức sai số khác nhau; phải nêu rõ cách đếm \(p\).

**Chỉ tăng p mà không xét số mũ.** Độ chính xác cao không ngăn tràn hoặc hụt chuẩn nếu phạm vi biểu diễn không đủ.

**Đồng nhất sai số tuyệt đối và tương đối.** Kết quả gần 0 có thể có sai số tương đối lớn dù sai số tuyệt đối nhỏ.

**Bỏ qua sai số tích lũy.** Nhiều phép toán có thể cộng dồn sai số; cần xét số bước và cấu trúc thuật toán.

**Nhầm conditioning với stability.** Bài toán nhạy và thuật toán không ổn định là hai nguồn vấn đề khác nhau.

**Cho rằng số học chính xác không có chi phí.** Tử số, mẫu số và số trung gian có thể tăng độ dài bit.

**Dùng cận gần đúng như chứng nhận.** Công thức xấp xỉ với \(nu\) nhỏ cần được thay bằng cận chính xác hoặc kiểm tra khoảng khi yêu cầu bảo đảm nghiêm ngặt.

**Không tính chi phí tính lại khi tăng p.** Precision doubling có thể cần lặp lại phép tính; tổng các vòng phải được tính vào thời gian.

**Bỏ qua thứ tự cộng trong tính toán song song.** Các cách gom nhóm khác nhau có thể tạo sai số và kết quả khác nhau.

## 21. Quy trình phân tích và chọn độ chính xác

1. **Xác định đầu vào:** kích thước dữ liệu \(n\), độ dài bit đầu vào \(L\), phạm vi giá trị và số phép toán.
2. **Xác định yêu cầu đầu ra:** sai số tuyệt đối, sai số tương đối, số chữ số có nghĩa hoặc chứng nhận khoảng.
3. **Chọn biểu diễn:** số nguyên chính xác, phân số, fixed-point hay floating-point.
4. **Nêu quy ước p:** bit định trị, bit phân số hoặc tổng độ dài biểu diễn.
5. **Lập mô hình chi phí:** dùng \(O(p)\), \(M(p)\) hoặc chi phí phép chia phù hợp cho từng thao tác.
6. **Theo dõi độ dài trung gian:** số bit của tử, mẫu, tích, tổng và phần định trị qua từng bước.
7. **Phân tích sai số:** làm tròn từng bước, sai số tích lũy, triệt tiêu và điều kiện bài toán.
8. **Đánh giá độ ổn định:** kiểm tra thuật toán có khuếch đại sai số quá mức không.
9. **Chọn p và guard bits:** bảo đảm cận sai số nằm trong ngân sách; nếu chưa biết trước, dùng tăng độ chính xác thích nghi.
10. **Kiểm tra tràn và hụt chuẩn:** xem phạm vi số mũ hoặc miền số nguyên có đủ không.
11. **Đo và xác nhận:** so sánh với độ chính xác cao hơn, dùng số học khoảng hoặc cận sai số đã chứng minh.
12. **Báo cáo hai tham số:** nêu riêng ảnh hưởng của \(n\) và \(p\) lên thời gian, bộ nhớ và độ chính xác.

## 22. Bài tập tự kiểm tra

**Bài 1.** Cộng hai số nguyên \(p\)-bit bằng thuật toán cộng nhị phân cơ bản cần bao nhiêu thời gian bit?

Đáp án: \(O(p)\), vì thuật toán xử lý các vị trí bit và bit nhớ.

**Bài 2.** Nhân \(n\) cặp số \(p\)-bit bằng phép nhân kiểu phổ thông có cận thời gian bit nào?

Đáp án:

\[
O(np^2)
\]

vì mỗi phép nhân tốn \(O(p^2)\) và có \(n\) phép nhân.

**Bài 3.** Với \(p\) bit phân số fixed-point và làm tròn gần nhất, sai số tuyệt đối tối đa của một lần lượng tử hóa là bao nhiêu?

Đáp án:

\[
2^{-(p+1)}
\]

**Bài 4.** Nếu có \(n\) phép cộng tuần tự dấu phẩy động, cận \(\gamma_{n-1}\) là gì?

Đáp án:

\[
\gamma_{n-1}
=\frac{(n-1)u}{1-(n-1)u}
\]

với điều kiện \((n-1)u<1\).

**Bài 5.** Vì sao tăng p không nhất thiết khắc phục được sai số của một bài toán có điều kiện rất xấu?

Đáp án: Số điều kiện mô tả độ nhạy vốn có của đầu ra với nhiễu đầu vào. Tăng \(p\) giảm sai số làm tròn nhưng không loại bỏ sự khuếch đại nhiễu do bản chất bài toán.

**Bài 6.** Cần khoảng bao nhiêu bit có nghĩa để biểu diễn 100 chữ số thập phân?

Đáp án:

\[
100\log_2 10\approx332{,}2
\]

Tức khoảng 333 bit, chưa tính guard bits và sai số thuật toán.

**Bài 7.** Một thuật toán có \(O(n)\) phép nhân. Có thể kết luận thời gian bit là \(O(n)\) không?

Đáp án: Không. Nếu các toán hạng có \(p\) bit, cận có dạng \(O(nM(p))\); với phép nhân phổ thông là \(O(np^2)\).

## 23. Kết luận

Độ chính xác \(p\) là một tham số quan trọng trong phân tích thuật toán số học. Nó ảnh hưởng chi phí của từng phép toán, bộ nhớ cho số trung gian và sai số làm tròn của kết quả. Mô hình phép toán số học đếm số phép cộng hoặc nhân, còn mô hình bit phải tính độ dài toán hạng; vì vậy, một thuật toán có \(O(n)\) phép toán có thể cần \(O(np)\) hoặc \(O(nM(p))\) thời gian bit.

Chọn \(p\) không chỉ là chọn số chữ số mong muốn. Cần xét loại sai số, số phép toán, sai số tích lũy, điều kiện bài toán, độ ổn định thuật toán, phạm vi biểu diễn và độ dài số trung gian. Với phép tính lặp, tăng độ chính xác thích nghi hoặc số học khoảng có thể giúp đạt yêu cầu mà không phải dùng độ chính xác cao nhất ngay từ đầu. Một phân tích đầy đủ cần báo cáo riêng kích thước đầu vào \(n\), độ chính xác \(p\), thời gian bit, bộ nhớ và bảo đảm sai số.
