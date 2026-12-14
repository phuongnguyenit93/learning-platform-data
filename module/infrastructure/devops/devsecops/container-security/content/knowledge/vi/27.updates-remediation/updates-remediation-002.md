# Theo dõi base image cùng thông báo bảo mật của nhà cung cấp

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chương:** Cập nhật và khắc phục  
> **Chủ đề:** Thiết lập nguồn tin cậy để theo dõi **base image, bản vá package hệ điều hành và security advisory của nhà cung cấp**, nối cảnh báo tới image thực đang chạy, rồi rebuild/redeploy có bằng chứng.  
> **Nguyên tắc xuyên suốt:** Không đánh đồng **“có advisory”**, **“image chứa package bị liệt kê”**, **“workload có thể bị khai thác”**, và **“đã khắc phục trên toàn bộ runtime”**.

## 1. Mục tiêu học tập và tình huống mở đầu

Sau khi hoàn thành bài, người học có thể:

1. Xác định **tất cả base images** mà một dịch vụ sử dụng, kể cả trong Dockerfile nhiều stage, image ứng dụng, sidecar và init container.
2. Phân biệt **image publisher**, nhà phát hành bản phân phối Linux, upstream dự án/package, runtime/ngôn ngữ và registry; tìm nguồn thông báo bảo mật phù hợp cho từng lớp.
3. Thiết lập lịch theo dõi advisory có nguồn, thời điểm, ID, product/release/package, fixed version, trạng thái và bằng chứng.
4. Hiểu sự khác nhau giữa `CVE`, advisory ID như DSA/USN/RHSA/ALAS, dữ liệu scanner, CISA KEV, EPSS, SBOM và VEX.
5. Đọc kết quả vulnerability scanner một cách đúng đắn khi nhà cung cấp **backport bản vá** mà không thay upstream version.
6. Nối advisory với **base image digest, OCI index/manifest, SBOM package ecosystem** và tập workload triển khai thực tế.
7. Phân loại `affected`, `not affected`, `fixed`, `under investigation` và `unknown` dựa trên advisory của đúng vendor/release, không dựa vào chuỗi version chung chung.
8. Thiết kế policy ưu tiên remediation theo khai thác thực tế, dữ liệu/đặc quyền/network exposure và khả năng có bản vá; quản exception có hạn.
9. Tự thực hành Docker/Kubernetes **chỉ đọc** và phân tích dữ liệu CVE giả lập **offline**, không tải/chạy image nghi nhiễm.
10. Soạn release gate để **rebuild từ base image được duyệt, quét lại, ký/pin digest, triển khai canary và đối chiếu imageID runtime**.
11. Xử lý sự cố khi image tag đổi, upstream ngừng hỗ trợ, scanner báo false positive hoặc lỗ hổng không có bản vá.
12. Duy trì bảng trách nhiệm/SLO, checklist và báo cáo có thể kiểm chứng cho DevSecOps container security.

**Tình huống:** một API đang chạy bằng image `registry.example.invalid/payments/api:stable`, được build từ một base image gắn tag `python:3.x-slim`. Scanner báo package hệ điều hành có CVE nghiêm trọng. Upstream dự án ghi fixed version `2.4.9`, nhưng distribution vẫn hiện phiên bản `2.4.7-...+securityfix`. Developer kết luận “chưa vá”; một nhóm khác chỉ chạy `docker pull ...:stable` trên máy build và nói đã cập nhật production. Cùng lúc, một Pod cũ chưa rollout vẫn chạy imageID trước khi base được sửa.

Bài học cần giải được **bốn câu hỏi độc lập**: advisory thật nói gì đối với **distribution/release** này; base/image digest nào thực chứa thành phần; có bằng chứng **vendor backport/fix** chưa; và **những container hiện đang chạy** đã chuyển sang artifact mới hay chưa.

**Phạm vi an toàn:** lab dùng dữ liệu giả lập và đọc metadata được cấp phép. Không chạy exploit, không đụng production registry/tag, không xóa Pods hoặc sửa quyền cluster để chứng minh lỗ hổng.

## 2. Base image là gì và “cập nhật base” thực sự thay đổi những gì?

### 2.1. Cây thừa kế image

```mermaid
flowchart TD
  U["Upstream packages / language runtime"] --> DIST["Distribution package repository + security patches"]
  DIST --> BASE["Base image artifact + OCI digest"]
  BASE --> APP["Application image build + dependencies"]
  APP --> REG["OCI registry / signed release"]
  REG --> DEP["Deployment / Job / container runtime"]
  DEP --> SBOM["Runtime inventory + SBOM / vulnerability matching"]
  DIST --> ADV["Vendor security advisories"]
  ADV --> MATCH["Reconcile advisory to exact release/package/digest"]
  SBOM --> MATCH
  MATCH --> PATCH["Rebuild, sign, deploy and readback"]
```

**Base image** là image được nêu trong `FROM` của một build stage (hoặc một nền tảng build sử dụng image/pack nền tương đương). Một Dockerfile có thể có:

- **Builder base:** mang compiler, package manager, SDK, toolchain.
- **Runtime/final base:** mang runtime libraries, TLS stack, shell hoặc utilities cần thiết khi container chạy.
- **Helper/sidecar/agent image:** không là stage của app nhưng vẫn là **một image được deploy** với attack surface riêng.
- **`FROM scratch`:** không có một distribution image bên dưới final stage, nhưng mọi binary/shared libraries **được copy vào** vẫn có component provenance và CVEs cần theo dõi.
- **Distroless/minimal/Wolfi-like:** ít shell/package tools hơn; **không đồng nghĩa không có CVE** hoặc không cần SBOM.

Nếu chỉ cập nhật builder base, một số artifact đã copy ra final stage vẫn có thể mang thư viện lỗi thời. Ngược lại, nếu một toolchain vulnerability chỉ ảnh hưởng builder không được đưa vào runtime, phải đánh giá **build compromise/supply-chain risk** riêng, chứ không báo rằng tool chắc chắn đang chạy trong Pod.

### 2.2. Image tag, digest và thời điểm

| Thông tin | Ý nghĩa | Sai lầm cần tránh |
|---|---|---|
| `FROM debian:bookworm-slim` | Tham chiếu tag tại **thời điểm build** | Tag không tự cập nhật image đã build |
| `FROM ...@sha256:<digest>` | Pin content identity của artifact theo registry | Digest pin không tự có bản vá mới |
| `docker image ID` | Identity image local theo engine/model | Không mặc định là OCI index digest |
| `PodSpec spec.containers[].image` | Intent image của container | Tag đang trỏ đâu hiện tại không chứng minh runtime đã dùng gì |
| `status.containerStatuses[].imageID` | Image identity kubelet/CRI báo cho instance | Format imageID khác giữa CRI/engine |
| `SBOM package version` | Thành phần theo analyzer/ecosystem | Không suy patch status chỉ từ upstream version |
| `Vendor advisory` | Trạng thái theo product/release/fix scope | Advisory của distro khác không tự áp dụng |
| `Scanner finding` | Phép so khớp theo DB/rules/crawl time | Có false positives/negatives, stale DB |
| `Rebuild/redeploy event` | Hành động đưa image mới ra | Chưa chứng minh mọi Pod cũ đã rời production |

Một digest có thể vẫn là **đúng, bất biến và đã ký** nhưng **đã lỗi thời về bảo mật** sau ngày có CVE mới. Không “vá” filesystem của image đang chạy rồi coi hệ thống đã được cập nhật; cách phổ biến là **rebuild tạo image digest mới** và cập nhật workload.

## 3. Ai là nhà cung cấp? Phân biệt bốn lớp chịu trách nhiệm

### 3.1. Vendor của image khác vendor của package

Một base `python:3.12-slim` có thể kết hợp:

1. **Maintainer/publisher image:** nhóm phát hành image ngôn ngữ, chọn Dockerfile/base và lịch publish.
2. **Distribution:** ví dụ Debian, cung cấp package security updates cho phần OS trong image cụ thể.
3. **Language upstream/runtime:** ví dụ Python project/PSF, phát hành bản sửa cho interpreter/runtime.
4. **Registry:** nơi lưu OCI artifacts/tags/audit; registry không tự quyết định **trạng thái CVE của tất cả package**.

Với base image của một cloud vendor, OS distribution và image publisher có thể thuộc cùng hệ sinh thái nhưng **product, support window và feed** vẫn khác. Với base “distroless”, kiểm image publisher, OS/package source, artifact SBOM và update cadence, không giả định tất cả dùng Debian release đang được bạn phỏng đoán.

### 3.2. Bảng nguồn phải có trong inventory

| Trường | Ví dụ nhãn minh họa | Vì sao |
|---|---|---|
| `publisher` | vendor-image-team | Quy trách nhiệm publish/retag/base release |
| `imageRepository` | registry.example.invalid/platform/base | Tìm artifact đúng, tránh image giả mạo tên |
| `imageRefRaw` | base:stable | Truy deployment/build intent |
| `baseDigestDeclared` | sha256:... | Bản base được build từ đó |
| `finalArtifactDigest` | sha256:... | Image cuối cùng cần redeploy |
| `osId` | debian / ubuntu / alpine / rhel / amzn | Tìm advisory ecosystem phù hợp |
| `osVersionId` | version/release exact | Chọn đúng branch/support window |
| `packageEcosystems` | deb, apk, rpm, pypi, npm... | Một image có nhiều nguồn advisory |
| `languageRuntime` | python/node/java/go... | Theo runtime CVE độc lập OS |
| `architecture/platform` | linux/amd64, linux/arm64 | Multi-arch có package/manifest khác |
| `sourceAndBuild` | commit, Dockerfile stage, CI run | Truy provenance và update responsibility |
| `supportEndDate` | xác minh vendor policy | Phát hiện EOL và không có bản vá |
| `artifactOwner` | team/service catalog | Gán ticket đúng team |

**Nguồn phân loại:** đọc SBOM, metadata image và bằng chứng build; với distroless/scratch có thể không có `/etc/os-release` accessible ở runtime, nên kết quả “không tìm thấy os-release” là **UNKNOWN**, không mặc định “không dùng OS packages”.

## 4. Bản đồ nguồn thông báo bảo mật chính thức

> Các nguồn dưới đây là **điểm khởi đầu để kiểm tra** chứ không phải cam kết mỗi nhà cung cấp có cùng định dạng/URL API mãi mãi. Phải dùng đúng distro, version, support tier và chính sách phân phối dữ liệu của môi trường.

| Hệ sinh thái | Nguồn có giá trị | Cần kiểm gì |
|---|---|---|
| **Debian** | Debian Security Advisories (**DSA**), Debian Security Tracker, LTS advisories (**DLA**) khi áp dụng | Source/binary package, Debian release, fixed version, supported/LTS scope, trạng thái security/point update |
| **Ubuntu** | Ubuntu Security Notices (**USN**), Ubuntu CVE Tracker, Ubuntu Pro/ESM notice khi áp dụng | Series, package version, Universe/Main, ESM coverage, fix status, kernel vs container userspace |
| **Red Hat / RHEL / UBI** | Red Hat Security Advisories (**RHSA**), Red Hat CVE database, OVAL/errata feeds theo quyền/phạm vi | RHEL major/minor streams, UBI package origin, fixed **RPM NEVRA**, backport, vendor severity |
| **Alpine Linux** | Alpine SecDB, security advisories, package repositories cho stable branches | `v3.x` branch, package name/pkgver, fixed revision `-rN`, support life |
| **Amazon Linux** | Amazon Linux Security Advisories (**ALAS**), AL2/AL2023 package metadata | Đúng Amazon Linux generation, release stream và RPM build version |
| **SUSE / SLES** | SUSE security announcements, CVE/patch channels, OVAL | Product/service pack, entitlement và fixed package version |
| **Google distroless** | Distroless release/build metadata, upstream distribution security feeds, image SBOM khi có | Runtime image variants, package origin, release cadence, rebuild digest |
| **Chainguard / Wolfi** | Vendor security status/SBOM/rebuild feed, Wolfi package advisory/data | Package build, advisory fix state, image provenance và support contract |
| **Docker Official Images** | Official Images repository/library definitions, language/image maintainer release notes | Image tag variant, parent lineage, publish cadence, image digest; không thay distro vendor advisories |
| **Language libraries** | GitHub Advisory Database/GHSA, OSV, upstream release/security advisories, package registry | pip/npm/Maven/Go/Rust ecosystem, exact dependency version và patched ranges |
| **Threat intelligence** | CISA KEV catalog, EPSS, NVD và vendor exploit notes | Evidence exploited-in-wild, likelihood, CVSS context; không thay vendor fixed-version truth |

**Giải thích một số ID:**

- **CVE ID** giúp tham chiếu một lỗ hổng đã được gán mã; CVE không tự chỉ rõ bản vá của tất cả distributions.
- **DSA/USN/RHSA/ALAS** là các thông báo do vendor phát hành; một advisory có thể xử lý **nhiều CVE và nhiều packages**, và một CVE có thể đi qua nhiều advisories.
- **GHSA/OSV** đặc biệt hữu ích với dependencies cấp ứng dụng; nguồn phù hợp phụ thuộc ecosystem/package.
- **NVD/CVSS** hỗ trợ mô tả/điểm mức nghiêm trọng theo thông tin chung, nhưng có thể đi sau vendor và không phản ánh distro backport.
- **KEV** là danh mục lỗ hổng đã được biết có khai thác; kiểm mục CVE và các yêu cầu/ngày trong feed thật, không tự suy tất cả CVEs nghiêm trọng đều trong KEV.
- **EPSS** là xác suất dự đoán khai thác theo mô hình/timestamp; không phải bằng chứng hiện có exploit vào container cụ thể.

**Chỉ định vendor authoritative** cho *fix status của package distro/release*, nhưng vẫn cần threat intel và scanner để tìm rủi ro chưa được vendor gắn tag. Một vendor có thể đánh giá `not affected` vì mã dễ bị lỗi **không nằm trong build**, dù upstream CVE áp dụng phiên bản chung.

## 5. Hiểu advisory đúng phiên bản: backport, EOL và status

### 5.1. Vì sao bản vá backport dễ bị hiểu nhầm?

Một distribution enterprise/stable thường **giữ upstream major/minor version** để ổn định ABI và **cherry-pick/backport security patch** vào package revision của họ. Ví dụ **hoàn toàn giả**:

