# Bài toán thuê hay mua và đánh đổi chờ đợi với cam kết

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Phân tích trực tuyến**. Nhiều quyết định thuật toán phải được đưa ra khi chưa biết toàn bộ dữ liệu tương lai. Một hệ thống có thể chọn thuê tài nguyên theo từng đơn vị thời gian hoặc mua trước một quyền sử dụng dài hạn; một bộ nhớ đệm có thể giữ dữ liệu hay loại bỏ nó; một dịch vụ có thể trả chi phí nhỏ lặp lại hoặc cam kết một khoản lớn ngay từ đầu. Điểm chung là quyết định hiện tại ảnh hưởng đến chi phí tương lai, trong khi thời điểm kết thúc hoặc nhu cầu tương lai chưa được biết.

Bài toán thuê hay mua (*ski-rental problem*) là mô hình chuẩn để nghiên cứu sự đánh đổi này. Ta có thể thuê với giá thấp cho mỗi ngày hoặc mua với giá cao một lần. Nếu biết trước thời gian sử dụng, quyết định tối ưu rất đơn giản. Nhưng trong môi trường trực tuyến, thuật toán phải quyết định khi chưa biết người dùng sẽ còn cần dịch vụ bao lâu.

Bài học xây dựng chiến lược ngưỡng, phân tích tỷ lệ cạnh tranh, chứng minh giới hạn của mọi chiến lược xác định và giới thiệu lợi ích của ngẫu nhiên hóa. Mô hình cũng giúp phân tích việc chờ thêm thông tin trước khi đưa ra một cam kết khó đảo ngược.

## 1. Mô hình bài toán thuê hay mua

Giả sử một người cần sử dụng một thiết bị hoặc dịch vụ trong một khoảng thời gian T, nhưng T chưa được biết trước.

Có hai lựa chọn:

- **Thuê:** trả r đơn vị chi phí cho mỗi đơn vị thời gian sử dụng.
- **Mua:** trả một lần B đơn vị chi phí để có quyền sử dụng trong phần thời gian còn lại.

Giả định cơ bản:

1. B > 0 và r > 0.
2. Thuê có thể bắt đầu ngay, không cần đặt cọc hoặc phí khởi tạo.
3. Mua là quyết định không thể hoàn tác và cho phép sử dụng không mất thêm tiền trong khoảng thời gian đang xét.
4. Không có giá trị bán lại hoặc chi phí bảo trì.
5. Nhu cầu kết thúc tại thời điểm T, nhưng thuật toán không biết T khi bắt đầu.
6. Thuê và mua cung cấp cùng một mức dịch vụ.

Các giả định làm mô hình rõ ràng. Khi áp dụng vào hợp đồng thực tế, cần bổ sung thuế, phí hủy, chiết khấu, thời hạn tối thiểu và giá trị còn lại.

### 1.1. Trường hợp chuẩn

Để đơn giản, trước hết đặt r = 1, tức thuê tốn một đơn vị chi phí mỗi ngày. Mua tốn B.

Nếu biết trước T:

- Khi T < B, thuê toàn bộ thời gian tốn T, rẻ hơn mua.
- Khi T > B, mua ngay tốn B, rẻ hơn thuê.
- Khi T = B, hai lựa chọn có cùng chi phí.

Thuật toán biết trước tương lai (*offline optimum*) có chi phí:

\[
\boxed{\operatorname{OPT}(T)=\min(T,B)}
\]

Nếu dùng giá thuê tổng quát r:

\[
\boxed{\operatorname{OPT}(T)=\min(rT,B)}
\]

Đây là mốc so sánh cho mọi thuật toán trực tuyến.

### 1.2. Vì sao quyết định khó?

Tại thời điểm bắt đầu, thuật toán không biết liệu T sẽ rất ngắn hay rất dài.

- Mua ngay: nếu nhu cầu kết thúc sớm, khoản B bị lãng phí.
- Thuê mãi: nếu nhu cầu kéo dài, tổng tiền thuê vượt xa giá mua.
- Chờ một thời gian rồi mua: giảm rủi ro mua quá sớm, nhưng vẫn có thể đã trả tiền thuê đáng kể.

Không có một lựa chọn cố định luôn tối ưu cho mọi T. Thuật toán cần một quy tắc quyết định cân bằng chi phí của việc chờ và chi phí của cam kết.

### 1.3. Thông tin trực tuyến và quyết định không thể đảo ngược

Thuật toán quan sát rằng nhu cầu vẫn còn tại các thời điểm đã trôi qua. Nó không được nhìn thấy tương lai. Việc chưa nhận thông báo kết thúc không có nghĩa là biết nhu cầu sẽ còn bao lâu.

Mỗi quyết định thuê thêm một khoảng thời gian làm tăng chi phí đã trả. Quyết định mua biến các khoản thuê trong tương lai thành chi phí chìm có thể tránh được, nhưng yêu cầu trả B ngay lập tức.

Đây là một ví dụ của bài toán trực tuyến: đầu vào hoặc sự kiện đến dần, và thuật toán phải hành động trước khi biết toàn bộ chuỗi sự kiện.

## 2. Chi phí của một chiến lược trực tuyến

Một chiến lược xác định có thể được mô tả bằng thời điểm τ mà nó quyết định mua.

- Nếu nhu cầu kết thúc không muộn hơn τ, thuật toán chỉ thuê.
- Nếu nhu cầu vẫn còn sau τ, thuật toán mua tại τ.
- Sau khi mua, không trả thêm tiền thuê trong mô hình cơ bản.

