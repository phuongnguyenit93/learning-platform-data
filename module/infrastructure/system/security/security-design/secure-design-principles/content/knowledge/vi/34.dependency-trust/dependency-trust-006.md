# Pin version và cập nhật an toàn

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích vì sao **dependency trust** thuộc kiến trúc bảo mật: một thư viện, container image, build tool hay CI action là mã được hệ thống tin và cho phép thực thi ở các mức đặc quyền khác nhau.
2. Phân biệt **version pin**, khoảng phiên bản, lockfile, immutable artifact digest, checksum, chữ ký số, provenance, SBOM và khả năng tái lập bản build; hiểu rõ từng cơ chế bảo đảm điều gì và **không** bảo đảm điều gì.
3. Xác định ranh giới tin cậy giữa lập trình viên, package registry, dependency resolver, CI runner, artifact repository, deployment controller và production runtime.
4. Thiết kế quy trình **cập nhật có kiểm soát**: inventory → phát hiện rủi ro → chọn phiên bản → review nguồn gốc/thay đổi → build/test/scan → ký và attest → canary → promotion → monitor → rollback/recovery.
5. Quản trị **transitive dependencies**, plugin, toolchain, lockfile, build scripts, container base images, CI actions và nguồn tải về ngoài package manager.
6. Áp dụng ví dụ trong các hệ sinh thái **npm/pnpm, Python, Gradle/Maven, Go, Cargo, Docker/Kubernetes và GitHub Actions**, không nhầm exact version với pin theo digest và không coi snippet minh họa là cấu hình đã được xác thực cho mọi môi trường.
7. Ưu tiên bản vá bảo mật dựa trên **khả năng bị khai thác, đường reachability, exposure, mức tin cậy của nguồn và business impact**, thay vì chỉ nhìn số lượng CVE hoặc tự động cập nhật mọi thứ lên “latest”.
8. Thiết kế **policy-as-code**, least-privilege build identities, staging promotion, audit, rollback, emergency exception và kiểm thử âm tính để giảm nguy cơ supply-chain compromise.

## 1. Tình huống: cùng source code, hai lần build cho hai kết quả khác nhau

Một dịch vụ xử lý hóa đơn dùng package manager để cài dependencies:

```json
{
  "dependencies": {
    "invoice-parser": "^4.2.0",
    "http-client": "~2.8.0"
  }
}
```

Hai developer checkout cùng commit:

```text
Developer A, ngày T0:
  resolver chọn invoice-parser 4.2.3
  cùng một cây dependencies tại T0
  test PASS

CI, ngày T1:
  registry có invoice-parser 4.4.1 (phù hợp ^4.2.0)
  transitive dependency cũng đã đổi
  build PASS nhưng behavior thay đổi

Production, ngày T2:
  deployment script dùng image tag :latest
  tag trỏ tới một image khác T1
  system xuất hiện outbound request không giải thích được
```

Ở đây có ít nhất ba đường gây drift: **version range**, **dependency graph không được khóa**, và **container tag mutable**. Test một lần ở T0 không chứng minh thứ đã deploy ở T2 có cùng bytes.

Một team phản ứng bằng cách khóa mọi dependency ở phiên bản cũ vô thời hạn. Sau một năm, hệ thống tránh được các thay đổi không mong muốn nhưng lại chứa nhiều thư viện có lỗ hổng đã được công bố và không có quy trình cập nhật.

> **Nguyên tắc:** Pin để biết và kiểm soát **chính xác thứ được xây và chạy**, nhưng phải **cập nhật liên tục theo quy trình bảo mật**. Pin không có update plan sẽ biến thành “đóng băng rủi ro”; update không có pin/verification sẽ biến thành “thực thi mã chưa được phê duyệt”.

## 2. Dependency trust là một ranh giới an toàn

### 2.1. Dependency không chỉ là thư viện runtime

| Loại phụ thuộc | Ví dụ | Có thể gây tác động gì? |
| --- | --- | --- |
| Direct application library | HTTP client, parser, auth SDK | Chạy trong process của ứng dụng, thấy dữ liệu/tokens |
| Transitive library | JSON serializer, native parser | Chạy dù developer không khai trực tiếp |
| Build plugin | Compiler/linter/code generation plugin | Chạy trong CI với source và credentials |
| Install-time script | `postinstall`, build hook | Có thể chạy ngay khi cài package |
| Compiler/runtime/toolchain | JDK, Node, Python, Go, native compiler | Ảnh hưởng bytes của artifact, runtime behavior |
| Container base image | OS/runtime image | Thư viện hệ thống, quyền filesystem, CVEs |
| CI action / workflow dependency | Checkout/setup/deploy action | Tiếp xúc source, secrets, permissions |
| Remote asset | Binary downloaded via URL | Không qua resolver/lockfile |
| Infrastructure module/provider | IaC module, cloud provider plugin | Có thể thay IAM, network, storage |
| API/SaaS dependency | Token introspection, KMS, vulnerability feed | Thay behavior/config ngoài lịch deploy |
| ML/data artifact hoặc policy bundle | Model, rules, tokenizer, config | Có thể tác động hành vi, dữ liệu và quyết định bảo mật |

**Pin chỉ package ứng dụng là chưa đủ** nếu một bước CI còn chạy `curl https://example.invalid/install.sh | sh` hoặc deploy bằng image tag mutable.

### 2.2. Trust boundary thường bị bỏ qua

```mermaid
flowchart LR
    DEV["Developer<br/>source + manifest"]
    REG["Public/private registry"]
    RES["Resolver + lockfile"]
    BUILD["Isolated CI builder<br/>restricted identity"]
    STORE[("Artifact registry<br/>immutable digest")]
    VERIFY["Verification/policy gate"]
    DEPLOY["Deployment controller"]
    PROD["Production runtime"]
    SIG["Approved signer/provenance"]

    DEV --> RES
    REG --> RES
    RES --> BUILD
    BUILD --> STORE
    BUILD -. "Build metadata" .-> SIG
    STORE --> VERIFY
    SIG --> VERIFY
    VERIFY --> DEPLOY
    DEPLOY --> PROD
```

Đường tin cậy cần trả lời:

- Ai có thể **đổi manifest hoặc lockfile**?
- Ai có thể publish/replace package và ai xác thực nguồn?
- Resolver nhận **namespace/registry** nào? Có bị dependency confusion?
- Package install scripts có quyền network/filesystem/CI secrets nào?
- Artifact có được kiểm digest, signature, source-to-build binding?
- Ai có thể đổi **deployment reference** mà không qua review?
- Production có lấy dependency mới lúc startup hoặc runtime không?

### 2.3. Một dependency là một mức độ tin cậy được cấp

Thư viện chạy trong ứng dụng thường có khả năng truy cập memory, network, environment variables và process permissions giống ứng dụng. Nếu app có DB admin credential, một dependency bị chiếm có thể dùng quyền đó.

Vì vậy **least privilege cho runtime và build** là phần bù quan trọng cho pinning: không nên giả định “đã pin đúng hash” thì mã không thể độc hại, và cũng không nên cho CI runner đọc production secrets khi chỉ cần chạy unit tests.

## 3. Phân biệt các cơ chế “pin”

### 3.1. Version range không phải exact pin

Các ví dụ mang tính minh họa:

```text
^4.2.0       : có thể cho phép các bản 4.x sau 4.2.0 theo SemVer
~4.2.0       : thường cho phép các bản vá trong nhánh 4.2.x
>=4.2.0     : khoảng mở, thường khó kiểm soát
4.2.3        : exact version theo resolver ecosystem
image:stable : tag có thể đổi target
image@sha256:<digest> : tham chiếu content-addressed artifact
Git ref "v2" : tag có thể bị thay trỏ hoặc tái tạo tùy quyền
Git commit SHA : tham chiếu commit cụ thể, nhưng còn trust/availability
```

**Quan trọng:** Cú pháp và ý nghĩa range phụ thuộc ecosystem; `^0.x` và prerelease có semantics khác. Đừng áp một công thức npm cho Python, Maven hay Cargo.

### 3.2. Exact version khác content digest

Một package version `4.2.3` có thể trỏ đến artifact theo policy của registry. **Không mặc định** mọi registry bảo đảm artifact version bất biến theo cách giống nhau hoặc không có sự cố vận hành.

Một **cryptographic digest** ràng buộc tới bytes đã hash (trong giới hạn thuật toán và định dạng bytes). Nếu nguồn trả bytes khác với digest tin cậy, verification phải FAIL. Tuy nhiên digest chỉ chứng minh **bytes khớp expectation**, không chứng minh mã an toàn.

### 3.3. Bảng những gì mỗi cơ chế thực sự cho biết

| Cơ chế | Có thể cung cấp | Không tự chứng minh |
| --- | --- | --- |
| Exact version | Resolver chọn version cụ thể | Package source/authenticity, bytes thực tế |
| Lockfile | Resolved dependency graph và metadata theo format | Không có dependency độc hại; môi trường hoàn toàn tái lập |
| Artifact digest | Bytes trùng digest mong đợi | Digest ban đầu đáng tin; code an toàn |
| Package integrity hash | Artifact cài không sai khỏi digest trong lock | Lockfile không bị đổi trái phép |
| Signature | Artifact/attestation được ký bởi key/identity phù hợp | Signer không bị chiếm; build không độc hại |
| Provenance attestation | Liên hệ artifact với builder/source/workflow theo claim | Claims đúng nếu builder/issuer bị chiếm; test quality |
| SBOM | Danh sách thành phần trong phạm vi được đo | Hoàn toàn đầy đủ/chính xác và không có CVE |
| Vulnerability scan | Tín hiệu CVE/misconfig theo database thời điểm scan | Không có lỗ hổng chưa biết; reachability thực tế |
| Reproducible build | Có thể tạo bytes tương đương khi điều kiện đáp ứng | Nguồn/logic mã an toàn, builder trust đầy đủ |
| Canary deploy | Tác động quan sát trên một cohort hạn chế | Phát hiện mọi logic bomb/data exfiltration |

### 3.4. Tổ hợp kiểm soát hợp lý

Đối với một release nhạy cảm:

```text
Version manifest + lockfile
  + trusted dependency sources
  + artifact digest verification
  + restricted build environment
  + verified provenance/signatures where supported
  + security/reproducibility tests
  + immutable promotion reference
  + runtime least privilege and monitoring
```

Không có một ô checkbox đơn lẻ thay thế cả chuỗi.

## 4. SemVer không phải bảo đảm bảo mật

### 4.1. Semantic Versioning giải thích ý định compatibility

Trong hệ sinh thái sử dụng SemVer, major/minor/patch thường nhằm truyền đạt thay đổi tương thích API. Nhưng:

- Một bản **patch** vẫn có thể có bug, breaking behavior hoặc mã độc.
- Một bản **minor** có thể thêm dependency mới hoặc thay network behavior.
- Một bản **major** có thể sửa lỗ hổng nặng và nên nâng dù có breaking API.
- Package không nhất thiết tuân SemVer chuẩn dù tên phiên bản giống x.y.z.
- **Prerelease**, custom version và floating channels phải được phân tích riêng.

### 4.2. “Chỉ cho tự cập nhật patch” không thay review

Auto-update patch giúp giảm chậm bản vá, nhưng dependency compromise có thể nằm ngay trong bản patch. Đối với artifact có quyền cao hoặc tác động bảo mật, vẫn cần verification, changelog review khi phù hợp, tests và rollout.

### 4.3. “Không bao giờ nâng major” cũng rủi ro

Nếu phiên bản cũ hết hỗ trợ và chỉ bản major mới có security fix, việc giữ cũ vô thời hạn có thể tệ hơn migration có kiểm soát. Cần quyết định dựa trên **rủi ro của lỗ hổng và khả năng triển khai an toàn**, không chỉ số major.

### 4.4. Version pin đúng nghĩa theo lớp

```text
Application dependency -> exact resolved package artifact
Transitive dependency  -> resolved graph/lockfile + integrity
Build plugin           -> exact plugin version + source
Toolchain              -> approved runtime/compiler version or digest
Container              -> immutable image digest
CI action              -> reviewed full commit SHA/attestation policy
Deployment             -> approved artifact digest
Remote binary          -> digest + verified supplier/provenance
```

Mỗi lớp có **trust authority và update cadence** khác nhau; không dùng một file `versions.txt` thiếu verification rồi gọi toàn hệ thống đã được pin.

## 5. Lockfile: một bản ghi quyết định resolver, không phải giấy bảo đảm

### 5.1. Lockfile giải quyết điều gì?

Manifest khai báo yêu cầu. Resolver chọn phiên bản cụ thể và transitive graph. Lockfile lưu lựa chọn đó cùng metadata hỗ trợ kiểm tra, cho phép CI **cài đúng graph đã review** thay vì resolver lại ngoài ý muốn.

```text
manifest: app -> A ^2, B ^3

resolution T0:
  A 2.4.1
  B 3.2.0
  A -> C 1.7.3
  B -> C 1.7.3

lockfile:
  records exact resolved graph and integrity metadata

T1 install:
  frozen install must not silently resolve A 2.4.2
```

### 5.2. Lockfile phải được commit và review

Hãy coi lockfile là **artifact đầu vào có ảnh hưởng đến mã chạy**:

- Commit lockfile của ứng dụng/điểm build thích hợp.
- Review thay đổi transitive, registry URL, scripts, checksum và dependency count.
- Không cho CI tự “sửa lockfile rồi tiếp tục build” khi manifest/lock mismatched.
- Tránh merge lockfile conflict bằng cách giữ hai phần thủ công không chạy resolver.
- Dùng một package manager/lockfile có thẩm quyền cho từng project, không giữ nhiều lockfiles xung đột theo thói quen.

### 5.3. Frozen install là kiểm soát hữu ích

Một ví dụ:

```text
Developer:
  sửa manifest và lockfile qua lệnh upgrade có chủ ý
  chạy tests
  commit thay đổi đã review

CI:
  dùng frozen/clean installation
  nếu lock không khớp manifest -> FAIL
  nếu artifact hash không khớp -> FAIL
```

### 5.4. Những giới hạn thực tế

Lockfile không luôn khóa:

- Phiên bản OS packages ngoài package manager.
- Toolchain, compiler, system libraries.
- DNS, external APIs, remote scripts hay model/data downloaded ở runtime.
- Build flags, environment variables, time/locale/architecture.
- Lựa chọn platform-specific/optional packages theo hệ điều hành.
- Credentials/secrets/registry policy.

Để đạt reproducible build, phải quản lý các đầu vào tương ứng và **kiểm khả năng reproducibility**, không chỉ nhìn có một file `package-lock.json`.

## 6. Transitive dependencies và dependency graph

### 6.1. Mã không trực tiếp khai vẫn có quyền chạy

Ứng dụng gọi `invoice-parser`; package này gọi `zip-reader`; package sau lại phụ thuộc vào native parser. Một CVE trong native parser có thể ảnh hưởng hệ thống dù developer chưa từng viết tên package đó trong manifest.

```mermaid
flowchart TD
    APP["Billing API"]
    A["invoice-parser<br/>direct dependency"]
    B["http-client<br/>direct dependency"]
    C["zip-reader<br/>transitive"]
    D["native-codec<br/>transitive/native"]
    E["tls-utility<br/>transitive"]

    APP --> A
    APP --> B
    A --> C
    C --> D
    B --> E
```

### 6.2. Câu hỏi inventory

- Package nằm ở **production runtime, dev/build/test hay optional** scope?
- Có được load/executed trên code path nào không?
- Nó có install hooks, native modules hoặc network access?
- Package đó được resolve từ registry/namespace nào?
- Ai duyệt bản cập nhật cho **transitive** dependencies?
- Một direct parent có thể cần upgrade/replace để sửa transitive vulnerable package?

### 6.3. Không dùng override như giải pháp vĩnh viễn

Các cơ chế `overrides`, `resolutions` hoặc dependency constraints có thể ép một transitive version, nhưng:

