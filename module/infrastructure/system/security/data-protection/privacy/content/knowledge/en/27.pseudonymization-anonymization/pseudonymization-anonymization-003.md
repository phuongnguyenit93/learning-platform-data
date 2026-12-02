# Mã thay thế và bảng liên kết

> **Chương:** Pseudonymization và anonymization  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân: xác định mục đích, tối thiểu hóa, minh bạch, quyền chủ thể, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Đối tượng:** Data/Backend Engineer, Analytics Engineer, Security/IAM, Privacy/Legal, Data Owner/Steward, ML Engineer, QA, SRE và người phụ trách tích hợp với nhà cung cấp.  
> **Đầu ra thực hành:** Thiết kế được **mã thay thế (pseudonym/token)** và **bảng liên kết (mapping/crosswalk/token vault)** có phân tách quyền, vòng đời và bằng chứng kiểm soát rủi ro nhận diện lại.

> **Giới hạn:** Đây là tài liệu đào tạo, không phải phê duyệt một hoạt động xử lý hoặc tư vấn pháp lý. Ví dụ, tên hệ thống, dữ liệu và định danh đều giả. Việc một tập dữ liệu được coi là dữ liệu cá nhân, dữ liệu bút danh hay đã ẩn danh phụ thuộc bối cảnh, khả năng nhận diện và pháp luật áp dụng; không thể khẳng định chỉ bằng tên kỹ thuật của một thuật toán.

## 1. Tình huống mở đầu: thay email bằng mã có đủ an toàn?

Một nền tảng học trực tuyến muốn phân tích tỷ lệ hoàn thành khóa học theo nhóm. Đội dữ liệu đề nghị không gửi email vào data warehouse mà thay bằng `learner_token`:

| Email ở hệ thống nguồn | Mã thay thế | Sự kiện học |
| --- | --- | --- |
| `lan@example.test` | `lrn_J7m5P9q2` | Hoàn thành bài 4 |
| `minh@example.test` | `lrn_R2u8K4s1` | Xem bài 5 |

Điều này có thể giảm việc lộ danh tính trực tiếp ở môi trường phân tích. Nhưng sau đó:

- Bảng ánh xạ từ mã về email nằm trong cùng warehouse và nhiều analyst được đọc.
- Mã `lrn_J7m5P9q2` không đổi qua mọi khóa học, vendor và môi trường.
- Event còn thời điểm, lớp học, trường, địa chỉ IP và một số nhóm rất nhỏ.
- Mã được tạo bằng cách hash email thường, nên người có danh sách email có thể thử đoán và so khớp.
- Khi người học yêu cầu xóa, không ai biết dữ liệu ở data lake và nhà cung cấp mang mã nào.

**Mã thay thế có ích nhưng không phải phép màu.** Bảo vệ thực chất phụ thuộc cách sinh mã, cách giới hạn liên kết, nơi giữ bảng ánh xạ, ai được dùng ánh xạ, khả năng nhận diện từ dữ liệu còn lại và cách xử lý khi mục đích kết thúc.

### Ba câu hỏi trung tâm

1. **Dữ liệu ở ngoài vùng tin cậy có còn nhận diện trực tiếp người không?**
2. **Ai có thể nối mã về danh tính hoặc suy ra người qua dữ liệu phụ?**
3. **Khi cần thực hiện quyền, xóa hoặc điều tra hợp lệ, có thể làm đúng người mà không mở rộng quyền tái nhận diện không?**

## 2. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **pseudonymization**, **anonymization**, tokenization, hashing, encryption và masking.
2. Chọn giữa mã thay thế ngẫu nhiên với bảng liên kết và mã dẫn xuất có khóa theo nhu cầu.
3. Thiết kế bảng liên kết theo chủ thể, tenant, mục đích, không gian mã, phiên bản và trạng thái vòng đời.
4. Ngăn người chỉ cần phân tích dữ liệu truy cập định danh gốc, khóa bí mật và khả năng giải mã.
5. Nhận diện những đường liên kết lại từ giá trị hiếm, thời gian, hành vi, quan hệ và nguồn dữ liệu bên ngoài.
6. Xử lý phát sinh mã đồng thời, trùng mã, thay đổi định danh gốc, quay vòng khóa và liên kết across datasets.
7. Thiết kế truy vấn liên kết có kiểm soát, dịch vụ detokenization, audit và đáp ứng quyền chủ thể.
8. Áp dụng với data warehouse, BI, API, vendor, AI, log và vòng đời lưu/xóa.
9. Viết kiểm thử chứng minh giới hạn quyền, tính đúng đắn của mapping, khả năng thu hồi và các điểm chưa thể xác minh.

## 3. Phân biệt chính xác những khái niệm dễ nhầm

| Khái niệm | Bản chất | Có thể liên kết về người? | Điều cần lưu ý |
| --- | --- | --- | --- |
| **Định danh gốc** | Tên, email, ID tài khoản, số điện thoại hoặc khóa liên kết tới người | Có | Không nhất thiết mỗi trường là duy nhất hoặc ổn định |
| **Pseudonymization** | Thay/biến đổi để dữ liệu không thể gán cho một người cụ thể nếu thiếu thông tin bổ sung được giữ riêng và bảo vệ | Có thể, khi có thông tin bổ sung hoặc tín hiệu khác | **Vẫn thường là dữ liệu cá nhân** trong phạm vi luật áp dụng |
| **Tokenization** | Thay giá trị nhạy cảm bằng token; có thể dùng kho ánh xạ hoặc quy tắc dẫn xuất | Tùy thiết kế; token có thể đảo hoặc liên kết | Một token ổn định vẫn cho phép theo dõi người |
| **Hash không khóa** | Hàm một chiều từ input sang digest | Có thể đoán/so khớp, nhất là không gian nhỏ | Hash email/phone thường dễ bị dictionary attack |
| **HMAC có khóa bí mật** | Tạo mã xác thực/digest phụ thuộc input và secret | Không cần bảng ánh xạ để so khớp, nhưng có thể tái tính khi biết key | Có tính liên kết xác định; cần quản trị key và scope |
| **Encryption** | Biến đổi dữ liệu có thể giải mã bằng khóa phù hợp | Có nếu ai đó có khóa hoặc plaintext copy | Là biện pháp bảo mật, không tự ẩn danh |
| **Masking** | Che phần hiển thị hoặc thay giá trị để xem/test | Có thể từ hệ thống gốc hoặc các trường khác | Masking ở UI không thay dữ liệu thật ở backend |
| **Anonymization** | Xử lý để cá nhân không còn nhận diện theo tiêu chí pháp lý/kỹ thuật phù hợp | Phải đánh giá trong bối cảnh, kể cả nguồn bổ sung | Không chỉ thay tên bằng mã |
| **Synthetic data** | Dữ liệu nhân tạo không phải bản sao trực tiếp của người thật | Tùy cách tạo; có thể vô tình lộ dữ liệu nguồn | Cần đánh giá memorization/linkability |

### 3.1. Dữ liệu bút danh thường vẫn là dữ liệu cá nhân

Ví dụ GDPR Điều 4(5) mô tả **pseudonymisation** là việc xử lý làm dữ liệu không thể quy cho một chủ thể cụ thể nếu không dùng thông tin bổ sung, với điều kiện thông tin bổ sung đó được giữ riêng và có biện pháp kỹ thuật, tổ chức để bảo đảm không gán cho người đã xác định/có thể xác định. Điều này **không tự loại dữ liệu bút danh ra khỏi phạm vi GDPR**.

### 3.2. “Không thấy tên” khác “không xác định được người”

Ngay cả khi không có email hay tên, một người có thể bị nhận diện qua thời khóa biểu hiếm, một địa điểm, lịch sử học duy nhất hoặc liên kết nhiều nguồn. **Bảng ánh xạ không phải đường tái nhận diện duy nhất**.

### 3.3. Hash, HMAC và mã ngẫu nhiên không tương đương

Hash email bằng SHA-256 tạo một digest khó đảo về mặt toán học tổng quát, nhưng địa chỉ email có thể được đoán từ danh sách và hash lại. HMAC có secret ngăn đối chiếu đơn giản khi không biết key, nhưng nếu nhiều dataset dùng cùng input/key/scope, mã giống nhau vẫn liên kết được.

## 4. Bài toán cụ thể cần giải quyết trước khi chọn mã

Kỹ thuật chỉ có ý nghĩa khi biết mục đích:

| Nhu cầu | Tình huống | Điều phải quyết định |
| --- | --- | --- |
| Phân tích tiến độ mỗi người qua nhiều buổi | Tính tỷ lệ quay lại học | Có cần mã ổn định trong một mục đích không? |
| Báo cáo số liệu nhóm | Thống kê hoàn thành theo khóa | Có thể aggregate thay vì mã cấp người không? |
| Chống trùng khi nạp sự kiện | Nhận dạng cùng event qua retries | Có thể dùng event ID không gắn người? |
| Đáp ứng quyền xóa | Tìm dữ liệu của một chủ thể trong warehouse | Ai được phép giải mã/tra bảng và theo quy trình nào? |
| Chia sẻ dataset cho vendor | Bên ngoài đánh giá khóa học | Vendor cần liên kết người hay chỉ cần thống kê? |
| Nghiên cứu giữa hai bộ dữ liệu | Join tiến độ và chứng chỉ | Có thể join trong enclave thay vì phát mã chung? |
| Debug sự cố | Theo dấu lỗi cho account đã xác minh | Có thể dùng token giới hạn thời gian/vụ việc? |

**Câu hỏi đầu tiên không phải “nên dùng SHA-256 hay UUID?” mà là “có cần giữ khả năng liên kết tới một người không?”** Nếu không, thiết kế aggregate/minimization hoặc loại bỏ định danh có thể phù hợp hơn.

## 5. Hình dung ba vùng tin cậy

~~~mermaid
flowchart LR
    subgraph S["Vùng nguồn có danh tính"]
      U["Identity / Account service"]
      P[("PII source")]
    end
    subgraph T["Vùng mã hóa giả danh / Token Vault"]
      V["Tokenization service"]
      M[("Mapping table + secrets")]
      A["Authorized re-link workflow"]
    end
    subgraph D["Vùng xử lý giảm định danh"]
      W[("Analytics warehouse")]
      BI["BI / Statistical computation"]
    end
    U --> V
    P --> V
    V --> M
    V -->|"token + minimized attributes"| W
    W --> BI
    A -->|"approved scoped lookup"| V
    V -.->|"restricted result"| A
~~~

### Luồng đúng hướng

1. Vùng nguồn biết người và chỉ gửi những trường cần cho hoạt động.
2. Tokenization service xác định **mục đích, tenant và không gian mã**.
3. Bảng ánh xạ nằm ở vùng tin cậy tách biệt, được mã hóa và phân quyền.
4. Warehouse nhận mã và các thuộc tính tối thiểu; không nhận bảng liên kết hay khóa bí mật.
5. Khi có nhu cầu liên kết ngược hợp lệ, một workflow riêng xác minh quyền, mục đích và phạm vi.
6. Việc tra cứu được kiểm soát và ghi audit tối thiểu, không xuất danh sách đầy đủ mã↔người.

### Một sơ đồ đẹp không đủ

Nếu database warehouse có quyền query xuyên vùng qua một service account hoặc developer lấy được secret trong CI logs, việc “tách bảng” về mặt sơ đồ chưa bảo vệ thực chất. **Trust boundary phải được kiểm soát bằng IAM, network, encryption/key custody, audit và vận hành**.

## 6. “Mã thay thế” phải có những thuộc tính nào?

Một mã tốt phụ thuộc mục đích, nhưng thường cần:

- **Không trực tiếp mang định danh gốc:** Tránh đưa tên, email, ngày sinh, số điện thoại vào token.
- **Khó đoán khi cần:** Dùng nguồn ngẫu nhiên mật mã phù hợp; không dùng bộ đếm nếu mã bị lộ và suy đoán gây rủi ro.
- **Đủ không gian mã:** Xác suất trùng thấp khi phát hành số lượng lớn; luôn có kiểm tra uniqueness.
- **Đúng phạm vi liên kết:** Không chia sẻ một mã toàn cục cho tất cả purpose, tenant và vendor nếu không có nhu cầu đã đánh giá.
- **Có vòng đời:** Phát hành, active, rotate, revoke, expire, xóa mapping theo nghĩa vụ.
- **Có khả năng xử lý thay đổi:** Email đổi, account gộp/tách, subject khác có cùng thông tin liên hệ.
- **Tách khỏi token xác thực:** Token phân tích dữ liệu không phải bearer token cấp quyền hoặc mật khẩu.
- **Có đường hỗ trợ quyền chủ thể:** Có thể tìm dữ liệu liên quan trong phạm vi được duyệt hoặc chứng minh xử lý thay thế phù hợp.

### Một ví dụ đơn giản

`lrn_8V6hNRyN19byPWc5` là mã minh họa. Tiền tố `lrn_` chỉ nhóm namespace, **không phải bằng chứng an toàn mật mã**. Giá trị token thực cần từ nguồn sinh phù hợp, độ dài hợp lý theo quy mô và kiểm tra trùng; tránh nhúng tenant ID nhạy cảm hoặc thông tin liên quan người vào phần có thể đọc.

## 7. Phân loại mã theo phạm vi và tính ổn định

| Loại token | Độ ổn định | Hữu ích cho | Rủi ro |
| --- | --- | --- | --- |
| Per-event | Mỗi sự kiện một mã | Dedupe event, không cần profile | Không tự hỗ trợ phân tích hành trình |
| Per-session | Ổn định trong phiên | Đo luồng tương tác ngắn | Dữ liệu thời gian/vị trí có thể liên kết |
| Per-purpose | Ổn định trong một mục đích | Analytics không trộn marketing | Mapping có thể nối các dataset cùng mục đích |
| Per-tenant | Tách không gian theo tenant | Multi-tenant isolation | Có thể link trong tenant |
| Per-recipient | Token riêng cho vendor | Giảm linkability giữa bên nhận | Quản lý nhiều mapping và deletion khó hơn |
| Per-campaign | Token riêng chiến dịch | Giới hạn thời gian và mục đích | Có thể liên kết qua thuộc tính khác |
| Long-lived global | Chung trong mọi hệ thống | Join dễ | **Theo dõi chéo mục đích, tăng thiệt hại khi lộ** |

### Lựa chọn có chủ đích

