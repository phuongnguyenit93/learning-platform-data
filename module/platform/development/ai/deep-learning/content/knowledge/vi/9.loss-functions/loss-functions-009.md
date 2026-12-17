# So sánh ba cách huấn luyện mô hình xếp hạng (learning-to-rank) theo mục tiêu pointwise, pairwise và listwise

> **Chương:** Hàm mất mát  
> **Phạm vi:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron, học biểu diễn và so sánh phương pháp tối ưu thông qua thực nghiệm. Bài tập trung vào mô hình xếp hạng tài liệu/sản phẩm theo truy vấn, nhưng nguyên tắc cũng áp dụng cho xếp hạng hình ảnh, đoạn âm thanh, văn bản, đoạn chuỗi thời gian hoặc thực thể trên đồ thị.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Diễn giải bài toán learning-to-rank theo **truy vấn (query)**, tập ứng viên, mức độ liên quan và điểm xếp hạng.
2. Phân biệt rõ **đơn vị tạo loss** của pointwise, pairwise và listwise; viết được công thức và giải thích tín hiệu gradient.
3. Xây dựng các hàm mất mát pointwise MSE, pairwise logistic/RankNet và listwise ListNet bằng PyTorch.
4. Tính DCG/NDCG@K và giải thích vì sao **loss huấn luyện thấp không đồng nghĩa NDCG cao**.
5. So sánh công bằng ba phương pháp bằng cùng dữ liệu, mô hình chấm điểm, ngân sách huấn luyện, cách chia truy vấn và metric.
6. Nhận diện các rủi ro do mất cân bằng nhãn, thiếu nhãn, click bias, cặp trùng/tie, độ dài danh sách thay đổi và rò rỉ dữ liệu.

## 1. Bài toán xếp hạng là gì?

Trong tìm kiếm hoặc gợi ý, một truy vấn \(q\) có tập ứng viên:

\[
D_q=\{d_{q1},d_{q2},\ldots,d_{qn_q}\}.
\]

Mỗi ứng viên có đặc trưng \(x_{qi}\) (có thể bao gồm đặc trưng của truy vấn, tài liệu và sự tương tác giữa hai đối tượng) và nhãn mức độ liên quan \(r_{qi}\). Ví dụ, nhãn có thể là:

- \(0\): không liên quan.
- \(1\): có liên quan nhẹ.
- \(2\): liên quan đáng kể.
- \(3\): rất liên quan.

Một mạng chấm điểm \(s_\theta(q,d_{qi})\in\mathbb R\) tạo một **điểm thực** cho mỗi ứng viên. Hệ thống sắp xếp các ứng viên theo điểm giảm dần:

\[
\pi_\theta(q)=\operatorname{argsort}_{i}\bigl(-s_\theta(q,d_{qi})\bigr).
\]

Hệ thống cần đặt những kết quả hữu ích nhất ở phía trên. Điểm \(s_\theta\) không nhất thiết là xác suất; ý nghĩa của nó phụ thuộc cách huấn luyện.

Ví dụ ứng dụng trong học sâu:

| Bài toán | Truy vấn | Ứng viên | Nhãn liên quan |
|---|---|---|---|
| Tìm kiếm văn bản | Câu hỏi người dùng | Đoạn văn/tài liệu | Mức độ trả lời đúng ý định |
| Tìm kiếm ảnh | Mô tả hoặc ảnh tham chiếu | Ảnh trong kho | Mức độ phù hợp với yêu cầu |
| Tìm kiếm âm thanh | Đoạn âm thanh mẫu | Các bản ghi âm | Mức tương đồng có ích |
| Ưu tiên cảnh báo | Ngữ cảnh ca trực | Các cảnh báo theo thời gian | Mức độ khẩn cấp được chuyên gia xác nhận |
| Gợi ý liên kết đồ thị | Nút hoặc cặp nút truy vấn | Các cạnh/nút ứng viên | Giá trị/độ phù hợp của liên kết |

Trong các hệ thống tìm kiếm lớn, thường có hai giai đoạn: **retrieval** lấy một tập ứng viên ban đầu và **ranking/reranking** sắp xếp lại tập đó. Các loss trong bài chủ yếu được thảo luận ở giai đoạn chấm điểm hoặc reranking. Nếu một tài liệu không nằm trong tập ứng viên, reranker không thể đưa nó lên đầu; khi đánh giá toàn hệ thống cần đo cả khả năng thu hồi ở giai đoạn retrieval.

### 1.1. Thứ tự quan trọng hơn trị số tuyệt đối

Nếu hai ứng viên \(d_a,d_b\) có \(r_a>r_b\), một thứ tự mong muốn là:

\[
s_\theta(q,d_a)>s_\theta(q,d_b).
\]

Ví dụ, hai danh sách điểm \([0{,}9,0{,}7,0{,}1]\) và \([9,7,1]\) tạo **cùng thứ tự** dù trị số khác hẳn. Một loss pointwise dự đoán nhãn tuyệt đối có thể xem chúng là khác nhau lớn; loss dựa trên thứ tự có thể ít nhạy hơn.

**Phải phân biệt thứ tự trong cùng truy vấn với so sánh giữa truy vấn.** Một tài liệu đạt điểm 4 trong truy vấn A không nhất thiết phù hợp hơn tài liệu đạt điểm 3 trong truy vấn B; nhiều mô hình xếp hạng chỉ cần điểm so sánh được **trong cùng danh sách ứng viên**.

### 1.2. Không được chia ngẫu nhiên từng tài liệu nếu mục tiêu là truy vấn mới

Cùng một truy vấn có thể có nhiều ứng viên, chia sẻ ngữ cảnh và cách gán nhãn. Nếu ứng viên của một truy vấn xuất hiện ở cả train và test, mô hình có thể ghi nhớ tín hiệu riêng của truy vấn đó. Vì vậy, khi mục tiêu là khái quát sang **truy vấn mới**, cần chia dữ liệu theo `query_id`; với dữ liệu có thời gian hoặc người dùng, có thể phải chia thêm theo thời gian/nhóm thực thể.

Trước khi viết loss, cần biết **đơn vị độc lập được đánh giá là gì** và liệu mỗi truy vấn có đủ ứng viên có nhãn hay không.

## 2. Ba nhóm mục tiêu tối ưu

Sự khác biệt cốt lõi nằm ở câu hỏi mà loss đặt cho mô hình.

~~~mermaid
flowchart TD
    A["Một truy vấn q, nhiều ứng viên và nhãn"] --> B["Pointwise"]
    A --> C["Pairwise"]
    A --> D["Listwise"]
    B --> E["Mỗi tài liệu được chấm đúng nhãn/giá trị?"]
    C --> F["Ứng viên liên quan hơn có điểm cao hơn?"]
    D --> G["Phân phối hoặc thứ tự của cả danh sách có phù hợp?"]
    E --> H["Loss từng mẫu"]
    F --> I["Loss từng cặp trong cùng query"]
    G --> J["Loss trên một danh sách truy vấn"]
~~~

