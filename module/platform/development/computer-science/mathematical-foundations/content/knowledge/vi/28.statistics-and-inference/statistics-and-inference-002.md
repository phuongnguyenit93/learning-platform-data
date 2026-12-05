# Tham số, thống kê và phân phối lấy mẫu

Khi khảo sát toàn bộ một tổng thể là quá tốn kém hoặc không thể thực hiện, ta thường chọn một mẫu rồi dùng dữ liệu mẫu để tìm hiểu tổng thể. Chẳng hạn, thay vì kiểm tra mọi yêu cầu gửi đến một hệ thống, ta lấy một số khoảng thời gian để ước lượng thời gian phản hồi trung bình; thay vì kiểm tra mọi sản phẩm, ta lấy một số sản phẩm để ước lượng tỷ lệ lỗi.

Để suy luận từ mẫu, cần phân biệt ba khái niệm. **Tham số** mô tả đặc điểm của tổng thể. **Thống kê** là đại lượng được tính từ mẫu. **Phân phối lấy mẫu** mô tả cách một thống kê thay đổi qua mọi mẫu có thể lấy theo cùng một quy tắc. Phân phối lấy mẫu là nền tảng để định lượng độ không chắc chắn của các ước lượng.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, bài học kết nối biến ngẫu nhiên, kỳ vọng, phương sai và xác suất với cách thu thập dữ liệu và suy luận thống kê. Mục tiêu là hiểu vì sao hai mẫu khác nhau có thể cho kết quả khác nhau, và cách mô tả mức dao động đó bằng sai số chuẩn.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt tổng thể, mẫu, tham số và thống kê.
- Nhận diện tham số và thống kê trong các bài toán về trung bình, phương sai và tỷ lệ.
- Phân biệt thống kê, ước lượng và giá trị ước lượng quan sát được.
- Giải thích phân phối lấy mẫu và phân biệt nó với phân phối dữ liệu.
- Tính kỳ vọng, phương sai và sai số chuẩn của trung bình mẫu trong các điều kiện cơ bản.
- Mô tả phân phối lấy mẫu của tỷ lệ mẫu.
- Giải thích vai trò của định lý giới hạn trung tâm.
- Nhận biết khi nào dùng phân phối chuẩn, phân phối t hoặc phân phối chi-bình phương.
- Đánh giá ảnh hưởng của cách lấy mẫu, cỡ mẫu và hiệu chỉnh tổng thể hữu hạn.

## 1. Tổng thể và mẫu

**Tổng thể** (population) là toàn bộ đối tượng hoặc đơn vị mà ta muốn nghiên cứu. Tổng thể có thể là hữu hạn, chẳng hạn tất cả giao dịch trong một ngày, hoặc được mô hình hóa như một tập hợp rất lớn hay vô hạn, chẳng hạn mọi lần chạy có thể của một thuật toán trong điều kiện xác định.

**Mẫu** (sample) là tập con các quan sát được chọn từ tổng thể theo một quy tắc lấy mẫu.

Ký hiệu một mẫu gồm n quan sát:

\[
X_1,X_2,\ldots,X_n
\]

Trước khi thu thập dữ liệu, mỗi \(X_i\) được xem là một biến ngẫu nhiên. Sau khi quan sát, ta có các giá trị cụ thể:

\[
x_1,x_2,\ldots,x_n
\]

Phân biệt chữ hoa X và chữ thường x giúp tách mô hình ngẫu nhiên khỏi dữ liệu đã ghi nhận.

### 1.1. Ví dụ về tổng thể và mẫu

Một nhóm kỹ thuật muốn biết thời gian phản hồi trung bình của một API trong tháng:

- Tổng thể: thời gian phản hồi của tất cả yêu cầu trong tháng theo phạm vi đã xác định.
- Mẫu: thời gian phản hồi của 2.000 yêu cầu được chọn theo một kế hoạch lấy mẫu.
- Mục tiêu: dùng mẫu để ước lượng thời gian phản hồi trung bình của tổng thể.

Nếu chỉ lấy các yêu cầu vào giờ thấp điểm, mẫu có thể không đại diện cho toàn bộ tháng. Cỡ mẫu lớn không tự động khắc phục được cách chọn mẫu lệch.

### 1.2. Lấy mẫu ngẫu nhiên đơn

Trong **lấy mẫu ngẫu nhiên đơn** (simple random sampling), mọi mẫu có cùng kích thước n từ tổng thể hữu hạn đều có cơ hội được chọn như nhau. Một cách mô hình hóa thường gặp là chọn ngẫu nhiên không hoàn lại từ N đơn vị.

Trong mô hình tổng thể được xem như phân phối xác suất, ta thường giả sử \(X_1,\ldots,X_n\) độc lập và cùng phân phối (i.i.d.). Giả định này thuận tiện cho việc suy ra phân phối lấy mẫu; nó cần được xem xét theo cách dữ liệu thực sự được thu thập.

## 2. Tham số của tổng thể

**Tham số** (parameter) là một hằng số mô tả đặc điểm của tổng thể hoặc phân phối sinh dữ liệu. Tham số có thể chưa biết, nhưng trong mô hình nó được xem là cố định.

Một số tham số thường dùng:

| Đặc điểm tổng thể | Ký hiệu | Ý nghĩa |
|---|---|---|
| Trung bình | \(\mu\) | Giá trị trung bình của biến trong tổng thể |
| Phương sai | \(\sigma^2\) | Mức độ phân tán quanh trung bình |
| Độ lệch chuẩn | \(\sigma\) | Căn bậc hai của phương sai |
| Tỷ lệ | \(p\) | Tỷ lệ đơn vị có một thuộc tính |
| Cỡ tổng thể | \(N\) | Số đơn vị trong tổng thể hữu hạn |

### 2.1. Trung bình tổng thể

Với biến ngẫu nhiên X có kỳ vọng hữu hạn:

\[
\boxed{\mu=\mathbb E[X]}
\]

Nếu tổng thể hữu hạn gồm các giá trị \(x_1,\ldots,x_N\), trung bình tổng thể là:

\[
\mu=\frac{1}{N}\sum_{i=1}^{N}x_i
\]

### 2.2. Phương sai tổng thể

Phương sai đo mức phân tán của X quanh trung bình:

\[
\boxed{\sigma^2=\mathbb E[(X-\mu)^2]}
\]

Với tổng thể hữu hạn:

\[
\sigma^2=\frac{1}{N}\sum_{i=1}^{N}(x_i-\mu)^2
\]

Độ lệch chuẩn tổng thể là:

\[
\sigma=\sqrt{\sigma^2}
\]

### 2.3. Tỷ lệ tổng thể

Nếu mỗi đơn vị có hoặc không có một đặc tính, ta có thể mã hóa biến chỉ báo:

\[
Y_i=
\begin{cases}
1,&\text{nếu đơn vị i có đặc tính}\\
0,&\text{nếu đơn vị i không có đặc tính}
\end{cases}
\]

Khi đó tỷ lệ tổng thể là:

\[
p=\mathbb E[Y]
\]

Với tổng thể hữu hạn có M đơn vị mang đặc tính trong N đơn vị:

\[
p=\frac{M}{N}
\]

Ví dụ, nếu 3% yêu cầu trong tổng thể bị lỗi thì tham số tỷ lệ lỗi là \(p=0,03\). Ta có thể dùng một mẫu để ước lượng p.

## 3. Thống kê mẫu

**Thống kê** (statistic) là một đại lượng được tính chỉ từ dữ liệu mẫu và không phụ thuộc vào tham số chưa biết. Vì mẫu thay đổi ngẫu nhiên, thống kê trước khi quan sát cũng là một biến ngẫu nhiên.

### 3.1. Trung bình mẫu

Với mẫu \(X_1,\ldots,X_n\), trung bình mẫu là:

\[
\boxed{\bar X=\frac{1}{n}\sum_{i=1}^{n}X_i}
\]

Sau khi quan sát dữ liệu \(x_1,\ldots,x_n\), giá trị trung bình mẫu là:

\[
\bar x=\frac{1}{n}\sum_{i=1}^{n}x_i
\]

### 3.2. Phương sai mẫu

Phương sai mẫu hiệu chỉnh được định nghĩa:

\[
\boxed{
S^2=\frac{1}{n-1}\sum_{i=1}^{n}(X_i-\bar X)^2
}
\]

Độ lệch chuẩn mẫu là \(S=\sqrt{S^2}\).

Mẫu số n−1 được dùng để phương sai mẫu là ước lượng không chệch của phương sai tổng thể trong mô hình lấy mẫu i.i.d. có phương sai hữu hạn:

\[
\mathbb E[S^2]=\sigma^2
\]

Nếu chia cho n, ta nhận được phương sai thực nghiệm không hiệu chỉnh. Đại lượng này hữu ích trong một số mục đích mô tả dữ liệu, nhưng nói chung có kỳ vọng thấp hơn \(\sigma^2\) khi dùng để ước lượng phương sai tổng thể.

### 3.3. Tỷ lệ mẫu

Nếu \(X_i\) là biến chỉ báo 0/1, tỷ lệ mẫu là:

\[
\boxed{\hat p=\bar X=\frac{1}{n}\sum_{i=1}^{n}X_i}
\]

Nếu có x đơn vị trong mẫu mang đặc tính, ta cũng viết:

\[
\hat p=\frac{x}{n}
\]

### 3.4. Ví dụ tính thống kê

Thời gian xử lý của năm tác vụ được ghi nhận (đơn vị mili giây):

\[
12,\ 15,\ 10,\ 13,\ 20
\]

Trung bình mẫu:

\[
\bar x=\frac{12+15+10+13+20}{5}=14
\]

Tổng bình phương độ lệch:

\[
(12-14)^2+(15-14)^2+(10-14)^2
+(13-14)^2+(20-14)^2=58
\]

Phương sai mẫu hiệu chỉnh:

\[
s^2=\frac{58}{5-1}=14,5
\]

Độ lệch chuẩn mẫu:

\[
s=\sqrt{14,5}\approx3,808
\]

Các con số 14 và 14,5 là thống kê được tính từ năm quan sát này. Chúng không tự động bằng trung bình và phương sai của toàn bộ tổng thể.

## 4. Tham số, thống kê và ước lượng

Ba khái niệm có liên quan nhưng không đồng nhất:

- **Tham số:** đặc điểm cố định của tổng thể, ví dụ \(\mu\) hoặc p.
- **Thống kê:** quy tắc tính từ mẫu, ví dụ \(\bar X\) hoặc \(\hat p\).
- **Ước lượng:** dùng thống kê để suy ra giá trị của tham số.

Ta thường dùng:

\[
\bar X\ \text{để ước lượng}\ \mu
\]

và:

\[
\hat p\ \text{để ước lượng}\ p
\]

### 4.1. Ước lượng và giá trị ước lượng

Trước khi lấy mẫu, \(\bar X\) là biến ngẫu nhiên vì các quan sát có thể thay đổi. Sau khi lấy được một mẫu cụ thể, \(\bar x\) là một con số đã quan sát.

Ví dụ, \(\bar X\) là **ước lượng** trung bình tổng thể; nếu mẫu hiện tại có trung bình 14 ms thì 14 ms là **giá trị ước lượng** thu được từ mẫu đó.

### 4.2. Ước lượng điểm

Ước lượng điểm dùng một giá trị duy nhất để đại diện cho tham số:

| Tham số cần ước lượng | Ước lượng điểm phổ biến |
|---|---|
| \(\mu\) | \(\bar X\) |
| \(\sigma^2\) | \(S^2\) |
| p | \(\hat p\) |

Ước lượng điểm gọn và dễ diễn giải, nhưng không thể hiện đầy đủ độ không chắc chắn do chỉ quan sát một mẫu.

### 4.3. Khoảng ước lượng

Một khoảng ước lượng đi kèm mức độ tin cậy hoặc một quy tắc xác suất, giúp biểu diễn độ không chắc chắn. Ví dụ, khoảng tin cậy 95% cho \(\mu\) được xây dựng sao cho trong các lần lặp lấy mẫu theo cùng quy trình, khoảng được tạo ra chứa \(\mu\) trong khoảng 95% lần.

Diễn giải này nói về độ bao phủ của quy trình lặp lại. Sau khi đã có một khoảng cụ thể, trong cách diễn giải tần suất cổ điển, tham số \(\mu\) được xem là cố định; khoảng cụ thể hoặc chứa \(\mu\), hoặc không.

## 5. Phân phối lấy mẫu

**Phân phối lấy mẫu** (sampling distribution) của một thống kê là phân phối xác suất của thống kê đó qua tất cả các mẫu có thể lấy theo cùng một kế hoạch, với cùng cỡ mẫu.

