# Phân biệt độc lập với xung khắc

## 1. Hai khái niệm trả lời hai câu hỏi khác nhau

Trong xác suất, hai biến cố có thể liên quan với nhau theo nhiều cách. Có hai khái niệm thường dễ bị nhầm lẫn:

- **Độc lập**: việc một biến cố xảy ra không làm thay đổi xác suất xảy ra của biến cố kia.
- **Xung khắc**: hai biến cố không thể cùng xảy ra trong một lần thực hiện phép thử.

Độc lập nói về mức độ ảnh hưởng xác suất giữa các biến cố. Xung khắc nói về khả năng chúng xảy ra đồng thời. Hai ý này khác nhau: hai biến cố độc lập vẫn có thể cùng xảy ra; hai biến cố xung khắc có xác suất dương thường không độc lập.

Phân biệt đúng hai khái niệm giúp lập mô hình xác suất chính xác, tính xác suất của nhiều sự kiện, phân tích thử nghiệm và đánh giá rủi ro trong hệ thống.

## 2. Biến cố và xác suất giao

Một phép thử ngẫu nhiên có không gian mẫu \(\Omega\), gồm tất cả kết quả có thể xảy ra. Một **biến cố** là một tập con của \(\Omega\). Biến cố \(A\) xảy ra khi kết quả của phép thử thuộc \(A\).

Với hai biến cố \(A,B\):

- \(A\cap B\) là biến cố cả \(A\) và \(B\) cùng xảy ra.
- \(A\cup B\) là biến cố có ít nhất một trong hai biến cố xảy ra.
- \(A^c\) là biến cố \(A\) không xảy ra.
- \(P(A)\) là xác suất của \(A\).

Đại lượng \(P(A\cap B)\) đặc biệt quan trọng khi phân biệt độc lập và xung khắc. Nó cho biết xác suất hai biến cố cùng xảy ra.

## 3. Biến cố xung khắc

### 3.1. Định nghĩa

Hai biến cố \(A\) và \(B\) được gọi là **xung khắc** (*mutually exclusive*) nếu chúng không thể xảy ra đồng thời:

\[
A\cap B=\varnothing.
\]

Do không có kết quả nào thuộc cả hai biến cố, ta có

\[
\boxed{P(A\cap B)=0.}
\]

Ví dụ, khi tung một con xúc xắc sáu mặt:

- \(A\): xuất hiện số chẵn, \(A=\{2,4,6\}\).
- \(B\): xuất hiện số lẻ, \(B=\{1,3,5\}\).

Một lần tung không thể cho kết quả vừa chẵn vừa lẻ. Vì vậy \(A\cap B=\varnothing\), hai biến cố xung khắc.

### 3.2. Quy tắc cộng cho hai biến cố xung khắc

Với hai biến cố bất kỳ, quy tắc cộng tổng quát là

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B).
\]

Nếu \(A,B\) xung khắc thì \(P(A\cap B)=0\), nên công thức rút gọn thành

\[
\boxed{P(A\cup B)=P(A)+P(B).}
\]

Trong ví dụ xúc xắc, xác suất ra số chẵn là \(3/6=1/2\), xác suất ra số lẻ cũng là \(1/2\). Hai biến cố xung khắc và hợp của chúng là toàn bộ không gian mẫu:

\[
P(A\cup B)=\frac12+\frac12=1.
\]

### 3.3. Nhiều biến cố xung khắc

Một họ biến cố \(A_1,A_2,\ldots,A_n\) được gọi là **đôi một xung khắc** nếu

\[
A_i\cap A_j=\varnothing\quad\text{với mọi }i\ne j.
\]

Khi đó, xác suất hợp bằng tổng xác suất:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)
=\sum_{i=1}^{n}P(A_i).
\]

Ví dụ, các kết quả cụ thể \(\{1\},\{2\},\ldots,\{6\}\) khi tung xúc xắc là sáu biến cố đôi một xung khắc. Chúng phân hoạch không gian mẫu, nên tổng xác suất bằng 1.

## 4. Biến cố độc lập

### 4.1. Định nghĩa bằng xác suất giao

Hai biến cố \(A\) và \(B\) được gọi là **độc lập** (*independent*) nếu

\[
\boxed{P(A\cap B)=P(A)P(B).}
\]

Nếu biết \(A\) đã xảy ra, xác suất của \(B\) vẫn bằng xác suất ban đầu của \(B\), với điều kiện \(P(A)>0\). Đây là cách diễn giải bằng xác suất có điều kiện:

\[
P(B\mid A)=P(B).
\]

