# Biến ngẫu nhiên rời rạc và hàm khối xác suất

Một thuật toán có thể thực hiện 2, 4 hoặc 6 đơn vị công việc tùy kết quả của những lựa chọn bên trong. Một hệ thống có thể nhận 0, 1, 2 hoặc nhiều yêu cầu trong một khoảng theo dõi. Để nghiên cứu các đại lượng này, ta cần biết không chỉ chúng có thể nhận những giá trị nào mà còn biết xác suất gắn với từng giá trị.

**Biến ngẫu nhiên rời rạc** và **hàm khối xác suất** cung cấp cách biểu diễn đó. Chúng nối mô hình kết quả của phép thử với một phân bố trên các giá trị số, từ đó cho phép tính xác suất của các ngưỡng, khoảng và điều kiện liên quan đến đại lượng đang quan tâm.

## 1. Biến ngẫu nhiên là một hàm trên kết quả của phép thử

Cho không gian mẫu \(\Omega\). Một biến ngẫu nhiên thực X gán cho mỗi kết quả sơ cấp \(\omega\) một số thực:

\[
X:\Omega\longrightarrow\mathbb R.
\]

Trong mô hình hữu hạn, có thể xem X đơn giản là một hàm số trên các kết quả. Trong mô hình tổng quát, còn yêu cầu tính đo được để các điều kiện như \(X\le a\) tạo thành biến cố được phép gán xác suất.

Điểm cần phân biệt:

- \(\omega\) là kết quả sơ cấp của phép thử.
- X là quy tắc chuyển kết quả đó thành một đại lượng số.
- \(X(\omega)\) là giá trị cụ thể sau khi phép thử cho kết quả \(\omega\).

Từ “ngẫu nhiên” không có nghĩa quy tắc X thay đổi tùy ý. Quy tắc X được xác định; sự ngẫu nhiên đến từ kết quả đầu vào \(\omega\).

### 1.1. Ví dụ chi phí của hai tác vụ

Xét mô hình đơn giản gồm hai tác vụ. Mỗi tác vụ có thể chạy nhanh, ký hiệu F, với chi phí 1 đơn vị; hoặc chạy chậm, ký hiệu S, với chi phí 3 đơn vị. Giả sử hai trạng thái được chọn độc lập và mỗi trạng thái có xác suất \(1/2\).

Không gian mẫu có thứ tự là:

\[
\Omega=\{FF,FS,SF,SS\}.
\]

Mỗi kết quả có xác suất \(1/4\). Đặt X là tổng chi phí:

| Kết quả \(\omega\) | Chi phí tác vụ 1 | Chi phí tác vụ 2 | \(X(\omega)\) |
|---|---:|---:|---:|
| FF | 1 | 1 | 2 |
| FS | 1 | 3 | 4 |
| SF | 3 | 1 | 4 |
| SS | 3 | 3 | 6 |

Hai kết quả sơ cấp khác nhau, FS và SF, cùng được X gán giá trị 4. Vì vậy, phân bố của X phải gộp xác suất của cả hai kết quả này.

## 2. Khi nào một biến ngẫu nhiên là rời rạc?

Trong các mô hình của bài, X là **rời rạc** khi tập giá trị mà nó nhận là hữu hạn hoặc vô hạn đếm được. Tổng quát hơn, chỉ cần tồn tại một tập hữu hạn hoặc đếm được S sao cho:

\[
P(X\in S)=1.
\]

Các ví dụ thường gặp:

| Đại lượng | Tập giá trị trong mô hình |
|---|---|
| Số lỗi trong 10 phép kiểm tra | \(\{0,1,\ldots,10\}\) |
| Tổng chi phí hai tác vụ ở ví dụ trên | \(\{2,4,6\}\) |
| Số yêu cầu trong một khoảng theo dõi, theo mô hình đếm | \(\{0,1,2,\ldots\}\) |
| Một mức phí chọn từ bảng hữu hạn | Một tập hữu hạn các giá trị thực |

“Rời rạc” không đồng nghĩa với “chỉ nhận số nguyên”. Một biến nhận các giá trị 0.5, 1.25 và 3.75 vẫn rời rạc. Điều quan trọng là số lượng giá trị có thể liệt kê được, không phải chúng có phần thập phân hay không.

