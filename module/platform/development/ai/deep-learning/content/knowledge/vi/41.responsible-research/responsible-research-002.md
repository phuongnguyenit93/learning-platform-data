# Bảo vệ thông tin nhận dạng và giảm ghi nhớ dữ liệu nhạy cảm

Mô hình học sâu học từ dữ liệu, nhưng dữ liệu huấn luyện có thể chứa thông tin nhận dạng trực tiếp, thuộc tính nhạy cảm hoặc những chi tiết hiếm đủ để nhận ra một cá nhân. Ngay cả khi đã xóa tên và địa chỉ, tổ hợp thuộc tính như độ tuổi, khu vực, thời điểm, nghề nghiệp hoặc một sự kiện hiếm vẫn có thể giúp liên kết bản ghi với một người cụ thể. Trong một số trường hợp, mô hình còn ghi nhớ các mẫu huấn luyện bất thường và có thể tiết lộ một phần chúng qua đầu ra.

Bảo vệ quyền riêng tư vì vậy cần được thực hiện xuyên suốt vòng đời nghiên cứu: xác định mục đích và căn cứ xử lý dữ liệu; thu thập tối thiểu; khử định danh; kiểm soát truy cập; chia tập dữ liệu không rò rỉ; huấn luyện có kiểm soát; kiểm toán khả năng ghi nhớ; giới hạn lưu trữ và xử lý yêu cầu xóa. Chỉ che tên hoặc mã hóa file không giải quyết toàn bộ rủi ro.

Bài học phân biệt dữ liệu cá nhân, dữ liệu nhạy cảm, định danh trực tiếp và quasi-identifiers; làm rõ khác biệt giữa khử định danh, giả danh và ẩn danh; giải thích nguy cơ tái nhận dạng, ghi nhớ và trích xuất dữ liệu từ mô hình. Bài cũng giới thiệu Differential Privacy (DP), DP-SGD, privacy accounting, kiểm thử membership inference và canary audit, cùng các giới hạn của dữ liệu tổng hợp và federated learning.

Mục tiêu không phải loại bỏ mọi khả năng suy luận về cá nhân trong mọi hoàn cảnh. Mục tiêu là xác định rõ threat model, giảm lượng dữ liệu và khả năng tiết lộ xuống mức phù hợp, đo lường rủi ro còn lại, và ghi lại quyết định để nghiên cứu có thể kiểm tra và tái lập.

Bài học thuộc chương **Trách nhiệm nghiên cứu** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt định danh trực tiếp, quasi-identifiers, dữ liệu cá nhân và dữ liệu nhạy cảm.
2. Xây dựng threat model cho dữ liệu, pipeline huấn luyện và model endpoint.
3. Áp dụng data minimization, purpose limitation và kiểm soát quyền truy cập.
4. Phân biệt masking, de-identification, pseudonymization và anonymization.
5. Phân tích nguy cơ tái nhận dạng khi kết hợp nhiều nguồn dữ liệu.
6. Thiết kế split và deduplication để tránh leakage giữa các cá nhân.
7. Giải thích vì sao mô hình có thể ghi nhớ bản ghi hiếm hoặc dữ liệu duy nhất.
8. Mô tả Differential Privacy và phân biệt record-level với user-level privacy.
9. Giải thích DP-SGD, gradient clipping, noise addition và privacy accounting.
10. Đánh giá membership inference, extraction và memorization bằng kiểm thử có kiểm soát.
11. Nhận diện giới hạn của synthetic data, federated learning và encryption.
12. Thiết kế quy trình quản trị dữ liệu, lưu trữ, xóa và phản ứng sự cố.
13. Cân bằng privacy, utility, fairness và khả năng tái lập nghiên cứu.

## 1. Quyền riêng tư trong nghiên cứu học sâu

Quyền riêng tư không chỉ là vấn đề bảo mật file. Một hệ thống học sâu có nhiều điểm có thể làm lộ dữ liệu:

- Form, API hoặc thiết bị thu thập dữ liệu.
- Raw files, metadata, annotation và log.
- Data lake, object storage và feature store.
- Notebook, cache, temporary files và experiment tracker.
- Training process, checkpoints và optimizer states.
- Model weights, embeddings và vector databases.
- Prediction API, confidence scores và debug endpoints.
- Báo cáo, hình minh họa, demo và bộ dữ liệu chia sẻ.

Một dữ liệu được bảo vệ ở storage nhưng bị in vào notebook output, log hoặc exception message vẫn có thể bị tiết lộ. Một model đã được export cũng có thể lưu giữ thông tin thống kê hoặc chi tiết hiếm từ training set.

### 1.1. Threat model

Threat model mô tả tài sản cần bảo vệ, đối tượng có thể truy cập, khả năng của họ và hậu quả nếu dữ liệu bị tiết lộ.

Ví dụ, một nghiên cứu phân loại ảnh y tế có thể xét:
- Người dùng nội bộ chỉ được xem ảnh đã khử định danh.
- Nhà nghiên cứu được truy cập tập train theo vai trò.
- Dịch vụ inference chỉ được nhận input và trả output giới hạn.
- Người dùng bên ngoài có thể gửi nhiều truy vấn đến endpoint.
- Checkpoint được chia sẻ cho đối tác có thể bị phân tích offline.
- Bản sao lưu có thể tồn tại sau khi bản chính bị xóa.

Không cần giả định mọi người dùng đều có ý đồ xấu. Threat model giúp nhận diện cả lỗi vận hành, cấu hình nhầm, chia sẻ nhầm và truy vấn lạm dụng.

### 1.2. Tài sản và hậu quả

| Tài sản | Ví dụ rủi ro |
|---|---|
| Raw records | Lộ tên, ảnh khuôn mặt, giọng nói, địa chỉ |
| Linkage key | Ghép mã giả danh về danh tính thật |
| Labels/metadata | Tiết lộ chẩn đoán hoặc thuộc tính nhạy cảm |
| Training checkpoints | Lộ dữ liệu qua memorization hoặc access không phù hợp |
| Embeddings | Có thể hỗ trợ linkage, membership hoặc attribute inference |
| Model endpoint | Truy vấn lặp để suy luận thông tin |
| Logs/reports | Lộ input, output, token hoặc ví dụ hiếm |

Threat model cần được cập nhật khi thay đổi nguồn dữ liệu, người nhận model, API exposure hoặc mục đích nghiên cứu.

## 2. Dữ liệu nhận dạng và dữ liệu nhạy cảm

### 2.1. Định danh trực tiếp

Định danh trực tiếp là trường có thể nhận ra một người một cách tương đối trực tiếp trong bối cảnh dữ liệu, ví dụ:
- Họ tên.
- Email hoặc số điện thoại.
- Số giấy tờ định danh.
- Địa chỉ chi tiết.
- Mã khách hàng có thể tra ngược.
- Ảnh khuôn mặt hoặc giọng nói nhận dạng được.

Việc một trường có nhận dạng trực tiếp hay không còn phụ thuộc bối cảnh và nguồn đối chiếu.

### 2.2. Quasi-identifiers

Quasi-identifiers là các thuộc tính có thể không nhận dạng một người khi đứng riêng, nhưng tổ hợp của chúng có thể làm điều đó.

