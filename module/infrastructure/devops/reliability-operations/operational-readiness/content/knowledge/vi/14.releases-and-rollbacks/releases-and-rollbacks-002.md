# Liên kết mã nguồn, kết quả kiểm tra và artifact phát hành

Khi một phiên bản chạy lỗi trong production, nhóm cần trả lời nhanh: mã nguồn nào đã tạo ra phiên bản đó, thay đổi nào được đưa vào, những kiểm tra nào đã chạy, kết quả thuộc lần build nào, artifact nào đã được triển khai và có thể quay về phiên bản đã biết tốt nào. Nếu thông tin nằm rời rạc trong pull request, log CI, registry, ticket và lịch sử triển khai mà không có liên kết định danh, việc điều tra và rollback dễ nhầm phiên bản hoặc dựa vào artifact không còn xác minh được.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, khả năng truy vết release là một điều kiện vận hành quan trọng. Nhóm phải liên kết được mã nguồn, review, kết quả kiểm tra, build, artifact, cấu hình môi trường và sự kiện triển khai bằng các định danh ổn định. Operational Readiness Review (ORR) cần xác minh chuỗi liên kết này bằng hồ sơ release và bằng chứng có thể kiểm tra lại. Mục tiêu là bảo đảm mỗi phiên bản đang chạy có thể được giải thích, xác minh, tái triển khai và quay lui có kiểm soát.

## 1. Release traceability là gì?

Release traceability là năng lực lần theo quan hệ giữa thay đổi nguồn và phiên bản thực tế đang chạy. Một chuỗi truy vết đầy đủ thường gồm:

1. Yêu cầu, issue hoặc thay đổi nghiệp vụ.
2. Commit và nhánh mã nguồn được phê duyệt.
3. Pull request/merge request và review.
4. Pipeline run đã build và chạy kiểm tra.
5. Kết quả test, scan và các báo cáo chất lượng.
6. Artifact được tạo ra cùng digest hoặc định danh bất biến.
7. SBOM, provenance và chữ ký nếu quy trình yêu cầu.
8. Release manifest liên kết artifact với cấu hình.
9. Promotion và deployment vào từng môi trường.
10. Runtime observation, quyết định phát hành và khả năng rollback.

Traceability không chỉ là một danh sách link. Mỗi liên kết phải chỉ đúng đối tượng, phiên bản và lần thực thi. Báo cáo test của commit A không chứng minh artifact được build từ commit B đã vượt qua cùng bộ test. Tương tự, một image tag có tên release không đủ chứng minh nội dung image chưa bị thay đổi nếu tag có thể bị ghi đè.

Những câu hỏi cần trả lời:

- Artifact đang chạy được tạo từ commit nào?
- Commit đó đã được review và phê duyệt theo quy trình nào?
- Pipeline run nào tạo artifact, bằng toolchain và dependency version nào?
- Test nào đã chạy trên source hoặc artifact, test nào bỏ qua và lý do?
- Có scan bảo mật, license, policy và vulnerability nào gắn với artifact?
- Digest của artifact ở registry có khớp digest trong deployment record không?
- Artifact có SBOM, provenance hoặc chữ ký theo chính sách không?
- Môi trường đang chạy dùng release manifest và cấu hình nào?
- Có thể tìm lại artifact đã biết tốt trước đó không?
- Những thay đổi dữ liệu hoặc cấu hình nào ảnh hưởng khả năng rollback?

Nếu một câu hỏi quan trọng không thể trả lời bằng hồ sơ có thể xác minh, đó là khoảng trống readiness cần được ghi nhận.

## 2. Phân biệt source, build, artifact, release và deployment

Các khái niệm này có liên hệ nhưng không đồng nghĩa. Phân biệt rõ giúp tránh dùng sai bằng chứng.

| Khái niệm | Ý nghĩa | Định danh nên lưu |
|---|---|---|
| Source revision | Trạng thái mã nguồn tại một commit | Repository, commit SHA, tag và submodule revision |
| Review/change | Quyết định đưa thay đổi vào nhánh phát hành | PR/MR ID, reviewer, approval và merge commit |
| Build run | Một lần thực thi quy trình build | CI system, pipeline ID, run ID, attempt và thời điểm |
| Test result | Kết quả kiểm tra ở phạm vi cụ thể | Test suite, run ID, source/artifact digest và report reference |
| Artifact | Gói thực thi được tạo ra | Registry/repository, version/tag và content digest |
| Release | Bộ artifact, cấu hình và metadata được phê duyệt | Release ID, manifest revision và danh sách thành phần |
| Deployment | Một lần đưa release vào môi trường | Environment, deployment ID, release ID, actor và thời điểm |
| Runtime instance | Phiên bản thực tế đang phục vụ | Image digest/package version, config revision và instance/cluster |

