# False positive trong phân loại dữ liệu tự động: nhận diện, đo lường và giảm cảnh báo nhầm

**False positive (dương tính giả, cảnh báo nhầm)** trong phân loại dữ liệu tự động xảy ra khi hệ thống **đánh dấu một đối tượng là có đặc điểm nhạy cảm hoặc vi phạm chính sách trong khi sự thật đối tượng không thuộc lớp đang được phát hiện**. Ví dụ, công cụ Data Loss Prevention (DLP) phát hiện một chuỗi giống số thẻ thanh toán trong tài liệu hướng dẫn dùng dữ liệu giả và kết luận tài liệu chứa thông tin thẻ thật; hoặc engine gắn `RESTRICTED` cho một báo cáo đã được duyệt công khai vì nhầm mã sản phẩm với số định danh.

Bài thuộc chương **Phân loại tự động** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Mục tiêu không chỉ là làm bộ phát hiện “ít báo động hơn”, mà là **giảm cảnh báo sai mà không làm tăng rủi ro bỏ sót dữ liệu nhạy cảm**, trong các luồng kiểm kê, gắn nhãn, giới hạn thu thập/chia sẻ, masking, log, retention, xóa và quản lý bản sao trên toàn vòng đời.

> **Kết quả mong đợi:** Người học phân biệt false positive với false negative; tính precision, recall, false-positive rate; giải thích tác động của tỷ lệ xuất hiện dữ liệu nhạy cảm; xây bộ đánh giá có ground truth; lựa chọn threshold/rule và quy trình review; rồi kiểm thử thay đổi mà không biến việc giảm cảnh báo thành nới lỏng bảo vệ dữ liệu.

## 1. Một false positive thực sự là gì?

Giả sử công cụ phân loại quét một tài liệu `product-demo.pdf` và đánh nhãn `FINANCIAL_CARD_DATA` vì có chuỗi gồm các nhóm chữ số được trình bày giống số thẻ. Người review xác nhận đây là **mã giả trong ví dụ đào tạo** và không có dữ liệu chủ thẻ thật. Nếu mục tiêu classifier là phát hiện **dữ liệu thẻ thanh toán thật**, đây là một false positive.

Tuy nhiên, cần định nghĩa rõ **đối tượng và lớp đích** trước khi kết luận:

- Nếu rule chỉ hỏi “văn bản có *chuỗi khớp mẫu* không?”, kết quả match có thể đúng về mặt cú pháp.
- Nếu policy hỏi “tài liệu có *dữ liệu thanh toán cần hạn chế* không?”, match có thể là dương tính giả về mặt phân loại.
- Nếu một tài liệu chứa cả mã giả và một số tài khoản thật ở trang khác, kết luận “tài liệu nhạy cảm” vẫn có thể đúng dù một match cụ thể là sai.
- Nếu tài liệu đã công bố nhưng vẫn có dữ liệu cá nhân, trạng thái `PUBLISHED` không tự chứng minh nhãn thấp là phù hợp.

**False positive luôn tương đối với nhãn đích và ground truth đã được xác định.** Không có ground truth đáng tin cậy, việc gọi một cảnh báo là “nhầm” chỉ là đánh giá sơ bộ.

### Mức độ phát hiện khác nhau

| Cấp đo | Đối tượng được đánh giá | Ví dụ |
| --- | --- | --- |
| **Match/span-level** | Một chuỗi hoặc vùng dữ liệu được phát hiện. | Một cụm chữ số có thực sự là thông tin tài khoản không? |
| **Field-level** | Một trường hay cột trong dataset. | Cột `reference_code` có dữ liệu tài chính nhạy cảm không? |
| **Record-level** | Một hàng/tài liệu/event cụ thể. | Ticket hỗ trợ có chứa thông tin tài chính cá nhân không? |
| **Asset-level** | Một file, bảng, bucket hoặc tập tài liệu. | Workbook có chứa sheet nhạy cảm nào không? |
| **Policy-action level** | Hành động thực thi có đúng không? | Có nên chặn việc xuất tài liệu cho đối tác không? |

Một file chứa hàng trăm số giống số tài khoản có thể sinh hàng trăm alert match-level, nhưng chỉ là **một file cần review**. Đánh giá theo đơn vị nào phải được nhất quán khi báo cáo KPI và chọn threshold.

## 2. False positive khác false negative ra sao?

Hai sai lầm là hai hướng khác nhau:

- **False positive (FP):** Hệ thống báo “có dữ liệu cần hạn chế” trong khi thực tế không có lớp đích được định nghĩa.
- **False negative (FN):** Hệ thống không báo “có dữ liệu cần hạn chế” trong khi thực tế có.

Ví dụ trong cổng upload hợp đồng:

| Tình huống | Thực tế | Classifier dự đoán | Kết quả |
| --- | --- | --- | --- |
| File chứa thông tin cá nhân cần bảo vệ | Positive | Positive | **True positive (TP)** |
| File mẫu giả không chứa lớp nhạy cảm đích | Negative | Positive | **False positive (FP)** |
| File scan có số định danh thật nhưng OCR bỏ sót | Positive | Negative | **False negative (FN)** |
| File hướng dẫn không có dữ liệu nhạy cảm đích | Negative | Negative | **True negative (TN)** |

**Giảm false positive bằng cách luôn dự đoán “an toàn” sẽ làm false negative tăng mạnh.** Điều đó có thể giảm số ticket review nhưng không đáp ứng mục đích bảo vệ dữ liệu.

Ngược lại, gắn `RESTRICTED` cho mọi file có thể giảm bỏ sót ở một số tình huống, nhưng làm tắc chia sẻ, chậm xử lý và khiến người dùng tìm cách né hệ thống. Mục tiêu là **hiệu quả kiểm soát tổng thể**, không tối ưu một con số đơn lẻ.

## 3. Confusion matrix và các chỉ số cần hiểu

Với một lớp nhạy cảm cụ thể, mô hình hai nhãn **positive/negative** tạo ma trận:

| | Thực tế positive | Thực tế negative |
| --- | ---: | ---: |
| **Dự đoán positive** | TP — phát hiện đúng | FP — báo nhầm |
| **Dự đoán negative** | FN — bỏ sót | TN — không báo đúng |

Các công thức quan trọng:

```text
Precision = TP / (TP + FP)
Recall = TP / (TP + FN)
False Positive Rate (FPR) = FP / (FP + TN)
False Discovery Rate (FDR) = FP / (TP + FP) = 1 - Precision
Specificity = TN / (TN + FP) = 1 - FPR
F1 = 2 * Precision * Recall / (Precision + Recall)
```

- **Precision:** Trong các đối tượng hệ thống đã cảnh báo, bao nhiêu phần trăm thật sự thuộc lớp nhạy cảm?
- **Recall:** Trong các đối tượng thật sự nhạy cảm, hệ thống phát hiện được bao nhiêu?
- **FPR:** Trong các đối tượng thực tế âm tính, bao nhiêu phần trăm bị báo nhầm?
- **FDR:** Trong các cảnh báo positive, phần nào là cảnh báo nhầm? Đây là chỉ số rất gần với **khối lượng review vô ích**.
- **Specificity:** Trong các đối tượng âm tính, tỷ lệ được cho qua đúng.
- **F1:** Giá trị tổng hợp precision và recall, hữu ích trong một số đánh giá nhưng **không thay thế chi phí rủi ro nghiệp vụ**.

