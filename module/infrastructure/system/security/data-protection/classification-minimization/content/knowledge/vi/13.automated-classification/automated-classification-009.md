# False negative trong phân loại dữ liệu tự động: phát hiện bỏ sót và kiểm soát rủi ro

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa **false negative (FN)** khi hệ thống phân loại tự động không nhận diện được dữ liệu thực sự thuộc nhóm nhạy cảm hoặc thuộc một category cần bảo vệ.
2. Đọc **confusion matrix** và tính **recall, false negative rate (FNR), precision, specificity**; giải thích vì sao accuracy cao không đồng nghĩa dữ liệu nhạy cảm đã được nhận diện đủ.
3. Phân biệt **FN do mô hình/luật nhận diện sai** với **khoảng trống bao phủ** do tệp, luồng dữ liệu hoặc môi trường không được quét.
4. Nhận diện nguồn gây FN trong cột database, JSON lồng nhau, văn bản tự do, hình ảnh, file đính kèm, log, queue, dữ liệu dẫn xuất và tài sản mã nguồn.
5. Thiết kế **bộ dữ liệu đánh giá có ground truth**, cách kiểm tra mẫu âm tính, phân tầng theo rủi ro và cách theo dõi chất lượng theo từng category.
6. Áp dụng kiểm soát giảm rủi ro như nhãn mặc định an toàn, nhiều lớp phát hiện, xác minh bằng con người, field allowlist, hạn chế chia sẻ, masking, retention và xóa.
7. Tổ chức vòng phản hồi khi phát hiện FN trong production: khoanh vùng, sửa nhãn, kiểm tra lineage và bản sao, xử lý vi phạm mục đích nếu có và ngăn lỗi tái diễn.

> **Nguyên tắc quan trọng:** **Không phát hiện dữ liệu nhạy cảm** khác với **đã chứng minh dữ liệu không nhạy cảm**. Khi scanner hay mô hình bỏ sót một trường, chính sách xử lý có thể trở nên quá lỏng ở API, log, báo cáo, bản sao và bên nhận ngoài tổ chức.

Bài thuộc chương **Phân loại tự động** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, có phạm vi thiết kế chính sách phân loại, gắn nhãn nhạy cảm và tối thiểu hóa dữ liệu từ kiểm kê, mục đích xử lý, masking, giới hạn thu thập/chia sẻ tới retention, xóa, log, backup và dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. False negative là gì trong automated classification?

Trong một bài toán phát hiện nhị phân **sensitive vs. not-sensitive**, quy ước:

- **Positive (P):** dữ liệu thực sự cần được nhận diện là nhạy cảm theo định nghĩa của policy/category đang đánh giá.
- **Negative (N):** dữ liệu thực sự không thuộc nhóm dương tính đó.
- **Predicted positive:** hệ thống tự động kết luận có chứa loại dữ liệu nhạy cảm cần phát hiện.
- **Predicted negative:** hệ thống kết luận không có loại dữ liệu đó, hoặc không kích hoạt nhãn tương ứng.

**False negative (FN)** xảy ra khi **ground truth là positive** nhưng **bộ phân loại dự đoán negative**.

Ví dụ, một trường chứa **địa chỉ người nhận thật** được owner xác nhận thuộc category **PERSONAL_LOCATION**, nhưng scanner chỉ đọc tên cột **delivery_note**, không thấy mẫu địa chỉ và đánh dấu **NO_PERSONAL_DATA**. Đối với category PERSONAL_LOCATION, đó là một false negative nếu dữ liệu nằm trong phạm vi quét và có nhãn ground truth đáng tin cậy.

Một ví dụ khác: một file JSON test chứa token có hiệu lực, nhưng công cụ chỉ rà soát mã Java và kết luận repository “không có secret”. Trường hợp này có thể gồm **khoảng trống bao phủ** (JSON không được quét), chứ không nên gộp mọi thất bại vào sai số của thuật toán đã chạy.

### 1.1. Bốn ô của confusion matrix

| Ground truth / Dự đoán | Dự đoán **Sensitive** | Dự đoán **Not sensitive** |
|---|---:|---:|
| **Thực sự Sensitive** | **TP — True Positive:** phát hiện đúng | **FN — False Negative:** bỏ sót |
| **Thực sự Not sensitive** | **FP — False Positive:** báo nhầm | **TN — True Negative:** loại đúng |

**Không được đảo chiều nhãn positive tùy tiện.** Nếu đang đo khả năng phát hiện **PERSONAL_CONTACT**, positive là trường thực sự chứa loại thông tin liên hệ đó. Nếu đổi sang bài toán “có thể công bố”, phải định nghĩa lại positive/negative rõ ràng, vì ý nghĩa FN cũng sẽ đổi.

### 1.2. Tác động điển hình của một FN

Giả sử pipeline chọn chính sách bằng nhãn:

~~~text
Field classification -> Access policy -> API projection
                     -> Event consumers
                     -> Logs / monitoring
                     -> Analytics / exports
                     -> Retention and deletion handling
~~~

Nếu **customer_contact** thực sự nhạy cảm nhưng bị gắn **PUBLIC**, hệ thống có thể:

1. Không áp masking khi phản hồi.
2. Cho nhiều vai trò/consumer đọc bản rõ hơn dự kiến.
3. Xuất dữ liệu vào bảng báo cáo hoặc bản dump không cần thiết.
4. Bỏ qua chính sách hạn chế log hoặc chia sẻ.
5. Ánh xạ sai retention và dữ liệu còn sót trong bản sao.
6. Không kích hoạt review khi dùng dữ liệu cho mục đích thứ cấp.

Đây là **hệ quả có thể xảy ra**, không phải định luật rằng mọi FN đều dẫn tới lộ lọt. Khả năng gây hại phụ thuộc thiết kế policy engine, các kiểm soát phòng vệ khác và đường đi thực tế.

## 2. Phân biệt FN với những lỗi gần giống

| Tình huống | Cách gọi thích hợp | Vì sao cần phân biệt |
|---|---|---|
| Scanner xử lý file và dự đoán không nhạy cảm trong khi ground truth nhạy cảm | **False negative của detector** | Có dữ liệu để tính recall/FNR |
| Scanner không hỗ trợ PDF scan, file bị bỏ qua | **Coverage gap / unsupported format** | Chưa có dự đoán thực sự cho file |
| Job quét không chạy sau khi thêm bảng mới | **Inventory/coverage gap** | Không thể kết luận mô hình đã đánh giá bảng |
| Detector phát hiện đúng **PERSONAL_CONTACT**, nhưng policy engine không chặn export | **Policy enforcement failure** | Chẩn đoán ở lớp thực thi, không phải detector |
| Detector gắn nhãn **CONFIDENTIAL**, reviewer sai khi hạ **PUBLIC** | **Label governance/review failure** | Quyết định của con người và dấu vết phê duyệt |
| Có nhãn đúng nhưng retention job không xóa bản sao | **Lifecycle control failure** | Nhãn không đảm bảo hành động được thực hiện |
| Detector dự đoán nhạy cảm cho dữ liệu giả hợp lệ | **False positive** nếu ground truth negative | Làm tăng review không cần thiết, khác FN |
| Ground truth sai hoặc lỗi thời | **Evaluation data quality issue** | Số đo FN có thể sai; cần adjudication |

Trong quản trị, **tất cả các trường hợp trên đều có thể tạo dữ liệu chưa được bảo vệ đúng mức**. Nhưng nếu gộp toàn bộ vào một con số FNR thì không biết phải cải thiện mô hình, phạm vi quét hay policy enforcement.

## 3. Các chỉ số đo false negative

Đặt:

- **TP:** số positive thực được dự đoán positive.
- **FN:** số positive thực bị dự đoán negative.
- **FP:** số negative thực bị dự đoán positive.
- **TN:** số negative thực được dự đoán negative.

