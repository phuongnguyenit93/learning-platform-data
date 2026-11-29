# Chứng minh tồn tại bằng xây dựng

Khi cần chứng minh “có một đối tượng thỏa yêu cầu”, một cách mạnh và trực tiếp là tạo ra đối tượng đó rồi kiểm tra nó đáp ứng mọi điều kiện. Đối tượng được chỉ ra gọi là **nhân chứng** cho mệnh đề tồn tại.

Ví dụ, để chứng minh có số nguyên $x,y$ sao cho $7x+5y=1$, ta có thể chọn $x=3$, $y=-4$. Phép thay thế:

$$
7\cdot3+5\cdot(-4)=21-20=1
$$

xác nhận cặp được chọn là một nhân chứng hợp lệ.

Trong khoa học máy tính, cách chứng minh này gắn tự nhiên với việc thiết kế thuật toán: đầu vào mô tả yêu cầu, thuật toán tạo một đối tượng, và lập luận tính đúng đắn giải thích vì sao đối tượng đầu ra luôn thỏa đặc tả.

## 1. Tồn tại và nhân chứng

Mệnh đề:

$$
\exists x\in D\;P(x)
$$

nói rằng có ít nhất một phần tử của miền $D$ thỏa vị từ $P$.

Một chứng minh bằng xây dựng cần làm rõ:

1. **Chọn đối tượng:** đề xuất một giá trị hoặc một đối tượng $a$.
2. **Kiểm tra miền:** chứng minh $a\in D$.
3. **Kiểm tra tính chất:** chứng minh $P(a)$.
4. **Kết luận tồn tại:** vì có nhân chứng $a$, suy ra $\exists x\in D\,P(x)$.

Nhân chứng không nhất thiết là một con số. Nó có thể là:

- một cặp hoặc bộ giá trị;
- một tập hợp;
- một chuỗi ký tự;
- một hàm;
- một đồ thị con;
- một kết quả do thuật toán tạo ra.

Tồn tại chỉ có nghĩa **ít nhất một**, không tự có nghĩa duy nhất, nhỏ nhất, tối ưu hoặc có thể tìm nhanh. Các yêu cầu bổ sung phải được phát biểu và chứng minh riêng.

## 2. Tồn tại cho từng đầu vào

Trong bài toán tổng quát, phát biểu thường có dạng:

$$
\forall u\in U\;\exists x\in D\;P(u,x).
$$

Ở đây, nhân chứng $x$ được phép phụ thuộc vào đầu vào $u$.

Một cách xây dựng thường gặp là đưa ra công thức:

$$
x=f(u),
$$

rồi chứng minh:

$$
\forall u\in U\;P(u,f(u)).
$$

Nếu đầu vào chỉ được phép thỏa một tiền điều kiện $Pre(u)$, mục tiêu là:

$$
\forall u\in U\left(
Pre(u)\rightarrow\exists x\in D\;P(u,x)
\right).
$$

Ta phải tạo nhân chứng cho mọi đầu vào thỏa tiền điều kiện. Không phải chứng minh có đầu ra hợp lệ cho những đầu vào mà yêu cầu đã loại trừ.

### Thứ tự lượng từ quyết định sự phụ thuộc

Hai phát biểu:

$$
\forall u\exists x\;P(u,x)
$$

và:

$$
\exists x\forall u\;P(u,x)
$$

khác nhau. Phát biểu thứ nhất cho phép chọn nhân chứng riêng theo từng $u$. Phát biểu thứ hai đòi một nhân chứng chung dùng được cho mọi $u$.

Khi đã chọn một đối tượng trước khi biết đầu vào, không được thay đổi đối tượng đó theo đầu vào về sau.

## 3. Ví dụ: tạo một số chẵn lớn hơn n

Cần chứng minh:

$$
\forall n\in\mathbb N\;\exists m\in\mathbb N\;
(m>n\land m\text{ chẵn}),
$$

với quy ước $\mathbb N=\{0,1,2,\ldots\}$.

### 3.1. Xây dựng nhân chứng

Cho $n\in\mathbb N$ tùy ý. Chọn:

$$
m=2n+2=2(n+1).
$$

Kiểm tra:

- $m\in\mathbb N$ vì $n\in\mathbb N$.
- $m$ chẵn vì có dạng hai lần một số nguyên.
- $m-n=n+2>0$, nên $m>n$.

Vậy $m=2n+2$ là nhân chứng cho mọi đầu vào $n$.

### 3.2. Điều đã được chứng minh và điều chưa được chứng minh

Nếu $n=3$, cách chọn trên cho $m=8$. Nhưng 4 cũng là số chẵn lớn hơn 3. Cách xây dựng không cần trả số chẵn nhỏ nhất vì đặc tả không yêu cầu điều đó.

Mặt khác, không tồn tại một số tự nhiên $m$ lớn hơn mọi số tự nhiên $n$. Nếu chọn một $m$ như vậy, lấy $n=m$ sẽ đòi $m>m$, điều không thể xảy ra.

Do đó:

$$
\forall n\in\mathbb N\;\exists m\in\mathbb N\;(m>n\land m\text{ chẵn})
$$

đúng, nhưng việc đổi thành $\exists m\forall n$ làm phát biểu sai.

### 3.3. Miền ảnh hưởng công thức xây dựng

Công thức $m=2n+2$ ở trên được kiểm tra với $n\ge0$. Nếu chuyển đề bài sang mọi số nguyên, nó không luôn thỏa $m>n$: tại $n=-3$, ta có $m=-4$.

Với $n\in\mathbb Z$, có thể chọn cách khác:

$$
m=2|n|+2.
$$

Số này chẵn và:

$$
m-n=2|n|+2-n\ge |n|+2>0.
$$

Một cách xây dựng phải được kiểm tra trên đúng miền, không chỉ trên những giá trị đầu vào thuận lợi.

## 4. Ví dụ: xây dựng số hữu tỉ nằm giữa hai số hữu tỉ

Cần chứng minh:

$$
\forall a,b\in\mathbb Q\left(
a<b\rightarrow
\exists c\in\mathbb Q\;(a<c<b)
\right).
$$

Cho $a,b\in\mathbb Q$ và giả sử $a<b$. Chọn trung điểm:

$$
c=\frac{a+b}{2}.
$$

### 4.1. Kiểm tra miền

Số hữu tỉ đóng đối với phép cộng và phép chia cho số hữu tỉ khác 0. Vì vậy:

$$
\frac{a+b}{2}\in\mathbb Q.
$$

### 4.2. Kiểm tra hai bất đẳng thức

Ta có:

$$
c-a=\frac{b-a}{2}>0,
$$

và:

$$
b-c=\frac{b-a}{2}>0.
$$

Suy ra $a<c<b$. Vậy $c$ là nhân chứng cần tìm.

### 4.3. Vì sao giả thiết a nhỏ hơn b cần thiết?

Nếu $a=b$, không có số nào nằm nghiêm ngặt giữa hai đầu mút. Công thức trung điểm vẫn tạo được một số hữu tỉ, nhưng nó không thỏa yêu cầu bất đẳng thức nghiêm.

Nếu đổi miền nhân chứng thành số nguyên, phát biểu cũng không còn đúng: giữa 0 và 1 không có số nguyên. Việc tạo được một giá trị theo công thức chưa đủ; giá trị đó phải thuộc đúng miền và thỏa đúng mọi điều kiện.

## 5. Ví dụ: xây dựng nghiệm nguyên bằng một công thức

Cần chứng minh:

$$
\forall n\in\mathbb Z\;\exists x,y\in\mathbb Z\;
7x+5y=n.
$$

### 5.1. Tìm một mẫu cơ sở

Ta nhận thấy:

$$
7\cdot3+5\cdot(-4)=1.
$$

Nhân hai vế với $n$:

$$
7(3n)+5(-4n)=n.
$$

Điều này gợi ý chọn:

$$
x=3n,\qquad y=-4n.
$$

### 5.2. Xác minh

Vì $n\in\mathbb Z$, cả $3n$ và $-4n$ đều là số nguyên. Thay vào:

$$
7x+5y=7(3n)+5(-4n)=21n-20n=n.
$$

Vậy cặp $(3n,-4n)$ là nhân chứng cho mọi số nguyên $n$.

### 5.3. Tồn tại không kéo theo duy nhất

