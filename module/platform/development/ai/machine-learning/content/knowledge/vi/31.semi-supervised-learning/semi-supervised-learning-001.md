# Lựa chọn chiến lược khi dữ liệu chưa gán nhãn nhiều hơn dữ liệu có nhãn

Trong chương **Học bán giám sát** của học phần **AI_MACHINE_LEARNING**, bài toán thường gặp là ta có rất nhiều dữ liệu đầu vào nhưng chỉ một phần nhỏ được con người gán nhãn. Ví dụ, một doanh nghiệp có hàng triệu ảnh sản phẩm nhưng chỉ vài nghìn ảnh được phân loại; một nền tảng có lượng lớn văn bản nhưng việc gán chủ đề cần chuyên gia; hoặc hệ thống cảm biến ghi nhận liên tục nhưng chỉ một số sự kiện được xác nhận là lỗi.

Học có giám sát chỉ sử dụng các mẫu đã gán nhãn để học quan hệ giữa đặc trưng và mục tiêu. Học không giám sát tìm cấu trúc trong dữ liệu mà không cần nhãn. **Học bán giám sát (semi-supervised learning, SSL)** kết hợp một tập nhỏ có nhãn với một tập lớn chưa có nhãn để cải thiện mô hình khi các giả định của phương pháp phù hợp với dữ liệu.

Không có một chiến lược SSL tốt nhất cho mọi bài toán. Self-training và pseudo-labeling phù hợp khi mô hình ban đầu có thể tạo dự đoán đủ tin cậy; consistency regularization hữu ích khi có phép tăng cường dữ liệu giữ nguyên nhãn; graph-based methods khai thác cấu trúc lân cận; co-training cần các góc nhìn đặc trưng bổ sung. Nếu dữ liệu chưa gán nhãn khác phân phối, nhãn ban đầu quá ít hoặc không đại diện, việc đưa thêm dữ liệu có thể làm mô hình tệ hơn.

Bài học này giúp người học lựa chọn chiến lược theo đặc điểm dữ liệu, giả định, ngân sách gán nhãn và cách triển khai. Ta sẽ xây dựng quy trình đánh giá có baseline supervised, validation và test độc lập; kiểm soát pseudo-label sai, class imbalance, distribution shift và leakage; đồng thời xem ví dụ thực hành với scikit-learn.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học nhấn mạnh lựa chọn phương pháp dựa trên giả định và bằng chứng thực nghiệm, không chỉ dựa vào tỷ lệ dữ liệu chưa gán nhãn.

Sau bài học, bạn có thể:

1. Phân biệt supervised, unsupervised và semi-supervised learning.
2. Giải thích các giả định smoothness, cluster và manifold trong SSL.
3. Chọn giữa self-training, consistency regularization, graph-based learning và co-training.
4. Nhận biết khi nào dữ liệu chưa gán nhãn có thể gây hại.
5. Thiết kế tập labeled, unlabeled, validation và test phù hợp.
6. Kiểm soát pseudo-label bằng confidence threshold, class balance và kiểm tra chất lượng.
7. Đánh giá SSL so với supervised baseline trên cùng tập test độc lập.
8. Thực hiện ví dụ self-training và label spreading bằng Python/scikit-learn.

## 1. Bài toán học bán giám sát

Giả sử có tập dữ liệu:

$$
\mathcal D_L=\{(x_i,y_i)\}_{i=1}^{n_L}
$$

đã có nhãn và tập:

$$
\mathcal D_U=\{u_j\}_{j=1}^{n_U}
$$

chưa có nhãn. Thường $n_U\gg n_L$. Mục tiêu là học hàm dự đoán $f(x)$ bằng cách khai thác cả thông tin từ $\mathcal D_L$ và cấu trúc của $\mathcal D_U$.

### 1.1. Vì sao nhãn ít?

Nhãn có thể tốn kém vì:

- Cần chuyên gia có kiến thức chuyên môn.
- Phải đọc hoặc kiểm tra từng ảnh, văn bản, âm thanh.
- Sự kiện hiếm cần chờ lâu mới xuất hiện.
- Một số nhãn cần xác minh bằng điều tra hoặc kết quả tương lai.
- Nhiều trường hợp mơ hồ, cần quy trình đồng thuận giữa người gán nhãn.

Trong các trường hợp này, thu thập thêm dữ liệu thô thường rẻ hơn gán nhãn toàn bộ dữ liệu.

### 1.2. Ba thiết lập học tập

| Thiết lập | Dữ liệu khi huấn luyện | Mục tiêu |
| --- | --- | --- |
| Supervised learning | Chỉ dùng mẫu có nhãn | Học trực tiếp quan hệ $x\mapsto y$. |
| Unsupervised learning | Dữ liệu không nhãn | Khám phá cấu trúc, nhóm hoặc biểu diễn. |
| Semi-supervised learning | Một phần có nhãn, phần lớn chưa nhãn | Kết hợp tín hiệu nhãn với cấu trúc dữ liệu chưa nhãn. |

SSL không đơn giản là huấn luyện trên dữ liệu nhiều hơn. Nó cần giả định rằng cấu trúc của dữ liệu chưa nhãn có liên quan đến ranh giới hoặc phân phối nhãn.

### 1.3. Transductive và inductive

**Transductive SSL** tập trung dự đoán nhãn cho một tập chưa nhãn cụ thể đã có sẵn trong quá trình học. Graph-based label propagation là ví dụ thường gặp.

**Inductive SSL** học một hàm có thể dự đoán cho các mẫu mới chưa xuất hiện khi huấn luyện. Self-training với một bộ phân loại thông thường thường tạo ra mô hình inductive.

Phân biệt này ảnh hưởng cách đánh giá. Nếu dùng cả feature của tập test chưa nhãn để xây graph trong transductive setting, đó có thể là một giao thức hợp lệ khi deployment cũng có toàn bộ batch dữ liệu trước khi dự đoán. Nhưng không được dùng nhãn test, và phải công bố rõ giao thức. Nếu mục tiêu là dự đoán các mẫu tương lai độc lập, không nên vô tình đưa dữ liệu tương lai vào graph.

### 1.4. Khi nào SSL đáng xem xét?

SSL đáng thử khi:

- Dữ liệu chưa nhãn có quy mô đủ lớn và cùng miền với dữ liệu cần dự đoán.
- Nhãn ít nhưng vẫn đại diện cho các lớp và vùng dữ liệu quan trọng.
- Có cấu trúc lân cận hoặc biểu diễn giúp các mẫu tương tự thường có nhãn giống nhau.
- Có thể kiểm tra chất lượng mô hình bằng validation/test đáng tin cậy.
- Chi phí tính toán và rủi ro của nhãn sai chấp nhận được.

Nếu các điều kiện này không đúng, thêm dữ liệu chưa nhãn có thể không giúp ích.

## 2. Các giả định nền tảng của SSL

SSL hoạt động tốt khi một số giả định về phân phối dữ liệu và nhãn gần đúng. Chúng là giả định mô hình hóa, không phải quy luật luôn đúng.

### 2.1. Smoothness assumption

Giả định smoothness cho rằng những điểm gần nhau trong không gian đặc trưng có xu hướng có nhãn giống nhau:

$$
\|x_i-x_j\|\text{ nhỏ}
\quad\Rightarrow\quad
P(y_i=y_j)\text{ tương đối lớn}.
$$

Ví dụ, hai ảnh gần giống nhau về hình dạng và nội dung thường thuộc cùng lớp. Nhưng nếu khoảng cách được tính trên feature không phù hợp, hai điểm gần nhau có thể có nhãn khác nhau.

### 2.2. Cluster assumption

Giả định cluster cho rằng dữ liệu có thể tạo thành các vùng/cụm, và ranh giới phân lớp nên đi qua vùng có mật độ dữ liệu thấp thay vì cắt ngang vùng mật độ cao.

Hình dung: nếu hai nhóm ảnh tạo thành hai vùng rõ, chỉ cần một số nhãn trong mỗi vùng có thể đủ để định hướng nhãn cho những điểm còn lại. Nhưng nếu một cụm chứa nhiều lớp hoặc lớp nằm xen kẽ trong cùng vùng, giả định này bị vi phạm.

