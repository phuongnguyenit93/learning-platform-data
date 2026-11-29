# Liên hệ giữa biểu thức Boolean với cổng logic

Một biểu thức Boolean mô tả quan hệ giữa các giá trị đầu vào và đầu ra. Một mạch logic tổ hợp mô tả cùng quan hệ ấy bằng các cổng và dây nối. Phép AND trở thành cổng AND, phép OR trở thành cổng OR, phủ định trở thành cổng NOT; cách đặt ngoặc được thể hiện bằng thứ tự nối các cổng.

Mối liên hệ này giúp chuyển từ lập luận ký hiệu sang mô hình tính toán cụ thể, chứng minh hai mạch có cùng hành vi và phân tích việc biến đổi biểu thức ảnh hưởng thế nào đến số cổng hoặc độ sâu mạch.

## 1. Cổng logic là một hàm Boolean nhỏ

Dùng tập giá trị

$$
\mathbb B=\{0,1\},
$$

trong đó $0$ và $1$ là hai giá trị logic trừu tượng. Một cổng có $k$ đầu vào và một đầu ra có thể được mô hình hóa bởi

$$
g:\mathbb B^k\longrightarrow\mathbb B.
$$

Ví dụ:

- NOT: $g(a)=\neg a$.
- AND hai đầu vào: $g(a,b)=a\wedge b$.
- OR hai đầu vào: $g(a,b)=a\vee b$.
- XOR hai đầu vào: $g(a,b)=a\oplus b$.

Các cổng còn có thể được xây dựng hoặc ký hiệu bằng cách phủ định đầu ra của những phép toán này.

| $a$ | $b$ | AND | OR | XOR | NAND | NOR | XNOR |
|---|---|---|---|---|---|---|---|
| $0$ | $0$ | $0$ | $0$ | $0$ | $1$ | $1$ | $1$ |
| $0$ | $1$ | $0$ | $1$ | $1$ | $1$ | $0$ | $0$ |
| $1$ | $0$ | $0$ | $1$ | $1$ | $1$ | $0$ | $0$ |
| $1$ | $1$ | $1$ | $1$ | $0$ | $0$ | $0$ | $1$ |

Trong đó:

$$
\operatorname{NAND}(a,b)=\neg(a\wedge b),
$$

$$
\operatorname{NOR}(a,b)=\neg(a\vee b),
$$

$$
\operatorname{XNOR}(a,b)=\neg(a\oplus b).
$$

NOT có bảng riêng: $\neg0=1$ và $\neg1=0$. Một bộ đệm logic có hàm $g(a)=a$, nên không thay đổi giá trị trong mô hình Boolean.

Ở cấp độ này, ta làm việc với giá trị logic và bảng phép toán. Cách hai giá trị được biểu diễn bằng tín hiệu vật lý là một lớp mô hình khác.

## 2. Từ nhiều cổng đến một hàm tổng thể

Một mạch tổ hợp có thể được mô tả bằng một đồ thị có hướng không chu trình:

- Nút nguồn là các đầu vào hoặc các hằng logic.
- Nút cổng nhận tín hiệu từ các nút trước và áp dụng một hàm Boolean.
- Các cạnh là dây nối mang giá trị logic.
- Một số nút được chọn làm đầu ra.

Vì không có chu trình, có thể sắp xếp các cổng sao cho đầu vào của mỗi cổng đã được tính trước. Thứ tự này là một thứ tự topo của đồ thị.

Với mỗi bộ giá trị đầu vào, mọi cổng và đầu ra đều được xác định duy nhất. Do đó một mạch có $n$ đầu vào và một đầu ra xác định một hàm

$$
f:\mathbb B^n\to\mathbb B.
$$

Nếu có $m$ đầu ra, mạch xác định một bộ các hàm:

$$
F:\mathbb B^n\to\mathbb B^m.
$$

### Dây nối và nhánh rẽ

