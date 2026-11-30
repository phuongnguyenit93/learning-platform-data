# Phân biệt promotion với dựng lại artifact từ cùng mã nguồn

## 1. Mục tiêu và bối cảnh

Trong quy trình phát hành qua Sonatype Nexus Repository, artifact thường đi qua các giai đoạn build, kiểm thử, security scan, phê duyệt, staging và production. Một quyết định quan trọng là cách đưa artifact đã đạt yêu cầu từ giai đoạn này sang giai đoạn tiếp theo.

Có hai cách làm dễ bị nhầm lẫn:

- **Promotion:** đưa artifact đã được tạo và kiểm thử sang trạng thái, repository hoặc kênh phát hành tiếp theo, giữ nguyên danh tính nội dung (digest/checksum).
- **Rebuild:** chạy lại quy trình build từ cùng mã nguồn/commit để tạo artifact mới. Kết quả phải được xem là một lần build khác và cần xác minh lại.

Cùng source commit không đồng nghĩa cùng artifact. Toolchain, dependency được resolve, build argument, environment, timestamp, file ordering, signing step hoặc dữ liệu sinh trong build có thể làm byte đầu ra khác nhau. Vì vậy, cần nhận diện artifact bằng digest và provenance, không chỉ bằng tên/version hoặc commit.

Bài này trình bày cách thiết kế promotion, khi nào cần rebuild, cách quản lý repository/staging, kiểm tra tính bất biến, triển khai theo Maven/npm/Docker/Raw và xử lý rollback trong chuỗi phát hành Nexus.

**Phạm vi:** Ví dụ dùng Nexus Repository 3 và các format phổ biến. Cách promotion, copy/move, REST API, staging/release functionality và khả năng plugin phụ thuộc Nexus version/edition, repository format và license. Không giả định mọi bản Nexus có một thao tác promotion nguyên tử dùng chung cho mọi format. Kiểm tra tài liệu đúng phiên bản và thử trên sandbox trước production.

## 2. Promotion và rebuild khác nhau ở đâu?

| Tiêu chí | Promotion | Rebuild từ cùng source |
| --- | --- | --- |
| Input chính | Artifact đã được build và kiểm thử | Source commit/tag và build inputs |
| Hoạt động | Chuyển trạng thái, kênh hoặc vị trí phân phối | Chạy lại compiler/package/image build |
| Byte đầu ra | Phải giữ nguyên nếu chỉ copy/refer cùng artifact | Có thể giống hoặc khác |
| Digest | Giữ nguyên digest của artifact được promote | Tính digest mới và so với bản cũ |
| Provenance | Giữ provenance của lần build gốc; ghi thêm promotion event | Sinh provenance/build record mới |
| Kiểm thử | Kết quả gắn với đúng digest vẫn có thể được dùng | Cần kiểm thử lại artifact mới |
| Rủi ro | Mapping/path/repository policy sai; artifact bị thay trong lúc copy | Non-reproducible output, dependency/toolchain drift |
| Audit | Ghi ai promote, từ đâu, tới đâu, khi nào và lý do | Ghi build attempt mới, input và output mới |

Promotion là thay đổi trạng thái phân phối hoặc vị trí phát hành, không phải biên dịch lại. Nếu công cụ promotion copy artifact giữa repositories, phải xác nhận byte copy không biến đổi và digest nguồn/đích giống nhau.

Rebuild là sự kiện tạo artifact mới. Dù cùng commit, cần ghi build ID mới, toolchain, dependency, parameters và digest mới. Không dùng kết quả kiểm thử của artifact cũ để tự động chứng minh artifact mới hợp lệ.

## 3. Vì sao cùng source có thể tạo artifact khác?

Một build có thể phụ thuộc vào nhiều đầu vào ngoài source commit:

- Dependency version range hoặc metadata thay đổi.
- Repository upstream trả package khác do mutable tag/version hoặc overwrite policy.
- Compiler, JDK, Node, .NET SDK, base image hoặc build plugin thay đổi.
- Build flags, environment variables, locale, timezone hoặc architecture khác.
- Timestamp, generated file, archive entry order hoặc file permission được ghi vào output.
- Version được sinh từ CI run number hoặc thời gian build.
- Signing key, certificate chain hoặc signing timestamp khác.
- Build script tải công cụ từ URL mutable.
- Dependency cache khác với lần build trước.