Một release có thể gồm nhiều artifact: frontend, API, worker, sidecar hoặc migration job. Một deployment có thể triển khai cùng release vào nhiều region hoặc tenant với cấu hình khác nhau. Vì vậy, cần truy vết ở cả cấp release lẫn từng artifact và deployment.

~~~mermaid
flowchart LR
    A[Issue / Change] --> B[Commit SHA]
    B --> C[PR review and approval]
    C --> D[CI build run]
    D --> E[Test and scan results]
    D --> F[Artifact digest]
    E --> G[Release evidence]
    F --> G
    G --> H[Release manifest]
    H --> I[Staging deployment]
    I --> J[Production deployment]
    J --> K[Runtime version and rollback target]
~~~

Trong hệ thống thực tế, test có thể chạy trước hoặc sau khi tạo artifact, nhưng phải có bằng chứng chỉ ra chính xác revision hoặc digest đã được kiểm tra.

## 3. Định danh mã nguồn và thay đổi được phê duyệt

Commit SHA là định danh nội dung của một revision trong hệ thống quản lý phiên bản. Release record nên lưu SHA đầy đủ thay vì chỉ tên branch như main, release hoặc stable vì branch có thể di chuyển theo thời gian.

Thông tin source cần ghi:

- Repository URL hoặc repository ID.
- Commit SHA đầy đủ của từng thành phần.
- Tag phát hành và quan hệ giữa tag với commit.
- Branch nguồn và branch đích của merge.
- PR/MR ID cùng trạng thái review.
- Danh tính reviewer/approver theo hệ thống quản lý.
- Submodule revision hoặc dependency source nếu được build cùng.
- Thay đổi cấu hình hoặc migration có liên quan.

Không dùng tên branch làm bằng chứng duy nhất. Một branch có thể nhận commit mới sau khi pipeline chạy; nếu chỉ ghi tên branch, người điều tra có thể không biết chính xác source đã được build.

Review evidence giúp chứng minh thay đổi đã đi qua quy trình kiểm soát. Cần lưu PR/MR đã merge, commit được review, commit thực tế sau merge, reviewer, approval, thời điểm, required checks và mọi ngoại lệ bypass branch protection. Nếu PR được squash hoặc rebase, SHA commit cuối có thể khác các commit ban đầu. Release manifest phải trỏ đến revision thực tế được build; PR/MR cung cấp bối cảnh review.

Với monorepo, cùng một commit có thể tạo nhiều artifact. Với multi-repo, một release có thể kết hợp nhiều revision. Manifest cần ghi source revision riêng cho từng thành phần và tập thành phần thuộc cùng release. Không chỉ ghi commit ứng dụng chính nếu build còn lấy mã từ submodule, generated source hoặc repository phụ mà không có version cố định.

## 4. Liên kết kết quả kiểm tra với đúng source và artifact

Test result chỉ có giá trị khi biết chính xác đối tượng đã được kiểm tra, môi trường, cấu hình và lần chạy. Một dòng “pipeline xanh” không đủ nếu không biết stage nào đã chạy, test nào bị skip hoặc báo cáo thuộc build nào.

| Tầng kiểm tra | Ví dụ | Câu hỏi cần truy vết |
|---|---|---|
| Source validation | Format, lint, type check, static analysis | Đã chạy trên commit nào? |
| Unit test | Kiểm tra hàm và module | Bộ test, coverage và report thuộc revision nào? |
| Integration test | Database, broker, external contract | Dependency/version và environment nào được dùng? |
| Contract test | API/schema compatibility | Provider/consumer version nào được xác minh? |
| End-to-end test | Hành trình người dùng | Artifact và cấu hình nào đã được chạy? |
| Performance test | Load, stress, soak, capacity | Build digest, workload profile và môi trường nào? |
| Security test | SAST, SCA, secret scan, container scan, DAST | Finding nào được xử lý hoặc chấp nhận? |
| Policy/compliance | License, deployment policy, configuration policy | Policy version và exception nào được áp dụng? |
| Smoke/readiness test | Kiểm tra sau deployment | Deployment ID và môi trường thực tế nào được kiểm tra? |

Một số kiểm tra chạy trên source trước khi build, một số chạy trên binary hoặc image sau khi build, và một số chạy trên release đã triển khai. Hồ sơ phải thể hiện đúng phạm vi:

- Unit test trên source revision không tự chứng minh image registry chưa bị thay đổi sau build.
- Image scan cần gắn với digest image được scan.
- Integration test cần ghi dependency và cấu hình có ảnh hưởng đến kết quả.
- Smoke test cần ghi deployment ID hoặc release digest đang chạy.
- Performance result cần ghi build digest, instance size, workload và môi trường.

Khi có thể, hãy kiểm thử artifact bất biến đã tạo rồi promote chính artifact đó. Nếu phải build lại cho từng môi trường, cần giải thích khác biệt, chứng minh source/toolchain giống nhau và ghi digest riêng; không giả định hai build tạo ra nội dung giống nhau.

