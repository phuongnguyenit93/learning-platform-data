# Xác suất có điều kiện, quy tắc Bayes và kỳ vọng

Xác suất giúp mô tả sự không chắc chắn; kỳ vọng giúp biến những kết quả có thể xảy ra thành một đại lượng có thể tối ưu và so sánh. Trong deep learning, hai ý tưởng này xuất hiện liên tục: mô hình ước lượng xác suất nhãn khi đã quan sát dữ liệu, cập nhật niềm tin khi có bằng chứng, và tối thiểu hóa tổn thất trung bình trên phân phối dữ liệu.

Bài học thuộc chương **Toán học nền tảng** của module **AI_DEEP_LEARNING**. Các ví dụ tập trung vào thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; qua đó liên hệ khái niệm toán học với việc chọn kiến trúc, biểu diễn dữ liệu, hàm mất mát và cách diễn giải kết quả thực nghiệm.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Tính và giải thích xác suất có điều kiện, xác suất đồng thời, quy tắc nhân và tính độc lập có điều kiện.
2. Dùng định luật xác suất toàn phần và quy tắc Bayes để suy ra xác suất sau khi quan sát dữ liệu.
3. Phân biệt prior, likelihood, evidence và posterior; hiểu vì sao xác suất nhãn hiếm dễ bị diễn giải sai.
4. Tính kỳ vọng, kỳ vọng có điều kiện và dùng định luật kỳ vọng toàn phần.
5. Giải thích vì sao cross-entropy, MSE, empirical risk và mini-batch SGD gắn với kỳ vọng trên phân phối dữ liệu.
6. Chọn quyết định dựa trên chi phí dự kiến và đánh giá độ tin cậy của xác suất do mạng nơ-ron dự đoán.

## 2. Ngôn ngữ xác suất cơ bản

Một **phép thử ngẫu nhiên** có tập kết quả có thể xảy ra \(\Omega\), gọi là không gian mẫu. Một **biến cố** \(A \subseteq \Omega\) là tập kết quả thỏa điều kiện nào đó. Xác suất \(P(A)\) nằm trong khoảng từ 0 đến 1, với \(P(\Omega)=1\). Nếu \(A\) và \(B\) không thể xảy ra đồng thời thì \(P(A\cup B)=P(A)+P(B)\).

Ví dụ, với một ảnh sản phẩm được lấy ngẫu nhiên từ dây chuyền kiểm tra:

- \(D\): ảnh chứa sản phẩm lỗi.
- \(+\): hệ thống phát cảnh báo.
- \(P(D)\): tỷ lệ sản phẩm lỗi trong phân phối đang xét.
- \(P(+)\): tỷ lệ ảnh được hệ thống cảnh báo.

Ký hiệu \(P(D,+)\) hoặc \(P(D\cap +)\) là xác suất **cả hai** điều kiện cùng đúng. Nó khác với \(P(+\mid D)\), là xác suất cảnh báo **khi đã biết** sản phẩm có lỗi.

### 2.1. Biến ngẫu nhiên rời rạc và liên tục

Một biến ngẫu nhiên \(X\) ánh xạ kết quả của phép thử thành giá trị.

- Với \(X\) rời rạc, hàm khối xác suất \(p_X(x)=P(X=x)\) thỏa \(\sum_x p_X(x)=1\).
- Với \(X\) liên tục, mật độ \(p_X(x)\) thỏa \(\int p_X(x)\,dx=1\) và \(P(a\le X\le b)=\int_a^b p_X(x)\,dx\). Giá trị \(p_X(x)\) là **mật độ**, không phải xác suất tại một điểm; mật độ có thể lớn hơn 1.
- Với dữ liệu nhiều chiều như ảnh hay embedding, \(X\) có thể là một vector hoặc tensor; các công thức xác suất vẫn áp dụng nếu ta dùng đúng phân phối, tổng hoặc tích phân.

Trong các biểu thức ở phần sau, \(P(A)\) dùng cho biến cố, còn \(p(x)\), \(p(y\mid x)\) có thể là khối xác suất hoặc mật độ tùy kiểu biến. Đối với nhãn phân loại \(Y\), \(p(y\mid x)\) là xác suất của từng lớp khi đã quan sát đầu vào \(x\).

## 3. Xác suất có điều kiện

### 3.1. Định nghĩa và ý nghĩa

Nếu \(P(B)>0\), xác suất có điều kiện được định nghĩa là:

\[
\boxed{P(A\mid B)=\frac{P(A\cap B)}{P(B)}}
\]

Ta chỉ xét những trường hợp thuộc \(B\), rồi tính tỷ lệ trong số đó đồng thời thuộc \(A\). Điều kiện \(B\) thay đổi tập tham chiếu, do đó thường có \(P(A\mid B)\ne P(A)\).