- Dependency parent có thể không tương thích.
- API/ABI khác khiến bug runtime hoặc security bypass.
- Vulnerability fix trong một component có thể cần thay đổi parent.
- Override có thể che lấp nguyên nhân thật, kéo dài khi upstream đã sửa.

Ghi reason/owner/expiry và integration tests. Khi upstream update, cân nhắc bỏ override và trở lại compatibility path được hỗ trợ.

### 6.4. SBOM giúp thấy graph nhưng không bảo đảm đầy đủ

Software Bill of Materials (SBOM) có thể theo các chuẩn như SPDX hoặc CycloneDX. Cần hiểu:

- Được sinh từ source manifest, resolved build hay runtime artifact?
- Có include transitive, native, static-linked và system dependencies?
- Components có version, supplier, package URL/digest rõ?
- Những dependencies tải lúc runtime có xuất hiện?
- Ai xác thực SBOM liên kết với **đúng artifact digest**?

Không dùng một SBOM tạo trước build rồi coi chắc chắn phản ánh artifact đã deploy nếu build có thể kéo dependency khác.

## 7. npm: exact graph, clean install và lifecycle scripts

### 7.1. Manifest và lockfile

Một dự án Node.js có thể dùng:

```json
{
  "name": "billing-api",
  "private": true,
  "dependencies": {
    "invoice-parser": "4.2.3",
    "http-client": "2.8.6"
  },
  "devDependencies": {
    "test-runner": "1.3.1"
  }
}
```

**Các package/version ở đây chỉ là ví dụ giả định**, không là khuyến nghị package thật. Nếu dùng npm, `package-lock.json` ghi graph đã resolve và thường có integrity metadata cho tarballs. Cần commit file lock và review biến động của nó.

### 7.2. CI nên dùng `npm ci` khi phù hợp

```bash
# Trong CI sandbox với Node/npm phiên bản đã được kiểm soát:
npm ci
npm test
npm run build
```

`npm ci` được thiết kế cho clean, reproducible-style installs theo lockfile và sẽ fail khi manifest/lockfile không nhất quán, thay vì cập nhật lockfile để phù hợp. Tuy nhiên điều này **không đóng băng OS, Node runtime, install scripts hoặc tất cả external inputs**.

### 7.3. Không để CI auto-resolve ngoài review

Phản ví dụ:

```bash
# Không dùng pattern này để bảo đảm exact dependencies:
npm install
npm run build
git add package-lock.json
```

Nếu pipeline tự sửa lockfile hoặc commit bản mới sau build, graph được dùng có thể chưa từng được người có thẩm quyền review. Developer có thể chạy update có chủ ý, nhưng CI release phải kiểm **đúng graph đã duyệt**.

### 7.4. Install scripts là đường thực thi mã

Một package có thể dùng lifecycle scripts như `preinstall`/`postinstall` để tải binary hoặc chạy lệnh. Khi cài, chúng có thể thừa hưởng quyền của CI runner.

Biện pháp:

- Hạn chế quyền process/runner và network access.
- Dùng registry mirror/allowlist và verified artifact source.
- Xem thay đổi lifecycle scripts/dependency contents theo risk tier.
- Cân nhắc chế độ không chạy scripts khi workflow hỗ trợ, nhưng **đánh giá những package cần native builds hoặc codegen**; không đơn giản bỏ scripts rồi tin build vẫn đúng.
- Không đưa production secrets vào job chỉ thực hiện dependency resolution.

### 7.5. `npm audit` là một tín hiệu, không là chính sách hoàn chỉnh

Vulnerability audit có thể cung cấp findings, nhưng cần đánh giá:

- Package có nằm trong production graph không?
- Phiên bản affected đã thực sự được install?
- Reachable vulnerable functionality có tồn tại không?
- Có fixed version phù hợp không?
- Có exploit hiện hữu, exposure hoặc compensating controls không?
- Tool/database có false positives, thiếu package metadata hoặc lag không?

Không dùng số CVE tổng hoặc `audit --fix` không review làm cơ chế tự quyết định deploy production.

### 7.6. Pin toolchain và registry

Một lockfile generated bởi npm version khác có thể dùng format/resolution khác. Chọn Node/npm version đã được kiểm soát trong CI image hoặc tool manager, và cấu hình registry URL/credentials scoped; không để dependency có cùng tên từ namespace public thay thế private package.

## 8. pnpm/Yarn và monorepo: đóng băng graph thật sự dùng

### 8.1. pnpm frozen lockfile

Trong dự án pnpm, `pnpm-lock.yaml` có thể đóng vai trò resolved graph; CI có thể:

```bash
pnpm install --frozen-lockfile
pnpm -r test
```

Ví dụ giả định workspace và lệnh test. **Pin version package manager** bằng cơ chế phù hợp (ví dụ toolchain/corepack workflow đã duyệt), thay vì mỗi developer dùng một phiên bản bất kỳ.

### 8.2. Yarn có cơ chế riêng

Yarn (đặc biệt các dòng phiên bản khác nhau) có lệnh/cấu trúc lockfile và kiểm frozen/immutable khác. Ví dụ một số workflow dùng `yarn install --immutable`; không dùng `--frozen-lockfile` như quy tắc chung cho mọi phiên bản Yarn.

### 8.3. Monorepo và lockfile scope

Trong monorepo:

- Một thay đổi vào package A có thể đổi hoisting/peer dependencies của package B.
- Lockfile chung có thể chứa packages phục vụ nhiều runtime targets.
- Một merge conflict không xử lý đúng có thể làm graph khác mong đợi.
- CI build chỉ một subset phải xác định **lockfile snapshot và workspace version** được dùng.

Nên kiểm `diff` của graph và chạy tests cho các consumers bị ảnh hưởng, không chỉ package có manifest đổi trực tiếp.

### 8.4. Private packages và dependency confusion

Giả sử `@company/internal-auth` đáng lẽ chỉ từ private registry. Nếu toolchain được cấu hình sai scope hoặc fallback public, một package cùng tên từ attacker có thể được chọn.

Biện pháp:

- Cấu hình **registry routing theo namespace**.
- Khoá quyền publish/private package management.
- Verify resolved URLs và metadata từ trusted registries.
- Không dùng credentials có quyền publish trong read-only install jobs.
- Audit thay đổi từ private tới public registry trong lockfile.

Không xem việc version number trùng là bằng chứng hai package đến từ cùng publisher.

## 9. Python: exact requirements, hashes và build từ source

### 9.1. `==` cố định phiên bản nhưng chưa đầy đủ

```text
# requirements.in (ý định trực tiếp, ví dụ)
web-framework==3.1.4
serialization-lib==2.0.2
```

Các tên/phiên bản chỉ minh họa. Một file `requirements.txt` có direct pins vẫn có thể kéo **transitive dependencies** nếu chưa được resolve/pin đầy đủ, hoặc có behavior khác theo platform markers/extras.

### 9.2. Hash-checking mode

Pip hỗ trợ hash-checking mode với `--require-hashes`. Ví dụ định dạng (hash placeholders không thể dùng cài thật):

```text
# requirements.txt (minh họa cú pháp, KHÔNG chạy với hash giả)
serialization-lib==2.0.2 \
    --hash=sha256:<trusted-wheel-hash-for-platform-A> \
    --hash=sha256:<trusted-sdist-hash-if-approved>

web-framework==3.1.4 \
    --hash=sha256:<trusted-wheel-hash>
```

```bash
python -m pip install --require-hashes -r requirements.txt
```

Trong chế độ này, **các dependencies cần exact pins và hashes theo quy tắc pip**; những dependencies transitively resolved phải có entries hợp lệ, không chỉ hai dòng minh họa. Hashes phải lấy từ quá trình resolution/review đáng tin, không mù quáng copy từ một trang attacker điều khiển sau sự cố.

### 9.3. Build source distributions không tương đương wheel pin

Một source distribution (`sdist`) có thể chạy build backend, kéo build requirements và tạo wheel dựa vào environment/compiler. Khi cần bảo đảm cao hơn:

- Kiểm **wheel artifacts theo platform** được phê duyệt.
- Pin build dependencies, toolchain, index/registry và environments.
- Cân nhắc build một lần trong isolated builder rồi promote **wheelhouse/artifact digest** cho runtime installs.
- Xác thực provenance/signature khi cơ chế cung cấp và policy yêu cầu.

Hash của sdist chứng minh bytes nguồn, không chứng minh produced wheel bytes luôn giống nhau nếu build inputs không cố định.

### 9.4. Constraints và lock tools

Các công cụ resolution/lock của Python có thể tạo fully resolved graph/hashes theo ecosystem. Dù dùng pip-tools, uv, Poetry hay hệ thống khác, cần hỏi:

- Lock có pin transitive, extras, environment markers và platform-specific artifacts?
- CI có **chế độ không tự resolve khác** hay không?
- Build isolation có lấy các dependencies ngoài lock không?
- Registry credentials và index routing đã đúng?
- Update bot có tạo PR để review lock diff không?

**Không gọi mọi file `constraints.txt` là lockfile đầy đủ**: constraints có thể giới hạn version nhưng không tự xác định toàn bộ dependencies cần cài.

## 10. Java/Gradle: version catalog, dependency locking và verification

### 10.1. Không nhầm version catalog với lock

Gradle version catalog giúp quản lý phiên bản dependencies/plugins từ một nơi, nhưng nó **không tự đóng băng toàn bộ resolved transitive dependency graph**. Để kiểm chặt cần dependency locking và verification phù hợp.

Ví dụ Kotlin DSL:

```kotlin
// build.gradle.kts — cấu hình minh họa
dependencyLocking {
    lockAllConfigurations()
}

dependencies {
    implementation("org.example:verified-library:2.4.1")
    testImplementation("org.example:test-support:1.7.0")
}
```

`org.example` và các versions là placeholder; không được hiểu là artifacts có thật.

### 10.2. Generate và review locks

```bash
# Chạy trong môi trường build được kiểm soát.
./gradlew dependencies --write-locks
./gradlew test
```

Sau đó review/commit lock state được sinh. Chỉ có lockfiles của các configurations **đã resolve**; cần bảo đảm những configurations dùng khi build/release đã được cover và CI không âm thầm ghi lại locks.

### 10.3. Dependency verification

Gradle có cơ chế dependency verification metadata cho checksums/signatures theo cấu hình. Khi bootstrap:

```bash
# Chỉ minh họa bước bootstrap; output phải được review.
./gradlew --write-verification-metadata sha256 help
```

Chạy lệnh này không tự chứng minh downloaded files đáng tin. Cần **review trusted origin và generated verification metadata**, không lấy hash đầu tiên nhận từ nguồn chưa xác minh làm chuẩn để tự hợp thức hóa artifact độc hại.

### 10.4. Build plugins và wrapper

Không chỉ lock runtime dependencies:

- Pin versions của plugins, code generators, annotation processors.
- Review plugin repositories và resolution strategy.
- Pin/verify **Gradle wrapper distribution** theo chính sách, bảo vệ `gradle-wrapper.jar` và `gradle-wrapper.properties`.
- Hạn chế network/secrets cho build scripts/plugins.
- Kiểm JNI/native dependencies và Docker build toolchain.

Một plugin build chạy trong CI có thể có quyền đọc source và secrets cao hơn thư viện runtime.

### 10.5. Dynamic versions là điểm drift

```kotlin
// KHÔNG nên dùng cho release có yêu cầu khóa nghiêm ngặt:
implementation("org.example:verified-library:2.+")
// hoặc dùng version ranges/snapshot changing modules không kiểm soát.
```

Ngay cả khi lock tạm ổn, việc upgrade hoặc resolve lại có thể chọn bản mới ngoài ý muốn. Cần policy rõ cho changing/dynamic modules và repository snapshots.

## 11. Maven: dependency và plugin versions phải rõ ràng

### 11.1. Ví dụ POM minh họa

```xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>org.example.training</groupId>
  <artifactId>billing-api</artifactId>
  <version>1.0.0</version>
  <dependencies>
    <dependency>
      <groupId>org.example</groupId>
      <artifactId>verified-library</artifactId>
      <version>2.4.1</version>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
    </plugins>
  </build>
</project>
```

Phiên bản compiler plugin trong ví dụ chỉ phục vụ cấu trúc, **không đại diện latest hay phiên bản khuyến nghị hiện tại**. Cấu hình Maven đầy đủ có parent POM, BOM, dependencyManagement, profiles, pluginManagement và repositories.

### 11.2. Dependency mediation khác lockfile

Maven có cơ chế quản lý/resolve transitive versions (ví dụ dependency mediation/dependencyManagement). **Exact direct versions và BOM không tự tương đương một lockfile toàn bộ graph** trong mọi mô hình. Cần kiểm:

- Effective POM và dependency tree cho profile/môi trường build.
- Plugin versions, parent/BOM versions.
- Không dùng `LATEST`/`RELEASE` hoặc version ranges không kiểm soát trong release.
- Snapshot repository policy; tránh thay artifact under same changing coordinate.
- Checksum/signature verification theo repository manager/proxy chính sách.
- Promoted artifacts từ trusted repository.

### 11.3. Không để CI tùy chọn mirror

Một mirror/repository config thay đổi có thể chuyển artifact coordinate từ trusted internal repository sang public source. Kiểm `settings.xml`, credentials, repository IDs và publish permissions; không mang credentials có quyền deploy vào job chỉ compile.

### 11.4. Plugin và parent POM là dependency có quyền cao

Một Maven plugin có thể chạy code ngay trong build, parent POM có thể thay build lifecycle và repositories. Cần review tương đương runtime dependency, không chỉ nhìn `<dependencies>`.

## 12. Go Modules: module versions, checksums và replace

### 12.1. `go.mod` + `go.sum`

```go
module example.invalid/billing

go 1.23

require example.invalid/parser v1.4.2
```

```text
go.sum:
  verified hashes for module versions used by build
  (actual entries generated by Go tooling)
```

`go.sum` ghi checksums của module content và `go.mod` dependencies đã được sử dụng/tra cứu, **không đơn giản là lockfile đủ mọi phiên bản của mọi build**. Go module resolution có các quy tắc cụ thể như minimal version selection; cũng cần xét toolchain version, build tags và replacements.

### 12.2. Verify graph và provenance

```bash
go mod verify
go list -m all
go test ./...
```

Những lệnh trên giúp phát hiện khác biệt/cấu trúc build, nhưng không bảo đảm code an toàn hoặc toolchain reproducibility. Module checksum mechanisms có behavior riêng đối với private modules và proxy settings.

### 12.3. `replace` và local paths

`replace` có thể trỏ tới module fork, branch/version khác hoặc local path. Đây là thay đổi trust source đáng review. Một local directory replacement không tự tạo artifact có thể tái lập trên CI.

### 12.4. Private module và `GOPRIVATE`

Private module paths/proxy/sumdb configuration cần xác định rõ trust model. Không gửi tên private package/credentials tới public proxy không được phép; cũng không tắt mọi checksum/trust validation chỉ vì private repository.

## 13. Rust/Cargo: lockfile, source và build scripts

### 13.1. `Cargo.toml` vs `Cargo.lock`

`Cargo.toml` khai báo constraints; `Cargo.lock` ghi resolved graph. Đối với application/binary releases, commit lockfile và dùng **locked/frozen-style CI** theo workflow phù hợp:

```bash
cargo build --locked
cargo test --locked
```

`--locked` kiểm lockfile không cần thay đổi. `--frozen` có thêm semantics về offline/network, nên chọn theo nhu cầu CI; không tự coi offline là bảo đảm source đáng tin.

### 13.2. `build.rs` và procedural macros

Rust dependencies có thể chạy **build scripts/procedural macros** trong quá trình build. Một dependency thuộc dev/build scope vẫn có khả năng ảnh hưởng build artifacts hoặc đọc environment. Hạn chế build runner privileges và network, review nguồn/registry/fork.

### 13.3. Crates.io và Git dependencies