Trong mô hình giá trị lý tưởng, một dây giữ nguyên giá trị nguồn. Một đầu ra có thể được đưa đến nhiều cổng; các nhánh đều nhận cùng giá trị. Điều này cho phép dùng chung kết quả trung gian.

Số đầu vào của một cổng gọi là fan-in. Số nơi mà một tín hiệu được đưa tới gọi là fan-out. Khi phân tích số cổng hoặc độ sâu, cần biết thư viện có cho phép các cổng nhiều đầu vào hay chỉ hai đầu vào.

## 3. Chuyển một biểu thức thành mạch

Có thể chuyển theo cấu trúc của biểu thức:

1. Biến trở thành đầu vào có cùng nhãn.
2. Hằng $0,1$ trở thành nguồn giá trị cố định.
3. Biểu thức $\neg E$ trở thành mạch cho $E$ nối vào cổng NOT.
4. Biểu thức $E\wedge F$ trở thành hai mạch con nối vào AND.
5. Biểu thức $E\vee F$ trở thành hai mạch con nối vào OR.

Ví dụ:

$$
y=a\wedge(b\vee c).
$$

Trước hết tính $u=b\vee c$, rồi tính $y=a\wedge u$:

```text
u = OR(b, c)
y = AND(a, u)
```

Nếu tất cả cổng OR, AND đều có hai đầu vào, mạch này có hai cổng và độ sâu hai trên đường từ $b$ hoặc $c$ đến đầu ra.

### Vì sao cách chuyển đúng?

Có thể chứng minh bằng quy nạp theo cấu trúc biểu thức:

- Với biến và hằng, giá trị mạch bằng đúng giá trị biểu thức.
- Nếu mạch con tính đúng $E$, nối qua NOT sẽ tính đúng $\neg E$.
- Nếu hai mạch con tính đúng $E,F$, cổng AND hoặc OR áp dụng đúng phép toán tương ứng lên hai giá trị ấy.

Do đó mạch tạo ra cùng đầu ra với biểu thức ở mọi phép gán đầu vào.

## 4. Ví dụ đầy đủ: bộ chọn hai đầu vào

Xét biểu thức

$$
\boxed{y=(a\wedge b)\vee(\neg a\wedge c).}
$$

Biến $a$ đóng vai trò chọn:

- Khi $a=1$, đầu ra bằng $b$.
- Khi $a=0$, đầu ra bằng $c$.

Đây là hàm của một bộ chọn hai đầu vào, thường gọi là multiplexer hai ngõ dữ liệu.

### 4.1. Chia thành các tín hiệu trung gian

$$
n=\neg a,
$$

$$
u=a\wedge b,
$$

$$
v=n\wedge c,
$$

$$
y=u\vee v.
$$

Mạch được biểu diễn bằng sơ đồ sau. Các hộp ghi tên hàm cổng; dây nối thể hiện phụ thuộc dữ liệu.

```mermaid
flowchart LR
    a["a: chọn"] --> n["NOT"]
    a --> u["AND"]
    b["b: dữ liệu khi a=1"] --> u
    n --> v["AND"]
    c["c: dữ liệu khi a=0"] --> v
    u --> o["OR"]
    v --> o
    o --> y["y"]
```

### 4.2. Kiểm tra bằng bảng giá trị

| $a$ | $b$ | $c$ | $a\wedge b$ | $\neg a\wedge c$ | $y$ |
|---|---|---|---|---|---|
| $0$ | $0$ | $0$ | $0$ | $0$ | $0$ |
| $0$ | $0$ | $1$ | $0$ | $1$ | $1$ |
| $0$ | $1$ | $0$ | $0$ | $0$ | $0$ |
| $0$ | $1$ | $1$ | $0$ | $1$ | $1$ |
| $1$ | $0$ | $0$ | $0$ | $0$ | $0$ |
| $1$ | $0$ | $1$ | $0$ | $0$ | $0$ |
| $1$ | $1$ | $0$ | $1$ | $0$ | $1$ |
| $1$ | $1$ | $1$ | $1$ | $0$ | $1$ |

