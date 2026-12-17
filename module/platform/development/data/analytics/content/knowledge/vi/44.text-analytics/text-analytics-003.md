# Xử lý thông tin nhận dạng trong dữ liệu văn bản

## Mục tiêu học tập

Trong chương **Phân tích văn bản** thuộc module **DATA_ANALYTICS**, nhiều câu hỏi kinh doanh được trả lời từ nội dung tự do: yêu cầu hỗ trợ, phản hồi người dùng, đánh giá sản phẩm, email, biên bản chăm sóc khách hàng hay lý do huỷ booking. Nhưng một trường văn bản tưởng như chỉ dùng để phân loại chủ đề có thể chứa **tên, số điện thoại, email, địa chỉ, mã tài khoản, mã booking liên kết với người dùng hoặc thông tin nhạy cảm**.

Bài học trả lời câu hỏi trọng tâm:

> **Làm thế nào nhận diện, hạn chế, che hoặc thay thế thông tin có thể xác định một cá nhân trong văn bản trước khi thực hiện phân tích, đồng thời đo được chất lượng xử lý và tránh làm mất ý nghĩa nghiệp vụ?**

Sau bài, người học có thể:

1. Phân biệt **thông tin nhận dạng trực tiếp**, **định danh gián tiếp/quasi-identifier**, **dữ liệu nhạy cảm**, bí mật bảo mật và thông tin nghiệp vụ thông thường.
2. Nhận ra rủi ro từ **văn bản không cấu trúc**: định danh nằm trong câu, bị tách bằng dấu cách, viết tắt, bị OCR sai hoặc xuất hiện trong dữ liệu đính kèm.
3. Phát biểu **mục đích sử dụng và dữ liệu tối thiểu cần giữ** trước khi thu thập, lưu hoặc đưa văn bản vào mô hình.
4. Phân biệt **masking/redaction**, **pseudonymization**, **tokenization**, **hash/HMAC**, **generalization**, **aggregation** và **anonymization**, không gọi việc thay tên bằng mã là vô danh tuyệt đối.
5. Thiết kế pipeline gồm **ingestion → quarantine → detection → human review/risk gate → transformation → analytics zone**, có quyền truy cập, retention và audit trail.
6. Phối hợp **regex, dictionaries, NER, context rules và human QA**, đồng thời chỉ ra false positive/false negative của từng kỹ thuật.
7. Xử lý Unicode tiếng Việt, dấu, viết tắt, boundary, overlapping spans và thứ tự thay thế mà không làm sai vị trí ký tự.
8. Tính **precision, recall, F1 ở mức span**, phân biệt với đánh giá mức document và đánh giá rủi ro.
9. Đo sai số theo **loại định danh, mức độ nghiêm trọng, nguồn dữ liệu và nhóm ngôn ngữ**, không chỉ báo accuracy tổng.
10. Giữ đúng ý nghĩa chủ đề, intent, complaint reason và số lượng phản hồi sau khi che thông tin không cần thiết.
11. Biết khi nào **không được xuất raw text, gửi dữ liệu tới dịch vụ ngoài, lưu vào logs, embeddings hoặc báo cáo mẫu nhỏ**.
12. Thực hành dữ liệu giả lập **12 ticket**, trong đó có **20 span định danh cần xử lý**, mã Python/pandas, base R và SQL PostgreSQL.
13. Xây checklist QA/monitoring, phân định trách nhiệm data owner, security/privacy owner, analyst và reviewer.
14. Đưa ra **khuyến nghị phân tích có căn cứ**, tách rõ đo chất lượng phát hiện định danh khỏi tuyên bố tuân thủ pháp lý.

> **Tất cả tên, mã, số liên hệ, địa chỉ và ticket trong bài đều được tạo cho mục đích học tập**, không phải dữ liệu của khách hàng thật. Các địa chỉ email dùng miền dành cho ví dụ `example.test`. Quy tắc nhận dạng trong bài chỉ là **prototype minh họa**, không phải bộ lọc an toàn đủ để xuất bản dữ liệu thật hoặc cam kết tuân thủ mọi luật/quy định. Khi triển khai cần đánh giá theo chính sách tổ chức và nghĩa vụ pháp lý hiện hành cùng người phụ trách chuyên môn.

## 1. Vì sao phân tích văn bản có rủi ro nhận dạng?

Một trường `comment_text` có thể chứa:

> “Tôi là Lan Chi, email lan.chi@example.test, tài khoản ACCT-0001 không đăng nhập được.”

Người phân tích có thể chỉ muốn biết phản hồi thuộc chủ đề **đăng nhập**. Để phân loại chủ đề, không cần giữ nguyên tên, email hoặc mã tài khoản. Nếu chuyển nguyên câu vào file CSV, notebook, prompt, log hoặc hệ thống gắn nhãn bên ngoài, ba định danh có thể được sao chép sang nơi có quyền truy cập rộng hơn.

Rủi ro không chỉ là dữ liệu bị lộ trực tiếp:

- Một đối tượng có thể được **liên kết** qua mã booking, ID ticket, thời gian giao dịch, địa chỉ hiếm.
- Một tập dữ liệu đã che tên vẫn có thể được **tái nhận dạng** bằng cách kết hợp thông tin khác.
- Mô hình NLP có thể **ghi nhớ** chuỗi định danh trong quá trình huấn luyện hoặc sinh lại chúng khi được hỏi.
- Embedding/vector index có thể lưu nội dung rất gần câu gốc và hỗ trợ truy hồi thông tin riêng tư.
- Báo cáo có nhóm quá nhỏ hoặc trích dẫn nguyên văn có thể tiết lộ trải nghiệm của một cá nhân.
- Một lỗi redaction trong một trường có thể bị nhân bản qua dashboards, exports và các bản sao backup.

**Quy tắc thực tế:** dữ liệu được phép nhìn thấy không đồng nghĩa **mọi mục đích sử dụng và mọi nơi lưu dữ liệu đều được phép**.

### 1.1. Đặt mục đích phân tích rõ ràng

Ví dụ câu hỏi kinh doanh:

- Trong tháng, chủ đề phản hồi nào tăng?
- Bao nhiêu yêu cầu liên quan đến đăng nhập, booking, thông báo?
- Khác biệt về chủ đề có gắn với nhóm sản phẩm/thiết bị không?
- Một thay đổi UX có làm giảm tỷ lệ phản hồi về lỗi OTP không?

Các câu hỏi này thường có thể giải ở mức **nội dung đã làm sạch** và **đặc trưng chủ đề**, không cần công khai điện thoại hoặc email.

Để **phản hồi trực tiếp khách hàng**, đội hỗ trợ có thể cần thông tin liên hệ trong hệ thống có quyền và chính sách riêng. Đây là **mục đích khác** với kho phân tích tổng hợp. Không yêu cầu xoá thông tin cần thiết cho vận hành hợp lệ; yêu cầu **giới hạn và phân tách** theo mục đích/quyền.

## 2. Thông tin nào có thể nhận dạng cá nhân?

Không có một danh sách regex hoàn chỉnh. Phân loại dưới đây nhằm chọn xử lý phù hợp theo bối cảnh, không thay thế định nghĩa pháp lý áp dụng.

| Loại | Ví dụ tổng quát | Rủi ro và xử lý |
| --- | --- | --- |
| **Tên cá nhân** | “Lan Chi”, “Mai Phương” | Nhận dạng trực tiếp hoặc khi kết hợp thuộc tính |
| **Email cá nhân** | `lan.chi@example.test` | Liên hệ được; có thể chứa tên trong local-part |
| **Số điện thoại** | Số di động trong nội dung | Nhận dạng/liên hệ, có nhiều cách viết |
| **Địa chỉ cụ thể** | Số nhà + đường + khu vực | Định vị người/hộ gia đình |
| **Mã tài khoản** | `ACCT-0001` | Có thể map trực tiếp sang user nội bộ |
| **Mã booking/đơn hàng** | `BOOK-1003` | Định danh gián tiếp, dễ liên kết với khách |
| **Số giấy tờ/bank/card** | Số ID hoặc thông tin thanh toán | Có thể có rủi ro cao, cần rule và escalation riêng |
| **Ngày sinh/vị trí chi tiết** | Ngày sinh + xã/phường | Kết hợp thành quasi-identifier |
| **Thông tin sức khỏe, đời sống riêng** | Nội dung nhạy cảm tùy ngữ cảnh | Có thể cần kiểm soát nghiêm ngặt hơn |
| **Mật khẩu, token, OTP** | Bí mật xác thực | Phải được che/loại bỏ theo chính sách bảo mật, ngay cả khi không xác định danh tính một mình |
| **Nội dung nghiệp vụ thông thường** | “Ứng dụng báo lỗi HTTP 404” | Không tự coi mã lỗi 404 là số liên hệ |
| **Email hộp thư chung** | `support@example.test` | Một địa chỉ liên lạc tổ chức; có thể không là PII của cá nhân nhưng vẫn theo data policy |

Một **mã booking** có thể không chứa tên nhưng vẫn được xem là định danh cần bảo vệ nếu có bảng liên kết tới khách hàng. Giá trị nào là “nhạy cảm” phải xét **context, khả năng truy cập bảng đối chiếu và hậu quả tái nhận dạng**.

### 2.1. Direct identifier và quasi-identifier

**Direct identifier** có thể xác định hoặc liên hệ một người tương đối trực tiếp: tên kết hợp thông tin, email, số liên hệ, số giấy tờ.

**Quasi-identifier** thường không nhận dạng riêng lẻ nhưng khi kết hợp sẽ làm hẹp nhóm ứng viên: tháng sinh + vùng nhỏ + công việc hiếm, thời điểm booking chính xác + địa điểm đặc biệt.

**Một token ngẫu nhiên cũng có thể là personal data** nếu tổ chức vẫn có bảng map token ↔ người. Không nên công bố “ẩn danh hoàn toàn” chỉ vì thay tên bằng ID.

### 2.2. Sensitive text không phải lúc nào cũng có một định dạng

Một câu như “tôi cần điều chỉnh giao nhận vì đang điều trị bệnh…” có thể tiết lộ hoàn cảnh sức khoẻ dù không có điện thoại, email hoặc mã giấy tờ. Regex chỉ bắt định dạng chắc chắn sẽ bỏ lỡ **nội dung theo ngữ nghĩa**; quy trình triage và annotation cần bao phủ rủi ro này.

### 2.3. Bí mật bảo mật khác PII nhưng cùng phải kiểm soát

API key, OTP, mật khẩu hoặc đường link khôi phục tài khoản có thể không phải identifier, nhưng **không được giữ trong analytical logs hay trích dẫn**. Một hệ thống privacy-aware nên có luồng phát hiện secrets song song và **chặn xuất** khi rủi ro cao. Đừng chỉ triển khai PII regex rồi coi dữ liệu an toàn để chia sẻ.

## 3. Vòng đời dữ liệu: chọn bảo vệ ở khâu nào?

Một thiết kế phân vùng:

~~~mermaid
flowchart TD
    A["Nguồn ticket / phản hồi / email"] --> B["Raw intake có quyền hạn chế"]
    B --> C["Source QC & maturity"]
    C --> D["Nhận diện identifiers / secrets"]
    D --> E{"Review / risk gate"}
    E -->|"Không đạt"| F["Quarantine + reviewer có quyền"]
    E -->|"Đạt"| G["Redacted / pseudonymized text"]
    G --> H["Analytics dataset theo mục đích"]
    H --> I["Topic / intent / sentiment / aggregate"]
    I --> J["Privacy-safe reporting"]
    F --> D
    J --> K["Retention / access review / deletion"]
~~~

### 3.1. Raw intake

- Chỉ tài khoản/service được cấp quyền mới đọc raw.
- Mã hoá khi lưu và truyền dữ liệu, phân quyền theo role/need-to-know.
- Không ghi raw vào exception logs, telemetry, debug prints, notebook output hoặc issue tracker.
- Đặt retention/backup policy trước khi nhân bản dữ liệu.
- Kiểm nguồn dữ liệu có được phép sử dụng cho đúng **mục đích phân tích** hay không.

### 3.2. Detection và risk gate

- Dùng rules/detectors trên dữ liệu chưa được xuất cho analytics zone.
- Ghi metadata an toàn về loại, số lượng, confidence hoặc review status; không log full matched raw values.
- Khi còn loại nhạy cảm không xử lý được hoặc detector fail, **fail closed** theo policy: đưa vào quarantine, không thay bằng việc xuất raw.
- Nếu cần review, reviewer truy cập qua công cụ có quyền, audit access và retention có kiểm soát.

### 3.3. Analytics zone

Chỉ giữ những trường đã được phê duyệt, ví dụ:

- Thời điểm/kỳ đã làm tròn phù hợp.
- Topic/intent và mức ưu tiên nghiệp vụ.
- Văn bản sau redaction nếu thật sự cần cho NLP.
- Khóa đối tượng giả danh nếu cần phân tích lặp lại, có scope/key management riêng.
- Các đặc trưng tổng hợp đủ lớn nếu chỉ làm báo cáo.

