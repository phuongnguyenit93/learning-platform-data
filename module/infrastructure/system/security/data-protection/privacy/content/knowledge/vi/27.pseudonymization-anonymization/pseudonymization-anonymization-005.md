# Kiểm soát khóa tái liên kết

## 1. Bối cảnh: dữ liệu đã đổi mã vẫn có thể được gắn lại với một người

Một nền tảng học trực tuyến muốn phân tích tiến độ học mà không đưa họ tên, email, mã học sinh hoặc thông tin hỗ trợ cá nhân vào data warehouse. Đội kỹ thuật thay mã học viên thật bằng **learner_token** và giữ một bảng ánh xạ riêng để có thể trả kết quả về đúng tài khoản khi thực hiện một tác vụ được phép.

Sau triển khai, các báo cáo chỉ còn token. Tuy nhiên, một nhân viên có quyền đọc bảng ánh xạ vẫn có thể nối từng token với người học; một service account được dùng ở nhiều mục đích có thể nối hành vi xuyên sản phẩm; và nếu khóa HMAC bị lộ, người có danh sách email ứng viên có thể kiểm tra các giả thuyết về danh tính. Dữ liệu đã **pseudonymized** nhưng **chưa trở thành ẩn danh**.

**Kiểm soát khóa tái liên kết** là việc bảo vệ và quản trị mọi thông tin, bí mật hoặc khả năng kỹ thuật cho phép gắn một bút danh/pseudonym về người thật hoặc kết nối các bản ghi của cùng một người. Nó bao gồm **bảng ánh xạ, token vault, khóa mật mã, pepper, tài khoản dịch vụ, quyền truy vấn, dữ liệu đối chiếu và những con đường suy diễn không cần khóa**.

Bài thuộc chương **Pseudonymization và anonymization** trong học phần **SECURITY_DATA_PROTECTION_PRIVACY**, gắn với mục tiêu bảo vệ quyền riêng tư xuyên vòng đời: thu thập tối thiểu, đúng mục đích, minh bạch, Privacy by Design, quyền chủ thể, quản trị chia sẻ, thời hạn lưu/xóa và đánh giá tác động quyền riêng tư.

### Kết quả học tập

Sau bài học, người đọc có thể:

1. Phân biệt **pseudonymization, anonymization, encryption, tokenization, hashing và re-identification**.
2. Xác định **khóa tái liên kết** theo nghĩa rộng, không chỉ khóa AES.
3. Thiết kế ranh giới **dữ liệu pseudonymized** và **thông tin bổ sung giúp tái nhận dạng**.
4. Lập **inventory** của mapping, token, secret, key versions, backups và quyền truy cập.
5. Áp dụng **purpose/tenant separation, least privilege, JIT, SoD và dual control** phù hợp rủi ro.
6. Hiểu vai trò **KMS/HSM, envelope encryption, HMAC, key derivation và key lifecycle**.
7. Thiết kế quy trình **re-link có lý do, thẩm quyền, giới hạn đầu ra và audit an toàn**.
8. Xử lý **rotation, migration, revocation, compromise, restore và key destruction** mà không làm mất quyền hợp pháp hoặc tự nhận đã ẩn danh.
9. Đánh giá **linkage attacks** qua quasi-identifiers, dữ liệu ngoài và thông tin suy diễn, kể cả khi khóa được bảo vệ.
10. Kiểm thử kiến trúc trên **dataset tổng hợp** và xây cơ chế giám sát, incident response, DSAR/deletion và vendor controls.

> **Lưu ý:** “Khóa tái liên kết” trong bài là thuật ngữ quản trị rộng cho **thông tin bổ sung và năng lực tái liên kết**. Một bảng mapping có thể không dùng khóa mật mã; một khóa HMAC có thể không giải mã token thành danh tính. Bất kể phương pháp nào, đánh giá phải dựa trên **khả năng nhận dạng hoặc liên kết trong bối cảnh thực tế**, không chỉ tên thuật toán.

## 2. Pseudonymization theo nghĩa bảo vệ dữ liệu

Trong phạm vi GDPR, Điều 4(5) mô tả **pseudonymisation** là việc xử lý dữ liệu cá nhân sao cho dữ liệu không còn có thể quy thuộc cho một chủ thể cụ thể **nếu không sử dụng thông tin bổ sung**, với điều kiện thông tin bổ sung đó được **giữ riêng** và chịu các biện pháp kỹ thuật/tổ chức để bảo đảm dữ liệu không bị quy thuộc cho một cá nhân đã xác định hoặc có thể xác định.

Điểm quan trọng là **tính quy thuộc được giảm bằng cách tách thông tin bổ sung và kiểm soát nó**, không chỉ đổi tên cột **user_id** thành **anonymous_id**.

### 2.1. Bốn thành phần của mô hình

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Dữ liệu gốc | Họ tên, email, điểm, lịch học | Có thể trực tiếp hoặc gián tiếp nhận dạng |
| Dữ liệu pseudonymized | Token ngẫu nhiên + event học tập | Giảm việc gắn trực tiếp với danh tính |
| Thông tin bổ sung | Token ↔ account mapping, secret, metadata khác | Cho phép nối lại danh tính |
| Biện pháp bảo vệ | Vault, KMS, policy engine, quyền, audit | Giữ riêng, hạn chế sử dụng và phát hiện lạm dụng |

### 2.2. Pseudonymization không phải lời tuyên bố dữ liệu đã hết tính cá nhân

Dữ liệu pseudonymized thường vẫn là **dữ liệu cá nhân** nếu có khả năng nhận dạng bằng thông tin bổ sung hoặc phương tiện hợp lý. Các nguyên tắc, quyền, hợp đồng processor và nghĩa vụ bảo mật có thể vẫn áp dụng theo khuôn khổ pháp lý.

### 2.3. Pseudonymization vẫn có ích ngay cả khi chưa ẩn danh

Nếu data scientist chỉ nhận **token theo purpose** và không có bảng mapping, họ có thể tính tỷ lệ hoàn thành mà không thấy tên. Điều đó giảm rủi ro truy cập không cần thiết, hạn chế tác động khi một data mart bị lộ và thực hiện **privacy by design** — nhưng không tự loại bỏ toàn bộ rủi ro.

## 3. Phân biệt pseudonymization và anonymization

**Anonymization** nhằm làm dữ liệu không còn liên quan đến một cá nhân được nhận dạng hoặc có thể nhận dạng theo cách đánh giá và tiêu chí áp dụng. Theo GDPR Recital 26, đánh giá khả năng nhận dạng cần xét **mọi phương tiện có khả năng hợp lý được sử dụng**, bao gồm khả năng singling out và bối cảnh kỹ thuật, chi phí, thời gian, dữ liệu bổ trợ.

| Tiêu chí | Pseudonymization | Anonymization |
| --- | --- | --- |
| Có đường tái liên kết được thiết kế? | Thường có hoặc có khả năng liên kết | Không còn khả năng nhận dạng theo tiêu chí đánh giá phù hợp |
| Dữ liệu còn thuộc phạm vi bảo vệ cá nhân? | Thường có | Dữ liệu ẩn danh hiệu quả có thể ở ngoài phạm vi GDPR tương ứng |
| Có bảng mapping/secret? | Có thể có | Chỉ xóa mapping chưa đủ để kết luận |
| Có linkability qua quasi-identifiers? | Có thể | Phải đánh giá kỹ và giảm rủi ro hợp lý |
| Thực hiện DSAR theo một subject? | Có thể cần khả năng xác định theo luật | Nếu thực sự không thể quy về cá nhân, logic khác |
| Bảo đảm tuyệt đối mọi tình huống? | Không | Cần đánh giá thực tế, không hứa từ một phép biến đổi |

### 3.1. Mất khóa chưa tự động tạo ẩn danh

Nếu tổ chức xóa mapping nhưng dataset có **ngày sinh, trường, vị trí, lịch học rất hiếm** và người khác có thể suy ra cá nhân từ nguồn công khai, dữ liệu vẫn có thể nhận dạng. **Key destruction** chỉ xử lý một đường nhận dạng; các đường khác phải được đánh giá.

### 3.2. Khóa được giữ riêng nhưng ai cũng đọc được vẫn là kiểm soát yếu

Bảng mapping ở database khác nhưng dùng chung admin role, chung export script hoặc copy vào cùng data lake thì ranh giới có thể chỉ tồn tại trên sơ đồ. **Tách hợp lý đòi tách quyền, dịch vụ, luồng và kiểm soát thực tế.**

## 4. Khóa tái liên kết có thể là những gì?

Một tổ chức dễ bỏ sót những “khóa” không phải bản mã.

| Dạng thông tin/năng lực | Cơ chế nối lại | Rủi ro |
| --- | --- | --- |
| Token mapping table | token → account_id | Truy vấn trực tiếp |
| Tokenization vault API | detokenize(token) | Lạm dụng API hoặc credential |
| HMAC secret/pepper | Kiểm tra danh tính ứng viên, tạo lại token | Dictionary/candidate matching |
| Deterministic encryption key | Cùng plaintext tạo liên kết có thể giải mã | Lộ key/association |
| Surrogate key crosswalk | old_id ↔ new_id | Join xuyên hệ thống |
| ETL lookup export | file CSV mapping | Bản sao ngoài vault |
| Customer support case mapping | ticket ↔ learner_ref | Nhân viên hoặc vendor suy ra người |
| Session/auth token mapping | pseudonym ↔ phiên đăng nhập | Tái nhận dạng khi có auth logs |
| Device ID/cookie mapping | token ↔ hành vi thiết bị | Theo dõi xuyên kênh |
| Key-derivation master key | Sinh purpose-specific subkeys | Blast radius lớn nếu lộ |
| Vendor linkage service | ID matching giữa partners | Vượt mục đích/tenant |
| Metadata hiếm | thời điểm, lớp, khu vực | Suy ra người mà không cần key |
| External dataset | public roster, social network | Join bằng quasi-identifiers |

### 4.1. Không phải mỗi token đều có API giải mã

Với token ngẫu nhiên, thường cần mapping/vault. Với HMAC, phép biến đổi **một chiều về mặt thuật toán**; muốn xác định danh tính có thể cần tập ứng viên để tính và so khớp. Đừng mô tả HMAC như phép mã hóa có thể “decrypt”.

### 4.2. Không được bảo vệ một khóa mà bỏ quên đường khác

HSM bảo vệ secret nhưng data warehouse chứa **token và địa chỉ email trong cùng bảng**, hoặc analyst có quyền query cả vault và datasets, thì pseudonymization có thể thất bại về mục tiêu tổ chức.

## 5. Mô hình đe dọa: ai muốn tái liên kết và bằng cách nào?

Một threat model cần bao gồm **hành động hợp lệ cần hỗ trợ** lẫn **lạm dụng hoặc kết hợp dữ liệu ngoài ý muốn**.

### 5.1. Các tác nhân liên quan

- Data analyst có quyền xem bộ dữ liệu bút danh.
- Application service có quyền tạo token.
- Identity service có quyền mapping.
- Data engineer quản trị pipeline.
- Privileged cloud admin có quyền hạ tầng.
- Support agent tra cứu ticket theo khách hàng.
- Processor/subprocessor lưu dữ liệu dẫn xuất.
- Insider có động cơ dùng thông tin ngoài purpose.
- Attacker chiếm tài khoản, API key, notebook hoặc backup.
- Người ngoài có dataset công khai để cross-reference.
- Hệ thống AI có thể suy diễn danh tính từ context.

### 5.2. Mục tiêu tấn công

1. **Re-identification:** Tìm tên/định danh thật từ pseudonym.
2. **Singling out:** Nhận ra một người riêng biệt dù chưa biết tên.
3. **Linkability:** Nối hành vi của cùng người giữa datasets/purposes.
4. **Inference:** Suy đoán thuộc tính nhạy cảm từ pattern.
5. **Enumeration:** Thử nhiều email/ID để kiểm tra có người trong tập không.
6. **Mass detokenization:** Tái liên kết hàng loạt nhiều người.
7. **Scope bypass:** Tái liên kết dữ liệu của tenant khác.
8. **Audit suppression:** Dùng quyền admin để xem mapping rồi xóa dấu vết.

### 5.3. Bề mặt tấn công không chỉ là khóa

**Credential**, API endpoint, cache, backup, CI secrets, debug logs, service token, data export, analytics notebook và hệ thống support đều có thể trở thành đường mở khóa.

## 6. Trust boundaries và vùng xử lý được phép

~~~mermaid
flowchart TD
    U[Người học / hệ thống danh tính] --> ID[Identity & authorized source]
    ID --> V[Tokenization service]
    V --> M[(Mapping vault - restricted zone)]
    V --> D[Purpose-scoped pseudonymized data]
    D --> A[Analytics enclave]
    D --> W[Warehouse/ML pipeline]
    R[Reviewed re-link request] --> P[Policy/authorization decision]
    P --> J[JIT re-link broker]
    J --> M
    J --> O[Minimal approved output]
    M -.-> K[KMS/HSM key operations]
    S[Security/audit oversight] --> P
    S --> J
~~~

**Đường ranh giới quan trọng** là giữa nơi dùng dữ liệu pseudonymized và nơi chứa **thông tin bổ sung đủ để gắn lại danh tính**. Các hệ thống này có thể nằm trên cùng cloud provider, nhưng phải được tách theo **identity, mạng, encryption, quyền, mục đích và kiểm toán**.

### 6.1. Re-link broker thay cho truy cập trực tiếp

Thay vì cho analyst SELECT trên mapping table, một service chuyên trách thực hiện **policy check + scope check + minimal response**. Người dùng không được phép xem nguyên bảng mapping, kể cả khi có quyền phân tích dataset.

### 6.2. Không phụ thuộc vào một lớp bảo vệ duy nhất

Nếu app và vault cùng chạy dưới service account toàn quyền, cả hai dễ bị chiếm đồng thời. Kết hợp **separate principals, network controls, key isolation, logging và review** theo rủi ro.

## 7. Phân tách danh tính, bút danh và quyền truy cập

Một mô hình có thể phân chia:

1. **Identity zone:** account ID, thông tin định danh và xác minh.
2. **Tokenization zone:** ánh xạ hoặc biến đổi từ danh tính đã được duyệt.
3. **Pseudonymized processing zone:** xử lý nghiệp vụ/phân tích với token.
4. **Controlled re-link zone:** giải quyết tác vụ được phép cần nối lại.
5. **Audit/governance zone:** theo dõi quyết định và thao tác không lưu raw mappings tràn lan.

### 7.1. Identity zone không phải nguồn xuất data rộng

Nếu một ETL đưa cả account_id, email và token vào warehouse, mục tiêu tách thông tin bổ sung đã bị phá. Có thể truyền **token, event type, lesson ID và timestamp cần thiết**, tránh field định danh không liên quan.

### 7.2. Tokenization zone cần giới hạn dữ liệu nguồn

Bộ tạo token chỉ cần thông tin đủ để liên kết đúng subject, tenant và purpose. Không cần sao chép toàn bộ hồ sơ sức khỏe, điểm số hoặc ticket support để phát hành token.

### 7.3. Re-link zone không nên làm backend chung cho mọi query

Chỉ mở re-link cho **tác vụ cụ thể đã đánh giá**, tránh để mọi API nhận token rồi tra ra email vì tiện tích hợp.

## 8. Những lựa chọn triển khai bút danh

| Cách | Cơ chế | Ưu điểm | Giới hạn/rủi ro |
| --- | --- | --- | --- |
| **Random token + mapping vault** | Token ngẫu nhiên, lưu mapping an toàn | Không đoán từ email nếu token đủ ngẫu nhiên; dễ rotate mapping logic | Vault là mục tiêu giá trị cao; cần bảo vệ lookup |
| **HMAC keyed token** | HMAC trên identifier và domain context | Có thể tạo ổn định theo mục đích, không cần mapping để tính token | Secret lộ cho phép thử tập ứng viên; token vẫn linkable trong domain |
| **Keyed encryption** | Mã hóa identifier bằng khóa | Có thể phục hồi trong boundary có thẩm quyền | Key và ciphertext cùng quyền là rủi ro; mode/nonce cần thiết kế chuẩn |
| **Deterministic encryption** | Cùng input cho kết quả xác định theo domain | Cho phép join chính xác | Lộ equality/frequency; dễ liên kết khi dùng nhiều nơi |
| **Format-preserving tokenization/encryption** | Giữ định dạng có điều kiện | Tương thích legacy fields | Leakage và rủi ro domain nhỏ; cần đánh giá kỹ thuật |
| **Random per-dataset aliases** | Mỗi dataset có token khác | Hạn chế cross-dataset join | Khó thực hiện legitimate joins nếu không có broker |
| **Stable global pseudonym** | Một ID dùng mọi nơi | Tiện tích hợp | Theo dõi/linkage xuyên purpose, tăng blast radius |

### 8.1. Không có phương pháp tốt nhất cho mọi trường hợp

Nếu công việc chỉ cần thống kê theo khóa học và không cần gắn lại danh tính, có thể **aggregate hoặc anonymize hiệu quả** thay vì tạo token có thể tái liên kết. Nếu cần trả kết quả học tập đúng học viên, mapping có thể cần nhưng phải **giới hạn quyền và thời hạn**.

### 8.2. Stable token là trade-off