Bốn hàng đầu có $y=c$; bốn hàng sau có $y=b$. Bảng xác nhận vai trò của tín hiệu chọn.

### 4.3. Đếm cổng và độ sâu

Với thư viện chỉ gồm NOT, AND hai đầu vào và OR hai đầu vào, cách dựng này dùng:

- Một NOT.
- Hai AND.
- Một OR.

Tổng cộng bốn cổng. Nếu đầu vào có mức $0$ và mỗi cổng tăng một mức, đường $a\to\text{NOT}\to\text{AND}\to\text{OR}$ có độ sâu $3$.

Nếu thư viện có sẵn một cổng multiplexer, cùng hàm có thể được biểu diễn bằng một phần tử thư viện. Vì vậy số cổng luôn phụ thuộc việc coi thành phần nào là cổng cơ bản.

## 5. Đi từ mạch về biểu thức

Với mạch tổ hợp, gán một biểu thức cho từng nút theo thứ tự topo:

1. Đầu vào $a$ có biểu thức $a$.
2. Cổng NOT nhận $E$ có biểu thức $\neg E$.
3. Cổng AND nhận $E,F$ có biểu thức $E\wedge F$.
4. Cổng OR nhận $E,F$ có biểu thức $E\vee F$.

Tiếp tục cho đến nút đầu ra. Biểu thức tại đầu ra mô tả hàm của toàn mạch.

Ví dụ:

```text
u = AND(a, b)
v = OR(c, d)
y = AND(u, v)
```

cho

$$
y=(a\wedge b)\wedge(c\vee d).
$$

### Ngoặc tương ứng dây nối

Hai biểu thức

$$
a\wedge(b\vee c)
$$

và

$$
(a\wedge b)\vee c
$$

nối cổng theo hai cách khác nhau và không cùng hàm. Tại $(a,b,c)=(0,0,1)$, biểu thức đầu bằng $0$, biểu thức sau bằng $1$.

Không được thay đổi ngoặc chỉ vì hình sơ đồ được vẽ theo một bố cục khác. Dây nối, nhãn cổng và thứ tự phụ thuộc quyết định phép tính.

## 6. Cây biểu thức và đồ thị dùng chung kết quả

Một biểu thức được viết theo cây có thể lặp lại cùng một biểu thức con. Mạch có thể tính biểu thức con ấy một lần rồi dùng ở nhiều nơi.

Xét

$$
y=(a\wedge b\wedge c)\vee(a\wedge b\wedge d).
$$

Nếu mỗi phép AND có hai đầu vào và triển khai hai nhánh độc lập, cần bốn AND và một OR, tổng cộng năm cổng.

Nếu dùng chung

$$
u=a\wedge b,
$$

thì có thể tính

$$
v=u\wedge c,\qquad w=u\wedge d,\qquad y=v\vee w.
$$

Cách này cần ba AND và một OR, tổng cộng bốn cổng.

Dùng luật phân phối còn có thể viết

$$
y=(a\wedge b)\wedge(c\vee d),
$$

chỉ cần hai AND và một OR, tổng cộng ba cổng trong thư viện đã chọn.

### Ý nghĩa của việc dùng chung

- Cây biểu thức biểu diễn mỗi lần xuất hiện của một biểu thức con.
- Đồ thị mạch cho phép một nút cấp giá trị cho nhiều nơi.
- Số lần một chuỗi ký hiệu xuất hiện không nhất thiết bằng số cổng thực sự cần có.

Khi bung một đồ thị dùng chung thành một biểu thức thuần cây bằng cách thay thế lặp, cùng biểu thức con có thể bị sao chép nhiều lần. Vì vậy độ dài biểu thức được bung có thể lớn hơn nhiều so với số nút của mạch.

## 7. Tương đương logic của hai mạch

Hai mạch có cùng danh sách đầu vào và đầu ra được gọi là tương đương logic nếu mọi bộ đầu vào đều cho cùng bộ đầu ra.

Với một đầu ra:

