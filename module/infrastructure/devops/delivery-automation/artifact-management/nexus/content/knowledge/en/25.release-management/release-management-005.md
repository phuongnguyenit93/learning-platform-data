# Kiểm tra nội dung, phụ thuộc và chính sách trước khi công bố

> **Chương:** Quản lý phát hành
> **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Phạm vi:** Thiết lập release readiness gate cho artifact trên Sonatype Nexus Repository: xác minh nội dung, dependency graph, version, checksum, SBOM, license/security policy, staging, promotion và bằng chứng phát hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:
1. Xác định release candidate gồm những component, asset và dependency nào.
2. Kiểm tra metadata, version, repository, checksum, signature và provenance trước khi công bố.
3. Đánh giá dependency graph, lockfile, transitive dependency, SNAPSHOT và nguồn upstream.
4. Áp dụng security, license, vulnerability và policy gates.
5. Tổ chức staging repository, build tagging, approval và promotion.
6. Phân biệt publish, stage, promote, release và rollback.
7. Bảo vệ tính bất biến của release và ngăn redeploy ngoài policy.
8. Tạo release manifest/evidence để truy nguyên từ source commit đến artifact digest.
9. Thiết kế quy trình reject, waiver, cleanup và recovery sau khi phát hiện lỗi.

**Nguyên tắc:** chỉ công bố đúng candidate đã được kiểm tra, có danh sách dependency và bằng chứng toàn vẹn rõ ràng. Một lần upload thành công lên Nexus không chứng minh artifact đủ điều kiện phát hành.

## 2. Release readiness là gì?

Release readiness là tập hợp điều kiện phải đạt trước khi artifact được đưa tới nhóm consumer rộng hơn hoặc production. Nexus quản lý artifact và luồng repository; CI/CD thực hiện build/test; hệ thống security/license analysis đánh giá rủi ro; release owner quyết định promotion theo policy.

### 2.1. Các lớp kiểm tra

| Lớp | Câu hỏi cần trả lời | Ví dụ evidence |
| --- | --- | --- |
| Identity | Artifact thuộc project/build nào? | Commit, tag, pipeline ID, build ID |
| Content | Đúng file, component, manifest và metadata? | Coordinate, asset list, package manifest |
| Version | Version có đúng release convention? | Maven GAV, npm semver, Docker tag/digest |
| Dependency | Dependency graph có được khóa và duyệt? | Lockfile, SBOM, dependency report |
| Integrity | Bytes có khớp checksum/signature? | SHA-256, signature verification |
| Provenance | Có thể truy nguyên cách build? | Build attestation, source, toolchain |
| Security | Có vulnerability/malware/policy violation? | SCA/IQ report, scan status |
| License | License có được phép phân phối/sử dụng? | License inventory và approval |
| Quality | Tests và quality gates đạt? | Unit/integration/test reports |
| Publication | Đã vào đúng repository và có readback? | Nexus component/asset reference |

Không dùng một kết quả scan thay thế tất cả lớp. Ví dụ SCA không chứng minh file publish giống file đã scan nếu pipeline build lại giữa hai bước; checksum không chứng minh license được phê duyệt.

### 2.2. Release candidate và release

- **Candidate:** output cụ thể từ một CI run, chưa được công bố rộng hoặc chưa có quyết định release.
- **Staging:** vùng hosted cô lập để tập hợp candidate và chạy validation/approval.
- **Promotion:** chuyển component/build đã được duyệt sang hosted repository hoặc stage tiếp theo.
- **Release:** version đã được chấp nhận và cung cấp cho consumer/production theo quy trình.
- **Rejected/dropped:** candidate không đạt tiêu chí hoặc bị hủy; cần ghi nguyên nhân và bằng chứng.

Đừng gọi snapshot hoặc build tạm là release chỉ vì nó nằm trong hosted repository.

## 3. Thiết kế repository cho release lifecycle

### 3.1. Tách nguồn tải dependency và nơi công bố

Ví dụ Maven:

```text
maven-public
  group: consumer endpoint gồm proxy + hosted phù hợp

maven-incoming
  hosted: CI upload candidate

maven-staging
  hosted: candidate đã tập hợp để kiểm tra

maven-releases
  hosted: artifact đã được phê duyệt

maven-snapshots
  hosted: snapshot phục vụ phát triển
```

Đây là mô hình minh họa; Nexus Staging/build promotion capability và cách đặt repository phụ thuộc edition/license, format và kiến trúc tổ chức.

### 3.2. Vai trò từng repository

