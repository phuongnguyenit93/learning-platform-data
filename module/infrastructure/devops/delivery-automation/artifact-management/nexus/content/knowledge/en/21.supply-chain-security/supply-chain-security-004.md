# Phân biệt checksum, chữ ký số và bằng chứng nguồn gốc build

> **Chương:** Chuỗi cung ứng  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành; gồm hosted/proxy/group repository, Maven, npm, Docker registry, chính sách lưu giữ, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:
1. Phân biệt checksum, chữ ký số và provenance/attestation theo mục tiêu bảo mật mà từng loại bằng chứng giải quyết.
2. Giải thích giới hạn của checksum nếu artifact và file checksum cùng lấy từ một nguồn chưa được tin cậy.
3. Xác minh chữ ký bằng trust anchor, kiểm tra danh tính signer và xử lý key rotation/revocation.
4. Đọc provenance để liên hệ artifact với source revision, builder, workflow, tham số và thời điểm build.
5. Thiết kế luồng CI/CD publish, verify và promote artifact qua Nexus Repository.
6. Lưu bằng chứng cùng artifact, kiểm tra từ consumer sạch và điều tra khi hash, signature hoặc provenance không hợp lệ.

## 1. Ba câu hỏi bảo mật khác nhau

Trong chuỗi cung ứng phần mềm, checksum, chữ ký số và provenance thường xuất hiện cạnh nhau, nhưng chúng trả lời ba câu hỏi khác nhau:

| Bằng chứng | Câu hỏi chính | Điều có thể chứng minh | Điều không tự chứng minh |
| --- | --- | --- | --- |
| **Checksum/hash** | Nội dung có khớp với digest đã biết không? | Artifact hiện tại có cùng nội dung byte với dữ liệu tham chiếu | Ai tạo artifact, nguồn nào tạo ra digest, build có an toàn không |
| **Chữ ký số** | Dữ liệu có được ký bởi khóa tương ứng không, và chữ ký có còn hợp lệ theo trust policy không? | Nội dung ký không đổi kể từ khi ký; chữ ký tạo bởi private key tương ứng | Source commit, workflow hay môi trường build có đáng tin không nếu payload không nêu và xác minh điều đó |
| **Provenance/attestation** | Artifact được tạo ra từ source, builder và quy trình nào? | Các claim về source, build definition, builder, invocation và artifact được một attestation ký/xác thực ghi nhận | Nội dung artifact an toàn tuyệt đối hoặc claim đúng nếu signer/builder bị xâm nhập |

Một quy trình phát hành tốt thường dùng cả ba: hash để nhận diện nội dung, signature để xác thực bằng chứng, provenance để truy vết cách artifact được tạo. Chúng bổ sung cho nhau; không loại nào thay thế hoàn toàn loại còn lại.

~~~mermaid
flowchart TD
    A["Artifact bytes"] --> H["Checksum: hash nội dung"]
    A --> S["Signature: ký artifact hoặc statement"]
    A --> P["Provenance: source + builder + workflow + materials"]
    H --> V["Consumer kiểm tra digest"]
    S --> V2["Consumer xác minh signer/trust policy"]
    P --> V3["Consumer kiểm tra source/build claims"]
    V --> G{"Tất cả policy checks đạt?"}
    V2 --> G
    V3 --> G
    G -->|Có| R["Cho phép promote/deploy"]
    G -->|Không| X["Quarantine / điều tra"]
~~~

## 2. Checksum và cryptographic hash

Checksum là giá trị được tính từ nội dung dữ liệu. Trong quy trình artifact, thường dùng cryptographic hash như SHA-256 để tạo digest có độ dài cố định từ file bất kỳ.

Ví dụ trên Linux:

~~~bash
sha256sum service-2.8.1.tar.gz
~~~

Ví dụ trên PowerShell:

~~~powershell
Get-FileHash .\service-2.8.1.tar.gz -Algorithm SHA256
~~~

Khi tải file, consumer tính lại hash và so sánh với digest đã được chấp nhận:

~~~bash
sha256sum --check SHA256SUMS
~~~

Nếu nội dung khác dù chỉ một byte, digest SHA-256 gần như chắc chắn khác. Thuật ngữ “checksum” đôi khi được dùng rộng cho các mã kiểm tra đơn giản; trong supply chain nên ghi rõ thuật toán hash, chẳng hạn `sha256`, và tránh dùng thuật toán lỗi thời cho mục tiêu chống giả mạo.

