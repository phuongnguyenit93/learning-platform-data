# Bayesian network và quan hệ độc lập có điều kiện

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả **Bayesian network (mạng Bayes, mạng niềm tin Bayes)** bằng **đồ thị có hướng không chu trình (DAG)** và các bảng phân phối xác suất có điều kiện (**CPT**).
2. Viết phân phối xác suất đồng thời thành tích các phân phối cục bộ; tính xác suất đồng thời, biên và hậu nghiệm bằng phép cộng và quy tắc Bayes.
3. Phát biểu và kiểm tra **độc lập có điều kiện**, nhận biết ba cấu trúc **chuỗi, ngã ba và nút hội tụ (collider)**.
4. Dùng quy tắc **d-separation** để suy ra các quan hệ độc lập được đồ thị bảo đảm, kể cả hiện tượng **explaining away**.
5. Phân biệt **suy luận xác suất** với **học tham số/cấu trúc**, và phân biệt sự phụ thuộc thống kê với quan hệ **nhân quả**.
6. Cài đặt suy luận chính xác trên mạng Bayes nhỏ bằng Python; nhận diện giới hạn tính toán, rò rỉ dữ liệu, biến ẩn và nguy cơ mô hình hóa sai.

Trong module **AI_MACHINE_LEARNING**, người học chuyển bài toán thực tế thành bài toán **tìm kiếm, suy luận hoặc học máy**, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình, phân tích sai số và khả năng khái quát hóa. Mạng Bayes kết nối hai phần quan trọng: **biểu diễn tri thức về quan hệ giữa các biến** và **suy luận dưới điều kiện không chắc chắn**. Các bảng xác suất có thể do chuyên gia quy định, ước lượng từ dữ liệu hoặc kết hợp cả hai; vì vậy dùng mạng Bayes **không đồng nghĩa** mọi mạng đều được huấn luyện bằng ML.

## 1. Vì sao cần một mô hình xác suất có cấu trúc?

Một nền tảng đào tạo muốn giải đáp những câu hỏi như:

- Khi người học đạt bài kiểm tra, khả năng người đó đã có kiến thức nền tốt là bao nhiêu?
- Nếu còn biết người đó đã ôn tập, kết luận về kiến thức nền thay đổi thế nào?
- Khi người học gửi yêu cầu hỗ trợ, những giả thuyết nào về tiến độ học trở nên có khả năng hơn?
- Một kết quả quan sát có thể làm hai biến vốn không phụ thuộc nhau trở nên phụ thuộc như thế nào?

Một bộ luật NẾU–THÌ có thể xử lý những quy định chắc chắn. Nhưng dữ liệu hành vi thường chứa nhiễu, thiếu thông tin và nhiều nguyên nhân khác nhau cho cùng một kết quả. Mạng Bayes cho phép biểu diễn **khả năng xảy ra** thay vì bắt buộc mọi kết luận chỉ là đúng hoặc sai.

Nếu có \(n\) biến nhị phân, bảng phân phối đồng thời tổng quát có tới \(2^n\) cấu hình. Khi ta có thể phát biểu những **giả định độc lập có điều kiện hợp lý**, mạng Bayes cho phép phân rã phân phối thành các thành phần nhỏ hơn, dễ diễn giải và đôi khi dễ ước lượng hơn.

**Điểm cần nhớ:** một đồ thị trông có vẻ hợp lý vẫn chỉ là **một mô hình với các giả định**. Mô hình có thể dự đoán sai nếu thiếu biến quan trọng, cấu trúc phụ thuộc sai hoặc xác suất được ước lượng từ dữ liệu không đại diện.

## 2. Hai thành phần của một Bayesian network

Một mạng Bayes gồm:

1. **Đồ thị có hướng không chu trình (Directed Acyclic Graph, DAG):** mỗi nút là một biến ngẫu nhiên; cạnh có hướng thể hiện **phụ thuộc trực tiếp trong mô hình xác suất**.
2. **Phân phối xác suất có điều kiện:** với mỗi biến \(X_i\), mô hình cần \(P(X_i\mid \operatorname{Pa}(X_i))\), trong đó \(\operatorname{Pa}(X_i)\) là tập nút cha của \(X_i\).

Ví dụ xuyên suốt:

| Biến | Ký hiệu | Giá trị 1 | Giá trị 0 |
|---|---|---|---|
| Kiến thức nền | \(K\) | Đạt mức nền tảng cần thiết | Chưa đạt |
| Ôn tập | \(O\) | Có ôn tập trong giai đoạn được xét | Không ôn tập |
| Kết quả đánh giá | \(D\) | Đạt bài đánh giá | Không đạt |
| Yêu cầu hỗ trợ | \(H\) | Có gửi yêu cầu hỗ trợ | Không gửi |

Giả sử thiết kế mô hình như sau:

~~~mermaid
flowchart TD
    K["K: Kiến thức nền"] --> D["D: Đạt bài đánh giá"]
    O["O: Ôn tập"] --> D
    D --> H["H: Yêu cầu hỗ trợ"]
~~~

Đây là **mô hình minh họa**: cả kiến thức nền và ôn tập liên quan đến khả năng đạt bài đánh giá, còn việc đạt hay không đạt liên quan đến khả năng yêu cầu hỗ trợ. Không được suy ra từ sơ đồ rằng đây là những nguyên nhân duy nhất trong dữ liệu thực tế.

### 2.1. Cha, con, tổ tiên và hậu duệ

Trong mạng trên:

- \(K\) và \(O\) là **cha** của \(D\).
- \(D\) là **con** của \(K\) và \(O\), đồng thời là **cha** của \(H\).
- \(H\) là **hậu duệ** của \(K\) và \(O\), thông qua \(D\).
- \(K\) và \(O\) là **nút gốc**, vì không có cha trong đồ thị.

Không có cạnh \(K\to H\) nghĩa là mô hình giả định ảnh hưởng từ \(K\) đến \(H\) được biểu diễn thông qua các biến trên đường đi đã có. Điều đó **không có nghĩa** \(K\) và \(H\) độc lập vô điều kiện.

### 2.2. Phân phối chung được phân rã thế nào?

Với mọi mạng Bayes tuân theo cách phân tích DAG:

\[
P(X_1,\ldots,X_n)
=\prod_{i=1}^{n}P(X_i\mid\operatorname{Pa}(X_i)).
\]

Với ví dụ bốn biến:

\[
\boxed{
P(K,O,D,H)
=P(K)\,P(O)\,P(D\mid K,O)\,P(H\mid D).
}
\]

Do \(K\) và \(O\) là hai nút gốc **không có cạnh liên kết và không có đường khác giữa chúng khi chưa điều kiện hóa**, mạng này giả định \(K\) và \(O\) **độc lập biên (marginally independent)**. Đây là một lựa chọn mô hình hóa, không phải chân lý rằng khả năng ôn tập và kiến thức nền luôn độc lập trong đời thực.

Nói chính xác hơn, đồ thị mã hóa **các quan hệ độc lập có điều kiện mà mô hình cần thỏa**. Các bảng xác suất xác định **mức độ** của các quan hệ phụ thuộc còn lại.

## 3. Thiết lập các bảng xác suất có điều kiện (CPT)

Để tính được xác suất, ngoài đồ thị còn cần một phân phối cục bộ cho **mỗi nút**. Xét các con số hoàn toàn giả định dưới đây.

