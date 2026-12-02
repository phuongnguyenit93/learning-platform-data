# Chứng minh tồn tại không mang tính xây dựng

Một phát biểu tồn tại khẳng định rằng có ít nhất một đối tượng thỏa những điều kiện đã nêu. Có những chứng minh đưa ra ngay đối tượng đó hoặc một quy trình tạo ra nó. Cũng có những chứng minh chỉ ra rằng đối tượng bắt buộc phải tồn tại, thông qua mâu thuẫn, đếm, lấy trung bình hoặc một định lý tổng quát, mà không xác định cụ thể nhân chứng.

Ví dụ, nếu gán mã cho nhiều đối tượng hơn số mã có sẵn, chắc chắn có hai đối tượng nhận cùng mã. Lập luận về số lượng chứng minh sự tồn tại của một cặp trùng mã, nhưng chưa cho biết đó là cặp nào trong một tập dữ liệu thực tế.

Trong chương **Phương pháp chứng minh**, việc hiểu kiểu lập luận này giúp phân biệt các câu hỏi: đối tượng có tồn tại không, có thể tìm nó bằng cách nào và cần bao nhiêu công việc để tìm. Sự phân biệt đó có vai trò trực tiếp trong toán rời rạc, mô hình hóa dữ liệu và phân tích thuật toán.

## 1. Phát biểu tồn tại và nhân chứng

Một phát biểu tồn tại thường có dạng:

\[
\exists x\in D,\ P(x).
\]

Trong đó \(D\) là miền, \(P(x)\) là tính chất cần thỏa. Một đối tượng \(a\in D\) với \(P(a)\) đúng được gọi là **nhân chứng** cho phát biểu.

Ví dụ:

\[
\exists n\in\mathbb Z,\ n>100.
\]

Chọn \(n=101\) là cách chứng minh xây dựng trực tiếp: có một nhân chứng cụ thể và có thể kiểm tra ngay các điều kiện.

Với phát biểu có tham số:

\[
\forall n\in\mathbb Z,\exists m\in\mathbb Z,\ m>n,
\]

quy tắc \(m=n+1\) tạo nhân chứng từ dữ kiện đầu vào \(n\).

Một chứng minh tồn tại không mang tính xây dựng có thể hoàn thành kết luận \(\exists x\,P(x)\) mà chưa cung cấp nhân chứng hoặc quy trình tìm nhân chứng theo cách đó.

### Hai mức độ cần phân biệt

Trong cách trình bày toán học thông thường, một lập luận có thể được gọi là không xây dựng khi nó không chỉ ra đối tượng tồn tại là đối tượng nào. Trong logic xây dựng, yêu cầu còn chặt hơn: một chứng minh tồn tại phải mang thông tin đủ để tạo nhân chứng theo nghĩa hình thức của hệ logic đó.

Bài này sử dụng logic cổ điển và tập trung vào thông tin mà lập luận cung cấp. Một lập luận hữu hạn bằng đếm có thể không chỉ ra nhân chứng trong cách trình bày, trong khi bài toán vẫn có một thuật toán tìm nhân chứng bằng duyệt. Vì thế, không được suy từ “chứng minh chưa xây dựng đối tượng” sang “không có cách xây dựng đối tượng”.

## 2. Khuôn phản chứng cho một kết luận tồn tại

Muốn chứng minh:

\[
\exists x\in D,\ P(x),
\]

ta có thể giả sử ngược lại:

\[
\neg\exists x\in D,\ P(x)
\equiv
\forall x\in D,\ \neg P(x).
\]

Nếu giả sử “không có đối tượng nào thỏa \(P\)” dẫn đến mâu thuẫn, logic cổ điển cho phép kết luận có ít nhất một đối tượng thỏa \(P\).

Khuôn lập luận là:

\[
\begin{array}{l}
\text{Giả sử mọi đối tượng trong }D\text{ đều không thỏa }P.\\
\text{Suy ra điều không thể xảy ra.}\\
\text{Vậy tồn tại đối tượng trong }D\text{ thỏa }P.
\end{array}
\]