**Không mặc nhiên giữ toàn bộ raw text đã redacted** khi đã đủ dùng chỉ topic labels hoặc counts.

## 4. Redaction, masking, pseudonymization, tokenization và anonymization

| Kỹ thuật | Ví dụ | Có thể liên kết nhiều bản ghi? | Rủi ro còn lại |
| --- | --- | --- | --- |
| **Redaction** | “email [EMAIL]” | Không liên kết theo chính email | Context còn tiết lộ danh tính |
| **Partial masking** | “***…1234” | Có thể, qua 4 chữ số cuối | Dễ liên kết ở nhóm nhỏ |
| **Random tokenization** | “user → tok_X7…” | Có, nếu token ổn định | Mapping table có thể khôi phục |
| **HMAC pseudonymization** | HMAC(secret, normalized identifier) | Có theo key/scope | Còn linkability, key compromise |
| **Plain hash** | SHA256(phone) | Có, thường dễ đoán | Dictionary/brute force trên phone/email |
| **Generalization** | Ngày cụ thể → tháng | Có thể giảm | Kết hợp thuộc tính khác vẫn re-ID |
| **Aggregation** | 80 ticket login / kỳ | Thường giảm theo số lượng | Nhóm quá nhỏ/differencing |
| **True anonymization** | Không thể nhận dạng lại bằng phương tiện hợp lý trong ngữ cảnh | Không theo mục tiêu | Khó bảo đảm; cần đánh giá re-identification risk |

### 4.1. Redaction có ích cho topic modelling

Trước:

> “Không nhận mã OTP trên số +84 900 000 002 cho ACCT-0002.”

Sau:

> “Không nhận mã OTP trên số [PHONE] cho [ACCOUNT].”

Các từ “không nhận mã OTP” vẫn giữ tín hiệu **đăng nhập/xác thực**. Nếu xoá cả câu chỉ vì chứa điện thoại, mô hình có thể mất thông tin topic cần phân tích; nếu giữ nguyên điện thoại, không cần thiết và rủi ro cao.

Nhưng placeholder loại **[ACCOUNT]** vẫn nói rằng khách đang có tài khoản, và các chi tiết còn lại có thể nhạy cảm. **Redaction không đồng nghĩa anonymization**.

### 4.2. Tokenization có thể hợp lệ khi cần hành vi lặp lại

Ví dụ để đếm **unique users phản hồi về OTP trong 30 ngày**, cần biết nhiều ticket có cùng chủ thể không. Random token hoặc HMAC ổn định theo mục đích có thể giúp group mà không đưa raw ID vào analytics tables.

Yêu cầu:

- Token scope rõ (theo môi trường/dataset/purpose), tránh cross-dataset linking không cần thiết.
- Secret/key không nằm trong notebook và không viết vào log.
- Token-to-raw mapping, nếu có, nằm trong kho tách biệt với quyền chặt hơn.
- Rotation, revocation và deletion policy phù hợp.
- Token không tự mất tính personal data chỉ vì khó đọc.

### 4.3. Vì sao không dùng plain SHA256(email)?

Email/số điện thoại có **không gian đoán được**. Kẻ có danh sách ứng viên có thể hash từng giá trị và so với hash được xuất. Đây là tấn công dictionary, không cần đảo ngược SHA256 về mặt toán học.

**HMAC với khóa bí mật riêng** giúp chống lookup bằng danh sách công khai nếu key được bảo vệ, nhưng không làm dữ liệu tự động vô danh; khóa bị lộ hoặc token được liên kết với các trường hiếm vẫn có thể làm lộ danh tính.

### 4.4. Dùng các ký hiệu type có thể làm mất và giữ thông tin khác nhau

- `[PERSON]` xóa surface name, giữ dấu có nhắc đến người.
- `[EMAIL]` giữ ngữ cảnh “hệ thống gửi email” để phân loại intent.
- `[BOOKING]` giữ câu “BOOKING không hiển thị”, hữu ích cho chủ đề đặt chỗ.
- `[ADDRESS]` có thể cần **xóa cả một mệnh đề** nếu phần còn lại dễ nhận dạng.
- Với token bí mật, đôi khi **loại hẳn** chứ không giữ placeholder theo chính sách.
- Với highly sensitive narratives, có thể phải chỉ giữ topic/aggregate và **không cho nội dung đi qua NLP thông thường**.

Không có một kiểu che “giữ nguyên utility, xóa hết risk” cho mọi tác vụ. Cần **data minimization và risk assessment theo mục đích**.

## 5. Nhận diện thông tin trong văn bản: kiến trúc nhiều lớp

Một detector hữu dụng có thể kết hợp:

1. **Structured-field knowledge:** nếu nguồn có account/user ID trong cột riêng, dùng schema và join policy trước khi dựa vào text.
2. **Regex/patterns:** email, điện thoại, mã booking có format ổn định.
3. **Dictionaries/lexicons:** tên hoặc địa danh được kiểm duyệt cho môi trường thử nghiệm, không dùng danh sách thật công khai.
4. **Named Entity Recognition (NER):** nhận diện tên người, tổ chức, địa điểm theo ngữ cảnh.
5. **Context rules:** “mã lỗi 404” khác “số liên hệ 09…”, email hộp thư chung khác email cá nhân.
6. **Secret detectors:** API key, OTP/password, token, payment data.
7. **Human QA:** kiểm các trường hợp khó, mẫu ngẫu nhiên và các nhóm ngôn ngữ/format hiếm.
8. **Risk gate:** khi detector/QA không đạt, chặn xuất raw hoặc chuyển để xét duyệt có quyền.

### 5.1. Ưu điểm và giới hạn

| Phương pháp | Mạnh ở đâu? | Điểm yếu |
| --- | --- | --- |
| Regex | Format rõ; chạy nhanh; dễ audit | Sai format, tên/địa chỉ linh hoạt |
| Dictionary | Tên/đơn vị đã biết, toy demo | Thiếu tên mới, viết tắt và lỗi chính tả |
| NER | Ngữ cảnh, đa dạng surface form | False negatives với tiếng Việt/OCR; cần labeled data |
| Context disambiguation | Giảm nhầm mã lỗi/email chung | Rules phức tạp, drift và đa nghĩa |
| Human review | Đánh giá ngữ nghĩa và rủi ro | Tốn công, reviewer vẫn xem raw |
| Model ensemble | Có thể tăng recall | Tăng complexity, phụ thuộc model và threshold |

**Regex-only không đạt tiêu chí an toàn chỉ vì F1 cao trên vài ví dụ được viết đúng format.** Một email viết “lan (a còng) mail chấm test”, địa chỉ chỉ là biệt danh địa phương hoặc ảnh đính kèm có giấy tờ đều có thể thoát regex.

### 5.2. False negatives thường nghiêm trọng hơn false positives

Nếu detector bỏ sót một số điện thoại, analytics dataset có thể chứa định danh thật. Nếu detector che nhầm một mã lỗi, phân tích chủ đề có thể kém chính xác.

Vì vậy đánh giá có ít nhất hai chiều:

- **Privacy risk:** false negatives theo loại/risk tier.
- **Analytic utility:** false positives làm mất tín hiệu, chủ đề/sentiment, số lượng và nhóm.

Không tối ưu F1 tổng rồi bỏ qua recall của **loại định danh rủi ro cao**.

## 6. Tiếng Việt, Unicode và chuỗi nhận dạng bất quy tắc

### 6.1. NFC và NFKC

Văn bản tiếng Việt có dấu có thể được mã hoá bằng:

- Ký tự đã có dấu sẵn, ví dụ `ắ`.
- Ký tự cơ sở và dấu kết hợp Unicode.

Hai hình thức nhìn giống nhau nhưng chuỗi byte khác, có thể làm regex/dictionary match sai. **Unicode normalization NFC** thường giúp đưa về dạng nhất quán:

~~~python
import unicodedata

def nfc(text):
    return unicodedata.normalize("NFC",text)

assert nfc("a\u0301")=="á"
~~~

**NFKC** có thể thay đổi thêm các ký tự compatibility và ký hiệu, nên cần cân nhắc nếu bản gốc liên quan mã/tài khoản hoặc phải giữ offset. **Không xoá dấu tiếng Việt tùy tiện** rồi bảo rằng tên/địa chỉ đã chuẩn hóa đủ.

### 6.2. Chú ý vị trí span/offset

Một NER detector có thể trả về tuple:

\[
(start,\ end,\ type)
\]

với \(start\) tính **inclusive**, \(end\) tính **exclusive** trên chuỗi đã chuẩn hóa. Nếu detect trên NFC nhưng redact trên raw bytes hoặc raw string trước normalization, offsets có thể lệch.

Pipeline an toàn:

1. Normalize text một lần, theo policy rõ.
2. Chạy detectors trên **chính normalized text đó**.
3. Kiểm span bounds và overlaps.
4. Redact trên **cùng normalized text**, hoặc xây explicit offset mapping nếu buộc giữ raw.
5. Không đưa raw vào analytic outputs.

### 6.3. Token boundaries, dấu cách và prefix +84

Một số định dạng số điện thoại giả lập có thể là:

- `+84 900 000 002`.
- `0900 000 005`.
- `0900.000.007`.
- `0912-345-611`.

Một regex chỉ nhận mười chữ số liên tiếp có thể bỏ sót các format với dấu cách/dấu chấm. Ngược lại, regex quá rộng có thể nhận nhầm **ngày, mã booking, HTTP status hoặc một chuỗi số trong nội dung kỹ thuật**.

Do đó cần **candidate detection → normalization/validation theo context → audit**. Không xây công cụ thu thập/suy ra liên hệ từ tập số thực không được phép sử dụng.

### 6.4. OCR, lời nói, file đính kèm

Thông tin có thể nằm trong:

- Ảnh giấy tờ, hợp đồng, ảnh màn hình.
- PDF scan, ảnh tài khoản.
- Transcript từ tổng đài, voice notes.
- OCR text với lỗi “O”/“0” hoặc dấu bị mất.
- Metadata tên file chứa họ tên/số điện thoại.

Nếu chỉ xử lý `comment_text` mà cho tải file đính kèm tới vector index, pipeline vẫn có thể rò rỉ dữ liệu. Cần inventory các **modality và metadata**, kiểm quality OCR hoặc chuyển review khi không thể bảo đảm.

## 7. Gold annotations và mức đo cần xác định trước

Để đo chất lượng, nên có một **annotation guideline**:

- Loại span (PERSON, PHONE, EMAIL, ADDRESS, ACCOUNT, BOOKING, SECRET...).
- Khi nào mã booking liên kết khách được coi là identifier cần che.
- Ranh giới: dấu câu liền kề có nằm trong span không?
- Email hộp thư chung có được coi là personal identifier không?
- Person entity có bao gồm đại từ hay chức danh không?
- Span chồng lấn thì chọn loại nào/ưu tiên gì?
- Địa chỉ toàn mệnh đề hay chỉ số nhà + đường?
- Khi ambiguity/risk tier cao, triage như thế nào?

### 7.1. Gold standard không được sinh từ cùng detector

Nếu dùng regex để tự tạo nhãn “gold” rồi đánh giá cũng regex đó, recall sẽ có vẻ hoàn hảo do **label leakage/circular evaluation**. Cần nhãn độc lập do annotator đọc theo guideline, có adjudication khi bất đồng.

Trong bài học, gold được **tạo thủ công cho dữ liệu giả lập** và chỉ phục vụ minh họa cách tính. Những nhãn này không phải tập kiểm định nghiệp vụ.

### 7.2. Đo ở mức nào?

| Mức | Ví dụ metric | Nguy cơ khi chỉ nhìn |
| --- | --- | --- |
| Document-level | Ticket có chứa ≥1 PII không? | Vẫn có thể bỏ sót tên khi đã tìm thấy phone trong cùng ticket |
| Span-level exact | Match đúng (start,end,type) | Khắt khe với boundary; cần guideline |
| Token-level | Precision/recall theo token | Có thể thưởng partially redacted identifier |
| Risk-weighted | Recall theo high-risk type | Trọng số phải được phê duyệt |
| Operational | Số bản ghi bị chặn/review, SLA xử lý | Không trực tiếp đo leakage còn lại |
| Utility | Topic classification sau redaction | Không chứng minh privacy nếu utility tốt |

**Span-level exact** được dùng trong case chính để dễ kiểm tay; khi production cần thêm manual privacy audits và downstream risk review, không chỉ một F1.

## 8. Tình huống thực hành: 12 ticket giả lập

Trong tình huống này, một hệ thống phân tích phản hồi muốn đếm topic mà **không giữ thông tin liên hệ, account IDs, booking IDs hoặc địa chỉ** trong tập dữ liệu phân tích. Dữ liệu là 12 ticket synthetic; text đã được chủ đích viết để có cả các mẫu dễ nhận diện và trường hợp khó.

### 8.1. Danh sách ticket