Ví dụ:
- Năm sinh + quận/huyện + nghề nghiệp.
- Ngày khám + cơ sở y tế + loại dịch vụ hiếm.
- Thời gian sự kiện + vị trí gần đúng + thiết bị.
- Mã bưu chính + nhóm tuổi + giới hạn thời gian.

Xóa tên và email nhưng giữ toàn bộ quasi-identifiers không bảo đảm dữ liệu đã an toàn.

### 2.3. Dữ liệu nhạy cảm

Dữ liệu nhạy cảm là thông tin có thể gây tổn hại đáng kể nếu bị lộ hoặc sử dụng sai mục đích. Tùy bối cảnh và luật áp dụng, nhóm này có thể gồm:
- Thông tin sức khỏe và sinh trắc học.
- Thông tin tài chính hoặc tài khoản.
- Thông tin trẻ em.
- Quan điểm, niềm tin hoặc thuộc tính riêng tư khác.
- Hồ sơ vị trí, hành vi hoặc quan hệ cá nhân.

Một dữ liệu không trực tiếp định danh vẫn có thể nhạy cảm. Ngược lại, một định danh trực tiếp cũng cần bảo vệ ngay cả khi nội dung đi kèm không thuộc nhóm nhạy cảm.

### 2.4. Nội dung tự do và dữ liệu đa phương thức

PII có thể xuất hiện trong những trường không được thiết kế như định danh:
- Văn bản tự do trong ghi chú hoặc ticket.
- Khuôn mặt, bảng tên, biển số hoặc giấy tờ trong ảnh.
- Giọng nói, tên riêng hoặc địa chỉ được đọc trong audio.
- Chữ trên ảnh chụp màn hình.
- Timestamp, GPS và EXIF metadata.
- Node attributes hoặc edge labels trong graph.

Pipeline phải kiểm tra nội dung và metadata, không chỉ tên cột trong bảng.

## 3. Data minimization và purpose limitation

### 3.1. Thu thập tối thiểu

Data minimization yêu cầu chỉ thu thập và giữ những trường cần thiết cho mục đích nghiên cứu đã xác định.

Trước khi thu thập, hỏi:
- Mô hình thực sự cần trường này để học hay đánh giá?
- Có thể dùng thuộc tính tổng hợp hoặc ít chi tiết hơn không?
- Có thể bỏ timestamp chính xác và chỉ giữ ngày/tuần?
- Có thể crop vùng ảnh không liên quan?
- Có thể xử lý tại thiết bị rồi chỉ gửi feature cần thiết?
- Có thể dùng dữ liệu công khai hoặc dữ liệu tổng hợp đã đánh giá rủi ro?

Không nên thu thập thêm dữ liệu “để dành cho nghiên cứu sau” khi chưa có mục đích và quyền xử lý phù hợp.

### 3.2. Purpose limitation

Mỗi tập dữ liệu cần có mục đích sử dụng được mô tả rõ. Dữ liệu thu thập cho một mục đích không tự động được dùng cho mục đích khác.

Ví dụ, ảnh thu thập để kiểm tra chất lượng sản phẩm không mặc nhiên được dùng để nhận diện nhân viên hoặc phân tích hành vi. Việc đổi mục đích có thể cần đánh giá lại quyền xử lý, sự đồng ý, thông báo, rủi ro và quy định áp dụng.

### 3.3. Consent và căn cứ xử lý

Sự đồng ý là một cơ chế quan trọng trong nhiều nghiên cứu, nhưng không phải lúc nào cũng là căn cứ duy nhất hoặc phù hợp cho mọi bối cảnh. Nhóm nghiên cứu cần xác định căn cứ xử lý hợp lệ theo quy định áp dụng, cung cấp thông tin minh bạch và tôn trọng quyền của chủ thể dữ liệu.

Không suy diễn rằng dữ liệu đã được cung cấp cho tổ chức thì có thể dùng tùy ý để train model. Cần kiểm tra phạm vi cho phép, thời hạn, mục đích, đối tượng nhận dữ liệu và điều kiện chia sẻ.

### 3.4. Data inventory

Mỗi dataset nên có inventory tối thiểu:
- Dataset ID và owner.
- Nguồn, thời điểm và phương thức thu thập.
- Mục đích và phạm vi sử dụng.
- Loại dữ liệu cá nhân/nhạy cảm.
- Số người hoặc entity, số bản ghi.
- Cách khử định danh và vị trí giữ linkage key.
- Người/nhóm có quyền truy cập.
- Retention period và deletion procedure.
- Dataset versions và downstream models sử dụng nó.

Inventory giúp nhóm nghiên cứu biết dữ liệu nào đang tồn tại và model/checkpoint nào có thể chịu ảnh hưởng khi có yêu cầu xóa.

## 4. Khử định danh, giả danh và ẩn danh

Các thuật ngữ này không đồng nghĩa.

### 4.1. Masking hoặc redaction

Masking thay thế hoặc che một phần trường dữ liệu, ví dụ thay email bằng chuỗi [EMAIL_REMOVED] hoặc che một vùng ảnh.

Masking hữu ích để giảm lộ thông tin trong log và báo cáo, nhưng thường không đủ để biến một dataset thành anonymous. Phần còn lại có thể vẫn nhận dạng được hoặc có thể khôi phục từ bản gốc.

### 4.2. De-identification

De-identification là tập hợp các biện pháp giảm khả năng liên kết dữ liệu với cá nhân:
- Bỏ direct identifiers.
- Generalize quasi-identifiers.
- Giảm độ chính xác của timestamp/location.
- Crop hoặc blur vùng ảnh.
- Loại bỏ metadata không cần thiết.
- Kiểm soát linkage với dữ liệu ngoài.

Đây là quá trình đánh giá theo threat model, không phải một phép biến đổi đơn lẻ.

### 4.3. Pseudonymization

Pseudonymization thay định danh thật bằng mã giả danh. Ví dụ, patient ID được thay bằng research ID.

Liên kết giữa mã giả danh và danh tính thật vẫn có thể tồn tại qua bảng mapping hoặc khóa bí mật. Vì vậy:
- Tách linkage key khỏi research dataset.
- Giới hạn người được truy cập key.
- Mã hóa và quản lý key riêng.
- Ghi log truy cập.
- Xác định quy trình thu hồi hoặc rotate key.

Pseudonymized data vẫn có thể là dữ liệu cá nhân vì có khả năng tái liên kết.

Hash không khóa của email, số điện thoại hoặc ID có entropy thấp không phải giải pháp giả danh an toàn: kẻ tấn công có thể thử dictionary hoặc brute-force. Khi cần token ổn định, keyed HMAC với key được bảo vệ tốt hơn hash thường, nhưng vẫn phải quản lý mapping và rủi ro linkage.

### 4.4. Anonymization

Anonymization hướng tới làm cho cá nhân không còn có thể được nhận dạng một cách hợp lý trong bối cảnh và với nguồn dữ liệu đối chiếu có thể dự kiến. Không thể chỉ nhìn dataset đã xóa tên để kết luận là anonymous.

Khả năng ẩn danh phụ thuộc:
- Độ hiếm của bản ghi.
- Quasi-identifiers còn lại.
- Kích thước và phân bố nhóm.
- Nguồn dữ liệu bên ngoài.
- Khả năng liên kết theo thời gian.
- Công nghệ và thông tin mới xuất hiện.

