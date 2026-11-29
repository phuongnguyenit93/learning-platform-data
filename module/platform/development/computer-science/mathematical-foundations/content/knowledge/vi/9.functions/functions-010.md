# Hàm sàn, hàm trần và phần nguyên trong bài toán rời rạc

Nhiều bài toán tạo ra một tỉ số thực nhưng cần câu trả lời nguyên: cần bao nhiêu trang để chứa dữ liệu, có bao nhiêu bội số trong một khoảng, hoặc chọn chỉ số nào làm điểm giữa của một đoạn?

Hai công cụ cơ bản là:

- **Hàm sàn:** lấy số nguyên lớn nhất không vượt quá giá trị đang xét.
- **Hàm trần:** lấy số nguyên nhỏ nhất không nhỏ hơn giá trị đang xét.

Chúng không giống phép làm tròn gần nhất và cũng không luôn giống thao tác bỏ phần thập phân của ngôn ngữ lập trình. Sự khác biệt xuất hiện rõ nhất với số âm và tại các điểm biên.

## 1. Định nghĩa hàm sàn

Với $x\in\mathbb R$, hàm sàn của $x$ là:

$$
\lfloor x\rfloor
=\text{số nguyên lớn nhất không vượt quá }x.
$$

Nếu $m=\lfloor x\rfloor$, đặc trưng chính xác là:

$$
m\le x<m+1.
$$

Ví dụ:

$$
\lfloor2{,}7\rfloor=2,
\qquad
\lfloor2\rfloor=2,
$$

$$
\lfloor-2{,}7\rfloor=-3,
\qquad
\lfloor-0{,}2\rfloor=-1.
$$

Với $x=-2{,}7$, số $-2$ lớn hơn $x$, nên không thể là sàn. Trong các số nguyên không vượt quá $-2{,}7$, số lớn nhất là $-3$.

Hàm sàn ánh xạ:

$$
\lfloor\cdot\rfloor:\mathbb R\to\mathbb Z.
$$

Nó là một hàm bậc thang: trên mỗi khoảng $[m,m+1)$, giá trị bằng $m$.

## 2. Định nghĩa hàm trần

Với $x\in\mathbb R$, hàm trần của $x$ là:

$$
\lceil x\rceil
=\text{số nguyên nhỏ nhất không nhỏ hơn }x.
$$

Nếu $m=\lceil x\rceil$, đặc trưng chính xác là:

$$
m-1<x\le m.
$$

Ví dụ:

$$
\lceil2{,}7\rceil=3,
\qquad
\lceil2\rceil=2,
$$

$$
\lceil-2{,}7\rceil=-2,
\qquad
\lceil-0{,}2\rceil=0.
$$

Với $x=-2{,}7$, số nguyên nhỏ nhất nằm phía trên hoặc bằng $x$ là $-2$.

Trên mỗi khoảng $(m-1,m]$, hàm trần có giá trị $m$.

### Tại số nguyên không có bước dịch thêm

Nếu $x\in\mathbb Z$:

$$
\lfloor x\rfloor=\lceil x\rceil=x.
$$

Hàm trần không có nghĩa “luôn cộng thêm 1”. Với $x$ không nguyên, mới có:

$$
\lceil x\rceil=\lfloor x\rfloor+1.
$$

## 3. Phần nguyên, cắt về 0 và phần lẻ

Thuật ngữ “phần nguyên” có thể được dùng theo những quy ước khác nhau. Trong một số tài liệu nó chỉ hàm sàn; trong lập trình, thao tác bỏ phần thập phân thường cắt về 0.

Vì vậy nên dùng ký hiệu rõ ràng và phân biệt ba phép:

| $x$ | $\lfloor x\rfloor$ | $\lceil x\rceil$ | Cắt phần thập phân về 0 |
|---:|---:|---:|---:|
| $2{,}7$ | 2 | 3 | 2 |
| $2$ | 2 | 2 | 2 |
| $0$ | 0 | 0 | 0 |
| $-0{,}2$ | $-1$ | 0 | 0 |
| $-2$ | $-2$ | $-2$ | $-2$ |
| $-2{,}7$ | $-3$ | $-2$ | $-2$ |

