# Đa thức, siêu đa thức, hàm mũ và giai thừa

Khi kích thước đầu vào tăng, thời gian chạy và bộ nhớ của thuật toán có thể tăng theo những tốc độ rất khác nhau. Một thuật toán xử lý \(n^2\) thao tác thường vẫn có thể dùng được khi \(n\) tăng vừa phải; thuật toán cần \(2^n\) hoặc \(n!\) thao tác thường trở nên quá tốn kém chỉ sau khi kích thước đầu vào tăng thêm một lượng nhỏ. Phân biệt **đa thức**, **siêu đa thức**, **hàm mũ** và **giai thừa** giúp đánh giá khả năng mở rộng của giải pháp.

Các tên gọi này mô tả tốc độ tăng trưởng theo kích thước đầu vào \(n\). Chúng không tự nói lên thời gian thực tế trên một máy cụ thể, vì hằng số, phần cứng, cách cài đặt và cấu trúc dữ liệu cũng ảnh hưởng kết quả. Tuy nhiên, khi \(n\) đủ lớn, lớp tăng trưởng thường cho biết thuật toán sẽ mở rộng ra sao.

## 1. Đa thức

Một hàm đa thức theo \(n\) có dạng:

\[
p(n)=a_dn^d+a_{d-1}n^{d-1}+\cdots+a_1n+a_0
\]

Trong đó \(d\) là số nguyên không âm cố định và các hệ số \(a_i\) không phụ thuộc vào \(n\). Với đa thức có hệ số đầu bậc cao nhất dương, tốc độ tăng trưởng được quyết định bởi số hạng đó:

\[
p(n)\in\Theta(n^d)
\]

Ví dụ:

- \(7n+4\) có bậc tăng trưởng \(\Theta(n)\).
- \(3n^2+5n+10\) có bậc tăng trưởng \(\Theta(n^2)\).
- \(n^3-2n+8\) có bậc tăng trưởng \(\Theta(n^3)\).

Khi \(n\) lớn, các số hạng bậc thấp và hệ số hằng không làm thay đổi bậc tiệm cận. Vì vậy, trong phân tích thuật toán, ta thường tập trung vào số hạng bậc cao nhất.

### Thời gian đa thức

Một thuật toán có thời gian đa thức nếu tồn tại một hằng số \(k\ge0\) sao cho thời gian chạy bị chặn trên bởi \(O(n^k)\). Số mũ \(k\) phải cố định, không tăng theo kích thước đầu vào.

Ví dụ:

| Thời gian | Phân loại | Ghi chú |
|---|---|---|
| \(O(1)\) | Đa thức | Bị chặn bởi hằng số |
| \(O(\log n)\) | Đa thức | Vì \(\log n=O(n)\) |
| \(O(n)\) | Đa thức | Tuyến tính |
| \(O(n\log n)\) | Đa thức | Bị chặn bởi \(O(n^2)\) |
| \(O(n^2)\) | Đa thức | Bậc hai |
| \(O(n^5)\) | Đa thức | Bậc cao nhưng số mũ vẫn cố định |

Thời gian đa thức thường được xem là có khả năng mở rộng tốt hơn thời gian siêu đa thức hoặc hàm mũ. Tuy nhiên, không phải mọi thuật toán đa thức đều thực tế: \(n^{20}\) có thể tốn kém hơn nhiều so với \(2^n\) ở các kích thước nhỏ. Phân loại tiệm cận mô tả xu hướng khi đầu vào đủ lớn, không thay thế phép đo thực nghiệm.

### Ví dụ từ vòng lặp

Một vòng lặp chạy \(n\) lần và thực hiện công việc hằng số mỗi lượt có thời gian \(\Theta(n)\). Hai vòng lặp lồng nhau, mỗi vòng chạy \(n\) lần, thường tạo ra \(\Theta(n^2)\) thao tác:

    for i in range(n):
        for j in range(n):
            process(i, j)

