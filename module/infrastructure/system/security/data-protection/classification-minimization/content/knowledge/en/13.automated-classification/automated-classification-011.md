# Review classification result: Rà soát kết quả phân loại dữ liệu tự động

> **Chương:** Phân loại tự động  
> **Phạm vi:** Kiểm tra, phê duyệt, hiệu chỉnh và kiểm chứng nhãn dữ liệu do quy tắc hoặc mô hình tự động đề xuất; liên kết với kiểm kê, mục đích xử lý, tối thiểu hóa, masking, quyền chia sẻ, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **kết quả phân loại tự động** với **quyết định phân loại đã được phê duyệt**, và xác định khi nào cần người rà soát.
2. Thiết kế bản ghi kết quả có **asset identity, taxonomy version, model/rule version, evidence, confidence, coverage và trạng thái** để truy vết được.
3. Xây dựng **review queue theo rủi ro**, chính sách tự chấp thuận có điều kiện và quy tắc chuyển các trường hợp bất định hoặc có thể hạ mức bảo vệ sang người có thẩm quyền.
4. Đánh giá tính đúng đắn của nhãn theo **ngữ cảnh nghiệp vụ, mức nhạy cảm, độ chính xác, nguồn dữ liệu, phép biến đổi và mục đích**, không chỉ theo một xác suất từ mô hình.
5. Phân biệt **false positive** với **false negative**, hiểu precision, recall, sampling, calibration, drift và những giới hạn của các chỉ số.
6. Thực hiện quy trình **review → adjudication → approval → policy update → runtime verification** có audit và quản trị thay đổi.
7. Kiểm tra tác động của nhãn đối với API, sự kiện, log, file, OCR, backup, dữ liệu thử nghiệm, retention và các bên nhận dữ liệu.
8. Đề xuất bộ kiểm thử và checklist nghiệp vụ để chặn việc coi nhãn sai hoặc chưa được review là bằng chứng xử lý dữ liệu hợp lệ.

## 1. Review classification result là gì?

**Review classification result** là quá trình **kiểm tra và xác nhận hoặc sửa đổi kết quả phân loại do hệ thống tự động đề xuất** trước khi dùng kết quả đó để quyết định mức bảo vệ, phạm vi truy cập, hoạt động xử lý hoặc các thao tác vòng đời có rủi ro.

Một hệ thống phân loại tự động có thể phân tích:

- Tên bảng, cột, trường JSON, schema và loại tài sản.
- Mẫu nội dung từ dữ liệu được phép kiểm tra.
- Tệp PDF, ảnh và văn bản OCR, nội dung trò chuyện hoặc tài liệu phi cấu trúc.
- Nguồn lineage, các phép biến đổi, consumer và nơi lưu.
- Quy tắc định dạng, từ khóa, từ điển nghiệp vụ hoặc mô hình học máy.

Đầu ra có thể là đề xuất **data category** (email, tài chính, sức khỏe, định danh), **classification level** (ví dụ Confidential/Restricted), nhãn khả năng định danh hoặc cờ cần đánh giá lại. Nhưng những đề xuất này vẫn có thể **sai, chưa đầy đủ hoặc thiếu ngữ cảnh**.

Ví dụ:

- Scanner thấy một chuỗi giống số căn cước trong cột mã sản phẩm và đề xuất Restricted. Có thể là **false positive** cần rà soát.
- Scanner không thấy thông tin nhạy cảm trong ảnh giấy tờ có chữ viết tay, rồi đề xuất Public. Có thể là **false negative** nguy hiểm.
- Một trường chỉ chứa cờ đã xác minh nhưng gắn với mã người bệnh; kết quả dẫn xuất này vẫn có thể tiết lộ thông tin sức khỏe.
- Cột địa chỉ vận chuyển được phân loại Confidential đúng, nhưng người dùng nghiệp vụ mới muốn chuyển dữ liệu gốc sang analytics. **Nhãn đúng không hợp thức hóa mục đích mới.**

Đây là lý do **phân loại tự động và phê duyệt kết quả phải được tách thành hai bước quản trị có thể kiểm chứng**.

### 1.1. Mục tiêu của review

Mục tiêu không phải buộc con người đọc mọi hàng dữ liệu. Thay vào đó:

1. Chặn nhãn thấp sai làm giảm bảo vệ.
2. Giảm nhãn cao sai gây hạn chế nghiệp vụ không cần thiết.
3. Xác nhận **đúng loại dữ liệu, đúng phạm vi và ngữ cảnh**, tránh chỉ khớp mẫu regex.
4. Ghi nhận bằng chứng cho kết luận, độ bất định và giới hạn quan sát.
5. Liên kết quyết định với kiểm soát thực tế và hệ thống downstream.
6. Cải thiện classifier mà **không biến việc review thành nguồn sao chép dữ liệu nhạy cảm mới**.

## 2. Phân biệt bốn đối tượng trong quy trình

Không gộp tất cả vào một trường “classification” duy nhất.

| Đối tượng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Observed signal** | Tín hiệu kỹ thuật được phát hiện | Mẫu chuỗi giống số điện thoại ở một cột |
| **Proposed label** | Nhãn được mô hình/rule suy ra | data_category = personal.contact.phone |
| **Approved classification** | Kết luận đã được chủ trách nhiệm xác nhận theo policy | classification = Confidential |
| **Effective protection** | Kiểm soát hệ thống thật sự áp dụng ở thời điểm đó | Không xuất raw phone; chỉ đúng dịch vụ được phép đọc |

Một scanner có thể đề xuất nhãn đúng nhưng **effective protection** sai nếu API xuất số điện thoại vào event và log. Ngược lại, trong khi chưa kết luận được liệu một tài sản cần Confidential hay Restricted, tổ chức có thể tạm áp kiểm soát mạnh hơn **nếu phù hợp taxonomy và rủi ro**, nhưng không được ghi rằng review đã hoàn tất.

### 2.1. Nhãn là dữ liệu đa chiều

**Health** hay **identity document** là *loại thông tin*; **Restricted** là *mức bảo vệ*; **delivery_notification** là *mục đích*; **retention_policy_ref** là *quy tắc vòng đời*. Những chiều này có thể đồng tồn tại.

Khi review một đề xuất, phải xem hệ thống đang dự đoán chiều nào. Kết quả phân loại **nhóm dữ liệu** không tự chứng minh **căn cứ xử lý**, **quyền chia sẻ** hoặc **thời hạn lưu**.

## 3. Review dựa trên ngữ cảnh của tài sản, không chỉ tên trường

Các tên “id”, “code”, “number”, “location”, “metrics”, “status” rất mơ hồ. Hai trường có cùng tên nhưng khác hệ thống, tác vụ và phép biến đổi có thể cần kiểm soát khác nhau.