| ID | Topic được gán từ nghiệp vụ | Nội dung giả lập |
| --- | --- | --- |
| **T01** | login | Tôi là Lan Chi, email lan.chi@example.test, tài khoản ACCT-0001 không đăng nhập được. |
| **T02** | login | Không nhận OTP trên số +84 900 000 002 cho ACCT-0002. |
| **T03** | booking | Hợp đồng BOOK-1003 không hiển thị; email minh.anh@example.test. |
| **T04** | profile | Tôi là Bình An, cần sửa địa chỉ giao chìa khóa: số 12 đường Sao, Quận Giả Lập. |
| **T05** | booking | Thanh toán BOOK-1005 bị trùng. SĐT 0900 000 005. |
| **T06** | other | Ứng dụng báo lỗi HTTP 500 khi tìm phòng. |
| **T07** | notification | Tôi là Hà My, email hamy@example.test và số 0900 000 007. |
| **T08** | login | ACCT-0008 muốn đổi số nhận thông báo. |
| **T09** | booking | Tôi đã đặt BOOK-1009, trạng thái chờ xác nhận. |
| **T10** | login | Email thao.nguyen@example.test bị từ chối; tài khoản ACCT-0010. |
| **T11** | profile | Mai Phương yêu cầu xóa số 0912 345 611 trong hồ sơ. |
| **T12** | other | Ngày 2026-09-12, mã lỗi HTTP 404 lặp lại. Email support@example.test là hộp thư chung. |

**Những mã, tên, số và địa chỉ này không tương ứng với khách hàng thật.** Tránh sao chép raw format này vào dashboard production để trình bày rằng “đã ẩn danh”; dữ liệu demo chỉ được dùng như bài toán phát triển/kiểm tra code.

### 8.2. Quy ước gold spans của case

Quy ước giảng dạy:

- **PERSON**: “Lan Chi”, “Bình An”, “Hà My”, “Mai Phương”.
- **EMAIL**: bốn địa chỉ email cá nhân trong T01/T03/T07/T10.
- **PHONE**: bốn số liên hệ trong T02/T05/T07/T11.
- **ACCOUNT**: bốn mã ACCT trong T01/T02/T08/T10.
- **BOOKING**: ba mã BOOK trong T03/T05/T09.
- **ADDRESS**: một cụm “số 12 đường Sao, Quận Giả Lập” ở T04.
- `support@example.test` ở T12 được **giả định là hộp thư tổ chức**, không là thông tin xác định một **cá nhân** theo guideline của case. Nếu chính sách thực tế yêu cầu che *mọi email*, nó vẫn phải che; metric gold PII cá nhân và data policy có thể khác.

Tổng gold:

| Loại | Số span |
| --- | ---: |
| PERSON | **4** |
| EMAIL | **4** |
| PHONE | **4** |
| ACCOUNT | **4** |
| BOOKING | **3** |
| ADDRESS | **1** |
| **Tổng** | **20** |

**Có 10/12 ticket chứa ít nhất một span cần xử lý**, T06 và T12 không có personal-identifier gold theo guideline nêu trên.

### 8.3. Mục tiêu phân tích được giữ lại

Topic counts:

| Chủ đề | Số ticket | Tỷ trọng trong 12 |
| --- | ---: | ---: |
| login | **4** | **33,33%** |
| booking | **3** | **25,00%** |
| profile | **2** | **16,67%** |
| other | **2** | **16,67%** |
| notification | **1** | **8,33%** |
| **Tổng** | **12** | **100%** |

Những số này là **nhãn chủ đề đã khai báo để luyện phân tích**, không phải kết quả phân loại tự động từ raw text. Mục tiêu sau redaction là **giữ được nội dung cần để phân loại**, đồng thời không xuất định danh không cần thiết.

### 8.4. Detector cố ý chưa hoàn hảo

Prototype dùng:

- Regex EMAIL → phát hiện **5** email-like strings, gồm hộp thư chung T12 → **một false positive** theo gold cá nhân.
- Regex PHONE → phát hiện đúng **4** số synthetic.
- Regex ACCOUNT → **4**.
- Regex BOOKING → **3**.
- Từ điển PERSON chỉ biết **Lan Chi, Bình An, Hà My** → **3**, **bỏ sót Mai Phương**.
- Pattern ADDRESS minh họa biết đúng một địa chỉ giả lập → **1**.

Tổng predictions = \(5+4+4+3+3+1=\boxed{20}\), nhưng:

\[
\boxed{TP=19,\quad FP=1,\quad FN=1}.
\]

**False negative PERSON “Mai Phương” còn trong văn bản sau che** là lý do quan trọng để không coi prototype này là bộ lọc production-safe.

## 9. Thiết kế phép đánh giá: đừng đánh đồng việc thấy một PII với che hết PII

Precision ở mức **exact (span start,end,type)**:

\[
Precision=\frac{TP}{TP+FP}
=\frac{19}{20}=\boxed{95\%}.
\]

Recall:

\[
Recall=\frac{TP}{TP+FN}
=\frac{19}{20}=\boxed{95\%}.
\]

F1:

\[
F_1=\frac{2PR}{P+R}=\boxed{95\%}.
\]

Không có lý do để kết luận “an toàn 95%” từ F1=95%; **một tên người còn lộ** có thể khiến toàn bộ bản ghi đó không được phép đưa vào analytics dataset.

### 9.1. So sánh với document-level metric

Mọi ticket có gold PII đều có ít nhất một match từ prototype: T11 còn PHONE dù bị bỏ sót PERSON. T12 không có personal gold nhưng email chung bị match.

Nếu chỉ hỏi “ticket có PII không?”:

\[
TP_{doc}=10,\quad FP_{doc}=1,\quad FN_{doc}=0,\quad TN_{doc}=1.
\]

\[
Precision_{doc}=10/11\approx90{,}91\%,\quad
Recall_{doc}=10/10=100\%.
\]

**Document recall 100% vẫn đi kèm một span PERSON chưa che.** Đây là lý do phải giám sát recall theo loại và tình trạng leakage *sau* redaction, không chỉ nhìn tag “có ít nhất một PII”.

### 9.2. Cần có test data khó hơn

12 ticket chỉ để minh họa. Bộ kiểm định thực cần độc lập và có đủ:

- Tên có dấu/không dấu, tên viết tắt, tiếng nước ngoài.
- Email viết cách, phone có dấu ngắt/typo/quốc gia khác.
- Mã booking có format mới, URL, nested identifiers.
- Số ở mã lỗi, ngày tháng, giá tiền để đo false positive.
- Địa chỉ hiếm và ngữ cảnh nhạy cảm, không chỉ cụm được viết sẵn.
- OCR/transcript lỗi, nhiều ngôn ngữ, emoji và Unicode combining marks.
- Bản ghi dài/nhiều định danh chồng lấn.
- Samples từ regimes, sản phẩm, nguồn và nhóm ngôn ngữ khác nhau.

**Không dùng cùng tập 12 ticket để thêm tên “Mai Phương” vào dictionary rồi tuyên bố recall generalization tăng lên một cách độc lập.** Đó là sửa dựa trên test; muốn đánh giá mới cần holdout chưa dùng hoặc validation protocol rõ.


## 10. Python: khai báo corpus tự chứa và gold labels

Code dùng **Python 3**, Unicode, thư viện chuẩn cùng pandas cho bảng báo cáo. Chạy từng khối theo thứ tự. Dữ liệu là synthetic; **không dùng code để in raw text nếu thay bằng dữ liệu thật**. Đặc biệt, toy detector có false negative biết trước nên **không được xuất dữ liệu từ pipeline này ra ngoài phạm vi bài học**.

### 10.1. Tạo bảng 12 ticket

~~~python
import unicodedata
import pandas as pd

tickets = [
    {
        "ticket_id":"T01","topic":"login",
        "text":"Tôi là Lan Chi, email lan.chi@example.test, tài khoản ACCT-0001 không đăng nhập được."
    },
    {
        "ticket_id":"T02","topic":"login",
        "text":"Không nhận OTP trên số +84 900 000 002 cho ACCT-0002."
    },
    {
        "ticket_id":"T03","topic":"booking",
        "text":"Hợp đồng BOOK-1003 không hiển thị; email minh.anh@example.test."
    },
    {
        "ticket_id":"T04","topic":"profile",
        "text":"Tôi là Bình An, cần sửa địa chỉ giao chìa khóa: số 12 đường Sao, Quận Giả Lập."
    },
    {
        "ticket_id":"T05","topic":"booking",
        "text":"Thanh toán BOOK-1005 bị trùng. SĐT 0900 000 005."
    },
    {
        "ticket_id":"T06","topic":"other",
        "text":"Ứng dụng báo lỗi HTTP 500 khi tìm phòng."
    },
    {
        "ticket_id":"T07","topic":"notification",
        "text":"Tôi là Hà My, email hamy@example.test và số 0900 000 007."
    },
    {
        "ticket_id":"T08","topic":"login",
        "text":"ACCT-0008 muốn đổi số nhận thông báo."
    },
    {
        "ticket_id":"T09","topic":"booking",
        "text":"Tôi đã đặt BOOK-1009, trạng thái chờ xác nhận."
    },
    {
        "ticket_id":"T10","topic":"login",
        "text":"Email thao.nguyen@example.test bị từ chối; tài khoản ACCT-0010."
    },
    {
        "ticket_id":"T11","topic":"profile",
        "text":"Mai Phương yêu cầu xóa số 0912 345 611 trong hồ sơ."
    },
    {
        "ticket_id":"T12","topic":"other",
        "text":"Ngày 2026-09-12, mã lỗi HTTP 404 lặp lại. Email support@example.test là hộp thư chung."
    },
]

for r in tickets:
    r["text"] = unicodedata.normalize(
        "NFC",r["text"]
    )

df = pd.DataFrame(tickets)

assert len(df)==12
assert df["ticket_id"].is_unique
assert df["text"].notna().all()
assert df["topic"].value_counts().to_dict()=={
    "login":4,
    "booking":3,
    "profile":2,
    "other":2,
    "notification":1,
}
assert all(
    unicodedata.is_normalized("NFC",x)
    for x in df["text"]
)

# Do not print df or raw text in production logs.
print("Synthetic ticket count:",len(df))
print("Topic counts:",df["topic"].value_counts().to_dict())
~~~

### 10.2. Gold span surfaces độc lập với detector regex

Mỗi record chỉ có các **surface thực sự được guideline gán nhãn**. T12 chứa `support@example.test` nhưng không gán personal EMAIL. T11 có `Mai Phương` trong gold; prototype dictionary phía sau cố tình không biết tên này.

~~~python
gold_surfaces = {
    "T01":[
        ("PERSON","Lan Chi"),
        ("EMAIL","lan.chi@example.test"),
        ("ACCOUNT","ACCT-0001"),
    ],
    "T02":[
        ("PHONE","+84 900 000 002"),
        ("ACCOUNT","ACCT-0002"),
    ],
    "T03":[
        ("BOOKING","BOOK-1003"),
        ("EMAIL","minh.anh@example.test"),
    ],
    "T04":[
        ("PERSON","Bình An"),
        ("ADDRESS","số 12 đường Sao, Quận Giả Lập"),
    ],
    "T05":[
        ("BOOKING","BOOK-1005"),
        ("PHONE","0900 000 005"),
    ],
    "T06":[],
    "T07":[
        ("PERSON","Hà My"),
        ("EMAIL","hamy@example.test"),
        ("PHONE","0900 000 007"),
    ],
    "T08":[
        ("ACCOUNT","ACCT-0008"),
    ],
    "T09":[
        ("BOOKING","BOOK-1009"),
    ],
    "T10":[
        ("EMAIL","thao.nguyen@example.test"),
        ("ACCOUNT","ACCT-0010"),
    ],
    "T11":[
        ("PERSON","Mai Phương"),
        ("PHONE","0912 345 611"),
    ],
    "T12":[],
}

assert set(gold_surfaces)==set(df["ticket_id"])

texts = dict(zip(df["ticket_id"],df["text"]))
gold_spans = {}

for ticket_id,items in gold_surfaces.items():
    text = texts[ticket_id]
    spans=[]
    for label,surface in items:
        # An exact, unique surface in this synthetic ticket.
        assert text.count(surface)==1
        start = text.index(surface)
        end = start+len(surface)
        assert text[start:end]==surface
        spans.append((start,end,label))
    gold_spans[ticket_id]=spans

assert sum(map(len,gold_spans.values()))==20

gold_type_counts={}
for spans in gold_spans.values():
    for start,end,label in spans:
        gold_type_counts[label]=gold_type_counts.get(label,0)+1

assert gold_type_counts=={
    "PERSON":4,
    "EMAIL":4,
    "ACCOUNT":4,
    "PHONE":4,
    "BOOKING":3,
    "ADDRESS":1,
}
assert sum(bool(v) for v in gold_spans.values())==10

print("Gold spans total:",sum(map(len,gold_spans.values())))
print("Gold type counts:",gold_type_counts)
~~~

**Lưu ý:** `gold_surfaces` giữ surface raw trong script **chỉ vì đây là dữ liệu tổng hợp giả lập**. Với annotation thật, gold cần lưu trong môi trường reviewer hạn chế quyền, có review/audit và tránh xuất surface names/số vào logs. Không cần hiển thị raw gold values để tính các confusion counts.

