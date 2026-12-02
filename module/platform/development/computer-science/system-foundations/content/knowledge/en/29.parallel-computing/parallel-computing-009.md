# Tính xác định, sai số dấu phẩy động và thứ tự tính toán song song

## Vì sao cùng một phép tính có thể cho kết quả khác nhau?

Một chương trình song song chia công việc thành nhiều phần để nhiều lõi CPU hoặc GPU xử lý cùng lúc. Các phần thường hoàn thành theo thứ tự phụ thuộc vào lịch của hệ điều hành, tải hệ thống, số luồng, cấu trúc dữ liệu và cách runtime điều phối. Nếu các phần cùng cập nhật một kết quả, thứ tự kết hợp các giá trị có thể thay đổi giữa các lần chạy.

Với số nguyên trong phạm vi không tràn, phép cộng có tính kết hợp và giao hoán theo số học thông thường. Nhưng số dấu phẩy động có độ chính xác hữu hạn. Mỗi phép toán có thể phải làm tròn, vì vậy:

\[
(a+b)+c \ne a+(b+c)
\]

trong một số trường hợp. Khi một phép reduction được chia thành các phần rồi ghép theo cây song song, thứ tự phép cộng có thể khác với vòng lặp tuần tự. Kết quả có thể lệch vài bit, dù mọi luồng đều thực hiện đúng phần việc của mình.

Điều này ảnh hưởng trực tiếp tới tính đúng đắn và độ tin cậy của hệ thống. Một mô phỏng vật lý có thể đi theo quỹ đạo khác sau nhiều bước; một phép tổng hợp dữ liệu có thể thay đổi ở các bit cuối; một bài kiểm thử hồi quy có thể thất bại nếu đòi hỏi kết quả giống từng bit; hoặc một thuật toán tối ưu có thể đi tới nhánh quyết định khác khi giá trị nằm gần ngưỡng.

Bài học này giải thích vì sao kết quả song song có thể không xác định theo từng bit, cách IEEE 754 biểu diễn và làm tròn số, các nguồn gây sai khác ngoài thứ tự cộng, và cách thiết kế reduction cân bằng giữa độ chính xác, tính tái lập và hiệu năng.

## 1. Các mức độ của tính xác định

Từ “deterministic” thường được dùng cho nhiều cam kết khác nhau. Cần nói rõ chương trình đang cần mức nào.

| Mức cam kết | Ý nghĩa | Ví dụ kiểm tra |
|---|---|---|
| Cùng ngữ nghĩa | Các lần chạy đáp ứng cùng đặc tả và sai số cho phép | Kết quả nằm trong tolerance |
| Tái lập số học | Kết quả ổn định trong một môi trường đã xác định | Cùng input, binary, phần cứng và cấu hình cho cùng kết quả |
| Bitwise reproducibility | Chuỗi bit đầu ra giống hệt | So sánh bit hoặc hash của output |
| Tái lập xuyên môi trường | Kết quả giống giữa kiến trúc, compiler, số luồng hoặc số node khác nhau | Chạy trên CPU/GPU và cluster khác nhau |
| Tái lập thống kê | Phân phối, kỳ vọng hoặc khoảng tin cậy phù hợp, dù từng mẫu khác | So sánh phân phối và confidence interval |

Một thuật toán có thể đúng theo sai số cho phép nhưng không bitwise reproducible. Ngược lại, một chương trình có thể luôn trả về đúng một chuỗi bit nhưng chuỗi đó vẫn sai về mặt số học do thuật toán mất ổn định hoặc dữ liệu đầu vào đã bị hiểu sai.

**Tính xác định của lịch thực thi** và **tính xác định của kết quả số học** là hai vấn đề liên quan nhưng khác nhau. Ép các thread chạy theo một lịch cố định có thể giúp tái lập thứ tự cập nhật. Tuy nhiên, nếu compiler thay đổi cách vector hóa hoặc CPU dùng FMA, kết quả vẫn có thể khác giữa các môi trường.

### Tính xác định trong một lần chạy song song

Một chương trình có race condition dữ liệu có thể cho kết quả phụ thuộc vào interleaving. Ví dụ, nhiều thread cùng ghi vào một biến không có đồng bộ có thể gây data race; trong C/C++, data race trên đối tượng không atomic là hành vi không xác định theo mô hình bộ nhớ của ngôn ngữ. Khi đó, không thể giải thích sai khác chỉ bằng việc “số thực làm tròn khác nhau”.

Ngược lại, một reduction được đồng bộ đúng vẫn có thể cho các kết quả dấu phẩy động khác nhau giữa các lần chạy nếu runtime kết hợp các phần tử theo thứ tự không cố định. Đây là khác biệt số học có thể xảy ra dù chương trình không có data race.

Cần phân biệt:

- **Data race:** truy cập xung đột không được đồng bộ theo mô hình bộ nhớ; có thể làm chương trình sai hoàn toàn.
- **Nondeterministic reduction order:** các phép toán hợp lệ được thực hiện theo nhiều cây kết hợp khác nhau; kết quả số thực có thể khác ở bit cuối.
- **Unstable numerical algorithm:** sai số đầu vào nhỏ có thể bị khuếch đại mạnh bởi bài toán hoặc phương pháp tính.
- **Nondeterministic input:** thứ tự dữ liệu đầu vào vốn thay đổi, chẳng hạn thứ tự bản ghi từ nhiều nguồn hoặc thứ tự thông điệp phân tán.

Phân loại đúng nguyên nhân giúp chọn cách sửa. Lock không sửa được một thuật toán số học kém ổn định; Kahan summation không sửa được data race; và fixed reduction tree không thể bù cho dữ liệu đầu vào thay đổi.

## 2. Số dấu phẩy động được biểu diễn và làm tròn như thế nào?

### Biểu diễn nhị phân chuẩn hóa

Máy tính không lưu hầu hết số thực như một giá trị toán học chính xác. Với số chuẩn hóa theo IEEE 754, dạng biểu diễn khái niệm là:

\[
(-1)^s \times 1.f \times 2^e
\]

Trong đó:

- \(s\) là bit dấu.
- \(f\) là phần phân số của significand.
- \(e\) là số mũ đã điều chỉnh bias trong định dạng lưu trữ.

Với định dạng binary32 (float), phần lưu trữ có 1 bit dấu, 8 bit exponent và 23 bit fraction; significand có độ chính xác 24 bit đối với số chuẩn hóa vì có bit 1 ẩn. Với binary64 (double), có 1 bit dấu, 11 bit exponent và 52 bit fraction; độ chính xác hiệu dụng là 53 bit.