Với số không âm, cắt về 0 trùng hàm sàn. Với số không dương, cắt về 0 trùng hàm trần.

### 3.1. Phần lẻ theo quy ước dùng hàm sàn

Định nghĩa:

$$
frac(x)=x-\lfloor x\rfloor.
$$

Từ đặc trưng của sàn:

$$
0\le frac(x)<1.
$$

Ta có phân rã:

$$
x=\lfloor x\rfloor+frac(x).
$$

Với $x=-2{,}7$:

$$
-2{,}7=-3+0{,}3.
$$

Phần lẻ theo định nghĩa này là $0{,}3$, không phải $-0{,}7$. Giá trị $x$ trừ đi kết quả cắt về 0 là một đại lượng khác khi $x<0$.

### 3.2. Không phải làm tròn gần nhất

Làm tròn gần nhất có mục tiêu giảm khoảng cách tới một số nguyên gần x. Sàn và trần có mục tiêu giữ một phía của bất đẳng thức.

Ví dụ, $2{,}1$ gần 2 hơn 3, nhưng $\lceil2{,}1\rceil=3$. Trong bài toán sức chứa, chọn 2 vì gần hơn có thể khiến không đủ chỗ.

## 4. Các tính chất cơ bản

### 4.1. Giới hạn sai lệch

Với mọi $x\in\mathbb R$:

$$
x-1<\lfloor x\rfloor\le x
\le\lceil x\rceil<x+1.
$$

Sàn và trần cách $x$ ít hơn 1, trừ phía có thể bằng khi $x$ là số nguyên.

### 4.2. Đổi dấu trao đổi sàn và trần

$$
\lceil x\rceil=-\lfloor-x\rfloor,
$$

$$
\lfloor x\rfloor=-\lceil-x\rceil.
$$

Khi đổi dấu, hướng bất đẳng thức đổi. Số nguyên lớn nhất không vượt quá $-x$, sau khi đổi dấu, trở thành số nguyên nhỏ nhất không nhỏ hơn $x$.

Ví dụ:

$$
\lceil-2{,}7\rceil
=-\lfloor2{,}7\rfloor
=-2.
$$

### 4.3. Tịnh tiến bởi số nguyên

Với $k\in\mathbb Z$:

$$
\lfloor x+k\rfloor=\lfloor x\rfloor+k,
$$

$$
\lceil x+k\rceil=\lceil x\rceil+k.
$$

Chẳng hạn, nếu $m\le x<m+1$, cộng $k$ vào được:

$$
m+k\le x+k<m+k+1.
$$

Vậy sàn của $x+k$ là $m+k$.

Giả thiết $k$ nguyên quan trọng. Không thể dùng công thức này như một quy tắc phân phối tùy ý qua phép cộng số thực.

### 4.4. Đơn điệu

Nếu $x\le y$, thì:

$$
\lfloor x\rfloor\le\lfloor y\rfloor,
\qquad
\lceil x\rceil\le\lceil y\rceil.
$$

Bất đẳng thức có thể không nghiêm dù $x<y$. Ví dụ $\lfloor1{,}2\rfloor=\lfloor1{,}8\rfloor=1$.

## 5. Làm tròn trước hay sau khi cộng có thể khác nhau

Nói chung:

$$
\lfloor x+y\rfloor
\ne\lfloor x\rfloor+\lfloor y\rfloor.
$$

Ví dụ:

$$
\lfloor0{,}6+0{,}6\rfloor=1,
$$

nhưng:

$$
\lfloor0{,}6\rfloor+\lfloor0{,}6\rfloor=0.
$$

Ta có giới hạn chính xác:

$$
\lfloor x\rfloor+\lfloor y\rfloor
\le\lfloor x+y\rfloor
\le\lfloor x\rfloor+\lfloor y\rfloor+1.
$$

