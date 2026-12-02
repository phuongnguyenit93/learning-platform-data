# Tham số, thống kê và phân phối lấy mẫu

Ta muốn biết thời gian xử lý trung bình của một hệ thống nhưng chỉ đo được một số yêu cầu. Ta muốn biết xác suất lỗi của một thuật toán nhưng chỉ quan sát được một số lượt chạy. Đại lượng cần biết thuộc mô hình hoặc tổng thể; con số tính được thuộc mẫu dữ liệu. Khoảng cách giữa hai phía là nơi suy luận thống kê bắt đầu.

Ba khái niệm cần phân biệt là **tham số**, **thống kê** và **phân phối lấy mẫu**. Tham số mô tả đặc trưng cần nghiên cứu. Thống kê là hàm tính từ mẫu. Phân phối lấy mẫu mô tả thống kê sẽ thay đổi ra sao nếu thực hiện lại cơ chế lấy mẫu.

## 1. Tổng thể, mô hình và mẫu ngẫu nhiên

Một tổng thể có thể là một tập hữu hạn, như toàn bộ các bản ghi của một ngày, hoặc được mô tả bằng một mô hình xác suất cho các yêu cầu có thể phát sinh.

Ký hiệu các quan sát trước khi thu thập là:

\[
X_1,X_2,\ldots,X_n.
\]

Đây là các biến ngẫu nhiên. Một mô hình mẫu quen thuộc giả sử chúng độc lập và cùng phân phối, thường viết i.i.d. Chẳng hạn:

\[
X_i\sim\operatorname{Bernoulli}(p)
\]

nếu X_i ghi nhận lỗi bằng 1, không lỗi bằng 0, với cùng xác suất lỗi p.

Sau khi thu thập, ta có dữ liệu cụ thể:

\[
x_1,x_2,\ldots,x_n.
\]

Thiết kế lấy mẫu là một phần của mô hình: lấy có hoàn lại hay không, lấy theo nhóm hay theo từng đối tượng, và các quan sát có dùng chung một trạng thái hệ thống hay không. Không được mặc định mọi tập dữ liệu đều là mẫu i.i.d.

## 2. Tham số là đặc trưng của mô hình hoặc tổng thể

Một **tham số** là đại lượng mô tả mô hình xác suất hoặc tổng thể đang xét. Thường ký hiệu chung bằng \(\theta\).

Ví dụ:

| Mô hình hoặc tổng thể | Tham số cần nghiên cứu |
|---|---|
| Một lượt chạy lỗi hoặc không lỗi | Xác suất lỗi p |
| Phân bố thời gian xử lý | Trung bình \(\mu\), phương sai \(\sigma^2\) |
| Số yêu cầu theo mô hình Poisson | Số sự kiện kỳ vọng \(\lambda\) trong cửa sổ |
| Tập hữu hạn gồm M bản ghi | Tỉ lệ bản ghi lỗi hoặc trung bình của toàn bộ M bản ghi |

Trong cách nhìn lấy mẫu thường dùng của bài, tham số được giữ cố định nhưng có thể chưa biết. Lấy một mẫu khác không làm tham số thật tự thay đổi; con số ước lượng từ mẫu có thể thay đổi.

Một mô hình có thể có nhiều tham số:

\[
\theta=(\mu,\sigma^2).
\]

Tham số cũng không bắt buộc là một hệ số xuất hiện trực tiếp trong công thức mật độ đã viết. Một đặc trưng tổng thể như trung vị hoặc phân vị cũng có thể là mục tiêu suy luận, miễn được định nghĩa rõ trong mô hình.

### 2.1. “Chưa biết” khác với “ngẫu nhiên theo cơ chế lấy mẫu”

Không biết p không có nghĩa trong mỗi lần lấy mẫu ta bốc lại một p mới. Trong mô hình Bernoulli tham số cố định, chính các \(X_i\) thay đổi theo phép thử, còn p giữ nguyên.

Một cách mô hình hóa khác có thể gán phân bố cho tham số để biểu diễn sự chưa biết, như trong suy luận Bayes. Khi đó cần nói rõ mô hình phân cấp và phân bố đang dùng. Bài này trước hết phân tích sự ngẫu nhiên của mẫu khi tham số đã được giữ cố định.

