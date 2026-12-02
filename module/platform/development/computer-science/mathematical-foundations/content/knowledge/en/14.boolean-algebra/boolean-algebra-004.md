# Hàm Boolean và bảng giá trị

Một biểu thức như $a\wedge(b\vee c)$ mô tả cách tạo một kết quả đúng hoặc sai từ các đầu vào đúng hoặc sai. Nhưng cùng một cách xử lý đầu vào có thể được viết bằng nhiều biểu thức khác nhau. Khái niệm hàm Boolean tách hành vi đầu vào–đầu ra khỏi cách viết biểu thức; bảng giá trị mô tả hành vi ấy một cách đầy đủ.

Bài học này trình bày cách xác định một hàm Boolean, lập bảng có hệ thống, đếm số hàm và dùng bảng để kiểm tra tương đương, tìm phản ví dụ hoặc nhận diện các biến thật sự ảnh hưởng kết quả.

## 1. Định nghĩa hàm Boolean

Đặt

$$
\mathbb B=\{0,1\},
$$

với $0$ là sai và $1$ là đúng. Một **hàm Boolean $n$ biến** là một hàm

$$
f:\mathbb B^n\longrightarrow\mathbb B.
$$

Đầu vào là một bộ có thứ tự $(x_1,\ldots,x_n)$; đầu ra là một giá trị Boolean.

Ví dụ:

$$
f(a,b)=a\wedge b,
$$

$$
g(a,b,c)=a\wedge(b\vee c).
$$

Để đúng là một hàm trên toàn bộ $\mathbb B^n$, mỗi bộ đầu vào phải có **đúng một** đầu ra được xác định.

### 1.1. Thứ tự biến là một phần của mô tả

Với hàm hai biến, $(0,1)$ và $(1,0)$ là hai đầu vào khác nhau. Chúng có thể cho kết quả giống nhau hoặc khác nhau tùy hàm.

Chẳng hạn, với $f(a,b)=a$, ta có

$$
f(0,1)=0,\qquad f(1,0)=1.
$$

Vì vậy, khi ghi một dãy kết quả hoặc một bảng, phải công bố thứ tự các biến.

### 1.2. Biểu thức và hàm là hai cấp độ khác nhau

Hai biểu thức

$$
a\wedge(b\vee c)
$$

và

$$
(a\wedge b)\vee(a\wedge c)
$$

có hình dạng khác nhau nhưng xác định cùng một hàm Boolean ba biến.

Ngược lại, cùng một chuỗi ký hiệu có thể bị hiểu khác nếu thay đổi ý nghĩa phép toán hoặc thứ tự ưu tiên. Cách dùng ngoặc rõ ràng giúp tránh mơ hồ.

## 2. Các phép toán cơ bản tạo nên hàm

Phủ định, AND và OR được xác định bởi các bảng sau:

| $a$ | $b$ | $a\wedge b$ | $a\vee b$ |
|---|---|---|---|
| $0$ | $0$ | $0$ | $0$ |
| $0$ | $1$ | $0$ | $1$ |
| $1$ | $0$ | $0$ | $1$ |
| $1$ | $1$ | $1$ | $1$ |

| $a$ | $\neg a$ |
|---|---|
| $0$ | $1$ |
| $1$ | $0$ |

Một số hàm hai biến thường dùng:

| $a$ | $b$ | XOR $a\oplus b$ | NAND $\neg(a\wedge b)$ | NOR $\neg(a\vee b)$ | $a\Rightarrow b$ |
|---|---|---|---|---|---|
| $0$ | $0$ | $0$ | $1$ | $1$ | $1$ |
| $0$ | $1$ | $1$ | $1$ | $0$ | $1$ |
| $1$ | $0$ | $1$ | $1$ | $0$ | $0$ |
| $1$ | $1$ | $0$ | $0$ | $0$ | $1$ |

Ở đây:

$$
a\Rightarrow b=\neg a\vee b.
$$

