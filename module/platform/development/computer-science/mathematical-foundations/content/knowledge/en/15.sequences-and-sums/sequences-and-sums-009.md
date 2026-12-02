# Tổng kép và đổi thứ tự lấy tổng hữu hạn

Một tổng kép thường xuất hiện khi mỗi đối tượng ở vòng ngoài có nhiều đóng góp ở vòng trong: các phần tử của một ma trận, các cặp chỉ số trong một vùng tam giác hoặc số lần một số hạng xuất hiện trong nhiều tổng tiền tố.

Đổi thứ tự lấy tổng giúp nhìn cùng một tập đóng góp từ một hướng khác. Bước quan trọng nhất là giữ nguyên **miền các cặp chỉ số**, rồi viết lại các cận theo thứ tự mới. Với tổng hữu hạn của các số thực hoặc số phức, tính kết hợp và giao hoán của phép cộng bảo đảm giá trị được giữ nguyên.

## 1. Tổng kép là tổng trên một tập cặp chỉ số

Xét

$$
S=\sum_{i=1}^{m}\sum_{j=1}^{n}a_{ij}.
$$

Nghĩa là với mỗi $i$, ta cộng các số hạng theo $j$, rồi cộng những kết quả ấy theo $i$:

$$
S=(a_{11}+\cdots+a_{1n})+\cdots+(a_{m1}+\cdots+a_{mn}).
$$

Miền chỉ số là hình chữ nhật rời rạc

$$
D=\{(i,j)\mid1\le i\le m,\ 1\le j\le n\}.
$$

Một cách viết nhấn mạnh bản chất là

$$
S=\sum_{(i,j)\in D}a_{ij}.
$$

Thứ tự lấy tổng mô tả cách liệt kê miền $D$. Để đổi thứ tự đúng, cần mỗi cặp trong $D$ vẫn xuất hiện đúng một lần và không thêm cặp ngoài $D$.

Trong bài, các miền đều hữu hạn và mỗi số hạng được xác định. Số hạng có thể âm; không cần giả thiết mọi số hạng đều không âm để đổi thứ tự một tổng hữu hạn.

## 2. Miền chữ nhật: đổi thứ tự trực tiếp

Vì các cận không phụ thuộc nhau:

$$
\boxed{
\sum_{i=1}^{m}\sum_{j=1}^{n}a_{ij}
=\sum_{j=1}^{n}\sum_{i=1}^{m}a_{ij}.
}
$$

Vế trái cộng theo hàng rồi theo các hàng. Vế phải cộng theo cột rồi theo các cột.

### Ví dụ số

Cho ma trận

$$
A=\begin{pmatrix}
1&2&3\\
4&5&6
\end{pmatrix}.
$$

Cộng theo hàng:

$$
(1+2+3)+(4+5+6)=6+15=21.
$$

Cộng theo cột:

$$
(1+4)+(2+5)+(3+6)=5+7+9=21.
$$

Các số hạng không đổi; chỉ cách nhóm chúng thay đổi.

### Không đổi vị trí của chỉ số trong số hạng một cách tùy ý

Đổi thứ tự lấy tổng giữ số hạng là $a_{ij}$:

$$
\sum_j\sum_i a_{ij}.
$$

Nó không tự cho phép thay bằng $a_{ji}$. Nếu đổi tên các biến chỉ số, phải đổi nhất quán toàn bộ cận và biểu thức. Với ma trận không vuông, một chỉ số bị đảo còn có thể vượt ngoài miền được định nghĩa.

## 3. Vì sao trường hợp cận phụ thuộc nhau cần viết lại?

Xét tổng tam giác

$$
S=\sum_{i=1}^{n}\sum_{j=1}^{i}a_{ij}.
$$

Miền của nó là

$$
D=\{(i,j)\mid1\le j\le i\le n\}.
$$

Với $n=4$, các cặp gồm:

