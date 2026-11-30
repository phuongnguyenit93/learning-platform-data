# Membership inference và model extraction: đánh giá rủi ro riêng tư của mô hình AI

> **Chương:** Privacy trong Machine Learning và AI  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **membership inference attack (MIA)** và **model extraction attack**; nhận diện mục tiêu, dữ liệu đầu vào, kết quả và tác động khác nhau của hai loại tấn công.
2. Phân tích threat model theo quyền truy cập **black-box, gray-box và white-box**, bao gồm API, giao diện dự đoán, log, checkpoint và pipeline triển khai.
3. Hiểu vì sao mô hình có thể ghi nhớ hoặc bộc lộ dấu hiệu liên quan đến dữ liệu huấn luyện, và vì sao hành vi dự đoán quá đặc thù có thể giúp sao chép chức năng mô hình.
4. Thiết kế thử nghiệm membership inference và extraction có kiểm soát, dữ liệu phù hợp, baseline, metric, ngưỡng và giới hạn diễn giải.
5. Lựa chọn biện pháp giảm thiểu như giảm overfitting, differential privacy, giới hạn đầu ra, quản lý truy vấn, kiểm soát checkpoint và giám sát bất thường.
6. Đánh giá trade-off giữa quyền riêng tư, chất lượng mô hình, công bằng, khả năng sử dụng và chi phí vận hành; lập hồ sơ rủi ro, kiểm thử lại và xử lý sự cố.
7. Liên hệ các kết quả kỹ thuật với mục đích xử lý, tối thiểu hóa dữ liệu, lưu giữ, chia sẻ nhà cung cấp và quyền của chủ thể dữ liệu.

## 2. Hai loại tấn công, hai câu hỏi khác nhau

Mô hình học máy có thể tạo ra đầu ra mang dấu vết của quá trình huấn luyện. Các dấu vết đó có thể được khai thác để suy luận thông tin về dữ liệu hoặc để xây dựng một mô hình thay thế.

**Membership inference** đặt câu hỏi:

> “Một bản ghi cụ thể có nằm trong tập dữ liệu đã dùng để huấn luyện mô hình này hay không?”

**Model extraction** đặt câu hỏi:

> “Tôi có thể dùng các đầu vào và đầu ra quan sát được để tạo một mô hình thay thế có hành vi gần giống mô hình đích hay không?”

| Khía cạnh | Membership inference (MIA) | Model extraction |
|---|---|---|
| **Mục tiêu** | Suy đoán sự hiện diện của một bản ghi trong tập train | Sao chép chức năng hoặc hành vi dự đoán của mô hình |
| **Đối tượng bị ảnh hưởng** | Cá nhân có bản ghi được kiểm tra, nhất là dữ liệu nhạy cảm | Chủ sở hữu mô hình; người dùng và chủ thể dữ liệu có thể chịu tác động gián tiếp |
| **Tài sản nhắm tới** | Thông tin về tập huấn luyện | Cấu trúc hành vi, quyết định và năng lực mô hình |
| **Đầu vào của kẻ tấn công** | Bản ghi cần kiểm tra, đầu ra mô hình, đôi khi dữ liệu phụ trợ | Truy vấn được chọn, đầu ra API, nhãn, xác suất hoặc điểm số |
| **Kết quả** | Nhãn/điểm tin cậy “member” hoặc “non-member” | Mô hình thay thế, chiến lược dự đoán hoặc bản sao chức năng |
| **Tác động chính** | Tiết lộ một cá nhân có liên quan đến tập dữ liệu, có thể tiết lộ ngữ cảnh nhạy cảm | Chiếm dụng năng lực mô hình, làm suy yếu kiểm soát truy cập; có thể tạo mô hình thay thế cũng mang rủi ro dữ liệu |
| **Biện pháp trọng tâm** | Giảm ghi nhớ, kiểm soát rò rỉ và đánh giá bằng privacy attack | Quản lý API, giới hạn truy vấn, bảo vệ model artifact và phát hiện khai thác có hệ thống |

Hai tấn công có thể cùng xuất hiện trong một cuộc điều tra, nhưng **không thể dùng kết quả của tấn công này thay kết quả của tấn công kia**. Một MIA thành công không chứng minh mô hình đã bị sao chép; một mô hình thay thế có fidelity cao cũng không tự chứng minh dữ liệu huấn luyện có thể bị nhận diện.

### 2.1. Tại sao đây là vấn đề quyền riêng tư?

Giả sử mô hình được huấn luyện trên hồ sơ bệnh án, dữ liệu tài chính hoặc lịch sử sử dụng dịch vụ. Nếu kẻ tấn công suy luận được một người có bản ghi trong tập train, họ có thể kết hợp thông tin đó với dữ liệu ngoài để suy ra người này từng tham gia một chương trình điều trị, xuất hiện trong một nhóm khách hàng hoặc có quan hệ với một dịch vụ cụ thể.

**Membership không tự nó tiết lộ toàn bộ nội dung bản ghi.** Tác động phụ thuộc vào việc thông tin “có mặt trong tập dữ liệu” có nhạy cảm đến mức nào, kẻ tấn công đã biết gì trước đó và họ có thể kết hợp kết quả với nguồn dữ liệu nào.

### 2.2. Tại sao model extraction liên quan tới quyền riêng tư?

Extraction thường được xếp vào nhóm bảo vệ mô hình, sở hữu trí tuệ hoặc an toàn API. Tuy vậy, nó vẫn có ý nghĩa với quyền riêng tư:

- Mô hình thay thế có thể được dùng để mở rộng suy luận trên dữ liệu khác hoặc chạy ngoài các kiểm soát ban đầu.
- Kẻ tấn công có thể sử dụng phản hồi chi tiết của API để xây dựng dữ liệu truy vấn hoặc mô hình phụ, rồi thử tiếp MIA hoặc suy luận thuộc tính.
- Một mô hình bị sao chép có thể làm lan rộng hành vi ghi nhớ hoặc đầu ra nhạy cảm của mô hình gốc.
- Nếu mô hình thay thế được phát hành, tổ chức có thể mất khả năng kiểm soát môi trường, log, giới hạn truy vấn và quy trình xóa dữ liệu liên quan.

Không nên phóng đại: **extraction không đồng nghĩa với việc kẻ tấn công khôi phục được dữ liệu train**. Cần đo riêng fidelity, rủi ro suy luận và nguy cơ tiết lộ dữ liệu.

## 3. Threat model: kẻ tấn công quan sát được gì?

Trước khi đánh giá, cần mô tả mô hình đích, bề mặt truy cập, năng lực và mục tiêu của kẻ tấn công. Cụm từ “mô hình có thể bị tấn công” quá chung để xây test.

### 3.1. Các mức truy cập thường gặp

| Mức | Thông tin đối phương có thể có | Ví dụ |
|---|---|---|
| **Black-box** | Chỉ gửi input và quan sát output qua API/giao diện | Người dùng dịch vụ dự đoán có thể gửi câu hỏi hoặc dữ liệu |
| **Gray-box** | Có thêm một phần thông tin như loại mô hình, schema, một số dữ liệu phụ trợ hoặc xác suất đầu ra | Đối tác tích hợp biết loại classifier và nhận confidence score |
| **White-box** | Có quyền xem trọng số, kiến trúc, gradient, checkpoint hoặc trạng thái nội bộ theo phạm vi | Người nội bộ hoặc bên có quyền truy cập artifact mô hình |
| **Training-data auxiliary access** | Có tập dữ liệu tham chiếu cùng phân phối hoặc thông tin nền | Nhà nghiên cứu biết nguồn dữ liệu công khai tương tự |
| **Repeated-query access** | Có thể gửi nhiều truy vấn qua thời gian, tài khoản hoặc tenant khác nhau | API không có giới hạn truy vấn hoặc phân bổ quota yếu |