Nếu mục tiêu là tỷ lệ hoàn thành từng khóa theo tháng, có thể cần token ổn định trong cửa sổ phân tích nhưng không cần mã dùng chung với marketing. Nếu chỉ cần tổng số lượt, không nên phát hành stable per-person token vì sự tiện lợi của SQL JOIN.

## 8. Token ngẫu nhiên có bảng ánh xạ (vault-backed)

### Cách hoạt động

1. Xác định subject qua khóa nội bộ đáng tin, không dùng email thô làm primary key nếu giá trị có thể đổi.
2. Xác định namespace: tenant, purpose, recipient, version.
3. Sinh token ngẫu nhiên với nguồn mật mã phù hợp.
4. Ghi atomically một ánh xạ có unique constraints; xử lý collision và concurrent requests.
5. Trả token cho hệ thống được phép; không trả identity gốc kèm theo.
6. Khi có yêu cầu hợp lệ, vault tra cứu trong phạm vi và thực hiện policy gate trước khi trả liên kết.

### Ưu điểm

- Không thể tính ngược identity từ token nếu không có mapping hoặc nguồn phụ có thể liên kết.
- Có thể tạo token khác nhau cho cùng subject theo tenant/recipient/purpose.
- Có thể thu hồi hoặc thay token mà không đòi đổi email/ID nguồn.
- Không cần chuyển secret tạo token cho những bên chỉ dùng token.

### Chi phí

- Phải vận hành bảng ánh xạ có sẵn, nhất quán, bảo mật và chịu tải.
- Thất lạc mapping có thể làm mất khả năng đối chiếu quyền; lộ mapping có thể làm lộ danh tính hàng loạt.
- Cần transaction để tránh double issuance hoặc collision.
- Cần giữ liên kết giữa token cũ/mới đúng scope trong rotation.
- Khi xóa mapping trước khi xử lý dữ liệu downstream, có thể không còn biết phải xóa token nào.

## 9. Mã dẫn xuất có khóa (HMAC): khi nào phù hợp?

Một thiết kế có thể tính token deterministically:

\[
t = \mathrm{HMAC}_{K}( \text{domain} \parallel \text{canonical\_subject\_ref} )
\]

Ở đây `domain` cần mã hóa rõ namespace, tenant, purpose, recipient, key version hoặc yếu tố khác theo thiết kế. Phải có cách mã hóa có độ dài/tách trường không nhập nhằng; ký tự nối chuỗi đơn giản thiếu phân định có thể tạo va chạm logic.

### Ưu điểm

- Khi có cùng input và secret, có thể tái tạo cùng token mà không cần một mapping cho mọi issuance.
- Hữu ích cho một số pipeline join/dedup được phép nếu secret được giữ kín.
- Có thể triển khai quy tắc namespace thống nhất.

### Rủi ro và giới hạn

- Cùng input + key + domain tạo cùng token: **liên kết được qua các bộ dữ liệu dùng cùng scope**.
- Lộ key cho phép thử đoán trên không gian input biết trước, chẳng hạn email hoặc ID tuần tự.
- Không tự chứng minh một mã là anonymous; metadata/hành vi có thể tái nhận diện.
- Rotation key có thể đổi mọi token, ảnh hưởng lịch sử join và DSAR.
- Nếu input là email/phone, phải xử lý chuẩn hóa, thay đổi giá trị và key guessing; tốt hơn thường dùng **stable internal subject reference** trong vùng tin cậy.
- Không có bảng ánh xạ không tự giải quyết cách tìm dữ liệu của người dùng sau khi source ID đã bị xóa.

### Chọn hướng nào?

HMAC có thể phù hợp cho **linking giới hạn scope** khi có key management tốt và chính sách rõ. Nếu cần cấp token riêng per-recipient, thu hồi từng token và hỗ trợ ánh xạ hai chiều có kiểm soát, vault-backed random token thường đơn giản hơn về mặt quyền truy cập — đổi lại chi phí vận hành và rủi ro của kho mapping.

## 10. Vì sao hash email/số điện thoại thông thường là sai lầm phổ biến?

Một số điện thoại có không gian tìm kiếm hữu hạn; email trong doanh nghiệp/trường học có thể nằm trong danh sách công khai hoặc có pattern dự đoán được. Người tấn công có thể:

1. Lấy một tập giá trị đoán được.
2. Dùng cùng phép hash công khai cho từng giá trị.
3. Đối chiếu digest với dataset bị lộ.
4. Nhận diện hoặc nối hoạt động của một người.

### Salt có đủ không?

Salt ngẫu nhiên và riêng cho record có thể chống việc hash bằng cùng digest, nhưng có thể **phá nhu cầu join ổn định** và cần bảo vệ/thiết kế riêng. Salt công khai không biến identifier không gian nhỏ thành bí mật. HMAC với secret cho trường hợp cần xác định lại có tính chất khác, nhưng **quản trị key và dữ liệu phụ vẫn là vấn đề**.

### Bốn sai lầm cần tránh

- Dùng `SHA256(email)` và ghi nhãn `anonymous_user_id`.
- Dùng `MD5(phone)` vì “ngắn, tiện”.
- Đưa secret HMAC vào repository, notebook hoặc dashboard để analyst tự tạo mã.
- Dùng cùng HMAC key/domain cho CRM, marketing, support và learning analytics chỉ vì dễ join.

**Nguyên tắc:** Dùng hàm băm mạnh hay HMAC tốt không tự quyết mục đích, quyền hoặc rủi ro suy luận từ thuộc tính còn lại.

## 11. Encryption, format-preserving encryption và tokenization không phải cùng một việc

Mã hóa đối xứng bảo vệ bí mật của dữ liệu khi khóa không bị lộ. Mã thay thế ngẫu nhiên giúp **thay một định danh bằng giá trị tham chiếu**, còn việc liên kết ngược được quản lý bằng bảng. Hai cách có thể bổ trợ nhau: mapping vault phải được mã hóa phù hợp, nhưng mã hóa bảng không tự thay IAM.

| Phương pháp | Bên nhận có thể nhìn thấy | Có thể đảo? | Vấn đề chính |
| --- | --- | --- | --- |
| Random token + secure mapping | Token ngẫu nhiên | Khi qua mapping được phép | Vault, quyền truy cập, vòng đời |
| HMAC có khóa và domain | Digest xác định | Không giải mã; có thể tính lại/so khớp nếu biết input/key | Secret, linkability, rotation |
| Encryption ngẫu nhiên đúng thiết kế | Ciphertext, nonce/tag | Có key phù hợp | Key, key scope, metadata, giải mã đúng nơi |
| Deterministic encryption | Cùng plaintext có thể cho ciphertext giống nhau | Có key phù hợp | Lộ mẫu lặp/tần suất |
| Format-preserving encryption | Chuỗi có định dạng tương tự input | Có key phù hợp | Rủi ro do domain nhỏ/giữ format, tính phù hợp thuật toán |
| Masking/truncation | Một phần giá trị bị che | Có thể qua nguồn khác | Có thể vẫn nhận diện |

### Tránh nhầm “format-preserving” với bảo vệ tuyệt đối

Một số hệ thống cần giữ định dạng mã khách hàng có độ dài cố định, nên nghĩ đến format-preserving encryption. Nhưng nếu không gian giá trị nhỏ, còn metadata hoặc mã được lặp lại, **format-preserving không làm rủi ro biến mất**. Không tự thiết kế thuật toán hoặc chọn encryption deterministic cho identifier nhạy cảm nếu chưa có threat model và kiểm tra chuyên môn.

### Mã không phải credential

Một `subject_token` dùng cho thống kê **không được mặc nhiên trao quyền truy cập hồ sơ**. Không chấp nhận token analytics như bằng chứng xác thực người dùng: đó là lỗi authorization độc lập với việc token khó đoán.

## 12. Bảng liên kết (mapping/crosswalk) cần chứa gì?

Bảng liên kết là cầu nối giữa định danh nội bộ đã xác minh và mã giả danh được phát hành. Tùy kiến trúc, bảng có thể dùng **reference tới identity vault** thay cho email/phone thô để giảm dữ liệu nhạy cảm tập trung.

### Trường gợi ý

| Thuộc tính | Mục đích | Kiểm soát |
| --- | --- | --- |
| `mapping_ref` | Định danh bản ghi ánh xạ | Không chứa PII |
| `subject_ref` | Khóa nội bộ có thẩm quyền | Không tin từ client tùy ý |
| `tenant_ref` | Ngữ cảnh của chủ thể | Tách tenant, không gian định danh |
| `purpose_ref` | Mục đích phát hành mã | Kiểm tra policy trước cấp/tra |
| `recipient_ref` | Bên nhận được phép | Không tự tái sử dụng mã cho bên khác |
| `token_namespace` | Miền ổn định/linking | Không tái cấp từ miền sai |
| `token_value` | Mã thay thế | Unique theo miền, kiểm tra entropy |
| `token_version` | Version/rotation | Chặn dùng mã cũ không được phép |
| `state` | ACTIVE, REVOKED, RETIRED, EXPIRED | Hỗ trợ lifecycle |
| `issued_at` | Thời điểm cấp | Metadata không đủ cho thời hạn pháp lý |
| `expires_at` | Mốc kết thúc khi có rule | Không tự dùng TTL chung |
| `source_version` | Phiên bản identity mapping | Phát hiện thay đổi/merge/split |
| `policy_version` | Quyết định/điều kiện áp dụng | Review khi thay đổi mục đích |
| `evidence_ref` | Tham chiếu audit tối thiểu | Không ghi identity thô vào log |

### Tại sao không dùng email làm khóa mapping chính?

Email có thể thay, chuyển nhượng, tồn tại ở nhiều nguồn và thậm chí thuộc mailbox chung. Một subject có thể có nhiều email; một email ở hai thời điểm có thể liên quan hai người khác nhau. **Lấy email làm subject primary key** làm tăng nguy cơ gộp sai hoặc thực hiện quyền sai người.

### Phải xác định cardinality

- Một subject có thể có nhiều token theo purpose/recipient/version.
- Một token active trong một namespace thường phải ánh xạ tới **đúng một record mục tiêu theo contract**.
- Một subject có thể có nhiều account/tenant relationships, nhưng không tự gộp nếu chưa đủ bằng chứng.
- Nếu muốn token thay đại diện cho **household, tổ chức hoặc nhóm**, không được gọi nó là mã của một cá nhân duy nhất.

## 13. Ví dụ lược đồ SQL cho mapping vault

Lược đồ sau nhằm thể hiện cấu trúc và ràng buộc. **Không chạy trực tiếp trong production**: cần chọn database, transaction, partition, encryption, audit, ACL, retention và quy trình key/identity thực tế.

~~~sql
-- Pseudocode SQL theo phong cách PostgreSQL; không chứa thông tin thật.
CREATE TABLE token_mapping (
    mapping_ref          UUID PRIMARY KEY,
    tenant_ref           TEXT NOT NULL,
    subject_ref          TEXT NOT NULL,
    purpose_ref          TEXT NOT NULL,
    recipient_ref        TEXT NOT NULL,
    token_namespace      TEXT NOT NULL,
    token_value          TEXT NOT NULL,
    token_version        INTEGER NOT NULL,
    source_version       BIGINT NOT NULL,
    policy_version       BIGINT NOT NULL,
    state                TEXT NOT NULL CHECK (
        state IN ('ACTIVE', 'REVOKED', 'RETIRED', 'EXPIRED')
    ),
    issued_at            TIMESTAMPTZ NOT NULL,
    expires_at           TIMESTAMPTZ,
    evidence_ref         TEXT,
    CHECK (expires_at IS NULL OR expires_at > issued_at)
);

-- Ngăn một token được gán cho nhiều subject trong cùng không gian.
CREATE UNIQUE INDEX ux_token_namespace_value
ON token_mapping (token_namespace, token_value);

-- Mô hình một token ACTIVE cho một subject trong mỗi miền/version.
-- Nếu nghiệp vụ cho phép nhiều token đồng thời thì thay bằng contract rõ.
CREATE UNIQUE INDEX ux_subject_active_scope
ON token_mapping (
    tenant_ref, subject_ref, purpose_ref,
    recipient_ref, token_namespace, token_version
)
WHERE state = 'ACTIVE';

-- KHÔNG cấp SELECT/UPDATE/DELETE rộng cho tài khoản analyst.
-- Mọi truy cập thực tế nên qua service policy gate và IAM phù hợp.
~~~

### Những thứ lược đồ không tự giải quyết

1. `subject_ref` vẫn có thể là dữ liệu cá nhân; cần bảo vệ riêng.
2. Một unique index không xác minh được subject_ref là đúng người.
3. `token_namespace` phải được tạo có quy tắc, không lấy string tùy ý từ client.
4. Lưu cùng schema với warehouse có thể làm thất bại mục tiêu “giữ thông tin bổ sung riêng”.
5. Người có DBA/cloud admin quyền rộng vẫn là actor có rủi ro; cần kiểm soát quyền đặc biệt, audit và phân tách trách nhiệm.
6. Index có thể tồn tại ở replica, backup, export và log; bảo vệ toàn bộ lifecycle.
7. Không dùng `ON DELETE CASCADE` tùy tiện khi một record mapping có quan hệ với case/hold cần giữ.

## 14. Cấp mã đồng thời: collision, retry và idempotency

Hai request đến gần nhau có thể cùng muốn cấp token cho một subject/scope. Nếu worker đều “check chưa có rồi insert”, có thể tạo hai mapping active khác nhau.

### Quy trình an toàn hơn

1. Chuẩn hóa và **xác minh nguồn chủ thể/tenant/purpose** trước khi cấp mã.
2. Kiểm tra scope đã được phê duyệt và trạng thái policy hiện hành.
3. Bắt đầu transaction/atomic operation phù hợp.
4. Tìm mapping active trong scope, hoặc claim một khóa duy nhất.
5. Nếu chưa có, sinh token random từ CSPRNG hoặc scheme được duyệt.
6. Thêm record với unique constraints cho token và active subject scope.
7. Nếu collision token, **retry sinh mã mới** có giới hạn, ghi metadata tối thiểu.
8. Nếu đã có mapping hợp lệ do worker khác tạo, trả về cùng token trong phạm vi.
9. Commit rồi mới phát event cấp token hoặc dùng transactional outbox.
10. Kiểm tra issuance/tracking không log identity/token pair ra kênh rộng.

### Token collision khác subject collision

