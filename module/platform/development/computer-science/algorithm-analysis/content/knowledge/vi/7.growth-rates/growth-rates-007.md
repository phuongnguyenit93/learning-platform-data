# Tốc độ tăng trưởng

## Các hàm không so sánh được theo một thứ tự tiệm cận duy nhất

Khi học phân tích thuật toán, ta thường sắp xếp các hàm theo tốc độ tăng: hằng số, logarit, tuyến tính, đa thức, hàm mũ và giai thừa. Với những hàm quen thuộc này, ta thường tìm được một thứ tự tăng trưởng rõ ràng. Chẳng hạn, \(n\log n\) tăng chậm hơn \(n^2\), còn \(n^2\) tăng chậm hơn \(2^n\).

Tuy nhiên, không phải mọi cặp hàm đều có thể được xếp vào một thứ tự tiệm cận duy nhất. Có những hàm mà mỗi hàm lại lớn hơn hàm kia trên những dãy đầu vào khác nhau, và sự vượt trội đó lặp lại ở các kích thước lớn tùy ý. Khi ấy, không hàm nào là cận trên tiệm cận của hàm còn lại. Ta gọi chúng là **không so sánh được theo Big-O** (asymptotically incomparable).

Hiểu hiện tượng này giúp tránh giả định rằng mọi hàm thời gian đều nằm trong một danh sách tăng trưởng tuyến tính. Nó cũng làm rõ vai trò của O, Ω và Θ: O tạo ra một quan hệ thứ tự bộ phận trên các lớp hàm, chứ không phải một thứ tự toàn phần.

Bài học thuộc chương **Tốc độ tăng trưởng** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Sau bài học, người học có thể:

- Phân biệt hai hàm cùng bậc, hai hàm có thứ tự Big-O và hai hàm không so sánh được.
- Diễn giải quan hệ Big-O như một thứ tự bộ phận.
- Chứng minh hai hàm không so sánh được bằng các dãy con đầu vào.
- Phân tích ví dụ về hàm dao động và xác định cận trên chung.
- Phân biệt không so sánh được với việc giới hạn của tỷ số không tồn tại.
- Áp dụng cách lập luận này khi phân tích chi phí thuật toán phụ thuộc cấu trúc hoặc loại đầu vào.

## 1. Thứ tự tăng trưởng quen thuộc không bao phủ mọi hàm

Với những hàm dương quen thuộc, ta có thể so sánh tốc độ tăng bằng cách xét tỷ số hoặc dùng các định lý giới hạn:

\[
1 \prec \log n \prec n \prec n\log n \prec n^2 \prec n^3 \prec 2^n \prec n!
\]

Ở đây, \(f\prec g\) có nghĩa là \(f(n)=o(g(n))\): tỷ số \(f(n)/g(n)\) tiến về 0 khi n tăng vô hạn.

Ví dụ:

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}\longrightarrow 0
\]

nên:

\[
n\log n=o(n^2)
\]

Vì vậy \(n\log n=O(n^2)\), nhưng \(n^2\) không phải O(n log n).

Danh sách trên là một thứ tự hữu ích của các họ hàm phổ biến. Nó không phải định luật nói rằng với mọi hai hàm bất kỳ f và g, luôn có một trong hai quan hệ:

\[
f=O(g)\quad\text{hoặc}\quad g=O(f)
\]

Ta có thể xây dựng các hàm mà tỷ số của chúng lúc rất nhỏ, lúc rất lớn trên những dãy đầu vào xen kẽ. Khi cả hai hiện tượng xảy ra ở các đầu vào lớn tùy ý, hai hàm không thể được xếp theo quan hệ Big-O.

## 2. Nhắc lại quan hệ Big-O và Big-Omega

Trong bài học này, xét các hàm không âm và cuối cùng dương trên các số nguyên dương đủ lớn. Ta dùng các định nghĩa:

\[
f(n)=O(g(n))
\]

nếu tồn tại hằng số \(c>0\) và ngưỡng \(n_0\) sao cho:

\[
f(n)\le c\,g(n)
\]

với mọi \(n\ge n_0\).

Nói cách khác, kể từ một ngưỡng nào đó, f luôn nằm dưới một bội cố định của g.

Tương tự:

\[
f(n)=\Omega(g(n))
\]

nếu tồn tại \(c>0\) và \(n_0\) sao cho:

\[
f(n)\ge c\,g(n)
\]

với mọi \(n\ge n_0\).

Hai hàm cùng bậc khi:

\[
f(n)=\Theta(g(n))
\]

tức là tồn tại các hằng số dương chặn tỷ số giữa hai hàm từ cả phía trên và phía dưới, hoặc tương đương f vừa là O(g), vừa là Ω(g).

Các quan hệ này trả lời những câu hỏi khác nhau:

- \(f=O(g)\): g là một cận trên tiệm cận của f.
- \(f=\Omega(g)\): g là một cận dưới tiệm cận của f.
- \(f=\Theta(g)\): f và g có cùng tốc độ tăng trưởng đến hệ số hằng số.