Để thấy điều này, viết:

$$
x=m+u,\qquad y=n+v,
$$

với $m,n$ nguyên và $0\le u,v<1$. Khi đó $0\le u+v<2$, nên sàn của $u+v$ chỉ có thể là 0 hoặc 1.

Tương tự:

$$
\lceil x\rceil+\lceil y\rceil-1
\le\lceil x+y\rceil
\le\lceil x\rceil+\lceil y\rceil.
$$

Trong tính toán rời rạc, làm tròn từng phần rồi cộng có thể khác làm tròn tổng. Cần chọn thứ tự theo đúng ý nghĩa bài toán.

## 6. Chia có dư bằng hàm sàn

Cho $a\in\mathbb Z$ và $b\in\mathbb Z$ với $b>0$. Đặt:

$$
q=\left\lfloor\frac ab\right\rfloor,
\qquad
r=a-bq.
$$

Từ định nghĩa sàn:

$$
q\le\frac ab<q+1.
$$

Nhân với $b>0$:

$$
bq\le a<bq+b.
$$

Trừ $bq$:

$$
0\le a-bq<b.
$$

Vậy:

$$
a=bq+r,\qquad0\le r<b.
$$

Công thức này áp dụng cả khi $a$ âm.

### Ví dụ số âm

Với $a=-7$, $b=3$:

$$
q=\left\lfloor-\frac73\right\rfloor=-3,
$$

$$
r=-7-3(-3)=2.
$$

Ta có:

$$
-7=3(-3)+2.
$$

Nếu cắt thương về 0, thương là $-2$ và phần còn lại là $-1$:

$$
-7=3(-2)-1.
$$

Đẳng thức vẫn đúng, nhưng số dư không thỏa điều kiện không âm $0\le r<3$. Hai quy ước chia khác nhau cần được phân biệt.

## 7. Số nhóm, trang hoặc khối cần có

Giả sử có $n$ đối tượng, mỗi nhóm chứa nhiều nhất $c$ đối tượng, với:

$$
n\in\mathbb Z,\quad n\ge0,
\qquad
c\in\mathbb Z,\quad c>0.
$$

Nếu dùng $k$ nhóm, cần:

$$
kc\ge n.
$$

Số nhóm nguyên không âm nhỏ nhất thỏa điều kiện là:

$$
k=\left\lceil\frac nc\right\rceil.
$$

Ví dụ:

| $n$ | $c$ | Số nhóm |
|---:|---:|---:|
| 0 | 5 | 0 |
| 10 | 5 | 2 |
| 12 | 5 | 3 |
| 1 | 5 | 1 |

Làm tròn xuống cho $n=12$, $c=5$ chỉ tạo 2 nhóm, tổng sức chứa 10, không đáp ứng yêu cầu.

### 7.1. Công thức dùng thương và số dư

Viết:

$$
n=cq+r,\qquad0\le r<c.
$$

Khi đó:

$$
\left\lceil\frac nc\right\rceil
=
\begin{cases}
q,&r=0,\\
q+1,&r>0.
\end{cases}
$$

Nếu còn phần dư, cần thêm một nhóm. Nếu chia hết, không thêm nhóm thừa.

### 7.2. Cài đặt số nguyên trong Java

```java
static int ceilDivNonnegative(int n, int capacity) {
    if (n < 0 || capacity <= 0) {
        throw new IllegalArgumentException("Invalid grouping input");
    }
    return n / capacity + (n % capacity == 0 ? 0 : 1);
}
```

Tiền điều kiện số không âm làm thương nguyên trong ví dụ trùng với hàm sàn toán học.

Công thức toán học khác thường gặp là:

$$
\left\lceil\frac nc\right\rceil
=\left\lfloor\frac{n+c-1}{c}\right\rfloor
$$

cho $n\ge0$, $c>0$ nguyên. Khi cài đặt bằng kiểu nguyên có giới hạn, biểu thức `n + c - 1` có thể tràn dù kết quả cuối còn nhỏ. Cách dùng thương và số dư tránh phép cộng trung gian đó.

