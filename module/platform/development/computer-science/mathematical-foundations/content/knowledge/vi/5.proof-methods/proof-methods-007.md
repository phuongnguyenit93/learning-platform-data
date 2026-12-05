# Chứng minh tồn tại bằng xây dựng

Trong toán học và khoa học máy tính, nhiều phát biểu không yêu cầu ta tìm ra tất cả đối tượng thỏa mãn một tính chất. Chúng chỉ khẳng định rằng **ít nhất một đối tượng như vậy tồn tại**. Chẳng hạn, “có một số nguyên chẵn lớn hơn \(100\)”, “một đồ thị liên thông có đường đi giữa mọi cặp đỉnh”, hoặc “một mảng không rỗng có phần tử nhỏ nhất”. Để chứng minh những phát biểu này bằng xây dựng, ta chỉ ra một đối tượng cụ thể hoặc mô tả một quy trình tạo ra đối tượng đó, rồi chứng minh đối tượng được tạo thỏa mãn yêu cầu.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Chứng minh tồn tại bằng xây dựng rèn luyện cách chuyển một phát biểu tồn tại thành nhân chứng có thể kiểm tra, đồng thời tạo nền tảng cho việc thiết kế thuật toán và lập luận về tính đúng đắn của chương trình.

## 1. Phát biểu tồn tại và ý nghĩa của nhân chứng

Một phát biểu tồn tại có dạng:

\[
\exists x\in D:\ P(x),
\]

được đọc là “tồn tại ít nhất một phần tử \(x\) thuộc miền \(D\) sao cho tính chất \(P(x)\) đúng”.

Trong đó:

- \(D\) là miền các đối tượng được phép chọn.
- \(x\) là đối tượng cần tìm hoặc cần chứng minh có tồn tại.
- \(P(x)\) là điều kiện mà đối tượng phải thỏa mãn.

Một giá trị cụ thể \(x_0\) được gọi là **nhân chứng** (witness) nếu:

\[
x_0\in D
\quad\text{và}\quad
P(x_0)\text{ đúng}.
\]

Khi đã đưa ra một nhân chứng và kiểm tra được hai điều kiện trên, ta đã chứng minh phát biểu tồn tại. Không cần liệt kê mọi đối tượng thỏa mãn; một nhân chứng hợp lệ là đủ.

Ví dụ, phát biểu “tồn tại số nguyên chẵn lớn hơn \(10\)” được viết:

\[
\exists n\in\mathbb{Z}:\ n>10\land n\text{ chẵn}.
\]

Chọn \(n=12\). Ta có \(12\in\mathbb{Z}\), \(12>10\), và \(12=2\cdot 6\) nên \(12\) chẵn. Vì vậy, \(12\) là nhân chứng và phát biểu được chứng minh.

Lưu ý rằng nhân chứng phải thuộc đúng miền đã nêu. Nếu đề bài yêu cầu số nguyên, một số thực như \(12.5\) không thể làm nhân chứng, dù nó lớn hơn \(10\).

## 2. Cấu trúc của một chứng minh tồn tại bằng xây dựng

Với phát biểu \(\exists x\in D:P(x)\), có thể trình bày chứng minh theo ba bước:

1. **Chọn hoặc xây dựng đối tượng.** Nêu rõ \(x_0\) được lấy từ đâu. Đối tượng có thể là một giá trị cố định, một biểu thức phụ thuộc dữ liệu đầu vào hoặc kết quả của một thuật toán.
2. **Kiểm tra miền.** Chứng minh \(x_0\in D\), tức đối tượng được tạo thuộc đúng loại và phạm vi được yêu cầu.
3. **Kiểm tra tính chất.** Thay \(x_0\) vào điều kiện và chứng minh \(P(x_0)\) đúng.

Mẫu trình bày:

> Xét đối tượng \(x_0=\ldots\). Ta có \(x_0\in D\). Mặt khác, từ định nghĩa của \(x_0\), suy ra \(P(x_0)\). Do đó tồn tại \(x\in D\) sao cho \(P(x)\).

