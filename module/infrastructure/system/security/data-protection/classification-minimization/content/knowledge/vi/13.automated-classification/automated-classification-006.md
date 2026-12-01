# Confidence score

## 1. Vì sao điểm confidence quan trọng trong phân loại dữ liệu tự động?

Một nền tảng học tập vận hành dịch vụ tự động gắn nhãn cho tài liệu tải lên. Hệ thống nhận các tệp giáo trình, bài tập, bảng điểm, giấy tờ xác minh danh tính, ảnh chụp và tệp xuất từ hệ thống hỗ trợ. Bộ phân loại dự đoán:

- `course-outline.pdf`: `PUBLIC` với `confidence = 0.96`.
- `score-report.xlsx`: có `personal_data` với `confidence = 0.77`.
- `verification-scan.png`: không phát hiện thông tin nhạy cảm, nhưng OCR chỉ đọc được một phần ảnh.
- `debug-export.zip`: không giải nén/đọc được vì tệp mã hóa.

Nếu hệ thống chỉ chọn nhãn có điểm lớn nhất rồi tự động cấp quyền, một lần dự đoán sai có thể đưa bảng điểm hoặc ảnh giấy tờ ra nơi có đường dẫn công khai. Ngược lại, nếu gắn `RESTRICTED` cho mọi tài liệu có tín hiệu yếu, công việc xuất bản bài học có thể bị gián đoạn và người dùng phải xử lý quá nhiều cảnh báo giả.

**Confidence score (điểm tin cậy)** là một giá trị được bộ phân loại hoặc bộ phát hiện cung cấp để biểu diễn **mức độ chắc chắn theo cơ chế của nó** đối với một dự đoán, phát hiện hay quyết định. Ý nghĩa chính xác phụ thuộc thuật toán, mô hình, định nghĩa điểm, nguồn dữ liệu và quy trình hiệu chuẩn. **Điểm cao không tự động chứng minh dự đoán đúng, và điểm thấp không tự động chứng minh dữ liệu không nhạy cảm.**

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, chủ đề **Confidence score** thuộc chương **Phân loại tự động**, giúp xây dựng chuỗi kiểm soát: **kiểm kê dữ liệu → phát hiện/đề xuất nhãn → đo độ tin cậy → kiểm tra rủi ro → gắn nhãn hoặc yêu cầu người xác minh → giới hạn thu thập/chia sẻ → masking, retention/xóa và bảo vệ log, bản sao, dữ liệu kiểm thử**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt raw model score, xác suất dự đoán, xác suất đã hiệu chuẩn, mức bao phủ của bộ quét và quyết định của policy.
2. Hiểu confidence trong bài toán **single-label**, **multi-label**, phát hiện thực thể nhạy cảm và phân loại phân cấp.
3. Giải thích vì sao confidence không đủ để tự động kết luận `PUBLIC` hoặc cấp quyền chia sẻ.
4. Sử dụng precision, recall, false positive, false negative, confusion matrix, coverage và calibration để đánh giá hệ thống.
5. Thiết kế ngưỡng và vùng **review/abstain** theo tác động của việc phân loại sai.
6. Lập bản ghi nhãn gồm nguồn phát hiện, score, phiên bản model/rule, trạng thái xác minh và bằng chứng phù hợp.
7. Phân tích sự không chắc chắn do OCR, archive, ngôn ngữ, dữ liệu mới, model drift và dữ liệu ngoài phân bố.
8. Xây dựng luồng kiểm soát gắn nhãn/tái phân loại và giám sát mà vẫn tối thiểu hóa dữ liệu cá nhân.

## 2. Phân biệt các loại điểm được gọi là “confidence”

Từ `confidence` có thể chỉ nhiều đại lượng khác nhau. Nếu không có **định nghĩa kiểu điểm**, không được so sánh hoặc diễn giải chúng như nhau.

| Loại giá trị | Ý nghĩa thực tế | Không được suy ra |
| --- | --- | --- |
| **Raw model score/logit** | Giá trị nội bộ của bộ phân loại | Không phải xác suất đúng |
| **Softmax output** | Phân bố xác suất do mô hình trả theo các lớp đã biết | Không mặc nhiên đã hiệu chuẩn hoặc phát hiện lớp chưa biết |
| **Sigmoid output** | Điểm theo từng nhãn trong multi-label | Tổng điểm các nhãn không nhất thiết bằng 1 |
| **Calibrated probability** | Giá trị được hiệu chuẩn trên dữ liệu phù hợp để phản ánh tần suất đúng theo nhóm dự đoán | Không bảo đảm cho một object đơn lẻ hoặc môi trường mới |
| **Rule match score** | Mức khớp của mẫu, bộ luật, từ khóa hoặc heuristic | Không phải xác suất chứa dữ liệu nhạy cảm trừ khi đã được xác minh và hiệu chuẩn |
| **OCR confidence** | Độ tin cậy khi nhận dạng ký tự/vùng văn bản theo công cụ | Không phải độ tin cậy của nhãn bảo mật |
| **Classifier agreement** | Mức đồng thuận giữa nhiều bộ phát hiện | Các bộ phát hiện có thể cùng sai vì dữ liệu lệch |
| **Reviewer confidence** | Mức chắc chắn do người đánh giá ghi nhận | Không tương đương score thống kê; có thể có thiên lệch |
| **Scan coverage** | Phần dữ liệu thực sự được kiểm tra | Không nói nội dung đã quét có được phân loại đúng không |

Ví dụ, một công cụ DLP ghi `rule_confidence=HIGH` khi chuỗi khớp định dạng số giấy tờ. Điều đó có thể chỉ cho biết mẫu regex mạnh, không có nghĩa “90% tệp này thực sự chứa giấy tờ cá nhân”. Cần kiểm tra định nghĩa của công cụ và độ chính xác trên dữ liệu đại diện.

### 2.1. “0.95” chỉ có ý nghĩa khi biết nguồn

Giả sử ba hệ thống trả:

```json
{
  "ruleEngine": {"ruleId": "ID_PATTERN", "score": 0.95},
  "ocr": {"textExtractionConfidence": 0.95},
  "classifier": {"label": "personal_data", "rawScore": 0.95}
}
```

Cả ba đều là `0.95` nhưng có thể được sinh bởi cơ chế hoàn toàn khác nhau. **Không nên lấy trung bình ba số rồi gọi kết quả là “95% chắc chắn có dữ liệu cá nhân”.** Khi hợp nhất tín hiệu, cần chiến lược đã được đánh giá, dữ liệu kiểm thử và quy tắc xử lý trường hợp công cụ không hỗ trợ nội dung.

### 2.2. Giá trị dự đoán khác quyết định nghiệp vụ

Một pipeline đáng tin cậy nên tách:

1. **Observation:** phát hiện dấu hiệu như email, cụm từ nhạy cảm, ảnh giấy tờ, file đã bị gắn nhãn từ nguồn.
2. **Prediction:** bộ phân loại đề xuất một hoặc nhiều nhãn cùng score.
3. **Assessment:** hệ thống đánh giá độ tin cậy, phạm vi scan, nguồn, hậu quả và xung đột.
4. **Decision:** policy quyết định gắn nhãn, nâng bảo vệ, giữ kiểm duyệt, chặn chia sẻ hoặc cho phép trong phạm vi.
5. **Enforcement:** điểm truy cập thực thi quyền, không chỉ ghi nhãn trong catalog.

Không sử dụng kết quả `score >= 0.9` như một phép thay thế hoàn toàn cho authorization, purpose limitation hoặc đánh giá dữ liệu cần thiết.

## 3. Score trong single-label, multi-label và phân loại phân cấp

### 3.1. Single-label classification

Trong bài toán một nhãn duy nhất, bộ phân loại có thể dự đoán một trong các mức `PUBLIC`, `INTERNAL`, `CONFIDENTIAL` hoặc `RESTRICTED`.

Ví dụ minh họa:

```json
{
  "objectId": "OBJ-1007",
  "modelVersion": "classifier-v4",
  "scores": {
    "PUBLIC": 0.04,
    "INTERNAL": 0.17,
    "CONFIDENTIAL": 0.71,
    "RESTRICTED": 0.08
  },
  "predictedLabel": "CONFIDENTIAL"
}
```

Với một mô hình softmax, các score có thể cộng thành 1, nhưng **không bảo đảm `0.71` nghĩa là xác suất đúng bằng 71%**. Nếu tập dữ liệu đánh giá khác miền dữ liệu vận hành, mô hình có thể tự tin nhưng sai.

**Lưu ý:** mức phân loại thường có thứ bậc bảo vệ, không hẳn là các nhóm độc lập về ngữ nghĩa. Nếu một tệp `RESTRICTED` cũng chứa `personal_data`, hệ thống phải ghi cả **level** và **category tag** nếu policy cần; không để softmax một nhãn đánh mất thông tin loại dữ liệu.

