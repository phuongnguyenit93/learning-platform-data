# Bất biến và cách phát hiện đại lượng được bảo toàn

Một quá trình có thể thay đổi nhiều thành phần của trạng thái nhưng vẫn giữ nguyên một điều gì đó. Chuyển một viên bi từ hộp này sang hộp khác không đổi tổng số bi. Hoán đổi hai phần tử của mảng không đổi số lần xuất hiện của từng giá trị. Một phép biến đổi có thể đổi số lượng cụ thể nhưng giữ nguyên tính chẵn lẻ.

Những tính chất không bị phá vỡ bởi các thao tác được phép gọi là **bất biến**. Khi tìm được một đại lượng có giá trị không đổi, ta có một cách đặc biệt hữu ích để tạo bất biến: giá trị hiện tại luôn bằng giá trị ban đầu.

Bất biến giúp chứng minh thuật toán giữ được điều kiện đúng, phát hiện trạng thái không thể đạt và tìm ra cấu trúc ẩn sau những phép biến đổi rời rạc.

## 1. Trạng thái, thao tác và bất biến

Gọi $S$ là tập trạng thái. Viết:

$$
s\longrightarrow s'
$$

nếu một thao tác hợp lệ có thể biến trạng thái $s$ thành $s'$.

Một tính chất $Inv(s)$ là bất biến đối với quá trình bắt đầu tại $s_0$ nếu nó đúng ở mọi trạng thái đạt được từ $s_0$.

Cách chứng minh quen thuộc gồm:

1. **Khởi tạo:** $Inv(s_0)$ đúng.
2. **Bảo toàn:** với mọi bước hợp lệ đang xét,