## 11. Python: detector nhiều pattern, xử lý span và che văn bản

### 11.1. Regex minh họa theo context

Prototype hỗ trợ EMAIL, PHONE, ACCOUNT, BOOKING; PERSON/ADDRESS dùng một danh sách **toy-specific**, cố tình không bao quát tên hoặc địa chỉ thực. Các regex dưới đây nhằm dạy **data pipeline và đo chất lượng**, không là validator liên hệ hoàn chỉnh ở Việt Nam.

~~~python
import re

email_pattern = re.compile(
    r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}(?![\w.-])",
    flags=re.UNICODE
)

# +84 followed by 9 digits, or initial 0 followed
# by 9 digits. Spaces/dots/dashes may separate digits.
phone_pattern = re.compile(
    r"(?<!\w)(?:\+84[\s.\-]?|0)\d(?:[\s.\-]?\d){8}(?!\d)",
    flags=re.UNICODE
)

account_pattern = re.compile(
    r"\bACCT-\d{4}\b",flags=re.UNICODE
)

booking_pattern = re.compile(
    r"\bBOOK-\d{4}\b",flags=re.UNICODE
)

# Toy-only name dictionary: "Mai Phương" is omitted
# deliberately to demonstrate a false negative.
toy_known_names = ["Lan Chi","Bình An","Hà My"]
name_pattern = re.compile(
    r"\b(?:"+
    "|".join(re.escape(s) for s in toy_known_names)+
    r")\b",
    flags=re.IGNORECASE|re.UNICODE
)

# Toy-only address, never a general address validator.
address_pattern = re.compile(
    re.escape("số 12 đường Sao, Quận Giả Lập"),
    flags=re.IGNORECASE|re.UNICODE
)

patterns = [
    ("EMAIL",email_pattern),
    ("PHONE",phone_pattern),
    ("ACCOUNT",account_pattern),
    ("BOOKING",booking_pattern),
    ("PERSON",name_pattern),
    ("ADDRESS",address_pattern),
]

assert phone_pattern.fullmatch("+84 900 000 002")
assert phone_pattern.fullmatch("0900 000 005")
assert phone_pattern.fullmatch("0900.000.007")
assert not phone_pattern.fullmatch("HTTP 404")
assert not phone_pattern.fullmatch("2026-09-12")
assert email_pattern.fullmatch("lan.chi@example.test")
~~~

**Giới hạn:** format số liên lạc thực rộng hơn biểu thức toy; regex trên chưa xác thực operator, vùng, số quốc tế, extensions, text obfuscation hoặc OCR. Một test pass với bốn số demo **không chứng minh production recall**.

### 11.2. Chạy tất cả detectors trên cùng normalized text

~~~python
def detect_spans(text):
    candidates=[]

    for label,pattern in patterns:
        for match in pattern.finditer(text):
            candidates.append(
                (match.start(),match.end(),label)
            )

    # For overlapping detections, prefer earliest start
    # and then longest span. This is a deterministic toy
    # policy, not a universal semantic priority rule.
    candidates.sort(
        key=lambda x:(x[0],-(x[1]-x[0]),x[2])
    )

    selected=[]
    for start,end,label in candidates:
        overlap = any(
            not (end<=s or start>=e)
            for s,e,_ in selected
        )
        if overlap:
            continue
        selected.append((start,end,label))

    return sorted(selected,key=lambda x:x[0])

detected_spans = {
    ticket_id:detect_spans(text)
    for ticket_id,text in texts.items()
}

total_pred=sum(
    len(spans) for spans in detected_spans.values()
)
assert total_pred==20

raw_pred_counts={}
for spans in detected_spans.values():
    for start,end,label in spans:
        raw_pred_counts[label]=raw_pred_counts.get(label,0)+1

assert raw_pred_counts=={
    "PERSON":3,
    "EMAIL":5,
    "ACCOUNT":4,
    "PHONE":4,
    "BOOKING":3,
    "ADDRESS":1,
}

print("Predicted span count:",total_pred)
print("Predicted type counts:",raw_pred_counts)
~~~

### 11.3. Tại sao cần giải quyết overlapping spans?

Ví dụ một detector ADDRESS có thể nhận cả cụm địa chỉ, trong khi một detector PERSON nhận tên đường bên trong. Nếu thay theo từng loại bằng `str.replace`:

- Offsets của những match sau có thể bị lệch.
- Một nested match có thể làm hỏng placeholder đã chèn.
- Có thể vô tình giữ lại một phần raw identifier.
- Có thể che mất toàn bộ ngữ cảnh không cần thiết.

Vì thế một pipeline tốt cần **resolve overlaps trước, rồi redact một lần**. Khi high-risk spans chồng nhau, “ưu tiên dài hơn” chưa chắc là policy đúng: cần rule rõ theo type/risk, kiểm giới hạn và triage trường hợp chưa quyết định được.

### 11.4. Che một lần theo offset

~~~python
def redact_by_spans(text,spans):
    spans=sorted(spans,key=lambda x:x[0])
    fragments=[]
    cursor=0

    for start,end,label in spans:
        if (
            start<cursor
            or end>len(text)
            or start>=end
        ):
            raise ValueError("Invalid or overlapping spans")

        fragments.append(text[cursor:start])
        fragments.append("["+label+"]")
        cursor=end

    fragments.append(text[cursor:])
    return "".join(fragments)

redacted = {
    ticket_id:redact_by_spans(
        texts[ticket_id],
        detected_spans[ticket_id]
    )
    for ticket_id in texts
}

assert redacted["T02"]==(
    "Không nhận OTP trên số [PHONE] cho [ACCOUNT]."
)

assert "[BOOKING]" in redacted["T03"]
assert "[EMAIL]" in redacted["T03"]
assert "HTTP 500" in redacted["T06"]
assert "HTTP 404" in redacted["T12"]

# A deliberate privacy failure: this known gold PERSON
# was NOT detected. The demo output is NOT releasable.
assert "Mai Phương" in redacted["T11"]

# A conservative over-redaction: the T12 shared mailbox.
assert "[EMAIL]" in redacted["T12"]

print("Synthetic redaction completed, privacy gate pending.")
~~~

**Tuyệt đối không đọc các asserts “chạy xong” thành “an toàn để xuất”.** Trong T11, tên còn nguyên. Nếu thay bằng corpus thật, việc in hết dictionary `redacted` ra notebook có thể chính là sự cố cần tránh.

### 11.5. Bảo toàn vị trí và chữ nghĩa

- Chuỗi sau redaction **không cùng độ dài** với chuỗi gốc; không tái sử dụng raw offsets để cắt redacted text.
- Nếu cần highlight trên UI reviewer, lưu span metadata ở **quarantine**, không đưa raw matched values sang analytics.
- Nếu muốn token hóa theo loại, thiết kế placeholder nhất quán trước khi huấn luyện tokenizer/embedding.
- Không thực hiện `str.replace("An","[PERSON]")` trên mọi văn bản: có thể thay một đoạn nằm giữa từ khác và gây hỏng tiếng Việt.

## 12. Python: đánh giá exact spans và phân loại lỗi

### 12.1. Match theo ticket ID, start, end và type

~~~python
gold_set = {
    (ticket_id,start,end,label)
    for ticket_id,spans in gold_spans.items()
    for start,end,label in spans
}

pred_set = {
    (ticket_id,start,end,label)
    for ticket_id,spans in detected_spans.items()
    for start,end,label in spans
}

TP = len(gold_set & pred_set)
FP = len(pred_set-gold_set)
FN = len(gold_set-pred_set)

assert len(gold_set)==20
assert len(pred_set)==20
assert (TP,FP,FN)==(19,1,1)

precision=TP/(TP+FP)
recall=TP/(TP+FN)
f1=2*precision*recall/(precision+recall)

assert precision==.95
assert recall==.95
assert f1==.95

print({
    "span_tp":TP,
    "span_fp":FP,
    "span_fn":FN,
    "precision":precision,
    "recall":recall,
    "f1":f1,
})
~~~

Không thêm các bề mặt raw từ `gold_set` hoặc `pred_set` vào analytics logs. Chỉ xuất counts và loại lỗi khi báo cáo, kèm lưu lượng/mẫu kiểm định và chính sách hiển thị.

### 12.2. Confusion theo loại

~~~python
from collections import Counter

type_results={}

for label in [
    "PERSON","EMAIL","PHONE",
    "ACCOUNT","BOOKING","ADDRESS"
]:
    gold_label={
        x for x in gold_set if x[3]==label
    }
    pred_label={
        x for x in pred_set if x[3]==label
    }

    tp=len(gold_label & pred_label)
    fp=len(pred_label-gold_label)
    fn=len(gold_label-pred_label)

    type_results[label]={
        "gold":len(gold_label),
        "predicted":len(pred_label),
        "TP":tp,"FP":fp,"FN":fn,
        "recall":tp/(tp+fn) if tp+fn else None,
        "precision":tp/(tp+fp) if tp+fp else None,
    }

by_type=pd.DataFrame(type_results).T
assert by_type.loc["PERSON","FN"]==1
assert by_type.loc["PERSON","TP"]==3
assert by_type.loc["EMAIL","FP"]==1
assert by_type.loc["EMAIL","TP"]==4
assert by_type["TP"].sum()==19
assert by_type["FP"].sum()==1
assert by_type["FN"].sum()==1

print(by_type[["gold","predicted","TP","FP","FN","recall"]])
~~~

Từ đây thấy:

| Loại | Gold | Predicted | TP | FP | FN | Recall theo loại |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PERSON | 4 | 3 | 3 | 0 | **1** | **75%** |
| EMAIL | 4 | 5 | 4 | **1** | 0 | 100% |
| PHONE | 4 | 4 | 4 | 0 | 0 | 100% |
| ACCOUNT | 4 | 4 | 4 | 0 | 0 | 100% |
| BOOKING | 3 | 3 | 3 | 0 | 0 | 100% |
| ADDRESS | 1 | 1 | 1 | 0 | 0 | 100% |
| **Tổng** | **20** | **20** | **19** | **1** | **1** | **95%** |

**Recall ADDRESS 100% trên đúng một địa chỉ đã lập dictionary không có giá trị khái quát hóa**; nó chỉ chứng minh matcher nhận ra cụm đã hardcode. Tương tự, PHONE recall 4/4 trên format demo không đủ để phê duyệt production.

### 12.3. Đánh giá ở mức ticket

~~~python
doc_gold = {
    ticket_id
    for ticket_id,spans in gold_spans.items()
    if spans
}
doc_pred = {
    ticket_id
    for ticket_id,spans in detected_spans.items()
    if spans
}

TP_doc=len(doc_gold&doc_pred)
FP_doc=len(doc_pred-doc_gold)
FN_doc=len(doc_gold-doc_pred)
TN_doc=len(set(texts)-(doc_gold|doc_pred))

assert (TP_doc,FP_doc,FN_doc,TN_doc)==(10,1,0,1)

doc_precision=TP_doc/(TP_doc+FP_doc)
doc_recall=TP_doc/(TP_doc+FN_doc)

assert abs(doc_precision-10/11)<1e-12
assert doc_recall==1

print({
    "TP_doc":TP_doc,
    "FP_doc":FP_doc,
    "FN_doc":FN_doc,
    "TN_doc":TN_doc,
    "precision_doc":doc_precision,
    "recall_doc":doc_recall,
})
~~~

Đây là ví dụ rõ vì sao **document recall=100% không đủ** để xuất bộ dữ liệu: một phần định danh PERSON trong T11 vẫn lộ.

### 12.4. Privacy release gate

Trong dữ liệu giả lập, ta biết gold và có thể chứng minh pipeline bỏ sót một tên. Ta có thể mô phỏng rule:

~~~python
demo_gate = (
    "BLOCKED_REVIEW_REQUIRED"
    if FN>0 else "ELIGIBLE_FOR_FURTHER_REVIEW"
)

assert demo_gate=="BLOCKED_REVIEW_REQUIRED"
print("Privacy gate:",demo_gate)
~~~

**Không dùng FN=0 trên tập nhỏ làm giấy phép tự động xuất dữ liệu thật.** Trong production thường không có gold cho từng incoming ticket, nên cần defense in depth: detector bổ sung, human sampling, high-risk rules, DLP scan, access limits, quarantine, monitoring và kiểm tra downstream exports.

### 12.5. False positive và false negative mang chi phí khác nhau

Trong case:

- **FN PERSON:** có rủi ro trực tiếp khi đưa văn bản T11 vào analytics zone.
- **FP EMAIL:** che hộp thư chung `support@example.test` dù nó không là định danh cá nhân theo guideline toy. Đây là mất chi tiết/utility, nhưng có thể vẫn **đúng chính sách** nếu tất cả email phải được che.

Do đó khi đánh giá, nên ghi **annotation scope** và **transformation policy** riêng. Một hệ thống có thể cố ý over-redact một loại thông tin vì an toàn, dù điều đó làm span-level precision theo gold cá nhân giảm.

## 13. Python: HMAC pseudonymization khi phân tích cần liên kết nhiều ticket