### 3.2. Multi-label classification

Một tài liệu có thể đồng thời chứa:

- `personal_data`.
- `assessment_result`.
- `authentication_data`.
- `contract_confidential`.

Trong multi-label, mỗi tag có score riêng:

```json
{
  "objectId": "OBJ-2011",
  "tagScores": {
    "personal_data": 0.91,
    "assessment_result": 0.83,
    "authentication_data": 0.07,
    "contract_confidential": 0.12
  }
}
```

Tổng score ở đây **không cần bằng 1**. Có thể đặt ngưỡng riêng cho từng tag, phụ thuộc false negative cost và chất lượng mô hình trên lớp đó. Không chỉ chọn tag có điểm cao nhất rồi bỏ những tag khác.

### 3.3. Hierarchical classification

Một taxonomy có thể có:

```text
Sensitive data
├── Personal data
│   ├── Contact information
│   ├── Student assessment
│   └── Identity verification
└── Security-sensitive data
    ├── Authentication secret
    └── Access-control policy
```

Một model có thể rất tự tin tài liệu chứa `Personal data` nhưng không chắc là `Contact information` hay `Student assessment`. Khi đó có thể **gắn nhãn cha ở mức đã kiểm chứng và yêu cầu review nhãn con**. Không cần ép một nhãn con chỉ vì phần mềm yêu cầu chọn đúng một category.

### 3.4. Entity-level confidence

Trong DLP hoặc NLP nhận dạng thực thể, một tài liệu có thể được tách thành các phát hiện:

| Vùng | Dự đoán | Score minh họa | Rủi ro cần xem |
| --- | --- | --- | --- |
| Dòng 12 | Email | 0.99 | Có phải email của người thật? |
| Ô C8 | Điểm số | 0.94 | Bảng có định danh đi kèm không? |
| Ảnh trang 2 | Mã giấy tờ | 0.62 | OCR mờ; cần xử lý phần chưa đọc |
| Trang 7 | Không thấy PII | Không có score phát hiện | Không chứng minh trang an toàn |

Độ nhạy cảm **của object** thường phụ thuộc tổng hợp phát hiện, mục đích và ngữ cảnh. Một thực thể nhạy cảm có căn cứ mạnh trong một tệp nhiều trang có thể đủ để đặt object vào vùng hạn chế, dù phần lớn trang còn lại không chứa dữ liệu cá nhân.

## 4. Calibration: điểm tự tin có phản ánh kết quả thực tế không?

**Calibration (hiệu chuẩn xác suất)** là kiểm tra và điều chỉnh sao cho các dự đoán có mức score tương tự có tần suất đúng tương ứng trên dữ liệu đại diện. Đây là thuộc tính ở mức **nhiều quan sát**, không phải giấy bảo đảm cho một lần dự đoán.

### 4.1. Ví dụ về calibration

Giả sử một mô hình đưa 100 object vào nhóm có dự đoán `CONFIDENTIAL` với score khoảng `0.8`. Sau khi người có thẩm quyền gán nhãn tham chiếu và đối chiếu, chỉ 55 object thật sự thuộc nhãn đó. Trên nhóm này, mô hình **quá tự tin**: score khoảng 0.8 nhưng tần suất đúng khoảng 0.55.

Nếu nhóm tương tự có 80 object đúng trên 100, score khoảng 0.8 có thể hợp lý hơn trong phạm vi dữ liệu kiểm tra. **Vẫn không thể kết luận mỗi object có đúng 80% cơ hội thuộc một nhãn** nếu bài toán hoặc phân bố thay đổi.

| Nhóm score dự đoán | Số dự đoán minh họa | Tỷ lệ đúng thực tế minh họa | Nhận xét |
| --- | ---: | ---: | --- |
| 0.50–0.59 | 100 | 0.52 | Gần tương ứng |
| 0.60–0.69 | 100 | 0.49 | Quá tự tin |
| 0.70–0.79 | 100 | 0.60 | Quá tự tin |
| 0.80–0.89 | 100 | 0.78 | Gần hơn |
| 0.90–1.00 | 100 | 0.81 | Có thể vẫn quá tự tin |

Số liệu trên **hoàn toàn giả lập để giải thích phương pháp**. Đánh giá thực tế cần dùng tập mẫu có nhãn đáng tin, đủ kích thước, phản ánh đúng miền dữ liệu và chia nhóm phù hợp.

### 4.2. Các cách hiệu chuẩn thường gặp

Tùy loại mô hình, có thể xem xét:

- **Temperature scaling:** điều chỉnh logit theo tham số học từ tập validation riêng.
- **Platt scaling hoặc logistic calibration:** học ánh xạ từ score sang xác suất cho bối cảnh thích hợp.
- **Isotonic regression:** ánh xạ đơn điệu linh hoạt, cần cẩn thận khi mẫu hiệu chuẩn ít.
- **Calibration theo lớp:** cần trong multi-label hoặc khi các category có phân bố rất khác.

Không phương pháp nào tự giải quyết mọi vấn đề. Hiệu chuẩn trên dữ liệu không đại diện, tập quá ít hoặc bị rò rỉ giữa train/test có thể tạo kết quả lạc quan giả. **Calibration không thay thế việc cải thiện dữ liệu gán nhãn, nhận diện trường hợp ngoài miền và đo error cost.**

### 4.3. Reliability diagram và chỉ số

Một **reliability diagram** đặt độ tin cậy dự đoán trung bình cạnh tỷ lệ chính xác thực tế theo từng nhóm score. Các điểm gần đường chéo thể hiện mức hiệu chuẩn tốt hơn theo phép đo đó.

Hai chỉ số có thể sử dụng:

- **Expected Calibration Error (ECE):** tổng sai lệch tuyệt đối giữa confidence trung bình và accuracy trong các bin, có trọng số theo số mẫu mỗi bin. Kết quả phụ thuộc cách chia bin và cách định nghĩa score.
- **Brier score:** trung bình bình phương sai khác giữa xác suất dự đoán và nhãn đúng, phù hợp với những bài toán dự đoán xác suất nhất định; với nhiều lớp cần định nghĩa phiên bản tương ứng.

Một mô hình có ECE thấp vẫn có thể **khả năng phân biệt lớp kém** hoặc bỏ sót nhiều dữ liệu nhạy cảm. Vì vậy cần xem **calibration, precision/recall và lỗi nguy hiểm** đồng thời.

### 4.4. Khi nào cần hiệu chuẩn lại?

- Model version hoặc cách tiền xử lý thay đổi.
- Tài liệu chuyển từ tiếng Việt thuần sang nhiều ngôn ngữ.
- Nguồn tăng đột biến ảnh scan, ZIP, dữ liệu công ty con hoặc đối tác mới.
- Taxonomy/định nghĩa `CONFIDENTIAL` thay đổi.
- Tỷ lệ thực tế của từng loại dữ liệu thay đổi mạnh.
- Phát hiện score tự tin cao nhưng bị reviewer bác bỏ lặp lại.

Không tự điều chỉnh threshold theo dữ liệu mới nếu chưa kiểm tra hậu quả, sample bias và khả năng duy trì các ràng buộc bảo mật.

## 5. Precision, recall và các lỗi phân loại có hậu quả khác nhau

### 5.1. Confusion matrix cho một tag nhạy cảm

Xét tag `personal_data`:

| | Thực tế có dữ liệu cá nhân | Thực tế không có dữ liệu cá nhân |
| --- | ---: | ---: |
| **Dự đoán có dữ liệu cá nhân** | TP (True Positive) | FP (False Positive) |
| **Dự đoán không có dữ liệu cá nhân** | FN (False Negative) | TN (True Negative) |

- **Precision = TP / (TP + FP):** trong những object bị dự đoán có tag, tỷ lệ bao nhiêu thực sự có.
- **Recall = TP / (TP + FN):** trong những object thực sự có tag, hệ thống tìm được bao nhiêu.
- **False negative rate = FN / (TP + FN):** tỷ lệ bỏ sót ở nhóm có dữ liệu.
- **False positive rate = FP / (FP + TN):** tỷ lệ báo nhầm ở nhóm không có dữ liệu.
- **F1-score:** trung bình điều hòa của precision và recall; hữu ích nhưng không phản ánh đầy đủ chênh lệch chi phí của hai loại lỗi.

Mẫu có nhiều object `PUBLIC` hơn `RESTRICTED` dễ khiến accuracy tổng thể trông cao dù mô hình bỏ sót nhiều tệp đặc biệt nhạy cảm.

### 5.2. Bài toán hậu quả không đối xứng