XOR đúng khi hai đầu vào khác nhau; OR đúng khi ít nhất một đầu vào đúng. Vì vậy chúng khác nhau ở hàng $(1,1)$.

Các phép toán này là những hàm Boolean cụ thể. Một hàm phức tạp có thể được xây dựng bằng cách hợp thành chúng.

## 3. Bảng giá trị mô tả đầy đủ hàm

Với $n$ biến Boolean, có

$$
|\mathbb B^n|=2^n
$$

bộ đầu vào. Bảng giá trị, hay bảng chân trị, liệt kê mỗi bộ một lần và ghi đầu ra tương ứng.

Một bảng đầy đủ cần:

- Có đủ $2^n$ hàng đầu vào khác nhau.
- Không bỏ sót hoặc lặp một bộ đầu vào.
- Có đúng một giá trị $0$ hoặc $1$ cho mỗi đầu ra trên từng hàng.
- Ghi rõ thứ tự biến.

Nếu hai hàng có cùng đầu vào nhưng hai đầu ra khác nhau, bảng không mô tả một hàm xác định. Nếu thiếu đầu ra ở một số hàng, ta mới có một đặc tả chưa đầy đủ.

### 3.1. Quy ước liệt kê theo nhị phân

Với thứ tự biến $(a,b,c)$, một quy ước thuận tiện là:

```text
000
001
010
011
100
101
110
111
```

Biến bên trái được xem như bit có trọng số cao hơn khi đánh số hàng. Biến bên phải đổi ở mỗi hàng; biến giữa đổi sau mỗi hai hàng; biến trái đổi sau mỗi bốn hàng.

Có thể chọn thứ tự khác, nhưng một chuỗi đầu ra chỉ có ý nghĩa khi thứ tự hàng được biết rõ.

## 4. Ví dụ lập bảng từng bước

Xét

$$
f(a,b,c)=a\wedge(b\vee c).
$$

Trước hết liệt kê đầu vào. Sau đó thêm cột cho biểu thức con $b\vee c$, cuối cùng tính AND với $a$.

| $a$ | $b$ | $c$ | $b\vee c$ | $f=a\wedge(b\vee c)$ |
|---|---|---|---|---|
| $0$ | $0$ | $0$ | $0$ | $0$ |
| $0$ | $0$ | $1$ | $1$ | $0$ |
| $0$ | $1$ | $0$ | $1$ | $0$ |
| $0$ | $1$ | $1$ | $1$ | $0$ |
| $1$ | $0$ | $0$ | $0$ | $0$ |
| $1$ | $0$ | $1$ | $1$ | $1$ |
| $1$ | $1$ | $0$ | $1$ | $1$ |
| $1$ | $1$ | $1$ | $1$ | $1$ |

Dãy đầu ra theo đúng thứ tự hàng trên là

```text
00000111
```

Ta có thể diễn giải: đầu ra đúng khi $a$ đúng và có ít nhất một trong hai đầu vào $b,c$ đúng.

### Vì sao nên thêm cột trung gian?

Cột trung gian làm rõ thứ tự tính và giúp tìm lỗi. Nếu một hàng sai, ta có thể xác định lỗi nằm ở phép OR hay phép AND thay vì phải tính lại cả biểu thức trong đầu.

Với biểu thức có phủ định, nên tính các cột phủ định trước khi dùng chúng. Ngoặc vẫn là cách tốt nhất để xác định nhóm phép toán, dù một tài liệu có thể quy định thứ tự ưu tiên.

## 5. Có bao nhiêu hàm Boolean?

Một hàm $n$ biến có $2^n$ hàng đầu vào. Với mỗi hàng, ta có hai lựa chọn độc lập cho đầu ra: $0$ hoặc $1$.

Vì thế số hàm là

$$
\boxed{2^{2^n}.}
$$

Phân biệt hai đại lượng:

$$
\text{số đầu vào}=2^n,
$$

$$
\text{số hàm trên các đầu vào ấy}=2^{2^n}.
$$

