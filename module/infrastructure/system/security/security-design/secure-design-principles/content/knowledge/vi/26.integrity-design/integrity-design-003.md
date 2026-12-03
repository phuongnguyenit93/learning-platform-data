# Checksum, MAC và digital signature

## 1. Vấn đề cần giải quyết: dữ liệu không bị hỏng, không bị sửa hay đúng nguồn?

Trong một nền tảng học tập, điểm số đi từ Grade Service sang Report Worker, hồ sơ được lưu ở object storage, webhook của đối tác thông báo hoàn thành khóa học, còn Certificate Issuer ký PDF chứng chỉ. Khi những dữ liệu ấy đến nơi nhận, người thiết kế phải trả lời các câu hỏi **khác nhau**:

- Bản sao có bị lỗi ngẫu nhiên khi truyền/lưu không?
- Có đối thủ cố ý sửa thông điệp rồi **tính lại giá trị kiểm tra** không?
- Có bằng chứng dữ liệu xuất phát từ một **principal/key được tin cậy** không?
- Một bản tin từng hợp lệ có bị **phát lại** khi job đã hết hạn hoặc quyền bị thu hồi không?
- Người gửi có quyền làm **action này trên resource/tenant này** không?

**Integrity design** bảo vệ tính toàn vẹn của thông tin, nhưng không có một primitive nào tự giải quyết tất cả. Cần phân biệt:

- **Checksum/CRC:** kiểm tra sai lệch, thường chủ yếu phát hiện lỗi ngẫu nhiên. Không có khóa; người sửa dữ liệu cũng có thể tính lại checksum.
- **Cryptographic hash:** SHA-256 hay SHA-3 tạo digest chống va chạm theo thiết kế, nhưng **không có khóa**, nên không tự chứng minh nguồn phát nếu đối thủ kiểm soát cả digest tham chiếu.
- **MAC (Message Authentication Code):** dùng khóa bí mật chung giữa các bên được ủy quyền để kiểm tra nội dung và tính xác thực theo nhóm giữ khóa.
- **Digital signature (chữ ký số):** dùng private signing key và public verification key, hỗ trợ bên thứ ba kiểm tra độc lập mà không được phép ký.

Bài thuộc chương **Integrity design**, module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, có mục tiêu vận dụng **secure defaults, least privilege, defense in depth, fail securely**, nhận diện trust boundary, giảm attack surface và đánh giá kiến trúc trước triển khai.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

1. Chọn đúng checksum, hash, MAC hoặc chữ ký số theo threat model.
2. Phân biệt integrity, authenticity, confidentiality, freshness và authorization.
3. Thiết kế signing input gồm đúng bytes và các metadata quan trọng: tenant, audience, resource, action, version, expiry.
4. Tránh canonicalization ambiguity, replay, algorithm/key confusion, signature wrapping và signing oracle.
5. Bảo vệ khóa bí mật, kiểm tra trust root, rotation và key compromise.
6. Viết test tích cực, tiêu cực, race/replay và kiểm tra side effect ở DB/KMS/queue/storage.

> **Nguyên tắc cốt lõi:** `hash_matches`, `mac_valid` hoặc `signature_verified` chỉ là **một điều kiện**. Chúng không thay kiểm quyền và không bảo đảm sự kiện nghiệp vụ đã được cam kết hợp lệ.

## 2. So sánh nhanh bốn cơ chế

| Cơ chế | Có secret/key? | Ai tạo được giá trị? | Chống cố ý sửa dữ liệu? | Xác thực nguồn? | Phù hợp |
| --- | --- | --- | --- | --- | --- |
| Checksum, CRC-32 | Không | Ai biết thuật toán | **Không**, nếu attacker sửa được cả checksum | Không | Lỗi truyền/lưu ngẫu nhiên. |
| SHA-256 hash không khóa | Không | Bất kỳ ai | **Có điều kiện:** digest tham chiếu phải đáng tin | Không, nếu digest tự khai | Content address, trusted manifest. |
| HMAC-SHA-256 | **Khóa bí mật chung** | Bất cứ principal nào biết secret | Có theo giả định bảo mật phù hợp | Xác thực **nhóm giữ khóa**, không phân biệt từng thành viên cùng giữ secret | Webhook, tích hợp dùng shared secret. |
| Ed25519, ECDSA, RSA-PSS signature | **Private key** để ký, public key để verify | Principal sử dụng được private key | Có theo giả định thuật toán và key | Liên kết với signing key, phải xác minh key thuộc trusted issuer/purpose | Manifest, artefact, phân phối đa bên. |

Một cơ chế khác là **AEAD** như AES-GCM hoặc ChaCha20-Poly1305, vừa mã hóa vừa tạo authentication tag với key và nonce. Tag AEAD **không phải** chữ ký công khai; không chứng minh một cá nhân cụ thể đã ký.

### 2.1. Integrity khác authenticity

Checksum đúng nghĩa là phép tính lại khớp giá trị so sánh; nếu giá trị tham chiếu do đối thủ cung cấp, nó không nói gì về nguồn. MAC/chữ ký giúp gắn dữ liệu với khóa; sau đó **trust binding** mới trả lời khóa có thuộc nguồn được phép hay không.

### 2.2. Integrity khác confidentiality

HMAC và digital signature **không che nội dung**. Một event được ký hợp lệ vẫn có thể lộ PII nếu broker/log cho người không cần đọc. Dùng encryption/TLS và data minimization riêng.

### 2.3. Authenticity khác authorization

Một đối tác được cấp HMAC key để gửi `CourseCompleted` **không tự có quyền** gửi `GrantAdminRole`. Một Certificate Issuer có private key hợp lệ **không tự có approval** cho mọi chứng chỉ. Quyền phải được đánh giá theo action/resource/tenant/state.

## 3. Threat model: đối thủ sửa dữ liệu ở đâu?

| Tình huống | Khả năng đối thủ/sự cố | Cơ chế có giá trị | Rủi ro còn lại |
| --- | --- | --- | --- |
| Lỗi bit khi sao chép file | Byte thay đổi ngẫu nhiên | Checksum/CRC, hash | Không xác minh ai đưa file. |
| Attacker thay tệp và `.sha256` | Kiểm soát cả file và digest | Trusted/signed manifest | Cần tin registry/key phát hành. |
| Attacker sửa JSON webhook | Không biết shared secret | HMAC trên bytes và context | Replay vẫn có thể xảy ra. |
| Attacker replay request cũ | Sao chép message/tag hoàn chỉnh | Authenticated timestamp, nonce, atomic dedupe | Cần expiry, idempotency và business policy. |
| Một service ít quyền chiếm khóa dùng chung | Biết HMAC secret | Chia khóa/purpose, revoke, quyền hẹp | Có thể giả các producer chia khóa. |
| Signing service bị chiếm | Có quyền dùng private key/KMS Sign | Narrow API, job approval, audit, key grants | Chữ ký tạo ra có thể hợp lệ về crypto nhưng sai nghiệp vụ. |
| Proxy/broker thay metadata không được ký | Đổi tenant, audience hoặc action | Bind context vào signing input | Cần hiểu canonicalization/route. |
| Key registry bị sửa | Chèn public key attacker | Bảo vệ trusted registry/control plane | Kẻ có quyền control plane vẫn nguy hiểm. |

### 3.1. Xác định security objectives

> **OBJ-INT-A:** dữ liệu được sử dụng phải khớp digest hoặc MAC/chữ ký với **nguồn tham chiếu đáng tin**, tùy use case.

> **OBJ-INT-B:** một event đã ký cho tenant A, action X hoặc audience Y **không thể** được diễn giải thành event cho tenant B, action Z hoặc audience khác.

> **OBJ-INT-C:** replay, duplicate, stale approval hoặc key bị thu hồi **không được** tạo side effect trái quyền.

> **OBJ-INT-D:** chỉ workload được ủy quyền mới dùng private/signing key cho đúng approved job, key purpose và resource.

> **OBJ-INT-E:** khi verification, trust lookup hoặc policy thất bại, hệ thống **không** fallback sang unsigned, checksum-only hay quyền admin.

## 4. Checksum và CRC: phát hiện lỗi, không xác thực người gửi