| Tiêu chí | Pointwise | Pairwise | Listwise |
|---|---|---|---|
| Đơn vị huấn luyện | Một ứng viên | Hai ứng viên thuộc cùng truy vấn | Cả nhóm ứng viên của một truy vấn |
| Tín hiệu giám sát | Nhãn/giá trị tuyệt đối của ứng viên | Quan hệ tốt hơn/kém hơn | Phân phối nhãn hoặc hoán vị/thứ hạng toàn danh sách |
| Ví dụ loss | MSE, BCE, cross-entropy | RankNet logistic, margin/hinge | ListNet, ListMLE, soft-NDCG surrogate |
| Mức độ phụ thuộc vào nhóm truy vấn | Có thể học từng hàng độc lập, nhưng vẫn phải đánh giá theo query | Bắt buộc tạo cặp trong cùng query | Bắt buộc giữ danh sách trong cùng query |
| Chi phí tính loss điển hình | \(O(n_q)\) | Có thể tới \(O(n_q^2)\) nếu xét mọi cặp | Tùy loss; ListNet top-one \(O(n_q)\), các phương pháp theo hoán vị/sắp xếp có chi phí khác |
| Khó khăn thường gặp | Dự báo nhãn tốt nhưng thứ tự top-K chưa tốt | Số cặp lớn, tie và phân phối cặp | Danh sách dài, nhãn thiếu, phụ thuộc thành phần candidate set |
| Metric đánh giá cần dùng | NDCG@K, MRR, MAP… theo tác vụ | NDCG@K, MRR, MAP… theo tác vụ | NDCG@K, MRR, MAP… theo tác vụ |

Bảng là bản đồ lựa chọn, không phải quy tắc rằng listwise chắc chắn tốt hơn pairwise hay pointwise. Phần lớn loss chỉ **gián tiếp tối ưu** metric xếp hạng rời rạc, và chất lượng phụ thuộc dữ liệu, kiến trúc, sampling cùng chiến lược tối ưu.

## 3. Pointwise: học điểm/nhãn cho từng ứng viên

### 3.1. Mục tiêu và công thức

Pointwise xem mỗi ứng viên là một ví dụ riêng. Nếu nhãn mức độ liên quan \(r_{qi}\in\{0,1,2,3\}\), một baseline đơn giản dùng MSE:

\[
\boxed{
L_{\text{point}}
=\frac{1}{\sum_q n_q}
\sum_q\sum_{i=1}^{n_q}
\bigl(s_\theta(q,d_{qi})-r_{qi}\bigr)^2
}
\]

MSE yêu cầu điểm dự đoán gần **giá trị nhãn**, không chỉ giữ thứ tự. Với nhãn nhị phân \(y_{qi}\in\{0,1\}\), có thể dùng **binary cross-entropy from logits**:

\[
L_{\mathrm{BCE}}(z,y)
=-y\log\sigma(z)-(1-y)\log(1-\sigma(z)).
\]

Nếu coi các mức liên quan là các lớp rời rạc, có thể dùng cross-entropy nhiều lớp, sau đó ánh xạ phân phối xác suất thành một điểm xếp hạng, chẳng hạn kỳ vọng nhãn. Tuy nhiên, cách này không trực tiếp mô hình hóa quan hệ thứ tự của nhãn trừ khi cách mã hóa/loss thể hiện rõ điều đó.

### 3.2. Gradient mang tín hiệu gì?

Với MSE của một ứng viên:

\[
\ell_i=(s_i-r_i)^2,\qquad
\frac{\partial\ell_i}{\partial s_i}=2(s_i-r_i).
\]

Nhãn \(r_i=3\), điểm \(s_i=1\) cho gradient \(-4\): hướng giảm loss sẽ kéo điểm lên. Nếu hai ứng viên cùng truy vấn có nhãn lần lượt 3 và 1, pointwise học cách đưa điểm của chúng về gần các giá trị này, nhưng **không có một hạng tử trực tiếp so sánh điểm hai tài liệu**.

Khi dùng MSE với nhãn thứ bậc, khoảng cách số học giữa các mức nhãn được xem có ý nghĩa. Giả định “lệch từ 3 sang 2 có giá như lệch từ 1 sang 0” có thể không phù hợp với nghiệp vụ; cần kiểm tra cách xây nhãn.

### 3.3. Ưu điểm, hạn chế và trường hợp phù hợp

Pointwise dễ cài đặt, tận dụng batching theo mẫu và thuận tiện khi mỗi tài liệu có nhãn độc lập đáng tin. Nó là **đường cơ sở** quan trọng: nếu một mạng nhỏ học điểm phù hợp đã cho NDCG tốt, chưa chắc cần hệ pairwise/listwise phức tạp.

Hạn chế đáng chú ý:

- Loss giảm khi trị số dự đoán tiến gần nhãn, ngay cả khi các thay đổi chưa cải thiện thứ tự ở top-K.
- MSE coi mọi sai lệch điểm theo một thang đo; nghiệp vụ có thể quan tâm nhiều hơn đến **hoán đổi vị trí đầu danh sách**.
- Sự chênh lệch số lượng tài liệu giữa truy vấn khiến truy vấn dài chiếm trọng số lớn nếu lấy trung bình trên tất cả ứng viên.
- Nhãn tuyệt đối có thể không đồng nhất giữa truy vấn hoặc người gán nhãn.

**Ví dụ:** điểm của một tài liệu từ 10 giảm xuống 4 trong khi nhãn đúng là 3; MSE cải thiện rất mạnh, nhưng thứ tự có thể hoàn toàn không thay đổi nếu các tài liệu khác vẫn thấp hơn. Vì vậy, MSE là tín hiệu tối ưu thuận tiện chứ không phải số đo chất lượng xếp hạng.

## 4. Pairwise: học quan hệ thứ tự giữa hai ứng viên

### 4.1. Tạo cặp có thứ tự ưu tiên

Với hai tài liệu \(i,j\) **trong cùng truy vấn**, nếu \(r_i>r_j\), ta muốn:

\[
s_i-s_j>0.
\]

Dùng hiệu điểm \(\Delta_{ij}=s_i-s_j\). Trong RankNet, có thể mô hình hóa xác suất \(i\) được ưu tiên trước \(j\) bằng:

\[
P(i\succ j)=\sigma(\Delta_{ij})
=\frac{1}{1+\exp(-\Delta_{ij})}.
\]

Khi biết \(i\) tốt hơn \(j\), loss pairwise logistic là:

\[
\boxed{
\ell_{ij}
=-\log\sigma(s_i-s_j)
=\log\bigl(1+\exp(-(s_i-s_j))\bigr)
=\operatorname{softplus}(-\Delta_{ij})
}
\]

Một hệ số nhiệt độ/độ dốc \(\gamma>0\) có thể đi cùng hiệu điểm; ví dụ \(\operatorname{softplus}(-\gamma\Delta_{ij})\). Chọn \(\gamma\) cần lưu ý ảnh hưởng đến độ lớn gradient và scale điểm.

Nếu \(\Delta_{ij}>0\) lớn, loss nhỏ vì mô hình xếp đúng cặp một cách tự tin. Nếu \(\Delta_{ij}<0\), cặp bị đảo thứ tự và loss lớn.

### 4.2. Tín hiệu gradient của RankNet

Với \(\ell_{ij}=\operatorname{softplus}(-(s_i-s_j))\):