Để hai hàm không so sánh được theo Big-O, cần đồng thời có:

\[
f\notin O(g)
\quad\text{và}\quad
g\notin O(f)
\]

Chỉ thiếu một trong hai quan hệ là chưa đủ.

## 3. Ví dụ cơ bản: hai hàm đổi vị trí lớn nhỏ theo tính chẵn lẻ

Với n là số nguyên dương, định nghĩa:

\[
f(n)=
\begin{cases}
n, & n\text{ chẵn}\\
n^2, & n\text{ lẻ}
\end{cases}
\]

và:

\[
g(n)=
\begin{cases}
n^2, & n\text{ chẵn}\\
n, & n\text{ lẻ}
\end{cases}
\]

Cả hai hàm đều dương. Ở mỗi đầu vào, một hàm nhận giá trị n và hàm kia nhận giá trị n². Nhưng hàm nào nhận giá trị lớn hơn thay đổi theo tính chẵn lẻ của n.

| n | f(n) | g(n) | Hàm lớn hơn |
|---:|---:|---:|---|
| 2 | 2 | 4 | g |
| 3 | 9 | 3 | f |
| 4 | 4 | 16 | g |
| 5 | 25 | 5 | f |
| 6 | 6 | 36 | g |
| 7 | 49 | 7 | f |
| 8 | 8 | 64 | g |
| 9 | 81 | 9 | f |

Khi n chẵn, g(n) lớn hơn f(n) theo hệ số n. Khi n lẻ, f(n) lớn hơn g(n) theo hệ số n. Những lần vượt trội này không biến mất khi n lớn.

### 3.1. Chứng minh f không phải O(g)

Giả sử ngược lại rằng f(n) = O(g(n)). Khi đó phải tồn tại một hằng số C > 0 và một ngưỡng n₀ sao cho:

\[
f(n)\le Cg(n)
\]

với mọi n >= n₀.

Nhưng với mọi n lẻ:

\[
\frac{f(n)}{g(n)}=\frac{n^2}{n}=n
\]

Có thể chọn n lẻ lớn tùy ý, lớn hơn cả n₀ và C. Khi ấy:

\[
f(n)>Cg(n)
\]

mâu thuẫn với giả định. Vì vậy:

\[
f\notin O(g)
\]

### 3.2. Chứng minh g không phải O(f)

Lập luận tương tự. Giả sử g(n) = O(f(n)). Khi đó tồn tại C > 0 và n₀ sao cho:

\[
g(n)\le Cf(n)
\]

với mọi n >= n₀.

Nhưng với mọi n chẵn:

\[
\frac{g(n)}{f(n)}=\frac{n^2}{n}=n
\]

Chọn n chẵn đủ lớn, ta có g(n) > C f(n), trái với giả định. Do đó:

\[
g\notin O(f)
\]

Kết hợp hai kết quả:

\[
\boxed{f\notin O(g)\quad\text{và}\quad g\notin O(f)}
\]

Hai hàm không so sánh được theo Big-O.

### 3.3. Chúng vẫn có cận trên và cận dưới chung

Ở mọi n dương:

\[
n\le f(n)\le n^2
\]

và:

\[
n\le g(n)\le n^2
\]

Do đó:

\[
f(n)=\Omega(n),\qquad f(n)=O(n^2)
\]

\[
g(n)=\Omega(n),\qquad g(n)=O(n^2)
\]

Cả hai đều nằm giữa n và n², nhưng không hàm nào luôn bị chặn trên bởi một bội hằng số của hàm kia.

Đây là điểm quan trọng: có cận trên và cận dưới chung không đồng nghĩa hai hàm so sánh được với nhau.

## 4. Tỷ số dao động và điều kiện không so sánh được

Nếu g(n) dương, ta có thể xét tỷ số:

\[
r(n)=\frac{f(n)}{g(n)}
\]

Một điều kiện đủ dễ dùng để chứng minh f không phải O(g) là tỷ số r(n) không bị chặn trên trên mọi đuôi của miền đầu vào. Cụ thể, với mọi C > 0 và mọi ngưỡng N, phải tìm được n >= N sao cho:

\[
\frac{f(n)}{g(n)}>C
\]

Điều này có nghĩa tỷ số có thể lớn tùy ý ở các đầu vào lớn tùy ý. Nếu đồng thời tỷ số nghịch đảo cũng có thể lớn tùy ý, thì hai hàm không so sánh được.

Với ví dụ chẵn lẻ:

\[
\frac{f(n)}{g(n)}=
\begin{cases}
1/n, & n\text{ chẵn}\\
n, & n\text{ lẻ}
\end{cases}
\]

Tỷ số tiến gần 0 dọc theo các số chẵn, nhưng tăng không giới hạn dọc theo các số lẻ. Vì vậy, tỷ số không có giới hạn và cũng không bị chặn trên.

Đồng thời:

\[
\frac{g(n)}{f(n)}=
\begin{cases}
n, & n\text{ chẵn}\\
1/n, & n\text{ lẻ}
\end{cases}
\]

Tỷ số ngược lại cũng không bị chặn trên.

### 4.1. Không có giới hạn chưa đủ để kết luận

Cần phân biệt hai phát biểu:

- Tỷ số f(n)/g(n) không có giới hạn.
- Tỷ số f(n)/g(n) không bị chặn trên.

Phát biểu thứ nhất không tự động kéo theo phát biểu thứ hai. Một tỷ số có thể dao động giữa các giá trị hữu hạn, chẳng hạn:

\[
r(n)=
\begin{cases}
1, & n\text{ chẵn}\\
2, & n\text{ lẻ}
\end{cases}
\]

Tỷ số không hội tụ, nhưng vẫn bị chặn trên bởi 2. Vì vậy, nếu f/g = r thì f = O(g).

Ngược lại, một tỷ số không bị chặn trên có thể chứng minh f không phải O(g), dù tỷ số không nhất thiết tiến đến vô hạn theo mọi n.

### 4.2. Dùng dãy con để lập luận

Một dãy con là dãy đầu vào được chọn từ các giá trị n theo một quy luật, chẳng hạn chỉ lấy n chẵn hoặc chỉ lấy n lẻ. Nếu một tính chất bất đẳng thức phải đúng với mọi n đủ lớn, nó cũng phải đúng trên mọi dãy con đủ lớn.

Vì thế, để bác bỏ f = O(g), chỉ cần tìm một dãy con \(n_k\) tiến đến vô hạn sao cho:

\[
\frac{f(n_k)}{g(n_k)}\longrightarrow\infty
\]

Tương tự, để bác bỏ g = O(f), tìm một dãy con khác \(m_k\) sao cho:

\[
\frac{g(m_k)}{f(m_k)}\longrightarrow\infty
\]

Trong ví dụ trên, có thể chọn:

- \(n_k=2k+1\), dãy số lẻ, để f/g = n_k tăng vô hạn.
- \(m_k=2k\), dãy số chẵn, để g/f = m_k tăng vô hạn.

Cách chứng minh bằng dãy con thường ngắn gọn và rõ ràng hơn việc cố tìm giới hạn của tỷ số trên toàn miền.

## 5. Quan hệ Big-O là thứ tự bộ phận

Một quan hệ thứ tự toàn phần yêu cầu mọi cặp phần tử đều so sánh được: với hai phần tử a và b, phải có a <= b hoặc b <= a.

Quan hệ Big-O không đáp ứng yêu cầu này trên tập tất cả các hàm không âm. Ví dụ ở phần 3 cho thấy có cặp f, g mà:

\[
f\notin O(g),\qquad g\notin O(f)
\]

Do đó, Big-O không tạo thành thứ tự toàn phần.

Big-O có các tính chất của một **tiền thứ tự** (preorder) trên các hàm thích hợp:

- **Phản xạ:** \(f=O(f)\).
- **Bắc cầu:** nếu f = O(g) và g = O(h), thì f = O(h).

Tuy nhiên, nó không có tính phản đối xứng trên các hàm cụ thể. Có thể đồng thời:

\[
f=O(g)\quad\text{và}\quad g=O(f)
\]

mà f và g không phải cùng một hàm.

Ví dụ:

\[
f(n)=n,\qquad g(n)=5n
\]

Ta có f = O(g) và g = O(f), dù f(n) khác g(n) với mọi n dương.

### 5.1. Dùng Θ để gộp các hàm cùng bậc

Ta định nghĩa quan hệ tương đương:

\[
f\sim_\Theta g
\quad\Longleftrightarrow\quad
f=\Theta(g)
\]

Quan hệ này chia các hàm thành những lớp tương đương. Mọi hàm trong cùng một lớp có tốc độ tăng trưởng như nhau đến hệ số hằng số.

Ví dụ, các hàm:

\[
n,\quad 7n,\quad 0.01n+20
\]

đều thuộc lớp Θ(n), nếu xét n đủ lớn và các hàm không âm.

Khi xem mỗi lớp Θ như một phần tử, quan hệ Big-O giữa các lớp trở thành một thứ tự bộ phận: hai lớp có thể được so sánh, hoặc không.

### 5.2. Sơ đồ quan hệ

Có thể hình dung một số lớp tăng trưởng quen thuộc như sau:

\[
[\Theta(1)]
\prec
[\Theta(\log n)]
\prec
[\Theta(n)]
\prec
[\Theta(n^2)]
\]

Đây là một chuỗi có thể so sánh hoàn toàn trong nhóm hàm được nêu. Nhưng khi bổ sung các lớp được tạo bởi hàm dao động, sơ đồ có thể phân nhánh:

- Một lớp có thể nằm dưới một lớp khác.
- Hai lớp có thể cùng bậc.
- Hai lớp có thể không so sánh được.

