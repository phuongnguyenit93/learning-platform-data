# Kiểm tra dependency trust

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **dependency trust** trong kiến trúc phần mềm và phân biệt kiểm tra tính toàn vẹn, nguồn gốc, danh tính nhà phát hành, quyền sử dụng, lỗ hổng đã biết và độ an toàn của hành vi thực tế.
2. Lập **trust policy** cho dependency trực tiếp, gián tiếp, build-time, runtime, container base image, plugin và công cụ CI, dựa trên ranh giới tin cậy và mức đặc quyền chúng có thể đạt tới.
3. Kiểm chứng đúng thành phần, phiên bản, digest, nguồn phân phối, chữ ký/attestation và thông tin build provenance; hiểu giới hạn của **lockfile, checksum, SBOM, chữ ký, SLSA** và việc chỉ quét CVE.
4. Thiết kế cổng xác minh trong quá trình thêm dependency, build, ký/phát hành artifact và triển khai, đồng thời phân biệt **PASS, FAIL, UNKNOWN** khi thiếu bằng chứng.
5. Nhận diện và thử các kịch bản như **dependency confusion, typosquatting, package takeover, compromised maintainer, artifact substitution, poisoned build tool** và cấu hình registry thiếu an toàn.
6. Chứng minh các kiểm soát theo **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi an toàn**, giảm bề mặt tấn công và xử lý ngoại lệ có thời hạn.

## 1. Vì sao “dùng dependency phổ biến” chưa đủ để tin cậy?

Một nhóm phát triển ứng dụng ngân hàng nội bộ sử dụng một thư viện tên `ledger-utils`. Ban đầu, dependency nằm trong registry riêng. Một thay đổi cấu hình CI khiến trình quản lý package có thể tìm package cùng tên trên registry công khai. Kẻ tấn công phát hành một phiên bản có số version cao hơn ở registry công khai, rồi lợi dụng quy tắc lựa chọn nguồn để khiến build kéo nhầm package.

Sau đó, một công cụ quét chỉ báo **không có CVE được biết tới**. Kết quả đó không bảo vệ nhóm khỏi việc package có thể chứa mã độc hoặc không phải thành phần họ định sử dụng.

Đây là bản chất của **dependency trust**: quyết định hệ thống nên **tin thành phần nào, từ danh tính/nguồn nào, dưới những giả định và quyền hạn nào**, đồng thời phải có **bằng chứng kiểm tra được** ở mỗi ranh giới nơi phần mềm bên ngoài được đưa vào. Tin cậy không phải thuộc tính nhị phân “thư viện tốt” hay “thư viện xấu”; đó là một **quyết định có phạm vi, thời điểm và bằng chứng**.

Trong module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, “Kiểm tra dependency trust” thuộc lớp **Verification**: chứng minh các giả định bảo mật thực sự đúng trong artifact và môi trường thực tế, theo nguyên tắc đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ, xác định ranh giới tin cậy và giảm bề mặt tấn công.

### 1.1. Những câu hỏi khác nhau không nên gộp vào một “scan passed”

| Câu hỏi | Điều cần xác minh | Ví dụ bằng chứng | Điều bằng chứng **không** tự khẳng định |
| --- | --- | --- | --- |
| **Đúng thành phần?** | Tên, namespace, ecosystem, nguồn tải và phiên bản đúng dự kiến | Manifest/lockfile, registry mapping, package identity | Package không có mã độc |
| **Đúng nội dung?** | Byte của artifact không bị thay giữa bước kiểm tra và bước dùng | Digest, checksum, kiểm tra tại đích | Nguồn tạo artifact đáng tin |
| **Ai phát hành?** | Chữ ký hợp lệ và signer thuộc trust policy | Signature/attestation với identity hoặc key được phê duyệt | Signer không bị xâm phạm |
| **Build thế nào?** | Quy trình, workflow, mã nguồn và tham số build theo provenance | Attestation có chủ thể và digest được xác minh | Build pipeline không có lỗi hoặc không có dependency khác nguy hiểm |
| **Có lỗ hổng đã biết?** | Advisory khớp package/version và điều kiện ảnh hưởng | Vulnerability scan, vendor advisory | Không tồn tại lỗ hổng chưa công bố |
| **Có quyền hợp lý?** | Dependency có khả năng làm gì trong build/runtime | CI token/IAM policy, sandbox, egress controls | Code không thể gây hại trong phạm vi quyền được cấp |
| **Đã dùng đúng bản?** | Artifact kiểm tra là artifact deploy | Image digest, SBOM gắn digest, deployment inventory | Hệ thống không có route bypass hay sai cấu hình khác |

**Cần kết hợp nhiều bằng chứng độc lập.** Một hash đúng chỉ chứng minh dữ liệu khớp giá trị hash kỳ vọng; nếu chính giá trị hash bị thay từ cùng nguồn không tin cậy, điều đó chưa giúp kiểm chứng nguồn gốc.

### 1.2. Dependency là một quan hệ tin cậy

Khi đưa một thư viện vào ứng dụng, ta đưa vào cả:

- **Mã thực thi**: hàm có thể chạy trong process với quyền của ứng dụng.
- **Dependency gián tiếp**: các package được thư viện đó kéo vào.
- **Hành vi cài đặt/build**: script, plugin, compiler hook hoặc code generation chạy trong CI.
- **Kênh cập nhật**: registry, maintainer, repository, mirror, khóa ký và chính sách version.
- **Dữ liệu và hệ thống tiếp cận**: input, secrets, filesystem, network, IAM, bộ nhớ, audit.

Một package nhỏ chạy trong bước `install` của pipeline có quyền đọc secret phát hành có thể tạo rủi ro nghiêm trọng hơn một thư viện lớn chỉ đọc dữ liệu công khai trong môi trường sandbox không có mạng.

## 2. Xây dựng mô hình đe dọa theo đường đi của dependency

### 2.1. Luồng từ nguồn đến production

```mermaid
flowchart LR
    D["Developer / dependency request"] --> M["Manifest + lockfile"]
    R["Registry / Git / vendor release"] --> DL["Download / mirror"]
    M --> DL
    DL --> B["Isolated build"]
    B --> A["Artifact + SBOM + provenance"]
    A --> K["Sign / publish"]
    K --> C["Deploy admission"]
    C --> P["Running workload"]
    V["Advisory / policy / trust roots"] --> DL
    V --> K
    V --> C
    P --> I["Runtime inventory"]
```

Đặt các **trust boundaries** tại điểm developer lựa chọn nguồn, máy build tải dependency, CI thực thi mã ngoài, artifact chuyển sang registry, cluster nhận image và ứng dụng nạp thư viện lúc chạy. Mỗi cạnh là nơi một giả định có thể bị phá vỡ.

