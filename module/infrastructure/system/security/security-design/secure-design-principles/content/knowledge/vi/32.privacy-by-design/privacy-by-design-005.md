# Pseudonymous identity

> **Chương:** Privacy by design  
> **Bài học:** Pseudonymous identity (danh tính giả danh)  
> **Bối cảnh:** Security Design — Secure Design Principles. Kết hợp bảo vệ riêng tư với đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, phân tách ranh giới tin cậy và xử lý lỗi theo hướng bảo vệ hệ thống.

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích pseudonymous identity và pseudonymization, phân biệt với anonymization, hash, encryption và tokenization.
2. Nhận diện rủi ro liên kết dữ liệu, suy luận danh tính và tái nhận dạng ngay cả khi họ tên hoặc email không còn trong bản ghi.
3. Chọn phạm vi mã giả danh theo mục đích, tenant, đối tác nhận và thời hạn cần liên kết.
4. Thiết kế đường tạo, sử dụng và quản lý mã giả danh qua những ranh giới tin cậy.
5. So sánh token ngẫu nhiên có bảng ánh xạ với pseudonym được tạo bằng HMAC có khóa.
6. Thiết kế quyền truy cập bảng ánh xạ, quản lý khóa, chuyển đổi phiên bản, lưu giữ, xóa và tái định danh được kiểm soát.
7. Xây dựng schema sự kiện, cơ chế kiểm thử và xử lý lỗi không làm lộ định danh gốc.
8. Review một kiến trúc SaaS nhiều tenant theo các nguyên tắc privacy by design.

## 1. Pseudonymous identity là gì?

**Pseudonymous identity** là cách biểu diễn một người hoặc chủ thể bằng **mã định danh thay thế**, thay vì đưa trực tiếp họ tên, email, số điện thoại hoặc mã tài khoản thật vào mọi hệ thống xử lý.

**Pseudonymization (giả danh hóa)** là biện pháp xử lý sao cho dữ liệu không thể gắn trực tiếp với một cá nhân cụ thể nếu thiếu **thông tin bổ sung**, và thông tin bổ sung này được giữ riêng, có biện pháp bảo vệ. Thông tin bổ sung có thể là bảng ánh xạ, khóa mật mã hoặc nguồn dữ liệu liên kết khác.

Ví dụ nền tảng đào tạo muốn theo dõi tiến độ:

| Trong dịch vụ định danh | Trong hệ thống phân tích |
|---|---|
| user_id = U42 | learner_pseudonym = psn_x8K... |
| email = learner@example.test | course_id = C17 |
| tên người học | lesson_id = L03 |
| tenant_id = T9 | completed = true |
| thông tin xác thực | occurred_at = thời điểm học |

Bộ phận phân tích không cần biết email để tính tiến độ, nhưng vẫn có thể ghép các sự kiện cùng mã giả danh trong một phạm vi được phép.

**Điểm quan trọng:** mã giả danh không đồng nghĩa với dữ liệu ẩn danh hoàn toàn. Người có bảng ánh xạ có thể xác định người thật. Ngay cả khi không có bảng ánh xạ, thời gian, vị trí, khóa học hiếm hoặc dữ liệu công khai cũng có thể cho phép suy luận.

### 1.1. Vì sao là một dạng identity?

Một người có thể được đại diện bằng nhiều mã khác nhau:

- Danh tính thật trong hệ thống xác thực.
- Mã theo dõi tiến độ học tập trong tenant T9.
- Mã riêng cho một thử nghiệm UX.
- Mã khác cho đối tác nhận dữ liệu được phê duyệt.
- Mã tồn tại trong một phiên để phân tích sự cố ngắn hạn.

Các mã có thể cùng liên quan đến một người, nhưng **không nhất thiết phải liên kết được tại mọi nơi**. Thiết kế tốt xác định khi nào được phép nối chúng và ai có quyền thực hiện điều đó.

## 2. Phân biệt giả danh hóa và các kỹ thuật khác

| Khái niệm | Cách hoạt động | Khả năng liên kết hoặc nhận dạng | Lưu ý |
|---|---|---|---|
| **Pseudonymization** | Dùng mã thay thế và giữ thông tin bổ sung riêng. | Có thể tái định danh với thông tin bổ sung hoặc suy luận. | Giảm rủi ro, không tự biến dữ liệu thành anonymous. |
| **Anonymization** | Xử lý để không còn khả năng nhận dạng hợp lý trong bối cảnh đánh giá. | Mục tiêu là không thể nhận dạng lại bằng phương tiện hợp lý có thể dự liệu. | Cần đánh giá dữ liệu phụ trợ, nhóm nhỏ và cách công bố. |
| **Plain hash** | Băm đầu vào bằng SHA-256 hoặc hàm tương tự. | Dễ so khớp nếu đầu vào đoán được. | Hash(email) không đủ để bảo vệ khỏi dò từ điển. |
| **Keyed HMAC** | Tính mã bằng hàm xác thực thông điệp và khóa bí mật. | Có thể tính lại khi có khóa và đầu vào; nối trong cùng phạm vi. | Phải quản lý khóa, scope và phiên bản. |
| **Random token** | Sinh mã ngẫu nhiên, lưu bảng ánh xạ. | Có thể tra ngược qua mapping. | Bảo vệ vault, kiểm tra unique và kiểm soát reverse lookup. |
| **Encryption** | Mã hóa dữ liệu bằng khóa phù hợp. | Có thể giải mã với khóa; một số chế độ vẫn lộ mẫu liên kết. | Bảo vệ bí mật, không thay chính sách scope. |
| **Aggregation** | Chỉ giữ tổng số, tỷ lệ hoặc phân phối. | Có thể giảm rủi ro nhận dạng nếu thiết kế hợp lý. | Nhóm quá nhỏ và nhiều phép lọc vẫn có thể tiết lộ. |

Một chuỗi ký tự dài, khó đọc không chứng minh dữ liệu đã ẩn danh. Đặc biệt, email, số điện thoại hoặc mã nhân viên thường thuộc tập giá trị có thể đoán được. Một người có danh sách ứng viên có thể tính hash rồi so sánh.

### 2.1. Hash có salt và HMAC khác nhau thế nào?

