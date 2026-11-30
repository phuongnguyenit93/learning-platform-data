# Biến ngẫu nhiên, kỳ vọng và phân biệt trung bình với từng kết quả

Một dịch vụ có 90% yêu cầu hoàn tất trong **2 ms** và 10% yêu cầu hoàn tất trong **202 ms**. Thời gian đáp ứng *trung bình theo xác suất* là:

\[
0{,}9\times2+0{,}1\times202=22\text{ ms}.
\]

Nhưng không yêu cầu nào trong mô hình này mất đúng **22 ms**: mỗi yêu cầu chỉ có thể mất **2 ms** hoặc **202 ms**. Số 22 ms mô tả **kỳ vọng của phân phối**, không phải kết quả chắc chắn, cũng không nhất thiết là một kết quả có thể xảy ra.

Phân biệt này là cốt lõi khi tính xác suất thành công, ước lượng số lần thử lại, dự báo thời gian xử lý, so sánh thuật toán ngẫu nhiên và đánh giá độ trễ của một hệ thống. Trung bình giúp tóm tắt một khía cạnh của dữ liệu; việc hiểu từng kết quả và sự biến động đòi hỏi thêm thông tin về phân phối.

Bài học thuộc chương **Toán học cốt lõi** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Các khái niệm nối tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp với hệ điều hành, mạng, cơ sở dữ liệu và những bài toán thực tế.

## 1. Mục tiêu học tập

Sau khi học bài này, bạn có thể:

1. Phân biệt **phép thử ngẫu nhiên**, **kết quả**, **biến ngẫu nhiên** và **phân phối xác suất**.
2. Tính kỳ vọng của biến ngẫu nhiên rời rạc và hiểu cách mở rộng sang biến liên tục.
3. Giải thích vì sao kỳ vọng không phải dự báo cho từng kết quả, cũng không nhất thiết là giá trị thường gặp nhất.
4. Tính và diễn giải phương sai, độ lệch chuẩn, trung vị và phân vị trong những ví dụ đơn giản.
5. Dùng tính tuyến tính của kỳ vọng và biến chỉ báo để tính tổng một cách gọn gàng.
6. Phân biệt kỳ vọng lý thuyết với trung bình mẫu; hiểu điều kiện và giới hạn của luật số lớn.
7. Phân tích các ví dụ trong mạng, cache, thuật toán ngẫu nhiên và lựa chọn chỉ số hiệu năng.
8. Tránh những ngộ nhận như “trung bình chắc chắn xảy ra”, “xui nhiều thì sắp may” hoặc “hai hệ thống có cùng trung bình thì giống nhau”.

## 2. Từ phép thử đến biến ngẫu nhiên

### 2.1. Phép thử, không gian mẫu và biến cố

**Phép thử ngẫu nhiên** (*random experiment*) là một quá trình mà ta biết cách mô tả các kết quả có thể có nhưng chưa biết chắc kết quả nào sẽ xuất hiện trước khi thực hiện.

Ví dụ tung một đồng xu hai lần. Nếu phân biệt thứ tự và dùng `N` cho ngửa, `S` cho sấp:

\[
\Omega=\{NN,NS,SN,SS\}.
\]

\(\Omega\) gọi là **không gian mẫu**, gồm các kết quả sơ cấp. Nếu đồng xu công bằng và hai lần tung độc lập, mỗi kết quả trong bốn kết quả trên có xác suất \(1/4\).

Một **biến cố** là một tập các kết quả sơ cấp. Ví dụ “xuất hiện ít nhất một mặt ngửa” tương ứng:

\[
A=\{NN,NS,SN\},\qquad P(A)=\frac34.
\]

Ký hiệu \(P(A)\) là xác suất của biến cố \(A\), không phải xác suất của mọi kết quả riêng lẻ.

### 2.2. Biến ngẫu nhiên là một hàm

**Biến ngẫu nhiên** (*random variable*) là một hàm gán một giá trị, thường là số thực, cho mỗi kết quả sơ cấp:

\[
X:\Omega\longrightarrow\mathbb{R}.
\]

Đặt \(X\) là **số mặt ngửa** trong hai lần tung. Khi đó:

| Kết quả \(\omega\) | \(NN\) | \(NS\) | \(SN\) | \(SS\) |
|---|---:|---:|---:|---:|
| \(X(\omega)\) | 2 | 1 | 1 | 0 |
| \(P(\{\omega\})\) | \(1/4\) | \(1/4\) | \(1/4\) | \(1/4\) |

Dù không gian mẫu có bốn kết quả, **biến ngẫu nhiên chỉ nhận ba giá trị** \(0,1,2\). Hai kết quả sơ cấp khác nhau (\(NS\) và \(SN\)) đều tạo ra \(X=1\).

Đây là khác biệt quan trọng: **kết quả của phép thử** là thông tin gốc; **giá trị biến ngẫu nhiên** là đại lượng ta đo hoặc tính từ kết quả ấy. Ta có thể đặt biến khác, chẳng hạn \(Y=1\) nếu có ít nhất một mặt ngửa và \(Y=0\) nếu không.

### 2.3. Biến ngẫu nhiên rời rạc và liên tục

- **Rời rạc:** giá trị thuộc một tập hữu hạn hoặc đếm được, ví dụ số gói tin bị mất, số lần thử đến khi thành công, số lỗi trong một ngày.
- **Liên tục:** mô hình bằng phân phối trên một khoảng giá trị thực, ví dụ thời gian đến của một gói tin hay sai số phép đo; trong mô hình có mật độ, xác suất của *một điểm đơn lẻ* bằng 0.

Một biến ngẫu nhiên có thể không thuộc riêng hai loại đơn giản này. Ví dụ thời gian xử lý có **xác suất bằng 0 tại một giá trị đặc biệt** và phần còn lại trải liên tục là phân phối pha trộn. Không nên ép mọi dữ liệu thực vào một loại trước khi xem cơ chế sinh ra dữ liệu.

## 3. Phân phối xác suất: giá trị nào có thể xảy ra và với xác suất bao nhiêu?

Với biến rời rạc \(X\), hàm khối xác suất (*probability mass function*, PMF) là:

\[
p_X(x)=P(X=x).
\]

Nó phải thỏa:

\[
p_X(x)\ge0,\qquad \sum_{x}p_X(x)=1.
\]

Với \(X\) là số mặt ngửa của hai lần tung đồng xu công bằng:

| Giá trị \(x\) | 0 | 1 | 2 |
|---|---:|---:|---:|
| \(P(X=x)\) | \(1/4\) | \(1/2\) | \(1/4\) |

Khi đó:

\[
P(X\ge1)=P(X=1)+P(X=2)=\frac34.
\]

**Không được mặc định các giá trị khác nhau của \(X\) có xác suất bằng nhau.** Ba giá trị \(0,1,2\) có ba mức xác suất \(1/4,1/2,1/4\), dù bốn kết quả tung xu ban đầu đều có xác suất \(1/4\).

### 3.1. Hàm phân phối tích lũy

Với cả biến rời rạc và liên tục, có thể định nghĩa **hàm phân phối tích lũy** (*cumulative distribution function*, CDF):

\[
F_X(t)=P(X\le t).
\]

Với ví dụ số mặt ngửa:

\[
F_X(t)=
\begin{cases}
0,&t<0,\\
1/4,&0\le t<1,\\
3/4,&1\le t<2,\\
1,&t\ge2.
\end{cases}
\]

CDF cho biết xác suất **không vượt ngưỡng** \(t\). Trong hệ thống, người ta thường hỏi “Bao nhiêu phần trăm yêu cầu có thời gian phản hồi không quá 100 ms?”; đây là câu hỏi trực tiếp về \(F_X(100)\).

### 3.2. Mật độ của biến liên tục

Nếu \(X\) có **hàm mật độ xác suất** \(f_X(x)\), xác suất thuộc một khoảng được tính bằng tích phân:

\[
P(a\le X\le b)=\int_a^b f_X(x)\,dx,
\qquad \int_{-\infty}^{+\infty}f_X(x)\,dx=1.
\]

Giá trị \(f_X(x)\) là **mật độ**, không phải trực tiếp \(P(X=x)\). Với một phân phối thật sự có mật độ, \(P(X=x)=0\) cho mỗi điểm riêng lẻ dù \(f_X(x)\) có thể dương hoặc lớn hơn 1.