Mâu thuẫn bảo đảm sự tồn tại, nhưng những bước đã viết chưa nhất thiết cho biết chọn phần tử nào của \(D\).

Nếu \(D\) rỗng, phát biểu tồn tại sai. Một chứng minh đúng không thể bỏ qua điều này bằng cách gọi một “đối tượng cần tìm” từ miền rỗng; hoặc giả thiết đã phải bảo đảm điều kiện phù hợp, hoặc lập luận phải tự tạo ra được sự bảo đảm đó.

## 3. Ví dụ 1: Va chạm trong một không gian mã hữu hạn

Giả sử:

- \(D\) là một tập hữu hạn có \(N\) đối tượng.
- \(C\) là tập có \(K\) mã, với \(K\ge1\).
- \(h:D\rightarrow C\) gán đúng một mã cho mỗi đối tượng.
- \(N>K\).

**Mệnh đề.** Tồn tại \(x,y\in D\) sao cho:

\[
x\ne y\quad\land\quad h(x)=h(y).
\]

**Chứng minh.** Giả sử không có cặp như vậy. Khi đó hai đối tượng khác nhau luôn nhận mã khác nhau, nên mỗi mã trong \(C\) được dùng cho nhiều nhất một đối tượng. Vì chỉ có \(K\) mã, nhiều nhất \(K\) đối tượng có thể được gán mã khác nhau.

Nhưng toàn bộ \(N\) đối tượng đều được gán mã và \(N>K\), mâu thuẫn. Do đó có ít nhất hai đối tượng khác nhau nhận cùng mã. \(\square\)

Đây là một ứng dụng của nguyên lý Dirichlet. Chứng minh không cần biết từng giá trị của \(h\), nên cũng không nêu được cặp va chạm cụ thể chỉ từ dữ kiện số lượng.

### Liên hệ với hàm băm

Một hàm trả về chuỗi bit cố định độ dài \(b\) có nhiều nhất \(2^b\) đầu ra. Nếu miền đầu vào có nhiều hơn \(2^b\) phần tử, chắc chắn có hai đầu vào khác nhau có cùng đầu ra.

Kết luận này không nói rằng ta đã có một cách tìm va chạm nhanh. Nó cũng không nói rằng bất kỳ tập nhỏ nào được chọn ra đều chứa va chạm. Điều được bảo đảm là có va chạm trong một miền có số lượng đầu vào vượt số đầu ra, dưới giả thiết hàm được xác định trên toàn miền đó.

Nếu nhận được một tập dữ liệu hữu hạn cụ thể, có thể tính mã của các phần tử rồi tìm giá trị trùng. Đó là một bước thiết kế thuật toán bổ sung dựa trên khả năng truy cập dữ liệu và tính được hàm \(h\).

## 4. Ví dụ 2: Hai đỉnh có cùng bậc trong một đồ thị

Xét đồ thị đơn vô hướng có \(n\ge2\) đỉnh. “Đơn” nghĩa là không có cạnh nối một đỉnh với chính nó và không có nhiều cạnh trùng giữa cùng một cặp đỉnh. Bậc của một đỉnh là số cạnh nối với đỉnh đó.

**Mệnh đề.** Có hai đỉnh khác nhau có cùng bậc.

Mỗi bậc là một số nguyên thuộc:

\[
\{0,1,\ldots,n-1\}.
\]

Ban đầu có \(n\) đỉnh và \(n\) giá trị bậc có thể có, nên chỉ áp dụng nguyên lý Dirichlet ở bước này là chưa đủ. Cần nhận ra thêm một ràng buộc.

### Trường hợp 1: Có đỉnh bậc 0

Đỉnh này không nối với bất kỳ đỉnh nào. Vì vậy không thể có đỉnh bậc \(n-1\), bởi một đỉnh như thế phải nối với mọi đỉnh còn lại, bao gồm đỉnh bậc 0.