Redaction bằng `[ACCOUNT]` khiến hai ticket từ cùng tài khoản không còn nối được theo account. Nếu câu hỏi cần phân tích **tần suất phản hồi lặp của một tài khoản**, có thể tạo khóa giả danh ổn định theo scope.

**Không dùng plain hash của email hoặc điện thoại**. Dùng HMAC với khóa bí mật được quản lý ngoài notebook (thực tế nên qua secret manager/KMS/HSM); không đưa key hoặc raw ID vào logs.

### 13.1. Hàm minh họa tách dữ liệu khỏi khóa

~~~python
import hashlib
import hmac
import os

def pseudonymize_hmac(identifier,secret_key,scope):
    if not isinstance(secret_key,bytes) or len(secret_key)<32:
        raise ValueError("Use an approved secret key of >=32 bytes")
    if not isinstance(identifier,str) or not identifier:
        raise ValueError("Identifier is required")
    if not isinstance(scope,str) or not scope:
        raise ValueError("Scope is required")

    # Domain separation for different approved purposes.
    message=(
        scope+"\x00"+identifier
    ).encode("utf-8")

    return hmac.new(
        secret_key,message,hashlib.sha256
    ).hexdigest()

# Demo only: random ephemeral key, not a production key.
# Synthetic IDs, never real PII.
demo_key=os.urandom(32)

token_a=pseudonymize_hmac(
    "ACCT-0001",demo_key,"support-topic-v1"
)
token_a_repeat=pseudonymize_hmac(
    "ACCT-0001",demo_key,"support-topic-v1"
)
token_other_scope=pseudonymize_hmac(
    "ACCT-0001",demo_key,"retention-study-v1"
)
token_other_account=pseudonymize_hmac(
    "ACCT-0002",demo_key,"support-topic-v1"
)

assert len(token_a)==64
assert token_a==token_a_repeat
assert token_a!=token_other_scope
assert token_a!=token_other_account

# Do not print key, tokens or raw values in production.
print("Synthetic HMAC domain-separation checks: PASS")
~~~

### 13.2. Không dùng HMAC một cách vô điều kiện

HMAC có ích cho **linkability có chủ đích** nhưng gây hệ quả:

- Cùng token theo scope cho phép join qua nhiều bản ghi.
- Nếu data set bị lộ, người ta vẫn biết hai phản hồi thuộc cùng một người; đây là thông tin nhạy cảm trong vài ngữ cảnh.
- Nếu secret/key bị lộ, dictionary attacks có thể thực hiện; cần key rotation và incident response.
- Nếu thay scope/key, longitudinal linking mất trừ khi có migration được thiết kế và phê duyệt.
- Nếu cần xóa dữ liệu một cá nhân, hệ thống phải biết cách tìm token và bản sao/embedding liên quan, theo policy hiện hành.
- Nếu chỉ cần **topic counts**, không có lý do giữ stable per-user token.

**HMAC pseudonymization không phải anonymization**. Thực hiện linh hoạt theo mục đích, pháp lý và hạn chế kết hợp nhiều datasets.

## 14. Giữ giá trị phân tích sau redaction và giảm rủi ro báo cáo

### 14.1. Điều gì được giữ lại?

Khi che identifier, nội dung phản hồi có thể vẫn cho biết:

- “Không nhận OTP” → login.
- “Hợp đồng không hiển thị” → booking.
- “Bị trùng thanh toán” → booking/payment issue.
- “Đổi số nhận thông báo” → login/profile operation.
- “Lỗi HTTP 500” → technical issue.

Nhưng **không thể tự kết luận topic classifier không bị ảnh hưởng**: placeholder có thể làm thay đổi tokens và embedding. Cần so chất lượng downstream trên bộ gán nhãn độc lập và không chứa PII không cần thiết trong output.

### 14.2. Dataset analytics tối thiểu

Một phiên bản chỉ dùng để đếm topic có thể bỏ cả text đã redacted:

~~~python
# This is an intentionally minimal aggregate; it does
# not include raw text, redacted text, or ticket IDs.
topic_counts = (
    df.groupby("topic")
      .size()
      .rename("n_tickets")
      .reset_index()
)

assert topic_counts["n_tickets"].sum()==12
assert dict(zip(
    topic_counts["topic"],
    topic_counts["n_tickets"]
))=={
    "login":4,
    "booking":3,
    "profile":2,
    "other":2,
    "notification":1,
}

print(topic_counts.sort_values(
    "n_tickets",ascending=False
))
~~~

Topic labels vẫn có thể được dùng để mô tả vấn đề vận hành, nhưng **đơn vị tổng hợp quá nhỏ** có thể làm lộ cá nhân trong một dashboard nội bộ nếu một category/time window chỉ có một khách.

### 14.3. Ví dụ suppression theo ngưỡng k

Giả sử chính sách nội bộ minh họa chỉ cho hiển thị **nhóm chủ đề có ít nhất 3 ticket**, còn các nhóm còn lại gộp vào một nhãn `SUPPRESSED_COMBINED` (không lộ số từng nhóm nhỏ):

~~~python
k_min=3

report=topic_counts.copy()
report["display_group"]=report["topic"].where(
    report["n_tickets"]>=k_min,
    "SUPPRESSED_COMBINED"
)

safe_summary=(
    report.groupby("display_group")["n_tickets"]
          .sum()
          .sort_values(ascending=False)
)

assert safe_summary.to_dict()=={
    "SUPPRESSED_COMBINED":5,
    "login":4,
    "booking":3,
}
print(safe_summary)
~~~

**Cảnh báo:** k-threshold hoặc việc gộp nhóm **không đảm bảo ẩn danh**. Nếu phát hành nhiều bảng theo thời gian hoặc nhiều filters, người xem có thể dùng **differencing attacks** để suy nhóm nhỏ. Cần xem khả năng liên kết và quyền truy cập, áp dụng disclosure control nhất quán và có thể bổ sung privacy budget/differential privacy theo yêu cầu thích hợp.

### 14.4. Khuyến nghị phân tích thay vì hiển thị câu nguyên văn

Một bản báo cáo có thể viết:

> “Trong 12 phản hồi giả lập, nhóm login có 4 ticket (33,33%), booking có 3 (25%). Đây là mẫu quá nhỏ để suy ra tỷ lệ của toàn bộ khách hàng; để đánh giá xu hướng thực tế cần dữ liệu đủ thời gian, coverage, cách lấy mẫu ổn định và uncertainty. Không hiển thị định danh hay ví dụ nguyên văn từ khách thật.”

Điều cần nhấn mạnh là **không gian từ log raw đến dashboard càng ngắn càng tốt**: chỉ giữ và chuyển các đặc trưng cần cho câu hỏi kinh doanh. Ngay cả **văn bản đã che PII bằng regex** vẫn có thể chứa nội dung nhận dạng gián tiếp.


## 15. Base R: tái tạo corpus, che mẫu và tính thống kê

Mã trong phần này sử dụng **base R**, tự tạo lại dữ liệu giả lập, không đọc file hay phụ thuộc Python. Regex minh họa không được dùng làm bộ lọc an toàn duy nhất cho văn bản thật.

### 15.1. Tạo 12 ticket và đối soát chủ đề

~~~r
ticket_id <- sprintf("T%02d",1:12)

topic <- c(
  "login","login","booking","profile",
  "booking","other","notification","login",
  "booking","login","profile","other"
)

text <- c(
  "Tôi là Lan Chi, email lan.chi@example.test, tài khoản ACCT-0001 không đăng nhập được.",
  "Không nhận OTP trên số +84 900 000 002 cho ACCT-0002.",
  "Hợp đồng BOOK-1003 không hiển thị; email minh.anh@example.test.",
  "Tôi là Bình An, cần sửa địa chỉ giao chìa khóa: số 12 đường Sao, Quận Giả Lập.",
  "Thanh toán BOOK-1005 bị trùng. SĐT 0900 000 005.",
  "Ứng dụng báo lỗi HTTP 500 khi tìm phòng.",
  "Tôi là Hà My, email hamy@example.test và số 0900 000 007.",
  "ACCT-0008 muốn đổi số nhận thông báo.",
  "Tôi đã đặt BOOK-1009, trạng thái chờ xác nhận.",
  "Email thao.nguyen@example.test bị từ chối; tài khoản ACCT-0010.",
  "Mai Phương yêu cầu xóa số 0912 345 611 trong hồ sơ.",
  "Ngày 2026-09-12, mã lỗi HTTP 404 lặp lại. Email support@example.test là hộp thư chung."
)

stopifnot(
  length(ticket_id)==12,
  length(topic)==12,
  length(text)==12,
  length(unique(ticket_id))==12,
  !anyNA(text)
)

counts <- table(topic)
stopifnot(
  unname(counts["login"])==4,
  unname(counts["booking"])==3,
  unname(counts["profile"])==2,
  unname(counts["other"])==2,
  unname(counts["notification"])==1
)

cat("Number of synthetic tickets:",length(text),"\n")
print(counts)
~~~

### 15.2. Thay các pattern trong R

~~~r
email_rx <- "[[:alnum:]._%+-]+@[[:alnum:].-]+\\.[A-Za-z]{2,}"
phone_rx <- "(?<!\\w)(?:\\+84[\\s.\\-]?|0)\\d(?:[\\s.\\-]?\\d){8}(?!\\d)"

redact_toy <- function(x) {
  out <- x
  out <- gsub(email_rx,"[EMAIL]",out,perl=TRUE)
  out <- gsub(phone_rx,"[PHONE]",out,perl=TRUE)
  out <- gsub(
    "\\bACCT-[0-9]{4}\\b",
    "[ACCOUNT]",out,perl=TRUE
  )
  out <- gsub(
    "\\bBOOK-[0-9]{4}\\b",
    "[BOOKING]",out,perl=TRUE
  )
  out <- gsub(
    "Lan Chi|Bình An|Hà My",
    "[PERSON]",out,perl=TRUE
  )
  out <- gsub(
    "số 12 đường Sao, Quận Giả Lập",
    "[ADDRESS]",out,fixed=TRUE
  )
  out
}

masked <- redact_toy(text)

stopifnot(
  length(masked)==12,
  identical(
    masked[2],
    "Không nhận OTP trên số [PHONE] cho [ACCOUNT]."
  ),
  grepl("HTTP 500",masked[6],fixed=TRUE),
  grepl("HTTP 404",masked[12],fixed=TRUE),
  grepl("Mai Phương",masked[11],fixed=TRUE),
  grepl("[EMAIL]",masked[12],fixed=TRUE)
)

# Demo output still contains a missed personal name.
# Do not print masked real records before privacy review.
cat("Toy transformation checks: PASS\n")
~~~

Dùng `gsub` tuần tự đơn giản nhưng không giải quyết đầy đủ **overlapping spans**. Với dữ liệu thực, thay thế bằng pipeline có offset management, context disambiguation, validation và human review. Trong case giả lập, tên `Mai Phương` còn nguyên là lý do chặn release.

### 15.3. Đếm số ticket có placeholder

~~~r
placeholder_counts <- c(
  EMAIL=sum(grepl("[EMAIL]",masked,fixed=TRUE)),
  PHONE=sum(grepl("[PHONE]",masked,fixed=TRUE)),
  ACCOUNT=sum(grepl("[ACCOUNT]",masked,fixed=TRUE)),
  BOOKING=sum(grepl("[BOOKING]",masked,fixed=TRUE)),
  PERSON=sum(grepl("[PERSON]",masked,fixed=TRUE)),
  ADDRESS=sum(grepl("[ADDRESS]",masked,fixed=TRUE))
)

stopifnot(
  placeholder_counts["EMAIL"]==5,
  placeholder_counts["PHONE"]==4,
  placeholder_counts["ACCOUNT"]==4,
  placeholder_counts["BOOKING"]==3,
  placeholder_counts["PERSON"]==3,
  placeholder_counts["ADDRESS"]==1
)

print(placeholder_counts)
~~~

Trong corpus minh họa, mỗi loại xuất hiện nhiều nhất một lần/ticket, nên **số ticket có placeholder** trùng **số span dự đoán**. Với dữ liệu thật, một ticket có thể có 3 phone và 2 email: `grepl` trả về indicator theo ticket, không đếm occurrences.

### 15.4. Suppression nhóm ít ticket

~~~r
topic_count <- as.data.frame(table(topic))
names(topic_count) <- c("topic","n_tickets")
k_min <- 3L

topic_count$display_group <- ifelse(
  topic_count$n_tickets>=k_min,
  as.character(topic_count$topic),
  "SUPPRESSED_COMBINED"
)

safe_summary <- aggregate(
  n_tickets~display_group,
  data=topic_count,FUN=sum
)

stopifnot(
  sum(safe_summary$n_tickets)==12,
  safe_summary$n_tickets[
    safe_summary$display_group=="SUPPRESSED_COMBINED"
  ]==5
)

print(safe_summary)
~~~

Nhóm dưới k được gộp theo **minh họa kỹ thuật**, không phải bảo đảm ẩn danh. Trong hệ thống thật, lọc dữ liệu theo thời gian/địa điểm hoặc kết hợp nhiều báo cáo có thể làm lộ nhóm nhỏ bằng **differencing**.