Release evidence cần thể hiện pass, fail, skipped, cancelled hoặc inconclusive; tổng test; thời điểm; suite/tool version; report reference; flaky test, retry; coverage/performance threshold; finding còn mở và quyết định xử lý. Không che kết quả thất bại bằng cách chỉ giữ lần retry cuối. Nếu một suite bị bỏ qua, nêu rõ phạm vi, lý do, owner và rủi ro được chấp nhận.

Không lưu một field chung như tests_passed=true mà thiếu danh sách suite và report. Một release có thể pass unit test nhưng chưa chạy integration test, hoặc pass scan ở source nhưng chưa scan image. Hồ sơ cần chỉ ra bằng chứng nào đã có và bằng chứng nào còn thiếu.

## 5. Build provenance và khả năng tái lập

Build provenance mô tả cách artifact được tạo ra: source revision, builder, pipeline, toolchain, dependencies, tham số và thời điểm. Nó giúp người nhận đánh giá artifact có đến từ quy trình đáng tin cậy hay không.

Thành phần provenance:

- Source repository và commit SHA.
- Build system/builder identity.
- Pipeline definition revision và run ID.
- Thời gian bắt đầu/kết thúc.
- Toolchain, compiler, runtime và provider version.
- Dependency lockfile hoặc dependency digest.
- Build parameters không nhạy cảm.
- Base image và image digest.
- Artifact output digest.
- Danh tính service account hoặc workload thực hiện build.
- Attestation được ký nếu chính sách yêu cầu.

Không đưa secret hoặc credential vào provenance. Ghi tên secret reference, version hoặc identity provider khi cần truy vết, không ghi giá trị.

Reproducible build là khả năng tạo cùng nội dung artifact từ cùng source và môi trường build được xác định, trong phạm vi công cụ hỗ trợ. Build once, promote many là thực hành tạo artifact một lần rồi đưa chính artifact đó qua staging, pre-production và production.

Build once giúp giảm nguy cơ staging và production chạy hai binary khác nhau dù cùng version label. Cấu hình môi trường, secret và runtime policy vẫn có thể khác; cần được quản lý riêng và liên kết vào deployment record.

Nếu artifact không reproducible do timestamp, nondeterministic compiler hoặc dependency không khóa, provenance vẫn cần ghi chính xác digest của output. Không tuyên bố hai artifact giống nhau chỉ vì cùng commit và version string.

Khóa dependency bằng lockfile hoặc digest khi có thể. Lưu phiên bản builder, compiler, base image, package repository snapshot và build script revision. Nếu dependency được tải từ registry bên ngoài mà nội dung có thể thay đổi, cần xác minh checksum hoặc signature theo chính sách. Build pipeline cần quyền tối thiểu, runner được quản lý và khả năng truy vết actor.

## 6. Artifact identity và tính bất biến

Artifact là nội dung được triển khai, ví dụ container image, package, binary, chart, static bundle hoặc database migration bundle. Tên tag hữu ích cho con người nhưng không luôn xác định duy nhất nội dung.

- Tag như 1.8.4, release-2026.12 hoặc stable có thể bị ghi đè nếu registry cho phép.
- Digest như SHA-256 được tính từ nội dung artifact và xác định nội dung cụ thể.
- Deployment record nên lưu cả tag dễ đọc và digest thực tế.
- Promotion cần xác minh digest ở registry đích khớp digest đã được phê duyệt.

Ví dụ, order-api:2.4.1 là nhãn release. Digest SHA-256 là định danh nội dung được deploy. Nếu tag bị ghi đè sau khi staging test, production có thể tải nội dung khác với nội dung đã kiểm tra nếu chỉ dựa trên tag.

Bảo vệ artifact bằng các kiểm soát:

- Bật immutable tag hoặc chính sách ngăn ghi đè nếu registry hỗ trợ.
- Hạn chế quyền push, delete và retag.
- Phân tách quyền build, promote và deploy.
- Bảo vệ registry bằng xác thực và audit.
- Lưu artifact đủ lâu để đáp ứng rollback và điều tra.
- Kiểm tra digest khi copy hoặc replicate giữa registry.
- Không build lại artifact dưới cùng version label sau khi phát hành.

Nếu cần sửa lỗi, phát hành version mới hoặc release candidate mới theo quy trình. Không âm thầm thay nội dung artifact đã được phê duyệt.

Release có thể gồm frontend, API, worker, chart và migration. Manifest cần liệt kê từng artifact với repository, version, digest và quan hệ tương thích. Nếu một worker được cập nhật riêng, cần biết release nào của API tương thích với worker đó và liệu rollback một thành phần có tạo ra version mismatch hay không.

## 7. SBOM, vulnerability và license evidence

Software Bill of Materials (SBOM) mô tả các thành phần phần mềm trong artifact, ví dụ thư viện trực tiếp/gián tiếp, version, package identifier và quan hệ phụ thuộc. SBOM hỗ trợ phân tích tác động khi một dependency có lỗ hổng mới được công bố.