**Checksum** là giá trị tính từ dữ liệu để nhận diện sai lệch khi hai bên so sánh. CRC-32 được dùng rộng trong error detection. Một checksum nhỏ có thể hiệu quả với những lớp lỗi truyền dẫn, nhưng không được thiết kế để chống kẻ chủ động tạo nội dung thay thế.

```python
import zlib

payload = b"grade-batch:18:published:v7"
checksum = zlib.crc32(payload) & 0xffffffff

received = b"grade-batch:18:published:v7"
if (zlib.crc32(received) & 0xffffffff) != checksum:
    raise ValueError("Accidental corruption detected")
```

Nếu attacker được sửa `payload` và `checksum`, họ chỉ việc tạo checksum mới:

```text
Honest:   data = "score=8", crc = CRC32(data)
Attacker: data = "score=10", crc = CRC32(data)
Receiver: CRC32(received_data) == received_crc
Result:   PASS, nhưng nguồn và sự cho phép vẫn không được chứng minh.
```

### 4.1. Khi dùng CRC là hợp lý

Dùng để kiểm transport corruption, chunk replication hoặc storage errors khi **đã có cơ chế authentication/authorization khác**. Không xem CRC là bằng chứng webhook do partner gửi, approval của reviewer hoặc phần mềm update được phát hành bởi tổ chức tin cậy.

### 4.2. Đừng đặt tên `signature` cho CRC

Một chuỗi hex trong trường `signature` không biến checksum thành chữ ký số. Review phải xem rõ **thuật toán, secret/key, signing input và trust model**.

## 5. Cryptographic hash: checksum mạnh hơn nhưng không có khóa

Hàm hash mật mã như SHA-256 tạo digest có độ dài cố định. Với thuật toán phù hợp, những mục tiêu gồm:

- **Preimage resistance:** khó tìm dữ liệu đầu vào khi biết digest.
- **Second-preimage resistance:** khó tìm đầu vào khác có cùng digest với một message cho trước.
- **Collision resistance:** khó tìm hai thông điệp bất kỳ có cùng digest.

MD5 và SHA-1 không phù hợp làm nền tảng collision-resistant cho **thiết kế chữ ký/manifest mới**. SHA-256, SHA-3 và các hàm hash hiện đại được phê duyệt theo nền tảng là những lựa chọn đáng cân nhắc.

### 5.1. Hash tệp theo streaming

```python
import hashlib

def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
```

**Lưu ý:** `SHA256(file)` chỉ có giá trị kiểm chứng chống attacker khi digest được **neo vào nguồn đáng tin**. Nếu attacker kiểm soát cả PDF và tệp chứa SHA-256, cặp giả vẫn khớp.

### 5.2. Ví dụ manifest được tin

```json
{
  "artifact": "certificate-72.pdf",
  "digest_alg": "SHA-256",
  "digest": "<digest-of-exact-bytes>",
  "tenant_scope": "school-A",
  "certificate_revision": 4
}
```

Nếu manifest này được ký bởi một signing key đã xác minh đúng purpose và trust, verifier có thể đối chiếu hash với file. **Digest là phần được bảo vệ trong manifest, không phải một lời khẳng định độc lập từ file host.**

### 5.3. Hash không phải biện pháp che dữ liệu

Hash email, mã học viên hoặc giá trị trong không gian nhỏ có thể bị dò/dictionary attack và ghép nối dữ liệu. Không gọi hash PII là “ẩn danh tuyệt đối” khi thiết kế audit, event hoặc public manifest.

## 6. MAC: integrity và origin theo shared secret

**Message Authentication Code (MAC)** là hàm có khóa, tạo một tag phụ thuộc thông điệp và key bí mật. Bên nhận biết key có thể kiểm tag; đối thủ không biết key không thể tạo tag hợp lệ cho dữ liệu tùy ý với xác suất đáng kể, khi thuật toán và key được dùng đúng.

```mermaid
sequenceDiagram
    participant P as Partner webhook producer
    participant R as Receiver
    participant K as Trusted shared-key registry
    participant A as Business authorization

    P->>P: MAC(secret, bound message bytes)
    P->>R: Body + event metadata + tag
    R->>K: Resolve registered key for sender/purpose
    K-->>R: Approved secret reference
    R->>R: Verify MAC on exact bytes
    R->>R: Check timestamp / replay ID
    R->>A: Authorize event, tenant, resource
    A-->>R: ALLOW / DENY / ERROR
```

### 6.1. MAC chứng minh điều gì?

MAC hợp lệ giúp receiver tin rằng message được tạo bởi **một chủ thể có quyền sử dụng shared key**. Nếu producer và receiver cùng giữ key, cả hai có thể tạo tag hợp lệ. Nếu năm producer dùng một key, receiver không thể dùng riêng tag để phân biệt chắc chắn producer nào đã tạo.

### 6.2. Chia khóa theo phạm vi

Chọn khóa riêng theo **đối tác, môi trường, protocol/purpose**, và tenant khi threat model cần. Một `shared-platform-secret` cho nhiều role có thể phá least privilege: Notification Worker lộ key có thể giả bản tin của Issuer.

### 6.3. MAC không bảo mật nội dung

Một JSON chứa tên/email/điểm có HMAC vẫn có thể được đọc bởi mọi consumer nhận payload. Cần encryption, audience scoping và minimization phù hợp.

## 7. HMAC-SHA-256 và constant-time verification

**HMAC** là MAC chuẩn được xây từ hàm hash theo cấu trúc được thiết kế có khóa. Không nên tự tạo `SHA256(secret + message)` hay `SHA256(message + secret)`: các kiểu MAC tự chế có thể mắc lỗi như length extension hoặc composition sai.

```python
import hashlib
import hmac

def compute_tag(secret: bytes, message: bytes) -> bytes:
    return hmac.new(secret, message, hashlib.sha256).digest()

def verify_tag(secret: bytes, message: bytes, tag: bytes) -> bool:
    expected = compute_tag(secret, message)
    return hmac.compare_digest(expected, tag)
```

**Secret phải đến từ secret manager/provisioning đáng tin**, không hardcode. Thông điệp phải là **byte sequence xác định** được hai bên thống nhất. `hmac.compare_digest` giúp giảm một số timing leaks so với so sánh chuỗi thông thường; nó **không thay** bảo vệ key, nonce/replay policy hay kiểm authorization.

### 7.1. Tag truncation

Một protocol đôi khi cho phép cắt tag tới một độ dài đã phân tích bảo mật. Không tự cắt còn bốn byte vì “gọn”; tag ngắn hơn làm brute-force forgery dễ hơn.

### 7.2. HMAC với hash cũ

Không chọn HMAC-MD5 hoặc cấu trúc chưa được phê duyệt cho thiết kế mới khi có HMAC-SHA-256 và baseline hiện đại. Tính an toàn của HMAC không hoàn toàn đồng nhất với collision resistance của hash cơ sở, nhưng **không phải lý do** để chọn cấu hình legacy khi không cần.

## 8. Digital signature: private key ký, public key kiểm

Một digital signature cho phép người giữ private signing key tạo chữ ký và những verifier có public key tương ứng **kiểm mà không giữ quyền ký**.

```mermaid
sequenceDiagram
    participant I as Certificate Issuer
    participant K as KMS / protected signing key
    participant O as Artifact store
    participant V as Independent verifier
    participant T as Trusted key registry

    I->>I: Validate approved job and exact manifest
    I->>K: Sign context-bound manifest bytes
    K-->>I: Signature
    I->>O: PDF + manifest + signature
    O-->>V: Download artifact
    V->>T: Resolve approved public key & purpose
    T-->>V: Verified key / trust status
    V->>V: Verify signature, digest and context
```

Các nhóm thường gặp gồm **Ed25519**, **ECDSA** với tham số được chấp thuận (ví dụ P-256) và **RSA-PSS**. Chọn theo chuẩn/nền tảng/interoperability, bảo vệ key và dùng thư viện mật mã được duy trì. Với ECDSA, lỗi nonce có thể làm lộ khóa; không viết thuật toán ký/padding riêng.

### 8.1. Mẫu Python dùng Ed25519

```python
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

# Test fixture only: production key phải được quản lý theo key policy.
private_key = Ed25519PrivateKey.generate()
public_key = private_key.public_key()

message = b"edu-certificate:v1:tenant-A:certificate-72"
signature = private_key.sign(message)

try:
    public_key.verify(signature, message)
    ok = True
except InvalidSignature:
    ok = False

assert ok
```