Ví dụ, nếu ta lấy nhiều mẫu khác nhau, mỗi mẫu gồm 100 yêu cầu, rồi tính trung bình thời gian phản hồi của từng mẫu, ta thu được nhiều giá trị trung bình mẫu. Phân phối của những giá trị đó chính là phân phối lấy mẫu của \(\bar X\).

### 5.1. Cách hình dung bằng lặp lại lấy mẫu

Quy trình tư duy:

1. Xác định tổng thể và kế hoạch lấy mẫu.
2. Lấy một mẫu có n quan sát.
3. Tính thống kê cần quan tâm, chẳng hạn \(\bar X\).
4. Lặp lại quy trình nhiều lần trong điều kiện như nhau.
5. Xem phân phối của các giá trị thống kê thu được.

~~~text
Tổng thể với tham số μ, σ²
          |
          v
  Lấy mẫu kích thước n
          |
          v
    Tính thống kê X̄
          |
          v
  Lặp lại với các mẫu khác
          |
          v
Phân phối lấy mẫu của X̄
~~~

Ta thường không thực sự cần liệt kê mọi mẫu có thể. Các định lý xác suất cho phép suy ra hoặc xấp xỉ phân phối lấy mẫu bằng công thức.

### 5.2. Phân biệt ba loại phân phối

| Loại phân phối | Đối tượng được mô tả | Câu hỏi điển hình |
|---|---|---|
| Phân phối tổng thể | Giá trị của một quan sát X | Một yêu cầu có thời gian phản hồi phân bố thế nào? |
| Phân phối dữ liệu mẫu | Các giá trị đã quan sát trong mẫu | 100 yêu cầu đã đo có hình dạng phân bố ra sao? |
| Phân phối lấy mẫu | Giá trị của một thống kê qua nhiều mẫu | Trung bình của các mẫu 100 yêu cầu dao động thế nào? |

Phân phối dữ liệu mẫu không phải phân phối lấy mẫu. Một mẫu có thể có histogram lệch, trong khi phân phối lấy mẫu của trung bình mẫu lại gần chuẩn khi cỡ mẫu đủ lớn.

## 6. Ví dụ liệt kê phân phối lấy mẫu

Xét tổng thể hữu hạn gồm bốn giá trị:

\[
\{2,4,6,8\}
\]

Trung bình tổng thể:

\[
\mu=\frac{2+4+6+8}{4}=5
\]

Chọn ngẫu nhiên đơn hai đơn vị không hoàn lại. Có sáu mẫu không phân biệt thứ tự:

| Mẫu | Trung bình mẫu |
|---|---:|
| (2, 4) | 3 |
| (2, 6) | 4 |
| (2, 8) | 5 |
| (4, 6) | 5 |
| (4, 8) | 6 |
| (6, 8) | 7 |

Vì sáu mẫu có cơ hội như nhau, phân phối lấy mẫu của \(\bar X\) là:

| Giá trị \(\bar X\) | Xác suất |
|---:|---:|
| 3 | \(1/6\) |
| 4 | \(1/6\) |
| 5 | \(2/6\) |
| 6 | \(1/6\) |
| 7 | \(1/6\) |

Kỳ vọng của trung bình mẫu:

\[
\begin{aligned}
\mathbb E[\bar X]
&=3\cdot\frac16+4\cdot\frac16
+5\cdot\frac26+6\cdot\frac16+7\cdot\frac16\\
&=5
\end{aligned}
\]

Vậy trung bình của phân phối lấy mẫu bằng trung bình tổng thể:

\[
\boxed{\mathbb E[\bar X]=\mu}
\]

Đây là một ví dụ cụ thể cho tính không chệch của trung bình mẫu trong lấy mẫu ngẫu nhiên đơn.

Phương sai của phân phối lấy mẫu trong ví dụ:

\[
\begin{aligned}
\operatorname{Var}(\bar X)
&=(3-5)^2\frac16+(4-5)^2\frac16\\
&\quad +(5-5)^2\frac26+(6-5)^2\frac16\\
&\quad +(7-5)^2\frac16\\
&=\frac{10}{6}=\frac53
\end{aligned}
\]

Kết quả này cho biết các trung bình mẫu dao động quanh 5, dù từng mẫu không nhất thiết có trung bình bằng 5.

## 7. Kỳ vọng và phương sai của trung bình mẫu

Giả sử \(X_1,\ldots,X_n\) độc lập và cùng phân phối, với:

\[
\mathbb E[X_i]=\mu,\qquad
\operatorname{Var}(X_i)=\sigma^2
\]

Trung bình mẫu là:

\[
\bar X=\frac{1}{n}\sum_{i=1}^{n}X_i
\]

### 7.1. Kỳ vọng của trung bình mẫu

Dùng tính tuyến tính của kỳ vọng:

\[
\begin{aligned}
\mathbb E[\bar X]
&=\mathbb E\left[\frac1n\sum_{i=1}^{n}X_i\right]\\
&=\frac1n\sum_{i=1}^{n}\mathbb E[X_i]\\
&=\frac1n(n\mu)\\
&=\mu
\end{aligned}
\]

Do đó:

\[
\boxed{\mathbb E[\bar X]=\mu}
\]

Trung bình mẫu là ước lượng không chệch của trung bình tổng thể dưới các giả định trên.

### 7.2. Phương sai của trung bình mẫu

Do các quan sát độc lập:

\[
\begin{aligned}
\operatorname{Var}(\bar X)
&=\operatorname{Var}\left(\frac1n\sum_{i=1}^{n}X_i\right)\\
&=\frac{1}{n^2}\sum_{i=1}^{n}\operatorname{Var}(X_i)\\
&=\frac{1}{n^2}(n\sigma^2)\\
&=\frac{\sigma^2}{n}
\end{aligned}
\]

Vậy:

\[
\boxed{\operatorname{Var}(\bar X)=\frac{\sigma^2}{n}}
\]

Độ lệch chuẩn của phân phối lấy mẫu của \(\bar X\) là:

\[
\boxed{\sigma_{\bar X}=\frac{\sigma}{\sqrt n}}
\]

Đại lượng này được gọi là **sai số chuẩn** (standard error, SE) của trung bình mẫu khi biết \(\sigma\).

### 7.3. Sai số chuẩn và độ lệch chuẩn dữ liệu

