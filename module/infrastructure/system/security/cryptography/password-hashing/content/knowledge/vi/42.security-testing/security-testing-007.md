# Test dependency vulnerability: kiểm thử lỗ hổng dependency trong hệ thống password hashing

## 1. Vì sao dependency vulnerability ảnh hưởng đến bảo mật mật khẩu?

Một hệ thống password hashing an toàn phụ thuộc vào nhiều thành phần ngoài đoạn code đăng nhập: thư viện Argon2id/bcrypt/scrypt/PBKDF2, runtime, binding native, thư viện mật mã nền, parser định dạng verifier, package manager, build image và pipeline phát hành. Một lỗi trong bất kỳ thành phần nào có thể làm suy yếu việc tạo hoặc xác minh password verifier, gây lộ dữ liệu, bypass xác thực hoặc làm dịch vụ ngừng hoạt động.

Bài **“Test dependency vulnerability”** thuộc chương **Kiểm thử bảo mật** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module tập trung vào cách lưu và xác minh mật khẩu an toàn trước nguy cơ **dò đoán ngoại tuyến**, phân biệt password hashing với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.

Ví dụ, ứng dụng có thể gọi API Argon2id đúng cách nhưng package đang cài có lỗi xử lý input đặc biệt. Hoặc package Python cấp cao không có advisory trực tiếp, nhưng binary wheel của nó liên kết một thư viện native bị ảnh hưởng. Một package có vẻ vô hại trong lockfile cũng có thể kéo theo dependency bắc cầu đã lỗi thời.

> **Nguyên tắc:** Kiểm thử dependency phải xác định chính xác những gì được build và deploy, đối chiếu từng thành phần với advisory đáng tin cậy, đánh giá khả năng khai thác trong cách ứng dụng thực sự sử dụng nó, cập nhật có kiểm soát và xác minh lại hành vi xác thực. Một báo cáo “không có CVE” không tự chứng minh hệ thống an toàn.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Kiểm kê dependency trực tiếp, bắc cầu, native library, runtime và base image của password/auth stack.
2. Đọc lockfile, SBOM và advisory để xác định package/version thực tế.
3. Dùng SCA scanner và vulnerability database để phát hiện package có lỗ hổng đã công bố.
4. Phân biệt affected version, fixed version, vulnerable code path và khả năng khai thác.
5. Ưu tiên xử lý theo mức độ nghiêm trọng, mức độ phơi nhiễm, khả năng reachability và tác động đến xác thực.
6. Phát hiện rủi ro supply chain như typosquatting, dependency confusion, maintainer takeover và artifact bị thay thế.
7. Kiểm tra chữ ký, provenance, checksum, lockfile integrity và nguồn package.
8. Nâng cấp dependency an toàn, kiểm tra tương thích verifier cũ và có kế hoạch rollback.
9. Đặt CI/CD security gate có ngoại lệ minh bạch, thời hạn và owner.
10. Theo dõi dependency trong runtime, container và production artifact.

## 2. Dependency là gì trong hệ thống password hashing?

Dependency là package, thư viện, module, binary hoặc dịch vụ mà ứng dụng dựa vào để build hoặc chạy. Cần phân biệt:

| Nhóm | Ví dụ trong hệ thống xác thực | Vì sao cần kiểm kê |
| --- | --- | --- |
| **Direct dependency** | Package Argon2id/bcrypt, framework auth, thư viện JWT | Ứng dụng khai báo trực tiếp và thường gọi API |
| **Transitive dependency** | Package parser, encoding, helper crypto do thư viện KDF kéo theo | Có thể chứa lỗ hổng dù ứng dụng không khai báo trực tiếp |
| **Native binding/library** | C extension, Rust/C/C++ binding, OpenSSL hoặc thư viện hệ thống | Lỗi memory safety, ABI hoặc crypto implementation có thể ảnh hưởng runtime |
| **Runtime/platform** | Python/Node/JVM, libc, OS crypto provider | Dependency thực thi code hoặc cung cấp primitive bên dưới |
| **Build/test dependency** | Compiler, code generator, test runner, plugin | Có thể tác động source/artifact dù không nằm trong production dependency graph |
| **Container/base image** | OS packages, runtime image, CA bundle | Có thể mang CVE ngoài package manager của ứng dụng |
| **Build action/tooling** | CI action, plugin, package registry client | Có thể sửa artifact, lấy secret hoặc can thiệp pipeline |
| **External service** | KMS, secret manager, identity provider | Không phải package, nhưng là dependency vận hành của password verification |

### 2.1. Direct dependency không phải toàn bộ dependency tree

Ví dụ ứng dụng khai báo package Argon2 binding. Package đó có thể phụ thuộc vào helper package, native extension và thư viện hệ thống. Nếu chỉ đọc file khai báo trực tiếp, bạn có thể bỏ sót thành phần thực sự bị ảnh hưởng.

Một package có thể:

- Được import trực tiếp trong source;
- Chỉ xuất hiện như dependency bắc cầu;
- Chỉ có trong nhóm dev/test/build;
- Được cài từ OS package manager thay vì language package manager;
- Được copy vào container từ stage build;
- Có trong artifact production nhưng không còn trong lockfile hiện tại.

### 2.2. Build dependency và runtime dependency đều có rủi ro

Build dependency có thể không xuất hiện trong production image nhưng vẫn có quyền đọc CI secret, source code và signing credentials. Một package build độc hại có thể sửa artifact trước khi ký. Runtime dependency có thể bị khai thác khi ứng dụng xử lý password hoặc request đăng nhập.

Vì vậy, SCA cần scan cả **source/build environment** lẫn **artifact thực sự deploy**, với chính sách ưu tiên khác nhau theo khả năng tiếp cận và quyền của từng thành phần.

## 3. Threat model cho dependency của password hashing

Dependency vulnerability có thể dẫn tới nhiều tác động khác nhau:

| Tác động | Ví dụ | Hệ quả |
| --- | --- | --- |
| **Authentication bypass** | Lỗi verify/parser khiến candidate sai được chấp nhận | Chiếm tài khoản |
| **Verifier disclosure** | Memory disclosure hoặc debug endpoint lộ encoded hash | Dò mật khẩu ngoại tuyến |
| **Weak cryptographic behavior** | Salt/nonce/randomness bị tạo sai hoặc primitive yếu | Giảm khả năng chống đoán hoặc giả mạo |
| **Timing side channel** | So sánh không constant-time trong code xử lý secret | Rò rỉ thông tin qua thời gian |
| **Denial of service** | Parser/KDF nhận cost bất thường hoặc input gây cấp phát lớn | Cạn CPU/RAM, login outage |
| **Memory corruption** | Native binding có buffer overflow/use-after-free | Crash, code execution hoặc rò dữ liệu |
| **Supply-chain compromise** | Package release bị chiếm quyền | Chạy code tùy ý trong build/runtime |
| **Secret exfiltration** | Install script đọc token/KMS credential | Lộ signing key, pepper hoặc production secret |
| **Integrity failure** | Artifact hoặc dependency bị thay sau scan | Code deploy không còn là code đã kiểm tra |
| **Availability failure** | Bản cập nhật không tương thích ABI/format | Không verify được password, login gián đoạn |