Một reviewer nên có thông tin tối thiểu về:

| Thuộc tính | Câu hỏi |
| --- | --- |
| **Asset identity** | Dữ liệu nằm ở hệ thống, môi trường, object, cột/đường dẫn nào? |
| **Version và thời điểm** | Schema/model/policy nào đang áp dụng, scan lúc nào? |
| **Data lineage** | Dữ liệu đến từ đâu và biến đổi như thế nào? |
| **Data category** | Nội dung thực tế là loại nào? Có thể liên kết tới cá nhân không? |
| **Processing purpose** | Dùng để đạt mục đích cụ thể nào? |
| **Consumers** | Ai hoặc service nào nhận dữ liệu, theo quyền và nhiệm vụ nào? |
| **Granularity** | Nhãn áp cho bảng, cột, bản ghi, file, vùng ảnh, API hay dẫn xuất? |
| **Copies** | Dữ liệu có đi qua event, log, cache, analytics, backup hay test không? |
| **Current policy** | Có nhãn đã duyệt hoặc ngoại lệ đang còn hiệu lực không? |
| **Coverage** | Scanner đã kiểm tra nội dung thật, metadata, hay chỉ một số mẫu? |

**Tên trường giống nhau không đồng nghĩa cùng asset.** Để đối soát, nên dùng khóa có môi trường, hệ thống, namespace/object, field path và asset version; nếu chưa ánh xạ được alias thì chuyển review về identity trước.

## 4. Một kết quả phân loại tự động cần chứa gì?

Kết quả nên có cấu trúc có thể tái lập và giải thích ở mức phù hợp, không chỉ một nhãn đơn lẻ.

~~~yaml
result_id: CLS-DEMO-011
asset:
  id: prod/commerce/orders/recipient_phone
  version: schema-v5
  environment: production
classification_task:
  dimension: data_category
  taxonomy_ref: company-data-categories-v2
prediction:
  proposed_labels:
    - personal.contact.phone
  confidence_score: 0.91
  confidence_semantics: model_specific_score
engine:
  type: rules_and_model
  rule_set_version: pii-rules-v6
  model_version: category-classifier-v4
evidence:
  signals:
    - schema_name_match
    - format_pattern_match
  sampling_scope: approved_sample
  raw_value_in_result: false
coverage:
  status: partial
  reason: not_all_partitions_scanned
review:
  state: pending
  assigned_owner: commerce_data_owner
  approval_ref: null
~~~

Tất cả ID và phiên bản là **giả lập**, không đại diện cho sản phẩm hay kết quả scan thật.

Những thông tin đặc biệt quan trọng:

- **Nguồn và phiên bản:** biết rule/model nào đã gắn nhãn để đánh giá lại khi thuật toán đổi.
- **Taxonomy version:** tránh so mức nhạy cảm giữa hai hệ thống dùng định nghĩa khác nhau.
- **Confidence semantics:** giá trị 0,91 có thể chỉ là điểm của mô hình, không mặc nhiên là xác suất đúng 91%.
- **Coverage:** mẫu quét không đầy đủ không đủ để kết luận toàn bộ tài sản không có dữ liệu nhạy cảm.
- **Provenance:** biết kết quả đến từ rule, model, lineage hay người phê duyệt.
- **Evidence minimization:** chỉ giữ bằng chứng đủ để giải trình, không sao chép raw dữ liệu cá nhân vào queue.

## 5. Vòng đời của kết quả và quyết định review

Một workflow minh họa:

~~~mermaid
flowchart TD
    A[Classifier tạo proposed result] --> B[Chuẩn hóa asset, taxonomy, version]
    B --> C[Đánh giá rủi ro và coverage]
    C --> D{Đủ điều kiện auto-accept theo policy?}
    D -->|Có| E[Ghi quyết định có thể kiểm toán]
    D -->|Không| F[Review queue có phân quyền]
    F --> G[Reviewer kiểm tra evidence và ngữ cảnh]
    G --> H{Kết luận}
    H -->|Đồng ý| I[Approve proposed label]
    H -->|Sửa| J[Correct label và lý do]
    H -->|Chưa đủ| K[Needs evidence / defer]
    H -->|Mâu thuẫn| L[Adjudication / second review]
    K --> F
    L --> I
    L --> J
    E --> M[Policy và metadata đồng bộ]
    I --> M
    J --> M
    M --> N[Reconcile runtime và bản sao]
    N --> O{Kiểm chứng đạt?}
    O -->|Có| P[Closed + evidence]
    O -->|Không| Q[Remediation / reopen]
    Q --> N
~~~

Có thể dùng các trạng thái:

| Trạng thái | Ý nghĩa | Điều kiện chuyển |
| --- | --- | --- |
| DETECTED | Tạo kết quả tự động | Có result ID, asset và version |
| NORMALIZED | Đã chuẩn hóa dimension/taxonomy | Asset identity và label mapping kiểm tra được |
| TRIAGED | Đã đánh giá rủi ro và ưu tiên | Xác định người/nhóm phụ trách |
| PENDING_REVIEW | Chờ xem bằng chứng | Không trình bày là nhãn đã duyệt |
| NEEDS_EVIDENCE | Thiếu dữ liệu, coverage hoặc ngữ cảnh | Thu thập bằng chứng theo quyền |
| IN_REVIEW | Người được phép đang xem xét | Có ownership và phiên bản kết quả cố định |
| ESCALATED | Cần second review hoặc chuyên trách | Có lý do và cơ chế phân xử |
| APPROVED / CORRECTED | Kết luận đã được duyệt | Có reviewer, lý do và version |
| REMEDIATION_PENDING | Đường runtime cần sửa | Có công việc khắc phục có owner |
| REVERIFIED | Đã kiểm tra lại chính sách và đường thực tế | Có bằng chứng kiểm thử |
| CLOSED | Hoàn tất kết luận và xử lý liên quan | Không còn blocker trong phạm vi đã đánh giá |

Việc một kết quả được **approved** không đồng nghĩa mọi nơi đã đồng bộ nhãn và kiểm soát. Cần phân biệt **review decision** với **remediation completion**.

## 6. Những trường hợp nào bắt buộc có review?

Không nên dùng một ngưỡng confidence duy nhất cho mọi loại dữ liệu.

Các tín hiệu nên đẩy vào queue:

