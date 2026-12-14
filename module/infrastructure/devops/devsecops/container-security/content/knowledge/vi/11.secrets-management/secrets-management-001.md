# Phân loại mật khẩu, token, khóa và chứng thư

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chương:** Quản lý bí mật  
> **Bài học:** Nhận diện và phân loại vật liệu xác thực, mật mã trong quá trình build, phát hành image và chạy container/Kubernetes để cấp phát đúng quyền, giữ bí mật, xoay vòng và ứng phó khi bị lộ.

## 1. Tại sao phải phân loại trước khi quản lý?

Trong một pipeline DevSecOps, cùng xuất hiện `DB_PASSWORD`, token của registry, `id_ed25519`, `server.crt`, `server.key`, JWT của CI, chứng thư CA và file `.docker/config.json`. Nếu coi tất cả chỉ là “chuỗi cấu hình”, nhóm phát triển dễ đưa private key vào image, cấp token push cho pull request chưa tin cậy, hoặc xử lý certificate công khai như thể nó là mật khẩu. Ngược lại, nếu coi mọi chuỗi có tên `key` đều là secret, việc phân quyền, lưu trữ và quản lý sự cố sẽ kém hiệu quả.

Trong module **DEVSECOPS_CONTAINER_SECURITY**, việc thiết kế image, quét lỗ hổng, SBOM, bảo vệ registry, giới hạn đặc quyền Linux, chính sách Kubernetes và giám sát runtime đều dựa trên một câu hỏi nền tảng: **vật liệu nào trao quyền cho ai, trên tài nguyên nào và trong bao lâu?**

Sau bài này, người học sẽ:

1. Nhận diện **mật khẩu**, **token**, **khóa đối xứng**, **khóa riêng/công khai** và **chứng thư số**.
2. Phân biệt **secret** với dữ liệu công khai nhưng cần bảo vệ tính toàn vẹn.
3. Đánh giá tác động theo quyền, phạm vi, thời hạn, môi trường, khả năng thu hồi.
4. Áp dụng phân loại vào CI/CD, Docker/BuildKit, container registry và Kubernetes.
5. Tạo keypair/chứng thư trong lab, kiểm chứng an toàn và lập bảng kiểm kê credential.

### 1.1. Thuật ngữ nền tảng

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Secret** | Vật liệu cần giữ kín vì người có nó có thể xác thực, ký, giải mã hoặc thực hiện hành động được trao quyền | Password, access token dạng bearer, private key, AES key |
| **Credential** | Bằng chứng/vật liệu dùng để chứng minh danh tính hoặc quyền | Password, access token, private key kết hợp certificate |
| **Identifier** | Định danh, thường không đủ xác thực độc lập | Username, client ID, key ID, ServiceAccount name |
| **Verifier** | Dữ liệu để kiểm tra thông tin xác thực/chữ ký | Password hash có salt, public key, certificate chain |
| **Trust anchor** | Điểm neo được tin tưởng khi kiểm tra chữ ký hoặc chuỗi chứng thư | Root CA certificate hoặc public key được ghim |

**Chú ý:** “Không phải secret” không đồng nghĩa “có thể sửa tùy ý” hay “không có thông tin nhạy cảm”. Ví dụ root CA certificate thường được công khai, nhưng kẻ tấn công thay thế trust anchor có thể làm hệ thống tin một danh tính giả. Password hash không phải mật khẩu rõ, song dữ liệu hash bị đánh cắp có thể bị tấn công dò đoán ngoại tuyến.

### 1.2. Cây quyết định phân loại ban đầu

```mermaid
flowchart TD
    A["Vật liệu nhận diện trong CI, image, Pod"] --> B{"Ai có nó có thể đăng nhập, ký, giải mã hoặc lấy quyền?"}
    B -- "Có" --> C["Secret hoặc credential nhạy cảm"]
    B -- "Không" --> D{"Dùng để xác minh danh tính/chữ ký hoặc xây chuỗi tin cậy?"}
    D -- "Có" --> E["Public material / verifier\nưu tiên bảo vệ tính toàn vẹn"]
    D -- "Không" --> F["Định danh hoặc cấu hình\nxét thêm quyền riêng tư và nội bộ"]
    C --> G["Đánh giá quyền, phạm vi, TTL, nơi lưu, cách thu hồi"]
    E --> H["Đánh giá nguồn phát hành, chữ ký, trust store, thay đổi"]
```

## 2. Bảng so sánh nhanh bốn nhóm chính

| Loại | Bản chất | Bí mật nằm ở đâu? | Cách dùng trong container/CI | Nguy cơ điển hình |
|---|---|---|---|---|
| **Mật khẩu** | Chuỗi bí mật dùng xác thực tài khoản | Giá trị mật khẩu, passphrase | DB connection, registry account cũ, keystore | Dùng chung/lâu dài, hardcode, rò rỉ log |
| **Token** | Vật mang quyền/khẳng định danh tính do issuer cấp | Token bearer, refresh token, PAT, API key tùy cơ chế | CI identity, gọi API, kéo/đẩy image, Kubernetes API | Lộ token còn hiệu lực, scope quá rộng, thiếu audience |
| **Khóa mật mã** | Vật liệu dùng mã hóa, MAC, ký, giải mã hoặc chứng minh sở hữu | Symmetric key, asymmetric **private key** | TLS, SSH, ký image, KMS, encryption at rest | Sao chép private key, tái dùng khác mục đích, khóa CA lộ |
| **Chứng thư số** | Gắn danh tính với **public key** bằng chữ ký nhà phát hành | Chứng thư thông thường **không chứa private key** | Ingress TLS, mTLS, CA trust, xác minh signer | Hết hạn, sai SAN/issuer, trust store bị sửa; nhầm cert với key |