- **Token collision:** Hai lần sinh ngẫu nhiên trùng giá trị; xử lý bằng unique constraint và retry.
- **Identity collision:** Hai người bị gộp làm một do `subject_ref` sai hoặc trùng email; **không sửa bằng sinh token mới**. Cần điều tra data identity, chống xóa/đọc sai người.
- **Namespace collision:** Cùng token/value được tái dùng ở hai miền mà bên nhận không hiểu namespace; cần payload contract rõ.

### Retry không được làm mở rộng quyền

Một request idempotent có thể trả mã cũ, nhưng **nếu purpose hoặc recipient đã bị thu hồi** thì không được tự trả mã chỉ vì “đã có”. Mỗi lần cấp hoặc đọc mapping cần kiểm tra điều kiện hiện hành thích hợp.

## 15. Tách bảng ánh xạ khỏi dữ liệu được chia sẻ

### Ba tầng phân tách

**Tầng 1 — Vật lý/logic:** Vault lưu ở hệ thống, schema hoặc account độc lập, không bị replica/snapshot sang vùng analyst mà không review.

**Tầng 2 — Identity và quyền:** Chỉ service phát hành/tra có quyền mapping; analyst và recipient chỉ nhận token theo phạm vi.

**Tầng 3 — Tổ chức/quy trình:** Người có quyền phê duyệt re-identification khác người truy vấn dữ liệu phân tích khi cần; có logging, just-in-time access và review.

### Một bảng riêng trong cùng database có đủ không?

Không nhất thiết. Nếu role của BI vẫn có `SELECT` tới schema mapping, hoặc có quyền tạo view/join thông qua connection admin, sự “tách” này có thể chỉ là tên bảng. Cần kiểm tra **effective permissions**, credential scopes, service account, network path và data export.

### Một bảng mapping được mã hóa có đủ không?

Không, nếu nhiều người dùng có quyền giải mã, secrets lộ trong config hoặc ứng dụng tự động log mapping. Mã hóa là thành phần của defense-in-depth, không thay phân quyền purpose, review và hạn chế xuất.

## 16. Kiểm soát quyền truy cập tới mapping vault

| Actor | Nhu cầu hợp lý | Điều thường không cần |
| --- | --- | --- |
| Data analyst | Đọc dataset đã gắn token, chạy aggregate theo purpose | Đọc identity gốc hoặc toàn mapping |
| Application service | Xin token cho subject đã xác thực và hoạt động hợp lệ | Export danh sách mapping hàng loạt |
| Token vault service | Ghi/tra mapping theo policy | Quyền quản trị mọi hệ thống BI |
| DSAR/Privacy Operations | Tra scoped data khi quyền chủ thể được xác minh | Query tùy ý thông tin hàng triệu người |
| Security incident responder | Truy vết một số trường hợp có thẩm quyền | Re-identify hàng loạt không có case |
| DBA/SRE | Vận hành backup, availability, encryption | Xem plaintext mapping mặc định |
| Vendor | Dùng token được phép theo contract | Nhận key, bảng ánh xạ và token của recipient khác |

### Attribute-based controls có thể cần

Một lệnh detokenize nên kiểm tra:

- Người/workload gọi là ai và có còn quyền?
- Mục đích nào yêu cầu liên kết ngược?
- Case/transaction nào đã được phê duyệt?
- Token thuộc tenant, purpose, recipient và version nào?
- Đang truy vấn một subject hay export hàng loạt?
- Có legal hold/choice/retention hoặc hạn chế xử lý liên quan không?
- Có yêu cầu phê duyệt thêm với dữ liệu nhạy cảm hay quy mô lớn không?

### Least privilege là kiểm soát ở runtime

Role trong tài liệu chưa đủ. Kiểm tra cả policy khi vận hành, log truy cập, cloud IAM, network segmentation, query federation, data sharing với tài khoản khác và đường support admin.

## 17. Dịch vụ tái liên kết (re-identification/detokenization)

Một số hoạt động hợp lệ cần nối mã về người: giải quyết yêu cầu quyền, cập nhật sai sót, xử lý sự cố hoặc sửa record theo đúng chủ thể. **Không nên mở bảng mapping trực tiếp cho mọi nhóm chỉ vì các trường hợp này tồn tại.**

### Workflow đề xuất

1. Nhận một yêu cầu có actor/workload identity đã xác minh.
2. Kiểm tra mục đích, quyền và case reference có thẩm quyền.
3. Giới hạn token namespace, tenant, recipient, phiên bản, số lượng và thời gian.
4. Kiểm tra có thông tin bổ sung/hold/choice cần review không.
5. Tra mapping trong vùng tin cậy.
6. Trả **kết quả tối thiểu** đủ cho thao tác; có thể chỉ trả `subject_ref` tới service xử lý quyền thay vì email.
7. Ghi audit metadata, không ghi cặp `token↔PII` vào log.
8. Từ chối hoặc chuyển review nếu mapping xung đột, token hết hiệu lực hoặc scope sai.

### Dual control và break-glass

Đối với re-identification nhạy cảm, quy mô lớn hoặc khẩn cấp, có thể yêu cầu phê duyệt hai vai trò và quyền tạm thời. `break-glass` không được là một khóa admin dùng để né mọi kiểm soát; cần điều kiện, log, hậu kiểm và thời hạn.

### Không được trả identity qua lỗi

Kể cả khi truy vấn bị từ chối, thông báo lỗi không nên để lộ email hoặc token của người khác. Error response phải đủ cho xử lý kỹ thuật nhưng không trở thành kênh dò mapping.

## 18. Chính sách JOIN: liên kết được bao nhiêu là vừa?

**Một token ổn định là một khóa JOIN.** Nó có thể hữu ích cho nghiệp vụ, nhưng cũng tạo khả năng nối dữ liệu khi người dùng không thấy tên.

### Ví dụ

~~~sql
-- Hai bộ dữ liệu giả cùng purpose và phạm vi đã được phê duyệt.
SELECT
    p.course_ref,
    COUNT(DISTINCT p.learner_token) AS learners,
    AVG(CASE WHEN c.completed THEN 1.0 ELSE 0.0 END) AS completion_rate
FROM progress_tokenized p
JOIN completion_tokenized c
  ON p.purpose_namespace = c.purpose_namespace
 AND p.learner_token = c.learner_token
WHERE p.purpose_namespace = :approved_learning_purpose
GROUP BY p.course_ref;

-- Không có JOIN tới token_mapping hoặc identity source.
-- Còn phải đánh giá nhóm nhỏ, quyền query và mục đích cụ thể.
~~~

### Những câu hỏi phải trả lời

- JOIN có cần ở cấp cá nhân hay chỉ cần aggregate?
- Mục đích của hai dataset có cho phép dùng chung mã không?
- Ai có quyền truy vấn các dataset tương ứng?
- Stable token sống trong bao lâu, qua những mốc nào?
- Có thể suy ra danh tính từ lịch học, chứng chỉ hiếm, vị trí hay event timestamps không?
- Có cho phép xuất user-level rows ra CSV hoặc chia sẻ cho vendor không?

### Chặn liên kết chéo mục đích

Nếu marketing và học tập có token khác nhau, analyst không tự nối hai nhóm bằng token. Nhưng họ **vẫn có thể join qua thuộc tính phụ**: chính xác giờ đăng nhập, lớp hiếm, ngày sinh, thiết bị hoặc số đo liên tục. Cần cả rào cản dữ liệu và rào cản query/recipient.

## 19. Rủi ro tái nhận diện từ dữ liệu phụ (quasi-identifiers)

Một mã ngẫu nhiên khó đoán không cứu được dataset nếu các cột còn lại đủ để tìm người.

### Ví dụ giả lập

Một lớp có 12 học viên. Chỉ một người hoàn thành khóa vào 02:17 sáng và tham gia hoạt động cuối cùng ở một địa điểm hiếm. Nếu có thông tin công khai về hành vi đó, dataset gắn mã bất kỳ vẫn có thể suy ra người.

### Các nguồn thông tin phụ

| Thuộc tính | Kịch bản liên kết |
| --- | --- |
| Timestamp độ chính xác cao | Khớp với lịch học, bài đăng công khai |
| Location nhỏ/điểm GPS | Xác định nhà/trường hoặc hành trình |
| Tuổi/ngày sinh | Kết hợp lớp, giới tính, khu vực |
| Tập khóa học hiếm | Nhóm chỉ một vài học viên |
| Browser/device fingerprint | Theo dõi qua session hoặc dịch vụ |
| IP và network metadata | Gắn với tổ chức, vị trí, dịch vụ |
| Free text | Tên người, địa điểm, câu chuyện cá nhân |
| Chuỗi sự kiện | Hành vi hiếm tạo “dấu vân tay” |
| Social/relationship graph | Quan hệ với một người đã được nhận diện |

### Biện pháp phù hợp

Giảm độ chính xác thời gian/vị trí, loại định danh ổn định không cần, threshold nhóm nhỏ, aggregate, hạn chế truy vấn lặp, kiểm tra suppression và phân quyền. Không hứa một ngưỡng nhóm duy nhất bảo đảm anonymity mọi nơi.

## 20. Đánh giá mức độ nhận diện thay vì gắn nhãn “anonymous” tự động

### Ba loại nguy cơ cần xem

1. **Singling out:** Có thể cô lập bản ghi của một người dù chưa biết tên.
2. **Linkability:** Có thể liên kết các bản ghi về cùng người hoặc nối sang dataset khác.
3. **Inference:** Có thể suy ra thông tin cá nhân nhạy cảm từ dữ liệu và nguồn phụ.

### Công cụ phân tích, không phải giấy chứng nhận

- `k`-anonymity mô tả kích thước nhóm theo quasi-identifiers được chọn, nhưng không tự chống mọi suy luận, thay đổi dữ liệu hoặc auxiliary information.
- Các khái niệm như `l`-diversity, `t`-closeness mở rộng một số khía cạnh rủi ro nhưng có giả định và giới hạn.
- Differential privacy có thể giảm rủi ro lộ thông tin cá nhân trong kết quả thống kê khi thiết kế đúng, có cơ chế kiểm soát **privacy budget** và phân tích phù hợp; nó **không tự làm cả database chứa mã giả danh thành anonymous**.
- Đánh giá bởi Privacy/Data/Security cần ghi mục đích, attacker model, nguồn dữ liệu phụ hợp lý, đường xuất và thời gian tồn tại.

### Quy tắc đặt nhãn

Không đặt tên dataset `fully_anonymized_users` chỉ vì đã bỏ hai cột. Nếu vẫn có token ổn định và bảng ánh xạ, cách diễn đạt phù hợp hơn thường là **pseudonymized personal data**, kèm giải thích ranh giới và biện pháp.

## 21. Multi-tenant: token không được mở đường sang dữ liệu tenant khác

Trong learning platform, mỗi trường học có thể dùng cùng `student_id=1042`. Nếu mọi tenant cùng tạo mã từ chuỗi `1042`, hai người khác nhau có thể nhận cùng token hoặc một người bị gộp sai.

### Quy tắc cần bảo vệ

- Subject resolution phải dựa vào **quan hệ tenant–identity đã xác minh**, không tin input client tự khai.
- Token namespace nên được ràng buộc tenant/context khi hoạt động cần tách các tenant.
- Unique constraints và API kiểm tra scope ngay khi phát hành, tra cứu và xóa mapping.
- Một user có mặt hợp lệ ở nhiều tenant có thể có các token khác nhau; không tự gộp quyền/xóa giữa các tenant.
- Nếu một giao dịch liên-tenant hợp lệ cần liên kết, phải có quyết định/role được phê duyệt, không dùng mã global mặc định.
- Token trong logs và payload phải đi kèm namespace/contract; không cho bên nhận suy sai phạm vi từ giá trị token trùng.

### Ví dụ gây lỗi

~~~text
Tenant A: student_id=1042 → HMAC(key, "1042") = T
Tenant B: student_id=1042 → HMAC(key, "1042") = T

Nếu dùng T làm khóa toàn cục: dữ liệu hai học viên có thể bị gộp.
~~~

Không chỉ thêm tiền tố `A-` vào mã rồi cho rằng vấn đề đã hết. Cần bảo đảm **actor có quyền ở tenant nào, namespace được kiểm soát và mapping đúng người**. Đường API phải lấy tenant đáng tin từ identity/contract, không từ một tham số tự do.

## 22. Linkability giữa mục đích, vendor và theo thời gian

### Một mã toàn cầu tiện cho kỹ thuật nhưng rủi ro cho người dùng

Nếu user token giữ ổn định trong analytics, marketing, support, quảng cáo và AI, một người có quyền truy cập nhiều dataset có thể dựng hồ sơ dài hạn ngay cả khi không có email.

### Thiết kế tách miền

| Miền | Ví dụ token | Được phép liên kết tới đâu? |
| --- | --- | --- |
| Learning analytics | `learn_tok_...` | Các hoạt động học đã phê duyệt |
| Support metrics | `sup_tok_...` | Theo dõi case trong mục đích hỗ trợ |
| Marketing | `mkt_tok_...` | Audience/chiến dịch đủ điều kiện |
| External vendor A | `va_tok_...` | Contract và phạm vi vendor A |
| Research project B | `rb_tok_...` | Mục đích nghiên cứu được review |

### Domain separation không chỉ là chữ trong tài liệu

Một dịch vụ có thể kiểm soát namespace qua policy server-side, secret tách biệt hoặc sinh token khác. **Không cho client tự gán purpose_id="learning"** để gọi token vault rồi yêu cầu token của mục đích khác.

### Sự liên kết vô tình

Hai bên nhận có token khác nhau vẫn có thể đối chiếu qua ngày giờ chính xác, địa điểm hoặc nội dung tự do. Do đó, việc tách token phải đi cùng **minimization, giới hạn trường, kiểm soát xuất và đánh giá khả năng suy luận**.

## 23. Chuẩn hóa định danh đầu vào: nhỏ nhưng dễ làm sai

Khi một thuật toán phát mã dựa trên input có thể thay đổi định dạng, cùng người có thể bị cấp hai mã:

| Input | Vấn đề có thể có |
| --- | --- |
| Email có chữ hoa/chữ thường | Quy tắc chuẩn hóa provider-specific không luôn giống nhau |
| Số điện thoại nội địa/quốc tế | Mã quốc gia, tiền tố, định dạng và tái phân bổ |
| Unicode trong tên | NFC/NFKC, dấu và thứ tự ký tự không tạo identity chắc chắn |
| ID có số 0 ở đầu | Phải giữ nguyên như identifier, không ép thành số |
| Timestamp trong ID | Múi giờ/sự kiện sửa có thể đổi giá trị |
| Ghép chuỗi không phân định | `ab|c` và `a|bc` có thể nhập nhằng khi nối sai |