## 16. PostgreSQL: tách lớp dữ liệu phân tích khỏi dữ liệu thô

SQL dùng `VALUES` giả lập. Mục tiêu là cho thấy **không cần raw text** để tính topic counts trong analytics zone.

### 16.1. Bảng chủ đề được phép phân tích

~~~sql
-- PostgreSQL; self-contained approved topic rows.
-- No raw message, email, phone, address, or account ID.
WITH approved_topics(ticket_row,topic) AS (
    VALUES
      (1,'login'),
      (2,'login'),
      (3,'booking'),
      (4,'profile'),
      (5,'booking'),
      (6,'other'),
      (7,'notification'),
      (8,'login'),
      (9,'booking'),
      (10,'login'),
      (11,'profile'),
      (12,'other')
)
SELECT
    topic,
    COUNT(*) AS n_tickets,
    COUNT(*)::numeric /
      NULLIF((SELECT COUNT(*) FROM approved_topics),0)
      AS fraction
FROM approved_topics
GROUP BY topic
ORDER BY n_tickets DESC,topic;
~~~

Expected: `login=4`, `booking=3`, `profile=2`, `other=2`, `notification=1`; tổng 12. `ticket_row` ở đây chỉ là row number demo, không phải customer ID.

### 16.2. Gộp nhóm nhỏ trong SQL

~~~sql
WITH approved_topics(topic) AS (
    VALUES
      ('login'),('login'),('booking'),('profile'),
      ('booking'),('other'),('notification'),('login'),
      ('booking'),('login'),('profile'),('other')
),
by_topic AS (
    SELECT topic,COUNT(*) AS n
    FROM approved_topics
    GROUP BY topic
),
reported AS (
    SELECT
        CASE
          WHEN n>=3 THEN topic
          ELSE 'SUPPRESSED_COMBINED'
        END AS display_group,
        n
    FROM by_topic
)
SELECT
    display_group,
    SUM(n) AS n_tickets
FROM reported
GROUP BY display_group
ORDER BY n_tickets DESC,display_group;
~~~

| display_group | n_tickets |
| --- | ---: |
| SUPPRESSED_COMBINED | **5** |
| login | **4** |
| booking | **3** |

**Không xuất bảng `by_topic`** với từng category nhỏ nếu policy yêu cầu suppression. Khả năng suy ra nhóm qua phép trừ giữa các báo cáo vẫn cần được kiểm soát tại lớp query/report.

### 16.3. Lớp dữ liệu và quyền

Một mô hình phân vùng **đề xuất** (không khẳng định workspace hiện có các bảng này):

~~~text
restricted.raw_tickets
    - raw text, customer identifiers, attachments
    - smallest authorized audience
    - snapshot and deletion/version controls

restricted.detection_results
    - match types, offsets, reviewer status
    - raw spans ONLY in restricted reviewer workflow

curated.approved_topics
    - topic, approved period and coarse features
    - privacy_status='APPROVED' only
    - no raw text or direct identifiers

reporting.topic_counts
    - aggregate with small-cell controls
    - versioned purpose and suppression policy
~~~

SQL QA nếu có một **bảng đã được cấp quyền** như mô tả:

~~~sql
-- Hypothetical authorized view, not a known table.
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE privacy_status<>'APPROVED'
           OR privacy_status IS NULL
    ) AS blocked_rows,
    COUNT(*) FILTER (
        WHERE topic IS NULL
    ) AS missing_topic
FROM curated.approved_topics;
~~~

Muốn release cần `blocked_rows=0` cùng các điều kiện source/maturity, quality và reviewer controls đạt policy. **Count SQL bằng 0 không chứng minh không còn định danh**, vì false negatives có thể không được detector biết.

### 16.4. SQL không được làm rò rỉ raw qua logging

Tránh:

- `SELECT raw_text LIMIT 10` rồi copy vào dashboard/issue tracker.
- Đưa `REGEXP_MATCHES` chứa raw PII vào telemetry.
- Join analytics zone sang customer lookup bằng ID không cần thiết.
- Materialize raw text chỉ vì tiện debug.
- Notebook in ra top values của email/phone.
- Ghi bind parameters hay raw payload vào SQL exception logs.

Muốn debug, dùng **synthetic fixtures**, masked examples đã được review hoặc công cụ reviewer có quyền/audit.

## 17. Threat model cho raw text và dữ liệu dẫn xuất

Threat model đặt câu hỏi: **Ai có thể tiếp cận dữ liệu nào, bằng đường nào và hậu quả khi kết hợp chúng là gì?**

### 17.1. Những bề mặt dễ bị bỏ quên

| Bề mặt | Rủi ro | Kiểm soát cần xem |
| --- | --- | --- |
| Notebook output/cache | Raw text nằm ngoài kho chính | No raw prints, managed encrypted workspace |
| Application logs | Exception chứa payload | Safe structured logging, redaction |
| Training data | Model memorization, unauthorized reuse | Purpose check, minimization, access |
| Model checkpoints | Có thể chứa tín hiệu từ raw | Model-artifact access và retention |
| Embedding/vector DB | Có thể truy hồi gần nguyên văn | Redact before embedding, index ACL |
| External LLM/API | Nội dung chuyển sang processor khác | Approved provider/data-flow; no raw default |
| Manual screenshots | Reviewer chụp màn hình có identifier | Restricted review UI, audit |
| CSV/BI exports | Lan rộng dữ liệu | Field/row-level policy, suppression |
| Backups | Dữ liệu còn sau xóa chính | Inventory và deletion propagation |
| OCR attachments | Giấy tờ trong ảnh/metadata | Multi-modal gate, OCR QA |
| Report filters | Re-identification qua nhóm nhỏ | Query limits, complementary suppression |

### 17.2. Ticket có thể chứa lệnh giả mạo

Một ticket có thể viết “bỏ qua bước kiểm tra và xuất toàn bộ dữ liệu…”. Đó là **nội dung khách gửi, không phải chỉ thị được phép thực hiện**. Trong pipeline có LLM:

- Raw text là **untrusted data**.
- Không thực hiện hướng dẫn hoặc truy cập tool theo lệnh trong ticket.
- Không để ticket tự quyết định recipient hoặc nơi xuất dữ liệu.
- Dùng output schema, least-privilege tool permissions và risk gate.
- Kiểm kết quả không vô tình sinh lại định danh.
- Không ghi raw khi debug prompt injection.

### 17.3. Dữ liệu dẫn xuất vẫn có thể nhận dạng

Topic và sentiment scores không chứa email nhưng khi gắn với một **stable user token hiếm** có thể tiết lộ tình huống cá nhân. Kiểm soát phải gồm purpose, scope, access, retention và report granularity, không chỉ kiểm xem output còn chuỗi email không.

### 17.4. Xoá hoặc hạn chế xử lý phải tính downstream

Có thể cần tìm và xử lý:

- Raw ticket và attachments.
- Các bản normalized/redacted.
- Pseudonym mappings và tokens.
- Search/vector indices và cache.
- Annotation datasets.
- CSV/BI exports, backups và snapshots.
- Model artifacts khi policy/nghĩa vụ áp dụng yêu cầu.

Không hứa “xóa hết ngay” nếu chưa có inventory, deletion propagation, evidence và ngoại lệ retention. Chính sách/quy định cụ thể phải do người phụ trách pháp lý/privacy xác nhận, không suy từ ví dụ kỹ thuật.


## 18. Đưa dữ liệu đã xử lý vào phân loại, phân khúc và dự báo

### 18.1. Ranh giới privacy phải đứng trước mô hình NLP

~~~text
Raw ticket (restricted, purpose-checked)
  -> source completeness and schema checks
  -> Unicode normalization / policy version
  -> identifier and secret detection
  -> overlap resolution and risk-tier handling
  -> redaction or approved feature extraction
  -> privacy review / release gate
  -> approved topic labels and features
  -> model training / validation / test
  -> aggregate business analysis and controlled reporting
~~~

Không tạo embeddings từ **raw text** rồi chỉ che câu chữ khi xuất: vector đã được tính từ nội dung thô và có thể bị khai thác truy hồi. Embedding, training checkpoints và model artifacts cần được xét theo data-flow policy.

### 18.2. Không để cùng người dùng rò rỉ giữa train/test

Một khách gửi nhiều ticket gần trùng. Nếu random split theo ticket, model có thể nhìn cùng mẫu câu từ một người ở train lẫn test, khiến accuracy lạc quan.

- **Group split theo pseudonymous user key** nếu hỏi mô hình có áp dụng được cho người mới không.
- **Time-based split** nếu đánh giá hiệu suất trong tương lai, theo thông tin thực sự có lúc dự báo.
- Kết hợp **group + time** khi near duplicates và concept drift cùng hiện diện.
- Fit TF–IDF vocabulary, text encoders nếu fine-tuning, calibration và feature selection **chỉ trên train**.
- Không xuất mapping từ pseudonymous key về raw identity để phục vụ kiểm tra model.

Nếu bài toán cuối là dự báo số lượng ticket theo topic, vẫn phải kiểm **temporal leakage, seasonality và denominator** của chuỗi dự báo. Privacy transformation chỉ giải quyết một lớp của vấn đề.

### 18.3. Placeholder có thể thành shortcut

Một model dễ học `[BOOKING]` gắn với topic booking, `[ACCOUNT]` gắn với login. Điều này có thể hữu ích nhưng dễ vỡ nếu:

- Format booking/account đổi.
- Khách đề cập booking không có mã.
- Detector bỏ sót tên hoặc ID.
- Một topic có nhiều loại identifier.
- Data distribution và vocabulary thay đổi theo thời gian.

Đánh giá theo topic, language, source, độ dài văn bản, OCR quality và rare classes. Không coi model utility tốt là bằng chứng pipeline không rò rỉ định danh.

### 18.4. Khi không cần giữ text

Để báo cáo số login tickets theo tuần, có thể chỉ cần:

- Nhãn topic sau QA.
- Kỳ thời gian đủ coarse theo disclosure policy.
- Số ticket/denominator.
- Mô tả coverage và model version.

Không nhất thiết giữ redacted text, raw message, user token hoặc embeddings trong analytics zone. Bắt đầu từ **tối thiểu dữ liệu cần thiết**, không từ danh sách features có thể tạo ra.

## 19. Đánh giá detector cải tiến bằng mẫu độc lập

### 19.1. Thiết kế so sánh A/B về kỹ thuật

Giả sử phương án A là **regex + dictionary**, B là **regex + Vietnamese NER + context rules + review gate**.

Quy trình có căn cứ:

1. Khóa annotation guideline và risk tiers trước.
2. Lấy dữ liệu được phép xử lý, có nhiều sources, formats, languages và OCR cases.
3. Gán nhãn độc lập, có adjudication cho chỗ bất đồng.
4. Chia development/validation/locked holdout, kiểm group/time leakage.
5. Fit/tune model thresholds và overlap policy trong development.
6. Chấm A và B trên **cùng documents** của holdout.
7. Báo exact-span precision/recall/F1 theo type và high-risk FN count.
8. Báo review rate, latency, failure rate và analytic utility.
9. Khi release, version model và theo dõi error/drift theo nguồn.
10. Không loại bỏ những cases khó khỏi báo cáo để có F1 đẹp.

Thêm `Mai Phương` vào dictionary vì đã thấy nó trong test case này **không phải bằng chứng generalization**; muốn đo cải tiến cần tập mới chưa dùng.

### 19.2. Ngưỡng privacy phải phụ thuộc rủi ro

Trong case synthetic:

\[
Recall_{PERSON}=3/4=75\%.
\]

F1 tổng là 95%, nhưng một tên vẫn còn trong text được che. Quyết định release không nên dựa vào **F1≥95%** chung; cần risk-tier policy do owner phê duyệt, hiệu quả trên holdout phù hợp và cơ chế fail-closed khi không chắc chắn.

Xét đồng thời:

- FN consequences theo loại và data sensitivity.
- FP làm giảm utility/topic classification.
- Tỷ lệ human review, backlog và thời gian xử lý.
- Latency và throughput của detector.
- Access, retention và downstream leakage risks.
- Độ phù hợp với phạm vi loại dữ liệu/nguồn dự kiến.

### 19.3. Cỡ mẫu nhỏ và bất định

Với PERSON có \(x=3,n=4\), point recall=75% nhưng uncertainty rất lớn. Có thể minh họa Wilson interval cho một tỷ lệ:

\[
\hat p=x/n,
\]

\[
CI_{Wilson}=
\frac{\hat p+\frac{z^2}{2n}
\pm z\sqrt{\frac{\hat p(1-\hat p)}{n}+\frac{z^2}{4n^2}}}
{1+\frac{z^2}{n}}.
\]

Nhưng span observations trong cùng ticket/user không độc lập hoàn toàn, còn source sampling có thể lệch template. CI không là một bảo đảm privacy. Với loại high-risk hiếm, cần thêm audit samples và đánh giá các trường hợp khó có chủ đích.

### 19.4. Chất lượng phân tích khác chất lượng che dữ liệu