Hai vật liệu cùng đuôi `.pem` có thể có mức độ nhạy cảm hoàn toàn khác. Một `.p12`/`.pfx` có thể gộp chứng thư và private key, vì vậy phải xét **nội dung toàn bộ file**.

## 3. Mật khẩu: credential dựa trên một bí mật được biết trước

### 3.1. Các dạng thường gặp

- **Mật khẩu người dùng:** đăng nhập hệ thống CI, quản trị registry, giao diện quản lý.
- **Mật khẩu dịch vụ:** ứng dụng truy cập PostgreSQL, Redis, broker hoặc API legacy.
- **Passphrase cho private key/keystore:** mật khẩu dùng bảo vệ private key đã mã hóa hoặc bundle `.p12`.
- **Password trong cấu hình container:** giá trị thường nằm trong `.env`, manifest, Helm values, file cấu hình.

Mật khẩu thường có thể tồn tại lâu, được dùng nhiều lần, không có audience hay scope tự thân. Quyền thực tế phụ thuộc tài khoản và phía hệ thống xác thực. Với hệ thống hỗ trợ workload identity hoặc token ngắn hạn, nên hạn chế sự phụ thuộc vào mật khẩu dùng chung.

### 3.2. Mật khẩu rõ khác password hash

| Dữ liệu | Phân loại | Quy tắc xử lý |
|---|---|---|
| `DB_PASSWORD=demo-not-real` | Mật khẩu rõ; **secret** nếu là giá trị thật | Cấp từ secret manager tại runtime, không commit/đưa image/log |
| `$argon2id$...` cùng salt | Verifier của mật khẩu, **dữ liệu nhạy cảm** | Phân quyền DB; dùng thuật toán password hashing chuyên dụng |
| Salt ngẫu nhiên của password hash | Không cần giữ bí mật | Có thể lưu cùng hash; phải riêng/ngẫu nhiên phù hợp |
| SHA-256 không salt của password | Hash nhưng không phải lưu trữ password an toàn | Dùng Argon2id/bcrypt/scrypt với tham số phù hợp |
| Mật khẩu bảo vệ PKCS#12 | **Secret** | Bảo vệ riêng khỏi file keystore, có quy trình đổi |

Không lưu mật khẩu người dùng bằng mã hóa có thể giải mã khi chỉ cần kiểm tra đăng nhập; sử dụng password hashing an toàn. Ngược lại, mật khẩu DB mà ứng dụng phải gửi đến máy chủ không thể thay bằng hash của mật khẩu đó một cách tùy ý: phải dùng cơ chế quản lý secret hoặc thay phương thức xác thực.

### 3.3. Lỗi thường gặp khi đóng gói image

```dockerfile
# SAI: bí mật có thể lộ qua metadata, lịch sử, artifact hoặc quá trình build.
FROM alpine:3.24
ENV DB_PASSWORD=production-password-placeholder
CMD ["sh", "-c", "echo 'app starts'"]
```

Trong thực tế, giá trị thật không nên được truyền vào `ENV` trong Dockerfile, `ARG` hoặc `COPY` file bí mật vào layer. Image nên chỉ chứa mã, thư viện và cấu hình không nhạy cảm; password dùng để truy cập DB phải được cấp khi workload chạy với quyền tối thiểu.

## 4. Token: bearer, access, refresh, ID và API key

### 4.1. Không phải mọi token giống nhau

| Loại | Mục đích | Tình huống thường gặp | Kiểm soát |
|---|---|---|---|
| **Access token** | Cho phép truy cập resource/API trong phạm vi được cấp | CI gọi registry, ứng dụng gọi API | Scope/audience phù hợp, hạn ngắn, thu hồi, tránh log |
| **Refresh token** | Dùng xin access token mới | Phiên người dùng hoặc client hỗ trợ OAuth | Bảo vệ chặt hơn, rotation, phát hiện tái sử dụng nếu hỗ trợ |
| **OIDC ID token** | Thông tin/khẳng định danh tính cho client | Đăng nhập OIDC; federation job | Xác minh `iss`, `aud`, nonce theo flow; không tự coi là API access token |
| **Personal access token (PAT)** | Truy cập Git/API thay tài khoản người dùng | Automation cũ | Fine-grained scope, TTL, service identity riêng |
| **API key** | Nhận diện/cho phép ứng dụng truy cập dịch vụ | Dịch vụ SaaS, registry API | Thường giống secret tĩnh; rotate, giới hạn quyền và quota |
| **CI OIDC token** | Chứng minh workload/job với identity broker | Cấp credential cloud/registry ngắn hạn | Trust policy theo repo/branch/environment/job/audience |
| **Kubernetes ServiceAccount token** | Xác thực với Kubernetes API | Pod controller, operator | RBAC tối thiểu, projected token giới hạn hạn/audience |
| **Registry pull/push token** | Kéo/đẩy image | CI/CD, Kubernetes image pull | Tách read/pull với write/push; job PR không có push |

**Bearer token**: ai sở hữu token hợp lệ thường có thể sử dụng quyền gắn với nó. Một số token được ràng buộc với khóa của client/sender, khi đó cần chứng minh sở hữu khóa nữa. Khi chưa chắc cơ chế, hãy **xem token là secret**.

### 4.2. JWT không có nghĩa là bí mật đã được mã hóa

JWT có thể có dạng `header.payload.signature`. Với JWT được ký (JWS), hai phần đầu là dữ liệu **Base64URL encoded, không phải encrypted**. Bên sở hữu token thường có thể đọc claims. Đừng đưa mật khẩu, private key hay thông tin bí mật vào JWT payload.