### 3.1. Xác định trust boundary

Với mỗi dependency, hỏi:

- Nó chạy ở build time, test time hay production runtime?
- Nó có xử lý password candidate, encoded verifier, salt, pepper hoặc token không?
- Nó có thể đọc environment variable, filesystem, network hay CI secrets không?
- Nó chạy trong process có quyền đọc credential database hoặc gọi KMS không?
- Input của nó có thể bị người dùng/attacker kiểm soát không?
- Nếu package bị compromise, attacker có thể sửa artifact hay lấy signing credentials không?

Một parser nhận PHC string từ database có thể xử lý dữ liệu do migration cũ hoặc backup restore đưa vào. Nếu parser không giới hạn cost, attacker có thể gây DoS ngay cả khi password candidate không đúng.

## 4. Kiểm kê dependency và lockfile

Trước khi scan, cần biết **đúng package, version, source và dependency graph** của build được đánh giá.

### 4.1. File manifest và lockfile

| Ecosystem | Manifest thường gặp | Lock/resolution file thường gặp |
| --- | --- | --- |
| Python | `pyproject.toml`, `requirements.in`, `setup.cfg` | `uv.lock`, `poetry.lock`, pinned `requirements.txt`, pip-tools output |
| Node.js | `package.json` | `package-lock.json`, `pnpm-lock.yaml`, `yarn.lock` |
| Java/JVM | `pom.xml`, Gradle build files | Dependency lock/verification metadata tùy build tool |
| Go | `go.mod` | `go.sum` |
| Rust | `Cargo.toml` | `Cargo.lock` |
| .NET | Project files | `packages.lock.json` hoặc resolved assets |
| OS/container | Dockerfile/base image | Image digest, OS package inventory, SBOM |

Manifest mô tả yêu cầu dependency; lockfile ghi lại phiên bản đã giải quyết. Một range như `>=1.0` không cho biết chính xác bản nào đã được cài trong một build cụ thể.

### 4.2. Vì sao phải commit lockfile?

Lockfile giúp:

- Build tái lập với cùng dependency graph;
- Review thay đổi version/transitive dependency;
- Scanner đối chiếu chính xác package/version;
- Phát hiện package mới bất ngờ xuất hiện;
- Giảm rủi ro resolver chọn một release khác ở lần build tiếp theo.

Lockfile không tự chứng minh package an toàn. Attacker có thể thay cả manifest/lockfile hoặc đưa một package độc hại vào dependency graph. Cần review diff, kiểm tra integrity/source và scan artifact.

### 4.3. Kiểm tra thay đổi lockfile

Khi một PR nâng cấp dependency, review:

1. Package trực tiếp nào thay đổi?
2. Dependency bắc cầu nào được thêm, xóa hoặc đổi version?
3. Có package cùng tên nhưng đổi registry/source không?
4. Có script install/build mới không?
5. Có binary/native wheel khác platform không?
6. Có thay đổi license, maintainer hoặc repository bất thường không?
7. Có package bị thay bằng fork hoặc package name gần giống không?
8. Có thay đổi thuật toán, verifier format, defaults hoặc input semantics không?

Không review chỉ một dòng version của package top-level. Một update nhỏ có thể kéo theo hàng chục thay đổi transitive.

## 5. Software Composition Analysis (SCA)

**SCA** là nhóm kỹ thuật kiểm kê dependency và đối chiếu package/version với thông tin lỗ hổng, license hoặc policy. Scanner có thể đọc manifest/lockfile, SBOM, filesystem hoặc container image.

### 5.1. Các loại kiểm tra

| Loại kiểm tra | Mục tiêu | Ví dụ phát hiện |
| --- | --- | --- |
| Dependency inventory | Liệt kê package/version/transitive tree | Package bcrypt native binding trong runtime |
| Vulnerability matching | So version với advisory | Version nằm trong affected range |
| License policy | Phát hiện license không được phép | Dependency mới có license cần review |
| Malware/package reputation | Tìm dấu hiệu package độc hại | Typosquatting hoặc release đáng ngờ |
| SBOM comparison | So inventory giữa build/release | Artifact chứa package ngoài SBOM đã duyệt |
| Container scan | Scan OS packages và application packages | OpenSSL/libc trong image bị ảnh hưởng |
| Reachability analysis | Ước lượng code vulnerable có thể được gọi | Hàm parser bị ảnh hưởng được gọi trên login path |

### 5.2. Ví dụ quét Python

Với project Python có lock hoặc requirements đã pin, có thể dùng pip-audit:

```bash
# Scanner được cài từ tool image/virtualenv có version đã pin.
pip-audit -r requirements.txt
```

Nếu project dùng Poetry/uv hoặc môi trường cài đặt riêng, hãy dùng chế độ và đầu vào được công cụ hỗ trợ cho đúng lockfile/virtual environment. Tránh scan một file requirements khác với file mà CI dùng để build.

### 5.3. Ví dụ quét Node.js

```bash
npm ci
npm audit
npm audit --json
```

`npm ci` cài theo lockfile và phù hợp cho CI reproducible. `npm audit` đối chiếu dependency tree với advisory nguồn mà npm sử dụng. Không chạy `npm audit fix --force` tự động trong pipeline production mà không review thay đổi major version và compatibility.

### 5.4. Ví dụ quét filesystem/container

```bash
trivy fs --scanners vuln .
trivy image registry.example.invalid/auth-service:build-tag
```

Quét filesystem source và image là hai phạm vi khác nhau. Image scan giúp phát hiện OS package và package đã được đóng vào artifact. Dùng image digest thay tag mutable khi ghi nhận kết quả kiểm tra.

### 5.5. Giới hạn của scanner

Scanner có thể:

- Không biết package được cài từ registry nội bộ hay public;
- Bỏ sót dependency được copy thủ công hoặc native library không có metadata;
- Báo false positive do version fork/backport;
- Không biết code vulnerable có được gọi trong ứng dụng không;
- Không phát hiện lỗi logic mật mã chưa có advisory;
- Không chứng minh package release là chính hãng;
- Chỉ có dữ liệu advisory tới thời điểm database được cập nhật.

Do đó, SCA là một lớp kiểm thử. Nó cần kết hợp review, SBOM, provenance, kiểm tra code path và kiểm thử hành vi.

## 6. SBOM: biết chính xác artifact gồm những gì

**Software Bill of Materials (SBOM)** là danh sách có cấu trúc các thành phần phần mềm trong một ứng dụng hoặc artifact. Các định dạng phổ biến gồm SPDX và CycloneDX.

SBOM hữu ích khi:

- Có CVE mới và cần tìm release/image nào chứa package bị ảnh hưởng;
- Package bắc cầu đổi tên hoặc được vendor backport;
- Có nhiều service dùng chung một thư viện crypto;
- Cần chứng minh artifact đã scan có cùng nội dung với artifact deploy;
- Cần inventory OS package, native component và dependency không có trong manifest ứng dụng.

### 6.1. SBOM phải gắn với artifact

Không chỉ tạo một SBOM chung cho repository. Nên tạo SBOM cho **build artifact/container image cụ thể**, lưu:

- Artifact digest;
- Build ID và source commit;
- Thời điểm tạo;
- Tool và version tạo SBOM;
- Package name/version/ecosystem;
- Dependency relationship nếu có;
- Package URL (PURL) hoặc định danh tương đương;
- License và supplier metadata khi có;
- Signature/attestation liên kết SBOM với artifact.

### 6.2. Ví dụ tạo SBOM

```bash
syft dir:. -o cyclonedx-json=sbom.cdx.json
syft registry:registry.example.invalid/auth-service@sha256:IMAGE_DIGEST -o spdx-json=release.spdx.json
```

Đây là ví dụ cú pháp tham khảo; cần kiểm tra version Syft đang cài và nguồn image được phép truy cập. SBOM từ source directory có thể khác SBOM từ container image cuối cùng, vì vậy không thay thế lẫn nhau.

### 6.3. So sánh SBOM giữa release

Khi phát hành bản mới, so sánh:

- Dependency nào mới xuất hiện?
- Dependency nào biến mất?
- Version nào thay đổi?
- Có package nguồn không xác định hoặc không có checksum?
- Có native component mới?
- SBOM có đúng artifact digest được deploy?

Một package mới xuất hiện ngoài kế hoạch cần được giải thích trước khi release, kể cả scanner chưa có CVE cho package đó.

## 7. Đọc advisory và xác định affected version

Một advisory thường có:

- Mã định danh (CVE, GHSA, OSV ID hoặc mã từ vendor);
- Package ecosystem và tên package;
- Khoảng version bị ảnh hưởng;
- Phiên bản đã sửa hoặc workaround;
- Mô tả lỗi và điều kiện khai thác;
- Severity/CVSS vector;
- References, patch, commit hoặc release note;
- Thời điểm công bố/cập nhật.

### 7.1. Không kết luận chỉ bằng so sánh version dạng chuỗi

Version có thể có pre-release, epoch, build metadata, vendor suffix hoặc backport. So sánh chuỗi `"1.10" < "1.9"` theo lexical order là sai. Dùng version parser theo ecosystem và đọc affected range trong advisory.

### 7.2. Fixed version và workaround

| Trạng thái | Cách hiểu |
| --- | --- |
| Fixed version rõ ràng | Có bản phát hành chứa sửa lỗi |
| Patch/backport | Vendor đưa bản sửa vào nhánh version cũ |
| Workaround | Giảm điều kiện khai thác nhưng code vulnerable có thể vẫn tồn tại |
| No fix available | Cần cô lập, giảm exposure hoặc thay dependency |
| Advisory withdrawn/disputed | Cần đọc lý do và nguồn xác minh trước khi đóng finding |

Không mặc định version số lớn hơn luôn an toàn hơn. Vendor có thể backport patch vào nhánh cũ; ngược lại, một version mới vẫn có thể chứa regression hoặc vulnerability khác.

## 8. Triage: mức độ nghiêm trọng và khả năng khai thác

Không phải mọi finding có CVSS cao đều có cùng mức ưu tiên trong mọi ứng dụng. Cũng không nên bỏ qua finding vì scanner đánh dấu “dev dependency” nếu package đó có quyền truy cập CI secrets hoặc ảnh hưởng artifact.

### 8.1. Các câu hỏi triage

1. **Affected?** Version đã resolve có nằm trong affected range chính xác không?
2. **Present?** Package có thực sự nằm trong build/artifact/runtime đang dùng không?
3. **Reachable?** Code vulnerable có được gọi bởi application path hoặc build pipeline không?
4. **Attacker control?** Attacker có thể kiểm soát input đi tới hàm bị ảnh hưởng không?
5. **Privileges?** Package chạy với quyền gì, đọc được secret nào?
6. **Exposure?** Thành phần có public endpoint, network reachability hoặc build trigger từ bên ngoài không?
7. **Impact?** Có thể bypass password verify, leak verifier, lấy pepper, RCE hoặc DoS không?
8. **Exploitation evidence?** Có exploit công khai, khai thác thực tế hoặc cảnh báo vendor không?
9. **Fix?** Có bản vá tương thích hay workaround được hỗ trợ không?
10. **Compensating controls?** Có thể giảm rủi ro tạm thời bằng giới hạn input, cô lập hoặc tắt code path không?

### 8.2. CVSS, EPSS và known exploitation

- **CVSS** mô tả mức độ nghiêm trọng theo vector kỹ thuật, không tự xác định risk của một deployment.
- **EPSS** ước lượng xác suất khai thác trong thực tế theo dữ liệu mô hình; đây là tín hiệu ưu tiên, không phải bằng chứng package đang bị tấn công.
- **Known exploited catalog** hoặc cảnh báo của cơ quan/vendor có thể cho biết lỗ hổng đã bị khai thác ngoài thực tế.
- **Reachability/exposure** cho biết ứng dụng có điều kiện để bị ảnh hưởng không.

Kết hợp các tín hiệu này với dữ liệu nội bộ. Không dùng một con số CVSS làm lý do duy nhất để patch hoặc suppress.

### 8.3. Ví dụ triage trong password service

| Finding giả định | Bối cảnh | Ưu tiên xử lý |
| --- | --- | --- |
| Lỗ hổng parser trong package KDF được gọi với verifier từ DB | Login path xử lý record có thể bị sửa/restore | Cao; validate cost, patch nhanh, kiểm thử malformed verifier |
| Lỗ hổng RCE trong build plugin chỉ chạy khi PR từ fork | CI job có quyền đọc signing token | Cao; build isolation và loại bỏ secret khỏi untrusted job |
| CVE trong test formatter không có mặt trong runtime image | Chỉ chạy ở môi trường test cô lập | Vẫn cần xử lý theo policy, nhưng ưu tiên khác runtime auth path |
| Lỗi native crypto library nằm trong base image production | Process auth liên kết library đó | Cao; rebuild image, kiểm tra ABI và regression KDF |
| Finding false positive do vendor backport | Package version cũ nhưng patch có trong build | Xác minh bằng vendor advisory, package metadata và evidence |

### 8.4. Reachability không phải lý do để bỏ qua inventory

Static reachability tool có thể bỏ sót dynamic import, reflection, plugin, native code hoặc runtime configuration. Nếu kết luận “không reachable”, lưu bằng chứng:

- Call graph/source location;
- Build profile và feature flags;
- Runtime configuration;
- Tests hoặc instrumentation chứng minh code path không được gọi;
- Phạm vi deployment và thời hạn đánh giá lại.

Nếu package có thể được kích hoạt bởi plugin/configuration hoặc build script, đánh giá lại threat model thay vì chỉ dựa vào grep import.

## 9. Dependency đặc thù của password hashing

Một lỗ hổng trong package KDF có thể ảnh hưởng trực tiếp tới bảo mật credential. Khi triage, cần xem các thuộc tính sau:

### 9.1. Argon2id

Kiểm tra:

- Library có thực hiện đúng Argon2id variant/version được policy cho phép không?
- PHC parser có giới hạn độ dài, số trường và tham số cost không?
- Memory/time/parallelism có thể bị attacker điều khiển qua stored verifier không?
- Salt được sinh bằng CSPRNG và có kích thước phù hợp không?
- Binding native có lỗ hổng memory safety hoặc ABI không?
- Verify có trả mismatch rõ ràng và xử lý malformed hash riêng không?
- Upgrade library có thay đổi encoded format hoặc behavior không?

### 9.2. bcrypt

Kiểm tra:

- Package có dùng implementation được duy trì và nguồn phát hành đáng tin cậy không?
- Prefix/cost parsing có an toàn không?
- Cost bất thường có thể gây CPU exhaustion không?
- Input 72 byte được xử lý nhất quán theo version đã tạo verifier không?
- Nâng version có thay đổi reject/truncate behavior của input dài không?
- Native extension hoặc backend crypto có được cập nhật không?

### 9.3. scrypt

Kiểm tra:

- Tham số N/r/p/dkLen được validate trước khi cấp tài nguyên không?
- Memory limit có được đặt rõ không?
- Package có overflow hoặc allocation issue trong native implementation không?
- Input lớn hoặc parameters bất thường có thể làm process OOM không?
- Phiên bản runtime có API khác nhau về max memory/exception không?

### 9.4. PBKDF2

Kiểm tra:

- PRF/HMAC algorithm có nằm trong allowlist không?
- Iterations và dkLen có giới hạn tối thiểu/tối đa theo policy không?
- Salt và encoding có được parse đúng không?
- Implementation có phụ thuộc OpenSSL/provider hoặc crypto backend bị ảnh hưởng không?
- API có vô tình dùng default iterations thấp hoặc deprecated digest không?

### 9.5. CSPRNG, constant-time và parser

Không chỉ KDF package mới nhạy cảm. Kiểm tra dependency sinh salt, random token, compare digest, encoding và parser:

- Salt/API key có dùng CSPRNG của runtime/library đúng cách không?
- Không dùng PRNG dành cho mô phỏng hoặc timestamp làm secret;
- So sánh digest/token có API constant-time phù hợp;
- Parser không cắt chuỗi, bỏ qua trường hoặc chấp nhận duplicate parameter;
- Encoding/base64/UTF-8 behavior không khác nhau giữa enrollment và verify;
- Error handling không biến lỗi parse thành match hoặc fallback;
- Zeroization/memory lifetime được đánh giá theo khả năng thực tế của runtime.

### 9.6. Crypto API và defaults

Một package không có CVE vẫn có thể bị sử dụng sai. Review:

- Default cost có phù hợp policy không?
- API có tự sinh salt hay yêu cầu caller cung cấp?
- API verify có xác minh đầy đủ version/parameters không?
- Có sử dụng thuật toán legacy vì default/compatibility không?
- Có overload API khiến caller vô tình chọn SHA-1 hoặc mode không phù hợp không?
- Có xử lý input bytes/Unicode nhất quán không?

Dependency scanner tìm advisory đã biết; review code và test mới phát hiện được cấu hình hoặc API misuse.

## 10. Native libraries và runtime

Package Python/Node/JVM có thể gọi native code hoặc dựa vào thư viện hệ thống. Ví dụ:

- Python package có C extension hoặc wheel chứa binary;
- Node package có native addon;
- JVM provider sử dụng native crypto backend;
- Image Linux chứa OpenSSL, libc, libstdc++ hoặc OS package;
- Runtime cung cấp PBKDF2, scrypt hoặc TLS primitives.

### 10.1. Vì sao source scan không đủ?

Source repository có thể không chứa binary runtime. Nếu scanner chỉ đọc manifest, nó có thể không phát hiện thư viện được copy vào image ở build stage hoặc cài qua OS package manager.

### 10.2. Scan image cuối cùng

Quy trình nên scan:

1. Source/lockfile trước build;
2. Build environment và build tools;
3. Container image cuối cùng;
4. Artifact sau khi ký và trước khi deploy;
5. Runtime inventory nếu có package được cài động.

Lưu image digest để kết quả scan không bị nhầm với một tag đã trỏ sang image khác.

### 10.3. Runtime drift

Nếu production cài package trực tiếp sau khi container khởi động hoặc host được cập nhật thủ công, artifact scan có thể không phản ánh runtime thực. Ưu tiên immutable image và deployment theo digest; nếu có runtime install, cần inventory và scan bổ sung.

## 11. Supply-chain attacks và package integrity

Dependency vulnerability không chỉ đến từ lỗi code đã công bố. Attacker có thể đưa code độc hại vào package hoặc build process.

### 11.1. Các kiểu tấn công thường gặp

| Kiểu tấn công | Mô tả | Biện pháp |
| --- | --- | --- |
| **Typosquatting** | Package tên gần giống package phổ biến | Allowlist/namespace, review package source và maintainer |
| **Dependency confusion** | Resolver lấy package public trùng tên package nội bộ | Private namespace, registry priority và source pinning |
| **Maintainer account takeover** | Tài khoản maintainer bị chiếm rồi phát hành bản độc hại | MFA, release provenance, monitor unusual releases |
| **Compromised release** | Artifact trên registry khác source đã review | Verify signature/provenance/checksum |
| **Malicious install script** | Script chạy lúc install đọc secret hoặc sửa môi trường | Hạn chế lifecycle scripts, build isolation, không cấp secret |
| **Repo compromise** | Source/release workflow bị sửa | Protected branches, review, signed commits/tags, CI hardening |
| **Registry compromise** | Package artifact bị thay hoặc metadata bị can thiệp | Trusted registry, integrity verification, immutable artifact |
| **Build tool compromise** | Plugin/compiler/action can thiệp output | Pin action/tool version, provenance và isolated builder |

### 11.2. Package name không phải bằng chứng nguồn gốc

Một package tên giống thư viện chính thức không đảm bảo do maintainer chính thức phát hành. Kiểm tra:

- Registry/namespace;
- Repository URL;
- Publisher/maintainer;
- Package URL và ecosystem;
- Release history;
- Install scripts;
- Signature/provenance;
- Checksum hoặc integrity field trong lockfile;
- Thay đổi bất thường giữa các release.

### 11.3. Install scripts

Install/build script có thể chạy với quyền của CI user. Không cấp production secret cho job cài dependency không tin cậy. Với hệ sinh thái có lifecycle scripts:

- Review script mới hoặc script thay đổi;
- Chạy trong sandbox/container cô lập;
- Không expose signing key, cloud token hoặc pepper;
- Hạn chế network egress nếu không cần;
- Dùng cache có provenance và quyền ghi riêng;
- Không chạy script từ untrusted pull request trong job có quyền publish.

## 12. Signature, checksum và provenance

Ba khái niệm này giải quyết những câu hỏi khác nhau:

| Cơ chế | Câu hỏi được trả lời | Không chứng minh |
| --- | --- | --- |
| **Checksum/integrity hash** | Artifact có khớp với giá trị checksum đã biết không? | Ai tạo artifact, artifact có an toàn không |
| **Digital signature** | Artifact/metadata có được ký bởi key được tin cậy không? | Code bên trong không có bug |
| **Build provenance/attestation** | Artifact được tạo từ source/build process nào theo claim đã ký? | Build process/source chắc chắn không bị compromise |
| **SBOM** | Artifact khai báo những thành phần nào? | Không có lỗ hổng chưa biết hoặc package độc hại |

