# Dạng \(T(n)=aT(n/b)+f(n)\) và các giả định của định lý Master

Nhiều thuật toán chia để trị giải một bài toán bằng cách chia đầu vào thành các bài toán con có kích thước nhỏ hơn, giải từng bài toán con rồi kết hợp kết quả. Thời gian chạy của chúng thường được mô tả bằng hệ thức truy hồi:

\[
T(n)=aT(n/b)+f(n)
\]

Định lý Master cung cấp một cách giải nhanh cho dạng truy hồi này bằng cách so sánh chi phí xử lý bên ngoài các lời gọi đệ quy với tổng chi phí ở các bài toán con. Tuy nhiên, định lý chỉ áp dụng khi cấu trúc truy hồi và các điều kiện của từng trường hợp được thỏa mãn. Chỉ nhìn thấy biểu thức có \(T(n/b)\) là chưa đủ để dùng định lý.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, người học cần nhận diện đúng \(a\), \(b\), \(f(n)\), xác định số mũ tới hạn \(\log_b a\), rồi kiểm tra các điều kiện cận dưới, cận trên và tính đều của \(f(n)\). Bài học này trình bày mô hình, ba trường hợp cơ bản, các mở rộng thường gặp, ví dụ áp dụng và những tình huống cần dùng phương pháp khác.

## 1. Ý nghĩa của dạng truy hồi Master

Xét:

\[
T(n)=aT(n/b)+f(n)
\]

Các thành phần có ý nghĩa như sau:

- \(T(n)\): thời gian chạy của thuật toán trên đầu vào có kích thước \(n\).
- \(a\): số lượng bài toán con ở mỗi lời gọi, thường là một hằng số nguyên dương.
- \(n/b\): kích thước mỗi bài toán con; \(b>1\) là hệ số thu nhỏ cố định.
- \(f(n)\): chi phí tại lời gọi hiện tại, không tính thời gian của các lời gọi con. Phần này có thể gồm chia dữ liệu, kết hợp kết quả, sao chép hoặc xử lý phụ trợ.

Điều kiện cơ sở thường có dạng:

\[
T(n)=\Theta(1),\qquad 1\leq n\leq n_0
\]

với \(n_0\) là một hằng số. Ta thường giả sử \(n\) là lũy thừa của \(b\) để phép chia gọn; nếu dùng \(\lfloor n/b\rfloor\) hoặc \(\lceil n/b\rceil\), việc làm tròn không làm thay đổi bậc tiệm cận trong những trường hợp chuẩn.

### Ví dụ: Merge Sort

Merge Sort chia mảng thành hai nửa, sắp xếp từng nửa rồi trộn hai nửa đã sắp xếp. Nếu thao tác trộn tốn thời gian tuyến tính:

\[
T(n)=2T(n/2)+\Theta(n)
\]

Ta có \(a=2\), \(b=2\) và \(f(n)=\Theta(n)\).

### Ví dụ: tìm kiếm nhị phân

Tìm kiếm nhị phân chỉ tiếp tục trên một nửa vùng tìm kiếm và thực hiện một lượng công việc hằng số ở mỗi bước:

\[
T(n)=T(n/2)+\Theta(1)
\]

Ta có \(a=1\), \(b=2\), \(f(n)=\Theta(1)\).

## 2. Số mũ tới hạn \(\log_b a\)

Đặt:

\[
p=\log_b a
\]

Đại lượng \(n^p\) là mốc tăng trưởng để so sánh với \(f(n)\). Nó cũng mô tả tổng số lá của cây đệ quy trong trường hợp cây đầy đủ.

Ở mức \(i\) của cây:

- Có \(a^i\) nút.
- Mỗi nút xử lý bài toán có kích thước xấp xỉ \(n/b^i\).
- Chi phí tại một nút là \(f(n/b^i)\).

Do đó, tổng chi phí ở mức \(i\) là:

\[
W_i=a^i f(n/b^i)
\]

Chiều cao cây xấp xỉ \(\log_b n\). Nếu mỗi lá có chi phí hằng số, số lá là:

\[
a^{\log_b n}=n^{\log_b a}=n^p
\]

