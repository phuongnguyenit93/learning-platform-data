# Chứng minh bằng chia trường hợp

Một lập luận tổng quát đôi khi trở nên đơn giản hơn khi tách đối tượng thành một số tình huống và xử lý từng tình huống riêng. Chẳng hạn, biểu thức chứa giá trị tuyệt đối thường cần xét dấu; tính chia hết thường thuận lợi khi xét chẵn lẻ hoặc số dư; một chương trình có nhiều nhánh cần được kiểm tra theo các điều kiện đi vào từng nhánh.

Chứng minh bằng chia trường hợp chỉ hoàn chỉnh khi **mọi đối tượng trong phạm vi đều thuộc ít nhất một trường hợp**, và **cùng kết luận cần chứng minh được thiết lập trong từng trường hợp**.

Trong chương **Phương pháp chứng minh**, kỹ năng này giúp tổ chức lập luận toán học và kiểm tra tính đúng đắn của chương trình. Nó cũng rèn thói quen tìm trường hợp biên, vốn thường là nơi một đặc tả hoặc thuật toán còn thiếu sót.

## 1. Khuôn logic của phương pháp

Giả sử cần chứng minh \(Q\) dưới giả thiết chung \(G\). Ta chọn các điều kiện trường hợp \(C_1,C_2,\ldots,C_k\).

Có hai nhóm nghĩa vụ:

\[
G\rightarrow(C_1\lor C_2\lor\cdots\lor C_k),
\]

và, với từng \(i\):

\[
G\land C_i\rightarrow Q.
\]

Nghĩa vụ đầu bảo đảm **bao phủ**: khi giả thiết chung đúng, ít nhất một trường hợp phải xảy ra. Những nghĩa vụ còn lại bảo đảm **kết luận trong từng nhánh**.

Từ đó, bất kể đối tượng rơi vào trường hợp nào, ta đều suy ra \(Q\).

Với hai trường hợp, khuôn ngắn gọn là:

\[
(P\lor R),\qquad(P\rightarrow Q),\qquad(R\rightarrow Q)
\quad\Longrightarrow\quad Q.
\]

Trong logic cổ điển, một cách chia luôn bao phủ là \(P\) và \(\neg P\). Tuy nhiên, cách chia có ích nhất thường là cách làm cấu trúc của bài toán trở nên rõ ràng.

## 2. Đầy đủ không đồng nghĩa với rời nhau

Các trường hợp **không bắt buộc rời nhau**. Nếu một đối tượng thuộc hai trường hợp và cả hai nhánh đều suy ra cùng kết luận, lập luận vẫn hợp lệ.

Trên miền số thực:

- \(x<0\) và \(x\ge0\) bao phủ toàn miền, đồng thời rời nhau.
- \(x\le0\) và \(x\ge0\) bao phủ toàn miền, nhưng cùng chứa \(0\).
- \(x<0\) và \(x>0\) không bao phủ toàn miền vì thiếu \(0\).

Điều bắt buộc là không bỏ sót đối tượng nào thỏa giả thiết chung. Tính rời nhau thường làm lời giải gọn hơn vì tránh lặp công việc, nhưng không phải điều kiện logic để kết luận.

Nếu muốn gọi các trường hợp là một **phân hoạch** của miền, khi đó mới cần chúng đôi một rời nhau, khác rỗng và hợp lại đúng bằng miền. Một chứng minh bằng chia trường hợp có thể chỉ sử dụng một họ bao phủ mà không phải phân hoạch.

## 3. Chọn trường hợp từ đâu?

### 3.1. Từ miền và dấu của đại lượng

Với số thực, các cách chia thường gặp là:

\[
x<0,\quad x=0,\quad x>0,
\]

hoặc:

\[
x\ge0,\quad x<0.
\]

Cách chia theo dấu hữu ích khi:

- Bỏ dấu giá trị tuyệt đối.
- Nhân hoặc chia bất đẳng thức với một biểu thức có dấu chưa biết.
- Kiểm tra miền xác định của biểu thức.

