# So sánh cập nhật tăng dần với huấn luyện lại trên cửa sổ dữ liệu gần nhất khi xảy ra concept drift

Một mô hình học máy thường được huấn luyện trên dữ liệu lịch sử rồi đưa vào vận hành. Nhưng trong thực tế, hành vi người dùng, quy trình kinh doanh, thiết bị, thị trường và cách thu thập dữ liệu có thể thay đổi. Khi quan hệ giữa đặc trưng đầu vào và nhãn mục tiêu thay đổi, mô hình cũ có thể suy giảm dù dữ liệu đầu vào vẫn có vẻ hợp lệ. Hiện tượng này được gọi là **concept drift**.

Khi phát hiện mô hình suy giảm, có hai cách cập nhật thường gặp:

- **Cập nhật tăng dần (incremental/online learning):** tiếp tục cập nhật tham số từ các batch dữ liệu mới, thường không cần huấn luyện lại từ đầu trên toàn bộ dữ liệu.
- **Huấn luyện lại trên cửa sổ gần nhất (recent-window retraining):** tạo tập huấn luyện từ một khoảng dữ liệu mới nhất rồi fit lại mô hình, thường bắt đầu từ trạng thái tham số mới.

Cập nhật tăng dần có thể phản ứng nhanh và tiết kiệm chi phí khi dữ liệu đến liên tục, nhưng dễ tích lũy sai lệch nếu cập nhật quá chậm, dữ liệu mới nhiễu hoặc mô hình quên kiến thức cũ không kiểm soát. Huấn luyện lại trên cửa sổ gần nhất tập trung vào chế độ hiện tại, nhưng cần đủ nhãn mới, chi phí fit lại và lựa chọn độ dài cửa sổ hợp lý. Không có phương pháp nào luôn tốt hơn; quyết định phụ thuộc tốc độ drift, độ trễ nhãn, tính lặp lại của các chế độ, chi phí tính toán và yêu cầu vận hành.

Trong module AI_MACHINE_LEARNING, bài học này giúp người học chuyển khái niệm concept drift thành một chính sách cập nhật có thể kiểm chứng: nhận diện loại drift, chọn incremental learning hay rolling-window retraining, đánh giá theo thời gian, theo dõi metric và đặt điều kiện dừng/rollback.

Sau bài học, người học có thể:

1. Phân biệt concept drift với data drift và thay đổi prior lớp.
2. Mô tả sudden, gradual, incremental và recurring drift.
3. Giải thích cơ chế cập nhật tăng dần và huấn luyện lại trên cửa sổ gần nhất.
4. So sánh khả năng thích nghi, forgetting, chi phí và yêu cầu nhãn của hai phương pháp.
5. Chọn độ dài cửa sổ và tốc độ cập nhật theo đặc điểm drift.
6. Thiết kế prequential evaluation và temporal validation để đo khả năng thích nghi.
7. Theo dõi metric tổng thể, metric theo lớp và drift detector.
8. Dùng scikit-learn partial_fit cho cập nhật tăng dần.
9. Xây dựng workflow huấn luyện lại trên rolling window.
10. Thiết kế chính sách hybrid, checkpoint, stopping và rollback.

## 1. Concept drift là gì?

### 1.1. Phân phối dữ liệu có thể thay đổi

Trong học có giám sát, dữ liệu thường được mô tả bởi phân phối chung:

\[
P_t(X,Y),
\]

trong đó X là đặc trưng, Y là nhãn và chỉ số t biểu thị thời điểm hoặc giai đoạn.

Concept drift theo nghĩa rộng xảy ra khi quan hệ dự đoán thay đổi theo thời gian, đặc biệt là:

\[
P_t(Y\mid X)\ne P_{t+\Delta}(Y\mid X).
\]

Ví dụ, trước đây một hành vi mua hàng thường báo hiệu khách hàng sẽ gia hạn dịch vụ; sau khi thay đổi chính sách giá, cùng hành vi đó có thể không còn mang ý nghĩa tương tự.

### 1.2. Phân biệt data drift, prior shift và concept drift

Các thay đổi thường gặp:

- **Covariate/data drift:** phân phối đặc trưng thay đổi, \(P(X)\) khác đi. Ví dụ, người dùng mới đến từ một khu vực khác hoặc cảm biến được thay thế.
- **Label/prior shift:** tỷ lệ lớp thay đổi, \(P(Y)\) thay đổi, trong khi \(P(X\mid Y)\) có thể tương đối ổn định.
- **Concept drift:** quan hệ giữa X và Y thay đổi, \(P(Y\mid X)\) khác đi.

Các loại thay đổi có thể cùng xảy ra. Data drift không tự động chứng minh concept drift: phân phối X có thể thay đổi nhưng mô hình vẫn dự đoán tốt. Ngược lại, concept drift có thể xảy ra mà thống kê biên của X ít thay đổi.

### 1.3. Vì sao mô hình suy giảm?

Mô hình học các quan hệ từ dữ liệu quá khứ. Khi môi trường thay đổi:
- Trọng số hoặc ranh giới quyết định cũ không còn phù hợp.
- Một số đặc trưng mất ý nghĩa hoặc mang ý nghĩa mới.
- Tỷ lệ lớp thay đổi làm threshold và calibration lệch.
- Các nhóm dữ liệu mới chưa xuất hiện trong train.
- Nhãn có thể đến chậm, khiến mô hình tiếp tục dùng thông tin cũ.

Một mô hình có accuracy cao ở giai đoạn trước không bảo đảm vẫn tốt ở giai đoạn hiện tại.

## 2. Các dạng concept drift

### 2.1. Sudden drift

