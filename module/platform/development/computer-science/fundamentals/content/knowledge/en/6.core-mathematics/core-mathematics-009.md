# Xác suất, xác suất có điều kiện và tính độc lập

Một chương trình có thể trả lời chính xác “2 + 3 = 5”, nhưng nhiều bài toán thực tế không có kết quả chắc chắn như vậy. Mạng có thể mất gói tin, cảm biến có thể đo sai, người dùng có thể không nhấp vào một gợi ý, và hệ thống phát hiện gian lận có thể cảnh báo nhầm. **Xác suất** cung cấp ngôn ngữ toán học để mô tả, kết hợp và cập nhật sự không chắc chắn ấy.

Ba khái niệm đặc biệt quan trọng là **xác suất của một biến cố**, **xác suất có điều kiện khi đã biết thông tin mới**, và **tính độc lập giữa các biến cố**. Nắm vững chúng giúp tránh những lỗi phổ biến như cho rằng “xét nghiệm chính xác 90%” nghĩa là “90% cảnh báo đều đúng”, hoặc cho rằng hai lỗi xảy ra trong hai thành phần khác nhau thì nhất định độc lập.

Đây là kiến thức toán học cốt lõi của khoa học máy tính, kết nối tư duy tính toán, biểu diễn dữ liệu, logic, thuật toán, độ phức tạp, hệ điều hành, mạng, cơ sở dữ liệu và việc ra quyết định dựa trên dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả phép thử, không gian mẫu, biến cố và xác suất; nhận biết điều kiện cần để dùng phép đếm trường hợp đồng khả năng.
2. Sử dụng quy tắc cộng, quy tắc nhân, xác suất của biến cố đối và xác suất có điều kiện.
3. Áp dụng công thức xác suất toàn phần và định lý Bayes, giải thích ý nghĩa của tỷ lệ nền (*base rate*).
4. Kiểm tra hai biến cố có độc lập hay không; phân biệt độc lập với xung khắc.
5. Phân biệt độc lập từng đôi, độc lập đồng thời và độc lập có điều kiện.
6. Chuyển công thức thành ví dụ Python, kiểm tra giả định và phát hiện sai sót khi ước lượng xác suất từ dữ liệu thực tế.

## 1. Phép thử, không gian mẫu và biến cố

**Phép thử ngẫu nhiên** (*random experiment*) là một quá trình mà ta xác định được các khả năng có thể xảy ra nhưng chưa biết trước kết quả cụ thể. Mỗi kết quả đơn lẻ gọi là **kết quả sơ cấp** (*outcome*).

**Không gian mẫu**, ký hiệu \(\Omega\), là tập các kết quả có thể xảy ra. **Biến cố** (*event*) là một tập con của \(\Omega\). Biến cố xảy ra khi kết quả thực tế thuộc tập con đó.

Ví dụ gieo một con xúc xắc sáu mặt **cân bằng**, các mặt được đánh số từ 1 đến 6:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Đặt:

- \(A=\{2,4,6\}\): “ra số chẵn”.
- \(B=\{4,5,6\}\): “ra số lớn hơn 3”.
- \(A\cap B=\{4,6\}\): “vừa chẵn vừa lớn hơn 3”.
- \(A\cup B=\{2,4,5,6\}\): “chẵn hoặc lớn hơn 3”.
- \(A^c=\{1,3,5\}\): “không chẵn”, với phần bù được lấy trong \(\Omega\).

Do giả định sáu mặt có cùng xác suất, \(P(A)=3/6=1/2\) và \(P(B)=3/6=1/2\).

### 1.1. Những quy tắc cơ bản của xác suất

Với một mô hình xác suất hợp lệ:

1. Mọi biến cố \(A\) có \(0\le P(A)\le 1\).
2. \(P(\Omega)=1\) và \(P(\varnothing)=0\).
3. Với các biến cố **xung khắc** \(A,B\), nghĩa là \(A\cap B=\varnothing\), ta có \(P(A\cup B)=P(A)+P(B)\).
4. Với một họ đếm được các biến cố đôi một xung khắc, xác suất của hợp bằng tổng các xác suất (*tính cộng đếm được*).

Ba tiên đề nền tảng thường được phát biểu là **không âm**, **chuẩn hóa** và **cộng đếm được**. Từ đó suy ra các quy tắc hữu ích khác.

Trong một **không gian mẫu hữu hạn đồng khả năng**:

\[
P(A)=\frac{\text{số kết quả thuộc }A}
{\text{tổng số kết quả có thể xảy ra}}.
\]

**Cảnh báo về giả định:** công thức đếm này chỉ trực tiếp đúng khi các kết quả sơ cấp **đồng khả năng**. Với một xúc xắc lệch, các mặt có xác suất khác nhau và phải cộng xác suất từng mặt thay vì lấy tỷ lệ số mặt.

### 1.2. Xác suất không phải “mức chắc chắn tuyệt đối”

Xác suất 0,2 là một con số của **mô hình** về một biến cố; không có nghĩa cứ đúng năm lần thử thì biến cố chắc chắn xuất hiện đúng một lần. Với nhiều lần thử độc lập có cùng phân phối, tần suất quan sát thường tiến gần xác suất khi số lần thử lớn, nhưng các chuỗi ngắn có thể dao động đáng kể.

Trong phần này, ta chủ yếu làm việc với **biến cố rời rạc** và những xác suất đã được xác định rõ. Với biến liên tục, một kết quả chính xác có thể có xác suất bằng 0 mà vẫn là giá trị có thể xuất hiện; khi đó cách mô tả xác suất theo khoảng và mật độ sẽ phù hợp hơn.

## 2. Cộng, bù và các phép toán trên biến cố

Các phép toán tập hợp tương ứng với những điều kiện logic rất quen thuộc:

| Phép toán biến cố | Logic tương ứng | Ý nghĩa |
| --- | --- | --- |
| \(A\cap B\) | A **và** B | Cả hai đều xảy ra |
| \(A\cup B\) | A **hoặc** B, theo nghĩa bao hàm | Ít nhất một biến cố xảy ra |
| \(A^c\) | **không** A | A không xảy ra |
| \(A\setminus B\) | A và không B | A xảy ra nhưng B không xảy ra |

### 2.1. Xác suất biến cố đối

\[
P(A^c)=1-P(A).
\]

Ví dụ xác suất **không** ra số chẵn là \(1-1/2=1/2\).

