# Giới hạn của suy đoán nghiệm từ một vài số liệu

Khi giải một hệ thức truy hồi, ta thường tính vài giá trị đầu để tìm quy luật. Chẳng hạn, dãy \(1,2,4,8\) gợi ý mỗi số gấp đôi số trước, nên ta đoán \(T(n)=2^n\). Đây là một giả thuyết hợp lý, nhưng bốn giá trị đầu không chứng minh rằng quy luật đó đúng với mọi \(n\). Có vô số dãy khác trùng với bốn giá trị đã quan sát rồi tăng theo cách hoàn toàn khác từ những vị trí tiếp theo.

Suy đoán nghiệm là bước hữu ích để tìm hướng giải, kiểm tra công thức hoặc phát hiện sai sót. Nhưng một số hữu hạn giá trị không đủ để xác định duy nhất một truy hồi nếu ta chưa biết trước lớp mô hình, bậc truy hồi, hệ số và điều kiện cơ sở. Trong phân tích thuật toán, nhầm lẫn giữa “khớp dữ liệu đã thấy” và “đã chứng minh nghiệm” có thể dẫn đến dự đoán sai về thời gian, bộ nhớ và khả năng mở rộng.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, hệ thức truy hồi cần được xây dựng từ cấu trúc lời gọi đệ quy và chi phí thực thi. Bài học này giải thích vì sao vài số liệu không xác định được nghiệm duy nhất, cách dùng sai phân và tỉ số như công cụ gợi ý, cách khớp một lớp truy hồi khi có giả định rõ ràng, và cách chuyển một phỏng đoán thành chứng minh bằng quy nạp, khai triển hoặc cây đệ quy. Ta cũng phân biệt dữ liệu đo thời gian thực với giá trị toán học của truy hồi.

## 1. Suy đoán nghiệm là gì?

Giả sử ta cần giải một truy hồi \(T(n)\), nhưng chưa nhìn ra công thức tổng quát. Một cách làm thường dùng là:

1. Tính một số giá trị đầu \(T(0),T(1),\ldots,T(k)\).
2. Quan sát xem các giá trị có tạo thành mẫu quen thuộc hay không.
3. Đề xuất một hàm \(g(n)\) có thể mô tả các giá trị đó.
4. Thử thay \(g(n)\) vào truy hồi hoặc dùng quy nạp để chứng minh.

Ba bước đầu tạo ra một **phỏng đoán**. Bước cuối mới xác nhận phỏng đoán có đúng với mọi chỉ số thuộc miền xét hay không.

Ví dụ, với:

\[
T(0)=1,\qquad T(n)=2T(n-1)\quad(n\ge1),
\]

ta tính được:

\[
T(0)=1,\quad T(1)=2,\quad T(2)=4,\quad T(3)=8.
\]

Ta đoán \(T(n)=2^n\). Nhưng lý do kết luận đúng không phải chỉ vì bốn giá trị đầu khớp. Ta cần dùng truy hồi:

\[
T(n)=2T(n-1)=2\cdot2^{n-1}=2^n,
\]

kết hợp với điều kiện cơ sở \(T(0)=1=2^0\). Khi đó có thể chứng minh bằng quy nạp rằng công thức đúng với mọi \(n\ge0\).

## 2. Một số hữu hạn điểm không xác định duy nhất một hàm

Giả sử ta biết \(k+1\) giá trị tại các chỉ số phân biệt:

\[
T(n_0)=y_0,\ T(n_1)=y_1,\ \ldots,\ T(n_k)=y_k.
\]

Luôn có một đa thức nội suy \(P(n)\) bậc không quá \(k\) đi qua tất cả các điểm đó. Tuy nhiên, với bất kỳ đa thức \(Q(n)\), hàm:

\[
G(n)=P(n)+Q(n)\prod_{i=0}^{k}(n-n_i)
\]

cũng có cùng giá trị tại mọi \(n_i\), vì tích ở số hạng thứ hai bằng 0 tại các chỉ số đã quan sát.

Nếu chọn \(Q(n)\) là một đa thức có bậc lớn, hàm mới có thể tăng nhanh hơn \(P(n)\). Nếu mở rộng lựa chọn \(Q\) sang các hàm tăng nhanh, ta có thể tạo ra phần mở rộng có tốc độ tăng trưởng hoàn toàn khác nhưng vẫn khớp toàn bộ dữ liệu hữu hạn.