### 2.3. Manifold assumption

Dữ liệu thực tế có thể nằm gần một cấu trúc có số chiều nội tại thấp hơn nhiều so với số chiều biểu diễn. SSL có thể khai thác hình học của cấu trúc này để lan truyền thông tin nhãn.

Ví dụ, ảnh có hàng nghìn pixel nhưng các biến thiên có ý nghĩa có thể nằm trên một manifold có cấu trúc thấp chiều. Một biểu diễn học được tốt có thể giúp các mẫu cùng lớp ở gần nhau hơn.

### 2.4. Khi giả định không phù hợp

SSL có thể làm giảm hiệu năng nếu:

- Một cụm chứa nhiều lớp khác nhau.
- Lớp hiếm nằm trong vùng mật độ thấp và bị xem như noise.
- Khoảng cách feature không phản ánh tương đồng về nhãn.
- Dữ liệu chưa nhãn chứa lớp mới hoặc nhóm ngoài phạm vi.
- Phân phối unlabeled khác phân phối triển khai.
- Nhãn có nhiễu hoặc tập labeled thiếu một số lớp.

Trước khi chọn thuật toán, hãy kiểm tra xem giả định nào có cơ sở trong miền dữ liệu và có thể kiểm chứng bằng mẫu đã gán nhãn.

## 3. Quy trình ra quyết định chọn chiến lược

Không nên bắt đầu bằng việc chọn một thuật toán đang phổ biến. Hãy bắt đầu từ hình dạng dữ liệu, loại nhãn, cấu trúc feature, cách các mẫu liên hệ với nhau và yêu cầu dự đoán.

### 3.1. Câu hỏi cần trả lời

1. Dữ liệu là bảng, ảnh, văn bản, âm thanh, chuỗi thời gian hay đồ thị?
2. Có bao nhiêu nhãn và mỗi lớp có bao nhiêu mẫu?
3. Tập labeled có đại diện cho phân phối unlabeled không?
4. Có phép tăng cường dữ liệu nào giữ nguyên nhãn?
5. Có nhiều view/nguồn feature bổ sung cho cùng một mẫu không?
6. Các mẫu có quan hệ lân cận hoặc mạng liên kết tự nhiên không?
7. Cần dự đoán cho dữ liệu mới hay chỉ gán nhãn cho một batch hiện có?
8. Có thể rà soát pseudo-label và điều tra lỗi không?

### 3.2. Ma trận chọn chiến lược

| Điều kiện dữ liệu | Chiến lược nên thử | Rủi ro chính |
| --- | --- | --- |
| Có mô hình supervised ban đầu tương đối tốt và xác suất dự đoán có ý nghĩa | Self-training / pseudo-labeling | Confirmation bias, nhãn giả sai được củng cố. |
| Có augmentation giữ nguyên nhãn và mô hình có thể học biểu diễn | Consistency regularization | Augmentation không bảo toàn nhãn hoặc regularization quá mạnh. |
| Có cấu trúc lân cận/đồ thị đáng tin, dữ liệu không quá lớn | Label propagation / label spreading | Nhãn lan qua cạnh sai, cụm chứa nhiều lớp. |
| Có hai hoặc nhiều view bổ sung, tương đối độc lập có điều kiện | Co-training | Hai view yếu hoặc mắc lỗi tương quan. |
| Ranh giới phân lớp nên nằm ở vùng mật độ thấp | Semi-supervised SVM / low-density separation | Tối ưu khó, nhạy với cấu trúc và hyperparameter. |
| Unlabeled có nhiều nhóm ngoài miền hoặc drift mạnh | Tạm hoãn SSL, làm sạch/chia miền hoặc thu thập thêm nhãn | Dữ liệu chưa nhãn làm lệch mô hình. |

Đây là ma trận định hướng thử nghiệm, không phải quy tắc chọn tự động. Cần so sánh các chiến lược với cùng dữ liệu và giao thức đánh giá.

### 3.3. Quy tắc lựa chọn thực tế

- **Bắt đầu với supervised baseline** trên tập labeled để biết mức hiệu năng khi không dùng unlabeled.
- **Kiểm tra phân phối** giữa labeled và unlabeled trước khi lan truyền nhãn.
- Nếu có mô hình dự đoán đủ tin cậy, thử self-training với ngưỡng bảo thủ.
- Nếu có augmentation tự nhiên, thử consistency regularization.
- Nếu có đồ thị hoặc quan hệ gần nhau đáng tin, thử graph-based method.
- Nếu có nhiều view khác biệt, cân nhắc co-training.
- Nếu SSL không cải thiện trên validation qua nhiều lần chia, giữ supervised baseline.

### 3.4. Khi nào không nên dùng SSL?

Không nên mặc định dùng SSL chỉ vì unlabeled nhiều. Hãy cân nhắc không dùng hoặc chỉ dùng rất thận trọng khi:

- Labeled set quá nhỏ hoặc không có mẫu của một số lớp.
- Unlabeled chứa nhiều dữ liệu sai, trùng, spam hoặc ngoài miền.
- Mẫu tương tự về feature nhưng khác nhãn do ngữ cảnh chưa được biểu diễn.
- Dữ liệu thay đổi theo thời gian mạnh.
- Không có tập validation/test đủ tin cậy để phát hiện mô hình xấu đi.
- Hậu quả của nhãn sai cao và không có quy trình kiểm tra.

## 4. Baseline và giao thức đánh giá trước khi chọn SSL

Một kết quả SSL chỉ có ý nghĩa khi so sánh với baseline phù hợp. Nếu SSL dùng nhiều dữ liệu hơn nhưng baseline supervised dùng ít nhãn hơn, cần nêu rõ mục tiêu so sánh.

### 4.1. Các baseline cần có

Nên thiết lập:

1. **Supervised baseline:** chỉ huấn luyện trên labeled train.
2. **SSL candidate:** dùng cùng labeled train cộng thêm unlabeled pool theo chiến lược.
3. **Ablation:** thay đổi một thành phần như threshold, số pseudo-label hoặc augmentation để biết yếu tố nào tạo cải thiện.
4. **Label budget curve:** so sánh ở nhiều tỷ lệ nhãn nếu có đủ dữ liệu.

Supervised baseline phải dùng cùng feature pipeline, cùng validation/test và cùng ngân sách nhãn với SSL để so sánh công bằng.

### 4.2. Vai trò của từng tập

| Tập | Vai trò | Quy tắc |
| --- | --- | --- |
| Labeled train | Học mô hình và tạo pseudo-label | Được dùng để fit. |
| Unlabeled pool | Bổ sung cấu trúc/dữ liệu | Không dùng nhãn thật khi huấn luyện SSL. |
| Labeled validation | Chọn chiến lược, threshold, hyperparameter | Không dùng làm pseudo-label pool trong lần đánh giá tương ứng. |
| Labeled test | Đánh giá cuối | Không dùng để fit, chọn pseudo-label hay tuning. |

Nếu dữ liệu có nhóm hoặc thời gian, split phải mô phỏng deployment. Ví dụ, không để cùng một bệnh nhân, khách hàng hoặc thiết bị xuất hiện ở cả train và test nếu mục tiêu là tổng quát hóa sang thực thể mới.

### 4.3. Không để nhãn test lọt vào unlabeled pool

Trong một số transductive setting, feature của test có thể được phép tham gia graph, nhưng nhãn test tuyệt đối không được dùng. Trong quy trình inductive thông thường, nên giữ cả test features và labels bên ngoài quá trình SSL để đánh giá khả năng dự đoán dữ liệu mới.

Giao thức phải được xác định trước. Không thay đổi giữa các mô hình để một phương pháp có lợi thế dữ liệu.

### 4.4. Đánh giá đúng metric

Với phân loại:

- Accuracy chỉ phù hợp khi chi phí lỗi và phân phối lớp cho phép.
- Macro-F1 và balanced accuracy hữu ích khi lớp không cân bằng.
- Precision/recall theo từng lớp giúp phát hiện pseudo-label gây hại cho lớp hiếm.
- Log loss và calibration quan trọng khi dùng xác suất.

