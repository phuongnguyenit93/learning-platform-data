# Chọn phương pháp giải thay vì ép mọi truy hồi vào một công thức

Hệ thức truy hồi mô tả một đại lượng theo các trường hợp nhỏ hơn hoặc các trạng thái trước đó. Trong phân tích thuật toán, truy hồi thường xuất hiện khi thuật toán chia bài toán thành các bài toán con, gọi đệ quy, xử lý một phần tử mỗi bước, hoặc xây dựng kết quả từ các trạng thái đã tính. Giải được truy hồi giúp ta chuyển mô tả thuật toán thành cận thời gian và bộ nhớ theo kích thước đầu vào.

Không có một định lý đơn lẻ giải được mọi dạng truy hồi. Định lý Master rất hữu ích cho một họ truy hồi chia đều, nhưng không trực tiếp áp dụng cho mọi kích thước bài toán con. Cây đệ quy cho thấy tổng chi phí theo từng tầng; phương pháp thế chứng minh một dự đoán bằng quy nạp; Akra–Bazzi xử lý nhiều nhánh có tỷ lệ thu nhỏ khác nhau; phương trình đặc trưng phù hợp với truy hồi tuyến tính có hệ số hằng. Với truy hồi có hiệu giữa các trạng thái liên tiếp, phép cộng dồn hoặc biến đổi đại số đôi khi là lựa chọn tự nhiên hơn.

Vì vậy, kỹ năng quan trọng không chỉ là nhớ công thức. Ta cần nhận dạng cấu trúc truy hồi, kiểm tra giả thiết của từng phương pháp, chọn công cụ phù hợp và xác minh kết quả bằng một lập luận độc lập. Một lời giải tốt phải nêu rõ điều kiện đầu, miền xác định, chi phí ở mỗi bước và lý do phương pháp được chọn có thể áp dụng.

Bài học thuộc môn **Computer Science Algorithm Analysis**, tập trung vào tính đúng đắn, thời gian và bộ nhớ của thuật toán. Nội dung sẽ xây dựng quy trình chọn phương pháp, giải thích các công cụ thường dùng, so sánh phạm vi áp dụng và trình bày các ví dụ từ chia để trị đến truy hồi tuyến tính.

Sau bài học, bạn có thể:

- Đọc một truy hồi và xác định cấu trúc các bài toán con, chi phí ngoài đệ quy và điều kiện dừng.
- Phân biệt truy hồi chia đều, truy hồi nhiều tỷ lệ, truy hồi tuyến tính và truy hồi dạng cộng dồn.
- Kiểm tra giả thiết trước khi áp dụng định lý Master.
- Dùng cây đệ quy để tính chi phí theo tầng và chi phí lá.
- Dùng phương pháp thế để chứng minh cận trên hoặc cận dưới bằng quy nạp.
- Nhận biết khi nào định lý Akra–Bazzi phù hợp với các nhánh có kích thước khác nhau.
- Giải truy hồi tuyến tính bằng phương trình đặc trưng.
- Dùng tổng, phép đổi biến hoặc phép biến đổi để đơn giản hóa truy hồi.
- Xử lý làm tròn, điều kiện đầu và các trường hợp không lũy thừa của kích thước chia.
- Đối chiếu kết quả bằng cách thay lại vào truy hồi hoặc dùng một phương pháp thứ hai.
- Trình bày rõ giả thiết và phạm vi của kết luận tiệm cận.

## 1. Truy hồi đang mô tả điều gì?

Một truy hồi thường có dạng:

\[
T(n)=\text{chi phí tại kích thước }n+\text{chi phí của các trạng thái nhỏ hơn}.
\]

Trong đó \(T(n)\) có thể là thời gian chạy, bộ nhớ phụ, số phép toán hoặc một đại lượng khác. Trước khi giải, cần xác định đúng đại lượng đang được mô hình hóa.

### Ví dụ chia để trị

Một thuật toán chia bài toán kích thước \(n\) thành hai bài toán con kích thước gần \(n/2\), giải đệ quy rồi ghép kết quả với chi phí tuyến tính:

\[
T(n)=2T(n/2)+cn,\qquad T(1)=d.
\]

Hai thành phần có ý nghĩa riêng:

- \(2T(n/2)\): tổng chi phí của hai lời gọi đệ quy.
- \(cn\): chi phí chia dữ liệu, kết hợp kết quả hoặc xử lý ngoài các lời gọi.

Nếu bỏ qua \(cn\), ta có thể đánh giá thấp thuật toán. Nếu đếm \(cn\) hai lần, ta có thể đánh giá quá cao.

### Ví dụ xử lý từng phần tử

Một thuật toán xử lý một phần tử rồi gọi lại chính nó trên phần còn lại có thể có:

\[
T(n)=T(n-1)+cn,\qquad T(0)=d.
\]

Đây không phải truy hồi chia kích thước theo tỷ lệ cố định. Số mức đệ quy là tuyến tính theo \(n\), và chi phí mỗi mức thay đổi theo kích thước còn lại.

### Ví dụ truy hồi tuyến tính

Dãy Fibonacci thỏa mãn:

\[
F(n)=F(n-1)+F(n-2),\qquad F(0)=0,\quad F(1)=1.
\]

Đây là truy hồi tuyến tính theo các số hạng trước. Nó khác với truy hồi thời gian của một thuật toán đệ quy Fibonacci ngây thơ, vốn có thể thỏa một truy hồi cho số lời gọi hoặc thời gian với chi phí hằng số mỗi nút.

