# Ranking loss và tối ưu thứ tự trong truy hồi

> **Học phần:** **AI_DEEP_LEARNING** — chương **Hàm mất mát**. Học phần tập trung vào thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này giải thích cách sử dụng **ranking loss** để huấn luyện hệ truy hồi đưa tài liệu liên quan lên trước, cách lấy mẫu âm (negative sampling), cách đo thứ tự kết quả và cách kiểm chứng một cải thiện thực sự có giá trị.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **dự đoán điểm liên quan tuyệt đối** với **tối ưu thứ tự tương đối** giữa các ứng viên của cùng một truy vấn.
2. Viết và tính bằng tay các loss phổ biến: **pointwise BCE**, **pairwise hinge**, **pairwise logistic/BPR**, **listwise softmax cross-entropy** và dạng **InfoNCE** dùng trong dual encoder.
3. Phân biệt vai trò **positive, negative ngẫu nhiên, hard negative và false negative**; nhận biết rủi ro bias trong dữ liệu click và negative sampling.
4. Xác định tensor shape và triển khai một ví dụ **two-tower retriever** có truy vấn, danh sách ứng viên và nhãn thứ tự bằng PyTorch.
5. Tính và diễn giải **Recall@K, MRR, DCG/NDCG@K**; biết vì sao một loss nhỏ hơn không đảm bảo metric ranking tốt hơn.
6. Thiết kế thí nghiệm so sánh ranking loss công bằng trên cùng tập truy vấn, danh sách ứng viên, giao thức validation/test, độ trễ và ngân sách tìm kiếm.

## 2. Truy hồi là bài toán sắp thứ tự có điều kiện theo truy vấn

Một hệ truy hồi nhận truy vấn \(q\) và một tập tài liệu/đối tượng ứng viên \(\mathcal D_q=\{d_1,\ldots,d_m\}\). Mô hình tính **điểm liên quan**:

\[
s_\theta(q,d)\in\mathbb R.
\]

Sau đó, hệ thống sắp các ứng viên theo điểm giảm dần. Điều quan trọng thường là một tài liệu **đứng trước** tài liệu khác đối với cùng \(q\), chứ không phải điểm 0,8 có giống xác suất đã hiệu chuẩn hay không.

Ví dụ truy vấn “cách tính gradient của attention” có ba kết quả:

| Ứng viên | Mô tả | Mức liên quan thực tế | Điểm dự đoán |
| --- | --- | ---: | ---: |
| \(d_1\) | Công thức gradient qua attention | 3 (rất liên quan) | 0,6 |
| \(d_2\) | Hướng dẫn cài đặt optimizer | 0 (không liên quan) | 0,9 |
| \(d_3\) | Giải thích cơ chế attention | 2 (liên quan) | 0,5 |

Theo điểm hiện tại, hệ thống đưa \(d_2\) lên đầu dù nó không liên quan. Một ranking loss cần hướng tới các bất đẳng thức như:

\[
s_\theta(q,d_1)>s_\theta(q,d_2),
\qquad
s_\theta(q,d_3)>s_\theta(q,d_2).
\]

Không nhất thiết phải ép mọi truy vấn có cùng thang điểm tuyệt đối; thứ tự trong **từng truy vấn** mới là mục tiêu chính của nhiều ứng dụng truy hồi.

### 2.1. Truy hồi và xếp hạng lại

Trong hệ thống quy mô lớn, người ta thường tách hai giai đoạn:

~~~mermaid
flowchart LR
    Q["Truy vấn q"] --> R["Retriever: tìm ứng viên nhanh"]
    I["Kho dữ liệu / chỉ mục vector"] --> R
    R --> C["Top K ứng viên"]
    C --> X["Reranker: tính điểm chi tiết"]
    X --> S["Danh sách đã sắp xếp"]
    S --> M["Recall@K / MRR / NDCG@K"]
~~~

- **Retriever giai đoạn đầu** thường dùng BM25, embedding hai tháp (dual encoder) hoặc tìm kiếm gần đúng (ANN) để chọn một tập ứng viên nhỏ từ kho dữ liệu lớn. Nhiệm vụ trọng tâm là **không bỏ sót** tài liệu liên quan.
- **Reranker** có thể dùng cross encoder hoặc nhiều đặc trưng đắt hơn để sắp lại các ứng viên đã tìm được. Nhiệm vụ trọng tâm là đưa kết quả **phù hợp nhất lên vị trí đầu**.
- Reranker không thể khôi phục tài liệu liên quan đã bị retriever loại bỏ. Vì vậy cần đánh giá **chất lượng tập ứng viên** và **chất lượng thứ tự cuối** riêng biệt.

Một ranking loss có thể huấn luyện retriever, reranker hoặc cả hai. Tuy nhiên, chi phí tính điểm từng cặp truy vấn–tài liệu quyết định khả năng triển khai: cross encoder có thể mạnh về tương tác nhưng đắt nếu chấm hàng triệu tài liệu; dual encoder cho phép tiền tính embedding tài liệu và lập chỉ mục.

## 3. Chuẩn bị dữ liệu học thứ tự

### 3.1. Mức liên quan và đơn vị nhóm truy vấn

Một tập dữ liệu ranking thường chứa:

| Trường | Vai trò | Ví dụ |
| --- | --- | --- |
| Query ID | Xác định nhóm ứng viên cùng truy vấn | q17 |
| Document ID | Định danh ứng viên | d42 |
| Query/document features | Văn bản, embedding, ảnh, âm thanh hay đặc trưng khác | \(x_q,x_d\) |
| Relevance | Nhãn mức liên quan, thường 0/1 hoặc 0–3 | 3 |
| Context | Thời điểm, phiên truy cập, nguồn hoặc ngữ cảnh được phép sử dụng | ngày, ngôn ngữ |

Những phép so sánh **pairwise/listwise** phải thực hiện giữa ứng viên của **cùng truy vấn** (hoặc cùng ngữ cảnh lựa chọn, như user–session). Không có lý do chung để ép điểm liên quan của tài liệu cho truy vấn \(q_1\) lớn hơn điểm cho truy vấn \(q_2\) nếu nhãn chỉ nói về thứ tự trong từng nhóm.

### 3.2. Positive và negative

Với \(q\), **positive** là tài liệu được xác nhận có liên quan, ký hiệu \(d^+\); **negative** là ứng viên được cho là không liên quan hoặc kém liên quan hơn, ký hiệu \(d^-\).