Báo cáo thêm hiệu năng theo class, coverage pseudo-label, tỷ lệ nhãn giả được kiểm tra và độ dao động qua seed/split. Một mô hình tăng accuracy chung nhưng làm recall lớp hiếm sụt mạnh có thể không phù hợp.

## 5. Self-training và pseudo-labeling

Self-training là một chiến lược SSL đơn giản: huấn luyện mô hình trên labeled data, dùng mô hình dự đoán nhãn cho unlabeled data, chọn những dự đoán đủ tin cậy làm pseudo-label rồi huấn luyện lại.

### 5.1. Quy trình cơ bản

Với mô hình ban đầu $f_{\theta_0}$:

1. Fit $f_{\theta_0}$ trên $\mathcal D_L$.
2. Tính xác suất dự đoán $p_\theta(y\mid u)$ cho mỗi $u\in\mathcal D_U$.
3. Chọn các mẫu có confidence vượt ngưỡng.
4. Gán pseudo-label $\hat y=\arg\max_y p_\theta(y\mid u)$.
5. Thêm các mẫu đã chọn vào tập huấn luyện.
6. Fit lại hoặc tiếp tục huấn luyện.
7. Lặp lại đến khi không còn mẫu đủ tin cậy, đạt giới hạn vòng hoặc validation không cải thiện.

Một quy tắc chọn đơn giản:

$$
\max_y p_\theta(y\mid u)\ge\tau.
$$

Trong đó $\tau$ là confidence threshold. Ngưỡng càng cao thường chọn ít mẫu hơn nhưng kỳ vọng chất lượng pseudo-label cao hơn; điều này chỉ đúng nếu confidence có ý nghĩa và được hiệu chuẩn tương đối tốt.

### 5.2. Pseudo-label không phải ground truth

Nhãn giả do mô hình tạo ra có thể sai. Nếu đưa nhãn sai vào tập huấn luyện, mô hình mới có thể học và củng cố chính lỗi của mô hình trước. Hiện tượng này thường gọi là **confirmation bias**.

Ví dụ, mô hình ban đầu thiên về lớp A. Nó gán nhiều mẫu chưa nhãn thành A với confidence cao; sau khi huấn luyện lại, mô hình càng thiên về A và bỏ sót lớp B.

Vì vậy, cần xem pseudo-label là nhãn tạm thời có mức tin cậy, không phải nhãn đã được con người xác nhận.

### 5.3. Chọn ngưỡng confidence

Có thể bắt đầu bằng ngưỡng bảo thủ, sau đó kiểm tra:

- Số lượng pseudo-label được chọn.
- Tỷ lệ pseudo-label theo từng lớp.
- Phân phối confidence.
- Hiệu năng validation theo từng lớp.
- Mức thay đổi khi điều chỉnh ngưỡng.

Không có ngưỡng 0,8 hay 0,95 phù hợp mọi bài toán. Nếu mô hình chưa được calibration, confidence 0,95 không đảm bảo xác suất đúng là 95%.

### 5.4. Ngưỡng theo lớp

Trong dữ liệu mất cân bằng, một ngưỡng chung có thể khiến lớp phổ biến chiếm gần hết pseudo-label. Có thể dùng threshold riêng theo lớp hoặc giới hạn số lượng chọn mỗi lớp:

$$
\max_y p(y\mid u)\ge\tau_y.
$$

Nhưng threshold theo lớp phải được lựa chọn bằng validation hoặc quy trình có nhãn độc lập. Không nên hạ ngưỡng lớp hiếm đến mức đưa vào quá nhiều nhãn sai chỉ để cân bằng số lượng.

### 5.5. Chọn theo vòng và theo batch

Có hai cách phổ biến:

- **One-shot:** chọn toàn bộ mẫu vượt ngưỡng trong một lần.
- **Iterative:** chọn một batch nhỏ ở mỗi vòng, fit lại rồi dự đoán tiếp.

Iterative self-training cho phép mô hình mở rộng dần vùng dữ liệu được gán nhãn, nhưng cũng có thể tích lũy sai số qua nhiều vòng. Nên lưu lịch sử pseudo-label và kiểm tra chất lượng sau từng vòng.

### 5.6. Tránh tự củng cố sai lệch

Các biện pháp kiểm soát:

- Chỉ chọn dự đoán có confidence đủ cao.
- Giới hạn pseudo-label mỗi lớp hoặc mỗi vòng.
- Không chọn các mẫu gần ranh giới nếu mô hình chưa chắc chắn.
- Rà soát thủ công một mẫu đại diện và mẫu confidence thấp/cao.
- Dùng validation để dừng nếu hiệu năng suy giảm.
- Có thể dùng nhiều mô hình hoặc augmentation để kiểm tra đồng thuận.
- Giữ lại cơ chế xóa/điều chỉnh pseudo-label khi có bằng chứng mới.

### 5.7. Khi nào self-training phù hợp?

Self-training là lựa chọn đáng thử khi:

- Có baseline supervised đủ tốt để đưa ra một số dự đoán đáng tin.
- Dữ liệu unlabeled cùng miền với labeled data.
- Mô hình có đầu ra xác suất hoặc confidence score có thể đánh giá.
- Có đủ validation để theo dõi confirmation bias.

Nếu baseline gần như ngẫu nhiên hoặc chưa thấy lớp hiếm, pseudo-label có thể khuếch đại sai lầm. Khi đó nên cải thiện nhãn ban đầu, dùng active learning hoặc thử chiến lược khác.

## 6. Consistency regularization

Consistency regularization khai thác ý tưởng rằng dự đoán của mô hình nên ổn định trước những biến đổi nhỏ, hợp lệ của cùng một mẫu. Phương pháp này thường phù hợp khi có augmentation bảo toàn nhãn hoặc có thể tạo hai góc nhìn của cùng dữ liệu.

### 6.1. Ý tưởng

Với một mẫu chưa nhãn $u$, tạo hai biến thể:

$$
u_1=a_1(u),\qquad u_2=a_2(u),
$$

trong đó $a_1,a_2$ là các phép augmentation hoặc nhiễu phù hợp. Mô hình được khuyến khích đưa ra dự đoán nhất quán:

$$
f_\theta(u_1)\approx f_\theta(u_2).
$$

Loss tổng quát:

$$
\mathcal L=
\mathcal L_{\mathrm{sup}}+
\lambda_u\mathcal L_{\mathrm{cons}},
$$

trong đó $\mathcal L_{\mathrm{sup}}$ là loss trên mẫu có nhãn, $\mathcal L_{\mathrm{cons}}$ đo mức không nhất quán trên mẫu chưa nhãn và $\lambda_u$ điều khiển trọng số.

### 6.2. Chọn augmentation bảo toàn nhãn

Augmentation phải thay đổi hình thức mà không làm đổi lớp:

| Dữ liệu | Ví dụ augmentation có thể phù hợp | Rủi ro |
| --- | --- | --- |
| Ảnh | Crop nhẹ, flip nếu nhãn không phụ thuộc hướng, thay đổi sáng/màu vừa phải. | Flip có thể đổi nghĩa với chữ, biển báo hoặc ảnh y khoa định hướng. |
| Văn bản | Dropout embedding, paraphrase được kiểm tra, perturbation nhỏ. | Thay từ đồng nghĩa có thể làm đổi phủ định, thực thể hoặc sắc thái. |
| Âm thanh | Thay đổi gain, noise nhẹ, time shift nhỏ. | Thay đổi tốc độ/pitch có thể làm đổi lớp hoặc danh tính người nói. |
| Chuỗi thời gian | Jitter nhỏ, scaling nhẹ, time masking phù hợp. | Dịch thời gian có thể phá sự kiện ngắn hoặc quan hệ thứ tự. |

Không có augmentation mặc định an toàn cho mọi tập dữ liệu. Cần kiểm tra bằng chuyên gia miền hoặc thử nghiệm trên một tập mẫu đã gán nhãn.

### 6.3. Π-model và Mean Teacher

Các phương pháp consistency có thể dùng hai dự đoán từ các augmentation khác nhau của cùng mẫu.

- **Π-model:** khuyến khích hai dự đoán từ hai lần nhiễu/augmentation nhất quán.
- **Mean Teacher:** dùng một teacher có trọng số là trung bình trượt theo thời gian (EMA) của student để tạo mục tiêu ổn định hơn.