Các công thức:

\[
\text{Recall (Sensitivity, TPR)} = \frac{TP}{TP + FN}
\]

\[
\text{False Negative Rate (FNR)} = \frac{FN}{TP + FN} = 1 - \text{Recall}
\]

\[
\text{Precision} = \frac{TP}{TP + FP}
\]

\[
\text{Specificity (TNR)} = \frac{TN}{TN + FP}
\]

\[
\text{False Positive Rate (FPR)} = \frac{FP}{TN + FP}
\]

\[
\text{Accuracy} = \frac{TP + TN}{TP + FN + FP + TN}
\]

Cần xác định đơn vị đánh giá: **field, record, tài liệu, file, token, đoạn văn hay dataset**. Các chỉ số ở những cấp này **không thể so sánh trực tiếp** nếu cách đếm khác nhau.

### 3.1. Ví dụ tính toán với 1.000 trường

Bộ kiểm thử được xác minh có:

- **200 trường thực sự nhạy cảm**.
- **800 trường thực sự không nhạy cảm**.

Hệ thống cho kết quả:

| Kết quả | Số trường |
|---|---:|
| TP | 170 |
| FN | 30 |
| FP | 50 |
| TN | 750 |
| **Tổng** | **1.000** |

Suy ra:

- **Recall** = 170 / (170 + 30) = **85%**.
- **FNR** = 30 / (170 + 30) = **15%**.
- **Precision** = 170 / (170 + 50) ≈ **77,27%**.
- **Specificity** = 750 / (750 + 50) = **93,75%**.
- **FPR** = 50 / (750 + 50) = **6,25%**.
- **Accuracy** = (170 + 750) / 1.000 = **92%**.

**Điểm then chốt:** accuracy **92%** nghe có vẻ tốt, nhưng **30/200 trường nhạy cảm vẫn bị bỏ sót**. Nếu một trong 30 trường đó là secret có hiệu lực hoặc vị trí của người cần được bảo vệ, hậu quả có thể không tương xứng với số lượng nhỏ.

### 3.2. Không dùng accuracy làm chỉ tiêu duy nhất

Khi dữ liệu nhạy cảm hiếm, mô hình luôn dự đoán **not sensitive** có thể đạt accuracy rất cao nhưng **recall bằng 0%** cho nhóm cần phát hiện.

Ví dụ có 990 trường không nhạy cảm và 10 trường nhạy cảm: dự đoán tất cả là negative được **99% accuracy**, nhưng có **10 FN**, **0 TP** và **FNR = 100%**.

Do đó, cần báo cáo **recall/FNR theo category và mức tác động**, bên cạnh precision/FPR, coverage và chất lượng policy enforcement.

### 3.3. Nếu mẫu không có positive?

Khi **TP + FN = 0**, **recall và FNR không xác định** trên mẫu đó; không ghi FNR=0% hay recall=100%.

Tương tự, nếu **TP + FP = 0**, precision không xác định trong trường hợp mô hình không dự đoán positive nào. Dashboard nên hiển thị **N/A, không đủ mẫu** thay vì thay bằng giá trị đẹp.

### 3.4. False negative ở bài toán đa nhãn

Một trường có thể đồng thời là:

- **FREE_TEXT**.
- **PERSONAL_CONTACT**.
- **PERSONAL_LOCATION**.
- **POTENTIALLY_SENSITIVE**.

Nếu detector dự đoán **PERSONAL_CONTACT** nhưng bỏ **PERSONAL_LOCATION**, thì kết quả là **TP đối với CONTACT** và **FN đối với LOCATION**. Không nên coi cả trường “đã được phát hiện nhạy cảm” là bằng chứng detector đã tìm đủ mọi category.

Với multi-label classification:

1. Lập confusion matrix **cho từng category**.
2. Tính recall/FNR từng category.
3. Báo cáo macro và micro aggregate nếu cần, nhưng giữ chi tiết category hiếm có tác động cao.
4. Theo dõi trường hợp thiếu **mức độ nhạy cảm** riêng với thiếu **data category**.
5. Đánh giá độ đúng của tổ hợp **field + purpose + recipient** nếu nhãn đó điều khiển policy.

**Macro average** cho các lớp trọng số ngang nhau; **micro average** cộng các quyết định ở các lớp trước khi tính tỷ lệ. Cả hai có thể che FN của lớp nhỏ đặc biệt quan trọng nên không thay thế báo cáo theo lớp.

## 4. Vì sao automated classification bỏ sót dữ liệu?

### 4.1. Dữ liệu không theo định dạng kỳ vọng

Detector dựa trên regular expression hoặc tên field có thể hoạt động tốt với **email**, nhưng bỏ qua:

- Số điện thoại được viết có khoảng trắng, dấu chấm hoặc tiền tố địa phương.
- Địa chỉ viết tự do, viết tắt hoặc dùng nhiều ngôn ngữ.
- Chuỗi token/secret có định dạng mới hoặc chưa có rule.
- Văn bản được tách thành nhiều trường rồi ghép ở downstream.
- Dữ liệu mã hóa, nén hoặc có lớp định dạng mà công cụ không đọc được.

Việc xử lý tiếng Việt cần chú ý **dấu tiếng Việt, cách viết tắt địa chỉ, Unicode normalization và ngữ cảnh ngôn ngữ**, không nên dựa hoàn toàn vào mẫu dữ liệu tiếng Anh.

### 4.2. Hệ thống chỉ nhìn tên cột

Tên **user_email** gợi ý dữ liệu liên hệ. Nhưng:

- **notes** có thể chứa email, địa chỉ hoặc thông tin sức khỏe.
- **payload** có thể chứa JSON với nhiều loại dữ liệu.
- **identifier** có thể là mã liên kết tới hồ sơ cá nhân.
- **location_hint** có thể tiết lộ nơi cư trú.
- **hash** có thể vẫn là mã định danh ổn định và có khả năng đối chiếu.

Tên cột chỉ nên là **một tín hiệu**. Cần kết hợp schema, metadata nguồn, kiểm tra giá trị có kiểm soát, thông tin từ data owner và lineage.

### 4.3. Không đọc nội dung phi cấu trúc

Dữ liệu có thể nằm trong:

- Ghi chú hỗ trợ, ticket và chat.
- File PDF, ảnh, scan và file đính kèm.
- Notebook với output cell.
- Tài liệu, comment trong source code, fixture.
- Audio/video hoặc bản chép lời.
- File JSON/XML lồng nhau.
- Archive, file nén hoặc định dạng không được scanner hỗ trợ.

Nếu công cụ chỉ đọc văn bản trong CSV/SQL, các nguồn này có thể **không được bao phủ**. Không xem **file không quét được** là **đã quét và âm tính**.

### 4.4. Chỉ lấy mẫu quá nhỏ hoặc sai cách

Một bộ scanner chỉ lấy **100 dòng đầu** có thể bỏ sót trường mà dữ liệu nhạy cảm chỉ xuất hiện ở một vài bản ghi hiếm hoặc trong giai đoạn vận hành nhất định.

Những trường hợp khó phát hiện có thể xuất hiện khi:

- Mẫu được chọn từ ban ngày, dữ liệu nhạy cảm chỉ xuất hiện trong job đêm.
- Tập dữ liệu có nhiều vùng/định dạng khác nhau.
- Một bảng có dữ liệu lịch sử khác cấu trúc hiện tại.
- Dữ liệu test không có trường hợp ngoại lệ thực tế.
- Dữ liệu nhạy cảm nằm trong **null/empty-heavy field** với rất ít giá trị dương.

Bởi vậy **chiến lược sampling** là một phần của chất lượng classifier, không chỉ là chi tiết tối ưu hiệu năng.

### 4.5. Drift của schema và phân bố dữ liệu

Ban đầu field **event_details** có thể chỉ ghi mã sự kiện. Sau một lần nâng cấp, một service bắt đầu đưa **địa chỉ người nhận** vào cùng field.