Vì thế, ngay cả khi các điểm đo khớp chính xác, ta vẫn chưa biết hành vi ở những chỉ số chưa quan sát. Muốn chọn một nghiệm duy nhất, phải bổ sung cấu trúc hoặc giả định về hàm, chẳng hạn:

- Nghiệm thuộc lớp đa thức có bậc không vượt quá một giá trị đã biết.
- Dãy thỏa một truy hồi tuyến tính có bậc và hệ số thuộc một lớp xác định.
- Hàm chi phí được suy ra từ một thuật toán đã biết.
- Có cận trên, cận dưới hoặc tính đơn điệu đã được chứng minh.

## 3. Ví dụ: cùng bốn giá trị đầu nhưng tăng trưởng khác nhau

Xét hai dãy:

\[
A_n=2^n
\]

và:

\[
B_n=2^n+4^n n(n-1)(n-2)(n-3).
\]

Với \(n=0,1,2,3\), tích \(n(n-1)(n-2)(n-3)\) bằng 0. Do đó:

\[
A_n=B_n=1,2,4,8
\]

ở bốn chỉ số đầu.

Nhưng khi \(n\ge4\), số hạng thứ hai của \(B_n\) dương và tăng nhanh hơn \(2^n\). Vì vậy:

\[
A_n=\Theta(2^n),
\]

trong khi:

\[
B_n=\Theta(n^4 4^n).
\]

Hai dãy có cùng bốn quan sát đầu nhưng có tốc độ tăng trưởng khác nhau rất lớn. Đây là một phản ví dụ trực tiếp cho ý tưởng “mẫu đã khớp ở vài điểm thì công thức chắc chắn đúng”.

Ví dụ này còn có thể đặt trong lớp truy hồi tuyến tính hệ số hằng. Dãy \(4^n n(n-1)(n-2)(n-3)\) là một hàm mũ nhân với đa thức bậc 4, nên được triệt tiêu bởi toán tử \((E-4)^5\), trong đó \(E\) là toán tử dịch chỉ số. Dãy \(2^n\) được triệt tiêu bởi \((E-2)\). Vì vậy tổng \(B_n\) thỏa một truy hồi tuyến tính hệ số hằng bậc 6, còn \(A_n\) thỏa truy hồi bậc 1. Nếu không biết trước bậc truy hồi, cùng bốn giá trị đầu vẫn không đủ để phân biệt hai mô hình.

Nếu giới hạn mô hình vào các truy hồi tuyến tính hệ số hằng, ta vẫn cần biết trước bậc truy hồi hoặc có đủ dữ liệu để ước lượng hệ số. Nếu cho phép bậc truy hồi tăng tùy ý, có thể xây dựng nhiều mô hình khớp cùng một tiền tố dữ liệu.

## 4. Khớp dữ liệu không đồng nghĩa với chứng minh truy hồi

Có ba đối tượng cần phân biệt:

1. **Dãy giá trị:** các số \(T(0),T(1),\ldots\) được tính hoặc quan sát.
2. **Quy luật sinh dãy:** công thức hoặc hệ thức truy hồi tạo ra các giá trị.
3. **Chi phí của thuật toán:** số phép toán, thời gian, bộ nhớ hoặc I/O mà một chương trình thực sự sử dụng.

Một bảng giá trị có thể gợi ý một quy luật, nhưng không nhất thiết cho biết thuật toán đã tạo ra nó. Hai thuật toán khác nhau có thể có cùng thời gian ở một vài kích thước rồi khác nhau khi dữ liệu lớn hơn. Ngược lại, hai truy hồi khác nhau có thể có cùng bậc tiệm cận dù giá trị chính xác khác nhau.

Khi phân tích thuật toán, truy hồi nên được lập từ mã giả hoặc cấu trúc thuật toán:

- Có bao nhiêu lời gọi đệ quy?
- Kích thước từng bài toán con là bao nhiêu?
- Chi phí chia dữ liệu và kết hợp kết quả là gì?
- Điều kiện cơ sở nằm ở đâu và tốn bao nhiêu?

Sau đó mới giải truy hồi. Dùng một vài giá trị đầu để đoán nghiệm có thể giúp kiểm tra kết quả, nhưng không thay thế bước lập truy hồi từ thuật toán.

## 5. Dùng sai phân để nhận diện đa thức

Với một dãy lấy tại các chỉ số cách đều, sai phân hữu hạn có thể giúp phát hiện một mẫu đa thức.

Cho dãy \(T(0),T(1),\ldots\). Sai phân bậc một:

\[
\Delta T(n)=T(n+1)-T(n).
\]

Sai phân bậc hai:

\[
\Delta^2T(n)=\Delta T(n+1)-\Delta T(n).
\]

Ta tiếp tục định nghĩa các bậc cao hơn bằng cách lấy sai phân của bậc trước.

Nếu \(T(n)\) là một đa thức bậc \(d\), thì sai phân bậc \(d\) là hằng số và sai phân bậc \(d+1\) bằng 0 trên toàn miền chỉ số thích hợp.

Ví dụ:

| \(n\) | \(T(n)=n^2\) | Sai phân bậc một |
|---:|---:|---:|
| 0 | 0 | 1 |
| 1 | 1 | 3 |
| 2 | 4 | 5 |
| 3 | 9 | 7 |
| 4 | 16 | — |

Sai phân bậc một là \(1,3,5,7\); sai phân bậc hai là \(2,2,2\). Điều này phù hợp với một đa thức bậc hai.

Nhưng nếu chỉ có bốn hoặc năm giá trị, sai phân hằng ở vài vị trí chưa chứng minh sai phân đó sẽ tiếp tục hằng ở mọi vị trí sau. Nó chỉ là bằng chứng hỗ trợ giả thuyết đa thức trong lớp mô hình đã chọn.

### 5.1. Khi nào sai phân hữu ích?

Sai phân có ích khi:

- Dữ liệu là giá trị chính xác, không nhiễu.
- Chỉ số cách đều.
- Có lý do độc lập để nghi ngờ nghiệm là đa thức.
- Ta muốn đoán bậc đa thức hoặc tìm hệ số.

Với dữ liệu thời gian đo được, nhiễu làm sai phân khuếch đại sai số. Sai phân bậc cao có thể dao động mạnh ngay cả khi xu hướng thật khá trơn. Vì vậy, không nên dùng bảng sai phân thô như bằng chứng cho độ phức tạp của một chương trình.

## 6. Dùng tỉ số để nhận diện tăng trưởng mũ

Một phép thử khác là tính tỉ số hai số hạng liên tiếp:

\[
R(n)=\frac{T(n+1)}{T(n)}
\]

khi \(T(n)\ne0\).

Nếu:

\[
T(n)=ca^n,\qquad c>0,\ a>0,
\]

thì:

\[
R(n)=a.
\]

Tỉ số không đổi có thể gợi ý tăng trưởng mũ. Tuy nhiên, dữ liệu hữu hạn có thể tạo ra các tỉ số gần như nhau mà không tiếp tục giữ nguyên về sau.

Với đa thức \(T(n)=cn^p\), ta có:

\[
\frac{T(n+1)}{T(n)}
=\left(1+\frac1n\right)^p
\longrightarrow1.
\]

Với \(T(n)=cn\log n\), tỉ số liên tiếp cũng tiến về 1. Vì vậy, tỉ số gần 1 không phân biệt được mọi hàm đa thức, \(n\log n\) hay một số dạng tăng trưởng khác.

### 6.1. Tỉ số khi kích thước tăng gấp đôi

Thay vì dùng hai chỉ số liên tiếp, có thể quan sát:

\[
R_2(n)=\frac{T(2n)}{T(n)}.
\]

Nếu \(T(n)=\Theta(n^p)\) và có dạng đều như \(cn^p\), tỉ số tiến gần \(2^p\). Với \(T(n)=cn\log n\):

\[
\frac{T(2n)}{T(n)}
=2\frac{\log(2n)}{\log n}
\longrightarrow2.
\]

Nếu \(T(n)=ca^n\), tỉ số là \(a^n\), tăng theo \(n\). Đây là một cách quan sát xu hướng khác biệt giữa đa thức và hàm mũ, nhưng vẫn cần dữ liệu đủ tốt và một mô hình giả định.

Không được suy ra \(T(n)=\Theta(n^p)\) chỉ vì một vài tỉ số gần \(2^p\). Hệ số, thành phần bậc thấp, cache, giới hạn bộ nhớ và nhiễu đo có thể làm tỉ số ở kích thước hữu hạn khác xu hướng tiệm cận.

## 7. Đồ thị log-log và log-tuyến tính

Khi có nhiều điểm đo, ta có thể biến đổi trục để quan sát xu hướng.

### 7.1. Đồ thị log-log

Nếu:

\[
T(n)\approx cn^p,
\]

thì lấy log hai vế:

\[
\log T(n)\approx\log c+p\log n.
\]