Không phải lúc nào nhân chứng cũng là một con số. Nó có thể là một tập hợp, một hàm, một dãy, một đường đi trong đồ thị, một cấu trúc dữ liệu hoặc một cấu hình thỏa các ràng buộc.

## 3. Xây dựng nhân chứng bằng công thức

Một cách trực tiếp là tìm công thức tạo ra nhân chứng. Công thức có thể phụ thuộc vào tham số của phát biểu, vì vậy chứng minh phải cho thấy công thức hoạt động với mọi giá trị tham số thuộc miền đã nêu.

### Ví dụ 1: luôn có một số chẵn không nhỏ hơn số nguyên không âm đã cho

Chứng minh:

\[
\forall n\in\mathbb{N}_0,\ \exists m\in\mathbb{N}_0:
m\geq n\land m\text{ chẵn}.
\]

**Xây dựng:** với một \(n\in\mathbb{N}_0\) bất kỳ, chọn:

\[
m=2n.
\]

**Kiểm tra:**

- Vì \(n\geq 0\), nên \(m=2n\in\mathbb{N}_0\).
- \(m-n=2n-n=n\geq 0\), do đó \(m\geq n\).
- \(m=2n\) là bội của \(2\), nên \(m\) chẵn.

Vậy với mỗi \(n\in\mathbb{N}_0\), công thức \(m=2n\) tạo ra một nhân chứng hợp lệ.

### Ví dụ 2: tạo số nguyên có tổng với số đã cho là số lẻ

Chứng minh:

\[
\forall n\in\mathbb{Z},\ \exists k\in\mathbb{Z}:
n+k\text{ là số lẻ}.
\]

Với \(n\) bất kỳ, chọn \(k=n+1\). Vì \(n\in\mathbb{Z}\), ta có \(k\in\mathbb{Z}\). Hơn nữa:

\[
n+k=n+(n+1)=2n+1.
\]

Với mọi số nguyên \(n\), \(2n+1\) là số lẻ. Do đó \(k=n+1\) là nhân chứng cho mọi \(n\in\mathbb{Z}\), và phát biểu được chứng minh.

Điểm quan trọng của ví dụ này là nhân chứng được xác định từ giá trị \(n\). Ta không chọn một \(k\) cố định cho mọi trường hợp; ta đưa ra một quy tắc xây dựng có thể áp dụng cho từng \(n\).

## 4. Xây dựng đối tượng là tập hợp hoặc hàm

Trong toán rời rạc, nhân chứng thường là một cấu trúc toán học. Khi đó, ngoài việc nêu cấu trúc, ta phải chứng minh nó có đúng kiểu và thỏa điều kiện cần thiết.

### Ví dụ: xây dựng hàm đơn ánh từ một tập vào tập lũy thừa của nó

Với một tập hợp bất kỳ \(A\), tập lũy thừa của \(A\), ký hiệu \(\mathcal{P}(A)\), là tập gồm mọi tập con của \(A\). Ta chứng minh tồn tại một hàm đơn ánh:

\[
f:A\rightarrow\mathcal{P}(A).
\]

**Xây dựng hàm:** với mỗi \(a\in A\), đặt:

\[
f(a)=\{a\}.
\]

**Kiểm tra hàm có đúng kiểu:** vì \(a\in A\), tập đơn phần tử \(\{a\}\) là một tập con của \(A\). Do đó \(f(a)\in\mathcal{P}(A)\), nên quy tắc trên xác định một hàm từ \(A\) đến \(\mathcal{P}(A)\).

**Chứng minh đơn ánh:** giả sử \(f(a)=f(b)\). Theo định nghĩa:

\[
\{a\}=\{b\}.
\]

Hai tập đơn phần tử bằng nhau chỉ khi phần tử duy nhất của chúng bằng nhau, suy ra \(a=b\). Vậy \(f\) là đơn ánh.

Ta đã xây dựng được một hàm cụ thể và chứng minh tính chất đơn ánh của nó. Chứng minh này đúng cả khi \(A\) rỗng: khi đó hàm rỗng từ \(\varnothing\) đến \(\mathcal{P}(\varnothing)\) vẫn là đơn ánh.

## 5. Xây dựng bằng thuật toán