Giả sử trong 1.000 ảnh có 100 ảnh lỗi. Hệ thống phát cảnh báo cho 90 ảnh lỗi và 90 ảnh không lỗi. Khi đó:

| Nhãn thật | Có cảnh báo \(+\) | Không cảnh báo \(-\) | Tổng |
|---|---:|---:|---:|
| Lỗi \(D\) | 90 | 10 | 100 |
| Không lỗi \(\neg D\) | 90 | 810 | 900 |
| Tổng | 180 | 820 | 1.000 |

Các đại lượng khác nhau:

\[
P(+\mid D)=\frac{90}{100}=0{,}90,\qquad
P(D\mid +)=\frac{90}{180}=0{,}50.
\]

Hệ thống phát hiện được 90% ảnh lỗi, nhưng chỉ một nửa cảnh báo là ảnh lỗi. **Độ nhạy** \(P(+\mid D)\) không đồng nghĩa **độ chính xác của cảnh báo dương tính** \(P(D\mid +)\) (precision).

### 3.2. Quy tắc nhân và phân rã phân phối

Biến đổi định nghĩa trên:

\[
P(A\cap B)=P(A\mid B)P(B)=P(B\mid A)P(A).
\]

Với hai biến ngẫu nhiên rời rạc:

\[
p(x,y)=p(y\mid x)p(x)=p(x\mid y)p(y).
\]

Với một dãy token, mẫu âm thanh hoặc chuỗi thời gian, quy tắc dây chuyền cho phép viết:

\[
p(x_1,\ldots,x_T)
=\prod_{t=1}^{T}p(x_t\mid x_1,\ldots,x_{t-1}).
\]

Đây là cơ sở xác suất của nhiều mô hình sinh tự hồi quy: dự đoán phần tử tiếp theo dựa trên các phần tử đã xuất hiện. Phân rã theo quy tắc dây chuyền **không** yêu cầu các phần tử độc lập.

### 3.3. Độc lập và độc lập có điều kiện

Hai biến cố \(A,B\) độc lập nếu:

\[
P(A\cap B)=P(A)P(B),
\]

tương đương \(P(A\mid B)=P(A)\) khi các mẫu số cần thiết khác 0.

Hai biến cố **độc lập có điều kiện theo \(C\)** khi:

\[
P(A\cap B\mid C)=P(A\mid C)P(B\mid C).
\]

Độc lập có điều kiện không nhất thiết kéo theo độc lập khi bỏ điều kiện. Ví dụ, hai dấu hiệu trên ảnh có thể phụ thuộc do cùng liên quan đến tình trạng lỗi, dù gần như độc lập sau khi đã biết loại lỗi. Giả định độc lập có điều kiện được dùng trong Naive Bayes, nhưng không tự động đúng với pixel, từ ngữ, mẫu âm thanh hay nút trên đồ thị.

**Lưu ý:** Nếu ta biết \(P(A\mid B)=0{,}8\), không thể kết luận \(P(B\mid A)=0{,}8\). Việc đảo chiều điều kiện cần đến quy tắc Bayes và xác suất nền.

## 4. Định luật xác suất toàn phần

Giả sử \(B_1,\ldots,B_K\) tạo thành một phân hoạch: các biến cố đôi một không giao nhau và hợp của chúng là \(\Omega\). Khi đó:

\[
\boxed{P(A)=\sum_{k=1}^{K}P(A\mid B_k)P(B_k)}
\]

(với các \(B_k\) có xác suất dương).

Đối với một bài toán phân loại nhị phân:

\[
P(+)=P(+\mid D)P(D)
     +P(+\mid\neg D)P(\neg D).
\]

Nói cách khác, tổng xác suất cảnh báo được đóng góp bởi cả ảnh lỗi lẫn ảnh bình thường. Định luật này tạo ra **mẫu số** để tính Bayes.

Trong trường hợp nhãn \(Y\) rời rạc và đặc trưng \(X\) liên tục, công thức tương ứng cho mật độ là:

\[
p(x)=\sum_y p(x\mid y)P(Y=y).
\]

## 5. Quy tắc Bayes: cập nhật niềm tin khi có bằng chứng

Từ hai cách viết xác suất đồng thời:

\[
P(A\mid B)P(B)=P(B\mid A)P(A),
\]

suy ra:

\[
\boxed{P(A\mid B)=\frac{P(B\mid A)P(A)}{P(B)}}.
\]

Khi áp dụng cho phân loại, đặt \(Y\) là nhãn và \(X=x\) là đầu vào đã quan sát:

\[
\boxed{
p(y\mid x)=
\frac{p(x\mid y)P(Y=y)}
{\sum_{y'}p(x\mid y')P(Y=y')}
}
\]

| Thành phần | Ký hiệu | Cách hiểu trong nhận dạng ảnh |
|---|---|---|
| Prior | \(P(Y=y)\) | Xác suất lớp trước khi xem ảnh cụ thể |
| Likelihood | \(p(x\mid y)\) | Dữ liệu ảnh \(x\) phù hợp đến mức nào nếu lớp là \(y\) |
| Evidence | \(p(x)\) | Mức độ phổ biến chung của dữ liệu \(x\); dùng để chuẩn hóa |
| Posterior | \(p(y\mid x)\) | Xác suất lớp sau khi đã xem ảnh |

Ta có thể nhớ: **posterior tỉ lệ với likelihood nhân prior**. Nếu dùng ký hiệu \(\propto\), phải nhớ hệ số chuẩn hóa để tổng xác suất các lớp bằng 1.

### 5.1. Ví dụ đầy đủ: lỗi hiếm trong kiểm tra ảnh

Một dây chuyền có tỷ lệ sản phẩm lỗi \(P(D)=1\%=0{,}01\). Bộ phát hiện có:

- Độ nhạy \(P(+\mid D)=0{,}95\).
- Tỷ lệ cảnh báo sai \(P(+\mid\neg D)=0{,}05\).
- Tỷ lệ sản phẩm bình thường \(P(\neg D)=0{,}99\).

**Câu hỏi:** Khi hệ thống cảnh báo, xác suất sản phẩm thực sự lỗi là bao nhiêu?

Tính xác suất của cảnh báo trước:

\[
P(+)
=0{,}95(0{,}01)+0{,}05(0{,}99)
=0{,}0095+0{,}0495
=0{,}059.
\]

Áp dụng Bayes:

\[
P(D\mid +)
=\frac{0{,}95(0{,}01)}{0{,}059}
=\frac{0{,}0095}{0{,}059}
\approx 0{,}1610 = 16{,}10\%.
\]

Có thể kiểm tra bằng **tần suất tự nhiên** trên 10.000 sản phẩm:

| Nhóm | Số sản phẩm | Số được cảnh báo |
|---|---:|---:|
| Lỗi | 100 | 95 cảnh báo đúng |
| Bình thường | 9.900 | 495 cảnh báo sai |
| Tổng | 10.000 | 590 cảnh báo |

Trong 590 cảnh báo có 95 cảnh báo đúng, nên \(95/590\approx16{,}10\%\). Kết quả không mâu thuẫn với độ nhạy 95%: vì lỗi hiếm, số ảnh bình thường rất lớn và chỉ 5% cảnh báo sai cũng tạo ra nhiều trường hợp dương tính giả.

**Bài học cho deep learning:** Accuracy hay recall cao chưa đủ để kết luận một cảnh báo đáng tin. Với lớp hiếm cần theo dõi thêm precision, ma trận nhầm lẫn, đường cong precision–recall và phân bố nhãn ở môi trường triển khai.

### 5.2. Dạng odds và ảnh hưởng của prior

Đối với hai lớp \(D\) và \(\neg D\):

\[
\frac{P(D\mid x)}{P(\neg D\mid x)}
=
\frac{p(x\mid D)}{p(x\mid\neg D)}
\cdot
\frac{P(D)}{P(\neg D)}.
\]

Tức là **posterior odds = likelihood ratio × prior odds**. Đây là cách nhìn hữu ích khi tỷ lệ lớp thay đổi: cùng một bằng chứng có thể dẫn đến xác suất hậu nghiệm khác nhau nếu prior khác nhau.

Giả sử một mô hình đưa ra \(P_{\mathrm{old}}(D\mid x)=0{,}8\) trong môi trường có \(P_{\mathrm{old}}(D)=0{,}5\). Khi môi trường mới chỉ có \(P_{\mathrm{new}}(D)=0{,}1\), và **giả sử** \(p_{\mathrm{new}}(x\mid y)=p_{\mathrm{old}}(x\mid y)\), ta có:

\[
\text{odds}_{\mathrm{new}}
=\frac{0{,}8}{0{,}2}
 \cdot\frac{0{,}1/0{,}9}{0{,}5/0{,}5}
=\frac{4}{9},
\quad
P_{\mathrm{new}}(D\mid x)=\frac{4}{13}\approx0{,}3077.
\]

Chỉ thay đổi prior đã làm xác suất từ 80% xuống khoảng 30,77%. Công thức hiệu chỉnh này yêu cầu posterior cũ được ước lượng phù hợp và giả định **label shift** (phân phối \(p(x\mid y)\) giữ nguyên) đủ đúng; không nên dùng máy móc khi bản thân đặc trưng ảnh, âm thanh hoặc hành vi người dùng cũng đổi.

### 5.3. Nhiều quan sát và tính toán ổn định

Nếu có hai bằng chứng \(E_1,E_2\) **độc lập có điều kiện theo nhãn \(Y\)** thì:

\[
p(E_1,E_2\mid y)=p(E_1\mid y)p(E_2\mid y).
\]

Khi giả định này không đúng, phải dùng phân phối chung hoặc quy tắc dây chuyền, thay vì nhân hai likelihood một cách tùy tiện. Trong mô hình có nhiều chiều, nhân nhiều xác suất nhỏ có thể dẫn đến tràn số xuống 0. Cách tính thường dùng là cộng **log-likelihood** và chuẩn hóa trong log-space:

\[
\log p(y\mid x)
=s_y-\log\sum_{y'}e^{s_{y'}},
\qquad
s_y=\log p(x\mid y)+\log P(Y=y).
\]

Trong chương trình, phép chuẩn hóa log-sum-exp ổn định số sẽ đáng tin hơn việc tự tính các tích hoặc hàm mũ lớn/nhỏ.

## 6. Kỳ vọng: trung bình có trọng số theo xác suất

### 6.1. Định nghĩa

Kỳ vọng của biến ngẫu nhiên \(X\) (nếu tồn tại) là:

\[
\boxed{
\mathbb{E}[X]=
\begin{cases}
\sum_x x\,p_X(x), & X\text{ rời rạc},\\[4pt]
\int x\,p_X(x)\,dx, & X\text{ liên tục}.
\end{cases}
}
\]

Kỳ vọng là trung bình theo **phân phối**, không nhất thiết là giá trị mà một mẫu đơn lẻ có thể nhận.

Ví dụ, mỗi ảnh độc lập có xác suất lỗi \(0{,}05\). Nếu \(Z_i\) là chỉ báo ảnh thứ \(i\) có lỗi (\(Z_i=1\) khi lỗi, ngược lại bằng 0), số ảnh lỗi \(S=\sum_{i=1}^{64}Z_i\) có:

\[
\mathbb{E}[S]
=\sum_{i=1}^{64}\mathbb{E}[Z_i]
=64(0{,}05)=3{,}2.
\]

Một batch cụ thể không thể có 3,2 ảnh lỗi; đây là trung bình qua nhiều batch. **Tính tuyến tính của kỳ vọng** không yêu cầu các \(Z_i\) độc lập, dù giả định độc lập giúp mô tả phân phối của \(S\).

### 6.2. Các tính chất quan trọng

Với các hằng số \(a,b\) và biến ngẫu nhiên có kỳ vọng hữu hạn:

\[
\mathbb{E}[aX+bY]=a\mathbb{E}[X]+b\mathbb{E}[Y].
\]

Tổng quát, \(\mathbb{E}[g(X)]\) được tính bằng cách lấy trung bình các giá trị \(g(x)\) theo xác suất của \(x\). Tuy nhiên, thường **không đúng** rằng:

\[
\mathbb{E}[g(X)]=g(\mathbb{E}[X])
\quad\text{hoặc}\quad
\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y].
\]

