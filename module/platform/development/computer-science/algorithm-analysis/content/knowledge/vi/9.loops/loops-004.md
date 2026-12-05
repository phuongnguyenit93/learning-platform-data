# Vòng lặp tam giác và các cận phụ thuộc chỉ số ngoài

Khi phân tích hai vòng lặp lồng nhau, ta thường gặp trường hợp số lượt của vòng trong phụ thuộc vào giá trị hiện tại của vòng ngoài. Ví dụ, vòng ngoài chạy từ 1 đến n, còn vòng trong chạy từ 1 đến i. Ở lượt ngoài thứ nhất, vòng trong chỉ chạy một lần; ở lượt tiếp theo, nó chạy hai lần; số lượt tiếp tục tăng dần. Miền các cặp (i,j) tạo thành một vùng tam giác, vì vậy dạng vòng lặp này thường được gọi là **vòng lặp tam giác**.

Đếm số lượt của vòng lặp tam giác đòi hỏi lập tổng theo chỉ số ngoài. Không thể luôn lấy số lượt tối đa của vòng trong rồi nhân với số lượt vòng ngoài, vì cách đó có thể tạo ra một cận trên quá lỏng. Ta cần biểu diễn chính xác số lượt theo từng giá trị i, sau đó tính hoặc chặn tổng.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, xác suất và phân tích khấu hao. Bài học này thuộc chương **Vòng lặp** và tập trung vào vòng lặp tam giác, các cận dưới và cận trên phụ thuộc chỉ số ngoài, cùng cách chuyển miền lặp thành tổng để xác định độ phức tạp.

Sau bài học, bạn có thể:

- Nhận diện miền lặp hình chữ nhật và miền lặp tam giác.
- Viết tổng số lượt thực hiện của vòng trong theo chỉ số vòng ngoài.
- Phân tích các cận dạng j ≤ i, j ≤ n-i, j ≤ i², j ≤ n/i và j ≤ log i.
- Tính tổng chính xác hoặc ước lượng bậc tiệm cận của số lượt lặp.
- Phân tích vòng lặp nhiều tầng có cận phụ thuộc lẫn nhau.
- Tránh các lỗi thường gặp khi thay cận biến thiên bằng cận lớn nhất hoặc bỏ qua chi phí của thân vòng lặp.

## 1. Từ vòng lặp hình chữ nhật đến vòng lặp tam giác

Xét hai đoạn giả mã:

**Vòng lặp hình chữ nhật**

    for i = 1 to n:
        for j = 1 to n:
            work(i, j)

**Vòng lặp tam giác**

    for i = 1 to n:
        for j = 1 to i:
            work(i, j)

Ở vòng lặp hình chữ nhật, mỗi giá trị i đều đi kèm n giá trị j. Tổng số lần gọi work là:

\[
T(n)=\sum_{i=1}^{n}n=n^2
\]

Ở vòng lặp tam giác, số lượt vòng trong bằng i, nên:

\[
T(n)=\sum_{i=1}^{n}i
\]

Dùng công thức tổng các số nguyên liên tiếp:

\[
T(n)=\frac{n(n+1)}{2}
\]

Cả hai đều có độ phức tạp \(\Theta(n^2)\), dù số lượt chính xác khác nhau. Vòng lặp tam giác thực hiện gần một nửa số lượt của vòng lặp hình chữ nhật, nhưng hệ số 1/2 không làm thay đổi bậc tiệm cận.

### 1.1. Hình dung miền các cặp chỉ số

Với vòng lặp 1 ≤ i ≤ n, 1 ≤ j ≤ i, các cặp được thực hiện là:

| i | Các giá trị j |
|---:|---|
| 1 | 1 |
| 2 | 1, 2 |
| 3 | 1, 2, 3 |
| 4 | 1, 2, 3, 4 |
| ... | ... |
| n | 1, 2, ..., n |