Cũng không nên dùng `Math.ceil(n / capacity)` với hai toán hạng kiểu nguyên rồi cho rằng phần lẻ được giữ lại: phép chia nguyên đã bỏ phần lẻ trước khi hàm trần nhận giá trị.

## 8. Đếm số nguyên trong một khoảng

### 8.1. Khoảng đóng

Với $a,b\in\mathbb R$, $a\le b$, một số nguyên $k$ thuộc $[a,b]$ khi:

$$
\lceil a\rceil\le k\le\lfloor b\rfloor.
$$

Do đó số lượng là:

$$
\max\left(0,\lfloor b\rfloor-\lceil a\rceil+1\right).
$$

Ví dụ, trong $[1{,}2,4]$ có các số nguyên 2, 3, 4:

$$
4-2+1=3.
$$

Trong $[1{,}2,1{,}8]$, không có số nguyên:

$$
\max(0,1-2+1)=0.
$$

### 8.2. Khoảng nửa mở

Với $[a,b)$, điều kiện $k<b$ tương đương:

$$
k\le\lceil b\rceil-1.
$$

Số lượng là:

$$
\max\left(0,\lceil b\rceil-\lceil a\rceil\right).
$$

Ví dụ, $[1{,}2,4)$ chỉ chứa 2 và 3, nên có $4-2=2$ số nguyên.

### 8.3. Bảng các kiểu đầu mút

Với $a\le b$:

| Khoảng | Số phần tử nguyên |
|---|---|
| $[a,b]$ | $\max(0,\lfloor b\rfloor-\lceil a\rceil+1)$ |
| $[a,b)$ | $\max(0,\lceil b\rceil-\lceil a\rceil)$ |
| $(a,b]$ | $\max(0,\lfloor b\rfloor-\lfloor a\rfloor)$ |
| $(a,b)$ | $\max(0,\lceil b\rceil-\lfloor a\rfloor-1)$ |

Dấu cộng 1 phụ thuộc việc hai đầu có được lấy hay không và các đầu có phải số nguyên không. Không nên thêm hoặc bỏ 1 theo thói quen mà chưa giải điều kiện cho chỉ số nguyên.

## 9. Đếm bội số trong đoạn nguyên

Cho $L,R,d\in\mathbb Z$, với $L\le R$ và $d>0$. Bội số cần tìm có dạng $dk$ với $k\in\mathbb Z$.

Điều kiện:

$$
L\le dk\le R
$$

tương đương:

$$
\left\lceil\frac Ld\right\rceil
\le k\le
\left\lfloor\frac Rd\right\rfloor.
$$

Vậy số bội của $d$ trong $[L,R]$ là:

$$
\max\left(
0,
\left\lfloor\frac Rd\right\rfloor
-\left\lceil\frac Ld\right\rceil+1
\right).
$$

Vì $L$ nguyên, cũng có công thức:

$$
\left\lfloor\frac Rd\right\rfloor
-\left\lfloor\frac{L-1}{d}\right\rfloor.
$$

### Ví dụ có cả số âm

Với $L=-7$, $R=7$, $d=3$, các bội là:

$$
-6,-3,0,3,6.
$$

Công thức cho:

$$
\left\lfloor\frac73\right\rfloor
-\left\lfloor-\frac83\right\rfloor
=2-(-3)=5.
$$

Nếu dùng phép chia cắt về 0 cho thương âm, kết quả có thể sai. Khi cài đặt, phải dùng đúng quy ước sàn hoặc chuyển đổi công thức theo quy tắc phép chia của ngôn ngữ.

## 10. Chỉ số trang và chỉ số giữa

### 10.1. Ánh xạ chỉ số phần tử sang nhóm

Cho chỉ số phần tử bắt đầu từ 0, $i\ge0$, mỗi nhóm chứa $c>0$ phần tử. Chỉ số nhóm bắt đầu từ 0 là:

$$
page(i)=\left\lfloor\frac ic\right\rfloor.
$$

Vị trí trong nhóm là:

$$
offset(i)=i-c\left\lfloor\frac ic\right\rfloor,
$$

và:

$$
0\le offset(i)<c.
$$

Nếu hiển thị số trang bắt đầu từ 1, dùng $page(i)+1$. Cần phân biệt số trang hiển thị với chỉ số trang trong chương trình.

### 10.2. Chọn chỉ số giữa làm tròn xuống

Với các chỉ số nguyên $0\le left\le right$, chọn:

$$
mid=\left\lfloor\frac{left+right}{2}\right\rfloor.
$$

Nhờ tính chất tịnh tiến bởi số nguyên:

$$
mid=left+\left\lfloor\frac{right-left}{2}\right\rfloor.
$$

Cách viết thứ hai thuận tiện khi cài đặt với chỉ số không âm có giới hạn, vì tránh cộng trực tiếp `left + right`.

Trong Java, dưới các điều kiện chỉ số trên:

```java
int mid = left + (right - left) / 2;
```

cho giá trị làm tròn xuống cần dùng.

### 10.3. Cách làm tròn phải khớp với bước cập nhật

Nếu $left=2$, $right=3$, trung điểm làm tròn xuống là 2. Một vòng lặp cập nhật `left = mid` có thể không làm đoạn thu hẹp.

Cần chọn quy tắc cập nhật phù hợp, chẳng hạn tiến qua `mid` khi loại nó, hoặc dùng trung điểm làm tròn lên nếu đặc tả nhánh yêu cầu giữ `mid` làm cận trái mới.

Sàn và trần không chỉ ảnh hưởng giá trị trả về. Chúng còn ảnh hưởng bằng chứng tiến triển và kết thúc của thuật toán trên chỉ số rời rạc.

## 11. Đối chiếu với phép toán trong Java

Với các số nguyên, phép chia `/` trong Java cắt thương về 0. Ví dụ:

```java
int q1 = -7 / 3;                // -2
int r1 = -7 % 3;                // -1

int q2 = Math.floorDiv(-7, 3);  // -3
int r2 = Math.floorMod(-7, 3);  // 2
```

Với số chia dương như trong bài, `floorDiv` và `floorMod` khớp với biểu diễn:

$$
a=bq+r,\qquad0\le r<b.
$$

Với số thực dấu phẩy động:

```java
Math.floor(-2.7);  // -3.0
Math.ceil(-2.7);   // -2.0
```

Các hàm này trả kết quả dưới dạng số dấu phẩy động, dù giá trị trong ví dụ là giá trị nguyên.

Mô hình toán học xét các số thực chính xác. Một biến dấu phẩy động lưu một giá trị xấp xỉ cụ thể, nên các giá trị gần ranh giới nguyên cần được đối chiếu với biểu diễn thực sự đang tính. Với bài toán đếm nguyên, cách dùng phép chia và số dư nguyên phù hợp thường giữ ý nghĩa rời rạc rõ hơn.

Các đầu vào ngoài miền số thực hữu hạn, hoặc phép toán không được xác định, cần được xử lý theo đặc tả chương trình; chúng không thuộc trực tiếp định nghĩa $\mathbb R\to\mathbb Z$ đang dùng trong bài.