Không cần tách thành ba trường hợp nếu số 0 có thể xử lý chung với một phía. Tuy nhiên, nếu một nhánh có phép chia cho \(x\), phải xử lý khả năng \(x=0\) trước hoặc chứng minh nó không thể xảy ra.

### 3.2. Từ tính chẵn lẻ

Mỗi số nguyên thuộc một trong hai dạng:

\[
n=2k\quad\text{hoặc}\quad n=2k+1,
\qquad k\in\mathbb Z.
\]

Đây là cách chia đầy đủ cho số nguyên, kể cả số âm và số 0. Chẳng hạn, \(-3=2(-2)+1\) thuộc trường hợp lẻ.

Khi xét đồng thời hai số nguyên \(a,b\), có thể cần bốn tổ hợp: chẵn–chẵn, chẵn–lẻ, lẻ–chẵn và lẻ–lẻ. Không nên chỉ xét “cả hai chẵn” hoặc “cả hai lẻ” nếu đề không loại trừ hai trường hợp còn lại.

### 3.3. Từ số dư khi chia cho m

Với \(m\) là số nguyên dương cố định, định lý chia có dư cho biết mỗi \(n\in\mathbb Z\) có dạng:

\[
n=mk+r,
\qquad k\in\mathbb Z,
\qquad 0\le r<m.
\]

Do đó có thể chia thành \(m\) trường hợp theo \(r=0,1,\ldots,m-1\).

Ví dụ, khi chia cho 3:

\[
n=3k,\qquad n=3k+1,\qquad n=3k+2.
\]

Với số âm, vẫn dùng số dư không âm theo định lý này. Chẳng hạn, \(-1=3(-1)+2\). Không nên nhầm quy ước toán học đó với hành vi của toán tử lấy dư trong mọi ngôn ngữ lập trình.

### 3.4. Từ định nghĩa từng phần hoặc điều kiện nhánh

Nếu một hàm được định nghĩa khác nhau ở các miền, cách chia tự nhiên thường là các miền đó. Nếu đang chứng minh chương trình, điều kiện của `if`, `else if`, `else` cung cấp những trường hợp cần kiểm tra.

Tuy nhiên, điều kiện thực sự của một nhánh `else if` còn bao gồm việc các điều kiện trước đó đều sai. Bỏ thông tin này có thể làm việc kiểm tra sai hoặc khó hơn cần thiết.

## 4. Ví dụ 1: Bình phương số nguyên có số dư 0 hoặc 1 khi chia cho 4

**Mệnh đề.** Với mọi \(n\in\mathbb Z\), \(n^2\) có số dư 0 hoặc 1 khi chia cho 4.

**Chứng minh.** Lấy \(n\in\mathbb Z\) tùy ý. Mỗi số nguyên hoặc chẵn hoặc lẻ.

**Trường hợp 1: n chẵn.** Có \(k\in\mathbb Z\) sao cho \(n=2k\). Khi đó:

\[
n^2=4k^2.
\]

Vì \(k^2\in\mathbb Z\), \(n^2\) có số dư 0 khi chia cho 4.

**Trường hợp 2: n lẻ.** Có \(k\in\mathbb Z\) sao cho \(n=2k+1\). Khi đó:

\[
n^2=(2k+1)^2=4(k^2+k)+1.
\]

Vì \(k^2+k\in\mathbb Z\), \(n^2\) có số dư 1 khi chia cho 4.

Hai trường hợp bao phủ mọi số nguyên. Trong mỗi trường hợp, số dư đều thuộc \(\{0,1\}\), nên kết luận đúng với mọi \(n\in\mathbb Z\). \(\square\)

### Vì sao không cần chia thành bốn trường hợp?

Đề nhắc đến số dư khi chia cho 4, nên có thể xét \(n=4k+r\) với bốn giá trị của \(r\). Cách đó cũng hợp lệ. Nhưng tính chẵn lẻ đã đủ để kiểm soát số dư của bình phương và chỉ cần hai nhánh.