Có thể xem mỗi cặp (i,j) là một điểm trong mặt phẳng nguyên. Điều kiện j ≤ i chỉ lấy các điểm nằm dưới đường chéo j = i trong hình vuông 1 ≤ i,j ≤ n. Vì vậy, số điểm tăng theo tổng tam giác.

Một cách nhìn khác là đếm theo cột thay vì theo hàng. Với mỗi j, chỉ số i chạy từ j đến n. Do đó:

\[
\sum_{i=1}^{n}\sum_{j=1}^{i}1
=
\sum_{j=1}^{n}\sum_{i=j}^{n}1
\]

Hai cách cộng đều đếm cùng một tập cặp chỉ số và cho cùng kết quả.

## 2. Công thức tổng quát cho hai vòng lặp phụ thuộc

Xét cấu trúc:

    for i = a to b:
        for j = L(i) to U(i):
            work(i, j)

Giả sử các cận là số nguyên và bước nhảy của hai vòng lặp bằng 1. Với một giá trị i, số lượt của vòng trong là:

\[
N_i=\max(0,U(i)-L(i)+1)
\]

Hàm max xử lý trường hợp cận dưới lớn hơn cận trên, khi đó vòng trong không chạy lượt nào.

Nếu mỗi lần thực hiện thân vòng lặp có chi phí \(\Theta(1)\), tổng số lần thực hiện thân là:

\[
T(n)=\sum_{i=a}^{b}N_i
=
\sum_{i=a}^{b}\max(0,U(i)-L(i)+1)
\]

Cần cộng thêm chi phí kiểm tra điều kiện và cập nhật biến điều khiển. Với vòng lặp thông thường, các chi phí điều khiển này thường có cùng bậc hoặc nhỏ hơn tổng số lượt thân. Nếu vòng trong rỗng ở nhiều giá trị i, vẫn cần tính chi phí khởi tạo và kiểm tra vòng trong cho mỗi lượt ngoài.

Nếu chi phí thân phụ thuộc cả i và j, gọi c(i,j) là số thao tác hoặc chi phí tại cặp chỉ số đó. Khi ấy:

\[
T(n)=\Theta\left(
(b-a+1)+\sum_{i=a}^{b}\sum_{j=L(i)}^{U(i)}c(i,j)
\right)
\]

Công thức này giả sử việc khởi tạo, kiểm tra và cập nhật vòng lặp có chi phí hằng số mỗi lần. Khi có truy cập dữ liệu, I/O hoặc lời gọi thủ tục với chi phí không hằng số, cần đưa chi phí thực tế vào c(i,j).

### 2.1. Quy trình đếm

Với một vòng lặp lồng nhau có cận phụ thuộc, hãy làm theo thứ tự:

1. Xác định miền giá trị của chỉ số ngoài.
2. Với mỗi giá trị chỉ số ngoài i, xác định cận dưới và cận trên của chỉ số trong.
3. Tính số lượt của vòng trong bằng cận trên trừ cận dưới cộng 1, nếu miền không rỗng.
4. Cộng số lượt trên mọi giá trị i.
5. Nếu thân vòng lặp không có chi phí hằng số, thay số lượt bằng tổng chi phí theo từng cặp chỉ số.
6. Rút gọn tổng và xác định bậc tiệm cận.

Cách làm này giúp tránh việc đoán độ phức tạp chỉ bằng cách nhìn thấy hai vòng lặp.

## 3. Dạng cơ bản: cận trong bằng chỉ số ngoài

Xét thuật toán:

    for i = 1 to n:
        for j = 1 to i:
            work()

Số lượt vòng trong ở lượt ngoài i là i. Do đó:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
\]

Với n ≥ 1:

\[
\frac{n^2}{2}
\leq
\frac{n(n+1)}{2}
\leq n^2
\]

Vì vậy:

\[
T(n)=\Theta(n^2)
\]

Đây là chứng minh có cả cận dưới và cận trên. Số lượt chính xác là n(n+1)/2, nhưng khi phân tích tiệm cận, ta chỉ cần biết nó tăng theo bình phương của n.

### 3.1. Cận dưới bắt đầu từ 0