Nếu có ba tầng vòng lặp độc lập cùng chạy \(n\) lần, số lần thực hiện thân trong cùng thường là \(\Theta(n^3)\). Số tầng lặp cố định tạo ra số mũ cố định, nên các ví dụ này có thời gian đa thức.

## 2. Siêu đa thức

Một hàm tăng trưởng **siêu đa thức** (*superpolynomial*) nếu nó tăng nhanh hơn mọi đa thức có bậc cố định. Với các hàm tăng không âm thường gặp trong phân tích thuật toán, có thể diễn đạt rằng với mọi hằng số \(k>0\):

\[
\lim_{n\to\infty}\frac{f(n)}{n^k}=\infty
\]

Tương đương, \(f(n)\in\omega(n^k)\) với mọi số mũ cố định \(k\). Điều quan trọng là số mũ của đa thức không được phép phụ thuộc vào \(n\).

### Ví dụ siêu đa thức

Một số ví dụ:

\[
2^{\sqrt n},\qquad n^{\log n},\qquad 2^{n^{0.9}}
\]

Các hàm này đều tăng nhanh hơn \(n^k\) với mọi \(k\) cố định khi \(n\) tiến tới vô hạn. Chúng không có cùng tốc độ với nhau, và cũng không nhất thiết là hàm mũ dạng \(c^n\).

Đặc biệt:

\[
n^{\log n}=2^{(\log n)^2}
\]

với logarit cơ số 2. Số mũ \(\log n\) tăng theo \(n\), nên \(n^{\log n}\) không phải đa thức có bậc cố định. Hàm này lớn hơn mọi \(n^k\) với \(k\) cố định, nhưng nhỏ hơn \(c^n\) với mọi hằng số \(c>1\) khi \(n\) đủ lớn.

### Siêu đa thức không đồng nghĩa với hàm mũ

Siêu đa thức là một nhóm rộng. Một hàm siêu đa thức có thể tăng chậm hơn hàm mũ \(2^{\Theta(n)}\). Chẳng hạn:

\[
2^{\sqrt n}
\]

lớn hơn mọi đa thức cố định, nhưng nhỏ hơn \(2^{cn}\) với mọi hằng số \(c>0\) khi \(n\) đủ lớn. Vì vậy, cần dùng đúng thuật ngữ:

- **Đa thức:** bị chặn bởi \(n^k\) với một số mũ cố định \(k\).
- **Siêu đa thức:** tăng nhanh hơn mọi \(n^k\) với \(k\) cố định.
- **Dưới hàm mũ:** có tốc độ tăng chậm hơn \(c^n\) với mọi cơ số cố định \(c>1\), trong cách phân loại thường dùng.

Một hàm có thể vừa siêu đa thức vừa dưới hàm mũ. Đây là trường hợp của \(2^{\sqrt n}\) và \(n^{\log n}\).

## 3. Hàm mũ

Hàm mũ điển hình có dạng:

\[
f(n)=a^n,\qquad a>1
\]

Trong đó cơ số \(a\) là hằng số lớn hơn 1. Một cách biểu diễn phổ biến trong phân tích thuật toán là \(2^{\Theta(n)}\). Thay đổi cơ số chỉ làm thay đổi hằng số trong số mũ:

\[
a^n=2^{n\log_2 a}
\]

Do đó, với \(a>1\) cố định, \(a^n\) thuộc lớp tăng trưởng mũ theo \(n\).

Hàm mũ tăng nhanh hơn mọi đa thức có bậc cố định:

\[
\lim_{n\to\infty}\frac{a^n}{n^k}=\infty
\qquad (a>1,\ k\text{ cố định})
\]

Ví dụ:

| \(n\) | \(2^n\) | \(3^n\) |
|---:|---:|---:|
| 5 | 32 | 243 |
| 10 | 1.024 | 59.049 |
| 20 | 1.048.576 | 3.486.784.401 |
| 30 | 1.073.741.824 | 205.891.132.094.649 |