Nếu rule phân loại cũ không được chạy lại, nhãn sẽ lỗi thời. Tương tự khi:

- Có API hoặc event type mới.
- Thêm provider hoặc định dạng token mới.
- Dữ liệu được ghép với nguồn khác.
- Đổi ngôn ngữ hoặc địa bàn triển khai.
- Dùng mô hình AI mới sinh ra thông tin suy luận.
- Thay đổi mục đích, người nhận hoặc retention.

Đây là lý do phân loại tự động cần **re-scan và review theo trigger**, không chỉ một lần tại ngày tạo bảng.

### 4.6. Threshold và thiết kế bộ phân loại

Một mô hình gán điểm tin cậy có thể bị cấu hình **ngưỡng phát hiện quá cao**, dẫn đến bỏ sót nhiều trường nhạy cảm. Điều chỉnh threshold có thể cải thiện recall nhưng làm tăng FP và khối lượng review.

Với category tác động cao, tổ chức có thể chọn **ngưỡng nhạy hơn** kết hợp review và kiểm soát mặc định an toàn. Tuy nhiên **không được chọn threshold chỉ theo mục tiêu giảm số cảnh báo**, vì điều đó có thể âm thầm tăng FN.

### 4.7. Nhãn ground truth sai và reviewer bất đồng

Nếu người gắn nhãn tham chiếu hiểu sai category, một phát hiện đúng có thể bị chấm là FP hoặc một FN không được ghi nhận.

Ví dụ trường **device_identifier** có thể được gắn “không phải dữ liệu cá nhân” chỉ vì không chứa tên, dù bối cảnh cho phép liên kết tới người. Cần định nghĩa rõ **tiêu chí, phạm vi và ví dụ**, cùng quy trình giải quyết bất đồng.

## 5. Hậu quả của false negative đối với classification và minimization

Một FN có thể gây hậu quả vượt phạm vi **mô hình phân loại**.

| Điểm trong vòng đời | Cách FN gây rủi ro | Kiểm soát cần thiết |
|---|---|---|
| **Collection** | Trường không được nhận diện là nhạy cảm nên thu mặc định dù không cần | Kiểm tra purpose/necessity độc lập với scanner |
| **Classification** | Gắn PUBLIC/INTERNAL sai cho dữ liệu cần hạn chế | Review các asset chưa chắc chắn, nhãn theo rủi ro |
| **Labeling** | Metadata sai được sao chép sang catalog và API | Versioning, lineage, phê duyệt thay đổi |
| **Authorization** | Role có thể đọc dữ liệu không cần | Policy theo purpose, record scope và allowlist |
| **Masking** | Bản rõ không được che khi cần | Kiểm thử response và field projection |
| **Sharing** | Event/ETL/đối tác nhận dữ liệu không cần | Contract theo consumer, giới hạn trường |
| **Logging** | Request body/secret vào trace hoặc log | Log allowlist/redaction độc lập |
| **Analytics** | Data warehouse có bản rõ hoặc thông tin dẫn xuất | Tách nguồn, tổng hợp, review tái nhận diện |
| **Test** | Dữ liệu production bị xem nhầm là giả | Synthetic data, kiểm tra provenance và quyền |
| **Retention** | Không áp chính sách lưu/xóa phù hợp | Map purpose/asset, job và evidence |
| **Backup/restore** | Bản sao giữ nhãn cũ, phục hồi dữ liệu lỗi thời | Bảo vệ tương ứng và reconcile sau restore |
| **AI pipeline** | Prompt, embedding hoặc tập huấn luyện chứa dữ liệu bỏ sót | Kiểm soát nguồn, bên nhận, mục đích và đầu ra |

**Giải pháp không phải chỉ nâng tất cả dữ liệu lên mức cao nhất.** Cần đưa ra quyết định đúng dựa trên nội dung và mục đích; đồng thời giữ **đường kiểm soát khác** để một FN đơn lẻ không tự dẫn đến xuất bản rõ trái phạm vi.

## 6. Lập bộ dữ liệu đánh giá có ground truth đáng tin cậy

Một tập đánh giá phải đo được **dữ liệu nhạy cảm nào bị bỏ qua**, không chỉ các cảnh báo mà detector đã phát hiện.

### 6.1. Định nghĩa policy trước khi gắn nhãn

Ví dụ:

> **PERSONAL_LOCATION** là dữ liệu địa điểm hoặc vị trí cho phép liên hệ hoặc xác định bối cảnh của một cá nhân theo cách hệ thống sử dụng, bao gồm địa chỉ giao chi tiết và lịch sử vị trí liên kết với tài khoản.

Định nghĩa cần nêu:

- Đơn vị đánh giá (field/document/record).
- Các category và điều kiện positive.
- Cách xử lý định danh gián tiếp, dữ liệu dẫn xuất, văn bản tự do.
- Khi nào một mẫu là **unknown/needs review**.
- Trường hợp ngoại lệ hoặc dữ liệu thử tổng hợp.
- Ai có thẩm quyền quyết định khi reviewer bất đồng.

Không thể so sánh FNR giữa hai lần đo nếu tiêu chí ground truth đã đổi mà không ghi version.

### 6.2. Tạo mẫu đại diện và mẫu thách thức

Một tập đánh giá nên bao phủ nhiều chiều:

| Chiều | Ví dụ |
|---|---|
| Nguồn | RDBMS, JSON, CSV, object storage, log, code/fixture |
| Cấu trúc | Cột rõ nghĩa, nested field, free text, file scan |
| Category | Liên hệ, vị trí, tài chính, secret, dữ liệu nhạy cảm theo bối cảnh |
| Ngôn ngữ | Tiếng Việt, tiếng Anh, hỗn hợp, viết tắt, Unicode |
| Quy mô | Một field, bảng lớn, lịch sử nhiều bản ghi |
| Nguồn gốc | Người nhập, hệ thống sinh, đối tác, dữ liệu suy luận |
| Môi trường | Production, analytics, test, log, backup |
| Rủi ro | Field thông thường, asset mức cao, tài sản có người nhận rộng |
| Thay đổi | Trước và sau schema drift hoặc chuyển provider |

**Synthetic data** giúp tạo tình huống khó và kiểm thử an toàn. Tuy nhiên chỉ dùng dữ liệu giả có cấu trúc đẹp có thể đánh giá quá lạc quan. Nếu đánh giá cần mẫu production, phải giới hạn mục đích, truy cập, lượng dữ liệu, thời hạn và biện pháp bảo vệ được phê duyệt; không đưa raw sample vào báo cáo công khai.

### 6.3. Phương pháp gắn nhãn và adjudication

Quy trình minh họa:

1. Chọn mẫu từ danh sách asset được kiểm kê, bao gồm cả **dự đoán negative**.
2. Cung cấp tiêu chí category và quy tắc xử lý cho reviewer.
3. Hai reviewer độc lập đánh giá một phần mẫu có rủi ro hoặc bất đồng.
4. Giải quyết bất đồng bằng data owner hoặc chuyên gia được giao.
5. Ghi ground truth, lý do ngắn gọn và phiên bản policy.
6. Cố định một phần **holdout set** để theo dõi thay đổi, đồng thời bổ sung set mới phản ánh drift.
7. Giới hạn quyền và xóa dữ liệu đánh giá theo mục đích riêng.

Nếu chỉ cho con người xem những gì **scanner đã gắn cờ**, đội review sẽ đánh giá được FP nhưng **không biết có bao nhiêu positive bị bỏ sót trong nhóm âm tính**.

## 7. Đánh giá false negative bằng sampling âm tính

### 7.1. Vì sao phải kiểm tra kết quả negative?