Quy tắc bù đặc biệt có ích khi biến cố cần tính phức tạp, nhưng biến cố đối đơn giản hơn. Chẳng hạn “trong ba lần gieo có **ít nhất một** mặt 6” có thể tính bằng “không lần nào ra mặt 6”, nếu các lần gieo độc lập:

\[
P(\text{ít nhất một lần ra 6})
=1-\left(\frac56\right)^3
=\frac{91}{216}\approx 42{,}13\%.
\]

Lũy thừa trong phép tính trên dựa vào **giả định các lần gieo độc lập**; không nên sử dụng nếu các lần thử ảnh hưởng lẫn nhau.

### 2.2. Công thức cộng tổng quát

Với hai biến cố bất kỳ:

\[
\boxed{P(A\cup B)=P(A)+P(B)-P(A\cap B).}
\]

Ta phải trừ phần giao vì khi cộng \(P(A)+P(B)\), những kết quả thuộc cả hai biến cố bị tính hai lần.

Ở ví dụ xúc xắc:

\[
P(A\cup B)=\frac36+\frac36-\frac26=\frac46=\frac23.
\]

Nếu A và B xung khắc, phần giao bằng 0 và công thức rút gọn thành phép cộng đơn giản. Nếu A và B có thể xảy ra đồng thời, bỏ thành phần giao sẽ dẫn đến đếm thừa.

## 3. Xác suất có điều kiện: biết thêm thông tin thì không gian thay đổi

**Xác suất có điều kiện**, ký hiệu \(P(A\mid B)\), là xác suất của A **khi đã biết B xảy ra**:

\[
\boxed{P(A\mid B)=\frac{P(A\cap B)}{P(B)}},
\qquad P(B)>0.
\]

Ý nghĩa trực giác: sau khi biết B, ta chỉ xét những kết quả nằm trong B. Trong số các kết quả được phép ấy, bao nhiêu kết quả đồng thời thuộc A?

### 3.1. Ví dụ cùng một con xúc xắc

Vẫn với \(A=\{2,4,6\}\) và \(B=\{4,5,6\}\):

\[
P(A)=\frac36=\frac12,
\quad
P(B)=\frac36=\frac12,
\quad
P(A\cap B)=\frac26=\frac13.
\]

Do đó:

\[
P(A\mid B)=\frac{2/6}{3/6}=\frac23.
\]

Trước khi biết kết quả lớn hơn 3, xác suất ra số chẵn là **1/2**. Sau khi biết kết quả chỉ có thể là 4, 5 hoặc 6, xác suất chẵn tăng lên **2/3**.

| Kết quả | Thuộc A: số chẵn? | Thuộc B: lớn hơn 3? | Còn được xét khi biết B? |
| ---: | :---: | :---: | :---: |
| 1 | Không | Không | Không |
| 2 | Có | Không | Không |
| 3 | Không | Không | Không |
| 4 | Có | Có | Có |
| 5 | Không | Có | Có |
| 6 | Có | Có | Có |

Ở đây B đóng vai trò **điều kiện**, không phải một biến cố độc lập được chọn ngẫu nhiên mới. Chúng ta vẫn đang mô hình hóa **cùng một lần gieo**.

### 3.2. Thứ tự trong ký hiệu có ý nghĩa

\(P(A\mid B)\) và \(P(B\mid A)\) thường **không bằng nhau**. Ví dụ trong một hệ thống:

- \(A\): “giao dịch là gian lận”.
- \(B\): “hệ thống phát cảnh báo”.

\(P(B\mid A)\) cho biết tỷ lệ cảnh báo **trong các giao dịch gian lận**; còn \(P(A\mid B)\) cho biết tỷ lệ gian lận **trong các giao dịch đã bị cảnh báo**. Hai câu hỏi khác nhau vì tập được dùng làm điều kiện khác nhau.

### 3.3. Khi điều kiện có xác suất bằng 0

Công thức tỷ số trên **không xác định nếu \(P(B)=0\)**. Không thể chia cho 0 rồi kết luận xác suất bằng 0 hoặc 1. Trong lý thuyết xác suất liên tục, việc điều kiện hóa theo một giá trị đơn có xác suất 0 đòi hỏi khái niệm phân phối có điều kiện hoặc mật độ phù hợp, vượt ngoài công thức sơ cấp này.

## 4. Quy tắc nhân và quy tắc dây chuyền

Sắp xếp lại công thức xác suất có điều kiện:

\[
\boxed{P(A\cap B)=P(B)\,P(A\mid B)}
=P(A)\,P(B\mid A).
\]

Đây là **quy tắc nhân**; nó đúng với mọi biến cố khi xác suất điều kiện ở vế được dùng là xác định. Không cần giả định hai biến cố độc lập.

### Ví dụ rút hai viên bi không hoàn lại

Một túi có **2 bi đỏ** và **1 bi xanh**. Rút ngẫu nhiên một viên rồi rút tiếp **không hoàn lại**:

- \(R_1\): lần đầu rút đỏ, \(P(R_1)=2/3\).
- Sau khi đã rút đỏ, còn một đỏ và một xanh, nên \(P(R_2\mid R_1)=1/2\).
- Xác suất cả hai lần đều đỏ:

\[
P(R_1\cap R_2)=\frac23\cdot\frac12=\frac13.
\]

Nếu nhầm hai lần rút độc lập và tính \((2/3)^2=4/9\), ta được đáp án sai vì viên bi đầu tiên đã làm thay đổi thành phần trong túi.

### Quy tắc dây chuyền cho nhiều biến cố

Với ba biến cố:

\[
P(A\cap B\cap C)=P(A)\,P(B\mid A)\,P(C\mid A\cap B),
\]

với điều kiện các xác suất có điều kiện được sử dụng đều xác định. Tổng quát, xác suất của một chuỗi kết quả có thể tách thành tích các xác suất điều kiện theo thứ tự.

**Quan trọng:** quy tắc dây chuyền **không** yêu cầu độc lập. Việc thay các xác suất điều kiện bằng xác suất biên chỉ hợp lệ khi các giả định độc lập tương ứng thực sự đúng.

## 5. Xác suất toàn phần: tính xác suất từ nhiều nhóm

Trong nhiều bài toán, dễ tính xác suất của biến cố A **trong từng nhóm** hơn là tính trực tiếp trên toàn bộ dân số.

Giả sử \(B_1,B_2,\ldots,B_k\) là các nhóm **đôi một xung khắc**, hợp của chúng là \(\Omega\), và mọi \(P(B_i)>0\). Khi đó:

\[
\boxed{P(A)=\sum_{i=1}^{k}P(A\mid B_i)P(B_i).}
\]

Đây là **định lý xác suất toàn phần** (*law of total probability*).

### Ví dụ hệ thống phát hiện giao dịch bất thường

Giả sử một hệ thống có mô hình thử nghiệm với các xác suất:

- \(F\): giao dịch thực sự gian lận, \(P(F)=1\%=0{,}01\).
- \(F^c\): giao dịch bình thường, \(P(F^c)=99\%=0{,}99\).
- \(C\): hệ thống phát cảnh báo.
- Tỷ lệ cảnh báo đúng trong nhóm gian lận: \(P(C\mid F)=90\%=0{,}90\).
- Tỷ lệ cảnh báo nhầm trong nhóm bình thường: \(P(C\mid F^c)=5\%=0{,}05\).

Hai nhóm gian lận và bình thường tạo thành một **phân hoạch**. Vì vậy:

\[
\begin{aligned}
P(C)
&=P(C\mid F)P(F)+P(C\mid F^c)P(F^c)\\
&=0{,}90\cdot0{,}01+0{,}05\cdot0{,}99\\
&=0{,}009+0{,}0495\\
&=0{,}0585=5{,}85\%.
\end{aligned}
\]

Nghĩa là trong mô hình này, **khoảng 5,85% giao dịch nhận cảnh báo**, dù chỉ **1% giao dịch thực sự gian lận**. Hai tỷ lệ này đo hai điều khác nhau.

## 6. Định lý Bayes: đảo chiều điều kiện một cách đúng đắn

**Định lý Bayes** giúp tính xác suất của một giả thuyết sau khi quan sát một bằng chứng:

\[
\boxed{P(F\mid C)=\frac{P(C\mid F)P(F)}{P(C)}},
\qquad P(C)>0.
\]

Thay số từ ví dụ trên:

\[
\begin{aligned}
P(F\mid C)
&=\frac{0{,}90\cdot0{,}01}{0{,}0585}\\
&=\frac{0{,}009}{0{,}0585}
=\frac{2}{13}\\
&\approx 0{,}153846=15{,}38\%.
\end{aligned}
\]

**Kết luận:** khi một giao dịch bị cảnh báo, xác suất nó thực sự gian lận trong mô hình này là khoảng **15,38%**, dù hệ thống bắt được 90% giao dịch gian lận.

### 6.1. Nhìn bằng số lượng thay vì chỉ công thức

Xét một **nhóm giả định 10.000 giao dịch**, với số lượng khớp chính xác các tỷ lệ trên để minh họa:

| Tình trạng thật | Có cảnh báo | Không cảnh báo | Tổng |
| --- | ---: | ---: | ---: |
| Gian lận | 90 | 10 | 100 |
| Bình thường | 495 | 9.405 | 9.900 |
| **Tổng** | **585** | **9.415** | **10.000** |

Trong **585** giao dịch bị cảnh báo:

- **90** giao dịch gian lận thật.
- **495** giao dịch bình thường bị cảnh báo nhầm.
- Tỷ lệ gian lận trong nhóm bị cảnh báo là \(90/585=2/13\approx15{,}38\%\).

Đây là một **minh họa số học có số đếm đúng bằng giá trị kỳ vọng**, không phải kết quả một lần lấy mẫu thực tế: dữ liệu ngẫu nhiên thật có thể dao động quanh các số lượng này.

### 6.2. Phân biệt các thước đo

| Thước đo | Công thức | Trong ví dụ |
| --- | --- | ---: |
| Tỷ lệ nền gian lận (*prevalence*) | \(P(F)\) | 1% |
| Độ nhạy (*sensitivity*, recall) | \(P(C\mid F)\) | 90% |
| Tỷ lệ dương tính giả | \(P(C\mid F^c)\) | 5% |
| Độ đặc hiệu (*specificity*) | \(P(C^c\mid F^c)\) | 95% |
| Giá trị dự đoán dương (*precision/PPV*) | \(P(F\mid C)\) | khoảng 15,38% |

Tỷ lệ nền (*base rate*) rất quan trọng: khi biến cố thật hiếm, số cảnh báo nhầm từ nhóm bình thường đông đảo có thể vượt xa số cảnh báo đúng. **Sai lầm bỏ qua tỷ lệ nền** (*base-rate neglect*) xảy ra khi người ta nhìn vào độ nhạy mà quên phân bố ban đầu của các nhóm.

### 6.3. Cập nhật xác suất khi có bằng chứng

Bayes thể hiện một quá trình cập nhật:

~~~mermaid
flowchart LR
    A["Giả thuyết: gian lận<br/>P(F) = 1%"] --> C["Kết hợp bằng chứng<br/>P(C|F), P(C|không F)"]
    B["Quan sát: có cảnh báo"] --> C
    C --> D["Xác suất sau quan sát<br/>P(F|C) ≈ 15,38%"]
~~~

Kết quả vẫn là **xác suất có điều kiện theo mô hình**, không phải lời khẳng định giao dịch cụ thể chắc chắn gian lận hoặc không gian lận. Quyết định chặn, kiểm tra thủ công hay yêu cầu xác minh cần tính đến chi phí sai sót, lợi ích, quy định và tác động đến người dùng.

## 7. Tính độc lập: biết B không làm thay đổi xác suất của A

Hai biến cố A và B được gọi là **độc lập** khi:

\[
\boxed{P(A\cap B)=P(A)P(B).}
\]

Nếu \(P(B)>0\), điều kiện này tương đương:

\[
P(A\mid B)=P(A).
\]

Nếu \(P(A)>0\), nó cũng tương đương \(P(B\mid A)=P(B)\).

**Trực giác:** việc biết B xảy ra không cung cấp thông tin làm đổi xác suất của A. Nhưng độc lập là **thuộc tính của phân phối xác suất**, không phải điều có thể suy ra chỉ vì hai biến cố có tên khác nhau hoặc xảy ra ở hai nơi.

### 7.1. Hai lần tung đồng xu độc lập

Giả sử tung hai đồng xu cân bằng **độc lập**, không gian mẫu gồm bốn kết quả đồng khả năng:

\[
\Omega=\{HH,HT,TH,TT\}.
\]

Đặt A = “lần đầu ra H”, B = “lần hai ra H”. Khi đó:

\[
P(A)=P(B)=\frac12,\qquad
P(A\cap B)=\frac14=\frac12\cdot\frac12.
\]

Do đó A và B độc lập. Nếu phép tung bị tác động bởi cùng một cơ chế hoặc không đồng đều, cần xác định lại mô hình trước khi dùng công thức này.

### 7.2. Hai biến cố trên cùng một xúc xắc thường không độc lập

Với A = “số chẵn” và B = “số lớn hơn 3” từ phần 1:

\[
P(A\cap B)=\frac{2}{6}=\frac13,
\quad
P(A)P(B)=\frac12\cdot\frac12=\frac14.
\]

Vì \(1/3\ne1/4\), **A và B không độc lập**.

Ta cũng thấy ngay \(P(A\mid B)=2/3\ne P(A)=1/2\): biết B làm thay đổi khả năng A.

### 7.3. Thế nào là một phép kiểm tra độc lập?

Với **một phân phối đã biết chính xác**, kiểm tra độc lập bằng việc so sánh \(P(A\cap B)\) với \(P(A)P(B)\).

Với **dữ liệu quan sát hữu hạn**, các tần suất mẫu thường không khớp chính xác dù cơ chế sinh dữ liệu độc lập. Một chênh lệch nhỏ **không tự động chứng minh phụ thuộc**; cần ước lượng độ bất định, cỡ mẫu và có thể dùng kiểm định thống kê phù hợp.

Ngược lại, một mẫu nhỏ cho ra đúng \(P(A\cap B)\approx P(A)P(B)\) cũng **không chứng minh được độc lập tuyệt đối**. Đó là bằng chứng thực nghiệm cần được đặt trong ngữ cảnh của mô hình.

## 8. Độc lập không đồng nghĩa với xung khắc

Đây là nhầm lẫn rất phổ biến:

- **Xung khắc (mutually exclusive):** \(A\cap B=\varnothing\). Hai biến cố **không thể xảy ra đồng thời**.
- **Độc lập (independent):** \(P(A\cap B)=P(A)P(B)\). Biết một biến cố xảy ra **không làm đổi** xác suất của biến cố còn lại.

| Thuộc tính | Xung khắc | Độc lập |
| --- | --- | --- |
| Câu hỏi chính | Có cùng xảy ra được không? | Biết B có thay đổi xác suất A không? |
| Điều kiện toán học | \(P(A\cap B)=0\) (với xung khắc thì giao rỗng) | \(P(A\cap B)=P(A)P(B)\) |
| Ví dụ xúc xắc | Ra đúng 1 và ra đúng 6 | Lần tung đồng xu thứ nhất H và lần hai H, khi độc lập |
| Hai biến cố có xác suất dương | Nếu xung khắc thì **không độc lập** | Nếu độc lập thì **không xung khắc** |

Vì sao hai biến cố xung khắc có xác suất dương không thể độc lập? Khi A đã xảy ra, B chắc chắn không xảy ra, nên \(P(B\mid A)=0\), trong khi \(P(B)>0\).

**Ngoại lệ cần nhớ:** một biến cố có xác suất 0 sẽ độc lập với mọi biến cố theo tiêu chuẩn tích xác suất. Vì vậy phát biểu “xung khắc thì không độc lập” cần điều kiện **cả hai có xác suất dương**. Trong mô hình liên tục, “xác suất 0” cũng không nhất thiết đồng nghĩa với “bất khả thi” về mặt tập hợp.

## 9. Độc lập có điều kiện: phụ thuộc có thể xuất hiện từ một nguyên nhân chung

Hai biến cố X và Y **độc lập có điều kiện theo H** nếu, khi biết H xảy ra với xác suất dương:

\[
\boxed{P(X\cap Y\mid H)=P(X\mid H)P(Y\mid H).}
\]

Khái niệm này thường được phát biểu với một **biến ngẫu nhiên H**: X và Y độc lập **khi biết giá trị của H**, tức quan hệ tích phải đúng ở từng giá trị H được xét có xác suất dương.

### 9.1. Ví dụ hai yêu cầu tới một máy chủ

Giả sử H mô tả tình trạng máy chủ trong một khoảng thời gian:

- X: yêu cầu số 1 xử lý thành công.
- Y: yêu cầu số 2 xử lý thành công.
- H = “khỏe”; \(P(H)=0{,}5\).
- \(H^c\) = “có sự cố”; \(P(H^c)=0{,}5\).

Giả sử **theo mô hình**:

- Khi máy chủ khỏe, mỗi yêu cầu thành công với xác suất 0,9; X và Y **độc lập có điều kiện khi biết H**.
- Khi máy chủ có sự cố, mỗi yêu cầu thành công với xác suất 0,4; X và Y **độc lập có điều kiện khi biết \(H^c\)**.

Sơ đồ phụ thuộc nhân tố chung:

~~~mermaid
flowchart TD
    H["Tình trạng máy chủ H"] --> X["Yêu cầu X thành công"]
    H --> Y["Yêu cầu Y thành công"]
~~~

**Khi biết máy chủ khỏe:**

\[
P(X\cap Y\mid H)=0{,}9\times0{,}9=0{,}81.
\]

**Khi biết máy chủ có sự cố:**

\[
P(X\cap Y\mid H^c)=0{,}4\times0{,}4=0{,}16.
\]

**Khi không biết tình trạng máy chủ:**

\[
\begin{aligned}
P(X)&=0{,}5\cdot0{,}9+0{,}5\cdot0{,}4=0{,}65,\\
P(Y)&=0{,}65,\\
P(X\cap Y)&=0{,}5\cdot0{,}81+0{,}5\cdot0{,}16=0{,}485.
\end{aligned}
\]

Nếu X và Y độc lập vô điều kiện, ta phải có \(P(X\cap Y)=0{,}65^2=0{,}4225\). Nhưng giá trị thực theo mô hình là **0,485**, nên **chúng phụ thuộc khi không biết H**.

**Diễn giải:** hai yêu cầu chia sẻ trạng thái hệ thống. Quan sát một yêu cầu thành công làm tăng khả năng máy chủ đang khỏe; thông tin đó cũng làm thay đổi xác suất yêu cầu còn lại thành công. Khi biết rõ tình trạng H, mô hình giả định những nguyên nhân còn lại của hai kết quả là độc lập.

### 9.2. Tại sao điều kiện hóa có thể thay đổi quan hệ độc lập?