| Định dạng | Tổng bit | Precision của significand | Machine epsilon quanh 1 |
|---|---:|---:|---:|
| IEEE 754 binary32 | 32 | 24 bit | \(2^{-23}\) |
| IEEE 754 binary64 | 64 | 53 bit | \(2^{-52}\) |

Machine epsilon ở đây là khoảng cách giữa 1 và số dấu phẩy động kế tiếp lớn hơn 1 trong định dạng tương ứng. Với làm tròn gần nhất, unit roundoff thường được ký hiệu \(u\), bằng một nửa machine epsilon: \(u=2^{-24}\) cho binary32 và \(u=2^{-53}\) cho binary64.

### Vì sao 0,1 không biểu diễn chính xác bằng nhị phân?

Một phân số chỉ có biểu diễn nhị phân hữu hạn nếu sau khi rút gọn, mẫu số là lũy thừa của 2. \(1/10\) có thừa số 5 trong mẫu nên biểu diễn nhị phân lặp vô hạn. Máy tính phải lưu giá trị gần nhất có thể trong số bit cho phép.

~~~python
x = 0.1
print(format(x, ".17g"))
print(0.1 + 0.2 == 0.3)
~~~

Một kết quả thường gặp là **0.10000000000000001** khi hiển thị đủ 17 chữ số có nghĩa và phép so sánh cuối cho **False**. Đây không phải lỗi của phép cộng; nó là hệ quả của việc các số thập phân đã được làm tròn khi chuyển sang binary64.

Vì vậy, so sánh số thực thường cần tolerance hoặc một tiêu chí theo miền bài toán. Tuy nhiên, tolerance phải được chọn có căn cứ; dùng một hằng số quá rộng có thể che giấu lỗi thật, còn tolerance quá chặt có thể khiến kiểm thử thất bại vì sai khác vô hại ở vài ULP.

### Mỗi phép toán có thể tạo ra một lần làm tròn

Khi thực hiện phép cộng, nhân hoặc chia, kết quả toán học có thể không nằm đúng trên một giá trị biểu diễn được. Phần cứng hoặc thư viện sẽ làm tròn về một giá trị khả biểu diễn theo rounding mode hiện hành.

Với mô hình phân tích sai số đơn giản, khi không xảy ra overflow/underflow và các điều kiện chuẩn được đáp ứng, ta có thể viết:

\[
\operatorname{fl}(a \circ b)=(a \circ b)(1+\delta), \quad |\delta|\le u
\]

Trong đó \(\circ\) là một phép toán, \(\operatorname{fl}\) là kết quả sau làm tròn và \(u\) là unit roundoff. Đây là mô hình gần đúng hữu ích cho phân tích; nó không thay thế việc xem xét các trường hợp đặc biệt như subnormal, NaN, vô cực hoặc chế độ làm tròn khác.

Lỗi làm tròn thường nhỏ ở một phép toán. Nhưng một thuật toán có hàng triệu phép toán có thể tích lũy sai số, hoặc khuếch đại sai số do phép trừ hai số gần nhau.

### Rounding mode

IEEE 754 định nghĩa nhiều cách làm tròn. Chế độ thường gặp nhất là round to nearest, ties to even: chọn giá trị gần nhất; nếu nằm chính giữa hai giá trị biểu diễn được, chọn giá trị có bit cuối của significand chẵn.

Các chế độ khác gồm làm tròn về 0, về \(+\infty\) hoặc về \(-\infty\). Nếu chương trình thay đổi rounding mode, kết quả số học có thể thay đổi. Một số compiler tối ưu theo giả định rounding mode mặc định trừ khi được yêu cầu tôn trọng floating-point environment.

Trong phần lớn ứng dụng, không nên thay rounding mode toàn cục một cách tùy tiện trong các thread. Nếu thật sự cần chế độ khác, phải xác định rõ phạm vi, API, compiler flags và cách khôi phục môi trường số học.

## 3. Phép cộng dấu phẩy động không có tính kết hợp

### Một ví dụ cho thấy thứ tự làm thay đổi kết quả

Xét binary64 với ba giá trị:

\[
a=10^{16},\quad b=-10^{16},\quad c=1
\]

Nếu tính theo thứ tự:

\[
(a+b)+c = 0+1=1
\]

Nếu tính:

\[
a+(b+c)
\]

thì \(b+c\) có thể được làm tròn thành \(-10^{16}\), vì chênh lệch 1 quá nhỏ so với ULP ở độ lớn \(10^{16}\). Khi đó:

\[
a+(b+c)=10^{16}+(-10^{16})=0
\]

Hai cách nhóm cùng ba giá trị cho ra 1 và 0.

~~~python
a = 1e16
b = -1e16
c = 1.0

print((a + b) + c)  # 1.0
print(a + (b + c))  # 0.0
~~~

Về số học thực, hai biểu thức bằng nhau. Trên số dấu phẩy động hữu hạn, từng phép cộng được làm tròn riêng nên hai cây tính toán có thể khác kết quả.

### Vì sao parallel reduction thay đổi cây cộng?

Một phép tổng tuần tự có dạng:

\[
s_0=0,\quad s_{i+1}=\operatorname{fl}(s_i+x_i)
\]

Một reduction song song có thể chia dữ liệu thành các khối, tính tổng cục bộ rồi ghép các tổng:

\[
S=\operatorname{fl}(\operatorname{fl}(S_0+S_1)+\operatorname{fl}(S_2+S_3))
\]

Một runtime khác có thể ghép \((S_0+S_2)+(S_1+S_3)\), hoặc dùng nhiều tầng reduction. Các cây này tương đương về đại số thực nhưng không nhất thiết tương đương về dấu phẩy động.

~~~mermaid
flowchart TD
    A[Input x0 ... x7] --> B[Chia thành các block]
    B --> C0[Block 0: tổng x0..x3]
    B --> C1[Block 1: tổng x4..x7]
    C0 --> D[Ghép các partial sum]
    C1 --> D
    D --> E[Kết quả đã làm tròn]
~~~

Thứ tự kết hợp có thể bị ảnh hưởng bởi:

- Số thread hoặc số block.
- Scheduler và thời điểm mỗi block hoàn tất.
- Cách runtime chọn cây reduction.
- Kích thước chunk và cách phân vùng dữ liệu.
- Cách compiler vector hóa vòng lặp.
- Cách thư viện đa luồng hoặc phân tán triển khai collective.

### Ví dụ OpenMP reduction

~~~cpp
double sum = 0.0;

#pragma omp parallel for reduction(+:sum)
for (long long i = 0; i < n; ++i) {
    sum += values[i];
}
~~~