### Nguyên tắc

**Tách identity resolution khỏi token generation.** Trước tiên, xác định một reference nội bộ có thẩm quyền; sau đó tokenization dựa trên reference đó và namespace rõ. Không quyết định cùng một người chỉ vì hai email sau khi lowercase giống nhau.

### Nếu cần mã hóa input có cấu trúc

Dùng encoding có ranh giới trường rõ, version hóa schema và có unit tests. Đối với HMAC, thay đổi cách encode đầu vào sẽ thay token của mọi subject; việc này là **migration có ảnh hưởng đến dữ liệu và quyền**, không chỉ refactor hàm tiện ích.

## 24. Thay đổi định danh nguồn, merge và split account

### Email đổi

Nếu mapping dựa vào stable subject reference, email đổi không nhất thiết thay token phân tích. Nhưng event sau đổi email cần liên kết chính xác với source subject đã được xác minh, không tự suy từ email mới.

### Merge account

Hai account được hợp nhất sau xác minh không có nghĩa mọi token đều tự gộp. Có thể cần:

1. Đánh giá bằng chứng hai account cùng một chủ thể.
2. Xác định tenant/purpose/recipient được phép gộp.
3. Ghi version của identity graph và mapping.
4. Quyết định xử lý token cũ, dữ liệu lịch sử và các dataset dẫn xuất.
5. Bảo vệ khỏi rò kết nối lịch sử từ purpose khác.
6. Kiểm tra DSAR, retention và legal hold tương ứng.

### Split account hoặc sửa mapping sai

Ngược lại, một link nhầm có thể gộp dữ liệu hai người. Khi tách, việc sửa một dòng mapping không đủ: đã có data joins, reports hoặc vendor nhận token không chính xác. Cần **incident/remediation scope**, sửa downstream, kiểm tra ảnh hưởng tới chủ thể khác và bằng chứng.

### Không sửa dữ liệu lịch sử tùy tiện

Việc gộp/tách có thể tác động tính đúng đắn của báo cáo; cần giải trình cả **tính toàn vẹn dữ liệu** và quyền riêng tư, không chọn bên này bằng cách phá bên kia.

## 25. Rotation, revoke, expire và reissue token

### Phân biệt các hành động

| Hành động | Ý nghĩa | Hệ quả |
| --- | --- | --- |
| Rotate token | Phát token mới trong phạm vi | Dữ liệu/history có thể cần chuyển đổi hoặc chặn liên kết |
| Rotate HMAC key | Đổi secret dẫn xuất mã | Token tính lại khác, join/version thay đổi |
| Revoke mapping | Không cho dùng/tra lại token theo policy | Bản copy token ở downstream vẫn có thể tồn tại |
| Expire token | Kết thúc thời hạn dùng theo contract | Không tự xóa mọi dữ liệu liên quan |
| Delete mapping | Loại liên kết trong vault | Có thể làm khó DSAR và xóa downstream nếu chưa hoàn tất |
| Reissue | Cấp mới sau review | Không tự khôi phục quyền/mục đích cũ |

### Chiến lược migration an toàn

1. Ghi lý do và phạm vi rotation, người phê duyệt, actor và thời điểm hiệu lực.
2. Kiểm kê hệ thống nào chứa token cũ (warehouse, stream, vendor, cache).
3. Tạo version mới trong vault/kho key trước khi chuyển.
4. Với giai đoạn song song, giới hạn **dual-read/dual-write** theo thời gian và mục đích.
5. Kiểm tra truy vấn JOIN, dedup, DSAR và deletion workflow.
6. Chặn token cũ khỏi phát hành/tra trái scope sau cutover.
7. Xử lý token/secret cũ và backup theo quy tắc retention/incident đã duyệt.
8. Đối chiếu các nơi và đóng migration bằng bằng chứng.

### Khi secret HMAC bị lộ

Đây không đơn thuần là đổi một chuỗi key. Cần đánh giá mã đã xuất, dữ liệu có thể bị đoán, hệ thống dùng key, khả năng liên kết history và quy trình incident; rotate mà giữ dataset cũ với token bị compromise có thể không giải quyết triệt để rủi ro.

## 26. Quyền chủ thể và việc xóa dữ liệu qua mã thay thế

Một chủ thể có thể yêu cầu truy cập, sửa, hạn chế, phản đối hoặc xóa theo luật áp dụng. Khi dữ liệu chỉ mang token:

1. Xác minh đúng người/đại diện theo quy trình.
2. Xác định account/subject references được kiểm chứng.
3. Tìm token theo đúng tenant, purpose, recipient, version.
4. Xác định dataset, derived data và bên nhận chứa token.
5. Phân biệt phần đủ điều kiện xóa với phần giữ hợp lệ theo retention/hold.
6. Thực thi tại từng nơi, có idempotency, chống replay và restore guard.
7. Đối chiếu kết quả per-location, gồm các nơi chỉ nhận token.
8. Xử lý token mapping theo vòng đời của chính mapping.
9. Ghi audit tối thiểu và phản hồi đúng phạm vi.

### Sai lầm: xóa mapping trước mọi thứ

Nếu xóa bảng ánh xạ ngay sau yêu cầu nhưng warehouse/vendor vẫn giữ event gắn token, tổ chức có thể **mất khả năng tìm đúng dữ liệu của người**. Cần thứ tự xử lý, retention của ledger và quyết định có thẩm quyền; không để mapping trở thành kho lưu mãi mãi.

### Sai lầm: mapping còn nên mọi dữ liệu có thể dùng tiếp

Một mã và bảng liên kết còn được giữ cho mục đích thực hiện quyền/xử lý sự cố không có nghĩa analyst được tiếp tục phân tích hồ sơ cho purpose đã kết thúc. **Lưu tối thiểu để quản trị** và **quyền xử lý nghiệp vụ** phải được tách.

## 27. Retention và backup của bảng liên kết

Bảng ánh xạ có thể là một nơi tập trung khả năng tái nhận diện — rủi ro thường cao hơn một phần dữ liệu bút danh riêng lẻ. Vì vậy phải xác định:

- Mục đích lưu bảng và trường cần giữ.
- Khi nào token không còn được dùng hoặc đã hết điều kiện.
- Quy tắc giữ phục vụ DSAR/record reconciliation/incident có căn cứ.
- Bản sao của mapping ở replica, backup, disaster recovery và export.
- Khả năng thu hồi hoặc phá hủy key theo scope.
- Ai được restore và điều gì xảy ra nếu restore tạo lại mapping đã revoked.
- Kiểm soát ở event pipeline để token cũ không được cấp/ghi lại trái chính sách.

### Restore guard cho mapping

Một snapshot cũ có thể khôi phục mapping đã bị revoked, hoặc phiên bản key mà tổ chức đã thu hồi. Sau restore phải **đối chiếu policy, revocation ledger, key state và identity graph mới** trước khi mở dịch vụ tra cứu.

### Không đặt một TTL chung

Một token per-session, per-marketing-campaign và một token hỗ trợ đối chiếu giao dịch có mục đích và điều kiện giữ khác nhau. Thời hạn cần liên kết với mục đích/nhu cầu thực, không tự đặt mọi mapping “giữ năm năm cho tiện”.

## 28. Logs và audit: đừng lộ bảng liên kết qua kênh phụ

Ngay cả khi vault an toàn, dữ liệu có thể rò từ:

- Debug log ghi `email → token` hoặc raw request body.
- Traces chứa identity, token, secret/key reference và query parameters.
- Exception stack hiển thị SQL bind values.
- Application metrics có token làm label cardinality cao.
- Support ticket/Slack/email đính kèm bảng mapping.
- CI/test artifacts và production dump chuyển sang staging.
- Backup/replica không cùng chính sách bảo mật.

### Audit đúng mục đích

Một sự kiện tra mapping có thể ghi:

| Trường | Nội dung |
| --- | --- |
| operation_ref | Mã tác vụ ngẫu nhiên |
| caller_ref | Workload hoặc role đã xác minh |
| purpose_ref | Mục đích đã được cấp quyền |
| token_namespace_ref | Miền mã, không cần token plaintext trong mọi log |
| case_ref | Nếu là tái liên kết phục vụ quyền/sự cố |
| decision | ALLOW, BLOCK, REVIEW |
| policy_version | Phiên bản quyết định |
| outcome | Thành công, lỗi, số lượng bị giới hạn |
| event_time | Thời gian đáng tin |

Không log định danh gốc, secret, token mapping pair hoặc full PII để “chứng minh tokenization hoạt động”. Audit cũng cần phân quyền, retention và chế độ bảo vệ theo mục đích.

## 29. Chia sẻ token cho vendor và chuyển dữ liệu xuyên biên giới

Một mã giả danh không làm dữ liệu tự động được phép gửi tới bất kỳ vendor nào. Cần xem:

| Câu hỏi | Ví dụ |
| --- | --- |
| Bên nhận là ai? | SaaS phân tích, AI API, vendor email, subprocessor |
| Purpose có đủ điều kiện? | Dịch vụ thống kê hay marketing riêng? |
| Dữ liệu còn khả năng nhận diện? | Stable token + thời gian + lớp hiếm |
| Có khả năng nối với nguồn ngoài? | Vendor giữ device ID hoặc dữ liệu từ khách hàng khác |
| Vendor có thể link qua nhiều client? | Dùng global user hash hoặc shared token |
| Ai có key/mapping? | Không gửi key hoặc vault dump nếu không có lý do/đánh giá đặc biệt |
| Onward transfer và nơi xử lý? | Log, backup, subprocessor và support |
| Vòng đời dữ liệu? | Retention, xóa, phản hồi quyền, offboarding |

### Thiết kế per-recipient token

Một cách giảm liên kết chéo vendor là dùng token khác nhau theo recipient và purpose. Nhưng **bên nhận vẫn có thể tái nhận diện qua nội dung và thuộc tính phụ**; cần minimization cả payload, không chỉ ID.

### Xóa bên nhận

Khi cần xóa, có thể gửi **external token đã được phát hành cho đúng vendor** qua kênh được bảo vệ, sau khi scope được xác minh. Không gửi email/giấy tờ của chủ thể chỉ để vendor dò token khi đã có mapping an toàn.

## 30. Data science, AI và feature store: rủi ro còn lại

Trong hệ thống ML, một token có thể xuất hiện ở:

- Training dataset và sample exports.
- Feature store online/offline.
- Embedding index và retrieval service.
- Model inference logs và prompt/response.
- Scoring output có token ổn định.
- Checkpoint, model artifact, đánh giá và notebook.

### Một token per-purpose vẫn có thể tạo hồ sơ

Feature store chứa `learner_token` với hành vi theo thời gian có thể cho suy ra sức khỏe, năng lực, tình trạng học hoặc thông tin khác ngay cả khi identity không hiện. Cần xem **mục đích, dữ liệu nhạy cảm suy luận, quyền truy cập, nhóm nhỏ và khả năng liên kết**.

### “Xóa token khỏi training table” chưa chắc đủ

Model có thể ghi nhớ hoặc cho phép suy luận về dữ liệu huấn luyện, tùy kiến trúc và dữ liệu. Không nói đã đáp ứng quyền/xóa toàn bộ chỉ vì xóa row khỏi feature store. Cần xem model version, retraining/unlearning có thể áp dụng, output/log/embedding và bằng chứng theo bối cảnh.

### Có nên tạo token theo học viên rồi gửi AI API?

Trước hết xem AI có cần biết mọi câu hỏi của một người nối thành hồ sơ dài hạn không. Nếu chỉ cần tóm tắt một ticket, token theo ticket hoặc bỏ định danh có thể phù hợp hơn; **stable person token là một lựa chọn có rủi ro**, không phải mặc định.

## 31. API contract cho dịch vụ cấp và tra token

Một dịch vụ tokenization nên **tách hoạt động cấp token** khỏi **liên kết ngược**, vì mức rủi ro và quyền truy cập khác nhau.

| Operation | Caller giả định | Input có thẩm quyền | Output tối thiểu |
| --- | --- | --- | --- |
| `issue_token` | Learning data pipeline | Verified subject_ref, tenant, purpose, recipient | Token + namespace + version |
| `resolve_subject` | Privacy Operations workflow | Case được duyệt, scoped token/version | Subject reference giới hạn |
| `get_tokens_for_subject` | DSAR/deletion coordinator | Verified subject, approved purposes/recipients | Các token refs cần xử lý |
| `revoke_token` | Authorized lifecycle workflow | Token/version, quyết định và scope | Trạng thái revocation |
| `rotate_scope` | Security/Data owner workflow | Approved namespace/version change | Kế hoạch và kết quả rotation |
| `get_audit_status` | Auditor được phân quyền | Case/operation reference | Outcome metadata, không chứa mapping thô |

### Quy tắc đối với request

1. Identity/service token có audience, issuer, expiry và scope phù hợp.
2. Tenant và subject đến từ nguồn đáng tin, không tin URL/query body tùy ý.
3. Purpose và recipient phải thuộc registry được duyệt.
4. `resolve_subject` yêu cầu quyền/case chặt hơn `issue_token`.
5. Rate limits, volume controls và phát hiện enumeration áp dụng cho các đường tra.
6. Output không bao gồm cặp raw email–token nếu caller chỉ cần subject reference.
7. API không bị biến thành dịch vụ *directory lookup* công khai bằng cách báo token nào tồn tại.
8. Mọi kết quả phải phản ánh phiên bản policy và trạng thái active/revoked.

### Không gắn quyền truy cập vào việc biết token

Nếu token có thể quan sát trong warehouse, **ai biết token cũng không tự có quyền gọi API lấy identity**. Service phải dựa vào caller identity + authorization + approved activity, không phải token như password.

## 32. Mẫu YAML: hợp đồng cấp mã thay thế

Mẫu bên dưới là **dữ liệu cấu hình đào tạo**, không phải token thực, dữ liệu cá nhân thật hoặc quyết định đã phê duyệt. `PENDING` nghĩa là chưa cho phép dùng production.

~~~yaml
tokenization_contract_id: "TOK-LEARNING-ANALYTICS-DEMO"
contract_version: 1
service_name: "SECURITY_DATA_PROTECTION_PRIVACY"
topic: "Mã thay thế và bảng liên kết"
owner:
  data: "Learning Data Steward"
  privacy_legal: "Privacy Office"
  security: "Platform Security"
  engineering: "Data Platform"