| Số biến $n$ | Số hàng | Số hàm Boolean |
|---|---|---|
| $1$ | $2$ | $4$ |
| $2$ | $4$ | $16$ |
| $3$ | $8$ | $256$ |
| $4$ | $16$ | $65536$ |

Bốn hàm một biến là hằng $0$, hằng $1$, đồng nhất $f(x)=x$ và phủ định $f(x)=\neg x$.

Các hàm hai biến không nhất thiết phụ thuộc thật sự vào cả hai biến. Chẳng hạn, $f(a,b)=a$ vẫn là một hàm từ $\mathbb B^2$ về $\mathbb B$, với cột đầu ra `0011` theo thứ tự `00,01,10,11`.

### Trường hợp không có biến

Nếu cho phép $n=0$, tập $\mathbb B^0$ có một phần tử là bộ rỗng. Có hai hàm trên miền đó, tương ứng hai hằng $0,1$. Công thức vẫn cho

$$
2^{2^0}=2.
$$

Đây là trường hợp biên hữu ích khi xem các hằng là những biểu thức không cần đầu vào.

## 6. Khi nào hai biểu thức xác định cùng một hàm?

Với cùng danh sách biến, hai biểu thức $E,F$ tương đương nếu

$$
\forall\mathbf x\in\mathbb B^n,\qquad E(\mathbf x)=F(\mathbf x).
$$

Có thể đặt hai cột kết quả cạnh nhau và so sánh trên mọi hàng.

### 6.1. Ví dụ tương đương

Đặt

$$
E=a\wedge(b\vee c),
$$

$$
F=(a\wedge b)\vee(a\wedge c).
$$

Cả hai cùng có cột đầu ra `00000111`, nên chúng xác định cùng một hàm ba biến. Đây là luật phân phối của đại số Boolean.

Cũng có thể kiểm tra rằng

$$
E\oplus F
$$

luôn bằng $0$: XOR đánh dấu đúng những hàng mà hai đầu ra khác nhau.

### 6.2. Một hàng khác nhau là đủ bác bỏ

So sánh

$$
E=a\vee(b\wedge c)
$$

với

$$
G=(a\vee b)\wedge c.
$$

Ở đầu vào $(a,b,c)=(1,0,0)$:

$$
E=1\vee(0\wedge0)=1,
$$

$$
G=(1\vee0)\wedge0=0.
$$

Vậy hai hàm khác nhau. Không cần lập toàn bộ bảng để bác bỏ tương đương khi đã có một phản ví dụ.

### 6.3. Miền phải giống nhau khi nói hai hàm bằng nhau

Hàm $f:\mathbb B\to\mathbb B$, $f(x)=x$, và hàm $g:\mathbb B^2\to\mathbb B$, $g(x,y)=x$, không có cùng miền nên không phải cùng một hàm theo nghĩa tập hợp.

Ta có thể mở rộng $f$ thành một hàm hai biến bỏ qua biến thứ hai rồi mới so sánh. Việc viết rõ miền tránh nhầm giữa “cùng cách tính” và “cùng hàm với cùng đầu vào”.

## 7. Đọc các tính chất logic từ bảng

### 7.1. Hằng đúng và hằng sai

Một biểu thức là hằng đúng, hay tautology, nếu mọi hàng đều cho $1$. Ví dụ:

$$
a\vee\neg a.
$$

Một biểu thức là hằng sai, hay contradiction, nếu mọi hàng đều cho $0$. Ví dụ:

$$
a\wedge\neg a.
$$

### 7.2. Có thể thỏa mãn

Biểu thức có thể thỏa mãn nếu có ít nhất một đầu vào cho kết quả $1$.

Chẳng hạn $a\wedge b$ có thể thỏa mãn tại $(1,1)$, nhưng không phải hằng đúng. Hai khái niệm dùng các lượng từ khác nhau:

$$
\exists\mathbf x:\ f(\mathbf x)=1
$$

và

$$
\forall\mathbf x:\ f(\mathbf x)=1.
$$

### 7.3. Quan hệ kéo theo