### 3.1. Hai nút gốc

\[
P(K=1)=0{,}60,\qquad P(O=1)=0{,}50.
\]

Suy ra:

\[
P(K=0)=0{,}40,\qquad P(O=0)=0{,}50.
\]

### 3.2. CPT của kết quả đánh giá \(D\)

| \(K\) | \(O\) | \(P(D=1\mid K,O)\) | \(P(D=0\mid K,O)\) |
|---:|---:|---:|---:|
| 0 | 0 | 0,10 | 0,90 |
| 0 | 1 | 0,50 | 0,50 |
| 1 | 0 | 0,70 | 0,30 |
| 1 | 1 | 0,90 | 0,10 |

Ví dụ, nếu người học có kiến thức nền tốt và đã ôn tập, mô hình đặt xác suất đạt là \(0{,}90\); nếu cả hai điều kiện đều không có, xác suất đạt chỉ là \(0{,}10\).

### 3.3. CPT của yêu cầu hỗ trợ \(H\)

| \(D\) | \(P(H=1\mid D)\) | \(P(H=0\mid D)\) |
|---:|---:|---:|
| 0 | 0,70 | 0,30 |
| 1 | 0,10 | 0,90 |

Nếu chưa đạt bài đánh giá, người học trong ví dụ có xác suất yêu cầu hỗ trợ cao hơn. Trong mạng này, sau khi đã biết \(D\), mô hình **không cần thêm \(K\) hoặc \(O\)** để tính phân phối của \(H\).

**Điều kiện hợp lệ của CPT:** mọi xác suất phải nằm trong \([0,1]\); với mỗi cấu hình của các nút cha, tổng xác suất qua các giá trị của nút con phải bằng **1**. CPT chứa xác suất sai hoặc thiếu dòng sẽ không xác định được một phân phối chung hợp lệ.

### 3.4. Thử tính một xác suất đồng thời

Xác suất người học **có kiến thức nền, có ôn tập, đạt đánh giá nhưng không yêu cầu hỗ trợ**:

\[
\begin{aligned}
&P(K=1,O=1,D=1,H=0)\\
&=P(K=1)\,P(O=1)\,
P(D=1\mid K=1,O=1)\,P(H=0\mid D=1)\\
&=0{,}60\times0{,}50\times0{,}90\times0{,}90\\
&=\boxed{0{,}243}.
\end{aligned}
\]

Đây là xác suất của **một cấu hình đầy đủ** trong mô hình, không phải dự đoán riêng cho một học viên thực tế. Để trả lời câu hỏi chỉ liên quan một vài biến, cần **cộng biên (marginalization)** trên các biến còn lại.

## 4. Độc lập và độc lập có điều kiện

Hai biến ngẫu nhiên \(X,Y\) **độc lập** khi, với mọi giá trị hợp lệ:

\[
P(X=x,Y=y)=P(X=x)P(Y=y).
\]

Ký hiệu:

\[
X\perp Y.
\]

Hai biến \(X,Y\) **độc lập có điều kiện theo \(Z\)** nếu với mỗi giá trị \(z\) có \(P(Z=z)>0\):

\[
P(X=x,Y=y\mid Z=z)
=P(X=x\mid Z=z)P(Y=y\mid Z=z).
\]

Ký hiệu:

\[
X\perp Y\mid Z.
\]

Nếu các xác suất điều kiện tương ứng được xác định, có thể diễn đạt:

\[
P(X=x\mid Y=y,Z=z)=P(X=x\mid Z=z).
\]

Nghĩa là **sau khi biết \(Z\)**, việc biết thêm \(Y\) không thay đổi phân phối của \(X\). Độc lập có điều kiện **không đồng nghĩa** “\(X\) và \(Y\) không liên quan” hoặc “một biến không thể tác động nhân quả đến biến kia”.

### 4.1. Không được suy diễn máy móc

Ba khẳng định sau **không tương đương**:

1. \(X\perp Y\): không phụ thuộc khi chưa biết thêm biến nào.
2. \(X\perp Y\mid Z\): không phụ thuộc sau khi đã biết \(Z\).
3. \(X\) và \(Y\) có hệ số tương quan bằng 0: với phân phối tổng quát, điều này **không đủ** để kết luận độc lập.

Có trường hợp \(X\perp Y\) nhưng \(X\not\perp Y\mid Z\), điển hình là cấu trúc **collider**. Cũng có trường hợp \(X\not\perp Y\) nhưng \(X\perp Y\mid Z\), điển hình là **chuỗi** hoặc **ngã ba**.

## 5. Ba cấu trúc cơ bản cần thuộc

Quy tắc **d-separation** dựa trên cách thông tin đi qua những **đường không xét hướng (trail)** của đồ thị DAG, kết hợp việc nút nào đã được quan sát.

### 5.1. Chuỗi: \(X\to M\to Y\)

~~~mermaid
flowchart LR
    X["X"] --> M["M"]
    M --> Y["Y"]
~~~

Khi chưa biết \(M\), quan sát \(X\) có thể cho thông tin về \(Y\) qua \(M\). Nhưng **nếu đã biết \(M\)** và không có đường nối nào khác trong đồ thị:

\[
X\perp Y\mid M.
\]

Ví dụ theo chuỗi \(K\to D\to H\): sau khi biết kết quả bài đánh giá \(D\), thông tin về kiến thức nền \(K\) **không giúp cập nhật thêm** xác suất yêu cầu hỗ trợ \(H\) trong **mạng đã xây dựng**.

> Lưu ý: đồ thị thực tế của ví dụ còn có \(O\to D\), nhưng đường liên hệ từ \(K\) đến \(H\) vẫn đi qua \(D\); khi điều kiện hóa theo \(D\), \(K\) và \(H\) d-separated.

### 5.2. Ngã ba: \(X\leftarrow M\to Y\)

~~~mermaid
flowchart LR
    M["M"] --> X["X"]
    M --> Y["Y"]
~~~

\(M\) là một **nguyên nhân chung trong cách biểu diễn đồ thị**. Nếu chỉ có cấu trúc này, \(X\) và \(Y\) thường phụ thuộc biên, vì cùng liên hệ đến \(M\). Sau khi biết \(M\):

\[
X\perp Y\mid M.
\]

Ví dụ giả định: trạng thái hoạt động của máy chủ \(M\) liên quan đến khả năng người học A gặp lỗi \(X\) và người học B gặp lỗi \(Y\). Nếu các biến này chỉ nhận ảnh hưởng chung được mô tả thông qua \(M\), biết trạng thái máy chủ có thể chặn đường liên hệ giữa hai sự cố. **Nếu còn cơ chế phụ thuộc khác chưa mô hình hóa**, kết luận có thể không đúng với dữ liệu thật.

### 5.3. Nút hội tụ/collider: \(X\to M\leftarrow Y\)

~~~mermaid
flowchart LR
    X["X"] --> M["M"]
    Y["Y"] --> M
~~~

Đây là trường hợp dễ nhầm nhất:

- **Chưa quan sát \(M\) hoặc hậu duệ của nó:** đường đi qua collider bị **chặn**. Nếu không có đường khác, \(X\perp Y\).
- **Quan sát \(M\) hoặc một hậu duệ của \(M\):** đường qua collider có thể **được mở**. Khi đó đồ thị **không còn bảo đảm** \(X\perp Y\).