activity:
  activity_ref: "ACT-LEARNING-METRICS"
  purpose_ref: "P-LEARNING-METRICS"
  processing_conditions_review: "PENDING"
  subject_group: "learners"
  source_identity: "trusted-internal-subject-ref"
  tenant_context: "verified-tenant"
minimization:
  analytics_fields:
    - "learner_token"
    - "course_group"
    - "completion_state"
    - "coarse_event_period"
  forbidden_fields:
    - "email"
    - "phone"
    - "full_name"
    - "raw_ip_address"
    - "support_free_text"
token:
  strategy: "random-vault-backed"
  namespace_scope:
    - "tenant"
    - "purpose"
    - "recipient"
  entropy_and_encoding_review: "PENDING_SECURITY_REVIEW"
  namespace_version: 1
  stable_within_approved_scope: true
  allowed_cross_purpose_join: false
  allowed_cross_tenant_join: false
mapping_vault:
  location_ref: "PENDING"
  separate_from_analytics_store: true
  encryption_and_key_management_ref: "PENDING"
  identity_resolution_ref: "PENDING"
  database_role_review: "PENDING"
  backup_restore_control_ref: "PENDING"
  audit_metadata_only: true
  bulk_export_of_mapping: false
access:
  token_issuer_service: "PENDING"
  subject_resolver_service: "PENDING"
  detokenization_requires_approved_case: true
  enforce_tenant_and_purpose: true
  rate_and_volume_limits_ref: "PENDING"
  break_glass_review_ref: "PENDING"
lifecycle:
  issuance_and_collision_tests: "PENDING"
  token_rotation_plan_ref: "PENDING"
  revocation_and_reissue_plan_ref: "PENDING"
  retention_rule_ref: "PENDING"
  deletion_and_dsar_ref: "PENDING"
  restore_guard_ref: "PENDING"
downstream:
  warehouse_ref: "PENDING"
  vendor_refs: []
  derived_data_refs: []
  allowed_export_contracts_ref: "PENDING"
risk_assessment:
  threat_model_ref: "PENDING"
  linkage_risk_ref: "PENDING"
  auxiliary_data_review_ref: "PENDING"
  small_cohort_review_ref: "PENDING"
  residual_risks: []
verification:
  identity_and_scope_tests_ref: "PENDING"
  negative_tests_ref: "PENDING"
  data_flow_evidence_ref: "PENDING"
  owner_for_unknowns: "PENDING"
approval:
  data_owner: "PENDING"
  privacy_legal: "PENDING"
  security: "PENDING"
  deployment_status: "NOT_APPROVED_FOR_PERSONAL_DATA"
change_triggers:
  - "purpose_or_recipient_changes"
  - "identity_mapping_changes"
  - "token_algorithm_or_key_rotation"
  - "new_auxiliary_dataset_or_join"
  - "new_vendor_or_region"
  - "breach_or_reidentification_attempt"
  - "retention_or_rights_request_change"
~~~

### Vì sao hợp đồng này có nhiều hơn một dòng “hash=true”?

Kỹ thuật giả danh gắn với **mục đích, nhóm chủ thể, nơi sử dụng, khả năng liên kết, bảng ánh xạ, quyền, dữ liệu phụ, vòng đời và nơi nhận tiếp theo**. Không có những thông tin đó, developer có thể tạo token đúng về toán học nhưng không đáp ứng yêu cầu quản trị dữ liệu.

## 33. Giả mã TypeScript: cấp token và tra có kiểm soát

Đây là pseudocode theo phong cách Node.js. Các hàm `policy`, `mappingVault` và `audit` là giao diện giả định; không chạy trong production khi chưa có triển khai, kiểm thử mật mã, transaction, IAM và review.

~~~typescript
// Minh họa: CSPRNG và Base64URL cần thư viện/runtime hỗ trợ đúng.
import { randomBytes } from "node:crypto";

type SubjectScope = {
  trustedSubjectRef: string;
  trustedTenantRef: string;
  purposeRef: string;
  recipientRef: string;
  namespaceVersion: number;
};

type VerifiedCaller = {
  workloadRef: string;
  permissions: string[];
};

type IssuedToken = {
  token: string;
  namespaceRef: string;
  version: number;
};

function newOpaqueToken(): string {
  // 24 bytes = 192 random bits trước khi mã hóa, chỉ là ví dụ.
  return "lrn_" + randomBytes(24).toString("base64url");
}

async function issuePseudonym(
  caller: VerifiedCaller,
  scope: SubjectScope
): Promise<IssuedToken> {
  const intent = await policy.resolveTrustedIntent(caller, scope);
  if (!intent.allowed) throw new Error("NOT_AUTHORIZED");

  // Atomic transaction/unique constraints phải bảo vệ concurrent issuance.
  return mappingVault.transaction(async tx => {
    const old = await tx.findActiveForScope(intent);
    if (old) return old.publicTokenInfo();

    for (let attempt = 0; attempt < 4; attempt++) {
      const candidate = newOpaqueToken();
      const inserted = await tx.tryInsertUnique({
        intent,
        candidate,
        status: "ACTIVE"
      });
      if (inserted.ok) return inserted.publicTokenInfo();
      if (inserted.reason === "CONCURRENT_SCOPE_ISSUE") {
        const current = await tx.findActiveForScope(intent);
        if (current) return current.publicTokenInfo();
      }
      if (inserted.reason !== "TOKEN_COLLISION") {
        throw new Error("ISSUANCE_REVIEW_REQUIRED");
      }
    }
    throw new Error("TOKEN_ISSUANCE_UNAVAILABLE");
  });
}

async function resolveTokenForApprovedCase(
  caller: VerifiedCaller,
  caseRef: string,
  namespaceRef: string,
  token: string
) {
  const approval = await policy.checkScopedReidentification(
    caller, caseRef, namespaceRef
  );
  if (!approval.allowed) throw new Error("NOT_AUTHORIZED");

  const mapping = await mappingVault.findActiveToken(
    namespaceRef, token
  );
  if (!mapping || !approval.allowsMapping(mapping)) {
    await audit.recordMetadataOnly(caseRef, "DENIED_OR_NOT_FOUND");
    throw new Error("NOT_AVAILABLE_FOR_APPROVED_SCOPE");
  }

  await audit.recordMetadataOnly(caseRef, "SCOPED_RESOLUTION");
  // Không trả email hoặc full identity nếu workflow chỉ cần subject ref.
  return { trustedSubjectRef: mapping.trustedSubjectRef };
}
~~~

### Những điểm cần hoàn thiện

1. **Transactions:** Sau lỗi trùng/rollback, cần xử lý theo semantics thật của database; pseudocode chưa quản lý transaction savepoint hoặc retry ngoài transaction.
2. **Authz:** `resolveTrustedIntent` phải dùng nguồn tin cậy và policy có version; `scope` do caller cung cấp là yêu cầu, không phải quyền.
3. **Domain:** Namespace được canonicalize từ registry server-side, không từ string tự do.
4. **Collision:** CSPRNG không thay unique constraint; collision nên được retry có giới hạn và monitoring.
5. **Audit:** Không ghi token–identity pair vào logs.
6. **Reverse lookup:** Cần rate limits, chống enumeration, case validity, least privilege và kiểm tra policy hiện hành.
7. **Rotation:** Chưa mô tả dual-version migration hoặc revoke.
8. **Privacy:** Không tự coi token đã cấp là dữ liệu anonymous.

## 34. Ma trận threat model cho mã và bảng liên kết

| Kẻ tấn công/sự cố | Tài sản bị ảnh hưởng | Kịch bản | Biện pháp/điều tra |
| --- | --- | --- | --- |
| Analyst quá quyền | Mapping vault | Query JOIN mapping để lấy email | Tách quyền/vùng, policy gate, audit |
| Token vault key bị lộ | HMAC tokens | Đối chiếu giá trị đoán được | Secret manager/KMS, rotation, incident review |
| Vendor dùng nhiều dataset | Stable token | Link hồ sơ cùng người qua sản phẩm | Per-recipient/purpose namespace, minimization |
| Insider | Detokenization API | Liên kết ngược hàng loạt không có case | Case-bound authz, limits, approvals, alerts |
| Sự cố cloud snapshot | Vault backup | Bản backup chứa mapping/keys | Encryption/key custody, restricted backup |
| Dữ liệu phụ công khai | Pseudonymized warehouse | Match timeline hiếm | Giảm độ chính xác, aggregate, risk assessment |
| Sai identity merge | Subject mapping | Gộp hai người, xóa/tra nhầm | Trusted identity graph, conflict review |
| Cross-tenant bug | Token namespace | Hai người cùng local ID nhận một token | Tenant/context scope và tests |
| Race condition | Token issuance | Hai token active không nhất quán | Atomic issue/unique constraints |
| Log debug | Pair email–token | Người đọc log nhận diện lại | Structured logging, redaction, secret scanning |
| Lộ SQL exports | Mapping/PII | CSV vault ra laptop/email | Egress control, least privilege, monitoring |
| Policy drift | Scope/recipient | Token analytics được gửi sang quảng cáo | Contract registry, enforcement, review |
| Backup restore | Revoked mapping | Token cũ hoạt động trở lại | Restore guard, revocation ledger/version |
| DSAR workflow lỗi | Downstream token | Xóa mapping trước khi xóa event | Orchestrated deletion và reconciliation |
| Model memorization | Training artifacts | Tái tạo thông tin nguồn | ML privacy review, retention và mitigations |

### Đánh giá cả tác động nhóm

Nếu mapping vault bị lộ, không chỉ một chủ thể mà **toàn bộ nhóm người có token tương ứng** có thể bị nhận diện lại. Blast radius phụ thuộc phạm vi vault, quyền, key, retention và số dataset có thể liên kết.

## 35. Case study A — Learning analytics không cần email

### Bối cảnh

Một trường muốn theo dõi tỷ lệ tiếp tục học, hoàn thành và số lần tương tác trong các khóa. Product đề xuất gửi email, ngày sinh và từng lần click vào warehouse rồi dùng SHA-256 của email để “ẩn danh”.

### Thiết kế được đánh giá

| Thành phần | Thiết kế đề xuất |
| --- | --- |
| Nhu cầu | Phân tích tiến độ theo khóa/học kỳ |
| Dữ liệu trong analytics | `learner_token`, `course_ref`, trạng thái, thời gian đã làm thô |
| Identity source | Trusted internal learner reference, tenant |
| Tokenization | Random scoped token trong vault |
| Mapping | Tách khỏi warehouse, hạn chế truy cập |
| Cross-purpose | Marketing token khác hoặc không có stable token |
| Small cohorts | Suppression/aggregation theo phân tích rủi ro |
| Retention | Theo purpose của event, mapping và thống kê riêng |
| DSAR | Resolver có thẩm quyền tìm token liên quan và xử lý downstream |

### Những test quan trọng

1. Analyst không được query mapping.
2. Email gốc không xuất hiện trong analytics table, logs hoặc BI export.
3. Hai tenant cùng local learner ID không bị gộp.
4. Course group rất nhỏ không tự lộ danh tính qua báo cáo.
5. Khi token hết hạn/revoke, job/warehouse không tiếp tục dùng ngoài scope.
6. Khi có yêu cầu quyền đã xác minh, privacy workflow tìm được dữ liệu của đúng người mà không cho analyst biết identity.

### Điểm học tập

**Pseudonymization giảm việc phơi lộ định danh trực tiếp, còn anonymization cần đánh giá cả khả năng liên kết và suy luận.** Không gọi một bộ clickstream có stable token là vô danh chỉ vì đã băm email.

## 36. Case study B — Chia sẻ sự kiện với hai vendor khác nhau

### Bối cảnh

Nền tảng học dùng Vendor A để đo chất lượng bài giảng và Vendor B để gửi thông báo hành chính. Đội tích hợp muốn gửi cùng một `learner_global_hash` tới cả hai vì “không phải email”.

### Nguy cơ

- A và B có thể liên kết hành vi nếu hợp tác, bị sáp nhập hoặc dữ liệu bị rò.
- Một vendor có thể đã có IP, device ID, contact hoặc dữ liệu công khai bổ sung.
- Dữ liệu thông báo hành chính và dữ liệu phân tích học tập phục vụ hai mục đích khác nhau.
- Nếu dùng hash email không khóa, bên có email có thể thử tính lại.
- Một hoạt động thứ cấp của vendor có thể vượt hợp đồng/purpose ban đầu.

### Thiết kế phù hợp hơn

| Quyết định | Vendor A | Vendor B |
| --- | --- | --- |
| Mục đích | Metrics theo khóa | Thông báo theo nghiệp vụ |
| Dữ liệu | Aggregate hoặc scoped token + course group | Recipient reference và thông điệp cần thiết |
| Namespace | `metrics_vendor_a_v1` | `notify_vendor_b_v1` |
| Có bảng liên kết? | Vault nội bộ giữ nếu thật sự cần quyền/DSAR | Vault nội bộ hoặc external recipient mapping |
| Quyền tra ngược | Không mặc định | Không có quyền ngoài operation |
| Retention | Theo metrics contract | Theo notification lifecycle |
| Offboarding | Xóa/thu hồi theo phạm vi hợp đồng | Xóa recipient/event theo scope thích hợp |

### Kiểm thử

1. Cùng subject được cấp token khác nhau theo recipient.
2. Vendor A không thể đưa mã của mình tới API B để tra hồ sơ.
3. Vendor không nhận identity key/HMAC secret/mapping dump.
4. Dữ liệu thời gian, thiết bị, nhóm khóa học vẫn được đánh giá về khả năng liên kết.
5. DSAR workflow tìm đúng external tokens của từng vendor khi được phê duyệt.

**Bài học:** Không dùng “một hash chung cho cả công ty” như giải pháp privacy mặc định. Khả năng JOIN được mở rộng phải là **quyết định có mục đích và phạm vi**, không phải tình cờ của thuật toán.

## 37. Case study C — HR analytics với nhiều pháp nhân và người phụ thuộc

### Bối cảnh

Một tập đoàn có nhiều pháp nhân. HR analytics nhận lương, hiệu suất, lịch đào tạo, vắng mặt và thông tin người phụ thuộc. Các đơn vị dùng mã nhân viên cục bộ có thể trùng, một người từng chuyển pháp nhân và có hợp đồng trước đây.