Với giá thuê r mỗi đơn vị thời gian, chi phí của chiến lược mua tại τ khi thời gian sử dụng thực tế là T:

\[
C_\tau(T)=
\begin{cases}
    rT, & T\leq\tau,\\
    r\tau+B, & T>\tau.
\end{cases}
\]

Nếu nhu cầu kết thúc đúng tại T = τ, quy ước kết thúc trước thao tác mua; thuật toán chỉ mua khi nhu cầu vẫn còn sau τ. Quy ước biên này làm rõ rằng tại T = τ, chi phí là rτ và bằng chi phí offline khi τ = B/r.

### 2.1. Tỷ lệ cạnh tranh

Tỷ lệ cạnh tranh (*competitive ratio*) so sánh chi phí của thuật toán trực tuyến với chi phí tối ưu khi biết trước T:

\[
R_\tau(T)=\frac{C_\tau(T)}{\operatorname{OPT}(T)}
\]

Với một chiến lược xác định, tỷ lệ cạnh tranh worst-case là:

\[
\operatorname{CR}(\tau)
=\sup_{T>0}R_\tau(T)
\]

Tỷ lệ càng gần 1 thì thuật toán càng gần tối ưu offline trên mọi thời lượng. Tỷ lệ 2 có nghĩa là với mọi T, chi phí trực tuyến không vượt quá hai lần chi phí tối ưu.

Tỷ lệ cạnh tranh đo chất lượng trong trường hợp bất lợi nhất. Nó không phải chi phí trung bình trên một phân bố T cụ thể.

### 2.2. Hai cách đánh giá khác nhau

Một chiến lược có thể có chi phí kỳ vọng thấp trên workload thường gặp nhưng tỷ lệ cạnh tranh worst-case cao. Ngược lại, một chiến lược có tỷ lệ cạnh tranh tốt có thể không phải lựa chọn rẻ nhất trên phân bố nhu cầu cụ thể.

Cần xác định mục tiêu:
- Muốn bảo đảm không có đầu vào nào khiến chi phí vượt quá một hệ số nhất định: dùng competitive analysis.
- Biết hoặc giả định phân bố thời lượng: có thể tối thiểu hóa chi phí kỳ vọng theo phân bố đó.
- Có dự báo nhưng không chắc chắn: có thể kết hợp dự báo với một cơ chế bảo vệ worst-case.

Không nên gọi một chiến lược “tối ưu” nếu chưa nêu tiêu chí tối ưu.

## 3. Chiến lược ngưỡng: thuê đến khi tiền thuê bằng giá mua

Ý tưởng tự nhiên là thuê trong khi tổng tiền thuê còn thấp hơn B. Khi tiền thuê tích lũy đạt mức giá mua, ta mua.

Ngưỡng thời gian là:

\[
\boxed{\tau^*=\frac Br}
\]

Với r = 1, ngưỡng là B đơn vị thời gian.

Thuật toán:

~~~text
RENT-OR-BUY(B, r):
    threshold = B / r
    rented_time = 0

    while service_is_needed:
        if rented_time < threshold:
            rent for the next time unit
            rented_time += one time unit
        else:
            buy
            continue using the service

    stop
~~~

Trong mô hình thời gian liên tục, thuật toán thuê đến τ* rồi mua nếu nhu cầu vẫn còn. Trong mô hình theo ngày, cần xác định quy tắc làm tròn ngưỡng và thời điểm mua, như phần biến thể rời rạc ở sau.

### 3.1. Phân tích khi nhu cầu kết thúc sớm

Nếu T ≤ τ*, thuật toán chưa mua. Chi phí:

\[
C(T)=rT
\]

Vì \(rT\leq B\), offline cũng chọn thuê:

\[
\operatorname{OPT}(T)=rT
\]

Do đó:

\[
R(T)=1
\]

Thuật toán hoàn toàn tối ưu trong trường hợp nhu cầu kết thúc trước ngưỡng.

### 3.2. Phân tích khi nhu cầu kéo dài

Nếu T > τ*, thuật toán đã thuê trong τ* đơn vị thời gian và sau đó mua:

\[
C(T)=r\tau^*+B
\]

Thay \(\tau^*=B/r\):

\[
C(T)=r\frac Br+B=2B
\]

Vì T > τ*, chi phí mua ngay của offline không lớn hơn tiền thuê toàn bộ:

\[
\operatorname{OPT}(T)=B
\]

Suy ra:

\[
R(T)=\frac{2B}{B}=2
\]

### 3.3. Bảo đảm cạnh tranh

Kết hợp hai trường hợp:

\[
\boxed{C(T)\leq2\operatorname{OPT}(T)\quad\forall T>0}
\]

Chiến lược thuê đến khi tiền thuê bằng giá mua có competitive ratio không quá 2.

Điều này không nói rằng nó luôn trả gấp đôi. Nếu T ≤ τ*, tỷ lệ bằng 1. Tỷ lệ 2 chỉ xuất hiện ở các thời lượng đủ dài để thuật toán đã thuê đến ngưỡng rồi còn phải trả giá mua.

## 4. Ví dụ số cho chiến lược ngưỡng

Giả sử giá thuê r = 10 đơn vị tiền mỗi ngày và giá mua B = 300.

Ngưỡng:

\[
\tau^*=\frac{300}{10}=30\text{ ngày}
\]

### 4.1. Nhu cầu kéo dài 12 ngày

Thuê 12 ngày:

\[
C=10\cdot12=120
\]

Offline cũng thuê vì 120 < 300:

\[
\operatorname{OPT}=120
\]

Tỷ lệ cạnh tranh bằng 1.

### 4.2. Nhu cầu kéo dài đúng 30 ngày

Thuê 30 ngày tốn:

\[
C=10\cdot30=300
\]

Offline có thể thuê hoặc mua, đều tốn 300. Tỷ lệ bằng 1.

Nếu quy tắc triển khai mua ngay tại mốc 30 ngày, cần thống nhất liệu khoản thuê của ngày thứ 30 đã được tính hay chưa. Mô hình liên tục tránh sự mơ hồ bằng cách quy định chính xác thời điểm chuyển đổi.

### 4.3. Nhu cầu kéo dài 45 ngày

Thuê 30 ngày, sau đó mua:

\[
C=10\cdot30+300=600
\]

Offline mua ngay:

\[
\operatorname{OPT}=300
\]

Tỷ lệ bằng 2.

### 4.4. Nhu cầu kéo dài rất lâu

Dù T là 100 ngày, 1.000 ngày hay lâu hơn, thuật toán chỉ trả:

\[
C=300+300=600
\]

Sau khi mua, thời lượng sử dụng tăng thêm không làm tăng chi phí trong mô hình cơ bản. Tỷ lệ vẫn bằng 2.

### 4.5. Bảng tổng hợp

| Thời lượng T | Quyết định trực tuyến | Chi phí trực tuyến | OPT | Tỷ lệ |
|---:|---|---:|---:|---:|
| 5 ngày | Thuê | 50 | 50 | 1 |
| 12 ngày | Thuê | 120 | 120 | 1 |
| 29 ngày | Thuê | 290 | 290 | 1 |
| 30 ngày | Thuê đến ngưỡng | 300 | 300 | 1 |
| 45 ngày | Thuê 30 ngày, mua | 600 | 300 | 2 |
| 100 ngày | Thuê 30 ngày, mua | 600 | 300 | 2 |

Điểm quan trọng là chiến lược không cần dự đoán chính xác T. Nó chỉ dùng chi phí đã tích lũy và một ngưỡng được xác định từ B, r.

## 5. Chứng minh rằng mọi chiến lược xác định đều có giới hạn 2

Ta đã xây dựng một chiến lược có tỷ lệ không quá 2. Để biết có thể làm tốt hơn bằng một chiến lược xác định khác hay không, cần chứng minh cận dưới.

Xét một thuật toán xác định bất kỳ. Nếu thuật toán không bao giờ mua, đối thủ có thể kéo dài nhu cầu tùy ý. Khi đó chi phí thuê tăng không giới hạn trong khi OPT = B, nên tỷ lệ cạnh tranh không bị chặn.

Vì vậy, thuật toán phải có một thời điểm mua hữu hạn τ.

Đặt ngưỡng hòa vốn:

\[
\tau^*=\frac Br
\]

Ta xét hai trường hợp.

### 5.1. Thuật toán mua trước ngưỡng

Nếu \(\tau<\tau^*\), hãy xét một thời lượng T lớn hơn τ một lượng rất nhỏ ε:

\[
T=\tau+\varepsilon<\tau^*
\]

Thuật toán đã mua nên chi phí là:

\[
C=r\tau+B
\]

Nhưng vì T < τ*, offline chỉ thuê:

\[
\operatorname{OPT}=r(\tau+\varepsilon)
\]

Tỷ lệ:

\[
R=
\frac{r\tau+B}{r(\tau+\varepsilon)}
\]

Khi ε tiến về 0:

\[
R\longrightarrow
\frac{r\tau+B}{r\tau}
=1+\frac{B}{r\tau}
\]

Vì \(\tau< B/r\), nên:

\[
1+\frac{B}{r\tau}>2
\]

Do đó, chiến lược mua trước ngưỡng có thể bị một thời lượng kết thúc ngay sau thời điểm mua làm cho tỷ lệ vượt 2.

### 5.2. Thuật toán chờ đến hoặc sau ngưỡng

Nếu \(\tau\geq\tau^*\), hãy xét thời lượng T lớn hơn τ một lượng nhỏ. Thuật toán đã thuê τ đơn vị thời gian rồi mua:

\[
C=r\tau+B
\]

Offline mua ngay vì T > τ ≥ τ*:

\[
\operatorname{OPT}=B
\]

Do đó:

\[
R=\frac{r\tau+B}{B}
=1+\frac{r\tau}{B}\geq2
\]

### 5.3. Kết luận cận dưới

Mọi chiến lược xác định đều có thể bị một thời lượng T khiến tỷ lệ cạnh tranh ít nhất 2, hoặc có tỷ lệ không bị chặn nếu không mua.

Kết hợp với chiến lược ngưỡng đạt tỷ lệ không quá 2:

\[
\boxed{\operatorname{CR}_{\mathrm{det}}^*=2}
\]

Vì vậy, 2 là competitive ratio tối ưu của bài toán thuê hay mua trong mô hình liên tục cơ bản đối với thuật toán xác định.

Lập luận dùng đối thủ chọn thời lượng sau khi biết chiến lược xác định. Nó không có nghĩa đối thủ nhìn thấy ngẫu nhiên riêng tư của một thuật toán ngẫu nhiên; trường hợp đó cần mô hình phân tích khác.