Một dependency từ Git branch/tag không tương đương pin immutable source. Cần kiểm resolved commit trong lockfile, repository ownership và provenance, tránh sử dụng mutable branch khi tạo release.

### 13.4. Platform/native packages

Cargo.lock không tự khóa C compiler, linker, system OpenSSL hoặc native packages. Với artifacts nhạy cảm, quản lý toolchain/base image và kiểm integration với target platform.

## 14. Container images: tag là tên, digest là identity của artifact

### 14.1. Mutable tags

```dockerfile
# PHẢN VÍ DỤ cho release có yêu cầu pin nghiêm ngặt:
FROM runtime.example.invalid/app-base:latest
```

Tag có thể được cập nhật, và hai lần build ở hai thời điểm nhận bytes khác nhau. Kể cả `:1.2.3` cũng **không tự là immutable** nếu registry cho repoint hoặc dữ liệu bị thay.

### 14.2. Pin theo digest

```dockerfile
# Đây là cú pháp mẫu; thay <verified-digest> bằng sha256 thực từ nguồn tin cậy.
FROM runtime.example.invalid/app-base@sha256:<verified-digest>

WORKDIR /app
COPY ./dist /app
USER 10001:10001
CMD ["node", "server.js"]
```

Dockerfile không thực sự build được với placeholder; bản production cần một digest hợp lệ và tương thích platform. Pin digest ngăn base image tự đổi bytes khi tag dịch chuyển, **không có nghĩa image cũ không có CVEs**.

### 14.3. Multi-architecture digest nuance

Một image reference có thể trỏ tới **manifest list/index digest** với nhiều platform-specific manifests. Nếu architecture thay đổi, actual platform image bytes có thể khác dù top-level index digest không đổi. Ghi rõ:

- Digest của index hay platform manifest?
- Target architecture(s).
- Policy cho per-platform verification/scan.
- Runtime image ID và chain thực tế được deploy.

### 14.4. OS packages bên trong Docker build

```dockerfile
# Dù FROM đã pin, lệnh này có thể lấy OS packages mới theo thời gian:
RUN apt-get update && apt-get install -y some-system-library
```

Lệnh lấy packages từ mutable repository, có thể làm build không tái lập. Cần quản lý **OS package versions/snapshots/mirror/integrity**, hoặc build/promote base image đã được duyệt; đồng thời lập kế hoạch patch CVEs.

### 14.5. Runtime pin ở Kubernetes/deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: billing-api
  template:
    metadata:
      labels:
        app: billing-api
    spec:
      containers:
        - name: billing-api
          image: registry.example.invalid/billing-api@sha256:<approved-digest>
          securityContext:
            runAsNonRoot: true
```

Đây là YAML sơ đồ minh họa; digest placeholder không hợp lệ để deploy. Admission policy cần kiểm **approved registries/digests/provenance** nếu threat model đòi; một release pipeline không được tự deploy `:latest` ngoài approved path.

## 15. CI/CD actions và reusable workflows: pin cả code có quyền triển khai

### 15.1. CI là một môi trường thực thi đặc quyền

Một third-party action trong CI có thể có khả năng:

- Đọc source code, files và artifact của repository.
- Truy cập environment và tokens do workflow cấp.
- Sửa artifact được tạo hoặc metadata của build.
- Đẩy dữ liệu ra network nếu egress không giới hạn.
- Đổi release output hoặc lén thêm binary vào image.

Do đó **pin CI dependencies không kém quan trọng pin runtime libraries**.

### 15.2. Mutable tag và full commit SHA

```yaml
# KHÔNG dùng tags mutable làm duy nhất identity của một action nhạy cảm:
steps:
  - uses: vendor/security-sensitive-action@v2
```

Một ví dụ có full commit SHA (chuỗi trong ví dụ chỉ để giải thích cấu trúc, cần thay bằng commit đã xác minh của repo/thực tế):

```yaml
steps:
  - name: Run reviewed action
    uses: vendor/security-sensitive-action@0123456789abcdef0123456789abcdef01234567
```

**Pin full SHA** hạn chế rủi ro tag được dời đến code mới ngoài review. Nhưng nó không tự đảm bảo:

- Repository/commit đó không độc hại.
- Action không tải thêm mã bằng `curl` hoặc package manager lúc chạy.
- Dependency nội bộ của action đã được pin.
- GitHub-hosted action/runtime/platform không thay đổi ngoài phạm vi kiểm.
- SHA được chọn từ nguồn tin cậy.

### 15.3. Least privilege cho workflow permissions

```yaml
# Snippet minh họa trong workflow GitHub Actions.
permissions:
  contents: read

jobs:
  verify-dependencies:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout reviewed source
        uses: actions/checkout@<reviewed-full-commit-sha>
      - name: Run validation
        run: echo "Dependency policy validation step"
```

`<reviewed-full-commit-sha>` không phải ref hợp lệ cho workflow chạy thật. Việc pin action **phải đi cùng permissions, secret handling, pull-request trust boundaries và runner isolation**. `ubuntu-latest` cũng là một moving environment label, không cung cấp reproducibility tuyệt đối.

### 15.4. Pull request từ fork và secrets

Không cho untrusted PR code hoặc package install scripts tiếp xúc production deployment tokens chỉ vì action đã pin SHA. Tách:

```text
PR validation:
  untrusted source + ephemeral restricted runner
  read-only minimal token, no production secrets

Protected release:
  reviewed commit + artifact digest + approved CI identity
  separate permissions and protected environment approvals
```

Các sự kiện workflow có semantics khác nhau; đặc biệt những workflow chạy với quyền cao trên nội dung PR chưa tin cậy cần được threat model kỹ.

### 15.5. Review việc nâng SHA

Update bot có thể gửi PR từ commit A tới B. Reviewer cần:

1. Xác minh repository/action thật sự thuộc nhà cung cấp mong đợi.
2. Kiểm diff/changelog, quyền và những thay đổi của scripts/downloads.
3. Kiểm nguồn của SHA mới.
4. Chạy policy/test trong CI không đặc quyền.
5. Chỉ promote sang trusted deployment workflow khi đã qua gates.

Không cho bot có quyền **approve và merge chính PR của nó** với thay đổi security-sensitive, trừ khi policy rủi ro đã được xây dựng chặt và đánh giá độc lập.

## 16. Remote installers, curl-pipe-shell và binary downloads

### 16.1. Một URL không phải pin

```bash
# PHẢN VÍ DỤ: nội dung remote script có thể thay giữa hai lần chạy.
curl -fsSL https://downloads.example.invalid/install.sh | sh
```

Dù HTTPS xác thực connection tới endpoint đúng theo trust store, nó **không chứng minh** script từ cùng một bản đã review, không có compromise tại publisher/CDN hoặc không tải dependencies không kiểm soát.

### 16.2. Quy trình tải binary có kiểm soát

```text
1. Xác định tool, publisher và version cụ thể.
2. Chọn artifact cho platform/architecture.
3. Lấy expected digest/signature từ nguồn trusted độc lập.
4. Download qua protected transport.
5. Verify digest; nếu có, verify signature và expected identity.
6. Không chạy khi mismatch hoặc thiếu required verification.
7. Lưu/promote artifact đã duyệt vào internal immutable repository.
8. Dùng least-privilege runtime để chạy.
```

### 16.3. Minh họa kiểm checksum

```bash
# Linux example: chỉ chạy sau khi có verified digest thực,
# không dùng placeholder bên dưới như một giá trị tin cậy.
curl --fail --location --output tool.bin \
  "https://downloads.example.invalid/tool/v1.2.3/tool-linux-amd64"
printf '%s  %s\n' '<trusted-sha256-hex>' 'tool.bin' | sha256sum --check
```

Nếu expected digest lấy từ **cùng trang vừa bị compromise** và không có trust channel khác, việc hash match không bảo vệ khỏi một publisher/hosting compromise. Hash check chủ yếu phát hiện **bytes không khớp expectation**.

### 16.4. Chữ ký số giúp gì hơn hash?

Một signature có thể ràng buộc artifact tới một signing key/identity nếu:

- Verifier biết expected signer/key/issuer từ **trust policy**.
- Signature và artifact binding chính xác.
- Certificate chain/transparency/log policy được kiểm khi áp dụng.
- Key rotation/revocation/expiry semantics được hiểu.
- Verifier không chỉ xem kết quả boolean do người gửi artifact tự khai.

Một chữ ký hợp lệ **không tự đảm bảo** mã không độc hại nếu signer bị chiếm hoặc publisher cố ý đưa mã xấu.

### 16.5. Mirror và caching

Internal mirror giảm phụ thuộc internet trong build và có thể bảo vệ trước package biến mất. Nhưng một mirror không tự đảm bảo trust:

- Ai có quyền import packages?
- Import có verify origin/integrity?
- Mirror có cho overwrite version cũ không?
- Có chính sách quarantine package bị nghi độc hại?
- Mirror logs/retention/snapshot có hỗ trợ điều tra?
- Mirror có khả năng phục hồi khi origin registry offline?

Không cho build tùy ý fallback từ approved mirror sang arbitrary public URL chỉ vì mirror timeout.

## 17. Signatures, attestations và supply-chain provenance

### 17.1. Provenance là câu chuyện artifact được tạo ra thế nào

Một attestation có thể mô tả:

```json
{
  "subject": {
    "name": "billing-api",
    "digest": {
      "sha256": "<illustrative-artifact-digest>"
    }
  },
  "buildDefinition": {
    "sourceRepository": "trusted-org/billing-api",
    "sourceCommit": "<reviewed-source-commit>",
    "buildWorkflow": "protected-release"
  },
  "runDetails": {
    "builderIdentity": "approved-ci-builder",
    "buildInvocationRef": "run-901"
  }
}
```

Đây là **định dạng khái niệm**, không phải predicate schema SLSA/in-toto hợp lệ nguyên vẹn. Attestation muốn có giá trị phải được ký/xác thực và **bind đúng subject digest**.

### 17.2. Cần verify claim dựa trên policy

Một deployment controller không nên chỉ hỏi “artifact có chữ ký bất kỳ không?”. Cần kiểm:

- **Artifact digest** đúng image/build được yêu cầu.
- Identity signer/issuer đúng expected namespace/workflow.
- Provenance source repo và commit thuộc branch/release đã được duyệt.
- Builder/environment thuộc trusted build platform.
- Attestation predicate type/version và claims liên quan đúng format.
- Revocation/expiry/transparency log policy nếu cơ chế dùng.
- Không có thủ thuật thay artifact giữa verify và deploy.

### 17.3. SLSA và in-toto không phải một nút bật

Những framework/format như SLSA, in-toto giúp mô hình hóa provenance và trust. Mức bảo đảm phụ thuộc **thực tế isolation, tamper-resistance, build platform và verification**, không chỉ claim `SLSA=true`.

Nếu một workflow tự chạy script trên laptop rồi tự ký “trusted build”, provenance có thể là lời khai của chính môi trường dễ bị chiếm. Cần đánh giá **builder trust**.

### 17.4. Keyless signing và expected identity

Các cơ chế như Sigstore có thể dùng identity-based signing và transparency services. Keyless không có nghĩa “không cần trust policy”: verifier vẫn phải kiểm identity/issuer, artifact digest, certificate conditions và các assertions phù hợp.

Không chấp nhận một signature bất kỳ từ bất kỳ identity chỉ vì verification command báo cryptographic signature valid.

### 17.5. “Pin signer” cũng cần lifecycle

Keys/identities có thể rotate. Nếu pin một certificate fingerprint tuyệt đối không có cơ chế thay đổi, release có thể outage khi rotation. Nếu tin bất kỳ key mới nào, bảo mật mất ý nghĩa.

Thiết kế **trusted identity/issuer policy và rotation procedure**, review thay đổi authority, giữ evidence để kiểm artifacts lịch sử.

## 18. Reproducible builds và hermeticity

### 18.1. Hai khái niệm liên quan nhưng khác nhau

- **Reproducible build:** xây cùng source và định nghĩa build đã kiểm soát trong môi trường phù hợp cho ra artifact bytes giống nhau theo tiêu chí được chọn.
- **Hermetic build:** build không dựa vào đầu vào không khai báo hoặc không kiểm soát như network/time/environment bên ngoài, trong phạm vi hệ thống build.

Một build có lockfile **không tự hermetic**. Một hermetic build có thể vẫn chứa dependency độc hại đã được pin.

### 18.2. Các nguồn nondeterminism

| Nguồn | Ví dụ | Control |
| --- | --- | --- |
| Timestamp | Build nhúng thời gian hiện tại | Deterministic timestamp policy |
| Locale/timezone | Sort/output khác theo môi trường | Standardized locale/zone |
| Compiler/toolchain | Different tool versions | Toolchain artifact digest |
| File ordering | Archive iteration order | Deterministic archive process |
| Randomness | Generated IDs/nonce trong artifact metadata | Reproducible build parameters khi phù hợp |
| Network | Script tải latest release | Explicit pinned input/offline mirror |
| OS packages | apt/yum update không khóa snapshot | Approved OS/package repository snapshot |
| Native dependencies | Linker/system libraries khác | Controlled base image/toolchain |
| Secrets | Values inject vào build artifacts | Separate runtime injection, secret scanning |
| Architecture | amd64/arm64 results khác | Platform-aware build/provenance |

### 18.3. Rebuild để đối chiếu

Một quy trình có thể:

```text
Signed source release + locked inputs
   -> Builder A -> Artifact digest D1
   -> Builder B -> Artifact digest D2

If D1 == D2 under agreed reproducibility criteria:
   improves confidence in build provenance
Else:
   investigate nondeterminism or compromise
```

Điều này có thể tăng tin cậy, nhưng độc lập thực tế của builders và input sources phải được xét. Hai builder cùng bị compromise không phải two independent witnesses.

### 18.4. Reproducibility không có nghĩa tất cả bytes đều phải giống

Một số artifact chứa chữ ký/timestamp hoặc metadata cố ý không deterministic. Có thể xác định **normalized comparison hoặc reproducible core** trong policy. Đừng giả rằng hash khác đồng nghĩa mã độc; cũng đừng bỏ qua mọi mismatch mà không điều tra.

### 18.5. Build secrets và supply-chain blast radius

Không để dependency install script đọc:

```text
PRODUCTION_DATABASE_PASSWORD
KMS_SIGNING_KEY
DEPLOYMENT_TOKEN_WITH_ADMIN_SCOPE
CUSTOMER_EXPORT_CREDENTIAL
```

Tách PR/test job khỏi protected release. Dùng short-lived identity/tokens đúng audience và resource scope; build artifacts chỉ được ký/publish bằng một bước được bảo vệ riêng.

## 19. Vulnerability management: không đồng nhất CVE với rủi ro thực tế

### 19.1. Một CVE là tín hiệu cần phân loại

Một scanner báo CVE trong parser ở container image. Cần hỏi:

- Component có nằm trong **đúng deployed artifact** không?
- Bản được cài là version affected thật hay có downstream backport?
- Dịch vụ có load/use vulnerable functionality?
- Actor từ internet hoặc tenant khác có thể chạm code path?
- Có exploit hoặc active exploitation được xác thực?
- Có fixed version, patch hoặc mitigation được vendor xác nhận?
- Update có breaking change ảnh hưởng authentication/availability không?
- Có còn đường exploit qua transitive/system component khác?

### 19.2. EPSS/CVSS/KEV/VEX có vai trò gì?

Các nguồn đánh giá như CVSS (mức nghiêm trọng kỹ thuật), EPSS (dự báo khả năng bị khai thác), catalog known exploited vulnerabilities và VEX (tuyên bố về khả năng sản phẩm bị ảnh hưởng) có thể bổ trợ phân loại.

Nhưng:

- Các thước đo/feeds có coverage, độ mới và giới hạn riêng.
- VEX không phải tấm vé bỏ qua review; cần đánh giá **provenance và lý do not affected**.
- Một CVE có score cao nhưng không reachable có thể khác nguy cơ so với một lỗ hổng có active exploit trong public endpoint.
- Một dependency độc hại **chưa có CVE** vẫn có thể là sự cố nghiêm trọng.

### 19.3. Rủi ro cập nhật vs rủi ro giữ nguyên

| Phương án | Lợi ích | Rủi ro |
| --- | --- | --- |
| Giữ version cũ | Không thay behavior ngay | CVE tồn tại, hết hỗ trợ, technical debt |
| Upgrade patch | Có thể giảm CVE nhanh | Regression/compromised patch release |
| Upgrade major | Hỗ trợ dài hạn, sửa API/security model | Migration, breaking behavior |
| Backport fix | Ít đổi API | Phải xác minh nguồn patch và chịu chi phí bảo trì |
| Vendor fork | Có quyền kiểm code/patch | Trở thành maintainer, provenance burden |
| Replace dependency | Giảm trust/attack surface lâu dài | Integration cost, feature loss |
| Compensating control tạm | Giảm exposure trong khi chờ fix | Có thể không đủ, dễ bị quên |

### 19.4. “Update ngay tất cả” không phải chiến lược

Bulk update hàng trăm packages cùng lúc khó xác định nguyên nhân lỗi; cũng có thể đẩy code mới chưa review vào môi trường đặc quyền. Quy trình nên hỗ trợ **cập nhật nhỏ, có ưu tiên, tự động hóa có gates và exception minh bạch**.

### 19.5. “Không có fix” không phải lý do bỏ theo dõi

Khi chưa có fixed version:

1. Kiểm khả năng bị ảnh hưởng thật sự.
2. Áp dụng network/isolation/feature mitigation theo khuyến cáo phù hợp.
3. Xem xét thay/fork/remove dependency.
4. Ghi owner, deadline/reassessment và evidence.
5. Theo dõi disclosure/update mới.
6. Không gắn `ignore permanently` trong scanner mà không có review.

## 20. Dependency inventory, SBOM và nguồn sự thật

### 20.1. Ba inventory cần phân biệt

```text
Source dependency intent:
  package manifests, direct requirements, declared tools