Để tìm FN, phải kiểm tra một phần **những mẫu được dự đoán negative**, bởi FN nằm chính ở đó. Việc có 10.000 cảnh báo được reviewer xác nhận đúng **không chứng minh recall cao** khi không biết còn bao nhiêu dữ liệu nhạy cảm chưa được gắn cờ.

### 7.2. Thiết kế sampling có thể dùng

- Lấy mẫu ngẫu nhiên từ nhóm predicted negative để đánh giá mức bỏ sót.
- Lấy mẫu phân tầng theo **nguồn, category nghi vấn, format, hệ thống, mức rủi ro và thời điểm**.
- Tăng cường kiểm tra vùng có khả năng FN cao: free text, file mới, cột thiếu mô tả, log, bản export.
- Duy trì một nhóm mẫu có thể tái kiểm tra giữa các phiên bản.
- Không chỉ kiểm tra mẫu “dễ” có tên cột rõ hoặc file mẫu do người viết scanner cung cấp.

**Cảnh báo thống kê:** Nếu lấy mẫu quá nhiều từ nhóm nguy cơ cao, tỷ lệ FN quan sát được **không thể được coi trực tiếp là FNR chung của toàn hệ thống** nếu không có cách lấy mẫu và trọng số phù hợp. Nên báo cáo theo từng tầng, mô tả phương pháp và giới hạn suy luận.

### 7.3. Hai thước đo khác nhau

1. **FNR trong một test set có ground truth:** FN/(TP+FN), với positive thực được biết.
2. **Tỷ lệ phát hiện positive trong mẫu predicted negative:** tỷ lệ trường nhạy cảm được tìm thấy khi kiểm tra mẫu âm tính.

Thước đo thứ hai rất hữu ích để tìm vấn đề, nhưng **không tự đồng nghĩa FNR** nếu chưa biết số positive thực của toàn bộ tập và cách chọn mẫu.

### 7.4. Kích thước mẫu và độ không chắc chắn

Không nên kết luận “FNR=0” khi chỉ kiểm tra 20 mẫu và không thấy FN. Kết quả đó chỉ nói **chưa quan sát thấy FN trong 20 mẫu theo quy trình kiểm tra đã áp dụng**.

Muốn so sánh phiên bản hoặc chứng minh đạt ngưỡng chất lượng, cần có:

- Cỡ mẫu phù hợp và đủ positive cho từng category.
- Phương pháp chọn mẫu rõ ràng.
- Độ không chắc chắn/khoảng tin cậy hoặc cách báo cáo tương đương.
- Các nhóm bị thiếu dữ liệu đánh giá và giới hạn coverage.
- Lịch sử thay đổi tỷ lệ giữa nhiều chu kỳ.

Không bịa số liệu thực tế hoặc giả định rằng một con số đánh giá từ tập test đại diện chắc chắn cho production.

## 8. Precision–recall trade-off và nguyên tắc kiểm soát

### 8.1. Hạ ngưỡng có thể giảm FN

Với mô hình có điểm confidence, một ngưỡng **thấp hơn** thường phát hiện thêm positive và có thể giảm FN, nhưng cũng thường làm tăng FP. Độ lớn thay đổi phải được kiểm chứng trên dữ liệu phù hợp.

Không có ngưỡng tối ưu cho mọi category:

- Với **active credentials**, bỏ sót một secret có thể cần ưu tiên phát hiện rất cao.
- Với **văn bản tự do trong hàng triệu ticket**, ngưỡng quá nhạy có thể tạo nhiều cảnh báo không thể review, khiến phát hiện thật bị chìm.
- Với **dữ liệu vị trí suy luận**, cần kết hợp rule và ngữ cảnh thay vì chỉ dùng regex.
- Với **báo cáo tổng hợp**, rủi ro có thể đến từ kết hợp và nhóm nhỏ, không thể giải quyết bằng ngưỡng nhận diện một cột.

### 8.2. Đừng “giảm cảnh báo” bằng cách che FN

Một nhóm đặt mục tiêu giảm 90% số cảnh báo có thể nâng threshold, làm precision tăng nhưng recall giảm. Nếu không theo dõi FN, dashboard trông gọn hơn trong khi dữ liệu nhạy cảm bị bỏ qua.

Cần ghi ít nhất:

- Recall/FNR theo category tác động cao.
- Precision và số cảnh báo cần xử lý.
- Coverage theo nguồn và định dạng.
- Tỷ lệ mẫu âm tính kiểm tra lại có chứa positive.
- Khối lượng tồn đọng và thời gian xử lý review.
- Tỷ lệ policy violation sau khi gắn nhãn.

### 8.3. Chọn biện pháp theo chi phí rủi ro

Không chỉ dựa trên score kỹ thuật. Tổ chức cần xác định:

1. FN của category đó có thể gây hậu quả gì?
2. Một FP khiến workflow bị chậm hoặc cần review đến mức nào?
3. Có thể dùng trạng thái **NEEDS_REVIEW** thay vì quyết định PUBLIC ngay không?
4. Có khả năng thêm detector thứ hai hoặc rule dựa trên lineage không?
5. Những đường xuất dữ liệu có thể bị giới hạn độc lập với dự đoán không?

Một phương án thường hiệu quả là **high-recall detection + review + enforcement độc lập theo mục đích**, thay vì đòi classifier phải đúng tuyệt đối.

## 9. Kiến trúc nhiều lớp để giảm rủi ro FN

~~~mermaid
flowchart TD
    A["Inventory: asset, schema, owner, source"] --> B["Coverage check: loại nguồn, file, lịch quét"]
    B --> C["Rule / regex / secret scanner"]
    B --> D["Schema + metadata + lineage inference"]
    B --> E["NLP / document content review khi phù hợp"]
    C --> F["Combine findings, confidence, evidence"]
    D --> F
    E --> F
    F --> G{"Nhãn đủ tin cậy và đã duyệt?"}
    G -- "Chưa" --> H["NEEDS_REVIEW / mặc định hạn chế an toàn"]
    G -- "Có" --> I["Approved category + sensitivity + purpose"]
    H --> J["Human adjudication, cải tiến rule"]
    J --> I
    I --> K["Policy enforcement: access, projection, masking, export"]
    K --> L["Monitoring, negative sampling, schema drift"]
    L --> B
~~~

Sơ đồ là **thiết kế tham khảo**, không tuyên bố công cụ cụ thể đã đáp ứng toàn bộ kiểm soát.

### 9.1. Inventory/coverage phải đứng trước kết luận

Scanner chỉ phát hiện trên những gì nó **thực sự nhìn thấy**. Tạo coverage record cho asset:

| Thuộc tính | Ví dụ |
|---|---|
| asset_id | support.ticket_attachment |
| source_type | OBJECT_STORAGE |
| format | PDF_IMAGE |
| scan_state | UNSUPPORTED_FORMAT |
| content_inspected | false |
| last_successful_scan | null |
| classification_state | NEEDS_REVIEW |
| review_owner | support_data_owner |
| downstream_export_policy | RESTRICT_UNTIL_REVIEW |

**UNSUPPORTED_FORMAT** không được đổi thành **NOT_SENSITIVE** chỉ để pipeline có giá trị nhãn. Cũng không lấy trạng thái **scan job success** làm bằng chứng tất cả asset đã được phân loại.

### 9.2. Các lớp có điểm mạnh và vùng mù khác nhau

