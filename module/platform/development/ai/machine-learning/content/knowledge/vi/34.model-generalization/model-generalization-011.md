# Thiết kế kiểm thử để đánh giá điều kiện mô hình chưa từng gặp

Trong chương **Khả năng khái quát**, một mô hình đạt điểm cao trên tập test ngẫu nhiên chưa chắc hoạt động tốt khi gặp khách hàng mới, thiết bị mới, mùa mới, khu vực mới hoặc tình huống khác với dữ liệu huấn luyện. Đánh giá khả năng khái quát cần mô phỏng những điều kiện mà mô hình sẽ gặp sau triển khai, đặc biệt là các điều kiện chưa xuất hiện trong quá trình học.

**Kiểm thử trên điều kiện chưa từng gặp** là cách thiết kế tập đánh giá sao cho một hoặc nhiều yếu tố có ý nghĩa đối với bài toán được giữ lại khỏi dữ liệu huấn luyện. Yếu tố đó có thể là thời gian, nhóm thực thể, địa điểm, nguồn dữ liệu, thiết bị, môi trường vận hành, tổ hợp đặc trưng hoặc mức độ nhiễu. Mục tiêu là đo xem mô hình có duy trì chất lượng khi chuyển sang điều kiện mới hay không.

Một phép chia ngẫu nhiên thường đo khả năng dự đoán trên các mẫu tương tự phân phối đã thấy. Nó hữu ích, nhưng không thay thế được kiểm thử theo nhóm, thời gian, miền hoặc tình huống. Ngược lại, một tập challenge được tạo quá khó hoặc không đại diện cũng có thể dẫn đến kết luận sai. Vì vậy, thiết kế test cần bắt đầu từ câu hỏi triển khai, xác định điều kiện nào thực sự chưa thấy, giữ ranh giới dữ liệu độc lập và báo cáo cả hiệu năng tổng thể lẫn từng nhóm.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học này giúp người học thiết kế các phép kiểm tra có ý nghĩa vận hành, phát hiện suy giảm khi đổi điều kiện và tránh đánh giá lạc quan do leakage.

Sau bài học, bạn có thể:

1. Phân biệt test cùng phân phối với test trên điều kiện chưa từng gặp.
2. Xác định đơn vị độc lập và điều kiện triển khai cần mô phỏng.
3. Chọn cách chia theo nhóm, thời gian, miền hoặc tổ hợp điều kiện.
4. Thiết kế challenge set và stress test có kiểm soát.
5. Đánh giá khả năng tổng quát hóa thành phần và tổng quát hóa tổ hợp.
6. Phát hiện leakage trong feature, preprocessing, split và quy trình lựa chọn mô hình.
7. Chọn metric, slice analysis và khoảng bất định phù hợp.
8. Xây dựng bộ kiểm thử Python cho điều kiện nhóm/miền chưa xuất hiện.

## 1. Khái quát hóa là gì và vì sao test ngẫu nhiên chưa đủ?

Khả năng khái quát hóa (*generalization*) là khả năng mô hình duy trì hiệu năng trên dữ liệu chưa dùng để huấn luyện. Tuy nhiên, "chưa dùng để huấn luyện" có nhiều mức khác nhau.

### 1.1. Test cùng phân phối (in-distribution)

Nếu train và test được lấy độc lập từ cùng một phân phối $P(X,Y)$, ta thường gọi đây là đánh giá in-distribution (ID). Một random split có thể ước lượng hiệu năng trên mẫu mới từ phân phối tương tự, với điều kiện không có phụ thuộc hoặc leakage giữa các phần.

Ví dụ: ảnh sản phẩm được lấy ngẫu nhiên từ cùng các camera, cửa hàng và giai đoạn thời gian. Test chứa ảnh chưa xuất hiện nhưng điều kiện thu thập gần giống train.

### 1.2. Test ngoài phân phối (out-of-distribution)

Trong triển khai, phân phối dữ liệu có thể đổi:

$$
P_{\mathrm{train}}(X,Y)\ne
P_{\mathrm{test}}(X,Y).
$$

Sự khác biệt có thể nằm ở feature, tỷ lệ lớp, quan hệ giữa feature và label hoặc cấu trúc môi trường. Một mô hình có thể có ID score cao nhưng suy giảm rõ trên OOD.

Ví dụ:

- Train từ camera trong nhà, triển khai ở bãi xe ngoài trời.
- Train trên khách hàng cũ, dự đoán khách hàng mới.
- Train trên dữ liệu mùa khô, dự đoán mùa mưa.
- Train trên một bệnh viện, triển khai ở bệnh viện khác.

### 1.3. "Chưa từng gặp" cần được định nghĩa cụ thể

Không thể nói mô hình được kiểm tra trên điều kiện chưa từng gặp nếu không chỉ rõ điều kiện nào bị giữ lại. Hãy định nghĩa theo một hoặc nhiều trục:

- **Thực thể:** người dùng, bệnh nhân, khách hàng, thiết bị, tài khoản.
- **Thời gian:** tháng/quý/năm hoặc giai đoạn trước/sau một sự kiện.
- **Địa điểm/miền:** cửa hàng, bệnh viện, quốc gia, nhà máy, vùng địa lý.
- **Nguồn thu thập:** camera, cảm biến, hệ thống ghi log, đơn vị gán nhãn.
- **Môi trường:** ánh sáng, thời tiết, tải hệ thống, nhiệt độ, điều kiện vận hành.
- **Độ khó:** độ nhiễu, độ mờ, thiếu dữ liệu, mức biến thiên.
- **Tổ hợp:** kết hợp các giá trị feature chưa từng xuất hiện cùng nhau.

Một điều kiện có thể mới với mô hình nhưng vẫn nằm trong miền hợp lý của bài toán; điều kiện quá phi thực tế có thể chỉ đo khả năng chịu lỗi cực đoan.

### 1.4. Các loại thay đổi phân phối

| Loại thay đổi | Mô tả | Ví dụ |
| --- | --- | --- |
| Covariate shift | $P(X)$ thay đổi, quan hệ $P(Y\mid X)$ giả định ổn định | Camera mới làm phân phối màu ảnh đổi. |
| Label/prior shift | $P(Y)$ thay đổi | Tỷ lệ giao dịch gian lận tăng theo mùa. |
| Concept drift | Quan hệ $P(Y\mid X)$ thay đổi theo thời gian/miền | Hành vi gian lận đổi chiến thuật. |
| Domain shift | Dữ liệu đến từ miền thu thập khác | Train ở bệnh viện A, test ở bệnh viện B. |
| Novelty/OOD | Xuất hiện mẫu hoặc lớp ngoài phạm vi đã biết | Sản phẩm mới không thuộc lớp huấn luyện. |

Các khái niệm này có thể chồng lấn. Không nên chỉ nhìn histogram feature rồi kết luận đã hiểu đầy đủ shift; thay đổi quan hệ feature–label thường khó phát hiện hơn.

## 2. Bắt đầu từ mục tiêu triển khai và đơn vị đánh giá