Đẳng thức thứ hai đúng khi \(X,Y\) độc lập và có kỳ vọng cần thiết; đẳng thức thứ nhất chỉ đúng trong một số điều kiện đặc biệt, chẳng hạn \(g\) là hàm affine.

Phương sai đo độ phân tán quanh kỳ vọng:

\[
\operatorname{Var}(X)=\mathbb{E}[(X-\mathbb{E}[X])^2].
\]

Hai mô hình có cùng loss trung bình vẫn có thể khác nhau về độ ổn định giữa các tập dữ liệu, seed huấn luyện hoặc nhóm người dùng; vì vậy nên xem thêm phương sai hoặc khoảng tin cậy trong thực nghiệm.

### 6.3. Kỳ vọng có điều kiện

Với \(X=x\) đã biết, kỳ vọng có điều kiện của \(Y\) là:

\[
\mathbb{E}[Y\mid X=x]
=
\sum_y y\,p(y\mid x)
\]

nếu \(Y\) rời rạc; thay tổng bằng tích phân nếu \(Y\) liên tục. Khi chưa cố định \(x\), \(\mathbb{E}[Y\mid X]\) là một **hàm của biến ngẫu nhiên \(X\)**, nên chính nó cũng là biến ngẫu nhiên.

Ví dụ, mô hình dự báo thời gian còn lại để hoàn thành một tác vụ. Sau khi biết lịch sử hệ thống \(X=x\), mô hình có phân phối:

| Thời gian \(Y\) (phút) | 2 | 4 | 8 |
|---|---:|---:|---:|
| \(P(Y\mid X=x)\) | 0,2 | 0,5 | 0,3 |

Dự báo theo kỳ vọng là:

\[
\mathbb{E}[Y\mid X=x]
=2(0{,}2)+4(0{,}5)+8(0{,}3)=4{,}8\text{ phút}.
\]