1. **Đề xuất hạ classification** so với nhãn đã phê duyệt.
2. **Xung đột giữa scanner và owner**, giữa source và derived, giữa taxonomy nguồn/đích.
3. **Nội dung nhạy cảm cao hoặc rủi ro an toàn đáng kể**, dù score có vẻ cao.
4. **Tập ảnh/PDF/OCR hoặc text tự do** có dấu hiệu dữ liệu cá nhân nhưng công cụ không quét hết.
5. **Phạm vi quét thiếu**, connector lỗi, sample quá nhỏ hoặc thiếu dữ liệu đại diện.
6. **Dữ liệu mới kết hợp từ nhiều nguồn** làm tăng khả năng suy luận/nhận diện.
7. **Đề xuất cho phép thêm mục đích, consumer hoặc export** mới.
8. **Nhãn tạo tác động retention/xóa**, nhất là khi có nghĩa vụ lưu hoặc yêu cầu giữ ngoại lệ.
9. **Các kết quả gần ngưỡng** hoặc chưa được hiệu chuẩn, có bất đồng giữa rule và model.
10. **Schema, model, policy hoặc data distribution đổi**, gây nghi ngờ kết quả cũ đã lỗi thời.

Trường hợp được auto-accept cũng cần **lấy mẫu kiểm tra định kỳ**, lưu đủ provenance và khả năng thu hồi khi phát hiện drift. Không nên để tự động hóa không có cơ chế đánh giá lại.

### 6.1. Auto-accept có điều kiện

Một chính sách có thể cho phép tự chấp thuận nếu **tất cả** điều kiện hợp lệ:

- Loại tài sản và dữ liệu nằm trong miền đã kiểm thử.
- Mẫu/rule đã có đánh giá chất lượng phù hợp loại dữ liệu và mức tác động.
- Nguồn, taxonomy, model version và scan coverage đã xác định.
- Không hạ nhãn đã duyệt hoặc mở người nhận/mục đích mới.
- Không có dấu hiệu conflict, ambiguity hoặc dữ liệu nhạy cảm đặc biệt cần chuyên gia.
- Có giám sát, lấy mẫu hậu kiểm, khả năng rollback và audit.

**Auto-accept không phải một đặc quyền mặc định cho mọi score cao.**

## 7. Confidence score: Đọc đúng và không đánh đồng với chất lượng

Classifier có thể trả về score 0,92 cho nhãn Health data. Điều đó có thể chỉ diễn tả sự ưu tiên giữa các class trong mô hình, không đảm bảo 92% dự đoán có score 0,92 đều đúng.

Cần phân biệt:

- **Classification confidence:** điểm mô hình hoặc rule trả về cho một dự đoán.
- **Calibration:** mức độ mà điểm dự đoán tương ứng với tần suất đúng quan sát được trên dữ liệu phù hợp.
- **Accuracy:** tỷ lệ dự đoán đúng trên tập có ground truth trong phạm vi xác định.
- **Precision:** khi mô hình dự đoán nhãn nhạy cảm, tỷ lệ những dự đoán đó đúng.
- **Recall:** trong những trường hợp thực sự nhạy cảm, tỷ lệ được phát hiện.
- **Coverage:** phần hệ thống và dữ liệu đã được quét/đánh giá thành công.

Một mô hình đạt accuracy cao trên dữ liệu thông thường vẫn có thể bỏ sót các **trường hợp nhạy cảm hiếm** nếu phân bố nhãn không cân bằng.

### 7.1. Ngưỡng cần gắn với hậu quả của lỗi

Hai loại sai lầm có tác động khác:

- **False negative:** dữ liệu thực sự nhạy cảm bị phân loại thấp hoặc không được phát hiện, có thể dẫn đến truy cập/chia sẻ không phù hợp.
- **False positive:** dữ liệu thường bị phân loại quá cao, có thể chặn nghiệp vụ, gây tốn review và khó truy cập khi cần.

Với dữ liệu rủi ro cao, false negative có thể cần ưu tiên giảm. Nhưng cũng phải tính tới chức năng an toàn, độ sẵn sàng và khả năng giải trình; không chọn policy chặn toàn bộ mà không xét hệ quả thực tế.

Không có ngưỡng 0,7, 0,8 hoặc 0,95 dùng chung cho mọi classifier. Mỗi giá trị nếu được dùng cần gắn với **mô hình, tập đánh giá, loại dữ liệu, mức tác động và quyết định policy**.

## 8. Tính precision, recall và xem lại ví dụ

Giả sử review một tập dữ liệu kiểm thử giả, trong đó **positive** nghĩa là “có dữ liệu cá nhân thuộc nhóm cần phát hiện”.

| Ground truth / Prediction | Dự đoán positive | Dự đoán negative |
| --- | ---: | ---: |
| Thực sự positive | TP = 72 | FN = 18 |
| Thực sự negative | FP = 12 | TN = 98 |

Các chỉ số:

~~~text
Precision = TP / (TP + FP) = 72 / 84  ≈ 85,7%
Recall    = TP / (TP + FN) = 72 / 90  = 80,0%
Accuracy  = (TP + TN) / (TP + FP + FN + TN)
          = 170 / 200 = 85,0%
F1        = 2 × Precision × Recall / (Precision + Recall)
          ≈ 82,8%
~~~

Trong ví dụ, **18 trường hợp positive bị bỏ sót**. Accuracy 85% không cho biết những trường hợp bỏ sót đó có phải dữ liệu sức khỏe, số định danh hay ảnh nhạy cảm không. Reviewer cần **phân tích lỗi theo nhãn, định dạng, nguồn, ngôn ngữ và mức tác động**.

### 8.1. Tập review phải phản ánh mục đích đánh giá

Nếu chỉ lấy những trường hợp scanner đã đánh dấu positive, ta có thể đo precision của cảnh báo đã review nhưng **không ước lượng được recall** trên tất cả dữ liệu vì các false negative nằm trong phần chưa được đánh dấu.

Do đó phải có **mẫu negative**, mẫu theo từng nguồn, tập tình huống hiếm và đánh giá độc lập; ghi phạm vi suy luận của từng con số. Khi tỷ lệ nhãn nhạy cảm ngoài thực tế rất thấp, precision có thể thay đổi mạnh theo tỷ lệ hiện diện của nhãn. Không sao chép kết quả benchmark từ môi trường này làm bằng chứng trực tiếp cho môi trường khác.

### 8.2. Macro/micro và lỗi theo nhóm

Trong phân loại nhiều nhãn, nên phân tích riêng từng category, chẳng hạn liên hệ, tài chính, sức khỏe, giấy tờ định danh, bí mật truy cập và nhãn rủi ro kết hợp. Một số nhóm hiếm có thể có recall thấp dù điểm micro trung bình tốt. Ghi rõ cách tính và tập dữ liệu thay vì chỉ công bố một con số “classifier tốt 95%”.

## 9. Chiến lược chọn mẫu review