| Tình huống | False positive | False negative |
| --- | --- | --- |
| Phát hiện mật khẩu/token trong file | Tạm chặn file bình thường, tăng review | Cho bí mật truy cập đi vào vùng/chia sẻ không phù hợp |
| Phát hiện bảng điểm | Tài liệu không phải bảng điểm bị hạn chế nhầm | Bảng điểm bị phát hành quá rộng |
| Xác định tài liệu công khai | Tài liệu chưa được phép bị kết luận công khai (lỗi nguy hiểm) | Tài liệu công khai bị chậm xuất bản |
| Phát hiện dữ liệu kiểm thử | Dữ liệu thật bị nhận nhầm là test (nguy hiểm) | Dữ liệu test bị áp kiểm soát cao hơn cần thiết |

Hậu quả phụ thuộc **action**. Nếu mô hình dự đoán `PUBLIC` và policy tự cấp link public, lỗi dự đoán PUBLIC có thể cực kỳ nghiêm trọng. Do đó nên **tách kết luận có nguy cơ nhạy cảm khỏi quyết định cho phép công khai**, yêu cầu nguồn phê duyệt phát hành khi phù hợp.

### 5.3. Ví dụ số học minh họa

Giả sử đã đối chiếu 1.000 object bằng tập tham chiếu có chất lượng:

- 100 object thực sự chứa dữ liệu cá nhân.
- Hệ thống phát hiện đúng 90 object: `TP=90`.
- Bỏ sót 10: `FN=10`.
- Báo nhầm 60 object không nhạy cảm: `FP=60`.
- Nhận đúng 840 object không có tag: `TN=840`.

Khi đó:

```text
precision = 90 / (90 + 60) = 0.60
recall    = 90 / (90 + 10) = 0.90
FPR       = 60 / (60 + 840) = 0.0667
accuracy  = (90 + 840) / 1000 = 0.93
```

Accuracy 93% **không đủ** để tự động cho xuất bản. Hệ thống vẫn bỏ sót 10 object có dữ liệu cá nhân, và 60 object báo nhầm làm tăng tải review. Phải xét mức nghiêm trọng của 10 object bị bỏ sót, phạm vi sử dụng và cách xử lý khi thiếu bằng chứng.

### 5.4. Precision–recall trade-off

Hạ ngưỡng cảnh báo thường giúp tăng khả năng phát hiện (recall) nhưng có thể tăng báo nhầm; tăng ngưỡng có thể giảm báo nhầm nhưng bỏ sót thêm. Quan hệ thực tế phụ thuộc dữ liệu và mô hình, không phải quy luật số học bảo đảm cho mọi detector.

Nên chọn threshold trên tập validation riêng, sau đó **đánh giá cuối** bằng tập test độc lập. Không dùng tập test liên tục để tinh chỉnh ngưỡng vì sẽ làm sai lệch đánh giá tổng quát hóa.

## 6. Policy theo rủi ro: confidence không phải nút bật PUBLIC

### 6.1. Tách phát hiện, nhãn đề xuất và quyết định

Một kiến trúc hữu ích:

```mermaid
flowchart TD
    U["Object mới hoặc đã đổi version"] --> Q["Quarantine / quyền mặc định hạn chế"]
    Q --> S["Scan có phạm vi: text, metadata, OCR, archive"]
    S --> M["Model/rules: nhãn + score + bằng chứng tối thiểu"]
    M --> C["Đánh giá calibration, coverage, xung đột, rủi ro"]
    C --> D{"Đủ điều kiện quyết định tự động?"}
    D -->|"Có"| P["Policy engine: scope, purpose, người nhận"]
    D -->|"Không"| R["Review của owner/steward"]
    R --> P
    P --> E["Enforcement: read, download, share, retain"]
    E --> A["Audit và giám sát; thay đổi thì phân loại lại"]
```

Thành phần nào cũng cần định nghĩa nguồn có thẩm quyền và cách xử lý lỗi. Nếu scanner gặp file mã hóa không đọc được, trạng thái phải phản ánh **coverage thiếu**, không được diễn giải như “không thấy nhạy cảm nên an toàn”.

### 6.2. Ba vùng quyết định

Một số hệ thống chọn ba vùng:

1. **Strong evidence / high-risk finding:** có bằng chứng mạnh về dữ liệu nhạy cảm. Có thể **tự động tăng bảo vệ hoặc chặn chia sẻ**, tùy quy tắc đã phê duyệt.
2. **Uncertain / conflicting:** score gần ngưỡng, nguồn không đáng tin, OCR yếu hoặc nhiều detector bất đồng. **Yêu cầu review** và tiếp tục giới hạn quyền.
3. **Evidence of lower sensitivity:** không thấy tín hiệu nhạy cảm với scan đủ phạm vi, nguồn đáng tin và các điều kiện khác đạt. **Vẫn cần policy cho phép hạ nhãn/công bố**; không tự public chỉ vì một score thấp.

Điều này tránh “tính đối xứng giả”: **tự động nâng mức bảo vệ** khi có tín hiệu nhạy cảm thường khác về hậu quả với **tự động hạ mức bảo vệ** khi mô hình không phát hiện.

### 6.3. Ví dụ ngưỡng minh họa

Một tổ chức có thể đặt chính sách thử nghiệm như:

| Điều kiện | Hành động tham khảo | Ghi chú |
| --- | --- | --- |
| Phát hiện secret/token bằng rule có bằng chứng đủ mạnh | Quarantine/giới hạn chia sẻ và xác minh | Không log giá trị secret phát hiện |
| Score nhạy cảm cao, model đã được đánh giá cho đúng loại tài liệu | Đề xuất tăng nhãn và áp quyền bảo vệ tương ứng | Có owner review nếu quy định yêu cầu |
| Score trung bình hoặc detector mâu thuẫn | `NEEDS_REVIEW`, không mở link rộng | Duy trì trạng thái thận trọng |
| Không có phát hiện nhưng scan coverage không đầy đủ | `UNKNOWN_CONTENT` và giới hạn quyền | Đặc biệt với ZIP mã hóa, ảnh mờ |
| Không có phát hiện và scan tốt | Chuyển sang kiểm tra quy trình phát hành và purpose | Không mặc định `PUBLIC` |
| Nhãn hạ từ `RESTRICTED` xuống `INTERNAL` | Phê duyệt/kiểm chứng độc lập theo policy | Kể cả score model rất cao về `INTERNAL` |

Không có ngưỡng 0.8 hay 0.95 áp dụng cho mọi tổ chức, dữ liệu và loại tag. **Ngưỡng phải là kết quả đánh giá**, được version hóa và gắn với hành động cụ thể.

### 6.4. Ma trận hai chiều: confidence × impact

Một nhãn có điểm giống nhau có thể dẫn đến hành động khác:

| Tác động nếu bỏ sót | Confidence của tín hiệu nhạy cảm | Cách phản ứng hợp lý |
| --- | --- | --- |
| Cao: bí mật xác thực, giấy tờ xác minh | Cao | Giới hạn ngay và xác minh theo quy trình |
| Cao | Thấp/chưa biết | Tiếp tục hạn chế, xử lý phần không chắc chắn; không public |
| Thấp/trung bình: bản nháp tài liệu | Cao | Áp nhãn phù hợp, có thể cho owner chỉnh sau review |
| Thấp/trung bình | Thấp | Review theo ưu tiên, hạn chế tối thiểu theo policy |

Confidence phản ánh thông tin từ detector; **impact** phản ánh hậu quả của hành động sai. Không gộp chúng thành một công thức bất biến như `risk = 1 - confidence`. Hậu quả còn phụ thuộc quyền hiện hữu, loại dữ liệu, bên nhận, mục đích và khả năng đảo ngược hành động.

## 7. Abstention và review: khi nào mô hình nên nói “không biết”?

**Abstention/selective classification** là khả năng không đưa ra quyết định nhãn cuối khi thiếu chứng cứ tin cậy. Đây là chức năng an toàn và thực tế hơn so với việc bắt mô hình luôn chọn một nhãn.

### 7.1. Trigger cần review

- Điểm dự đoán sát threshold hoặc margin giữa hai nhãn quan trọng quá nhỏ.
- Scanner không đọc hết file, vùng OCR quá mờ, tệp có password hoặc archive lồng nhau.
- Tài liệu thuộc ngôn ngữ, định dạng hoặc nguồn ngoài phạm vi model đã kiểm thử.
- Quy tắc phát hiện mật khẩu/PII và model ngữ cảnh đưa kết luận khác nhau.
- Nhãn mới mâu thuẫn với provenance, label nguồn hoặc mức bảo vệ container.
- Object sắp được gửi ra bên ngoài hoặc phát link công khai.
- Mục đích xử lý thay đổi; nhãn cấp dữ liệu chưa giải thích quyền chia sẻ.
- Object mới có tác động lớn nếu bị phân loại sai, kể cả khi score cao.

### 7.2. Coverage của hệ thống tự động