Tập giá trị cũng không cần cách đều. Một mô hình có thể gán xác suất cho các giá trị \(1,1/2,1/3,\ldots\), vẫn là một tập đếm được.

Một biến đo thời gian với mọi giá trị trong một khoảng liên tục, theo mô hình liên tục, không được mô tả bằng cách gán một khối xác suất dương cho từng thời điểm riêng lẻ. Cần phân biệt mô hình đó với thời gian đã được làm tròn thành một tập mức hữu hạn hoặc đếm được.

## 3. Định nghĩa hàm khối xác suất

**Hàm khối xác suất**, viết tắt PMF từ *probability mass function*, của X được định nghĩa:

\[
\boxed{p_X(x)=P(X=x).}
\]

Trong đó:

\[
\{X=x\}=\{\omega\in\Omega:X(\omega)=x\}
\]

là biến cố X nhận đúng giá trị x.

PMF được xác định cho mọi \(x\in\mathbb R\), nhưng với biến rời rạc, chỉ có hữu hạn hoặc đếm được giá trị có khối xác suất dương. Ngoài các giá trị đó, PMF bằng 0.

Trong mô hình hữu hạn với trọng số kết quả sơ cấp \(P(\{\omega\})\), ta có:

\[
\boxed{
p_X(x)=\sum_{\omega:X(\omega)=x}P(\{\omega\}).
}
\]

Đây là phép **gom nhóm theo giá trị X rồi cộng trọng số**. Không chọn ngẫu nhiên một kết quả đại diện trong nhóm, và cũng không lấy trung bình xác suất của các kết quả trong nhóm.

### 3.1. PMF của tổng chi phí

Từ bảng hai tác vụ:

\[
p_X(2)=P(\{FF\})=\frac14,
\]

\[
p_X(4)=P(\{FS,SF\})=\frac14+\frac14=\frac12,
\]

\[
p_X(6)=P(\{SS\})=\frac14.
\]

Vậy:

\[
p_X(x)=
\begin{cases}
\frac14,&x=2,\\
\frac12,&x=4,\\
\frac14,&x=6,\\
0,&\text{các giá trị khác}.
\end{cases}
\]

Bảng phân bố tương ứng:

| x | 2 | 4 | 6 |
|---|---:|---:|---:|
| \(p_X(x)\) | \(1/4\) | \(1/2\) | \(1/4\) |

Có ba giá trị khác nhau nhưng chúng không đồng khả năng. Giá trị 4 có khối xác suất lớn hơn vì nó được tạo ra bởi hai kết quả sơ cấp.

## 4. Hai điều kiện bắt buộc của một PMF

Một hàm p có thể làm PMF trên một tập hữu hạn hoặc đếm được S nếu:

\[
\boxed{p(x)\ge0\qquad\text{với mọi }x\in S,}
\]

và:

\[
\boxed{\sum_{x\in S}p(x)=1.}
\]

Đặt p bằng 0 ngoài S. Khi đó các khối xác suất không âm và tổng khối bằng 1.

Từ hai điều kiện cũng suy ra \(p(x)\le1\). Nếu một khối lớn hơn 1, tổng các khối không âm không thể bằng 1.

### 4.1. Vì sao tổng bằng 1?

Các biến cố \(\{X=x\}\) ứng với các giá trị x khác nhau đôi một rời nhau: X không thể đồng thời bằng hai số khác nhau trong cùng một lần thực hiện.

Nếu X nhận giá trị trong S với xác suất 1 thì:

\[
P(X\in S)=\sum_{x\in S}P(X=x)=1.
\]

Đây là hệ quả của tiên đề cộng đếm được. Việc cộng các khối không đòi hỏi những biến cố \(\{X=x\}\) độc lập; chúng được cộng vì chúng **rời nhau**.

### 4.2. Kiểm tra một bảng ứng viên

Giả sử một bảng ghi:

\[
p(0)=0.2,\qquad p(1)=0.5,\qquad p(2)=0.4.
\]

Mỗi ô đều nằm trong \([0,1]\), nhưng tổng bằng 1.1, nên bảng không phải PMF.

Một bảng khác có tổng bằng 1 nhưng chứa một giá trị âm cũng không hợp lệ. Phải kiểm tra đồng thời tính không âm và chuẩn hóa.