Cùng một biểu thức truy hồi có thể mô tả nhiều đại lượng khác nhau. Hãy xác định rõ \(T(n)\) đại diện cho điều gì trước khi tính toán.

## 2. Quy trình chọn phương pháp

Có thể bắt đầu bằng một chuỗi câu hỏi. Mục tiêu là nhận ra cấu trúc toán học trước khi chọn định lý.

### Bước 1: xác định miền và điều kiện đầu

Ghi rõ:

- \(n\) là số nguyên dương, số nguyên không âm hay biến thực?
- Truy hồi dừng ở \(n\le n_0\) hay tại một tập trạng thái cơ sở?
- Các giá trị cơ sở có bị chặn bởi hằng số hay tăng theo tham số khác?
- Có dùng \(\lfloor n/b\rfloor\), \(\lceil n/b\rceil\) hoặc các kích thước không đều không?

Điều kiện đầu là một phần của bài toán. Không thể giải đầy đủ truy hồi chỉ từ công thức cho các kích thước lớn.

### Bước 2: đếm số nhánh và kích thước nhánh

Ví dụ:

\[
T(n)=aT(n/b)+f(n)
\]

có \(a\) nhánh cùng kích thước \(n/b\).

Trong khi:

\[
T(n)=T(n/2)+T(n/3)+f(n)
\]

có hai nhánh với tỷ lệ thu nhỏ khác nhau.

Còn:

\[
T(n)=T(n-1)+f(n)
\]

chỉ có một nhánh, nhưng kích thước giảm theo phép trừ hằng số.

### Bước 3: nhận dạng chi phí ngoài đệ quy

Gọi \(f(n)\) là phần chi phí ngoài các lời gọi nhỏ hơn. Nó có thể là:

- Hằng số: \(\Theta(1)\).
- Tuyến tính: \(\Theta(n)\).
- Tuyến tính nhân logarit: \(\Theta(n\log n)\).
- Đa thức: \(\Theta(n^k)\).
- Chi phí thay đổi theo từng nhánh hoặc từng trạng thái.

Nếu có nhiều nhánh với chi phí khác nhau, cần viết tổng chi phí của chúng thay vì gộp tùy tiện.

### Bước 4: chọn công cụ

| Dạng truy hồi hoặc dấu hiệu | Công cụ nên xem xét | Lý do |
|---|---|---|
| \(T(n)=aT(n/b)+f(n)\), \(a,b\) hằng số | Master | Các nhánh cùng tỷ lệ và cùng số lượng |
| Nhiều nhánh \(T(b_i n)\) với các \(b_i\) khác nhau | Akra–Bazzi hoặc cây đệ quy | Kích thước nhánh không đồng nhất |
| Muốn nhìn tổng chi phí theo từng tầng | Cây đệ quy | Tách số nút, chi phí mỗi nút và số tầng |
| Có dự đoán về \(\Theta\), cần chứng minh | Phương pháp thế | Quy nạp trên kích thước |
| \(T(n)\) phụ thuộc \(T(n-1),\ldots,T(n-k)\) với hệ số hằng | Phương trình đặc trưng | Cấu trúc tuyến tính |
| \(T(n)=T(n-1)+f(n)\) | Cộng dồn hoặc tổng | Khử truy hồi bằng khai triển |
| Truy hồi có phần dư, điều kiện không đều hoặc dạng lạ | Biến đổi, thế, cây hoặc chặn so sánh | Cần đưa về cấu trúc đã hiểu |

Bảng này là hướng dẫn chọn công cụ, không phải quy tắc tự động. Một truy hồi có thể giải được bằng nhiều phương pháp; hãy chọn cách làm cho giả thiết và phép tính rõ nhất.

## 3. Định lý Master: dùng đúng họ truy hồi

Định lý Master cổ điển xét truy hồi:

\[
T(n)=aT(n/b)+f(n),
\]

với \(a\ge1\), \(b>1\) là các hằng số, \(f(n)\) không âm trong miền đủ lớn và điều kiện cơ sở thích hợp. Đặt:

\[
p=\log_b a.
\]

Đại lượng \(n^p\) là tổng quy mô lá ở mức cuối nếu mỗi nút tạo \(a\) nút con có kích thước \(n/b\).

Một phiên bản phổ biến có ba trường hợp.

### Trường hợp 1: chi phí ngoài đệ quy nhỏ hơn

Nếu tồn tại \(\varepsilon>0\) sao cho:

\[
f(n)=O(n^{p-\varepsilon}),
\]

thì:

\[
\boxed{T(n)=\Theta(n^p).}
\]

Công việc ở các lá chi phối tổng chi phí.

### Trường hợp 2: chi phí cân bằng

Nếu:

\[
f(n)=\Theta(n^p\log^k n)
\]

với \(k\ge0\), thì:

\[
\boxed{T(n)=\Theta(n^p\log^{k+1}n).}
\]

Mỗi tầng có chi phí cùng bậc, và có \(\Theta(\log n)\) tầng.

### Trường hợp 3: chi phí ngoài đệ quy lớn hơn

Nếu tồn tại \(\varepsilon>0\) sao cho:

\[
f(n)=\Omega(n^{p+\varepsilon})
\]

và điều kiện đều đặn được thỏa mãn, chẳng hạn tồn tại \(c<1\) sao cho với \(n\) đủ lớn:

\[
a f(n/b)\le c f(n),
\]

thì:

\[
\boxed{T(n)=\Theta(f(n)).}
\]