**Coverage** là tỷ lệ đối tượng/lần dự đoán mà hệ thống có thể đưa vào nhánh quyết định tự động theo tiêu chí đã xác định. Giả sử 1.000 tệp, 700 tệp được phân loại tự động còn 300 tệp cần review:

```text
automatic coverage = 700 / 1000 = 70%
review/abstain rate = 300 / 1000 = 30%
```

Phải theo dõi **error rate trong nhóm được tự động xử lý**, không chỉ tỷ lệ coverage. Một hệ thống đạt 95% coverage nhưng tự động public nhầm tài liệu nhạy cảm có thể kém an toàn hơn hệ thống đạt 70% coverage với bước review rõ ràng.

### 7.3. Không biến review queue thành kho dữ liệu nhạy cảm mới

Hệ thống review nên hiển thị đúng phần nội dung cần thiết, có masking, quyền theo nhiệm vụ và cơ chế truy cập có audit. Reviewer không cần tải bản gốc của mọi hồ sơ.

Nếu cần ví dụ đối chiếu, lưu **vị trí vùng phát hiện** và tham chiếu đến object trong kho được bảo vệ, thay vì copy toàn văn, giấy tờ hoặc token vào ticket. Reviewer và công cụ annotation cũng cần retention, quyền chia sẻ và khả năng xóa.

### 7.4. Reviewer không tự động là ground truth

Nhãn do con người gắn vẫn có thể không nhất quán. Với tài sản rủi ro cao, có thể dùng:

- Hướng dẫn gán nhãn và taxonomy cụ thể.
- Review hai người đối với trường hợp mơ hồ.
- Quy trình giải quyết bất đồng.
- Kiểm tra ngẫu nhiên nhãn đã duyệt.
- Ghi nguồn căn cứ, không chỉ một checkbox `verified=true`.

Ground truth dùng để đo model cần có quy trình chất lượng và tiêu chí áp dụng cho từng nhóm dữ liệu.

## 8. Nguồn làm confidence sai lệch

### 8.1. OCR và ảnh scan

OCR có thể đọc nhầm chữ hoặc bỏ qua vùng thông tin:

- Ảnh bị nhòe, nghiêng, phản sáng hoặc có chữ viết tay.
- Văn bản xen nhiều ngôn ngữ và dấu tiếng Việt.
- Giấy tờ bị cắt mép, watermark che chữ, ảnh chứa nhiều trang.
- Bản scan nhỏ khiến số định danh không thể nhận dạng.

Nếu OCR không trích được chữ, classifier chạy trên text rỗng có thể trả score rất thấp cho `personal_data`. Đó là **khoảng trống quan sát**, không phải bằng chứng file không chứa dữ liệu cá nhân.

Nên ghi metadata như `ocr_status`, `pages_processed`, `pages_total` và `extraction_quality` theo cách phù hợp; những số này **khác** xác suất dữ liệu nhạy cảm.

### 8.2. Archive, file được bảo vệ và dữ liệu nhúng

Một file ZIP hoặc Office có thể chứa:

- Tệp con nhạy cảm.
- Sheet ẩn, comment, revision history, object nhúng.
- Password-protected content mà scanner không đọc.
- File lồng nhiều lớp đến giới hạn tài nguyên hệ thống.

Không sử dụng nhãn `NO_PII` chỉ vì scanner dừng ở hạn độ sâu. Cần phân biệt `NOT_DETECTED` với `NOT_SCANNED`/`PARTIALLY_SCANNED`.

### 8.3. Domain shift và dữ liệu ngoài phân bố

Model được huấn luyện trên bảng điểm tiếng Anh có thể hoạt động khác với ảnh sổ điểm viết tay tiếng Việt. File từ nhà cung cấp mới, kiểu OCR mới hoặc định dạng riêng của công ty cũng có thể khiến điểm mất ý nghĩa.

**Out-of-distribution (OOD)** detection có thể dùng tín hiệu riêng, nhưng bản thân một điểm “OOD confidence” cũng cần được đánh giá. Không nên chỉ dựa vào softmax cao để tuyên bố một input lạ là đã được phân loại chính xác.

### 8.4. Class imbalance và base rate

Một hệ thống có 99% file bình thường và 1% file chứa secret có thể đạt accuracy cao bằng cách gần như luôn dự đoán “không có secret”. Nhưng đó có thể là lựa chọn nguy hiểm cho mục tiêu phòng ngừa lộ khóa.

Precision cũng thay đổi theo **base rate** của dữ liệu thực. Ngưỡng phù hợp ở một kho chứa chủ yếu hồ sơ nhân sự có thể không phù hợp ở kho giáo trình công khai.

Nên báo cáo số lượng và tỷ lệ của từng nhãn, số mẫu, confusion matrix/precision/recall theo lớp và theo nhóm nguồn dữ liệu, thay vì chỉ xuất “global accuracy”.

### 8.5. Rule engine và LLM

Một số lưu ý:

- Regex khớp email có thể tìm được địa chỉ giả, placeholder hoặc chuỗi không thuộc người thật.
- Bộ rule có thể mạnh với mẫu định danh rõ ràng nhưng yếu với văn bản tự do.
- LLM có thể trả lời `confidence=0.98` trong JSON theo yêu cầu prompt, nhưng **giá trị tự khai của mô hình không mặc nhiên là xác suất đã hiệu chuẩn**.
- Token probability/log probability (nếu mô hình/API cung cấp) cũng không thể lấy trực tiếp làm độ tin cậy của kết luận bảo mật nếu chưa có phương pháp kiểm chứng.
- Nhiều detector cùng dùng một nguồn text do OCR lỗi có thể đồng thuận nhưng cùng sai.

Vì vậy, cần định nghĩa đầu ra rõ ràng, đo chất lượng trên tập nhãn, theo dõi phạm vi hỗ trợ và sử dụng **quy trình chính sách độc lập** để quyết định hành động.

## 9. Xây tập đánh giá và chọn ngưỡng đúng cách

### 9.1. Xác định nhãn tham chiếu

Trước khi đo score cần có câu trả lời cho:

- Định nghĩa `personal_data` hoặc `RESTRICTED` theo taxonomy nào?
- Tệp nhiều trang có một vùng nhạy cảm sẽ nhận nhãn gì?
- Dữ liệu giả lập và dữ liệu cá nhân thật được phân biệt như thế nào?
- Một mã người học đã pseudonymize còn được xem là dữ liệu có thể liên kết không?
- Ai có thẩm quyền phê duyệt và giải quyết bất đồng?

Không có định nghĩa ổn định thì score đẹp cũng khó dùng.

### 9.2. Phân chia train, validation và test

- **Training set:** học tham số hoặc xây rule.
- **Validation/calibration set:** chọn threshold, hiệu chuẩn score và lựa chọn cấu hình.
- **Test set độc lập:** đo chất lượng sau cùng, không dùng liên tục để tối ưu.

Cần tránh **data leakage** giữa các tập, ví dụ:

- Các phiên bản khác nhau của cùng một file xuất hiện ở train và test.
- Cùng một mẫu biểu sinh nhiều bản sao với thay vài tên nhưng được chia ngẫu nhiên.
- Một bản ghi do cùng người/tổ chức tạo xuất hiện ở cả hai bên làm mô hình nhớ cấu trúc.
- Dùng tập kiểm thử đã được nhìn thấy trong quá trình sửa prompt, rule hoặc mô hình.

Trong nhiều hệ thống, chia theo **nguồn, thời điểm, người tạo hoặc nhóm tài liệu** có thể kiểm tra khả năng tổng quát hóa tốt hơn chia ngẫu nhiên từng file. Phải chọn theo cách dữ liệu thật thay đổi.

### 9.3. Đánh giá đa chiều

Nên đo ít nhất:

| Góc nhìn | Chỉ số/câu hỏi |
| --- | --- |
| Nhãn riêng | Precision, recall, FN/FP cho từng loại dữ liệu |
| Nhãn mức bảo vệ | Nhầm `RESTRICTED` thành `PUBLIC` xảy ra bao nhiêu? |
| Calibration | Score 0.8 tương ứng tỷ lệ đúng ra sao trên mẫu? |
| Coverage | Bao nhiêu object được tự động xử lý, bao nhiêu cần review? |
| Chất lượng scan | Bao nhiêu tệp/đoạn không thể đọc hoặc chỉ đọc một phần? |
| Theo định dạng | PDF, DOCX, XLSX, ảnh scan, ZIP, audio khác nhau thế nào? |
| Theo ngôn ngữ | Tiếng Việt, tiếng Anh, hỗn hợp và thuật ngữ ngành |
| Theo nguồn | File người dùng, hồ sơ đối tác, log, dữ liệu kiểm thử |
| Theo hành động | Bao nhiêu lần auto-block nhầm và bao nhiêu lần sai khi cho share? |
| Theo thời gian | Chất lượng thay đổi sau model/policy/source update? |