Với mọi $t\in\mathbb Z$, cặp:

$$
x=3n+5t,
\qquad
y=-4n-7t
$$

cũng thỏa:

$$
7x+5y
=21n+35t-20n-35t=n.
$$

Như vậy ta không chỉ tìm được một cặp nghiệm. Nhưng việc có thêm một họ nghiệm không thay đổi nghĩa vụ ban đầu: chỉ cần một nhân chứng hợp lệ là đủ để chứng minh tồn tại.

Không được suy rộng rằng mọi phương trình tuyến tính nguyên đều có nghiệm. Chẳng hạn, $6x+4y=1$ không có nghiệm nguyên vì vế trái luôn chẵn còn vế phải lẻ. Trước khi tìm công thức xây dựng, cần kiểm tra phát biểu có thể đúng hay không.

## 6. Ví dụ tin học: tạo chuỗi nhị phân có số lượng bit 1 cho trước

### 6.1. Đặc tả

Cho các số nguyên $n,k$ thỏa:

$$
n\ge0,\qquad 0\le k\le n.
$$

Cần tạo một chuỗi $s$ sao cho:

1. $s$ chỉ chứa ký tự `0` và `1`.
2. Độ dài $|s|=n$.
3. Số ký tự `1` trong $s$ bằng $k$.

Ký hiệu $ones(s)$ là số ký tự `1`. Mệnh đề tồn tại là:

$$
\forall n,k\in\mathbb Z\left(
0\le k\le n
\rightarrow
\exists s\in\{0,1\}^{*}\;
(|s|=n\land ones(s)=k)
\right).
$$

$\{0,1\}^{*}$ là tập mọi chuỗi nhị phân hữu hạn, kể cả chuỗi rỗng.

### 6.2. Cách xây dựng

Tạo $k$ ký tự `1`, rồi nối $n-k$ ký tự `0`:

```text
buildBinaryString(n, k):
    require n and k are integers
    require 0 <= k <= n

    result = empty string
    append k copies of '1' to result
    append n - k copies of '0' to result
    return result
```

Ví dụ, $n=7$, $k=3$ cho chuỗi:

```text
1110000
```

### 6.3. Chứng minh tính đúng đắn

Vì $0\le k\le n$, hai số lần lặp $k$ và $n-k$ đều là số nguyên không âm.

- Mọi ký tự được thêm đều là `0` hoặc `1`.
- Tổng số ký tự là $k+(n-k)=n$.
- Đoạn đầu có đúng $k$ bit `1`; đoạn sau không thêm bit `1` nào.

Vì vậy $|s|=n$ và $ones(s)=k$.

Hai số lần lặp hữu hạn nên quá trình kết thúc. Cách xây dựng vừa tạo nhân chứng vừa cung cấp một thuật toán cho mọi đầu vào hợp lệ.

### 6.4. Trường hợp biên và chi phí

- $n=0$, $k=0$: trả chuỗi rỗng, có độ dài 0 và không có bit `1`.
- $k=0$: trả $n$ bit `0`.
- $k=n$: trả $n$ bit `1`.
- $k>n$ hoặc $k<0$: không có chuỗi đáp ứng số bit `1` đã yêu cầu.

Nếu ghi trực tiếp từng ký tự vào vùng lưu kết quả, thời gian là $\Theta(n)$ và dung lượng kết quả là $\Theta(n)$. Muốn xuất tường minh $n$ ký tự thì bản thân đầu ra đã yêu cầu xử lý $n$ ký tự.

Chứng minh tồn tại và phân tích chi phí trả lời hai câu hỏi khác nhau: có thể tạo đối tượng hợp lệ không, và cách tạo đó tốn bao nhiêu tài nguyên?

## 7. Xây dựng một đối tượng theo từng bước

Không phải đối tượng nào cũng có công thức ngắn. Đôi khi ta xây dựng dần và duy trì một tính chất sau mỗi bước.

Một cấu trúc thường dùng là:

1. Tạo một đối tượng ban đầu đơn giản.
2. Lặp một phép mở rộng hợp lệ.
3. Chứng minh mỗi bước giữ các tính chất đã có.
4. Chứng minh không thể tiếp tục vô hạn.
5. Chứng minh khi dừng, đối tượng đáp ứng toàn bộ yêu cầu.