| Kiểu negative | Cách tạo | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| Random negative | Lấy mẫu từ kho không gắn nhãn liên quan với \(q\) | Rẻ, đa dạng | Quá dễ; có thể vô tình chứa positive chưa gán nhãn |
| In-batch negative | Tài liệu positive của truy vấn khác đóng vai negative | Tận dụng phép nhân ma trận trên batch | Positive dùng chung, trùng nội dung và false negative |
| Hard negative | Ứng viên có điểm cao từ mô hình cũ/BM25 nhưng được xác nhận không liên quan | Rèn khả năng phân biệt gần ranh giới | Quá khó hoặc sai nhãn; lệch phân phối |
| Semi-hard negative | Negative thách thức nhưng chưa quá cực đoan | Cân bằng tín hiệu học và tính ổn định | Phụ thuộc mô hình và ngưỡng chọn |
| Cross-domain negative | Lấy từ miền khác hoặc nguồn khó | Kiểm tra đặc trưng phân biệt | Dễ học shortcut về nguồn dữ liệu |

**False negative** là tài liệu thật sự liên quan nhưng bị coi là negative. Ví dụ cùng một câu hỏi có nhiều tài liệu đúng; một tài liệu đúng được chọn làm positive cho truy vấn A nhưng bị coi là negative của A trong batch của truy vấn B. Việc tối ưu mô hình để **đẩy xa một tài liệu đúng** có thể làm chất lượng truy hồi giảm.

Cách giảm rủi ro: lọc trùng và gần trùng, kiểm tra tương đương ngữ nghĩa, cho phép **nhiều positive** trên một truy vấn, sử dụng nhãn đáng tin cậy, không đánh đồng “chưa được click” với “không liên quan”.

### 3.3. Click log và bias vị trí

Click có thể là tín hiệu tương tác hữu ích, nhưng **người dùng thường click những kết quả được hiển thị ở vị trí cao**. Một tài liệu không được click vì không được nhìn thấy không tương đương với tài liệu đã bị đánh giá là kém liên quan. Khi học từ click log cần xem xét:

- **Position/exposure bias:** xác suất được nhìn thấy phụ thuộc vị trí và giao diện.
- **Selection bias:** chỉ những tài liệu hệ thống cũ trả về mới có cơ hội được click.
- **Feedback loop:** mô hình mới học lại khuynh hướng xếp hạng của mô hình cũ.
- **Delayed/implicit feedback:** thời gian đọc, bỏ qua hoặc mua hàng không phải nhãn đúng tuyệt đối.

Có thể cần thí nghiệm ngẫu nhiên có kiểm soát, propensity weighting hoặc phương pháp học từ tương tác phù hợp. Không dùng inverse propensity weight nếu không có cách ước lượng xác suất hiển thị đáng tin cậy; trọng số quá lớn cũng có thể làm phương sai ước lượng tăng.

## 4. Pointwise ranking loss: học điểm từng cặp

Phương pháp pointwise xem mỗi cặp \((q,d)\) như một ví dụ có nhãn \(y\) độc lập về mặt loss. Với nhãn nhị phân \(y\in\{0,1\}\), đầu ra logit \(z=s_\theta(q,d)\) có thể tối ưu **binary cross-entropy**:

\[
\mathcal L_{\mathrm{BCE}}(z,y)
=-y\log\sigma(z)-(1-y)\log(1-\sigma(z)).
\]

Trong PyTorch, dùng **BCEWithLogitsLoss** trực tiếp với logits để ổn định số, không sigmoid trước loss. Nếu nhãn là điểm đánh giá liên quan bằng số thực, một số thiết lập dùng MSE hoặc các loss hồi quy; khi đó cần hiểu thang điểm và nhiễu gán nhãn.

**Điểm mạnh:** dễ triển khai, dùng được với nhãn cặp riêng lẻ; có thể phù hợp khi mục tiêu yêu cầu dự đoán xác suất liên quan được hiệu chuẩn.

**Hạn chế:** hai tài liệu của cùng một truy vấn không được so sánh trực tiếp trong công thức loss. Một mô hình có BCE thấp vẫn có thể sắp một số cặp quan trọng sai, nhất là khi negative áp đảo. Calibration và ranking là hai yêu cầu khác nhau; cần đo metric đúng mục tiêu.

Ví dụ:

~~~python
import torch
import torch.nn.functional as F

logits = torch.tensor([1.2, -0.3, 0.7])
labels = torch.tensor([1.0, 0.0, 1.0])

loss = F.binary_cross_entropy_with_logits(logits, labels)
assert loss.ndim == 0
~~~

Nếu nhãn relevance có nhiều mức, không được tùy tiện đưa 0,1,2,3 vào BCE như nhãn nhị phân. Cần quy định bài toán nhiều mức, chuyển đổi nhãn phù hợp hoặc dùng loss khác.

## 5. Pairwise ranking loss: học ưu tiên giữa hai tài liệu

Giả sử đối với cùng \(q\), \(d^+\) được ưu tiên hơn \(d^-\). Gọi:

\[
s^+=s_\theta(q,d^+),\quad
s^-=s_\theta(q,d^-),\quad
\Delta=s^+-s^-.
\]

Mục tiêu là \(\Delta>0\). Có thể lấy một hoặc nhiều negative cho mỗi positive; cách tạo cặp ảnh hưởng trực tiếp tới điều mô hình học.

### 5.1. Margin ranking / hinge loss

Với biên dương \(m>0\):

\[
\boxed{\mathcal L_{\mathrm{hinge}}
=\max(0,m-s^++s^-)
=\max(0,m-\Delta).}
\]

Loss bằng 0 khi \(s^+\ge s^-+m\). Nếu cặp đã đủ biên, nó không còn tạo gradient qua hinge cho đến khi điểm thay đổi. Chọn margin phải phù hợp với **thang score**; margin 1 trên cosine similarity có ý nghĩa khác margin 1 trên điểm dot product chưa chuẩn hóa.

**Ví dụ tính tay:** \(s^+=0{,}6\), \(s^-=0{,}9\), \(m=0{,}2\). Khi đó:

\[
\mathcal L_{\mathrm{hinge}}
=\max(0,0{,}2-0{,}6+0{,}9)=0{,}5.
\]

Nếu sau huấn luyện có \(s^+=1{,}1,\ s^-=0{,}7\), khoảng cách là 0,4 nên hinge loss bằng 0 với margin 0,2.

~~~python
import torch
import torch.nn.functional as F

positive = torch.tensor([0.6, 1.1])
negative = torch.tensor([0.9, 0.7])
margin = 0.2

hinge = F.relu(margin - positive + negative)
assert torch.allclose(hinge, torch.tensor([0.5, 0.0]))
~~~

PyTorch cũng có **MarginRankingLoss** với target \(+1\) để biểu thị “score đầu tiên lớn hơn score thứ hai”; cần kiểm tra thứ tự đối số và dấu target, tránh cập nhật mô hình theo chiều ngược.