Vì vậy, \(n^p\) là tổng chi phí ở lá theo bậc tiệm cận, đồng thời là mốc để so sánh với công việc \(f(n)\) tại các nút trong.

Định lý Master trả lời câu hỏi: tổng chi phí của cây được quyết định chủ yếu bởi các lá, bởi tất cả các mức, hay bởi các nút ở phía trên?

## 3. Ba trường hợp cơ bản của định lý Master

Với truy hồi:

\[
T(n)=aT(n/b)+f(n)
\]

đặt \(p=\log_b a\). Trong dạng định lý Master phổ biến, ta so sánh \(f(n)\) với \(n^p\).

**Bảng ba trường hợp**

| Trường hợp | Điều kiện so sánh | Kết quả |
|---|---|---|
| 1. \(f(n)\) nhỏ hơn theo một khoảng đa thức | \(f(n)=O(n^{p-\varepsilon})\), \(\varepsilon>0\) | \(T(n)=\Theta(n^p)\) |
| 2. Cùng bậc, thêm logarit | \(f(n)=\Theta(n^p\log^k n)\), \(k\geq0\) | \(T(n)=\Theta(n^p\log^{k+1}n)\) |
| 3. \(f(n)\) lớn hơn theo một khoảng đa thức | \(f(n)=\Omega(n^{p+\varepsilon})\), \(\varepsilon>0\), và có điều kiện regularity | \(T(n)=\Theta(f(n))\) |

Trong đó \(\varepsilon\) là một hằng số dương. Các điều kiện ở ba trường hợp không thể thay thế tùy ý cho nhau. Đặc biệt, trường hợp 3 cần kiểm tra thêm điều kiện regularity; trường hợp 1 và 3 đều yêu cầu khoảng cách đa thức chứ không chỉ là lớn hơn hoặc nhỏ hơn một chút.

### Trường hợp 1: chi phí tại nút nhỏ hơn chi phí của lá

Nếu tồn tại \(\varepsilon>0\) sao cho:

\[
f(n)=O(n^{p-\varepsilon})
\]

thì:

\[
T(n)=\Theta(n^p)
\]

Trực giác từ cây đệ quy: chi phí ở các mức phía trên nhỏ hơn theo cấp số nhân khi đi lên cây. Tổng chi phí bị chi phối bởi số lượng lá, mỗi lá có chi phí hằng số.

**Ví dụ**

\[
T(n)=8T(n/2)+n^2
\]

Ta có:

\[
p=\log_2 8=3
\]

Mốc so sánh là \(n^3\), trong khi \(f(n)=n^2\). Vì:

\[
n^2=O(n^{3-1})
\]

nên trường hợp 1 áp dụng với \(\varepsilon=1\). Kết quả:

\[
T(n)=\Theta(n^3)
\]

Ở đây, tổng chi phí tại các lá lớn hơn bậc chi phí của phần việc riêng ở nút gốc.

### Trường hợp 2: chi phí tại nút cùng bậc với mốc tới hạn

Nếu:

\[
f(n)=\Theta(n^p\log^k n),\qquad k\geq0
\]

thì:

\[
T(n)=\Theta(n^p\log^{k+1}n)
\]

Trực giác: ở mức \(i\), chi phí có dạng \(\Theta(n^p(\log(n/b^i))^k)\). Khi cộng qua \(\Theta(\log n)\) mức, ta đang cộng các lũy thừa logarit từ gần 1 đến gần \(\log n\). Với \(k\geq0\), tổng này có bậc \(\Theta(\log^{k+1}n)\), nên xuất hiện thêm một thừa số logarit so với chi phí ở nút.

**Ví dụ 1: Merge Sort**

\[
T(n)=2T(n/2)+n
\]

Ta có \(p=\log_2 2=1\) và \(f(n)=\Theta(n)=\Theta(n^p)\). Đây là trường hợp 2 với \(k=0\):

\[
T(n)=\Theta(n\log n)
\]

**Ví dụ 2: chi phí kết hợp có thêm logarit**

\[
T(n)=2T(n/2)+n\log n
\]