$$
\forall\mathbf x\in\mathbb B^n,\qquad
C_1(\mathbf x)=C_2(\mathbf x).
$$

Có hai cách trực tiếp để chứng minh:

- Lập bảng cho cả hai mạch và so sánh đủ $2^n$ hàng.
- Chuyển thành biểu thức rồi dùng các luật Boolean.

Ví dụ:

$$
(a\wedge b)\vee(a\wedge c)
=a\wedge(b\vee c).
$$

Hai cách nối cổng khác nhau nhưng cùng hàm.

### Dùng một đầu ra phát hiện khác biệt

Tạo

$$
d=C_1\oplus C_2.
$$

Nếu $d$ luôn bằng $0$, hai mạch tương đương. Nếu tìm thấy một đầu vào làm $d=1$, đầu vào đó là một phản ví dụ.

Với nhiều đầu ra, có thể XOR từng cặp đầu ra tương ứng rồi OR các kết quả. Đầu ra phát hiện bằng $1$ đúng khi có ít nhất một vị trí khác nhau.

Điều cần so sánh là toàn bộ hàm trên miền đã xác định. Việc hai mạch cho cùng kết quả ở vài đầu vào thông thường chưa chứng minh được tương đương.

## 8. Cổng NAND và NOR có thể thay thế các cổng cơ bản

Một tập cổng là **đầy đủ về chức năng** nếu có thể xây dựng mọi hàm Boolean hữu hạn biến bằng các cổng trong tập đó cùng các quy ước đầu vào, hằng cần thiết.

AND, OR, NOT là một tập đầy đủ: từ bảng giá trị, có thể OR các biểu thức AND nhận diện những hàng có đầu ra $1$.

Đáng chú ý hơn, chỉ NAND hoặc chỉ NOR cũng đủ.

### 8.1. Dựng bằng NAND

Ký hiệu

$$
N(a,b)=\neg(a\wedge b).
$$

Phủ định một giá trị bằng cách nối cùng tín hiệu vào hai đầu vào:

$$
\neg a=N(a,a).
$$

Dựng AND:

$$
a\wedge b=N(N(a,b),N(a,b)).
$$

Dựng OR bằng De Morgan:

$$
a\vee b=N(N(a,a),N(b,b)).
$$

Nếu dùng chung kết quả trung gian, AND cần hai NAND, OR cần ba NAND theo các cách dựng trên.

### 8.2. Dựng bằng NOR

Ký hiệu

$$
R(a,b)=\neg(a\vee b).
$$

Khi ấy:

$$
\neg a=R(a,a),
$$

$$
a\vee b=R(R(a,b),R(a,b)),
$$

$$
a\wedge b=R(R(a,a),R(b,b)).
$$

Vì có thể dựng lại AND, OR, NOT, NAND và NOR riêng lẻ đều đủ về chức năng.

### 8.3. Không phải tập cổng nào cũng đủ

Chỉ dùng AND và OR, kể cả có các hằng, ta chỉ tạo được các hàm đơn điệu theo các đầu vào. Hợp thành các hàm đơn điệu vẫn đơn điệu.

NOT không đơn điệu vì đổi đầu vào từ $0$ lên $1$ làm đầu ra từ $1$ xuống $0$. Do đó không thể dựng NOT chỉ bằng AND, OR và các hằng.

Sự đầy đủ là một tính chất cần chứng minh của thư viện cổng, không phải hệ quả của việc thư viện có nhiều loại cổng.

## 9. Ví dụ nhiều đầu ra: bộ cộng bit

Khi cộng hai bit $a,b$ như số nguyên, kết quả có thể là $0,1$ hoặc $2$, nên cần hai bit đầu ra:

$$
s=a\oplus b,
$$

$$
c=a\wedge b.
$$

Trong đó $s$ là bit tổng, $c$ là bit nhớ, thỏa

$$
a+b=s+2c.
$$