Quan hệ giữa X và Y thay đổi nhanh tại một thời điểm. Ví dụ, hệ thống chống gian lận phải thích nghi sau khi một phương thức tấn công mới xuất hiện.

Đặc điểm:
- Mô hình cũ có thể suy giảm đột ngột.
- Cửa sổ gần nhất nhanh chóng trở nên quan trọng.
- Cần phát hiện sớm và có đủ nhãn mới để cập nhật.
- Cần cân nhắc rollback hoặc chuyển sang mô hình dự phòng nếu rủi ro cao.

### 2.2. Gradual drift

Phân phối cũ và mới cùng tồn tại trong một khoảng thời gian; tỷ lệ dữ liệu từ chế độ mới tăng dần. Ví dụ, khách hàng chuyển dần sang một kênh mua hàng mới.

Mô hình cần thích nghi từ từ. Cập nhật tăng dần hoặc cửa sổ trượt có thể phù hợp, nhưng cần theo dõi cả nhóm cũ và nhóm mới để tránh hy sinh một nhóm quan trọng.

### 2.3. Incremental drift

Quan hệ thay đổi liên tục từng bước nhỏ. Ví dụ, hành vi tiêu dùng thay đổi dần theo mùa, giá hoặc xu hướng. Nếu chỉ phát hiện drift bằng ngưỡng thay đổi lớn, hệ thống có thể nhận ra quá muộn.

Cập nhật thường xuyên, weighting theo độ mới hoặc cửa sổ trượt có thể hữu ích.

### 2.4. Recurring drift

Một chế độ cũ quay trở lại, chẳng hạn nhu cầu theo mùa hoặc hành vi cuối tuần. Nếu chỉ giữ dữ liệu mới nhất, mô hình có thể quên chế độ sẽ quay lại.

Có thể giữ replay buffer theo mùa, lưu checkpoint theo chế độ hoặc dùng ensemble gồm mô hình chuyên biệt.

### 2.5. Drift không đồng nghĩa với lỗi dữ liệu

Một đột biến trong metric có thể do:
- Pipeline thay đổi schema hoặc đơn vị.
- Thiếu dữ liệu hoặc lỗi join.
- Nhãn bị trễ hoặc thay đổi định nghĩa.
- Một chiến dịch đặc biệt tạo ra mẫu tạm thời.
- Thay đổi thật trong hành vi hoặc quan hệ X–Y.

Trước khi cập nhật mô hình, cần kiểm tra chất lượng dữ liệu và định nghĩa nhãn. Huấn luyện lại trên dữ liệu lỗi chỉ làm mô hình học lỗi nhanh hơn.

## 3. Cập nhật tăng dần (incremental learning)

### 3.1. Ý tưởng

Mô hình nhận dữ liệu theo batch hoặc từng mẫu. Khi nhãn mới có sẵn, thuật toán cập nhật tham số từ batch đó:

\[
\theta_{t+1}=
\theta_t-\eta_t\nabla_\theta
\mathcal{L}(B_t;\theta_t),
\]

trong đó:
- \(\theta_t\): tham số hiện tại.
- \(B_t\): batch dữ liệu mới.
- \(\eta_t\): learning rate.
- \(\mathcal{L}\): loss trên batch.

Đây là dạng minh họa cho cập nhật gradient. Các thuật toán incremental khác có thể cập nhật thống kê hoặc cấu trúc mô hình theo cơ chế riêng.

### 3.2. Online và mini-batch learning

- **Online learning:** cập nhật sau từng mẫu hoặc luồng mẫu nhỏ.
- **Mini-batch learning:** gom một nhóm mẫu rồi cập nhật.
- **Periodic incremental update:** cập nhật theo lịch, ví dụ mỗi giờ hoặc mỗi ngày.

Batch nhỏ giúp phản ứng nhanh nhưng gradient nhiễu hơn. Batch lớn ổn định hơn nhưng cần chờ dữ liệu và nhãn.

### 3.3. Ưu điểm

- Không cần fit lại toàn bộ dữ liệu lịch sử.
- Có thể cập nhật thường xuyên khi nhãn đến liên tục.
- Bộ nhớ và chi phí mỗi lần cập nhật có thể thấp.
- Phù hợp với luồng dữ liệu lớn hoặc dữ liệu không thể lưu toàn bộ.
- Có thể thích nghi dần với gradual/incremental drift.

### 3.4. Hạn chế

- Mô hình có thể quên chế độ cũ.
- Một batch nhãn sai hoặc không đại diện có thể đẩy tham số theo hướng xấu.
- Learning rate quá nhỏ khiến thích nghi chậm; quá lớn gây dao động.
- Preprocessing online cần nhất quán với hệ tọa độ đặc trưng mà mô hình đã học.
- Không phải mọi estimator đều hỗ trợ cập nhật tăng dần.
- Việc cập nhật liên tục khiến khó tái lập nếu không lưu dữ liệu, thứ tự batch và phiên bản mô hình.

### 3.5. Partial fit không phải huấn luyện lại

Trong scikit-learn, một số estimator hỗ trợ phương thức partial_fit. Mỗi lần gọi cập nhật mô hình trên batch được cung cấp; trạng thái trước đó được giữ lại theo thuật toán. Với SGDClassifier, một lần partial_fit thường thực hiện một lượt học trên batch hiện tại, không tương đương fit lại toàn bộ lịch sử.

Lần gọi đầu tiên thường cần khai báo toàn bộ classes có thể xuất hiện. Nếu lớp mới xuất hiện mà chưa có trong danh sách lớp ban đầu, cần xử lý theo thiết kế của estimator hoặc xây dựng lại mô hình phù hợp.

## 4. Huấn luyện lại trên cửa sổ dữ liệu gần nhất