**Lưu ý mẫu số:** FPR không phải `FP / tổng số alert`; biểu thức ấy là FDR. Khi báo cáo “tỷ lệ false positive 10%”, phải ghi rõ mẫu số và cấp đánh giá.

Nếu mẫu số bằng 0, không nên tự điền 100% hoặc 0% mà không giải thích; đánh dấu **không xác định trong tập đo hiện tại** và bổ sung đánh giá phù hợp.

## 4. Ví dụ số liệu: vì sao FPR 5% vẫn có thể gây rất nhiều cảnh báo nhầm?

Giả sử hệ thống quét **10.000 tài liệu**, trong đó **200 tài liệu thực sự chứa dữ liệu thuộc lớp cần phát hiện**, còn **9.800 tài liệu không chứa**.

Kết quả kiểm chứng:

| Phân loại thực tế | Hệ thống cảnh báo | Hệ thống không cảnh báo | Tổng |
| --- | ---: | ---: | ---: |
| **Có dữ liệu nhạy cảm đích** | TP = 180 | FN = 20 | 200 |
| **Không có dữ liệu nhạy cảm đích** | FP = 490 | TN = 9.310 | 9.800 |
| **Tổng** | 670 | 9.330 | 10.000 |

Tính ra:

```text
Precision = 180 / (180 + 490) = 26,87%
Recall = 180 / (180 + 20) = 90%
FPR = 490 / (490 + 9.310) = 5%
FDR = 490 / (180 + 490) = 73,13%
```

Với **670 cảnh báo**, có **490 cảnh báo nhầm**. Vì dữ liệu nhạy cảm thật chỉ xuất hiện trong **2% tài liệu**, ngay cả FPR tương đối nhỏ cũng tạo số lượng FP lớn trên tập âm tính rất đông. Hiện tượng này liên quan đến **base rate (tỷ lệ xuất hiện thực tế của lớp đích)**.

Nếu đội review chỉ nhìn `Recall = 90%` hoặc `FPR = 5%` mà không nhìn precision và số alert tuyệt đối, họ có thể đánh giá sai gánh nặng vận hành. Đồng thời, **20 FN** là các tài liệu bị bỏ sót có thể gây hậu quả nghiêm trọng.

### Cùng classifier nhưng khác môi trường

Một engine có thể hoạt động tốt trong kho tài liệu KYC, nơi nhiều file thật sự chứa giấy tờ định danh, nhưng precision kém khi dùng để quét kho tài liệu đào tạo hoặc source code chứa nhiều dữ liệu giả.

**Không nên chuyển chỉ tiêu đánh giá từ một dataset sang dataset khác** nếu base rate, ngôn ngữ, định dạng, loại file và mục đích khác nhau.

## 5. Những dạng false positive thường gặp khi phân loại tự động

| Nguồn gây cảnh báo nhầm | Ví dụ | Nguyên nhân |
| --- | --- | --- |
| **Regex quá rộng** | Chuỗi mã đơn khớp mẫu số tài khoản. | Chỉ kiểm tra hình dạng, bỏ qua bối cảnh. |
| **Dữ liệu giả/test** | Fixture có số giả hoặc email `example.org`. | Detector không phân biệt dữ liệu minh họa với dữ liệu thật. |
| **Thuật ngữ có nhiều nghĩa** | “Account” trong tài liệu kỹ thuật bị hiểu là tài khoản ngân hàng. | Thiếu ngữ cảnh và ngành dữ liệu. |
| **OCR nhận sai** | Chữ và ký hiệu trong ảnh biến thành số giống định danh. | Lỗi nhận dạng, chất lượng scan thấp. |
| **Nhiều bản sao** | Một file được scan ở origin, preview, index và backup. | Một sự kiện nguồn được đếm thành nhiều alert. |
| **Tổ hợp dữ liệu không nhạy cảm** | Số phiên bản và ngày tháng bị ghép thành định danh. | Cách tokenization/normalization không phù hợp. |
| **Quy tắc nguồn lỗi thời** | Mọi file trong thư mục cũ bị coi là “đang xử lý thanh toán”. | Data map và chính sách không theo kịp kiến trúc. |
| **Nhầm ngữ cảnh công bố** | Bảng giá công khai bị gắn `CONFIDENTIAL` chỉ vì có số tiền. | Category Financial bị đồng nhất với classification level. |
| **Sai dữ liệu tham chiếu** | Danh mục cũ đánh dấu mã nội bộ là PII. | Dictionary, mapping và model drift. |
| **Thiếu phân biệt field** | Cột `phone_example` bị coi như `customer_phone`. | Không sử dụng schema, nguồn và owner. |

**Đặc biệt thận trọng:** Không được tạo một rule “bỏ qua mọi file có chữ *test*” vì attacker hoặc người dùng có thể cố ý đặt tên file như vậy để né DLP. Context dùng để giảm cảnh báo nhầm phải dựa trên nguồn, policy và bằng chứng đáng tin cậy.

## 6. Sự khác biệt giữa chuỗi khớp mẫu và phân loại đúng về nghiệp vụ

DLP scanner thường dùng **phát hiện dấu hiệu (signal)**, ví dụ một chuỗi giống số thẻ, email, số tài khoản hoặc dữ liệu nhận dạng. Signal không tự là quyết định cuối cùng.

Có thể xem xét nhiều tầng:

1. **Pattern:** chuỗi trông giống định danh tài chính không?
2. **Validation:** có thỏa mãn định dạng, độ dài, checksum hoặc quy tắc số định danh tương ứng không?
3. **Context:** nằm cạnh từ khóa “số thẻ”, “khách hàng”, “thanh toán”, hay trong ví dụ “mã giả”?
4. **Source metadata:** đến từ database giao dịch thật, hợp đồng, file test hoặc tài liệu đào tạo đã được kiểm soát?
5. **Record evidence:** trong file có nhiều tín hiệu nhất quán, dữ liệu tài chính liên quan và ID nguồn hay không?
6. **Policy and purpose:** lớp đang bảo vệ là “PAN thực”, “dữ liệu tài chính liên quan cá nhân” hay mọi chuỗi có hình dạng thẻ?

**Checksum/validation có thể giảm false positive về cú pháp, nhưng không chứng minh chuỗi là dữ liệu thật.** Một chuỗi giả vẫn có thể đúng checksum; một số định danh thật có thể bị OCR làm sai checksum và tạo FN. Cần đánh giá theo tập dữ liệu và threat model, không dùng một quy tắc duy nhất.

### Ví dụ: phát hiện theo lớp thay vì chỉ regex

```text
Candidate signal:
  looks_like_payment_card_number = true

Additional evidence:
  format_validation = passed
  source_class = approved_synthetic_fixture
  context = "Example input only"
  associated_real_customer = not_observed

Decision:
  do not automatically claim "real cardholder data"
  keep candidate metadata for review if policy requires
  apply document handling rules based on verified context
```