Bước cuối đặc biệt quan trọng. Một quá trình có thể tạo ra các phần tử hợp lệ ở mỗi giai đoạn nhưng dừng quá sớm, trước khi đáp ứng yêu cầu toàn cục.

## 8. Ví dụ đồ thị: xây dựng cây khung

### 8.1. Phát biểu và các khái niệm cần dùng

Cho đồ thị vô hướng hữu hạn $G=(V,E)$, liên thông và có ít nhất một đỉnh.

- **Liên thông:** giữa hai đỉnh bất kỳ có một đường đi.
- **Cây:** đồ thị liên thông và không có chu trình.
- **Cây khung của $G$:** một cây có tập đỉnh bằng $V$ và chỉ dùng các cạnh của $G$.

Cần chứng minh $G$ có một cây khung bằng cách xây dựng nó.

### 8.2. Thuật toán xây dựng

Chọn một đỉnh $r\in V$. Bắt đầu với tập đỉnh đã lấy $W=\{r\}$ và chưa lấy cạnh nào.

```text
W = {r}
F = empty set

while there is an edge {u, v} in E
      with u in W and v not in W:
    add v to W
    add {u, v} to F

return (W, F)
```

Vì đồ thị vô hướng, có thể đặt tên hai đầu mút sao cho đầu $u$ ở trong $W$ và đầu $v$ ở ngoài.

### 8.3. Mỗi bước giữ cấu trúc cây trên các đỉnh đã lấy

Ban đầu, một đỉnh và không có cạnh tạo thành một đồ thị liên thông không có chu trình.

Trong một bước, ta thêm một đỉnh mới $v$ cùng đúng một cạnh nối nó với một đỉnh $u$ đã có:

- Đỉnh mới nối được với phần cũ, nên đồ thị vẫn liên thông.
- Phần cũ chưa có chu trình.
- Một chu trình mới đi qua $v$ sẽ cần ít nhất hai cạnh của chu trình tiếp xúc với $v$, nhưng ở bước thêm, $v$ chỉ có một cạnh trong đồ thị đang xây dựng.

Vì vậy bước mở rộng không tạo chu trình. Sau mỗi bước, $(W,F)$ vẫn là một cây trên tập đỉnh hiện có.

### 8.4. Quá trình kết thúc

Mỗi bước thêm đúng một đỉnh chưa thuộc $W$. Vì $V$ hữu hạn, không thể thực hiện quá $|V|-1$ bước. Do đó thuật toán dừng.

### 8.5. Khi dừng, đã lấy mọi đỉnh

Giả sử thuật toán dừng nhưng còn một đỉnh $z\in V\setminus W$.

Vì $G$ liên thông, có đường đi từ $r$ đến $z$. Đi dọc đường đó, phải có một cạnh đầu tiên đi từ đỉnh trong $W$ sang đỉnh ngoài $W$. Cạnh này cho phép thực hiện thêm một bước, trái với điều kiện đã dừng.

Vậy $W=V$ khi kết thúc. Kết quả là cây, dùng các cạnh của $G$ và chứa mọi đỉnh. Đó là một cây khung.

Nếu $G$ chỉ có một đỉnh, thuật toán không thêm cạnh và trả ngay cây khung một đỉnh. Cây khung được tạo có $|V|-1$ cạnh vì mỗi đỉnh sau đỉnh đầu tiên được thêm cùng đúng một cạnh.

Lập luận xây dựng cho thấy vai trò của từng giả thiết: hữu hạn giúp bảo đảm dừng, liên thông giúp bảo đảm không bỏ sót đỉnh, và tập đỉnh không rỗng cho phép chọn $r$.

## 9. Xây dựng, kiểm tra nhân chứng và tìm kiếm

Ba công việc này liên quan nhưng không giống nhau:

| Công việc | Câu hỏi |
|---|---|
| Chứng minh tồn tại | Có ít nhất một đối tượng hợp lệ không? |
| Xây dựng nhân chứng | Cụ thể chọn hoặc tạo đối tượng nào? |
| Kiểm tra nhân chứng | Đối tượng được đề xuất có thật sự thỏa điều kiện không? |