| Repository | Ai ghi? | Ai đọc? | Mục đích |
| --- | --- | --- | --- |
| Proxy | Nexus fetch upstream | Developer/CI qua group hoặc trực tiếp theo policy | Cache dependency ngoài |
| Group | Thường không phải đích publish | Consumer được cấp quyền | Hợp nhất nguồn đọc |
| Incoming hosted | CI publisher | Release automation/reviewer | Nhận candidate chưa được chứng nhận |
| Staging hosted | Release automation có quyền | QA/security/release owner | Kiểm tra candidate trong phạm vi kiểm soát |
| Release hosted | Promotion/release identity | Consumer/deploy | Phân phối version đã duyệt |
| Snapshot hosted | CI snapshot publisher | Developer/test | Dependency chưa phải release bất biến |

Không để developer hoặc CI tùy ý publish thẳng vào release hosted nếu quy trình yêu cầu approval/promotion.

### 3.3. Group và promotion

Consumer có thể dùng group đọc dependency từ proxy và hosted repository. Group membership quyết định nguồn có thể được resolve; thay đổi member có thể ảnh hưởng version được chọn.

Promotion thường di chuyển/công bố component từ hosted này sang hosted khác theo staging workflow. Không nên mô phỏng promotion bằng cách tải file rồi upload thủ công nếu điều đó làm mất tag, metadata, checksum hoặc provenance.

### 3.4. Entitlement và format support

Nexus Repository Pro/Pro+ có Staging và Build Promotion theo entitlement/tài liệu Sonatype. Xác minh edition, license, version và repository format trước khi thiết kế workflow dựa trên staging endpoints. Không giả định Community Edition có cùng feature hoặc mọi format hỗ trợ các thao tác giống nhau.

## 4. Định nghĩa release policy trước khi build

Release policy cần được thống nhất trước khi pipeline chạy. Mỗi điều kiện phải có owner, nguồn dữ liệu, ngưỡng và cách xử lý khi fail.

| Policy area | Ví dụ điều kiện | Owner |
| --- | --- | --- |
| Branch/tag | Chỉ tag được bảo vệ mới được release | SCM/release owner |
| Version | Không dùng SNAPSHOT cho release | Build/release owner |
| Dependency | Không có dependency chưa khóa hoặc từ nguồn ngoài allowlist | Team lead/AppSec |
| Vulnerability | Không có critical/high chưa được chấp nhận | AppSec |
| License | Không có license cấm hoặc obligation chưa xử lý | Legal/compliance |
| Integrity | Checksum/signature hợp lệ | Release engineering |
| Test | Unit/integration/security tests đạt | Engineering/QA |
| Provenance | Có source commit, build ID, toolchain | CI/platform team |
| Repository | Candidate ở incoming/staging; target release đúng | Repository owner |
| Approval | Reviewer được ủy quyền approve | Release manager |

Policy cần nêu rõ kết quả nào là FAIL, WARN, WAIVER hoặc NOT APPLICABLE. Không diễn giải “scan không thấy finding” thành “đã scan đầy đủ” nếu scanner chưa xử lý được format/dependency.

## 5. Kiểm tra metadata và nội dung artifact

### 5.1. Xác nhận coordinate và asset

Với mỗi component, ghi các trường nhận diện phù hợp format:

| Format | Nhận diện | Nội dung cần kiểm tra |
| --- | --- | --- |
| Maven | groupId, artifactId, version, classifier, extension | POM, JAR/WAR, sources/javadoc, metadata |
| npm | scope/name, version, dist tag | package.json, tarball, integrity, dependency metadata |
| Docker | registry, namespace, image, tag, manifest digest | Manifest, config, layers, platform variants |
| PyPI | project name, version, wheel/sdist | METADATA, wheel tags, dependency declarations |
| NuGet | package ID, version | nuspec, package content, dependency groups |
| Raw | Repository/path, filename, release manifest | File inventory, checksum, owner, provenance |

Không chỉ kiểm tra component xuất hiện trong Browse UI. So sánh danh sách assets trong candidate với build manifest đã tạo ra.

### 5.2. Kiểm tra file ngoài dự kiến

Xác minh:

- Không có file debug/test/config nội bộ ngoài gói;
- Không có `.env`, private key, token, credential hoặc source map nhạy cảm;
- Không có dependency archive không được khai báo;
- Không có executable/script ngoài scope;
- Không có artifact cho sai architecture/platform;
- Không có metadata chứa repository URL nội bộ hoặc thông tin nhạy cảm không cần công bố;
- License/NOTICE/source offer được đóng gói đúng yêu cầu.

Quét secret trên candidate archive sau khi build và trước publish. Không chỉ quét source repository vì credential có thể bị nhúng ở bước packaging.

### 5.3. Kiểm tra metadata Maven

Đối với Maven:

- POM có đúng GAV và packaging;
- Parent/BOM versions đã khóa;
- Dependency scope và optional dependency đúng;
- Không publish SNAPSHOT hoặc version range vào release nếu policy cấm;
- Sources/javadoc/signature/checksum có theo release requirements;
- POM không trỏ tới repository không được phép;
- Classifier/platform artifacts khớp release manifest.

Chạy `mvn help:effective-pom` trong môi trường CI nếu cần review inherited configuration; không xem effective POM là bằng chứng duy nhất về dependency graph thực tế.

### 5.4. Kiểm tra npm metadata

Đối với npm:

- `name` và `version` đúng namespace/release;
- `dependencies`, `optionalDependencies`, `peerDependencies` phù hợp;
- Lockfile được cập nhật và commit;
- `dist.tarball` trỏ đúng registry/URL sau publish;
- `integrity` khớp tarball tải lại;
- Không đóng gói file phát triển hoặc secret;
- Dist-tag `latest` chỉ được cập nhật sau approval.

Đừng dùng `npm publish` để ghi đè version đã phát hành nếu registry/policy không cho phép. Tạo version mới khi có sửa đổi.

### 5.5. Kiểm tra Docker image

Đối với container image:

- Image tag có version rõ ràng;
- Lưu manifest digest bất biến;
- Base image được pin bằng digest theo policy;
- Không có secret trong layer/history;
- Scan OS packages và application dependencies;
- Kiểm tra SBOM theo platform của multi-arch manifest;
- Xác minh entrypoint, user non-root, ports và runtime configuration;
- Xác nhận image labels/source revision/build metadata.

Tag có thể bị di chuyển theo quyền registry; digest là định danh nội dung tốt hơn để deploy/release evidence.

## 6. Kiểm tra dependency và nguồn cung

### 6.1. Dependency graph

Đánh giá dependency trực tiếp và transitive:

1. Có lockfile hoặc dependency resolution snapshot phù hợp ecosystem?
2. Có version range mở rộng không kiểm soát?
3. Có dependency SNAPSHOT/dev/alpha/RC chưa được phép?
4. Có package từ registry ngoài allowlist?
5. Có package nội bộ trùng tên với public package?
6. Có dependency chưa được duy trì hoặc đã bị thu hồi?
7. Có binary/platform variant không đúng?
8. Có dependency/license thay đổi so với release trước?

Dependency graph cần gắn với chính artifact được phát hành. Kết quả từ branch khác hoặc build trước đó không đủ.

### 6.2. Lockfile và reproducibility

| Ecosystem | Evidence thường dùng | Kiểm tra |
| --- | --- | --- |
| Maven | Effective POM, dependency tree, versions/plugin config | Parent/BOM, ranges, snapshots, repository source |
| npm | package-lock.json/npm-shrinkwrap.json | Resolved version, integrity, registry URL |
| Gradle | Dependency lockfiles, verification metadata | Version locking, dependency verification, repository configuration |
| Python | requirements lock/constraints/lock format | Version/hash pinning, wheel/sdist, index source |
| Docker | Image digest và build metadata | Base image digest, platforms, manifest |

Không phải mọi hệ sinh thái đều dùng một lockfile chuẩn duy nhất. Xác định toolchain và cơ chế reproducibility được project áp dụng.

### 6.3. Kiểm soát nguồn

- Developer/CI resolve qua Nexus group/proxy được phê duyệt;
- Chặn direct public registry access nếu policy yêu cầu egress tập trung;
- Kiểm tra URL nguồn trong lockfile/metadata;
- Phát hiện dependency confusion và namespace collision;
- Tách package nội bộ/private khỏi namespace public có rủi ro;
- Lưu nguồn upstream và timestamp khi dependency lần đầu được lấy;
- Không tự động thay dependency bằng bản cùng tên từ registry khác.

### 6.4. Xác minh dependency mới

Khi dependency mới xuất hiện:

1. Tìm owner và mục đích sử dụng.
2. Kiểm tra project/source, maintainer, release history.
3. Đánh giá CVE, malware, typosquatting và namespace confusion.
4. Đánh giá license và obligations.
5. Kiểm tra integrity/signature/provenance nếu upstream cung cấp.
6. Ghi exception/approval nếu rủi ro được chấp nhận.

## 7. Security, vulnerability và license gates

### 7.1. SCA và vulnerability

Policy release nên phân biệt:

- Critical/high vulnerabilities theo severity và reachability nếu công cụ hỗ trợ;
- Exploitable/known exploited vulnerabilities;
- Component có malware hoặc integrity warning;
- Component end-of-life/unsupported;
- License bị cấm hoặc có obligation chưa đáp ứng;
- Component không có thông tin đầy đủ/không được scanner nhận diện.

Severity threshold phải theo risk model của tổ chức. Không copy ngưỡng từ project khác mà không xem context, exposure, exploitability và runtime use.

