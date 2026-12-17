# Conditional Random Field cho bài toán gán nhãn chuỗi

Khi xử lý một câu, ta thường cần gán nhãn cho từng từ trong khi nhãn của các từ có liên hệ với nhau. Ví dụ, trong nhận dạng thực thể có tên (Named Entity Recognition, NER), từ “Nguyễn” có thể được gán nhãn bắt đầu tên người, còn từ “An” ngay sau đó cần được gán nhãn tiếp nối cùng thực thể. Nếu phân loại từng từ độc lập, mô hình có thể tạo ra chuỗi nhãn mâu thuẫn như một nhãn “bên trong thực thể” xuất hiện mà không có nhãn bắt đầu phù hợp.

**Conditional Random Field (CRF, trường ngẫu nhiên có điều kiện)** là mô hình xác suất dùng để dự đoán một cấu trúc nhãn cho toàn bộ chuỗi đầu vào. Với linear-chain CRF, mô hình tính điểm cho các chuỗi nhãn dựa trên đặc trưng của đầu vào và quan hệ giữa các nhãn lân cận, sau đó chuẩn hóa điểm trên tất cả chuỗi nhãn có thể. Nhờ vậy, quyết định tại một vị trí được xem xét cùng các quyết định ở những vị trí khác.

Bài học thuộc chương **Mô hình chuỗi** của module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. CRF là một mô hình có điều kiện cổ điển phù hợp với gán nhãn chuỗi như POS tagging, NER và phân tích chuỗi sự kiện.

Sau bài học, bạn có thể:

- Giải thích bài toán gán nhãn chuỗi và sự phụ thuộc giữa các nhãn.
- Phân biệt CRF với HMM và mô hình Markov có điều kiện (MEMM).
- Viết phân phối \(P(y\mid x)\) của linear-chain CRF.
- Hiểu vai trò của hàm đặc trưng, trọng số, điểm chuỗi và partition function.
- Giải thích cách Forward–Backward tính xác suất chuẩn hóa và marginal.
- Dùng Viterbi để tìm chuỗi nhãn có xác suất lớn nhất.
- Mô tả cách huấn luyện CRF bằng conditional log-likelihood và regularization.
- Áp dụng ràng buộc chuyển nhãn như BIO cho NER.
- Đánh giá mô hình bằng token-level và entity-level metrics.
- Nhận biết giới hạn, rủi ro leakage và các lỗi khi triển khai.

## 1. Bài toán gán nhãn chuỗi

Cho một chuỗi đầu vào:

$$
x=(x_1,x_2,\ldots,x_T),
$$

ta cần dự đoán chuỗi nhãn có cùng độ dài:

$$
y=(y_1,y_2,\ldots,y_T).
$$

Mỗi \(x_t\) có thể là một từ, một quan sát cảm biến hoặc một sự kiện; mỗi \(y_t\) là nhãn tương ứng.

Ví dụ với câu “Nguyễn An làm việc tại Đà Nẵng”:

| Token | Nhãn BIO minh họa |
| --- | --- |
| Nguyễn | B-PER |
| An | I-PER |
| làm | O |
| việc | O |
| tại | O |
| Đà | B-LOC |
| Nẵng | I-LOC |

Trong quy ước BIO:

- B-X: bắt đầu một thực thể loại X.
- I-X: tiếp tục thực thể loại X.
- O: không thuộc thực thể được gán nhãn.

Nhãn ở vị trí hiện tại phụ thuộc vào từ hiện tại, ngữ cảnh xung quanh và tính hợp lệ của chuỗi nhãn. Ví dụ, một nhãn I-PER thường cần đứng sau B-PER hoặc I-PER, không thể tùy ý xuất hiện sau O.

### 1.1. Một số ứng dụng

- Part-of-Speech tagging: gán loại từ như danh từ, động từ, tính từ.
- Named Entity Recognition: nhận dạng tên người, tổ chức, địa điểm.
- Chunking: xác định cụm danh từ, cụm động từ.
- Phân tích chuỗi sự kiện: gán trạng thái cho từng thời điểm của thiết bị.
- Gán nhãn sinh học: xác định vùng chức năng trên chuỗi DNA hoặc protein.

## 2. Vì sao cần mô hình hóa cả chuỗi nhãn?

Một cách đơn giản là huấn luyện bộ phân loại riêng cho từng token:

$$
\hat y_t=\arg\max_{y_t}P(y_t\mid x).
$$

Cách này có thể tận dụng ngữ cảnh đầu vào, nhưng từng quyết định nhãn không nhất thiết tương thích với nhau. Ví dụ mô hình có thể dự đoán I-ORG ở đầu câu hoặc tạo một chuỗi nhãn vi phạm quy tắc BIO.

CRF đánh giá toàn bộ chuỗi:

$$
\hat y=\arg\max_y P(y\mid x).
$$

Điểm của một nhãn có thể phụ thuộc vào nhãn đứng trước, đặc trưng của token hiện tại và đặc trưng của toàn bộ đầu vào. Mô hình chọn chuỗi nhãn tốt nhất theo một mục tiêu thống nhất.