Trên đồ thị \(\log T(n)\) theo \(\log n\), độ dốc gần \(p\) gợi ý bậc đa thức.

Nhưng độ dốc ước lượng từ một khoảng hữu hạn có thể thay đổi theo khoảng chọn. Một hàm như \(n\log n\) có độ dốc hiệu dụng:

\[
\frac{d\ln(n\ln n)}{d\ln n}
=1+\frac1{\ln n},
\]

tiến về 1 nhưng lớn hơn 1 ở kích thước hữu hạn. Vì thế, đường thẳng log-log không tự chứng minh nghiệm là một lũy thừa chính xác.

### 7.2. Đồ thị log-tuyến tính

Nếu:

\[
T(n)\approx ca^n,
\]

thì:

\[
\log T(n)\approx\log c+n\log a.
\]

Đồ thị \(\log T(n)\) theo \(n\) có thể gần tuyến tính. Độ dốc gợi ý \(\log a\).

Một đoạn đồ thị gần thẳng không đủ chứng minh tăng trưởng mũ. Hàm khác có thể gần tuyến tính trên khoảng quan sát, rồi thay đổi hành vi ở quy mô lớn hơn.

## 8. Số điểm cần có để khớp một mô hình

Số dữ liệu cần thiết phụ thuộc vào số tham số chưa biết và cấu trúc mô hình.

Ví dụ, nếu đã biết nghiệm thuộc dạng:

\[
T(n)=an+b,
\]

thì hai điểm tại hai chỉ số khác nhau có thể xác định \(a,b\), nếu hệ phương trình có nghiệm duy nhất. Nhưng hai điểm đó không chứng minh rằng mô hình tuyến tính đúng; chúng chỉ xác định đường thẳng đi qua hai điểm.

Nếu biết trước:

\[
T(n)=an^2+bn+c,
\]

thì ba điểm phân biệt có thể xác định ba hệ số. Nhưng nếu chưa biết bậc đa thức, ba điểm không chứng minh nghiệm bậc hai. Có thể có đa thức bậc cao hơn khớp cùng ba điểm.

Với mô hình \(T(n)=ca^n\), hai điểm dương có thể dùng để tính \(a\) và \(c\) trong điều kiện phù hợp. Nhưng một mô hình khác vẫn có thể khớp các điểm đó. Cần thêm dữ liệu kiểm tra và lý do lý thuyết để tin vào lớp mô hình.

Quy tắc quan trọng: **đủ điểm để giải hệ số trong một mô hình không có nghĩa là đủ điểm để chứng minh mô hình đó đúng.**

## 9. Suy ra truy hồi tuyến tính từ dữ liệu

Một lớp thường gặp là truy hồi tuyến tính hệ số hằng bậc \(r\):

\[
T(n)=c_1T(n-1)+c_2T(n-2)+\cdots+c_rT(n-r).
\]

Nếu các hệ số \(c_1,\ldots,c_r\) đã biết, cần \(r\) giá trị ban đầu liên tiếp để xác định dãy về sau.

Nếu hệ số chưa biết, mỗi chỉ số \(n\ge r\) tạo một phương trình tuyến tính theo các hệ số:

\[
\begin{bmatrix}
T(n-1)&T(n-2)&\cdots&T(n-r)
\end{bmatrix}
\begin{bmatrix}
c_1\\c_2\\\vdots\\c_r
\end{bmatrix}
=T(n).
\]

Để có thể giải \(r\) hệ số, cần ít nhất \(r\) phương trình độc lập và ma trận dữ liệu phải có đủ hạng. Điều đó thường đòi hỏi ít nhất \(2r\) số hạng liên tiếp để có \(r\) giá trị ban đầu và \(r\) phương trình, nhưng ngay cả khi giải được duy nhất các hệ số trên mẫu, ta vẫn cần các giá trị giữ lại để kiểm tra khả năng dự đoán.

Nếu dữ liệu có nhiễu, hệ phương trình có thể không có nghiệm chính xác. Khi đó ta có thể ước lượng hệ số bằng bình phương tối thiểu, nhưng kết quả là một mô hình khớp dữ liệu chứ không phải chứng minh truy hồi chính xác.

## 10. Nội suy và ngoại suy

Hai khái niệm này cần được phân biệt:

- **Nội suy (interpolation):** ước lượng giá trị nằm giữa các điểm dữ liệu đã quan sát.
- **Ngoại suy (extrapolation):** dự đoán giá trị ở ngoài khoảng dữ liệu đã quan sát.