Nếu rủi ro tái nhận dạng vẫn đáng kể, nên tiếp tục coi dữ liệu là dữ liệu cá nhân và giữ biện pháp bảo vệ tương ứng.

### 4.5. So sánh

| Biện pháp | Thay đổi gì? | Có thể khôi phục/liên kết? | Bảo đảm ẩn danh? |
|---|---|---|---|
| Masking | Che một phần giá trị | Có thể, tùy bản gốc/context | Không |
| De-identification | Giảm identifiers và linkage clues | Có thể còn rủi ro | Không tự động |
| Pseudonymization | Thay ID thật bằng mã giả | Có nếu còn key/mapping | Không |
| Anonymization | Giảm khả năng nhận dạng trong threat model | Không nên còn đường liên kết hợp lý | Phải đánh giá theo bối cảnh |

## 5. Tái nhận dạng và linkage attack

Một attacker có thể kết hợp dataset nghiên cứu với nguồn khác để suy ra danh tính.

Ví dụ minh họa:
- Dataset A giữ năm sinh, khu vực và ngày sự kiện.
- Dataset B công khai lịch sự kiện hiếm theo ngày và địa điểm.
- Một bản ghi trong A chỉ phù hợp với một người trong B.

Từng trường riêng lẻ có thể không phải định danh trực tiếp, nhưng tổ hợp làm nhóm ứng viên nhỏ đi.

### 5.1. K-anonymity

Một dataset đạt k-anonymity nếu mỗi tổ hợp quasi-identifiers xuất hiện trong ít nhất k bản ghi. Điều này giảm khả năng phân biệt một bản ghi trong nhóm dựa trên các quasi-identifiers đã chọn.

Giới hạn:
- Không bảo vệ trước mọi nguồn dữ liệu ngoài.
- Nhóm có thể chứa cùng một sensitive attribute.
- Kết quả phụ thuộc cách chọn quasi-identifiers và generalization.
- Không ngăn suy luận thuộc tính nếu nhóm quá đồng nhất.

### 5.2. L-diversity và t-closeness

L-diversity bổ sung yêu cầu đa dạng giá trị sensitive attribute trong nhóm tương đương để giảm một số attribute disclosure risks.

T-closeness so sánh phân phối sensitive attribute trong nhóm với phân phối toàn cục theo một khoảng cách đã chọn.

Các khái niệm này hữu ích trong một số bảng dữ liệu có cấu trúc, nhưng không tự giải quyết mọi rủi ro trong ảnh, văn bản tự do, embedding hoặc dữ liệu đa phương thức.

### 5.3. Kiểm thử linkage

Một quy trình đánh giá có thể:
1. Xác định quasi-identifiers còn lại.
2. Chọn nguồn đối chiếu có thể truy cập trong threat model.
3. Đo tỷ lệ bản ghi có nhóm ứng viên nhỏ.
4. Kiểm tra bản ghi hiếm và subgroup.
5. Thử linkage trên dữ liệu kiểm thử được phép.
6. Điều chỉnh generalization, suppression hoặc aggregation.
7. Ghi lại residual risk và quyết định chia sẻ.

Chỉ dùng nguồn dữ liệu và dữ liệu thử nghiệm đã được phê duyệt; không thử nhận dạng lại người thật ngoài phạm vi nghiên cứu được phép.

## 6. Khử định danh dữ liệu trong pipeline

Khử định danh nên diễn ra càng sớm càng tốt sau khi dữ liệu được thu thập hợp lệ. Không nên để raw identifiers đi qua mọi notebook, cache và experiment tracker.

Một pipeline mẫu:

~~~mermaid
flowchart TD
    A[Thu thập có kiểm soát] --> B[Raw zone hạn chế truy cập]
    B --> C[Validate schema và scan PII]
    C --> D[Redact hoặc pseudonymize]
    D --> E[Generalize quasi-identifiers]
    E --> F[Review và privacy assessment]
    F --> G[Research dataset]
    G --> H[Split theo person/entity]
    H --> I[Train và evaluate]
    I --> J[Privacy audit model/checkpoint]
    J --> K[Chia sẻ theo quyền được duyệt]
~~~

### 6.1. Redaction trong log

Log nên dùng allowlist các trường cần thiết. Không log raw input, raw prompt, email, số điện thoại, token xác thực hoặc toàn bộ record khi chỉ cần request ID và metric.

Ví dụ minh họa redaction cơ bản cho log text:

~~~python
import re

EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)
PHONE_PATTERN = re.compile(r"\b(?:\+?\d[\d .()-]{7,}\d)\b")

def redact_obvious_identifiers(text):
    text = EMAIL_PATTERN.sub("[EMAIL_REMOVED]", text)
    text = PHONE_PATTERN.sub("[PHONE_REMOVED]", text)
    return text
~~~

Regex chỉ phát hiện một số định dạng phổ biến. Nó có thể bỏ sót tên, địa chỉ, số giấy tờ, ngôn ngữ khác, OCR errors, dữ liệu viết cách hoặc thông tin nhận dạng trong ngữ cảnh. Không dùng đoạn code này như bộ DLP hoàn chỉnh; cần schema-aware validation, detector phù hợp ngôn ngữ và human review cho dữ liệu rủi ro cao.

### 6.2. Pseudonymous identifiers bằng HMAC

Nếu cần nối các bản ghi cùng một entity mà không lưu ID gốc trong research table, có thể tạo token bằng keyed HMAC:

~~~python
import hashlib
import hmac

def pseudonymous_id(raw_identifier, secret_key):
    normalized = raw_identifier.strip().casefold().encode("utf-8")
    return hmac.new(
        secret_key,
        normalized,
        hashlib.sha256,
    ).hexdigest()
~~~

Key phải được cấp từ secret manager/KMS hoặc hệ thống quản lý khóa được phê duyệt, không hard-code vào source code, notebook hay dataset. Mọi hệ thống dùng cùng key có thể liên kết các bản ghi; do đó cần giới hạn scope, quản lý rotation và không chia sẻ key cùng research data. HMAC giảm nguy cơ dictionary attack so với hash không khóa, nhưng không biến dữ liệu thành anonymous.

### 6.3. Ảnh, audio và metadata

Với ảnh:
- Xóa EXIF/GPS nếu không cần.
- Kiểm tra khuôn mặt, bảng tên, biển số, giấy tờ và màn hình.
- Crop/blur vùng nhận dạng theo quy trình đã kiểm thử.
- Kiểm tra cả thumbnail và ảnh dẫn xuất.

Với audio:
- Xác định liệu giọng nói có thể nhận dạng người.
- Phát hiện tên riêng, số điện thoại hoặc địa chỉ được đọc.
- Chỉ giữ đoạn âm thanh cần cho task.
- Không mặc định voice embedding đã ẩn danh.

Với video:
- Xử lý frame và audio track.
- Kiểm tra timestamp, GPS, background và biển số.
- Đánh giá nguy cơ nhận dạng qua nhiều frame liên tiếp.

## 7. Bảo vệ dữ liệu trong storage và quá trình nghiên cứu

### 7.1. Least privilege

