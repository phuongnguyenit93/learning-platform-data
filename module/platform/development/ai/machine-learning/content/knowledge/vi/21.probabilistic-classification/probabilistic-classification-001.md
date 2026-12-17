# Nguyên lý bộ phân loại Bayes và giả định sinh dữ liệu

Trong chương **Phân loại xác suất** của học phần **AI_MACHINE_LEARNING**, ta cần dự đoán một mẫu thuộc lớp nào và hiểu mức độ chắc chắn của dự đoán. Bộ phân loại Bayes tiếp cận bài toán bằng cách kết hợp xác suất ban đầu của lớp với khả năng quan sát dữ liệu nếu mẫu thực sự thuộc lớp đó. Cách nhìn này dựa trên định lý Bayes và một mô hình mô tả cách dữ liệu có thể được sinh ra.

Điểm quan trọng của phương pháp Bayes là phân biệt **prior** (xác suất tiên nghiệm), **likelihood** (khả năng dữ liệu dưới một lớp) và **posterior** (xác suất lớp sau khi đã quan sát dữ liệu). Khi mô hình hóa phân phối sinh dữ liệu, ta có thể suy ra xác suất hậu nghiệm rồi chọn lớp theo một quy tắc quyết định. Các biến thể Naive Bayes làm cho việc ước lượng likelihood đơn giản hơn bằng cách đưa ra giả định về quan hệ giữa các đặc trưng.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học này tập trung vào nguyên lý bộ phân loại Bayes, cách hiểu giả định sinh dữ liệu và giới hạn của các giả định đó trong ứng dụng.

Sau bài học, bạn có thể:

1. Phát biểu định lý Bayes và giải thích prior, likelihood, evidence, posterior.
2. Mô tả cách tiếp cận sinh dữ liệu qua phân phối lớp và phân phối đặc trưng có điều kiện theo lớp.
3. Phân biệt quy tắc Bayes tối ưu với bộ phân loại Bayes được ước lượng từ dữ liệu hữu hạn.
4. Giải thích giả định độc lập có điều kiện của Naive Bayes và hệ quả của nó.
5. Phân biệt Gaussian Naive Bayes, Multinomial Naive Bayes và Bernoulli Naive Bayes.
6. Tính xác suất lớp bằng ví dụ nhỏ và hiểu vai trò của làm trơn.
7. Chọn lớp theo xác suất hậu nghiệm hoặc theo chi phí sai lầm của nghiệp vụ.
8. Huấn luyện, đánh giá và kiểm tra xác suất dự đoán bằng Python.

## 1. Bài toán phân loại dưới góc nhìn xác suất

Giả sử mỗi quan sát có vector đặc trưng:

$$
\mathbf{x}=(x_1,x_2,\ldots,x_d)
$$

và nhãn lớp:

$$
y\in\{C_1,C_2,\ldots,C_K\}.
$$

Mục tiêu là dự đoán lớp của một quan sát mới khi biết các đặc trưng của nó. Ví dụ:

- Email có thuộc lớp spam hay không?
- Một giao dịch có thuộc lớp gian lận hay hợp lệ?
- Một khách hàng có rời dịch vụ trong khoảng thời gian tới hay không?
- Một mẫu hoa thuộc loài nào dựa trên kích thước các bộ phận?

Thay vì chỉ trả về một nhãn, mô hình xác suất có thể ước lượng:

$$
P(Y=C_k\mid \mathbf X=\mathbf x)
$$

cho từng lớp. Đây là xác suất hậu nghiệm của lớp $C_k$ khi đã quan sát vector đặc trưng $\mathbf x$.

Ví dụ, một bộ phân loại có thể trả về:

| Lớp | Xác suất hậu nghiệm |
| --- | ---: |
| Hợp lệ | 0,82 |
| Gian lận | 0,18 |

Nếu dùng quy tắc chọn xác suất lớn nhất, dự đoán là “Hợp lệ”. Tuy nhiên, xác suất 0,18 của lớp gian lận vẫn có thể quan trọng nếu chi phí bỏ sót gian lận rất cao. Vì vậy, dự đoán lớp và quyết định nghiệp vụ không nhất thiết là một bước giống nhau.

## 2. Định lý Bayes: từ prior đến posterior

Với hai biến cố $A$ và $B$ có $P(B)>0$, định lý Bayes:

$$
P(A\mid B)=\frac{P(B\mid A)P(A)}{P(B)}.
$$

Trong bài toán phân loại, thay $A$ bằng sự kiện lớp $Y=C_k$ và $B$ bằng việc quan sát $\mathbf X=\mathbf x$:

$$
P(C_k\mid\mathbf x)=
\frac{P(\mathbf x\mid C_k)P(C_k)}
{P(\mathbf x)}.
$$

Ba thành phần cần hiểu:

- **Prior — xác suất tiên nghiệm** $P(C_k)$: xác suất mẫu thuộc lớp $C_k$ trước khi xét các đặc trưng hiện tại. Prior có thể phản ánh tỷ lệ lớp trong quần thể hoặc kiến thức đã có.
- **Likelihood — khả năng dữ liệu** $P(\mathbf x\mid C_k)$: xác suất quan sát được các đặc trưng $\mathbf x$ nếu mẫu thuộc lớp $C_k$, theo mô hình đã giả định.
- **Evidence — bằng chứng** $P(\mathbf x)$: xác suất quan sát đặc trưng $\mathbf x$ xét trên mọi lớp.

Posterior là xác suất lớp sau khi kết hợp thông tin từ dữ liệu với prior.

### 2.1. Evidence được tính như thế nào?

Vì các lớp loại trừ lẫn nhau và bao phủ không gian nhãn:

$$
P(\mathbf x)=\sum_{k=1}^{K}
P(\mathbf x\mid C_k)P(C_k).
$$

Do đó:

$$
P(C_k\mid\mathbf x)=
\frac{P(\mathbf x\mid C_k)P(C_k)}
{\sum_{j=1}^{K}P(\mathbf x\mid C_j)P(C_j)}.
$$

Mẫu số giống nhau với mọi lớp khi so sánh các posterior của cùng một quan sát. Vì vậy, nếu chỉ cần chọn lớp có posterior lớn nhất, có thể bỏ mẫu số:

$$
\hat y=
\arg\max_{C_k}
P(\mathbf x\mid C_k)P(C_k).
$$

Đây là quy tắc maximum a posteriori (MAP).

### 2.2. Ví dụ tính posterior bằng tay

Giả sử một bộ lọc thư có hai lớp: Spam (S) và Không spam (N). Theo dữ liệu huấn luyện, prior:

$$
P(S)=0{,}2,\qquad P(N)=0{,}8.
$$

Một từ khóa W xuất hiện với xác suất:

$$
P(W\mid S)=0{,}7,\qquad P(W\mid N)=0{,}1.
$$

Khi một email có từ W, xác suất evidence:

$$
P(W)=0{,}7(0{,}2)+0{,}1(0{,}8)=0{,}22.
$$

Posterior Spam:

$$
P(S\mid W)=\frac{0{,}7(0{,}2)}{0{,}22}
=\frac{0{,}14}{0{,}22}\approx0{,}636.
$$

Posterior Không spam:

$$
P(N\mid W)=\frac{0{,}1(0{,}8)}{0{,}22}
=\frac{0{,}08}{0{,}22}\approx0{,}364.
$$

Theo MAP, email được phân loại là Spam. Lưu ý prior Spam chỉ là 20%, nhưng likelihood của từ W trong lớp Spam lớn hơn nhiều nên posterior Spam vượt 50%.