### 2.1. Hash giúp phát hiện thay đổi, không xác thực nguồn

Giả sử Nexus lưu:

~~~text
service-2.8.1.tar.gz
service-2.8.1.tar.gz.sha256
~~~

Nếu consumer tải cả artifact và file `.sha256` từ cùng một endpoint đã bị attacker kiểm soát, attacker có thể thay cả hai. Hash vẫn khớp nhưng consumer không biết file đến từ release pipeline thật.

Độ tin cậy của checksum phụ thuộc vào **kênh mà digest được tin cậy**. Digest có thể được lấy từ release record đã ký, một hệ thống attestation tin cậy, hoặc kênh phân phối độc lập được kiểm soát. Chỉ lưu checksum cạnh artifact rất hữu ích để phát hiện lỗi truyền tải/corruption, nhưng chưa đủ chống kẻ có quyền thay cả hai.

### 2.2. Digest phải gắn với đúng nội dung

Cần xác định chính xác file được hash:
- Hash của file archive sau khi build (`.jar`, `.nupkg`, `.whl`, `.zip`, `.tar.gz`).
- Hash của từng OCI layer/manifest hoặc image digest theo Docker/OCI model.
- Hash của manifest/provenance nếu cần ràng buộc bằng chứng với artifact.

Không so hash của file nén với hash thư mục đã giải nén; khác cách đóng gói, metadata hoặc thứ tự file sẽ tạo digest khác. Lưu tên file, thuật toán, digest, kích thước và version cùng nhau để tránh nhầm lẫn.

## 3. Chữ ký số và trust

Chữ ký số dùng cặp khóa bất đối xứng. Signer dùng private key để ký một payload hoặc digest; verifier dùng public key hoặc trust root được chấp nhận để kiểm tra chữ ký.

Quy trình khái quát:

1. Xác định payload cần ký: artifact trực tiếp, manifest, provenance statement hoặc digest reference.
2. Tính hash của payload theo thuật toán mà định dạng chữ ký quy định.
3. Dùng private key ký theo thuật toán và format đã chuẩn hóa.
4. Consumer lấy chữ ký và public key/certificate/identity trust theo kênh độc lập.
5. Verifier kiểm tra cryptographic signature, danh tính signer và policy về thời gian/issuer/subject.
6. Consumer áp dụng policy trước khi cài đặt hoặc deploy.

~~~mermaid
sequenceDiagram
    participant B as Trusted builder
    participant K as Signing identity
    participant N as Nexus
    participant C as Consumer
    B->>K: Artifact digest / attestation payload
    K-->>B: Signature
    B->>N: Artifact + signature + metadata
    C->>N: Download artifact and evidence
    N-->>C: Bytes and evidence
    C->>C: Verify digest and signature with trusted identity
    C->>C: Evaluate release policy
~~~

Chữ ký chỉ có ý nghĩa khi public key hoặc signer identity được tin cậy. Nếu consumer lấy public key không xác thực từ cùng nguồn có thể bị thay, attacker có thể cung cấp key riêng và chữ ký tương ứng.

### 3.1. Điều cần kiểm tra ngoài chữ ký toán học

- **Signer identity:** key/certificate/identity thuộc release workflow hoặc tổ chức nào?
- **Trust root:** public key/certificate/issuer được đưa vào trust store bằng kênh nào?
- **Scope:** signer được phép ký loại artifact, repository hay sản phẩm nào?
- **Time validity:** certificate còn hạn tại thời điểm phù hợp không; timestamp có được tin cậy không?
- **Revocation/rotation:** key có bị thu hồi hoặc thay thế không?
- **Algorithm policy:** thuật toán và key size có được tổ chức chấp nhận không?
- **Payload binding:** chữ ký bao phủ artifact bytes, digest hay statement nào?

Không dừng ở thông báo “signature valid”. Một chữ ký hợp lệ từ signer không thuộc allowlist hoặc ký sai repository/release channel vẫn phải bị từ chối.

## 4. Provenance và attestation

**Provenance** là thông tin mô tả cách artifact được tạo. Nó thường liên hệ artifact với source repository/revision, builder identity, build definition, invocation parameters, materials/dependencies và kết quả đầu ra.