Ví dụ **dữ liệu claim giả lập**, không phải token hoạt động:

```json
{
  "iss": "https://issuer.example.invalid",
  "aud": "container-registry",
  "sub": "ci-release-job",
  "scope": "registry:pull",
  "exp": 1893456000
}
```

Ứng dụng xác minh cần kiểm tra chữ ký và thuật toán được phép, issuer, audience, thời gian `exp/nbf` và chính sách sử dụng; **giải mã payload không thay cho xác minh chữ ký**. JWT mã hóa (JWE) là một cơ chế khác. Không suy ra token được giữ bí mật chỉ vì có dấu chấm hoặc chuỗi ngẫu nhiên dài.

### 4.3. Phân loại theo quyền quan trọng hơn theo định dạng

- Token A: chỉ kéo một image, hợp lệ 10 phút, dùng trong CI test.
- Token B: có quyền push/xóa mọi image của registry production, tồn tại 90 ngày.

Cả hai có thể được đặt tên `REGISTRY_TOKEN` nhưng Token B có tác động lớn hơn. Mỗi token nên ghi rõ issuer, principal, audience, resource, scope/role, TTL, môi trường, nơi lưu và quy trình thu hồi. **Token ngắn hạn vẫn nguy hiểm nếu quyền quá rộng.**

### 4.4. Quy tắc cấp token trong pipeline

1. Pull request từ fork hoặc mã chưa tin cậy: chạy test không có secret production, token chỉ đọc nếu thực sự cần.
2. Job phát hành: chỉ chạy sau kiểm duyệt từ nhánh/tag bảo vệ; dùng danh tính riêng và credential ngắn hạn.
3. Registry: token pull cho quá trình tải image, token push cho bước xuất bản, không cấp cả hai mặc định.
4. CI federation/OIDC: hạn chế trust policy theo nguồn job, environment và audience; không để mã từ PR tự khẳng định nó là job production.
5. Kết thúc job: credential tạm thời phải hết hiệu lực/được thu hồi theo thiết kế; tránh giữ trong cache/log của runner.

## 5. Khóa mật mã: đối xứng, private key và public key

### 5.1. Khóa đối xứng

Khóa đối xứng được hai phía có quyền sử dụng cho mã hóa/giải mã hoặc tạo/xác minh MAC, tùy thuật toán. Ví dụ: khóa AES dùng mã hóa dữ liệu, khóa HMAC dùng xác minh tính toàn vẹn, secret dùng ký JWT bằng `HS256`. **Đây là vật liệu bí mật.**

Nếu cùng khóa dùng cho nhiều dịch vụ, việc lộ ở một nơi có thể ảnh hưởng những nơi còn lại. Cần tách theo mục đích, ứng dụng, môi trường, phiên bản khóa và chính sách quyền. KMS/HSM có thể giảm việc xuất khóa thô ra tiến trình, nhất là với khóa có ảnh hưởng lớn.

### 5.2. Cặp khóa bất đối xứng

- **Private key (khóa riêng):** phải giữ kín; dùng ký, giải mã hoặc chứng minh sở hữu theo giao thức.
- **Public key (khóa công khai):** được phân phối để xác minh chữ ký, mã hóa hoặc thực hiện giao thức phù hợp.
- **Fingerprint:** giá trị đại diện rút gọn cho khóa/chứng thư; thường công khai nhưng phải xác minh từ kênh tin cậy.

| Trường hợp | Secret | Dữ liệu thường công khai | Tác động nếu secret lộ |
|---|---|---|---|
| SSH vào runner/quản trị hệ thống | SSH private key | SSH public key | Có thể giả danh principal SSH nếu không bị chặn bởi kiểm soát khác |
| TLS ingress/mTLS | TLS private key của endpoint | Leaf certificate, public key, CA chain | Có thể giả mạo danh tính trong điều kiện giao thức/tin cậy nhất định |
| Ký image/attestation | Signing private key hoặc quyền ký trong KMS | Verification public key/cert | Ký artifact độc hại dưới danh tính được tin |
| Cấp chứng thư nội bộ | CA private signing key | CA certificate | Cấp certificate giả được hệ thống tin cậy |
| Giải mã dữ liệu | Private decryption key | Public encryption key | Giải mã dữ liệu được bảo vệ bởi cặp khóa, tùy thiết kế |

Private key của CA, hệ thống phát hành và khóa giải mã dữ liệu diện rộng thường phải xem là **vật liệu tối quan trọng**. Không dùng chung một keypair cho SSH, TLS và ký image chỉ để giảm số lượng secret.

### 5.3. File PEM: nhìn header, không nhìn tên file

| Header/định dạng | Nội dung | Cách phân loại |
|---|---|---|
| `-----BEGIN PRIVATE KEY-----` | Private key PKCS#8 | **Secret** |
| `-----BEGIN ENCRYPTED PRIVATE KEY-----` | Private key được mã hóa | **Secret**; còn phụ thuộc passphrase |
| `-----BEGIN RSA PRIVATE KEY-----` | Private key RSA định dạng truyền thống | **Secret** |
| `-----BEGIN OPENSSH PRIVATE KEY-----` | Private key SSH | **Secret** |
| `-----BEGIN PUBLIC KEY-----` | Public key | Công khai, bảo vệ tính toàn vẹn |
| `-----BEGIN CERTIFICATE-----` | X.509 certificate | Thường công khai, bảo vệ tính toàn vẹn và metadata |
| `-----BEGIN CERTIFICATE REQUEST-----` | CSR chứa public key và thông tin xin cấp cert | Thường không phải secret, cần xét metadata |
| `.p12` / `.pfx` | Có thể chứa cert, private key và chain | Coi là **secret nếu có private key** |