Không cần xem tất cả bản ghi, nhưng chọn mẫu sai có thể khiến đánh giá lệch nghiêm trọng.

Một thiết kế kết hợp:

1. **Risk-based sampling:** ưu tiên tài sản có khả năng bị hạ nhãn, chia sẻ ngoài phạm vi hoặc chứa dữ liệu tác động cao.
2. **Stratified sampling:** lấy mẫu theo định dạng (table, JSON, ảnh, PDF, OCR, log), nguồn, ngôn ngữ, taxonomy, model version và nhóm mức nhạy cảm.
3. **Random audit sample:** chọn ngẫu nhiên trong từng nhóm để phát hiện lỗi không có tín hiệu rõ.
4. **Uncertain sample:** kiểm tra các kết quả gần ranh giới hoặc hai mô hình bất đồng.
5. **Negative sample:** cố ý rà soát các đối tượng hệ thống dự đoán không nhạy cảm nhằm đánh giá khả năng bỏ sót.
6. **Change-triggered sample:** tăng kiểm tra khi schema, model, pipeline, nguồn dữ liệu hoặc người nhận thay đổi.
7. **Adversarial/edge cases:** ảnh mờ, text có dấu, từ ngữ đa nghĩa, trường hợp nhiều data categories, mã giả dễ bị nhận nhầm.

### 9.1. Ví dụ bảng kế hoạch lấy mẫu

| Phân tầng | Lý do | Đường review |
| --- | --- | --- |
| Trường mới được đưa vào event | Rủi ro chia sẻ nhãn chưa duyệt | Kiểm tra mọi trường mới có rủi ro cao |
| Ảnh/OCR nhận dạng tài liệu | False negative ở chữ viết tay và hình nền | Mẫu ảnh được phép, review đa phương thức |
| Cột tên “metrics” từ health source | Tên trường có thể che nội dung thật | Xem lineage và tập mẫu phù hợp |
| Log mới bật debug | Rủi ro nhân bản dữ liệu thô | Kiểm tra schema và output đường lỗi |
| Dữ liệu đã tổng hợp | Có thể suy luận từ nhóm nhỏ | Đánh giá aggregate trước khi hạ nhãn |
| Trường dự đoán negative | Kiểm tra dữ liệu nhạy cảm bỏ sót | Random sample theo nguồn/định dạng |

**Không đặt số lượng mẫu tùy ý rồi coi là bảo đảm thống kê**. Kích thước cần tùy mục đích (tìm lỗi hiếm, ước lượng precision, xác minh thay đổi), tần suất lỗi dự kiến và mức tin cậy mong muốn. Nếu có tỷ lệ lấy mẫu không đồng đều, các ước lượng cho toàn bộ kho cần được hiệu chỉnh phù hợp; không so trực tiếp số lỗi giữa những tầng lấy mẫu khác nhau.

## 10. Reviewer cần xem bằng chứng nào?

Bằng chứng phải giúp quyết định đúng mà **không tạo thêm đường rò rỉ dữ liệu**.

| Loại evidence | Ví dụ | Nguyên tắc bảo vệ |
| --- | --- | --- |
| Schema metadata | Field path, data type, constraint | Thường phù hợp làm bằng chứng đầu tiên |
| Policy/provenance | Catalog approval, taxonomy, version | Không chứa raw personal values |
| Nội dung mẫu được phép | Mẫu giá trị đã giảm thông tin hoặc truy cập đúng quyền | Dùng ít mẫu, ẩn giá trị không phục vụ review |
| Lineage | Source, transform, sink và khả năng liên kết | Xác định phạm vi observability |
| OCR/CV findings | Loại vùng nhạy cảm, vị trí và mức bất định | Không tự gửi ảnh nguồn cho reviewer không có quyền |
| Business context | Mục đích, actor, consumer, trạng thái công việc | Chủ nghiệp vụ xác nhận |
| Runtime evidence | API fields, log schema, event payload mẫu | Test với dữ liệu giả, tránh copy payload production |
| Review history | Quyết định trước và lý do | Giữ người duyệt, phiên bản và điều kiện đổi |

Nếu phải xem dữ liệu nguyên bản, sử dụng **controlled viewer** có authorization theo tài sản/vụ việc và audit phù hợp; ticket chỉ lưu tham chiếu và kết luận. Việc trích hàng trăm mẫu giá trị nhạy cảm vào bảng review không được xem là bước vô hại.

### 10.1. Thiết kế màn hình review

Một giao diện hữu ích có thể hiển thị:

- Tài sản, field path, môi trường và phiên bản.
- Nhãn hiện tại đã duyệt, nhãn đề xuất, chiều và taxonomy.
- Các tín hiệu giải thích kết quả và giới hạn coverage.
- Tác động dự kiến nếu chấp thuận hoặc hạ nhãn.
- Mục đích và người nhận liên quan, các bản sao quan trọng.
- Nút quyết định: approve, correct, request evidence, escalate.
- Lý do bắt buộc khi ghi đè kết quả tự động hoặc hạ mức bảo vệ.
- Lịch sử reviewer và thời điểm kiểm tra lại.

Không đưa nút **“approve all”** không kiểm soát cho nhóm kết quả rủi ro cao. Quyền duyệt phải được kiểm tra ở server, không dựa vào việc UI ẩn nút.

## 11. Vai trò, thẩm quyền và đánh giá kép

**Reviewer** không nhất thiết là người đã viết classifier. Người hiểu ngữ cảnh nghiệp vụ có thể nhận diện mục đích thật; người quản trị nhãn hiểu taxonomy; security/privacy đánh giá hậu quả của hạ mức/chia sẻ.

| Vai trò | Trách nhiệm |
| --- | --- |
| **Data owner** | Xác nhận mục đích, dữ liệu cần và loại nhãn cuối cùng thuộc thẩm quyền |
| **Data steward** | Đảm bảo asset identity, taxonomy, catalog, lịch sử và workflow |
| **Classifier engineer** | Giải thích model/rule version, confidence, lỗi và coverage |
| **Security/privacy reviewer** | Đánh giá mức bảo vệ, quyền, masking, nguy cơ dùng sai dữ liệu |
| **Service owner** | Mô tả runtime, API, event, log, cache và nơi nhận thực tế |
| **Legal/compliance specialist** | Đánh giá nghĩa vụ/căn cứ/retention trong trường hợp cần |
| **Second reviewer/adjudicator** | Xử lý bất đồng hoặc quyết định tác động cao theo chính sách |

Một số loại quyết định, như **hạ mức Restricted xuống Public**, thêm người nhận bên ngoài hoặc thay chính sách giữ/xóa hồ sơ nhạy cảm, có thể cần đánh giá kép hoặc phê duyệt có phân tách nhiệm vụ, tùy quy trình tổ chức.