**Attestation** là một statement được đóng gói theo định dạng quy ước, có thể được ký/xác thực bởi một identity đáng tin cậy. Provenance thường được phát hành dưới dạng attestation. Một manifest tự viết không tự trở thành attestation đáng tin cậy chỉ vì có trường `buildId`.

Các thông tin thường có trong provenance:

| Nhóm claim | Ví dụ | Vì sao cần |
| --- | --- | --- |
| Subject | Artifact name và digest | Xác định chính xác artifact được mô tả |
| Source | Repository URI, commit/tag | Liên hệ build với source revision |
| Builder | CI system/workflow identity | Xác định ai/điều gì thực hiện build |
| Build definition | Pipeline/workflow reference và revision | Biết quy trình build đã dùng |
| Invocation | Tham số hoặc trigger liên quan | Giải thích điều kiện của lần build |
| Materials | Dependency/base image/toolchain | Truy vết thành phần đầu vào |
| Timing | Thời điểm build | Hỗ trợ audit và điều tra |
| Output | Digest của artifact | Ràng buộc statement với đúng bytes |

Provenance có thể theo SLSA provenance format hoặc in-toto attestation model. Schema và field cụ thể phụ thuộc format/version. Consumer phải validate predicate type/schema, subject digest và các claim theo policy thay vì parse JSON tùy tiện.

### 4.1. Provenance không tự đảm bảo build an toàn

Provenance cho biết build được khai báo diễn ra như thế nào. Nếu builder bị compromise, workflow có quyền quá rộng hoặc dependency đầu vào độc hại, provenance vẫn có thể mô tả trung thực một build không an toàn.

Do đó, trust policy phải đánh giá builder/workflow identity, source protection, cách quản lý secret, độ cô lập runner, dependency policy và khả năng tái lập. Một file provenance do bất kỳ ai upload không có chữ ký hoặc identity đáng tin cậy chỉ là dữ liệu khai báo.

## 5. Các format và tiêu chuẩn thường gặp

| Công nghệ/định dạng | Vai trò | Dùng khi |
| --- | --- | --- |
| SHA-256 | Hash artifact | Kiểm tra byte integrity và định danh file |
| OpenPGP/CMS hoặc cơ chế ký được tổ chức chuẩn hóa | Chữ ký số | Xác thực signer và payload |
| Sigstore/cosign | Ký artifact/OCI image và xác minh identity theo trust model | Container hoặc artifact pipeline hỗ trợ Sigstore |
| in-toto Attestation Framework | Mô tả và xác minh statement/attestation | Ràng buộc artifact với predicate và signer |
| SLSA Provenance | Mô tả source, builder và build process theo mức/format SLSA | Đánh giá nguồn gốc build và yêu cầu supply-chain |
| SBOM (SPDX/CycloneDX) | Liệt kê thành phần phần mềm | Inventory, license và vulnerability analysis |

SBOM không giống provenance: SBOM mô tả thành phần được đưa vào artifact; provenance mô tả cách artifact được tạo. Cả hai có thể được ký và gắn digest để liên hệ với đúng release.

Nexus Repository là nơi lưu/truyền artifact và các file bằng chứng theo khả năng repository/API. Không mặc định Nexus tự tạo hoặc tự xác minh mọi chuẩn chữ ký, SLSA hay in-toto. Việc generate, sign, verify và enforce policy thường cần CI tooling, admission/deployment policy hoặc hệ thống quản lý trust bổ sung.

## 6. Gắn bằng chứng với artifact trong Nexus

Một layout ví dụ trong Raw hosted hoặc repository phù hợp:

~~~text
releases/
  payments-api/2.8.1/
    payments-api-2.8.1.jar
    SHA256SUMS
    payments-api-2.8.1.intoto.jsonl
    payments-api-2.8.1.spdx.json
    release-metadata.json
~~~

Đây chỉ là layout minh họa. Với Maven/npm/NuGet/PyPI/Go/Docker, nên đặt package vào repository đúng format để client tiếp tục dùng package protocol; evidence có thể được lưu theo khả năng hệ thống và quy ước release. Với OCI image, digest/manifest identity có semantics riêng và không nên thay bằng hash file tar được export nếu mục tiêu là xác minh image registry.