Tệp `.pem` có thể chứa **nhiều block** nên phải xem nội dung toàn file. Key đã mã hóa bằng passphrase vẫn là secret; không thể commit Git an toàn chỉ vì header là `ENCRYPTED PRIVATE KEY`.

## 6. Chứng thư số: bằng chứng danh tính gắn với public key

### 6.1. Chứng thư X.509 gồm những gì?

Chứng thư TLS thông thường chứa public key, subject, SAN (Subject Alternative Name), issuer, serial number, hiệu lực, key usage/extended key usage và chữ ký tổ chức phát hành. **Nó không chứa private key tương ứng** trong cấu trúc certificate thông thường.

Khi xác minh HTTPS/TLS, client cần kiểm tra danh tính DNS/IP trong SAN, thời hạn, chuỗi chứng thư dẫn về CA được tin, mục đích sử dụng và chính sách chữ ký/thu hồi khi áp dụng. Việc nhìn thấy header certificate không đủ để tin endpoint.

### 6.2. Các thành phần trong PKI

| Thành phần | Có phải secret? | Yêu cầu vận hành |
|---|---|---|
| Leaf/server certificate | Thường không | Kiểm tra SAN, issuer, hạn, chain; gia hạn |
| Intermediate CA certificate | Thường không | Phân phối chain đúng và kiểm soát nguồn |
| Root CA certificate | Thường không | Chống sửa trust store, quản lý phân phối trust anchor |
| Root/intermediate CA **private key** | **Có, cực kỳ quan trọng** | HSM/KMS theo chính sách, phân tách quyền và audit |
| TLS server private key | **Có** | Giới hạn quyền đọc, không đưa vào image/repository |
| CSR | Thường không | Metadata cần bảo vệ nếu nhạy cảm; không gửi private key |
| Bundle PKCS#12 có private key | **Có** | Bảo vệ file và passphrase mở khóa |

Certificate có thể tiết lộ metadata như DNS nội bộ/hostname. Chứng thư hết hạn **không đồng nghĩa** khóa riêng bị lộ; đây là hai sự cố khác nhau và cần cách xử lý khác nhau.

### 6.3. Kubernetes TLS Secret có cả public và private material

```yaml
# Chỉ minh họa cấu trúc; không dùng để áp dụng vì dữ liệu đã biên tập.
apiVersion: v1
kind: Secret
metadata:
  name: web-tls
type: kubernetes.io/tls
data:
  tls.crt: "<base64-certificate-redacted>"
  tls.key: "<base64-private-key-redacted>"
```

- `tls.crt` chứa certificate/chain, thông thường có thể chia sẻ công khai.
- `tls.key` chứa **private key**, tuyệt đối không xem là công khai.
- Trong Kubernetes Secret, trường `data` được **Base64 encode, không được mã hóa để giữ bí mật**. Người có quyền đọc đối tượng có thể giải mã.
- Kiểm soát cần có: RBAC hẹp, Secret encryption at rest nếu được cấu hình, bảo vệ etcd, hạn chế Pod/ServiceAccount có thể đọc, audit và rotation.
- Workload client thường chỉ cần **CA certificate đáng tin** để kiểm chứng server, không cần private key của server.

## 7. Phân loại theo mức rủi ro và bối cảnh sử dụng

### 7.1. Hai trục bắt buộc

**Trục A: bản chất vật liệu.** Mật khẩu, password verifier, bearer token, refresh token, symmetric key, private key, public key, certificate, identifier.

**Trục B: tác động.** Quyền có thể thực thi, phạm vi tài nguyên, môi trường production/test, thời hạn, đường cấp phát, khả năng thu hồi, số lượng hệ thống bị ảnh hưởng nếu lộ.

Một bộ nhãn tham khảo (nhóm tự điều chỉnh cho chính sách của tổ chức):

| Mức | Ví dụ | Hành động |
|---|---|---|
| **P0 — Công khai** | Public key, public certificate, tài liệu chung | Xác minh nguồn và toàn vẹn; kiểm soát thay đổi |
| **P1 — Nội bộ** | Client ID, hostname nội bộ, certificate tiết lộ topology | Chia sẻ có kiểm soát, tránh lộ metadata không cần thiết |
| **P2 — Bí mật phạm vi hẹp** | Token read-only TTL ngắn cho dev, mật khẩu dịch vụ thử nghiệm | Secret manager, không Git/image/log, rotation |
| **P3 — Bí mật ảnh hưởng cao** | Token push production, mật khẩu DB production, SSH key quản trị, khóa ký image/CA | KMS/HSM khi phù hợp, cấp quyền ngắn hạn, chia tách vai trò, audit và quy trình ứng cứu |

**P0–P3 chỉ là mô hình trong bài**, không phải chuẩn phân loại chung. Token `cluster-admin` chỉ sống 2 phút vẫn là vật liệu nguy hiểm. Certificate CA bị sửa trái phép là sự cố toàn vẹn nghiêm trọng dù không có secret bị lộ.

### 7.2. Trường dữ liệu cần có trong sổ kiểm kê

| Trường | Giá trị minh họa |
|---|---|
| Tên logic | `registry-release-push-token` |
| Loại và mức | Bearer access token, P3 |
| Chủ sở hữu | Nhóm quản trị CI/CD |
| Identity sử dụng | Job release theo protected branch |
| Tài nguyên và hành động | Push đúng một repository production |
| Issuer/audience/scope | IdP nội bộ → registry, write đúng repository |
| TTL và rotation | Cấp theo job, tự hết hạn |
| Nơi lưu và vận chuyển | Không ghi ổ lâu dài, cấp qua identity của runner |
| Revocation | Chặn trust policy, vô hiệu hóa phiên/principal |
| Dấu vết có thể lộ | Docker login, CI logs, artifact, env dump |
| Audit | Chủ trách nhiệm, ngày rà soát, dấu hiệu sử dụng trái phép |

