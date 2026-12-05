# Nhánh loại trừ nhau khác với các khối cùng được thực hiện

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt các nhánh loại trừ nhau trong cấu trúc if/else, else-if và switch với các câu lệnh if độc lập.
- Xác định khối lệnh nào chắc chắn chạy, khối nào chỉ chạy khi điều kiện thỏa mãn.
- Tính chi phí của các khối tuần tự bằng cách cộng công việc của chúng.
- Phân tích nhánh loại trừ nhau bằng chi phí của từng đường đi và chọn đường đi tốn kém nhất cho bảo đảm xấu nhất.
- Tính chi phí kỳ vọng khi biết xác suất đi vào từng nhánh.
- Phân tích điều kiện, toán tử logic ngắn mạch và các lệnh kết thúc sớm.
- Kết hợp nhánh điều kiện với vòng lặp mà không đếm thiếu hoặc đếm trùng công việc.

## 1. Vì sao phải phân biệt các khối lệnh?

Khi đọc mã nguồn, hai đoạn chương trình có thể trông gần giống nhau nhưng thực hiện lượng công việc khác nhau. Sự khác biệt thường nằm ở cấu trúc điều khiển:

- Một chuỗi câu lệnh tuần tự thực hiện tất cả các khối theo thứ tự.
- Một cấu trúc if/else chọn một trong các nhánh, nên các thân nhánh loại trừ nhau trong một lần thực thi cấu trúc.
- Hai câu lệnh if riêng biệt có thể cùng đúng, vì vậy cả hai thân lệnh có thể được thực hiện.
- Một nhánh có thể kết thúc bằng return, break hoặc continue, làm thay đổi những khối được chạy tiếp theo.

Phân tích độ phức tạp cần mô tả đúng đường đi thực tế của chương trình. Nếu nhầm các nhánh loại trừ nhau thành các khối luôn chạy cùng nhau, ta có thể cộng thừa chi phí. Nếu nhầm hai câu lệnh if riêng biệt thành hai nhánh loại trừ nhau, ta có thể bỏ sót công việc mà chương trình thực sự thực hiện.

Bài học này tập trung vào cách đọc luồng điều khiển, đếm số lần thực hiện và chuyển cấu trúc mã nguồn thành biểu thức chi phí.

## 2. Khối tuần tự: mọi phần đều được thực hiện

Xét hai khối lệnh được đặt nối tiếp:

~~~text
BLOCK-A()
BLOCK-B()
~~~

Nếu không có lệnh kết thúc sớm hoặc ngoại lệ làm ngắt luồng điều khiển, chương trình thực hiện cả A rồi đến B.

Gọi:

- \(T_A(n)\) là thời gian chạy của A.
- \(T_B(n)\) là thời gian chạy của B.
- \(C(n)\) là chi phí điều khiển hoặc chi phí cố định khác.

Tổng thời gian có dạng:

\[
T(n)=T_A(n)+T_B(n)+C(n).
\]

Nếu \(T_A(n)=\Theta(n)\) và \(T_B(n)=\Theta(n^2)\), thì:

\[
T(n)=\Theta(n+n^2)=\Theta(n^2).
\]

Nếu cả hai khối đều cần \(\Theta(n)\), tổng là \(\Theta(2n)=\Theta(n)\). Hệ số 2 không đổi bậc tiệm cận, nhưng hai khối vẫn được thực hiện và có thể ảnh hưởng đáng kể đến thời gian thực tế.

### Ví dụ: hai lượt duyệt mảng

~~~text
sum = 0
for x in A:
    sum = sum + x

maxValue = A[0]
for x in A:
    if x > maxValue:
        maxValue = x
~~~

Giả sử mảng có \(n\) phần tử và không rỗng. Lượt đầu tính tổng, lượt sau tìm cực đại. Cả hai vòng lặp đều chạy, mỗi vòng có \(\Theta(n)\) thời gian.

Do đó:

\[
T(n)=\Theta(n)+\Theta(n)=\Theta(n).
\]