### 2.3. Prior ảnh hưởng đến quyết định

Giữ nguyên hai likelihood nhưng thay prior:

$$
P(S)=0{,}01,\qquad P(N)=0{,}99.
$$

Khi đó:

$$
P(S\mid W)=
\frac{0{,}7(0{,}01)}
{0{,}7(0{,}01)+0{,}1(0{,}99)}
\approx0{,}066.
$$

Posterior Spam chỉ khoảng 6,6%. Cùng một bằng chứng W nhưng prior khác làm xác suất hậu nghiệm thay đổi đáng kể. Trong triển khai, prior phải phản ánh đúng quần thể hoặc tỷ lệ lớp mục tiêu; nếu dữ liệu huấn luyện đã được lấy mẫu cân bằng nhân tạo, prior trong mẫu có thể không giống prior ngoài thực tế.

## 3. Mô hình sinh dữ liệu (generative view)

Một bộ phân loại theo hướng sinh dữ liệu mô tả cách nhãn và đặc trưng có thể được tạo ra. Mô hình thường phân rã phân phối chung:

$$
P(\mathbf x,y)=P(y)P(\mathbf x\mid y).
$$

Quá trình sinh dữ liệu được hình dung theo hai bước:

1. Sinh nhãn lớp $Y$ theo phân phối prior $P(Y)$.
2. Khi đã có lớp $Y=y$, sinh vector đặc trưng $\mathbf X$ theo phân phối có điều kiện $P(\mathbf X\mid Y=y)$.

Khi quan sát $\mathbf x$, ta dùng định lý Bayes để đảo chiều suy luận và tính $P(Y\mid\mathbf X=\mathbf x)$.

### 3.1. Ví dụ mô hình sinh cho email

Một mô hình đơn giản có thể giả định:

1. Email được sinh từ một trong hai lớp Spam hoặc Không spam.
2. Mỗi lớp có một prior, chẳng hạn $P(S)$ và $P(N)$.
3. Sau khi chọn lớp, các từ trong email được tạo theo một phân phối từ vựng đặc trưng của lớp đó.

Trong lớp Spam, các từ như “khuyến mãi”, “nhận thưởng” có thể có xác suất cao hơn. Trong lớp Không spam, các từ về công việc hoặc trao đổi cá nhân có thể xuất hiện thường xuyên hơn. Khi nhận email mới, mô hình so sánh likelihood của email dưới hai lớp rồi kết hợp với prior.

Đây là mô hình hóa thống kê, không khẳng định quá trình viết email ngoài đời thật diễn ra đúng từng bước như vậy. Mô hình sinh là một giả định toán học giúp tính xác suất.

### 3.2. Generative và discriminative

| Cách tiếp cận | Mô hình hóa | Ví dụ |
| --- | --- | --- |
| **Generative** | Mô hình hóa $P(Y)$ và $P(\mathbf X\mid Y)$, sau đó suy ra posterior. | Naive Bayes, Gaussian mixture model có nhãn. |
| **Discriminative** | Mô hình hóa trực tiếp $P(Y\mid\mathbf X)$ hoặc ranh giới quyết định. | Logistic regression, conditional random fields, nhiều mạng phân loại. |

Generative model trả lời câu hỏi “dữ liệu có khả năng như thế nào nếu thuộc lớp này?”. Discriminative model tập trung vào việc phân biệt lớp dựa trên đặc trưng quan sát.

Không có kết luận chung rằng một hướng luôn tốt hơn. Generative model có thể hữu ích khi giả định phân phối phù hợp hoặc dữ liệu ít; discriminative model có thể dự đoán tốt hơn khi có đủ dữ liệu và mô hình hóa ranh giới hiệu quả. Cần đánh giá trên bài toán cụ thể.

### 3.3. Giả định độc lập giữa các mẫu

Khi ước lượng từ tập huấn luyện, nhiều mô hình giả định các quan sát là độc lập và cùng phân phối (i.i.d.):

$$
(\mathbf x_i,y_i)\overset{\mathrm{i.i.d.}}{\sim}P(\mathbf X,Y).
$$

Giả định này nói rằng các mẫu huấn luyện là những lần lấy mẫu độc lập từ cùng một phân phối chung. Trong thực tế, nó có thể bị vi phạm khi:

- Nhiều hàng thuộc cùng một khách hàng hoặc thiết bị.
- Dữ liệu có thứ tự thời gian và phụ thuộc chuỗi.
- Các mẫu được gom theo cửa hàng, bệnh viện hoặc khu vực.
- Phân phối thay đổi theo mùa hoặc theo giai đoạn.

Nếu có cấu trúc nhóm hoặc thời gian, cách chia train/test ngẫu nhiên có thể làm dữ liệu gần trùng xuất hiện ở cả hai tập và đánh giá quá lạc quan. Cần chọn split theo nhóm hoặc thời gian phù hợp với kịch bản triển khai.

### 3.4. Giả định về phân phối có điều kiện theo lớp

Mô hình sinh cần một dạng giả định cho $P(\mathbf X\mid Y)$. Có thể dùng:

- Phân phối Gaussian cho đặc trưng liên tục.
- Phân phối Bernoulli cho đặc trưng nhị phân.
- Phân phối Multinomial cho vector đếm.
- Các phân phối hoặc cấu trúc khác tùy miền dữ liệu.

Đối với Naive Bayes, giả định quan trọng là các đặc trưng độc lập **có điều kiện theo lớp**. Đây là một giả định về cấu trúc của likelihood, không phải khẳng định rằng các đặc trưng độc lập trong toàn bộ quần thể.

## 4. Quy tắc phân loại Bayes và chi phí sai lầm

### 4.1. Chọn lớp có posterior lớn nhất

Nếu mọi loại lỗi phân loại có chi phí như nhau, quy tắc quyết định tối ưu theo xác suất sai phân loại là chọn lớp có posterior lớn nhất:

$$
\hat y(\mathbf x)=
\arg\max_{k}P(C_k\mid\mathbf x).
$$

Với hai lớp:

- Dự đoán Spam nếu $P(S\mid\mathbf x)>P(N\mid\mathbf x)$.
- Dự đoán Không spam nếu ngược lại.

Quy tắc này tương đương chọn lớp có xác suất sai nhỏ nhất tại từng $\mathbf x$ dưới loss 0–1:

$$
L(\hat y,y)=
\begin{cases}
0,&\hat y=y,\\
1,&\hat y\ne y.
\end{cases}
$$

### 4.2. Bayes optimal classifier

Nếu biết chính xác phân phối thật $P(Y\mid X)$, quy tắc chọn posterior lớn nhất là bộ phân loại Bayes tối ưu đối với loss 0–1. Rủi ro phân loại tối thiểu đạt được theo phân phối đó được gọi là Bayes error rate.

Trong thực tế, ta không biết phân phối thật. Ta ước lượng prior và likelihood từ mẫu hữu hạn, rồi tạo posterior ước lượng:

$$
\widehat P(C_k\mid\mathbf x).
$$

Bộ phân loại được huấn luyện từ dữ liệu chỉ có thể xấp xỉ quy tắc Bayes tối ưu. Sai số do ước lượng tham số, giả định phân phối không phù hợp, dữ liệu thiếu hoặc phân phối thay đổi vẫn tồn tại.

### 4.3. Chi phí sai lầm không đối xứng

Trong nhiều bài toán, false positive và false negative có chi phí khác nhau. Ví dụ:

- Bỏ sót giao dịch gian lận có thể gây tổn thất tài chính.
- Đánh dấu nhầm giao dịch hợp lệ có thể gây gián đoạn và tăng chi phí điều tra.
- Bỏ sót bệnh có thể nghiêm trọng hơn việc yêu cầu kiểm tra thêm.

Khi có ma trận chi phí $C(a,C_k)$, trong đó $a$ là hành động dự đoán, quyết định tối ưu là chọn hành động có rủi ro hậu nghiệm nhỏ nhất:

$$
\hat a(\mathbf x)=
\arg\min_a
\sum_{k=1}^{K}C(a,C_k)P(C_k\mid\mathbf x).
$$

Quy tắc này tổng quát hơn việc chọn posterior lớn nhất. MAP chỉ tối ưu khi các sai lầm có chi phí bằng nhau theo loss 0–1.

### 4.4. Ngưỡng quyết định cho bài toán hai lớp

Giả sử:

- $C_{FP}$ là chi phí dự đoán dương khi thực tế âm.
- $C_{FN}$ là chi phí dự đoán âm khi thực tế dương.
- Chi phí dự đoán đúng bằng 0.

Gọi $p=P(Y=1\mid\mathbf x)$. Rủi ro nếu dự đoán dương là:

$$
R(1\mid\mathbf x)=C_{FP}(1-p).
$$

Rủi ro nếu dự đoán âm:

$$
R(0\mid\mathbf x)=C_{FN}p.
$$

Chọn dương khi:

$$
C_{FP}(1-p)<C_{FN}p
\quad\Longleftrightarrow\quad
p>\frac{C_{FP}}{C_{FP}+C_{FN}}.
$$

Nếu bỏ sót lớp dương đắt hơn, $C_{FN}$ lớn, ngưỡng quyết định giảm. Ngưỡng phải xuất phát từ chi phí và năng lực xử lý của nghiệp vụ, không nên mặc định luôn bằng 0,5.

### 4.5. Xác suất hậu nghiệm và quyết định nghiệp vụ

Xác suất là đầu ra ước lượng của mô hình. Hành động là kết quả của một chính sách quyết định. Ví dụ:

| Xác suất gian lận | Chính sách minh họa |
| ---: | --- |
| Dưới 0,10 | Cho qua tự động. |
| Từ 0,10 đến dưới 0,60 | Chuyển sang kiểm tra bổ sung. |
| Từ 0,60 trở lên | Tạm giữ để xác minh. |

Các ngưỡng trong bảng chỉ là ví dụ. Trong triển khai, cần đánh giá calibration, chi phí sai lầm, số lượng trường hợp cần xử lý và khả năng thay đổi ngưỡng khi phân phối dữ liệu thay đổi.

## 5. Giả định độc lập có điều kiện của Naive Bayes

Naive Bayes đơn giản hóa likelihood nhiều chiều bằng giả định rằng các đặc trưng độc lập với nhau khi đã biết lớp:

$$
P(x_1,x_2,\ldots,x_d\mid C_k)
=\prod_{j=1}^{d}P(x_j\mid C_k).
$$

Do đó posterior có dạng:

$$
P(C_k\mid\mathbf x)
\propto P(C_k)\prod_{j=1}^{d}P(x_j\mid C_k).
$$

Tên “naive” xuất phát từ giả định độc lập có điều kiện khá mạnh này.

### 5.1. Độc lập có điều kiện khác độc lập thông thường

Hai đặc trưng có thể tương quan trong toàn bộ dữ liệu nhưng gần độc lập khi đã cố định lớp; ngược lại, chúng có thể phụ thuộc mạnh trong từng lớp.

Ví dụ, trong bộ dữ liệu email:

- Lớp Spam thường có nhiều email chứa từ “khuyến mãi”.
- Lớp Không spam ít xuất hiện từ đó hơn.
- Trong từng lớp, sự xuất hiện của “khuyến mãi” và “nhận thưởng” vẫn có thể phụ thuộc nhau vì chúng thường đi cùng một mẫu nội dung.

Naive Bayes giả định xác suất đồng xuất hiện có thể phân rã thành tích các xác suất riêng, dù thực tế các từ có thể phụ thuộc nhau.

### 5.2. Vì sao Naive Bayes vẫn có thể dự đoán tốt?

Giả định độc lập có điều kiện thường không hoàn toàn đúng. Tuy vậy, Naive Bayes vẫn có thể phân loại tốt trong nhiều bài toán vì:

- Các phụ thuộc giữa feature có thể không làm thay đổi thứ tự posterior đủ để đổi lớp dự đoán.
- Nhiều tín hiệu yếu có thể kết hợp thành bằng chứng hữu ích.
- Mô hình có ít tham số hơn một mô hình joint likelihood tổng quát, nên có thể ước lượng ổn định hơn khi dữ liệu ít.
- Trong dữ liệu văn bản, các từ phụ thuộc nhau nhưng tần suất từ vẫn có thể cung cấp tín hiệu phân loại mạnh.

Điều này không có nghĩa posterior luôn được ước lượng chính xác. Naive Bayes có thể phân loại đúng nhiều mẫu nhưng xác suất dự đoán quá tự tin do đếm lặp bằng chứng từ các feature tương quan.

### 5.3. Hệ quả khi feature tương quan

Giả sử hai feature gần như là bản sao:

- $x_1$: email chứa từ “khuyến mãi”.
- $x_2$: email chứa cụm từ “ưu đãi đặc biệt”, gần như luôn xuất hiện cùng $x_1$.

Nếu cả hai đều làm likelihood Spam tăng, mô hình Naive Bayes nhân hai xác suất như thể hai nguồn bằng chứng độc lập. Thông tin thực tế có thể bị đếm nhiều lần, khiến posterior cực đoan hơn mức phù hợp.

Naive Bayes không yêu cầu feature phải độc lập trong dữ liệu thật để chạy, nhưng **độ tin cậy của xác suất hậu nghiệm phụ thuộc mức phù hợp của giả định và chất lượng ước lượng**.

### 5.4. Mô hình Bayes tổng quát và Naive Bayes

| Mô hình | Giả định likelihood | Đặc điểm |
| --- | --- | --- |
| Bayes generative tổng quát | Mô hình hóa phân phối chung các feature trong từng lớp. | Linh hoạt hơn nhưng có thể cần nhiều tham số/dữ liệu. |
| Naive Bayes | Phân rã likelihood thành tích các phân phối feature riêng theo lớp. | Đơn giản, nhanh, ít tham số; giả định độc lập có điều kiện. |

Có thể xây dựng mô hình sinh khác với Naive Bayes, chẳng hạn Gaussian class-conditional với ma trận hiệp phương sai đầy đủ. Khi đó các feature được phép tương quan trong từng lớp, nhưng việc ước lượng ma trận hiệp phương sai đòi hỏi đủ dữ liệu và có thể cần regularization.

## 6. Ước lượng prior và likelihood từ dữ liệu

Giả sử tập huấn luyện có $N$ quan sát, trong đó lớp $C_k$ có $N_k$ mẫu. Ước lượng maximum likelihood đơn giản cho prior:

$$
\widehat P(C_k)=\frac{N_k}{N}.
$$

Nếu có kiến thức bên ngoài hoặc cơ chế lấy mẫu làm thay đổi tỷ lệ lớp, prior có thể cần được điều chỉnh. Cần phân biệt tỷ lệ trong tập huấn luyện với tỷ lệ thật của quần thể triển khai.

Likelihood phụ thuộc loại feature và phân phối được giả định. Ví dụ:

- Với feature liên tục Gaussian, ước lượng trung bình và phương sai theo lớp.
- Với feature đếm Multinomial, ước lượng xác suất từng hạng mục trong lớp.
- Với feature nhị phân Bernoulli, ước lượng xác suất feature bằng 1 trong từng lớp.

### 6.1. Ước lượng Gaussian

Với feature liên tục $x_j$ và lớp $C_k$, giả định:

$$
x_j\mid Y=C_k\sim\mathcal N(\mu_{kj},\sigma_{kj}^{2}).
$$

Mật độ xác suất:

$$
p(x_j\mid C_k)=
\frac{1}{\sqrt{2\pi\sigma_{kj}^{2}}}
\exp\left(
-\frac{(x_j-\mu_{kj})^2}{2\sigma_{kj}^{2}}
\right).
$$

Ta ước lượng $\mu_{kj}$ và $\sigma_{kj}^{2}$ từ các quan sát thuộc lớp $C_k$. Gaussian Naive Bayes giả định các feature liên tục độc lập có điều kiện theo lớp, mỗi feature có mean và variance riêng cho mỗi lớp.

Với $N_k$ quan sát thuộc lớp $C_k$, các ước lượng maximum likelihood cơ bản:

$$
\hat\mu_{kj}=\frac{1}{N_k}
\sum_{i:y_i=C_k}x_{ij},
\qquad
\hat\sigma_{kj}^{2}=
\frac{1}{N_k}\sum_{i:y_i=C_k}
(x_{ij}-\hat\mu_{kj})^2.
$$

Ở đây mẫu số là $N_k$ vì đang viết ước lượng maximum likelihood của phương sai Gaussian. Một số thống kê mô tả khác dùng mẫu số $N_k-1$; không nên nhầm hai quy ước. Thư viện có thể thêm variance smoothing để tránh phương sai quá nhỏ về mặt số học.

### 6.2. Ước lượng Multinomial

Với vector đếm từ trong văn bản, $x_j$ có thể biểu thị số lần từ thứ $j$ xuất hiện. Trong lớp $C_k$, mô hình Multinomial dùng xác suất từ:

$$
\theta_{kj}=P(\text{từ }j\mid C_k),
\qquad
\sum_j\theta_{kj}=1.
$$

Likelihood của một vector đếm $\mathbf x$ có dạng Multinomial, tỷ lệ với:

$$
P(\mathbf x\mid C_k)\propto
\prod_j\theta_{kj}^{x_j}.
$$

Hệ số tổ hợp Multinomial không phụ thuộc lớp khi tổng số token được giữ cố định, nên có thể bỏ qua khi so sánh lớp cho cùng văn bản. Mô hình thường dùng count hoặc tần suất không âm, không dùng trực tiếp feature có giá trị âm.

### 6.3. Ước lượng Bernoulli

Với feature nhị phân $x_j\in\{0,1\}$, Bernoulli Naive Bayes ước lượng:

$$
\theta_{kj}=P(x_j=1\mid C_k).
$$

Với $N_k$ mẫu của lớp $C_k$ và $N_{kj}^{(1)}$ mẫu có feature $j$ bằng 1, ước lượng làm trơn:

$$
\hat\theta_{kj}=
\frac{N_{kj}^{(1)}+\alpha}{N_k+2\alpha}.
$$

Likelihood:

$$
P(\mathbf x\mid C_k)=
\prod_j
\theta_{kj}^{x_j}(1-\theta_{kj})^{1-x_j}.
$$

Bernoulli Naive Bayes xét cả sự hiện diện và vắng mặt của feature. Với dữ liệu văn bản, điều này khác Multinomial: một từ không xuất hiện cũng đóng góp thừa số $(1-\theta_{kj})$.

## 7. Làm trơn và xử lý xác suất bằng 0

### 7.1. Vấn đề xác suất bằng 0

Nếu một từ chưa từng xuất hiện trong lớp Spam ở tập huấn luyện, ước lượng tần suất trực tiếp có thể cho:

$$
\widehat P(\text{từ }j\mid S)=0.
$$

Vì Naive Bayes nhân các likelihood, chỉ một thừa số bằng 0 có thể khiến toàn bộ likelihood lớp đó bằng 0, bất kể các feature khác cung cấp bằng chứng mạnh đến đâu.

### 7.2. Laplace smoothing

Với dữ liệu đếm rời rạc có $V$ hạng mục, Laplace smoothing cộng 1 vào mỗi số đếm:

$$
\widehat P(w_j\mid C_k)=
\frac{N_{kj}+\alpha}
{\sum_{r=1}^{V}N_{kr}+\alpha V},
\qquad \alpha=1.
$$

Tổng quát, $\alpha>0$ là tham số làm trơn (additive/Lidstone smoothing). Khi $\alpha$ lớn hơn, phân phối được làm phẳng hơn; khi nhỏ, ước lượng gần với tần suất quan sát hơn.

### 7.3. Ví dụ làm trơn

Giả sử trong lớp Spam có 100 token:

- “khuyến mãi”: 20 lần.
- “nhận thưởng”: 0 lần.
- “hóa đơn”: 80 lần.

Với vocabulary gồm 3 từ và $\alpha=1$:

$$
P(\text{nhận thưởng}\mid S)
=\frac{0+1}{100+3}
\approx0{,}0097.
$$

Xác suất không còn bằng 0. Tương tự, xác suất của các từ khác cũng được điều chỉnh để tổng bằng 1.

Với Bernoulli Naive Bayes, smoothing được áp dụng cho số mẫu có feature bằng 1 và tổng số mẫu của lớp, không dùng đúng công thức tổng token Multinomial. Với Gaussian Naive Bayes, vấn đề thường gặp là variance bằng hoặc quá gần 0; thư viện có thể thêm một lượng variance nhỏ để ổn định số học.

### 7.4. Log probability để tránh underflow

Nhân nhiều xác suất nhỏ có thể tạo ra số quá nhỏ, khiến máy tính làm tròn thành 0 (*underflow*). Dùng log:

$$
\log P(C_k\mid\mathbf x)
=\log P(C_k)+
\sum_j\log P(x_j\mid C_k)
-\log P(\mathbf x).
$$

Vì $\log P(\mathbf x)$ giống nhau giữa các lớp, để chọn lớp ta có thể so sánh:

$$
\log P(C_k)+
\sum_j\log P(x_j\mid C_k).
$$

Đây là lý do các triển khai Naive Bayes thường làm việc với log prior và log likelihood thay vì nhân trực tiếp nhiều xác suất nhỏ.

## 8. Các biến thể Naive Bayes và cách chọn

Các biến thể Naive Bayes khác nhau chủ yếu ở phân phối được dùng để mô hình hóa feature có điều kiện theo lớp.

### 8.1. Gaussian Naive Bayes

Phù hợp khi feature là số liên tục và có thể xấp xỉ bằng phân phối Gaussian trong từng lớp:

$$
X_j\mid Y=C_k\sim\mathcal N(\mu_{kj},\sigma_{kj}^2).
$$

Ví dụ:

- Chiều dài, chiều rộng của mẫu hoa.
- Nhiệt độ, áp suất hoặc các phép đo cảm biến.
- Một số đặc trưng số đã được biến đổi phù hợp.

Giả định Gaussian không yêu cầu dữ liệu gộp của mọi lớp có phân phối chuẩn. Nó yêu cầu phân phối có điều kiện của từng feature trong từng lớp có thể được xấp xỉ bằng Gaussian. Các phân phối lệch mạnh, nhiều ngoại lệ hoặc đa đỉnh trong cùng lớp có thể làm giả định kém phù hợp.