Điều kiện đều đặn ngăn chi phí ở các mức con tăng quá mạnh so với chi phí ở mức hiện tại. Không được bỏ qua điều kiện này khi dùng trường hợp 3 của phiên bản cổ điển.

### Ví dụ: \(T(n)=2T(n/2)+n\)

Ta có \(a=2\), \(b=2\), nên:

\[
p=\log_2 2=1.
\]

Và \(f(n)=n=\Theta(n^p)\), thuộc trường hợp 2 với \(k=0\). Do đó:

\[
T(n)=\Theta(n\log n).
\]

### Ví dụ: \(T(n)=3T(n/2)+n\)

Ở đây:

\[
p=\log_2 3\approx1.585.
\]

Chi phí \(f(n)=n\) nhỏ hơn \(n^p\) một bậc đa thức: có thể chọn \(\varepsilon=p-1>0\). Trường hợp 1 cho:

\[
T(n)=\Theta(n^{\log_2 3}).
\]

### Khi Master không áp dụng trực tiếp

Không nên áp dụng công thức trên nếu:

- Số nhánh không cố định.
- Kích thước các nhánh không cùng là \(n/b\).
- Hệ số hoặc tỷ lệ thu nhỏ phụ thuộc mạnh vào \(n\).
- Truy hồi có dạng \(T(n)=T(n-1)+f(n)\).
- Chi phí hoặc điều kiện cơ sở không thỏa các giả thiết cần thiết.
- Hàm \(f(n)\) dao động mạnh khiến không thể xếp vào một trường hợp đã nêu.

Một số mở rộng của định lý Master xử lý được các biến thể, nhưng cần nêu đúng phiên bản và điều kiện. Nếu chưa xác định được giả thiết, hãy chuyển sang cây đệ quy, phương pháp thế hoặc Akra–Bazzi.

## 4. Cây đệ quy: nhìn tổng chi phí theo tầng

Cây đệ quy biến truy hồi thành một cây các lời gọi. Mỗi nút biểu diễn một lời gọi, trọng số của nút là chi phí ngoài các lời gọi con.

Với:

\[
T(n)=aT(n/b)+f(n),
\]

ở tầng \(i\):

- Số nút là \(a^i\).
- Kích thước mỗi bài toán con là \(n/b^i\).
- Chi phí ngoài đệ quy của mỗi nút là \(f(n/b^i)\).
- Tổng chi phí tầng \(i\) là \(a^i f(n/b^i)\).

Nếu kích thước giảm đến hằng số, chiều cao cây là \(\Theta(\log_b n)\). Chi phí lá cần được cộng riêng hoặc đưa vào tổng tầng cuối.

Do đó, dạng tổng thường gặp là:

\[
T(n)=
\sum_{i=0}^{\lfloor\log_b n\rfloor}
a^i f(n/b^i)
+\text{chi phí lá},
\]

với điều chỉnh phù hợp cho các tầng cuối và điều kiện cơ sở.

### Ví dụ: \(T(n)=2T(n/2)+n\)

Ở tầng \(i\):

- Có \(2^i\) nút.
- Mỗi nút xử lý dữ liệu kích thước \(n/2^i\).
- Chi phí mỗi nút là \(n/2^i\).

Vì vậy, tổng chi phí tầng:

\[
2^i\cdot\frac{n}{2^i}=n.
\]

Có \(\log_2 n\) tầng trước lá, mỗi tầng tốn \(\Theta(n)\). Số lá là \(n\), mỗi lá tốn \(\Theta(1)\), nên tổng chi phí lá là \(\Theta(n)\).

Suy ra:

\[
T(n)=\Theta(n\log n).
\]

### Khi cây đệ quy đặc biệt hữu ích

Cây đệ quy hữu ích khi:

- Muốn kiểm tra trực giác trước khi áp dụng Master.
- Chi phí giữa các tầng không giống nhau.
- Kích thước nhánh không đều nhưng vẫn có thể tính tổng.
- Muốn xác định tầng nào chi phối.
- Cần nhìn riêng chi phí lá, chi phí kết hợp và độ sâu.

### Không dừng ở hình vẽ

Một cây vẽ đẹp chưa phải chứng minh. Cần viết rõ số nút mỗi tầng, chi phí từng nút, tổng tầng và số tầng. Nếu cây không cân bằng, không được dùng công thức số nút \(a^i\) một cách máy móc.

## 5. Phương pháp thế: đoán rồi chứng minh

Phương pháp thế (*substitution method*) gồm hai phần:

1. Dự đoán dạng tiệm cận từ cấu trúc truy hồi hoặc từ một phương pháp khám phá khác.
2. Chứng minh dự đoán bằng quy nạp, thay giả thiết quy nạp vào truy hồi.

Phương pháp này rất linh hoạt, nhưng chỉ có giá trị khi bước quy nạp được trình bày đầy đủ.

### Ví dụ: chứng minh cận trên cho \(T(n)=2T(n/2)+n\)

Ta dự đoán:

\[
T(n)=O(n\log n).
\]

Giả sử với mọi kích thước nhỏ hơn \(n\), có:

\[
T(n/2)\le c(n/2)\log_2(n/2)
\]

với một hằng số \(c>0\). Thay vào truy hồi:

\[
\begin{aligned}
T(n)
&\le 2c\frac n2\log_2(n/2)+n\\
&=cn(\log_2 n-1)+n\\
&=cn\log_2 n-(c-1)n.
\end{aligned}
\]

Nếu \(c\ge1\), ta có:

\[
T(n)\le cn\log_2 n.
\]