### 2.1. Linear-chain CRF

Linear-chain CRF là CRF có cấu trúc đồ thị dạng chuỗi. Mỗi biến nhãn \(Y_t\) liên kết với biến lân cận \(Y_{t-1}\) và đầu vào x được coi là đã biết.

Một cách hình dung:

```text
x1       x2       x3       x4
|        |        |        |
Y1 ----- Y2 ----- Y3 ----- Y4
```

Các nút \(Y_t\) là nhãn cần dự đoán; các cạnh nối nhãn lân cận giúp mô hình học tính tương thích của chuyển tiếp. Đây là cấu trúc phù hợp khi mỗi token có một nhãn và phụ thuộc chủ yếu được biểu diễn giữa các vị trí liền kề.

CRF tổng quát có thể có cấu trúc đồ thị khác hoặc phụ thuộc bậc cao. Bài học tập trung vào linear-chain CRF vì đây là dạng kinh điển cho gán nhãn chuỗi.

## 3. CRF là mô hình xác suất có điều kiện

CRF mô hình hóa trực tiếp:

$$
P(y\mid x),
$$

tức xác suất chuỗi nhãn y khi đã biết toàn bộ chuỗi đầu vào x.

Điểm này khác với mô hình sinh (generative model) như HMM, vốn mô hình hóa xác suất chung:

$$
P(x,y)=P(y)P(x\mid y).
$$

Từ mô hình sinh có thể suy ra \(P(y\mid x)\) bằng Bayes. CRF không cần xây dựng một mô hình đầy đủ cho cách đầu vào x được sinh ra; nó tập trung vào phân phối nhãn có điều kiện theo x.

### 3.1. Lợi ích của mô hình có điều kiện

CRF có thể sử dụng nhiều đặc trưng chồng lấp và phụ thuộc phong phú của đầu vào, chẳng hạn:

- Token hiện tại viết hoa hay viết thường.
- Token có chứa chữ số, dấu gạch nối hoặc hậu tố đặc biệt không.
- Từ đứng trước và đứng sau là gì.
- Từ có xuất hiện trong từ điển tên người hoặc địa danh không.
- Nhãn hiện tại có tương thích với nhãn trước đó không.

Mô hình không cần giả định rằng các quan sát độc lập theo cùng cấu trúc phát xạ của HMM. Tuy vậy, CRF vẫn có những giả định cấu trúc riêng về quan hệ giữa các nhãn.

### 3.2. Conditional không có nghĩa là nhân quả

Từ “có điều kiện” chỉ nói về phân phối xác suất \(P(y\mid x)\). Nó không có nghĩa đầu vào gây ra nhãn theo quan hệ nhân quả, cũng không hàm ý mô hình có thể dự đoán tương lai nếu đặc trưng chứa thông tin tương lai.

## 4. Hàm điểm của linear-chain CRF

Với một chuỗi đầu vào x và chuỗi nhãn y, CRF tính một điểm thực:

$$
S_\theta(x,y).
$$

Điểm càng cao thì chuỗi nhãn càng được mô hình ưu tiên. Dạng phổ biến dùng các hàm đặc trưng:

$$
S_\theta(x,y)=
\sum_{t=1}^{T}\sum_{k=1}^{K}
\theta_k f_k(y_{t-1},y_t,x,t).
$$

Trong đó:

- \(f_k\) là hàm đặc trưng, thường trả về giá trị nhị phân hoặc số thực.
- \(\theta_k\) là trọng số được học cho đặc trưng k.
- t là vị trí trong chuỗi.
- \(y_{t-1},y_t\) biểu diễn nhãn trước và nhãn hiện tại.

Có thể thêm trạng thái bắt đầu, kết thúc hoặc các đặc trưng chỉ phụ thuộc nhãn hiện tại. Ký hiệu \(y_0\) có thể được xem là một nhãn START đặc biệt.

### 4.1. Đặc trưng phát xạ (state features)

Đặc trưng phát xạ liên hệ nhãn tại vị trí t với đầu vào:

$$
f_k(y_t,x,t).
$$

Ví dụ:

- Đặc trưng bằng 1 nếu từ hiện tại là “Hà” và nhãn là B-LOC.
- Đặc trưng bằng 1 nếu token viết hoa và nhãn là B-PER.
- Đặc trưng bằng 1 nếu từ hiện tại có hậu tố “-tion” và nhãn là NOUN.

### 4.2. Đặc trưng chuyển tiếp (transition features)

Đặc trưng chuyển tiếp liên hệ hai nhãn liền nhau:

$$
g_r(y_{t-1},y_t).
$$

Ví dụ:

- Tăng điểm cho chuyển B-PER → I-PER.
- Tăng điểm cho chuyển O → B-ORG.
- Giảm điểm cho chuyển O → I-LOC nếu quy tắc nhãn không cho phép.

Trong linear-chain CRF, các điểm phát xạ và chuyển tiếp được cộng lại thành điểm toàn chuỗi.

### 4.3. Ví dụ về trọng số

