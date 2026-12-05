# Tổng điều hòa và xấp xỉ bằng logarit

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Ta cũng xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Công cụ toán**. Tổng điều hòa là một tổng xuất hiện thường xuyên khi đếm số lần lặp, phân tích thuật toán có nhiều mức kích thước, tính chi phí kỳ vọng và nghiên cứu các cấu trúc dữ liệu. Dù mỗi số hạng của nó giảm dần, tổng vẫn tăng không giới hạn. Tốc độ tăng của tổng điều hòa gần bằng logarit, một kết quả giúp nhận ra độ phức tạp \(\Theta(\log n)\) hoặc \(\Theta(n\log n)\) trong nhiều bài toán.

Ta sẽ định nghĩa tổng điều hòa, chứng minh các cận bằng tích phân, tìm hiểu hằng số Euler–Mascheroni và dùng các kết quả này để phân tích mã lặp cũng như một ví dụ xác suất.

## 1. Định nghĩa tổng điều hòa

Với số nguyên \(n\geq 1\), **tổng điều hòa bậc n** được định nghĩa là:

\[
H_n=\sum_{k=1}^{n}\frac{1}{k}
=1+\frac12+\frac13+\cdots+\frac1n
\]

Quy ước \(H_0=0\). Một vài giá trị đầu tiên:

| n | \(H_n\) |
|---:|---:|
| 1 | 1 |
| 2 | 1,5 |
| 3 | 1,8333... |
| 4 | 2,0833... |
| 5 | 2,2833... |
| 10 | 2,9290... |

Các số hạng \(1/k\) càng về sau càng nhỏ. Tuy nhiên, tổng không tiến đến một hằng số. Nó tiếp tục tăng, nhưng tăng chậm hơn tổng của một số hạng không đổi.

Từ định nghĩa, ta có quan hệ truy hồi:

\[
H_n=H_{n-1}+\frac1n,\quad n\geq 1
\]

Quan hệ này cho thấy khi tăng n thêm một đơn vị, tổng chỉ tăng thêm \(1/n\). Mức tăng ngày càng nhỏ, nhưng tổng của tất cả các mức tăng vẫn không bị chặn.

### 1.1. Tổng điều hòa không phải là tổng hằng số

Một nhầm lẫn thường gặp là thấy số hạng \(1/k\) tiến về 0 rồi kết luận tổng của chúng hội tụ. Điều đó không đúng. Một số hạng tiến về 0 là điều kiện cần để chuỗi vô hạn có thể hội tụ, nhưng không phải điều kiện đủ.

Tổng điều hòa tăng không giới hạn:

\[
\lim_{n\to\infty}H_n=\infty
\]

Dù vậy, tốc độ tăng rất chậm. Chẳng hạn, tăng n lên gấp đôi chỉ làm tổng điều hòa tăng thêm một lượng gần \(\ln 2\), chứ không tăng gấp đôi.

### 1.2. Tổng trên một đoạn

Nếu cần cộng các số nghịch đảo từ a đến b, với \(1\leq a\leq b\), ta có:

\[
\sum_{k=a}^{b}\frac1k=H_b-H_{a-1}
\]

Công thức này hữu ích khi một vòng lặp hoặc một phép đếm chỉ xét một đoạn chỉ số. Thay vì khai triển từng số hạng, ta có thể dùng hai tổng điều hòa rồi áp dụng xấp xỉ logarit.

## 2. Cận logarit bằng so sánh tích phân

Hàm \(f(x)=1/x\) dương và giảm trên miền \(x>0\). Vì vậy, diện tích dưới đồ thị có thể được dùng để chặn tổng các hình chữ nhật có chiều cao \(1/k\).

Với mỗi \(k\geq 1\), trên đoạn \([k,k+1]\), ta có:

\[
\frac{1}{x}\leq\frac{1}{k}
\]

Do đó:

\[
\int_k^{k+1}\frac{1}{x}\,dx\leq\frac1k
\]

Cộng từ \(k=1\) đến \(n\):