Không nên xem sơ đồ tăng trưởng quen thuộc là một danh sách bao phủ mọi hàm toán học có thể xuất hiện.

## 6. Một số quan hệ giữa các hàm không so sánh được

Khi f và g không so sánh được, điều đó không có nghĩa chúng hoàn toàn không có thông tin chung. Ta vẫn có thể tìm cận trên, cận dưới, tổng, cực đại hoặc cực tiểu của chúng.

Với hai hàm dương f và g, định nghĩa hàm bao trên:

\[
h(n)=\max(f(n),g(n))
\]

Khi đó luôn có:

\[
f(n)\le h(n),\qquad g(n)\le h(n)
\]

nên:

\[
f=O(h),\qquad g=O(h)
\]

Tương tự, đặt:

\[
\ell(n)=\min(f(n),g(n))
\]

thì:

\[
\ell(n)\le f(n),\qquad \ell(n)\le g(n)
\]

Với ví dụ chẵn lẻ:

\[
\max(f(n),g(n))=n^2
\]

và:

\[
\min(f(n),g(n))=n
\]

Đồng thời:

\[
f(n)+g(n)=n+n^2=\Theta(n^2)
\]

Dù f và g không so sánh được, tổng và cực đại của chúng vẫn có bậc rõ ràng.

### 6.1. Cận trên chung không tạo ra thứ tự giữa hai hàm

Nếu f = O(h) và g = O(h), ta chỉ biết cả hai nằm dưới h. Không thể suy ra f = O(g) hoặc g = O(f).

Ví dụ, cả f và g ở phần 3 đều là O(n²), nhưng chúng không so sánh được với nhau.

### 6.2. Cận dưới chung cũng không tạo ra thứ tự

Tương tự, nếu f = Ω(l) và g = Ω(l), cả hai cùng lớn ít nhất bằng một bội của l. Điều đó không nói hàm nào lớn hơn hàm kia.

Trong ví dụ chẵn lẻ, cả hai đều là Ω(n), nhưng vẫn không so sánh được.

### 6.3. Tổng của hai hàm không âm

Với f, g không âm:

\[
\max(f(n),g(n))
\le f(n)+g(n)
\le 2\max(f(n),g(n))
\]

Do đó:

\[
f+g=\Theta(\max(f,g))
\]

Đẳng thức bậc này hữu ích khi tổng hợp nhiều nguồn chi phí không âm. Nó cho biết tổng có cùng bậc với thành phần lớn nhất tại từng đầu vào, dù thành phần lớn nhất có thể thay đổi theo n.

## 7. Ví dụ xây dựng từ hai dãy con

Ta có thể xây dựng một cặp hàm không so sánh được bằng cách chia miền đầu vào thành hai dãy con xen kẽ, rồi cho mỗi hàm vượt trội trên một dãy.

Cách xây dựng tổng quát:

1. Chọn một dãy con A tiến đến vô hạn.
2. Trên A, đặt f lớn hơn g bởi một hệ số tăng không giới hạn.
3. Chọn một dãy con B khác cũng tiến đến vô hạn.
4. Trên B, đặt g lớn hơn f bởi một hệ số tăng không giới hạn.
5. Kiểm tra hai hàm vẫn được xác định trên toàn miền và không âm.

Ví dụ chẵn lẻ là trường hợp đơn giản nhất:

- Dãy A là các số lẻ.
- Dãy B là các số chẵn.
- Trên A, f/g = n.
- Trên B, g/f = n.

Vì cả hai dãy con đều không bị chặn, mọi ngưỡng n₀ đều có các đầu vào tiếp tục làm bất đẳng thức Big-O tương ứng thất bại.

### 7.1. Có thể dùng các dãy con khác chẵn lẻ

Không nhất thiết phải dùng tính chẵn lẻ. Có thể dùng:

- Các số chia hết cho 3 và các số còn lại.
- Các khoảng đầu vào xen kẽ.
- Các dãy chỉ số được tạo từ một quy luật tăng nhanh.
- Những điểm mà hai hàm dao động theo các chu kỳ khác nhau.

Điều quan trọng không phải là quy luật chia miền cụ thể, mà là mỗi phía đều có một dãy đầu vào lớn tùy ý trên đó tỷ số vượt mọi hằng số cố định.

### 7.2. Một ví dụ dạng khoảng

Có thể chia trục số thành các khoảng có độ dài tăng dần. Trên khoảng thứ nhất, f lớn hơn g rất nhiều; trên khoảng kế tiếp, g lớn hơn f rất nhiều; sau đó lặp lại với hệ số lớn hơn.

Cách này cho thấy hiện tượng không so sánh được không phụ thuộc vào tính chẵn lẻ. Nó xuất hiện khi hai hàm có các đợt tăng trưởng luân phiên, khiến không hàm nào duy trì được vai trò cận trên hằng số của hàm kia.