### 5.2. Pairwise logistic: RankNet và BPR

Một cách mềm hơn là tối ưu xác suất cặp theo hàm sigmoid:

\[
P(d^+\succ d^-\mid q)=\sigma(s^+-s^-).
\]

Với nhãn “positive phải đứng trước negative”, loss logistic là:

\[
\boxed{\mathcal L_{\mathrm{pair-logistic}}
=-\log\sigma(\Delta)=\log(1+e^{-\Delta})
=\operatorname{softplus}(-\Delta).}
\]

Trong thiết lập ưu tiên ngầm (implicit feedback), dạng **Bayesian Personalized Ranking (BPR)** thường sử dụng cùng cấu trúc \(-\log\sigma(s^+-s^-)\) cho một bộ \((\text{user},i^+,i^-)\), có thể cộng regularization. RankNet dùng xác suất thứ tự theo cặp, thường tổng hợp trên nhiều cặp có nhãn; cùng hình thức loss không có nghĩa toàn bộ giả định dữ liệu và cách sampling của hai phương pháp là giống nhau.

Với ví dụ \(s^+=0{,}6\), \(s^-=0{,}9\), ta có \(\Delta=-0{,}3\):

\[
\mathcal L_{\mathrm{pair-logistic}}
=\operatorname{softplus}(0{,}3)\approx0{,}8544.
\]

Khác hinge, pairwise logistic vẫn có gradient với cặp đã đúng thứ tự, dù gradient nhỏ khi \(\Delta\) đủ lớn.

~~~python
import torch
import torch.nn.functional as F

pos = torch.tensor([0.6, 1.1], requires_grad=True)
neg = torch.tensor([0.9, 0.7], requires_grad=True)

pair_loss = F.softplus(neg - pos).mean()
pair_loss.backward()

assert pos.grad is not None and neg.grad is not None
assert bool((pos.grad < 0).all())  # Tăng score positive giúp giảm loss.
assert bool((neg.grad > 0).all())  # Giảm score negative giúp giảm loss.
~~~

### 5.3. Khi nào pairwise loss chưa đủ?

Một tập 100 tài liệu có \(100\cdot99/2\) cặp không thứ tự; thực tế thường phải **lấy mẫu cặp**. Nếu lấy nhiều cặp dễ, mô hình mất thời gian vào so sánh hiển nhiên. Nếu chỉ tập trung vào các cặp có điểm sát nhau, mô hình có thể nhạy với sai nhãn và false negative. Ngoài ra, pairwise loss thông thường **không biết vị trí**: đảo hạng 1 và 2 có thể quan trọng hơn đảo hạng 80 và 81 đối với người dùng, nhưng không nhất thiết nhận trọng số khác.

Các phương pháp theo tinh thần **LambdaRank/LambdaMART** gán trọng số cập nhật dựa trên thay đổi metric, chẳng hạn \(|\Delta\mathrm{NDCG}|\) do hoán đổi hai tài liệu. Đây là cách ưu tiên những cặp tác động mạnh đến thứ tự ở đầu danh sách; cần lưu ý chúng không đơn giản là “tối ưu trực tiếp hàm NDCG trơn”.

## 6. Listwise ranking loss: tối ưu cả danh sách ứng viên

Listwise loss tính đồng thời trên một nhóm tài liệu của cùng một truy vấn. Với \(m\) ứng viên và điểm \(s_1,\ldots,s_m\), phân phối dự đoán trên vị trí của **một tài liệu được chọn**:

\[
p_i=\frac{\exp(s_i/\tau)}{\sum_{j=1}^m\exp(s_j/\tau)},
\qquad \tau>0.
\]

Nếu **chỉ có một positive** tại vị trí \(i^+\), loss softmax cross-entropy là:

\[
\boxed{
\mathcal L_{\mathrm{listwise}}
=-\log \frac{\exp(s_{i^+}/\tau)}
{\sum_{j=1}^m \exp(s_j/\tau)}.
}
\]

Nó đẩy điểm positive lên tương đối với **toàn bộ candidate slate**. Đối với một positive và nhiều negative, đây cũng là hình thức loss contrastive tương tự **InfoNCE**. **Nhiệt độ** \(\tau\) điều chỉnh độ sắc của softmax; với điểm cosine trong \([-1,1]\), nhiệt độ nhỏ làm khác biệt score mạnh hơn nhưng có thể khiến gradient nhạy hơn.

~~~python
import torch
import torch.nn.functional as F

# Mỗi hàng là danh sách 4 ứng viên của một truy vấn.
scores = torch.tensor([
    [0.4, 0.9, 0.2, 0.1],
    [0.3, 0.2, 0.8, 0.4],
], requires_grad=True)
positive_index = torch.tensor([0, 2], dtype=torch.long)

temperature = 0.2
loss = F.cross_entropy(scores / temperature, positive_index)
loss.backward()

assert scores.grad.shape == scores.shape
~~~

**Quan trọng:** không truyền điểm đã qua softmax vào **F.cross_entropy**; hàm đã kết hợp log-softmax với negative log-likelihood.

### 6.1. Nhiều positive hoặc nhãn relevance phân bậc

Một softmax CE với **một index positive** ngầm coi các vị trí khác là lớp cạnh tranh. Nếu một truy vấn có **nhiều tài liệu đúng**, cách ấy có thể đẩy tài liệu đúng khác xuống.

Các hướng giải quyết:

- **Multiple-positive contrastive loss:** đưa toàn bộ positive vào tử số bằng **log-sum-exp**, hoặc áp dụng mục tiêu nhiều positive theo cách được định nghĩa rõ.
- **Soft-label listwise:** chuyển nhãn liên quan thành một phân phối mục tiêu \(t_i\) trên ứng viên và tối ưu \(-\sum_i t_i\log p_i\); cần định nghĩa phép biến đổi từ relevance \(r_i\) sang \(t_i\), ví dụ chuẩn hóa gain hoặc softmax trên gain với nhiệt độ riêng.
- **ListNet/ListMLE và biến thể:** tối ưu xác suất phân phối/top-one hoặc xác suất hoán vị theo định nghĩa của phương pháp; phải xem giả định về nhãn hòa (ties) và danh sách có nhiều positive.
- **Surrogate hướng tới NDCG:** dùng trọng số theo vị trí/gain hoặc phương pháp xấp xỉ thứ hạng; mục tiêu trơn không đồng nhất với NDCG rời rạc.

Ví dụ với các mức relevance 0, 1, 2, 3, không thể coi index của một tài liệu mức 3 là positive duy nhất rồi tự động xem các tài liệu mức 2 là negative tuyệt đối. Một lựa chọn loss phụ thuộc mục tiêu: **chỉ lấy đúng nhất**, **thu hồi mọi kết quả đúng**, hay **sắp thứ tự theo mức hữu ích phân bậc**.