```text
i=1: (1,1)
i=2: (2,1), (2,2)
i=3: (3,1), (3,2), (3,3)
i=4: (4,1), (4,2), (4,3), (4,4)
```

Bảng vị trí cho thấy miền tam giác:

| $i\backslash j$ | $1$ | $2$ | $3$ | $4$ |
|---|---|---|---|---|
| $1$ | Có |  |  |  |
| $2$ | Có | Có |  |  |
| $3$ | Có | Có | Có |  |
| $4$ | Có | Có | Có | Có |

Nếu cố định $j$ trước, các giá trị hợp lệ của $i$ là

$$
j,j+1,\ldots,n.
$$

Do đó:

$$
\boxed{
\sum_{i=1}^{n}\sum_{j=1}^{i}a_{ij}
=\sum_{j=1}^{n}\sum_{i=j}^{n}a_{ij}.
}
$$

Không thể chỉ đổi hai ký hiệu sigma rồi giữ nguyên một cận đang phụ thuộc vào biến chưa được chọn.

## 4. Quy trình đổi thứ tự trên một miền bất kỳ

Một cách làm có hệ thống gồm năm bước.

### Bước 1: Viết miền bằng điều kiện đồng thời

Ví dụ:

$$
D=\{(i,j)\in\mathbb Z^2\mid1\le i\le n,\ i\le j\le2i\}.
$$

### Bước 2: Tìm miền của biến sẽ làm chỉ số ngoài

Nếu chọn $j$ làm chỉ số ngoài, giá trị nhỏ nhất là $1$ và lớn nhất là $2n$.

### Bước 3: Cố định biến ngoài rồi giải bất đẳng thức cho biến trong

Từ $i\le j\le2i$:

$$
i\le j,\qquad i\ge\frac j2.
$$

Vì $i$ nguyên và còn có $i\le n$:

$$
\left\lceil\frac j2\right\rceil
\le i\le\min(j,n).
$$

### Bước 4: Viết tổng mới

$$
\boxed{
\sum_{i=1}^{n}\sum_{j=i}^{2i}a_{ij}
=\sum_{j=1}^{2n}
\sum_{i=\lceil j/2\rceil}^{\min(j,n)}a_{ij}.
}
$$

### Bước 5: Kiểm tra lại bằng một miền nhỏ

Với $n=2$, tổng ban đầu có các cặp

$$
(1,1),(1,2),(2,2),(2,3),(2,4).
$$

Theo $j$, ta có:

- $j=1$: $i=1$.
- $j=2$: $i=1,2$.
- $j=3$: $i=2$.
- $j=4$: $i=2$.

Hai cách liệt kê cho cùng năm cặp. Kiểm tra nhỏ giúp phát hiện lỗi cận, còn việc giải hệ bất đẳng thức là cơ sở chứng minh tổng quát.

## 5. Đếm số lần một số hạng xuất hiện

Một ứng dụng quan trọng là khi số hạng chỉ phụ thuộc một chỉ số.

Cho các số $b_1,\ldots,b_n$. Xét

$$
S=\sum_{i=1}^{n}\sum_{j=1}^{i}b_j.
$$

Sau khi đổi thứ tự:

$$
S=\sum_{j=1}^{n}\sum_{i=j}^{n}b_j.
$$

Với $j$ cố định, số $b_j$ không đổi theo $i$ và xuất hiện $n-j+1$ lần. Vì vậy:

$$
\boxed{
\sum_{i=1}^{n}\sum_{j=1}^{i}b_j
=\sum_{j=1}^{n}(n-j+1)b_j.
}
$$

Đây là một phép đếm bội số xuất hiện: $b_1$ nằm trong mọi tổng tiền tố, còn $b_n$ chỉ nằm trong tổng cuối.

### Ví dụ với $b_j=j$

Ta có