Do đó, source commit chỉ là một phần provenance. Để so sánh hai build, lưu source revision, dependency lock/resolution, builder image/toolchain, build parameters, environment identity, output digest và external inputs quan trọng.

### 3.1. Reproducible build

Reproducible build là khả năng tạo byte đầu ra giống nhau khi build lại từ cùng đầu vào được kiểm soát. Muốn đạt được điều này:
- Pin dependency chính xác và xác minh checksum.
- Pin toolchain/container builder theo version hoặc digest.
- Chuẩn hóa timestamp, locale, timezone và file ordering khi format hỗ trợ.
- Kiểm soát build scripts và network dependencies.
- Tránh version mutable hoặc dữ liệu bên ngoài không được ghi nhận.
- So sánh digest giữa các lần build độc lập.

Reproducibility là thuộc tính được chứng minh bằng phép so sánh output, không phải giả định từ việc hai pipeline dùng cùng commit. Nếu hai lần build không cho cùng digest, điều tra sự khác biệt trước khi promotion.

## 4. Danh tính bất biến của artifact

Tên và version giúp con người tra cứu, nhưng digest xác định byte nội dung. Ví dụ:

```text
Artifact: payments-api 2.7.1
Source commit: 0123456789abcdef
Build ID: release-2026-11-30.42
SHA-256: 8f... (giá trị minh họa, không dùng thực tế)
Repository: maven-staging
```

Trong một workflow promotion đúng nghĩa:
- Artifact được chọn theo repository + format-specific coordinates/path hoặc image digest.
- Digest được tính/đọc từ nguồn và ghi vào release record.
- Promotion copy/refer cùng nội dung sang đích.
- Digest ở đích được xác minh bằng thuật toán tương ứng.
- Metadata liên kết digest với source/build/provenance được giữ lại.
- Promotion event được audit riêng.

Không chỉ so tên file: cùng tên có thể bị ghi đè hoặc chứa byte khác. Không chỉ so commit: cùng commit có thể có nhiều build output khác digest.

### 4.1. Manifest phát hành

Có thể tạo manifest release do pipeline quản lý để liên kết source, build và artifact:

```json
{
  "release": "payments-api-2.7.1",
  "source": {
    "repository": "https://git.example.org/payments/api",
    "commit": "0123456789abcdef"
  },
  "build": {
    "id": "release-2026-11-30.42",
    "builder": "ci-linux-amd64",
    "toolchain": "builder-image@sha256:APPROVED_DIGEST"
  },
  "artifact": {
    "repository": "maven-staging",
    "coordinates": "com.acme.payments:payment-api:2.7.1",
    "sha256": "REPLACE_WITH_ACTUAL_SHA256"
  },
  "sbom": {
    "path": "payments-api-2.7.1.cdx.json",
    "sha256": "REPLACE_WITH_SBOM_SHA256"
  }
}
```

Đây là schema minh họa nội bộ, không phải metadata mặc định mà Nexus tự hiểu. Chỉ dùng hash thực trong release record. Manifest cần được bảo vệ bằng ACL và, nếu policy yêu cầu, chữ ký/attestation.

## 5. Promotion theo các giai đoạn phát hành

```mermaid
flowchart LR
    A["Source commit"] --> B["Build once"]
    B --> C["Candidate repository"]
    C --> D["Tests and scans"]
    D --> E{"Gates pass?"}
    E -- No --> F["Reject / investigate"]
    E -- Yes --> G["Approve promotion"]
    G --> H["Promote same artifact"]
    H --> I["Release repository"]
    I --> J["Deploy by exact version/digest"]
    J --> K["Audit and monitor"]
```

Candidate/release repository là tên ví dụ. Tổ chức có thể dùng staging repository, hosted release repository, group repository hoặc release channel theo kiến trúc.

### 5.1. Luồng build once, promote many

1. Build một lần từ source revision đã được bảo vệ.
2. Publish candidate artifact vào repository/kênh staging.
3. Chạy unit/integration tests, vulnerability scan, license policy và SBOM validation trên đúng digest.
4. Ghi manifest/provenance và kết quả kiểm thử gắn với digest.
5. Người hoặc policy engine có thẩm quyền phê duyệt.
6. Promote/copy/refer cùng artifact sang release location bằng cơ chế được hỗ trợ.
7. So digest sau promotion.
8. Consumer production lấy đúng version/digest đã phê duyệt.

