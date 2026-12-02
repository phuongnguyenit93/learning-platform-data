# Model drift trong hệ thống phân loại dữ liệu tự động

**Model drift** là tình trạng hiệu quả hoặc tính phù hợp của mô hình máy học thay đổi theo thời gian do dữ liệu đầu vào, mối quan hệ giữa đặc trưng và nhãn, cách gán nhãn chuẩn, chính sách phân loại hoặc môi trường triển khai thay đổi. Trong **phân loại dữ liệu tự động**, drift có thể làm hệ thống bỏ sót dữ liệu liên hệ, giấy tờ định danh hoặc bí mật truy cập, dẫn đến việc một tài sản nhạy cảm nhận nhãn bảo vệ quá thấp.

Ví dụ, bộ phân loại ban đầu được đánh giá tốt trên PDF có lớp văn bản, DOCX và nội dung ticket. Một bản cập nhật ứng dụng cho phép khách hàng gửi ảnh chụp màn hình chứa email và mã xác thực. Nếu pipeline không trích xuất chữ từ ảnh nhưng vẫn kết luận “không có dữ liệu nhạy cảm”, tỷ lệ file bị gắn INTERNAL có thể tăng, trong khi nhiều tài liệu lẽ ra cần bảo vệ chặt hơn. Điều này cần được điều tra; **phân bố nhãn thay đổi đơn lẻ chưa chứng minh mô hình sai**.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, phát hiện và xử lý drift phải liên kết với **kiểm kê dữ liệu, phân loại nhạy cảm, mục đích sử dụng và phạm vi chia sẻ**. Việc giám sát, đánh giá, huấn luyện lại và rollback cũng phải tuân thủ tối thiểu hóa, masking khi phù hợp, quản trị retention/xóa, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. Model drift ảnh hưởng gì đến data classification?

Một mô hình có thể đề xuất **data category** như CONTACT_DATA, IDENTITY_DATA, AUTH_SECRET, FREE_TEXT hoặc **sensitivity level** như PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED. Đây là hai nhiệm vụ liên quan nhưng khác nhau: nhận ra email không tự xác định mức bảo vệ cuối cùng của tài liệu, và dự đoán đúng CONFIDENTIAL không bảo đảm đã phát hiện một token bí mật cần xử lý riêng.

| Kết quả | Ví dụ | Hậu quả cần xem xét |
| --- | --- | --- |
| **Đúng nhãn** | Ticket có email được đánh CONFIDENTIAL theo chính sách | Hệ thống nhận đầu vào hợp lý để áp dụng quyền và chia sẻ. |
| **Under-classification** | Tệp chứa access token bị gắn INTERNAL | Có thể lọt vào kho chia sẻ hoặc bản xuất không đủ bảo vệ. |
| **Over-classification** | FAQ đã công khai bị gắn RESTRICTED | Gây cản trở nghiệp vụ, tăng thời gian kiểm tra thủ công. |
| **Category miss** | Phân loại CONFIDENTIAL nhưng bỏ sót AUTH_SECRET | Không kích hoạt kiểm soát đặc thù cho bí mật xác thực. |
| **Kết quả chưa đủ cơ sở** | PDF scan không đọc được nhưng bị đánh PUBLIC | Độ bao phủ thấp bị hiểu sai thành dữ liệu không nhạy cảm. |

**Chi phí của các lỗi không giống nhau.** Trong một số tình huống, bỏ lọt tài liệu RESTRICTED nguy hiểm hơn gán nhãn quá cao một tài liệu INTERNAL; nhưng false positive kéo dài cũng có thể làm quá tải reviewer và khiến kiểm soát bị bỏ qua. Bộ chỉ số cần phản ánh tác động thực tế, không chỉ một điểm accuracy tổng thể.

## 2. Phân biệt data drift, concept drift và các thay đổi khác

Không phải mọi tín hiệu lạ đều là vấn đề cần retrain. Các hiện tượng có nguyên nhân và cách khắc phục khác nhau.

| Khái niệm | Định nghĩa trong ngữ cảnh phân loại | Ví dụ | Hướng kiểm tra |
| --- | --- | --- | --- |
| **Data drift / covariate shift** | Phân bố đặc trưng đầu vào thay đổi | Tăng ảnh scan, văn bản không dấu, hội thoại ngắn | Đo nguồn, định dạng, parser coverage và chất lượng theo phân khúc. |
| **Concept drift** | Mối liên hệ giữa nội dung/ngữ cảnh và nhãn đúng thay đổi | Một trường mã trước đây ít nhạy cảm trở thành khóa liên kết tới hồ sơ cá nhân | Cập nhật định nghĩa, nhãn chuẩn và đánh giá model. |
| **Label-prior shift** | Tỷ lệ các nhãn thật trong dữ liệu thay đổi | Bổ sung kho tài liệu định danh khiến RESTRICTED thực tế tăng | Kiểm tra nguồn và tần suất nhãn chuẩn, không mặc định model lỗi. |
| **Annotation drift** | Người gán nhãn dần hiểu hoặc áp dụng guideline khác | Reviewer mới đánh mọi email là RESTRICTED còn người cũ đánh CONFIDENTIAL | Phân xử, thống nhất guideline và đo độ đồng thuận. |
| **Taxonomy/policy drift** | Bộ mã nhãn hoặc quy tắc xử lý thay đổi | Thêm RESTRICTED, thay tiêu chí downgrade hoặc export | Version vocabulary, policy và assignment; migration có kiểm soát. |
| **Pipeline/serving drift** | Parser, OCR, tokenizer, mapping trường hoặc config thay đổi | Deploy vô tình tắt OCR, đổi tokenizer hoặc model file | So sánh artifact, schema, cấu hình và kết quả kiểm thử. |