```text
Upstream project:
  vulnerable:  4.2.0 .. 4.2.7
  fixed:       4.2.8

Distribution "distro-x" branch "stable-y":
  installed:   4.2.5-3+vendorfix2
  vendor note: CVE-20XX-01234 fixed in build 4.2.5-3+vendorfix2

Naive scanner:
  compares 4.2.5 < 4.2.8 => "vulnerable"

Vendor-aware analysis:
  reads distro package revision + official security advisory
  => "fixed for distro-x/stable-y" if evidence matches
```

Các version/advisory trên là **giả lập**; không dùng để xác minh vulnerability thật. Vấn đề không phải “bỏ qua scanner” mà là **so sánh theo package ecosystem của đúng vendor**, giữ bằng chứng backport và sửa scanner/vulnerability DB mapping khi cần.

### 5.2. Một bản vá package có thể khác ở những lớp nào?

- **Upstream fixed version**: version của mã nguồn do dự án gốc phát hành.
- **Distribution fixed package build/version**: `epoch:version-release` (RPM) hoặc Debian/Ubuntu version gồm revision/epoch khi có.
- **Image digest fixed**: **OCI artifact** được rebuild/publish sau khi đưa package đã sửa vào image.
- **Running workload fixed**: Pod/container instance **thực** đã dùng image digest chứa package fixed.
- **Exploit exposure reduced**: Pod securityContext/IAM/egress controls có thể giảm tác động, nhưng không thay patch-status evidence.

**Không so version bằng string lexicographic** (ví dụ `"1.10" > "1.9"` không đúng nếu so chuỗi tùy tiện). Dùng comparator của đúng package manager/vendor feed; RPM có epoch/version/release, Debian dùng thứ tự version riêng, APK có revision riêng.

### 5.3. Vendor fix status khác “package available”

| Tình trạng | Diễn giải đúng | Việc tiếp theo |
|---|---|---|
| `affected`, fix available | Có fixed package/build phù hợp series và nguồn | Rebuild image, kiểm scanner, rollout |
| `affected`, no fix available | Có lỗ hổng nhưng vendor chưa phát bản sửa phù hợp | Mitigations, isolate, monitor, escalation/vendor support, time-bound exception |
| `not affected` | Vendor xác nhận build/feature không ảnh hưởng | Lưu advisory justification, verify package/release |
| `fixed` | Đúng package build/release đã chứa bản sửa | Kiểm image đang dùng build đó và redeployed |
| `under investigation` | Chưa kết luận | Ghi UNKNOWN; theo dõi feed và bảo vệ tạm |
| `won't fix` | Vendor không dự kiến sửa theo product/branch | Đánh giá migration/rebase/compensating controls và risk acceptance |
| `EOL / unsupported` | Không còn được bảo đảm patch theo hợp đồng/nhánh | Migrate sang supported release; không chờ mãi advisory |
| `scanner disagrees` | Vendor/scanner/version inference không khớp | Reconcile SBOM, package version, DB timestamp; không xóa finding không có evidence |

### 5.4. Khi một distro có nhiều support channels

Ubuntu Pro/ESM, Debian LTS/ELTS, RHEL streams/subscriptions và các dịch vụ support mở rộng có thể có **phạm vi sản phẩm/entitlement cụ thể**. Một security fix tồn tại trong một feed nhưng image của bạn chưa được cấu hình sử dụng feed đó **không có nghĩa image đã có fix**. Cần hỏi:

1. OS release/series gì? Main/universe/channel/repository nào?
2. Package source và version/revision **đã cài trong image** là gì?
3. Vendor security notice áp vào nhánh/support tier nào?
4. Build pipeline có credentials/repo access/phương thức update phù hợp không?
5. Image digest mới thực chứa package đã sửa, được scan/attest chưa?
6. Pod/task thực đang dùng digest mới hay vẫn là digest cũ?

## 6. Phân loại advisory theo cấu trúc có thể máy xử lý

### 6.1. Một bản ghi normalized

```json
{
  "advisoryId": "VENDOR-SAMPLE-2026-001",
  "publishedAt": "2026-12-14T00:00:00Z",
  "lastModifiedAt": "2026-12-14T02:00:00Z",
  "sourceType": "distribution-vendor-advisory",
  "sourceUrl": "https://example.invalid/advisory",
  "cveIds": ["CVE-20XX-01234"],
  "product": {
    "osId": "distro-x",
    "osRelease": "stable-y",
    "supportChannel": "vendor-security",
    "architectureScope": ["amd64", "arm64"]
  },
  "package": {
    "ecosystem": "deb",
    "sourceName": "libexample",
    "fixedVersion": "4.2.5-3+vendorfix2"
  },
  "status": "fixed",
  "severity": {
    "vendor": "high",
    "cvss": "UNKNOWN"
  },
  "evidence": {
    "fetchedAt": "2026-12-14T03:00:00Z",
    "verifiedPublisher": false,
    "contentDigest": "UNKNOWN"
  }
}
```

**Đây là dữ liệu giả lập**; ID CVE chứa `20XX` không hợp lệ để truy CVE thực. Trường `verifiedPublisher:false` cố ý nhắc rằng **URL text không tự chứng minh publisher**. Feed production cần được lấy qua domain/credentials/TLS và policy đã phê duyệt; nếu hỗ trợ nội dung ký số/CSAF/OVAL, ghi rõ mức verification.

### 6.2. Những thuộc tính phải lưu khi feed được cập nhật

- Publisher/source URL, product/release/architecture, advisory ID và mối quan hệ tới CVEs.
- Published vs lastModified vs fetched timestamps; có thể retroactively sửa advisory.
- Affected/fixed package names, source package vs binary packages, ecosystems và version scheme.
- Status `under investigation`, `not affected`, `fixed` cùng justification nếu có.
- Severity/risk metrics (vendor, CVSS, KEV/EPSS với source date riêng).
- Package fix availability theo đúng repository/channel; advisories được superseded/withdrawn.
- Parser/version/schema contract, signature/trust nếu nguồn hỗ trợ.
- Evidence snapshot/hash/version trong kho có retention.
- Alert ID và dedup key để không tạo ticket mới mỗi lần feed re-publish cùng finding.

### 6.3. Không biến RSS/email thông báo thành nguồn chân lý duy nhất

Email/RSS/webhook tốt để **phát hiện thay đổi**, nhưng nội dung có thể rút gọn; cần đối chiếu official advisory/package metadata trước khi đặt `fixed`. Một số provider không có webhook chuẩn cho mọi package; có thể polling theo ETag/Last-Modified/API contract/acceptable rate theo sản phẩm. Không scrape vô hạn hoặc vượt điều khoản dịch vụ.


## 7. SBOM, provenance và VEX: cầu nối từ advisory tới artifact

Advisory thường nói về package và distribution release. SBOM giúp xác định thành phần trong image, còn provenance giúp nối artifact với base digest, source commit và build process đã tạo ra nó.

### 7.1. Từ package bị ảnh hưởng tới workload đang chạy

```text
Vendor advisory → distro/release/package/fixed build
  → SBOM package (ecosystem, installed version, PURL)
    → base image digest + app image digest (provenance)
      → Pod UID/containerID/imageID hoặc managed task/revision
        → trusted service owner và on-call
```

Dữ liệu điều tra cần phân biệt:

- **Runtime SBOM:** packages, binaries và shared libraries trong final image.
- **Build-time SBOM/materials:** compiler, package manager, builder container; lỗ hổng có thể ảnh hưởng bảo mật build nhưng chưa chắc được copy vào runtime.
- **Base image SBOM:** package lineage cho các images cùng parent digest.
- **Application dependency SBOM:** npm/PyPI/Maven/Go modules cần GHSA/OSV/upstream feeds, không dùng Debian/RPM version comparator.
- **Provenance:** subject digest của final artifact, base digest thực đã resolve, builder/source identity và build inputs.

Một Dockerfile ghi `FROM base:stable` **không đủ** để biết digest nào đã được builder resolve. Image `scratch`/distroless có thể thiếu package manager metadata nhưng vẫn chứa binaries/libraries dễ tổn thương; khi đó cần build manifests/file/binary analysis.

### 7.2. Phân biệt “không thấy” và “chứng minh không tồn tại”

| Quan sát | Được suy | Chưa được suy |
|---|---|---|
| Scanner báo package affected | Có finding cần vendor-aware assessment | Exploit chắc chắn đã xảy ra |
| SBOM không thấy package | Công cụ chưa phát hiện package theo coverage đã chạy | Vulnerable code chắc chắn không tồn tại |
| Tool chỉ có ở builder stage | Có build/supply-chain exposure | Tool chắc chắn chạy trong final container |
| Package có vendor fixed build | Vendor đã sửa phiên bản cụ thể theo advisory | App image/Pod đang dùng phiên bản đó |
| VEX `not_affected` có signer/evidence | Có assertion có thể kiểm lại | Mọi image variants/versions đều miễn nhiễm |

SBOM từ package database có thể bỏ sót copied libraries, statically linked binaries, vendored code hoặc downloads trong build. Nếu coverage không đủ, ghi `INVENTORY_INCOMPLETE` và mở bổ sung evidence thay vì “not affected”.

### 7.3. VEX không phải giấy miễn trừ tự động

VEX (*Vulnerability Exploitability eXchange*) có thể mô tả trạng thái `not_affected`, `affected`, `fixed`, `under_investigation` theo schema. Một assertion đủ mạnh phải nêu exact subject digest/product/architecture, vulnerability ID, justification, issuer/signer, thời gian, evidence và điều kiện hết hiệu lực. Kiểm xem cấu hình/image thay đổi có làm mất tính đúng của kết luận không.

**Không dùng file VEX tự khai chưa verify để suppress CVE trên mọi images.** Risk owner phê duyệt ngoại lệ theo phạm vi, ngày hết hạn và thời điểm re-evaluate.

## 8. Thiết kế hệ thống theo dõi vendor advisories

### 8.1. Pipeline ingestion → matching → patch → runtime

```mermaid
flowchart TD
  V["Official vendor notices + distro package metadata"] --> ING["Fetch/verify; retain timestamps"]
  T["OSV/GHSA/NVD + CISA KEV + EPSS"] --> ING
  SB["Base/final digests + SBOM/provenance"] --> MATCH["Match distro/release/package/arch"]
  ING --> MATCH
  MATCH --> TRI["Risk triage + affected fleet"]
  TRI --> DEC{"Fix status?"}
  DEC -- "Fix available" --> B["Rebuild using fixed base/packages"]
  DEC -- "No fix/EOL/unknown" --> M["Mitigation + risk owner + follow-up"]
  B --> S["Rescan + sign + provenance"]
  S --> DEP["Canary + rollout immutable digest"]
  DEP --> RB["Readback runtime imageIDs/revisions"]
  RB --> E["Evidence, monitoring and closure"]
  M --> E
```

### 8.2. Năm trigger độc lập

1. **New/updated vendor advisory:** re-evaluate mọi artifact có package/release phù hợp, kể cả digest đã scan PASS trước đó.
2. **New OCI artifact:** đăng ký digest, SBOM/provenance, scan results và service owner.
3. **Base tag updated:** so parent digest/contents; tag đổi chỉ là **tín hiệu** cần review, không tự là fix.
4. **Workload rollout/new task:** cập nhật per-container imageID và ownership.
5. **Distribution/base EOL:** tạo migration ticket đúng lúc support policy yêu cầu; không chờ CVE không thể vá.

### 8.3. Inventory có hai chiều

| From | To | Bằng chứng |
|---|---|---|
| Base digest | Final image digests | CI provenance/materials + build graph |
| Final image digest | Pods/tasks/revisions | Live/historical runtime imageID |
| Workload | Service owner | Controller UIDs + trusted service catalog |
| Advisory/package | Base/final images | SBOM distro/release/package match |
| Vendor fixed build | Approved rebuild | Package inventory, CI/signing/scanner |
| New artifact | Runtime instances | Rollout readback từng container/platform |
| CVE/KEV/EPSS | Priority queue | Timestamped intelligence + exposure |
| Exception | Evidence/expiry | Risk ticket/VEX scoped and approved |

Hệ thống cần trả lời cả “Base digest X nằm trong những final images nào?” và “Advisory Y đang ảnh hưởng các Pod/task nào **thực sự chạy**?”.

### 8.4. Feed quality và quyền hạn

- Ưu tiên API/RSS/OVAL/CSAF chính thức theo khả năng vendor, với source verification, auth/rate limits.
- Lưu publishedAt, lastModifiedAt và fetchedAt tách biệt.
- Nếu feed lỗi, báo `STALE_FEED`, dùng snapshot lịch sử có chú thích, **không ghi PASS mới vô điều kiện**.
- Dedup theo vendor + advisory ID + product/release/package, không chỉ CVE ID.
- Khi advisory bị supersede/withdrawn, lưu phiên bản và quyết định đã đưa ra.
- Monitor parser/schema changes, latency, missed events.
- Job đọc advisory chỉ cần quyền read-only, không được deploy/delete registry.

## 9. Ghép CVE với package theo đúng ecosystem

### 9.1. Các điều kiện cần

```text
advisory ID + CVE
vendor/product/release/channel
source/binary package identity + ecosystem
architecture and installed package version
vendor affected range/fixed build/status
SBOM component location and image digest
observation timestamp and scanner DB version
```

CVE trong `openssl` không có nghĩa mọi component có chữ “openssl” đều affected. Cần phân biệt source vs binary package, release-specific build/backport và exact package manager comparator. File `/etc/os-release` có ích nhưng không bất biến/luôn hiện diện trong distroless; scanner cần cung cấp detector/method/coverage.

### 9.2. Decision tree

```mermaid
flowchart TD
  A["CVE/advisory"] --> B{"Exact distro/release/package known?"}
  B -- "No" --> U["UNKNOWN + inventory request"]
  B -- "Yes" --> C{"Package present with reliable coverage?"}
  C -- "No, proven" --> NA["Not applicable with evidence"]
  C -- "Unknown" --> U
  C -- "Yes" --> D{"Vendor status?"}
  D -- "Not affected" --> N["Keep vendor justification"]
  D -- "Fixed build installed" --> F["Verify digest and rollout"]
  D -- "Affected, fix available" --> R["Rebuild, test, sign, deploy"]
  D -- "No fix/under investigation/EOL" --> M["Mitigation + risk owner"]
```

### 9.3. Scanner–vendor disagreement