Nếu bước 7 thất bại, không công bố release. Điều tra copy, transfer, metadata, checksum và repository endpoint.

### 5.2. Promotion không thay thế phê duyệt

Promotion cần điều kiện rõ: test pass, security policy pass, license review (nếu cần), SBOM có sẵn, provenance hợp lệ, artifact không bị thay và người duyệt có quyền. Không cho pipeline tự promote chỉ vì build job trả exit code 0.

## 6. Dùng repository staging và release trong Nexus

| Repository/kênh | Mục đích | Ai có quyền |
| --- | --- | --- |
| Maven/npm/Raw candidate | Nhận build mới và kiểm thử | CI publisher, QA/security read |
| Release hosted | Phân phối artifact đã duyệt | Release automation write; consumer read |
| Group consumer | Endpoint ổn định cho developer/build | Consumer read |
| Quarantine/rejected | Giữ artifact bị từ chối để điều tra nếu policy cho phép | Security/admin giới hạn |

Tách repository giúp ACL, retention và quy trình release rõ ràng, đồng thời giảm nguy cơ developer dùng candidate chưa duyệt.

### 6.1. Native staging/release feature hay repository copy?

Một số Nexus edition/format hoặc plugin có workflow staging, close/release, promotion hoặc copy riêng. Chức năng và API không đồng nhất giữa mọi version/edition. Với mỗi triển khai:
- Xác minh feature promotion/staging được cấp phép và hỗ trợ.
- Xác định thao tác tác động repository/component/asset nào.
- Xác nhận thao tác là move, copy hay thay đổi trạng thái.
- Xác minh metadata, checksums, signatures và associations có được giữ.
- Kiểm quyền caller và audit trail.
- Thử rollback/failure behavior trên sandbox.

Nếu không có native promotion phù hợp, pipeline có thể dùng phương thức copy/download-upload được tài liệu hỗ trợ hoặc convention repository khác. Khi copy, xác minh source/destination digest và xử lý partial copy. Không gọi thao tác là atomic promotion nếu hệ thống không bảo đảm tính nguyên tử.

### 6.2. Repository group không tự phê duyệt artifact

Group repository thường cung cấp endpoint tổng hợp nhiều member repositories. Đưa candidate vào group có thể làm consumer nhìn thấy nó; group membership không tự biểu diễn trạng thái release đã được duyệt. Kiểm member order, routing và quyền đọc trước khi thêm candidate vào consumer group.

## 7. Promotion và rebuild theo format

### 7.1. Maven

Maven artifact có identity theo groupId, artifactId, version, classifier và extension. Candidate và release nên giữ nguyên coordinates hoặc có mapping rõ nếu repository policy yêu cầu version convention khác.

```text
Coordinates: com.acme.payments:payment-api:2.7.1
Repository source: maven-candidates
Repository target: maven-releases
Assets: JAR, POM, sources/Javadoc và sidecars cần thiết
```

Nếu copy asset giữa repositories, kiểm:
- JAR, POM, sources/javadoc và sidecar/checksum cần thiết.
- Maven metadata tại repository target.
- SHA-256 của mọi asset bắt buộc.
- POM references và transitive dependency resolution.
- Deployment policy có cho overwrite version không.

Không rebuild JAR ở release stage chỉ để publish vào repository khác nếu mục tiêu là promote đúng binary đã test. Nếu build lại, release artifact là output mới và phải chạy gate lại.

### 7.2. npm

npm package được định danh bằng name/version và tarball integrity. Khi promote, giữ nguyên tarball bytes và kiểm tra integrity/SHA-512 sau copy. Không chạy npm pack lại trong release job rồi gọi đó là promotion, vì tarball có thể khác metadata, timestamp hoặc file order.

Kiểm metadata package tại đích, gồm tarball URL, version, dist.integrity và dependency information. Nếu tổ chức publish cùng package/version ở hosted repository khác, kiểm deployment policy và tránh overwrite bản đã công bố.

### 7.3. Docker/OCI

Container image nên được định danh bằng registry/repository và manifest digest. Promotion thường là copy image giữa registry namespace/repository hoặc thay đổi release channel/tag theo cách giữ nguyên manifest/blob digest, tùy công cụ và registry support.