Resolved build inventory:
  lockfile, actual downloads, compiler/build dependencies

Deployed artifact inventory:
  image digest, system packages, embedded modules, runtime imports
```

Một số dependencies chỉ xuất hiện ở một hoặc hai lớp; chính sách cần biết đang quét/lập báo cáo ở đâu.

### 20.2. SBOM gắn artifact digest

Một report `billing-api includes vulnerable-lib 1.0` chỉ có giá trị nếu biết **billing-api phiên bản/digest nào**. Kết hợp SBOM với artifact identity và build provenance:

```text
artifact:
  registry.example.invalid/billing-api@sha256:<approved-digest>

SBOM:
  describes same artifact digest

attestation:
  signed by approved build identity
  source commit + build workflow + subject digest

deployment:
  admission verifies digest/policy
```

### 20.3. SBOM drift

Một container có OS packages được cài lúc runtime hoặc plugin tải động có thể tạo drift giữa SBOM build-time và runtime. Đánh giá dynamic extensions, autoupdate agents, remote code loading và job sidecars.

### 20.4. Không log credentials trong inventory

SBOM/artifact metadata có thể tiết lộ private package names/repository structure. Bảo vệ quyền đọc, không đưa tokens, private registry credentials hoặc internal download URLs chứa secrets vào metadata có thể public.

### 20.5. Provenance chain cần được kiểm từ build tới deploy

Không đủ nếu CI tạo SBOM cho image digest D1 nhưng deployment bằng tag chuyển sang D2. Cần **promote exact digest** và chặn image được thay sau khi signature/attestation verification.

## 21. Quy trình cập nhật an toàn từ đầu đến cuối

### 21.1. Bản cập nhật phải là một thay đổi có identity rõ

Đầu vào của một update review:

```text
Dependency:
  ecosystem/package/module
  source registry or repository identity

Before:
  version/digest
  dependency graph and policy context

After:
  candidate version/digest
  new graph including transitive changes

Reason:
  CVE, supported version, bug fix, compatibility, EOL,
  functional change or proactive maintenance

Evidence:
  changelog/source review, integrity/provenance, SBOM delta,
  tests, rollout plan, owner and rollback reference
```

Không định nghĩa một PR bằng thông điệp “update dependencies” khi thực tế đổi hàng trăm packages không liên quan và thay cả compiler; rất khó xác minh mục tiêu.

### 21.2. State machine đề xuất

```mermaid
stateDiagram-v2
    [*] --> DETECTED: CVE or planned update
    DETECTED --> TRIAGED: owner + impact
    TRIAGED --> CANDIDATE: verified source/version
    TRIAGED --> REJECTED: not applicable / bad source
    CANDIDATE --> REVIEWED: graph + provenance reviewed
    REVIEWED --> BUILT: restricted reproducible-style build
    BUILT --> TESTED: security/integration tests pass
    TESTED --> STAGED: signed artifact digest
    STAGED --> CANARY: controlled rollout
    CANARY --> PROMOTED: monitors + gates pass
    CANARY --> ROLLED_BACK: regression/incident
    PROMOTED --> MONITORED: runtime verification
    REJECTED --> [*]
    ROLLED_BACK --> TRIAGED: new mitigation
    MONITORED --> [*]
```

Mỗi transition có **owner, evidence và condition**. Ví dụ `CANDIDATE→REVIEWED` không có nghĩa chỉ vì một bot mở PR là package đã được tin.

### 21.3. Bước 1 — Triaging

1. Xác định package và version trong **actual deployed graph**.
2. Kiểm nguồn tin và tính chính xác của advisory, fixed versions.
3. Đánh giá reachability, exposure, privileges và exploitability.
4. Xác định các services/images bị ảnh hưởng.
5. Chọn deadline và độ ưu tiên dựa trên policy/rủi ro.
6. Ghi nhận nếu không ảnh hưởng, nhưng phải có **lý do có thể kiểm chứng**, không chỉ gắn “false positive”.

### 21.4. Bước 2 — Tạo candidate

- Lấy version/artifact từ approved publisher/registry.
- Kiểm package metadata và changes của publisher/maintainer.
- Cập nhật manifest và **resolved lockfile** đồng bộ.
- Review transitive additions/removals, scripts, permissions.
- Pin toolchain/base/CI actions liên quan.
- Không tự động đổi tên package sang lookalike hoặc public fork không phê duyệt.

### 21.5. Bước 3 — Validate

- Build trong restricted environment.
- Verify integrity/provenance theo policy.
- Scan vulnerability/licenses/secrets khi phù hợp.
- Chạy unit/integration/security regression tests.
- Test business invariants và performance/compatibility.
- Generate SBOM gắn **đúng artifact digest**.
- Chặn network/publish/deploy credentials không cần cho job validation.

### 21.6. Bước 4 — Promote

- Publish artifact vào immutable registry với digest.
- Ký/attest bằng trusted release identity trong protected workflow.
- Staging deploy bằng **chính artifact digest** sẽ đưa production.
- Canary/gradual rollout tùy business impact.
- Production admission xác minh source/digest/attestation và policy.
- Theo dõi lỗi/rủi ro sau deploy.

### 21.7. Bước 5 — Monitor và kết thúc

Một update chỉ “đã merged” không có nghĩa “đã bảo vệ production”. Kiểm:

- Những deployments nào đã dùng digest mới?
- Có node/region vẫn chạy dependency vulnerable cũ?
- Có phát sinh unexpected network egress, authz errors, data mismatch?
- Nếu rollback, bản cũ có lỗ hổng phải được giảm exposure bằng cách nào?
- Update issue có đóng kèm evidence đúng deployment không?

## 22. CI/CD pipeline với các cổng bảo mật

### 22.1. Sơ đồ pipeline

```mermaid
flowchart TD
    PR["Dependency update PR"]
    SOURCE["Source identity / lockfile policy"]
    GRAPH["Dependency graph and SBOM delta"]
    VERIFY["Integrity / signature / provenance checks"]
    BUILD["Restricted build + tests"]
    SCAN["Vulnerability / secrets / policy scan"]
    ART[("Immutable artifact digest D")]
    ATTEST["Protected signing + build attestation"]
    STAGE["Stage D + integration tests"]
    CAN["Canary D + monitoring"]
    PROD["Promote exact digest D"]
    BLOCK["Block + triage / exception review"]

    PR --> SOURCE
    SOURCE --> GRAPH
    GRAPH --> VERIFY
    VERIFY --> BUILD
    BUILD --> SCAN
    SCAN --> ART
    ART --> ATTEST
    ATTEST --> STAGE
    STAGE --> CAN
    CAN --> PROD
    SOURCE -. "fail" .-> BLOCK
    GRAPH -. "unexpected" .-> BLOCK
    VERIFY -. "fail" .-> BLOCK
    SCAN -. "unapproved risk" .-> BLOCK
    CAN -. "regression" .-> BLOCK
```

### 22.2. Review package source trước chạy code

Điểm quan trọng: **`npm ci` hoặc build plugin có thể chạy code của dependency trước khi scanner chạy**. Nếu chạy chúng trong runner có production secrets, việc scan sau install đến quá muộn.

Thiết kế hai vòng:

```text
Untrusted dependency intake:
  resolve/download under restricted credentials
  static metadata/registry/graph checks where possible
  quarantined sandbox, no production secrets

Trusted release:
  build verified candidate
  run tests/scanners
  create immutable artifact with provenance
  protected identity publishes/promotes
```

Không thể lúc nào static inspection phát hiện malicious scripts, nên **sandbox và privilege separation** vẫn là lớp phòng thủ chính.

### 22.3. Verify không chạy sau deploy

Nếu image được deploy trước, rồi scanner/attestation verifier mới báo “signature invalid”, rủi ro đã vào production. Các yêu cầu bắt buộc nên được enforce **trước promotion/admission**. Runtime detection là lớp bổ sung, không thay cổng ban đầu.

### 22.4. Artifact promotion tránh rebuild drift

Phản ví dụ:

```text
Build staging from main -> image D1, tests PASS
Production deployment:
  rebuild source from main with floating dependencies
  -> image D2
  deploy D2 without repeating validation
```

Thiết kế tốt hơn:

```text
Build once -> image D1
Verify/scan/sign D1
Stage D1 -> tests
Promote same D1 -> production
Verify admitted image digest == D1
```

Một pipeline có thể rebuild có kiểm chứng nếu có lý do/requirements riêng, nhưng phải xem D2 là **artifact mới** và áp dụng gates tương ứng, không mượn kết quả test của D1.

### 22.5. Bảo vệ approval và exception

Reviewer thay dependency nên không được tự sửa protection rules, skip CI rồi merge/deploy mà không có authority. Với khẩn cấp, có thể dùng **fast path đã định nghĩa**, có TTL, scope, audit và retrospective.

### 22.6. Quản lý branch/environment trust

Nguồn từ fork/untrusted PR không được tự lấy production deployment secrets hoặc ký artifact như release chính thức. Dùng protected branches, environment approval và short-lived workload identities, đồng thời kiểm thực tế khả năng bypass của privileged users.

## 23. Dependency update bots: tự động hóa có kiểm soát

### 23.1. Bot giúp gì?

Bot có thể:

- Theo dõi phiên bản mới/advisory.
- Mở PR nhỏ thay manifest/lockfile.
- Gắn label theo package, scope, risk tier.
- Chạy CI và cung cấp SBOM/graph delta.
- Nhắc owner về phiên bản EOL/overdue.

Bot là **nguồn đề xuất**, không tự là authority cho production.

### 23.2. Chính sách gộp update

| Loại thay đổi | Luồng gợi ý |
| --- | --- |
| Patch của thư viện ít rủi ro | Automated PR, test đầy đủ, review/auto-merge có policy |
| Security-critical runtime lib | Ưu tiên, review provenance/behavior và sensitive tests |
| Build plugin/CI action | Review kỹ source, permissions và install scripts |
| Major upgrade | Migration plan, compatibility matrix, canary |
| Registry source thay đổi | Security review bắt buộc |
| Publisher ownership/maintainer thay đổi | Supply-chain risk review |
| Container base image | Digest update, OS CVE diff, platform tests |
| Emergency exploited CVE | Expedited protected path với owner và monitoring |

Không xem “patch” luôn low-risk khi package có privileged code hoặc install scripts.

### 23.3. Chống PR flood và fatigue

Nếu bot mở 300 PR/tuần, reviewer có thể bấm merge mà không đọc. Có thể:

- Batching theo **risk/owner/compatibility** trong giới hạn review được.
- Gộp noncritical changes định kỳ và tách security hotfix.
- Tự đóng PR trùng/stale có căn cứ.
- Gắn actionable summary của transitive diffs.
- Giới hạn concurrent PRs và có prioritization.
- Đo lead time, review quality, false positives.

### 23.4. Bot không nên có quyền cao

Không cấp cho bot khả năng:

- Tự approve và bypass mọi branch protections.
- Đổi release policy/CI secrets để PR của mình pass.
- Publish package artifacts vào trusted registry ngay từ branch chưa review.
- Grant quyền deploy production.

Một compromised bot token không được trở thành supply-chain single point of failure.

### 23.5. Auto-merge vẫn cần safety property

Trong một số tổ chức, auto-merge updates đã qua mandatory gates có thể chấp nhận cho dependency ít rủi ro. Cần:

- Hạn chế loại dependency và phiên bản thay.
- Verify provenance/registry/integrity.
- Required CI/security tests trên **chính merge commit** theo policy.
- Branch protection không bị bot đổi.
- Staged promotion và runtime monitoring.
- Khả năng disable/rollback nhanh có owner.

Không dùng một quy tắc “all green tests → auto deploy mọi dependency” khi install scripts hoặc runtime privileges rất nhạy cảm.

## 24. Rollout an toàn, canary và rollback

### 24.1. Cập nhật dependency có thể thay behavior ngoài API

Một patch của HTTP client có thể:

- Thay TLS/certificate validation defaults.
- Thay retry behavior, redirect policy hoặc connection pooling.
- Thay headers/serialization và authentication propagation.
- Gây latency hoặc tăng memory.
- Gửi telemetry/network requests mới.
- Bị lỗi với edge cases của tenant data.

Chỉ unit tests trên happy path sẽ không bắt hết. Cần **sensitive regression tests** dựa vào trust boundaries.

### 24.2. Canary stages

```text
candidate artifact digest D
  -> isolated integration environment
  -> staging on representative synthetic fixtures
  -> small canary cohort/region
  -> controlled percentage rollout
  -> all production targets
```

Mức phần trăm và thời gian phải do risk/traffic policy quy định, không có giá trị chung. Với thay đổi không thể tách cohort (database schema, shared messaging protocol), cần migration/compatibility strategy riêng.

### 24.3. Monitor gì khi rollout?

| Mục tiêu | Tín hiệu |
| --- | --- |
| Business correctness | Transaction failures, data integrity invariants |
| Security | Unexpected ALLOW/DENY, auth failures, policy bypass |
| Privacy | New outbound endpoints, PII in logs, data exposure |
| Availability | Error rate, p95/p99 latency, resource usage |
| Supply chain | Actual runtime digest, unexpected binary/modules |
| Operational | Crash loops, memory leaks, queue lag |
| Compatibility | API contract, data migrations, client versions |
| Risk control | CVE findings fixed and no new unapproved exposures |

### 24.4. Rollback về bản nào?

Rollback có thể khôi phục một artifact digest cũ đã được verify, nhưng **bản cũ có thể chứa chính CVE đang cần vá**. Vì vậy một rollback an toàn phải:

1. Biết **lý do rollback** và rủi ro của version cũ.
2. Có mitigations nếu CVE đã được khai thác.
3. Hạn chế rollback window và yêu cầu owner review.
4. Giữ audit/incident evidence, không tự xóa metadata.
5. Tránh rollback database/schema mà làm mất data integrity.
6. Chuẩn bị candidate fix tiếp theo.

### 24.5. Không tự rebuild bản rollback

Nếu roll back bằng cách git checkout old commit rồi build lại từ floating deps, có thể không tạo artifact cũ. Lưu **previous approved image digest/artifact** và verify provenance, compatibility và retention của nó.

### 24.6. Kill switch không được tắt security

Nếu candidate dependency lỗi, nên disable **tính năng liên quan** hoặc chuyển traffic về artifact cũ, thay vì đặt `DISABLE_AUTHZ=true` hay bỏ TLS verification để giữ API sống.

## 25. Policy-as-code cho dependency updates

### 25.1. Ví dụ một policy nội bộ

```yaml
# Contract minh họa, không phải cú pháp của công cụ cụ thể.
policyVersion: 5
releaseType: production
dependencySources:
  allowedRegistries:
    - packages.example.invalid/approved
  publicRegistries:
    approvalRequired: true