## 3. Thống kê là một hàm của mẫu

Một **thống kê** có dạng:

\[
\boxed{T_n=t(X_1,\ldots,X_n),}
\]

trong đó t là quy tắc xác định chỉ từ mẫu và những hằng số đã biết, không chứa tham số chưa biết cần thay vào để tính.

Các ví dụ quen thuộc:

\[
\bar X_n=\frac1n\sum_{i=1}^{n}X_i
\qquad\text{(trung bình mẫu)},
\]

\[
\widehat p_n=\frac1n\sum_{i=1}^{n}X_i
\qquad\text{(tỉ lệ mẫu khi }X_i\in\{0,1\}\text{)},
\]

\[
S_n^2=\frac1{n-1}\sum_{i=1}^{n}(X_i-\bar X_n)^2,
\qquad n\ge2
\]

là phương sai mẫu theo quy ước chia cho n-1.

Trung vị mẫu, giá trị lớn nhất và số quan sát vượt một ngưỡng cố định cũng là thống kê.

Vì các \(X_i\) ngẫu nhiên, \(T_n\) ngẫu nhiên trước khi quan sát mẫu. Sau khi có dữ liệu, ta nhận giá trị:

\[
t_n=t(x_1,\ldots,x_n).
\]

Đó là một con số đã được tính, không còn là một phép thử chưa thực hiện.

### 3.1. Một biểu thức có mẫu chưa chắc là thống kê

Nếu \(\mu\) chưa biết, biểu thức:

\[
\frac1n\sum_i(X_i-\mu)^2
\]

còn phụ thuộc \(\mu\), nên không phải một thống kê có thể tính chỉ từ mẫu trong bài toán đó.

Ngược lại, nếu 100 là một hằng số được chỉ định trước, thì:

\[
\frac1n\sum_i(X_i-100)^2
\]

là thống kê. Việc một biểu thức có được tính từ thông tin đã biết hay không cần xét trong đúng bối cảnh của mô hình.

## 4. Thống kê, ước lượng và giá trị ước lượng

Không phải mọi thống kê đều được dùng để ước lượng một tham số. Khi chọn \(T_n\) để suy đoán \(\theta\), ta gọi \(T_n\) là một **ước lượng** của \(\theta\). Giá trị \(t_n\) tính từ mẫu đã thu được là **giá trị ước lượng**.

Ví dụ, trong mô hình lỗi Bernoulli:

- p là tham số xác suất lỗi.
- \(\widehat p_n\) là ước lượng ngẫu nhiên của p.
- Nếu quan sát 7 lỗi trong 100 lượt, giá trị ước lượng là 0.07.

Con số 0.07 không làm xác suất lỗi thật được xác định chính xác là 0.07. Nó là thông tin từ một mẫu hữu hạn, cần được đánh giá cùng cơ chế lấy mẫu và mức biến động của ước lượng.

| Đối tượng | Ký hiệu minh họa | Thay đổi khi lấy mẫu mới? |
|---|---|---|
| Tham số mô hình đang giữ cố định | p, \(\mu\), \(\sigma^2\) | Không |
| Thống kê trước quan sát | \(\widehat p_n\), \(\bar X_n\), \(S_n^2\) | Có phân phối theo cơ chế lấy mẫu |
| Giá trị từ một mẫu cụ thể | 0.07, 102.4 | Có thể khác ở một mẫu mới |

## 5. Phân phối lấy mẫu là phân phối của thống kê

Với mỗi tham số \(\theta\) cố định, phân phối lấy mẫu của \(T_n\) được mô tả bởi:

\[
\boxed{P_\theta(T_n\in B).}
\]

Chỉ số \(\theta\) nhắc rằng xác suất được tính theo mô hình tham số đó. Phân phối này trả lời:

> Nếu lặp lại cùng cơ chế lấy mẫu n quan sát, rồi tính cùng thống kê mỗi lần, các giá trị thống kê sẽ xuất hiện với xác suất nào?