Điều kiện hóa ở collider có thể **tạo ra phụ thuộc thống kê** giữa hai nguyên nhân trước đây độc lập. Hiện tượng này liên quan đến **explaining away (giải thích lấn át)** và **selection bias**.

Trong mạng xuyên suốt:

\[
K\to D\leftarrow O.
\]

Mô hình cho \(K\perp O\) trước khi thấy kết quả đánh giá. Nhưng khi biết người học **đã đạt \(D=1\)**, việc biết thêm người đó **có ôn tập \(O=1\)** khiến ta có thể giảm mức tin rằng người đó nhất thiết đã có kiến thức nền cao. Ôn tập trở thành một **cách giải thích khác** cho cùng kết quả đạt bài.

Điểm tinh tế: **d-connected không bắt buộc luôn phụ thuộc về mặt số học trong mọi CPT**. Nó chỉ nói **đồ thị không bảo đảm độc lập**; các thông số đặc biệt vẫn có thể khiến hai biến độc lập một cách ngẫu nhiên.

## 6. Quy tắc d-separation cho đồ thị lớn hơn

Cho hai tập biến \(A,B\) và tập biến đã quan sát \(Z\). Ta nói \(A\) và \(B\) **d-separated bởi \(Z\)** nếu **mọi đường đi không xét hướng** giữa chúng đều bị chặn.

Một đường bị **chặn** nếu có ít nhất một nút trung gian thuộc trường hợp:

1. **Nút không phải collider** trên đường, và nút đó **nằm trong \(Z\)**. Những dạng tương ứng: \(\to M\to\), \(\leftarrow M\to\), \(\leftarrow M\leftarrow\).
2. **Nút collider** \(\to M\leftarrow\), nhưng **cả \(M\) lẫn mọi hậu duệ của \(M\)** đều **không** nằm trong \(Z\).

Nếu còn ít nhất một đường **không bị chặn**, hai biến **d-connected** theo \(Z\). Khi mạng thỏa phân tích xác suất theo DAG, **d-separation là một điều kiện đủ** để suy ra độc lập có điều kiện.

### 6.1. Ví dụ với hậu duệ collider

~~~mermaid
flowchart TD
    K["K"] --> D["D"]
    O["O"] --> D
    D --> H["H"]
~~~

Các kết luận được đồ thị bảo đảm:

- \(K\perp O\) khi **chưa điều kiện hóa** trên \(D\) hoặc \(H\).
- \(K\perp H\mid D\).
- \(O\perp H\mid D\).
- \(K\perp H\mid D,O\).

Ngược lại:

- Nếu điều kiện hóa theo \(D\), đường \(K\to D\leftarrow O\) có thể mở: **không có bảo đảm** \(K\perp O\mid D\).
- Nếu chỉ điều kiện hóa theo \(H\), tức **hậu duệ của collider \(D\)**, đường qua \(D\) cũng có thể mở: **không có bảo đảm** \(K\perp O\mid H\).

Không thể suy luận “càng biết nhiều thông tin thì càng có nhiều độc lập”. Biết thêm dữ liệu có thể **chặn** một đường (chuỗi, ngã ba) hoặc **mở** một đường (collider).

### 6.2. Một số lỗi thường gặp khi nhìn đồ thị

- **Không có cạnh trực tiếp** không đồng nghĩa với độc lập: có thể tồn tại đường đi qua những nút khác.
- **Cạnh có hướng** không có nghĩa chứng minh quan hệ nhân quả: cần các giả định nhân quả bổ sung.
- **Điều kiện hóa collider** có thể gây phụ thuộc, trong khi điều kiện hóa nút không phải collider thường chặn đường đó.
- **Điều kiện hóa hậu duệ của collider** cũng có thể mở đường qua collider.
- **Không chứng minh được độc lập bằng d-separation** không đồng nghĩa đã chứng minh được phụ thuộc định lượng.

## 7. Suy luận xác suất: từ câu hỏi đến phép tính

**Suy luận (inference)** là dùng một mạng và các xác suất đã biết để trả lời câu hỏi mới như:

\[
P(K=1\mid D=1),\quad
P(K=1\mid D=1,O=1),\quad
P(H=1).
\]

Nó khác với **học tham số**: suy luận sử dụng các CPT đã có; học tham số sẽ ước lượng chính các số trong CPT từ dữ liệu.

### 7.1. Cộng biên: xác suất đạt bài đánh giá

Ta chưa quan sát \(K\) hoặc \(O\). Muốn tính \(P(D=1)\), cộng qua tất cả cấu hình của hai biến gốc:

\[
P(D=1)=\sum_{k=0}^{1}\sum_{o=0}^{1}
P(K=k)P(O=o)P(D=1\mid K=k,O=o).
\]

Thay số:

\[
\begin{aligned}
P(D=1)
&=(0{,}4)(0{,}5)(0{,}1)
 +(0{,}4)(0{,}5)(0{,}5)\\
&\quad +(0{,}6)(0{,}5)(0{,}7)
 +(0{,}6)(0{,}5)(0{,}9)\\
&=0{,}02+0{,}10+0{,}21+0{,}27\\
&=\boxed{0{,}60}.
\end{aligned}
\]

Vì \(H\) chỉ có cha là \(D\):

\[
\begin{aligned}
P(H=1)
&=P(H=1\mid D=1)P(D=1)\\
&\quad +P(H=1\mid D=0)P(D=0)\\
&=0{,}1\cdot0{,}6+0{,}7\cdot0{,}4\\
&=\boxed{0{,}34}.
\end{aligned}
\]

### 7.2. Đảo chiều bằng Bayes: biết kết quả, suy đoán kiến thức nền

Sử dụng định lý Bayes:

\[
P(K=1\mid D=1)
=\frac{P(D=1\mid K=1)P(K=1)}{P(D=1)}.
\]

Do \(O\) độc lập với \(K\) theo mô hình:

\[
P(D=1\mid K=1)
=0{,}5\cdot0{,}7+0{,}5\cdot0{,}9
=0{,}80.
\]

Suy ra:

\[
P(K=1\mid D=1)
=\frac{0{,}80\cdot0{,}60}{0{,}60}
=\boxed{0{,}80}.
\]

Quan sát người học đạt bài đánh giá nâng xác suất kiến thức nền cao từ \(0{,}60\) lên \(0{,}80\) trong mô hình này.

### 7.3. Explaining away: biết đã ôn tập thì sao?

Nếu biết người học vừa **đạt bài đánh giá \(D=1\)** vừa **có ôn tập \(O=1\)**:

\[
\begin{aligned}
P(K=1\mid D=1,O=1)
&=\frac{P(K=1,O=1,D=1)}
{P(O=1,D=1)}\\
&=\frac{0{,}6\cdot0{,}5\cdot0{,}9}
{0{,}6\cdot0{,}5\cdot0{,}9+
0{,}4\cdot0{,}5\cdot0{,}5}\\
&=\frac{0{,}27}{0{,}37}\\
&\approx\boxed{0{,}7297}.
\end{aligned}
\]

So sánh:

| Thông tin quan sát | \(P(K=1\mid \text{thông tin})\) |
|---|---:|
| Chưa quan sát gì | 0,6000 |
| Chỉ biết \(D=1\) | 0,8000 |
| Biết \(D=1,O=1\) | 0,7297 |
| Biết \(D=1,O=0\) | \(\frac{0{,}21}{0{,}23}\approx0{,}9130\) |