| $a$ | $b$ | $s$ | $c$ |
|---|---|---|---|
| $0$ | $0$ | $0$ | $0$ |
| $0$ | $1$ | $1$ | $0$ |
| $1$ | $0$ | $1$ | $0$ |
| $1$ | $1$ | $0$ | $1$ |

Nếu XOR và AND là các cổng cơ bản, mạch này dùng hai cổng.

### Khi có thêm bit nhớ đầu vào

Với bit nhớ đầu vào $c_{\text{in}}$, có thể dùng kết quả trung gian

$$
t=a\oplus b,
$$

rồi tính

$$
s=t\oplus c_{\text{in}},
$$

$$
c_{\text{out}}=(a\wedge b)\vee(t\wedge c_{\text{in}}).
$$

Cả hai đầu ra dùng chung $t$. Công thức cho

$$
a+b+c_{\text{in}}=s+2c_{\text{out}}.
$$

Ví dụ này cho thấy phép toán số học trên nhiều bit được xây dựng từ nhiều hàm Boolean phối hợp với nhau. Một phép AND theo từng bit không tự thay thế được phép cộng, vì phép cộng còn có quan hệ truyền bit nhớ giữa các vị trí.

## 10. Số cổng và độ sâu là hai đại lượng khác nhau

**Kích thước mạch** thường được đo bằng số cổng trong một thư viện đã xác định.

**Độ sâu mạch** là số cổng lớn nhất trên một đường từ đầu vào đến đầu ra, khi mỗi cổng được tính một mức.

Xét AND của bốn biến:

$$
y=a\wedge b\wedge c\wedge d.
$$

Cách nối thành chuỗi:

```text
u = AND(a, b)
v = AND(u, c)
y = AND(v, d)
```

có ba cổng và độ sâu $3$.

Cách nối cân bằng:

```text
u = AND(a, b)
v = AND(c, d)
y = AND(u, v)
```

cũng có ba cổng nhưng độ sâu $2$.

Tính kết hợp cho phép đổi cây tính toán mà giữ nguyên hàm. Trong mô hình cổng cùng một mức trễ, giảm độ sâu có thể cải thiện thời gian truyền kết quả qua mạch.

Nếu chỉ dùng AND hai đầu vào để AND $n\ge2$ biến, một cây có $n-1$ cổng. Cây cân bằng có thể đạt độ sâu $\lceil\log_2 n\rceil$, còn chuỗi có độ sâu $n-1$.

Đây là phân tích trong mô hình trừu tượng. Thời gian truyền thực tế còn phụ thuộc loại cổng, dây nối và tải; số mức logic không tự là một phép đo thời gian vật lý chính xác.

## 11. Điều kiện không chu trình có vai trò gì?

Mạch tổ hợp được đánh giá theo phụ thuộc dữ liệu không chu trình. Nếu nối đầu ra quay lại đầu vào, các phương trình Boolean có thể không xác định một hàm duy nhất nếu chưa thêm mô hình trạng thái.

Ví dụ, vòng phản hồi

$$
u=\neg u
$$

không có nghiệm trong $\mathbb B$.

Vòng

$$
u=u
$$

lại có hai nghiệm $0$ và $1$. Phương trình riêng lẻ không nói hệ đang ở nghiệm nào.

Do đó không thể cứ nhìn một vòng dây rồi giả sử các cổng sẽ tạo ra một đầu ra tổ hợp duy nhất. Mạch có trạng thái cần mô tả thêm trạng thái hiện tại, quy tắc chuyển trạng thái và điều kiện khởi đầu thích hợp.

Có thể mô hình hóa một hệ có trạng thái bằng các hàm như

$$
\text{nextState}=F(\text{state},\text{input}),
$$

nhưng đó là một mô hình rộng hơn hàm đầu vào–đầu ra của mạch tổ hợp đang xét.

## 12. Tương đương giá trị ổn định khác hành vi theo thời gian

Mô hình Boolean lý tưởng giả sử mỗi cổng áp dụng đúng bảng giá trị. Nó mô tả kết quả sau khi các tín hiệu đã ổn định với một bộ đầu vào.

