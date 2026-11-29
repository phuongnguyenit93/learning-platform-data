# Bước cơ sở, giả thiết quy nạp và bước chuyển

Chứng minh quy nạp không phải là kiểm tra một vài giá trị rồi đoán rằng các giá trị tiếp theo cũng đúng. Nó tạo một chuỗi bảo đảm: có một điểm bắt đầu đúng, và từ mỗi điểm đúng ta đi được tới điểm kế tiếp.

Ba thành phần cần phân biệt là:

- **Bước cơ sở:** xác lập điểm bắt đầu.
- **Giả thiết quy nạp:** tạm giả sử phát biểu đúng tại một chỉ số tùy ý đang xét.
- **Bước chuyển:** dùng giả thiết đó để chứng minh phát biểu đúng tại chỉ số kế tiếp.

Hiểu rõ vai trò và phạm vi của từng phần giúp tránh chứng minh vòng quanh, bỏ sót chỉ số đầu và áp dụng công thức ngoài miền hợp lệ.

## 1. Phát biểu chính xác nguyên lý quy nạp

Cho $n_0$ là một số nguyên cố định và $P(n)$ là một phát biểu có nghĩa với mọi số nguyên $n\ge n_0$.

Nếu:

$$
P(n_0)
$$

đúng, và:

$$
\forall k\ge n_0\;
(P(k)\rightarrow P(k+1))
$$

đúng, thì:

$$
\forall n\ge n_0\;P(n)
$$

đúng, trong đó các chỉ số đều là số nguyên.

Có thể hình dung chuỗi:

$$
P(n_0)
\Rightarrow P(n_0+1)
\Rightarrow P(n_0+2)
\Rightarrow\cdots
$$

Bước cơ sở cho phần tử đầu. Bước chuyển không phải một liên kết riêng lẻ mà là quy tắc áp dụng tại mọi $k\ge n_0$.

Quy nạp theo bước cộng 1 bao phủ dãy chỉ số rời rạc $n_0,n_0+1,\ldots$. Nó không tự là nguyên lý chứng minh cho mọi số thực lớn hơn $n_0$.

## 2. Bước cơ sở: chọn đúng nơi chuỗi bắt đầu

Bước cơ sở là chứng minh trực tiếp:

$$
P(n_0).
$$

Ta thay $n=n_0$ vào phát biểu và kiểm tra đầy đủ cả điều kiện xác định lẫn kết luận.

### 2.1. Chỉ số đầu không mặc nhiên là 0 hoặc 1

Nếu định lý nói “với mọi $n\ge4$”, bước cơ sở tự nhiên là $n=4$.

Nếu công thức chứa $\frac1n$, việc thử $n=0$ có thể không có nghĩa. Nếu công thức nói về tổng của 0 phần tử, có thể dùng quy ước tổng rỗng bằng 0 và bắt đầu từ 0.

Chỉ số đầu phải được chọn từ miền của định lý, không phải từ thói quen viết bài giải.

### 2.2. Một bước cơ sở không phải một mẫu đại diện

Chứng minh $P(0)$ không tự cho biết $P(1)$ đúng. Vai trò của cơ sở là cung cấp tiền đề đầu tiên để bước chuyển được áp dụng.

Ngay cả kiểm tra $P(0),P(1),\ldots,P(100)$ cũng chưa thay thế bước chuyển cho mọi chỉ số. Nếu không có quy tắc bao phủ phần còn lại, $P(101)$ vẫn chưa được xác lập.

### 2.3. Không được lấy bước cơ sở từ giả thiết quy nạp

Ở bước cơ sở, ta chưa được giả sử phát biểu cần chứng minh đúng. Phải dùng định nghĩa, phép tính trực tiếp hoặc những kết quả đã được xác lập độc lập.

Nếu dùng $P(n_0)$ để chứng minh chính $P(n_0)$, chuỗi chưa có điểm bắt đầu được bảo đảm.

## 3. Giả thiết quy nạp: một giả sử cục bộ