EMA của tham số teacher:

$$
\theta'_t=\alpha\theta'_{t-1}+(1-\alpha)\theta_t,
$$

trong đó $\alpha$ gần 1 giúp teacher thay đổi chậm hơn student.

Teacher không phải oracle; nếu student học sai hoặc dữ liệu ngoài miền, teacher có thể duy trì sai lệch lâu hơn.

### 6.4. FixMatch

FixMatch kết hợp pseudo-label và consistency:

1. Tạo weakly augmented view của mẫu chưa nhãn.
2. Dùng dự đoán trên weak view để tạo pseudo-label.
3. Chỉ giữ pseudo-label nếu confidence vượt ngưỡng.
4. Áp dụng strong augmentation cho cùng mẫu.
5. Huấn luyện dự đoán trên strong view khớp pseudo-label đã chọn.

Phương pháp này cần augmentation weak/strong phù hợp và confidence threshold có ý nghĩa. Với dữ liệu mất cân bằng, pseudo-label có thể nghiêng về lớp phổ biến; cần kiểm tra class distribution và dùng kỹ thuật cân bằng phù hợp.

### 6.5. Khi nào consistency phù hợp?

- Dữ liệu có nhiều biến thể không làm đổi nhãn.
- Có thể tạo augmentation đa dạng nhưng vẫn hợp lệ.
- Mô hình học biểu diễn tốt và có đủ tài nguyên tính toán.
- Có thể theo dõi consistency loss và supervised validation metric.

Không nên dùng augmentation mạnh chỉ để tăng độ khó. Nếu biến đổi làm đổi nhãn, consistency loss sẽ ép mô hình học một ràng buộc sai.

## 7. Graph-based methods: Label Propagation và Label Spreading

Graph-based SSL biểu diễn mỗi mẫu là một nút, nối những mẫu tương tự bằng cạnh có trọng số. Nhãn từ nút đã biết được lan truyền qua đồ thị dựa trên cấu trúc lân cận.

### 7.1. Xây dựng đồ thị

Với $N$ mẫu, tạo ma trận trọng số:

$$
W_{ij}=similarity(x_i,x_j).
$$

Thường đặt $W_{ij}=0$ nếu hai mẫu không thuộc k-nearest neighbors hoặc similarity thấp. Ma trận bậc:

$$
D_{ii}=\sum_j W_{ij}.
$$

Một dạng chuẩn hóa đối xứng:

$$
S=D^{-1/2}WD^{-1/2}.
$$

Đồ thị tốt cần nối các mẫu có khả năng cùng nhãn và tránh nối mạnh qua ranh giới lớp.

### 7.2. Label Propagation

Label Propagation lan truyền nhãn trên đồ thị và giữ cố định nhãn gốc ở các nút đã gán nhãn (hard clamping). Các nút chưa nhãn dần nhận thông tin từ láng giềng.

Một cách nhìn trực quan là các nút chưa nhãn nhận nhãn phổ biến trong vùng đồ thị kết nối với chúng. Nếu đồ thị có cạnh sai giữa hai lớp, nhãn có thể lan qua ranh giới.

### 7.3. Label Spreading

Label Spreading dùng dạng chuẩn hóa đồ thị và soft clamping. Một dạng cập nhật:

$$
F^{(t+1)}=\alpha S F^{(t)}+(1-\alpha)Y,
$$

trong đó $Y$ là ma trận nhãn ban đầu, $F$ là phân phối nhãn đang lan truyền và $\alpha$ điều khiển mức lan truyền so với neo vào nhãn ban đầu.

Alpha lớn tăng ảnh hưởng lan truyền; alpha nhỏ giữ ảnh hưởng nhãn ban đầu nhiều hơn. Cách hiểu chi tiết phụ thuộc chuẩn hóa và triển khai thuật toán.

### 7.4. Khi nào graph-based phù hợp?

- Có dữ liệu vừa phải hoặc có thể xây dựng graph hiệu quả.
- Khoảng cách/lân cận phản ánh tương đồng về nhãn.
- Dữ liệu có cấu trúc mạng tự nhiên, như người dùng–sản phẩm hoặc thực thể liên kết.
- Cần lan truyền nhãn trong một batch dữ liệu đã có sẵn.

### 7.5. Giới hạn

- Xây graph trên dữ liệu lớn có thể tốn bộ nhớ và thời gian.
- KNN hoặc similarity không phù hợp sẽ tạo cạnh sai.
- Một vùng kết nối qua nhiều lớp có thể làm nhãn lan nhầm.
- Lớp hiếm hoặc cụm nhỏ có thể bị nhãn phổ biến lấn át.
- Một số phương pháp mang tính transductive; thêm dữ liệu mới có thể cần xây lại graph.

Nếu quan hệ đồ thị là quan hệ nghiệp vụ thực (ví dụ liên kết giao dịch đã xác minh), nó có thể đáng tin hơn khoảng cách Euclidean trên feature tổng hợp. Nhưng vẫn cần kiểm tra cạnh sai, thời gian và leakage.

## 8. Co-training và multi-view learning

Co-training dùng hai hoặc nhiều view đặc trưng của cùng một mẫu. Mỗi view có một mô hình riêng; mô hình này có thể gán pseudo-label cho những mẫu chưa nhãn mà nó tự tin, sau đó bổ sung cho mô hình ở view khác.

### 8.1. Giả định

Co-training cổ điển thường dựa trên hai giả định:

1. Mỗi view đủ thông tin để dự đoán nhãn tương đối tốt.
2. Các view độc lập có điều kiện theo nhãn hoặc ít nhất có lỗi bổ sung cho nhau.

Ví dụ, phân loại trang web:

- View 1: nội dung văn bản của trang.
- View 2: anchor text và liên kết đến trang.

Hai view có thể cung cấp thông tin khác nhau về chủ đề.

### 8.2. Quy trình

1. Huấn luyện mô hình $f_1$ trên view 1 và $f_2$ trên view 2 bằng labeled set.
2. Mỗi mô hình dự đoán trên unlabeled pool.
3. Chọn các mẫu có confidence cao từ từng view.
4. Mô hình ở view 1 có thể bổ sung pseudo-label cho mô hình view 2 và ngược lại.
5. Lặp lại và theo dõi validation.

### 8.3. Khi nào nên dùng?

- Có nhiều nguồn feature bổ sung, không chỉ hai bản sao gần giống nhau.
- Mỗi view có chất lượng dự đoán hợp lý.
- Sai số giữa các view không hoàn toàn trùng nhau.
- Có thể đồng bộ định danh mẫu giữa các view.

### 8.4. Rủi ro

Nếu hai view cùng dựa trên một tín hiệu sai hoặc có lỗi tương quan mạnh, chúng có thể củng cố lẫn nhau. Một view yếu cũng có thể truyền nhãn sai sang view tốt hơn.

Không nên chia feature tùy tiện thành hai nửa rồi gọi đó là co-training. Cần có lý do miền dữ liệu để xem hai view là những nguồn thông tin bổ sung.

## 9. Semi-supervised SVM và low-density separation

Semi-supervised SVM (S3VM) hoặc transductive SVM mở rộng ý tưởng SVM bằng cách khai thác cả dữ liệu chưa nhãn. Mục tiêu trực giác là tìm ranh giới phân lớp có margin lớn và đi qua vùng mật độ thấp của dữ liệu.

Nếu các lớp tạo thành những cụm tách biệt, ranh giới nằm giữa các cụm có thể hợp lý hơn ranh giới cắt qua vùng nhiều điểm. Tuy nhiên, bài toán tối ưu có thể không lồi hoặc khó giải, nhạy với khởi tạo và tham số.

S3VM đáng cân nhắc khi:

- Feature space có cấu trúc hình học phù hợp.
- Có đủ labeled data để định hướng nhãn.
- Có triển khai đáng tin cậy và khả năng tuning.

Không nên chọn chỉ vì thuật toán dùng cả unlabeled data. Cần so sánh với supervised SVM, self-training và phương pháp khác bằng cùng protocol.

## 10. Chất lượng nhãn, mất cân bằng lớp và dữ liệu ngoài miền