**Không ghi giá trị secret thật vào sổ kiểm kê.** Chỉ lưu reference/path/ID trong hệ quản lý bí mật, metadata và owner.

## 8. Secret xuất hiện ở đâu trong chuỗi cung ứng container?

### 8.1. Điểm xuất hiện và nguy cơ

| Thành phần | Dữ liệu có thể gặp | Rủi ro cần đánh giá |
|---|---|---|
| Git source | `.env`, `id_rsa`, `.npmrc`, `settings.xml` | Secret có trong lịch sử commit dù đã thêm `.gitignore` |
| Dockerfile/image | `ENV DB_PASSWORD`, `ARG TOKEN`, `COPY server.key` | Layer, config, history, cache và logs có thể lưu dấu |
| BuildKit secret mount | Token tải dependency trong `RUN` | Không cố tình lưu vào layer, nhưng lệnh `RUN` độc hại có thể đọc/lộ token |
| CI runner | PAT, job token, OIDC token, cloud creds | Job PR và release chung quyền/runner có thể làm lộ credential |
| Registry | `~/.docker/config.json`, pull/push credential | Có thể chứa auth Base64 hoặc cấu hình credential helper |
| Kubernetes Secret | `Opaque`, `kubernetes.io/tls`, `dockerconfigjson` | RBAC, etcd, Pod secret mount, cách phân phối |
| ServiceAccount token | Token API được projected vào Pod | Pod không cần API vẫn nhận token nếu automount không tắt |
| Runtime secret store | Credential DB, TLS key, signing key | Identity cấp quyền, quyền mount, cập nhật và thu hồi |
| Log/debug/trace | HTTP Authorization, env dump, lỗi kết nối | Rò token trong hệ thống giám sát và báo cáo sự cố |

### 8.2. Các Kubernetes Secret type

| `type` | Trường thường gặp | Phân loại |
|---|---|---|
| `Opaque` | Key tùy ứng dụng | Xem ý nghĩa từng trường, không đủ thông tin từ type |
| `kubernetes.io/basic-auth` | `username`, `password` | Username thường là định danh; password là secret |
| `kubernetes.io/ssh-auth` | `ssh-privatekey` | Private key là secret |
| `kubernetes.io/tls` | `tls.crt`, `tls.key` | Public certificate + private key |
| `kubernetes.io/dockerconfigjson` | `.dockerconfigjson` | Thường chứa auth/token registry, phải bảo vệ |
| `kubernetes.io/service-account-token` | Token kiểu legacy | Ưu tiên projected bound token có hạn và audience cho workload mới |

Kubernetes Secret là kiểu đối tượng lưu dữ liệu; **không đồng nghĩa mọi giá trị trong đó đều secret** hoặc mặc nhiên đã mã hóa at rest. Người có quyền `get/list/watch` Secrets rộng có thể lấy nhiều credential.

Nếu Pod không cần Kubernetes API, đặt `automountServiceAccountToken: false`; nếu cần, gắn với ServiceAccount có RBAC tối thiểu và token projected phù hợp.

### 8.3. Build time khác runtime

Ví dụ trong **build tin cậy** sử dụng BuildKit secret mount để tải package riêng:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --ignore-scripts
COPY . .
CMD ["node", "server.js"]
```

Lệnh minh họa, chỉ dùng `.npmrc` giả lập trong lab hoặc file được cấp an toàn:

```bash
docker buildx build \
  --secret id=npmrc,src=./.npmrc \
  -t local/example-app:dev .
```

- Secret mount giúp tránh lưu trực tiếp secret vào layer như `COPY`/`ENV`. Tuy nhiên, **bất kỳ script/lệnh `RUN` nào được cấp secret đều có thể đọc nó**. Không cấp credential cho Dockerfile hoặc dependency chưa tin cậy.
- Job PR và job release phải tách ranh giới; secret ký/push production chỉ được cấp ở bước phát hành được bảo vệ.
- Password kết nối DB của ứng dụng là **runtime secret**; không cần để hoàn thành build image.
- Production nên theo dõi cập nhật base image, ghim digest khi phù hợp và kiểm soát nguồn package.

### 8.4. Cách cấp secret cho workload

| Cách | Lợi ích | Giới hạn |
|---|---|---|
| Environment variable runtime | Ứng dụng dễ đọc | Có thể lộ qua debug, trace, process dump; process không tự cập nhật biến khi credential đổi |
| Secret volume/file | Quyền file rõ ràng, dễ tích hợp TLS key | Ứng dụng phải reload; Kubernetes mount qua `subPath` không nhận cập nhật như projected Secret volume thường |
| External Secrets/CSI | Đồng bộ từ secret store với quyền workload | Phải đánh giá identity, CSI driver, khả năng hoạt động khi backend lỗi |
| Ứng dụng lấy trực tiếp từ Vault/KMS | Audit, lease/TTL, có thể không xuất khóa gốc | Cần giải quyết bootstrap identity, cache, retry và revoke |

Không sử dụng một phương thức duy nhất cho tất cả vật liệu: CA certificate công khai, signing private key và access token có rủi ro và cơ chế vận hành khác nhau.

## 9. Vòng đời, rotation và phản ứng khi bí mật bị lộ

```mermaid
flowchart LR
  A["Kiểm kê và phân loại"] --> B["Phát hành"]
  B --> C["Cấp đúng quyền"]
  C --> D["Sử dụng"]
  D --> E["Giám sát hạn, hành vi, quyền"]
  E --> F["Rotate / renew"]
  F --> C
  E --> G["Revoke / vô hiệu hóa"]
  G --> H["Xác minh kết thúc quyền, xử lý dấu vết"]