### 7.2. Lifecycle evaluation

Sonatype Lifecycle có thể đánh giá dependency/application ở CI stage và trả policy result. Khi tích hợp:

1. Xác định application ID và stage.
2. Gửi đúng project/build artifact hoặc dependency data theo integration hỗ trợ.
3. Kiểm tra policy result, violation, component và version.
4. Áp dụng quality gate theo policy đã duyệt.
5. Lưu report/evaluation ID cùng commit/build.
6. Xử lý waiver có scope, owner, rationale và expiry.

Lifecycle evaluation là policy gate cấp application. Nó khác Repository Firewall, vốn kiểm soát component đi qua proxy repository.

### 7.3. Repository Firewall

Repository Firewall có thể audit/quarantine component mới khi client tải qua proxy được bảo vệ. Kiểm tra trước release:

- Dependency có được lấy qua proxy đang được bảo vệ không;
- Component có bị quarantine hoặc đang chờ review không;
- Waiver có áp dụng đúng component/version/scope và còn hạn không;
- Không có đường vòng trực tiếp tới upstream;
- Các component cũ đã cache có được xử lý theo rollout policy không.

Firewall không thay thế scan candidate cuối cùng; candidate vẫn cần dependency/application evaluation phù hợp.

### 7.4. License compliance

License review cần ghi:

- License identifier/SPDX nếu có;
- Dependency trực tiếp và transitive liên quan;
- Copyleft/notice/source offer/attribution obligations;
- License exception được duyệt;
- Owner và evidence legal/compliance;
- Điều kiện phân phối binary/source.

Không kết luận chỉ dựa trên tên package hoặc SPDX field nếu scanner/source chưa xác nhận license.

### 7.5. Waiver và exception

Waiver cần:

- Component/version hoặc policy scope cụ thể;
- Risk rationale và impact;
- Người yêu cầu và approver có thẩm quyền;
- Biện pháp giảm thiểu;
- Expiry date và review owner;
- Evidence liên quan.

Không tạo waiver vô thời hạn chỉ để pipeline pass. Khi version/component thay đổi, kiểm tra waiver có còn hợp lệ không.

## 8. Integrity, signature, provenance và SBOM

### 8.1. Checksum

Checksum giúp xác định bytes:

```bash
sha256sum target/*.jar
sha256sum release-bundle.tar.gz
```

Trên Windows runner hoặc client khác, dùng công cụ hash tương ứng. Lưu digest trong release manifest độc lập với artifact repository.

Checksum tải cùng một repository endpoint không tự chứng minh nguồn publisher đáng tin nếu cả artifact và checksum có thể bị thay đổi bởi cùng credential.

### 8.2. Signature

Nếu tổ chức yêu cầu ký:

- Ký artifact hoặc release manifest bằng key trong signing service/HSM/secure runner;
- Không lưu private key trong repository source hoặc image;
- Xác minh certificate/key trust và revocation policy;
- Gắn signature với đúng digest/version;
- Giữ signature metadata cùng evidence sau promotion;
- Phân tách signer identity khỏi publisher nếu threat model yêu cầu.

Việc Nexus có lưu được signature file không tự chứng minh client consumer đã verify signature.

### 8.3. SBOM

SBOM mô tả component có trong artifact/release. Có thể dùng SPDX hoặc CycloneDX theo policy. SBOM phải gắn với:

- Artifact digest hoặc immutable release identity;
- Source commit/build ID;
- Toolchain và generation tool version;
- Dependency graph/version;
- Platform/architecture nếu artifact đa nền tảng.

Kiểm tra SBOM có đủ direct/transitive dependencies và có khớp package đã publish. Không đính SBOM của build khác hoặc chỉ dựa trên source manifest nếu build có dependency resolution động.

### 8.4. Provenance

Provenance giúp truy nguyên artifact được tạo từ source, builder và process nào. Một release record tốt có source URL/commit, protected tag, pipeline/job ID, builder identity, dependency snapshot, test/scan result, artifact digest, signer và approval.

Không nhầm CI log với cryptographic attestation. Nếu yêu cầu provenance có chữ ký, dùng chuẩn/tooling được tổ chức phê duyệt và verify signature/identity.

## 9. Version, immutability và redeploy policy

### 9.1. Deployment policy của hosted repository

Nexus hosted repository có deployment policy kiểm soát việc deploy lại component. Theo tài liệu Sonatype, các lựa chọn phổ biến gồm:

| Policy | Hành vi | Dùng khi |
| --- | --- | --- |
| Disable redeploy | Client chỉ deploy một lần cho component; deploy lại cùng coordinate bị từ chối; đây là default được tài liệu nêu | Release bất biến |
| Allow redeploy | Cho phép deploy lại và overwrite cùng component | Snapshot/dev hoặc workflow đặc biệt được kiểm soát |
| Read-only | Không cho deployment | Repository đã đóng băng/consumer-only |