Các nhãn trên mô tả **thông tin và quyền thực tế**, không phải cấp độ bảo mật chính thức. Một API black-box trả xác suất đầy đủ và cho hàng triệu truy vấn có thể tạo bề mặt rủi ro đáng kể.

### 3.2. Mô tả mục tiêu và giả định

Một threat model tối thiểu cần trả lời:

- Mô hình được dùng cho mục đích nào và đã huấn luyện trên loại dữ liệu nào?
- Bản ghi cần kiểm tra thuộc nhóm dữ liệu nào? Có dữ liệu nhạy cảm hoặc trẻ em không?
- Người tấn công cần biết trước những gì về cá nhân hoặc phân phối dữ liệu?
- Họ có được truy cập xác suất, logits, embedding, top-k, score hay chỉ nhãn?
- Có thể tạo nhiều tài khoản hoặc phân phối truy vấn qua nhiều IP/token không?
- Có dữ liệu shadow/auxiliary nào giúp xây attack model?
- Kết quả được xem là thành công theo tiêu chí nào và tác động đến cá nhân ra sao?
- Có các kiểm soát trước đó như DP training, hạn chế output, quota, logging hay không?

Không giả định mọi kẻ tấn công đều biết phân phối train, cũng không giả định họ luôn có dữ liệu phụ trợ hoàn hảo. Nên đánh giá nhiều kịch bản thực tế và kịch bản bảo thủ có lý do.

## 4. Membership inference hoạt động như thế nào?

### 4.1. Tín hiệu từ việc ghi nhớ

Một mô hình quá khớp dữ liệu train (*overfitting*) có thể dự đoán bản ghi đã gặp tốt hoặc tự tin hơn so với bản ghi tương tự chưa từng thấy. Kẻ tấn công dùng sự khác biệt này để suy đoán membership.

Với classifier, một cách đơn giản là quan sát:

- Loss trên bản ghi cần kiểm tra.
- Xác suất dự đoán cho nhãn thật.
- Confidence hoặc entropy.
- Sự khác biệt giữa các mô hình shadow được huấn luyện trên tập có/không có bản ghi.
- Các đặc trưng đầu ra khác như margin giữa hai lớp cao nhất.

Các tín hiệu này **không luôn đáng tin**. Một mô hình có thể tự tin với bản ghi chưa từng thấy; một bản ghi train có thể bị dự đoán sai hoặc có confidence thấp. MIA phải được đánh giá trên dữ liệu member và non-member có thiết kế phù hợp.

### 4.2. Ví dụ trực quan

Một mô hình phân loại ảnh cho đầu ra xác suất:

~~~text
Bản ghi A:
P(label đúng) = 0.99
Loss = 0.01

Bản ghi B:
P(label đúng) = 0.57
Loss = 0.56
~~~

Nếu A thuộc train còn B không thuộc train, chênh lệch có thể gợi ý membership. Nhưng kẻ tấn công thường **không biết nhãn membership của bản ghi cần kiểm tra**. Họ phải học một quy tắc từ dữ liệu tham chiếu, shadow model hoặc giả định thống kê.

Không thể kết luận “0.99 nghĩa là member”. Confidence cao có thể do bản ghi rất dễ, phân phối dữ liệu bị lệch hoặc mô hình vốn tự tin quá mức.

### 4.3. Shadow model và attack model

Một kỹ thuật nghiên cứu thường dùng:

1. Xây một hoặc nhiều tập dữ liệu phụ có phân phối gần với dữ liệu mục tiêu.
2. Huấn luyện các **shadow model** có kiến trúc hoặc quá trình train tương tự.
3. Ghi nhận đầu ra trên bản ghi đã nằm trong shadow train (*member*) và bản ghi không nằm trong shadow train (*non-member*).
4. Dùng các đặc trưng đầu ra để huấn luyện một **attack model** phân biệt hai nhóm.
5. Đánh giá attack model trên một tập kiểm tra tách biệt, với membership đã biết.

~~~mermaid
flowchart TD
    A["Dữ liệu phụ trợ đã được phê duyệt"] --> B["Tạo shadow train / shadow holdout"]
    B --> C["Huấn luyện shadow models"]
    C --> D["Lấy output cho member và non-member"]
    D --> E["Tạo đặc trưng: loss, confidence, entropy"]
    E --> F["Huấn luyện attack model"]
    G["Mô hình đích và bản ghi cần kiểm tra"] --> H["Thu output theo threat model"]
    F --> I["Attack model chấm điểm membership"]
    H --> I
    I --> J["Đánh giá theo threshold, FPR, precision và nhóm dữ liệu"]
~~~

Sơ đồ mô tả quy trình đánh giá trong **môi trường nghiên cứu được phê duyệt**. Dữ liệu phụ trợ cần được kiểm tra về quyền sử dụng và khả năng chứa dữ liệu thật; không lấy hồ sơ cá nhân của khách hàng làm dữ liệu attack tùy tiện.

### 4.4. Các kiểu tấn công MIA

- **Threshold/loss-based:** dùng loss hoặc confidence để phân loại membership.
- **Shadow-model-based:** học khác biệt giữa member và non-member từ nhiều shadow model.
- **Likelihood-ratio:** so sánh mức độ phù hợp đầu ra giữa những mô hình hoặc phân phối tham chiếu.
- **Embedding/representation-based:** khai thác đặc trưng ẩn hoặc biểu diễn khi có quyền truy cập tương ứng.
- **Label-only:** chỉ dùng nhãn dự đoán, đôi khi khai thác độ ổn định của nhãn khi biến đổi input.
- **Generative-model membership inference:** thử suy luận một mẫu văn bản/ảnh hoặc đoạn dữ liệu cụ thể có xuất hiện trong train hay không bằng tín hiệu likelihood, loss, perplexity hoặc so sánh đầu ra.

Không phải kỹ thuật nào cũng áp dụng được cho mọi kiến trúc. Attack success phụ thuộc quyền truy cập, phân phối dữ liệu, mô hình và phương pháp đánh giá.

## 5. Đánh giá MIA: metric nào có ý nghĩa?

Chỉ báo cáo “accuracy 90%” có thể gây hiểu nhầm nếu dữ liệu cân bằng nhân tạo, base rate thực tế rất thấp hoặc threshold được chọn sau khi xem test set.

| Metric | Ý nghĩa | Giới hạn |
|---|---|---|
| **Attack accuracy** | Tỷ lệ member/non-member được dự đoán đúng | Phụ thuộc tỷ lệ hai nhóm; dễ bị thổi phồng khi base rate nhân tạo |
| **AUC ROC** | Khả năng xếp hạng member cao hơn non-member trên nhiều threshold | Không tự cho biết precision tại FPR rất thấp |
| **TPR at low FPR** | Tỷ lệ phát hiện member khi tỷ lệ báo động giả bị khống chế | Cần đủ mẫu để ước lượng ổn định |
| **Precision** | Trong số bị kết luận member, tỷ lệ thực sự là member | Phụ thuộc base rate membership trong tình huống thực |
| **Advantage** | Chênh lệch TPR và FPR tại một threshold | Chỉ mô tả threshold cụ thể, không thay toàn bộ đánh giá |
| **Calibration** | Điểm attack score có tương ứng xác suất thực nghiệm hay không | Cần kiểm tra lại theo nhóm và phân phối triển khai |
| **Subgroup gap** | Chênh lệch khả năng suy luận giữa nhóm dữ liệu | Nhóm nhỏ gây bất định; cần tránh tái nhận diện trong báo cáo |