## 6. Ngẫu nhiên hóa: không mua tại một ngưỡng cố định

Chiến lược xác định luôn mua tại cùng một thời điểm τ*. Một đối thủ biết chiến lược có thể chọn T ngay sau thời điểm mua, khiến thuật toán vừa trả tiền thuê vừa trả tiền mua.

Ngẫu nhiên hóa làm thời điểm mua thay đổi giữa các lần chạy. Đối thủ không biết kết quả ngẫu nhiên cụ thể khi chọn thời lượng T trong mô hình đối thủ mù với ngẫu nhiên (*oblivious adversary*).

Ta xét mô hình thời gian liên tục và chọn thời điểm mua X theo phân bố:

\[
f(x)=\frac{e^{x/\tau^*}}{\tau^*(e-1)},
\qquad 0\leq x\leq\tau^*
\]

Mật độ bằng 0 ngoài đoạn này. Hàm phân phối tích lũy:

\[
F(x)=\frac{e^{x/\tau^*}-1}{e-1}
\quad (0\leq x\leq\tau^*)
\]

Thuật toán:
- Chọn ngẫu nhiên X theo phân bố trên.
- Thuê cho đến X nếu nhu cầu vẫn còn.
- Nếu nhu cầu còn tại X, mua.
- Nếu nhu cầu kết thúc trước X, chỉ trả tiền thuê đến thời điểm kết thúc.

### 6.1. Chi phí kỳ vọng khi T không vượt ngưỡng

Với T ≤ τ*, có hai khả năng:

- X < T: thuật toán thuê X đơn vị thời gian rồi mua, chi phí rX+B.
- X ≥ T: nhu cầu kết thúc trước khi mua, chi phí rT.

Do đó:

\[
\mathbb E[C(T)]
=\int_0^T(rx+B)f(x)\,dx
+rT(1-F(T))
\]

Thay mật độ f và hàm phân phối F vào, hoặc lấy đạo hàm theo T, ta có:

\[
\frac{d}{dT}\mathbb E[C(T)]
=Bf(T)+r(1-F(T))
\]

Vì B = rτ*,:

\[
Bf(T)
=\frac{r e^{T/\tau^*}}{e-1}
\]

và:

\[
r(1-F(T))
=\frac{r(e-e^{T/\tau^*})}{e-1}
\]

Cộng hai biểu thức:

\[
\frac{d}{dT}\mathbb E[C(T)]
=\frac{re}{e-1}
\]

Chi phí kỳ vọng bằng 0 tại T = 0, nên:

\[
\boxed{
\mathbb E[C(T)]=\frac{e}{e-1}rT
\quad\text{khi }T\leq\tau^*
}
\]

Offline thuê với chi phí rT, vì vậy tỷ lệ kỳ vọng là e/(e−1).

### 6.2. Chi phí kỳ vọng khi T lớn hơn ngưỡng

Nếu T ≥ τ*, mọi thời điểm mua X đều không lớn hơn T. Thuật toán chắc chắn mua trước khi nhu cầu kết thúc. Chi phí kỳ vọng không tăng theo T:

\[
\mathbb E[C(T)]
=\mathbb E[C(\tau^*)]
=\frac{e}{e-1}r\tau^*
=\frac{e}{e-1}B
\]

Offline mua với chi phí B. Tỷ lệ vẫn là:

\[
\frac{\mathbb E[C(T)]}{\operatorname{OPT}(T)}
=\frac{e}{e-1}
\]

### 6.3. Kết quả ngẫu nhiên hóa

Trong mô hình liên tục chuẩn với đối thủ oblivious, chiến lược trên đạt:

\[
\boxed{
\operatorname{CR}_{\mathrm{rand}}
=\frac{e}{e-1}\approx1,582
}
\]

Đây là tỷ lệ cạnh tranh kỳ vọng; một lần chạy cụ thể vẫn có thể trả chi phí cao hơn tỷ lệ này. Kết quả không có nghĩa thuật toán ngẫu nhiên luôn rẻ hơn chiến lược xác định trên mọi T và mọi seed.

Ngẫu nhiên hóa cải thiện bảo đảm worst-case kỳ vọng bằng cách phân tán thời điểm cam kết, thay vì để một thời điểm mua cố định trở thành mục tiêu cho đối thủ.

## 7. Mô hình rời rạc theo ngày

Trong thực tế, tiền thuê thường được tính theo ngày, tháng hoặc lượt. Khi thời gian là số nguyên, ngưỡng có thể không chia hết cho đơn vị thuê.

Giả sử thuê tốn r mỗi ngày và mua tốn B. Gọi:

\[
K=\left\lceil\frac Br\right\rceil
\]

là số ngày thuê tối đa trước khi chuyển sang mua theo một quy tắc rời rạc. Nếu thuật toán thuê K ngày rồi mua vào đầu ngày tiếp theo, chi phí khi nhu cầu kéo dài hơn K ngày là:

\[
C=rK+B
\]

Vì \(rK<B+r\), ta có:

\[
C<2B+r
\]

Tỷ lệ có thể được chặn bởi một biểu thức gần 2, nhưng có thêm sai số do một đơn vị thuê. Nếu B/r là số nguyên và thời điểm chuyển đổi được đặt chính xác sau K đơn vị thuê, ta thu được đúng cận 2 trong quy ước thời gian tương ứng.