### 9.2. Vì sao release nên immutable?

Giả sử `com.acme:payments-api:2.4.0` đã được test và deploy production. Nếu cùng GAV có thể bị overwrite bằng bytes khác, coordinate không còn nhận diện được artifact đã kiểm thử. Điều đó làm mất reproducibility và có thể phá incident investigation.

Với release:

- Dùng version mới khi có sửa đổi;
- Chặn redeploy nếu format/repository policy hỗ trợ;
- Dùng digest để nhận diện bytes;
- Hạn chế delete/edit trên release repository;
- Ghi audit khi có hành động đặc biệt;
- Promotion chỉ chuyển candidate đã qua gate.

Snapshot có thể cho phép redeploy theo nhu cầu phát triển; vẫn cần retention và naming policy để không phá build.

## 10. Staging và build promotion

### 10.1. Staging giải quyết vấn đề gì?

Staging cho phép tập hợp release candidate trong hosted repository cô lập, kiểm tra và sau đó promote hoặc drop. Tài liệu Sonatype mô tả các capability gồm:

- Tập hợp component/assets thành một logical build;
- Gắn tag cho component để nhận diện batch;
- Theo dõi build status qua các repository stages;
- Áp dụng rules cho build, ví dụ không cho SNAPSHOT dependency;
- Giới hạn khả năng hiển thị theo status;
- Promote/move component giữa các hosted repositories hoặc drop candidate không đạt.

Staging/build promotion là capability theo Nexus Repository entitlement; kiểm tra edition/license và supported format trước khi thiết kế.

### 10.2. Luồng staging điển hình

```mermaid
flowchart LR
    SRC[Source commit/tag] --> CI[CI build and test]
    CI --> IN[Incoming hosted]
    IN --> TAG[Tag components with build ID]
    TAG --> STAGE[Staging/UAT hosted]
    STAGE --> VALIDATE[QA, SCA, license, approval]
    VALIDATE -->|Pass| REL[Release hosted]
    VALIDATE -->|Fail| DROP[Drop candidate]
    REL --> CONSUME[Consumer group/deployment]
```

Build ID nên duy nhất, có thể liên hệ pipeline run và commit. Ví dụ `payments-api-build-1842`.

### 10.3. Build phase

1. CI checkout protected source commit/tag.
2. Resolve dependency qua approved Nexus group.
3. Build và chạy tests.
4. Tạo release manifest, checksum, SBOM và provenance nếu policy yêu cầu.
5. Publish tất cả components/assets vào incoming hosted.
6. Tag chúng bằng build ID hoặc metadata tương đương.
7. Đối chiếu số lượng/coordinates của candidate với manifest.

Không publish thiếu một asset bắt buộc rồi đánh dấu build complete.

### 10.4. Test và validation phase

1. Promote build từ incoming sang staging/UAT theo workflow Nexus được hỗ trợ.
2. QA chạy smoke/integration/acceptance tests.
3. Security kiểm tra Lifecycle/Firewall/SCA result.
4. License owner review exception/obligation.
5. Release manager xác minh manifest, digest, tag và approval.
6. Ghi quyết định pass/fail.

### 10.5. Release phase

Khi được phê duyệt:

1. Promote đúng build ID đã qua validation.
2. Xác nhận toàn bộ component đến release hosted.
3. Đọc lại bằng consumer identity từ endpoint dự kiến.
4. So checksum/digest với candidate manifest.
5. Công bố release notes/version/coordinates.
6. Lưu promotion record, approver và timestamp.

Nếu candidate fail, drop build theo workflow thay vì để một phần component xuất hiện như release chính thức.

### 10.6. Promotion không phải build lại

Artifact được promote phải là cùng artifact đã kiểm thử. Không chạy build lần hai trong release stage rồi upload bytes mới với version cũ. Nếu bắt buộc rebuild, lặp lại validation và so digest/provenance.

## 11. Tìm kiếm và xác minh component trên Nexus

Nexus Search UI/API hỗ trợ tìm component và assets. Search API có pagination; cần xử lý toàn bộ pages thay vì giả định response đầu là đầy đủ.

### 11.1. Tìm theo coordinate

Với mỗi candidate, tìm theo repository, format, name/group/version hoặc thuộc tính đặc thù format. Search API hiện có endpoints cho component/assets và download asset; schema/permission cần lấy từ OpenAPI của instance.

Ví dụ tải spec:

```bash
curl --fail --silent --show-error \
  https://nexus.example.internal/service/rest/swagger.json \
  -o nexus-openapi.json
```