Cách chia nên phục vụ lập luận; không nhất thiết phải sao chép nguyên con số xuất hiện trong kết luận.

## 5. Ví dụ 2: Tích ba số nguyên liên tiếp chia hết cho 3

**Mệnh đề.** Với mọi \(n\in\mathbb Z\):

\[
3\mid n(n+1)(n+2).
\]

**Chứng minh.** Theo phép chia có dư cho 3, xét ba trường hợp.

- Nếu \(n=3k\), tích bằng \(3[k(n+1)(n+2)]\).
- Nếu \(n=3k+1\), thì \(n+2=3(k+1)\), nên tích bằng \(3[n(n+1)(k+1)]\).
- Nếu \(n=3k+2\), thì \(n+1=3(k+1)\), nên tích bằng \(3[n(k+1)(n+2)]\).

Trong mỗi trường hợp, \(k\in\mathbb Z\) và biểu thức trong ngoặc vuông là số nguyên. Vì vậy tích chia hết cho 3. Ba số dư 0, 1, 2 bao phủ mọi số nguyên, nên mệnh đề được chứng minh. \(\square\)

Không được chỉ viết “một trong ba số chắc chắn chia hết cho 3” nếu chính tính chất đó chưa được giải thích hoặc chưa được phép dùng. Phần chia trường hợp ở trên cung cấp căn cứ cho khẳng định ấy.

## 6. Ví dụ 3: Chọn đúng các mốc của giá trị tuyệt đối

**Mệnh đề.** Với mọi \(x\in\mathbb R\):

\[
|x-1|+|x+1|\ge2.
\]

Các biểu thức bên trong dấu giá trị tuyệt đối đổi dấu tại \(x=1\) và \(x=-1\). Vì thế, chọn ba miền:

\[
x<-1,\qquad -1\le x\le1,\qquad x>1.
\]

Chúng rời nhau và bao phủ toàn bộ \(\mathbb R\).

**Trường hợp 1: x < -1.** Cả \(x-1\) và \(x+1\) đều âm, nên:

\[
|x-1|+|x+1|=-(x-1)-(x+1)=-2x>2.
\]

**Trường hợp 2: -1 ≤ x ≤ 1.** Ta có \(x-1\le0\) và \(x+1\ge0\), nên:

\[
|x-1|+|x+1|=(1-x)+(x+1)=2.
\]

**Trường hợp 3: x > 1.** Cả hai biểu thức đều dương, nên:

\[
|x-1|+|x+1|=(x-1)+(x+1)=2x>2.
\]

Trong cả ba trường hợp, tổng đều lớn hơn hoặc bằng 2. Vậy bất đẳng thức đúng với mọi số thực \(x\). \(\square\)

### Kiểm tra các điểm biên

Hai điểm \(-1\) và 1 đã được đưa vào trường hợp giữa. Nếu viết ba miền \(x<-1\), \(-1<x<1\), \(x>1\), lời giải sẽ thiếu hai điểm này.

Mỗi nhánh có thể đạt kết quả mạnh hơn mục tiêu. Hai nhánh ngoài cho tổng lớn hơn 2; nhánh giữa cho tổng bằng 2. Cả hai dạng đều đủ để kết luận tổng lớn hơn hoặc bằng 2.

## 7. Ví dụ 4: Chứng minh tồn tại bằng cách chọn theo trường hợp

**Mệnh đề.** Với mỗi \(x\in\mathbb R\), tồn tại \(y\in\mathbb R\) sao cho:

\[
y\ge0\quad\land\quad y^2=x^2.
\]

Lấy \(x\) tùy ý.

- Nếu \(x\ge0\), chọn \(y=x\). Khi đó \(y\ge0\) và \(y^2=x^2\).
- Nếu \(x<0\), chọn \(y=-x\). Khi đó \(y>0\) và \(y^2=(-x)^2=x^2\).

Hai trường hợp bao phủ mọi số thực, và trong mỗi trường hợp ta đã tạo được một nhân chứng hợp lệ. Vậy mệnh đề đúng. \(\square\)