Mọi đầu vào làm $E$ đúng cũng làm $F$ đúng khi và chỉ khi không có hàng nào cho

$$
E=1,\qquad F=0.
$$

Tương đương, $E\wedge\neg F$ luôn bằng $0$, hoặc $E\Rightarrow F$ luôn bằng $1$.

Ví dụ $a\wedge b$ kéo theo $a$, vì mỗi hàng có cả hai đầu vào đúng đều có $a$ đúng. Chiều ngược lại sai tại $(a,b)=(1,0)$.

Bảng giá trị giúp chuyển các phát biểu logic thành điều kiện chính xác trên những hàng tồn tại hoặc không tồn tại.

## 8. Biến hình thức và biến thiết yếu

Một biến $x_i$ là **thiết yếu** đối với hàm $f$ nếu tồn tại hai đầu vào chỉ khác nhau ở tọa độ $i$ nhưng cho hai đầu ra khác nhau.

Điều kiện này chỉ đòi hỏi **có một hoàn cảnh** mà đổi biến làm đổi kết quả. Nó không đòi hỏi đổi biến luôn làm đổi kết quả.

### Ví dụ với AND

Trong $f(a,b)=a\wedge b$, biến $a$ thiết yếu vì:

$$
f(0,1)=0,\qquad f(1,1)=1.
$$

Khi $b=0$, đổi $a$ không làm kết quả đổi, nhưng điều đó không phủ nhận tính thiết yếu của $a$.

### Ví dụ biến không ảnh hưởng

Xét

$$
f(a,b)=a\vee(b\wedge\neg b).
$$

Vì $b\wedge\neg b=0$, hàm bằng $a$. Các cặp hàng chỉ khác $b$ luôn có cùng đầu ra. Biến $b$ xuất hiện trong biểu thức nhưng không thiết yếu đối với hàm.

Trong hàm $a\wedge(b\vee c)$, cả ba biến đều thiết yếu. Có thể kiểm tra từng biến bằng cách cố định hai biến còn lại sao cho thay đổi của biến đang xét được truyền tới đầu ra.

Phân biệt này có ích khi loại bỏ điều kiện dư thừa hoặc xác định thông tin nào thực sự cần cung cấp cho một phép tính.

## 9. Khôi phục một biểu thức từ bảng

Mỗi hàng đầu vào có thể được nhận diện bằng một biểu thức AND các biến hoặc phủ định của chúng.

Ví dụ, hàng $(a,b,c)=(1,0,1)$ được nhận diện bởi

$$
a\wedge\neg b\wedge c.
$$

Biểu thức này bằng $1$ đúng tại hàng đó và bằng $0$ ở các hàng khác.

Để tạo một biểu thức cho hàm đã cho:

1. Với mỗi hàng có đầu ra $1$, lập một biểu thức nhận diện hàng ấy.
2. OR tất cả những biểu thức nhận diện đó.

Với hàm $a\wedge(b\vee c)$, các hàng cho $1$ là `101`, `110`, `111`, nên một biểu thức tương ứng là

$$
(a\wedge\neg b\wedge c)
\vee(a\wedge b\wedge\neg c)
\vee(a\wedge b\wedge c).
$$

Nó dài hơn biểu thức ban đầu nhưng xác định cùng hàm. Nhờ các luật Boolean, có thể rút gọn về

$$
a\wedge(b\vee c).
$$

Nếu không có hàng nào cho $1$, dùng hằng $0$. Nếu mọi hàng cho $1$, có thể dùng hằng $1$.

Cách xây dựng này chứng minh rằng mọi hàm Boolean hữu hạn biến đều có thể được biểu diễn bằng AND, OR, NOT và các hằng. Số biểu thức cú pháp có thể rất lớn, nhưng số hành vi khác nhau với $n$ biến vẫn chỉ là $2^{2^n}$.

## 10. Sinh bảng một cách có hệ thống

Có thể xem số hàng từ $0$ đến $2^n-1$ là những số nhị phân $n$ bit.