Nó phụ thuộc vào:

- Phân phối của các quan sát và tham số mô hình.
- Cỡ mẫu n.
- Công thức của thống kê.
- Thiết kế lấy mẫu và quan hệ phụ thuộc giữa các quan sát.

Đây là một phân phối được định nghĩa từ mô hình. Không nhất thiết phải thực hiện thật hàng nghìn lần lấy mẫu mới được nói đến nó.

### 5.1. Ba phân phối dễ bị nhầm

| Đối tượng | Đang phân bố điều gì? |
|---|---|
| Phân phối của một quan sát X | Giá trị của một yêu cầu hoặc một lượt chạy |
| Phân phối thực nghiệm trong một mẫu | Tần suất các giá trị \(x_1,\ldots,x_n\) đã quan sát |
| Phân phối lấy mẫu của \(T_n\) | Giá trị của thống kê khi cơ chế lấy mẫu được lặp lại |

Một biểu đồ thời gian của 100 yêu cầu không phải biểu đồ phân phối lấy mẫu của trung bình 100 yêu cầu. Biểu đồ thứ hai cần các trung bình của nhiều mẫu, hoặc một công thức phân phối được suy ra từ mô hình.

## 6. Ví dụ chính xác: phân phối lấy mẫu của tỉ lệ

Giả sử \(X_1,\ldots,X_n\) i.i.d. Bernoulli với xác suất lỗi p. Đặt:

\[
K=\sum_{i=1}^{n}X_i,
\qquad\widehat p_n=\frac Kn.
\]

Số lỗi K có phân phối nhị thức:

\[
P_p(K=k)=\binom nkp^k(1-p)^{n-k},
\qquad k=0,\ldots,n.
\]

Vì \(\widehat p_n=k/n\) đúng khi K bằng k:

\[
\boxed{
P_p\left(\widehat p_n=\frac kn\right)
=\binom nkp^k(1-p)^{n-k}.
}
\]

Đó là phân phối lấy mẫu chính xác của tỉ lệ mẫu.

### 6.1. Bảng với n bằng 4, p bằng 1/4

Để minh họa một phân phối cụ thể, giả sử tham số mô hình là \(p=1/4\):

| Số lỗi K | Tỉ lệ mẫu \(\widehat p_4\) | Xác suất |
|---|---:|---:|
| 0 | 0 | \(81/256\) |
| 1 | \(1/4\) | \(108/256\) |
| 2 | \(1/2\) | \(54/256\) |
| 3 | \(3/4\) | \(12/256\) |
| 4 | 1 | \(1/256\) |

Tổng các xác suất bằng 1. Tỉ lệ mẫu có thể bằng 0 dù p thật bằng \(1/4\); xác suất quan sát không lỗi trong bốn lượt là \((3/4)^4=81/256\).

Vì vậy, một mẫu không có lỗi chưa chứng minh hệ thống có xác suất lỗi bằng 0.

Các mômen lấy mẫu là:

\[
\boxed{\mathbb E_p[\widehat p_n]=p,}
\]

\[
\boxed{\operatorname{Var}_p(\widehat p_n)=\frac{p(1-p)}n.}
\]

Với n bằng 4, p bằng \(1/4\), phương sai bằng \(3/64\). Phân phối không tập trung tại đúng p dù kỳ vọng của ước lượng bằng p.

Nếu p chưa biết trong một bài toán thực tế, phân phối lấy mẫu cũng là một họ phụ thuộc p. Việc tính được thống kê từ dữ liệu không tự làm tham số trong phân phối lấy mẫu trở thành đã biết.

## 7. Sai số chuẩn: độ lệch chuẩn của một thống kê

**Sai số chuẩn**, viết tắt SE từ *standard error*, là độ lệch chuẩn trong phân phối lấy mẫu:

\[
\boxed{\operatorname{SE}_\theta(T_n)
=\sqrt{\operatorname{Var}_\theta(T_n)}.}
\]

Nó đo mức biến động của thống kê qua những mẫu khác nhau, không phải độ phân tán của các quan sát trong một mẫu.