OpenMP bảo đảm reduction được thực hiện theo ngữ nghĩa của directive, nhưng chương trình không nên giả định một thứ tự kết hợp dấu phẩy động duy nhất giữa mọi runtime, số thread hoặc cách triển khai. Với số nguyên không tràn, thay đổi cây cộng thường không ảnh hưởng giá trị; với double, kết quả có thể khác ở các bit thấp.

Không nên kết luận rằng mọi reduction cộng đều thay đổi ở mỗi lần chạy. Một runtime cụ thể có thể dùng cùng cây trong các lần chạy lặp lại. Điều cần hiểu là thứ tự ấy không nhất thiết được cố định xuyên cấu hình hoặc môi trường nếu đặc tả không cam kết.

### Atomic add có làm phép tổng xác định không?

Atomic add loại bỏ lost update khi nhiều thread cùng cộng vào một biến atomic. Nhưng atomic không mặc nhiên cố định thứ tự mà các thread giành quyền cập nhật. Nếu mỗi thread cộng một giá trị dấu phẩy động, thứ tự tuyến tính hóa có thể khác giữa các lần chạy.

Do đó, atomic bảo vệ tính toàn vẹn của thao tác cập nhật, nhưng không tự tạo ra bitwise reproducibility. Để có thứ tự xác định, cần kiểm soát cách thu thập partial result và cách kết hợp chúng.

## 4. Các nguồn sai khác ngoài thứ tự cộng

Thứ tự reduction là nguồn phổ biến, nhưng không phải nguồn duy nhất. Hai chương trình có cùng dữ liệu và công thức vẫn có thể cho kết quả khác vì môi trường thực thi.

### Fused multiply-add (FMA)

FMA tính \(a\times b+c\) với một lần làm tròn cuối, thay vì làm tròn tích \(a\times b\) rồi làm tròn tiếp phép cộng. Một lần làm tròn thường chính xác hơn, nhưng kết quả có thể khác với cách thực hiện hai phép toán riêng.

~~~c
double y1 = a * b + c;       /* Có thể được compiler gộp thành FMA */
double y2 = fma(a, b, c);    /* Yêu cầu fused operation */
~~~

Nếu thuật toán cần bitwise reproducibility, phải xác định có cho phép contraction thành FMA hay không, và bảo đảm cách biên dịch nhất quán. Tắt FMA không phải lúc nào cũng làm kết quả “đúng hơn”; nó chỉ làm thay đổi quy tắc tính.

### Compiler reassociation và fast-math

Compiler có thể vector hóa, thay đổi thứ tự biểu thức hoặc dùng giả định về NaN, vô cực và signed zero để tối ưu. Các tùy chọn như **-ffast-math** (tên và hiệu lực cụ thể tùy compiler) cho phép một số phép biến đổi không bảo toàn kết quả IEEE 754 nghiêm ngặt.

Ví dụ, compiler có thể biến:

\[
(a+b)+c
\]

thành:

\[
a+(b+c)
\]

nếu được phép giả định phép cộng có tính kết hợp. Điều này có thể tăng hiệu năng, nhưng làm thay đổi kết quả.

Khi cần tái lập, cần ghi nhận compiler, version, flags, target architecture và các tùy chọn liên quan đến FMA, reassociation, flush-to-zero và floating-point environment. Không nên chỉ ghi lại mã nguồn rồi giả định binary khác sẽ tính giống hệt.

### Precision trung gian và kiến trúc

Một số kiến trúc hoặc chế độ thực thi có thể dùng precision trung gian khác với kiểu dữ liệu lưu trữ. Ví dụ, một biểu thức có thể được giữ trong thanh ghi precision rộng hơn trước khi ghi về binary64. Khi thay đổi cách tối ưu, register allocation hoặc điểm lưu xuống bộ nhớ, điểm làm tròn có thể thay đổi.

GPU và CPU cũng có thể khác về hỗ trợ định dạng, throughput, thư viện toán học và cách triển khai phép toán. Không thể suy ra bitwise equality chỉ từ việc cả hai cùng dùng kiểu float hoặc double.

### Subnormal, overflow, underflow và flush-to-zero

- **Overflow:** kết quả vượt miền biểu diễn hữu hạn, thường trở thành vô cực theo rounding mode và định dạng.
- **Underflow:** kết quả quá nhỏ; có thể trở thành subnormal hoặc 0, tùy giá trị và chế độ hỗ trợ.
- **Subnormal:** số rất nhỏ được biểu diễn với độ chính xác giảm dần, giúp chuyển tiếp dần về 0.
- **Flush-to-zero (FTZ):** một số môi trường có thể chuyển kết quả subnormal thành 0 để tăng tốc.
- **Denormals-are-zero (DAZ):** một số môi trường xử lý toán hạng subnormal như 0.

Nếu một nền tảng bật FTZ/DAZ còn nền tảng khác không bật, kết quả có thể khác đáng kể trong thuật toán nhạy với giá trị rất nhỏ.

### NaN, vô cực và signed zero

IEEE 754 có \(+0\) và \(-0\), các giá trị \(+\infty\), \(-\infty\) và NaN (Not a Number). Chúng có quy tắc riêng:

- \(+0\) và \(-0\) so sánh bằng nhau trong phép bằng, nhưng có thể khác khi lấy nghịch đảo hoặc kiểm tra bit.
- \(+\infty + (-\infty)\) tạo NaN.
- Phép toán với NaN thường lan truyền NaN, nhưng payload hoặc cách chọn NaN có thể phụ thuộc phép toán và phần cứng.
- Min/max có thể có quy tắc riêng với NaN và signed zero tùy API.

Nếu reduction chứa giá trị đặc biệt, không chỉ vài bit cuối mà cả phân loại kết quả có thể khác. Cần định nghĩa chính sách: từ chối dữ liệu NaN, lan truyền NaN, bỏ qua NaN hay gắn cờ lỗi.

### Thư viện toán học và môi trường chạy

Các hàm sin, cos, exp, log, sqrt có thể dùng thuật toán và thư viện khác nhau. IEEE 754 quy định nhiều hành vi số học cơ bản, nhưng không bảo đảm mọi thư viện toán học trên mọi nền tảng trả cùng bit cho tất cả hàm siêu việt.

Ngoài ra, thứ tự duyệt hash map, thứ tự message arrival, số rank MPI, cách chia batch và dữ liệu đọc từ thiết bị cũng có thể thay đổi đầu vào thực tế. Muốn kết quả tái lập, phải kiểm soát cả dữ liệu và môi trường, không chỉ phép cộng cuối cùng.

## 5. Hiểu và đo sai số số học

### Sai số tuyệt đối và sai số tương đối