SBOM phải được gắn với digest hoặc release artifact cụ thể. SBOM tạo từ source trước build có thể không phản ánh đầy đủ nội dung cuối nếu quá trình đóng gói thêm dependency, generated binary hoặc base image. Với container, cần xem xét cả package trong base image và layer ứng dụng.

Thông tin nên lưu: SBOM format/version, artifact digest, tool/version tạo SBOM, thời điểm, source revision, build run, kết quả validation, vị trí lưu và quyền truy cập.

Kết quả vulnerability scan cần ghi scanner version, database/signature version, thời điểm, phạm vi scan và finding. Một finding được chấp nhận tạm thời cần có mã finding, mức độ nghiêm trọng, artifact digest bị ảnh hưởng, lý do chấp nhận, đánh giá exploitability, biện pháp giảm thiểu, owner, người phê duyệt và thời hạn.

Không gắn nhãn scan passed nếu thực tế có finding bị ignore hoặc suppression mà không ghi lại. Chính sách severity threshold và exception do tổ chức quy định; release evidence phải phản ánh quyết định thực tế. Với license, lưu license scan report và danh sách ngoại lệ theo artifact.

## 8. Chữ ký artifact và xác minh provenance

Chữ ký số giúp xác minh artifact hoặc attestation đến từ một danh tính ký được tin cậy và nội dung chưa bị thay đổi sau khi ký. Chữ ký không tự chứng minh source an toàn hoặc test đầy đủ; nó chỉ xác minh quan hệ tin cậy đã được thiết lập giữa signer và nội dung được ký.

Quy trình ký và xác minh:

1. Build artifact trong pipeline được quản lý.
2. Tạo digest cho từng artifact.
3. Tạo provenance/attestation liên kết digest với source và build run.
4. Ký artifact hoặc attestation bằng identity/key được quản lý.
5. Lưu chữ ký, certificate/identity metadata và thời điểm.
6. Khi promote/deploy, xác minh digest, chữ ký, signer identity và policy.
7. Từ chối artifact không xác minh được hoặc không đáp ứng policy, trừ khi có ngoại lệ được phê duyệt.

Khóa ký release có quyền cao vì nó giúp artifact vượt qua policy xác minh. Lưu khóa trong KMS/HSM hoặc dịch vụ ký được quản lý khi phù hợp; giới hạn identity được phép ký; tách quyền build và ký nếu cần; audit mỗi lần ký và rotation; xác định cách xử lý khi key bị lộ hoặc certificate hết hạn; giữ lịch sử signer identity để xác minh release cũ.

Không chia sẻ private signing key trong repository, CI variable dạng plaintext hoặc máy cá nhân. Với keyless signing, cần kiểm tra OIDC identity, issuer, repository/workflow claim và trust policy.

## 9. Release manifest: hồ sơ liên kết trung tâm

Release manifest là bản ghi có cấu trúc mô tả nội dung của một release và bằng chứng liên quan. Nó giúp người vận hành bắt đầu từ release ID và lần theo toàn bộ chuỗi mà không phải tự ghép thông tin từ nhiều nơi.

| Nhóm | Trường gợi ý |
|---|---|
| Release identity | Release ID, version, created_at, owner |
| Source | Repository, commit SHA, tag, PR/MR và issue |
| Build | CI provider, pipeline ID, run ID, builder identity |
| Tests | Suite, result, report URI, test environment và skip/exception |
| Security | Scan report, SBOM, vulnerability exception và policy version |
| Artifact | Type, repository, tag, digest, signature và provenance |
| Configuration | Config revision, chart/manifest revision, parameter set reference |
| Deployment | Environment, deployment ID, actor, timestamp và rollout strategy |
| Approval | Reviewer, release approver, change record và decision |
| Rollback | Previous known-good release, artifact digest và compatibility notes |

Manifest nên được tạo tự động từ pipeline và deployment system khi có thể. Tránh nhập tay digest hoặc commit vì dễ sai. Nếu có trường được bổ sung thủ công, ghi actor và nguồn.

Ví dụ release manifest:

~~~yaml
release:
  id: "order-api-2.4.1"
  service: "order-api"
  created_at: "2026-12-01T10:00:00Z"
  owner: "Order Platform"
source:
  repository: "scm.example.internal/orders/order-api"
  commit: "0123456789abcdef0123456789abcdef01234567"
  tag: "v2.4.1"
  pull_request: "PR-1842"
build:
  pipeline: "release-build"
  run_id: "run-78421"
  builder_identity: "ci-release-builder"
  toolchain: "build-image-2026.11"
tests:
  - suite: "unit"
    result: "passed"
    report: "evidence/unit-run-78421"
  - suite: "integration"
    result: "passed"
    report: "evidence/integration-run-78421"