| Tình huống | Xử lý |
|---|---|
| Scanner báo vulnerable, distro backport | Verify distro release/exact package build/official notice; đề nghị scanner DB correction |
| Scanner PASS nhưng vendor CVE mới | Re-scan DB hiện hành, kiểm SBOM và fixed build |
| Vendor `under investigation` | Giữ UNKNOWN, mitigation theo risk |
| Base fixed nhưng app copy lib cũ | Kiểm final SBOM/files và Dockerfile COPY |
| Upstream version “cũ” nhưng vendor nói fixed | Dùng vendor package version comparator |
| CVE chỉ ở builder tooling | Đánh giá CI/build compromise vs runtime riêng |
| Fix chỉ cho một architecture | Resolve OCI platform manifests và nodes |
| Advisory cho nhánh EOL | Migrate/rebase, không giả định patch sẽ có |

**False positive/false negative là giả thuyết cần bằng chứng**, không là lý do đóng ticket tùy tiện.

## 10. Ưu tiên vá theo khả năng khai thác và exposure

CVSS không phải thứ tự xử lý đầy đủ. Ưu tiên phải xét:

- **Exploit evidence:** KEV/vendor known-exploited/threat intel theo thời điểm.
- **Reachability:** public ingress, untrusted input, code path và process privilege.
- **Blast radius:** secrets, IAM, hostPath/runtime socket, dữ liệu nhạy cảm, multi-tenant.
- **Affected fleet:** Pods/Jobs/tasks và digest thực; production/staging.
- **Fix:** có vendor fixed build/replacement? distro/EOL?
- **Quality:** SBOM completeness, backport proof, confidence của imageID.
- **Compensating controls:** non-root, RO rootfs, seccomp, drop caps, network policy/IAM least privilege; chỉ giảm rủi ro, **không thay bản vá**.

| Ca | Hướng xử lý |
|---|---|
| Known exploited, public workload, package affected | Containment và patch/IR cấp bách |
| Critical upstream, distro build đã fixed | Verify vendor package/advisory và scanner discrepancy |
| Builder-only CVE | Patch builder/harden CI, đánh giá provenance |
| Sidecar vulnerable với hostPath/privileged | Tăng ưu tiên, phối hợp Platform |
| EOL base ở production | Migration/rebase, scoped short-lived exception |
| Verified VEX `not_affected` | Lưu subject/evidence/expiry, re-evaluate |
| Base patch published, Pods vẫn digest cũ | Rebuild/redeploy và runtime readback |

**Không có một SLA vá mặc định cho mọi CVE.** Tổ chức phải phê duyệt SLA dựa vào risk tier và exploit evidence; exceptions có owner/expiry.

## 11. Remediation lifecycle: từ advisory tới image digest mới

### 11.1. Quy trình mười bước

1. **Detect:** nhận official vendor advisory và scanner/KEV/EPSS changes.
2. **Classify:** xác định exact distro/release/channel/package/version/architecture và fix status.
3. **Scope:** nối base digest → final image digests → live/historical Pods/jobs/tasks/revisions.
4. **Prioritize:** rủi ro exploitable, privilege/data impact, fix availability và owner.
5. **Plan:** chọn patched base/OS packages, compatibility tests, rollback và decision gate.
6. **Rebuild:** dùng trusted builder và source, cập nhật base digest không sửa container runtime in-place.
7. **Verify:** new SBOM, vendor package build, scanner, provenance/signature và policy.
8. **Release:** push approved immutable app image digest, cập nhật manifest/task definition/revision.
9. **Readback:** xem per-container imageID và architecture, canary, old replicas/Jobs/revisions.
10. **Close/reopen:** giữ evidence, deadline, reopen nếu vendor status hoặc vulnerability database thay đổi.

### 11.2. Bốn câu nói “đã cập nhật” không tương đương

| Khẳng định | Bằng chứng cần có |
|---|---|
| Vendor đã sửa CVE | Advisory fixed build cho distro/release/channel cụ thể |
| Base image mới chứa fix | Package inventory/SBOM và exact base digest mới |
| App đã rebuild từ base fixed | CI build provenance/materials và new app digest được scan/ký |
| Production đã khắc phục | **Tất cả workload đang affected** đã chuyển imageID/revision tương ứng, traffic/Jobs được kiểm |

Đừng gắn `DONE` khi mới thấy vendor phát patch nhưng CI chưa build, hoặc registry tag được retarget mà Pods còn chạy digest cũ.

### 11.3. Khi vendor chưa có bản vá

Nếu có exploit evidence hoặc workload quá exposed, incident commander có thể chọn giảm network exposure, chặn chức năng vulnerable, thu hẹp IAM, thay base/vendor hoặc cô lập service theo change control. Ghi risk owner, deadline, vendor escalation và verification của compensating controls. **Không tắt scanner/admission hoặc sửa DB để tuyên bố fixed.**

## 12. Dockerfile: từ mutable base sang rebuild được kiểm soát

### 12.1. Phản mẫu

```dockerfile
# PHẢN MẪU: tag mutable và dependencies không khóa.
FROM python:latest
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
CMD ["python", "app.py"]
```

Nguy cơ: `latest` không tạo artifact reproducible; base có thể đổi OS release ngoài review; dependencies không pin/hash; `COPY . .` có thể đưa secrets/build outputs vào image; thiếu non-root default.

### 12.2. Mẫu có kiểm soát, chưa dùng trực tiếp để build

```dockerfile
# KHÁI NIỆM: thay digest bằng digest thật được verify theo policy.
FROM python:3.12-slim@sha256:<approved-base-digest>

WORKDIR /app

# Mẫu giả định base Debian và hỗ trợ các lệnh này.
RUN addgroup --system appgroup \
    && adduser --system --ingroup appgroup --uid 10001 app

COPY --chown=app:app requirements.lock /app/requirements.lock

# requirements.lock phải là requirements format có hashes hợp lệ
# cho TẤT CẢ transitive dependencies.
RUN pip install --no-cache-dir --require-hashes \
    -r requirements.lock

COPY --chown=app:app app/ /app/app/
USER 10001:10001
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
CMD ["python", "-m", "app"]
```

Đây là **template** với digest placeholder nên không chạy nguyên văn; thực tế cần chọn base version còn được hỗ trợ, pin digest/index đúng platform, kiểm signer/SBOM và version của pip/lockfile. Non-root giảm đặc quyền nhưng không sửa CVE trong Python/libc. Read-only rootfs/capabilities/seccomp, egress/IAM thuộc runtime policy, không tự xuất hiện từ Dockerfile.

### 12.3. Khi cần cài package trong image dựa trên Debian/Ubuntu

```dockerfile
# Chỉ minh họa khi repo/channel/version được dự án chấp thuận.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
```

Lệnh `apt-get update` phải đi **cùng RUN với install** để tránh cache index sai. Đây **không phải** phương án auto-patch mọi CVE; base digest, repository snapshots/version, lockfile và artifact provenance phải được quản trị. Không đưa lệnh apt vào Alpine/RHEL và không chạy package manager trực tiếp trong workload đang sống để “vá image”.

## 13. Multi-stage build: builder và runtime đều cần security lifecycle

### 13.1. Ví dụ Go + final minimal image

```dockerfile
# SƠ ĐỒ BUILD có placeholders, không dùng để build nguyên văn.
FROM golang:<supported-version>@sha256:<verified-builder-digest> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/api ./cmd/api

FROM gcr.io/distroless/static-debian12:nonroot@sha256:<verified-runtime-digest>
COPY --from=build /out/api /api
USER nonroot:nonroot
ENTRYPOINT ["/api"]
```

- Builder base chứa Go compiler, TLS libraries, package manager và module cache; có thể cần vá cả builder CVEs.
- Final stage không tự nhận toàn bộ packages của builder, nhưng binary được copy có thể mang static/vendored code dễ tổn thương.
- `CGO_ENABLED=0` giảm một số native-link dependencies nhưng không chứng minh Go standard library hoặc binary không có CVE.
- Distroless/scratch giảm surface, không miễn scanner/SBOM và runtime base advisories.
- Nếu base final không có shell/package database, thu provenance và metadata **ở build**, không cài tool vào production chỉ để kiểm.
- Khi security fix trong Go/toolchain làm thay binary, rebuild app ngay cả khi runtime base digest không đổi.
- Khi CVE chỉ ở build-stage dependency, đánh giá nguy cơ **supply-chain compromise** riêng với runtime package exposure.

### 13.2. Không chỉ vá một image

Service có thể triển khai init container `db-migrate`, sidecar proxy, log shipper và runtime image chính. CVE trong init/sidecar có thể vẫn tác động dữ liệu hoặc node dù app image đã vá. Image inventory phải lấy **mọi regular/init/ephemeral containers** và các Job/CronJob templates liên quan; scanner cho app không đại diện cả Pod.

## 14. OCI multi-architecture: một tag có thể chứa nhiều trạng thái vá

```mermaid
flowchart TD
  IDX["Approved OCI index digest I"] --> AMD["linux/amd64 manifest M1"]
  IDX --> ARM["linux/arm64 manifest M2"]
  AMD --> P1["Package build A"]
  ARM --> P2["Package build B"]
  P1 --> VEN["Vendor advisory status by arch/release"]
  P2 --> VEN
```

Một image multi-arch release có thể đã có patched package cho amd64 nhưng arm64 vẫn `under investigation`, hoặc scanner coverage khác nhau. Không đóng finding chỉ vì CI index được ký nếu một platform manifest thực còn affected.

| OS/architecture | Artifact | Package state | Kết luận |
|---|---|---|---|
| linux/amd64 | Index I-NEW → M-AMD-NEW | Fixed build, verified | PASS cho amd64 **nếu** runtime imageID đúng |
| linux/arm64 | I-NEW → M-ARM-NEW | Under investigation | UNKNOWN cho arm64 |
| Old running Pod | I-OLD → M-AMD-OLD | Affected | FAIL, cần rollout/containment |
| Future scheduled Job | Planned I-NEW | CI scanner PASS, chưa start | NOT YET RUNTIME VERIFIED |

Đây là **IDs giả**. Với runtime `imageID` khác CI index digest, phải xác định OCI mediaType, per-platform manifest, image config digest hoặc format CRI trước khi so. Lưu raw imageID, registry mapping, runtime version/source và confidence; không coi mismatch đơn thuần là supply-chain compromise.

## 15. CI/CD patch gate theo artifact và theo workload

### 15.1. Cổng kiểm

| Stage | PASS khi |
|---|---|
| Base inventory | Biết publisher, distribution/release/support, parent digest |
| Feed freshness | Vendor notices và package metadata được sync đáng tin |
| SBOM completeness | OS/runtime/language packages và copied components đạt coverage policy |
| Vulnerability matching | Distro-aware backports và fixed builds được đối chiếu |
| Risk gate | Không có affected unaccepted finding vượt risk threshold |
| Provenance | Build source/builder/base digest/materials được verify |
| Signing | Output digest được signer/identity approved ký; attestation subject khớp |
| Registry | Publish immutable digest với IAM, retention và audit |
| Deployment config | Pod/task/revision pin approved digest, secrets/network context reviewed |
| Compatibility | Smoke, integration, ABI/TLS, DB/CSI, latency/resource tests đạt |
| Canary | Rollout từng phần với metrics/rollback plan |
| Runtime verification | Mọi container/status/revision thuộc scope đã chạy digest mới |
| Evidence closure | Advisory → image digest → runtime workloads → owner/ticket được ghi |

### 15.2. Release evidence record

```yaml
# MẪU HỒ SƠ, không phải Kubernetes resource.
basePatchRelease:
  serviceId: invoice-api
  advisoryIds: ["VENDOR-SAMPLE-2026-001"]
  osId: distro-x
  osRelease: stable-y
  previousBaseDigest: "sha256:<old-digest>"
  approvedBaseRef: "registry.example.invalid/base@sha256:<new-base-digest>"
  newAppDigest: "sha256:<new-app-digest>"
  sbomEvidenceRef: "secure-store://release/sbom"
  vendorFixEvidence: "approved-advisory-ref"
  scannerPolicyVerdict: PASS
  provenanceVerification: PASS
  signerVerification: PASS
  compatibilityTests: PASS
  canaryStatus: PENDING
  productionImageIdReadback: PENDING
  owner: team-invoice
```

Các PASS là **giá trị mẫu**, không phải kết quả kiểm thật. Không đổi production status thành PATCHED khi `canaryStatus` hoặc `productionImageIdReadback` còn PENDING.

## 16. Kubernetes/OCI rollout và kiểm chứng runtime đã vá

### 16.1. Ba trạng thái phải kiểm khác nhau

1. **Desired state:** Helm/GitOps/Deployment/CronJob templates đã được thay bằng approved image digest.
2. **Controller reconciliation:** Deployments/ReplicaSets/Jobs/DaemonSets thực sự tạo workloads theo desired state, rollout/status không lỗi.
3. **Observed runtime:** `containerStatuses[].imageID`, `initContainerStatuses[].imageID` và các managed-task/revision equivalents đã phản ánh artifact chứa patched packages.

Kubernetes Deployment thường có nhiều ReplicaSets/Pods khi rolling update; scale/canary có thể giữ old image cho đến khi kết thúc. StatefulSet có rolling update/special update partition; DaemonSet có heterogeneous nodes; CronJob chỉ tạo Job mới ở lịch tiếp theo, các Job cũ có thể còn chạy.

### 16.2. Kiểm before/after không làm mất chứng cứ

- Trước khi rollout: snapshot imageID, Pod UIDs, node architecture, release/controller UIDs, secrets/IAM/network privileges, CVE evidence.
- Sau khi deploy: kiểm conditions/available replicas và **per-container** status; chưa đủ nếu chỉ thấy `kubectl apply succeeded`.
- Với no-fix/EOL: không coi migration plan là applied fix.
- Nếu rollback về old digest, kiểm bản cũ còn CVE hay không, schema/data compatibility và owner approval.
- Với Kubernetes Pod/Job đã xóa: dùng historical imageID/CRI/security telemetry, không gán imageID của Pod mới vào event cũ.
- Với serverless managed: theo dõi actual revisions/tasks, traffic split, background jobs và provider API readback; không mặc định có node/Pod API.

### 16.3. Tuyên bố closure phải giới hạn phạm vi

Một câu phù hợp:

> “Trong cluster `prod-a`, tại 10:30 UTC, toàn bộ regular/init containers của các Pods thuộc Deployment UID X được kiểm bằng Pod status đều sử dụng imageIDs thuộc approved index I-NEW cho amd64. Các CronJob chưa tạo Job mới và namespace B chưa có đủ evidence nên trạng thái toàn dịch vụ là **PARTIAL**, không phải PATCHED toàn fleet.”