### Điểm khó

- Mã nhân viên `E-017` ở công ty A có thể là người khác với `E-017` ở B.
- Một người làm việc ở nhiều tổ chức/đơn vị có quan hệ khác nhau theo thời điểm.
- Dữ liệu HR có thể chứa nhóm thông tin nhạy cảm hoặc giúp suy luận nhạy cảm.
- Người phụ thuộc không nên bị gộp làm “cùng chủ thể” với người lao động.
- Stable token xuyên nhiều đơn vị tạo khả năng profiling và thay đổi phạm vi sử dụng.

### Thiết kế

1. Quản trị **subject graph** gồm employee/person reference, employment relationship, legal entity và effective dates.
2. Xác minh trường hợp được phép liên kết giữa các pháp nhân/mục đích.
3. Token theo scope phù hợp; không tự dùng ID cục bộ để tạo mã global.
4. Phân quyền HR/Payroll/Training theo hoạt động, không mở toàn vault cho analyst.
5. Giảm trường dữ liệu, group nhỏ và thời gian chính xác trong báo cáo.
6. Quản lý dữ liệu người phụ thuộc với quan hệ và quyền riêng; không suy từ employee token.
7. Xem quy tắc retention, DSAR và chuyển dữ liệu cho vendor theo hoạt động.
8. Có lịch review khi nhân viên chuyển công ty, nghỉ việc, đổi ID hoặc identity link bị sửa.

### Negative test

Tạo hai employee giả ở hai pháp nhân có cùng local ID. Hệ thống không phát cùng mã trong namespace đáng lẽ tách biệt, không gộp dữ liệu và không xóa nhầm hồ sơ người còn lại. Thử thêm tình huống employee A chuyển pháp nhân được phép và tình huống B trùng ID nhưng khác người.

**Bài học:** Bảng liên kết không chỉ là map `employee_id → random_string`; nó phải mô hình hóa **mối quan hệ, thời gian, quyền và nguồn tin cậy**.

## 38. Case study D — Lộ bảng liên kết và sự cố nhận diện lại

### Bối cảnh

Một notebook được commit nhầm có chứa CSV `subject_ref, token_value, email`. Đồng thời, dataset phân tích chứa token ổn định và những sự kiện nhạy cảm. Người đọc repository không có quyền vault nhưng giờ có thể nối token về người.

### Rủi ro

| Vấn đề | Tác động |
| --- | --- |
| Bảng ánh xạ lộ | Người có dataset bút danh có thể tái nhận diện |
| Stable tokens qua nhiều nguồn | Thiệt hại lan ra nhiều dịch vụ/dataset |
| CSV sao chép | Có thể ở clone, CI artifact, caches, support ticket |
| Key nằm chung | Có thể tiếp tục tạo/tra thêm token |
| Audit thiếu | Không biết ai đã đọc hoặc tải xuống |
| Token rotation chưa có | Khó giới hạn hậu quả và khắc phục |

### Runbook khái quát

1. **Contain:** Dừng chia sẻ/tải dữ liệu có nguy cơ; khóa quyền repo/artifact theo phạm vi.
2. **Xác định:** Những cặp định danh nào lộ, token thuộc những purpose/recipient và kỳ thời gian nào?
3. **Thu hồi/rotation:** Xem hiệu lực của token, secret và mapping; không mặc định đổi token là xóa dữ liệu đã bị sao chép.
4. **Truy vết:** Kiểm tra repository history, CI output, các bản sao artifact và đường phân phối được phép.
5. **Đánh giá ảnh hưởng:** Dữ liệu nào có thể nối, độ nhạy, nhóm chủ thể, vendor và thời gian?
6. **Privacy/Legal:** Quyết định nghĩa vụ thông báo/báo cáo theo luật áp dụng và chứng cứ thực tế.
7. **Khắc phục:** Tách vault, kiểm tra effective permissions, logging, export controls và secret hygiene.
8. **Theo dõi:** Phát hiện truy vấn detokenization bất thường, dataset bị sử dụng sai và residual risk.
9. **Ngăn tái diễn:** Test bảo mật repository/CI, policy-as-code và review dataset export.

### Những điều không nên tuyên bố

- “Token không có tên nên không có lộ dữ liệu cá nhân.”
- “Đã xóa commit là chắc chắn mọi clone đều biến mất.”
- “Đổi khóa HMAC là người khác không nhận diện được các dataset bị lộ trước đây.”
- “Mọi dữ liệu đã tự trở thành anonymous sau khi xóa bảng map.”

**Bài học:** Bảng liên kết có thể là một tài sản rủi ro cao. Khi mapping lộ, phải đánh giá **cả dữ liệu bút danh mà mapping có thể giải thích**.

## 39. Vận hành: lifecycle, monitoring và sự cố mapping

### 39.1. Những kiểm tra vận hành thường kỳ

| Mục kiểm tra | Câu hỏi |
| --- | --- |
| Mapping growth | Có token phát không giới hạn vì retry hoặc namespace lỗi không? |
| Vault access | Có actor nào tra mapping ngoài scope hay bulk lookup bất thường? |
| Policy drift | Có purpose/recipient mới dùng token cũ không? |
| Key/secret state | Khóa có owner, rotation, revoke và backup phù hợp? |
| Data map | Có warehouse, API, log, vendor mới nhận token không? |
| Retention | Token/mapping hết purpose đã được review và xử lý chưa? |
| Identity conflict | Có cùng mapping cho hai người hoặc cross-tenant join bất thường? |
| DSAR readiness | Resolver có tìm đúng token theo subject và version không? |
| Backup restore | Restore có làm token revoked hoạt động lại không? |
| Re-identification review | Quyền và lý do tra ngược còn cần/được phê duyệt không? |

### 39.2. Chỉ số gợi ý

| Chỉ số | Dùng để phát hiện | Không chứng minh |
| --- | --- | --- |
| % token issuance có approved scope | Lỗ hổng chính sách | Mỗi scope đã được đánh giá đầy đủ |
| Số detokenization bị chặn | Truy vấn sai hoặc lạm dụng | Không có đường bypass khác |
| Số token namespace global còn hoạt động | Rủi ro nối chéo | Mọi local token đều an toàn |
| Số case identity conflict | Lỗi subject mapping | Không còn xung đột chưa phát hiện |
| Token collision/issuance retry rate | Entropy, concurrency, lỗi service | Token tạo ra là anonymous |
| % vendor dùng per-recipient namespace | Giới hạn cross-vendor linking | Không thể link qua thuộc tính khác |
| Số vault exports | Rủi ro rò mapping | Không có bản copy ngoài inventory |
| % DSAR mappings reconciled | Khả năng hỗ trợ quyền | Vendor đã xóa toàn bộ |
| Số key quá hạn review | Key lifecycle hygiene | Key mới tự ngăn re-identification |
| Small-cohort/query-risk findings | Rủi ro suy luận | Có một threshold đạt là đủ mọi phân tích |

### 39.3. Khi vault không khả dụng

Không tự fallback sang ghi email plaintext vào warehouse hoặc sinh mã bằng `SHA256(email)` không khóa để “tạm chạy”. Tùy hoạt động có thể dùng queue tối thiểu, ngừng phần analytics hoặc degraded mode đã được review. Cần khôi phục vault theo tiêu chuẩn availability, không mở bypass privacy.

### 39.4. Khi hai mã bị nghi ánh xạ sai

Tạm dừng việc mở rộng liên kết, xác định phạm vi nguồn–đích và lịch sử mapping; chuyển Data/Privacy review. Không âm thầm xóa một trong hai mã vì có thể đã có dữ liệu/nghĩa vụ của người khác.

## 40. RACI: ai quyết định mục đích và ai bảo vệ bảng liên kết?

RACI: **R = thực hiện, A = trách nhiệm cuối với nhiệm vụ, C = tham vấn, I = được thông tin**. Cần tách quyết định pháp lý/kinh doanh/kỹ thuật thành hàng riêng trong quy trình chính thức; tránh hai người cùng `A` cho một quyết định.

| Công việc | Product/Data Owner | Privacy/Legal | Security/IAM | Data Engineering | Platform/SRE | Privacy Ops/QA |
| --- | --- | --- | --- | --- | --- | --- |
| Xác định mục đích và nhu cầu liên kết | A/R | C | C | C | I | I |
| Xác định phạm vi xử lý và điều kiện pháp lý | C | A/R | C | C | I | C |
| Phân tích rủi ro nhận diện lại và tập dữ liệu phụ | C | A về risk/privacy review | R về threat assessment | R dữ liệu | C | C |
| Chọn random token/HMAC và namespace design | C | C | A về tiêu chuẩn bảo mật | R thiết kế | R vận hành | C |
| Duy trì subject identity mappings đáng tin | A nghiệp vụ dữ liệu | C | C | R và owner nguồn | C | C |
| Xây token vault + uniqueness/transaction | C | C | C | A/R | R hạ tầng | R test |
| Cấp quyền/secret manager/audit vault | I | C | A về chính sách quyền | R tích hợp | R vận hành | R test |
| Duyệt re-identification một case | C | A về phạm vi pháp lý | C | R phần thực thi | I | R case workflow |
| Kiểm thử scope, collision, wrong-tenant | C | C | A về security tests | R | R | R QA |
| Xử lý DSAR/downstream tokens | C | A về quyết định quyền | C | R mapping/adapters | R hạ tầng | R điều phối |
| Retention/rotation/revocation | A nhu cầu dữ liệu | A về điều kiện giữ riêng | A về chuẩn key riêng | R triển khai | R keys/backup | R reconciliation |
| Điều tra vault breach | I | C | A/R kỹ thuật sự cố | R truy vết | R hạ tầng | R điều phối |
| Quyết định nghĩa vụ báo cáo sự cố | C | A/R | C evidence | C | C | C |

### Quyền phê duyệt tách khỏi thực thi

Người xây API tokenization không nên tự định nghĩa rằng mọi vendor được tra ngược. Người có quyền dùng data warehouse không nên đồng thời có credential đọc mapping hàng loạt. Những trường hợp ngoại lệ cần **quy trình có thẩm quyền, thời hạn, audit và hậu kiểm**, không phải chia sẻ một admin password.

## 41. Ma trận kiểm thử mã thay thế và bảng liên kết

Mục tiêu test không chỉ là chứng minh hàm trả ra chuỗi token. Cần chứng minh **đúng subject, đúng namespace, không lộ identity/mapping, đúng quyền, không nối chéo trái scope, chống lỗi vòng đời và có khả năng xử lý quyền chủ thể**.

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| TOK-01 | Token issuer được cấp đúng purpose và tenant | Phát token hợp lệ trong scope |
| TOK-02 | Client sửa `tenant_ref` tùy ý | Không lấy dữ liệu/token tenant khác |
| TOK-03 | Hai tenant có cùng local subject ID | Token không gây đồng nhất sai người |
| TOK-04 | Tên/email trùng nhưng subject khác | Không tự gộp mapping |
| TOK-05 | Email đổi, identity reference không đổi | Token liên kết đúng theo quyết định/namespace |
| TOK-06 | Subject có nhiều email/aliases | Resolver dựa trên mapping đáng tin, không đoán bừa |
| TOK-07 | Device ID dùng chung | Không tự coi mọi event cùng một người |
| TOK-08 | Request phát token lặp lại cùng scope | Idempotent hoặc đúng contract đã duyệt |
| TOK-09 | Hai worker phát token đồng thời | Unique constraints/transaction tránh double-active |
| TOK-10 | CSPRNG trả candidate trùng token có sẵn trong test | Collision được phát hiện, retry có giới hạn |
| TOK-11 | Trùng do sai namespace encoding | Test schema phát hiện nhập nhằng |
| TOK-12 | ID có zero prefix | Không bị ép số rồi đổi identity |
| TOK-13 | Unicode/encoding version đổi | Có migration/test, không tạo mapping trái ý |
| TOK-14 | Input HMAC bị đổi canonicalization | Không âm thầm thay token lịch sử |
| TOK-15 | SHA-256(email) không khóa được đề xuất là anonymous | Review bác kết luận sai, yêu cầu threat model |
| TOK-16 | HMAC key xuất hiện trong repo/log | Phát hiện và xử lý secret incident |
| TOK-17 | Hai purpose vô tình dùng chung HMAC key/domain | Test contract phát hiện cross-purpose linkage |
| TOK-18 | Hai recipient cùng nhận token toàn cục | Cảnh báo và đánh giá trước triển khai |
| TOK-19 | Analyst truy cập mapping table bằng BI role | Permission denied |
| TOK-20 | Analyst tự gọi `resolve_subject` không có case | Denied, audit metadata |
| TOK-21 | Token có thể bị dò tồn tại qua error response | Không tiết lộ sự hiện diện ngoài quyền |
| TOK-22 | Bulk detokenize không có approval | Denied hoặc review, rate/volume limits |
| TOK-23 | Authorized case tra đúng namespace | Chỉ trả thông tin tối thiểu trong scope |
| TOK-24 | Authorized case thử namespace/vendor khác | Denied |
| TOK-25 | Case approval hết hiệu lực | Không cho tra lại |
| TOK-26 | Workload credential hết hạn hoặc sai audience | Không đọc/ghi vault |
| TOK-27 | DBA role chỉ vận hành storage | Không mặc định xem plaintext mapping |
| TOK-28 | Backup vault bị copy tới staging | Kiểm soát quyền và môi trường, không lộ dữ liệu thật |
| TOK-29 | Vault service unavailable | Không fallback sang plaintext hoặc unkeyed hash |
| TOK-30 | Trường email bị chèn vào analytics payload mới | Schema/egress test chặn hoặc review |
| TOK-31 | Log ghi `email → token` | Test phát hiện và loại bỏ |
| TOK-32 | Error trace ghi secret/key | Redaction/secret scanning phát hiện |
| TOK-33 | Metric label dùng mỗi user token | Test kiểm soát cardinality/PII exposure |
| TOK-34 | Search/query BI join sang vault qua federation | Không có đường truy cập hiệu lực |
| TOK-35 | Analytics chỉ có token nhưng timestamp rất chính xác | Privacy risk review về linkability |
| TOK-36 | Nhóm báo cáo có một học viên | Không tự tuyên bố anonymous; suppression/aggregation phù hợp |
| TOK-37 | Dataset trộn token với free-text chứa tên | Test data minimization phát hiện |
| TOK-38 | Vendor có sẵn danh sách email và nhận hash không khóa | Threat review nhận diện dictionary risk |
| TOK-39 | Vendor A thử dùng token để query Vendor B | Không có quyền/liên kết theo contract |
| TOK-40 | Cấu hình mới mở cross-purpose JOIN | Trigger review và policy gate |
| TOK-41 | HMAC key rotation | Token version/migration và DSAR vẫn nhất quán |
| TOK-42 | Random token rotation | Token cũ được xử lý theo trạng thái và retention |
| TOK-43 | Revoke token nhưng cached resolver vẫn trả identity | Cache invalidation/version enforcement |
| TOK-44 | Restore backup có mapping đã revoke | Restore guard áp lại revocation |
| TOK-45 | Identity graph merge sai hai người | BLOCK/review, không xóa/tra nhầm |
| TOK-46 | Identity graph split sau sai sót | Downstream mapping được điều tra/sửa theo scope |
| TOK-47 | Xóa mapping trước khi xử lý warehouse | Workflow ngăn mất khả năng tìm downstream data |
| TOK-48 | DSAR qua nhiều namespace/version | Chỉ tìm đúng token được phê duyệt của chủ thể |
| TOK-49 | Legal hold áp cho một phần data | Không xóa nhầm, không mở lại secondary use |
| TOK-50 | Mapping vẫn còn cho audit nhưng purpose hết | Không tiếp tục cấp token/use analytics trái scope |
| TOK-51 | Re-registration với subject phiên bản mới | Không tái liên kết trái ý hoặc chặn mãi mọi hoạt động |
| TOK-52 | Warehouse backfill từ snapshot cũ | Không hồi sinh token/dữ liệu ngoài policy hiện hành |
| TOK-53 | Vendor xóa token nhưng vẫn còn derived events | Status PARTIAL/UNVERIFIED theo bằng chứng |
| TOK-54 | AI feature còn gắn stable learner token | Lineage/risk review và rights workflow bao phủ |
| TOK-55 | Model artifact được gọi anonymous mà chưa đánh giá | Không gắn PASS tự động |
| TOK-56 | Một người thử đoán mapping bằng truy vấn thời gian | Detection, rate limit và quyền |
| TOK-57 | Export dataset có nhóm quá nhỏ + metadata hiếm | Risk review; không tự kết luận an toàn vì token random |
| TOK-58 | Tập synthetic bị nghi tái tạo hồ sơ nguồn | Đánh giá memorization/linkability |
| TOK-59 | Token và mapping không có owner/retention | REVIEW_REQUIRED và remediation |
| TOK-60 | Đổi region, vendor, mục đích hoặc luật | Reassessment và cập nhật contract/evidence |