Ngoại suy thường rủi ro hơn vì mô hình có thể khớp tốt trong vùng nhỏ nhưng sai khi mở rộng. Trong phân tích thuật toán, dự đoán thời gian ở \(n=10^9\) từ vài phép đo ở \(n=10^3\) đến \(10^5\) là ngoại suy xa.

Một hệ thống có thể thay đổi chế độ khi vượt ngưỡng:

- Dữ liệu vừa RAM chuyển sang phải đọc từ đĩa.
- Bộ nhớ đệm không còn chứa được working set.
- Garbage collector bắt đầu chạy thường xuyên hơn.
- Bộ cấp phát chuyển sang đường xử lý khác.
- Số luồng vượt số lõi vật lý và gây tranh chấp.
- Thuật toán chọn một nhánh khác theo kích thước hoặc mật độ dữ liệu.

Vì vậy, ngoại suy cần mô hình tài nguyên và kiến thức về triển khai, không chỉ đường cong khớp trên vài điểm nhỏ.

## 11. Dữ liệu đo thời gian không phải giá trị truy hồi chính xác

Trong toán học, \(T(n)\) có thể là số phép toán theo một mô hình xác định. Trong benchmark, ta đo thời gian \(t(n)\) bằng đồng hồ. Hai đại lượng liên quan nhưng không đồng nhất.

Thời gian thực nghiệm có thể bao gồm:

- Chi phí khởi tạo tiến trình và thư viện.
- Đọc dữ liệu từ tệp hoặc mạng.
- Cấp phát và giải phóng bộ nhớ.
- Cache CPU, cache hệ điều hành và trạng thái bộ nhớ.
- JIT, warm-up, biên dịch và tối ưu hóa runtime.
- Thu gom rác, đồng bộ luồng và tranh chấp tài nguyên.
- Nhiễu do tiến trình khác và thay đổi xung nhịp CPU.

Một mô hình đơn giản có thể là:

\[
t(n)=\alpha T(n)+\beta+\varepsilon(n),
\]

trong đó \(\alpha\) đổi số bước thành thời gian, \(\beta\) là chi phí cố định và \(\varepsilon(n)\) là nhiễu hoặc chi phí chưa mô hình hóa.

Nếu \(T(n)\) tăng tuyến tính nhưng \(\beta\) lớn, các phép đo ở kích thước nhỏ có thể gần như không đổi. Nếu dữ liệu vượt RAM, \(\varepsilon(n)\) có thể tăng mạnh và làm thời gian thực tế lệch khỏi mô hình CPU.

## 12. Ví dụ: khớp một vài phép đo có thể dẫn đến dự đoán sai

Giả sử đo được:

| Kích thước \(n\) | Thời gian |
|---:|---:|
| 1.000 | 2 ms |
| 2.000 | 4 ms |
| 4.000 | 8 ms |
| 8.000 | 16 ms |

Các điểm này gợi ý thời gian tỷ lệ tuyến tính với \(n\). Ta có thể đề xuất:

\[
t(n)\approx0.002n\text{ ms}
\]

với đơn vị \(n\) là phần tử.

Nhưng có nhiều lý do khiến dự đoán này sai ở \(n=1.000.000\):

- Các lần đo nhỏ nằm hoàn toàn trong cache, còn dữ liệu lớn phải đọc từ RAM.
- Thuật toán có một bước phụ chỉ kích hoạt khi vượt ngưỡng.
- Số phần tử thực tế được xử lý phụ thuộc phân phối dữ liệu, không chỉ \(n\).
- Benchmark chưa tính thời gian nạp dữ liệu hoặc cấp phát mảng.
- Các điểm đo bị làm tròn hoặc có sai số.

Ta nên đo thêm các kích thước lớn hơn, lặp lại phép đo, ghi cả bộ nhớ và I/O, rồi kiểm tra xem tỉ số thời gian khi tăng gấp đôi có ổn định hay không. Kết quả vẫn là bằng chứng thực nghiệm cho workload đã thử, không phải chứng minh độ phức tạp.

## 13. Vì sao vài giá trị không đủ để xác định bậc tiệm cận?

Ký pháp tiệm cận mô tả hành vi khi \(n\) đủ lớn. Một số hữu hạn điểm chỉ cho biết hành vi tại các chỉ số cụ thể.

Hai hàm có thể gần như giống nhau trong khoảng \(1\le n\le100\), nhưng khác nhau khi \(n\) lớn hơn. Ví dụ:

\[
f(n)=n^2,\qquad g(n)=n^2+10^{-9}n^4.
\]

Ở một số kích thước nhỏ, số hạng \(10^{-9}n^4\) có thể không đáng kể. Nhưng khi \(n\to\infty\):

\[
f(n)=\Theta(n^2),\qquad g(n)=\Theta(n^4).
\]

Hệ số nhỏ không thay đổi bậc tiệm cận nếu số hạng bậc cao hơn có hệ số dương cố định. Nó chỉ có thể đẩy điểm mà số hạng đó chi phối ra rất xa.

Một ví dụ khác:

\[
f(n)=n\log n,\qquad g(n)=n^{1.1}.
\]

Trên một khoảng hữu hạn, hai hàm có thể có giá trị khá gần nhau, nhưng về lâu dài \(n^{1.1}\) tăng nhanh hơn \(n\log n\). Không thể nhận diện chắc chắn bậc chỉ bằng một vài tỷ lệ đo trong vùng nhỏ.

## 14. Cách chuyển phỏng đoán thành chứng minh

Sau khi đoán được \(T(n)=g(n)\), cần kiểm tra nó với truy hồi và điều kiện cơ sở.

### 14.1. Thay trực tiếp vào truy hồi

Giả sử:

\[
T(n)=2T(n-1)+1,\qquad T(0)=0.
\]

Ta đoán nghiệm có dạng:

\[
T(n)=2^n-1.
\]

Thay vào vế phải:

\[
2(2^{n-1}-1)+1=2^n-1,
\]

đúng với biểu thức cần chứng minh nếu giả sử công thức đúng tại \(n-1\). Cụ thể, giả sử \(T(n-1)=2^{n-1}-1\), truy hồi cho \(T(n)=2^n-1\). Kiểm tra cơ sở:

\[
2^0-1=0=T(0).
\]

Như vậy công thức thỏa cả truy hồi và điều kiện cơ sở. Với truy hồi xác định duy nhất dãy theo quy nạp, ta đã có chứng minh.

### 14.2. Chứng minh bằng quy nạp

Một chứng minh quy nạp cần:

1. Cơ sở: kiểm tra công thức tại mọi giá trị cơ sở cần thiết.
2. Giả thiết quy nạp: giả sử công thức đúng cho các chỉ số nhỏ hơn cần dùng.
3. Bước quy nạp: dùng truy hồi để suy ra công thức tại chỉ số hiện tại.

Với truy hồi bậc \(r\), bước quy nạp có thể cần giả sử công thức đúng cho \(r\) giá trị trước đó, không chỉ một giá trị.

### 14.3. Chứng minh cận tiệm cận

Nếu mục tiêu chỉ là chứng minh \(T(n)=\Theta(g(n))\), không nhất thiết phải tìm công thức đóng chính xác. Ta có thể chứng minh:

\[
c_1g(n)\le T(n)\le c_2g(n)
\]

với các hằng số dương và mọi \(n\) đủ lớn. Phương pháp thay thế, quy nạp, cây đệ quy hoặc định lý Master có thể giúp thiết lập hai cận này.

Điểm quan trọng là phải chứng minh cận cho mọi \(n\) đủ lớn trong miền xét, không chỉ kiểm tra một bảng hữu hạn.

## 15. Dùng dữ liệu để bác bỏ giả thuyết

Một số liệu không đủ chứng minh một mô hình, nhưng có thể bác bỏ mô hình nếu mâu thuẫn với hệ quả bắt buộc của mô hình đó.

Ví dụ, nếu giả thuyết nói:

\[
T(n)=2T(n-1)
\]

với mọi \(n\ge1\), thì tỉ số \(T(n)/T(n-1)\) phải bằng 2 ở mọi bước có mẫu số khác 0. Nếu một giá trị chính xác vi phạm quan hệ đó, giả thuyết bị bác bỏ.

Với dữ liệu thời gian đo có nhiễu, một tỉ số khác 2 không tự động bác bỏ mô hình \(2^n\), vì thời gian đo không phải số phép toán chính xác và có thể có chi phí cố định. Khi đó cần mô hình sai số hoặc khoảng tin cậy.

Ta nên dùng dữ liệu theo hai hướng:

- **Tạo giả thuyết:** tìm mô hình phù hợp để tiếp tục phân tích.
- **Kiểm tra hệ quả:** tìm dữ liệu hoặc trường hợp biên có thể làm mô hình thất bại.