Nếu vòng trong chạy từ 0 đến i:

    for i = 1 to n:
        for j = 0 to i:
            work()

Số lượt tại i là i+1. Tổng:

\[
T(n)=\sum_{i=1}^{n}(i+1)
=\frac{n(n+1)}{2}+n
=\frac{n(n+3)}{2}
\]

Vẫn có:

\[
T(n)=\Theta(n^2)
\]

Thay đổi cận dưới hoặc tính cả hai đầu mút làm thay đổi số hạng bậc thấp hay hệ số, nhưng không nhất thiết thay đổi bậc tiệm cận.

### 3.2. Cận trên bằng một bội của chỉ số ngoài

Nếu vòng trong chạy từ 1 đến 3i, số lượt ở lượt ngoài i là 3i:

\[
T(n)=\sum_{i=1}^{n}3i
=3\frac{n(n+1)}{2}
=\Theta(n^2)
\]

Với mọi hằng số c > 0, tổng \(\sum_{i=1}^{n}ci\) vẫn có bậc \(\Theta(n^2)\). Hệ số hằng số không làm thay đổi tốc độ tăng trưởng tiệm cận.

## 4. Dạng tam giác ngược: cận trong bằng n trừ chỉ số ngoài

Xét:

    for i = 1 to n:
        for j = i to n:
            work()

Với mỗi i, vòng trong chạy qua i,i+1,...,n, nên có:

\[
N_i=n-i+1
\]

Tổng số lượt:

\[
T(n)=\sum_{i=1}^{n}(n-i+1)
\]

Đổi biến k = n-i+1, ta có:

\[
T(n)=\sum_{k=1}^{n}k
=\frac{n(n+1)}{2}
=\Theta(n^2)
\]

Ở lượt ngoài đầu tiên, vòng trong chạy n lần. Ở lượt cuối, vòng trong chỉ chạy một lần. Số lượt giảm dần thay vì tăng dần, nhưng tổng vẫn là số tam giác.

Một biến thể:

    for i = 0 to n - 1:
        for j = 0 to n - i - 1:
            work()

Số lượt tại i là n-i, nên:

\[
T(n)=\sum_{i=0}^{n-1}(n-i)
=\sum_{k=1}^{n}k
=\Theta(n^2)
\]

### 4.1. Đếm cùng một miền theo thứ tự khác

Với điều kiện 1 ≤ j ≤ i ≤ n, ta có thể đổi thứ tự cộng:

\[
\sum_{i=1}^{n}\sum_{j=1}^{i}1
=
\sum_{j=1}^{n}\sum_{i=j}^{n}1
\]

Vế trái tương ứng với vòng ngoài i, vòng trong j. Vế phải tương ứng với việc cố định j rồi đếm i từ j đến n.

Điều này giải thích vì sao hai đoạn giả mã sau thực hiện cùng số lần gọi thân:

    for i = 1 to n:
        for j = 1 to i:
            work(i, j)

    for j = 1 to n:
        for i = j to n:
            work(i, j)

Nếu work chỉ đếm hoặc xử lý độc lập từng cặp, hai thứ tự duyệt có cùng miền chỉ số. Tuy nhiên, nếu thân vòng lặp có phụ thuộc dữ liệu hoặc cập nhật trạng thái mà thứ tự thực hiện ảnh hưởng kết quả, không được đổi thứ tự vòng lặp mà chưa chứng minh tính tương đương.

## 5. Cận phụ thuộc theo lũy thừa của chỉ số ngoài

Không phải mọi vòng lặp tam giác đều có số lượt tăng tuyến tính theo i. Xét:

    for i = 1 to n:
        for j = 1 to i * i:
            work()

Số lượt vòng trong ở lượt i là i². Tổng:

\[
T(n)=\sum_{i=1}^{n}i^2
\]

Dùng công thức tổng bình phương:

\[
T(n)=\frac{n(n+1)(2n+1)}{6}
\]

Với n ≥ 1, ta có:

\[
\frac{n^3}{3}
\leq
\frac{n(n+1)(2n+1)}{6}
\leq n^3
\]