Không được chọn một trong hai vòng lặp như thể chúng là hai phương án thay thế. Chương trình thực hiện cả hai.

## 3. Nhánh loại trừ nhau: chỉ một thân nhánh được chọn

Cấu trúc if/else có dạng:

~~~text
if condition:
    BLOCK-A()
else:
    BLOCK-B()
~~~

Trong một lần đi qua cấu trúc này, nếu điều kiện được đánh giá bình thường, chương trình chỉ chạy A hoặc B. Hai thân nhánh loại trừ nhau.

Gọi \(T_C(n)\) là chi phí đánh giá điều kiện. Chi phí trên từng đường đi là:

\[
T_A^{path}(n)=T_C(n)+T_A(n)
\]

hoặc:

\[
T_B^{path}(n)=T_C(n)+T_B(n).
\]

Một cận trên an toàn cho thời gian xấu nhất của cấu trúc là:

\[
T_{\mathrm{worst}}(n)
=
T_C(n)+\max(T_A(n),T_B(n)).
\]

Nếu chi phí điều kiện là \(O(1)\), ta thường viết gọn:

\[
T_{\mathrm{worst}}(n)=O(\max(T_A(n),T_B(n))).
\]

Ở đây dùng phép lấy giá trị lớn nhất vì mỗi lần thực thi chỉ đi theo một trong hai đường.

Trong công thức trên, \(T_C\), \(T_A\) và \(T_B\) được hiểu là các cận chi phí phù hợp cho phép kiểm tra và hai thân nhánh. Nếu chi phí điều kiện thay đổi theo đầu vào, có thể lấy cận xấu nhất của điều kiện rồi cộng với cận lớn hơn của hai thân để có một cận trên an toàn.

### Ví dụ: xử lý hai loại dữ liệu

~~~text
if inputIsSorted:
    binarySearch(A, target)
else:
    linearSearch(A, target)
~~~

Giả sử:

- Tìm kiếm nhị phân cần \(O(\log n)\).
- Tìm kiếm tuyến tính cần \(O(n)\).
- Điều kiện inputIsSorted được kiểm tra trong \(O(1)\), vì thông tin này đã có sẵn.

Thời gian theo nhánh:

| Trường hợp | Công việc | Thời gian |
|---|---|---:|
| Mảng đã sắp xếp | Tìm kiếm nhị phân | \(O(\log n)\) |
| Mảng chưa sắp xếp | Tìm kiếm tuyến tính | \(O(n)\) |

Cận xấu nhất của cấu trúc là \(O(n)\), vì nhánh tuyến tính tốn nhiều thời gian hơn. Tuy nhiên, nếu ứng dụng thường xuyên có dữ liệu đã sắp xếp, thời gian thực tế có thể gần với nhánh \(O(\log n)\). Muốn kết luận về thời gian trung bình, cần biết tần suất hoặc phân phối của hai loại đầu vào.

## 4. Chuỗi else-if cũng chọn một nhánh

Cấu trúc nhiều lựa chọn thường có dạng:

~~~text
if condition1:
    BLOCK-A()
else if condition2:
    BLOCK-B()
else if condition3:
    BLOCK-C()
else:
    BLOCK-D()
~~~

Chỉ thân của nhánh đầu tiên có điều kiện đúng được thực hiện. Nếu không điều kiện nào đúng, thân else cuối cùng được thực hiện.

Điểm quan trọng là các điều kiện được kiểm tra theo thứ tự. Để đến nhánh thứ ba, chương trình phải đánh giá condition1 là sai, condition2 là sai, rồi mới đánh giá condition3.

Gọi \(C_i(n)\) là chi phí kiểm tra điều kiện thứ \(i\), và \(T_i(n)\) là chi phí thân nhánh \(i\). Chi phí của đường đi chọn nhánh \(j\) là:

\[
P_j(n)=\sum_{i=1}^{j}C_i(n)+T_j(n).
\]

Với nhánh else cuối cùng, chi phí là:

\[
P_{\mathrm{else}}(n)
=
\sum_{i=1}^{r}C_i(n)+T_{\mathrm{else}}(n),
\]

trong đó \(r\) là số điều kiện trước else.

Cận xấu nhất là chi phí lớn nhất trong các đường đi khả thi:

\[
T_{\mathrm{worst}}(n)=\max_j P_j(n).
\]

Nếu mỗi điều kiện có chi phí \(O(1)\) và có số nhánh cố định, phần kiểm tra điều kiện thường không làm thay đổi bậc tiệm cận của thân nhánh chi phối. Nhưng nếu điều kiện phải quét dữ liệu hoặc thực hiện một phép tính tốn kém, không được bỏ qua chi phí đó.

### Ví dụ: phân loại theo ngưỡng

~~~text
if score >= 90:
    award("A")
else if score >= 75:
    award("B")
else if score >= 60:
    award("C")
else:
    award("D")
~~~

Mỗi lần chạy chỉ trao một loại kết quả. Các điều kiện được kiểm tra lần lượt cho đến khi gặp điều kiện đúng. Nếu mỗi phép so sánh và thao tác trao kết quả có chi phí hằng số, toàn bộ cấu trúc là \(O(1)\).

Dù nhánh đầu tiên được chọn thường xuyên hay nhánh cuối cùng được chọn thường xuyên, cận xấu nhất vẫn là hằng số vì số điều kiện là cố định. Tần suất các nhánh chỉ cần thiết khi phân tích kỳ vọng hoặc hiệu năng thực nghiệm.

### switch và quy tắc fall-through

Cấu trúc switch/case thường chọn một nhánh dựa trên giá trị của một biểu thức:

~~~text
switch command:
    case "ADD":
        addItem()
        break
    case "REMOVE":
        removeItem()
        break
    default:
        reportUnknown()
~~~

Nếu mỗi case kết thúc bằng break, return hoặc một cơ chế kết thúc nhánh tương đương, chỉ một thân case được thực hiện trong lần chọn đó. Chi phí xấu nhất là chi phí đánh giá biểu thức và chọn case cộng với chi phí thân case tốn kém nhất trong các case khả thi.

Một số ngôn ngữ cho phép fall-through: khi không có break hoặc lệnh kết thúc nhánh, chương trình có thể tiếp tục chạy thân của case kế tiếp. Khi đó, các thân case không còn hoàn toàn loại trừ nhau. Phải đọc đúng ngữ nghĩa ngôn ngữ và mã nguồn; không thể chỉ nhìn từ khóa switch rồi mặc định rằng mọi triển khai đều chạy đúng một thân.

Ngay cả khi các case loại trừ nhau, không nên mặc định việc chọn case luôn là O(1). Một số cấu trúc có thể được biên dịch thành bảng nhảy hoặc phép tra cứu, nhưng cách thực hiện phụ thuộc ngôn ngữ, compiler, miền giá trị và số case. Nếu cần bảo đảm, hãy dùng chi phí được đặc tả hoặc phân tích triển khai cụ thể.

## 5. Hai câu lệnh if riêng biệt có thể cùng chạy

Xét cấu trúc:

~~~text
if condition1:
    BLOCK-A()

if condition2:
    BLOCK-B()
~~~

Đây không phải cấu trúc if/else. Sau khi thực hiện hoặc bỏ qua A, chương trình vẫn đánh giá condition2. Nếu cả hai điều kiện đều đúng, cả A và B đều chạy.

Chi phí có thể biểu diễn bằng:

\[
T(n)=C_1(n)+I_1T_A(n)+C_2(n)+I_2T_B(n),
\]

trong đó \(I_i=1\) nếu điều kiện thứ \(i\) đúng và \(I_i=0\) nếu sai. Với một đầu vào cụ thể, biểu thức này cho biết chính xác những thân lệnh nào được thực hiện.

Nếu cả hai điều kiện có thể cùng đúng, cận xấu nhất có thể là:

\[
T_{\mathrm{worst}}(n)
=
O(C_1+C_2+T_A+T_B).
\]