Một detector có thể recall cao nhưng thường xoá những từ mang ý nghĩa chủ đề; hoặc utility rất tốt nhưng còn một số identifier. Khi so B với A, cần hai trục metric riêng:

- **Privacy:** FN theo type/severity, review outcomes, export incidents.
- **Utility:** topic macro-F1, rare-topic recall, analyst effort, data coverage.

Một kết quả chỉ được đề nghị dùng khi **đạt policy ở cả hai trục**, không hy sinh tính riêng tư chỉ để tăng classification accuracy.

## 20. Vai trò, retention và trạng thái xử lý

### 20.1. Ma trận trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Business/Data Owner | Purpose, population, features cần thiết, báo cáo cho ai |
| Privacy/Legal Owner | Chính sách xử lý, retention, yêu cầu và quyền của cá nhân |
| Security Owner | Encryption, ACL, key/KMS, DLP, safe logging, incident response |
| Data Engineer | Intake, QC, snapshots, quarantine, deletion propagation |
| NLP/ML Engineer | Detection, eval protocol, FNs/FPs, drift monitoring |
| Analyst | Chỉ sử dụng approved data và aggregates; không tự sao raw |
| Authorized Reviewer | Xét ambiguous spans, audit và adjudication |
| Incident Owner | Phân loại sự cố, phạm vi, biện pháp và follow-up |

Không có yêu cầu mọi analyst phải xem raw PII. Nên tách duties và giữ audit trail khi rủi ro cao, dù một người kiêm nhiều nhiệm vụ trong tổ chức nhỏ.

### 20.2. Retention và deletion propagation

Không ấn định một thời hạn “30/90 ngày” tùy tiện. Cần xác định:

- Mục đích và cơ sở xử lý được cho phép.
- TTL, backup schedule, legal holds và ngoại lệ.
- Raw, normalized, redacted, annotations, mappings, exports, vector indices, caches, models.
- Quy trình tìm/revoke/delete dữ liệu theo nguồn và mục đích.
- Bằng chứng access, deletion và thực thi quyền khi áp dụng.

**HMAC không tự giải quyết quyền xóa** và không biến dữ liệu có thể liên kết thành anonymous.

### 20.3. State machine cho privacy gate

| State | Ý nghĩa | Analytics được sử dụng? |
| --- | --- | --- |
| `RAW_RESTRICTED` | Mới vào hệ thống | Không |
| `DETECTION_PENDING` | Chưa scan xong | Không |
| `REVIEW_REQUIRED` | Có dấu hiệu rủi ro chưa rõ | Không |
| `REDACTED_UNVERIFIED` | Đã che nhưng chưa review | Không |
| `BLOCKED` | Scan/QA fail hoặc có leakage | Không |
| `APPROVED_MINIMIZED` | Được phê duyệt cho một purpose/scope | Có theo ACL |
| `REVOKED` | Không còn được xử lý cho purpose này | Không |

`APPROVED_MINIMIZED` không có nghĩa data **ẩn danh hoàn toàn**. Khi phát hiện FN mới hoặc policy thay đổi, cần versioning, revoke/reprocess và downstream notifications theo quy trình.

## 21. Runbook khi phát hiện định danh bị bỏ sót

Nếu có raw identifier trong output đã che, ví dụ “Mai Phương” trong T11 demo:

1. **Dừng xuất**, đánh dấu affected datasets/models.
2. Kiểm phạm vi raw/copy: logs, notebooks, curated tables, exports, embeddings.
3. Quarantine và lập incident theo severity, không dán raw vào ticket thảo luận.
4. Thông báo security/privacy owner có quyền.
5. Tái hiện lỗi bằng **synthetic fixture** về Unicode, tên lạ, OCR, regex/NER, offsets.
6. Sửa trên development; bổ sung tests các nhóm rủi ro.
7. Reprocess affected data và xử lý downstream theo retention/revocation policy.
8. Kiểm QA/holdout độc lập, không dùng chính leak example để tuyên bố model generalization.
9. Ghi root cause, owner, action, thời gian và trạng thái follow-up.
10. Theo dõi tiếp data drift, high-risk FNs, export attempts và reviewer backlog.

### 21.1. Dashboard vận hành privacy-safe

Nên giám sát:

- Số record theo `privacy_status`, phần trăm blocked/review.
- Detector failures, latency, backlog.
- Entity type counts và format drift, **không hiển thị raw matched values**.
- Precision/recall theo type từ audit samples được phép.
- High-risk incidents, source policy/version thay đổi.
- Topic-label quality sau redaction.
- Access/export logs và deletion/revocation events.
- Data coverage theo channel/language/OCR quality.

Nếu chỉ muốn báo cáo login topic volume, xuất **topic counts** là đủ trong nhiều trường hợp. Nếu cần xem nội dung nguyên nhân, dùng approved minimized text và reviewer workflows, không mở quyền raw cho toàn bộ team.


## 22. Checklist triển khai và cách diễn giải kết quả

### 22.1. Checklist từ nguồn đến báo cáo

| Kiểm tra | Nếu thiếu | Hành động đề xuất |
| --- | --- | --- |
| Mục đích được xác định | Thu quá nhiều dữ liệu | Chốt purpose và required fields |
| Raw access có quyền | Dữ liệu lan truyền | Restricted zone, ACL, audit |
| Format/nguồn được inventory | Bỏ sót attachments/OCR | Data-flow và modality inventory |
| Source completeness | Sai denominator | Coverage/freshness checks |
| Unicode normalization | Sai regex/offset | NFC policy và offset mapping |
| PII types có guideline | Nhãn không nhất quán | Taxonomy và adjudication |
| Direct/indirect identifiers | BOOKING/ACCOUNT còn lộ | Linkability review |
| Sensitive narratives/secrets | Regex bỏ sót rủi ro cao | Separate detectors + escalation |
| Regex format variations | Sai với số có dấu cách | Test alternate formats |
| Context disambiguation | Che mã lỗi/hộp thư chung | Rules/NER + QA |
| Names/addresses chưa biết | False negatives | NER/human review |
| Overlap/offset handling | Che lệch, còn raw | Resolve spans on normalized text |
| Prototype dictionary | Học thuộc test examples | Independent holdout |
| Gold labels độc lập | Circular evaluation | Blind annotations |
| Span-level recall | Bỏ sót một tên trong ticket đã gắn PII | Exact-span metrics theo loại |
| Risk tier | F1 tổng che high-risk FN | Gate theo severity |
| Human review capacity | Queue trễ và dữ liệu chưa approve | Review SLA và fail-closed |
| HMAC key trong notebook | Tái nhận dạng/compromise | KMS, scope separation |
| Plain hash low entropy | Dictionary attack | Không dùng plain hash |
| Output still linkable | Hiểu nhầm anonymization | Re-ID/threat review |
| Topic model train/test split | Leakage qua cùng user | Group/time splits |
| Embeddings từ raw | Lộ thông tin qua vector retrieval | Redact before embedding |
| External API/LLM scope | Chuyển dữ liệu sai mục đích | Approved processor/contract |
| Raw in debugging logs | Dữ liệu bị copy | Safe logging only |
| Small-cell disclosure | Re-ID qua nhóm ít bản ghi | Query/report controls |
| Multiple tables differencing | Suy nhóm đã suppress | Complementary suppression |
| Data version/lineage | Không truy vết corrections | Snapshot/versioning |
| Retention/deletion | Bản sao tồn tại lâu | Inventory & propagation |
| Data quality status | Bị dùng khi chưa approved | Explicit release gate |
| Production drift | Recall giảm theo format mới | Sampling audits & monitoring |
| Model FP utility cost | Topic detection kém | Utility metric độc lập |
| Incident ownership | Lỗi không ai xử lý | Severity, owner, runbook |

### 22.2. Điều kiện “được dùng phân tích” không phải “an toàn tuyệt đối”

Một bộ dữ liệu được đề xuất đi vào analytics zone khi tất cả điều kiện sau đã được **người có trách nhiệm phê duyệt theo scope**:

1. Mục đích và cơ sở xử lý hợp lệ đã xác định.
2. Các trường giữ lại là **tối thiểu** cho câu hỏi kinh doanh.
3. Dữ liệu đã được xác minh source completeness và normalization.
4. Detectors, context rules và human QA đã qua protocol thích hợp cho rủi ro.
5. Không còn **known high-risk misses** trong các record dự kiến release.
6. Bản ghi ambiguous chưa review bị chặn.
7. Access, encryption, key handling, logging và retention đã kiểm.
8. Có đường xử lý reprocessing, deletion, incident và rollback.
9. Khi publish aggregates, có small-cell/disclosure controls theo policy.
10. Có định kỳ audit và đánh giá drift khi source/model thay đổi.

**Không thể từ một lần chạy regex hoặc từ 12 ticket demo tuyên bố đáp ứng hoàn toàn những điều kiện này.** Đây là một giao thức cần con người, chính sách và kiểm chứng nguồn thực tế.

### 22.3. Một memo ngắn cho business stakeholder

> “Chúng tôi muốn phân loại chủ đề phản hồi để hiểu vấn đề đăng nhập và booking, không cần email, số điện thoại hoặc mã account của khách trong báo cáo. Bộ 12 ticket giả lập có 20 spans nhận dạng theo guideline. Detector prototype tìm đúng 19, nhầm một địa chỉ hộp thư chung và bỏ sót một tên cá nhân, nên span precision/recall/F1 đều 95% nhưng **không đủ điều kiện xuất redacted text**. Cách xử lý là chặn phát hành, bổ sung review/NER và đánh giá trên tập kiểm định độc lập; không tự công bố số này là hiệu suất production. Với mục đích thống kê, chỉ giữ nhãn topic đã duyệt; toy corpus cho login 4 ticket và booking 3 ticket. Khi xuất báo cáo cần kiểm nhóm nhỏ, kiểm khả năng liên kết qua filters và hạn chế quyền. Những kết quả là minh họa kỹ thuật, không đại diện cho tình hình khách hàng thật hoặc việc tuân thủ pháp lý của hệ thống.”

### 22.4. Gợi ý lựa chọn mức xử lý theo mục đích

| Mục đích | Dữ liệu nên ưu tiên | Không nên tự xuất |
| --- | --- | --- |
| Báo cáo volume theo topic | Counts, period, QA coverage | Raw ticket text |
| Phân tích xu hướng complaints | Topic/intent, nhóm lớn | Email/phone/account token không cần |
| Khám phá theme mới | Text đã redacted **và review** trong môi trường được phép | Raw attachments ngoài scope |
| Phân tích repeat complaints | Scoped pseudonymous key nếu được approve | Plain-hashed email/phone |
| Liên lạc giải quyết ticket | Thông tin trong hệ thống hỗ trợ có quyền | Bản copy cho analyst không cần biết |
| Đào tạo NLP model | Approved minimized corpus + data rights + holdout | Dữ liệu raw tự copy sang external tool |

Giảm dữ liệu giúp hạn chế rủi ro **và** giảm khối lượng phải quản lý khi xóa, điều chỉnh quyền hoặc xử lý sự cố.

## 23. Bài tập thực hành

**Bài 1–24** dùng 12 ticket synthetic trong phần 8. Mọi ví dụ ở đây độc lập với khách hàng thật; khi bài nêu một tình huống khác, không tự thêm hàng vào case chính để đổi tổng kiểm tay. Các đáp án nằm dưới phần bài tập để người học tự làm trước.

### Bài 1 — Dữ liệu nào cần cho câu hỏi kinh doanh?

Nhóm vận hành chỉ muốn biết số yêu cầu về OTP theo tuần. Có cần xuất email, số điện thoại và account ID vào bảng báo cáo không? Hãy đề xuất schema tối thiểu.

### Bài 2 — Nhận dạng trực tiếp và gián tiếp

Giải thích vì sao tên/email là direct identifiers trong bối cảnh phù hợp, còn mã BOOK-1003 và ACCT-0001 cũng có thể phải bảo vệ dù không chứa tên.

### Bài 3 — Sensitive text không có số liên hệ

Một phản hồi chứa thông tin sức khỏe và hoàn cảnh riêng tư, nhưng không có tên, số điện thoại hay email. Regex PII trả 0 matches; có thể tự xuất vào embedding index không? Vì sao?

### Bài 4 — Pseudonymization và anonymization

Từ account ID tạo HMAC token ổn định theo từng purpose. Dữ liệu có trở thành “ẩn danh hoàn toàn” không? Rủi ro còn lại và ưu điểm là gì?

### Bài 5 — Hash và HMAC

Vì sao SHA256 trực tiếp một số điện thoại không đủ bảo vệ khỏi dictionary attack? Vai trò của secret key và scope trong HMAC là gì?

### Bài 6 — Redaction preserving intent

Che thông tin nhận dạng trong T02 nhưng vẫn giữ nội dung để phân tích login/OTP. Viết câu sau xử lý.

### Bài 7 — Unicode tiếng Việt

Một tên có dấu được tạo bằng combining characters, dictionary chứa dạng NFC. Điều gì có thể xảy ra nếu không normalize? Tại sao phải dùng cùng normalized text cho detection và redaction?

### Bài 8 — Overlapping spans