Khi chỉ biết đạt bài, cả kiến thức nền và ôn tập đều là những giải thích có thể. Khi biết đã ôn tập, bằng chứng về kiến thức nền bớt mạnh hơn; khi biết **không ôn tập**, việc đạt bài lại khiến ta tin kiến thức nền cao hơn. Đây là **explaining away**, minh họa quan hệ **không độc lập có điều kiện** tại collider.

### 7.4. Suy ngược từ yêu cầu hỗ trợ

Theo mạng, \(P(D=1\mid K=1)=0{,}8\). Suy ra:

\[
\begin{aligned}
P(H=1\mid K=1)
&=0{,}8\cdot0{,}1+0{,}2\cdot0{,}7\\
&=\boxed{0{,}22}.
\end{aligned}
\]

Định lý Bayes cho:

\[
P(K=1\mid H=1)
=\frac{P(H=1\mid K=1)P(K=1)}
{P(H=1)}
=\frac{0{,}22\cdot0{,}60}{0{,}34}
\approx\boxed{0{,}3882}.
\]

Việc quan sát một yêu cầu hỗ trợ làm giảm xác suất suy đoán người học có kiến thức nền cao trong mô hình này.

Tuy nhiên, khi đã biết \(D\):

\[
P(K=1\mid D=1,H=1)=P(K=1\mid D=1)=0{,}80.
\]

Lý do: \(K\perp H\mid D\) theo đồ thị. Biết \(H\) **không thêm thông tin về \(K\)** một khi kết quả \(D\) đã được quan sát.

**Cảnh báo diễn giải:** tất cả số trên được suy ra từ **CPT giả định**; chúng không phản ánh xác suất đúng của học viên thật và không thể dùng để ra quyết định hỗ trợ thật khi chưa kiểm định chất lượng mô hình.

## 8. Thực hành: suy luận chính xác bằng Python

Với mạng chỉ có bốn biến nhị phân, có thể **liệt kê mọi cấu hình** rồi cộng xác suất. Cách này minh bạch để học, dù không hiệu quả với mạng lớn.

### 8.1. Khai báo cấu trúc và CPT

~~~python
from itertools import product
import math

# K: kiến thức nền, O: ôn tập,
# D: đạt bài đánh giá, H: yêu cầu hỗ trợ.
NODES = ("K", "O", "D", "H")

P_D_GIVEN_K_O = {
    (0, 0): 0.10,
    (0, 1): 0.50,
    (1, 0): 0.70,
    (1, 1): 0.90,
}
P_H_GIVEN_D = {0: 0.70, 1: 0.10}


def probability_one(variable, state):
    """P(variable=1 | cha của variable đã được gán)."""
    if variable == "K":
        return 0.60
    if variable == "O":
        return 0.50
    if variable == "D":
        return P_D_GIVEN_K_O[(state["K"], state["O"])]
    if variable == "H":
        return P_H_GIVEN_D[state["D"]]
    raise ValueError(f"Biến không xác định: {variable}")


def joint_probability(state):
    """P(K, O, D, H) theo phân tích DAG."""
    probability = 1.0
    for variable in NODES:
        p1 = probability_one(variable, state)
        probability *= p1 if state[variable] == 1 else (1.0 - p1)
    return probability


def event_probability(evidence):
    """Tính xác suất của sự kiện bằng cách cộng các cấu hình khớp."""
    if not set(evidence).issubset(NODES):
        raise ValueError("Evidence chứa biến không có trong mạng")
    if any(value not in (0, 1) for value in evidence.values()):
        raise ValueError("Ví dụ này chỉ nhận biến nhị phân 0/1")

    total = 0.0
    for values in product((0, 1), repeat=len(NODES)):
        state = dict(zip(NODES, values))
        if all(state[name] == value for name, value in evidence.items()):
            total += joint_probability(state)
    return total


def posterior_one(variable, evidence=None):
    """P(variable=1 | evidence), với evidence là dict."""
    if variable not in NODES:
        raise ValueError("Biến truy vấn không có trong mạng")
    evidence = {} if evidence is None else dict(evidence)
    denominator = event_probability(evidence)
    if denominator <= 0.0:
        raise ValueError("Evidence có xác suất bằng 0")

    # Truy vấn chính biến đã quan sát là giá trị đã biết.
    if variable in evidence:
        return float(evidence[variable] == 1)

    numerator = event_probability({**evidence, variable: 1})
    return numerator / denominator
~~~

Hàm `joint_probability` sử dụng **thứ tự nút topo** \(K,O,D,H\). Với cấu trúc lớn hơn, cần quản lý tập cha và CPT tổng quát thay vì viết các nhánh `if` cố định.

### 8.2. Đối chiếu kết quả tính tay

~~~python
assert math.isclose(event_probability({}), 1.0)

assert math.isclose(
    joint_probability({"K": 1, "O": 1, "D": 1, "H": 0}),
    0.243,
)
assert math.isclose(event_probability({"D": 1}), 0.60)
assert math.isclose(event_probability({"H": 1}), 0.34)
assert math.isclose(posterior_one("K", {"D": 1}), 0.80)
assert math.isclose(
    posterior_one("K", {"D": 1, "O": 1}),
    0.27 / 0.37,
)
assert math.isclose(
    posterior_one("K", {"H": 1}),
    0.132 / 0.34,
)
assert math.isclose(
    posterior_one("K", {"D": 1, "H": 1}),
    0.80,
)

print(round(posterior_one("K", {"D": 1}), 4))         # 0.8
print(round(posterior_one("K", {"D": 1, "O": 1}), 4)) # 0.7297
print(round(posterior_one("K", {"H": 1}), 4))         # 0.3882
~~~

Đối chiếu với các phép tính tay trước khi mở rộng mạng là một cách kiểm tra quan trọng. Nếu số xác suất đồng thời **không cộng được thành 1**, hoặc giá trị hậu nghiệm nằm ngoài \([0,1]\), cần kiểm tra CPT, điều kiện của truy vấn và quy tắc cộng biên.

### 8.3. Tự kiểm tra một quan hệ độc lập

Mô hình cho \(K\perp O\), nên:

\[
P(K=1,O=1)=P(K=1)P(O=1)=0{,}6\cdot0{,}5=0{,}3.
\]

~~~python
p_joint = event_probability({"K": 1, "O": 1})
p_product = (
    event_probability({"K": 1})
    * event_probability({"O": 1})
)
assert math.isclose(p_joint, 0.30)
assert math.isclose(p_joint, p_product)

# Sau khi quan sát D=1, sự độc lập này không còn được bảo đảm.
assert not math.isclose(
    posterior_one("K", {"D": 1, "O": 1}),
    posterior_one("K", {"D": 1}),
)
~~~

Đây là minh chứng **trên CPT cụ thể**; kết luận độc lập từ **d-separation** mang ý nghĩa tổng quát hơn: nó đúng cho **mọi** bộ CPT phù hợp với phân tích DAG, miễn là các xác suất điều kiện liên quan được định nghĩa.

## 9. Vì sao không liệt kê mọi cấu hình cho mạng lớn?