Suy ra:

\[
T(n)=\Theta(n^3)
\]

### 5.1. Quy tắc tổng quát

Với hằng số p ≥ 0, xét:

    for i = 1 to n:
        for j = 1 to floor(i^p):
            work()

Số lượt vòng trong ở lượt i xấp xỉ i^p. Tổng có dạng:

\[
T(n)=\sum_{i=1}^{n}\lfloor i^p\rfloor
\]

Với p > 0, tổng có bậc:

\[
T(n)=\Theta(n^{p+1})
\]

Nếu p = 0, mỗi lượt ngoài có số lượt trong bằng 1 và tổng là \(\Theta(n)\), cũng phù hợp với biểu thức \(n^{p+1}\).

Lý do trực quan: có n số hạng, mỗi số hạng không vượt quá n^p, nên tổng là \(O(n^{p+1})\). Để có cận dưới, xét nửa cuối các chỉ số, từ khoảng n/2 đến n. Có \(\Theta(n)\) số hạng và mỗi số hạng có bậc \(\Theta(n^p)\), nên tổng ít nhất là \(\Omega(n^{p+1})\).

Vì vậy, khi cận vòng trong tăng theo i^p, số lượt tổng thể thường tăng theo một lũy thừa có số mũ lớn hơn p một đơn vị.

## 6. Cận phụ thuộc theo logarit

Xét:

    for i = 1 to n:
        for j = 1 to floor(log2(i)):
            work()

Số lượt vòng trong ở lượt i là \(\lfloor\log_2 i\rfloor\). Tổng:

\[
T(n)=\sum_{i=1}^{n}\lfloor\log_2 i\rfloor
\]

Mỗi số hạng không vượt quá \(\log_2 n\), nên:

\[
T(n)\leq n\log_2 n
\]

Do đó T(n) = O(n log n).

Để có cận dưới, xét các chỉ số i từ \(\lceil\sqrt n\rceil\) đến n. Có \(\Theta(n)\) chỉ số trong đoạn này. Với mỗi chỉ số:

\[
\log_2 i\geq \log_2\sqrt n
=\frac12\log_2 n
\]

Bỏ qua ảnh hưởng làm tròn ở các kích thước đủ lớn, mỗi lượt ngoài trong đoạn này có ít nhất một hằng số nhân với log n lượt trong. Vì vậy:

\[
T(n)=\Omega(n\log n)
\]

Kết hợp hai phía:

\[
T(n)=\Theta(n\log n)
\]

Ví dụ này cho thấy một vòng lặp trong có cận tăng chậm vẫn có thể tạo ra tổng lớn hơn tuyến tính khi được thực hiện ở mỗi lượt của vòng ngoài.

## 7. Cận phụ thuộc theo nghịch đảo: tổng điều hòa

Một dạng đáng chú ý là:

    for i = 1 to n:
        for j = 1 to floor(n / i):
            work()

Số lượt vòng trong ở lượt i là \(\lfloor n/i\rfloor\). Tổng:

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac{n}{i}\right\rfloor
\]

Dùng bất đẳng thức:

\[
\frac{n}{2i}\leq
\left\lfloor\frac{n}{i}\right\rfloor
\leq\frac{n}{i}
\]

với 1 ≤ i ≤ n. Bất đẳng thức dưới đúng vì n/i ≥ 1 và \(\lfloor x\rfloor\geq x/2\) với mọi x ≥ 1.

Cộng theo i:

\[
\frac n2\sum_{i=1}^{n}\frac1i
\leq T(n)\leq
n\sum_{i=1}^{n}\frac1i
\]

Tổng điều hòa \(H_n=\sum_{i=1}^{n}1/i\) có bậc \(\Theta(\log n)\). Do đó:

\[
T(n)=\Theta(n\log n)
\]

Đây là ví dụ quan trọng: số lượt vòng trong giảm theo 1/i, nhưng tổng của các cận đó vẫn tạo ra một hệ số logarit.