Giả sử giá trị tham chiếu là \(x\), còn kết quả tính được là \(\hat{x}\).

Sai số tuyệt đối:

\[
E_{\mathrm{abs}}=|\hat{x}-x|
\]

Sai số tương đối khi \(x\ne0\):

\[
E_{\mathrm{rel}}=\frac{|\hat{x}-x|}{|x|}
\]

Sai số tuyệt đối cho biết độ lệch theo đơn vị của đại lượng. Sai số tương đối cho biết độ lệch so với độ lớn của giá trị tham chiếu. Khi giá trị thật gần 0, sai số tương đối có thể rất lớn hoặc không có ý nghĩa; khi đó nên dùng tolerance hỗn hợp:

\[
|\hat{x}-x|\le \mathrm{atol}+\mathrm{rtol}\,|x|
\]

Trong đó atol là ngưỡng tuyệt đối và rtol là ngưỡng tương đối. Hai tham số phải dựa trên đơn vị, quy mô dữ liệu, yêu cầu nghiệp vụ và độ chính xác thuật toán.

### Conditioning: bài toán nhạy đến đâu với dữ liệu đầu vào?

Conditioning mô tả mức độ đầu ra của bài toán thay đổi khi đầu vào thay đổi nhỏ. Một bài toán có condition number lớn là bài toán nhạy; ngay cả thuật toán ổn định cũng có thể tạo sai số đầu ra lớn nếu dữ liệu đầu vào có sai số.

Ví dụ phép trừ hai số gần nhau:

\[
x=1.000001,\quad y=1.000000
\]

Hiệu nhỏ hơn nhiều so với từng số. Nếu x và y đã có sai số làm tròn, phép trừ có thể làm sai số tương đối của kết quả tăng mạnh. Hiện tượng này gọi là cancellation (triệt tiêu chữ số có nghĩa).

Không thể khắc phục mọi bài toán nhạy chỉ bằng tăng số thread, dùng double hoặc đổi thứ tự cộng. Đôi khi cần biến đổi công thức, dùng dữ liệu chính xác hơn hoặc chấp nhận khoảng sai số phù hợp với bài toán.

### Numerical stability: thuật toán khuếch đại sai số ra sao?

Một thuật toán ổn định về số học thường không khuếch đại sai số nội tại quá mức so với độ nhạy của bài toán. Điều này khác với conditioning: conditioning thuộc về bài toán; stability thuộc về thuật toán được dùng để giải bài toán.

Một thuật toán song song có thể có thứ tự reduction cố định nhưng vẫn không ổn định. Ví dụ, cộng một dãy có độ lớn rất khác nhau theo cách luôn cộng các số nhỏ vào một tổng rất lớn có thể làm mất các đóng góp nhỏ. Đổi sang pairwise summation hoặc compensated summation có thể giảm sai số mà không nhất thiết thay đổi dữ liệu đầu vào.

### Sai số của phép cộng nhiều số

Với tổng tuần tự \(n\) số, dưới mô hình làm tròn chuẩn và khi không overflow/underflow, một chặn sai số thường dùng có dạng:

\[
|\hat{S}-S|\le \gamma_{n-1}\sum_{i=1}^{n}|x_i|,
\quad
\gamma_k=\frac{ku}{1-ku}
\]

Công thức này là chặn trên trong các giả định của mô hình, không phải dự báo chính xác sai số thực tế; công thức chỉ hữu ích khi \(ku<1\). Nó cho thấy sai số có thể tăng theo số phép cộng và tổng độ lớn của các phần tử.

Nếu dùng cây cộng cân bằng (pairwise reduction), độ sâu kết hợp giảm từ xấp xỉ \(n\) xuống khoảng \(\log_2 n\). Chặn sai số thường có dạng tỷ lệ với \(\gamma_{\lceil\log_2 n\rceil}\sum |x_i|\), với chi tiết phụ thuộc hình dạng cây và giả định số học. Đây là một lý do pairwise summation thường chính xác hơn cộng tuần tự cho dãy dài.

### Cancellation và tổng có số lớn nhỏ xen kẽ

Xét dãy có các số dương rất lớn, số âm gần triệt tiêu và nhiều số nhỏ. Nếu các số nhỏ được cộng vào một tổng lớn trước khi phần lớn được triệt tiêu, chúng có thể biến mất do không đủ bit significand. Nếu cộng các cặp có độ lớn gần nhau hoặc ghép theo cây cân bằng, nhiều chữ số có nghĩa hơn có thể được giữ lại.

Vì vậy, sắp xếp dữ liệu theo độ lớn có thể thay đổi sai số. Nhưng sắp xếp cũng tốn thời gian và làm thay đổi thứ tự dữ liệu; không phải lúc nào cũng phù hợp. Với dữ liệu lớn, pairwise hoặc compensated summation thường là lựa chọn thực tế hơn.

## 6. Các chiến lược cải thiện độ chính xác và tính tái lập

Không có một kỹ thuật duy nhất tối ưu đồng thời cả tốc độ, độ chính xác và bitwise reproducibility. Cần chọn theo yêu cầu ứng dụng.

### Cộng tuần tự theo thứ tự chuẩn

Cách đơn giản nhất là định nghĩa một thứ tự đầu vào cố định và cộng theo đúng thứ tự đó. Kết quả dễ tái lập trong cùng môi trường, nhưng vòng lặp tuần tự có thể làm mất lợi ích của parallelism. Nó cũng không tự bảo đảm kết quả giống giữa các kiến trúc hoặc compiler khác nhau.

Cách này phù hợp với tập dữ liệu nhỏ, bước kiểm tra tham chiếu hoặc khi tính xác định quan trọng hơn thông lượng.

### Pairwise summation: ghép theo cây cân bằng

Pairwise summation chia dãy thành các cặp hoặc khối, cộng cục bộ rồi ghép kết quả theo cây cân bằng. Nó vừa tạo cơ hội song song vừa giảm độ sâu tích lũy sai số so với cộng tuần tự.

Ví dụ với tám giá trị:

\[
S=((x_0+x_1)+(x_2+x_3))+((x_4+x_5)+(x_6+x_7))
\]

Một cây cân bằng cố định cho thứ tự kết hợp xác định trong một cấu hình, nếu cách chia block và cách cộng bên trong mỗi block cũng cố định. Kết quả vẫn có thể khác khi thay đổi kích thước block, compiler hoặc kiến trúc.

### Kahan compensated summation

Kahan summation giữ một biến compensation để ước lượng phần thấp đã bị mất trong lần cộng trước. Ý tưởng là không bỏ quên hoàn toàn các bit nhỏ khi chúng không thể thay đổi tổng hiện tại.