Khi viết một ví dụ theo khoảng, phải định nghĩa đầy đủ các cận khoảng, giá trị hàm và kiểm tra các dãy đầu vào tạo ra tỷ số không bị chặn ở cả hai hướng. Không nên chỉ nói chung rằng “hai hàm dao động” mà thiếu lập luận.

## 8. Hàm không đơn điệu và giới hạn của ví dụ dao động

Ví dụ chẵn lẻ có các giá trị tăng giảm khi n tăng. Vì vậy, f và g không phải hàm đơn điệu.

Trong phân tích thuật toán, chi phí trường hợp xấu nhất theo kích thước tối đa n thường được định nghĩa bằng cách lấy cực đại trên mọi đầu vào có kích thước không vượt quá n. Hàm chi phí kiểu này thường không giảm theo n, vì tập đầu vào được xét mở rộng khi n tăng.

Điều đó không làm mất giá trị của ví dụ chẵn lẻ: ví dụ chứng minh rằng trên tập tất cả các hàm không âm, Big-O không phải thứ tự toàn phần. Nhưng khi mô hình hóa một thuật toán cụ thể, ta cần chú ý thêm cấu trúc của hàm chi phí và cách định nghĩa kích thước đầu vào.

### 8.1. Một cặp dãy không giảm nhưng vẫn không so sánh được

Có thể xây dựng hai dãy không giảm sao cho tỷ số của chúng luân phiên lớn tùy ý theo mỗi giai đoạn.

Bắt đầu với:

\[
f_0=g_0=2
\]

Với k lẻ, đặt:

\[
f_k=g_{k-1}^2,\qquad g_k=g_{k-1}
\]

Với k chẵn, đặt:

\[
f_k=f_{k-1},\qquad g_k=f_{k-1}^2
\]

Cả hai dãy đều không giảm. Ở bước lẻ, f được nâng lên bình phương của g trước đó, khiến f/g lớn. Ở bước chẵn, g được nâng lên bình phương của f, khiến f/g nhỏ.

Các tỷ số luân phiên có độ lớn không bị chặn theo cả hai hướng. Nếu xem k là kích thước đầu vào và dùng các giá trị này làm hai hàm trên số nguyên dương, ta có một ví dụ không giảm nhưng vẫn không so sánh được.

Ví dụ này có tốc độ tăng rất nhanh và chủ yếu mang ý nghĩa lý thuyết. Nó cho thấy tính đơn điệu một mình không bảo đảm hai hàm so sánh được.

### 8.2. Cách diễn giải cho chi phí thuật toán

Nếu một hàm chi phí là không giảm, ta có thể loại bỏ một số kiểu dao động đơn giản như ví dụ chẵn lẻ, nhưng vẫn không thể kết luận mọi cặp hàm không giảm đều có thứ tự Big-O.

Khi phân tích chi phí thực tế, nên dùng cấu trúc thuật toán để tìm cận thay vì dựa vào trực giác rằng một hàm “trông có vẻ tăng nhanh hơn”. Nếu hai biểu thức phức tạp, hãy:

- Xác định miền tham số.
- So sánh tỷ số nếu mẫu dương.
- Tìm dãy con làm tỷ số lớn tùy ý.
- Hoặc tìm hằng số và ngưỡng để chứng minh một quan hệ Big-O.

## 9. Phân biệt ba tình huống thường bị nhầm

Khi so sánh f và g, có ba trường hợp chính.

| Trường hợp | Quan hệ | Ý nghĩa |
|---|---|---|
| Cùng bậc | f = Θ(g) | Mỗi hàm chặn trên và dưới hàm kia đến hệ số hằng số |
| Có thứ tự một chiều | f = O(g), nhưng g không phải O(f) | g tăng nhanh hơn theo nghĩa Big-O |
| Không so sánh được | f không phải O(g), đồng thời g không phải O(f) | Mỗi hàm vượt hàm kia tùy các đầu vào lớn |

Ví dụ:

**Cùng bậc**

\[
f(n)=3n+1,\qquad g(n)=100n
\]

Ta có f = Θ(g).

**Có thứ tự một chiều**

\[
f(n)=n\log n,\qquad g(n)=n^2
\]

Ta có f = O(g), nhưng g không phải O(f).

**Không so sánh được**

\[
f(n)=
\begin{cases}
n,& n\text{ chẵn}\\
n^2,& n\text{ lẻ}
\end{cases}
\quad
g(n)=
\begin{cases}
n^2,& n\text{ chẵn}\\
n,& n\text{ lẻ}
\end{cases}
\]

Ta có f không phải O(g) và g không phải O(f).

Không được gọi mọi cặp hàm “không cùng Θ” là không so sánh được. Nếu f = O(g) nhưng g không phải O(f), chúng vẫn có thứ tự Big-O một chiều.

## 10. Cách chứng minh hai hàm không so sánh được

Một chứng minh rõ ràng cần có hai phần độc lập.

### Bước 1: Chứng minh f không phải O(g)