**Ví dụ:** \(X\) phân phối đều liên tục trên \([0,2]\):

\[
f_X(x)=
\begin{cases}
1/2,&0\le x\le2,\\
0,&\text{ngược lại}.
\end{cases}
\]

Do đó \(P(0.5\le X\le1.5)=\int_{0.5}^{1.5}\frac12\,dx=\frac12\). Tuy vậy \(P(X=1)=0\); không nên nhầm với trường hợp biến rời rạc có thể nhận đúng giá trị 1 với xác suất dương.

## 4. Kỳ vọng: trung bình có trọng số theo xác suất

### 4.1. Định nghĩa với biến rời rạc

Nếu biến ngẫu nhiên rời rạc \(X\) nhận các giá trị \(x_i\) với xác suất \(p_i\), và tổng hội tụ tuyệt đối, **kỳ vọng** là:

\[
\boxed{E[X]=\sum_i x_i\,p_i.}
\]

Với phân phối hữu hạn, việc tính luôn rõ ràng. Kỳ vọng là **tổng có trọng số**, trong đó trọng số là xác suất của từng giá trị.

Với hai lần tung đồng xu:

\[
E[X]=0\times\frac14+1\times\frac12+2\times\frac14=1.
\]

Số mặt ngửa kỳ vọng bằng 1. Điều đó **không** nói chắc lần tung hai đồng xu tiếp theo sẽ có một ngửa: vẫn có xác suất \(1/4\) thu được 0 ngửa và \(1/4\) thu được 2 ngửa.

Với một xúc xắc công bằng sáu mặt, nếu \(X\) là số chấm:

\[
E[X]=\frac{1+2+3+4+5+6}{6}=3.5.
\]

Kết quả **3.5 không thể xuất hiện trong một lần tung**, bởi xúc xắc chỉ cho số nguyên từ 1 đến 6. Đây là ví dụ đơn giản nhất cho thấy kỳ vọng **không nhất thiết nằm trong tập giá trị có thể nhận**.

### 4.2. Kỳ vọng của biến liên tục

Với biến có mật độ \(f_X\), kỳ vọng được tính bằng:

\[
E[X]=\int_{-\infty}^{+\infty}x f_X(x)\,dx
\]

khi tích phân thích hợp tồn tại và hữu hạn. Với \(X\) đều trên \([0,2]\):

\[
E[X]=\int_0^2 x\frac12\,dx=1.
\]

Khác với xúc xắc, giá trị 1 **nằm trong khoảng có thể quan sát**, nhưng xác suất nhận **đúng 1** vẫn bằng 0 trong mô hình liên tục. Kỳ vọng không bắt buộc là một kết quả xảy ra với xác suất dương.

### 4.3. Kỳ vọng không phải lúc nào cũng tồn tại hoặc hữu hạn

Không được mặc định mọi biến ngẫu nhiên đều có kỳ vọng hữu hạn. Với một số phân phối có đuôi rất dày, tổng hoặc tích phân kỳ vọng có thể phân kỳ; có trường hợp kỳ vọng dương vô hạn, hoặc kỳ vọng thông thường không được định nghĩa khi phần dương và phần âm cùng phân kỳ.

Bởi vậy, khi nói “kỳ vọng của biến \(X\)” nên ngầm kiểm tra điều kiện tồn tại/hữu hạn, đặc biệt với dữ liệu thời gian chờ, kích thước tệp hoặc các biến có phân phối đuôi dài.

## 5. Kỳ vọng, giá trị thường gặp và kết quả của một lần thử là ba khái niệm khác nhau

Xét một trò chơi đơn giản: trả **4 đơn vị tiền** để tham gia. Với xác suất \(0.1\), người chơi nhận **30**; với xác suất \(0.9\), không nhận gì. Gọi \(X\) là **lãi ròng**:

| Kết quả | Lãi ròng \(X\) | Xác suất |
|---|---:|---:|
| Trúng | \(30-4=26\) | 0.1 |
| Trượt | \(0-4=-4\) | 0.9 |

Kỳ vọng:

\[
E[X]=26\times0.1+(-4)\times0.9=2.6-3.6=-1.
\]

Nghĩa là **lãi ròng kỳ vọng mỗi lượt là \(-1\) đơn vị**, không có nghĩa “mỗi lượt chắc chắn lỗ 1”. Mỗi lượt chỉ có thể **lãi 26** hoặc **lỗ 4**. Xác suất lãi là \(10\%\); xác suất lỗ là \(90\%\).

Trong ví dụ này:

- **Kỳ vọng (mean):** \(-1\).
- **Trung vị (median):** \(-4\), vì ít nhất một nửa xác suất nằm ở hoặc dưới \(-4\) và ít nhất một nửa nằm ở hoặc trên \(-4\).
- **Mốt (mode):** \(-4\), giá trị có xác suất lớn nhất.
- **Một kết quả quan sát:** chỉ có thể là \(-4\) hoặc \(26\), không có kết quả \(-1\).

| Khái niệm | Trả lời câu hỏi nào? | Có nhất thiết là kết quả thực tế? |
|---|---|---|
| Kỳ vọng \(E[X]\) | Trung bình theo **phân phối xác suất** là bao nhiêu? | Không |
| Trung vị | Mốc mà ít nhất nửa xác suất nằm mỗi phía | Không nhất thiết là giá trị có xác suất dương |
| Mốt | Giá trị có xác suất lớn nhất (khi tồn tại và xác định được) | Với biến rời rạc, có |
| Phân vị | Mốc để một tỷ lệ xác suất nằm không lớn hơn mốc ấy | Không nhất thiết |
| Quan sát cụ thể | Lần thử vừa rồi cho kết quả nào? | Có, đó là giá trị đã xảy ra |

**Điểm cần ghi nhớ:** Kỳ vọng là một thuộc tính của **phân phối**, không phải giá trị mặc định mà mỗi lần thử sẽ tiến gần tới trong cùng một phép thử.

## 6. Ví dụ hệ thống: thời gian đáp ứng cache và lý do trung bình có thể gây hiểu nhầm

Xét thời gian đáp ứng \(T\) của một yêu cầu đọc dữ liệu:

| Trạng thái | Thời gian \(T\) | Xác suất |
|---|---:|---:|
| Cache hit | 2 ms | 0.9 |
| Cache miss, phải đọc nguồn chậm | 202 ms | 0.1 |

Giả sử trong mô hình minh họa này mỗi yêu cầu thuộc đúng một trong hai trường hợp, với các xác suất như bảng. Khi đó:

\[
E[T]=0.9(2)+0.1(202)=22\text{ ms}.
\]

**Kỳ vọng 22 ms không đại diện cho một yêu cầu “điển hình”.** Nếu hỏi “yêu cầu kế tiếp sẽ mất bao lâu?”, câu trả lời phù hợp hơn là “90% khả năng mất 2 ms, 10% khả năng mất 202 ms” dựa trên mô hình này.

### 6.1. Trung vị, p95 và p99

Với biến ngẫu nhiên \(T\), đặt phân vị bậc \(p\) theo quy ước lý thuyết:

\[
q_p=\inf\{t:F_T(t)\ge p\},\qquad 0<p<1.
\]

Vì \(P(T\le 2)=0.9\), nên:

- **Trung vị \(q_{0.5}\)**: 2 ms.
- **Phân vị 90% \(q_{0.9}\)**: 2 ms theo định nghĩa CDF nêu trên.
- **p95 \(q_{0.95}\)**: 202 ms.
- **p99 \(q_{0.99}\)**: 202 ms.
- **Kỳ vọng**: 22 ms.

Bảng so sánh cho thấy các chỉ số cung cấp thông tin khác nhau:

| Chỉ số | Giá trị | Diễn giải |
|---|---:|---|
| Mean | 22 ms | Trung bình có trọng số, nhạy với 10% yêu cầu chậm |
| Median | 2 ms | Ít nhất một nửa yêu cầu không vượt 2 ms |
| p95 | 202 ms | Ít nhất 95% yêu cầu không vượt 202 ms; ở đây một phần đuôi vẫn chậm |
| p99 | 202 ms | Mốc 99% theo định nghĩa phân vị đã chọn |
| \(P(T>100\text{ ms})\) | 10% | Xác suất chạm tình huống chậm |