```text
registry.example.org/candidates/payments-api@sha256:APPROVED_DIGEST
registry.example.org/releases/payments-api@sha256:APPROVED_DIGEST
```

Nếu chỉ gắn release tag, kiểm tra tag trỏ tới cùng manifest digest. Không build lại image ở release stage nếu mục tiêu là phát hành image đã scan. Nếu bắt buộc rebuild image, digest mới cần scan, SBOM và approval mới.

Với multi-platform image, so sánh image index digest và platform manifest digest theo policy. Tag có thể trỏ tới index khác dù tên tag giữ nguyên.

### 7.4. Raw artifact

Raw hosted phù hợp để giữ binary, installer, bundle, SBOM và manifest theo path. Promotion có thể copy file từ candidate path sang release path:

```text
raw-candidates/payments-api/2.7.1/build-42/payments-api.tar.gz
raw-releases/payments-api/2.7.1/payments-api.tar.gz
```

Sau copy, tải lại từ release URL và tính hash. Nếu release path đã tồn tại, xử lý theo deployment policy; không âm thầm ghi đè. Giữ release manifest chỉ rõ source candidate, target path, digest và approval record.

## 8. Khi nào cần rebuild?

Rebuild hợp lý khi:
- Artifact build ban đầu bị lỗi hoặc không đạt yêu cầu.
- Dependency/toolchain có lỗ hổng hoặc cần cập nhật.
- Cần thay đổi source, configuration được đóng gói hoặc compile flags.
- Build environment ban đầu không tin cậy hoặc provenance không đạt.
- Artifact bị hỏng hoặc không đầy đủ.
- Cần tạo variant khác cho OS/architecture/platform.
- Yêu cầu reproducibility cần build độc lập để kiểm chứng.

Rebuild không nên là bước mặc định chỉ vì artifact phải chuyển repository. Nếu binary đã test được dùng lại nguyên byte, promotion giữ bằng chứng tốt hơn.

### 8.1. Rebuild từ cùng commit vẫn là build mới

Khi rebuild:
1. Gán build ID/attempt mới.
2. Ghi toolchain và builder identity.
3. Pin dependency/inputs hoặc ghi resolution.
4. Tính digest mới.
5. Tạo SBOM/provenance theo output mới.
6. Chạy lại test/security/license gates trên digest mới.
7. So với artifact trước để xác định vì sao khác.
8. Chỉ promote output mới sau approval.

Nếu digest mới trùng digest cũ, đó là bằng chứng output giống nhau theo hash algorithm được dùng, nhưng provenance vẫn là một build attempt khác. Nếu digest khác, không tự động kế thừa kiểm thử cũ.

## 9. Quy trình kiểm chứng promotion

### 9.1. Trước promotion

- Xác nhận artifact identity: repository, format, coordinates/path/digest.
- Chốt digest nguồn và lưu trong release record.
- Kiểm test reports gắn đúng digest.
- Kiểm SBOM/scan/license/provenance policy.
- Xác nhận target repository và deployment policy.
- Xác minh caller có role promotion/copy tối thiểu.
- Phê duyệt change/release theo quy trình.

### 9.2. Sau promotion

1. Xác định target asset bằng exact version/path/digest.
2. Download hoặc inspect content từ target endpoint.
3. Tính lại checksum/digest.
4. So sánh với source digest.
5. Kiểm metadata, signature, SBOM và provenance references.
6. Thử consumer restore/pull/download bằng read-only identity.
7. Ghi promotion event: source, target, actor, timestamp, release ID và result.

Với OCI, dùng registry tooling đọc manifest digest; với package/file, hash byte asset theo release record. Không dựa chỉ vào HTTP 200 hoặc asset name.

### 9.3. Kiểm tra bằng shell cho file

```bash
set -euo pipefail

SOURCE="./candidate/payments-api.tar.gz"
TARGET="./release/payments-api.tar.gz"

sha256sum "$SOURCE" "$TARGET"

SOURCE_HASH="$(sha256sum "$SOURCE" | awk '{print $1}')"
TARGET_HASH="$(sha256sum "$TARGET" | awk '{print $1}')"

test "$SOURCE_HASH" = "$TARGET_HASH"
```