Giá trị 4,8 có thể không xuất hiện trong ba kết quả rời rạc, nhưng vẫn có ý nghĩa là trung bình dự đoán.

### 6.4. Định luật kỳ vọng toàn phần

Nếu điều kiện hóa theo \(X\) rồi lấy kỳ vọng trên \(X\), ta thu được:

\[
\boxed{
\mathbb{E}[Y]
=\mathbb{E}_X\big[\mathbb{E}[Y\mid X]\big].
}
\]

Với \(X\) rời rạc, công thức là:

\[
\mathbb{E}[Y]
=\sum_x P(X=x)\mathbb{E}[Y\mid X=x].
\]

Chẳng hạn một mô hình có loss trung bình 0,2 trên nhóm dữ liệu A (chiếm 70%) và 0,8 trên nhóm B (chiếm 30%). Loss kỳ vọng toàn bộ là:

\[
0{,}7(0{,}2)+0{,}3(0{,}8)=0{,}38.
\]

Nếu chỉ báo cáo trung bình không trọng số của hai nhóm, \((0{,}2+0{,}8)/2=0{,}5\), ta đang trả lời câu hỏi khác: trung bình theo **hai nhóm được gán trọng số bằng nhau**.

Một hệ quả nâng cao, gọi là định luật phương sai toàn phần, là:

\[
\operatorname{Var}(Y)
=\mathbb{E}[\operatorname{Var}(Y\mid X)]
+\operatorname{Var}(\mathbb{E}[Y\mid X]).
\]

Phương sai tổng bao gồm độ bất định còn lại sau khi biết \(X\), cộng với sự khác biệt giữa các giá trị kỳ vọng có điều kiện.

## 7. Từ kỳ vọng tới hàm mất mát trong deep learning

### 7.1. Population risk và empirical risk

Ký hiệu \((X,Y)\sim p_{\mathrm{data}}\) là một cặp dữ liệu và nhãn tuân theo phân phối mục tiêu. Mô hình \(f_\theta\) có tham số \(\theta\), hàm mất mát \(\ell(f_\theta(X),Y)\).

Mục tiêu lý tưởng là **rủi ro kỳ vọng**:

\[
R(\theta)
=\mathbb{E}_{(X,Y)\sim p_{\mathrm{data}}}
  [\ell(f_\theta(X),Y)].
\]

Do không biết toàn bộ phân phối dữ liệu, ta dùng tập huấn luyện gồm \(N\) mẫu để tính **rủi ro thực nghiệm**:

\[
\widehat{R}_N(\theta)
=\frac{1}{N}\sum_{i=1}^{N}
  \ell(f_\theta(x_i),y_i).
\]

Giá trị \(\widehat R_N\) phụ thuộc mẫu và cách lấy mẫu. Giảm training loss không bảo đảm giảm population risk trên dữ liệu triển khai, nhất là khi dữ liệu bị lệch nhãn, trùng lặp hoặc thay đổi theo thời gian. Đánh giá trên tập kiểm thử đại diện là bước kiểm tra thiết yếu.

### 7.2. Vì sao mini-batch gradient descent hoạt động?

Với batch \(B\) gồm \(m\) ví dụ được lấy ngẫu nhiên đều từ tập huấn luyện:

\[
\widehat g_B
=\frac{1}{m}\sum_{i\in B}
  \nabla_\theta\ell(f_\theta(x_i),y_i).
\]

Khi cách lấy mẫu phù hợp, gradient batch là ước lượng không chệch của gradient rủi ro thực nghiệm:

\[
\mathbb{E}_{B}[\widehat g_B]
=\nabla_\theta\widehat R_N(\theta).
\]

Để liên hệ với gradient của population risk, còn cần giả định dữ liệu huấn luyện đại diện cho \(p_{\mathrm{data}}\) và có thể hoán đổi đạo hàm với kỳ vọng khi cần. Batch nhỏ thường có gradient nhiễu hơn; batch lớn giảm một phần nhiễu lấy mẫu nhưng tăng chi phí tính toán/bộ nhớ. Vì vậy nên so sánh chiến lược batch và tối ưu bằng kết quả thực nghiệm, không chỉ dựa trên một công thức.

### 7.3. Cross-entropy là kỳ vọng của negative log-likelihood

Một bộ phân loại dự đoán phân phối \(q_\theta(y\mid x)\) trên \(K\) lớp. Với nhãn thật \(y\), mất mát negative log-likelihood là:

\[
\ell_{\mathrm{CE}}(x,y;\theta)
=-\log q_\theta(y\mid x).
\]

Nếu mạng tạo logits \(z_1,\ldots,z_K\), softmax cho:

\[
q_\theta(k\mid x)
=\frac{e^{z_k}}{\sum_{j=1}^{K}e^{z_j}}.
\]