Ta vẫn có \(p=1\), còn \(f(n)=\Theta(n\log n)=\Theta(n^p\log^1 n)\). Với \(k=1\):

\[
T(n)=\Theta(n\log^2 n)
\]

### Trường hợp 3: chi phí tại nút lớn hơn chi phí của lá

Nếu tồn tại \(\varepsilon>0\) sao cho:

\[
f(n)=\Omega(n^{p+\varepsilon})
\]

và thỏa mãn điều kiện regularity:

\[
a f(n/b)\leq c f(n)
\]

với một hằng số \(c<1\) và mọi \(n\) đủ lớn, thì:

\[
T(n)=\Theta(f(n))
\]

Trực giác: chi phí ở các mức phía trên lớn hơn các mức sâu hơn theo cấp số nhân. Tổng chi phí toàn cây bị chi phối bởi công việc ở nút gốc và các mức gần gốc.

**Ví dụ**

\[
T(n)=2T(n/2)+n^2
\]

Ta có \(p=1\), \(f(n)=n^2\). Vì:

\[
n^2=\Omega(n^{1+1})
\]

nên điều kiện khoảng cách đa thức được thỏa với \(\varepsilon=1\).

Kiểm tra regularity:

\[
2f(n/2)=2(n/2)^2=\frac{n^2}{2}
\]

Do đó:

\[
2f(n/2)\leq \frac12 f(n)
\]

Ta chọn \(c=1/2<1\). Trường hợp 3 áp dụng và:

\[
T(n)=\Theta(n^2)
\]

## 4. Vì sao trường hợp 3 cần điều kiện regularity?

Điều kiện:

\[
a f(n/b)\leq c f(n),\qquad c<1
\]

bảo đảm tổng chi phí của các nút con ở mức tiếp theo nhỏ hơn một tỷ lệ cố định so với chi phí của nút cha. Khi lặp lại, chi phí các mức giảm theo cấp số nhân.

Chỉ biết \(f(n)=\Omega(n^{p+\varepsilon})\) chưa đủ để kết luận mọi truy hồi đều có tổng thời gian \(\Theta(f(n))\). Một hàm có thể dao động mạnh theo \(n\), khiến chi phí ở các kích thước con không giảm theo tỷ lệ ổn định.

Trong các ví dụ quen thuộc như \(f(n)=n^d\) với \(d>p\), điều kiện regularity thường dễ kiểm tra:

\[
a f(n/b)=a(n/b)^d
=\frac{a}{b^d}n^d
\]

Vì \(d>p=\log_b a\), ta có \(a<b^d\), nên:

\[
\frac{a}{b^d}<1
\]

Ta có thể chọn \(c=a/b^d\). Nhưng với một hàm phức tạp hoặc dao động, không được bỏ qua bước kiểm tra này.

## 5. Cách hiểu ba trường hợp bằng chi phí từng mức

Cây đệ quy cho một cách giải thích thống nhất.

Với \(T(n)=aT(n/b)+f(n)\), chi phí mức \(i\) là:

\[
W_i=a^i f(n/b^i)
\]

Số lá có bậc \(n^p\), với \(p=\log_b a\).

- **Trường hợp 1:** chi phí tại nút nhỏ hơn \(n^p\) theo một khoảng đa thức. Các mức sâu hơn đóng góp ngày càng nhiều; lá chi phối.
- **Trường hợp 2:** chi phí cân bằng với mốc \(n^p\), có thể nhân thêm lũy thừa logarit. Nhiều mức cùng đóng góp và số mức tạo thêm một thừa số logarit.
- **Trường hợp 3:** chi phí tại nút lớn hơn \(n^p\) theo một khoảng đa thức và giảm đều khi đi xuống. Nút gốc cùng các mức đầu chi phối.

Có thể hình dung như sau:

~~~text
Trường hợp 1: lá chi phối
Mức gốc       ít
Mức giữa      nhiều hơn
Mức lá        nhiều nhất

Trường hợp 2: các mức cân bằng
Mức gốc       cùng bậc
Mức giữa      cùng bậc
Mức lá        cùng bậc