**Data drift chưa chắc làm model suy giảm**, và model có thể suy giảm ở một nhóm tài liệu hiếm dù số liệu phân bố toàn hệ thống ít thay đổi. Cần phân biệt tín hiệu cảnh báo với **bằng chứng chất lượng giảm từ tập có nhãn chuẩn**.

## 3. Xác định đơn vị giám sát và phân khúc rủi ro

Chỉ theo dõi độ chính xác trên toàn bộ dữ liệu có thể che giấu vấn đề nghiêm trọng ở một nhóm nhỏ. Nên phân chia monitoring theo các chiều sau:

- **Nguồn dữ liệu:** ticket, email, cloud drive, object storage, CI/CD, log, file upload, data warehouse.
- **Loại file:** TXT, DOCX, PDF có text, PDF scan, PNG/JPEG, CSV/JSON, ZIP, transcript.
- **Ngôn ngữ:** tiếng Việt có dấu, không dấu, tiếng Anh, nội dung pha trộn.
- **Category:** CONTACT_DATA, IDENTITY_DATA, AUTH_SECRET, FINANCIAL_DATA, FREE_TEXT.
- **Sensitivity:** PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED theo vocabulary đã duyệt.
- **Kết quả xử lý nội dung:** FULLY_PARSED, PARTIAL, UNREADABLE, UNSUPPORTED, ACCESS_DENIED.
- **Phiên bản:** model, parser, OCR, detector, threshold, guideline, vocabulary, handling policy.
- **Ngữ cảnh:** nghiệp vụ nguồn, mục đích, môi trường, đường xuất và người nhận.

Ví dụ, một model vẫn dự đoán tốt trên PDF text nhưng suy giảm rõ với ảnh chụp hóa đơn. Nếu ảnh chỉ chiếm tỷ trọng nhỏ, điểm trung bình có thể gần như không đổi. Nhóm AUTH_SECRET cũng thường hiếm, nên metric tổng thể không đủ đại diện cho rủi ro bỏ lọt.

### Coverage là điều kiện trước khi nói về accuracy

Phải tách tài liệu **được phát hiện**, **được đọc toàn bộ nội dung**, **được đọc một phần**, **không đọc được** và **đã có review ground truth**. Tài liệu chỉ được đọc metadata hoặc file ZIP bị giới hạn độ sâu không thể được báo cáo như đã quét đầy đủ. Trạng thái không đọc được phải đi qua quy trình PENDING_REVIEW hoặc cơ chế bảo vệ phù hợp, **không mặc định PUBLIC**.

## 4. Thiết lập baseline có khả năng so sánh

Baseline là mốc đánh giá được thiết kế cho **một phạm vi nguồn, giai đoạn và tập phiên bản cụ thể**. Không thể so sánh hai kỳ nếu kỳ sau thêm repository, chuyển sang OCR mới hoặc đổi định nghĩa nhãn mà không ghi nhận.

| Thành phần baseline | Nội dung cần lưu | Mục đích |
| --- | --- | --- |
| **Nguồn và khoảng thời gian** | Repository, environment, kỳ đánh giá, phạm vi được phép | Phân biệt thay đổi nguồn và thay đổi chất lượng. |
| **Data profile** | Tỷ lệ định dạng, ngôn ngữ, độ dài, trạng thái parse/OCR | Theo dõi phân bố đầu vào. |
| **Ground truth** | Bộ mẫu có nhãn do reviewer xác nhận theo guideline | Đo quality thay vì chỉ dự đoán. |
| **Phân bố nhãn** | Nhãn thực và nhãn dự đoán theo category/source | Điều tra thay đổi tần suất và nhầm lẫn. |
| **Phiên bản** | Model, parser, detector, rule, threshold, vocabulary, policy | Tái hiện điều kiện đánh giá. |
| **Metric definition** | Cách lấy mẫu, loại trừ, macro/micro và quy tắc gộp | Đối chiếu hai kỳ theo cùng cách tính. |
| **Chủ sở hữu và ngưỡng** | Người phụ trách, chính sách cảnh báo, release gate | Có hành động khi chất lượng lệch. |

Nên giữ một tập kiểm thử có **dữ liệu giả hoặc mẫu thật được phê duyệt** để bao phủ các trường hợp khó: token giả có marker, ảnh scan, file đa ngôn ngữ, chuỗi email biến thể, tài liệu vừa có thông tin công khai vừa có đoạn nhạy cảm, nhóm thống kê nhỏ và tài liệu có cấu trúc lồng nhau.

## 5. Đo hiệu quả phân loại bằng metric phù hợp

| Chỉ số | Điều đo được | Lưu ý triển khai |
| --- | --- | --- |
| **Precision** | Trong các dự đoán dương tính, bao nhiêu trường hợp thực sự đúng? | Precision thấp tăng false positive và chi phí review. |
| **Recall** | Trong các trường hợp thật sự dương tính, phát hiện được bao nhiêu? | Recall thấp với RESTRICTED/AUTH_SECRET có thể gây rò rỉ. |
| **F1** | Kết hợp precision và recall | Không phản ánh đầy đủ chi phí bảo mật của lỗi. |
| **False negative rate (FNR)** | Tỷ lệ mẫu dương tính thật bị bỏ sót | Cần theo dõi theo category nhạy cảm và từng nguồn. |
| **Confusion matrix** | Mô hình nhầm nhãn nào sang nhãn nào? | Tập trung các lỗi RESTRICTED → INTERNAL/PUBLIC. |
| **Calibration** | Confidence có phù hợp với tần suất dự đoán đúng? | Score 0,9 không tự chứng minh xác suất đúng 90%. |
| **Abstention/review rate** | Bao nhiêu tài liệu chưa đủ cơ sở tự gán nhãn? | Cần đo cả backlog và khả năng xử lý review. |
| **Coverage** | Bao nhiêu dữ liệu được parser và model xử lý đủ? | Không trộn UNREADABLE vào nhóm không có PII. |
| **Reviewer override rate** | Bao nhiêu nhãn máy bị sửa khi review? | Cần so sánh cách lấy mẫu/guideline ổn định. |