Đây là **ví dụ cách gọi API**, chưa phải protocol production. Signing input thực phải bind đầy đủ resource, tenant, purpose, revision và content; public key phải có provenance/trust đúng.

### 8.2. Chứng minh “ai ký” không đơn giản là signature PASS

Một attacker có thể tự sinh private/public key rồi ký tài liệu giả. Nếu verifier lấy public key từ chính tài liệu ấy mà không kiểm **trusted issuer registry/PKI**, kết quả signature PASS chỉ chứng minh **attacker cũng biết private key của họ**.

### 8.3. Non-repudiation có điều kiện

Digital signature có thể hỗ trợ bằng chứng attribution tốt hơn MAC chia khóa, nhưng khẳng định pháp lý “không thể chối bỏ” còn phụ thuộc identity proof, signing process, key custody, audit, trusted time và pháp luật. Automation service ký không tự chứng minh một cá nhân trực tiếp phê duyệt nội dung.

## 9. Chữ ký hợp lệ không cấp business permission

Một Certificate Issuer có KMS Sign permission nhưng nhận lệnh:

```json
{
  "action": "issue_any_certificate",
  "tenant_id": "school-B",
  "student_id": "student-17",
  "approved": true,
  "key_id": "issuer-production-key"
}
```

Nếu Issuer ký ngay vì service caller có mTLS, nó trở thành **confused deputy**. Kết quả chữ ký có thể hoàn toàn hợp lệ cryptographically dù action trái quyền.

**Thiết kế đúng hơn:** `issue_approved_certificate_job(job_id)`; Issuer xác minh approved job từ authoritative store, tenant/student/course, revision, expiry, trạng thái, quyền workload; **server tự chọn key/payload** theo job/policy. KMS chỉ cấp Sign trên key cần thiết, không cấp quản trị key hoặc Sign tùy ý cho Notification Worker.

### 9.1. Ba lớp kiểm khác nhau

| Lớp | Câu hỏi | Cơ chế |
| --- | --- | --- |
| Cryptographic integrity | Đúng bytes? Đúng MAC/signature với key đã chọn? | HMAC, signature, digest. |
| Key/identity trust | Key có được tin cho issuer/purpose/audience này? | Trusted registry, PKI, key policy. |
| Business authorization | Actor/service/job có quyền action/resource/tenant/state hiện tại không? | PEP/PDP, approval, revision guard, IAM/DB/KMS grants. |

**Cả ba có thể cần đạt**, không được gộp thành một boolean `verified=true` rồi thực thi.

## 10. Signing input: điều gì được bảo vệ, điều gì bị bỏ sót?

Trước khi tạo MAC hoặc signature, phải xác định **exact bytes** là gì. Mọi field ảnh hưởng đến cách diễn giải, quyền, đích và thời gian nên được bind vào signing input hoặc được xác minh độc lập bằng một nguồn đáng tin.

| Thành phần | Ví dụ | Nếu không bind |
| --- | --- | --- |
| Protocol purpose/version | `edu-webhook:v1` | Tag được dùng nhầm ở protocol khác. |
| Audience/recipient | `completion-receiver` | Message chuyển sang consumer khác. |
| Sender/issuer binding | `partner-A` / registered key | Sai quyền/người gửi. |
| Action/event type | `CourseCompleted` | Dữ liệu bị diễn giải thành lệnh khác. |
| Tenant/resource | `school-A`, `student-17` | Thay target/scope ngoài chữ ký. |
| Content/revision | SHA-256 artifact, `v7` | Approval áp cho nội dung đã thay đổi. |
| Expiry/timestamp | issued time, expiry | Replay hoặc dùng sau hết hạn. |
| Event ID/nonce | `evt-001` | Không hỗ trợ dedupe/replay guard. |
| Algorithm/key purpose | Signature/HMAC profile | Algorithm/key confusion. |

**Không nhất thiết mọi event phải chứa toàn bộ field**. Cần chọn theo threat model và kiểm phần còn lại từ authority đúng.

### 10.1. Domain separation

Một tag được tạo cho `edu-grade-status:v1` không được dùng như quyền thực thi `edu-certificate-issue:v1`. Thêm **purpose-specific protocol prefix** và dùng key scope phù hợp để tách hai miền ý nghĩa.

### 10.2. Nối chuỗi sai tạo ambiguity

`"A" + "BC"` và `"AB" + "C"` đều thành `"ABC"`. Dùng **length prefix, unambiguous framing hoặc canonical encoding** thay vì nối field tùy tiện.

```python
def frame(part: bytes) -> bytes:
    if len(part) >= 2**32:
        raise ValueError("Field exceeds protocol limit")
    return len(part).to_bytes(4, "big") + part

def signing_input(tenant: bytes, event_id: bytes, raw_body: bytes) -> bytes:
    return (frame(b"edu-webhook:v1")
            + frame(tenant)
            + frame(event_id)
            + frame(raw_body))
```

Hợp đồng cần quy định string encoding, number format và validation. Không tự dùng `str(obj)` làm representation ký.

## 11. Canonicalization: JSON giống nhau về ý nghĩa có thể khác bytes

Hai body sau có thể diễn đạt cùng object theo nhiều parser:

```json
{"tenant":"school-A","score":8.5}
```

```json
{
  "score": 8.5,
  "tenant": "school-A"
}
```

Nhưng raw bytes **khác nhau**, nên tag/signature trên raw bytes cũng khác.

### 11.1. Hai chiến lược hợp lệ

1. **Raw-byte signing:** producer ký đúng body bytes sẽ truyền, receiver verify trên **raw bytes đã nhận**, trước parse/transform. Hay dùng với webhook.
2. **Canonical encoding:** cả hai bên cùng serialize theo quy tắc chuẩn về thứ tự keys, UTF-8, số, timestamps, Unicode và duplicate fields; có thể xét **JSON Canonicalization Scheme** khi phù hợp.

Không giả định `JSON.stringify` ở hai ngôn ngữ hoặc thư viện khác nhau luôn cho cùng byte sequence.

### 11.2. Những trường hợp phải kiểm

- Thứ tự object keys, whitespace, newline.
- Unicode escapes/normalization và UTF-8.
- Number `1`/`1.0`/exponent, large integer và precision.
- Duplicate JSON keys: parser có thể chọn giá trị đầu/cuối hoặc reject.
- Null/missing field, array order và nested objects.
- Body compression/encoding, proxy rewrite, HTTP framing.
- Header/metadata có nhiều giá trị trùng, case và canonicalization.

### 11.3. Không ký riêng body rồi tin header tenant tự khai

Nếu chữ ký chỉ bao phủ `{"completed":true}` còn `X-Tenant-ID` không được bảo vệ, một message có thể bị chuyển từ A sang B. Bảo vệ những field có tác động tới **authorization và routing**, hoặc lấy chúng từ authoritative context không thể bị attacker sửa.

## 12. Replay: integrity không đồng nghĩa freshness

Một request đã có HMAC hợp lệ hôm qua có thể bị gửi lại nguyên vẹn hôm nay. Vì bytes không đổi, **verify MAC vẫn PASS**. Nếu mỗi lần xử lý tạo một certificate hoặc chuyển tiền, đây là lỗi replay/idempotency, không phải lỗi tính toán tag.

### 12.1. Kiểm soát nên cân nhắc

- **Timestamp/expiry nằm trong authenticated input**, giới hạn allowed skew.
- **Event ID/nonce** cũng được MAC/sign và có scope phù hợp.
- **Atomic dedupe** ở DB/job store để hai workers không tạo side effect trùng.
- **State/version guard** gần transaction commit.
- **Job authorization/revocation** tại thời điểm thực thi khi policy yêu cầu.
- **Retry contract:** duplicate event có thể trả kết quả cũ, không tạo chứng chỉ mới.

```mermaid
flowchart TD
    M["Received message"]
    C{"Verify MAC/signature and key trust?"}
    F{"Freshness, audience, expiry valid?"}
    A{"Business action/resource allowed?"}
    D{"Atomic dedupe and state guard?"}
    E["Commit authorized effect"]
    X["Reject or return prior idempotent outcome"]

    M --> C
    C -->|"No"| X
    C -->|"Yes"| F
    F -->|"No"| X
    F -->|"Yes"| A
    A -->|"No"| X
    A -->|"Yes"| D
    D -->|"Duplicate / conflict"| X
    D -->|"New valid operation"| E
```