**Độc lập vô điều kiện** và **độc lập có điều kiện** là những phát biểu khác nhau. Quan hệ này có thể thay đổi khi ta biết một thông tin mới. Không được tự động suy:

- “Độc lập khi biết H” \(\Rightarrow\) “độc lập khi chưa biết H”.
- “Độc lập khi chưa biết H” \(\Rightarrow\) “độc lập khi biết H”.

Việc một thuộc tính có giữ nguyên sau điều kiện hóa hay không phải được kiểm tra theo phân phối đang xét.

### 9.3. Liên hệ đến mô hình học máy

**Naive Bayes** dùng giả định các đặc trưng đầu vào **độc lập có điều kiện khi biết nhãn lớp**. Giả định ấy giúp phân tích xác suất đồng thời thành tích các xác suất đơn giản hơn, nên tính toán và ước lượng hiệu quả. Tuy nhiên, nếu các đặc trưng tương quan mạnh ngay cả sau khi biết nhãn, xác suất đầu ra có thể bị sai lệch. Chữ “naive” thể hiện tính đơn giản hóa của giả định, không phải bằng chứng mọi dữ liệu đều tuân thủ nó.

## 10. Độc lập từng đôi chưa đủ để độc lập đồng thời

Với **ba biến cố** A, B, C, **độc lập từng đôi** chỉ yêu cầu:

\[
\begin{aligned}
P(A\cap B)&=P(A)P(B),\\
P(A\cap C)&=P(A)P(C),\\
P(B\cap C)&=P(B)P(C).
\end{aligned}
\]

Để **ba biến cố độc lập đồng thời** (*mutually independent*), còn phải thỏa:

\[
P(A\cap B\cap C)=P(A)P(B)P(C).
\]

### Phản ví dụ bằng hai đồng xu

Tung hai đồng xu cân bằng độc lập; bốn kết quả HH, HT, TH, TT đồng khả năng. Định nghĩa:

- A = “đồng xu đầu ra H”: \(\{HH,HT\}\).
- B = “đồng xu thứ hai ra H”: \(\{HH,TH\}\).
- C = “hai đồng xu cùng mặt”: \(\{HH,TT\}\).

Mỗi biến cố có xác suất \(1/2\). Giao của **bất kỳ cặp nào** đều là một kết quả, nên có xác suất \(1/4=(1/2)(1/2)\). Vì thế A, B, C **độc lập từng đôi**.

Nhưng \(A\cap B\cap C=\{HH\}\), có xác suất \(1/4\), trong khi:

\[
P(A)P(B)P(C)=\frac12\cdot\frac12\cdot\frac12=\frac18.
\]

Do \(1/4\ne1/8\), ba biến cố **không độc lập đồng thời**.

Đối với nhiều biến cố, độc lập đồng thời yêu cầu điều kiện tích xác suất đúng cho **mọi tập con gồm ít nhất hai biến cố**, không chỉ cho từng cặp. Đây là chi tiết quan trọng khi phân tích hệ thống có nhiều thành phần, nhiều cảm biến hoặc nhiều nguồn lỗi.

## 11. Ước lượng xác suất từ dữ liệu: giả định, mẫu và sai lệch

Các công thức trên sử dụng xác suất của một **mô hình**. Trong thực tế, những xác suất ấy thường phải **ước lượng** từ log, giao dịch, thí nghiệm hoặc dữ liệu thu thập.

Với một tập dữ liệu được xác định rõ, có thể ước lượng:

\[
\widehat{P}(A)=\frac{N(A)}{N},
\qquad
\widehat{P}(A\mid B)=\frac{N(A\cap B)}{N(B)},
\quad N(B)>0.
\]

Ở đây \(N\) là số quan sát, \(N(A)\) là số quan sát xảy ra A và \(N(A\cap B)\) là số quan sát xảy ra cả A lẫn B.

### 11.1. Các bẫy khi đo từ log

| Vấn đề | Vì sao dễ sai? | Cách đặt câu hỏi đúng |
| --- | --- | --- |
| **Nhóm mẫu không đại diện** | Chỉ lấy dữ liệu từ người dùng hoạt động nhiều | Mẫu có phản ánh quần thể muốn suy luận không? |
| **Sai đơn vị quan sát** | Một người tạo nhiều giao dịch nhưng bị xem như nhiều người | Đơn vị là người dùng, phiên hay giao dịch? |
| **Thiên lệch chọn mẫu** | Chỉ kiểm tra gian lận với những giao dịch đã bị cảnh báo | Có dữ liệu để ước lượng cả nhóm không bị cảnh báo không? |
| **Biến cố đổi theo thời gian** | Tỷ lệ nền thay đổi giữa các mùa, các phiên bản hệ thống | Xác suất áp dụng cho thời gian và phân khúc nào? |
| **Điều kiện hiếm** | \(N(B)\) rất nhỏ, ước lượng dao động mạnh | Số trường hợp thuộc B có đủ lớn không? |
| **Thiếu hoặc sai nhãn** | Giao dịch gian lận chưa được xác minh hết | Nhãn sự thật được tạo và cập nhật như thế nào? |
| **Dữ liệu phụ thuộc** | Nhiều sự kiện đến từ cùng người hoặc máy chủ | Có được giả định các quan sát độc lập không? |

Khi \(N(B)=0\), ước lượng tỷ số của \(P(A\mid B)\) **không tính được**; điều này không đủ để kết luận xác suất thật bằng 0. Nếu quan sát ít, nên báo cả **số lượng** và mức độ không chắc chắn, có thể dùng khoảng tin cậy hoặc mô hình Bayes phù hợp.

### 11.2. Độc lập là giả định cần được giải thích

“Hai lần gửi gói tin đến hai thời điểm khác nhau” chưa chắc độc lập: chúng có thể cùng chịu ảnh hưởng của nghẽn mạng hoặc lỗi một router. “Hai giao dịch từ hai tài khoản” cũng có thể cùng một chiến dịch gian lận. Độc lập không phải đặc quyền mặc định của các phép thử khác thời điểm hoặc các thành phần khác tên.

## 12. Hiện thực công thức bằng Python

Ví dụ sau dùng kiểu `Fraction` để giữ các giá trị hữu tỉ chính xác và tránh sai số làm tròn trong những phép tính minh họa. Nó chỉ thực hiện tính toán trên các xác suất giả định, không truy cập dữ liệu thật.

~~~python
from fractions import Fraction