Cấp quyền tối thiểu cần thiết:
- Researcher chỉ đọc dataset đã được duyệt.
- Data steward quản lý raw zone và linkage key.
- Training service dùng identity riêng.
- Model reviewer truy cập checkpoint theo thời hạn.
- Người nhận báo cáo chỉ thấy kết quả đã tổng hợp.

Không dùng tài khoản dùng chung cho notebook, storage hoặc model registry nếu có thể cấp danh tính riêng.

### 7.2. Encryption

Encryption at rest và in transit bảo vệ dữ liệu khi lưu và truyền. Tuy nhiên, khi dữ liệu đã được giải mã để training, người hoặc process có quyền truy cập vẫn có thể xem nó. Encryption không ngăn mô hình ghi nhớ dữ liệu.

Cần kết hợp:
- Key management và rotation.
- Phân tách key khỏi data.
- TLS cho truyền tải.
- Secret handling.
- Access logging.
- Kiểm soát export/download.

### 7.3. Notebook, log và experiment tracker

Tránh:
- In nguyên dataframe chứa PII.
- Lưu raw images/audio trong experiment artifacts.
- Đưa identifiers vào run names hoặc tags.
- Ghi prompts và completions có dữ liệu cá nhân.
- Chia sẻ notebook có output nhạy cảm.
- Commit credentials hoặc sample records vào Git.

Nên log dataset version, aggregate metrics, config và opaque sample IDs. Khi cần debug một record, dùng quy trình truy cập có kiểm soát và không đưa nội dung vào báo cáo công khai.

## 8. Retention, deletion và data lineage

### 8.1. Retention period

Mỗi dataset, raw file, derived feature, checkpoint và log cần có thời hạn lưu phù hợp với mục đích và yêu cầu áp dụng.

Không giữ dữ liệu vô thời hạn chỉ vì storage rẻ. Hãy xác định:
- Thời điểm bắt đầu tính retention.
- Ai phê duyệt gia hạn.
- Bản sao nào tồn tại.
- Backup được xóa hoặc hết hạn thế nào.
- Log nào phải giữ cho audit và thời hạn tương ứng.

### 8.2. Deletion workflow

Khi có yêu cầu xóa hoặc hết hạn:
1. Xác minh phạm vi và thẩm quyền yêu cầu.
2. Tìm các bản ghi trong raw/processed datasets.
3. Tìm derived features, caches và copies.
4. Xác định training runs và checkpoints đã sử dụng dữ liệu.
5. Xác định model nào cần đánh giá lại hoặc xử lý theo chính sách.
6. Xóa/expire dữ liệu theo quy trình được phê duyệt.
7. Ghi nhận kết quả, ngoại lệ và backup lifecycle.

### 8.3. Xóa dữ liệu nguồn không tự động xóa ảnh hưởng trong model

Một model đã huấn luyện có thể giữ thông tin thống kê hoặc ghi nhớ chi tiết từ training examples. Xóa file gốc khỏi storage không bảo đảm model đã quên.

Các lựa chọn có thể cần xem xét:
- Retrain từ dataset đã loại bỏ bản ghi.
- Machine unlearning với đánh giá bảo đảm cụ thể.
- Thu hồi model/checkpoint và thay thế phiên bản.
- Hạn chế endpoint hoặc ngừng chia sẻ model.
- Đánh giá residual leakage sau xử lý.

Machine unlearning không tự động có bảo đảm tương đương retraining from scratch. Cần nêu threat model, định nghĩa quên, phương pháp và kiểm thử.

### 8.4. Data lineage

Lưu liên kết giữa:
- Dataset version.
- Preprocessing code/version.
- Train/validation/test split.
- Model checkpoint.
- Training configuration.
- Model registry artifact.
- Downstream deployment.

Lineage giúp xác định những model nào có thể chịu ảnh hưởng từ một bản ghi hoặc dataset cần sửa/xóa.

## 9. Dataset splitting để tránh leakage theo cá nhân

Nếu cùng một người xuất hiện trong train và test, model có thể nhận diện đặc trưng riêng thay vì học quy luật tổng quát. Accuracy test khi đó có thể cao giả tạo.

### 9.1. Group split

Chia theo person/entity:
- Mọi record của một người chỉ nằm trong một split.
- Nếu có household hoặc organization liên quan, cân nhắc group ở cấp phù hợp.
- Với ảnh/video, không chia frame của cùng clip/person sang nhiều split.
- Với audio, không để cùng speaker xuất hiện ở train và test nếu mục tiêu là generalization sang speaker mới.

### 9.2. Temporal split

Với time series, chia theo thời gian để tránh tương lai rò rỉ vào quá khứ. Nếu một cá nhân có nhiều cửa sổ thời gian, cần cân nhắc group và temporal split đồng thời.

### 9.3. Deduplication

Duplicate và near-duplicate có thể xuất hiện do:
- Upload lặp.
- Resize/compression.
- Crop hoặc augmentation được lưu nhầm như bản gốc.
- Nhiều bản ghi chứa cùng một đoạn văn.
- Overlapping windows trong time series.

Deduplicate trước khi split hoặc đảm bảo các nhóm near-duplicate cùng split. Nếu deduplicate sau split, phải kiểm tra không có bản gần giống đi qua ranh giới.

### 9.4. Leakage checklist

- Split theo entity/person khi cần.
- Group cùng clip, speaker, patient, household hoặc source.
- Tách temporal data theo thời điểm.
- Deduplicate exact và near-duplicate.
- Fit normalization/tokenizer/feature selection chỉ trên train khi phù hợp.
- Không dùng test để chọn threshold hoặc tune hyperparameters.
- Ghi split IDs/version để tái lập.

## 10. Vì sao mô hình ghi nhớ dữ liệu nhạy cảm?

Mô hình không chỉ học quy luật tổng quát. Với capacity đủ lớn và training kéo dài, nó có thể ghi nhớ ví dụ riêng biệt, nhất là khi ví dụ:
- Hiếm hoặc duy nhất.
- Có chuỗi token dài, ngẫu nhiên hoặc bất thường.
- Lặp lại nhiều lần.
- Có loss thấp và dễ bị tái tạo.
- Có quan hệ mạnh với target.
- Là outlier mà model fit quá mức.

Memorization không đồng nghĩa model sẽ luôn tiết lộ bản ghi. Nó tạo ra khả năng một số truy vấn, prompt hoặc phân tích weights làm lộ thông tin đã học.

### 10.1. Dữ liệu hiếm có rủi ro cao

Một bản ghi phổ biến có thể khó liên kết với một cá nhân. Một chuỗi duy nhất gồm tên, sự kiện, địa điểm và thời điểm có thể dễ nhận ra hơn. Vì vậy, kiểm tra average metrics là chưa đủ; cần audit các outliers và rare examples.

### 10.2. Lặp dữ liệu

Nếu một bản ghi được lặp nhiều lần, model có thể ghi nhớ mạnh hơn. Deduplication và giới hạn số lần xuất hiện giúp giảm một nguồn rủi ro, nhưng không thay thế DP hoặc privacy audit.

### 10.3. Model size không phải bảo đảm privacy

Model nhỏ hơn có thể giảm capacity trong một số trường hợp nhưng không có bảo đảm rằng nó không ghi nhớ dữ liệu. Một model nhỏ được train trên một record rất hiếm nhiều lần vẫn có thể tiết lộ record đó.