Không hard-code schema từ version khác. Từ Nexus 3.88, Search chuyển hoàn toàn sang SQL và một số wildcard patterns cũ không còn hoạt động; kiểm tra search behavior của version đang dùng.

### 11.2. Asset inventory

Đối chiếu:

- Component count và asset count;
- Asset names/extensions/classifier;
- Repository chứa component;
- Version và build metadata;
- Blob/checksum/hash nếu API/UI expose;
- Tag/build ID nếu staging workflow dùng;
- Trạng thái quarantine hoặc availability nếu có integration.

### 11.3. Readback sau publish

Đọc lại component bằng consumer identity hoặc client sạch. Nếu artifact chỉ tải được bằng publisher/admin credential, có thể quyền consumer hoặc endpoint group chưa đúng.

Không lấy HTTP 201/204 upload thành bằng chứng duy nhất. Cần verify asset thực tồn tại, metadata đúng và client cài/pull được.

## 12. Quản lý cleanup và retention sau phát hành

Cleanup là kiểm soát vòng đời storage, không phải bước thay thế release validation.

### 12.1. Cleanup policy

Nexus Cleanup Policies có thể áp dụng cho hosted và proxy repositories. Các criteria được kết hợp theo điều kiện policy; candidate chỉ bị đánh dấu khi đáp ứng các điều kiện được cấu hình.

Ví dụ tiêu chí có thể gồm component age, last usage, release type hoặc số version cần giữ nếu format/version/edition hỗ trợ. Kiểm tra cleanup criteria theo format; không giả định cùng tiêu chí có cho mọi repository.

### 12.2. Preview trước khi chạy

Trước khi áp dụng policy lên production:

1. Xem repository sẽ áp dụng.
2. Chọn criteria đủ hẹp.
3. Preview cleanup results hoặc export CSV nếu UI/version hỗ trợ.
4. Review sample components với owner.
5. Backup theo policy và xác minh restore path.
6. Áp dụng ở một repository thử nghiệm hoặc scope nhỏ.
7. Theo dõi task logs và audit sau execution.

Sonatype lưu ý preview không phải audit guarantee: kết quả preview có thể khác execution thực tế.

### 12.3. Soft delete và blob cleanup

Cleanup Policies soft-delete component metadata trước. Một task riêng dọn unused asset blobs và các task/compact operations khác mới có thể thu hồi storage thực tế. Vì vậy số component biến mất khỏi browse/search không đồng nghĩa disk space ngay lập tức giảm.

Không trực tiếp xóa blob files trong filesystem để dọn storage; thao tác ngoài Nexus có thể làm hỏng database/blob consistency.

### 12.4. Release retention

Release repository nên có retention riêng:

- Giữ version đang được production sử dụng;
- Giữ version cần cho rollback/support window;
- Giữ legal hold/compliance artifacts;
- Không cleanup release chỉ dựa trên tuổi nếu vẫn có consumer;
- Giữ SBOM/signature/provenance và release manifest theo policy;
- Định kỳ kiểm tra restore/readback.

### 12.5. Retain selected versions

Tài liệu Sonatype hiện nêu khả năng retain số version mới nhất có điều kiện về format, UI/version, Nexus Pro và PostgreSQL. Không bật policy dựa vào ví dụ format khác; kiểm tra supported list và version-specific behavior.

## 13. Automation của release gate

### 13.1. Pipeline phases

```text
1. Checkout protected source
2. Resolve dependencies through approved Nexus group
3. Build candidate once
4. Run unit/integration/quality tests
5. Generate dependency report and SBOM
6. Evaluate security/license policy
7. Sign and hash candidate
8. Publish to incoming/staging hosted
9. Verify components/assets and build tag
10. Obtain QA/security/release approval
11. Promote to release hosted
12. Read back as consumer and compare digest
13. Save release manifest and audit references
```

### 13.2. Idempotency

Release automation cần tránh:

- Publish cùng version nhiều lần;
- Promote nhầm build tag;
- Bỏ qua component khi pagination chưa hết;
- Retry delete/promote khi response timeout mà chưa kiểm tra side effect;
- Dùng release coordinate chung cho nhiều branch;
- Đánh dấu release pass trước khi readback.

Trước khi retry một write operation, query lại trạng thái component/build để biết operation có được thực hiện hay chưa.

### 13.3. Approval và separation of duties

Phân tách người tạo candidate, người review security/license và người approve release khi risk/compliance yêu cầu. CI service account có thể upload incoming nhưng không tự cấp waiver hoặc thay policy.

Approval record phải liên hệ build ID, commit, digest và repository đích. Một nút approve chung không có thông tin candidate không đủ để audit.

## 14. Xử lý trường hợp release fail hoặc phát hiện vấn đề sau công bố

### 14.1. Candidate fail trước release