### 4.1. Ý tưởng rolling window

Thay vì giữ toàn bộ lịch sử, hệ thống chỉ dùng dữ liệu trong khoảng gần nhất:

\[
D_t^{(W)}=
\{(x_i,y_i):t-W < time_i\le t\},
\]

với W là độ dài cửa sổ theo thời gian.

Mỗi lần đến lịch retrain:
1. Lấy dữ liệu có nhãn trong cửa sổ gần nhất.
2. Kiểm tra chất lượng và phân phối lớp.
3. Fit preprocessing trên cửa sổ đó.
4. Khởi tạo hoặc clone estimator.
5. Huấn luyện từ đầu trên cửa sổ.
6. Đánh giá trên validation nằm sau cửa sổ train.
7. Chỉ triển khai nếu đạt tiêu chí đã định trước.

### 4.2. Ưu điểm

- Tập huấn luyện tập trung vào chế độ gần đây.
- Dữ liệu cũ tự rời khỏi cửa sổ, tạo cơ chế quên có kiểm soát.
- Có thể fit lại preprocessing khi phân phối đặc trưng thay đổi.
- Dễ tạo một pipeline nhất quán và tái lập từ tập dữ liệu cụ thể.
- Có thể dùng với estimator không hỗ trợ partial_fit.

### 4.3. Hạn chế

- Cần lưu và truy xuất dữ liệu trong cửa sổ.
- Chi phí fit lại có thể cao, nhất là với mô hình lớn.
- Nếu nhãn đến chậm, cửa sổ mới nhất có thể chưa đủ nhãn.
- Cửa sổ quá ngắn làm mất mẫu hiếm hoặc chế độ recurring.
- Cửa sổ quá dài giữ quá nhiều dữ liệu lỗi thời.
- Mỗi lần fit lại có thể tạo biến động lớn về tham số và dự đoán.

### 4.4. Cửa sổ theo số mẫu và theo thời gian

Cửa sổ 10.000 mẫu không tương đương 30 ngày nếu tốc độ dữ liệu thay đổi. Chọn:
- **Count-based window:** giữ N quan sát mới nhất.
- **Time-based window:** giữ dữ liệu trong W ngày/tuần/tháng gần nhất.

Nếu tốc độ đến dữ liệu không đều hoặc có mùa vụ, time-based window thường dễ gắn với ý nghĩa nghiệp vụ hơn.

## 5. So sánh hai chiến lược

| Tiêu chí | Cập nhật tăng dần | Huấn luyện lại trên cửa sổ gần nhất |
| --- | --- | --- |
| Dữ liệu mỗi lần học | Batch mới | Toàn bộ dữ liệu trong cửa sổ |
| Trạng thái tham số | Giữ và cập nhật tiếp | Thường khởi tạo lại rồi fit |
| Tốc độ thích nghi | Phụ thuộc learning rate và tần suất batch | Phụ thuộc lịch retrain và độ dài cửa sổ |
| Quên dữ liệu cũ | Không tự nhiên nếu không có forgetting/weighting | Dữ liệu cũ rời khỏi cửa sổ |
| Chi phí mỗi lần | Thường thấp hơn | Có thể cao hơn do fit lại |
| Yêu cầu lưu dữ liệu | Có thể chỉ cần batch/replay nhỏ | Cần giữ dữ liệu cửa sổ |
| Preprocessing | Phải giữ nhất quán khi cập nhật | Có thể fit lại trên cửa sổ |
| Estimator hỗ trợ | Cần API incremental | Dùng được với nhiều estimator |
| Recurring drift | Cần replay hoặc memory | Cần cửa sổ dài hơn hoặc lưu dữ liệu theo mùa |
| Tính tái lập | Phải lưu thứ tự batch và checkpoint | Dễ tái lập từ snapshot cửa sổ nếu dữ liệu được version |

Không thể kết luận incremental luôn nhanh hơn hoặc rolling window luôn thích nghi tốt hơn. Mô hình, kích thước dữ liệu, tần suất cập nhật và độ trễ nhãn có thể làm thay đổi kết quả.

## 6. Stability–plasticity và catastrophic forgetting

### 6.1. Stability–plasticity trade-off

Một hệ thống học liên tục cần cân bằng:
- **Stability:** giữ kiến thức hữu ích đã học.
- **Plasticity:** thay đổi đủ nhanh để thích nghi với môi trường mới.

Learning rate thấp hoặc regularization mạnh thường giữ mô hình ổn định hơn nhưng có thể phản ứng chậm. Learning rate cao hoặc cửa sổ rất ngắn giúp thích nghi nhanh nhưng dễ quên cấu trúc cũ.

### 6.2. Catastrophic forgetting

Catastrophic forgetting là hiện tượng mô hình học nhiệm vụ hoặc chế độ mới làm suy giảm mạnh khả năng trên chế độ cũ. Điều này đặc biệt đáng chú ý khi dữ liệu mới không đại diện cho tất cả nhóm cần phục vụ.

Ví dụ, mô hình phân loại giao dịch được cập nhật liên tục trên một chiến dịch mới có thể học tốt kiểu giao dịch trong chiến dịch nhưng giảm khả năng nhận diện gian lận thuộc kiểu cũ.

### 6.3. Replay buffer

Giữ một tập nhỏ đại diện cho dữ liệu cũ rồi trộn với batch mới:

\[
B_t^{train}=B_t^{new}\cup B_t^{replay}.
\]

Replay giúp duy trì các chế độ quan trọng. Cần lấy mẫu có chủ đích theo lớp, nhóm và thời gian; replay quá nhiều dữ liệu cũ lại làm chậm thích nghi.

### 6.4. Exponential forgetting