Trong một mạch có thời gian truyền, các đường có thể cập nhật không đồng thời. Vì vậy hai mạch cùng hàm Boolean vẫn có thể khác nhau ở những tín hiệu tạm thời khi đầu vào đang đổi.

Với bộ chọn

$$
y=(a\wedge b)\vee(\neg a\wedge c),
$$

khi $b=c=1$, hàm lý tưởng luôn cho $y=1$. Nhưng nếu $a$ chuyển từ $1$ xuống $0$, nhánh $a\wedge b$ có thể giảm trước khi nhánh $\neg a\wedge c$ tăng, tùy độ trễ các đường. Khi ấy có thể xuất hiện một khoảng giảm tạm thời ở đầu ra.

Ví dụ này không phủ nhận tương đương Boolean. Nó chỉ cho thấy mô hình giá trị ổn định và mô hình theo thời gian trả lời những câu hỏi khác nhau. Chứng minh bằng các luật Boolean chưa bao gồm toàn bộ đặc tính thời gian của một triển khai vật lý.

Tương tự, một biểu thức Boolean trong chương trình còn chịu quy tắc đánh giá ngắn mạch và tác dụng phụ. Sự tương ứng ở đây nói về hàm trên các giá trị đầu vào, không khẳng định trình biên dịch sẽ tạo ra đúng một sơ đồ cổng giống cây cú pháp.

## 13. Đánh giá và kiểm chứng mạch bằng thuật toán

Với một danh sách cổng đã sắp theo thứ tự topo, có thể đánh giá như sau:

```text
evaluateCircuit(inputs, gatesInTopologicalOrder):
    values = values of named inputs and constants

    for gate in gatesInTopologicalOrder:
        arguments = values at the gate's input wires
        values[gate.output] = apply(gate.kind, arguments)

    return values at named outputs
```

Bất biến là: trước khi tính một cổng, tất cả giá trị mà cổng đó cần đã được xác định đúng.

Với cổng có số đầu vào bị chặn bởi một hằng số, một lần đánh giá cần thời gian tuyến tính theo số đầu vào và số cổng. Nếu kiểm tra mọi bộ của $n$ đầu vào, số lần đánh giá là $2^n$.

Để kiểm chứng một phép rút gọn:

1. Giữ nguyên danh sách đầu vào và ý nghĩa từng đầu ra.
2. Tính hai mạch trên cùng đầu vào.
3. Nếu có khác biệt, ghi lại đầu vào làm phản ví dụ.
4. Nếu đã kiểm tra đủ mọi đầu vào trong miền hữu hạn, kết luận tương đương trên miền đó.

Với số biến lớn, bảng đầy đủ tăng theo hàm mũ. Khi ấy có thể dùng chứng minh ký hiệu hoặc các phương pháp kiểm tra tương đương khác, nhưng tiêu chuẩn toán học vẫn là đẳng thức của các hàm đầu ra trên mọi đầu vào hợp lệ.

## 14. Những lỗi thường gặp

| Lỗi | Cách hiểu đúng |
|---|---|
| Mỗi biến chỉ được dùng ở một nơi | Có thể rẽ nhánh tín hiệu để nhiều cổng dùng cùng giá trị. |
| Đổi ngoặc không làm thay đổi mọi biểu thức | Chỉ được đổi theo các luật hợp lệ; dây nối quyết định phép hợp thành cụ thể. |
| Cùng biểu thức con phải tạo cổng riêng ở mọi chỗ | Có thể tính một lần và dùng chung trong đồ thị mạch. |
| Ít ký hiệu hơn luôn nghĩa là ít cổng hơn | Cần biết thư viện cổng, số đầu vào mỗi cổng và khả năng dùng chung. |
| Hai mạch cùng số cổng thì cùng tốc độ | Độ sâu và các đặc tính triển khai có thể khác nhau. |
| Hai mạch đúng ở vài trường hợp là tương đương | Cần mọi đầu vào hoặc một chứng minh tổng quát. |
| Mọi vòng phản hồi đều cho một giá trị Boolean ổn định duy nhất | Có thể không có nghiệm hoặc có nhiều nghiệm nếu chưa mô hình hóa trạng thái. |
| Tương đương Boolean bảo đảm mọi tín hiệu tạm thời giống nhau | Nó chỉ bảo đảm hàm giá trị ổn định trong mô hình đang xét. |