def conditional_probability(p_joint, p_condition):
    """P(A|B) = P(A giao B) / P(B)."""
    if p_condition <= 0:
        raise ValueError("Xác suất điều kiện phải lớn hơn 0")
    if not 0 <= p_joint <= p_condition <= 1:
        raise ValueError("Các xác suất không hợp lệ")
    return p_joint / p_condition


# Mô hình cảnh báo giao dịch.
p_fraud = Fraction(1, 100)
p_normal = 1 - p_fraud
p_alert_given_fraud = Fraction(9, 10)
p_alert_given_normal = Fraction(1, 20)

# Định lý xác suất toàn phần.
p_alert = (
    p_alert_given_fraud * p_fraud
    + p_alert_given_normal * p_normal
)

# Bayes: xác suất gian lận khi có cảnh báo.
p_fraud_and_alert = p_fraud * p_alert_given_fraud
p_fraud_given_alert = conditional_probability(
    p_fraud_and_alert, p_alert
)

assert p_alert == Fraction(117, 2000)  # 5,85%
assert p_fraud_given_alert == Fraction(2, 13)
print(float(p_fraud_given_alert))       # 0.153846153846...


# Một ví dụ kiểm tra độc lập với giá trị chính xác.
def independent(p_a, p_b, p_both):
    return p_both == p_a * p_b


assert independent(
    Fraction(1, 2), Fraction(1, 2), Fraction(1, 4)
)

# Cùng một xúc xắc: chẵn và lớn hơn 3 là phụ thuộc.
assert not independent(
    Fraction(1, 2), Fraction(1, 2), Fraction(1, 3)
)

# Hai yêu cầu độc lập theo từng trạng thái máy chủ,
# nhưng phụ thuộc khi chưa biết trạng thái máy chủ.
p_healthy = Fraction(1, 2)
p_success = (
    p_healthy * Fraction(9, 10)
    + (1 - p_healthy) * Fraction(2, 5)
)
p_both_success = (
    p_healthy * Fraction(9, 10) ** 2
    + (1 - p_healthy) * Fraction(2, 5) ** 2
)
assert p_success == Fraction(13, 20)  # 0,65
assert p_both_success == Fraction(97, 200)  # 0,485
assert not independent(p_success, p_success, p_both_success)
~~~

**Giới hạn của ví dụ:** so sánh `==` trên `Fraction` ở đây kiểm tra những phân số chính xác. Với xác suất thực nghiệm biểu diễn bằng `float`, hai số có thể khác nhau một chút do làm tròn; **không** nên dùng một phép so sánh số thực duy nhất làm bằng chứng quyết định về độc lập thống kê.

Một lớp chương trình khác phải đảm nhiệm việc kiểm tra nguồn dữ liệu, kích thước mẫu, giả định và độ tin cậy của các ước lượng trước khi truyền số vào các công thức trên.

## 13. Xác suất trong thuật toán và hệ thống phần mềm

### 13.1. Thuật toán ngẫu nhiên và số giả ngẫu nhiên

Thuật toán có thể dùng lựa chọn ngẫu nhiên để phân bổ thử nghiệm, lấy mẫu hoặc mô phỏng. Trong nhiều ngôn ngữ, thư viện sinh số ngẫu nhiên thông thường cung cấp **số giả ngẫu nhiên** (*pseudorandom numbers*): chuỗi số được tạo theo thuật toán từ trạng thái/seed, không phải một nguồn ngẫu nhiên vật lý hoàn hảo.

Ví dụ Python để mô phỏng nhiều lần tung xúc xắc:

~~~python
import random

rng = random.Random(2026)  # seed cố định giúp tái lập ví dụ
trials = 100_000
even_count = 0

for _ in range(trials):
    roll = rng.randint(1, 6)
    if roll % 2 == 0:
        even_count += 1

estimated_probability = even_count / trials
print(estimated_probability)  # thường gần 0.5, không buộc bằng 0.5
~~~

**Seed cố định** hữu ích để tái hiện kết quả khi gỡ lỗi và kiểm thử, nhưng **không phù hợp làm bí mật bảo mật**. Với token, khóa phiên hay số dùng trong cơ chế bảo mật, cần dùng nguồn ngẫu nhiên mật mã phù hợp do nền tảng cung cấp.

### 13.2. Độ tin cậy của hệ thống có nhiều thành phần

Giả sử một yêu cầu chỉ thành công khi **cả hai dịch vụ A và B đều hoạt động**. Nếu:

- \(P(A\text{ hoạt động})=0{,}99\),
- \(P(B\text{ hoạt động})=0{,}98\),
- hai sự kiện hoạt động **độc lập**,

thì xác suất cả hai hoạt động là:

\[
0{,}99\times0{,}98=0{,}9702=97{,}02\%.
\]

**Không được áp dụng phép nhân ấy một cách máy móc** nếu hai dịch vụ chia sẻ điện, mạng, cơ sở dữ liệu hoặc hạ tầng đám mây: một sự cố chung có thể làm cả hai cùng ngừng hoạt động. Trường hợp có phụ thuộc, cần tính \(P(A\cap B)\) trực tiếp hoặc dùng \(P(A)P(B\mid A)\).

### 13.3. Mạng, truy vấn và thời gian chờ

Mất gói tin ở hai lần gửi liên tiếp có thể phụ thuộc do nghẽn mạng. Truy vấn cơ sở dữ liệu trong cùng một giao dịch có thể phụ thuộc vào trạng thái khóa và tải. Khi ước lượng thời gian chờ hoặc xác suất thành công sau k lần thử lại, cần biết **cơ chế lỗi có đổi theo thời gian không** và có đúng là các lần thử độc lập không.

Nếu xác suất thất bại mỗi lần bằng \(q\) và các lần thử **độc lập**, xác suất **tất cả k lần đều thất bại** là \(q^k\). Nhưng nếu máy chủ hoàn toàn ngừng hoạt động xuyên suốt k lần, những lần thử gần nhau có thể cùng thất bại với xác suất cao hơn nhiều so với công thức \(q^k\).

### 13.4. Cơ sở dữ liệu và cập nhật xác suất

Các bản ghi có thể được đếm để ước lượng \(P(A)\) hoặc \(P(A\mid B)\), nhưng phải dùng **cùng phạm vi thời gian, cùng định nghĩa đơn vị quan sát, cùng bộ lọc và cùng thời điểm chụp dữ liệu**. Một truy vấn đếm số cảnh báo rồi một truy vấn khác đếm giao dịch gian lận tại thời điểm khác có thể tạo tỷ số không nhất quán khi dữ liệu đang thay đổi.