security:
  sbom: "evidence/sbom-order-api-2.4.1"
  image_scan: "evidence/image-scan-order-api-2.4.1"
  exceptions: []
artifact:
  type: "container-image"
  repository: "registry.example.internal/orders/order-api"
  tag: "2.4.1"
  digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  signature: "evidence/signature-order-api-2.4.1"
  provenance: "evidence/provenance-order-api-2.4.1"
deployment:
  - environment: "staging"
    deployment_id: "deploy-stg-551"
    artifact_digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    config_revision: "config-91ab"
    result: "verified"
rollback:
  previous_release: "order-api-2.4.0"
  previous_digest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  compatibility_review: "evidence/rollback-compatibility-2.4.1"
~~~

Các giá trị trong ví dụ là dữ liệu minh họa, không phải repository hoặc digest thực. Manifest thật cần tham chiếu đến hệ thống lưu trữ evidence có quyền truy cập phù hợp; không nhúng secret hoặc dữ liệu nhạy cảm.

## 10. Promotion giữa các môi trường

Promotion là đưa cùng release từ môi trường này sang môi trường khác sau khi các gate cần thiết đạt. Mục tiêu là bảo đảm production nhận đúng artifact đã được kiểm tra và phê duyệt.

Quy trình build once, promote many:

1. Chọn source revision đã được review.
2. Build artifact trong pipeline được quản lý.
3. Chạy test và scan theo policy.
4. Tạo digest, SBOM, provenance và signature.
5. Tạo release manifest.
6. Deploy artifact theo digest vào staging.
7. Chạy smoke, integration hoặc acceptance test phù hợp.
8. Approve promotion và triển khai chính digest đó vào production.
9. Xác minh runtime đang chạy digest đã phê duyệt.

Không build lại image chỉ để đổi tên tag khi promote. Nếu cần cấu hình theo môi trường, quản lý config revision riêng và ghi vào deployment record. Artifact có thể giống nhau trong khi endpoint, replica count, secret reference hoặc feature flag khác nhau.

Gate phát hành có thể kiểm tra required review, required test suites, vulnerability threshold/exception, SBOM/provenance/signature, artifact digest, staging deployment, smoke test, change window, approver và rollback target. Gate phải dựa trên evidence có định danh, không chỉ dựa vào tên job hoặc nhãn thủ công. Nếu report không truy cập được hoặc không khớp digest, cần xem đó là bằng chứng thiếu.

Deployment manifest nên dùng digest thay vì tag mutable khi nền tảng hỗ trợ. Sau deployment, truy vấn runtime hoặc platform inventory để xác minh image digest/package version thực tế. Với chart hoặc package, ghi version và checksum của package triển khai cùng các image digest được tham chiếu bên trong.

## 11. Liên kết cấu hình và thay đổi môi trường với release

Artifact không phải toàn bộ release. Cấu hình có thể làm thay đổi hành vi ứng dụng đáng kể mà không cần build binary mới.

Các thông tin cấu hình cần liên kết:

- Config repository revision hoặc config bundle digest.
- Helm chart/Kubernetes manifest revision.
- Feature flag snapshot hoặc version của flag configuration.
- Secret reference và version metadata, không lưu giá trị secret.
- Database schema version và migration ID.
- Runtime parameter set hoặc policy version.
- Infrastructure/platform version có ảnh hưởng tương thích.

Nếu production dùng cấu hình khác staging, ghi rõ khác biệt và lý do. Cấu hình cần được review, kiểm soát quyền và có cách khôi phục. Một artifact đã test có thể hoạt động khác khi production bật feature flag chưa được kiểm chứng.

Release có thể bao gồm migration schema. Cần liên kết migration ID, script checksum, trạng thái thực thi và schema version. Nếu migration không tương thích ngược, rollback artifact cũ có thể không chạy được với schema mới.

Áp dụng expand-and-contract khi có thể:

- Expand: thêm cấu trúc mới tương thích với phiên bản cũ.
- Deploy: triển khai ứng dụng có thể đọc/ghi theo giai đoạn chuyển tiếp.
- Migrate: backfill hoặc chuyển dữ liệu theo kế hoạch.
- Contract: loại bỏ cấu trúc cũ sau khi không còn phiên bản nào phụ thuộc.

Manifest nên ghi migration đã chạy, trạng thái và rollback/roll-forward strategy. Không chỉ ghi artifact version mà bỏ qua thay đổi dữ liệu.

## 12. Rollback cần truy vết được phiên bản đã biết tốt

Rollback an toàn cần biết artifact nào đã chạy trước đó, cấu hình nào đi kèm, migration nào đã áp dụng và các dependency có tương thích không. “Deploy lại tag cũ” chưa đủ nếu tag có thể thay đổi hoặc database schema đã tiến lên.