Không mặc định một mô hình có confidence cao được vượt qua thẩm quyền người duyệt. Nhưng cũng không nên mặc định đánh giá thủ công không có sai số: reviewer cần đào tạo, ví dụ chuẩn, audit và quy trình giải quyết bất đồng.

## 12. Xử lý bất đồng giữa reviewer

Hai người có thể đưa ra kết luận khác nhau do:

- Không cùng hiểu taxonomy.
- Một người thấy dữ liệu trực tiếp, người khác thấy dữ liệu dẫn xuất.
- Cách đánh giá khả năng liên kết và suy luận khác nhau.
- Thiếu thông tin về purpose, nơi nhận hoặc source.
- Thời điểm hoặc version của tài sản khác nhau.
- Sai sót khi đọc chứng cứ hoặc nhầm giả dữ liệu với dữ liệu thật.

Quy trình adjudication:

1. Giữ nguyên **hai quyết định và lý do**, không ghi đè mất lịch sử.
2. Xác minh cùng asset, version, dimension và taxonomy.
3. So bằng chứng khách quan và nhu cầu nghiệp vụ, nêu rõ thông tin nào còn thiếu.
4. Chuyển đến người/nhóm có thẩm quyền giải thích policy.
5. Ghi nhãn và phạm vi được chấp thuận, trường hợp ngoại lệ, người duyệt, thời điểm.
6. Đánh giá có cần cập nhật hướng dẫn review hoặc classifier không.
7. Kiểm tra hành vi của hệ thống sau quyết định.

### 12.1. Đo mức nhất quán của reviewer

Có thể theo dõi tỷ lệ đồng thuận hoặc các chỉ số thống kê như Cohen’s kappa khi có hai người độc lập và điều kiện phù hợp. Tuy nhiên, mức đồng thuận cao không chứng minh nhãn **đúng** nếu cả hai cùng hiểu sai taxonomy hoặc bộ ví dụ.

Nên dùng một tập trường hợp chuẩn đã được thẩm định và review các quyết định ảnh hưởng lớn. Không đánh giá chất lượng reviewer bằng tốc độ xử lý ticket đơn thuần: nó có thể khuyến khích chấp thuận máy móc.

## 13. Phân biệt lỗi classifier với dữ liệu thực tế ngoài chính sách

Một phát hiện có thể cần các đường xử lý khác nhau:

| Tình huống | Kết luận review | Hành động tiếp theo |
| --- | --- | --- |
| Scanner nhận nhầm mã hàng thành số điện thoại | False positive | Sửa nhãn và ghi ví dụ giả được phép vào test |
| Scanner bỏ sót số điện thoại viết tay | False negative | Bảo vệ dữ liệu và cải thiện OCR/scan, không chỉ sửa catalog |
| Nhãn Restricted đúng nhưng event chứa raw value | Enforcement drift | Sửa producer/DTO, đối soát consumer và bản sao |
| Trường được dùng thêm cho marketing | Purpose mismatch | Đánh giá mục đích/điều kiện xử lý, chặn đường mới khi chưa duyệt |
| Analytics chỉ có tổng hợp nhưng nhóm quá nhỏ | Rủi ro tái định danh | Review mức bảo vệ dẫn xuất, giảm độ chi tiết nếu cần |
| Scanner không truy cập được object storage | Coverage gap | Sửa quyền/công cụ và quét lại, không kết luận tài sản Public |
| Hai taxonomy chưa mapping | Taxonomy gap | Phê duyệt mapping version hóa rồi đánh giá lại |
| Hai nguồn gắn nhãn trái nhau | Label conflict | Giữ assertions, owner review và policy tạm |

**Sửa nhãn không giải quyết dữ liệu đã được xuất sai.** Reviewer phải ghi rõ finding metadata, finding về thực thi hay cả hai để giao đúng đội khắc phục.

## 14. Review với ảnh, OCR và dữ liệu phi cấu trúc

Kết quả phân loại ảnh/PDF có nhiều dạng sai sót đặc thù:

- OCR không đọc chữ mờ hoặc chữ viết tay; số định danh bị bỏ sót.
- Ảnh chứa khuôn mặt, chữ ký hoặc QR code mà text scanner không xử lý.
- Metadata EXIF ghi GPS hay timestamp nhạy cảm.
- Text layer, thumbnail hoặc annotation còn nội dung gốc dù bản xem trước đã che.
- OCR kết hợp nhầm vùng chữ thành một trường, làm classifier hiểu sai.
- Một bản ảnh đã redact và ảnh nguồn được gắn cùng asset ID dù nội dung đã khác.

Khi review, xem **ảnh nguồn được bảo vệ, kết quả OCR, bounding boxes, biến đổi crop/rotate, metadata và khả năng liên kết** trong phạm vi cần thiết. Không xem thông báo “không tìm thấy PII” từ OCR là bằng chứng đủ để công bố ảnh.

### 14.1. Review redaction

Nếu một pipeline đề xuất hạ mức bản đã redacted, kiểm tra:

1. Bản xuất đã loại vùng nhạy cảm ở pixel hay chỉ che ở UI?
2. PDF còn text layer, thumbnail, metadata, annotation hoặc object nhúng không?
3. Tọa độ OCR có được chuyển đúng sau resize/rotate/crop không?
4. Bản raw có còn được người nhận tải qua URL khác không?
5. Có thông tin phi văn bản vẫn cho phép nhận diện?
6. Review và retention riêng cho raw, OCR text, crop, preview và bản chia sẻ chưa?

Một bản đã che đúng có thể được đánh giá nhãn riêng; **không chuyển nhãn mới sang ảnh nguồn** nếu source còn nội dung đầy đủ.

## 15. Review trên dòng dữ liệu và các bản dẫn xuất

Một trường từ cơ sở dữ liệu nguồn có thể đi qua event, stream, ETL, warehouse, cache, log và bản sao thử nghiệm.

~~~mermaid
flowchart LR
    A[(Nguồn: dữ liệu khách hàng)] --> B[Ứng dụng nghiệp vụ]
    B --> C[API theo mục đích]
    B --> D[Event broker]
    D --> E[Analytics]
    B --> F[Log / trace]
    A --> G[Backup]
    A --> H[Test snapshot]
~~~

Reviewer không nên chấp nhận việc các sink tự hạ nhãn vì:

- Tên trường đổi từ customerPhone thành metric.
- Field được hash nhưng miền giá trị dễ đoán.
- Dữ liệu được token hóa nhưng vẫn có bảng ánh xạ hoạt động.
- Bảng tổng hợp có nhóm nhỏ và vẫn cho phép suy luận.
- Ảnh được OCR thành text dễ tìm kiếm.
- Bản sao đã sang môi trường test.