Để chứng minh bước chuyển, chọn một số nguyên $k\ge n_0$ **tùy ý** rồi giả sử:

$$
P(k).
$$

Đây là giả thiết quy nạp. Mục tiêu trong phần đó là:

$$
P(k+1).
$$

Giả thiết quy nạp không có nghĩa “ta đã biết định lý đúng với mọi chỉ số”. Nó là tiền đề tạm thời để chứng minh kéo theo:

$$
P(k)\rightarrow P(k+1).
$$

### 3.1. Vì sao điều này không phải lập luận vòng quanh?

Ta không dùng kết luận tổng quát để chứng minh lại chính nó. Ta chứng minh một điều kiện:

> Nếu phát biểu đúng tại $k$ thì nó đúng tại $k+1$.

Sau khi có điều kiện này cho mọi $k$ và có cơ sở, nguyên lý quy nạp mới cho phép kết luận phát biểu đúng ở toàn bộ miền.

### 3.2. Phải giả sử đúng phát biểu P(k)

Nếu:

$$
P(n):\quad 1+3+\cdots+(2n-1)=n^2,
$$

thì giả thiết quy nạp là:

$$
1+3+\cdots+(2k-1)=k^2.
$$

Không phải $P(k+1)$, cũng không phải một công thức khác gần giống nhưng mạnh hơn mà chưa được chứng minh.

### 3.3. k phải tùy ý

Chứng minh $P(5)\rightarrow P(6)$ chỉ là một liên kết. Bước chuyển cần áp dụng tại mọi $k\ge n_0$, nên lập luận phải dùng một biến tùy ý và các điều kiện chung của nó.

## 4. Bước chuyển: nối đúng từ k sang k + 1

Bước chuyển thường có ba thao tác:

1. Viết rõ $P(k+1)$ cần chứng minh.
2. Biểu diễn đối tượng ở chỉ số $k+1$ thông qua đối tượng ở chỉ số $k$.
3. Dùng giả thiết quy nạp và các điều kiện như $k\ge n_0$ để hoàn tất.

Ví dụ, nếu $S_n$ là tổng $n$ số hạng đầu, thì:

$$
S_{k+1}=S_k+\text{số hạng thứ }k+1.
$$

Nếu có lũy thừa:

$$
a^{k+1}=a\cdot a^k.
$$

Nếu có giai thừa:

$$
(k+1)!=(k+1)k!.
$$

Các đẳng thức này tạo chỗ để sử dụng thông tin tại chỉ số $k$.

Trong bài giải, nên chỉ ra vị trí dùng giả thiết quy nạp. Nếu nó không xuất hiện, có thể ta đã tìm được một chứng minh trực tiếp, hoặc có thể bước chuyển chưa thật sự xử lý quan hệ giữa hai chỉ số.

## 5. Ví dụ đầy đủ: tổng n số lẻ đầu tiên

Cần chứng minh với mọi $n\in\mathbb N=\{0,1,2,\ldots\}$:

$$
\sum_{i=1}^{n}(2i-1)=n^2.
$$

Với $n=0$, tổng bên trái là tổng rỗng, được quy ước bằng 0.

### 5.1. Xác định phát biểu

Đặt:

$$
P(n):\quad \sum_{i=1}^{n}(2i-1)=n^2.
$$

Miền cần chứng minh là $n\ge0$.

### 5.2. Bước cơ sở

Tại $n=0$:

$$
\sum_{i=1}^{0}(2i-1)=0=0^2.
$$

Vậy $P(0)$ đúng.

### 5.3. Giả thiết quy nạp

Lấy $k\ge0$ tùy ý và giả sử:

$$
\sum_{i=1}^{k}(2i-1)=k^2.
$$

### 5.4. Bước chuyển

Cần chứng minh:

$$
\sum_{i=1}^{k+1}(2i-1)=(k+1)^2.
$$

Tách số hạng cuối:

$$
\begin{aligned}
\sum_{i=1}^{k+1}(2i-1)
&=\sum_{i=1}^{k}(2i-1)+\bigl(2(k+1)-1\bigr)\\
&=k^2+(2k+1)\\
&=(k+1)^2.
\end{aligned}
$$

Dòng thứ hai sử dụng đúng giả thiết quy nạp để thay tổng $k$ số hạng bằng $k^2$.

Vậy $P(k+1)$ đúng nếu $P(k)$ đúng.

### 5.5. Kết luận

Có $P(0)$ và có bước chuyển $P(k)\rightarrow P(k+1)$ với mọi $k\ge0$. Theo nguyên lý quy nạp, công thức đúng với mọi số tự nhiên $n$.

### 5.6. Lỗi chỉ số dễ gặp

Số lẻ thứ $k+1$ là:

$$
2(k+1)-1=2k+1,
$$

không phải $2k-1$. Số $2k-1$ đã là số hạng cuối của tổng ở chỉ số $k$.

Viết riêng mục tiêu $P(k+1)$ trước khi biến đổi giúp tránh thêm nhầm số hạng.

## 6. Ví dụ với bước cơ sở bắt đầu từ 4

Cần chứng minh:

$$
\forall n\in\mathbb Z,\ n\ge4:\quad 2^n\ge n^2.
$$

### 6.1. Bước cơ sở

Tại $n=4$:

$$
2^4=16=4^2.
$$

Vậy phát biểu đúng ở chỉ số đầu cần xét.

### 6.2. Giả thiết quy nạp

Lấy $k\ge4$ tùy ý. Giả sử:

$$
2^k\ge k^2.
$$

### 6.3. Bước chuyển

Ta có:

$$
2^{k+1}=2\cdot2^k\ge2k^2.
$$

Để đi đến kết luận, cần so sánh $2k^2$ với $(k+1)^2$:

$$
\begin{aligned}
2k^2-(k+1)^2
&=k^2-2k-1\\
&=(k-1)^2-2.
\end{aligned}
$$

Vì $k\ge4$, ta có $k-1\ge3$, nên:

$$
(k-1)^2-2\ge9-2=7>0.
$$

Do đó $2k^2\ge(k+1)^2$, và:

$$
2^{k+1}\ge(k+1)^2.
$$

Bước chuyển hoàn tất. Suy ra $2^n\ge n^2$ với mọi $n\ge4$.

### 6.4. Vì sao không thể chỉ bắt đầu từ 0?

Tại $n=0,1,2$, bất đẳng thức đều đúng, nhưng tại $n=3$:

$$
2^3=8<9=3^2.
$$

Vì vậy không thể có một bước chuyển hợp lệ từ mọi $k\ge0$ cho phát biểu này. Riêng liên kết $P(2)\rightarrow P(3)$ đã sai.

Một vài giá trị đầu đúng không bảo đảm chuỗi không bị đứt. Miền $n\ge4$ và điều kiện $k\ge4$ trong bước chuyển là những phần thực sự được sử dụng trong chứng minh.

## 7. Ví dụ chia hết: dùng giả thiết dưới dạng nhân chứng nguyên

Chứng minh:

$$
\forall n\ge0:\quad 3\mid(4^n-1),
$$

với $n$ là số nguyên.

### 7.1. Bước cơ sở

Tại $n=0$:

$$
4^0-1=0=3\cdot0.
$$

Vậy 3 chia hết biểu thức tại chỉ số đầu. Một số nguyên khác 0 vẫn chia hết 0, vì 0 là bội của nó.

### 7.2. Giả thiết quy nạp

Lấy $k\ge0$ tùy ý. Giả sử:

$$
3\mid(4^k-1).
$$

Theo định nghĩa chia hết, tồn tại $t\in\mathbb Z$ sao cho:

$$
4^k-1=3t.
$$

### 7.3. Bước chuyển

Biến đổi biểu thức ở chỉ số $k+1$ để lộ biểu thức ở chỉ số $k$:

$$
\begin{aligned}
4^{k+1}-1
&=4\cdot4^k-1\\
&=4(4^k-1)+3\\
&=4\cdot3t+3\\
&=3(4t+1).
\end{aligned}
$$