Với một category nhị phân:

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
F1        = 2 * Precision * Recall / (Precision + Recall)
FNR       = FN / (TP + FN)

TP = dự đoán có và thực tế có
FP = dự đoán có nhưng thực tế không
FN = dự đoán không có nhưng thực tế có
TN = dự đoán không có và thực tế không
~~~

Ví dụ có 10.000 file nhưng chỉ 50 file chứa AUTH_SECRET. Mô hình luôn dự đoán “không có” đạt **accuracy 99,5%** nhưng **recall AUTH_SECRET bằng 0**. Kết quả này không thích hợp để bảo đảm chống bỏ lọt bí mật.

Đối với **multiclass sensitivity**, phải xem confusion matrix và mức hạ nhãn; đối với **multilabel category**, tính precision/recall theo từng category. Macro average giúp thấy nhóm hiếm rõ hơn, còn micro average có thể bị chi phối bởi nhóm phổ biến. Không dùng một số F1 duy nhất thay cho đánh giá rủi ro.

## 6. Phát hiện tín hiệu khi ground truth chưa đến kịp

Trong production, reviewer thường chỉ gán nhãn một phần và có độ trễ. Khi chưa có đủ nhãn chuẩn, có thể dùng các tín hiệu giám sát sớm:

| Tín hiệu | Ví dụ | Diễn giải thận trọng |
| --- | --- | --- |
| **Định dạng/ngôn ngữ thay đổi** | Tỷ trọng ảnh scan tăng nhanh | Cần xem lại OCR và bộ mẫu đánh giá. |
| **Parse coverage giảm** | Nhiều file PARTIAL/UNREADABLE | Pipeline chưa kiểm tra đủ, chưa kết luận model sai. |
| **Phân bố dự đoán đổi** | INTERNAL tăng, RESTRICTED giảm | Có thể do nguồn thật thay đổi hoặc lỗi model/policy. |
| **Confidence shift** | Nhiều mẫu gần threshold | Tăng review hoặc kiểm tra calibration theo chính sách. |
| **Model–rule disagreement** | Detector có tín hiệu AUTH_SECRET nhưng model trả INTERNAL | Có thể là lỗi model, lỗi rule hoặc khác biệt định nghĩa. |
| **Reviewer override tăng** | Nhiều nhãn bị chỉnh lên CONFIDENTIAL | Cần so sánh cùng phương pháp chọn mẫu. |
| **Nguồn mới xuất hiện** | Kết nối drive chưa từng có trong train | Kiểm tra quyền, ngôn ngữ, định dạng, mục đích. |
| **Sai lệch thời gian xử lý** | Tăng timeout, nhiều request bị cắt nội dung | Có thể dẫn tới lỗi phân loại do thiếu feature. |

Có thể dùng **Population Stability Index**, khoảng cách Jensen–Shannon hoặc kiểm định phân phối trên một số đặc trưng đầu vào. Tuy nhiên kết quả phụ thuộc cách chia nhóm, kích thước mẫu và baseline. **Không có ngưỡng PSI, confidence hoặc tỷ lệ override mặc định phù hợp mọi hệ thống.**

Drift signal là **lý do để điều tra**, không phải căn cứ tự động retrain hoặc công bố tài liệu nhạy cảm.

## 7. Chính sách cảnh báo và phản ứng theo mức rủi ro

Nên tách **ngưỡng cảnh báo** khỏi **ngưỡng kích hoạt hành động bảo vệ**.

| Mức phản ứng minh họa | Điều kiện | Cách xử lý |
| --- | --- | --- |
| **Quan sát** | Tỷ lệ một loại tài liệu mới tăng, chưa có bằng chứng lỗi | Lấy mẫu và đánh giá độ bao phủ. |
| **Điều tra** | Reviewer sửa nhiều nhãn thuộc một category | Kiểm tra baseline, guideline, parser, model. |
| **Giới hạn auto-classification** | Nhiều file không đọc được hoặc có under-classification đáng kể | Đưa nhóm bị ảnh hưởng vào PENDING_REVIEW, hạn chế export. |
| **Xử lý sự cố** | Có bằng chứng token production bị gắn nhãn thấp và đã chia sẻ | Chặn đường phát sinh, xử lý bí mật, kiểm tra bản sao và người nhận. |

Các ngưỡng phải do nhóm có thẩm quyền **đo thử, phê duyệt và ghi thành policy**. Cần xác định người nhận cảnh báo, thời gian phản hồi, quyền tạm dừng tính năng và điều kiện đóng sự cố.

Điều chỉnh threshold để tăng recall có thể làm tăng false positive và backlog review. Phải đánh giá cả hai chiều; không được tự động hạ tiêu chuẩn review khi hàng đợi quá tải.

## 8. Kiến trúc giám sát không phụ thuộc hoàn toàn vào model