Trường hợp 3: gốc chi phối
Mức gốc       nhiều nhất
Mức giữa      ít hơn
Mức lá        ít
~~~

Sơ đồ chỉ mô tả xu hướng tổng chi phí theo mức. Khi chứng minh, vẫn cần dùng điều kiện chính xác của trường hợp tương ứng.

## 6. Quy trình áp dụng định lý Master

Với một truy hồi, có thể thực hiện theo các bước sau:

1. **Đưa truy hồi về dạng chuẩn:** xác định số lời gọi con, kích thước mỗi bài toán con và chi phí ngoài đệ quy.
2. **Xác định \(a\), \(b\), \(f(n)\):** kiểm tra chúng có phải các hằng số và hàm phù hợp với dạng chuẩn không.
3. **Tính số mũ tới hạn:** tính \(p=\log_b a\).
4. **Viết mốc so sánh:** xác định \(n^p\).
5. **So sánh \(f(n)\) với \(n^p\):** tìm khoảng cách đa thức, cùng bậc có logarit hay lớn hơn.
6. **Kiểm tra đúng điều kiện của trường hợp:** trường hợp 1 cần \(\varepsilon>0\); trường hợp 2 cần quan hệ \(\Theta\); trường hợp 3 cần cả khoảng cách đa thức và regularity.
7. **Kiểm tra điều kiện cơ sở và làm tròn:** bảo đảm kích thước bài toán giảm đến trường hợp cơ sở và các sai khác không làm thay đổi bậc.
8. **Kết luận và nêu lý do:** ghi rõ trường hợp đã dùng, các điều kiện được kiểm tra và kết quả tiệm cận.

Không nên chọn trường hợp chỉ bằng cách nhìn số mũ của \(f(n)\). Các từ khóa như \(O\), \(\Omega\) hoặc \(\Theta\) trong điều kiện là quan trọng: trường hợp 2 đòi hỏi cùng bậc, không phải chỉ có cận trên hoặc cận dưới.

## 7. Những giả định cơ bản cần kiểm tra

Định lý Master chuẩn được xây dựng cho một lớp truy hồi có cấu trúc cụ thể. Trước khi áp dụng, hãy kiểm tra:

### Số lượng bài toán con cố định

\(a\) là số lời gọi con ở mỗi nút và không thay đổi theo \(n\). Nếu số lời gọi con phụ thuộc kích thước đầu vào, truy hồi không còn thuộc dạng chuẩn.

### Các bài toán con có kích thước gần bằng nhau

Mỗi lời gọi con có kích thước xấp xỉ \(n/b\), với \(b>1\) cố định. Nếu một nhánh có kích thước \(n/3\), nhánh khác có kích thước \(2n/3\), không thể gộp chúng thành \(aT(n/b)\) với cùng một \(b\).

### Chi phí ngoài đệ quy được mô tả bởi \(f(n)\)

\(f(n)\) phải tính phần việc tại lời gọi hiện tại, không tính các lời gọi con. Cần tránh đếm trùng thời gian đệ quy trong \(f(n)\).

### Điều kiện cơ sở có chi phí bị chặn

Khi kích thước giảm đến một ngưỡng hằng số, thời gian giải bài toán con phải được mô tả bằng điều kiện cơ sở phù hợp, thường là \(\Theta(1)\).

### Các tham số là hằng số

\(a\) và \(b\) không phụ thuộc vào \(n\). Nếu chúng thay đổi theo kích thước đầu vào, số mũ tới hạn và cấu trúc cây có thể thay đổi.

### \(f(n)\) không âm và đủ đều trên miền đang xét

Các trường hợp của định lý sử dụng quan hệ cận tiệm cận của \(f(n)\). Trường hợp 3 còn cần regularity để bảo đảm tổng chi phí các mức giảm theo tỷ lệ cố định.

## 8. Các mở rộng logarit quanh trường hợp cân bằng

Một dạng mở rộng thường gặp xét:

\[
f(n)=\Theta(n^p\log^k n)
\]