Không cần một biểu thức cùng dạng ở mọi nhánh. Đối tượng tồn tại được phép phụ thuộc vào \(x\), và có thể được xây dựng bằng một định nghĩa từng phần. Ở đây, hai nhánh chính là cách định nghĩa \(y=|x|\).

Điều cần kiểm tra là **mọi điều kiện của nhân chứng** đều đúng trong từng nhánh. Chỉ chứng minh \(y^2=x^2\) nhưng quên \(y\ge0\) sẽ chưa hoàn thành kết luận có phép hội.

## 8. Giả thiết chung và giả thiết cục bộ

Giả sử đề cho \(x\in\mathbb R\) và cần chứng minh \(Q(x)\). Khi xét nhánh \(x<0\), ta được dùng điều kiện này để suy luận, chẳng hạn \(|x|=-x\).

Nhưng \(|x|=-x\) chỉ được thiết lập trong nhánh đó. Sang nhánh \(x\ge0\), cần dùng \(|x|=x\). Không được mang kết quả phụ thuộc vào \(x<0\) sang phần kết luận chung như một đẳng thức đúng với mọi \(x\).

Có thể hình dung lời giải như một cây:

```text
Giả thiết chung G
├─ Trường hợp C1: dùng G và C1 để suy ra Q
├─ Trường hợp C2: dùng G và C2 để suy ra Q
└─ Trường hợp C3: dùng G và C3 để suy ra Q

Vì C1 hoặc C2 hoặc C3 luôn xảy ra dưới G, suy ra Q.
```

Chỉ kết luận chung \(Q\) được đưa ra sau khi ghép các nhánh. Một tính chất trung gian đặc thù của nhánh không tự trở thành tính chất chung.

### Một trường hợp bất khả

Đôi khi một trường hợp mâu thuẫn với giả thiết chung và không chứa đối tượng nào thực sự cần xét. Khi đó có thể loại trường hợp bằng cách chỉ rõ sự bất khả.

Ví dụ, nếu đề đã cho \(x>0\), nhánh \(x\le0\) không thể xảy ra. Không cần chứng minh lại mục tiêu trên một đối tượng không thể tồn tại dưới giả thiết; nhưng phải nói rõ vì sao nhánh ấy bị loại.

## 9. Chia trường hợp lồng nhau

Nếu bài liên quan đến hai đại lượng, có thể chia một đại lượng trước rồi tiếp tục chia đại lượng còn lại trong từng nhánh.

Ví dụ, xét dấu của \(xy\) với \(x,y\in\mathbb R\). Một cách đầy đủ là:

1. \(x=0\) hoặc \(y=0\): tích bằng 0.
2. \(x>0,y>0\): tích dương.
3. \(x>0,y<0\): tích âm.
4. \(x<0,y>0\): tích âm.
5. \(x<0,y<0\): tích dương.

Các tổ hợp có số 0 được gom lại vì cùng một lập luận giải quyết được chúng. Nếu tách riêng ba dấu cho mỗi biến, sẽ có chín tổ hợp; vẫn đúng nhưng lặp nhiều hơn.

Một bảng có thể làm rõ tính bao phủ khi số trường hợp tăng:

| Dấu của x | Dấu của y | Dấu của xy |
|---|---|---|
| Âm | Âm | Dương |
| Âm | Bằng 0 | Bằng 0 |
| Âm | Dương | Âm |
| Bằng 0 | Bất kỳ | Bằng 0 |
| Dương | Âm | Âm |
| Dương | Bằng 0 | Bằng 0 |
| Dương | Dương | Dương |

Bảng tổ chức trường hợp, nhưng không tự chứng minh các quy tắc dấu nếu chúng chưa được biết. Trong một bài nhập môn sử dụng tính chất thứ tự của số thực, có thể viện dẫn các quy tắc dấu đã học làm dữ kiện nền.

## 10. Đọc đúng điều kiện nhánh trong chương trình

Xét hàm giới hạn một giá trị vào đoạn \([lower,upper]\):