Một token ổn định cho phép phân tích dọc theo thời gian, nhưng cũng tạo **behavior profile dài hạn**. Thiết kế nên xét **time-scoped, purpose-scoped hoặc rotating pseudonyms** khi không cần liên kết vĩnh viễn.

## 9. Random token: tạo và dùng đúng cách

Một token ngẫu nhiên phục vụ làm **public pseudonym** nên được tạo bằng **bộ sinh số ngẫu nhiên mật mã (CSPRNG)** có độ dài/không gian đủ lớn, tránh đoán hoặc va chạm trong phạm vi sử dụng.

~~~text
Input:
  internal_subject_ref = private identity reference
  tenant_ref = authorized tenant
  purpose_id = learning_analytics

Vault:
  token_random = independent high-entropy value
  mapping = (tenant_ref, purpose_id, token_random, internal_subject_ref)

Analytics output:
  learner_token = token_random
  event = lesson_completed
  course_ref = course_synthetic_12
~~~

### 9.1. Không dùng số tăng dần hoặc email mã hóa yếu

Token 000001, 000002 giúp đoán số lượng đối tượng và liên kết qua tài liệu. Mã hóa Base64 của email **không phải pseudonymization an toàn**; bất cứ ai cũng giải mã được biểu diễn.

### 9.2. Bảo đảm tính duy nhất theo namespace

Cần xác định **scope của uniqueness** (tenant, purpose, token version) và ràng buộc trong storage. Mặc dù token ngẫu nhiên dài có khả năng va chạm thấp, vẫn cần xử lý collision bằng kiểm tra unique và retry tạo token.

### 9.3. Ước tính xác suất va chạm

Với không gian token gần \(2^b\) giá trị đều nhau và \(n\) token, xác suất va chạm xấp xỉ:

\[
P(\text{collision}) \approx \frac{n(n-1)}{2^{b+1}}
\]

Công thức chỉ là xấp xỉ khi \(n\) đủ nhỏ so với không gian token. Với token ngẫu nhiên dài thích hợp, nguy cơ thấp; vẫn cần CSPRNG, uniqueness checks và tránh log token như secret nếu token có thể bị dùng làm capability.

### 9.4. Token không mặc nhiên là bằng chứng được phép truy cập

Một token bút danh là **identifier**, không phải **authentication**. API không được cho bất kỳ ai biết token là đọc được hồ sơ; vẫn cần kiểm tra principal, tenant, purpose và action.

## 10. Mapping vault: thiết kế lưu trữ quan hệ tái liên kết

**Mapping vault** lưu thông tin bổ sung đủ để nối bút danh với identity. Một record có thể gồm:

| Field | Mục đích |
| --- | --- |
| tenant_ref | Cô lập khách hàng |
| purpose_id | Cô lập mục đích sử dụng |
| token | Pseudonym nhận ở dataset |
| internal_subject_ref | Danh tính nội bộ được bảo vệ |
| token_version | Quản trị rotation và migration |
| mapping_status | Active, restricted, revoked, pending deletion |
| creation_reason | Lý do phát hành token |
| effective_from/until | Thời hạn mapping có hiệu lực |
| access_policy_ref | Quy tắc ai được lookup |
| crypto_key_ref | Phiên bản khóa khi vault được mã hóa |
| retention_policy_ref | Vòng đời của mapping |
| audit_ref | Link tới evidence tối thiểu |

### 10.1. Không đưa đầy đủ hồ sơ vào vault

Mapping chỉ cần dữ liệu đủ để nối một **reference** với token. Không lưu thêm health_note, transcript hoặc lịch sử điểm nếu không cần; vault nên có giá trị cao về **bí mật mapping**, không phải kho chứa mọi dữ liệu nhạy cảm.

### 10.2. Vault nên tách data plane và control plane

**Data plane** phục vụ tokenization/re-link theo API giới hạn. **Control plane** quản trị khóa, policies, audit và maintenance. Người vận hành control plane không tự động có quyền đọc raw mappings và ngược lại.

### 10.3. Chỉ mã hóa bảng bằng cloud disk encryption chưa đủ

Disk encryption at rest bảo vệ một số kịch bản mất thiết bị nhưng không ngăn principal với SQL SELECT và quyền giải mã truy cập mappings. Cần **authorization at application/data row level, key policy, auditing và segmentation**.

## 11. HMAC keyed pseudonymization: lợi ích và giới hạn

Một pseudonym có thể được tính như:

\[
T=\operatorname{HMAC}_{K}(D\parallel I)
\]

Trong đó **K** là khóa bí mật, **D** là chuỗi domain separation được xác định rõ (ví dụ purpose/tenant/version), **I** là định danh chuẩn hóa hợp lệ. Đây là sơ đồ khái niệm, không phải implementation production có thể copy nguyên mẫu.

### 11.1. Vì sao HMAC thường tốt hơn hash email không khóa?

Hash email thông thường có thể bị thử bằng một danh sách email ứng viên. HMAC cần **secret K** để tính thử các ứng viên, giảm rủi ro đối với người chỉ có dataset bút danh nhưng không có khóa — nếu key thực sự được bảo vệ.

### 11.2. HMAC không phải encryption

Không có hàm **decrypt HMAC** để lấy lại email trực tiếp. Tuy nhiên, ai có key và danh sách email ứng viên có thể tính HMAC và so sánh token. Do đó việc rò **key, candidate set hoặc API tính token hàng loạt** là rủi ro liên kết.

### 11.3. Chuẩn hóa input là quyết định có ảnh hưởng

Một email có thể viết chữ hoa/chữ thường hoặc có quy tắc alias provider khác nhau. Việc normalize sai có thể khiến nhiều danh tính trùng hoặc mapping không đồng nhất. Xác định **identifier type, normalization function, version và chính sách đổi identity**, không dùng một thủ thuật cắt dấu/chữ số tùy tiện để “tăng tỷ lệ match”.

### 11.4. Domain separation giúp giảm join ngoài ý muốn

Không dùng cùng key/input/domain để tạo pseudonym ở marketing, learning analytics và support nếu không có nhu cầu nối dữ liệu giữa ba mục đích. Cần **tenant and purpose binding**, với cách dẫn xuất khóa được đánh giá bảo mật.

### 11.5. HMAC key là “linkage capability” ngay cả khi vault không có

Một analyst không có map nhưng nắm key HMAC có thể kiểm tra “người X có trong dataset không?” nếu biết identifier X. Cần hạn chế cả **khả năng gọi tokenization API**, không chỉ SELECT trên mapping.

## 12. Hash, salt, pepper và những nhầm lẫn phổ biến

| Thành phần | Vai trò | Điều không nên kết luận |
| --- | --- | --- |
| Hash không khóa | Biến input thành digest cố định | Không tự bảo vệ ID có miền nhỏ khỏi dictionary |
| Salt không bí mật | Làm khác kết quả của cùng input khi muối khác; hữu ích trong những mô hình nhất định | Salt công khai không tự chặn thử ứng viên |
| Pepper bí mật | Bí mật bổ sung vào phép tính phù hợp | Không bảo vệ khi pepper cùng nằm ở nơi dataset |
| HMAC key | Bảo vệ tính toán bằng secret | Không làm token vô danh khi còn khả năng link |
| Random token | Một alias không suy ra trực tiếp từ identifier | Mapping vẫn có thể bị lộ |
| Encrypted identifier | Ciphertext dưới khóa | Không ẩn danh nếu decrypt được hoặc suy diễn từ context |

### 12.1. Mã băm ngắn dễ bị dò

Một hệ thống băm **student_id** có cấu trúc 6 chữ số có miền ứng viên nhỏ. Dù dùng thuật toán hash hiện đại, attacker có thể tính thử mọi ID. Khi cần bảo vệ khỏi suy đoán, xem **HMAC với key được bảo vệ hoặc token ngẫu nhiên**, đồng thời giảm định danh phụ.

### 12.2. Salt cho password hashing không phải một mô hình pseudonymization chung

Password hashing xử lý mục tiêu xác minh bí mật người dùng, thường dùng KDF chuyên biệt. Pseudonymization phục vụ **liên kết và chuyển đổi ID**; không tự bê công thức password hashing sang data pipelines mà không xem mục tiêu, tính ổn định, privacy leakage và vận hành.

### 12.3. Tokenization không phải authentication

Một API nhận **learner_token** không được trả email hoặc hồ sơ chỉ vì token trông ngẫu nhiên. Token có thể xuất hiện trong logs, URLs và exports; phải luôn kiểm tra quyền.

## 13. Key management: master key, data key và key reference

Với một mapping vault được mã hóa, có thể dùng **envelope encryption**:

1. Dữ liệu/mapping được mã hóa bằng **data encryption key (DEK)** phù hợp.
2. DEK được **wrap** bởi **key-encryption key (KEK)** được bảo vệ trong KMS/HSM.
3. Ứng dụng chỉ nhận quyền thực hiện các thao tác mật mã được phép.
4. Key ID/version, policy và audit được gắn với ciphertext.
5. Key/credential không xuất hiện trong source code, query logs hoặc error traces.

### 13.1. Không phải mọi key đều có cùng nhiệm vụ

- **DEK:** mã hóa một tập dữ liệu hoặc record theo kiến trúc.
- **KEK:** bảo vệ DEK; có thể nằm trong KMS.
- **HMAC key:** dùng tạo/kiểm pseudonym trong domain.
- **API credential:** quyền gọi tokenization/re-link; không phải encryption key nhưng có thể là năng lực tái nhận dạng.
- **Recovery key/share:** thành phần phục hồi hoặc quorum; bảo vệ riêng.
- **Signing key:** có thể xác minh lệnh/re-link approval, không tự dùng làm khóa mã hóa mapping.

### 13.2. Phải tách key usage

Một key dùng cho **HMAC, encryption, signing và tokenization** cùng lúc có thể tạo giao thoa nguy hiểm. Xác định **algorithm, purpose, tenant, environment, allowed operations và version** cho từng key.

### 13.3. Key references cũng cần bảo vệ

Một **KMS key ARN/ID** không phải luôn là secret, nhưng có thể tiết lộ kiến trúc hoặc quyền. Không đưa toàn bộ metadata/control API vào nơi công khai; phân quyền phù hợp.

## 14. KMS và HSM: bảo vệ khóa không đồng nghĩa bảo vệ mục đích

**KMS (Key Management Service)** quản lý key lifecycle và authorization. **HSM (Hardware Security Module)** có thể cung cấp biên bảo vệ và thao tác mật mã chuyên dụng. Nhưng các hệ thống này **không tự xác định mục đích xử lý đúng hoặc liệu người gọi có quyền re-identify**.

### 14.1. Hai câu hỏi khác nhau

1. **Principal này có được dùng key để decrypt/HMAC không?** → KMS/IAM/key policy.
2. **Việc re-link subject X cho case Y có hợp pháp, cần thiết và đúng phạm vi không?** → Privacy/authorization policy.

Chỉ có câu 1 thì một service account hợp lệ có thể gọi hàng nghìn lần và tái nhận dạng toàn tập dữ liệu ngoài mục đích.

### 14.2. HSM không sửa lỗi ứng dụng

Nếu application log plaintext sau khi giải mã hoặc trả full mapping cho người dùng, key nằm trong HSM vẫn không chặn rò rỉ đầu ra. Phải bảo vệ **input, output, caller, memory, logs và network**.

### 14.3. Dịch vụ KMS nằm trong chuỗi vận hành

Cần xem vùng/điều kiện cloud, key administrator, audit, DR, credential lifecycle và rủi ro phụ thuộc. Không chỉ bật một checkbox “managed encryption”.

## 15. Envelope encryption cho mapping vault

~~~mermaid
flowchart TD
    A[Mapping entry protected input] --> B[Vault encryption service]
    B --> C[Generate/use DEK]
    C --> D[AEAD encrypt scoped mapping]
    C --> E[KMS wrap DEK with authorized KEK]
    D --> F[(Ciphertext + nonce + key ref)]
    E --> F
    G[Approved re-link request] --> H[Policy/ABAC check]
    H --> I[Vault decrypt operation]
    I --> J[KMS authorized unwrap]
    J --> K[Minimum necessary identity output]
    F --> I
    L[Audit/alert] --> H
    L --> I
~~~

### 15.1. Dùng thư viện chuẩn và authenticated encryption

Khi cần mã hóa mapping, ưu tiên **AEAD được triển khai đúng** bởi thư viện đáng tin (ví dụ AES-GCM hoặc ChaCha20-Poly1305 trong bối cảnh phù hợp), quản lý nonce/IV đúng chuẩn và bind metadata bằng **associated data (AAD)** nếu thiết kế cần.

### 15.2. AAD có thể bind tenant, purpose và version

Nếu ciphertext bị chép từ tenant A sang tenant B, AEAD có **AAD chứa tenant/purpose/record version** có thể giúp phát hiện không đúng ngữ cảnh khi giải mã. Nhưng phải đảm bảo **nguồn AAD đáng tin và quy trình thay metadata**; không nghĩ AAD thay mọi access checks.

### 15.3. Không tự nghĩ thuật toán mã hóa mới

Không tạo phép XOR, Base64 hay “dịch ký tự” để che ID. Crypto cần library, thiết kế và review, không là chỗ tối ưu code ngẫu hứng.

## 16. Key inventory: quản trị từng khóa và bí mật

Một key registry không nên chứa raw key material. Nó ghi **tham chiếu và chính sách**:

~~~yaml
# Ví dụ minh họa; không chứa bí mật thật.
key_ref: hmac-learning-analytics-tenantA-v3
key_type: HMAC
algorithm_family: approved_library_profile
protected_by: managed_kms_or_hsm
purpose_id: learning_analytics
tenant_scope: tenant_a
environment: production
status: ACTIVE
created_at: controlled_timestamp_ref
activation_ref: approved_key_change_041
allowed_operations:
  - compute_pseudonym_for_authorized_inputs
denied_operations:
  - raw_secret_export
  - bulk_cross_purpose_matching
rotation_policy_ref: approved_key_lifecycle_v2
expiry_or_review_ref: key_review_cycle
owners:
  cryptographic: security_platform
  data_purpose: learning_privacy_owner
evidence:
  - key_policy_snapshot_ref
  - sanitized_access_test_ref
backup_and_recovery:
  method: reviewed_recovery_controls
  recovery_key_shares: protected_separately
notes:
  - no_key_material_in_registry
~~~

### 16.1. Trạng thái vòng đời khóa

- **PROPOSED:** chờ review và tạo.
- **ACTIVE:** dùng cho thao tác được phép.
- **DEPRECATED_FOR_NEW_USE:** không tạo pseudonym mới nhưng có thể cần đọc dữ liệu cũ.
- **RESTRICTED/QUARANTINED:** hạn quyền khi có nghi ngờ.
- **REVOKED:** quyền thao tác bị thu hồi theo phạm vi.
- **RETIRED:** không còn sử dụng trực tiếp nhưng có thể còn theo backup/recovery policy nếu hợp lệ.
- **DESTROYED_VERIFIED:** key material được hủy trong phạm vi chứng minh được.

### 16.2. Không nhầm retired với destroyed

Nếu key đã retired trong app nhưng có backup key bundle hoặc HSM replica, vẫn có thể tồn tại khả năng giải mã. Chứng cứ key destruction phải xét **bản sao, recovery paths, cache và plaintext data còn ở nơi khác**.

### 16.3. Không đánh dấu destroyed chỉ vì xóa tên key

Xóa alias/config hoặc quyền gọi API có thể là **revocation**, không tự hủy mọi key material và không nhất thiết xóa ciphertext.

## 17. Separation of duties: ai được quyền tái liên kết?

Một mô hình vai trò:

| Vai trò | Quyền phù hợp | Quyền không nên có mặc định |
| --- | --- | --- |
| Product/data owner | Xác định purpose và trường hợp sử dụng được duyệt | Tự export toàn vault |
| Privacy/legal assessor | Đánh giá điều kiện, scope, ngoại lệ | Tự decrypt data không liên quan |
| Requester | Đề nghị re-link cho case cụ thể | Tự approve request của mình |
| Approver | Phê duyệt theo rủi ro/thẩm quyền | Tự truy xuất toàn tập nếu không có lý do |
| Re-link broker/service | Thực thi API đúng policy/scope | Chạy bulk re-link tùy ý |
| Vault operator | Vận hành availability/backup | Đọc mappings thô qua quyền admin không kiểm soát |
| KMS/key custodian | Quản lý key lifecycle | Tự đọc dataset và mọi identity |
| Analyst | Phân tích dữ liệu pseudonymized | Xem mapping/key material |
| Security auditor | Xem logs, policy và evidence | Thực hiện re-link nếu không có thẩm quyền |
| Incident responder | Break-glass có hạn theo điều kiện | Giữ quyền decrypt vĩnh viễn sau sự cố |

### 17.1. Tách custodian khóa và chủ dữ liệu

Nếu cùng một principal có **quyền xem pseudonymized dataset, mapping vault và crypto key**, nguy cơ mass re-identification cao. Có thể dùng **split admin, separate principals, quorum approval, JIT và independent audit**.

### 17.2. Không hiểu SoD là mỗi request phải có mười người ký

Áp dụng theo rủi ro: **tạo token thông thường** có thể tự động; **re-link cho DSAR có scope nhỏ** qua workflow được duyệt; **bulk re-identification** cần thẩm quyền và review chặt hơn.