### 8.2. Multinomial Naive Bayes

Phù hợp với vector không âm biểu diễn số lần xuất hiện hoặc số lượng:

- Bag-of-words đếm số từ.
- Số lần một sự kiện xuất hiện.
- Số lượng hạng mục theo nhóm.

Mô hình Multinomial thường dùng cho phân loại văn bản. Feature càng lớn biểu thị hạng mục xuất hiện càng nhiều. Không nên đưa trực tiếp giá trị âm hoặc feature liên tục tùy ý vào mô hình này.

### 8.3. Bernoulli Naive Bayes

Phù hợp với feature nhị phân:

- Từ có xuất hiện trong email hay không.
- Người dùng có nhấp vào một loại nội dung hay không.
- Một thuộc tính có đúng/sai.

Bernoulli Naive Bayes dùng cả sự hiện diện và vắng mặt của từng feature. Nếu dữ liệu đầu vào là count, cần chuyển thành nhị phân theo quy tắc rõ ràng hoặc chọn Multinomial Naive Bayes.

### 8.4. Complement Naive Bayes

Complement Naive Bayes là biến thể thường dùng cho phân loại văn bản mất cân bằng. Nó ước lượng trọng số dựa trên phần dữ liệu thuộc các lớp còn lại (complement) thay vì chỉ dựa trên lớp đang xét. Cách này có thể cải thiện kết quả trên một số tập văn bản lệch lớp, nhưng không bảo đảm tốt hơn trong mọi dữ liệu.

ComplementNB thường được dùng với feature count không âm. Cần đánh giá trên validation và kiểm tra xác suất đầu ra nếu ứng dụng cần posterior được hiệu chuẩn; không mặc định điểm số của mọi biến thể đều là xác suất calibration tốt.

### 8.5. So sánh nhanh

| Biến thể | Dạng feature | Giả định chính | Ví dụ |
| --- | --- | --- | --- |
| GaussianNB | Số liên tục | Gaussian độc lập có điều kiện theo lớp. | Đo lường cảm biến, kích thước vật thể. |
| MultinomialNB | Count không âm | Vector đếm theo phân phối Multinomial. | Bag-of-words, số lần xuất hiện. |
| BernoulliNB | Nhị phân | Mỗi feature là Bernoulli độc lập theo lớp. | Có/không có từ hoặc sự kiện. |
| ComplementNB | Count không âm | Ước lượng dựa trên phần bù của từng lớp. | Văn bản mất cân bằng. |

Không chọn biến thể chỉ dựa vào tên dữ liệu. Ví dụ văn bản có thể biểu diễn bằng count, binary presence hoặc TF-IDF; lựa chọn này ảnh hưởng đến mô hình và cần được kiểm chứng.

TF-IDF là vector không âm và thường được dùng thực nghiệm cùng MultinomialNB, nhưng giá trị của nó không còn là số lần đếm nguyên theo nghĩa Multinomial thuần túy. Đây là một cách biểu diễn đặc trưng hữu ích trong thực hành, không nên nhầm với giả định sinh count nguyên ban đầu.

## 9. Ví dụ phân loại văn bản bằng Multinomial Naive Bayes

Giả sử ta có email được biểu diễn bằng số lần xuất hiện của từ. Sau khi tách từ và biến đổi thành ma trận đếm, Multinomial Naive Bayes học prior của lớp và xác suất từng từ theo lớp.

### 9.1. Ví dụ nhỏ tính điểm lớp

Giả sử vocabulary có ba từ: “khuyến mãi”, “nhận thưởng”, “hóa đơn”. Sau smoothing, mô hình ước lượng:

| Từ | $P(w\mid Spam)$ | $P(w\mid Không\ spam)$ |
| --- | ---: | ---: |
| khuyến mãi | 0,50 | 0,10 |
| nhận thưởng | 0,30 | 0,05 |
| hóa đơn | 0,20 | 0,85 |

Và prior:

$$
P(Spam)=0{,}2,\qquad P(Không\ spam)=0{,}8.
$$

Email mới có vector đếm:

$$
\mathbf x=(1,1,0).
$$

Theo giả định Multinomial, các điểm chưa chuẩn hóa:

$$
Score(Spam)=0{,}2(0{,}50)^1(0{,}30)^1=0{,}03,
$$

$$
Score(Không\ spam)=0{,}8(0{,}10)^1(0{,}05)^1=0{,}004.
$$

Chuẩn hóa hai điểm:

$$
P(Spam\mid\mathbf x)=
\frac{0{,}03}{0{,}03+0{,}004}
\approx0{,}882.
$$

Theo MAP, email được dự đoán là Spam. Các xác suất trong bảng là **giả định để minh họa**, không phải thống kê của một tập email thực.

### 9.2. Huấn luyện với scikit-learn

~~~python
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    log_loss,
)

texts = [
    "khuyen mai nhan thuong ngay hom nay",
    "nhan qua tang va uu dai",
    "hoa don thang nay da duoc gui",
    "lich hop du an vao sang mai",
    "khuyen mai dac biet nhan qua",
    "xac nhan hoa don thanh toan",
    "nhan thuong khi dang ky ngay",
    "bao cao cong viec va lich hop",
]
labels = [
    "spam", "spam", "normal", "normal",
    "spam", "normal", "spam", "normal",
]

X_train, X_test, y_train, y_test = train_test_split(
    texts,
    labels,
    test_size=0.25,
    random_state=7,
    stratify=labels,
)

model = Pipeline([
    ("vectorizer", CountVectorizer()),
    ("classifier", MultinomialNB(alpha=1.0)),
])

model.fit(X_train, y_train)
predicted = model.predict(X_test)
probabilities = model.predict_proba(X_test)

print(classification_report(y_test, predicted))
print(confusion_matrix(y_test, predicted, labels=model.classes_))
print("Classes:", model.classes_)
print("Log loss:", log_loss(y_test, probabilities, labels=model.classes_))

new_emails = [
    "nhan thuong khuyen mai",
    "hoa don lich hop",
]
print(model.predict(new_emails))
print(model.predict_proba(new_emails))
~~~

Ví dụ rất nhỏ để minh họa API, không đủ để đánh giá chất lượng thực tế. Trong dự án thật, cần nhiều dữ liệu, quy tắc làm sạch và tách train/test phù hợp. Vectorizer phải được fit trong pipeline trên train, không fit trên toàn bộ văn bản trước khi chia tập.

### 9.3. Count hay binary?

Với MultinomialNB, số lần từ xuất hiện đóng góp theo số đếm. Nếu một từ xuất hiện 5 lần, nó đóng góp lũy thừa xác suất tương ứng. Với BernoulliNB, mỗi từ chỉ biểu diễn có/không; việc xuất hiện 1 lần hay 5 lần đều có cùng giá trị 1.

Hai cách biểu diễn có thể dẫn tới kết quả khác. Hãy thử:

- CountVectorizer + MultinomialNB.
- CountVectorizer(binary=True) + BernoulliNB.

Giữ cùng split và đánh giá bằng precision, recall, F1, log loss và calibration nếu xác suất được dùng để ra quyết định.

## 10. Ví dụ Gaussian Naive Bayes với feature liên tục

Giả sử bài toán phân loại mẫu hoa theo hai feature liên tục. GaussianNB ước lượng mean và variance của mỗi feature trong từng lớp rồi tính posterior.