Quy tắc liên kết:
- Mỗi evidence phải chỉ ra artifact subject bằng digest, không chỉ tên/version mutable.
- Tên/version của file evidence nên cho biết sản phẩm/release nhưng không thay subject digest.
- Giữ artifact và evidence trong vùng truy cập/retention tương thích; không để một bên bị dọn trước bên kia.
- Dùng repository/permission riêng cho publisher và consumer phù hợp.
- Không cho consumer tự thay checksum, signature hay provenance trong namespace release.
- Lưu bản trust policy hoặc signer identity reference mà release đã được kiểm tra.

### 6.1. Publish theo thứ tự có thể kiểm chứng

1. CI build artifact từ source revision đã duyệt.
2. CI tạo digest của artifact.
3. Công cụ phát hành tạo provenance/attestation trỏ tới digest đó.
4. Signing identity ký statement/artifact theo policy.
5. CI publish artifact và evidence tới Nexus hosted/repository phù hợp.
6. CI hoặc release verifier tải lại từ Nexus, xác minh digest/signature/provenance.
7. Chỉ sau khi verify đạt, release được promote hoặc deploy.

Không publish một file checksum trước rồi sau đó tạo artifact khác cùng version. Với release immutable, version/path phải duy nhất; nếu nội dung thay đổi, tạo release version/build identity mới và lưu lịch sử.

## 7. Ví dụ checksum và chữ ký cho file phát hành

Ví dụ tạo SHA-256 và manifest checksum trên Linux:

~~~bash
sha256sum payments-api-2.8.1.jar > SHA256SUMS
sha256sum --check SHA256SUMS
~~~

Ví dụ ký file checksum bằng GPG trong môi trường lab đã cấu hình key:

~~~bash
gpg --armor --detach-sign --output SHA256SUMS.asc SHA256SUMS
~~~

Consumer cần public key đã được xác thực qua trust channel:

~~~bash
gpg --verify SHA256SUMS.asc SHA256SUMS
sha256sum --check SHA256SUMS
~~~

Thứ tự quan trọng: kiểm tra chữ ký của checksum file trước, rồi kiểm tra artifact theo digest bên trong file đã được xác thực. Nếu chỉ chạy `sha256sum --check` mà không xác thực nguồn của SHA256SUMS, bạn mới chỉ so sánh hai file tải về.

Ví dụ dùng biến để tải từ Nexus và verify:

~~~bash
set -eu
BASE=https://nexus.example.com/repository/releases-raw/payments-api/2.8.1
curl --fail --location --output payments-api-2.8.1.jar "$BASE/payments-api-2.8.1.jar"
curl --fail --location --output SHA256SUMS "$BASE/SHA256SUMS"
curl --fail --location --output SHA256SUMS.asc "$BASE/SHA256SUMS.asc"
gpg --verify SHA256SUMS.asc SHA256SUMS
sha256sum --check SHA256SUMS
~~~

Đảm bảo public key/key fingerprint được phân phối và pin qua kênh độc lập. Không đưa private signing key vào Nexus hoặc lưu chung trong thư mục artifact public.

## 8. Xác minh provenance trước khi promote

Với attestation theo in-toto/SLSA, consumer hoặc release gate cần kiểm tra ít nhất:

1. **Subject digest:** attestation mô tả đúng digest artifact đang tải.
2. **Predicate/schema:** predicate type và version được hỗ trợ; dữ liệu parse/validate thành công.
3. **Signer identity:** chữ ký hợp lệ và signer thuộc trust policy.
4. **Builder identity:** builder/workflow nằm trong allowlist và được bảo vệ.
5. **Source repository/revision:** source URI và commit/tag đúng release đã duyệt.
6. **Build definition:** pipeline/workflow revision và tham số phù hợp policy.
7. **Materials:** base image/dependencies/toolchain được ghi nhận và đáp ứng policy.
8. **Policy result:** không có claim bắt buộc bị thiếu hoặc xung đột.

Ví dụ dữ liệu provenance rút gọn để minh họa, không phải attestation hoàn chỉnh theo schema chuẩn:

~~~json
{
  "subject": [
    {
      "name": "payments-api-2.8.1.jar",
      "digest": { "sha256": "<artifact-sha256>" }
    }
  ],
  "source": {
    "repository": "https://git.example.com/payments/api",
    "revision": "<git-commit-sha>"
  },
  "builder": {
    "id": "https://ci.example.com/workflows/release.yml@refs/tags/v2.8.1"
  },
  "build": {
    "runId": "release-4812"
  }
}
~~~