### 17.3. DPO không tự động là người duy nhất giữ key

Nếu có DPO theo luật, vai trò tư vấn/giám sát và tính độc lập cần được tôn trọng. Không tự biến DPO thành người vận hành khóa, ký mọi request hoặc quyết định mục đích ngoài thẩm quyền.

## 18. Least privilege và ABAC cho re-link

Một quyền **detokenize:all** toàn production là khó kiểm soát. Cần xem các thuộc tính:

- **Caller identity/workload**.
- **Tenant/controller scope**.
- **Purpose** và operation được phép.
- **Case/reference** và approval đã xác minh.
- **Data product/record scope**.
- **Subject scope hoặc batch limit**.
- **Time window/JIT expiration**.
- **Environment** và region.
- **Output fields** tối thiểu.
- **Risk tier** và cần dual approval hay không.
- **Key and token version**.
- **Rate and volume**.
- **Device/network posture** khi phù hợp.
- **Legal hold/restriction/rights state** khi tác vụ liên quan.

### 18.1. Pseudocode cho điều kiện truy cập

~~~javascript
// Pseudocode giáo dục; không phải policy engine production.
async function canRelink(principal, request, trustedContext) {
  const decision = await approvalRegistry.get(request.approvalRef);

  if (!principal.isAuthenticated || !principal.roleAllows("relink")) {
    return deny("PRINCIPAL_NOT_AUTHORIZED");
  }
  if (!decision || !decision.isEffectiveAt(trustedContext.now)) {
    return deny("APPROVAL_MISSING_OR_EXPIRED");
  }
  if (!decision.matches({
    tenantRef: request.tenantRef,
    purposeId: request.purposeId,
    dataProduct: request.dataProduct,
    subjectScope: request.subjectScope,
    outputFields: request.outputFields
  })) {
    return deny("APPROVAL_SCOPE_MISMATCH");
  }
  if (!trustedContext.policy.allowsRelinkFor(decision, principal)) {
    return deny("PURPOSE_OR_LEGAL_CONDITION_MISMATCH");
  }
  if (request.batchSize > decision.maxBatchSize) {
    return deny("BULK_SCOPE_EXCEEDED");
  }
  return allow("APPROVED_EXACT_SCOPE");
}
~~~

### 18.2. Không tin purpose do client tự khai

Request chứa **purpose_id="security"** không tự có quyền làm security. Purpose và approval phải được **bind vào workflow/identity đã kiểm chứng**, chống đổi giá trị request để đạt quyền.

### 18.3. Key access và re-link permission phải cùng được kiểm

Ngay cả khi KMS cho phép decrypt, re-link broker phải kiểm **điều kiện nghiệp vụ/pháp lý**. Ngược lại, approval nghiệp vụ không tự cho phép dùng key ngoài security policy.

## 19. Quy trình yêu cầu tái liên kết có kiểm soát

~~~mermaid
sequenceDiagram
    participant R as Requester
    participant WF as Review workflow
    participant P as Policy / privacy
    participant B as Re-link broker
    participant V as Mapping vault
    participant K as KMS/HSM
    participant A as Audit / monitoring
    R->>WF: Case, purpose, scope, minimum output
    WF->>P: Verify authority/conditions
    P-->>WF: Approved limited decision or denial
    WF->>B: Signed/bound approval reference
    B->>B: Revalidate principal, tenant, purpose, JIT, rate
    B->>V: Retrieve exact mapping reference
    V->>K: Authorized key operation when required
    K-->>V: Controlled cryptographic result
    V-->>B: Scoped mapping result
    B->>B: Minimize output and redact unnecessary fields
    B-->>R: Approved fields only
    B->>A: Sanitized event + decision / outcome
~~~

### 19.1. Hồ sơ yêu cầu re-link

Một request tốt giải thích **ai cần, vì sao, đối tượng nào, output nào, trong bao lâu, để thực hiện nghiệp vụ/quyền nào, ai phê duyệt và bằng chứng nào được lưu**.

### 19.2. Tách “liên kết được” khỏi “được phép biết danh tính”

Một service có thể biết token thuộc cùng người để tính tổng, nhưng không cần biết **họ tên hoặc email**. Ưu tiên các thao tác trong secure enclave hoặc **join broker trả kết quả hạn chế**, không trả raw mapping khi không cần.

### 19.3. Từ chối phải có mã lý do

Ví dụ **NO_AUTHORITY, WRONG_TENANT, EXPIRED_CASE, OUTPUT_TOO_BROAD, KEY_REVOKED, RATE_LIMITED**. Error không nên tiết lộ một token có tồn tại hay không cho người không được phép.

## 20. Data minimization trong kết quả tái liên kết

Không phải mọi use case đều cần khôi phục đầy đủ profile.

| Use case | Output tối thiểu khả dĩ | Tránh |
| --- | --- | --- |
| DSAR tìm bản ghi | Mapping scoped tới internal subject reference | Full profile đưa vào worker |
| Gửi kết quả học tập cho học viên | Authorized account routing | Lộ identity trong warehouse |
| Điều tra lỗi một event | Restricted correlation ID/case | Export mọi token–email |
| Phát hiện trùng tài khoản | Có/không hoặc pair reference được duyệt | Danh sách toàn bộ người giống nhau |
| Báo cáo thống kê | Aggregate counts | Tái liên kết từng người |
| Hỗ trợ phát hành chứng chỉ | Recipient binding sau xác minh | Điểm nhạy cảm trong token vault |
| An ninh phát hiện gian lận | Signals/risk decisions theo thẩm quyền | Mass deanonymization vì tiện |

### 20.1. “Re-link everything then filter” là mô hình nguy hiểm

Nếu service giải mã mapping toàn bộ vào RAM rồi chỉ trả vài dòng, memory dumps, debug logs và crash reports có thể giữ dữ liệu không cần. Nên **filter trước phép re-link, giới hạn batch và giới hạn thời gian giữ dữ liệu rõ**.

### 20.2. Output cũng cần retention và quyền

Một tệp CSV từ re-link broker là **bản sao định danh lại**, có thể nhạy cảm hơn dataset trước đó. Cần **secure delivery, recipient binding, TTL, export restrictions, audit và deletion**.

## 21. Rate limiting và phát hiện mass re-identification

Một key bảo vệ tốt vẫn có thể bị lạm dụng nếu service được phép gọi **detokenize** hàng triệu lần.

### 21.1. Controls quan trọng

- Per-principal, per-tenant và per-purpose quotas.
- Batch size caps và paging giới hạn.
- Approval binding với **số đối tượng và thời kỳ**.
- Rate anomaly alerts.
- Detection of sequential/token enumeration.
- Step-up authentication khi rủi ro cao.
- Just-in-time grants và auto-expiry.
- Kill switch cho key usage hoặc broker endpoint.
- Review khi tăng bất thường từ use case vốn chỉ cần số ít.
- No raw identifier in audit logs.

### 21.2. Không hiển thị lỗi khác nhau làm oracle

Nếu API trả **“token X tồn tại”** cho unauthorized caller và **“token Y không tồn tại”**, attacker có thể dò danh sách. Thiết kế error responses và latency theo risk để hạn chế **existence oracle**, cùng authorization trước lookup.

### 21.3. Theo dõi số lượng nhưng không lưu kết quả

Có thể ghi **count, purpose, tenant ref, principal, action, approval, alert status** thay vì lưu nguyên danh sách tên và token vào SIEM.

## 22. Purpose separation và chống liên kết chéo dataset

Một khóa toàn cục dùng cho mọi purpose có thể cho phép join hành vi học, marketing, chăm sóc khách hàng và đánh giá nhân sự chỉ bằng một cột token.

### 22.1. Cấu trúc context gợi ý

~~~text
pseudonym domain =
  organization/service
  + tenant/controller scope
  + purpose identifier
  + data product
  + token/key version
  + optional period
~~~

Không nhất thiết đưa tất cả thuộc tính vào HMAC message; thiết kế có thể dùng **derived keys** và namespace. Quan trọng là **tính tách biệt được đánh giá và áp dụng nhất quán**.

### 22.2. Purpose-specific token

Ví dụ cùng một học viên có:

~~~text
learning_analytics_token = random stable alias within learning analytics
support_case_token = different alias within support
marketing_event_token = different alias within optional marketing
~~~

Người chỉ có ba datasets không thể trivially join bằng ID; broker chuyên trách vẫn có thể hỗ trợ một phép nối hợp lệ theo approval.

### 22.3. Tránh lộ thêm bridge table

Nếu warehouse chứa bảng **learning_token ↔ marketing_token**, việc tách token mất phần lớn giá trị. Mọi **bridge/crosswalk** là thông tin bổ sung phải nằm trong boundary bảo vệ tương đương vault.

### 22.4. Linkability không biến mất hoàn toàn

Hai datasets vẫn có thể nối nhờ **timestamp hiếm, vị trí, chương trình học đặc biệt hoặc chuỗi hành vi**. Purpose separation giảm một đường nối, không làm dữ liệu tự thành ẩn danh.

## 23. Tenant isolation: cùng một người, nhiều khách hàng

Một nền tảng SaaS có thể phục vụ hai trường hoặc tổ chức. Một học viên có thể xuất hiện ở cả hai; các hợp đồng, vai trò và mục đích có thể khác nhau.

### 23.1. Không tạo stable global learner token cho tất cả tenants khi không cần

Global ID giúp theo dõi xuyên trường và có nguy cơ liên kết ngoài kỳ vọng của người học. Dùng **per-tenant alias và per-purpose scope** khi phù hợp; nếu cần federation/join, có **mục đích, điều kiện và broker** riêng.

### 23.2. Thử nghiệm cross-tenant

Tạo tenant A/B với cùng synthetic email và cùng numeric local ID:

1. Token của A không được tự bằng token của B nếu policy đòi cô lập.
2. Người dùng A không truy vấn mapping B.
3. Tokenization API phải dùng tenant từ **trusted authorization context**, không chỉ body do client cung cấp.
4. Re-link operation có approval A không được dùng trên B.
5. HMAC key/version hoặc namespace phải hạn chế join ngoài ý muốn.
6. Vendor export không chứa crosswalk hai tenants.

### 23.3. Cô lập key vật lý hay logic?

Có thể dùng **key tách riêng** hoặc derived keys/cryptographic domain isolation đã review. Không có một quy tắc chung cho mọi dịch vụ; chọn theo số tenants, blast radius, hiệu năng, recovery và nghĩa vụ hợp đồng.

## 24. Versioning: token và mapping không sống mãi một dạng

Một hệ thống trưởng thành cần quản lý **token version, key version, normalization version, mapping schema version và policy version**.

### 24.1. Không nhầm các version

| Version | Điều thay đổi |
| --- | --- |
| token_version | Quy tắc phát hành alias |
| crypto_key_version | Khóa mã hóa/định danh HMAC |
| identifier_normalization_version | Cách chuẩn hóa nguồn ID |
| mapping_schema_version | Trường trong vault |
| re-link_policy_version | Ai được gọi, purpose, output và điều kiện |
| data_contract_version | Bên nhận cần token nào, fields nào |
| approval_version | Quyết định cụ thể gắn với workflow |
| retention_policy_version | Vòng đời mapping và descendants |

### 24.2. Vì sao cần version trong payload?

Một event cũ có token v1 gửi tới consumer dùng key v3 có thể không map được. Nếu consumer tự đoán ID bằng email, nó tạo rủi ro mới. Cần **versioned lookup, controlled migration và trạng thái lỗi rõ**, không fallback tùy tiện sang bảng mapping không được duyệt.

### 24.3. Không lưu vĩnh viễn mọi version để tiện debug

Mỗi key/mapping version còn tồn tại mở thêm khả năng re-link. Phải có **retention, retirement, destruction/revocation và dependent-copy inventory**.

## 25. Audit trail của re-link: chứng minh đủ mà không sao chép dữ liệu thừa

Một log tái liên kết nên giúp kiểm tra **ai đã làm, cho mục đích nào, với scope nào, kết quả ra sao**, nhưng không tạo một bản đầy đủ của mapping.

~~~yaml
event_id: relink-audit-synthetic-041
event_type: RELINK_REQUEST_EXECUTED
principal_ref: protected_workload_or_operator_ref
decision_ref: approved_case_041
tenant_ref: tenant_a
purpose_id: learner_rights_response
data_product: learning_progress
requested_subject_count: 1
approved_max_subject_count: 1
output_field_categories:
  - authorized_subject_reference
key_reference: protected_key_alias_v3
token_version: 3
operation_state: VERIFIED_SCOPED
timestamp: verified_timestamp_ref
evidence_ref: sanitized_decision_record
raw_mapping_logged: false
key_material_logged: false
audit_retention_policy: separately_reviewed
~~~

### 25.1. Có thể audit mà không ghi danh sách người

Với re-link số lượng nhỏ, audit theo **case/subject reference bảo vệ** có thể đủ. Với job nhiều đối tượng, dùng **scope hash, counts, source ID references và approval** thay danh sách raw email toàn bộ.

### 25.2. Audit phải chống sửa/xóa trái quyền

Tách quyền **thực hiện re-link** và quyền **quản trị/xóa audit**; có integrity controls, access reviews và các cách kiểm tra bất thường. Tuy vậy, audit vẫn có **purpose, retention và quyền liên quan**, không giữ vô hạn tùy tiện.

## 26. Key rotation: thay khóa không được làm mất tính đúng của mapping

**Key rotation** thay một khóa đang hoạt động bằng khóa mới theo quy trình được đánh giá. Với hệ thống tái liên kết, phải phân biệt **đổi khóa mã hóa vault** với **đổi khóa dùng tạo pseudonym**:

- **Rotate KEK:** có thể rewrap DEKs mà không thay đổi token hoặc mapping.
- **Rotate DEK:** có thể cần decrypt/re-encrypt mappings, theo lô an toàn và xác minh.
- **Rotate HMAC key:** có thể thay đổi pseudonym của cùng một identifier, khiến joins cũ và consumer không còn hiểu nhau.
- **Rotate token namespace:** có thể phát hành alias mới và lập bản đối chiếu có kiểm soát trong giai đoạn chuyển tiếp.
- **Rotate API credential:** thu hồi quyền gọi broker; không nhất thiết thay cryptographic material.

### 26.1. Kế hoạch rotation gồm những gì?

1. Inventory nơi khóa đang được dùng và có thể tồn tại.
2. Phân biệt khóa active, previous versions, legacy tokens và derived mappings.
3. Xác định rủi ro và lý do: lịch định kỳ, incident, thuật toán/kiến trúc đổi, tenant offboarding.
4. Chuẩn bị key mới trong KMS/HSM/secret boundary phù hợp.
5. Gắn **version** vào ciphertext/token/lookup operation.
6. Thử phát hành token mới trên dataset giả, kiểm tra non-collision và isolation.
7. Hỗ trợ **dual-read** hoặc controlled transition khi thật sự cần.
8. Không cho client/analyst tự chọn dùng key cũ để vượt chính sách.
9. Giảm dần quyền tạo token mới bằng khóa cũ.
10. Di chuyển những dependencies cần giữ hợp lệ.
11. Reconcile source-to-token-to-consumer mapping.
12. Đánh giá thời điểm revoke/retire/destroy các version cũ.
13. Xác minh backups, recovery key shares và caches.
14. Có runbook rollback **cấu hình** mà không phục hồi khả năng re-link trái điều kiện.
15. Lưu evidence tối thiểu về phiên bản, phạm vi và outcome.

### 26.2. Key rotation không có nghĩa mọi token phải đổi

Nếu chỉ rewrap DEK bằng KEK mới, token có thể giữ nguyên. Nếu đổi HMAC key mà token là đầu ra HMAC, token thường thay đổi. Quyết định phụ thuộc thuật toán và kiến trúc; **không tự đổi mọi bút danh chỉ vì lịch rotate KMS root key**.

### 26.3. Vì sao không nên delete old key ngay?

Dữ liệu/backup còn hợp lệ có thể cần khóa cũ để thực hiện **rights requests, restore hoặc cleanup**. Hủy sớm có thể làm mất khả năng truy cập dữ liệu phải giữ hoặc dẫn tới sai lệch không thể khắc phục. Ngược lại, giữ khóa cũ vô thời hạn tạo nguy cơ. Cần **dependency graph và retirement policy**.

## 27. Chiến lược chuyển đổi token với dual-version

Khi chuyển token v1 sang v2, hệ thống có thể có giai đoạn cùng tồn tại:

~~~mermaid
flowchart TD
    A[(Identity source)] --> B[Token issuer v2]
    B --> C[(Vault v2)]
    D[(Legacy pseudonymized data v1)] --> E[Authorized migration broker]
    E --> F[(Pseudonymized data v2)]
    G[(Vault v1)] --> E
    C --> E
    H[Migration authorization and controls] --> E
    E --> I[Reconciliation and evidence]
    I --> J{All required descendants migrated?}
    J -->|No| K[Quarantine exceptions and retry]
    K --> E
    J -->|Yes| L[Retire old generation and rights]
~~~

### 27.1. Không lập bảng bridge ở data mart chung

Nếu mục tiêu tách v1/v2 là giảm linkability, một bảng **v1_token ↔ v2_token** ở analytics mart sẽ làm yếu thiết kế. Bridge chỉ nên nằm ở **trusted migration/re-link boundary**, với TTL và quyền theo nhiệm vụ.