Nhãn ít khiến mỗi sai sót có ảnh hưởng lớn. SSL không tự sửa được nhãn sai; nó có thể nhân rộng sai lệch nếu dùng nhãn đó làm điểm neo.

### 10.1. Nhãn nhiễu

Nếu một số mẫu labeled bị gán sai:

- Supervised baseline có thể học ranh giới sai.
- Self-training có thể dùng dự đoán sai để gán thêm nhiều mẫu.
- Graph propagation có thể lan nhãn sai qua một vùng lân cận.
- Consistency regularization có thể làm mô hình nhất quán với dự đoán sai.

Nên rà soát nhãn có độ bất đồng cao, dùng quy trình adjudication cho trường hợp quan trọng và lưu nguồn gốc/độ tin cậy của nhãn.

### 10.2. Class imbalance

Khi lớp phổ biến chiếm đa số, pseudo-label thường nghiêng về lớp đó. Nếu chọn tất cả mẫu có confidence cao, tập pseudo-label có thể càng mất cân bằng.

Biện pháp:

- Theo dõi số pseudo-label theo lớp qua từng vòng.
- Dùng macro-F1, balanced accuracy và recall từng lớp.
- Đặt ngưỡng theo lớp có kiểm chứng.
- Giới hạn pseudo-label mỗi lớp trong một vòng.
- Dùng class weighting hoặc sampling trên labeled data nếu phù hợp.
- Rà soát mẫu lớp hiếm thay vì chỉ dựa vào confidence.

Không ép số lượng pseudo-label mỗi lớp bằng nhau nếu phân phối tự nhiên không cân bằng và mục tiêu deployment cần phản ánh phân phối đó. Cần phân biệt cân bằng để học với hiệu chỉnh prior lớp.

### 10.3. Lớp mới và open-set data

Unlabeled pool có thể chứa lớp chưa xuất hiện trong labeled set. Bộ phân loại đóng thường buộc mọi mẫu vào một trong các lớp đã biết, tạo pseudo-label tự tin nhưng sai.

Ví dụ, hệ thống phân loại sản phẩm có ba lớp đã biết nhưng dữ liệu mới xuất hiện một loại sản phẩm chưa từng gán nhãn. Mô hình có thể gán nó vào lớp gần nhất với confidence cao.

Có thể kiểm tra:

- Khoảng cách/uncertainty so với dữ liệu labeled.
- Out-of-distribution score hoặc novelty detection.
- Các nhóm pseudo-label mới có feature khác biệt bất thường.
- Mẫu được chuyên gia rà soát và khả năng bổ sung lớp mới.

Không đưa mọi mẫu ngoài miền vào pseudo-label pool như thể chúng thuộc lớp đã biết.

### 10.4. Distribution shift

SSL thường giả định labeled và unlabeled đến từ cùng phân phối hoặc khác biệt có thể xử lý. Nếu unlabeled đến từ miền khác:

- Feature distribution có thể thay đổi.
- Prior class có thể khác.
- Quan hệ feature–label có thể đổi.
- Một số nhóm trong unlabeled không xuất hiện trong labeled.

Hãy so sánh feature distributions, nguồn thu thập, thời gian và tỷ lệ nhóm. Nếu cần, lọc theo miền, thu thập nhãn bổ sung hoặc dùng phương pháp adaptation có thiết kế riêng.

### 10.5. Confidence calibration

Confidence là đầu ra của mô hình, không tự động là xác suất đúng đã hiệu chuẩn. Mô hình có thể dự đoán 0,95 nhưng chỉ đúng 80% trong nhóm dự đoán tương tự.

Có thể đánh giá calibration trên labeled validation bằng reliability diagram, Brier score hoặc expected calibration error. Nếu dùng calibration, fit calibrator chỉ trên dữ liệu validation thích hợp và tránh dùng test để hiệu chỉnh.

### 10.6. Không để dữ liệu chưa nhãn lấn át tín hiệu nhãn

Khi unlabeled lớn hơn labeled rất nhiều, số lượng mẫu chưa nhãn có thể chi phối objective. Với consistency loss hoặc pseudo-label loss, trọng số $\lambda_u$ cần được tăng có kiểm soát, có thể dùng warm-up:

$$
\lambda_u(t)=
\lambda_{\max}\cdot ramp(t),
$$

trong đó $ramp(t)$ tăng dần từ 0 đến 1 theo tiến trình huấn luyện.

Nếu tăng trọng số quá sớm, mô hình còn yếu có thể bị ép theo pseudo-label sai hoặc consistency không phù hợp.

## 11. Quy trình thực nghiệm có kiểm soát

Một quy trình tốt cần làm rõ dữ liệu nào được dùng, ở thời điểm nào và để lựa chọn điều gì.

### 11.1. Các bước khuyến nghị

1. **Xác định mục tiêu:** lớp, đơn vị dự đoán, miền triển khai và chi phí lỗi.
2. **Kiểm tra dữ liệu:** chất lượng, trùng lặp, nhóm, thời gian và phân phối.
3. **Chia dữ liệu:** labeled train, unlabeled pool, labeled validation và test.
4. **Huấn luyện baseline:** chỉ dùng labeled train.
5. **Chọn giả định SSL:** lân cận, augmentation, multi-view hoặc confidence.
6. **Huấn luyện SSL:** chỉ dùng unlabeled pool theo giao thức đã định.
7. **Tuning:** dùng validation để chọn threshold, weight, số vòng và tham số.
8. **So sánh:** đánh giá supervised và SSL trên cùng test.
9. **Phân tích:** metric theo lớp, pseudo-label coverage, error cases và stability.
10. **Quyết định:** giữ SSL chỉ khi lợi ích lặp lại và rủi ro được kiểm soát.

### 11.2. Labeled data budget

Nên thử nhiều tỷ lệ nhãn, ví dụ 1%, 5%, 10%, 20% và 100% của tập phát triển nếu số lượng cho phép. Với mỗi tỷ lệ:

- Giữ test cố định.
- Dùng cùng quy tắc lấy mẫu labeled.
- Giữ unlabeled pool nhất quán hoặc mô tả rõ cách thay đổi.
- Chạy nhiều seed.
- So sánh SSL với supervised baseline cùng ngân sách nhãn.

Learning curve theo label budget cho biết SSL có lợi nhất khi nhãn rất ít hay không còn cải thiện khi đã có nhiều nhãn.

### 11.3. Ablation study

Thay đổi từng thành phần:

- Có/không dùng unlabeled.
- Threshold thấp/cao.
- Số pseudo-label mỗi vòng.
- Có/không calibration.
- Augmentation yếu/mạnh.
- Graph k-neighbors hoặc alpha.
- Có/không class balancing.

Nếu nhiều thành phần thay đổi cùng lúc, khó biết cải thiện hoặc suy giảm đến từ đâu.

### 11.4. Báo cáo pseudo-label

Ngoài metric cuối, báo:

- Tổng số pseudo-label được thêm.
- Tỷ lệ unlabeled được chọn.
- Số lượng theo lớp.
- Confidence distribution.
- Số mẫu bị loại do uncertainty/OOD.
- Độ ổn định của pseudo-label qua vòng.
- Tỷ lệ đúng trên một tập audit được gán nhãn độc lập (nếu có).

Không dùng nhãn test để audit pseudo-label rồi tiếp tục tuning. Nếu cần audit, tạo một tập nhãn kiểm tra riêng hoặc dùng validation đã dành cho mục đích đó.

## 12. Thực hành Python: Self-training với scikit-learn

Ví dụ dưới đây tạo dữ liệu phân loại giả lập. Ta giữ test riêng, chỉ một phần nhỏ của tập phát triển có nhãn, phần còn lại được xem là unlabeled. Một phần labeled được giữ làm validation để chọn threshold; sau đó refit mô hình cuối với labeled development data và unlabeled pool.

~~~python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.svm import SVC
from sklearn.semi_supervised import SelfTrainingClassifier
from sklearn.metrics import (
    balanced_accuracy_score,
    f1_score,
    classification_report,
)

X, y = make_classification(
    n_samples=5000,
    n_features=20,
    n_informative=8,
    n_redundant=5,
    weights=[0.75, 0.25],
    class_sep=1.2,
    flip_y=0.02,
    random_state=42,
)