với \(p=\log_b a\), trong đó \(k\) có thể là số thực. Khi các điều kiện đều đặn thích hợp được thỏa, cây đệ quy cho thấy tổng chi phí phụ thuộc vào tổng các lũy thừa logarit ở từng mức.

Các trường hợp đáng chú ý:

| Dạng \(f(n)\) | Kết quả tổng thường gặp |
|---|---|
| \(\Theta(n^p\log^k n)\), \(k>-1\) | \(\Theta(n^p\log^{k+1}n)\) |
| \(\Theta(n^p/\log n)\) | \(\Theta(n^p\log\log n)\) |
| \(\Theta(n^p/\log^q n)\), \(q>1\) | \(\Theta(n^p)\) |

Lý do là tổng chi phí các mức có dạng \(n^p\sum_{j=1}^{\Theta(\log n)}j^k\). Khi \(k>-1\), tổng lũy thừa có bậc \(\Theta(\log^{k+1}n)\); khi \(k=-1\), nó là tổng điều hòa và có bậc \(\Theta(\log\log n)\); khi \(k<-1\), tổng bị chặn bởi một hằng số và chi phí lá cho kết quả \(\Theta(n^p)\).

Mở rộng này giúp giải một số truy hồi không nằm trong ba trường hợp phổ biến với \(k\geq0\). Nó không có nghĩa mọi hàm có thừa số logarit đều tự động thỏa định lý; cần xác định chính xác dạng hàm và điều kiện đều đặn.

### Ví dụ: \(T(n)=2T(n/2)+n/\log n\)

Ta có \(p=\log_2 2=1\). Chi phí ngoài đệ quy là:

\[
f(n)=\Theta(n/\log n)
\]

Hàm này nhỏ hơn \(n\), nhưng không nhỏ hơn \(n\) theo một khoảng đa thức \(n^\varepsilon\). Nó cũng không có dạng \(n\log^k n\) với \(k\geq0\). Vì vậy ba trường hợp Master cơ bản không áp dụng trực tiếp.

Có thể dùng cây đệ quy. Ở mức \(i\), có \(2^i\) nút, mỗi nút có kích thước \(n/2^i\), nên:

\[
W_i
=2^i\cdot\Theta\left(\frac{n/2^i}{\log(n/2^i)}\right)
=\Theta\left(\frac{n}{\log n-i}\right)
\]

Bỏ qua khác biệt hằng số gần mức lá, tổng các mức có dạng:

\[
T(n)=\Theta\left(n\sum_{j=1}^{\log n}\frac{1}{j}\right)
\]

Tổng điều hòa tăng theo \(\Theta(\log\log n)\), nên:

\[
T(n)=\Theta(n\log\log n)
\]

Ví dụ này cho thấy khi không khớp trường hợp chuẩn, cây đệ quy vẫn có thể giải truy hồi trực tiếp.

## 9. Ví dụ tổng hợp: nhận diện đúng từng trường hợp

Xét lần lượt các truy hồi sau.

| Truy hồi | \(a,b\) | \(p=\log_b a\) | Phân loại | Kết quả |
|---|---|---:|---|---|
| \(T(n)=2T(n/2)+1\) | \(2,2\) | 1 | Trường hợp 1 | \(\Theta(n)\) |
| \(T(n)=2T(n/2)+n\) | \(2,2\) | 1 | Trường hợp 2, \(k=0\) | \(\Theta(n\log n)\) |
| \(T(n)=2T(n/2)+n\log n\) | \(2,2\) | 1 | Trường hợp 2, \(k=1\) | \(\Theta(n\log^2 n)\) |
| \(T(n)=2T(n/2)+n^2\) | \(2,2\) | 1 | Trường hợp 3 | \(\Theta(n^2)\) |
| \(T(n)=8T(n/2)+n^2\) | \(8,2\) | 3 | Trường hợp 1 | \(\Theta(n^3)\) |
| \(T(n)=2T(n/2)+n/\log n\) | \(2,2\) | 1 | Ngoài ba trường hợp cơ bản | \(\Theta(n\log\log n)\) |

Ở các ví dụ trường hợp 3 với \(f(n)=n^d\), \(d>p\), điều kiện regularity được thỏa bởi tỷ lệ \(a/b^d<1\).