1. Dừng promotion.
2. Ghi violation/test failure và candidate build ID.
3. Giữ evidence/report để điều tra.
4. Sửa source/dependency/policy exception có kiểm soát.
5. Build candidate mới với version/ID riêng.
6. Lặp lại toàn bộ release gates.
7. Drop candidate cũ khi chắc chắn không còn cần evidence.

### 14.2. Phát hiện artifact sai sau release

1. Xác định coordinate/tag/digest bị ảnh hưởng.
2. Ngừng promotion/deployment tiếp theo.
3. Tìm consumer/build/deployment đã dùng artifact đó.
4. Thu hồi credential nếu nghi ngờ publish trái phép.
5. Không overwrite release coordinate để che lỗi; phát hành version thay thế theo incident policy.
6. Xem xét quarantine/block distribution bằng biện pháp được hỗ trợ.
7. Thông báo downstream owner và hướng dẫn pin/upgrade/rollback.
8. Lưu incident timeline, digest, audit và remediation evidence.

### 14.3. Rollback

Rollback phần mềm thường là deploy lại version trước đó đã biết tốt, không nhất thiết delete artifact mới. Giữ artifact cũ trong retention window và đảm bảo version/digest có thể tải lại.

### 14.4. Compromised artifact

Nếu nghi artifact bị thay đổi hoặc signing credential bị lộ:

- Dừng pipeline và promotion;
- Bảo toàn logs, digest và build provenance;
- Revoke/rotate publishing/signing credentials;
- Xác minh các release khác cùng identity/time window;
- Đánh giá malware/vulnerability và downstream exposure;
- Phát hành bản thay thế với version/digest mới;
- Thực hiện incident response theo policy tổ chức.

## 15. Bài thực hành: kiểm tra và promote một release candidate

### Điều kiện lab

- Nexus Repository lab có incoming, staging và release hosted repositories;
- Staging/Build Promotion capability và license nếu bài lab cần dùng feature này;
- Maven project nhỏ với dependency graph có thể tái lập;
- CI pipeline tạo build ID duy nhất;
- Consumer, publisher và release approver identities riêng;
- Test artifact không chứa dữ liệu thật.

Không thực hiện promotion, delete hoặc redeploy trên production trong bài lab.

### Bước A — Xác định release policy

Điền các điều kiện:

| Policy | Giá trị lab |
| --- | --- |
| Source branch/tag | Protected tag |
| Release version | Không chứa SNAPSHOT |
| Dependency source | Nexus group được duyệt |
| Vulnerability threshold | Theo policy lab |
| License | Không có license bị cấm |
| Tests | Unit + integration pass |
| Integrity | SHA-256 được ghi |
| Approval | Release approver riêng |
| Target repository | maven-releases-lab |

### Bước B — Build candidate

1. Checkout commit/tag.
2. Resolve dependency qua group lab.
3. Chạy clean verify.
4. Tạo release manifest chứa coordinate, build ID, commit và dependency snapshot.
5. Tính checksum và tạo SBOM nếu lab đã cấu hình.
6. Publish candidate vào incoming hosted.
7. Tag component theo build ID.

### Bước C — Kiểm tra candidate

1. Tìm component/assets trong Nexus.
2. So asset inventory với release manifest.
3. Kiểm tra version, POM và dependency snapshot.
4. Xác minh checksum/signature.
5. Review test/SCA/license result.
6. Đảm bảo không có SNAPSHOT/secret/file ngoài scope.
7. Ghi PASS/FAIL từng gate.

### Bước D — Staging và QA

1. Promote candidate build ID tới staging hosted bằng workflow được hỗ trợ.
2. Chạy smoke/integration tests từ staging endpoint.
3. Review violation/waiver nếu có.
4. Thu approval và ghi người duyệt.

### Bước E — Promote release

1. Promote đúng build ID tới release hosted.
2. Kiểm tra component/assets ở release repository.
3. Readback bằng consumer identity.
4. Tính lại checksum và so candidate manifest.
5. Lưu build/promotion ID và timestamp.

### Bước F — Negative tests

| Test | Kết quả mong đợi |
| --- | --- |
| Candidate còn test fail | Không promote |
| Dependency chứa SNAPSHOT khi policy cấm | Gate fail |
| Checksum readback không khớp | Gate fail/incident |
| Publisher không có quyền release hosted | Bị từ chối |
| Cùng release coordinate upload lần hai khi disable redeploy | Bị từ chối |
| Candidate không có approval | Không promote |

### Bước G — Cleanup và rollback

1. Giữ release candidate đã promote theo retention policy.
2. Drop candidate fail theo workflow và lưu evidence.
3. Preview cleanup policy trên repository lab.
4. Chạy cleanup task trong lab và quan sát soft-delete/blob cleanup.
5. Đảm bảo version trước vẫn có thể tải lại cho rollback.