### 7.1. Phải thống nhất thời điểm tính phí

Một hợp đồng tính tiền đầu ngày, cuối ngày hoặc theo mỗi khoảng 24 giờ có thể tạo ra các kết quả khác nhau tại đúng thời điểm ngưỡng.

Ví dụ, nếu thuê một ngày được tính ngay khi bắt đầu ngày, thuật toán cần quyết định mua trước hay sau lần tính phí kế tiếp. Không nên áp dụng công thức thời gian liên tục rồi bỏ qua phí làm tròn.

### 7.2. Phí thuê có thể thay đổi

Nếu giá thuê r(t) thay đổi theo thời gian, tổng chi phí thuê đến thời điểm τ là:

\[
R(\tau)=\int_0^\tau r(t)\,dt
\]

Trong mô hình liên tục không chiết khấu, có thể chọn thời điểm cam kết khi chi phí thuê tích lũy đạt B:

\[
R(\tau)=B
\]

Nếu giá thuê không âm và tổng tích lũy tăng liên tục, ngưỡng có thể được xác định bằng cách tìm thời điểm đầu tiên đạt B. Nếu tổng chi phí thuê không bao giờ đạt B, chiến lược có thể tiếp tục thuê; cần xem xét liệu có một cận hữu hạn cho thời lượng hoặc giá trị tương lai hay không.

Nếu giá thuê biến đổi theo mùa, có phí khởi tạo hoặc có chiết khấu, chỉ dùng thời gian B/r cố định có thể không còn đúng.

## 8. Đánh đổi chờ đợi với cam kết

Bài toán thuê hay mua là ví dụ cụ thể của một nguyên tắc rộng hơn: chờ đợi tạo thêm thông tin nhưng cũng tích lũy chi phí; cam kết sớm làm giảm chi phí tương lai nhưng có nguy cơ đầu tư vào nhu cầu ngắn hạn.

### 8.1. Hai loại chi phí

**Chi phí chờ đợi:**
- Tiền thuê đã trả.
- Cơ hội tiết kiệm bị bỏ lỡ.
- Độ trễ khi chưa có quyền sử dụng dài hạn.
- Rủi ro giá thuê tăng hoặc tài nguyên hết chỗ.

**Chi phí cam kết:**
- Khoản mua hoặc phí thiết lập trả trước.
- Chi phí vốn và chi phí cơ hội.
- Phí hủy hoặc chi phí chuyển đổi.
- Rủi ro tài nguyên đã mua không được sử dụng đủ lâu.

Một chiến lược trực tuyến cần cân bằng hai nhóm chi phí dựa trên thông tin hiện có.

### 8.2. Quy tắc ngưỡng như một chính sách dừng

Có thể xem quyết định mua là một bài toán dừng (stopping problem). Ở mỗi thời điểm, thuật toán chọn:
- Tiếp tục chờ và trả chi phí thuê cho khoảng kế tiếp.
- Dừng chờ, thực hiện cam kết và không còn trả tiền thuê trong mô hình.

Ngưỡng B/r là thời điểm mà tổng tiền thuê đã bằng chi phí mua. Trước ngưỡng, thuê thêm vẫn có thể hợp lý vì tổng tiền thuê còn thấp hơn B. Sau ngưỡng, tiếp tục thuê sẽ khiến chi phí tích lũy vượt chi phí mua.

Trong mô hình cơ bản, ngưỡng không phụ thuộc lịch sử ngoài tổng thời gian thuê vì giá thuê cố định và không có thông tin mới nào khác.

### 8.3. Chi phí chìm và quyết định tương lai

Tiền thuê đã trả là chi phí chìm: không thể thu hồi bằng cách mua ngay hôm nay. Quyết định tại thời điểm hiện tại nên so sánh chi phí tương lai của các lựa chọn, không cố gắng “lấy lại” tiền đã trả.

Tuy vậy, trong bài toán thuê hay mua, tổng thời gian thuê đã trôi qua vẫn quan trọng vì nó cho biết thuật toán đã tiến gần ngưỡng cam kết đến đâu. Ta không mua để bù lại tiền thuê cũ; ta mua để tránh tiếp tục trả tiền thuê trong tương lai.

### 8.4. Cam kết có thể không hoàn toàn không thể đảo ngược

Một hợp đồng có thể bán lại, hủy hoặc chuyển nhượng. Nếu có giá trị thu hồi S hoặc phí thoát F, chi phí hiệu dụng của cam kết có thể thay đổi. Khi đó cần sửa mô hình OPT và chi phí thuật toán.

Không được dùng kết quả tỷ lệ 2 của ski-rental chuẩn nếu quyết định mua có giá trị bán lại hoặc khoản thanh toán thay đổi theo thời gian mà chưa chứng minh lại.

## 9. Ứng dụng trong hệ thống máy tính

### 9.1. Thuê máy chủ theo giờ hay mua máy chủ

Một nhóm phát triển có thể:
- Thuê máy chủ đám mây theo giờ với giá r.
- Mua hoặc đặt trước tài nguyên dài hạn với chi phí B tương đương.

Thời gian nhu cầu của một workload chưa biết trước. Thuê linh hoạt tránh cam kết cho một job ngắn; mua hoặc đặt trước có lợi nếu workload kéo dài.