- Độ lệch chuẩn \(\sigma\) mô tả mức phân tán của các quan sát riêng lẻ trong tổng thể.
- Sai số chuẩn \(\sigma/\sqrt n\) mô tả mức phân tán của trung bình mẫu qua các lần lấy mẫu.

Khi cỡ mẫu tăng, độ lệch chuẩn của dữ liệu tổng thể không tự giảm. Sai số chuẩn của trung bình mẫu giảm vì trung bình của nhiều quan sát độc lập ổn định hơn một quan sát riêng lẻ.

Nếu \(\sigma\) chưa biết, ta thường ước lượng sai số chuẩn bằng:

\[
\boxed{SE(\bar X)\approx\frac{S}{\sqrt n}}
\]

Trong đó S là độ lệch chuẩn mẫu hiệu chỉnh.

### 7.4. Ảnh hưởng của cỡ mẫu

Nếu tăng cỡ mẫu từ n lên 4n, sai số chuẩn của trung bình mẫu giảm còn một nửa:

\[
\frac{\sigma}{\sqrt{4n}}
=\frac12\frac{\sigma}{\sqrt n}
\]

Muốn giảm sai số chuẩn một nửa, thường phải tăng cỡ mẫu lên bốn lần, nếu các điều kiện lấy mẫu giữ nguyên.

## 8. Hiệu chỉnh tổng thể hữu hạn

Khi lấy mẫu không hoàn lại từ tổng thể hữu hạn gồm N đơn vị, các quan sát trong mẫu không độc lập hoàn toàn. Nếu cỡ mẫu không nhỏ so với N, phương sai của trung bình mẫu nhỏ hơn công thức lấy mẫu độc lập.

Với lấy mẫu ngẫu nhiên đơn không hoàn lại và định nghĩa phương sai tổng thể:

\[
\sigma^2=\frac1N\sum_{i=1}^{N}(x_i-\mu)^2
\]

ta có:

\[
\boxed{
\operatorname{Var}(\bar X)
=\frac{\sigma^2}{n}\frac{N-n}{N-1}
}
\]

Do đó sai số chuẩn là:

\[
\boxed{
SE(\bar X)=
\frac{\sigma}{\sqrt n}
\sqrt{\frac{N-n}{N-1}}
}
\]

Thừa số:

\[
\sqrt{\frac{N-n}{N-1}}
\]

được gọi là **hệ số hiệu chỉnh tổng thể hữu hạn** (finite population correction, FPC).

### 8.1. Ý nghĩa của FPC

- Nếu n rất nhỏ so với N, hệ số gần 1; có thể dùng xấp xỉ lấy mẫu độc lập.
- Nếu n = N, hệ số bằng 0; ta đã khảo sát toàn bộ tổng thể nên không còn sai số lấy mẫu.
- Nếu n/N tăng, hệ số giảm; lấy một phần lớn tổng thể không hoàn lại làm giảm độ không chắc chắn.

Trong ví dụ ở phần 6, N = 4, n = 2 và \(\sigma^2=5\):

\[
\operatorname{Var}(\bar X)
=\frac52\cdot\frac{4-2}{4-1}
=\frac53
\]

đúng với phương sai tính trực tiếp từ sáu mẫu.

## 9. Phân phối lấy mẫu của tỷ lệ mẫu

Giả sử mỗi quan sát là biến Bernoulli độc lập với xác suất thành công p:

\[
X_i\sim\operatorname{Bernoulli}(p)
\]

Tổng số thành công trong mẫu:

\[
K=\sum_{i=1}^{n}X_i
\]

có phân phối nhị thức:

\[
K\sim\operatorname{Binomial}(n,p)
\]

Tỷ lệ mẫu là:

\[
\hat p=\frac{K}{n}
\]

### 9.1. Kỳ vọng và phương sai

Vì \(\mathbb E[X_i]=p\) và \(\operatorname{Var}(X_i)=p(1-p)\):

\[
\boxed{\mathbb E[\hat p]=p}
\]

và:

\[
\boxed{\operatorname{Var}(\hat p)=\frac{p(1-p)}{n}}
\]

Sai số chuẩn của tỷ lệ mẫu là:

\[
\boxed{SE(\hat p)=\sqrt{\frac{p(1-p)}{n}}}
\]

Khi p chưa biết, có thể thay p bằng \(\hat p\) để ước lượng sai số chuẩn:

\[
\widehat{SE}(\hat p)=
\sqrt{\frac{\hat p(1-\hat p)}{n}}
\]

### 9.2. Ví dụ tỷ lệ lỗi

Một mẫu gồm 400 yêu cầu, trong đó có 20 yêu cầu lỗi. Tỷ lệ mẫu:

\[
\hat p=\frac{20}{400}=0,05
\]

Ước lượng tỷ lệ lỗi là 5%.

Sai số chuẩn ước lượng:

\[
\begin{aligned}
\widehat{SE}(\hat p)
&=\sqrt{\frac{0,05(1-0,05)}{400}}\\
&\approx0,0109
\end{aligned}
\]

Tức sai số chuẩn khoảng 1,09 điểm phần trăm. Đây là độ dao động điển hình của tỷ lệ mẫu qua các mẫu cùng kích thước theo mô hình; nó không phải giới hạn chắc chắn cho sai số của mẫu hiện tại.

### 9.3. Xấp xỉ chuẩn cho tỷ lệ mẫu

Khi n đủ lớn và cả số thành công kỳ vọng lẫn số thất bại kỳ vọng đủ lớn, phân phối của \(\hat p\) có thể được xấp xỉ bằng phân phối chuẩn:

\[
\hat p\ \dot\sim\
N\left(p,\frac{p(1-p)}{n}\right)
\]

Một quy tắc kinh nghiệm thường dùng là \(np\) và \(n(1-p)\) đều ít nhất khoảng 10. Đây là hướng dẫn gần đúng, không phải định lý bảo đảm sai số nhỏ trong mọi trường hợp.

Nếu p rất gần 0 hoặc 1, xấp xỉ chuẩn có thể kém; khi đó nên dùng phương pháp khoảng tin cậy hoặc tính xác suất phù hợp với phân phối nhị thức.

## 10. Định lý giới hạn trung tâm

Định lý giới hạn trung tâm (Central Limit Theorem, CLT) giải thích vì sao phân phối lấy mẫu của trung bình thường gần phân phối chuẩn, ngay cả khi phân phối của từng quan sát không chuẩn.