Known-good release là phiên bản đã được xác minh hoạt động trong điều kiện phù hợp và còn có thể triển khai lại. Hồ sơ nên có release ID, artifact digest, source revision, build provenance, test/scan evidence, config revision tương thích, schema/migration state, dependency/API compatibility, deployment history và runbook rollback.

Không mặc định phiên bản ngay trước đó là known-good. Phiên bản trước có thể đã có lỗi chưa phát hiện, không tương thích schema hoặc artifact đã bị xóa.

| Thành phần hiện tại | Thông tin cần có để rollback |
|---|---|
| Application image/package | Digest/version đã biết tốt và registry location |
| Helm/chart/config | Revision tương thích và giá trị môi trường cần phục hồi |
| Feature flags | Snapshot hoặc lịch sử thay đổi có thể đảo ngược |
| Database schema | Migration state, backward compatibility và phương án roll-forward |
| Message/event schema | Consumer/provider compatibility và xử lý message tồn đọng |
| External integration | API version, endpoint và credential reference |
| Infrastructure | IaC revision và kế hoạch tránh phá hủy dữ liệu |

Rollback không phải lúc nào cũng là đảo ngược database. Migration có thể không thể đảo ngược an toàn, đặc biệt khi dữ liệu đã được ghi theo schema mới hoặc bị biến đổi mất thông tin. Khi đó, phương án có thể là roll-forward bằng bản sửa tương thích, khôi phục dữ liệu từ backup hoặc chạy migration bù. Quyết định phải dựa trên trạng thái dữ liệu và business impact.

Release manifest cần chỉ ra rollback target và compatibility note. Nếu chưa xác định được phương án rollback, phải ghi rõ rủi ro và người có thẩm quyền chấp nhận trước khi phát hành.

## 13. Deployment record và xác minh runtime

Deployment record nối release manifest với môi trường và lần triển khai cụ thể. Nó cần cho biết ai triển khai, khi nào, bằng cách nào và kết quả ra sao.

Deployment record nên lưu deployment ID, release ID, environment, cluster/namespace/region, artifact digest thực tế, config revision, secret reference version nếu được phép ghi, deployment strategy, actor/service account, approval/change request, start/end timestamp, rollout status, smoke test và SLI trong cửa sổ quan sát.

Sau triển khai, so sánh release manifest với runtime inventory:

- Image digest thực tế có khớp không?
- Có pod/node nào còn chạy version cũ ngoài kế hoạch không?
- Có artifact lạ hoặc image tag không được phê duyệt không?
- Config revision có đúng không?
- Migration/schema version có tương thích không?
- Canary/blue-green route có trỏ đúng release không?

Deployment pipeline thành công chỉ chứng minh lệnh triển khai hoàn tất theo công cụ. Runtime verification mới xác nhận môi trường đang chạy nội dung nào.

## 14. Bảo vệ chuỗi cung ứng phát hành

Release traceability chỉ đáng tin khi hệ thống tạo và lưu evidence được bảo vệ. Nếu người không được phép có thể thay đổi pipeline, artifact, report hoặc manifest, chuỗi liên kết có thể bị giả mạo.

Các kiểm soát cần có:

- Bảo vệ branch và yêu cầu review cho pipeline definition.
- Runner/build environment được quản lý, cập nhật và phân quyền.
- Tách identity build, sign, promote và deploy theo mức rủi ro.
- Hạn chế push/delete/retag artifact.
- Ký artifact hoặc attestation và xác minh signer.
- Lưu evidence trong hệ thống có access control, audit và retention.
- Chống sửa hoặc ghi đè release manifest sau phê duyệt.
- Bảo vệ CI secret, token và credential; không đưa chúng vào log/provenance.
- Theo dõi thay đổi policy và suppression của scanner.

Một artifact có chữ ký hợp lệ vẫn có thể chứa lỗi hoặc lỗ hổng. Provenance cho biết artifact đến từ quy trình nào; test/scan evidence cho biết những kiểm tra nào đã được thực hiện. ORR cần cả hai cùng với runtime validation.

Retention của artifact và evidence cần đủ dài để hỗ trợ rollback, điều tra sự cố, audit và nghĩa vụ lưu trữ. Nếu artifact được giữ nhưng SBOM, signature hoặc test report bị xóa sớm, nhóm có thể không xác minh được bản cũ khi cần.

## 15. Ứng phó khi phát hiện artifact hoặc release không truy vết được

Nếu production đang chạy artifact không có source revision, digest, build provenance hoặc test evidence rõ ràng, cần đánh giá như một rủi ro release.

1. Ghi nhận môi trường, service, artifact/tag/digest và deployment ID.
2. Hạn chế thay đổi hoặc promotion tiếp theo cho đến khi xác định được nội dung.
3. Thu thập registry metadata, runtime image digest, CI run và deployment logs.
4. Đối chiếu artifact với source và build output có thể xác minh.
5. Kiểm tra chữ ký, provenance, SBOM và scan nếu có.
6. Đánh giá rủi ro bảo mật, dữ liệu và hành vi runtime.
7. Quyết định giữ, thay thế bằng artifact đã xác minh hoặc rollback theo quy trình.
8. Bổ sung manifest/evidence nếu có thể chứng minh nguồn gốc; không tự tạo bằng chứng hồi tố.
9. Khắc phục pipeline, registry permission hoặc retention đã tạo khoảng trống.