Mô hình ski-rental là xấp xỉ ban đầu. Hợp đồng thực tế có thể có chiết khấu theo thời hạn, chi phí vận hành, khả năng bán lại, autoscaling và nhiều loại máy khác nhau. Cần đưa các yếu tố này vào mô hình nếu chúng ảnh hưởng quyết định.

### 9.2. Tính toán lại hay lưu kết quả vào cache

Một hệ thống có thể tính lại một kết quả với chi phí c mỗi lần truy vấn hoặc lưu kết quả trong cache với chi phí thiết lập B và chi phí duy trì.

Nếu chưa biết có bao nhiêu truy vấn trong tương lai:
- Tính lại từng lần giống thuê.
- Lưu cache giống mua.
- Chờ đến khi chi phí tính lại tích lũy đủ lớn rồi lưu.

Trong trường hợp cache có giới hạn dung lượng, nhiều khóa cạnh tranh và có thể bị loại bỏ, mô hình phức tạp hơn ski-rental đơn giản. Tuy nhiên, ý tưởng so sánh chi phí lặp lại với chi phí thiết lập vẫn hữu ích.

### 9.3. Mở một dịch vụ hoặc khởi tạo cấu trúc dữ liệu

Một dịch vụ có thể chịu phí khởi tạo lớn nhưng chi phí mỗi truy vấn nhỏ sau đó. Hoặc một thuật toán có thể xây dựng chỉ mục tốn kém để tăng tốc các truy vấn tương lai.

Nếu không biết số truy vấn còn lại, quyết định xây dựng chỉ mục có thể được mô hình hóa như thuê hay mua:
- Quét dữ liệu mỗi lần là thuê.
- Xây chỉ mục một lần là mua.
- Số truy vấn tương lai là thời lượng T chưa biết.

Ngưỡng hòa vốn xấp xỉ chi phí xây chỉ mục chia cho phần tiết kiệm trên mỗi truy vấn.

### 9.4. Bật một tài nguyên dự phòng

Một hệ thống có thể trả chi phí thấp để xử lý tải bằng tài nguyên hiện có, hoặc bật một cụm dự phòng với phí khởi tạo. Nếu tải kéo dài, cụm dự phòng có thể rẻ hơn; nếu tải biến mất sớm, khởi tạo là lãng phí.

Cần xác định thời gian khởi động, chi phí trong lúc chờ, chi phí tắt và yêu cầu SLA. Quyết định có thể không phải một lần mua mà là một chuỗi bật/tắt.

### 9.5. Ví dụ tổng hợp

Giả sử xây chỉ mục mất 600 giây CPU, còn mỗi lần quét tuần tự tiết kiệm được 20 giây so với cách truy vấn chậm hơn. Ngưỡng số truy vấn là:

\[
q^*=\frac{600}{20}=30
\]

Nếu chỉ có dưới 30 truy vấn, xây chỉ mục có thể không hoàn vốn theo mô hình đơn giản. Nếu số truy vấn vượt 30, chi phí thiết lập được bù lại bằng tiết kiệm lặp lại.

Đây là một phép tính hòa vốn có thông tin về workload nếu số truy vấn được biết. Khi số truy vấn chưa biết, ta quay lại bài toán trực tuyến: phải chọn thời điểm xây chỉ mục mà không biết khi nào workload kết thúc.

## 10. Dự báo, phân bố nhu cầu và competitive analysis

Không phải môi trường nào cũng hoàn toàn không có thông tin về tương lai. Có thể có dự báo thời lượng, lịch sử workload hoặc phân bố xác suất.

### 10.1. Khi biết phân bố T

Nếu biết phân bố xác suất của T, có thể chọn thời điểm mua τ để tối thiểu hóa:

\[
\mathbb E[C_\tau(T)]
\]

Đây là bài toán tối ưu theo phân bố. Chiến lược tốt nhất có thể khác ngưỡng B/r, vì một số thời lượng có xác suất xuất hiện cao hơn những thời lượng khác.

Ví dụ, nếu gần như mọi workload đều kết thúc trong 5 ngày, trong khi ngưỡng hòa vốn là 30 ngày, chiến lược mua sớm không cần thiết. Ngược lại, nếu gần như mọi workload kéo dài hàng năm, mua sớm có thể có chi phí kỳ vọng thấp.

### 10.2. Competitive analysis không cần phân bố

Tỷ lệ cạnh tranh worst-case không cần biết xác suất của T. Nó hỏi một chiến lược có bảo đảm hệ số chi phí nào cho mọi T.

Đây là ưu điểm khi phân bố thay đổi hoặc dữ liệu lịch sử không đáng tin cậy. Đổi lại, chiến lược tối ưu theo competitive ratio có thể không tối ưu kỳ vọng trên workload hiện tại.

### 10.3. Dự báo có sai số

Giả sử hệ thống dự báo thời lượng \(\hat T\). Nếu dự báo chính xác, có thể chọn thuê hay mua theo \(\hat T\). Nhưng nếu dự báo sai, quyết định có thể trả chi phí lớn.

Một cách thiết kế là:
- Dùng dự báo để chọn một thời điểm cam kết ban đầu.
- Giới hạn mức lệch khỏi chiến lược ngưỡng an toàn.
- Theo dõi sai số dự báo và cập nhật chính sách.
- Báo cáo riêng hiệu năng khi dự báo đúng và khi dự báo sai.