Một salt công khai giúp các đầu vào giống nhau có thể tạo hash khác nhau khi salt khác, nhưng **không ngăn dò từ điển** nếu đầu vào có entropy thấp và salt được biết. HMAC có khóa bí mật giảm khả năng đối thủ bên ngoài tự tính mã, miễn là khóa được bảo vệ.

HMAC không tự ngăn liên kết hành vi trong cùng phạm vi. Khi khóa bị lộ hoặc caller có quyền tính mã cho tùy ý subject, người đó có thể dựng bảng đối chiếu ứng viên.

### 2.2. Dữ liệu giả danh vẫn có thể là dữ liệu cá nhân

Trong các khung bảo vệ dữ liệu như GDPR, dữ liệu được giả danh hóa vẫn có thể là dữ liệu cá nhân nếu còn khả năng nhận dạng chủ thể. Phạm vi nghĩa vụ pháp lý cụ thể phụ thuộc luật áp dụng và thực tế xử lý. Không được suy luận rằng chỉ cần bỏ cột email là được miễn mọi yêu cầu bảo vệ riêng tư.

## 3. Vai trò trong privacy by design

**Privacy by design** đặt yêu cầu bảo vệ riêng tư ngay lúc xác định mục đích và kiến trúc hệ thống. Pseudonymous identity là một biện pháp hỗ trợ khi nghiệp vụ cần liên kết dữ liệu theo một chủ thể nhưng nhiều thành phần không cần biết danh tính thật.

Các mục tiêu:

1. **Giảm phơi lộ:** dịch vụ analytics không cần giữ email, họ tên hoặc thông tin xác thực.
2. **Giới hạn liên kết:** mã dùng cho mục đích A không mặc định ghép được với mã của mục đích B.
3. **Giảm phạm vi ảnh hưởng:** xâm nhập kho analytics không đồng nghĩa có ngay mapping vault.
4. **Duy trì nghiệp vụ hợp lệ:** vẫn phân tích quá trình học, hoạt động lặp lại hoặc kết quả theo phiên.
5. **Kiểm soát tái định danh:** chỉ vai trò có quyền mới truy xuất mapping có căn cứ.
6. **Đáp ứng vòng đời dữ liệu:** có thể tìm, lưu, tổng hợp hoặc xóa dữ liệu theo chính sách.

Nhưng giả danh hóa **không hợp thức hóa thu thập quá mức**. Nếu mục tiêu chỉ là tỷ lệ hoàn thành khóa học theo tuần, dữ liệu tổng hợp có thể đủ. Chỉ dùng pseudonym ổn định khi thực sự cần ghép các sự kiện cùng người.

### 3.1. Câu hỏi đầu tiên: có cần dữ liệu theo người không?

- Nếu chỉ cần số người hoàn thành: dùng số liệu tổng hợp.
- Nếu cần phân tích chuỗi học nhiều buổi: có thể cần mã ổn định trong mục đích.
- Nếu cần hiển thị cho chính người dùng: ứng dụng chính có thể truy cập danh tính xác thực, nhưng kho phân tích không nhất thiết cần.
- Nếu xuất dữ liệu cho đối tác: nên đánh giá lại liệu đối tác cần hồ sơ theo cá nhân hay chỉ cần kết quả tổng hợp.

Dữ liệu không thu thập là dữ liệu không thể lộ từ hệ thống đó.

## 4. Threat model cho danh tính giả danh

Threat model không chỉ hỏi mã có mạnh hay không mà phải xem **người có thể đọc dữ liệu, quyền nối dữ liệu và nguồn phụ trợ**.

| Mối đe dọa | Kịch bản | Biện pháp thiết kế |
|---|---|---|
| Lộ mapping vault | Tài khoản analytics truy cập được bảng user_id ↔ pseudonym. | Tách quyền, tách kho, audit và giới hạn truy vấn. |
| Dò hash | Đối thủ tính SHA-256 của danh sách email rồi so khớp. | HMAC có khóa bí mật hoặc token ngẫu nhiên. |
| Liên kết xuyên tenant | Cùng mã toàn cục xuất hiện ở hai tổ chức. | Mã theo tenant/purpose, kiểm soát quyền scope. |
| Liên kết xuyên mục đích | Marketing và học tập dùng cùng mã ổn định. | Tách namespace và khóa theo mục đích. |
| Tái nhận dạng bằng thuộc tính hiếm | Một người học khóa hiếm đúng thời điểm công khai. | Giảm độ chi tiết, tổng hợp, kiểm soát nhóm nhỏ và xuất dữ liệu. |
| Lộ khóa | Khóa HMAC có trong repo, log hoặc tài khoản quá quyền. | KMS/HSM phù hợp, least privilege, rotation, cảnh báo. |
| Lộ qua log | Một event lỗi chứa cả raw_user_id và pseudonym. | Schema allowlist, redaction, phân quyền telemetry. |
| Oracle reverse lookup | API cho phép hỏi ai đứng sau hàng nghìn mã. | Phê duyệt, giới hạn mục đích, quota, audit. |
| Sửa ánh xạ | Người có quyền ghi thay mapping thành subject khác. | Transaction, integrity checks, versioning, audit. |
| Mất quyền xóa dữ liệu | Xóa mapping trước khi tìm toàn bộ downstream events. | Data lineage và workflow xử lý lifecycle theo thứ tự. |

### 4.1. Ba cách một cá nhân bị nhận dạng

**Direct lookup:** có mapping hoặc quyền tra ngược.

**Dictionary matching:** biết tập ID gốc và tính thử các mã; đặc biệt nguy hiểm khi dùng hash không khóa.

**Inference/linkage:** dùng dữ liệu phụ trợ như lịch họp, hoạt động hiếm, thời điểm, vị trí, hành vi để suy luận cá nhân.

Ngay cả khi vault rất an toàn, hai cách sau vẫn cần đánh giá.

## 5. Thiết kế phạm vi pseudonym trước thuật toán

Một mã ổn định dùng toàn hệ thống thuận tiện nhưng có thể trở thành **khóa theo dõi toàn cục**.