Trong bài toán nhiều lớp loại trừ nhau, cross-entropy trên một mẫu bằng:

\[
-\sum_{k=1}^{K}\mathbf{1}[y=k]\log q_\theta(k\mid x)
=-\log q_\theta(y\mid x).
\]

Lấy kỳ vọng theo nhãn thật có điều kiện trên \(x\):

\[
\mathbb{E}_{Y\mid X=x}[-\log q_\theta(Y\mid x)]
=-\sum_y p(y\mid x)\log q_\theta(y\mid x).
\]

Với phân phối thật \(p\) cố định, kỳ vọng này đạt giá trị nhỏ nhất khi \(q_\theta(\cdot\mid x)=p(\cdot\mid x)\) (nếu mô hình có khả năng biểu diễn phân phối đó). Đó là lý do cross-entropy khuyến khích mô hình học xác suất có điều kiện phù hợp với dữ liệu, thay vì chỉ cho ra thứ hạng lớp.

Với hai lớp, nếu \(p=P(Y=1\mid x)\) và mô hình dự đoán \(q\), loss kỳ vọng là:

\[
L(q)=-p\log q-(1-p)\log(1-q).
\]

Đạo hàm với \(0<q<1\):

\[
\frac{dL}{dq}=-\frac{p}{q}+\frac{1-p}{1-q}
=\frac{q-p}{q(1-q)}.
\]

Giá trị tối ưu là \(q=p\), kể cả ở giới hạn biên tương ứng khi \(p=0\) hoặc \(1\). Tuy vậy, mô hình học từ tập hữu hạn, bị giới hạn kiến trúc và có thể bị đổi phân phối, nên xác suất dự đoán thực tế vẫn có thể **chưa được hiệu chuẩn**.

### 7.4. Vì sao MSE dự đoán kỳ vọng có điều kiện?

Trong hồi quy, nếu dùng bình phương sai số và chọn một số \(a\) để dự đoán khi đã biết \(X=x\):

\[
L(a\mid x)=\mathbb{E}[(Y-a)^2\mid X=x].
\]

Khai triển theo \(\mu(x)=\mathbb{E}[Y\mid X=x]\):

\[
L(a\mid x)
=\operatorname{Var}(Y\mid X=x)+(a-\mu(x))^2.
\]

Hạng đầu không phụ thuộc \(a\), nên lựa chọn tối ưu là:

\[
\boxed{a^*(x)=\mathbb{E}[Y\mid X=x]}.
\]

Vì vậy, hồi quy với MSE có xu hướng học **trung bình có điều kiện**. Nếu mục tiêu là phân vị, độ bất định hoặc dự báo nhiều khả năng tương lai, cần cân nhắc loss/phân phối dự báo phù hợp thay vì giả định một điểm trung bình mô tả đủ mọi trường hợp.

## 8. Ra quyết định tối ưu theo chi phí kỳ vọng

Mô hình dự đoán xác suất; hệ thống vận hành phải chọn **hành động**. Hai việc liên quan nhưng không đồng nhất.

Trong phân loại nhị phân, đặt \(p=P(Y=1\mid x)\), với hai hành động:

- Dự đoán dương: trả chi phí \(C_{\mathrm{FP}}\) nếu thực tế âm.
- Dự đoán âm: trả chi phí \(C_{\mathrm{FN}}\) nếu thực tế dương.

Giả sử dự đoán đúng có chi phí 0. Chi phí kỳ vọng của mỗi lựa chọn:

\[
R(+\mid x)=C_{\mathrm{FP}}(1-p),
\qquad
R(-\mid x)=C_{\mathrm{FN}}p.
\]

Chọn dương khi \(R(+\mid x)<R(-\mid x)\), tức là:

\[
\boxed{p>\frac{C_{\mathrm{FP}}}{C_{\mathrm{FP}}+C_{\mathrm{FN}}}}.
\]

Nếu hai chi phí bằng nhau, ngưỡng tối ưu theo mô hình này là 0,5. Nếu bỏ sót lỗi tốn kém hơn cảnh báo sai, ngưỡng giảm xuống.

Ví dụ: \(p=0{,}30\), \(C_{\mathrm{FP}}=2\), \(C_{\mathrm{FN}}=8\):

\[
\text{Ngưỡng}=\frac{2}{2+8}=0{,}2,\quad
R(+\mid x)=2(0{,}7)=1{,}4,\quad
R(-\mid x)=8(0{,}3)=2{,}4.
\]

Theo chi phí đã định, hệ thống nên cảnh báo dù xác suất lỗi chỉ 30%. Nếu có thêm chi phí cho dự đoán đúng hoặc nhiều hành động hơn, cần lập bảng chi phí đầy đủ và chọn hành động có **kỳ vọng chi phí nhỏ nhất**.