```java
static int clamp(int x, int lower, int upper) {
    if (x < lower) {
        return lower;
    }
    if (x > upper) {
        return upper;
    }
    return x;
}
```

Tiền điều kiện là:

\[
lower\le upper.
\]

Một đặc tả đầy đủ của giá trị trả về \(r\) là:

\[
r=
\begin{cases}
lower & \text{nếu }x<lower,\\
x & \text{nếu }lower\le x\le upper,\\
upper & \text{nếu }x>upper.
\end{cases}
\]

Từ đặc tả này cũng suy ra hậu điều kiện:

\[
lower\le r\le upper.
\]

### 10.1. Nhánh trả về lower

Điều kiện thực sự là \(x<lower\). Hàm trả \(r=lower\), đúng theo đặc tả. Do \(lower\le upper\), giá trị trả về nằm trong đoạn.

### 10.2. Nhánh trả về upper

Để đến nhánh này, điều kiện thứ nhất đã sai. Vì vậy biết thêm \(x\ge lower\). Điều kiện thứ hai đúng là \(x>upper\).

Hàm trả \(r=upper\), đúng theo đặc tả và nằm trong đoạn nhờ tiền điều kiện.

Trong bài này, riêng \(x>upper\) đã đủ chọn giá trị \(upper\). Tuy nhiên, thông tin điều kiện trước đó sai vẫn là một phần của trạng thái khi đi vào nhánh.

### 10.3. Nhánh trả về x

Cả hai phép kiểm tra đều sai:

\[
\neg(x<lower)\land\neg(x>upper).
\]

Trên kiểu `int` với thứ tự thông thường, điều đó tương đương:

\[
lower\le x\le upper.
\]

Trả \(r=x\) đúng theo đặc tả và nằm trong đoạn.

Ba đường trả về bao phủ mọi đầu vào thỏa tiền điều kiện. Hàm không có vòng lặp hoặc đệ quy, các phép so sánh và trả về đều kết thúc, nên lập luận cũng bảo đảm hàm kết thúc. Hàm chỉ so sánh và trả các giá trị sẵn có, không thực hiện phép tính số học có nguy cơ tràn trong ví dụ này.

### 10.4. Vì sao tiền điều kiện cần thiết?

Nếu \(lower>upper\), không tồn tại giá trị nào thỏa \(lower\le r\le upper\). Không thể chứng minh một hậu điều kiện bất khả cho các đầu vào như vậy bằng cách chỉ thay đổi cách phân tích nhánh.

Cần hoặc giới hạn đầu vào bằng tiền điều kiện, hoặc thiết kế hành vi xử lý cận không hợp lệ rồi ghi hành vi đó vào đặc tả.

## 11. Các nhánh có điều kiện chồng nhau

Xét cấu trúc:

```java
if (score >= 80) {
    // nhánh A
} else if (score >= 50) {
    // nhánh B
} else {
    // nhánh C
}
```

Nếu `score` là số nguyên, điều kiện đầy đủ là:

- Nhánh A: \(score\ge80\).
- Nhánh B: \(score<80\land score\ge50\), tức \(50\le score<80\).
- Nhánh C: \(score<80\land score<50\), rút gọn thành \(score<50\).

Điều kiện viết trực tiếp ở `else if` chồng với điều kiện `if`, nhưng **các đường thực thi thực sự** là rời nhau vì nhánh sau chỉ được xét khi nhánh trước không được chọn.

Nếu đổi thứ tự thành kiểm tra `score >= 50` trước rồi mới `else if (score >= 80)`, nhánh sau không thể được chọn. Một giá trị từ 80 trở lên đã được nhánh đầu bắt lấy. Điều này cho thấy thứ tự nhánh là một phần của hành vi chương trình, dù trong một chứng minh toán học các trường hợp bao phủ có thể trình bày theo nhiều thứ tự.

## 12. Chia trường hợp và kiểm thử hỗ trợ nhau như thế nào?