| Phương pháp | Có thể giúp phát hiện | Giới hạn |
|---|---|---|
| Tên field + schema | Category rõ từ dữ liệu cấu trúc | Bỏ sót nội dung tự do/ẩn nghĩa |
| Regex/pattern | Email, mã/secret có định dạng đã biết | Định dạng lạ, ngôn ngữ, dữ liệu phân mảnh |
| Secret scanner | Credential theo mẫu, chuỗi nghi vấn | Có FP/FN, có thể bỏ qua file/binary/lịch sử |
| NLP/ML | Văn bản ngữ cảnh, ghi chú phi cấu trúc | Phụ thuộc training data, threshold, drift |
| OCR/đọc tài liệu | Text trong ảnh/PDF nếu được triển khai phù hợp | Chất lượng ảnh, cấu trúc, chi phí và vùng chưa hỗ trợ |
| DLP policy | Một số dạng dữ liệu khi truyền/xuất | Phụ thuộc tích hợp điểm kiểm soát |
| Lineage/metadata | Biết dữ liệu dẫn xuất từ nguồn nhạy cảm | Không tự đo được mức tái nhận diện sau biến đổi |
| Human review | Hiểu ngữ cảnh, xử lý trường hợp khó | Không thể review vô hạn và có bất đồng |
| Contract/allowlist | Ngăn xuất field ngoài mục đích | Không thay thế phân loại nội dung trường tự do |

**Kết hợp nhiều detector** có thể cải thiện bao phủ, nhưng cũng có thể tạo lỗi tương quan nếu dùng chung dữ liệu huấn luyện/quy tắc. Phải đo kết quả thực tế thay vì giả định nhiều mô hình là luôn tốt hơn.

## 10. Trạng thái nhãn và policy mặc định an toàn

Một mô hình trạng thái minh họa:

| State | Ý nghĩa | Hành vi đề xuất |
|---|---|---|
| **DISCOVERED** | Asset/field được tìm thấy | Chưa cho phép kết luận không nhạy cảm |
| **SCAN_PENDING** | Đang chờ phân tích | Chặn chia sẻ mở rộng theo policy |
| **INFERRED_SENSITIVE** | Detector gắn cờ nhạy cảm | Áp kiểm soát tạm và review |
| **INFERRED_NEGATIVE** | Detector không tìm thấy category đang xét | Không tự động PUBLIC |
| **NEEDS_REVIEW** | Thiếu bằng chứng hoặc có xung đột | Quyền hẹp và owner review |
| **APPROVED** | Owner đã xác minh và policy đã quyết định | Thực thi mức và mục đích phù hợp |
| **RETIRED** | Asset không còn mục đích hoạt động | Xử lý retention/xóa và bản sao |

Lưu ý, **INFERRED_NEGATIVE** không đồng nghĩa một category pháp lý hay nhạy cảm chưa tồn tại. Có thể vẫn cần kiểm tra bên nhận, mục đích, ngữ cảnh và các nhóm dữ liệu khác.

### 10.1. Một ví dụ chính sách chia sẻ

~~~text
function mayExport(asset, field, recipient, purpose, context):
    inventory = catalog.get(asset)
    label = inventory.fieldLabel(field, context.schemaVersion)
    purposeDecision = purposeRegistry.get(purpose)

    if not inventory.scanCoverageIsAcceptable():
        return DENY_OR_REQUIRE_REVIEW

    if label is missing or label.state not in [APPROVED]:
        return DENY_OR_REQUIRE_REVIEW

    if purposeDecision is missing or purposeDecision.state != APPROVED:
        return DENY

    if not recipient.isApprovedFor(purpose, asset):
        return DENY

    if not policy.permitsField(field, recipient, purpose, context):
        return DENY

    return ALLOW_MINIMAL_FIELD_PROJECTION
~~~

Đây là **pseudocode**, không phải hệ thống phân quyền hoàn chỉnh. Những trường chưa được phân loại **không được tự truyền toàn bộ**; đồng thời triển khai thực tế cần cơ chế xử lý trường hợp hệ thống quan trọng bị thiếu metadata mà vẫn bảo đảm an toàn.

### 10.2. Tách classification và policy enforcement

Ngay cả khi detector nhầm, một **API contract theo nhiệm vụ** vẫn có thể từ chối xuất tất cả trường không nằm trong allowlist. Ví dụ đối tác giao hàng chỉ nhận **order_reference, destination cho đúng đơn, contact khi cần**; scanner bỏ sót một email trong **support_note** nhưng trường note không được phép đi vào payload giao hàng.

Đây là **defense in depth**: không để một kết quả classification duy nhất quyết định mọi đường xuất dữ liệu.

## 11. Metadata cho FN và bằng chứng kiểm tra

Ví dụ YAML **minh họa** cho một finding:

~~~yaml
finding_id: FN_EXAMPLE_001
asset_id: support.tickets.free_text
field_path: body.message
category_under_test: PERSONAL_LOCATION
ground_truth:
  status: VERIFIED_POSITIVE
  source: CONTROLLED_REVIEW
classification_result:
  predicted_label: NOT_DETECTED
  classifier_version: "demo-2.1"
  scan_timestamp: "2026-01-01T00:00:00Z"
  coverage:
    inspected: true
    format: TEXT
false_negative:
  confirmed: true
  reason_group: CONTEXTUAL_ADDRESS_PATTERN_MISSED
  severity: REVIEW_REQUIRED
remediation:
  owner: privacy_data_owner
  status: OPEN
  actions:
    - UPDATE_CLASSIFIER_RULE
    - REVIEW_AFFECTED_DATA_ASSETS
    - VERIFY_DOWNSTREAM_RECIPIENTS
  raw_sensitive_value_stored_in_finding: false
policy:
  default_handling: RESTRICT_UNTIL_REVIEW
~~~

Tệp mô tả **không chứa địa chỉ thật hoặc bí mật thật**. Tập đánh giá và report nên chỉ chứa tham chiếu tới bằng chứng có quyền riêng, để không tạo kho dữ liệu cá nhân mới trong công cụ quản lý lỗi.

### 11.1. Metadata nên có khi theo dõi detector

- **asset_id, field_path, schema_version**.
- **category_under_test** và định nghĩa positive.
- **scanner_version, rule/version, threshold**.
- **scan coverage, format, timestamp**.
- **predicted label, confidence** nếu có.
- **ground_truth status, reviewer và policy version**.
- **FN/FP finding type**, lý do, severity/risk context.
- **remediation owner, due date, evidence**.
- **purpose, recipient, handling_policy_id** liên quan.
- **lineage và các bản sao cần kiểm tra**.

Không nên ghi nội dung nhạy cảm làm **finding title** hoặc dùng secret thật để chứng minh lỗi scanner ở báo cáo phổ thông.

## 12. Ví dụ xuyên suốt: pipeline phân loại dữ liệu đơn hàng

Giả sử nền tảng bán hàng có:

- Orders DB với **customer_email**, **shipping_address** và **order_status**.
- Ticket hỗ trợ với trường văn bản tự do **message**.
- Event bus chuyển trạng thái đơn.
- Log lỗi ghi một số tham số request.
- Warehouse tổng hợp số đơn theo vùng.
- Staging chứa test fixture.

Mục đích nghiệp vụ là xử lý đơn, giao hàng, hỗ trợ và báo cáo; các mục đích này có yêu cầu dữ liệu khác nhau.

### 12.1. Kết quả scanner ban đầu

| Asset/field | Ground truth | Scanner dự đoán | Kết luận |
|---|---|---|---|
| orders.customer_email | PERSONAL_CONTACT | PERSONAL_CONTACT | TP với CONTACT |
| orders.shipping_address | PERSONAL_LOCATION | PERSONAL_LOCATION | TP với LOCATION |
| orders.order_status | NOT_PERSONAL_LOCATION | NOT_PERSONAL_LOCATION | TN với LOCATION |
| tickets.message (chứa địa chỉ theo ngữ cảnh) | PERSONAL_LOCATION | NOT_DETECTED | **FN với LOCATION** |
| test.fixture (có email thật) | PERSONAL_CONTACT | NOT_DETECTED | **FN với CONTACT** nếu đã quét; coverage gap nếu bị bỏ qua |
| logs.request_dump (chứa raw token) | AUTHENTICATION_SECRET | NOT_DETECTED | **FN với SECRET** nếu đã quét |
| analytics.region_count | AGGREGATED_METRIC | AGGREGATED_METRIC | Cần đánh giá thêm nhóm nhỏ/tái nhận diện |
| scanned_pdf_attachment | PERSONAL_IDENTITY | UNSUPPORTED_FORMAT | **Coverage gap**, không tính như TN |