Consumer không được xem ví dụ JSON này là bằng chứng có thể tin ngay. Cần định dạng attestation chuẩn, chữ ký, signer identity và verifier thực thi policy. Các trường trên cũng phải được ánh xạ đúng schema đã chọn.

## 9. CI/CD: phân công nhiệm vụ tạo và xác minh bằng chứng

| Giai đoạn | Trách nhiệm | Bằng chứng đầu ra |
| --- | --- | --- |
| Source checkout | Chọn commit/tag bất biến, kiểm tra branch protection | Source URI, commit SHA, tag |
| Build | Dùng builder/workflow được phê duyệt, quản lý dependency | Build ID, builder identity, materials |
| Test/scan | Chạy test, SCA, secret scan, policy gates | Kết quả kiểm tra và report |
| Package | Tạo artifact, version và digest | Artifact + SHA-256 |
| Attest/sign | Tạo provenance/statement, ký bằng identity được bảo vệ | Signed attestation/signature |
| Publish | Upload artifact và evidence tới Nexus hosted | URL, component/version, upload result |
| Verify/readback | Tải lại và xác minh hash, signature, provenance | Verification report |
| Promote/deploy | Chỉ dùng artifact đã qua policy; giữ digest | Promotion record, deployed digest |

~~~mermaid
flowchart TD
    A["Protected source revision"] --> B["Trusted CI builder"]
    B --> C["Build, test, scan"]
    C --> D["Artifact + digest"]
    D --> E["Generate provenance/SBOM"]
    E --> F["Sign evidence"]
    F --> G["Publish to Nexus hosted"]
    G --> H["Fresh verifier downloads"]
    H --> I{"Digest + signature + policy valid?"}
    I -->|No| Q["Quarantine and investigate"]
    I -->|Yes| P["Promote immutable artifact"]
~~~

Signing credential phải được bảo vệ khỏi job chạy code không tin cậy. Ưu tiên workload identity/keyless hoặc signing service/HSM/KMS theo khả năng tổ chức; nếu dùng private key file, giới hạn job, quyền file và thời gian tồn tại. Không cho pull request fork truy cập signing secret.

## 10. Threat scenarios và cách diễn giải bằng chứng

| Tình huống | Checksum | Signature | Provenance | Hành động |
| --- | --- | --- | --- | --- |
| File bị lỗi khi truyền tải | Có thể phát hiện nếu digest tin cậy | Có thể phát hiện nếu ký artifact/statement | Không nhất thiết phát hiện nguyên nhân | Tải lại và kiểm tra storage/network |
| Attacker thay artifact và checksum cùng nguồn | Có thể vẫn khớp | Signature đáng tin cậy sẽ không khớp | Attestation digest cũ sẽ không khớp subject | Quarantine và điều tra |
| Artifact ký bởi key không được phép | Hash có thể đúng | Chữ ký toán học hợp lệ nhưng signer không đáng tin | Có thể chứa claim hợp lệ nhưng signer chưa được tin | Từ chối theo trust policy |
| Build từ commit không được duyệt | Hash không nhận biết | Signature đơn lẻ không đủ biết source | Có thể chỉ ra source revision sai | Từ chối promotion |
| Builder bị compromise | Hash có thể đúng với output | Ký từ builder bị compromise vẫn hợp lệ về toán học | Provenance có thể phản ánh build bị thao túng | Điều tra builder, workflow và materials |
| Metadata bị tách khỏi artifact | Digest liên kết có thể phát hiện mismatch | Signature payload có thể không đúng subject | Subject digest cho biết evidence thuộc file nào | Yêu cầu đúng evidence |
| Key bị lộ sau release | Hash không giải quyết trust key | Cần rotation/revocation và thời điểm | Attestation cũ cần đánh giá theo signer/time policy | Revoke, rotate, xác định phạm vi ảnh hưởng |

Không một bằng chứng riêng lẻ nào biến artifact thành an toàn tuyệt đối. Quyết định cần kết hợp digest, trust identity, source policy, builder controls, dependency review, test/scan và approval.

## 11. Xử lý lỗi xác minh