Chọn \(c\) đủ lớn để bao phủ các trường hợp cơ sở, ta có cận trên \(O(n\log n)\).

Để kết luận \(\Theta(n\log n)\), còn cần cận dưới \(\Omega(n\log n)\). Có thể chứng minh tương tự bằng bất đẳng thức dưới hoặc dùng cây đệ quy.

### Tại sao đôi khi cần đoán mạnh hơn?

Một dự đoán quá yếu có thể không đủ để đóng bước quy nạp. Ví dụ, nếu muốn chứng minh \(T(n)\le cn^2\), phép thay có thể tạo thêm một hạng tuyến tính không thể hấp thụ với hằng số đang chọn ở một số dạng truy hồi.

Ta có thể thử một giả thuyết mạnh hơn, chẳng hạn:

\[
T(n)\le cn^2-dn
\]

với \(d>0\), rồi chọn \(c,d\) phù hợp. Việc thêm hạng hiệu chỉnh không thay đổi bậc tiệm cận nhưng có thể làm bất đẳng thức quy nạp khép kín.

### Cận trên và cận dưới phải tách biệt

Để chứng minh \(\Theta(g(n))\), cần cả:

\[
T(n)=O(g(n))
\]

và:

\[
T(n)=\Omega(g(n)).
\]

Một phép quy nạp chỉ chứng minh một chiều không đủ để kết luận \(\Theta\). Hãy ghi rõ giả thiết quy nạp, miền kích thước, hằng số và điều kiện cơ sở cho từng cận.

## 6. Akra–Bazzi: nhiều nhánh với tỷ lệ khác nhau

Định lý Akra–Bazzi mở rộng cách phân tích nhiều truy hồi chia để trị có kích thước con không đồng nhất.

Một dạng thường dùng là:

\[
T(x)=\sum_{i=1}^{k}a_iT(b_i x+h_i(x))+g(x),
\]

trong đó:

- \(a_i>0\) là trọng số hoặc số lần xuất hiện của nhánh thứ \(i\).
- \(0<b_i<1\) là tỷ lệ thu nhỏ của nhánh.
- \(h_i(x)\) là sai lệch nhỏ so với \(b_i x\), thường cần thỏa điều kiện tăng trưởng đủ nhỏ như \(h_i(x)=O(x/\log^2x)\) trong một phiên bản chuẩn.
- \(g(x)\) là chi phí ngoài đệ quy, không âm và thỏa các điều kiện chính quy của định lý.

Tìm số thực \(p\) thỏa:

\[
\boxed{\sum_{i=1}^{k}a_i b_i^p=1.}
\]

Với các giả thiết phù hợp, nghiệm tiệm cận có dạng:

\[
\boxed{
T(x)=\Theta\left(
x^p\left(1+\int_1^x\frac{g(u)}{u^{p+1}}\,du\right)
\right).
}
\]

Phải kiểm tra điều kiện của phiên bản Akra–Bazzi đang sử dụng; công thức không tự động áp dụng cho mọi truy hồi có nhiều nhánh.

### Ví dụ: \(T(n)=T(n/2)+T(n/3)+n\)

Ta có \(a_1=a_2=1\), \(b_1=1/2\), \(b_2=1/3\). Số \(p\) thỏa:

\[
2^{-p}+3^{-p}=1.
\]

Nghiệm là một hằng số dương, xấp xỉ \(p\approx0.788\). Vì \(g(u)=u\), tích phân có dạng:

\[
\int_1^n\frac{u}{u^{p+1}}\,du
=
\int_1^n u^{-p}\,du
=
\Theta(n^{1-p})
\]

do \(0<p<1\). Thay vào công thức:

\[
T(n)=\Theta(n^p(1+n^{1-p}))
=\Theta(n).
\]

Nhánh chi phí tuyến tính chi phối.

### Ví dụ: cùng cấu trúc nhưng chi phí ngoài là hằng số

Xét:

\[
T(n)=T(n/2)+T(n/3)+1.
\]

Vẫn có \(p\) thỏa \(2^{-p}+3^{-p}=1\). Bây giờ:

\[
\int_1^n\frac{1}{u^{p+1}}\,du=\Theta(1)
\]

vì \(p>0\). Do đó:

\[
T(n)=\Theta(n^p).
\]

Ở ví dụ này, tổng số lá và cấu trúc nhánh chi phối.

### Khi nào nên chọn Akra–Bazzi?

Hãy cân nhắc phương pháp này khi:

- Có số lượng nhánh cố định.
- Kích thước các nhánh là các tỷ lệ khác nhau của \(n\).
- Có thể mô hình hóa sai lệch do làm tròn hoặc hằng số cộng.
- Chi phí ngoài đệ quy đủ chính quy.
- Định lý Master không phù hợp vì các nhánh không cùng kích thước.

Nếu sai lệch hoặc hàm chi phí không thỏa giả thiết, cây đệ quy hoặc phương pháp thế có thể là lựa chọn an toàn hơn.

## 7. Truy hồi tuyến tính và phương trình đặc trưng

Một truy hồi tuyến tính hệ số hằng có dạng:

\[
T(n)=c_1T(n-1)+c_2T(n-2)+\cdots+c_kT(n-k)+g(n),
\]

trong đó \(c_i\) là các hằng số. Nếu \(g(n)=0\), truy hồi là thuần nhất.

Với truy hồi thuần nhất, thử nghiệm nghiệm dạng:

\[
T(n)=r^n.
\]

Thay vào truy hồi và chia cho \(r^{n-k}\) (với \(r\ne0\)) sẽ thu được phương trình đặc trưng. Nghiệm của phương trình này quyết định dạng nghiệm tổng quát.

