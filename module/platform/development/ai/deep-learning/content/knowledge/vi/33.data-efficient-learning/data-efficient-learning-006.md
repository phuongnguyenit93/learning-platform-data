# Giới thiệu meta-learning và mục tiêu học cách thích nghi

## 1. Từ học một tác vụ đến học cách học

Trong học máy thông thường, mô hình được huấn luyện để giải quyết một tác vụ cụ thể: phân loại ảnh, nhận dạng tiếng nói, dự báo chuỗi thời gian hoặc phân loại văn bản. Khi gặp một tác vụ mới, ta thường cần thu thập nhiều dữ liệu và huấn luyện lại hoặc fine-tune mô hình.

Meta-learning (học siêu cấp, thường được diễn đạt là **learning to learn**) đặt ra một mục tiêu khác: mô hình học từ nhiều tác vụ để có thể **thích nghi nhanh với một tác vụ mới chỉ bằng một lượng dữ liệu nhỏ**. Thay vì chỉ ghi nhớ cách dự đoán trên các ví dụ huấn luyện, hệ thống học một chiến lược giúp việc học ở lần tiếp theo hiệu quả hơn.

Ví dụ, một robot được huấn luyện qua nhiều thao tác có thể học cách điều chỉnh chuyển động cho một vật thể mới sau vài lần thử. Một mô hình nhận dạng ảnh có thể học từ nhiều lớp khác nhau rồi phân loại một lớp mới bằng vài ảnh gán nhãn. Một mô hình dự báo có thể học quy luật thích nghi qua nhiều chuỗi của các thiết bị, rồi điều chỉnh nhanh khi nhận dữ liệu từ thiết bị mới.

Meta-learning đặc biệt hữu ích khi dữ liệu của từng tác vụ mới khan hiếm, nhưng ta có thể tiếp cận nhiều tác vụ liên quan trong giai đoạn chuẩn bị. Lợi ích chỉ xuất hiện nếu những tác vụ đã thấy cung cấp kinh nghiệm có thể chuyển sang các tác vụ tương lai.

Trong chương **Học ít dữ liệu** của module **AI_DEEP_LEARNING**, bài học này giới thiệu meta-learning và mục tiêu học cách thích nghi. Module hướng đến thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Meta-learning không chỉ hỏi mô hình dự đoán tốt trên dữ liệu đã thấy hay không. Nó hỏi mô hình có thể học một tác vụ mới nhanh và đáng tin cậy từ một lượng ví dụ nhỏ hay không.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích meta-learning và mục tiêu learning to learn.
- Mô tả task distribution, meta-training, meta-validation và meta-test.
- Phân biệt support set, query set, episode, N-way K-shot và task adaptation.
- Viết mục tiêu meta-learning dưới dạng kỳ vọng query loss sau thích nghi.
- Phân biệt meta-learning với multi-task learning, transfer learning và few-shot learning.
- Nhận diện optimization-based, metric-based và model-based meta-learning.
- Giải thích trực giác MAML, Reptile và Prototypical Networks.
- Thiết kế evaluation protocol tránh leakage giữa các task/classes/entities.
- Đánh giá tốc độ thích nghi, hiệu quả theo label budget và khả năng tổng quát hóa sang task mới.

## 2. Meta-learning là gì?

### 2.1. Học trên phân phối các tác vụ

Gọi \(\mathcal T\) là một tác vụ, gồm dữ liệu, không gian đầu vào, mục tiêu dự đoán và quy tắc đánh giá. Meta-learning giả định các tác vụ được lấy từ một phân phối:

\[
\mathcal T_i\sim p(\mathcal T).
\]

Trong meta-training, thuật toán quan sát nhiều tác vụ huấn luyện \(\mathcal T_1,\ldots,\mathcal T_M\). Mục tiêu là tìm một meta-parameter hoặc một learning procedure có thể thích nghi tốt trên một tác vụ mới được lấy từ cùng phân phối hoặc một phân phối đủ gần.

Khác biệt cốt lõi là đơn vị kinh nghiệm không chỉ là từng sample. **Task/episode** cũng là đơn vị lấy mẫu và đánh giá. Mô hình cần học cấu trúc chung giữa các task, chẳng hạn feature hữu ích, metric space, initialization hoặc cách ghi nhớ/cập nhật.

### 2.2. Meta-parameters và task-specific parameters

Một cách nhìn tổng quát:

\[
\phi=\operatorname{MetaLearn}
(\mathcal T_1,\ldots,\mathcal T_M),
\]

trong đó \(\phi\) là kiến thức được học ở cấp meta. Khi gặp task mới \(\mathcal T_{\mathrm{new}}\), dùng dữ liệu nhỏ \(S_{\mathrm{new}}\) để tạo tham số thích nghi:

\[
\theta_{\mathrm{new}}
=\operatorname{Adapt}(\phi,S_{\mathrm{new}}).
\]

Sau đó đánh giá \(\theta_{\mathrm{new}}\) trên dữ liệu chưa dùng trong quá trình thích nghi:

\[
Q_{\mathrm{new}}.
\]

Tùy phương pháp, \(\phi\) có thể là:

- Một initialization tốt để fine-tune nhanh.
- Một embedding function và metric để phân loại bằng prototypes.
- Một memory hoặc recurrent learner biết cập nhật theo chuỗi quan sát.
- Một optimizer hoặc update rule được học.
- Một tập representation, hypernetwork hoặc context encoder.

### 2.3. Mục tiêu thích nghi nhanh

Một mô hình tốt không chỉ có query performance cao sau khi được huấn luyện trên toàn bộ target data. Nó cần đạt hiệu quả tốt sau một ngân sách thích nghi nhỏ:

- Ít ví dụ có nhãn (few-shot).
- Ít bước gradient.
- Ít lần tương tác hoặc quan sát.
- Ít compute/latency.
- Ít dữ liệu hiệu chỉnh cho mỗi người dùng, thiết bị hoặc domain mới.

Do đó, cần đánh giá cả **chất lượng sau thích nghi** và **chi phí để thích nghi**.

## 3. Few-shot learning và episodic learning

### 3.1. N-way K-shot

Trong few-shot classification:

- \(N\)-way: số lớp xuất hiện trong một episode.
- \(K\)-shot: số ví dụ gán nhãn cho mỗi lớp trong support set.
- \(Q\)-query: số query examples cho mỗi lớp, dùng để tính loss/metric.

Ví dụ 5-way 1-shot có 5 lớp, mỗi lớp chỉ có một support example; query set có các ảnh khác của 5 lớp đó. Mô hình phải phân loại query dựa trên thông tin rất ít trong support set.

### 3.2. Support set và query set

Một episode thường được chia thành:

\[
\mathcal E=(S,Q),
\]

với:

- Support set \(S\): dữ liệu được phép dùng để thích nghi hoặc tạo class prototypes.
- Query set \(Q\): dữ liệu độc lập dùng để tính meta-objective và đo khả năng tổng quát hóa trong episode.

Với classification, support có labels; query labels chỉ được dùng để tính loss/metric trong huấn luyện meta hoặc đánh giá, không được đưa vào adaptation. Trong evaluation, query labels phải được giữ kín khỏi thuật toán thích nghi.

### 3.3. Vì sao phải tạo episode?

Nếu huấn luyện trên batches ngẫu nhiên rồi chỉ đánh giá bằng một tập test nhỏ, quá trình train có thể không phản ánh điều kiện few-shot lúc deployment. Episodic training mô phỏng cấu trúc task mới:

1. Lấy một nhóm lớp/task.
2. Chọn support examples.
3. Chọn query examples độc lập.
4. Thích nghi hoặc tính prototypes từ support.
5. Đo query loss.
6. Cập nhật meta-parameters để các episode sau thích nghi tốt hơn.

Train và test cần dùng các task/classes/entities phù hợp với mục tiêu generalization. Nếu deployment là nhận dạng lớp mới, meta-train và meta-test classes phải tách biệt.

### 3.4. Ví dụ episode

Giả sử có 20 lớp động vật trong meta-training. Mỗi episode lấy 5 lớp, 1 ảnh support cho mỗi lớp và 10 query images cho mỗi lớp. Mô hình học cách phân biệt 5 lớp bằng support nhỏ. Khi meta-test, dùng những lớp chưa xuất hiện ở meta-training.

Đây là một cách tạo episode; các con số 5-way 1-shot không phải cấu hình bắt buộc. Có thể thay N, K, số query và cách lấy task theo ứng dụng.

## 4. Mục tiêu toán học của meta-learning

### 4.1. Task loss và adaptation operator

Với task \(\mathcal T_i\), support set \(S_i\), query set \(Q_i\), meta-parameter \(\phi\), định nghĩa adaptation operator:

\[
\theta_i' = A_\phi(S_i).
\]

Meta-objective tổng quát:

\[
\boxed{
\min_\phi
\mathbb E_{\mathcal T_i\sim p(\mathcal T)}
\left[
\mathcal L_{Q_i}(\theta_i')
\right]
\quad\text{với}\quad
\theta_i'=A_\phi(S_i).
}
\]

Điểm quan trọng: query loss được tính **sau khi** mô hình đã thích nghi trên support. Meta-learner được tối ưu để quá trình adaptation tạo ra tham số hoặc biểu diễn hoạt động tốt trên dữ liệu query chưa thấy.

### 4.2. Meta-training loop

Một vòng huấn luyện tổng quát:

1. Lấy một batch gồm nhiều tasks/episodes từ \(p(\mathcal T)\).
2. Với mỗi task, tách support và query.
3. Áp dụng adaptation operator trên support.
4. Tính query loss sau adaptation.
5. Tổng hợp query losses của các tasks.
6. Cập nhật meta-parameters.

Viết gọn:

\[
\phi\leftarrow
\phi-\beta\nabla_\phi
\sum_i\mathcal L_{Q_i}(A_\phi(S_i)).
\]

Đây là biểu thức khái quát. Với MAML, gradient có thể đi qua các bước inner optimization; với ProtoNet, gradient đi qua embedding/prototype distance; với model-based methods, gradient đi qua learner hoặc memory mechanism.

### 4.3. Inner loop và outer loop

Các phương pháp optimization-based thường có hai vòng:

- **Inner loop:** thích nghi tham số cho từng task bằng support data.
- **Outer loop:** cập nhật meta-parameters dựa trên query performance sau thích nghi.

Inner learning rate \(\alpha\) và outer learning rate \(\beta\) có vai trò khác nhau. Inner loop mô phỏng cách mô hình học task mới; outer loop cải thiện khả năng khởi tạo/thích nghi qua nhiều task.

### 4.4. Meta-training, meta-validation và meta-test

| Split | Vai trò | Dùng để cập nhật gì? |
| --- | --- | --- |
| Meta-train tasks | Học meta-parameters | Có |
| Meta-validation tasks | Chọn hyperparameters/checkpoint | Không cập nhật gradient meta |
| Meta-test tasks | Đánh giá cuối cùng trên task mới | Không dùng để tune |

Split cần theo đúng đơn vị generalization. Ví dụ, nếu muốn thích nghi với người dùng mới, tách theo user; nếu muốn thích nghi với thiết bị mới, tách theo device; nếu muốn phân loại class mới, tách class.

## 5. Meta-learning khác gì các khái niệm liên quan?

### 5.1. Few-shot learning

Few-shot learning mô tả điều kiện học với rất ít ví dụ có nhãn. Meta-learning là một họ phương pháp có thể được dùng để giải quyết few-shot learning. Một few-shot model không nhất thiết được meta-trained; nó có thể dùng pretrained encoder và một classifier đơn giản.

### 5.2. Transfer learning

Transfer learning chuyển kiến thức từ source task/domain sang target task/domain, thường bằng cách dùng pretrained weights rồi freeze hoặc fine-tune. Meta-learning thường học qua nhiều source tasks để chuẩn bị cho adaptation trên một phân phối task.

Meta-learning có thể xem là một dạng transfer có mục tiêu rõ về tốc độ/hiệu quả adaptation, nhưng không phải mọi transfer learning đều là meta-learning.

### 5.3. Multi-task learning

Multi-task learning tối ưu đồng thời nhiều tasks, thường để tăng hiệu quả trên chính các tasks đó bằng shared representation hoặc shared parameters. Meta-learning dùng nhiều tasks như kinh nghiệm để học cách thích nghi trên task mới.

| Khía cạnh | Multi-task learning | Meta-learning |
| --- | --- | --- |
| Mục tiêu chính | Tối ưu nhiều task huấn luyện | Thích nghi nhanh với task mới |
| Đơn vị huấn luyện | Samples/batches từ nhiều tasks | Episodes/tasks có support-query |
| Đánh giá | Các tasks đã biết hoặc cùng phân phối | Task mới, theo adaptation budget |
| Kiến thức chia sẻ | Shared parameters/representations | Initialization, metric, learner hoặc update rule |

Một hệ thống có thể kết hợp cả hai: meta-learn initialization qua nhiều task và dùng multi-task batches trong inner/outer training.

### 5.4. Online learning và continual learning

Online learning cập nhật khi dữ liệu đến tuần tự. Continual learning chú trọng học task mới mà hạn chế quên task cũ. Meta-learning có thể hỗ trợ hai hướng này bằng cách học update rules hoặc initialization tốt, nhưng mục tiêu và protocol đánh giá khác nhau.

## 6. Ba họ phương pháp meta-learning

### 6.1. Optimization-based meta-learning

Học một initialization hoặc update strategy để vài bước tối ưu trên support set đưa mô hình đến nghiệm tốt cho task mới.

Ví dụ:

- MAML (Model-Agnostic Meta-Learning).
- First-Order MAML (FOMAML).
- Reptile.
- Meta-SGD, học cả learning rates/update directions.

Ưu điểm là có thể áp dụng với nhiều model/loss differentiable. Hạn chế là inner-loop computation và gradient qua adaptation có thể tốn bộ nhớ, thời gian.

### 6.2. Metric-based meta-learning

Học embedding space sao cho các ví dụ cùng lớp/task gần nhau và khác lớp xa nhau. Khi gặp task mới, dùng support set để tạo prototypes hoặc so khoảng cách, không nhất thiết cập nhật toàn bộ encoder.

Ví dụ:

- Siamese Networks.
- Matching Networks.
- Prototypical Networks.
- Relation Networks.

Ưu điểm là adaptation đơn giản và inference nhanh; hạn chế là phụ thuộc chất lượng metric/embedding và cách biểu diễn class.

### 6.3. Model-based/meta-learner-based methods

Dùng một learner có trạng thái hoặc memory để xử lý support examples và tạo dự đoán/adaptation. Có thể dùng RNN, memory network, attention hoặc hypernetwork.

Ví dụ, recurrent meta-learner nhận chuỗi gồm gradient, loss và trạng thái trước đó rồi xuất update cho tham số. Cách này có thể học chiến lược update phức tạp, nhưng learner có trạng thái và thường khó huấn luyện/khái quát hóa hơn.

### 6.4. Bảng so sánh

| Họ phương pháp | Meta-knowledge được học | Thích nghi khi test | Chi phí/điểm cần lưu ý |
| --- | --- | --- | --- |
| Optimization-based | Initialization hoặc update rule | Gradient steps trên support | Inner/outer loops; có thể tốn memory |
| Metric-based | Embedding và metric | Tạo prototypes hoặc so similarity | Cần embedding tổng quát; ít/không fine-tune |
| Model-based | Learner, memory hoặc update dynamics | Đưa support vào learner | Kiến trúc và trạng thái phức tạp |

Không có họ nào luôn vượt trội. Lựa chọn phụ thuộc task, modality, số shot, compute, latency và cách dữ liệu mới xuất hiện.

## 7. MAML: học một initialization dễ thích nghi

### 7.1. Trực giác

MAML tìm một bộ tham số khởi tạo \(\theta\) sao cho khi fine-tune vài bước bằng support set của task mới, mô hình đạt query performance tốt.

Với task \(i\), một inner gradient step:

\[
\theta_i'=
\theta-\alpha\nabla_\theta
\mathcal L_{S_i}(\theta).
\]

Meta-objective:

\[
\boxed{
\min_\theta
\sum_i\mathcal L_{Q_i}(\theta_i').
}
\]

Outer update:

\[
\theta\leftarrow
\theta-\beta\nabla_\theta
\sum_i\mathcal L_{Q_i}(\theta_i').
\]

Trong MAML đầy đủ, gradient outer đi qua inner update, do đó cần đạo hàm bậc hai hoặc vector-Jacobian products tương ứng.

### 7.2. Vì sao MAML có thể thích nghi nhanh?

MAML không nhất thiết tìm điểm có query loss thấp nhất cho mọi task trước adaptation. Nó tìm một vùng tham số mà các hướng cập nhật từ support examples thường dẫn đến nghiệm tốt. Initialization được tối ưu theo khả năng thích nghi chứ không chỉ theo performance trước adaptation.

### 7.3. First-Order MAML

FOMAML bỏ qua một phần đạo hàm bậc hai để giảm chi phí. Inner update vẫn dùng gradient task-specific; outer update xấp xỉ gradient bằng gradient query tại tham số đã thích nghi, rồi tích lũy vào meta-parameters ban đầu.

Đây là xấp xỉ, không phải cùng gradient chính xác với MAML đầy đủ. Cần ghi rõ biến thể khi báo cáo.

### 7.4. Reptile

Reptile lấy một task, chạy vài bước SGD từ initialization \(\theta\) để được \(\theta_i'\), rồi dịch initialization về phía tham số đã thích nghi:

\[
\boxed{
\theta\leftarrow
\theta+\epsilon(\theta_i'-\theta).
}
\]

Reptile không cần tính gradient bậc hai như MAML đầy đủ. Trực giác là tìm initialization gần với nghiệm mà nhiều task có thể đạt được sau vài bước học.

### 7.5. Hạn chế của optimization-based methods

- Inner-loop steps tăng thời gian huấn luyện.
- MAML đầy đủ có thể cần nhiều memory để giữ computation graph.
- Kết quả nhạy với inner learning rate, số bước và task sampling.
- Một initialization tốt trên task distribution meta-train có thể kém khi deployment task lệch phân phối.
- Nếu support set quá nhỏ hoặc nhiễu, adaptation có thể overfit.

## 8. Prototypical Networks: học metric để thích nghi bằng support set

### 8.1. Prototype

Prototypical Networks dùng encoder \(f_\phi\) để ánh xạ input vào embedding space. Với lớp \(k\), prototype là trung bình embedding của support examples:

\[
\boxed{
c_k=\frac{1}{|S_k|}
\sum_{(x_i,y_i)\in S_k,\;y_i=k}f_\phi(x_i).
}
\]

Query \(x\) được phân loại theo khoảng cách đến các prototypes:

\[
p_\phi(y=k\mid x,S)=
\frac{\exp(-d(f_\phi(x),c_k))}
{\sum_j\exp(-d(f_\phi(x),c_j))}.
\]

Thường dùng squared Euclidean distance; cosine distance cũng có thể được khảo sát.

### 8.2. Episodic training

Mỗi episode lấy N lớp, support examples và query examples. Tính prototypes từ support, dự đoán query, tính cross-entropy và cập nhật encoder:

\[
\mathcal L_{\mathrm{episode}}
=-\sum_{(x_q,y_q)\in Q}
\log p_\phi(y_q\mid x_q,S).
\]

Encoder học embedding space để một lớp mới cũng có thể được biểu diễn bằng vài support examples.

### 8.3. Ưu điểm và hạn chế

Ưu điểm:

- Adaptation đơn giản, chỉ tính prototypes.
- Không cần fine-tune encoder trong episode.
- Tự nhiên hỗ trợ N-way K-shot và số lớp thay đổi.
- Dễ dùng cho retrieval và nearest-prototype classification.

Hạn chế:

- Prototype trung bình có thể không đại diện tốt cho multimodal/multicluster classes.
- Chất lượng phụ thuộc embedding và distance metric.
- Nếu task mới có domain shift lớn, encoder cố định có thể không đủ.
- Mọi class được mô tả bởi một prototype có thể quá đơn giản.

## 9. Meta-learning với các modality khác nhau

### 9.1. Ảnh

Meta-learning có thể hỗ trợ phân loại lớp ảnh mới với ít examples, nhận diện sản phẩm mới hoặc thích nghi với camera/site mới. Cần tách classes, subjects hoặc sites theo mục tiêu deployment. Augmentation phải giữ đặc trưng phân biệt của lớp.

### 9.2. Âm thanh

Task có thể là nhận diện từ khóa, speaker, sound events hoặc môi trường ghi âm. Episode có thể lấy speaker/event classes; support set chứa vài clip, query set gồm clip độc lập. Cần tránh cùng recording/session lọt vào cả support và query nếu mục tiêu là generalization sang recording mới.

### 9.3. Văn bản

Meta-learning có thể hỗ trợ intent classification cho domain mới, phân loại chủ đề mới hoặc thích nghi với người dùng/nguồn dữ liệu. Cần phân biệt task theo domain/intent taxonomy và tránh trùng template, câu paraphrase hoặc entity giữa meta-train và meta-test.

### 9.4. Chuỗi thời gian

Task có thể là một thiết bị, một site, một người dùng hoặc một operating regime. Support set là một số cửa sổ lịch sử; query set là các cửa sổ tương lai. Với forecasting, phải dùng chronological split và không để cửa sổ chồng lấn gây leakage.

### 9.5. Đồ thị

Task có thể là graph classification trên graph mới, node classification ở domain mới hoặc dự đoán liên kết cho graph khác. Cần xác định đơn vị task là graph, subgraph, node group hay relation type; tránh dùng chung node/entity IDs giữa meta-train và meta-test khi mục tiêu là generalize sang entities mới.

### 9.6. Shared idea, task-specific design

Nguyên tắc chung vẫn là học trên task distribution và đánh giá sau adaptation. Nhưng encoder, episode sampler, loss, support/query unit và leakage split phải được thiết kế theo modality.

## 10. Thiết kế meta-learning experiment

### Bước 1 — Xác định task distribution

Viết rõ một task là gì: lớp mới, domain mới, subject mới, device mới, site mới, graph mới hay forecasting series mới. Meta-learning chỉ có ý nghĩa khi phân phối task phản ánh những gì deployment sẽ gặp.

### Bước 2 — Chia meta-train/validation/test

Chia theo đơn vị task cần tổng quát hóa. Ví dụ, không chia ảnh ngẫu nhiên nếu các ảnh của cùng identity xuất hiện trong nhiều splits nhưng deployment cần nhận identity mới.

### Bước 3 — Chọn episode protocol

Quy định N-way, K-shot, số query, số episodes, cách sample classes/tasks và cách xử lý class imbalance. Meta-validation và meta-test cần cùng protocol hoặc có protocol phụ để đánh giá robustness.

### Bước 4 — Chọn meta-learning family

- MAML/FOMAML/Reptile khi cần adaptation bằng gradient.
- ProtoNet/Matching Networks khi metric space phù hợp và cần adaptation nhẹ.
- Model-based learner khi cần memory hoặc update dynamics học được.

### Bước 5 — Chọn baselines

So với:

1. Random initialization + cùng adaptation budget.
2. Pretrained encoder + linear head.
3. Pretrained encoder + fine-tuning.
4. Multi-task learning trên meta-train tasks.
5. Few-shot method không meta-train nếu phù hợp.

Baselines phải có cùng support examples, số gradient steps hoặc compute budget tương đương.

### Bước 6 — Đánh giá adaptation curve

Đo hiệu quả sau 0, 1, vài bước update hoặc theo số support examples. Một meta-learner tốt có thể bắt đầu chưa vượt baseline trước adaptation nhưng cải thiện nhanh hơn sau vài examples.

### Bước 7 — Báo độ bất định

Lặp nhiều random seeds và episodes; báo mean cùng confidence interval/standard deviation. Với ít task meta-test, uncertainty có thể lớn; không kết luận từ một episode may mắn.

### Bước 8 — Kiểm tra robustness

Đánh giá task distribution lệch nhẹ, số shot khác, class imbalance, noisy labels, missing modalities và domain shift. Đây là cách kiểm tra liệu mô hình học được chiến lược thích nghi hay chỉ khớp episode generator.

## 11. PyTorch: tạo episode N-way K-shot

### 11.1. Episodic sampler cho classification

Ví dụ giả định dữ liệu đã được nhóm theo class label và mỗi class có đủ samples. Hàm trả về support/query tensors cùng nhãn local từ 0 đến N-1. Trong thực tế, cần thay phần lấy indices bằng dataset-specific sampler để kiểm soát entity/session leakage.

```python
import random
import torch


def sample_episode(class_to_indices, dataset, n_way, k_shot, q_query):
    available_classes = [
        label for label, indices in class_to_indices.items()
        if len(indices) >= k_shot + q_query
    ]
    if len(available_classes) < n_way:
        raise ValueError("Không đủ class có samples cho episode")

    selected_classes = random.sample(available_classes, n_way)
    support_x, support_y = [], []
    query_x, query_y = [], []

    for local_label, class_label in enumerate(selected_classes):
        chosen = random.sample(
            class_to_indices[class_label], k_shot + q_query
        )
        support_indices = chosen[:k_shot]
        query_indices = chosen[k_shot:]

        for index in support_indices:
            x, _ = dataset[index]
            support_x.append(x)
            support_y.append(local_label)

        for index in query_indices:
            x, _ = dataset[index]
            query_x.append(x)
            query_y.append(local_label)

    return (
        torch.stack(support_x),
        torch.tensor(support_y, dtype=torch.long),
        torch.stack(query_x),
        torch.tensor(query_y, dtype=torch.long),
    )
```

Hàm trên dùng nhãn gốc để chọn class nhưng chuyển labels về local indices trong episode. Support và query được lấy từ các indices khác nhau. Nếu dataset có group/subject/session, cần ràng buộc sampler theo group để tránh leakage.

## 12. PyTorch: Prototypical Network tối giản

### 12.1. Encoder

Encoder có thể là CNN, Transformer, audio encoder, temporal model hoặc GNN tùy modality. Ví dụ MLP dưới đây chỉ minh họa luồng embedding.

```python
import torch
import torch.nn as nn
import torch.nn.functional as F


class EmbeddingNet(nn.Module):
    def __init__(self, input_dim, embedding_dim=64):
        super().__init__()
        self.network = nn.Sequential(
            nn.Linear(input_dim, 128),
            nn.ReLU(),
            nn.Linear(128, embedding_dim),
        )

    def forward(self, x):
        return self.network(x)


def compute_prototypes(support_embeddings, support_labels, n_way):
    prototypes = []
    for class_id in range(n_way):
        class_embeddings = support_embeddings[
            support_labels == class_id
        ]
        if class_embeddings.shape[0] == 0:
            raise ValueError("Mỗi lớp cần ít nhất một support example")
        prototypes.append(class_embeddings.mean(dim=0))
    return torch.stack(prototypes)


def prototypical_logits(query_embeddings, prototypes):
    distances = torch.cdist(
        query_embeddings, prototypes, p=2
    ).pow(2)
    return -distances
```

### 12.2. Episodic training step

```python
embedding_model = EmbeddingNet(input_dim=128, embedding_dim=64)
optimizer = torch.optim.Adam(embedding_model.parameters(), lr=1e-3)

# Example episode tensors:
# support_x: [N * K, input_dim]
# support_y: [N * K], local labels 0 ... N-1
# query_x: [N * Q, input_dim]
# query_y: [N * Q], local labels 0 ... N-1
n_way = 5

embedding_model.train()
support_z = embedding_model(support_x)
query_z = embedding_model(query_x)
prototypes = compute_prototypes(support_z, support_y, n_way)
logits = prototypical_logits(query_z, prototypes)
loss = F.cross_entropy(logits, query_y)

optimizer.zero_grad(set_to_none=True)
loss.backward()
optimizer.step()
```

Outer update ở đây cập nhật embedding model bằng query loss của episode. Trong một meta-batch, thường lấy nhiều episodes rồi tổng hợp loss trước một optimizer step. Khi evaluation, dùng support set để tính prototypes và dự đoán query; không cập nhật encoder nếu đang đánh giá ProtoNet ở chế độ frozen.

## 13. Đánh giá mục tiêu học cách thích nghi

### 13.1. Task performance sau adaptation

Đo accuracy/F1/AUROC cho classification; MAE/RMSE/CRPS cho forecasting hoặc regression; retrieval metrics cho embedding tasks; metric chuyên biệt cho detection, segmentation hoặc graph tasks.

Luôn xác định rõ metric chính và chiều tốt hơn. Không so accuracy giữa các episode có số lớp hoặc class balance khác nhau mà không mô tả protocol.

### 13.2. Adaptation curve

Vẽ performance theo:

- Số support examples (1-shot, 5-shot, 10-shot...).
- Số inner-loop gradient steps.
- Số lần tương tác/feedback.
- Thời gian hoặc compute dành cho adaptation.

Đường cong giúp phân biệt mô hình có performance khởi đầu tốt với mô hình thích nghi nhanh. Một mô hình có thể đạt kết quả cuối cao nhưng cần quá nhiều update để đạt mức hữu ích.

### 13.3. Adaptation efficiency

Báo:

- Số parameters được cập nhật.
- Số inner-loop steps.
- Wall-clock adaptation time.
- Peak memory và số support examples cần lưu.
- Inference latency sau adaptation.

Với ProtoNet, adaptation có thể chỉ là tính prototypes; với MAML, adaptation thường gồm gradient steps. So sánh phải phản ánh đúng chi phí triển khai.

### 13.4. Generalization to new tasks

Meta-test phải dùng tasks chưa tham gia gradient updates hoặc hyperparameter selection. Báo số task meta-test, số episodes mỗi task và cách tổng hợp metrics. Nếu task mới khác đáng kể với \(p(\mathcal T)\), đánh giá thêm out-of-distribution task generalization.

### 13.5. Calibration và uncertainty

Few-shot predictions thường không chắc chắn vì support set nhỏ. Có thể đánh giá calibration, confidence intervals, selective prediction và performance khi từ chối dự đoán không chắc. Softmax confidence cao không tự động đồng nghĩa prediction đáng tin.

## 14. Các failure modes và giới hạn

### 14.1. Meta-overfitting

Mô hình có thể khớp các meta-train tasks nhưng không tổng quát hóa sang meta-test tasks. Nguyên nhân thường là task distribution quá hẹp, quá ít task độc lập hoặc meta-parameters có capacity lớn.

Khắc phục bằng task-level validation, task diversity, regularization, early stopping theo meta-validation và kiểm tra task distribution mới.

### 14.2. Task distribution mismatch

Meta-learning chỉ có thể tận dụng kinh nghiệm đã thấy. Nếu deployment tasks khác hẳn meta-training, initialization hoặc metric có thể không còn hữu ích. Cần đánh giá cả in-distribution và shifted tasks.

### 14.3. Episode leakage

Nếu support/query hoặc meta-train/meta-test chia sẻ cùng entity, recording, subject, near-duplicate hoặc temporal windows, kết quả có thể bị thổi phồng. Split theo đúng đơn vị cần generalize.

### 14.4. Support set không đại diện

Vài examples được chọn lệch class, domain hoặc operating condition có thể khiến adaptation sai. Đánh giá nhiều support samplings và báo variance.

### 14.5. Inner-loop overfitting

Quá nhiều gradient steps trên vài support examples có thể làm mô hình ghi nhớ support và giảm query performance. Tune số bước bằng meta-validation, có thể dùng early stopping hoặc regularization.

### 14.6. Task imbalance

Một số tasks có nhiều samples hoặc dễ hơn có thể chi phối meta-gradient. Cần sampling tasks cân bằng hoặc có trọng số, theo dõi query loss theo task và không chỉ báo average.

### 14.7. Meta-learning không thay thế dữ liệu tốt

Nếu labels sai, pairs lệch, sensor calibration lỗi hoặc task definition không nhất quán, meta-learner có thể học cách thích nghi với noise thay vì cấu trúc hữu ích. Data quality và task definition vẫn là nền tảng.

## 15. Khi nào nên dùng meta-learning?

Meta-learning đáng thử khi:

- Deployment có nhiều tasks mới nhưng có cấu trúc chung.
- Mỗi task mới chỉ có ít labels/observations.
- Có đủ task diversity để học chiến lược adaptation.
- Chi phí fine-tuning truyền thống là nút thắt.
- Có thể xây dựng support/query protocol sát deployment.

Meta-learning có thể không phù hợp khi:

- Chỉ có một task và dữ liệu đủ lớn để huấn luyện trực tiếp.
- Các task tương lai không liên quan hoặc khó mô hình hóa bằng một phân phối.
- Số tasks meta-training quá ít để học adaptation ổn định.
- Chi phí meta-training/engineering lớn hơn lợi ích adaptation.
- Không thể tạo split độc lập để đánh giá task mới.

Trong các trường hợp đó, pretrained model + fine-tuning, regularized transfer learning hoặc multi-task learning có thể là baseline đơn giản và hiệu quả hơn.

## 16. Ví dụ ứng dụng xuyên modality

### 16.1. Nhận dạng lớp ảnh mới

Meta-training dùng nhiều lớp ảnh; meta-test dùng lớp chưa thấy. Support set có vài ảnh/lớp, query set gồm ảnh độc lập. ProtoNet học embedding để prototypes từ support phân loại được query; MAML học initialization để classifier/backbone fine-tune nhanh.

### 16.2. Thích nghi âm thanh theo thiết bị

Mỗi task là một thiết bị ghi âm hoặc môi trường. Support set gồm vài đoạn có nhãn từ thiết bị mới; query set là đoạn khác cùng thiết bị. Split theo device/session để kiểm tra khả năng thích nghi thật sự.

### 16.3. Intent classification cho domain văn bản mới

Mỗi task là một domain hoặc bộ intent. Meta-training qua nhiều domain; meta-test dùng domain chưa thấy với vài utterances có nhãn. Cần kiểm soát câu template, entities và paraphrases để tránh leakage.

### 16.4. Dự báo chuỗi thời gian cho thiết bị mới

Mỗi task là một series hoặc thiết bị. Support là một đoạn lịch sử đủ để thích nghi; query là horizon tương lai. Chronological split bắt buộc để không dùng dữ liệu tương lai trong adaptation.

### 16.5. Phân loại graph mới

Mỗi task là một graph hoặc domain graph. Support labels của một số node/graph được dùng để tạo prototype hoặc fine-tune; query là nodes/graphs độc lập. Cần tách entity và quan hệ theo đúng mục tiêu deployment.

## 17. Bài tập tự kiểm tra

Các con số dưới đây là tình huống luyện tập, không phải benchmark.

### Bài 1 — Learning to learn

Một mô hình được huấn luyện đồng thời trên 20 tác vụ và đạt điểm cao trên cả 20 tác vụ đó. Điều này có đủ chứng minh mô hình là meta-learner không? Cần thêm điều kiện đánh giá nào?

### Bài 2 — N-way K-shot

Một episode 5-way 3-shot có bao nhiêu support examples? Nếu mỗi lớp có 4 query examples, query set có bao nhiêu mẫu?

### Bài 3 — Support và query

Vì sao query labels không được dùng trong inner-loop adaptation? Điều gì xảy ra nếu dùng chúng để cập nhật tham số trước khi tính query accuracy?

### Bài 4 — Meta-objective

Giải thích vì sao meta-objective cần tính query loss sau adaptation thay vì chỉ tối ưu support loss.

### Bài 5 — MAML

Trong MAML, inner loop và outer loop có nhiệm vụ gì? Learning rates \(\alpha\) và \(\beta\) tương ứng với bước nào?

### Bài 6 — ProtoNet

Một lớp có support embeddings là \((1,0)\), \((3,0)\), \((2,2)\). Tính prototype bằng mean. Vì sao query được phân loại theo khoảng cách đến prototype?

### Bài 7 — Chọn phương pháp

Ứng dụng cần phân loại lớp mới với 1–5 examples và latency thấp. Vì sao metric-based method có thể là baseline phù hợp? Khi nào cần thử optimization-based method?

### Bài 8 — Leakage

Một bộ dữ liệu âm thanh chia train/test theo clip nhưng nhiều clip cùng recording xuất hiện ở cả hai split. Vì sao đây là vấn đề? Nên chia lại theo đơn vị nào?

### Đáp án và hướng tự đối chiếu

**Bài 1.** Chưa đủ. Cần meta-test trên tasks chưa tham gia meta-training hoặc tuning, cung cấp support set nhỏ để adaptation rồi đánh giá trên query set độc lập. Huấn luyện đồng thời và test trên cùng tasks có thể chỉ là multi-task learning.

**Bài 2.** Support có \(5\times3=15\) examples. Query có \(5\times4=20\) examples.

**Bài 3.** Query labels mô phỏng dữ liệu chưa thấy sau adaptation. Nếu dùng chúng để cập nhật tham số, evaluation bị leakage và query accuracy không còn đo khả năng generalization.

**Bài 4.** Support loss chỉ đo mức khớp với examples đã dùng để thích nghi; mô hình có thể overfit support. Query loss đo khả năng dự đoán examples độc lập sau adaptation và trực tiếp phản ánh mục tiêu học cách thích nghi.

**Bài 5.** Inner loop cập nhật task-specific parameters bằng support data; outer loop cập nhật meta-initialization dựa trên query losses sau inner adaptation. \(\alpha\) là inner learning rate, \(\beta\) là outer learning rate.

**Bài 6.**

\[
c=\left(\frac{1+3+2}{3},\frac{0+0+2}{3}\right)
=\boxed{(2,\frac23)}.
\]

Prototype là tâm đại diện của lớp trong embedding space; query gần prototype hơn được xem là có khả năng thuộc lớp đó theo metric đã chọn. Giả định một prototype phù hợp có thể yếu nếu class có nhiều cụm.

**Bài 7.** Metric-based method như ProtoNet chỉ cần tính prototypes từ support và so khoảng cách, nên adaptation nhanh và latency thấp. Optimization-based như MAML đáng thử nếu vài gradient steps giúp điều chỉnh representation cho task mới hoặc task có domain shift mà prototype cố định không xử lý tốt.

**Bài 8.** Clip cùng recording chia sẻ speaker, noise, background và đặc trưng thu âm; model có thể ghi nhớ recording thay vì tổng quát hóa sang recording mới. Split theo recording/session hoặc speaker/device tùy mục tiêu deployment.

## 18. Checklist thiết kế meta-learning

### Task và dữ liệu

- [ ] Định nghĩa task unit và phân phối \(p(\mathcal T)\).
- [ ] Xác định deployment task mới sẽ khác meta-train ở điểm nào.
- [ ] Xác định support/query unit, labels và adaptation budget.
- [ ] Kiểm tra duplicate, entity/session overlap và temporal leakage.
- [ ] Tách meta-train, meta-validation và meta-test theo task identity phù hợp.

### Phương pháp

- [ ] Chọn optimization-based, metric-based hoặc model-based có lý do.
- [ ] Nếu dùng MAML, ghi inner steps, \(\alpha\), outer optimizer và biến thể first/full-order.
- [ ] Nếu dùng ProtoNet, ghi embedding, distance và cách tạo prototypes.
- [ ] Xác định task sampling, N-way K-shot và query count.
- [ ] Kiểm tra task imbalance và support set representativeness.

### Đánh giá

- [ ] Có baseline pretrained fine-tuning và single-task/few-shot phù hợp.
- [ ] Báo performance trước và sau adaptation.
- [ ] Vẽ adaptation curve theo shots/gradient steps/compute.
- [ ] Báo số meta-test tasks, episodes, seeds và uncertainty.
- [ ] Đánh giá robustness với task/domain shift và noisy support.
- [ ] Không dùng query/test labels để thích nghi hoặc tune hyperparameters.

**Ghi nhớ:** Meta-learning học từ một phân phối các tác vụ để thích nghi nhanh với task mới. Trong episodic learning, support set cung cấp dữ liệu thích nghi và query set đo khả năng tổng quát hóa sau thích nghi. Meta-objective tối ưu query performance sau adaptation. Optimization-based methods như MAML học initialization/update strategy; metric-based methods như ProtoNet học embedding để tạo prototypes; model-based methods học learner hoặc memory. Muốn đánh giá đúng mục tiêu learning to learn, cần meta-test trên task độc lập, kiểm soát support/query leakage và báo adaptation curve cùng chi phí thích nghi.