Ví dụ truy vấn SQL minh họa việc đếm theo nhóm, giả định bảng `transactions` có hai cột Boolean `is_fraud` và `is_alerted`, không có giá trị NULL:

~~~sql
SELECT
    COUNT(*) AS total_count,
    SUM(CASE WHEN is_fraud = TRUE THEN 1 ELSE 0 END) AS fraud_count,
    SUM(CASE WHEN is_alerted = TRUE THEN 1 ELSE 0 END) AS alert_count,
    SUM(CASE WHEN is_fraud = TRUE AND is_alerted = TRUE
             THEN 1 ELSE 0 END) AS fraud_and_alert_count
FROM transactions;
~~~

Ở một hệ quản trị cụ thể, cú pháp và kiểu Boolean có thể khác; việc dùng `NULL` cũng ảnh hưởng các phép so sánh. Trước khi chia các số đếm, phải **kiểm tra mẫu số có lớn hơn 0** và xác nhận dữ liệu thỏa những giả định đã công bố.

## 14. Phân biệt phụ thuộc thống kê, quan hệ nhân quả và tính dự đoán

**Hai biến cố phụ thuộc** nghĩa là biết biến cố này làm thay đổi xác suất của biến cố kia. Điều đó **không tự chứng minh một biến cố gây ra biến cố kia**.

Ở ví dụ máy chủ, quan sát X thành công giúp dự đoán Y thành công **vì cùng liên quan trạng thái H**; không có nghĩa kết quả X đã trực tiếp gây ra kết quả Y.

Tương tự, trong hệ thống học tập, việc người dùng xem nhiều video có thể liên quan đến tỷ lệ hoàn thành khóa học cao hơn. Nhưng nếu người học có động lực cao vừa xem nhiều vừa dễ hoàn thành, một biến ẩn có thể ảnh hưởng cả hai. Muốn kết luận video thêm vào **gây** tăng tỷ lệ hoàn thành, cần thiết kế phân tích và kiểm soát những yếu tố khác.

| Câu hỏi | Loại kết luận |
| --- | --- |
| “Trong nhóm xem nhiều video, tỷ lệ hoàn thành là bao nhiêu?” | Xác suất có điều kiện |
| “Xem nhiều video và hoàn thành có độc lập không?” | Quan hệ thống kê |
| “Dùng thông tin xem video để dự đoán hoàn thành được không?” | Khả năng dự đoán |
| “Buộc người dùng xem thêm video có làm tăng hoàn thành không?” | Quan hệ nhân quả, cần thiết kế kiểm tra phù hợp |

Đây là những mục tiêu khác nhau. Xác suất có điều kiện và Bayes giúp tính toán dưới mô hình, nhưng không tự thay thế thí nghiệm hoặc lập luận nhân quả.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dùng “số trường hợp thuận lợi / tổng số” mà không kiểm tra đồng khả năng | Kết quả sai với xúc xắc lệch hoặc dữ liệu trọng số | Xác định phân phối xác suất của từng kết quả |
| Nhầm \(P(A\mid B)\) với \(P(B\mid A)\) | Đánh giá sai độ tin cậy cảnh báo | Dùng Bayes và tỷ lệ nền |
| Cộng \(P(A)+P(B)\) dù A, B có thể cùng xảy ra | Đếm đôi giao của hai biến cố | Trừ \(P(A\cap B)\) |
| Nhân \(P(A)P(B)\) khi chưa có độc lập | Sai xác suất giao | Dùng \(P(A)P(B\mid A)\) |
| Cho rằng xung khắc là độc lập | Bỏ qua việc xảy ra A loại trừ B | So sánh định nghĩa của từng khái niệm |
| Cho rằng độc lập từng đôi suy ra độc lập đồng thời | Tính sai xác suất của nhiều biến cố | Kiểm tra cả các giao có từ ba biến cố trở lên |
| Cho rằng độc lập có điều kiện suy ra độc lập vô điều kiện | Bỏ qua tác động của nguyên nhân chung | Dùng xác suất toàn phần trên biến điều kiện |
| Coi một lần mô phỏng ít mẫu là xác suất chính xác | Nhầm dao động ngẫu nhiên với quy luật | Báo cỡ mẫu và độ bất định |
| Đánh đồng phụ thuộc với quan hệ nhân quả | Đưa ra quyết định không có bằng chứng nhân quả | Xem xét biến gây nhiễu và thiết kế đo lường |
| Chia cho xác suất hoặc số đếm điều kiện bằng 0 | Phép tính không xác định | Kiểm tra mẫu số trước khi tính |
| Xem dữ liệu log bất kỳ là mẫu đại diện | Ước lượng bị thiên lệch | Làm rõ đối tượng, cách lấy mẫu và nhãn |

## 16. Bài tập luyện tập

### Bài 1 — Một con xúc xắc

Với xúc xắc cân bằng, A là “ra số chẵn”, B là “ra số lớn hơn 3”. Hãy tính \(P(A)\), \(P(B)\), \(P(A\cap B)\), \(P(A\cup B)\), \(P(A\mid B)\) và kết luận A, B có độc lập không.

*Đáp án đối chiếu:* lần lượt \(1/2,\;1/2,\;1/3,\;2/3,\;2/3\); **không độc lập** vì \(1/3\ne1/4\).

### Bài 2 — Rút bi không hoàn lại

Một túi có 3 bi đỏ và 2 bi xanh. Rút hai bi liên tiếp **không hoàn lại**. Tính xác suất cả hai bi đều đỏ. Sau đó cho biết \(P(\text{lần hai đỏ}\mid\text{lần đầu đỏ})\) bằng bao nhiêu và hai lần rút có độc lập không.

*Đáp án đối chiếu:* \(3/5\times2/4=3/10\); xác suất có điều kiện là \(1/2\), khác xác suất biên \(3/5\), nên **không độc lập**.

### Bài 3 — Cảnh báo gian lận và tỷ lệ nền

Giữ độ nhạy 90% và tỷ lệ cảnh báo nhầm 5%, nhưng giả sử tỷ lệ gian lận tăng từ 1% lên **10%**. Hãy tính lại \(P(C)\) và \(P(F\mid C)\). Kết quả có còn là 15,38% không?

