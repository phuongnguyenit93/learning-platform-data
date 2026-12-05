# Biến, hằng, tham số và miền giá trị

Trong khoa học máy tính, ta thường mô tả một đối tượng tổng quát trước khi biết giá trị cụ thể của nó: một số nguyên bất kỳ, độ dài của một dãy, số đỉnh của đồ thị hoặc kích thước đầu vào của thuật toán. Ngôn ngữ toán học dùng **biến**, **hằng**, **tham số** và **miền giá trị** để diễn đạt những tình huống đó một cách chính xác.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, nơi xây dựng nền tảng toán học cho logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Nắm vững cách dùng các ký hiệu này giúp ta phát biểu mệnh đề đúng phạm vi, định nghĩa hàm rõ ràng, lập luận về tính đúng đắn và mô hình hóa kích thước đầu vào khi phân tích thuật toán.

## 1. Biến: ký hiệu đại diện cho một giá trị

**Biến** là một ký hiệu đại diện cho một giá trị có thể được chọn từ một tập hợp đã xác định. Các chữ \(x,y,z,n,i\) thường được dùng làm tên biến, nhưng tên chữ không quyết định bản chất của nó. Điều quan trọng là biến đại diện cho giá trị nào và được phép nhận những giá trị nào.

Ví dụ, phát biểu “\(n\) là một số nguyên không âm” có thể viết:

\[
n \in \mathbb{N}_0 = \{0,1,2,3,\ldots\}.
\]

Khi đó, \(n\) là biến và \(\mathbb{N}_0\) là miền giá trị được quy định cho biến ấy. Nếu chưa nêu miền, người đọc có thể không biết \(n\) được phép là số tự nhiên, số nguyên, số thực hay một phần tử của tập hợp khác.

Biến có thể biểu diễn:

- **Giá trị chưa biết** trong một bài toán, chẳng hạn tìm \(x\) sao cho \(x+5=12\).
- **Giá trị bất kỳ** trong một phát biểu tổng quát, chẳng hạn với mọi số nguyên \(n\), \(n(n+1)\) là số chẵn.
- **Giá trị thay đổi theo đầu vào** của một hàm hoặc thuật toán, chẳng hạn \(n\) là số phần tử của mảng.

Không nên đồng nhất biến với một ô nhớ trong chương trình. Trong toán học, biến là ký hiệu có ý nghĩa theo định nghĩa và phạm vi xét. Trong chương trình, một biến thường gắn với trạng thái có thể được cập nhật khi chạy. Hai cách dùng có liên hệ, nhưng ngữ cảnh toán học quyết định ý nghĩa của ký hiệu trong một biểu thức hay chứng minh.

### Ví dụ: biến trong mệnh đề

Xét vị từ:

\[
P(n): n \bmod 2 = 0, \qquad n \in \mathbb{Z}.
\]

Ở đây, \(P(n)\) diễn đạt tính chất “\(n\) là số chẵn”. Với \(n=8\), mệnh đề \(P(8)\) đúng; với \(n=5\), mệnh đề \(P(5)\) sai. Khi chưa gán một giá trị cụ thể hoặc chưa lượng hóa \(n\), \(P(n)\) mới là một vị từ chứa biến, chưa phải một mệnh đề có giá trị đúng/sai xác định.

## 2. Hằng: giá trị cố định trong phạm vi đang xét

**Hằng** là ký hiệu đại diện cho một giá trị được giữ cố định trong phạm vi thảo luận. Ví dụ:

- \(0\), \(1\), \(2\) là các giá trị số cố định.
- \(\pi\) là hằng số toán học biểu diễn tỉ số giữa chu vi và đường kính của một đường tròn Euclid.
- Trong một mô hình cụ thể, \(|V|=5\) có thể được dùng để chỉ một giá trị cố định.

Ví dụ công thức diện tích hình tròn:

\[
A(r)=\pi r^2, \qquad r \geq 0.
\]

