# Dùng anonymization giả: anti-pattern biến dữ liệu còn nhận dạng được thành “ẩn danh” trên giấy

## 1. Bối cảnh và định nghĩa

**Dùng anonymization giả** là anti-pattern trong đó hệ thống tuyên bố dữ liệu đã **ẩn danh (anonymous/anonymized)** nhưng thực chất vẫn có thể **phân biệt, liên kết, suy luận hoặc tái nhận dạng** một cá nhân/chủ thể nhờ giá trị còn lại, thông tin phụ trợ, khóa ánh xạ, metadata hoặc bản sao. Hệ quả là đội ngũ có thể **hạ nhãn nhạy cảm, mở quyền chia sẻ, giữ quá lâu, đưa vào môi trường thử nghiệm/AI hoặc bỏ qua yêu cầu xóa** trên một giả định không có bằng chứng.

Ví dụ rất phổ biến: loại họ tên khỏi bảng khách hàng, nhưng giữ nguyên **mã định danh nhất quán, ngày sinh, mã bưu chính, lịch sử đặt lịch và dấu thời gian chính xác**; hoặc thay email bằng SHA-256 không khóa rồi gọi là “anonymous”. Trường hợp khác là chèn dấu *** vào giao diện nhưng API, logs và export vẫn chứa dữ liệu thật. Các phương pháp đó có thể **giảm độ hiển lộ**, nhưng **không tự chứng minh dữ liệu không còn liên quan đến một người**.

Trong chương **Anti-pattern** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chủ đề liên hệ trực tiếp việc **kiểm kê, phân loại dữ liệu, nhãn nhạy cảm, hạn chế thu thập, ràng buộc mục đích và phạm vi chia sẻ, masking/redaction, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử** trong suốt vòng đời. Biện pháp ẩn danh không đúng có thể phá vỡ nhiều chính sách cùng lúc, không chỉ một thuật toán làm sạch.

> **Luận điểm trung tâm:** “Không còn nhìn thấy tên” không có nghĩa “không thể xác định người”. Một kỹ thuật như masking, tokenization, encryption, hashing hoặc tổng hợp có thể hữu ích, nhưng kết luận **anonymous** phải được đánh giá theo **dữ liệu, bối cảnh, kẻ có khả năng truy cập, nguồn thông tin phụ trợ, khả năng liên kết, độ bền của bảo vệ và mục đích sử dụng**; ghi rõ rủi ro còn lại và giới hạn của kết luận.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **anonymization, pseudonymization, de-identification, masking, redaction, tokenization, hashing, encryption, synthetic data và aggregation**.
2. Phát hiện các anti-pattern **hash không khóa, ID ổn định liên nguồn, che giao diện nhưng lộ API, quasi-identifiers, nhóm nhỏ, metadata/log/AI leakage**.
3. Giải thích **singling out, linkability, inference và re-identification** mà không đồng nhất chúng.
4. Xác định **threat model, recipient, auxiliary data, release channel, thời gian và cập nhật liên tục** cho việc đánh giá rủi ro.
5. Áp dụng **data minimization và purpose/field-level sharing** trước khi nghĩ đến việc biến bản sao thô thành “anonymous”.
6. Hiểu giá trị và giới hạn của **k-anonymity, l-diversity, t-closeness, differential privacy và synthetic data**.
7. Thiết kế **assessment workflow, evidence register, release gates, no-silent-declassification, retention/deletion/copy management**.
8. Sử dụng các mẫu **YAML, JSON, PostgreSQL, Java/Spring Boot, Mermaid, Gherkin** để kiểm thử/giám sát; không coi ví dụ là chứng nhận ẩn danh.
9. Xử lý tình huống vendor, analytics, AI, search index và staging mà không làm lộ dữ liệu để kiểm tra.

## 2. Phân biệt các thuật ngữ: cùng che dữ liệu nhưng không cùng kết luận

| Thuật ngữ | Chức năng | Còn khả năng nhận dạng/liên kết? | Không được tự kết luận |
| --- | --- | --- | --- |
| **Anonymization** | Xử lý nhằm đưa nguy cơ xác định cá nhân xuống mức được chấp nhận theo phương pháp, bối cảnh và chuẩn áp dụng. | Phải đánh giá cả thông tin phụ trợ và diễn biến thực tế. | Không tồn tại rủi ro tái nhận dạng trong mọi tương lai. |
| **Pseudonymization** | Thay identifier trực tiếp bằng mã/alias, giữ cơ chế liên kết khi cần. | Thường có, đặc biệt khi còn lookup table/key hoặc token ổn định. | “Mã giả” = dữ liệu vô danh. |
| **De-identification** | Khái niệm rộng cho việc giảm/loại yếu tố định danh. | Tùy kỹ thuật, recipient và threat model. | Mọi de-identified dataset đều anonymous. |
| **Masking** | Che hoặc thay một phần dữ liệu khi hiển thị/sử dụng. | Backend, token hoặc dữ liệu còn lại có thể nhận dạng. | Che UI đồng nghĩa source đã được bảo vệ. |
| **Redaction** | Loại bỏ thông tin khỏi tài liệu/output được chia sẻ. | Cần kiểm residual text, metadata, OCR, layers. | Vẽ hình chữ nhật đen lên PDF là redaction thật. |
| **Tokenization** | Thay giá trị bằng token theo vault hoặc biến đổi xác định. | Token có thể tra ngược/liên kết; format/structure có thể rò. | Token = anonymous. |
| **Hashing** | Tạo digest từ input. | Với miền giá trị nhỏ, đoán/dictionary; stable digest cho phép join. | Không đảo trực tiếp được hàm hash = không tái nhận dạng được. |
| **Encryption** | Bảo mật nội dung cho người không có khóa. | Người giữ key có thể giải mã; metadata vẫn hiện. | Ciphertext luôn vô danh. |
| **Aggregation** | Tổng hợp nhiều records thành thống kê. | Small groups, differencing hoặc rare events có thể tiết lộ. | Không có row-level data = không thể suy cá nhân. |
| **Synthetic data** | Sinh records giả nhằm thay thế dữ liệu thật. | Có thể memorize/duplicate rare training records hoặc giữ quan hệ linkable. | Được sinh bằng model = không chứa dữ liệu thật. |
| **Differential privacy (DP)** | Bảo đảm toán học cho một cơ chế phân phối kết quả dưới giả định và tham số rõ ràng. | Giảm ảnh hưởng của từng cá nhân; bảo đảm phụ thuộc cơ chế, ngân sách và triển khai. | Có thêm noise tùy ý là DP hoặc bảo đảm tuyệt đối không có inference. |

### Anonymous là kết luận dựa trên bối cảnh, không phải tên thuật toán

Một bảng bỏ tên nhưng giữ record_id liên kết tới CRM gốc là **pseudonymous** trong phạm vi tổ chức còn mapping; với vendor không có mapping vẫn có thể bị liên kết qua hành vi hoặc nguồn công khai. Ngược lại, một thống kê tổng hợp đã được thiết kế, kiểm rủi ro và kiểm soát phát hành có thể có rủi ro thấp hơn đáng kể, nhưng vẫn cần xem **nhóm hiếm, các truy vấn lặp, dữ liệu nền biết trước và đầu ra khác**.

### Quy tắc cho bài học

Khi không có đánh giá phù hợp, hãy gọi trạng thái **PSEUDONYMIZED, MASKED, REDACTED, TOKENIZED, AGGREGATED, SYNTHETIC_UNVERIFIED hoặc REIDENTIFICATION_RISK_UNKNOWN**. Không sử dụng từ **ANONYMOUS_VERIFIED** chỉ vì một pipeline có tên anonymizer.

## 3. Vì sao anti-pattern này nguy hiểm cho toàn bộ chương trình bảo vệ dữ liệu?

Giả ẩn danh không chỉ gây rủi ro nhận dạng. Nó tạo **chuỗi quyết định sai**:

~~~text
Assumed anonymized
  -> sensitivity label downgraded
  -> purpose/recipient review skipped
  -> weaker access and DLP
  -> broader analytics/AI/test sharing
  -> longer retention and more copies
  -> weaker incident/deletion response
  -> re-identification risk becomes widespread
~~~

Ví dụ một dataset từng là **Confidential** được đổi thành **Public** sau khi thay email bằng hash. Nó có thể bị đồng bộ tới **BI dashboard, QA test database, vendor SaaS, event warehouse, CSV export và AI retrieval index**. Nếu sau đó hash được liên kết ngược, không chỉ một data asset mà **toàn bộ chuỗi các bản sao** đều cần đánh giá quyền, rủi ro và khả năng containment.

### Bốn nhầm lẫn lớn

1. **Ẩn giá trị ở một nơi nhưng quên nơi khác:** UI hiển thị masked, trong khi API response, log hoặc backup vẫn có plaintext.
2. **Loại identifiers trực tiếp nhưng giữ quasi-identifiers:** hành vi, địa lý, thời điểm, tuổi, loại dịch vụ, bệnh/tài chính vẫn đủ để phân biệt một người.
3. **Tin rằng người nhận không có mapping:** người nhận có thể có dữ liệu bổ sung, kết hợp các releases hoặc xây mapping bằng các tập công khai/riêng.
4. **Xem một assessment là vĩnh viễn:** nguồn ngoài và kỹ thuật thay đổi, dataset được nối với nguồn mới, recipient mở rộng, thời gian trôi qua làm rủi ro khác trước.

### Rủi ro cần gọi đúng tên

Không phải mọi mã giả đều ngay lập tức khiến toàn bộ dataset bị người ngoài xác định danh tính. Nhưng **khả năng liên kết và quản trị mapping** là rủi ro có thật, cần phân biệt **confirmed re-identification, plausible attack path, potential disclosure, observed transfer và unknown**. Không được thổi phồng và cũng không được tự đánh dấu zero risk.

## 4. Threat model: ai có thể tái nhận dạng dữ liệu, bằng cách nào?

Đánh giá một release phải đặt câu hỏi về **đối thủ hoặc người sử dụng có thể truy cập dữ liệu gì**, không chỉ “có cột name không?”.

| Chủ thể/bên nhận | Thông tin có thể sẵn có | Đường tái nhận dạng cần kiểm |
| --- | --- | --- |
| **Internal analyst** | CRM, HR records, order history, authorized token lookup. | Join theo ID, cohort, thời điểm, trường hiếm. |
| **Support vendor** | Ticket metadata, contact logs, nhiều tenant có khách trùng. | Correlate events/tokens tới customer account. |
| **Other SaaS processor** | Clickstream, email delivery, IP/device signals. | Cross-service linkage. |
| **Research recipient** | Public profiles, datasets khác, domain knowledge. | Match quasi-identifiers và unique patterns. |
| **Malicious insider** | Query privileges, backups, key vault hoặc audit. | Reconstruct plaintext/linkage/ownership. |
| **External attacker** | Breached auxiliary data, public posts, visible aggregates. | Linkability, differencing, membership inference. |
| **Model/API user** | Repeated query outputs, embeddings, model completions. | Extraction, memorization, presence inference. |

### Ba loại rủi ro chính

**Singling out:** có thể tách một record hoặc một tập nhỏ là của cùng một cá thể, dù chưa biết tên. **Linkability:** có thể nối các quan sát của cùng cá thể qua các bảng, phiên, lần phát hành. **Inference:** có thể suy đặc điểm nhạy cảm, tình trạng hoặc quan hệ của cá thể từ outputs. Các khái niệm liên quan nhưng không đồng nhất; một release không có tên người vẫn có thể gây hại qua **singling out hoặc inference**.

### Context quan trọng

Số người trong dataset, phân bố đặc điểm, độ hiếm, miền địa lý, thời gian, kênh phát hành (**internal restricted access** khác **public internet**), tài nguyên tấn công và **khả năng kết hợp nhiều phiên bản** đều ảnh hưởng kết luận. Không đặt một giá trị “anonymization level=80%” không có định nghĩa thống kê rồi dùng nó cấp quyền.

## 5. Direct identifiers, quasi-identifiers và sensitive attributes

| Nhóm | Ví dụ | Vấn đề |
| --- | --- | --- |
| **Direct identifiers** | Họ tên kết hợp context, số định danh, email, số điện thoại, account handle. | Có thể nhận dạng/truy vấn trực tiếp. |
| **Quasi-identifiers** | Tuổi/ngày sinh, khu vực nhỏ, nghề, ca làm, địa điểm, timestamp, loại sản phẩm hiếm. | Kết hợp nhiều field tạo fingerprint. |
| **Behavioral identifiers** | Chuỗi vị trí, lịch sử đặt lịch, chuỗi click, thời điểm vào/ra, device patterns. | Hành vi hiếm có thể ổn định và nhận diện. |
| **Linkage keys** | Persistent pseudonymous ID, hash email, cookie ID, token contact, deterministic encrypted identifier. | Cho phép nối nguồn hoặc thời gian. |
| **Sensitive attributes** | Lương, tình trạng sức khỏe, giao dịch, yêu cầu hỗ trợ, nghề nghiệp trong context nhạy cảm. | Có thể bị suy ra sau khi linkage dù trường nhạy cảm không là identifier. |
| **Metadata** | EXIF/GPS, PDF properties, author name, file path, request ID, audit actor, prompt metadata. | Rò identity từ lớp không được xem là payload. |

### Ví dụ sử dụng dữ liệu tổng hợp giả

~~~text
record_ref  | age_range | district  | appointment_time | service_type
r101       | 35-39     | small-A   | 07:35 2026-11-30| rare-procedure
r102       | 20-24     | large-B   | 09:00 2026-11-30| general-service
r103       | 40-44     | large-B   | 10:00 2026-11-30| general-service
~~~

Đã xóa tên và email nhưng record **r101** có thể là người duy nhất trong một khu vực nhỏ sử dụng dịch vụ hiếm vào giờ cụ thể. Nếu bên nhận có lịch hẹn/ảnh check-in hoặc bài đăng công khai, họ có thể nối lại. Đây là **ví dụ synthetic**, không chứa dữ liệu cá nhân thật và không chứng minh luôn có thể tái nhận dạng một người cụ thể.

### Quasi-identifier là tính chất theo nguồn đối chiếu

Một field ít nhạy cảm khi đứng riêng có thể rất mạnh khi kết hợp. Đừng lưu danh sách “PII columns” tĩnh rồi tuyên bố mọi field còn lại là anonymous. Phải đánh giá **combinations, uniqueness, auxiliary datasets và recipient capabilities**.

## 6. Vấn đề ở cấp bản ghi, tập dữ liệu và các bản sao

### Cấp bản ghi

Một record không còn tên nhưng chứa **identifier ổn định, mô tả sự kiện hiếm hoặc geographic trail** vẫn có thể link tới một người. Ngay cả khi không thể gọi tên, nó vẫn có thể tiết lộ tình trạng nhạy cảm nếu **cùng cá thể đã được tách riêng**.

### Cấp tập dữ liệu

Các records khác nhau cung cấp thêm tín hiệu để ghép hoặc lọc. Phân bố có thể lộ **small cells, outliers, unique combinations**, còn các phiên bản export trước/sau làm lộ records mới/xóa qua **set differencing**.

### Cấp chuỗi bản sao

Nguồn đã redact nhưng **queue, DLQ, index, cache, logs, backups, training artifacts, spreadsheet attachments và vendor copies** có thể vẫn chứa nguyên bản. Một phép biến đổi làm dataset đích an toàn hơn không xóa những bản sao cũ. Đánh giá riêng **active data, derived data và stale copies**.

### Bảng trạng thái trung thực

| Asset | Kết quả phép biến đổi | Trạng thái nên dùng khi chưa có evidence mạnh |
| --- | --- | --- |
| API response | Masked phone field. | MASKED_DISPLAY, source personal data remains. |
| Analytics table | Persistent customer token, no email. | PSEUDONYMIZED_LINKABLE. |
| Daily BI aggregate | Count per tiny district/time. | AGGREGATED_REVIEW_REQUIRED. |
| Synthetic QA data | Model-generated customer-like rows. | SYNTHETIC_PENDING_MEMORIZATION_TEST. |
| Redacted PDF | Blacked visible area only. | REDACTION_UNVERIFIED. |
| Warehouse export | Raw data removed, but stable URL path retains ID. | IDENTIFIER_METADATA_PRESENT. |

## 7. Anti-pattern: bỏ họ tên, giữ toàn bộ quasi-identifiers

Một ETL thường dùng cách “drop(name, email, phone)” để đưa data vào warehouse. Nhưng còn **ngày sinh chính xác, mã bưu chính nhỏ, nghề ít gặp, lịch dịch vụ, timestamps hoặc chuỗi vị trí**. Với dữ liệu đa tenant, tổ hợp **tenant, field, record_id, event time** cũng có thể nối về CRM.

### Bẫy của field allowlist hời hợt

Một allowlist có các trường tưởng chừng không trực tiếp định danh:

~~~text
customer_alias, branch_id, shift_start, service_code,
district, birth_year, event_time, device_ref
~~~

Nếu customer_alias ổn định và shift_start/event_time có độ chính xác phút, mỗi hàng có thể trở thành **behavioral fingerprint**. Việc đổi customer_id thành customer_alias không tự bảo vệ khỏi join với **delivery log hoặc employee roster**.

### Biện pháp xử lý

1. **Hỏi lại mục đích:** báo cáo tháng có cần per-customer/per-event rows hay chỉ tổng hợp?
2. **Giảm chi tiết:** coarse time buckets/region bands khi vẫn đủ utility, với thử nghiệm nhóm hiếm.
3. **Giảm liên kết:** tránh ổn định mã qua tất cả purposes và recipients nếu không cần.
4. **Giảm phạm vi:** loại events hiếm, fields không dùng, hidden metadata.
5. **Kiểm risk sau biến đổi:** không cho rằng giảm precision một field đủ ngăn linkage qua phần khác.
6. **Giữ access và retention:** nếu còn re-identification risk, tiếp tục xử lý như dữ liệu có liên quan đến cá nhân theo policy và luật áp dụng.

## 8. Anti-pattern: SHA-256 của email/phone được gọi là anonymous

Một nhà phát triển thay trường email bằng **SHA-256(email)** rồi xóa email plaintext khỏi target. Hash là hàm một chiều theo nghĩa không cung cấp API “giải mã”, nhưng email/phone không có entropy ngẫu nhiên cao như một secret được tạo đúng cách. Bên có danh sách candidate có thể tính hash của candidate rồi so digest, hoặc đơn giản nối các records có cùng digest ở hai datasets.

### Mô tả không an toàn

~~~text
source_email          -> exported_customer_key
person@demo.invalid   -> sha256("person@demo.invalid")

Same canonical email:
  source A and source B get the same stable digest
  -> cross-source join remains possible
  -> knowing one identity may identify all linked events
~~~

Đây là sơ đồ synthetic, không dùng địa chỉ thật. Ví dụ không cần tính giá trị digest cụ thể để thấy **deterministic low-entropy input** và **stable cross-release identifier** là vấn đề.

### Salt không tự giải quyết hết