Theo định nghĩa phủ định, với mọi hằng số C > 0 và mọi ngưỡng n₀, cần chỉ ra có n >= n₀ sao cho:

\[
f(n)>Cg(n)
\]

Một cách thường dùng là chọn một dãy con n_k tiến đến vô hạn và chứng minh:

\[
\frac{f(n_k)}{g(n_k)}\to\infty
\]

### Bước 2: Chứng minh g không phải O(f)

Tương tự, tìm một dãy con m_k tiến đến vô hạn sao cho:

\[
\frac{g(m_k)}{f(m_k)}\to\infty
\]

### Bước 3: Kết luận

Khi cả hai phần đều được chứng minh:

\[
\boxed{f\notin O(g)\ \land\ g\notin O(f)}
\]

ta kết luận hai hàm không so sánh được theo Big-O.

### 10.1. Áp dụng đầy đủ cho ví dụ chẵn lẻ

Với mọi số lẻ n:

\[
f(n)=n^2,\qquad g(n)=n
\]

Cho một C và n₀ bất kỳ, chọn số lẻ n > max(C, n₀). Khi ấy:

\[
f(n)=n^2>Cn=Cg(n)
\]

Vì vậy không tồn tại c, n₀ thỏa định nghĩa f = O(g).

Với mọi số chẵn n:

\[
g(n)=n^2,\qquad f(n)=n
\]

Chọn số chẵn n > max(C, n₀), ta có:

\[
g(n)=n^2>Cn=Cf(n)
\]

Vì vậy không tồn tại c, n₀ thỏa định nghĩa g = O(f).

Hai chứng minh đều xét mọi hằng số và ngưỡng có thể chọn, nên hoàn tất kết luận.

## 11. Khi nào hiện tượng này xuất hiện trong phân tích thuật toán?

Các hàm không so sánh được thường không phải dạng kết quả đầu tiên của một thuật toán đơn giản như duyệt mảng hoặc sắp xếp. Tuy nhiên, ý tưởng này có ý nghĩa trong các tình huống mà chi phí phụ thuộc vào nhiều yếu tố hoặc có hành vi dao động.

### 11.1. Chi phí phụ thuộc cấu trúc đầu vào

Một thuật toán có thể thực hiện ít thao tác trên một nhóm kích thước đầu vào và nhiều thao tác trên nhóm khác. Nếu hai tham số cấu trúc thay đổi theo những quy luật khác nhau, các biểu thức chi phí có thể không có quan hệ Big-O một chiều nếu không nêu ràng buộc giữa tham số.

Ví dụ, chi phí có dạng:

\[
T(n,m)=n^2+m
\]

và:

\[
S(n,m)=n+m^2
\]

Nếu không có quan hệ giữa n và m, không thể chỉ dựa vào số mũ của n để xếp hai biểu thức. Trên miền m = 1, T có thể lớn hơn S theo bậc n; trên miền n = 1, S có thể lớn hơn T theo bậc m.

Với hàm nhiều biến, phải nói rõ miền các cặp (n,m) đang xét. Khái niệm không so sánh được khi đó áp dụng trên miền tham số đã xác định.

### 11.2. Trường hợp tốt nhất, trung bình và xấu nhất

Một thuật toán có thể có hàm chi phí khác nhau theo loại đầu vào. Ví dụ, một thủ tục có thể rất nhanh trên dữ liệu đã có thứ tự và chậm hơn nhiều trên dữ liệu đảo ngược.

Khi so sánh hai thuật toán, cần đặt cùng một tiêu chí:

- Trường hợp tốt nhất với trường hợp tốt nhất.
- Trường hợp xấu nhất với trường hợp xấu nhất.
- Kỳ vọng trên cùng một phân bố đầu vào.

Nếu so sánh các đại lượng được định nghĩa khác nhau, kết luận về thứ tự tăng trưởng có thể không có ý nghĩa.

### 11.3. Hàm chi phí theo nhiều nguồn tài nguyên

Một thuật toán có thể dùng ít thời gian nhưng nhiều bộ nhớ, trong khi thuật toán khác dùng ít bộ nhớ nhưng nhiều thời gian. Khi ấy, không nên cố ép hai phương án vào một thứ tự duy nhất nếu mục tiêu đánh giá có nhiều tiêu chí.

Ta có thể biểu diễn mỗi phương án bằng một cặp:

\[
(T(n),S(n))
\]

trong đó T là thời gian và S là bộ nhớ. Một phương án tốt hơn theo thời gian chưa chắc tốt hơn theo bộ nhớ. Đây là so sánh đa tiêu chí, có liên hệ với thứ tự bộ phận nhưng khác với quan hệ Big-O giữa hai hàm đơn biến.

## 12. Nhiều tham số và miền so sánh

Với hàm nhiều biến, ký hiệu O cần được hiểu trên một miền cụ thể. Chẳng hạn, xét:

\[
f(n,m)=n^2+m,\qquad
g(n,m)=n+m^2
\]

Nếu miền xét chỉ có m = n, thì:

\[
f(n,n)=n^2+n=\Theta(n^2)
\]

\[
g(n,n)=n+n^2=\Theta(n^2)
\]

Hai hàm cùng bậc trên miền đó.

Nếu m được phép thay đổi độc lập, ta có thể chọn các đường đi khác nhau trong mặt phẳng tham số:

- Trên m = 1, f có bậc n² còn g có bậc n.
- Trên n = 1, f có bậc m còn g có bậc m².

Do đó, không thể nói một hàm luôn chặn trên hàm kia trên toàn miền n,m không bị chặn độc lập.

### 12.1. Ràng buộc miền có thể thay đổi kết luận

Nếu đề bài cho m <= n, ta có:

\[
f(n,m)=n^2+m=\Theta(n^2)
\]

vì m <= n <= n² với n >= 1.

Còn:

\[
g(n,m)=n+m^2
\]

có thể đạt tới Θ(n²) khi m = n, nhưng nếu m nhỏ, g có thể chỉ là Θ(n). Trên toàn miền 1 <= m <= n, g = O(n²), còn f = Θ(n²); vì vậy f = Ω(g) nhưng g không nhất thiết là Ω(f) trên mọi đường đi nếu m bị giới hạn nhỏ.

Cách viết cận nhiều biến cần nêu rõ miền. Một biểu thức có thể có quan hệ khác nhau trên hai miền tham số khác nhau.

### 12.2. Dùng kích thước tổng hợp

Đôi khi có thể đặt N = n + m để quy về một biến tổng hợp. Tuy nhiên, cần chứng minh biểu thức được chặn theo N trên toàn miền.

Với n,m không âm:

\[
n\le N,\qquad m\le N
\]

nên:

\[
n^2+m\le N^2+N=O(N^2)
\]

và:

\[
n+m^2\le N+N^2=O(N^2)
\]

Cả hai đều O(N²). Nhưng điều này chỉ cho cận trên chung theo N; không tự động chứng minh chúng cùng Θ hoặc so sánh được theo nghĩa chặt hơn.

## 13. Vai trò của cận trên chung và lựa chọn thuật toán

Khi hai hàm không so sánh được, ta vẫn có thể tìm một hàm h chặn trên cả hai. Với các hàm không âm, lựa chọn tự nhiên là:

\[
h(n)=\max(f(n),g(n))
\]

Nếu mục tiêu là bảo đảm giới hạn tài nguyên trong mọi trường hợp, h có thể dùng làm cận trên chung.

Tuy nhiên, dùng h thay thế cả f và g có thể làm mất thông tin về trường hợp nào khiến mỗi hàm lớn. Nếu quyết định triển khai phụ thuộc vào phân bố đầu vào hoặc điều kiện vận hành, cần giữ thông tin chi tiết hơn.

Một số hướng đánh giá:

- So sánh giá trị tại kích thước đầu vào thực tế.
- Xét các dãy con hoặc lớp đầu vào đặc trưng.
- Tính kỳ vọng nếu có phân bố xác suất hợp lý.
- Xem cận xấu nhất nếu cần bảo đảm giới hạn.
- Xét đồng thời thời gian, bộ nhớ và chi phí I/O.

Không so sánh được theo Big-O không có nghĩa hai thuật toán không thể được so sánh trong thực tế. Nó chỉ nói rằng không có quan hệ cận trên tiệm cận một chiều giữa hai hàm trên miền đã xét.

## 14. Những lỗi thường gặp

1. **Giả định mọi cặp hàm đều so sánh được.** Big-O tạo thành thứ tự bộ phận, không phải thứ tự toàn phần.
2. **Chỉ chứng minh f không phải O(g).** Cần chứng minh thêm g không phải O(f) để kết luận không so sánh được.
3. **Nhầm không có giới hạn với không bị chặn.** Tỷ số có thể dao động nhưng vẫn bị chặn.
4. **Dùng một vài giá trị nhỏ làm bằng chứng.** Cần lập luận trên các đầu vào lớn tùy ý.
5. **Không nêu dãy con.** Dãy con giúp chỉ rõ nơi tỷ số vượt mọi hằng số.
6. **Nhầm không cùng Θ với không so sánh được.** Hai hàm có thể có thứ tự Big-O một chiều mà không cùng Θ.
7. **Bỏ qua miền tham số trong bài toán nhiều biến.** Quan hệ giữa hai hàm có thể thay đổi theo ràng buộc của miền.
8. **Dùng hàm dao động mà không kiểm tra định nghĩa.** Phải chứng minh cả hai hàm được xác định, không âm và có tỷ số lớn tùy ý theo hai hướng.
9. **Suy ra quan hệ giữa hai hàm từ một cận trên chung.** Cùng là O(h) không làm chúng so sánh được với nhau.
10. **Đồng nhất thứ tự tiệm cận với hiệu năng thực tế.** Hệ số, phân bố đầu vào và mô hình chi phí vẫn ảnh hưởng đến quyết định triển khai.