~~~python
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import GaussianNB
from sklearn.metrics import accuracy_score, log_loss

iris = load_iris()
X = iris.data[:, [0, 2]]  # sepal length va petal length
y = iris.target

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    random_state=7,
    stratify=y,
)

model = GaussianNB()
model.fit(X_train, y_train)

predicted = model.predict(X_test)
probabilities = model.predict_proba(X_test)

print("Classes:", model.classes_)
print("Accuracy:", accuracy_score(y_test, predicted))
print("Log loss:", log_loss(y_test, probabilities))
print("First posterior:", probabilities[0])
~~~

Đây là ví dụ minh họa với dữ liệu Iris có sẵn trong scikit-learn. GaussianNB giả định hai feature độc lập có điều kiện theo lớp. Trong dữ liệu thật, chiều dài và chiều rộng các bộ phận có thể tương quan; mô hình vẫn có thể phân loại tốt nhưng posterior có thể chưa được hiệu chuẩn.

## 11. Đánh giá chất lượng xác suất

Một mô hình phân loại xác suất nên được đánh giá trên cả nhãn dự đoán và xác suất đầu ra.

### 11.1. Classification metrics

Các chỉ số thường dùng:

- Accuracy: tỷ lệ dự đoán đúng.
- Precision: trong số mẫu được dự đoán dương, tỷ lệ thực sự dương.
- Recall: trong số mẫu thực sự dương, tỷ lệ được phát hiện.
- F1: trung bình điều hòa giữa precision và recall.
- ROC-AUC: khả năng xếp hạng mẫu dương cao hơn mẫu âm trên các ngưỡng.
- Average Precision/PR-AUC: hữu ích khi lớp dương hiếm.

Không chỉ dựa vào accuracy khi dữ liệu mất cân bằng. Một mô hình dự đoán mọi mẫu là lớp đa số có thể đạt accuracy cao nhưng bỏ sót hầu hết lớp thiểu số.

### 11.2. Log loss

Log loss phạt mạnh các dự đoán xác suất tự tin nhưng sai. Với $K$ lớp và one-hot label $y_{ik}$:

$$
\operatorname{LogLoss}=
-\frac{1}{N}\sum_{i=1}^{N}
\sum_{k=1}^{K}y_{ik}\log p_{ik}.
$$

Nếu mẫu thực thuộc lớp $k$, chỉ xác suất $p_{ik}$ của lớp đúng đóng góp vào tổng. Xác suất lớp đúng càng nhỏ, log loss càng lớn. Vì vậy log loss đánh giá cả chất lượng xác suất, không chỉ lớp có điểm lớn nhất.

### 11.3. Calibration

Một mô hình được hiệu chuẩn tốt nếu trong nhóm các dự đoán có xác suất khoảng 0,8, gần 80% trường hợp thực sự thuộc lớp đó. Có thể kiểm tra bằng reliability diagram hoặc calibration curve.

Naive Bayes có thể tạo posterior quá cực đoan khi các feature tương quan vì giả định độc lập có điều kiện đếm lặp bằng chứng. Do đó, accuracy tốt không bảo đảm calibration tốt.

Nếu cần xác suất đáng tin cậy cho quyết định nghiệp vụ, có thể đánh giá và cân nhắc calibration như Platt scaling hoặc isotonic regression trên tập validation riêng hoặc bằng cross-validation phù hợp. Không fit bộ hiệu chuẩn trên test.

### 11.4. Chọn ngưỡng phân loại

Xác suất posterior có thể được chuyển thành nhãn bằng ngưỡng. Với lớp dương:

$$
\hat y=
\begin{cases}
1,&P(Y=1\mid\mathbf x)\ge t,\\
0,&\text{ngược lại}.
\end{cases}
$$

Ngưỡng $t=0{,}5$ là lựa chọn mặc định trong một số trường hợp loss đối xứng, nhưng không phải ngưỡng bắt buộc. Chọn ngưỡng trên validation theo chi phí false positive/false negative, công suất xử lý hoặc yêu cầu recall. Sau khi chọn, đánh giá một lần trên test độc lập.

## 12. Giới hạn của giả định sinh dữ liệu

### 12.1. Giả định Gaussian có thể không phù hợp

GaussianNB giả định mỗi feature liên tục có phân phối Gaussian trong từng lớp. Dữ liệu thực có thể:

- Lệch phải, có đuôi dài hoặc nhiều ngoại lệ.
- Có nhiều cụm trong cùng một lớp.
- Có quan hệ phi tuyến giữa feature.
- Bị chặn trong một khoảng hoặc chỉ nhận giá trị không âm.

Gaussian đơn cho mỗi feature/lớp có thể mô tả kém những phân phối này. Có thể xem xét biến đổi feature, mô hình phân phối khác hoặc mô hình có khả năng biểu diễn tương tác. Mọi biến đổi học tham số cần được fit trên train.

### 12.2. Phụ thuộc giữa feature

Giả định độc lập có điều kiện thường bị vi phạm trong dữ liệu thực:

- Các từ trong câu có quan hệ ngữ pháp/ngữ nghĩa.
- Chiều cao và cân nặng cùng phản ánh kích thước cơ thể.
- Nhiệt độ và độ ẩm có thể biến thiên cùng điều kiện môi trường.
- Các chỉ số tài chính có thể cùng phụ thuộc quy mô doanh nghiệp.

Khi feature tương quan mạnh, Naive Bayes có thể đếm lặp thông tin và ước lượng posterior quá tự tin. Một số cách xử lý:

- Loại bớt feature gần trùng nếu có lý do nghiệp vụ.
- Gộp feature thành đại lượng có ý nghĩa.
- Dùng mô hình có thể biểu diễn hiệp phương sai/tương tác.
- Kiểm tra calibration và hiệu năng ngoài mẫu thay vì chỉ nhìn accuracy.

Không nên xóa feature chỉ vì tương quan cao mà không kiểm tra thông tin riêng mà chúng cung cấp.

### 12.3. Thiếu dữ liệu

Các biến thể Naive Bayes chuẩn trong thư viện thường yêu cầu dữ liệu đầu vào đã được xử lý phù hợp; không thể mặc định NaN được hiểu là một giá trị hợp lệ.

Một số cách xử lý:

- Impute giá trị thiếu trong pipeline, với thống kê imputer fit trên train.
- Thêm cờ thiếu nếu việc thiếu dữ liệu có ý nghĩa.
- Dùng mô hình hoặc quy trình ước lượng likelihood hỗ trợ missing theo cơ chế đã định.

Nếu impute trước khi chia train/test, thống kê của validation/test có thể rò rỉ vào preprocessing. Nếu feature thiếu theo cơ chế khác nhau giữa các lớp, imputation đơn giản cũng có thể làm sai lệch likelihood.

### 12.4. Lớp hiếm và prior

Ước lượng prior bằng tỷ lệ mẫu:

$$
\widehat P(C_k)=\frac{N_k}{N}
$$

chỉ hợp lý nếu tỷ lệ lớp trong mẫu huấn luyện phản ánh quần thể mà mô hình cần phục vụ hoặc đã được điều chỉnh phù hợp.

Nếu dùng undersampling/oversampling để cân bằng dữ liệu, prior học từ mẫu đã cân bằng có thể không còn là prior thực tế. Một cách tiếp cận là:

1. Ước lượng likelihood từ dữ liệu huấn luyện theo thiết kế lấy mẫu.
2. Dùng prior của quần thể mục tiêu nếu có ước lượng đáng tin cậy.
3. Đánh giá posterior và calibration trên tập validation có phân phối gần production.