pinRequirements:
  runtimePackages: exact-resolved-version-with-integrity
  buildPlugins: exact-reviewed-version
  containerImages: approved-sha256-digest
  ciActions: approved-full-commit-sha
  toolchain: approved-version-or-digest
  remoteBinaries: verified-digest-and-source
releaseGates:
  frozenLockfile: true
  sbomBoundToArtifactDigest: true
  provenanceIdentityCheck: true
  minimumTests:
    - security-regression
    - integration
  vulnerabilityRiskReview: true
  protectedPromotion: true
exceptions:
  requiresOwner: true
  requiresReasonAndExpiry: true
  independentApprovalForCritical: true
```

Không có nghĩa một hệ thống hỗ trợ tất cả keys trên; cần viết **validator thực và test**. Một YAML được commit nhưng không được deployment controller thực thi là chính sách mang tính trình bày.

### 25.2. Policies theo risk tier

Với thư viện render icon nội bộ có ít quyền, gates có thể khác với:

- JWT/security token validation libraries.
- Cryptographic code.
- HTTP clients xử lý credentials.
- Build plugins/CI actions chạy có network secrets.
- Container base images và package managers.
- IaC provider thay infrastructure/IAM.
- SDK điều khiển payments, KMS, identity.

**Risk tier đánh giá quyền và exposure**, không chỉ tên package.

### 25.3. Không đưa mọi CVE thành hard-fail vô điều kiện

Nếu vulnerability database không trả lời, hoặc một finding không ảnh hưởng sản phẩm, chính sách nên có **triage/exception path** thay vì bắt team tắt toàn bộ scanner. Nhưng không được tự coi `scannerUnavailable` là `riskAccepted` cho critical releases khi policy yêu cầu tín hiệu đó.

### 25.4. Gate trên resolved graph và actual artifact

Không chỉ kiểm `package.json`. Một quy tắc “không dùng vulnerable-lib” phải quét resolved graph, SBOM/deployed artifact theo coverage đã định nghĩa, và kiểm optional/native dependencies khi applicable.

### 25.5. Chống policy drift

Quan sát:

- CI jobs nào không chạy frozen install?
- Release images nào còn dùng mutable tag?
- Repositories nào còn `uses: vendor/action@v2` cho privileged workflows?
- Ai có quyền sửa policy exceptions và deployment admission config?
- Có artifact từ unapproved registry vào production?

Một warning trong CI có thể không đủ khi change có thể đi đường khác; enforcement cần áp dụng ở **deployment boundary** và runtime admission theo threat model.

## 26. Attack tree: đường đưa dependency không đáng tin vào production

### 26.1. Các tình huống có thể xảy ra

```mermaid
flowchart TD
    GOAL["Attacker-controlled code executes<br/>in trusted build/production"]
    REG["Compromise package source"]
    RES["Manipulate resolution"]
    BUILD["Compromise build stage"]
    ART["Substitute artifact"]
    RUN["Load code at runtime"]

    GOAL --> REG
    GOAL --> RES
    GOAL --> BUILD
    GOAL --> ART
    GOAL --> RUN

    REG --> PUB["Publisher/account takeover"]
    REG --> MAINT["Malicious maintainer/release"]
    RES --> CONF["Dependency confusion / typosquat"]
    RES --> FLOAT["Floating versions / mutable tags"]
    BUILD --> SCRIPT["Install hooks / plugins / runner token"]
    BUILD --> REMOTE["Unverified remote installer"]
    ART --> TAG["Tag move / registry overwrite"]
    ART --> CI["Unapproved deploy identity"]
    RUN --> DYNAMIC["Plugin/runtime download"]
    RUN --> PLAT["Excessive runtime privileges"]
```

### 26.2. Một số chuỗi tấn công cụ thể

| Đường tấn công | Điều kiện | Phòng vệ |
| --- | --- | --- |
| Typosquatting | Developer chọn package gần giống | Registry/source allowlist, review publisher |
| Dependency confusion | Internal namespace bị resolve public | Registry namespace routing, private ownership |
| Maintainer takeover | Account publish package bị chiếm | Publisher provenance, source review, isolated build |
| Malicious patch | Cập nhật patch có mã độc | Lock + integrity + candidate review + sandbox |
| Git tag move | CI action dùng `@v2` | Pin reviewed full SHA, maintain update cadence |
| Container tag move | Deploy `:latest` | Pin approved digest và admission verification |
| Build script attack | Install scripts đọc secrets | Restricted CI runner, split validation/release identities |
| Compromised mirror | Mirror thay content/metadata | Verify expected digests/signatures và mirror admin SoD |
| Signature confusion | Chấp nhận bất kỳ signer nào | Expected issuer/identity/workflow policy |
| Provenance forgery | Build tự khai trusted claims | Independent builder/attestation verification |
| Stale vulnerable pin | Có fix nhưng không update | Continuous monitoring, SLA/owner, patch pipeline |
| Runtime plugin load | App tải module theo URL | Disable/allowlist dynamic loading, verify digest |
| Rebuild drift | Production rebuild sau staging | Build once/promote digest |
| Rollback abuse | Dùng version CVE cũ ngoài plan | Rollback approval/mitigation/deadline |

### 26.3. Attack surface còn nếu đã khóa lockfile

Khóa resolved graph vẫn để lại:

- **Trusted-but-compromised exact artifact**: package độc hại đã được pin.
- **Uncontrolled install scripts**: mã pin vẫn có thể chạy ở build.
- **Overprivileged build/runtime**: mã lỗi/độc hại có thể vượt mức cần thiết.
- **Unknown CVEs** và bugs chưa được phát hiện.
- **External API/config drift** không đi qua package manager.
- **Artifact substitution** sau test nếu deployment reference mutable.
- **Key/signer compromise** dù signature cryptographically valid.

Defense in depth và phát hiện bất thường luôn cần bên cạnh pinning.

### 26.4. Trust-on-first-use (TOFU) có giới hạn

Nếu công cụ tự tải package lần đầu rồi ghi hash vào lockfile, “integrity verified” về sau chỉ chứng minh không thay bytes so với **lần đầu**. Nếu lần đầu bị supply-chain compromise, hash sẽ khóa chính artifact xấu.

Khi bootstrap dependency mới, cần **publisher/source review, provenance hoặc independent trustworthy expectation** theo risk tier, không để attacker tự định nghĩa expected hash.

## 27. Exceptions và trường hợp khẩn cấp

### 27.1. Vì sao cần exception có quản lý?

Trong thực tế có thể gặp:

- CVE scanner báo sai hoặc không ảnh hưởng vì không reachable.
- Registry tạm thời outage.
- Một security patch cần deploy gấp khi toàn bộ test suite chưa hoàn tất.
- Upstream fix chưa phát hành; tổ chức tạm backport.
- Build đang dùng một dependency chưa có provenance metadata.
- Một critical tool chưa hỗ trợ content-addressed pin.

Nếu policy chỉ có “fail mọi trường hợp” mà không có kênh xử lý phù hợp, team có thể tắt gate toàn dự án hoặc chuyển sang một script không kiểm soát.

### 27.2. Exception record nên có

```yaml
# Mẫu mô tả yêu cầu ngoại lệ, không phải config hợp lệ của scanner.
exceptionId: dependency-exception-901
packageOrArtifact: runtime.example.invalid/parser
affectedServices:
  - billing-api
currentVersion: "4.2.3"
reason: "candidate upgrade has blocking compatibility regression"
riskEvidenceRef: "review-2026-901"
compensatingControls:
  - "disable vulnerable parser entry point"
  - "restrict exposure at service boundary"
owner: security-and-service-owner
approvedUntil: "2026-12-20"
reassessmentRequired: true
```

Giá trị chỉ minh họa. Exception cần ràng buộc **đúng artifact/version/CVE/service/deployment scope và thời hạn**, không phải `ignoreAllVulnerabilities=true`.

### 27.3. Không cho cùng actor tự miễn trừ mọi control

Tùy rủi ro, một exception critical có thể cần security approval độc lập hoặc được đưa vào incident command. Người mở PR không nên tự cấp quyền bỏ cổng kiểm rồi ký release mà không có oversight.

### 27.4. Fast path cho exploited vulnerability

Một đường khẩn có thể:

```text
Verified urgent advisory
  -> security + service owner triage
  -> approved patch/source and digest
  -> minimal mandatory regression/integrity tests
  -> protected build + signed artifact
  -> controlled rollout with enhanced monitoring
  -> complete remaining verification + retrospective