Nếu các \(X_i\) i.i.d., có phương sai hữu hạn \(\sigma^2\), thì:

\[
\operatorname{Var}(\bar X_n)=\frac{\sigma^2}{n},
\qquad
\boxed{\operatorname{SE}(\bar X_n)=\frac\sigma{\sqrt n}.}
\]

Nếu thời gian một yêu cầu có độ lệch chuẩn 20 ms:

- Trung bình của 25 yêu cầu độc lập có sai số chuẩn 4 ms.
- Trung bình của 100 yêu cầu độc lập có sai số chuẩn 2 ms.

Độ lệch chuẩn của một yêu cầu vẫn là 20 ms trong cùng mô hình. Tăng cỡ mẫu làm trung bình ổn định hơn, không làm từng yêu cầu riêng bớt biến động.

### 7.1. Sai số chuẩn thật và sai số chuẩn ước lượng

Khi \(\sigma\) chưa biết, một ước lượng quen thuộc là:

\[
\widehat{\operatorname{SE}}(\bar X_n)=\frac{S_n}{\sqrt n}.
\]

Đối với tỉ lệ mẫu, công thức thay thế thường gặp là:

\[
\widehat{\operatorname{SE}}(\widehat p_n)
=\sqrt{\frac{\widehat p_n(1-\widehat p_n)}n}.
\]

Các công thức ước lượng này cũng là thống kê vì chúng được tính từ mẫu. Chúng không đồng nhất với sai số chuẩn thật phụ thuộc tham số chưa biết.

Nếu \(\widehat p_n=0\), công thức thay thế cho giá trị 0, nhưng không chứng minh sai số lấy mẫu thực sự bằng 0. Đây là một lý do phải thận trọng với mẫu nhỏ và những ước lượng ở biên.

Sai số chuẩn không phải giá trị tuyệt đối của sai số đã xảy ra \(|T_n-\theta|\). Sai số thật của một mẫu thường không biết vì chính \(\theta\) chưa biết.

## 8. Phân phối lấy mẫu chính xác và xấp xỉ

### 8.1. Trung bình của mẫu chuẩn

Nếu các \(X_i\) độc lập, cùng có phân phối:

\[
X_i\sim\mathcal N(\mu,\sigma^2),
\]

thì:

\[
\boxed{\bar X_n\sim\mathcal N\left(\mu,\frac{\sigma^2}{n}\right).}
\]

Đây là kết quả chính xác cho mọi cỡ mẫu nguyên dương. Không cần n lớn vì tổng các biến chuẩn độc lập vẫn chuẩn.

Nếu \(\mu=100\) ms, \(\sigma=20\) ms, n bằng 25, trung bình mẫu có độ lệch chuẩn 4 ms. Dưới mô hình này:

\[
P(\bar X_{25}>108)
=P\left(Z>\frac{108-100}{4}\right)
=P(Z>2)\approx0.0228.
\]

Câu hỏi nói về trung bình 25 yêu cầu, khác xác suất một yêu cầu riêng vượt 108 ms.

### 8.2. Xấp xỉ từ định lý giới hạn trung tâm

Nếu các \(X_i\) i.i.d., có kỳ vọng \(\mu\) và phương sai hữu hạn, dương \(\sigma^2\), định lý giới hạn trung tâm cho:

\[
\frac{\bar X_n-\mu}{\sigma/\sqrt n}
\xrightarrow{d}\mathcal N(0,1).
\]

Vì vậy, khi xấp xỉ phù hợp ở cỡ mẫu đang dùng:

\[
\bar X_n\approx\mathcal N\left(\mu,\frac{\sigma^2}{n}\right).
\]

Các quan sát ban đầu không cần chuẩn, nhưng chất lượng xấp xỉ hữu hạn phụ thuộc phân phối và phần đuôi. Không có một cỡ mẫu cố định bảo đảm cùng độ chính xác cho mọi mô hình.

Với tỉ lệ nhị thức, các giá trị p gần 0 hoặc 1 có thể làm phân phối lấy mẫu lệch mạnh ở một cỡ mẫu cụ thể. Không nên dùng một đường chuẩn chỉ vì n có vẻ lớn mà bỏ qua số thành công và thất bại kỳ vọng.