$$
\begin{aligned}
\sum_{i=1}^{n}\sum_{j=1}^{i}j
&=\sum_{j=1}^{n}j(n-j+1)\\
&=(n+1)\sum_{j=1}^{n}j-\sum_{j=1}^{n}j^2.
\end{aligned}
$$

Dùng các công thức tổng hữu hạn:

$$
\sum_{j=1}^{n}j=\frac{n(n+1)}2,
$$

$$
\sum_{j=1}^{n}j^2=\frac{n(n+1)(2n+1)}6,
$$

suy ra

$$
\boxed{
\sum_{i=1}^{n}\sum_{j=1}^{i}j
=\frac{n(n+1)(n+2)}6.
}
$$

Với $n=3$, vế trái là $1+(1+2)+(1+2+3)=10$, khớp công thức.

## 6. Tổng của các tổng điều hòa

Đặt

$$
H_i=\sum_{j=1}^{i}\frac1j.
$$

Xét

$$
\sum_{i=1}^{n}H_i
=\sum_{i=1}^{n}\sum_{j=1}^{i}\frac1j.
$$

Theo công thức đếm số lần xuất hiện:

$$
\begin{aligned}
\sum_{i=1}^{n}H_i
&=\sum_{j=1}^{n}\frac{n-j+1}{j}\\
&=\sum_{j=1}^{n}\left(\frac{n+1}{j}-1\right)\\
&=(n+1)H_n-n.
\end{aligned}
$$

Vậy

$$
\boxed{\sum_{i=1}^{n}H_i=(n+1)H_n-n.}
$$

Thay vì phải tính từng $H_i$ riêng rồi cộng, ta nhìn trực tiếp xem số hạng $1/j$ đã được sử dụng bao nhiêu lần.

Với $n=3$:

$$
H_1+H_2+H_3=1+\frac32+\frac{11}6=\frac{13}3,
$$

và

$$
4H_3-3=4\cdot\frac{11}6-3=\frac{13}3.
$$

Nếu đã biết $H_n=\Theta(\log n)$, đẳng thức còn giúp phân tích bậc tăng trưởng của tổng các $H_i$.

## 7. Tách và ghép trên miền chữ nhật

### 7.1. Số hạng tách thành tích

Nếu $a_{ij}=u_i v_j$, ta có

$$
\begin{aligned}
\sum_{i=1}^{m}\sum_{j=1}^{n}u_i v_j
&=\sum_{i=1}^{m}u_i\left(\sum_{j=1}^{n}v_j\right)\\
&=\left(\sum_{i=1}^{m}u_i\right)
\left(\sum_{j=1}^{n}v_j\right).
\end{aligned}
$$

Đẳng thức này dùng luật phân phối. Không cần lập toàn bộ $mn$ tích riêng nếu mục tiêu chỉ là tổng và dữ liệu được cho dưới dạng hai dãy $u,v$.

### 7.2. Số hạng tách thành tổng

Nếu $a_{ij}=u_i+v_j$:

$$
\boxed{
\sum_{i=1}^{m}\sum_{j=1}^{n}(u_i+v_j)
=n\sum_{i=1}^{m}u_i+m\sum_{j=1}^{n}v_j.
}
$$

Mỗi $u_i$ xuất hiện $n$ lần, mỗi $v_j$ xuất hiện $m$ lần.

### 7.3. Cận phụ thuộc có thể ngăn việc tách tích

Trên miền tam giác:

$$
\sum_{i=1}^{n}\sum_{j=1}^{i}u_i v_j
=\sum_{i=1}^{n}u_i\left(\sum_{j=1}^{i}v_j\right).
$$

Tổng bên trong còn phụ thuộc $i$, nên không thể kéo nó ra ngoài như một hằng số chung.

Một phép biến đổi đúng trên miền chữ nhật cần được kiểm tra lại khi miền chỉ số thay đổi.

## 8. Đường chéo và các cặp không có thứ tự

Miền vuông $1\le i,j\le n$ tách thành ba phần không giao nhau:

$$
i=j,\qquad i<j,\qquad i>j.
$$

Do đó:

$$
\boxed{
\sum_{i=1}^{n}\sum_{j=1}^{n}a_{ij}
=\sum_{i=1}^{n}a_{ii}
+\sum_{1\le i<j\le n}(a_{ij}+a_{ji}).
}
$$

Nếu có tính đối xứng $a_{ij}=a_{ji}$, công thức rút thành

$$
\sum_{i=1}^{n}\sum_{j=1}^{n}a_{ij}
=\sum_{i=1}^{n}a_{ii}
+2\sum_{1\le i<j\le n}a_{ij}.
$$

Điều kiện đối xứng phải được nêu rõ trước khi thay $a_{ij}+a_{ji}$ bằng $2a_{ij}$.

### Ví dụ đếm cặp

Số cặp có thứ tự với $i\ne j$ là $n(n-1)$. Mỗi cặp không có thứ tự gồm hai phần tử khác nhau tương ứng với hai cặp có thứ tự, nên số cặp $i<j$ là

$$
\frac{n(n-1)}2.
$$

Khi viết tổng theo vòng lặp, miền $i<j$ có thể dùng:

$$
\sum_{i=1}^{n-1}\sum_{j=i+1}^{n}a_{ij}
=\sum_{j=2}^{n}\sum_{i=1}^{j-1}a_{ij}.
$$

Đường chéo không xuất hiện ở cả hai vế.

## 9. Đổi biến theo đường chéo: đưa tổng về dạng tích chập

Đổi thứ tự là một trường hợp của việc liệt kê lại miền bằng một song ánh. Ta cũng có thể dùng một chỉ số mới như $k=i+j$.

Xét miền

$$
D=\{(i,j)\mid i,j\ge0,\ i+j\le n\}.
$$

Tổng ban đầu là

$$
S=\sum_{i=0}^{n}\sum_{j=0}^{n-i}u_i v_j.
$$

Đặt $k=i+j$. Khi ấy:

$$
0\le k\le n,\qquad0\le i\le k,\qquad j=k-i.
$$

Mỗi cặp $(i,j)$ tương ứng duy nhất với cặp $(k,i)$. Do đó:

$$
\boxed{
\sum_{i=0}^{n}\sum_{j=0}^{n-i}u_i v_j
=\sum_{k=0}^{n}\sum_{i=0}^{k}u_i v_{k-i}.
}
$$

Tổng trong

$$
c_k=\sum_{i=0}^{k}u_i v_{k-i}
$$

là hệ số dạng tích chập của hai dãy. Đây là dạng xuất hiện khi nhân các đa thức: để tạo số mũ $k$, ta ghép những số mũ $i,j$ có tổng bằng $k$.

Bài học phương pháp vẫn giữ nguyên: tìm phép chuyển chỉ số, mô tả đúng miền mới và kiểm tra mỗi phần tử được đếm đúng một lần.

## 10. Một miền theo tích và cách đếm ước

Xét các cặp nguyên dương thỏa

$$
ij\le n.
$$

Miền có thể được liệt kê bằng

$$
1\le i\le n,\qquad1\le j\le\left\lfloor\frac ni\right\rfloor.
$$

Với số hạng $1$, tổng đếm số cặp là

$$
\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor.
$$

Ta cũng có thể nhóm các cặp theo giá trị $k=ij$. Với $k$ cố định, mỗi ước dương $i$ của $k$ xác định duy nhất $j=k/i$.

Nếu $d(k)$ là số ước dương của $k$, suy ra

$$
\boxed{
\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
=\sum_{k=1}^{n}d(k).
}
$$

Tổng bên trái đếm theo thừa số thứ nhất; tổng bên phải đếm theo tích. Đây là một ví dụ về phép đếm đôi: hai biểu thức khác nhau đếm cùng một tập hữu hạn.