### Ví dụ Fibonacci

Xét:

\[
F(n)=F(n-1)+F(n-2).
\]

Đặt \(F(n)=r^n\), ta được:

\[
r^2=r+1.
\]

Phương trình đặc trưng:

\[
r^2-r-1=0.
\]

Hai nghiệm:

\[
\phi=\frac{1+\sqrt5}{2},\qquad
\psi=\frac{1-\sqrt5}{2}.
\]

Nghiệm tổng quát:

\[
F(n)=A\phi^n+B\psi^n.
\]

Vì \(|\psi|<1<\phi\), với điều kiện đầu Fibonacci chuẩn, số hạng \(\phi^n\) chi phối:

\[
F(n)=\Theta(\phi^n).
\]

### Nghiệm lặp

Nếu phương trình đặc trưng có nghiệm \(r\) bội \(m\), nghiệm tương ứng có các dạng:

\[
r^n,\;nr^n,\;n^2r^n,\;\ldots,\;n^{m-1}r^n.
\]

Nếu có nhiều nghiệm khác nhau, nghiệm tổng quát là tổ hợp tuyến tính của các thành phần tương ứng. Khi có nghiệm phức, cặp liên hợp tạo ra biểu thức thực có dao động, nhưng độ lớn vẫn được quyết định bởi môđun của nghiệm.

### Truy hồi không thuần nhất

Khi \(g(n)\ne0\), nghiệm tổng quát gồm:

- Nghiệm của truy hồi thuần nhất.
- Một nghiệm riêng phù hợp với \(g(n)\).

Có thể tìm nghiệm riêng bằng phương pháp đoán dạng, hệ số bất định hoặc hàm sinh. Nếu \(g(n)\) có dạng đặc biệt, cần kiểm tra xem dạng đoán có trùng với nghiệm thuần nhất hay không; nếu trùng, phải nhân thêm lũy thừa của \(n\).

### Khi nào dùng phương trình đặc trưng?

Phương pháp này phù hợp khi truy hồi tuyến tính theo các số hạng trước với số bước lùi hữu hạn và hệ số hằng. Nó không phải công cụ trực tiếp cho truy hồi chia để trị như \(T(n)=2T(n/2)+n\).

## 8. Truy hồi dạng cộng dồn và khai triển trực tiếp

Một truy hồi chỉ có một trạng thái trước đó đôi khi giải nhanh nhất bằng cách khai triển.

### Dạng \(T(n)=T(n-1)+f(n)\)

Khai triển:

\[
\begin{aligned}
T(n)
&=T(n-1)+f(n)\\
&=T(n-2)+f(n-1)+f(n)\\
&=\cdots\\
&=T(0)+\sum_{i=1}^{n}f(i).
\end{aligned}
\]

Bài toán trở thành ước lượng tổng.

### Ví dụ: \(T(n)=T(n-1)+n\)

Ta có:

\[
T(n)=T(0)+\sum_{i=1}^{n}i
=T(0)+\frac{n(n+1)}2.
\]

Vì vậy:

\[
T(n)=\Theta(n^2).
\]

### Ví dụ: \(T(n)=T(n-1)+1/n\)

Khai triển thành tổng điều hòa:

\[
T(n)=T(0)+\sum_{i=1}^{n}\frac1i
=\Theta(\log n).
\]

### Truy hồi có hệ số nhân

Với:

\[
T(n)=cT(n-1)+f(n),
\]

khai triển cho:

\[
T(n)=c^nT(0)+\sum_{i=1}^{n}c^{n-i}f(i).
\]

Dạng tổng này cho thấy ảnh hưởng của điều kiện đầu và chi phí từng bước. Tùy \(c\) và \(f(i)\), có thể dùng tổng hình học, so sánh hoặc phương pháp thế để tìm bậc tiệm cận.

## 9. Biến đổi truy hồi trước khi giải

Một số truy hồi không khớp ngay với một định lý nhưng có thể biến đổi để trở nên đơn giản.

### Đổi biến theo kích thước

Nếu kích thước giảm theo một phép chia lặp, đặt \(m=\log_b n\) đôi khi biến truy hồi theo \(n\) thành truy hồi theo \(m\).

Ví dụ:

\[
T(n)=T(\sqrt n)+1.
\]

Đặt \(m=\log_2 n\). Khi đó \(\log_2\sqrt n=m/2\), nên truy hồi trở thành:

\[
U(m)=U(m/2)+1,
\]

với \(U(m)=T(2^m)\). Chiều sâu là \(\Theta(\log m)\), do đó:

\[
T(n)=\Theta(\log\log n).
\]

Cần kiểm tra miền và điều kiện dừng sau khi đổi biến.

### Khử một số hạng

Nếu truy hồi chứa \(T(n)-T(n-1)\), lấy hiệu có thể đơn giản hóa:

\[
T(n)-T(n-1)=f(n).
\]

Khi đó chỉ cần cộng dồn \(f(n)\).

### Chặn bằng truy hồi đơn giản hơn

Nếu không giải được chính xác, có thể tìm các hàm \(L(n)\), \(U(n)\) sao cho:

\[
L(n)\le T(n)\le U(n)
\]

và giải hai truy hồi đơn giản hơn để suy ra cận. Cần chứng minh quan hệ so sánh được bảo toàn qua phép đệ quy; không được thay từng thành phần mà không kiểm tra tính đơn điệu hoặc dấu.

## 10. Làm tròn và kích thước không phải lũy thừa