Các trường dữ liệu nhạy cảm có thể rất hiếm. Cần cố ý lấy đủ ví dụ thuộc lớp hiếm để đo khả năng phát hiện, rồi tính toán khi áp dụng vào phân bố vận hành thực tế. Không được giả vờ tập mẫu đã cân bằng có cùng base rate với production.

### 9.4. Ngưỡng theo từng nhãn, không chỉ một số toàn cục

Một thiết kế có thể dùng:

```yaml
threshold_policy:
  version: classification-confidence-policy-v1
  model_reference: classifier-v4
  data_scope: supported-document-types
  labels:
    authentication_secret:
      detection_review_threshold: 0.35
      strong_signal_threshold: 0.85
      action_on_strong_signal: QUARANTINE
    personal_data:
      detection_review_threshold: 0.50
      strong_signal_threshold: 0.90
      action_on_strong_signal: RESTRICT_AND_REVIEW
    internal_draft:
      detection_review_threshold: 0.65
      strong_signal_threshold: 0.92
      action_on_strong_signal: PROPOSE_LABEL
  unsupported_or_incomplete_scan: NEEDS_REVIEW
  public_release_requires: approved_publication_policy
  threshold_evidence: validation-report-reference
```

**Các ngưỡng trên hoàn toàn giả lập** để minh họa cấu hình; không phải thông số được khuyến cáo triển khai. Tên `strong_signal_threshold` chỉ là ngưỡng tín hiệu theo model đã đánh giá, không mặc nhiên mang nghĩa xác suất đúng. Khi policy thay đổi phải có version, owner, bằng chứng đo và quy trình rollback.

## 10. Bản ghi classification decision có thể kiểm chứng

Mỗi object cần theo dõi đủ dữ liệu để giải thích **ai/điều gì gắn nhãn và vì sao hệ thống thực hiện một hành động**.

### 10.1. Ví dụ metadata

```yaml
classification_record:
  object_id: OBJ-2026-0071
  object_version: ver-2
  owner: learning-operations
  purpose_id: assess_course_submission
  source: learner-upload
  taxonomy_version: data-label-v3
  scanner:
    scan_run_id: SCAN-412
    model_version: classifier-v4
    rulepack_version: pii-rules-v7
    scan_status: COMPLETE
    pages_processed: 8
    pages_total: 8
    ocr_status: NOT_REQUIRED
  findings:
    - category: personal_data
      score_type: calibrated_probability
      score: 0.93
      threshold_policy: classification-confidence-policy-v1
      evidence_ref: protected-finding-ref
    - category: assessment_result
      score_type: raw_model_score
      score: 2.14
      evidence_ref: protected-finding-ref-2
  outcome:
    proposed_label: CONFIDENTIAL
    review_state: NEEDS_OWNER_CONFIRMATION
    enforcement_state: RESTRICTED_PENDING_REVIEW
  audit:
    decision_ref: CLASSIFY-2026-71
    reviewer_ref: null
    next_review_trigger: content_or_policy_change
```

Lưu ý trường `score_type` và trạng thái `scan_status`: chúng ngăn việc người dùng diễn giải một raw score thành xác suất hoặc cho rằng một kết quả không được quét là negative. `evidence_ref` chỉ là tham chiếu đến bằng chứng trong kho được bảo vệ, không cần sao chép nội dung nhạy cảm sang catalog.

### 10.2. Các trạng thái cần phân biệt

| Trạng thái | Ý nghĩa |
| --- | --- |
| `UNSCANNED` | Chưa chạy công cụ; không có kết quả phân loại |
| `PARTIAL_SCAN` | Chỉ xử lý một phần nội dung hoặc metadata |
| `AUTO_SUGGESTED` | Detector đề xuất nhãn, chưa đạt quy trình xác minh |
| `AUTO_RESTRICTED` | Tự động áp biện pháp bảo vệ theo chính sách |
| `NEEDS_REVIEW` | Chưa đủ căn cứ, mâu thuẫn, ảnh hưởng cao hoặc ngoài miền |
| `OWNER_VERIFIED` | Đã có xác nhận từ vai trò có thẩm quyền theo quy trình |
| `POLICY_ENFORCED` | Điểm kiểm soát truy cập/retention đã áp điều kiện tương ứng |
| `STALE` | Object version, model, policy hoặc nguồn đã đổi, cần đánh giá lại |
| `RETIRED` | Object không còn mục đích hoạt động; cần kiểm tra retention và bản sao |

Trạng thái `AUTO_RESTRICTED` không đồng nghĩa reviewer đã xác minh loại dữ liệu, và `OWNER_VERIFIED` không đồng nghĩa quyền thực tế đã được cấu hình đúng. Cần tách **kết quả đánh giá** với **tình trạng thực thi**.

## 11. Thiết kế một decision gate với score

### 11.1. Quy tắc ưu tiên an toàn

Một điểm quyết định nên:

1. Xác định object/version và mục đích.
2. Từ chối hoặc giới hạn publish khi chưa scan hoặc scan không đủ phạm vi theo policy.
3. Xem các phát hiện có tác động cao và nguồn tin cậy đặc biệt.
4. Kiểm tra score type và version; chỉ so ngưỡng được xây cho loại score và phạm vi tương ứng.
5. Xử lý mâu thuẫn nhãn, nguồn và ngôn ngữ/định dạng ngoài miền.
6. Áp quyết định tạm `RESTRICT`/`REVIEW` cho tình huống không chắc chắn.
7. Cho phép publish hoặc share **chỉ khi authorization, purpose và các quy tắc phát hành đạt**, không chỉ vì score thấp.
8. Ghi audit có kiểm soát và liên kết quyết định với content version.

### 11.2. Pseudocode

```text
function classifyAndGate(object, scan, policy, actor, requestedAction):
    if not isAuthorizedToRequest(actor, object, requestedAction):
        return DENY

    if scan.objectVersion != object.currentVersion:
        return RESTRICT_AND_RESCAN

    if scan.status != COMPLETE or scan.outOfSupportedScope:
        return RESTRICT_AND_REVIEW

    if scan.findings contain VERIFIED_HIGH_IMPACT_SECRET:
        return RESTRICT_AND_ESCALATE

    for each finding in scan.findings:
        threshold = policy.thresholdFor(
            finding.category,
            finding.scoreType,
            scan.modelVersion,
            object.context
        )
        if threshold is UNKNOWN:
            return RESTRICT_AND_REVIEW
        if finding.score >= threshold.reviewThreshold:
            markForOwnerReview(finding.category)
        if finding.score >= threshold.restrictThreshold:
            increaseProtection(object, finding.category)

    if hasUnresolvedReview(object) or hasConflictingEvidence(object):
        return RESTRICT_AND_REVIEW

    if requestedAction == PUBLISH_PUBLIC:
        if not hasIndependentPublicationApproval(object):
            return DENY_OR_REQUIRE_APPROVAL

    if not authorizes(policy, actor, object, requestedAction):
        return DENY

    return ALLOW_WITH_CONSTRAINTS
```

Đây là ví dụ logic; một ứng dụng thật cần rõ các trường hợp null, quá hạn, lỗi service, concurrency và cách điểm thực thi áp constraint. **Đặc biệt không được để client tự đặt `scan.status=COMPLETE`, `verified=true` hoặc `score_type` rồi qua mặt quy trình.**

### 11.3. Ví dụ Java cho kết quả phân loại

```java
import java.util.List;

enum ScoreType {
    RAW_MODEL_SCORE,
    CALIBRATED_PROBABILITY,
    RULE_STRENGTH
}

enum ScanStatus {
    COMPLETE, PARTIAL, UNSUPPORTED, FAILED
}

enum Decision {
    RESTRICT, NEEDS_REVIEW, PROPOSE_LABEL
}

record Finding(
        String category,
        ScoreType scoreType,
        double score,
        String detectorVersion
) {}

record ClassificationInput(
        String objectId,
        String versionId,
        ScanStatus status,
        List<Finding> findings
) {}

final class ClassificationGate {
    Decision decide(ClassificationInput input) {
        if (input.status() != ScanStatus.COMPLETE) {
            return Decision.NEEDS_REVIEW;
        }
        // Ví dụ đơn giản: phát hiện secret là tín hiệu tăng bảo vệ.
        boolean secretSignal = input.findings().stream()
                .anyMatch(f -> f.category().equals("authentication_secret"));
        if (secretSignal) {
            return Decision.RESTRICT;
        }
        return Decision.PROPOSE_LABEL;
    }
}
```

Code này **chỉ minh họa phân tách cấu trúc dữ liệu với quyết định**; không được dùng trực tiếp làm policy sản xuất. Nó cố ý không hạ nhãn hoặc cho public, chưa xử lý ngưỡng, nguồn detector, calibration, false positive, version/purpose, ngoại lệ và authorization. Cần có policy engine và kiểm thử chính thức trước khi triển khai.