~~~mermaid
flowchart TD
    A["Nguồn dữ liệu được duyệt"] --> B["Parser / OCR / detector có version"]
    B --> C["Classifier đã phê duyệt"]
    C --> D["Đề xuất nhãn + confidence + coverage"]
    D --> E["Policy gate"]
    E -->|Đủ điều kiện| F["Áp dụng nhãn và quyền theo policy"]
    E -->|Chưa rõ / không đọc được| G["PENDING_REVIEW + bảo vệ thận trọng"]
    G --> H["Reviewer có thẩm quyền"]
    H --> I["Ground truth và assignment revision"]
    I --> J["Drift monitor / evaluation"]
    B --> K["Metric tổng hợp không chứa payload"]
    C --> K
    K --> J
    J --> L{"Chất lượng giảm hoặc rủi ro cao?"}
    L -->|Có| M["Điều tra, siết auto-approval, sửa pipeline/retrain"]
    M --> N["Benchmark, canary, approval, rollback plan"]
    N --> C
    L -->|Không| O["Giám sát định kỳ"]
~~~

**Policy gate phải kiểm tra nguồn đáng tin cậy**, gồm quyền actor, mục đích, phạm vi trường/bản ghi, recipient, trạng thái nhãn, phiên bản policy và rủi ro hiện tại. Nhãn mà client tự gửi hoặc model tự dự đoán không đủ để cho phép export.

Khi có tín hiệu chắc chắn về bí mật truy cập, một bộ rule hoặc biện pháp phát hiện bổ sung có thể yêu cầu **chặn chia sẻ và chuyển review** dù model vẫn trả INTERNAL. Tuy nhiên một tín hiệu của detector cần được xác minh phù hợp; không phải mọi chuỗi giống token đều là bí mật thật.

### Telemetry phải được tối thiểu hóa

Các metric hữu ích thường chỉ cần **mã nguồn logic, định dạng, trạng thái parser, loại finding, nhãn dự đoán, dải confidence, phiên bản model và số lượng**. Không nên ghi toàn bộ ticket, tên khách hàng, chuỗi token hoặc ảnh giấy tờ vào log giám sát.

Khi cần reviewer xem mẫu thật, dữ liệu này phải đi qua vùng đánh giá riêng, có quyền giới hạn, mục đích, retention và lịch sử truy cập. Một nhà cung cấp monitoring/OCR/AI bên ngoài là **người nhận dữ liệu mới** cần được đánh giá trước khi gửi nội dung.

## 9. Lấy mẫu và tạo ground truth đáng tin cậy

Nếu chỉ review file có confidence thấp, có thể không phát hiện model **tự tin sai**. Một mẫu đánh giá tốt cần kết hợp:

1. **Lấy mẫu ngẫu nhiên có phân tầng** theo nguồn, định dạng, kỳ thời gian và nhãn dự đoán.
2. **Oversample nhóm rủi ro cao** như AUTH_SECRET, giấy tờ định danh, file có quyền chia sẻ rộng.
3. **Mẫu định dạng mới** như PDF scan, ảnh, ZIP hoặc văn bản tiếng Việt không dấu.
4. **Mẫu disagreement** giữa model, rule và kết quả reviewer.
5. **Mẫu confidence cao** để kiểm tra lỗi không được model tự nhận ra.
6. **Mẫu không đọc được** để đo coverage, không trộn vào accuracy của classifier.

Phải lưu phương pháp chọn mẫu để diễn giải kết quả. Tỷ lệ sai trong mẫu được chọn chủ yếu vì nghi ngờ **không thể áp thẳng** cho toàn bộ production. Nếu cần ước lượng tỷ lệ lỗi toàn hệ thống, phải thiết kế sampling/weighting phù hợp.

### Quy trình reviewer

- Áp dụng guideline được version hóa, có ví dụ phù hợp và không phù hợp.
- Chỉ cấp quyền nội dung cho reviewer thực sự cần, không chụp/dán dữ liệu nhạy cảm vào ticket chung.
- Có bước phân xử khi hai reviewer không thống nhất; ghi lý do và decision reference.
- Tách lỗi model, lỗi parser, nhãn chuẩn sai và định nghĩa policy mơ hồ.
- Khi taxonomy đổi, xem xét gán lại nhãn trên bộ benchmark trước khi dùng để retrain.

**Ground truth do con người tạo cũng có thể drift**, đặc biệt khi reviewer thay người hoặc tiêu chí nhãn đổi. Theo dõi tỷ lệ bất đồng và các quyết định bị chỉnh sửa là một phần của quản trị chất lượng.

## 10. Điều tra nguyên nhân trước khi sửa mô hình

| Dấu hiệu | Câu hỏi chẩn đoán | Hướng xử lý |
| --- | --- | --- |
| Sai nhiều ở PDF scan | OCR có chạy không, đọc được mấy trang? | Sửa pipeline và kiểm tra parser coverage. |
| Sai sau một release | Tokenizer, mapping cột, config hoặc artifact có đổi không? | So sánh version và rollback cấu hình an toàn. |
| Tăng FALSE NEGATIVE khi gặp tiếng Việt | Tập train và detector có đại diện cho biến thể ngôn ngữ mới? | Bổ sung mẫu hợp lệ, đánh giá retrain. |
| Reviewer bất đồng nhiều | Guideline có thay hoặc thiếu ranh giới nhãn? | Chuẩn hóa và phân xử, cập nhật policy. |
| Điểm confidence lệch thực tế | Tỷ lệ class hoặc đặc trưng thay đổi? | Đánh giá calibration/threshold trên bộ test độc lập. |
| Chỉ fail ở một nguồn | Nguồn mới, ACL, preprocessing hoặc schema khác? | Kiểm tra data map, quyền và đường trích xuất. |
| Nhiều file bị cắt nội dung | Giới hạn độ dài/token/timeout mới? | Sửa giới hạn, chunking và đánh giá theo policy. |
| Có dấu hiệu né detector | Nội dung cố tình viết biến thể hoặc chèn chỉ thị vào tài liệu? | Dùng kiểm soát nhiều lớp, parser an toàn, review và xử lý an ninh. |