Mã giả dưới đây dùng biến đầu tiên làm bit cao nhất:

```text
truthTable(function, n):
    for row from 0 to 2^n - 1:
        input = new array of n Boolean values

        for i from 0 to n - 1:
            bit = (row >> (n - 1 - i)) AND 1
            input[i] = (bit == 1)

        output = function(input)
        print input, output
```

Nếu in cả đầu vào, cách này không phụ thuộc vào trí nhớ về quy luật đổi cột. Mỗi số hàng tương ứng chính xác một bộ bit.

### Ví dụ Java cho ba biến

```java
for (int row = 0; row < 8; row++) {
    boolean a = (row & 4) != 0;
    boolean b = (row & 2) != 0;
    boolean c = (row & 1) != 0;

    boolean result = a && (b || c);

    System.out.printf(
        "%d %d %d | %d%n",
        a ? 1 : 0,
        b ? 1 : 0,
        c ? 1 : 0,
        result ? 1 : 0
    );
}
```

Đây là phép duyệt một miền hữu hạn đã biết. Khi tổng quát hóa sang nhiều biến, cần xét giới hạn kiểu số của phép tính $2^n$ và số hàng cần lưu hoặc in, thay vì chỉ thay số $8$ bằng một phép dịch bit có thể vượt độ rộng kiểu.

## 11. Chi phí và giới hạn của bảng đầy đủ

Nếu một lần đánh giá hàm tốn $C_f$, riêng việc tính các đầu ra cần

$$
O(2^nC_f)
$$

thời gian. In cả $n$ bit đầu vào trên mỗi hàng còn cần lượng đầu ra cỡ

$$
O(n2^n).
$$

Nếu lưu bảng đầy đủ, bộ nhớ tăng tương ứng. Nếu chỉ lưu cột kết quả và đã biết thứ tự hàng, cần $2^n$ bit cho một đầu ra, chưa tính cấu trúc lưu trữ. Nếu phát từng hàng rồi bỏ đi, có thể tránh giữ toàn bộ bảng trong bộ nhớ.

| $n$ | Số hàng $2^n$ |
|---|---|
| $3$ | $8$ |
| $10$ | $1024$ |
| $20$ | $1048576$ |
| $30$ | $1073741824$ |

Bảng đầy đủ là công cụ rất rõ ràng cho số biến nhỏ. Khi số biến tăng, chứng minh bằng luật đại số hoặc các cấu trúc biểu diễn khác có thể phù hợp hơn. Việc một biểu thức viết ngắn không làm miền đầu vào đầy đủ có ít hàng hơn.

## 12. Một số đặc điểm có thể nhận diện từ bảng

### 12.1. Hàm đơn điệu

Dùng thứ tự $0\le1$ theo từng tọa độ. Hàm $f$ đơn điệu nếu

$$
\mathbf x\preceq\mathbf y
\quad\Longrightarrow\quad
f(\mathbf x)\le f(\mathbf y).
$$

Nói cách khác, đổi một số đầu vào từ $0$ lên $1$ mà không đổi đầu vào nào từ $1$ xuống $0$ không được làm đầu ra đi từ $1$ xuống $0$.

AND, OR và hàm $a\wedge(b\vee c)$ đều đơn điệu. NOT không đơn điệu. XOR cũng không đơn điệu, vì

$$
(0,1)\preceq(1,1),
$$

nhưng XOR lần lượt cho $1$ và $0$.

Không thể kiểm tra tính đơn điệu bằng cách chỉ nhìn cột kết quả có tăng theo số thứ tự hàng hay không. Hai hàng liên tiếp theo thứ tự nhị phân có thể không so sánh được theo thứ tự từng tọa độ, chẳng hạn `011` và `100`.

### 12.2. Hàm đối xứng theo biến

Một hàm đối xứng nếu hoán vị các đầu vào không làm thay đổi kết quả. Ví dụ AND, OR và hàm “ít nhất hai trong ba đầu vào đúng” đều đối xứng.