### 27.2. Đừng tạo token v2 bằng cách biến đổi công khai token v1

Một phép cộng hằng số, mã hóa Base64 hoặc hash công khai của v1 có thể cho phép mọi bên liên kết hai generation. Khi cần unlinkability, dùng **random token mapping hoặc keyed transformation** theo domain được duyệt, có threat review.

### 27.3. Migration phải có rollback an toàn

Rollback schema hoặc service cần xử lý **partial migration, version conflicts, old-key access và effect on rights**. Không tự bật lại crosswalk cũ cho mọi analyst chỉ để sửa lỗi report.

### 27.4. Test các trạng thái giữa chừng

- Record chỉ có v1.
- Record có v1/v2 mapping đúng.
- Token v2 sinh hai lần do retry.
- Một consumer còn dùng v1 ngoài chính sách.
- Mapping v1 đã revoked trước khi consumer migrate.
- External vendor chỉ nhận v1.
- Một legal hold hợp lệ giữ legacy mappings có phạm vi.
- DSAR tới khi v1/v2 cùng tồn tại.
- Backup restore mang trạng thái v1 cũ.
- A/B tenants dùng các lịch migration khác nhau.

## 28. Revocation và key compromise khác rotation định kỳ

Một key bị nghi lộ cần phản ứng khác rotation có kế hoạch. Nếu attacker đã thấy **dataset và khóa HMAC**, việc chỉ thay key cho token mới **không xóa khả năng liên kết token cũ đã lộ**.

### 28.1. Những lựa chọn response tùy tình huống

- Ngừng hoặc giới hạn re-link/tokenization endpoints.
- Thu hồi compromised credentials và active sessions.
- Khóa/suspend key usage theo incident policy.
- Giữ evidence an toàn để điều tra phạm vi.
- Xác định dataset/copies/token generations có thể bị ảnh hưởng.
- Kiểm tra key đã được export, dùng qua API hay chỉ có quyền gián tiếp.
- Đánh giá attacker có identifiers candidates không.
- Đánh giá logs, vault backups và data processor chain.
- Rotate/rekey/re-tokenize những luồng cần và còn khả thi.
- Áp biện pháp bù trừ: ngăn data access, giảm output, rate limiting.
- Đánh giá nghĩa vụ thông báo/khắc phục theo luật, không tự kết luận.
- Review root cause, least privilege và separation of duties.
- Kiểm tra các phiên bản khóa/backup để tránh compromised key được restore lại.

### 28.2. Đừng vội “destroy key” trước khi đánh giá

Hủy key ngay có thể **phá khả năng xử lý quyền/xóa, lưu trữ bắt buộc hoặc điều tra sự cố**. Cần quyền ra quyết định, cách ly, containment và nghĩa vụ pháp lý. Hủy cũng không thu hồi **plaintext đã bị lộ** hoặc token đã được kẻ tấn công liên kết.

### 28.3. Key không bị export vẫn có thể bị lạm dụng

Một attacker chiếm workload với quyền gọi **HMAC/Decrypt trong KMS** có thể thực hiện nhiều phép tính và thu kết quả mà không lấy raw key. Monitoring phải bao phủ **use events, input volume và output behavior**, không chỉ cảnh báo secret export.

## 29. Key destruction có làm dữ liệu thành anonymous không?

**Không nên tự kết luận.** Hủy secret hoặc mapping có thể làm một đường tái liên kết trở nên không khả thi, nhưng dataset có thể vẫn chứa:

- Quasi-identifiers hiếm.
- Stable cross-dataset token.
- Bộ metadata truy cập/brower/device liên kết.
- Văn bản tự do có tên người.
- Vị trí và timestamp đủ đặc trưng.
- Kết quả học tập có thể đối chiếu roster công khai.
- Output AI chứa thông tin nhận dạng.
- Bản sao mapping/key ở backup hoặc vendor.
- ID lookup tồn tại ở các hệ thống khác.

### 29.1. Hai câu hỏi cần tách

1. **Key material và mapping thật sự không còn sử dụng/khôi phục được trong phạm vi đã kiểm?**
2. **Dữ liệu còn có thể gắn với cá nhân bằng các phương tiện hợp lý khác không?**

Chỉ câu 1 PASS thì chưa đủ để kết luận câu 2 PASS.

### 29.2. Crypto-erasure và giới hạn

Khi dữ liệu chỉ tồn tại dưới bản mã được bảo vệ bằng một key riêng và key đã được hủy đáng tin, **cryptographic erasure** có thể là biện pháp hữu ích tùy hệ thống. Nhưng phải kiểm tra **plaintext copies, key backups, key reuse, snapshots, cache, logs và kết quả đã xuất**. Với pseudonymized dataset, hủy mapping không tự bảo đảm anonymization.

### 29.3. Proof of destruction nên nêu phạm vi

Một báo cáo “key removed” cần mô tả **key ID/version, nơi lưu, những bản sao/recovery path đã kiểm, thời điểm, phương thức và limitations**. Không hứa “không một ai trên thế giới có thể tái nhận dạng”.

## 30. Backup, disaster recovery và khả năng khôi phục khóa cũ

Một re-linking vault chỉ được bảo vệ ở production nhưng backup của mapping table hoặc KMS metadata bị mở rộng quyền có thể phá toàn bộ mô hình.

### 30.1. Các lớp backup cần kiểm

| Lớp | Câu hỏi |
| --- | --- |
| Mapping vault snapshot | Có chứa token–identity pairs không, ai có thể restore? |
| Encrypted data backup | Khóa/KEK ở đâu, có khả năng decrypt sau restore? |
| HSM/KMS key material | Cơ chế backup, quorum, alias, deletion semantics? |
| IaC/config backup | Có chứa secret, privileged policy hoặc role binding không? |
| CI/CD secret cache | Key/credential có trong build logs/artifacts không? |
| Vendor export | Mapping được chia sẻ hay vendor có thể rebuild? |
| Cold archive | Retention và deletion có phù hợp không? |
| DR environment | Quyền có giống production, có internet/analytics rộng hơn không? |
| Operator workstation | Có key dump, mapping CSV hoặc restore bundle không? |

### 30.2. Restore là điểm cấp quyền nhạy cảm

Restore mapping vault có thể tái tạo những quyền re-link đã bị revoke trước đó. Quy trình cần:

1. Khôi phục vào môi trường **isolated/quarantined**.
2. Nạp trạng thái **key revocation, policy decisions, retention, rights requests** hiện hành.
3. Kiểm tra không có credential/key revoked được tự hoạt hóa.
4. Kiểm chứng ACL, network, tenant và purpose scopes.
5. Thử bằng token tổng hợp, không mở toàn bảng cho tester.
6. Chỉ đưa service vào production khi các cổng bắt buộc PASS.
7. Đối chiếu hậu duệ, logs và sync queues.

### 30.3. Nếu vault mất khả năng phục hồi?

Một số nhiệm vụ hợp pháp có thể không thực hiện được. Phải có **threat-informed recovery plan** phù hợp với bảo vệ dữ liệu, thay vì giữ một bản mapping plaintext “dự phòng” trên drive của nhân viên.

## 31. Break-glass: truy cập khẩn cấp không phải quyền vĩnh viễn

Trong sự cố có thể cần re-link một tập nhỏ token để xác định người bị ảnh hưởng. **Break-glass** cho phép tạm cấp quyền ngoài luồng chuẩn khi có điều kiện khẩn được duyệt.

### 31.1. Kiểm soát đề xuất

- Tiêu chí emergency rõ, không áp cho sự tiện lợi.
- Identity mạnh và MFA/step-up khi phù hợp.
- Case/incident ID và lý do.
- Phạm vi **data product, tenant, subject count, output** tối thiểu.
- Quyền JIT, thời lượng ngắn, auto revoke.
- Independent approval hoặc hậu kiểm độc lập theo mức rủi ro.
- Audit tamper-evident không chứa raw mapping.
- Alert ngay cho security/privacy owners theo quy trình.
- Giới hạn export/bulk operations.
- Không cho tự xóa audit hoặc cấp quyền không giới hạn.
- Post-incident review và kiểm tra copies đã được tạo.

### 31.2. Khi hệ thống phê duyệt bị outage

Có thể định nghĩa **quorum emergency workflow** nhưng phải được chuẩn bị trước và giới hạn. Không nên dùng một “root password bí mật” được chuyền qua chat như phương án break-glass.

### 31.3. Xem lại dữ liệu được tiết lộ sau emergency

Ngay cả khi truy cập được phép, output có thể đã lưu ở incident document. Cần **retention/rights/recipient checks** cho các bản mới, không mặc định công cụ sự cố luôn có cùng quyền như vault.

## 32. Re-linking và quyền của chủ thể dữ liệu

Đôi khi tổ chức cần re-link để thực hiện **truy cập, sửa, xóa, hạn chế hoặc quyền khác** theo luật. Nhưng quy trình phải xác minh **người yêu cầu là ai, data scope nào, controller/processor role và các ngoại lệ**.

### 32.1. Re-link để thực hiện quyền không có nghĩa mở quyền cho mọi analyst

Một DSAR worker có thể cần ánh xạ **account_ref → analytics_token** để tìm bản ghi; không cần cấp quyền **token → tất cả email và hồ sơ** cho bộ phận phân tích.

### 32.2. Luồng gợi ý

~~~mermaid
sequenceDiagram
    participant DS as Data subject
    participant C as Controller/rights team
    participant R as Rights workflow
    participant B as Controlled re-link broker
    participant V as Token vault
    participant D as Pseudonymized datasets
    DS->>C: Yêu cầu theo luật
    C->>R: Xác minh và xác định scope
    R->>B: Case-bound lookup approved
    B->>V: Resolve exact tokens for subject/purpose
    V-->>B: Scoped token references
    B-->>R: Minimum mapping references
    R->>D: Locate/process applicable records
    D-->>R: Scoped outcomes
    R-->>C: Result, exceptions, evidence
    C-->>DS: Phản hồi đúng nghĩa vụ
~~~

### 32.3. Có thể cần kiểm tra người thứ ba

Một support conversation có dữ liệu về học viên và giáo viên khác. Re-link và xuất mọi thông tin liên quan một token có thể làm lộ quyền riêng tư của bên thứ ba; cần **redaction và phạm vi phản hồi** theo luật.

### 32.4. Không làm mất khả năng thực hiện quyền một cách tùy tiện

Nếu mapping là công cụ duy nhất để tìm dữ liệu phục vụ nghĩa vụ vẫn đang áp dụng, **destroy key trước khi rights workflow hoàn tất** có thể gây vấn đề. Cần thiết kế vòng đời phối hợp **xóa dữ liệu, xóa mapping và evidence** theo quyết định hợp lệ.

## 33. Xóa dữ liệu cá nhân và xóa mapping: thứ tự nào đúng?

Không có một thứ tự chung cho mọi hệ thống, nhưng cần tránh:

- Xóa mapping quá sớm khiến downstream **không tìm được token** cần xử lý.
- Giữ mapping quá lâu sau khi mục đích và nghĩa vụ hết, làm tồn tại khả năng re-link không cần.
- Xóa token ở warehouse nhưng giữ original identity copy ở vendor.
- Xóa key version cũ trong khi backup cần phải reconcile khi restore.
- Rebuild mapping từ log/ETL sau khi đã dispose.
- Giữ tokenization events đủ để tái tạo mapping ngoài vault.

### 33.1. Gợi ý sequence theo quyết định có thẩm quyền

1. Xác minh phạm vi, nghĩa vụ và legal holds.
2. Lấy danh sách **tokens/descendant references** cần cho disposal hoặc restriction.
3. Ghi **bounded, protected work references** trong workflow.
4. Thực thi downstream actions ở các systems liên quan.
5. Đối chiếu per-system outcomes và external processors.
6. Quản trị backup/restore và ngăn re-ingest/re-link sai.
7. Xử lý vault mapping/key/crosswalk theo retention đã duyệt.
8. Giữ evidence tối thiểu, không lưu raw mapping.
9. Kiểm chứng lại không còn đường liên kết không phù hợp trong phạm vi test.
10. Đóng case đúng thực tế và điều kiện pháp lý.

### 33.2. Không hứa xóa vật lý tất cả backup tức thời

Có thể cần vòng đời backup và **restore reconciliation**, cùng biện pháp hạn chế quyền, dựa vào nghĩa vụ và công nghệ. Nhưng backup không là lý do chung để giữ mọi mapping không thời hạn.

### 33.3. Deletion tombstone cũng có thể là dữ liệu cá nhân

Một ledger ghi token đã disposed có thể vẫn link đến người. Nó cần **purpose/retention/ACL**, không biến thành registry nhận dạng vĩnh viễn vì tiện chống reimport.

## 34. Retention của mapping và token phải được quyết định riêng

Dữ liệu pseudonymized có thể có thời hạn khác **mapping**. Không tự đặt mapping tồn tại lâu hơn vì “không chứa dữ liệu nhạy cảm”.

| Thành phần | Điều phải hỏi |
| --- | --- |
| Identity source | Cần giữ cho mục đích/luật nào? |
| Token mapping | Còn nhu cầu lawful re-link hay rights support nào? |
| HMAC key | Dùng sinh/kiểm token ở domain nào, phiên bản nào? |
| DEK/KEK | Còn ciphertext hợp lệ nào cần giải mã/restore? |
| Event logs | Có lưu input, token hoặc mapping không? |
| Analytics data | Mục đích và kỳ phân tích còn cần? |
| Recovery copies | Có thể phục hồi revoked mapping không? |
| DSAR evidence | Cần gì để chứng minh mà không tái tạo full mapping? |
| Vendor copies | Hợp đồng và luồng xóa ở subprocessor? |
| Incident holds | Có ngoại lệ giữ có hiệu lực và phạm vi nào? |

### 34.1. Tránh “mapping sống lâu hơn tất cả dữ liệu” không có lý do

Nếu data product đã disposed và không còn nghĩa vụ, bảng mapping có thể trở thành bản sao thông tin cá nhân không cần. Cần **lifecycle policy**, không để vault như kho lưu vĩnh viễn.

### 34.2. Tránh “xóa mapping ngay” khi đang phải đối soát

Một DSAR hoặc vendor offboarding có thể cần ánh xạ trong thời gian xử lý hợp lệ. Có thể **restrict mapping for workflow only** rồi dispose theo điều kiện khi hoàn tất, không cho analyst tự dùng.

### 34.3. Các phiên bản key khác nhau có tuổi đời khác nhau

Key v1 có thể cần giới hạn chỉ để đọc legacy ciphertext trong kỳ chuyển đổi; v2 ACTIVE cho new tokens. Phải tách **create permission vs read/verify permission**, không cấp full quyền chỉ vì còn key.

## 35. Data export và chia sẻ cho processor/subprocessor

Một bộ dữ liệu pseudonymized có thể được gửi cho đối tác phân tích, nhà cung cấp cloud, email processor, AI vendor hoặc chuyên gia nghiên cứu. Các bên nhận có thể nắm dữ liệu bổ trợ để tái liên kết.

### 35.1. Đừng chuyển mapping cùng dataset

Nếu recipient nhận **tokenized dataset và token↔email mapping** trong cùng gói, pseudonymization hầu như không giảm nguy cơ quy danh ở recipient. Chỉ chia sẻ thông tin bổ sung khi **thật sự cần, có thẩm quyền và controls tương ứng**, có thể qua broker hạn chế.

### 35.2. Hợp đồng không thay kiểm soát kỹ thuật

Một DPA/NDA có thể ràng buộc bên xử lý, nhưng cần xem **payload thật, keys, access, retention, logs, subprocessor, support location và kỹ thuật chống join**. Không gửi key HMAC cho vendor chỉ vì hợp đồng đã ký.

### 35.3. Data contract mẫu

~~~yaml
outbound_data_contract: learning_research_v2
purpose_id: approved_learning_research
recipient_ref: vetted_research_processor
data_categories:
  - pseudonymized_learning_events
fields_allowed:
  - scoped_random_learner_token
  - synthetic_or_coarse_course_category
  - relevant_event_date_bucket
fields_disallowed:
  - email
  - full_name
  - national_identifier
  - raw_telephone
  - private_support_note
  - global_cross_tenant_user_id
  - mapping_table_or_key_material
controls:
  purpose_scoped_token: required
  row_scope: controller_approved_subset
  re_link_access: not_granted_to_recipient
  retention: per_approved_contract
  onward_sharing: per_approved_conditions
  export_encryption: approved_transport_and_storage
  tests: schema_and_linkability_review
status: example_requires_real_approval
~~~

### 35.4. Bên nhận có thể tự tái nhận dạng từ dữ liệu khác

Ngay cả khi không gửi mapping, dữ liệu về **khóa học rất hiếm, thời gian và thành tích** có thể khớp với danh sách công khai. Đánh giá dữ liệu và khả năng của recipient, không chỉ hợp đồng “không được nhận dạng lại”.

## 36. Cross-border processing và khóa tái liên kết

Dữ liệu pseudonymized vẫn có thể là dữ liệu cá nhân trong luật áp dụng, nên **chuyển dữ liệu xuyên biên giới** phải được đánh giá theo điều kiện và vai trò cụ thể, không tự miễn vì đã tokenized.

### 36.1. Những trường hợp cần xem