Vì $4t+1\in\mathbb Z$, ta có $3\mid(4^{k+1}-1)$.

Suy ra phát biểu đúng với mọi $n\ge0$.

Đối với tính chia hết, giả thiết quy nạp thường được khai thác bằng cách đưa vào một số nguyên làm nhân chứng. Việc chỉ viết “theo giả thiết thì biểu thức tiếp theo cũng chia hết” mà không chỉ ra quan hệ giữa chúng sẽ bỏ qua bước cần chứng minh.

## 8. Ba thành phần không thay thế được cho nhau

### 8.1. Có cơ sở nhưng thiếu bước chuyển

Đặt:

$$
P(n):\quad n\le100.
$$

Ta kiểm tra được $P(0)$, thậm chí $P(1),\ldots,P(100)$. Nhưng $P(101)$ sai. Không có bước chuyển hợp lệ cho mọi $k\ge0$.

### 8.2. Có bước chuyển nhưng không có cơ sở

Đặt:

$$
Q(n):\quad 2^n=0.
$$

Nếu giả sử $2^k=0$, thì:

$$
2^{k+1}=2\cdot2^k=0.
$$

Kéo theo $Q(k)\rightarrow Q(k+1)$ là hợp lệ. Nhưng $Q(0)$ sai vì $2^0=1$. Không có điểm bắt đầu đúng để truyền tính chất đi.

Một bước chuyển là mệnh đề điều kiện. Nó không tự làm tiền đề của nó đúng.

### 8.3. Chuyển nhảy hai bước không bao phủ mọi chỉ số từ một cơ sở

Nếu có $P(0)$ và chỉ chứng minh được:

$$
P(k)\rightarrow P(k+2),
$$

thì chuỗi bắt đầu từ 0 chỉ đi qua các chỉ số:

$$
0,2,4,6,\ldots
$$

Các chỉ số lẻ chưa được bao phủ. Nếu cùng một bước chuyển đúng cho mọi $k\ge0$, cần thêm $P(1)$ để khởi động chuỗi $1,3,5,\ldots$.

Số bước cơ sở cần thiết phụ thuộc vào dạng bước chuyển. Không phải mọi lập luận có chữ “quy nạp” đều dùng đúng một cơ sở và bước cộng 1.

## 9. Một bước chuyển tưởng đúng nhưng bị hổng ở đầu

Xét phát biểu sai:

> Mọi danh sách gồm $n\ge1$ số nguyên đều có các phần tử bằng nhau.

Tại $n=1$, phát biểu đúng. Một lập luận sai có thể tiếp tục:

- Giả sử mọi danh sách $k$ phần tử đều có các phần tử bằng nhau.
- Với danh sách $k+1$ phần tử, xét $k$ phần tử đầu và $k$ phần tử cuối.
- Theo giả thiết, mỗi danh sách con có các phần tử bằng nhau.
- Hai danh sách con có phần tử chung, nên mọi phần tử của danh sách lớn bằng nhau.

Lỗi nằm ở câu khẳng định có phần tử chung. Hai danh sách con giao nhau ở $k-1$ vị trí, nên chỉ chắc chắn có vị trí chung khi $k\ge2$.

Ở bước đầu $k=1$, danh sách lớn có hai phần tử. Danh sách con đầu chỉ chứa phần tử thứ nhất; danh sách con cuối chỉ chứa phần tử thứ hai. Chúng không có phần tử chung.

Ví dụ `[1, 2]` cho thấy cả hai danh sách một phần tử đều đồng nhất riêng, nhưng không thể suy ra $1=2$.

Lập luận không chứng minh được $P(1)\rightarrow P(2)$. Vì chuỗi đứt ngay sau cơ sở, nó không thể xác lập kết luận tổng quát.

Khi đọc một bước chuyển, phải kiểm tra nó hoạt động tại **giá trị nhỏ nhất của $k$**, chứ không chỉ tại các giá trị đủ lớn.