### 12.2. Timestamp tự khai không chứng minh thời điểm lịch sử

Một `signed_at` do chính signer đưa vào và ký chỉ chứng minh signer **đã khẳng định** thời gian ấy. Để xác minh chữ ký đã tồn tại vào một thời điểm độc lập, có thể cần **trusted timestamping, transparency log hoặc audit evidence có trust anchor riêng**.

## 13. Webhook HMAC: hợp đồng kỹ thuật có thể kiểm thử

Một đối tác gửi `CourseCompleted` tới `Completion Receiver`. Hai bên thống nhất dùng **HMAC-SHA-256** trên purpose, audience, event ID, timestamp và **raw body**.

### 13.1. Metadata mẫu

```text
X-Event-Id: evt-00083
X-Event-Time: 1795861800
X-Key-Id: registered-partner-key-5
X-Signature-Version: v1
X-Signature: <base64 HMAC tag>

Signing bytes:
  frame("edu-webhook:v1")
  + frame("course-completion-receiver")
  + frame(event_id)
  + frame(timestamp-as-contract-bytes)
  + frame(raw_body)
```

**Quan trọng:** key ID là selector trong **trusted key registry**, không phải permission; thuật toán/version bị giới hạn theo profile. Timestamp phải được lấy đúng chuỗi bytes đã ký, không parse rồi serialize tùy ý nếu protocol có nhiều biểu diễn tương đương.

### 13.2. Pseudocode verify (các helpers cần được triển khai riêng)

```python
import hashlib
import hmac
import time

def frame(part: bytes) -> bytes:
    return len(part).to_bytes(4, "big") + part

def to_sign(event_id: bytes, ts: bytes, raw: bytes) -> bytes:
    return b"".join(frame(p) for p in (
        b"edu-webhook:v1",
        b"course-completion-receiver",
        event_id, ts, raw
    ))

def verify_webhook(request, policy, key_registry):
    if len(request.raw_body) > policy.max_body_bytes:
        raise ValueError("Too large")

    event_id = read_single_valid_id(request.headers, "X-Event-Id")
    timestamp_raw = read_single_timestamp_bytes(request.headers)
    key_id = read_single_registered_key(request.headers)
    received_tag = read_single_decoded_tag(request.headers)

    partner, secret = key_registry.resolve_for_endpoint(key_id)
    expected = hmac.new(
        secret,
        to_sign(event_id, timestamp_raw, request.raw_body),
        hashlib.sha256
    ).digest()
    if not hmac.compare_digest(expected, received_tag):
        raise PermissionError("Invalid MAC")

    issued_at = parse_protocol_timestamp(timestamp_raw)
    if abs(int(time.time()) - issued_at) > policy.max_skew_seconds:
        raise PermissionError("Expired or future event")

    event = strict_parse_event(request.raw_body)
    authorize_partner_action(partner, event)
    # Atomic event-id dedupe + guarded side effect ở transactional layer.
    return event_id, event
```

Các hàm `read_single_valid_id`, `key_registry.resolve_for_endpoint`, `strict_parse_event`, `authorize_partner_action` chỉ là **hợp đồng cần cài đặt**, không phải API Python có sẵn. Ví dụ chưa xử lý mọi edge case của network service, rotation, retry, clock skew, timeout và audit.

### 13.3. Trình tự an toàn

1. Limit headers/body và từ chối các header nhạy cảm lặp/mâu thuẫn.
2. Resolve đúng registered partner/key/audience/version.
3. Verify HMAC trên exact bytes.
4. Validate freshness và chống replay.
5. Parse theo schema nghiêm và kiểm **business authorization**.
6. Commit idempotently; log event ID và outcome **không log secret**.

## 14. Chữ ký số cho file và signed manifest

Khi nhiều bên cần xác minh PDF chứng chỉ, firmware hoặc policy bundle **mà không giữ shared secret**, chữ ký số trên một **manifest có ngữ cảnh** thường phù hợp.

```json
{
  "manifest_type": "edu-certificate-artifact",
  "schema_version": 1,
  "issuer": "certificate-issuer-prod",
  "tenant_scope": "school-A",
  "certificate_ref": "certificate-72",
  "certificate_revision": 4,
  "artifact": {
    "name": "certificate-72.pdf",
    "hash_algorithm": "SHA-256",
    "digest": "<digest-of-exact-pdf-bytes>",
    "length_bytes": 128050
  },
  "issued_at": "2026-11-28T10:30:00Z"
}
```

### 14.1. Verification phải có đủ bước

1. Xác định expected protocol/signing purpose và load trusted public key/PKI từ authority.
2. Canonicalize manifest đúng contract, verify signature trên **đúng bytes**.
3. Tính SHA-256 và size trên **file thực nhận**, đối chiếu với manifest đã xác thực.
4. Kiểm tenant, certificate ID, version, issuer, expiry/revocation/business rules theo quyền.
5. Chỉ sau đó cho recipient phù hợp sử dụng/tải dữ liệu.

### 14.2. Không tin public key do chính file gửi

Nếu attacker gửi PDF, manifest giả, public key của họ và chữ ký tương ứng, `verify` về mặt toán học có thể PASS. Chỉ **trusted key binding** mới giúp kết luận issuer được ủy quyền đã ký.

### 14.3. File lớn, chunk hash và Merkle tree

Có thể hash file streaming hoặc chunk/Merkle tree. **Merkle root phải được tin hoặc ký**; một proof rằng chunk thuộc tree tự khai không chứng minh provenance. Khi dữ liệu chưa verify đủ, không thực thi hành động nhạy cảm dựa vào nội dung đó.

## 15. TLS, mTLS và AEAD không thay message-level integrity

TLS bảo vệ dữ liệu trên **kết nối giữa hai TLS endpoints**; mTLS thêm xác thực cả client certificate/workload peer. Khi proxy terminate TLS, message được chuyển qua một hop khác hoặc nằm trong broker/DLQ/storage, tính bảo vệ của hop trước **không tự tồn tại mãi**.

```mermaid
flowchart LR
    P["Grade Producer"]
    G["Gateway / TLS terminator"]
    B[("Broker + retained events")]
    C["Consumer"]
    S[("Object storage")]

    P -->|"TLS hop"| G
    G -->|"mTLS hop"| B
    B -->|"TLS hop"| C
    C --> S
```

Nếu broker/connector có thể sửa payload mà consumer cần chứng minh nội dung gốc của producer, cân nhắc **message-level MAC/signature**. Nếu mTLS, broker ACL và authorization đủ đáp ứng threat model, không nhất thiết gắn HMAC vào mọi request để rồi mở rộng hệ thống phân phối khóa.

### 15.1. AEAD là gì?

**Authenticated Encryption with Associated Data (AEAD)**, như AES-GCM hay ChaCha20-Poly1305, cung cấp confidentiality và integrity cho ciphertext/associated data dưới key thích hợp. **Nonce/IV** phải được dùng đúng theo yêu cầu thuật toán; nonce reuse có thể phá vỡ an toàn nghiêm trọng.

- **Ciphertext** được mã hóa; authentication tag phát hiện sửa đổi theo giả định bảo mật.
- **Associated data (AAD)** là metadata được xác thực nhưng không mã hóa, như context/tenant khi phù hợp.
- **AEAD tag không phải chữ ký số**: mọi principal có key có thể tạo ciphertext/tag.
- Encryption không tự quyết định ai được phép đọc grade, sửa policy hoặc cấp chứng chỉ.

### 15.2. Stored copies cần policy riêng

TLS không tự bảo vệ dữ liệu đã được giải mã và lưu ở outbox, broker, DLQ, archive, analytics, cache hoặc backup. Chọn encryption, IAM, data minimization, signature và retention theo **mỗi trust boundary**.

## 16. Algorithm confusion, `kid` và trusted key lookup

Một số định dạng mang trường `alg`, `kid`, public key hoặc URL tìm key. Nếu verifier để input tự chọn phương thức kiểm tra, một chữ ký có vẻ hợp lệ có thể không chứng minh trusted issuer.