Có thể gán trọng số giảm theo tuổi dữ liệu:

\[
w_i=\exp(-\gamma\,age_i),
\]

trong đó \(\gamma\) điều khiển tốc độ giảm trọng số. Dữ liệu mới có trọng số cao hơn, nhưng dữ liệu cũ vẫn còn ảnh hưởng. Có thể biểu diễn bằng half-life H:

\[
w_i=2^{-age_i/H}.
\]

Half-life H là khoảng thời gian để trọng số giảm còn một nửa. Chọn H theo tốc độ drift và mức độ quan trọng của lịch sử.

## 7. Chọn độ dài cửa sổ và tốc độ cập nhật

### 7.1. Cửa sổ quá ngắn

- Mẫu huấn luyện ít, variance tăng.
- Lớp hiếm có thể biến mất khỏi cửa sổ.
- Mô hình nhạy với nhiễu hoặc chiến dịch ngắn hạn.
- Khó học các chế độ recurring chưa xuất hiện trong khoảng gần đây.

### 7.2. Cửa sổ quá dài

- Dữ liệu lỗi thời vẫn ảnh hưởng mô hình.
- Drift mới bị pha loãng bởi lịch sử cũ.
- Chi phí fit và lưu trữ tăng.
- Mô hình có thể phản ứng chậm với thay đổi đột ngột.

### 7.3. Chọn theo validation thời gian

Thử một số cửa sổ W và tần suất retrain khác nhau bằng rolling-origin validation:
- Fit trên cửa sổ kết thúc tại origin.
- Đánh giá trên giai đoạn ngay sau origin.
- Dịch origin tiến lên và lặp lại.
- Tổng hợp metric và chi phí vận hành qua nhiều giai đoạn.

Không chọn W dựa trên test cuối. Cần giữ nguyên protocol và horizon để so sánh công bằng.

### 7.4. Tần suất incremental update

Tần suất cập nhật nên dựa trên:
- Tốc độ dữ liệu và độ trễ nhãn.
- Thời gian cần để phát hiện drift.
- Chi phí cập nhật và latency.
- Số mẫu tối thiểu để batch ổn định.
- Mức thay đổi metric sau mỗi batch.

Cập nhật mỗi phút không có ích nếu nhãn chỉ được xác minh sau vài ngày.

## 8. Phát hiện drift và quyết định cập nhật

### 8.1. Theo dõi hiệu năng có nhãn

Khi nhãn đã đến, tính metric trên cửa sổ đánh giá gần nhất:
- Error rate hoặc loss.
- Precision, recall, F1 theo lớp.
- Balanced accuracy với dữ liệu mất cân bằng.
- Log loss/Brier score nếu xác suất quan trọng.
- Metric theo nhóm khách hàng, thiết bị hoặc nguồn dữ liệu.

So sánh với baseline và mức hiệu năng đã định trước. Cần theo dõi số mẫu và khoảng tin cậy để tránh phản ứng quá mức với một batch nhỏ.

### 8.2. Theo dõi đặc trưng khi nhãn đến trễ

Có thể theo dõi proxy không cần nhãn:
- Phân phối feature, missing rate và outlier.
- Tỷ lệ giá trị mới hoặc category chưa thấy.
- Khoảng cách embedding.
- Tỷ lệ dữ liệu bị schema validation từ chối.
- Tỷ lệ prediction confidence và class distribution.

Những tín hiệu này có thể báo hiệu data drift, nhưng không trực tiếp chứng minh concept drift. Chỉ metric trên nhãn thật mới xác nhận được tác động tới chất lượng dự đoán.

### 8.3. Drift detectors

Một số detector phổ biến:
- **DDM (Drift Detection Method):** theo dõi tỷ lệ lỗi và biến động thống kê của lỗi.
- **EDDM:** chú ý khoảng cách giữa các lỗi, hữu ích với một số dạng drift từ từ.
- **ADWIN:** dùng cửa sổ thích nghi để phát hiện thay đổi trong thống kê luồng.
- **Page-Hinkley:** phát hiện thay đổi trung bình của một đại lượng theo thời gian.

Detector cần đầu vào và giả định phù hợp. Nếu nhãn chưa có, detector dựa trên error rate không thể cập nhật ngay. Detector cũng có thể báo động giả khi dữ liệu có mùa vụ hoặc phương sai thay đổi.

### 8.4. Cảnh báo không đồng nghĩa phải retrain

Một cảnh báo cần được kiểm tra:
1. Dữ liệu đầu vào có lỗi hoặc schema thay đổi không?
2. Nhãn có thay đổi định nghĩa hoặc trễ bất thường không?
3. Metric suy giảm có đủ số mẫu và kéo dài không?
4. Suy giảm tập trung ở lớp/nhóm nào?
5. Incremental update hay rolling retrain có thể khắc phục?
6. Mô hình mới có vượt tiêu chí validation và không gây regression ở nhóm quan trọng không?

Không tự động retrain chỉ vì một detector phát tín hiệu đơn lẻ.

## 9. Nhãn trễ và đánh giá prequential

### 9.1. Label delay

Trong nhiều ứng dụng, nhãn chỉ có sau một khoảng thời gian:
- Gian lận chỉ xác minh sau điều tra.
- Đơn hàng chỉ biết hoàn tất sau giao hàng.
- Khách hàng chỉ biết rời bỏ sau một thời gian không hoạt động.
- Thiết bị chỉ biết lỗi sau quy trình kiểm định.

Không được cập nhật mô hình bằng nhãn chưa xác minh hoặc gán tạm nhãn 0 cho các mẫu chưa có kết quả.

### 9.2. Prequential evaluation