Một test tốt phải trả lời một câu hỏi triển khai cụ thể. Trước khi chia dữ liệu, hãy viết rõ mô hình sẽ dự đoán cho ai/cái gì, vào thời điểm nào và trong điều kiện nào.

### 2.1. Xác định estimand

Estimand là đại lượng mà phép đánh giá muốn ước lượng. Ví dụ:

- Hiệu năng trung bình trên một giao dịch mới từ khách hàng hiện hữu.
- Hiệu năng trên khách hàng chưa từng xuất hiện trong train.
- Hiệu năng trong tháng tiếp theo.
- Hiệu năng trung bình trên một bệnh viện mới.
- Hiệu năng trong điều kiện ánh sáng yếu.

Những câu hỏi này cần cách chia dữ liệu khác nhau. Random split theo giao dịch không trả lời trực tiếp câu hỏi về khách hàng mới nếu cùng khách hàng xuất hiện ở cả train và test.

### 2.2. Chọn đơn vị độc lập

Đơn vị split và bootstrap phải phản ánh đơn vị độc lập của dữ liệu:

| Dữ liệu | Đơn vị thường cần giữ cùng một phía |
| --- | --- |
| Nhiều ảnh của cùng người | Người hoặc bệnh nhân |
| Nhiều giao dịch của cùng khách hàng | Khách hàng |
| Nhiều phiên của cùng thiết bị | Thiết bị |
| Nhiều bản ghi của một nhà máy | Nhà máy hoặc dây chuyền |
| Chuỗi quan sát theo thời gian | Cửa sổ thời gian/khối thời gian |
| Nhiều đoạn cắt từ một ảnh/video | Ảnh gốc hoặc video gốc |

Nếu các mẫu liên quan bị chia qua train và test, test có thể đo khả năng ghi nhớ thực thể hoặc nguồn thay vì khả năng tổng quát hóa sang thực thể mới.

### 2.3. Phân biệt ba câu hỏi đánh giá

1. **Mẫu mới:** mô hình dự đoán tốt trên mẫu chưa thấy từ các nguồn/nhóm đã có?
2. **Nhóm mới:** mô hình dự đoán tốt trên thực thể hoặc nguồn hoàn toàn chưa có trong train?
3. **Điều kiện mới:** mô hình có giữ chất lượng khi một hay nhiều điều kiện vận hành thay đổi?

Nên báo cáo riêng từng câu hỏi. Không gộp tất cả thành một con số "test accuracy".

## 3. Thiết kế các kiểu chia dữ liệu

### 3.1. Random split: baseline tham chiếu

Random split hữu ích để đo hiệu năng trên các mẫu mới từ phân phối tương tự. Nó phù hợp khi các quan sát độc lập, không có cấu trúc nhóm/thời gian quan trọng và mục tiêu triển khai cũng là lấy mẫu ngẫu nhiên từ cùng phân phối.

Không dùng random split một cách máy móc khi:

- Một thực thể có nhiều bản ghi.
- Dữ liệu có thứ tự thời gian.
- Nguồn thu thập tạo thành nhóm.
- Một mẫu được biến đổi thành nhiều bản sao/crop.
- Có feature tổng hợp từ toàn bộ dữ liệu.

### 3.2. Group holdout

Giữ toàn bộ nhóm trong một phía:

$$
G_{\mathrm{train}}\cap G_{\mathrm{test}}=\varnothing.
$$

Ví dụ, train trên một tập bệnh nhân và test trên bệnh nhân khác; train trên cửa hàng A–D và test trên cửa hàng E. Đây là cách phù hợp khi deployment gặp thực thể mới.

Có thể dùng GroupShuffleSplit hoặc GroupKFold. Nếu muốn đánh giá khả năng chuyển sang nhiều nhóm chưa thấy, dùng leave-one-group-out hoặc leave-one-domain-out.

### 3.3. Temporal split

Dùng dữ liệu quá khứ để huấn luyện và dữ liệu tương lai để kiểm tra:

$$
t_{\mathrm{train}}<t_{\mathrm{cutoff}}
\le t_{\mathrm{test}}.
$$

Temporal split phù hợp khi mô hình sẽ dự đoán tương lai và dữ liệu có drift/mùa vụ. Cần đảm bảo feature chỉ sử dụng thông tin có sẵn tại thời điểm dự đoán. Nếu label được xác nhận sau một khoảng trễ, phải xử lý label maturity để tránh dùng nhãn chưa hoàn tất.

Có thể dùng rolling-origin evaluation: huấn luyện đến một mốc, test giai đoạn kế tiếp, sau đó trượt mốc theo thời gian. Cách này cho biết hiệu năng biến động qua nhiều giai đoạn.

### 3.4. Domain holdout

Giữ lại một miền thu thập:

- Train trên các khu vực A, B, C; test trên D.
- Train trên máy đo loại 1, 2; test trên loại 3.
- Train ở cơ sở y tế A, B; test ở cơ sở C.

Domain holdout giúp kiểm tra tính chuyển miền. Nếu chỉ có một domain test, kết quả có thể phụ thuộc đặc thù domain đó; nên giữ nhiều domain nếu dữ liệu cho phép.

### 3.5. Condition holdout

Giữ lại một giá trị hoặc khoảng điều kiện:

- Train với ánh sáng trung bình/cao, test ánh sáng rất thấp.
- Train với tải hệ thống dưới ngưỡng, test tải cao.
- Train trên nhiệt độ 15–30°C, test 30–40°C.
- Train với tốc độ di chuyển thấp/vừa, test tốc độ cao.

Điều kiện phải được đo hoặc định nghĩa trước khi xem kết quả. Tránh tạo condition bằng một ngưỡng được chọn chỉ vì nó làm mô hình thất bại.

### 3.6. Compositional holdout

Mô hình có thể đã thấy từng thành phần riêng nhưng chưa thấy tổ hợp của chúng:

- Đã thấy thiết bị A và thời tiết mưa, nhưng chưa thấy thiết bị A trong mưa lớn.
- Đã thấy sản phẩm mới và khu vực mới riêng rẽ, nhưng chưa thấy kết hợp cả hai.
- Đã thấy từng loại thao tác nhưng chưa thấy chuỗi thao tác mới.

Đây là kiểm tra khả năng tổng quát hóa tổ hợp (*compositional generalization*). Cần kiểm soát để các thành phần vẫn có đủ đại diện trong train; nếu giữ lại toàn bộ một thành phần, bài test chuyển thành domain holdout.

### 3.7. Leave-one-environment-out

Khi có nhiều môi trường được xác định rõ, lặp lại quy trình:

1. Chọn một môi trường làm test.
2. Huấn luyện trên các môi trường còn lại.
3. Đánh giá trên môi trường giữ lại.
4. Lặp lại cho từng môi trường.

Báo cáo từng môi trường và trung bình, đồng thời nêu số mẫu mỗi môi trường. Trung bình đơn giản trả lời câu hỏi "một môi trường điển hình"; trung bình có trọng số theo số mẫu trả lời câu hỏi "một mẫu điển hình". Hai đại lượng này không giống nhau.