\[
\frac{\partial \ell_{ij}}{\partial s_i}
=-\sigma(-(s_i-s_j)),\qquad
\frac{\partial \ell_{ij}}{\partial s_j}
=\sigma(-(s_i-s_j)).
\]

Gradient descent có xu hướng **tăng** điểm tài liệu tốt hơn \(i\) và **giảm** điểm tài liệu kém hơn \(j\). Khi cặp đang xếp sai mạnh, trị tuyệt đối các đạo hàm này tiến gần 1; khi cặp đã xếp đúng với khoảng cách lớn, gradient tiến gần 0.

Đặc trưng đáng chú ý: cộng cùng một hằng số vào tất cả điểm trong một truy vấn không đổi \(\Delta_{ij}\), nên cũng không đổi pairwise loss. Đây là tính chất phù hợp với việc chỉ cần sắp thứ tự.

### 4.3. Tính loss theo truy vấn

Gọi:

\[
P_q=\{(i,j)\mid r_{qi}>r_{qj}\}.
\]

Một mục tiêu phổ biến lấy trung bình theo truy vấn:

\[
L_{\text{pair}}
=\frac{1}{|\mathcal{Q}_{\text{eligible}}|}
\sum_{q\in\mathcal{Q}_{\text{eligible}}}
\frac{1}{|P_q|}
\sum_{(i,j)\in P_q}
\operatorname{softplus}(s_{qj}-s_{qi}).
\]

Trong đó \(\mathcal{Q}_{\text{eligible}}\) là các truy vấn có ít nhất một cặp nhãn khác nhau. Nếu một truy vấn toàn nhãn bằng nhau, **không có cặp thứ tự nghiêm ngặt** để huấn luyện; cần quy ước bỏ qua, không sinh loss NaN từ trung bình một danh sách rỗng.

Trên thực tế, một truy vấn có \(n_q\) tài liệu có tới \(n_q(n_q-1)/2\) cặp không lặp theo chiều, và ít hơn nếu bỏ cặp cùng nhãn. Với danh sách lớn, có thể cần chọn cặp theo sampling, hard-negative mining hoặc phân tầng theo mức nhãn. Các chiến lược lấy cặp này làm thay đổi **phân phối huấn luyện**, nên phải ghi lại.

### 4.4. Pairwise hinge như một lựa chọn khác

Với margin \(m>0\), có thể dùng:

\[
\ell_{ij}^{\text{hinge}}
=\max\bigl(0,m-(s_i-s_j)\bigr).
\]

Loss bằng 0 khi tài liệu tốt hơn đã dẫn trước ít nhất \(m\). Hinge và RankNet logistic không cho cùng gradient ở mọi điểm; việc chọn loss phụ thuộc mục tiêu, tính trơn mong muốn và dữ liệu.

### 4.5. Điểm mạnh và giới hạn

Pairwise tập trung trực tiếp vào **thứ tự tương đối** và ít phụ thuộc trị số tuyệt đối của nhãn. Tuy nhiên:

- Có thể có rất nhiều cặp từ một truy vấn, khiến truy vấn dài hoặc lớp có nhiều phần tử ảnh hưởng lớn nếu không chuẩn hóa.
- Các cặp cùng truy vấn có liên hệ thống kê, không phải ví dụ độc lập; cần chia train/validation/test theo truy vấn/nhóm phù hợp.
- Mọi cặp có thể bị tính ngang trọng số, trong khi việc đảo hai vị trí cuối ít quan trọng hơn đảo hai vị trí đầu.
- Lấy hard negatives chỉ từ mô hình hiện tại có thể tạo thiên lệch hoặc bỏ qua những loại sai khác; nên kết hợp cặp đại diện.
- Cặp bằng nhãn thường được **bỏ qua**, vì chúng không cung cấp thứ tự nghiêm ngặt. Không mặc định nhãn bằng nhau nghĩa là hai tài liệu giống hệt về mọi tiêu chí.

**Mở rộng:** LambdaRank/LambdaLoss sử dụng trọng số dựa trên tác động thay đổi thứ hạng (chẳng hạn \(|\Delta \mathrm{NDCG}|\)) để định hướng các cập nhật. Chúng gần với metric top-K hơn so với việc cân mọi cặp ngang nhau, nhưng công thức, cách xác định thứ hạng hiện tại và cơ chế gradient phải được nêu rõ. Không nên coi RankNet logistic thông thường là tối ưu trực tiếp NDCG.

## 5. Listwise: đưa cả danh sách vào hàm mất mát

Listwise xem **nhóm ứng viên của một truy vấn** là đơn vị tạo loss. Mục tiêu có thể mô hình hóa phân phối xác suất trên tài liệu, xác suất của một hoán vị hoặc một surrogate cho metric xếp hạng.

### 5.1. Ví dụ ListNet top-one với phân phối softmax

Một phiên bản đơn giản của ListNet xây phân phối mục tiêu từ các mức liên quan \(r_i\):

\[
q_i=\frac{\exp(r_i/\tau_y)}
{\sum_{j=1}^{n_q}\exp(r_j/\tau_y)},
\qquad \tau_y>0.
\]

Phân phối dự đoán từ điểm mô hình:

\[
p_i=\frac{\exp(s_i/\tau_s)}
{\sum_{j=1}^{n_q}\exp(s_j/\tau_s)},
\qquad \tau_s>0.
\]

Một listwise cross-entropy là:

\[
\boxed{
L_{\mathrm{ListNet}}(q)
=-\sum_{i=1}^{n_q} q_i\log p_i.
}
\]

Trong ví dụ mặc định \(\tau_y=\tau_s=1\), loss phụ thuộc **đồng thời tất cả điểm** trong danh sách vì mẫu số softmax chứa mọi ứng viên.

Tương tự pairwise, cộng cùng một hằng số vào tất cả \(s_i\) không thay đổi softmax. Nên tính bằng `log_softmax` để tránh overflow/underflow thay vì tự tính `exp → tổng → log`.

### 5.2. Gradient ListNet

Khi \(\tau_s=1\) và \(q_i\) được giữ cố định:

\[
\frac{\partial L_{\mathrm{ListNet}}}
{\partial s_i}=p_i-q_i.
\]

Đây là tín hiệu cân bằng trên **cả danh sách**. Nếu mô hình gán quá nhiều khối lượng xác suất cho ứng viên kém liên quan, gradient giảm điểm của ứng viên đó; đồng thời tăng điểm của những ứng viên đang nhận ít khối lượng hơn mục tiêu.

Với \(\tau_s\ne1\), đạo hàm theo \(s_i\) bằng \((p_i-q_i)/\tau_s\).

**Hạn chế quan trọng:** phân phối \(\operatorname{softmax}(r_i)\) là một cách biến đổi nhãn để huấn luyện, không phải phân phối xác suất “đúng” do thực tế cung cấp. Với nhãn \([3,1,0]\), nó vẫn gán khối lượng dương cho nhãn 0. Nhiệt độ \(\tau_y\) thay đổi độ tập trung của mục tiêu. Vì vậy, cần lựa chọn dựa trên validation và ý nghĩa nhãn.