## 10. Liên hệ với vòng lặp tính tổng

Quy nạp theo số phần tử đã xử lý giải thích cấu trúc của nhiều chứng minh bất biến.

Cho một mảng hữu hạn $A$ gồm $n$ số nguyên, không thay đổi trong lúc tính. Dùng số nguyên toán học để mô tả phép cộng:

```text
sum = 0
i = 0

while i < n:
    sum = sum + A[i]
    i = i + 1

return sum
```

Cần chứng minh sau khi xử lý $k$ phần tử, với $0\le k\le n$:

$$
i=k,
\qquad
sum=\sum_{j=0}^{k-1}A[j].
$$

### 10.1. Cơ sở tương ứng với khởi tạo

Trước khi xử lý phần tử nào, $k=0$, $i=0$ và `sum = 0`. Tổng rỗng bằng 0, nên phát biểu đúng.

### 10.2. Giả thiết quy nạp tương ứng với trạng thái trước một lượt

Giả sử đã xử lý $k$ phần tử và:

$$
sum=\sum_{j=0}^{k-1}A[j],
\qquad i=k.
$$

Muốn thực hiện lượt tiếp theo, cần $k<n$. Điều này bảo đảm chỉ số $A[k]$ hợp lệ.

### 10.3. Bước chuyển tương ứng với thân vòng lặp

Sau lệnh cộng:

$$
sum_{new}
=\sum_{j=0}^{k-1}A[j]+A[k]
=\sum_{j=0}^{k}A[j].
$$

Sau lệnh tăng chỉ số, $i_{new}=k+1$. Phát biểu đúng sau khi xử lý $k+1$ phần tử.

### 10.4. Kết luận ở thời điểm dừng

Mỗi lượt tăng $i$ đúng 1 và chỉ chạy khi $i<n$, nên sau hữu hạn lượt ta đạt $i=n$. Khi đó:

$$
sum=\sum_{j=0}^{n-1}A[j].
$$

Với mảng rỗng $n=0$, cơ sở đã cho ngay kết quả 0 và vòng lặp không thực hiện lượt nào.

Trong bài toán này, bước chuyển chỉ cần chứng minh với $0\le k<n$, vì miền chỉ số cần bao phủ là đoạn hữu hạn từ 0 đến $n$. Nếu cài đặt bằng kiểu số có giới hạn, cần kiểm tra thêm phép cộng có khớp với mô hình số nguyên đã dùng hay không.

## 11. Những lỗi thường gặp và cách sửa

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Không định nghĩa $P(n)$ | Khó biết chính xác đang giả sử và chứng minh gì | Viết phát biểu cùng miền ngay từ đầu |
| Chọn cơ sở ngoài miền | Biểu thức có thể không xác định hoặc không liên quan | Dùng chỉ số đầu thực sự của định lý |
| Bỏ cơ sở | Có quy tắc truyền nhưng chưa có điểm khởi đầu đúng | Chứng minh trực tiếp $P(n_0)$ |
| Giả sử $P(k+1)$ để chứng minh $P(k+1)$ | Lập luận vòng quanh | Chỉ giả sử $P(k)$ trong bước quy nạp thường |
| Chỉ xét một giá trị cụ thể của $k$ | Chưa chứng minh bước chuyển cho mọi chỉ số | Lấy $k$ tùy ý với điều kiện miền rõ ràng |
| Viết sai số hạng cuối | Bước chuyển không còn đúng với $P(k+1)$ | Thay chỉ số vào công thức trước khi rút gọn |
| Dùng điều kiện $k\ge2$ nhưng bắt đầu từ 0 | Có thể hổng ở các liên kết đầu | Kiểm tra riêng hoặc điều chỉnh miền và cơ sở |
| Chuyển $k$ sang $k+2$ nhưng chỉ có một cơ sở | Bỏ sót một lớp chỉ số | Khởi tạo đủ các chuỗi chỉ số cần bao phủ |
| Kiểm tra nhiều số rồi gọi là quy nạp | Thiếu lập luận cho chỉ số tùy ý | Chứng minh kéo theo $P(k)\rightarrow P(k+1)$ |
| Không ghi kết luận theo nguyên lý quy nạp | Chưa nối các phần thành phát biểu tổng quát | Nêu rõ cơ sở, bước chuyển và miền kết luận |