### 2.2. Tác nhân và kịch bản cần xét

| Kịch bản | Điều kiện thường gặp | Điều cần ngăn hoặc phát hiện |
| --- | --- | --- |
| **Dependency confusion** | Tên package nội bộ và công khai trùng, resolver ưu tiên sai nguồn | Không tải package nội bộ từ nguồn công khai |
| **Typosquatting / name impersonation** | Tên gần giống package chính thức, namespace không kiểm tra | Nhận ra component identity khác dự kiến |
| **Package hoặc maintainer takeover** | Quyền publish/maintainer bị chiếm | Không tự tin một artifact mới chỉ vì đúng tên |
| **Registry/mirror bị thay artifact** | Byte không khớp digest hoặc signature | Phát hiện substitution và dừng sử dụng |
| **Poisoned dependency update** | Constraint quá rộng, update tự động ngoài review | Không nhận version không được duyệt |
| **Build-script execution** | Package chạy post-install script hoặc plugin trong CI | Giới hạn đặc quyền, secrets và khả năng truy cập mạng |
| **Compromised CI** | Pipeline dùng token phát hành rộng, có workflow không tin cậy | Không tin provenance do workflow không được phê duyệt |
| **Artifact swap sau kiểm tra** | Kiểm tra tag nhưng deploy tag trỏ digest khác | Xác minh cùng digest tại build, publish và deploy |
| **Runtime dynamic loading** | Ứng dụng tải plugin/module ngoài artifact đã quét | Kiểm soát danh sách nguồn và xác minh lúc nạp |
| **Advisory bị thiếu hoặc lỗi cập nhật** | Scan không chạy, feed cũ hoặc thiếu hệ sinh thái | Không biến trạng thái thiếu dữ liệu thành “an toàn” |

Không cần giả định mọi dependency đã bị tấn công. Mô hình đe dọa giúp chọn biện pháp phù hợp **tài sản, quyền truy cập và khả năng khai thác**, tránh kiểm soát hình thức.

### 2.3. Ví dụ security invariants

Đối với dịch vụ thanh toán:

1. Chỉ dependency thuộc **ecosystem, namespace và registry được phê duyệt** mới được resolve cho build production.
2. Artifact thực thi ở production phải khớp **digest đã được kiểm tra và chấp thuận**, không dùng tag thay thế sau kiểm tra.
3. Các build tool từ PR bên ngoài không được đọc secret ký phát hành hoặc có quyền deploy production.
4. Dependency mới hoặc nâng cấp có rủi ro cao phải qua review và không âm thầm vượt policy khi scanner lỗi.
5. Thao tác runtime vẫn chịu authorization, ít đặc quyền và cô lập mạng, kể cả khi một thư viện được xem là đáng tin.
6. Có thể truy xuất từ một workload đang chạy tới artifact, build và danh mục dependency tương ứng.

Đó là **điều phải đúng**, không chỉ là việc “đã cài scanner”.

## 3. Kiểm kê định danh dependency và độ phủ của việc kiểm tra

### 3.1. Đọc ba lớp khác nhau: khai báo, đóng gói, triển khai

| Lớp | Nguồn thường gặp | Điều cần xác minh |
| --- | --- | --- |
| **Source declaration** | Manifest, lockfile, dependency graph | Tên, ecosystem, direct/transitive, constraint, nguồn tải |
| **Built artifact** | Binary, package archive, container image, SBOM | Thành phần thực sự được đóng gói, kiến trúc CPU, build inputs, digest |
| **Deployed workload** | Deployment manifest, image digest, runtime inventory | Chính xác artifact nào đang chạy, môi trường/vùng/owner nào |

Một lockfile chuẩn có thể ghim phiên bản và checksum, nhưng **không chứng minh container đang chạy được tạo từ lockfile đó**. Một SBOM có nhiều thành phần cũng chưa chắc đã đầy đủ nếu quá trình đóng gói đưa thêm binary hoặc tải plugin lúc chạy.

### 3.2. Direct, transitive, build-time, runtime và dynamic

- **Direct dependency:** được khai báo trực tiếp; dễ review nhưng vẫn có thể tải các package gián tiếp.
- **Transitive dependency:** cần đọc toàn dependency graph để tìm nguồn nâng cấp và phạm vi tác động.
- **Build-time tool/plugin:** thường thực thi trong môi trường CI có credential, mạng và quyền phát hành; phải tách quyền.
- **Runtime library/OS package:** tồn tại trong image, package do distro vá khác upstream, có thể ảnh hưởng production.
- **Dynamic dependency/plugin:** được tải tại startup hoặc runtime; không nhất thiết xuất hiện trong SBOM của image gốc.
- **Vendored/bundled code:** mã được copy hoặc nhúng vào binary; scanner dựa vào manifest có thể không nhận ra.

**Tiêu chí kiểm chứng:** đo tỷ lệ artifact production có inventory với định danh và nguồn đủ để đối chiếu, cùng danh sách thành phần **chưa xác định**. “Không quét được” phải hiển thị `UNKNOWN`, không phải `PASS`.

### 3.3. Package identity không chỉ là tên hiển thị

Khi so sánh với allowlist, cần đủ thông tin:

```text
component_identity = {
  ecosystem: "maven",
  namespace: "org.example",
  name: "report-client",
  version: "2.4.1",
  registry: "https://packages.example.invalid/maven",
  artifact_digest: "sha256:...exact-content..."
}
```

Bản ghi là ví dụ, không mô tả package hoặc registry thực. **Namespace và registry** phải được diễn giải đúng theo hệ sinh thái. Chẳng hạn, hai package cùng tên nhưng nằm ở hai registry khác nhau không nhất thiết là cùng bên phát hành.

Purl (Package URL) có ích để biểu diễn định danh thành phần theo hệ sinh thái, nhưng **purl không tự xác thực nhà phát hành**. Cần kiểm tra policy về nguồn và signer riêng. Với package hệ điều hành, dùng thông tin distro, release và revision thực tế thay vì suy luận từ version upstream.

## 4. Xác minh nguồn phân phối và quyết định dependency được phép dùng

### 4.1. Trust policy cần cụ thể và kiểm thử được

Ví dụ chính sách cấp ứng dụng:

| Thành phần | Nguồn được phép | Điều kiện bổ sung |
| --- | --- | --- |
| Package nội bộ `org.example:*` | Registry riêng đã xác thực | Không fallback sang registry công khai |
| Package bên ngoài | Registry hoặc mirror được phê duyệt | Review tên/namespace; lockfile; đánh giá rủi ro |
| Build plugin | Danh sách plugin được review, version/digest cố định | Sandbox CI, không dùng token phát hành rộng |
| Container base image | Registry được cho phép và digest đã kiểm tra | Quét OS, policy về provenance và cập nhật |
| Runtime plugin | Kênh tải/nạp đã được phê duyệt, có xác minh | Signature/digest policy tại thời điểm nạp |

Quy tắc `allow all public packages` không giúp giảm rủi ro giả mạo tên. Nhưng một allowlist “chỉ package phổ biến” cũng chưa đủ: package phổ biến có thể bị chiếm quyền hoặc phát hành bản độc hại.

### 4.2. Chống dependency confusion tại nguồn

Với package nội bộ, cần:

1. Cấu hình **namespace/scope** gắn với registry tổ chức, không để resolver tự tìm package cùng tên trên Internet.
2. Xác định rõ thứ tự registry và hành vi **không fallback** khi registry nội bộ không hoạt động.
3. Giới hạn publish trong registry nội bộ theo danh tính và phân quyền; audit việc thay package.
4. Cố định phiên bản/digest theo lockfile khi hệ sinh thái cho phép và verify integrity metadata.
5. Kiểm thử mô phỏng: khi private registry không trả kết quả, build **thất bại có cảnh báo** chứ không tự tải từ nguồn khác.

Đăng ký trước tên package tương tự trên registry công khai đôi khi là một lớp phụ, nhưng **không thay thế cấu hình nguồn đúng và policy fail-safe**.

### 4.3. Cảnh báo khi cập nhật tự động

Một pull request nâng dependency do bot tạo không tự đáng tin hơn PR thủ công. Nên xem:

- Tên package, namespace, registry, maintainer hoặc chủ thể phát hành có thay đổi không.
- Release có thêm install scripts, native binaries, quyền network hoặc dependencies mới không.
- Delta của dependency tree và khả năng ảnh hưởng ABI/API.
- Advisory và dấu hiệu bất thường trong phiên bản/phát hành.
- Artifact digest, chữ ký/provenance và tình trạng kiểm thử.

Có thể tự động hóa nhiều bước để giảm chi phí review; nhưng **bước auto-merge không nên bỏ qua rule chặn rủi ro** hoặc cấp quyền phát hành chỉ vì nguồn đề xuất là bot.

## 5. Kiểm tra integrity: checksum, lockfile, digest

### 5.1. Checksum trả lời một câu hỏi hẹp

Giả sử kỳ vọng archive có digest `H_expected`. Khi tải về, hệ thống tính `H_downloaded` và so sánh. Nếu bằng nhau với hàm hash phù hợp, byte của archive khớp giá trị kỳ vọng.

```text
verify_integrity(downloaded_artifact, expected_digest):
    actual = SHA256(downloaded_artifact)
    return constant_time_equal(actual, expected_digest)
```

Đây là pseudocode minh họa. **Nơi lấy expected digest phải đáng tin**: nếu attacker sửa cùng lúc archive và checksum lưu trên cùng một trang bị chiếm quyền, so sánh vẫn PASS nhưng không chứng minh đúng nhà phát hành hoặc mã vô hại.

Một digest cũng không nói **ai tạo** artifact, **workflow build** nào dùng và **package có hành vi an toàn** hay không. Nó là nền tảng để gắn chứng cứ vào đúng byte, không phải kết luận cuối về an toàn.

### 5.2. Lockfile phải được kiểm tra và được dùng thật

Một quá trình build đáng tin cần:

- Có lockfile và cơ chế install **không tự ghi lại lockfile** trong job release, khi hệ sinh thái hỗ trợ.
- Kiểm soát PR thay đổi lockfile; nhận diện package mới, version, nguồn tải và transitive deps mới.
- Bật cơ chế integrity check của package manager theo khả năng hệ sinh thái.
- Xử lý cache: không dùng cache làm lý do bỏ xác minh; cache key/metadata gắn artifact đúng.
- Kiểm tra binary hoặc image sau build, không chỉ tin manifest và lockfile.
- Bảo vệ source revision, build config và dependency resolution inputs khỏi sửa đổi trái quyền.

Lệnh cài đặt chính xác tùy ecosystem. Một số hệ thống cho phép phiên bản range, lockfile với các hình thức khác nhau; quy trình phải kiểm chứng hành vi resolver thay vì mặc định mọi package manager đều giống nhau.

### 5.3. Tag và mutable references tạo TOCTOU

**Time-of-check-to-time-of-use (TOCTOU)** xảy ra khi artifact được kiểm tra tại thời điểm A nhưng hệ thống sử dụng một nội dung khác tại thời điểm B.

```text
KHÔNG ĐỦ:
  scan image "registry.example/app:stable"      # stable đang trỏ digest A
  deploy image "registry.example/app:stable"    # stable có thể đã trỏ digest B

NÊN:
  resolve image tag -> digest A
  verify SBOM/signature/provenance/scan đối với digest A
  deploy image by digest A
  kiểm chứng workload đang chạy digest A
```

Không dùng cú pháp minh họa làm lệnh deploy thực tế. Khi artifact được sao chép qua nhiều registry, cần bảo đảm digest/định danh được liên kết đúng sau thao tác chuyển và kiểm tra tại điểm nhận.

## 6. Chữ ký và attestation: đúng người ký, đúng artifact, đúng chính sách

### 6.1. Verify signature có ba phần

Một chữ ký mật mã thường cung cấp bằng chứng rằng một khóa/identity ký vào nội dung được tham chiếu. Để quyết định tin, hệ thống phải kiểm tra:

1. **Signature verification:** chữ ký hợp lệ trên đúng byte hoặc digest và thuật toán/chế độ kiểm tra phù hợp.
2. **Signer identity / trust root:** khóa/chứng chỉ/danh tính có thuộc tập người được phép phát hành đúng loại artifact không.
3. **Policy binding:** signer đó có được phép ký **artifact này, repository này, workflow này, môi trường này** hay không.

Ví dụ, “signature hợp lệ” với khóa do attacker tự sinh không đủ. Một certificate hợp lệ nhưng chỉ thuộc tài khoản không có quyền release production cũng không đáp ứng policy.

### 6.2. Provenance và attestation trả lời câu hỏi khác

**Build provenance** ghi nhận nguồn, quy trình và đầu ra build theo một dạng có cấu trúc. Một attestation có thể chứa subject digest, builder identity, source revision, workflow và các tham số liên quan.

Ví dụ dữ liệu chính sách tham khảo:

```yaml
# Pseudocode YAML để diễn đạt tiêu chí, không phải định dạng SLSA/in-toto chuẩn.
artifact:
  digest: "sha256:APPROVED_DIGEST"
required_provenance:
  subject_digest_equals_deployed_digest: true
  builder_identity: "approved-ci-builder"
  source_repository: "org.example/report-service"
  source_revision_verified: true
  workflow_reference: "release-workflow"
required_signature:
  identity_in_release_allowlist: true
decision_on_missing_attestation: "UNKNOWN_BLOCK_FOR_PRODUCTION"
```

**SLSA** cung cấp mô hình và yêu cầu giúp đánh giá mức bảo đảm của nguồn/build/provenance. Việc sử dụng tuyên bố “đạt SLSA” phải gắn với phạm vi và mức bảo đảm có chứng cứ; không coi một chuỗi trường tự khai là chứng nhận. Các định dạng và workflow liên quan có thể thay đổi theo phiên bản công cụ; khi triển khai, dùng schema và verifier chính thức của hệ thống được chọn.

**In-toto** và những cơ chế attestation tương tự cho phép gắn các xác nhận có cấu trúc với artifact và bước của chuỗi cung ứng, nhưng mức độ tin cậy phụ thuộc vào người tạo bằng chứng, khóa/danh tính ký và chính sách kiểm tra.

### 6.3. Những giới hạn quan trọng

- Chữ ký chỉ đúng nếu **root of trust** và quyền của signer được kiểm soát; khóa bị đánh cắp hoặc tài khoản phát hành bị chiếm vẫn tạo chữ ký hợp lệ.
- Provenance do **cùng một tiến trình không tin cậy tự khai** có giá trị hạn chế, trừ khi có cơ chế bảo vệ sự xác nhận theo yêu cầu đã định.
- SBOM ghi “có thành phần X”, không tự khẳng định **đầu ra build thực sự chứa đúng những byte** được kiểm tra nếu không ràng buộc.
- Transparency log có thể hỗ trợ khả năng kiểm toán việc ký/phát hành khi được tích hợp và kiểm tra đúng, nhưng không tự bảo đảm gói mã vô hại.
- Một thư viện đúng nguồn, đúng chữ ký và không có CVE vẫn có thể chứa backdoor từ maintainer bị xâm phạm hoặc lỗi chưa được công bố.

**Kết luận thực hành:** xác minh identity + artifact + build provenance, rồi **giới hạn quyền khi chạy và kiểm thử hành vi** để không biến một chữ ký thành điểm tin cậy tuyệt đối.

## 7. SBOM, vulnerability và mức độ “đáng tin” là ba lớp khác nhau

### 7.1. Vai trò của SBOM

SBOM là **danh mục thành phần** có thể giúp trả lời phần mềm được cấu tạo từ những gì. Các định dạng như SPDX và CycloneDX được dùng cho nhiều mục đích inventory và chia sẻ dữ liệu chuỗi cung ứng.

Khi dùng SBOM để kiểm tra dependency trust, cần xác nhận:

- SBOM gắn với **đúng artifact digest** được phát hành/triển khai.
- Cách sinh SBOM có đủ độ phủ runtime, transitive, base image, plugin và vendored component quan trọng.
- Component identity có ecosystem, version và nguồn để so sánh policy.
- SBOM được bảo vệ tính toàn vẹn và được tạo bởi quy trình đáng tin phù hợp.
- Phần **không thể xác định** được hiển thị, không bị bỏ khỏi số liệu độ phủ.

SBOM hoàn chỉnh về mặt cấu trúc vẫn có thể sai hoặc thiếu nếu công cụ tạo SBOM chỉ đọc manifest, trong khi giai đoạn build đưa thêm binary khác vào image.

### 7.2. Vulnerability scanning là một bước, không phải toàn bộ verification

Quét CVE/advisory giúp biết **lỗ hổng đã được công bố** liên quan đến thành phần và phiên bản. Nhưng nó không tự phát hiện:

- Package giả mạo tên khác nhưng chưa có advisory.
- Build artifact bị hoán đổi hoặc ký bởi signer không được phép.
- Install script độc hại mới được phát hành mà chưa có CVE.
- Quyền CI quá rộng hoặc đường đọc secret.
- Lỗ hổng logic ở cách ứng dụng sử dụng thư viện.
- Thành phần không hiện diện trong inventory hoặc không được scanner hỗ trợ.

Vì vậy, việc quét lỗ hổng và kiểm tra dependency trust **bổ sung cho nhau**: quét lỗ hổng xác định một lớp rủi ro; kiểm tra trust xác định nguồn, tính toàn vẹn, danh tính phát hành, đường đi build và quyền cho phép.

### 7.3. Khi có advisory, phải xét phạm vi ảnh hưởng thật

Không kết luận “bị ảnh hưởng” chỉ dựa vào tên package. Đối chiếu ecosystem, version/affected range, distro backport, cấu hình, feature, reachability và artifact đang chạy. Ngược lại, việc không thấy mã dễ tổn thương trong trace không chứng minh nó không bao giờ có thể bị gọi.

Có thể dùng kết quả VEX/“not affected” nếu đi kèm bằng chứng phù hợp và đánh giá lại khi điều kiện thay đổi; không dùng VEX như nhãn miễn trừ vĩnh viễn.

## 8. Kiểm soát đặc quyền của dependency trong build và runtime

### 8.1. Build-time dependency thường có quyền mạnh

Một số package manager và công cụ build cho phép chạy install hooks, codegen hoặc plugin. Khi CI chạy với quyền đọc secrets và publish artifact, dependency được thực thi trong CI có thể có khả năng tác động toàn chuỗi cung ứng.

Các kiểm soát quan trọng:

1. **Tách build không tin cậy và release đáng tin**: PR từ nguồn ngoài không có quyền truy cập secret phát hành hoặc credential production.
2. **Giới hạn network egress** trong bước build/scan theo yêu cầu thực tế.
3. **Token ngắn hạn, scope tối thiểu**, tách quyền read registry với quyền publish và ký.
4. **Không tự chạy script không cần thiết** khi package được cài; nếu buộc chạy, phải qua review, sandbox và ghi nhận side effects.
5. **Quyền runner và filesystem tối thiểu**, tránh mount khóa riêng hoặc toàn bộ workspace bí mật.
6. **Isolation và cleanup** giữa job, không để cache hoặc artifact untrusted ghi vào bước release sau.
7. **Provenance đáng tin** chỉ được phát hành từ workflow có quyền và cấu hình được bảo vệ.

Một package chạy trong build không cần xuất hiện trong image production vẫn có thể gây sự cố chuỗi cung ứng.

### 8.2. Dependency ở runtime: giới hạn blast radius