*Đáp án đối chiếu:* \(P(C)=0{,}9\cdot0{,}1+0{,}05\cdot0{,}9=0{,}135\); \(P(F\mid C)=0{,}09/0{,}135=2/3\approx66{,}67\%\). Tỷ lệ nền đã thay đổi kết quả hậu nghiệm đáng kể.

### Bài 4 — Suy ngược từ xác suất điều kiện

Biết \(P(A)=0{,}4\), \(P(B\mid A)=0{,}25\). Tính \(P(A\cap B)\). Có đủ dữ kiện để tính \(P(A\mid B)\) không? Nếu chưa, cần biết thêm gì?

*Gợi ý:* \(P(A\cap B)=0{,}1\); để tính \(P(A\mid B)\) cần biết \(P(B)>0\).

### Bài 5 — Xung khắc và độc lập

Cho hai biến cố xung khắc có \(P(A)=0{,}3\) và \(P(B)=0{,}2\). Hãy tính \(P(A\cup B)\), \(P(A\cap B)\) và kiểm tra tính độc lập.

*Đáp án:* \(0{,}5\), \(0\); không độc lập vì \(0\ne0{,}3\times0{,}2\).

### Bài 6 — Độc lập từng đôi

Tự lập bảng gồm bốn kết quả của hai đồng xu trong phần 10. Với ba biến cố A, B, C, hãy đếm các giao từng cặp, giao của cả ba và giải thích tại sao ba biến cố chỉ độc lập từng đôi.

### Bài 7 — Điều kiện hóa theo trạng thái máy chủ

Giữ dữ liệu phần 9. Tính \(P(Y\mid X)\) khi không biết trạng thái máy chủ. So sánh với \(P(Y)=0{,}65\).

*Đáp án đối chiếu:* \(P(Y\mid X)=0{,}485/0{,}65=97/130\approx0{,}74615\), lớn hơn \(0{,}65\); điều này thể hiện phụ thuộc vô điều kiện.

### Bài 8 — Phát hiện giả định trong độ tin cậy hệ thống

Một ứng dụng dùng hai dịch vụ cùng nằm trên một máy chủ. Từng dịch vụ có xác suất hoạt động 99%. Có được kết luận xác suất cả hai hoạt động là \(0{,}99^2\) không? Hãy nêu ít nhất ba cơ chế gây lỗi chung và cho biết cần đo thêm đại lượng nào để tính chính xác xác suất giao.

### Bài 9 — Thiết kế ước lượng từ dữ liệu

Bạn có bảng log các giao dịch với cột `is_fraud`, `is_alerted`, `timestamp`. Hãy mô tả các phép đếm cần thiết để ước lượng \(P(F)\), \(P(C\mid F)\), \(P(C\mid F^c)\) và \(P(F\mid C)\). Giải thích vì sao không nên dùng hai cửa sổ thời gian khác nhau cho tử và mẫu.

### Bài 10 — Mô phỏng và giải thích kết quả

Viết chương trình mô phỏng 1.000, 10.000 rồi 100.000 lần tung một đồng xu cân bằng. So sánh tần suất mặt ngửa với 0,5. Nếu tần suất ở 1.000 lần khác 0,5 đáng kể, điều đó có đủ chứng minh bộ sinh số sai không? Bạn cần kiểm tra thêm gì?

## 17. Checklist khi sử dụng công thức xác suất

Trước khi đưa một công thức vào thuật toán hoặc báo cáo, hãy tự hỏi:

1. **Biến cố là gì?** Có định nghĩa rõ kết quả, đơn vị quan sát và thời điểm không?
2. **Không gian mẫu và phân phối là gì?** Có được giả định các kết quả đồng khả năng không?
3. **Đang tính xác suất biên, xác suất giao hay có điều kiện?** Đã đặt đúng chiều dấu \(\mid\) chưa?
4. **Mẫu số có lớn hơn 0?** Nếu ước lượng từ dữ liệu, có đủ quan sát thuộc nhóm điều kiện?
5. **Đã dùng quy tắc cộng với phần giao?** Các biến cố có xung khắc thật không?
6. **Đã kiểm tra độc lập trước khi nhân xác suất biên?** Có nguyên nhân chung hoặc điều kiện hóa nào?
7. **Nếu dùng Bayes, tỷ lệ nền đã được đưa vào chưa?** Các tỷ lệ có thuộc cùng quần thể và cùng thời gian?
8. **Kết quả là tính toán chính xác trong mô hình hay ước lượng từ dữ liệu?** Cần trình bày độ bất định nào?
9. **Kết luận có vượt quá bằng chứng không?** Phụ thuộc thống kê có bị diễn giải thành quan hệ nhân quả?
10. **Khi triển khai phần mềm, dữ liệu và trạng thái có nhất quán không?** Có nguy cơ ảnh hưởng do cache, mạng, cơ sở dữ liệu hoặc thử lại?

## Ghi nhớ

- **Xác suất** đo mức độ xảy ra của biến cố trong một mô hình; các quy tắc cơ bản gồm \(P(A^c)=1-P(A)\) và \(P(A\cup B)=P(A)+P(B)-P(A\cap B)\).
- **Xác suất có điều kiện** \(P(A\mid B)\) xét A trong phạm vi B đã xảy ra và cần \(P(B)>0\). **Đảo chiều điều kiện** phải dùng định lý Bayes, thường kết hợp xác suất toàn phần.
- **Tỷ lệ nền** có thể thay đổi mạnh xác suất hậu nghiệm; độ nhạy cao không có nghĩa cảnh báo có giá trị dự đoán dương cao khi biến cố thật hiếm.
- **Độc lập** nghĩa là \(P(A\cap B)=P(A)P(B)\). **Xung khắc** nghĩa là hai biến cố không xảy ra đồng thời; hai khái niệm không tương đương.
- **Độc lập có điều kiện** không tự suy ra độc lập vô điều kiện. **Độc lập từng đôi** cũng chưa đủ để có độc lập đồng thời.
- Khi ứng dụng vào chương trình, hệ điều hành, mạng, cơ sở dữ liệu và phân tích log, phải xem xét cơ chế sinh dữ liệu, sự phụ thuộc, thay đổi theo thời gian, chất lượng nhãn và độ bất định của ước lượng.

**Câu hỏi tự kiểm tra:** Một bộ phát hiện bất thường có độ nhạy 95%. Nếu nhận được một cảnh báo, bạn cần biết thêm những xác suất nào để trả lời “cảnh báo này có khả năng đúng bao nhiêu phần trăm”, và vì sao không được tự trả lời ngay là 95%?