Không tự ý thay prior sau huấn luyện nếu giả định về cách lấy mẫu không rõ. Thay đổi prior mà không xét cách dữ liệu được chọn có thể làm xác suất lệch thêm.

### 12.5. Distribution shift

Nếu dữ liệu triển khai khác phân phối train, prior hoặc likelihood có thể thay đổi:

- **Prior shift:** tỷ lệ lớp thay đổi, nhưng phân phối feature trong từng lớp gần như giữ nguyên.
- **Covariate shift:** phân phối feature thay đổi, còn quan hệ nhãn có điều kiện được giả định tương đối ổn định.
- **Concept drift:** quan hệ giữa feature và nhãn thay đổi.

Naive Bayes không tự giải quyết được các dạng shift. Cần theo dõi tỷ lệ lớp, phân phối feature, calibration và metric theo thời gian; cập nhật mô hình khi có dữ liệu nhãn đáng tin cậy.

### 12.6. Likelihood của biến liên tục là mật độ

Với feature liên tục, xác suất tại đúng một giá trị $x$ bằng 0 trong phân phối liên tục. Đại lượng trong công thức Gaussian là **mật độ xác suất** $f(x\mid C_k)$, không phải xác suất khối tại một điểm. Khi tính posterior, ta dùng các mật độ có điều kiện cùng prior; evidence là mật độ biên tương ứng. Tỷ số theo Bayes vẫn cho posterior hợp lệ khi các mật độ được xác định nhất quán.

Trong tài liệu nhập môn, ký hiệu $P(x\mid C_k)$ thường được dùng ngắn gọn cho cả likelihood rời rạc và mật độ liên tục. Cần hiểu đúng ý nghĩa này khi chuyển từ ví dụ đếm từ sang feature số liên tục.

## 13. Quy trình xây dựng bộ phân loại Bayes

Một quy trình thực tế có thể gồm:

1. **Xác định nhãn và thời điểm dự đoán:** định nghĩa lớp, cửa sổ quan sát và đơn vị mẫu.
2. **Khảo sát feature:** phân biệt liên tục, đếm, nhị phân; xem thiếu dữ liệu, ngoại lệ và tương quan.
3. **Chọn mô hình sinh:** Gaussian, Multinomial, Bernoulli hoặc biến thể phù hợp với kiểu dữ liệu.
4. **Chia dữ liệu:** dùng stratified split cho phân loại IID; dùng group/time split khi dữ liệu có phụ thuộc nhóm hoặc thời gian.
5. **Xây pipeline:** fit vectorizer, imputer hoặc preprocessing trên train; không fit trên toàn bộ dữ liệu trước khi chia.
6. **Ước lượng prior/likelihood:** chọn smoothing hoặc tham số ổn định phù hợp.
7. **Đánh giá nhãn:** confusion matrix, precision, recall, F1, ROC-AUC hoặc Average Precision tùy bài toán.
8. **Đánh giá xác suất:** log loss, calibration curve và độ tin cậy theo phân khúc.
9. **Chọn quyết định:** đặt threshold hoặc cost matrix theo chi phí nghiệp vụ trên validation.
10. **Kiểm tra độ bền:** đánh giá theo thời gian, nhóm và phân phối dữ liệu mới.

### 13.1. So sánh với baseline

Naive Bayes thường là baseline nhanh và dễ diễn giải cho một số bài toán. Nên so sánh với:

- Dummy classifier để kiểm tra mức nền theo tỷ lệ lớp.
- Logistic regression làm mô hình discriminative đơn giản.
- Một mô hình cây hoặc ensemble nếu có tương tác phi tuyến.

Giữ cùng split, cùng nhãn, cùng quy trình đánh giá và cùng tập feature hợp lệ. Nếu Naive Bayes có accuracy tương đương nhưng log loss kém, có thể nó xếp lớp khá tốt nhưng xác suất chưa đủ tin cậy.

### 13.2. Không diễn giải likelihood như quan hệ nhân quả

Nếu một từ có xác suất cao trong lớp Spam, điều đó không chứng minh từ đó gây ra spam. Likelihood là quan hệ thống kê theo mô hình và tập dữ liệu, chịu ảnh hưởng của cách lấy mẫu, thời gian, nguồn dữ liệu và các feature liên quan.

Để kết luận nhân quả cần thiết kế nghiên cứu và giả định nhân quả riêng. Bộ phân loại Bayes chủ yếu mô tả và dự đoán xác suất lớp theo dữ liệu quan sát.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Nhầm prior với likelihood | Dùng sai thành phần khi tính posterior. | Prior là xác suất lớp; likelihood là khả năng dữ liệu khi đã biết lớp. |
| Nhầm posterior với prior | Bỏ qua bằng chứng từ feature. | Tính posterior bằng Bayes và chuẩn hóa qua evidence. |
| Coi Naive Bayes giả định feature độc lập vô điều kiện | Hiểu sai giả định cốt lõi. | Nêu rõ độc lập có điều kiện theo lớp. |
| Coi giả định độc lập luôn đúng | Posterior có thể quá tự tin khi feature tương quan. | Đánh giá calibration và xem xét phụ thuộc feature. |
| Dùng GaussianNB cho count văn bản tùy ý | Likelihood có thể không phù hợp bản chất dữ liệu. | Chọn Multinomial/Bernoulli theo biểu diễn. |
| Dùng MultinomialNB với feature âm | Không phù hợp mô hình count không âm. | Kiểm tra miền giá trị và preprocessing. |
| Không làm trơn xác suất đếm | Một count bằng 0 có thể triệt likelihood lớp. | Dùng smoothing phù hợp và chọn alpha trên validation. |
| Nhân xác suất trực tiếp với nhiều feature | Underflow số học. | Tính log prior và log likelihood. |
| Mặc định predict_proba đã calibration tốt | Quyết định nghiệp vụ dựa trên xác suất lệch. | Đánh giá log loss/reliability và hiệu chuẩn khi cần. |
| Dùng prior từ tập đã cân bằng như prior production | Posterior lệch theo tỷ lệ lớp giả tạo. | Xem xét cơ chế lấy mẫu và prior quần thể. |
| Chọn ngưỡng 0,5 cho mọi bài toán | Bỏ qua chi phí lỗi không đối xứng. | Chọn threshold theo cost matrix và validation. |
| Fit vectorizer/imputer trên toàn bộ dữ liệu | Rò rỉ thông tin từ validation/test. | Đặt preprocessing trong pipeline fit trên train. |

## 15. Bài tập tự luyện

### Bài 1 — Tính posterior hai lớp

Một hệ thống có hai lớp A và B:

$$
P(A)=0{,}3,\qquad P(B)=0{,}7.
$$

Một tín hiệu X có:

$$
P(X\mid A)=0{,}8,\qquad P(X\mid B)=0{,}2.
$$

a. Tính evidence $P(X)$.

b. Tính $P(A\mid X)$ và $P(B\mid X)$.

c. Dự đoán theo MAP.

### Bài 2 — Vai trò của prior

Giữ likelihood của bài 1 nhưng thay prior thành $P(A)=0{,}05$ và $P(B)=0{,}95$.

a. Tính lại posterior của A.

b. Vì sao cùng một tín hiệu X có thể dẫn đến quyết định khác?

### Bài 3 — Độc lập có điều kiện

Một bộ lọc spam dùng hai feature:

- $x_1$: email có từ “khuyến mãi”.
- $x_2$: email có cụm “nhận thưởng”.