Với dữ liệu mẫu, các thư viện thống kê có thể dùng quy tắc nội suy phân vị khác nhau; vì thế phân vị **tính từ mẫu** cần nêu quy ước hoặc phương pháp. Phân vị trong bảng là phân vị lý thuyết của phân phối đã cho.

### 6.2. Hai hệ thống cùng trung bình có thể rất khác nhau

So sánh hai dịch vụ:

- **Dịch vụ A:** mọi yêu cầu đều mất đúng 22 ms.
- **Dịch vụ B:** 90% yêu cầu mất 2 ms, 10% mất 202 ms.

Cả hai có \(E[T]=22\) ms. Nhưng A có độ trễ ổn định; B phản hồi nhanh hơn trong đa số trường hợp và rất chậm ở một tỷ lệ nhỏ. Nếu mục tiêu là “99% yêu cầu không quá 50 ms”, A đạt còn B không đạt.

**Không thể dùng mỗi trung bình để đánh giá trải nghiệm người dùng, SLA hoặc rủi ro đuôi**. Cần thêm xác suất vượt ngưỡng, phân vị, tỷ lệ lỗi và có thể cả độ lệch chuẩn.

### 6.3. Trung bình của 10 yêu cầu không cố định ở 22 ms

Giả sử ta quan sát \(n=10\) yêu cầu; có \(K\) yêu cầu cache miss, còn \(10-K\) yêu cầu cache hit. Trung bình mẫu là:

\[
\overline{T}_{10}
=\frac{(10-K)\times2+K\times202}{10}
=2+20K.
\]

| Số cache miss \(K\) | Trung bình 10 yêu cầu |
|---:|---:|
| 0 | 2 ms |
| 1 | 22 ms |
| 2 | 42 ms |
| 3 | 62 ms |

Nếu các yêu cầu độc lập với cùng xác suất miss 0.1 thì \(K\) có phân phối nhị thức \(\operatorname{Binomial}(10,0.1)\). Xác suất **không có lần miss nào** là:

\[
P(K=0)=0.9^{10}\approx 0.3487.
\]

Vì vậy khoảng 34,9% các nhóm 10 yêu cầu có thể có trung bình chỉ **2 ms** trong mô hình. Kỳ vọng của trung bình mẫu vẫn bằng 22 ms, nhưng một nhóm nhỏ không nhất thiết gần 22 ms.

## 7. Phương sai và độ lệch chuẩn: đo biến động quanh kỳ vọng

Biết kỳ vọng chưa cho biết **các giá trị phân tán mạnh hay yếu**. Với biến \(X\) có kỳ vọng hữu hạn và phương sai hữu hạn:

\[
\operatorname{Var}(X)
=E\big[(X-E[X])^2\big]
=E[X^2]-(E[X])^2.
\]

**Độ lệch chuẩn** là:

\[
\sigma_X=\sqrt{\operatorname{Var}(X)}.
\]

Nếu \(X\) đo bằng mili giây thì \(\operatorname{Var}(X)\) đo bằng mili giây bình phương, còn \(\sigma_X\) đo bằng mili giây.

Với mô hình cache:

\[
\begin{aligned}
\operatorname{Var}(T)
&=0.9(2-22)^2+0.1(202-22)^2\\
&=0.9(400)+0.1(32400)\\
&=3600\text{ ms}^2,\\
\sigma_T&=60\text{ ms}.
\end{aligned}
\]

Dịch vụ A có \(T=22\) ms cố định nên phương sai bằng **0**; dịch vụ B có cùng kỳ vọng nhưng phương sai **3600 ms²**. Độ lệch chuẩn 60 ms thể hiện biến động lớn, không có nghĩa “mỗi lần quan sát lệch đúng 60 ms”.

### 7.1. Phương sai không thể thay thế phân phối

Hai biến ngẫu nhiên có thể có **cùng kỳ vọng và cùng phương sai** mà xác suất xuất hiện giá trị cực đoan khác nhau. Vì thế ngay cả cặp mean/standard deviation cũng chưa đủ để xác định rủi ro đuôi. Phải nhìn phân phối, quantile hoặc xác suất vượt ngưỡng phù hợp.

### 7.2. Phương sai dưới phép biến đổi tuyến tính

Với hằng số \(a,b\):

\[
E[aX+b]=aE[X]+b
\]

và

\[
\operatorname{Var}(aX+b)=a^2\operatorname{Var}(X).
\]

Đổi thời gian từ mili giây sang giây tức nhân \(a=10^{-3}\): kỳ vọng chia 1000, phương sai chia \(10^6\) và độ lệch chuẩn chia 1000. Đơn vị của từng đại lượng rất quan trọng.

## 8. Tính tuyến tính của kỳ vọng: công cụ mạnh khi phân tích thuật toán

Với các biến ngẫu nhiên có kỳ vọng hữu hạn:

\[
\boxed{E[X+Y]=E[X]+E[Y].}
\]

Tổng quát:

\[
E\left[\sum_{i=1}^{n}a_iX_i\right]
=\sum_{i=1}^{n}a_iE[X_i].
\]

**Không cần độc lập** để áp dụng tính tuyến tính của kỳ vọng. Đây là một ưu điểm rất lớn khi phân tích tổng số lỗi, tổng thời gian và tổng số phép so sánh trong thuật toán.

### 8.1. Ví dụ số gói tin bị mất

Giả sử gửi \(n=100\) gói. Gọi:

\[
I_i=
\begin{cases}
1,&\text{gói thứ }i\text{ bị mất},\\
0,&\text{ngược lại}.
\end{cases}
\]

Đây là **biến chỉ báo** (*indicator random variable*). Nếu xác suất gói \(i\) bị mất là 0.02 thì:

\[
E[I_i]=1(0.02)+0(0.98)=0.02.
\]

Số gói mất \(L=\sum_{i=1}^{100}I_i\) có kỳ vọng:

\[
E[L]=\sum_{i=1}^{100}E[I_i]=100(0.02)=2.
\]

Nói “kỳ vọng mất 2 gói” **không** có nghĩa chắc chắn trong 100 gói sẽ mất đúng 2 gói. Từng lần truyền có thể mất 0, 1, 2, 3 hoặc nhiều gói trong phạm vi 0–100.

**Đáng chú ý:** Công thức \(E[L]=2\) đúng ngay cả khi mất gói có tương quan theo đợt (*burst loss*), miễn là mỗi gói vẫn có xác suất mất 0.02. Tuy nhiên xác suất “không mất gói nào” và phương sai của tổng sẽ **phụ thuộc quan hệ giữa các gói**.

### 8.2. Khi nào cần giả định độc lập?

Độc lập không cần cho **tổng kỳ vọng**, nhưng thường cần cho một số phép tính khác.

- Với \(X,Y\) **độc lập**, cùng có kỳ vọng hữu hạn và tích tích phân được: \(E[XY]=E[X]E[Y]\). Nếu phụ thuộc, đẳng thức này có thể sai.
- Với \(X,Y\) có phương sai hữu hạn:

\[
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)+2\operatorname{Cov}(X,Y).
\]

- Nếu \(X,Y\) độc lập, hiệp phương sai bằng 0, nên phương sai tổng bằng tổng phương sai.
- Nếu mất gói theo đợt, các biến chỉ báo có thể tương quan dương và phương sai tổng lớn hơn trường hợp độc lập.

**Ví dụ phụ thuộc hoàn toàn:** Đặt \(Y=X\). Khi đó \(E[X+Y]=2E[X]\) vẫn đúng, nhưng \(\operatorname{Var}(X+Y)=4\operatorname{Var}(X)\), không phải \(2\operatorname{Var}(X)\) nếu phương sai khác 0.

### 8.3. Kỳ vọng của hàm phi tuyến

Với hàm \(g\), nói chung:

\[
\boxed{E[g(X)]\ne g(E[X]).}
\]

Ví dụ \(g(x)=x^2\), với thời gian cache \(T\):

\[
E[T^2]=0.9(2^2)+0.1(202^2)=4084\text{ ms}^2,
\]

nhưng

\[
(E[T])^2=22^2=484\text{ ms}^2.
\]

Chênh lệch \(4084-484=3600\) chính là phương sai của \(T\).