Giả sử một đặc trưng là “token viết hoa và nhãn hiện tại là B-PER”. Nếu trọng số của đặc trưng dương, các vị trí có đặc trưng này được cộng điểm khi gán B-PER. Nếu trọng số âm, mô hình giảm ưu tiên nhãn đó trong bối cảnh tương ứng.

Trọng số không phải xác suất. Chỉ sau khi tổng hợp điểm của các đặc trưng và chuẩn hóa trên mọi chuỗi nhãn, ta mới nhận được xác suất.

## 5. Phân phối xác suất và partition function

CRF chuyển điểm chuỗi thành xác suất bằng hàm mũ và một hệ số chuẩn hóa:

$$
\boxed{
P_\theta(y\mid x)=
\frac{\exp(S_\theta(x,y))}
{Z_\theta(x)}
}
$$

Trong đó partition function:

$$
Z_\theta(x)=
\sum_{y'\in\mathcal Y(x)}
\exp(S_\theta(x,y')).
$$

\(\mathcal Y(x)\) là tập tất cả chuỗi nhãn hợp lệ có thể gán cho x. Nếu không có ràng buộc, với L nhãn và T token, số chuỗi là \(L^T\).

Partition function đảm bảo tổng xác suất trên tất cả chuỗi nhãn bằng 1:

$$
\sum_{y\in\mathcal Y(x)}P_\theta(y\mid x)=1.
$$

Điểm chuỗi không bị giới hạn trong [0,1], nhưng xác suất sau chuẩn hóa nằm trong [0,1].

### 5.1. Tại sao không chỉ lấy chuỗi có điểm cao nhất?

Nếu chỉ lấy chuỗi có điểm cao nhất, ta có thể giải mã nhãn nhưng không có phân phối xác suất chuẩn hóa để so sánh độ bất định. Partition function tạo ra phân phối trên toàn bộ chuỗi, từ đó có thể tính likelihood, marginal và huấn luyện bằng maximum likelihood.

### 5.2. Ràng buộc chuỗi nhãn

Có thể loại bỏ các chuỗi không hợp lệ bằng cách đặt điểm của chúng bằng âm vô cùng:

$$
S_\theta(x,y)=-\infty
\quad\text{nếu y vi phạm ràng buộc.}
$$

Khi đó \(\exp(S)=0\), nên chuỗi không hợp lệ không đóng góp vào partition function và không thể được chọn khi giải mã.

Ràng buộc phải được áp dụng nhất quán trong huấn luyện và suy luận. Nếu dữ liệu gán nhãn có chuỗi không hợp lệ, cần sửa hoặc xác định rõ chính sách trước khi huấn luyện.

## 6. Ví dụ số: chuẩn hóa điểm trên các chuỗi nhãn

Xét chuỗi hai token và hai nhãn A, B. Giả sử điểm toàn chuỗi đã được tính từ đặc trưng phát xạ và chuyển tiếp như sau:

| Chuỗi nhãn | Điểm \(S(x,y)\) |
| --- | ---: |
| A-A | 1,9 |
| A-B | 1,0 |
| B-A | 0,6 |
| B-B | 0,3 |

Partition function là:

$$
Z(x)=e^{1,9}+e^{1,0}+e^{0,6}+e^{0,3}
\approx12,5762.
$$

Xác suất của chuỗi A-A:

$$
P(A\!-\!A\mid x)=
\frac{e^{1,9}}{12,5762}
\approx0,5317.
$$

Tương tự, các xác suất của A-B, B-A và B-B xấp xỉ lần lượt là 0,2162; 0,1448 và 0,1073. Tổng bốn xác suất bằng 1 (sai khác nhỏ có thể do làm tròn).

Ví dụ cho thấy CRF không xem điểm 1,9 là xác suất 1,9. Nó so sánh điểm với tất cả chuỗi ứng viên thông qua partition function.

## 7. Forward–Backward trong CRF

Tính partition function bằng cách liệt kê \(L^T\) chuỗi là quá tốn kém. Linear-chain CRF có thể dùng quy hoạch động tương tự HMM, nhưng các đại lượng là điểm có điều kiện và được chuẩn hóa bằng partition function.

Viết điểm chuỗi dưới dạng:

$$
S(x,y)=s_{start}(y_1,x)+
\sum_{t=1}^{T}u_t(y_t,x)
+\sum_{t=2}^{T}a(y_{t-1},y_t)
+s_{end}(y_T,x),
$$

trong đó \(u_t\) là điểm phát xạ tại vị trí t, \(a(i,j)\) là điểm chuyển từ nhãn i sang j. Điểm start/end có thể bằng 0 nếu mô hình không dùng đặc trưng biên.

### 7.1. Forward

Đặt \(\alpha_t(j)\) là tổng trọng số của mọi đoạn nhãn từ 1 đến t kết thúc tại nhãn j:

$$
\alpha_1(j)=
\exp(s_{start}(j,x)+u_1(j,x)).
$$

Với \(t\ge2\):

$$
\alpha_t(j)=
\exp(u_t(j,x))
\sum_i \alpha_{t-1}(i)\exp(a(i,j)).
$$

Kết thúc:

$$
Z(x)=\sum_j\alpha_T(j)\exp(s_{end}(j,x)).
$$

Khi tính trực tiếp, nên dùng log-space và log-sum-exp để tránh tràn hoặc underflow số học.

### 7.2. Backward

Backward tính tổng trọng số của mọi đoạn nhãn tương lai với điều kiện nhãn hiện tại đã biết. Khởi tạo:

$$
\beta_T(i)=\exp(s_{end}(i,x)).
$$

Đệ quy ngược:

$$
\beta_t(i)=
\sum_j\exp(a(i,j)+u_{t+1}(j,x))\beta_{t+1}(j).
$$

Marginal của nhãn tại vị trí t:

$$
P(Y_t=j\mid x)=
\frac{\alpha_t(j)\beta_t(j)}{Z(x)}.
$$

Marginal cho biết xác suất của một nhãn tại một vị trí, sau khi đã xét toàn bộ chuỗi đầu vào và tất cả cấu hình nhãn còn lại.

### 7.3. Marginal của một cặp nhãn

Ta cũng có thể tính xác suất của hai nhãn liền nhau:

$$
P(Y_{t-1}=i,Y_t=j\mid x)=
\frac{
\alpha_{t-1}(i)
\exp(a(i,j)+u_t(j,x))
\beta_t(j)
}{Z(x)}.
$$

Đại lượng này hữu ích khi tính kỳ vọng số lần xuất hiện của đặc trưng chuyển tiếp trong quá trình huấn luyện.

Với L nhãn và T token, Forward–Backward cho linear-chain CRF có độ phức tạp \(O(TL^2)\) khi ma trận chuyển đầy đủ.

## 8. Viterbi: giải mã chuỗi nhãn tốt nhất

Sau khi đã học tham số, mục tiêu giải mã thường là tìm chuỗi nhãn có xác suất có điều kiện lớn nhất:

$$
\hat y=\arg\max_{y\in\mathcal Y(x)}P_\theta(y\mid x).
$$

Vì partition function \(Z_\theta(x)\) giống nhau với mọi y ứng viên của cùng một x, ta có thể tối đa hóa điểm chuỗi:

$$
\hat y=\arg\max_y S_\theta(x,y).
$$

Viterbi giải bài toán này bằng quy hoạch động.

### 8.1. Công thức đệ quy

Đặt \(\delta_t(j)\) là điểm lớn nhất của một đoạn nhãn kết thúc tại j ở thời điểm t:

$$
\delta_1(j)=s_{start}(j,x)+u_1(j,x).
$$

Với \(t\ge2\):

$$
\delta_t(j)=u_t(j,x)+
\max_i[\delta_{t-1}(i)+a(i,j)].
$$

Lưu chỉ số nhãn trước đó đạt cực đại:

$$
\psi_t(j)=
\arg\max_i[\delta_{t-1}(i)+a(i,j)].
$$

Ở cuối chuỗi, chọn nhãn có tổng điểm sau khi cộng end score lớn nhất, rồi lần ngược các con trỏ \(\psi\) để thu được toàn bộ chuỗi.

### 8.2. Áp dụng ràng buộc BIO

Với BIO, có thể đặt điểm chuyển bằng âm vô cùng cho các chuyển không hợp lệ. Ví dụ:

- START → I-PER: không hợp lệ.
- O → I-PER: không hợp lệ.
- B-LOC → I-PER: không hợp lệ.
- B-PER → I-PER: hợp lệ.
- I-PER → I-PER: hợp lệ.
- O → B-PER: hợp lệ.

Ràng buộc phải xét cả vị trí đầu và cuối chuỗi. Khi giải mã, Viterbi sẽ không chọn đường đi chứa chuyển tiếp có điểm âm vô cùng.

### 8.3. Viterbi và argmax từng token

Nếu chỉ chọn nhãn có marginal cao nhất tại từng token, chuỗi thu được có thể không phải chuỗi có điểm toàn cục cao nhất. Viterbi xét cả điểm phát xạ và chuyển tiếp, nên bảo đảm chuỗi được chọn là tối ưu theo hàm điểm của CRF.

Hai cách có thể cho cùng kết quả nhưng không có bảo đảm luôn trùng nhau.

## 9. Huấn luyện CRF bằng conditional log-likelihood

Trong tập huấn luyện có N chuỗi được gán nhãn:

$$
\mathcal D=\{(x^{(n)},y^{(n)})\}_{n=1}^{N},
$$

ta muốn tăng xác suất mà mô hình gán cho chuỗi nhãn đúng.

Conditional log-likelihood:

$$
\ell(\theta)=
\sum_{n=1}^{N}
\log P_\theta(y^{(n)}\mid x^{(n)}).
$$

Thay công thức CRF:

$$
\ell(\theta)=
\sum_{n=1}^{N}
\left[
S_\theta(x^{(n)},y^{(n)})
-\log Z_\theta(x^{(n)})
\right].
$$

Hạng thứ nhất tăng điểm cho chuỗi nhãn đúng. Hạng thứ hai trừ đi log partition function, nhờ đó mô hình phải so sánh chuỗi đúng với tất cả chuỗi nhãn có thể, không chỉ học tăng điểm chuỗi đúng vô hạn.

### 9.1. Gradient: đếm thực tế trừ kỳ vọng

Với một đặc trưng \(f_k\), gradient có dạng:

$$
\frac{\partial\ell}{\partial\theta_k}
=
\sum_n
\left[
F_k(x^{(n)},y^{(n)})
-\mathbb E_{P_\theta(y\mid x^{(n)})}
F_k(x^{(n)},y)
\right],
$$

trong đó \(F_k\) là tổng giá trị đặc trưng k trên toàn chuỗi.

Trực giác:

- Nếu đặc trưng xuất hiện nhiều trong chuỗi nhãn đúng hơn mức mô hình kỳ vọng, trọng số có xu hướng tăng.
- Nếu mô hình dự đoán đặc trưng đó quá thường xuyên so với dữ liệu gán nhãn, trọng số có xu hướng giảm.

Forward–Backward giúp tính kỳ vọng của các đặc trưng nút và cạnh mà không cần liệt kê tất cả chuỗi nhãn.

### 9.2. Regularization

CRF thường dùng regularization để giảm overfitting:

$$
\ell_{reg}(\theta)=
\ell(\theta)-\frac{\lambda_2}{2}\|\theta\|_2^2.
$$

L2 phạt trọng số lớn và làm mô hình ổn định hơn. L1 có thể tạo nhiều trọng số bằng 0, hữu ích khi muốn chọn lọc đặc trưng thưa. Tham số regularization cần được chọn bằng validation hoặc cross-validation.

### 9.3. Tối ưu

Các phương pháp tối ưu thường dùng:

- L-BFGS cho bài toán tối ưu trơn với nhiều tham số.
- Stochastic Gradient Descent hoặc biến thể của nó cho dữ liệu lớn.
- Các optimizer khác tùy thư viện và cách triển khai.

Điều kiện dừng có thể dựa trên thay đổi objective, gradient, số vòng lặp hoặc hiệu năng validation. Không nên chỉ tăng số vòng lặp mà không kiểm tra overfitting và hội tụ.

## 10. CRF, HMM và MEMM khác nhau thế nào?

| Tiêu chí | HMM | MEMM | Linear-chain CRF |
| --- | --- | --- | --- |
| Loại mô hình | Sinh | Có điều kiện, chuẩn hóa cục bộ | Có điều kiện, chuẩn hóa toàn cục |
| Phân phối cơ bản | \(P(x,y)\) | \(P(y_t\mid y_{t-1},x)\) | \(P(y\mid x)\) |
| Quan sát | Dùng emission model \(P(x_t\mid y_t)\) | Có thể dùng đặc trưng đầu vào phong phú | Có thể dùng đặc trưng đầu vào phong phú |
| Liên hệ nhãn | Chuyển trạng thái | Chuyển nhãn theo từng bước | Điểm chuyển giữa các nhãn |
| Chuẩn hóa | Theo phân phối sinh | Riêng từng trạng thái trước | Trên toàn chuỗi nhãn |
| Điểm cần lưu ý | Giả định emission có điều kiện | Có thể gặp label bias | Tính partition function toàn chuỗi |

### 10.1. CRF so với HMM

HMM học cả cách trạng thái sinh ra quan sát. Điều này hữu ích khi muốn mô hình hóa dữ liệu sinh hoặc khi có giả định phát xạ hợp lý. Nhưng giả định độc lập có điều kiện của emission có thể hạn chế việc dùng nhiều đặc trưng chồng lấp.

CRF trực tiếp tối ưu phân phối nhãn khi đã biết đầu vào. Nó có thể dùng từ hiện tại, ngữ cảnh lân cận, hình dạng từ, từ điển và các tín hiệu đầu vào khác mà không cần mô hình hóa đầy đủ \(P(x)\).

### 10.2. CRF so với MEMM và label bias

MEMM chuẩn hóa xác suất chuyển nhãn riêng tại mỗi trạng thái trước. Sự chuẩn hóa cục bộ này có thể khiến trạng thái có ít lựa chọn đi ra được ưu tiên, dù bằng chứng ở những vị trí khác của chuỗi chưa được xem xét tương xứng. Hiện tượng này thường được gọi là **label bias**.

CRF chuẩn hóa điểm trên toàn bộ chuỗi nhãn. Vì các đường đi cạnh tranh được so sánh trong cùng partition function, linear-chain CRF tránh được dạng label bias kinh điển của mô hình chuẩn hóa cục bộ.

Điều đó không có nghĩa CRF luôn chính xác hơn mọi MEMM hoặc HMM. Chất lượng còn phụ thuộc dữ liệu, đặc trưng, nhãn, giả định và cách đánh giá.

## 11. Thực hành gán nhãn chuỗi bằng sklearn-crfsuite

Thư viện `sklearn-crfsuite` cung cấp giao diện gần với scikit-learn cho linear-chain CRF. Ví dụ sau giả định dữ liệu đã được gán nhãn và được chia thành các câu. Mỗi token có các trường `word`, `pos`, `tag`.

Cài thư viện:

```bash
pip install sklearn-crfsuite seqeval
```

### 11.1. Tạo đặc trưng cho mỗi token

```python
def word2features(sentence, i):
    token = sentence[i]
    word = token["word"]
    features = {
        "bias": 1.0,
        "word.lower": word.lower(),
        "word[-3:]": word[-3:],
        "word[-2:]": word[-2:],
        "word.isupper": word.isupper(),
        "word.istitle": word.istitle(),
        "word.isdigit": word.isdigit(),
        "pos": token.get("pos", "UNK"),
        "prefix1": word[:1].lower(),
    }

    if i > 0:
        prev = sentence[i - 1]
        features.update({
            "-1:word.lower": prev["word"].lower(),
            "-1:pos": prev.get("pos", "UNK"),
        })
    else:
        features["BOS"] = True

    if i < len(sentence) - 1:
        nxt = sentence[i + 1]
        features.update({
            "+1:word.lower": nxt["word"].lower(),
            "+1:pos": nxt.get("pos", "UNK"),
        })
    else:
        features["EOS"] = True

    return features


def sent2features(sentence):
    return [
        word2features(sentence, i)
        for i in range(len(sentence))
    ]


def sent2labels(sentence):
    return [token["tag"] for token in sentence]
```

Đặc trưng của token hiện tại và ngữ cảnh trước/sau được đưa vào CRF. Nhãn thật không được đưa vào dictionary đặc trưng; nếu vô tình dùng `tag` làm feature, mô hình sẽ bị rò rỉ đáp án.

### 11.2. Huấn luyện và dự đoán

```python
import sklearn_crfsuite
from seqeval.metrics import classification_report

# train_sentences và test_sentences là danh sách câu đã gán nhãn.
# Mỗi câu là danh sách dict có word, pos (tùy chọn), tag.
X_train = [sent2features(s) for s in train_sentences]
y_train = [sent2labels(s) for s in train_sentences]

X_test = [sent2features(s) for s in test_sentences]
y_test = [sent2labels(s) for s in test_sentences]

crf = sklearn_crfsuite.CRF(
    algorithm="lbfgs",
    c1=0.1,
    c2=0.1,
    max_iterations=100,
    all_possible_transitions=True,
)

crf.fit(X_train, y_train)
y_pred = crf.predict(X_test)

print(classification_report(y_test, y_pred))
```

`c1` điều khiển regularization L1; `c2` điều khiển regularization L2. `all_possible_transitions=True` cho phép mô hình học trọng số chuyển tiếp cho các cặp nhãn có thể, kể cả cặp không xuất hiện trong dữ liệu train. Nếu cần cấm chuyển tiếp BIO, cần áp dụng ràng buộc rõ ràng trong decoder hoặc thư viện hỗ trợ; không mặc định rằng tùy chọn này tự tạo mọi ràng buộc nghiệp vụ.

`classification_report` của seqeval đánh giá thực thể theo span và loại nhãn, phù hợp với NER hơn việc chỉ đếm token đúng.

### 11.3. Xem trọng số đã học

```python
for (label_from, label_to), weight in crf.transition_features_.items():
    if abs(weight) > 0.5:
        print("Transition:", label_from, "->", label_to, weight)

for (attribute, label), weight in crf.state_features_.items():
    if abs(weight) > 1.0:
        print("Feature:", attribute, "=>", label, weight)
```

Trọng số dương làm tăng điểm cho đặc trưng hoặc chuyển tiếp tương ứng; trọng số âm làm giảm điểm. Chúng không phải xác suất chuyển nhãn và không nên đọc trực tiếp như xác suất.

## 12. Đánh giá mô hình CRF

Gán nhãn chuỗi có thể được đánh giá ở nhiều mức.

### 12.1. Token-level metrics

- Accuracy: tỷ lệ token được gán đúng.
- Precision/Recall/F1 theo từng nhãn: giúp xem mô hình nhầm giữa các loại nhãn nào.
- Confusion matrix: thể hiện cặp nhãn bị nhầm lẫn.

Token accuracy có thể cao dù mô hình nhận dạng thực thể kém, đặc biệt khi nhãn O chiếm phần lớn dữ liệu.

### 12.2. Entity-level precision, recall và F1

Với NER, một thực thể thường chỉ được xem là đúng khi ranh giới span khớp hoàn toàn và loại thực thể khớp.

Ví dụ nhãn đúng B-PER, I-PER cho “Nguyễn An”, nhưng mô hình chỉ dự đoán B-PER cho “Nguyễn” thì entity span bị sai dù token đầu tiên đúng.

Vì vậy nên báo entity-level precision, recall và F1, đồng thời phân tích theo loại thực thể. Khi dùng BIO, cần thống nhất quy ước xử lý chuỗi sai định dạng trong thư viện đánh giá.

### 12.3. Chia tập và cross-validation

- Chia theo câu hoặc tài liệu, không chia token ngẫu nhiên giữa train và test.
- Nếu nhiều câu thuộc cùng một tài liệu, cân nhắc giữ cả tài liệu trong cùng một split.
- Nếu dữ liệu có thời gian, dùng split theo thời gian khi mục tiêu là dự đoán dữ liệu tương lai.
- Dùng validation để chọn đặc trưng và regularization; test chỉ đánh giá sau khi đã khóa cấu hình.

Nếu cùng một mẫu câu, tài liệu hoặc người dùng xuất hiện ở cả train và test, mô hình có thể học thuộc ngữ cảnh và cho điểm quá lạc quan.

### 12.4. Độ ổn định và hiệu năng

Ngoài F1, có thể theo dõi hiệu năng theo độ dài câu và loại thực thể, hiệu năng trên từ hiếm và tên mới, tỷ lệ chuỗi nhãn vi phạm ràng buộc, thời gian suy luận và độ ổn định qua các seed.

## 13. Giới hạn và lỗi thường gặp

### 13.1. Phụ thuộc chất lượng đặc trưng

CRF cổ điển thường cần thiết kế đặc trưng phù hợp. Nếu thiếu ngữ cảnh, từ điển hoặc đặc trưng hình thái, mô hình khó nhận ra tên mới hay biến thể chính tả.

### 13.2. Ràng buộc nhãn không tự xuất hiện

CRF học chuyển tiếp từ dữ liệu. Nếu cần bảo đảm chuỗi BIO hợp lệ, phải mã hóa ràng buộc hoặc dùng decoder có hỗ trợ. Dữ liệu train có chuỗi sai định dạng có thể khiến mô hình học các chuyển tiếp không mong muốn.

### 13.3. Leakage từ ngữ cảnh tương lai

Đặc trưng từ kế tiếp và từ phía sau hữu ích cho gán nhãn toàn câu/offline. Nhưng trong hệ thống cần quyết định trực tuyến tại thời điểm t, không thể dùng token chưa xuất hiện. Cần giới hạn cửa sổ đặc trưng hoặc thiết kế mô hình phù hợp với streaming.

### 13.4. Tokenization và căn chỉnh nhãn

Nếu bộ tách từ thay đổi, nhãn có thể lệch khỏi token. Với văn bản tiếng Việt, cần xác định rõ đơn vị là âm tiết, từ đã tách hay subword; khi dùng tokenizer khác, phải ánh xạ nhãn đúng về đơn vị đánh giá.

### 13.5. Nhãn mất cân bằng và dữ liệu ít

Một số loại thực thể hiếm khiến mô hình khó học đặc trưng đáng tin cậy. Cần xem support theo lớp, cân nhắc thu thập thêm dữ liệu, regularization, feature templates và đánh giá trên mẫu đại diện.

### 13.6. Chi phí theo số nhãn

Với T token và L nhãn, suy luận linear-chain CRF đầy đủ thường có độ phức tạp \(O(TL^2)\). Nếu số nhãn lớn hoặc chuỗi rất dài, chi phí có thể tăng. Ràng buộc chuyển tiếp thưa có thể giảm số cặp cần xét.

### 13.7. CRF không hiểu ngữ nghĩa như con người

Trọng số đặc trưng và tính nhất quán chuỗi giúp dự đoán nhãn, nhưng không đồng nghĩa mô hình hiểu ngữ nghĩa sâu. Từ đa nghĩa, thực thể mới, mỉa mai hoặc ngữ cảnh ngoài miền vẫn có thể gây lỗi.

## 14. Quy trình xây dựng CRF cho bài toán thực tế

1. **Xác định đơn vị chuỗi:** câu, đoạn văn, phiên thiết bị hay chuỗi sự kiện.
2. **Xác định bộ nhãn:** định nghĩa rõ từng nhãn và quy ước BIO/BIOES nếu dùng NER.
3. **Chuẩn hóa dữ liệu:** tokenization, căn chỉnh nhãn, xử lý câu rỗng và dữ liệu lỗi.
4. **Chia dữ liệu đúng cấp:** theo tài liệu, người dùng, thiết bị hoặc thời gian để tránh leakage.
5. **Thiết kế đặc trưng:** token hiện tại, ngữ cảnh, hình dạng từ, POS, tiền tố/hậu tố và từ điển.
6. **Huấn luyện CRF:** chọn regularization và optimizer bằng validation.
7. **Thiết lập ràng buộc:** bảo đảm chuỗi nhãn hợp lệ nếu nghiệp vụ yêu cầu.
8. **Giải mã:** dùng Viterbi hoặc decoder tương ứng.
9. **Đánh giá:** token metrics, entity span F1, lỗi theo lớp và độ dài chuỗi.
10. **Kiểm tra ngoài miền:** từ mới, tài liệu mới, nguồn dữ liệu và thời gian khác.
11. **Triển khai:** đồng nhất tokenization và feature extraction giữa train và inference; theo dõi drift và chất lượng nhãn.

### 14.1. Checklist trước khi kết luận

- Nhãn có được căn chỉnh chính xác với token?
- Đặc trưng có vô tình chứa nhãn thật hoặc thông tin test?
- Train/test có được chia theo đơn vị độc lập phù hợp?
- Đã so sánh với baseline gán nhãn độc lập hoặc HMM chưa?
- Entity-level F1 có được báo cùng token accuracy?
- Ràng buộc BIO có được kiểm tra?
- Đặc trưng tương lai có phù hợp với chế độ online/offline?
- Regularization đã được chọn trên validation?
- Có phân tích lỗi theo nhãn hiếm và từ chưa gặp?

## 15. Bài tập tự luyện

Các bài tập độc lập. Hãy tự giải trước khi xem phần tự đối chiếu.

**Bài 1 — Dạng bài toán.** Một câu có 8 token và 5 loại nhãn. Đầu ra của sequence labeling CRF có bao nhiêu vị trí nhãn? Mỗi vị trí có thể nhận bao nhiêu nhãn trước khi áp dụng ràng buộc?

**Bài 2 — Conditional vs generative.** CRF mô hình hóa phân phối nào? HMM mô hình hóa phân phối nào? Nêu một khác biệt trong cách sử dụng đặc trưng đầu vào.

**Bài 3 — Partition function.** Một CRF có bốn chuỗi nhãn với điểm lần lượt 1,9; 1,0; 0,6; 0,3. Viết công thức Z và tính xấp xỉ xác suất chuỗi đầu tiên.

**Bài 4 — Hàm đặc trưng.** Nêu hai đặc trưng phát xạ và hai đặc trưng chuyển tiếp phù hợp cho NER.

**Bài 5 — Viterbi.** Vì sao Viterbi không giống việc chọn nhãn có marginal cao nhất tại từng token?

**Bài 6 — BIO.** Trong BIO, vì sao START → I-PER và O → I-PER thường bị coi là chuyển không hợp lệ? Nêu hai chuyển tiếp hợp lệ.

**Bài 7 — Huấn luyện.** Conditional log-likelihood gồm điểm chuỗi đúng và hạng nào? Vì sao cần regularization?

**Bài 8 — Đánh giá.** Vì sao token accuracy có thể gây hiểu nhầm với NER? Metric nào phản ánh việc dự đoán đúng toàn bộ span?

**Bài 9 — Triển khai.** Một CRF dùng từ kế tiếp làm đặc trưng. Điều gì xảy ra nếu hệ thống cần gán nhãn ngay khi token hiện tại vừa đến? Đề xuất cách xử lý.

### Tự đối chiếu đáp án

1. Có 8 vị trí nhãn; trước khi áp dụng ràng buộc, mỗi vị trí có thể nhận một trong 5 nhãn.
2. CRF mô hình hóa \(P(y\mid x)\); HMM mô hình hóa \(P(x,y)\). CRF có thể dùng đặc trưng đầu vào chồng lấp và ngữ cảnh phong phú mà không cần mô hình hóa cách x được sinh ra.
3. \(Z=e^{1,9}+e^{1,0}+e^{0,6}+e^{0,3}\approx12,5762\). Xác suất chuỗi đầu tiên là \(e^{1,9}/Z\approx0,5317\).
4. Phát xạ: token viết hoa và nhãn B-PER; hậu tố “-tion” và nhãn NOUN. Chuyển tiếp: B-PER→I-PER; O→B-LOC.
5. Viterbi tối đa hóa điểm của toàn chuỗi, có xét các chuyển tiếp; argmax marginal tối ưu riêng từng vị trí và có thể ghép thành chuỗi không tối ưu toàn cục.
6. I-PER có nghĩa tiếp tục một thực thể người nên cần một phần bắt đầu phù hợp trước đó. Chuyển hợp lệ gồm B-PER→I-PER, I-PER→I-PER, O→B-PER hoặc START→O.
7. Log-likelihood gồm điểm chuỗi đúng trừ log partition function. Regularization hạn chế trọng số quá lớn, giảm overfitting và cải thiện tổng quát hóa.
8. Nhãn O có thể chiếm đa số nên mô hình đoán O nhiều vẫn có accuracy cao. Entity-level precision/recall/F1 yêu cầu span và loại thực thể khớp.
9. Từ kế tiếp chưa có sẵn tại thời điểm dự đoán, nên đặc trưng này gây phụ thuộc thông tin tương lai. Có thể bỏ đặc trưng tương lai, dùng cửa sổ chỉ nhìn quá khứ hoặc trì hoãn quyết định đến khi có đủ ngữ cảnh.

## Ghi nhớ

Linear-chain CRF mô hình hóa trực tiếp xác suất có điều kiện \(P(y\mid x)\) cho toàn bộ chuỗi nhãn. Mô hình cộng điểm từ đặc trưng đầu vào và đặc trưng chuyển tiếp, rồi dùng partition function để chuẩn hóa trên các chuỗi nhãn hợp lệ. Forward–Backward tính partition function và marginal; Viterbi tìm chuỗi nhãn có điểm toàn cục cao nhất; conditional log-likelihood cùng regularization được dùng để học trọng số. CRF có thể dùng đặc trưng phong phú và tránh label bias kinh điển của MEMM, nhưng vẫn phụ thuộc chất lượng dữ liệu, feature engineering, ràng buộc nhãn và cách chia tập. Với NER, hãy đánh giá entity-level F1, kiểm tra BIO và bảo đảm đặc trưng phù hợp với yêu cầu online hay offline.