Nếu mọi nhãn bằng nhau, phân phối mục tiêu là **đều**. Trong một số bài toán không có tín hiệu thứ tự, có thể bỏ qua truy vấn đó thay vì ép điểm bằng nhau. Nếu nhãn 0 biểu thị **chưa được đánh giá**, không được mặc định nó đồng nghĩa “không liên quan” rồi xây phân phối mục tiêu như dữ liệu đã biết.

### 5.3. ListMLE và các mục tiêu listwise khác

ListMLE dựa trên xác suất của một hoán vị được cho là đúng. Nếu \(\pi^\star\) là thứ tự mục tiêu, một dạng mô hình Plackett–Luce:

\[
P_\theta(\pi^\star)
=\prod_{k=1}^{n_q}
\frac{\exp(s_{\pi^\star_k})}
{\sum_{j=k}^{n_q}\exp(s_{\pi^\star_j})}.
\]

Loss tương ứng là âm log-likelihood:

\[
L_{\mathrm{ListMLE}}
=\sum_{k=1}^{n_q}
\left[
\log\sum_{j=k}^{n_q}\exp(s_{\pi^\star_j})
-s_{\pi^\star_k}
\right].
\]

Cần tính log-sum-exp ổn định cho các đoạn hậu tố. Trường hợp **nhiều tài liệu cùng nhãn** cần quy tắc xử lý tie: chọn ngẫu nhiên một hoán vị trong nhóm cùng nhãn, lấy kỳ vọng hoặc dùng biến thể hỗ trợ tie. Cố định một thứ tự tùy ý giữa các tài liệu cùng nhãn có thể đưa tín hiệu giả vào loss.

Các surrogate mềm của NDCG và phương pháp differentiable sorting cũng thuộc cách tiếp cận hướng danh sách, nhưng không nên đồng nhất chúng với ListNet hay ListMLE. Độ phức tạp, độ ổn định gradient và cách xử lý top-K có thể khác nhau đáng kể.

### 5.4. Điểm mạnh và giới hạn listwise

Listwise cho phép phối hợp điểm của cả danh sách và có thể gắn loss sát mục tiêu xếp hạng hơn khi chọn một surrogate phù hợp. Tuy nhiên:

- Một danh sách dài tạo chi phí bộ nhớ và tính toán; phải padding/masking hoặc lấy candidate subset có kiểm soát.
- Cùng một tài liệu có thể được chấm trong các tập ứng viên khác nhau; giá trị loss phụ thuộc thành phần danh sách.
- Danh sách thiếu nhãn hoặc chỉ có nhãn từ các kết quả đã được người dùng nhìn thấy dễ gây thiên lệch.
- ListNet top-one không trực tiếp tối ưu NDCG@K; một mạng có ListNet loss thấp hơn **không nhất thiết** có NDCG@K cao hơn.
- Khi mọi nhãn bằng nhau hoặc cả danh sách không có nhãn phù hợp, cần định nghĩa chính sách học và đánh giá trước khi huấn luyện.

## 6. Ví dụ tính tay trên cùng một truy vấn

Giả sử có một truy vấn với ba tài liệu:

| Tài liệu | Nhãn \(r_i\) | Điểm mô hình \(s_i\) |
|---|---:|---:|
| A | 3 | 0,4 |
| B | 1 | 0,2 |
| C | 0 | 1,2 |

Thứ tự mong muốn là **A → B → C**, còn mô hình xếp **C → A → B**. Dùng ví dụ này để thấy loss nhìn dữ liệu ở ba cấp độ khác nhau.

### 6.1. Pointwise MSE

\[
\begin{aligned}
L_{\text{point}}
&=\frac{(0{,}4-3)^2+(0{,}2-1)^2+(1{,}2-0)^2}{3}\\
&=\frac{6{,}76+0{,}64+1{,}44}{3}\\
&\approx\boxed{2{,}9467}.
\end{aligned}
\]

Loss phạt mọi sai lệch từ điểm so với nhãn tuyệt đối. Nếu cộng cùng một số vào toàn bộ điểm, loss pointwise nói chung sẽ đổi.

### 6.2. Pairwise RankNet

Có ba cặp ưu tiên: \(A\succ B\), \(A\succ C\), \(B\succ C\). Với loss \(\operatorname{softplus}(s_j-s_i)\):

\[
\begin{aligned}
\ell_{AB}&=\log(1+e^{-0{,}2})\approx0{,}5981,\\
\ell_{AC}&=\log(1+e^{0{,}8})\approx1{,}1711,\\
\ell_{BC}&=\log(1+e^{1{,}0})\approx1{,}3133.
\end{aligned}
\]

Trung bình:

\[
L_{\text{pair}}\approx\boxed{1{,}0275}.
\]

Cặp \(A\succ B\) đang đúng thứ tự nên loss nhỏ hơn; hai cặp với C đang đảo chiều nên đóng góp lớn hơn. Nếu cộng cùng một hằng số vào cả ba điểm, loss này không đổi.

### 6.3. ListNet top-one

Với nhiệt độ bằng 1:

\[
\begin{aligned}
\mathbf q
&=\operatorname{softmax}([3,1,0])
\approx[0{,}8438,\ 0{,}1142,\ 0{,}0420],\\
\mathbf p
&=\operatorname{softmax}([0{,}4,0{,}2,1{,}2])
\approx[0{,}2473,\ 0{,}2025,\ 0{,}5503].
\end{aligned}
\]

Mô hình đang dành khoảng 55% khối lượng cho C, trong khi phân phối mục tiêu đặt phần lớn khối lượng lên A. ListNet dùng:

\[
L_{\mathrm{ListNet}}=-\sum_iq_i\log p_i.
\]

Các trị số MSE, pairwise logistic và ListNet **không thể so trực tiếp về độ lớn** để quyết định phương pháp nào tốt hơn. Chúng dùng đơn vị, quy mô và ý nghĩa khác nhau. Chỉ nên so sánh metric xếp hạng chung trên dữ liệu độc lập cùng yêu cầu vận hành.

### 6.4. Thước đo NDCG@3 cho ví dụ

Định nghĩa gain \(G(r)=2^r-1\), discount \(D(k)=1/\log_2(k+1)\) cho vị trí \(k=1,2,\ldots\):

\[
\mathrm{DCG@K}
=\sum_{k=1}^{K}
\frac{2^{r_{\pi_k}}-1}{\log_2(k+1)}.
\]

\(\mathrm{IDCG@K}\) là DCG của danh sách được xếp tối ưu theo nhãn; chuẩn hóa:

\[
\boxed{
\mathrm{NDCG@K}
=\frac{\mathrm{DCG@K}}{\mathrm{IDCG@K}}
}
\]

khi \(\mathrm{IDCG@K}>0\). Với thứ tự mô hình **C → A → B**:

\[
\mathrm{DCG@3}
=0+\frac{7}{\log_2 3}+\frac1{\log_2 4}
\approx4{,}9165.
\]

Thứ tự lý tưởng **A → B → C**:

\[
\mathrm{IDCG@3}
=7+\frac{1}{\log_2 3}
\approx7{,}6309.
\]

Suy ra \(\mathrm{NDCG@3}\approx0{,}644\). Nếu sắp đúng hoàn toàn, NDCG@3 bằng 1.

**Trường hợp toàn nhãn 0:** IDCG bằng 0, nên cần quy ước trước khi báo cáo: bỏ qua truy vấn không có tài liệu liên quan, hoặc gán NDCG 0 (tùy giao thức benchmark). Không được âm thầm chia cho 0 hoặc trộn các quy ước giữa hai mô hình.