## 4. Challenge set và stress test

Ngoài test được tạo từ quy tắc chia dữ liệu, có thể xây dựng các bộ kiểm tra có chủ đích để kiểm tra những điều kiện cụ thể.

### 4.1. Challenge set

Challenge set là tập ví dụ được tuyển chọn nhằm kiểm tra một năng lực hoặc một nhóm tình huống quan trọng. Nó có thể chứa:

- Trường hợp hiếm nhưng quan trọng.
- Trường hợp dễ bị nhầm với lớp khác.
- Dữ liệu từ môi trường mới.
- Trường hợp có missing, nhiễu hoặc chất lượng thấp.
- Tổ hợp feature chưa từng xuất hiện trong train.
- Ví dụ được chuyên gia xác minh nhãn.

Challenge set không nhất thiết đại diện tỷ lệ tự nhiên của production. Nó giúp tìm điểm yếu, còn ước lượng hiệu năng trung bình cần một test set có thiết kế lấy mẫu phù hợp.

### 4.2. Stress test

Stress test thay đổi có kiểm soát chất lượng hoặc điều kiện đầu vào:

| Loại dữ liệu | Stress test có thể thử |
| --- | --- |
| Ảnh | Blur, noise, ánh sáng yếu, che khuất, nén ảnh, thay đổi kích thước. |
| Văn bản | Lỗi chính tả, viết tắt, thay đổi định dạng, câu dài, từ hiếm. |
| Âm thanh | Noise nền, âm lượng thấp, reverberation, accent hoặc microphone khác. |
| Dữ liệu bảng | Missing values, outlier, đơn vị đo khác, cột bị trễ cập nhật. |
| Chuỗi thời gian | Gap, sampling rate khác, drift, spike, thay đổi mùa vụ. |

Mỗi biến đổi cần có mức độ và quy tắc hợp lý. Ví dụ blur quá mạnh có thể biến ảnh thành không thể nhận dạng; khi đó mô hình thất bại không nói nhiều về khả năng vận hành trong điều kiện thực tế.

### 4.3. Corruption severity curve

Thay vì chỉ thử một mức nhiễu, tăng dần độ nghiêm trọng $c$ và vẽ metric:

$$
M(c),\qquad c\in\{0,1,\ldots,C\}.
$$

Đường cong cho biết hiệu năng suy giảm ra sao khi điều kiện xấu dần. Có thể báo:

- Metric ở mức bình thường.
- Mức bắt đầu suy giảm đáng kể.
- Mức vi phạm ngưỡng vận hành.
- Diện tích dưới corruption curve nếu định nghĩa trước.

Không gộp nhiều loại corruption vào một score duy nhất nếu các loại có ý nghĩa hoặc chi phí khác nhau.

### 4.4. Counterfactual và invariance tests

Counterfactual test thay đổi một yếu tố được cho là không liên quan đến nhãn, đồng thời giữ các yếu tố khác càng ổn định càng tốt.

Ví dụ:

- Đổi nền ảnh nhưng vật thể và nhãn không đổi.
- Đổi kiểu viết hoa hoặc khoảng trắng trong văn bản.
- Thay thứ tự cột trong file nếu schema quy định thứ tự không có ý nghĩa.
- Thay đơn vị đo sau khi chuyển đổi đúng về cùng đơn vị chuẩn.

Nếu dự đoán thay đổi mạnh trước biến đổi được xem là không liên quan, mô hình có thể đang dựa vào shortcut feature.

Counterfactual phải hợp lệ theo miền. Không phải mọi biến đổi bề ngoài đều bảo toàn nhãn; ví dụ phủ định trong văn bản hoặc hướng của biển báo có thể mang ý nghĩa.

### 4.5. Test theo nhóm lỗi

Xây các slice dựa trên giả thuyết lỗi:

- Lớp hiếm.
- Giá trị feature gần biên.
- Thiết bị hoặc nguồn mới.
- Dữ liệu thiếu trường.
- Trường hợp có nhiều đối tượng.
- Dữ liệu gán nhãn có độ bất đồng cao.

Slice cần có định nghĩa trước và đủ mẫu để diễn giải. Nếu tạo hàng trăm slice rồi chỉ báo nhóm tệ nhất, cần tính đến việc chọn kết quả cực trị và multiple comparisons.

### 4.6. Test năng lực theo bước và tổ hợp

Với nhiệm vụ có cấu trúc, kiểm tra:

- Thành phần đơn lẻ đã thấy.
- Cặp thành phần đã thấy.
- Tổ hợp ba hoặc nhiều thành phần chưa thấy.
- Chuỗi hành động dài hơn chuỗi huấn luyện.
- Độ dài đầu vào ngoài khoảng phổ biến.

Ví dụ mô hình phân loại chuỗi thao tác có thể làm tốt trên từng thao tác riêng nhưng thất bại với thứ tự mới. Bài test cần giữ các thao tác thành phần trong train nhưng giữ lại tổ hợp hoặc thứ tự mục tiêu.

## 5. Thiết kế ma trận kiểm thử

Một test suite nên thể hiện rõ từng trục điều kiện và mục đích của phép thử.

### 5.1. Ví dụ ma trận cho hệ thống nhận diện sản phẩm

| Test suite | Điều kiện giữ lại | Câu hỏi |
| --- | --- | --- |
| ID random test | Mẫu mới từ các cửa hàng/thiết bị đã có | Hiệu năng trên mẫu tương tự phân phối train? |
| New-store test | Cửa hàng chưa xuất hiện trong train | Có chuyển sang địa điểm mới? |
| New-camera test | Model camera mới | Có phụ thuộc đặc tính camera? |
| Low-light test | Ánh sáng yếu | Có chịu được điều kiện ánh sáng khác? |
| Occlusion test | Vật thể bị che một phần | Mức che khuất nào làm suy giảm? |
| New-combination test | Cửa hàng mới kết hợp camera mới | Có tổng quát hóa tổ hợp? |
| Long-tail test | Sản phẩm hiếm | Hiệu năng trên nhóm ít dữ liệu? |

### 5.2. Tách test theo mục tiêu

Không nhất thiết mọi test suite đều được dùng để chọn mô hình:

- **Development validation:** dùng tuning, chọn feature và threshold.
- **Challenge validation:** dùng phát hiện điểm yếu và phát triển biện pháp khắc phục.
- **Final holdout:** dùng báo cáo kết quả cuối sau khi cấu hình đã khóa.
- **Prospective test:** thu thập dữ liệu sau thời điểm khóa mô hình để đo hiệu năng trong tương lai.

Nếu challenge set được xem đi xem lại trong quá trình phát triển, nó dần trở thành validation set. Cần giữ một tập cuối chưa bị dùng để điều chỉnh.

### 5.3. Mỗi test suite cần có metadata

Ghi rõ:

- Tên suite và mục tiêu.
- Điều kiện tạo/tiêu chí đưa mẫu vào.
- Khoảng thời gian, nguồn và phiên bản dữ liệu.
- Số mẫu, số nhóm và phân phối nhãn.
- Quy tắc gán nhãn và mức độ chắc chắn.
- Biến đổi đã áp dụng, severity và seed nếu có.
- Các mẫu có thể trùng hoặc liên quan với train hay không.

Metadata giúp kiểm tra test có thực sự đo điều kiện mới và có thể tái lập hay không.

## 6. Chọn metric cho điều kiện chưa từng gặp

Metric cần phù hợp nhiệm vụ và phản ánh chi phí lỗi. Một metric tổng thể có thể che khuất suy giảm trên một điều kiện quan trọng.

### 6.1. Classification

- Accuracy: tỷ lệ dự đoán đúng chung.
- Balanced accuracy: trung bình recall các lớp.
- Precision, recall và F1 theo lớp.
- Macro-F1: trung bình F1 giữa các lớp.
- ROC-AUC hoặc PR-AUC tùy độ mất cân bằng và mục tiêu.
- Log loss/Brier score nếu xác suất dự đoán quan trọng.

Khi lớp hiếm hoặc lỗi có chi phí khác nhau, báo per-class metrics và confusion matrix thay vì chỉ accuracy.

### 6.2. Regression

- MAE: sai số tuyệt đối trung bình.
- RMSE: nhạy hơn với sai số lớn.
- Median absolute error: ít bị chi phối bởi outlier hơn MAE.
- R-squared: mức giải thích biến thiên so với baseline trung bình, nhưng có thể âm trên test.
- Error theo khoảng giá trị, nhóm hoặc điều kiện môi trường.

Với OOD, phân tích error theo khoảng extrapolation; một RMSE trung bình có thể che giấu sai số lớn ở miền ngoài train.

### 6.3. Ranking và retrieval

Có thể dùng Precision@k, Recall@k, MAP, NDCG hoặc hit rate tùy nhiệm vụ. Cần chia test theo người dùng, truy vấn, thời gian hoặc catalog mới nếu mục tiêu là khái quát hóa sang các điều kiện đó.

### 6.4. Robustness gap

Đặt metric ID và OOD:

$$
M_{\mathrm{ID}},\qquad M_{\mathrm{OOD}}.
$$

Với metric càng cao càng tốt:

$$
Gap=M_{\mathrm{ID}}-M_{\mathrm{OOD}}.
$$

Gap lớn thể hiện mức suy giảm khi chuyển điều kiện. Nhưng gap nhỏ không đủ: nếu cả hai metric đều thấp thì mô hình vẫn không đạt yêu cầu. Với loss/error càng thấp càng tốt, định nghĩa gap theo chiều ngược lại và ghi rõ quy ước.

### 6.5. Worst-group và average-group performance

Với các nhóm $g=1,\ldots,G$, có thể báo:

$$
M_{\mathrm{avg}}=\frac{1}{G}\sum_{g=1}^{G}M_g,
\qquad
M_{\mathrm{worst}}=\min_g M_g
$$

cho metric càng cao càng tốt. Average-group cho biết hiệu năng trên một nhóm điển hình; worst-group phát hiện nhóm yếu nhất. Cần báo kích thước từng nhóm vì worst-group với rất ít mẫu có thể có độ bất định lớn.

### 6.6. Calibration và selective prediction

Khi mô hình có thể từ chối dự đoán hoặc chuyển cho người kiểm tra:

- Coverage: tỷ lệ mẫu được mô hình tự xử lý.
- Risk: tỷ lệ lỗi trong số mẫu được xử lý.
- Risk-coverage curve: mức lỗi khi thay đổi ngưỡng confidence.

Một mô hình OOD có confidence cao nhưng sai là rủi ro lớn. Cần đánh giá calibration và khả năng phát hiện mẫu ngoài miền trên tập phù hợp.

## 7. Độ bất định và kích thước mẫu

Một điểm số OOD không nên được diễn giải mà không xét số mẫu và cấu trúc phụ thuộc.

### 7.1. Báo số lượng cùng metric

Ví dụ:

| Suite | Số mẫu | Accuracy |
| --- | ---: | ---: |
| ID | 10.000 | 94% |
| Camera mới | 80 | 83% |
| Ánh sáng yếu | 35 | 71% |

Accuracy 71% trên 35 mẫu có độ bất định lớn hơn nhiều so với 94% trên 10.000 mẫu. Cần xem khoảng tin cậy và số lượng theo lớp.

### 7.2. Khoảng tin cậy

Với accuracy trên $n$ mẫu độc lập, có thể dùng khoảng Wilson cho tỷ lệ đúng. Với metric phức tạp như F1, AUC hoặc RMSE, có thể dùng bootstrap.

Nếu các mẫu cùng thuộc khách hàng, bệnh nhân, thiết bị hoặc video, bootstrap theo hàng có thể đánh giá thấp độ bất định. Hãy resample theo đơn vị nhóm hoặc khối thời gian.

### 7.3. Chênh lệch giữa ID và OOD

Nếu ID và OOD độc lập, có thể ước lượng khoảng tin cậy cho từng metric và cho chênh lệch bằng bootstrap phù hợp. Nếu có cặp quan sát tương ứng (ví dụ cùng đối tượng dưới hai điều kiện), cần giữ cấu trúc cặp khi resample.

Không kết luận một mô hình tốt hơn chỉ vì điểm trung bình nhỉnh hơn một lượng nhỏ nếu khoảng bất định chồng lấn nhiều và số seed ít.

### 7.4. Lập kế hoạch cỡ mẫu

Cỡ mẫu cần dựa trên:

- Mức suy giảm nhỏ nhất có ý nghĩa nghiệp vụ.
- Tỷ lệ lỗi kỳ vọng.
- Số nhóm/điều kiện cần so sánh.
- Độ phụ thuộc trong nhóm.
- Độ rộng khoảng tin cậy mong muốn.

Với điều kiện hiếm, có thể chủ động thu thập thêm mẫu challenge. Khi lấy mẫu có chủ đích làm thay đổi tỷ lệ tự nhiên, không dùng tỷ lệ lỗi của challenge set để ước lượng prevalence production nếu chưa hiệu chỉnh thiết kế lấy mẫu.

## 8. Ngăn leakage trong kiểm thử điều kiện mới

Một phép kiểm tra OOD chỉ có ý nghĩa nếu mô hình không vô tình tiếp cận thông tin của test trong quá trình phát triển.

### 8.1. Leakage qua thực thể và bản sao

Các mẫu có liên quan cần ở cùng một phía:

- Ảnh gốc và các crop/augmentation của ảnh.
- Nhiều bản ghi của cùng khách hàng.
- Các đoạn từ cùng video.
- Nhiều phép đo của cùng thiết bị.
- Bản ghi trùng hoặc gần trùng.

Nếu bản sao hoặc mẫu gần giống lọt vào train, test có thể quá dễ.

### 8.2. Leakage qua thời gian

Không dùng thông tin chỉ được biết sau thời điểm dự đoán:

- Tổng kết cuối tháng để dự đoán sự kiện đầu tháng.
- Trạng thái sau xử lý để dự đoán quyết định trước xử lý.
- Nhãn được xác nhận sau thời điểm cắt nhưng bị gắn ngược vào feature.
- Rolling statistics tính trên cả tương lai.

Mỗi feature cần có timestamp availability, không chỉ timestamp của sự kiện.

### 8.3. Leakage qua preprocessing

Các bước như imputation, scaling, feature selection, dimensionality reduction và calibration phải được fit trên train (hoặc train folds trong cross-validation). Validation/test chỉ được transform bằng tham số đã fit.

Ví dụ, chuẩn hóa toàn bộ dataset trước khi chia có thể để thống kê test ảnh hưởng vào pipeline. Dùng Pipeline/ColumnTransformer giúp tránh lỗi này.

### 8.4. Leakage qua lựa chọn mô hình

Nếu liên tục xem điểm trên final test rồi thay kiến trúc, feature hoặc threshold, test đã trở thành validation. Cần:

- Chọn cấu hình bằng development validation.
- Khóa pipeline trước final test.
- Dùng prospective test mới nếu đã điều chỉnh sau khi xem final test.
- Ghi lại mọi lần test được mở và quyết định dựa trên nó.

### 8.5. Leakage qua nhãn và quy tắc tạo test

Nếu điều kiện test được chọn sau khi xem lỗi mô hình, test có thể bị thiên lệch về những tình huống làm mô hình thất bại. Điều này hữu ích cho debugging nhưng không phải ước lượng độc lập.

Nên xác định điều kiện cần kiểm tra từ yêu cầu triển khai, phân tích rủi ro hoặc kiến thức miền trước khi xem kết quả cuối. Nếu tạo challenge set sau phân tích lỗi, giữ nó ở vai trò development challenge và xây dựng một tập xác nhận độc lập.

## 9. Quy trình thiết kế một chiến dịch đánh giá

### 9.1. Viết test charter

Trước khi lấy mẫu, ghi một bản mô tả ngắn:

1. **Mục tiêu:** mô hình cần tổng quát hóa sang điều kiện nào?
2. **Đơn vị:** mẫu, khách hàng, thiết bị, địa điểm hay thời gian?
3. **Điều kiện mới:** giá trị/nhóm nào không được xuất hiện trong train?
4. **Phạm vi:** các trường hợp nào nằm trong/ngoài mục tiêu?
5. **Metric chính:** chỉ số nào quyết định đạt/không đạt?
6. **Ngưỡng chấp nhận:** mức hiệu năng tối thiểu hoặc suy giảm tối đa?
7. **Cỡ mẫu:** cần bao nhiêu mẫu và bao nhiêu nhóm?
8. **Quy tắc nhãn:** ai xác nhận và xử lý bất đồng thế nào?
9. **Quyền truy cập:** ai được xem test và dùng test vào mục đích nào?

### 9.2. Chia dữ liệu theo thứ tự đúng

Một trình tự an toàn:

1. Xác định nhóm/miền/thời gian từ metadata có sẵn.
2. Tách final holdout theo điều kiện mục tiêu.
3. Chỉ dùng phần còn lại để tạo train và development validation.
4. Fit preprocessing và mô hình trong train.
5. Chọn hyperparameter/checkpoint bằng validation.
6. Khóa pipeline và metric.
7. Đánh giá final holdout một lần theo charter.
8. Báo cáo kết quả tổng và theo suite.

Nếu cần cross-validation, dùng group-aware hoặc time-aware folds thay vì random KFold khi dữ liệu có cấu trúc.

### 9.3. Ngưỡng đạt/không đạt

Đặt tiêu chí trước khi test, ví dụ:

- Macro-F1 trên từng domain không thấp hơn ngưỡng nghiệp vụ.
- Recall lớp an toàn không thấp hơn mức yêu cầu.
- Robustness gap không vượt quá mức chấp nhận.
- Worst-group performance đạt yêu cầu tối thiểu.
- Calibration/OOD detection đáp ứng ngưỡng.

Không chọn ngưỡng sau khi xem kết quả để hợp thức hóa một mô hình đã thất bại.

### 9.4. Báo cáo kết quả

Một báo cáo nên có:

- Mục tiêu và điều kiện mới đã định nghĩa.
- Cách split và số nhóm/mẫu.
- Baseline ID và các test suite OOD.
- Metric tổng, per-class, per-group và worst-group.
- Khoảng bất định hoặc kết quả nhiều seed.
- Các lỗi đại diện và mức độ nghiêm trọng.
- Giới hạn của dữ liệu/test.
- Quyết định triển khai, điều kiện giám sát và kế hoạch thu thập thêm dữ liệu.

## 10. Ví dụ thiết kế kiểm thử theo tình huống

### 10.1. Dự báo nhu cầu ở cửa hàng mới

**Mục tiêu:** dự báo doanh số cho cửa hàng chưa có trong dữ liệu huấn luyện.

- Đơn vị split: store ID.
- Train: cửa hàng A–H trong các giai đoạn lịch sử.
- Validation: cửa hàng I.
- Final test: cửa hàng J và K.
- Temporal constraint: chỉ dùng feature có trước thời điểm dự báo.
- Metric: MAE/RMSE theo cửa hàng, weighted error và worst-store error.

Không chia ngẫu nhiên từng ngày bán hàng vì cùng một cửa hàng sẽ xuất hiện ở train và test. Nếu mục tiêu là dự báo tương lai ở cửa hàng hiện hữu, cần thêm temporal test riêng.

### 10.2. Nhận diện lỗi thiết bị mới

**Mục tiêu:** phát hiện lỗi trên model thiết bị chưa từng thấy.

- Train trên một số model thiết bị.
- Validation giữ lại một model để chọn threshold.
- Test giữ lại model khác.
- Stress test theo tải, nhiệt độ và độ nhiễu sensor.
- Báo recall lỗi, false alarm rate và detection delay theo model.

Nếu nhãn lỗi rất hiếm, accuracy không đủ. Cần đủ số sự kiện lỗi và báo khoảng bất định theo thiết bị.

### 10.3. Phân loại ảnh dưới điều kiện ánh sáng mới

**Mục tiêu:** kiểm tra mô hình có phụ thuộc ánh sáng thu thập hay không.

- Train/validation/test gốc tách theo đối tượng hoặc phiên chụp.
- Tạo challenge suite ánh sáng yếu bằng dữ liệu thật được gán nhãn.
- Có thể thêm corruption suite với các mức sáng tổng hợp.
- So sánh dự đoán trên ảnh gốc và biến đổi tương ứng.
- Kiểm tra lớp nào suy giảm mạnh và confidence có được hiệu chuẩn không.

Ảnh tổng hợp chỉ là một phần kiểm tra; dữ liệu ánh sáng yếu thực tế có thể có noise, blur và thay đổi màu khác với phép biến đổi nhân tạo.

### 10.4. Phân loại văn bản trên chủ đề mới