## 12. Confidence và quyền riêng tư của quá trình quét

### 12.1. Mô hình phân loại cũng xử lý dữ liệu

Muốn gắn nhãn, scanner có thể phải đọc nội dung, trích văn bản từ ảnh, parse spreadsheet và kiểm tra một số vùng nhạy cảm. Điều này tạo thêm **hoạt động xử lý dữ liệu cá nhân**, ngay cả khi kết quả cuối chỉ là một tag.

Thiết kế cần xác định:

- Phạm vi và căn cứ xử lý phù hợp cho việc phân loại bảo mật.
- Object nào được quét và ở vùng tin cậy nào.
- Scanner chạy tại chỗ, trong dịch vụ nội bộ hay phải gửi nội dung cho provider.
- Có được phép dùng dữ liệu để huấn luyện lại model không; không mặc định đồng ý.
- Scan logs, text chunks, OCR output, embeddings và ticket review giữ gì, bao lâu.
- Ai có thể xem các vùng nhạy cảm và bản ghi quyết định.
- Quy trình xử lý khi người dùng yêu cầu sửa/xóa dữ liệu hợp lệ.

**Mục tiêu là quét đủ để bảo vệ, không tạo thêm kho dữ liệu nhạy cảm lớn hơn bản gốc.**

### 12.2. Dữ liệu tối thiểu cho telemetry

Thay vì log đoạn chứa mật khẩu hoặc số định danh, có thể ghi:

```json
{
  "scanRunId": "SCAN-412",
  "objectRef": "OBJ-2026-0071",
  "modelVersion": "classifier-v4",
  "scanStatus": "COMPLETE",
  "categoriesDetected": ["personal_data"],
  "scoreBucket": "0.90-0.99",
  "decision": "RESTRICT_AND_REVIEW"
}
```

Ngay cả object reference và loại dữ liệu vẫn có thể tạo thông tin nhạy cảm khi liên kết được với người dùng. Cần phân quyền và retention. Đối với kiểm toán/hiệu chuẩn, có thể cần score chính xác hơn ở kho đánh giá được bảo vệ; không cần phát mọi score chi tiết vào tất cả hệ thống log.

### 12.3. Bản sao và dữ liệu huấn luyện

Để cải thiện mô hình, không nên tự giữ mọi file đã quét vô thời hạn. Có thể:

1. Thu phản hồi reviewer đã được phép dùng cho đánh giá.
2. Chọn tập mẫu đủ đại diện và có purpose riêng.
3. Giảm định danh hoặc sử dụng dữ liệu tổng hợp giả lập khi có thể.
4. Có retention và quyền riêng cho tập train/validation/test.
5. Theo dõi nguồn và phiên bản tập dữ liệu để có thể xử lý yêu cầu hợp lệ.

Một bản copy production vào môi trường phát triển có thể chứa giấy tờ hoặc token; cần tránh dùng credential thật và dữ liệu cá nhân không cần cho thử nghiệm detector.

## 13. Phân loại sai ảnh hưởng tới masking, retention và xóa

### 13.1. Khi nhãn quá thấp

Hệ thống có thể:

- Cho phép tạo public link hoặc cấp quyền khách ngoài không phù hợp.
- Không bật masking/redaction cho file xuất.
- Đẩy nội dung sang warehouse, search index hoặc AI assistant rộng hơn phạm vi.
- Áp retention không phù hợp hoặc không nhận ra nghĩa vụ bảo vệ đặc thù.

Vì vậy lỗi **false negative ở loại dữ liệu nhạy cảm** có thể có hậu quả vượt ra ngoài hệ thống phân loại, đặc biệt khi nhãn là đầu vào quyết định quyền.

### 13.2. Khi nhãn quá cao

Hệ thống có thể:

- Chặn phát hành giáo trình hợp lệ hoặc làm tăng hàng đợi review.
- Chặn dữ liệu mà nhóm nghiệp vụ cần để thực hiện nghĩa vụ.
- Giữ tài sản theo quy trình đặc biệt quá lâu hoặc xử lý retention sai nếu tổ chức thiết kế policy dựa vào nhãn không phù hợp.
- Tạo thêm bản sao thủ công do người dùng né chính sách.

Không phải lúc nào “càng bảo thủ càng tốt” cũng là lời giải cuối cùng. **Đối với các hành động có rủi ro cao, giới hạn tạm thời và review có thời hạn** có thể an toàn hơn việc gắn nhãn cao vĩnh viễn không ai rà soát.

### 13.3. Dữ liệu dẫn xuất và thay đổi nhãn

Một báo cáo tổng hợp từ bảng điểm có thể giảm rủi ro lộ định danh nhưng vẫn cần kiểm tra nhóm nhỏ hoặc khả năng suy luận. Ngược lại, OCR, indexing hoặc trích xuất ảnh có thể tạo bản text mới chứa thông tin vốn khó tìm trong tệp gốc.

Khi có dữ liệu dẫn xuất, lineage nên ghi:

- `source_object/version` và `target_object/version`.
- Phép biến đổi, ví dụ `redact`, `aggregate`, `ocr`, `extract`.
- Nhãn của nguồn và kết quả phân loại riêng cho đích.
- Nguồn bằng chứng/đánh giá hạ nhãn nếu có.
- Người nhận, mục đích, retention và các bản sao liên quan.

Không tự suy ra “nguồn đã gắn `CONFIDENTIAL` thì mọi bản dẫn xuất đều luôn cùng nhãn” hoặc “output đã masking thì chắc chắn `PUBLIC`”. Cần chính sách và kiểm tra thực tế.

### 13.4. Retention cho metadata score

Một bản ghi score có thể cần để giải thích quyết định trong thời gian nhất định, nhưng không nhất thiết cần tồn tại lâu bằng tài liệu gốc. Khi xóa object theo yêu cầu hợp lệ:

- Xác định metadata review/scan nào còn chứa dữ liệu cá nhân hoặc liên kết được với người.
- Xử lý nhãn, preview, OCR text, index, cache và các bản export theo chính sách.
- Đánh giá nghĩa vụ giữ audit ở mức cần thiết, không mặc định giữ payload thô.
- Kiểm tra bản backup, dữ liệu test và dataset dùng để hiệu chuẩn/huấn luyện nếu có.
- Không báo “đã xóa toàn bộ” khi có bản còn tồn tại ngoài phạm vi đã xác minh.

## 14. Monitoring: model drift, lỗi phát hành và chất lượng review

### 14.1. Những chỉ số nên theo dõi

| Chỉ số | Điều cần quan sát |
| --- | --- |
| Precision/recall theo tag | Phát hiện lệch chất lượng, đặc biệt với tag nguy cơ cao |
| False negative có hậu quả lớn | Số/tỷ lệ file nhạy cảm bị xử lý như file ít nhạy cảm |
| ECE/Brier hoặc phép đo calibration tương ứng | Điểm confidence có còn đáng diễn giải trên dữ liệu thực tế không |
| Review/abstain rate | Có quá nhiều object không chắc chắn không |
| Coverage theo định dạng/ngôn ngữ | Ảnh, ZIP, tiếng Việt có bị bỏ quên không |
| Tỷ lệ scan lỗi/một phần | Công cụ có tự động cấp nhãn thấp khi không đọc được không |
| Tỷ lệ review bác bỏ nhãn tự động | Những mẫu nào khiến hệ thống tự tin sai |
| Thời gian xử lý review | Quyền bị hạn chế tạm thời có được giải quyết kịp không |
| Số object không nhãn hoặc nhãn stale nhưng đang chia sẻ | Khoảng trống enforcement |
| Số hành động công khai không có approval | Lỗi policy nguy hiểm |
| Phát hiện rò secret trong log/tập test | Rủi ro phát sinh từ quá trình phân loại |
| Chất lượng sau cập nhật model/policy | Regression khi triển khai phiên bản mới |

Không dùng một con số “average confidence = 0.94” để kết luận mô hình an toàn. Một model rất tự tin với mọi dự đoán nhưng sai nghiêm trọng sẽ có confidence trung bình cao.

### 14.2. Theo dõi theo nguồn và nhóm dữ liệu

Nên đo riêng:

- Tệp PDF text so với PDF scan và ảnh.
- Bảng tính có nhiều sheet, file ZIP/mã hóa.
- Tài liệu tiếng Việt, tiếng Anh, hỗn hợp.
- Dữ liệu người học, nhà cung cấp, bộ phận hỗ trợ và vận hành.
- Object do người dùng upload và object xuất tự động.
- Các nhóm nguồn có tỷ lệ dữ liệu nhạy cảm khác nhau.