Không gắn commit gần đúng cho artifact chỉ vì version tag có vẻ tương ứng. Nếu không thể chứng minh source, hãy ghi rõ chưa xác định được và chuyển đến release/security owner.

## 16. Ví dụ: điều tra một bản phát hành lỗi

Sau khi deploy order-api phiên bản 2.4.1, tỷ lệ lỗi checkout tăng. Nhóm cần biết có thể rollback về 2.4.0 hay không.

**Truy vết source:** Release manifest cho biết 2.4.1 được tạo từ commit SHA cụ thể, liên kết PR đã được review và issue thay đổi logic tính phí. Nhóm kiểm tra merge commit thực tế và xác nhận pipeline run dùng đúng SHA.

**Truy vết kiểm tra:** Unit và integration test pass trên build run. Performance smoke test có report và workload profile. Image scan phát hiện một finding mức trung bình đã được chấp nhận có thời hạn. SBOM gắn với digest image. Nhóm xác nhận không có test bắt buộc nào bị skip.

**Truy vết artifact:** Registry cho biết image 2.4.1 có digest cụ thể. Signature và provenance xác nhận artifact được build bởi release builder. Staging deployment record và production deployment record cùng tham chiếu digest đó.

**Đánh giá rollback:** Manifest của 2.4.0 chỉ ra digest đã biết tốt, config revision và schema version. Nhóm kiểm tra migration của 2.4.1 là additive và tương thích ngược, nên có thể triển khai lại image 2.4.0 trong khi giữ schema hiện tại. Nếu migration đã xóa hoặc biến đổi dữ liệu không tương thích, cần chọn roll-forward hoặc phương án dữ liệu riêng.

**Bằng chứng sau rollback:** Deployment record ghi digest 2.4.0, smoke test checkout, SLI và thời điểm kết thúc rollout. Runtime inventory xác nhận không còn instance chạy digest 2.4.1 ngoài phạm vi điều tra.

Ví dụ cho thấy traceability rút ngắn thời gian ra quyết định. Nhóm biết chính xác nội dung đang chạy, kiểm tra nào đã thực hiện và rollback target có tương thích với schema hay không.

## 17. Bằng chứng cần có trong Operational Readiness Review

ORR cần kiểm tra khả năng truy vết từ source đến runtime và từ runtime quay lại known-good release. Bằng chứng phải đúng revision, digest, môi trường và thời điểm.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| Source identity | Repository, commit SHA, tag và submodule revision | Có xác định được source tạo ra release không? |
| Change review | PR/MR, reviewer, approval, merge record | Thay đổi đã được review theo quy trình chưa? |
| Build provenance | Builder, pipeline/run ID, toolchain và dependency version | Artifact được tạo trong môi trường đáng tin cậy nào? |
| Test evidence | Suite, result, report, skip/retry và artifact mapping | Test có gắn với đúng source/artifact không? |
| Security evidence | SBOM, image scan, SCA/SAST, exception và policy version | Finding có được xử lý hoặc chấp nhận có thời hạn không? |
| Artifact identity | Registry, tag, digest, signature và immutability policy | Có thể xác định nội dung thực tế và ngăn ghi đè không? |
| Release manifest | Danh sách artifact, config, migration và evidence reference | Có một hồ sơ release đầy đủ và có thể kiểm tra không? |
| Promotion | Staging/prod deployment record và digest comparison | Production có chạy đúng artifact đã kiểm tra không? |
| Runtime verification | Inventory, rollout status, config revision và smoke test | Runtime có khớp release manifest không? |
| Rollback | Known-good release, digest, schema/config compatibility | Có thể tìm và triển khai lại phiên bản đã biết tốt không? |
| Retention | Registry, report, manifest và deployment history retention | Evidence có còn khi cần điều tra hoặc rollback không? |
| Access/audit | CI, registry, signer, deploy permission và audit log | Ai có thể build, ký, promote, deploy hoặc thay evidence? |

Trước khi bàn giao release process, cần chứng minh:

- Mỗi release có source revision và change review xác định.
- Build run và toolchain có định danh, có thể truy xuất.
- Test result chỉ rõ suite, trạng thái và source/artifact được kiểm tra.
- Test skip, retry, flaky result và exception được ghi nhận.
- Artifact có digest bất biến hoặc cơ chế xác minh nội dung tương đương.
- SBOM, scan, provenance và signature được liên kết theo chính sách.
- Release manifest liệt kê artifact, config và migration.
- Promotion sử dụng đúng artifact đã được phê duyệt.
- Deployment record và runtime inventory xác minh digest thực tế.
- Known-good release có thể tìm lại và có compatibility notes.
- Evidence được lưu đủ lâu, có quyền truy cập và audit phù hợp.
- Owner và runbook có thể truy vết, tái triển khai hoặc rollback.