Nếu tổng nhỏ hơn 1, có thể còn thiếu trường hợp hoặc bảng chưa được chuẩn hóa. Không nên tự động thay các số để tổng thành 1 khi chưa biết chúng đang biểu diễn điều gì.

## 5. Chuẩn hóa các trọng số

Đôi khi đề bài không cho xác suất trực tiếp mà cho các trọng số tỉ lệ. Nếu \(w(x)\ge0\) và:

\[
0<Z=\sum_{x\in S}w(x)<\infty,
\]

thì:

\[
\boxed{p(x)=\frac{w(x)}{Z}}
\]

là một PMF.

Ví dụ, trên \(S=\{2,4,6\}\), các trọng số là 1, 2, 1. Khi đó \(Z=4\), nên xác suất là \(1/4,1/2,1/4\).

Nếu PMF được viết dưới dạng \(p(x)=c\,w(x)\), điều kiện tổng bằng 1 xác định:

\[
c=\frac1{\sum_{x\in S}w(x)}.
\]

Cách làm này chỉ đúng khi các giá trị ban đầu được hiểu là trọng số tỉ lệ và tổng của chúng hữu hạn, dương. Nếu đề bài nói chúng đã là xác suất nhưng tổng sai, cần xem lại mô hình hoặc dữ liệu, thay vì âm thầm đổi sang một phân bố khác.

### 5.1. Ví dụ trên một tập vô hạn

Cho:

\[
p_X(k)=c\,2^{-k},\qquad k=1,2,3,\ldots
\]

và bằng 0 ngoài các số nguyên dương. Vì:

\[
\sum_{k=1}^{\infty}2^{-k}=1,
\]

nên \(c=1\). Các khối đầu tiên là:

| k | 1 | 2 | 3 | 4 | ... |
|---|---:|---:|---:|---:|---|
| \(p_X(k)\) | \(1/2\) | \(1/4\) | \(1/8\) | \(1/16\) | ... |

Một PMF có thể có vô hạn giá trị mà tổng vẫn hữu hạn và bằng 1. Các giá trị không được gán cùng một khối dương cố định, vì như vậy tổng sẽ vượt mọi giới hạn.

## 6. Tính xác suất từ PMF

Với một tập giá trị B phù hợp:

\[
\boxed{P(X\in B)=\sum_{x\in S\cap B}p_X(x).}
\]

Ta giữ lại đúng những giá trị thỏa điều kiện rồi cộng các khối của chúng. Nếu S chỉ chứa X với xác suất 1, phần ngoài S có xác suất 0 và không làm thay đổi công thức.

Ví dụ với \(S=\{2,4,6\}\):

| Biến cố | Các giá trị được cộng | Xác suất |
|---|---|---:|
| \(X\le4\) | 2, 4 | \(3/4\) |
| \(X>4\) | 6 | \(1/4\) |
| \(2<X\le6\) | 4, 6 | \(3/4\) |
| \(X\in\{2,6\}\) | 2, 6 | \(1/2\) |
| \(X=3\) | Không có | 0 |
| \(4<X<6\) | Không có | 0 |

Khoảng \((4,6)\) có độ dài dương nhưng không chứa giá trị nào mang khối xác suất trong mô hình, nên xác suất vẫn bằng 0. Xác suất của một khoảng rời rạc được tính bằng tổng khối, không bằng độ dài khoảng.

### 6.1. Chú ý dấu bằng ở biên

\[
P(X\le4)=\frac34,
\qquad P(X<4)=\frac14.
\]

Hai giá trị khác nhau đúng bằng:

\[
P(X=4)=\frac12.
\]

Không được đổi tùy ý \(<\) thành \(\le\) trong bài toán rời rạc. Một điểm biên có thể chứa khối xác suất đáng kể.

### 6.2. Dùng phần bù và xác suất đuôi

\[
P(X>a)=1-P(X\le a).
\]

Với ví dụ vô hạn \(p_X(k)=2^{-k}\), cho số nguyên \(m\ge1\):

\[
\begin{aligned}
P(X>m)
&=\sum_{k=m+1}^{\infty}2^{-k}\\
&=2^{-m}.
\end{aligned}
\]

Do đó:

\[
P(X\le m)=1-2^{-m}.
\]

Công thức đuôi cho biết lượng xác suất còn lại sau khi cắt bảng ở một ngưỡng hữu hạn. Nếu chỉ lưu các khối từ 1 đến m trong chương trình, tổng các khối được lưu là \(1-2^{-m}\), không phải 1.