Đôi khi không có công thức ngắn để viết trực tiếp nhân chứng, nhưng ta có thể mô tả một thuật toán tạo ra nó. Một chứng minh kiểu này cần làm rõ:

- Đầu vào thỏa điều kiện nào.
- Thuật toán tạo ra đối tượng gì.
- Thuật toán kết thúc.
- Kết quả cuối cùng thuộc miền yêu cầu và thỏa tính chất cần chứng minh.

### Ví dụ: một dãy số nguyên hữu hạn không rỗng có phần tử nhỏ nhất

Cho dãy số nguyên \(A[0],A[1],\ldots,A[n-1]\), với \(n\geq 1\). Ta muốn chứng minh tồn tại một phần tử \(m\) của dãy sao cho:

\[
m\in\{A[0],\ldots,A[n-1]\}
\quad\land\quad
\forall j\in\mathbb{Z}\ (0\leq j<n\Rightarrow m\leq A[j]).
\]

Ta xây dựng \(m\) bằng cách duyệt dãy:

~~~text
minimum := A[0]
i := 1
while i < n:
    if A[i] < minimum:
        minimum := A[i]
    i := i + 1
return minimum
~~~

Để chứng minh kết quả là nhân chứng, dùng bất biến vòng lặp:

\[
\begin{aligned}
1\leq i\leq n,\quad
&minimum\in\{A[0],\ldots,A[i-1]\},\\
&\forall j\in\mathbb{Z}\ (0\leq j<i\Rightarrow minimum\leq A[j]).
\end{aligned}
\]

**Khởi tạo:** ban đầu \(i=1\) và \(minimum=A[0]\). Vì \(n\geq 1\), chỉ số \(0\) hợp lệ. Giá trị \(minimum\) thuộc đoạn đã duyệt và không lớn hơn phần tử duy nhất trong đoạn đó. Bất biến đúng.

**Duy trì:** giả sử bất biến đúng khi \(i<n\). Thuật toán so sánh \(A[i]\) với \(minimum\):

- Nếu \(A[i]<minimum\), gán \(minimum=A[i]\). Giá trị mới không lớn hơn các phần tử đã duyệt trước đó vì nó nhỏ hơn giá trị nhỏ nhất cũ, và cũng không lớn hơn \(A[i]\).
- Nếu \(A[i]\geq minimum\), giữ nguyên \(minimum\). Giá trị hiện tại vẫn không lớn hơn phần tử mới và mọi phần tử đã duyệt.

Sau đó tăng \(i\) lên \(i+1\), nên bất biến tiếp tục đúng cho đoạn đã duyệt mở rộng.

**Kết thúc:** mỗi vòng lặp tăng \(i\) thêm một đơn vị và dừng khi \(i=n\), do đó thuật toán kết thúc sau hữu hạn bước. Khi đó bất biến cho biết \(minimum\) là một phần tử của toàn bộ dãy và không lớn hơn bất kỳ phần tử nào. Vậy \(minimum\) là nhân chứng cho sự tồn tại của phần tử nhỏ nhất.

Ví dụ này cho thấy một thuật toán có thể đóng vai trò là phương pháp xây dựng nhân chứng. Bất biến chứng minh rằng kết quả trung gian luôn giữ đúng thông tin cần thiết, còn điều kiện kết thúc giúp chuyển thông tin đó thành kết luận cho toàn bộ đầu vào.

## 6. Vai trò của miền và lượng từ

Khi chứng minh một phát biểu tồn tại, miền và thứ tự lượng từ quyết định chính xác điều phải xây dựng.

So sánh hai phát biểu:

\[
\exists k\in\mathbb{Z},\ \forall n\in\mathbb{Z}: k>n
\]

và

\[
\forall n\in\mathbb{Z},\ \exists k\in\mathbb{Z}: k>n.
\]

Phát biểu thứ nhất yêu cầu một số nguyên \(k\) lớn hơn mọi số nguyên. Không thể có số nguyên như vậy. Phát biểu thứ hai cho phép chọn \(k\) phụ thuộc vào \(n\), và đúng: chọn \(k=n+1\).