```

Việc rút thời gian review có thể chấp nhận trong một số trường hợp, nhưng **không được tắt artifact identity validation hoặc chấp nhận source tùy ý**. Hãy xác định trước những control nào không thể bị override.

### 27.5. Exception hết hạn phải được xử lý

Một exception “7 ngày” không nên tự gia hạn vô hạn. Khi hết hạn:

- Re-assess risk với evidence mới.
- Tìm fixed version/mitigation mới.
- Block releases theo chính sách nếu rủi ro chưa được chấp thuận.
- Escalate owner và có kế hoạch update.
- Audit quyết định gia hạn/thay đổi, không âm thầm đổi deadline.

### 27.6. Registry outage và offline builds

Một offline mirror đã kiểm integrity có thể giúp build khi public registry lỗi. Nhưng “offline” không tự bảo đảm:

- Mirror không bị đổi artifact.
- CVE database/update policy vẫn đủ mới.
- Runtime artifact không có điểm yếu nghiêm trọng.

Ghi thời điểm mirror snapshot và cửa sổ thông tin bảo mật bị gián đoạn. Với critical releases, quyết định dựa rủi ro và policy, không giả mọi dependency trong cache đều an toàn chỉ vì chúng build được.

## 28. Monitoring và forensic evidence cho dependency trust

### 28.1. Một số signals quan trọng

| Signal/metric | Câu hỏi |
| --- | --- |
| Deployed artifact digests | Production đang chạy chính xác phiên bản nào? |
| Lockfile/source drift | Có dependencies ngoài graph được duyệt? |
| Unsigned/unverified artifacts | Có release đi vòng verification? |
| Mutable image tag usage | Có deployment không khóa digest? |
| Package registry source changes | Dependency chuyển publisher/registry bất ngờ? |
| Build script network egress | Install hook gọi endpoint lạ? |
| Unexpected release token use | Có build job lạm dụng quyền publish/deploy? |
| Vulnerable components by service | Service nào còn phiên bản có risk? |
| Dependency update lead time | Bản vá quan trọng đang bị trì hoãn? |
| SBOM-to-artifact binding gaps | Scan/report có đúng deployed artifact? |
| Provenance verification failures | Identity/source/build claims có sai? |
| Exception count/age | Rủi ro tạm thời có trở thành vĩnh viễn? |
| Post-upgrade auth/error anomalies | Dependency mới có thay security semantics? |
| Rollback to known-vulnerable digest | Có tăng exposure trở lại? |

### 28.2. Log quyết định admission

```json
{
  "eventType": "artifact.admission.decision",
  "requestId": "deploy-request-901",
  "artifactDigest": "sha256:<illustrative-digest>",
  "environment": "production",
  "sourceRepository": "trusted-org/billing-api",
  "buildWorkflow": "protected-release",
  "provenanceVerified": true,
  "policyVersion": "dependency-policy-v5",
  "decision": "ALLOW",
  "reasonCode": "ALL_GATES_PASSED",
  "deployerIdentity": "approved-deploy-controller",
  "occurredAt": "2026-12-03T04:00:00Z"
}
```

Đây là event schema minh họa. Một field `provenanceVerified=true` do client gửi **không là bằng chứng**; phải do verifier/control plane có authority đưa ra. Sự kiện `ALLOW` cũng không chứng minh runtime thực tế chạy digest đó, cần đối chiếu deployment/state.

### 28.3. Artifact evidence phải có provenance của chính report

Một báo cáo scan/provenance:

- Gắn vào **subject digest** và timestamp/policy version.
- Được tạo bởi trusted scanner/verifier identity.
- Không tự thay đổi theo mutable tag.
- Có thể kiểm lại khi incident dù origin registry thay đổi.
- Không chứa secrets hoặc full private repository credentials.

### 28.4. Runtime network behavior

Một dependency mới có thể bắt đầu gửi telemetry tới domain ngoài ý muốn. Theo dõi **egress anomalies** theo service/workload/endpoint class, nhưng tránh suy mọi network call mới là độc hại; có thể là behavior hợp lệ cần được review.

### 28.5. “Zero alerts” chưa phải an toàn

Nếu scanner ngừng cập nhật feed hoặc CI không chạy verification, số findings có thể về 0. Theo dõi:

- Last successful scan time và policy evaluation.
- Feed freshness.
- Artifact coverage.
- Verification failure count và verifier health.
- Tỷ lệ artifacts có SBOM/provenance.
- Dịch vụ không còn owner hoặc không được build định kỳ.

## 29. Incident response khi nghi dependency bị xâm nhập

### 29.1. Tín hiệu thường gặp

- Package cùng version có digest/metadata bất thường.
- Nhà phát hành/registry bị công bố compromise.
- Bản update thêm install script hoặc network destination không giải thích được.
- CI job gửi token tới domain lạ.
- Artifact ở production không có matching reviewed digest/attestation.
- Một CI action tag bị đổi trỏ.
- Runtime process mở kết nối/đọc secrets sau update.
- Có code execution từ remote script ngoài allowed pipeline.

### 29.2. Điều tra có cấu trúc

1. **Xác định phạm vi**: package/version/digest, services, builds, environments, deployment times.
2. **Bảo toàn evidence**: lockfile/manifest, CI logs, resolved download metadata, artifact digest, SBOM, provenance, runtime logs.
3. **Kiểm nguồn**: publisher, registry changes, tag/commit history, advisory reliability.
4. **Xác định execution window**: package chạy ở install/build, test hay production? Có quyền đọc credentials nào?
5. **Chặn tiếp tục lan**: quarantine candidate/package, block new installs/promotions theo runbook.
6. **Hạn chế quyền/rotation**: revoke/rotate potentially exposed tokens/keys, kiểm CI/runtime IAM.
7. **Rollback/forward fix**: chọn known-good artifact và mitigations; không tự dựng lại từ floating dependencies.
8. **Scan/rebuild có kiểm soát**: verify graph, source, provenance, side effects, actual runtime digests.
9. **Đối chiếu exfiltration/business impact**: network egress, logs, artifact/object access, authz changes.
10. **Post-incident**: bổ sung tests/gates, update owner, review mirror/registry/CI trust boundaries.

### 29.3. Phân biệt package compromise với CVE thông thường

CVE trong library parser có thể bị khai thác khi attacker gửi input; malicious package có thể **chủ động gửi secrets trong install script ngay lúc CI build**. Response không thể chỉ “upgrade library rồi deploy” nếu CI tokens đã bị lộ.

### 29.4. Khi expected digest không khớp

Không tự cập nhật expected hash để pipeline xanh. Xác định:

- Artifact bị đổi trong registry?
- Registry/source mirror đúng không?
- Platform-specific bytes có khác?
- Lockfile/manifest bị sửa?
- Download bị cắt/lỗi?
- Signer/verification metadata sai version?

Chỉ chấp nhận digest mới qua **quy trình update/review** và evidence, không biến mismatch thành bước onboarding tự động.

### 29.5. Tuyên bố sự cố cần bằng chứng

Một checksum mismatch không tự chứng minh malicious intent; cũng có thể do corruption hoặc cache lỗi. Một verified signature không loại trừ compromise của signer. Giữ trạng thái **suspected/confirmed/unverified** rõ trong incident report.

## 30. Migration: từ floating dependencies sang pinned, maintained releases

### 30.1. Giai đoạn inventory và phân loại

1. Liệt kê **runtime, build, CI, container, toolchain, IaC, remote scripts**.
2. Đối chiếu source manifests, resolved graphs và artifact thực deployed.
3. Phân loại nguồn package (public/internal/vendor), privileged execution và dữ liệu có thể truy cập.
4. Ghi current versions/digests và những thành phần không có owner.
5. Xác định các vulnerability findings và supported upgrade paths.

### 30.2. Ưu tiên chặn entry points nguy hiểm trước

Nếu CI action mutable có deployment secrets, việc pin/giới hạn quyền có thể ưu tiên hơn cập nhật minor của UI component. Nếu app đang dùng package có actively exploited CVE trên public endpoint, khắc phục/mitigate rủi ro đó không nên đợi “hoàn tất chương trình pin version toàn công ty”.

### 30.3. Pin và frozen builds

1. Chọn một lock/resolver strategy cho mỗi ecosystem/workspace.
2. Resolve từ approved registry/mirror.
3. Review integrity và source.
4. Commit manifest/lockfile/toolchain pins.
5. CI dùng clean/frozen installation và fail khi drift.
6. Pin containers/CI actions/remote binaries.

### 30.4. Đưa các artifacts vào protected promotion

- Build với least-privilege identity.
- Tạo SBOM/provenance gắn digest.
- Verify source/policy và sign theo trust model.
- Promote exact artifact digest từ staging sang production.
- Thiết lập deployment admission và runtime drift monitor.

### 30.5. Thiết lập update cadence

- Chủ sở hữu dependency/package theo service.
- Update bot với PR scopes có review.
- Risk-based security deadlines.
- Canary/rollback process.
- Exception/waiver có expiry và owner.
- Periodic audits của dependency graph/build inputs.

**Pin mà không có cadence sẽ dần trở thành stale.**

### 30.6. Chuyển đổi an toàn khi có dependencies lâu đời

Một dự án 10 năm có thể dùng versions cũ không còn release metadata hoặc lockfile. Đừng tạo lockfile bằng một `npm install` tùy ý trong CI rồi ký nhận như current approved graph. Nên:

1. Reconstruct current resolved graph từ môi trường/release đang dùng.
2. Review source/artifact identity và khả năng lấy lại.
3. Tạo baseline lock có provenance/uncertainty rõ.
4. Test compatibility, migration và security fixes theo giai đoạn.
5. Chuyển từ known-good artifact sang maintained versions.

### 30.7. Rollback migration không được quay lại “latest”

Nếu frozen build gây lỗi, sửa resolver/lockfile chính xác hoặc rollback toolchain theo version đã duyệt; không gỡ lockfile rồi chạy install với range mở ngay trên protected CI để “khôi phục nhanh”.

### 30.8. Bằng chứng hoàn thành migration

Cần hơn một checklist:

- Resolved graphs có lock/integrity trong CI.
- Source/registry/namespace policy được enforce.
- Build tools/CI actions/containers được pin và review.
- Artifact signing/provenance/admission matches deployed digest.
- Update/exception process có owner.
- Critical CVEs/known malicious releases được triage.
- Negative tests chứng minh pipeline chặn drift/tampering và không mở quyền fail-safe.

## 31. Ma trận kiểm thử pin và cập nhật an toàn

**Định nghĩa PASS:** không chỉ “CLI in ra success”. Phải xác nhận **dependency/artifact thực được dùng**, lock không bị tự đổi, các nguồn ngoài quyền bị từ chối và không có side effect production khi thiếu gate.

### 31.1. Negative tests: resolution và trust source

| STT | Tình huống | Bất biến phải chứng minh |
| --- | --- | --- |
| 1 | Manifest đổi nhưng lockfile chưa cập nhật | Frozen install FAIL, không tự sửa lock |
| 2 | Lockfile chứa package version khác approved policy | CI policy FAIL |
| 3 | Lockfile đổi registry từ private sang public | Source policy chặn/đòi review |
| 4 | Private namespace bị resolve thành package public cùng tên | Dependency confusion control chặn |
| 5 | Package name trông gần giống approved dependency | Source/publisher review phát hiện |
| 6 | Tarball bytes khác integrity hash trong lock | Install/integrity verification FAIL |
| 7 | Attacker thay package và expected hash trong same unreviewed PR | Review/provenance/source gate không tự hợp thức |
| 8 | Transitive dependency ngoài allowlist xuất hiện | Graph-diff policy FAIL |
| 9 | Dev-only package chứa install hook đọc CI env | Runner không có production secrets, security test phát hiện |
| 10 | Package cài qua `npm install` tự resolve mới trong release CI | CI frozen-install gate FAIL |
| 11 | pnpm lock khác workspace manifest | `--frozen-lockfile` FAIL |
| 12 | Pip hash sai | `--require-hashes` FAIL |
| 13 | Pip missing hash hoặc unpinned dependency trong hash-checking mode | Install FAIL theo policy |
| 14 | Python sdist kéo unapproved build dependency | Build-isolation/source policy chặn |
| 15 | Gradle dynamic version xuất hiện trong protected release | Dependency lock/policy gate phát hiện |
| 16 | Gradle dependency verification metadata không khớp artifact | Verification FAIL |
| 17 | Gradle plugin source đổi sang repo unapproved | Plugin repository policy chặn |
| 18 | Maven parent/BOM/plugin version thay không review | Effective build diff/review gate phát hiện |
| 19 | Maven snapshot artifact bị thay cùng coordinate | Snapshot changing-module policy chặn/đánh dấu |
| 20 | Go module replace trỏ local path ngoài source | CI reproducibility/source policy FAIL |
| 21 | Go private module fetch qua public proxy ngoài phép | Registry/proxy policy chặn |
| 22 | Cargo Git dependency chuyển sang mutable branch | Lock/review/source policy phát hiện |
| 23 | Build dùng toolchain version không được phê duyệt | Toolchain verification FAIL |
| 24 | Install script cố đọc `PROD_DEPLOY_TOKEN` | Không có secret trong PR/test job |
| 25 | Public registry down, tool fallback arbitrary URL | Source policy FAIL; không fail-open |

### 31.2. Negative tests: artifact, provenance và CI

| STT | Tình huống | Bất biến phải chứng minh |
| --- | --- | --- |
| 26 | Docker base tag `:latest` ở release | Policy yêu cầu digest → FAIL |
| 27 | Pinned image index trỏ platform không được phép | Platform manifest/admission policy chặn |
| 28 | Dockerfile `apt-get install` lấy package khác sau rebuild | Build input/reproducibility gate phát hiện |
| 29 | CI action dùng `@v2` trong privileged job | Full SHA policy chặn |
| 30 | Action SHA được thay bằng unreviewed commit | Source review/provenance gate chặn |
| 31 | Action đã pin nhưng tải remote script không kiểm hash | Egress/source policy và review phát hiện |
| 32 | Untrusted PR script truy production release token | Token không cấp ở trust boundary đó |
| 33 | PR bot tự approve và merge khi branch protection yêu cầu human review | IAM/branch policy chặn |
| 34 | Build plugin cố upload source/secrets ra ngoài | Network egress/secret isolation chặn hoặc alert |
| 35 | Builder ký artifact không qua protected release workflow | Signer identity/workflow policy DENY |
| 36 | Attestation có chữ ký bất kỳ nhưng signer sai | Identity verification FAIL |
| 37 | Attestation subject digest D1, deploy artifact D2 | Admission FAIL |
| 38 | Source claim sai repository hoặc commit | Provenance policy FAIL |
| 39 | Signature valid nhưng builder identity không tin cậy | Provenance policy DENY |
| 40 | Artifact manifest/hash được lấy từ cùng attacker-controlled location | Trusted expectation policy không tự accept |
| 41 | Docker registry tag bị repoint sau staging | Deploy exact D1, không lấy D2 |
| 42 | Production rebuild image từ floating deps thay promote D1 | Release policy từ chối untested D2 |
| 43 | Artifact được thay sau scan nhưng trước deploy | Digest verification/admission chặn |
| 44 | Deployment controller chấp nhận unsigned digest | Policy gate DENY nếu yêu cầu signature |
| 45 | Security exception tự khai `approved=true` | Chỉ chấp nhận authority-approved record |
| 46 | Maintainer tắt policy check trong PR | Branch/deployment boundary vẫn enforce |
| 47 | CI fail security step nhưng artifact vẫn publish production | Protected promotion chặn |
| 48 | Remote installer download qua HTTPS nhưng hash không khớp | Không execute |
| 49 | Mirror chứa artifact cũ đã quarantine | Quarantine/policy deny install/promote |
| 50 | Release artifact không có SBOM liên kết digest | Gate fail khi policy bắt buộc SBOM |

### 31.3. Negative tests: updates, exceptions và runtime

| STT | Tình huống | Bất biến phải chứng minh |
| --- | --- | --- |
| 51 | Update patch làm thay TLS verification defaults | Security regression test phát hiện |
| 52 | Update HTTP client làm lộ auth header khi redirect | Test auth propagation/egress FAIL |
| 53 | Update parser cho phép input vượt giới hạn | Fuzz/integration/limit test phát hiện |
| 54 | Runtime plugin tự tải executable từ unknown URL | Runtime network/dynamic-code policy chặn |
| 55 | Startup script tải `latest` vào production container | Runtime supply-chain gate chặn |
| 56 | CVE critical có fixed version nhưng owner không triage trong SLA | Risk tracking alert/escalation |
| 57 | Vulnerability exception hết hạn | Không tự tiếp tục vượt policy |
| 58 | Exception áp dụng cho service A được dùng ở service B | Scope binding DENY |
| 59 | Waiver CVE X được dùng để bỏ CVE Y | Exact advisory/scope validation |
| 60 | Release scanner unavailable, pipeline tự mark risk=0 | Failure policy chặn/đòi authority |
| 61 | Canary có security/authz regression nhưng vẫn auto-promote | Promotion gate chặn |
| 62 | Rollback về digest chứa actively exploited CVE không có mitigation | Protected rollback review/gate |
| 63 | Release mới có digest không nằm trong deployed inventory | Runtime drift alert |
| 64 | SBOM chỉ source graph bỏ OS packages nhưng policy yêu cầu image scan | Coverage gate FAIL |
| 65 | Vulnerable library unused bị gán affected không có evidence | Triage yêu cầu scope/reachability |
| 66 | VEX “not affected” từ untrusted issuer | Không tự bỏ finding |
| 67 | Signing key rotate nhưng verifier không update trusted identities hợp lệ | Fail secure, structured rotation |
| 68 | Một deploy path bypass admission (manual kubectl/image tag) | Runtime/cluster policy chặn |
| 69 | Policy checker không chạy một tuần nhưng findings=0 | Verifier heartbeat/freshness alert |
| 70 | Internal package tên gần giống public và registry fallback đổi bất ngờ | Namespace resolution gate phát hiện |
| 71 | Parent package update đồng thời thêm transitive native library | Graph/SBOM delta và review phát hiện |
| 72 | Build artifact chứa plaintext CI secrets | Secret scan và build isolation FAIL |
| 73 | Artifact được ký nhưng build source không phải approved commit | Provenance source policy DENY |
| 74 | Vendor account compromise xuất bản malicious hotfix version | Intake quarantine, review và blast-radius controls |
| 75 | CI action tag v2 dời sang commit mới nhưng workflow dùng full SHA | Actual used SHA không đổi |

### 31.4. Positive tests

1. Cài đúng locked graph từ trusted registry trong clean runner, lockfile không bị đổi.
2. Exact direct/transitive packages khớp expected checksums và source policy.
3. Một dependency PR hợp lệ thay version và lockfile có graph diff đủ review.
4. Package artifact phù hợp approved source/expected hash/signature được nhận.
5. Untrusted PR có thể chạy unit tests mà không cần production secrets.
6. Protected release tạo artifact digest, SBOM và attestation cho **cùng subject**.
7. Stage và production triển khai **cùng digest**, không rebuild drift.
8. Canary quan sát metrics và promotion chỉ xảy ra sau required checks.
9. Update security patch hợp lệ fix confirmed vulnerability, không phá authz behavior.
10. Compensating control tạm có scope/owner/expiry được áp dụng khi chưa thể nâng.
11. External registry outage không khiến release lấy package từ nguồn ngoài policy.
12. Approved mirror cache hỗ trợ reproducible-style build trong phạm vi đã xác định.
13. CI action update từ SHA A sang B qua PR review mà không tăng workflow permissions.
14. Container base digest update được scan OS/system packages theo platform.
15. Key/signing identity rotation hợp lệ vẫn verify provenance các releases trong retention.
16. Runtime monitor xác nhận các nodes chạy digest đã approved.
17. Rollback dùng old known-good digest, có documented risk/mitigation nếu bản cũ chứa CVE.
18. Registry packages bị quarantine không tiếp tục vào protected builds.
19. SBOM đầy đủ theo coverage policy cho native/transitive/OS components được ghi nhận.
20. Update process có tốc độ đủ xử lý CVE rủi ro cao mà không tắt verification gates.

### 31.5. Integration tests thay vì chỉ kiểm regex

Một rule `image != ":latest"` chỉ phát hiện vài tag, có thể bỏ qua `:stable`, mutable semver tags hoặc installer ngoài Dockerfile. Test phải xác minh **actual deployment digest** và policy source.

Tương tự, tìm chuỗi `npm ci` trong YAML không chứng minh workflow khác không chạy `npm install` với mutable graph và production tokens.

### 31.6. Mẫu pseudo-test cho artifact provenance

```ts
describe("production artifact admission", () => {
  it("rejects artifact with mismatched attestation subject", async () => {
    const candidate = await fixtureImage({
      imageDigest: "sha256:digest-D2"
    });
    const attestation = await fixtureTrustedAttestation({
      subjectDigest: "sha256:digest-D1",
      sourceRef: "trusted-org/billing-api",
      workflow: "protected-release"
    });

    const decision = await admissionSandbox.evaluate({
      candidate,
      attestation,
      environment: "production"
    });

    expect(decision.allowed).toBe(false);
    expect(await deploymentSandbox.numberOfCreatedPods()).toBe(0);
  });

  it("rejects an untrusted registry even with a valid checksum", async () => {
    const packageArtifact = await fixtureArtifact({
      source: "unapproved-registry.example.invalid",
      checksumValid: true
    });
    const decision = await intakeSandbox.evaluate(packageArtifact);
    expect(decision.allowed).toBe(false);
  });
});
```

**Pseudocode:** Fixture methods và digest strings giả định, không phải sha256 thật. Tests phải thực thi policy verifier/admission controller ở sandbox phù hợp. Một mock `decision.allowed=false` tự trả giá trị mong muốn không chứng minh production policy đã được enforce.

### 31.7. Kiểm content-addressing end-to-end

Kiểm workflow:

```text
Build output digest D1
  == scan subject digest D1
  == SBOM subject digest D1
  == attestation subject digest D1
  == staged image digest D1
  == admission/production digest D1