Trong công thức này, \(r\) là biến đầu vào, \(A(r)\) là diện tích tương ứng và \(\pi\) là hằng số. Khi \(r\) thay đổi, diện tích thay đổi theo, còn giá trị của \(\pi\) không thay đổi.

Tính cố định của một hằng luôn được hiểu theo phạm vi. Một ký hiệu có thể được cố định trong một bài toán nhưng được chọn khác đi khi chuyển sang mô hình khác. Chẳng hạn, số lượng đỉnh \(|V|\) của một đồ thị cụ thể là cố định khi ta phân tích đồ thị đó; khi xét một họ đồ thị có kích thước khác nhau, số lượng đỉnh có thể trở thành biến hoặc tham số.

## 3. Tham số: giá trị cố định khi phân tích một trường hợp

**Tham số** là một giá trị được giữ cố định trong một lần phân tích, nhưng có thể nhận các giá trị khác nhau khi ta chuyển sang trường hợp hoặc mô hình khác. Tham số cho phép mô tả cả một họ bài toán bằng một biểu thức chung.

Xét họ hàm:

\[
f_a(x)=ax+1.
\]

Nếu đang nghiên cứu sự thay đổi của đầu ra theo \(x\), ta xem \(x\) là biến và \(a\) là tham số. Khi cố định \(a=2\), ta có hàm \(f_2(x)=2x+1\). Khi chọn \(a=5\), ta có hàm \(f_5(x)=5x+1\). Mỗi giá trị của \(a\) xác định một hàm trong cùng một họ hàm.

Một ví dụ khác xuất hiện khi mô tả thuật toán. Giả sử một thuật toán xử lý đồ thị có \(n\) đỉnh và \(m\) cạnh. Khi phân tích một đồ thị cụ thể, \(n\) và \(m\) là các giá trị đầu vào đã được cố định. Khi phân tích độ phức tạp trên nhiều đồ thị, chúng được xem là các biến kích thước đầu vào. Cách gọi phụ thuộc vào câu hỏi đang được đặt ra.

### Phân biệt biến và tham số

Biến và tham số không phải hai loại ký hiệu có hình thức khác nhau. Cùng một ký hiệu có thể được gọi là biến hoặc tham số tùy vai trò trong lập luận.

| Tiêu chí | Biến | Tham số |
|---|---|---|
| Vai trò thường gặp | Đại diện cho giá trị đang được xét hoặc thay đổi trong biểu thức | Chọn một trường hợp trong một họ biểu thức hay mô hình |
| Trong \(f_a(x)=ax+1\) | \(x\) thay đổi khi khảo sát đầu vào | \(a\) được cố định khi khảo sát một hàm cụ thể |
| Có thể thay đổi ở ngữ cảnh khác? | Có | Có |

Điểm phân biệt cốt lõi là **vai trò trong câu hỏi hiện tại**. Nếu ta khảo sát sự phụ thuộc của \(f_a(x)\) theo \(a\) và giữ \(x\) cố định, lúc này \(a\) là biến đang được khảo sát, còn \(x\) đóng vai trò tham số. Vì vậy, không nên phân loại một ký hiệu chỉ dựa vào chữ cái được dùng.

## 4. Miền giá trị: biến được phép nhận những giá trị nào?

**Miền giá trị của biến** là tập hợp tất cả giá trị mà biến được phép nhận trong một phát biểu hoặc mô hình. Miền thường được biểu diễn bằng một tập hợp và viết sau ký hiệu thuộc \(\in\).

Ví dụ:

\[
x \in \mathbb{R}, \qquad n \in \mathbb{N}_0, \qquad v \in V.
\]

Ba dòng trên lần lượt cho biết \(x\) là số thực, \(n\) là số nguyên không âm, còn \(v\) là một phần tử của tập \(V\). Trong toán rời rạc, miền giá trị không nhất thiết là một tập số. Nó có thể là tập đỉnh của đồ thị, tập chuỗi nhị phân có độ dài cố định, tập trạng thái hoặc tập các tập con.