Các bậc chỉ có thể thuộc:

\[
\{0,1,\ldots,n-2\},
\]

gồm \(n-1\) giá trị. Có \(n\) đỉnh nhận \(n-1\) giá trị bậc, nên hai đỉnh có cùng bậc.

### Trường hợp 2: Không có đỉnh bậc 0

Các bậc chỉ thuộc:

\[
\{1,2,\ldots,n-1\},
\]

cũng gồm \(n-1\) giá trị. Nguyên lý Dirichlet tiếp tục cho hai đỉnh khác nhau có cùng bậc.

Hai trường hợp bao phủ mọi đồ thị đang xét, nên mệnh đề được chứng minh. \(\square\)

Lập luận này bảo đảm một cặp đỉnh tồn tại trong mọi đồ thị thuộc phạm vi, nhưng chưa chọn cặp đỉnh khi đồ thị chưa được cung cấp cụ thể. Với dữ liệu cụ thể, ta có thể tính bậc rồi nhóm các đỉnh theo bậc để tìm cặp.

Giả thiết về đồ thị là cần thiết cho cách đếm: nếu cho phép khuyên hoặc nhiều cạnh trùng, giới hạn bậc và quan hệ giữa bậc 0 với bậc \(n-1\) phải được xem xét lại.

## 5. Ví dụ 3: Hai số vô tỉ có lũy thừa hữu tỉ

**Mệnh đề.** Tồn tại hai số thực dương vô tỉ \(a,b\) sao cho \(a^b\) hữu tỉ.

Ta dùng kết quả \(\sqrt2\) vô tỉ và các quy tắc lũy thừa thực với cơ số dương.

Đặt:

\[
\alpha=(\sqrt2)^{\sqrt2}.
\]

Trong logic cổ điển, \(\alpha\) hoặc hữu tỉ hoặc vô tỉ.

**Trường hợp 1: \(\alpha\) hữu tỉ.** Chọn:

\[
a=\sqrt2,\qquad b=\sqrt2.
\]

Cả hai dương và vô tỉ, còn \(a^b=\alpha\) hữu tỉ theo điều kiện trường hợp.

**Trường hợp 2: \(\alpha\) vô tỉ.** Chọn:

\[
a=\alpha,\qquad b=\sqrt2.
\]

Cả hai dương và vô tỉ. Khi đó:

\[
\begin{aligned}
a^b
&=\left((\sqrt2)^{\sqrt2}\right)^{\sqrt2}\\
&=(\sqrt2)^{\sqrt2\cdot\sqrt2}\\
&=(\sqrt2)^2\\
&=2,
\end{aligned}
\]

nên \(a^b\) hữu tỉ.

Trong cả hai trường hợp, có một cặp thỏa yêu cầu. Vậy cặp đó tồn tại. \(\square\)

### Thông tin nào đã được cung cấp?

Chứng minh đưa ra hai cách chọn có điều kiện nhưng không quyết định trong chính lập luận này \(\alpha\) thuộc trường hợp nào. Vì vậy nó chưa chỉ định một cặp duy nhất mà người đọc có thể xác nhận bằng những dữ kiện đã dùng, độc lập với phép phân trường hợp.

Không được suy ra rằng tính hữu tỉ của \(\alpha\) là điều không ai biết hoặc không thể xác định. Chứng minh chỉ cho thấy **không cần xác định điều đó để thiết lập kết luận tồn tại đang xét**.

Nếu coi phần chia trường hợp là một chương trình, cần thêm một cách quyết định điều kiện “\(\alpha\) hữu tỉ hay không”. Phép chia logic theo hai khả năng không tự cung cấp một thủ tục quyết định khả năng nào đang xảy ra.

## 6. Tồn tại nhờ giá trị trung bình

Một nguyên tắc đơn giản thường tạo ra chứng minh tồn tại mà chưa nêu vị trí của nhân chứng.

Cho các số thực \(x_1,\ldots,x_m\), với \(m\ge1\), có trung bình:

\[
\mu=\frac{x_1+\cdots+x_m}{m}.
\]

Khi đó tồn tại ít nhất một \(i\) sao cho:

\[
x_i\ge\mu.
\]

**Chứng minh.** Nếu mọi \(x_i<\mu\), cộng các bất đẳng thức rồi chia cho \(m>0\), ta được trung bình nhỏ hơn \(\mu\), trái với định nghĩa. Vậy có ít nhất một phần tử lớn hơn hoặc bằng trung bình. \(\square\)

Tương tự, có ít nhất một phần tử nhỏ hơn hoặc bằng trung bình.

Nguyên tắc này không đòi hỏi biết chỉ số nào đạt điều kiện. Khi các \(x_i\) là điểm số của nhiều cấu hình, chỉ cần tính hoặc chặn được trung bình có thể bảo đảm tồn tại một cấu hình tốt.

Lưu ý dấu bằng: nếu mọi \(x_i=\mu\), không phần tử nào lớn hơn nghiêm ngặt \(\mu\). Vì vậy kết luận chung là \(\ge\mu\), không phải \(>\mu\).

## 7. Ví dụ 4: Một cách chia đồ thị giữ được ít nhất nửa số cạnh

Cho đồ thị đơn vô hướng hữu hạn có \(m\) cạnh. Ta muốn chia các đỉnh thành hai nhóm sao cho nhiều cạnh có hai đầu ở hai nhóm khác nhau. Cho phép một nhóm rỗng.

**Mệnh đề.** Tồn tại một cách chia có ít nhất \(m/2\) cạnh nối giữa hai nhóm.

### 7.1. Xét toàn bộ các cách chia bằng một phép chọn ngẫu nhiên

Gán độc lập mỗi đỉnh vào nhóm A hoặc B, mỗi nhóm có xác suất \(1/2\). Mọi cách gán nhãn A/B cho các đỉnh đều có cùng xác suất.

Với một cạnh cố định \(e\), hai đầu mút có bốn tổ hợp nhãn đồng khả năng:

\[
(A,A),\ (A,B),\ (B,A),\ (B,B).
\]

Hai tổ hợp làm cạnh nối giữa hai nhóm, nên xác suất cạnh được tính là \(1/2\).

Đặt \(I_e=1\) nếu cạnh \(e\) nối hai nhóm, và \(I_e=0\) nếu không. Tổng số cạnh nối hai nhóm là:

\[
X=\sum_{e}I_e.
\]

Giá trị trung bình, hay kỳ vọng, của \(I_e\) là \(1/2\). Do trung bình của tổng bằng tổng các trung bình:

\[
\mathbb E[X]=\sum_e\mathbb E[I_e]=\frac m2.
\]

Tính chất này không yêu cầu các biến \(I_e\) độc lập với nhau; các cạnh có chung đỉnh có thể tạo ra các quan hệ phụ thuộc.

### 7.2. Từ trung bình suy ra tồn tại

Nếu mọi cách chia đều có ít hơn \(m/2\) cạnh nối hai nhóm, trung bình trên tất cả các cách chia cũng phải nhỏ hơn \(m/2\). Điều này trái với kết quả vừa tính.

Vậy có ít nhất một cách chia với \(X\ge m/2\). Vì \(X\) nguyên, thực ra có thể kết luận:

\[
X\ge\left\lceil\frac m2\right\rceil.
\]

Nếu \(m=0\), mọi cách chia đều đáp ứng kết luận. \(\square\)

### 7.3. Đây là bảo đảm tồn tại nào?

Lập luận ngẫu nhiên ở trên chứng minh có một cách chia đủ tốt. Nó không khẳng định mọi lần gán ngẫu nhiên đều thành công, cũng chưa tính xác suất một lần gán đạt ngưỡng hoặc số lần thử cần thiết.

Nó cũng không khẳng định cách chia đó là tốt nhất có thể. Mục tiêu được chứng minh chỉ là có một cách chia đạt ít nhất một nửa số cạnh.