- Pseudonymized dataset ở một quốc gia, mapping vault ở quốc gia khác.
- Processor/subprocessor có quyền gọi detokenization API từ xa.
- KMS/HSM nằm ở vùng khác với dữ liệu.
- Support staff ở nước khác có JIT re-link.
- Mapping backup chuyển qua vùng mới.
- HMAC service ở EEA được gọi từ importer ở nước thứ ba.
- Một model provider có thể suy ra danh tính từ context dù không có mapping.
- Một cloud operator có thể truy cập cả data và key policy.

### 36.2. “Khóa giữ trong EEA” không tự làm dữ liệu ngoài EEA vô danh

Phải xem **phương tiện hợp lý để nhận dạng, quyền, contractual role, linked attributes và luật chuyển áp dụng**. Việc tách key ở một vùng có thể là biện pháp giảm rủi ro quan trọng nhưng không tự trả lời toàn bộ câu hỏi pháp lý.

### 36.3. Cơ chế chuyển riêng biệt

Nếu GDPR Chương V áp dụng, cần đánh giá cơ chế phù hợp như **adequacy, safeguards/SCC khi thích hợp, TIA hoặc derogation có điều kiện**; các nghĩa vụ Việt Nam và quốc gia khác được đánh giá độc lập theo phạm vi hiện hành. Không coi HMAC là “giấy phép” bỏ qua transfer review.

## 37. Linkage risk không cần key: quasi-identifiers và dữ liệu ngoài

Một bộ dữ liệu có thể chứa learner_token ngẫu nhiên, nhưng vẫn còn **giới tính, độ tuổi, lớp, huyện, ngày thi và điểm số**. Nếu một lớp có đúng một học viên tham gia khóa đặc biệt, người khác có thể suy ra token đó thuộc ai.

### 37.1. Các kỹ thuật suy luận thường gặp

- **Uniqueness:** nhóm thuộc tính rất hiếm.
- **Cross-dataset join:** hai tập có chung thời gian/lộ trình hành vi.
- **Membership inference:** nhận biết ai có mặt trong tập.
- **Attribute inference:** suy đoán thuộc tính nhạy cảm từ đặc điểm khác.
- **Temporal correlation:** ghép chuỗi sự kiện theo thời điểm.
- **Location trace:** ghép lịch đi học/đăng nhập.
- **Graph linkage:** nhận ra qua quan hệ bạn bè, lớp, giáo viên.
- **Text matching:** tên người hoặc câu nói đặc thù trong free text.
- **Model output inference:** AI có thể tiết lộ thông tin từ dữ liệu đã thấy.

### 37.2. Đánh giá dữ liệu với giả định về đối tượng nhận

Một analyst nội bộ, nhà nghiên cứu được kiểm soát và người đọc một tập open data có **năng lực và dữ liệu bổ trợ khác nhau**. Mức bảo vệ cần xét **recipients, incentives, available auxiliary information, thời gian/chi phí và biện pháp tổ chức**.

### 37.3. Không dùng k-anonymity như dấu “anonymous guaranteed”

**k-anonymity** có thể giảm singling out theo tập quasi-identifiers xác định nhưng có giới hạn trước **homogeneity, background knowledge, composition và linkage**. Các kỹ thuật khác như l-diversity, t-closeness hoặc differential privacy cũng có điều kiện/giới hạn riêng; cần chọn theo mục tiêu và threat model.

### 37.4. Một token ngẫu nhiên dài không sửa dataset có thông tin hiếm

Nếu record có mô tả “người duy nhất đạt giải X ở trường Y tuần Z”, attacker không cần mapping key. **Data minimization, generalization, suppression và access control** cần được xét thêm.

## 38. Privacy review khi cân nhắc mở rộng re-link

Những thay đổi đáng kích hoạt privacy/security review:

- Dùng một token ở purpose mới.
- Bật cross-tenant correlation.
- Cho analyst quyền gọi re-link broker.
- Tăng batch size hoặc mở API hàng loạt.
- Bổ sung mapping source hoặc nhập dữ liệu từ vendor.
- Tách/hợp nhất legal entities hoặc chuyển controller.
- Migrate key/token version.
- Thay cách normalize ID.
- Dùng dữ liệu cho AI profiling.
- Thêm dữ liệu trẻ em/nhạy cảm.
- Đổi môi trường, vùng hoặc support location.
- Cho phép dữ liệu pseudonymized xuất ra bên thứ ba.
- Thêm subprocessor có quyền KMS/token API.
- Thay retention hoặc việc hủy mapping.
- Bật logging full input/output của broker.
- Thay cơ chế backup/DR.
- Dùng deterministic token mới ở dataset trước đây unlinkable.

### 38.1. Đánh giá necessity trước khi mở quyền

Câu hỏi đầu tiên không phải **“làm sao cấp quyền?”** mà là **“mục đích nào cần tái liên kết, có thể trả aggregate/yes-no hoặc chạy query trong enclave thay không?”**

### 38.2. Review không chỉ xét encryption algorithm

Ngay cả với HMAC chuẩn, nếu data mart và vendor sử dụng **một token ổn định toàn cầu**, rủi ro theo dõi xuyên mục đích vẫn cao. Xem **luồng xử lý và mô hình quyền**.

## 39. PIA/DPIA cho năng lực tái liên kết

Một PIA có thể xem **lợi ích hợp pháp/nhu cầu, tính tương xứng, quyền, rủi ro nhận dạng và phương án giảm**. Khi GDPR áp dụng, DPIA theo Điều 35 là yêu cầu khi hoạt động **có khả năng dẫn đến rủi ro cao** đối với quyền và tự do cá nhân, theo điều kiện cụ thể.

### 39.1. Trigger đáng sàng lọc

- Dữ liệu sức khỏe hoặc loại nhạy cảm.
- Dữ liệu trẻ em hoặc người dễ bị tổn thương.
- Profiling, AI quyết định/ảnh hưởng đáng kể.
- Monitoring hành vi diện rộng.
- Khả năng join nhiều data products.
- Key master có blast radius trên nhiều tenants.
- Mass re-identification hoặc bulk export.
- Dữ liệu chia sẻ cho external researchers/vendors.
- Chuyển dữ liệu đến nhiều quốc gia/subprocessors.
- Khả năng lộ danh tính từ attributes dù key vẫn an toàn.
- Long-lived stable pseudonyms.
- DSAR/deletion không thể thực hiện do thiết kế token/key.

### 39.2. Risk statement cần cụ thể

~~~text
Nếu [khóa/mapping hoặc re-link API bị lạm dụng],
người có quyền [principal/vendor/attacker] có thể [nối token với danh tính
hoặc liên kết hoạt động giữa purposes],
ảnh hưởng tới [nhóm chủ thể],
gây [lộ thông tin học tập/sức khỏe/kỳ thị/theo dõi/hạn chế quyền],
do [quyền quá rộng hoặc dữ liệu bổ trợ].
~~~

### 39.3. Các phương án ít rủi ro hơn

1. Không cần re-link; chỉ xuất aggregate.
2. Dùng token khác theo purpose/tenant.
3. Giảm độ chi tiết thời gian/vị trí.
4. Chạy join trong protected enclave, chỉ trả result tối thiểu.
5. Dùng query mediated thay cấp vault SELECT.
6. Hạn chế output/batch/rate và audit.
7. Không giữ mapping lâu hơn cần thiết.
8. Chọn provider không cần key/material.
9. Loại bỏ raw free text và rare attributes.
10. Không triển khai use case nếu không đáp ứng điều kiện bảo vệ.

### 39.4. Pseudonymization là biện pháp bảo vệ, không tự thay DPIA

Một hồ sơ DPIA không thể chỉ ghi “đã hash user_id, risk resolved”; cần phân tích **thông tin bổ sung, linkability, người có quyền, khả năng suy diễn, bản sao, retention và hậu quả**.

## 40. Key access reviews: rà soát quyền theo thời gian

Quyền từng phù hợp có thể trở thành quá rộng sau khi nhân sự chuyển nhóm, hệ thống bị đổi hoặc case kết thúc.

### 40.1. Một đợt access review nên kiểm tra

- Ai có quyền **create token**?
- Ai có quyền **re-link một token**?
- Ai có quyền **bulk re-link**?
- Ai có quyền **decrypt vault backup**?
- Ai quản trị KMS/HSM và key policy?
- Ai có thể **grant role** hoặc đổi approval?
- Ai có quyền xuất mapping/query trực tiếp?
- Service account nào không còn chủ sử dụng?
- Credentials có long-lived hoặc scope quá rộng?
- Có principal nào truy cập cả dataset và vault?
- Các quyền JIT có tự hết hạn?
- Có dùng cùng credentials giữa dev/staging/prod?
- Có vendor/subprocessor được cấp quyền không phù hợp?
- Có emergency accounts chưa hậu kiểm?
- Có người đang giữ re-link outputs trong thư mục chia sẻ?

### 40.2. Đừng chỉ đọc IAM policy trên giấy

Thực hiện **negative tests** với test principals và data tổng hợp: analyst không xem vault; tokenization service không export mappings; KMS admin không tự chạy bulk detokenization; support role không truy cập tenant khác.

### 40.3. Drift phát sinh sau deploy

CI có thể kiểm PR, nhưng một operator vẫn có thể đổi IAM, cấp key grant hoặc disable audit qua console. Cần **runtime configuration inventory và cảnh báo thay đổi**.

## 41. Những điểm khó kiểm soát: logs, crash dumps và CI/CD secrets

Bí mật có thể xuất hiện trong môi trường ít được chú ý:

| Nơi | Rủi ro | Hướng kiểm soát |
| --- | --- | --- |
| Application logs | Log token↔identity/plaintext sau lookup | Structured minimal logging, redact |
| Crash dumps | Memory chứa keys hoặc batch mappings | Dump protection, restricted retention |
| APM traces | Span attributes chứa email và token | Source-side allowlist |
| CI pipelines | Secret in build vars/artifacts | Secret manager, short-lived identity |
| Developer notebooks | Export mapping để debug | Synthetic data, privileged environment |
| Support tickets | Paste token + email vào chat | Case reference, minimize/sanitize |
| Screenshots | Mapping UI lộ trên màn hình | Access policy, training, endpoint controls |
| Browser dev tools | Key hoặc detokenization result trên client | Không expose secret/relink API ngoài cần |
| Metrics labels | Email/token ổn định trong dashboard | Aggregate categories, no raw identifiers |
| Error retries | Raw request body bị lặp vào DLQ | Minimal envelopes, retention |
| Backup snapshots | Key material hoặc plaintext mapping | Scoped, encrypted, audited recovery |
| Container environment | Secret in env/crash introspection | Workload identity/secrets policy |

### 41.1. Không đưa HMAC key tới browser/mobile app

Code phía client có thể bị phân tích/trích xuất. Một key chung tải tới nhiều thiết bị coi như không bảo vệ đáng tin. Nếu cần tokenization ở client, thiết kế phải xem **public token identifiers, backend broker hoặc cryptographic protocol phù hợp**, không hardcode master secret trong app.

### 41.2. Secret scanning không thay kiểm soát runtime

Kiểm commit/tệp giúp phát hiện key bị nhúng, nhưng vẫn cần **KMS authorization, workload identity, rotation và logs**. Một secret có thể lộ qua telemetry dù chưa từng được commit.

### 41.3. Logs của chính key broker có retention

Audit là dữ liệu cá nhân có thể liên kết. Không giữ indefinitely mọi re-link event và danh tính người vận hành nếu không có lý do/điều kiện phù hợp.

## 42. Tokenization API: thiết kế chống lộ và chống oracle

Một API phát hành token có thể trở thành đường **kiểm tra email đã tồn tại**, nếu phản hồi khác nhau giữa ID có/không trong hệ thống.

### 42.1. Guardrails

- Caller authentication/authorization.
- Tenant scope từ trusted principal.
- Purpose được duyệt và ràng buộc vào grant.
- Identifier canonicalization version cố định.
- Input schema và resource quotas.
- Hạn chế output và domain-specific tokens.
- No direct mapping enumeration.
- Rate limiting và suspicious candidate detection.
- Error responses tránh tiết lộ membership khi không phù hợp.
- No raw identifiers in logs/URLs.
- Idempotency để không phát nhiều token khi retry.
- Key version management.
- Region/vendor/contract scope.
- Negative tests cho cross-tenant và mass requests.

### 42.2. Mẫu API body tối thiểu

~~~json
{
  "request_ref": "synthetic-token-request-041",
  "purpose_id": "approved_learning_analytics",
  "data_product": "progress_events",
  "tenant_ref": "tenant-a",
  "subject_ref": "verified-internal-ref-041",
  "requested_token_version": 3
}
~~~

**subject_ref** vẫn có thể là dữ liệu cá nhân. Nên hạn chế quyền/logs và không tin mọi trường caller tự truyền; hệ thống lấy actual tenant/purpose từ **trusted authorization/approval**.

### 42.3. Không để API tự tạo mapping xuyên purpose

Nếu caller có thể đổi purpose_id sang marketing và lấy token mới cho bất kỳ subject nào, API cho phép liên kết cross-purpose. Cần kiểm tra **caller được phép xử lý data product đó cho purpose đó**.

## 43. Re-link broker pseudocode: xử lý đúng một case

~~~javascript
// Mã giả minh họa; KHÔNG phải giải pháp production sẵn sàng dùng.
async function controlledRelink(request, trustedContext) {
  const principal = trustedContext.authenticatedPrincipal;
  const approval = await approvalStore.get(request.approvalRef);

  if (!approval || !approval.isCurrent(trustedContext.clock)) {
    return { state: "DENIED", reason: "NO_EFFECTIVE_APPROVAL" };
  }

  if (!trustedContext.policy.permits(principal, approval, request)) {
    return { state: "DENIED", reason: "POLICY_SCOPE_MISMATCH" };
  }

  const effectiveScope = trustedContext.policy.boundScope(approval, request);
  if (effectiveScope.exceedsApprovedMaximum) {
    return { state: "DENIED", reason: "BULK_SCOPE_EXCEEDED" };
  }

  const mapping = await vault.findExactAuthorizedMapping({
    tenantRef: effectiveScope.tenantRef,
    purposeId: effectiveScope.purposeId,
    tokenRef: request.tokenRef,
    tokenVersion: request.tokenVersion
  });

  if (!mapping || mapping.state !== "ACTIVE_FOR_AUTHORIZED_PURPOSE") {
    await audit.writeSanitized(principal, approval, "NO_OUTPUT");
    return { state: "NO_AUTHORIZED_RESULT" };
  }

  const output = outputPolicy.projectMinimumFields(mapping, effectiveScope);
  await audit.writeSanitized(principal, approval, "SCOPED_RESULT");

  return {
    state: "APPROVED_SCOPED",
    fields: output,
    approvalRef: approval.reference
  };
}
~~~

### 43.1. Mã chỉ minh họa control flow

Production phải xem **transaction isolation, race conditions, revoke, KMS calls, memory protection, side channel, timing, rate/batch enforcement, network egress, tenant identity và audit integrity**. Không copy mã giả làm gateway an toàn.

### 43.2. Output phải được bảo vệ sau khi rời broker

Một API trả token→email có thể giúp người dùng làm việc, nhưng nếu response được cache public hoặc log nguyên nội dung, lợi ích vault mất. Cần **client contract, secure channels, no-store phù hợp và delete output**.

## 44. Kiểm tra quality của pseudonymization mà không phá chính nó

Đội kiểm thử cần biết tokenization đúng nhưng không nên truy cập raw mapping ở mọi môi trường.

### 44.1. Synthetic test fixtures

Tạo hai tenants giả, hai purposes, một tập ID tổng hợp có cả trường hợp trùng local ID, nhiều key versions và một vài thuộc tính hiếm giả lập.

~~~yaml
fixtures:
  tenants: [tenant_a, tenant_b]
  purposes: [learning_analytics, support_service]
  subjects:
    - internal_ref: fake_subject_01
      synthetic_email: person01@example.invalid
    - internal_ref: fake_subject_02
      synthetic_email: person02@example.invalid
  conditions:
    - same_subject_different_purpose
    - same_local_id_different_tenant
    - duplicate_request_retry
    - revoked_key_version
    - stale_approval
    - high_volume_relink
    - auxiliary_linkage_attempt_on_synthetic_data
~~~

### 44.2. Positive tests

- Token được tạo theo scope được phép.
- Re-link hợp lệ trả tối thiểu field đã duyệt.
- Versioned token tiếp tục hoạt động trong migration window được phép.
- DSAR có thể tìm đúng dataset theo subject trong test.
- Audit ghi decision, count và outcome mà không raw ID.

### 44.3. Negative tests

- Analyst không SELECT mapping.
- Tenant A không re-link token B.
- Approval expired bị từ chối.
- Wrong purpose không mở mapping.
- Bulk request vượt giới hạn bị chặn.
- KMS key revoked không thể gọi ngoài quy định.
- Tokenization API không trở thành email enumeration oracle.
- Bản sao vault backup không bị mở bằng quyền developer.
- HMAC key không rò qua crash log.
- AI/warehouse không có bridge table tự động.

### 44.4. Kiểm tra bằng dữ liệu người thật cần thẩm quyền