Với \(n\) biến nhị phân, phép liệt kê trực tiếp có thể cần xét đến \(2^n\) cấu hình. Khi \(n\) lớn, chi phí này tăng rất nhanh.

### 9.1. Variable elimination: loại biến bằng phép cộng

Thay vì nhân toàn bộ các bảng rồi cộng, **variable elimination (khử biến)** sử dụng những **factor (nhân tử)** và lần lượt cộng bỏ biến không quan tâm. Một factor là bảng ánh xạ các cấu hình của một nhóm biến sang các số không âm; các CPT là một dạng factor.

Để tính \(P(H=1\mid K=1)\):

\[
P(H=1\mid K=1)
=\sum_{o,d}
P(O=o)\,P(D=d\mid K=1,O=o)\,P(H=1\mid D=d).
\]

Thứ tự hợp lý:

1. Cố định \(K=1\) trong các factor có \(K\).
2. Nhân \(P(O)\) với \(P(D\mid K=1,O)\), rồi **cộng theo \(O\)** để tạo factor nhỏ hơn trên \(D\).
3. Nhân factor mới với \(P(H\mid D)\), rồi **cộng theo \(D\)**.

Không cần tạo bảng đồng thời của toàn mạng. Tuy nhiên, độ phức tạp của khử biến vẫn có thể **tăng theo cấp số mũ với kích thước factor trung gian lớn nhất**, liên quan đến **treewidth** của đồ thị và thứ tự loại biến. Không phải mọi truy vấn mạng Bayes đều giải nhanh chỉ vì đã phân tích DAG.

### 9.2. Các phương pháp suy luận thường gặp

| Phương pháp | Ý tưởng | Khi nào cân nhắc |
|---|---|---|
| Liệt kê đầy đủ | Cộng xác suất mọi cấu hình phù hợp evidence | Mạng rất nhỏ, kiểm tra tính đúng |
| Variable elimination | Nhân factor, cộng bỏ biến không cần | Suy luận chính xác khi các factor trung gian còn quản lý được |
| Junction tree | Tổ chức suy luận chính xác trên cấu trúc cụm | Nhiều truy vấn trên cùng mạng, cấu trúc phù hợp |
| Ancestral sampling | Sinh mẫu theo thứ tự topo từ phân phối chung | Ước lượng xác suất **không có evidence** hoặc evidence thường gặp |
| Rejection sampling | Sinh mẫu, chỉ giữ mẫu phù hợp evidence | Đơn giản nhưng kém hiệu quả nếu evidence hiếm |
| Likelihood weighting | Cố định evidence, gán trọng số cho mẫu | Ước lượng hậu nghiệm khi có evidence; độ biến động phụ thuộc mô hình |
| Gibbs/MCMC | Lặp cập nhật biến theo phân phối có điều kiện | Mạng lớn hoặc suy luận gần đúng; phải xem xét trộn chuỗi và hội tụ |

**Suy luận chính xác** trả kết quả từ mô hình theo số học tính toán; **suy luận gần đúng** có thêm sai số ước lượng hoặc sai số xấp xỉ. Cả hai vẫn có thể **sai so với hiện thực** nếu đồ thị hoặc CPT không phản ánh dữ liệu.

### 9.3. Ví dụ ancestral sampling

Với thứ tự topo \(K,O,D,H\), có thể sinh một cấu hình từ mạng bằng cách lấy mẫu mỗi biến sau khi đã có giá trị các nút cha.

~~~python
import random


def draw_sample(rng):
    state = {}
    for variable in NODES:
        p1 = probability_one(variable, state)
        state[variable] = int(rng.random() < p1)
    return state


rng = random.Random(42)
samples = [draw_sample(rng) for _ in range(10_000)]
estimated_p_h = sum(s["H"] for s in samples) / len(samples)

print("Ước lượng P(H=1):", estimated_p_h)
print("Giá trị chính xác:", event_probability({"H": 1}))  # 0.34
~~~

Ước lượng mẫu có sai số ngẫu nhiên; nó **không nhất thiết bằng chính xác 0,34** trong 10.000 lần sinh. Với evidence rất hiếm, lấy mẫu rồi chỉ giữ cấu hình có evidence thường tốn nhiều mẫu; cần phương pháp suy luận có điều kiện phù hợp hơn.

## 10. Học CPT và cấu trúc từ dữ liệu

Đến đây ta **đã biết** đồ thị và CPT, rồi thực hiện suy luận. Trong bài toán thực tế, nhiều xác suất chưa được biết và cần ước lượng.

### 10.1. Ước lượng CPT bằng tần suất

Giả sử có các quan sát đầy đủ, đã được gán các biến \(K,O,D,H\) với cùng định nghĩa. Với mỗi cấu hình cha \((k,o)\), ước lượng xác suất đạt:

\[
\widehat P(D=1\mid K=k,O=o)
=\frac{N(D=1,K=k,O=o)}{N(K=k,O=o)},
\]

với điều kiện mẫu số khác 0. Đây là ước lượng hợp lý cực đại (**MLE**) cho xác suất Bernoulli trên từng cấu hình cha nếu dữ liệu đáp ứng các giả định lấy mẫu liên quan.

Ví dụ, trong 10 quan sát có \(K=1,O=0\), có 7 người đạt bài. Khi đó ước lượng MLE là:

\[
\widehat P(D=1\mid K=1,O=0)=7/10=0{,}7.
\]

Nhưng với rất ít quan sát, tần suất 0 hoặc 1 dễ gây **xác suất bằng 0/1 quá tự tin**. Có thể áp dụng làm mượt Beta–Bernoulli:

\[
\widehat P_{\alpha}(D=1\mid k,o)
=\frac{N_1+\alpha}{N_0+N_1+2\alpha},
\qquad \alpha>0.
\]

Ví dụ \(N_1=7,N_0=3,\alpha=1\):

\[
\widehat P_1(D=1\mid1,0)=\frac{7+1}{10+2}
=\frac{8}{12}\approx0{,}6667.
\]

Đây là một cách làm mượt đối xứng; chọn \(\alpha\) cần dựa trên dữ liệu, độ hiếm của biến cố và mục tiêu ước lượng. Nếu một cấu hình cha **chưa từng xuất hiện**, ước lượng theo tần suất thuần túy **không xác định**; làm mượt, ràng buộc mô hình hoặc giả định chuyên gia cần được lựa chọn có lý do.

### 10.2. Học cấu trúc khác với học CPT

- **Biết cấu trúc:** xác định các nút cha rồi ước lượng CPT từ dữ liệu.
- **Chưa biết cấu trúc:** phải tìm một DAG phù hợp, chẳng hạn dùng kiểm định độc lập có điều kiện, tối ưu điểm số (log-likelihood có phạt độ phức tạp, BIC) hoặc kết hợp tri thức chuyên gia.

Độ khó tăng vì số DAG có thể có tăng rất nhanh theo số biến. Có thể dùng ràng buộc cấu trúc đã biết từ nghiệp vụ: ví dụ **kết quả bài thi tương lai không thể được dùng làm nguyên nhân của sự kiện đã xảy ra trong quá khứ** trong một mô hình nhân quả theo thời gian.

**Quan trọng:** cấu trúc học từ dữ liệu quan sát **không tự chứng minh hướng nhân quả**. Nhiều DAG khác nhau có thể mã hóa cùng các quan hệ độc lập có điều kiện (**Markov equivalence**), nên cần thêm giả định, thông tin thời gian hoặc thực nghiệm can thiệp để phân biệt.