Nếu điều kiện thứ hai luôn sai khi điều kiện thứ nhất đúng, hai thân có thể loại trừ nhau về mặt logic, nhưng mã nguồn vẫn kiểm tra cả hai điều kiện. Muốn tận dụng quan hệ loại trừ để lập luận, cần chứng minh quan hệ đó từ đặc tả hoặc điều kiện đầu vào.

### Ví dụ: hai tác vụ riêng biệt

~~~text
if shouldCalculateSum:
    calculateSum(A)

if shouldFindMaximum:
    findMaximum(A)
~~~

Nếu cả hai cờ đều đúng, chương trình tính tổng và tìm cực đại. Với mảng có \(n\) phần tử, mỗi tác vụ tuyến tính, tổng thời gian khi cả hai được chạy là:

\[
T(n)=\Theta(n)+\Theta(n)=\Theta(n).
\]

Cùng bậc tiệm cận với một tác vụ tuyến tính, nhưng số phép toán và thời gian thực tế gần gấp đôi so với chỉ chạy một tác vụ. Big-O có thể che mất khác biệt về hằng số này.

Nếu một tác vụ tốn \(\Theta(n^2)\), tác vụ kia tốn \(\Theta(n)\), cả hai cùng chạy thì tổng là \(\Theta(n^2+n)=\Theta(n^2)\). Khi chỉ một nhánh được chọn, đường đi được chọn mới quyết định công việc của lần chạy đó.

## 6. So sánh trực tiếp ba cấu trúc

| Cấu trúc | Những khối có thể chạy trong một lần | Cách lập chi phí |
|---|---|---|
| Hai khối tuần tự | Cả A và B | \(T_A+T_B\) |
| if/else | A hoặc B | Chi phí điều kiện cộng chi phí một nhánh |
| Hai if riêng biệt | A, B, cả hai hoặc không khối nào | Cộng chi phí của mọi khối có điều kiện đúng |
| if/else if/else | Thân của nhánh đầu tiên đúng | Chi phí các điều kiện đã kiểm tra cộng thân nhánh được chọn |
| switch không fall-through | Một thân case được chọn | Chi phí chọn case cộng chi phí thân case |

Cần lưu ý một điểm về ký pháp tiệm cận: với một số hữu hạn khối có chi phí không âm, tổng và giá trị lớn nhất có cùng bậc:

\[
\max(T_A,T_B)
\leq T_A+T_B
\leq 2\max(T_A,T_B).
\]

Vì vậy, nếu chỉ xét Big-O theo \(n\), tổng của một số cố định hàm thường có cùng bậc với hàm lớn nhất. Nhưng cách lập chi phí vẫn phải phản ánh đúng luồng điều khiển. Sự khác biệt rất quan trọng khi tính số phép toán, hằng số, thời gian kỳ vọng, số khối tăng theo \(n\), hoặc khi các khối có tác dụng phụ cần được thực hiện.

## 7. Điều kiện cũng có chi phí

Một lỗi phổ biến là chỉ đếm thân nhánh mà bỏ qua việc đánh giá điều kiện. Điều này chỉ hợp lệ nếu điều kiện có chi phí hằng số hoặc chi phí đã được tính ở nơi khác.

Ví dụ:

~~~text
if contains(A, target):
    processResult()
~~~

Nếu contains tìm tuyến tính trên mảng \(n\) phần tử, riêng điều kiện đã tốn \(O(n)\). Không thể kết luận toàn bộ cấu trúc là \(O(1)\) chỉ vì processResult là thao tác hằng số.

Tổng chi phí là:

\[
T(n)=T_{\mathrm{contains}}(n)+T_{\mathrm{process}}(n).
\]

Nếu contains là \(O(n)\) và phần xử lý là \(O(1)\), toàn bộ là \(O(n)\).

### Nhiều điều kiện trong else-if