Một chứng minh theo nhánh chỉ ra những nhóm đầu vào có cách xử lý khác nhau. Các nhóm đó có thể gợi ý ca kiểm thử.

Với `clamp`, các giá trị đáng xét gồm:

- Nhỏ hơn `lower`.
- Bằng `lower`.
- Nằm giữa hai cận.
- Bằng `upper`.
- Lớn hơn `upper`.
- Hai cận bằng nhau.

Những ca này giúp phát hiện lỗi dấu so sánh hoặc giá trị biên. Tuy nhiên, một giá trị đại diện trong mỗi nhánh chưa chứng minh nhánh đúng với mọi đầu vào của nhánh. Chứng minh vẫn cần lập luận từ điều kiện nhánh đến hậu điều kiện.

Ngược lại, nếu miền hữu hạn nhỏ và đã kiểm tra toàn bộ đối tượng bằng một quy trình đúng, việc liệt kê đầy đủ có thể hoàn thành chứng minh cho chính miền ấy. Cần phân biệt kiểm tra mọi trường hợp với chỉ chọn một số ví dụ tiêu biểu.

## 13. Lỗi thường gặp và cách sửa

### 13.1. Thiếu trường hợp bằng nhau

Nếu cần so sánh hai số thực \(a,b\), chỉ xét \(a<b\) và \(a>b\) sẽ bỏ sót \(a=b\). Có thể dùng ba trường hợp hoặc ghép dấu bằng vào một phía, như \(a\le b\) và \(a>b\).

### 13.2. Chia thành những trường hợp không bao phủ miền

Với hai số nguyên \(a,b\), “cả hai chẵn” và “cả hai lẻ” chưa đủ. Cần thêm hai tổ hợp khác tính chẵn lẻ, trừ khi giả thiết chung đã loại chúng.

Trước khi chứng minh từng nhánh, nên kiểm tra xem hợp của các điều kiện có thực sự chứa toàn bộ miền cần xét không.

### 13.3. Chỉ kiểm tra một ví dụ trong mỗi trường hợp

Lấy \(n=2\) cho nhánh chẵn và \(n=3\) cho nhánh lẻ không chứng minh một khẳng định cho mọi số nguyên. Trong từng nhánh, cần dùng một phần tử tùy ý, chẳng hạn \(n=2k\) với \(k\in\mathbb Z\) tùy ý phù hợp.

### 13.4. Kết luận khác nhau nhưng chưa nối với mục tiêu chung

Nếu nhánh thứ nhất suy ra \(A\), nhánh thứ hai suy ra \(B\), không thể lập tức kết luận \(Q\) khi chưa chỉ ra \(A\rightarrow Q\) và \(B\rightarrow Q\).

Trong ví dụ giá trị tuyệt đối, các kết quả \(>2\) và \(=2\) đều dẫn đến mục tiêu chung \(\ge2\); chính mối liên hệ đó làm việc ghép nhánh hợp lệ.

### 13.5. Dùng giả thiết cục bộ ngoài nhánh

Từ nhánh \(x>0\), ta có thể chia cho \(x\) mà không chia cho 0. Nếu đem phép chia đó áp dụng sang nhánh \(x=0\), lập luận sai. Cần ghi rõ phạm vi của những thông tin dùng trong từng bước.

### 13.6. Chia quá nhiều trường hợp mà không có lý do

Một lời giải có thể đúng nhưng khó theo dõi nếu liệt kê mọi tổ hợp nhỏ. Hãy thử gom các trường hợp có cùng phép suy luận, dùng tính đối xứng hoặc chọn một tính chất trung gian chung.

Khi viết “trường hợp còn lại tương tự”, cần bảo đảm phép hoán đổi thực sự giữ nguyên giả thiết và kết luận. Quan hệ đối xứng giữa \(a,b\) có thể cho phép đổi vai trò; một quan hệ có hướng thì không tự cho phép điều đó.

## 14. Bài tập có lời giải

### Bài 1: Kiểm tra tính bao phủ