## 12. Bài tập tự kiểm tra

### Bài 1: Xác định ba thành phần

Với công thức:

$$
1+2+\cdots+n=\frac{n(n+1)}2,
\qquad n\ge1,
$$

hãy viết bước cơ sở, giả thiết quy nạp và mục tiêu bước chuyển.

**Gợi ý đáp án:** cơ sở $n=1$ cho $1=1\cdot2/2$. Giả sử tổng đến $k$ bằng $k(k+1)/2$ với $k\ge1$ tùy ý. Cần chứng minh tổng đến $k+1$ bằng $(k+1)(k+2)/2$; cộng thêm $k+1$ vào tổng cũ và rút gọn.

### Bài 2: Một bất đẳng thức đơn giản

Chứng minh $2^n\ge n+1$ với mọi số nguyên $n\ge0$.

**Gợi ý đáp án:** cơ sở $n=0$ cho $1\ge1$. Nếu $2^k\ge k+1$, thì $2^{k+1}\ge2k+2\ge k+2$ vì $k\ge0$.

### Bài 3: Lỗi bỏ cơ sở

Một người chỉ viết: “Nếu $5^k=0$ thì $5^{k+1}=5\cdot5^k=0$; vậy $5^n=0$ với mọi $n\ge0$.” Sai ở đâu?

**Gợi ý đáp án:** bước chuyển là kéo theo hợp lệ, nhưng không có cơ sở đúng. Tại $n=0$, $5^0=1\ne0$. Không thể dùng một kéo theo để tự suy ra tiền đề của nó.

### Bài 4: Thêm sai số hạng

Khi chứng minh tổng $n$ số lẻ đầu tiên bằng $n^2$, một người cộng $2k-1$ vào tổng ở chỉ số $k$ để chuyển sang $k+1$. Cần sửa gì?

**Gợi ý đáp án:** tổng ở chỉ số $k$ đã chứa số hạng $2k-1$. Số hạng cần thêm là $2(k+1)-1=2k+1$.

### Bài 5: Bước nhảy hai đơn vị

Biết $P(2)$ và có $P(k)\rightarrow P(k+2)$ với mọi $k\ge2$. Có đủ kết luận $P(n)$ với mọi $n\ge2$ không?

**Gợi ý đáp án:** chưa. Từ cơ sở 2 chỉ đến được 2, 4, 6, … Cần thêm cơ sở 3 để bao phủ 3, 5, 7, …, hoặc có một bước chuyển khác nối được các chỉ số còn thiếu.

## 13. Mẫu tự kiểm tra một bài quy nạp

Trước khi hoàn tất, có thể đối chiếu:

1. $P(n)$ đã ghi đầy đủ và có nghĩa trên miền nào?
2. Cơ sở có đúng tại chỉ số đầu của miền đó không?
3. $k$ trong bước chuyển có được chọn tùy ý với đúng điều kiện không?
4. Giả thiết đang dùng có chính xác là $P(k)$ không?
5. Mục tiêu có chính xác là $P(k+1)$ không?
6. Chỗ dùng giả thiết quy nạp nằm ở dòng nào?
7. Bước chuyển có hoạt động ngay từ giá trị nhỏ nhất của $k$ không?
8. Các cơ sở và bước nhảy có bao phủ mọi chỉ số cần kết luận không?

Bước cơ sở xác lập điểm bắt đầu, giả thiết quy nạp cung cấp thông tin cục bộ, và bước chuyển chứng minh thông tin đó truyền sang chỉ số kế tiếp. Khi ba phần khớp nhau về phát biểu và miền chỉ số, nguyên lý quy nạp cho phép kết luận cho toàn bộ dãy trường hợp được yêu cầu.