## 7. Chọn metric đánh giá đúng với sản phẩm

Ba loss trên thường chỉ là **surrogate** liên tục để tối ưu bằng gradient. Để quyết định mô hình nào phục vụ tốt người dùng, phải xác định metric gắn với hành vi thực tế.

| Metric | Khi nào hữu ích | Điều cần lưu ý |
|---|---|---|
| NDCG@K | Nhãn liên quan nhiều mức, thứ tự ở top-K quan trọng | Quy ước gain, cutoff K, truy vấn toàn 0 và tie phải cố định |
| MRR@K | Cần tìm **một** kết quả đúng càng sớm càng tốt | Thường dùng nhãn nhị phân hoặc ngưỡng “đúng” rõ ràng |
| MAP@K | Quan tâm nhiều kết quả liên quan và precision theo vị trí | Cần quy ước nhãn nhị phân và số kết quả liên quan |
| Precision@K/Recall@K | Các danh sách ngắn hoặc bài toán thu hồi kết quả | Phụ thuộc mức đầy đủ của nhãn và tổng số tài liệu liên quan |
| Tỷ lệ click/chuyển đổi | Đánh giá tác động trực tiếp của hệ thống sản xuất | Bị ảnh hưởng vị trí hiển thị, giao diện, thứ tự cũ và các biến ngoại sinh |

Nếu nhãn có ba mức 0,1,3 thì NDCG phù hợp hơn accuracy lớp đơn giản; nếu hệ thống chỉ cần **đáp án đúng đầu tiên**, MRR có thể thiết thực hơn. Nhưng bất cứ metric nào cũng cần nhãn đáng tin và giao thức đánh giá nhất quán.

### 7.1. Cutoff và tác động của thứ tự top-K

Trong ứng dụng hiển thị 5 kết quả đầu, đảo hai kết quả ở vị trí 1 và 2 thường gây tác động khác với đảo hai kết quả ở vị trí 100 và 101. Pairwise RankNet cơ bản xử lý các cặp tương tự nhau, còn NDCG@5 không quan tâm các cặp ngoài cutoff nếu chúng không ảnh hưởng top-5. Phương pháp gắn trọng số cặp theo \(|\Delta\mathrm{NDCG}|\) hoặc listwise surrogate phù hợp có thể gần với mục tiêu top-K hơn, nhưng cần kiểm chứng thực nghiệm.

### 7.2. So loss và metric cần đúng cách

- Dùng **metric giống nhau** trên cùng tập validation/test cho cả ba objective.
- So sánh trung bình trên truy vấn, không để truy vấn rất dài chi phối chỉ số không có chủ đích.
- Tách metric theo nhóm truy vấn ngắn/dài, truy vấn phổ biến/hiếm, nguồn dữ liệu và mức liên quan.
- Lưu thời gian huấn luyện, p95 suy luận, RAM/VRAM và số tham số khi chọn giải pháp triển khai.
- Nếu có nhiều candidate set, làm rõ metric đang đo **reranker trên ứng viên cố định** hay **toàn hệ thống retrieval + reranking**.

## 8. Thực hành PyTorch: so sánh ba loss trên cùng dữ liệu

Bài thực hành dùng **dữ liệu tổng hợp**, tránh kết luận về các framework hay hệ thống thực tế. Mỗi truy vấn có sáu ứng viên và bốn đặc trưng số; nhãn 0–3 được sinh từ một hàm phi tuyến cộng nhiễu nhỏ. Mục tiêu là học một hàm chấm điểm rồi xếp theo điểm giảm dần.

Chúng ta dùng **cùng một mạng MLP** cho cả ba phương án, chỉ đổi hàm mất mát. Dữ liệu được chia theo toàn bộ `query_id` để không có ứng viên của một truy vấn nằm ở hai split.

### 8.1. Tạo dữ liệu và chia theo truy vấn

~~~python
import copy

import torch
from torch import nn
from torch.nn import functional as F

generator = torch.Generator().manual_seed(2026)

def make_queries(n_queries=120, docs_per_query=6):
    queries = []
    levels = torch.tensor([-0.6, 0.2, 0.9])
    for _ in range(n_queries):
        features = torch.randn(
            docs_per_query, 4, generator=generator
        )
        noise = 0.10 * torch.randn(
            docs_per_query, generator=generator
        )
        latent = (
            1.2 * features[:, 0]
            + 0.8 * features[:, 1] * features[:, 2]
            - 0.6 * features[:, 3]
            + noise
        )
        # Nhãn 0, 1, 2, 3; không lấy trực tiếp nhãn làm input.
        grades = torch.bucketize(latent, levels).long()
        queries.append((features, grades))
    return queries

all_queries = make_queries()
query_ids = torch.randperm(
    len(all_queries), generator=generator
).tolist()

train_ids = query_ids[:80]
val_ids = query_ids[80:100]
test_ids = query_ids[100:120]

train_queries = [all_queries[i] for i in train_ids]
val_queries = [all_queries[i] for i in val_ids]
test_queries = [all_queries[i] for i in test_ids]

assert set(train_ids).isdisjoint(val_ids)
assert set(train_ids).isdisjoint(test_ids)
assert set(val_ids).isdisjoint(test_ids)
~~~

Trong tình huống thực tế, dữ liệu có thể có số ứng viên khác nhau; cần nhóm theo `query_id`, loại cặp thiếu nhãn theo chính sách và xử lý padding/mask. Chia truy vấn ngẫu nhiên chỉ phù hợp nếu các truy vấn độc lập cùng phân phối; truy vấn theo cùng người dùng, thời gian hoặc chiến dịch có thể cần chia theo nhóm hoặc thời điểm.

### 8.2. Cài đặt pointwise, pairwise và listwise

~~~python
def ranking_loss(scores, relevance, objective):
    """
    scores: shape (n_docs,), điểm thực từ mô hình.
    relevance: shape (n_docs,), nhãn nguyên 0..3.
    """
    grades = relevance.float()
    assert scores.ndim == 1
    assert scores.shape == grades.shape

    if objective == "pointwise":
        return F.mse_loss(scores, grades)

    if objective == "pairwise":
        # Lấy mỗi cặp đúng một lần: i tốt hơn j.
        better = grades[:, None] > grades[None, :]
        differences = scores[:, None] - scores[None, :]
        if not better.any().item():
            # Truy vấn không có cặp khác nhãn.
            return scores.sum() * 0.0
        return F.softplus(-differences[better]).mean()

    if objective == "listwise":
        if grades.max().item() == grades.min().item():
            # Trong ví dụ, không huấn luyện danh sách toàn tie.
            return scores.sum() * 0.0
        target_distribution = F.softmax(grades, dim=0)
        log_prediction = F.log_softmax(scores, dim=0)
        return -(target_distribution * log_prediction).sum()

    raise ValueError(f"Unknown objective: {objective}")
~~~

Ở nhánh pairwise, `better` là mask Boolean chỉ giữ \((i,j)\) có nhãn \(r_i>r_j\). Việc so sánh nhãn chỉ dùng để chọn cặp huấn luyện, không tạo gradient theo nhãn; gradient chạy qua `scores`.