Miền giá trị có thể là:

- **Hữu hạn**, ví dụ \(B=\{0,1\}\) là miền của một biến Boolean.
- **Vô hạn**, ví dụ \(\mathbb{Z}\) là tập số nguyên.
- **Một tập con được giới hạn bởi điều kiện**, ví dụ \(D=\{n\in\mathbb{N}_0\mid n\leq 10\}\).

Việc công bố miền giúp loại bỏ những cách hiểu không mong muốn. Chẳng hạn, phương trình \(x^2=9\) có nghiệm \(x=-3\) và \(x=3\) nếu miền là \(\mathbb{Z}\) hoặc \(\mathbb{R}\). Nếu miền là \(\mathbb{N}_0\), nghiệm duy nhất là \(x=3\). Phương trình không đổi, nhưng tập nghiệm phụ thuộc vào miền xét.

## 5. Miền xác định, tập đích và tập giá trị của hàm

Khi làm việc với hàm, cần phân biệt ba khái niệm thường dễ bị gọi lẫn:

1. **Miền xác định** (domain) là tập đầu vào mà hàm được định nghĩa.
2. **Tập đích** (codomain) là tập được công bố làm nơi chứa các đầu ra.
3. **Tập ảnh** (image hoặc range) là tập các đầu ra thực sự đạt được từ những đầu vào trong miền xác định.

Nếu viết:

\[
f:D\rightarrow C, \qquad f(x)=x^2,
\]

thì \(D\) là miền xác định và \(C\) là tập đích. Tập ảnh là:

\[
f(D)=\{f(x)\mid x\in D\}\subseteq C.
\]

Ví dụ, với \(f:\mathbb{Z}\rightarrow\mathbb{N}_0\), \(f(x)=x^2\), miền xác định là \(\mathbb{Z}\), tập đích là \(\mathbb{N}_0\), còn tập ảnh là các số chính phương không âm:

\[
f(\mathbb{Z})=\{0,1,4,9,16,\ldots\}.
\]

Trong một số tài liệu, cụm “miền giá trị” được dùng để chỉ tập đầu ra hoặc tập ảnh của hàm. Để tránh nhập nhằng, bài học này dùng “miền giá trị của biến” cho tập giá trị hợp lệ của biến, “miền xác định” cho đầu vào của hàm, “tập đích” cho codomain và “tập ảnh” cho các đầu ra thực sự đạt được.

## 6. Miền của biểu thức có thể bị giới hạn bởi phép toán

Không phải biểu thức nào cũng có nghĩa với mọi số thực. Miền xác định phải tuân theo các điều kiện của phép toán xuất hiện trong biểu thức.

| Biểu thức trên \(\mathbb{R}\) | Điều kiện hợp lệ | Miền xác định |
|---|---|---|
| \(\frac{1}{x-2}\) | Mẫu số khác \(0\) | \(\mathbb{R}\setminus\{2\}\) |
| \(\sqrt{x}\) | Biểu thức dưới căn không âm | \([0,+\infty)\) |
| \(\log x\) | Đối số dương | \((0,+\infty)\) |
| \(\frac{\sqrt{x-1}}{x-3}\) | \(x-1\geq 0\) và \(x-3\neq 0\) | \([1,+\infty)\setminus\{3\}\) |

Khi kết hợp nhiều điều kiện, miền hợp lệ là giao của các tập thỏa từng điều kiện. Với biểu thức cuối bảng, điều kiện dưới căn cho \(x\geq 1\), còn mẫu số loại \(x=3\). Vì vậy miền là \([1,+\infty)\setminus\{3\}\).

Miền của biểu thức cũng phụ thuộc vào hệ số và cấu trúc của biểu thức. Chẳng hạn, với tham số \(a\in\mathbb{R}\):