**Mục tiêu:** đánh giá mô hình khi xuất hiện tổ hợp thuật ngữ mới.

- Giữ lại một số chủ đề hoặc nguồn văn bản.
- Bảo đảm các từ/thành phần cơ bản vẫn có trong train nếu muốn kiểm tra compositional generalization.
- Tách văn bản gần trùng theo tài liệu gốc.
- Đánh giá macro-F1 và confusion matrix trên chủ đề giữ lại.
- Audit các lỗi do từ hiếm, phủ định, viết tắt và ngữ cảnh.

## 11. Thực hành Python: Group holdout và đánh giá theo điều kiện

Ví dụ dùng dữ liệu phân loại giả lập với các domain. Ta giữ một số domain hoàn toàn khỏi train, fit preprocessing bên trong Pipeline và báo cáo metric theo từng domain.

~~~python
import numpy as np
import pandas as pd
from sklearn.datasets import make_classification
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
)

# Tao du lieu minh hoa va gan moi mau vao mot domain.
X, y = make_classification(
    n_samples=2400,
    n_features=12,
    n_informative=7,
    n_redundant=2,
    weights=[0.7, 0.3],
    class_sep=1.0,
    random_state=42,
)
rng = np.random.default_rng(42)
domains = np.repeat(
    np.array(["site_A", "site_B", "site_C", "site_D",
              "site_E", "site_F"]),
    repeats=400,
)
# Tao covariate shift nhe giua cac domain tren feature dau tien.
domain_offsets = pd.Series(domains).map({
    "site_A": -0.8,
    "site_B": -0.4,
    "site_C": 0.0,
    "site_D": 0.3,
    "site_E": 0.7,
    "site_F": 1.1,
}).to_numpy()
X[:, 0] += domain_offsets

order = rng.permutation(len(y))
X = X[order]
y = y[order]
domains = domains[order]

# GroupShuffleSplit giu moi domain tron ven o mot phia.
splitter = GroupShuffleSplit(
    n_splits=1,
    test_size=2,
    random_state=7,
)
train_idx, test_idx = next(
    splitter.split(X, y, groups=domains)
)

X_train, X_test = X[train_idx], X[test_idx]
y_train, y_test = y[train_idx], y[test_idx]
train_domains = domains[train_idx]
test_domains = domains[test_idx]

assert set(train_domains).isdisjoint(set(test_domains))

model = make_pipeline(
    StandardScaler(),
    LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
        random_state=42,
    ),
)
model.fit(X_train, y_train)
pred = model.predict(X_test)

def metrics_for(y_true, y_pred):
    return {
        "n": len(y_true),
        "accuracy": accuracy_score(y_true, y_pred),
        "balanced_accuracy": balanced_accuracy_score(
            y_true, y_pred
        ),
        "macro_f1": f1_score(
            y_true, y_pred, average="macro",
            zero_division=0,
        ),
    }

print("Train domains:", sorted(set(train_domains)))
print("Held-out domains:", sorted(set(test_domains)))
print("Overall OOD:", metrics_for(y_test, pred))

rows = []
for domain in sorted(set(test_domains)):
    mask = test_domains == domain
    row = {"domain": domain}
    row.update(metrics_for(y_test[mask], pred[mask]))
    rows.append(row)

print(pd.DataFrame(rows))
~~~

### 11.1. Ý nghĩa của ví dụ

- GroupShuffleSplit giữ domain nguyên vẹn giữa train và test.
- Assertion kiểm tra không có domain giao nhau.
- StandardScaler nằm trong Pipeline nên chỉ fit trên train.
- Kết quả theo từng domain giúp thấy một domain yếu có thể bị che khuất bởi điểm tổng.
- Dữ liệu được sinh ngẫu nhiên chỉ để minh họa cú pháp split; nó không mô phỏng một domain shift thực và không thể dùng làm bằng chứng mô hình tổng quát hóa tốt.

### 11.2. Temporal split

Với dữ liệu thời gian, dùng một mốc cutoff và chỉ lấy dữ liệu quá khứ cho train:

~~~python
import pandas as pd

# df co cot timestamp, target va cac feature da duoc tinh point-in-time.
df = df.sort_values("timestamp").copy()
cutoff = pd.Timestamp("2025-01-01", tz="UTC")

train_df = df[df["timestamp"] < cutoff]
test_df = df[df["timestamp"] >= cutoff]

assert train_df["timestamp"].max() < test_df["timestamp"].min()
~~~

Mốc ngày trong ví dụ chỉ minh họa. Dự án thật cần chọn cutoff theo thời điểm triển khai, độ trễ nhãn và đủ dữ liệu cho từng giai đoạn.

## 12. Kiểm thử OOD detection và quyết định từ chối dự đoán

Một mô hình phân loại thông thường thường buộc mọi đầu vào vào một trong các lớp đã biết. Khi gặp điều kiện mới hoặc lớp mới, mô hình vẫn có thể đưa ra xác suất rất cao dù dự đoán sai.

### 12.1. Phân biệt OOD detection và classification

- **Classification:** chọn nhãn trong tập lớp đã biết.
- **OOD detection:** xác định đầu vào có khác miền dữ liệu đã biết hay không.
- **Novelty detection:** tìm mẫu mới hoặc bất thường so với dữ liệu nền.
- **Selective prediction:** mô hình có thể từ chối dự đoán hoặc chuyển trường hợp khó cho người xử lý.

OOD detection không thay thế đánh giá phân loại. Một mô hình có thể phát hiện đầu vào lạ nhưng vẫn phân loại kém trên điều kiện mới thuộc cùng lớp.

### 12.2. Confidence không phải thước đo OOD đáng tin cậy

Softmax confidence cao không đảm bảo mẫu nằm trong phân phối train. Neural network có thể tự tin trên ảnh ngoài miền hoặc dữ liệu bị biến đổi mạnh.

Có thể đánh giá:

- Confidence/entropy distribution trên ID và OOD.
- Khoảng cách embedding tới train data.
- Energy score hoặc các OOD scores phù hợp mô hình.
- Tỷ lệ phát hiện OOD tại một false positive rate định trước.
- AUROC/AUPR cho nhiệm vụ phân biệt ID và OOD.

Không chọn ngưỡng OOD trên final test. Ngưỡng cần được chọn trên validation có cả ID và điều kiện ngoài miền đại diện cho mục tiêu.

### 12.3. Selective prediction

Nếu mô hình chỉ dự đoán khi confidence vượt ngưỡng $\tau$, coverage:

$$
Coverage(\tau)=
\frac{\#\{i:\ confidence_i\ge\tau\}}{N}.
$$

Risk trên các mẫu được nhận:

$$
Risk(\tau)=
\frac{\#\{\text{dự đoán sai được nhận}\}}
{\#\{\text{dự đoán được nhận}\}}.
$$

Báo risk-coverage curve cho biết mô hình giảm lỗi bằng cách từ chối bao nhiêu trường hợp. Trong ứng dụng thật, cần tính cả chi phí review thủ công và hậu quả của trường hợp bị từ chối.

### 12.4. Điều kiện mới có thể vẫn thuộc miền được hỗ trợ

Không phải mọi điều kiện mới đều là OOD. Một camera mới có thể tạo feature distribution hơi khác nhưng vẫn thuộc cùng bài toán. Ngược lại, một lớp sản phẩm hoàn toàn mới có thể nằm ngoài label space.

Test charter cần phân biệt:

- Condition shift trong các lớp đã biết.
- Domain shift nhưng cùng mục tiêu.
- Novel class hoặc open-set input.
- Corruption ngoài mức vận hành hợp lý.

Các trường hợp này cần metric và quyết định xử lý khác nhau.

## 13. Theo dõi khả năng khái quát sau triển khai

Test trước triển khai chỉ là ảnh chụp tại một thời điểm. Điều kiện vận hành có thể thay đổi sau đó.

### 13.1. Monitoring theo slice

Theo dõi metric theo:

- Thời gian.
- Nguồn/địa điểm/thiết bị.
- Nhóm người dùng hoặc loại thực thể.
- Khoảng giá trị feature quan trọng.
- Lớp và loại lỗi.

Không chỉ xem metric tổng. Nếu một domain nhỏ suy giảm nghiêm trọng, trung bình toàn hệ thống có thể vẫn đẹp.

### 13.2. Data drift và concept drift

Data drift có thể được theo dõi bằng thay đổi phân phối feature, missing rate, category mới hoặc embedding distribution. Nhưng data drift không tự động đồng nghĩa hiệu năng giảm.

Concept drift cần nhãn mới hoặc tín hiệu phản hồi để đánh giá quan hệ dự đoán–thực tế. Nếu nhãn đến trễ, cần theo dõi label maturity và không kết luận quá sớm.

### 13.3. Trigger đánh giá lại

Đặt trigger dựa trên:

- Metric validation/production có nhãn giảm dưới ngưỡng.
- Tỷ lệ OOD hoặc từ chối dự đoán tăng.
- Feature missing hoặc out-of-range tăng mạnh.
- Xuất hiện domain/thiết bị/nhóm mới.
- Thay đổi quy trình nghiệp vụ hoặc nguồn dữ liệu.

Trigger cần dẫn đến quy trình kiểm tra, không tự động tái huấn luyện trên dữ liệu chưa được xác minh.

### 13.4. Version hóa test suite

Lưu:

- Phiên bản dữ liệu và nhãn.
- Mã tạo split/challenge.
- Danh sách ID mẫu hoặc quy tắc truy xuất.
- Điều kiện, severity, seed.
- Phiên bản model và preprocessing.
- Metric, khoảng bất định và ngưỡng.

Khi test suite thay đổi, ghi rõ thay đổi nào làm kết quả giữa các phiên bản không còn so sánh trực tiếp.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ dùng random split | Không đo được chuyển sang nhóm/thời gian/miền mới. | Bổ sung group, temporal hoặc domain holdout theo deployment. |
| Nói "OOD" mà không định nghĩa điều kiện | Không biết test đo điều gì. | Viết test charter và định nghĩa trục điều kiện. |
| Chia theo hàng khi có nhiều mẫu cùng thực thể | Leakage và điểm test lạc quan. | Group split theo thực thể gốc. |
| Trộn dữ liệu tương lai vào train | Đánh giá không mô phỏng triển khai. | Temporal split và point-in-time features. |
| Dùng challenge set để tuning rồi báo final | Challenge set đã thành validation. | Giữ final holdout/prospective test riêng. |
| Chỉ dùng corruption tổng hợp | Không phản ánh đầy đủ điều kiện thực. | Bổ sung dữ liệu thực và kiểm tra tính hợp lệ biến đổi. |
| Tạo stress quá cực đoan | Đo trường hợp không liên quan vận hành. | Chọn severity theo phạm vi thực tế và rủi ro. |
| Chỉ báo accuracy trung bình | Che khuất lớp hiếm hoặc worst-group. | Báo per-class, per-group và worst-group. |
| So sánh metric mà không báo cỡ mẫu | Kết luận quá tự tin ở nhóm nhỏ. | Báo n, khoảng tin cậy và đơn vị độc lập. |
| Dùng bootstrap theo hàng với dữ liệu nhóm | Khoảng bất định quá hẹp. | Bootstrap theo khách hàng, thiết bị hoặc khối thời gian. |
| Tin confidence cao trên OOD | Mô hình có thể sai rất tự tin. | Đánh giá calibration và OOD detection riêng. |
| Dùng test để chọn threshold | Leakage qua model selection. | Chọn bằng validation, test một lần. |
| Chỉ theo dõi data drift | Không biết hiệu năng thực có giảm không. | Kết hợp drift với nhãn/metric khi có thể. |
| Gộp các domain có quy mô khác nhau mà không nói cách tính | Trung bình có thể bị nhóm lớn chi phối. | Báo cả sample-weighted và group-average. |
| Không version hóa test | Không tái lập hoặc so sánh được qua thời gian. | Lưu dataset/split/model/version và quy tắc test. |

## 15. Bài tập tự luyện

### Bài 1 — Chọn cách chia

Một ứng dụng có 50.000 giao dịch từ 2.000 khách hàng. Mục tiêu là dự đoán cho khách hàng chưa từng xuất hiện.

a. Vì sao random split theo giao dịch không phù hợp?

b. Nên dùng cách chia nào?

c. Đơn vị nào phải không giao nhau giữa train và test?

### Bài 2 — Kiểm thử tương lai

Một mô hình dự báo nhu cầu được huấn luyện trên dữ liệu 2022–2024 và sẽ triển khai trong năm 2025.

a. Thiết kế temporal test.

b. Nêu hai loại leakage theo thời gian.

c. Nếu nhãn doanh số được chốt sau 14 ngày, cần xử lý thế nào?

### Bài 3 — Domain holdout

Một mô hình nhận diện lỗi có dữ liệu từ 5 nhà máy. Mục tiêu là triển khai ở nhà máy mới.

a. Đề xuất leave-one-factory-out.

b. Nên báo metric nào theo nhà máy?

c. Vì sao cần báo số mẫu lỗi mỗi nhà máy?

### Bài 4 — Compositional generalization

Mô hình đã thấy xe tải, trời mưa, ban đêm riêng rẽ nhưng chưa thấy xe tải chạy ban đêm dưới mưa lớn.

a. Đây là kiểu kiểm thử gì?

b. Làm sao bảo đảm test không chỉ là kiểm thử một lớp/miền hoàn toàn mới?

c. Nêu metric và phân tích lỗi phù hợp.

### Bài 5 — Stress test

Một mô hình OCR được thử với blur severity từ 0 đến 5. Accuracy lần lượt là 98%, 97%, 94%, 85%, 61%, 20%.

a. Mức nào bắt đầu có suy giảm đáng kể?

b. Vì sao cần xác định mức blur thực tế?

c. Nên báo cáo đường cong như thế nào?

### Bài 6 — Metric theo nhóm

Một mô hình có accuracy 92% trên 10.000 mẫu ID, 80% trên 100 mẫu ở domain A và 60% trên 20 mẫu ở domain B.

a. Có thể kết luận domain B chắc chắn kém nhất không?

b. Cần bổ sung thông tin gì?

c. Vì sao accuracy tổng có thể gây hiểu nhầm?

### Bài 7 — Leakage

Một tập ảnh được chia thành train/test sau khi đã tạo 10 crop từ mỗi ảnh gốc.

a. Rủi ro là gì?

b. Nên split ở bước nào?

c. Cần kiểm tra gì thêm nếu nhiều ảnh cùng một người?

### Bài 8 — OOD detection

Mô hình phân loại đưa ra softmax confidence 0,99 trên ảnh từ camera mới nhưng dự đoán sai.

a. Vì sao confidence không chứng minh ảnh thuộc ID?

b. Nêu hai cách đánh giá OOD detection.

c. Ngưỡng từ chối nên được chọn trên tập nào?

### Bài 9 — Test charter

Thiết kế kiểm thử cho mô hình dự báo lỗi máy móc ở điều kiện nhiệt độ cao chưa xuất hiện trong train.

a. Viết mục tiêu và điều kiện giữ lại.

b. Chọn đơn vị split.

c. Đề xuất metric chính, metric phụ và cỡ mẫu cần quan tâm.

d. Nêu điều kiện để kết luận mô hình sẵn sàng triển khai.

### Gợi ý tự đối chiếu

1. (a) Cùng khách hàng có thể xuất hiện cả train/test, tạo leakage theo thực thể. (b) GroupShuffleSplit/GroupKFold theo customer ID. (c) Customer ID phải không giao nhau.
2. (a) Train đến cutoff trước 2025, validation ở một giai đoạn sau, test ở giai đoạn 2025 chưa dùng. (b) Feature tổng hợp từ tương lai và nhãn chưa trưởng thành. (c) Chỉ dùng các cohort có đủ 14 ngày quan sát hoặc mô phỏng đúng độ trễ.
3. (a) Lần lượt giữ một nhà máy làm test, các nhà máy còn lại train; lặp lại. (b) Recall, precision, false alarm rate và detection delay. (c) Nhóm ít lỗi có khoảng bất định lớn và có thể không đủ power.
4. (a) Compositional holdout. (b) Giữ từng thành phần có đại diện trong train, chỉ giữ lại tổ hợp mục tiêu. (c) Recall/precision theo lớp, confusion matrix và phân tích lỗi điều kiện giao nhau.
5. (a) Có thể từ severity 3 (85%) so với baseline 98%, nhưng ngưỡng có ý nghĩa phải định trước. (b) Blur quá mạnh có thể không xảy ra hoặc không còn đọc được trong vận hành. (c) Vẽ metric theo severity, báo n và khoảng bất định từng mức.
6. (a) Không chắc; domain B chỉ có 20 mẫu. (b) Số mẫu theo lớp, khoảng tin cậy, nhóm/đơn vị độc lập và nhiều domain/seed nếu có. (c) 10.000 mẫu ID áp đảo trung bình và che khuất domain yếu.
7. (a) Crop từ cùng ảnh gốc có thể nằm ở cả hai tập. (b) Split ảnh gốc trước khi crop/augmentation. (c) Group theo người/đối tượng để tránh nhiều ảnh của cùng người lọt qua hai phía.
8. (a) Softmax có thể overconfident ngoài miền. (b) AUROC/AUPR ID-vs-OOD, FPR ở TPR định trước, energy/distance score. (c) Validation có ID và OOD đại diện, không phải final test.
9. (a) Mục tiêu là đo recall lỗi ở nhiệt độ vượt khoảng train; xác định dải nhiệt độ và nguồn thiết bị. (b) Theo thiết bị/máy hoặc đợt vận hành nếu có phụ thuộc. (c) Recall lỗi là metric chính, false alarm và detection delay là phụ; cỡ mẫu cần đủ số sự kiện lỗi và máy độc lập. (d) Đạt ngưỡng từng nhóm, khoảng bất định chấp nhận được, không vi phạm constraint và có kế hoạch monitoring.

## 16. Checklist thiết kế kiểm thử điều kiện chưa từng gặp

- [ ] Đã mô tả điều kiện triển khai và câu hỏi đánh giá?
- [ ] Đã định nghĩa cụ thể điều kiện nào chưa xuất hiện trong train?
- [ ] Đã chọn đúng đơn vị độc lập để split?
- [ ] Đã phân biệt test ID, group/domain/time holdout và challenge suite?
- [ ] Đã giữ lại tổ hợp điều kiện nếu cần kiểm tra compositional generalization?
- [ ] Đã xác định stress severity trong phạm vi hợp lý?
- [ ] Biến đổi challenge có bảo toàn nhãn và có metadata?
- [ ] Đã tách development validation khỏi final holdout?
- [ ] Đã kiểm tra leakage theo thực thể, thời gian, preprocessing và tuning?
- [ ] Đã chọn metric phù hợp chi phí lỗi và mất cân bằng?
- [ ] Đã báo số mẫu, số nhóm và khoảng bất định?
- [ ] Đã phân tích per-class, per-domain và worst-group?
- [ ] Đã đánh giá calibration/OOD nếu cần từ chối dự đoán?
- [ ] Đã định nghĩa ngưỡng đạt/không đạt trước khi xem test?
- [ ] Đã version hóa test suite, split, model và preprocessing?
- [ ] Đã có kế hoạch monitoring và trigger đánh giá lại sau triển khai?

## 17. Tổng kết

Đánh giá khả năng khái quát trên điều kiện chưa từng gặp cần định nghĩa rõ điều kiện mới và mô phỏng đúng câu hỏi triển khai. Random split đo hiệu năng trên mẫu tương tự phân phối đã thấy; group holdout, temporal split, domain holdout, condition holdout và compositional holdout đo những năng lực chuyển đổi khác nhau.

Challenge set và stress test giúp tìm điểm yếu có chủ đích, nhưng cần bảo đảm biến đổi hợp lý, nhãn còn đúng và tập test không bị dùng lặp lại để tuning. Báo cáo cần có metric tổng, per-class, per-domain, worst-group, cỡ mẫu và khoảng bất định. Khi mô hình có thể từ chối dự đoán, cần đánh giá risk-coverage và OOD detection riêng; confidence cao không đồng nghĩa dữ liệu thuộc miền đã biết.

Một chiến dịch đánh giá tốt giữ ranh giới độc lập giữa train, validation và final test; ngăn leakage theo nhóm/thời gian/preprocessing; xác định ngưỡng trước khi mở test; version hóa test suite và tiếp tục monitoring sau triển khai.

**Test tốt không chỉ hỏi mô hình làm được gì trên dữ liệu quen thuộc, mà phải chỉ rõ mô hình còn đứng vững đến đâu khi môi trường, nguồn dữ liệu hoặc tổ hợp điều kiện thay đổi.**