Trong mã nguồn, kích thước bài toán thường được chia bằng phép chia nguyên:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+cn.
\]

Đây không hoàn toàn giống \(2T(n/2)+cn\), nhưng hai nhánh vẫn gần bằng nhau.

Với các điều kiện cơ sở và tính chính quy thông thường, làm tròn xuống hoặc lên thường không thay đổi bậc tiệm cận của truy hồi chia đều. Tuy nhiên, cần giải thích vì sao các sai khác hằng số không làm thay đổi kết quả.

### Những điều cần kiểm tra

- Mọi nhánh có kích thước nhỏ hơn \(n\) khi \(n\) đủ lớn.
- Kích thước giảm đủ nhanh để truy hồi kết thúc.
- Các trường hợp cơ sở bao phủ mọi kích thước nhỏ.
- Phần dư do chia nguyên không làm xuất hiện một nhánh có kích thước lớn bất thường.
- Chi phí mỗi mức vẫn có thể bị chặn bằng hàm tiệm cận đã dùng.

Nếu truy hồi có kích thước con không đều, hãy xem xét cây đệ quy hoặc Akra–Bazzi thay vì tự thay tất cả kích thước bằng \(n/b\).

## 11. Truy hồi kỳ vọng trong thuật toán ngẫu nhiên

Thuật toán ngẫu nhiên có thể dẫn đến truy hồi cho thời gian kỳ vọng. Khi đó, phải lấy kỳ vọng đúng theo các biến ngẫu nhiên của thuật toán.

Ví dụ, một thuật toán chọn ngẫu nhiên vị trí phân hoạch. Gọi \(T(n)\) là thời gian kỳ vọng. Nếu mọi vị trí phân hoạch có xác suất bằng nhau và chi phí phân hoạch là \(cn\), ta có dạng:

\[
T(n)=cn+\frac1n\sum_{k=0}^{n-1}
\left(T(k)+T(n-1-k)\right).
\]

Do tính đối xứng:

\[
T(n)=cn+\frac2n\sum_{k=0}^{n-1}T(k)
\]

với điều chỉnh chỉ số theo điều kiện cơ sở.

Không thể chọn một kích thước con trung bình rồi viết \(2T(n/2)\) mà không chứng minh phép thay thế đó bảo toàn kỳ vọng. Hàm \(T\) có thể phi tuyến theo kích thước, nên nói chung:

\[
\mathbb{E}[T(K)]\ne T(\mathbb{E}[K]).
\]

### Đối thủ thích nghi

Nếu đầu vào được chọn dựa trên quyết định ngẫu nhiên đã quan sát, truy hồi kỳ vọng có thể phụ thuộc vào trạng thái hoặc lịch sử. Khi đó, cần dùng kỳ vọng có điều kiện theo lịch sử trước khi chọn yêu cầu mới.

Hãy ghi rõ:

- Nguồn ngẫu nhiên nằm ở thuật toán hay đầu vào.
- Biến nào được lấy kỳ vọng.
- Đầu vào có cố định trước khi tung ngẫu nhiên không.
- Trạng thái nào quyết định phân phối của các nhánh tiếp theo.

## 12. So sánh các công cụ bằng ví dụ

Các truy hồi sau có hình thức khác nhau và cần công cụ khác nhau.

| Truy hồi | Phương pháp tự nhiên | Kết quả |
|---|---|---|
| \(T(n)=2T(n/2)+n\) | Master hoặc cây đệ quy | \(\Theta(n\log n)\) |
| \(T(n)=3T(n/2)+n\) | Master | \(\Theta(n^{\log_2 3})\) |
| \(T(n)=T(n/2)+T(n/3)+n\) | Akra–Bazzi hoặc cây | \(\Theta(n)\) |
| \(T(n)=T(n-1)+n\) | Khai triển thành tổng | \(\Theta(n^2)\) |
| \(T(n)=T(n-1)+1/n\) | Tổng điều hòa | \(\Theta(\log n)\) |
| \(F(n)=F(n-1)+F(n-2)\) | Phương trình đặc trưng | \(\Theta(\phi^n)\) |
| \(T(n)=T(\sqrt n)+1\) | Đổi biến logarit | \(\Theta(\log\log n)\) |

Một truy hồi có thể có nhiều cách giải đúng. Bảng nêu phương pháp tự nhiên, không khẳng định đó là con đường duy nhất.

## 13. Ví dụ chọn phương pháp từ đầu đến cuối

Giả sử một thuật toán chia dữ liệu thành hai phần không bằng nhau, kích thước gần \(n/2\) và \(n/3\), xử lý cả hai rồi quét toàn bộ đầu vào với chi phí tuyến tính. Truy hồi là:

\[
T(n)=T(n/2)+T(n/3)+cn.
\]

### Nhận dạng cấu trúc

Có hai nhánh, nhưng tỷ lệ thu nhỏ khác nhau. Vì vậy, truy hồi không thuộc trực tiếp dạng \(aT(n/b)+f(n)\) của Master cổ điển.

### Chọn công cụ

Ta có thể dùng cây đệ quy để xem tổng kích thước dữ liệu ở từng tầng, hoặc dùng Akra–Bazzi nếu các giả thiết về nhánh và chi phí được thỏa.

### Dùng Akra–Bazzi

Tìm \(p\) từ:

\[
(1/2)^p+(1/3)^p=1.
\]

Vì \(0<p<1\), tích phân cho \(g(u)=cu\) có bậc:

\[
\int_1^n\frac{cu}{u^{p+1}}\,du
=\Theta(n^{1-p}).
\]

Do đó:

\[
T(n)=\Theta(n^p(1+n^{1-p}))=\Theta(n).
\]

### Kiểm tra trực giác

Ở mỗi lời gọi, kích thước hai nhánh cộng lại khoảng:

\[
n/2+n/3=5n/6.
\]

Tổng kích thước ở một tầng giảm theo tỷ lệ nhỏ hơn 1. Tổng chi phí quét qua các tầng vì thế bị chặn bởi một cấp số nhân có tổng \(\Theta(n)\), phù hợp với kết quả.

Ví dụ này minh họa lợi ích của việc nhận dạng tỷ lệ nhánh trước khi chọn định lý.

## 14. Tách chi phí thời gian, bộ nhớ và số lời gọi

Một truy hồi thường được viết cho thời gian, nhưng không nên mặc định nó đồng thời mô tả bộ nhớ.

### Thời gian

Nếu các bài toán con được xử lý tuần tự, thời gian của các nhánh được cộng. Nếu chúng chạy song song, cần mô hình work và span riêng thay vì cộng thời gian theo cách tuần tự.

### Bộ nhớ ngăn xếp

Với đệ quy tuần tự, bộ nhớ ngăn xếp thường phụ thuộc độ sâu đệ quy và dữ liệu cục bộ còn sống tại mỗi mức. Ví dụ, độ sâu \(\Theta(\log n)\) với mỗi khung ngăn xếp \(O(1)\) cho bộ nhớ ngăn xếp \(O(\log n)\).

### Bộ nhớ dữ liệu

Nếu mỗi lời gọi cấp phát một mảng kích thước tỷ lệ với bài toán con và giữ nó cho tới khi các lời gọi con hoàn thành, bộ nhớ cực đại có thể khác với tổng dung lượng được cấp phát qua toàn bộ quá trình.

### Số lời gọi

Có thể lập một truy hồi khác \(N(n)\) cho số nút hoặc số lời gọi. Đôi khi \(N(n)\) có cùng dạng với thời gian nếu mỗi nút tốn chi phí hằng số; nhưng nếu chi phí nút phụ thuộc kích thước, hai đại lượng sẽ khác nhau.

Hãy đặt tên truy hồi theo đại lượng đang phân tích, chẳng hạn \(T(n)\) cho thời gian, \(S(n)\) cho bộ nhớ hoặc \(N(n)\) cho số lời gọi.

## 15. Những lỗi thường gặp khi chọn phương pháp

**Áp dụng Master chỉ vì thấy ký hiệu \(T(n)\).** Master yêu cầu cấu trúc nhánh và tỷ lệ thu nhỏ cụ thể. Truy hồi giảm \(n-1\) hoặc có các nhánh kích thước khác nhau không tự động thuộc dạng này.

**Bỏ qua điều kiện đều đặn của trường hợp 3.** Chi phí ngoài đệ quy lớn hơn về bậc chưa đủ trong mọi phiên bản Master cổ điển.

**Cộng chi phí các nhánh song song khi tính span.** Với span, các nhánh độc lập đóng góp bằng nhánh dài nhất; với work hoặc thời gian tuần tự, tổng công việc vẫn phải cộng.

**Chỉ đếm số tầng mà quên chi phí mỗi tầng.** Cây có chiều cao \(\log n\) không có nghĩa thời gian là \(O(\log n)\). Cần nhân số nút với chi phí từng nút ở mỗi tầng.

**Bỏ chi phí lá.** Các lá có thể đóng góp phần lớn tổng work.

**Dùng kết quả \(\Theta\) làm giả thiết quy nạp thiếu chính xác.** Khi chứng minh, hãy chuyển thành bất đẳng thức với hằng số cụ thể và xử lý điều kiện cơ sở.

**Chứng minh cận trên rồi kết luận \(\Theta\).** Cần thêm cận dưới.

**Thay kỳ vọng của hàm bằng hàm tại giá trị kỳ vọng.** Nói chung, \(\mathbb{E}[T(K)]\) không bằng \(T(\mathbb{E}[K])\).

**Quên làm tròn.** Nếu nhánh có kích thước \(\lfloor n/2\rfloor\), phải giải thích vì sao sai khác do làm tròn không đổi bậc hoặc đưa chúng vào lập luận.

**Dùng phương trình đặc trưng cho truy hồi chia để trị.** Phương trình đặc trưng dành cho truy hồi tuyến tính theo các số hạng trước với hệ số hằng, không phải công cụ mặc định cho mọi truy hồi.

**Chỉ chọn phương pháp theo kết quả mong muốn.** Cần nêu giả thiết và chứng minh phương pháp thực sự áp dụng được.

## 16. Checklist trình bày một lời giải truy hồi

Một lời giải có thể được kiểm tra theo trình tự sau:

1. Ghi đại lượng cần phân tích và miền của \(n\).
2. Chép lại truy hồi cùng mọi điều kiện đầu.
3. Xác định số nhánh, kích thước từng nhánh và chi phí ngoài đệ quy.
4. Nêu vì sao định lý hoặc phương pháp được chọn phù hợp.
5. Ghi các tham số và điều kiện cần thiết của phương pháp.
6. Tính các đại lượng trung gian, chẳng hạn \(p=\log_ba\), phương trình đặc trưng hoặc tổng theo tầng.
7. Xử lý chi phí lá, làm tròn và trường hợp cơ sở.
8. Chứng minh cận trên và cận dưới nếu kết luận \(\Theta\).
9. Thay kết quả dự đoán vào truy hồi để kiểm tra tính nhất quán.
10. Nêu rõ kết luận là cho thời gian, bộ nhớ, work, span hay một đại lượng khác.