Đây là **ví dụ cấu trúc báo cáo**, không phải một kết quả thực. Closure cần tách artifact verified, runtime verified và unknown/exceptions rõ.

## 17. Khi không thể vá ngay: ngoại lệ và compensating controls

### 17.1. Ngoại lệ phải ràng buộc đúng artifact

Một ngoại lệ “bỏ qua CVE-XXXX ở tất cả containers” là nguy hiểm. Hồ sơ có thể cấu trúc như sau:

```yaml
# Hồ sơ quản trị minh họa, KHÔNG là Kubernetes API.
remediationException:
  id: PATCH-EXC-001
  cve: CVE-20XX-01234
  advisory: VENDOR-SAMPLE-2026-001
  serviceId: invoice-api
  imageDigest: "sha256:<approved-exception-scope>"
  osRelease: "distro-x/stable-y"
  package: libexample
  affectedStatus: affected-no-vendor-fix
  runtimeExposure: "public-api-with-validated-inputs"
  compensatingControls:
    - "Restrict inbound to approved API gateway"
    - "Limit network egress and runtime IAM"
    - "Disable vulnerable feature where possible"
  owner: invoice-service-owner
  securityApprover: security-reviewer
  decision: CONDITIONAL
  expiresAt: "2027-01-15"
  reopenWhen:
    - "Vendor releases fixed package"
    - "New exploit evidence"
    - "Image/runtime configuration changes"
```

Các trường là **dữ liệu mẫu**; cần áp policy/admission/ticket engine thật của tổ chức để thực thi. Không được đánh giá `not_affected` nếu chỉ vì áp mitigations; phần mềm vẫn *affected* nhưng có risk treatment.

### 17.2. Tập kiểm soát bù trừ có thể cân nhắc

- **Input:** hạn chế file/upload types, parser paths, request size, disable vulnerable feature.
- **Network:** internal-only ingress khi phù hợp, WAF/API gateway, NetworkPolicy/CNI, outbound allowlist.
- **Identity:** non-root, minimal ServiceAccount, drop capabilities, no privilege escalation, limited cloud IAM.
- **Data:** giới hạn secrets/bucket permissions, token rotation và access logs.
- **Runtime:** read-only rootfs, seccomp RuntimeDefault/hardened profile khi hỗ trợ, không hostPath/runtime socket.
- **Monitoring:** thêm detection rules, IOC/egress/privilege alerts và anomaly review.
- **Placement:** tách workload/node pool/risk tier nếu threat model yêu cầu.
- **Response:** runbook containment/rollback và người chịu trách nhiệm quyết định.

Những lớp này có thể giảm **blast radius**, nhưng không thay fixed package; tránh ghi “patched” chỉ vì giảm exposure.

### 17.3. Giới hạn ngoại lệ

| Điều kiện | Cách xử lý |
|---|---|
| Ngoại lệ hết hạn | Tự mở lại finding, review fix status và mitigation |
| Image digest mới nhưng config tương tự | Không tự áp ngoại lệ cũ nếu subject scope khác |
| CVE được đưa vào KEV | Rà severity/priority lại, có thể hủy ngoại lệ |
| Service public/permission thay đổi | Reassess exploitability và risk |
| Vendor phát patch | Lập kế hoạch rebuild/rollout, không giữ ngoại lệ vô thời hạn |
| Scanner dữ liệu khác vendor | Verify lại distro package/advisory/scan DB |
| Support channel bị EOL | Migrate hoặc escalation, không coi no-fix là bình thường |

## 18. Ownership và trách nhiệm khi advisory đến

### 18.1. RACI theo bước

| Control | Responsible | Accountable | Consulted |
|---|---|---|---|
| Theo dõi official vendor feeds | Security/Vulnerability Management | Security lead | Platform |
| Duy trì base image catalog | Platform/Base Image Team | Platform owner | App |
| Reconcile scanner vs vendor backport | Security + Base Image Team | Security lead | Vendor/OS maintainer |
| Build/update base digest | Base Image/CI Team | Base image owner | Security |
| App rebuild và update dependencies | App/Release Team | Service owner | Platform |
| Sửa builder/CI trust và signing | Build/Release Platform | Release owner | Security |
| Đánh giá runtime exposure | App/SOC/IAM | Service/data owner | Security |
| Kubernetes/managed rollout | SRE/Platform | Service owner | App |
| Xác minh Pods/Jobs/old revisions | Platform/Telemetry | Service owner | SOC |
| Incident khẩn cấp | IR/SOC/Incident commander | Incident commander | Tất cả liên quan |
| Risk exception và deadline | Security + Risk Owner | Data/Service owner | Platform |

**Không nhầm:** Nhà phát hành OS/base image có thể chịu trách nhiệm công bố/đưa package fix; cloud provider có thể quản kernel/host compute; **khách hàng** vẫn phải rebuild app image và redeploy workloads của mình.

### 18.2. Quy tắc gán owner theo lineage

- Base image là shared asset; Platform quản parent/base patch cadence.
- Mỗi app/final image digest có owner của service/repository, không chỉ maintainer base.
- Nếu sidecar/agent image shared được inject tự động, Platform/vendor owner phải tham gia cùng app owner.
- Nếu CronJob đã xóa Pod, service owner/data owner vẫn cần đánh giá kết quả đã xử lý.
- Nếu nhãn `team=...` do developer tự đặt và không enforced, không dùng làm nguồn duy nhất cho auto-routing hoặc containment.
- Khi owner thiếu, route SOC/Platform fallback để không bỏ finding nghiêm trọng.

## 19. Thiết kế SLI/SLO cho chu kỳ cập nhật

### 19.1. Đo từng bước, không chỉ số “CVEs open”

| Chỉ số | Ý nghĩa |
|---|---|
| Advisory ingestion lag | Từ published/modified time tới ingest được nguồn |
| Feed freshness | Lần sync thành công gần nhất theo vendor/branch |
| Base coverage | % base digests có OS release, publisher, support status |
| SBOM coverage | % final/base digests có SBOM đủ theo policy |
| Affected fleet identification time | Từ advisory tới danh sách service/owner/Pods affected |
| Scanner–vendor conflict backlog | Findings cần reconcile bản vá backport |
| Fix availability lag | Từ vendor phát fix tới approved base digest mới |
| Rebuild lead time | Từ base fixed tới app image digest đã scan/ký |
| Canary verification time | Từ release tới functional/security tests và rollout evidence |
| Runtime patch completion | % affected active instances không còn old digest |
| EOL workload backlog | Số images/workloads trên unsupported base |
| Exception age / expiry | Số risk exceptions quá hạn |
| Reopened CVEs | Findings trước đây closed nhưng vendor/scan DB thay đổi |
| Unknown package/arch cases | Chưa xác minh due to missing SBOM/OCI mapping |
| Incident MTTR | Thời gian từ exploitable finding tới mitigation được chứng minh |

Không đặt tỷ lệ 100% hay một thời hạn cố định nếu chưa khảo sát phạm vi, release policy và runtime support. Có SLO riêng cho exploited/KEV, internet-facing, high-risk tenants và no-fix/EOL.

### 19.2. Một dashboard nên hiển thị

- **Nguồn advisory:** official publisher, OS version, advisory ID và last sync.
- **Vulnerability state:** affected/fixed/not affected/unknown, CVE, package, fixed build.
- **Artifact lineage:** base digest → app digest → scanner/CI signer records.
- **Runtime exposure:** clusters/namespaces, owner, container name, imageID, node/platform.
- **Deadline:** fix released date, ticket due date, exception expiry.
- **Impact:** host privilege, IAM scope, public ingress, sensitive data and last incident/alert.
- **Verification:** new imageID coverage, old revisions/tasks, canary result và open gaps.

Một dashboard chỉ hiện “green” khi scanner hiện không thấy CVE có thể gây yên tâm sai nếu feed stale, image không có SBOM hoặc Pod cũ vẫn chạy digest trước vá.

## 20. Security advisory không chỉ đến từ OS

### 20.1. Ngôn ngữ/runtime và dependencies

Ví dụ image Node/Python/Java/Go có ít OS packages nhưng vẫn có vulnerabilities ở interpreter/JVM, app modules, TLS/HTTP libraries hoặc copied native dependencies. Vì vậy cần theo dõi song song:

- OS vendor fixes (distribution package ecosystem).
- Runtime/language project security releases.
- Language dependency advisories qua GHSA/OSV/upstream and package registries.
- Container image publisher release/tag/digest updates.
- CI/builder images và build tools package advisories.
- Kubernetes/CRI/CNI/CSI/base host advisories do Platform/cloud provider quản theo deployment model.
- Registry/signing/attestation tooling vulnerabilities ảnh hưởng integrity.

**Một thông báo bảo mật của host kernel không đồng nghĩa package glibc trong image đã vá**, và ngược lại. Trong Kubernetes tự quản, node/containerd/kubelet patches là trách nhiệm riêng so với app image. Với managed serverless, provider có phần host patch theo sản phẩm nhưng không tự sửa Dockerfile của khách hàng.

### 20.2. Lập bản đồ dependency ownership

| Thành phần | Nguồn advisory chính | Owner cập nhật |
|---|---|---|
| Debian/Ubuntu packages trong base | DSA/USN và distro metadata | Base image/App owner |
| RHEL/UBI RPM packages | RHSA/Red Hat security metadata | Base image/App owner |
| Alpine apk packages | Alpine SecDB/branch repos | Base image/App owner |
| Amazon Linux packages | ALAS theo release | Platform/App owner |
| Python/pip dependencies | Python upstream/OSV/GHSA/PyPI ecosystem | App/Release |
| Node/npm dependencies | Node upstream/GHSA/OSV/npm ecosystem | App/Release |
| Java/Maven dependencies | GHSA/OSV/upstream vendor/security bulletins | App/Release |
| Go compiler/stdlib/modules | Go security advisories/OSV/GHSA | Build/App owner |
| Containerd/Kubelet/Host OS | Kubernetes/CRI/vendor advisories | Cluster/Node Platform |
| Cloud managed compute host | Cloud provider product advisories | Provider + customer impact tracking |
| Admission/signing tools | Project/vendor release notes | Platform/Security |

Nếu App xây base image nội bộ, nó có thêm trách nhiệm publish base release với provenance và thông báo tới downstream consumers, không chỉ chờ external registry.

## 21. Diễn tập sự cố A — Advisory có fix nhưng toàn bộ Pod vẫn chạy base cũ

**Bối cảnh giả:** Security nhận vendor advisory `VENDOR-2026-041` về `libdemo` trong `distro-x stable-y`, có fixed package build. Base maintainer cập nhật tag `stable` sang digest B2 và thông báo “patched”. Ứng dụng API vẫn dùng final image digest A1 build từ base B1; Kubernetes Deployment vẫn khai báo A1. Một Pod được restart nhưng vẫn chạy A1 vì image ref app không đổi.

### 21.1. Các tuyên bố cần kiểm

| Tuyên bố | Kết luận |
|---|---|
| “Base tag stable đang trỏ B2” | Đúng **ở thời điểm kiểm**, không chứng minh app đang dùng B2 |
| “A1 đã được build từ B2” | Chưa có bằng chứng, cần build provenance |
| “Pod restart nên đã vá” | Sai; phải xem Pod imageID |
| “Scanner hiện tại thấy A1 affected” | Cần vendor-aware matching; giả sử finding đã xác minh |
| “Vendor đã phát fixed package” | Có thể đúng theo advisory nhưng không tương đương production patched |

### 21.2. Quy trình điều tra

1. Xác minh vendor notice áp đúng distro/release/package và fixed build.
2. Đối chiếu SBOM B1/B2, xác định base nào có fixed package.
3. Kiểm build provenance A1; nếu parent là B1 thì chưa rebuild với fix.
4. Tìm mọi app image digests phụ thuộc B1, không chỉ API.
5. Lấy workload inventory per-container imageID và owners.
6. Base owner publish digest B2 được verify, App team rebuild A2 và scan/sign.
7. CI/Platform deploy A2 theo rollout có canary và rollback.
8. Readback tất cả Pods/Jobs/revisions; xác nhận old image A1 không còn chạy ngoài exception.
9. Lưu timeline vendor fix → base update → app rebuild → runtime adoption và lead times.

**Không thực hiện** `kubectl rollout restart` trên production chỉ để xem; việc restart với old image không giải quyết CVE.

## 22. Diễn tập sự cố B — Scanner báo CVE dù distro đã backport

**Bối cảnh giả:** scanner dùng upstream fixed version 4.2.8, nhìn package version 4.2.5 nhưng không hiểu revision `-3+vendorfix2`; báo high. Vendor advisory cho distro/branch cụ thể ghi `4.2.5-3+vendorfix2` đã fixed. Team phát triển định bỏ scanner rule trên mọi images.

### 22.1. Vì sao không nên suppress toàn cục

- Scanner có thể đúng với **distro khác** hoặc package build cũ `4.2.5-3+vendorfix1`.
- Có thể image chứa bản copy thủ công của upstream vulnerable lib ngoài distro package.
- Advisory vendor chỉ nói về một series/support channel, không tất cả variants.
- Fix backport có thể chưa được đưa vào digest đang chạy; kiểm package installed version thật.
- Một suppression toàn cục có thể che những findings mới xuất hiện sau.

### 22.2. Runbook quyết định

1. Lấy scanner ID, DB version, package evidence/location, current image digest.
2. Xác định distro ID/release/channel và package version **theo manager**.
3. Đọc vendor advisory/errata, fixed build và ảnh hưởng theo architecture.
4. Kiểm exact package build trong final image SBOM và nếu cần binary/source provenance.
5. Lập vendor-aware VEX/finding exception chỉ cho artifact digest/product/release cụ thể với evidence/expiry.
6. Báo scanner vendor/DB maintainer nếu rule thiếu backport metadata.
7. Giữ giám sát advisory changes và kiểm lại khi image rebuild/OS series đổi.
8. Cập nhật dashboard rằng finding là `VENDOR_FIXED_VERIFIED` (trong scope) nhưng **không nói mọi images đã fix**.

**Kết quả:** ưu tiên bằng chứng vendor/package hơn so sánh upstream version đơn giản, nhưng không lạm dụng nó để bỏ việc vá.

## 23. Diễn tập sự cố C — Base release EOL và không còn bản vá