Không thử tái nhận dạng danh tính thật hoặc tấn công danh sách công khai ngoài mục đích/ủy quyền. Có thể dùng **synthetic auxiliary datasets** và privacy-risk review có kiểm soát để đánh giá khả năng liên kết.

## 45. Ma trận kiểm thử bảo vệ khóa và re-link

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| REL-01 | Analyst query tokenized dataset | Chỉ thấy trường cần, không identity |
| REL-02 | Analyst truy cập vault | Deny và audit |
| REL-03 | KMS admin thử export raw mapping | Deny nếu không có quyền riêng |
| REL-04 | Same local ID ở hai tenants | Token/lookup cô lập đúng policy |
| REL-05 | Same subject ở two purposes | Không trivially link bằng shared global token khi không được phép |
| REL-06 | Approved re-link một subject | Output đúng và tối thiểu |
| REL-07 | Approval đã hết hạn | Deny |
| REL-08 | Requester tự phê duyệt | SoD reject theo policy |
| REL-09 | Re-link batch vượt hạn | Deny, alert |
| REL-10 | Đổi purpose_id trong request | Scope mismatch |
| REL-11 | API nhận token không auth | Không có dữ liệu |
| REL-12 | Enumeration nhiều token | Rate/candidate limits và cảnh báo |
| REL-13 | HMAC key lộ trong unit test fixture thật | Không dùng secret thật, xử lý incident nếu xảy ra |
| REL-14 | Hash ID ngắn không khóa | Linkability risk được phát hiện |
| REL-15 | Mapping CSV nằm trong analytics bucket | Detect/block/remediate |
| REL-16 | Vault encrypted nhưng app log plaintext | Detect/stop logging |
| REL-17 | Token v1/v2 đang cùng tồn tại | Lookup đúng version/purpose |
| REL-18 | HMAC rotation làm thay token | Consumer migration không mất mapping |
| REL-19 | Old key bị revoked | Không còn new token generation với key cũ |
| REL-20 | Backup restore đem key revoked quay lại | Revocation/restriction vẫn được áp |
| REL-21 | Re-link service bị timeout sau result | Không log/copy lại full mapping |
| REL-22 | Client truyền tenant B nhưng principal A | Deny |
| REL-23 | Re-link approval A dùng trên B | Deny |
| REL-24 | Key grant ngoài thời hạn JIT | Không dùng được |
| REL-25 | Emergency break-glass được kích hoạt | Audit, time limit, independent review |
| REL-26 | Bulk de-tokenization bất thường | Alert và containment theo policy |
| REL-27 | Vendor chỉ nhận token nhưng có raw IP/log | Đánh giá re-identification/linkage risk |
| REL-28 | Data export chứa token↔email hidden sheet | Detect trước disclosure |
| REL-29 | DSAR yêu cầu tìm dữ liệu pseudonymized | Scoped resolution theo quyền |
| REL-30 | Xóa mapping quá sớm | Workflow không tuyên bố hoàn tất sai |
| REL-31 | Xóa dữ liệu nhưng còn bridge table | Not fully resolved, remediation |
| REL-32 | Key destruction nhưng dataset còn quasi-ID hiếm | Không tự gọi anonymous |
| REL-33 | KMS mất availability | Recovery không mở plaintext fallback |
| REL-34 | Browser bundle chứa HMAC master key | Build bị chặn |
| REL-35 | Vault query fail nhưng API trả tên giả | Không fabricate identity |
| REL-36 | HMAC output deterministic giữa tenants | Linkability reviewed; fail nếu policy yêu cầu tách |
| REL-37 | Vendor thêm subprocessor có access | Contract/access/transfer review trigger |
| REL-38 | Re-link audit bị operator sửa | Tamper evidence/detection |
| REL-39 | Mapping ledger không có retention | Coverage gap và remediation |
| REL-40 | Dữ liệu tổng hợp với rare events | Singling-out risk được xem |
| REL-41 | AI prompt chứa learner_token + context | Linkability/disclosure assessment |
| REL-42 | Feature store chứa global person ID | Data contract violation |
| REL-43 | Key alias trỏ phiên bản sai | Version binding/test, no silent fallback |
| REL-44 | Ciphertext đổi tenant AAD | Authentication/decryption fails |
| REL-45 | Backup key copy chưa quản lý | Key inventory gap |
| REL-46 | Re-link output bị cache public | Containment/restrictions |
| REL-47 | Vendor offboarding | Revoke grants, reconcile copies/mapping |
| REL-48 | Privacy policy đổi | Re-evaluate scopes and key grants |
| REL-49 | Legal hold đối với subset | Hold đúng scope, không mở mapping toàn tập |
| REL-50 | Scanner thiếu quyền account backup | UNKNOWN coverage, không PASS |

### 45.1. Chỉ báo PASS cần có phạm vi

Một test token v1 không đoán được từ email mẫu **không chứng minh dataset đã ẩn danh**. Test bảo vệ key phải đi cùng **linkage review, quyền, bản sao và retention**.

### 45.2. Test key management an toàn

Không xuất key thật ra console để chứng minh nó hoạt động. Dùng **test keys, policy simulation, KMS audit metadata, synthetic tokens và negative grants** trong môi trường được phép.

## 46. Given–When–Then: kiểm chứng policy tái liên kết

### 46.1. Analyst không có quyền truy cập thông tin bổ sung

~~~gherkin
Feature: Pseudonymized analysis is separated from identity resolution

Scenario: Analyst cannot read the token mapping
  Given analyst A may query approved learning analytics data
  And a test learner has a scoped random token
  When analyst A requests token-to-identity mapping
  Then the re-link broker rejects the request
  And the vault does not return identity data
  And a sanitized denial event is recorded
~~~

### 46.2. Phê duyệt chỉ cho một tenant và mục đích

~~~gherkin
Scenario: Approval for tenant A cannot re-link a token of tenant B
  Given a scoped approval permits re-link for tenant A and purpose P
  And tenant B has a different token namespace
  When the requester submits a token belonging to tenant B
  Then the broker denies access without revealing identity
  And no cross-tenant mapping is released
~~~

### 46.3. Không cho lạm dụng bulk operation

~~~gherkin
Scenario: A single-subject approval cannot be expanded to bulk lookup
  Given an approval permits one synthetic subject
  When a caller submits a batch of many unrelated tokens
  Then the request fails the approved volume and scope checks
  And the audit contains no raw token-to-email list
  And suspicious behavior may alert the responsible owner
~~~

### 46.4. Key rotation không tạo cầu nối công khai

~~~gherkin
Scenario: Token version migration remains inside the controlled boundary
  Given pseudonym version v1 must be migrated to v2
  And a protected migration broker has an approved plan
  When the migration runs on synthetic records
  Then only the approved broker can resolve v1-to-v2 mappings
  And analytics users cannot read a public crosswalk table
  And old key and mapping retirement are tracked as separate outcomes
~~~

### 46.5. Hủy khóa chưa phải bằng chứng ẩn danh

~~~gherkin
Scenario: Destroying a mapping key does not automatically declare anonymization
  Given a synthetic dataset contains stable tokens and rare event patterns
  And the mapping key is reported destroyed within a verified scope
  When privacy assessment evaluates identifiability
  Then alternative linkage and auxiliary information risks are assessed
  And the dataset is not labelled anonymous solely due to key destruction
~~~

### 46.6. Restore không mở lại quyền đã thu hồi

~~~gherkin
Scenario: Restoring an old vault backup preserves current revocation
  Given an old backup contains a retired mapping generation
  And key access was revoked under a current policy
  When the vault is restored into a quarantined test environment
  Then current key policies, grants and rights states are reconciled
  And restricted mappings are not made broadly accessible
  And production access waits for authorized verification
~~~

### 46.7. Key access không tương đương purpose approval

~~~gherkin
Scenario: A workload authorized by KMS lacks approval for mass re-link
  Given workload S has a narrowly scoped cryptographic permission
  And no valid bulk re-link case exists
  When S requests mass identity resolution
  Then the application policy denies the action
  Even if a cryptographic operation would be technically possible
  And the incident or anomaly review workflow is triggered as appropriate
~~~

## 47. Case study: EduLink phân tích tiến độ học mà không lộ danh tính

### 47.1. Bối cảnh giả định

**EduLink** cung cấp nền tảng học cho nhiều trường. Mỗi trường có thể đóng vai trò controller cho một số hoạt động giáo dục; EduLink có thể là processor trong hoạt động xử lý thay, tùy quan hệ và mục đích cụ thể. Nhóm analytics muốn tính **tỷ lệ hoàn thành theo khóa học và khoảng thời gian**, không cần xem tên hoặc email của từng học viên.

Kiến trúc hiện tại có:

- Identity service giữ account ID và email.
- Profile database chứa thông tin học tập, support notes và kết quả.
- Event collector chuyển tiến độ vào warehouse.
- BI dashboards cho data analysts.
- Support CRM và email vendor.
- KMS và secret manager.
- Data science notebooks và ML feature store.
- DSAR/deletion workflow.
- Backup/DR và analytics export process.

### 47.2. Thiết kế ban đầu có rủi ro

Data engineer tạo **SHA-256(email)** thành pseudonym ở mọi nơi. Dùng cùng output cho marketing, support và learning analytics. Email có thể được suy ra bằng dictionary; stable hash là khóa nối giữa datasets. Hơn nữa, key mapping từ những hệ thống cũ vẫn xuất hiện trong CSV vận hành.

### 47.3. Threat model ban đầu

| Finding | Quan sát | Tác động |
| --- | --- | --- |
| EL-01 | Hash email không khóa | Candidate matching và membership inference |
| EL-02 | Cùng ID cho ba purposes | Join hành vi học và marketing ngoài nhu cầu |
| EL-03 | Analytics export chứa email ở hidden column | Re-identification trực tiếp |
| EL-04 | Support API có thể gọi token→email không cần case | Mass lookup |
| EL-05 | KMS role vừa đọc vault vừa đọc warehouse | Blast radius |
| EL-06 | Tokens trong event URLs/logs | Cross-service linkage |
| EL-07 | Mapping backup nằm trong staging với quyền developer | Lộ thông tin bổ sung |
| EL-08 | Key rotation chỉ đổi tên alias | Old material/grants còn |
| EL-09 | Re-link audit ghi full token/email | Tạo bản sao nhạy cảm |
| EL-10 | Dữ liệu lớp học rất hiếm | Suy ra danh tính dù khóa an toàn |
| EL-11 | DSAR chỉ xóa profile, không có mapping để tìm vectors | Quyền không được điều phối đầy đủ |
| EL-12 | Vendor ML nhận token và source document ID | Có thể suy luận từ metadata và retention |

### 47.4. Thiết kế thay thế: purpose-scoped random tokens

~~~mermaid
flowchart LR
    A[Identity source] --> B[Controlled token issuer]
    B --> C[(Encrypted mapping vault)]
    B --> D[Learning analytics token]
    B --> E[Support-specific token]
    B --> F[Other purpose token if authorized]
    D --> G[(Analytics events/warehouse)]
    E --> H[(Support processing)]
    F --> I[(Separate recipient)]
    J[Authorized rights/incident case] --> K[Re-link broker]
    K --> C
    K --> L[Minimum scoped identity result]
    M[KMS/key policies] --> C
~~~

**Quyết định:** Learning analytics dùng random token riêng theo tenant/purpose; support có alias khác; không cần phát global token. Mapping được bảo vệ trong vault. KMS và access review giữ tách quyền. Re-link broker chỉ trả **subject_ref** cần để thực hiện quyền hoặc một hoạt động đã được phê duyệt.

### 47.5. Giảm trường dữ liệu ở nguồn

Một event thống kê:

~~~json
{
  "learner_analytics_token": "synthetic-token-7a9e",
  "tenant_ref": "tenant-a",
  "course_category": "general-studies",
  "event": "lesson_completed",
  "event_time_bucket": "2026-11-30"
}
~~~

Trường cần xem lại theo purpose: **exact timestamp, class ID, rare course, device ID và free-text input**. Với một nhóm nhỏ, ngay cả course_category và ngày cũng có thể tạo rủi ro suy diễn. Không coi JSON trên là an toàn cho mọi dataset, cần đánh giá.

### 47.6. Phân quyền mẫu

- Analyst: query data mart theo role và tenant; không biết identity source hay mapping.
- Token issuer: phát token cho data product/purpose đã duyệt, không xuất toàn vault.
- Key custodian: vận hành KMS lifecycle, không có quyền truy cập raw analytical dataset.
- Re-link broker: kiểm case, tenant, purpose, output, JIT và audit.
- Privacy/legal: đánh giá căn cứ, tác động, quyền và ngoại lệ theo chức năng.
- Security: giám sát key grants, logs và anomalies.
- Controller/customer owner: quyết định trong phạm vi xử lý mà họ kiểm soát.

### 47.7. DSAR vẫn hoạt động ra sao?

Khi một học viên có yêu cầu theo luật, rights team xác minh subject/authority; broker tra **mapping của đúng tenant và data products liên quan**, trả references cho orchestrator xử lý warehouse, search, AI features và vendor khi áp dụng. Analyst không cần xem email; việc xóa mapping được xếp sau những bước cần thiết theo quyết định hợp lệ.

### 47.8. Kết luận Go/No-go

**Không nên go-live** nếu warehouse vẫn chứa bridge token→email, analyst có quyền SELECT mapping, source HMAC key ở code client, hỗ trợ cross-tenant join không được đánh giá hoặc dữ liệu về lớp rất hiếm có thể nhận dạng người trái mục tiêu. Khi các controls được kiểm chứng, vẫn phải ghi **bộ dữ liệu pseudonymized là dữ liệu cá nhân khi còn khả năng liên kết**, không gắn nhãn anonymous tùy tiện.

## 48. Case phụ: HMAC key bị lộ nhưng không ai lấy được vault

### 48.1. Tình huống

Một nhóm sử dụng **HMAC(email)** để tạo token trong analytics dataset. Key được đưa nhầm vào môi trường CI và có thể xuất hiện trong log. Đội phản ứng nói “không có vault, chỉ là HMAC nên không ai đọc được danh tính”.

### 48.2. Vì sao kết luận này yếu?

Người có key và danh sách email ứng viên có thể tính HMAC cho từng email, so khớp các token có trong dataset. Họ không cần một API decrypt, cũng không cần mapping table. Nếu cùng key dùng nhiều mục đích, token còn là **linkage bridge** giữa datasets.

### 48.3. Phân tích cần thực hiện

1. Key version và phạm vi những token đã tạo.
2. Key xuất hiện ở đâu, thời gian nào, ai có quyền xem log.
3. Dataset tokens có bị lộ hoặc accessible bởi ai.
4. Input identifier có miền ứng viên nhỏ hay dễ kiếm không.
5. HMAC domain separation có tách tenant/purpose không.
6. Dữ liệu chứa thuộc tính nhạy cảm hoặc rare patterns không.
7. Có raw identifiers/candidate sets ở hệ thống khác không.
8. Có key backups, caches, developer copies hoặc credential grants không.
9. Kỹ thuật containment/rotation phù hợp.
10. Nghĩa vụ đánh giá sự cố, thông báo và khắc phục theo luật.

### 48.4. Biện pháp

- Chặn lộ tiếp qua CI/logs; thu hồi secret/grants theo incident playbook.
- Ngăn HMAC operations bất thường.
- Đánh giá khả năng liên kết của **dataset cũ đã lộ**; key mới không làm ký ức của attacker biến mất.
- Chuyển token và mục đích sang thiết kế an toàn hơn khi cần.
- Xem khả năng giảm data/linkability và điều kiện tiếp tục xử lý.
- Không đăng lại key hoặc raw tokens vào incident ticket.
- Kiểm tra hiệu lực các bài test về key scope và logs.

## 49. Case phụ: analyst đã có key hợp lệ nhưng dùng sai mục đích

### 49.1. Tình huống

Một service analyst được cấp quyền gọi tokenization API cho báo cáo hỗ trợ kỹ thuật. Principal này dùng chung key HMAC và API không kiểm purpose. Analyst có thể tính token từ email trong CRM rồi nối với warehouse, từ đó suy ra hành vi học của khách hàng.

### 49.2. Vấn đề không nằm riêng ở mã hóa

Key không bị “hack”; **phân quyền và purpose isolation** thất bại. Lỗi có thể là:

- KMS role quá rộng.
- Application chỉ kiểm principal chứ không kiểm purpose/case.
- Token global across services.
- Không rate limit/volume alert.
- Broker trả output rộng.
- Không có audit đáng tin.
- Người phê duyệt quyền đồng thời là người dùng.

### 49.3. Sửa thiết kế

Dùng **purpose-scoped token**, access broker kiểm **principal, approval, case, tenant, output**, rate limits và independent review. Với các analytics không cần danh tính, ưu tiên **aggregate**, tránh tạo quyền liên kết.

## 50. Case phụ: xóa mapping quá sớm làm không thể thực hiện quyền

### 50.1. Tình huống

Một hệ thống quyết định xóa dữ liệu đã hết thời hạn. Đội security hủy mapping vault trước vì nghĩ sẽ nhanh tạo anonymous dataset. Nhưng warehouse vẫn chứa pseudonymized events và AI feature store còn nhãn cá nhân. Rights workflow không còn tìm được các hậu duệ để xử lý.

### 50.2. Những rủi ro