Với $n=4$, vế trái là $4+2+1+1=8$. Vế phải là $d(1)+d(2)+d(3)+d(4)=1+2+2+3=8$.

## 11. Dùng hàm chỉ báo để mô tả miền

Nếu $D$ nằm trong hình chữ nhật hữu hạn $I\times J$, có thể dùng hàm chỉ báo

$$
\mathbf1_D(i,j)=
\begin{cases}
1,&(i,j)\in D,\\
0,&(i,j)\notin D.
\end{cases}
$$

Nếu $a_{ij}$ đã được định nghĩa trên cả hình chữ nhật, thì

$$
\sum_{(i,j)\in D}a_{ij}
=\sum_{i\in I}\sum_{j\in J}\mathbf1_D(i,j)a_{ij}.
$$

Bây giờ có thể đổi thứ tự trên hình chữ nhật rồi đọc lại điều kiện $\mathbf1_D=1$ để tìm cận mới.

Nếu số hạng chỉ được định nghĩa trên $D$, cần mở rộng nó bằng $0$ ra ngoài miền trước khi viết tổng hình chữ nhật. Không thể dùng “$0$ nhân với một biểu thức chưa xác định” như một giá trị đã có nghĩa.

Cách dùng chỉ báo hữu ích khi miền được mô tả bởi nhiều điều kiện, hoặc khi muốn chuyển một bài toán đếm thành tổng các giá trị $0,1$.

## 12. Liên hệ với vòng lặp và chi phí tính toán

Tổng tam giác

$$
\sum_{i=1}^{n}\sum_{j=1}^{i}a_{ij}
$$

tương ứng với mã giả:

```text
total = 0
for i from 1 to n:
    for j from 1 to i:
        total = total + value(i, j)
```

Sau khi đổi thứ tự:

```text
total = 0
for j from 1 to n:
    for i from j to n:
        total = total + value(i, j)
```

Nếu `value(i, j)` là một giá trị cố định độc lập với thứ tự thực thi và phép cộng là phép cộng chính xác, hai đoạn gộp cùng các số hạng.

### 12.1. Đổi thứ tự không tự giảm số lượng số hạng

Cả hai cùng xét

$$
1+2+\cdots+n=\frac{n(n+1)}2
$$

cặp. Do đó, nếu mỗi lần xử lý có chi phí hằng số, riêng việc đảo hai vòng không đổi bậc $\Theta(n^2)$.

Lợi ích có thể nằm ở việc tạo một công thức mới, tận dụng kết quả tích lũy hoặc thay đổi cách truy cập dữ liệu. Muốn giảm số phép toán, cần phân tích biến đổi cụ thể chứ không chỉ thứ tự liệt kê.

Ví dụ, với số hạng tách được thành $u_i v_j$ trên miền chữ nhật, tính hai tổng riêng rồi nhân có thể tránh việc tạo mọi tích $u_i v_j$. Điều này sử dụng cấu trúc đặc biệt của số hạng.

### 12.2. Phụ thuộc giữa các vòng cần được giữ đúng

Nếu các lần lặp sửa dữ liệu mà những lần sau sẽ đọc, số hạng không còn là một giá trị cố định chỉ phụ thuộc cặp $(i,j)$. Khi đó đổi thứ tự thực thi cần kiểm tra thêm các quan hệ phụ thuộc.

Đẳng thức tổng hữu hạn không tự chứng minh được rằng mọi chương trình có hai vòng lồng nhau đều được phép đổi vòng.

## 13. Phép cộng máy và tổng vô hạn cần giả thiết riêng

### 13.1. Số dấu phẩy động

Phép cộng số thực chính xác có tính kết hợp. Phép cộng có làm tròn có thể không có tính chất đó.

Ví dụ, với mô hình số dấu phẩy động nhị phân độ chính xác kép thông thường, xét