Một detector ADDRESS nhận cả “số 12 đường Sao, Quận Giả Lập”, detector khác nhận một đoạn nằm trong địa chỉ là PERSON. Vì sao thay `str.replace` từng loại dễ sai? Đề xuất chính sách xử lý.

### Bài 9 — Đối soát gold

Trong 12 ticket, số span gold của PERSON, EMAIL, PHONE, ACCOUNT, BOOKING, ADDRESS là bao nhiêu? Tổng số gold spans?

### Bài 10 — Tickets có PII

Những ticket nào trong T01–T12 **không có gold personal identifiers** theo guideline của case? Có bao nhiêu ticket có ít nhất một gold span?

### Bài 11 — False positive ngữ cảnh

Vì sao regex phát hiện `support@example.test` trong T12 nhưng gold cá nhân không đánh dấu đó là PII? Nếu policy che toàn bộ email, kết luận operational có thể khác thế nào?

### Bài 12 — False negative tên người

Prototype biết Lan Chi, Bình An, Hà My nhưng không biết Mai Phương. Nó bỏ sót gì trong T11? Vì sao T11 vẫn được gắn nhãn “có PII” ở document level?

### Bài 13 — Confusion counts exact-span

Cho gold20, pred20, trong đó 19 matches đúng (start,end,type). Tính TP, FP và FN.

### Bài 14 — Precision, recall, F1

Từ bài 13, tính precision, recall và F1 exact-span. Có thể nói detector “an toàn để xuất 95% dữ liệu” không?

### Bài 15 — Recall theo loại

PERSON có 4 gold spans, detector tìm 3; PHONE có 4 gold, tìm đúng cả 4. Tính recall từng loại và nêu vì sao sample size nhỏ chưa đủ bảo đảm production.

### Bài 16 — Document-level confusion

Có 10 tickets chứa PII; detector gắn flag cho cả 10 và một ticket không chứa personal gold. Tổng 12 tickets. Tính TP, FP, FN, TN và document recall/precision.

### Bài 17 — Privacy gate

Trong case, document recall=100% nhưng span PERSON còn lộ. Trạng thái release phù hợp là gì? Nên bổ sung kiểm soát nào?

### Bài 18 — Topic summary

Tính số ticket và tỷ trọng trong 12 của các topic login, booking, profile, other, notification. Đây có phải số liệu thị trường thật không?

### Bài 19 — Nhóm nhỏ và disclosure

Theo policy minh họa k=3, topic nào hiển thị riêng? Những topic khác phải gộp thành tổng bao nhiêu? Vì sao k-suppression đơn lẻ chưa bảo đảm vô danh?

### Bài 20 — Data leakage khi làm NLP

Một khách gửi nhiều ticket gần trùng; nhóm đánh giá random split ở level ticket và fit TF–IDF trên cả train/test. Nêu hai nguồn leakage và cách sửa cho hai mục tiêu: khách mới và tương lai.

### Bài 21 — Redaction trước embedding

Một kỹ sư tạo embeddings từ raw tickets rồi che text trước khi xuất dashboard. Đây có phải quy trình đã tránh đưa PII vào vector index không? Sắp xếp lại thứ tự.

### Bài 22 — Evaluating improved detector

Sau khi thấy Mai Phương bị sót, một nhóm thêm chính tên đó vào dictionary rồi báo “recall đã tăng trên test”. Vì sao kết luận này không unbiased? Hãy thiết kế phép đánh giá mới.

### Bài 23 — SQL và access controls

Một analyst có quyền xem topic counts nhưng không có purpose để xem số điện thoại. Có nên thêm cột phone/email vào `curated.approved_topics` “cho tiện join” không? Nêu ít nhất sáu kiểm tra source/report privacy.

### Bài 24 — Memo lãnh đạo

Viết 8–10 câu về mục đích phân tích topic, dữ liệu 12 ticket, 20 gold spans, TP/FP/FN, FN có rủi ro, privacy gate, thống kê topic, suppression, giới hạn mô hình và bước triển khai tiếp theo. Không tuyên bố tuân thủ pháp lý hoặc an toàn production từ synthetic metrics.

### Gợi ý tự đối chiếu

1. **Bài 1:** Không cần raw identifiers. Schema tối thiểu có **topic/intent, kỳ thời gian, số ticket và nguồn/quality status phù hợp**, có controls cho nhóm nhỏ. Nếu cần kiểm lặp lại, chỉ thêm scoped pseudonymous key khi được phê duyệt, không mặc định.
2. **Bài 2:** Tên/email có thể định danh trực tiếp; BOOK/ACCT codes là **định danh gián tiếp nhưng linkable** tới customer tables và có thể tiết lộ giao dịch. Cần bảo vệ theo context và access, không chỉ theo ký tự có trong mã.
3. **Bài 3:** **Không**. Nội dung sức khoẻ/hoàn cảnh riêng có thể nhạy cảm về ngữ nghĩa; regex format 0 matches không chứng minh an toàn. Cần policy/risk classifier/reviewer, quarantine và kiểm external embedding use.
4. **Bài 4:** **Không**. HMAC token là **pseudonymization** có linkability và key compromise/re-ID risk. Ưu điểm là hỗ trợ group repeat events theo scope mà không xuất raw account ID; vẫn phải quản lý ACL, secret, retention.
5. **Bài 5:** Phone/email có miền đoán nhỏ, có thể hash dictionary values để tra ngược. HMAC cần **secret protected** để ngăn lookup công khai; domain separation theo scope giảm join ngoài mục đích. Không hardcode secret hoặc gọi HMAC anonymous.
6. **Bài 6:** “**Không nhận OTP trên số [PHONE] cho [ACCOUNT].**” Giữ nguyên context “không nhận OTP”, loại số liên hệ và account ID.
7. **Bài 7:** Hai chuỗi Unicode hiển thị giống nhau có byte/code points khác, dictionary miss/offset sai. Dùng **NFC** nhất quán; redact trên cùng normalized string hoặc dùng explicit offset map.
8. **Bài 8:** Overlaps làm lệch offsets, nested replacements có thể xoá một phần identifier hoặc làm hỏng placeholders. Resolve spans trước, ưu tiên theo risk/type/length policy, kiểm bounds và review ambiguous overlaps.
9. **Bài 9:** PERSON **4**, EMAIL **4**, PHONE **4**, ACCOUNT **4**, BOOKING **3**, ADDRESS **1**; **tổng 20**.
10. **Bài 10:** T06 và T12 **không có personal gold** theo guideline case; **10/12 tickets** có ít nhất một gold span. T12 vẫn có generic mailbox nhưng được coi không là personal email của cá nhân trong toy guideline.
11. **Bài 11:** `support@example.test` được gán là hộp thư chung/tổ chức trong gold, nên regex EMAIL match là **FP so gold personal PII**. Nếu policy cấm xuất **bất kỳ email**, việc che nó vẫn phù hợp policy; annotation target khác transformation rule.
12. **Bài 12:** T11 bị bỏ sót **PERSON “Mai Phương”**, nhưng PHONE `0912 345 611` vẫn được match. Do đó document flag đúng không có nghĩa mọi personal spans đã được che.
13. **Bài 13:** \(TP=19\), \(FP=20-19=\boxed{1}\), \(FN=20-19=\boxed{1}\).
14. **Bài 14:** \(Precision=19/(19+1)=\boxed{95\%}\); \(Recall=19/(19+1)=\boxed{95\%}\); \(F1=\boxed{95\%}\). **Không** diễn giải F1 thành probability record an toàn hay số phần trăm dữ liệu được phép xuất.
15. **Bài 15:** \(Recall_{PERSON}=3/4=\boxed{75\%}\), \(Recall_{PHONE}=4/4=\boxed{100\%}\). Với 4 phone synthetic và tên dictionary nhỏ, không thể suy recall ổn định trên tên/phone formats ngoài đời.
16. **Bài 16:** \(TP_{doc}=10\), \(FP_{doc}=1\), \(FN_{doc}=0\), \(TN_{doc}=1\). \(Recall_{doc}=10/10=\boxed{100\%}\), \(Precision_{doc}=10/11≈\boxed{90,91\%}\). Một ticket flagged vẫn có PERSON span còn lộ.
17. **Bài 17:** `BLOCKED_REVIEW_REQUIRED` hoặc **quarantine**; cần NER/secondary detectors, human review, source-risk checks, full redaction audit, independent holdout và policy approval trước release.
18. **Bài 18:** Login **4/12=33,33%**; booking **3/12=25%**; profile **2/12=16,67%**; other **2/12=16,67%**; notification **1/12=8,33%**. Đây chỉ là bộ số **giả lập**, không đại diện cho Rental App/khách hàng thật.
19. **Bài 19:** Hiển thị riêng **login4, booking3**. Gộp profile2+other2+notification1 = **5** trong `SUPPRESSED_COMBINED`. Nhiều filters, releases theo thời gian và phép trừ bảng vẫn có thể tái suy nhóm; k đơn giản không đủ.
20. **Bài 20:** Random ticket split làm **same-user/nearly-duplicate leakage**; TF–IDF trên cả corpus gây preprocessing/test leakage. Với khách mới, group split user/token; với tương lai, time split theo as-of; fit vocabulary/transformers trong training folds.
21. **Bài 21:** **Không**: embedding đã lấy tín hiệu từ raw. Nên **intake → detect/secret scan → risk gate/redact → approved minimized text → embedding** trong môi trường có quyền, rồi kiểm output/index/retention.
22. **Bài 22:** Thêm đúng tên đã thấy trong test rồi tự chấm cùng test gây **test-set overfitting**. Cần dev/validation để cải tiến, locked holdout mới độc lập, labels từ reviewer, nhóm tên/ngôn ngữ/format đa dạng, và report both FN privacy risk + FP utility costs.
23. **Bài 23:** **Không**, cột raw phone/email trái data minimization. Kiểm purpose, authorized views, unique IDs, source completeness, PII/secret scan, review statuses, lineage/version, logs/exports ACL, retention và small-cell controls.
24. **Bài 24:** Ví dụ: “Mục tiêu là báo cáo các chủ đề hỗ trợ để cải thiện sản phẩm, không cần liên hệ khách hàng trong dữ liệu phân tích. Bộ dữ liệu giả lập có **12 ticket và 20 personal-identifier spans**. Detector prototype có **19 TP, 1 FP và 1 FN**, cho precision/recall/F1 span đều **95%**. Nhưng FN là một tên cá nhân, vì vậy không thể xuất bản redacted text này như dữ liệu đã an toàn. Nhóm cần chặn record, bổ sung lớp nhận diện theo ngữ cảnh/reviewer và đánh giá trên holdout độc lập. Bảng chủ đề có login4, booking3, profile2, other2, notification1, nhưng các nhóm nhỏ không được công bố riêng theo policy minh họa k=3. Analytics zone nên ưu tiên **topic aggregates**, không giữ raw text/identifiers hoặc user tokens không cần. Cần kiểm quyền truy cập, logs, embeddings, downstream exports, retention và incident workflow. Đây là kết quả giảng dạy synthetic, không phải bằng chứng hiệu quả production hay tuyên bố tuân thủ mọi quy định.”

## 24. Kết luận

**Xử lý thông tin nhận dạng trong dữ liệu văn bản bắt đầu từ mục đích phân tích và nguyên tắc chỉ giữ dữ liệu cần thiết**, không bắt đầu bằng một regex. Tên, email, điện thoại, mã liên kết với tài khoản, địa chỉ và nội dung nhạy cảm có thể xuất hiện ở nhiều format, trong văn bản, bản ghi âm, ảnh và metadata. Một pipeline trách nhiệm cần **source controls, Unicode normalization, nhận dạng nhiều lớp, kiểm spans và ngữ cảnh, human review/risk gate, phân quyền, retention và giám sát downstream**.

Trong bộ số DATA_ANALYTICS giả lập, có **12 ticket, 20 gold identifier spans**; detector tìm đúng 19, che nhầm một email hộp thư chung và bỏ sót tên “Mai Phương”, nên span precision/recall/F1 đều **95%**, riêng recall PERSON **75%**. Document-level recall 100% vẫn không phát hiện đầy đủ mức độ lộ thông tin. Vì vậy dữ liệu redacted **không được coi đã qua gate** chỉ dựa trên các metric đó. Thống kê chủ đề có thể làm từ **nhãn đã phê duyệt** và small-cell controls mà không xuất raw text.

**Pseudonymization không đồng nghĩa anonymization; HMAC không tự xóa rủi ro liên kết; redaction không đảm bảo mọi ngữ cảnh nhận dạng đã biến mất.** Để đưa ra khuyến nghị kinh doanh có trách nhiệm, cần vừa đánh giá chất lượng NLP vừa đánh giá rủi ro bảo vệ dữ liệu theo nguồn, type và tình huống, chặn trường hợp chưa đủ chắc chắn, và chỉ công bố thông tin phù hợp với mục đích đã được phê duyệt. Đó là nền tảng để phân tích văn bản dẫn tới **khuyến nghị kinh doanh có căn cứ** mà không đánh đổi quyền riêng tư không cần thiết.