Ví dụ, với công thức mệnh đề:

$$
F=(p\lor q)\land(\neg p\lor r)\land(\neg q\lor r),
$$

ta có thể đề xuất phép gán:

$$
p=\text{đúng},\qquad q=\text{sai},\qquad r=\text{đúng}.
$$

Kiểm tra từng mệnh đề thành phần:

- $p\lor q$ đúng vì $p$ đúng.
- $\neg p\lor r$ đúng vì $r$ đúng.
- $\neg q\lor r$ đúng vì cả $\neg q$ và $r$ đều đúng.

Vậy phép gán là một nhân chứng cho tính khả thỏa của $F$.

Tìm ra một phép gán như vậy có thể khó hơn kiểm tra một phép gán đã có. Bản thân việc kiểm tra nhanh một ứng viên không tự cung cấp cách tìm ứng viên nhanh.

### Khi nào tìm kiếm được xem là một cách xây dựng?

Có thể dùng tìm kiếm hữu hạn:

1. Liệt kê một tập ứng viên hữu hạn.
2. Kiểm tra từng ứng viên bằng điều kiện chính xác.
3. Chứng minh ít nhất một ứng viên trong tập đó hợp lệ.
4. Trả ứng viên hợp lệ đầu tiên.

Nếu chỉ nói “cứ thử đến khi tìm thấy” mà chưa chứng minh sẽ tìm thấy và quá trình sẽ dừng, ta chưa có một chứng minh xây dựng hoàn chỉnh.

Một cách tìm có thể rất chậm mà vẫn là cách xây dựng hợp lệ về mặt toán học. Đánh giá tính thực dụng cần thêm phân tích thời gian và bộ nhớ.

## 10. Phân biệt với chứng minh tồn tại không chỉ ra nhân chứng

Một chứng minh tồn tại có thể lập luận rằng việc không có đối tượng nào thỏa yêu cầu dẫn đến mâu thuẫn. Nó xác lập sự tồn tại nhưng có thể không xác định đối tượng cụ thể.

Ví dụ, nếu đặt $n+1$ đối tượng vào $n$ ngăn, phải có một ngăn chứa ít nhất hai đối tượng. Nếu mỗi ngăn có nhiều nhất một đối tượng, tổng chỉ có thể có nhiều nhất $n$, mâu thuẫn với $n+1$.

Lập luận đếm này chưa chỉ ra cặp đối tượng nào chung ngăn trong một cách sắp xếp cụ thể. Nếu được cung cấp dữ liệu hữu hạn của cách sắp xếp, ta có thể duyệt và ghi nhớ ngăn của từng đối tượng để tìm một cặp.

Như vậy, chứng minh tồn tại và thuật toán tạo nhân chứng có thể bổ sung cho nhau. Khi đề bài yêu cầu “bằng xây dựng”, cần đưa ra cách chọn hoặc tạo đối tượng, rồi xác minh đầy đủ tính chất của nó.

## 11. Những lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Chỉ nói “chọn một đối tượng thỏa yêu cầu” | Đang giả sử chính điều cần chứng minh | Đưa ra công thức, đối tượng cụ thể hoặc quy trình tạo nó |
| Tạo được giá trị nhưng không kiểm tra miền | Nhân chứng có thể sai kiểu hoặc sai miền | Chứng minh thuộc miền trước khi kết luận |
| Chỉ kiểm tra một phần của vị từ | Có thể bỏ sót một ràng buộc bắt buộc | Tách vị từ thành các điều kiện và kiểm tra từng điều kiện |
| Thử vài đầu vào rồi kết luận cho mọi đầu vào | Chưa có quy tắc tổng quát được chứng minh | Lấy đầu vào tùy ý và xác minh công thức theo đầu vào đó |
| Chọn nhân chứng phụ thuộc một biến xuất hiện sau | Sai sự phụ thuộc lượng từ | Ghi rõ nhân chứng được chọn sau khi biết những biến nào |
| Có thuật toán nhưng chưa chứng minh dừng | Có thể không tạo được đầu ra trong thời gian hữu hạn | Đưa ra giới hạn bước hoặc đại lượng tiến triển phù hợp |
| Quá trình dừng nhưng chưa đáp ứng toàn bộ yêu cầu | Tính hợp lệ từng bước chưa đủ cho mục tiêu cuối | Chứng minh điều kiện dừng kéo theo đặc tả đầu ra |
| Tìm được một nhân chứng rồi kết luận duy nhất | Tồn tại và duy nhất là hai yêu cầu khác nhau | Chứng minh riêng mọi nhân chứng khác trùng với nhân chứng đã chọn |
| Tự thêm yêu cầu tối ưu | Làm thay đổi bài toán và tăng nghĩa vụ chứng minh | Bám đúng tính chất được yêu cầu |