### 7.1. Vì sao không thể lấy cận lớn nhất nhân n?

Cận lớn nhất của vòng trong là n, tại i=1. Nếu lấy n nhân với n lượt ngoài, ta nhận được O(n²). Cận này đúng nhưng không chặt.

Tổng thực tế là:

\[
n+\frac n2+\frac n3+\cdots+\frac nn
\]

và có bậc \(\Theta(n\log n)\), nhỏ hơn n² về tốc độ tăng trưởng.

Bài học: nhân số lượt vòng ngoài với số lượt tối đa của vòng trong có thể cho một cận trên hợp lệ, nhưng thường bỏ qua cấu trúc thay đổi của cận. Muốn có kết quả chặt, hãy cộng số lượt theo từng giá trị của chỉ số ngoài.

## 8. Khi chi phí trong thân phụ thuộc chỉ số trong

Đếm số lượt chưa đủ nếu mỗi lượt thực hiện lượng công việc khác nhau.

Xét:

    for i = 1 to n:
        for j = 1 to i:
            work(j)

Giả sử work(j) có chi phí \(\Theta(j)\). Chi phí của lượt ngoài i là:

\[
\sum_{j=1}^{i}\Theta(j)=\Theta(i^2)
\]

Tổng toàn bộ:

\[
T(n)=\sum_{i=1}^{n}\Theta(i^2)
=\Theta(n^3)
\]

Nếu chỉ đếm số lần gọi work, ta sẽ nhận \(\Theta(n^2)\), nhưng đó không phải tổng số thao tác bên trong work.

### 8.1. Chi phí là tổng của i và j

Giả sử mỗi cặp (i,j) tốn \(\Theta(i+j)\):

    for i = 1 to n:
        for j = 1 to i:
            work_in_proportion_to(i + j)

Tổng chi phí:

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}(i+j)
\]

Tách tổng:

\[
T(n)=
\sum_{i=1}^{n}\left(
\sum_{j=1}^{i}i+
\sum_{j=1}^{i}j
\right)
\]

Với mỗi i:

\[
\sum_{j=1}^{i}i=i^2
\]

và:

\[
\sum_{j=1}^{i}j=\frac{i(i+1)}2
\]

Do đó tổng có bậc \(\sum_i i^2=\Theta(n^3)\). Vậy T(n) = \(\Theta(n^3)\).

### 8.2. Mô hình tổng chi phí tổng quát

Nếu vòng ngoài chạy i = 1,...,n, vòng trong chạy j = L(i),...,U(i), và chi phí mỗi lần là c(i,j), hãy dùng:

\[
T(n)=
\sum_{i=1}^{n}
\sum_{j=L(i)}^{U(i)}c(i,j)
\]

Nếu có các nhánh điều kiện, có thể phân tích riêng từng miền chỉ số hoặc dùng cận trên và cận dưới cho c(i,j). Sau đó cộng các phần theo đúng miền mà chúng được thực hiện.

## 9. Vòng lặp ba tầng với cận phụ thuộc lẫn nhau

Xét:

    for i = 1 to n:
        for j = 1 to i:
            for k = 1 to j:
                work()

Với một i cố định, vòng j chạy từ 1 đến i. Với mỗi j, vòng k chạy j lần. Số lượt ở lớp ngoài tương ứng là:

\[
\sum_{j=1}^{i}j=\frac{i(i+1)}2
\]

Tổng số lượt toàn bộ:

\[
T(n)=\sum_{i=1}^{n}\frac{i(i+1)}2
\]

Tách tổng:

\[
T(n)=\frac12\left(
\sum_{i=1}^{n}i^2+
\sum_{i=1}^{n}i
\right)
\]

Dùng công thức tổng bình phương và tổng số nguyên liên tiếp:

\[
T(n)=\frac{n(n+1)(n+2)}6
\]

Vì vậy:

\[
T(n)=\Theta(n^3)
\]

### 9.1. Cách nhìn bằng số bộ ba chỉ số

Vòng lặp thực hiện các bộ ba:

\[
1\leq k\leq j\leq i\leq n
\]

Đây là một miền ba chiều có số điểm nguyên bằng \(n(n+1)(n+2)/6\). Cách đếm theo tổng lồng nhau và cách đếm số bộ ba cho cùng kết quả.

Với các vòng lặp nhiều tầng, cận của mỗi chỉ số có thể phụ thuộc vào một hoặc nhiều chỉ số phía ngoài. Cần giữ đúng quan hệ phụ thuộc khi lập tổng. Không thể tự động thay mọi cận bằng n, vì điều đó có thể biến miền tam giác hoặc miền đơn điệu thành một hình hộp lớn hơn và làm cận bị lỏng.

## 10. Đổi thứ tự tổng để đơn giản hóa

Một tổng lồng nhau có thể được tính theo nhiều thứ tự nếu ta vẫn đếm đúng cùng một tập điểm và tổng hữu hạn. Với miền hữu hạn, việc đổi thứ tự cộng là hợp lệ về mặt đại số.

Ví dụ:

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}1
\]

Đổi thứ tự:

\[
T(n)=\sum_{j=1}^{n}\sum_{i=j}^{n}1
\]

Tính theo j, số giá trị i là n-j+1, nên:

\[
T(n)=\sum_{j=1}^{n}(n-j+1)
=\frac{n(n+1)}2
\]

Đôi khi một thứ tự tổng làm số hạng đơn giản hơn hoặc giúp nhận ra tổng quen thuộc. Với các miền phức tạp, có thể vẽ miền chỉ số hoặc mô tả nó bằng các bất đẳng thức trước khi đổi thứ tự.

**Lưu ý về chương trình:** đổi thứ tự cộng trong phép phân tích không tự động có nghĩa được phép đổi thứ tự thực thi hai vòng lặp trong mã. Nếu các lần lặp có phụ thuộc dữ liệu, cập nhật chung hoặc tác dụng phụ, đổi thứ tự chạy có thể thay đổi kết quả. Ta chỉ đang đổi cách đếm cùng một tập thao tác.

## 11. Cận trên nhanh và khi nào nó quá lỏng

Một cách ước lượng đơn giản là lấy số lượt vòng ngoài nhân với số lượt tối đa của vòng trong. Nếu vòng ngoài chạy n lần và vòng trong chạy không quá n lần, tổng không vượt quá n². Đây là cận trên đúng cho nhiều vòng lặp tam giác.

Tuy nhiên, cận này không phải lúc nào cũng chặt:

| Cận vòng trong | Tổng chính xác hoặc tương đương | Cận chặt |
|---|---|---|
| j = 1,...,i | \(\sum i\) | \(\Theta(n^2)\) |
| j = 1,...,i² | \(\sum i^2\) | \(\Theta(n^3)\) |
| j = 1,...,\(\lfloor n/i\rfloor\) | n lần tổng điều hòa theo bậc | \(\Theta(n\log n)\) |
| j = 1,...,\(\lfloor\log i\rfloor\) | tổng log i theo bậc | \(\Theta(n\log n)\) |

Nếu chỉ dùng cận tối đa n cho vòng trong ở cả bốn trường hợp, ta có thể kết luận O(n²) cho cả bốn. Kết quả đó sai với trường hợp i², vì tổng thực tế có bậc n³; và quá lỏng với hai trường hợp có tổng n log n.

Vì vậy, cận tối đa hữu ích để có ước lượng nhanh hoặc cận an toàn ban đầu. Để xác định bậc tiệm cận chính xác, cần giữ lại sự phụ thuộc vào chỉ số ngoài.

## 12. Các trường hợp biên và chi tiết triển khai

Khi chuyển mã thành tổng, hãy kiểm tra cách ngôn ngữ lập trình xử lý cận vòng lặp.

### 12.1. Cận bao gồm và cận không bao gồm

Trong giả mã for j = 1 to i, cả 1 và i đều được thực hiện, nên số lượt là i.