Nếu một artifact đang chạy không thể liên kết với source/build/test evidence, ghi nhận là khoảng trống readiness. Không đánh dấu đạt chỉ dựa trên version string hoặc nhãn release.

## 18. Runbook truy vết release khi có sự cố

Khi cần điều tra hoặc rollback, người trực nên bắt đầu từ deployment record và lần ngược về release manifest.

1. Xác định service, environment, deployment ID và thời điểm bắt đầu lỗi.
2. Lấy release ID, artifact tag và digest thực tế từ runtime.
3. Đối chiếu digest với registry và release manifest.
4. Truy xuất source commit, PR/MR, build run và provenance.
5. Xem test, scan, SBOM, exception và approval.
6. So sánh release hiện tại với known-good release.
7. Kiểm tra config revision, feature flag, schema/migration và dependency compatibility.
8. Chọn rollback hoặc roll-forward theo runbook và quyền phê duyệt.
9. Xác minh digest sau triển khai, smoke test và SLI.
10. Lưu incident timeline, release mapping và quyết định cuối.

Nếu digest runtime không khớp manifest, dừng promotion tiếp theo và escalate đến release/security owner. Không thay manifest để làm cho record khớp với runtime mà chưa điều tra nguồn gốc.

## 19. Những sai lầm thường gặp

**Chỉ lưu version tag.** Tag có thể bị ghi đè và không xác định duy nhất nội dung. Lưu digest và xác minh khi deploy.

**Dùng branch name thay commit SHA.** Branch di chuyển theo thời gian. Ghi SHA thực tế được build.

**Cho rằng pipeline xanh nghĩa là release đã được kiểm tra đầy đủ.** Có thể một số stage bị skip hoặc report thuộc source khác. Lưu suite, trạng thái và đối tượng kiểm tra.

**Build lại khi promote.** Artifact ở production có thể khác artifact đã test. Build một lần và promote cùng digest nếu quy trình cho phép.

**Không gắn scan với digest.** Scan report cũ không chứng minh artifact hiện tại không có lỗ hổng. Lưu digest và scanner/database version.

**SBOM không khớp image cuối.** SBOM source có thể bỏ qua base image hoặc dependency được thêm khi đóng gói. Tạo và kiểm tra SBOM cho artifact cuối.

**Chữ ký được xem như bằng chứng chất lượng.** Chữ ký xác minh nguồn ký và tính toàn vẹn, không chứng minh phần mềm không có lỗi. Kết hợp test, scan và runtime validation.

**Không giữ release manifest và report cũ.** Khi incident xảy ra, artifact có thể còn nhưng bằng chứng đã bị xóa. Đặt retention đồng bộ với rollback và điều tra.

**Rollback chỉ đổi image tag.** Config, schema, message và external dependency có thể không tương thích. Kiểm tra toàn bộ release state trước khi quay lui.

**Sửa hồ sơ sau sự cố để hợp thức hóa artifact.** Không tạo liên kết source hoặc test giả định. Ghi rõ phần không thể xác minh và xử lý như một finding.

## 20. Checklist kết thúc đánh giá

Trước khi ORR xác nhận khả năng truy vết release, hãy kiểm tra:

- Source repository, commit SHA, PR/MR và approval được liên kết.
- Build pipeline/run, builder identity và toolchain version được ghi lại.
- Mỗi test report chỉ rõ suite, trạng thái, thời điểm và source/artifact target.
- Test retry, skip, flaky result và exception không bị che giấu.
- Artifact có repository, tag và digest được xác minh.
- SBOM, vulnerability scan, license evidence, provenance và signature gắn với đúng digest.
- Registry có quyền push/delete/retag phù hợp và chính sách immutability.
- Release manifest liệt kê mọi artifact, config revision và migration liên quan.
- Staging và production promote cùng artifact digest đã được phê duyệt.
- Runtime inventory xác nhận nội dung thực tế sau deploy.
- Known-good release và rollback compatibility được xác định.
- Evidence, artifact và deployment history có retention phù hợp.
- Runbook chỉ ra cách truy vết source, test, artifact và rollback.
- Mọi khoảng trống có owner, thời hạn và quyết định chấp nhận đúng thẩm quyền.

Release traceability giúp nhóm hiểu chính xác điều gì đang chạy và vì sao phiên bản đó được phép phát hành. Khi source, review, test, provenance, artifact, cấu hình và deployment được liên kết bằng định danh ổn định, việc điều tra, xác minh và rollback trở nên nhanh hơn, có căn cứ hơn và ít phụ thuộc vào trí nhớ của người trực.