Các ví dụ cần được kiểm tra bằng ground truth trong tình huống thật. Tên field và nhãn ở bảng chỉ minh họa logic chẩn đoán.

### 12.2. Tác động từ FN trong ticket

Nếu nhãn **message=INTERNAL/NOT_SENSITIVE**, hệ thống có thể đưa message vào:

- Dashboard phân tích lỗi hỗ trợ.
- Search index cho nhiều nhân viên.
- Prompt AI để tóm tắt ticket.
- Event hoặc file export cho hệ thống ngoài.
- Log/tracing khi xử lý lỗi.

Một FN ban đầu có thể làm dữ liệu đi qua **nhiều người nhận và vòng đời khác nhau**. Cần kiểm tra đường đi thực tế, không suy diễn rằng đã rò rỉ nếu chưa có evidence.

### 12.3. Cách giảm tác động ở kiến trúc

1. **Không đưa ticket body vào event** nếu consumer chỉ cần ID và trạng thái.
2. **Search index** có quyền theo ticket và field projection.
3. **Log allowlist** không ghi raw body hoặc token.
4. **AI pipeline** cần purpose, input minimization và recipient review riêng.
5. **Staging** dùng synthetic fixture, không mặc định dùng dữ liệu khách thật.
6. **Warehouse** chỉ nhận số liệu tổng hợp đã đánh giá, không nhận raw note.
7. **Catalog** đánh dấu field free text có thể nhạy cảm cho đến khi xác minh.
8. **Retention** theo mục đích và bản sao, không dựa duy nhất nhãn scanner.

**Không cần đợi model đạt recall tuyệt đối** mới có thể triển khai các kiểm soát giảm dữ liệu độc lập này.

## 13. Quy trình xử lý khi phát hiện false negative trong production

### Bước 1 — Xác nhận finding mà không tạo thêm bản sao nhạy cảm

Người có quyền xem mẫu theo quy trình, xác nhận category và ngữ cảnh. Ghi finding đã redacted và tham chiếu. Nếu dữ liệu chứa credential thực, xử lý theo quy trình secret exposure thích hợp; **không in raw credential vào ticket**.

### Bước 2 — Khoanh vùng phiên bản scanner và thời gian

Xác định:

- Rule/model version nào đã chạy.
- Asset/field và schema version nào bị ảnh hưởng.
- Khoảng thời gian mẫu lỗi có thể tồn tại.
- Có dataset/source tương tự cùng nguy cơ không.
- Những job nào không được quét hoặc quét không đầy đủ.

Không sửa nhãn của một cột rồi đóng finding khi vấn đề xuất phát từ **cả họ định dạng** hoặc **connector không hỗ trợ**.

### Bước 3 — Tạm giới hạn quyền và luồng sử dụng

Tùy mức tác động, có thể tạm:

- Chuyển asset sang NEEDS_REVIEW hoặc mức bảo vệ phù hợp.
- Dừng export mới hay tắt consumer đang nhận dữ liệu không cần.
- Giảm quyền read/search và bật masking.
- Ngừng ghi bản rõ vào log.
- Cô lập tập thử hoặc dữ liệu dẫn xuất đang chứa nội dung vượt phạm vi.

Việc áp dụng phải cân nhắc tính liên tục của dịch vụ quan trọng và có owner chịu trách nhiệm; nhưng không được mặc định giữ cách xử lý có nguy cơ rõ chỉ vì scanner cần thêm thời gian cải tiến.

### Bước 4 — Truy theo lineage và bản sao

Rà soát có hệ thống:

- Database và replica.
- API payload, event, queue, DLQ.
- Log, trace, APM và search index.
- BI/warehouse, export và notebook.
- Backup, snapshot và restore.
- Staging, test fixture và bộ dữ liệu đánh giá.
- Đối tác, vendor, pipeline AI và dữ liệu dẫn xuất.

Mục tiêu là xác định **nơi đã có dữ liệu**, **ai có thể truy cập**, **mục đích và retention nào áp dụng**, không chỉ tìm field ở nguồn.

### Bước 5 — Sửa nguyên nhân và kiểm thử

Có thể:

1. Bổ sung rule/ngữ cảnh hoặc cải thiện model.
2. Sửa coverage của connector.
3. Bổ sung nhãn từ schema/data owner.
4. Cập nhật policy mặc định cho free text, unknown format.
5. Tách dữ liệu nhạy cảm khỏi log/test/BI.
6. Tạo regression tests từ trường hợp đã redacted hoặc synthetic.
7. Đánh giá lại recall/FNR trên tập test độc lập.

Nếu phát hiện secret đã lộ, cần cân nhắc **thu hồi hoặc luân chuyển** theo quy trình thực tế; việc đổi nhãn không làm credential hết hiệu lực.

### Bước 6 — Xem điều kiện xử lý, retention và nghĩa vụ khác

Nếu dữ liệu đã dùng hoặc chia sẻ ngoài mục đích/điều kiện được phép, cần chuyển tới các vai trò security/privacy/legal/compliance phù hợp. Xem trách nhiệm xử lý sự cố hoặc thông báo theo quy định áp dụng, **không tự kết luận chỉ từ điểm FNR**.

Dữ liệu không còn căn cứ giữ cần được xử lý qua quy trình xóa/giảm nhận diện tương ứng, bao gồm bản sao trong khả năng kiểm soát. Với backup, cần chính sách vòng đời và reconcile sau restore.

### Bước 7 — Đóng finding bằng bằng chứng

Một FN chỉ nên được kết luận đã xử lý khi có:

- Phân loại/nhãn đúng và policy liên quan đã cập nhật.
- Rule/model/coverage đã sửa, có regression test.
- Các luồng nguy cơ cao được kiểm tra.
- Quyền, log, chia sẻ, retention và bản sao được xử lý phù hợp.
- Residual risk và quyết định người có thẩm quyền được ghi nhận.

**Closed finding** không đồng nghĩa mọi rủi ro bằng 0; phải nêu rõ giới hạn còn lại.

## 14. Kiểm thử để tìm FN và ngăn hậu quả

### 14.1. Kiểm thử detector theo category

~~~text
GIVEN a labeled evaluation set contains positive and negative samples
WHEN  classifier version v2 runs over all supported inputs
THEN  compute TP, FN, FP and TN per category
AND   report recall, FNR, precision and coverage
AND   report missing denominators as N/A
~~~

### 14.2. Kiểm thử nguồn phi cấu trúc và âm tính

~~~text
GIVEN a ticket includes a synthetic address hidden in free text
WHEN  data discovery scans the ticket
THEN  the expected PERSONAL_LOCATION category is detected
OR    the asset is routed to restricted review when detection is uncertain

GIVEN a file format is unsupported by the scanner
WHEN  classification workflow evaluates the file
THEN  state is UNSCANNED_OR_NEEDS_REVIEW
AND   not PUBLIC or VERIFIED_NOT_SENSITIVE
~~~

Sử dụng địa chỉ/token **giả có chủ đích** trong test; không đưa dữ liệu cá nhân production vào bộ test công khai.

### 14.3. Kiểm thử policy dù scanner bỏ sót

~~~text
GIVEN a new unreviewed field arrives in an order event
WHEN  a consumer requests the field
THEN  the contract allowlist excludes it
AND   no external export occurs before review

GIVEN purpose = OPERATIONS_REPORTING
WHEN  reporting job reads order data
THEN  result contains only approved aggregates
AND   raw customer contact and support notes are not included
~~~

### 14.4. Kiểm thử log và môi trường test