**Bối cảnh giả:** nhóm đang vận hành API kế thừa trên distro branch đã EOL. Vendor không phát security updates theo entitlement hiện có; scanner báo nhiều CVEs; app có yêu cầu tương thích một thư viện cũ. Team muốn tiếp tục giữ image pin digest và giải thích “đã ổn định suốt một năm”.

### 23.1. Phân rã rủi ro

- Pin digest giúp tái hiện artifact, **không tạo patch** sau EOL.
- Không có advisory mới không chứng minh không có vulnerabilities, chỉ có thể vì support ended.
- Backport từ branch/community fork không được tự coi là vendor-supported.
- Nếu container Internet-facing và runtime IAM rộng, residual risk tăng dù app đang healthy.
- Migration có thể cần nâng runtime, ABI, DB drivers, TLS stacks và library compatibility.

### 23.2. Kế hoạch khắc phục

1. Xác định support end status từ vendor/entitlement theo product/series.
2. Lập danh sách packages, capabilities và blockers khi chuyển supported base.
3. Chọn supported base image/provider và kiểm publisher/provenance/SBOM.
4. Rebuild app trong CI/staging, chạy integration tests và kiểm backward compatibility.
5. Nếu chưa chuyển ngay, giới hạn ingress/egress/IAM/data, thêm telemetry và risk exception hạn ngắn.
6. Thiết kế canary/rollback sao cho không tái mang image EOL hoặc gây data corruption.
7. Readback bản chạy mới trong mọi clusters/architectures/jobs.
8. Đóng exception khi migration có chứng cứ, và thêm EOL alerts trước kỳ support end tiếp theo.

### 23.3. Quyết định “không fix” hợp lệ khi nào?

Chỉ khi risk owner có đủ evidence, đánh giá tác động, biện pháp bù trừ, scope/expiry và người duyệt theo chính sách. Không thể chuyển EOL thành `fixed` bằng một nhãn tùy ý hoặc xóa CVE khỏi scanner DB.

## 24. Thực hành A — Kiểm kê base image từ Dockerfile mà không build

**Mục tiêu:** nhận diện tất cả build stages, phân biệt builder/runtime base và ghi nguồn advisory cần theo dõi. Lab dùng **Dockerfile giả** do học viên tạo trong thư mục cá nhân; không pull/run image.

### 24.1. Dockerfile minh họa

```dockerfile
# Dữ liệu lab, symbolic digest KHÔNG hợp lệ để build.
ARG RUNTIME_BASE=registry.example.invalid/base/runtime@sha256:<runtime-digest>
FROM golang:<supported-version>@sha256:<builder-digest> AS builder
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

FROM $RUNTIME_BASE AS app
COPY --from=builder /out/server /server
USER 10001:10001
ENTRYPOINT ["/server"]
```

Hãy đánh dấu:

- `builder`: Go toolchain/base digest, OS packages của builder và Go/module advisories.
- `app`: runtime base có thể đến từ build ARG; cần giá trị thực CI sử dụng.
- Binary được copy: có thể mang static/vendored vulnerable code; SBOM final phải bao phủ.
- Chưa có provenance/SBOM, chưa biết `osId/osVersion` của base runtime → **UNKNOWN**, không đặt `fixed`.
- Builder image và runtime base có thể thuộc hai distributions khác, không áp một vendor comparator cho cả hai.
- Nếu CI override build ARG, phải ghi resolved digest trong build provenance, không chỉ default Dockerfile.

### 24.2. Bảng học viên điền

| Component | Base/reference | Feed cần theo dõi | Evidence còn thiếu |
|---|---|---|---|
| Builder OS | Go builder digest | OS vendor security tracker | OS release, installed source packages |
| Go compiler | Go version | Go security releases | Toolchain version/module SBOM |
| Final runtime | runtime base digest | Publisher + distro vendor feeds | Exact osId, release, package builds |
| Static app binary | copied from builder | Go/upstream/modules | Source/CI provenance and binary SBOM |
| Sidecar/agent | Không trong Dockerfile | Sidecar publisher/advisories | Deployed Pod/task image inventory |

**PASS:** không chỉ xem `FROM` cuối; nêu được UNKNOWN và các nguồn cần lấy.

## 25. Thực hành B — Đọc Docker image metadata *chỉ đọc* trên máy lab

**Mục tiêu:** hiểu limits của Docker local cache; không pull/run image nghi nhiễm, không truy cập Docker daemon production.

```bash
# CHỈ trên máy Docker lab được phép.
docker context show
docker image ls --digests

# Chọn ref đã có trong cache lab; không dùng image ngẫu nhiên.
docker image inspect <approved-local-image-reference> \
  --format '{{json .RepoDigests}}'

docker image inspect <approved-local-image-reference> \
  --format '{{.Id}}'

docker image inspect <approved-local-image-reference> \
  --format '{{json .Config.Labels}}'
```

| Field | Điều biết được | Không thể suy |
|---|---|---|
| `RepoTags` | Tags đang gắn local | Tag đã trỏ đâu trong registry tuần trước |
| `RepoDigests` | Digest refs Docker engine lưu | Mọi manifests đã được ký |
| `Id` | Image local identity, thường liên quan config digest | OCI index digest |
| `Config.Labels` | Metadata do build/publisher khai | Publisher đáng tin không cần verify |
| `Created` | Image metadata timestamp | Ngày vendor phát CVE fix |
| `RootFS.Layers` | Layer diffIDs theo engine/model | Package versions và fixed state |

Docker socket có quyền nhạy cảm; chỉ dùng daemon lab được ủy quyền. `docker image inspect` không phải scanner/SBOM đầy đủ. **PASS:** lưu raw values, ghi digest type unknown khi chưa biết và biết cần vendor advisory + package SBOM + actual runtime imageID.

## 26. Thực hành C — Ghép vendor advisory với SBOM bằng dữ liệu offline

**Mục tiêu:** dùng `jq` để tìm candidate findings theo **distro/release/ecosystem/package**, không dùng so sánh chuỗi version. Học viên lưu hai JSON dưới đây trong thư mục lab riêng; không truy cloud.

### 26.1. File `advisories.json`

```json
[
  {
    "advisoryId":"LAB-ADV-001",
    "osId":"distro-x",
    "osRelease":"stable-y",
    "ecosystem":"deb",
    "package":"libdemo",
    "cve":"CVE-20XX-01001",
    "status":"affected",
    "affectedInstalledVersion":"2.1.0-vendor1",
    "fixedVersion":"2.1.0-vendor2"
  },
  {
    "advisoryId":"LAB-ADV-002",
    "osId":"distro-z",
    "osRelease":"branch-3",
    "ecosystem":"apk",
    "package":"libdemo",
    "cve":"CVE-20XX-01001",
    "status":"affected",
    "affectedInstalledVersion":"2.1.0-r0",
    "fixedVersion":"2.1.0-r2"
  },
  {
    "advisoryId":"LAB-ADV-003",
    "osId":"distro-x",
    "osRelease":"stable-y",
    "ecosystem":"deb",
    "package":"libother",
    "cve":"CVE-20XX-01002",
    "status":"under_investigation",
    "affectedInstalledVersion":"UNKNOWN",
    "fixedVersion":"UNKNOWN"
  }
]
```

### 26.2. File `images.json`

```json
[
  {
    "image":"team/api@sha256:SYMBOLIC-A",
    "osId":"distro-x",
    "osRelease":"stable-y",
    "packages":[
      {"ecosystem":"deb","name":"libdemo","version":"2.1.0-vendor1"},
      {"ecosystem":"deb","name":"libother","version":"1.0"}
    ]
  },
  {
    "image":"team/worker@sha256:SYMBOLIC-B",
    "osId":"distro-x",
    "osRelease":"stable-y",
    "packages":[
      {"ecosystem":"deb","name":"libdemo","version":"2.1.0-vendor2"}
    ]
  },
  {
    "image":"team/edge@sha256:SYMBOLIC-C",
    "osId":"distro-z",
    "osRelease":"branch-3",
    "packages":[
      {"ecosystem":"apk","name":"libdemo","version":"2.1.0-r0"}
    ]
  }
]
```

`CVE-20XX-...` và `sha256:SYMBOLIC-...` là **ký hiệu giả, không phải IDs hợp lệ để truy registry/advisory thật**.

### 26.3. Join candidate advisories

```bash
# Trên máy lab có jq, chỉ đọc hai JSON giả.
jq -n \
  --slurpfile adv advisories.json \
  --slurpfile imgs images.json '
  $imgs[0][] as $img
  | $img.packages[] as $pkg
  | $adv[0][]
  | select(
      .osId == $img.osId
      and .osRelease == $img.osRelease
      and .ecosystem == $pkg.ecosystem
      and .package == $pkg.name
    )
  | {
      image: $img.image,
      advisory: .advisoryId,
      installedVersion: $pkg.version,
      vendorStatus: .status,
      affectedExampleVersion: .affectedInstalledVersion,
      vendorFixedVersion: .fixedVersion,
      versionComparison: "NOT_PERFORMED"
    }
'
```

**Kỳ vọng:**

| Image | Advisory | Installed | Tình trạng |
|---|---|---|---|
| SYMBOLIC-A | LAB-ADV-001 | vendor1 | Candidate affected |
| SYMBOLIC-A | LAB-ADV-003 | 1.0 | UNKNOWN, vendor đang điều tra |
| SYMBOLIC-B | LAB-ADV-001 | vendor2 | Candidate vendor-fixed, chưa verify package status thật |
| SYMBOLIC-C | LAB-ADV-002 | r0 | Candidate affected |

Lệnh trên **không** so version/fixed ranges; production phải dùng comparator của Debian/RPM/APK và official vendor metadata. Kết quả candidate khác verified affected/fixed.

### 26.4. Negative tests

- Đổi osRelease của A → không còn match theo branch cũ.
- Đổi ecosystem từ deb sang apk cùng package name → không match.
- Đổi distro của A thành Z → không được dùng vendor X.
- Thay version thành `2.1.0-vendor10` → không so lexicographically với `vendor2`.
- Cố tình thiếu package trong SBOM → output trống **không chứng minh** fix.
- Thêm scanner DB timestamp khác → report phải ghi nguồn và staleness.

**PASS:** join đúng distro/release/ecosystem, giữ candidate status và không báo patched khi chưa có package-version/fix evidence.

## 27. Thực hành D — So sánh package version/backport đúng công cụ

**Mục tiêu:** hiểu distro-specific version ordering. Thực hiện chỉ trên máy lab có tool thích hợp; không chạy `apt upgrade`/`dnf update` ở production.

### 27.1. Debian/Ubuntu (chỉ chuỗi giả)

```bash
if dpkg --compare-versions '2.1.0-1+vendorfix2' ge '2.1.0-1+vendorfix1'; then
  printf 'VERSION_ORDER_OK\n'
fi

if dpkg --compare-versions '1.10-1' gt '1.9-1'; then
  printf 'SEMANTIC_VERSION_ORDER_OK\n'
fi
```

Kỳ vọng hai dòng OK theo Debian version semantics. **Version ordering chỉ là một phép kiểm**, không tự chứng minh package thuộc đúng repository/advisory hoặc build đã chứa backport.

### 27.2. Ecosystems khác

RPM dùng NEVRA/epoch/version/release và so theo rpmvercmp; Alpine APK có package version/revision rules riêng. Đừng dùng `dpkg --compare-versions` để đánh giá RPM/APK, đừng so version bằng JS/string lexicographic. Image không có package manager có thể cần SBOM/build metadata.

```text
CVE/advisory: ...
OS ID/release/channel: ...
Installed source/binary package and full build: ...
Vendor fixed build and source: ...
Comparator/tool and version: ...
Result: AFFECTED/FIXED/NOT_AFFECTED/UNKNOWN
Confidence and missing evidence: ...
```

**PASS:** biết comparator phụ thuộc ecosystem và đối chiếu version ordering với official advisory status, không chỉ kết luận từ số version.

## 28. Thực hành E — Kiểm imageID của mọi container trong Kubernetes (chỉ đọc)

**Mục tiêu:** xác định image app, init/sidecar và ephemeral containers **thực sự đang chạy**, trước và sau bản vá base. Lab không tạo/xóa Pod hay truy host socket.

**Điều kiện:** `kubectl`, `jq`, quyền `get/list pods` trên namespace lab được ủy quyền. Nếu RBAC từ chối, dùng lab offline; không xin cluster-admin.

### 28.1. Preflight

```bash
kubectl config current-context
ns="patch-lab"
kubectl -n "$ns" get pods \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase'
```

### 28.2. Container status của mọi loại container

```bash
ns="patch-lab"

kubectl -n "$ns" get pods -o json |
jq -r '
  .items[] as $p
  | (
      (($p.status.containerStatuses // [])
        | map(. + {"_kind":"regular"}))
      + (($p.status.initContainerStatuses // [])
        | map(. + {"_kind":"init"}))
      + (($p.status.ephemeralContainerStatuses // [])
        | map(. + {"_kind":"ephemeral"}))
    )[]
  | [
      $p.metadata.namespace,
      $p.metadata.name,
      $p.metadata.uid,
      ($p.spec.nodeName // "UNSCHEDULED"),
      ._kind,
      .name,
      (.containerID // "UNKNOWN_CONTAINER_ID"),
      (.image // "UNKNOWN_IMAGE"),
      (.imageID // "UNKNOWN_IMAGE_ID"),
      (.restartCount | tostring)
    ] | @tsv
'
```

`imageID` không bắt buộc có cùng format với OCI index digest của CI. Nó có thể là per-platform manifest/config ID hoặc runtime-specific form. Container restart đổi container ID, Pod UID có thể giữ. Nếu Pending/chưa pull image, ghi UNKNOWN; không lấy image trong PodSpec làm runtime proof.

### 28.3. Declared images trong PodSpec

```bash
kubectl -n "$ns" get pods -o json |
jq -r '
  .items[] as $p
  | (
      (($p.spec.containers // []) | map(. + {"_kind":"regular"}))
      + (($p.spec.initContainers // []) | map(. + {"_kind":"init"}))
      + (($p.spec.ephemeralContainers // []) | map(. + {"_kind":"ephemeral"}))
    )[]
  | [$p.metadata.name, $p.metadata.uid, ._kind, .name, .image] | @tsv
'
```

Ghép hai bảng **theo cluster/Pod UID/container name/kind và timestamp**. Không in env/Secret values. Kết quả live chỉ nói tình trạng hiện tại; historical jobs/revisions cần snapshot/CRI/CI records.