Không nên chỉ tìm những điểm xác nhận điều mình đã đoán.

## 16. Thiết kế phép đo có khả năng phân biệt mô hình

Giả sử hai mô hình cùng khớp dữ liệu nhỏ:

\[
f(n)=n^2,\qquad g(n)=n^2+10^{-9}n^4.
\]

Đo thêm tại một kích thước gần vùng mà hai thành phần của \(g(n)\) có độ lớn tương đương:

\[
n^2\approx10^{-9}n^4
\quad\Longrightarrow\quad
n\approx\sqrt{10^9}.
\]

Một phép đo gần ngưỡng này có thể giúp phân biệt hai mô hình hơn là thêm nhiều điểm rất nhỏ. Đây là ý tưởng chọn thí nghiệm để kiểm tra giả thuyết, thay vì chỉ thu thập dữ liệu theo một dãy tùy ý.

Trong thực tế, ta có thể:

1. Chọn các kích thước trải trên nhiều bậc độ lớn.
2. Đo nhiều lần ở mỗi kích thước.
3. Dùng cùng cấu trúc dữ liệu và phân phối đầu vào.
4. Ghi trung vị, phân vị và độ dao động.
5. Theo dõi RAM, cấp phát, I/O và số luồng.
6. Chọn thêm kích thước ở vùng các mô hình dự đoán khác nhau rõ nhất.
7. Giữ lại một số kích thước chưa dùng khi khớp để kiểm tra dự đoán.

Một mô hình tốt cần dự đoán được dữ liệu chưa dùng để xây dựng nó. Tuy nhiên, dự đoán tốt trên mẫu kiểm tra vẫn là bằng chứng thực nghiệm, không phải chứng minh toán học cho mọi kích thước.

## 17. Những điều kiện giúp suy đoán đáng tin hơn

Suy đoán từ dữ liệu sẽ hữu ích hơn khi ta biết trước một phần cấu trúc:

- Thuật toán có một số lượng lời gọi đệ quy xác định.
- Kích thước mỗi bài toán con có quan hệ cụ thể với \(n\).
- Chi phí ở mỗi nút có cận đã biết.
- Hàm chi phí không âm và có thể chứng minh đơn điệu.
- Truy hồi thuộc một lớp đã xác định, chẳng hạn tuyến tính hệ số hằng.
- Có đủ điều kiện cơ sở cho bậc truy hồi.
- Dữ liệu đo đại diện cho workload cần dự đoán.
- Mô hình đã được kiểm tra trên các kích thước không dùng để khớp.

Những điều kiện này thu hẹp số mô hình có thể phù hợp. Nhưng mức độ kết luận vẫn phải tương ứng với bằng chứng: khớp tham số, kiểm tra thực nghiệm và chứng minh nghiệm là ba mức khác nhau.

## 18. Quy trình thực hành từ vài số liệu đến nghiệm có căn cứ

Khi được cung cấp một bảng giá trị hoặc thời gian chạy, có thể làm theo quy trình:

1. **Xác định đại lượng.** Đây là số phép toán, thời gian thực, bộ nhớ hay một giá trị của truy hồi toán học?
2. **Ghi miền chỉ số.** Các giá trị được đo tại \(n\) nào, có cách đều không và có đủ điều kiện cơ sở không?
3. **Quan sát mẫu.** Thử sai phân, tỉ số, tỉ số gấp đôi hoặc đồ thị log-log khi phù hợp.
4. **Đề xuất một số mô hình.** Ví dụ \(n\), \(n\log n\), \(n^2\), \(a^n\), hoặc một truy hồi tuyến tính.
5. **Nêu giả định.** Ghi rõ vì sao chọn lớp mô hình và tham số nào đã biết.
6. **Khớp trên một phần dữ liệu.** Giải hệ số hoặc ước lượng tham số bằng phương pháp phù hợp.
7. **Kiểm tra trên dữ liệu giữ lại.** So sánh dự đoán với các điểm chưa dùng khi khớp.
8. **Tìm phản ví dụ.** Xem mô hình có mâu thuẫn với mã nguồn, điều kiện cơ sở hoặc trường hợp biên không.
9. **Lập truy hồi từ thuật toán.** Đếm số lời gọi, kích thước bài toán con và chi phí kết hợp.
10. **Chứng minh nghiệm hoặc cận.** Dùng thay thế, quy nạp, cây đệ quy hoặc định lý phù hợp.
11. **Báo cáo mức chắc chắn.** Phân biệt kết quả đã chứng minh với dự đoán thực nghiệm và phần chưa xác định.