$$
A=\begin{pmatrix}
10^{16}&-10^{16}\\
1&0
\end{pmatrix}.
$$

Cộng hai hàng riêng rồi cộng kết quả có thể cho $1$. Cộng hai cột riêng rồi cộng kết quả có thể cho $0$, vì $10^{16}+1$ bị làm tròn về $10^{16}$.

Đẳng thức trên số thực vẫn đúng; khác biệt đến từ mô hình tính toán có làm tròn. Khi cần giá trị chính xác trong một miền hữu hạn, phải chọn cách biểu diễn và phép toán phù hợp.

### 13.2. Không tự mở rộng kết quả hữu hạn sang vô hạn

Với tổng kép vô hạn, hội tụ và điều kiện cho phép đổi thứ tự là những vấn đề riêng. Chỉ việc mọi hàng hoặc mọi cột có tổng chưa đủ để dùng nguyên kết luận hữu hạn.

Ví dụ, với $i,j\ge1$, đặt $a_{ij}=1$ nếu $j=i$, bằng $-1$ nếu $j=i+1$, và bằng $0$ ở các vị trí khác.

Mỗi hàng có tổng $0$, nên cộng các tổng hàng cho $0$. Cột đầu có tổng $1$, các cột sau có tổng $0$, nên cộng các tổng cột cho $1$.

Ví dụ vô hạn này không mâu thuẫn với định lý hữu hạn: một hình chữ nhật cắt hữu hạn vẫn có cùng tổng theo hai thứ tự. Khi đưa các cận ra vô hạn, cần kiểm tra phép chuyển giới hạn và điều kiện hội tụ.

## 14. Trường hợp biên và kiểm tra miền

Ta quy ước tổng trên miền rỗng bằng $0$. Với ký hiệu khoảng chỉ số trong bài, nếu cận dưới lớn hơn cận trên thì tổng tương ứng rỗng.

Ví dụ, khi $n=0$:

$$
\sum_{i=1}^{n}\sum_{j=1}^{i}a_{ij}=0.
$$

Khi kiểm tra một công thức đổi thứ tự, nên hỏi:

1. Giá trị nhỏ nhất và lớn nhất của biến ngoài mới là gì?
2. Với mỗi giá trị ấy, biến trong chạy qua những số nguyên nào?
3. Có cần floor, ceiling, min hoặc max không?
4. Đường biên có được lấy hay không?
5. Các miền nhỏ có cho cùng danh sách cặp không?

Kiểm tra số lượng cặp là một phép kiểm tra cần thiết nhưng chưa đủ: hai miền khác nhau có thể cùng số phần tử. Cần giữ đúng cả điều kiện của từng cặp.

## 15. Các lỗi thường gặp

| Lỗi | Cách sửa |
|---|---|
| Chỉ đổi vị trí hai sigma, giữ nguyên cận phụ thuộc | Viết miền chung rồi giải lại cận theo thứ tự mới. |
| Đổi $a_{ij}$ thành $a_{ji}$ mà không giải thích | Giữ nguyên số hạng, hoặc đổi tên toàn bộ chỉ số nhất quán. |
| Đếm đoạn từ $j$ đến $n$ thành $n-j$ phần tử | Số lượng là $n-j+1$. |
| Kéo một tổng phụ thuộc $i$ ra ngoài tổng theo $i$ | Chỉ đưa ra ngoài biểu thức không phụ thuộc chỉ số đang lấy tổng. |
| Nhân đôi phần tam giác mà không có đối xứng | Tách thành $a_{ij}+a_{ji}$; chỉ gộp thành $2a_{ij}$ khi hai số hạng bằng nhau. |
| Chia theo vùng nhưng bỏ sót hoặc đếm lặp đường biên | Mô tả các miền không giao nhau và kiểm tra dấu $<$, $\le$. |
| Đổi hai vòng nên số lần xử lý tự giảm | Miền cặp không đổi thì số hạng không đổi; cần thêm một biến đổi khai thác cấu trúc. |
| Dùng định lý tổng hữu hạn cho mọi tổng vô hạn | Xét điều kiện hội tụ và chuyển giới hạn riêng. |
| Coi mọi phép cộng máy là cộng chính xác | Phân tích làm tròn hoặc giới hạn kiểu dữ liệu khi triển khai. |