Thông tin `approved_synthetic_fixture` phải được tạo từ một quy trình có quyền và kiểm tra, **không được tin lời khẳng định tùy ý từ filename hoặc người upload**.

## 7. False positive ở từng mức xử lý và tác động của nó

Hệ thống phân loại có thể dùng nhãn để **chỉ cảnh báo**, **yêu cầu duyệt**, **tự động chặn** hoặc **cô lập dữ liệu**. Cùng một FP có hậu quả rất khác nhau.

| Hành động tự động | Hậu quả khi FP | Kiểm soát giảm tác động |
| --- | --- | --- |
| Ghi cảnh báo quan sát | Noise ở dashboard, log, ticket. | Deduplicate, ưu tiên độ tin cậy, phân nhóm theo asset/owner. |
| Gắn nhãn cao hơn | Data owner phải xử lý, quyền chia sẻ bị thu hẹp. | Label `PENDING_REVIEW`, thời hạn review và quyền tối thiểu cần thiết. |
| Chặn upload | Khách hoặc nhân viên không hoàn thành quy trình hợp lệ. | Thông báo rõ, quyền kháng nghị/review, kênh thay thế được kiểm soát. |
| Chặn xuất dữ liệu | Báo cáo hoặc chứng từ hợp lệ không tới đối tác. | Review có SLA và chính sách ngoại lệ có kiểm toán. |
| Cô lập file | Search/index hoặc workflow không thấy tài liệu. | Cách ly có thời hạn, phân tuyến ưu tiên và theo dõi backlog. |
| Kích hoạt xóa/quarantine dài hạn | Có thể gây mất sẵn sàng, sai vòng đời hoặc mất dữ liệu cần giữ. | Không cho phép quyết định xóa không thể đảo ngược chỉ từ một tín hiệu chưa chắc chắn. |

**Chi phí false positive không chỉ là thời gian xử lý ticket.** Nó có thể làm chậm giao hàng, thanh toán, tuyển dụng, hồ sơ pháp lý hoặc dịch vụ cho người dùng hợp lệ. Một chính sách vận hành tốt cân bằng **confidentiality, integrity, availability**, nhưng không dùng rủi ro gián đoạn làm lý do bỏ qua bảo vệ dữ liệu thật.

## 8. Tách nhãn phát hiện và nhãn chính sách đã được phê duyệt

Một thiết kế hay gặp là classifier ghi thẳng `classification = RESTRICTED` khi phát hiện bất kỳ tín hiệu nào. Điều này khiến người dùng khó biết nhãn do **rule tự động**, **model**, **data owner** hay **reviewer** quyết định.

Nên tách:

| Trường metadata | Ví dụ | Vai trò |
| --- | --- | --- |
| `detected_category` | `FINANCIAL_PAYMENT_SIGNAL` | Loại dấu hiệu classifier thấy. |
| `confidence` | `0.76` | Điểm hoặc độ tin cậy; cần hiệu chuẩn trước khi đọc như xác suất. |
| `classification_candidate` | `RESTRICTED` | Nhãn đề xuất từ engine. |
| `effective_classification` | `CONFIDENTIAL` | Nhãn hiện đang được policy sử dụng. |
| `review_state` | `PENDING` / `APPROVED` / `OVERRIDDEN` | Trạng thái xử lý. |
| `decision_reason` | `EXAMPLE_DATA_CONFIRMED` | Lý do chuẩn hóa, không chứa payload nhạy cảm. |
| `rule_model_version` | `pii-rules-v7` | Truy vết và so sánh sau nâng cấp. |
| `source_record_version` | `28` | Tránh áp kết quả cũ lên nội dung mới. |
| `reviewer_ref` | `review-58` | Tham chiếu quyết định có thẩm quyền. |

**Không nên để classifier tự ý hạ nhãn đã phê duyệt** chỉ vì một lần scan mới không thấy tín hiệu; việc hạ nhãn cần xét nguồn, nội dung đã thay đổi, lý do cũ và quyền phê duyệt.

## 9. Chọn threshold và chính sách theo mức hậu quả

Một mô hình có thể trả điểm `score ∈ [0,1]`; rule engine cũng có thể tổng hợp mức tin cậy từ nhiều dấu hiệu. Threshold là ngưỡng để chuyển từ “ứng viên” sang hành động.

Ví dụ **minh họa**, không phải ngưỡng chuẩn:

| Điểm/điều kiện | Quyết định gợi ý | Lưu ý |
| --- | --- | --- |
| Tín hiệu yếu, dữ liệu không rõ | Ghi nhận ở mức phù hợp; kiểm tra theo mẫu. | Không công khai tự động chỉ vì score thấp. |
| Tín hiệu vừa, hậu quả chặn lớn | Đưa vào review ưu tiên; giữ mức bảo vệ mặc định. | Cần owner và SLA rõ ràng. |
| Tín hiệu mạnh, loại dữ liệu có hậu quả cao | Áp dụng kiểm soát bảo vệ tạm thời hoặc chặn theo policy đã duyệt. | Vẫn cần lối xử lý khi phân loại nhầm. |
| Tín hiệu xung đột hoặc file không quét được | `UNCLASSIFIED_PENDING` hoặc cách ly theo rủi ro. | “Không phát hiện” không đồng nghĩa “an toàn”. |
| Quyết định hạ nhãn/cho phép export công khai | Review nội dung đích và bằng chứng công bố. | Không chỉ dựa vào score. |

Một ngưỡng thấp thường **tăng recall nhưng tăng false positive**; tăng ngưỡng thường **tăng precision nhưng có nguy cơ tăng FN**. Quan hệ chính xác phụ thuộc mô hình, dữ liệu và cách chọn ngưỡng; không nên cam kết mọi thước đo đều cải thiện khi tăng threshold.

### Chi phí kỳ vọng của hai loại sai lầm

Có thể đánh giá đơn giản:

```text
Expected error cost =
    FP_count * average_FP_cost
  + FN_count * average_FN_cost
  + review_cost
  + other_operational_risks
```

Đây là khung ra quyết định, không phải công thức đầy đủ cho an toàn dữ liệu. Một FN đơn lẻ liên quan bí mật truy cập hoặc giấy tờ nhận dạng có thể gây hậu quả không tuyến tính; yêu cầu pháp lý cũng có thể đặt **ràng buộc tối thiểu về bảo vệ** không được đánh đổi chỉ vì tổng chi phí dự kiến nhỏ hơn.

## 10. Xây ground truth đủ tin cậy để đo FP

Để biết điều gì là cảnh báo nhầm, cần **bộ dữ liệu đã được xác minh (ground truth)** phù hợp với nhãn đích, phiên bản policy và ngữ cảnh sử dụng.

### 10.1. Định nghĩa tiêu chí trước khi gán nhãn mẫu