Trong chuỗi else-if, nhánh ở cuối phải đi qua các phép kiểm tra trước đó. Nếu mỗi điều kiện là một phép tìm kiếm tuyến tính, có \(r\) điều kiện và mỗi phép tìm kiếm có thể tốn \(O(n)\), thì đường đi đến nhánh cuối có thể tốn \(O(rn)\).

Nếu \(r\) là hằng số, cận vẫn là \(O(n)\). Nếu \(r\) tăng theo \(n\), chi phí có thể tăng đến \(O(rn)\), và không thể coi số điều kiện là hằng số.

## 8. Toán tử logic ngắn mạch là một dạng rẽ nhánh

Trong nhiều ngôn ngữ, biểu thức logic dùng toán tử AND hoặc OR được đánh giá theo cơ chế ngắn mạch:

- Với A AND B, nếu A sai thì B không cần được đánh giá.
- Với A OR B, nếu A đúng thì B không cần được đánh giá.

Ví dụ:

~~~text
if index < length(A) AND A[index] == target:
    report(index)
~~~

Điều kiện thứ hai chỉ được kiểm tra khi index nhỏ hơn độ dài A. Đây vừa là cơ chế tiết kiệm công việc, vừa giúp tránh truy cập chỉ số ngoài phạm vi.

Gọi \(T_A\) và \(T_B\) là chi phí đánh giá hai phần. Với AND, thời gian trên từng lần đánh giá là:

\[
T=T_A+
\begin{cases}
T_B,&A\text{ đúng},\\
0,&A\text{ sai}.
\end{cases}
\]

Trong trường hợp xấu nhất, nếu A đúng và B được đánh giá, chi phí là \(T_A+T_B\). Nếu A thường sai, chi phí kỳ vọng có thể thấp hơn, nhưng cần xác suất A đúng để tính.

Không nên giả định mọi ngôn ngữ đều có cùng quy tắc đánh giá thứ tự và ngắn mạch cho mọi toán tử. Hãy dựa vào ngữ nghĩa của ngôn ngữ đang sử dụng.

## 9. Chi phí kỳ vọng của các nhánh

Cận xấu nhất chọn đường đi tốn kém nhất trong số các đường đi khả thi. Nếu biết xác suất mỗi nhánh được chọn, ta có thể tính thời gian kỳ vọng.

Với if/else, gọi \(p\) là xác suất chọn nhánh A. Nếu chi phí kiểm tra điều kiện là \(C\), thời gian kỳ vọng là:

\[
\mathbb E[T]
=
C+pT_A+(1-p)T_B.
\]

Với else-if, xác suất của nhánh sau phụ thuộc vào việc các điều kiện trước đó đều sai. Vì vậy, phải dùng xác suất đường đi, không được coi mọi điều kiện là những lựa chọn độc lập.

### Ví dụ: hai nhánh có tần suất khác nhau

Giả sử:

- Nhánh A chạy trong 1 đơn vị thời gian.
- Nhánh B chạy trong 100 đơn vị thời gian.
- A được chọn với xác suất 0.9, B với xác suất 0.1.
- Chi phí kiểm tra điều kiện được bỏ qua vì là hằng số nhỏ.

Khi đó:

\[
\mathbb E[T]
=0.9\cdot1+0.1\cdot100
=10.9.
\]

Cận xấu nhất là 100 đơn vị. Hai con số trả lời hai câu hỏi khác nhau:

- Cận xấu nhất bảo đảm cho mọi đầu vào thuộc miền.
- Kỳ vọng mô tả thời gian trung bình dưới phân phối đã giả định.

Nếu phân phối thay đổi, kỳ vọng cũng thay đổi. Không thể suy ra thời gian trung bình chỉ từ cấu trúc if/else.

### Hai if riêng biệt và xác suất đồng thời

Với hai câu lệnh if riêng biệt, đặt \(p_A=P(A\text{ đúng})\), \(p_B=P(B\text{ đúng})\). Vì cả hai điều kiện đều được kiểm tra, gọi \(C_A,C_B\) là chi phí kiểm tra và \(T_A,T_B\) là chi phí thân nhánh khi được chạy. Kỳ vọng tổng thời gian là:

\[
\mathbb E[T]
=\mathbb E[C_A]+\mathbb E[C_B]
+p_A\mathbb E[T_A\mid A]
+p_B\mathbb E[T_B\mid B].
\]

Công thức này vẫn đúng khi hai điều kiện có tương quan, vì tính tuyến tính của kỳ vọng. Tuy nhiên, xác suất cả hai cùng chạy là \(P(A\cap B)\), có ý nghĩa khi ta muốn biết số lần hai tác vụ đồng thời được thực hiện hoặc phân tích tài nguyên dùng chung.

## 10. Nhánh nằm trong vòng lặp

Khi nhánh điều kiện nằm bên trong vòng lặp, cần tính chi phí theo số lần lặp và đường đi trong mỗi lần lặp.

### Một nhánh loại trừ nhau trong vòng lặp

~~~text
for i = 1 to n:
    if condition(i):
        processA(i)
    else:
        processB(i)
~~~

Gọi \(T_A(i)\) và \(T_B(i)\) là chi phí hai thân ở lần lặp \(i\). Mỗi lần lặp chỉ chạy một thân. Một cận trên cho tổng chi phí là:

\[
T(n)=O\left(
\sum_{i=1}^{n}
\max(T_A(i),T_B(i))
+nC
\right),
\]

với \(C\) là cận chi phí kiểm tra điều kiện mỗi lần. Đây là cận an toàn; cận xấu nhất chính xác là cực đại trên các chuỗi nhánh thực sự khả thi qua tất cả các lần lặp.

Nếu mỗi thân có chi phí không vượt quá \(O(1)\), tổng là \(O(n)\). Nếu thân A tốn \(O(i)\) còn thân B tốn \(O(1)\), cận xấu nhất theo từng vòng lặp có thể là:

\[
\sum_{i=1}^{n}O(i)=O(n^2).
\]

### Hai if riêng biệt trong vòng lặp

~~~text
for i = 1 to n:
    if conditionA(i):
        processA(i)

    if conditionB(i):
        processB(i)
~~~

Mỗi lần lặp có thể chạy cả A và B. Cận tổng quát là tổng chi phí của hai điều kiện và hai thân trên mọi vòng lặp:

\[
T(n)=
\sum_{i=1}^{n}
\left(C_A(i)+I_A(i)T_A(i)+C_B(i)+I_B(i)T_B(i)\right).
\]

Trong trường hợp xấu nhất, nếu cả hai điều kiện đều đúng ở mọi lần lặp, cả hai thân đều được thực hiện \(n\) lần.

### Ví dụ

Giả sử A quét một danh sách \(n\) phần tử và B thực hiện một phép cập nhật hằng số. Nếu hai điều kiện đều đúng ở mỗi vòng lặp ngoài, tổng chi phí có thể là:

\[
n\cdot O(n)+n\cdot O(1)=O(n^2).
\]

Nếu A và B nằm trong if/else, mỗi vòng chỉ chạy một thân. Cận xấu nhất vẫn phụ thuộc thân tốn kém hơn, nhưng số thao tác thực tế trên một vòng có thể giảm đáng kể.

## 11. Nhánh lồng nhau và đường đi khả thi

Nhánh có thể chứa nhánh khác:

~~~text
if A:
    if B:
        BLOCK-X()
    else:
        BLOCK-Y()
else:
    BLOCK-Z()
~~~

Các đường đi khả thi là:

1. A đúng, B đúng: chạy X.
2. A đúng, B sai: chạy Y.
3. A sai: chạy Z.

Không có đường đi nào chạy cả X, Y và Z trong cùng lần thực thi. Cận xấu nhất là chi phí lớn nhất trong ba đường đi, cộng các điều kiện tương ứng.

Tuy nhiên, không phải mọi tổ hợp điều kiện đều nhất thiết khả thi. Ví dụ, nếu B đúng chỉ khi A sai theo đặc tả dữ liệu, đường đi A đúng và B đúng không tồn tại. Khi phân tích, chỉ xét các đường đi có thể xảy ra với đầu vào hợp lệ.