| Triệu chứng | Khả năng | Hướng kiểm tra |
| --- | --- | --- |
| SHA-256 mismatch | File sai, upload/download corruption hoặc artifact bị thay | Giữ bản lỗi, tính hash lại ở source và Nexus; không bỏ qua |
| Signature invalid | Payload khác, signature lỗi hoặc file bị cắt | Xác nhận chính xác payload/encoding và tải lại evidence |
| Unknown signer/key | Trust root chưa cài hoặc signer ngoài allowlist | Xác minh fingerprint/identity qua kênh tin cậy; không tự thêm key lạ |
| Certificate expired/revoked | Chứng thư hết hạn hoặc bị thu hồi | Kiểm tra timestamp, chain, revocation và policy thời điểm ký |
| Provenance subject mismatch | Attestation trỏ digest khác artifact | Dừng promotion, truy vết build/version |
| Source revision không đúng | Build từ commit/tag khác release được duyệt | Đối chiếu Git SHA, pipeline run và release approval |
| Builder/workflow không tin cậy | Identity hoặc workflow không nằm trong policy | Kiểm tra issuer, repository, workflow ref và protected environment |
| Thiếu provenance/SBOM | Pipeline chưa tạo hoặc retention tách rời artifact | Kiểm tra build stage và artifact association |
| Verify được trên laptop nhưng fail trong CI | Trust store/tool version/config khác | Chuẩn hóa verifier, CA, public key và policy file |
| Artifact có trong Nexus nhưng evidence 404 | Upload thiếu, path lệch hoặc cleanup policy | Kiểm tra publish manifest, repository path và retention |

### 11.1. Quy trình điều tra

1. Dừng promote/deploy artifact đang fail verification.
2. Ghi tên/version, repository URL, digest mong đợi và digest tính được.
3. Giữ nguyên bytes, response headers, timestamp và evidence để phục vụ điều tra.
4. Kiểm tra signer identity/trust root từ nguồn độc lập; không import key chỉ vì server đề xuất.
5. Kiểm tra statement subject digest, source revision, builder và predicate/schema.
6. Đối chiếu CI logs, Git ref, dependency materials, Nexus upload/download log.
7. Nếu nghi key/builder compromise, revoke/disable theo incident process và xác định release bị ảnh hưởng.
8. Chỉ build/publish lại theo version hoặc release identity mới sau khi nguyên nhân được xử lý.

Không cập nhật file checksum để làm cho artifact lỗi trở nên pass. Nếu cùng version immutable có nội dung khác, xử lý như incident release và lưu audit.

## 12. Chính sách lưu trữ và truy vết trên Nexus

Artifact và bằng chứng phải có vòng đời tương thích:
- Giữ artifact, checksum, signature, provenance, SBOM và release record đủ lâu theo retention policy.
- Không để cleanup xóa evidence trước khi xóa artifact hoặc ngược lại nếu consumer cần xác minh release cũ.
- Dùng repository/role riêng để publisher ghi và consumer đọc; hạn chế sửa/xóa metadata sau phát hành.
- Ghi lại repository, path, component/version, digest và thời điểm upload.
- Backup blob store cùng database/configuration theo quy trình Nexus; kiểm thử restore để bảo đảm artifact và evidence vẫn liên kết được.
- Sau restore hoặc migration, chạy verification sample cho release cũ thay vì chỉ kiểm tra UI hiển thị file.

Nexus lưu evidence như artifact theo cơ chế repository; việc enforce release policy cần verifier hoặc gate phía CI/deployment. Một component có đầy đủ file chữ ký chưa có nghĩa Nexus tự từ chối mọi download khi signature invalid.

## 13. Bài thực hành: chứng minh một release có thể truy vết

**Bối cảnh:** Pipeline phát hành `payments-api` version `2.8.1` lên Nexus Maven hosted. Consumer production chỉ được triển khai artifact đã được xác minh.

### Nhiệm vụ A — tạo artifact và checksum
1. Checkout Git tag release đã duyệt và ghi commit SHA.
2. Build JAR bằng pipeline/toolchain đã chuẩn hóa.
3. Tạo SHA-256 cho JAR và lưu digest trong release record.
4. Upload JAR lên Maven hosted; không sửa lại nội dung/version sau publish.
5. Tải JAR về workspace sạch và tính lại hash.