Ví dụ mục tiêu: “phát hiện tài liệu chứa **dữ liệu tài khoản thanh toán có thể liên kết với người hoặc giao dịch thực**, cần xử lý theo chính sách”. Điều này khác với mục tiêu “tìm bất kỳ chuỗi nào có cấu trúc giống số tài khoản”.

Viết hướng dẫn reviewer cho các trường hợp:

- Tài liệu dùng dữ liệu giả và đánh dấu rõ ràng.
- Tài liệu đã redaction đúng và chỉ còn mã tham chiếu.
- Tài liệu có nhiều trang, một trang chứa thông tin thật.
- PDF scan có OCR mơ hồ hoặc lớp text không khớp ảnh.
- Record có dữ liệu nhạy cảm nhưng đã được phép chia sẻ ở một phạm vi nhất định.
- Nội dung nhiều ngôn ngữ, có dấu, viết tắt hoặc không theo mẫu.

Nhãn ground truth cần đánh giá **nội dung và lớp đích**, còn quyền chia sẻ hợp lệ là **quyết định chính sách bổ sung**. Không đồng nhất “được phép xử lý” với “không có dữ liệu nhạy cảm”.

### 10.2. Lấy mẫu đúng để đo

Không chỉ lấy 50 alert bị người dùng phàn nàn rồi suy ra FPR toàn hệ thống. Cần lấy mẫu **cả positive và negative**, theo:

- Data source: production DB, tài liệu PDF/Office, ticket, log, event, warehouse.
- Ngôn ngữ và định dạng: tiếng Việt, tiếng Anh, ảnh scan, text extraction, file mã hóa.
- Nhóm dữ liệu: tài chính, định danh, liên hệ, hồ sơ hợp đồng.
- Độ tin cậy/điểm score và thời điểm phát hiện.
- Mức ảnh hưởng nếu chặn sai hoặc bỏ sót.
- Tenant/đơn vị/nhà cung cấp trong giới hạn được phép.

**Stratified sampling** giúp kiểm tra nhóm hiếm/quan trọng, nhưng muốn ước lượng chỉ số tổng thể phải lưu trọng số hoặc đưa ra cách tính phù hợp với phân bố thực tế. Một tập đã cố tình cân bằng positive/negative không phản ánh base rate production; precision đo trên tập ấy có thể cao hơn thực tế.

### 10.3. Review có kiểm soát và giải quyết bất đồng

- Người review có năng lực và quyền phù hợp; không gửi dữ liệu nhạy cảm cho người không có nhu cầu.
- Có **quy tắc ra quyết định**, ví dụ hai reviewer độc lập cho mẫu khó và quy trình adjudication khi bất đồng.
- Giữ lý do chuẩn hóa, guideline version và dấu vết phê duyệt; tránh chép toàn bộ nội dung thật vào bảng đánh giá.
- Nếu không đủ căn cứ, dùng nhãn **`UNKNOWN` / `NEEDS_ADJUDICATION`**, không ép thành negative để giảm FP.
- Đặt thời hạn và quyền cho các mẫu đánh giá. Ưu tiên dữ liệu tổng hợp/synthetic khi đủ phản ánh hành vi hệ thống; nếu phải dùng dữ liệu thật, áp dụng quy trình được duyệt.

Ground truth có thể lỗi thời khi taxonomy hoặc mục đích thay đổi. Những quyết định review cũ không nên được coi là “đúng vĩnh viễn” cho model mới và dữ liệu mới.

## 11. Những cách giảm false positive mà vẫn giữ recall

### 11.1. Tăng chất lượng rule theo bối cảnh

Thay vì một regex cho toàn bộ file, kết hợp:

- **Đúng kiểu trường:** `payment_ref` khác `bank_account_number`; có schema thì dùng schema.
- **Validation phù hợp:** độ dài, checksum, cấu trúc cụ thể của loại dữ liệu.
- **Context window:** những từ xung quanh, tiêu đề cột, loại tài liệu và vị trí phát hiện.
- **Nguồn đáng tin:** data catalog/approved sandbox khác với filename tự khai báo.
- **Tương quan nhiều dấu hiệu:** dữ liệu phải xuất hiện trong cấu trúc hỗ trợ giả thuyết, không chỉ một chuỗi đơn lẻ.
- **Mức xử lý:** một tài liệu cần review một lần thay vì gửi hàng trăm alert cho từng số trùng.

Một rule phức tạp hơn không tự động tốt hơn: cần kiểm thử **regression trên true positive**, nhất là các trường hợp hiếm và khó nhận dạng.

### 11.2. Phân loại nhiều tầng

Dùng pipeline có thể hiểu như:

```mermaid
flowchart TD
    A["Dữ liệu / file / record đầu vào"] --> B["Xác định loại nguồn và schema"]
    B --> C["Scanner tìm tín hiệu ứng viên"]
    C --> D["Validation + context + source metadata"]
    D --> E["Tính candidate label, score và bằng chứng tối thiểu"]
    E --> F{"Đủ điều kiện xử lý tự động?"}
    F -- "Không" --> G["Human review theo quyền và mức tác động"]
    F -- "Có" --> H["Quyết định policy đã phê duyệt"]
    G --> H
    H --> I["Label hiệu lực và biện pháp bảo vệ"]
    I --> J["Phản hồi đã xác minh / metrics"]
    J --> K["Tuning + regression test"]
    K --> C
```

Nên **tách detector khỏi policy engine**. Detector trả evidence/score; policy quyết định chặn, cho phép, cách ly hay yêu cầu review dựa trên mức nhạy cảm, hành động và hậu quả.

### 11.3. Deduplication không phải thay đổi classifier

Nếu một tài liệu tạo nhiều alert ở bản gốc, thumbnail/OCR, email attachment và backup, deduplication có thể giảm **số ticket** mà không thay đổi TP/FP theo từng đối tượng được quét.

Cần có `asset_id`, lineage, version, content fingerprint phù hợp và quy tắc correlation. Không dùng hash hoặc phép gộp thiếu kiểm soát khiến nhiều record nhạy cảm khác nhau bị coi là cùng một sự kiện và bị bỏ sót.

### 11.4. Allowlist/exception đúng giới hạn

Một số kho hoặc mẫu dữ liệu tổng hợp được tổ chức **chính thức phê duyệt** có thể có ngoại lệ. Nhưng ngoại lệ nên:

- Có **phạm vi hẹp**: asset, field, tenant, nguồn và mục đích cụ thể.
- Có người phê duyệt, lý do, ID và ngày hết hạn/review.
- Không tạo lối bỏ qua cho người dùng tự gắn tag “demo”.
- Được kiểm thử lại khi thay schema hoặc môi trường.
- Không ngăn phát hiện dữ liệu nhạy cảm **mới được đưa vào** cùng nguồn.

**Tránh allowlist toàn bộ thư mục hoặc tài khoản quản trị** chỉ vì đã xuất hiện nhiều false positive trong quá khứ.

## 12. Score, confidence và calibration

Một classifier có thể trả `score = 0.85`, nhưng không nên diễn giải tự động rằng “85% khả năng tài liệu là nhạy cảm”. Nhiều score chỉ là **điểm xếp hạng** chưa được hiệu chuẩn.