Một biểu đồ luồng điều khiển (control-flow graph) có thể giúp hình dung điều này:

~~~text
          [Điều kiện A?]
             /     \
           đúng     sai
            |        |
       [Điều kiện B?] |
         /       \    |
       đúng      sai  |
        |          |  |
      [X]         [Y] [Z]
         \          | /
          \_________/
~~~

Mỗi đường từ điểm bắt đầu đến điểm kết thúc tương ứng với một chuỗi khối lệnh được thực hiện. Cận xấu nhất là chi phí lớn nhất trong các đường đi hợp lệ, theo mô hình đường đi đã xác định.

## 12. Lệnh return, break và continue làm thay đổi luồng điều khiển

Một thân nhánh có thể kết thúc hàm hoặc kết thúc vòng lặp sớm:

~~~text
for x in A:
    if x == target:
        return x
    process(x)
return NOT_FOUND
~~~

Nếu tìm thấy phần tử ở vị trí sớm, vòng lặp dừng ngay. Nếu không tìm thấy, thuật toán duyệt toàn bộ mảng.

- Trường hợp tốt nhất: \(\Theta(1)\), nếu phần tử đầu tiên khớp.
- Trường hợp xấu nhất: \(\Theta(n)\), nếu phần tử cuối cùng khớp hoặc không có phần tử nào khớp.

Ở đây return làm cho phần còn lại của vòng lặp không được thực hiện. Nếu bỏ qua điều này và cộng chi phí của mọi lần lặp cho mọi đầu vào, ta có thể chỉ thu được cận xấu nhất mà không hiểu các trường hợp dừng sớm.

Tương tự:

- break kết thúc vòng lặp gần nhất.
- continue bỏ phần còn lại của lần lặp hiện tại và chuyển sang lần tiếp theo.
- return rời khỏi hàm hiện tại.

Khi các lệnh này xuất hiện trong nhánh, phải xác định điểm thoát và phần mã nào còn có thể chạy.

## 13. Quy trình phân tích một cấu trúc nhánh

Khi đọc một đoạn mã có nhiều điều kiện, hãy thực hiện các bước sau:

1. **Vẽ lại cấu trúc điều khiển:** xác định khối tuần tự, nhánh loại trừ nhau, các câu lệnh if riêng biệt và vòng lặp.
2. **Liệt kê đường đi:** ghi những thân lệnh có thể được thực hiện cùng nhau.
3. **Kiểm tra tính khả thi:** loại bỏ tổ hợp điều kiện không thể xảy ra theo miền đầu vào.
4. **Tính chi phí điều kiện:** không mặc định mọi phép kiểm tra đều \(O(1)\).
5. **Tính chi phí thân nhánh:** xác định số vòng lặp, lời gọi hàm, truy cập dữ liệu và cấp phát.
6. **Cộng các khối tuần tự:** mọi khối trên cùng đường đi đều phải được tính.
7. **Lấy cực đại cho bảo đảm xấu nhất:** so sánh chi phí của các đường đi khả thi.
8. **Tính kỳ vọng nếu có phân phối:** dùng xác suất đường đi và chi phí tương ứng.
9. **Xem xét lệnh thoát sớm:** xác định return, break hoặc continue có bỏ qua phần nào.
10. **Rút gọn tiệm cận sau cùng:** chỉ sau khi có biểu thức chi phí đúng mới bỏ hằng số và số hạng bậc thấp.

## 14. Những lỗi thường gặp