Hai feature thường xuất hiện cùng nhau trong email quảng cáo.

a. Naive Bayes giả định điều gì về $x_1,x_2$ khi đã biết lớp?

b. Nếu hai feature phụ thuộc mạnh, posterior có thể bị ảnh hưởng như thế nào?

c. Điều đó có nhất thiết làm accuracy giảm không?

### Bài 4 — Gaussian, Multinomial hay Bernoulli?

Chọn biến thể phù hợp nhất cho từng dạng:

a. Nhiệt độ, áp suất, độ rung của thiết bị.

b. Số lần mỗi từ xuất hiện trong email.

c. Một từ có xuất hiện hay không.

d. Nêu một giới hạn của mỗi lựa chọn.

### Bài 5 — Laplace smoothing

Trong lớp Spam, vocabulary có 4 từ và tổng số token là 200. Từ “hoàn tiền” chưa xuất hiện.

a. Tính xác suất của từ đó với $\alpha=1$.

b. Nếu $\alpha=2$, xác suất thay đổi thế nào?

c. Vì sao smoothing không phải bằng chứng từ đó thực sự phổ biến trong lớp Spam?

### Bài 6 — Chi phí sai lầm

Một mô hình ước lượng xác suất gian lận $p=0{,}08$. Chi phí false positive là 2 đơn vị, false negative là 18 đơn vị; dự đoán đúng có chi phí 0.

a. Tính ngưỡng Bayes theo chi phí.

b. Có nên đánh dấu mẫu này là gian lận theo quy tắc chi phí không?

### Bài 7 — Đánh giá xác suất

Hai mô hình có accuracy tương đương. Mô hình A có log loss thấp hơn nhưng posterior thường tập trung quanh 0,5; mô hình B dự đoán nhiều xác suất 0,99 nhưng đôi khi sai.

a. Mô hình nào đang được log loss đánh giá tốt hơn?

b. Vì sao accuracy không đủ để so sánh hai mô hình xác suất?

c. Cần kiểm tra thêm biểu đồ nào để xem calibration?

### Bài 8 — Thiết kế thực nghiệm

Bạn xây bộ lọc spam bằng MultinomialNB. Hãy mô tả:

- Cách chia dữ liệu.
- Cách đặt CountVectorizer trong pipeline.
- Cách chọn alpha.
- Các metric đánh giá nhãn và xác suất.
- Cách chọn ngưỡng nếu chi phí bỏ sót spam khác chi phí chặn nhầm email hợp lệ.

### Gợi ý tự đối chiếu

1. (a) $P(X)=0{,}8(0{,}3)+0{,}2(0{,}7)=0{,}38$. (b) $P(A\mid X)=0{,}24/0{,}38\approx0{,}632$; $P(B\mid X)=0{,}14/0{,}38\approx0{,}368$. (c) Chọn A.
2. (a) $P(A\mid X)=0{,}8(0{,}05)/[0{,}8(0{,}05)+0{,}2(0{,}95)]=0{,}04/0{,}23\approx0{,}174$. (b) Prior B lớn hơn nhiều nên bằng chứng X chưa đủ để posterior A vượt B.
3. (a) $P(x_1,x_2\mid C)=P(x_1\mid C)P(x_2\mid C)$. (b) Mô hình có thể đếm lặp tín hiệu và tạo posterior quá cực đoan. (c) Không nhất thiết; thứ tự lớp vẫn có thể đúng dù xác suất chưa calibration.
4. (a) GaussianNB. (b) MultinomialNB. (c) BernoulliNB. (d) Gaussian có thể không mô tả tốt phân phối lệch/đa đỉnh; Multinomial cần count không âm và giả định multinomial; Bernoulli bỏ thông tin số lần xuất hiện.
5. (a) $(0+1)/(200+4)=1/204\approx0{,}00490$. (b) $(0+2)/(200+8)=2/208\approx0{,}00962$, lớn hơn do prior smoothing mạnh hơn. (c) Đây là quy ước làm trơn để tránh xác suất 0, không phải quan sát mới.
6. (a) $t=C_{FP}/(C_{FP}+C_{FN})=2/20=0{,}1$. (b) Vì $0{,}08<0{,}1$, dự đoán âm có rủi ro kỳ vọng thấp hơn theo chi phí đã cho.
7. (a) A có log loss tốt hơn theo dữ kiện. (b) Accuracy chỉ xét nhãn sau ngưỡng, bỏ qua mức độ tự tin và chất lượng xác suất. (c) Reliability diagram/calibration curve.
8. Dùng stratified split nếu dữ liệu IID; nếu email lặp theo người gửi hoặc có thời gian, cân nhắc group/time split. Đặt CountVectorizer và MultinomialNB trong Pipeline; chọn alpha bằng cross-validation trên train; đánh giá precision/recall/F1, Average Precision, log loss và calibration; chọn threshold theo cost matrix trên validation, test chỉ đánh giá cuối.

## 16. Checklist khi sử dụng bộ phân loại Bayes

- [ ] Đã định nghĩa lớp, đơn vị quan sát và thời điểm dự đoán?
- [ ] Đã phân biệt prior, likelihood, evidence và posterior?
- [ ] Đã xác định mô hình sinh phù hợp với loại feature?
- [ ] Nếu dùng Naive Bayes, đã hiểu giả định độc lập có điều kiện theo lớp?
- [ ] Đã kiểm tra feature tương quan, phân phối và giá trị thiếu?
- [ ] Đã chọn Gaussian/Multinomial/Bernoulli theo đúng dạng dữ liệu?
- [ ] Đã xử lý xác suất 0 bằng smoothing hoặc phương pháp phù hợp?
- [ ] Đã dùng log probability để tránh underflow?
- [ ] Prior có phản ánh quần thể mục tiêu và cơ chế lấy mẫu không?
- [ ] Đã chia dữ liệu theo nhóm/thời gian khi giả định IID không phù hợp?
- [ ] Đã đánh giá cả metric phân loại và chất lượng xác suất?
- [ ] Đã kiểm tra calibration nếu posterior dùng cho quyết định?
- [ ] Đã chọn ngưỡng theo chi phí sai lầm trên validation?
- [ ] Đã so sánh với baseline phù hợp và giữ test độc lập?
- [ ] Đã theo dõi distribution shift sau triển khai?

## 17. Tổng kết

Bộ phân loại Bayes kết hợp **prior** và **likelihood** để suy ra **posterior**:

$$
P(C_k\mid\mathbf x)\propto
P(\mathbf x\mid C_k)P(C_k).
$$

Với loss 0–1, quy tắc MAP chọn lớp có posterior lớn nhất. Nếu chi phí sai lầm không đối xứng, cần chọn hành động có rủi ro hậu nghiệm thấp nhất thay vì mặc định ngưỡng 0,5.

Góc nhìn sinh dữ liệu mô tả prior của lớp và phân phối feature có điều kiện theo lớp. Naive Bayes đơn giản hóa likelihood bằng giả định các feature độc lập có điều kiện theo lớp; GaussianNB, MultinomialNB và BernoulliNB phù hợp với các dạng feature khác nhau. Giả định này có thể sai trong thực tế nhưng mô hình vẫn hữu ích; cần kiểm tra calibration, chất lượng dự đoán và độ bền trên dữ liệu chưa thấy.

**Một bộ phân loại xác suất tốt không chỉ dự đoán đúng lớp mà còn cần đưa ra xác suất đáng tin cậy và hỗ trợ quyết định phù hợp với chi phí nghiệp vụ.**