**Calibration** đánh giá xem nhóm dự đoán với một mức xác suất có tần suất positive thực tế gần mức đó không, trên phân bố dữ liệu phù hợp. Ví dụ, nếu mô hình được hiệu chuẩn tốt, các mẫu được báo xác suất khoảng 0,8 thường có tỷ lệ positive gần mức ấy trong tập kiểm tra đại diện; không phải mọi mẫu có score 0,8 đều chắc chắn đúng 80%.

Khi chọn threshold:

1. Lập tập validation đại diện, có ground truth độc lập.
2. Vẽ/so sánh **precision–recall** và khối lượng alert theo ngưỡng; xét FPR tại các điểm quan trọng.
3. Xác định ràng buộc recall hoặc số FN cho nhóm dữ liệu có hậu quả cao.
4. Chọn ngưỡng theo chi phí, khả năng review và yêu cầu chính sách; có thể khác theo nguồn/nhóm dữ liệu.
5. Kiểm thử trên tập holdout, bảo đảm dữ liệu trùng/bản sao không lọt từ train sang test.
6. Theo dõi lại sau triển khai vì base rate và dữ liệu có thể đổi.

**Đừng tuning trên test set rồi công bố test set ấy là đánh giá độc lập.** Việc liên tục sửa rule dựa trên cùng dữ liệu cuối cùng sẽ làm chỉ số lạc quan giả tạo.

## 13. Human-in-the-loop: review false positive đúng cách

Review thủ công là một phần của quy trình bảo vệ, không phải chức năng “bỏ chặn” tùy ý.

### Đầu vào reviewer nên thấy

- ID tài sản và mục đích đã khai báo.
- Nguồn đã xác minh, loại dữ liệu và mức ảnh hưởng.
- Vị trí match hoặc đoạn trích **được giới hạn/mask hợp lý**.
- Nhãn ứng viên, score, rule/model version, loại hành động đang bị chặn.
- Quyết định đã từng có, nhưng phải thể hiện độ mới và phạm vi hiệu lực.

Reviewer không cần tải toàn bộ file nhạy cảm nếu một đoạn/field đủ để xác minh. Với trường hợp cần xem bản gốc, quyền phải được cấp theo nhiệm vụ và ghi nhận theo chính sách.

### Kết quả review không chỉ là “bỏ qua”

| Quyết định | Ý nghĩa | Bước tiếp theo |
| --- | --- | --- |
| `TRUE_POSITIVE` | Có dữ liệu thuộc lớp cần bảo vệ. | Giữ/áp dụng biện pháp phù hợp; xác nhận nhãn và scope. |
| `FALSE_POSITIVE` | Không thuộc lớp đích theo guideline hiện hành. | Điều chỉnh nhãn/alert trong phạm vi duyệt, lưu mã lý do. |
| `PARTIALLY_CORRECT` | Match sai nhưng tài liệu vẫn nhạy cảm vì lý do khác. | Review theo record/asset; không hạ nhãn chỉ vì một match sai. |
| `NEEDS_MORE_EVIDENCE` | Chưa thể kết luận. | Duy trì bảo vệ phù hợp và chuyển review có thẩm quyền. |
| `POLICY_EXCEPTION` | Dữ liệu nhạy cảm thật nhưng có điều kiện xử lý/chia sẻ được duyệt. | Giữ đúng nhãn nội dung; áp dụng ngoại lệ theo mục đích và thời hạn. |

**False positive khác policy exception.** Một tài liệu thực sự chứa PII nhưng được chia sẻ hợp pháp cho nhà xử lý không nên bị ghi nhầm là FP; đó là trường hợp kiểm soát có thể cho phép hành động trong phạm vi nhất định.

### Chống lạm dụng quy trình override

- Phân quyền người có thể kết luận và người có thể bỏ chặn.
- Có lý do/phiên bản/ID record và bằng chứng review tối thiểu.
- Giới hạn thời hạn và phạm vi ngoại lệ.
- Có cơ chế rà soát các thay đổi hàng loạt và các quyết định hạ nhãn.
- Khi nội dung record đổi, ngoại lệ trước có thể hết hiệu lực.
- Có đường kháng nghị khi chặn sai để giảm hành vi né hệ thống.

## 14. Tích hợp với record-level label và ABAC

Nhiều hệ thống tách:

1. **Detection result:** `possible_personal_data`.
2. **Candidate label:** `CONFIDENTIAL`.
3. **Effective label:** nhãn áp dụng theo review/policy.
4. **Authorization decision:** người gọi có được đọc, sửa, tải hoặc chia sẻ record không?
5. **Data projection:** trường nào thật sự cần được trả ra?

Ví dụ một record đang chờ review:

```json
{
  "record_id": "doc_0a91",
  "tenant_id": "tenant_north",
  "detector": {
    "category": "FINANCIAL_PAYMENT_SIGNAL",
    "score": 0.81,
    "rule_version": "finance-v7",
    "source_record_version": 14
  },
  "classification_candidate": "RESTRICTED",
  "effective_classification": "CONFIDENTIAL",
  "review_state": "PENDING",
  "handling_flags": ["EXPORT_REVIEW_REQUIRED"]
}
```

Trong giai đoạn chờ review, **quyền thực tế** phải tuân thủ chính sách bảo vệ tạm thời phù hợp; ví dụ cờ `EXPORT_REVIEW_REQUIRED` có thể chặn export mà không cần tự ghi đè toàn bộ nhãn đã được data owner phê duyệt.

**Không để payload từ client tự ghi `review_state=FALSE_POSITIVE` hoặc `effective_classification=PUBLIC`.** Quyết định thay đổi nhãn phải qua dịch vụ có quyền và có kiểm tra record version, tenant và reviewer.

## 15. Pseudocode xử lý false positive an toàn

Một thiết kế tham khảo:

```text
function classifyAndDecide(recordId, actor, requestedAction):
    record = loadRecordWithVerifiedTenant(recordId, actor)
    contentVersion = record.version
    currentPolicy = loadApprovedLabelPolicy()

    signals = detectCandidateSignals(record.content, currentPolicy.detectors)
    evidence = buildMinimalEvidence(signals, record.schema, record.origin)
    candidate = scoreAndClassify(evidence)

    if record.version != contentVersion:
        return RETRY_WITH_CURRENT_VERSION

    saveCandidateAtomically(record.id, contentVersion, candidate, evidence.references)

    decision = evaluatePolicy(
        actor=actor,
        action=requestedAction,
        tenant=record.tenant,
        effectiveLabel=record.effectiveLabel,
        candidate=candidate,
        reviewState=record.reviewState,
        businessPurpose=actor.verifiedPurpose
    )

    if decision.requiresReview:
        enqueueReview(record.id, contentVersion, candidate.ruleVersion)
        return RESTRICT_OR_PENDING_ACCORDING_TO_APPROVED_POLICY

    return enforceApprovedDecision(decision)
```