$$
Inv(s)\land(s\longrightarrow s')
\rightarrow Inv(s').
$$

Khi đó, theo quy nạp trên số bước, $Inv$ đúng sau mọi số bước hữu hạn.

Nếu có nhiều trạng thái ban đầu được phép, bước khởi tạo phải đúng với tất cả các trạng thái đó.

### Bất biến không nhất thiết là một con số không đổi

Ví dụ, “mọi số lượng đều không âm” có thể là bất biến dù các số lượng liên tục thay đổi.

Một **đại lượng được bảo toàn** là hàm $F$ trên trạng thái sao cho:

$$
s\longrightarrow s'
\quad\Rightarrow\quad
F(s')=F(s).
$$

Khi đó ta có bất biến:

$$
F(s)=F(s_0)
$$

trên mọi trạng thái đạt được.

Vì vậy, đại lượng bảo toàn là một cách xây dựng bất biến. Khái niệm bất biến còn bao gồm các điều kiện, bất đẳng thức và quan hệ giữa nhiều thành phần trạng thái.

## 2. Ví dụ đầu tiên: chuyển bi giữa hai hộp

Trạng thái là cặp số nguyên không âm:

$$
s=(a,b),
$$

trong đó $a,b$ là số bi trong hai hộp.

Thao tác duy nhất được phép là chuyển một bi từ hộp A sang hộp B:

$$
(a,b)\longrightarrow(a-1,b+1),
\qquad a\ge1.
$$

### 2.1. Tổng số bi được bảo toàn

Đặt:

$$
F(a,b)=a+b.
$$

Sau một bước:

$$
F(a-1,b+1)
=(a-1)+(b+1)
=a+b
=F(a,b).
$$

Vậy tổng số bi không đổi.

Nếu bắt đầu tại $(5,5)$, mọi trạng thái đạt được đều thỏa:

$$
a+b=10.
$$

Trạng thái $(3,8)$ có tổng 11 nên không thể đạt được.

### 2.2. Tính không âm cũng là bất biến

Trước thao tác, $a,b\ge0$. Điều kiện áp dụng $a\ge1$ bảo đảm $a-1\ge0$, còn $b+1\ge0$.

Do đó “cả hai hộp đều có số bi không âm” được bảo toàn. Các giá trị $a,b$ không cố định, nhưng vị từ không âm vẫn đúng.

### 2.3. Điều kiện bảo toàn chưa đủ để kết luận đạt được

Trạng thái $(7,3)$ có tổng 10 và cả hai số không âm. Tuy nhiên, nó không thể đạt từ $(5,5)$ bằng thao tác đã cho, vì $a$ chỉ giảm, không thể tăng từ 5 lên 7.

Ngược lại, $(0,10)$ đạt được sau năm lần chuyển.

Bất biến tổng cho một **điều kiện cần** của khả năng đạt được. Để chứng minh một trạng thái đạt được, cần đưa ra chuỗi thao tác hoặc lập luận khác bảo đảm có chuỗi như vậy.

## 3. Tìm đại lượng bảo toàn bằng cách tính độ thay đổi

Với một ứng viên $F$, tính:

$$
\Delta F=F(s')-F(s).
$$

- Nếu $\Delta F=0$ với mọi thao tác hợp lệ, $F$ được bảo toàn.
- Nếu $\Delta F$ không luôn bằng 0, $F$ không được bảo toàn chính xác.
- Nếu $\Delta F$ luôn là bội của một số $m$, phần dư của $F$ modulo $m$ được bảo toàn.

Trong ví dụ chuyển bi:

| Ứng viên | Độ thay đổi sau một bước | Kết luận |
|---|---:|---|
| $a+b$ | $-1+1=0$ | Được bảo toàn |
| $a-b$ | $-1-1=-2$ | Không giữ nguyên giá trị |
| Phần dư của $a-b$ khi chia 2 | Thay đổi bởi bội của 2 | Được bảo toàn |

Các thao tác thường làm lộ những phần tăng và giảm có thể triệt tiêu nhau. Đây là lý do nên viết thao tác bằng công thức trước khi đoán bất biến.

Phải kiểm tra **mọi loại thao tác**, kèm điều kiện được phép áp dụng. Một ứng viên giữ nguyên trong loại thao tác đầu nhưng bị loại thứ hai làm đổi thì chưa phải đại lượng bảo toàn của toàn quá trình.

## 4. Tổng có trọng số: khi tổng thông thường không giữ nguyên

Giả sử trạng thái $(a,b,c)$ ghi số lượng ba loại tài nguyên A, B, C. Có hai phép chuyển đổi:

1. Đổi 2 đơn vị A thành 1 đơn vị B:

$$
(a,b,c)\longrightarrow(a-2,b+1,c),
\qquad a\ge2.
$$

2. Đổi 3 đơn vị B thành 1 đơn vị C:

$$
(a,b,c)\longrightarrow(a,b-3,c+1),
\qquad b\ge3.
$$

Tổng $a+b+c$ giảm lần lượt 1 hoặc 2, nên không được bảo toàn.

### 4.1. Đặt một ứng viên có hệ số chưa biết

Thử:

$$
F(a,b,c)=\alpha a+\beta b+\gamma c.
$$

Để phép chuyển thứ nhất giữ nguyên $F$, cần:

$$
-2\alpha+\beta=0.
$$

Để phép chuyển thứ hai giữ nguyên $F$, cần:

$$
-3\beta+\gamma=0.
$$

Chọn $\alpha=1$, ta được:

$$
\beta=2,\qquad\gamma=6.
$$

Vậy ứng viên là:

$$
F(a,b,c)=a+2b+6c.
$$

### 4.2. Xác minh

Với phép chuyển thứ nhất:

$$
(a-2)+2(b+1)+6c=a+2b+6c.
$$

Với phép chuyển thứ hai:

$$
a+2(b-3)+6(c+1)=a+2b+6c.
$$

Cả hai đều giữ nguyên $F$.

Có thể hiểu 1 đơn vị B tương ứng 2 đơn vị A, còn 1 đơn vị C tương ứng 3 đơn vị B, tức 6 đơn vị A. Trọng số biểu diễn một lượng tài nguyên quy đổi chung.

### 4.3. Dùng để kiểm tra mục tiêu

Từ trạng thái $(6,0,0)$, giá trị bảo toàn bằng 6.

- Mục tiêu $(0,0,1)$ cũng có giá trị 6. Thực tế có thể đổi ba lần A thành B rồi đổi một lần B thành C.
- Mục tiêu $(0,1,1)$ có giá trị $2+6=8$, nên không thể đạt được.

Việc giải các phương trình hệ số giúp phát hiện bất biến có trọng số mà tổng thông thường không cho thấy.

Nghiệm mọi hệ số đều bằng 0 cũng tạo một hàm bảo toàn, nhưng không phân biệt được trạng thái nào. Mục tiêu là tìm đại lượng vừa bảo toàn vừa cung cấp thông tin hữu ích cho bài toán.

## 5. Tính chẵn lẻ: giữ lại thông tin khi số lượng thay đổi

Xét chuỗi nhị phân dài cố định $n$. Mỗi thao tác lật đúng hai vị trí phân biệt: `0` thành `1`, hoặc `1` thành `0`.

Gọi $w(s)$ là số bit `1` trong chuỗi.

Một bước có ba khả năng:

| Hai bit trước khi lật | Độ thay đổi số bit `1` |
|---|---:|
| `00` | $+2$ |
| `11` | $-2$ |
| `01` hoặc `10` | $0$ |

Số bit `1` không được bảo toàn chính xác. Nhưng mọi thay đổi đều chẵn, nên:

$$
w(s)\bmod2
$$

được bảo toàn.

Từ chuỗi:

```text
0000
```

không thể đạt:

```text
1000
```

vì số bit `1` chuyển từ chẵn sang lẻ.

Chuỗi `1100` có thể đạt bằng cách lật hai vị trí đầu. Với một mục tiêu cụ thể khác có cùng tính chẵn lẻ, riêng kết quả “cùng chẵn lẻ” mới cho biết mục tiêu không bị bất biến này loại trừ; muốn kết luận đạt được cần chứng minh thêm.

Bất biến chẵn lẻ thường hữu ích khi mỗi thao tác thay đổi đại lượng bởi một số chẵn, hoặc khi trạng thái có thể chia thành hai lớp màu hay hai loại vị trí.

## 6. Tổng quát hóa sang phần dư modulo m

Hai số nguyên $u,v$ có cùng phần dư khi chia cho $m>0$ khi và chỉ khi $u-v$ chia hết cho $m$. Ký hiệu:

$$
u\equiv v\pmod m.
$$

Nếu mọi thao tác làm đại lượng $F$ thay đổi bởi một bội của $m$, thì:

$$
F(s')\equiv F(s)\pmod m.
$$

Vì vậy lớp phần dư được bảo toàn.

### Ví dụ

Trạng thái là một số nguyên không âm $x$. Ta được phép:

- thay $x$ bằng $x+6$;
- thay $x$ bằng $x-9$ nếu $x\ge9$.

Các thay đổi $+6$ và $-9$ đều chia hết cho 3, nên $x\bmod3$ không đổi.

Từ $x=4$, không thể đạt $x=8$ vì:

$$
4\equiv1\pmod3,
\qquad
8\equiv2\pmod3.
$$

Ở đây, chính $x$ thay đổi. Đối tượng giữ nguyên là phần dư của nó. Nêu rõ đang bảo toàn giá trị nào giúp tránh phát biểu sai rằng “$x$ là bất biến”.

Khi quan sát các mức tăng giảm, có thể thử một môđun cùng chia hết mọi độ thay đổi. Môđun càng phân biệt được nhiều lớp trạng thái thì có thể cung cấp thông tin mạnh hơn, nhưng vẫn phải kiểm tra toàn bộ thao tác.

## 7. Tô màu để làm lộ đại lượng bảo toàn

Một bài toán hình học rời rạc có thể khó nhìn dưới dạng tổng số ô, nhưng trở nên rõ khi chia ô thành các màu.

### 7.1. Bàn cờ mất hai góc đối diện

Xét bàn cờ $8\times8$, tô đen trắng xen kẽ. Mỗi màu có 32 ô.

Bỏ hai ô góc đối diện $(1,1)$ và $(8,8)$. Nếu ô có tổng tọa độ chẵn được tô đen, cả hai góc này đều đen. Phần còn lại có:

$$
30\text{ ô đen},\qquad32\text{ ô trắng}.
$$

Mỗi quân đôminô phải phủ đúng hai ô kề cạnh, không chồng lấn và không phủ ô đã bỏ.

### 7.2. Chọn đại lượng

Gọi $B,W$ là số ô đen và trắng chưa được phủ. Đặt:

$$
D=B-W.
$$

Hai ô kề cạnh luôn khác màu. Mỗi quân đôminô phủ một ô đen và một ô trắng, nên:

$$
(B,W)\longrightarrow(B-1,W-1).
$$

Do đó:

$$
D_{new}=(B-1)-(W-1)=B-W=D.
$$

### 7.3. So sánh đầu và đích

| Trạng thái | Ô đen chưa phủ | Ô trắng chưa phủ | $D$ |
|---|---:|---:|---:|
| Ban đầu | 30 | 32 | $-2$ |
| Sau $k$ quân hợp lệ | $30-k$ | $32-k$ | $-2$ |
| Phủ kín nếu thực hiện được | 0 | 0 | 0 |

Giá trị $D$ phải giữ nguyên, nhưng trạng thái phủ kín đòi giá trị khác ban đầu. Vì vậy không thể phủ kín.

Số ô còn lại là 62, một số chẵn, nên kiểm tra diện tích đơn thuần không phát hiện trở ngại. Tô màu bổ sung thông tin về cách một quân buộc phải tương tác với các loại ô.

## 8. Hoán đổi bảo toàn đa tập giá trị

Trong sắp xếp mảng, các phần tử thay vị trí nhưng phải giữ nguyên những giá trị ban đầu và số lần xuất hiện của chúng.

Gọi:

$$
count(A,v)=\text{số vị trí trong mảng }A\text{ có giá trị }v.
$$

Sau một phép hoán đổi hai vị trí, với mọi $v$:

$$
count(A_{after},v)=count(A_{before},v).
$$

Thật vậy, hai vị trí chỉ đổi giá trị cho nhau; các vị trí còn lại giữ nguyên. Không có giá trị nào được thêm hoặc mất.

Do đó, sau mọi chuỗi hoán đổi hoàn chỉnh:

$$
\forall v:\quad count(A,v)=count(A_{initial},v).
$$

Đây là bảo toàn **đa tập**, tức tập hợp có tính đến số lần lặp.

### 8.1. Tại sao chỉ kiểm tra tổng là quá yếu?

Hai mảng:

```text
[1, 2, 3]
[0, 3, 3]
```

đều có tổng 6 nhưng không có cùng đa tập giá trị.

Hai mảng:

```text
[1, 1, 2]
[1, 2, 2]
```

có cùng tập giá trị phân biệt là $\{1,2\}$, nhưng số lần xuất hiện khác nhau.

Một đặc tả sắp xếp thường cần cả:

1. Kết quả có thứ tự mong muốn.
2. Kết quả giữ nguyên đa tập đầu vào.

Nếu chỉ chứng minh có thứ tự, một hàm trả toàn số 0 có thể tạo dãy không giảm mà vẫn không sắp xếp đúng dữ liệu.

### 8.2. Chọn đúng ranh giới của thao tác

Một hoán đổi có thể được cài đặt bằng ba lệnh:

```text
temp = A[i]
A[i] = A[j]
A[j] = temp
```

Đa tập của riêng mảng được giữ nguyên sau khi cả phép hoán đổi hoàn tất. Ở giữa ba lệnh, mảng có thể tạm thời chứa hai bản sao của một giá trị, trong khi giá trị còn lại đang nằm trong `temp`.

Vì vậy phải nói rõ bất biến được yêu cầu ở đầu vòng lặp, sau mỗi phép hoán đổi hoàn chỉnh hay sau từng lệnh. Mức chi tiết của quan hệ chuyển trạng thái là một phần của mô hình chứng minh.

## 9. Một quy trình phát hiện bất biến

### Bước 1: Mô tả trạng thái bằng các biến phù hợp

Tùy bài toán, có thể dùng số lượng từng loại, vị trí, chuỗi bit, màu ô hoặc số lần xuất hiện của giá trị.

Nếu chỉ ghi tổng số đối tượng, có thể đánh mất thông tin cần thiết để tìm bất biến mạnh hơn.

### Bước 2: Viết mọi thao tác và điều kiện áp dụng

Ví dụ:

$$
(a,b,c)\rightarrow(a-2,b+1,c),\qquad a\ge2.
$$

Công thức cho thấy chính xác thành phần nào tăng và giảm.

### Bước 3: Thử các nhóm ứng viên

| Cấu trúc thao tác | Ứng viên thường đáng thử |
|---|---|
| Chuyển đối tượng giữa các nhóm | Tổng số lượng |
| Đổi nhiều đối tượng loại này lấy loại khác | Tổng có trọng số |
| Thêm, bớt hoặc lật theo từng nhóm | Chẵn lẻ, phần dư modulo một số |
| Hoán đổi hoặc sắp xếp lại | Đa tập, số lần xuất hiện |
| Di chuyển trên lưới | Màu ô, tính chẵn lẻ của tọa độ |
| Đổi dấu hoặc hoán vị tọa độ | Tổng bình phương hoặc biểu thức đối xứng |

Đây là gợi ý tìm kiếm, không phải bảo đảm rằng mọi ứng viên trong bảng đều là bất biến.

### Bước 4: Tính độ thay đổi

Tính $F(s')-F(s)$ hoặc so sánh trực tiếp $F(s')$ với $F(s)$. Nếu cần, giải các điều kiện để tìm hệ số chưa biết.

### Bước 5: Thử một bước có khả năng phá ứng viên

Một thao tác hợp lệ làm ứng viên đổi giá trị đủ để bác bỏ nó. Nên thử các điều kiện biên và mọi loại thao tác, thay vì chỉ kiểm tra một vài chuỗi thuận lợi.

### Bước 6: Chứng minh bảo toàn tổng quát

Lấy trạng thái và thao tác hợp lệ tùy ý. Chứng minh ứng viên giữ nguyên hoặc vị từ bất biến tiếp tục đúng.

### Bước 7: Dùng bất biến đúng mục đích

So sánh trạng thái đầu với mục tiêu, hoặc kết hợp bất biến với điều kiện dừng để suy ra hậu điều kiện của thuật toán.

## 10. Những điều bất biến không tự bảo đảm

### 10.1. Cùng giá trị bất biến chưa đủ cho khả năng đạt được

Trong ví dụ chuyển bi một chiều, $(5,5)$ và $(7,3)$ có cùng tổng nhưng không nối được theo thao tác đã cho.

Một bất biến thường chia trạng thái thành các lớp mà quá trình không thể đi ra ngoài. Bên trong một lớp, vẫn có thể có những trở ngại khác.

### 10.2. Bất biến không tự chứng minh kết thúc

Trong bài lật hai bit:

```text
0000 -> 1100 -> 0000 -> 1100 -> ...
```

tính chẵn lẻ luôn được bảo toàn nhưng quá trình có thể lặp mãi.

Để chứng minh kết thúc, thường cần một đại lượng khác giảm nghiêm ngặt trong một miền không cho phép giảm vô hạn. Đại lượng giảm để chứng minh kết thúc và đại lượng giữ nguyên có vai trò khác nhau.

### 10.3. Bất biến quá yếu có thể không giúp giải bài

Hàm hằng $F(s)=0$ luôn được bảo toàn, nhưng không phân biệt trạng thái đầu và mục tiêu.

Giữ nguyên tổng có thể chưa đủ cho sắp xếp; giữ nguyên đa tập cung cấp thông tin cần thiết hơn. Việc chọn bất biến phải bám vào kết luận cần đạt, không chỉ vào khả năng tìm được một điều đúng.

### 10.4. Một quy tắc mới có thể phá bất biến cũ

Nếu ngoài hoán đổi còn cho phép xóa phần tử, đa tập không còn được bảo toàn. Nếu phép lật bit được đổi thành lật một bit, tính chẵn lẻ số bit `1` không còn giữ nguyên.

Khi tập thao tác thay đổi, chứng minh bảo toàn phải được đối chiếu lại với mọi thao tác được phép.

## 11. Bài tập tự kiểm tra

### Bài 1: Tổng chưa đủ

Trạng thái $(x,y)$ gồm hai số nguyên không âm. Mỗi bước chuyển 2 đơn vị từ $y$ sang $x$:

$$
(x,y)\rightarrow(x+2,y-2),\qquad y\ge2.
$$

Từ $(1,5)$ có đạt $(2,4)$ không?

**Gợi ý đáp án:** cả hai có tổng 6, nhưng $x$ luôn tăng bởi 2 nên tính chẵn lẻ của $x$ được bảo toàn. Ban đầu $x$ lẻ, mục tiêu $x$ chẵn; vì vậy không thể đạt.

### Bài 2: Tìm trọng số

Mỗi bước đổi 3 đơn vị A thành 2 đơn vị B. Tìm một tổng có trọng số được bảo toàn.

**Gợi ý đáp án:** đặt $F(a,b)=\alpha a+\beta b$. Cần $-3\alpha+2\beta=0$. Chọn $\alpha=2$, $\beta=3$, được $F=2a+3b$.

### Bài 3: Phản ví dụ cho ứng viên bất biến

Nếu mỗi thao tác lật đúng ba bit phân biệt, tính chẵn lẻ số bit `1` còn được bảo toàn không?

**Gợi ý đáp án:** không. `000` có 0 bit `1`, còn sau khi lật cả ba bit được `111` có 3 bit `1`. Một bước hợp lệ đã đổi chẵn thành lẻ.

### Bài 4: Sắp xếp và tổng

Một hàm trả mảng tăng không giảm và có cùng tổng với đầu vào. Đã đủ chứng minh đó là kết quả sắp xếp đúng chưa?

**Gợi ý đáp án:** chưa. Đầu vào `[1, 2, 3]` và đầu ra `[0, 3, 3]` có cùng tổng, đầu ra không giảm nhưng thay đổi đa tập. Cần bảo toàn số lần xuất hiện của từng giá trị.

### Bài 5: Hiểu đúng bất biến tô màu

Nếu một vùng ô có số ô đen bằng số ô trắng, riêng bất biến màu có đủ chứng minh phủ được bằng đôminô không?

**Gợi ý đáp án:** chưa. Nó cho biết vùng không bị loại bởi điều kiện cân bằng màu. Muốn chứng minh phủ được, cần một cách xếp cụ thể hoặc một định lý bổ sung có đủ giả thiết cho hình dạng đang xét.

## 12. Cách trình bày một lời giải bằng bất biến

Một bài giải rõ ràng nên nêu:

1. Trạng thái và thao tác hợp lệ là gì.
2. Đại lượng hoặc vị từ nào được đề xuất làm bất biến.
3. Nó đúng hoặc có giá trị nào ở trạng thái ban đầu.
4. Vì sao mỗi loại thao tác bảo toàn nó.
5. Kết luận được suy ra như thế nào từ trạng thái mục tiêu hoặc điều kiện dừng.

Nếu mục tiêu là chứng minh không thể đạt, cần chỉ ra giá trị hoặc tính chất ở mục tiêu mâu thuẫn với bất biến. Nếu mục tiêu là chứng minh thuật toán đúng, cần nối bất biến với hậu điều kiện. Nếu mục tiêu là tìm cách biến đổi, bất biến giúp loại các mục tiêu bất khả thi và định hướng việc tìm một chuỗi thao tác hợp lệ.

Bất biến cho phép nhìn xuyên qua những thay đổi bề mặt của quá trình. Việc mô tả thao tác chính xác, tính độ thay đổi và chọn đúng mức thông tin được bảo toàn giúp biến một bài toán nhiều bước thành một lập luận có thể kiểm tra được.