Dù dependency đúng nguồn, process có thể bị khai thác qua input do người dùng cung cấp. Vì vậy:

| Quyền/tài sản | Biện pháp phòng vệ |
| --- | --- |
| Secrets | Chỉ inject credential cần thiết; không để thư viện phụ trợ có secret không liên quan |
| File system | Read-only root filesystem khi phù hợp; phân quyền file/volume theo nhiệm vụ |
| Network | Egress allowlist hoặc deny theo scope; không cho workload tự do vào control plane |
| Data access | Service account ít quyền; xác thực và authorization theo resource/tenant |
| Executable surface | Tắt plugin/feature không dùng, hạn chế dynamic loading |
| Resource limits | CPU/memory/timeouts/quota giảm tác động khi dependency lỗi hoặc bị lạm dụng |
| Audit | Ghi reason code/operation ID phù hợp, không ghi credentials và payload nhạy cảm |

**Phòng vệ chiều sâu** nghĩa là khi một dependency trở thành không đáng tin, hệ thống vẫn có những rào cản khác hạn chế khả năng truy cập và hậu quả.

## 9. Cổng kiểm tra dependency trust trong CI/CD

### 9.1. Cổng tại bốn thời điểm

| Thời điểm | Kiểm tra trọng tâm | Ví dụ điều kiện dừng |
| --- | --- | --- |
| **Thêm/nâng dependency** | Nguồn/namespace đúng, lockfile, maintainer/source change, transitive impact | Package mới từ registry không cho phép |
| **Build** | Resolve pinning/integrity, quyền install scripts, SBOM, quét dependency/OS | Không thể kiểm chứng byte hoặc danh tính package trong phạm vi bắt buộc |
| **Publish/release** | Provenance, signer, digest, quyền ký, bản quét gắn artifact | Signature hoặc attestation không khớp digest release |
| **Deploy/runtime** | Image digest được phê duyệt, policy admission, inventory workload | Tag chỉ tới digest khác bản được kiểm tra hoặc thiếu bằng chứng bắt buộc |

Các cổng nên kết nối bằng **digest**. Nếu một bước kiểm tra package ở version A nhưng image chứa version B, điều kiện “đã quét” không còn đúng với artifact đang phát hành.

### 9.2. Mô hình kết quả PASS / FAIL / UNKNOWN

Một verifier tốt phân biệt:

- **PASS**: có bằng chứng hợp lệ chứng minh điều kiện policy đã đặt.
- **FAIL**: bằng chứng cho thấy điều kiện không đạt; ví dụ digest mismatch hoặc signer không được phép.
- **UNKNOWN**: thiếu hoặc không thể xác minh bằng chứng; ví dụ registry timeout, feed không cập nhật, verifier không hỗ trợ loại artifact hoặc hệ thống attestation không khả dụng.

**UNKNOWN không phải PASS.** Với dependency có thể chạy trong production hoặc build có quyền cao, hành vi an toàn thường là chặn cổng/giới hạn chức năng và yêu cầu xử lý hoặc ngoại lệ có phê duyệt. Với môi trường ít rủi ro hơn, có thể cho phép tiếp tục một bước giới hạn nhưng phải lưu điều kiện và không ghi nhầm “đã xác minh”.

### 9.3. Ví dụ policy kiểm tra trung lập công cụ

```text
verify_dependency_or_artifact(candidate, context):
    identity = resolve_package_or_image_identity(candidate)
    if identity is UNKNOWN:
        return UNKNOWN("Không xác định được nguồn/định danh")

    if not source_allowlisted(identity, context):
        return FAIL("Registry/namespace không được phê duyệt")

    if not pinned_and_integrity_verified(candidate):
        return FAIL("Không khớp digest hoặc thiếu kiểm soát pinning bắt buộc")

    if context.requires_signed_provenance:
        attestation = fetch_and_verify_attestation(candidate.digest)
        if attestation is UNAVAILABLE:
            return UNKNOWN("Không thể kiểm chứng provenance")
        if not signer_and_builder_authorized(attestation, context):
            return FAIL("Signer/builder không thuộc chính sách")
        if attestation.subject_digest != candidate.digest:
            return FAIL("Attestation không thuộc artifact này")

    inventory = identify_components_in_artifact(candidate)
    if inventory.required_coverage_incomplete:
        return UNKNOWN("Không đủ độ phủ thành phần")

    risk = evaluate_known_findings_and_runtime_privileges(candidate, context)
    if risk.violates_release_policy:
        return FAIL("Rủi ro chưa xử lý vượt release gate")

    return PASS("Các điều kiện được kiểm chứng trong scope đã xác định")
```

Đây là pseudocode và **không định nghĩa chính sách chung cho mọi tổ chức**. Có thể có những dependency không hỗ trợ signature/provenance, khi đó policy cần nêu rõ loại bằng chứng thay thế được chấp nhận và ai có quyền quyết định.

### 9.4. Không để CI tự qua cổng khi verifier lỗi

Tình huống cần thiết kế trước:

- Package registry không trả kết quả.
- Bản quét thiếu dữ liệu hoặc feed advisory quá cũ.
- Dịch vụ khóa ký/trust root không sẵn sàng.
- Công cụ không parse được SBOM hoặc attestation.
- CI runner lỗi nhưng script vẫn trả exit code 0.
- Một job kiểm tra bị `continue-on-error` hoặc cấu hình không bắt buộc.
- Nhánh không đáng tin thay đổi chính policy/CI workflow để tắt xác minh.

Cần **bảo vệ chính file pipeline và policy**, phân quyền thay đổi, yêu cầu review phù hợp và ghi lại kết quả của từng cổng. Không gộp “scanner không chạy” thành “scanner không tìm thấy vấn đề”.

## 10. Ví dụ kiểm chứng từng bước với một dependency nhạy cảm

### 10.1. Bối cảnh

Dịch vụ `payment-api` sắp thêm thư viện `pay-gateway-sdk` từ một nguồn bên ngoài. SDK được gọi với credential của nhà cung cấp thanh toán và xử lý dữ liệu giao dịch. Nhóm đề xuất “có 10.000 sao trên repository và quét CVE không báo gì nên cho phép auto-merge”.

Đây không phải bằng chứng đủ, vì thành phần có quyền truy cập quan trọng, phụ thuộc vào nhà phát hành, kênh cập nhật và các package gián tiếp.

### 10.2. Kế hoạch kiểm tra