Pseudocode không định nghĩa sẵn “score thấp thì mở truy cập”. Cần bảo vệ race condition khi **nội dung đổi giữa detection và policy enforcement**; với hệ thống bất đồng bộ, phải bảo đảm kiểm tra version/transaction hoặc cơ chế tương đương để không áp kết quả cũ lên nội dung mới.

### Mẫu cấu hình policy, không phải cấu hình DLP dùng ngay

```yaml
policy_id: data-classification-fp-handling
target_category: FINANCIAL_PAYMENT_SIGNAL
policy_version: 7
decision_unit: document
default_for_unclassified: RESTRICT_AND_REVIEW
candidate_detection:
  methods:
    - schema_context
    - format_validation
    - contextual_pattern
review:
  require_approval_for_downgrade: true
  capture_reason_code: true
  limit_evidence_to_references: true
  invalidate_on_record_change: true
exception:
  scope: asset_and_purpose
  require_owner: true
  require_expiry: true
metrics:
  - precision
  - recall
  - false_positive_rate
  - alert_volume
  - review_backlog
```

Không có threshold cố định trong mẫu vì threshold cần được xác định từ dữ liệu và yêu cầu bảo vệ cụ thể.

## 16. False positive trong PDF, Office và dữ liệu phi cấu trúc

Các tài liệu phi cấu trúc thường chứa **nhiều tầng nội dung**, gây cảnh báo sai hoặc bỏ sót theo cách khác với bảng có schema.

| Định dạng | Nguyên nhân FP | Điểm kiểm tra thêm |
| --- | --- | --- |
| PDF có text layer | Text từ footer/template bị ghép thành mã tài khoản. | Vị trí trang, vùng match, ngữ cảnh và nội dung hiển thị. |
| PDF scan + OCR | OCR nhận chữ thành số giống định danh. | Ảnh gốc, độ tin cậy OCR, bố cục và ảnh có thể nhận diện. |
| DOCX | Comment/Track Changes chứa mã giả từ vòng review. | Xác định lớp đích và quyền chia sẻ; comment cũng có thể nhạy cảm thật. |
| XLSX | Công thức, mẫu dữ liệu hoặc giá trị cache bị hiểu là giao dịch thật. | Sheet ẩn, named range, data source, loại trường và bộ test. |
| PPTX | Speaker notes/template chứa mã định danh ví dụ. | Notes, hidden slides, đối tượng nhúng, metadata. |
| Search index | Một đoạn text được trích từ nhiều phiên bản và báo lặp. | Lineage, version và quyền index. |

**Không xóa kết quả quét chỉ vì nó đến từ “metadata” hoặc “comment”.** Phần đó có thể thực sự chứa dữ liệu cá nhân hoặc bí mật; khi gửi file ra ngoài, nội dung ẩn vẫn có thể bị truy xuất.

Cần đánh giá đồng thời **FP và FN**: OCR sai có thể tạo số giống tài khoản ở chỗ không có (FP), nhưng cũng có thể khiến số thật không còn khớp mẫu (FN).

## 17. False positive trong pipeline và bản sao dữ liệu

Một record đi từ **source DB → CDC → queue → warehouse → export → backup** có thể bị scan nhiều lần. Nếu nguồn được xác minh là không nhạy cảm cho lớp đích, tại sao downstream vẫn cảnh báo?

Một số nguyên nhân:

- Metadata phân loại chưa được truyền hoặc không cùng taxonomy.
- Một phép join ở warehouse tạo tín hiệu mới (có thể là FP hoặc **nhạy cảm thật do kết hợp**).
- Index chứa text OCR khác bản gốc.
- Event replay tạo alert lặp với ID mới.
- Bản copy cũ chưa cập nhật sau khi source được làm sạch.
- Scanner phiên bản mới phân tích format khác scanner trước.
- Data owner xác nhận FP ở nguồn nhưng **không có cơ chế gắn kết kết quả** với bản dẫn xuất.

```mermaid
flowchart LR
    S[("Nguồn + nhãn + version")] --> C["CDC/Event"]
    C --> Q[("Queue / DLQ")]
    Q --> W[("Warehouse")]
    S --> I[("Search/OCR index")]
    S --> B[("Backup")]
    W --> X["Export có kiểm soát"]
    S --> R["Review result + evidence"]
    R --> P["Policy registry"]
    P --> C
    P --> I
    P --> W
```

**Không truyền “FP” như giấy miễn kiểm soát vô thời hạn.** Một quyết định false positive cần gắn với **class đích, record version, policy version, source evidence và thời hạn/phạm vi hiệu lực**. Khi dữ liệu đổi, phát hiện mới có thể trở thành TP.

Nên ưu tiên correlation ID, lineage và content version để tránh ticket lặp, nhưng vẫn quét và thực thi policy ở nơi nhận nếu có nội dung hay rủi ro mới.

## 18. Tác động tới minimization, retention và xóa dữ liệu

### 18.1. Giảm false positive không đồng nghĩa thu thêm dữ liệu

Một cách dễ mắc lỗi là yêu cầu **toàn bộ hồ sơ khách, ảnh định danh hoặc request body** để classifier biết “đây là thông tin thật”. Việc đó có thể làm classifier tốt hơn trên một số mẫu nhưng mở rộng thu thập và bản sao nhạy cảm không cần thiết.

Trước khi thêm trường, cân nhắc:

- Có thể dùng **metadata nguồn đáng tin** thay cho payload thô?
- Có thể dùng **trường đã có** hoặc dữ liệu đã được rút gọn?
- Có thể xác nhận với data owner qua **tham chiếu asset/field**?
- Có thể chỉ review **đoạn cần thiết** trong kho có phân quyền?
- Có thể dùng bộ dữ liệu synthetic và mẫu đã được duyệt khi tuning?
- Mục đích, nơi xử lý, quyền, retention của dữ liệu dùng để đánh giá đã được quyết định chưa?

### 18.2. Retention cho bằng chứng review

Bằng chứng xác minh một FP có thể cần lưu để audit rule/model, nhưng không có nghĩa được giữ **nguyên file nhạy cảm vô thời hạn**. Có thể lưu:

```json
{
  "classification_event_id": "cls_048",
  "asset_ref": "doc_8c20",
  "target_category": "FINANCIAL_PAYMENT_SIGNAL",
  "verdict": "FALSE_POSITIVE",
  "reason_code": "APPROVED_SYNTHETIC_EXAMPLE",
  "rule_version": "finance-v7",
  "source_version": 14,
  "review_ref": "rev_221"
}
```

Các ID vẫn có thể liên kết với cá nhân, vì vậy hồ sơ review cũng cần **classification, quyền truy cập, retention và quy trình xóa**. Khi cần lưu một tập lỗi để cải tiến mô hình, cần xác định riêng mục đích và thời hạn; không mặc định copy mọi tài liệu production vào “training bucket”.

### 18.3. Nhãn sai có thể làm vòng đời sai

Một false positive có thể chuyển file nghiệp vụ bình thường sang vùng quarantine quá lâu; một nhãn sai cũng có thể khiến job retention áp dụng quy tắc không phù hợp. Không nên **xóa không thể đảo ngược** dựa hoàn toàn vào một dự đoán nhãn chưa xác minh.