~~~text
GIVEN an application processes a fake secret and fake personal marker
WHEN  normal and error logging is exercised
THEN  marker values do not appear in approved log sinks

GIVEN non-production data is prepared
WHEN  provenance validation runs
THEN  no unapproved production-derived sensitive values are present
~~~

### 14.5. Kiểm thử regression và thay đổi schema

~~~text
GIVEN schema v3 introduces field "delivery_comment"
WHEN  schema review and scan run
THEN  field receives a reviewed or restricted pending label
AND   consumers cannot automatically export it

GIVEN a previous FN example has been remediated
WHEN  the classifier pipeline is upgraded
THEN  the example remains in the regression suite
AND   category-level recall is compared against the previous baseline
~~~

Các test minh họa yêu cầu; hệ thống chỉ có bằng chứng đáp ứng khi đã chạy trong môi trường thích hợp và kiểm tra kết quả thực tế.

## 15. Giám sát chất lượng phân loại và coverage

Một dashboard cần tách **số đo chất lượng detector** khỏi **tình trạng thực thi chính sách**.

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| **Detection** | Recall/FNR theo category | Bỏ sót bao nhiêu positive trong mẫu đánh giá |
| **Detection** | Precision/FPR theo category | Cảnh báo nhầm và chi phí review |
| **Detection** | FN có tác động cao | Số trường hợp cần ưu tiên, không chỉ tỷ lệ trung bình |
| **Coverage** | Tỷ lệ asset/field được quét thành công | Có bao nhiêu tài sản thực sự được kiểm tra |
| **Coverage** | Số định dạng/nguồn unsupported | Khoảng trống ngoài mô hình |
| **Coverage** | Tỷ lệ asset mới chưa scan | Độ trễ khi schema/hệ thống thay đổi |
| **Ground truth** | Tỷ lệ mẫu có reviewer xác nhận | Chất lượng dữ liệu đánh giá |
| **Ground truth** | Bất đồng và chính sách gắn nhãn thay đổi | Độ ổn định của tiêu chí positive |
| **Operational** | Thời gian xử lý FN và review backlog | Rủi ro tồn đọng |
| **Policy** | Số luồng export không đúng allowlist | Hiệu lực bảo vệ độc lập |
| **Lifecycle** | Số bản sao chưa gắn retention/owner | Khả năng xử lý dữ liệu ngoài mục đích |
| **Change** | Recall sau nâng cấp classifier | Phát hiện suy giảm chất lượng và drift |

### 15.1. Khi nào phải tái đánh giá?

- Thêm loại file/connector hoặc nguồn mới.
- Thêm schema field, DTO, event hoặc dữ liệu tự do mới.
- Đổi quốc gia/ngôn ngữ hoặc quy tắc nhận diện.
- Đổi purpose hoặc người nhận.
- Đổi phiên bản rule/model/threshold.
- Thêm sản phẩm AI, analytics, kho vector hoặc nhà cung cấp.
- Có false negative nghiêm trọng hoặc nhiều mẫu khó mới.
- Phát hiện việc scanner bỏ qua file lớn, binary hoặc asset lâu không quét.

Không tự quy định một lần scan mỗi năm là đủ cho mọi hệ thống; nhịp rà soát theo rủi ro và tần suất thay đổi thực tế.

## 16. False negative và dữ liệu phi cấu trúc, mã nguồn, AI

### 16.1. Free text và nội dung khách hàng

Một trường ghi chú có thể chứa **loại dữ liệu không biết trước**. Một scanner chỉ nhận diện email theo pattern sẽ bỏ qua nội dung địa chỉ hoặc thông tin nhạy cảm theo ngữ cảnh.

Cách bảo vệ:

- Giới hạn trường được thu và hướng dẫn người nhập.
- Cân nhắc phát hiện nội dung ở điểm nhập khi phù hợp.
- Phân quyền theo ticket hoặc bản ghi.
- Không serialize raw note vào log/event/BI.
- Dùng nhãn **POTENTIALLY_SENSITIVE** cho dữ liệu tự do chưa được review.
- Kiểm tra mẫu âm tính và thêm regression cases.

### 16.2. Source code, config và fixture

Secret scanner có thể bỏ qua:

- Secret có định dạng không biết.
- Thông tin nằm trong file binary hoặc archive.
- Nội dung trong branch/commit lịch sử.
- Fixture chứa dữ liệu khách thật nhưng trông giống test.
- PR comment, CI log và artifact bên ngoài phạm vi scanner.

Ngoài detector, cần **secret management**, quyền repository, CI artifact allowlist, synthetic test fixtures và quy trình xử lý secret đã lộ. Một FN không nên tự làm secret production được phép tồn tại trong Git.

### 16.3. AI-generated output và embedding

Một mô hình có thể tạo thông tin suy luận từ nhiều trường vốn không bị detector gắn cờ. Dữ liệu có thể xuất hiện trong prompt, log của pipeline, feature store, embedding, checkpoint hoặc phản hồi.

Không đánh đồng **embedding** với dữ liệu chắc chắn ẩn danh. Nếu có thể liên kết hoặc suy ra thông tin cá nhân, phải đánh giá theo mục đích, quyền, classification và retention phù hợp.

Các detector được huấn luyện trên văn bản thông thường có thể không phát hiện tốt dữ liệu dẫn xuất hoặc chuỗi mang ý nghĩa ngữ cảnh. Cần kết hợp **lineage và đánh giá tác động**.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| “Scan pass nên dữ liệu không nhạy cảm” | Bỏ qua FN và format chưa được hỗ trợ | Tách coverage, kết quả dự đoán và approval |
| Chỉ đo accuracy | Che giấu recall thấp của dữ liệu hiếm | Theo dõi recall/FNR theo category |
| Chỉ review positive alerts | Không phát hiện phần nhạy cảm trong predicted negative | Lấy mẫu và review âm tính |
| Tính FN trên asset chưa được quét như TN | Làm méo metric và tạo cảm giác an toàn | Báo UNSCANNED/coverage gap riêng |
| Không định nghĩa positive | TP/FN bị đảo nghĩa giữa các nhóm | Ghi rõ category, ground truth, đơn vị |
| Lấy mẫu âm tính không đại diện | Ước lượng sai cho production | Sampling phân tầng và báo cáo giới hạn |
| Không xử lý dữ liệu phi cấu trúc | Bỏ sót note, PDF, image, ticket | Kiểm kê loại file và review thích hợp |
| Chỉ dựa tên field | Bỏ sót nội dung nhạy cảm trong cột “notes” | Kết hợp nội dung, owner, schema và lineage |
| Tăng threshold chỉ để giảm cảnh báo | FN tăng mà không được theo dõi | Quyết định theo rủi ro và recall |
| Tất cả field thiếu nhãn đều PUBLIC | Trường mới có thể được export trái phạm vi | Mặc định an toàn và review |
| Nhãn đúng nhưng không áp policy | API/SQL/log vẫn trả raw | Field allowlist, authorization và test |
| Chỉ sửa scanner mà không truy bản sao | Dữ liệu đã lan qua log, BI, đối tác | Kiểm tra lineage và downstream |
| Đưa giá trị bí mật thật vào bug ticket | Tạo bản sao mới khi xử lý FN | Redaction và quyền riêng cho evidence |
| Nhận diện nhạy cảm rồi vẫn giữ vì “debug” | Overcollection và retention sai | Purpose-based minimization và xóa |
| Chỉ dùng model và không có review | Sai số/ngoại lệ thiếu người chịu trách nhiệm | Human review theo rủi ro |
| Giảm FNR bằng cách dán nhãn mọi thứ nhạy cảm | FP cao, mất khả năng phân biệt, không xử lý nhu cầu | Cải thiện detector và kiểm soát nhiều lớp |
| Quên data/category drift | Nhãn lỗi thời sau schema và workflow change | Re-scan, version, change trigger |
| Coi FNR=0 với 0 positive trong test | Dùng công thức sai | Báo N/A, bổ sung mẫu phù hợp |