```

| Vật liệu | Khi hết hạn hoặc cần đổi | Khi nghi bị lộ |
|---|---|---|
| Mật khẩu dịch vụ | Đổi ở hệ quản trị, cập nhật ứng dụng | Reset, vô hiệu phiên, rà lộ log/backup |
| Access token | Cấp token mới với TTL/scope hẹp | Revoke nếu issuer hỗ trợ, chặn principal, kiểm tra hành động |
| Refresh token/PAT | Rotate theo chính sách; phát hiện reuse nếu có | Thu hồi phiên/token liên quan, rà access token đã cấp |
| TLS private key | Tạo keypair mới, cấp certificate mới | Giả định keypair cũ bị mất tin cậy; xử lý revoke theo PKI |
| Certificate hết hạn | Renew, kiểm tra SAN/chain và reload | Hết hạn không mặc nhiên nghĩa là private key bị lộ |
| CA private signing key | Theo kế hoạch chuyển CA/trust an toàn | Sự cố tin cậy diện rộng; ngừng phát hành, thay CA, đánh giá mọi certificate liên quan |
| Signing key image | Rotate key/KMS và cập nhật verifier | Ngừng tin chữ ký bị ảnh hưởng, đánh giá artifact, tái phát hành |
| Root CA certificate bị thay lén | Khôi phục trust store từ nguồn chuẩn | Điều tra sự cố toàn vẹn, không chỉ sự cố giữ bí mật |

### 9.1. Quy trình khi phát hiện secret trong Git hoặc log

1. **Phân loại:** là secret thật hay certificate công khai? Còn hiệu lực, quyền gì, ảnh hưởng môi trường nào?
2. **Vô hiệu hóa quyền:** revoke/rotate tại issuer, registry, DB hoặc KMS, không chỉ xóa file khỏi repo.
3. **Khắc phục đường rò:** sửa Dockerfile, workflow, logging, cache, quyền runner; tìm lịch sử commit, image và artifact liên quan.
4. **Đánh giá dấu vết:** rà hoạt động không hợp lệ theo thời gian, danh tính và phạm vi quyền.
5. **Cấp phát lại:** dùng secret manager/workload identity, kiểm thử rotation và bổ sung kiểm soát phòng ngừa.

Tránh gửi secret thật qua chat, ticket, bài lab hoặc công cụ scan không được phê duyệt. Sử dụng giá trị giả và metadata không bí mật để minh họa.

## 10. Thực hành A — Phân loại bằng 12 thẻ tình huống

**Mục tiêu:** từ dữ liệu mô phỏng, ghi **loại → có phải secret → quyền/tác động → biện pháp**. Không có credential hoạt động nào được cung cấp.

| Mã | Tình huống |
|---|---|
| A1 | `DB_PASSWORD` của ứng dụng production |
| A2 | Token registry chỉ pull một repo, còn 10 phút |
| A3 | Token registry được quyền push/xóa toàn bộ repo, còn 90 ngày |
| A4 | Block `-----BEGIN CERTIFICATE-----` cho DNS public |
| A5 | Block `-----BEGIN ENCRYPTED PRIVATE KEY-----` |
| A6 | Dòng `ssh-ed25519 AAAA... demo@host` trong `authorized_keys` |
| A7 | File `identity.p12` chứa cert và private key |
| A8 | JWT bearer còn 2 phút, có `scope=admin` của deployment API |
| A9 | Hash Argon2id và salt trong bảng user |
| A10 | Root CA certificate trong trust store |
| A11 | Cloud access key ID không đi kèm secret access key |
| A12 | ServiceAccount token tự mount vào Pod chỉ chạy batch offline |

### Đáp án mẫu

| Mã | Phân loại và lý do | Kiểm soát ưu tiên |
|---|---|---|
| A1 | Password rõ; secret ảnh hưởng cao | Cấp tại runtime từ vault, quyền DB tối thiểu, rotate |
| A2 | Bearer access token; vẫn là secret dù TTL ngắn | Scope pull, audience, TTL, tránh log |
| A3 | Bearer token có quyền ảnh hưởng lớn | Không cấp PR, thu hẹp quyền, ưu tiên token tạm, audit |
| A4 | Public certificate, không có private key | Kiểm tra CA/SAN/hạn/nguồn |
| A5 | Private key mã hóa; vẫn là secret | Không commit, bảo vệ passphrase và file |
| A6 | SSH public key; thông thường không secret | Kiểm soát ai có quyền thay `authorized_keys` |
| A7 | Keystore chứa private key; secret | Bảo vệ file và passphrase, owner và rotation |
| A8 | Access token đặc quyền cao dù ngắn hạn | Scope/audience tối thiểu, hạn quyền phát hành |
| A9 | Verifier nhạy cảm, có thể bị dò ngoại tuyến | Bảo vệ DB và dùng password hashing an toàn |
| A10 | Public trust anchor; toàn vẹn rất quan trọng | Chống thay trust store, kiểm chứng nguồn |
| A11 | Identifier; thường không tự xác thực được | Không coi như private credential, vẫn xét metadata |
| A12 | Credential không cần thiết với workload offline | `automountServiceAccountToken: false`, RBAC tối thiểu |

**Điều kiện đạt:** đúng ít nhất 10/12 trường hợp; với A2, A3, A8 phải giải thích quyền và TTL, không dừng ở “token là secret”.

## 11. Thực hành B — Tự tạo certificate và xác định đâu là private key

**Mục tiêu:** tạo keypair và certificate X.509 tự ký trong lab trên Linux/macOS có OpenSSL; quan sát public/private material, so sánh public key và thử nhận diện `kubernetes.io/tls`. **Chỉ là vật liệu lab, không dùng cho production.**

### 11.1. Tạo khóa và certificate

```bash
umask 077
lab_dir="$(mktemp -d /tmp/secret-types.XXXXXX)"
printf 'Lab directory: %s\n' "$lab_dir"