### 12.1. Lockfile integrity

Lockfile của một số ecosystem lưu checksum/integrity cho package archive. Package manager có thể dùng trường này để phát hiện archive khác với archive đã resolve. Bảo vệ lockfile và review diff là bắt buộc; nếu attacker sửa cả lockfile và source of truth, checksum trong cùng PR không đủ làm trust anchor độc lập.

### 12.2. Provenance cho artifact

Một pipeline tốt liên kết:

- Source commit/repository;
- Builder identity;
- Build workflow/version;
- Dependency lock/SBOM;
- Artifact digest;
- Test và scan result;
- Signature/attestation;
- Deployment environment.

Production chỉ nên nhận artifact đã được build và kiểm tra qua pipeline được tin cậy. Không build lại sau scan rồi deploy một artifact khác mà không scan/attest lại.

### 12.3. Không nhầm package signature với code review

Chữ ký hợp lệ cho biết artifact đến từ một signer được tin cậy theo policy. Nếu signer bị chiếm hoặc maintainer phát hành code độc hại, signature vẫn hợp lệ. Cần bảo vệ signing key, review release, provenance và behavior.

## 13. Vulnerability database và nguồn dữ liệu

SCA tool thường đối chiếu với nhiều nguồn advisory:

- CVE/NVD;
- GitHub Security Advisories;
- OSV database;
- Vendor security bulletins;
- Distribution-specific security tracker;
- Ecosystem registry advisory.

### 13.1. Vì sao có thể có kết quả khác nhau?

- Một nguồn chưa cập nhật advisory mới;
- Package fork/backport khiến version number không phản ánh patch;
- Ecosystem đặt tên/version khác nhau;
- Advisory bị sửa affected range;
- CVE được dispute/withdraw;
- Scanner dùng snapshot database cũ;
- Package alias hoặc PURL không khớp.

Khi hai scanner bất đồng, không chọn kết quả ít nghiêm trọng hơn theo cảm tính. Đối chiếu advisory gốc của vendor/maintainer, version thực tế và evidence của build.

### 13.2. Ghi thời điểm dữ liệu scan

Report cần lưu:

- Scanner name/version;
- Vulnerability database/update timestamp;
- Scan time;
- Source commit hoặc artifact digest;
- Lockfile/SBOM hash;
- Policy version;
- Suppression/exemption hiện hành.

Một scan cũ không chứng minh artifact hiện tại không có lỗ hổng mới được công bố sau ngày scan.

## 14. Quy trình remediation an toàn

Không nên chỉ chạy lệnh “fix all” rồi deploy ngay. Với dependency trong password/auth path, patch cần được kiểm thử tương thích.

### 14.1. Các bước xử lý

1. **Confirm:** xác nhận package, ecosystem, version và artifact thực tế bị ảnh hưởng.
2. **Triage:** đánh giá severity, reachability, exposure, privileges, exploit evidence và impact.
3. **Choose fix:** chọn fixed release/backport hoặc workaround được vendor hỗ trợ.
4. **Review diff:** kiểm tra transitive updates, API/default changes, scripts, licenses và provenance.
5. **Reproduce:** tạo fixture/test mô phỏng điều kiện lỗ hổng nếu an toàn và có thể.
6. **Patch:** cập nhật dependency/lockfile có kiểm soát.
7. **Test:** unit, integration, regression, compatibility, performance và security tests.
8. **Build:** tạo artifact mới, SBOM mới, scan và ký/attest.
9. **Deploy:** rollout theo canary/staged release, theo dõi lỗi login và resource.
10. **Verify:** scan lại artifact deploy, xác nhận version đã sửa và code path không còn vulnerable.
11. **Document:** đóng finding bằng evidence, commit, artifact digest và owner.

### 14.2. Chọn phiên bản nâng cấp

Ưu tiên:

- Fixed version do maintainer/vendor chỉ định;
- Bản vá/backport được vendor hỗ trợ;
- Phiên bản còn được duy trì và tương thích với runtime;
- Phiên bản có provenance/source đáng tin cậy;
- Dependency graph không kéo thêm rủi ro mới không được đánh giá.

Tránh:

- Tự đoán version “có vẻ mới hơn”;
- Cài package từ fork không rõ owner;
- Tắt scanner để pipeline xanh;
- Dùng version override không được test;
- Chỉ nâng package trực tiếp nhưng giữ transitive vulnerable;
- Cài hotfix binary thủ công mà không cập nhật SBOM/inventory.

### 14.3. Workaround tạm thời

Nếu chưa có fixed release, có thể:

- Tắt feature/code path bị ảnh hưởng;
- Chặn input pattern gây lỗi ở gateway/application layer;
- Hạn chế network access hoặc quyền của process;
- Tách workload khỏi secret/signing credentials;
- Giảm exposure hoặc giới hạn nguồn gọi;
- Pin về vendor-supported backport;
- Thay dependency bằng implementation được duy trì.

Workaround phải có owner, expiry, test và điều kiện gỡ bỏ. Input validation không phải lúc nào cũng khắc phục được memory corruption hoặc lỗi bên trong native library.

## 15. Regression tests sau khi nâng dependency

Nâng package crypto có thể thay đổi API, encoded format, cost defaults, exception behavior hoặc input boundary. Phải test cả **lỗ hổng được vá** và **hành vi xác thực vẫn tương thích**.

### 15.1. Test KDF compatibility

- Password đúng với verifier cũ vẫn MATCH;
- Password sai với verifier cũ vẫn MISMATCH;
- Verifier mới tạo ra verify được;
- Salt mới vẫn độc lập;
- Format/PHC/modular crypt string được parse đúng;
- Parameters/cost không bị hạ ngoài ý muốn;
- Legacy algorithm vẫn được xử lý trong transition policy;
- Rehash chỉ sau MATCH;
- CAS conflict không ghi đè password vừa reset;
- Không có fallback yếu hơn khi parser/dependency lỗi.

### 15.2. Test behavior của thư viện

Đặc biệt kiểm tra:

- Exception type khi password sai;
- Exception type khi verifier malformed;
- Behavior input quá dài/Unicode;
- Parser duplicate/unknown parameter;
- Default cost và API default thay đổi;
- Constant-time compare path nếu thư viện công bố;
- Memory allocation/concurrency;
- Native wheel/platform/ABI;
- KMS/pepper adapter behavior;
- Dependency transitive và runtime shared library.

### 15.3. Golden test vectors

Golden vector giúp phát hiện thay đổi không mong muốn:

- Encoded verifier fixture được tạo bởi version cũ;
- Password đúng và password sai tương ứng;
- Expected parse metadata;
- Expected outcome;
- Expected behavior với malformed/unsupported version.

Không dùng production password hoặc production verifier làm test vector. Verifier fixture phải được tạo bằng dữ liệu tổng hợp, có ghi rõ algorithm/version/cost.

### 15.4. Không assert hash string mới phải giống hash cũ

Khi tạo verifier mới, salt ngẫu nhiên khiến encoded string khác nhau. Regression test nên assert:

- Verifier mới có format/parameters đúng policy;
- Password đúng verify được;
- Password sai bị từ chối;
- Salt độc lập;
- Không có secret bị log.

Không assert toàn bộ hash string bằng một constant nếu salt được random.

## 16. CI/CD security gate

CI cần phát hiện dependency vulnerable trước khi artifact được publish/deploy.

### 16.1. Pipeline gợi ý

```mermaid
flowchart TD
    A["Pull request / source commit"] --> B["Resolve from lockfile"]
    B --> C["Dependency inventory + SCA"]
    C --> D["Secret / static analysis"]
    D --> E["Unit + integration + KDF regression"]
    E --> F["Build immutable artifact"]
    F --> G["Generate SBOM + provenance"]
    G --> H["Scan final image / artifact"]
    H --> I{"Policy gate passed?"}
    I -- "No" --> J["Block release; owner triages finding"]
    I -- "Yes" --> K["Sign artifact / attest"]
    K --> L["Deploy by digest"]
    L --> M["Runtime monitoring + scheduled rescan"]
```

### 16.2. Gate theo policy

Ví dụ policy có thể chặn:

- Critical/high finding trong runtime authentication path;
- Known exploited vulnerability trong package có exposure;
- Package không có source/provenance được chấp nhận;
- Lockfile không đồng bộ manifest;
- Artifact digest không khớp SBOM/attestation;
- Dependency license vi phạm policy;
- Secret được phát hiện trong source/build artifact;
- Scan không chạy hoặc dữ liệu advisory quá cũ.

Không nên chặn tất cả chỉ dựa một CVSS threshold mà không có cơ chế triage. Tuy nhiên, không cho phép developer tự suppress finding để qua gate mà không có owner/expiry/approval.

### 16.3. Ví dụ pipeline shell

```bash
# Ví dụ minh họa cho repository Python có requirements đã pin.
python -m pip install --upgrade pip-audit
pip-audit -r requirements.txt

# Unit/integration suite của project.
pytest -q

# Scan container image đã build.
trivy image --scanners vuln registry.example.invalid/auth-service:ci-build
```

Trong CI thực, pin version của scanner/tool, dùng lockfile đúng, lưu report dưới artifact, fail job khi policy không đạt và không cấp production secret cho job chạy code từ fork không tin cậy.

### 16.4. Không để scanner tự sửa dependency trong CI

CI kiểm tra và báo lỗi. Việc thay version/lockfile nên qua PR có review để:

- Xem toàn bộ dependency graph thay đổi;
- Chạy regression tests;
- Đánh giá API/ABI compatibility;
- Kiểm tra package provenance;
- Có rollback path.

Automated dependency bot có thể mở PR, nhưng merge/deploy vẫn cần policy và test.

## 17. Quản lý exception/suppression

Không phải finding nào cũng có thể xử lý ngay. Suppression có thể cần thiết với false positive, vendor backport hoặc package chưa reachable. Nhưng exception phải có bằng chứng.

### 17.1. Metadata bắt buộc

| Trường | Nội dung |
| --- | --- |
| Finding ID | CVE/GHSA/OSV hoặc advisory ID |
| Package/version | PURL hoặc định danh chính xác |
| Artifact | Commit/image digest/build ID |
| Reason | False positive, backport, unreachable hoặc accepted risk |
| Evidence | Vendor bulletin, source path, runtime config, test result |
| Compensating control | Network restriction, feature disabled, input bound |
| Owner | Team/người chịu trách nhiệm |
| Approver | Security/product owner theo policy |
| Expiry | Ngày hết hạn bắt buộc |
| Review trigger | Fixed release, config change hoặc advisory update |

### 17.2. Exception không phải xóa finding

Giữ finding trong inventory, đánh dấu trạng thái exception và ngày review. Khi hết hạn, pipeline cần cảnh báo hoặc chặn release theo policy. Nếu package/version/artifact thay đổi, exception cũ không tự động áp dụng.

### 17.3. False positive cần evidence

Ví dụ vendor backport: version number upstream vẫn nằm trong affected range nhưng vendor đã áp patch. Lưu advisory của vendor, package release metadata và evidence build đang dùng đúng package đã vá. Không chỉ thêm comment “false positive”.

## 18. Runtime monitoring và vulnerability response

Dependency scanner chạy trong CI không đủ vì advisory mới có thể xuất hiện sau khi release đã deploy.

### 18.1. Theo dõi liên tục

- Lưu SBOM theo artifact digest đang chạy;
- Theo dõi advisory mới cho package trong inventory;
- Xác định workload nào dùng package affected;
- Theo dõi image digest và version thực tế;
- Alert khi package runtime khác artifact đã duyệt;
- Có owner và SLA xử lý theo risk;
- Quét lại image trong registry và deployed workload theo lịch.

### 18.2. Khi có CVE mới trong production

1. Tìm artifact/service chứa package bằng SBOM/inventory;
2. Xác minh affected range và version thực tế;
3. Triage reachability/exposure/known exploitation;
4. Xác định password/login/registration/reset paths bị ảnh hưởng;
5. Chọn patch hoặc workaround;
6. Build/test/scan/attest artifact mới;
7. Rollout và xác minh;
8. Kiểm tra log/telemetry có dấu hiệu exploitation;
9. Nếu có khả năng lộ verifier/pepper/token, xử lý như credential incident riêng;
10. Cập nhật inventory, exception và post-incident review.

### 18.3. Lỗ hổng dependency có thể cần credential response

Nếu lỗi cho phép attacker đọc memory/process hoặc DB, patch package chỉ ngăn khai thác tiếp theo; không thu hồi thông tin đã bị lấy. Đánh giá:

- Encoded password verifier có thể đã bị lộ không?
- Pepper/HMAC/KMS secret có thể đã bị truy cập không?
- Session/access/refresh token có thể đã bị lấy không?
- Có cần revoke session, rotate key hoặc buộc reset password theo risk không?
- Backup/log/artifact có chứa secret và cần xử lý không?

Không tự động reset mọi password chỉ vì có một CVE trong dependency. Phải dựa trên impact và evidence, đồng thời không bỏ qua credential response khi dữ liệu có thể đã bị lộ.

## 19. Rollback và tương thích

Rollback package không phải lúc nào cũng an toàn. Bản cũ có thể chứa chính lỗ hổng vừa vá; schema/verifier format mới có thể không đọc được bởi binary cũ.

### 19.1. Trước khi upgrade

- Xác nhận fixed version và runtime compatibility;
- Kiểm tra release notes, API/ABI và deprecation;
- Tạo backup/restore plan;
- Có golden verifier fixtures cho format cũ;
- Kiểm tra old/new binary đọc được dữ liệu trong rollout;
- Xác định phiên bản tối thiểu được phép chạy sau migration;
- Chuẩn bị feature flag hoặc canary nếu cần.

### 19.2. Rollback không được hạ bảo mật âm thầm

Nếu rollback về version vulnerable vì regression:

- Cô lập workload hoặc tắt feature bị ảnh hưởng;
- Đánh giá thời gian và phạm vi rollback;
- Không mở lại endpoint public nếu risk chưa được chấp nhận;
- Không downgrade KDF parameters hoặc verifier format;
- Đặt deadline khắc phục và owner;
- Ghi exception có phê duyệt và compensating controls.

### 19.3. Dependency update và verifier migration là hai thay đổi khác nhau

Nâng version thư viện Argon2id không nhất thiết phải rehash mọi tài khoản. Nếu format tương thích, có thể tiếp tục verify verifier cũ; nếu policy yêu cầu nâng cost/format, thực hiện rehash sau MATCH theo quy trình riêng. Không tạo hash mới từ candidate trước khi verify.

## 20. Test matrix tổng hợp

| Nhóm | Kịch bản | Kết quả mong muốn |
| --- | --- | --- |
| Inventory | Dependency trực tiếp và bắc cầu | Tất cả được liệt kê với version/source |
| Lockfile | Manifest/lockfile lệch | CI phát hiện và chặn theo policy |
| SCA | Version nằm trong affected range | Finding có package/artifact rõ |
| Triage | Vendor backport | Có evidence, không kết luận chỉ từ version |
| Reachability | Vulnerable parser nằm trên login path | Đánh giá là exposed và ưu tiên phù hợp |
| Crypto | Argon2id package có advisory | Xác định affected version/fixed version và verify regression |
| Crypto | bcrypt input behavior đổi sau upgrade | Regression test phát hiện |
| Crypto | scrypt parameters không hợp lệ | Reject trước allocation/KDF |
| Crypto | PBKDF2 default iterations đổi | Test xác minh policy/cost rõ ràng |
| Native | OS crypto library trong image vulnerable | Image scan phát hiện |
| SBOM | Artifact deploy khác SBOM | Gate từ chối |
| Provenance | Artifact không có attestation hợp lệ | Không publish/deploy |
| Integrity | Package checksum mismatch | Install/build thất bại |
| Supply chain | Package name gần giống dependency chính | Review/allowlist phát hiện |
| Supply chain | Install script đọc CI secret | Sandbox/no-secret test ngăn truy cập |
| CI | Critical finding không có exception | Release bị chặn |
| Exception | Suppression hết hạn | Pipeline cảnh báo/chặn |
| Upgrade | Fixed version được cài | SCA xác nhận finding đã đóng |
| Regression | Password đúng/sai trên verifier cũ | Kết quả tương thích |
| Regression | Rehash sau MATCH | Không đổi verifier khi MISMATCH |
| Runtime | Image digest không khớp artifact đã scan | Deployment bị từ chối |
| Incident | CVE mới sau release | Inventory xác định workload bị ảnh hưởng |
| Rollback | Version cũ vulnerable | Rollback cần approval/compensating controls |
| Credential | Dependency có khả năng lộ memory | Đánh giá verifier/pepper/token exposure |

## 21. Ví dụ runbook xử lý finding

```text
RUNBOOK: dependency vulnerability trong password/auth service

1. Nhận finding:
   - advisory ID, package URL, affected range
   - scanner/database version và timestamp
   - commit/image digest/SBOM reference

2. Xác minh:
   - package/version có thực sự trong artifact?
   - direct/transitive/native/runtime?
   - fixed release hoặc vendor backport?
   - vulnerable function có reachable không?
   - input attacker-controlled? process có secret gì?

3. Phân loại:
   - impact tới password verify, verifier, pepper, session hay availability?
   - exploit evidence và exposure?
   - SLA/owner/approver?

4. Remediate:
   - update lockfile
   - review dependency diff/provenance
   - run KDF/auth regression
   - build image + SBOM + scan + attest

5. Deploy:
   - canary/staged rollout
   - verify image digest và runtime version
   - monitor login failures, KDF latency, memory và crashes

6. Close:
   - evidence fixed version
   - scan report và artifact digest
   - tests/approval/deployment reference
   - close exception hoặc đặt expiry mới nếu còn risk

7. Nếu nghi compromise:
   - kích hoạt credential incident response
   - revoke/rotate affected secrets
   - assess verifier/token/session exposure
```

## 22. Bài tập tình huống kèm lời giải

### Bài 1 — Scanner không báo CVE nhưng package có maintainer lạ

**Đề:** Một dependency mới được thêm vào lockfile, scanner không báo lỗ hổng nhưng package vừa đổi publisher và có install script mới. Có thể merge không?

**Lời giải:** Chưa. SCA chỉ so với advisory đã biết. Review nguồn package, maintainer, release history, script và provenance; xác minh package có đúng dependency dự kiến không. Nếu không giải thích được, chặn thay đổi và dùng nguồn tin cậy.

### Bài 2 — CVSS cao ở dev dependency

**Đề:** Finding critical nằm trong build plugin, không có trong runtime image, nhưng CI job chạy PR từ fork có quyền đọc signing token. Có thể đánh dấu thấp vì dev-only?

**Lời giải:** Không. Build plugin có thể đọc secret và sửa artifact. Cô lập untrusted job, bỏ secret khỏi job đó, đánh giá reachability build và patch/disable plugin.

### Bài 3 — Version cũ nhưng vendor backport

**Đề:** Scanner báo package version cũ nằm trong affected range; vendor nói đã backport patch. Cách đóng finding?

**Lời giải:** Lấy advisory/vendor bulletin, xác nhận package build đúng vendor release, lưu package metadata/patch evidence và chạy test phù hợp. Tạo exception có owner/expiry nếu scanner chưa nhận diện backport.

### Bài 4 — Chỉ scan manifest

**Đề:** Source scan sạch nhưng production image chứa OpenSSL cũ do base image. Vì sao?

**Lời giải:** Manifest ứng dụng không mô tả toàn bộ OS package/native library. Scan final image theo digest, cập nhật base image và rebuild.

### Bài 5 — Nâng Argon2 package và login lỗi

**Đề:** Sau upgrade, mọi verifier cũ đều bị từ chối dù password đúng. Test nào phải có trước release?

**Lời giải:** Golden fixtures tạo từ version cũ, positive/negative verify, PHC parser, exception behavior, platform/ABI và cross-version compatibility. Rollout chỉ khi current và legacy records hoạt động theo policy.

### Bài 6 — Dùng npm audit fix --force

**Đề:** CI tự chạy force fix để pipeline xanh, làm major version đổi API nhưng tests chỉ cover happy path. Rủi ro?

**Lời giải:** Có thể gây auth regression hoặc thay behavior crypto. Tạo PR riêng, review lockfile diff, update code có kiểm soát và chạy negative/legacy/performance tests trước deploy.

### Bài 7 — Advisory mới sau deploy

**Đề:** Image đã scan tuần trước, hôm nay công bố CVE ảnh hưởng package trong image. Scan cũ có còn đủ?

**Lời giải:** Không. Dùng SBOM/artifact digest để tìm workload bị ảnh hưởng, triage advisory mới và scan lại artifact/deployed inventory.

### Bài 8 — Package transitive bị vulnerable

**Đề:** Ứng dụng không import package trực tiếp, nhưng dependency KDF kéo package parser bị lỗi. Có thể bỏ qua?