**Không retrain trước khi xác định nguyên nhân gốc.** Nếu model được đưa văn bản rỗng vì OCR lỗi, huấn luyện lại model chỉ đọc text không sửa được vấn đề chính.

## 11. Safe fallback khi mô hình chưa đáng tin

| Tình huống | Hành vi an toàn | Không nên làm |
| --- | --- | --- |
| File UNREADABLE/PARTIAL | PENDING_REVIEW; giới hạn chia sẻ cho đến khi xử lý | Coi không có finding là PUBLIC. |
| Confidence sát threshold | Chuyển review hoặc nhãn thận trọng theo policy | Tự chọn mức thấp để giảm backlog. |
| Model version không được registry nhận diện | Chặn thao tác rủi ro cao, sử dụng bản đã duyệt nếu phù hợp | Tin một artifact không rõ nguồn. |
| Drift nghiêm trọng ở một nhóm | Tạm ngừng auto-approval ở nhóm đó, kiểm tra các bản đã xuất | Tiếp tục export vì metric tổng vẫn cao. |
| Consumer không hiểu nhãn RESTRICTED | Cách ly/chặn đường chia sẻ, yêu cầu mapping đã duyệt | Tự hạ xuống INTERNAL hoặc bỏ nhãn. |
| Reviewer quá tải | Ưu tiên mẫu rủi ro và tăng khả năng xử lý có phê duyệt | Bỏ review mặc định cho tài liệu nhạy cảm. |

**Fail-safe không có nghĩa vô điều kiện làm ngừng mọi nghiệp vụ.** Có thể cho phép lưu bản ghi tối thiểu vào vùng cách ly hoặc chờ xử lý có kiểm soát, nhưng không được nới quyền hay bỏ điều kiện bảo vệ cần thiết chỉ để duy trì throughput.

## 12. Ví dụ metadata giám sát bằng YAML

Mẫu sau chỉ minh họa cấu trúc thiết kế; **không phải cấu hình của một sản phẩm**. Threshold và chính sách phải được đo lường, phê duyệt theo môi trường thực.

~~~yaml
classificationMonitor:
  monitorId: support-document-drift
  ownerTeam: data_security
  purpose: CLASSIFICATION_QUALITY_ASSURANCE
  approvedScopeRef: CLASSIFICATION_MONITORING_SCOPE
  sourceRefs:
    - support-attachments
    - support-ticket-text

  versions:
    modelRef: document-classifier@3.2
    parserRef: document-parser@2.4
    ocrRef: approved-ocr@1.6
    detectorRef: data-detectors@5
    vocabularyRef: DATA_LABELS@2.0
    handlingPolicyRef: DATA_HANDLING@4.1
    guidelineRef: LABEL_GUIDELINE@3

  segments:
    - source
    - fileFormat
    - language
    - parserCoverage
    - findingCategory
    - predictedSensitivity

  qualityMetrics:
    - categoryRecall
    - restrictedFalseNegativeRate
    - reviewerOverrideRate
    - highRiskUnderclassification
    - confidenceCalibration
    - unparseableDocumentRate

  baseline:
    evaluationSetRef: APPROVED_EVAL_SET_2026Q4
    samplingPolicyRef: RISK_STRATIFIED_SAMPLING
    baselineMetricsRef: CLASSIFIER_BASELINE_2026Q4

  actions:
    alertThresholdPolicyRef: CLASSIFIER_DRIFT_ALERTS
    releaseGatePolicyRef: CLASSIFIER_RELEASE_GATES
    onUnsupportedFormat: PENDING_REVIEW
    onCriticalUnderclassification: SUSPEND_AUTO_APPROVAL

  privacy:
    telemetryMode: AGGREGATED_METADATA
    prohibitRawPayloadLogging: true
    sampleAccessPolicyRef: CLASSIFICATION_REVIEW_ACCESS
    evaluationRetentionRef: CLASSIFICATION_EVAL_RETENTION
    cleanupPolicyRef: CLASSIFICATION_TEMP_CLEANUP

  reviewTriggers:
    - new_document_format
    - new_data_source
    - vocabulary_change
    - sustained_quality_drop
    - sensitive_data_incident
~~~

Metadata cần liên kết đến artifact registry và bằng chứng thực thi, không chỉ do service tự khai báo đang chạy phiên bản nào. Đặc biệt, **modelVersion, policyVersion, guidelineVersion và assignmentRevision là những loại phiên bản khác nhau**, không nên trộn vào một số duy nhất.

## 13. Mã giả giám sát và phản ứng