## 7. Liên hệ với hàm phân phối tích lũy

Hàm phân phối tích lũy, viết tắt CDF, là:

\[
F_X(t)=P(X\le t).
\]

Với X rời rạc:

\[
\boxed{F_X(t)=\sum_{x\le t}p_X(x),}
\]

trong đó chỉ cần cộng trên những giá trị mang khối xác suất.

Đối với tổng chi phí:

\[
F_X(t)=
\begin{cases}
0,&t<2,\\
\frac14,&2\le t<4,\\
\frac34,&4\le t<6,\\
1,&t\ge6.
\end{cases}
\]

CDF là hàm bậc thang trong ví dụ hữu hạn này. Độ lớn bước nhảy tại x bằng khối xác suất ở x:

\[
\boxed{p_X(x)=F_X(x)-F_X(x^-),}
\]

với \(F_X(x^-)=P(X<x)\) là giới hạn bên trái.

Nếu X chỉ nhận giá trị nguyên, công thức thuận tiện là:

\[
p_X(k)=F_X(k)-F_X(k-1).
\]

Không dùng nguyên công thức trừ \(F_X(x-1)\) cho một biến nhận các giá trị thực tùy ý, vì giữa \(x-1\) và x có thể còn nhiều khối khác.

Một công thức khoảng luôn hữu ích là:

\[
P(a<X\le b)=F_X(b)-F_X(a).
\]

Nếu muốn bao gồm cả điểm a:

\[
P(a\le X\le b)=F_X(b)-F_X(a^-).
\]

PMF cho khối tại từng giá trị; CDF cho tổng khối tích lũy tới một ngưỡng. Hai cách biểu diễn mô tả cùng phân bố rời rạc.

## 8. Phép biến đổi một biến ngẫu nhiên rời rạc

Nếu \(Y=g(X)\), nhiều giá trị của X có thể tạo ra cùng một giá trị y. PMF của Y được tính bằng cách gộp tất cả các khối tương ứng:

\[
\boxed{
p_Y(y)=\sum_{x:g(x)=y}p_X(x).
}
\]

Công thức đến từ việc:

\[
\{Y=y\}=\bigcup_{x:g(x)=y}\{X=x\},
\]

với các biến cố trong hợp đôi một rời nhau.

### 8.1. Biến chỉ báo vượt ngưỡng

Với tổng chi phí X, đặt:

\[
Y=
\begin{cases}
1,&X\ge4,\\
0,&X<4.
\end{cases}
\]

Khi đó:

\[
p_Y(1)=p_X(4)+p_X(6)=\frac34,
\]

\[
p_Y(0)=p_X(2)=\frac14.
\]

Y chỉ ghi thông tin “có đạt ngưỡng hay không”, nên gộp hai giá trị 4 và 6 của X thành một kết quả 1.

### 8.2. Biến đổi không một-một

Đặt:

\[
Z=(X-4)^2.
\]

Ta có:

| x | 2 | 4 | 6 |
|---|---:|---:|---:|
| \((x-4)^2\) | 4 | 0 | 4 |

Vì thế:

\[
p_Z(0)=\frac12,
\qquad p_Z(4)=\frac14+\frac14=\frac12.
\]

Không được chỉ chọn một nghiệm của \((x-4)^2=z\) rồi lấy khối của nghiệm đó; mọi giá trị x tạo ra z đều phải được cộng.

Nếu phép đổi chỉ là thay đơn vị, chẳng hạn \(W=X/2\), các vị trí khối chuyển từ \(2,4,6\) sang \(1,2,3\), còn xác suất tương ứng vẫn là \(1/4,1/2,1/4\). PMF gán xác suất cho giá trị, không phải một mật độ cần chia theo độ dài trên trục số.

## 9. PMF lý thuyết và phân bố thực nghiệm

Giả sử quan sát mười lần tổng chi phí:

```text
2, 4, 4, 6, 4, 2, 6, 4, 4, 6
```

Tần số và tần suất là:

| Giá trị | Số lần quan sát | Tần suất |
|---|---:|---:|
| 2 | 2 | 0.2 |
| 4 | 5 | 0.5 |
| 6 | 3 | 0.3 |