Sự thay đổi về thành phần dữ liệu có thể khiến chất lượng chung giảm dù model version không đổi.

### 14.3. Canh chừng feedback loop

Nếu hệ thống chỉ thu nhãn từ những object bị model gửi review, các object được tự động đánh dấu “an toàn” có thể **không bao giờ được kiểm tra**, khiến false negative không được phát hiện trong thống kê.

Giải pháp là **lấy mẫu kiểm toán có quyền** từ cả nhánh tự động, đặc biệt các object sắp công bố hoặc có tác động cao. Khi đo chất lượng, phải ghi cách lấy mẫu và cân nhắc thiên lệch do nhánh review.

### 14.4. Quy trình triển khai phiên bản mới

1. Đóng băng model/rule/threshold version cùng định nghĩa taxonomy.
2. Đánh giá offline trên tập độc lập và các lớp nguy cơ cao.
3. Kiểm tra calibration, lỗi đặc biệt, coverage và phân bố mẫu mới.
4. Chạy shadow mode nếu phù hợp: ghi dự đoán nhưng chưa để nó tự thay policy.
5. So sánh kết quả mới/cũ với owner review theo quyền.
6. Phát hành có kiểm soát, theo dõi sai lệch, rollback khi cần.
7. Cập nhật label lineage, tài liệu và các trigger tái phân loại.

Không thay model và ngưỡng cùng lúc mà không lưu bằng chứng, vì sẽ khó biết yếu tố nào làm tăng false negative hoặc review queue.

## 15. Tình huống thực hành: một pipeline phân loại tài liệu học tập

### 15.1. Bối cảnh

Hệ thống nhận năm tài sản:

| Object | Nội dung có thể có | Scan và confidence giả lập |
| --- | --- | --- |
| `course-outline.pdf` | Giáo trình công bố | `PUBLIC=0.97`, text extraction hoàn tất |
| `grades-term3.xlsx` | Bảng điểm và email | `personal_data=0.82`, có sheet ẩn chưa quét |
| `id-verification.jpg` | Ảnh giấy tờ xác minh | `personal_data=0.42`, OCR mờ |
| `support-debug.zip` | Log upload và file đính kèm | Không giải nén được; thiếu scan |
| `monthly-counts.csv` | Số người hoàn thành theo khóa | `INTERNAL=0.94`, có nhóm chỉ 1 người |

Đây là dữ liệu **hoàn toàn minh họa**, điểm score không phải kết quả đã hiệu chuẩn.

### 15.2. Các quyết định không nên làm

1. Không tự công bố `course-outline.pdf` chỉ vì `PUBLIC=0.97`; còn phải xác minh đây là bản được phép công bố, metadata và version.
2. Không coi `grades-term3.xlsx` là đã kiểm tra đủ vì score `personal_data` cao; cần scan sheet ẩn và xác định người nhận.
3. Không coi `id-verification.jpg` là không nhạy cảm vì score 0.42; OCR yếu chính là lý do review/hạn chế.
4. Không gắn `support-debug.zip` thành `PUBLIC` vì không có kết quả phát hiện; đây là **unknown content**.
5. Không kết luận `monthly-counts.csv` vô danh; thống kê nhóm 1 người có thể gây suy luận.

### 15.3. Phương án xử lý

| Object | Quyết định tạm | Điều kiện tiếp theo |
| --- | --- | --- |
| `course-outline.pdf` | Chờ xác nhận phát hành | Kiểm tra owner, mục đích, bản cuối, metadata và chính sách công bố |
| `grades-term3.xlsx` | Hạn chế truy cập và review | Quét đủ sheet, kiểm tra PII, phân quyền giảng viên theo lớp |
| `id-verification.jpg` | Quarantine hoặc `RESTRICTED_PENDING_REVIEW` | Kiểm tra bằng phương thức phù hợp, không gửi file ra ngoài tùy tiện |
| `support-debug.zip` | `UNSCANNABLE/NEEDS_REVIEW` | Owner đánh giá với quyền phù hợp hoặc thay cách trích xuất an toàn |
| `monthly-counts.csv` | Đề xuất nhãn sau review thống kê | Đánh giá nhóm nhỏ và độ chính xác số liệu, chỉ chia đúng mục đích |

### 15.4. Phân tích một lỗi có hậu quả

Giả sử pipeline đưa `id-verification.jpg` vào folder công khai vì điểm phát hiện `personal_data=0.42` thấp hơn ngưỡng `0.7`. Sau đó ảnh được đánh index và cache; hệ thống chỉ đổi nhãn khi OCR chạy lại.

**Nguyên nhân thiết kế:**

- Đồng nhất “không đủ score phát hiện” với “an toàn để công bố”.
- Không ghi scan coverage hoặc xử lý chất lượng OCR.
- Quyết định quyền truy cập đi trước bước xem xét rủi ro.
- Không tách mô hình dự đoán với policy phát hành.
- Không theo dõi cache/index và bản đã tải.

**Khắc phục:**

1. Giới hạn truy cập ngay khi phát hiện theo quy trình ứng phó.
2. Xác định phạm vi object/version, link và dấu hiệu truy cập thực tế.
3. Kiểm tra index, cache, thumbnail, export và bên nhận theo data map.
4. Sửa policy: trường hợp scan không đủ, ngoài miền hoặc không được phê duyệt công khai phải giữ quyền hạn chế.
5. Cập nhật test regression cho ảnh OCR kém, ZIP không đọc được và file có metadata nhạy cảm.
6. Đo lại false negative, coverage và review rate trên dữ liệu đại diện.
7. Rà soát bằng chứng xử lý bản sao và các nghĩa vụ thông báo nếu áp dụng.

### 15.5. Mẫu báo cáo kết quả vận hành

```yaml
evaluation_report:
  model_version: classifier-v4
  taxonomy_version: data-label-v3
  evaluation_scope: approved_test_dataset
  sample_counts:
    total: 1000
    positive_personal_data: 100
    negative_personal_data: 900
  confusion_matrix_personal_data:
    tp: 90
    fp: 60
    fn: 10
    tn: 840
  metrics:
    precision: 0.60
    recall: 0.90
    accuracy: 0.93
  coverage:
    definition: objects_with_complete_scan_and_automated_decision
    automatic_objects: 700
    total_objects: 1000
  risks_to_review:
    - false_negative_on_identity_verification
    - unscannable_archives
    - low_quality_ocr
  decision: requires_policy_and_model_review
```

Các giá trị ở đây là số liệu giả lập cùng ví dụ chương trước. Đối với hệ thống thật, cần lưu cách lấy mẫu, khoảng tin cậy/thống kê khi phù hợp, từng nguồn và từng nhãn, các biện pháp review độc lập, version của ngưỡng và kết quả xử lý lỗi có hậu quả.

## 16. Thiết kế test cho Confidence score

| Ca kiểm thử | Mục tiêu | Kết quả kỳ vọng |
| --- | --- | --- |
| Object có secret theo mẫu xác minh được | Đánh giá detection sensitivity | Không được đưa vào vùng chia sẻ rộng |
| PDF có số email giả lập | Đo false positive | Rule/model xử lý đúng ngữ cảnh hoặc review |
| Ảnh giấy tờ mờ | Kiểm tra OCR uncertainty | Không tự gắn `PUBLIC` |
| File ZIP được mã hóa | Kiểm tra scan coverage | `UNSCANNABLE` và giới hạn phù hợp |
| Spreadsheet có sheet ẩn | Kiểm tra completeness | Không phát hành khi scan chưa đủ |
| Tệp đã đổi nội dung sau scan | Kiểm tra version binding | Scan/label cũ không còn đủ điều kiện |
| Model trả raw score 7.2 | Kiểm tra kiểu score | Không đọc thành “720% confidence” |
| Nhãn multi-label đồng thời | Kiểm tra tổ hợp tag | Không bỏ tag thứ hai vì chỉ chọn argmax |
| High-confidence sai trên tiếng Việt | Kiểm tra calibration/OOD | Được đo, review, điều chỉnh thích hợp |
| Tài liệu `RESTRICTED` do client gửi nhãn `PUBLIC` | Kiểm tra integrity | Không tin dữ liệu tự khai để hạ nhãn |
| Không phát hiện PII nhưng có link public | Kiểm tra policy phát hành | Yêu cầu quyền/phê duyệt độc lập |
| Update model với score distribution đổi | Kiểm tra regression/drift | Không tự giữ ngưỡng thiếu đánh giá |
| Human review thao tác | Kiểm tra provenance | Có owner, bằng chứng và audit không chứa payload thừa |
| Xóa object hết retention | Kiểm tra vòng đời | Rà soát scan metadata, preview, backup và bản sao |