Giả sử \(X_1,\ldots,X_n\) độc lập và cùng phân phối, có kỳ vọng \(\mu\) và phương sai hữu hạn \(\sigma^2>0\). Khi n đủ lớn:

\[
\boxed{
\frac{\bar X-\mu}{\sigma/\sqrt n}
\ \xrightarrow{d}\ N(0,1)
}
\]

Ký hiệu \(\xrightarrow{d}\) biểu thị hội tụ về phân phối. Nói cách khác, phân phối lấy mẫu của \(\bar X\) được xấp xỉ bởi:

\[
\bar X\ \dot\sim\
N\left(\mu,\frac{\sigma^2}{n}\right)
\]

### 10.1. Điều kiện và ý nghĩa

- Các quan sát phải độc lập hoặc thỏa điều kiện phụ thuộc đủ yếu theo phiên bản định lý được dùng.
- Các quan sát cùng phân phối trong phiên bản cơ bản.
- Phương sai tổng thể phải hữu hạn.
- Cỡ mẫu cần đủ lớn để xấp xỉ có chất lượng; mức đủ lớn phụ thuộc độ lệch và đuôi của phân phối tổng thể.

CLT không nói dữ liệu gốc trở thành phân phối chuẩn khi n tăng. Nó nói phân phối của trung bình mẫu đã chuẩn hóa tiến gần phân phối chuẩn.

### 10.2. Nếu tổng thể vốn có phân phối chuẩn

Nếu:

\[
X_i\sim N(\mu,\sigma^2)
\]

độc lập, thì với mọi n:

\[
\boxed{
\bar X\sim N\left(\mu,\frac{\sigma^2}{n}\right)
}
\]

Trong trường hợp này, phân phối lấy mẫu của trung bình là chuẩn chính xác, không cần xấp xỉ CLT.

### 10.3. Ví dụ dùng CLT

Giả sử thời gian xử lý của mỗi yêu cầu có trung bình \(\mu=200\) ms và độ lệch chuẩn \(\sigma=40\) ms. Lấy ngẫu nhiên 64 yêu cầu độc lập.

Trung bình mẫu có kỳ vọng:

\[
\mathbb E[\bar X]=200
\]

Sai số chuẩn:

\[
SE(\bar X)=\frac{40}{\sqrt{64}}=5\text{ ms}
\]

Nếu điều kiện CLT phù hợp, phân phối lấy mẫu của \(\bar X\) được xấp xỉ:

\[
\bar X\ \dot\sim N(200,5^2)
\]

Xác suất trung bình mẫu nằm trong khoảng 190 đến 210 ms được xấp xỉ bởi:

\[
\begin{aligned}
P(190\leq\bar X\leq210)
&\approx P\left(
\frac{190-200}{5}\leq Z\leq
\frac{210-200}{5}\right)\\
&=P(-2\leq Z\leq2)\\
&\approx0,9545
\end{aligned}
\]

Kết quả khoảng 95,45% là xác suất của trung bình mẫu qua các lần lấy mẫu theo mô hình, không phải tỷ lệ quan sát riêng lẻ nằm trong khoảng 190–210 ms.

### 10.4. Cỡ mẫu và tốc độ hội tụ

CLT không đưa ra một cỡ mẫu duy nhất dùng được cho mọi tổng thể. Nếu phân phối gốc gần đối xứng và ít đuôi nặng, xấp xỉ chuẩn có thể tốt ở cỡ mẫu vừa. Nếu dữ liệu lệch mạnh hoặc có đuôi rất dài, cần mẫu lớn hơn hoặc phương pháp khác.

Nếu tổng thể có phương sai vô hạn, dạng CLT chuẩn cơ bản ở trên không áp dụng trực tiếp.

## 11. Phân phối t của thống kê trung bình

Trong thực tế, độ lệch chuẩn tổng thể \(\sigma\) thường chưa biết. Ta thay \(\sigma\) bằng độ lệch chuẩn mẫu S. Khi tổng thể chuẩn và các quan sát độc lập:

\[
\boxed{
T=\frac{\bar X-\mu}{S/\sqrt n}
\sim t_{n-1}
}
\]

Phân phối Student t có \(n-1\) bậc tự do. Nó đối xứng quanh 0 và có đuôi dày hơn phân phối chuẩn chuẩn hóa. Khi bậc tự do tăng, phân phối t tiến gần \(N(0,1)\).

### 11.1. Vì sao xuất hiện phân phối t?

Nếu biết \(\sigma\), ta chuẩn hóa trung bình bằng \(\sigma/\sqrt n\) và nhận được biến chuẩn Z khi tổng thể chuẩn. Khi \(\sigma\) chưa biết, ta dùng S được tính từ chính mẫu. S cũng dao động ngẫu nhiên; việc ước lượng mẫu số tạo thêm độ không chắc chắn, được phản ánh bởi phân phối t.

### 11.2. Khoảng tin cậy cho trung bình khi \(\sigma\) chưa biết

Với mẫu từ tổng thể chuẩn, khoảng tin cậy hai phía mức \(1-\alpha\) cho \(\mu\) là:

\[
\boxed{
\bar x\pm t_{1-\alpha/2,n-1}
\frac{s}{\sqrt n}
}
\]

Trong đó \(t_{1-\alpha/2,n-1}\) là phân vị của phân phối t với n−1 bậc tự do.

Nếu tổng thể không chuẩn, khoảng t có thể dùng xấp xỉ khi cỡ mẫu đủ lớn và các điều kiện cần thiết được đáp ứng. Với mẫu nhỏ từ tổng thể lệch mạnh hoặc có ngoại lệ lớn, cần thận trọng.

### 11.3. Ví dụ minh họa

Một mẫu gồm 16 phép đo có \(\bar x=50\) và \(s=8\). Sai số chuẩn ước lượng:

\[
SE=\frac{8}{\sqrt{16}}=2
\]

Với khoảng tin cậy 95%, bậc tự do là 15 và phân vị t xấp xỉ 2,131. Khoảng:

\[
50\pm2,131\cdot2
=50\pm4,262
\]

hay xấp xỉ:

\[
[45,738;\ 54,262]
\]

Khoảng này dựa trên giả định lấy mẫu độc lập từ tổng thể chuẩn hoặc điều kiện xấp xỉ phù hợp.