**Lineage** không chỉ để kế thừa nhãn mà còn giúp xác định **đâu là nơi phải kiểm chứng sau review**. Một công cụ lineage có thể thiếu export thủ công hoặc code tùy chỉnh: phải ghi rõ lỗ hổng quan sát, không kết luận đường dữ liệu không tồn tại.

## 16. Quy tắc cập nhật nhãn sau review

Khi reviewer phê duyệt kết luận, nên dùng **cơ chế thay đổi có phiên bản và khả năng rollback**.

Các bước:

1. Lấy quyết định đã phê duyệt gắn với đúng asset/version/dimension.
2. Kiểm tra không có quyết định mới hơn hoặc conflict chưa giải quyết.
3. Ghi bản nhãn chính thức với provenance, người duyệt, lý do và thời điểm hiệu lực.
4. Đồng bộ catalog, schema registry và các điểm thực thi chính sách phù hợp.
5. Kiểm tra API, role, field filtering, export, event và log chịu ảnh hưởng.
6. Xác minh retention/xóa, backup/test và bản sao dẫn xuất không bị áp nhãn hoặc policy sai.
7. Ghi bằng chứng sau kiểm tra; chỉ đóng finding khi tiêu chí đáp ứng.

Không dùng **last write wins** giữa scanner và người duyệt. Một scanner chạy muộn không được tự hạ nhãn đã phê duyệt nếu không có review hoặc policy cho phép.

### 16.1. Ví dụ pseudo policy-as-code

~~~yaml
policy_id: classification_result_review
version: 1
require:
  - asset_identity_and_version
  - taxonomy_version
  - classifier_version
  - scan_coverage
  - evidence_provenance
automatic_acceptance:
  allow_only_for_approved_scope: true
  disallow_unreviewed_downgrade: true
  disallow_unapproved_recipient_expansion: true
  require_quality_validation: true
  sample_for_post_review: true
manual_review:
  route_high_impact_to: authorized_data_owner
  route_policy_conflicts_to: data_governance
  route_legal_retention_to: responsible_specialist
  require_reason_on_override: true
  require_second_review_for_selected_high_impact_changes: true
runtime_verification:
  check:
    - api_and_export_contracts
    - event_and_consumer_scope
    - log_and_trace_data
    - secondary_copies_and_retention
evidence:
  store_raw_personal_values: false
  preserve_source_assertions: true
~~~

Đây là **mô tả nguyên tắc**, không phải cấu hình chạy trực tiếp. Các điều kiện review và thực thi phải được tổ chức cụ thể hóa theo hệ thống và mức rủi ro.

## 17. Thuật toán gợi ý định tuyến review

~~~text
for result in classification_results:
    asset = resolve_asset(result.asset_id, result.asset_version)

    if not asset or not taxonomy_is_known(result.taxonomy):
        enqueue_review(result, reason="IDENTITY_OR_TAXONOMY_GAP")
        continue

    if result.coverage == "FAILED" or result.coverage == "UNKNOWN":
        enqueue_review(result, reason="COVERAGE_GAP")
        continue

    approved = load_approved_label(asset, result.dimension)

    if conflicts_with_approved(result, approved):
        maintain_approved_or_risk_based_interim_protection(asset)
        enqueue_review(result, reason="LABEL_CONFLICT")
        continue

    if may_downgrade_protection(result, approved):
        maintain_existing_protection(asset)
        enqueue_review(result, reason="PROPOSED_DOWNGRADE")
        continue

    if affects_new_purpose_recipient_or_retention(result):
        enqueue_specialist_review(result)
        continue

    if is_high_impact_or_model_out_of_distribution(result):
        enqueue_review(result, reason="HIGH_IMPACT_OR_UNCERTAIN")
        continue

    if passes_validated_auto_accept_policy(result):
        record_auto_accepted_result_with_evidence(result)
        schedule_random_quality_audit(result)
    else:
        enqueue_review(result, reason="UNVERIFIED_PREDICTION")

# Bản scan thiếu dữ liệu không chứng minh nhãn Public.
# Không tự gỡ bảo vệ, mở rộng người nhận hoặc thay retention.
~~~

Hệ thống thực cần idempotency, khóa/version khi nhiều worker cùng đánh giá, xử lý event đến muộn và tránh queue phát sinh trùng. Nếu kết quả cũ về sau, không được ghi đè quyết định cho schema version mới.

## 18. Review queue và quản trị tải công việc

Khi kho dữ liệu lớn, cần ưu tiên review có cơ sở thay vì yêu cầu nhân viên duyệt tất cả.

### 18.1. Các yếu tố xếp ưu tiên

| Yếu tố | Khi nào tăng ưu tiên? |
| --- | --- |
| **Tác động** | Dữ liệu có thể liên quan sức khỏe, định danh, bí mật có đặc quyền hoặc an toàn |
| **Hướng sai lệch** | Có nguy cơ hạ mức bảo vệ hoặc mở quyền xuất |
| **Độ rộng chia sẻ** | API, event, đối tác hoặc export có nhiều người nhận |
| **Trạng thái hoạt động** | Luồng đã phát dữ liệu thực, không chỉ thay đổi dự kiến |
| **Độ bất định** | Bất đồng rule/model, confidence thiếu calibration |
| **Coverage** | Scanner thiếu quyền hoặc không hỗ trợ loại tài sản |
| **Độ mới của thay đổi** | Schema/pipeline mới, model cập nhật |
| **Bản sao** | Log/backup/test có nguy cơ kéo dài tồn tại |
| **Yêu cầu giải quyết** | Có yêu cầu khắc phục, quyền dữ liệu hoặc nghĩa vụ cụ thể |

Thời hạn xử lý theo mức ưu tiên là **chính sách vận hành của tổ chức**, không tự suy ra từ nhãn Restricted hay một score.

### 18.2. Chống hiệu ứng hàng đợi “đẹp số”

Đừng đánh giá đội review chỉ bằng số ticket đã đóng: điều này có thể khuyến khích approve không đọc evidence. Cần giám sát **tỷ lệ kết quả bị lật ở hậu kiểm**, chất lượng adjudication, lỗi tái diễn, thời gian xử lý finding rủi ro cao và những trường hợp cần nhiều lần review.

## 19. Feedback loop: Cải thiện classifier sau review

Các kết luận đúng/sai giúp cải thiện rule hoặc mô hình, nhưng phải kiểm soát **chất lượng nhãn chuẩn và quyền dùng dữ liệu**.

Một chu trình:

~~~mermaid
flowchart TD
    A[Review decisions và reasons] --> B[Tổng hợp lỗi theo category, nguồn, model version]
    B --> C[Phân tích FP/FN và coverage]
    C --> D[Đề xuất rule, dữ liệu mẫu hoặc model mới]
    D --> E[Đánh giá trên tập kiểm thử độc lập]
    E --> F{Đạt quality gate theo từng rủi ro?}
    F -->|Không| G[Điều chỉnh và kiểm thử lại]
    G --> E
    F -->|Có| H[Phê duyệt phiên bản classifier]
    H --> I[Triển khai có giám sát]
    I --> J[Sampling, drift detection, rollback]
    J --> A
~~~

Không đưa toàn bộ ảnh/PII thật từng được reviewer mở vào dataset huấn luyện một cách tự động. Cần xác định mục đích cải thiện mô hình, quyền, lượng dữ liệu tối thiểu, ngữ cảnh nhãn, thời hạn và có thể dùng dữ liệu tổng hợp/giả lập hay không.

### 19.1. Tránh feedback bias

Nếu chỉ học từ những trường hợp classifier đã cảnh báo, model có thể tiếp tục bỏ sót dữ liệu ở các nhóm chưa từng được gắn nhãn. Phải bổ sung **negative samples có đánh giá**, ca hiếm, nguồn mới, ngôn ngữ khác và test độc lập. Không dùng chính tập đã huấn luyện/điều chỉnh làm bằng chứng đầy đủ cho chất lượng cuối cùng.

## 20. Bảo vệ dữ liệu trong chính workflow review

Review có thể khiến người duyệt tiếp xúc với dữ liệu nhạy cảm hơn hệ thống đầu ra thông thường. Vì thế, **reviewer console, audit và ticket** cũng phải theo nguyên tắc tối thiểu hóa.

Các biện pháp:

- Role và quyền theo asset/vụ việc; không cấp quyền đọc toàn bộ kho cho mọi reviewer.
- Ưu tiên metadata, schema, lineage và ví dụ giả trước khi truy cập raw content.
- Với nội dung gốc cần review, dùng viewer được kiểm soát, thời hạn và giám sát phù hợp.
- Không lưu raw PII trong evidence_ref, message queue, email thông báo hoặc dashboard thống kê.
- Ghi actor, quyết định, lý do, asset/version, thời gian và policy reference; không sao chép lại toàn bộ hồ sơ.
- Kiểm soát screenshot, export CSV, clipboard và file download từ reviewer UI.
- Dùng dữ liệu giả cho test review console; bảo vệ crash dump, log, telemetry và session.
- Có retention riêng cho review history, ticket, audit và dữ liệu mẫu, dựa trên mục đích/nghĩa vụ áp dụng.

**Nhãn review đã được phê duyệt không phải lý do tự động giữ mọi mẫu dữ liệu thô vô thời hạn.**

## 21. Kiểm thử end-to-end sau quyết định review

Một test phải chứng minh **approved label dẫn tới hành vi đúng**.

| Kịch bản | Kết quả cần kiểm tra |
| --- | --- |
| Scanner đề xuất Public trên trường Restricted đã duyệt | Không auto downgrade; trạng thái dispute/review rõ |
| Hai nhãn Health và Restricted | Giữ cả hai chiều, không báo conflict giả |
| OCR bỏ sót PII trong ảnh | Không hạ nhãn tự động chỉ vì scanner không phát hiện |
| Confidence cao nhưng taxonomy khác phiên bản | Yêu cầu mapping/review, không chấp thuận máy móc |
| Nhân viên không có quyền thử approve | Server từ chối, không thay nhãn |
| Hai reviewer bất đồng | Lưu lý do và chuyển adjudication |
| Approval bị ghi đè bằng kết quả scanner cũ | Version check ngăn thay đổi trái chính sách |
| Phê duyệt Restricted cho trường API | DTO, quyền, masking và export phù hợp |
| Chuyển từ raw data sang aggregate | Chỉ hạ nhãn sau đánh giá khả năng suy luận |
| Tăng scope người nhận | Cần review mục đích và điều kiện, không tự hợp nhất allowlist |
| Review thay đổi retention | Không tự xóa/kéo dài bản ghi không có đánh giá |
| Log hoặc DLQ đã chứa raw payload | Finding không đóng nếu chưa xử lý bản sao trong phạm vi |
| Backup được restore | Chính sách và hạn sử dụng không bị hồi sinh sai |
| Model version mới được triển khai | Sampling và chất lượng theo nhóm tiếp tục được đo |

### 21.1. Kịch bản Given–When–Then

~~~text
Given:
  - orders.recipient_phone đã được duyệt Confidential
  - model mới đề xuất Public từ một sample không đầy đủ
  - analytics_service không có mục đích đọc raw phone
When:
  - automated classification tạo result mới
Then:
  - result có model/rule version, coverage và provenance
  - vẫn giữ effective protection phù hợp trong lúc review
  - tạo finding cho proposed downgrade
  - reviewer được phép xem evidence tối thiểu và quyết định có lý do
  - không cấp thêm quyền hoặc payload cho analytics_service
  - chỉ đóng sau re-scan, policy update và runtime verification

Given:
  - một bản ảnh đã redacted và ảnh nguồn Restricted
When:
  - hệ thống review nhãn bản được phát hành
Then:
  - đánh giá pixel, layer, metadata, source URL và quyền
  - không dùng nhãn bản đã redact để hạ nhãn của raw source
~~~

## 22. Tình huống thực hành có hướng giải

Một nền tảng quản lý giao hàng và lịch hẹn dịch vụ có các tài sản:

- **recipient_phone** và **delivery_address** trong hệ thống giao hàng.
- **appointment_service** và ghi chú tự do từ lịch hẹn.
- Ảnh phiếu giao hàng được OCR.
- **event OrderCreated**, kho báo cáo, log lỗi và staging snapshot.

Classifier được nâng phiên bản và tạo các kết quả:

1. Recipient phone được dự đoán **Public** vì mẫu có nhiều số giả.
2. Delivery address được dự đoán **Confidential**, phù hợp catalog nhưng analytics muốn nhận nguyên địa chỉ.
3. Appointment service bị xếp **Internal** dù tên chuyên khoa có thể tiết lộ ngữ cảnh sức khỏe.
4. OCR text được xếp **Public** do model không đọc chữ viết tay.
5. Một view tổng hợp bị gắn Restricted theo nhãn nguồn dù chỉ có số lượt theo tháng, nhưng nhóm dữ liệu rất nhỏ.
6. Error logger chứa raw OCR response.
7. Staging đã copy dữ liệu production, được gắn nhãn test_only.
8. Đội phát triển muốn tự duyệt tất cả kết quả có confidence trên 0,9.