~~~text
function monitorClassificationBatch(batchRef, config):
    assert authorizedMonitor(config.approvedScopeRef)

    predictions = getTrustedPredictionMetadata(batchRef)
    coverage = computeParserCoverage(predictions)
    driftSignals = computeAggregatedSignals(
        predictions,
        dimensions = ["source", "format", "label",
                      "confidenceBand", "parseCoverage"]
    )

    reviewed = getApprovedReviewedSample(
        batchRef,
        samplingPolicy = config.baseline.samplingPolicyRef
    )
    quality = compareWithVersionedGroundTruth(
        reviewed, config.versions.guidelineRef
    )

    alert = approvedRiskPolicy.evaluate(
        signals = driftSignals,
        quality = quality,
        coverage = coverage,
        policyRef = config.actions.alertThresholdPolicyRef
    )

    if alert.criticalUnderclassification:
        policyGate.suspendAutoApproval(alert.affectedSegments)
        reviewQueue.enqueueSafeReferences(alert.affectedSegments)
        notifyOwnerWithAggregates(alert)

    if alert.investigationRequired:
        createInvestigation(
            baselineRef = config.baseline.baselineMetricsRef,
            versionRefs = config.versions,
            affectedSegments = alert.affectedSegments
        )

    saveAggregateMetrics(driftSignals, quality, coverage)
    return "MONITORING_COMPLETED"
~~~

Mã giả không xử lý mọi trường hợp production, nhưng minh họa hai nguyên tắc: **drift monitor chỉ tạo tín hiệu/đề xuất có kiểm soát**, còn **policy gate quyết định có được auto-label và chia sẻ hay không**. Không log nội dung tài liệu hoặc token để điều tra, chỉ lưu tham chiếu, số liệu và trạng thái cần thiết.

Một trường hợp khó là model thay đổi nhãn trong lúc job export đang chạy. Với luồng rủi ro cao, cần cơ chế kiểm tra assignment/policy version ở thời điểm xuất, hoặc thao tác nhất quán phù hợp với kiến trúc để không cho phép vượt quyền do trạng thái cũ.

## 14. Khi nào retrain và dữ liệu retrain cần được bảo vệ thế nào?

**Retraining** phù hợp khi có bằng chứng model không còn tổng quát hóa tốt trên dữ liệu mới sau khi đã kiểm tra parser, schema, guideline, threshold và cấu hình. Quy trình:

1. **Xác định mục tiêu:** giảm false negative của nhóm nào, không chỉ tăng accuracy tổng thể.
2. **Xác minh quyền dùng mẫu:** mục đích dùng dữ liệu khách hàng để huấn luyện, người nhận và nghĩa vụ áp dụng đã được đánh giá.
3. **Chọn ít dữ liệu nhất:** giới hạn nguồn, thời gian, trường; ưu tiên dữ liệu giả hoặc tổng hợp khi đủ mục đích.
4. **Chuẩn hóa nhãn:** dùng guideline có version và reviewer phân xử mẫu khó.
5. **Tách train/validation/test:** chống rò rỉ giữa các tập do cùng tài liệu xuất hiện ở nhiều bản sao, file chuyển định dạng hoặc near-duplicate.
6. **Đánh giá theo nhóm nhạy cảm:** AUTH_SECRET/RESTRICTED, file scan, ngôn ngữ mới, nguồn ngoài training domain.
7. **Đánh giá calibration/threshold** trên tập chưa dùng train và phản ánh rủi ro.
8. **Ghi model artifact, parser, detector, nguồn mẫu và kết quả thử nghiệm**; cho người có thẩm quyền phê duyệt.
9. **Canary/shadow evaluation** trong phạm vi được cho phép, dùng metric tối thiểu.
10. **Triển khai có giám sát và phương án rollback** không nới quyền trái phép.

Một tập mẫu review có thể chứa email, địa chỉ, nội dung riêng tư hoặc bí mật truy cập; việc sao chép sang notebook, công cụ gán nhãn, nhà cung cấp AI hay kho training là **các hoạt động xử lý và bản sao mới**. Phải có data map, phân quyền, retention và đường xóa riêng. Không mặc định embedding, vector hay checkpoint đã ẩn danh vì không hiển thị trực tiếp dữ liệu gốc.

## 15. Release, versioning và rollback an toàn

| Artifact | Ví dụ | Lý do phải version |
| --- | --- | --- |
| **Model artifact** | document-classifier@3.2 | Truy vết model thực dự đoán một nhãn. |
| **Parser/OCR** | document-parser@2.4 | Đầu vào thay đổi dù model không đổi. |
| **Threshold/calibration** | classification-thresholds@5 | Cùng model có thể cho kết quả khác khi đổi ngưỡng. |
| **Detector rules** | sensitive-patterns@5 | Phát hiện token và dữ liệu định danh có logic riêng. |
| **Vocabulary** | DATA_LABELS@2.0 | Nhãn và category nào hợp lệ, ý nghĩa ra sao. |
| **Handling policy** | DATA_HANDLING@4.1 | Quyền truy cập, masking, export, chia sẻ. |
| **Assignment revision** | support-attachment revision 7 | Tài sản được gán nhãn gì, ai phê duyệt, hiệu lực khi nào. |
| **Evaluation guideline** | LABEL_GUIDELINE@3 | Ground truth được đánh giá theo quy tắc nào. |

Khi rollout, trước hết cần **nâng khả năng hiểu phiên bản và áp dụng policy của consumer** rồi mới phát rộng đầu ra mới. Kiểm tra event, queue, DLQ, index, cache, file export và các service cũ. Một consumer không hiểu RESTRICTED không được tự chuyển xuống mức thấp.

**Rollback model không phải rollback quyết định bảo vệ.** Nếu model mới hoặc reviewer đã xác định token thật trong một tài liệu, quay về model cũ không được tự hạ nhãn và cho phép export. Có thể rollback code để ổn định pipeline nhưng cần giữ rào chắn policy, danh sách tài sản cần review và kết quả xử lý sự cố.

### Release gate tham khảo