Ví dụ so hai file có sẵn. Trong CI thực tế, expected source digest nên được ghi vào manifest/release record tin cậy và kiểm tra sau copy/download, thay vì dựa vào file source có thể bị thay trong cùng workspace.

## 10. Approval, provenance và audit trail

Release record nên liên kết:
- Source repository, commit và tag đã duyệt.
- Build ID, builder identity và toolchain.
- Artifact coordinates/path/image digest.
- Digest/checksum và signature reference.
- SBOM format/version/hash.
- Test, vulnerability và license results.
- Promotion source/target và timestamp.
- Approver, ticket/change ID và release notes.
- Consumer/deployment references nếu cần rollback.

Provenance của lần build gốc không nên bị thay bằng tài liệu giả lập rằng artifact được build ở release repository. Promotion là sự kiện phân phối mới, không phải build mới. Có thể tạo promotion attestation/event riêng tham chiếu cùng subject digest và provenance gốc.

Nexus lưu và phân phối asset; khả năng audit, signature integration, staging approval và metadata APIs phụ thuộc triển khai. Nếu cần bằng chứng chi tiết hơn, lưu release record/attestation trong hệ thống được quản lý và liên kết tới Nexus artifact.

## 11. Rollback sau promotion

Rollback không nhất thiết là rebuild phiên bản cũ. Nếu artifact release trước còn nguyên và digest đã biết, triển khai lại digest/version cũ thường là cách khôi phục có thể tái lập.

Quy trình:
1. Xác định release cần quay lại bằng version/digest.
2. Kiểm tra artifact cũ còn tồn tại và hash/signature hợp lệ.
3. Xác nhận dependency/configuration tương thích môi trường hiện tại.
4. Phê duyệt rollback theo quy trình incident/change.
5. Deploy chính artifact cũ.
6. Ghi deployment/rollback event và theo dõi.
7. Nếu artifact cũ không còn hợp lệ, rebuild là hoạt động phát hành mới và phải qua gate.

Không xóa release vừa lỗi trước khi lưu log, digest và evidence cần điều tra. Không retag digest khác dưới cùng version mà thiếu record rõ.

## 12. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Digest đích khác nguồn sau promotion | Copy sai asset, overwrite, transfer lỗi hoặc package re-pack | Dừng release, so từng asset và kiểm log |
| Release repo có JAR nhưng thiếu POM | Promotion chỉ copy một phần Maven component | Kiểm đầy đủ assets/metadata và publish lại theo quy trình |
| npm tarball cùng version nhưng integrity khác | Repack hoặc version bị overwrite | Kiểm tarball, dist.integrity và deployment policy |
| Docker release tag trỏ digest khác | Tag được retag hoặc image bị rebuild | Pin manifest digest, xác minh manifest/index |
| Consumer vẫn tải candidate | Group member/order hoặc client URL chưa đổi | Kiểm group routing và endpoint hiệu lực |
| Promotion API trả 403 | Caller thiếu privilege | Role, target repo và API permission |
| Promotion API không tồn tại | Version/edition/format không hỗ trợ | Kiểm API docs; chọn workflow copy được hỗ trợ |
| Copy hoàn thành một phần | Không có transaction/atomic guarantee | Không công bố; reconcile source/target và retry có kiểm soát |
| Rebuild cùng commit cho digest khác | Toolchain/dependency/time/environment drift | So build inputs và provenance |
| Rollback không tìm thấy artifact cũ | Cleanup/retention quá ngắn | Archive release hoặc phục hồi từ backup đúng quy trình |
| Signature không verify sau copy | Sidecar/signature thiếu hoặc subject thay đổi | Kiểm file signature, subject digest và trust policy |

### 12.1. Runbook khi promotion không nhất quán

1. Ngăn target release được đưa vào consumer endpoint.
2. Ghi source/target repository, coordinates/path/digest và promotion ID.
3. So digest từng asset quan trọng.
4. Kiểm package metadata, tag/digest và sidecar.
5. Xác minh thao tác copy/move có bị gián đoạn hoặc retry trùng không.
6. Kiểm publisher/promoter identity và request logs.
7. Giữ nguyên source candidate làm evidence.
8. Chọn artifact nguồn hợp lệ và promotion lại theo change control.
9. Nếu phải rebuild, sinh build record/digest mới và chạy lại release gates.
10. Chỉ mở consumer route sau khi target digest và approval khớp.