Một chỉ số thường được nghiên cứu là:

\[
\text{Advantage} = \text{TPR} - \text{FPR}
\]

Trong đó:

- **TPR** (true positive rate) là tỷ lệ member thật được attack phát hiện.
- **FPR** (false positive rate) là tỷ lệ non-member bị gán nhầm là member.

Advantage bằng 0 tại một threshold nghĩa là attack không phân biệt được hai nhóm theo tiêu chí đó; nó không chứng minh mô hình an toàn trước mọi MIA, mọi dữ liệu và mọi threat model.

### 5.1. Vì sao precision phụ thuộc base rate?

Giả sử trong một tình huống có 1% bản ghi là member của tập train. Một attack có TPR 80% và FPR 5%. Trong 10.000 trường hợp:

- Member thật: 100; phát hiện đúng khoảng 80.
- Non-member: 9.900; bị báo nhầm khoảng 495.
- Precision xấp xỉ \(80/(80+495) \approx 13,9\%\).

Attack có TPR tương đối cao nhưng phần lớn cảnh báo vẫn sai. Điều này quan trọng khi diễn giải tác động, thông báo hoặc đưa ra kết luận về một cá nhân.

Các con số trên chỉ minh họa phép tính Bayes, không phải benchmark của một mô hình thực tế.

### 5.2. Chọn threshold trước và báo cáo nhiều điểm vận hành

- Tách train/validation/test cho attack model.
- Chọn threshold trên validation theo mục tiêu đã nêu.
- Giữ test set độc lập để báo cáo kết quả cuối.
- Báo cáo AUC cùng TPR tại một số FPR thấp phù hợp.
- Nêu kích thước mẫu, khoảng tin cậy hoặc độ bất định.
- Không lựa threshold sau khi xem test rồi báo cáo như kết quả độc lập.
- Đánh giá precision dưới base rate gần với kịch bản thực tế nếu có căn cứ.

### 5.3. Đánh giá theo nhóm nhưng bảo vệ mẫu nhỏ

Một mô hình có thể rò rỉ membership mạnh hơn với một số nhóm, ví dụ nhóm có ít dữ liệu, hồ sơ hiếm hoặc dữ liệu nhạy cảm. Cần đo chênh lệch attack theo subgroup **khi có quyền và đủ mẫu**; gộp hoặc ẩn kết quả nhóm quá nhỏ để không tạo một báo cáo có thể tái nhận diện.

## 6. Model extraction: sao chép hành vi mô hình

### 6.1. Nguyên lý

Trong extraction, đối phương gửi nhiều đầu vào tới mô hình đích, thu các đầu ra và dùng chúng làm dữ liệu để huấn luyện **surrogate model** (mô hình thay thế). Mục tiêu có thể là sao chép chức năng phân loại, xấp xỉ decision boundary, tái tạo khả năng xếp hạng hoặc bắt chước câu trả lời của mô hình.

Quá trình khái quát:

1. Chọn không gian truy vấn và loại đầu vào.
2. Gửi truy vấn tới API/giao diện mô hình đích.
3. Lưu đầu ra mà API trả về.
4. Huấn luyện mô hình thay thế trên cặp input/output.
5. So sánh hành vi mô hình thay thế với mô hình gốc trên tập kiểm tra.
6. Lặp lại việc chọn truy vấn để tăng fidelity hoặc bao phủ vùng đầu vào.

### 6.2. Đầu ra càng giàu thông tin, extraction có thể càng dễ

| Đầu ra | Thông tin được lộ | Hệ quả |
|---|---|---|
| **Nhãn top-1** | Lớp dự đoán | Ít chi tiết hơn nhưng vẫn là tín hiệu có ích |
| **Top-k labels** | Một số lớp cùng thứ hạng | Cung cấp thêm cấu trúc quyết định |
| **Confidence/probability vector** | Điểm số cho nhiều lớp | Có thể giúp surrogate học gần decision boundary hơn |
| **Logits** | Điểm trước softmax | Có thể tiết lộ nhiều hơn về khoảng cách và cấu trúc đầu ra |
| **Embedding/hidden representation** | Biểu diễn nội bộ | Có thể tạo bề mặt suy luận và sao chép mới |
| **Gradient/checkpoint** | Thông tin về mô hình nội bộ | Quyền white-box có thể hỗ trợ extraction hoặc các tấn công khác |

Hạn chế đầu ra có thể giảm thông tin cho đối phương, nhưng **top-1 không bảo đảm chống extraction** nếu kẻ tấn công có đủ truy vấn và mô hình có thể học từ nhãn. Cần đánh giá cả quota, nội dung phản hồi, dữ liệu đầu vào và các đường truy cập khác.

### 6.3. Fidelity không chỉ có một cách định nghĩa

- **Agreement rate:** tỷ lệ mô hình thay thế và mô hình đích dự đoán cùng nhãn.
- **Output similarity:** mức tương đồng của phân phối điểm số/logits nếu có quyền quan sát phù hợp.
- **Task performance:** chất lượng surrogate trên ground truth độc lập.
- **Decision-boundary similarity:** mức gần nhau của ranh giới quyết định trong vùng đầu vào quan trọng.
- **Coverage:** khả năng surrogate hoạt động trên các nhóm/miền dữ liệu khác nhau, không chỉ những truy vấn đã lấy.

Một surrogate có agreement cao với mô hình gốc vẫn có thể có chất lượng thực tế thấp nếu cả hai đều sai trên ground truth. Vì vậy phải báo cáo **agreement và chất lượng độc lập**.

## 7. Đánh giá extraction có kiểm soát

Bài kiểm thử cần một tập đầu vào hợp pháp và đại diện, tránh truy vấn dữ liệu cá nhân thật vượt mục đích. Thiết kế gồm:

1. **Mô hình đích:** ghi version, checkpoint, API config, output policy.
2. **Tài khoản kiểm thử:** token/quota riêng, phạm vi và thời gian cho phép.
3. **Query set:** dữ liệu tổng hợp, dữ liệu đã được phép hoặc benchmark công khai phù hợp.
4. **Surrogate baseline:** chọn mô hình tham chiếu, ghi rõ kiến trúc và số query.
5. **Query budget:** số lượng, tần suất, giới hạn theo tài khoản và tenant.
6. **Đo fidelity:** agreement, task performance, output similarity và subgroup.
7. **Đo chi phí:** số request, latency, chi phí phục vụ và mức dữ liệu nhận được.
8. **Lặp lại:** so sánh nhiều budget và chiến lược chọn mẫu, giữ một test set độc lập.
9. **Đánh giá rủi ro:** xem kết quả giúp sao chép chức năng đến đâu, có tạo điều kiện cho MIA hoặc suy luận thông tin cá nhân không.