Prequential (test-then-train) đánh giá mỗi batch trước khi dùng nhãn batch đó để cập nhật:
1. Dự đoán trên batch mới bằng mô hình hiện tại.
2. Lưu dự đoán, timestamp và phiên bản mô hình.
3. Khi nhãn đến, tính metric cho dự đoán đã lưu.
4. Sau đó mới dùng batch có nhãn để cập nhật.
5. Lặp lại cho batch tiếp theo.

Cách này mô phỏng luồng vận hành và tránh việc đánh giá trên chính dữ liệu vừa học.

### 9.3. Nhãn đến không theo thứ tự

Nếu nhãn của mẫu cũ đến muộn sau nhãn của mẫu mới:
- Lưu prediction origin và model version.
- Tính metric theo thời điểm dự đoán ban đầu.
- Quy định liệu nhãn trễ có được dùng cho model update hiện tại hay chỉ dùng cho audit.
- Tránh đưa nhãn cũ vào một batch theo thứ tự sai mà không ghi lại.

Cập nhật theo thời điểm nhãn đến có thể khác cập nhật theo thời điểm sự kiện xảy ra; cần chọn chính sách và mô phỏng giống triển khai.

## 10. Workflow cập nhật tăng dần với scikit-learn

Ví dụ dùng SGDClassifier và StandardScaler. Giả định:
- Dữ liệu có nhãn ban đầu đủ đại diện để warm-start.
- Các lớp có thể xuất hiện đã biết trước.
- Nhãn của từng batch mới đã được xác minh trước khi gọi partial_fit.
- Feature schema không thay đổi.
- Scaler được fit trên warm-up và giữ cố định trong ví dụ để hệ tọa độ đặc trưng không đổi giữa các lần cập nhật.

### 10.1. Warm-up

```python
import numpy as np
from sklearn.linear_model import SGDClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score

classes = np.array([0, 1])

scaler = StandardScaler()
X_warm_scaled = scaler.fit_transform(X_warm)

model = SGDClassifier(
    loss="log_loss",
    alpha=1e-4,
    learning_rate="optimal",
    random_state=42,
)
model.partial_fit(
    X_warm_scaled,
    y_warm,
    classes=classes,
)
```

Lần gọi đầu tiên khai báo toàn bộ classes. Với bài toán nhiều lớp, classes phải chứa tất cả nhãn có thể xuất hiện theo thiết kế. Nếu có lớp mới ngoài danh sách, cần xử lý như thay đổi schema/label space và huấn luyện lại có kiểm soát.

### 10.2. Dự đoán trước, cập nhật sau

```python
def process_labeled_batch(model, scaler, X_batch, y_batch):
    X_scaled = scaler.transform(X_batch)

    # Prequential step: predict before learning this batch.
    predictions = model.predict(X_scaled)
    batch_accuracy = accuracy_score(y_batch, predictions)

    # Update only after labels are available and validated.
    model.partial_fit(X_scaled, y_batch)

    return batch_accuracy


batch_scores = []
for X_batch, y_batch in incoming_labeled_batches:
    score = process_labeled_batch(
        model,
        scaler,
        X_batch,
        y_batch,
    )
    batch_scores.append(score)

print("Recent batch accuracy:", batch_scores[-1])
```

Trong production, cần kiểm tra batch không rỗng, schema và giá trị hợp lệ; lưu dự đoán trước cập nhật để có thể tính thêm log loss, confusion matrix và metric theo lớp. Nếu nhãn đến trễ, chỉ gọi partial_fit sau khi nhãn đã được xác minh.

### 10.3. Lưu trạng thái và version

Mỗi lần cập nhật nên lưu:
- Model version và timestamp.
- Feature schema và phiên bản scaler.
- Classes và mapping nhãn.
- Batch ID, số mẫu và phân phối lớp.
- Metric pre-update.
- Detector state và drift alarm.
- Checkpoint trước và sau cập nhật.

Nếu scaler thay đổi nhưng trọng số mô hình không được chuyển đổi tương ứng, cùng một vector đặc trưng có thể được biểu diễn ở hệ tọa độ khác, làm dự đoán sai. Ví dụ này cố định scaler; nếu cần cập nhật scaler online, phải thiết kế cơ chế cập nhật nhất quán hoặc fit lại cả preprocessing và model.

## 11. Workflow huấn luyện lại trên cửa sổ gần nhất

Ví dụ dưới minh họa retrain định kỳ bằng pipeline. Cửa sổ chứa các batch đã có nhãn và được sắp theo thời gian. Với dữ liệu thực, cần lọc theo timestamp thay vì chỉ theo số batch nếu độ dài batch không cố định.

### 11.1. Tạo cửa sổ

```python
from collections import deque
import numpy as np

window_batches = deque(maxlen=6)

for X_batch, y_batch in labeled_batches:
    window_batches.append((X_batch, y_batch))

    if len(window_batches) < 6:
        continue

    X_window = np.vstack([item[0] for item in window_batches])
    y_window = np.concatenate([item[1] for item in window_batches])
```

Trong ví dụ, sáu batch gần nhất tạo thành cửa sổ. Nếu batch có kích thước khác nhau, cửa sổ này không nhất thiết tương đương sáu khoảng thời gian bằng nhau. Với dữ liệu đến không đều, hãy lọc theo timestamp hoặc thời lượng thực.

### 11.2. Fit lại pipeline

```python
from sklearn.base import clone
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

template = make_pipeline(
    StandardScaler(),
    LogisticRegression(
        C=1.0,
        max_iter=2000,
        class_weight="balanced",
        random_state=42,
    ),
)

candidate_model = clone(template)
candidate_model.fit(X_window, y_window)
```