Trong nghiên cứu thuật toán trực tuyến có dự báo, cần nêu rõ giả định về sai số. Không nên gọi một chính sách “được bảo đảm” nếu bảo đảm chỉ đúng khi dự báo chính xác.

### 10.4. Đối thủ oblivious và adaptive

Trong phân tích ngẫu nhiên, cách đối thủ chọn đầu vào rất quan trọng:

- **Oblivious adversary:** chọn T mà không biết kết quả ngẫu nhiên cụ thể của thuật toán.
- **Adaptive adversary:** có thể quan sát hành động hoặc thông tin về trạng thái ngẫu nhiên rồi quyết định bước tiếp theo, theo mô hình được quy định.

Tỷ lệ e/(e−1) ở phần trước áp dụng cho mô hình ski-rental liên tục với đối thủ oblivious. Nếu đối thủ được phép thích nghi với ngẫu nhiên, phải phân tích lại và không thể tự động dùng cùng kết quả.

## 11. Quy trình thiết kế một chính sách thuê hay mua

Khi gặp một bài toán có chi phí lặp lại và chi phí cam kết, có thể làm theo:

1. **Xác định nhu cầu:** điều gì đang được sử dụng và sự kiện nào kết thúc nhu cầu?
2. **Xác định thông tin:** thuật toán biết gì tại thời điểm quyết định, và điều gì chưa biết?
3. **Định lượng chi phí thuê:** r cho mỗi đơn vị thời gian hoặc mỗi lần sử dụng.
4. **Định lượng chi phí cam kết:** B, thời hạn, phí thiết lập và chi phí thoát.
5. **Xác định offline optimum:** nếu biết trước T, lựa chọn rẻ nhất là gì?
6. **Chọn mục tiêu:** worst-case competitive ratio hay chi phí kỳ vọng theo phân bố?
7. **Thiết kế ngưỡng:** tìm thời điểm mà chi phí tích lũy và chi phí cam kết cân bằng.
8. **Phân tích các trường hợp:** nhu cầu kết thúc trước ngưỡng và kéo dài sau ngưỡng.
9. **Chứng minh cận dưới:** xem có đối thủ nào làm mọi chính sách xác định phải chịu một tỷ lệ nhất định không.
10. **Cân nhắc ngẫu nhiên hóa:** nếu cho phép randomization và adversary không biết kết quả ngẫu nhiên.
11. **Xử lý biến thể:** giá thay đổi, thời gian rời rạc, chiết khấu, giá trị bán lại và phí hủy.
12. **Đo thực nghiệm:** dùng nhiều thời lượng và phân bố workload; ghi cả chi phí thuê tích lũy và chi phí cam kết.
13. **Báo cáo giả định:** nêu rõ những điều kiện làm cho bảo đảm cạnh tranh có hiệu lực.

### 11.1. Mẫu bảng quyết định

| Câu hỏi | Giá trị cần ghi |
|---|---|
| Giá thuê mỗi đơn vị thời gian | r |
| Giá mua hoặc thiết lập | B |
| Thời lượng thực tế | T, chưa biết khi ra quyết định |
| Ngưỡng hòa vốn | B/r |
| Chi phí offline | min(rT, B) |
| Chi phí chiến lược | rT nếu chưa mua; rτ+B nếu đã mua |
| Mục tiêu | Competitive ratio hoặc expected cost |
| Giả định | Thời gian liên tục/rời rạc, giá cố định, không bán lại |

## 12. Những lỗi thường gặp

**Mua ngay vì tổng tiền thuê có thể lớn.** Khi nhu cầu kết thúc sớm, khoản mua B có thể đắt hơn thuê. Cần xét thời lượng chưa biết, không chỉ kịch bản kéo dài.

**Thuê mãi vì chưa chắc nhu cầu kéo dài.** Nếu T lớn, tổng tiền thuê không bị chặn trong khi mua có chi phí cố định B.

**Nhầm offline optimum với thuật toán trực tuyến.** OPT được phép biết T trước; thuật toán trực tuyến không có quyền truy cập thông tin tương lai đó.

**Dùng sai ngưỡng.** Với giá thuê r và giá mua B, ngưỡng thời gian là B/r, không phải B nếu r khác 1.

**Cho rằng tỷ lệ 2 nghĩa là luôn trả gấp đôi.** Với T trước ngưỡng, chiến lược ngưỡng có tỷ lệ 1; 2 là bảo đảm worst-case.

**Chỉ chứng minh cận trên.** Một chiến lược đạt ratio 2 chưa chứng minh 2 là tối ưu. Cần thêm cận dưới cho mọi chiến lược trong lớp đang xét.

**Đối thủ chọn thời lượng sau khi thấy ngẫu nhiên.** Kết quả randomized ski-rental nêu ở đây dùng oblivious adversary. Thay mô hình đối thủ có thể thay đổi kết quả.

**Nhầm expected competitive ratio với tỷ lệ của mọi lần chạy.** Tỷ lệ e/(e−1) là bảo đảm kỳ vọng theo ngẫu nhiên của thuật toán, không phải cận cho từng seed.

**Bỏ qua phí làm tròn thời gian.** Hợp đồng theo ngày hoặc tháng có thể tạo thêm một đơn vị thuê khi chuyển đổi.

**Bỏ qua giá trị bán lại.** Nếu tài sản mua có thể bán hoặc chuyển nhượng, chi phí cam kết hiệu dụng thấp hơn B và mô hình cần điều chỉnh.