# Test duoc tach truoc va khong tham gia SSL.
X_dev, X_test, y_dev, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=10,
)

# Chi 20% development duoc xem la co nhan.
X_labeled_pool, X_unlabeled, y_labeled_pool, _y_unlabeled_hidden = (
    train_test_split(
        X_dev,
        y_dev,
        test_size=0.80,
        stratify=y_dev,
        random_state=11,
    )
)

# Tach mot phan labeled lam validation de chon threshold.
X_labeled_train, X_valid, y_labeled_train, y_valid = (
    train_test_split(
        X_labeled_pool,
        y_labeled_pool,
        test_size=0.25,
        stratify=y_labeled_pool,
        random_state=12,
    )
)

# Baseline supervised chi hoc tren labeled train.
supervised = make_pipeline(
    StandardScaler(),
    SVC(
        probability=True,
        class_weight="balanced",
        random_state=42,
    ),
)
supervised.fit(X_labeled_train, y_labeled_train)
baseline_pred = supervised.predict(X_valid)

print("Supervised validation balanced accuracy:",
      balanced_accuracy_score(y_valid, baseline_pred))
print("Supervised validation macro F1:",
      f1_score(y_valid, baseline_pred, average="macro"))

# -1 la quy uoc nhan cho mau chua duoc gan nhan trong sklearn.
X_ssl_train = np.vstack([X_labeled_train, X_unlabeled])
y_ssl_train = np.concatenate([
    y_labeled_train,
    np.full(len(X_unlabeled), -1, dtype=int),
])

threshold_results = []
for threshold in [0.75, 0.85, 0.95]:
    base_estimator = make_pipeline(
        StandardScaler(),
        SVC(
            probability=True,
            class_weight="balanced",
            random_state=42,
        ),
    )
    ssl_model = SelfTrainingClassifier(
        estimator=base_estimator,
        criterion="threshold",
        threshold=threshold,
        max_iter=10,
    )
    ssl_model.fit(X_ssl_train, y_ssl_train)
    valid_pred = ssl_model.predict(X_valid)

    threshold_results.append({
        "threshold": threshold,
        "balanced_accuracy": balanced_accuracy_score(
            y_valid, valid_pred
        ),
        "macro_f1": f1_score(
            y_valid, valid_pred, average="macro"
        ),
        "pseudo_labeled": int(
            np.sum(ssl_model.transduction_[len(y_labeled_train):] != -1)
        ),
        "termination": ssl_model.termination_condition_,
    })

print("Validation comparison:")
for row in threshold_results:
    print(row)

# Chon threshold theo validation metric da xac dinh truoc.
best_row = max(
    threshold_results,
    key=lambda row: row["macro_f1"],
)
best_threshold = best_row["threshold"]

# Refit cuoi: gop labeled train + validation; test van duoc giu rieng.
X_labeled_final = np.vstack([X_labeled_train, X_valid])
y_labeled_final = np.concatenate([y_labeled_train, y_valid])
X_final_ssl = np.vstack([X_labeled_final, X_unlabeled])
y_final_ssl = np.concatenate([
    y_labeled_final,
    np.full(len(X_unlabeled), -1, dtype=int),
])

final_estimator = make_pipeline(
    StandardScaler(),
    SVC(
        probability=True,
        class_weight="balanced",
        random_state=42,
    ),
)
final_ssl = SelfTrainingClassifier(
    estimator=final_estimator,
    criterion="threshold",
    threshold=best_threshold,
    max_iter=10,
)
final_ssl.fit(X_final_ssl, y_final_ssl)

test_pred = final_ssl.predict(X_test)
print("Chosen threshold:", best_threshold)
print("Test balanced accuracy:",
      balanced_accuracy_score(y_test, test_pred))
print("Test macro F1:",
      f1_score(y_test, test_pred, average="macro"))
print(classification_report(y_test, test_pred))

# So sanh voi supervised baseline refit tren tat ca labeled final.
final_supervised = make_pipeline(
    StandardScaler(),
    SVC(
        probability=True,
        class_weight="balanced",
        random_state=42,
    ),
)
final_supervised.fit(X_labeled_final, y_labeled_final)
supervised_test_pred = final_supervised.predict(X_test)
print("Supervised test macro F1:",
      f1_score(y_test, supervised_test_pred, average="macro"))
~~~

### 12.1. Đọc kết quả

- Nhãn -1 biểu thị mẫu chưa nhãn theo API scikit-learn.
- Threshold điều khiển độ tự tin cần có để nhận pseudo-label.
- Validation được dùng chọn threshold; test chỉ được đánh giá sau khi chốt.
- transduction_ chứa nhãn sau quá trình self-training; đếm số nhãn khác -1 giúp xem coverage.
- So sánh macro-F1 và balanced accuracy để tránh chỉ nhìn accuracy khi lớp không cân bằng.
- Kết quả dữ liệu giả lập không đại diện cho hiệu năng của một bài toán thực tế.

SelfTrainingClassifier cần estimator hỗ trợ predict_proba hoặc decision_function, tùy criterion. Ví dụ dùng SVC với probability=True. Tên tham số API có thể khác ở phiên bản scikit-learn cũ; hãy đối chiếu phiên bản đang cài.

### 12.2. Lưu ý về preprocessing

Pipeline StandardScaler được fit bên trong estimator để tránh fit scaler riêng trên validation/test. Trong SSL, có thể dùng feature unlabeled cho một số bước preprocessing không giám sát nếu giao thức cho phép, nhưng cần ghi rõ. Không dùng nhãn ẩn của unlabeled pool để chọn scaler hoặc tham số.

## 13. Thực hành Python: Label Spreading

Ví dụ tiếp theo minh họa graph-based SSL với LabelSpreading. Các điểm labeled và unlabeled được đưa vào cùng đồ thị; validation và test giữ riêng. Mô hình được đánh giá trên validation để xem cấu hình graph, sau đó đánh giá cuối trên test.

~~~python
import numpy as np
from sklearn.datasets import make_moons
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.semi_supervised import LabelSpreading
from sklearn.metrics import balanced_accuracy_score, f1_score

X, y = make_moons(
    n_samples=2500,
    noise=0.12,
    random_state=42,
)

X_dev, X_test, y_dev, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=10,
)

# Chi mot phan nho development co nhan.
X_labeled_pool, X_unlabeled, y_labeled_pool, _ = (
    train_test_split(
        X_dev,
        y_dev,
        test_size=0.85,
        stratify=y_dev,
        random_state=11,
    )
)

X_labeled_train, X_valid, y_labeled_train, y_valid = (
    train_test_split(
        X_labeled_pool,
        y_labeled_pool,
        test_size=0.25,
        stratify=y_labeled_pool,
        random_state=12,
    )
)

X_graph = np.vstack([X_labeled_train, X_unlabeled])
y_graph = np.concatenate([
    y_labeled_train,
    np.full(len(X_unlabeled), -1, dtype=int),
])

# Scaling fit tren graph training pool, khong fit tren validation/test.
scaler = StandardScaler()
X_graph_scaled = scaler.fit_transform(X_graph)
X_valid_scaled = scaler.transform(X_valid)
X_test_scaled = scaler.transform(X_test)

label_spreading = LabelSpreading(
    kernel="knn",
    n_neighbors=10,
    alpha=0.2,
    max_iter=50,
)
label_spreading.fit(X_graph_scaled, y_graph)

valid_pred = label_spreading.predict(X_valid_scaled)
print("Validation balanced accuracy:",
      balanced_accuracy_score(y_valid, valid_pred))
print("Validation macro F1:",
      f1_score(y_valid, valid_pred, average="macro"))

test_pred = label_spreading.predict(X_test_scaled)
print("Test balanced accuracy:",
      balanced_accuracy_score(y_test, test_pred))
print("Test macro F1:",
      f1_score(y_test, test_pred, average="macro"))

# So sanh voi supervised baseline tren cung labeled train.
from sklearn.neighbors import KNeighborsClassifier

supervised_scaler = StandardScaler()
X_labeled_supervised = supervised_scaler.fit_transform(
    X_labeled_train
)
X_test_supervised = supervised_scaler.transform(X_test)
supervised_knn = KNeighborsClassifier(n_neighbors=10)
supervised_knn.fit(
    X_labeled_supervised,
    y_labeled_train,
)
baseline_pred = supervised_knn.predict(X_test_supervised)
print("Supervised KNN test macro F1:",
      f1_score(y_test, baseline_pred, average="macro"))