Chỉ tăng \(n\) thêm 10 đã làm \(2^n\) tăng thêm hệ số 1.024. Đây là lý do các thuật toán mũ thường chỉ khả thi với đầu vào nhỏ, trừ khi có cấu trúc đặc biệt hoặc các kỹ thuật giảm không gian tìm kiếm.

### Ví dụ thuật toán có thời gian mũ

Một thuật toán thử mọi tập con của tập gồm \(n\) phần tử phải xét \(2^n\) tập con. Nếu mỗi tập con chỉ cần công việc đa thức theo \(n\), tổng thời gian vẫn có dạng:

\[
T(n)=2^n\cdot\operatorname{poly}(n)
=2^{\Theta(n)}
\]

Một ví dụ khác là thuật toán quay lui có hai lựa chọn độc lập ở mỗi bước và có thể đi sâu \(n\) bước. Cây tìm kiếm có thể có số nút tỷ lệ với \(2^n\), dù cận thực tế còn phụ thuộc vào việc cắt tỉa và cấu trúc dữ liệu.

Không phải mọi thuật toán có nhánh đều là hàm mũ. Nếu số nhánh bị giới hạn hoặc nhiều nhánh được loại bỏ nhờ một lập luận đúng đắn, số trạng thái thực sự cần xét có thể nhỏ hơn đáng kể.

## 4. Giai thừa

Giai thừa của số nguyên không âm \(n\), ký hiệu \(n!\), là tích của tất cả số nguyên dương không lớn hơn \(n\):

\[
n!=1\cdot2\cdot3\cdots(n-1)\cdot n
\]

Theo quy ước:

\[
0!=1,\qquad 1!=1
\]

Giai thừa có thể viết theo truy hồi:

\[
n!=n\cdot(n-1)!
\]

Các giá trị tăng rất nhanh:

| \(n\) | \(n!\) |
|---:|---:|
| 3 | 6 |
| 5 | 120 |
| 8 | 40.320 |
| 10 | 3.628.800 |
| 12 | 479.001.600 |
| 15 | 1.307.674.368.000 |

### Công thức Stirling

Để ước lượng giai thừa khi \(n\) lớn, ta dùng công thức Stirling:

\[
n!\sim\sqrt{2\pi n}\left(\frac ne\right)^n
\]

Ký hiệu \(\sim\) nghĩa là tỉ số hai vế tiến tới 1 khi \(n\) tiến tới vô hạn. Bỏ qua các hệ số và nhân tử tăng chậm hơn, ta có:

\[
\log(n!)=\Theta(n\log n)
\]

và:

\[
n!=2^{\Theta(n\log n)}
\]

Vì vậy, giai thừa tăng nhanh hơn \(c^n\) với mọi cơ số cố định \(c>1\), nhưng chậm hơn \(n^n\). Giai thừa thường được gọi là tăng trưởng giai thừa (*factorial growth*), một lớp riêng rất lớn trong các phân loại độ phức tạp.

### Ví dụ thuật toán có thời gian giai thừa

Nếu một thuật toán liệt kê tất cả hoán vị của \(n\) phần tử, nó phải tạo ra \(n!\) hoán vị. Chỉ riêng số kết quả đã là \(n!\); nếu mỗi hoán vị còn cần \(O(n)\) thao tác để tạo hoặc kiểm tra, tổng thời gian là:

\[
T(n)=O(n\cdot n!)
\]

Đây là dạng chi phí thường gặp trong vét cạn bài toán tìm thứ tự tối ưu, chẳng hạn thử mọi thứ tự thăm các thành phố trong một cách giải trực tiếp cho bài toán người du lịch. Các thuật toán tốt hơn có thể giảm đáng kể số trường hợp phải xét, nhưng việc liệt kê mọi hoán vị vẫn có quy mô giai thừa.

## 5. So sánh tốc độ tăng trưởng