## 19. Những lỗi thường gặp

- **Ngoại suy từ quá ít điểm.** Một vài giá trị có thể khớp nhiều mô hình với hành vi dài hạn khác nhau.
- **Xem nội suy là phát hiện quy luật thật.** Đa thức nội suy luôn có thể đi qua một tập hữu hạn điểm phân biệt, nhưng chưa chắc mô tả dãy tiếp theo.
- **Nhầm sai phân hằng ở mẫu với sai phân hằng trên toàn dãy.** Muốn kết luận đa thức cần giả định hoặc chứng minh cho mọi chỉ số.
- **Dùng tỉ số gần hằng để khẳng định tăng trưởng mũ.** Nhiều hàm có tỉ số gần nhau trong một khoảng hữu hạn.
- **Bỏ qua chi phí cố định và nhiễu đo.** Thời gian thực nghiệm không nhất thiết tỷ lệ trực tiếp với số phép toán.
- **Không xác định lớp truy hồi trước khi khớp hệ số.** Số điểm đủ cho một mô hình đã chọn không chứng minh mô hình đó là đúng.
- **Dùng cùng dữ liệu để khớp và tự đánh giá.** Cần dữ liệu giữ lại hoặc kích thước mới để kiểm tra khả năng dự đoán.
- **Chỉ tìm bằng chứng xác nhận.** Một giả thuyết tốt cần được thử ở những trường hợp có khả năng bác bỏ nó.
- **Nhầm công thức đóng với độ phức tạp.** Công thức giá trị của dãy và số bước thực thi là hai hàm có thể khác nhau.
- **Không quay lại cấu trúc thuật toán.** Một đường cong phù hợp không thay thế việc đếm lời gọi và chi phí thực tế.

## 20. Tự kiểm tra

**Câu 1.** Bốn giá trị đầu \(1,2,4,8\) có chứng minh \(T(n)=2^n\) cho mọi \(n\) không?

**Đáp án:** Không. Chúng chỉ phù hợp với giả thuyết đó; có vô số cách mở rộng dãy trùng bốn giá trị rồi tăng trưởng khác.

**Câu 2.** Nếu đã biết nghiệm là đa thức bậc không quá 2, cần bao nhiêu điểm phân biệt để xác định đa thức?

**Đáp án:** Ba điểm phân biệt xác định duy nhất đa thức bậc không quá 2. Nhưng điều kiện “nghiệm là đa thức bậc không quá 2” phải được biết hoặc chứng minh độc lập.

**Câu 3.** Sai phân bậc hai hằng ở vài giá trị đầu cho biết điều gì?

**Đáp án:** Nó gợi ý một đa thức bậc hai trong lớp mô hình phù hợp, nhưng không chứng minh sai phân bậc hai sẽ hằng ở mọi chỉ số tiếp theo.

**Câu 4.** Nếu truy hồi tuyến tính bậc \(r\) đã biết hệ số, cần bao nhiêu giá trị ban đầu liên tiếp?

**Đáp án:** Cần \(r\) giá trị ban đầu để xác định dãy về sau, theo truy hồi bậc \(r\).

**Câu 5.** Vì sao thời gian benchmark không phải giá trị chính xác của truy hồi số phép toán?

**Đáp án:** Thời gian còn chịu ảnh hưởng của chi phí cố định, cache, cấp phát, I/O, runtime, đồng bộ và nhiễu hệ thống.

**Câu 6.** Cách nào chuyển một phỏng đoán nghiệm thành kết luận toán học?

**Đáp án:** Thay công thức vào truy hồi và kiểm tra điều kiện cơ sở, rồi chứng minh bằng quy nạp hoặc thiết lập các cận cần thiết.

---

Một vài số liệu có thể giúp ta nhận ra mẫu và đề xuất nghiệm, nhưng chúng không xác định duy nhất hành vi ở mọi kích thước. Hãy xem sai phân, tỉ số và đồ thị như công cụ tạo giả thuyết; nêu rõ lớp mô hình trước khi khớp tham số; dùng dữ liệu mới để kiểm tra khả năng dự đoán; và quay lại cấu trúc thuật toán để lập truy hồi. Chỉ khi công thức thỏa điều kiện cơ sở và được chứng minh cho toàn miền cần xét, phỏng đoán mới trở thành nghiệm có căn cứ.