### Nhiệm vụ B — ký và tạo provenance
1. Dùng signing identity được phê duyệt để ký digest hoặc attestation theo format chuẩn của nhóm.
2. Tạo provenance nêu subject digest, source URI/revision, builder/workflow và materials quan trọng.
3. Nếu pipeline tạo SBOM, gắn SBOM với đúng artifact digest.
4. Publish signature, attestation và SBOM tới vị trí được quy định.
5. Đảm bảo public key/trust policy được phân phối qua kênh độc lập.

### Nhiệm vụ C — kiểm tra consumer
1. Tải JAR và evidence từ Nexus bằng consumer identity chỉ có quyền read.
2. Xác minh digest.
3. Xác minh signature và signer identity.
4. Kiểm tra provenance subject trùng digest, source revision và builder/workflow được cho phép.
5. Chỉ đánh dấu release eligible khi mọi policy check đạt.
6. Thử thay một byte của JAR, thay checksum file, dùng key không tin cậy và đổi subject digest trong attestation; từng phép thử phải bị phát hiện.

### Biên bản nghiệm thu

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Nexus repository | Repository format/name và artifact URL |
| Artifact | Name, version, size và SHA-256 |
| Source | Git repository, tag, commit SHA |
| Builder | CI identity, workflow reference, run ID |
| Signature | Format, signer identity, trust root, result |
| Provenance | Predicate/schema, subject digest, verification result |
| SBOM | Format/version và artifact digest được liên kết |
| Consumer | Verifier version, trust policy, read identity |
| Result | Pass/fail và policy reason |
| Retention | Artifact/evidence retention và backup reference |

### Câu hỏi tự đánh giá
1. Checksum khác chữ ký số ở điểm nào?
2. Vì sao checksum và artifact tải từ cùng một nguồn không đủ chống attacker thay cả hai?
3. Chữ ký hợp lệ về mặt toán học có đồng nghĩa signer được tin cậy không?
4. Public key/trust root phải được phân phối bằng cách nào?
5. Provenance khác SBOM ra sao?
6. Vì sao subject digest phải trùng artifact mà consumer đang tải?
7. Những claim nào trong provenance giúp liên hệ build với source và builder?
8. Builder bị compromise ảnh hưởng ý nghĩa provenance và signature như thế nào?
9. Vì sao phải verify lại artifact sau khi đọc từ Nexus?
10. Những thành phần nào cần được giữ cùng nhau theo retention policy?
11. Khi signature invalid hoặc provenance mismatch, pipeline nên xử lý thế nào?
12. Làm thế nào chứng minh release có thể truy vết từ production artifact về Git commit và CI run?

## 14. Ghi nhớ

- **Checksum** nhận diện nội dung và giúp phát hiện bytes thay đổi; mức tin cậy phụ thuộc nguồn cung cấp digest.
- **Chữ ký số** ràng buộc payload với private key; consumer còn phải xác minh signer identity, trust root, scope và trạng thái key.
- **Provenance/attestation** mô tả source, builder, workflow, materials và output; chỉ đáng tin khi format được validate và signer/builder được policy chấp nhận.
- SBOM mô tả thành phần phần mềm; provenance mô tả cách artifact được tạo. Gắn cả hai với subject digest phù hợp.
- Nexus có thể lưu và phân phối artifact/evidence, nhưng CI hoặc verifier chuyên dụng phải tạo chữ ký, kiểm tra provenance và thực thi release policy.
- Luồng an toàn là build → hash → attest/sign → publish → readback → verify → promote; fail verification thì quarantine và điều tra.
- Giữ artifact và evidence cùng vòng đời, quyền truy cập tối thiểu, backup và audit để truy vết được release sau này.

## Tài liệu tham khảo

- [NIST FIPS 180-4 — Secure Hash Standard](https://csrc.nist.gov/pubs/fips/180-4/upd1/final)
- [NIST FIPS 186-5 — Digital Signature Standard](https://csrc.nist.gov/pubs/fips/186-5/final)
- [SLSA — Provenance](https://slsa.dev/spec/v1.1/provenance)
- [in-toto Attestation Framework](https://github.com/in-toto/attestation)
- [Sigstore Documentation](https://docs.sigstore.dev/)
- [SPDX Specification](https://spdx.github.io/spdx-spec/)
- [CycloneDX Specification](https://cyclonedx.org/specification/)