\[
\int_1^{n+1}\frac{1}{x}\,dx
\leq \sum_{k=1}^{n}\frac1k
\]

Tích phân của \(1/x\) là logarit tự nhiên, nên:

\[
\boxed{\ln(n+1)\leq H_n}
\]

Đây là cận dưới.

Để có cận trên, với \(k\geq 2\), trên đoạn \([k-1,k]\), ta có:

\[
\frac1x\geq\frac1k
\]

Suy ra:

\[
\frac1k\leq\int_{k-1}^{k}\frac1x\,dx
\]

Cộng các số hạng từ 2 đến n rồi giữ riêng số hạng đầu tiên:

\[
H_n
=1+\sum_{k=2}^{n}\frac1k
\leq 1+\int_1^n\frac1x\,dx
\]

Vì thế:

\[
\boxed{H_n\leq 1+\ln n}
\]

Kết hợp hai phía:

\[
\boxed{\ln(n+1)\leq H_n\leq 1+\ln n}
\]

### 2.1. Kết luận tiệm cận

Với n đủ lớn, \(\ln(n+1)\) và \(\ln n\) có cùng bậc tăng trưởng. Hai cận trên và dưới cho biết:

\[
H_n=\Theta(\ln n)
\]

Do cơ số logarit chỉ làm thay đổi một hằng số nhân:

\[
\log_b n=\frac{\ln n}{\ln b},\quad b>1
\]

nên trong ký pháp tiệm cận ta cũng có thể viết:

\[
H_n=\Theta(\log n)
\]

Cần hiểu rằng đây là quan hệ về bậc tăng trưởng. Nó không nói \(H_n\) bằng chính xác \(\ln n\), và cũng không cho phép bỏ qua các hằng số khi cần ước lượng số phép toán thực tế.

### 2.2. Trực giác bằng cách gom nhóm theo lũy thừa của hai

Ta có thể hiểu vì sao tổng điều hòa tăng theo logarit bằng cách chia các số hạng thành nhóm:

- Nhóm đầu tiên gồm số hạng \(1\).
- Nhóm chỉ số từ 2 đến 2 gồm số hạng \(1/2\).
- Nhóm chỉ số từ 3 đến 4 gồm \(1/3+1/4\).
- Tiếp tục chia theo các khoảng chỉ số có độ dài gần gấp đôi.

Xét nhóm có chỉ số từ \(2^{j-1}+1\) đến \(2^j\). Nhóm này có khoảng \(2^{j-1}\) số hạng. Mỗi số hạng nằm trong khoảng từ \(1/2^j\) đến xấp xỉ \(1/2^{j-1}\). Vì vậy, tổng của mỗi nhóm bị chặn trên và dưới bởi các hằng số dương.

Số nhóm đến n là khoảng \(\log_2 n\). Mỗi nhóm đóng góp một lượng có bậc hằng số, nên tổng có bậc \(\Theta(\log n)\).

Cách gom nhóm này thường hữu ích khi một chứng minh thuật toán tạo ra các mức kích thước giảm một nửa.

## 3. Xấp xỉ chính xác hơn và hằng số Euler–Mascheroni

Cận tích phân đủ để chứng minh \(H_n=\Theta(\log n)\). Trong một số phân tích, ta muốn xấp xỉ chính xác hơn.

Hiệu giữa tổng điều hòa và logarit tự nhiên tiến đến một hằng số:

\[
\gamma=\lim_{n\to\infty}(H_n-\ln n)
\]

Hằng số \(\gamma\) được gọi là **hằng số Euler–Mascheroni**, có giá trị gần đúng:

\[
\gamma\approx 0{,}5772156649
\]

Vì vậy:

\[
H_n=\ln n+\gamma+o(1)
\]

Một khai triển chính xác hơn là:

\[
H_n=\ln n+\gamma+\frac{1}{2n}
-\frac{1}{12n^2}+O\left(\frac{1}{n^4}\right)
\]

Đây là xấp xỉ tiệm cận khi n lớn. Nếu cần giá trị chính xác với n nhỏ, nên tính tổng trực tiếp hoặc dùng một cận sai số phù hợp.