| Phạm vi | Ổn định ở đâu? | Trường hợp phù hợp |
|---|---|---|
| Theo event | Một sự kiện. | Không cần nối các sự kiện. |
| Theo session | Một phiên. | Phân tích tương tác ngắn hạn. |
| Theo purpose | Một mục đích xử lý. | Theo dõi hành trình học trong analytics. |
| Theo tenant + purpose | Một người, một tenant, một mục đích. | SaaS cần tách tổ chức. |
| Theo recipient | Một đối tác nhận dữ liệu. | Giảm khả năng ghép giữa các đối tác. |
| Theo epoch | Một kỳ/tháng/năm đã định. | Giới hạn khả năng nối lịch sử dài hạn. |

Ví dụ người U42:

~~~text
T9 + learning-analytics:    psn_A7...
T9 + ux-experiment:        psn_H2...
T12 + learning-analytics:  psn_M5...
partner-research-01:       psn_Z9...
~~~

Các mã khác nhau không nghĩa là bốn người. Chúng biểu diễn **bốn phạm vi liên kết**.

### 5.1. Quyết định phạm vi

Trước khi viết code, trả lời:

1. Những sự kiện nào cần nối theo cùng cá nhân?
2. Nối trong tenant hay xuyên tenant?
3. Có cần nối dữ liệu giữa hai mục đích không? Ai phê duyệt?
4. Cần nối lâu bao nhiêu?
5. Khi mục đích kết thúc, mã và dữ liệu liên quan được xử lý thế nào?
6. Nếu người dùng yêu cầu xóa, hệ thống tìm các mã liên quan bằng cách nào?

## 6. Kiến trúc tham chiếu

~~~mermaid
flowchart LR
    U["Người dùng"] --> ID["Identity service"]
    ID --> APP["Ứng dụng nghiệp vụ"]
    APP --> PS["Pseudonymization service"]
    PS --> VAULT[("Mapping vault / KMS")]
    PS --> APP
    APP --> EVT["Event với pseudonym"]
    EVT --> Q["Collector / queue"]
    Q --> ANA[("Analytics store")]
    ANA --> REP["Báo cáo được phân quyền"]
    GOV["Privacy operations"] -->|"Yêu cầu đã xác minh"| PS
    PS --> AUD[("Audit truy cập nhạy cảm")]
~~~

### 6.1. Đọc luồng

1. Dịch vụ định danh xác thực người dùng và cung cấp subject đáng tin.
2. Ứng dụng gọi dịch vụ giả danh với purpose và tenant mà workload được phép.
3. Dịch vụ giả danh tạo hoặc tìm mã bằng mapping/khóa được bảo vệ.
4. Event analytics chỉ chứa pseudonym và thuộc tính thực sự cần cho mục đích.
5. Analytics có quyền truy vấn số liệu nhưng không có quyền đọc mapping tùy ý.
6. Báo cáo ra ngoài được tổng hợp, giới hạn theo tenant và đánh giá khả năng suy luận.
7. Quy trình có phê duyệt mới được tra ngược trong tình huống hợp lệ.

### 6.2. Những ranh giới tin cậy chính

| Ranh giới | Nguy cơ | Kiểm soát |
|---|---|---|
| Client → API | Client giả user_id/tenant_id. | Xác thực, không tin subject tự khai. |
| App → pseudonymization service | Service yêu cầu purpose ngoài quyền. | Workload identity và authorize theo purpose/tenant. |
| Service → mapping vault/KMS | Lộ mapping hoặc khóa. | Least privilege, tách quyền, audit và bảo vệ khóa. |
| Producer → analytics | Event chứa email hoặc dữ liệu hiếm. | Schema allowlist, lọc dữ liệu và kiểm tra mức chi tiết. |
| Analytics → export | Lọc dữ liệu nhóm nhỏ để suy luận identity. | Access control, aggregation, giới hạn truy vấn/xuất. |
| Privacy operations → reverse lookup | Tái định danh không có căn cứ. | Xác minh yêu cầu, phê duyệt, quota, audit. |

Không thiết kế một endpoint công khai cho phép bất kỳ client nào gửi pseudonym để lấy về email của chủ thể.

## 7. Cách 1: token ngẫu nhiên có bảng ánh xạ

Một dịch vụ sinh token ngẫu nhiên bằng bộ sinh số ngẫu nhiên mật mã, rồi lưu ánh xạ theo scope:

~~~text
Scope: tenant=T9, purpose=learning-analytics
Internal subject: U42
Random pseudonym: psn_qx8m2F...

Mapping vault:
(T9, learning-analytics, U42) -> psn_qx8m2F...
~~~

**Ưu điểm:** token không được tính trực tiếp từ email/user_id; có thể thay hoặc vô hiệu hóa mapping riêng lẻ có kiểm soát.

**Đánh đổi:** cần kho ánh xạ, chống mất dữ liệu, quản lý sự đồng thời và kiểm soát đường tái định danh. Nếu mapping vault bị lộ, lợi ích tách biệt suy giảm lớn.

### 7.1. Các chi tiết không được bỏ qua

- Sinh mã có entropy đủ mạnh bằng CSPRNG.
- Đặt unique constraint trên scope + subject và trên pseudonym nếu phù hợp.
- Xử lý hai request tạo cùng mapping bằng transaction/upsert an toàn.
- Bảo vệ backup, replica và cache của mapping như dữ liệu nhạy cảm.
- Không dùng pseudonym làm **bearer credential**. Biết mã không được đồng nghĩa có quyền truy cập hồ sơ.
- Quản lý trạng thái revoked/expired theo chính sách, không giả định xóa mapping sẽ xóa hết dữ liệu downstream.

## 8. Cách 2: HMAC có khóa theo phạm vi

Có thể tạo pseudonym xác định từ canonical subject ID, tenant, purpose và khóa bí mật:

~~~text
pseudonym = Encode(
    HMAC-SHA256(
        key_for_purpose,
        Canonical(tenant_id, purpose_id, subject_id)
    )
)
~~~

Cùng scope, subject và khóa sẽ cho cùng mã; thay một trong các thành phần này có thể cho mã khác.

**Ưu điểm:** khi ứng dụng biết subject ID đáng tin có thể tính mã ổn định mà không cần lookup bảng mapping cho chiều đi. **Đánh đổi:** phải bảo vệ khóa và giới hạn quyền tính mã; có thể cần index riêng nếu muốn tra ngược từ pseudonym.

### 8.1. Tại sao không dùng SHA-256(email)?