~~~

### 13.1. Đọc kết quả và giới hạn

- LabelSpreading dùng graph neighborhood để truyền nhãn từ các điểm đã biết sang vùng lân cận.
- n_neighbors điều khiển số láng giềng trong graph; quá nhỏ có thể làm graph rời rạc, quá lớn có thể nối qua ranh giới lớp.
- alpha điều khiển mức lan truyền so với nhãn ban đầu.
- Validation và test không tham gia fit graph trong ví dụ này.
- Hàm predict của scikit-learn cung cấp dự đoán cho điểm mới dựa trên mô hình đã fit; phương pháp cốt lõi vẫn dựa trên graph được xây từ tập fit.
- So sánh với KNN supervised giúp xem lợi ích đến từ nhãn unlabeled hay chỉ từ cấu trúc lân cận.

Ví dụ hai nửa mặt trăng tạo cấu trúc manifold dễ nhìn. Dữ liệu thực tế có thể nhiều chiều, nhiều lớp chồng lấn hoặc khoảng cách không phản ánh nhãn; không suy rộng kết quả mô phỏng sang mọi miền.

## 14. So sánh các chiến lược và chọn phương án

### 14.1. Bảng lựa chọn chi tiết

| Chiến lược | Tín hiệu cần có | Ưu điểm | Rủi ro/công sức |
| --- | --- | --- | --- |
| Self-training | Mô hình ban đầu có dự đoán tin cậy | Dễ tích hợp classifier hiện có; có thể inductive | Confirmation bias, confidence sai calibration, lớp phổ biến lấn át. |
| Consistency | Augmentation giữ nhãn, mô hình học biểu diễn | Khai thác nhiều unlabeled; phù hợp ảnh/văn bản/âm thanh | Cần huấn luyện phức tạp; augmentation sai gây hại. |
| Label Propagation/Spreading | Graph neighborhood có ý nghĩa | Trực quan, tận dụng quan hệ giữa mẫu | Tốn bộ nhớ; nhãn lan qua cạnh sai; thường transductive. |
| Co-training | Nhiều view bổ sung và lỗi không trùng nhau | Khai thác nguồn thông tin khác nhau | Khó thỏa giả định độc lập; hai mô hình có thể củng cố lỗi. |
| Semi-supervised SVM | Ranh giới nên đi qua vùng mật độ thấp | Khai thác cấu trúc hình học | Tối ưu và tuning khó; nhạy với cấu trúc dữ liệu. |

### 14.2. Ví dụ chọn theo loại dữ liệu

**Ảnh sản phẩm:** nếu có augmentation như crop/brightness giữ nhãn và mô hình CNN/ViT đã học biểu diễn tốt, consistency hoặc FixMatch là ứng viên. Nếu chỉ có một classifier baseline và xác suất đã được kiểm tra, self-training cũng có thể là baseline SSL dễ thử.

**Văn bản:** nếu có embedding tốt, có thể thử self-training hoặc graph-based methods trên embedding. Nếu có hai view như nội dung và metadata/liên kết, co-training có thể phù hợp nhưng cần kiểm tra hai view không chỉ sao chép cùng một tín hiệu.

**Dữ liệu bảng:** self-training là điểm bắt đầu thực tế nếu classifier có xác suất đủ tin cậy. Graph-based có thể hữu ích khi số mẫu vừa phải và khoảng cách sau preprocessing phản ánh nhãn. Consistency cần thiết kế augmentation đặc thù cột, không nên thêm noise tùy tiện.

**Mạng liên kết:** label propagation có thể tận dụng cấu trúc node-edge tự nhiên, nhưng cần kiểm tra cạnh có quan hệ với nhãn hay chỉ phản ánh mức độ phổ biến.

**Chuỗi thời gian:** cần split theo thời gian, augmentation giữ cấu trúc và ngữ cảnh. Không trộn tương lai vào quá khứ khi tạo pseudo-label hoặc graph.

### 14.3. Một trình tự thử nghiệm gọn

1. Supervised baseline với ngân sách nhãn hiện có.
2. Kiểm tra chất lượng và phân phối unlabeled.
3. Self-training với threshold bảo thủ nếu baseline đủ tốt.
4. Thử consistency nếu có augmentation hợp lệ.
5. Thử graph-based nếu có cấu trúc lân cận đáng tin.
6. Chỉ thử co-training khi thực sự có nhiều view bổ sung.
7. Chạy ablation và nhiều seed; giữ phương pháp có lợi ích lặp lại trên validation/test.

Không cần triển khai tất cả phương pháp. Chọn hai hoặc ba ứng viên có giả định phù hợp nhất sẽ giúp thực nghiệm dễ kiểm soát hơn.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng SSL chỉ vì unlabeled nhiều | Dữ liệu không phù hợp có thể làm giảm hiệu năng. | Kiểm tra giả định và phân phối trước. |
| Không có supervised baseline | Không biết SSL có thực sự giúp ích. | So sánh trên cùng test và ngân sách nhãn. |
| Dùng test để chọn threshold hoặc pseudo-label | Test bị rò rỉ vào tuning. | Chọn bằng validation, giữ test độc lập. |
| Confidence cao được xem là nhãn đúng | Mô hình có thể overconfident. | Kiểm tra calibration và audit mẫu. |
| Chọn quá nhiều pseudo-label sớm | Confirmation bias lan rộng. | Dùng threshold bảo thủ, batch nhỏ và theo dõi từng vòng. |
| Pseudo-label chỉ thuộc lớp phổ biến | Lớp hiếm bị bỏ qua hoặc suy giảm recall. | Theo dõi theo lớp, điều chỉnh threshold có kiểm chứng. |
| Unlabeled chứa lớp mới nhưng bị ép vào lớp cũ | Tạo pseudo-label sai tự tin. | Kiểm tra OOD/novelty và quy trình thêm lớp. |
| Augmentation làm đổi nhãn | Consistency ép mô hình theo mục tiêu sai. | Xác minh augmentation với dữ liệu và chuyên gia. |
| Chia feature tùy tiện rồi gọi co-training | Hai view không đủ độc lập/bổ sung. | Xác định view theo cấu trúc miền. |
| Graph nối các lớp khác nhau | Nhãn lan qua ranh giới sai. | Kiểm tra metric, kNN, graph sparsity và nhãn audit. |
| Dùng random split cho dữ liệu thời gian/nhóm | Validation/test lạc quan do leakage. | Dùng time/group split đúng deployment. |
| Gộp validation vào unlabeled pool trong lúc tuning | Validation không còn độc lập. | Giữ validation tách riêng đến khi chốt cấu hình. |
| Chỉ báo metric tổng | Che khuất lớp hiếm hoặc nhóm yếu. | Báo macro metric và kết quả theo lớp/nhóm. |
| So sánh mô hình với ngân sách nhãn khác nhau | Kết luận không công bằng. | Giữ label budget và split nhất quán. |
| Không theo dõi pseudo-label coverage | Không biết mô hình đã dùng bao nhiêu dữ liệu chưa nhãn. | Báo tỷ lệ và số lượng theo lớp, confidence. |
| Không thử nhiều seed | Cải thiện có thể do may rủi của một lần chạy. | Báo trung bình/độ lệch và kết quả từng seed. |

## 16. Bài tập tự luyện

### Bài 1 — Chọn phương pháp

Một nhóm có 2.000 ảnh đã gán nhãn và 100.000 ảnh chưa gán nhãn. Có thể tạo crop, flip và thay đổi độ sáng mà không đổi lớp.

a. Hai chiến lược SSL nào đáng thử?

b. Điều gì cần kiểm tra trước khi dùng pseudo-label?

c. Khi nào flip không còn là augmentation an toàn?

### Bài 2 — Giả định cluster

Một tập dữ liệu có hai cụm hình học rõ, nhưng mỗi cụm chứa cả hai lớp nhãn với tỷ lệ gần 50/50.

a. Cluster assumption có phù hợp không?

b. Label propagation có thể gặp vấn đề gì?