### 16.1. Quy tắc an toàn

1. **Allowlist algorithm** theo key/purpose/protocol, không cho `alg=none` hoặc thuật toán yếu tùy caller.
2. Không tự đổi từ asymmetric verification sang **HMAC** theo header attacker điều khiển.
3. `kid` chỉ là lookup hint, phải resolve trong **trusted registry** cho expected issuer, audience, environment và purpose.
4. Không fetch key từ URL `jku`, `x5u` hoặc một `public_key` caller tự khai mà không có trust policy; tránh SSRF và key injection.
5. Xác minh key type, permitted algorithm, trạng thái active/retired/revoked và phạm vi.
6. Reject conflicting/duplicate metadata và giới hạn lookup/rate để tránh DoS.

### 16.2. Key self-signed không phải trusted issuer

```text
Attacker:
  create key pair
  sign fake CertificateIssued
  attach its public key to message

Unsafe verifier:
  signature mathematically valid under attached key => trusted issuer

Safe verifier:
  expected issuer/purpose => approved public key registry
  verify with approved key => then check business authorization
```

**Registry/trust bundle** có thể chứa public key không bí mật, nhưng **quyền thay đổi registry rất đặc quyền**. Nếu attacker thêm được key của mình vào trusted registry, cryptography không còn bảo vệ đúng người ký.

## 17. Key lifecycle và nguyên tắc đặc quyền tối thiểu

Thuật toán mạnh không cứu được một HMAC secret bị lộ hoặc một service được phép gọi `sign-any` với bất kỳ key/payload nào.

```mermaid
flowchart LR
    DEF["Define purpose/scope"]
    GEN["Generate/provision key"]
    REG["Bind identity in trusted registry"]
    USE["Authorized MAC/Sign operation"]
    ROT["Rotate and overlap"]
    RET["Retire or revoke"]
    INC["Compromise response"]

    DEF --> GEN --> REG --> USE --> ROT --> RET
    USE -.-> INC
```

### 17.1. MAC key và signing key

| Vấn đề | HMAC/shared secret | Private signing key |
| --- | --- | --- |
| Bên cần secret | Producer và receiver được phép MAC/verify | Signer/Signing Service; verifier chỉ cần public key. |
| Verifier bị chiếm | Có thể mất secret và tạo tag giả | Chỉ lộ public key không cho quyền ký. |
| Quản lý | Secret manager/provisioning, hạn quyền theo partner/purpose | KMS/HSM/protected runtime khi hỗ trợ, grants hẹp. |
| Attribution | Không phân biệt những bên cùng dùng key | Theo signing key và trust binding, audit. |
| Rotation | Phối hợp secret với producer/receiver | Rotate private key, trusted public key registry và verification policy. |

### 17.2. Tách khóa theo purpose và environment

Không dùng một key cho webhook A, event B, JWT admin, signed artifacts và dev/prod. Một leak không nên tạo quyền giả ở tất cả protocols. Nếu phải dẫn xuất keys từ root secret, dùng KDF chuẩn phù hợp và **domain separation**, không invent cryptographic key derivation bằng phép nối chuỗi tùy tiện.

### 17.3. Bảo vệ secret/private key

Không lưu trong source, container image, CI logs, debug dumps, queue metadata hoặc backup không kiểm soát. Xét secret manager, runtime identity, protected key store/HSM/KMS và rotation. Không tuyên bố “KMS đã giải quyết hết” khi caller vẫn có quyền `Sign` với payload do mình chọn.

### 17.4. Cấp quyền ký phải gắn job

Certificate Issuer chỉ cần quyền `KMS Sign` cho **key được cấp** và action đúng; không cần `DeleteKey` hoặc policy-admin. Notification Worker/Preview Worker không có signing grant. Issuer kiểm **approved job, content revision, tenant/resource, state và expiry** trước khi gọi KMS.

## 18. Key rotation, revocation và chữ ký lịch sử

Cần phân biệt:

- **Active:** key được phép ký/tạo tag mới cho purpose đã định.
- **Retired for signing:** không ký mới, có thể tiếp tục xác minh một số thông điệp cũ theo policy.
- **Revoked/compromised:** niềm tin bị ảnh hưởng; phải xét dấu vết ký trái phép, phạm vi và thời gian.
- **Unknown/untrusted:** không được chấp nhận làm issuer có thẩm quyền.

### 18.1. HMAC key rollover

Có thể cho phép hai **registered keys** trong một cửa sổ chuyển đổi ngắn, theo partner/endpoint/audience/purpose. Không thử mọi key trong kho vô hạn. Nếu key cũ bị lộ, cần xử lý incident, không giữ overlap vì tiện.

### 18.2. Digital-signature rotation

Public key cũ có thể phải được giữ để **verify artifacts lịch sử** đã phát hợp lệ. Tuy nhiên, một private key bị nghi lộ không tự tương đương key “retired an toàn”. Phải xác định khoảng thời gian ảnh hưởng theo audit/trusted timestamps/transparency evidence khi có, không chỉ tin `signed_at` tự khai.

### 18.3. Incident response

1. Chặn/giới hạn khả năng dùng key nghi lộ để ký/tag mới.
2. Rotate/revoke và cập nhật trusted key registry/consumers.
3. Đánh giá artefacts/events có thể bị ký giả trong cửa sổ ảnh hưởng.
4. Kiểm lại approved jobs, trust records và key grants.
5. Thông báo partners/verifiers, xử lý offline cache và backup khi cần.
6. Audit nguyên nhân key lộ và bảo vệ control plane để tránh tái diễn.

**Fail securely:** không bỏ signature verification hoặc chấp nhận mọi public key khi key registry không sẵn sàng.

## 19. Message broker, outbox và async jobs

Event-driven systems có producer, broker, consumer, retry, DLQ, archive và replay. Broker mTLS/SASL/ACL xác thực **quyền kết nối/publish/subscribe theo broker**, không tự xác thực **business meaning** của từng event.

### 19.1. Event minh họa

```json
{
  "event_id": "evt-0083",
  "event_type": "GradeBatchPublished",
  "schema_version": 1,
  "producer": "grade-service",
  "audience": "dashboard-projection",
  "tenant_scope": "school-A",
  "batch_ref": "batch-18",
  "batch_version": 7,
  "occurred_at": "2026-11-28T10:30:00Z"
}
```

Nếu ký/MAC message, contract phải quy định **payload bytes và các headers/metadata có tác động bảo mật** được bind như thế nào. Đừng ký body nhưng tin `x-tenant-id` hay `x-action` do caller có thể sửa.

### 19.2. Không tin `approved=true`

Worker nhận event có chữ ký hợp lệ vẫn phải xác minh job/approval theo nguồn thẩm quyền: action, resource, tenant, revision, state, expiry, cancel/revocation và workload identity. Chữ ký bảo vệ **thông điệp từng được phát**, không bảo đảm công việc **còn được phép chạy**.

### 19.3. Transactional outbox và fact đúng

Outbox có thể giúp business state và event record được ghi trong cùng transaction DB. Nhưng signature trên `PublishRequested` không biến yêu cầu ấy thành trạng thái `Published`. Relay có thể gửi lặp; consumer cần idempotency và kiểm event ID/version.

### 19.4. Replay và quyền của consumer

Một event đã ký từ hôm qua được phát lại từ DLQ vẫn có thể pass verify; worker phải kiểm **freshness, approved job policy và state**. Nếu có mô hình approved snapshot không tái phân quyền lúc chạy, phải giới hạn scope/TTL và mô tả rõ, không coi mọi old message có quyền vô hạn.

## 20. Integrity trên file, backup và Merkle root

Các lớp bảo vệ thường kết hợp:

1. CRC/checksum trong transport/storage để nhận diện corrupt ngẫu nhiên.
2. SHA-256 digest đối chiếu bytes với bản tham chiếu.
3. **Signed manifest** gắn digest với tenant/resource/revision/issuer/purpose.
4. Object IAM, versioning, immutable references, backup policies.
5. Authorization khi tải hoặc xử lý file.
6. Audit/reconciliation khi có thay đổi bất thường.

### 20.1. Backup nhất quán khác checksum đúng