## 15. Bài tập tự kiểm tra

### Bài 1: Chuyển biểu thức thành danh sách cổng

Dựng mạch cho

$$
y=\neg(a\vee b)\wedge c
$$

bằng OR, NOT và AND.

**Lời giải:**

```text
u = OR(a, b)
v = NOT(u)
y = AND(v, c)
```

Có ba cổng, đường dài nhất qua cả ba nên độ sâu bằng $3$ trong mô hình một mức mỗi cổng.

### Bài 2: Đọc mạch thành biểu thức

Cho:

```text
u = NOT(b)
v = AND(a, u)
y = OR(v, c)
```

Viết biểu thức đầu ra.

**Lời giải:**

$$
y=(a\wedge\neg b)\vee c.
$$

### Bài 3: Tìm phản ví dụ về ngoặc

Chứng minh $a\wedge(b\vee c)$ và $(a\wedge b)\vee c$ không tương đương.

**Lời giải:** Chọn $(a,b,c)=(0,0,1)$. Hai đầu ra lần lượt là $0$ và $1$.

### Bài 4: Chỉ dùng NAND

Viết phép NOT và AND chỉ bằng NAND.

**Lời giải:**

$$
\neg a=N(a,a),
$$

$$
a\wedge b=N(N(a,b),N(a,b)).
$$

Hai lần xuất hiện $N(a,b)$ trong công thức có thể là cùng một tín hiệu trung gian.

### Bài 5: Dùng chung biểu thức con

Với

$$
y=(a\wedge b\wedge c)\vee(a\wedge b\wedge d),
$$

hãy chỉ ra biểu thức con có thể dùng chung và một cách rút gọn bằng phân phối.

**Lời giải:** Dùng chung $u=a\wedge b$. Sau đó rút gọn thành

$$
y=(a\wedge b)\wedge(c\vee d).
$$

Trong thư viện AND, OR hai đầu vào, cách rút gọn này dùng ba cổng.

### Bài 6: Kích thước và độ sâu

AND của tám biến được dựng bằng AND hai đầu vào. So sánh một chuỗi và một cây cân bằng.

**Lời giải:** Cả hai có bảy cổng. Chuỗi có độ sâu $7$; cây cân bằng có độ sâu $3$.

### Bài 7: Nhận diện phạm vi mô hình

Một sơ đồ có vòng $u=\neg u$ có mô tả được một mạch tổ hợp với giá trị đầu ra Boolean duy nhất không?

**Lời giải:** Không. Phương trình không có nghiệm $0$ hoặc $1$ và sơ đồ không phải đồ thị không chu trình. Cần một mô hình khác nếu muốn phân tích hành vi theo thời gian của một triển khai có phản hồi.

## 16. Cách kết nối biểu thức và mạch trong lập luận

Hãy xem mỗi cổng là một hàm nhỏ, dây nối là cách hợp thành hàm và toàn mạch tổ hợp là một hàm Boolean. Từ đó có thể chuyển biểu thức thành mạch bằng cấu trúc cú pháp, đọc mạch thành biểu thức theo thứ tự topo và chứng minh tương đương bằng bảng giá trị hoặc luật đại số.

Khi tối ưu, cần nói rõ tiêu chí: số cổng, độ sâu hay cách dùng chung tín hiệu. Khi chuyển sang triển khai có thời gian truyền hoặc trạng thái, cần bổ sung mô hình tương ứng. Mối liên hệ Boolean–cổng logic cung cấp nền tảng cho sự đúng đắn về giá trị, đồng thời chỉ ra những giả thiết cần có trước khi suy ra các tính chất khác của hệ thống.