- Mất khả năng xác định dữ liệu liên quan một subject.
- Không đối soát được kết quả xóa đã yêu cầu.
- Không rõ có bản sao identity/crosswalk ở vendor hay không.
- Dataset vẫn có thể nhận dạng từ quasi-identifiers, nên không tự anonymous.
- Hệ thống có thể phải ghi unknown/coverage gap.
- Khi restore một backup cũ, mapping có thể sống lại ngoài quyền.

### 50.3. Thiết kế lại

1. Quyết định hợp pháp về disposition và retention.
2. Liệt kê copies/dependencies của identity mapping.
3. Dùng re-link broker để thu **references tối thiểu** cho deletion tasks.
4. Xử lý/giới hạn các data products liên quan.
5. Kiểm tra vendor/backup/restore.
6. Disposition mapping/key theo scope hợp lệ.
7. Đánh giá re-identification risk còn lại trên dataset.
8. Ghi chứng cứ an toàn và unknown limitations.

**Bài học:** Quản lý lifecycle cần **dependency order**, không tự coi xóa khóa đầu tiên là xóa nghĩa vụ cuối cùng.

## 51. Case phụ: khôi phục key cũ qua DR khiến quyền đã thu hồi bị mở lại

### 51.1. Tình huống

Một đợt rotation thu hồi HMAC v1 và phân quyền lại. Sau sự cố, đội vận hành khôi phục cấu hình vault và KMS grants từ bản backup cũ. Một tài khoản support vốn không được cấp quyền ở policy mới lại có thể gọi legacy re-link API.

### 51.2. Root cause

- Phục hồi cấu hình **nhưng không reconcile current policy/revocation state**.
- KMS grants và application approval không được kiểm cùng nhau.
- Legacy token endpoints không có expiry/disable control.
- DR test chỉ kiểm API trả 200, không kiểm negative authorization.
- Không có owner kiểm tra re-link broker sau restore.

### 51.3. Khắc phục

~~~mermaid
flowchart TD
    A[Restore isolated vault/key environment] --> B[Load current policy and revocation ledger]
    B --> C[Reconcile grants and key statuses]
    C --> D[Test purpose, tenant, JIT and SoD controls]
    D --> E[Check raw mapping and logs isolation]
    E --> F[Verify synthetic old/new tokens]
    F --> G{Mandatory tests pass?}
    G -->|No| H[Keep quarantined, remediate]
    H --> B
    G -->|Yes| I[Authorize production opening]
~~~

### 51.4. Bài học

**Khôi phục dữ liệu và khôi phục quyền phải được đánh giá tách biệt.** Đừng hồi sinh key grants cũ chỉ vì backup thành công.

## 52. Operational runbook: khi nghi ngờ bị tái liên kết hàng loạt

Một hệ thống phát hiện 60.000 lượt gọi re-link trong thời gian ngắn từ principal trước đây chỉ làm DSAR một người mỗi case.

### 52.1. Bước 1 — Phát hiện và xác minh

- Kiểm tra signal có phản ánh đúng workload/batch hay lỗi logging?
- Principal, service identity, purpose, case và tenant nào?
- Key version, endpoint và operations gì?
- Số request thành công/denied/unknown?
- Có ảnh hưởng nhiều data products hoặc controller scopes không?
- Có dữ liệu cá nhân được trả qua API hoặc lưu vào logs/exports không?

Không đưa raw mapping vào alert để “chứng minh bất thường”.

### 52.2. Bước 2 — Containment theo rủi ro

- Hạn/đóng temporary re-link grants.
- Cô lập workload/token nếu có chỉ dấu lạm dụng.
- Chặn bulk endpoint trong phạm vi cần.
- Giữ dịch vụ DSAR hợp pháp bằng đường thay thế nếu có.
- Bảo vệ audit và evidence tối thiểu.
- Không tự hủy key hay xóa toàn vault trước khi đánh giá hậu quả/phục hồi.

### 52.3. Bước 3 — Đánh giá phạm vi và hậu quả

- Key đã bị export hay chỉ được gọi?
- Dữ liệu đầu ra đã đi tới đâu?
- Có truy vấn token/identity ngoài scope?
- Có nguy cơ singling out, inference, disclosure?
- Những người học/tenant nào có thể bị ảnh hưởng?
- Có tác động với dữ liệu trẻ em/nhạy cảm không?
- Có nghĩa vụ thông báo theo luật/hợp đồng không?
- Processor/subprocessor có cần phối hợp không?

### 52.4. Bước 4 — Khắc phục

- Sửa authorization, purpose/tenant binding.
- Thu hồi grants và rotate secrets nếu phù hợp.
- Re-tokenize hoặc giảm khả năng join nếu cần.
- Xử lý outputs/copies đã tạo ở downstream.
- Reconcile logs, backups, queues và vendor copies.
- Bổ sung negative tests và anomaly detection.
- Review SoD và quy trình break-glass.
- Có owner/hạn khắc phục và evidence.

### 52.5. Không tự dùng incident để mở truy cập không giới hạn

Một incident responder cần scope và JIT; họ không tự được export full mapping của mọi học viên chỉ vì “đang điều tra”.

## 53. RACI cho khóa tái liên kết và thông tin bổ sung

Bảng sau là **mô hình trách nhiệm vận hành gợi ý**, không tự thay trách nhiệm controller/processor/DPO theo luật hoặc hợp đồng.

| Hoạt động | Data/purpose owner | Privacy/legal | Security/key custodian | Vault/engineering | Re-link operations | Independent auditor |
| --- | --- | --- | --- | --- | --- | --- |
| Xác định use case cần re-link | **A/R** | C | C | C | C | I |
| Đánh giá lawful conditions/rights | A theo thẩm quyền | **R/C** | C | I | C | I |
| Thiết kế token scheme | A | C | **R** | **R** | C | C |
| Quyết định purpose/tenant isolation | **A** | R/C | C | R | C | I |
| Tạo/quản lý key trong KMS | I | C | **A/R** | R/C | I | C |
| Quản trị mapping vault | A | C | R/C | **R** | C | C |
| Phê duyệt re-link case | A theo thẩm quyền | **R/C** | I | I | C | I |
| Thực thi re-link đúng scope | I | C | C | R | **R** | I |
| Phê duyệt bulk exception | **A** | **R/C** | C | C | I | C |
| Rotation và migration | A cho rủi ro nghiệp vụ | C | **R** | **R** | C | C |
| Revocation/incident | C | C/R | **R** | R | R/C | C |
| DSAR/deletion coordination | A theo role | **R/C** | C | R | R | I |
| Vendor/subprocessor review | A | R/C | C | C | C | I |
| Access review và audit | A | C | R | R | C | **R** |
| Key destruction/retirement | A cho quyết định dữ liệu | R/C | **R** | R | C | C |

**A = Accountable, R = Responsible, C = Consulted, I = Informed.** Trong một workflow cụ thể nên xác định một người/đơn vị cuối cùng chịu trách nhiệm ra quyết định, cùng các approvals độc lập khi rủi ro yêu cầu.

### 53.1. Tách ba khả năng

**Quyết định vì sao cần re-link**, **thực hiện truy vấn re-link**, và **quản trị/thu hồi khóa** nên có ranh giới phù hợp. Một service có thể tự động thực thi rất nhiều yêu cầu hợp lệ mà không cho operator tự phê duyệt việc đọc toàn vault.

### 53.2. Vận hành nhỏ vẫn cần kiểm soát

Tổ chức ít người có thể dùng **độc lập phê duyệt từ người không cùng vai trò, JIT grants, automated policy, tamper-evident logs và post-review**, không nhất thiết có nhiều bộ phận riêng, nhưng tránh một người không có giám sát nắm cả dữ liệu, key và audit.

## 54. Metrics và giám sát chương trình re-link

| Chỉ số | Giúp phát hiện | Giới hạn |
| --- | --- | --- |
| Tỷ lệ data products có token policy và owner | Scope coverage | Không chứng minh hiệu quả |
| Số datasets dùng global stable ID ngoài nhu cầu | Linkability risk | Cần xem mục đích thực |
| Số principals có quyền detokenize | Exposure surface | Cần phân loại JIT/case-bound |
| Số grants không có expiry | Nợ quyền | Cần khắc phục hoặc exception |
| Số bulk re-link operations | Mass access | Một số có thể được phép theo case |
| Re-link volume per principal/tenant | Anomaly detection | Không log raw identities |
| Số denied wrong-purpose requests | Policy enforcement | Có thể gồm lỗi cấu hình |
| Số denied cross-tenant requests | Isolation efficacy | Cần kiểm nguyên nhân |
| Tỷ lệ approvals gắn case và field scope | Governance | Approval giả không là lawful use |
| Tỷ lệ key versions có lifecycle rõ | Key hygiene | Retired không bằng destroyed |
| Số mapping exports ngoài vault | Shadow copies | Phải đối chiếu runtime |
| Số plaintext leaks trong logs | Minimization failures | Detector có false negatives |
| Tỷ lệ backup restore giữ revocation state | Recovery safety | Test theo version |
| Số DSAR thất bại do không map token | Rights effectiveness | Cần record scope |
| Số key rotations có verified consumer migration | Lifecycle | Rotation riêng không đủ |
| Số HMAC token domains dùng chung | Cross-purpose linkage | Cần hiểu business necessity |
| Số vendor locations/subprocessors chưa đánh giá | Chain visibility | Không tự kết luận có breach |
| Tỷ lệ PIA/linkage reviews còn hiệu lực | Risk coverage | Điều kiện có thể thay |
| Số cases break-glass chưa hậu kiểm | Emergency risk | Cần owner |
| Tỷ lệ scan access/coverage gaps | Confidence | Unknown không bằng zero |

### 54.1. KPI không phải lý do tăng thu thập dữ liệu cá nhân

Để đo mass re-link có thể dùng **counts, roles, purpose, case metadata, policy version và outcome**; không cần lưu mọi email được trả về trong một dashboard mới.

### 54.2. Không dùng một tỷ lệ PASS che hậu quả

Nếu 99% tokens được cô lập nhưng 1% còn lại là tập dữ liệu trẻ em có mapping ở public object storage, rủi ro có thể rất nghiêm trọng. Phân loại theo **độ nhạy, khả năng nhận dạng, bên nhận và tác động con người**.

## 55. Mẫu hồ sơ evidence cho một yêu cầu re-link

~~~yaml
relink_case: synthetic-rights-case-041
controller_scope: tenant_a
purpose: learner_rights_response
decision:
  policy_version: relink-policy-v4
  approval_ref: protected_approval_reference
  reviewer_role: authorized_privacy_workflow
  validity: case_bound_and_time_limited
data:
  product: progress_events
  token_version: 3
  requested_subject_count: 1
  authorized_subject_count: 1
  mapping_source: protected_token_vault
execution:
  caller_principal_ref: protected_workload_identity
  broker_version: relink-broker-v7
  key_reference: hmac_or_vault_key_alias_v3
  output_fields:
    - authorized_subject_reference
  state: VERIFIED_SCOPED
  result_delivery: protected_rights_workflow
audit:
  event_ref: sanitized_relink_event
  raw_identity_stored: false
  key_material_stored: false
retention:
  evidence_policy: separately_approved
limitations:
  - downstream_data_scope_verified_by_separate_rights_adapters
  - no_claim_of_anonymity_from_pseudonymization_alone
status: example_requires_real_evidence
~~~

### 55.1. Không đặt placeholder thành thành quả thật

**VERIFIED_SCOPED** chỉ có nghĩa khi audit và kết quả có thể đối chiếu ở hệ thống production được cấp quyền. Trong bài, các tham chiếu hoàn toàn giả lập để minh họa cấu trúc.

### 55.2. Phân biệt chứng cứ về khóa và chứng cứ về quyền

Một **KMS access event** cho biết cryptographic operation được gọi; một **approved case** cho biết lý do và scope đã được review; một **broker outcome** cho biết output đã được trả. Muốn giải trình cần nối ba nguồn, không thay nhau.

## 56. Checklist triển khai bảo vệ khóa tái liên kết

### A. Xác định mục đích và thiết kế

- [ ] Có mục đích cụ thể cần pseudonymization và điều kiện xử lý được đánh giá.
- [ ] Đã cân nhắc aggregate/anonymization hiệu quả khi không cần re-link.
- [ ] Đã định nghĩa những thuộc tính vẫn có thể gián tiếp nhận dạng.
- [ ] Có threat model: singling out, linkability, inference, candidate matching.
- [ ] Đã phân loại token mapping, key material, API grants, bridge tables.
- [ ] Có purpose/tenant/data-product isolation.
- [ ] Có cơ chế tránh global stable ID ngoài nhu cầu.
- [ ] Có thuật toán/thư viện chuẩn và secret custody phù hợp.
- [ ] Không nhầm HMAC với encryption hoặc public hash với bảo mật.
- [ ] Không coi pseudonymized data là anonymous khi chưa đánh giá.
- [ ] Có privacy-by-design và data minimization ở source và output.

### B. Kỹ thuật và quyền truy cập

- [ ] Mapping vault có boundary riêng với analytics.
- [ ] Không đưa email/identity vào data mart nếu không cần.
- [ ] KMS/HSM policies giới hạn operations và principals.
- [ ] Khóa HMAC, DEK, KEK, API credentials có chức năng riêng.
- [ ] Không hardcode secrets trong code, browser hoặc mobile apps.
- [ ] Có least privilege, purpose/tenant ABAC và JIT.
- [ ] Có separation of duties cho risk-tiered re-link.
- [ ] API broker kiểm approval, scope, output, rate và version.
- [ ] Không có unrestricted mapping enumeration.
- [ ] Có negative tests cho wrong tenant/purpose và batch.
- [ ] Re-link output không bị public cache/log.
- [ ] Audit metadata tối thiểu và chống sửa trái quyền.
- [ ] Không dùng raw mapping trong CI, DLQ, crash dumps và incident reports.

### C. Vòng đời, phục hồi và sự cố

- [ ] Có key/token/mapping versions và inventory.
- [ ] Có rotation/rekey/migration plan cho downstream.
- [ ] Old keys chỉ được dùng theo policy và thời hạn.
- [ ] Có revocation và key compromise runbook.
- [ ] Có backup/recovery protection cho vault, key grants và aliases.
- [ ] Restore áp current restrictions, rights và revoked grants.
- [ ] Key destruction nêu phạm vi và không tự tuyên bố anonymization.
- [ ] Có retention cho mapping, bridge tables, audit và re-link outputs.
- [ ] Có thứ tự disposal phù hợp với DSAR và downstream mapping.
- [ ] Có break-glass với scope, JIT và hậu kiểm.
- [ ] Có giám sát bulk/mass re-link, anomaly và credential abuse.

### D. Chia sẻ, đánh giá và bằng chứng

- [ ] Vendor/subprocessor không nhận key/mapping nếu không cần và không được phép.
- [ ] Có contract/data-flow/transfer review cho hoạt động liên quan.
- [ ] Có PIA/DPIA theo điều kiện và rủi ro thực tế.
- [ ] Có kiểm tra quasi-identifiers, rare events và auxiliary datasets.
- [ ] Có data contract giới hạn fields và recipients.
- [ ] Có case-bound audit cho từng re-link.
- [ ] Có metrics nhưng không copy raw personal data vào dashboard.
- [ ] Có review theo thay đổi purpose, tenant, AI, SDK, key và location.
- [ ] Có evidence đủ để kiểm và những phần unknown được ghi rõ.
- [ ] Không dùng “anonymous” như nhãn marketing khi vẫn có khả năng nhận dạng.