Các chunk backup có hash chính xác vẫn có thể đến từ **nhiều thời điểm dữ liệu khác nhau**. Recovery cần snapshot ID/cutoff/schema version, consistent transaction point và restore verification, không chỉ digest của từng chunk.

### 20.2. Merkle tree

Merkle proof chứng minh một chunk thuộc cây có root đã cho. **Root phải được trust hoặc ký**; nếu attacker kiểm soát cả chunk và root, proof của cây giả vẫn hợp lệ về thuật toán.

### 20.3. TOCTOU khi verify file

Một process hash file path rồi **mở lại cùng đường dẫn** sau khi attacker đã thay nội dung có thể xử lý dữ liệu khác với nội dung đã kiểm. Cân nhắc immutable object version, file descriptor/snapshot cố định, content address hoặc guard phù hợp để dùng **đúng bytes đã verify**.

## 21. Cryptographic integrity khác business correctness

Một message có HMAC/chữ ký hợp lệ vẫn có thể chứa dữ liệu sai nghiệp vụ hoặc action không được phép.

| Lớp | Câu hỏi | Công cụ |
| --- | --- | --- |
| Cryptographic integrity | Bytes và context có bị đổi? | Trusted hash, MAC, digital signature, AEAD. |
| Issuer/key trust | Key có thuộc principal tin cậy cho purpose này? | Key registry, CA/PKI, key status. |
| Freshness | Event còn hiệu lực, có bị replay? | Timestamp, expiry, nonce, dedupe. |
| Authentication | Caller hiện tại là ai? | Session, token, mTLS/workload identity. |
| Authorization | Subject được làm action trên resource/tenant? | PEP/PDP, role/relation/tenant, job grants. |
| Business invariant | Approval, state và revision có khớp? | Domain validation, state machine, conditional write. |
| Confidentiality | Ai được xem payload? | Encryption, IAM, minimization và retention. |

### 21.1. Crypto PASS, policy DENY là kết quả đúng

Một signed certificate bị **REVOKED** vẫn có chữ ký xác minh PASS, nhưng verifier không nên coi nó đang hợp lệ nếu nghiệp vụ yêu cầu trạng thái còn hiệu lực. Một approved digest revision 4 không được dùng để xuất PDF revision 5.

### 21.2. Signing oracle

Nếu Issuer cung cấp API `SignAny(key_id, payload)` cho mọi internal caller có mTLS, một workload ít quyền có thể tạo **chữ ký thật cho nội dung sai**. Sửa bằng **narrow job-based API**, issuer dựng content/key từ nguồn có thẩm quyền, IAM Sign grant hẹp và audit.

### 21.3. Không ký trước khi kiểm quyền

API trả `403` nhưng đã tạo outbox job hoặc gọi KMS Sign trước khi từ chối vẫn vi phạm invariant. Test phải xác minh **DB, queue, KMS, object storage và delayed effects**.

## 22. Case study: phát hành chứng chỉ đa tenant

### 22.1. Các thành phần

Có Student Portal, Course API, Completion Authority, Approval Service, Certificate Job Store, Broker, Certificate Issuer, KMS, private object storage, Notification Worker và external verifier.

```mermaid
flowchart TB
    U["Student / Portal"]
    API["Course API / user AuthN+AuthZ"]
    C["Completion Authority"]
    A["Approval workflow"]
    J[("Scoped approved job")]
    Q[("Outbox / broker")]
    I["Certificate Issuer / workload identity"]
    K["KMS Sign / restricted key"]
    F[("PDF + signed manifest")]
    V["External verifier"]
    T["Trusted public-key registry"]
    AUD[("Audit")]

    U --> API --> C --> A --> J --> Q --> I
    I -->|"Job/revision/tenant check"| K
    I --> F --> V
    T --> V
    I -.-> AUD
```

### 22.2. Những lỗi ở bản thiết kế ban đầu

- `completed=true`, `approved=true` đến từ JSON body hoặc queue header tự khai.
- Notification Worker có chung KMS Sign grant với Issuer.
- Issuer nhận `sign-any` với `key_id` và payload do caller gửi.
- HMAC webhook không bind tenant/audience/time; một secret chia mọi partner.
- CRC dùng để xác thực PDF, `.sha256` sửa được cùng file.
- Signed manifest không bind certificate revision.
- Verifier tự tin public key được PDF kèm theo.
- Worker không có replay/idempotency; old job được ký nhiều lần.
- Key đã bị thu hồi vẫn được chấp nhận vô điều kiện.
- KMS timeout khiến worker báo issued dù outcome chưa rõ.

### 22.3. Security objectives

> **OBJ-CERT-INT-A:** Signed manifest chỉ được chấp nhận khi trusted issuer key đúng purpose và digest/length khớp exact PDF bytes, tenant/certificate revision hợp lệ.

> **OBJ-CERT-INT-B:** Chỉ Issuer workload được dùng Sign key đúng purpose sau kiểm approved job, resource, tenant, state, expiry và revision.

> **OBJ-CERT-INT-C:** Replay, event trùng, job bị hủy hoặc hết hạn không tạo thêm issued certificate trái policy.

> **OBJ-CERT-INT-D:** Secrets/private keys/trust registry có owner, rotation, revocation, audit và quyền hẹp.

> **OBJ-CERT-INT-E:** Verification hoặc KMS/PDP lỗi không tạo insecure fallback hay kết quả committed giả.

### 22.4. Luồng phát hành được thiết kế lại

1. Authenticate user; xác minh course completion, quyền và tenant từ authoritative source.
2. Approval ràng buộc subject, course, immutable content revision, reviewer/SoD khi cần.
3. Job Store tạo approved job có scope, expiry, key purpose và idempotency ID.
4. Queue gửi **job reference**, không gửi user-provided `approved=true` làm authority.
5. Issuer xác thực workload, tải job và kiểm state, revision, cancel, expiry.
6. Dựng PDF và manifest có digest/size, tenant, cert ID/version và purpose.
7. KMS Sign đúng key dưới grants hạn chế; timeout cần reconcile theo protocol.
8. Lưu file/manifest theo object version; verifier lấy trusted public key, kiểm signature/digest và certificate status.
9. Audit actor, Issuer, job, key reference, decision, Sign result và output.

### 22.5. Bảng quyết định

| Kịch bản | Crypto | Business/trust | Outcome |
| --- | --- | --- | --- |
| Manifest đúng, trusted issuer, approved job đúng revision | PASS | ALLOW | Chấp nhận theo scope. |
| PDF bị thay sau ký | Digest FAIL | Không cho sử dụng | REJECT. |
| Signature với key do attacker tự kèm | Toán học PASS | Trust FAIL | REJECT. |
| HMAC đúng nhưng event ID đã xử lý | PASS | DUPLICATE | Không effect mới. |
| Signature đúng nhưng certificate revoked | PASS | DENY | Không coi chứng chỉ còn hợp lệ. |
| Notification Worker gọi KMS Sign | Workload TLS có thể PASS | IAM/job DENY | Không Sign. |
| KMS timeout sau request | Outcome chưa biết | Reconcile | Không báo issued giả hoặc ký lặp vô hạn. |

## 23. Ma trận 40 tình huống kiểm thử