### 6.2. In-batch negatives cho dual encoder

Giả sử có \(B\) cặp positive \((q_i,d_i^+)\) trong một batch, embedding truy vấn \(u_i\), tài liệu \(v_j\). Tạo ma trận similarity:

\[
S_{ij}=\frac{u_i^\top v_j}{\tau},
\qquad S\in\mathbb R^{B\times B}.
\]

Với giả định **\(d_i^+\) là positive của đúng \(q_i\)** và tất cả \(d_j^+,j\ne i\) không liên quan đến \(q_i\):

\[
\mathcal L=-\frac1B\sum_{i=1}^{B}
\log\frac{\exp(S_{ii})}{\sum_{j=1}^{B}\exp(S_{ij})}.
\]

~~~python
import torch
import torch.nn.functional as F

B, D = 4, 8
q_emb = F.normalize(torch.randn(B, D), dim=-1)
d_emb = F.normalize(torch.randn(B, D), dim=-1)

logits = (q_emb @ d_emb.T) / 0.1  # [B,B]
labels = torch.arange(B)         # Positive ở đường chéo.
loss = F.cross_entropy(logits, labels)
~~~

Ký hiệu đường chéo chỉ đúng khi **thứ tự q/d trùng cặp**. Nếu nhiều truy vấn cùng tài liệu đúng hoặc có tài liệu đúng chéo nhóm, cần **mask các positive bổ sung** hoặc dùng loss nhiều positive; không được áp dụng nhãn đường chéo một cách máy móc.

Một điểm khác: nếu dùng embedding cosine đã chuẩn hóa, thay đổi \(\tau\) ảnh hưởng mạnh gradient nhưng **không làm thay đổi thứ tự** của cùng một tập candidate tại lúc suy luận, vì phép chia score cho một nhiệt độ dương là phép biến đổi đơn điệu. Nhiệt độ vẫn có thể làm thay đổi mô hình đã học trong quá trình training.

## 7. Tối ưu thứ tự thực tế: negative sampling và hai tháp

### 7.1. Mô hình hai tháp (dual encoder)

Truy vấn và tài liệu được mã hóa riêng:

\[
u=f_\theta(q)\in\mathbb R^D,\qquad
v=g_\phi(d)\in\mathbb R^D,
\]

\[
s(q,d)=u^\top v
\quad\text{hoặc}\quad
s(q,d)=\frac{u^\top v}{\|u\|\|v\|}.
\]

Nhờ tính riêng từng embedding tài liệu, có thể lưu **vector \(v\)** trong chỉ mục tìm kiếm. Nếu dùng cosine, phải chuẩn hóa embedding nhất quán lúc tạo chỉ mục và lúc query. Nếu dùng dot product, độ lớn vector cũng ảnh hưởng điểm; không được tự thay dot bằng cosine rồi cho rằng mô hình và thứ tự không đổi.

| Thành phần | Dữ liệu minh họa | Shape |
| --- | --- | --- |
| Batch truy vấn | \(B\) truy vấn, mỗi truy vấn có vector đặc trưng \(F\) | \([B,F]\) |
| Candidate slate | \(C\) tài liệu cho từng truy vấn | \([B,C,F]\) |
| Query embedding | Chiều \(D\) | \([B,D]\) |
| Document embedding | Chiều \(D\) | \([B,C,D]\) |
| Ranking scores | Một score cho mỗi candidate | \([B,C]\) |
| Nhãn một positive | Index từ 0 đến \(C-1\) mỗi truy vấn | \([B]\) |

Phép nhân tương ứng trong PyTorch có thể viết bằng **einsum**: **"bd,bcd->bc"**. Điều này lấy tổng theo trục embedding \(d\), giữ riêng \(b\) và candidate \(c\).

### 7.2. Quy trình lấy mẫu âm qua các giai đoạn huấn luyện

Một lộ trình phổ biến (cần xác minh theo dữ liệu):

1. **Khởi đầu:** random negatives để mô hình học phân biệt các ứng viên dễ và ổn định ban đầu.
2. **Làm khó:** dùng BM25, retriever cũ hoặc chỉ mục vector để tìm hard negatives đã được kiểm tra không liên quan.
3. **Giảm false negatives:** lọc trùng, tài liệu đồng nghĩa, nhiều positive cùng truy vấn, cập nhật nhãn khi có bằng chứng mới.
4. **Trộn tỷ lệ:** duy trì cả negative dễ và khó để tránh chỉ học một phân phối ứng viên hẹp.
5. **Lặp đánh giá:** đo Recall@K trên candidate pool cố định và trên tập truy vấn độc lập, chú ý drift khi hệ thống truy hồi thay đổi.

Khi mining bằng chính mô hình đang huấn luyện, nên ghi rõ **phiên bản checkpoint**, tần suất refresh candidate index và giới hạn dữ liệu dùng để khai thác. Nếu hard negatives được chọn dựa trên nhãn test hoặc mô hình đã xem test, giao thức đánh giá bị ảnh hưởng.

### 7.3. Chọn giữa retriever và reranker

| Tiêu chí | Dual encoder | Cross encoder |
| --- | --- | --- |
| Cách mã hóa | Query/doc độc lập rồi tính similarity | Mô hình xử lý cặp query–doc chung |
| Tốc độ truy hồi kho lớn | Có thể dùng ANN/index tiền tính doc embedding | Thường không khả thi để chấm toàn bộ kho trực tiếp |
| Tương tác chi tiết giữa token của hai phía | Hạn chế trước bước similarity | Có thể học tương tác cặp phong phú |
| Loss thường dùng | Contrastive, InfoNCE, pairwise | BCE, pairwise/listwise trên slate nhỏ |
| Đầu ra | Điểm truy hồi nhanh cho nhiều docs | Điểm xếp hạng lại một số docs |
| Đánh giá quan trọng | Recall ở bước candidate generation và chi phí chỉ mục | NDCG/MRR ở đầu danh sách và độ trễ rerank |

Một cross encoder nhận tốt các ứng viên giai đoạn hai vẫn cần retriever tốt; đánh giá **end-to-end** phải bao gồm cả các kết quả bị bỏ sót ở giai đoạn một và chi phí của cả pipeline.

## 8. Đánh giá thứ tự: Recall@K, MRR và NDCG@K

Ranking loss là **mục tiêu huấn luyện**; Recall@K, MRR, NDCG@K là **thước đo hành vi sau sắp xếp**. Chúng không hoàn toàn tương đương, vì các metric phụ thuộc thứ hạng rời rạc, số tài liệu liên quan và vị trí xuất hiện.