## 12. Những lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Cắt về 0 rồi coi là hàm sàn | Sai với số âm không nguyên | Dùng định nghĩa số nguyên lớn nhất không vượt quá giá trị |
| Luôn cộng 1 để lấy trần | Tạo kết quả thừa khi đã là số nguyên | Chỉ thêm khi có phần dư phù hợp |
| Dùng làm tròn gần nhất cho sức chứa | Có thể thiếu nhóm | Dùng trần vì cần số nhóm nhỏ nhất đủ chứa |
| Làm tròn từng số rồi cho rằng tổng không đổi | Phần lẻ có thể cộng thành phần nguyên mới | Giữ đúng thứ tự phép toán và dùng bất đẳng thức phù hợp |
| Bỏ qua loại đầu mút của khoảng | Đếm thừa hoặc thiếu một phần tử | Giải điều kiện cho chỉ số nguyên trước khi đếm |
| Dùng thương cắt về 0 trong công thức sàn có số âm | Thương và số dư theo quy ước khác | Dùng phép chia sàn hoặc điều chỉnh công thức |
| Gọi trần sau khi đã chia nguyên | Phần lẻ đã bị mất | Dùng thương và số dư, hoặc phép chia thực đúng mục tiêu |
| Dùng công thức đúng số học nhưng làm tràn biểu thức trung gian | Cài đặt không khớp mô hình số nguyên | Chọn dạng tính phù hợp với miền kiểu dữ liệu |
| Chọn trung điểm nhưng không kiểm tra tiến triển | Vòng lặp có thể giữ nguyên cận | Đối chiếu cách làm tròn với quy tắc cập nhật |

## 13. Bài tập tự kiểm tra

### Bài 1: Sàn, trần và cắt về 0

Tính ba giá trị cho $x=-3{,}4$.

**Gợi ý đáp án:** sàn bằng $-4$, trần bằng $-3$, cắt về 0 bằng $-3$.

### Bài 2: Chia có dư với số âm

Tìm $q,r$ sao cho:

$$
-11=4q+r,\qquad0\le r<4.
$$

**Gợi ý đáp án:** $q=\lfloor-11/4\rfloor=-3$, $r=-11-4(-3)=1$.

### Bài 3: Số trang

Có 101 bản ghi, mỗi trang chứa tối đa 20 bản ghi. Cần bao nhiêu trang? Nếu có đúng 100 bản ghi thì sao?

**Gợi ý đáp án:** lần lượt $\lceil101/20\rceil=6$ và $\lceil100/20\rceil=5$. Trường hợp chia hết không cần thêm trang.

### Bài 4: Đếm bội số

Có bao nhiêu bội của 5 trong đoạn nguyên $[-12,13]$?

**Gợi ý đáp án:** các bội là $-10,-5,0,5,10$, có 5 số. Công thức cho $\lfloor13/5\rfloor-\lfloor-13/5\rfloor=2-(-3)=5$.

### Bài 5: Đầu mút mở và đóng

So sánh số số nguyên trong $[2,5]$ và $[2,5)$.

**Gợi ý đáp án:** khoảng đóng có 2, 3, 4, 5 nên có 4 số. Khoảng nửa mở không lấy 5 nên có 3 số.

### Bài 6: Một đẳng thức sai

Có đúng rằng $\lfloor x+y\rfloor=\lfloor x\rfloor+\lfloor y\rfloor$ với mọi số thực không?

**Gợi ý đáp án:** không. Lấy $x=y=0{,}6$, vế trái bằng 1 còn vế phải bằng 0.

## 14. Quy trình chọn sàn hoặc trần

Khi bài toán yêu cầu một kết quả nguyên, nên đi theo thứ tự:

1. Viết điều kiện mà kết quả nguyên phải thỏa.
2. Xác định cần số nguyên lớn nhất ở phía dưới hay nhỏ nhất ở phía trên.
3. Chuyển thành hàm sàn hoặc trần bằng định nghĩa.
4. Kiểm tra các giá trị nguyên đúng biên, có phần dư và bằng 0.
5. Nếu có số âm, phân biệt với cắt về 0.
6. Khi cài đặt, đối chiếu quy tắc phép chia, biểu diễn số và các biểu thức trung gian.
7. Với vòng lặp, kiểm tra cách làm tròn có giữ tiến triển hay không.

Hàm sàn và hàm trần đưa một điều kiện liên tục về một lựa chọn nguyên chính xác. Bắt đầu từ bất đẳng thức cần đáp ứng giúp xác định đúng hướng làm tròn và tránh những sai lệch một đơn vị thường gặp trong bài toán rời rạc.