Nếu một bước quan trọng chưa được chứng minh, hãy ghi đó là giả thiết hoặc tiếp tục hoàn thiện lập luận thay vì bỏ qua.

## 17. Bài tập tự kiểm tra

### Bài 1 — Nhận dạng Master

Truy hồi \(T(n)=4T(n/2)+n^2\) có thuộc dạng Master cổ điển không?

**Đáp án:** Có. \(a=4\), \(b=2\), \(p=\log_2 4=2\), và \(f(n)=\Theta(n^2)\) thuộc trường hợp cân bằng. Vì vậy \(T(n)=\Theta(n^2\log n)\).

### Bài 2 — Nhận dạng nhánh không đều

Truy hồi \(T(n)=T(n/2)+T(n/3)+n\) có thể áp dụng trực tiếp Master cổ điển không?

**Đáp án:** Không, vì hai nhánh có tỷ lệ thu nhỏ khác nhau. Có thể dùng Akra–Bazzi nếu giả thiết được thỏa, hoặc phân tích cây đệ quy.

### Bài 3 — Cộng dồn

Giải \(T(n)=T(n-1)+2n\), \(T(0)=1\).

**Đáp án:**

\[
T(n)=1+2\sum_{i=1}^{n}i
=1+n(n+1)=\Theta(n^2).
\]

### Bài 4 — Tổng điều hòa

Giải bậc tiệm cận của \(T(n)=T(n-1)+1/n\), với \(T(1)=1\).

**Đáp án:**

\[
T(n)=1+\sum_{i=2}^{n}\frac1i=\Theta(\log n).
\]

### Bài 5 — Phương trình đặc trưng

Truy hồi \(F(n)=F(n-1)+F(n-2)\) phù hợp với công cụ nào?

**Đáp án:** Phương trình đặc trưng vì đây là truy hồi tuyến tính hệ số hằng theo hai số hạng trước.

### Bài 6 — Đổi biến

Với \(T(n)=T(\sqrt n)+1\), đặt \(m=\log_2n\). Truy hồi mới là gì?

**Đáp án:** Nếu \(U(m)=T(2^m)\), ta có \(U(m)=U(m/2)+1\), nên \(U(m)=\Theta(\log m)\) và \(T(n)=\Theta(\log\log n)\).

### Bài 7 — Vai trò của lá

Với \(T(n)=2T(n/2)+1\), số lá có bậc nào và kết quả thời gian là gì?

**Đáp án:** Có \(\Theta(n)\) lá, mỗi lá có chi phí hằng số; tổng thời gian là \(\Theta(n)\).

### Bài 8 — Cận \(\Theta\)

Nếu phương pháp thế chỉ chứng minh \(T(n)=O(n\log n)\), có thể kết luận \(T(n)=\Theta(n\log n)\) không?

**Đáp án:** Không. Cần thêm chứng minh \(T(n)=\Omega(n\log n)\).

### Bài 9 — Kỳ vọng

Có thể thay \(\mathbb{E}[T(K)]\) bằng \(T(\mathbb{E}[K])\) trong mọi truy hồi ngẫu nhiên không?

**Đáp án:** Không. Hàm \(T\) nói chung không tuyến tính và hai biểu thức kỳ vọng không nhất thiết bằng nhau.

### Bài 10 — Chọn công cụ

Một truy hồi có nhiều nhánh kích thước \(b_i n\) với các \(b_i\) khác nhau và chi phí ngoài đệ quy trơn. Nên xem xét công cụ nào?

**Đáp án:** Akra–Bazzi nếu các điều kiện của định lý được thỏa; cây đệ quy cũng là cách trực quan để phân tích tổng chi phí.

## 18. Tiêu chí hoàn thành bài học

Bạn đã nắm được cách chọn phương pháp giải truy hồi khi có thể:

- Xác định đại lượng, miền và điều kiện đầu của truy hồi.
- Nhận dạng số nhánh, tỷ lệ thu nhỏ và chi phí ngoài đệ quy.
- Nêu đúng các giả thiết của Master trước khi dùng định lý.
- Tính tổng chi phí theo tầng bằng cây đệ quy.
- Dùng quy nạp để chứng minh dự đoán bằng phương pháp thế.
- Chọn Akra–Bazzi cho các nhánh có tỷ lệ khác nhau khi thỏa điều kiện.
- Giải truy hồi tuyến tính bằng phương trình đặc trưng.
- Khử truy hồi cộng dồn thành tổng hoặc đổi biến để đơn giản hóa.
- Xử lý điều kiện cơ sở, làm tròn và chi phí lá.
- Phân biệt cận trên, cận dưới và kết luận \(\Theta\).
- Phân tích đúng kỳ vọng khi truy hồi xuất hiện trong thuật toán ngẫu nhiên.
- Giải thích vì sao một phương pháp phù hợp với cấu trúc truy hồi cụ thể.

Không có một công thức nào thay thế được bước đọc cấu trúc truy hồi. Hãy bắt đầu từ số nhánh, kích thước bài toán con, chi phí ngoài đệ quy và điều kiện đầu; sau đó chọn công cụ có giả thiết khớp nhất. Khi kết quả đã tìm được, kiểm tra lại bằng cách thay vào truy hồi hoặc dùng một lập luận độc lập để bảo đảm cận tiệm cận phản ánh đúng thuật toán.