### 8.1. Recall@K

Với truy vấn \(q\), tập tài liệu được đánh dấu liên quan \(R_q\) và danh sách \(TopK_q\):

\[
\mathrm{Recall@K}(q)
=\frac{|TopK_q\cap R_q|}{|R_q|}.
\]

Mẫu số là **tổng số tài liệu liên quan theo bộ nhãn/giao thức đánh giá**, không phải K và cũng không phải số tài liệu được trả về. Nếu một truy vấn có 4 tài liệu liên quan và top 3 chứa 2 tài liệu trong số đó, Recall@3 = \(2/4=0{,}5\).

**Lưu ý:** trong kho thật, nhãn thường không bao phủ mọi tài liệu. Recall được tính trên **tập nhãn đã biết** có thể không bằng recall thực tế trên toàn bộ kho. Nếu \(|R_q|=0\), metric không được xác định bằng công thức trên; cần quy ước bỏ query đó hoặc quy định giá trị riêng và công bố rõ.

Trong một bài toán **chỉ một positive mỗi truy vấn**, Recall@K là 1 nếu positive nằm trong top K và 0 nếu không. Trung bình theo truy vấn chính là tỷ lệ hit trong top K.

### 8.2. MRR: Mean Reciprocal Rank

Với \(\operatorname{rank}_q\) là vị trí (bắt đầu từ 1) của **tài liệu liên quan đầu tiên**:

\[
\mathrm{MRR}
=\frac1{|\mathcal Q|}\sum_{q\in\mathcal Q}
\frac{1}{\operatorname{rank}_q}.
\]

Nếu không có tài liệu liên quan nào được truy hồi trong danh sách được đánh giá, thường quy ước reciprocal rank bằng 0. Với hai truy vấn có kết quả liên quan đầu tiên ở vị trí 1 và 4, MRR = \((1+1/4)/2=0{,}625\).

MRR thưởng mạnh khi **kết quả đúng đầu tiên** xuất hiện sớm nhưng bỏ qua vị trí của các kết quả đúng tiếp theo. Vì vậy nó phù hợp khi người dùng chủ yếu cần **một câu trả lời đúng**, còn truy hồi nhiều nguồn liên quan có thể cần thêm Recall@K hoặc NDCG.

### 8.3. DCG và NDCG@K cho nhãn phân bậc

Với mức liên quan \(r_i\ge0\) tại vị trí \(i\) (vị trí bắt đầu từ 1), công thức thường dùng là:

\[
\mathrm{DCG@K}
=\sum_{i=1}^{K}\frac{2^{r_i}-1}{\log_2(i+1)}.
\]

\[
\boxed{\mathrm{NDCG@K}=
\frac{\mathrm{DCG@K}}{\mathrm{IDCG@K}}}
\]

Ở đây **IDCG@K** là DCG lớn nhất nếu các tài liệu được sắp theo relevance đúng từ cao xuống thấp. NDCG thường thuộc \([0,1]\) khi gain không âm và IDCG dương; nếu tất cả nhãn relevance bằng 0, cần công bố quy ước trả 0 hay bỏ truy vấn.

NDCG coi tài liệu rất liên quan ở vị trí cao có giá trị lớn hơn, và có thể phản ánh nhiều mức relevance thay vì chỉ có/không có.

### 8.4. Ví dụ tính thứ tự bằng tay

Có ba tài liệu đã gán mức relevance:

- \(d_1: r=3\) (rất liên quan).
- \(d_2: r=2\) (liên quan).
- \(d_3: r=0\) (không liên quan).

Thứ tự lý tưởng là \([d_1,d_2,d_3]\):

\[
\mathrm{IDCG@3}
=\frac{2^3-1}{\log_2(2)}
+\frac{2^2-1}{\log_2(3)}
=7+\frac3{\log_2(3)}
\approx8{,}8928.
\]

So sánh hai danh sách:

| Danh sách | Thứ tự | DCG@3 | NDCG@3 | Reciprocal rank đầu tiên (mức >0) |
| --- | --- | ---: | ---: | ---: |
| A | \(d_3,d_1,d_2\) | \(7/\log_2(3)+3/2\approx5{,}9165\) | **0,6653** | 1/2 |
| B | \(d_1,d_3,d_2\) | \(7+3/2=8{,}5000\) | **0,9558** | 1 |

Danh sách B đưa tài liệu mức 3 lên đầu nên cả NDCG và reciprocal rank đều tăng, dù **cùng 2 tài liệu liên quan** xuất hiện trong top 3. Do đó Recall@3 của cả hai bằng \(2/2=1\), không phát hiện sự cải thiện thứ tự giữa hai danh sách.

### 8.5. Cần cố định giao thức metric

Khi báo cáo, phải nêu:

- **K** bằng bao nhiêu (1, 5, 10, 100...), và metric được tính trên candidate pool hay toàn kho.
- Cách xác định relevance (nhị phân, mức 0–3, threshold mức >=1, incomplete judgments).
- Quy tắc với query không có positive, ties score, tài liệu trùng lặp và số kết quả ít hơn K.
- Kết quả được **lấy trung bình theo query**, hay tính theo nhóm/loại truy vấn.
- Nếu đánh giá hai tầng, báo riêng **Recall của retriever** và metric thứ tự sau rerank.

Tăng kích thước candidate pool có thể làm bài toán ranking khó hơn; một metric đo trên 5 negatives một truy vấn **không thể coi tương đương** metric đo trên hàng triệu tài liệu.

## 9. Ví dụ PyTorch tự chứa: học xếp hạng với một positive trong danh sách

Ví dụ sau dùng **dữ liệu tổng hợp** để luyện cách tổ chức tensor và huấn luyện loss theo danh sách. Có 6 chủ đề trừu tượng, mỗi truy vấn có một tài liệu cùng chủ đề (positive) và 4 tài liệu khác chủ đề (negative). Vị trí positive được tráo ngẫu nhiên để mô hình không thể thắng nhờ nhớ cột 0.

**Thiết lập minh họa:**

- Một truy vấn có 6 đặc trưng, một danh sách có \(C=5\) tài liệu, mỗi tài liệu cũng có 6 đặc trưng.
- Các chủ đề được mã hóa bằng vector đơn vị 6 chiều và cộng nhiễu Gaussian nhỏ. Đây không phải corpus văn bản thật và **không thể dùng để khẳng định chất lượng retrieval trong sản phẩm**.
- Train/validation/test được tạo độc lập bằng seed dữ liệu 101/202/303. Seed mô hình là 7; cùng bộ sinh dữ liệu được áp dụng cho mọi thí nghiệm.
- Mô hình two-tower học embedding 16 chiều, tính cosine similarity đã chuẩn hóa và tối ưu cross-entropy chọn index positive.
- Chọn epoch bằng **validation MRR**, sau đó đánh giá test **một lần** với trọng số tốt nhất.