### 3.1. Dùng xấp xỉ để ước lượng

Giả sử một thuật toán thực hiện khoảng \(nH_n\) phép toán. Với n lớn:

\[
nH_n\approx n\ln n+\gamma n
\]

Số hạng chính là \(n\ln n\); phần \(\gamma n\) có bậc thấp hơn. Do đó:

\[
nH_n=\Theta(n\log n)
\]

Nếu cần ước lượng số phép toán cụ thể, phần \(\gamma n\) và các sai số nhỏ hơn vẫn có thể đáng kể. Nếu chỉ phân loại độ phức tạp tiệm cận, ta tập trung vào số hạng có tốc độ tăng lớn nhất.

### 3.2. Hiệu của hai tổng điều hòa

Với \(n\geq m\geq 1\):

\[
H_n-H_m=\sum_{k=m+1}^{n}\frac1k
\]

So sánh tích phân cho thấy tổng này có kích thước gần:

\[
H_n-H_m\approx\ln\frac{n}{m}
\]

Kết quả này hữu ích khi một thuật toán chỉ xử lý các mức kích thước từ m đến n, hoặc khi phân tích chi phí trên một đoạn của quá trình.

Nếu n và m cùng tăng nhưng tỉ lệ \(n/m\) được giữ cố định, hiệu hai tổng điều hòa có thể chỉ ở mức hằng số. Nếu m cố định còn n tăng, hiệu tăng theo \(\Theta(\log n)\).

## 4. Tổng điều hòa xuất hiện trong phân tích vòng lặp

Một trong những ứng dụng phổ biến nhất là đếm số lần thực hiện của vòng lặp có bước nhảy phụ thuộc biến ngoài.

Xét mã giả:

~~~text
for i = 1 to n:
    j = i
    while j <= n:
        process(i, j)
        j = j + i
~~~

Với i cố định, j nhận các giá trị:

\[
i,2i,3i,\ldots,\left\lfloor\frac ni\right\rfloor i
\]

Vì vậy, vòng lặp trong chạy đúng \(\lfloor n/i\rfloor\) lần. Tổng số lần gọi hàm process là:

\[
C(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
\]

Dùng tính chất:

\[
\frac ni-1<\left\lfloor\frac ni\right\rfloor\leq\frac ni
\]

ta thấy:

\[
nH_n-n<C(n)\leq nH_n
\]

Suy ra:

\[
C(n)=nH_n+O(n)
\]

Vì \(H_n=\Theta(\log n)\), ta có:

\[
\boxed{C(n)=\Theta(n\log n)}
\]

Nếu process có chi phí hằng số, thời gian toàn bộ vòng lặp là \(\Theta(n\log n)\). Nếu process có chi phí phụ thuộc i hoặc j, cần nhân hoặc cộng chi phí đó vào từng lần lặp thay vì dùng kết quả này một cách máy móc.

### 4.1. Một ví dụ khác: duyệt các bội số

Giả sử với mỗi số nguyên i từ 1 đến n, ta duyệt mọi bội số của i không vượt quá n:

~~~text
for i = 1 to n:
    for multiple = i; multiple <= n; multiple += i:
        mark(multiple)
~~~

Số bội số được duyệt với i là \(\lfloor n/i\rfloor\). Do đó tổng số lượt đánh dấu cũng là:

\[
\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
=\Theta(nH_n)=\Theta(n\log n)
\]

Dạng đếm này xuất hiện trong các thuật toán liên quan đến ước số, bội số, sàng số học và xử lý các quan hệ chia hết.

### 4.2. Đừng nhầm tổng điều hòa với hai vòng lặp n lần

Nếu cả vòng lặp trong lẫn vòng lặp ngoài đều chạy n lần, tổng số lượt là \(n^2\). Tổng điều hòa chỉ xuất hiện khi số lần lặp của vòng trong phụ thuộc vào chỉ số ngoài theo dạng gần \(n/i\), hoặc khi chi phí từng bước có dạng nghịch đảo tương tự.

Hãy đếm số lượt thực tế ở mỗi giá trị i trước khi nhận ra một tổng quen thuộc. Tên gọi “vòng lặp lồng nhau” tự nó không xác định độ phức tạp.

## 5. Tổng lồng nhau có chứa số điều hòa

Một số biểu thức không có dạng tổng điều hòa trực tiếp nhưng có thể biến đổi thành tổng điều hòa.

Xét:

\[
S_n=\sum_{i=1}^{n}H_i
\]

Thay định nghĩa \(H_i\):

\[
S_n=\sum_{i=1}^{n}\sum_{j=1}^{i}\frac1j
\]

Đổi thứ tự cộng: với một j cố định, số hạng \(1/j\) xuất hiện trong các tổng từ \(H_j\) đến \(H_n\), tức xuất hiện \(n-j+1\) lần. Vì thế:

\[
S_n=\sum_{j=1}^{n}\frac{n-j+1}{j}
\]

Tách tổng:

\[
S_n=(n+1)\sum_{j=1}^{n}\frac1j-\sum_{j=1}^{n}1
\]

Suy ra công thức chính xác:

\[
\boxed{\sum_{i=1}^{n}H_i=(n+1)H_n-n}
\]

Vì \(H_n=\Theta(\log n)\), ta có:

\[
\sum_{i=1}^{n}H_i=\Theta(n\log n)
\]

Kết quả này rất hữu ích khi một tầng thuật toán có chi phí \(H_i\) và ta phải cộng chi phí đó trên nhiều kích thước i.

### 5.1. Tổng điều hòa chia cho chỉ số

Một dạng khác là:

\[
R_n=\sum_{i=1}^{n}\frac{H_i}{i}
\]

Vì \(H_i\) có bậc \(\Theta(\log i)\), tổng này có bậc:

\[
R_n=\Theta((\log n)^2)
\]

Trực giác là ta đang cộng các số hạng có dạng \((\log i)/i\). Tích phân tương ứng là:

\[
\int_1^n\frac{\ln x}{x}\,dx
=\frac12(\ln n)^2
\]

Do đó, một logarit xuất hiện trong \(H_i\), rồi phép cộng có trọng số \(1/i\) tạo thêm một bậc logarit.

## 6. Tổng điều hòa tổng quát

Không phải mọi tổng nghịch đảo đều có cùng tốc độ tăng. Ta có thể xét tổng điều hòa tổng quát bậc p:

\[
H_n^{(p)}=\sum_{k=1}^{n}\frac1{k^p}
\]

Với \(p\geq 0\), hành vi tiệm cận thay đổi theo p:

| Giá trị p | Hành vi khi n tăng |
|---|---|
| \(0\leq p<1\) | \(\Theta(n^{1-p})\) |
| \(p=1\) | \(\Theta(\log n)\) |
| \(p>1\) | \(\Theta(1)\), tổng tiến đến một giới hạn hữu hạn |

Trường hợp \(p=1\) chính là tổng điều hòa quen thuộc.

Khi \(p>1\), chuỗi vô hạn \(\sum_{k=1}^{\infty}1/k^p\) hội tụ. Khi \(0\leq p<1\), tổng riêng phần tăng nhanh hơn logarit, với bậc \(n^{1-p}\).

Điều này cho thấy số mũ của mẫu số có ảnh hưởng trực tiếp đến tốc độ tăng của tổng. Không nên áp dụng kết luận \(H_n=\Theta(\log n)\) cho mọi tổng có số hạng dạng nghịch đảo.

## 7. Ứng dụng trong phân tích xác suất: bài toán thu thập phiếu

Tổng điều hòa còn xuất hiện tự nhiên trong phân tích kỳ vọng.

Giả sử có n loại phiếu khác nhau. Mỗi lần lấy, ta nhận một phiếu được chọn độc lập và đồng xác suất từ n loại. Ta muốn biết cần lấy bao nhiêu lần kỳ vọng để thu thập đủ cả n loại.

Khi đã có k loại khác nhau, số loại chưa có là \(n-k\). Xác suất lần lấy tiếp theo cho một loại mới là:

\[
p_k=\frac{n-k}{n}
\]

Số lần lấy kỳ vọng để nhận được một loại mới tiếp theo là:

\[
E_k=\frac1{p_k}=\frac{n}{n-k}
\]

Đây là tính chất của phân phối hình học: nếu mỗi lần thử độc lập có xác suất thành công p, số lần thử kỳ vọng đến thành công là \(1/p\).

Để thu thập đủ n loại, ta cần lần lượt nhận loại mới khi đã có 0, 1, 2, ..., n-1 loại. Dùng tính tuyến tính của kỳ vọng:

\[
E[T]=\sum_{k=0}^{n-1}\frac{n}{n-k}
\]

Đổi biến \(j=n-k\):

\[
E[T]=n\sum_{j=1}^{n}\frac1j
\]

Do đó:

\[
\boxed{E[T]=nH_n}
\]

Và vì \(H_n=\ln n+\gamma+o(1)\):

\[
E[T]=n\ln n+\gamma n+o(n)
\]

Vậy số lần lấy kỳ vọng tăng theo \(\Theta(n\log n)\), dù mỗi lần lấy chỉ chọn một phiếu. Lý do là càng gần hoàn thành, xác suất nhận được loại cuối cùng còn thiếu càng nhỏ.

Ví dụ này minh họa cách một tổng điều hòa có thể xuất hiện từ các thời gian chờ kỳ vọng khác nhau. Nó cũng cho thấy phân tích xác suất cần mô hình hóa trạng thái và xác suất chuyển tiếp, thay vì chỉ đếm số thao tác trong một đường chạy cố định.

## 8. Nhận diện tổng điều hòa trong một bài toán mới

Khi phân tích một thuật toán, hãy để ý các dấu hiệu sau:

- Một vòng lặp có số lần lặp gần \(n/i\) với i là biến ngoài.
- Mỗi mức kích thước i đóng góp chi phí gần \(1/i\).
- Một thuật toán xử lý các ước số hoặc bội số của từng số.
- Một quá trình có xác suất thành công giảm theo số trạng thái đã hoàn thành.
- Một tổng lồng nhau có thể đổi thứ tự để thu được số hạng nghịch đảo.
- Các kích thước được chia thành nhiều nhóm theo lũy thừa của một cơ số.

Khi gặp một biểu thức dạng:

\[
\sum_{i=1}^{n}\frac1i
\]

ta có thể thay bằng \(\Theta(\log n)\) nếu mục tiêu là phân tích tiệm cận.

Nếu biểu thức là:

\[
\sum_{i=1}^{n}\frac{n}{i}
\]

ta đưa n ra ngoài:

\[
n\sum_{i=1}^{n}\frac1i=nH_n
\]

và kết luận \(\Theta(n\log n)\).

Nếu có số nguyên lấy phần nguyên, như \(\lfloor n/i\rfloor\), hãy dùng cận:

\[
\frac ni-1<\left\lfloor\frac ni\right\rfloor\leq\frac ni
\]

Sai khác tổng cộng không quá n, nên vẫn giữ bậc \(n\log n\).

## 9. Cách dùng xấp xỉ logarit một cách an toàn

Xấp xỉ \(H_n\approx\ln n+\gamma\) rất hữu ích, nhưng cần dùng đúng mục đích.

### 9.1. Khi chỉ cần bậc tăng trưởng

Nếu câu hỏi yêu cầu độ phức tạp tiệm cận, ta thường chỉ cần:

\[
H_n=\Theta(\log n)
\]

Không cần giữ hằng số Euler–Mascheroni hay các số hạng hiệu chỉnh.

### 9.2. Khi cần cận trên hoặc cận dưới

Nếu muốn chứng minh một thuật toán có nhiều nhất một số lượt lặp, dùng:

\[
H_n\leq 1+\ln n
\]

Nếu muốn chứng minh tổng ít nhất tăng theo logarit, dùng:

\[
H_n\geq\ln(n+1)
\]

Cách dùng cận rõ ràng thường phù hợp hơn việc chỉ viết dấu xấp xỉ mà không nêu sai số.

### 9.3. Khi cần ước lượng số phép toán

Nếu cần dự đoán thời gian hoặc số phép toán thực tế, hãy cân nhắc hằng số, các số hạng hiệu chỉnh và chi phí của mỗi thao tác. Một công thức tiệm cận không thể tự dự đoán thời gian chạy chính xác trên máy cụ thể.

Với n nhỏ, dùng tổng trực tiếp có thể chính xác và đơn giản hơn. Với n lớn, xấp xỉ logarit cho một ước lượng tốt, nhưng vẫn cần biết sai số và mô hình chi phí.

### 9.4. Cơ số logarit

Trong giải tích, \(\ln n\) là logarit tự nhiên. Trong thuật toán, đôi khi ta dùng \(\log_2 n\) vì phân tích chia đôi. Với cơ số cố định lớn hơn 1:

\[
\ln n=(\ln 2)\log_2 n
\]

Do khác nhau bởi hằng số nhân, \(\Theta(\ln n)\) và \(\Theta(\log_2 n)\) là tương đương. Tuy nhiên, khi tính số phép toán cụ thể hoặc số mức của cây, cơ số có thể mang ý nghĩa thực tế và cần ghi đúng.

## 10. Những lỗi thường gặp

**Cho rằng số hạng tiến về 0 thì tổng hội tụ.** Tổng điều hòa là phản ví dụ kinh điển: mỗi số hạng nhỏ dần nhưng tổng vẫn tăng không giới hạn.

**Nhầm \(H_n\) với \(\ln n\) chính xác.** Chúng có cùng bậc tiệm cận, nhưng khác nhau bởi hằng số và các số hạng hiệu chỉnh.

**Bỏ qua giới hạn của chỉ số.** Khi đổi tổng \(\sum_{i=1}^{n}\lfloor n/i\rfloor\), phải xác định chính xác số lần lặp và sai số do phép lấy phần nguyên.

**Coi mọi vòng lặp lồng nhau là \(O(n^2)\).** Cần đếm số lượt bên trong theo từng giá trị của biến ngoài. Nếu số lượt là gần \(n/i\), tổng có thể là \(O(n\log n)\).

**Dùng logarit sai cơ số trong kết quả số học.** Khác cơ số không ảnh hưởng bậc tiệm cận nhưng có thể ảnh hưởng ước lượng cụ thể.

**Áp dụng tổng điều hòa cho mọi tổng nghịch đảo.** Với \(\sum 1/k^p\), kết quả phụ thuộc p; chỉ trường hợp p = 1 có bậc logarit.

**Dùng xấp xỉ khi n quá nhỏ mà không xét sai số.** Cận tích phân hoặc tổng trực tiếp thường thích hợp hơn khi cần kết quả chính xác ở quy mô nhỏ.

**Bỏ qua giả định xác suất.** Trong bài toán thu thập phiếu, kết quả \(nH_n\) dựa trên việc mỗi loại được chọn độc lập và đồng xác suất. Nếu phân phối không đều, kỳ vọng có thể khác đáng kể.

## 11. Quy trình giải một tổng có dạng điều hòa

Khi gặp một tổng trong phân tích thuật toán, có thể làm theo trình tự:

1. **Xác định số hạng tổng quát.** Viết rõ biểu thức phụ thuộc vào chỉ số nào.
2. **Xác định cận tổng.** Kiểm tra chỉ số bắt đầu, kết thúc và có bước nhảy hay không.
3. **Đưa về dạng quen thuộc.** Tìm cách tách hằng số hoặc tham số, ví dụ \(n/i\) thành \(n\cdot(1/i)\).
4. **Dùng cận tích phân.** Áp dụng \(\ln(n+1)\leq H_n\leq 1+\ln n\).
5. **Xử lý phép lấy phần nguyên.** Chặn sai số tổng cộng để xác định nó có ảnh hưởng bậc tăng trưởng hay không.
6. **Xét tổng lồng nhau.** Có thể đổi thứ tự cộng để thu được công thức đơn giản hơn.
7. **Nêu rõ loại kết luận.** Phân biệt đẳng thức chính xác, xấp xỉ số học, cận trên, cận dưới và ký hiệu tiệm cận.

## 12. Bài tập tự kiểm tra

**Bài 1.** Viết định nghĩa \(H_n\) và chứng minh quan hệ truy hồi giữa \(H_n\) và \(H_{n-1}\).

**Bài 2.** Dùng so sánh tích phân để chứng minh:

\[
\ln(n+1)\leq H_n\leq 1+\ln n
\]

**Bài 3.** Một vòng lặp ngoài chạy i từ 1 đến n. Vòng lặp trong chạy j từ i đến n với bước nhảy i. Hãy xác định số lần thực hiện thân vòng lặp và độ phức tạp.

**Bài 4.** Chứng minh:

\[
\sum_{i=1}^{n}H_i=(n+1)H_n-n
\]

**Bài 5.** Một thuật toán thực hiện \(3n/i\) thao tác ở mức i, với i từ 1 đến n. Hãy tìm bậc tăng trưởng tổng số thao tác.

**Bài 6.** Trong bài toán thu thập phiếu, khi đã có k loại khác nhau, xác suất nhận được một loại mới là bao nhiêu? Vì sao kỳ vọng tổng số lượt lấy là \(nH_n\)?

**Bài 7.** Tổng \(H_n^{(p)}=\sum_{k=1}^{n}1/k^p\) có hành vi khác nhau thế nào khi p nhỏ hơn, bằng và lớn hơn 1?

### Gợi ý đáp án

1. \(H_n=\sum_{k=1}^{n}1/k\) và \(H_n=H_{n-1}+1/n\), với \(H_0=0\).
2. Vì \(1/x\) giảm trên x dương, so sánh diện tích các đoạn \([k,k+1]\) và \([k-1,k]\) với hình chữ nhật cao \(1/k\) sẽ cho hai cận tích phân.
3. Với i cố định, j nhận i, 2i, ..., \(\lfloor n/i\rfloor i\), nên có \(\lfloor n/i\rfloor\) lượt. Tổng là \(\sum_{i=1}^{n}\lfloor n/i\rfloor=\Theta(nH_n)=\Theta(n\log n)\).
4. Đổi thứ tự cộng: mỗi \(1/j\) xuất hiện trong các tổng \(H_j,H_{j+1},...,H_n\), tức \(n-j+1\) lần. Từ đó thu được \((n+1)H_n-n\).
5. Tổng số thao tác là \(3n\sum_{i=1}^{n}1/i=3nH_n=\Theta(n\log n)\).
6. Còn \(n-k\) loại chưa có trong tổng số n loại, nên xác suất nhận loại mới là \((n-k)/n\). Thời gian chờ kỳ vọng ở trạng thái đó là \(n/(n-k)\); cộng qua k từ 0 đến n-1 được \(nH_n\).
7. Với \(0\leq p<1\), tổng có bậc \(\Theta(n^{1-p})\); với p = 1, tổng có bậc \(\Theta(\log n)\); với p > 1, tổng bị chặn và tiến đến một giới hạn hữu hạn.

## Kết luận

Tổng điều hòa \(H_n\) là tổng các nghịch đảo từ 1 đến n. Dù từng số hạng giảm dần, tổng vẫn tăng không giới hạn và có bậc \(\Theta(\log n)\). Cận tích phân cho ta một chứng minh ngắn gọn; hằng số Euler–Mascheroni và khai triển tiệm cận cung cấp xấp xỉ chính xác hơn khi cần.

Trong phân tích thuật toán, tổng điều hòa thường xuất hiện khi số lần lặp ở mức i tỷ lệ với \(n/i\), khi cộng chi phí theo nhiều kích thước hoặc khi tính kỳ vọng của các thời gian chờ. Nhận ra dạng tổng này giúp chuyển một phép đếm phức tạp thành kết luận quen thuộc như \(\Theta(\log n)\) hoặc \(\Theta(n\log n)\), với các giả định và giới hạn được nêu rõ.