### 10.3. Dữ liệu thiếu và biến liên tục

Mạng Bayes không chỉ có biến nhị phân:

- Biến nhiều trạng thái cần CPT có số dòng tăng theo số cấu hình cha.
- Biến liên tục có thể dùng những phân phối có điều kiện thích hợp, ví dụ các mô hình tuyến tính Gaussian dưới giả định tương ứng.
- Khi dữ liệu thiếu, việc chỉ đếm các bản ghi đủ trường có thể gây sai lệch nếu **cơ chế thiếu dữ liệu** phụ thuộc đến biến quan tâm.

Các kỹ thuật như EM hoặc suy luận Bayes có thể ước lượng với biến ẩn và dữ liệu thiếu, nhưng cần phát biểu rõ giả định và kiểm tra độ nhạy. Không nên tự chuyển tất cả biến liên tục thành nhị phân nếu làm mất thông tin quan trọng.

## 11. D-separation, Markov blanket và tiết kiệm thông tin

Một khái niệm hữu ích là **Markov blanket** của biến \(X\) trong Bayesian network. Nó gồm:

1. **Cha** của \(X\).
2. **Con** của \(X\).
3. **Các cha khác của những nút con đó** (đôi khi gọi là *spouses*).

Khi biết toàn bộ Markov blanket của \(X\), mô hình bảo đảm \(X\) **độc lập có điều kiện với những biến còn lại ngoài blanket**.

Với nút \(K\) trong ví dụ:

- Con của \(K\) là \(D\).
- Cha khác của \(D\) là \(O\).
- \(K\) không có cha.

Vì vậy Markov blanket của \(K\) là **\(\{D,O\}\)**. Khi biết \(D,O\), mô hình không cần \(H\) để tính phân phối hậu nghiệm của \(K\):

\[
P(K\mid D,O,H)=P(K\mid D,O),
\]

với các giá trị evidence có xác suất dương.

Đây là một công cụ **phân tích sự phụ thuộc trong mô hình**; nó không tự động chứng minh rằng chỉ cần các biến trong blanket là đủ cho **mọi dự đoán hoặc quyết định nghiệp vụ**. Tính đúng còn tùy cấu trúc DAG, CPT và việc các biến quan trọng đã được mô hình hóa.

## 12. Phân biệt liên hệ thống kê và can thiệp nhân quả

Trong một Bayesian network thông thường, cạnh \(K\to D\) nói rằng **phân phối \(D\) được điều kiện hóa theo \(K\)** trong cách phân rã đã chọn. Chỉ riêng điều đó **chưa chứng minh** rằng thay đổi \(K\) sẽ khiến \(D\) thay đổi theo đúng CPT.

Hai câu hỏi khác nhau:

- **Quan sát:** \(P(D=1\mid O=1)\) — trong nhóm **có ôn tập**, xác suất đạt là bao nhiêu?
- **Can thiệp:** \(P(D=1\mid\operatorname{do}(O=1))\) — nếu ta **chủ động buộc/thực hiện can thiệp** để người học được ôn tập, xác suất đạt sẽ thế nào?

Ký hiệu \(\operatorname{do}(\cdot)\) thuộc mô hình nhân quả. Để suy luận can thiệp, cần **mô hình nhân quả**, các giả định thích hợp và cách xử lý biến gây nhiễu/thiên lệch chọn mẫu. Không được lấy mọi xác suất điều kiện quan sát rồi tự gọi đó là hiệu ứng can thiệp.

### 12.1. Collider và thiên lệch chọn mẫu

Trong \(K\to D\leftarrow O\), giả sử ta chỉ tuyển vào tập phân tích những người **đã đạt bài đánh giá \(D=1\)**. Khi chỉ xét nhóm này, ta có thể thấy người có kiến thức nền tốt **ít ôn tập hơn**, dù \(K\perp O\) trong phân phối gốc.

Đây là một ví dụ về **selection bias do điều kiện hóa trên collider**. Nếu nhóm phân tích lại tuyên bố “kiến thức nền cao làm người học ít ôn tập”, họ đã vượt quá bằng chứng của mô hình.

### 12.2. Khi nào mạng Bayes giúp ra quyết định?

Mạng có thể giúp **cập nhật mức độ tin tưởng** khi có dữ liệu mới, nhận diện trường hợp cần thêm bằng chứng hoặc hỗ trợ phân tích kịch bản. Tuy nhiên, với quyết định ảnh hưởng đến người học, cần:

- Đánh giá xem các biến và nhãn có quan sát được hợp pháp, chính xác và kịp thời không.
- Kiểm tra mô hình trên dữ liệu ngoài tập dùng để xây dựng.
- Giải thích rằng posterior là **xác suất trong mô hình**, phụ thuộc giả định.
- Có cơ chế đối chiếu thực tế và con người xem xét trong trường hợp rủi ro cao.

## 13. Đánh giá mô hình xác suất trong dự án AI/ML

Một mạng Bayes hợp lệ về mặt toán học vẫn có thể đưa ra xác suất sai lệch. Khi dùng trong module **AI_MACHINE_LEARNING**, cần kiểm tra ít nhất các mặt sau.

### 13.1. Đúng định nghĩa biến và thời điểm quan sát

Ví dụ muốn dùng dữ liệu tại thời điểm \(t\) để dự đoán yêu cầu hỗ trợ trong 7 ngày tiếp theo. Khi đó biến \(H\) phải được định nghĩa lại rõ **khoảng thời gian tương lai**, đồng thời các bằng chứng \(K,O,D\) đưa vào truy vấn phải **đã có tại \(t\)**. Không thể dùng điểm bài thi được công bố sau ngày \(t\) để dự đoán trước ngày \(t\).

Nếu một biến là hậu duệ của biến đích nhưng chỉ xuất hiện sau khi kết quả đã xảy ra, đưa nó vào đặc trưng khi huấn luyện hoặc đánh giá dự đoán tương lai có thể gây **rò rỉ dữ liệu (data leakage)**.

### 13.2. Thước đo chất lượng xác suất

Với bài toán dự đoán sự kiện nhị phân \(Y\in\{0,1\}\), mỗi ví dụ có xác suất dự đoán \(p_i\):

**Brier score:**

\[
\operatorname{Brier}
=\frac1n\sum_{i=1}^{n}(p_i-y_i)^2.
\]

**Log loss (binary cross-entropy):**

\[
\operatorname{LogLoss}
=-\frac1n\sum_{i=1}^{n}
\left[y_i\log p_i+(1-y_i)\log(1-p_i)\right].
\]

Cả hai càng **thấp** càng tốt. Với log loss, cần xử lý giá trị dự đoán đúng bằng 0 hoặc 1 để tránh \(\log0\) khi triển khai số học; một sự kiện thật nhận xác suất 0 dẫn tới mất mát lý thuyết vô hạn.

**Hiệu chuẩn (calibration):** trong nhóm các trường hợp được mô hình gán xác suất khoảng 0,7, tỷ lệ xảy ra thực tế có gần 70% không? Một mô hình có khả năng xếp hạng tốt chưa chắc đưa ra xác suất được hiệu chuẩn tốt.