Khi có chi phí phi tuyến theo độ trễ hoặc kích thước tải, tính chi phí tại **thời gian trung bình** thường không bằng **chi phí trung bình thật sự**. Ví dụ một hệ thống tính phạt tăng theo bình phương độ trễ sẽ phạt các lượt quá chậm nhiều hơn; cần lấy \(E[g(T)]\), không thay \(T\) bằng \(E[T]\) trước khi tính.

## 9. Kỳ vọng có điều kiện và công thức kỳ vọng toàn phần

Khi ta biết thêm một điều kiện, phân phối của biến có thể thay đổi. Kỳ vọng tương ứng là **kỳ vọng có điều kiện**:

\[
E[X\mid A],
\]

với biến cố \(A\) có xác suất dương.

Với cache:

\[
E[T\mid\text{hit}]=2\text{ ms},
\qquad
E[T\mid\text{miss}]=202\text{ ms}.
\]

Bằng **định luật kỳ vọng toàn phần**:

\[
E[T]
=P(\text{hit})E[T\mid\text{hit}]
+P(\text{miss})E[T\mid\text{miss}],
\]

\[
E[T]=0.9(2)+0.1(202)=22\text{ ms}.
\]

Nếu tỷ lệ miss thay đổi, kỳ vọng chung cũng thay đổi, ngay cả khi thời gian hit/miss giữ nguyên. Với xác suất miss \(q\), trong mô hình đơn giản:

\[
E[T]=2(1-q)+202q=2+200q.
\]

Nếu \(q=0.05\), kỳ vọng là 12 ms; nếu \(q=0.2\), kỳ vọng là 42 ms.

**Phân biệt:** \(E[T\mid\text{miss}]\) là trung bình **trong nhóm miss**; \(E[T]\) là trung bình **trên toàn bộ các nhóm**. So sánh hai dịch vụ mà không biết tỷ lệ hit/miss hoặc cơ cấu yêu cầu có thể gây ngộ nhận về hiệu năng. Khi điều kiện phụ thuộc vào yêu cầu, nhóm người dùng hoặc kích thước dữ liệu, cần so sánh phân phối có điều kiện tương ứng.

## 10. Kỳ vọng lý thuyết và trung bình mẫu: luật số lớn nói gì?

### 10.1. Hai loại “trung bình” thường bị gọi chung

**Kỳ vọng lý thuyết** là con số được xác định từ phân phối của \(X\):

\[
\mu=E[X].
\]

**Trung bình mẫu** là con số được tính từ những quan sát cụ thể \(x_1,x_2,\ldots,x_n\):

\[
\overline{x}_n=\frac{x_1+x_2+\cdots+x_n}{n}.
\]

Nếu ta lặp cùng một phép thử ngẫu nhiên \(n\) lần, gọi các biến quan sát là \(X_1,\ldots,X_n\), thì trung bình mẫu cũng là một **biến ngẫu nhiên**:

\[
\overline{X}_n=\frac1n\sum_{i=1}^nX_i.
\]

Nếu mọi \(X_i\) đều có cùng kỳ vọng hữu hạn \(\mu\), tính tuyến tính của kỳ vọng cho:

\[
E[\overline{X}_n]
=\frac1n\sum_{i=1}^nE[X_i]=\mu.
\]

Điều này **không** đồng nghĩa \(\overline{X}_n=\mu\) trong từng mẫu. Ta chỉ mới biết *kỳ vọng của trung bình mẫu* bằng \(\mu\).

### 10.2. Luật số lớn

Một dạng của **luật số lớn** (*law of large numbers*) nói rằng nếu \(X_1,X_2,\ldots\) là các biến **độc lập, cùng phân phối** và có kỳ vọng hữu hạn \(\mu\), thì trung bình mẫu hội tụ về \(\mu\) theo những nghĩa xác suất thích hợp khi \(n\) tăng; trong những giả định chuẩn này, luật số lớn mạnh còn cho hội tụ **gần như chắc chắn**.

Cách hiểu thực dụng:

> Khi lặp lại phép thử cùng phân phối một số lần đủ lớn, trung bình của các quan sát có xu hướng ổn định gần kỳ vọng.

Nhưng luật số lớn **không nói**:

- Mỗi quan sát riêng lẻ sẽ tiến gần \(\mu\).
- Trung bình của 10, 100 hoặc bất kỳ số lần cố định nào **chắc chắn** bằng \(\mu\).
- Một chuỗi ngẫu nhiên sẽ “bù lại” ngay những kết quả bất thường vừa xảy ra.
- Dữ liệu thực tế đang thay đổi phân phối theo thời gian vẫn tự động thỏa các điều kiện như một mô hình độc lập, cùng phân phối.

Ở ví dụ cache, thời gian của một yêu cầu trong nhóm thứ một triệu vẫn có thể là 202 ms. Luật số lớn nói về **trung bình của nhiều yêu cầu**, không phải về việc đuôi chậm biến mất.

### 10.3. Độ biến động của trung bình mẫu

Nếu \(X_1,\ldots,X_n\) độc lập, cùng phân phối và có phương sai hữu hạn \(\sigma^2\), thì:

\[
\operatorname{Var}(\overline{X}_n)=\frac{\sigma^2}{n},
\qquad
\sigma_{\overline X_n}=\frac{\sigma}{\sqrt n}.
\]

Với \(T\) của cache, \(\sigma=60\) ms:

| Số quan sát độc lập \(n\) | Độ lệch chuẩn của trung bình mẫu |
|---:|---:|
| 1 | 60 ms |
| 10 | khoảng 18,97 ms |
| 100 | 6 ms |
| 10.000 | 0,6 ms |

Vì thế trung bình mẫu trở nên **ít biến động hơn**, nhưng cần tăng số quan sát lên **100 lần** để giảm độ lệch chuẩn trung bình mẫu xuống **10 lần** trong mô hình này.

Khi các quan sát có tương quan hoặc dữ liệu không cùng phân phối, công thức \(\sigma/\sqrt n\) có thể không đúng. Ví dụ, 1000 yêu cầu đồng thời chịu cùng một sự cố mạng không mang lượng thông tin độc lập như 1000 yêu cầu trải đều qua nhiều trạng thái hệ thống.

### 10.4. Một giới hạn xác suất đơn giản

Với các giả định của phần trên, **bất đẳng thức Chebyshev** cho:

\[
P(|\overline X_n-\mu|\ge\varepsilon)
\le\frac{\sigma^2}{n\varepsilon^2},
\quad \varepsilon>0.
\]

Chẳng hạn với mô hình cache, \(n=100\), \(\varepsilon=12\) ms:

\[
P(|\overline T_{100}-22|\ge12)
\le\frac{3600}{100\times144}=0.25.
\]

Đây là **cận trên** (không nhất thiết sát thực tế), không phải xác suất thật sự bằng 25%. Nó minh họa cách phương sai và kích thước mẫu cùng quyết định mức chắc chắn có thể đạt được về trung bình mẫu.

### 10.5. Sai lầm “càng thua nhiều thì càng sắp thắng”

Một đồng xu công bằng được tung nhiều lần độc lập. Nếu vừa xuất hiện 10 lần sấp liên tiếp, xác suất lần kế tiếp ra ngửa vẫn là:

\[
P(\text{ngửa ở lần 11}\mid \text{10 lần trước đều sấp})=\frac12.
\]