Tất cả test chạy trong môi trường cô lập với **keys và dữ liệu giả**, không lấy production credentials. Với DENY/ERROR, phải kiểm cả side effect KMS/DB/outbox/object storage sau retry.

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| `INT-01` | CRC khớp bytes gốc | PASS. |
| `INT-02` | Đổi một bit, giữ CRC cũ | Phát hiện lỗi trong test vector. |
| `INT-03` | Attacker đổi payload và tính lại CRC | CRC có thể PASS, **không xác thực nguồn**. |
| `INT-04` | SHA-256 file khớp digest từ trusted manifest | PASS content match. |
| `INT-05` | File và `.sha256` untrusted cùng bị đổi | Không coi là trusted origin. |
| `INT-06` | PDF khác digest đã ký | REJECT artifact. |
| `INT-07` | HMAC đúng key/raw bytes/context | Crypto PASS, kiểm AuthZ tiếp. |
| `INT-08` | Body bị đổi nhưng tag cũ | MAC FAIL. |
| `INT-09` | Timestamp/event ID đổi ngoài tag | MAC FAIL nếu contract bind đầy đủ. |
| `INT-10` | Signature/MAC cho audience A đem tới B | REJECT cross-audience reuse. |
| `INT-11` | `tenant_id=A` bị đổi sang B | MAC FAIL hoặc policy DENY theo contract. |
| `INT-12` | Secret sai nhưng tag đúng format | REJECT. |
| `INT-13` | Duplicate/ambiguous signature headers | REJECT. |
| `INT-14` | Reformat raw JSON sau khi ký | Raw-byte verification FAIL. |
| `INT-15` | Canonical JSON đổi thứ tự keys | PASS nếu canonicalization contract đúng. |
| `INT-16` | Duplicate JSON keys hoặc number ambiguity | Strict parse/canonicalization xử lý an toàn. |
| `INT-17` | `kid` ngoài trusted registry | Không tự trust attacker key. |
| `INT-18` | `alg=none` hoặc thuật toán ngoài allowlist | REJECT. |
| `INT-19` | Ed25519 signature với trusted key/purpose | PASS crypto. |
| `INT-20` | Signature bị đổi một byte | REJECT. |
| `INT-21` | Public key tự khai và self-signed | REJECT issuer trust. |
| `INT-22` | Key đúng cryptography nhưng sai signing purpose | REJECT. |
| `INT-23` | Manifest ký đúng, file digest sai | REJECT. |
| `INT-24` | Signature đúng nhưng certificate revoked | Policy DENY. |
| `INT-25` | Valid HMAC, timestamp ngoài allowed window | REJECT stale event. |
| `INT-26` | Hai workers dùng cùng event ID đồng thời | Atomic dedupe không effect trái contract. |
| `INT-27` | Một event ID, hai payload khác nhau | Conflict/duplicate mismatch được phát hiện. |
| `INT-28` | Retired HMAC key được dùng ngoài overlap | REJECT theo policy. |
| `INT-29` | Signing key revoked/compromised | Trust lifecycle policy, không auto accept. |
| `INT-30` | Dev signing key dùng trong production | REJECT environment mismatch. |
| `INT-31` | Notification Worker thử KMS Sign | IAM DENY, không signature. |
| `INT-32` | Issuer nhận payload thiếu approved job | DENY signing oracle. |
| `INT-33` | Approval v4, artifact revision v5 | CONFLICT/DENY, không Sign. |
| `INT-34` | Job canceled/expired sau enqueue | Không issuance ngoài policy. |
| `INT-35` | KMS timeout/partial failure | Không success giả; reconcile/idempotent recovery. |
| `INT-36` | Key registry unavailable | Không fallback sang key tự khai. |
| `INT-37` | Broker mTLS PASS, job thiếu authority | Worker DENY. |
| `INT-38` | Log khi verify fail | Không log secret/private key/token/PII thừa. |
| `INT-39` | File chunk bị đổi, root/digest trusted | Phát hiện mismatch. |
| `INT-40` | Job hợp lệ end-to-end | Artifact, signature, quyền, audit và idempotency đúng. |

### 23.1. Assertion sau DENY

Không chỉ kiểm `verify()==false` hoặc HTTP `403`; đối chiếu DB state, object version, event/outbox, KMS Sign calls, signed URL và **effects muộn** từ queue. KMS timeout có thể cho kết quả mơ hồ: retry phải theo **idempotency/reconciliation contract**, không mặc định rằng timeout có nghĩa chắc chắn chưa ký.

### 23.2. Positive cases

HMAC đúng được xử lý, signature trusted được verify, artifact hợp lệ vẫn truy cập được theo quyền, rotation overlap không làm đứt toàn bộ dịch vụ. Always-deny không đáp ứng yêu cầu.

### 23.3. Oracle độc lập

Test expected outcomes lấy từ protocol/security specification được review, vector chuẩn hoặc reference implementation đủ độc lập; không cho chính hàm production `sign()` quyết định expected của mọi case.

## 24. Metrics và vận hành

| Chỉ số | Mục đích | Lưu ý |
| --- | --- | --- |
| CRC/checksum mismatch | Phát hiện corrupt | Không khẳng định tấn công. |
| Trusted manifest digest mismatch | Phát hiện artifact sai bản | Xác minh nguồn manifest. |
| HMAC verify failures | Sai key/body, attack hoặc drift | Phân biệt lỗi rollout/canonicalization. |
| Signature verify/trust denials | Wrong signature, issuer/purpose | Crypto FAIL khác business DENY. |
| Unknown `kid` attempts | Key probing/config lỗi | Không log raw attacker values vô hạn. |
| Replay/duplicate denials | Event retry/lặp | Đo actual effects, không chỉ số request. |
| Old key acceptance window | Kiểm rotation | Không để secret cũ sống mãi. |
| KMS Sign anomalies | Unexpected key/purpose/volume | Valid signature có thể do signer bị chiếm. |
| Cross-tenant/audience denials | Context/authorization boundaries | Review signed-field coverage. |
| p95/p99 verify latency | Chi phí CPU/key lookup | Không tối ưu bằng bỏ verify. |
| Unauthorized effects after reject | DB/KMS/queue/file integrity | Chỉ số quan trọng nhất với action nhạy cảm. |

Audit nên có event/job ID, verified issuer, key reference, signature purpose, action/resource/tenant được phép, policy decision và outcome. **Không log HMAC secret, private key, access tokens hoặc raw PII**. Verification failure có thể đến từ mạng, mismatch serialization hay attacker; không kết luận nguyên nhân thiếu bằng chứng.

## 25. Quy trình thiết kế trong 12 bước

1. **Phân loại tài sản:** file, event, webhook, signature của certificate hay backup; chọn mục tiêu integrity và adversary.
2. **Vẽ trust boundaries:** producer, proxy, broker, storage, worker, verifier, key registry, KMS.
3. **Chọn primitive:** checksum/CRC, trusted hash, HMAC, digital signature hay AEAD đúng threat model.
4. **Chọn thuật toán chuẩn:** thư viện được duy trì, allowlist key/algorithm; không invent crypto.
5. **Xác định signing bytes:** raw body hoặc canonical format; bind purpose, audience, action, tenant, resource, revision, expiry.
6. **Thiết lập trust anchor:** secret/public key registry với owner, issuer, scope, status và key policy.
7. **Bảo vệ khóa:** secret manager/KMS/HSM khi phù hợp, least-privilege signing API, tách dev/prod.
8. **Chống replay:** authenticated timestamp/event ID, atomic dedupe và job expiry.
9. **Kiểm business permission:** actor, workload, resource/tenant, state, approval/revision trước side effect.
10. **Định nghĩa fail secure:** wrong key/tag/digest, registry/KMS/PDP outage không tạo insecure fallback.
11. **Test end-to-end:** positive/negative/concurrency/replay/rotation và assertions KMS/DB/queue/file.
12. **Duy trì lifecycle:** metrics, audit, key rotation, incident response, review khi đổi schema/partner/tenant.

Không có một mẫu duy nhất phù hợp mọi giao thức; quyết định phải có **lý do, owner, trade-off và kiểm thử**.

## 26. Bài tập: bảo vệ webhook phát hành chứng chỉ

Một đối tác gửi `CourseCompleted` đến Completion Receiver; receiver tạo approved job cho Certificate Issuer. Bản cũ:

- `X-Signature` thực ra chứa CRC32.
- `tenant_id` và `approved=true` lấy từ client.
- HMAC chỉ tính trên `completed`, không bind body, action, audience hay timestamp.
- Một HMAC secret dùng chung dev/prod và mọi partners.
- Key lookup có thể fetch URL do `kid` caller điều khiển.
- JSON được parse rồi serialize lại khác producer.
- Không có replay guard hoặc job TTL.
- Notification Worker có KMS Sign grant giống Issuer.
- Issuer có `sign-any(key_id,payload)`.
- PDF và `.sha256` nằm cùng bucket có thể bị sửa.
- External verifier tin public key do PDF kèm.
- KMS timeout có thể dẫn tới reported SUCCESS giả.

### 26.1. Bài làm