Hàm $a\wedge(b\vee c)$ không đối xứng theo cả ba biến: các đầu vào `011` và `101` đều có hai bit $1$, nhưng kết quả lần lượt là $0$ và $1$.

### 12.3. Số hàng đúng không tự là xác suất trong mọi mô hình

XOR hai biến có hai hàng đúng trong bốn hàng; AND hai biến có một hàng đúng. Nếu bốn đầu vào được chọn đồng xác suất thì xác suất đầu ra đúng lần lượt là $1/2$ và $1/4$.

Nếu các đầu vào không đồng xác suất, cần gán xác suất cho từng hàng rồi cộng xác suất của những hàng cho $1$. Bảng giá trị mô tả hàm, không tự quy định cách dữ liệu đầu vào được phân phối.

## 13. Nhiều đầu ra và đặc tả chưa đầy đủ

### 13.1. Một hệ nhiều đầu ra là một bộ các hàm

Một ánh xạ

$$
F:\mathbb B^n\to\mathbb B^m
$$

có $m$ hàm thành phần:

$$
F(\mathbf x)=(f_1(\mathbf x),\ldots,f_m(\mathbf x)).
$$

Bảng vẫn có $2^n$ hàng, nhưng có $m$ cột đầu ra.

Ví dụ bộ cộng hai bit không có bit nhớ đầu vào:

| $a$ | $b$ | Bit tổng $s=a\oplus b$ | Bit nhớ $c=a\wedge b$ |
|---|---|---|---|
| $0$ | $0$ | $0$ | $0$ |
| $0$ | $1$ | $1$ | $0$ |
| $1$ | $0$ | $1$ | $0$ |
| $1$ | $1$ | $0$ | $1$ |

Hai bit đầu ra thỏa đẳng thức số nguyên

$$
a+b=s+2c.
$$

Bit tổng và bit nhớ là hai hàm Boolean khác nhau trên cùng miền đầu vào.

### 13.2. Dấu “không quan tâm” không phải giá trị Boolean thứ ba

Một đặc tả đôi khi dùng dấu `-` để nói rằng đầu ra ở một số hàng chưa bị ràng buộc hoặc đầu vào đó không xuất hiện trong mô hình đang xét.

Dấu này không tự trở thành phần tử mới của $\mathbb B$. Một hàm Boolean đầy đủ cuối cùng vẫn phải cho $0$ hoặc $1$ ở mỗi hàng.

Nếu có $d$ hàng đầu ra chưa xác định độc lập, có $2^d$ cách hoàn thiện cột đầu ra. Hai hàm có thể giống nhau trên tập đầu vào được quan tâm nhưng khác nhau ở những hàng còn lại; khi đó chúng chưa bằng nhau trên toàn bộ $\mathbb B^n$.

Cũng cần phân biệt với một hệ logic thực sự có giá trị “không biết”. Hệ đó có miền chân trị và bảng phép toán khác với mô hình hai giá trị của bài.

## 14. Các lỗi thường gặp

| Lỗi | Cách sửa |
|---|---|
| Viết $n$ biến nhưng chỉ lập $2n$ hàng | Số hàng đúng là $2^n$. |
| Đếm số hàm bằng $2^n$ | Có $2^n$ đầu vào và $2^{2^n}$ cách chọn cột đầu ra. |
| Đổi thứ tự biến nhưng giữ nguyên chuỗi kết quả | Phải đổi thứ tự hàng tương ứng hoặc ghi lại quy ước. |
| Thấy hai biểu thức đúng ở vài hàng rồi kết luận tương đương | Cần mọi hàng hoặc một chứng minh tổng quát. |
| Biến xuất hiện trong biểu thức nên chắc chắn thiết yếu | Cần tìm cặp đầu vào chỉ khác biến đó và có đầu ra khác nhau. |
| Hàm có một hàng đúng nên là hằng đúng | Một hàng đúng chỉ chứng minh có thể thỏa mãn. |
| Đầu ra tăng theo số thứ tự hàng nên đó là định nghĩa đơn điệu | Đơn điệu xét thứ tự theo từng tọa độ, không phải thứ tự số nguyên của mã hàng. |
| Dấu `-` trong đặc tả là một giá trị Boolean | Đó là thông tin về ràng buộc hoặc mức độ hoàn thiện của bảng. |