Cách dùng lựa chọn ngẫu nhiên để chứng minh một đối tượng tồn tại là ý tưởng cơ bản của **phương pháp xác suất**. Trong ví dụ hữu hạn này, kỳ vọng chỉ là trung bình có trọng số trên các cách gán; xác suất đóng vai trò công cụ lập luận, không bắt buộc thuật toán cuối phải sử dụng ngẫu nhiên.

## 8. Tồn tại nhờ một định lý tổng quát

Không phải mọi chứng minh không chỉ ra nhân chứng đều có hình thức phản chứng rõ ràng trong bài viết. Ta có thể áp dụng một định lý tồn tại đã được chứng minh.

Xét:

\[
f(x)=x^5+x-1.
\]

Ta có:

\[
f(0)=-1<0,\qquad f(1)=1>0.
\]

Vì \(f\) là đa thức nên liên tục trên \([0,1]\). Theo định lý giá trị trung gian, tồn tại \(c\in(0,1)\) sao cho:

\[
f(c)=0.
\]

Các nghĩa vụ ở đây là:

- Kiểm tra tính liên tục trên đoạn cần dùng.
- Kiểm tra dấu ở hai đầu mút.
- Viện dẫn đúng kết luận của định lý.

Lập luận chưa đưa ra giá trị chính xác của \(c\). Nó cũng chưa chứng minh nghiệm duy nhất, bởi kết luận tồn tại không bao gồm duy nhất.

### Có thể phát triển thêm thành một quy trình xấp xỉ

Với đa thức cụ thể này, có thể chia đôi đoạn để giữ một đoạn có hai đầu trái dấu. Nếu một trung điểm cho giá trị 0, ta đã tìm được nghiệm; nếu không, chọn nửa đoạn còn đổi dấu.

Sau \(k\) lần chia đôi không gặp nghiệm chính xác, độ dài đoạn còn lại là \(2^{-k}\). Nghiệm vẫn nằm trong đoạn đó, nên trung điểm cho một chặn sai số theo độ dài đoạn.

Đó là thông tin thuật toán bổ sung dựa trên tính chất cụ thể của hàm. Việc tính gần đúng một số thực đến sai số yêu cầu cũng cần được phân biệt với việc biểu diễn chính xác số thực ấy. Khi triển khai bằng số máy, còn phải xử lý độ chính xác số học theo đặc tả của chương trình.

## 9. Tồn tại, tìm kiếm và hiệu quả là các nghĩa vụ khác nhau

| Câu hỏi | Điều phải được cung cấp |
|---|---|
| Có đối tượng thỏa tính chất không? | Một chứng minh tồn tại |
| Làm sao tạo hoặc tìm đối tượng? | Một quy trình cùng lập luận đúng đắn |
| Quy trình có kết thúc không? | Một bảo đảm kết thúc trên miền đầu vào |
| Tìm nhanh đến mức nào? | Phân tích thời gian hoặc tài nguyên theo mô hình |
| Kết quả có chính xác theo yêu cầu không? | Biểu diễn và kiểm tra phù hợp với đặc tả |

Với một miền hữu hạn được liệt kê được và một tính chất kiểm tra được bằng thủ tục kết thúc, chứng minh tồn tại có thể kết hợp với duyệt toàn bộ:

```text
Với từng ứng viên trong miền hữu hạn:
    Nếu ứng viên thỏa tính chất:
        Trả về ứng viên đó
```

Nếu miền được duyệt đầy đủ và tính chất kiểm tra đúng, sự tồn tại bảo đảm có ứng viên được trả về. Nhưng số ứng viên có thể rất lớn; cách tìm này chưa bảo đảm hiệu quả.