~~~python
import copy

import torch
import torch.nn.functional as F
from torch import nn


DIM = 6
CANDIDATES = 5


def make_data(n: int, seed: int):
    generator = torch.Generator().manual_seed(seed)
    prototypes = torch.eye(DIM)

    # topic: [N]; q: [N, DIM]
    topic = torch.randint(0, DIM, (n,), generator=generator)
    queries = (
        prototypes[topic]
        + 0.30 * torch.randn(n, DIM, generator=generator)
    )

    # Một positive ở vị trí ban đầu 0, bốn negative khác chủ đề.
    other_topics = (
        topic[:, None] + torch.arange(1, CANDIDATES)[None, :]
    ) % DIM
    document_topics = torch.cat(
        [topic[:, None], other_topics], dim=1
    )

    documents = (
        prototypes[document_topics]
        + 0.30 * torch.randn(n, CANDIDATES, DIM, generator=generator)
    )

    # Đảo thứ tự ứng viên RIÊNG cho từng truy vấn.
    order = torch.rand(
        n, CANDIDATES, generator=generator
    ).argsort(dim=1)
    documents = documents.gather(
        1, order.unsqueeze(-1).expand(-1, -1, DIM)
    )
    labels = (order == 0).long().argmax(dim=1)

    assert queries.shape == (n, DIM)
    assert documents.shape == (n, CANDIDATES, DIM)
    assert labels.shape == (n,)
    return queries, documents, labels


class TwoTower(nn.Module):
    def __init__(self):
        super().__init__()
        self.query_tower = nn.Sequential(
            nn.Linear(DIM, 32),
            nn.ReLU(),
            nn.Linear(32, 16),
        )
        self.doc_tower = nn.Sequential(
            nn.Linear(DIM, 32),
            nn.ReLU(),
            nn.Linear(32, 16),
        )

    def forward(self, queries, documents):
        # F.normalize trên trục embedding cuối.
        q = F.normalize(self.query_tower(queries), dim=-1)  # [B,16]
        d = F.normalize(self.doc_tower(documents), dim=-1)  # [B,C,16]

        cosine = torch.einsum("bd,bcd->bc", q, d)  # [B,C]
        return cosine / 0.2  # Temperature cho softmax training.


@torch.no_grad()
def evaluate(model: nn.Module, samples):
    queries, documents, labels = samples
    model.eval()

    scores = model(queries, documents)
    ordered_indexes = scores.argsort(dim=1, descending=True)

    # Một positive mỗi query; vị trí xếp hạng bắt đầu từ 1.
    rank = (
        ordered_indexes.eq(labels[:, None]).long().argmax(dim=1) + 1
    )
    return {
        "MRR": (1.0 / rank.float()).mean().item(),
        "Recall@1": (rank <= 1).float().mean().item(),
        "Recall@3": (rank <= 3).float().mean().item(),
    }


torch.manual_seed(7)
train = make_data(600, seed=101)
validation = make_data(200, seed=202)
test = make_data(200, seed=303)

model = TwoTower()
optimizer = torch.optim.AdamW(model.parameters(), lr=0.01)
best_mrr = -1.0
best_epoch = 0
best_weights = None

for epoch in range(1, 61):
    model.train()
    queries, documents, labels = train

    scores = model(queries, documents)
    loss = F.cross_entropy(scores, labels)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()

    metrics = evaluate(model, validation)
    if metrics["MRR"] > best_mrr:
        best_mrr = metrics["MRR"]
        best_epoch = epoch
        best_weights = copy.deepcopy(model.state_dict())

assert best_weights is not None
model.load_state_dict(best_weights)

print("Best epoch:", best_epoch, "Val MRR:", round(best_mrr, 4))
print("Test:", evaluate(model, test))
~~~

**Giải thích mã:**

1. **make_data** tạo các split riêng và tráo vị trí positive. Nhãn luôn là **index positive sau khi tráo**; nếu quên cập nhật label, mô hình sẽ tối ưu sai thứ tự.
2. **query_tower/doc_tower** dùng hai bộ trọng số riêng. Tài liệu có thể được mã hóa và lưu trước trong một hệ thực tế; ví dụ chỉ có 5 ứng viên để minh họa loss.
3. Tích **einsum "bd,bcd->bc"** cho một score mỗi cặp truy vấn–candidate. Không cộng qua chiều batch.
4. **cross_entropy(scores, labels)** xem 5 candidate là 5 lựa chọn cạnh tranh **trong cùng truy vấn**. Loss tối ưu vị trí positive, khác BCE tính độc lập từng cặp.
5. **evaluate** quy đổi score thành thứ tự; với đúng một positive, reciprocal rank được tính bằng nghịch đảo thứ hạng của positive. **Recall@K** trở thành tỷ lệ positive trong top K.
6. **best_weights** được copy theo validation MRR. Nếu giữ trực tiếp tham chiếu đến state_dict mà không copy, các tensor có thể tiếp tục thay đổi theo huấn luyện.
7. **Test được đọc sau khi chốt checkpoint.** Kết quả phụ thuộc thực thi PyTorch và ngẫu nhiên; bài không công bố một số accuracy/MRR giả định như số đã đo.

Để trở thành benchmark đầy đủ, cần thêm số lần chạy độc lập, tập dữ liệu thực, metadata nguồn và split, logging, kiểm tra negative false, các baseline, độ bất định và đánh giá trên chỉ mục thực. Một lần đánh giá trên **5 ứng viên đã lấy mẫu** không cho biết Recall@100 khi tìm trong một triệu tài liệu.

### 9.1. Mở rộng code sang pairwise loss

Nếu mỗi truy vấn có một positive và \(C-1\) negative, từ **scores [B,C]** và **labels [B]** có thể tạo mọi hiệu score positive–negative:

~~~python
# scores và labels là đầu ra của model trên một batch.
pos_scores = scores.gather(1, labels[:, None])  # [B,1]

candidate_index = torch.arange(scores.size(1))[None, :]
negative_mask = candidate_index != labels[:, None]

# [B,C-1], loại đúng một positive ở mỗi hàng.
negative_scores = scores[negative_mask].reshape(
    scores.size(0), scores.size(1) - 1
)

pairwise_hinge = F.relu(
    0.2 - pos_scores + negative_scores
).mean()

pairwise_bpr = F.softplus(
    negative_scores - pos_scores
).mean()
~~~