### Đừng chỉ kiểm tra output của thuật toán

Kiểm thử phải quan sát **quyền truy cập thật của analyst, data warehouse, log, query federation, token vault, API và vendor** trong phạm vi được phép. Một unit test `token.length > 10` không phát hiện việc một BI role có thể đọc mapping table.

### Mẫu bằng chứng test

| Trường | Cần có |
| --- | --- |
| test_id | Mã, phiên bản, thời điểm |
| precondition | Subject/tenant giả, namespace, policy, key version |
| action | Gọi issue/resolve/join/export/rotate hoặc restore |
| expected | Kết quả được phép và hành động phải bị chặn |
| observed | Trạng thái thực từ API, IAM, database, network/data-plane |
| evidence_ref | Trace và artifact đã tối thiểu hóa, không raw PII |
| owner | Người xử lý lỗi hoặc giới hạn |
| verdict | PASS, FAIL, PARTIAL hoặc UNVERIFIED |

### Chú ý test có tính phá hủy

Rotation, revoke, xóa mapping hoặc restore backup phải chạy bằng **synthetic subjects, tenant và tokens** trong môi trường thử phù hợp. Không dùng dữ liệu thật hoặc khóa production để tạo một demo “nhận diện lại”.

## 42. Quy trình triển khai từ thử nghiệm tới vận hành

### Bước 1 — Xác định mục đích và giảm dữ liệu

Product/Data Owner trả lời cần liên kết sự kiện ở cấp nào và vì sao. Privacy/Legal xác định điều kiện xử lý, quyền và sự phù hợp của pseudonymization. Nếu chỉ cần số liệu tổng hợp, xem phương án không cần token cá nhân.

### Bước 2 — Mô hình hóa người và dữ liệu

Data Engineering xác định trusted subject reference, tenant relationships, những trường có thể nhận diện và nguồn dữ liệu bổ sung. Tạo data map gồm source, token vault, warehouse, API, log và vendor.

### Bước 3 — Chọn mô hình mã

So sánh random/vault-backed với HMAC theo nhu cầu join, revocation, DSAR, quyền và chi phí vận hành. Xác định scope, namespace, entropy, encoding, uniqueness và vòng đời.

### Bước 4 — Thiết kế trust boundaries

Tách vault/mapping và secret khỏi môi trường analyst; xác định IAM, KMS/secret storage, network, privileged access, logging và backups. Kiểm tra service identity tại issuance và detokenization.

### Bước 5 — Xây policy gate và hợp đồng

Mã hóa điều kiện: purpose, tenant, recipient, dataset, operation, version, owner và review. Không cho client tự điền purpose rồi nhận token của miền khác.

### Bước 6 — Kiểm thử với dữ liệu giả

Chạy các ca wrong-tenant, collisions, concurrency, guessability, unkeyed hash, cross-purpose link, logging, vault outage, rotation, revocation, DSAR và restore.

### Bước 7 — Kiểm tra thông tin phụ và khả năng liên kết

Data Privacy/Security đánh giá uniqueness, nhóm nhỏ, timestamps, location, text, downstream vendor và những dataset có thể JOIN. Chỉ dùng kết quả với phạm vi đã review.

### Bước 8 — Triển khai theo phạm vi

Triển khai hạn chế trên dataset/purpose/recipient đã phê duyệt; theo dõi issuance, access, logs, export, query paths và incident signals. Không tự mở globally stable token.

### Bước 9 — Vận hành và đổi cấu hình có kiểm soát

Review khi purpose/tenant/recipient, thuật toán/key, mapping/identity, retention, vendor, AI purpose hoặc luật thay đổi. Có rollback hoặc migration plan được đánh giá; **không khôi phục key cũ bị revoke chỉ vì job gặp lỗi**.

### Bước 10 — Offboarding và thực hiện quyền

Quản lý hết hạn của token, mapping, data warehouse, vendor, logs, backup và derived data; đối chiếu per-location. Không xóa mapping trước mọi bản sao nếu việc đó làm không thể xử lý yêu cầu quyền.

## 43. Bài tập thực hành

### Bài tập A — Thiết kế token cho dữ liệu học

Một learning platform có hai trường A/B, mỗi trường có học viên ID 1042. Trường muốn biết học viên hoàn thành bao nhiêu khóa nhưng không cần tên/email ở warehouse.

**Yêu cầu:**

1. Xác định purpose, trường cần thiết và trường nên bỏ trước khi xuất.
2. Chọn namespace, mô hình random token hoặc HMAC và giải thích lý do.
3. Vẽ source, token vault, warehouse, BI và đường DSAR.
4. Đề xuất bảng mapping gồm subject, tenant, purpose và version.
5. Viết sáu negative tests cho trùng local ID, sai tenant, lộ mapping và cohort nhỏ.

**Gợi ý:** Không cho `student_id=1042` là danh tính toàn cục. Không dùng hash email rồi tự gắn nhãn anonymous.

### Bài tập B — Bảng ánh xạ nằm chung với warehouse

Nhóm Data có schema `analytics.token_map` chứa email↔token, trong khi role analyst được `SELECT` mọi bảng trong `analytics`. Một người cho rằng đã “pseudonymized” vì bảng sự kiện không có cột email.

**Yêu cầu:**

1. Chỉ ra trust boundary bị phá vỡ.
2. Thiết kế chuyển mapping sang vùng được tách quyền và audit.
3. Xác định cách analyst tiếp tục JOIN trong scope mà không cần mapping.
4. Đề xuất test với effective permissions thật, bao gồm query federation và export.
5. Nêu yêu cầu bảo vệ snapshot, log, backups và secrets.

**Gợi ý:** Tên bảng khác nhau không chứng minh thông tin bổ sung được giữ riêng và bảo vệ.

### Bài tập C — Token cho hai vendor có thể đối chiếu

Một công ty gửi `SHA256(email)` cho vendor Analytics A và Vendor B để đối soát thông báo. B có sẵn danh sách contact email và muốn liên kết data với A.

**Yêu cầu:**

1. Giải thích dictionary attack và nguy cơ nối chéo mục đích.
2. So sánh scoped random tokens với HMAC được phân tách domain.
3. Đề xuất payload tối thiểu khác nhau cho A/B.
4. Viết change request/contract cho từng recipient.
5. Thiết kế cách xóa đúng external token khi người dùng thực hiện quyền.

**Gợi ý:** Không chỉ đổi sang SHA-512 để giải quyết vấn đề không gian email nhỏ.

### Bài tập D — Rotation HMAC key ảnh hưởng quyền xóa

Một warehouse chứa ba năm event với HMAC key version 1. Security muốn rotate sang version 2. Trong thời gian migration, một người yêu cầu xóa dữ liệu thuộc scope đã được phê duyệt.

**Yêu cầu:**

1. Xác định cách tìm token v1/v2 hợp lệ của cùng subject.
2. Lập thứ tự migration, dual-read và giới hạn thời gian.
3. Đảm bảo retention và deletion không bỏ dữ liệu lịch sử.
4. Xử lý key v1 và snapshots có thể chứa secret.
5. Viết test khi policy/key version đổi giữa query và execution.

**Gợi ý:** Xóa key cũ ngay có thể làm mất khả năng tìm event v1; giữ key cũ không giới hạn cũng không phù hợp.

### Bài tập E — Một mã có nguy cơ suy ra người nhờ thời khóa biểu

Dataset đã thay tên bằng token ngẫu nhiên nhưng giữ giờ hoàn thành chính xác và lớp có ba học viên. Một bài đăng mạng xã hội công khai nhắc đến việc hoàn thành khóa đúng giờ đó.

**Yêu cầu:**

1. Chỉ ra attacker model và nguồn thông tin phụ.
2. Phân tích singling out, linkability và inference.
3. Đề xuất coarse time, suppression/aggregation hoặc cách tiếp cận khác.
4. Giải thích vì sao token random không tự làm dữ liệu vô danh.
5. Nêu những giới hạn của kiểm tra chỉ theo k-anonymity.

**Gợi ý:** Quasi-identifiers còn lại có thể đóng vai trò như định danh.

### Bài tập F — Subject resolver gộp nhầm hai người

Hai học viên cùng số điện thoại ở những thời điểm khác nhau và có tên gần giống. Identity graph tự gộp thành một subject; token vault phát cùng mã cho cả hai; một yêu cầu xóa đến từ học viên đầu.

**Yêu cầu:**

1. Tìm điểm sai giữa identity resolution và token generation.
2. Thiết kế REVIEW_REQUIRED khi mapping mâu thuẫn.
3. Chặn xóa nhầm người thứ hai.
4. Đề xuất cách sửa dữ liệu đã join tại warehouse/vendor và audit.
5. Nêu quyết định nào cần Privacy/Legal và Security tham gia.

**Gợi ý:** Sinh token mới không tự sửa lỗi đã gộp dữ liệu lịch sử.

### Bài tập G — Incident lộ bảng mapping

Một file CSV gồm token↔email được gửi nhầm cho nhà thầu. Đội kỹ thuật đổi HMAC key và đề nghị đóng incident vì “token cũ không còn dùng”.

**Yêu cầu:**

1. Xác định phạm vi mapping bị lộ và các dataset có token tương ứng.
2. Đánh giá việc người nhận còn có thể link thông tin lịch sử.
3. Mô tả containment, trace, secret rotation, quyền, thẩm quyền và evidence.
4. Phân biệt đổi key, thu hồi mã với xóa bản sao đã gửi.
5. Viết thông tin nội bộ về phần đã biết và phần chưa xác minh, không hứa đã ngăn mọi khả năng nhận diện.

**Gợi ý:** Mã cũ vẫn có thể nối dữ liệu cũ nếu bảng đối chiếu đã bị sao chép.

### Bài tập H — Hệ thống AI dùng embedding có mã người học

Một đội phân tích đưa ticket và tiến độ đã pseudonymized vào mô hình gợi ý. Training corpus, embedding store và model outputs đều có `learner_token`; vendor có logs ở khu vực khác.

**Yêu cầu:**

1. Vẽ lineage từ identity source đến vault, corpus, feature, embedding, model và vendor.
2. Xác định purpose và thời hạn của mỗi artifact.
3. Giới hạn trường/độ ổn định của token cho từng use case.
4. Lập kế hoạch thực hiện DSAR/xóa phù hợp và liệt kê điểm không thể xác minh ngay.
5. Viết năm tests cho privacy leakage, re-identification và vendor retention.

**Gợi ý:** Một embedding hoặc score không tự trở thành anonymous khi còn liên kết tới một người hoặc mang thông tin có thể suy luận.

### Thang tự đánh giá

Chấm mỗi tiêu chí: **0 = thiếu; 1 = có khái niệm nhưng thiếu scope/owner; 2 = có thiết kế, kiểm soát và bằng chứng kiểm thử**.

| Tiêu chí | Đạt 2 khi |
| --- | --- |
| Phân biệt khái niệm | Không đánh đồng token, hash, encryption và anonymization |
| Model & namespace | Token gắn đúng subject–tenant–purpose–recipient/version |
| Bảng liên kết | Tách vùng, IAM, audit, uniqueness, retention và backup |
| Rủi ro tái nhận diện | Xem linkability, inference và dữ liệu phụ |
| Vòng đời | Rotation, revoke, DSAR, downstream, restore có kế hoạch |
| Kiểm thử và governance | Có negative tests và owner/evidence cho FAIL/UNKNOWN |

Mục tiêu thực hành gợi ý **10/12 điểm**, trong đó phải có kiểm thử thực về phân quyền vault và cross-tenant isolation. Đây không phải chứng nhận tuân thủ hay căn cứ tự tuyên bố dataset vô danh.

## 44. Checklist trước khi đưa tokenization vào production

### A. Nhu cầu và điều kiện xử lý