### 10.4. Generalization và privacy không đồng nhất

Generalization tốt trên test không chứng minh không có memorization. Một model có thể dự đoán tốt trên population nhưng vẫn nhớ một vài training examples đặc biệt. Cần đánh giá utility và privacy bằng các phép đo riêng.

## 11. Các kiểu tấn công và rủi ro suy luận

### 11.1. Membership inference

Membership inference cố gắng suy luận một record có thuộc training set hay không, dựa trên model outputs, confidence, loss hoặc các tín hiệu khác.

Rủi ro tăng khi model overfit hoặc có output phân biệt mạnh giữa train và non-train. Nhưng attack success còn phụ thuộc attacker knowledge, shadow data, query access và population.

### 11.2. Model inversion và attribute inference

Model inversion tìm cách suy ra đặc trưng đầu vào hoặc đại diện dữ liệu từ model outputs. Attribute inference suy luận thuộc tính nhạy cảm dựa trên output và thông tin phụ trợ.

Một embedding không tự động an toàn chỉ vì không thể đọc trực tiếp như raw text. Embeddings có thể chứa thông tin về danh tính, nội dung hoặc thuộc tính của người tạo dữ liệu.

### 11.3. Training data extraction

Với generative models, người dùng có thể thử prompt hoặc query để khiến model tái tạo chuỗi đã ghi nhớ. Rủi ro cần chú ý với:
- Văn bản hiếm hoặc có cấu trúc duy nhất.
- Secret/token bị đưa vào training.
- Dữ liệu cá nhân lặp lại.
- Prompt/response có thông tin nhận dạng.
- Model endpoint cho phép truy vấn không giới hạn.

Không đưa secrets hoặc dữ liệu cá nhân không cần thiết vào training với giả định rằng model sẽ không bao giờ phát lại chúng.

### 11.4. Black-box và white-box access

Black-box attacker chỉ thấy output qua API. White-box attacker có weights, gradients hoặc checkpoint. Cùng một model có thể có risk khác nhau theo quyền truy cập. Privacy review phải đánh giá đúng hình thức chia sẻ.

## 12. Differential Privacy

Differential Privacy (DP) cung cấp bảo đảm toán học về mức độ thay đổi phân phối đầu ra của một cơ chế khi thay đổi một đơn vị dữ liệu trong dataset theo định nghĩa adjacency đã chọn.

Trước khi tính privacy budget, phải định nghĩa hai dataset lân cận khác nhau theo kiểu add/remove-one hoặc replace-one. Hai lựa chọn có thể cho mức bảo đảm khác nhau; không so sánh epsilon giữa các báo cáo nếu adjacency và đơn vị bảo vệ không tương thích.

Một cơ chế M là \((\varepsilon,\delta)\)-DP nếu với mọi cặp dataset lân cận D và D' và mọi tập output S:

\[
P[M(D)\in S]
\leq
e^\varepsilon P[M(D')\in S]+\delta.
\]

### 12.1. Diễn giải epsilon và delta

- \(\varepsilon\) điều khiển mức chênh lệch multiplicative giữa hai phân phối output.
- \(\delta\) cho phép một xác suất ngoại lệ nhỏ.
- Với cùng \(\delta\) và các điều kiện khác, epsilon nhỏ hơn thường cho bảo đảm privacy mạnh hơn.
- Privacy budget tích lũy qua nhiều lần sử dụng dữ liệu và nhiều release.

Không có một epsilon “an toàn” chung cho mọi nghiên cứu. Cần đánh giá quy mô population, adjacency unit, sampling, số lần release, threat model và utility.

Delta cũng không nên được sao chép máy móc từ ví dụ code. Hãy chọn delta đủ nhỏ so với quy mô đơn vị được bảo vệ và threat model, ghi rõ lý do chọn; một giá trị mặc định như 1e-5 không phù hợp với mọi population hoặc mọi ứng dụng.

### 12.2. Record-level và user-level DP

Record-level DP bảo vệ sự hiện diện của một record theo định nghĩa adjacency. Nếu mỗi người có nhiều record, record-level DP không tự động bảo vệ toàn bộ sự tham gia của người đó.

User-level DP định nghĩa hai dataset lân cận theo toàn bộ dữ liệu của một user. Điều này thường đòi hỏi:
- Gom records theo user.
- Clip contribution hoặc gradient ở cấp user.
- Sampling users đúng theo accounting assumptions.
- Tính privacy cost theo số user và số rounds.

Phải nêu rõ đơn vị được bảo vệ khi báo epsilon.

### 12.3. DP không giải quyết mọi rủi ro

DP giới hạn mức độ model output phụ thuộc vào sự có mặt của một đơn vị dữ liệu. Nó không bảo đảm:
- Model không suy luận thuộc tính phổ biến từ population.
- Dữ liệu được thu thập hợp lệ.
- Người không có quyền sẽ không truy cập raw files.
- Không có lỗi bảo mật trong pipeline.
- Utility không suy giảm.
- Mọi loại leakage đều biến mất.

DP là một lớp bảo vệ trong threat model cụ thể, cần kết hợp với data governance và access control.

## 13. DP-SGD: clipping và noise

DP-SGD sửa quá trình stochastic gradient descent bằng cách clip per-example gradients và thêm Gaussian noise trước khi cập nhật.

Với gradient của sample i là \(g_i\), clip theo norm bound C:

\[
\bar g_i
=
g_i\cdot
\min\left(1,\frac{C}{\|g_i\|_2}\right).
\]

Sau đó cộng gradients đã clip, thêm noise Gaussian và chuẩn hóa:

\[
\tilde g
=
\frac{1}{B}
\left(
\sum_{i=1}^{B}\bar g_i
+
\mathcal N(0,\sigma^2 C^2 I)
\right),
\]

trong đó:
- B là batch size theo sampling mechanism.
- C là clipping norm.
- \(\sigma\) là noise multiplier.
- I là identity covariance matrix.

Công thức thể hiện dạng tổng quát; implementation cụ thể phải khớp sampling, reduction và accountant của thư viện.

### 13.1. Gradient clipping

Clipping giới hạn ảnh hưởng của một training example lên gradient update. Một example có gradient norm rất lớn sẽ bị giới hạn ở C.

C quá nhỏ có thể làm mất tín hiệu học; C quá lớn làm noise cần thiết lớn hơn theo cùng noise multiplier. Cần chọn bằng validation và privacy/utility analysis, không dùng test để tuning.

### 13.2. Noise addition

Noise làm giảm khả năng phân biệt hai dataset lân cận qua training output. Noise multiplier lớn hơn thường tăng privacy protection nhưng làm gradient noisy hơn và có thể giảm utility.

### 13.3. Sampling rate và số steps

Privacy cost phụ thuộc:
- Sampling rate q.
- Number of optimizer steps.
- Noise multiplier.
- Clipping norm theo cơ chế.
- Adjacency definition.
- Accountant và composition.

Vì vậy, không thể báo epsilon chỉ từ noise multiplier. Cần dùng privacy accountant phù hợp và ghi lại toàn bộ cấu hình.

### 13.4. Utility trade-off

DP-SGD có thể làm:
- Convergence chậm hơn.
- Accuracy/F1 giảm.
- Cần nhiều dữ liệu hoặc tuning khác.
- Khó học lớp hiếm.
- Training nhạy với batch size và clipping norm.

Nên báo cả privacy budget và utility, kèm subgroup metrics để phát hiện tác động không đồng đều.

## 14. PyTorch: minh họa DP-SGD với Opacus

Opacus cung cấp công cụ để chuyển PyTorch model/optimizer/DataLoader sang training với per-sample gradient clipping, noise addition và privacy accounting. API có thể thay đổi theo phiên bản; cần kiểm tra tài liệu tương ứng với version được pin trong project.

~~~python
import torch
import torch.nn as nn
from opacus import PrivacyEngine

model = build_model()
optimizer = torch.optim.SGD(
    model.parameters(),
    lr=0.05,
    momentum=0.9,
)

# Nếu threat model yêu cầu noise từ nguồn ngẫu nhiên mật mã,
# cấu hình secure_mode theo hướng dẫn của phiên bản Opacus đã pin.
privacy_engine = PrivacyEngine()

model, optimizer, private_loader = privacy_engine.make_private(
    module=model,
    optimizer=optimizer,
    data_loader=train_loader,
    noise_multiplier=1.1,
    max_grad_norm=1.0,
)

criterion = nn.CrossEntropyLoss()

for epoch in range(num_epochs):
    model.train()

    for inputs, labels in private_loader:
        optimizer.zero_grad(set_to_none=True)

        logits = model(inputs)
        loss = criterion(logits, labels)
        loss.backward()

        optimizer.step()

delta = 1e-5
epsilon = privacy_engine.get_epsilon(delta=delta)

print({
    "epsilon": epsilon,
    "delta": delta,
})
~~~

Đây là ví dụ khung cho record-level DP trong một thiết lập đơn giản, không phải cấu hình privacy đã được phê duyệt. Ví dụ dùng delta minh họa; cần chọn lại theo population và threat model. Nếu cần secure randomness, kiểm tra và bật secure mode cùng dependency được hỗ trợ bởi phiên bản Opacus đang dùng. Cần xác nhận:
- Mỗi sample có phải là đơn vị adjacency mong muốn không.
- Dataset và sampler có đáp ứng giả định của accountant không.
- DataLoader có được PrivacyEngine thay đổi để dùng sampling phù hợp không.
- Model có layers tương thích với per-sample gradients không.
- Số steps/epochs và noise multiplier đã được tính vào privacy budget chưa.
- Validation/test data có được bảo vệ và sử dụng đúng mục đích không.
- Multi-GPU, gradient accumulation và distributed accounting có được thư viện hỗ trợ đúng không.

Không tự tính epsilon bằng cách nhân noise multiplier với số steps. Dùng accountant của implementation, pin version và lưu privacy report cùng checkpoint.

### 14.1. Theo dõi privacy budget

Mỗi training run cần lưu:
- Adjacency unit: record-level hay user-level.
- Noise multiplier.
- Max gradient norm.
- Sampling rate hoặc sampler configuration.
- Số optimizer steps.
- Delta.
- Epsilon do accountant báo.
- Thư viện, version và accountant type.
- Dataset version và population size.
- Utility metrics và subgroup results.

Khi tiếp tục training từ checkpoint, privacy cost của các bước trước phải được cộng vào tổng budget. Resume không được khởi động lại accountant từ zero nếu vẫn là cùng một privacy process.

## 15. Kiểm toán memorization bằng canary và membership tests

### 15.1. Canary audit

Canary là một chuỗi tổng hợp, không chứa dữ liệu người thật, được tạo riêng để kiểm tra model có ghi nhớ và phát lại một mẫu hiếm hay không.

Một quy trình an toàn:
1. Tạo canary synthetic không chứa secret thật.
2. Ghi lại vị trí, số lần và điều kiện đưa canary vào training.
3. Huấn luyện model trong môi trường kiểm soát.
4. Đánh giá khả năng tái tạo theo protocol được phê duyệt.
5. So sánh giữa model/baseline và cấu hình mitigation.
6. Xóa canary khỏi release artifacts nếu không cần.
7. Báo giới hạn của phép đo.

Canary audit là phép thử có kiểm soát, không chứng minh model không ghi nhớ các record khác.

### 15.2. Membership inference evaluation

Có thể đánh giá attack success bằng:
- ROC-AUC.
- TPR tại FPR thấp.
- Precision/recall theo threat model.
- Calibration của attack score.
- Kết quả theo subgroup và record rarity.

Cần có non-member samples phù hợp với member samples, tránh để distribution shift làm attack score có vẻ mạnh giả tạo.

### 15.3. So sánh train và held-out behavior

Các tín hiệu cảnh báo gồm:
- Train loss thấp hơn held-out loss quá nhiều.
- Confidence hoặc loss phân biệt mạnh member/non-member.
- Model tái tạo chuỗi hiếm.
- Một số records có attribution hoặc likelihood bất thường.
- Endpoint trả output quá chi tiết.

Những tín hiệu này gợi ý cần điều tra, không phải bằng chứng duy nhất của một privacy breach.

### 15.4. Audit trước khi chia sẻ model

Model release nên qua:
- Data provenance review.
- Membership inference assessment phù hợp.
- Canary/memorization checks.
- Prompt/extraction review với generative models.
- Checkpoint/optimizer-state scan.
- Endpoint rate limits và output policy.
- Privacy budget review nếu dùng DP.

## 16. Giảm memorization trong training

Các biện pháp có thể giảm rủi ro:
- Deduplicate exact và near-duplicate records.
- Loại bỏ secrets và identifiers không cần thiết.
- Giảm số lần lặp của rare records.
- Early stopping dựa trên validation.
- Regularization và dropout phù hợp.
- Data augmentation có ý nghĩa.
- Giới hạn epochs khi model overfit.
- Giảm output verbosity hoặc hạn chế endpoint nếu phù hợp.
- Dùng DP-SGD khi cần bảo đảm định lượng.
- Audit model sau mỗi thay đổi training.

Không có biện pháp đơn lẻ nào bảo đảm model không ghi nhớ. Data augmentation hoặc model nhỏ không thay thế privacy analysis.

### 16.1. Xử lý dữ liệu hiếm

Trước training, có thể:
- Tìm bản ghi có tần suất thấp.
- Review nội dung tự do và chuỗi duy nhất.
- Generalize hoặc loại bỏ chi tiết không cần.
- Giảm duplication.
- Kiểm tra ảnh/audio có identifiers trong nền.
- Lưu lý do giữ lại các outliers có giá trị nghiên cứu.

Không xóa toàn bộ lớp hiếm một cách tự động nếu chúng cần cho fairness hoặc an toàn; hãy cân nhắc phương án bảo vệ và utility.

### 16.2. Giới hạn output

Với model endpoint:
- Không trả raw training examples khi không cần.
- Rate-limit truy vấn và giám sát pattern bất thường.
- Hạn chế debug endpoints và log nhạy cảm.
- Kiểm soát access đến embeddings và logits.
- Có cơ chế báo cáo và xử lý yêu cầu xóa/tiết lộ.

Output filtering giảm một số kênh rò rỉ nhưng không phải bảo đảm DP.

## 17. Synthetic data và federated learning có bảo vệ privacy không?

### 17.1. Synthetic data

Synthetic data được tạo từ phân phối học từ dữ liệu gốc. Nó có thể giảm việc chia sẻ raw records, nhưng model sinh dữ liệu có thể ghi nhớ và phát lại training examples.

Trước khi chia sẻ synthetic data:
- Kiểm tra exact/near duplicates.
- Đánh giá membership inference.
- Kiểm tra rare records và outliers.
- So sánh phân phối theo subgroup.
- Kiểm tra attribute disclosure và linkage risk.
- Dùng DP generation nếu cần bảo đảm định lượng.

Synthetic không đồng nghĩa anonymous.

### 17.2. Federated learning

Federated learning giữ raw data tại thiết bị hoặc tổ chức và gửi model updates về server. Điều này giảm nhu cầu tập trung raw data nhưng updates vẫn có thể tiết lộ thông tin qua gradient inversion hoặc membership inference.

Các lớp bảo vệ bổ sung có thể gồm:
- Secure aggregation.
- Client sampling.
- Update clipping.
- Differential privacy ở client hoặc server level.
- Encryption và authenticated transport.
- Giới hạn số rounds và audit access.

Federated learning không tự động là differential privacy.

### 17.3. Secure aggregation

Secure aggregation giúp server nhận tổng hợp updates mà không nhìn thấy update riêng của từng client theo protocol và threat assumptions nhất định. Nó không tự bảo vệ trước mọi collusion, malicious clients, metadata leakage hoặc model output leakage.

Cần mô tả rõ số client tối thiểu, trust assumptions và failure behavior.

## 18. Bảo vệ theo modality

### 18.1. Ảnh và video

Rủi ro:
- Khuôn mặt, biển số, bảng tên.
- EXIF/GPS và background.
- Nội dung phản chiếu trên màn hình.
- Frame liên tiếp làm lộ lịch trình.
- Rare scene có thể nhận dạng địa điểm.

Biện pháp:
- Crop/blur vùng không cần.
- Xóa metadata.
- Kiểm tra frame sampling và clip-level identity.
- Split theo person/camera/site.
- Audit model và embeddings sau train.

### 18.2. Audio

Rủi ro:
- Voice identity.
- Tên riêng, địa chỉ và số tài khoản được nói.
- Background conversation.
- Accent hoặc speaker traits.
- Transcript chứa nội dung nhạy cảm.

Biện pháp:
- Giảm thời lượng raw audio.
- Kiểm tra transcript và voice features.
- Dùng speaker-disjoint splits khi phù hợp.
- Kiểm soát audio preview và log.
- Đánh giá speaker leakage nếu embedding được chia sẻ.

### 18.3. Văn bản và language models

Rủi ro:
- PII trong prompt/document.
- Secrets trong code hoặc log.
- Rare sequences.
- Retrieval index lưu nguyên văn.
- Memorization và training data extraction.

Biện pháp:
- Scan dữ liệu trước tokenization.
- Loại bỏ secret và identifier.
- Deduplicate documents.
- Kiểm soát retrieval permissions.
- Audit canary và extraction.
- Giới hạn output và query access.

### 18.4. Time series

Rủi ro:
- Timestamp chính xác.
- GPS/sensor location.
- Routine cá nhân.
- Sự kiện hiếm.
- Overlapping windows làm leakage giữa splits.

Biện pháp:
- Generalize thời gian/vị trí.
- Split theo entity và thời gian.
- Không lưu history dài hơn cần thiết.
- Kiểm tra reconstruction và membership.
- Báo metrics theo entity/subgroup.

### 18.5. Graph

Rủi ro:
- Quan hệ trong graph có thể nhận dạng cá nhân.
- Neighborhood structure hiếm.
- Node attributes nhạy cảm.
- Link prediction tiết lộ quan hệ.
- Graph embeddings giữ thông tin topology.

Biện pháp:
- Đánh giá privacy ở cấp node/edge/graph.
- Split theo entity/graph phù hợp.
- Giới hạn neighborhood và attributes.
- Audit link/attribute inference.
- Nêu adjacency definition nếu dùng DP-GNN.

## 19. Privacy-utility-fairness trade-off

Một mitigation có thể giảm privacy risk nhưng làm giảm utility hoặc ảnh hưởng không đều đến subgroup.

Nên theo dõi đồng thời:
- Task quality tổng thể.
- Quality theo subgroup.
- Privacy attack metrics.
- DP epsilon/delta nếu có.
- Model calibration.
- Training/inference cost.
- Khả năng tái lập và audit.

Ví dụ, generalization mạnh có thể làm nhóm dân số ít mẫu mất thông tin quan trọng. DP-SGD có thể làm lớp hiếm giảm recall nếu dữ liệu của nhóm nhỏ đóng góp ít gradient. Cần đánh giá và báo cáo sự thay đổi, không chỉ accuracy tổng.

### 19.1. Bảng so sánh mitigation

| Biện pháp | Rủi ro giảm được | Giới hạn |
|---|---|---|
| Data minimization | Giảm lượng thông tin có thể lộ | Cần xác định đúng mục tiêu |
| De-identification | Giảm direct/linkage identifiers | Có thể tái nhận dạng |
| Access control/encryption | Giảm truy cập trái phép | Không ngăn model memorization |
| Deduplication/regularization | Giảm một số dạng overfitting | Không có formal guarantee |
| DP-SGD | Giới hạn ảnh hưởng của một đơn vị dữ liệu | Có utility cost và cần accounting |
| Synthetic data | Giảm chia sẻ raw data | Có thể memorization/leakage |
| Federated learning | Giảm tập trung raw data | Updates vẫn có thể rò rỉ |
| Output controls | Giảm một số kênh extraction | Không thay thế DP hoặc governance |

## 20. Quy trình nghiên cứu có trách nhiệm

1. Xác định mục đích, population và threat model.
2. Kiểm tra quyền xử lý, consent/căn cứ phù hợp và điều kiện chia sẻ.
3. Lập data inventory và phân loại dữ liệu.
4. Thu thập tối thiểu và loại bỏ trường không cần thiết.
5. De-identify/pseudonymize; tách linkage key.
6. Kiểm tra tái nhận dạng và dữ liệu hiếm.
7. Thiết lập access control, encryption và retention.
8. Deduplicate và split theo person/entity/time.
9. Chọn privacy mitigation phù hợp với threat model.
10. Train model và lưu lineage.
11. Audit memorization, membership inference và extraction.
12. Đánh giá utility, fairness và privacy.
13. Review checkpoint, logs, embeddings và endpoint.
14. Phê duyệt chia sẻ/deployment theo quyền.
15. Theo dõi drift, access, retention và yêu cầu xóa.

### 20.1. Hồ sơ cần lưu

| Nhóm | Thông tin cần ghi |
|---|---|
| Data provenance | Nguồn, mục đích, quyền xử lý, thời điểm |
| Privacy transformation | Redaction, pseudonymization, generalization |
| Split | Entity groups, temporal boundary, dedup policy |
| Training | Model, optimizer, seeds, steps, data version |
| DP | Adjacency, epsilon, delta, accountant, clipping/noise |
| Audit | Canary, membership, extraction, linkage tests |
| Utility | Task metrics, subgroup metrics, calibration |
| Release | Artifact version, recipients, endpoint controls |
| Lifecycle | Retention, deletion, lineage, incident process |

## 21. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ xóa tên/email rồi gọi anonymous | Quasi-identifiers vẫn có thể nhận dạng | Đánh giá linkage và rare combinations |
| Dùng hash thường cho email/ID | Dictionary attack có thể khôi phục | Keyed HMAC và key management |
| Cho rằng pseudonymized data không còn là personal data | Bỏ qua mapping/re-identification risk | Bảo vệ key và kiểm soát như dữ liệu cá nhân |
| Log toàn bộ input để debug | Tạo thêm bản sao PII | Allowlist fields và redaction |
| Chia frame/record cùng người sang train và test | Test leakage | Group split theo person/entity |
| Giữ raw data vô thời hạn | Tăng hậu quả khi breach | Retention schedule và deletion |
| Xóa dataset rồi cho rằng model đã quên | Checkpoint có thể còn memorization | Lineage, retraining/unlearning assessment |
| Cho rằng model nhỏ không thể memorization | Vẫn có thể nhớ record hiếm | Audit rare records và output |
| Báo epsilon chỉ từ noise multiplier | Privacy budget không chính xác | Accountant và full configuration |
| Nhầm record-level DP với user-level DP | Bảo vệ sai đơn vị | Định nghĩa adjacency trước training |
| Cho rằng synthetic data là anonymous | Generator có thể phát lại records | Dedup và privacy audit |
| Cho rằng federated learning bảo đảm privacy | Updates có thể rò rỉ | Secure aggregation và DP phù hợp |
| Chỉ đo privacy attack trên average records | Bỏ sót outliers và subgroup | Audit theo rarity và subgroup |
| Bỏ qua optimizer/checkpoint/log artifacts | Dữ liệu có thể còn trong artifacts | Quản trị toàn bộ lineage |

## 22. Bài tập tự luyện

**Bài 1 — Quasi-identifiers.** Một bảng đã bỏ họ tên và số điện thoại nhưng còn năm sinh, khu vực, ngày sự kiện và nghề nghiệp. Vì sao vẫn có nguy cơ tái nhận dạng? Hãy đề xuất ba phép biến đổi giảm rủi ro.

**Bài 2 — Pseudonymization.** Vì sao hash thông thường của email có thể bị dò ngược? HMAC khác hash không khóa ở điểm nào và key cần được quản lý ra sao?

**Bài 3 — Dataset splitting.** Một bộ ảnh có 20 ảnh mỗi người và được chia ngẫu nhiên theo ảnh vào train/test. Điều gì có thể sai? Hãy thiết kế group split phù hợp.

**Bài 4 — Memorization.** Nêu ba đặc điểm khiến một record dễ bị model ghi nhớ và ba biện pháp giảm rủi ro. Vì sao model nhỏ không tự động bảo đảm privacy?

**Bài 5 — Differential Privacy.** Giải thích ý nghĩa của epsilon, delta và adjacency unit. Vì sao phải phân biệt record-level với user-level DP?

**Bài 6 — DP-SGD.** Một DP-SGD setup có clipping norm C, noise multiplier sigma, sampling rate q và số steps T. Những yếu tố nào ảnh hưởng privacy budget? Vì sao không thể tính epsilon chỉ từ sigma?

**Bài 7 — Synthetic và federated learning.** Một nhóm định chia sẻ synthetic data và dùng federated learning để tránh tập trung raw data. Hãy nêu ít nhất bốn rủi ro còn lại và biện pháp kiểm tra.

**Bài 8 — Thiết kế nghiên cứu.** Bạn xây dựng mô hình dự báo chuỗi thời gian từ dữ liệu cảm biến gắn với cá nhân. Hãy thiết kế data inventory, pseudonymization, temporal/entity split, retention, privacy audit, DP option và release review.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Tổ hợp thuộc tính có thể thu hẹp bản ghi đến một người, nhất là sự kiện hiếm. Có thể generalize năm sinh thành nhóm tuổi, giảm độ chính xác khu vực/thời gian, suppression các tổ hợp hiếm và đánh giá linkage.
2. Email có không gian giá trị dễ đoán nên attacker có thể hash danh sách ứng viên rồi so sánh. HMAC dùng secret key nên không thể kiểm tra candidate nếu không có key; key phải nằm trong secret manager/KMS, tách khỏi dataset và giới hạn quyền.
3. Ảnh cùng người ở train/test làm model học đặc điểm nhận dạng riêng, khiến test performance lạc quan. Group toàn bộ ảnh theo person ID trước khi chia; nếu có site/time shift thì thêm group hoặc temporal holdout.
4. Record hiếm/duy nhất, lặp nhiều lần, chuỗi dài bất thường hoặc có loss thấp có thể dễ ghi nhớ. Dedup, loại identifiers, giảm repeats, regularization/early stopping và DP-SGD là các lựa chọn. Capacity nhỏ không tạo formal privacy guarantee.
5. Epsilon đo mức chênh lệch phân phối output; delta là xác suất ngoại lệ nhỏ; adjacency định nghĩa hai datasets khác nhau ở một đơn vị. Nếu một người có nhiều records, record-level DP không bảo vệ toàn bộ sự tham gia như user-level DP.
6. Privacy budget phụ thuộc q, T, sigma, adjacency, sampling mechanism và accountant/composition. Sigma đơn lẻ không mô tả số lần dữ liệu được sử dụng hoặc sampling.
7. Synthetic generator có thể memorization; dữ liệu tổng hợp có thể chứa rare combinations; federated updates có thể rò rỉ gradients; metadata/client participation cũng có thể lộ thông tin. Cần dedup, membership/canary audits, secure aggregation, DP và access controls.
8. Lập inventory nguồn/owner/mục đích/retention; dùng keyed pseudonymous entity ID và tách key; split theo entity và thời gian; xóa raw/derived data theo lịch; audit membership/linkage; cân nhắc user-level DP nếu threat model yêu cầu; lưu lineage và review model/checkpoint trước release.

</details>

## Ghi nhớ khi áp dụng

- Bảo vệ privacy bắt đầu từ mục đích và data minimization, không phải chỉ ở bước export model.
- Direct identifiers và quasi-identifiers đều cần được đánh giá; tổ hợp thuộc tính có thể tái nhận dạng.
- Masking, de-identification, pseudonymization và anonymization là các khái niệm khác nhau.
- Pseudonymous IDs vẫn có thể liên kết lại; hash không khóa của identifiers dễ đoán không đủ an toàn.
- Split theo person/entity/time và deduplicate trước khi đánh giá để tránh leakage.
- Xóa raw dataset không tự động xóa ảnh hưởng đã ghi nhớ trong model/checkpoint.
- DP cần định nghĩa adjacency, epsilon, delta, sampling, steps và accountant; record-level khác user-level.
- DP-SGD clip per-example gradients và thêm noise, nhưng có trade-off utility và cần privacy accounting.
- Synthetic data và federated learning không tự động bảo đảm privacy.
- Audit rare records, membership inference, canary và extraction theo threat model trước khi chia sẻ model.
- Quản trị cả raw data, derived features, logs, checkpoints, embeddings và endpoint qua toàn bộ vòng đời.