Email có thể bị thu thập từ danh bạ hoặc danh sách nhân sự. Người có dataset hash(email) có thể tính hash của danh sách ứng viên rồi đối chiếu. Một salt công khai cố định không chặn hoàn toàn kiểu tấn công này.

HMAC có khóa bí mật giảm khả năng tự tính mã khi đối thủ không có khóa, nhưng không loại bỏ rủi ro metadata linkage, lộ khóa hoặc lạm dụng endpoint sinh mã.

### 8.2. Phạm vi và độ mạnh tách biệt

Đưa tenant_id vào dữ liệu HMAC giúp đầu ra khác giữa các tenant. Tuy nhiên, nếu một khóa chung phục vụ tất cả tenant, việc lộ khóa chung có thể ảnh hưởng nhiều tenant. Tách khóa theo purpose/tenant có thể giảm phạm vi tác động khi phù hợp; cần cân nhắc khả năng vận hành và quản trị khóa.

## 9. Ví dụ Python sinh pseudonym bằng HMAC

Đây là mẫu minh họa nguyên lý; triển khai thật phải kiểm tra quyền caller, bảo vệ khóa và đường audit.

~~~python
import base64
import hashlib
import hmac
import json

def make_pseudonym(
    *,
    subject_id: str,
    tenant_id: str,
    purpose_id: str,
    key_version: str,
    secret_key: bytes,
) -> str:
    if not subject_id or not tenant_id or not purpose_id:
        raise ValueError("Missing subject or scope")
    if len(secret_key) < 32:
        raise ValueError("Use a high-entropy HMAC key")

    payload = json.dumps(
        {
            "domain": "learning-platform.pseudonym.v1",
            "tenant_id": tenant_id,
            "purpose_id": purpose_id,
            "subject_id": subject_id,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")

    digest = hmac.new(
        secret_key,
        payload,
        hashlib.sha256,
    ).digest()
    encoded = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return f"psn_{key_version}_{encoded}"

# Chỉ minh họa cách gọi; khóa thật lấy từ hệ thống bảo vệ khóa.
# key = restricted_key_service.get_key("learning-analytics")
# pseudonym = make_pseudonym(
#     subject_id="U42",
#     tenant_id="T9",
#     purpose_id="learning-analytics",
#     key_version="v1",
#     secret_key=key,
# )
~~~

### 9.1. Điều code này làm được

- Tạo định dạng đầu vào ổn định, tránh nhập nhằng khi ghép chuỗi.
- Thêm domain separation và scope trong dữ liệu HMAC.
- Không đưa email hoặc tên thật vào pseudonym đầu ra.
- Gắn phiên bản để hỗ trợ migration có kiểm soát.

### 9.2. Điều code này chưa làm được

- Không xác thực caller, subject hoặc tenant.
- Không thay thế KMS/HSM, chính sách truy cập khóa và audit.
- Không bảo đảm dữ liệu analytics khác không thể tái nhận dạng.
- Không có khả năng toán học để đảo ngược HMAC ra subject; cần index/mapping hoặc tập đầu vào được phép nếu nghiệp vụ cần tìm ngược.
- Không giải quyết vòng đời, rotation và quyền xóa.

Khóa xuất hiện trong bộ nhớ quy trình ở mẫu này. Một kiến trúc thực có thể dùng thao tác mật mã từ dịch vụ bảo vệ khóa khi khả thi, tránh cấp material bí mật cho nhiều tiến trình.

## 10. So sánh và chọn phương án

| Tiêu chí | Random token + vault | HMAC có khóa |
|---|---|---|
| Mã ổn định cho cùng subject/scope | Có, nếu mapping được giữ. | Có, với cùng scope và key. |
| Không có liên hệ tính toán công khai từ user ID | Có, khi token ngẫu nhiên đúng cách. | Có khi giữ khóa bí mật. |
| Tra ngược về subject | Qua mapping có phân quyền. | Cần index hoặc nguồn bổ sung. |
| Thay một mapping riêng | Tương đối thuận lợi. | Có thể cần chuyển phiên bản hoặc state riêng. |
| Tính mã ở tốc độ cao | Phụ thuộc vault/cache. | Phụ thuộc thao tác HMAC và quản lý khóa. |
| Rủi ro chính | Lộ/mất vault, sai mapping. | Lộ khóa, dùng chung scope quá rộng. |
| Khi rotation | Có thể giữ token nếu không đổi policy. | Mã có thể thay, cần xử lý dữ liệu lịch sử. |

Không dùng một kỹ thuật vì “an toàn nhất” theo tên gọi. Phải đánh giá nhu cầu liên kết, xoay khóa, lưu trữ, xóa, phục hồi và phân quyền cụ thể.

## 11. API bảo vệ việc tạo pseudonym

Một thiết kế không phù hợp:

~~~http
POST /pseudonymize
Content-Type: application/json

{"user_id":"U42","tenant_id":"T12","purpose":"anything"}
~~~

Nếu endpoint tin các trường do client gửi, một người dùng có thể yêu cầu mã cho người khác hoặc scope khác, tạo oracle liên kết.

Thiết kế phù hợp hơn:

1. API xác thực session/workload identity.
2. Subject lấy từ phiên đã xác minh hoặc một yêu cầu quản trị có quyền riêng.
3. Tenant ràng buộc theo chủ thể và tài nguyên nghiệp vụ.
4. Purpose nằm trong danh sách mục đích mà workload được phép.
5. Service chỉ trả pseudonym và thông tin phiên bản/scope cần thiết.
6. Yêu cầu bất thường, truy cập bị từ chối và thao tác nhạy cảm có audit phù hợp.
7. Không đưa khóa HMAC lên browser hoặc client SDK ngoài miền tin cậy.

### 11.1. Hợp đồng dữ liệu gợi ý

~~~json
{
  "request_context": {
    "authenticated_workload": "learning-api",
    "verified_subject": "U42",
    "verified_tenant": "T9"
  },
  "purpose_id": "learning-analytics",
  "result": {
    "pseudonym": "psn_v1_X5z...",
    "key_version": "v1"
  }
}
~~~

Đây là dữ liệu giả lập mô tả ngữ cảnh nội bộ; không phải payload để client tự cung cấp các trường verified.

## 12. Event schema tránh tái đưa identity vào analytics

Ví dụ event:

~~~json
{
  "schema_version": "1.0",
  "event_id": "evt-92d3a",
  "event_type": "lesson.completed",
  "occurred_at": "2026-11-07T10:24:30Z",
  "tenant_scope": "T9",
  "purpose": "learning-analytics",
  "learner_pseudonym": "psn_v1_X5z...",
  "course_id": "C17",
  "lesson_id": "L03",
  "result": "completed",
  "source": "learning-api"
}
~~~

Trong hệ thống thật, tên tenant hoặc mã khóa học cũng có thể là dữ liệu hỗ trợ nhận dạng. Cần đánh giá mức chi tiết và quyền truy vấn.

| Trường cần review | Nguy cơ | Lựa chọn |
|---|---|---|
| email, phone, full_name | Nhận diện trực tiếp. | Không gửi nếu không cần. |
| raw_user_id | Khóa join toàn cục. | Chỉ giữ trong identity/mapping domain. |
| IP, device_id | Theo dõi thiết bị và liên kết sự kiện. | Chỉ giữ khi có mục đích, kiểm soát retention. |
| precise timestamp | Ghép với hoạt động bên ngoài. | Giảm độ phân giải nếu mục đích cho phép. |
| course hiếm, nhóm nhỏ | Dễ suy luận người tham gia. | Tổng hợp hoặc hạn chế xuất. |
| URL/query string | Có thể chứa token/email. | Route template, loại dữ liệu nhạy cảm. |
| free-text comment | Người dùng có thể nhập danh tính. | Kiểm soát xử lý riêng, không tự đẩy vào analytics. |

**Schema allowlist** tốt hơn mặc định xuất mọi field rồi lọc ở dashboard. Các dữ liệu bị loại cần không xuất hiện cả trong error log, dead-letter queue hoặc debug trace có quyền truy cập rộng.

## 13. Rủi ro linkability và suy luận danh tính

Ngay cả không có bảng ánh xạ, các bản ghi có thể chứa tổ hợp gần như duy nhất:

~~~text
learner_pseudonym = psn_...
department = nhóm chỉ có 3 nhân viên
course = chuyên đề đặc biệt
timestamp = thời điểm công khai trong lịch đào tạo
~~~

Một đồng nghiệp có thể biết duy nhất người nào ở nhóm đó tham gia khóa học tại thời điểm trên.

Các loại nguy cơ:

- **Singling out:** phân biệt được một hồ sơ duy nhất dù không biết tên.
- **Linkability:** ghép các bản ghi của cùng một chủ thể.
- **Inference:** suy ra danh tính hoặc thuộc tính nhạy cảm từ dữ liệu phụ trợ.
- **Membership disclosure:** biết một người có trong nhóm dữ liệu nhất định.
- **Attribute disclosure:** nhóm quá nhỏ tiết lộ thuộc tính của thành viên.

### 13.1. Kiểm soát bổ sung

- Tối thiểu hóa trường dữ liệu và độ chi tiết.
- Tổng hợp theo nhóm đủ lớn, theo chính sách rủi ro.
- Giới hạn bộ lọc có thể tạo nhóm quá nhỏ hoặc suy ra bằng phép trừ giữa hai báo cáo.
- Hạn chế xuất dữ liệu chi tiết và quyền truy vấn ad hoc.
- Xem xét dữ liệu công khai mà bên nhận có thể dùng để ghép.
- Đánh giá các biện pháp thống kê bổ sung khi thích hợp; differential privacy là một cơ chế riêng có giả định và ngân sách bảo vệ cần được thiết kế cẩn thận, không tự phát sinh chỉ vì có pseudonym.

## 14. Mapping vault là tài sản cần bảo vệ

Nếu dùng token ngẫu nhiên hoặc muốn tìm từ pseudonym về subject, kho ánh xạ là thành phần nhạy cảm nhất.

### 14.1. Mô hình bản ghi

~~~text
tenant_id:       T9
purpose_id:      learning-analytics
subject_id:      U42
pseudonym:       psn_qx8m2F...
created_at:      2026-11-07T10:00:00Z
status:          active
expires_at:      theo chính sách
~~~

### 14.2. Các biện pháp bắt buộc xem xét

- Tách quyền analytics khỏi quyền mapping.
- Giới hạn service account được tạo/tra cứu mã theo scope.
- Mã hóa dữ liệu khi lưu, xác thực và bảo vệ đường truyền.
- Bảo vệ khóa, backup và bản sao của vault theo chính sách.
- Tạo unique constraints và kiểm tra integrity để tránh ánh xạ sai.
- Audit mọi thao tác reverse lookup, export hoặc thay đổi mapping.
- Giới hạn truy vấn hàng loạt, sử dụng quota và cảnh báo.
- Thực thi retention, xóa và chính sách backup có kiểm soát.

### 14.3. Không gom mọi quyền vào một role

Phân biệt:

- **Generate/resolve:** lấy mã từ subject đã được xác thực.
- **Lookup by subject:** tìm mã của subject cho xử lý lifecycle.
- **Reverse lookup:** tìm subject từ pseudonym, chỉ cho mục đích được phép.
- **Bulk export:** xuất nhiều ánh xạ, quyền rủi ro rất cao.
- **Revoke/delete/rotate:** thay đổi trạng thái ảnh hưởng cả lịch sử và vận hành.

Mỗi khả năng cần được cấp theo mức cần thiết; không vì cùng một kho mà tự động có toàn bộ quyền.

## 15. Tách purpose và tenant để hạn chế theo dõi

Nếu cùng pseudonym xuất hiện ở hệ thống quảng cáo, analytics học tập và hỗ trợ, người nhận có thể tạo hồ sơ rộng ngoài mục đích được phê duyệt.

Một thiết kế có thể sử dụng:

~~~text
Pseudonym scope = (
    tenant,
    processing_purpose,
    recipient_if_needed,
    period_if_needed
)
~~~

Chỉ đưa các chiều thực sự cần thiết. Thiết kế cần nói rõ các dịch vụ nào được phép chuyển đổi giữa scope khác nhau.

**Lưu ý:** Thêm tenant vào chuỗi HMAC giúp tạo mã khác nhưng chưa thay thế tenant isolation trong truy vấn DB. Một endpoint analytics vẫn phải kiểm tra quyền của caller trên dữ liệu từng tenant.

### 15.1. Khi nào cần liên kết xuyên tenant?

Có thể có nghiệp vụ hợp lệ đòi hỏi báo cáo xuyên tenant, chẳng hạn người dùng được phép xem lịch sử của mình tại hai tổ chức. Khi đó cần quyền, mục đích và cơ chế chuyển scope cụ thể. Không nên mặc định mọi analyst có thể liên kết các mã từ nhiều tenant.

## 16. Quản lý khóa và xoay phiên bản

Một hệ thống dùng HMAC có khóa phải định nghĩa vòng đời:

1. Cấp khóa bí mật entropy cao từ nguồn tin cậy.
2. Hạn chế workload có quyền sử dụng khóa hoặc yêu cầu thao tác HMAC.
3. Không commit khóa vào repo, file cấu hình dễ đọc hay log.
4. Gắn phiên bản và chính sách lưu giữ khóa.
5. Có quy trình rotate và ứng phó khi nghi ngờ lộ khóa.
6. Giám sát thao tác sử dụng/quản trị khóa theo cách không ghi secret.
7. Kiểm thử migration và phục hồi.

### 16.1. Rotation ảnh hưởng mã như thế nào?

~~~mermaid
flowchart LR
    V1["Khóa v1 + scope"] --> P1["pseudonym v1"]
    V2["Khóa v2 + scope"] --> P2["pseudonym v2"]
    P1 --> D1[("Analytics cũ")]
    P2 --> D2[("Analytics mới")]
    D1 --> M{"Có cần nối lịch sử?"}
    D2 --> M
    M -->|Có, được phê duyệt| B["Bridge mapping có kiểm soát"]
    M -->|Không| X["Tách kỳ theo chính sách"]
~~~

Đổi khóa làm thay pseudonym với cùng người. Hệ thống phải quyết định:

- Báo cáo trước và sau rotation có cần ghép không?
- Ai được quyền tạo bảng chuyển đổi v1 ↔ v2?
- Dữ liệu cũ giữ nguyên hay được migrate?
- Làm sao tránh đếm đôi trong lúc cả hai phiên bản đồng tồn tại?
- Khi thu hồi khóa v1, yêu cầu xóa/điều tra quá khứ xử lý thế nào?

Thêm tiền tố phiên bản không tự giải quyết những vấn đề này.

## 17. Re-identification có kiểm soát

Một số trường hợp cần biết cá nhân đứng sau mã: xử lý yêu cầu hợp lệ của chủ thể dữ liệu, sửa dữ liệu, điều tra có căn cứ hoặc hỗ trợ tài khoản. Đây là **quyền đặc biệt**, không phải khả năng mặc định của analytics.

Luồng đề xuất:

1. Xác minh người yêu cầu và căn cứ nghiệp vụ/pháp lý.
2. Xác định mục đích, pseudonym, tenant và phạm vi tối thiểu.
3. Kiểm tra authorization; cân nhắc phê duyệt độc lập khi cần.
4. Trả về đúng thông tin cần thiết.
5. Ghi audit actor thực, purpose, đối tượng, ticket và kết quả.
6. Hạn chế lưu bản sao identity trong công cụ hỗ trợ và dashboard rộng.
7. Review sau sử dụng khi có yêu cầu.

Nếu analyst có thể gửi 100.000 pseudonym lấy email mà không cần phê duyệt, việc tách identity đã mất giá trị trong miền đó. API chỉ trả true/false cũng có thể trở thành oracle kiểm tra thành viên.

## 18. Quyền xóa, retention và vòng đời dữ liệu

Không nên xóa mapping rồi cho rằng tất cả dữ liệu còn lại đã thành ẩn danh. Dữ liệu phụ trợ có thể vẫn tái nhận dạng và các hệ thống downstream có thể còn bản sao.

### 18.1. Quy trình xử lý yêu cầu xóa có căn cứ

1. Xác minh chủ thể/người đại diện hợp lệ.
2. Tìm ID nội bộ và các phạm vi purpose/tenant được xử lý.
3. Tra pseudonym tương ứng trong mapping hoặc index theo quyền.
4. Xác định bộ dữ liệu downstream, cache, queue, exports và backup có liên quan.
5. Xác định dữ liệu phải xóa, giữ lại hay xử lý theo ngoại lệ/nghĩa vụ áp dụng.
6. Thực thi xóa hoặc biến đổi theo chính sách, đối soát và ghi trạng thái.
7. Chỉ thay hoặc xóa mapping khi vẫn giữ được khả năng đáp ứng nghĩa vụ còn lại.
8. Thông báo kết quả ở mức phù hợp, nêu rõ những phần chưa thể hoàn thành nếu có.

Thiết kế cần data inventory và lineage từ đầu. Một hash/HMAC không đảo ngược mà không có cách tìm các sự kiện liên quan có thể khiến xử lý vòng đời dữ liệu khó khăn.

### 18.2. Retention theo mục đích

- Dữ liệu phân tích có thời hạn giữ phù hợp mục đích.
- Mapping giữ đủ cho nhu cầu liên kết và xử lý quyền chủ thể, không vô hạn không lý do.
- Audit bảo mật có chính sách và quyền truy cập riêng.
- Backup và snapshot không tự bị xóa khi xóa bản đang hoạt động; cần quy trình phù hợp.
- Dữ liệu đã được chia sẻ sang đối tác phải thuộc quản trị vòng đời được thỏa thuận.

## 19. Fail secure khi dịch vụ giả danh gặp lỗi

Một lỗi nghiêm trọng là fallback từ pseudonym sang raw_user_id/email khi KMS hoặc mapping vault không hoạt động.

| Lỗi | Hành vi an toàn hơn | Không được làm |
|---|---|---|
| HMAC/KMS timeout | Queue/buffer event theo chính sách hoặc bỏ qua analytics không bắt buộc, cảnh báo. | Gửi email hay raw user ID thay thế. |
| Vault không khả dụng | Retry idempotent, backpressure có kiểm soát. | Sinh mapping không nhất quán trong mỗi request. |
| Purpose không được phép | Từ chối và ghi audit phù hợp. | Dùng purpose chung mặc định. |
| Tenant không khớp | Từ chối, không tiết lộ dữ liệu tenant khác. | Tin tenant do client khai. |
| Event chứa trường cấm | Chặn/quarantine có quyền phù hợp và metric lỗi. | Đưa toàn payload vào debug log chung. |
| Key version lạ | Dừng đường xử lý liên quan, cảnh báo và điều tra. | Tự thử mọi khóa hoặc coi mã là tương đương. |
| Rotation dở dang | Theo dõi version, retry, đối soát. | Báo hoàn tất khi dữ liệu liên kết bị thiếu. |

### 19.1. Idempotency với token ngẫu nhiên

Hai request đồng thời cùng tạo token cho subject U42/T9/purpose A có thể sinh hai mã. Dùng unique constraint theo (tenant, purpose, subject), transaction/upsert an toàn và chỉ trả mã đã commit. Không để mỗi producer tự tạo mapping cục bộ thiếu đồng bộ.

### 19.2. Analytics và security audit có thể có độ bền khác nhau

Sự kiện analytics không bắt buộc có thể được buffer hoặc bỏ theo chính sách khi pipeline lỗi. Bằng chứng audit về hành động nhạy cảm có thể yêu cầu độ bền cao và cơ chế riêng. Việc lỗi analytics không được làm thay đổi kết quả authorization hoặc mở đường lộ raw identity.

## 20. Observability của chính dịch vụ giả danh

Cần theo dõi chất lượng và lạm dụng nhưng không biến telemetry thành kho mapping thứ hai.

| Tín hiệu | Ý nghĩa |
|---|---|
| pseudonym_generation_total theo purpose/outcome | Số lần tạo/lấy mã, phát hiện tăng bất thường. |
| mapping_access_denied_total | Theo dõi request không được phép. |
| reverse_lookup_requests_total | Giám sát quyền tái định danh. |
| key_operation_errors_total | Phát hiện KMS lỗi hoặc sai quyền khóa. |
| mapping_conflicts_total | Nhận diện race/unique constraint failure. |
| unknown_key_versions_total | Phát hiện event khác phiên bản và migration lỗi. |
| privacy_schema_rejections_total | Producer gửi trường không phù hợp. |
| pending_privacy_requests | Theo dõi yêu cầu vòng đời chưa hoàn thành. |

Metrics không nên có user_id/pseudonym làm nhãn vì độ biến thiên rất lớn và rủi ro liên kết. Các hoạt động truy vấn nhạy cảm cần audit có quyền riêng, tránh đưa cả raw_user_id và pseudonym vào log vận hành thông thường.

## 21. Case study: nền tảng học tập nhiều tenant

**Bối cảnh:** Một nền tảng đào tạo doanh nghiệp cần hiển thị tiến độ cho từng người học và báo cáo tỷ lệ hoàn thành theo khóa. Hệ thống định danh có email, họ tên, tenant, vai trò; hệ thống analytics cần lưu sự kiện học tập.

### 21.1. Thiết kế chưa phù hợp

~~~text
Identity DB
  -> event user_id, email, name, department,
           tenant, course, lesson, timestamp, device_id
  -> analytics DB
  -> dashboard dùng chung cho nhiều nhóm
~~~

Rủi ro: raw identity được nhân bản; quyền analytics rộng; ID chung tạo khả năng liên kết xuyên tenant và sản phẩm; event có nhiều thuộc tính không cần thiết.

### 21.2. Thiết kế có chủ đích

~~~mermaid
flowchart TD
    A["Người học đăng nhập"] --> B["Ứng dụng xác thực và kiểm tra tenant"]
    B --> C["Pseudonym theo purpose + tenant"]
    C --> V[("Vault hoặc KMS")]
    C --> E["Event đã tối thiểu hóa"]
    E --> S[("Analytics có quyền riêng")]
    S --> R["Báo cáo theo tenant"]
    S --> G["Báo cáo tổng hợp"]
    P["Privacy operation đã xác minh"] --> V
~~~

- Ứng dụng quản lý danh tính và quyền truy cập.
- Pseudonym service quản lý mapping hoặc khóa bí mật, giới hạn caller.
- Analytics chỉ nhận mã theo tenant/purpose và các trường cần phân tích.
- Báo cáo cho người dùng/tenant được cấp quyền; báo cáo đối ngoại tổng hợp khi có thể.
- Quy trình xóa có thể tìm dữ liệu theo subject qua mapping hoặc index.
- Metadata hiếm vẫn được đánh giá nguy cơ suy luận.

### 21.3. Kết quả mong đợi

Người phân tích có thể theo dõi tỷ lệ hoàn tất và tìm bài khó mà không tự động có email người học. Lộ kho analytics không trực tiếp đồng thời lộ toàn bộ bảng ánh xạ. Nhưng liên kết hành vi trong cùng purpose vẫn tồn tại và phải được quản lý; **đó là giảm rủi ro, không phải bảo đảm không thể tái nhận dạng**.

## 22. Kiểm thử các thuộc tính riêng tư

| Bài kiểm thử | Thao tác | Kỳ vọng |
|---|---|---|
| Cùng subject, cùng scope | Tạo hai pseudonym. | Cùng mã nếu thiết kế yêu cầu ổn định. |
| Cùng subject, khác purpose | Tạo analytics và experiment mã. | Mã khác nhau và không có join key mặc định. |
| Cùng subject, khác tenant | Tạo mã cho T9/T12. | Tách biệt theo chính sách. |
| Actor spoofing | Client tự gửi user_id người khác. | Bị từ chối hoặc dùng principal đã xác thực. |
| Scope trái phép | Service A xin purpose B. | Bị từ chối và có audit phù hợp. |
| Lộ email | Cho input có email/secret ở đường lỗi. | Không có dữ liệu cấm ở event/log/trace thông thường. |
| Vault outage | Giả lập timeout và retry. | Không fallback raw ID, không tạo mapping trùng. |
| Race condition | Hai request đồng thời tạo token. | Một mapping hợp lệ cho mỗi scope + subject. |
| Reverse lookup | Analyst thử gọi endpoint tái định danh. | Không có quyền, có audit. |
| Key rotation | Chuyển v1 sang v2. | Cập nhật version/bridge đúng quy trình, không đếm đôi. |
| Metadata linkage | Dataset chỉ có một người thuộc nhóm nhỏ. | Giới hạn báo cáo/xuất phù hợp chính sách. |
| Xóa dữ liệu | Yêu cầu xóa với dữ liệu nhiều scope. | Tìm và xử lý downstream theo lineage. |
| Backup restore | Khôi phục phiên bản cũ có kiểm soát. | Mapping, quyền và retention nhất quán. |

Kiểm thử cần dùng dữ liệu giả lập thay vì sao chép dữ liệu cá nhân thật không cần thiết. Kết quả nên xác minh bằng event, quyền truy vấn và trạng thái dữ liệu thực, không chỉ bằng việc hàm sinh token trả giá trị.

## 23. Checklist review kiến trúc

- [ ] Xác định mục đích xử lý và xem xét dữ liệu tổng hợp có đủ hay không.
- [ ] Liệt kê định danh trực tiếp, thuộc tính gần định danh và nguồn phụ trợ.
- [ ] Threat model bao gồm vault, khóa, linkability, re-identification và cross-tenant.
- [ ] Xác định phạm vi mã theo purpose, tenant, recipient và thời hạn nếu cần.
- [ ] Không gọi dữ liệu giả danh là ẩn danh một cách thiếu cơ sở.
- [ ] Chọn random token/HMAC dựa trên nghiệp vụ, khóa, mapping và vòng đời.
- [ ] Không dùng hash(email) không khóa làm biện pháp bảo vệ chính.
- [ ] Caller được xác thực; subject và scope được kiểm tra ở ranh giới tin cậy.
- [ ] Mapping/khóa tách khỏi hệ thống analytics và được quản lý bởi quyền tối thiểu.
- [ ] Event schema không phát cả pseudonym và raw identity ngoài nhu cầu.
- [ ] Đánh giá linkability qua timestamp, vị trí, nhóm nhỏ và nguồn ngoài.
- [ ] Dashboard, query API và export bị giới hạn đúng tenant/purpose và quyền.
- [ ] Reverse lookup, bulk export và thay mapping là quyền đặc biệt có audit.
- [ ] Có kế hoạch rotation, versioning và liên kết dữ liệu lịch sử theo chính sách.
- [ ] Có quy trình tìm/xóa/giữ dữ liệu theo subject, gồm cache, queue, backups.
- [ ] Khi KMS/vault lỗi, không tự lộ raw ID; có retry hoặc drop đúng chính sách.
- [ ] Có kiểm thử concurrency, cross-purpose, cross-tenant và privacy schema.
- [ ] Bằng chứng về rủi ro còn lại và quyền chịu trách nhiệm được ghi trong quyết định thiết kế.

### 23.1. Mẫu quyết định kiến trúc

~~~text
Quyết định: Dùng pseudonym theo tenant và mục đích học tập.
Tài sản: Danh tính người học, lịch sử và dữ liệu theo tenant.
Mục đích: Phân tích tiến độ, cải thiện chương trình học.
Scope: (tenant_id, purpose=learning-analytics).
Chiến lược: Random token + mapping vault hoặc keyed HMAC theo version.
Source of identity: Principal xác thực tại server; không nhận ID từ client.
Bảo vệ: Vault/KMS tách quyền, schema allowlist, hạn chế analytics export.
Quản trị: Reverse lookup có quyền, căn cứ, phê duyệt và audit.
Lỗi: Không fallback raw ID; buffer/drop analytics theo chính sách.
Vòng đời: Retention, key rotation, data lineage và xử lý yêu cầu xóa.
Kiểm thử: Spoofing, khác scope, vault outage, linkage, migration, restore.
Rủi ro còn lại: Suy luận qua metadata hiếm; lộ vault hoặc khóa.
Owner: Data owner + Security + Privacy + Platform.
~~~

## 24. Bài tập thực hành

**Bối cảnh:** Nền tảng học tập nhiều tenant có ba mục đích: A — hiển thị tiến độ cá nhân; B — phân tích hiệu quả khóa học cho đội sản phẩm; C — gửi thống kê đã phê duyệt cho đối tác. Một người có thể thuộc hai tổ chức; nhân viên hỗ trợ cần xử lý yêu cầu xóa.

Hãy đưa ra phương án:

1. Mục đích nào cần dữ liệu theo cá nhân, mục đích nào chỉ cần số tổng hợp?
2. Có nên dùng chung một pseudonym cho A, B, C và cho hai tenant?
3. Nên chọn token ngẫu nhiên hay HMAC? Điều gì quyết định lựa chọn?
4. Ai được giữ mapping/khóa, ai được tạo mã, ai được tra ngược?
5. Nếu một khóa học chỉ có một người, báo cáo có thể tiết lộ identity không?
6. Khi KMS lỗi, có được thay pseudonym bằng email để giữ đủ event không?
7. Khi rotate khóa, nối hoặc tách dữ liệu lịch sử theo quy tắc nào?
8. Khi có yêu cầu xóa, làm sao xác định mọi pseudonym và dataset liên quan?

**Gợi ý:** Ưu tiên tối thiểu hóa, tổng hợp khi có thể; dùng scope theo purpose/tenant; giữ mapping/khóa ở nơi được bảo vệ; schema không có raw identity; kiểm tra authorization ở server; không fallback sang email; có data lineage và quy trình rotation/xóa được kiểm thử.

## 25. Ghi nhớ

**Pseudonymous identity** giúp hệ thống sử dụng một mã đại diện thay cho định danh trực tiếp, qua đó giảm nhu cầu phân phối thông tin cá nhân đến mọi dịch vụ và người nhận. Giá trị bảo vệ thực tế nằm ở **phạm vi liên kết có chủ đích, quyền truy cập tối thiểu, bảo vệ thông tin bổ sung và chính sách vòng đời dữ liệu**.

Giả danh hóa **không phải ẩn danh hóa**. Mã vẫn có thể liên kết hành vi, được tra ngược bằng mapping/khóa hoặc bị suy luận qua các thuộc tính hiếm. Một kiến trúc an toàn kết hợp pseudonymization với data minimization, purpose limitation, tenant isolation, secure defaults, defense in depth và fail secure.

Khi review secure design, hãy hỏi: **"Dịch vụ này có cần biết danh tính thật không; nếu chỉ cần một mã liên kết, phạm vi nào là tối thiểu; ai có thể khôi phục danh tính; và điều gì sẽ xảy ra nếu khóa, mapping hoặc dataset bị lộ?"** Trả lời được những câu hỏi đó mới là nền tảng để chọn thuật toán và triển khai có thể kiểm chứng.