Ngược lại, một quyết định sửa FP không được tự xóa những bản lưu phải giữ theo nghĩa vụ hợp lệ. **Classification, purpose, retention và deletion là các metadata có liên quan nhưng không đồng nhất.**

## 19. Tối ưu False Positive qua vòng đời mô hình/rule

Một chu trình vận hành có thể gồm:

1. **Baseline:** xác định mục tiêu phát hiện, đơn vị đo và dữ liệu đại diện.
2. **Đo FP/FN:** tính confusion matrix, precision, recall, FPR và số alert theo nguồn/nhóm.
3. **Nhóm nguyên nhân:** regex, context, nguồn, OCR, duplicate, nhãn reviewer, policy mismatch.
4. **Đề xuất cải tiến:** sửa rule, validation, threshold, routing hoặc dedup.
5. **Regression test:** giữ bộ TP quan trọng và các FP đã xác minh; thêm mẫu khó và mẫu âm tính.
6. **Shadow/canary:** chạy bản mới ở chế độ quan sát hoặc với phạm vi kiểm soát trước khi bật chặn đại trà.
7. **Review kết quả:** đánh giá metric, hậu quả vận hành và quyền riêng tư.
8. **Phát hành/rollback:** version hóa rule/model, có cách quay lại khi FN/FP tăng bất thường.
9. **Theo dõi drift:** so sánh phân bố nguồn, score, số alert, tỷ lệ override và dữ liệu mới.

### Kiểm thử hồi quy ví dụ

```text
Given:
  A = approved synthetic document with matching number-shaped strings
  B = real sensitive document in controlled test corpus
  C = scanned image containing sensitive data in approved test corpus
  D = ordinary order reference without financial details

Expect:
  A -> no unreviewed claim of real financial data
  B -> positive and protected according to policy
  C -> flagged or routed to review if inspection cannot be trusted
  D -> negative or a documented low-risk candidate, based on rules

Also test:
  same asset scanned in origin, OCR and index -> review deduplicated
  source content changes -> prior FP exception no longer blindly applies
  model version changes -> tracked regression and rollback decision
```

Tập test cần dùng synthetic hoặc nguồn được phê duyệt; không lưu dữ liệu nhạy cảm trực tiếp vào test log hoặc tài liệu đào tạo.

## 20. Vận hành KPI: đo được bao nhiêu báo động sai?

| KPI | Cách tính/quan sát | Ý nghĩa |
| --- | --- | --- |
| **Precision theo lớp đích** | TP / (TP + FP) trên tập được kiểm chứng đại diện. | Chất lượng các cảnh báo gửi đến reviewer. |
| **Recall theo lớp đích** | TP / (TP + FN). | Nguy cơ bỏ sót cần giữ dưới kiểm soát. |
| **FPR theo nguồn** | FP / (FP + TN) của từng nguồn. | Nơi rule đang báo nhầm nhiều trên tập negative. |
| **Absolute FP volume** | Số FP/tuần hoặc trên mỗi N tài liệu. | Gánh nặng vận hành thực tế. |
| **Alert-to-unique-asset ratio** | Số cảnh báo / số tài sản khác nhau. | Mức độ duplicate do nhiều bản sao/match. |
| **Review turnaround time** | Thời gian từ cảnh báo tới quyết định đã xác minh. | Tác động tới availability và SLA của workflow. |
| **Override rate** | Tỷ lệ bị reviewer sửa nhãn/decision. | Tín hiệu chất lượng, nhưng không thay được ground truth. |
| **Disagreement rate** | Tỷ lệ reviewer bất đồng trên mẫu kiểm tra. | Độ rõ ràng của guideline, chất lượng nhãn dữ liệu. |
| **Missed-sensitive incidents** | Trường hợp dữ liệu nhạy cảm thật bị bỏ sót trong nguồn có kiểm chứng. | Tác động quan trọng mà precision cao có thể che khuất. |
| **Drift/regression** | Thay đổi precision, recall, FPR và volume giữa phiên bản. | Xác định chính sách/model mới có tốt hơn hay không. |

**Không lấy “số nhân viên bấm false positive” làm FPR chính thức**: những cảnh báo không được mở, những tài liệu không bị alert và sai sót của reviewer đều ảnh hưởng mẫu số. Cần nguồn ground truth/cơ chế lấy mẫu đã mô tả.

### Khi nào cần cảnh báo vận hành?

- Tỷ lệ hoặc số alert tăng mạnh sau đổi schema, OCR, thư viện hoặc rule.
- Một tenant/nhóm file phát sinh phần lớn FP, làm chậm review phần quan trọng.
- Tỷ lệ hạ nhãn không có lý do tăng cao.
- Review backlog khiến tài liệu hợp lệ bị chặn quá lâu.
- Shadow evaluation cho thấy FP giảm nhưng FN ở nhóm dữ liệu nhạy cảm cao tăng.
- Các bản export hoặc search index có quyết định nhãn không nhất quán với nguồn.

Đặt ngưỡng và SLA theo năng lực, tác động nghiệp vụ và yêu cầu nội bộ thay vì sao chép một giá trị mặc định.

## 21. Sai lầm thường gặp khi xử lý false positive

**“False positive càng ít thì càng an toàn.”** Nếu giảm bằng cách nới ngưỡng quá mức, số FN có thể tăng. An toàn phải xét cả hai hướng và hậu quả của chúng.

**“FPR 1% nghĩa là 99% alert đều đúng.”** Sai. Precision phụ thuộc tỷ lệ positive thực tế và cấu hình kiểm thử, như ví dụ số học ở trên.

**“Người dùng báo nhầm nên gỡ nhãn ngay.”** Người dùng không nhất thiết biết toàn bộ nội dung ẩn hoặc yêu cầu chính sách. Phải xác minh theo mục đích và lớp đích.

**“Match sai nghĩa là tài liệu không nhạy cảm.”** Một match có thể sai nhưng tài liệu vẫn chứa thông tin nhạy cảm thật ở vùng khác.

**“Có chữ ‘test’ trong filename nên không cần DLP.”** Đây có thể là đường né kiểm soát; chỉ tin metadata nguồn đã được chứng thực và phạm vi ngoại lệ hẹp.

**“Override tất cả tài liệu của người gửi này.”** Ngoại lệ quá rộng có thể làm bỏ sót dữ liệu thật về sau. Dùng owner, mục đích, asset version và expiry.

**“Tuning trên 100 alert đã được review là đủ.”** Thiếu negative không được cảnh báo, thiếu những trường hợp bỏ sót và có thể sai phân bố production.

**“Score 0.90 có nghĩa đúng 90%.”** Chỉ có thể diễn giải như xác suất khi score đã được hiệu chuẩn và đánh giá phù hợp.

**“Giữ toàn bộ file production để huấn luyện classifier.”** Mở rộng dữ liệu nhạy cảm và người có quyền truy cập; cần minimization, giới hạn purpose và retention.

**“Một bản gốc FP thì mọi bản dẫn xuất cũng FP.”** Các phép join, OCR, edit và thêm attachment có thể đổi nội dung; quyết định phải xét đúng phiên bản và phạm vi.