- Có benchmark được phê duyệt gồm nhóm file hiếm và nhạy cảm cao.
- Không xuất hiện regression under-classification vượt ngưỡng policy đã duyệt.
- Parser/OCR coverage đạt mục tiêu theo nguồn và định dạng cần hỗ trợ.
- Consumer và policy gate xử lý unknown label/version an toàn.
- Không có log payload nhạy cảm hoặc copy đánh giá ngoài vùng đã duyệt.
- Canary có metric, quyền rollback và owner theo dõi.
- Có phương án khôi phục service mà không mở lại đường export thiếu an toàn.

## 16. Drift xuyên suốt vòng đời dữ liệu

| Điểm phát sinh | Rủi ro khi drift | Kiểm soát cần thiết |
| --- | --- | --- |
| **Thu thập** | File/upload mới chứa loại dữ liệu chưa có trong tập train | Giới hạn thu thập, kiểm tra schema và định dạng. |
| **Parser/OCR** | Nội dung trong ảnh bị bỏ sót, model nhận text rỗng | Coverage metric, fallback và version pipeline. |
| **Gán nhãn** | Under-classification hoặc confidence sai lệch | Human review, threshold và đánh giá theo category. |
| **API/chia sẻ** | Nhãn quá thấp làm dữ liệu đi tới recipient không phù hợp | Kiểm tra actor, purpose, field scope, policy version. |
| **Log/tracing** | Debug drift vô tình ghi PII/token | Schema allowlist, log metadata và redaction. |
| **Cache/index** | Bản sao vẫn giữ nhãn cũ, tiếp tục trả dữ liệu đã đổi quyền | Propagation, invalidation và đối soát phiên bản. |
| **Queue/DLQ** | Message cũ replay qua worker chưa hiểu policy mới | Kiểm tra version tại consumer, cách ly khi cần. |
| **Train/evaluation** | Mẫu production lan tới notebook, gán nhãn hoặc AI ngoài | Mục đích, quyền, giảm dữ liệu, retention và xóa. |
| **Backup/restore** | Khôi phục dữ liệu hoặc assignment cũ | Đối chiếu policy hiện hành và yêu cầu xóa hợp lệ. |
| **Retention/xóa** | Dataset và checkpoint tồn tại quá lâu | Chính sách vòng đời riêng cho từng loại artifact và bản sao. |

Khi có yêu cầu xóa hoặc mục đích xử lý kết thúc, phải tìm cả tài liệu nguồn, bản xuất, OCR output, sample review, train/eval dataset, cache, log, index, backup và artifact liên quan. Không tuyên bố dữ liệu đã bị xóa khỏi tất cả model và bản sao nếu chưa có cơ chế và bằng chứng xác minh tương ứng.

## 17. Bài tập tình huống: bộ phân loại bỏ lọt ảnh giấy tờ

Một hệ thống hỗ trợ khách hàng có pipeline:

~~~text
support-upload:
  PDF text, PDF scan, PNG, DOCX, ZIP

pipeline hiện tại:
  parser-v1 -> detector-v4 -> classifier-v2.1
  -> tự gán INTERNAL/CONFIDENTIAL/RESTRICTED
  -> policy cho phép export nhóm INTERNAL

baseline kỳ trước:
  80% PDF text, 10% DOCX, 10% các loại khác

tháng này:
  45% PDF text, 35% PDF scan/PNG, 20% loại khác

triệu chứng:
  tỷ lệ INTERNAL tăng
  nhiều file PARTIAL/UNREADABLE
  reviewer phát hiện ảnh giấy tờ bị gắn INTERNAL
  worker export vẫn cho tải file INTERNAL
~~~

Nhóm phát triển đề xuất (A) giảm threshold để tăng nhãn CONFIDENTIAL hoặc (B) retrain ngay trên toàn bộ file production. Nhóm bảo mật muốn biết có cách xử lý an toàn hơn không.

### Yêu cầu

1. Nhận diện các dạng drift/lỗi có thể xảy ra và những gì **chưa thể kết luận**.
2. Thiết kế phép đo chất lượng theo định dạng, category và sensitivity.
3. Quy định hành vi cho file scan chưa đọc được trước khi sửa mô hình.
4. So sánh sửa OCR/parser, điều chỉnh threshold và retrain.
5. Lập danh sách bản sao của dữ liệu đánh giá và cách bảo vệ chúng.
6. Nêu các ca kiểm thử để phát hành và rollback an toàn.

### Gợi ý lời giải

**Bước 1 – Chẩn đoán.** Phân bố định dạng đổi đáng kể, gợi ý data drift. PARTIAL/UNREADABLE tăng cho thấy có thể thiếu parser/OCR coverage. Tỷ lệ INTERNAL tăng và phát hiện reviewer là tín hiệu rủi ro; cần ground truth và thông tin policy/version để kết luận model drift về chất lượng.

**Bước 2 – Lấy mẫu.** Dùng mẫu ngẫu nhiên phân tầng theo định dạng, nguồn, kỳ thời gian, nhãn dự đoán; bổ sung mẫu rủi ro cao về giấy tờ, token giả, nhóm confidence cao và file không đọc được. Reviewer dùng guideline phiên bản xác định để phân xử. Theo dõi recall, FNR và confusion matrix của RESTRICTED, category AUTH_SECRET, cùng coverage OCR.

**Bước 3 – Giảm rủi ro ngay.** Những file scan không đủ dữ liệu để phân loại phải chuyển PENDING_REVIEW hoặc chế độ bảo vệ thận trọng, không tự xuất như INTERNAL. Kiểm tra các bản export/index đã phát sinh. Nếu có dấu hiệu lộ bí mật hoặc dữ liệu nhạy cảm, thực hiện quy trình sự cố phù hợp.