Chọn nhân chứng là bước đề xuất. Phần chứng minh nằm ở việc giải thích vì sao đề xuất đó hoạt động cho toàn bộ miền đầu vào được nêu.

## 12. Bài tập tự kiểm tra

### Bài 1: Số lẻ lớn hơn n

Với $n\in\mathbb N=\{0,1,2,\ldots\}$, hãy xây dựng một số lẻ $m>n$.

**Gợi ý đáp án:** chọn $m=2n+1$. Số này lẻ và $m-n=n+1>0$.

### Bài 2: Một cặp số nguyên có hiệu cho trước

Chứng minh:

$$
\forall n\in\mathbb Z\;\exists a,b\in\mathbb Z\;(a-b=n).
$$

**Gợi ý đáp án:** chọn $a=n$, $b=0$. Nếu yêu cầu cả hai phải dương, cần cách chọn khác, chẳng hạn $a=|n|+n+1$ và $b=|n|+1$; cả hai dương và hiệu bằng $n$.

### Bài 3: Chuỗi có số bit 0 cho trước

Cho $n,z$ là số nguyên với $0\le z\le n$. Hãy tạo một chuỗi nhị phân dài $n$, có đúng $z$ bit `0`.

**Gợi ý đáp án:** nối $z$ bit `0` với $n-z$ bit `1`. Kiểm tra miền, độ dài và số bit `0`, kể cả trường hợp $n=z=0$.

### Bài 4: Sửa một nhân chứng sai

Một người muốn chứng minh với mọi số thực $a<b$ tồn tại $c$ thỏa $a<c<b$, rồi chọn $c=a+1$. Cách chọn đó có luôn đúng không?

**Gợi ý đáp án:** không. Với $a=0$, $b=\tfrac12$, cách chọn cho $c=1>b$. Trung điểm $c=(a+b)/2$ đáp ứng yêu cầu cho mọi cặp $a<b$.

### Bài 5: Phát hiện giả thiết thiếu trong xây dựng cây khung

Nếu bỏ giả thiết đồ thị liên thông, thuật toán mở rộng từ một đỉnh có còn bảo đảm lấy mọi đỉnh không?

**Gợi ý đáp án:** không. Nó có thể dừng sau khi lấy hết thành phần liên thông chứa đỉnh đầu tiên, trong khi các thành phần khác chưa được lấy. Khi đó không có cạnh nối để tiếp tục. Chính giả thiết liên thông đã bảo đảm bước chứng minh bao phủ toàn bộ tập đỉnh.

## 13. Quy trình viết một chứng minh tồn tại bằng xây dựng

Có thể tổ chức bài giải theo trình tự:

1. Viết rõ mệnh đề tồn tại và mọi giả thiết của đầu vào.
2. Xác định nhân chứng thuộc loại đối tượng nào.
3. Đưa ra công thức hoặc thuật toán tạo nhân chứng.
4. Kiểm tra mọi biểu thức và thao tác đều được xác định.
5. Chứng minh nhân chứng thuộc đúng miền và đáp ứng từng điều kiện.
6. Nếu dùng quy trình nhiều bước, chứng minh sự kết thúc và tính đúng đắn ở thời điểm dừng.
7. Kết luận đúng mức: tồn tại, hoặc thêm các tính chất khác nếu đã chứng minh riêng.

Chứng minh bằng xây dựng biến một khẳng định “có thể có” thành một đối tượng cụ thể cùng lời giải thích vì sao nó hợp lệ. Khi cách xây dựng phụ thuộc vào đầu vào, nó còn tạo cầu nối trực tiếp giữa định lý toán học, đặc tả đầu ra và thiết kế thuật toán.