Với các hằng số \(k>0\), \(a>1\), và khi \(n\) đủ lớn, một thứ tự tăng trưởng điển hình là:

\[
\log n
\ll n^k
\ll 2^{\sqrt n}
\ll a^n
\ll n!
\ll n^n
\]

Ký hiệu \(\ll\) ở đây biểu thị hàm bên trái tăng chậm hơn hàm bên phải theo nghĩa tỉ số tiến về 0. Dãy này minh họa một số mốc phổ biến, không có nghĩa mọi hàm siêu đa thức đều nằm đúng tại vị trí \(2^{\sqrt n}\).

Có thể xem các lớp chính như sau:

| Lớp tăng trưởng | Ví dụ | Nhận xét |
|---|---|---|
| Đa thức | \(n^2,\ n^5,\ n\log n\) | Số mũ đa thức cố định |
| Siêu đa thức dưới mũ | \(2^{\sqrt n},\ n^{\log n}\) | Nhanh hơn mọi đa thức cố định nhưng chậm hơn \(c^n\) với \(c>1\) cố định |
| Hàm mũ | \(2^n,\ 3^n,\ 1.5^n\) | Cơ số cố định lớn hơn 1 |
| Giai thừa | \(n!,\ n\cdot n!\) | Tăng nhanh hơn mọi \(c^n\) với \(c\) cố định |
| Siêu mũ theo cách gọi thông dụng | \(n^n\) | \(n\) cũng xuất hiện trong cơ số |

Một cách so sánh hữu ích là lấy logarit. Logarit giữ nguyên thứ tự tăng trưởng đối với các hàm dương, đồng thời biến tích thành tổng và lũy thừa thành phép nhân:

\[
\log(a^n)=n\log a
\]

\[
\log(n!)=\Theta(n\log n)
\]

\[
\log(n^n)=n\log n
\]

Từ công thức Stirling, ta còn có:

\[
\log(n!)=n\log n-n+O(\log n)
\]

trong khi \(\log(n^n)=n\log n\). Số hạng hiệu chỉnh \(-n\) giải thích vì sao \(n!\) nhỏ hơn \(n^n\), dù cả hai đều có dạng tổng quát \(2^{\Theta(n\log n)}\).

## 6. Ý nghĩa đối với khả năng mở rộng của thuật toán

Giả sử một phép toán cơ bản mất một đơn vị thời gian. Bỏ qua chi phí hệ thống, số thao tác cần thiết có thể tạo ra khác biệt rất lớn:

- Thuật toán \(O(n^2)\) tăng thời gian xấp xỉ 4 lần khi kích thước đầu vào tăng gấp đôi.
- Thuật toán \(O(2^n)\) tăng số thao tác gấp đôi khi \(n\) tăng thêm 1.
- Thuật toán \(O(n!)\) tăng số trường hợp theo hệ số \(n+1\) khi chuyển từ \(n!\) sang \((n+1)!\).

Ví dụ, khi tăng đầu vào từ 10 lên 20:

- \(n^2\) tăng từ 100 lên 400, tức 4 lần.
- \(2^n\) tăng từ 1.024 lên 1.048.576, tức 1.024 lần.
- \(n!\) tăng từ 3.628.800 lên 2.432.902.008.176.640.000, tức \(11\cdot12\cdots20\) lần.

Các tỷ lệ này giải thích vì sao thuật toán vét cạn thường chỉ phù hợp với đầu vào nhỏ. Nếu bài toán có thể được giải bằng thuật toán đa thức, việc tìm cấu trúc để tránh liệt kê mọi trường hợp thường mang lại khác biệt lớn khi dữ liệu tăng.

Tuy nhiên, bậc tăng trưởng không phải yếu tố duy nhất. Một thuật toán \(O(n^3)\) với hằng số nhỏ và dữ liệu liên tục trong bộ nhớ có thể chạy nhanh hơn một thuật toán \(O(n\log n)\) có chi phí I/O lớn ở quy mô thực tế. Cần kết hợp phân tích tiệm cận với đo thực nghiệm, mô hình chi phí và giới hạn bộ nhớ.