~~~c
double sum = 0.0;
double correction = 0.0;

for (size_t i = 0; i < n; ++i) {
    double y = values[i] - correction;
    double t = sum + y;
    correction = (t - sum) - y;
    sum = t;
}
~~~

Kahan thường cải thiện độ chính xác đáng kể cho tổng dài. Tuy nhiên, vòng lặp có phụ thuộc tuần tự qua sum và correction nên khó vector hóa hoặc song song trực tiếp như phép cộng độc lập. Có thể tạo một accumulator Kahan cho từng block rồi kết hợp partial accumulator theo thứ tự cố định, nhưng việc ghép phải được thiết kế đúng; không được tùy tiện cộng các trường sum và correction như thể chúng là hai tổng độc lập.

Kahan cũng không phải phép cộng chính xác tuyệt đối. Nó vẫn có giới hạn, nhất là khi có overflow/underflow, số hạng đặc biệt hoặc compiler bật các phép biến đổi phá vỡ giả định của thuật toán.

### Neumaier summation

Neumaier là biến thể compensated summation thường xử lý tốt hơn một số trường hợp mà số hạng mới lớn hơn tổng hiện tại. Nó cập nhật phần tổng chính và phần bù theo độ lớn tương đối của hai toán hạng.

~~~c
double sum = 0.0;
double correction = 0.0;

for (size_t i = 0; i < n; ++i) {
    double x = values[i];
    double t = sum + x;

    if (fabs(sum) >= fabs(x))
        correction += (sum - t) + x;
    else
        correction += (x - t) + sum;

    sum = t;
}

double result = sum + correction;
~~~

Neumaier có thể hữu ích với dữ liệu có độ lớn thay đổi mạnh. Nhưng nó cũng có phụ thuộc tuần tự và không tự tạo ra phép reduction song song bitwise reproducible. Nếu cần song song, mỗi block có thể tính một cặp tổng/bù, sau đó ghép theo một quy tắc xác định đã được kiểm tra.

### Binned accumulator và superaccumulator

Nếu cần kết quả không phụ thuộc thứ tự cộng, có thể dùng accumulator chia số hạng theo exponent (binned accumulator) hoặc superaccumulator có khả năng giữ tổng chính xác trong miền biểu diễn được hỗ trợ. Các số hạng được gom vào các bin hoặc số nguyên nhiều limb; sau đó chuẩn hóa và làm tròn một lần ở cuối.

Ưu điểm:

- Có thể làm cho phép cộng có tính độc lập với thứ tự xử lý.
- Có thể hỗ trợ kết quả bitwise reproducible giữa nhiều cách chia công việc.
- Giảm hoặc loại bỏ sai số do từng bước cộng dấu phẩy động thông thường, tùy thiết kế.

Đánh đổi:

- Tốn bộ nhớ và số phép toán hơn.
- Phải xử lý exponent, dấu, carry, overflow và các giá trị đặc biệt cẩn thận.
- Có thể làm giảm thông lượng so với reduction phần cứng thông thường.

Các thư viện reproducible BLAS hoặc thuật toán exact/binned reduction thường dùng kỹ thuật này khi độ tái lập là yêu cầu cốt lõi, chẳng hạn khoa học tính toán, kiểm chứng và hệ thống cần kết quả nhất quán qua nhiều node.

### Dùng precision cao hơn

Chuyển từ binary32 sang binary64, hoặc dùng kiểu precision rộng hơn khi nền tảng hỗ trợ, có thể giảm sai số làm tròn. Nhưng điều đó không giải quyết tính không kết hợp; thứ tự cộng vẫn có thể làm kết quả khác, chỉ là mức khác biệt có thể nhỏ hơn.

Ngoài ra, kiểu long double không có cùng độ rộng trên mọi nền tảng. Có hệ thống triển khai long double như binary64, có hệ thống dùng precision rộng hơn. Vì vậy, không dùng tên kiểu dữ liệu như một bảo đảm về bitwise portability.

### Chuẩn hóa quy mô dữ liệu và biến đổi công thức

Nếu dữ liệu có độ lớn quá khác nhau, có thể chuẩn hóa hoặc thay đổi cách tính để giảm overflow, underflow và cancellation. Ví dụ, khi tính trung bình, có thể chia từng phần tử cho n rồi cộng, hoặc cộng trước rồi chia; hai cách có sai số và nguy cơ overflow khác nhau. Cách phù hợp phụ thuộc miền giá trị.

Đối với chuẩn vector, variance hoặc norm, có những thuật toán scale-aware tránh bình phương số quá lớn hoặc quá nhỏ. Dùng công thức ổn định thường quan trọng hơn việc chỉ tăng precision.

### So sánh nhanh các phương pháp

| Phương pháp | Độ chính xác thường gặp | Tái lập theo thứ tự | Khả năng song song | Chi phí |
|---|---|---|---|---|
| Cộng tuần tự | Phụ thuộc thứ tự, sai số có thể tích lũy | Cao nếu thứ tự và môi trường cố định | Thấp | Thấp |
| Pairwise fixed tree | Thường tốt hơn cộng tuần tự | Cao nếu cây cố định | Cao | Thấp đến vừa |
| Kahan/Neumaier | Thường tốt cho tổng có độ lớn khác nhau | Cao theo thứ tự cố định | Khó song song trực tiếp | Vừa |
| Compensated block reduction | Tốt hơn tổng block đơn giản | Cao nếu block và cách ghép cố định | Cao | Vừa |
| Binned/superaccumulator | Có thể rất cao hoặc chính xác theo thiết kế | Có thể độc lập thứ tự | Có, nếu merge accumulator đúng | Cao |
| Precision cao hơn | Giảm lỗi làm tròn | Không tự bảo đảm | Tùy phần cứng | Có thể cao |

## 7. Thiết kế reduction song song có thể tái lập

### Tách việc tính partial sum khỏi việc ghép kết quả

Một cách thực tế là cố định block theo chỉ số dữ liệu, để mỗi block có một vị trí kết quả riêng. Các block có thể được scheduler chạy theo thứ tự bất kỳ; vì mỗi block xử lý một đoạn đầu vào cố định và ghi vào một slot riêng, thứ tự hoàn thành không ảnh hưởng nội dung partial sum. Sau đó ghép các partial sum theo một cây xác định.

~~~cpp
#include <algorithm>
#include <cstddef>
#include <vector>
#include <omp.h>