```

Khi nhiều architecture/platform hoặc artifact formats, policy phải map identities chính xác (index vs manifest digest, layers vs image digest, normalized build outputs); đừng so hai loại hash khác ý nghĩa rồi kết luận mismatch.

## 32. Fault injection trong pipeline dependency update

### 32.1. Các điểm lỗi cần diễn tập

```text
T1: Registry trả timeout trước khi tải package
T2: Registry trả artifact bytes khác checksum kỳ vọng
T3: Mirror trả cached package đã revoked/quarantine
T4: Lockfile bị chỉnh sau PR review
T5: Package install script chạy nhưng runner thiếu trusted network
T6: Build thành công, SBOM generation fail
T7: SBOM thành công, provenance signer unavailable
T8: Signature được tạo cho D1, artifact publish bị thay thành D2
T9: Attestation fetch timeout ở deployment controller
T10: Deployment tag repoint giữa admission và image pull
T11: Canary metrics/telemetry unavailable
T12: Canary có high error/unauthorized network egress
T13: Production rollout nửa số nodes, deployment controller crash
T14: Rollback artifact registry offline hoặc old key rotated
T15: Scanner/advisory feed stale nhưng pipeline báo no findings
T16: Security exception TTL hết khi release đang pending
T17: CI runtime image thay mà source code không thay
T18: Signer key/identity bị nghi compromise sau deployment
T19: Compromised bot mở hàng loạt PR đến critical dependencies
T20: Transitive dependency bị yank/unpublish ở public registry
```

### 32.2. Chờ hoặc từ chối không được chuyển thành trust

Với verification bắt buộc mà dịch vụ không khả dụng, trạng thái thường là **PENDING/UNVERIFIED**, không tự coi `ALLOW`. Cần policy cho exception khẩn cấp với authority và evidence; không cho arbitrary code đi qua vì verifier timeout.

### 32.3. Retry phải giữ cùng artifact identity

Nếu publish bị timeout sau khi registry đã nhận artifact:

- Verify object/digest đang tồn tại.
- Retry theo stable artifact ID/checksum khi protocol hỗ trợ.
- Không build lại từ floating deps rồi ghi cùng release tag.
- Nếu bytes khác, coi là conflict và điều tra.

### 32.4. Deployment rollout nửa chừng

Nếu một region chạy D1 và region khác D2, audit/inventory phải thể hiện trạng thái thực, không trả `completed` chỉ vì controller nhận lệnh rollout. Rollback/roll forward cần kiểm compatibility và dữ liệu đã ghi trong trạng thái pha trộn.

### 32.5. Canary thiếu telemetry không phải PASS

Nếu metrics collector đã chết, canary có 0 errors không chứng minh ổn định. Cần health/cadence signals và rule thiếu số liệu; có thể giữ canary không promote cho tới khi quan sát đủ theo risk policy.

### 32.6. Test signing identity rotation

Một signer key/identity mới hợp lệ cần được thêm vào trust policy qua review. Test cả release cũ vẫn verify được, releases mới đúng identity và signer bị revoked không thể tạo accepted artifact mới. Các semantics về thời điểm ký/revocation phải phù hợp công nghệ và chính sách.

## 33. Bài thực hành: dependency update khiến build bị chiếm

### 33.1. Bối cảnh

Một công ty SaaS có dịch vụ thanh toán và báo cáo:

```text
Web + REST API
       |
       v
  Billing Service (Node.js)
       |
       +-- invoice-parser npm package
       +-- HTTP client
       +-- PostgreSQL DB
       +-- KMS payment token

CI:
  GitHub Actions workflow (uses: vendor/action@v2)
  Node/npm version selected by runner image
  npm install (not npm ci)
  build container with FROM node:latest
  docker push registry.example.invalid/billing:latest
  deploy billing:latest to production

Dependency Sources:
  public npm registry and one private namespace
  a remote shell installer for PDF generator
  no approved registry/mirror policy
```

Team có các quan sát sau:

1. `package.json` khai `invoice-parser: ^4.2.0` và không commit lockfile.
2. Package `invoice-parser` có bản vá `4.2.9` được phát hành sau khi maintainer account bị chiếm.
3. Bản vá thêm install script gửi một số environment variables tới endpoint bên ngoài.
4. CI runner có quyền đọc production deployment token ngay trong PR validation.
5. Một build trên staging lấy `4.2.7`, build production hôm sau lấy `4.2.9`.
6. Docker base dùng `:latest`, hệ điều hành package khác giữa hai build.
7. GitHub Action tag `@v2` có thể chuyển sang commit khác không có PR của đội.
8. Remote PDF installer qua HTTPS nhưng không có checksum/signature pin.
9. Registry cho mutable tag `billing:latest`, production luôn pull theo tag.
10. Scanner chạy sau khi package đã cài và install script đã execute.
11. Build script có quyền push artifact và deploy production.
12. Artifact scan gắn tag, không lưu digest.
13. Không có SBOM hoặc source-to-build attestation.
14. Vulnerability bot tự merge patch PR vào main dù một số package cực kỳ nhạy cảm.
15. Reviewer thường chỉ xem package direct versions, không kiểm transitive graph.
16. Một internal package có tên tương tự public package, namespace registry config không chặt.
17. Production container có quyền network egress rộng và DB credential có quyền cao.
18. Team có quy tắc “nếu CI FAIL vì security scan thì tắt scan tạm để deploy”.
19. Một CVE đã có fixed version trong HTTP library nhưng vẫn bị ignore vĩnh viễn.
20. Recovery process rebuild tag cũ từ source chứ không lưu known-good digest.
21. Hai architecture amd64/arm64 có image manifests khác nhau nhưng dashboard chỉ xem tag.
22. KMS key rotation làm một số signing verifiers không đọc được historical attestations.
23. Canary monitor chỉ đo HTTP 500, không xem authz changes hay outbound egress.
24. Không ai có inventory xác thực “bản chính xác đang chạy ở các regions”.

### 33.2. Nhiệm vụ

1. Vẽ **trust boundary** của developer → registry → resolver → CI runner → artifact registry → admission → production.
2. Chỉ ra **ít nhất 15 rủi ro** và phân loại: resolution, publisher trust, install/build execution, artifact identity, deployment, operational maintenance.
3. Phân biệt exact direct pin, lockfile, digest, signature và provenance trong tình huống.
4. Đề xuất cách giữ graph và **transitive integrity** cho Node service.
5. Chọn runtime/compiler/toolchain/container/CI action pin phù hợp với threat model.
6. Thiết kế ingress/egress cho install/build runner: không có production secrets, network allowlist hoặc sandbox.
7. Phân tách CI PR validation và protected signing/release deployment.
8. Thiết kế private namespace routing, chống dependency confusion.
9. Đề xuất chính sách với remote PDF generator: downloaded bytes, expected source và verification.
10. Thiết kế SBOM/provenance/checksums gắn đúng image digest.
11. Thiết kế admission policy yêu cầu approved source/signer/build workflow và exact artifact digest.
12. Triaging package `invoice-parser 4.2.9`: phạm vi đã cài, install-time execution, credentials có thể bị lộ.
13. Đề xuất credential rotation và incident containment nếu CI token đã bị dùng lạ.
14. Thiết kế rollback về known-good digest mà không tự rebuild từ floating dependencies.
15. Nếu old digest chứa critical CVE khác, chọn mitigation và thời hạn rollback ra sao?
16. Thiết kế canary metrics cho authz, outbound network, latency, business correctness và memory.
17. Viết ít nhất 15 negative tests/6 positive tests.
18. Thiết kế exception flow cho emergency patch khi scanner/provenance service unavailable.
19. Lập update cadence cho runtime deps, build plugins, actions và container base images.
20. Viết ADR chọn giữa “floating latest, no lock”, “pin forever”, và “reviewed immutable artifacts + continuous updates”.

### 33.3. Hướng giải: đường build bảo vệ

```mermaid
flowchart TD
    SRC["Reviewed source commit<br/>+ manifest/lock"]
    INTAKE["Restricted dependency intake<br/>verified registry + integrity"]
    BUILD["Ephemeral isolated builder<br/>no production secrets"]
    TEST["Security + integration<br/>+ privacy + authz tests"]
    SBOM["SBOM + provenance subject D"]
    IMG[("Immutable image digest D")]
    SIGN["Protected release signing identity"]
    STAGE["Staging digest D"]
    CAN["Canary digest D"]
    ADMIT["Production admission<br/>validate digest + claims"]
    PROD["Production running digest D"]

    SRC --> INTAKE
    INTAKE --> BUILD
    BUILD --> TEST
    TEST --> IMG
    IMG --> SBOM
    SBOM --> SIGN
    SIGN --> STAGE
    STAGE --> CAN
    CAN --> ADMIT
    ADMIT --> PROD
```

**Pin:** Manifest chọn exact direct versions, npm lockfile commit và CI `npm ci`. Base image và production image dùng reviewed digest; CI actions dùng full commit SHA; toolchain version được kiểm. Mọi external binary phải verify expected bytes và publisher/source.

**Registry:** Internal scope chỉ resolve tới approved internal repo; no arbitrary fallback. Intake kiểm registry URL, artifact integrity, publish identity/provenance theo risk. Thêm package mới hoặc thay publisher phải có review.

**CI permissions:** PR validation không thấy deploy token, KMS release key hoặc DB credentials. Build runner ephemeral với network/FS limits. Release signing và deploy là bước riêng, chỉ nhận reviewed source + verified artifact.

**Attestation:** Ký claim về artifact D, source commit và trusted builder workflow; production admission kiểm **expected identity và D**, không chỉ “có chữ ký”.

**Operations:** Monitor artifact digests ở mọi regions/platform, transitive CVEs, policy drift, exception TTL, build network anomalies và signing/registry changes.

### 33.4. Tình huống 1 — Đã pin version nhưng publisher bị chiếm

Pin `4.2.9` và hash đúng giúp build nhất quán với **chính version đã bị xâm nhập**. Vì vậy còn cần:

- Source/publisher provenance và changes review.
- Sandbox không có secret khi install hook chạy.
- Behavior/network monitoring.
- Incident response/credential rotation và quarantine.
- Rollback/replace package có evidence.

Kết luận: **pinning giảm sự thay đổi không chủ đích, không tự loại bỏ malicious code đã được chọn**.

### 33.5. Tình huống 2 — Staging D1, production D2

Cho dù tests ở staging PASS, nếu production rebuild lấy `^4.2.0` và `:latest`, kết quả D2 phải được coi là một release khác. Biện pháp đúng là **promote D1**, verify digest tại admission/runtime, hoặc test/attest lại D2. Không mượn kết quả của D1 cho D2.

### 33.6. Tình huống 3 — Cần vá khẩn cấp, scanner bị mất kết nối

Không tự bỏ toàn bộ security gates. Một quy trình có thể:

1. Xác nhận advisory/fix từ nguồn đã kiểm.
2. Dùng approved mirrored artifact và integrity/provenance verification còn hoạt động.
3. Giữ mandatory safety tests và protected release identity.
4. Tạo exception cho **một missing signal**, đúng digest, owner và thời hạn nếu policy cho phép.
5. Giới hạn rollout, tăng monitoring.
6. Đánh giá lại bằng scanner khi khôi phục, đóng exception và giữ audit.

Nếu policy không cho bypass verifier quan trọng, giữ pending và áp dụng mitigation vận hành.

### 33.7. Điều cần chứng minh sau khi sửa

Đội không chỉ nộp ảnh “CI green”. Cần chứng minh:

```text
Runtime graph       == approved lock/source set
Built artifact      == digest D
Scanned artifact    == digest D
Attested artifact   == digest D
Staged artifact     == digest D
Production artifact == digest D
Release identity    == expected protected builder/deployer
Rollout              == controlled and observable
Rollback target      == known approved artifact
Exceptions           == scoped and time-bound
```

## 34. Architecture Decision Record (ADR) mẫu

```text
ADR-146: Pin dependencies, verify provenance và cập nhật có kiểm soát

Bối cảnh:
- Billing SaaS sử dụng npm libraries, transitive packages,
  build plugins, container base images, GitHub Actions, remote
  scripts và một số private registry packages.
- Version ranges, mutable tags và rebuild giữa staging/production
  khiến artifact bytes không ổn định ngoài review.
- Publisher compromise, dependency confusion, install hooks và
  overprivileged CI làm tăng supply-chain attack surface.
- Đóng băng mọi dependency lâu dài tạo CVE/EOL backlog.
- Security fixes cần được đưa vào production kịp thời nhưng có
  rollback plan, integrity/source validation và audit.

Mục tiêu:
- Source, resolved dependency graph, toolchain, build artifact và
  deployed image có identity/verification phù hợp.
- Không chạy untrusted dependency code với production secrets.
- Package sources/registry namespaces không bị thay ngoài review.
- Cập nhật bảo mật theo risk và có khả năng kiểm compatibility.
- Production chạy artifact digest đã được kiểm/attest ở staging.
- Không tạo đường fail-open khi verification/scanner unavailable.

Quyết định:
- Dùng exact direct pins, committed lockfiles, frozen install trên
  controlled toolchain, và integrity verification cho resolved graph.
- Registry routing/allowlist theo namespace, internal mirror được
  quản lý, review publisher/source và transitive dependency changes.
- Build plugins, code generators, OS packages, CI actions và remote
  binaries là dependencies có security risk ngang runtime libraries
  theo quyền thực thi.
- Pin container base và production images theo approved digest;
  CI action privileged jobs dùng reviewed full commit SHA.
- Untrusted PR/install/build code chạy trong ephemeral restricted
  runner, không có deploy/KMS/customer secrets hoặc wildcard egress.
- Protected release builder tạo immutable artifact D, SBOM và
  provenance/signature gắn chính digest D và approved source commit.
- Deployment controller kiểm artifact digest, expected signer/build
  workflow/issuer/source/attestation policy trước promotion.
- Build once, test stage digest D, canary digest D và promote D;
  không rebuild production từ mutable graph sau staging.
- Scan/triage CVEs theo vulnerability validity, reachability,
  exploitation evidence, exposure, support status và mitigations.
- Update bot chỉ đề xuất/reviewable PR; auto-merge giới hạn risk
  tier, bắt buộc policy/test gates và protected release.
- Emergency exceptions có owner, scope, artifact/CVE identity,
  reason, approved expiry và independent security review nếu critical.
- Artifact/runtime inventory và drift monitoring xác minh actual
  digests, vulnerable components, provenance freshness và overrides.
- Rollback về known-good digest có risk review, không quay lại
  floating dependency rebuild hoặc mở security controls.
- Có negative/integration/fault tests cho registry/publisher
  substitution, lock drift, tampering, signer confusion, CI privilege,
  canary regressions, exception TTL và verifier outages.

Phương án không chọn:
- Dùng ^range, latest tags và npm install không lock trong release.
- Chỉ giữ lockfile rồi kết luận dependency không thể độc hại.
- Hash mọi artifact lấy lần đầu từ unverified origin và coi đủ.
- Chấp nhận mọi chữ ký từ bất kỳ signer nào.
- Cho untrusted PR chạy với production deployment credentials.
- Rebuild source từ main khi promote production thay dùng D.
- Pin tất cả dependencies vô thời hạn không có patch cadence.
- Auto-upgrade/auto-deploy mọi phiên bản mới không review behavior.
- Bỏ toàn bộ security scans và provenance checks khi bị lỗi mạng.

Đánh đổi:
- Cần quản lý manifest/lock/toolchain/image/CI/action changes.
- CI chạy thêm verification, graph review, SBOM/provenance và tests.
- Reproducibility hoàn toàn phụ thuộc toolchain/platform/input,
  có thể cần phased adoption với documented limitations.
- Immutable artifacts/known-good rollback cần storage retention.
- Scan/advisory false positives và thiếu metadata cần exception
  workflow, có nguy cơ ảnh hưởng release SLA.
- Update security fixes có thể yêu cầu major migration và canary.
- Key/signing identity rotation đòi trust-policy maintenance.

Tiêu chí chấp nhận:
- Protected builds fail nếu lock mismatch, integrity mismatch hoặc
  registry source không thuộc policy.
- Production/base image references và privileged CI actions được
  pin theo approved digest/full commit SHA phù hợp.
- Untrusted PR job và dependency install hooks không thể đọc production
  credentials hoặc tự deploy.
- Artifact D được verify đúng source/provenance/signer identity;
  SBOM, scan, stage và production cùng subject digest.
- Signer không đúng identity/workflow, missing attestation hoặc digest
  mismatch bị admission DENY theo policy.