## 16. Bài tập tự kiểm tra

### Bài 1: Miền tam giác dưới

Đổi thứ tự của

$$
\sum_{i=1}^{n}\sum_{j=1}^{i}a_{ij}.
$$

**Lời giải:**

$$
\sum_{j=1}^{n}\sum_{i=j}^{n}a_{ij}.
$$

Miền chung là $1\le j\le i\le n$.

### Bài 2: Tam giác không có đường chéo

Đổi thứ tự của

$$
\sum_{i=1}^{n}\sum_{j=i+1}^{n}b_{ij}.
$$

**Lời giải:**

$$
\sum_{j=2}^{n}\sum_{i=1}^{j-1}b_{ij}.
$$

Hàng $i=n$ của tổng ban đầu rỗng, phù hợp với quy ước tổng rỗng.

### Bài 3: Đếm số lần xuất hiện

Rút gọn

$$
\sum_{i=1}^{n}\sum_{j=1}^{i}x_j
$$

thành một tổng đơn.

**Lời giải:**

$$
\sum_{j=1}^{n}(n-j+1)x_j.
$$

Số $x_j$ xuất hiện trong mọi tổng có $i\ge j$.

### Bài 4: Miền có ceiling

Đổi thứ tự của

$$
\sum_{i=1}^{n}\sum_{j=i}^{2i}c_{ij}.
$$

**Lời giải:**

$$
\sum_{j=1}^{2n}\sum_{i=\lceil j/2\rceil}^{\min(j,n)}c_{ij}.
$$

Điều kiện $j\le2i$ tạo ra cận dưới ceiling cho $i$.

### Bài 5: Miền chữ nhật có số hạng tách được

Tính

$$
\sum_{i=1}^{3}\sum_{j=1}^{4}ij.
$$

**Lời giải:**

$$
(1+2+3)(1+2+3+4)=6\cdot10=60.
$$

### Bài 6: Tổng các số điều hòa

Biểu diễn $H_1+\cdots+H_n$ chỉ bằng $H_n$ và $n$.

**Lời giải:** $(n+1)H_n-n$.

### Bài 7: Kiểm tra một lập luận sai

Một người nói $\sum_{i=1}^{n}\sum_{j=1}^{i}a_{ij}=\sum_{j=1}^{n}\sum_{i=1}^{j}a_{ij}$ vì “hai miền đều có $n(n+1)/2$ cặp”. Điều này có đúng với mọi $a_{ij}$ không?

**Lời giải:** Không. Vế trái dùng miền $j\le i$, vế phải dùng miền $i\le j$. Chúng khác nhau ngoài đường chéo. Với $n=2$, cho $a_{21}=1$ và mọi số hạng khác bằng $0$, hai vế lần lượt là $1$ và $0$.

## 17. Cách dùng tổng kép trong lập luận

Hãy bắt đầu bằng miền cặp chỉ số thay vì thao tác trực tiếp với hai dấu sigma. Sau đó chọn cách liệt kê hoặc nhóm miền giúp thấy rõ số lần đóng góp của từng số hạng, các đối xứng hoặc cấu trúc tách được.

Trong một tổng hữu hạn chính xác, đổi thứ tự hợp lệ khi giữ nguyên mọi cặp và số lần xuất hiện. Nguyên tắc ấy kết nối đại số của tổng với đếm đôi, tổng tiền tố, tích chập và phân tích vòng lặp, đồng thời giúp xác định rõ các giả thiết cần bổ sung khi chuyển sang mã máy hoặc miền vô hạn.