### Phiếu nghiệm thu

| Hạng mục | Kết quả | Evidence |
| --- | --- | --- |
| Build ID và source commit | PASS/FAIL | Manifest |
| Dependency/lockfile | PASS/FAIL | Dependency report |
| Tests | PASS/FAIL | Test report |
| Security/license | PASS/FAIL | Scan/evaluation |
| Asset inventory | PASS/FAIL | Nexus search/readback |
| Checksum/signature | PASS/FAIL | Digest/signature record |
| Staging tests | PASS/FAIL | QA result |
| Approval | PASS/FAIL | Approval record |
| Promotion | PASS/FAIL | Repository/build tag |
| Consumer readback | PASS/FAIL | Client output |
| Retention/cleanup | PASS/FAIL | Preview/task logs |

**Tiêu chí đạt:** đúng candidate được kiểm tra và promote; mọi policy gate đạt hoặc có waiver hợp lệ; release hosted chứa đủ assets; consumer tải lại được đúng digest; rollback version vẫn sẵn có.

## 16. Checklist release readiness

- [ ] Source commit/tag được bảo vệ và truy nguyên.
- [ ] Build ID duy nhất và liên kết với pipeline.
- [ ] Artifact inventory đầy đủ, không có file/secret ngoài scope.
- [ ] Coordinate/version/platform chính xác.
- [ ] Lockfile/dependency graph đã review.
- [ ] Dependency source nằm trong allowlist/Nexus group.
- [ ] Không có SNAPSHOT/dev dependency ngoài policy.
- [ ] Unit/integration/quality tests đạt.
- [ ] Vulnerability/malware/license gates đạt hoặc waiver còn hạn.
- [ ] SBOM, provenance và signature được tạo/verify theo policy.
- [ ] Checksum gắn với chính bytes được publish.
- [ ] Candidate ở incoming/staging, không publish thẳng release ngoài quy trình.
- [ ] Build tag/component batch được kiểm tra đầy đủ.
- [ ] Release approver độc lập đã xác nhận.
- [ ] Promotion chuyển đúng build ID.
- [ ] Deployment policy chặn redeploy release ngoài ý muốn.
- [ ] Readback bằng consumer identity thành công.
- [ ] Digest sau promotion khớp manifest.
- [ ] Release notes/coordinates/deployment reference được lưu.
- [ ] Retention và rollback window được xác định.
- [ ] Cleanup policy đã preview và không xóa artifact đang dùng.
- [ ] Audit evidence, approval và exception có thể truy nguyên.

## 17. Tài liệu tham khảo

Đối chiếu tài liệu Sonatype và công cụ build theo version đang dùng:

1. [Sonatype — Staging](https://help.sonatype.com/en/staging.html): hosted repositories, component tags, build validation, promotion và drop.
2. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): deployment policy và redeploy behavior.
3. [Sonatype — Nexus Repository Pro Features](https://help.sonatype.com/en/nexus-repository-pro-features.html): staging/build promotion entitlement.
4. [Sonatype — Search API](https://help.sonatype.com/en/search-api.html): component/asset search và pagination.
5. [Sonatype — API Reference](https://help.sonatype.com/en/api-reference.html): API schema theo Nexus instance.
6. [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): criteria, preview, soft delete và cleanup tasks.
7. [Sonatype — Automation](https://help.sonatype.com/en/automation.html): REST API, OpenAPI và automation behavior.
8. [CycloneDX](https://cyclonedx.org/): SBOM specification.
9. [SPDX](https://spdx.dev/): software package data exchange specification.
10. [SLSA](https://slsa.dev/): software supply chain provenance framework.

## 18. Tổng kết

Release readiness là quyết định dựa trên bằng chứng của đúng candidate. Kiểm tra phải bao gồm nội dung/metadata, version, dependency graph, nguồn package, tests, vulnerability/license, integrity, signature/provenance và quyền công bố. CI nên build một candidate, gắn build ID, publish vào incoming/staging, kiểm tra và chỉ promote sau approval.

Nexus staging/build promotion hỗ trợ cô lập candidate, gom component theo tag, kiểm tra rule và promote hoặc drop giữa hosted repositories theo entitlement. Deployment policy mặc định Disable redeploy giúp bảo vệ release coordinate khỏi bị ghi đè; cleanup policy xử lý retention sau đó và có thể soft-delete trước khi blob cleanup thu hồi storage. Cuối cùng, hãy readback bằng consumer identity, so digest với manifest và giữ version cũ đủ lâu để rollback. Chỉ khi artifact được tải lại đúng bytes và toàn bộ evidence gắn với cùng source/build, release mới có thể được công bố với độ tin cậy phù hợp.