## 10. Khi nào định lý Master không áp dụng trực tiếp?

Một truy hồi có thể không thuộc dạng chuẩn vì số lượng bài toán con hoặc kích thước từng bài toán con khác nhau.

### Kích thước bài toán con không bằng nhau

Ví dụ:

\[
T(n)=T(n/3)+T(2n/3)+\Theta(n)
\]

Hai lời gọi con có kích thước khác nhau. Không thể chọn một cặp \(a,b\) cố định để viết thành \(aT(n/b)\) mà không làm thay đổi bài toán.

Có thể dùng cây đệ quy, phương pháp thế hoặc các định lý tổng quát cho truy hồi nhiều nhánh có tỷ lệ thu nhỏ khác nhau.

### Kích thước giảm theo một lượng cố định

Ví dụ:

\[
T(n)=T(n-1)+n
\]

Bài toán con giảm từ \(n\) xuống \(n-1\), không phải giảm theo tỷ lệ \(n/b\). Cộng trực tiếp:

\[
T(n)=n+(n-1)+\cdots+1+T(0)
\]

nên \(T(n)=\Theta(n^2)\). Định lý Master chuẩn không phải công cụ phù hợp cho dạng này.

### Không có khoảng cách đa thức cần thiết

Ví dụ:

\[
T(n)=2T(n/2)+n/\log n
\]

Chi phí \(f(n)\) nhỏ hơn \(n^p\), nhưng không nhỏ hơn theo một khoảng đa thức. Trường hợp 1 không thỏa; trường hợp 2 cũng không thỏa dạng logarit với \(k\geq0\). Có thể dùng cây đệ quy hoặc một mở rộng thích hợp.

### Chi phí dao động hoặc không thỏa regularity

Nếu \(f(n)\) dao động mạnh, việc chỉ so sánh \(f(n)\) với \(n^p\) có thể chưa đủ. Trường hợp 3 cần chứng minh \(a f(n/b)\leq c f(n)\) với một \(c<1\) cố định. Nếu không chứng minh được, không được kết luận theo trường hợp 3.

## 11. Cách xử lý khi không khớp dạng chuẩn

Khi truy hồi không thỏa điều kiện của định lý Master, hãy chọn một công cụ phù hợp với cấu trúc thực tế.

- **Cây đệ quy:** phù hợp khi muốn đếm số nút, chi phí mỗi mức và tổng toàn cây.
- **Phương pháp thế:** đoán kết quả rồi chứng minh bằng quy nạp toán học.
- **Khai triển truy hồi:** thay liên tiếp \(T(n)\) bằng các truy hồi nhỏ hơn cho đến điều kiện cơ sở.
- **Tổng trực tiếp:** hữu ích khi truy hồi có dạng \(T(n)=T(n-1)+g(n)\).
- **Định lý Akra–Bazzi:** có thể xử lý một số truy hồi chia để trị với các tỷ lệ kích thước bài toán con khác nhau, khi các giả định của định lý được thỏa mãn.

Không nên ép một truy hồi vào dạng Master bằng cách lấy trung bình kích thước các bài toán con. Làm vậy có thể thay đổi số lượng lời gọi hoặc tổng công việc, dẫn đến kết quả sai.

## 12. Những nhầm lẫn thường gặp