Trong cú pháp nửa mở như for j in range(0, i), các giá trị là 0 đến i-1, nên số lượt cũng là i.

Nhưng for j in range(1, i) chỉ chạy i-1 lượt. Khi phân tích, hãy đọc chính xác quy ước cận của ngôn ngữ.

### 12.2. Vòng trong có thể rỗng

Xét:

    for i = 1 to n:
        for j = i + 1 to n:
            work()

Với i=n, vòng trong không chạy. Số lượt tại i là n-i, không phải n-i+1. Tổng:

\[
T(n)=\sum_{i=1}^{n}(n-i)
=\frac{n(n-1)}2
=\Theta(n^2)
\]

Ở kích thước n=1, tổng bằng 0. Điều đó không mâu thuẫn với kết luận tiệm cận, vốn mô tả hành vi khi n đủ lớn.

### 12.3. Bước nhảy khác 1

Nếu vòng trong chạy:

    for j = 1 to i step 2:
        work()

thì số lượt là \(\lceil i/2\rceil\), có bậc \(\Theta(i)\). Tổng qua i=1,...,n vẫn là \(\Theta(n^2)\).

Nếu bước nhảy là một hằng số dương s, số lượt xấp xỉ (U(i)-L(i))/s. Vì s là hằng số, nó không làm thay đổi bậc tiệm cận.

Nếu bước nhảy phụ thuộc vào i hoặc trạng thái dữ liệu, cần phân tích lại số lượt thực tế.

### 12.4. Cận phụ thuộc vào dữ liệu

Một vòng lặp có thể chạy đến một giá trị được tính từ dữ liệu, chẳng hạn số phần tử thỏa điều kiện. Khi đó, cận có thể phụ thuộc cả i và đầu vào. Để có cận xấu nhất theo kích thước n, ta cần tìm cấu hình đầu vào làm tổng số lượt lớn nhất.

Nếu phân tích trung bình hoặc kỳ vọng, cần mô hình xác suất cho cận dữ liệu đó. Không nên dùng cận trung bình như một bảo đảm xấu nhất.

## 13. Quy trình phân tích vòng lặp tam giác

Khi gặp vòng lặp lồng nhau có cận biến thiên, hãy ghi lại các thông tin sau:

1. **Miền của chỉ số ngoài:** xác định giá trị đầu, cuối và bước nhảy.
2. **Cận vòng trong:** viết rõ cận dưới L(i) và cận trên U(i).
3. **Số lượt tại mỗi lượt ngoài:** tính U(i)-L(i)+1, xử lý trường hợp miền rỗng.
4. **Chi phí thân:** xác định mỗi lượt có chi phí hằng số hay phụ thuộc vào chỉ số.
5. **Tổng toàn cục:** lập tổng theo i, hoặc tổng nhiều tầng nếu có thêm vòng lặp.
6. **Chọn công cụ:** dùng tổng số nguyên, tổng bình phương, tổng hình học, số điều hòa hoặc bất đẳng thức phù hợp.
7. **Chứng minh cận:** nếu cần Θ, hãy đưa ra cả cận trên và cận dưới.
8. **Kiểm tra chi phí điều khiển và biên:** tính cả lần kiểm tra điều kiện, khởi tạo, bước nhảy và các trường hợp vòng trong rỗng.

Khi trình bày kết quả, hãy cho biết tổng đếm số lần thực hiện thân hay tổng chi phí của toàn bộ chương trình. Hai đại lượng chỉ trùng nhau khi mỗi lần thực hiện thân có chi phí hằng số.

## 14. Bài tập tự kiểm tra

### Bài 1: Vòng lặp tam giác cơ bản

Xét:

    for i = 1 to n:
        for j = 1 to i:
            work()

Hãy lập tổng số lượt và xác định độ phức tạp.

**Đáp án tham khảo:**

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}2
=\Theta(n^2)
\]

### Bài 2: Tam giác ngược

Xét:

    for i = 1 to n:
        for j = i to n:
            work()

Hãy tính số lượt chính xác.

**Đáp án tham khảo:**