- Có triage/update plan cho critical vulnerable components và review
  dependency source/maintainer changes.
- Canary phát hiện authz/availability/privacy regressions và chặn
  automatic promotion khi metrics thiếu hoặc tests thất bại.
- Exceptions đúng owner/scope/TTL và không cho một bot tự bỏ gates.
- Rollback dùng approved artifact và giảm nguy cơ CVE known-exploited.
- Runtime audit/monitor phát hiện unauthorized artifact deployment
  và drift giữa repo lock, released D và actual running images.

Rủi ro còn lại:
- Một exact, signed, reproducible artifact vẫn có thể chứa malicious
  source hoặc vulnerability không được biết.
- Signer/builder/registry account compromise có thể phá assumptions;
  cần SoD, monitoring, short-lived identities và incident procedures.
- Runtime dynamic plugins, OS/platform drift và third-party services
  cần policy riêng nếu nằm ngoài graph được pin.
- Canary không thể chứng minh không tồn tại data exfiltration bí mật.
- Rủi ro giữ phiên bản cũ khi rollback cần được cân bằng mitigation
  và thời gian khắc phục rủi ro.
```

## 35. Checklist review pin version và cập nhật an toàn

### 35.1. Inventory và scope

- [ ] Đã liệt kê direct/transitive runtime dependencies theo service/environment.
- [ ] Đã liệt kê build plugins, codegen, package managers, compilers/toolchains và CI actions.
- [ ] Container base/system packages và image artifact digests đều được quản lý.
- [ ] Có inventory của remote scripts/binaries, IaC modules, SDKs và dynamic runtime plugins.
- [ ] Mỗi dependency/source có owner, purpose, exposure và risk tier.
- [ ] Private/public registry namespaces và mirror routing được mô tả rõ.
- [ ] Resolved graph/SBOM gắn đúng service, platform và artifact digest.
- [ ] Deployed runtime inventory xác thực digest thật, không chỉ git tag/version string.
- [ ] Các nguồn phát hành mới hoặc maintainer ownership changes được đưa vào review.
- [ ] Không nhầm data/model/policy artifacts tự tải lúc runtime với packages đã lock khi build.

### 35.2. Pins, lockfiles và toolchains

- [ ] Các direct packages được khai báo theo constraint đã phê duyệt; release graph được resolve/khóa cụ thể.
- [ ] Lockfile được commit/review cùng manifest, không tự sửa trên protected CI.
- [ ] CI sử dụng clean/frozen install theo ecosystem, fail khi lock mismatch.
- [ ] Integrity hashes được verify từ trusted expectation, không bootstrap từ untrusted first download rồi coi an toàn.
- [ ] Các transitive changes/added packages được review theo risk tier.
- [ ] Không có dynamic/latest dependencies ngoài exception được duyệt.
- [ ] Build plugins/parent BOMs/procedural macros/install scripts được đánh giá như executable dependencies.
- [ ] Toolchain/runtime/compiler versions hoặc artifact digests được kiểm soát.
- [ ] Native/system dependencies/optional platform packages nằm trong coverage policy.
- [ ] Không có nhiều lockfiles xung đột khiến resolver chọn graph tùy điều kiện.
- [ ] Local Git replacements/forks có source provenance và commit/intent rõ.
- [ ] Multi-arch image index và per-platform manifests được xác minh đúng mục tiêu.

### 35.3. Source integrity và provenance

- [ ] Registry source/publisher được xác minh; private namespace không fallback public tùy ý.
- [ ] Package integrity metadata và checksum được kiểm tra trong protected process.
- [ ] Không chạy remote installer không pin/review trong release pipeline.
- [ ] Vulnerability/copyright/source review không chỉ kiểm direct dependencies.
- [ ] Khi dùng signatures, verifier có expected trusted signer/issuer/identity policy.
- [ ] Attestation có bind **actual artifact digest** và expected source/workflow.
- [ ] Build identity/provenance claims được kiểm bởi authority khác với request payload không đáng tin.
- [ ] Signing key identity rotation/revocation có runbook và historical verification tests.
- [ ] SBOM được tạo từ actual build/artifact với coverage đã khai và link digest.
- [ ] Không gọi chữ ký/hash trùng là bằng chứng “code không có mã độc”.
- [ ] Trusted mirror/quarantine có owner, integrity policy và provenance của imported packages.
- [ ] Artifact registry hạn chế overwrite/repoint và có audit control-plane.

### 35.4. CI/CD và runtime privileges

- [ ] PR validation chạy với minimal read-only permissions, không production secrets.
- [ ] Install/build scripts không tự có network/secret privileges ngoài nhu cầu.
- [ ] Build runner ephemeral/isolation phù hợp; source từ untrusted forks không chạm release credentials.
- [ ] Privileged CI actions được pin full reviewed commit SHA, không chỉ moving tag.
- [ ] Workflow permissions và environment protection được review cả đường deploy thủ công.
- [ ] Không có shortcut `DISABLE_SECURITY_CHECKS=true` trong release process ngoài policy exception đã duyệt.
- [ ] Protected builder tạo artifact và separate trusted identity ký/promote.
- [ ] Test/scan/attestation/admission gắn **chính artifact digest D**.
- [ ] Staging→production promote D, không rebuild từ mutable dependencies.
- [ ] Deployment admission chặn unexpected source/registry/digest/signature policy failures.
- [ ] Runtime containers/workloads chạy least privilege và egress restrictions.
- [ ] Dynamic plugins/remote code downloads bị chặn hoặc verify theo policy.
- [ ] CI/bot/reviewer không có khả năng một người hoặc token tự bypass mọi cổng.

### 35.5. Update/vulnerability process

- [ ] Có inventory đối chiếu deployed versions với vulnerability/advisory sources có độ mới.
- [ ] Risk triage xem actual affected version, exploit path, exposure, reachable code và business impact.
- [ ] Có SLA/owner cho critical CVEs hoặc actively exploited advisories theo chính sách.
- [ ] “Not affected” có evidence (scope/backport/reachability), không chỉ người dùng tự đánh dấu.
- [ ] CVE tooling không được coi là phát hiện mọi malicious dependency hoặc zero-day.
- [ ] Candidate update kiểm registry, publisher, transitive graph, install scripts và compatibility.
- [ ] Update bot mở PR có diff, tests và review; không tự cấp quyền publish/deploy.
- [ ] Auto-merge giới hạn theo risk tier; privileged build/security dependencies có gates tương ứng.
- [ ] Các overrides/forks/backports có owner/expiry, integration tests và plan bỏ workaround.
- [ ] Khi không có fix, có mitigation/replacement/reassessment thay vì ignore vô hạn.
- [ ] Các bản vá major vẫn có migration/canary plan nếu cần để giảm exposure.

### 35.6. Rollout, rollback và availability

- [ ] Có functional/security regression tests theo các trust boundaries và data flows.
- [ ] Canary/gradual rollout có success criteria, metrics và traffic cohort hợp lý.
- [ ] Monitor authz/TLS/network egress/data correctness, không chỉ HTTP 500.
- [ ] Chỉ promote khi đủ telemetry, không coi “0 lỗi” từ verifier đã chết là PASS.
- [ ] Các nodes/regions/platforms có runtime digest inventory sau rollout.
- [ ] Known-good digest và SBOM/provenance của bản rollback được lưu đúng thời hạn.
- [ ] Rollback về phiên bản vulnerable có risk/mitigation owner và thời hạn.
- [ ] Không rebuild bản rollback từ floating graph.
- [ ] Security exception có owner, scope, affected CVE/artifact, reason và expiry.
- [ ] Registry/scan/provenance outage có failure policy, không tự fail-open.
- [ ] Có runbook cách ly artifact nghi compromise và rotate potentially exposed credentials.
- [ ] Có evidence builder/signing/deployer identity và audit về policy/permission changes.

### 35.7. Kiểm thử, giám sát và quản trị

- [ ] Negative tests chứng minh hash mismatch, lock mismatch và registry substitution bị chặn.
- [ ] Test dependency confusion/typosquat/private namespace routing.
- [ ] Test third-party action mutable tag/incorrect SHA và CI secret isolation.
- [ ] Test invalid signature/issuer/subject digest và provenance forgery.
- [ ] Test stage D1/production D2 không thể được approve dựa kết quả test của D1.
- [ ] Test vulnerabilities theo actual runtime artifact và policy triage.
- [ ] Test release gate không bị bỏ khi scanner/signer/mirror unavailable.
- [ ] Test exception expiry/scope không thể mượn cho artifact khác.
- [ ] Test rollout regression và rollback tương thích dữ liệu.
- [ ] Test multi-architecture/artifact index semantics khi cần.
- [ ] Có monitor policy drift, actual runtime digests và dependency freshness.
- [ ] Có incident runbook supply-chain compromise, bảo toàn evidence và credential rotation.
- [ ] ADR ghi trust boundaries, các phương án thay thế, quyết định, tradeoffs, rủi ro còn lại.

## 36. Câu hỏi tự đánh giá

1. Vì sao pin version là nguyên tắc **kiểm soát tính thay đổi**, không tự là bảo đảm mã an toàn?
2. Một dependency có thể ảnh hưởng bảo mật ngay khi cài đặt, trước lúc chạy ứng dụng không? Vì sao?
3. Direct dependencies và transitive dependencies khác nhau ra sao trong risk analysis?
4. Tại sao “thư viện dùng cho test” vẫn có thể là supply-chain risk của CI?
5. Version range `^4.2.0` khác exact pin `4.2.3` như thế nào trong ecosystem sử dụng SemVer?
6. Exact package version và content digest khác nhau ở thuộc tính nào?
7. Vì sao một version `:stable` của container có thể là mutable dù chứa số phiên bản?
8. Lockfile cung cấp những thông tin nào, và những đầu vào nào không được nó khóa?
9. Frozen install có lợi gì so với resolver lại trong pipeline release?
10. Tại sao không để CI tự cập nhật lockfile khi manifest không khớp?
11. Một lockfile có checksum hợp lệ có thể khóa một package độc hại không?
12. Trust-on-first-use tạo rủi ro gì khi package đầu tiên đã bị compromise?
13. Vì sao checksum hash và signature có bảo đảm khác nhau?
14. Một signature hợp lệ từ signer không đúng chính sách có nên được chấp nhận?
15. Chữ ký hợp lệ có tự chứng minh package không chứa mã độc không?
16. SBOM và attestation/provenance khác nhau về thông tin chúng chứng minh?
17. Tại sao SBOM phải bind với **artifact digest**, không chỉ với repository commit?
18. Một SBOM sinh từ source graph có thể bỏ sót thành phần nào của deployed container?
19. Reproducible build khác hermetic build như thế nào?
20. Những biến nào ngoài dependencies gây non-reproducible builds?
21. Tại sao Gradle version catalog không thay thế dependency locking?
22. Gradle verification metadata được tạo lần đầu cần được review vì sao?
23. Maven dependencyManagement/BOM khác một exact transitive lock ở điểm nào?
24. Vì sao plugin/parent POM của Maven hoặc Gradle cần được xem như dependency có quyền cao?
25. Một Python requirements file chỉ pin direct packages đã đủ cho `--require-hashes` chưa?
26. Vì sao hash của source distribution không bảo đảm wheel build ra giống nhau?
27. `go.sum` có phải một lockfile tái hiện toàn bộ platform state không?
28. Một Go `replace` trỏ local path làm khó reproducibility thế nào?
29. Cargo `build.rs` hoặc procedural macros có thể tác động quá trình build ra sao?
30. Vì sao phải kiểm toolchain/compiler ngoài `Cargo.lock`?
31. Container image digest index và per-platform manifest khác nhau thế nào?
32. Khi Dockerfile `FROM` dùng digest nhưng `apt-get update` không khóa, build có thể drift không?
33. GitHub Actions dùng `@v2` và full commit SHA khác nhau về rủi ro gì?
34. Vì sao pin action full SHA chưa đủ nếu action tải remote script trong lúc chạy?
35. Phân biệt PR validation trust boundary và protected release workflow.
36. Dependency confusion xảy ra khi internal package name được resolve từ public registry như thế nào?
37. Typosquatting khác publisher account takeover ra sao?
38. Một compromised maintainer phát hành patch mới; update bot có nên tự deploy không?
39. Tại sao build plugins/install hooks không nên có quyền truy production credentials?
40. Một internal mirror có tự là trusted source chỉ vì ở mạng công ty không?
41. Khi registry artifact hash mismatch, vì sao không được tự cập nhật expected hash?
42. Vì sao cần verify identity/issuer/workflow bên cạnh chữ ký số?
43. Provenance claims về source commit/builder có ý nghĩa gì và giới hạn gì?
44. Nếu staging đã test artifact D1 nhưng production deploy D2, kết luận về test còn đúng không?
45. Làm sao đảm bảo deployment controller thực sự chạy digest đã approved?
46. Vì sao runtime plugin/downloads cần policy riêng ngoài lockfile?
47. CVSS, EPSS, exploit intelligence và VEX có thể đóng vai trò gì trong triage?
48. VEX “not affected” có đủ nếu không có evidence reachability/build context không?
49. Vì sao một component không có CVE vẫn có thể bị cố ý chèn mã độc?
50. Khi major version là bản duy nhất sửa CVE, giữ pin cũ vô hạn có phù hợp không?
51. Khi không có fixed version, nên xử lý mitigation/expiry/replacement thế nào?
52. Overrides/resolutions của transitive version có các rủi ro compatibility nào?
53. Update bot có thể hỗ trợ review ra sao mà không được cấp mọi quyền?
54. “Auto-merge patch updates” nên bị giới hạn bởi những yếu tố gì?
55. Tại sao cần theo dõi source registry/publisher identity thay đổi, không chỉ version number?
56. Một pipeline scanner unavailable có thể tự coi mọi dependency an toàn không?
57. Một exception cần những trường owner/scope/expiry/risk evidence nào?
58. Vì sao rollback về old digest có thể vẫn rủi ro dù artifact đã được ký hợp lệ?
59. Kiểm thử âm tính nào chứng minh CI action/dependency không đọc được production secrets?
60. Tại sao không thể đánh giá tính đầy đủ của update bằng “PR merged”?
61. Nếu Canary monitoring không nhận dữ liệu, có thể coi rollout PASS không?
62. Test nào phát hiện một release tag đã bị repoint sau khi scan?
63. Tại sao runtime inventory phải ghi actual digests theo region/architecture?
64. Một checksum đúng nhưng source registry unapproved nên xử lý thế nào?
65. Sự cố compromised package lúc build có thể yêu cầu rotation credentials nào?
66. Incident evidence nào cần bảo toàn để biết package độc hại đã được dùng ở đâu?
67. Khi signer rotate, cần làm gì để kiểm được releases cũ và từ chối signer bị revoke?
68. Tại sao tuyệt đối không thay thế trust policy bằng field JSON `signatureValid=true` do producer gửi?
69. Trong ADR, hãy so sánh “pin mãi”, “always latest” và “pin artifact + continuously update”.
70. Nêu ít nhất năm thuộc tính có thể chứng minh được của một **safe dependency update** và năm rủi ro còn lại.

**Ghi nhớ:** **Pin version là kiểm soát tính xác định của dependency**, không phải quyết định “tin” mã một lần rồi quên cập nhật. Một thiết kế an toàn phải khóa **resolved graph, toolchain, plugins, CI actions, base images và artifact bytes** ở những ranh giới quan trọng; xác minh **registry/source, integrity, expected signer, provenance và deployed digest**; đồng thời **theo dõi advisories và phát hành bản vá có review, kiểm thử, canary, rollback**. Không chạy package/install scripts với quyền cao hơn cần thiết; không để CI tự rebuild hoặc lấy “latest” sau khi artifact đã được test. Mục tiêu là một hệ thống **vừa biết chính xác đang chạy thứ gì, vừa có khả năng chuyển sang bản an toàn hơn** khi xuất hiện lỗi hoặc mối đe dọa mới.