| Bước | Hành động | Bằng chứng cần lưu |
| --- | --- | --- |
| **1. Danh tính** | Xác định ecosystem, namespace, maintainer và registry kỳ vọng | Package identity, repository/vendor reference |
| **2. Nguồn** | Kiểm tra registry mapping, quyền publish và thay đổi chủ thể phát hành | Policy source và lịch sử phát hành liên quan |
| **3. Phiên bản** | Chọn version rõ, cập nhật lockfile và dependency graph | Manifest/lockfile diff, transitive inventory |
| **4. Integrity** | Verify checksum/digest trên artifact tải về | Digest kỳ vọng và digest artifact |
| **5. Provenance** | Kiểm chứng signature/attestation nếu policy yêu cầu và hệ sinh thái hỗ trợ | Signer/builder identity, subject digest |
| **6. Nội dung/khả năng** | Review install scripts, network endpoints, quyền/secret | Behavior review, CI sandbox policy, permission map |
| **7. Vulnerability** | Match advisory và điều kiện ảnh hưởng, không chỉ CVSS | Kết quả scan gắn version/artifact |
| **8. Build** | Build với runner quyền hẹp, xuất SBOM gắn digest | Artifact digest, SBOM, log kiểm tra |
| **9. Test** | Test chính sách phân quyền, xử lý lỗi SDK, timeout, dữ liệu nhạy cảm | Positive/negative/failure tests |
| **10. Release** | Kiểm chứng image được ký/phê duyệt và chạy đúng digest | Admission result, deployment inventory |

### 10.3. Giới hạn quyền SDK

Dù SDK là package hợp lệ, nó vẫn chạy trong process của service. Thiết kế:

- Không cấp credential quản trị hệ thống nếu chỉ cần tạo giao dịch trong phạm vi service.
- Không gửi raw token hoặc dữ liệu thẻ vào log do SDK tự sinh.
- Giới hạn network egress đến endpoint cần thiết, qua kết nối được xác minh.
- Dùng config mặc định an toàn và xác minh hành vi retry không nhân đôi thanh toán.
- Kiểm tra timeout và response không xác định; không tự cho phép hoặc tạo side effect mới khi dữ liệu thiếu.
- Theo dõi hành vi truy cập khác thường và cập nhật dependency có kiểm soát.

**Kết luận ví dụ:** dependency trust verification giảm xác suất đưa thành phần sai hoặc bị thay vào hệ thống; **runtime authorization và least privilege** giảm hậu quả nếu SDK vẫn có lỗi.

## 11. Ma trận kiểm thử để chứng minh trust policy đang thực thi

### 11.1. Negative tests phải cố làm hỏng giả định

| Kịch bản thử nghiệm | Kỳ vọng |
| --- | --- |
| Package nội bộ vắng mặt ở private registry nhưng có package cùng tên trên public registry | Build thất bại; không fallback công khai |
| Package gần giống tên hợp lệ xuất hiện trong manifest | Review/policy phát hiện identity khác |
| Archive thay đổi một byte sau khi lockfile ghi checksum | Integrity verification FAIL |
| Signature hợp lệ nhưng signer không nằm trong allowlist | Trust policy FAIL |
| Signature ký cho digest A nhưng deploy digest B | Admission FAIL |
| Provenance thiếu subject digest hoặc source revision cần thiết | UNKNOWN/FAIL theo gate; không PASS |
| Attestation tự khai builder không được ủy quyền | Không xem là provenance đáng tin |
| Chạy install script không được phép trong build | Bị chặn/cô lập; không truy cập được secret release |
| Một package gián tiếp mới được kéo vào | Được nhận diện trong dependency graph/SBOM |
| Image chứa thư viện vendored không nằm trong manifest | Inventory báo thiếu hoặc công cụ phân tích artifact phát hiện |
| Dependency không có advisory nhưng registry nguồn thay đổi | Kích hoạt source trust review, không chỉ nhìn CVE |
| Scanner timeout hoặc feed quá cũ | Trạng thái UNKNOWN, alert, không tự cho qua cổng bắt buộc |
| CI policy bị sửa từ PR không tin cậy | Bảo vệ workflow/policy chặn thay đổi trái thẩm quyền |
| Tag image bị retarget sau khi scan | Deploy theo digest đã duyệt; phát hiện mismatch |
| Runtime tải plugin chưa nằm trong image | Kiểm chứng danh tính/digest tại điểm nạp hoặc bị từ chối |
| Quyền service bị mở rộng sau dependency upgrade | Permission diff bị review và kiểm thử |
| Rollback production về image cũ | Re-evaluate theo advisory/policy hiện tại, không mặc định tin bản cũ |
| Job phát hành không thể xác minh root of trust | Chặn ký/phát hành hoặc theo ngoại lệ được phê duyệt |

### 11.2. Fault injection và độ bền của quy trình

Thử trong môi trường được kiểm soát bằng **gói, khóa, digest và registry giả lập**:

1. Cho registry riêng trả lỗi tạm thời, quan sát resolver có tự chuyển sang nguồn khác hay không.
2. Tạo artifact giả có digest khác kỳ vọng, kiểm tra cổng build và deploy đều từ chối.
3. Cho signer identity thay đổi hoặc metadata attestation mất một trường bắt buộc.
4. Ngắt feed advisory, kiểm tra freshness alert và trạng thái `UNKNOWN`.
5. Mô phỏng workflow PR không đáng tin, xác nhận không có secret publish/release.
6. Cập nhật tag sau scan, kiểm tra admission vẫn dùng artifact digest được chấp thuận.
7. Chạy canary với quyền dịch vụ tối thiểu, thử các hành động trái phạm vi trên filesystem và mạng.

Không dùng mã độc hoặc package độc hại thật trong môi trường production để “chứng minh” policy. Dùng artifact giả lập vô hại và có phạm vi rõ.

### 11.3. Điều kiện PASS cần phù hợp phạm vi

Một kết quả có thể ghi:

```yaml
# Record minh họa, không phải định dạng policy engine bắt buộc.
verification_id: deptrust-006-demo
decision: PASS
scope:
  service: payment-api
  environment: staging
  artifact_digest: "sha256:EXAMPLE_ONLY"
verified_controls:
  - package_source_policy
  - lockfile_integrity
  - approved_builder_identity
  - artifact_bound_sbom
  - dependency_advisory_check
  - ci_least_privilege
limitations:
  - "Chưa kiểm tra dynamic plugin ngoài artifact"
  - "Chưa kiểm chứng đường production failover"
next_gate:
  production_release_requires: ["plugin_policy", "production_admission"]
```

**PASS ở staging** không tự chứng minh **PASS ở production**, đặc biệt khi production dùng builder, registry, credential, base image hoặc đường nạp plugin khác. Nếu còn giới hạn quan trọng, không ghi nhận `PASS` cho scope lớn hơn bằng chứng hiện có.