## 7. Phân biệt số mũ cố định và số mũ phụ thuộc đầu vào

Khi phân loại thuật toán, phải kiểm tra số mũ có phải hằng số hay không:

\[
n^3
\]

là đa thức vì số mũ 3 cố định. Trong khi đó:

\[
n^{\log n}
\]

là siêu đa thức vì số mũ tăng theo \(n\). Không thể gọi mọi biểu thức dạng \(n^{(\cdot)}\) là đa thức; số mũ phải được cố định độc lập với kích thước đầu vào.

Tương tự, \(2^{3n}\) vẫn là hàm mũ theo \(n\), vì \(2^{3n}=8^n\). Nhưng \(2^{\log n}=n\) lại là đa thức (với logarit cơ số 2). Hãy rút gọn biểu thức trước khi phân loại để tránh nhầm lẫn do hình thức viết.

## 8. Quy trình phân loại một hàm thời gian

Khi được cho một hàm \(T(n)\), có thể thực hiện theo trình tự:

1. Xác định \(n\) đo kích thước gì: số phần tử, số bit hay một tham số khác.
2. Rút gọn biểu thức, loại bỏ các hệ số hằng và các số hạng bậc thấp khi xét tốc độ tiệm cận.
3. Nếu biểu thức là đa thức hoặc bị chặn bởi \(n^k\) với \(k\) cố định, phân loại là đa thức.
4. Nếu nó tăng nhanh hơn mọi \(n^k\) cố định, phân loại là siêu đa thức.
5. Kiểm tra xem có dạng \(a^n\) với \(a>1\) cố định hay không để nhận diện hàm mũ.
6. Nếu có tích \(1\cdot2\cdots n\), nhận diện \(n!\) và dùng Stirling để ước lượng.
7. So sánh các biểu thức bằng giới hạn tỉ số hoặc logarit nếu thứ tự chưa rõ.

Ví dụ:

| Hàm \(T(n)\) | Phân loại |
|---|---|
| \(4n^3+2n+1\) | Đa thức, \(\Theta(n^3)\) |
| \(n^{\log n}\) | Siêu đa thức dưới mũ |
| \(2^{\sqrt n}\) | Siêu đa thức dưới mũ |
| \(5^n\) | Hàm mũ |
| \(n!\) | Giai thừa |
| \(n^n\) | Siêu mũ theo cách gọi thông dụng |

## 9. Những lỗi thường gặp

- **Coi số mũ tăng theo \(n\) là hằng số:** \(n^{\log n}\) không phải thời gian đa thức.
- **Đồng nhất siêu đa thức với hàm mũ:** \(2^{\sqrt n}\) là siêu đa thức nhưng dưới mũ theo \(n\).
- **Quên cơ số phải cố định:** \(a^n\) là hàm mũ khi \(a>1\) là hằng số; \(n^n\) có cơ số phụ thuộc đầu vào.
- **Đánh giá giai thừa như một hàm mũ cơ số cố định:** theo Stirling, \(n!\) tăng nhanh hơn \(a^n\) với mọi \(a>1\) cố định.
- **Chỉ nhìn bậc tiệm cận để quyết định hiệu năng thực tế:** hằng số, bộ nhớ, I/O và đặc điểm dữ liệu cũng ảnh hưởng thời gian chạy.
- **Không xác định kích thước đầu vào:** thời gian đa thức theo số bit có thể khác hẳn thời gian đa thức theo giá trị số học của một số nguyên.

Phân loại đúng tốc độ tăng trưởng giúp dự đoán giới hạn mở rộng và chọn hướng thiết kế thuật toán. Đặc biệt, cần tách rõ đa thức với siêu đa thức, siêu đa thức dưới mũ với hàm mũ, và hàm mũ với giai thừa để diễn giải chính xác chi phí khi kích thước đầu vào tăng.