Luật số lớn không buộc lần tiếp theo phải “bù” bằng kết quả ngửa. Đây là **ngụy biện con bạc** (*gambler's fallacy*): suy từ kết quả trước đến sự “đến hạn” của kết quả mới dù các lần thử độc lập.

Nếu các phép thử **không** độc lập hoặc xác suất thay đổi theo điều kiện, lịch sử có thể cung cấp thông tin; cần mô hình hóa xác suất có điều kiện thay vì mặc định có hay không có sự phụ thuộc.

## 11. Biến Bernoulli, nhị thức và số lần thử đến khi thành công

### 11.1. Bernoulli: chỉ có thành công hoặc thất bại

Một biến Bernoulli với tham số \(p\) nhận:

\[
X=\begin{cases}
1 & \text{với xác suất }p,\\
0 & \text{với xác suất }1-p.
\end{cases}
\]

Kỳ vọng:

\[
E[X]=1\times p+0\times(1-p)=p.
\]

Phương sai:

\[
\operatorname{Var}(X)=p(1-p).
\]

Nếu \(X\) biểu thị một yêu cầu thành công với \(p=0.98\), thì \(E[X]=0.98\). Đây là **tỷ lệ thành công kỳ vọng**, không phải “một yêu cầu thành công 0,98 lần”.

### 11.2. Tổng số lần thành công

Nếu \(X_1,\ldots,X_n\) đều là Bernoulli cùng tham số \(p\), thì tổng \(S=\sum_iX_i\) có kỳ vọng:

\[
E[S]=np.
\]

Nếu chúng còn **độc lập**, \(S\) có phân phối **nhị thức** \(\operatorname{Binomial}(n,p)\):

\[
P(S=k)=\binom nk p^k(1-p)^{n-k},
\quad k=0,1,\ldots,n.
\]

Không cần độc lập để suy ra **kỳ vọng \(np\)**, nhưng cần các giả định phù hợp để dùng công thức xác suất nhị thức.

Ví dụ 100 lần gửi yêu cầu, mỗi lần thành công với xác suất 0.98. Số thành công kỳ vọng là \(98\), nhưng kết quả có thể là 96, 97, 98, 99, 100 hoặc thấp hơn. Việc “kỳ vọng 98” không ràng buộc một lần chạy phải có đúng 98 lần thành công.

### 11.3. Số lần thử lại mạng: phân phối hình học

Giả sử mỗi lần thử gửi yêu cầu có xác suất thành công \(p=0.2\), **không đổi qua các lần thử** và các kết quả **độc lập**. Gọi \(N\) là số lần thử **tính cả lần thành công đầu tiên**.

Khi đó \(N\) có phân phối **hình học**:

\[
P(N=k)=(1-p)^{k-1}p,\qquad k=1,2,3,\ldots
\]

và:

\[
\boxed{E[N]=\frac1p}.
\]

Với \(p=0.2\), ta được:

\[
E[N]=5.
\]

Điều này không có nghĩa yêu cầu **chắc chắn thành công ở lần thứ năm**. Thực tế:

\[
P(N=1)=0.2,\qquad
P(N=5)=0.8^4\times0.2=0.08192.
\]

Ngoài ra:

\[
P(N>5)=0.8^5=0.32768.
\]

Tức là trong mô hình, gần 32,8% trường hợp vẫn **chưa thành công sau năm lần thử**, dù số lần thử kỳ vọng bằng 5. Giá trị **thường gặp nhất** của \(N\) lại là **1**, vì \(P(N=k)\) giảm khi \(k\) tăng.

### 11.4. Giới hạn số lần thử thay đổi bài toán

Nếu dịch vụ chỉ cho phép tối đa \(K=3\) lần thử, thì xác suất thành công ít nhất một lần là:

\[
P(\text{thành công trong 3 lần})=1-(1-p)^3.
\]

Với \(p=0.2\):

\[
1-0.8^3=0.488.
\]

Nghĩa là chỉ khoảng **48,8%** yêu cầu thành công trong ba lần thử. Số lần thực tế đã thực hiện là \(M=\min(N,3)\), có kỳ vọng:

\[
E[M]=1+(1-p)+(1-p)^2=1+0.8+0.64=2.44.
\]

Không được dùng \(E[N]=5\) như kỳ vọng số lần thử **khi có giới hạn ba lần**, vì đó là hai biến ngẫu nhiên khác nhau.

Trong hệ thống mạng thật, lần retry có thể phụ thuộc tải, lỗi trước đó và chính sách backoff; xác suất thành công các lần không chắc độc lập hoặc cố định. Phân phối hình học là **mô hình minh họa có giả định**, không phải chân lý cho mọi cơ chế retry.

## 12. Kỳ vọng trong phân tích thuật toán

### 12.1. “Thời gian chạy kỳ vọng” là kỳ vọng theo nguồn ngẫu nhiên nào?

Khi nói thuật toán chạy trong thời gian kỳ vọng \(O(n\log n)\), phải xác định **điều gì là ngẫu nhiên**:

- **Thuật toán ngẫu nhiên:** Giữ đầu vào cố định, nhưng thuật toán đưa ra lựa chọn ngẫu nhiên nội bộ (ví dụ chọn pivot ngẫu nhiên), nên số phép so sánh thay đổi theo lựa chọn đó.
- **Phân tích trung bình theo phân phối đầu vào:** Thuật toán có thể hoàn toàn xác định, nhưng đầu vào được lấy theo một phân phối xác suất giả định.
- **Mô hình hệ thống:** Thời gian có thể thay đổi theo cache, tải mạng, lịch chạy hoặc tài nguyên, ngay cả với đầu vào giống nhau.

Ba loại kỳ vọng này không mặc nhiên là một. Luôn nêu **biến ngẫu nhiên, miền, phân phối hoặc giả định và đại lượng được đo**.

### 12.2. Quicksort và trường hợp xấu nhất

Một phiên bản **quicksort chọn pivot ngẫu nhiên** có số phép so sánh kỳ vọng \(O(n\log n)\) trong mô hình chuẩn với các khóa phân biệt và pivot được chọn ngẫu nhiên thích hợp.

Tuy vậy, vẫn tồn tại các chuỗi lựa chọn pivot khiến thuật toán cần \(O(n^2)\) phép so sánh. Do đó:

\[
\text{Kỳ vọng }O(n\log n)
\quad\not\Rightarrow\quad
\text{mọi lần chạy đều }O(n\log n).
\]

Phân tích kỳ vọng mô tả trung bình theo **các lựa chọn ngẫu nhiên**, không phủ nhận những trường hợp xấu.

### 12.3. Bảng băm và phân biệt kỳ vọng với khấu hao

Bảng băm thường được mô tả có thời gian tra cứu hoặc cập nhật **kỳ vọng** \(O(1)\) trong mô hình băm phù hợp và khi quản lý hệ số tải hợp lý. Nhưng nếu nhiều khóa rơi vào cùng vị trí và gây xung đột, thời gian một thao tác có thể lớn hơn nhiều; với một số cách giải quyết xung đột, trường hợp xấu có thể là \(O(n)\).

Cần phân biệt:

- **Chi phí kỳ vọng:** lấy trung bình theo phân phối xác suất hoặc các lựa chọn ngẫu nhiên đã nêu.
- **Chi phí trường hợp xấu nhất:** lớn nhất trong các tình huống được xét.
- **Chi phí khấu hao (*amortized*):** phân bổ chi phí trên **một chuỗi thao tác**, có thể không dựa vào xác suất. Ví dụ danh sách động thỉnh thoảng phải sao chép dữ liệu khi tăng dung lượng, nhưng nếu tăng dung lượng theo tỷ lệ cố định thì có thể đạt chi phí thêm phần tử khấu hao \(O(1)\).

**Chi phí khấu hao \(O(1)\) không có nghĩa mỗi thao tác đều \(O(1)\), và không tự đồng nghĩa chi phí kỳ vọng \(O(1)\).** Đó là các loại bảo đảm khác nhau.

### 12.4. Kỳ vọng không phải cam kết về thời hạn

Nếu một công việc có \(E[T]=100\) ms, ta **không thể** suy ra mọi lần chạy đều xong trước 100 ms, hoặc 99% lần chạy xong trước 100 ms. Hệ thống thời gian thực còn quan tâm đến **giới hạn trên** hoặc xác suất trễ thời hạn.

Với thời gian \(T\ge0\) có kỳ vọng hữu hạn, **bất đẳng thức Markov** cho:

\[
P(T\ge a)\le\frac{E[T]}a,\qquad a>0.
\]

Với thời gian cache có \(E[T]=22\) ms:

\[
P(T\ge110\text{ ms})\le\frac{22}{110}=0.2.
\]

Đây chỉ là **cận trên 20%**, không phải xác suất thật bằng 20%. Trong mô hình cache, xác suất thật là 0.1 vì chỉ trường hợp 202 ms vượt 110 ms. Muốn cam kết mạnh hơn, cần biết thêm phân phối, phân vị hoặc các giả định chặt chẽ hơn.

## 13. Ước lượng kỳ vọng từ dữ liệu thực tế

Trong bài tập, ta thường biết sẵn phân phối xác suất. Trong hệ thống đang chạy, ta thường chỉ thu được **mẫu quan sát** và phải ước lượng phân phối, kỳ vọng.

### 13.1. Mẫu có đại diện cho thực tế không?

Giả sử bộ giám sát chỉ ghi các yêu cầu thành công. Trung bình thời gian xử lý từ những bản ghi ấy là:

\[
E[T\mid\text{thành công}],
\]

không nhất thiết là:

\[
E[T\mid\text{mọi yêu cầu đã gửi}].
\]

Nếu những yêu cầu thất bại thường có timeout rất dài, chỉ tính yêu cầu thành công sẽ **đánh giá thấp** trải nghiệm thực tế hoặc bỏ sót một phần phân phối.

Tương tự, nếu chỉ lấy mẫu vào giờ ít tải, trung bình ấy không thể tự động đại diện cho giờ cao điểm. Cần làm rõ:

- **Quần thể** cần mô tả: tất cả yêu cầu, một loại yêu cầu, một nhóm người dùng hay một thời điểm?
- **Cách chọn mẫu:** ngẫu nhiên, chọn theo thời gian hay chỉ chọn các lượt thỏa điều kiện?
- **Đơn vị quan sát:** mỗi yêu cầu, mỗi người dùng, mỗi phiên hay mỗi máy chủ?
- **Trọng số:** một máy ít lưu lượng và một máy nhiều lưu lượng có được xem như hai quan sát bằng nhau không?
- **Độ ổn định:** xác suất hit/miss và độ trễ có thay đổi theo giờ hoặc phiên bản phần mềm không?

### 13.2. Trung bình không thể hiện rủi ro đuôi

Khi đo hiệu năng, hãy cân nhắc cả:

| Chỉ số | Câu hỏi ứng dụng |
|---|---|
| Mean | Tổng thời gian hoặc mức tiêu thụ kỳ vọng là bao nhiêu? |
| Median | Trải nghiệm của ít nhất một nửa yêu cầu nằm ở mức nào? |
| p95/p99 | Những yêu cầu chậm gần phía đuôi có ngưỡng ra sao? |
| \(P(T>a)\) | Bao nhiêu yêu cầu vi phạm mục tiêu thời gian \(a\)? |
| Variance/std | Mức dao động quanh kỳ vọng lớn cỡ nào? |
| Error rate | Tỷ lệ yêu cầu thất bại bao nhiêu? |
| Nhóm có điều kiện | Người dùng ở mạng chậm hay loại truy vấn lớn trải nghiệm ra sao? |

Đối với các hệ thống có SLA, có thể cần tính tỷ lệ yêu cầu đáp ứng deadline từ số quan sát thực tế, đồng thời trình bày khoảng tin cậy hoặc sai số ước lượng khi mẫu hạn chế. Không nên lấy p99 từ một lượng quan sát quá ít rồi coi đó là dự báo chắc chắn.

### 13.3. Kỳ vọng của chi phí khác kỳ vọng thời gian

Khi một yêu cầu có chi phí phụ thuộc phi tuyến vào thời gian, cần phân biệt:

\[
E[c(T)] \quad\text{và}\quad c(E[T]).
\]

Ví dụ quy tắc phạt:

\[
c(T)=
\begin{cases}
0,&T\le100\text{ ms},\\
100,&T>100\text{ ms}.
\end{cases}
\]

Với cache, \(E[c(T)]=0.9(0)+0.1(100)=10\) đơn vị phạt mỗi yêu cầu, nhưng \(c(E[T])=c(22)=0\). Thay **thời gian kỳ vọng** vào một **quy tắc có ngưỡng** sẽ bỏ qua những trường hợp chậm và có thể dẫn đến kết luận sai về chi phí.

## 14. Ví dụ trong mạng, cơ sở dữ liệu và hệ điều hành

### 14.1. Mạng: mất gói và thử lại

Trong mạng, ta có thể đặt biến:

- \(L\): số gói bị mất trong 100 gói.
- \(N\): số lần gửi đến khi nhận xác nhận.
- \(T\): tổng thời gian chờ kể cả các lần retry.

Dù kỳ vọng số gói mất có thể chỉ là 2, điều đó không bảo đảm một phiên truyền ngắn sẽ chỉ mất 2 gói. Nếu các gói mất theo **cụm**, rủi ro mất liên tục và ảnh hưởng đến timeout có thể cao hơn mô hình độc lập. Khi phân tích retry, cần tính **phân phối số lần thử** và **thời gian backoff**, không chỉ nhân kỳ vọng một lượt với số lượt nếu chi phí mỗi lượt thay đổi theo lần thử.

### 14.2. Cơ sở dữ liệu: số hàng trả về không phải con số cố định

Giả sử mỗi bản ghi trong bảng có xác suất \(p\) thỏa một bộ lọc theo mô hình thống kê, với \(n\) bản ghi. Gọi \(I_i=1\) nếu bản ghi \(i\) thỏa điều kiện, ngược lại là 0. Tổng số bản ghi phù hợp:

\[
R=\sum_{i=1}^n I_i,\quad E[R]=\sum_iP(I_i=1).
\]

Nếu mọi hàng có xác suất \(p\), thì \(E[R]=np\) **ngay cả khi các biến chỉ báo không độc lập**. Nhưng số dòng thật của một truy vấn cụ thể có thể khác \(np\); một bộ tối ưu truy vấn còn cần xem cách phân phối dữ liệu và mức tương quan giữa cột dữ liệu để chọn kế hoạch thực thi phù hợp.

Thống kê selectivity và cardinality là **ước lượng từ phân phối dữ liệu**, không phải lời khẳng định mọi lần truy vấn sẽ trả đúng số dòng kỳ vọng.

### 14.3. Hệ điều hành: thời gian chờ CPU

Một tiến trình có thể được cấp CPU gần như ngay lập tức hoặc chờ lâu khi hệ thống bận. Thời gian chờ là biến ngẫu nhiên nếu mô hình tải và chính sách lập lịch có tính bất định.

Giá trị chờ trung bình có ích để đánh giá mức sử dụng tài nguyên, nhưng không chứng minh **độ trễ tối đa** hay **công bằng** cho mọi tiến trình. Khi thiết kế scheduler, phải cân nhắc cả phân phối thời gian chờ, mức ưu tiên, hiện tượng chờ đói (*starvation*) và những trường hợp yêu cầu thời hạn cụ thể.

### 14.4. Trung bình chi phí cho quyết định: rủi ro không biến mất

Hai phương án có thể cho **lợi ích kỳ vọng như nhau** nhưng một phương án có biến động rất lớn. Lựa chọn hợp lý có thể còn phụ thuộc ngân sách, rủi ro mất mát, giới hạn thời hạn và sở thích của người ra quyết định.

Ví dụ một người chơi chỉ quan tâm tới **kỳ vọng tiền** có thể đánh giá theo \(E[X]\). Nhưng một dịch vụ có vốn hạn chế và nguy cơ phá sản sẽ quan tâm đến **xác suất bị thâm hụt quá mức**, không chỉ lợi nhuận kỳ vọng. Kỳ vọng là một chỉ số quyết định quan trọng, nhưng không tự tổng hợp mọi yêu cầu.

## 15. Minh họa bằng Python: tính kỳ vọng và mô phỏng kết quả

Mô phỏng giúp quan sát sự khác biệt giữa **phân phối lý thuyết**, **một lần thử** và **trung bình nhiều lần thử**. Nó không thay thế chứng minh xác suất, nhưng có ích để hiểu trực giác và phát hiện sai sót trong mô hình.

### 15.1. Tính kỳ vọng trực tiếp từ phân phối

~~~python
# Thời gian cache với hai giá trị có thể xảy ra.
values_ms = [2, 202]
probabilities = [0.9, 0.1]

expected_ms = sum(
    x * p for x, p in zip(values_ms, probabilities)
)

variance_ms2 = sum(
    p * (x - expected_ms) ** 2
    for x, p in zip(values_ms, probabilities)
)

print(expected_ms)   # 22.0
print(variance_ms2)  # 3600.0
~~~

Điều kiện để diễn giải bảng như một **phân phối xác suất hợp lệ** là các trọng số không âm và tổng bằng 1. Khi tạo hàm tổng quát, còn phải xác minh số lượng giá trị và xác suất khớp nhau, dữ liệu hữu hạn, cùng đơn vị, và không tự làm tròn kết quả tính nếu chưa có quy tắc.

### 15.2. Mô phỏng nhiều yêu cầu độc lập

~~~python
import random
import statistics

rng = random.Random(2026)

def simulated_latency_ms() -> int:
    return 2 if rng.random() < 0.9 else 202

for n in (1, 10, 100, 10_000):
    observations = [
        simulated_latency_ms()
        for _ in range(n)
    ]
    sample_mean = statistics.mean(observations)
    observed_slow_rate = sum(x > 100 for x in observations) / n

    print(
        f"n={n:5d}, "
        f"mean={sample_mean:8.3f} ms, "
        f"slow_rate={observed_slow_rate:.3f}"
    )

print("Theoretical expectation: 22 ms")
print("Theoretical slow rate: 0.1")
~~~

Chương trình không cố định các giá trị trung bình mẫu ở 22 ms. Với \(n=1\), trung bình mẫu chỉ là **2 hoặc 202**. Khi tăng \(n\), trung bình mẫu **thường ổn định hơn** quanh 22 ms nếu các giả định độc lập, cùng phân phối là phù hợp.

`random.Random(2026)` đặt **seed** để chuỗi giả ngẫu nhiên có thể tái tạo trong môi trường thích hợp; seed không làm kết quả trở thành một định lý hoặc chứng minh kết quả cụ thể sẽ xảy ra ngoài thực tế. Công cụ giả ngẫu nhiên này cũng **không dùng cho mục đích bảo mật**, như khóa, token hay bốc thăm có yêu cầu chống dự đoán.

### 15.3. Trung bình mẫu có thể trông rất khác kỳ vọng

Với 10 yêu cầu:

- Nếu không có miss, cả 10 giá trị là 2 ms, trung bình mẫu 2 ms.
- Nếu có đúng một miss, trung bình mẫu 22 ms.
- Nếu có hai miss, trung bình mẫu 42 ms.

Khi xác suất miss là 0.1 và các lần độc lập, xác suất **có đúng một miss**:

\[
P(K=1)=\binom{10}{1}(0.1)(0.9)^9\approx0.3874.
\]

Như vậy một nhóm 10 yêu cầu có trung bình bằng 22 ms chỉ trong khoảng **38,7%** trường hợp; ngay cả khi kỳ vọng lý thuyết bằng đúng 22 ms. Những nhóm có trung bình 2 ms hoặc 42 ms vẫn hoàn toàn phù hợp mô hình.

### 15.4. Dùng giả định để dự đoán, dùng dữ liệu để kiểm chứng

Một quy trình thực hành là:

1. Xác định biến cần đo, đơn vị và tập kết quả có thể xảy ra.
2. Mô tả hoặc ước lượng xác suất từng kết quả.
3. Tính kỳ vọng, độ lệch chuẩn và các xác suất vượt ngưỡng quan trọng.
4. Mô phỏng khi muốn hiểu phân phối của **tổng**, **trung bình mẫu** hoặc **một quy trình nhiều bước**.
5. So sánh với dữ liệu quan sát thực tế; nếu sai lệch lớn, kiểm tra **giả định** về độc lập, tính ổn định và chọn mẫu.
6. Đưa ra quyết định dựa trên chỉ số phù hợp: mean, p99, tỷ lệ vi phạm deadline, chi phí kỳ vọng hoặc giới hạn rủi ro.

## 16. Những lỗi diễn giải thường gặp

| Hiểu nhầm | Vì sao sai | Cách diễn giải đúng |
|---|---|---|
| “Kỳ vọng của xúc xắc là 3,5 nên sẽ tung được 3,5.” | Xúc xắc chỉ có kết quả nguyên 1–6. | 3,5 là trung bình có trọng số của phân phối. |
| “Kỳ vọng mất 2 gói nên chắc chắn mất đúng 2 gói.” | Số gói mất là biến ngẫu nhiên; kỳ vọng không cố định từng lần. | Có thể mất 0, 1, 2 hoặc nhiều gói. |
| “Xử lý trung bình 22 ms nghĩa là đa số mất 22 ms.” | Phân phối có thể lệch mạnh. | Cần xem xác suất từng giá trị, trung vị và đuôi. |
| “Luật số lớn làm kết quả lần tới gần trung bình hơn.” | Luật nói về trung bình của nhiều lần, không phải một kết quả tiếp theo. | Một lần thử độc lập vẫn có cùng phân phối. |
| “Mười lần sấp thì lần tiếp theo phải ngửa.” | Nhầm độc lập với cơ chế bù trừ. | Nếu xu công bằng và độc lập, lần tới ngửa với xác suất 1/2. |
| “Muốn cộng kỳ vọng phải có độc lập.” | Tính tuyến tính của kỳ vọng không cần độc lập. | \(E[X+Y]=E[X]+E[Y]\) khi kỳ vọng hữu hạn. |
| “Có thể nhân hai kỳ vọng cho mọi biến.” | \(E[XY]\ne E[X]E[Y]\) nói chung. | Cần điều kiện phù hợp, ví dụ độc lập. |
| “Kỳ vọng chi phí phạt là chi phí phạt tại thời gian kỳ vọng.” | Phạt có thể là hàm phi tuyến hoặc có ngưỡng. | Tính \(E[c(T)]\) từ phân phối \(T\). |
| “Cùng kỳ vọng nghĩa là hai hệ thống tương đương.” | Phương sai và rủi ro đuôi có thể rất khác nhau. | So sánh thêm p95/p99, tỷ lệ lỗi, xác suất vượt ngưỡng. |
| “Thuật toán kỳ vọng \(O(n\log n)\) thì mọi lượt đều chạy nhanh như vậy.” | Kỳ vọng không loại bỏ trường hợp xấu. | Phân biệt expected, worst-case và amortized. |
| “Thống kê trên lượt thành công cho biết mọi lượt.” | Mẫu có thể bị chọn lệch. | Xác định đúng quần thể và cách lấy mẫu. |
| “Giới hạn retry ba lần vẫn có kỳ vọng số lần thử là 1/p.” | Giới hạn làm đổi biến đếm số lần thử. | Tính kỳ vọng cho quy trình **có giới hạn**. |

## 17. Bài luyện tập có lời giải định hướng

### Bài 1 — Hai lần tung xu

Tung một đồng xu công bằng **hai lần độc lập**; \(X\) là số mặt ngửa.

**Yêu cầu:** Lập phân phối của \(X\), tính \(E[X]\) và \(P(X=1)\).

**Lời giải:** Không gian mẫu có \(NN,NS,SN,SS\), mỗi kết quả xác suất \(1/4\). Do đó \(P(X=0)=1/4\), \(P(X=1)=1/2\), \(P(X=2)=1/4\), \(E[X]=1\) và \(P(X=1)=1/2\). Kỳ vọng 1 không bảo đảm hai lần tung sẽ có đúng một mặt ngửa.

### Bài 2 — Xúc xắc và giá trị không thể xuất hiện

Tung xúc xắc công bằng sáu mặt, \(Y\) là số chấm.

**Yêu cầu:** Tính \(E[Y]\) và \(P(Y>E[Y])\). Giá trị kỳ vọng có thể xuất hiện trong một lần tung không?

**Lời giải:**

\[
E[Y]=\frac{1+2+3+4+5+6}{6}=3.5,
\qquad
P(Y>3.5)=P(Y\in\{4,5,6\})=\frac12.
\]

Không có mặt xúc xắc 3,5 chấm.

### Bài 3 — Trò chơi có kỳ vọng âm

Người chơi trả **5 đơn vị**; với xác suất \(1/4\) được nhận **12**, còn lại không nhận gì. \(G\) là lãi ròng.

**Yêu cầu:** Lập phân phối, tính kỳ vọng và xác suất lãi.

**Lời giải:** \(G=7\) với xác suất \(1/4\), \(G=-5\) với xác suất \(3/4\).

\[
E[G]=7(0.25)+(-5)(0.75)=1.75-3.75=-2.
\]

Xác suất lãi là \(25\%\). Không có lượt chơi nào lỗ đúng 2 đơn vị: đó chỉ là kỳ vọng lãi ròng.

### Bài 4 — Cache với tỷ lệ miss giảm

Dịch vụ cache có thời gian hit 2 ms và miss 202 ms. Sau cải tiến, xác suất miss còn **2%**.

**Yêu cầu:** Tính kỳ vọng thời gian, xác suất vượt 100 ms, trung vị và p99 lý thuyết.

**Lời giải:**

\[
E[T]=0.98(2)+0.02(202)=6\text{ ms}.
\]

\(P(T>100)=0.02\); trung vị 2 ms. Với \(F_T(2)=0.98<0.99\), p99 theo định nghĩa \(q_p=\inf\{t:F_T(t)\ge p\}\) là **202 ms**. Kỳ vọng giảm mạnh từ 22 xuống 6 ms, nhưng p99 vẫn ở mức cao do còn 2% lượt miss.

### Bài 5 — Gói tin mất độc lập và mất theo đợt

Gửi 50 gói tin. Mỗi gói có xác suất bị mất bằng 0.02.

**Yêu cầu:** Tính số gói mất kỳ vọng. Có thể tính \(P(\text{không mất gói nào})=0.98^{50}\) mà không biết thêm giả định không?

**Lời giải:** Dùng biến chỉ báo, \(E[L]=50(0.02)=1\), **không cần độc lập**. Công thức \(0.98^{50}\approx0.364\) chỉ đúng nếu 50 biến cố mất gói **độc lập** và mỗi gói có xác suất mất 0.02. Khi mất theo đợt, xác suất không mất gói nào có thể khác dù kỳ vọng số gói mất vẫn là 1.

### Bài 6 — Thời gian trung bình và chi phí phạt

Một yêu cầu có thời gian 2 ms với xác suất 0.9 và 202 ms với xác suất 0.1. Hệ thống phạt 100 đơn vị nếu thời gian lớn hơn 100 ms, phạt 0 nếu không.

**Yêu cầu:** Tính chi phí phạt kỳ vọng. Vì sao không thay thời gian bằng \(E[T]=22\) vào công thức phạt?

**Lời giải:** Chi phí phạt kỳ vọng \(E[c(T)]=0.9(0)+0.1(100)=10\) đơn vị. Nếu chỉ xét \(c(22)\), ta được 0, sai vì bỏ qua 10% yêu cầu chậm. Phép tính chi phí là hàm có ngưỡng nên không thể chuyển kỳ vọng qua phép biến đổi này.

### Bài 7 — Thử lại đến khi thành công

Mỗi lần gửi có xác suất thành công 0.25, độc lập và không đổi qua các lần. Gọi \(N\) là số lần thử đến khi thành công.

**Yêu cầu:** Tính \(E[N]\), \(P(N>3)\) và xác suất thành công trong nhiều nhất ba lần.

**Lời giải:**

\[
E[N]=\frac1{0.25}=4,
\]

\[
P(N>3)=0.75^3=0.421875,
\]

\[
P(N\le3)=1-0.75^3=0.578125.
\]

Kỳ vọng 4 không nghĩa lượt thứ tư chắc chắn thành công; hơn 42% trường hợp chưa thành công sau ba lần thử.

### Bài 8 — Phụ thuộc và phương sai

Gọi \(X\) là biến Bernoulli với \(P(X=1)=P(X=0)=0.5\), đặt \(Y=X\).

**Yêu cầu:** Tính \(E[X+Y]\), \(\operatorname{Var}(X+Y)\). So sánh với trường hợp \(X\) và \(Y\) độc lập nhưng cùng phân phối Bernoulli(0.5).

**Lời giải:** \(E[X]=E[Y]=0.5\), nên \(E[X+Y]=1\) ở cả hai trường hợp. Khi \(Y=X\):

\[
X+Y=2X,\qquad
\operatorname{Var}(X+Y)=4(0.25)=1.
\]

Khi độc lập, \(\operatorname{Var}(X+Y)=0.25+0.25=0.5\). **Cùng kỳ vọng tổng nhưng phương sai khác**.

### Bài 9 — Trung bình của một nhóm 10 yêu cầu

Mô hình cache có xác suất miss 0.1 độc lập qua từng yêu cầu, thời gian hit 2 ms, miss 202 ms.

**Yêu cầu:** Tính xác suất trung bình mẫu của 10 yêu cầu bằng **2 ms** và bằng **22 ms**.

**Lời giải:** Trung bình bằng 2 ms khi không miss lần nào:

\[
P(\overline T_{10}=2)=0.9^{10}\approx0.3487.
\]

Trung bình bằng 22 ms khi có **đúng một miss**:

\[
P(\overline T_{10}=22)
=\binom{10}{1}(0.1)(0.9)^9
\approx0.3874.
\]

Hai con số này minh họa rằng \(E[\overline T_{10}]=22\) không có nghĩa hầu hết các nhóm 10 yêu cầu đều có trung bình đúng 22 ms.

### Bài 10 — Luật số lớn và kết quả tiếp theo

Một người tung đồng xu công bằng độc lập 100 lần; 70 lần sấp, 30 lần ngửa.

**Yêu cầu:** Xác suất lần 101 ra ngửa là bao nhiêu? Có nên khẳng định 100 lần tiếp theo “bắt buộc” ngửa nhiều hơn để tỷ lệ tiến gần 50% không?

**Lời giải:** Xác suất ngửa ở lần 101 vẫn **0.5**, vì các lần tung độc lập. Không có cơ chế bắt buộc các lần tiếp theo phải bù. Luật số lớn nói tỷ lệ dài hạn tiến gần xác suất thật khi số lần thử tăng dưới các giả định phù hợp; nó không áp đặt kết quả của một đoạn hữu hạn tiếp theo.

### Bài 11 — Phân tích hiệu năng thuật toán

Một thuật toán có thời gian chạy kỳ vọng \(O(n\log n)\) nhưng trường hợp xấu nhất \(O(n^2)\).

**Yêu cầu:** Có thể bảo đảm mọi đầu vào và mọi lần chạy đều hoàn tất trong thời gian tỷ lệ với \(n\log n\) không? Cần báo cáo thêm gì nếu hệ thống có deadline?

**Lời giải:** Không. Cần nói rõ kỳ vọng lấy theo phân phối nào và các trường hợp xấu có thể xảy ra ra sao. Với deadline phải xem thêm **worst-case, phân phối thời gian thực, p99 hoặc xác suất vượt thời hạn**, tùy yêu cầu hệ thống. Không suy bảo đảm tuyệt đối từ kỳ vọng.

## 18. Checklist trước khi sử dụng giá trị kỳ vọng

Trước khi nói “trung bình sẽ là …”, hãy tự hỏi:

- [ ] **Biến ngẫu nhiên là gì?** Thời gian, số lỗi, số lần thử, chi phí hay chỉ số khác?
- [ ] **Đơn vị và miền giá trị là gì?** Có bao gồm 0, số âm, vô cực hoặc dữ liệu thiếu không?
- [ ] **Phân phối lấy từ đâu?** Mô hình lý thuyết, đo đạc hay giả định?
- [ ] **Kỳ vọng có tồn tại và hữu hạn không?** Có rủi ro đuôi dài hoặc các giá trị quá lớn không?
- [ ] **Đang nói về một kết quả hay trung bình nhiều kết quả?** Hai đại lượng trả lời câu hỏi khác nhau.
- [ ] **Các lần thử có độc lập, cùng phân phối không?** Điều kiện này ảnh hưởng những công thức nào?
- [ ] **Trung bình có đủ để ra quyết định không?** Có cần phương sai, phân vị, xác suất vi phạm ngưỡng?
- [ ] **Chỉ số có được đo trên đúng quần thể không?** Có thiếu lỗi, thiếu phiên tải cao hoặc chọn mẫu lệch không?
- [ ] **Chi phí là hàm phi tuyến hay có ngưỡng không?** Có đang nhầm \(E[g(X)]\) với \(g(E[X])\)?
- [ ] **Các tuyên bố bảo đảm được diễn đạt đúng không?** Đừng biến “kỳ vọng” thành “chắc chắn”, “mỗi lần” hoặc “trong mọi trường hợp”.

**Ý chính cần giữ:** kỳ vọng là một con số mô tả **trung tâm theo xác suất** của biến ngẫu nhiên. Nó rất hữu ích để cộng các đóng góp, lập kế hoạch và phân tích chi phí trung bình, nhưng **không nói trước từng kết quả**. Muốn đánh giá tính ổn định, rủi ro đuôi, xác suất thất bại hoặc deadline, phải dùng thêm thông tin về **phân phối và điều kiện của bài toán**. Đó là cách liên kết toán xác suất với tư duy tính toán và thiết kế hệ thống đáng tin cậy.