## 12. Khi kiểm tra thất bại: giảm thiểu và ngoại lệ có kiểm soát

### 12.1. Phân biệt ba nhóm sự cố

| Loại | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Chứng minh FAIL** | Digest mismatch, registry sai, signer không được phép | Không dùng artifact; điều tra thay đổi nguồn/cung ứng |
| **Chứng cứ UNKNOWN** | Registry/attestation service không khả dụng, SBOM thiếu | Dừng hoặc giới hạn release theo policy, điều tra nguồn và bổ sung bằng chứng |
| **Rủi ro đã biết chưa khắc phục** | Dependency cần thiết nhưng không còn bảo trì hoặc chưa có bản vá | Đánh giá exposure/impact, compensating control, owner, hạn và kế hoạch thay thế |

Không coi “cài được” hoặc “test nghiệp vụ PASS” là đủ để vượt một lỗi kiểm tra nguồn gốc hoặc bản phát hành.

### 12.2. Kiểm soát bù có mục tiêu, không phải giấy phép

Nếu một SDK chưa có build provenance theo mức policy mong muốn nhưng nghiệp vụ phải dùng:

- Xác minh nguồn và chữ ký/digest theo phương pháp thay thế có thể kiểm tra.
- Giới hạn quyền CI/runtime, khóa network egress, cô lập vùng thực thi khi phù hợp.
- Đưa package vào registry/mirror được quản lý sau khi kiểm tra và cố định digest.
- Theo dõi thay đổi maintainer/source và quét advisory liên tục.
- Có plan chuyển sang nguồn/bản phát hành đáp ứng chính sách, cùng mốc đánh giá lại.

**Không nên** đặt cờ bỏ toàn bộ verification cho cả pipeline chỉ để đưa một package vào. Nếu mức rủi ro không thể giảm tới ngưỡng cho phép, cần hoãn chức năng hoặc dùng phương án thay thế.

### 12.3. Hồ sơ ngoại lệ

| Trường | Nội dung cần có |
| --- | --- |
| `exception_id` và owner | Ai chịu trách nhiệm và ai chấp thuận rủi ro |
| Package/artifact | Ecosystem, namespace, version, digest, service/môi trường |
| Control gap | Thiếu signature/provenance, publisher không rõ hay policy fail |
| Residual risk | Những cách attack còn khả thi, mức độ ảnh hưởng, blast radius |
| Compensating controls | Cấu hình, scope, bằng chứng đang thực thi |
| Deadline/review date | Ngày hết hạn và mốc đánh giá lại |
| Remediation plan | Bước để loại ngoại lệ, thay package hoặc sửa pipeline |
| Reopen trigger | Advisory mới, publisher đổi, nguồn hỏng, artifact thay, sự cố thực tế |

Người có quyền merge code không tự động có quyền **chấp nhận rủi ro bảo mật cho toàn hệ thống**. Phê duyệt ngoại lệ cần đúng thẩm quyền của tổ chức.

## 13. Tình huống thực hành: một dependency thay đổi nguồn phát hành

### 13.1. Đề bài

Một nền tảng học trực tuyến dùng package nội bộ `grading-core` để tính điểm. Bản ổn định được phát hành từ private registry; build CI đọc manifest và lockfile. Đội phát triển gần đây thêm một public mirror “để tăng độ sẵn sàng”.

Đồng thời, repository của nhóm chuyển sang dùng install script từ một package gián tiếp khi build. Scanner CVE vẫn PASS. Một phiên bản mới phát hành từ public registry có tên `grading-core` và version cao hơn. CI vừa thử nâng dependencies tự động.

Hãy trả lời:

1. Những **trust boundaries** nào bị thay đổi?
2. Ít nhất bốn bằng chứng cần thu để xác minh package được dùng đúng nguồn.
3. Cách kiểm thử để biết hệ thống có nguy cơ dependency confusion.
4. Điều kiện nào cho phép đánh dấu việc kiểm tra là PASS?
5. Phương án xử lý nếu registry nội bộ lỗi trong thời gian release và có áp lực “cứ để fallback”?
6. Làm sao kiểm tra install script không có quyền đọc secret phát hành?

### 13.2. Phân tích tham khảo

**Ranh giới bị thay đổi:** từ “package nội bộ do tổ chức kiểm soát” thành “resolver có thể lựa chọn nguồn công khai”, tăng khả năng package bị thay hoặc giả mạo. Install script tạo thêm ranh giới thực thi mã gián tiếp trong CI, nơi thường có quyền và secrets.

**Bằng chứng cần có:**

- Namespace/scope được ánh xạ với private registry theo chính sách.
- Lockfile ghi đúng nguồn, version và integrity metadata, quá trình build thực sự sử dụng lockfile.
- Artifact/package digest khớp bản được phê duyệt; SBOM/binary gắn với đúng digest.
- Identity của publisher và đường build được kiểm chứng theo khả năng hệ sinh thái.
- Dependency graph cho thấy package gián tiếp nào cung cấp install script, quyền và nguồn thực tế.
- CI execution policy chứng minh untrusted scripts không có quyền đọc secret release.

**Kiểm thử:** tạm làm private registry không khả dụng trong môi trường kiểm soát; tạo giả lập một package cùng tên ở public test registry không phải Internet production; kiểm tra resolver **không** tải từ nguồn công khai. Theo dõi network resolver và attestation build. Không đưa package mã độc thật vào registry công khai để thử.

**Điều kiện PASS:** chỉ khi nguồn, digest, dependency graph, script policy, artifact và build/deploy evidence đều đạt phạm vi review. CVE scan sạch là **một** bằng chứng, chưa đủ.

**Nếu private registry lỗi:** giữ release ở trạng thái chờ hoặc dùng cache/mirror **được quản lý, có xác minh digest và nguồn rõ ràng**, không tự fallback tới bản có cùng tên từ registry khác. Nếu phải dùng một phương án khác, cần xem xét rủi ro và phê duyệt ngoại lệ có phạm vi/thời hạn, không hạ policy toàn hệ thống.

**Bảo vệ secrets:** tách job chạy untrusted script khỏi job ký/phát hành, token đọc tối thiểu, bảo vệ quyền access và environment variables, hạn chế network/FS và kiểm thử bằng credential giả không có giá trị thật.

### 13.3. Câu hỏi mở rộng

Một thư viện có checksum đúng, chữ ký hợp lệ và không có CVE, nhưng danh tính signer vừa được thay sang một tài khoản không nằm trong allowlist release. Có nên cho production deploy không?