Nhánh listwise là **ListNet top-one** với nhiệt độ bằng 1. Khi nhãn toàn bằng nhau, ví dụ bỏ qua truy vấn đó; đây là **quy ước huấn luyện minh họa**, không bắt buộc cho mọi listwise loss. Pointwise vẫn có thể học giá trị tuyệt đối trên truy vấn như vậy.

### 8.3. NDCG@3 trên từng truy vấn

~~~python
def ndcg_at_k(scores, relevance, k=3):
    grades = relevance.float()
    k = min(k, grades.numel())
    order = torch.argsort(scores, descending=True)[:k]
    ideal = torch.sort(grades, descending=True).values[:k]

    discount = torch.log2(
        torch.arange(2, k + 2, dtype=torch.float32)
    )
    dcg = ((torch.exp2(grades[order]) - 1) / discount).sum()
    idcg = ((torch.exp2(ideal) - 1) / discount).sum()

    if idcg.item() == 0:
        return None  # Bỏ qua query không có tài liệu liên quan.
    return (dcg / idcg).item()

@torch.no_grad()
def evaluate_ndcg(model, grouped_queries, k=3):
    model.eval()
    values = []
    for features, relevance in grouped_queries:
        scores = model(features).squeeze(-1)
        metric = ndcg_at_k(scores, relevance, k)
        if metric is not None:
            values.append(metric)
    if not values:
        raise ValueError("Không có query đủ nhãn để tính NDCG")
    return sum(values) / len(values)
~~~

Đối với dữ liệu có nhãn không đầy đủ, cách tính `IDCG` và việc xem ứng viên chưa được đánh giá như nhãn 0 cần theo **giao thức benchmark**. Mã minh họa giả định mỗi ứng viên có nhãn đầy đủ.

### 8.4. Dùng cùng mô hình, chọn checkpoint theo validation

~~~python
def create_model():
    return nn.Sequential(
        nn.Linear(4, 16),
        nn.ReLU(),
        nn.Linear(16, 1),
    )

def train_objective(objective, epochs=120):
    # Cùng seed khởi tạo và cùng kiến trúc ở ba thí nghiệm.
    torch.manual_seed(13)
    model = create_model()
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-2)

    best_val = -float("inf")
    best_state = copy.deepcopy(model.state_dict())

    for _ in range(epochs):
        model.train()
        optimizer.zero_grad(set_to_none=True)

        losses = []
        for features, relevance in train_queries:
            scores = model(features).squeeze(-1)
            losses.append(
                ranking_loss(scores, relevance, objective)
            )
        batch_loss = torch.stack(losses).mean()
        batch_loss.backward()
        optimizer.step()

        val_ndcg = evaluate_ndcg(model, val_queries, k=3)
        if val_ndcg > best_val:
            best_val = val_ndcg
            best_state = copy.deepcopy(model.state_dict())

    model.load_state_dict(best_state)
    return model, best_val

results = {}
for objective in ["pointwise", "pairwise", "listwise"]:
    model, val_ndcg = train_objective(objective)
    results[objective] = {
        "model": model,
        "validation_ndcg": val_ndcg,
    }
    print(objective, "validation NDCG@3:", round(val_ndcg, 4))

# Chọn phương pháp theo validation, không nhìn test.
selected = max(
    results, key=lambda name: results[name]["validation_ndcg"]
)
print("Selected by validation:", selected)

# Đánh giá cuối trên test độc lập đúng một lần cho mỗi ứng viên.
for objective, item in results.items():
    test_ndcg = evaluate_ndcg(item["model"], test_queries, k=3)
    print(objective, "test NDCG@3:", round(test_ndcg, 4))
~~~

**Đọc kết quả đúng cách:**

1. Mô hình chấm điểm, tập truy vấn, dữ liệu đầu vào và ngân sách epoch đều giống nhau. Sự khác biệt chính trong ví dụ là loss.
2. Chọn mô hình bằng NDCG@3 trên **validation**, sau đó mới báo cáo test. Không chạy nhiều vòng rồi chọn theo giá trị test tốt nhất.
3. Với mục tiêu pointwise MSE, thang score học được có thể khác pairwise/listwise; không so trực tiếp trị số loss hoặc điểm dự đoán giữa ba phương pháp.
4. 120 truy vấn tổng hợp là ví dụ nhỏ. Chênh lệch metric có thể do noise hoặc lựa chọn seed; không suy diễn phương pháp nào “luôn thắng” từ một lần chạy.
5. Nếu muốn so sánh nghiêm túc, thử cùng **ngân sách tuning** cho mỗi phương pháp (learning rate, trọng số, nhiệt độ nếu có), nhiều seed và khoảng tin cậy theo truy vấn; ghi tài nguyên huấn luyện và độ trễ suy luận.
6. Mã dùng vòng lặp từng truy vấn để dễ hiểu. Hệ thống lớn có thể dùng batch gồm nhiều danh sách có padding/mask hoặc các kernel vector hóa; phải bảo đảm không vô tình so cặp **khác truy vấn**.

### 8.5. Thử nghiệm ablation mở rộng

Sau khi chạy ba loss, có thể lặp lại một biến mỗi lần:

- **Danh sách dài/ngắn:** tăng `docs_per_query`; xem pairwise toàn cặp tăng thời gian thế nào và ListNet chịu ảnh hưởng của candidate set ra sao.
- **Mất cân bằng nhãn:** giảm tỷ lệ nhãn 3; kiểm tra NDCG@3 theo nhóm và độ ổn định khi một số truy vấn toàn 0.
- **Nhiệt độ ListNet:** dùng \(\tau_y\) khác nhau và lựa chọn dựa trên validation; tránh xem test trong quá trình chọn.
- **Trọng số cặp:** tăng trọng số cặp có khác biệt nhãn lớn hoặc ảnh hưởng cao đến top-K; cần ghi công thức và chính sách sampling.
- **Nhãn nhiễu:** cố ý đảo một tỷ lệ nhãn trên **train**; đánh giá ảnh hưởng đến từng objective trên test sạch.
- **Chi phí:** đo thời gian backward, VRAM/RAM, tốc độ hội tụ; không đánh đồng chất lượng với chi phí.

Nếu mở rộng sang mô hình hai encoder (dual encoder) cho văn bản/ảnh/âm thanh hoặc mô hình cross-encoder cho reranking, vẫn giữ **đơn vị truy vấn và nhãn** khi tính loss. Thay đổi kiến trúc đồng thời với loss khiến khó tách nguyên nhân cải thiện.

## 9. Những sai lầm thường gặp khi xây dựng loss xếp hạng

### 9.1. Ghép nhầm tài liệu từ hai truy vấn thành một cặp

Pairwise hợp lệ khi biết quan hệ ưu tiên của hai ứng viên **trong cùng ngữ cảnh truy vấn**. Nếu lấy ngẫu nhiên một tài liệu nhãn 3 của query A và tài liệu nhãn 1 của query B rồi tạo cặp, so sánh có thể vô nghĩa: nhãn được gán tương đối theo truy vấn.

**Khắc phục:** gom theo `query_id`, tạo cặp riêng trong từng nhóm; khi dùng minibatch, cần mask theo `query_id`.