Thứ tự lượng từ không thể hoán đổi tùy ý. Trong phát biểu thứ hai, nhân chứng có thể thay đổi theo từng \(n\); trong phát biểu thứ nhất, một nhân chứng duy nhất phải dùng cho tất cả \(n\).

Miền cũng có ảnh hưởng tương tự. Phát biểu “tồn tại \(x\) sao cho \(x^2=2\)” đúng nếu miền là số thực, với nhân chứng \(x=\sqrt{2}\), nhưng sai nếu miền là số hữu tỉ. Một nhân chứng chỉ hợp lệ khi vừa thỏa tính chất vừa thuộc đúng miền.

## 7. Xây dựng không đồng nghĩa với chọn thử

Đưa ra một giá trị có vẻ phù hợp chưa phải là chứng minh. Nhân chứng phải được kiểm tra bằng lập luận dựa trên định nghĩa và điều kiện của bài toán.

Ví dụ, để chứng minh “tồn tại số nguyên tố lớn hơn \(100\)”, chọn \(101\) rồi chỉ khẳng định “101 là số nguyên tố” là chưa đủ nếu chưa xác minh tính nguyên tố. Ta cần kiểm tra các ước nguyên tố có thể có không vượt quá \(\sqrt{101}\), tức \(2,3,5,7\); \(101\) không chia hết cho số nào trong các số đó, nên \(101\) là số nguyên tố và là nhân chứng hợp lệ.

Đối với nhân chứng do thuật toán tạo ra, việc chạy thử một vài đầu vào cũng không thay thế chứng minh cho mọi đầu vào hợp lệ. Cần chứng minh quy trình xây dựng luôn kết thúc và luôn trả về một đối tượng đúng yêu cầu.

Một số điểm cần kiểm tra:

- **Đúng miền:** đối tượng có đúng kiểu, đúng tập hoặc đúng giới hạn không?
- **Đủ điều kiện:** nhân chứng có thỏa tất cả vế của \(P(x)\) không?
- **Phụ thuộc tham số:** nếu phát biểu có dạng \(\forall n\,\exists x\), công thức xây dựng có hoạt động với mọi \(n\) không?
- **Kết thúc:** nếu xây dựng bằng thuật toán, quy trình có chắc chắn dừng không?
- **Trường hợp biên:** công thức hoặc thuật toán có xử lý được giá trị nhỏ nhất, tập rỗng hoặc đầu vào biên theo giả thiết không?

## 8. Phân biệt tồn tại, duy nhất và xây dựng hiệu quả

Ba ý sau có liên quan nhưng không đồng nghĩa:

| Khái niệm | Điều được khẳng định |
|---|---|
| Tồn tại | Có ít nhất một đối tượng thỏa mãn tính chất |
| Tồn tại duy nhất | Có đúng một đối tượng thỏa mãn tính chất |
| Xây dựng hiệu quả | Có quy trình tìm hoặc tạo đối tượng với chi phí tài nguyên được kiểm soát |

Chứng minh tồn tại bằng xây dựng cho ta một nhân chứng. Nó không tự động chứng minh nhân chứng là duy nhất. Muốn chứng minh duy nhất, cần thêm lập luận rằng mọi đối tượng thỏa tính chất đều bằng nhân chứng đã chọn.

Tương tự, một cách xây dựng có thể đúng về mặt toán học nhưng rất tốn thời gian. Ví dụ, duyệt toàn bộ các tập con của một tập có \(n\) phần tử có thể tìm được một tập con thỏa điều kiện nếu tồn tại, nhưng số tập con là \(2^n\). Chứng minh rằng quy trình có thể tìm nhân chứng khác với chứng minh rằng quy trình chạy hiệu quả.

Trong khoa học máy tính, cần tách ba câu hỏi: nhân chứng có tồn tại không, thuật toán có tìm được nó không, và thuật toán cần bao nhiêu thời gian/bộ nhớ để tìm nó.

## 9. Quy trình viết chứng minh tồn tại bằng xây dựng

Khi giải một bài toán, có thể áp dụng trình tự sau:

1. Viết phát biểu dưới dạng \(\exists x\in D:P(x)\), hoặc xác định rõ các lượng từ nếu có nhiều biến.
2. Xác định miền \(D\) và tách tính chất \(P(x)\) thành các điều kiện nhỏ.
3. Tìm cấu trúc của điều kiện để dự đoán nhân chứng: một hằng số, công thức theo tham số, phần tử đã có, hoặc kết quả của một thuật toán.
4. Định nghĩa nhân chứng một cách chính xác.
5. Chứng minh nhân chứng thuộc miền.
6. Kiểm tra lần lượt mọi điều kiện của tính chất.
7. Nếu dùng thuật toán, chứng minh tính đúng đắn của các bước và tính kết thúc.
8. Kết luận bằng cách quay lại lượng từ tồn tại của đề bài.

Một chứng minh rõ ràng thường ngắn hơn phần tìm tòi để phát hiện nhân chứng. Người viết có thể thử nhiều giá trị trong quá trình khám phá, nhưng bản chứng minh cuối cùng cần trình bày nhân chứng và lý do nó luôn hợp lệ.

## 10. Bài tập tự kiểm tra

**Bài 1.** Chứng minh rằng tồn tại một số nguyên dương chẵn lớn hơn \(n\), với mọi \(n\in\mathbb{N}_0\). Hãy đưa ra công thức xây dựng nhân chứng.

**Bài 2.** Chứng minh rằng với mọi số nguyên \(n\), tồn tại số nguyên \(k\) sao cho \(n+k\) là số chẵn.

**Bài 3.** Với tập hợp \(A\), hãy xây dựng một hàm từ \(A\) vào \(\mathcal{P}(A)\) và chứng minh hàm đó đơn ánh.

**Bài 4.** Một dãy số nguyên hữu hạn có ít nhất một phần tử. Mô tả cách xây dựng phần tử nhỏ nhất và nêu bất biến giúp chứng minh thuật toán đúng.

**Bài 5.** Giải thích sự khác nhau giữa hai phát biểu \(\exists k\in\mathbb{Z}\,\forall n\in\mathbb{Z}:k>n\) và \(\forall n\in\mathbb{Z}\,\exists k\in\mathbb{Z}:k>n\). Phát biểu nào đúng?

### Đáp án gợi ý

1. Chọn \(m=2(n+1)\). Vì \(n\geq 0\), \(m\) là số nguyên dương chẵn và \(m-n=n+2>0\), nên \(m>n\).
2. Chọn \(k=n\). Khi đó \(n+k=2n\) là số chẵn và \(k\in\mathbb{Z}\).
3. Đặt \(f(a)=\{a\}\). Vì \(\{a\}\subseteq A\), ảnh thuộc \(\mathcal{P}(A)\). Nếu \(f(a)=f(b)\), hai tập đơn phần tử bằng nhau nên \(a=b\); do đó hàm đơn ánh.
4. Khởi tạo biến nhỏ nhất bằng phần tử đầu tiên, rồi duyệt các phần tử còn lại và cập nhật khi gặp giá trị nhỏ hơn. Bất biến: sau khi duyệt đến vị trí \(i-1\), biến nhỏ nhất là một phần tử đã duyệt và không lớn hơn bất kỳ phần tử nào trong đoạn đã duyệt.
5. Phát biểu thứ nhất đòi một số nguyên lớn hơn mọi số nguyên nên sai. Phát biểu thứ hai cho phép \(k\) phụ thuộc vào \(n\), chọn \(k=n+1\) nên đúng.

## Kết luận

Chứng minh tồn tại bằng xây dựng dựa trên việc đưa ra một nhân chứng cụ thể hoặc một quy trình tạo nhân chứng. Một chứng minh đầy đủ phải xác nhận nhân chứng thuộc đúng miền và thỏa tất cả điều kiện của phát biểu. Khi nhân chứng phụ thuộc tham số hoặc được tạo bằng thuật toán, cần chứng minh quy tắc xây dựng đúng với mọi đầu vào hợp lệ và kết thúc khi cần. Phương pháp này kết nối lập luận toán học với thiết kế cấu trúc dữ liệu, thuật toán và chứng minh tính đúng đắn trong khoa học máy tính.