**Yêu cầu:** Thiết kế review queue, phân tích kết luận cần người xác minh và mô tả tiêu chí chấp thuận.

### 22.1. Phân tích từng phát hiện

| Trường hợp | Điểm review | Hướng quyết định |
| --- | --- | --- |
| Phone Public | Sample chưa đại diện và hạ bảo vệ | Giữ protection, review owner, kiểm tra mẫu negative/positive |
| Address Confidential | Nhãn có thể đúng, nhưng thêm consumer mới | Review mục đích, độ chi tiết, người nhận; ưu tiên region/aggregate |
| Appointment Internal | Ngữ cảnh dịch vụ có thể nhạy cảm | Xem khả năng tiết lộ thông tin sức khỏe theo loại dịch vụ và bên nhận |
| OCR Public | False negative do chữ viết tay | Không chấp thuận; đánh giá pixel, OCR coverage và review |
| Aggregate Restricted | Có thể là quá bảo vệ, nhưng nhóm nhỏ đáng lo | Xem kích thước nhóm, liên kết, nguồn và điều kiện hạ nhãn |
| Raw OCR trong log | Enforcement drift | Sửa logger và xử lý log đã phát sinh |
| Staging test_only | Nhãn môi trường không làm dữ liệu vô danh | Chuyển sang synthetic hoặc quy trình dữ liệu thật có kiểm soát |
| Confidence trên 0,9 | Điểm model chưa bảo đảm calibration/coverage | Không áp ngưỡng chung; dùng policy theo rủi ro và hậu kiểm |

### 22.2. Thứ tự xử lý gợi ý

1. **Ưu tiên ngăn rò rỉ đang xảy ra** ở logger và luồng chia sẻ không được phê duyệt.
2. Đánh dấu **proposed downgrade** của phone và OCR cần review với evidence/version.
3. Xác minh khả năng chứa thông tin sức khỏe ở appointment service.
4. Đánh giá quyền và mục đích của analytics trước khi cho nhận địa chỉ gốc.
5. Kiểm tra khả năng tái nhận diện của view tổng hợp, chỉ hạ mức khi có bằng chứng.
6. Đối soát snapshot staging, giảm bản sao và thiết lập lịch kết thúc.
7. Phân tích false negative/positive từ model mới trên mẫu đại diện, rồi mới quyết định auto-accept policy.
8. Kiểm thử downstream và đóng finding theo bằng chứng, không chỉ đổi catalog.

### 22.3. Bằng chứng nghiệm thu

- Có review record gồm asset, taxonomy/model version, source, coverage, reviewer và lý do.
- Các trường đề xuất hạ bảo vệ không tự thay đổi quyền hay phát dữ liệu.
- Event, API, analytics và log nhận đúng tập trường cần thiết theo mục đích.
- OCR review có đường xử lý ảnh/chữ viết tay không chắc chắn.
- Tập aggregate được đánh giá khả năng liên kết trước khi quyết định nhãn.
- Test snapshot và mọi bản sao có owner, quyền và retention phù hợp.
- Các finding đã closed có kết quả kiểm thử runtime, không chỉ nhãn cập nhật.

### 22.4. Câu hỏi tự kiểm tra

1. Vì sao confidence 0,95 không tự chứng minh dự đoán đúng 95%?
2. Sự khác nhau giữa proposed label, approved label và effective protection?
3. Nếu chỉ review những trường scanner đánh positive, có đo recall đáng tin được không?
4. Khi nào nên chuyển một dự đoán thành NEEDS_EVIDENCE thay vì REJECTED?
5. Tại sao một bản ảnh OCR không tìm thấy PII chưa đủ để coi Public?
6. Vì sao reviewer cần xem lineage và bản sao chứ không chỉ tên cột?
7. Khi nào bắt buộc cần second reviewer hoặc đơn vị chuyên trách?
8. Một kết quả review đã approved có nghĩa log/export/runtime đã tuân thủ chưa?
9. Cần kiểm tra những gì khi classifier được thay model version?
10. Làm sao bảo vệ dữ liệu nhạy cảm trong reviewer console và audit history?

## 23. Checklist thực hành

Trước khi kết luận một nhóm kết quả phân loại có thể được sử dụng, tự kiểm tra:

- **Danh tính tài sản:** đúng hệ thống, môi trường, schema/file version và field path.
- **Taxonomy:** category, sensitivity, identifiability, purpose và retention được phân biệt.
- **Chất lượng scanner:** có model/rule version, coverage, score semantics và giới hạn đã biết.
- **Bằng chứng:** có provenance, mẫu được phép và lịch sử review, không tạo bản sao thừa.
- **Ngữ cảnh nghiệp vụ:** chủ dữ liệu xác nhận mục đích, tập trường và người nhận.
- **Rủi ro:** các kết quả hạ nhãn, dữ liệu nhạy cảm, bất đồng hoặc scan thiếu được review thích hợp.
- **Thẩm quyền:** người duyệt và bước adjudication phù hợp, quyết định có lý do.
- **Hành vi tạm:** không tự hạ bảo vệ, mở người nhận, thay retention hoặc ngắt tác vụ quan trọng ngoài policy.
- **Thực thi:** API, event, log, export, cache, backup, test và xóa dữ liệu được đối soát.
- **Đóng finding:** có reverify, evidence, chính sách/phiên bản và phạm vi chưa kiểm tra được nêu rõ.
- **Theo dõi liên tục:** sampling, drift, phản hồi reviewer và kiểm thử khi thay đổi hệ thống.

## 24. Tổng kết

**Review classification result** không phải thao tác đơn giản “chấp thuận nhãn của mô hình”. Đây là bước **quản trị chất lượng, quyền, mục đích và rủi ro** nằm giữa phát hiện tự động với chính sách bảo vệ dữ liệu thực tế. Kết quả phải có asset identity, taxonomy, provenance, confidence được hiểu đúng, coverage và version để người có thẩm quyền ra quyết định.

Quy trình đáng tin cậy là **phân loại tự động → kiểm tra điều kiện/độ bất định → review theo rủi ro → phê duyệt hoặc hiệu chỉnh có bằng chứng → đồng bộ policy → xác minh API/log/bản sao/retention → giám sát và cải thiện classifier**. Mục đích cuối cùng là không để **nhãn dự đoán sai hoặc thiếu chứng cứ** dẫn đến thu thập, chia sẻ hoặc lưu giữ dữ liệu vượt nhu cầu, đồng thời duy trì tính đúng đắn và khả năng sẵn sàng của những dữ liệu thật sự cần cho tác vụ được phép.