**Lời giải:** Không. Dependency transitive vẫn chạy trong process và có thể nằm trên login path. Xác định path/reachability, cập nhật parent package hoặc override được hỗ trợ rồi test.

### Bài 9 — SBOM không khớp image deploy

**Đề:** SBOM được tạo ở build A nhưng deployment dùng image tag đã bị ghi đè bằng build B. Có thể dựa vào SBOM A?

**Lời giải:** Không. Gắn SBOM/attestation với artifact digest và deploy theo digest immutable. Scan và ký đúng artifact sẽ chạy.

### Bài 10 — Lỗi KDF parser gây DoS

**Đề:** Verifier trong DB có memory cost cực lớn, mỗi login request khiến process OOM. Chỉ patch package có đủ không?

**Lời giải:** Cần patch nếu có vulnerability, đồng thời validate cost bounds trước khi KDF, giới hạn input/queue/concurrency và kiểm tra dữ liệu verifier. Không để metadata không tin cậy tự quyết định tài nguyên.

### Bài 11 — Package signing key bị lộ

**Đề:** Một maintainer key bị compromise, release package đã ký được phát hành. Chữ ký hợp lệ có chứng minh package sạch?

**Lời giải:** Không. Signature chỉ xác nhận signer key đã ký. Đánh giá thời gian compromise, release provenance, artifact hashes, thu hồi trust nếu cần và chuyển sang release đã xác minh.

### Bài 12 — Rollback về bản vulnerable

**Đề:** Bản vá làm tăng login latency, team muốn rollback ngay về version có CVE. Điều kiện tối thiểu?

**Lời giải:** Đánh giá exposure và exploitability, có approval/exception có hạn, compensating controls, canary/feature isolation và deadline. Không rollback âm thầm hoặc bỏ scan gate.

### Bài 13 — Dependency có CVE nhưng code path không reachable

**Đề:** Scanner báo vulnerable function nhưng module không được gọi trong build hiện tại. Có thể suppress vô thời hạn?

**Lời giải:** Không. Lưu evidence call graph/config/build profile, xác định dynamic loading/plugin risk, owner và expiry. Review lại khi code/config thay đổi hoặc fixed release có sẵn.

### Bài 14 — CVE có khả năng lộ pepper

**Đề:** Native library vulnerability có thể đọc process memory của auth service. Ngoài upgrade package, cần làm gì?

**Lời giải:** Đánh giá process có chứa pepper, DEK, token và verifier không; xem log/telemetry và thời gian exposure. Nếu có khả năng secret bị lấy, kích hoạt credential incident response, rotate key/revoke session theo impact.

### Bài 15 — Không có fixed release

**Đề:** Dependency không còn được duy trì và chưa có bản vá. Team chỉ suppress scanner để release. Hợp lý?

**Lời giải:** Không. Cô lập/tắt code path, hạn chế exposure, tìm vendor-supported fork/replacement hoặc chuyển implementation được duy trì. Exception phải có owner, expiry, evidence và compensating controls.

## 23. Checklist kiểm thử dependency vulnerability

- [ ] Đã inventory direct, transitive, native, runtime, build, test và OS/container dependencies.
- [ ] Manifest và lockfile được đồng bộ, review diff và dùng cho reproducible build.
- [ ] SCA scan đúng lockfile và artifact/container image cuối cùng.
- [ ] SBOM gắn với artifact digest, source commit, build ID và thời điểm tạo.
- [ ] Advisory được đối chiếu với ecosystem, package identity, affected range và fixed release.
- [ ] Triage xem severity, reachability, attacker-controlled input, exposure, privileges và exploit evidence.
- [ ] Có kiểm tra dependency đặc thù KDF: parser, parameters, salt, CSPRNG, compare, native binding và defaults.
- [ ] Có review package source, maintainer, release history, install scripts và registry.
- [ ] Lockfile integrity, signature, provenance và artifact digest được xác minh theo policy.
- [ ] Build từ untrusted PR không có production/signing/KMS secret.
- [ ] Fixed version/backport được xác nhận từ nguồn vendor/maintainer.
- [ ] Upgrade có review transitive diff, API/ABI, default/cost và license.
- [ ] Regression tests bao gồm password đúng/sai, legacy verifier, malformed format, Unicode và bcrypt boundary.
- [ ] Không rehash trước MATCH; không fallback xuống verifier yếu khi dependency lỗi.
- [ ] Có test cost bounds, KDF concurrency, memory và DoS behavior.
- [ ] CI gate có policy, report, owner và cơ chế xử lý finding.
- [ ] Suppression có evidence, approver, expiry và review trigger.
- [ ] Artifact được build, scan, ký/attest và deploy theo digest.
- [ ] Runtime inventory được đối chiếu với SBOM; có scheduled rescan khi advisory mới xuất hiện.
- [ ] Rollback không âm thầm đưa lại dependency vulnerable hoặc downgrade verifier policy.
- [ ] Nếu có nguy cơ lộ verifier/pepper/token, kích hoạt credential incident response tương ứng.
- [ ] Kết quả scan, test, artifact digest, approval và remediation được lưu để audit.

**Tiêu chí hoàn thành:** Bạn thực hiện được quy trình **test dependency vulnerability** cho password hashing/auth stack: kiểm kê chính xác dependency và artifact, phát hiện và triage advisory, đánh giá code path có thể bị khai thác, kiểm tra nguồn gốc package, nâng cấp có kiểm soát, chạy regression cho verifier và login flow, đồng thời ngăn artifact chưa đạt policy đi vào production. Bạn cũng biết khi nào một finding cần patch ngay, khi nào cần workaround có hạn và khi nào phải mở credential incident vì có khả năng secret đã bị lộ.

### Tài liệu tham khảo

- [OWASP Dependency-Check](https://owasp.org/www-project-dependency-check/): phân tích dependency và đối chiếu vulnerability database.
- [OWASP Software Component Verification Standard (SCVS)](https://owasp.org/www-project-software-component-verification-standard/): kiểm soát xác minh thành phần phần mềm.
- [OWASP Software Supply Chain Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Software_Supply_Chain_Security_Cheat_Sheet.html): bảo vệ chuỗi cung ứng phần mềm.
- [OWASP Vulnerable Dependency Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Vulnerable_Dependency_Management_Cheat_Sheet.html): quản lý dependency có lỗ hổng.
- [OSV — Open Source Vulnerabilities](https://osv.dev/): cơ sở dữ liệu advisory cho package mã nguồn mở.
- [NIST SP 800-218 — Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final): thực hành phát triển phần mềm an toàn.
- [CycloneDX](https://cyclonedx.org/): chuẩn SBOM và supply-chain metadata.
- [SPDX](https://spdx.dev/): chuẩn trao đổi thông tin thành phần và license.
- [SLSA](https://slsa.dev/): framework tăng cường provenance và bảo vệ build supply chain.
- [pip-audit](https://github.com/pypa/pip-audit): kiểm tra Python dependency theo advisory.
- [npm audit](https://docs.npmjs.com/cli/commands/npm-audit): kiểm tra dependency trong hệ sinh thái npm.
- [Trivy](https://trivy.dev/): quét filesystem, container image và artifact.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): yêu cầu password KDF, salt, pepper và work factor.