double deterministic_sum(const double* values, std::size_t n)
{
    constexpr std::size_t block_size = 4096;
    const std::size_t blocks =
        n / block_size + (n % block_size != 0);
    std::vector<double> partial(blocks, 0.0);

    #pragma omp parallel for schedule(dynamic)
    for (long long b = 0; b < static_cast<long long>(blocks); ++b) {
        const std::size_t begin = static_cast<std::size_t>(b) * block_size;
        const std::size_t end = begin + std::min(block_size, n - begin);

        double local = 0.0;
        for (std::size_t i = begin; i < end; ++i)
            local += values[i];

        partial[static_cast<std::size_t>(b)] = local;
    }

    for (std::size_t stride = 1; stride < blocks; ) {
        if (stride > blocks / 2) {
            partial[0] += partial[stride];
            break;
        }

        const std::size_t step = 2 * stride;
        for (std::size_t left = 0; left < blocks - stride; ) {
            partial[left] += partial[left + stride];
            if (step >= blocks - left)
                break;
            left += step;
        }
        stride = step;
    }

    return blocks == 0 ? 0.0 : partial[0];
}
~~~

Trong ví dụ, schedule(dynamic) có thể phân phối block cho thread theo thời điểm hoàn tất. Nhưng block 0 luôn xử lý cùng đoạn input, block 1 luôn xử lý đoạn kế tiếp, và vòng ghép partial sum có thứ tự cố định. Với cùng binary, phần cứng, dữ liệu, block size và môi trường số học, cách này có thể tái lập kết quả qua các lần chạy dù lịch thread thay đổi.

Đây không phải bảo đảm bitwise giống nhau giữa mọi compiler hoặc kiến trúc. Compiler có thể vector hóa vòng lặp cục bộ khác nhau; FMA, precision trung gian và fast-math vẫn có thể làm thay đổi kết quả. Nếu yêu cầu tái lập xuyên môi trường, cần một thuật toán reproducible mạnh hơn, chẳng hạn binned accumulator, và phải cố định cả chính sách xử lý NaN, signed zero, rounding mode và thư viện toán học.

Đoạn code cũng minh họa ý tưởng, chưa phải thư viện production hoàn chỉnh. Trong triển khai thực tế cần xác nhận số block phù hợp với giới hạn vòng lặp và bộ nhớ, giữ phép tính chỉ số không tràn, xử lý n rất lớn, xác định hành vi với NaN/vô cực, và chọn block size theo cache, vector width và workload.

### Vì sao cố định block size quan trọng?

Nếu mỗi thread tự chia phần tử theo số thread hiện có, thay đổi số thread sẽ làm thay đổi ranh giới partial sum. Ví dụ, bốn thread có thể tạo bốn partial sum, còn tám thread tạo tám partial sum. Dù thứ tự ghép được cố định theo thread ID, cây phép cộng đã khác.

Khi block được định nghĩa theo chỉ số dữ liệu và kích thước cố định, số thread chỉ quyết định ai xử lý block nào. Thay đổi số thread không nhất thiết làm thay đổi phân vùng số học. Đây là một cách tách lịch thực thi khỏi cấu trúc reduction.

Tuy nhiên, nếu đổi block size để tối ưu cache hoặc giảm overhead, kết quả vẫn có thể đổi. Nếu block size là một phần của hợp đồng tái lập, cần version hóa hoặc ghi nó vào metadata kết quả.

### Deterministic scheduling có luôn cần thiết không?

Không nhất thiết. Nếu mỗi task ghi kết quả vào slot riêng theo chỉ số công việc và bước kết hợp cuối có thứ tự cố định, các task có thể hoàn thành theo bất kỳ thứ tự nào. Điều quan trọng là không để thứ tự hoàn thành quyết định thứ tự cập nhật vào accumulator dùng chung.

Trong các trường hợp khác, cần schedule tĩnh hoặc phân vùng cố định để bảo đảm mỗi thread xử lý cùng một phần dữ liệu. Lựa chọn phụ thuộc vào việc tính toán có stateful, có side effect hay có phụ thuộc thứ tự hay không.

### Tránh cập nhật trực tiếp vào một accumulator chung

Mẫu sau có thể an toàn về data race nếu dùng atomic, nhưng thứ tự phép cộng vẫn phụ thuộc thời điểm thread lấy được quyền cập nhật:

~~~cpp
double sum = 0.0;

#pragma omp parallel for
for (long long i = 0; i < n; ++i) {
    #pragma omp atomic update
    sum += values[i];
}
~~~

Đối với số thực, atomic chỉ bảo đảm mỗi cập nhật không bị mất; nó không cố định thứ tự cộng. Tốt hơn là mỗi thread hoặc block ghi partial result riêng, rồi ghép theo quy tắc được định nghĩa.

## 8. Reduction trong hệ thống phân tán

### MPI_Allreduce và cây kết hợp

Trong hệ thống nhiều node, mỗi rank tính partial result rồi collective như MPI_Allreduce kết hợp và phân phối kết quả. Thư viện MPI có thể chọn thuật toán ring, recursive doubling, tree hoặc thuật toán khác dựa trên số rank, kích thước thông điệp và topology.

Các thuật toán collective có thứ tự kết hợp khác nhau. Vì phép cộng dấu phẩy động không kết hợp, thay đổi số rank, mapping rank lên node, thư viện MPI hoặc thuật toán collective có thể làm kết quả thay đổi.

Muốn tái lập, cần xác định rõ mức cam kết: cố định số rank và phiên bản MPI có đủ không, hay phải giống giữa nhiều số rank và topology? Nếu phải độc lập số rank, cần thuật toán reduction có tính độc lập thứ tự hoặc một thứ tự toàn cục chuẩn hóa.

### Gom partial result theo chỉ số thay vì theo thời điểm đến

Trong hệ thống bất đồng bộ, node hoàn thành không theo thứ tự. Nếu coordinator cộng ngay khi nhận mỗi message, thứ tự cộng phụ thuộc network timing. Có thể lưu partial result theo rank hoặc block ID, rồi ghép sau theo một thứ tự cố định.

Cách này dễ triển khai nhưng phải lưu buffer và có thể chờ node chậm nhất. Với workload rất lớn, binned/superaccumulator có thể cho phép merge theo thứ tự tùy ý mà vẫn giữ kết quả nhất quán, đổi lại chi phí tính toán và truyền dữ liệu cao hơn.

### Số lượng worker thay đổi và tính tái lập

Elastic computing cho phép thêm hoặc bớt worker theo tải. Điều đó thay đổi phân vùng dữ liệu và số partial sum. Nếu thuật toán phụ thuộc số worker, kết quả có thể thay đổi dù dữ liệu đầu vào không đổi.