Cần ghi rõ kết quả đang dùng là chính xác từ mô hình hay một xấp xỉ giới hạn.

## 9. Thiết kế lấy mẫu thay đổi phân phối lấy mẫu

Giả sử một tập hữu hạn có M phần tử, trong đó K phần tử lỗi, và:

\[
p=\frac KM.
\]

Nếu lấy n phần tử có hoàn lại, độc lập, số lỗi có phân phối nhị thức với tham số p.

Nếu lấy đều n phần tử **không hoàn lại**, các kết quả không độc lập. Số lỗi có phân phối siêu bội:

\[
P(K_n=k)=\frac{\binom Kk\binom{M-K}{n-k}}{\binom Mn}
\]

trên những k hợp lệ. Với tỉ lệ \(\widehat p_n=K_n/n\), \(M\ge2\):

\[
\mathbb E[\widehat p_n]=p,
\]

\[
\boxed{
\operatorname{Var}(\widehat p_n)
=\frac{p(1-p)}n\frac{M-n}{M-1}.
}
\]

Khi lấy toàn bộ tập, n bằng M, tỉ lệ mẫu bằng đúng tỉ lệ tổng thể và phương sai bằng 0. Không thể dùng công thức độc lập \(p(1-p)/n\) mà bỏ qua điều này.

Tương tự, nếu các yêu cầu trong cùng một nhóm dùng chung trạng thái lỗi, phương sai trung bình có thể lớn hơn công thức i.i.d. Thiết kế lấy mẫu không phải chi tiết phụ có thể bỏ qua sau khi thu dữ liệu.

## 10. Dùng phân phối lấy mẫu để đánh giá ước lượng

Với tham số \(\theta\), độ chệch của \(T_n\) là:

\[
\boxed{\operatorname{Bias}_\theta(T_n)
=\mathbb E_\theta[T_n]-\theta.}
\]

Nếu độ chệch bằng 0 với mọi tham số trong mô hình, ước lượng được gọi là không chệch. Tỉ lệ mẫu là không chệch cho p trong mô hình Bernoulli i.i.d.

Không chệch không có nghĩa mỗi giá trị ước lượng bằng tham số hoặc gần tham số. Nó nói tâm của phân phối lấy mẫu nằm đúng tại tham số.

Nếu các kỳ vọng bình phương hữu hạn, sai số bình phương trung bình là:

\[
\boxed{
\operatorname{MSE}_\theta(T_n)
=\mathbb E_\theta[(T_n-\theta)^2]
=\operatorname{Var}_\theta(T_n)
+\operatorname{Bias}_\theta(T_n)^2.
}
\]

Vì vậy, đánh giá một ước lượng có thể cần cả độ chệch lẫn độ phân tán.

### 10.1. Hai ước lượng đều không chệch nhưng khác độ chính xác

Trong mẫu Bernoulli i.i.d., có thể ước lượng p bằng chỉ quan sát đầu tiên:

\[
T_1=X_1.
\]

Nó có kỳ vọng p và phương sai \(p(1-p)\). Tỉ lệ của n quan sát cũng có kỳ vọng p nhưng phương sai chỉ bằng \(p(1-p)/n\).

Với \(0<p<1\), n lớn hơn 1, trung bình dùng nhiều quan sát có MSE nhỏ hơn trong mô hình này. Tính không chệch riêng lẻ chưa phân biệt được hai lựa chọn.

Phân phối lấy mẫu còn là nền tảng để xây dựng khoảng ước lượng và kiểm định giả thuyết: muốn đánh giá một sai lệch quan sát được, cần biết những sai lệch tương tự có thường xuất hiện theo mô hình tham chiếu hay không.

## 11. Mô phỏng một phân phối lấy mẫu

Khi khó tìm công thức chính xác, có thể mô phỏng theo một mô hình tham chiếu đã nêu:

```text
chọn tham số mô hình theta và cỡ mẫu n

với b từ 1 đến B:
    sinh một mẫu mới gồm n quan sát theo mô hình
    tính T_b = t(mẫu đó)
    lưu T_b

dùng các T_b để mô tả phân phối lấy mẫu của thống kê
```

