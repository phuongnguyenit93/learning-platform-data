# Biểu thức, phương trình, bất phương trình và điều kiện xác định

Trong toán học dùng cho khoa học máy tính, ta thường mô tả dữ liệu và quy tắc tính toán bằng biểu thức, đặt câu hỏi về giá trị chưa biết bằng phương trình, hoặc mô tả miền giá trị thỏa một ràng buộc bằng bất phương trình. Muốn biến các mô tả đó thành lập luận đúng, trước hết cần xác định biến có thể nhận giá trị nào và phép toán nào được phép thực hiện.

Bài học này trình bày cách đọc và biến đổi các cấu trúc trên, cách giữ lại điều kiện xác định khi rút gọn, và cách liên hệ chúng với điều kiện trong chương trình.

## 1. Biểu thức và giá trị của biểu thức

**Biểu thức toán học** là cách kết hợp hằng số, biến, phép toán và dấu ngoặc theo những quy tắc cú pháp xác định. Ví dụ:

- \(2n+3\) biểu diễn hai lần giá trị của \(n\), rồi cộng thêm 3.
- \(a(b+c)\) biểu diễn tích của \(a\) với tổng \(b+c\).
- \(\frac{p+q}{r}\) biểu diễn thương của \(p+q\) cho \(r\), với điều kiện \(r\ne 0\).

Khi thay các biến bằng những giá trị cụ thể, biểu thức được tính để cho ra một giá trị nếu mọi phép toán đều hợp lệ. Chẳng hạn, với \(n=4\), biểu thức \(2n+3\) có giá trị \(11\).

Một biểu thức chưa khẳng định rằng hai đại lượng bằng nhau hay một điều kiện đúng. Nó chỉ mô tả một cách tính. Cần phân biệt:

| Cấu trúc | Ví dụ | Ý nghĩa |
|---|---|---|
| Biểu thức | \(3x+2\) | Một đại lượng được tính từ \(x\) |
| Phương trình | \(3x+2=11\) | Tìm các giá trị \(x\) làm hai vế bằng nhau |
| Bất phương trình | \(3x+2<11\) | Tìm các giá trị \(x\) làm vế trái nhỏ hơn vế phải |

### Thứ tự phép toán

Khi không có dấu ngoặc, phép toán được thực hiện theo thứ tự ưu tiên đã quy ước: lũy thừa, nhân và chia, rồi cộng và trừ; các phép cùng mức ưu tiên thường được thực hiện từ trái sang phải. Dấu ngoặc cho phép chỉ rõ nhóm phép toán cần tính trước.

Ví dụ, \(2+3\cdot 4=14\), còn \((2+3)\cdot 4=20\). Hai biểu thức có cùng các số và phép toán nhưng khác cấu trúc nên cho kết quả khác nhau.

Trong biểu thức phức tạp, nên dùng dấu ngoặc để làm rõ ý định. Điều này cũng giúp tránh nhầm lẫn khi chuyển công thức thành mã nguồn.

## 2. Phương trình và tập nghiệm

**Phương trình** là một khẳng định về sự bằng nhau giữa hai biểu thức. Với biến \(x\), phương trình thường có dạng:

\[
A(x)=B(x)
\]

Trong đó \(A(x)\) và \(B(x)\) là hai vế của phương trình. **Nghiệm** là giá trị của \(x\) khiến cả hai vế xác định và có cùng giá trị. **Tập nghiệm** là tập hợp tất cả các nghiệm trong miền đang xét.

Ví dụ:

\[
3(2x-1)=9
\]

Khai triển và biến đổi hai vế:

\[
6x-3=9
\quad\Longleftrightarrow\quad
6x=12
\quad\Longleftrightarrow\quad
x=2
\]

Thay \(x=2\) vào phương trình ban đầu, hai vế đều bằng 9. Vì vậy nghiệm là \(x=2\).

### Biến đổi tương đương

Hai phương trình **tương đương** khi chúng có cùng tập nghiệm trên cùng miền xác định. Khi giải phương trình, mục tiêu là thực hiện các phép biến đổi giữ nguyên tập nghiệm.