c. Cần kiểm tra feature hoặc biểu diễn nào?

### Bài 3 — Confirmation bias

Một mô hình ban đầu có recall lớp B thấp. Self-training chỉ chọn pseudo-label có confidence trên 0,9 và gần như tất cả đều thuộc lớp A.

a. Vì sao ngưỡng cao vẫn không đảm bảo pseudo-label hữu ích?

b. Nêu ba biện pháp để kiểm soát thiên lệch.

### Bài 4 — Thiết kế split

Một khách hàng có nhiều phiên truy cập theo tháng. Mục tiêu là dự đoán nhãn cho khách hàng mới.

a. Vì sao split ngẫu nhiên theo phiên có thể leakage?

b. Nên chia dữ liệu theo đơn vị nào?

c. Tập validation có được đưa vào unlabeled pool trong lúc tuning không?

### Bài 5 — Chọn threshold

Hai threshold pseudo-label có kết quả:

| Threshold | Coverage unlabeled | Macro-F1 validation |
| ---: | ---: | ---: |
| 0,70 | 75% | 0,78 |
| 0,90 | 28% | 0,82 |

a. Threshold nào có macro-F1 validation cao hơn?

b. Vì sao không nên chỉ chọn threshold có coverage lớn?

c. Cần kiểm tra thêm điều gì trước khi chốt?

### Bài 6 — Co-training

Một hệ thống phân loại trang web có view nội dung và view liên kết. Hai mô hình thường đồng ý nhưng cùng sai trên các trang spam được tạo tự động.

a. Giả định nào của co-training có thể bị vi phạm?

b. Vì sao đồng thuận không đủ chứng minh nhãn đúng?

c. Nêu một cách audit.

### Bài 7 — Graph-based

Label Spreading có kết quả tốt trên dữ liệu train graph nhưng kém trên các mẫu tương lai.

a. Điều này có thể phản ánh giới hạn nào?

b. Nêu hai thay đổi cần kiểm tra.

c. Vì sao phải phân biệt transductive và inductive?

### Bài 8 — Đánh giá SSL

Supervised baseline macro-F1 = 0,78; SSL đạt 0,80 trên một seed nhưng 0,76 và 0,77 ở hai seed khác.

a. Có đủ bằng chứng SSL tốt hơn không?

b. Nên báo cáo thống kê nào?

c. Cần kiểm tra thêm yếu tố nào ngoài macro-F1?

### Bài 9 — Khi không nên dùng SSL

Unlabeled pool được thu thập từ một quốc gia mới, trong khi labeled data chỉ đến từ một quốc gia cũ. Các feature và prior class có thể khác.

a. Rủi ro chính là gì?

b. Vì sao pseudo-label có thể sai tự tin?

c. Đề xuất cách xử lý trước khi triển khai SSL.

### Gợi ý tự đối chiếu

1. (a) Consistency/FixMatch và self-training là hai ứng viên. (b) Kiểm tra supervised baseline, class coverage, phân phối và calibration. (c) Flip không an toàn khi hướng/chiều ảnh mang ý nghĩa như chữ, biển báo hoặc ảnh định hướng y khoa.
2. (a) Không phù hợp vì mỗi cụm chứa cả hai lớp. (b) Nhãn có thể lan theo cụm hình học nhưng không theo ranh giới lớp. (c) Kiểm tra embedding, feature có liên hệ với nhãn và cấu trúc manifold khác.
3. (a) Mô hình có thể overconfident và bỏ sót lớp B. (b) Theo dõi pseudo-label theo lớp, audit mẫu, threshold theo lớp có kiểm chứng, class weighting hoặc active learning.
4. (a) Phiên của cùng khách hàng xuất hiện cả hai tập. (b) Group split theo customer ID. (c) Không; giữ validation tách riêng khi tuning để đánh giá không thiên lệch.
5. (a) 0,90 đạt macro-F1 0,82. (b) Coverage lớn có thể thêm nhiều nhãn sai. (c) Xem metric theo lớp, pseudo-label distribution, calibration, nhiều seed và test cuối.
6. (a) Hai view không còn lỗi bổ sung/độc lập có điều kiện. (b) Hai mô hình có thể cùng học tín hiệu spam sai. (c) Audit mẫu đồng thuận, đặc biệt nhóm spam và các nguồn dữ liệu khác.
7. (a) Có thể graph chỉ phù hợp transductive hoặc quan hệ lân cận không tổng quát hóa. (b) Kiểm tra metric/kNN, distribution shift, cách predict điểm mới và split theo thời gian. (c) Hai thiết lập cho phép thông tin đầu vào khác nhau khi huấn luyện.
8. (a) Chưa; một seed tốt nhưng hai seed kém hơn baseline. (b) Báo trung bình, độ lệch chuẩn, từng seed và khoảng tin cậy nếu phù hợp. (c) Xem per-class recall, calibration, pseudo-label coverage và stability.
9. (a) Distribution shift/domain shift. (b) Mô hình bị buộc dự đoán theo lớp cũ và confidence không phản ánh độ đúng ngoài miền. (c) Thu thập nhãn đại diện, kiểm tra feature/prior shift, lọc hoặc thích nghi miền và đánh giá trên test từ quốc gia mới.

## 17. Checklist lựa chọn chiến lược SSL

- [ ] Đã xác định mục tiêu dự đoán, đơn vị và miền triển khai?
- [ ] Đã kiểm tra chất lượng, trùng lặp và phân phối labeled/unlabeled?
- [ ] Labeled set có đại diện các lớp và nhóm quan trọng?
- [ ] Đã xem smoothness, cluster hoặc manifold assumption có phù hợp?
- [ ] Đã có supervised baseline với cùng ngân sách nhãn?
- [ ] Đã chọn chiến lược theo cấu trúc dữ liệu và giả định?
- [ ] Pseudo-label threshold được chọn trên validation?
- [ ] Đã theo dõi coverage và phân phối pseudo-label theo lớp?
- [ ] Đã kiểm tra calibration, OOD và lớp mới?
- [ ] Augmentation có giữ nguyên nhãn?
- [ ] Graph neighborhood hoặc multi-view có ý nghĩa miền?
- [ ] Validation và test không bị dùng làm dữ liệu huấn luyện ngoài giao thức đã công bố?
- [ ] Split phù hợp nhóm/thời gian và mục tiêu deployment?
- [ ] Đã so sánh nhiều seed, label budget và ablation?
- [ ] Đã báo metric theo lớp và phân tích lỗi?
- [ ] Có cơ chế rà soát, sửa hoặc loại pseudo-label sai?
- [ ] Có tiêu chí dừng nếu SSL không cải thiện?

## 18. Tổng kết

Học bán giám sát kết hợp một tập nhỏ có nhãn với một tập lớn chưa nhãn. Nó có thể cải thiện khả năng học khi cấu trúc của dữ liệu chưa nhãn liên quan đến nhãn, chẳng hạn theo giả định smoothness, cluster hoặc manifold. Nếu các giả định này sai, unlabeled data có thể làm mô hình kém hơn.

Self-training dùng pseudo-label từ mô hình hiện tại; consistency regularization yêu cầu dự đoán ổn định qua augmentation; graph-based methods lan truyền nhãn theo lân cận; co-training tận dụng nhiều view bổ sung; semi-supervised SVM tìm ranh giới qua vùng mật độ thấp. Mỗi chiến lược có điều kiện phù hợp và rủi ro riêng.

Hãy bắt đầu bằng supervised baseline, kiểm tra phân phối và chất lượng nhãn, chia labeled train/unlabeled/validation/test đúng mục tiêu, rồi thử một số phương pháp có giả định phù hợp. Theo dõi pseudo-label theo lớp, calibration, OOD, metric validation và độ ổn định qua nhiều seed. Test chỉ được dùng cho đánh giá cuối theo giao thức đã xác định.

**Nhiều dữ liệu chưa gán nhãn chỉ có giá trị khi cấu trúc của chúng cung cấp tín hiệu phù hợp cho nhiệm vụ. Lựa chọn chiến lược SSL là lựa chọn giả định cần kiểm chứng, không phải mặc định rằng dữ liệu nhiều hơn sẽ tạo mô hình tốt hơn.**