Với miền vô hạn, cần thêm điều kiện để biến ý tưởng tìm kiếm thành thuật toán. Chẳng hạn, nếu có một cách liệt kê bao phủ miền và một phép kiểm tra từng ứng viên luôn kết thúc, thì sự tồn tại của một ứng viên xuất hiện ở một vị trí hữu hạn sẽ bảo đảm phép duyệt tuần tự tìm được nó. Nếu những điều kiện đó chưa có, không được tự suy ra một chương trình từ ký hiệu \(\exists\).

Một đối tượng toán học như số thực còn đặt ra câu hỏi biểu diễn. Việc nói “trả về số thực \(c\)” cần được làm rõ là trả công thức chính xác, một biểu diễn cho phép tính đến mọi độ chính xác, hay một xấp xỉ với sai số hữu hạn.

## 10. Những điều không được suy ra từ chứng minh tồn tại

### 10.1. Không tự suy ra tính duy nhất

Từ \(\exists x\,P(x)\) không thể kết luận có đúng một \(x\). Trong ví dụ va chạm mã, có thể có rất nhiều cặp va chạm.

### 10.2. Không tự chọn một đối tượng tùy tiện

Biết có người trong phòng cao hơn 1,8 m không cho phép chọn một người bất kỳ rồi khẳng định người đó cao hơn 1,8 m. Muốn gọi tên nhân chứng, cần chọn một người thực sự thỏa tính chất hoặc dùng một quy tắc chọn có căn cứ.

Trong lập luận lý thuyết, có thể viết “chọn một \(a\) thỏa \(P\), tồn tại theo định lý vừa chứng minh”. Đây là cách dùng một kết quả tồn tại trong chứng minh, nhưng chưa nhất thiết là một thao tác mà chương trình có thể thực hiện.

### 10.3. Không tự suy ra cách tìm nhanh

Sự tồn tại của một cấu hình tốt trong một tập có rất nhiều cấu hình không tự cung cấp một quy trình nhanh để tìm. Cần phân tích thuật toán cụ thể.

### 10.4. Không tự suy ra một lần chọn ngẫu nhiên chắc chắn thành công

Kỳ vọng đạt một ngưỡng bảo đảm có ít nhất một kết quả đạt ngưỡng trong không gian hữu hạn đang xét. Nó không bảo đảm mọi mẫu ngẫu nhiên đạt ngưỡng.

### 10.5. Không tự suy ra bài toán không thể xây dựng

Một chứng minh không đưa nhân chứng có thể đi kèm một thuật toán rất đơn giản mà tác giả chưa trình bày. Chứng minh không xây dựng là mô tả về lập luận đã có; một kết luận bất khả tính toán cần những lý do riêng.

## 11. Kiểm tra một lập luận tồn tại

Khi viết hoặc đọc một chứng minh kiểu này, cần làm rõ:

1. **Đối tượng cần tồn tại là gì?** Một phần tử, một cặp khác nhau, một hàm hay một cấu hình?
2. **Miền và điều kiện là gì?** Các giới hạn hữu hạn, tính liên tục, số lượng hoặc kiểu cấu trúc có được nêu đủ không?
3. **Nguyên tắc nào tạo bảo đảm tồn tại?** Mâu thuẫn, nguyên lý Dirichlet, trung bình, xác suất hay định lý tổng quát?
4. **Điểm suy luận quyết định có đúng không?** Số lượng có thực sự vượt số ô, trung bình có được tính đúng, giả thiết định lý có được đáp ứng không?
5. **Nhân chứng đã được chỉ ra đến mức nào?** Cụ thể, có điều kiện, có thể tìm bằng duyệt hay mới được bảo đảm về mặt tồn tại?
6. **Kết luận có bị nói quá không?** Có vô tình thêm tính duy nhất, tính tối ưu hoặc hiệu quả thuật toán chưa được chứng minh không?

Bảng kiểm này giúp giữ ranh giới giữa điều đã biết và phần công việc còn lại khi chuyển một định lý thành chương trình.

## 12. Bài tập có lời giải

### Bài 1: Va chạm mã

Có 101 đối tượng được gán vào 100 mã. Một người kết luận “đối tượng thứ nhất và thứ hai có cùng mã”. Kết luận có theo nguyên lý Dirichlet không?