## 22. Case study: DLP báo nhầm trên kho hóa đơn và tài liệu đào tạo

**Bối cảnh:** Một doanh nghiệp quét cả kho `finance-invoices` và `training-materials` để tìm **dữ liệu tài chính cần bảo vệ**. Hai nguồn có hàng chục nghìn file PDF/DOCX/XLSX. Bộ scanner mới dựa chủ yếu trên regex cho các chuỗi dạng số tài khoản và số thẻ.

Sau rollout, nhiều file đào tạo bị `RESTRICTED`; nhân viên không tải được tài liệu học, queue review tăng. Đội bảo mật muốn thêm ngoại lệ `path startsWith "/training/"` cho toàn bộ kho. Đồng thời, một số scan PDF thật có chất lượng ảnh kém.

### Nhiệm vụ

1. Viết định nghĩa **positive/negative** theo đúng lớp đích; phân biệt match-level với document-level.
2. Giải thích **ba nguyên nhân FP** có khả năng xảy ra và **hai cơ chế FN** cần kiểm tra.
3. Dùng confusion matrix 10.000 tài liệu trong mục 4 để tính precision, recall, FPR và tổng số false alerts.
4. Đề xuất phương án giảm FP mà **không bỏ qua toàn bộ thư mục training**.
5. Thiết kế hướng review cho một file có mã giả và một file có dữ liệu thật nhưng được phép gửi cho bên xử lý.
6. Thiết kế metadata verdict và cách hết hiệu lực khi file thay đổi hoặc được nhân bản.
7. Đặt kế hoạch regression/shadow testing trước khi bật policy blocking mới.
8. Chỉ ra dữ liệu nào cần giữ trong hồ sơ review và các bản sao nào cần quản lý retention.

### Hướng giải tham khảo

- **Positive**: tài liệu thực sự chứa thông tin tài chính trong phạm vi chính sách đã định; **negative**: không chứa. Một regex khớp không tự làm tài liệu positive.
- FP có thể do fixture/mẫu số giả, OCR ghép chữ số sai, regex thiếu ngữ cảnh, hoặc cùng một bản sao bị đếm nhiều lần. FN có thể do OCR bỏ sót, định dạng không hỗ trợ, file mã hóa và ngưỡng quá cao.
- Với số liệu mục 4: precision khoảng **26,87%**, recall **90%**, FPR **5%**, có **490 FP** trên **670 alert**. Đây là đánh giá theo *document-level*, không phải số dòng regex.
- Kết hợp nguồn test **được quản lý và phê duyệt**, context, validation, rule/model version, dedup theo asset/version và human review. Không dùng filename/path bất kỳ làm điều kiện bỏ qua tuyệt đối.
- File có mã giả đã xác minh có thể được ghi `FALSE_POSITIVE` cho đúng lớp đích; file chứa dữ liệu thật nhưng được chia sẻ hợp lệ **vẫn là TP**, và xử lý chia sẻ bằng policy/exception có phạm vi.
- Verdict phải gắn với `asset_id`, `source_version`, `target_category`, `rule_version`, `review_ref`, reason và thời hạn khi cần. Tệp thêm nội dung mới phải được phân loại lại.
- Chạy bộ regression có TP khó, file scan ảnh, PDF nhiều lớp và negative đã xác minh; triển khai shadow trước, so recall/precision/FPR, khối lượng review và tác động tới người dùng.
- Lưu metadata/bằng chứng tối thiểu, không mặc định trích toàn bộ file thật sang tập huấn luyện. Inventory phải có bản OCR, index, cache, alert log, file export, backup và bản review có quyền.

## 23. Checklist trước khi thay đổi quy tắc phân loại

- [ ] Đã định nghĩa chính xác **target class** và đơn vị đo (match, field, record, asset hoặc action).
- [ ] Đã phân biệt **false positive, false negative, policy exception và declassification**.
- [ ] Confusion matrix được tính trên tập có ground truth đủ chất lượng, không chỉ các alert bị phàn nàn.
- [ ] Đã báo cáo precision, recall, FPR/FDR với **mẫu số rõ**, cùng số alert tuyệt đối.
- [ ] Đã xem xét base rate theo từng nguồn, định dạng, ngôn ngữ và nhóm dữ liệu.
- [ ] Có đánh giá nhóm dữ liệu có hậu quả FN cao và ràng buộc bảo vệ tối thiểu.
- [ ] Đã tìm nguyên nhân FP: regex, context, dữ liệu giả, OCR, duplication, drift và mapping.
- [ ] Rule/threshold/exception có phạm vi hẹp, người sở hữu, version và quy trình hết hiệu lực.
- [ ] Classifier chỉ đề xuất nhãn; hạ nhãn hoặc bỏ chặn phải qua policy/quy trình được duyệt.
- [ ] Trường hợp không quét được/thiếu bằng chứng không bị mặc định thành “an toàn”.
- [ ] Reviewer có quyền cần thiết, thấy bằng chứng tối thiểu và có cơ chế giải quyết bất đồng.
- [ ] Đã kiểm thử source/record version và ngăn worker cũ ghi đè nhãn mới.
- [ ] Đã kiểm tra ảnh hưởng tới API, export, search index, queue, DLQ, backup và các bản dẫn xuất.
- [ ] Không thu thập thêm PII hoặc giữ toàn bộ file gốc chỉ để giảm FP nếu không có mục đích, quyền và thời hạn.
- [ ] Có regression set, holdout, shadow/canary, theo dõi drift và đường rollback.
- [ ] Có chỉ số tác động vận hành: backlog review, thời gian chặn sai, nhu cầu hỗ trợ người dùng.
- [ ] Có khả năng giải trình về thay đổi rule/model/decision mà không đưa raw data nhạy cảm vào log.

## 24. Tổng kết thực hành

False positive không chỉ là **lỗi mô hình**: nó là một sự kiện có thể ảnh hưởng **gắn nhãn, phân quyền, chia sẻ, tính sẵn sàng và vòng đời dữ liệu**. Để xử lý đúng:

1. Định nghĩa rõ *điều gì đang được phát hiện*, ở *cấp đối tượng nào* và *theo nguồn ground truth nào*.
2. Đo **precision/recall/FPR và số FP thực tế**, luôn xét base rate và rủi ro FN.
3. Tìm nguyên nhân từ **rule, context, OCR, schema, nguồn, duplicate, drift** trước khi nới ngưỡng.
4. Đưa **review/exception** vào quy trình có quyền, phạm vi, version, thời hạn và dấu vết.
5. Kết nối quyết định đã xác minh với **classification, minimization, data map, retention, log, bản sao và xóa**, không biến verdict FP thành giấy miễn bảo vệ cho toàn bộ dữ liệu tương lai.

Một hệ thống phân loại tự động hữu ích không phải hệ thống **không còn alert**, mà là hệ thống **phát hiện đáng tin cậy, xử lý cảnh báo nhầm có kiểm soát và không làm mất khả năng bảo vệ dữ liệu nhạy cảm thật**.