## 18. Bài tập thực hành: phát hiện và xử lý FN trong hệ thống dữ liệu

Một ứng dụng có bốn luồng:

1. **Order DB:** cột email, địa chỉ giao, trạng thái đơn.
2. **Support:** nội dung ticket tự do và tài liệu đính kèm.
3. **Observability:** log API chứa metadata, một số request body.
4. **Analytics:** dataset tổng hợp theo vùng và notebook phân tích.

Bộ quét tự động chỉ kiểm tra database và CSV. Trong một bộ kiểm thử đã được reviewer xác minh có **150 positive** và **850 negative**. Kết quả scanner: **TP=120, FN=30, FP=40, TN=810**.

Ngoài ra, một file scan trong hệ thống hỗ trợ không được quét vì định dạng không hỗ trợ. Nhóm báo cáo định xem mọi trường không được gắn nhãn là **PUBLIC** để đẩy nhanh tích hợp BI.

### 18.1. Yêu cầu

1. Tính recall, FNR, precision, specificity, FPR và accuracy từ confusion matrix.
2. Giải thích vì sao file scan chưa được quét **không được tính TN**.
3. Phân biệt FN trong trường support message với lỗi không có connector cho file scan.
4. Đưa ra hai ví dụ vì sao nhãn thiếu không được tự hiểu là PUBLIC.
5. Thiết kế cách kiểm tra **predicted negatives** để tìm dữ liệu nhạy cảm bị bỏ sót.
6. Lập ma trận rủi ro cho log, support, BI và staging nếu metadata bị sai.
7. Đề xuất 4–6 biện pháp giảm rủi ro **không phụ thuộc tuyệt đối vào classifier**.
8. Đề xuất quy trình xử lý nếu phát hiện một credential có hiệu lực trong log.
9. Viết hai bài test hồi quy và một test policy export.
10. Nêu cách đánh giá lại khi detector hỗ trợ thêm PDF/image hoặc khi schema thay đổi.

### 18.2. Gợi ý lời giải về chỉ số

Tổng = 120 + 30 + 40 + 810 = **1.000**.

| Chỉ số | Phép tính | Kết quả |
|---|---:|---:|
| **Recall** | 120 / (120 + 30) | **80%** |
| **FNR** | 30 / (120 + 30) | **20%** |
| **Precision** | 120 / (120 + 40) | **75%** |
| **Specificity** | 810 / (810 + 40) | **≈95,29%** |
| **FPR** | 40 / (810 + 40) | **≈4,71%** |
| **Accuracy** | (120 + 810) / 1.000 | **93%** |

Với accuracy **93%**, hệ thống vẫn bỏ sót **20% số positive trong bộ kiểm thử**. Số này có ý nghĩa trong tập đánh giá đã định nghĩa; không tự suy rộng thành FNR thực của toàn bộ production.

**File scan không được quét:** báo **UNSCANNED/UNSUPPORTED_FORMAT**, yêu cầu review và kiểm soát xuất. Không dùng nó làm bằng chứng cho mô hình “dự đoán negative đúng”.

### 18.3. Gợi ý giảm rủi ro

| Luồng | Hành động |
|---|---|
| **Support** | Mặc định hạn chế với free text/tệp chưa review; quyền theo ticket, không xuất raw note không cần |
| **Logging** | Cấm token, credential, raw request body không cần; redaction và kiểm tra log sink |
| **Analytics** | Dùng field allowlist và số liệu tổng hợp; không cho BI đọc bản rõ tự do |
| **Staging/Test** | Synthetic data và provenance check, ngoại lệ production được kiểm soát |
| **Catalog** | Nhãn thiếu hoặc xung đột → NEEDS_REVIEW, không mặc định PUBLIC |
| **Detector** | Bổ sung coverage, review mẫu âm tính, regression cases, theo dõi FNR theo category |

Nếu phát hiện **credential có hiệu lực trong log**, phải đánh giá và ưu tiên **vô hiệu hóa/luân chuyển theo quy trình**, khoanh vùng quyền và bản sao, sửa logging, kiểm thử lại; chỉ dán nhãn HIGHLY_SENSITIVE không xử lý nguy cơ credential còn dùng được.

### 18.4. Kiểm thử minh họa

~~~text
GIVEN controlled synthetic free-text contains an address variation
WHEN  sensitive-data classifier runs
THEN  expected category is detected
OR    asset enters restricted manual review according to policy

GIVEN an unsupported document format is encountered
WHEN  inventory scan runs
THEN  coverage_state = UNSCANNED
AND   classification_state is not APPROVED_PUBLIC

GIVEN analytics purpose only needs regional order counts
WHEN  reporting job exports data
THEN  output excludes raw email, shipping address and support notes
AND   export respects recipient field allowlist
~~~

Để kết luận chất lượng cải thiện, cần chạy lại trên tập có ground truth và kiểm chứng các bản sao đã nhận dữ liệu trước khi sửa lỗi.

## 19. Checklist triển khai kiểm soát False negative

- [ ] Đã định nghĩa rõ category được đo, đơn vị mẫu và thế nào là positive/negative.
- [ ] Có confusion matrix, recall/FNR và precision/FPR theo từng category quan trọng.
- [ ] Không dùng accuracy làm chỉ số duy nhất, nhất là dữ liệu nhạy cảm hiếm.
- [ ] Có ground truth và quy trình adjudication cho những trường hợp khó.
- [ ] Bộ kiểm thử gồm định dạng phổ biến, ngữ cảnh khó, ngôn ngữ và schema biến đổi.
- [ ] Có kế hoạch kiểm tra mẫu **predicted negative**, không chỉ review cảnh báo.
- [ ] Có theo dõi coverage cho nguồn, file type, thời điểm và asset mới.
- [ ] Tách **FN của detector**, **coverage gap**, **lỗi phê duyệt nhãn** và **policy enforcement failure**.
- [ ] Unknown/unsupported/unreviewed không tự biến thành PUBLIC.
- [ ] Threshold được chọn theo tác động và chi phí FN/FP, có đo hiệu quả.
- [ ] Có kiểm soát giảm dữ liệu độc lập: API/event allowlist, role, record scope, masking.
- [ ] Log, trace, queue, BI, export, backup và test nằm trong data map.
- [ ] Dữ liệu nhạy cảm trong source code hoặc fixture được xử lý theo loại, không chỉ nâng nhãn.
- [ ] Có lineage và quy trình xem lại bản sao khi phát hiện FN.
- [ ] Retention/xóa được thực thi và xác minh theo mục đích, không chỉ lưu metadata.
- [ ] Secret bị lộ được xử lý thu hồi/luân chuyển khi phù hợp, không chỉ đổi classification.
- [ ] Có regression tests từ trường hợp FN đã xử lý và đánh giá lại khi model/schema/nguồn đổi.
- [ ] Mỗi finding có owner, severity, quyết định, bằng chứng và thời điểm review.
- [ ] Không báo FNR=0 khi mẫu không có positive hoặc chưa đủ kiểm chứng.
- [ ] Báo cáo rõ giới hạn sampling, coverage và residual risk.

**Ghi nhớ:** **False negative** trong phân loại tự động là **dữ liệu thực sự cần phát hiện nhưng hệ thống dự đoán không có**, làm tăng khả năng xử lý sai mức bảo vệ. Để kiểm soát FN, tổ chức cần **định nghĩa ground truth, đo recall/FNR, kiểm tra mẫu âm tính, quản lý vùng chưa được quét, phát hiện drift và triển khai nhiều lớp bảo vệ**. Một classifier tốt hỗ trợ quyết định; **data minimization, mục đích xử lý, field allowlist, quyền, masking, retention, xóa và kiểm tra bản sao** mới giúp hạn chế tác động khi classifier vẫn có sai số.