**Coi dự báo là sự thật.** Một dự báo thời lượng có thể sai; bảo đảm phụ thuộc giả định về sai số.

**Dùng tỷ lệ cạnh tranh để thay thế mọi mục tiêu vận hành.** Một hệ thống có thể cần tối ưu latency, SLA, rủi ro dòng tiền hoặc throughput; competitive ratio chỉ đo một tiêu chí.

**Bỏ qua chi phí khởi tạo và vận hành sau mua.** Nếu mua vẫn cần bảo trì hoặc phí cố định, chi phí hậu cam kết không bằng 0.

**Đánh giá bằng một thời lượng duy nhất.** Một benchmark tại T rất lớn chỉ thể hiện một phía của đánh đổi; cần thử cả T dưới, gần và trên ngưỡng.

## 13. Bài tập tự kiểm tra

**Bài 1.** Với giá thuê r mỗi ngày và giá mua B, hãy viết chi phí offline tối ưu theo thời lượng T.

**Bài 2.** Tìm ngưỡng thuê hay mua trong mô hình liên tục.

**Bài 3.** Chứng minh chiến lược thuê đến ngưỡng B/r có competitive ratio không quá 2.

**Bài 4.** Một dịch vụ thuê giá 8 đơn vị mỗi giờ và mua quyền sử dụng dài hạn giá 240. Ngưỡng hòa vốn là bao nhiêu giờ?

**Bài 5.** Với r = 10, B = 300 và T = 45 ngày, tính chi phí trực tuyến của chiến lược ngưỡng và chi phí offline.

**Bài 6.** Vì sao một chiến lược xác định mua trước B/r có thể bị đối thủ chọn thời lượng ngay sau thời điểm mua?

**Bài 7.** Vì sao một chiến lược không bao giờ mua có competitive ratio không bị chặn khi T không có giới hạn?

**Bài 8.** Nêu giả định đối thủ cần có để sử dụng tỷ lệ e/(e−1) của thuật toán ski-rental ngẫu nhiên trong bài.

**Bài 9.** Phân biệt competitive analysis và tối ưu chi phí kỳ vọng theo phân bố T.

**Bài 10.** Nếu thuê được tính theo ngày nguyên, vì sao cần nêu quy tắc làm tròn thời điểm mua?

**Bài 11.** Một chỉ mục tốn 900 giây để xây dựng và tiết kiệm 30 giây mỗi truy vấn. Ngưỡng hòa vốn là bao nhiêu truy vấn?

**Bài 12.** Hãy nêu ba yếu tố thực tế khiến mô hình thuê hay mua cơ bản cần được mở rộng.

### Gợi ý đáp án

1. \(\operatorname{OPT}(T)=\min(rT,B)\).
2. \(\tau^*=B/r\).
3. Nếu T ≤ τ*, thuật toán thuê và trả rT = OPT. Nếu T > τ*, thuật toán trả rτ*+B = 2B, còn OPT = B. Vì vậy C(T) ≤ 2OPT(T).
4. \(240/8=30\) giờ.
5. Thuê 30 ngày tốn 300 rồi mua 300, tổng 600; offline mua ngay với chi phí 300.
6. Thuật toán đã trả tiền thuê trước đó rồi còn trả B; offline có thể chỉ thuê nếu thời lượng kết thúc trước ngưỡng. Tỷ lệ tiến đến \(1+B/(r\tau)>2\) khi thời lượng kết thúc ngay sau thời điểm mua τ < B/r.
7. Chi phí thuê là rT tăng không giới hạn, trong khi OPT ≤ B.
8. Đối thủ oblivious, chọn thời lượng mà không biết kết quả ngẫu nhiên cụ thể của thuật toán; mô hình thời gian liên tục chuẩn.
9. Competitive analysis xét tỷ lệ worst-case với OPT cho mọi T; tối ưu kỳ vọng cần phân bố xác suất của T.
10. Vì khoản thuê được tính theo đơn vị rời rạc, quyết định trước hay sau lần tính phí có thể làm phát sinh thêm một ngày hoặc một đơn vị thuê.
11. \(900/30=30\) truy vấn.
12. Ví dụ: giá thuê thay đổi, phí khởi tạo hoặc hủy, giá trị bán lại, thời hạn hợp đồng tối thiểu, chiết khấu, bảo trì và thời gian khởi động.

## Kết luận

Bài toán thuê hay mua mô tả quyết định trực tuyến khi phải cân bằng chi phí nhỏ lặp lại với một khoản cam kết lớn trong khi chưa biết thời điểm kết thúc nhu cầu. Với giá thuê r và giá mua B, chiến lược xác định thuê đến ngưỡng B/r rồi mua đạt competitive ratio 2; cận dưới cho thấy không chiến lược xác định nào có thể bảo đảm tỷ lệ tốt hơn trong mô hình liên tục cơ bản.

Nếu cho phép ngẫu nhiên hóa và đối thủ không quan sát kết quả ngẫu nhiên, có thể phân tán thời điểm mua để đạt tỷ lệ kỳ vọng e/(e−1). Khi áp dụng vào máy chủ, cache hoặc xây chỉ mục, phải mô hình hóa đúng chi phí thiết lập, chi phí lặp lại, phí duy trì, thời gian rời rạc và thông tin về workload. Hãy phân biệt bảo đảm worst-case với tối ưu theo phân bố, và nêu rõ giả định trước khi kết luận một chính sách chờ hay cam kết là tốt.