## 15. Bài tập tự kiểm tra

### Bài 1: Phân loại quan hệ

Cho:

\[
f(n)=n,\qquad g(n)=n^2
\]

Hai hàm có không so sánh được theo Big-O không?

**Đáp án:** Không. Ta có f = O(g), vì n <= n² với n >= 1. Nhưng g không phải O(f), vì g/f = n không bị chặn. Đây là quan hệ Big-O một chiều.

### Bài 2: Hai hàm cùng bậc

Cho:

\[
f(n)=7n+2,\qquad g(n)=100n
\]

Phân loại quan hệ.

**Đáp án:** Với n đủ lớn, cả hai đều bị chặn trên và dưới bởi các bội dương của n. Do đó:

\[
f(n)=\Theta(n),\qquad g(n)=\Theta(n)
\]

Hai hàm cùng bậc, nên so sánh được theo cả hai hướng Big-O.

### Bài 3: Chứng minh không so sánh được

Cho:

\[
f(n)=
\begin{cases}
n,& n\text{ chẵn}\\
n^3,& n\text{ lẻ}
\end{cases}
\]

\[
g(n)=
\begin{cases}
n^3,& n\text{ chẵn}\\
n,& n\text{ lẻ}
\end{cases}
\]

Chứng minh f và g không so sánh được.

**Đáp án:**

Với n lẻ, f/g = n², không bị chặn, nên f không phải O(g). Với n chẵn, g/f = n², không bị chặn, nên g không phải O(f). Vì vậy hai hàm không so sánh được.

### Bài 4: Tỷ số không hội tụ

Cho:

\[
r(n)=
\begin{cases}
1,& n\text{ chẵn}\\
2,& n\text{ lẻ}
\end{cases}
\]

Nếu f/g = r và g dương, có thể kết luận f không phải O(g) không?

**Đáp án:** Không. Dù r không có giới hạn, nó bị chặn trên bởi 2. Vì vậy f <= 2g và f = O(g). Không hội tụ không đồng nghĩa với không bị chặn.

### Bài 5: Cận trên chung

Với hai hàm ở Bài 3, hãy tìm một cận trên chung đơn giản.

**Đáp án:**

Ở mọi n dương, f(n) <= n³ và g(n) <= n³. Vì vậy n³ là cận trên chung:

\[
f(n)=O(n^3),\qquad g(n)=O(n^3)
\]

Cận chung không làm thay đổi kết luận rằng f và g không so sánh được với nhau.

### Bài 6: Quan hệ nhiều tham số

Cho:

\[
f(n,m)=n^2+m,\qquad g(n,m)=n+m^2
\]

Trên miền m = n, hai hàm có bậc nào?

**Đáp án:**

Thay m = n:

\[
f(n,n)=n^2+n,\qquad
g(n,n)=n+n^2
\]

Cả hai đều thuộc Θ(n²). Trên miền này, chúng cùng bậc. Kết luận không tự động áp dụng khi n và m thay đổi độc lập.

### Bài 7: Kiểm tra một lập luận sai

Một người nói: “f và g đều là O(n²), vì thế f = O(g) hoặc g = O(f).” Lập luận này có đúng không?

**Đáp án:** Sai. Cùng có một cận trên không kéo theo quan hệ Big-O giữa hai hàm. Cặp hàm chẵn lẻ ở phần 3 đều là O(n²) nhưng không so sánh được với nhau.

## 16. Quy trình phân tích khi chưa xác định được thứ tự tăng trưởng

Khi cần so sánh hai hàm f và g, hãy làm theo trình tự:

1. Xác định miền đầu vào và bảo đảm các hàm được xét trên cùng miền.
2. Kiểm tra hàm có không âm và mẫu số có dương nếu dùng tỷ số hay không.
3. Thử chứng minh f = O(g) bằng một hằng số và ngưỡng cụ thể.
4. Nếu không tìm được cận, tìm dãy con làm f/g tăng không giới hạn để bác bỏ f = O(g).
5. Thực hiện phép kiểm tra tương tự cho g = O(f).
6. Phân loại kết quả: cùng Θ, có thứ tự một chiều hoặc không so sánh được.
7. Nếu cần một cận bao quát, dùng hàm cực đại hoặc một cận trên chung đã chứng minh.
8. Với nhiều tham số, nêu rõ miền và các ràng buộc trước khi kết luận.

Big-O rất hữu ích để sắp xếp các tốc độ tăng trưởng quen thuộc, nhưng quan hệ này chỉ tạo thành thứ tự bộ phận trên các lớp hàm. Khi hai hàm không so sánh được, cần chứng minh sự thất bại của cả hai hướng cận trên, thường bằng hai dãy con khác nhau. Cách tiếp cận đó giúp phân tích chính xác hơn những biểu thức dao động, chi phí nhiều tham số và các tình huống không phù hợp với một danh sách tăng trưởng tuyến tính duy nhất.