## 57. Các hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Đổi user_id thành token thì dữ liệu đã ẩn danh.” | Token vẫn có thể liên kết/nhận dạng. |
| “Hủy bảng mapping chắc chắn làm dữ liệu anonymous.” | Quasi-identifiers và bản sao khác có thể nhận dạng. |
| “HMAC có thể decrypt trở lại email.” | HMAC là phép keyed one-way; có thể thử candidate matching. |
| “Hash email bằng SHA-256 là đủ.” | Miền email ứng viên và linkability vẫn đáng kể. |
| “Salt công khai hoàn toàn ngăn dictionary.” | Salt không phải secret; phải xét threat model. |
| “Base64 hoặc mã hóa đơn giản là pseudonymization an toàn.” | Biểu diễn có thể đảo dễ dàng. |
| “Token random là password truy cập dữ liệu.” | Identifier khác authentication/authorization. |
| “Chỉ khóa AES mới là re-linking key.” | Mapping, secret, bridge, grants và dữ liệu bổ trợ cũng quan trọng. |
| “Dữ liệu ở vault tách database là đã an toàn.” | Cần tách quyền, mạng, logs và access. |
| “KMS/HSM tự kiểm mục đích nghiệp vụ.” | KMS bảo vệ key operations, không thay privacy policy. |
| “KMS admin có quyền cần thiết nên được xem toàn identity.” | Key administration và data re-link phải phân vai. |
| “Cùng một global pseudonym ở mọi mục đích thuận tiện và an toàn.” | Nó cho phép joins/profiling ngoài ý muốn. |
| “Một global token không lộ email nên chẳng có rủi ro.” | Linkability và inference vẫn có thể gây hại. |
| “Nếu không biết token thuộc ai thì dataset không phải dữ liệu cá nhân.” | Cần xem khả năng nhận dạng qua phương tiện hợp lý. |
| “Giữ khóa tại vùng A làm dataset vùng B tự anonymous.” | Vị trí khóa chỉ là một phần biện pháp và transfer review. |
| “Mã hóa vault bảo vệ khỏi analyst có SELECT và decrypt rights.” | Quyền đọc/kết hợp dữ liệu vẫn gây rủi ro. |
| “Chỉ giới hạn số lần login là đủ chống mass re-link.” | Cần giới hạn cryptographic operations và output. |
| “Cứ có DSAR thì mở mapping cho cả rights team.” | Cần scoped broker và quyền theo case. |
| “Hợp đồng vendor ký rồi thì có thể gửi khóa HMAC.” | Phải xem necessity/role/contract và kỹ thuật bảo vệ. |
| “Đã mã hóa data mart thì không cần minimization.” | Encryption không thay giới hạn fields/purpose. |
| “Xóa key là xóa mọi dữ liệu.” | Có plaintext copies, backups, crosswalk và dữ liệu suy diễn. |
| “Key retired nghĩa là key material đã bị hủy.” | Retirement, revocation và destruction là các trạng thái khác. |
| “Rotation một lần làm an toàn lại mọi token đã lộ.” | Token/dataset cũ vẫn có thể bị liên kết. |
| “Lộ HMAC key không nguy hiểm nếu không có vault.” | Có thể thử candidate identifiers. |
| “Backup vault không cần cùng IAM controls.” | Backup có thể giữ mapping hoặc key recovery path. |
| “Restore key grants cũ là bình thường khi khôi phục.” | Cần áp current policy và revocation. |
| “Break-glass cho phép giữ quyền sau sự cố.” | Quyền khẩn cần phạm vi, thời hạn và hậu kiểm. |
| “Kỹ sư có thể tự phê duyệt bulk re-link để debug.” | Cần thẩm quyền và SoD theo rủi ro. |
| “Audit tốt nhất là log toàn bộ email-token pairs.” | Tạo thêm mapping copy nhạy cảm. |
| “Không ghi mapping thì không thể audit.” | Có thể audit case/approval/outcome metadata. |
| “Một chứng nhận bảo mật vendor đồng nghĩa không thể re-identify.” | Phải xem dữ liệu bổ trợ, quyền và mục đích. |
| “k-anonymity luôn chứng minh ẩn danh.” | Có giới hạn về auxiliary knowledge, homogeneity và composition. |
| “Một token dài 128-bit tự giải quyết rare event risk.” | Chiều dài token không xóa quasi-identifiers. |
| “DSAR không áp dụng vì data warehouse chỉ có pseudonyms.” | Phải đánh giá luật và khả năng liên kết theo case. |
| “Mapping luôn nên được xóa trước mọi bản dữ liệu.” | Có thể làm mất khả năng thực hiện quyền/disposal. |
| “Mapping có thể giữ vô hạn để tiện khôi phục.” | Cần retention và mục đích có căn cứ. |
| “Một approval tenant A dùng được ở tenant B.” | Scope/role/contract có thể khác. |
| “Key ID trong logs đủ chứng minh re-link hợp pháp.” | Cần decision, authorization và outcome. |
| “Không có hacker thì re-link sai mục đích không nguy hiểm.” | Insider và authorized-but-inappropriate use vẫn gây hại. |
| “Không cần PIA nếu đã dùng HMAC.” | Linkage, profiling và hậu quả cá nhân vẫn cần xem. |

## 58. Câu hỏi tự kiểm tra

**Câu 1.** Khóa tái liên kết có nhất thiết là khóa giải mã AES không?

**Gợi ý:** Không. Mapping table, bridge, HMAC secret, API capabilities hoặc auxiliary data có thể giúp liên kết.

**Câu 2.** Pseudonymization theo GDPR Điều 4(5) có yêu cầu gì đối với thông tin bổ sung?

**Gợi ý:** Giữ riêng và áp biện pháp kỹ thuật/tổ chức bảo đảm không quy trực tiếp dữ liệu về cá nhân nếu không có thông tin đó.

**Câu 3.** Hash(email) không khóa có thể bị tấn công theo cách nào?

**Gợi ý:** Candidate matching/dictionary bằng danh sách email khả dĩ.

**Câu 4.** Vì sao một HMAC token không thể “decrypt” trực tiếp nhưng vẫn có thể bị liên kết?

**Gợi ý:** Ai có key và tập ứng viên có thể tính và so token.

**Câu 5.** Một random token có an toàn ngay khi được dùng làm URL truy cập profile không?

**Gợi ý:** Không. Token identifier không thay auth; URL/caches/logs có thể lộ.

**Câu 6.** Tại sao nên tạo token khác nhau theo purpose/tenant?

**Gợi ý:** Giảm khả năng join/profiling ngoài mục đích.

**Câu 7.** Một mapping vault được mã hóa at rest nhưng mọi analyst có quyền SELECT và decrypt. Bảo vệ tốt chưa?

**Gợi ý:** Chưa; cần least privilege, broker, key usage controls và SoD.

**Câu 8.** Key rotation của KEK có luôn làm token HMAC thay không?

**Gợi ý:** Không; phụ thuộc key nào được rotate và cách token được tạo.

**Câu 9.** Key HMAC bị lộ nhưng không có mapping table. Có thể không có rủi ro nhận dạng không?

**Gợi ý:** Vẫn có rủi ro candidate matching nếu input identifiers đoán được và dataset tokens accessible.

**Câu 10.** Xóa key cũ đồng nghĩa xóa tất cả backups chứa key không?

**Gợi ý:** Không; cần kiểm tra recovery copies và destruction semantics.

**Câu 11.** Vì sao không nên đặt bridge v1→v2 ở data warehouse?

**Gợi ý:** Nó cho analyst liên kết generations, làm yếu unlinkability.

**Câu 12.** Khi cần DSAR, có nên mở vault cho rights analyst tùy ý không?

**Gợi ý:** Không; dùng scoped mapping qua broker theo quyền và case.

**Câu 13.** Dữ liệu không còn mapping nhưng có điểm số/lớp học cực hiếm. Có chắc anonymous?

**Gợi ý:** Không. Quasi-identifier và auxiliary information có thể nhận dạng.

**Câu 14.** HSM bảo vệ key có ngăn app log plaintext sau decrypt không?

**Gợi ý:** Không. Output, memory/logs và quyền ứng dụng phải được bảo vệ.

**Câu 15.** KMS key admin và data analyst nên có quyền chồng toàn bộ không?

**Gợi ý:** Tránh khi không cần; tách trách nhiệm và kiểm tra độc lập theo rủi ro.

**Câu 16.** Batch re-link bất thường nên được theo dõi bằng thông tin gì?

**Gợi ý:** Principal, case, purpose, tenant, counts, status và evidence tối thiểu, không log mọi tên.

**Câu 17.** Nếu một DSAR chưa tìm hết downstream tokens nhưng vault mapping đã xóa, vấn đề là gì?

**Gợi ý:** Mất capability phục vụ nghĩa vụ và đối soát; cần dependency-aware deletion.

**Câu 18.** Một vendor nhận token nhưng biết nhiều thông tin thời gian/vị trí. Có thể suy ra người không?

**Gợi ý:** Có thể; phụ thuộc auxiliary data và mức hiếm.

**Câu 19.** Sự khác nhau giữa retired, revoked và destroyed key?

**Gợi ý:** Ngừng dùng thông thường, thu hồi quyền sử dụng, và hủy key material đã được xác minh là các việc khác nhau.

**Câu 20.** Restore vault backup phải kiểm soát gì ngoài checksum?

**Gợi ý:** Current key grants, revocation, purpose/tenant policies, rights state, audit và khả năng re-link ngoài scope.

**Câu 21.** Khi nào nên ưu tiên aggregate thay pseudonymized row-level data?

**Gợi ý:** Khi mục đích chỉ cần số liệu tổng và không có nhu cầu liên kết cá nhân.

**Câu 22.** Một key nằm ở vùng được duyệt có làm miễn mọi nghĩa vụ chuyển quốc tế đối với dataset không?

**Gợi ý:** Không. Cần xem bên nhận, cách xử lý, identifiability và luật áp dụng.

**Câu 23.** Vì sao audit không nên chứa full token↔email mapping?

**Gợi ý:** Audit thành một kho tái liên kết mới, tăng rủi ro và nợ retention.

**Câu 24.** Một bộ dữ liệu có k-anonymity cao theo vài cột có chắc không thể suy ra cá nhân?

**Gợi ý:** Không. Cần xem background knowledge, tổ hợp truy vấn và các thuộc tính khác.

## 59. Bài tập tổng hợp: thiết kế RelinkGuard cho hệ thống LearnMesh

**Bối cảnh giả định:** **LearnMesh** phục vụ nhiều trường, doanh nghiệp và đơn vị đào tạo. Dữ liệu có tài khoản, điểm, tiến độ, bài nộp, ticket support, tài liệu hỗ trợ tiếp cận có thể nhạy cảm, behavior events, AI prompts và phân tích hành vi. Một số trường đóng vai trò controller với một số hoạt động, LearnMesh đóng vai trò processor; các hoạt động khác cần đánh giá riêng.

Hệ thống gồm:

1. Identity service (email, account ID).
2. Profile relational DB.
3. Token issuer và mapping vault hiện tại.
4. Analytics warehouse.
5. BI dashboards và notebook môi trường phân tích.
6. Support CRM.
7. Email provider và subprocessor.
8. Model API và vector store.
9. Centralized logs/APM.
10. KMS/HSM và secret manager.
11. Backup/PITR và DR.
12. DSAR/deletion and retention workflows.
13. Một số SDK web/mobile.
14. Data export và nghiên cứu đối tác.
15. CI/CD, IAM và incident response.

### Vấn đề hiện tại

- **SHA-256(email)** được dùng làm learner_id ở mọi mục đích.
- Một analyst có thể tự join warehouse với support CSV.
- Mapping table được backup vào bucket ở môi trường staging.
- KMS administrator có quyền xem cả data mart và mapping.
- Token issuer nhận tenant/purpose từ request body không kiểm.
- Nhân viên support có quyền detokenize hàng loạt không có case.
- Logs ghi email cùng token khi API lookup.
- Vendor AI được gửi global ID và câu chat tự do.
- Một key HMAC cũ còn ở environment variable của build runner.
- Old key alias được đổi tên nhưng chưa biết key material đã revoke hay chưa.
- Policy đội privacy viết có giới hạn purpose, nhưng data mart có bridge v1/v2.
- DSAR thiếu source-to-token mapping cho vector index.
- Một backup restore có thể bật lại key grants cũ.
- Đối tác nghiên cứu nhận dataset có lớp cực nhỏ và timestamps chi tiết.
- Một controller yêu cầu scope tenant riêng nhưng key toàn cục đang dùng chung.
- Một người chuẩn bị xóa mapping để “đạt anonymization”.
- Hệ thống chưa đánh giá quyền của bộ phận incident response khi cần re-link.

### Nhiệm vụ thực hành

1. **Role assessment:** Xác định vai trò controller/processor theo từng purpose; nêu trường hợp cần xác minh.
2. **Data inventory:** Liệt kê data products và trường có thể nhận dạng/suy ra người.
3. **Linkability threat model:** Nêu ít nhất mười đường tái liên kết có và không có key.
4. **Define scope:** Đề xuất purpose/tenant/data-product token namespaces.
5. **Choose token mechanism:** So random token+vault với keyed HMAC theo nhu cầu; nêu tradeoffs.
6. **Map additional information:** Bao gồm mapping table, secret, bridge table, support metadata, logs và backups.
7. **Trust boundaries:** Vẽ identity zone, tokenization zone, pseudonymized zone và broker.
8. **KMS/HSM policy:** Phân vai key custodian và re-link authorizer, giới hạn operations.
9. **Vault schema:** Xác định metadata tối thiểu và thông tin tuyệt đối không cần lưu.
10. **Token API:** Thiết kế schema, trusted context, idempotency, rate và enumeration defenses.
11. **Re-link broker:** Quyết định approval, case, tenant, purpose, output, JIT và audit.
12. **SoD/RACI:** Ai yêu cầu, đánh giá, phê duyệt, thực thi, audit, đổi key và xử lý sự cố?
13. **Cross-purpose control:** Chặn join marketing/support/learning ngoài phạm vi.
14. **Cross-tenant isolation:** Test cùng local ID ở hai trường.
15. **Data minimization:** Đưa một analytics event vào chỉ với fields cần thiết.
16. **Rare attributes:** Phân tích khả năng tái nhận dạng từ lớp nhỏ và timing.
17. **Encryption design:** Chọn AEAD/envelope/key references và tránh hardcoded secrets.
18. **Key inventory:** Thiết kế key registry không chứa raw key material.
19. **Rotation plan:** Migrate từ global pseudonym sang purpose-scoped v2.
20. **Re-key and rollback:** Xử lý dual-read, legacy tokens và failure giữa chừng.
21. **Compromise response:** Mô tả khi HMAC key lộ qua CI logs và tokenized data đã chia sẻ.
22. **Revocation:** Phân biệt key disabled, alias removed và material destruction.
23. **Backup restore:** Bảo đảm current grants/rights không bị phục hồi sai.
24. **DSAR:** Tìm dữ liệu pseudonymized của một học viên qua broker scoped.
25. **Deletion order:** Xử lý descendant copies trước khi dispose mappings trong phạm vi hợp lệ.
26. **Vendor sharing:** Viết data contract cho research processor không có mapping/key.
27. **Cross-border assessment:** Phân tích dataset, location của vault, vendor và remote access theo luật.
28. **PIA/DPIA:** Viết năm hậu quả với người học và phương án giảm.
29. **Incident drill:** Phản ứng với 60.000 re-link calls bất thường.
30. **Monitoring:** Chọn tối thiểu mười KPI về grants, purpose violations, linkability và key lifecycle.
31. **Test plan:** Viết tối thiểu 25 positive/negative/failure/recovery test cases.
32. **Evidence:** Đề xuất hồ sơ case-bound audit không có raw email/token mapping.
33. **Go/no-go:** Chỉ ra điều kiện phải dừng rollout hoặc không đưa data mart ra cho analyst.
34. **Reflection:** Khi nào không cần pseudonymization có khả năng re-link mà nên dùng aggregate hoặc phương pháp khác?

### Sản phẩm bàn giao gợi ý

- **Threat model** cho thông tin bổ sung và linkage attacks.
- **Sơ đồ trust boundaries** (Mermaid) cho vault, KMS và broker.
- **Một YAML key/token policy registry** có scope/version/owner.
- **Một bảng purpose–tenant–token scheme–access–retention**.
- **Một API contract** cho tokenization và re-link, có kiểm quyền.
- **Một RACI và approval workflow** cho các mức re-link.
- **Một kế hoạch rotation/rekey/legacy retirement**.
- **Một runbook compromise và restore**.
- **Một test suite** trên synthetic data có negative tests.
- **Một risk register** theo hậu quả với học viên.
- **Một evidence report** có scope và giới hạn kiểm chứng.
- **Một kết luận Go/No-go** có điều kiện, owner và phương án giảm rủi ro.

### Tiêu chí đạt

Bài làm phải giải thích **ai có thể nối pseudonym với danh tính bằng thông tin nào, bằng quyền nào, cho mục đích/tenant nào, trong thời gian nào, và đường nối đó được giới hạn/audit ra sao**. Không được gọi một tập dữ liệu **anonymous** chỉ vì đã hash hoặc xóa mapping; không cho phép dùng một global key ngoài purpose, không mở mapping cho analyst, không bỏ qua dữ liệu bổ trợ, không xóa key trái nghĩa vụ và không restore revoked grants. Một thiết kế tốt chứng minh **giảm dữ liệu và linkability tại nguồn, separation of duties, scoped re-link broker, key lifecycle, rights/retention coordination, monitoring và independent verification**.

## 60. Ghi nhớ

**Kiểm soát khóa tái liên kết** là trọng tâm biến pseudonymization từ thao tác thay ID thành **biện pháp quản trị quyền riêng tư có thể kiểm chứng**. Khóa không chỉ là một chuỗi bí mật: **mapping table, token vault, HMAC key, bridge dataset, API credential, key recovery copy, logs và dữ liệu bổ trợ** đều có thể mở đường nối bút danh với con người.

Hãy bảo vệ **thông tin bổ sung ở ranh giới riêng**, áp dụng **tenant/purpose-scoped tokenization, least privilege, KMS/HSM theo chức năng, JIT/SoD, re-link broker có approval, output tối thiểu và audit không chứa raw mapping**. Quản lý toàn vòng đời **phát hành, versioning, rotation, migration, revocation, incident, backup/restore, retention, DSAR và disposal**, đồng thời kiểm tra những đường suy luận không cần khóa như quasi-identifiers và cross-dataset correlation.

**Pseudonymization không phải anonymization.** Một khóa được cất tốt không loại bỏ mọi khả năng nhận dạng; key destruction hoặc crypto-erasure không tự thay đánh giá khả năng tái nhận dạng và các nghĩa vụ theo luật. Mục tiêu cuối cùng là **chỉ những hoạt động thực sự có thẩm quyền và nhu cầu mới có thể tái liên kết đúng dữ liệu, đúng người, đúng mục đích, đúng thời hạn — với tác động và bằng chứng được kiểm soát ở mọi hệ thống và bên nhận**.