Tương tự, nếu \(P(B)>0\), ta có \(P(A\mid B)=P(A)\). Công thức giao là định nghĩa tổng quát, vẫn dùng được ngay cả khi một biến cố có xác suất bằng 0.

### 4.2. Ví dụ: tung đồng xu hai lần

Tung một đồng xu cân đối hai lần. Không gian mẫu là

\[
\Omega=\{HH,HT,TH,TT\},
\]

trong đó \(H\) là ngửa và \(T\) là sấp. Bốn kết quả có xác suất bằng nhau.

Đặt:

- \(A\): lần tung thứ nhất ra ngửa, \(A=\{HH,HT\}\).
- \(B\): lần tung thứ hai ra ngửa, \(B=\{HH,TH\}\).

Ta có

\[
P(A)=\frac12,\qquad P(B)=\frac12.
\]

Hai biến cố cùng xảy ra khi kết quả là \(HH\), nên

\[
P(A\cap B)=\frac14
=\frac12\cdot\frac12=P(A)P(B).
\]

Vì vậy \(A\) và \(B\) độc lập. Chúng không xung khắc vì \(HH\) thuộc cả hai biến cố.

### 4.3. Ví dụ độc lập trong cùng một phép thử

Độc lập không đòi hỏi hai biến cố phải đến từ hai lần thử khác nhau. Xét một con xúc xắc cân đối với \(\Omega=\{1,2,3,4,5,6\}\), đặt

\[
A=\{1,2,3\},\qquad B=\{1,2,4,5\}.
\]

Khi đó

\[
P(A)=\frac36=\frac12,\qquad
P(B)=\frac46=\frac23.
\]

Giao của hai biến cố là \(A\cap B=\{1,2\}\), do đó

\[
P(A\cap B)=\frac26=\frac13
=\frac12\cdot\frac23.
\]

Hai biến cố độc lập dù được xác định từ cùng một lần tung. Chúng cũng không xung khắc vì có hai kết quả chung.

## 5. Vì sao xung khắc thường không đồng nghĩa với độc lập?

Nếu \(A\) và \(B\) xung khắc thì

\[
P(A\cap B)=0.
\]

Nếu chúng đồng thời độc lập thì phải có

\[
P(A\cap B)=P(A)P(B).
\]

Kết hợp hai điều kiện:

\[
P(A)P(B)=0.
\]

Vì xác suất không âm, điều này chỉ có thể xảy ra khi \(P(A)=0\) hoặc \(P(B)=0\).

Do đó:

- Nếu hai biến cố xung khắc và cả hai đều có xác suất dương, chúng **không độc lập**.
- Nếu một trong hai biến cố có xác suất bằng 0, chúng có thể vừa xung khắc vừa độc lập theo định nghĩa xác suất.

Ví dụ xúc xắc ở phần trước: biến cố ra số chẵn và ra số lẻ xung khắc, mỗi biến cố có xác suất \(1/2\). Nếu độc lập thì xác suất giao phải là \(1/4\), nhưng xác suất giao thực tế bằng 0. Vì thế chúng không độc lập.

Đây là điểm cần nhớ: biết một biến cố xung khắc với biến cố kia đã cho ta biết biến cố kia không xảy ra khi biến cố thứ nhất xảy ra. Với hai biến cố có xác suất dương, thông tin này làm thay đổi xác suất có điều kiện và khiến chúng phụ thuộc.

## 6. Bảng so sánh

| Tiêu chí | Độc lập | Xung khắc |
|---|---|---|
| Ý nghĩa | Việc một biến cố xảy ra không thay đổi xác suất của biến cố kia | Hai biến cố không thể cùng xảy ra |
| Điều kiện | \(P(A\cap B)=P(A)P(B)\) | \(A\cap B=\varnothing\), nên \(P(A\cap B)=0\) |
| Xác suất giao | Có thể dương | Bằng 0 |
| Có thể cùng xảy ra? | Có, nếu xác suất giao dương | Không |
| Quan hệ thường gặp khi cả hai xác suất dương | Có thể độc lập | Không độc lập |
| Quy tắc cộng | Dùng công thức tổng quát | \(P(A\cup B)=P(A)+P(B)\) |

Một cách kiểm tra nhanh là nhìn vào xác suất giao:

- Nếu \(P(A\cap B)=0\), hai biến cố không thể cùng xảy ra (trong mô hình rời rạc thông thường).
- Nếu \(P(A\cap B)=P(A)P(B)\), hai biến cố độc lập.
- Nếu \(P(A\cap B)\) khác cả hai giá trị trên, chúng vừa không độc lập vừa không xung khắc.

## 7. Tính chất suy ra từ độc lập

Nếu \(A\) và \(B\) độc lập, một số quan hệ sau cũng đúng:

### 7.1. Biến cố đối của chúng vẫn độc lập

Từ \(P(A\cap B)=P(A)P(B)\), ta suy ra

\[
P(A^c\cap B)
=P(B)-P(A\cap B)
=P(B)(1-P(A))
=P(A^c)P(B).
\]

Do đó \(A^c\) và \(B\) độc lập. Lập luận tương tự cho \(A\) và \(B^c\), cũng như \(A^c\) và \(B^c\).

Vì vậy, nếu \(A,B\) độc lập thì bốn cặp biến cố tương ứng

\[
(A,B),\quad(A^c,B),\quad(A,B^c),\quad(A^c,B^c)
\]

đều độc lập.

### 7.2. Xác suất của hợp

Với hai biến cố độc lập, thay \(P(A\cap B)=P(A)P(B)\) vào quy tắc cộng:

\[
\boxed{
P(A\cup B)=P(A)+P(B)-P(A)P(B)
}.
\]

Không được cộng trực tiếp \(P(A)+P(B)\) trừ khi hai biến cố xung khắc. Với hai biến cố độc lập có xác suất dương, phần giao thường phải được trừ đi để không đếm hai lần.

### 7.3. Độc lập với xác suất có điều kiện

Nếu \(P(B)>0\), theo định nghĩa xác suất có điều kiện:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)}.
\]

Vì thế

\[
P(A\mid B)=P(A)
\quad\Longleftrightarrow\quad
P(A\cap B)=P(A)P(B).
\]

Đây là cách kiểm tra độc lập bằng lời: sau khi biết \(B\) đã xảy ra, xác suất \(A\) có giữ nguyên hay không?

## 8. Độc lập từng đôi và độc lập đồng thời

Khi có từ ba biến cố trở lên, cần phân biệt **độc lập từng đôi** (*pairwise independence*) với **độc lập đồng thời** (*mutual independence*).

Ba biến cố \(A,B,C\) độc lập từng đôi nếu mỗi cặp đều độc lập:

\[
\begin{aligned}
P(A\cap B)&=P(A)P(B),\\
P(A\cap C)&=P(A)P(C),\\
P(B\cap C)&=P(B)P(C).
\end{aligned}
\]

Chúng độc lập đồng thời nếu ngoài ba điều kiện trên, còn có

\[
P(A\cap B\cap C)=P(A)P(B)P(C).
\]

Với nhiều biến cố, độc lập đồng thời yêu cầu đẳng thức tích đúng cho mọi tập con không rỗng của họ biến cố, không chỉ cho từng cặp.

### Ví dụ: độc lập từng đôi nhưng không độc lập đồng thời

Tung đồng xu cân đối hai lần, không gian mẫu \(\{HH,HT,TH,TT\}\). Đặt:

- \(A\): lần tung thứ nhất là ngửa, \(A=\{HH,HT\}\).
- \(B\): lần tung thứ hai là ngửa, \(B=\{HH,TH\}\).
- \(C\): hai lần tung cho cùng mặt, \(C=\{HH,TT\}\).

Mỗi biến cố có xác suất \(1/2\). Giao của từng cặp đều là \(\{HH\}\), nên

\[
P(A\cap B)=P(A\cap C)=P(B\cap C)=\frac14.
\]

Các tích xác suất của từng cặp cũng bằng \(1/2\cdot1/2=1/4\). Do đó ba biến cố độc lập từng đôi.

Tuy nhiên,

\[
P(A\cap B\cap C)=\frac14
\]

trong khi

\[
P(A)P(B)P(C)=\frac12\cdot\frac12\cdot\frac12=\frac18.
\]

Hai giá trị khác nhau, nên ba biến cố không độc lập đồng thời. Ví dụ này cho thấy kiểm tra từng cặp chưa đủ khi có từ ba biến cố.

## 9. Ứng dụng trong mô hình hóa

### 9.1. Thử nghiệm lặp lại

Khi tung đồng xu nhiều lần, nếu các lần tung không ảnh hưởng nhau và đồng xu giữ nguyên phân phối, các biến cố mô tả kết quả của những lần tung khác nhau thường được mô hình hóa là độc lập. Khi đó xác suất một chuỗi kết quả cụ thể bằng tích xác suất từng lần.

Chẳng hạn, xác suất ba lần tung liên tiếp đều ra ngửa với đồng xu cân đối là

\[
\left(\frac12\right)^3=\frac18.
\]

### 9.2. Độ tin cậy của hệ thống

Giả sử hai thành phần có thể hỏng, với biến cố \(F_1,F_2\) biểu thị mỗi thành phần hỏng. Nếu giả định hai lỗi độc lập, xác suất cả hai cùng hỏng là