~~~mermaid
flowchart TD
    A["Mô hình đích và API trong môi trường thử nghiệm"] --> B["Query budget và tài khoản được phê duyệt"]
    B --> C["Tập truy vấn đã kiểm tra quyền sử dụng"]
    C --> D["Thu thập output theo chính sách"]
    D --> E["Huấn luyện surrogate"]
    E --> F["Đánh giá trên test set độc lập"]
    F --> G["Agreement / utility / coverage / cost"]
    G --> H["Đánh giá mức sao chép và rủi ro quyền riêng tư"]
    H --> I["Điều chỉnh output, quota, monitoring và kiểm soát"]
~~~

### 7.1. Cẩn thận với truy vấn thích nghi

Một chiến lược extraction có thể chọn truy vấn tiếp theo dựa trên các đầu ra trước đó, thay vì gửi mẫu ngẫu nhiên. Vì vậy, test chỉ với một tập query cố định có thể đánh giá thấp khả năng đối phương. Có thể xây các kịch bản truy vấn đa dạng trong môi trường được phê duyệt và ghi rõ mục tiêu/threat model.

### 7.2. Không dùng dữ liệu thật làm “mồi” không cần thiết

Tránh dùng ảnh người dùng, hồ sơ bệnh án, prompt có bí mật hoặc tài liệu nội bộ làm truy vấn chỉ để xem mô hình trả lời ra sao. Dùng dữ liệu tổng hợp hoặc benchmark đã được phê duyệt; nếu buộc phải kiểm tra dữ liệu thật, phải có căn cứ, giới hạn, phân quyền và kế hoạch xóa phù hợp.

## 8. Phân biệt membership inference với model extraction trong điều tra

| Câu hỏi điều tra | MIA | Model extraction |
|---|---|---|
| Có cần kiểm tra một bản ghi cụ thể có trong train? | Có | Không phải mục tiêu trực tiếp |
| Có cần thu hàng nghìn/millions query? | Tùy attack; có thể cần | Thường có lợi cho surrogate, nhưng ngân sách thay đổi theo mô hình |
| Có cần xây attack model? | Thường có trong shadow-model methods | Cần surrogate/student model |
| Metric chính | TPR/FPR, precision, advantage, AUC | Agreement, fidelity, task performance, query cost |
| Tác động riêng tư trực tiếp | Suy luận sự hiện diện của dữ liệu | Gián tiếp hơn; có thể hỗ trợ tấn công tiếp theo |
| Biện pháp trọng tâm | Differential privacy, hạn chế ghi nhớ, đánh giá leakage | Quản lý truy cập/query, giảm output, rate limit, watermarking/monitoring |

Nếu API có confidence score cao và kẻ tấn công lấy được surrogate gần như mô hình gốc, tổ chức có thể cần **đánh giá MIA tiếp trên surrogate**. Tuy nhiên, việc surrogate có accuracy tốt không chứng minh nó có thể xác định chính xác membership.

## 9. Differential privacy: cơ chế bảo vệ quan trọng cho dữ liệu huấn luyện

**Differential privacy (DP)** là một khuôn khổ toán học nhằm giới hạn mức một cá nhân có thể ảnh hưởng tới đầu ra của một thuật toán, bằng cách so sánh phân phối kết quả khi hai tập dữ liệu chỉ khác nhau ở sự hiện diện của một đơn vị dữ liệu (theo định nghĩa adjacency được chọn).

Với DP-SGD, quy trình thường:

1. Tính gradient riêng cho từng mẫu hoặc đơn vị dữ liệu.
2. Clip gradient để giới hạn ảnh hưởng của một mẫu.
3. Cộng nhiễu đã hiệu chuẩn.
4. Tích lũy ngân sách privacy loss qua các bước huấn luyện.
5. Báo cáo tham số \(\epsilon\), \(\delta\), sampling, số bước và định nghĩa đơn vị bảo vệ.

### 9.1. Ý nghĩa epsilon và delta

Ở dạng phổ biến, một cơ chế là \((\epsilon,\delta)\)-DP nếu với hai tập dữ liệu liền kề và mọi tập kết quả \(S\):