openssl version
openssl genpkey -algorithm EC \
  -pkeyopt ec_paramgen_curve:P-256 \
  -out "$lab_dir/server.key"

openssl req -new -x509 -sha256 \
  -key "$lab_dir/server.key" \
  -out "$lab_dir/server.crt" \
  -days 2 \
  -subj "/CN=localhost" \
  -addext "subjectAltName=DNS:localhost"

chmod 600 "$lab_dir/server.key"
chmod 644 "$lab_dir/server.crt"
```

Yêu cầu OpenSSL hỗ trợ `-addext` (những bản hiện đại). Nếu môi trường không hỗ trợ, dùng file cấu hình CSR/certificate để thêm SAN; TLS production vẫn phải kiểm tra SAN.

**Không in nội dung `server.key` bằng `cat` hoặc đưa lên mạng.** Đây là khóa thử nghiệm, nhưng thao tác hạn chế lộ private key là thói quen bắt buộc.

### 11.2. Xác minh metadata và cặp khóa

```bash
openssl x509 -in "$lab_dir/server.crt" \
  -noout -subject -issuer -dates -ext subjectAltName

openssl pkey -in "$lab_dir/server.key" \
  -pubout -out "$lab_dir/key-public.pem"

openssl x509 -in "$lab_dir/server.crt" \
  -pubkey -noout > "$lab_dir/cert-public.pem"

if cmp -s "$lab_dir/key-public.pem" "$lab_dir/cert-public.pem"; then
  echo "PASS: public key khop"
else
  echo "FAIL: key va certificate khong khop"
fi

ls -l "$lab_dir"
```

Kỳ vọng: có `server.key` chỉ owner đọc/ghi (mode `600`) và `server.crt` có thể đọc metadata, SAN `localhost`; hai public key khớp. Chứng thư này **tự ký** nên việc khớp khóa không chứng minh một browser/client mặc nhiên tin nó.

### 11.3. Thử nhận diện Kubernetes Secret type mà không gửi private key

Nếu đã có `kubectl`:

```bash
kubectl create secret tls demo-tls \
  --cert="$lab_dir/server.crt" \
  --key="$lab_dir/server.key" \
  --dry-run=client \
  -o jsonpath='{.type}'
echo
```

Kỳ vọng: `kubernetes.io/tls`. Client dry-run không gửi Secret lên cluster và chỉ in loại; tránh `-o yaml` trong CI vì có thể vô tình in private key đã Base64.

Dọn **đúng** thư mục lab sau khi xem kết quả:

```bash
test -n "$lab_dir" && test -d "$lab_dir" && rm -r -- "$lab_dir"
```

Nếu đổi shell và biến `lab_dir` biến mất, xác định lại thư mục theo đường dẫn đã in ở bước đầu, không thay bằng một đường dẫn hệ thống rộng.

### 11.4. Bảng đánh giá lab

| Kiểm tra | Kết quả PASS | Giải thích |
|---|---|---|
| Khóa riêng và certificate tách biệt | Có `server.key`, `server.crt` | Certificate không thay thế private key |
| Quyền file | Private key chỉ owner đọc/ghi | Giảm truy cập ngoài ý muốn |
| Metadata | Đọc được issuer, subject, ngày, SAN | Các thuộc tính kiểm tra TLS |
| Cặp khóa | So sánh public key thành công | Xác nhận chứng thư dùng public key tương ứng |
| Trust | Xác định cert tự ký chỉ dùng lab | Không nhầm chữ ký tự ký với CA đáng tin |
| Kubernetes | Client dry-run in `kubernetes.io/tls` | Phân loại cấu trúc, không in giá trị secret |

## 12. Thực hành C — Cấp credential cho đúng bước CI/Kubernetes

Tình huống: PR từ fork chạy unit test; nhánh `main` được bảo vệ build image; job release ký và push image lên registry; workload sản xuất chạy trên Kubernetes.

Sáu vật liệu: **(1)** DB password production, **(2)** token pull registry, **(3)** token push registry, **(4)** signing private key/khả năng ký qua KMS, **(5)** CA certificate xác minh server, **(6)** Kubernetes ServiceAccount token.

### 12.1. Sơ đồ luồng

```mermaid
flowchart TD
  PR["PR chưa tin cậy"] --> T["Test không có secret production"]
  MAIN["Protected branch"] --> BUILD["Build image"]
  BUILD --> SIGN["Ký image bằng identity phát hành"]
  SIGN --> PUSH["Push registry quyền hẹp"]
  PUSH --> RUNTIME["Kubernetes runtime"]