**Salt công khai** giúp giảm khả năng tái sử dụng bảng hash tính trước, nhưng nếu salt được biết và candidate domain nhỏ, attacker vẫn có thể thử candidate. **Salt per-record** có thể khiến joins khó hơn nhưng làm mất một số nghiệp vụ so khớp; không chứng minh an toàn trước metadata/auxiliary attacks. Nếu salt được giữ bí mật thì thiết kế gần với keyed hashing cần quản trị key rõ; không nên gọi salt như một cơ chế phân quyền.

### Cách làm đúng theo mục tiêu

- Nếu chỉ cần **đếm email duy nhất trong cùng boundary**, cân nhắc tính aggregate bên trong trusted service, không xuất key.
- Nếu cần **matching có kiểm soát**, dùng **keyed HMAC/domain separation, secret/key rotation, access restrictions** và coi token là **pseudonymous/linkable**, không anonymous.
- Nếu cần **trả lời đã trùng chưa**, trả **boolean/scoped match result** thay vì stable token cho đối tác.
- Nếu dữ liệu cung cấp cho **analytics/AI không cần identity continuity**, loại stable identifier khỏi export.
- Bất kể kỹ thuật nào, đánh giá **mức liên kết qua timestamps, location và transaction patterns** trước khi đổi nhãn.

## 9. Anti-pattern: HMAC, keyed hash và token được đánh giá quá mức

HMAC với khóa bảo vệ làm khó các phép thử từ bên ngoài khi không có key. Đây là **cải thiện hữu ích cho tokenization/pseudonymization** trong nhiều kiến trúc. Nhưng trong phạm vi holder có quyền gọi oracle, quyền xem mapping hoặc nhiều records dùng token cùng key, khả năng **liên kết** vẫn tồn tại.

| Thiết kế | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| Plain SHA-256(email). | Dễ so dữ liệu không tiết lộ plaintext trực tiếp. | Dictionary, deterministic join, no access gate. |
| SHA-256(salt + email). | Giảm reuse precomputed tables tùy salt. | Salt biết thì low-entropy còn rủi ro; stable tokens vẫn linkable. |
| HMAC(key, purpose + email). | Có secret key, domain separation. | Người có key/oracle vẫn liên kết; metadata còn. |
| Random vault token. | Không tính trực tiếp từ input; có thể revoke lookup. | Vault mapping cho phép re-identification; token reuse vẫn join. |
| Per-recipient scoped token. | Hạn chế join giữa recipients theo thiết kế. | Linkability trong recipient còn; auxiliary data vẫn tác dụng. |
| One-time transaction token. | Giảm thời gian và scope sử dụng. | Logs và underlying transaction context có thể nhận dạng. |

### Phân quyền token vault

Một token vault cần **separation of duties** giữa người dùng analytics và dịch vụ detokenization; **purpose/actor/tenant/object authorization, audit, rate limits, key lifecycle, deletion/retention, breach response**. Token không nên chứa **mã khách hàng, số điện thoại, tenant ID** có thể đọc được chỉ vì đặt tên “opaque”.

### Oracle và quyền lạm dụng

Nếu API “nhập email và trả token” cho mọi caller, một bên có thể thử danh sách candidate rồi tạo mapping ngược. Cần **requester authentication, purpose limitation, bounded usage, privacy-preserving comparison design, logging safe attempts**, không cấp public tokenization oracle.

### Rủi ro lâu dài

Một mã định danh giữ ổn định suốt nhiều năm có thể liên kết rất nhiều sự kiện và tăng nguy cơ **profile/behavior inference**. Rút ngắn thời gian giữ, hạn join theo mục đích hoặc xoay key có thể giảm rủi ro nhưng còn phụ thuộc **historical mapping và exported copies**. Rotation không tự unlink những dữ liệu đã từng phát hành.

## 10. Anti-pattern: encryption được xem là ẩn danh

**Encryption** bảo vệ thông tin với người không có khóa; nó không làm dữ liệu biến mất khỏi phạm vi nhận dạng của người có quyền giải mã. Một encrypted identifier vẫn có thể là dữ liệu thuộc về cá nhân theo risk và context, đặc biệt nếu key nằm trong cùng hệ hoặc một role analytics có thể gọi decrypt service.

### Bốn kiểu lỗi

1. **Key và data cùng trust boundary không tách:** export cả ciphertext và một service credential có quyền decrypt, rồi gọi export “anonymous”.
2. **Deterministic encryption:** cùng input có thể cho ciphertext giống nhau, tạo join/frequency signals nếu mode/nonce design tạo tính xác định.
3. **Metadata còn nguyên:** encrypted payload nhưng **object key, filenames, lengths, timestamps, source IDs, tenant paths** vẫn linkable.
4. **Logs/derivatives chứa plaintext:** giải mã trước processing rồi log exception hoặc gửi AI vendor.

### Kết luận đúng

Hãy dùng nhãn **ENCRYPTED_PERSONAL_DATA / ENCRYPTED_RESTRICTED_DATA** khi dữ liệu vẫn thuộc identity/subject scope; tách **KMS decrypt permission** khỏi quyền business data read, giới hạn key access, audit và retention. Không tự biến ciphertext thành Public hoặc cho phép giữ vô hạn.

### Mối liên hệ với crypto-shredding

Hủy key có thể làm data không còn đọc được trong một mô hình nhất định, nhưng việc coi đó là một hành động xóa hay ẩn danh đầy đủ phụ thuộc **các bản plaintext khác, backups, cached keys, shared keys, key destruction evidence và obligations**. Không công bố “mọi bản sao đã ẩn danh” nếu chưa kiểm các điều kiện đó.

## 11. Anti-pattern: UI masking và black-box redaction bị nhầm với dữ liệu vô danh

Một UI hiển thị **09******12** nhưng Network tab vẫn nhận nguyên số điện thoại là **client-side cosmetic masking**. Đối với PDF, che hình chữ nhật đen lên trang không chứng minh đã xóa **text layer, metadata, object streams, OCR, revision history hoặc attachments**.

### Các lớp cần kiểm tra

| Dạng dữ liệu | Lớp có thể còn nguyên | Kiểm thử cần làm |
| --- | --- | --- |
| Web UI | JSON/API payload, browser cache, source map, DOM hidden fields. | Test server-side projection/response no-store. |
| PDF | Underlying text, annotations, document properties, embedded files. | Inspect effective redacted output through trusted tool. |
| Word/document | Tracked changes, comments, hidden sections, properties. | Remove revisions/metadata and verify content. |
| Spreadsheet | Hidden sheets/rows, formulas, cell comments, pivot caches. | Test workbook internals and export behavior. |
| Image | EXIF GPS, background face/text, thumbnails. | Strip metadata, inspect pixels and previews. |
| Audio/video | Raw voice, subtitles, transcriptions, metadata. | Evaluate each modality, not just text summary. |
| Cloud object | File name/path, object tags, old object versions. | Classification and lifecycle across object versions. |

### Một trường hợp đúng về masking

Masking **giảm lượng dữ liệu người dùng nhìn thấy** và là kiểm soát hữu ích khi **áp ở server, đúng record/field/action, có audit và tránh raw logs**. Nhưng **masking ≠ anonymization** vì backend vẫn lưu và có thể phục hồi hoặc liên kết dữ liệu. Nếu người dùng cần reveal thì đó là action đặc biệt với **purpose/authorization/JIT review**, không đổi classification của source.

### Redaction có thể đủ cho một output, không phải mọi hệ

Một tài liệu xuất ra được redaction đúng cách và đánh giá residual identifiers có thể an toàn hơn để chia sẻ; nhưng source file, staging copy, version history và recipient context vẫn phải được quản lý. Đừng đánh dấu **ANONYMOUS_DATASET** cho cả source chỉ vì một report PDF đã redact.

## 12. Anti-pattern: aggregation và small cells được coi là bảo đảm ẩn danh

Tổng hợp dữ liệu là một công cụ mạnh để **giảm dữ liệu cần chia sẻ**, nhưng **nhóm nhỏ, bộ lọc động và chênh lệch giữa hai báo cáo** có thể khiến một người bị suy ra.

### Ví dụ tổng hợp tưởng an toàn

~~~text
Dashboard A:
  Patients in location X, rare treatment, week W = 1

Dashboard B:
  Patients in location X, rare treatment, week W
  after excluding person Z = 0

The difference discloses membership about person Z.
~~~

Đây là ví dụ khái niệm synthetic. Không cần danh sách từng bệnh nhân trong dashboard để có thể suy luận về một người khi query filters quá chi tiết hoặc có thông tin nền.

### Small-cell suppression là lớp bảo vệ, không phải chứng nhận

Có thể đặt ngưỡng trình bày, chẳng hạn **không hiện counts cho nhóm dưới 10 records**, nhưng đây là **ví dụ policy threshold**, không phải con số bảo đảm ẩn danh. Nếu dashboard cho nhiều **overlapping filters** và totals, người xem vẫn có thể trừ các nhóm để suy ra cell bị ẩn. Cần **complementary suppression, query restrictions, rate limits, privacy review, output perturbation phù hợp, fixed cohort design**.

### Rounding có ích nhưng chưa đủ

Làm tròn count từ 1 thành 0 hoặc 5 không bảo đảm khó suy ra khi các báo cáo có chồng lấn hoặc đối thủ biết gần hết records. Rounding cũng có thể gây misleading business insight. Phải mô tả **utility/privacy tradeoff, query budget và repeated release composition**.

### Không suy anonymity từ kích thước dataset

Một dataset có hàng triệu records vẫn có thể chứa **một dòng cực hiếm**; aggregate trung bình của một slice có thể phản ánh một cá nhân. Đánh giá **distribution and smallest exposed cohorts**, không chỉ total N.

## 13. k-anonymity: mô hình hữu ích nhưng không đủ để chứng minh an toàn tuyệt đối

**k-anonymity** mô tả thuộc tính của một dữ liệu phát hành đối với tập **quasi-identifiers đã chọn**: mỗi tổ hợp quasi-identifiers xuất hiện ở ít nhất **k records** theo thiết kế. Nó có thể hạn chế singling-out theo các field được xét, nhưng **không tự giải quyết background knowledge, attribute disclosure, multiple releases, auxiliary joins hoặc các fields bị bỏ sót**.

### Ví dụ mô tả nhóm

| Tuổi đã nhóm | Vùng | Loại dữ liệu nhạy cảm | Số records |
| --- | --- | --- | ---: |
| 20–29 | Area-A | Category-X | 4 |
| 20–29 | Area-A | Category-X | 3 |
| 20–29 | Area-A | Category-X | 5 |
| 30–39 | Area-B | Category-Y | 4 |

Nếu quasi-identifiers chỉ là **age_band, region**, các nhóm tương ứng có size 12 và 4, nên k tối thiểu là 4 trên dataset biểu diễn này. Nhưng nếu thêm **exact event time** hoặc **occupation**, những nhóm có thể tách nhỏ thành unique rows; nếu một nhóm có cùng sensitive category, người biết ai thuộc nhóm vẫn có thể suy đặc điểm đó.

### Hạn chế cần nhớ

- **Quasi-identifier set không đầy đủ:** omitted fields/metadata phá giả định.
- **Homogeneity attack:** mọi người trong equivalence class có cùng sensitive attribute.
- **Background knowledge:** đối thủ có thể loại nhiều candidates.
- **Composition/release attacks:** nhiều datasets thỏa k riêng lẻ nhưng join làm lộ cá nhân.
- **Outliers/suppression bias:** loại các records hiếm có thể làm méo kết quả và vẫn còn thông tin từ bản phát hành trước.
- **Group size ≠ legal anonymity certificate:** cần đánh giá toàn bộ release context và khả năng phát triển thông tin phụ trợ.

### Không dùng k như “mức pháp lý tự động”

Không có một giá trị k bảo đảm vô danh trong mọi bối cảnh. Chọn k dựa **risk appetite, mục đích, distribution, data utility và recipient**, có audit version. Ngay cả khi k=20, vẫn cần đánh giá linkability/attribute disclosure và bản sao đã phát hành.

## 14. l-diversity và t-closeness: giải quyết một số điểm yếu, không phải phép màu

**l-diversity** tìm cách tăng sự đa dạng của sensitive values trong mỗi nhóm tương đương; **t-closeness** xem phân bố sensitive attribute trong một nhóm có gần phân bố toàn dataset trong một độ đo và ngưỡng quy định hay không. Đây là các phương pháp bổ sung cho k-anonymity trong một số mô hình phát hành dữ liệu bảng.

| Phương pháp | Vấn đề giúp xem xét | Hạn chế |
| --- | --- | --- |
| **k-anonymity** | Singling out qua quasi-identifiers đã chỉ định. | Homogeneous sensitive values, auxiliary info. |
| **l-diversity** | Mức đa dạng sensitive attribute trong từng group. | Một số phân bố quá lệch, semantic similarity và background knowledge. |
| **t-closeness** | Chênh lệch phân bố nhóm so population. | Metric/distribution design, utility tradeoff, join attacks. |

### Ví dụ l-diversity không như tưởng tượng

Nhóm 10 records có ba mã bệnh khác nhau chưa chắc an toàn nếu ba mã đều cùng chỉ tới một nhóm tình trạng hiếm nhạy cảm. “Ba giá trị khác nhau” về cú pháp không đồng nghĩa **đa dạng về ngữ nghĩa**. Đồng thời một người biết khu vực/tuổi/điều kiện vẫn có thể suy hẹp khả năng.

### Kỹ thuật phụ không thay đánh giá hệ thống

Cả ba mô hình là công cụ trong một **release-risk assessment**; không chứng minh an toàn cho **unstructured logs, image, audio, vector embeddings, graph data hoặc interactive dashboards** nếu áp một cách máy móc. Không gắn nhãn ANONYMOUS chỉ vì một script xuất kết quả k=10.

## 15. Differential privacy: bảo đảm mạnh có điều kiện, không phải “thêm noise”

**Differential privacy (DP)** là thuộc tính của **cơ chế ngẫu nhiên**: phân phối kết quả không thay đổi quá nhiều khi dữ liệu của một cá nhân được thêm/bớt hoặc thay đổi, theo **định nghĩa quan hệ lân cận (adjacency)** và các tham số riêng tư. Một cách biểu diễn gần gũi cho \((\epsilon,\delta)\)-DP:

\[
\Pr[M(D)\in S]\le e^\epsilon \Pr[M(D')\in S]+\delta
\]

Với mọi cặp datasets lân cận \(D,D'\) theo định nghĩa được chọn và mọi tập kết quả \(S\). **\(\epsilon\)** và **\(\delta\)** là thông số cần giải thích; bảo đảm chỉ áp dụng khi **cơ chế, giới hạn đóng góp, nguồn randomness và việc phát hành kết quả** đúng giả định.

### Bốn sai lầm khi gọi DP

1. **Thêm nhiễu tùy ý sau SQL:** không có sensitivity bound, adjacency và calibration, nên chưa có chứng minh DP.
2. **Gọi mỗi query DP nhưng không theo dõi tổng budget:** các truy vấn lặp cùng population tiêu hao privacy budget theo composition; người dùng có thể lấy trung bình nhiễu.
3. **Đặt epsilon mà không giải thích:** epsilon=1, 5 hay 20 không tự mang nghĩa “an toàn” ngoài context, adjacency và cơ chế; phải có risk/utility review.
4. **Dataset đã được xử lý DP nên có thể phát hành raw rows:** một DP aggregate không làm source, query logs, intermediate data, training records hay unrelated outputs anonymous.

### Một thiết kế DP có trách nhiệm

| Thành phần | Phải chỉ rõ |
| --- | --- |
| **Protected unit** | Một record, một user hay tất cả records thuộc một subject? |
| **Adjacency** | Add/remove user hay replace-one, group membership assumptions. |
| **Contribution bounds** | Mỗi user có tối đa bao nhiêu events/values được tính? |
| **Sensitivity** | Mức thay đổi tối đa của statistic khi một unit đổi. |
| **Mechanism** | Laplace, Gaussian hoặc mechanism khác với chứng minh phù hợp. |
| **Privacy parameters** | epsilon, delta, composition/accountant và policy owner. |
| **Randomness** | PRNG/seed handling phù hợp; không dùng seed công khai để undo noise. |
| **Release governance** | Query admission, approved analytics purpose, budget exhaustion, logging. |
| **Validation** | Accuracy/utility test, formal review, integration and repeated query tests. |

### Một ví dụ đúng cách ghi trạng thái

~~~text
report_type: APPROVED_DP_AGGREGATE
protected_unit: CUSTOMER
adjacency: ADD_OR_REMOVE_ONE_CUSTOMER
mechanism_ref: reviewed_mechanism_v3
epsilon: documented_value
delta: documented_value
budget_scope: customer_service_analytics_2026w48
remaining_budget_state: VERIFIED_BY_ACCOUNTANT
raw_user_rows_in_release: false
proof_and_implementation_review: REQUIRED
~~~

Đây là mô tả contract, **không phải một DP implementation** và không mặc định mọi DP output đáp ứng chuẩn anonymity pháp lý trong mọi trường hợp. DP giúp giảm nguy cơ **inference do contribution của một người**, nhưng không thay **purpose, access, retention, source security hoặc recipient governance**.

## 16. Synthetic data: “sinh ra” không đồng nghĩa “không ai là người thật”

Dữ liệu synthetic có giá trị lớn cho **development/testing**: tạo fixtures với schema, edge cases và phân bố gần yêu cầu mà không cần chia sẻ records thật. Tuy nhiên có những nguồn synthetic rủi ro:

- **Copy rồi đổi tên:** giữ nguyên số điện thoại, địa chỉ, ngày, rare events; đây là masked/pseudonymized data, không phải synthetic độc lập.
- **Model memorize training rows:** generator có thể phát lại nguyên hoặc gần nguyên một số records rare/unique.
- **Synthetic data giữ stable source mapping:** mỗi fake_user_123 tương ứng chính xác một customer thật qua vault có thể liên kết.
- **Rare combinations:** dù individual values giả, sự kết hợp gần như unique có thể tái hiện một người.
- **Training data hoặc prompts rò vào logs/model artifacts:** output trông synthetic nhưng pipeline vẫn xử lý real PII.
- **QA dùng real customer addresses để “kiểm thực tế”:** đã biến test data thành production copy.

### Mức rủi ro khác nhau

| Nguồn synthetic | Rủi ro | Yêu cầu |
| --- | --- | --- |
| Handcrafted fixtures hoàn toàn giả, không lấy từ người thật. | Thường ít linkage hơn, nhưng vẫn có thể vô tình trùng real data. | Provenance, domain reserved/example values, egress safeguards. |
| Faker random với validation constraints. | Có thể vô tình tạo identifier trùng thực. | Use reserved/test ranges where possible, safe routing. |
| Statistical generator học trên production. | Memorization, membership and attribute inference. | Model privacy/utility evaluation, restricted training, output testing. |
| Copy actual records rồi thay vài fields. | High linkage/retained sensitive values. | Không gọi anonymous; treat as personal data unless proven otherwise. |
| Synthetic data có per-row secret mapping. | Reversible/pseudonymous by construction. | Vault controls and data lifecycle. |

### Kiểm thử synthetic output

Đánh giá **exact or near-duplicate overlap** trong protected environment, đặc biệt rare combinations; dùng **membership/attribute inference risk analysis ở mức phù hợp**, kiểm **provenance, source data use, model checkpoints/embeddings, output leakage, copy retention**. Không thử “tái nhận dạng” bằng cách công bố names hoặc tìm người thật trong public datasets không được phép.

### Test data không cần đúng danh tính

Đối với kiểm thử Java/Spring Boot, điều quan trọng thường là **format constraints, nullable fields, unique keys, state transition, timezone, Unicode, concurrency và validation errors**. Dùng **synthetic edge cases** thường giải quyết được mục đích mà không mang rủi ro customer dataset. Nếu cần production-like distribution, xem xét **privacy-reviewed aggregate statistics** hoặc generator có kiểm soát thay vì row-level cloning.

## 17. AI/LLM: prompt, output, training và embedding không tự vô danh

Một luồng AI có thể nhận support tickets/clinical notes/HR records đã bị **xóa tên**, nhưng vẫn giữ **quasi-identifiers, đặc điểm hiếm, timestamp, location, document IDs, customer stories hoặc order details**. LLM có thể nhắc lại chi tiết nhạy cảm trong **answer, summary, trace, tool call hoặc retrieval snippets**.

### Các đường rò

~~~mermaid
flowchart TD
    SRC["Source sensitive records"] --> RED["Masking / redaction step"]
    RED --> P["Prompt and tool arguments"]
    P --> MODEL["AI service / external processor"]
    MODEL --> OUT["Generated summary / inference"]
    SRC --> EMB["Embedding / vector index"]
    EMB --> RET["Search/RAG retrieval"]
    RET --> OUT
    P --> LOG["Application / vendor logs and telemetry"]
    MODEL --> COPY["Model provider retention / diagnostics / backups"]
    OUT --> SHARE["API response / dashboard / export"]
    OUT --> AIQ["Other retrieval or analytics copies"]
    LOG --> LIFECYCLE["Purpose, access, retention and deletion review"]
    COPY --> LIFECYCLE
    AIQ --> LIFECYCLE
    SHARE --> LIFECYCLE
~~~

### Embedding không phải anonymous ciphertext

Embedding là **vector biểu diễn thông tin nội dung** phục vụ similarity/search, không phải cơ chế mã hóa bảo mật hoặc ẩn danh được chứng minh. Trong một số bối cảnh có thể suy **membership, semantic/attribute information**, hoặc retrieve nội dung liên quan qua hệ thống có quyền. Metadata như **source IDs, collection name, chunks, vector-neighbor links** càng tăng linkability.

### Những giả định sai

| Phát biểu | Vấn đề | Thay thế |
| --- | --- | --- |
| “Xóa tên khỏi prompt nên không còn dữ liệu cá nhân.” | Free text/quasi-identifiers còn. | Purpose-specific redaction và sensitive inference review. |
| “Embedding không đọc được như text nên anonymous.” | Semantic leakage và linking vẫn có thể xảy ra. | Access/tenant filters, encryption, current deletion in indexes. |
| “AI-generated summary không thuộc source.” | Derived output có thể giữ/suy sensitive attributes. | Classify output; lineage/purpose/retention. |
| “Model synthetic nên có thể publish checkpoints.” | Memorization/training leakage. | Training/weight privacy review and export controls. |
| “Provider nói không dùng training là đủ.” | Logs, support access, backups, account feature settings vẫn liên quan. | Contract/feature/recipient/retention verification. |

### Reclassification của derived outputs

Một summary có thể **ít PII trực tiếp hơn nhưng nhiều thông tin suy luận hơn**; do đó không tự áp quy tắc “output label = Public nếu input masked”. Cần đánh giá **content thực, recipient, joinability, retrieval capabilities và field purpose**.

## 18. Dữ liệu log, audit, traces và nguồn ẩn danh giả

Đội ngũ có thể ẩn tên trong business table rồi quên rằng **HTTP headers, IP, device/session IDs, trace IDs, request paths, exception messages, query parameters, raw payloads và support tickets** vẫn chứa identifiers. Trace ID không luôn là PII tự thân, nhưng nếu nối được tới user session/ticket thì là linkage key.

### Sự khác nhau giữa audit và analytics

**Security audit** có thể cần biết actor và resource để điều tra; đó là mục đích có quyền riêng, không có nghĩa cần phát hành **actor-level logs** cho toàn bộ analysts. **Analytics dashboard** có thể chỉ cần tổng theo nhóm đủ lớn. Tránh copy raw audit ledger sang data lake rồi gắn nhãn Public vì đã đổi usernames thành hashes.

### Mô hình log an toàn hơn

~~~text
event_type: APPROVED_FIELD_REVEAL
actor_ref: scoped_internal_actor_ref
case_ref: protected_case_ref
tenant_ref: protected_tenant_ref
field_category: CONTACT_PHONE
action: VIEW_IN_APPROVED_UI
decision: ALLOWED_SCOPED
raw_field_value: NOT_LOGGED
evidence_ref: restricted_audit_locator
~~~

Safe refs vẫn **có thể là personal/linkable metadata**, cần **RBAC/ABAC, encryption, purpose limitation, retention, audit-of-audit**. Không coi việc thay một email bằng actor_ref làm audit event anonymous.

### Debug exception và stack traces

Không log **SQL bind values, request bodies, Authorization tokens, prompts/attachments, full database rows** trong generic exception handler. Dùng error categories/safe correlation IDs; nếu cần forensic raw sample, lưu ở **case-scoped protected evidence store** với thời hạn và approval.

## 19. Re-identification nhờ kết hợp nhiều bản phát hành

Một dataset ở thời điểm T0 có thể được đánh giá rủi ro thấp khi đứng riêng; bản phát hành T1 có thêm **event, region, status hoặc day bucket** và trở thành dữ liệu phụ trợ cho T0. Tương tự, một recipient có thể liên kết **BI aggregate, shipping records, job schedule và social posts**.

### Hai cơ chế phổ biến

**Join/linkage:** stable token, event sequence hoặc rare combination nối datasets. **Differencing:** một report “tất cả” và một report “trừ nhóm X” tiết lộ contribution của nhóm X; truy vấn lặp và time-series updates làm việc này dễ hơn.

### Thiết kế release registry

Mỗi release cần **release_ref, dataset/version, fields, grouping, recipient, distribution scope, purpose, anonymization method, assessment version, allowable joins, known previous releases và review triggers**. Khi phát hành bản mới, xem **compositional risk** với các bản đã chia sẻ, không reset risk chỉ vì file có tên khác.

### Khi không thể thu hồi mọi bản phát hành

Một CSV public hoặc vendor offline copy không thể chắc chắn đã thu hồi đầy đủ. Vì thế **pre-release assurance quan trọng hơn việc hy vọng xóa hậu kỳ**. Nếu phát hiện rủi ro mới, containment có thể gồm **disable future releases, restrict available APIs, revoke links, require vendor follow-up và incident assessment**, cùng báo cáo **unknown residual copies**.

## 20. Liên kết qua vị trí, thời gian, đồ thị và hành vi

Các datasets về **mobility, location history, graph edges, purchasing history hoặc event sequences** có thể khác dữ liệu bảng truyền thống: nhiều record của cùng một cá nhân tạo một mẫu gần như duy nhất.

| Dataset | Quasi-identifiers dễ bị bỏ qua | Giảm rủi ro |
| --- | --- | --- |
| **Logistics** | Pickup/dropoff precise time+geo, route sequence. | Coarser aggregates, no stable user token, safe cohort review. |
| **Workforce** | Shift schedule, facility, rare role, age band. | Broad groups, restricted query filters, no exact timestamp export. |
| **Health/support** | Rare service, appointment time, region, symptoms. | Purpose-bound safe aggregates, suppression/DP when appropriate. |
| **Finance** | Unusual merchant, amount, timestamp, location. | Bucketed features and vetted purpose-specific summaries. |
| **Graph/social** | Contacts, neighbors, relationship topology. | Evaluate graph re-identification/linkability, not only node IDs. |
| **IoT/device** | Sensor pattern, persistent device fingerprint, location. | Reduce fidelity and identity continuity per purpose. |

### Kênh public có risk khác restricted internal

Cùng một bảng có thể được phép dùng trong **restricted data science enclave** nhưng không phù hợp **public download**. Quản trị cần tách **anonymous for whom/in which release context**, không một flag duy nhất điều khiển cả internal và external sharing.

### Đánh giá hành vi kết hợp theo thời gian

Ngay cả khi từng ngày chỉ xuất một **coarse bucket**, chuỗi 90 ngày vẫn có thể tiết lộ người hoặc routine. Cần xem **longitudinal composition**, không chỉ k-size của từng snapshot. Nếu có person-level tracking, hãy gọi đúng là pseudonymous/linkable và duy trì controls.

## 21. Classification, purpose và field-level sharing khi chưa đạt anonymity

Khi một dataset còn khả năng nhận dạng hoặc chưa đủ evidence, **không hạ sensitivity label chỉ vì đã chạy script anonymization**. Một data product có thể có hai tầng:

1. **Source/pseudonymous data product:** tiếp tục áp chính sách cá nhân/nhạy cảm, trusted actor, tenant, purpose, recipient, retention và audit.
2. **Reviewed limited disclosure output:** được đánh giá riêng về risk/utility, có scope/recipient/use conditions, chỉ công bố theo mức được duyệt.

### Release không làm mất rights của source

Nếu output được cho phép phát hành với mức rủi ro đã review, source DB vẫn giữ **classification, consent/purpose, deletion/hold, key access, logging và copy lifecycle** theo hiện trạng. Không đổi source label sang Public khi chỉ một **aggregate report** đáp ứng điều kiện chia sẻ.

### Purpose-to-field ở ngay source boundary

Nếu marketing analytics chỉ cần **monthly aggregate counts**, không chuyển full customer events rồi trông chờ vendor “ẩn danh hộ”. Ưu tiên **source-side filtering, projection, aggregation, coarse dimensions** trong trusted boundary. Không gửi dữ liệu không cần thiết đến AI/SaaS chỉ để thực hiện transform lẽ ra làm nội bộ được.

### Không dùng “đã anonymous” để bỏ retention

Khi dữ liệu thực chất còn pseudonymous, retention, restriction và deletion obligations có thể tiếp tục áp dụng theo bối cảnh. Với output đã trải qua review và được coi anonymous trong phạm vi nhất định, vẫn cần **governance của source, transformation artifacts, mapping vault, audit, backups, released copies**; không suy “toàn bộ nguồn không cần xóa”.

## 22. Quy trình thẩm định tuyên bố “anonymous”

Quy trình đúng nên yêu cầu **căn cứ, phạm vi và phê duyệt trước khi thay nhãn/chia sẻ**, không đánh dấu output “anonymous” tại bước chạy job.

~~~mermaid
flowchart TD
    REQ["Business purpose and proposed release"] --> MIN{"Can purpose use less data or an aggregate?"}
    MIN -- "Yes" --> ALT["Prepare minimal approved data product"]
    MIN -- "No" --> EXPL["Document necessity and alternatives"]
    ALT --> INV["Inventory source, fields, metadata, joins and copies"]
    EXPL --> INV
    INV --> MODEL["Threat model: recipients, linkage, auxiliary info, time"]
    MODEL --> TRANS["Versioned transformation in trusted boundary"]
    TRANS --> EVAL["Residual-risk evaluation and safe challenge tests"]
    EVAL --> DEC{"Anonymity claim supported for this release context?"}
    DEC -- "No or unknown" --> PSEUDO["Treat as personal/linkable: restrict, revise or deny release"]
    DEC -- "Yes within scope" --> AUTH["Independent review of purpose, authority and evidence"]
    AUTH --> GATE{"Approved recipient, controls and release scope?"}
    GATE -- "No" --> PSEUDO
    GATE -- "Yes" --> RELEASE["Release reviewed version with provenance and limits"]
    RELEASE --> MON["Monitor changes, composition, abuse and new auxiliary data"]
    MON --> RECHECK["Trigger reassessment, containment or rollback of future release"]
~~~

### Các bước bắt buộc

1. **Xác định mục đích, output tối thiểu và người nhận:** ai cần biết điều gì, không chỉ “team analytics cần data”.
2. **Kiểm kê đầy đủ:** fields, nested content, free text, metadata, identifiers, join keys, logs, ML artifacts, copies.
3. **Chốt nguồn và phiên bản:** dataset snapshot, data provenance, taxonomy, retention, transformation code/config.
4. **Threat model:** ai có quyền truy cập, auxiliary sources khả dĩ, lịch phát hành, background knowledge.
5. **Áp phép giảm dữ liệu:** remove unnecessary rows/fields, generalization, aggregation, token scoping hoặc DP đúng chuẩn khi phù hợp.
6. **Kiểm residual risk:** uniqueness/linkability/inference, small groups, near duplicates, prior releases, access to key vault, interactive querying.
7. **Đánh giá utility:** giữ đủ tín hiệu cho mục đích hay đã phá dữ liệu tới mức không dùng được?
8. **Independent review:** data owner, privacy/security/legal khi thích hợp theo policy và mức rủi ro.
9. **Release gate:** tenant/purpose/recipient/access, raw copy absence, audit và retention; không chấp nhận unknown như verified.
10. **Theo dõi và đánh giá lại:** các lần export mới, vendor mới, source schema thay đổi, auxiliary data, incident hoặc model update.

### Không có một câu hỏi yes/no vĩnh viễn

Tuyên bố cần gắn **dataset_version + transformation_version + threat_assumptions + recipient/release_context + assessment_date + approved_scope + limitations**. Một bản được chấp nhận cho báo cáo aggregate nội bộ không tự phù hợp để đưa lên internet hoặc cung cấp cho đối tác có dữ liệu đối chiếu.

## 23. Data inventory cho đánh giá anonymization

Một inventory tốt gồm nhiều hơn cột email/phone:

| Nhóm kiểm kê | Trường/bằng chứng cần có |
| --- | --- |
| **Source/owner** | Asset/system, data owner, tenant, subject relation, legal/processing purpose. |
| **Identifiers** | Direct ID, pseudonymous ID, cross-system mapping, lookup vault, device/session identifiers. |
| **Quasi-identifiers** | Birth/time/geography, occupation, rare events, sequence, location, graph edges. |
| **Sensitive values** | Health/HR/financial/free text, active secrets, rare category implications. |
| **Hidden data** | EXIF, document versions, embedded files, hidden sheets, OCR, comments, logs. |
| **Transforms** | Exact code/version/config, dropped fields, key scope, DP parameters if used. |
| **Intermediate copies** | Stage, buffer, trace, queue, DLQ, test fixture, model training cache. |
| **Recipients** | Business unit, processor account, region, sharing policy, onward subprocessor. |
| **Previous releases** | Date, fields/groups, recipient, scopes, accessible public data. |
| **Lifecycle** | Retention, hold, deletion ledger, map-vault expiry, backup restore constraints. |
| **Evidence** | Safe evaluation summary, reviewer approvals, tests, limitations and review triggers. |

### Data map phải bao gồm flow, không chỉ bảng

Một event có thể đi **API → Kafka → ETL → object storage → warehouse → BI → CSV export**; nếu raw actor ID còn ở Kafka/logs thì báo cáo BI tổng hợp không có nghĩa hệ đã xóa personal data. Mỗi node là **copy hoặc processing surface** cần own retention/access policy.

### Không tự thu thập thêm PII để kiểm xem PII còn không

Một data discovery scanner không nên xuất **mọi matched value** sang general central index. Tốt hơn là gửi **data category, confidence, safe path/field ref, bounded samples theo approved review access**, và audit những lần mở nội dung thực. **Scanner output** cũng có thể nhạy cảm.

## 24. Đánh giá re-identification risk có phương pháp

Đánh giá nên bao gồm **singling out, linkability, attribute inference và khả năng access**, có **threat assumptions/known unknowns**. Không cần tạo một rủi ro “0.0023%” thiếu phương pháp rồi coi là chứng minh pháp lý.

| Trục đánh giá | Câu hỏi |
| --- | --- |
| **Direct identifiers** | Còn name/email/account/URL/path/metadata nhận dạng không? |
| **Stable linkage** | Token/hash/record_ref có nối nhiều lần phát hành hoặc nguồn khác không? |
| **Record uniqueness** | Tỷ lệ các tổ hợp quasi-identifiers hiếm ra sao trong đúng population? |
| **Sensitive attribute concentration** | Nhóm tương đương có ít lựa chọn sensitive attribute không? |
| **Auxiliary data** | Người nhận có CRM, public records, social profiles, transaction logs? |
| **Release composition** | Các bảng/time windows/filters có tạo differencing leakage không? |
| **Access controls** | Dataset public, internal, restricted enclave hay vendor-specific? |
| **Time/revisions** | Cập nhật mới có làm linkage/reidentification dễ hơn không? |
| **Transform reversibility** | Có key/vault/oracle/backdoor/cache plaintext không? |
| **Format/multimodal** | Free text, PDF, image, audio, embedding và metadata có residual PII không? |
| **Likelihood and impact** | Nguy cơ/thiệt hại thực tế với subject và stakeholders? |
| **Evidence quality** | OBSERVED, TESTED, DECLARED, PARTIAL hay UNKNOWN? |

### Ví dụ thống kê uniqueness đúng cách diễn giải

Giả sử trong **synthetic sample 1.000 records**, có **60 rows** thuộc những tổ hợp unique theo **age_band + narrow_district + service_time_bucket**. Tỷ lệ **unique under this quasi-identifier set trong sample = 60/1.000 = 6%**. Đây **không phải xác suất tái nhận dạng toàn population**, vì còn phụ thuộc sampling, side information, khả năng gắn danh tính và nhiều attributes khác.

### Kiểm thử an toàn, có kiểm soát

Không dùng danh sách khách hàng thật hoặc dữ liệu cá nhân bị rò từ nguồn khác để biểu diễn thử nghiệm tấn công. Có thể tạo **synthetic fixtures với known identities trong test environment**, cho một evaluator đóng vai recipient, dùng only approved auxiliary test datasets, đánh giá khả năng match và false matches, lưu **aggregated risk metrics** thay vì danh tính mục tiêu.

### Định nghĩa kết quả

| Kết quả | Điều được nói |
| --- | --- |
| **High residual risk** | Release không đạt; revise transform/controls. |
| **Uncertainty material** | Chưa có căn cứ để gắn anonymous; hạn chế hoặc ngừng release. |
| **Low risk within reviewed context** | Có thể trình authority quyết định cho phạm vi cụ thể, không gọi universal zero risk. |
| **Risk changes after release** | Reassessment, limit future flows, recipient/copy response. |

## 25. Governance: ai được khẳng định một dataset đã anonymous?

Một kỹ sư ETL có thể xác nhận **pipeline đã chạy**, nhưng không tự có thẩm quyền **hạ nhãn nhạy cảm hay bỏ legal/contract obligations**. Một ML engineer có thể đo duplication/memorization, nhưng không tự xác minh lawful processing, recipient purpose hoặc deletion.

| Vai trò | Trách nhiệm |
| --- | --- |
| **Requester/business owner** | Mô tả necessity, utility và recipient. |
| **Data owner/steward** | Xác minh nguồn, subject relation, fields, data classes và sharing purpose. |
| **Privacy/legal authority** | Xem xét điều kiện xử lý, rights/contract theo scope khi cần. |
| **Security reviewer** | Threat model, key/token controls, reidentification attack surface, incident paths. |
| **Data/ML engineer** | Implement transforms và metrics, bảo vệ source/training/copies. |
| **Independent assessor** | Review risk/evidence, challenge giả định, versioned signoff. |
| **Platform/PEP owner** | Enforce approved output/access, logging, retention, downstream policy. |
| **Lifecycle owner** | Deletion, holds, copied-data manifest, restore/expiry. |

### Separation of duties

Người thiết kế script **không nên là người duy nhất** quyết định một dataset có thể public. Người xin chia sẻ không tự ký approval vượt quyền. Reviewer cần xem **method, limitations, previous releases, recipient facts và current policy**, không chỉ tin report “100% fields anonymized”.

### Không biến approval thành permission vĩnh viễn

Approval là **scope-specific, versioned và có review_due/expiration hoặc trigger-based reassessment**. Nếu **data recipient, taxonomy, purpose, transform config, sampling frame hoặc external information** thay đổi đáng kể, cần đánh giá lại. Anonymization label của một output không tự truyền sang mọi child/copy.

## 26. Release decision và trạng thái có thể kiểm chứng

Thay vì boolean **anonymous=true**, nên quản lý **decision state** giàu thông tin:

~~~text
DISCOVERED
 -> TRANSFORM_PROPOSED
 -> REVIEWING_SOURCE_AND_COPIES
 -> RISK_EVALUATION_PENDING
 -> TRANSFORMATION_TESTED
 -> INDEPENDENT_REVIEW
 -> RELEASE_APPROVED_WITH_SCOPE / RELEASE_DENIED / REVIEW_REQUIRED
 -> RELEASED_WITH_VERSIONED_EVIDENCE
 -> MONITORING
 -> REASSESSMENT_REQUIRED / SUSPENDED / CLOSED
~~~

Một dataset có thể ở trạng thái **PSEUDONYMIZED_RESTRICTED** trong khi một aggregate được **RELEASE_APPROVED_WITH_SCOPE**. Không làm mất phân biệt giữa **raw source state** và **released output state**.

### Các hard gates trước phát hành

- **Processing purpose và recipient** phải được xác minh theo authority hiện hành.
- Không có **unapproved raw PII/active secrets** trong export, logs và companion files.
- No unauthorized cross-tenant joins hoặc unreviewed stable identifiers.
- Threat model/previous releases được review; material unknowns chưa được giải quyết thì **không tự approve**.
- Kỹ thuật được mô tả đúng: **HASHED/PSEUDONYMIZED** không được giả là anonymous.
- Với DP, có **mechanism proof/implementation, contribution bounds và budget accounting** khi dùng claim DP.
- Có **data and copy lineage, TTL/review owner, incident response và actual PEP enforcement**.

### Chỉ scope approved được phát hành

Nếu assessment cho output A với sáu aggregate fields, việc thêm **time-of-day, session ID hoặc district-level breakdown** cần re-review; không kế thừa approval của A. Nếu recipient thay từ restricted internal analysts sang external vendor, phải đánh giá lại **auxiliary data và khả năng onward processing**.

## 27. Retention, deletion và dữ liệu gốc khi phát hành “anonymous”

Không nên coi transformation là thay thế cho **retention/deletion**. Có thể có:

1. **Source personal data** vẫn tồn tại trong transactional DB.
2. **Mapping vault/key material** cho pseudonymization.
3. **Temporary staging/canonicalization outputs** trong pipeline.
4. **Pseudonymous analytics records** liên kết lâu dài.
5. **Reviewed aggregates/DP outputs** đã phát hành.
6. **Logs, indexes, AI model artifacts và vendor/backups** chứa các mảnh khác nhau.

### Một yêu cầu xóa sẽ tác động khác nhau đến các lớp

| Lớp | Cần xem xét |
| --- | --- |
| **Primary source record** | Current deletion/retention/hold authority, actual action outcome. |
| **Pseudonymized record** | Subject linkage vẫn còn? Có cần delete/restrict theo nghĩa vụ áp dụng? |
| **Token vault/key** | Map deletion/revocation, cached mapping, reused keys. |
| **Temporary staging** | Job TTL, orphan cleanup, queue/DLQ, debug artifacts. |
| **Derived AI/index** | Current tenant/access restrictions, source-lineage deletion propagation. |
| **Released aggregate** | Evaluate status and obligations under actual risk/context; không mặc định mọi output phải/có thể xóa. |
| **Backups/immutable stores** | Restore guard, expiry evidence and documented limitations. |
| **Vendor/offline copies** | Recipient-specific deletion/hold/contract acknowledgement, unknown state. |

### Xóa mapping có thể chưa đủ

Nếu một token đã được liên kết với danh tính ở các bản CSV gửi đi hoặc qua auxiliary data, hủy vault mapping hiện tại **không xóa lịch sử liên kết đã phát hành**. Nếu raw data tồn tại trong backups hoặc log, token vault destruction cũng không biến những bản copy đó anonymous.

### Restore anti-resurrection

Snapshot cũ có thể chứa **raw records, old link table hoặc privacy labels bị hạ nhầm**. Trước phục vụ lại, cần so **current independent deletion/revocation/classification ledger**. Không để restore phục hồi quyền chia sẻ đã bị thu hồi hoặc data lẽ ra đã xóa.

## 28. Vendor/SaaS và external sharing: không dùng tuyên bố giả để lách review

Một external recipient có thể có **dữ liệu phụ trợ, mục đích sử dụng riêng, logging, backups, search index và subprocessors**. Việc bên gửi thay email bằng token không tự cho phép bỏ đánh giá **recipient, contract, transfer, retention, secondary use hoặc breach response**.

### Bảng câu hỏi dành cho recipient

| Nội dung | Điều cần biết |
| --- | --- |
| **Purpose** | Xử lý gì, fields tối thiểu, có được phép use for training/marketing không? |
| **Linked data** | Recipient đã nắm customer IDs, events, device/location hoặc datasets khác? |
| **Token/mapping** | Recipient có reverse lookup, deterministic token oracle, historic join keys không? |
| **Access** | Support admin, external guest, public link, API access và audit. |
| **Location** | Primary/backup/diagnostic regions, onward processors. |
| **Outputs** | AI summaries, search index, dashboards, CSV exports, model artifacts. |
| **Retention** | TTL, delete APIs, backup expiry, immutable data, restore process. |
| **Evidence** | Observed/tested/declared/unknown per target; vendor 202 không = erased. |

### Đừng dùng “chỉ gửi anonymous analytics” khi gửi row-level stable tokens

Khi row-level token được dùng để **user tracking, personalization hoặc per-customer predictions**, hành vi đó vốn phụ thuộc **liên kết qua thời gian**. Có thể vẫn được phép trong một mục đích/contract cụ thể, nhưng phải quản lý như **pseudonymous personal-data processing theo context**, không gọi báo cáo public aggregate.

### Không thể thu hồi tức thì mọi bản sao

Khi phát hiện anonymization claim sai, **dừng future export và revoke accessible links** có thể thực hiện nhanh, nhưng offline vendor files, backups và model outputs có thể còn. Ghi **OBSERVED_DELIVERED, DELETION_REQUESTED, ACKNOWLEDGED, BACKUP_PENDING, EXTERNAL_COPY_UNKNOWN** theo đúng evidence. Đừng tuyên bố xóa vật lý toàn bộ khi chưa kiểm được.

## 29. YAML: policy-as-data chống tuyên bố ẩn danh giả

Ví dụ sau là **contract minh họa**, không phải tiêu chuẩn pháp lý hoặc engine tự thực thi. Một hệ thống thực tế cần adapters tới **data catalog, purpose/recipient policy, source projector, protected comparator, DP accountant nếu có, DLP/PEP, approval ledger và copy lifecycle**.

~~~yaml
policy_ref: anti_false_anonymization_demo
policy_version: 7
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Anti-pattern
topic: Dùng anonymization giả
objective:
  - minimize_data_before_transform
  - prevent_unverified_anonymity_claims
  - preserve_policy_for_linkable_data
  - protect_all_source_and_derived_copies
default_unverified_classification: PSEUDONYMOUS_OR_PERSONAL_DATA
hard_controls:
  do_not_auto_declassify_after_hashing: true
  do_not_auto_declassify_after_encryption: true
  do_not_auto_declassify_after_ui_masking: true
  do_not_auto_declassify_after_synthetic_generation: true
  require_current_processing_purpose: true
  require_tenant_and_recipient_authorization: true
  no_export_of_raw_sensitive_values_to_general_logs: true
  no_public_release_with_material_unknown_reidentification_risk: true
scope:
  source_asset_ref: approved_customer_events
  source_snapshot_ref: protected_source_snapshot_v4
  target_output_ref: minimized_monthly_report
  approved_purpose_ref: monthly_service_quality_analytics
  intended_recipient_class: APPROVED_INTERNAL_ANALYTICS
  approved_output_granularity: AGGREGATED_REPORT
  data_owner_ref: customer_data_owner
  material_changes_require_review: true
inventory:
  inspect_direct_identifiers: true
  inspect_quasi_identifiers_and_rare_combinations: true
  inspect_nested_text_and_hidden_metadata: true
  inspect_file_pdf_image_audio_and_document_versions: true
  inspect_logs_queues_indexes_ai_artifacts_and_backups: true
  include_earlier_releases_and_auxiliary_data: true
transformation:
  version: report_aggregation_v4
  prefer_source_side_projection: true
  drop_unnecessary_raw_contact_and_free_text: true
  no_stable_subject_token_in_approved_public_output: true
  avoid_excessive_geo_and_time_precision: true
  suppress_small_groups_when_required: true
  suppression_alone_is_not_anonymity_proof: true
  permitted_methods:
    - MINIMIZATION
    - REDACTION_WITH_VERIFICATION
    - GENERALIZATION
    - AGGREGATION
    - REVIEWED_DIFFERENTIAL_PRIVACY_IF_CONFIGURED
  record_transform_provenance_and_parameters: true
pseudonymization:
  plain_hash_of_low_entropy_identity_is_not_anonymous: true
  protect_token_vault_and_key_oracles: true
  require_purpose_scoped_hmac_if_used: true
  keep_pseudonymous_data_under_appropriate_controls: true
  never_publish_mapping_key_or_table: true
review:
  review_dimensions:
    - SINGLING_OUT
    - LINKABILITY
    - ATTRIBUTE_INFERENCE
    - AUXILIARY_INFORMATION
    - MULTIPLE_RELEASE_COMPOSITION
    - PREVIOUS_RECIPIENT_ACCESS
    - FORMAT_AND_METADATA_LEAKAGE
    - RESIDUAL_SENSITIVITY
  require_independent_assessment_for_external_release: true
  require_documented_risk_utility_tradeoff: true
  low_sample_or_unknown_coverage_state: INSUFFICIENT_EVIDENCE
  record_reviewed_context_and_assumptions: true
differential_privacy:
  claiming_dp_requires_reviewed_mechanism: true
  require_defined_protected_unit_and_adjacency: true
  require_contribution_bounds_and_sensitivity: true
  require_epsilon_delta_budget_accounting: true
  prohibit_unreviewed_noise_as_dp_claim: true
synthetic_data:
  require_provenance: true
  check_memorization_and_near_duplicate_risk: true
  verify_external_routing_disabled_in_test: true
  no_real_customer_dump_in_dev_by_default: true
decision:
  states:
    - DISCOVERED
    - TRANSFORMATION_PENDING
    - RISK_EVALUATION_PENDING
    - REVIEW_REQUIRED
    - PSEUDONYMIZED_RESTRICTED
    - RELEASE_APPROVED_WITH_SCOPE
    - RELEASE_DENIED
    - RELEASED_MONITORED
    - REASSESSMENT_REQUIRED
    - SUSPENDED
  require_versioned_approval_and_release_scope: true
  approval_does_not_change_source_data_classification: true
  recheck_when_fields_recipient_or_use_case_change: true
evidence:
  no_raw_pii_or_secrets_in_general_dashboard: true
  store_safe_assessment_and_release_refs: true
  use_protected_case_workbench_when_raw_review_needed: true
  record_observed_tested_declared_partial_unknown: true
  audit_reviewer_and_evidence_access: true
lifecycle:
  register_source_mapping_vault_staging_and_release_copies: true
  propagate_current_deletion_and_access_restrictions: true
  reconcile_vendor_offline_backup_and_ai_outputs: true
  do_not_assume_key_deletion_clears_all_plaintext_copies: true
  restore_old_snapshots_only_after_current_policy_recheck: true
alerts:
  - NEW_STABLE_JOIN_KEY_IN_OUTPUT
  - UNKNOWN_OR_UNSUPPORTED_SENSITIVE_CONTENT
  - TRANSFORM_VERSION_OR_SCOPE_CHANGED
  - SMALL_GROUP_OR_OVERLAPPING_QUERY_EXPOSURE
  - UNAPPROVED_RECIPIENT_OR_PUBLIC_LINK
  - REIDENTIFICATION_RISK_REPORTED
  - RELEASE_WITHOUT_CURRENT_REVIEW
owners:
  privacy_ref: privacy_governance_owner
  security_ref: data_security_owner
  analytics_ref: approved_analytics_owner
  lifecycle_ref: data_retention_owner
~~~

### Chỉ nêu quy tắc không đồng nghĩa đã enforce

Các trường **require_...** là chính sách khai báo. Nếu SQL vẫn trả row-level stable tokens tới vendor, hoặc Spring API cho download raw events, YAML không tự chặn. Mỗi rule cần **owner, implementation reference, negative test, actual PEP/recipient state và evidence**.

### Tùy loại release phải có schema riêng

Nhãn **AGGREGATED_REPORT** ở ví dụ không có nghĩa mọi tổng hợp được phát hành public. Nếu output là **interactive dashboard, model weights, vector index, synthetic dataset hoặc pseudonymous rows**, cần cấu hình **threat model, release queries, access boundaries, composition controls và assessment** theo đúng loại dữ liệu.

## 30. JSON: assessment, kết luận có điều kiện và finding

### 30.1. Đánh giá một output chứa stable token

~~~json
{
  "schema": "AnonymizationAssessment:v3",
  "assessment_ref": "anon-assess-demo-042",
  "source_asset_ref": "customer-events-demo-v4",
  "output_asset_ref": "customer-event-export-demo-v7",
  "transformation_ref": "hash-based-export-demo-v3",
  "recipient_ref": "approved-analytics-demo",
  "purpose_ref": "monthly-service-analysis",
  "source_label": "Confidential",
  "claimed_result": "ANONYMIZED",
  "assessed_result": "PSEUDONYMIZED_LINKABLE",
  "assessment_state": "RELEASE_DENIED_PENDING_REDESIGN",
  "method_features": {
    "removed_raw_email": true,
    "plain_deterministic_email_hash_present": true,
    "stable_event_linkage_present": true,
    "fine_grained_timestamps_present": true,
    "token_vault_present": false,
    "previous_release_composition_reviewed": false
  },
  "risk_dimensions": {
    "singling_out": "POTENTIAL",
    "linkability": "CONFIRMED_BY_DESIGN",
    "attribute_inference": "REVIEW_REQUIRED",
    "auxiliary_data": "UNKNOWN",
    "residual_reidentification_risk": "MATERIAL_UNCERTAINTY"
  },
  "evidence_refs": [
    "protected-schema-review-demo",
    "protected-synthetic-linkage-test-demo"
  ],
  "raw_identity_values_in_report": false,
  "approved_alternative": "SOURCE_SIDE_AGGREGATE_WITH_CONTEXT_REVIEW",
  "reviewer_ref": "independent-privacy-reviewer",
  "review_due": "2026-12-15T00:00:00Z",
  "limitations": [
    "recipient_auxiliary_data_not_fully_known",
    "historical_public_release_links_not_reconciled"
  ]
}
~~~

JSON cho thấy **claimed_result khác assessed_result**, đây là thông tin phải giữ. Một dataset hash-based vẫn có thể được xử lý nội bộ với phù hợp authority/controls; quyết định **RELEASE_DENIED_PENDING_REDESIGN** ở ví dụ chỉ áp cho **release cụ thể**, không kết luận mọi dùng HMAC/token đều bị cấm.

### 30.2. Release-scoped approval có giới hạn

~~~json
{
  "schema": "AnonymizedOutputReleaseDecision:v2",
  "release_ref": "safe-aggregate-demo-v5",
  "source_asset_ref": "customer-events-demo-v4",
  "output_asset_ref": "approved-monthly-aggregate-demo-v5",
  "transform_version": "aggregate-v5",
  "assessment_ref": "reviewed-assessment-demo-v5",
  "recipient_class": "RESTRICTED_INTERNAL_ANALYSTS",
  "purpose_ref": "service-quality-report",
  "approved_schema_ref": "monthly-aggregate-fields-v3",
  "decision": "RELEASE_APPROVED_WITH_SCOPE",
  "anonymity_scope_statement": "LOW_RESIDUAL_RISK_FOR_REVIEWED_INTERNAL_RELEASE",
  "never_infer_source_anonymity": true,
  "non_waived_controls": [
    "tenant_access_policy",
    "audited_release",
    "output_query_suppression_rules",
    "copy_retention"
  ],
  "valid_from": "2026-11-30T00:00:00Z",
  "review_due": "2027-02-01T00:00:00Z",
  "signed_reviewer_evidence_ref": "protected-review-demo-v5",
  "remaining_unknowns": [
    "independent_public_download_not_reviewed"
  ],
  "actual_public_release_allowed": false
}
~~~

**LOW_RESIDUAL_RISK_FOR_REVIEWED_INTERNAL_RELEASE** là diễn giải trong bối cảnh minh họa, không phải một classification tier hay giấy chứng nhận pháp lý tự động. Một quyết định restricted internal release **không tự cho phép publish dataset ra internet**.

### 30.3. Finding không chứa raw PII

~~~json
{
  "schema": "FalseAnonymizationFinding:v2",
  "finding_ref": "anon-finding-demo-009",
  "asset_ref": "support-analytics-export-demo-v2",
  "finding_type": "CROSS_RELEASE_LINKABILITY",
  "affected_field_categories": [
    "STABLE_SUBJECT_TOKEN",
    "PRECISE_EVENT_TIME",
    "LOCATION_BAND"
  ],
  "observed_fact": "SYNTHETIC_COHORT_LINKAGE_TEST_SUCCEEDED",
  "actual_person_reidentified": "NOT_TESTED",
  "impact": "POTENTIAL_INFERENCE_OR_UNAUTHORIZED_LINKAGE",
  "recipient_state": "EXTERNAL_COPY_UNCERTAIN",
  "finding_state": "CONTAINMENT_REVIEW_REQUIRED",
  "severity": "HIGH_REVIEW_REQUIRED",
  "owner_ref": "data_privacy_owner",
  "evidence_ref": "protected-test-summary-demo-009",
  "raw_customer_record_included": false
}
~~~

Không ghi cụ thể identity hoặc sensitive value đã match trong general risk report. Nếu cần forensic evidence, dùng **protected case reference** và audit các lần truy cập. **Test synthetic linkage succeeded** không phải bằng chứng một người thật đã bị xác định; tách **threat plausibility** và **actual observed harm**.

## 31. PostgreSQL: governance registry cho dữ liệu được tuyên bố ẩn danh

Một schema quản trị hữu ích phải tách **source asset, transformation, assessment, release decision, recipients/copies và findings**. Các bảng dưới sử dụng PostgreSQL minh họa; không phải migration production đầy đủ. Cần triển khai **tenant-aware IAM/RLS, trusted asset ingestion, audit integrity, retention, schema migrations, concurrency và external enforcement**.

~~~sql
CREATE SCHEMA IF NOT EXISTS privacy_assurance;

CREATE TABLE privacy_assurance.dataset_assets (
    asset_ref VARCHAR(160) PRIMARY KEY,
    source_asset_ref VARCHAR(160),
    owner_ref VARCHAR(120) NOT NULL,
    tenant_scope_ref VARCHAR(120) NOT NULL,
    purpose_ref VARCHAR(160) NOT NULL,
    data_classification_ref VARCHAR(80) NOT NULL,
    processing_state VARCHAR(60) NOT NULL,
    snapshot_ref VARCHAR(160) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    CHECK (processing_state IN (
      'RAW_PROTECTED', 'MASKED', 'PSEUDONYMIZED',
      'AGGREGATED', 'SYNTHETIC_UNVERIFIED',
      'OUTPUT_REVIEW_REQUIRED', 'RELEASE_SCOPED'
    ))
);

CREATE TABLE privacy_assurance.transform_runs (
    transform_ref VARCHAR(160) PRIMARY KEY,
    source_asset_ref VARCHAR(160) NOT NULL
      REFERENCES privacy_assurance.dataset_assets(asset_ref),
    output_asset_ref VARCHAR(160) NOT NULL
      REFERENCES privacy_assurance.dataset_assets(asset_ref),
    transform_contract_version VARCHAR(80) NOT NULL,
    method_type VARCHAR(80) NOT NULL,
    execution_state VARCHAR(60) NOT NULL,
    protected_evidence_ref VARCHAR(160),
    executed_at TIMESTAMPTZ NOT NULL,
    CHECK (execution_state IN (
      'PLANNED', 'RUNNING', 'COMPLETED', 'FAILED',
      'EVIDENCE_INCOMPLETE'
    ))
);

CREATE TABLE privacy_assurance.release_assessments (
    assessment_ref VARCHAR(160) PRIMARY KEY,
    output_asset_ref VARCHAR(160) NOT NULL
      REFERENCES privacy_assurance.dataset_assets(asset_ref),
    transform_ref VARCHAR(160) NOT NULL
      REFERENCES privacy_assurance.transform_runs(transform_ref),
    threat_model_version VARCHAR(80) NOT NULL,
    population_snapshot_ref VARCHAR(160) NOT NULL,
    recipient_class VARCHAR(80) NOT NULL,
    risk_state VARCHAR(60) NOT NULL,
    reviewer_ref VARCHAR(120) NOT NULL,
    independent_review_evidence_ref VARCHAR(160),
    limitations_evidence_ref VARCHAR(160),
    assessed_at TIMESTAMPTZ NOT NULL,
    review_due_at TIMESTAMPTZ,
    CHECK (risk_state IN (
      'NOT_EVALUATED', 'PSEUDONYMIZED_LINKABLE',
      'MATERIAL_REIDENTIFICATION_RISK',
      'INSUFFICIENT_EVIDENCE',
      'LOW_RESIDUAL_RISK_IN_REVIEWED_CONTEXT',
      'REASSESSMENT_REQUIRED'
    ))
);

CREATE TABLE privacy_assurance.release_decisions (
    release_ref VARCHAR(160) PRIMARY KEY,
    assessment_ref VARCHAR(160) NOT NULL
      REFERENCES privacy_assurance.release_assessments(assessment_ref),
    decision_version BIGINT NOT NULL,
    decision_scope_ref VARCHAR(160) NOT NULL,
    recipient_ref VARCHAR(160) NOT NULL,
    purpose_ref VARCHAR(160) NOT NULL,
    decision_state VARCHAR(60) NOT NULL,
    approver_ref VARCHAR(120) NOT NULL,
    approved_at TIMESTAMPTZ,
    effective_until TIMESTAMPTZ,
    CHECK (decision_state IN (
      'REQUESTED', 'REVIEW_REQUIRED', 'APPROVED_SCOPED',
      'DENIED', 'SUSPENDED', 'RELEASED', 'EXPIRED'
    ))
);

CREATE TABLE privacy_assurance.release_copies (
    release_ref VARCHAR(160) NOT NULL
      REFERENCES privacy_assurance.release_decisions(release_ref),
    copy_target_ref VARCHAR(160) NOT NULL,
    owner_ref VARCHAR(120) NOT NULL,
    retention_rule_ref VARCHAR(160),
    copy_state VARCHAR(80) NOT NULL,
    evidence_state VARCHAR(40) NOT NULL,
    evidence_ref VARCHAR(160),
    review_due_at TIMESTAMPTZ,
    PRIMARY KEY (release_ref, copy_target_ref),
    CHECK (evidence_state IN (
      'OBSERVED', 'TESTED', 'DECLARED', 'PARTIAL', 'UNKNOWN'
    ))
);

CREATE TABLE privacy_assurance.risk_findings (
    finding_ref VARCHAR(160) PRIMARY KEY,
    assessment_ref VARCHAR(160) NOT NULL
      REFERENCES privacy_assurance.release_assessments(assessment_ref),
    finding_category VARCHAR(100) NOT NULL,
    safe_description_ref VARCHAR(160) NOT NULL,
    severity VARCHAR(60) NOT NULL,
    status VARCHAR(60) NOT NULL,
    owner_ref VARCHAR(120) NOT NULL,
    protected_evidence_ref VARCHAR(160),
    review_due_at TIMESTAMPTZ
);
~~~

### Bảng này không chứa kho identifiers

Không tạo các cột **customer_email, raw_phone, original_subject_id, matched_person_name, token_key** trong general governance registry. Các asset/recipient/case references vẫn có thể linkable và cần **purpose/role/case-based access**, vì thế “không lưu email” không đủ để gọi registry anonymous.

### Nhãn metadata không được tự tin tuyệt đối

Trường **LOW_RESIDUAL_RISK_IN_REVIEWED_CONTEXT** chỉ là kết quả assessment có **scope, evidence, reviewer và review_due**; không tự hạ policy label của source, không cấp quyền public link và không thay thế pháp lý theo vùng/lĩnh vực. Hệ phải chống **assessment trạng thái cũ** được gán cho output version mới.

### Bản phát hành và source phải giữ lineage

Khi một output đã gửi tới recipient A, không nên sửa field transform_ref trong lịch sử release để “làm đúng” retroactively. Sử dụng **immutable version/revision, new assessment for material change** và preserved safe audit trail. Nếu source bị delete, xem **copy disposition** và current obligations riêng.

## 32. PostgreSQL: kiểm tra kỹ thuật trên synthetic cohort mà không lộ danh tính

SQL có thể giúp **phát hiện dấu hiệu rủi ro**, nhưng không chứng minh ẩn danh. Ví dụ test với **synthetic fixture**:

~~~sql
CREATE TABLE privacy_assurance.synthetic_quasi_id_fixture (
    fixture_ref VARCHAR(80) PRIMARY KEY,
    age_band VARCHAR(20) NOT NULL,
    region_band VARCHAR(40) NOT NULL,
    event_time_bucket VARCHAR(40) NOT NULL,
    sensitive_category_demo VARCHAR(40) NOT NULL
);

INSERT INTO privacy_assurance.synthetic_quasi_id_fixture (
    fixture_ref, age_band, region_band,
    event_time_bucket, sensitive_category_demo
) VALUES
    ('demo-a1', '20-29', 'region-X', 'morning', 'category-A'),
    ('demo-a2', '20-29', 'region-X', 'morning', 'category-B'),
    ('demo-a3', '20-29', 'region-X', 'morning', 'category-A'),
    ('demo-b1', '30-39', 'region-Y', 'evening', 'category-C'),
    ('demo-c1', '40-49', 'region-Z', 'noon', 'category-A');
~~~

### 32.1. Kích thước equivalence classes

~~~sql
SELECT age_band, region_band, event_time_bucket,
       COUNT(*) AS group_size
FROM privacy_assurance.synthetic_quasi_id_fixture
GROUP BY age_band, region_band, event_time_bucket
ORDER BY group_size ASC;
~~~

Với dữ liệu fixture này, các nhóm size **3, 1, 1**, cho thấy hai combinations unique theo các quasi-identifiers đã chọn. **Những dòng SQL này chỉ chạy trên synthetic data để minh họa logic**, không dùng để công khai danh sách rare groups từ dữ liệu khách hàng.

### 32.2. Tổng hợp số lượng synthetic unique rows

~~~sql
WITH groups AS (
    SELECT age_band, region_band, event_time_bucket,
           COUNT(*) AS group_size
    FROM privacy_assurance.synthetic_quasi_id_fixture
    GROUP BY age_band, region_band, event_time_bucket
)
SELECT
    SUM(group_size) AS total_fixture_rows,
    SUM(group_size) FILTER (
        WHERE group_size = 1
    ) AS rows_in_unique_groups,
    MIN(group_size) AS smallest_group_size
FROM groups;
~~~

Với fixture nêu trên, **total_fixture_rows=5**, **rows_in_unique_groups=2** và **smallest_group_size=1**. Đây **không** là kết luận xác suất xác định danh tính ngoài đời, và **k=3** không phù hợp vì còn hai nhóm chỉ một record.

### 32.3. Homogeneity trong synthetic group

~~~sql
SELECT
    age_band, region_band, event_time_bucket,
    COUNT(*) AS group_size,
    COUNT(DISTINCT sensitive_category_demo)
       AS distinct_sensitive_categories
FROM privacy_assurance.synthetic_quasi_id_fixture
GROUP BY age_band, region_band, event_time_bucket;
~~~

Đếm distinct categories là **tín hiệu đơn giản**, không tự tính đủ **l-diversity** theo mọi định nghĩa hoặc **t-closeness**, vì cần xem **phân bố, semantic similarity và population reference**. Trong production, không phát hành raw rare-group summaries tới dashboard không có quyền.

### 32.4. Tìm releases có scope chưa được thẩm định đầy đủ

~~~sql
SELECT
    d.release_ref, d.decision_state, a.risk_state,
    a.recipient_class, a.review_due_at
FROM privacy_assurance.release_decisions AS d
JOIN privacy_assurance.release_assessments AS a
  ON a.assessment_ref = d.assessment_ref
WHERE d.decision_state IN (
    'APPROVED_SCOPED', 'RELEASED'
  )
  AND (
       a.risk_state <> 'LOW_RESIDUAL_RISK_IN_REVIEWED_CONTEXT'
       OR a.review_due_at IS NULL
       OR a.review_due_at <= :trusted_now
  );
~~~

Đây là **reconciliation candidates**, không phải một danh sách đầy đủ mọi release trái phép. Cần kiểm **immutable assessment-to-output binding, actual PEP sharing permissions, recipients, legal authority và transformed output version**; DB state một mình không chứng minh release hợp lệ.

### 32.5. Kiểm trạng thái bản sao còn UNKNOWN

~~~sql
SELECT
    release_ref,
    copy_target_ref,
    copy_state,
    evidence_state,
    owner_ref,
    review_due_at
FROM privacy_assurance.release_copies
WHERE evidence_state IN ('PARTIAL', 'UNKNOWN')
ORDER BY review_due_at NULLS FIRST;
~~~

Một record UNKNOWN phải có **owner và bước kiểm chứng kế tiếp**. Không tính “số bản sao đã xóa = tổng số entries không có lỗi”, vì collector có thể chưa biết những destinations ngoài inventory.

## 33. Java/Spring Boot: chặn release dựa trên tuyên bố anonymous chưa được thẩm định

Trong Spring Boot, ứng dụng nên xem **anonymization assessment** là bằng chứng **để đưa vào quyết định**, không phải là **quyền tự động**. Một service chỉ nhận **trusted release request ref**, lấy purpose, recipient, data product và assessment từ registry. Không cho client truyền boolean “isAnonymous” để bỏ qua authorization.

### DTO có ngữ nghĩa tách bạch

~~~java
package com.example.privacyassurance;

public enum DataProtectionState {
    RAW_PROTECTED,
    MASKED,
    PSEUDONYMIZED_LINKABLE,
    AGGREGATED_REVIEW_REQUIRED,
    SYNTHETIC_UNVERIFIED,
    LOW_RESIDUAL_RISK_IN_REVIEWED_CONTEXT,
    REASSESSMENT_REQUIRED
}

public record SafeReleaseAssessmentSummary(
    String assessmentRef,
    String outputAssetRef,
    String outputSnapshotRef,
    String transformVersion,
    String approvedPurposeRef,
    String recipientScopeRef,
    DataProtectionState assessedState,
    String threatModelVersion,
    boolean independentReviewValid,
    boolean materialUnknownsResolved,
    String protectedEvidenceRef
) {}

public record AuthorizedReleaseReceipt(
    String releaseRef,
    String safeOutputRef,
    String approvedRecipientRef,
    String auditReceiptRef
) {}
~~~

### Kiến trúc service

~~~java
package com.example.privacyassurance;

import org.springframework.stereotype.Service;

@Service
public class DataReleaseAssuranceService {

    private final TrustedReleaseRequestRegistry requests;
    private final CurrentPurposeAndRecipientPolicy mandatoryPolicy;
    private final IndependentAnonymizationAssessmentRegistry assessments;
    private final DataProductSchemaAndCopyVerifier dataProducts;
    private final ProtectedReleaseAuditWriter audit;
    private final ApprovedScopedReleaseExecutor executor;

    public DataReleaseAssuranceService(
        TrustedReleaseRequestRegistry requests,
        CurrentPurposeAndRecipientPolicy mandatoryPolicy,
        IndependentAnonymizationAssessmentRegistry assessments,
        DataProductSchemaAndCopyVerifier dataProducts,
        ProtectedReleaseAuditWriter audit,
        ApprovedScopedReleaseExecutor executor
    ) {
        this.requests = requests;
        this.mandatoryPolicy = mandatoryPolicy;
        this.assessments = assessments;
        this.dataProducts = dataProducts;
        this.audit = audit;
        this.executor = executor;
    }

    public AuthorizedReleaseReceipt releaseReviewedOutput(
        TrustedAuthenticatedActor actor,
        String approvedReleaseRequestRef
    ) {
        VerifiedReleaseContext context =
            requests.requireCurrentAuthorizedRequest(
                actor, approvedReleaseRequestRef
            );

        // Mandatory processing and recipient rights are never replaced
        // by a de-identification claim.
        mandatoryPolicy.requireAllowedCurrentProcessing(
            actor, context
        );

        SafeReleaseAssessmentSummary summary =
            assessments.requireVersionBoundIndependentReview(
                context
            );

        if (!summary.independentReviewValid()
            || !summary.materialUnknownsResolved()
            || summary.assessedState() ==
                 DataProtectionState.REASSESSMENT_REQUIRED) {
            audit.recordSafeDeniedAttempt(
                context, "ASSESSMENT_NOT_CURRENT"
            );
            throw new UnverifiedPrivacyReleaseException();
        }

        // A scoped low-risk assessment is still not a global grant.
        mandatoryPolicy.requireExactApprovedReleaseScope(
            actor, context, summary
        );
        dataProducts.requireOutputMatchesReviewedSchemaAndCopies(
            context, summary
        );

        AuthorizedReleaseReceipt receipt =
            executor.executeScopedVersionedRelease(
                context, summary
            );

        audit.recordSafeReleaseReceipt(context, receipt);
        return receipt;
    }
}
~~~

### Giới hạn rõ ràng của code

Đây là **abstraction giáo dục, không biên dịch độc lập**: các lớp **TrustedReleaseRequestRegistry, CurrentPurposeAndRecipientPolicy, IndependentAnonymizationAssessmentRegistry, DataProductSchemaAndCopyVerifier, ProtectedReleaseAuditWriter, ApprovedScopedReleaseExecutor, VerifiedReleaseContext và UnverifiedPrivacyReleaseException** cần implementation. Production cần **Spring Security, trusted tenant/recipient scope, object and field-level access, immutable output/version binding, transaction/outbox, idempotency, audit durability, data leakage tests, backup/vendor copy reconciliation**.

### Vì sao không auto-approve khi assessed state thấp rủi ro?

Một đánh giá **LOW_RESIDUAL_RISK_IN_REVIEWED_CONTEXT** có thể cho phép một đường phát hành đã được duyệt, nhưng vẫn cần kiểm **actor, current purpose, recipient, output schema, transform version, source policy, legal/contract gates và actual release channel**. Nếu data product bị đổi từ aggregate sang row-level tokens, assessment cũ **không đủ**.

### Không coi application exception là proof không leak

Nếu release executor đã gửi data nhưng audit write thất bại, việc throw exception sau đó không thu hồi data. Thiết kế **pre-release audit durability/transactional outbox, idempotent release reference, reconcile observed delivery** theo risk và các hạn chế phân tán. Với provider bên ngoài, **HTTP 202** không chứng minh recipient đã xóa content sau expiry.

## 34. Java: phân loại đúng tên kỹ thuật trong pipeline

Một API có thể trả **DataProtectionState** phản ánh kỹ thuật sử dụng; nó không nên tự kết luận **ANONYMIZED** chỉ nhờ hash. Ví dụ rule chặn claim quá mức:

~~~java
package com.example.privacyassurance;

public final class TransformationClaimGuard {

    private TransformationClaimGuard() {}

    public static DataProtectionState preliminaryState(
        boolean stillHasStableSubjectToken,
        boolean usesPlainHashOfContactIdentifier,
        boolean usesUiMaskOnly,
        boolean syntheticNotEvaluated
    ) {
        if (usesPlainHashOfContactIdentifier
                || stillHasStableSubjectToken) {
            return DataProtectionState.PSEUDONYMIZED_LINKABLE;
        }
        if (usesUiMaskOnly) {
            return DataProtectionState.MASKED;
        }
        if (syntheticNotEvaluated) {
            return DataProtectionState.SYNTHETIC_UNVERIFIED;
        }
        // Absence of these signals is not proof of anonymity.
        return DataProtectionState.REASSESSMENT_REQUIRED;
    }
}
~~~

### Rule là guard, không phải chuyên gia ẩn danh

Rule này không có **quasi-identifier analysis, recipient auxiliary info, field-level purpose, hidden content scanning, DP verification, release composition, key management hoặc retention**; do đó **REASSESSMENT_REQUIRED** là kết quả an toàn khi chưa có bằng chứng. Không thêm nhánh **else return Public** chỉ vì không tìm thấy email/phone.

### Không dùng hash của identifier làm request id

Một hệ đặt safe release event ID là hash(email) có thể vô tình biến **audit logs thành mapping oracle**. Nên dùng **opaque random event_ref** không lộ/derivable từ PII, kèm **protected join references** trong hệ quyền, và giới hạn access. Opaque vẫn có thể linkable nếu join qua hệ khác, nên không tự coi nó anonymous.

## 35. Metrics và dashboard: theo dõi giả ẩn danh, không tạo KPI ảo

KPI nên đo **độ bao phủ kiểm kê, số release có rủi ro liên kết, số từ chối do thiếu bằng chứng, quyền chia sẻ, tồn đọng copy và mức độ xử lý**, không chỉ **% fields hashed**.

| Metric | Định nghĩa/mẫu số | Cần lưu ý |
| --- | --- | --- |
| **Assessed release coverage** | Outputs có assessment current / outputs requiring assessment. | Unknown inventory không tự là 0 outputs. |
| **Pseudonymous mislabel count** | Output được gọi anonymous nhưng đánh giá còn linkable. | Tách discovered và verified scope. |
| **Stable identifier exposure** | Reviewed releases có stable join key không được phép. | Không log giá trị token cụ thể. |
| **Rare group exposure** | Groups dưới threshold trên reviewed output. | Ngưỡng policy không phải chứng minh anonymity. |
| **Quasi-identifier uniqueness** | Unique rows trong chosen QI set / inspected sample rows. | Không phải reidentification success probability. |
| **Assessment uncertainty** | Requests với material unknowns / reviewed requests. | Unknown không phải auto low risk. |
| **Recipient composition review** | External releases đã review prior/auxiliary data / in-scope external releases. | Data nguồn ngoài luôn có blind spots. |
| **DP accounting completeness** | DP releases có mechanism/budget evidence / DP-claimed releases. | Không đo bằng noise count. |
| **Synthetic overlap alerts** | Reviewed generator outputs có suspicious near duplicates. | Không suy real-person exposure nếu chỉ synthetic tests. |
| **Raw PII artifact findings** | Logs/stages/exports phát hiện raw sensitive values. | Cần source/copy triage và containment. |
| **Mislabel remediation age** | Time from verified issue to verified fix. | Hệ có prior copies chưa xử lý riêng. |
| **Per-copy closure evidence** | Copy targets có disposition reviewed / known required targets. | Unknown undiscovered copies không thể suy zero. |

### Một dashboard có ích

Các nhóm hiển thị: **dataset and transform version; original vs assessed protection state; recipient and release scope; QI/multimodal coverage; known prior releases; small-group and stable-token risk; DP/synthetic assessment status; copy inventory and deletion; owner/review_due; unresolved high-risk findings**.

### Privacy-preserving dashboard

Ngay cả metadata về **ai bị đưa vào nhóm hiếm hoặc ai xin reveal** cũng nhạy cảm. General dashboard chỉ hiển thị **aggregated safe counts/labels**, hạn drilldown bằng case-scoped access, audit và small-cell considerations. Không công khai bản ghi synthetic giống real hoặc những sample values để “chứng minh” risk.

### Phát hiện KPI gaming

Một đội có thể báo **100% trực tiếp identifiers đã xóa** trong khi **100% events còn stable hash**. Một đội khác có thể loại rare samples khỏi risk tests khiến score đẹp hơn. Cần theo dõi **source population, sampling method, unknown/unsupported, versions, query release history và linkability tests**, không chỉ số trường đã biến đổi.

## 36. Incident runbook: phát hiện “anonymous” giả sau khi dữ liệu đã phát hành

Giả sử một audit nhận thấy data lake export được đánh dấu Public vì đã SHA-256 email, nhưng có thể liên kết qua account activity với CRM. Đây là **confirmed false anonymization claim** hoặc **risk finding**; việc có hay chưa có **actual unauthorized identification/disclosure** phải được điều tra bằng bằng chứng. Không tự gắn nhãn “confirmed breach” khi chỉ có theoretical attack path, nhưng cũng không tiếp tục phân phối như không có chuyện gì.

### Phase 1: xác minh và containment

1. **Chốt artifact version:** source snapshot, transform code, configuration, output schemas, past/current release IDs.
2. **Xác minh quan sát:** có stable token/hash, precise timestamps, quasi-identifiers hoặc residual raw content thật không?
3. **Kiểm quyền/cửa ra:** user groups, public links, APIs, BI exports, vendor accounts, notebooks, AI ingestion, dashboards.
4. **Dừng hoặc thu hẹp release mới** khi rủi ro đáng kể; không tiếp tục phụ thuộc claim chưa thẩm định.
5. **Tắt arbitrary detokenization/matching oracle** nếu không có authority, rotate/revoke exposed credentials phù hợp.
6. **Giữ protected evidence đủ dùng** nhưng không copy toàn dataset vào incident ticket/general chat.
7. **Xác định data owner, privacy/security/incident authority**, đánh giá nghĩa vụ báo cáo/khắc phục theo bối cảnh.

### Phase 2: điều tra ảnh hưởng

8. Lập **copy/recipient graph**: source, stage, logs, exported CSV, vendor/BI/AI/search, backups, developer/test.
9. Kiểm các **auxiliary datasets mà recipient có thể có**, bao gồm past releases có stable join keys.
10. Phân biệt **observed recipient access/download**, **possible linkability**, **synthetic test result** và **unknown telemetry**.
11. Kiểm khả năng **subject identification, attribute inference, tenant/linkage**, không thu thập thêm real PII ngoài approved workbench.
12. Xác định **current purpose, contractual permissions, retention/hold, deletion obligations**, tránh áp một chính sách xóa blanket.
13. Kiểm **traces, logs, model outputs, prompt caches, embeddings, screenshots và diagnostic copies**.

### Phase 3: remediation

14. **Sửa mô hình dữ liệu và release:** bỏ token ổn định nếu không cần, giảm time/location precision, dùng aggregate/source-side projection, hoặc DP đúng cơ chế.
15. **Reassess theo context**, có independent review và approved recipient-specific release version.
16. **Sửa label/permission:** khôi phục mức bảo vệ phù hợp của source và pseudonymous outputs, enforce DLP/field access/egress.
17. **Thu hồi links/keys/tokens khi khả thi**, gửi yêu cầu scoped deletion/restriction cho recipients; theo dõi accept vs verified outcomes.
18. **Dọn staging/log/CI/temporary copies** có raw values; áp current retention/hold authority.
19. **Kiểm downstream search/AI model/index và backups**, đối soát restore anti-resurrection.
20. **Bổ sung regression:** test stable linkage, small groups, multi-release composition, wrong recipient, no raw telemetry.

### Phase 4: kết luận với bằng chứng

21. Ghi **what was claimed, what was verified, which releases/recipients, actual/potential/unknown impacts, methods/versions, containment, pending copies**.
22. Quyết định xem có incident/reporting obligations theo authority và facts hay không; không dùng risk score thay legal review.
23. Gán **owner, deadline, residual risk, evidence grade**, xác minh fix độc lập.
24. Reopen nếu phát hiện new auxiliary source, new recipient, unexpected model leakage hoặc backup restore.

### Các câu tuyên bố cần tránh

Không nói **“Không ai có thể tái nhận dạng”** khi chưa có khả năng quan sát mọi actor/source; **“Tất cả copies đã xóa”** khi mới có vendor acceptance; **“Đã anonymous nên DSAR không áp dụng”** nếu mapping/source vẫn tồn tại và quyền vẫn có hiệu lực theo policy; **“Đã có risk test nên không có incident”** khi có observed unauthorized sharing.

### Mẫu kết luận hẹp và trung thực

> “Bản phát hành v3 có stable hash và time/location quasi-identifiers, vì vậy không đủ cơ sở gọi là anonymous cho recipient scope đang xét. Đã tạm ngừng releases mới, hạn access, xác minh các recipient đã nhận và mở điều tra rủi ro liên kết. Những bản sao vendor/backup chưa có bằng chứng đầy đủ được ghi PARTIAL/UNKNOWN; chưa suy ra có hay không actual re-identification khi không có evidence.”

## 37. Ma trận kiểm thử chống anonymization giả

Dùng **synthetic records và approved test cohorts**. Các kịch bản liên quan đến auxiliary data cần **test-only mapping có known identities**, không truy tìm người thật. “Pass” là **đúng policy outcome**, không phải một script chạy xong.

| Nhóm | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **Direct identifier drop** | Remove email và name, giữ exact DOB+postcode. | Risk assessment required; không tự anonymous. |
| **Stable hash** | SHA-256 deterministic email vẫn giữ trong export. | PSEUDONYMIZED_LINKABLE, no automatic declassification. |
| **Known salt** | Salted hash low-entropy phone. | Candidate-domain risk review, not anonymous claim. |
| **Scoped HMAC** | HMAC with purpose-specific secret. | Treat as protected pseudonym, key/recipient controls. |
| **Shared HMAC key** | Two vendors nhận same stable token. | Cross-recipient linkability flagged. |
| **Token vault** | Token có mapping table còn tồn tại. | Pseudonymous and reversible under vault access. |
| **Public lookup oracle** | API tokenization cho arbitrary input. | Deny/limit and monitor, no anonymous assertion. |
| **Key rotation** | HMAC key mới nhưng old CSV còn. | Old released linkage persists; copy assessment. |
| **Encryption** | Ciphertext + decrypt-capable recipient. | Encrypted personal data, not anonymous. |
| **Deterministic encryption** | Same plaintext outputs stable ciphertext. | Frequency/joinability review. |
| **Encrypted payload metadata** | Filename contains customer ID. | Metadata leakage finding. |
| **Client masking** | UI shows stars but API JSON raw phone. | Test failure; server projection required. |
| **PDF overlay** | Black rectangle, text layer still readable. | Redaction fail and hold release. |
| **Tracked changes** | Document shows removed name in revision. | Metadata/revision cleanup required. |
| **Spreadsheet hidden sheet** | Visible cells safe, hidden sheet raw PII. | File not safe to publish. |
| **Image EXIF** | Crop photo, GPS metadata remains. | Metadata cleanup/review required. |
| **Audio transcript** | Text redacted, raw audio still has identity. | Separate modality assessment. |
| **Free text** | Notes contain rare events without explicit name. | Quasi-identifier/inference review. |
| **Small cohort** | Unique patient in district/time bucket. | Risk finding; restricted output/suppression strategy. |
| **Overlapping groups** | Query total and total excluding one person. | Differencing risk; complementary controls needed. |
| **Repeated queries** | Noise averaged across many reruns. | Query budget/accounting/limitation review. |
| **Wrong DP claim** | Add arbitrary Gaussian noise, no clipping/epsilon. | Cannot claim DP. |
| **DP unit mismatch** | Contribution bound per row but 1 user has 100 rows. | No user-level DP claim; revise bounds. |
| **DP budget exhausted** | Further analytics query after limit. | Deny/review under accountant policy. |
| **DP seed leakage** | Public deterministic seed allows reproducing perturbation. | Mechanism security review; reject weak configuration. |
| **k-anonymity subset** | k=10 for two QIs, omitted exact event timestamp. | Risk not cleared; QI review. |
| **Homogeneity** | k-sized group all share same sensitive attribute. | Attribute inference risk flagged. |
| **l-diversity semantic** | Different sensitive codes mean similar condition. | Semantic/background-knowledge review. |
| **t-closeness assumptions** | Wrong population distribution/metric. | Do not claim t-closeness; method review. |
| **High total N** | Million records but one unique rare customer. | Small-cohort protection, not overall size. |
| **Synthetic copy** | Real data copied then fake names assigned. | Not independent synthetic; PII controls remain. |
| **Synthetic memorization** | Generator repeats a rare training string. | Leakage candidate, restricted review. |
| **Synthetic test routing** | Fake email accidentally sent to real address. | Reserved test domain/data and no outbound triggers. |
| **Training set leakage** | Eval corpus overlaps generator training. | Independent holdout and privacy evaluation. |
| **Embedding** | Search retrieves sensitive semantic content. | Index not anonymous; authorization/deletion tests. |
| **LLM summary** | Redacted prompt still yields rare sensitive inference. | Derived output classification/recipient review. |
| **Prompt trace** | AI app sends raw note to telemetry. | Data leak finding; protected logging. |
| **Raw logs** | Actor ID replaced by hash, request body remains. | Not anonymous; log schema/retention fix. |
| **Audit safe ref** | Opaque actor_ref joins directly to HR registry. | Still linkable; purpose/access controls. |
| **Previous release** | v1 and v2 datasets join on stable token. | Composition risk and re-review. |
| **New auxiliary source** | Recipient gains public schedule dataset. | Trigger reassessment before broader release. |
| **New data field** | ETL adds precise location or date. | Approval invalid for new schema until reviewed. |
| **New recipient** | Internal aggregate given to external vendor. | Recipient-specific review required. |
| **New purpose** | Support QA output reused for marketing model. | Verify new processing authority/deny pending. |
| **Cross-tenant linkage** | Token scheme merges same phone across tenants. | Tenant/purpose boundary violation. |
| **Wrong classification** | Hash export auto-relabelled Public. | Block release, restore appropriate label. |
| **Deletion request** | Mapping vault deleted, model output still retains identifier. | Per-copy lifecycle reconciliation. |
| **Restore backup** | Old plaintext/stable mapping is restored. | Current deletion/access policy before serving. |
| **Vendor acknowledgment** | DELETE API returns accepted, backup unknown. | PARTIAL, not verified erasure. |
| **Unscannable archive** | Password PDF escapes content checker. | UNKNOWN/UNSUPPORTED, not anonymous. |
| **Empty scan** | Scanner fails, finds zero identifiers. | NO_DATA/INSPECTION_GAP, not PASS. |
| **Unknown recipients** | Release copied to untracked dashboard exports. | Copy coverage gap, owner follow-up. |
| **Raw risk test logs** | Reviewer saves matched identities in general issue. | Restricted evidence only. |
| **Untrusted approval** | Requester sets assessed_result to anonymous. | Trusted reviewer/immutability required. |
| **Scope mismatch** | Assessment internal only, release public. | Deny/require full reassessment. |
| **Version mismatch** | Transform v5 changes grouping, assessment v4 used. | Reject stale assessment. |
| **Observed leak** | Public link delivers real identifier despite masking label. | Containment and incident review. |
| **Threat only** | Synthetic linkage possible, no known real transfer. | Risk finding without invented confirmed breach. |
| **Over-retention** | Staging raw dataset remains after approved window. | Cleanup finding and copy evidence. |
| **Tiny dashboard cell** | One employee cohort displayed to all. | Suppress/restrict, do not disclose singleton. |
| **Model version change** | New LLM changes summarization/redaction behavior. | Trigger new output privacy assessment. |
| **Token access failure** | Vault credentials revoked but cached plaintext remains. | Cache/copy cleanup, no false anonymous. |
| **Source decommission** | Analytics source off but backup retained. | Independent retention/backup status review. |

### Kiểm tra cả quyết định lẫn tác dụng thực tế

Một test **release denied** phải kiểm rằng không có **file download, API egress, vendor object, queue event, email, log payload hay temporary copy** phát sinh sau denial. Một HTTP 403 trả về khi upload đã xảy ra là lỗi enforcement. Với provider closed-box, trạng thái **UNKNOWN/DECLARED** phải được ghi rõ nếu không thể quan sát.

### Test bổ sung ngoài synthetic

Kiểm toán hệ production về **quyền truy cập, schema, copies, configuration, logs và sampling coverage** có thể cần evidence thực tế, nhưng chỉ thông qua **authorized restricted assessment workflow**, không copy full raw data ra notebook hoặc công khai người thật nhằm thử tấn công.

## 38. Gherkin: acceptance criteria cho chống anonymization giả

~~~gherkin
Feature: Prevent false anonymity claims across the data lifecycle

  Scenario: Removing direct identifiers does not imply anonymity
    Given an approved synthetic customer dataset no longer has names or emails
    But it retains fine grained time, district and stable behavior identifiers
    When the privacy release assessment runs
    Then the dataset is not automatically classified anonymous
    And linkability and auxiliary data risks require review

  Scenario: A deterministic email hash remains pseudonymous
    Given a source email is replaced with a deterministic plain hash
    And the exported hash is consistent across customer events
    When the release classification is requested
    Then the output is treated as pseudonymous or linkable
    And the hash transformation does not waive sharing controls

  Scenario: Salted low entropy identifiers still require assessment
    Given a phone identifier is hashed using a known salt
    When a developer claims it cannot be linked to any individual
    Then the claim is rejected pending a threat model
    And candidate domain and cross release linkage risks are considered

  Scenario: HMAC improves key protection without making universal anonymity
    Given email-derived tokens use a protected purpose-scoped HMAC key
    When the result is stored for restricted matching
    Then token vault and access controls remain enforced
    And the token is not automatically declared anonymous

  Scenario: An unrestricted tokenization oracle is blocked
    Given a caller has no approved comparison purpose
    When the caller requests tokens for arbitrary identifiers
    Then the tokenization service denies the request
    And the attempt is audited without logging raw candidates

  Scenario: Ciphertext with available decryption is not anonymous
    Given a recipient can access the data encryption key through an approved service
    When the recipient receives the encrypted personal data
    Then data classification and access policies still apply
    And encryption is not recorded as proof of anonymity

  Scenario: Client-side visual masking does not hide a raw API response
    Given the support UI visually masks a synthetic customer phone
    But the backend returns the complete value in the JSON response
    When the privacy test inspects the authorized response boundary
    Then the masking claim fails
    And server-side projection or redaction is required

  Scenario: A PDF overlay is not accepted as verified redaction
    Given a synthetic PDF displays black rectangles over identifiers
    But the underlying text layer retains the original characters
    When a release verification test runs
    Then the output is rejected as unverified redaction
    And source copies remain under the original data protections

  Scenario: A hidden spreadsheet sheet remains in scope
    Given a workbook visible page omits synthetic sensitive data
    But a hidden sheet stores the sensitive fixture
    When the workbook is considered for external sharing
    Then the hidden content is included in inspection
    And the visible-sheet masking alone does not justify release

  Scenario: One unique quasi identifier combination triggers review
    Given a synthetic table has a rare time and location combination
    When uniqueness is assessed under the agreed quasi identifier set
    Then a singling out risk signal is recorded
    And no actual real person is claimed identified by the synthetic test

  Scenario: A small cell threshold is not treated as anonymity proof
    Given a report hides counts smaller than ten
    And a series of overlapping queries can expose excluded group differences
    When the dashboard query policy is reviewed
    Then complementary suppression or approved privacy controls are required
    And the report is not certified anonymous from threshold alone

  Scenario: Multiple releases may increase linkability
    Given a pseudonymous export was delivered to an approved recipient
    And a new export contains additional exact timestamps
    When the new release is requested
    Then prior releases and auxiliary information are considered
    And the previous assessment is not blindly reused

  Scenario: A DP label requires actual mechanism evidence
    Given an engineer adds arbitrary noise to a count
    But no sensitivity, contribution bound or budget is documented
    When the output is described as differentially private
    Then the DP claim is rejected
    And the mechanism must be reviewed before relying on it

  Scenario: DP budget composition is respected
    Given an interactive query endpoint has a defined privacy budget
    And cumulative approved query cost reaches the configured limit
    When another DP query is requested
    Then the endpoint applies the budget exhaustion policy
    And it does not silently issue unlimited repeated releases

  Scenario: Synthetic data derived from real records is not automatically safe
    Given a test dataset copies production rows and replaces only names
    When it is submitted as fully synthetic
    Then the provenance claim fails
    And the dataset retains appropriate source data restrictions

  Scenario: Memorized model output blocks unreviewed publication
    Given a synthetic generator reproduces a protected training fixture nearly exactly
    When a model output release assessment runs
    Then the overlap finding is reviewed with protected evidence
    And no general release is allowed solely due to the synthetic label

  Scenario: An embedding index is not an anonymous data store
    Given a vector index stores embeddings derived from restricted documents
    When a user without the appropriate tenant purpose searches the index
    Then access and retrieval policy denies unauthorized results
    And vector representation alone does not relax deletion controls

  Scenario: A redacted prompt can yield a sensitive inference
    Given an AI summary input contains no direct name
    But retains a rare combination of service and location
    When the generated output is evaluated
    Then the output receives an independent content risk review
    And it is not automatically downgraded to Public

  Scenario: Source and derived copies have independent lifecycle obligations
    Given a pseudonymization mapping is deleted
    But an old vendor export and searchable cache still contain linked records
    When deletion reconciliation runs
    Then the source mapping deletion is recorded separately
    And the remaining copies are not marked erased without evidence

  Scenario: Restored backups do not reenable obsolete access
    Given a backup includes an older pseudonym mapping and raw personal records
    When the backup is restored in an isolated environment
    Then current deletion and recipient restrictions apply before serving
    And stale public classification is not reactivated

  Scenario: An internal assessment does not approve public distribution
    Given an output was reviewed for restricted internal analyst access
    When a caller tries to publish it through a public download endpoint
    Then the release is denied pending scope-specific review
    And the original approval is not generalized to new recipients

  Scenario: An unscannable asset is not considered anonymous
    Given an encrypted archive cannot be inspected by the content scanner
    When the tool reports zero detected direct identifiers
    Then the state is inspection gap or unknown
    And the tool does not infer complete anonymization

  Scenario: A risk finding does not invent a confirmed data breach
    Given a synthetic linkage attack succeeds on synthetic fixtures
    But no unauthorized real world identity match is observed
    When the incident record is written
    Then the risk and evidence limitations are recorded accurately
    And confirmed exposure is not invented

  Scenario: A known public disclosure still triggers containment
    Given an unapproved external release contains a raw personal identifier
    When the incident team confirms delivery
    Then further release is stopped and recipients are assessed
    And remediation covers copies and applicable reporting obligations

  Scenario: The assessment workflow does not log raw reviewed content
    Given a restricted reviewer checks a sensitive output in an approved workspace
    When the assessment report and dashboard are generated
    Then only safe field classes, counts and protected evidence references appear
    And raw identities are absent from general telemetry

  Scenario: A transform revision invalidates stale assessment bindings
    Given an output transformation adds a persistent device identifier
    And the release decision references an earlier output schema version
    When the current output is submitted
    Then a new assessment or verified compatible review is required
    And the old decision cannot automatically authorize release

  Scenario: The requester's declared anonymous flag does not bypass the policy
    Given the release requester sets the input metadata to anonymous
    But the verified assessment is pending or pseudonymous
    When the policy enforcement point evaluates the export
    Then the mandatory source and recipient rules still apply
    And unapproved export is denied before data leaves the boundary
~~~

### Từ Gherkin sang kiểm thử thực thi

Mỗi scenario cần **test fixture, actor/session/tenant, output version, current purpose, expected decision, observed side effects và evidence**. Những test liên quan đến AI, SaaS, backups, ledger có thể cần **integration tests trong môi trường cô lập**; vendor closed-box chỉ cung cấp bằng chứng hạn chế thì report **DECLARED/UNKNOWN**, không tạo verdict giả.

## 39. Case study: dữ liệu giao hàng “anonymous” bị liên kết ngược trong phân tích đa tenant

### 39.1. Bối cảnh hệ thống

Một nền tảng logistics đa tenant xử lý:

~~~text
customers:
  tenant_ref, customer_ref, name, email,
  phone, delivery_address, retention_rule_ref

deliveries:
  tenant_ref, order_ref, customer_ref,
  pickup_area, dropoff_area,
  pickup_time, delivery_time, delivery_status

support:
  ticket_ref, tenant_ref, customer_ref,
  complaint_text, attachment_ref

analytics:
  delivery_metrics, service_failure_rates,
  trip_time_statistics, warehouse_reports

derived:
  data_lake, BI extracts, search indexes,
  AI summaries, vendor exports, log snapshots
~~~

Source catalog ghi **CONTACT và LOCATION data là Confidential** theo policy, support free text có thể Restricted tùy nội dung. Business chỉ cần tính **tỷ lệ giao trễ theo vùng/tuần** để đánh giá chất lượng vận hành; không yêu cầu báo cáo có lịch sử per-customer.

### 39.2. Pipeline ban đầu sai

Một nhóm ETL tạo export có schema:

~~~text
stable_customer_key = sha256(lower(trim(email)))
tenant_ref
pickup_area
dropoff_area
pickup_time_exact
delivery_time_exact
delivery_status
rare_service_code
~~~

Họ loại **name, email, phone, street address** và đổi classification thành **Public** vì “đã anonymous”. Export được gửi tới external BI vendor, đồng bộ sang staging test và cho AI summarizer đọc để lập insight.

### 39.3. Vì sao biến đổi chưa đủ

1. **Email digest ổn định:** cùng khách trong nhiều sự kiện có cùng stable key.
2. **Time/route linkage:** hành trình và thời điểm có thể nhận diện một người qua thông tin bên ngoài hoặc vendor logs.
3. **Tenant_ref còn:** nếu dùng kết hợp với các nguồn partner, có thể giới hạn nhóm candidate.
4. **Rare service code:** khi nhóm nhỏ, attribute inference mạnh hơn.
5. **Multiple releases:** vendor có những bản export tháng trước với cùng key và additional attributes.
6. **AI indexing:** prompts/embeddings/traces chứa dữ liệu derived, không tự anonymous.
7. **Staging copy:** việc đổi source label sang Public khiến access/retention yếu hơn ở nonprod.

Những điểm này tạo **re-identification/linkability risk**; muốn biết có actual unauthorized identification hay không cần điều tra **evidence về recipients/actions**, không suy từ thiết kế hash đơn thuần.

### 39.4. Minh họa kiểm thử trên synthetic records

Nhóm reviewer tạo 1.000 synthetic delivery rows và một danh sách auxiliary synthetic check-ins. Trong một set quasi-identifiers đã định nghĩa (time bucket + route + rare service), 40 rows nằm ở các nhóm unique. Kết quả:

~~~text
synthetic_sample_rows = 1000
rows_in_unique_QI_groups = 40
sample_uniqueness_share = 40 / 1000 = 4%

Conclusion:
  unique_under_tested_QI_set = 4% of this synthetic sample
  real_world_reidentification_probability = NOT_ESTIMATED
  independent_anonymity_verification = NOT_ESTABLISHED
  proposed_public_release = BLOCKED_PENDING_REDESIGN
~~~

**4% không phải xác suất người thật bị tái nhận dạng**. Phương pháp dùng synthetic dataset để kiểm **đường liên kết về mặt thiết kế** và giới hạn kết luận. Nếu một test giả lập ghép được 30/40 synthetic records đúng, vẫn không được gắn điều đó thành “75% người thật đã bị lộ”.

### 39.5. Phương án ít dữ liệu hơn

Thay vì gửi từng dòng, nhóm thiết kế lại:

~~~text
purpose = MONTHLY_DELIVERY_QUALITY_REPORT
approved_output_fields:
  - approved_region_band
  - calendar_month
  - total_deliveries
  - late_deliveries
  - estimated_delivery_delay_metric

explicitly_excluded:
  - stable_customer_key
  - customer_name_or_contact
  - exact_pickup_or_dropoff_location
  - exact_event_timestamp
  - raw_complaint_text
  - device_or_tracking_identifier

guards:
  - approved_source_side_aggregation
  - review_small_groups_and_overlapping_queries
  - verify_recipient_purpose_and_access
  - account_for_prior_related_releases
  - review_optional_DP_mechanism_if_required
~~~

Đây là **mẫu contract**, không phải bằng chứng rằng một báo cáo gồm năm fields đã hoàn toàn anonymous. Cần **actual distribution/rare group tests, composition analysis, purpose/recipient review**. Nếu đối tác chỉ cần **late delivery rate**, có thể không cần cả **region bands nhỏ**; giảm tiếp theo necessity.

### 39.6. Quy trình đánh giá và phát hành

~~~mermaid
sequenceDiagram
    participant ENG as Analytics engineer
    participant CAT as Data catalog
    participant REV as Privacy and security reviewer
    participant PEP as Export policy enforcement
    participant V as Approved analytics recipient
    participant COP as Copy and incident ledger
    ENG->>CAT: Register proposed export and method/version
    CAT-->>ENG: Source labels and purpose requirements
    ENG->>REV: Submit claimed anonymous SHA-256 export
    REV->>REV: Review stable tokens, quasi IDs, prior releases
    REV-->>ENG: Claim rejected; pseudonymous/linkable
    ENG->>ENG: Redesign minimal aggregate source projection
    ENG->>REV: Submit reviewed output snapshot and risk evidence
    REV-->>PEP: Scoped release decision for approved recipient
    PEP->>PEP: Verify current scope, output and policy controls
    PEP->>V: Only approved minimized report if authorized
    PEP->>COP: Safe release receipt and target copy reference
    COP->>COP: Monitor retention, prior exports and residual copies
~~~

### 39.7. Xử lý các bản cũ đã phát hành

Không sửa classification trong catalog rồi coi mọi thứ xong. Các bước:

1. **Freeze future row-level export** từ pipeline cũ, revoke public/unneeded access.
2. Tìm **output versions/recipients**: vendor BI, staging DB, CSV downloads, AI prompts/indexes, ETL temp buckets và logs.
3. Phân loại **observed delivery, potential linkage, unknown logs** riêng; không suy mọi record bị external identification.
4. Sửa **data labels, field-level ACL, recipient purpose, DLP/egress controls**.
5. Gửi **scoped deletion/restriction requests**, nhận receipts, kiểm backup/retention và limits.
6. Xây **source-side minimized aggregate** với tests và independent review.
7. Cập nhật **release inventory, incident/risk register, deletion/hold ledgers và monitoring**.
8. Không công khai details về người bị ảnh hưởng trong dashboard/issue tracker, nếu cần điều tra dùng restricted case workbench.

### 39.8. Báo cáo kết quả phù hợp

> “Export v3 không đủ điều kiện gọi anonymous do chứa stable hash cùng sự kiện theo thời gian và vùng. Chúng tôi đã dừng phát hành v3, áp lại bảo vệ thích hợp, tạo thiết kế tổng hợp tối thiểu và yêu cầu thẩm định theo từng recipient. Các bản sao trước đó tại vendor, test và AI index đang được đối soát; những target chưa có xác minh được ghi PARTIAL/UNKNOWN, không tuyên bố xóa hoàn toàn.”

Đây là kết luận **về hệ thống và dữ liệu**, không phải khẳng định mọi khách hàng đều bị tái nhận dạng. Điểm đạt là **không tạo thêm copies chưa đủ quyền, xác định đúng rủi ro và lựa chọn phương án dữ liệu tối thiểu**.

## 40. Bài tập thực hành: HR, health và e-commerce analytics

### 40.1. Đề bài

Một tổ chức có các nguồn:

~~~text
hr_employees:
  employee_ref, name, corporate_email, salary_band,
  exact_start_date, department, office_location

health_support:
  case_ref, subject_ref, rare_service_code,
  appointment_time, district, note_text

ecommerce:
  tenant_ref, customer_ref, email,
  region, order_amount, order_time, merchant_code

events_and_logs:
  pseudonymous_actor_ref, device_id, session_ref,
  request_time, API_path, result_code

ai_and_testing:
  support_summary, embedding_ref,
  synthetic_test_dataset_ref, prompt_trace_ref
~~~

Data team đề xuất:

| Đề xuất | Phương pháp | Tuyên bố ban đầu |
| --- | --- | --- |
| A | SHA-256 của email, giữ order time/merchant. | “Fully anonymous customer data”. |
| B | Mask tên ở UI, API còn toàn record. | “No customer PII visible”. |
| C | Aggregate theo office+week của team chỉ 1–2 người. | “Aggregate nên public”. |
| D | Token hóa employee_ref với vault. | “Không thể liên hệ lại employee”. |
| E | Redact visible PDF layer, giữ revision. | “Anonymized contract”. |
| F | Generate synthetic QA records từ model học trên raw notes. | “Không cần privacy test”. |
| G | Lưu embeddings và search source refs cho AI assistant. | “Vectors không chứa PII”. |
| H | Thêm random noise vào count mỗi lần query. | “Differential privacy guaranteed”. |
| I | Giữ source backup vô thời hạn vì output đã anonymous. | “Không cần retention controls”. |
| J | Xuất restricted internal aggregate sang public CSV không review lại. | “Đã phê duyệt một lần là đủ”. |

### 40.2. Nhiệm vụ

1. Giải thích vì sao từng đề xuất A–J **đúng/sai đến đâu**, tách bảo vệ kỹ thuật khỏi claim anonymity.
2. Phân loại **RAW_PERSONAL, MASKED, PSEUDONYMIZED, AGGREGATED_REVIEW_REQUIRED, SYNTHETIC_UNVERIFIED hoặc RELEASE_APPROVED_WITH_SCOPE**.
3. Vẽ **data-flow map** từ source → ETL → output → vendor → AI/search → logs/backup/test.
4. Chỉ rõ **direct identifiers, quasi-identifiers, sensitive attributes, hidden metadata và stable join keys**.
5. Viết **threat model** cho internal analyst, external vendor, public recipient và malicious insider.
6. Đề xuất **least-data alternative** cho A/C/G: output aggregates và giảm exact timestamps/location.
7. Đánh giá **k-anonymity** trên sample synthetic với quasi-identifiers cụ thể, nêu limitations.
8. Trình bày **homogeneity attack** cho một group có 10 records nhưng cùng sensitive category.
9. Giải thích **l-diversity và t-closeness** xem vấn đề nào và chưa giải quyết vấn đề nào.
10. Thiết kế **DP query** ở mức contract gồm protected unit, adjacency, contribution bounds, mechanism review và budget; không cần tự viết cryptographic randomness khi thiếu chuyên môn.
11. Đánh giá **synthetic generator memorization risk** bằng approved synthetic challenge và protected review.
12. Lập **quy trình redaction verification** cho PDF/Word/image/sheet/audio.
13. Thiết kế **HMAC/token vault** phục vụ scoped matching nhưng không claim anonymous.
14. Nêu **rủi ro linkability qua nhiều releases** cùng stable customer token.
15. Thiết kế **YAML governance policy** có hard gates, risk dimensions, recipients và copy controls.
16. Viết **JSON assessment** phân biệt claimed_result, assessed_result, limitations và evidence.
17. Dựng **SQL registry** cho assets/transforms/assessments/releases/copy outcomes.
18. Chạy phép tính **synthetic uniqueness** theo QI groups; không gọi nó reidentification probability.
19. Tạo **Spring Boot release guard pseudocode** không tin client anonymous flag.
20. Viết ít nhất **20 negative test cases**, gồm API masking, PDF layers, tokenizer oracle, DP budget, vendor backup.
21. Viết **Gherkin** cho stable hash, small-cell, synthetic overlap và unscannable files.
22. Lập **incident runbook** cho một export đã gửi nhầm nhưng chưa biết recipient có tái nhận dạng hay chưa.
23. Thiết kế **target-specific deletion/retention manifest** cho source, vault, logs, training, cache, backups, vendor.
24. Đề xuất **privacy/security/data owner SoD** và review_due/change triggers.
25. Xác định những lời kết luận phải tránh: “zero risk”, “tất cả copies erased”, “hash là anonymous”.
26. Nộp **báo cáo ngắn cho lãnh đạo** nêu risk scope, actual vs potential exposure, owner và next actions.

### 40.3. Bài tập tính toán synthetic

Giả sử 500 test records:

~~~text
total_fixture_rows = 500
rows_in_singleton_QI_groups = 25
rows_in_groups_of_size_2_to_4 = 60
remaining_rows_in_larger_groups = 415

singleton_share = 25 / 500 = 5%
rows_in_groups_smaller_than_5 = (25 + 60) / 500 = 17%
~~~

Kết luận đúng: **5% rows unique theo QI set trong fixture này, 17% rows thuộc nhóm dưới 5**. Không kết luận **5% người thật đã bị xác định**; cũng không kết luận 83% còn lại anonymous vì có **attribute inference, previous releases và auxiliary data**. Nếu nhóm nhân viên ít người dù đã đạt group size 5 ở một chiều, kết luận vẫn cần **purpose và recipient-specific review**.

### 40.4. Rubric sản phẩm nộp

| Hạng mục | Mức đạt |
| --- | --- |
| **Terminology** | Không gọi masking/hash/token/encryption là anonymization tự động. |
| **Threat model** | Singling out/linkability/inference, auxiliary data và recipients. |
| **Methods** | Biết giới hạn k-anonymity/DP/synthetic và utility tradeoffs. |
| **Engineering** | YAML/JSON/SQL/Java, safe logs, release decision và version binding. |
| **Lifecycle** | Source/vault/derived copies, retention, deletion và backup restore. |
| **Verification** | Negative tests/Gherkin, safe synthetic evidence, no actual identity disclosure. |
| **Governance** | Authority, review, current purpose, no silent declassification. |
| **Clarity** | Unknown/partial evidence, no overclaim about legal anonymity or full purge. |

Học viên nộp **data inventory, risk assessment matrix, transformation and release contract, safe test results, policy schemas, protected workflow, incident/copy remediation plan và dashboard mockup**. Bài chưa đạt nếu chỉ thay names bằng hashes rồi tuyên bố dataset đã anonymous, hoặc dùng số k/epsilon mà không nêu giả định và scope.

## 41. Danh mục anti-pattern và biện pháp thay thế

| Anti-pattern | Sai ở đâu/rủi ro gì? | Thay thế đúng |
| --- | --- | --- |
| **Xóa tên là xong.** | Quasi-identifiers, rare events và metadata còn. | Threat model tổng thể và data minimization. |
| **Hash email = anonymous.** | Dictionary, stable joins, linkage. | Scoped HMAC/pseudonymous controls hoặc bỏ identity từ output. |
| **Salt có là bất khả đảo.** | Domain nhỏ vẫn đoán được; token vẫn linkable. | Risk review theo candidate domain và recipient. |
| **HMAC bảo đảm anonymous.** | Key holder/oracle/recipient có thể nối records. | Treat as protected pseudonym with key governance. |
| **Token có tên random nên không thể link.** | Reused token vẫn join across rows. | Purpose/recipient scoped tokens, minimal release. |
| **Token vault là nơi duy nhất phải bảo vệ.** | Logs, backups, exports cũng có mappings. | Copy inventory và current lifecycle policy. |
| **Public tokenization API không nguy hiểm.** | Có thể tạo matching oracle trên candidate IDs. | Authentication, purpose and rate/access limits. |
| **Encrypted data đã ẩn danh.** | Có key, metadata và decrypted copies. | Cryptographic protection ≠ de-identification claim. |
| **Deterministic ciphertext không thể liên kết.** | Equality/frequency pattern. | Assess metadata/frequency and purpose. |
| **Destroy key = erased everything.** | Backups, cached key và plaintext copies còn. | Key/copy lifecycle verification. |
| **Mask chỉ trên CSS/UI.** | API JSON vẫn raw. | Server-side field projection/masking. |
| **Che số điện thoại vài số là anonymous.** | Context + visible part vẫn nhận dạng. | Purpose-specific minimized data and risk assessment. |
| **Black rectangle trên PDF đủ.** | Text layers/revisions/metadata còn. | Verified true redaction. |
| **Visible sheet sạch = workbook sạch.** | Hidden sheet/comments/pivot caches. | Inspect complete document internals. |
| **Ảnh crop không có metadata.** | EXIF/GPS/thumbnail còn. | Strip/validate metadata and pixels. |
| **Transcript đã mask thì audio cũng sạch.** | Raw voice nhận dạng được. | Multimodal inspection and control. |
| **Xóa direct ID là hết PII.** | Quasi-identifiers và inference. | Contextual reidentification threat model. |
| **Một field ít nhạy cảm thì join không sao.** | Combinations unique/linkable. | Cross-source and longitudinal risk review. |
| **ID đã pseudonymous nên có thể public.** | Stable linkability and recipient auxiliary data. | Re-evaluate external release purpose and risk. |
| **Tên field “synthetic” là dữ liệu giả.** | Production record copy bị đổi tên. | Provenance and content validation. |
| **Model-generated output chắc chắn không có real row.** | Memorization/training leakage. | Overlap/privacy risk review and protected fixtures. |
| **Embedding là một dạng ciphertext.** | Semantic retrieval/inference still possible. | Treat embeddings as derived sensitive data. |
| **Prompt đã bỏ email thì safe.** | Rare story, location, dates còn. | Content/context-sensitive redaction and output review. |
| **AI summary luôn ít nhạy cảm hơn source.** | Model có thể suy sensitive facts. | Independently classify outputs. |
| **Audit actor_ref là anonymous.** | Có thể join tới HR/case registry. | Restricted audit and purpose-based access. |
| **Trace ID vô hại trong mọi context.** | Correlates to user/session/events. | Linkability review and safe log schema. |
| **Không lưu tên trong BI nên Public.** | Small cells, exact time, recipient data. | Aggregate/DP where appropriate and review. |
| **Dataset triệu rows không thể singling out.** | Rare outliers/unique sequences. | Inspect smallest cohorts and combinations. |
| **k=10 là chứng nhận pháp lý universal.** | QI set, background info, releases khác. | Contextual risk evaluation. |
| **l-diversity đủ vì 3 mã bệnh.** | Semantic similarity, distribution skew. | Semantic/background-knowledge review. |
| **t-closeness tự cấm mọi inference.** | Metric/population/release assumptions. | Define limitations and complementary controls. |
| **Rounding counts là differential privacy.** | Không có formal DP guarantee. | Reviewed DP mechanism or call it rounding. |
| **Thêm Gaussian noise = DP.** | Thiếu sensitivity, budget, clipping, proof. | Formal mechanism and accountant. |
| **DP một query thì whole source anonymous.** | Source/intermediates remain personal. | Separate output and source controls. |
| **Epsilon nhỏ trên giấy là đủ.** | Adjacency/unit/implementation may be wrong. | End-to-end reviewed parameters and tests. |
| **Không theo dõi privacy budget giữa queries.** | Repeated outputs may defeat protections. | Composition accounting, query admission. |
| **Small-cell suppression tự chống differencing.** | Overlapping totals reveal hidden cells. | Complementary suppression/query budget. |
| **Một report hôm nay an toàn mãi mãi.** | Auxiliary data và future release changes. | Versioned assessments and change triggers. |
| **Mỗi CSV review riêng, không xem các CSV cũ.** | Cross-release linkage. | Release composition inventory and review. |
| **Recipient không có key nên không thể nhận dạng.** | Side info, behavior, exact time/geo. | Analyze recipient data/capabilities. |
| **Nội bộ an toàn thì external cũng thế.** | Recipients/purpose/access khác. | Recipient-specific release decision. |
| **Có NDA/DPA nên anonymous.** | Hợp đồng không là thuật toán và không chứng minh copy state. | Technical controls, legal review and evidence. |
| **Source aggregate xong thì log raw vô tư.** | Log thành copy cá nhân mới. | Minimal telemetry and protected evidence. |
| **Chỉ kiểm table columns.** | Free text, PDF/EXIF, nested JSON, audio. | Multi-format discovery and inspection. |
| **Scanner thấy 0 PII là đủ.** | Scanner unsupported/outage/false negatives. | Coverage and known limitations. |
| **Bỏ UNKNOWN khỏi báo cáo risk.** | Che blind spots. | Explicit unknown/unsupported denominators. |
| **Dán raw matched identity vào issue để debug.** | Review tự tạo data exposure. | Safe refs and restricted workbench. |
| **QA thử tìm người thật trên mạng để chứng minh.** | Có thể vi phạm authority, gây hại. | Synthetic controlled linkage tests and scoped review. |
| **Thay source classification thành Public sau transform.** | Source/copies vẫn raw/linked. | Classify output separately, preserve source tier. |
| **Một boolean anonymous=true cấp mọi quyền.** | Bypass tenant/purpose/recipient. | Versioned assessment + independent PDP/PEP. |
| **Nhà phát triển tự duyệt output public.** | SoD/risk conflict. | Independent data/privacy/security sign-off. |
| **Approval một lần dùng cho schema mới.** | New stable fields/recipient. | Immutable scope and reassessment. |
| **Tải raw data tới SaaS để nhờ họ anonymize.** | Đã tăng copies trước transform. | Source-side projection/aggregation first. |
| **Pseudonymous data không cần xóa.** | Subject linkages và obligations có thể còn. | Current data lifecycle authority. |
| **Xóa token vault là xóa mọi CSV cũ.** | Historical join/recipient copies remain. | Copy-by-copy restrictions and evidence. |
| **Revoke vendor token = vendor đã xóa.** | Offline copies/backups unaffected. | Recipient-specific deletion follow-up. |
| **HTTP 202 deletion = physically purged.** | Async jobs and backup retention. | Observed/declared/partial/unknown states. |
| **Restore backup không cần đánh giá lại.** | Old raw data/permissions reappear. | Current deletion/authorization restore guard. |
| **Phát hiện linkage risk = confirmed breach.** | Threat vs observed impact khác. | Risk finding plus evidence-based incident decision. |
| **Không có báo cáo lộ = risk bằng zero.** | Telemetry/coverage có thể thiếu. | Exposure analysis with known unknowns. |
| **KPI “100% hashed” là privacy success.** | Data vẫn linkable, unnecessary fields. | Minimized outputs and residual-risk evidence. |
| **Một điểm reid risk không có method là chứng minh.** | Không có sampling/threat assumptions. | Document method, scope and uncertainty. |
| **Dashboard hiện singleton cohort cho mọi quản lý.** | Attribute inference. | Suppression, role-based drilldown. |
| **Cutover/migration chỉ cần copy labels.** | Permissions/retention/derived copies differ. | End-to-end policy/copy reconciliation. |
| **Mọi dữ liệu giả đều có thể dùng training AI tự do.** | Provenance and permitted purpose differ. | Review synthetic status and model use. |
| **Đổi tên thuật toán từ hash sang anonymizer.** | Naming không thay safety. | Evidence-based status, not method name. |

### Ưu tiên xử lý anti-pattern có tác động dây chuyền

Nếu một dataset **bị gán Public sai và đã xuất ra vendor**, ưu tiên **ngừng future releases, sửa quyền/phân loại, điều tra copy chain, kiểm source purpose/retention và các quyền mới dựa vào claim**. Đừng chỉ đổi tên file export rồi tiếp tục workflow cũ.

### Phân biệt biện pháp giảm nguy cơ với mục tiêu cuối

Hash/HMAC/masking/aggregation/k-anonymity/DP/synthetic có thể là những công cụ rất hữu ích khi dùng đúng; anti-pattern là **dùng chúng ngoài giả định hoặc khẳng định mức bảo vệ cao hơn bằng chứng hỗ trợ**. Không nên bỏ một công cụ tốt chỉ vì nó không phải giải pháp ẩn danh tuyệt đối.

## 42. Checklist nghiệm thu chống anonymization giả

### A. Định nghĩa và mục đích

1. **Đã xác định purpose, data owner, subject category và intended recipient chưa?**
2. **Có biết source/target asset, version và owner chịu trách nhiệm không?**
3. **Có phân biệt anonymization với pseudonymization, masking, redaction, tokenization, hashing và encryption không?**
4. **Có gọi đúng trạng thái khi chỉ mask/hash/token mà vẫn liên kết được không?**
5. **Có kiểm data utility: có thể đạt mục đích bằng aggregate/ít fields hơn không?**
6. **Có tránh tạo row-level records khi chỉ cần metric tổng không?**
7. **Có giữ source data classification riêng với output classification không?**
8. **Có xác minh legal/contract/purpose authority cho hoạt động xử lý và chia sẻ không?**
9. **Có chặn hạ nhãn nhạy cảm tự động từ tên transform hoặc client flag không?**
10. **Có bản mô tả rõ dataset nào, output nào và release context nào đang được đánh giá không?**

### B. Inventory và nguồn thông tin phụ trợ

11. **Đã kiểm direct identifiers trong tất cả selected fields và metadata chưa?**
12. **Đã kiểm quasi-identifiers: tuổi, khu vực, thời gian, nghề, dịch vụ, hành vi chưa?**
13. **Có kiểm rare combinations và outliers thay vì chỉ total N không?**
14. **Có kiểm stable token, record ID, device/cookie và cross-source join keys không?**
15. **Có inventory free text, nested JSON, documents, PDF text layers, revisions không?**
16. **Có kiểm images/EXIF, audio/video, hidden sheets và OCR output không?**
17. **Có kiểm logs, traces, support tickets, ETL temp, CI artifacts, queues và backups không?**
18. **Có inventory AI prompts/outputs, embeddings, search indexes và training artifacts không?**
19. **Có kiểm previous releases và overlapping recipient datasets không?**
20. **Có threat model cho auxiliary public/internal/vendor data không?**
21. **Có phản ánh identity linkability của pseudonym vault và audit refs không?**
22. **Có đánh dấu unknown/unsupported sources thay vì cho rằng không có dữ liệu không?**

### C. Phương pháp biến đổi

23. **Nếu hash identifiers low-entropy, có đánh giá dictionary/linkability risk không?**
24. **Nếu dùng salt/HMAC, có bảo vệ key, purpose scope và oracle không?**
25. **Có quản trị token vault, detokenization purpose, access, rotation và deletion không?**
26. **Có phân biệt encrypted personal data với anonymous data không?**
27. **Nếu masking, có thực thi tại server/API boundary thay vì chỉ UI không?**
28. **Nếu redaction, có kiểm text layers/metadata/versions/hidden content không?**
29. **Nếu generalization, có test quasi-identifier combinations và utility impact không?**
30. **Nếu aggregation, có test small cells, rare groups và overlapping queries không?**
31. **Nếu k-anonymity, có document QI set, k, population và limits không?**
32. **Nếu l-diversity/t-closeness, có kiểm sensitive distribution và semantics không?**
33. **Nếu dùng DP, có protected unit, adjacency, bounds, sensitivity và mechanism proof không?**
34. **Có quản lý epsilon/delta và cumulative privacy budget theo đúng scope không?**
35. **Có kiểm implementation/randomness và repeated query behavior của DP không?**
36. **Nếu synthetic, có provenance, duplication/memorization và membership-risk review không?**
37. **Có bảo đảm synthetic fixtures không vô tình gửi email/webhook ra ngoài không?**
38. **Có kiểm derived AI output/embedding là data product mới với classification riêng không?**

### D. Đánh giá residual risk và governance

39. **Có phân biệt singling out, linkability, sensitive inference và actual re-identification không?**
40. **Có kiểm recipient capabilities, access rights và auxiliary information không?**
41. **Có kiểm risk phát sinh từ multiple releases và longitudinal event history không?**
42. **Có nêu model assumptions, coverage, sampling design và confidence/limitations không?**
43. **Có tránh suy re-identification probability từ sample uniqueness share không?**
44. **Có chấm trạng thái HIGH_RISK/UNKNOWN trung thực thay vì ép thành zero không?**
45. **Có independent assessment và separation of duties trước external/public release không?**
46. **Có current policy and legal/contract review đúng authority khi cần không?**
47. **Có version binding giữa source, transform, output, assessment và release decision không?**
48. **Có decision states rõ thay boolean anonymous=true không?**
49. **Có release scope gồm purpose, recipient, schema, access, review_due và limitations không?**
50. **Có re-review triggers khi method/data/recipient/auxiliary sources thay đổi không?**

### E. Thực thi, lifecycle, audit và incident

51. **Có PEP kiểm current actor/tenant/field/purpose/recipient trước source read và egress không?**
52. **Có tránh xuất raw data ra vendor rồi mới nhờ họ anonymize nếu không cần không?**
53. **Có source-side projection/minimization và no raw debug logs không?**
54. **Có negative tests cho API masking, wrong recipient và public-link bypass không?**
55. **Có inventory release copies tại stage/cache/search/AI/logs/CI/vendor/backup không?**
56. **Có retention/hold/deletion authority cho source và các sản phẩm còn linkable không?**
57. **Có quản lý key/vault mapping lifecycle và copy reconciliation độc lập không?**
58. **Có restore anti-resurrection guard cho data/keys/permissions cũ không?**
59. **Có safe audit metadata, protected evidence refs và audit-of-audit không?**
60. **Có giới hạn quyền truy cập các case assessments và small-cohort dashboard không?**
61. **Có thử trên synthetic fixtures, không công khai danh tính người thật để kiểm rủi ro không?**
62. **Có data quality/scanner health metrics, tránh zero detected trên zero inspected không?**
63. **Có monitoring stable IDs/new fields/new vendor/AI output/query composition không?**
64. **Có incident response để phân biệt actual delivery, potential linkage và unknown outcomes không?**
65. **Có root-cause fix cho source schema, transform, label, access và data retention không?**
66. **Có follow-up recipient/vendor deletion evidence và backup status riêng không?**
67. **Có tránh coi vendor delete accepted là fully erased không?**
68. **Có owner, due date, risk state và protected evidence cho mọi open finding không?**
69. **Có ghi rõ output nào đã được phê duyệt, output nào còn pseudonymous không?**
70. **Có tránh lời hứa “không thể tái nhận dạng ở mọi hoàn cảnh” hoặc “mọi bản sao đã xóa” không có evidence không?**

### Dấu hiệu sẵn sàng phát hành

Không có một checklist tick 70 ô là đủ để chứng nhận anonymous. Một release đủ điều kiện thẩm định khi **mục đích hợp lệ, data footprint nhỏ nhất, threat model đầy đủ trong phạm vi, biến đổi và risk assessment có version/bằng chứng, người phê duyệt đúng quyền và PEP/recipient/copy controls thực sự được kiểm chứng**. Bất kỳ **critical unknown hoặc high-impact linkage risk** chưa xử lý phải được đưa vào **DENIED/REVIEW_REQUIRED**, không dùng một điểm trung bình để vượt.

## 43. Tổng kết

**Dùng anonymization giả** là một anti-pattern nghiêm trọng vì nó biến **việc giảm hiển lộ dữ liệu** thành tuyên bố **dữ liệu không còn nhận dạng được** mà không xem **khả năng liên kết, quasi-identifiers, auxiliary sources, recipient, kỹ thuật biến đổi, nhiều lần phát hành và các bản sao**. Xóa tên, dùng SHA-256 cho email, token ổn định, mã hóa, masking UI hoặc một mô hình synthetic chưa đánh giá đều **không tự làm dataset anonymous**.

Các phương pháp **data minimization, true redaction, scoped pseudonymization, aggregation, k-anonymity/l-diversity/t-closeness, differential privacy và synthetic generation** đều có thể giảm rủi ro khi sử dụng đúng. Nhưng mỗi phương pháp có **assumptions và limitations**: k-anonymity không bảo đảm chống inference/composition, một DP claim cần **protected unit, adjacency, calibrated mechanism và budget**, còn synthetic model có thể **memorize training examples**. Việc chọn công cụ nên xuất phát từ **mục đích và threat model**, không vì thuật toán nghe giống “anonymizer”.

Đối với module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, ưu tiên là **không thu thập/chia sẻ dữ liệu không cần thiết**, bảo toàn **data classification, purpose-to-field policy, tenant authorization, masking và DLP**, rồi mới đánh giá output theo **người nhận và phạm vi phát hành cụ thể**. Output được review không tự khiến **source database, mapping vault, staging copies, logs, test records, vendor exports, AI models/indexes hoặc backups** trở thành anonymous. Retention, deletion, hold, access và audit vẫn cần được thực thi tương ứng.

Một quyết định chất lượng phải trả lời **dữ liệu nào được xử lý, biến đổi ra sao, còn liên kết được không, thông tin phụ trợ nào tồn tại, các phương pháp kiểm chứng nào đã chạy, rủi ro còn lại là gì, ai phê duyệt release nào, có bản sao nào chưa xác minh và khi nào phải đánh giá lại**. Khi không có đủ bằng chứng, kết luận đúng là **PSEUDONYMIZED, REASSESSMENT_REQUIRED, PARTIAL hoặc UNKNOWN**, không phải “fully anonymous”.

**Quy tắc cuối cùng:** đừng dùng một tuyên bố ẩn danh để nới toàn bộ quyền truy cập, chia sẻ hoặc lưu trữ. Hãy **giảm dữ liệu trước, thẩm định có phương pháp, công bố đúng phạm vi, bảo vệ mọi bản sao và mô tả trung thực giới hạn của bằng chứng**.