### 28.4. Tiêu chí PASS

| Kiểm tra | PASS khi |
|---|---|
| Pod identity | Có UID, không chỉ Pod name |
| Per-container image | Lưu raw imageID của đúng app/init/sidecar/debug |
| Runtime digest mapping | Đối chiếu OCI index/manifest và node architecture có chứng cứ |
| Rollout fixed | Không còn affected imageID trong active scope được kiểm |
| Historical Jobs | Có historical snapshot hoặc FORENSIC_GAP rõ |
| Safety | Chỉ get/list, không exec/delete/rollout restart |

## 29. Thực hành F — Kiểm templates Deployment/Job/CronJob

**Mục tiêu:** phát hiện image cũ vẫn được khai báo trong **future workloads** dù current Pods đã thay.

### 29.1. Trích image refs từ controller templates

```bash
ns="patch-lab"

kubectl -n "$ns" get \
  deployments,statefulsets,daemonsets,jobs,cronjobs \
  -o json |
jq -r '
  .items[] as $o
  | (
      if $o.kind == "CronJob"
      then $o.spec.jobTemplate.spec.template.spec
      else $o.spec.template.spec
      end
    ) as $s
  | (
      (($s.containers // []) | map(. + {"_kind":"regular"}))
      + (($s.initContainers // []) | map(. + {"_kind":"init"}))
    )[]
  | [
      $o.kind,
      $o.metadata.name,
      $o.metadata.uid,
      ._kind,
      .name,
      .image
    ] | @tsv
'
```

Truy vấn chỉ bao phủ các workload kinds được nêu; custom operators/CRDs có đường PodSpec riêng. Ephemeral debug containers không nằm trong controller template. Namespace RBAC có thể không cho list mọi kinds, ghi UNKNOWN thay vì nâng quyền.

### 29.2. Ghi ownerRefs theo UID

```bash
kubectl -n "$ns" get pods -o json |
jq -r '
  .items[] as $p
  | ($p.metadata.ownerReferences // [])[]
  | select(.controller == true)
  | [
      $p.metadata.name,
      $p.metadata.uid,
      .kind,
      .name,
      .uid
    ] | @tsv
'
```

Pod thuộc Deployment thường → ReplicaSet → Deployment; thuộc CronJob thường → Job → CronJob. So `ownerReferences.uid`, không chỉ name. Một controller bị xóa rồi tạo mới cùng tên có UID khác.

### 29.3. Template so với running workloads

| Nguồn | Cho biết | Không thay |
|---|---|---|
| Deployment/CronJob template | Image dự định dùng cho Pod mới | Image đã chạy trong lịch sử |
| ReplicaSet/Pod status | ImageID các instances đang tồn tại | Toàn bộ lịch sử đã GC |
| CronJob template | Future Job images | Completed Job effects |
| Helm/GitOps release | Desired state và review | Runtime imageID/traffic |
| Managed task/revision API | Provider deployments/revisions | K8s ownerReferences (nếu dịch vụ không có API đó) |

**PASS:** không đánh dấu production patched khi Pod hiện tại sạch nhưng CronJob template hoặc old revisions vẫn tham chiếu digest lỗi.

## 30. Thực hành G — OCI index và patch coverage theo architecture (offline)

**Mục tiêu:** thấy một image index có nhiều platform manifest descriptors mà không truy registry.