Mỗi lần fit, scaler và logistic regression được học lại trên cùng cửa sổ. Cần kiểm tra cửa sổ có đủ lớp và số mẫu tối thiểu. Nếu lớp hiếm biến mất, class_weight không thể tạo ra thông tin mà dữ liệu không có.

### 11.3. So sánh candidate với model đang phục vụ

```python
from sklearn.metrics import f1_score

def evaluate_candidate(candidate, current, X_valid, y_valid):
    candidate_pred = candidate.predict(X_valid)
    current_pred = current.predict(X_valid)

    candidate_macro_f1 = f1_score(
        y_valid, candidate_pred, average="macro"
    )
    current_macro_f1 = f1_score(
        y_valid, current_pred, average="macro"
    )

    return {
        "candidate_macro_f1": candidate_macro_f1,
        "current_macro_f1": current_macro_f1,
        "candidate_is_better": candidate_macro_f1 > current_macro_f1,
    }
```

Validation phải nằm sau dữ liệu dùng để fit cửa sổ và không được đưa vào training window. Trong thực tế, ngoài macro F1 cần kiểm tra precision/recall theo lớp, calibration, latency và regression trên nhóm quan trọng. Chỉ promote candidate khi vượt các guardrail đã định trước.

## 12. Ví dụ số: thích nghi sau sudden drift

Giả sử mô hình phân loại giao dịch được huấn luyện trên chế độ cũ. Sau một thay đổi quy trình, quan hệ giữa một số đặc trưng và nhãn đảo chiều. Một tập 100 giao dịch mới được dùng để đánh giá mô hình cũ sau khi nhãn đã được xác minh.

Bảng dưới là **số liệu giả lập để minh họa**, không phải kết quả benchmark:

| Giai đoạn đánh giá | Số lỗi trên 100 mẫu | Error rate |
| --- | ---: | ---: |
| Model cũ ngay sau drift | 40 | 40% |
| Incremental model ở batch kế tiếp sau một số cập nhật | 27 | 27% |
| Recent-window model sau retrain trên 300 mẫu mới có nhãn | 15 | 15% |

Cách diễn giải:
- Model cũ không thích nghi với quan hệ mới nên lỗi cao.
- Incremental model giảm lỗi khi học các batch mới, nhưng tốc độ phụ thuộc learning rate, thứ tự batch và số nhãn đã có.
- Recent-window model có thể thích nghi nhanh hơn nếu 300 mẫu mới đại diện cho chế độ mới và cửa sổ đủ sạch.
- Nếu chế độ cũ quay trở lại, model chỉ học trên cửa sổ mới có thể suy giảm mạnh vì đã quên dữ liệu cũ.

Không thể kết luận recent-window luôn tốt hơn incremental từ một ví dụ. Muốn so sánh công bằng, cần dùng cùng forecast/evaluation origins, cùng nhãn, cùng feature availability và cùng ngân sách cập nhật; ghi rõ batch nào được dùng để học trước mỗi lần đánh giá.

## 13. Thiết kế đánh giá cho hai chiến lược

### 13.1. Temporal holdout

Chia theo thời gian:
- Train ban đầu: dữ liệu trước thời điểm T.
- Validation: giai đoạn sau T để chọn learning rate, window size và lịch cập nhật.
- Test: giai đoạn tương lai hơn, giữ độc lập.

Random split có thể đặt dữ liệu sau drift vào train và dữ liệu trước drift vào test, làm sai câu hỏi triển khai.

### 13.2. Prequential comparison

Mỗi chiến lược chạy trên cùng luồng:
1. Dự đoán batch mới.
2. Lưu prediction và model version.
3. Khi nhãn đến, tính metric.
4. Cập nhật incremental hoặc thêm vào window rồi retrain theo lịch.
5. Tiếp tục tới cuối giai đoạn.

Như vậy, cả hai chiến lược đều chỉ học từ nhãn đã có trước thời điểm cập nhật.

### 13.3. Metric cần báo cáo

- Accuracy hoặc error rate tổng.
- Macro F1 và balanced accuracy khi mất cân bằng lớp.
- Precision/recall theo lớp.
- Log loss hoặc Brier score nếu cần xác suất.
- Metric theo thời gian và theo nhóm.
- Thời gian cập nhật, thời gian suy luận và tài nguyên.
- Độ trễ từ drift tới khi metric phục hồi.
- Số lần báo động giả và số lần rollback.

### 13.4. Đánh giá khả năng quên

Nếu dữ liệu có recurring drift, giữ một tập đánh giá riêng cho chế độ cũ và chế độ mới. Sau khi cập nhật trên chế độ mới, kiểm tra mô hình còn phục vụ được chế độ cũ không. Không dùng test cũ trong quá trình tune lặp lại; dùng validation theo chế độ hoặc replay set đã được quy định trước.

## 14. Chiến lược hybrid

Trong nhiều hệ thống, incremental và recent-window retraining có thể kết hợp.

### 14.1. Incremental mặc định, retrain khi có alarm

- Cập nhật incremental theo batch khi nhãn đến.
- Theo dõi metric prequential và drift detector.
- Khi alarm được xác nhận, tạo candidate bằng recent-window retraining.
- So sánh candidate với model hiện tại trên validation mới.
- Promote nếu đạt guardrail; nếu không, giữ model hiện tại và điều tra.

### 14.2. Retrain định kỳ và incremental giữa kỳ

Một lịch có thể:
- Retrain trên cửa sổ gần nhất mỗi tuần.
- Cập nhật incremental hàng ngày giữa các lần retrain.
- Lưu checkpoint trước mỗi thay đổi.
- Dùng audit mới để xác minh chất lượng sau drift.