## 9. Các ngữ cảnh deep learning thường gặp

| Loại dữ liệu và mô hình | Đại lượng xác suất có điều kiện | Kỳ vọng/loss hoặc câu hỏi đánh giá |
|---|---|---|
| Ảnh: CNN, Vision Transformer | \(q_\theta(\text{loại lỗi}\mid\text{ảnh})\) | Cross-entropy, precision lớp hiếm, rủi ro theo chi phí |
| Văn bản: Transformer sinh văn bản | \(q_\theta(\text{token tiếp theo}\mid\text{các token trước})\) | Negative log-likelihood kỳ vọng trên các vị trí/token |
| Âm thanh: nhận dạng tiếng nói | \(q_\theta(\text{chuỗi ký tự}\mid\text{tín hiệu})\) | Loss theo chuỗi; đánh giá lỗi nhận dạng và sự thay đổi môi trường |
| Chuỗi thời gian: dự báo | \(p(Y_{t+1}\mid X_{1:t})\) | MSE nếu dự báo trung bình; pinball loss nếu dự báo phân vị |
| Đồ thị: GNN phân loại nút | \(q_\theta(Y_v\mid X,G)\) | Loss trung bình trên nút được lấy mẫu và mức đại diện của tập nút |

Dù kiến trúc khác nhau, phép phân biệt **phân phối dữ liệu thật** \(p_{\mathrm{data}}\) và **phân phối do mô hình dự đoán** \(q_\theta\) luôn quan trọng. Mạng nơ-ron thường học trực tiếp \(q_\theta(y\mid x)\), nên không nhất thiết phải xây một mô hình tường minh của \(p(x\mid y)\) để dùng cross-entropy. Quy tắc Bayes vẫn là nền tảng để giải thích xác suất, prior và thay đổi môi trường.

## 10. Ví dụ mã PyTorch

Đoạn mã dưới đây minh họa trực tiếp phép tính Bayes bằng số thực và loss negative log-likelihood cho dự đoán nhiều lớp. Đây là hai phép tính độc lập: Bayes ở phần đầu dùng các tỷ lệ đã biết, còn cross-entropy ở phần sau huấn luyện một mô hình phân loại từ logits.

~~~python
import torch
import torch.nn.functional as F

# 1) Posterior cho lớp lỗi hiếm
prior_defect = 0.01
sensitivity = 0.95          # P(alert | defect)
false_positive_rate = 0.05  # P(alert | normal)

p_alert = (
    sensitivity * prior_defect
    + false_positive_rate * (1.0 - prior_defect)
)
p_defect_given_alert = sensitivity * prior_defect / p_alert

print(f"P(defect | alert) = {p_defect_given_alert:.4f}")
# 0.1610

# 2) Cross-entropy của ba mẫu, mỗi mẫu có ba lớp
logits = torch.tensor([
    [2.1, 0.4, -0.2],
    [0.2, 1.5,  0.3],
    [0.1, 0.7,  1.8],
], dtype=torch.float32)

labels = torch.tensor([0, 1, 2], dtype=torch.long)
loss = F.cross_entropy(logits, labels)  # nhận logits, không phải softmax

probabilities = torch.softmax(logits, dim=1)
print(probabilities)
print(f"Mean negative log-likelihood = {loss.item():.4f}")
~~~

Trong thực tế, dùng hàm cross-entropy nhận logits trực tiếp sẽ ổn định số hơn việc tự lấy softmax rồi log. Đối với bài toán nhị phân với một logit, PyTorch cung cấp BCEWithLogitsLoss vì lý do ổn định tương tự.

## 11. Những nhầm lẫn và giới hạn cần kiểm tra

1. **Đảo chiều điều kiện:** \(P(A\mid B)\) và \(P(B\mid A)\) thường khác nhau; phải tính prior và evidence khi dùng Bayes.
2. **Lấy xác suất làm mật độ:** với biến liên tục, \(p(x)\) là mật độ; xác suất của khoảng/tập được tính bằng tích phân.
3. **Mặc định độc lập:** quy tắc nhân và quy tắc dây chuyền luôn hợp lệ khi biểu thức được xác định, còn thay phân phối chung bằng tích biên chỉ hợp lệ khi có tính độc lập thích hợp.
4. **Đồng nhất softmax với xác suất đã hiệu chuẩn:** softmax tạo các số không âm có tổng bằng 1, nhưng kết quả có thể quá tự tin; cần kiểm tra calibration, log-loss hoặc Brier score trên dữ liệu phù hợp.
5. **Đánh đồng train loss và rủi ro triển khai:** empirical risk phản ánh tập và cách lấy mẫu; sự thay đổi prior, đặc trưng hay điều kiện thu thập dữ liệu có thể làm sai lệch kết luận.
6. **Hiểu kỳ vọng là kết quả chắc chắn:** kỳ vọng 3,2 lỗi mỗi batch không có nghĩa batch nào cũng có 3 hoặc 4 lỗi; cần xem cả độ phân tán và các sự kiện hiếm.
7. **Chọn ngưỡng mặc định cho mọi trường hợp:** ngưỡng 0,5 chỉ được suy ra trong mô hình chi phí đối xứng cụ thể; khi chi phí khác nhau cần tối ưu hành động theo rủi ro kỳ vọng.