Các tensor **scores** trong đoạn nối tiếp này được tính bởi forward của model nên còn gradient. Nếu định dùng **pairwise_hinge** hoặc **pairwise_bpr** cho training, phải thực hiện forward mới và backward từ loss đó (không backward nhiều lần qua cùng đồ thị đã được giải phóng khi không có lý do phù hợp). Margin 0,2 và temperature 0,2 ở đây chỉ là **tham số minh họa**, không phải lựa chọn tối ưu cho mọi mô hình.

Pairwise code giả định **một positive** trong mỗi hàng. Với nhiều positive, tạo cặp theo relevance sao cho \(r_i>r_j\), định nghĩa cách xử lý ties, đồng thời có thể cân nhắc trọng số khác nhau theo mức chênh liên quan hoặc tác động lên NDCG.

## 10. Thiết kế thí nghiệm so sánh ranking loss

### 10.1. Đối chứng công bằng

Để so sánh BCE pointwise, pairwise logistic và listwise CE, cần cố định hoặc công bố rõ:

| Biến cần kiểm soát | Lý do |
| --- | --- |
| Truy vấn, tài liệu và train/validation/test | Ngăn thay đổi độ khó do khác dữ liệu hoặc leakage |
| Bộ nhãn và quy tắc nhiều positive | Loss có thể học nhãn khác nhau nếu bộ ứng viên khác |
| Candidate pool và negative sampler | Sampling ảnh hưởng phân phối cặp và độ khó lớn |
| Kiến trúc, embedding dimension, khởi tạo | Phân biệt cải thiện từ loss với cải thiện từ capacity |
| Optimizer, LR, batch, số bước, precision | Điều kiện hội tụ/chi phí có thể khác |
| Ngân sách tuning và early stopping | Không ưu ái một phương pháp được thử nhiều cấu hình hơn |
| Metric và K | So đúng mục tiêu: Recall@K, MRR, NDCG@K |
| Chỉ mục/ANN, thiết bị, latency | Metríc từ tìm kiếm gần đúng có thể lệch với chấm điểm đầy đủ |

Với tập có nhiều truy vấn từ cùng user/phiên hoặc nhiều văn bản trùng nhau, cân nhắc **group split** hoặc thời gian phù hợp. Với bài toán truy hồi trên kho đang biến động, cần lưu snapshot corpus, tài liệu bị xóa/thêm và phiên bản index.

### 10.2. Bảng kết quả giả định để tập diễn giải

Các số sau **hoàn toàn giả định**, minh họa cho 5 seed trên cùng validation set, cùng candidate pool và cùng mô hình. Không phải output đã đo từ code mục 9:

| Loss | Recall@1 ↑ (%) | Recall@3 ↑ (%) | MRR ↑ | Thời gian train / epoch ↓ |
| --- | ---: | ---: | ---: | ---: |
| Pointwise BCE | 67,0 ± 1,5 | 92,0 ± 0,9 | 0,790 ± 0,008 | 14 s |
| Pairwise logistic | 72,5 ± 1,2 | 94,0 ± 0,8 | 0,825 ± 0,007 | 17 s |
| Listwise softmax CE | **75,5 ± 1,0** | **95,0 ± 0,7** | **0,842 ± 0,006** | 18 s |

Diễn giải đúng phạm vi:

- Listwise CE tăng **8,5 điểm phần trăm Recall@1** so với BCE (75,5 − 67,0), không phải 8,5% tương đối.
- MRR tăng từ 0,790 lên 0,842, chênh 0,052 **điểm MRR**, tức tăng khoảng 6,6% tương đối nếu cần nêu tỷ lệ.
- Thời gian tăng từ 14 lên 18 giây/epoch; cần xét ngân sách huấn luyện và latency retrieval thật.
- Mean ± SD qua 5 seed **không phải khoảng tin cậy 95%**. Không thể tuyên bố hiệu quả có ý nghĩa thống kê chỉ từ các số trung bình minh họa.
- Bảng được đo trên một candidate pool nhất định; chất lượng truy hồi toàn kho có thể khác do ANN, false negatives, bộ nhãn và distribution shift.

### 10.3. Tách chất lượng hai giai đoạn

Nếu mục tiêu là trả top 10 cuối cùng, có thể báo:

1. **Candidate Recall@100**: ở bước truy hồi nhanh, bao nhiêu positive thật có mặt trong 100 ứng viên?
2. **Rerank NDCG@10/MRR@10**: trong các ứng viên đó, bộ xếp hạng lại đưa những positive lên vị trí nào?
3. **End-to-end metrics và latency**: số điểm cuối cùng khi chạy toàn bộ hệ thống, kể cả thời gian mã hóa query, tìm ANN và rerank.

Nếu Recall@100 của retriever thấp, reranker rất mạnh cũng khó cứu kết quả. Nếu Recall@100 cao nhưng NDCG@10 thấp, cải thiện reranker có thể mang lại giá trị lớn hơn cải thiện candidate generation.

## 11. Các lỗi dễ gặp và cách phát hiện

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Loss giảm nhưng MRR/NDCG không tăng | Loss surrogate không khớp mục tiêu top K; candidate dễ | Đánh giá metric chính, thay sampler và phân tích các truy vấn lỗi |
| Mô hình luôn chọn cột 0 | Vị trí positive cố định trong dữ liệu huấn luyện | Tráo candidate cùng cập nhật label |
| Loss in-batch ép xa các tài liệu đúng | False negatives do cùng positive/near duplicates | Mask hoặc dùng loss nhiều positive |
| Pairwise tăng điểm âm | Nhầm dấu \(\Delta\), thứ tự đối số, nhãn của MarginRankingLoss | Kiểm tra một cặp s+ < s- bằng tay và gradient |
| CE nhận sai shape/dtype | Nhãn positive chưa là index int64, logits đã softmax hoặc trục sai | Kiểm tra logits [B,C], label [B], giá trị từ 0 đến C-1 |
| Model retriever tốt trong 5 negatives nhưng yếu ở kho lớn | Candidate pool nhỏ và quá dễ | Đo retrieval trên full corpus và hard negatives thực tế |
| NDCG sai | Nhầm log cơ số, vị trí bắt đầu từ 0, hoặc IDCG không đúng | Tính bằng tay một danh sách ngắn; công bố cách xử lý zero relevant |
| Chênh lệch metric không công bằng | Khác split, corpus snapshot, sampler, K hoặc cách pooling | Cố định protocol và lưu các phiên bản |
| Click được xem là nhãn không thiên lệch | Position/exposure bias, chưa biết tài liệu có được xem không | Dùng giao thức logging và phương pháp debias thích hợp |
| Khả năng truy hồi giảm sau cập nhật encoder | Chỉ mục chứa embedding tài liệu từ phiên bản mô hình cũ | Re-embed/reindex theo phiên bản document encoder mới, kiểm tra version |