Một hàm Boolean toán học là xác định và không phụ thuộc lịch sử. Nếu đầu ra chương trình còn phụ thuộc trạng thái ẩn, cần đưa các bit trạng thái ấy vào đầu vào mô hình. Chỉ liệt kê những biến đang nhìn thấy có thể chưa tạo thành một bảng hàm đầy đủ.

## 15. Bài tập tự kiểm tra

### Bài 1: Số hàng và số hàm

Với bốn biến Boolean, có bao nhiêu hàng trong bảng và bao nhiêu hàm khác nhau?

**Lời giải:** Có $2^4=16$ hàng và $2^{16}=65536$ hàm.

### Bài 2: Lập bảng hai biến

Lập cột kết quả của $f(a,b)=a\wedge\neg b$ theo thứ tự hàng `00,01,10,11`.

**Lời giải:** Cột kết quả là `0010`. Hàm chỉ đúng tại đầu vào $(1,0)$.

### Bài 3: Kiểm tra tương đương

Hai biểu thức $a\vee\neg a$ và $1$ có xác định cùng một hàm một biến không?

**Lời giải:** Có. Với $a=0$ hoặc $a=1$, biểu thức đầu đều bằng $1$.

### Bài 4: Tìm biến không thiết yếu

Trong $f(a,b,c)=(a\wedge b)\vee(a\wedge\neg b)$, những biến nào thiết yếu?

**Lời giải:** Biểu thức rút gọn thành $a$. Chỉ $a$ thiết yếu; $b,c$ không thiết yếu. Biến $c$ không xuất hiện, còn $b$ xuất hiện nhưng ảnh hưởng đã triệt tiêu.

### Bài 5: Khôi phục biểu thức từ một cột

Với thứ tự `00,01,10,11`, cột đầu ra là `0110`. Hãy viết một biểu thức cho hàm.

**Lời giải:** Hai hàng đúng là `01` và `10`, nên

$$
f(a,b)=(\neg a\wedge b)\vee(a\wedge\neg b)=a\oplus b.
$$

### Bài 6: Tìm phản ví dụ

Bác bỏ khẳng định $a\vee b=a\oplus b$ với mọi đầu vào.

**Lời giải:** Tại $(1,1)$, OR bằng $1$ nhưng XOR bằng $0$.

### Bài 7: Phân biệt đơn điệu với thứ tự hàng

Hàm chiếu $f(a,b)=a$ có đơn điệu không? Hàm chiếu $g(a,b)=b$ có đơn điệu không, dù cột kết quả của nó là `0101`?

**Lời giải:** Cả hai đều đơn điệu theo thứ tự từng tọa độ. Nếu mọi tọa độ chỉ tăng từ $0$ lên $1$, tọa độ được chiếu cũng không giảm. Cột `0101` có một lần giảm khi đi từ hàng `01` sang `10`, nhưng hai đầu vào ấy không so sánh được theo từng tọa độ.

## 16. Cách dùng bảng giá trị trong lập luận

Trước hết xác định danh sách biến, miền đầu vào hai giá trị và quy ước thứ tự hàng. Sau đó liệt kê đầy đủ các đầu vào, tính các biểu thức con và đọc cột kết quả như một mô tả của hàm.

Bảng giúp kiểm tra tương đương, tìm phản ví dụ, đếm nghiệm và phát hiện biến dư thừa. Khi số biến lớn, chi phí $2^n$ khiến việc biểu diễn và chứng minh cần được lựa chọn thận trọng. Giá trị chính của bảng là tính đầy đủ và minh bạch trên một miền hữu hạn, đồng thời tạo cầu nối giữa biểu thức logic, hành vi chương trình và mô hình hàm trong toán học.