Hai số n và B có vai trò khác nhau:

- n là cỡ mẫu của bài toán gốc.
- B là số lần mô phỏng lại phép lấy mẫu để khảo sát phân phối của thống kê ở cỡ mẫu n đó.

Tăng B giúp mô tả chính xác hơn phân phối lấy mẫu theo mô hình đã chọn. Nó không làm cỡ mẫu gốc tăng lên và không tự làm tham số thật trở thành đã biết.

Nếu mô phỏng với \(p=0.1\), ta đang khảo sát phân phối lấy mẫu theo giả định đó. Dữ liệu thật có thể được sinh bởi một p khác; cần giữ rõ vai trò của mô hình tham chiếu.

Các lượt mô phỏng phải phản ánh đúng quan hệ phụ thuộc và thiết kế lấy mẫu. Sinh độc lập mọi hàng trong khi dữ liệu thật được lấy không hoàn lại hoặc theo cụm sẽ mô phỏng một phân phối lấy mẫu khác.

## 12. Cách nhận diện các đối tượng trong một bài toán

Có thể thực hiện theo trình tự:

1. **Nêu tổng thể hoặc mô hình:** đang xét yêu cầu nào, giai đoạn nào, nguồn ngẫu nhiên nào?
2. **Định nghĩa tham số mục tiêu:** p, \(\mu\), phân vị hay một đại lượng khác?
3. **Mô tả mẫu:** cỡ mẫu, cách chọn và quan hệ giữa các quan sát.
4. **Viết thống kê:** công thức phải tính được từ thông tin đã biết.
5. **Phân biệt ký hiệu:** thống kê trước quan sát và giá trị đã tính sau quan sát.
6. **Xác định phân phối lấy mẫu:** chính xác, xấp xỉ hay được mô phỏng; phụ thuộc những tham số nào?
7. **Đánh giá mức biến động:** sai số chuẩn, độ chệch hoặc MSE theo câu hỏi.

Ví dụ, “trung bình thời gian của 100 yêu cầu là 120 ms” mới chỉ cung cấp một giá trị thống kê. Muốn suy luận về trung bình hệ thống, còn cần biết cách chọn 100 yêu cầu, mức biến động và mối liên hệ với tổng thể mục tiêu.

Một cỡ mẫu lớn không tự loại bỏ sai lệch do chỉ lấy những yêu cầu nhanh hoặc những lượt đã hoàn tất. Phân phối lấy mẫu phải được xây dựng từ đúng cơ chế quan sát, không chỉ từ số lượng dòng dữ liệu.

## 13. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Coi tham số thay đổi mỗi lần lấy mẫu | Trộn đặc trưng mô hình với kết quả quan sát | Giữ tham số cố định trong phân tích lấy mẫu đang dùng |
| Gọi một giá trị mẫu là tham số thật | Mẫu hữu hạn còn dao động | Ghi rõ đó là giá trị ước lượng |
| Coi mọi biểu thức có dữ liệu là thống kê | Có thể còn chứa tham số chưa biết | Kiểm tra khả năng tính từ mẫu và hằng số đã biết |
| Nhầm phân phối dữ liệu với phân phối trung bình mẫu | Khác đại lượng đang phân bố | Xác định một quan sát hay một thống kê |
| Nhầm độ lệch chuẩn với sai số chuẩn | Một bên mô tả quan sát, một bên mô tả thống kê | Viết rõ biến nào nằm trong phương sai |
| Coi sai số chuẩn ước lượng là tham số đã biết chính xác | Công thức còn biến động theo mẫu | Phân biệt SE thật và ước lượng của SE |
| Dùng phân phối chuẩn như kết quả chính xác cho mọi trung bình | Có thể chỉ là xấp xỉ giới hạn | Kiểm tra phân phối gốc và các giả định |
| Bỏ thiết kế lấy mẫu | Làm sai quan hệ phụ thuộc và phương sai | Xét hoàn lại, không hoàn lại, theo cụm hoặc theo thời gian |
| Coi không chệch là chính xác ở mọi mẫu | Không chệch chỉ nói về kỳ vọng lấy mẫu | Xét thêm phương sai và xác suất sai lệch |
| Coi số lượt mô phỏng là cỡ mẫu gốc | Hai mức lặp khác nhau | Phân biệt n và B |