**Đánh giá hậu nghiệm theo truy vấn:** nếu hệ thống thường phải dự đoán \(P(K\mid H)\) hoặc \(P(D\mid K,O)\), cần kiểm tra chất lượng **đúng loại truy vấn ấy**, không chỉ tổng likelihood. Trong dữ liệu thật, một số biến như “kiến thức nền” có thể chỉ được đo gián tiếp, nên việc đánh giá cần quy trình gán nhãn đáng tin.

### 13.3. So sánh baseline

Các baseline có thể là:

- Dự đoán **tần suất lớp dương** từ tập train cho mọi học viên.
- Dùng một biến quan sát được và bảng tần suất đơn giản.
- Hồi quy logistic hoặc Naive Bayes làm mô hình đối chiếu cho bài toán phân loại.

Hãy so trên **cùng tập kiểm thử và cùng lượng thông tin có sẵn**. Mạng Bayes phức tạp hơn chỉ đáng dùng khi đem lại lợi ích phù hợp với mục tiêu: chất lượng xác suất, suy luận với biến thiếu, giải thích cấu trúc phụ thuộc hoặc trả lời nhiều truy vấn.

### 13.4. Kiểm tra khả năng khái quát hóa

1. Tách dữ liệu train/validation/test theo **thời gian hoặc nhóm người học** phù hợp cách triển khai.
2. Chọn cấu trúc, CPT smoothing và siêu tham số trên train/validation; **giữ test** cho đánh giá cuối.
3. Báo cáo độ lệch theo khóa học, trình độ, nhóm học viên có đủ số mẫu và bối cảnh triển khai.
4. Theo dõi **data drift**: tỷ lệ người ôn tập, mức độ khó đề, thói quen yêu cầu hỗ trợ có thể thay đổi.
5. Kiểm tra sự ổn định với các giả định độc lập khác và với biến chưa quan sát được.

Không mặc định rằng hệ thống “có đồ thị giải thích được” sẽ chính xác hơn mô hình tuyến tính hoặc cây. Giải thích được quan hệ **do ta mô hình hóa** không bảo đảm các quan hệ ấy phản ánh thực tế.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách kiểm tra |
|---|---|---|
| “Mọi mũi tên đều là quan hệ nhân quả.” | DAG xác suất chỉ mã hóa sự phân rã và phụ thuộc cục bộ | Muốn kết luận nhân quả phải có giả định/thiết kế nhân quả bổ sung |
| “Không có cạnh nghĩa là hai biến độc lập.” | Chúng có thể nối qua chuỗi đường khác | Dùng d-separation trên **mọi** đường đi |
| “Điều kiện hóa luôn giảm sự phụ thuộc.” | Quan sát collider/hậu duệ có thể **mở** đường | Phân biệt chain, fork và collider |
| “Không d-separated tức chắc chắn phụ thuộc.” | CPT đặc biệt có thể khiến biến độc lập dù d-connected | Phân biệt bảo đảm cấu trúc và con số từ CPT |
| “Nút đã có cha thì không cần CPT.” | Mỗi nút cần phân phối **theo mọi cấu hình cha** | Kiểm tra đầy đủ dòng và tổng xác suất bằng 1 |
| “Truy vấn hậu nghiệm bằng cách nhân các xác suất đã thấy.” | Cần tổng trên biến ẩn và **chuẩn hóa** | Dùng Bayes, cộng biên hoặc variable elimination |
| “Học mạng Bayes luôn cần dữ liệu gán nhãn.” | CPT có thể do chuyên gia định nghĩa; dữ liệu có thể không giám sát/thiếu biến | Tách quá trình định nghĩa, ước lượng và suy luận |
| “Học ra DAG từ dữ liệu là tìm ra nguyên nhân thật.” | Có các DAG tương đương quan sát và biến ẩn | Kiểm tra giả định nhân quả, thời gian, can thiệp |
| “Mạng Bayes luôn suy luận nhanh.” | Mạng nhiều kết nối có thể sinh factor lớn | Xem treewidth, thứ tự loại biến, ngân sách |
| “Một xác suất dự đoán cao nghĩa là chắc chắn đúng.” | CPT và cấu trúc có thể sai, dữ liệu có drift | Kiểm tra calibration, log loss, Brier, đánh giá mới |
| “Thêm bằng chứng từ tương lai giúp mô hình tốt hơn.” | Trong dự đoán tại thời điểm \(t\), đây là leakage | Rà soát thời điểm biết của từng biến |
| “Naive Bayes không phải Bayesian network.” | Naive Bayes là **trường hợp cấu trúc đặc biệt** với lớp là cha của các đặc trưng | Viết mô hình \(P(Y)\prod_iP(X_i\mid Y)\) |

### 14.1. Quan hệ với Naive Bayes

Trong phân loại Naive Bayes, nhãn \(Y\) được xem là cha của các đặc trưng \(X_1,\ldots,X_d\):

\[
P(Y,X_1,\ldots,X_d)
=P(Y)\prod_{j=1}^{d}P(X_j\mid Y).
\]

Cấu trúc này giả định các đặc trưng **độc lập có điều kiện khi đã biết lớp**. Vì đơn giản, Naive Bayes thường là baseline hữu ích cho phân loại văn bản; tuy nhiên giả định độc lập có điều kiện có thể không đúng với dữ liệu, và xác suất đầu ra cần được kiểm tra hiệu chuẩn nếu dùng cho quyết định theo ngưỡng.

## 15. Bài tập thực hành

### Bài tập 1 — Đọc DAG và CPT

Sử dụng mạng \(K\to D\leftarrow O,\ D\to H\), cùng các CPT ở mục 3.

1. Liệt kê cha và con của từng nút.
2. Viết phân phối chung \(P(K,O,D,H)\) dưới dạng tích các CPT.
3. Tính \(P(K=0,O=1,D=1,H=1)\).
4. Giải thích tại sao phải cộng biên nếu chỉ cần \(P(H=1)\).

### Bài tập 2 — D-separation và collider

Vẫn dùng đồ thị trên. Với từng phát biểu, hãy cho biết **được đồ thị bảo đảm** hay **không được đồ thị bảo đảm**:

1. \(K\perp O\).
2. \(K\perp O\mid D\).
3. \(K\perp O\mid H\).
4. \(K\perp H\mid D\).
5. \(O\perp H\mid D\).

Nếu một phát biểu **không được bảo đảm**, điều đó có chứng minh hai biến chắc chắn phụ thuộc về số học không? Giải thích.

### Bài tập 3 — Tính hậu nghiệm

Từ CPT ở mục 3:

1. Tính \(P(D=1)\).
2. Tính \(P(K=1\mid D=1)\).
3. Tính \(P(K=1\mid D=1,O=1)\).
4. Giải thích tại sao kết quả câu 3 có thể **thấp hơn** câu 2, dù “có ôn tập” nghe như một dấu hiệu tích cực.

### Bài tập 4 — Ước lượng tham số

Trong tập train, số người thuộc cấu hình \(K=0,O=1\) là 20, trong đó 12 người đạt bài đánh giá.

1. Ước lượng MLE cho \(P(D=1\mid K=0,O=1)\).
2. Tính xác suất đã làm mượt với \(\alpha=1\) theo công thức Beta–Bernoulli đối xứng.
3. Nếu không có quan sát nào với \(K=1,O=0\), tại sao MLE cho ô đó không xác định? Đề xuất cách xử lý.
4. Những tham số này được phép ước lượng từ tập test cuối hay không?