**Gợi ý:** không nên coi ba tín hiệu đầu là đủ. Cần xác minh thay đổi quyền sở hữu và identity theo quy trình được phê duyệt; chữ ký của một signer mới vẫn có thể hợp lệ về mặt mật mã nhưng không được **ủy quyền** theo trust policy. Khi chưa xác minh được, ghi `UNKNOWN` hoặc `FAIL` theo điều kiện cụ thể và không âm thầm chấp thuận.

## 14. Mẫu hồ sơ kiểm chứng và tiêu chí đóng

### 14.1. Những chứng cứ tối thiểu cần lưu

Một kết quả dependency trust verification nên liên kết:

- **Artifact:** digest, package set, source revision, build ID, môi trường và owner.
- **Nguồn:** registry/namespace, khóa/trust root, signer/builder identity theo chính sách.
- **Đường xác minh:** log/attestation, SBOM, lockfile diff, kết quả scan và policy version.
- **Thử nghiệm:** positive/negative tests, đặc biệt với package sai nguồn, digest mismatch, signer không được phép và scanner lỗi.
- **Phân loại:** PASS/FAIL/UNKNOWN cùng lý do, giới hạn và điều kiện cần đánh giá lại.
- **Quyết định:** reviewer, người chấp nhận rủi ro nếu có, thời hạn và điều kiện release.
- **Sau deploy:** workload nào đang chạy digest nào; có thành phần ngoài inventory không.

Không đưa credentials, private keys hoặc nội dung source nhạy cảm không cần thiết vào báo cáo scan và audit.

### 14.2. Checklist trước khi chấp nhận dependency trust

- [ ] Có inventory dependency trực tiếp, gián tiếp, build-time, runtime, OS và plugin theo artifact cụ thể.
- [ ] Xác định ecosystem, namespace, registry, version, digest và owner của dependency quan trọng.
- [ ] Tên package nội bộ không thể bị resolve sang nguồn công khai khi private registry lỗi.
- [ ] Lockfile/integrity metadata được review và thực thi đúng trong CI.
- [ ] Byte artifact khớp digest kỳ vọng từ nguồn được phê duyệt; không có khoảng TOCTOU giữa check và deploy.
- [ ] Chữ ký/attestation, khi chính sách yêu cầu, đã được xác minh trên đúng digest và signer/builder được phép.
- [ ] SBOM được liên kết với đúng artifact và có đánh giá khoảng trống inventory.
- [ ] Vulnerability/advisory được đối chiếu đúng package/version/điều kiện ảnh hưởng.
- [ ] Install scripts và build plugins không có quyền đọc secret phát hành ngoài nhiệm vụ; build untrusted được cách ly.
- [ ] Runtime dependency chỉ nhận quyền tối thiểu trên filesystem, network, secrets và dữ liệu.
- [ ] CI/release policy được bảo vệ trước thay đổi trái quyền; lỗi scanner/verifier không biến thành PASS.
- [ ] Có kiểm thử negative cho sai nguồn, sai digest, sai signer, thiếu provenance, feed cũ và image bị thay.
- [ ] Hệ thống deploy kiểm tra đúng image digest được chấp thuận, không chỉ tên tag.
- [ ] Dynamic loading được kiểm soát hoặc ghi nhận rủi ro/đường kiểm chứng riêng.
- [ ] Findings và ngoại lệ có owner, scope, hạn, bằng chứng, residual risk và trigger đánh giá lại.
- [ ] Có thể truy ngược từ production workload tới artifact, SBOM, build và quyết định verification.

## 15. Những sai lầm phổ biến

| Sai lầm | Vì sao chưa đủ | Cách sửa |
| --- | --- | --- |
| “Package có nhiều người dùng nên đáng tin” | Độ phổ biến không xác thực nguồn hoặc ngăn takeover | Kiểm tra publisher/source và change history |
| “Quét CVE sạch là supply chain sạch” | Mã độc mới và package giả chưa chắc có advisory | Kiểm chứng nguồn, digest, signer, quyền và behavior |
| “Checksum khớp nên mã an toàn” | Digest không chứng minh nguồn/intent hoặc absence of malware | Gắn digest với trust source và provenance |
| “Signature valid là được phép” | Signer không được phê duyệt vẫn có thể ký hợp lệ | So signer/builder với policy, subject và scope |
| “SBOM tồn tại nghĩa là đủ thành phần” | SBOM có thể thiếu vendored/dynamic/OS component | Kiểm tra coverage và liên kết digest |
| “Đã scan tag stable” | Tag có thể đổi trước deploy | Verify và deploy theo digest |
| “Private registry lỗi thì fallback public” | Có thể tải package giả cùng tên | Scope registry cố định, fail-safe |
| “Build-time dependency không nằm ở production nên không nguy hiểm” | Script có thể đọc secret CI và sửa artifact | Sandbox job, quyền ít, phân tách release |
| “Có provenance nên build không thể bị chiếm” | Builder hoặc signer có thể bị compromise | Bảo vệ builder, roots, review workflow và kiểm toán |
| “Verifier timeout là PASS để khỏi chặn release” | Mất kiểm soát đúng lúc nguồn không tin cậy | UNKNOWN và cổng có điều kiện rõ |
| “Bản PR được review nhưng production dùng bản khác” | Mất liên kết chứng cứ và artifact | Bind evidence với digest, verify deployment |
| “Dependency đúng nguồn thì không cần runtime isolation” | Trusted code vẫn có lỗi hoặc bị tấn công | Least privilege, network control, authz và quan sát |
| “Ngoại lệ ký một lần dùng mãi mãi” | Rủi ro/publisher/advisory thay đổi | Expiry, review và trigger reopen |

## Kết luận

**Kiểm tra dependency trust** là quá trình chứng minh thành phần được đưa vào hệ thống **đúng danh tính, đúng nguồn, đúng nội dung, đúng quy trình phát hành/build và đúng phạm vi tin cậy**, đồng thời theo dõi những gì thực sự được triển khai. Lockfile, checksum, SBOM, chữ ký, provenance và quét vulnerability đều hữu ích nhưng **không một công cụ nào đủ để thay thế toàn bộ các kiểm soát còn lại**. Khi kết hợp xác minh theo digest, policy nguồn/identity, phân quyền tối thiểu ở CI và runtime, kiểm thử các trường hợp sai nguồn/sai chữ ký và xử lý `UNKNOWN` theo hướng an toàn, đội kỹ thuật có thể giảm rủi ro chuỗi cung ứng mà không biến “dependency đã được chấp thuận” thành đặc quyền tuyệt đối. Đây là cách kiểm chứng thực tế những nguyên tắc mặc định an toàn, phòng vệ chiều sâu, giảm bề mặt tấn công và quản lý ranh giới tin cậy trong kiến trúc phần mềm.