## 13. Tình huống thực hành

**Tình huống A.** Cùng commit, build lần hai cho JAR có SHA-256 khác lần đầu.

**Đáp án:** Đây là output khác và phải coi là build mới. So dependency resolution, JDK/compiler, timestamps, archive ordering, parameters và builder image. Không dùng test result của digest cũ để duyệt digest mới.

**Tình huống B.** Artifact candidate đã pass test; release team muốn đưa lên production repository.

**Đáp án:** Promotion cùng artifact phù hợp. Ghi exact identity/digest, kiểm target repository, copy/refer bằng chức năng được version hỗ trợ, xác minh digest đích rồi ghi approval/promotion event.

**Tình huống C.** Release pipeline chạy lại Maven package từ cùng commit trước khi deploy.

**Đáp án:** Pipeline đã rebuild. Nếu mục tiêu chỉ là publish artifact đã test, lấy/promote asset candidate. Nếu rebuild là chủ ý, cần build ID mới, digest mới và test/scan lại.

**Tình huống D.** Docker tag 2.7.1 ở staging và release giống nhau nhưng digest khác.

**Đáp án:** Tag không chứng minh cùng image. Dừng promotion, so manifest/index digest, platform manifests và image provenance; tìm thao tác retag/rebuild.

**Tình huống E.** Nexus copy Maven JAR thành công nhưng không có POM.

**Đáp án:** Component chưa được promote đầy đủ. Xác định assets bắt buộc theo coordinates/classifier, metadata và checksum; hoàn thiện đích trước khi công bố.

**Tình huống F.** Không có tính năng staging promotion phù hợp trong Nexus edition đang dùng.

**Đáp án:** Không gọi endpoint nội bộ. Chọn REST/API hoặc copy workflow được tài liệu hỗ trợ cho version/format, hoặc dùng repository/path convention; kiểm byte/hash và partial failure.

**Tình huống G.** Release production lỗi, cần quay về bản trước.

**Đáp án:** Chọn version/digest cũ đã kiểm chứng, xác nhận còn tương thích và deploy lại. Không cần rebuild source cũ nếu artifact cũ còn hợp lệ; ghi rollback event.

## 14. Checklist nghiệm thu promotion/rebuild

- [ ] Xác định rõ mục tiêu là promotion hay rebuild.
- [ ] Source commit/tag và build ID được ghi lại.
- [ ] Artifact định danh bằng coordinates/path/digest, không chỉ tên/tag.
- [ ] Dependency, toolchain, builder và build parameters có provenance.
- [ ] Test/security/license results gắn với đúng artifact digest.
- [ ] SBOM và signature/provenance references được lưu trong release record.
- [ ] Target repository, format, policy và quyền promoter đã xác minh.
- [ ] Nexus version/edition hỗ trợ workflow staging/promotion đã chọn.
- [ ] Nếu copy, tất cả required assets/metadata/sidecars được xử lý.
- [ ] Digest/checksum source và target khớp sau promotion.
- [ ] OCI manifest/index và platform digests được kiểm đúng scope.
- [ ] Candidate không được consumer production lấy trước approval.
- [ ] Promotion event ghi source, target, actor, timestamp và approval.
- [ ] Rebuild có build ID/digest mới và chạy lại release gates.
- [ ] Rollback xác định được version/digest cũ và retention đủ dài.
- [ ] Có runbook cho mismatch, partial copy, overwrite và API unsupported.

## 15. Kết luận

Promotion và rebuild giải quyết hai mục tiêu khác nhau. Promotion đưa artifact đã được tạo, kiểm thử và phê duyệt sang kênh phân phối tiếp theo; cần giữ nguyên byte và xác minh digest nguồn/đích. Rebuild chạy lại quy trình từ source, tạo build attempt mới và có thể sinh output khác ngay cả khi commit không đổi.

Trong Nexus, chọn staging/release repository và promotion mechanism theo version, edition và format được hỗ trợ. Gắn release record với coordinates/path/digest, provenance, SBOM, kiểm thử và approval. Chỉ công bố target sau khi xác minh nội dung; nếu rebuild, chạy lại gate trên digest mới. Cách tổ chức này giúp artifact được phát hành có thể truy vết, tái lập và rollback mà không nhầm lẫn giữa source code với byte thực tế được triển khai.