```

### 12.2. Bảng phân bổ quyền

| Giai đoạn | Nên cấp | Không nên cấp |
|---|---|---|
| PR/unit test | Không secret production; nếu có dependency private phải thiết kế mirror an toàn | DB password production, signing key, push token |
| Build từ nhánh bảo vệ | Pull token scope hẹp hoặc workload identity khi cần | DB password runtime, quyền ký không phục vụ build |
| Ký image | Quyền ký tạm thời hoặc signing service/KMS có policy | Credential không liên quan, quyền admin registry |
| Push image | Push token đúng repo, TTL ngắn | DB password và CA private key |
| Workload Kubernetes | DB credential runtime khi cần, CA certificate để kiểm chứng peer | Push token, signing key release |
| Pod không gọi Kubernetes API | Không cần mount ServiceAccount token | Quyền API/Secret dư thừa |

**Lưu ý:** kubelet có thể cần credential kéo image thông qua imagePullSecret hoặc cơ chế cấp quyền phù hợp; ứng dụng bên trong Pod không mặc nhiên cần đọc token pull registry.

### 12.3. Bài tập tình huống có lời giải

**Tình huống A:** nhóm coi `server.crt` và `server.key` đều là public vì cùng dùng cho HTTPS.  
**Kết luận:** chỉ certificate thường là public; private key phải giữ kín. Nếu lộ key, lập kế hoạch tạo keypair/certificate mới, không chỉ gia hạn certificate.

**Tình huống B:** JWT sống hai phút nhưng có quyền `cluster-admin` được đưa cho job PR.  
**Kết luận:** vẫn là secret ảnh hưởng cao. Loại bỏ token quyền mạnh khỏi job PR; thời hạn ngắn không giảm được toàn bộ tác động khi mã độc dùng ngay.

**Tình huống C:** nhóm thấy CA certificate bị thay trái phép, không hề có lộ password.  
**Kết luận:** đó có thể là sự cố **toàn vẹn điểm neo tin cậy**. Khôi phục trust store từ nguồn đúng và rà endpoint/certificate đã được chấp nhận.

**Tình huống D:** nhóm xóa giá trị mật khẩu khỏi Git sau khi đã commit nhưng không reset mật khẩu.  
**Kết luận:** mật khẩu có thể vẫn tồn tại trong lịch sử commit, cache, clone và log. Cần thu hồi/rotate tại hệ thống đích, rà dấu vết và sửa đường cấp phát.

**Tình huống E:** admin nói `tls.key` trong Kubernetes Secret đã “mã hóa” nhờ Base64.  
**Kết luận:** Base64 chỉ là encoding. Cần RBAC hẹp, kiểm tra encryption at rest, nơi Secret được mount và nhật ký truy cập.

## 13. Checklist áp dụng khi kiểm duyệt một pipeline

- [ ] Đã kiểm kê credential của build, registry, deploy và runtime; có owner.
- [ ] Đã phân biệt password, password hash, token bearer, private key, public key, certificate và ID.
- [ ] Không suy đoán mức độ bí mật từ file extension `.pem`, tên biến `key` hoặc loại Kubernetes Secret.
- [ ] Credential có scope, môi trường, thời hạn và cách thu hồi rõ ràng.
- [ ] Không để secret thật trong repository, Dockerfile, image layer, build argument, log, dashboard, crash dump.
- [ ] PR chưa tin cậy không có push token, signing key hay DB password production.
- [ ] Push, ký image và triển khai dùng principal/credential riêng với quyền tối thiểu.
- [ ] TLS/SSH/signing private key được hạn quyền đọc, sao lưu và rotation thích hợp.
- [ ] Public certificate và root CA được kiểm soát nguồn, hạn, thay đổi và chuỗi tin cậy.
- [ ] Kubernetes Secret được phân quyền RBAC, xem xét encryption at rest và automount ServiceAccount token.
- [ ] Có kế hoạch cấp credential mới, thu hồi, audit và thử ứng dụng reload sau khi rotation.
- [ ] Mẫu trong tài liệu/issue là giả lập hoặc đã che giá trị; không đưa token thật vào công cụ bên ngoài.

### Câu hỏi tự kiểm tra

1. Vì sao file `.pem` có thể là public hoặc secret?
2. JWT dạng ký số có mã hóa payload để giữ kín không?
3. Password hash có thể công khai chỉ vì không phải mật khẩu rõ không?
4. `tls.crt` và `tls.key` trong Kubernetes Secret có cùng mức nhạy cảm không?
5. Access token có TTL ngắn nhưng quyền administrator nên phân loại thế nào?
6. Đổi certificate hết hạn có phải cùng một việc với xử lý private key bị lộ không?
7. Khi CA certificate trong trust store bị thay không được phép, đó là nguy cơ gì?
8. Vì sao không cấp signing key cho job PR dù đang dùng BuildKit secret mount?

**Đáp án gợi ý:** (1) PEM chứa nhiều định dạng; (2) không, JWS payload chỉ encoded; (3) không, hash vẫn dễ bị tấn công dò nếu DB lộ; (4) không, `tls.key` là secret; (5) theo quyền ảnh hưởng cao; (6) không; (7) sự cố toàn vẹn chuỗi tin cậy; (8) bước `RUN` độc hại vẫn có thể đọc secret được cấp.

## 14. Tài liệu kỹ thuật tham khảo

- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): các Secret type, cách dùng trong Pod.
- [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): RBAC, giới hạn truy cập, mã hóa và giảm nguy cơ rò rỉ.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identity và ServiceAccount token.
- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): BuildKit secret/SSH mounts.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): lưu trữ, rotation, thu hồi, audit.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password hashing, salt và thuật toán phù hợp.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): cấu trúc và claims JWT.
- [RFC 5280 — X.509 PKI](https://www.rfc-editor.org/rfc/rfc5280): certificate, CA và các thuộc tính chứng thư.
- [GitHub Actions — Secure use](https://docs.github.com/en/actions/reference/security/secure-use): phân quyền token và an toàn workflow.

**Ghi nhớ:** Phân loại bảo mật bắt đầu từ **điều người sở hữu vật liệu có thể làm**, sau đó xem **quyền, thời gian sống, môi trường, nơi lưu, khả năng thu hồi và chuỗi tin cậy**. Khi phân biệt rõ mật khẩu, token, private key, public key và certificate, mỗi job CI, registry và Pod Kubernetes chỉ nhận đúng thông tin cần thiết để hoạt động.