Nếu chọn đều một vị trí trong mười quan sát, bảng tần suất chính là PMF của giá trị tại vị trí được chọn. Đối với quá trình sinh dữ liệu ban đầu, đó là một phân bố thực nghiệm, ký hiệu thường dùng:

\[
\widehat p(x)=\frac{n_x}{n},
\]

với \(n_x\) là số lần quan sát x và n là tổng số quan sát.

Phân bố thực nghiệm khác PMF lý thuyết \((0.25,0.5,0.25)\) trong ví dụ. Một tập dữ liệu hữu hạn không bắt buộc khớp chính xác các xác suất của mô hình.

Nếu một giá trị chưa xuất hiện, tần suất quan sát của nó bằng 0. Điều đó chưa chứng minh xác suất thật của giá trị đó bằng 0, cũng chưa chứng minh nó không thể xảy ra.

## 10. Cùng PMF không có nghĩa là cùng biến ngẫu nhiên

Hai biến ngẫu nhiên có thể có cùng bảng phân bố nhưng gán giá trị khác nhau cho từng kết quả sơ cấp.

Ví dụ tung một đồng xu cân bằng. Đặt:

\[
X=
\begin{cases}
1,&\text{ngửa},\\
0,&\text{sấp},
\end{cases}
\qquad Y=1-X.
\]

Cả X và Y đều có PMF:

\[
p(0)=p(1)=\frac12.
\]

Nhưng chúng luôn nhận giá trị đối nhau trong mỗi lần tung. Chúng không phải cùng một hàm, và việc có cùng PMF không làm chúng độc lập.

PMF riêng của X mô tả phân bố một chiều của X. Muốn biết quan hệ giữa X và Y, cần thông tin về phân bố chung, không chỉ hai bảng PMF riêng.

## 11. Cách đọc và trình bày PMF trong bài toán máy tính

Khi xây dựng PMF cho một đại lượng như số bước thuật toán, số lỗi hoặc chi phí xử lý, có thể làm theo trình tự:

1. **Nêu phép thử và các giả định:** cơ chế chọn, trọng số kết quả, điều kiện độc lập nếu có.
2. **Định nghĩa X:** chỉ rõ mỗi kết quả được chuyển thành số nào, với đơn vị gì.
3. **Xác định tập giá trị:** hữu hạn, đếm được, có giới hạn trên hoặc dưới hay không.
4. **Gom các kết quả cùng giá trị:** tính \(P(X=x)\) bằng tổng xác suất của toàn bộ tiền ảnh.
5. **Kiểm tra PMF:** không âm và tổng bằng 1.
6. **Tính điều kiện cần hỏi:** chọn các giá trị thỏa điều kiện, chú ý dấu bằng ở biên rồi cộng khối.

Với bảng lớn, biểu diễn cột hoặc các điểm khối tại từng giá trị thường phù hợp. Nếu gom nhiều giá trị vào một khoảng để vẽ biểu đồ, cần ghi rõ độ cao là tổng khối trong khoảng hay một đại lượng đã chia theo độ rộng. Không nên đọc độ cao của một biểu đồ đã chuẩn hóa theo độ rộng như thể đó luôn là \(P(X=x)\).

PMF là đại lượng không có đơn vị: nó là xác suất. Giá trị x có thể đo bằng byte, số phép so sánh hoặc đơn vị thời gian đã rời rạc hóa; việc đổi đơn vị của x không tự thay đổi khối xác suất tương ứng.

## 12. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Coi mọi giá trị X đồng khả năng | Một giá trị có thể gộp nhiều kết quả sơ cấp | Tính toàn bộ \(P(X=x)\) |
| Chỉ kiểm tra từng ô nằm trong \([0,1]\) | Tổng các ô vẫn có thể khác 1 | Kiểm tra thêm chuẩn hóa |
| Cộng không đủ phần đuôi của một PMF vô hạn | Làm mất khối xác suất | Tính hoặc giới hạn tổng phần còn lại |
| Đổi \(<\) thành \(\le\) | Điểm biên có thể có khối dương | Xét riêng xác suất tại biên |
| Dùng độ dài khoảng làm xác suất | PMF phân bổ theo khối tại các giá trị | Cộng những khối nằm trong khoảng |
| Khi biến đổi chỉ lấy một tiền ảnh | Bỏ sót các giá trị cùng tạo một đầu ra | Cộng mọi x thỏa \(g(x)=y\) |
| Coi chưa quan sát thấy là không thể xảy ra | Tần suất 0 không xác định PMF thật | Phân biệt dữ liệu hữu hạn với mô hình |
| Coi cùng PMF là cùng biến hoặc độc lập | PMF riêng không mô tả cách hai biến liên hệ | Xét hàm và phân bố chung khi cần |