Các phép thường dùng gồm:

- Cộng hoặc trừ cùng một biểu thức xác định ở hai vế.
- Nhân hai vế với cùng một hằng số khác 0.
- Chia hai vế cho cùng một biểu thức đã chứng minh khác 0 trên miền đang xét.
- Thu gọn hoặc khai triển theo các quy tắc đại số.

Cần cẩn thận khi nhân hoặc chia với biểu thức chứa biến. Nếu chia cho \(x-1\), phải biết \(x\ne 1\). Nếu nhân với một biểu thức có thể bằng 0, phép biến đổi có thể làm xuất hiện nghiệm mới. Bình phương hai vế cũng có thể tạo nghiệm ngoại lai, vì vậy cần kiểm tra các nghiệm tìm được trong phương trình ban đầu.

Ví dụ, từ \(x^2=4\) suy ra \(x=2\) là chưa đủ; phương trình có hai nghiệm \(x=2\) và \(x=-2\). Việc biến đổi phải bảo toàn tất cả khả năng.

## 3. Bất phương trình và miền nghiệm

**Bất phương trình** so sánh hai biểu thức bằng một trong các quan hệ:

\[
<,\quad >,\quad \le,\quad \ge
\]

Ví dụ, \(2x+1\le 7\) yêu cầu tìm tất cả giá trị \(x\) để vế trái không lớn hơn vế phải:

\[
2x+1\le 7
\quad\Longleftrightarrow\quad
2x\le 6
\quad\Longleftrightarrow\quad
x\le 3
\]

Trên tập số thực, tập nghiệm là khoảng \((-\infty,3]\). Nếu bài toán quy định \(x\) là số nguyên không âm, tập nghiệm chỉ gồm \(0,1,2,3\). Vì vậy, tập nghiệm luôn phụ thuộc vào miền giá trị được chọn cho biến.

### Quy tắc đổi chiều

Khi cộng hoặc trừ cùng một số vào hai vế, chiều bất đẳng thức được giữ nguyên. Khi nhân hoặc chia hai vế với một số âm, chiều bất đẳng thức phải đổi ngược.

Ví dụ:

\[
-2x+3\le 7
\quad\Longleftrightarrow\quad
-2x\le 4
\quad\Longleftrightarrow\quad
x\ge -2
\]

Ở bước cuối, chia hai vế cho \(-2\) nên dấu \(\le\) đổi thành \(\ge\). Nếu nhân hoặc chia với một biểu thức chưa biết dấu, cần xét riêng các trường hợp biểu thức dương, âm hoặc bằng 0; không được tự ý giữ nguyên chiều.

### Điều kiện kết hợp

Nhiều bài toán yêu cầu đồng thời nhiều ràng buộc. Chẳng hạn:

\[
x\ge 0 \quad\text{và}\quad x<5
\]

trên tập số thực tương ứng với \(x\in[0,5)\). Từ “và” biểu thị giao các điều kiện: giá trị phải thỏa tất cả. Từ “hoặc” biểu thị hợp các điều kiện: giá trị chỉ cần thỏa ít nhất một điều kiện.

Trong lập trình, hai dạng này thường tương ứng với phép AND và OR trong biểu thức logic. Cần đọc đúng ý nghĩa của từng phép kết hợp để không làm rộng hoặc thu hẹp miền nghiệm ngoài dự kiến.

## 4. Điều kiện xác định và miền giá trị hợp lệ

**Điều kiện xác định** là những ràng buộc cần có để biểu thức hoặc phương trình có nghĩa trong tập số đang xét. Tập hợp các giá trị của biến thỏa các ràng buộc đó được gọi là miền xác định.

Miền xác định cần được xác định trước khi rút gọn hoặc giải. Một phép biến đổi đại số chỉ có ý nghĩa trên những giá trị mà biểu thức ban đầu được xác định.

Một số quy tắc thường gặp trong tập số thực:

| Phép toán hoặc cấu trúc | Điều kiện |
|---|---|
| Phép chia \(\frac{A}{B}\) | \(B\ne 0\) |
| Căn bậc chẵn \(\sqrt[2k]{A}\) | \(A\ge 0\) |
| Logarit \(\log_a A\) trong số thực | \(A>0,\ a>0,\ a\ne 1\) |
| Biến được quy định là số nguyên không âm | \(x\in\mathbb{Z},\ x\ge 0\) |

Điều kiện của biểu thức ghép được tạo bằng cách kết hợp điều kiện của các thành phần. Ví dụ:

\[
f(x)=\frac{\sqrt{x-1}}{x-3}
\]

Để căn bậc hai có nghĩa trong số thực, cần \(x-1\ge 0\), tức \(x\ge 1\). Để mẫu khác 0, cần \(x\ne 3\). Do đó miền xác định là:

\[
D_f=[1,3)\cup(3,+\infty)
\]

Nếu bài toán chỉ xét số nguyên, ta lấy các số nguyên thuộc miền này. Nếu bài toán có thêm ràng buộc như \(x\le 10\), cần giao ràng buộc đó với miền xác định vừa tìm.

### Không làm mất điều kiện khi rút gọn

Xét biểu thức:

\[
\frac{x^2-1}{x-1}
=\frac{(x-1)(x+1)}{x-1}
\]

Biểu thức ban đầu yêu cầu \(x\ne 1\). Sau khi rút gọn, ta được \(x+1\), nhưng kết quả này chỉ tương đương với biểu thức ban đầu khi \(x\ne 1\). Việc rút gọn không làm cho giá trị \(x=1\) trở nên hợp lệ.

Điều này đặc biệt quan trọng khi giải phương trình:

\[
\frac{x^2-1}{x-1}=2
\]

Với điều kiện \(x\ne 1\), rút gọn cho \(x+1=2\), từ đó nhận được ứng viên \(x=1\). Tuy nhiên, ứng viên này vi phạm điều kiện xác định của phương trình ban đầu. Vì vậy phương trình **vô nghiệm**.

Quy tắc thực hành: ghi điều kiện xác định trước, giữ điều kiện đó trong suốt quá trình biến đổi, rồi kiểm tra nghiệm trong biểu thức ban đầu.

## 5. Quy trình xử lý một bài toán

Khi gặp biểu thức, phương trình hoặc bất phương trình, có thể làm theo trình tự sau:

1. **Xác định miền của biến.** Biến thuộc số thực, số nguyên, số tự nhiên hay một tập giá trị cụ thể do đề bài quy định?
2. **Đọc cấu trúc biểu thức.** Xác định các phép toán, thứ tự ưu tiên và những thành phần có thể gây điều kiện xác định.
3. **Lập điều kiện.** Tìm mẫu số, căn bậc chẵn, logarit và các ràng buộc khác; kết hợp chúng thành miền xác định.
4. **Biến đổi có kiểm soát.** Dùng các phép biến đổi tương đương; kiểm tra điều kiện trước khi nhân, chia hoặc bình phương hai vế.
5. **Kiểm tra kết quả.** Thay nghiệm vào phương trình hoặc bất phương trình ban đầu và loại giá trị vi phạm miền xác định.
6. **Diễn giải theo miền của bài toán.** Nếu biến là số nguyên, chỉ giữ nghiệm nguyên; nếu biến là chỉ số mảng, phải xét thêm quy ước chỉ số và giới hạn kích thước.

## 6. Liên hệ với khoa học máy tính

Biểu thức toán học là nền tảng để mô tả công thức, đại lượng và độ phức tạp thuật toán. Chẳng hạn, nếu số phép toán được mô hình hóa bởi:

\[
T(n)=3n^2+2n+1
\]

thì \(T(n)\) là một biểu thức theo kích thước đầu vào \(n\). Trong bài toán thuật toán, thường có \(n\in\mathbb{N}\) hoặc \(n\in\mathbb{N}^+\), tùy quy ước. Miền của \(n\) cần được nêu rõ trước khi phân tích giá trị hoặc tốc độ tăng trưởng.