**Bước 4 – Thứ tự xử lý.** Trước tiên xác minh OCR/parser và quyền truy cập nguồn. Chỉ đánh giá điều chỉnh threshold khi đã có bộ test để đo recall và false positive. Retrain khi có chứng cứ mô hình cần thích nghi với dữ liệu mới sau khi pipeline được sửa; không mặc định đưa toàn bộ production vào tập huấn luyện.

**Bước 5 – Bảo vệ dữ liệu.** Lập data map cho file gốc, OCR text tạm, mẫu reviewer, training/evaluation dataset, công cụ gán nhãn, log, checkpoint, index và backup. Giảm mẫu, dùng dữ liệu giả khi có thể; giới hạn quyền, người nhận, retention và xóa.

**Bước 6 – Kiểm thử và rollback.** Test PDF scan, file nhúng, token giả, unknown model/policy, chặn export, DLQ replay, index/cache và restore. Canary theo phân khúc. Nếu rollback model, giữ các assignment và policy bảo vệ đã được xác minh; không mở quyền export rộng lại.

## 18. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
| --- | --- | --- |
| Tỷ lệ nhãn đổi là kết luận model drift | Nguồn và phân bố dữ liệu thật có thể thay đổi | Đối chiếu baseline, coverage, policy và ground truth. |
| Chỉ đo accuracy tổng | Che lỗi bỏ lọt class hiếm nhưng quan trọng | Theo dõi recall/FNR và nhầm lẫn RESTRICTED. |
| Chỉ review confidence thấp | Không thấy mô hình tự tin sai | Lấy mẫu phân tầng, gồm confidence cao. |
| Không đọc được file thì PUBLIC | Không có tín hiệu do không đọc, không phải dữ liệu an toàn | PENDING_REVIEW, bảo vệ thận trọng. |
| Confidence cao thay thế phê duyệt | Score có thể chưa calibrated và thiếu ngữ cảnh | Policy gate và reviewer khi cần. |
| Retrain để chữa lỗi OCR | Model vẫn không nhận được nội dung cần đọc | Sửa parser và đo coverage trước. |
| Dùng threshold PSI cố định mọi nguồn | Sai lệch phân bố phụ thuộc ngữ cảnh và cỡ mẫu | Ngưỡng theo baseline và risk policy. |
| Log toàn văn để debug | Tạo thêm kho dữ liệu nhạy cảm | Metric tổng hợp, sample có kiểm soát. |
| Dùng mọi ticket production cho retrain | Dễ vượt mục đích, sao chép thừa và rò rỉ | Đánh giá reuse, lấy mẫu tối thiểu, synthetic data. |
| Rollback xóa nhãn đã phân loại đúng | Có thể mở lại quyền chia sẻ nguy hiểm | Giữ policy và kết quả review hợp lệ. |
| Quên cache, search index và DLQ | Bản sao còn tiếp tục dùng nhãn/version cũ | Data map, propagation và đối soát. |
| Không lưu model/parser/guideline version | Không thể tái hiện kết quả lịch sử | Quản trị riêng từng artifact và decision revision. |

## 19. Checklist tự đánh giá

- Tôi phân biệt được **data drift, concept drift, label-prior shift, annotation drift, policy drift và pipeline drift**?
- Tôi biết model đang dự đoán **data category**, **sensitivity level** hay cả hai?
- Baseline có nguồn, kỳ đánh giá, phiên bản model/parser/policy, nhãn chuẩn và phương pháp lấy mẫu?
- Có theo dõi **FULLY_PARSED, PARTIAL, UNREADABLE** thay vì coi mọi file đã quét như nhau?
- Có metric riêng cho **AUTH_SECRET, RESTRICTED và lỗi under-classification**?
- Tập review có mẫu ngẫu nhiên, nhóm rủi ro cao, định dạng mới và dự đoán confidence cao?
- Nhãn reviewer có guideline version và cơ chế phân xử?
- Tôi có phân biệt **tín hiệu chưa có ground truth** và **suy giảm đã được xác minh**?
- Threshold cảnh báo và release gate có owner, cơ sở đánh giá và chính sách phê duyệt?
- Khi không thể phân loại, hệ thống có **safe fallback**, không tự hạ mức hoặc mở export?
- Tôi kiểm tra parser/OCR/schema trước khi quyết định retrain?
- Huấn luyện lại có mục đích xử lý phù hợp, phạm vi tối thiểu và quản trị mẫu/bản sao?
- Model, detector, threshold, vocabulary, policy và assignment có phiên bản riêng?
- Rollback có giữ rào chắn bảo vệ và kết quả phân loại đã xác minh?
- Log, cache, index, DLQ, tập đánh giá, checkpoint và backup có thuộc data map, retention/xóa?
- Có ca kiểm thử và bằng chứng thực thi về quyền truy cập, masking, export, xử lý lỗi và drift?

**Kết quả học tập mong đợi:** người học có thể nhận biết và phân biệt các dạng drift trong hệ thống phân loại dữ liệu tự động, xây dựng baseline và chỉ số đo có ý nghĩa với dữ liệu nhạy cảm, chẩn đoán nguyên nhân thay vì retrain tùy tiện, thiết kế human review và safe fallback, triển khai model mới hoặc rollback mà không nới quyền trái phép, đồng thời duy trì các kiểm soát về mục đích, phân loại, tối thiểu hóa, log, bản sao, retention và xóa dữ liệu.