- **Thấy \(T(n/b)\) là áp dụng được định lý Master:** còn phải kiểm tra số lượng và kích thước các bài toán con, chi phí \(f(n)\) và điều kiện của trường hợp.
- **Nhầm \(f(n)\) với toàn bộ thời gian:** \(f(n)\) chỉ là công việc tại nút hiện tại, không bao gồm các lời gọi con.
- **Dùng \(O\) thay cho \(\Theta\) trong trường hợp 2:** trường hợp 2 cần \(f(n)=\Theta(n^p\log^k n)\), không chỉ có cận trên.
- **Bỏ qua \(\varepsilon\) trong trường hợp 1 và 3:** chênh lệch phải là một khoảng đa thức, không chỉ là logarit hoặc một hệ số nhỏ.
- **Bỏ qua regularity ở trường hợp 3:** \(f(n)\) lớn hơn \(n^p\) chưa đủ để kết luận \(T(n)=\Theta(f(n))\).
- **Quên tính \(p=\log_b a\):** so sánh \(f(n)\) với \(n^p\), không phải chỉ với \(n\).
- **Nhầm cơ số logarit:** đổi cơ số chỉ làm thay đổi một hằng số nhân, nhưng số mũ tới hạn phải dùng đúng \(\log_b a\).
- **Bỏ qua điều kiện cơ sở:** cây phải dừng ở kích thước hằng số và tổng chi phí lá phải được tính.
- **Áp dụng cho nhánh có kích thước khác nhau:** truy hồi \(T(n/3)+T(2n/3)+f(n)\) không phải dạng Master chuẩn.
- **Kết luận từ một số giá trị nhỏ:** định lý mô tả hành vi tiệm cận, không dự đoán chính xác thời gian chạy ở mọi kích thước.

## 13. Tự kiểm tra

**Câu 1.** Với \(T(n)=4T(n/2)+n\), số mũ tới hạn \(p\) bằng bao nhiêu?

Đáp án: \(p=\log_2 4=2\).

**Câu 2.** Với \(T(n)=4T(n/2)+n\), thuộc trường hợp nào và kết quả là gì?

Đáp án: \(f(n)=n=O(n^{2-1})\), nên thuộc trường hợp 1 và \(T(n)=\Theta(n^2)\).

**Câu 3.** Với \(T(n)=2T(n/2)+n\log^2 n\), kết quả là gì?

Đáp án: \(p=1\), \(f(n)=\Theta(n^p\log^2 n)\), nên thuộc trường hợp 2 với \(k=2\). Kết quả \(T(n)=\Theta(n\log^3 n)\).

**Câu 4.** Vì sao \(T(n)=2T(n/2)+n^2\) thuộc trường hợp 3?

Đáp án: \(p=1\), \(n^2=\Omega(n^{1+1})\), và \(2f(n/2)=n^2/2\leq c f(n)\) với \(c=1/2<1\). Do đó \(T(n)=\Theta(n^2)\).

**Câu 5.** Vì sao không thể dùng trường hợp 3 chỉ dựa vào \(f(n)=\Omega(n^{p+\varepsilon})\)?

Đáp án: còn phải kiểm tra regularity để bảo đảm tổng chi phí các mức giảm đều theo độ sâu.

**Câu 6.** Truy hồi \(T(n)=T(n/3)+T(2n/3)+n\) có thuộc dạng Master chuẩn không?

Đáp án: không, vì hai bài toán con có kích thước khác nhau. Có thể dùng cây đệ quy hoặc một định lý tổng quát hơn.

**Câu 7.** Với \(T(n)=2T(n/2)+n/\log n\), vì sao ba trường hợp Master cơ bản không áp dụng trực tiếp?

Đáp án: \(f(n)\) nhỏ hơn \(n\) nhưng không nhỏ hơn theo một khoảng đa thức; đồng thời nó không có dạng \(n\log^k n\) với \(k\geq0\). Cần dùng cây đệ quy hoặc mở rộng logarit thích hợp.

## 14. Kết nối định lý Master với mục tiêu phân tích thuật toán

Định lý Master là công cụ hiệu quả khi thuật toán chia đầu vào thành một số cố định các bài toán con có kích thước giảm theo cùng một tỷ lệ. Số mũ \(p=\log_b a\) xác định chi phí mốc của cây lá; so sánh \(f(n)\) với \(n^p\) cho biết công việc ở nút, ở các mức hay ở lá sẽ chi phối tổng thời gian.

Kết luận chỉ đáng tin cậy khi các giả định được kiểm tra đầy đủ. Hãy xác định đúng dạng truy hồi, chứng minh điều kiện của trường hợp được chọn và chuyển sang cây đệ quy hoặc phương pháp khác khi cấu trúc không phù hợp. Nhờ vậy, kết quả phân tích phản ánh đúng công việc của thuật toán thay vì chỉ khớp hình thức với một công thức có sẵn.