- [ ] Mục đích và câu hỏi phân tích được mô tả rõ, không dùng “tương lai sẽ có ích”.
- [ ] Đã xét phương án aggregate/synthetic hoặc bỏ định danh hoàn toàn nếu không cần liên kết cấp người.
- [ ] Có data inventory, nhóm chủ thể, mức nhạy cảm và data flow.
- [ ] Privacy/Legal đã review điều kiện xử lý, quyền và phạm vi chia sẻ liên quan.
- [ ] Không tự tuyên bố dữ liệu bút danh nằm ngoài mọi yêu cầu bảo vệ dữ liệu cá nhân.

### B. Thiết kế mã

- [ ] Chọn random vault-backed, HMAC hoặc cách khác theo threat model và use case.
- [ ] Không dùng unkeyed hash của email/phone làm chứng cứ dữ liệu anonymous.
- [ ] Token không chứa tên/email/phone hoặc thông tin người có thể suy ra trực tiếp.
- [ ] Token entropy, encoding, namespace và collision strategy có review.
- [ ] Namespace ràng buộc tenant, purpose, recipient hoặc cửa sổ thời gian khi phù hợp.
- [ ] Không có globally stable token ngoài phạm vi được duyệt.
- [ ] `subject_ref` từ nguồn đáng tin, không phụ thuộc tên/email trùng.
- [ ] Có unique constraints và atomic issuance chống concurrent duplicate.
- [ ] Token không bị sử dụng như credential để cấp quyền.

### C. Bảo vệ bảng liên kết và secrets

- [ ] Mapping vault được giữ riêng khỏi analytics/recipient theo trust boundary thật.
- [ ] Analyst/BI role không đọc được vault qua SQL, federation, API hoặc export.
- [ ] Token issuance và detokenization có workload identity, policy gate và rate/volume limits.
- [ ] Re-identification gắn case/purpose/tenant và chỉ trả tối thiểu cần.
- [ ] Secret/KMS quản lý key, rotation, thu hồi và quyền đặc biệt.
- [ ] Backup/DR của vault có cùng mức bảo vệ, restore guard và key state.
- [ ] Debug logs, traces, CI artifacts và metrics không chứa cặp identity–token.
- [ ] Mapping/audit/ledger có retention và quyền riêng.

### D. Linkability và rủi ro nhận diện

- [ ] Đã kiểm tra timestamp, location, rare cohorts, free-text và device identifiers.
- [ ] Có kiểm soát JOIN giữa datasets và recipient theo purpose.
- [ ] Đánh giá singling out, linkability, inference và nguồn thông tin ngoài hợp lý.
- [ ] Có suppression/aggregation hoặc giảm độ chi tiết khi cần.
- [ ] Không gọi tập dữ liệu anonymous chỉ dựa vào việc bỏ cột tên/email.
- [ ] Đã xem rủi ro profile qua nhiều năm và nhiều vendor.

### E. Vòng đời và quyền chủ thể

- [ ] Identity merge/split/alias update có quy trình, trạng thái review và tests.
- [ ] Rotation/reissue/revoke gắn version, lưu được kết quả migration.
- [ ] DSAR có thể xác định token liên quan đúng người/tenant theo thẩm quyền.
- [ ] Không xóa mapping sớm khiến không thể xử lý downstream data.
- [ ] Không giữ mapping mãi mãi chỉ vì tiện đối chiếu.
- [ ] Dữ liệu ở warehouse, stream, logs, backup, vendors, feature/model được đánh giá.
- [ ] Restore/replay không làm mapping revoked hoặc dữ liệu đã xóa sống lại trái scope.
- [ ] Offboarding vendor có quy trình xử lý mã và dữ liệu dẫn xuất theo contract.

### F. Test, monitoring và phê duyệt

- [ ] Có test issuer đúng scope, wrong tenant, concurrency và collision.
- [ ] Có test analyst không thể SELECT vault hoặc gọi detokenization.
- [ ] Có test secret leak, policy outage và log/CI leakage.
- [ ] Có test cross-purpose/vendor link và nhóm nhỏ.
- [ ] Có test key rotation, revocation, DSAR và restore.
- [ ] Bằng chứng dùng synthetic data, không đem dữ liệu thật ra ngoài chỉ để demo.
- [ ] Mỗi FAIL/PARTIAL/UNKNOWN có owner và điều kiện xử lý.
- [ ] Có review trigger khi mục đích, thuật toán, key, data field, vendor hoặc luật đổi.

### Tiêu chí nghiệm thu

Một reviewer độc lập phải lần được chuỗi:

**Business purpose → Subject/data classification → Trusted identity → Namespace/token design → Mapping vault & key custody → Scoped issuance/lookup → Minimized downstream data → Linkage-risk assessment → Retention/rights/rotation → Test evidence & owner**.

Nếu không chứng minh được một ranh giới quan trọng (chẳng hạn analyst có thể đọc vault hay không), hãy ghi **PENDING/UNVERIFIED**, không tự cho chạy dữ liệu cá nhân thật với giả định “hash đã bảo vệ”.

## 45. Câu hỏi tự kiểm tra

1. Mã thay thế (pseudonym) là gì và vì sao không tự đồng nghĩa với dữ liệu đã ẩn danh?
2. GDPR Điều 4(5) nhấn mạnh điều gì về **thông tin bổ sung** và cách bảo vệ nó?
3. Có những phương pháp nào để tạo mã: random token, HMAC, encryption?
4. Vì sao `SHA256(email)` không phải giải pháp anonymization mặc định?
5. HMAC khác unkeyed hash ở thuộc tính nào, và còn rủi ro gì?
6. Một token ổn định vẫn có thể được dùng để theo dõi người như thế nào?
7. Khi nào không cần token cấp người mà có thể dùng aggregate?
8. Vì sao cần xác định mục đích trước khi chọn độ ổn định và phạm vi của token?
9. Bảng liên kết khác bảng dữ liệu phân tích ở chức năng và mức rủi ro ra sao?
10. Vì sao tách hai bảng vào hai schema cùng database chưa chắc đủ?
11. Các trường nào giúp bảng liên kết có thể quản trị tenant, purpose, recipient, version?
12. Vì sao email hoặc tên thường không phù hợp làm subject primary key?
13. Có gì khác giữa token collision, identity collision và namespace collision?
14. Atomic issuance và unique constraints xử lý những loại lỗi nào?
15. Một client được phép xin token cho tenant A có thể đổi tham số thành tenant B không?
16. Token dùng cho phân tích có được coi là credential đăng nhập không?
17. Ai nên được phép đọc token tại warehouse, ai được phép tra ngược?
18. Vì sao detokenization cần case/purpose/scope và không chỉ cần token?
19. Rate limits và phát hiện enumeration bảo vệ re-identification API thế nào?
20. Một user có thể có token khác nhau theo recipient để giảm loại rủi ro nào?
21. Nếu hai vendor có token khác nhau, họ còn có thể liên kết dữ liệu bằng cách nào?
22. Thời gian chính xác, lớp hiếm, IP hoặc device ID có thể giúp nhận diện lại như thế nào?
23. Singling out, linkability và inference khác nhau ra sao?
24. Vì sao k-anonymity hoặc một threshold nhóm không phải giấy chứng nhận anonymous tuyệt đối?
25. Differential privacy có thể hỗ trợ loại bài toán nào và vì sao không tự bảo vệ cả raw warehouse?
26. Khi email của một người đổi, token cần thay đổi không? Phụ thuộc những điều gì?
27. Khi hai account bị merge nhầm, việc sinh mã mới có đủ khắc phục không?
28. Vì sao rotation HMAC key có thể gây lỗi JOIN/DSAR?
29. Có gì khác giữa revoke token, expire token và xóa bảng mapping?
30. Khi secret HMAC bị lộ, tại sao chỉ rotate key có thể chưa đủ?
31. Vì sao không nên xóa mapping trước khi xử lý dữ liệu ở warehouse/vendor?
32. Làm sao một hệ thống hỗ trợ xóa theo subject ở nhiều token namespaces?
33. Backup restore có thể làm token revoked hoạt động lại ra sao?
34. Khi token vault không khả dụng, có nên ghi email vào warehouse để service không dừng không?
35. Khi một analyst chỉ thấy mã nhưng có quyền SQL federation tới vault, rủi ro gì xảy ra?
36. Mapping audit nên ghi thông tin gì và tránh ghi dữ liệu gì?
37. Khi một nhà cung cấp AI lưu prompt/embeddings chứa stable token, cần xem những gì?
38. Dữ liệu pseudonymized gửi ra nước ngoài có tự miễn review cross-border transfer không?
39. Trong RACI, ai quyết định purpose, ai kiểm soát key và ai xét quyền re-identification?
40. Khi nào cần chặn release để bổ sung đánh giá rủi ro hoặc quyền?

**Gợi ý đáp án:** Pseudonymization giới hạn việc quy dữ liệu cho một người khi thiếu thông tin bổ sung, nhưng dữ liệu có thể vẫn là dữ liệu cá nhân. Token tốt cần đúng mục đích, namespace và lifecycle; bảng liên kết phải được tách và bảo vệ thực chất. Bảo mật mã/khóa không thay risk assessment về dữ liệu phụ. Quyền xem token, quyền liên kết ngược, quyền xử lý thông tin và quyền tiếp cận hệ thống phải tách nhau. Rotation, deletion/DSAR, backups, vendor và AI đều cần lineage và bằng chứng; không tự kết luận anonymous hoặc VERIFIED khi còn khả năng nhận diện/điểm chưa xác minh.

## 46. Tài liệu tham khảo

### Nguồn về quyền riêng tư và định danh

1. **GDPR, Regulation (EU) 2016/679** — đọc Điều 4(5) về pseudonymisation, Recital 26 về khả năng xác định danh tính, Điều 5 về nguyên tắc xử lý, Điều 25 về bảo vệ dữ liệu theo thiết kế và các quyền/nghĩa vụ áp dụng theo hoạt động: [EUR-Lex — GDPR](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
2. **NIST IR 8053 — De-Identification of Personal Information** — phương pháp và giới hạn của de-identification, khả năng tái nhận diện và nguy cơ liên kết dữ liệu: [NIST IR 8053](https://csrc.nist.gov/pubs/ir/8053/final).
3. **NIST Privacy Framework** — tư duy quản trị rủi ro quyền riêng tư và xử lý thông tin trong vòng đời: [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
4. **ISO/IEC 20889 — Privacy enhancing data de-identification terminology and classification of techniques** — tài liệu tham khảo về thuật ngữ và phân loại kỹ thuật; kiểm tra phiên bản/điều khoản sử dụng phù hợp qua tổ chức tiêu chuẩn hoặc nguồn được cấp phép.

### Nguồn hỗ trợ triển khai mật mã, quyền và hệ thống

5. **NIST SP 800-57 Part 1** — nguyên tắc quản lý vòng đời khóa mật mã; cần chọn thiết kế và khuyến nghị phiên bản hiện hành phù hợp: [NIST Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final).
6. **OWASP Cryptographic Storage Cheat Sheet** — kiểm soát dữ liệu nhạy cảm, mã hóa/khóa và lưu trữ an toàn: [OWASP Cryptographic Storage](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html).
7. **OWASP Secrets Management Cheat Sheet** — quản lý secrets, phân quyền và vòng đời key/secret: [OWASP Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).
8. **OWASP Cheat Sheet Series** — tài liệu về authorization, logging, API security và hệ thống phân quyền cần phối hợp với tokenization: [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/).
9. **Tài liệu chính thức của identity provider, database, cloud và vendor đang sử dụng** — xác minh khả năng atomic issuance, transaction, backup/restore, key custody, audit, row-level authorization và ngữ nghĩa thật của các API.

### Cách dùng nguồn

Các nguồn về mật mã và kiến trúc giúp đánh giá thuật toán, secret, storage và quyền truy cập. **Chúng không tự xác định dữ liệu đã được ẩn danh theo mọi luật**. Quyết định pháp lý cần xem bối cảnh, khả năng xác định danh tính, luật và hướng dẫn hiện hành, mục đích xử lý và những nguồn dữ liệu phụ có thể dùng hợp lý.

## 47. Tổng kết: thay mã là bước đầu, bảo vệ liên kết mới là mục tiêu

**Mã thay thế và bảng liên kết là hai nửa của một thiết kế giả danh có kiểm soát.** Mã giúp giảm việc phân phối định danh trực tiếp; bảng liên kết duy trì khả năng xử lý hợp lệ khi cần đối chiếu người, sửa dữ liệu, thực hiện quyền hoặc xử lý sự cố. Giá trị bảo vệ chỉ xuất hiện khi bảng và các secrets được **giữ riêng và kiểm soát chặt**, còn dữ liệu gắn token được **giảm trường, giới hạn mục đích, hạn chế JOIN, bảo vệ quyền và quản lý vòng đời**.

### Bốn nguyên tắc phải mang sang dự án thật

1. **Mục đích trước thuật toán:** Chỉ phát token ổn định nếu thực sự cần liên kết bản ghi trong phạm vi đã được duyệt.
2. **Mapping là tài sản nhạy cảm:** Tách quyền, identity source, vault, key, API detokenization, backup và audit; không chia cho analyst/vendor theo mặc định.
3. **Token không đồng nghĩa anonymous:** Đánh giá singling out, linkability, inference, dữ liệu phụ, vendor và thời gian tồn tại; có thể cần aggregate hoặc giảm thêm thuộc tính.
4. **Vòng đời phải được kiểm chứng:** Xử lý đổi ID, collision, rotation, revoke, retention, DSAR, downstream và restore bằng manifest/evidence có owner.

### Bài thực hành kết thúc

Chọn một dataset giả có **hai tenant, hai mục đích và hai bên nhận**. Tạo ma trận subject–purpose–recipient–namespace; thiết kế bảng liên kết không chứa email thô; mô tả API cấp mã và tra ngược có policy; viết **ít nhất tám negative tests** cho wrong-tenant, unapproved JOIN, analyst đọc vault, collision, mapping leak, revoked token, DSAR và backup restore. Cuối cùng, thử một bộ dữ liệu nhóm nhỏ để giải thích vì sao dù không có bảng ánh xạ, vẫn có thể còn nguy cơ suy ra người.

Khi bạn có thể trả lời **“ai được nối mã về người, vì sao, trong phạm vi nào, dữ liệu phụ có thể làm lộ gì, lúc nào phải hủy liên kết và bằng chứng ở đâu?”**, bạn đã đưa *Privacy by Design* vào **năng lực thiết kế mã thay thế và bảng liên kết an toàn, có trách nhiệm và có thể giải trình**.