Một cách giảm phụ thuộc là định nghĩa logical shard cố định theo key hoặc range dữ liệu; worker vật lý chỉ nhận các shard này để xử lý. Số worker có thể thay đổi mà cấu trúc số học vẫn dựa trên cùng tập shard. Tuy vậy, bước kết hợp cuối vẫn phải có thứ tự cố định hoặc dùng accumulator độc lập thứ tự.

## 9. Tính tái lập trong mô phỏng và thuật toán ngẫu nhiên

### Seed cố định chưa đủ

Trong mô phỏng Monte Carlo, đặt cùng seed thường được kỳ vọng tạo cùng chuỗi số ngẫu nhiên. Nhưng nếu nhiều thread cùng dùng một generator mutable, thứ tự thread lấy số ngẫu nhiên có thể thay đổi. Mỗi thread vẫn dùng đúng generator, nhưng sample nào được gán cho phần tử nào có thể khác giữa các lần chạy.

Có thể cải thiện bằng cách:

- Dùng một random stream riêng cho mỗi logical task hoặc shard có ID ổn định.
- Dùng counter-based RNG, trong đó giá trị ngẫu nhiên được xác định từ seed và counter/index, không phụ thuộc thứ tự gọi.
- Gán sample theo index cố định thay vì “thread nào chạy trước lấy sample tiếp theo”.
- Ghi lại seed, thuật toán RNG, version, mapping sample và cấu hình cần thiết.

Cách này giúp cùng sample index nhận cùng random value dù worker hoàn thành theo thứ tự khác. Tuy nhiên, nếu thuật toán rẽ nhánh khiến số lần gọi RNG thay đổi, cần thiết kế counter theo từng sự kiện hoặc từng sample để tránh làm lệch các stream sau đó.

### Tái lập thống kê khác với tái lập từng mẫu

Một mô phỏng có thể tạo các mẫu khác nhau nhưng vẫn tái lập phân phối trong giới hạn thống kê. Nếu yêu cầu nghiên cứu là so sánh kỳ vọng hoặc khoảng tin cậy, bitwise equality của mọi mẫu có thể không cần thiết. Nhưng nếu cần debug một lỗi hiếm hoặc kiểm chứng một kết quả công bố, việc tái lập đúng từng sample thường rất hữu ích.

Hãy xác định trước mục tiêu: tái lập từng mẫu, tái lập phân phối, hay chỉ bảo đảm sai số thống kê nằm trong ngưỡng. Mỗi mục tiêu cần chiến lược seed, stream và reduction khác nhau.

### Gradient accumulation trong machine learning

Trong huấn luyện mô hình, gradient từ nhiều batch hoặc nhiều worker thường được cộng rồi chia trung bình. Thứ tự reduction, mixed precision, loss scaling, FMA và collective GPU/MPI có thể ảnh hưởng các bit của gradient. Qua nhiều bước cập nhật, một khác biệt nhỏ có thể được khuếch đại thành quỹ đạo huấn luyện khác.

Điều này không có nghĩa mọi lần huấn luyện khác bit đều sai. Cần phân biệt:
- Độ chính xác số học của phép toán và gradient.
- Tính tái lập của một lần chạy cùng cấu hình.
- Tính ổn định thống kê giữa các seed.
- Tính tương đương chất lượng mô hình theo metric cần quan tâm.

Nếu cần tái lập thí nghiệm, hãy cố định seed và RNG stream, data order, batch partition, kernel determinism, collective algorithm, precision policy, compiler/runtime và cấu hình phần cứng; đồng thời ghi lại metadata.

## 10. Kiểm thử tính xác định và độ chính xác

### Không dùng một kiểu assertion cho mọi bài toán

Với số nguyên hoặc kết quả cần chính xác tuyệt đối, so sánh bằng là phù hợp. Với kết quả dấu phẩy động, chọn tiêu chí theo đặc tả:

- **Absolute tolerance:** phù hợp khi độ lớn kết quả quanh 0 hoặc đơn vị đo có ngưỡng tuyệt đối rõ.
- **Relative tolerance:** phù hợp khi sai số cho phép tỷ lệ với độ lớn kết quả.
- **ULP distance:** đo số bước biểu diễn giữa hai số dấu phẩy động; hữu ích khi cần kiểm tra hành vi gần mức bit.
- **Invariant/domain checks:** kiểm tra điều kiện vật lý hoặc nghiệp vụ như tổng xác suất, tính bảo toàn năng lượng trong sai số cho phép, không âm hoặc giới hạn miền.

Không nên chỉ kiểm tra kết quả cuối. Với mô phỏng lặp, cần theo dõi sai số theo thời gian; với solver, theo dõi residual và convergence; với machine learning, theo dõi loss, gradient norm và metric trên tập đánh giá.

### Dùng reference có chất lượng cao

Để đánh giá một reduction, có thể tạo reference bằng cách:

- Tính trên dữ liệu nhỏ bằng số học chính xác hơn hoặc thư viện arbitrary precision.
- Dùng Neumaier/Kahan hoặc pairwise với thứ tự chuẩn làm reference thực dụng.
- Dùng exact/binned accumulator khi cần kết quả tham chiếu mạnh.
- So sánh trên bộ dữ liệu chứa giá trị rất lớn, rất nhỏ, dấu xen kẽ và trường hợp cancellation.

Reference cũng có thể sai hoặc có giới hạn. Cần ghi rõ cách tạo, precision và giả định của nó.

### Stress test qua nhiều cấu hình

Một bộ kiểm thử tái lập nên thử:

1. Chạy lặp nhiều lần với cùng binary, seed và số thread.
2. Thay đổi số thread, block size và scheduling policy.
3. Thay đổi thứ tự dữ liệu đầu vào có kiểm soát.
4. Chạy trên kiến trúc CPU/GPU hoặc compiler khác nhau nếu yêu cầu portability.
5. Với hệ phân tán, thay đổi số rank, mapping node và collective implementation.
6. Đo cả chênh lệch bitwise, sai số tuyệt đối/tương đối và invariant miền bài toán.

Nếu output khác, hãy xác định khác ở tầng nào: input order, schedule, reduction tree, compiler transformation, hardware math hay data race. Ghi lại đủ metadata để tái hiện.

### Metadata nên lưu cho một kết quả khoa học hoặc production

| Nhóm | Thông tin nên ghi |
|---|---|
| Input | Hash dữ liệu, thứ tự record, phiên bản schema và tiền xử lý |
| Code | Commit/version, cấu hình build, dependency |
| Compiler | Tên/version, optimization flags, fast-math/FMA policy |
| Runtime | Phiên bản OpenMP/MPI/CUDA hoặc thư viện liên quan |
| Hardware | CPU/GPU model, kiến trúc, driver và chế độ số học |
| Parallel layout | Số thread, block size, số rank, mapping và reduction algorithm |
| Numerical policy | Kiểu dữ liệu, rounding mode, FTZ/DAZ, tolerance và NaN policy |
| Randomness | RNG algorithm, seed, stream/index mapping |
| Output | Kết quả, checksum, sai số, metric và log liên quan |