## 14. Bài tập tự kiểm tra

### Bài 1: Phân loại đại lượng

Một hệ thống có xác suất lỗi p chưa biết. Quan sát 200 lượt và thấy 6 lỗi. Hãy chỉ ra tham số, thống kê ước lượng và giá trị ước lượng.

**Lời giải:** Tham số là p. Thống kê là \(\widehat p_{200}=(1/200)\sum_iX_i\), với \(X_i\) là chỉ báo lỗi. Giá trị ước lượng quan sát được là \(6/200=0.03\).

### Bài 2: Sai số chuẩn của trung bình

Các quan sát độc lập cùng có độ lệch chuẩn 12. Tính sai số chuẩn của trung bình 36 quan sát.

**Lời giải:**

\[
\operatorname{SE}(\bar X_{36})=\frac{12}{\sqrt{36}}=2.
\]

Độ lệch chuẩn của một quan sát vẫn là 12 trong mô hình này.

### Bài 3: Một mẫu không có lỗi

Trong bốn phép thử Bernoulli độc lập với \(p=1/4\), xác suất tỉ lệ lỗi mẫu bằng 0 là bao nhiêu? Một giá trị bằng 0 có chứng minh p bằng 0 không?

**Lời giải:** Xác suất là \((3/4)^4=81/256\). Không chứng minh p bằng 0; bảng lấy mẫu cho phép kết quả không lỗi ngay khi p dương.

### Bài 4: Có phải thống kê không?

Nếu \(\mu\) chưa biết, biểu thức \(\bar X_n-\mu\) có phải một thống kê tính được chỉ từ mẫu không? Nếu thay \(\mu\) bằng hằng số 100 thì sao?

**Lời giải:** Biểu thức đầu còn chứa tham số chưa biết nên không phải thống kê chỉ từ mẫu trong bối cảnh đó. \(\bar X_n-100\) là thống kê vì 100 là hằng số đã biết.

### Bài 5: Tăng cỡ mẫu

Dưới cùng mô hình i.i.d. có phương sai hữu hạn, tăng cỡ mẫu từ 25 lên 100 làm sai số chuẩn trung bình thay đổi thế nào?

**Lời giải:** Giảm một nửa vì \(\sigma/\sqrt{100}=(1/2)\sigma/\sqrt{25}\). Không kết luận từng quan sát riêng có độ lệch chuẩn giảm.

### Bài 6: Hai loại số lượng trong mô phỏng

Mỗi mẫu chứa 50 quan sát; ta sinh lại 10000 mẫu và tính trung bình từng mẫu. Số nào là cỡ mẫu gốc, số nào là số lần mô phỏng phân phối lấy mẫu?

**Lời giải:** n bằng 50 là cỡ mẫu gốc. B bằng 10000 là số lần lặp để khảo sát phân phối của trung bình ở cỡ mẫu 50.

## 15. Các điểm cần ghi nhớ

Tham số mô tả mô hình hoặc tổng thể; thống kê là hàm của mẫu; giá trị thống kê là con số tính được từ một bộ dữ liệu cụ thể. Một thống kê được chọn để suy đoán tham số đóng vai trò ước lượng.

Phân phối lấy mẫu mô tả thống kê sẽ biến động ra sao dưới cùng cơ chế lấy mẫu. Nó khác phân phối của một quan sát và khác tần suất các giá trị trong một mẫu đã có. Sai số chuẩn là độ lệch chuẩn của chính phân phối lấy mẫu đó.

Các kết luận về độ chính xác phụ thuộc mô hình và thiết kế lấy mẫu. Giữ rõ tham số mục tiêu, công thức thống kê, nguồn ngẫu nhiên và tính chính xác hay xấp xỉ của phân phối tham chiếu là nền tảng cho những bước suy luận thống kê tiếp theo.