## 12. Phân phối lấy mẫu của phương sai

Khi dữ liệu lấy từ tổng thể chuẩn \(N(\mu,\sigma^2)\), thống kê phương sai mẫu hiệu chỉnh có quan hệ với phân phối chi-bình phương:

\[
\boxed{
\frac{(n-1)S^2}{\sigma^2}
\sim\chi^2_{n-1}
}
\]

Phân phối chi-bình phương có giá trị không âm và thường lệch phải, đặc biệt khi bậc tự do nhỏ.

### 12.1. Ý nghĩa

Phương sai mẫu S² thay đổi giữa các mẫu. Công thức trên cho biết khi chia \((n-1)S^2\) cho phương sai tổng thể, ta nhận được một biến có phân phối chi-bình phương với n−1 bậc tự do, nếu tổng thể chuẩn và mẫu độc lập.

Phân phối này được dùng để suy luận về phương sai tổng thể và xây dựng khoảng tin cậy cho \(\sigma^2\). Nếu tổng thể không chuẩn, kết quả chi-bình phương này nói chung không còn chính xác.

## 13. Chất lượng của một ước lượng

Một thống kê có thể được dùng để ước lượng cùng một tham số theo nhiều cách. Ta cần tiêu chí để đánh giá chất lượng của các ước lượng.

### 13.1. Không chệch

Ước lượng \(\hat\theta\) của tham số \(\theta\) là **không chệch** nếu:

\[
\boxed{\mathbb E[\hat\theta]=\theta}
\]

Trung bình mẫu là ước lượng không chệch của \(\mu\) dưới mô hình lấy mẫu i.i.d. có kỳ vọng hữu hạn. Phương sai mẫu hiệu chỉnh là ước lượng không chệch của \(\sigma^2\) trong điều kiện phương sai hữu hạn.

### 13.2. Độ chệch

Độ chệch (bias) của ước lượng là:

\[
\operatorname{Bias}(\hat\theta)
=\mathbb E[\hat\theta]-\theta
\]

Nếu kỳ vọng của ước lượng lớn hơn tham số, độ chệch dương; nếu nhỏ hơn, độ chệch âm.

Một ước lượng có thể chệch nhưng vẫn hữu ích nếu phương sai của nó nhỏ và sai số tổng thể thấp. Không chệch là một tính chất quan trọng, nhưng không phải tiêu chí duy nhất.

### 13.3. Tính nhất quán

Ước lượng \(\hat\theta_n\) là **nhất quán** nếu khi cỡ mẫu tăng, xác suất ước lượng nằm gần tham số thật tiến về 1:

\[
\hat\theta_n\xrightarrow{P}\theta
\]

Ký hiệu \(\xrightarrow{P}\) biểu thị hội tụ theo xác suất. Trực giác là có ngày càng nhiều dữ liệu thì ước lượng ngày càng tập trung quanh tham số, nếu các giả định của mô hình được thỏa mãn.

### 13.4. Phương sai và hiệu quả

Trong các ước lượng không chệch cho cùng một tham số, ước lượng có phương sai nhỏ hơn thường được xem là hiệu quả hơn vì kết quả ít dao động hơn qua các mẫu.

Khi so sánh tổng quát cả ước lượng chệch và không chệch, có thể dùng sai số bình phương trung bình:

\[
\boxed{
MSE(\hat\theta)
=\mathbb E[(\hat\theta-\theta)^2]
=\operatorname{Var}(\hat\theta)
+\operatorname{Bias}(\hat\theta)^2
}
\]

MSE cân bằng giữa độ chệch và độ biến động.

## 14. Cách lấy mẫu và ảnh hưởng đến suy luận

Phân phối lấy mẫu phụ thuộc vào thống kê, cỡ mẫu và **kế hoạch lấy mẫu**. Nếu kế hoạch chọn mẫu không phù hợp, công thức sai số chuẩn dựa trên mẫu ngẫu nhiên đơn có thể không còn đúng.

### 14.1. Lấy mẫu ngẫu nhiên đơn

Mỗi đơn vị hoặc mỗi mẫu kích thước n có cơ hội được chọn theo quy tắc ngẫu nhiên đã xác định. Phương pháp này là cơ sở cho nhiều công thức cơ bản trong bài học.

### 14.2. Lấy mẫu phân tầng

Chia tổng thể thành các tầng không giao nhau theo đặc điểm quan trọng, sau đó lấy mẫu trong từng tầng. Ví dụ, có thể chia yêu cầu API theo khu vực máy chủ hoặc khung giờ rồi lấy mẫu trong từng nhóm.

Lấy mẫu phân tầng giúp bảo đảm các nhóm quan trọng đều có đại diện. Khi tính trung bình tổng thể, cần dùng trọng số phù hợp với tỷ trọng của từng tầng nếu tỷ lệ lấy mẫu giữa các tầng khác nhau.

### 14.3. Lấy mẫu cụm

Chia tổng thể thành các cụm tự nhiên, chọn một số cụm rồi khảo sát đơn vị trong các cụm được chọn. Ví dụ, chọn một số ngày vận hành và đo mọi yêu cầu trong các ngày đó.

Các quan sát trong cùng cụm thường có thể giống nhau hơn các quan sát ở cụm khác. Vì vậy chúng có thể tương quan, làm sai số chuẩn lớn hơn so với giả định mọi quan sát độc lập. Phân tích cần tính đến thiết kế cụm.

### 14.4. Lấy mẫu hệ thống

Chọn một điểm bắt đầu ngẫu nhiên rồi lấy mỗi đơn vị thứ k trong danh sách. Phương pháp này dễ triển khai, nhưng có thể gây lệch nếu thứ tự danh sách chứa chu kỳ trùng với bước chọn.

### 14.5. Mẫu thuận tiện và mẫu tự chọn

Mẫu thuận tiện lấy các đơn vị dễ tiếp cận; mẫu tự chọn gồm những người hoặc đơn vị tự nguyện tham gia. Hai cách này có nguy cơ lệch chọn mẫu cao.

Ví dụ, khảo sát chỉ những người chủ động gửi báo cáo lỗi có thể bỏ sót người dùng gặp lỗi nhưng không gửi báo cáo. Tăng số phản hồi không tự động loại bỏ độ chệch này.

## 15. Sai số lấy mẫu và sai số không do lấy mẫu