### Bài tập 5 — Thiết kế ứng dụng và kiểm tra chất lượng

Một đội muốn dự đoán liệu học viên có gửi yêu cầu hỗ trợ trong **7 ngày tới** từ thông tin có tại cuối ngày \(t\).

1. Nêu hai biến có thể quan sát hợp lệ tại \(t\) và một biến có thể gây **rò rỉ dữ liệu** nếu đưa vào.
2. Đề xuất một baseline, một thước đo dự đoán xác suất và một cách kiểm tra hiệu chuẩn.
3. Nếu người học chỉ được lựa chọn khi **đã đạt bài kiểm tra**, tại sao phân tích quan hệ giữa kiến thức nền và mức ôn tập có thể bị thiên lệch?
4. Nếu lãnh đạo muốn “chứng minh rằng tăng giờ ôn tập làm tăng tỷ lệ đạt”, mạng Bayes quan sát đã đủ chưa? Cần thêm điều gì?

## 16. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

- Cha của \(K,O\) là tập rỗng; con của chúng là \(D\). Cha của \(D\) gồm \(K,O\), con của \(D\) là \(H\); cha của \(H\) là \(D\), \(H\) không có con.
- \(P(K,O,D,H)=P(K)P(O)P(D\mid K,O)P(H\mid D)\).
- \(P(K=0,O=1,D=1,H=1)=0{,}4\times0{,}5\times0{,}5\times0{,}1=\boxed{0{,}01}\).
- Vì để tính \(P(H=1)\), ta phải tính tổng xác suất qua tất cả cấu hình có thể của các biến không quan sát \(K,O,D\), hoặc khử các biến ấy theo phân tích DAG.

### Đáp án Bài tập 2

1. \(K\perp O\): **được bảo đảm** bởi collider \(K\to D\leftarrow O\) chưa quan sát, không có đường khác.
2. \(K\perp O\mid D\): **không được bảo đảm**, vì quan sát collider \(D\) mở đường.
3. \(K\perp O\mid H\): **không được bảo đảm**, vì \(H\) là hậu duệ đã quan sát của collider \(D\).
4. \(K\perp H\mid D\): **được bảo đảm**, vì \(D\) là nút không phải collider trên đường \(K\to D\to H\) và đã được quan sát.
5. \(O\perp H\mid D\): **được bảo đảm**, tương tự với đường \(O\to D\to H\).

Không được d-separated chỉ có nghĩa **đồ thị không bảo đảm độc lập**. Một số CPT đặc biệt vẫn có thể tạo ra độc lập định lượng tình cờ.

### Đáp án Bài tập 3

\[
P(D=1)=0{,}60,\qquad
P(K=1\mid D=1)=0{,}80,\qquad
P(K=1\mid D=1,O=1)=\frac{0{,}27}{0{,}37}\approx0{,}7297.
\]

Ta biết người học đã đạt bài. Nếu sau đó còn biết đã ôn tập, một phần khả năng đạt bài được “giải thích” bằng ôn tập, nên bằng chứng gián tiếp cho kiến thức nền **giảm** so với trường hợp chỉ quan sát kết quả. Đây là explaining away, không có nghĩa ôn tập làm giảm kiến thức nền.

### Đáp án Bài tập 4

- MLE: \(12/20=0{,}60\).
- Với \(\alpha=1\): \((12+1)/(20+2)=13/22\approx0{,}5909\).
- Cấu hình không xuất hiện có mẫu số 0 nên tần suất MLE không xác định; có thể dùng prior/làm mượt, ràng buộc chia sẻ tham số hoặc bổ sung dữ liệu đáng tin, tùy bài toán.
- Tham số **không được fit trên tập test cuối**; test dùng đánh giá sau khi cấu trúc và quy trình học đã được chốt.

### Đáp án Bài tập 5

- Có thể dùng số buổi ôn tập **đã xảy ra trước hoặc tại \(t\)** và kết quả bài kiểm tra **đã công bố tại \(t\)**; không dùng số lần gửi yêu cầu hỗ trợ từ \(t+1\) đến \(t+7\) làm đầu vào để dự đoán chính nhãn này.
- Baseline có thể là tỷ lệ gửi yêu cầu hỗ trợ ở train. Dùng **Brier score** hoặc **log loss**; kiểm tra hiệu chuẩn bằng cách nhóm các dự đoán vào những khoảng xác suất rồi so tần suất xảy ra thực tế, có số mẫu đủ lớn.
- Chọn mẫu chỉ từ người đạt tức là **điều kiện hóa lên collider \(D\)** trong mạng \(K\to D\leftarrow O\), có thể tạo quan hệ phụ thuộc giữa \(K\) và \(O\) dù trước đó chúng độc lập trong mô hình.
- Không thể chứng minh hiệu ứng nhân quả chỉ bằng mạng xác suất từ dữ liệu quan sát. Cần giả định nhân quả thích hợp, kiểm soát biến gây nhiễu và khi khả thi có thể dùng thiết kế can thiệp hoặc thí nghiệm ngẫu nhiên được phê duyệt.

## 17. Checklist trước khi sử dụng mạng Bayes

1. **Đúng câu hỏi:** đang dự đoán, giải thích bằng chứng, hay muốn suy luận can thiệp?
2. **Biến được định nghĩa rõ:** giá trị, đơn vị, thời điểm quan sát, dữ liệu thiếu và các biến ẩn có khả năng quan trọng.
3. **Đồ thị là DAG:** không có chu trình có hướng; các cạnh và giả định độc lập được giải thích được.
4. **CPT hợp lệ:** đủ cấu hình cha, xác suất trong \([0,1]\), mỗi hàng cộng thành 1.
5. **D-separation đúng:** xem mọi đường đi, phân biệt non-collider với collider và hậu duệ của collider.
6. **Suy luận đúng:** cộng biên biến ẩn, chuẩn hóa hậu nghiệm, kiểm tra bằng ví dụ nhỏ tính tay.
7. **Phân biệt xác suất và nhân quả:** không gán ý nghĩa can thiệp cho liên hệ quan sát khi thiếu giả định.
8. **Chọn phép tính phù hợp:** liệt kê cho mạng nhỏ; khử biến hoặc suy luận xấp xỉ cho bài toán lớn, có kiểm soát chi phí và sai số.
9. **Đánh giá trên dữ liệu mới:** so baseline, đo log loss/Brier/calibration và kiểm tra drift theo thời gian.
10. **Ứng dụng cẩn trọng:** giữ khả năng truy vết dữ kiện, giải thích giả định và xử lý trường hợp kết quả thiếu chắc chắn.

**Bayesian network** biểu diễn một phân phối nhiều biến bằng **DAG và các phân phối cục bộ**, còn **độc lập có điều kiện** cho biết thông tin nào có thể được lược bỏ sau khi đã quan sát biến khác. Ba cấu trúc chuỗi, ngã ba và collider là nền tảng để dùng **d-separation** đúng; phép suy luận từ CPT giúp cập nhật mức tin tưởng khi có chứng cứ mới. Chất lượng của kết quả phụ thuộc vào **cấu trúc, dữ liệu, cách kiểm định và giả định đang sử dụng**, không chỉ vào việc phép tính xác suất được thực hiện chính xác.