- **Coi hai câu lệnh if riêng biệt như if/else.** Cả hai điều kiện có thể đúng và cả hai thân có thể chạy.
- **Cộng chi phí tất cả thân của if/else.** Trong một lần thực thi, chỉ một thân nhánh được chọn.
- **Bỏ qua chi phí điều kiện.** Điều kiện có thể chứa tìm kiếm, duyệt hoặc lời gọi hàm tốn kém.
- **Quên thứ tự của else-if.** Nhánh sau phải trả chi phí đánh giá các điều kiện trước đó là sai.
- **Lấy cực đại của các thân mà quên tiền tố điều kiện.** Đường đi đến nhánh cuối có thể phải kiểm tra nhiều điều kiện.
- **Giả định mọi tổ hợp điều kiện đều khả thi.** Điều kiện đầu vào có thể loại trừ một số đường đi.
- **Quên nhánh nằm trong vòng lặp.** Chi phí của một thân phải được nhân hoặc cộng theo số lần lặp thực tế.
- **Bỏ qua return, break và continue.** Các lệnh này có thể kết thúc sớm hoặc bỏ qua phần mã.
- **Dùng cận xấu nhất để mô tả thời gian trung bình.** Muốn có kỳ vọng phải nêu phân phối hoặc xác suất đường đi.
- **Cho rằng tổng và cực đại luôn khác bậc tiệm cận.** Với số khối cố định và chi phí không âm, tổng có cùng bậc với cực đại, dù số thao tác thực tế khác nhau.

## 15. Tự kiểm tra

### Câu 1

Hai khối A và B chạy nối tiếp, lần lượt có thời gian \(\Theta(n)\) và \(\Theta(n^2)\). Tổng thời gian là bao nhiêu?

**Đáp án:** \(\Theta(n+n^2)=\Theta(n^2)\), vì cả hai khối đều được thực hiện và khối bậc hai chi phối.

### Câu 2

Một cấu trúc if/else có nhánh A tốn \(O(n)\), nhánh B tốn \(O(n^2)\), điều kiện tốn \(O(1)\). Cận xấu nhất là gì?

**Đáp án:** \(O(n^2)\), vì mỗi lần chỉ chạy một nhánh và nhánh B có chi phí lớn hơn.

### Câu 3

Hai câu lệnh if riêng biệt đều có thể đúng. Nếu mỗi thân tốn \(\Theta(n)\), trường hợp cả hai cùng đúng tốn bao nhiêu?

**Đáp án:** \(\Theta(n)+\Theta(n)=\Theta(n)\) theo bậc tiệm cận, nhưng có lượng công việc và hằng số lớn hơn so với chỉ chạy một thân.

### Câu 4

Trong chuỗi else-if, vì sao chi phí đến nhánh thứ ba có thể gồm ba phép kiểm tra điều kiện?

**Đáp án:** Vì để vào nhánh thứ ba, hai điều kiện đầu phải được đánh giá là sai, sau đó điều kiện thứ ba mới được đánh giá. Chi phí đường đi gồm cả ba lần kiểm tra và thân nhánh thứ ba.

### Câu 5

Một vòng lặp có \(n\) lần. Mỗi lần có hai câu lệnh if riêng biệt, mỗi thân có thể tốn \(O(n)\). Cận xấu nhất của toàn bộ vòng lặp là bao nhiêu?

**Đáp án:** Nếu cả hai điều kiện có thể cùng đúng ở mọi lần lặp, mỗi vòng có thể tốn \(O(n)+O(n)=O(n)\); qua \(n\) vòng, tổng là \(O(n^2)\), chưa kể chi phí điều kiện nếu chúng tốn kém hơn.

## Kết luận

Khi phân tích nhánh, điều quan trọng là xác định chính xác những khối lệnh có thể cùng được thực hiện trong một lần chạy. Các khối tuần tự phải cộng chi phí; các thân trong if/else hoặc else-if là những lựa chọn loại trừ nhau, nên cận xấu nhất lấy chi phí của đường đi khả thi lớn nhất và cộng các điều kiện cần kiểm tra trên đường đó. Các câu lệnh if riêng biệt có thể cùng đúng, vì vậy phải tính tất cả thân được kích hoạt. Khi kết hợp nhánh với vòng lặp, lệnh thoát sớm và xác suất đường đi, ta cần đếm đúng công việc trên từng đường thực thi trước khi rút gọn bằng ký pháp tiệm cận.