\[
g_a(x)=\frac{1}{x-a},
\]

miền xác định theo \(x\), khi cố định \(a\), là \(\mathbb{R}\setminus\{a\}\). Thay đổi tham số \(a\) làm thay đổi điểm bị loại khỏi miền.

## 7. Biến tự do, biến bị ràng buộc và lượng từ

Trong logic và chứng minh, cần biết biến nào đang được lượng hóa. Một biến được gọi là **bị ràng buộc** khi phạm vi của nó được xác định bởi lượng từ hoặc cấu trúc ràng buộc; biến chưa được ràng buộc trong biểu thức đang xét được gọi là **tự do**.

Ví dụ:

\[
\forall n\in\mathbb{Z},\quad n^2\geq 0.
\]

Lượng từ \(\forall n\in\mathbb{Z}\) nói rằng \(n\) chạy qua mọi số nguyên. Biến \(n\) bị ràng buộc bởi lượng từ này. Câu trên là một mệnh đề có giá trị đúng/sai xác định.

Ngược lại, biểu thức:

\[
P(n): n^2\geq 0
\]

vẫn chứa biến tự do \(n\). Nó mô tả một vị từ; để có mệnh đề cụ thể, ta có thể gán giá trị cho \(n\) hoặc lượng hóa biến đó.

Ví dụ có nhiều biến:

\[
\forall x\in\mathbb{Z},\ \exists y\in\mathbb{Z}: y>x.
\]

Cả \(x\) và \(y\) đều được lượng hóa. Thứ tự lượng từ cũng có ý nghĩa: với mỗi \(x\), ta có thể chọn một \(y\) lớn hơn \(x\). Khi phát biểu một định lý, cần kiểm tra tất cả biến đã được lượng hóa hoặc đã được xác định miền và giá trị theo đúng ý định.

## 8. Cách xác định biến, hằng, tham số và miền trong một bài toán

Khi đọc hoặc viết một biểu thức toán học, có thể thực hiện theo trình tự sau:

1. **Xác định đối tượng cần khảo sát.** Đó là một số, một phần tử tập hợp, đầu vào hàm, kích thước dữ liệu hay cấu trúc khác?
2. **Liệt kê các ký hiệu.** Ghi rõ ký hiệu nào đại diện cho giá trị thay đổi, ký hiệu nào được giữ cố định và ký hiệu nào chọn một trường hợp trong một họ mô hình.
3. **Công bố miền.** Nêu tập hợp mà mỗi biến được phép nhận giá trị. Nếu miền phụ thuộc tham số, hãy ghi rõ điều kiện đó.
4. **Kiểm tra điều kiện của biểu thức.** Xem phép chia, căn, logarit hoặc các phép toán khác có loại bỏ giá trị nào khỏi miền hay không.
5. **Kiểm tra lượng từ và phạm vi.** Bảo đảm mọi biến trong mệnh đề đã được gán, lượng hóa hoặc quy định rõ phạm vi.
6. **Phân biệt đầu vào và đầu ra của hàm.** Ghi miền xác định, tập đích và tập ảnh khi cần phân tích tính chất của hàm.

### Ví dụ tổng hợp: mô tả số chẵn và hàm bình phương

Ta muốn phát biểu rằng bình phương của mọi số nguyên đều không âm, rồi mô tả hàm bình phương trên số nguyên:

\[
\forall n\in\mathbb{Z},\quad n^2\geq 0.
\]

Trong phát biểu này, \(n\) là biến, \(\mathbb{Z}\) là miền giá trị, số \(0\) là hằng số và lượng từ \(\forall\) ràng buộc \(n\). Tiếp theo, định nghĩa:

\[
q:\mathbb{Z}\rightarrow\mathbb{N}_0,\qquad q(n)=n^2.
\]