1. Viết ít nhất bốn security objectives về nguồn, integrity, tenant, replay và quyền ký.
2. Chọn cơ chế CRC/hash/HMAC/signature đúng ở từng hop; giải thích vì sao CRC không xác thực.
3. Thiết kế HMAC signing input có protocol prefix, audience, event ID, timestamp, exact body; xác định duplicate-header policy.
4. Tách key per partner/environment/purpose, định nghĩa rotation/revocation.
5. Đổi `sign-any` thành approved-job interface và hạn KMS Sign permission.
6. Thiết kế signed PDF manifest với digest, length, tenant, certificate ID/revision và trusted key.
7. Viết mười negative tests, ba positive tests, hai replay/concurrency tests, một KMS failure test.
8. Kiểm DB/KMS/object storage/outbox sau DENY; nêu ít nhất năm metrics.

### 26.2. Đáp án định hướng

| Lỗi | Kiểm soát | Test tiêu biểu |
| --- | --- | --- |
| CRC giả authentication | HMAC với registered partner key | Recomputed CRC không được thực thi. |
| HMAC thiếu context | Exact raw bytes + purpose/audience/tenant | Đổi tenant làm tag FAIL. |
| Secret dùng chung | Phân keys theo role/env/partner | Partner A không impersonate B. |
| Key do URL caller chỉ | Trusted registry | Self-signed key không accepted. |
| JSON ambiguity | Raw-body verification/canonical format | Duplicate keys bị chặn. |
| Không replay guard | Timestamp + atomic dedupe + job state | Retry không phát hành lần hai. |
| Queue `approved=true` | Load authoritative job | Fake message không làm KMS Sign. |
| Sign-any và shared grant | Narrow signing API + role hẹp | Notification không ký được. |
| Untrusted `.sha256` | Trusted signed manifest | File giả không verify. |
| KMS outage | Fail securely và reconcile | Không SUCCESS giả. |

Một hàng test có thể có **expected_crypto=PASS** nhưng **expected_business_authz=DENY** nếu partner ký đúng message song không có quyền tạo certificate; đây là phân biệt quan trọng nhất.

## 27. Anti-pattern cần tránh

**1. “CRC là chữ ký.”** CRC không dùng secret nên attacker có thể tính lại.

**2. “SHA-256 tự chứng minh nguồn.”** Digest và data cùng bị thay có thể vẫn khớp; cần nguồn tham chiếu đáng tin.

**3. “HMAC cũng là chữ ký công khai.”** MAC dùng secret chung; verifier biết secret có thể tạo tag.

**4. “Signature valid nghĩa là approved.”** KMS Sign có thể ký nội dung không được phép nếu API quá rộng.

**5. “Chữ ký tự ngăn replay.”** Freshness/idempotency/state phải kiểm riêng.

**6. “Tenant nằm ngoài signed bytes cũng an toàn.”** Unsigned context có thể đổi target/action.

**7. “JSON serialize theo cách nào cũng được.”** Parser/canonicalization ambiguity có thể phá ràng buộc.

**8. “SHA256(secret+body) giống HMAC.”** Không invent keyed hash; dùng HMAC chuẩn.

**9. “Key đi kèm message tự đáng tin.”** Attacker có thể self-sign; cần trusted key binding.

**10. “`alg`/`kid` muốn gì cũng được.”** Restrict algorithm/key/purpose theo protocol.

**11. “Một key cho mọi service dễ hơn.”** Blast radius tăng và khó phân biệt nguồn.

**12. “Chữ ký bảo đảm không thể chối bỏ.”** Còn identity, thời gian, quy trình ký, custody, pháp lý.

**13. “TLS bảo vệ cả broker/archive.”** TLS là transport hop, không bảo vệ stored copies tự động.

**14. “Encryption thay authorization.”** AEAD không cấp quyền xem/ghi resource.

**15. “KMS đã giới hạn mọi thứ.”** Signing API vẫn cần approved job và server-selected key/content.

**16. “Key rotate nghĩa là xóa mọi key cũ.”** Key retired có thể còn verify lịch sử; compromised đòi chính sách khác.

**17. “`signed_at` tự khai là trusted time.”** Cần trusted timestamping/audit độc lập nếu cần bằng chứng lịch sử.

**18. “Đã trả 403 là không có signature.”** Side effects có thể xảy ra trước response hoặc qua worker muộn.

**19. “Một byte flip test là đủ.”** Còn key/purpose/audience/replay/canonicalization/TOCTOU/outage.

**20. “Crypto PASS nghĩa nội dung nghiệp vụ đúng.”** Valid bytes/key không chứng minh score, approval hoặc tenant hợp lệ.

## 28. Checklist review “Checksum, MAC và digital signature”

- [ ] Đã phân biệt corruption, adversarial tampering, origin trust, confidentiality, freshness, AuthZ và business invariants.
- [ ] Mỗi luồng có threat model và objective để chọn CRC/hash/MAC/signature/AEAD.
- [ ] CRC/checksum không được dùng làm bằng chứng nguồn phát hoặc approval.
- [ ] Unkeyed hash phải có trusted digest reference hoặc signed manifest khi chống attacker.
- [ ] Dùng thuật toán mật mã hiện đại theo baseline; không dùng MD5/SHA-1 cho collision-resistant design mới.
- [ ] HMAC dùng shared secret được quản lý, standard implementation và constant-time tag comparison.
- [ ] Không tùy tiện truncate MAC tags hay tự tạo MAC bằng nối key với hash.
- [ ] Phân biệt shared MAC key với signing private/public key và các giới hạn attribution.
- [ ] Exact signing bytes được xác định bằng raw body hoặc canonical format đã review.
- [ ] Duplicate JSON/header keys, Unicode, number, timestamp và serialization ambiguity được kiểm thử.
- [ ] Purpose/version, sender, audience, action, tenant, resource, revision, expiry và digest được bind khi có tác động bảo mật.
- [ ] Domain separation tránh nhầm một event approval với một command khác.
- [ ] Algorithm allowlist, key type, `kid` lookup và public key trust policy không do caller tự quyết.
- [ ] Trusted registry/CA/key control plane được bảo vệ, dev/test key không được trust ở prod.
- [ ] HMAC secrets/private keys không nằm trong source/image/log/queue và có owner/provisioning/rotation.
- [ ] Key separation theo partner/purpose/env/tenant phù hợp blast-radius requirements.
- [ ] Signing API chỉ thực thi approved job; KMS Sign grants hẹp theo workload và key.
- [ ] Authenticated timestamp, event ID/nonce, expiry và atomic idempotency chống replay.
- [ ] Signature/MAC không thay business authorization, state, approval và content revision guards.
- [ ] TLS/mTLS chỉ bảo vệ hop; stored event/file/backup có integrity, access và retention policies.
- [ ] AEAD nonce/key/AAD đúng protocol; AEAD tag không bị nhầm với publicly verifiable signature.
- [ ] Signed artifact manifest bind exact file digest/length, issuer, tenant, resource ID và revision.
- [ ] Verifier kiểm trusted key/purpose/status, signature, digest và business validity.
- [ ] Active/retired/compromised key lifecycle, historical verification và incident response được định nghĩa.
- [ ] Fail securely khi key lookup, KMS, PDP, MAC/signature/digest verification lỗi; không insecure fallback.
- [ ] Worker, outbox, broker, DLQ/replay và storage không tạo side effect trái quyền sau DENY.
- [ ] Test positive/negative/replay/concurrency/rotation/canonicalization với fixtures và independent oracle.
- [ ] Assertions bao gồm KMS Sign, DB, event, file, cache và audit, cả delayed effects.
- [ ] Logs/metrics không ghi secret/private key/token/PII thừa, có trust/verification outcome.
- [ ] Thay schema, partner, key/purpose hoặc algorithm phải cập nhật protocol/security review và regression tests.

**Kết luận:** **Checksum, MAC và digital signature có phạm vi bảo vệ khác nhau**. Checksum phát hiện hỏng dữ liệu nhưng không chống sửa có chủ ý; cryptographic hash cần digest được tin; MAC xác thực thông điệp dựa trên shared secret; chữ ký số cho phép xác minh độc lập bằng trusted public key. Bảo mật thực tế phải **ký đúng bytes và context, bảo vệ khóa, chống replay, quản lý key lifecycle và kiểm business authorization trước side effect**. Bằng chứng cuối cùng không chỉ là `verify() == true`, mà là hệ thống bảo vệ **đúng dữ liệu, đúng nguồn, đúng mục đích, đúng thời điểm và đúng quyền** trên mọi đường xử lý.