## 12. Tự luyện tập và đối chiếu

**Bài 1 — Cảnh báo âm thanh hiếm.** Một hệ thống phát hiện sự kiện âm thanh bất thường với tỷ lệ xuất hiện 2%. Xác suất phát hiện đúng là 90%, còn xác suất cảnh báo sai trên âm thanh bình thường là 2%. Tính xác suất âm thanh thực sự bất thường khi hệ thống cảnh báo.

**Bài 2 — Số ví dụ dương kỳ vọng.** Một tập ảnh có 5% ảnh lỗi. Nếu lấy batch 64 ảnh cùng phân phối, kỳ vọng số ảnh lỗi là bao nhiêu? Giá trị này có bắt buộc xuất hiện trong một batch không?

**Bài 3 — Ra quyết định theo chi phí.** Một mô hình dự báo xác suất lỗi là 30%. Chi phí cảnh báo sai là 2 đơn vị và chi phí bỏ sót lỗi là 8 đơn vị. Tính ngưỡng tối ưu theo chi phí và chọn hành động.

**Bài 4 — Trung bình theo nhóm.** Nhóm A chiếm 80% dữ liệu, có loss trung bình 0,1. Nhóm B chiếm 20%, có loss trung bình 0,9. Tính loss kỳ vọng của toàn bộ dữ liệu và giải thích vì sao không dùng trung bình số học 0,5 của hai loss nhóm.

<details>
<summary>Đáp án tự đối chiếu</summary>

1. \(P(\text{bất thường}\mid +)=\dfrac{0{,}90(0{,}02)}{0{,}90(0{,}02)+0{,}02(0{,}98)}=\dfrac{0{,}018}{0{,}0376}\approx47{,}87\%\).
2. \(\mathbb E[S]=64(0{,}05)=3{,}2\) ảnh. Một batch có số ảnh lỗi nguyên và có thể khác 3 hoặc 4.
3. Ngưỡng \(2/(2+8)=0{,}2\). Với \(p=0{,}3\), chi phí kỳ vọng khi cảnh báo là \(2(0{,}7)=1{,}4\), thấp hơn \(8(0{,}3)=2{,}4\); chọn cảnh báo.
4. Loss kỳ vọng là \(0{,}8(0{,}1)+0{,}2(0{,}9)=0{,}26\). Giá trị 0,5 là trung bình của hai nhóm được gán trọng số bằng nhau, không phản ánh tỷ lệ mẫu 80%–20%.

</details>

## 13. Bảng công thức ghi nhớ

| Nội dung | Công thức | Điều kiện cần chú ý |
|---|---|---|
| Có điều kiện | \(P(A\mid B)=P(A\cap B)/P(B)\) | \(P(B)>0\) |
| Quy tắc nhân | \(P(A\cap B)=P(A\mid B)P(B)\) | Điều kiện được xác định |
| Toàn phần | \(P(A)=\sum_k P(A\mid B_k)P(B_k)\) | \(\{B_k\}\) là phân hoạch |
| Bayes | \(P(A\mid B)=P(B\mid A)P(A)/P(B)\) | \(P(B)>0\) |
| Kỳ vọng rời rạc | \(\mathbb E[X]=\sum_x xp(x)\) | Kỳ vọng tồn tại |
| Kỳ vọng toàn phần | \(\mathbb E[Y]=\mathbb E[\mathbb E[Y\mid X]]\) | Kỳ vọng hữu hạn |
| Rủi ro dự đoán | \(R(\theta)=\mathbb E[\ell(f_\theta(X),Y)]\) | Xác định phân phối mục tiêu |
| Phân loại nhị phân theo chi phí | \(p>C_{\mathrm{FP}}/(C_{\mathrm{FP}}+C_{\mathrm{FN}})\) | Hai hành động, dự đoán đúng có chi phí 0 |
| Dự đoán tối ưu theo MSE | \(f^*(x)=\mathbb E[Y\mid X=x]\) | Kỳ vọng bình phương hữu hạn |

Điểm nối các phần là: **xác suất có điều kiện** mô tả điều ta biết sau khi quan sát dữ liệu; **Bayes** giải thích cách bằng chứng và prior kết hợp; **kỳ vọng** đưa các khả năng và tổn thất về một mục tiêu trung bình để học, đánh giá và ra quyết định.