Điều kiện trong chương trình cũng thường là cách viết các quan hệ toán học. Ví dụ, vòng lặp có thể tiếp tục khi \(i<n\); một thao tác chia chỉ hợp lệ khi mẫu khác 0; truy cập phần tử mảng cần chỉ số nằm trong phạm vi cho phép. Những điều kiện này giúp xác định đầu vào hợp lệ và ngăn các thao tác không phù hợp.

Tuy nhiên, ngữ nghĩa toán học và ngữ nghĩa của ngôn ngữ lập trình không hoàn toàn giống nhau. Số nguyên trong toán học không bị tràn, trong khi kiểu số nguyên có giới hạn biểu diễn; phép chia số nguyên có thể loại bỏ phần thập phân; một số ngôn ngữ dùng dấu bằng cho phép gán và dùng ký hiệu khác cho phép so sánh bằng. Khi chuyển công thức thành chương trình, cần tuân theo kiểu dữ liệu và quy tắc của ngôn ngữ đang dùng.

## 7. Những lỗi thường gặp

- **Nhầm biểu thức với phương trình.** \(x+2\) là biểu thức; \(x+2=5\) mới là phương trình cần tìm nghiệm.
- **Bỏ qua miền của biến.** Kết quả trên số thực có thể khác kết quả khi biến chỉ được nhận số nguyên hoặc số tự nhiên.
- **Chia cho biểu thức có thể bằng 0.** Phải kiểm tra điều kiện khác 0 trước khi chia.
- **Quên đổi chiều bất phương trình.** Nhân hoặc chia hai vế với số âm luôn làm đổi chiều.
- **Rút gọn rồi quên điều kiện cũ.** Biểu thức rút gọn có thể được xác định tại giá trị mà biểu thức ban đầu không xác định.
- **Chỉ kiểm tra kết quả đã biến đổi.** Nghiệm cuối cùng phải được đối chiếu với bài toán ban đầu và các ràng buộc của biến.

## 8. Tự kiểm tra

**Bài 1.** Tìm điều kiện xác định của \(g(x)=\frac{x+2}{x^2-9}\) trên tập số thực.

Ta cần \(x^2-9\ne 0\), hay \((x-3)(x+3)\ne 0\). Vì vậy \(x\ne -3\) và \(x\ne 3\).

**Bài 2.** Giải bất phương trình \(-3x+6>0\) trên tập số thực.

\[
-3x>-6
\quad\Longleftrightarrow\quad
x<2
\]

Chiều bất phương trình đổi khi chia hai vế cho \(-3\). Tập nghiệm là \((-\infty,2)\).

**Bài 3.** Giải phương trình \(\frac{x+1}{x-2}=0\).

Điều kiện xác định là \(x\ne 2\). Một phân thức bằng 0 khi tử số bằng 0 và mẫu số khác 0, nên \(x+1=0\), suy ra \(x=-1\). Giá trị này thỏa điều kiện, do đó tập nghiệm là \(\{-1\}\).

**Bài 4.** Vì sao không thể kết luận \(\frac{x^2-4}{x-2}=x+2\) đúng với mọi số thực?

Vì vế trái không xác định tại \(x=2\). Phép rút gọn cho \(x+2\) chỉ đúng trên miền \(x\ne 2\), nên điều kiện của biểu thức ban đầu phải được giữ lại.

Trong nền tảng toán học cho khoa học máy tính, các cấu trúc này cung cấp ngôn ngữ để mô tả miền, quan hệ và hàm. Điều kiện xác định gắn với miền xác định của hàm; các phép biến đổi tương đương hỗ trợ lập luận về tính đúng đắn; còn tập nghiệm cho biết chính xác những đầu vào thỏa một ràng buộc. Những ý niệm đó tiếp tục được dùng khi học logic, tập hợp, chứng minh, quy nạp và toán rời rạc.

Nắm vững sự khác nhau giữa biểu thức, phương trình, bất phương trình và điều kiện xác định giúp ta đọc công thức chính xác, biến đổi đại số an toàn, xác định đầu vào hợp lệ và lập luận chặt chẽ khi thiết kế hoặc phân tích thuật toán.