**Sai số lấy mẫu** (sampling error) xuất hiện vì chỉ quan sát một mẫu thay vì toàn bộ tổng thể. Nó tạo ra sự dao động giữa các mẫu và được mô tả bằng phân phối lấy mẫu, sai số chuẩn hoặc khoảng ước lượng.

**Sai số không do lấy mẫu** (non-sampling error) có thể xuất hiện ngay cả khi mẫu lớn:

- Bao phủ tổng thể không đầy đủ.
- Một số đơn vị không phản hồi.
- Công cụ đo sai hoặc thay đổi cách đo.
- Dữ liệu nhập sai, trùng lặp hoặc thiếu.
- Câu hỏi khảo sát gây hiểu nhầm.
- Quy trình chọn mẫu không thực hiện đúng thiết kế.

Sai số chuẩn nhỏ chỉ phản ánh độ dao động do lấy mẫu theo mô hình. Nó không bảo đảm dữ liệu không có sai lệch đo lường hoặc sai lệch chọn mẫu.

## 16. Bootstrap và phân phối lấy mẫu thực nghiệm

Khi không có công thức đơn giản cho phân phối lấy mẫu của một thống kê, có thể dùng **bootstrap** để xấp xỉ phân phối đó từ dữ liệu hiện có.

Với mẫu quan sát gồm n giá trị:

\[
x_1,x_2,\ldots,x_n
\]

quy trình bootstrap cơ bản là:

1. Xem mẫu quan sát như một phân phối thực nghiệm.
2. Lấy ngẫu nhiên n quan sát có hoàn lại từ mẫu ban đầu để tạo một mẫu bootstrap.
3. Tính thống kê quan tâm trên mẫu bootstrap.
4. Lặp lại B lần để thu được \(T_1^*,\ldots,T_B^*\).
5. Dùng phân phối các thống kê bootstrap để đánh giá độ biến động hoặc xây dựng khoảng ước lượng phù hợp.

~~~text
Mẫu ban đầu (n quan sát)
          |
          v
Lấy n quan sát có hoàn lại
          |
          v
Tính thống kê bootstrap
          |
          v
Lặp lại B lần
          |
          v
Phân phối bootstrap của thống kê
~~~

### 16.1. Ví dụ trực giác

Ta có một mẫu thời gian phản hồi và muốn đánh giá độ dao động của trung vị mẫu. Thay vì suy ra công thức lý thuyết cho trung vị trong phân phối gốc phức tạp, ta có thể lấy nhiều mẫu bootstrap có hoàn lại, tính trung vị mỗi lần rồi xem histogram của các trung vị đó.

### 16.2. Giới hạn của bootstrap

Bootstrap không tạo ra thông tin về những nhóm hoàn toàn vắng mặt trong mẫu ban đầu. Nếu mẫu ban đầu bị lệch hoặc quá nhỏ để đại diện tổng thể, lấy mẫu lại từ chính nó không khắc phục được vấn đề. Với dữ liệu có cấu trúc thời gian hoặc cụm, cần bootstrap theo khối hoặc theo cụm thay vì lấy từng quan sát độc lập.

## 17. Những lỗi thường gặp

**Nhầm tham số với thống kê.** \(\mu\) là trung bình tổng thể; \(\bar X\) là trung bình mẫu. Một tham số được xem là cố định trong mô hình, còn thống kê thay đổi theo mẫu.

**Nhầm thống kê với giá trị thống kê.** \(\bar X\) là biến ngẫu nhiên trước khi quan sát; \(\bar x\) là giá trị tính được từ mẫu cụ thể.

**Nhầm phân phối dữ liệu với phân phối lấy mẫu.** Histogram của các quan sát trong một mẫu mô tả dữ liệu mẫu; phân phối lấy mẫu mô tả thống kê qua nhiều mẫu có thể.

**Nhầm độ lệch chuẩn với sai số chuẩn.** Độ lệch chuẩn mô tả phân tán của quan sát; sai số chuẩn mô tả phân tán của thống kê qua các mẫu.

**Cho rằng cỡ mẫu lớn loại bỏ mọi sai lệch.** Mẫu lớn giảm sai số chuẩn trong điều kiện phù hợp, nhưng không tự loại bỏ mẫu lệch, dữ liệu thiếu hoặc sai số đo.

**Dùng công thức i.i.d. cho mẫu có cụm.** Các quan sát trong cùng cụm có thể tương quan; cần công thức sai số chuẩn phù hợp với thiết kế.

**Dùng mẫu số n khi muốn ước lượng không chệch phương sai.** Với phương sai mẫu hiệu chỉnh, mẫu số là n−1.

**Dùng CLT mà không xét điều kiện.** Phân phối có đuôi rất nặng, phương sai vô hạn hoặc quan sát phụ thuộc mạnh có thể làm xấp xỉ chuẩn không phù hợp.

**Dùng phân phối t mà quên giả định.** Phân phối t chính xác cho thống kê trung bình khi tổng thể chuẩn và quan sát độc lập; với tổng thể không chuẩn, cần dựa vào xấp xỉ và đánh giá cỡ mẫu.

**Coi một khoảng tin cậy cụ thể có xác suất 95% chứa tham số trong cách diễn giải tần suất cổ điển.** Mức 95% mô tả tỷ lệ bao phủ của quy trình qua các lần lặp, khi tham số được xem là cố định.

**Bỏ qua hiệu chỉnh tổng thể hữu hạn.** Nếu lấy mẫu không hoàn lại chiếm tỷ lệ lớn trong tổng thể hữu hạn, FPC có thể cần thiết.

**Cho rằng bootstrap sửa được mẫu thiên lệch.** Bootstrap lấy lại mẫu từ dữ liệu đã có; nó không thể bổ sung nhóm bị thiếu hoặc sửa quy trình thu thập sai.

## 18. Quy trình suy luận từ mẫu

Khi giải một bài toán thống kê, có thể theo quy trình:

1. **Xác định tổng thể.** Nêu rõ đối tượng, biến đo và phạm vi thời gian hoặc điều kiện.
2. **Xác định tham số.** Chọn đại lượng cần tìm, chẳng hạn \(\mu\), \(\sigma^2\) hoặc p.
3. **Kiểm tra thiết kế mẫu.** Xác định mẫu ngẫu nhiên đơn, phân tầng, cụm hay cách khác.
4. **Tính thống kê.** Tính \(\bar x\), \(s^2\), \(\hat p\) hoặc thống kê thích hợp.
5. **Chọn phân phối lấy mẫu.** Dựa vào mô hình tổng thể, tính độc lập, cỡ mẫu và việc \(\sigma\) đã biết hay chưa.
6. **Tính sai số chuẩn.** Dùng công thức phù hợp với thống kê và kế hoạch lấy mẫu.
7. **Định lượng độ không chắc chắn.** Dùng phân phối chuẩn, t, chi-bình phương hoặc phương pháp thích hợp khác.
8. **Diễn giải trong ngữ cảnh.** Nêu đơn vị, phạm vi và giả định.
9. **Kiểm tra sai lệch ngoài lấy mẫu.** Xem xét bao phủ, không phản hồi, chất lượng đo và xử lý dữ liệu.

## 19. Bài tập tự kiểm tra

### Bài 1: Phân biệt tham số và thống kê

Một tổng thể có thời gian phản hồi trung bình \(\mu\). Từ mẫu 100 yêu cầu, ta tính được \(\bar x=180\) ms. Đại lượng nào là tham số, đại lượng nào là thống kê và giá trị quan sát?

**Đáp án:** \(\mu\) là tham số tổng thể; \(\bar X\) là thống kê trung bình mẫu; 180 ms là giá trị trung bình mẫu quan sát được.

### Bài 2: Tính trung bình mẫu

Mẫu có các giá trị 4, 6, 8, 10. Tính \(\bar x\).

**Đáp án:**

\[
\bar x=\frac{4+6+8+10}{4}=7
\]

### Bài 3: Tính phương sai mẫu hiệu chỉnh

Với mẫu 4, 6, 8, 10, tính \(s^2\).

**Đáp án:** Trung bình là 7; tổng bình phương độ lệch là:

\[
(4-7)^2+(6-7)^2+(8-7)^2+(10-7)^2=20
\]

Do đó:

\[
s^2=\frac{20}{4-1}=\frac{20}{3}\approx6,667
\]

### Bài 4: Kỳ vọng của trung bình mẫu

Mẫu gồm n quan sát độc lập cùng phân phối với kỳ vọng \(\mu=12\). Kỳ vọng của \(\bar X\) là bao nhiêu?

**Đáp án:**

\[
\mathbb E[\bar X]=\mu=12
\]

### Bài 5: Sai số chuẩn của trung bình

Tổng thể có độ lệch chuẩn \(\sigma=18\). Lấy mẫu ngẫu nhiên độc lập kích thước 36. Tính sai số chuẩn của trung bình mẫu.

**Đáp án:**

\[
SE(\bar X)=\frac{18}{\sqrt{36}}=3
\]

### Bài 6: Ảnh hưởng của cỡ mẫu

Nếu cỡ mẫu tăng từ 25 lên 100 và \(\sigma\) không đổi, sai số chuẩn của trung bình thay đổi thế nào?

**Đáp án:** Sai số chuẩn tỷ lệ nghịch với căn bậc hai cỡ mẫu. Nó giảm theo hệ số:

\[
\sqrt{\frac{25}{100}}=\frac12
\]

### Bài 7: Phân phối lấy mẫu của tỷ lệ

Trong mẫu 200 đơn vị độc lập, tỷ lệ thành công tổng thể là p = 0,1. Tính kỳ vọng và sai số chuẩn của tỷ lệ mẫu.

**Đáp án:**

\[
\mathbb E[\hat p]=0,1
\]

\[
SE(\hat p)=\sqrt{\frac{0,1(0,9)}{200}}
\approx0,0212
\]

### Bài 8: Hiệu chỉnh tổng thể hữu hạn

Tổng thể có N = 100 đơn vị. Lấy mẫu ngẫu nhiên đơn không hoàn lại n = 50. Hệ số FPC là bao nhiêu?

**Đáp án:**

\[
\sqrt{\frac{N-n}{N-1}}
=\sqrt{\frac{50}{99}}
\approx0,711
\]

### Bài 9: Phân biệt CLT

Một tổng thể lệch phải nhưng có phương sai hữu hạn. Khi lấy mẫu độc lập với cỡ mẫu đủ lớn, CLT nói điều gì?

**Đáp án:** Phân phối của trung bình mẫu đã chuẩn hóa tiến gần phân phối chuẩn. CLT không khẳng định dữ liệu gốc trở thành chuẩn.

### Bài 10: Chọn phân phối t

Mẫu độc lập từ tổng thể chuẩn, \(\sigma\) chưa biết. Muốn chuẩn hóa trung bình mẫu bằng độ lệch chuẩn mẫu, dùng phân phối nào?

**Đáp án:** Dùng phân phối Student t với n−1 bậc tự do:

\[
T=\frac{\bar X-\mu}{S/\sqrt n}\sim t_{n-1}
\]

### Bài 11: Chất lượng ước lượng

Một ước lượng có kỳ vọng bằng tham số thật. Nó có tính chất gì?

**Đáp án:** Ước lượng đó không chệch.

### Bài 12: Sai số lấy mẫu hay sai số đo

Một cảm biến luôn cộng thêm 5 ms vào mọi phép đo. Tăng cỡ mẫu có loại bỏ sai lệch này không?

**Đáp án:** Không. Đây là sai số đo có hệ thống; tăng cỡ mẫu có thể giảm sai số lấy mẫu nhưng không loại bỏ độ lệch do cảm biến.

## Kết luận

Tham số mô tả tổng thể, thống kê được tính từ mẫu và phân phối lấy mẫu mô tả sự biến động của thống kê qua các mẫu có thể. Trung bình mẫu là ước lượng không chệch của trung bình tổng thể trong mô hình lấy mẫu độc lập cùng phân phối; phương sai của nó là \(\sigma^2/n\), nên sai số chuẩn là \(\sigma/\sqrt n\). Tỷ lệ mẫu có phân phối liên hệ với nhị thức, còn CLT giải thích xấp xỉ chuẩn của trung bình khi điều kiện phù hợp. Khi \(\sigma\) chưa biết và tổng thể chuẩn, thống kê trung bình chuẩn hóa bằng S tuân theo phân phối t; phương sai mẫu chuẩn hóa liên hệ với chi-bình phương. Chất lượng suy luận còn phụ thuộc thiết kế lấy mẫu, độ chệch, tính nhất quán và sai số không do lấy mẫu, vì vậy công thức xác suất luôn cần được diễn giải cùng các giả định của nó.