### 9.2. Trộn nhãn “không liên quan” với “chưa được đánh giá”

Một tài liệu không được click không nhất thiết là tài liệu không liên quan; người dùng có thể chưa thấy nó. Nhãn 0 từ việc “không click” thường là phản hồi **ẩn** và mang thiên lệch vị trí/hiển thị. Nếu coi mọi tài liệu chưa được nhìn thấy là negative đáng tin, cả pointwise, pairwise và listwise đều có thể học sai.

**Khắc phục:** phân biệt `unjudged`, `exposed`, `clicked`, nhãn chuyên gia và các cơ chế thu thập khác. Khi dùng log click, xem xét click model, randomized exposure, inverse propensity weighting (IPS) dưới các giả định phù hợp và kiểm định variance của trọng số. Những kỹ thuật này không tự động loại bỏ mọi thiên lệch.

### 9.3. Để truy vấn dài chiếm toàn bộ gradient

Nếu pointwise lấy trung bình trên tất cả tài liệu, truy vấn dài có nhiều mẫu hơn; nếu pairwise lấy trung bình trên mọi cặp toàn dataset, truy vấn có nhiều cặp chiếm ảnh hưởng mạnh. Trong khi đó metric thường được tính **trung bình theo truy vấn**.

**Khắc phục:** làm rõ đơn vị tối ưu; có thể lấy loss trung bình **bên trong từng truy vấn**, sau đó trung bình theo truy vấn. Quy tắc này tạo cân bằng khác với trung bình toàn bộ tài liệu/cặp; phải báo cáo chính sách đã chọn.

### 9.4. Bỏ qua truy vấn chỉ có một mức nhãn mà không đếm

Pairwise không có cặp ưu tiên nếu mọi nhãn bằng nhau. ListNet top-one có mục tiêu đều khi mọi nhãn bằng nhau, nhưng nó không nói ứng viên nào cần lên trên. Trong thực hành nên thống kê tỷ lệ truy vấn toàn tie, toàn nhãn 0 và truy vấn không có nhãn hợp lệ.

**Khắc phục:** chọn chính sách có chủ đích: giữ pointwise tuyệt đối, bỏ qua các truy vấn không có tín hiệu thứ tự cho pairwise/listwise, hoặc dùng mục tiêu bổ sung phù hợp. Báo cáo số truy vấn đủ điều kiện và sự thay đổi phân phối.

### 9.5. Sai mask khi padding danh sách

Khi đưa nhiều query vào một tensor \((B,L)\), những vị trí padding không phải tài liệu thật. Nếu tính softmax trên padding, phân phối dự đoán có thể dành xác suất cho các phần tử ảo; pairwise có thể sinh cặp với chúng.

**Khắc phục:** truyền `valid_mask`, loại padding khỏi pairwise mask và dùng masked log-softmax đúng cách. Trường hợp **toàn bộ một hàng bị mask** cần xử lý riêng để tránh \(-\infty-(-\infty)\to\mathrm{NaN}\).

### 9.6. Loss đi xuống nhưng NDCG không lên

Điều này không nhất thiết là bug. MSE muốn điểm sát nhãn, RankNet muốn các cặp được phân tách, ListNet muốn phân phối gần mục tiêu; NDCG@K lại phụ thuộc **thứ tự rời rạc ở những vị trí cao**. Có thể cải thiện loss mà chưa vượt ranh giới hoán đổi thứ hạng.

**Khắc phục:** đo NDCG@K định kỳ trên validation, kiểm tra từng truy vấn và phát hiện các đảo thứ tự ở top-K. Không thay đổi định nghĩa metric để làm kết quả có vẻ tốt hơn.

### 9.7. Không kiểm soát candidate generation và thời điểm dự đoán

Nếu tập train chỉ gồm tài liệu đã được retrieval đưa lên đầu bởi hệ thống cũ, mô hình được huấn luyện trên một phân phối ứng viên có điều kiện. Ở triển khai, candidate generator thay đổi sẽ kéo theo distribution shift. Với sản phẩm hoặc tin tức, đặc trưng từ lượt click/đơn hàng **sau thời điểm truy vấn** là rò rỉ.

**Khắc phục:** ghi phiên bản candidate generator, snapshot chỉ số tìm kiếm, các trường được phép có tại thời điểm chấm điểm, thời điểm nhãn được thu thập và chính sách cập nhật dữ liệu.

## 10. Chọn phương pháp trong dự án thực tế

Không có phương pháp duy nhất tốt nhất. Một quy trình ra quyết định có thể bắt đầu từ đặc tính nhãn và mục tiêu đánh giá.

| Điều kiện | Hướng thử nghiệm hợp lý | Cần kiểm chứng |
|---|---|---|
| Có nhãn tuyệt đối đáng tin theo tài liệu | Pointwise làm baseline | NDCG/MRR có đủ tốt; thang nhãn có mang ý nghĩa khoảng cách? |
| Có nhiều cặp ưu tiên đáng tin, nhãn tuyệt đối không đồng nhất | Pairwise logistic/hinge | Chi phí lấy cặp, chất lượng top-K, xử lý tie |
| Có danh sách truy vấn được đánh giá tương đối đầy đủ | ListNet/ListMLE hoặc listwise surrogate | Candidate set, số tài liệu, nhãn thiếu, nhiệt độ/tie |
| Cần rất ưu tiên top-K và có metric rõ | Pairwise có trọng số theo thay đổi metric hoặc listwise surrogate thích hợp | Có thực sự cải thiện NDCG@K/MRR dưới ngân sách chung? |
| Chỉ có tương tác click thiên lệch vị trí | Cần điều chỉnh thiết kế dữ liệu và đánh giá trước khi chọn loss | Exposure, missing labels, propensity và rủi ro bias |

Một quy trình thí nghiệm có thể dùng là:

1. **Định nghĩa nhãn và metric:** mức relevance, mức độ đầy đủ của nhãn, cutoff K, quy ước NDCG cho truy vấn toàn 0.
2. **Chia tập đúng:** theo truy vấn; bổ sung nhóm người dùng, tài liệu, thực thể và mốc thời gian nếu cần.
3. **Khóa ứng viên và mô hình chấm điểm:** cố định candidate set hoặc ghi rõ thay đổi của retrieval; dùng cùng encoder/head nếu mục tiêu là so sánh loss.
4. **Huấn luyện ba phương pháp:** công bố sampling cặp, normalization, xử lý tie, nhiệt độ và siêu tham số.
5. **Tuning công bằng:** mỗi objective có ngân sách tìm kiếm siêu tham số tương đương trên validation; đánh giá nhiều seed.
6. **Đánh giá độc lập:** cùng metric và test, phân tích theo nhóm query; đo độ trễ, bộ nhớ và chi phí.
7. **Giám sát sau triển khai:** theo dõi thay đổi truy vấn, candidate generator, bias log và chất lượng nhãn/metric.

Lựa chọn cuối cùng thường là trade-off giữa chất lượng **trên metric đích**, dữ liệu nhãn sẵn có, khả năng tối ưu ổn định và chi phí. Một pointwise baseline đơn giản nhưng ổn định có thể phù hợp hơn một listwise surrogate phức tạp nếu cải thiện NDCG nhỏ, không chắc chắn hoặc không bù được chi phí vận hành.