## 12. Bài tập có lời giải tự đối chiếu

Bài tập dùng nhãn và dữ kiện được ghi trực tiếp dưới đây; không yêu cầu truy cập dữ liệu bên ngoài.

### Câu hỏi

1. Với một truy vấn có \(s^+=0{,}6,\ s^-=0{,}9\), tính **pairwise hinge** với margin \(m=0{,}2\) và **BPR/logistic**. Gradient nên làm điểm nào tăng, điểm nào giảm?
2. Có **3 query**, mỗi query có 1 positive. Positive lần lượt ở vị trí 1, 2 và 5. Tính **MRR** và **Recall@3** trung bình.
3. Một truy vấn có **4 tài liệu liên quan**, top 3 chứa 2 tài liệu liên quan. Recall@3 là bao nhiêu? Vì sao không thể thay mẫu số bằng 3?
4. Với relevance \(r=[0,3,2]\), tính DCG@3 và NDCG@3 theo công thức \(2^r-1\), rồi so với thứ tự \(r=[3,0,2]\).
5. Vì sao một batch truy vấn–tài liệu có **hai tài liệu positive đúng cho cùng truy vấn** không nên luôn dùng loss diagonal InfoNCE đơn positive?
6. Trong two-tower retrieval, có thể tiền tính embedding tài liệu vì sao? Khi nào một index cũ làm kết quả sai?
7. Một cross encoder reranker tăng NDCG@10 trên 100 ứng viên cố định, nhưng candidate Recall@100 chỉ 55%. Kết luận nào được hỗ trợ, và cải thiện nào cần cân nhắc?
8. Một nhóm chọn hard negatives bằng cách lấy các tài liệu đứng đầu theo mô hình và mặc định tất cả đều sai. Hệ thống có thể gặp lỗi gì? Nêu hai bước xác minh.
9. Mô hình pointwise có BCE validation thấp hơn mô hình listwise nhưng NDCG@10 thấp hơn. Có mâu thuẫn toán học không?
10. Hai hệ thống so sánh MRR@10, một hệ chấm 5 candidate/query và hệ khác tìm trên 1 triệu tài liệu. Các con số có trực tiếp so được không? Cần cố định điều gì?

### Tự đối chiếu

1. \(\mathcal L_{\mathrm{hinge}}=\max(0,0{,}2-0{,}6+0{,}9)=0{,}5\). BPR \(=\operatorname{softplus}(0{,}3)\approx0{,}8544\). Gradient descent làm **tăng \(s^+\)** và **giảm \(s^-\)**.
2. MRR \(=(1+1/2+1/5)/3=(1+0{,}5+0{,}2)/3\approx0{,}5667\). Recall@3 \(=(1+1+0)/3=2/3\approx0{,}6667\).
3. Recall@3 \(=2/4=0{,}5\). Mẫu số là tổng **tài liệu liên quan** theo bộ nhãn, không phải số slot K.
4. DCG@3 \(=7/\log_2(3)+3/2\approx5{,}9165\); IDCG \(=7+3/\log_2(3)\approx8{,}8928\); NDCG \(\approx0{,}6653\). Với [3,0,2], DCG = 8,5, NDCG \(\approx0{,}9558\), tốt hơn.
5. Các positive khác có thể bị xem là negatives và bị đẩy xa; cần **mask positives bổ sung** hoặc dùng mục tiêu hỗ trợ **nhiều positive**.
6. Vì document encoder tính \(v=g_\phi(d)\) độc lập với query; có thể lưu \(v\) trong ANN/index. Khi encoder tài liệu được cập nhật, index có thể chứa embedding cũ và không còn khớp query encoder mới, nên cần phiên bản hóa/reindex.
7. Reranker cải thiện thứ tự **trong candidate slate được cấp**, nhưng không khôi phục được positive bị thiếu. Nên kiểm tra tăng candidate Recall@100 và đo chất lượng end-to-end, đồng thời cân nhắc chi phí.
8. Tài liệu top đầu có thể **thật sự liên quan** dù chưa được đánh dấu; đó là false negatives. Cần kiểm tra nhãn bằng đánh giá có chất lượng, lọc trùng/gần trùng và/hoặc dùng nhiều positive.
9. Không. BCE tối ưu điểm/logit từng cặp, còn NDCG coi thứ tự và vị trí; hai mục tiêu không đồng nhất. So hai loss cần dùng đúng metric đích.
10. Không trực tiếp. Candidate pool, corpus snapshot, nhãn, phương thức thu hồi, K, tie policy và cách tính metric phải thống nhất; cần đánh giá trên cùng tập truy vấn và cùng corpus theo giao thức nhất quán.

## 13. Checklist khi thiết kế ranking loss

- [ ] Xác định **đơn vị nhóm truy vấn**, ứng viên, mức relevance và cách xử lý nhiều positive hoặc nhãn hòa.
- [ ] Chọn loss theo mục tiêu: điểm độc lập (pointwise), ưu tiên cặp (pairwise) hay cả danh sách (listwise).
- [ ] Kiểm tra dấu score, quy ước positive/negative, margin, temperature và shape của logits/label.
- [ ] Negative sampling phù hợp; giảm false negatives, kiểm soát độ khó và không dùng thông tin test để khai thác negative.
- [ ] Với in-batch contrastive, kiểm tra giả định đường chéo và các positive bổ sung trong batch.
- [ ] Cố định train/validation/test, candidate pool, corpus/index snapshot và các yếu tố về sampling khi làm ablation.
- [ ] Báo Recall@K, MRR hoặc NDCG@K theo đúng vai trò, xử lý query không có positive theo quy ước công bố.
- [ ] Đánh giá cả chất lượng candidate generation, chất lượng rerank và chất lượng end-to-end nếu có hai giai đoạn.
- [ ] Có nhiều seed, thống kê biến thiên, chi phí train/inference và kiểm tra nhóm query khó/hiếm.
- [ ] Kết luận không vượt quá tập truy vấn, corpus, nhãn và cấu hình thí nghiệm đã kiểm tra.

**Điểm cốt lõi:** ranking loss biến tín hiệu liên quan thành **áp lực học thứ tự**. Pointwise học điểm từng cặp, pairwise học ưu tiên giữa hai ứng viên, listwise học phân bố hoặc hoán vị trên danh sách. Không có loss luôn tốt nhất cho mọi hệ truy hồi: lựa chọn phải dựa trên nhãn và negative sampling, mức độ khớp với Recall/MRR/NDCG, kiến trúc retriever–reranker và bằng chứng thực nghiệm trên đúng điều kiện triển khai.