### 14.3. Ensemble theo chế độ

Nếu có nhiều chế độ lặp lại, có thể duy trì:
- Model chuyên cho chế độ cũ.
- Model thích nghi chế độ mới.
- Model global ổn định.
- Bộ chọn hoặc bộ trộn dựa trên tín hiệu context.

Ensemble làm tăng chi phí và phức tạp. Bộ chọn chế độ cũng có thể sai khi drift mới chưa từng thấy; cần fallback an toàn.

### 14.4. Không tự động thay model ngay khi metric tăng nhẹ

Cần đặt mức cải thiện tối thiểu, độ tin cậy thống kê, guardrail theo lớp và giới hạn regression. Candidate tốt hơn một chút trên một batch nhỏ chưa đủ lý do thay model production.

## 15. Bảo vệ dữ liệu và mô hình trong quá trình cập nhật

### 15.1. Kiểm tra chất lượng trước khi học

Trước mỗi lần update/retrain:
- Kiểm tra schema, kiểu dữ liệu và đơn vị.
- Kiểm tra missing, duplicate và outlier bất thường.
- Xác nhận nhãn đã được xác minh.
- Kiểm tra class distribution.
- Xác định dữ liệu có đến từ cùng population hay không.
- Ghi lại thời gian sự kiện và thời gian nhãn sẵn sàng.

### 15.2. Không học từ dự đoán chưa xác minh

Nếu dùng pseudo-label hoặc nhãn tạm, phải đánh dấu nguồn và độ tin cậy riêng. Không trộn chúng với nhãn thật mà không kiểm soát trọng số, audit và chính sách loại bỏ.

### 15.3. Versioning

Mỗi phiên bản model cần gắn với:
- Dataset snapshot hoặc window start/end.
- Feature schema và preprocessing version.
- Hyperparameters và random seed.
- Label definition.
- Training code/version.
- Drift signal đã kích hoạt cập nhật.
- Metric trước và sau cập nhật.

### 15.4. Rollback

Giữ model hiện tại và checkpoint trước cập nhật. Nếu candidate suy giảm trên guardrail, latency vượt mức hoặc gây regression ở nhóm quan trọng, không promote hoặc rollback. Phải rollback đồng bộ model, preprocessing, threshold và feature schema.

## 16. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Gọi mọi thay đổi feature là concept drift | Chẩn đoán sai nguyên nhân | Phân biệt data drift, prior shift và concept drift |
| Cập nhật ngay khi detector báo động | Học theo nhiễu hoặc lỗi dữ liệu | Xác minh dữ liệu và metric có nhãn |
| Learning rate quá nhỏ sau sudden drift | Thích nghi chậm | Tune learning rate/batch size bằng temporal validation |
| Learning rate quá lớn | Mô hình dao động hoặc quên nhanh | Theo dõi metric và chọn lịch learning rate |
| Cửa sổ quá ngắn | Mất lớp hiếm và chế độ cũ | Đánh giá window theo nhiều giai đoạn |
| Cửa sổ quá dài | Dữ liệu cũ pha loãng drift mới | So sánh rolling windows ngắn hơn |
| Dùng nhãn chưa xác minh | Lan truyền nhãn sai | Chỉ update sau label validation hoặc dùng chính sách nhãn tạm riêng |
| Cập nhật scaler nhưng giữ nguyên classifier weights | Hệ tọa độ feature không nhất quán | Freeze scaler hoặc cập nhật đồng bộ cả pipeline |
| Đánh giá batch sau khi đã partial_fit | Kết quả lạc quan do học trước khi test | Prequential: predict rồi mới train |
| Chỉ xem accuracy tổng | Che khuất suy giảm lớp thiểu số | Theo dõi macro F1, balanced accuracy và per-class metrics |
| Không giữ replay khi drift recurring | Catastrophic forgetting | Replay buffer hoặc model chuyên chế độ |
| Retrain trên cửa sổ mới nhưng thiếu một lớp | Mất khả năng dự đoán lớp đó | Kiểm tra class coverage và guardrail trước fit |
| So sánh hai chiến lược ở thời điểm khác nhau | Kết luận không công bằng | Dùng cùng origins, labels và evaluation windows |
| Không lưu model version | Không tái lập được lỗi | Versioning dataset, model và preprocessing |
| Không có rollback | Candidate lỗi có thể gây tác động kéo dài | Checkpoint, canary và promotion guardrails |

## 17. Bài tập thực hành

### Bài tập 1 — Phân biệt loại drift

Một ứng dụng có tỷ lệ người dùng thiết bị di động tăng từ 30% lên 80%. Metric phân loại vẫn ổn định. Sau đó, tỷ lệ nhãn gian lận tăng và quan hệ giữa một số đặc trưng với nhãn cũng thay đổi.

1. Thay đổi đầu tiên có thể là loại drift nào?
2. Thay đổi tỷ lệ nhãn là hiện tượng gì?
3. Khi quan hệ X–Y thay đổi, đó là loại drift nào?
4. Vì sao không nên retrain chỉ dựa trên tỷ lệ thiết bị?

### Bài tập 2 — Incremental hay rolling window?

Một hệ thống phát hiện lỗi cảm biến có nhãn xác minh sau 10 phút. Dữ liệu đến liên tục, mô hình tuyến tính hỗ trợ partial_fit và drift diễn ra từ từ.

1. Chiến lược nào có thể cập nhật thường xuyên với chi phí thấp?
2. Cần theo dõi gì để tránh quên chế độ cũ?
3. Khi nào nên tạo candidate retrain trên cửa sổ gần nhất?

### Bài tập 3 — Chọn cửa sổ