\[
P(F_1\cap F_2)=P(F_1)P(F_2).
\]

Giả định này hữu ích khi các thành phần có cơ chế lỗi riêng. Nếu chúng cùng phụ thuộc vào nguồn điện, nhiệt độ hoặc một dịch vụ chung, lỗi có thể phụ thuộc nhau; khi đó nhân hai xác suất riêng sẽ cho kết quả sai.

### 9.3. Các trạng thái loại trừ nhau

Trong một lần chạy chương trình, các trạng thái “kết thúc thành công” và “kết thúc do lỗi” thường xung khắc nếu hệ thống chỉ có đúng một trạng thái kết thúc. Khi đó xác suất chương trình kết thúc ở một trong hai trạng thái bằng tổng hai xác suất.

Ngược lại, hai điều kiện như “yêu cầu đến từ người dùng đã xác thực” và “yêu cầu được gửi trong giờ làm việc” có thể cùng đúng. Không thể coi chúng xung khắc. Muốn biết chúng độc lập hay không, cần xác định phân phối xác suất hoặc kiểm tra xác suất giao.

## 10. Quy trình xác định độc lập hay xung khắc

Khi gặp hai biến cố \(A,B\), hãy làm theo trình tự:

1. Xác định không gian mẫu và mô tả chính xác \(A,B\).
2. Tìm giao \(A\cap B\): nếu không có kết quả chung thì hai biến cố xung khắc.
3. Tính \(P(A)\), \(P(B)\) và \(P(A\cap B)\).
4. So sánh \(P(A\cap B)\) với \(P(A)P(B)\): bằng nhau thì độc lập; khác nhau thì phụ thuộc.
5. Nếu cần, dùng xác suất có điều kiện \(P(A\mid B)\) để diễn giải việc biết \(B\) xảy ra có làm thay đổi xác suất \(A\) hay không.
6. Với từ ba biến cố trở lên, kiểm tra các giao của mọi tập con nếu cần kết luận độc lập đồng thời.

Không nên kết luận độc lập chỉ vì hai biến cố mô tả hai hoạt động khác nhau, hoặc kết luận xung khắc chỉ vì hai biến cố có tên gọi đối lập. Cần dựa trên không gian mẫu và các xác suất thực tế của mô hình.

## 11. Bài tập tự kiểm tra

**Bài 1.** Tung một con xúc xắc. \(A\) là biến cố ra số chẵn, \(B\) là biến cố ra số lẻ. Hai biến cố độc lập hay xung khắc?

Ta có \(A\cap B=\varnothing\), nên chúng xung khắc. Mặt khác \(P(A)=P(B)=1/2\), nên tích xác suất bằng \(1/4\), còn xác suất giao bằng 0. Vì vậy chúng không độc lập.

**Bài 2.** Tung đồng xu cân đối hai lần. \(A\) là lần thứ nhất ra ngửa, \(B\) là lần thứ hai ra ngửa. Hai biến cố có độc lập không?

Ta có \(P(A)=P(B)=1/2\) và \(P(A\cap B)=1/4\). Vì \(1/4=(1/2)(1/2)\), hai biến cố độc lập. Chúng không xung khắc vì kết quả \(HH\) làm cả hai cùng xảy ra.

**Bài 3.** Hai biến cố xung khắc có xác suất lần lượt là 0,3 và 0,4. Chúng có độc lập không?

Vì xung khắc nên xác suất giao bằng 0. Nếu độc lập, xác suất giao phải là \(0,3\cdot0,4=0,12\). Hai giá trị không bằng nhau, do đó chúng không độc lập.

**Bài 4.** Hai biến cố độc lập có xác suất lần lượt là 0,2 và 0,5. Tính xác suất ít nhất một biến cố xảy ra.

Áp dụng công thức hợp của hai biến cố độc lập:

\[
P(A\cup B)=0,2+0,5-(0,2)(0,5)=0,6.
\]

**Bài 5.** Ba biến cố độc lập từng đôi có chắc chắn độc lập đồng thời không?

Không. Ví dụ ba biến cố \(A,B,C\) được xây dựng từ hai lần tung đồng xu ở phần 8 độc lập từng đôi, nhưng xác suất giao cả ba bằng \(1/4\), khác tích xác suất \(1/8\). Cần kiểm tra thêm giao của cả ba và, với nhiều biến cố hơn, mọi tập con.

Những bài tập này giúp kiểm tra ba thao tác cốt lõi: xác định giao, so sánh xác suất giao với tích xác suất và phân biệt độc lập từng đôi với độc lập đồng thời.