## 11. Câu hỏi và bài tập tự kiểm tra

### Bài 1 — Phân biệt đơn vị huấn luyện

Một truy vấn có năm tài liệu, nhãn \([3,2,2,0,0]\). Hãy tính:

1. Số hạng MSE pointwise nếu giữ cả năm tài liệu.
2. Số cặp ưu tiên \(r_i>r_j\) nếu tạo đủ mọi cặp không lặp theo hướng “tốt hơn → kém hơn”.
3. Vì sao hai tài liệu cùng nhãn 2 không tạo cặp ưu tiên nghiêm ngặt?

### Bài 2 — Đạo hàm pairwise

Với một cặp \(r_i>r_j\), điểm \(s_i=0,s_j=2\) và loss \(\ell=\operatorname{softplus}(s_j-s_i)\):

1. Cặp này xếp đúng hay sai?
2. Viết dấu của \(\partial\ell/\partial s_i\) và \(\partial\ell/\partial s_j\).
3. Gradient descent sẽ đẩy điểm của mỗi ứng viên theo hướng nào?

### Bài 3 — Đổi điểm có ảnh hưởng thế nào?

Cho điểm của ba tài liệu \([1,0,-1]\), hãy cộng \(10\) vào cả ba điểm rồi giải thích tác động lên:

1. Thứ tự tài liệu.
2. Pairwise RankNet logistic.
3. ListNet với softmax trên điểm.
4. Pointwise MSE nếu giữ nguyên nhãn.

### Bài 4 — Truy vấn chỉ có nhãn 0

Một query có bốn ứng viên, cả bốn đều được chuyên gia chấm 0.

1. Pairwise có bao nhiêu cặp ưu tiên?
2. Mục tiêu ListNet top-one theo softmax nhãn là phân phối gì?
3. Với gain \(2^r-1\), IDCG@4 bằng bao nhiêu?
4. Cần công bố quy ước nào khi huấn luyện và khi tính NDCG@4?

### Bài 5 — Chọn objective từ bằng chứng

Có kết quả **giả định** từ một bộ kiểm thử chung:

| Loss | Validation NDCG@5 | Test NDCG@5 | Thời gian huấn luyện |
|---|---:|---:|---:|
| Pointwise | 0,771 | 0,766 | 20 phút |
| Pairwise | 0,790 | 0,781 | 45 phút |
| Listwise | 0,793 | 0,777 | 70 phút |

Mô hình nào nên được ưu tiên theo validation? Có được đổi quyết định sau khi nhìn test không? Những thông tin bổ sung nào cần để kết luận phương pháp tốt hơn một cách đáng tin?

### Đáp án đối chiếu

**Bài 1.** Pointwise có 5 hạng tử. Với nhóm nhãn 3: so với hai nhãn 2 và hai nhãn 0 tạo 4 cặp. Hai nhãn 2 mỗi tài liệu so với hai nhãn 0 tạo \(2\times2=4\) cặp. Tổng có **8 cặp ưu tiên**. Hai phần tử cùng nhãn 2 không có quan hệ \(>\), nên không đưa vào cặp nghiêm ngặt.

**Bài 2.** Cặp xếp **sai** vì \(s_i<s_j\). Đạo hàm \(\partial\ell/\partial s_i=-\sigma(s_j-s_i)<0\), còn \(\partial\ell/\partial s_j=\sigma(s_j-s_i)>0\). Khi trừ gradient, điểm \(i\) tăng và điểm \(j\) giảm.

**Bài 3.** Thứ tự không đổi; các hiệu \(s_i-s_j\) không đổi nên pairwise không đổi; softmax trên điểm bất biến khi cộng một hằng số nên ListNet không đổi. Pointwise MSE thường thay đổi mạnh vì điểm tuyệt đối lệch nhãn.

**Bài 4.** Có 0 cặp nghiêm ngặt. Softmax trên \([0,0,0,0]\) là \([1/4,1/4,1/4,1/4]\). IDCG@4 bằng 0, NDCG chưa xác định theo phép chia thông thường. Phải quy định xử lý truy vấn không có tín hiệu thứ tự ở huấn luyện và cách bỏ qua/gán 0 cho NDCG lúc đánh giá; dùng nhất quán giữa mô hình.

**Bài 5.** Nếu chọn theo validation NDCG@5, Listwise nhỉnh nhất (0,793). Không nên đổi quyết định chỉ vì đã xem test và muốn có trị số đẹp hơn; test dùng để đánh giá cuối, không làm công cụ tìm mô hình tiếp. Cần thêm số query, khoảng tin cậy hoặc kết quả nhiều seed, độ lệch theo nhóm query, ngân sách tuning, độ trễ suy luận, tính đầy đủ của nhãn và mức độ quan trọng của cải thiện nhỏ so với chi phí.

## 12. Checklist ghi nhớ

- [ ] Xác định rõ `query_id`, tập ứng viên, nhãn relevance và thời điểm tính đặc trưng.
- [ ] Hiểu pointwise học nhãn tuyệt đối, pairwise học quan hệ cặp, listwise học mục tiêu trên cả danh sách.
- [ ] Không tạo cặp giữa hai truy vấn khác nhau nếu nhãn không mang quan hệ so sánh chung.
- [ ] Không biến nhãn chưa đánh giá thành negative mặc định.
- [ ] Tính pairwise logistic bằng `softplus`, listwise bằng `log_softmax` để ổn định số học.
- [ ] Có chính sách cho tie, query toàn nhãn 0, độ dài danh sách và padding.
- [ ] Kiểm tra trọng số query: trung bình theo tài liệu, cặp hay truy vấn?
- [ ] Chọn metric đích như NDCG@K, MRR@K, MAP@K theo yêu cầu nghiệp vụ.
- [ ] Chia train/validation/test theo query và các nhóm/thời gian thích hợp; không tối ưu theo test.
- [ ] So sánh cùng mô hình, dữ liệu, ngân sách hợp lý và nhiều seed.
- [ ] Đo cả chất lượng, chi phí, độ trễ và sai số theo nhóm.
- [ ] Ghi phiên bản dữ liệu, nhãn, mô hình truy hồi ứng viên và thuật toán tạo cặp/danh sách.

## Kết luận

Learning-to-rank không chỉ là dự đoán một nhãn trên từng tài liệu; mục tiêu thực tế là **sắp xếp các ứng viên theo mức độ hữu ích trong ngữ cảnh của truy vấn**. Pointwise đơn giản và hiệu quả khi có nhãn tuyệt đối, pairwise trực tiếp học thứ tự giữa các cặp, còn listwise đưa cả danh sách vào objective để mô hình hóa lựa chọn tương đối trong một truy vấn.

Sự khác biệt giữa các loss là khác biệt về **tín hiệu huấn luyện**, không tự động quyết định phương pháp nào đạt NDCG@K tốt nhất. Khi thiết kế mô hình học sâu cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, cần kiểm tra nguồn nhãn, cách nhóm dữ liệu, metric top-K, chi phí tính toán và độ tin cậy của kết quả trên tập độc lập. Chỉ một thí nghiệm công bằng mới cho biết cách huấn luyện nào thực sự phù hợp với hệ thống đang xây dựng.