**Lời giải:** Không. Nguyên lý bảo đảm có một cặp đối tượng khác nhau trùng mã, nhưng chưa xác định cặp cụ thể. Hai đối tượng đầu có thể nhận mã khác nhau, còn va chạm nằm ở các vị trí khác.

### Bài 2: Trung bình

Mười số thực có tổng bằng 70. Chứng minh có ít nhất một số lớn hơn hoặc bằng 7.

**Lời giải:** Nếu cả mười số đều nhỏ hơn 7, tổng nhỏ hơn 70, mâu thuẫn. Vậy có ít nhất một số đạt hoặc vượt 7. Không thể luôn kết luận có số lớn hơn nghiêm ngặt 7, vì có thể cả mười số đều bằng 7.

### Bài 3: Phủ định để phản chứng

Muốn chứng minh có một người dùng có quyền truy cập mọi tài nguyên, phải giả sử điều gì khi phản chứng?

**Lời giải:** Nếu \(U\) là tập người dùng, \(R\) là tập tài nguyên và \(A(u,r)\) là quan hệ truy cập, mục tiêu là:

\[
\exists u\in U,\forall r\in R,\ A(u,r).
\]

Phủ định là:

\[
\forall u\in U,\exists r\in R,\ \neg A(u,r).
\]

Tài nguyên mà một người không truy cập được có thể khác tài nguyên của người khác. Không được đảo thành việc có một tài nguyên chung mà mọi người đều không truy cập được.

### Bài 4: Thuật toán từ miền hữu hạn

Biết có ít nhất một cấu hình hợp lệ trong một tập hữu hạn. Để duyệt toàn bộ trở thành cách tìm đúng, còn cần điều gì?

**Lời giải:** Cần có cách liệt kê đầy đủ các cấu hình, một phép kiểm tra tính hợp lệ đúng và kết thúc cho từng cấu hình, cùng cơ chế trả về cấu hình khi kiểm tra thành công. Tồn tại bảo đảm phép duyệt đầy đủ sẽ gặp kết quả, nhưng chưa bảo đảm số bước nhỏ.

### Bài 5: Phương pháp xác suất

Biết trung bình số cạnh qua một cách chia đồ thị là \(m/2\). Có thể kết luận mọi cách chia đều có ít nhất \(m/2\) cạnh qua không?

**Lời giải:** Không. Kết luận đúng là có ít nhất một cách chia đạt hoặc vượt trung bình. Một số cách chia có thể thấp hơn trung bình; những cách khác bù lại bằng giá trị cao hơn.

### Bài 6: Áp dụng định lý tồn tại

Từ tính liên tục của \(f\) trên \([a,b]\), có thể luôn kết luận tồn tại nghiệm của \(f(x)=0\) trong đoạn không?

**Lời giải:** Không. Cần thêm điều kiện phù hợp, chẳng hạn hai đầu mút có giá trị trái dấu hoặc một đầu mút bằng 0. Hàm hằng \(f(x)=1\) liên tục nhưng không có nghiệm. Tính liên tục một mình chưa bảo đảm có giá trị 0.

## 13. Ý nghĩa đối với việc thiết kế chương trình

Chứng minh tồn tại xác lập rằng yêu cầu có ít nhất một đối tượng đáp ứng trong mô hình đã nêu. Đây là một kết quả có giá trị ngay cả khi chưa có cách tìm cụ thể: nó có thể bảo đảm dữ liệu có va chạm, một cấu trúc có tính chất lặp lại hoặc một không gian phương án chứa nghiệm đủ tốt.

Để đưa kết quả vào phần mềm, cần tiếp tục xác định cách biểu diễn nhân chứng, cách tìm, cách kiểm tra và chi phí thực hiện. Viết rõ những nghĩa vụ đó giúp dùng đúng sức mạnh của định lý tồn tại và biết chính xác phần nào còn cần một thuật toán.