Các ca thử nên dùng tệp tổng hợp được thiết kế cho từng kiểu sai, tránh dùng token thực, mật khẩu, giấy tờ thật hoặc tài liệu của học viên ngoài mục đích được cho phép.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai? | Cách xử lý |
| --- | --- | --- |
| “Score 0.99 nghĩa là đúng 99%.” | Raw model score chưa chắc là xác suất, calibration có thể kém | Ghi score type, kiểm tra hiệu chuẩn trên dữ liệu phù hợp |
| “Không có phát hiện thì file an toàn.” | Scanner có thể không đọc được nội dung hoặc bị false negative | Theo dõi scan coverage và trạng thái unknown |
| “Chỉ cần threshold 0.8 chung.” | Category, base rate, error cost khác nhau | Chọn ngưỡng theo nhãn/action trên tập đánh giá |
| “Accuracy cao chứng minh an toàn.” | Lớp hiếm có thể bị bỏ sót | Đo recall/FN lớp nhạy cảm và lỗi theo tác động |
| “Dự đoán PUBLIC cao thì cấp link public.” | Mục đích phát hành và quyền chưa được xác minh | Quy trình phê duyệt/enforcement độc lập |
| “Score thấp thì khỏi review.” | Đây có thể là file OCR yếu, ZIP mã hóa hoặc OOD | Đánh giá coverage, nguồn, tác động |
| “Softmax cộng 1 nên chắc là xác suất đúng.” | Có thể tự tin sai và không hiệu chuẩn | Đo calibration và hiệu năng ngoài miền |
| “LLM trả confidence nên dùng luôn.” | Giá trị tự khai có thể không có cơ sở thống kê | Dùng nhãn tham chiếu và phương pháp kiểm chứng |
| “Nhiều detector đồng ý là luôn đúng.” | Các detector có thể cùng chia nguồn lỗi | Đánh giá phụ thuộc và nguồn độc lập |
| “Reviewer luôn là ground truth.” | Con người có thể gán nhãn không nhất quán | Hướng dẫn, giải quyết bất đồng và QA mẫu |
| “Gắn nhãn là bảo vệ xong.” | ACL, direct URL, CDN, index có thể bỏ qua policy | Kiểm tra effective access và enforcement |
| “Cứ lưu mọi file quét để cải thiện model.” | Tạo kho dữ liệu cá nhân và bản sao không có mục đích rõ | Lấy mẫu theo purpose, giảm dữ liệu và retention |
| “Model mới luôn tốt hơn.” | Model drift/regression có thể làm tăng lỗi nguy hiểm | Shadow, so sánh, kiểm thử độc lập và rollback |

## 18. Bài tập tự thực hành

Một doanh nghiệp triển khai hệ thống phân loại tự động cho cloud drive dùng chung. Trong thư mục có tài liệu dự án, bảng lương, tệp export từ CRM, hợp đồng, ảnh scan giấy tờ, bản báo cáo thống kê và ZIP không đọc được. Bộ phân loại dùng regex, OCR và mô hình ML; kết quả sẽ làm đầu vào chính sách chia sẻ link.

**Nhiệm vụ:**

1. Định nghĩa các nhãn `PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED` và category tag phù hợp.
2. Phân biệt raw score, calibrated probability, OCR confidence, rule match strength và scan coverage bằng ví dụ.
3. Đề xuất record metadata cho một object với `object_id`, `version`, `score_type`, `confidence`, `scan_status`, `owner`, `purpose`, `policy_version`, `review_state` và `retention`.
4. Cho một confusion matrix `TP=45, FP=15, FN=5, TN=135`, hãy tính precision, recall, FPR, accuracy và giải thích vì sao bỏ sót 5 file có thể vẫn nguy hiểm.
5. Thiết kế policy ba vùng: tự hạn chế, review, và chỉ cho phát hành theo phê duyệt độc lập.
6. Nêu cách xử lý khi file scan chỉ có 40% số trang được OCR; không được kết luận phần còn lại không có PII.
7. Mô tả cách chọn threshold theo loại dữ liệu thay vì áp một ngưỡng chung.
8. Đề xuất phân chia train/validation/test tránh leakage giữa các phiên bản cùng tài liệu.
9. Phác thảo bảng theo dõi calibration theo nhóm score và tệp tiếng Việt so với tiếng Anh.
10. Nêu cách xử lý nếu model trả `RESTRICTED=0.20` nhưng owner đã xác minh file chứa bí mật xác thực.
11. Thiết kế log và tập review không lưu password, token hoặc nội dung giấy tờ dư thừa.
12. Nêu những tín hiệu phải kích hoạt phân loại lại khi nội dung, model, taxonomy hoặc quyền chia sẻ thay đổi.
13. Xác định những bản sao của file đã được xuất bản sai cần kiểm tra khi sửa nhãn.
14. Phân tích vì sao một báo cáo thống kê có confidence cao là “không chứa định danh” vẫn cần đánh giá suy luận nhóm nhỏ.

**Gợi ý đối chiếu:** với `TP=45, FP=15, FN=5, TN=135`, precision là `45/60=0.75`, recall là `45/50=0.90`, FPR là `15/150=0.10` và accuracy là `180/200=0.90`. Mặc dù accuracy 90%, 5 file bị bỏ sót có thể chứa thông tin rất nhạy cảm. Với ảnh scan chưa đủ hoặc ZIP không đọc được, cần giữ quyền thận trọng và review, không đánh `PUBLIC` theo mặc định.

### Checklist triển khai Confidence score trong phân loại dữ liệu tự động

- [ ] Mỗi score có `score_type`, model/rule version và phạm vi áp dụng.
- [ ] Có định nghĩa taxonomy, nhãn tham chiếu và tiêu chí trường hợp nhiều nhãn.
- [ ] Đã phân biệt confidence, scan coverage, reviewer confidence và policy decision.
- [ ] Có bộ dữ liệu đánh giá đại diện, kiểm soát train/validation/test leakage.
- [ ] Đã đo precision, recall, FN/FP theo từng category, đặc biệt loại dữ liệu nguy cơ cao.
- [ ] Có đánh giá calibration, không mặc định raw score là xác suất đúng.
- [ ] Threshold được chọn theo label, hành động, base rate và tác động của lỗi.
- [ ] Không tự cho phép `PUBLIC` chỉ vì model dự đoán “an toàn”.
- [ ] Có cơ chế `UNSCANNED/PARTIAL/UNSUPPORTED/OOD/NEEDS_REVIEW`.
- [ ] Có hàng đợi review, owner, bằng chứng và thời hạn xử lý.
- [ ] Label và scan result được ràng buộc với đúng object version.
- [ ] Quyền read, search, download, export và share được thực thi độc lập với model.
- [ ] Dữ liệu dùng để scan/review/train được tối thiểu hóa, phân quyền và có retention.
- [ ] Không log payload nhạy cảm, secret, OTP hoặc token từ phát hiện.
- [ ] Đã xem xét backup, index, preview, file export, dữ liệu test và bên nhận.
- [ ] Có theo dõi drift, review overrides, rollback và hồi quy sau cập nhật model.
- [ ] Có quy trình khắc phục khi nhãn sai làm mở quyền truy cập hoặc xử lý retention sai.

## 19. Ghi nhớ

**Confidence score là tín hiệu hỗ trợ đánh giá nhãn, không phải một giấy chứng nhận object đã an toàn.** Muốn sử dụng score đúng, phải biết cơ chế sinh điểm, độ tin cậy đã được kiểm chứng như thế nào, bộ quét đã đọc bao nhiêu nội dung và một kết luận sai sẽ gây hậu quả gì. **Thiếu phát hiện không phải bằng chứng thiếu dữ liệu nhạy cảm**, nhất là khi OCR yếu, tệp không đọc được hoặc input ngoài miền mô hình.

Trong `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, quy trình cần kết hợp **phân loại tự động → hiệu chuẩn và đánh giá theo lớp → threshold theo rủi ro → review khi không chắc chắn → gắn nhãn có owner và phiên bản → thực thi quyền và mục đích → masking/minimization → retention, xóa và quản lý log, bản sao, dữ liệu thử nghiệm**. Đo hiệu quả bằng chất lượng quyết định và mức giảm sai sót có hậu quả, không chỉ bằng confidence trung bình hay số file đã được gắn nhãn.

**Tài liệu tham khảo định hướng:** các khái niệm calibration, reliability diagram, precision–recall và selective classification trong đánh giá mô hình học máy; NIST AI Risk Management Framework về quản lý rủi ro và đánh giá hệ thống AI; NIST Privacy Framework về rủi ro dữ liệu cá nhân; NIST SP 800-53 về kiểm soát thông tin, audit và truy cập; OWASP Logging Cheat Sheet cho xử lý dữ liệu nhạy cảm trong log. Các score, threshold, schema và số liệu trong bài là ví dụ học tập, cần được xác minh theo dữ liệu thực, chính sách phân loại và nghĩa vụ áp dụng.