## 11. Chọn chiến lược theo yêu cầu ứng dụng

| Ứng dụng | Yêu cầu thường gặp | Hướng triển khai |
|---|---|---|
| Tổng hợp telemetry quy mô lớn | Thông lượng cao, sai số nhỏ chấp nhận được | Pairwise/block reduction, tolerance theo miền dữ liệu |
| Mô phỏng khoa học cần tái lập | Kết quả tái lập giữa lần chạy, đôi khi giữa node | Block cố định, cây reduction xác định, compensated hoặc binned sum |
| Kiểm thử hồi quy số học | Phân biệt thay đổi thật với sai khác làm tròn | Reference precision cao, tolerance có căn cứ, lưu môi trường |
| Mô hình ML phân tán | Hiệu năng và tính tái lập thí nghiệm | Deterministic kernels/collectives khi cần, RNG theo sample, metadata đầy đủ |
| Hệ thống tài chính | Quy tắc làm tròn và kết quả theo nghiệp vụ | Dùng số thập phân/fixed-point khi phù hợp; định nghĩa rõ rounding policy |
| Hệ thống điều khiển | Giới hạn sai số và latency | Phân tích worst-case, miền đầu vào, stability và precision |

Với tiền tệ, fixed-point hoặc decimal arithmetic thường phù hợp hơn binary floating point nếu quy tắc nghiệp vụ yêu cầu làm tròn theo đơn vị tiền. Nhưng fixed-point cũng có giới hạn miền và nguy cơ overflow; vẫn phải định nghĩa scaling, rounding và thứ tự xử lý.

Với mô phỏng vật lý, cần xem xét conditioning và stability của toàn bộ phương pháp tích phân, không chỉ phép tổng. Với telemetry, chênh lệch vài ULP có thể không quan trọng nếu aggregate được dùng để quan sát xu hướng; nhưng nếu giá trị quyết định ngưỡng cảnh báo, cần kiểm tra hành vi gần ngưỡng.

## 12. Quy trình thiết kế một reduction đáng tin cậy

Khi xây dựng một phép tổng song song, có thể đi theo trình tự:

1. **Xác định đặc tả:** đầu ra cần đúng theo sai số nào, có cần bitwise reproducible không, và phạm vi môi trường cần tái lập.
2. **Xác định miền dữ liệu:** độ lớn, dấu, số phần tử, khả năng NaN/vô cực, overflow/underflow và cancellation.
3. **Chọn thuật toán số học:** tuần tự, pairwise, compensated hoặc exact/binned accumulator.
4. **Chọn phân vùng:** block theo index ổn định, kích thước phù hợp cache và vectorization.
5. **Chọn cơ chế ghép:** cây cố định hoặc accumulator có tính độc lập thứ tự.
6. **Kiểm soát môi trường:** compiler flags, FMA, rounding mode, FTZ/DAZ, runtime và phần cứng.
7. **Kiểm thử:** reference tốt, input khó, nhiều lần chạy, nhiều cấu hình và kiểm tra invariant.
8. **Đo hiệu năng:** throughput, latency, memory footprint và chi phí đồng bộ.
9. **Ghi metadata:** lưu cấu hình số học và parallel layout cùng kết quả.
10. **Đánh giá lại:** nếu đổi block size, compiler hoặc số worker, chạy lại cả kiểm thử số học lẫn kiểm thử hiệu năng.

Quy trình này biến “kết quả đôi khi lệch vài bit” thành một thuộc tính có thể phân tích, đo và quản lý.

## 13. Bài tập tự kiểm tra

1. Phân biệt tính xác định của lịch thực thi với bitwise reproducibility của kết quả số học.
2. Vì sao phép cộng dấu phẩy động không có tính kết hợp dù phép cộng số thực toán học có tính kết hợp?
3. Dùng ba giá trị \(10^{16}\), \(-10^{16}\), 1 để giải thích vì sao hai thứ tự cộng có thể cho kết quả khác nhau.
4. Atomic add loại bỏ loại lỗi nào? Vì sao nó không tự bảo đảm thứ tự reduction cố định?
5. Phân biệt machine epsilon và unit roundoff trong binary64.
6. So sánh pairwise summation, Kahan summation và binned accumulator về sai số, khả năng song song và chi phí.
7. FMA có thể làm kết quả khác phép nhân rồi cộng riêng như thế nào?
8. Vì sao cố định seed chưa đủ để tái lập mô phỏng Monte Carlo khi nhiều thread dùng chung một RNG mutable?
9. Nếu MPI_Allreduce trả kết quả khác khi thay số rank, hãy nêu các nguyên nhân có thể và hai cách xử lý.
10. Thiết kế một phép tổng cần bitwise reproducible giữa nhiều số thread nhưng chỉ trong cùng một kiến trúc và binary. Bạn sẽ cố định những yếu tố nào?
11. Khi so sánh hai kết quả dấu phẩy động, khi nào dùng absolute tolerance, relative tolerance và ULP distance?
12. Vì sao một reduction bitwise reproducible vẫn có thể là thuật toán số học kém ổn định?

## Kết luận

Tính toán song song thay đổi cách chia và kết hợp công việc. Với số dấu phẩy động, thứ tự phép toán là một phần của kết quả vì mỗi bước có thể làm tròn. Vì thế, cùng một tập dữ liệu có thể tạo ra kết quả khác ở các bit thấp khi cây reduction, lịch thực thi, compiler hoặc phần cứng thay đổi.

Để xây dựng hệ thống đáng tin cậy, cần tách ba câu hỏi: chương trình có data race không; thuật toán có ổn định và đủ chính xác không; và kết quả cần tái lập ở mức nào. Pairwise reduction, compensated summation, fixed tree, block cố định và binned/superaccumulator là những công cụ khác nhau cho các yêu cầu khác nhau. Cố định seed, compiler, runtime, precision và parallel layout giúp tái hiện môi trường; kiểm thử bằng tolerance, reference chất lượng cao và invariant giúp đánh giá độ đúng.

Mục tiêu không phải ép mọi phép tính phải cho cùng một bit trong mọi hoàn cảnh. Mục tiêu là xác định rõ hợp đồng số học của hệ thống, lựa chọn thuật toán phù hợp và có đủ bằng chứng để giải thích kết quả khi quy mô song song hoặc môi trường thực thi thay đổi.