Trên \(\mathbb R\), hai trường hợp \(x\le1\) và \(x\ge0\) có dùng được để chứng minh cùng một kết luận cho mọi \(x\) không?

**Lời giải:** Có, nếu kết luận được chứng minh đúng trong mỗi trường hợp. Hợp của hai miền là toàn bộ \(\mathbb R\), dù chúng chồng nhau trên \([0,1]\). Tính rời nhau không bắt buộc.

### Bài 2: Sửa cách chia thiếu

Một lời giải cho mọi số thực \(x\) chỉ xét \(x<0\) và \(x>0\). Cần sửa gì?

**Lời giải:** Thêm trường hợp \(x=0\), hoặc gộp thành \(x\le0\) và \(x>0\), hoặc \(x<0\) và \(x\ge0\). Nếu đề đã có \(x\ne0\), hai nhánh ban đầu lại đủ dưới giả thiết đó.

### Bài 3: Tổng lẻ

Chứng minh: nếu \(a,b\in\mathbb Z\) và \(a+b\) lẻ thì đúng một trong hai số \(a,b\) lẻ.

**Lời giải:** Xét bốn tổ hợp chẵn lẻ. Nếu cả hai chẵn, tổng chẵn, trái với giả thiết. Nếu cả hai lẻ, viết \(a=2r+1,b=2s+1\), tổng bằng \(2(r+s+1)\), cũng chẵn, nên trường hợp này không thể xảy ra. Hai tổ hợp còn lại là chẵn–lẻ và lẻ–chẵn; trong mỗi tổ hợp có đúng một số lẻ. Bốn tổ hợp bao phủ mọi cặp số nguyên, nên kết luận đúng.

### Bài 4: Điều kiện thực sự của nhánh

Xét:

```java
if (x < 0) {
    return -1;
} else if (x > 0) {
    return 1;
} else {
    return 0;
}
```

Với `x` kiểu `int`, điều kiện của nhánh cuối là gì?

**Lời giải:** Cả \(x<0\) và \(x>0\) đều sai, nên \(x\ge0\land x\le0\), tức \(x=0\). Ba nhánh biểu đạt dấu của số nguyên và bao phủ toàn miền `int`.

### Bài 5: Nhánh đúng chưa đủ

Một người chứng minh hàm luôn trả số không âm bằng cách phân tích nhánh `x >= 0`, trong đó hàm trả `x`. Còn thiếu gì?

**Lời giải:** Cần xử lý mọi đường thực thi còn lại, đặc biệt khi \(x<0\), và kiểm tra những đường đó kết thúc theo đặc tả. Một nhánh đúng không bảo đảm toàn hàm đúng.

### Bài 6: Tách theo số dư

Hãy chứng minh \(n^2+n\) chẵn với mọi \(n\in\mathbb Z\) bằng chia trường hợp.

**Lời giải:** Nếu \(n=2k\), thì \(n^2+n=2(2k^2+k)\). Nếu \(n=2k+1\), thì \(n^2+n=4k^2+6k+2=2(2k^2+3k+1)\). Các hệ số trong ngoặc đều nguyên, nên cả hai nhánh cho số chẵn. Tính chẵn lẻ bao phủ mọi số nguyên.

## 15. Thói quen viết một lời giải dễ kiểm tra

Trước phần chia, nêu miền và lý do các trường hợp bao phủ. Trong mỗi nhánh, ghi điều kiện cục bộ, thực hiện lập luận cho một đối tượng tùy ý của nhánh và nối kết quả với cùng mục tiêu chung. Sau phần chia, giải thích rằng các nhánh đã xử lý hết phạm vi cần chứng minh.

Khi dùng cho chương trình, viết điều kiện đầy đủ của mỗi đường thực thi, gồm cả các điều kiện trước đó đã sai. Kiểm tra riêng những điểm biên, đường trả về và trường hợp dữ liệu rỗng nếu chúng thuộc miền đầu vào. Cấu trúc này làm rõ phần nào đã được chứng minh và giúp phát hiện ngay một nhánh còn bị bỏ sót.