### 30.1. File `oci-index-lab.json`

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:SYMBOLIC-AMD64",
      "size": 1000,
      "platform": {"os": "linux", "architecture": "amd64"}
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:SYMBOLIC-ARM64",
      "size": 1100,
      "platform": {"os": "linux", "architecture": "arm64"}
    }
  ]
}
```

`sha256:SYMBOLIC-...` là **nhãn giả không hợp lệ theo digest format**, không thể dùng làm evidence cryptographic.

### 30.2. Phân loại platform bằng jq

```bash
jq -r '
  .manifests[]
  | [
      (.platform.os // "UNKNOWN"),
      (.platform.architecture // "UNKNOWN"),
      (.platform.variant // "-"),
      .mediaType,
      .digest
    ] | @tsv
' oci-index-lab.json

jq -r '
  .manifests[]
  | select(.platform.os == "linux"
           and .platform.architecture == "arm64")
  | .digest
' oci-index-lab.json
```

Kỳ vọng lệnh thứ hai in `sha256:SYMBOLIC-ARM64`.

### 30.3. Bài tập

Giả sử distro fix cho linux/amd64 nhưng arm64 `under investigation`:

- **amd64:** candidate fixed, vẫn cần package build/runtime imageID evidence.
- **arm64:** UNKNOWN, không đóng finding toàn fleet.
- **Job chưa chạy:** CI-approved index nhưng runtime chưa verify.
- **Old Pod:** nếu imageID thuộc affected manifest thì vẫn vulnerable.
- **Signed index:** chữ ký không biến unpatched package thành fixed.

Verification thật cần OCI index/manifest bytes và digest/hash, mediaType, signer subject và mapping imageID/CRI; không coi ví dụ JSON là cryptographic proof.

## 31. Thực hành H — Kiểm gate CI và điều kiện đóng finding (offline)

**Mục tiêu:** chứng minh “scanner PASS” và “base fixed” vẫn chưa đủ nếu Pods/Jobs còn image cũ. Không kết nối CI/cloud thật.

### 31.1. File `release-evidence.json` (dữ liệu giả lập)

```json
{
  "service": "invoice-api",
  "advisoryStatus": "fixed",
  "vendorPackageEvidence": true,
  "baseDigestVerified": true,
  "sbomAndScannerPass": true,
  "signerAndProvenancePass": true,
  "compatibilityTestsPass": true,
  "canaryCompleted": true,
  "allAffectedRuntimeImageIdsVerified": false,
  "oldTrafficAndJobsChecked": false,
  "exceptionApproved": false
}
```

### 31.2. Kiểm các gate bằng jq

```bash
jq '
  . as $r
  | {
      artifactGate: (
        $r.vendorPackageEvidence
        and $r.baseDigestVerified
        and $r.sbomAndScannerPass
        and $r.signerAndProvenancePass
        and $r.compatibilityTestsPass
      ),
      productionClosureGate: (
        $r.vendorPackageEvidence
        and $r.baseDigestVerified
        and $r.sbomAndScannerPass
        and $r.signerAndProvenancePass
        and $r.compatibilityTestsPass
        and $r.canaryCompleted
        and $r.allAffectedRuntimeImageIdsVerified
        and $r.oldTrafficAndJobsChecked
      )
    }
' release-evidence.json
```

**Kỳ vọng:** `artifactGate=true`, `productionClosureGate=false`. Đổi `allAffectedRuntimeImageIdsVerified` sang true nhưng `oldTrafficAndJobsChecked=false` → production closure vẫn false. Một exception approved không làm bản vá xuất hiện; exception thuộc **nhánh risk acceptance riêng**.

### 31.3. Negative tests

| Giả lập thay đổi | Kết quả hợp lệ |
|---|---|
| `sbomAndScannerPass=false` | Artifact gate FAIL |
| `signerAndProvenancePass=false` | Artifact gate FAIL |
| `canaryCompleted=false` | Production closure FAIL |
| `allAffectedRuntimeImageIdsVerified=false` | Production closure FAIL |
| `oldTrafficAndJobsChecked=false` | Production closure FAIL |
| `exceptionApproved=true` | Không được gọi “PATCHED” nếu chưa đủ runtime proof |

**PASS:** giải thích được khác nhau giữa artifact verified, rollout verified và risk exception.

## 32. Thực hành I — Controlled rebuild trên Docker lab (tùy chọn)

**Mục tiêu:** biết từ updated base tạo **final image digest mới** và ghi bằng chứng trước khi deploy. Có **hai chế độ**.

### 32.1. Chế độ offline mặc định

Xét các facts giả lập:

```text
Base B1: sha256:OLD (vendor reports affected)
Base B2: sha256:NEW (fixed package verified for branch)
App A1: built from B1; active Pod imageID matches A1
App A2: candidate rebuild from B2, CI scan/sign PASS
Deployment desired: A2; active Pod still A1
```

Hãy trả lời:

1. B2 có thuộc đúng distro release/fixed package build và được publisher duyệt không?
2. CI provenance của A2 có ghi **resolved base digest B2** không?
3. SBOM của A2 có OS/runtime components và scan DB mới không?
4. Chữ ký/attestation subject có đúng artifact A2 không?
5. Smoke/integration/ABI/TLS/DB tests có PASS không?
6. Rollout/canary có rollback plan và owner không?
7. Runtime đã chuyển hết A1 chưa? **Nếu chưa thì production chưa patched.**

### 32.2. Chế độ local build tùy chọn

Trên Docker lab cô lập với Dockerfile/source/approved base digest **đã được cung cấp**, có thể sử dụng command tổng quát:

```bash
# CHỈ ở máy lab được phép. Có thể tải base và chạy build steps.
# Dockerfile.patch-lab phải tồn tại với digest THẬT đã verified.
docker build \
  --file Dockerfile.patch-lab \
  --pull \
  --tag patch-lab:review \
  .

# Đọc identity của image vừa build ở local lab.
docker image inspect patch-lab:review \
  --format '{{.Id}}'
```

`docker build --pull` **không chỉ đọc**: nó có thể truy registry, tải base, chạy lệnh trong build và ghi Docker local cache. Chỉ dùng với source/base đáng tin và network/budget/lab đã được duyệt; nếu không có, làm offline. Không chạy `docker run` với image nghi nhiễm và không push tag vào production.

### 32.3. Sau rebuild cần test gì?

- **Artifact:** SBOM/package fixed build, scanner vendor-aware, signer/subject/build provenance.
- **Function:** API status, DB migrations/driver, CA certificates, TLS/crypto, file permissions, startup.
- **Security negative:** không yêu cầu privileged/hostPath/runtime socket, IAM/egress vẫn ít quyền, secrets không xuất hiện trong logs.
- **Performance:** cold start, memory/CPU, concurrency và network/storage integration.
- **Deployment:** Helm/manifest/task/revision pin digest mới; rollback không phục hồi digest có CVE trái policy.
- **Runtime:** đúng per-container imageIDs trên mọi architectures, old traffic/Jobs checked.

**PASS:** hiểu rebuild tạo app artifact mới; update base tag hoặc `apt-get upgrade` bên trong container đang chạy **không** tương đương phát hành bản vá.

## 33. Thực hành J — Dựng bảng thời gian phản ứng khi advisory cập nhật

**Mục tiêu:** nối advisory publish/update, base rebuild, app rebuild và runtime rollout để biết remediation lag. Chỉ dùng dữ liệu giả, không truy registry.

### 33.1. Một timeline minh họa

```text
2026-12-14T07:00Z  Vendor publishes notice N1: package P affected, no fix
2026-12-14T09:00Z  Security fetches notice N1, opens ticket T1
2026-12-14T10:00Z  Vendor updates N1: fixed build P2 for distro-x/stable-y
2026-12-14T11:00Z  Base image team builds B2 using P2, verifies SBOM
2026-12-14T12:00Z  App team rebuilds A2 from B2, signs artifact
2026-12-14T13:00Z  Staging/canary A2 PASS
2026-12-14T14:00Z  Production rollout starts
2026-12-14T15:00Z  Remaining old Pod A1 still Running (FAIL)
2026-12-14T16:00Z  Last old Pod removed; imageID readback PASS
```

### 33.2. Bảng kết luận

| Mốc | Việc đã hoàn tất | Không được tuyên bố |
|---|---|---|
| 07:00 | Biết affected/no fix | Fixed |
| 10:00 | Vendor fixed build published | Base/app images đã vá |
| 11:00 | Base B2 chứa P2 theo evidence | App A1 tự cập nhật |
| 12:00 | App A2 artifact tạo/ký | Production đã chạy A2 |
| 13:00 | Canary function PASS | Rollout fleet-wide complete |
| 15:00 | Một phần production vẫn A1 | Patch complete |
| 16:00 | Runtime readback all scoped instances PASS | Mọi component khác không có CVE nào |

Mỗi mốc có `eventTimeUtc` và `evidenceRef` riêng khi dùng trong production. Lưu cả thời điểm advisory **published** lẫn **modified** vì fixed build có thể ra sau công bố CVE.

### 33.3. Negative test về historical state

Giả sử một CronJob đã hoàn thành lúc 08:00 bằng A1 và Pod bị dọn. Dù active Pods lúc 16:00 đã sạch, lịch sử CVE exposure có thể tồn tại và data impact cần đánh giá, nhất là nếu exploited-in-wild. Runtime patch closure và incident impact closure là **hai quyết định khác nhau**.

**PASS:** tính được các khoảng phát hiện → vendor fix → base rebuild → app rebuild → rollout complete, không rút ngắn về một timestamp “updated”.

## 34. Thực hành K — Rà soát ngoại lệ và vendor status changes

**Mục tiêu:** xác định một ngoại lệ có cần được mở lại khi feed thay đổi, không chạy thao tác trên cluster.

### 34.1. Ca giả lập

```text
Exception ID: EX-007
Image digest: APP-A1
Vendor status at approval: affected, no fix
Workload: internal parser; network egress restricted
Expiry: 2027-01-15
New event: vendor fixed package released
New event: parser is exposed to untrusted external payload
Current scanner database: updated
Current workload imageID: APP-A1
```

### 34.2. Câu hỏi bắt buộc

- Ngoại lệ có còn hợp lệ khi đã có fixed package? **Phải re-evaluate**, không tự kéo dài.
- Runtime exposure có thay đổi? **Có**, untrusted input làm tăng rủi ro.
- Image A1 đã được vá? **Chưa**, digest không đổi và hiện vẫn chạy.
- Có cần tắt toàn bộ service? Quyết định bởi incident/risk owner theo severity, availability, compensating controls, không tự hành động.
- Bước tiếp theo? Xác minh vendor fix, rebuild từ base patched, scan/sign, compatibility tests, canary và runtime readback.
- Nếu không rebuild được ngay? Bổ sung mitigations/test, risk owner quyết định expiry và emergency deadline.

**PASS:** hồ sơ ngoại lệ có exact digest, distro/release, advisory ID, expiry, trigger to reopen, evidence và owner. Không dùng “approved exception” làm chứng cứ artifact fixed.

## 35. Runbook vận hành: nhận advisory → xử lý → xác minh đã khắc phục

### 35.1. Khi nhận một vendor security notice

```mermaid
flowchart TD
  A["Vendor advisory or scan alert"] --> B["Authenticate source, release and affected package"]
  B --> C["Join SBOM → base/app digest → deployed workload"]
  C --> D{"Fix available and compatible?"}
  D -- "Yes" --> E["Build new base/app digest with trusted CI"]
  D -- "No/unknown" --> F["Contain/mitigate, risk owner, exception expiry"]
  E --> G["Verify package build, SBOM, scan, provenance, signer"]
  G --> H["Test compatibility, rollout canary"]
  H --> I["Readback all container imageIDs and old traffic/jobs"]
  I --> J{"All affected scope verified?"}
  J -- "No" --> K["PARTIAL/UNKNOWN, continue remediation"]
  J -- "Yes" --> L["Document closure and monitoring"]
  F --> K
```

### 35.2. Bước 1 — Verify nguồn và phân loại

1. Lấy official vendor advisory URL/source và ID, published/modified timestamp; đảm bảo đúng product/OS release.
2. Xác định CVE, source/binary packages, fixed build, architecture và support channel.
3. Ghi current risk evidence: KEV/EPSS/vendor exploit status, scanner DB timestamp và detection confidence.
4. Check feed changes/superseded/withdrawn, tránh tin một ảnh chụp advisory chưa đầy đủ.
5. Nếu vendor `not affected`/backport fixed, thu justification và exact package build.
6. Nếu vendor EOL/no fix/under investigation, chưa được gọi PATCHED; chuyển sang mitigation/risk lane.

### 35.3. Bước 2 — Phân tích phạm vi

7. SBOM/base inventory liệt kê các app images được build từ affected base digest.
8. App images có static/copy/link dependencies không được nhận diện bởi package manager không?
9. Có init/sidecar/ephemeral images, batch/Job/CronJob và Helm/GitOps references liên quan không?
10. Resolve OCI index/platform manifest; không coi một manifest đã vá đại diện mọi architectures.
11. Từ active Pod/task/revision imageIDs xác định workload **thực** đang dùng affected artifact.
12. Từ ownerReferences/controller UID hoặc managed-service ID map sang service catalog và on-call.
13. Rà historical workloads trong vulnerability window nếu CVE có exploit evidence hoặc data impact.
14. Nếu thiếu metadata/SBOM, ghi UNKNOWN và ưu tiên bổ sung; không bỏ qua service không xác định.

### 35.4. Bước 3 — Xử lý khẩn và lập kế hoạch bản vá

15. Triage theo reachability, privileges/IAM/secrets/data; high risk có thể cần incident commander.
16. Nếu cần, hạn chế ingress/egress, disable vulnerable feature, kiểm suspicious activity theo authorized runbook.
17. Chọn vendor fixed base/package hoặc supported replacement; xác minh image publisher/trust.
18. Lập kế hoạch compatibility, data/DB schema, rollback and canary, deployment window và change approval.
19. Nếu vendor no-fix, đặt scoped exception/mitigations/expiry và advisory follow-up.
20. Không chạy exploit hoặc patch in-place container để “chứng minh fix”.

### 35.5. Bước 4 — Trusted rebuild và kiểm artifact

21. Builder/source/materials/base digest phải được ghi trong provenance.
22. Rebuild clean CI tạo new final image digest; không reuse mutable tag làm release identity.
23. Generate/update SBOM, scan với DB mới và distro-aware matching (vendor backports).
24. Verify signature/provenance subject, signer identity, builder/source and policy.
25. Nếu scanner/vender conflict, ghi finding với vendor evidence/VEX đúng scope.
26. Phân loại OS package vs language dependency vs builder-only vulnerabilities.
27. Verify image index và every relevant platform manifest, không chỉ architecture CI runner.

### 35.6. Bước 5 — Triển khai, kiểm chứng và đóng

28. Canary workload và integration tests: startup, TLS, DB/CSI, network, secrets/IAM, metrics, latency.
29. Rollout approved digest có audit; theo dõi Deployment/StatefulSet/DaemonSet/Jobs/CronJobs và managed revisions/tasks.
30. Kiểm per-container runtime imageIDs, Pod UIDs, node/platform, old replicas, traffic split, background jobs.
31. Không “đóng” khi app image fixed nhưng sidecar/Job template còn vulnerable.
32. Kiểm configuration drift: imagePullPolicy, manifest pin, registry signer trust, runtime IAM/privileges.
33. SOC/IR đối chiếu exploitable incidents; không suy “đã vá” tương đương “không có data exfil”.
34. Lưu timeline, official advisory status, release/CI evidence, scanner/VEX exceptions và approval.
35. Reopen khi vendor sửa advisory, new exploit evidence, image variant/new architecture hoặc exception hết hạn.

### 35.7. Mẫu báo cáo ticket

```text
Finding ID: ...
Source: vendor advisory URL/ID + fetchedAt/lastModifiedAt
CVE(s): ...
Affected OS/release/channel/architecture: ...
Package(s) + installed full builds: ...
Vendor affected/fixed/not_affected status: ...
KEV/EPSS/vendor exploit evidence (source+date): ...
Base digest(s) affected: ...
Final artifact digest(s)/SBOM/provenance: ...
Clusters/Pods/tasks/revisions, container imageIDs: ...
Business/service owner and on-call: ...
Exposure/privileges/data context: ...
Mitigation or exception/expiry: ...
Approved new base digest and app digest: ...
CI scan/attestation/signer policy verdict: ...
Canary and compatibility tests: ...
Runtime readback incl. Jobs/sidecars/old revisions: ...
Open gaps/unknowns: ...
Decision: PATCHED_VERIFIED / MITIGATED / EXCEPTION / PARTIAL / UNKNOWN
Approved by / dateUTC / evidence refs: ...
```

Không có một cột duy nhất “CVE resolved=true” thay thế được toàn bộ evidence chain.

## 36. Checklist production về theo dõi base và vendor advisories

### 36.1. Nguồn tin và phân loại

- [ ] Mỗi base image có publisher, repository, owner, digest và OS ID/release/channel.
- [ ] Biết phạm vi hỗ trợ/EOL của từng distro/image variant và runtime language.
- [ ] Có official vendor feed/tracker cho Debian/Ubuntu/RHEL/Alpine/Amazon Linux hoặc ecosystem tương ứng.
- [ ] Có nguồn image publisher release notes và upstream runtime advisories riêng.
- [ ] Có nguồn GHSA/OSV/upstream cho dependencies cấp ứng dụng, không trộn với OS feed.
- [ ] KEV/EPSS/NVD dùng bổ trợ risk triage, không thay official fixed package truth.
- [ ] Có lịch sync/ETag/API checks, timestamp published/modified/fetched và feed freshness monitoring.
- [ ] Có parser owner/schema drift detection, không âm thầm mất advisories.
- [ ] Có bảo vệ provenance của nguồn feed và access least privilege.
- [ ] Advisory withdrawn/superseded/updated có lịch sử và policy re-evaluation.
- [ ] Mọi external advisory có CVE + vendor advisory ID/product/release/package match.
- [ ] EOL/unmaintained images sinh migration tickets dù chưa có CVE mới.

### 36.2. SBOM và artifact lineage

- [ ] Có SBOM OS + runtime/lang dependencies của final artifact theo coverage policy.
- [ ] Có inventory builder-only tools, copied/native/static dependencies theo threat model.
- [ ] Base image digest và final app digest được lưu trong verified CI provenance.
- [ ] Mọi regular/init/sidecar/ephemeral images và Jobs/task definitions được kiểm.
- [ ] Registry artifact pin immutable digest; tag mutation không được dùng làm historical identity.
- [ ] Có giải pháp mapping OCI index → platform manifests đúng architecture.
- [ ] ImageID raw được lưu nguyên theo CRI, có digestType confidence.
- [ ] Không coi image config digest là index digest.
- [ ] Signing/attestation subject và builder/source trust được verify.
- [ ] Package names/ecosystems/source-vs-binary mapping đúng vendor.
- [ ] Scanner DB/version/timestamp/coverage được ghi cùng finding.
- [ ] Findings/exception/VEX gắn exact artifact digest, không suppress theo wildcard repo.
- [ ] Vendor backport fixed version được verify theo package comparator đúng distro.
- [ ] “Package not found” có coverage/absence proof trước khi kết luận not_affected.

### 36.3. Risk triage và remediation

- [ ] Có risk policy cho exploited/KEV, public workloads, privileged/IAM/data-sensitive service.
- [ ] Severity, exploitability và confidence được phân biệt.
- [ ] Có owner/champion cho từng CVE/finding, escalation khi không ai nhận.
- [ ] Vendor no-fix/under-investigation/EOL có mitigation và risk decision owner.
- [ ] Exceptions có subject digest, distro/channel, justification, expiry, reopen triggers.
- [ ] New vendor fix/exploit evidence tự mở lại exception khi cần.
- [ ] Controlled base patch và app rebuild không sửa filesystem production in-place.
- [ ] Fixed package build được xác nhận trong new base/final image SBOM.
- [ ] Scanner status và vendor advisory status được reconcile khi mâu thuẫn.
- [ ] Artifact được build bằng trusted CI, ký và phát hành theo immutable digest.
- [ ] Có compatibility smoke/integration/tests, TLS/DB/CSI, performance và rollback review.
- [ ] Không giảm seccomp, privileged/hostPath, IAM hoặc registry protections chỉ để patch chạy.
- [ ] Cần emergency containment được IR/SRE duyệt và bảo toàn evidence theo risk.

### 36.4. Runtime verification

- [ ] Cả declared image và runtime imageID của đúng container đều có readback.
- [ ] Pod UID, full containerID, node/architecture và timestamp đủ để join.
- [ ] Deployment/ReplicaSet/StatefulSet/DaemonSet/Job/CronJob templates được rà.
- [ ] Pods đang chạy và **future Jobs** đều dùng approved references.
- [ ] Old ReplicaSets, jobs, canary/traffic/revisions/tasks không còn affected digest ngoài exception.
- [ ] Có historical snapshot khi Pod/Job đã xóa hoặc report FORENSIC_GAP.
- [ ] Serverless managed service dùng provider revisions/tasks/traffic APIs, không giả Kubernetes Pod API.
- [ ] Multiarch index/manifest membership và package fix state được verify theo platform.
- [ ] Không đóng patch vì update registry tag/Deployment template thành công mà imageID chưa đổi.
- [ ] Có runtime security monitoring để phát hiện abuse/exploitation trong vulnerability window.

### 36.5. Evidence, báo cáo và SLO

- [ ] Có lead time metrics vendor published→ingested→base rebuilt→app rebuilt→runtime verified.
- [ ] Có dashboard affected digest/service/fleet/owner và feed staleness.
- [ ] Có ticket/evidence refs cho advisory, scanner, SBOM, CI, signature và runtime snapshots.
- [ ] Log/snapshot không chứa Secret values, tokens hoặc dữ liệu người dùng thừa.
- [ ] Evidence giữ trong storage có ACL/retention/tamper-evidence phù hợp.
- [ ] Có phân biệt trạng thái VERIFIED_PATCHED/PARTIAL/UNKNOWN/NOT_AFFECTED/EXCEPTION.
- [ ] Incident impact assessment độc lập với việc deploy fix.
- [ ] Mọi UNKNOWN có owner/next action/deadline, không bị ẩn khỏi dashboard.
- [ ] Risk owner/IR/Security chấp thuận closure hoặc residual risk đúng phạm vi.
- [ ] Có kỳ đánh giá lại khi distro/vendor support window kết thúc hoặc upstream/security policy thay đổi.

## 37. Những hiểu lầm phổ biến khi theo dõi base image

**“Base image có tag mới nghĩa app container đã được vá.”** Sai. App image cũ không tự rebuild; Pods cũ không tự đổi imageID.

**“Pin digest nghĩa tự động nhận mọi security patch.”** Sai. Pin cố định content; phải chủ động phát hành digest mới.

**“SHA256 digest là bằng chứng image sạch CVE.”** Sai. Digest chỉ xác định bytes, không nói code an toàn hay đã ký.

**“Image có signature PASS thì không còn vulnerabilities.”** Sai. Signing/provenance và vulnerability status là các kiểm soát khác nhau.

**“Scanner không thấy CVE hôm qua nên hôm nay vẫn sạch.”** Sai. Vendor advisory/database có thể thay đổi sau scan.

**“NVD upstream fixed version mới hơn package distro nghĩa chắc chắn chưa vá.”** Sai. Distro có thể backport patch vào package revision cũ.

**“Mọi `openssl 1.x` trên mọi distribution có trạng thái CVE giống nhau.”** Sai. Cần exact distro release, source/binary package, build, advisory và feature context.

**“Vendor `not_affected` có nghĩa không cần giữ evidence.”** Sai. Cần giữ affected scope/justification/subject/version và theo dõi thay đổi.

**“VEX file nào ghi `not_affected` cũng đáng tin.”** Sai. Cần signature/publisher, subject digest và justification được chấp thuận.

**“Không có package database trong distroless nghĩa không có OS CVE.”** Sai. Component files/binaries có thể vẫn chứa code vulnerable.

**“Final image FROM scratch không dùng dependency nào.”** Sai. Binary/libraries copy vào image có dependencies và build provenance.

**“Vulnerability chỉ có ở builder thì luôn không quan trọng.”** Sai. Nó có thể làm CI/build artifact bị xâm nhập, dù không chạy trong final.

**“Builder đã vá nhưng app không cần rebuild.”** Không chắc. Nếu code/artifact sinh từ builder cũ ảnh hưởng, cần rebuild từ trusted inputs.

**“Một Pod chỉ có một image.”** Sai. App, init, restartable sidecar và ephemeral debug containers có identities riêng.

**“Một OCI index signed nghĩa mọi platform manifest đã fixed.”** Sai. Signing xác minh trust artifact, patch status có thể khác giữa amd64/arm64.

**“Chỉ kiểm image của node amd64 đã đủ cho arm64.”** Sai. Cần manifest/platform-specific package versions và scanner coverage.

**“ImageID trong Kubernetes status luôn là index digest.”** Sai. CRI có thể báo manifest/config/local ID theo implementation.

**“Một Container restart chắc đã lấy base tag mới.”** Sai. Container image application/reference/pull policy quyết định; base không được tự thay trong final app.

**“Đã `docker pull base:stable` là Kubernetes production patched.”** Sai. Phải rebuild final app image và rollout đúng release.

**“Chạy `apt upgrade` trong Pod đang chạy là bản vá bền.”** Sai. Container ephemeral, image registry và Pod replicas không được cập nhật đúng cách.

**“Chỉ có CVE từ distro mới quan trọng.”** Sai. Ngôn ngữ, app dependencies, CI builders và runtime tools có advisories riêng.

**“CVE trong một package chắc chắn đồng nghĩa exploit đã xảy ra.”** Sai. Cần reachability/observability/incident evidence.

**“CVSS Critical tự động nghĩa phải xóa mọi Pod.”** Sai. IR quyết định containment theo exploit evidence, data impact, continuity và evidence preservation.

**“CISA KEV là danh mục mọi lỗ hổng nguy hiểm.”** Sai. Nó cung cấp tập những CVEs known exploited, không bao phủ mọi rủi ro.

**“EPSS cao nghĩa workload đã bị khai thác.”** Sai. EPSS là mô hình dự đoán, không phải forensic observation.

**“Vendor chưa có fix nghĩa có thể tắt scanner để qua CI.”** Sai. Mitigation, exception và risk owner phải minh bạch.

**“Image EOL vẫn ổn nếu app chạy tốt.”** Sai. Thiếu security support là nguy cơ dài hạn và cần migration.

**“Một scanner suppression có thể dùng toàn cluster.”** Không nếu thiếu exact artifact scope, vendor status, risk approval và expiry.

**“Helm/GitOps đã cập nhật image nghĩa mọi Pod đã đổi.”** Sai. Old replicas, CronJobs, canary/managed revisions có thể còn.

**“Một Job đã hoàn thành không cần xem CVE.”** Sai. Job có thể đã ghi dữ liệu hoặc xử lý input trước khi biến mất.

**“Để nghiệm thu bản vá chỉ cần API trả 200.”** Sai. Functional test không chứng minh imageID/vulnerability status đúng.

**“Không có cảnh báo runtime nghĩa image đã sạch.”** Sai. Detection coverage và package remediation là những lớp khác nhau.

**“Base registry do cloud vendor quản thì cloud tự vá app image của khách.”** Không mặc định. Shared responsibility phụ thuộc dịch vụ; khách hàng thường phải rebuild/redeploy.

## 38. Câu hỏi tự kiểm tra và đáp án

1. **Tại sao cần theo dõi cả image publisher và distro vendor?**  
   Publisher tạo/cập nhật artifact và tag; distro xác nhận package CVE/fixed build cho release.
2. **Advisory ID như USN khác CVE ở gì?**  
   USN là vendor notice gắn products/packages/fixes; CVE nhận dạng vulnerability.
3. **DSA và DLA được dùng trong ecosystem nào?**  
   Debian security advisories và Debian LTS advisories theo phạm vi support.
4. **RHSA dùng để làm gì?**  
   Xác minh Red Hat security errata/fix theo RHEL/product/package stream.
5. **Alpine SecDB giúp đối chiếu gì?**  
   Package/advisory trạng thái theo Alpine release branch và version.
6. **ALAS tương ứng vendor nào?**  
   Amazon Linux, cần phân biệt release/generation.
7. **Vì sao không lấy NVD làm fixed-version truth duy nhất?**  
   Distro backports và release-specific package builds có thể khác upstream version.
8. **Backport patch nghĩa gì?**  
   Đưa security fix vào package version ổn định mà không nâng tới upstream major/minor mới.
9. **RPM NEVRA/epoch quan trọng vì sao?**  
   Thứ tự version/fixed build không thể so như chuỗi đơn giản.
10. **Khi nào ghi `under investigation`?**  
    Khi vendor chưa kết luận affected/fix; phải giữ UNKNOWN và follow-up.
11. **Vì sao base digest pin chưa đủ bảo đảm an toàn lâu dài?**  
    Digest bất biến không tự nhận security fixes mới.
12. **SBOM có hoàn toàn bao phủ static binaries không?**  
    Không mặc định; phụ thuộc công cụ/build metadata và file analysis.
13. **Provenance giúp tìm gì khi có CVE base image?**  
    Final image digests được build từ base digest nào, builder/source và materials.
14. **VEX `not_affected` có cần signer/evidence không?**  
    Có, cùng artifact subject và justification có scope.
15. **CVE ở builder-only tool có thể ảnh hưởng gì?**  
    Build integrity/supply chain, dù tool không nằm trong runtime image.
16. **Vì sao cần kiểm Python/Node/Go advisories ngoài distro?**  
    Language runtime và dependencies có nguồn CVE/fixes độc lập.
17. **Mục đích của OCI image index là gì?**  
    Liệt kê manifests cho nhiều platforms/architectures.
18. **Runtime imageID khác index digest có chứng minh compromise không?**  
    Không. Có thể là per-platform manifest/config; cần verify mapping.
19. **Một release index có amd64 fixed, arm64 unknown được đóng toàn fleet không?**  
    Không, giữ trạng thái PARTIAL/UNKNOWN.
20. **Tại sao `docker image inspect` chưa xác minh fixed package?**  
    Nó cung cấp image metadata, không phải full SBOM/advisory match.
21. **Vì sao không so package version bằng chuỗi?**  
    Debian/RPM/APK có semantic ordering, epoch/revision riêng.
22. **CISA KEV dùng trong ưu tiên vá như thế nào?**  
    Tín hiệu đã biết có khai thác, cần kiểm source/date/context.
23. **EPSS có phải bằng chứng workload đã bị khai thác?**  
    Không, là mô hình xác suất khai thác.
24. **Trước khi rebuild cần xác nhận những gì?**  
    Vendor fixed build/distro/branch, base publisher/digest, test scope, rollback và owner.
25. **Sau khi rebuild cần bằng chứng artifact nào?**  
    New digest, SBOM, scanner, provenance, signature/attestation, compatibility tests.
26. **Vì sao cần pin final app digest thay vì chỉ cập nhật base tag?**  
    Pods deploy final app image, base tag không tự sửa artifact đã build.
27. **Cách kiểm Pod thực đang dùng image nào?**  
    Đọc per-container status imageID cùng Pod UID/node/time; resolve digest type.
28. **CronJob template có ảnh hưởng tới patch closure không?**  
    Có; Job tương lai có thể dùng old digest dù Pods hiện tại sạch.
29. **Old canary/managed revision còn traffic có ý nghĩa gì?**  
    Workload vulnerable có thể vẫn reachable, patch chưa hoàn tất.
30. **Điểm khác giữa scanner PASS và production PATCHED?**  
    Artifact scanner là một gate; production cần rollout/runtime imageID/traffic verified.
31. **Nếu vendor chưa phát fix thì xử lý sao?**  
    Mitigate, track advisory, escalate, migration và risk exception hạn ngắn.
32. **EOL base có thể chấp nhận vô hạn vì app ổn định không?**  
    Không; cần support migration/risk acceptance có thời hạn.
33. **Ngoại lệ cần gắn những trường nào?**  
    Exact digest/service, distro/release, advisory, justification, owner, expiry, reopen triggers.
34. **Sự kiện gì phải mở lại ngoại lệ?**  
    Vendor fix, new KEV/exploit, config/exposure change, expiry, new artifact.
35. **Khi nào một finding được đóng?**  
    Khi vendor/package status và new artifact được verify, active/historical scope phù hợp đã readback, risk decision được phê duyệt.

## 39. Nguồn tham khảo chính thức và cách dùng

Các tài liệu dưới đây là **địa chỉ kiểm tra theo sản phẩm/phiên bản**, không cung cấp trạng thái mới nhất của bất kỳ CVE cụ thể nào trong bài. Khi làm production phải đọc notice chính thức hiện hành của vendor, không dựa vào version/status giả trong ví dụ.

### 39.1. Các bản phân phối Linux và image publisher

- [Debian Security](https://www.debian.org/security/) — Debian Security Advisories và công bố bảo mật.
- [Debian Security Tracker](https://security-tracker.debian.org/tracker/) — CVEs, Debian release/source package/fix tracking.
- [Ubuntu Security Notices](https://ubuntu.com/security/notices) — Ubuntu USNs và supported series.
- [Ubuntu CVE Tracker](https://ubuntu.com/security/cves) — Package/release/CVE status.
- [Red Hat Security Updates](https://access.redhat.com/security/security-updates/) — RHSA/errata và product support.
- [Red Hat CVE Database](https://access.redhat.com/security/cve/) — CVE và product-specific status.
- [Alpine SecDB](https://secdb.alpinelinux.org/) — Alpine branch security database.
- [Amazon Linux Security Center](https://alas.aws.amazon.com/) — ALAS notices theo Amazon Linux generations.
- [SUSE Security](https://www.suse.com/support/security/) — Product/security update resources.
- [Docker Official Images](https://github.com/docker-library/official-images) — Official Image definitions, variants, maintainers.
- [Google Distroless Project](https://github.com/GoogleContainerTools/distroless) — Minimal runtime images và build/release notes.
- [Chainguard Academy](https://edu.chainguard.dev/) — Wolfi/Chainguard image security and SBOM background; kiểm feed/product theo vendor support.

### 39.2. CVE/advisory, threat intelligence và SBOM/VEX

- [OSV](https://osv.dev/) — Package ecosystem vulnerability records.
- [GitHub Advisory Database](https://github.com/advisories) — GHSA và ecosystem findings.
- [NVD Vulnerabilities](https://nvd.nist.gov/vuln) — Vulnerability enrichment/CVSS context.
- [CISA Known Exploited Vulnerabilities](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) — Known-exploited CVEs.
- [FIRST EPSS](https://www.first.org/epss/) — Exploit Prediction Scoring System.
- [SPDX](https://spdx.dev/) — SBOM/package identity standards.
- [CycloneDX](https://cyclonedx.org/) — SBOM formats/component metadata.
- [OpenVEX](https://openvex.dev/) — VEX concepts and status model.
- [SLSA Framework](https://slsa.dev/) — Supply-chain assurance and provenance.
- [Sigstore](https://docs.sigstore.dev/) — Artifact signatures and attestation verification.

### 39.3. OCI, Docker, Kubernetes và vận hành

- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Image index, manifest, config/layer digests.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — Registry content-addressed APIs.
- [Docker Build Best Practices](https://docs.docker.com/build/building/best-practices/) — Controlled rebuild, image layering, base maintenance.
- [Docker Image Inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — Local image metadata.
- [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/) — Tags, digests, pull policy.
- [Kubernetes Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Container imageID/status and lifetimes.
- [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — ReplicaSet/rollout behavior.
- [Kubernetes CronJobs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/) — Future batch workload templates.
- [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Least-privilege inventory agents.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.
- [NIST SP 800-61](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — Incident response lifecycle.

**Cách đối chiếu nhanh:** distro package fix dùng official vendor advisory + exact package build; risk triage dùng KEV/EPSS/context; artifact identity dùng SBOM/provenance/OCI digest; production closure dùng workload imageID/revision readback. Không thay một nguồn bằng nguồn kia.

## 40. Bài tập tổng hợp và kết luận

### 40.1. Bài tập cuối

Chọn một dịch vụ giả lập có image từ Debian/Ubuntu/Alpine/RHEL/UBI/Amazon Linux hoặc base khác. Dùng dữ liệu trong bài hoặc một namespace lab được cấp quyền đọc, lập hồ sơ:

```text
Service/team/on-call: ...
Base image publisher/repo/reference/digest: ...
OS ID/release/support/channel: ...
Language runtime and dependencies: ...
Advisory source, ID, published/modified/fetched UTC: ...
CVE(s) and package source/binary names: ...
Installed package build and architecture: ...
Vendor affected/fixed/not affected justification: ...
Scanner DB/version and matching confidence: ...
SBOM/VEX/provenance evidence refs: ...
KEV/EPSS/exposure/privileges/data impact: ...
Affected final image digests and dependency graph: ...
Active/historical Pod/task/revision imageIDs: ...
Patch/mitigation/exception decision and owner: ...
Approved new base and app digest: ...
CI builder/source/signer/scan policy verdict: ...
Smoke/integration/security tests and canary: ...
Old Jobs/traffic/sidecars checked: ...
Post-deploy per-container imageID and platform readback: ...
Unknowns, expiry, next action and deadline: ...
Closure: PATCHED_VERIFIED / MITIGATED / EXCEPTION / PARTIAL / UNKNOWN
```

### 40.2. Tiêu chí đánh giá

1. **Nguồn đúng:** advisory thuộc đúng vendor, distribution release/branch/channel; biết published và modified.
2. **Version đúng:** không so upstream string khi vendor đã backport; biết dùng distro-specific comparator.
3. **Artifact đúng:** parent/base digest và final digest có nguồn provenance; SBOM có coverage.
4. **Kiến trúc đúng:** phân biệt index và manifests, không gán fix amd64 cho arm64 khi thiếu evidence.
5. **Rủi ro đúng:** severity/KEV/EPSS/exposure/privileges/data impact được xét riêng, không giả định exploit.
6. **Quy trình đúng:** new image được rebuild/test/scan/sign, không sửa container đang chạy hoặc chỉ retag.
7. **Runtime đúng:** có proof mọi active app/init/sidecar/Jobs/revisions đã nhận patched artifact trong phạm vi closure.
8. **Ngoại lệ đúng:** no-fix/EOL/unknown có risk owner, compensating controls, expiry và re-evaluation.
9. **An toàn:** không chạy image nghi nhiễm, không cấp root/cluster-admin, không thay registry/production trong lab.
10. **Evidence đúng:** bảo quản raw data có ACL/retention, không đưa secrets vào reports.

### 40.3. Kết luận cốt lõi

Bảo trì base image không chỉ là “kiểm tra tag mới” hoặc “quét CVE một lần”. Đó là **chu trình liên tục có thể kiểm toán**:

**Nhà cung cấp thông báo → hiểu product/package release và backport → đối chiếu SBOM/base lineage → đánh giá rủi ro thực → rebuild image đúng nguồn → scan/sign/test → triển khai canary → xác nhận imageID runtime của tất cả workloads liên quan → lưu evidence và tiếp tục theo dõi.**

**Ghi nhớ:** *Security advisory chỉ nói rằng nhà cung cấp đã xác định một tình trạng; base digest mới chỉ nói artifact đã được tạo; chỉ khi **final image và mọi container thực tế đã chạy bản được kiểm chứng** trong đúng phạm vi, bạn mới có thể tuyên bố đã khắc phục.* Với phần chưa chứng minh được, ghi **UNKNOWN/PARTIAL** kèm owner và next action — tuyệt đối không biến thiếu dữ liệu thành trạng thái PASS.