\[
T(n)=\sum_{i=1}^{n}(n-i+1)
=\frac{n(n+1)}2
\]

Do đó T(n) = \(\Theta(n^2)\).

### Bài 3: Cận bình phương

Xét:

    for i = 1 to n:
        for j = 1 to i * i:
            work()

Hãy xác định bậc tiệm cận.

**Đáp án tham khảo:**

\[
T(n)=\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}6
=\Theta(n^3)
\]

### Bài 4: Cận nghịch đảo

Xét:

    for i = 1 to n:
        for j = 1 to floor(n / i):
            work()

Hãy xác định bậc tiệm cận và nêu tổng quen thuộc xuất hiện.

**Đáp án tham khảo:**

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
=\Theta(nH_n)
=\Theta(n\log n)
\]

Trong đó H_n là số điều hòa.

### Bài 5: Cận logarit

Xét:

    for i = 1 to n:
        for j = 1 to floor(log2(i)):
            work()

Hãy chứng minh tổng số lượt là \(\Theta(n\log n)\).

**Đáp án tham khảo:** Cận trên là n log₂ n. Để có cận dưới, xét ít nhất một nửa số giá trị i ở đoạn từ căn bậc hai của n đến n; mỗi giá trị có log₂ i ≥ (1/2)log₂ n. Do đó tổng là \(\Omega(n\log n)\). Kết hợp hai phía được \(\Theta(n\log n)\).

### Bài 6: Ba vòng lặp phụ thuộc

Xét:

    for i = 1 to n:
        for j = 1 to i:
            for k = 1 to j:
                work()

Hãy viết tổng và xác định bậc tiệm cận.

**Đáp án tham khảo:**

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}j
=\sum_{i=1}^{n}\frac{i(i+1)}2
=\frac{n(n+1)(n+2)}6
=\Theta(n^3)
\]

### Bài 7: Chi phí thân phụ thuộc j

Vòng lặp ngoài chạy i=1,...,n, vòng trong chạy j=1,...,i. Mỗi lần gọi thân có chi phí \(\Theta(j)\). Hãy xác định tổng chi phí.

**Đáp án tham khảo:**

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}\Theta(j)
=\sum_{i=1}^{n}\Theta(i^2)
=\Theta(n^3)
\]

Không thể chỉ đếm số lần gọi thân là \(\Theta(n^2)\), vì chi phí mỗi lần gọi không hằng số.

### Bài 8: Phát hiện cận lỏng

Một người phân tích vòng lặp có cận trong j ≤ n/i, rồi kết luận O(n²) vì mỗi vòng trong chạy tối đa n lần và vòng ngoài chạy n lần. Cận này có sai không? Có thể làm chặt hơn như thế nào?

**Đáp án tham khảo:** Cận O(n²) không sai nhưng quá lỏng. Lập tổng theo từng i:

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
\]

So sánh với nH_n cho kết quả chặt \(\Theta(n\log n)\).

## 15. Ghi nhớ

Vòng lặp tam giác xuất hiện khi số lượt vòng trong phụ thuộc vào chỉ số vòng ngoài. Với thân có chi phí hằng số, tổng số lượt là tổng số giá trị mà chỉ số trong nhận được ở từng lượt ngoài. Ví dụ, cận j ≤ i tạo tổng \(\sum i=\Theta(n^2)\), cận j ≤ i² tạo \(\sum i^2=\Theta(n^3)\), còn cận j ≤ n/i tạo tổng điều hòa \(\Theta(n\log n)\).

Hãy lập tổng từ đúng cận dưới, cận trên và bước nhảy của vòng lặp. Nếu chi phí thân phụ thuộc chỉ số, hãy cộng cả chi phí đó thay vì chỉ đếm số lần gọi. Cận lớn nhất nhân số lượt vòng ngoài có thể là một cận trên an toàn nhưng thường không chặt; giữ lại sự phụ thuộc theo chỉ số ngoài sẽ giúp xác định chính xác hơn tốc độ tăng trưởng của thuật toán.