## 13. Bài tập tự kiểm tra

### Bài 1: Tìm hằng số chuẩn hóa

Cho \(p_X(0)=c\), \(p_X(1)=2c\), \(p_X(2)=3c\), bằng 0 ở nơi khác. Tìm c và \(P(X\ge1)\).

**Lời giải:**

\[
c+2c+3c=1\Longrightarrow c=\frac16.
\]

Do đó:

\[
P(X\ge1)=2c+3c=\frac56.
\]

### Bài 2: Chú ý biên

Với PMF tổng chi phí \(p_X(2)=1/4\), \(p_X(4)=1/2\), \(p_X(6)=1/4\), tính \(P(2<X\le4.5)\) và \(P(2\le X\le4.5)\).

**Lời giải:** Biến cố thứ nhất chỉ chứa giá trị 4, nên xác suất bằng \(1/2\). Biến cố thứ hai chứa 2 và 4, nên xác suất bằng \(3/4\). Chênh lệch là khối tại 2.

### Bài 3: Một PMF vô hạn

Cho:

\[
p_X(k)=c\,3^{-k},\qquad k=0,1,2,\ldots
\]

Tìm c và \(P(X\ge2)\).

**Lời giải:**

\[
\sum_{k=0}^{\infty}3^{-k}=\frac1{1-1/3}=\frac32,
\]

nên \(c=2/3\). Khi đó:

\[
P(X\ge2)=\frac23\sum_{k=2}^{\infty}3^{-k}
=\frac23\cdot\frac{1/9}{1-1/3}
=\frac19.
\]

### Bài 4: Gộp khối sau biến đổi

X nhận các giá trị \(-1,0,1\) với xác suất tương ứng \(0.2,0.3,0.5\). Tìm PMF của \(Y=X^2\).

**Lời giải:** Y nhận 0 khi X bằng 0 và nhận 1 khi X bằng \(-1\) hoặc 1:

\[
p_Y(0)=0.3,\qquad p_Y(1)=0.2+0.5=0.7.
\]

### Bài 5: Kiểm tra tính hợp lệ

Một bảng cho \(p(0)=0.4\), \(p(1)=0.4\), \(p(2)=0.4\). Có thể gọi đây là PMF không? Nếu các số được mô tả là trọng số tỉ lệ thì kết quả khác thế nào?

**Lời giải:** Không phải PMF vì tổng bằng 1.2. Nếu chúng là trọng số tỉ lệ, có thể chia mỗi số cho 1.2 để được PMF đều \(1/3,1/3,1/3\). Hai cách hiểu đầu vào khác nhau, nên cần nêu rõ trước khi chuẩn hóa.

### Bài 6: PMF và CDF

Với tổng chi phí ở trên, biết \(F_X(4)=3/4\) và \(F_X(4^-)=1/4\). Tìm \(P(X=4)\).

**Lời giải:**

\[
P(X=4)=F_X(4)-F_X(4^-)=\frac12.
\]

Đó là độ lớn bước nhảy của CDF tại 4.

## 14. Các điểm cần ghi nhớ

Biến ngẫu nhiên gán giá trị số cho kết quả của phép thử. Với biến rời rạc, xác suất tập trung trên hữu hạn hoặc đếm được giá trị, và PMF \(p_X(x)=P(X=x)\) mô tả khối tại từng giá trị đó.

Một PMF phải không âm và có tổng bằng 1. Xác suất của một điều kiện về X được tính bằng cách cộng đúng những khối thỏa điều kiện; dấu bằng ở biên có thể làm thay đổi kết quả.

Khi nhiều kết quả sơ cấp hoặc nhiều giá trị đầu vào được gộp thành cùng một giá trị mới, phải cộng xác suất của tất cả các trường hợp tương ứng. Cách nhìn này giúp xây dựng và sử dụng phân bố của số bước, chi phí và số sự kiện trong các mô hình máy tính một cách nhất quán.