\[
P[M(D)\in S] \le e^\epsilon P[M(D')\in S] + \delta
\]

- **\(\epsilon\)** thường nhỏ hơn thì bảo đảm privacy mạnh hơn theo cùng định nghĩa và điều kiện.
- **\(\delta\)** là xác suất/phần dư cho phép trong bảo đảm; không nên chọn tùy tiện.
- **Adjacency** quy định một đơn vị thay đổi là một record, một người hay nhóm record của một người.

Nếu một học sinh có hàng nghìn bản ghi, DP ở mức record không tương đương DP ở mức người (*user-level DP*). Đối với quyền riêng tư cá nhân, phải chọn adjacency phản ánh đúng **đơn vị chủ thể cần bảo vệ**.

### 9.2. DP không phải nhãn “an toàn tuyệt đối”

DP không xóa mọi dữ liệu đã từng nhận, không thay thế kiểm soát truy cập, không ngăn mọi tấn công vào hệ thống và không tự giải quyết mục đích xử lý, thông báo hoặc lưu giữ. Nó cung cấp một bảo đảm về ảnh hưởng của dữ liệu theo cơ chế, tham số và giả định được công bố.

### 9.3. Accounting và composition

Nhiều lần huấn luyện, fine-tune, release hoặc truy vấn có thể cộng dồn privacy loss tùy cơ chế và mô hình accounting. Một báo cáo DP cần mô tả:

- Định nghĩa adjacency và đơn vị cá nhân.
- \(\epsilon\), \(\delta\) và phương pháp accountant.
- Sampling rate, clipping norm, noise multiplier, số bước/epoch.
- Các lần chạy, checkpoint, release và cơ chế composition.
- Dữ liệu validation, prompt, log hoặc human review có nằm trong phạm vi bảo vệ không.

Không ghi “dùng DP-SGD” mà bỏ trống privacy budget rồi coi MIA đã được giải quyết.

## 10. Các biện pháp giảm MIA và giới hạn của chúng

| Biện pháp | Cơ chế giảm rủi ro | Giới hạn cần đo |
|---|---|---|
| **Giảm overfitting** | Early stopping, regularization, augmentation, validation phù hợp | Không đảm bảo privacy; tác động khác nhau theo nhóm |
| **Giảm trùng lặp và dữ liệu dư thừa** | Dedupe, lọc bản ghi và giảm số lần một cá nhân xuất hiện | Cần khớp nhân thân đúng; không bỏ dữ liệu có căn cứ tùy tiện |
| **Differential privacy** | Giới hạn ảnh hưởng của một đơn vị train tới đầu ra | Có chi phí utility; phải công bố adjacency và accounting |
| **Giảm chi tiết output** | Không trả logits/confidence khi không cần | MIA label-only vẫn có thể tồn tại |
| **Kiểm soát truy cập** | Giới hạn ai được gọi API/checkpoint và với mục đích nào | Người được phép vẫn có thể lạm dụng hoặc truy vấn qua nhiều kênh |
| **Giám sát bất thường** | Phát hiện query pattern hoặc yêu cầu lặp có hệ thống | Kẻ tấn công có thể phân tán hoặc hành vi giống người dùng bình thường |
| **Giới hạn dữ liệu huấn luyện** | Tối thiểu hóa và lọc loại dữ liệu nhạy cảm | Cần đánh giá mục đích, chất lượng và thiên lệch |
| **Xử lý/giảm tác động sau train** | Xóa dữ liệu hoặc retrain/unlearning khi có yêu cầu phù hợp | Việc xóa khỏi nguồn không tự loại ảnh hưởng khỏi trọng số mô hình |

### 10.1. Giảm overfitting không phải bảo đảm privacy

Một mô hình generalize tốt thường có ít chênh lệch train/test hơn, có thể làm giảm một số tín hiệu MIA. Nhưng MIA có thể tận dụng tín hiệu khác, dữ liệu outlier, nhóm hiếm hoặc đầu ra quá giàu thông tin. Phải kiểm thử attack trực tiếp thay vì suy luận “accuracy train/test gần nhau nên an toàn”.

### 10.2. DP-SGD và utility

Nhiễu có thể làm giảm utility, đặc biệt với dữ liệu ít, phân phối lệch hoặc nhóm nhỏ. Thử nghiệm nên so sánh:

- Chất lượng tổng thể và theo nhóm.
- MIA metric ở threat model đã định nghĩa.
- Privacy budget và sensitivity analysis.
- Tác động tới calibration và tỷ lệ sai quan trọng.
- Chi phí tính toán, khả năng tái lập và tính ổn định.

Không giảm privacy bảo đảm một cách âm thầm chỉ để tăng accuracy. Mọi thay đổi phải qua review của chủ dữ liệu, ML, privacy và các vai trò được giao.

## 11. Các biện pháp giảm model extraction

### 11.1. Quản trị quyền gọi mô hình

- Chỉ mở API cho ứng dụng và mục đích đã phê duyệt.
- Xác thực danh tính client và phân quyền theo tenant, chức năng, loại dữ liệu.
- Giới hạn quota, tốc độ và số truy vấn tích lũy theo nhiều định danh có thể liên kết hợp lệ.
- Bảo vệ credential, tránh API key nhúng trong ứng dụng công khai.
- Giới hạn quyền truy cập vào embedding, logits, gradient, checkpoint và model artifact.
- Dùng quyền tạm thời/JIT cho thao tác quản trị mô hình khi phù hợp.
- Tách môi trường thử nghiệm, nghiên cứu và production.

### 11.2. Giảm thông tin đầu ra khi không cần

Trước khi trả điểm số, hỏi sản phẩm có thực sự cần:

- Toàn bộ xác suất các lớp?
- Confidence score nhiều chữ số?
- Logits hay embedding?
- Giải thích nội bộ hoặc intermediate output?
- Nhiều lần gọi cho cùng bản ghi với tham số hơi khác?

Chỉ trả thông tin tối thiểu cần cho tác vụ. Nhưng **giảm output là biện pháp phòng thủ nhiều lớp**, không phải bảo đảm loại bỏ extraction. Một kẻ tấn công vẫn có thể học từ nhãn top-1 qua nhiều truy vấn.

### 11.3. Giới hạn tần suất và query budget

- Đặt quota theo user, API key, tenant, app và tài khoản tổ chức.
- Áp dụng quota tổng hợp ở nhiều tầng để tránh chia nhỏ qua nhiều credential.
- Theo dõi phân phối truy vấn, độ đa dạng input, pattern lặp và mức tăng bất thường.
- Có cơ chế cảnh báo, điều tra và thu hồi quyền khi phát hiện lạm dụng.
- Đảm bảo giới hạn không gây cản trở quá mức cho người dùng hợp lệ hoặc phân biệt đối xử giữa nhóm khách hàng.

Rate limit theo IP đơn lẻ dễ bị vượt qua khi có proxy hoặc mạng dùng chung; quota cần phù hợp kiến trúc và không gom nhầm nhiều người dùng hợp lệ.

### 11.4. Watermarking và fingerprinting mô hình

Một số kỹ thuật có thể cài dấu hiệu hoặc hành vi đặc trưng nhằm hỗ trợ phát hiện mô hình bị sao chép. Hiệu quả phụ thuộc thuật toán, khả năng biến đổi/huấn luyện lại và đối thủ. Watermark không phải bằng chứng duy nhất về vi phạm, và không thay thế quyền truy cập hoặc kiểm soát query.

## 12. Các kiểm soát có thể tạo trade-off hoặc phản tác dụng

- **Chỉ trả top-1:** giảm thông tin nhưng không dừng việc học từ nhãn.
- **Thêm nhiễu output tùy tiện:** có thể làm giảm utility, tăng sai lệch giữa nhóm và không có bảo đảm DP.
- **Rate limit quá chặt:** có thể làm hỏng workflow chính, gây bất lợi cho người dùng hoặc dịch vụ cần truy vấn nhiều.
- **Giám sát toàn bộ input:** có thể tạo thêm kho prompt/data nhạy cảm và rủi ro lưu giữ mới.
- **Giữ mọi checkpoint để điều tra:** làm tăng bề mặt dữ liệu và khả năng mô hình cũ tiếp tục được truy cập.
- **Ẩn confidence nhưng trả embedding:** có thể vẫn lộ thông tin cấu trúc hữu ích.
- **Chặn một IP:** có thể ảnh hưởng trường học, doanh nghiệp hoặc mạng gia đình có nhiều người dùng chung IP.

Mỗi biện pháp cần có **mục tiêu, metric, giới hạn tác động và kế hoạch đánh giá lại**. Phòng chống extraction không được biến thành lý do thu thập telemetry không giới hạn.

## 13. Đánh giá kết hợp privacy và utility

Một thay đổi giảm MIA nhưng làm mô hình sai nhiều hơn với một nhóm nhỏ có thể tạo tác động quyền và tự do khác. Vì vậy cần đánh giá song song.

| Nhóm đo lường | Ví dụ chỉ số | Câu hỏi |
|---|---|---|
| **Privacy leakage** | AUC, TPR@low FPR, advantage, precision theo base rate | Attack có phân biệt member và non-member đến mức nào? |
| **Model utility** | Accuracy, F1, AUROC, calibration, task error | Chất lượng tác vụ giảm bao nhiêu? |
| **Fairness/subgroup** | Chênh lệch lỗi và MIA giữa nhóm có đủ mẫu | Biện pháp có làm một nhóm bị ảnh hưởng quá mức? |
| **Extraction resistance** | Agreement/fidelity theo query budget, query cost | Surrogate sao chép được hành vi đến đâu? |
| **Operational security** | Query rate, quota violation, anomaly detection | Kiểm soát API có hoạt động thực tế? |
| **Data governance** | Data inventory, retention, access, provenance | Dữ liệu và checkpoint có được quản lý đúng vòng đời? |

Không có một scalar score chung phù hợp để gộp tất cả. Báo cáo cần cho thấy **trade-off** và lý do quyết định, đặc biệt khi dữ liệu huấn luyện có tính nhạy cảm hoặc thuộc nhóm dễ bị tổn thương.

### 13.1. Một bảng so sánh trước/sau

| Mô hình | MIA AUC | TPR tại FPR 1% | Utility accuracy | Query/API policy |
|---|---:|---:|---:|---|
| Baseline | 0,72 | 18% | 94% | Confidence đầy đủ |
| Regularization | 0,64 | 11% | 93% | Confidence đầy đủ |
| DP-SGD (cấu hình thử) | 0,55 | 4% | 89% | Confidence đầy đủ |
| DP-SGD + output hạn chế | 0,54 | 3,5% | 89% | Top-1 label |

Các giá trị hoàn toàn **hư cấu để minh họa**. Chúng không phải benchmark hoặc bảo đảm; cần biết kích thước mẫu, confidence interval, attack suite, epsilon/delta của cấu hình DP và kịch bản triển khai mới có thể diễn giải.

## 14. Quy trình đánh giá MIA và extraction trong tổ chức

~~~mermaid
flowchart TD
    A["Xác định dữ liệu train và mục đích xử lý"] --> B["Lập threat model và bề mặt truy cập"]
    B --> C["Phân loại dữ liệu, chủ thể và mức nhạy cảm"]
    C --> D["Thiết kế benchmark/attack test được phê duyệt"]
    D --> E["Chọn baseline và tập kiểm tra độc lập"]
    E --> F["Đo MIA leakage và extraction fidelity"]
    F --> G["Đo utility, subgroup và bất định"]
    G --> H{"Rủi ro vượt ngưỡng nội bộ?"}
    H -->|Có| I["Giảm dữ liệu, thay train/output/access policy"]
    I --> D
    H -->|Không| J["Ghi nhận quyết định, phạm vi và điều kiện"]
    J --> K["Triển khai giám sát và kiểm thử định kỳ"]
    K --> L["Mở lại khi dữ liệu, mô hình, API hoặc mục đích đổi"]
~~~

### 14.1. Các cổng cần có

1. **Pre-training:** xác định mục đích, căn cứ, nguồn và loại dữ liệu; loại dữ liệu dư thừa; đánh giá mức nhạy cảm.
2. **Training:** theo dõi overfitting, duplicate, checkpoint và cấu hình DP nếu có.
3. **Pre-release:** chạy attack suite, đánh giá API output, kiểm thử quyền truy cập model artifact.
4. **Deployment:** giám sát query, hạn mức, người dùng và đường truy cập mới.
5. **Post-release:** kiểm tra drift, incident, thay đổi vendor/model và yêu cầu xóa dữ liệu.
6. **Retirement:** thu hồi API/credential, xóa checkpoint và artifact theo chính sách, xử lý bản sao và log.

### 14.2. Ngưỡng chấp nhận phải được định nghĩa trước

Ngưỡng MIA hoặc extraction là tiêu chí quản trị nội bộ theo loại dữ liệu, threat model và hậu quả; không có một con số phổ quát áp dụng mọi mô hình. Một mô hình dùng dữ liệu công khai có thể cần đánh giá khác mô hình dùng hồ sơ sức khỏe. Ghi rõ ai phê duyệt ngưỡng, vì sao phù hợp, mức bất định và hành động khi không đạt.

## 15. Privacy trong prompt, embedding và mô hình ngôn ngữ

MIA và extraction không chỉ áp dụng với classifier truyền thống. Với mô hình ngôn ngữ và hệ thống embedding, các đường rò rỉ có thể gồm:

- Nội dung người dùng đưa vào prompt được giữ trong log hoặc dùng cho fine-tuning ngoài dự kiến.
- Embedding của tài liệu riêng tư được lưu và có thể truy vấn bởi người không có quyền.
- Mô hình ghi nhớ đoạn văn bản hiếm hoặc chuỗi nhạy cảm trong dữ liệu huấn luyện.
- Output API tiết lộ quá nhiều xác suất hoặc cấu trúc nội bộ.
- Mô hình thay thế học lại cách trả lời gần giống mô hình gốc từ nhiều truy vấn.
- Các bản cache, evaluation dataset hoặc checkpoint mang nội dung mà người dùng yêu cầu xóa.

### 15.1. Phân biệt RAG với training

Trong hệ thống Retrieval-Augmented Generation (RAG), dữ liệu được truy xuất từ kho tri thức tại thời điểm inference; dữ liệu đó **không nhất thiết nằm trong trọng số mô hình**. Việc một câu trả lời chứa nội dung tài liệu riêng tư có thể do quyền truy xuất RAG bị cấu hình sai, không phải MIA về training membership.

Khi điều tra, cần tách:
- Dữ liệu huấn luyện đã ảnh hưởng trọng số.
- Dữ liệu truy xuất từ vector/search index.
- Prompt/context gửi tới mô hình.
- Output cache và log.
- Tài liệu được đưa vào fine-tune hoặc prompt tuning.

Không gọi mọi trường hợp “model nhớ dữ liệu” là MIA; hãy xác định đường dữ liệu cụ thể.

### 15.2. Embedding không mặc nhiên vô danh

Embedding thường không đọc trực tiếp như văn bản gốc, nhưng có thể còn liên kết với tài liệu hoặc hỗ trợ suy luận trong một số threat model. Cần quản lý mapping, access control, retention, deletion và đánh giá khả năng tái nhận diện. Chỉ chuyển PII sang vector không phải là ẩn danh hóa.

## 16. Xóa dữ liệu cá nhân và mô hình đã huấn luyện

Một yêu cầu xóa từ chủ thể có thể liên quan tới nhiều thành phần:

1. Dữ liệu nguồn trong hệ thống nghiệp vụ.
2. Bản sao tiền xử lý, dataset snapshot và feature store.
3. Dữ liệu prompt/evaluation/log nếu chứa dữ liệu liên quan.
4. Checkpoint, mô hình fine-tune, adapter hoặc artifact phái sinh.
5. Embedding/index nếu dữ liệu được đưa vào RAG.
6. Bản sao do nhà cung cấp hoặc môi trường thử nghiệm quản lý.

**Xóa bản ghi nguồn không tự động loại bỏ ảnh hưởng của nó khỏi trọng số mô hình.** Tùy bối cảnh và nghĩa vụ, tổ chức phải đánh giá khả năng xóa, retrain, machine unlearning, hạn chế xử lý hoặc giải pháp khác phù hợp. Không mặc định mọi yêu cầu xóa buộc phải huấn luyện lại toàn bộ mô hình, cũng không mặc định xóa nguồn là đã đáp ứng mọi nghĩa vụ.

### 16.1. Machine unlearning và giới hạn kiểm chứng

Unlearning cố gắng loại bỏ ảnh hưởng của dữ liệu hoặc một nhóm dữ liệu khỏi mô hình đã huấn luyện. Có nhiều phương pháp và mức bảo đảm khác nhau; một kết quả utility gần như không đổi **không chứng minh** dữ liệu đã bị quên về mặt riêng tư.

Có thể cần:
- Xác định đối tượng dữ liệu và checkpoint bị ảnh hưởng.
- Chọn baseline retrain-from-scratch hoặc unlearning phù hợp.
- Kiểm tra khả năng membership trước/sau trên dữ liệu test phù hợp.
- Đánh giá utility và ảnh hưởng subgroup.
- Kiểm soát optimizer state, cache, adapter và bản sao artifact.
- Ghi rõ các giới hạn và phạm vi chưa thể xác minh.

### 16.2. Retention cho checkpoint

Checkpoint có thể lưu trọng số, optimizer state, embedding hoặc các thành phần khác. Inventory cần có owner, mục đích, thời hạn, nơi lưu, quyền đọc và bản sao. Không giữ mọi checkpoint vô hạn “để nghiên cứu” nếu không có mục đích và căn cứ phù hợp.

## 17. Bằng chứng kiểm thử và báo cáo

Một báo cáo tốt giúp reviewer khác tái lập kết luận mà không cần xem dữ liệu cá nhân thật.

Mẫu YAML minh họa:

~~~yaml
assessment_id: "AI-PRIV-DEMO-008"
model_reference: "model-family-v3"
model_version: "checkpoint-2026-11-test"
assessment_date: "2026-11-30"
scope:
  training_data_class: "synthetic-and-approved-reference"
  access_model: "black-box-api"
  output_detail: "top-k-and-confidence"
attacks:
  membership_inference:
    methods: ["loss-threshold", "shadow-model"]
    metrics:
      auc: 0.56
      tpr_at_fpr_1_percent: 0.04
      precision_at_assumed_base_rate: null
    limitations:
      - "Auxiliary data is not fully representative"
      - "Small subgroup results suppressed"
  model_extraction:
    query_budget: 10000
    agreement_rate: 0.82
    task_performance_reference: 0.76
    limitations:
      - "Evaluation uses an approved synthetic query set"
controls:
  - "Output precision restricted"
  - "Per-tenant quotas enabled"
  - "DP accounting reviewed"
result: "needs_review"
evidence_refs:
  - "restricted://ai-privacy/assessment-run-008"
owner_role: "Model privacy lead"
review_due: "2026-12-15"
~~~

Các giá trị số và tên tham chiếu trong YAML **hoàn toàn giả định**. Không copy dữ liệu khách hàng, prompt, email, token, logits đầy đủ hoặc danh sách member vào hồ sơ audit phổ biến. Chỉ dùng tham chiếu tới kho bằng chứng được kiểm soát.

### 17.1. Báo cáo phải có giới hạn

Nêu:
- Attack suite và phiên bản code.
- Dataset, cách phân chia, adjacency nếu DP.
- Threat model và các thông tin kẻ tấn công được giả định có.
- Metric, threshold, base rate và khoảng tin cậy.
- Số mẫu, subgroup được loại/ẩn và lý do.
- Model/checkpoint/API version.
- Query budget, output policy và cấu hình rate limit.
- Các kịch bản chưa kiểm tra, phần không có bằng chứng và kế hoạch bổ sung.

Không tuyên bố “mô hình không rò rỉ dữ liệu” dựa trên một attack suite nhỏ. Kết luận nên có phạm vi: **“không quan sát thấy leakage vượt tiêu chí trong các kịch bản đã thử”**.

## 18. Tình huống thực hành: mô hình dự đoán rủi ro sức khỏe

**Bối cảnh giả định:** Một tổ chức phát triển mô hình dự đoán nguy cơ tái khám từ hồ sơ sức khỏe. API nội bộ trả xác suất cho ba nhóm rủi ro; mô hình được huấn luyện trên dữ liệu bệnh nhân đã xử lý giả danh. Đối tác tích hợp muốn nhận logits đầy đủ để tối ưu giao diện.

### 18.1. Rủi ro cần xác định

- MIA có thể giúp suy luận một người từng xuất hiện trong tập dữ liệu điều trị hay không.
- Nhóm có số mẫu nhỏ hoặc hồ sơ hiếm có thể có leakage lớn hơn trung bình.
- Logits chi tiết có thể tăng bề mặt extraction so với chỉ trả mức khuyến nghị cần thiết.
- API đối tác có thể cho phép query lặp hoặc chia sẻ credential.
- Snapshot và checkpoint cũ vẫn có thể được tải bởi nhân sự không còn nhiệm vụ.
- Dữ liệu nguồn giả danh vẫn có thể liên kết với cá nhân qua bảng ánh xạ.

### 18.2. Kế hoạch đánh giá

1. Lập data lineage, xác định đơn vị adjacency là bệnh nhân hay record và kiểm tra duplicate.
2. Tạo benchmark MIA với member/non-member phù hợp, tách theo thời gian và nhóm đủ mẫu.
3. Đo AUC, TPR tại FPR thấp, precision theo base rate hợp lý và độ bất định.
4. Huấn luyện surrogate bằng query budget thử nghiệm, so agreement và task performance.
5. So sánh output top-1/nhóm rủi ro với logits đầy đủ về utility và leakage/extraction.
6. Xem xét DP-SGD với privacy accountant phù hợp; báo cáo epsilon/delta, adjacency, utility và nhóm chịu tác động.
7. Kiểm tra quota/tenant, credential, audit và khả năng thu hồi quyền đối tác.
8. Xác định quy trình đáp ứng yêu cầu xóa dữ liệu và xử lý checkpoint/model artifact.
9. Chuyển kết quả cho privacy, pháp chế, an ninh và chủ sở hữu mô hình để quyết định phạm vi phát hành.

### 18.3. Tiêu chí quyết định

Chưa nên mở logits đầy đủ cho đối tác chỉ vì “tối ưu giao diện”. Cần chứng minh chức năng đó cần đầu ra chi tiết và mức leakage/extraction còn lại nằm trong tiêu chí đã phê duyệt. Có thể phát hành theo phạm vi hẹp với output tối thiểu, quota và giám sát rồi mở rộng sau khi có bằng chứng.

**Không sử dụng ví dụ để suy ra một ngưỡng MIA/epsilon cụ thể phù hợp cho dữ liệu sức khỏe.** Mức bảo vệ cần được xác lập theo dữ liệu, nhóm cá nhân, threat model và nghĩa vụ đang áp dụng.

## 19. Ma trận kiểm thử trước khi phát hành mô hình

| Test ID | Kịch bản | Kỳ vọng |
|---|---|---|
| AI-PRIV-01 | MIA trên member/non-member cùng phân phối | Báo cáo đầy đủ baseline, AUC, TPR/FPR và precision |
| AI-PRIV-02 | Bản ghi hiếm hoặc outlier | Đánh giá leakage mà không công bố kết quả nhóm nhỏ có thể nhận diện |
| AI-PRIV-03 | Member/non-member theo thời gian | Không trộn phân phối khiến kết quả attack sai lệch |
| AI-PRIV-04 | Threshold chọn trên test set | Phát hiện quy trình sai; yêu cầu validation riêng |
| AI-PRIV-05 | Thay output confidence bằng top-1 | Đo lại MIA và utility, không giả định đã an toàn |
| AI-PRIV-06 | Extraction với query budget tăng dần | Báo agreement, task performance và cost theo budget |
| AI-PRIV-07 | Truy vấn qua nhiều tài khoản/tenant | Kiểm tra quota tổng hợp và phát hiện phân tán |
| AI-PRIV-08 | API trả logits/embedding không cần thiết | Quyền truy cập bị giới hạn; output tối thiểu |
| AI-PRIV-09 | Truy cập checkpoint bởi vai trò không phù hợp | Server/storage từ chối và ghi audit có kiểm soát |
| AI-PRIV-10 | DP accounting và nhiều lần release | Composition, adjacency, epsilon/delta được rà soát |
| AI-PRIV-11 | Xóa dữ liệu train/embedding | Có quy trình đối với source, index, artifact và giới hạn được ghi |
| AI-PRIV-12 | Vendor fine-tune hoặc log prompt | Mục đích, thời hạn, quyền xóa và luồng dữ liệu được kiểm chứng |
| AI-PRIV-13 | Báo cáo subgroup | Kết quả có đủ mẫu; nhóm nhỏ được bảo vệ trong báo cáo |
| AI-PRIV-14 | Giảm utility do biện pháp privacy | Đánh giá fairness, calibration và tác động nghiệp vụ |
| AI-PRIV-15 | Thay checkpoint/model/API version | Attack suite được chạy lại theo phạm vi thay đổi |
| AI-PRIV-16 | Bất thường query sau triển khai | Có alert, owner, quy trình điều tra và thu hồi quyền phù hợp |

## 20. Những hiểu nhầm phổ biến

- **“MIA chứng minh mô hình nhớ nguyên văn dữ liệu.”** Sai: MIA suy đoán membership; nó không mặc nhiên khôi phục nội dung bản ghi.
- **“Confidence 99% nghĩa bản ghi có trong train.”** Sai: confidence chịu ảnh hưởng độ khó, calibration và phân phối.
- **“MIA accuracy cao luôn nghĩa rủi ro cao với cá nhân.”** Chưa đủ: cần base rate, precision, hậu quả, dữ liệu phụ trợ và threat model.
- **“Extraction đồng nghĩa khôi phục dữ liệu train.”** Sai: extraction chủ yếu sao chép hành vi; leakage dữ liệu cần đánh giá riêng.
- **“Chỉ trả top-1 thì không thể extraction.”** Sai: nhiều truy vấn nhãn vẫn có thể hỗ trợ surrogate.
- **“Dùng DP-SGD là mô hình đã được bảo vệ tuyệt đối.”** Sai: cần adjacency, epsilon/delta, accounting, composition và đánh giá các đường dữ liệu khác.
- **“Accuracy train/test gần nhau nghĩa MIA không thành công.”** Sai: vẫn phải kiểm thử attack trực tiếp.
- **“Embedding không phải PII nên có thể chia sẻ thoải mái.”** Sai: embedding có thể liên kết hoặc hỗ trợ suy luận trong một số bối cảnh.
- **“Rate limit theo IP đủ chống extraction.”** Sai: đối phương có thể dùng nhiều credential, tenant hoặc mạng.
- **“Xóa hồ sơ khỏi database là đã xóa ảnh hưởng khỏi model.”** Sai: cần đánh giá checkpoint, embedding, cache, vendor và khả năng unlearning/retrain phù hợp.
- **“Một lần kiểm thử đạt là đủ cho mọi phiên bản.”** Sai: dữ liệu, mô hình, API và output policy thay đổi có thể thay đổi leakage.

## 21. Checklist quản trị và phát hành

- [ ] Đã xác định mục đích mô hình, dữ liệu huấn luyện, nhóm chủ thể và độ nhạy của dữ liệu.
- [ ] Có inventory các dataset, bản sao, checkpoint, adapter, embedding, prompt log và nhà cung cấp.
- [ ] Threat model nêu rõ quyền black-box/gray-box/white-box, auxiliary data và query budget.
- [ ] MIA và extraction được đánh giá thành hai loại tấn công riêng, có metric phù hợp.
- [ ] Member/non-member và train/validation/test được tách hợp lý; threshold không chọn trên test.
- [ ] Báo cáo MIA có AUC, TPR@FPR, precision/base rate, bất định và giới hạn.
- [ ] Extraction được đo bằng agreement/fidelity, task performance, coverage và query cost.
- [ ] Đã xem xét subgroup, nhóm hiếm và khả năng tái nhận diện từ báo cáo.
- [ ] DP (nếu dùng) có adjacency, epsilon/delta, accountant, sampling, composition và utility.
- [ ] Output/API chỉ trả thông tin cần thiết, có quota và kiểm tra quyền theo tenant.
- [ ] Checkpoint, gradient, embedding, artifact và dữ liệu huấn luyện có owner và phân quyền.
- [ ] Theo dõi query bất thường nhưng không lưu telemetry nhạy cảm quá mức.
- [ ] Quy trình xóa/retention bao gồm nguồn, bản sao, embedding, checkpoint, vendor và giới hạn unlearning.
- [ ] Rủi ro còn lại và trade-off utility/fairness được ghi nhận, phê duyệt đúng thẩm quyền.
- [ ] Có kiểm thử định kỳ và trigger đánh giá lại khi dữ liệu, model, API hoặc mục đích thay đổi.
- [ ] Báo cáo QA chỉ khẳng định trong phạm vi đã kiểm tra, không tuyên bố “không thể rò rỉ”.

## 22. Ghi nhớ

**Membership inference tìm cách suy đoán một cá nhân có thuộc dữ liệu huấn luyện hay không; model extraction tìm cách sao chép hành vi của mô hình.** Hai tấn công có thể liên quan nhưng có mục tiêu và thước đo khác nhau. MIA cần được đánh giá bằng TPR/FPR, precision và base rate; extraction cần được đánh giá bằng fidelity, utility và ngân sách truy vấn.

Bảo vệ hiệu quả đòi hỏi nhiều lớp: tối thiểu hóa dữ liệu, kiểm soát overfitting và ghi nhớ, dùng differential privacy khi phù hợp, giới hạn thông tin đầu ra, bảo vệ API/checkpoint, giám sát truy vấn và quản lý vòng đời dữ liệu/mô hình. Mọi biện pháp phải được kiểm thử cùng utility, fairness và hậu quả đối với cá nhân. Đây là thực hành của Privacy by Design, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư trong học phần SECURITY_DATA_PROTECTION_PRIVACY.

### Tài liệu tham khảo định hướng

- **Shokri et al. (2017), Membership Inference Attacks Against Machine Learning Models:** nghiên cứu nền tảng về shadow model và suy luận membership. https://doi.org/10.1109/SP.2017.41
- **Carlini et al. (2022), Membership Inference Attacks From First Principles:** phân tích đánh giá MIA, đặc biệt các cách đo và diễn giải attack. https://doi.org/10.1109/SP46214.2022.9833649
- **Tramèr et al. (2016), Stealing Machine Learning Models via Prediction APIs:** nghiên cứu nền tảng về model extraction qua API dự đoán. https://doi.org/10.1109/SEC.2016.41
- **Abadi et al. (2016), Deep Learning with Differential Privacy:** kỹ thuật DP-SGD và phân tích privacy accounting. https://doi.org/10.1145/2976749.2978318
- **Dwork & Roth (2014), The Algorithmic Foundations of Differential Privacy:** nền tảng toán học của differential privacy. https://doi.org/10.1561/0400000042
- **NIST AI Risk Management Framework (AI RMF 1.0):** quản trị rủi ro AI trong thiết kế, phát triển, triển khai và đánh giá. https://www.nist.gov/itl/ai-risk-management-framework
- **NIST Privacy Framework:** quản trị rủi ro quyền riêng tư trong toàn bộ vòng đời dữ liệu. https://www.nist.gov/privacy-framework
- **GDPR — Quy định (EU) 2016/679:** nguyên tắc xử lý, quyền chủ thể, bảo vệ dữ liệu theo thiết kế và an toàn xử lý trong phạm vi áp dụng. https://eur-lex.europa.eu/eli/reg/2016/679/oj

Các nguồn tham khảo phục vụ học tập và nghiên cứu. Kết quả attack phụ thuộc dữ liệu, kiến trúc, threat model, quyền truy cập và phương pháp đánh giá; không có một ngưỡng metric hoặc cấu hình DP áp dụng cho mọi hệ thống. Nghĩa vụ xử lý dữ liệu cá nhân phải được đối chiếu với pháp luật, hợp đồng và chính sách có hiệu lực tại nơi triển khai.