Miền xác định là \(\mathbb{Z}\), tập đích là \(\mathbb{N}_0\), và tập ảnh là tập các số chính phương không âm. Cùng một ký hiệu \(n\) có thể được dùng trong cả hai biểu thức, nhưng mỗi biểu thức có phạm vi riêng; việc dùng lại tên biến không làm thay đổi định nghĩa của hàm.

## 9. Những nhầm lẫn thường gặp

- **Không ghi miền của biến:** viết “\(n\) là số chẵn” mà không xác định \(n\) thuộc tập nào có thể khiến phạm vi phát biểu không rõ. Hãy ghi, chẳng hạn, \(n\in\mathbb{Z}\).
- **Coi tham số luôn là hằng số tuyệt đối:** tham số chỉ được giữ cố định trong lần phân tích đang thực hiện; khi xét họ mô hình, nó có thể thay đổi.
- **Coi tập đích luôn bằng tập ảnh:** hàm \(f:\mathbb{Z}\to\mathbb{N}_0\), \(f(x)=x^2\) có tập đích là mọi số nguyên không âm, nhưng chỉ đạt được các số chính phương.
- **Bỏ qua điều kiện của phép toán:** biểu thức \(1/(x-2)\) không xác định tại \(x=2\), dù \(2\) là số thực.
- **Không lượng hóa biến tự do:** \(P(x)\) chưa khẳng định điều gì cho mọi \(x\) nếu chưa có giá trị cụ thể hoặc lượng từ.
- **Phân loại ký hiệu chỉ theo tên:** chữ \(n\) không tự động là biến kích thước và chữ \(a\) không tự động là tham số. Vai trò được xác định bởi câu hỏi và phạm vi lập luận.

## 10. Bài tập tự kiểm tra

**Bài 1.** Xét \(h_a(x)=x^2+a\), với \(x\in\mathbb{R}\) và \(a\in\mathbb{R}\). Khi khảo sát \(h_a\) theo \(x\) với một \(a\) đã chọn, đâu là biến và đâu là tham số?

**Bài 2.** Tìm miền xác định trên \(\mathbb{R}\) của biểu thức \(p(x)=\frac{\sqrt{x+2}}{x-1}\).

**Bài 3.** Với hàm \(f:\mathbb{Z}\to\mathbb{N}_0\), \(f(n)=n^2\), hãy nêu miền xác định, tập đích và tập ảnh.

**Bài 4.** Trong phát biểu \(\forall n\in\mathbb{N}_0,\ n+1>n\), biến nào được lượng hóa và miền của biến là gì?

### Đáp án gợi ý

1. \(x\) là biến đang được khảo sát; \(a\) là tham số được giữ cố định cho mỗi hàm cụ thể. Nếu khảo sát sự thay đổi theo \(a\), vai trò có thể đảo lại.
2. Điều kiện dưới căn là \(x+2\geq 0\), tức \(x\geq -2\); mẫu số yêu cầu \(x\neq 1\). Miền xác định là \([-2,+\infty)\setminus\{1\}\).
3. Miền xác định là \(\mathbb{Z}\); tập đích là \(\mathbb{N}_0\); tập ảnh là \(\{0,1,4,9,16,\ldots\}\).
4. \(n\) được lượng hóa bởi \(\forall\), miền của nó là \(\mathbb{N}_0\). Phát biểu khẳng định mọi số nguyên không âm cộng \(1\) đều lớn hơn chính nó.

## Kết luận

Biến cho phép diễn đạt giá trị thay đổi hoặc chưa biết; hằng biểu diễn giá trị cố định trong phạm vi đang xét; tham số chọn một trường hợp trong một họ mô hình; miền giá trị quy định những giá trị hợp lệ mà biến có thể nhận. Khi làm việc với hàm, cần tiếp tục phân biệt miền xác định, tập đích và tập ảnh. Việc nêu rõ các yếu tố này tạo nền tảng cho phát biểu logic chính xác, định nghĩa hàm và quan hệ chặt chẽ, cũng như chứng minh và phân tích thuật toán trong khoa học máy tính.