Một mô hình dự báo nhu cầu có mùa vụ theo tuần. Cửa sổ 3 ngày cho metric tốt trong tuần hiện tại nhưng kém vào cuối tuần; cửa sổ 90 ngày ổn định nhưng phản ứng chậm với thay đổi gần đây.

1. Vì sao cửa sổ 3 ngày có thể thiếu thông tin?
2. Vì sao cửa sổ 90 ngày phản ứng chậm?
3. Đề xuất cách thử chọn W và replay phù hợp.

### Bài tập 4 — Prequential evaluation

Một nhóm cập nhật SGDClassifier bằng batch mới rồi tính accuracy trên chính batch đó.

1. Vì sao metric này không phản ánh khả năng dự đoán trước khi biết nhãn?
2. Trình tự prequential đúng là gì?
3. Nếu nhãn đến trễ, thời điểm nào mới được phép cập nhật?

### Bài tập 5 — Numerical drift

Sau sudden drift, model cũ mắc 40 lỗi trên 100 mẫu. Incremental model ở batch kế tiếp mắc 27 lỗi/100; recent-window model mắc 15 lỗi/100.

1. Tính error rate của mỗi phương pháp.
2. Recent-window giảm bao nhiêu điểm phần trăm so với model cũ?
3. Vì sao chưa thể kết luận nó luôn tốt hơn incremental?

### Bài tập 6 — Rollback

Sau khi retrain, macro F1 tăng từ 0,78 lên 0,81 nhưng recall của lớp quan trọng giảm từ 0,70 xuống 0,42 và latency tăng gấp đôi.

1. Có nên promote candidate chỉ dựa trên macro F1 không?
2. Guardrail nào cần được áp dụng?
3. Cần rollback những thành phần nào nếu candidate đã được triển khai?

## 18. Đáp án tự đối chiếu

**Bài 1:** Tỷ lệ thiết bị thay đổi là covariate/data drift. Tỷ lệ nhãn thay đổi là label/prior shift. Quan hệ giữa X và Y thay đổi là concept drift. Không nên retrain chỉ vì tỷ lệ thiết bị thay đổi khi metric vẫn ổn định; cần kiểm tra tác động dự đoán và đại diện dữ liệu.

**Bài 2:** Incremental learning phù hợp vì dữ liệu đến liên tục, nhãn có độ trễ ngắn và estimator hỗ trợ partial_fit. Theo dõi metric theo lớp, replay set, drift detector và performance trên chế độ cũ. Tạo candidate recent-window khi metric suy giảm kéo dài, detector được xác minh hoặc batch mới cho thấy quan hệ đã thay đổi đáng kể.

**Bài 3:** Cửa sổ 3 ngày có thể không chứa đủ chu kỳ tuần nên thiếu cuối tuần và ngày thường. Cửa sổ 90 ngày chứa nhiều dữ liệu cũ nên pha loãng drift mới. Thử nhiều W bằng rolling-origin validation; giữ replay đại diện cho ngày thường/cuối tuần hoặc các chế độ recurring, chọn theo metric và chi phí.

**Bài 4:** Accuracy sau khi partial_fit đã đo trên dữ liệu mô hình vừa học, nên không phải dự báo ngoài mẫu. Quy trình đúng là predict và lưu score trước, chờ nhãn, tính metric, rồi mới partial_fit. Nếu nhãn đến trễ, chỉ cập nhật sau khi nhãn được xác minh theo chính sách.

**Bài 5:** Error rate lần lượt là 40%, 27% và 15%. Recent-window giảm 25 điểm phần trăm so với model cũ trong ví dụ. Chưa thể kết luận luôn tốt hơn vì đây là số liệu minh họa; cần cùng origins, đủ nhiều giai đoạn, đánh giá lớp và kiểm tra recurring drift, chi phí và độ ổn định.

**Bài 6:** Không nên chỉ nhìn macro F1. Recall lớp quan trọng và latency phải là guardrail. Nếu đã triển khai, rollback model, preprocessing, threshold và feature schema về checkpoint đồng bộ; điều tra nguyên nhân trước khi thử lại.

## 19. Ghi nhớ

Khi concept drift xảy ra, incremental learning và recent-window retraining là hai cách cập nhật có đặc tính khác nhau:

1. **Incremental learning:** cập nhật tham số từ batch mới, tiết kiệm chi phí mỗi lần nhưng cần quản lý learning rate, forgetting và thứ tự batch.
2. **Recent-window retraining:** fit lại trên dữ liệu mới nhất, thích nghi với chế độ gần đây nhưng phụ thuộc độ dài cửa sổ và chi phí retrain.
3. **Concept drift:** thay đổi quan hệ X–Y; cần phân biệt với data drift và prior shift.
4. **Window size:** quá ngắn làm mất dữ liệu hiếm/recurring; quá dài giữ dữ liệu lỗi thời.
5. **Stability–plasticity:** cân bằng thích nghi nhanh với khả năng giữ kiến thức cũ.
6. **Label delay:** không cập nhật bằng nhãn chưa xác minh; dùng prequential evaluation.
7. **Monitoring:** theo dõi metric theo thời gian, theo lớp, drift signal và chất lượng dữ liệu.
8. **Fair comparison:** so sánh cùng forecast origins, batch, nhãn và validation protocol.
9. **Hybrid strategy:** có thể incremental thường xuyên và retrain khi drift được xác nhận.
10. **Rollback:** giữ checkpoint và chỉ promote candidate khi vượt guardrail.

Không có một lịch cập nhật phù hợp cho mọi môi trường. Hãy đo tốc độ drift, độ trễ nhãn, chi phí cập nhật, khả năng quên và chất lượng trên nhiều giai đoạn trước khi chọn chiến lược vận hành.

