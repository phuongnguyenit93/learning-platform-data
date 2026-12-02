# Thiết kế luồng snapshot, ứng viên phát hành và release

## 1. Bài toán quản lý vòng đời artifact

Một pipeline build có thể tạo artifact nhiều lần trong ngày. Có bản phục vụ tích hợp liên tục, bản thử nghiệm cho QA, bản ứng viên phát hành và bản chính thức được ứng dụng production sử dụng. Nếu tất cả được đẩy vào cùng một repository hoặc ghi đè cùng một version, người vận hành khó trả lời các câu hỏi quan trọng:

- Bản nào được tạo từ commit và build nào?
- Artifact nào đã qua kiểm thử, security scan và phê duyệt?
- QA đang kiểm tra đúng bytes sẽ được đưa ra production hay một bản build khác?
- Ai được phép thay đổi artifact sau khi release?
- Khi ứng viên phát hành không đạt, cần loại bỏ những component nào?
- Sau khi release, làm thế nào để tái tạo đúng artifact và xác minh tính toàn vẹn?

Trong **Sonatype Nexus Repository**, có thể tổ chức vòng đời artifact bằng hosted repository riêng cho snapshot và release; group repository cung cấp endpoint đọc ổn định cho từng giai đoạn; CI/CD điều phối build, kiểm tra và publish; còn Staging/Build Promotion có thể hỗ trợ tagging, chuyển component giữa các hosted repository và loại bỏ ứng viên không đạt nếu license của Nexus cho phép.

Bài học thuộc chương **Quản lý phát hành**, trong module vận hành Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành. Trọng tâm là thiết kế luồng snapshot, ứng viên phát hành (release candidate/RC) và release, giữ nguyên tính bất biến của bản phát hành, quản lý promotion và xử lý rollback.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt snapshot, release candidate và release chính thức.
2. Chọn hosted repository và version policy phù hợp với từng giai đoạn.
3. Thiết kế group repository làm endpoint đọc theo lifecycle.
4. Tổ chức build ID, component tag, release manifest và metadata để truy vết.
5. Xây quality gate trước khi promote artifact.
6. Dùng Staging/Build Promotion khi entitlement hỗ trợ, hoặc điều phối luồng publish bằng CI theo khả năng của edition.
7. Bảo vệ release khỏi redeploy, xử lý ứng viên thất bại và lập kế hoạch rollback.

> **Phạm vi:** Ví dụ lấy Maven làm định dạng minh họa, sau đó mở rộng sang npm và Docker. Tên repository chỉ là ví dụ; phải thay bằng ID thực tế. Nexus Staging/Build Promotion là tính năng yêu cầu entitlement được cấp phép trong các edition Sonatype công bố. Không giả định mọi deployment đều có tính năng này. Luôn kiểm tra license, phiên bản và API Reference của instance.

## 2. Phân biệt snapshot, release candidate và release

Ba trạng thái này thể hiện ba mức độ ổn định và bằng chứng kiểm thử khác nhau.

| Trạng thái | Mục đích | Ví dụ version Maven | Quy tắc quan trọng |
|---|---|---|---|
| Snapshot | Bản build liên tục trong quá trình phát triển | 2.7.0-SNAPSHOT | Có thể được publish lại theo policy snapshot; không dùng làm release chính thức |
| Release candidate (RC) | Bản gần hoàn chỉnh để kiểm thử và phê duyệt | 2.7.0-rc.1 hoặc build tag rc-1 | Phải nhận diện được chính xác source/build và bytes được kiểm thử |
| Release | Bản chính thức cho consumer | 2.7.0 | Bất biến; không thay nội dung cùng version sau khi phát hành |

### 2.1. Snapshot

Snapshot phản ánh trạng thái phát triển chưa đóng băng. Với Maven, version kết thúc bằng -SNAPSHOT được Maven coi là snapshot. Khi deploy, Maven repository có thể lưu timestamped snapshot và metadata trỏ tới bản mới nhất. Do đó cùng tọa độ 2.7.0-SNAPSHOT có thể phân giải đến một build khác theo thời điểm.

Dùng snapshot để:
- Tích hợp giữa các module đang phát triển.
- Test nightly hoặc branch build.
- Cho QA nội bộ nhận bản mới liên tục.
- Phát hiện lỗi sớm trước khi đóng băng release.

Không nên dùng snapshot cho production dependency hoặc làm bằng chứng duy nhất về artifact đã được phê duyệt. Khi cần tái hiện một build cụ thể, lưu build ID, timestamped version, checksum và source revision.

### 2.2. Release candidate

RC là ứng viên được tạo từ source revision đã chọn để chạy kiểm thử cuối. Có thể phát hành nhiều ứng viên như 2.7.0-rc.1, 2.7.0-rc.2 nếu phát hiện lỗi và cần build lại.

Mỗi RC phải có danh tính riêng:
- Version/package identifier hoặc build identifier duy nhất.
- Commit SHA/tag nguồn.
- Pipeline/build number.
- Danh sách dependency và toolchain.
- Checksum của từng asset.
- Kết quả test, scan và phê duyệt.
- Tham chiếu tới release manifest.

Không ghi đè rc.1 bằng bytes từ lần build khác. Nếu phải build lại, tạo rc.2 hoặc một build identity mới. Nhờ vậy QA biết chính xác ứng viên nào đã được kiểm tra.

### 2.3. Release chính thức

Release được cấp version ổn định, ví dụ 2.7.0. Khi phát hành, artifact, metadata và checksum phải được cố định. Nếu phát hiện lỗi sau phát hành, phát hành version mới (2.7.1) hoặc sử dụng cơ chế rollback deployment về version cũ. Không sửa bytes của 2.7.0 trong repository để “chữa nóng”.

Release nên có:
- Version ổn định và unique.
- Source tag/commit bất biến.
- Build provenance và checksum.
- Báo cáo kiểm thử/security phù hợp.
- Người hoặc hệ thống phê duyệt.
- Thời gian phát hành và release notes.
- Liên kết tới component/asset trong Nexus.

## 3. Thiết kế repository theo lifecycle

Không nhất thiết tạo một repository cho mỗi build. Một tập repository cố định, kết hợp group và tag, giúp endpoint ổn định và tránh tích tụ hàng trăm repository ngắn hạn.

Ví dụ Maven:

| Repository ID | Type | Version policy | Mục đích |
|---|---|---|---|
| maven-central-proxy | Proxy | Mixed | Cache dependency từ Maven Central |
| maven-snapshots | Hosted | Snapshot | Artifact phát triển/nightly |
| maven-incoming | Hosted | Mixed hoặc policy phù hợp format | Nhận artifact mới để kiểm tra |
| maven-rc | Hosted | Release-compatible/Mixed tùy cấu hình | Lưu RC đã định danh |
| maven-releases | Hosted | Release | Artifact production đã được duyệt |
| maven-dev-group | Group | — | Endpoint đọc cho developer/build |
| maven-qa-group | Group | — | Endpoint đọc cho QA |
| maven-prod-group | Group | — | Endpoint đọc cho consumer production |

Cấu hình version policy cần tương thích format và phiên bản Nexus. Với Maven, repository maven-snapshots nên có Snapshot policy; maven-releases nên có Release policy. Repository incoming hoặc rc có thể dùng Mixed nếu cần nhận cả version thử nghiệm không có hậu tố -SNAPSHOT, nhưng cần cân nhắc đúng quy tắc format và cách promotion. Không chọn version policy chỉ dựa vào tên repository.

### 3.1. Hosted, proxy và group trong workflow

- **Hosted** là nơi Nexus lưu artifact do tổ chức publish.
- **Proxy** lấy và cache dependency từ remote repository.
- **Group** hợp nhất hosted/proxy member thành endpoint đọc chung.

Group không phải kho promotion. Khi thêm member vào group, consumer có thể thấy artifact qua endpoint group nhưng artifact vẫn thuộc hosted member. Muốn chuyển artifact từ stage này sang stage khác phải dùng chức năng promotion/copy/move phù hợp hoặc publish theo workflow đã thiết kế.

### 3.2. Tổ chức endpoint ổn định

Ví dụ:
- Developer dùng maven-dev-group để resolve snapshot và dependency.
- QA dùng maven-qa-group để resolve ứng viên đã sẵn sàng kiểm thử.
- Production build/deployment chỉ dùng maven-prod-group hoặc release endpoint đã phê duyệt.

Giữ URL endpoint ổn định, thay thành phần của group khi lifecycle thay đổi theo policy. Không để consumer production dùng group có maven-snapshots hoặc maven-incoming làm member.

~~~mermaid
flowchart TD
    DEV["Developer / CI build"] --> DEVGRP["maven-dev-group"]
    DEVGRP --> SNAP["maven-snapshots"]
    DEVGRP --> CENTRAL["maven-central-proxy"]
    DEV --> IN["maven-incoming"]
    IN --> QA["maven-qa-group"]
    QA --> RC["maven-rc"]
    QA --> CENTRAL
    RC --> TEST["QA / security / acceptance gates"]
    TEST -->|"approved"| REL["maven-releases"]
    REL --> PROD["maven-prod-group"]
    PROD --> DEPLOY["Production consumers"]
~~~

Sơ đồ mô tả logic lifecycle. Tùy edition, promotion có thể di chuyển component giữa hosted repository; group chỉ thể hiện endpoint đọc và không tự động sao chép artifact.

## 4. Luồng snapshot cho phát triển liên tục

### 4.1. Publish snapshot

Khi developer merge thay đổi vào branch phát triển:
1. CI checkout source revision.
2. Cài dependency qua group endpoint đã cấu hình.
3. Chạy compile, unit test và kiểm tra chất lượng.
4. Tạo version snapshot có quy tắc.
5. Deploy vào hosted snapshot repository.
6. Lưu build ID, commit SHA, checksum và kết quả pipeline.

Ví dụ pom.xml:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.com/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Maven chọn repository theo version. Credential nằm trong settings.xml, server ID phải khớp nexus-releases và nexus-snapshots; không ghi password/token trực tiếp trong POM.

### 4.2. Snapshot metadata và tính tái lập

Maven snapshot có thể tạo các file timestamped và maven-metadata.xml để client xác định snapshot mới nhất. Việc deploy lại cùng version snapshot có thể cập nhật metadata. Do đó:
- CI nên lưu build number và timestamped artifact identifier.
- Không dùng LATEST/SNAPSHOT làm khóa triển khai production.
- Nếu kiểm thử yêu cầu chính xác snapshot, tải theo timestamp/build identity hoặc lưu checksum/asset path.
- Không cleanup snapshot đang được môi trường tích hợp sử dụng.

### 4.3. Chính sách snapshot

Một baseline có thể áp dụng:
- Chỉ branch development và nightly được publish snapshot.
- Snapshot chỉ được đọc bởi developer/CI/QA nội bộ.
- Không cho anonymous truy cập nếu snapshot chứa code nội bộ.
- Cleanup dựa trên tuổi và lần download cuối, nhưng giữ đủ số bản phục vụ điều tra.
- Có thể tách snapshot theo team/project nếu ranh giới quyền hoặc tốc độ cleanup khác nhau.

Ví dụ chính sách minh họa, cần hiệu chỉnh theo nhịp build:

| Loại snapshot | Giữ lại gợi ý | Dùng cho |
|---|---|---|
| Pull request tạm | Vài ngày | CI kiểm tra nhánh |
| Nightly | 1–2 tuần | Integration test |
| Snapshot branch đang hoạt động | Vài tuần | Team development |
| Snapshot phục vụ incident | Theo ticket/hold | Điều tra và tái hiện |

Đây là khuyến nghị vận hành, không phải giá trị mặc định Nexus. Hãy xác định retention bằng consumer và yêu cầu audit thực tế.

## 5. Luồng release candidate

### 5.1. Bắt đầu release train

Khi team quyết định phát hành 2.7.0:
1. Chốt phạm vi tính năng và source branch.
2. Tạo source tag bất biến, ví dụ v2.7.0-rc.1.
3. CI build từ tag/commit cụ thể.
4. Chọn dependency policy: release dependency, không kéo snapshot ngoài danh sách ngoại lệ.
5. Publish artifact RC với version/package identity riêng.
6. Tạo release manifest ghi commit, pipeline run, artifact coordinates, checksum và dependency.
7. Bắt đầu các gate kiểm thử.

Không build lại cùng version RC sau khi thay source. Mỗi lần build khác bytes phải có RC/build identity khác.

### 5.2. Quality gates

| Gate | Bằng chứng cần lưu | Điều kiện đạt |
|---|---|---|
| Unit/integration tests | Test report, test run ID | Tất cả test bắt buộc pass |
| Package validation | Metadata/POM/manifest, layout | Consumer resolve được |
| Dependency/security scan | Scan report, policy result | Không vi phạm mức chặn |
| License/compliance | License inventory/approval | Tuân thủ policy |
| Functional/UAT | QA report và sign-off | Scenario quan trọng đạt |
| Compatibility | Matrix OS/runtime/client | Nền tảng hỗ trợ pass |
| Integrity | SHA-256/digest, signature | Artifact khớp build output |
| Release approval | Người/phê duyệt, timestamp | Được phép promote |
| Documentation | Release notes, migration notes | Đã hoàn thiện |

Không đánh đồng một build xanh với release approved. Các gate có thể chạy song song nhưng quyết định promotion chỉ diễn ra khi đủ bằng chứng bắt buộc.

### 5.3. Manifest của ứng viên

Ví dụ manifest JSON tối giản:

~~~json
{
  "release": "2.7.0",
  "candidate": "rc.1",
  "source": {
    "repository": "payments-api",
    "commit": "9f3c2d7a...",
    "tag": "v2.7.0-rc.1"
  },
  "build": {
    "pipeline": "payments-release",
    "run": "build-1842",
    "createdAt": "2026-11-30T02:15:00Z"
  },
  "artifacts": [
    {
      "repository": "maven-rc",
      "groupId": "com.acme.payments",
      "artifactId": "payments-api",
      "version": "2.7.0-rc.1",
      "sha256": "replace-with-real-digest"
    }
  ],
  "gates": {
    "tests": "passed",
    "security": "passed",
    "approval": "pending"
  }
}
~~~

Digest trong ví dụ là placeholder, không phải checksum thật. Manifest hoàn chỉnh có thể chứa mọi module, classifier, container image digest, dependency lockfile, SBOM, provenance và link tới báo cáo. Không đưa secret hay token vào manifest.

### 5.4. Từ chối RC

Nếu một gate thất bại:
- Đánh dấu RC là rejected/failed trong hệ thống CI/release record.
- Không promote RC.
- Lưu log/report theo retention của incident hoặc release.
- Sửa source, tăng candidate/build identity.
- Build RC tiếp theo và chạy lại các gate liên quan.
- Dọn ứng viên thất bại theo cleanup policy sau thời gian hold.

Không sửa asset của RC đã được QA kiểm tra để biến nó thành bản mới.

## 6. Promotion bằng Nexus Staging/Build Promotion

### 6.1. Điều kiện license và capability

Sonatype mô tả Staging/Build Promotion là tính năng chỉ có trong các Nexus Repository entitlement được cấp phép, như Nexus Repository Pro/Pro+, Enterprise Sonatype Cloud và các deployment self-hosted tương ứng. Cần kiểm tra entitlement instance trước khi thiết kế pipeline phụ thuộc API này.

Khi có Staging, Nexus cung cấp các building block:
- Hosted repository làm nơi nhận và lưu component.
- Component tags để đánh dấu một tập artifact thuộc cùng build.
- REST endpoints để move/promote hoặc delete component theo tag.
- CI/CD bên ngoài thực hiện quyết định quality gate và gọi API.

Staging/Build Promotion không có nghĩa toàn bộ quy trình QA/approval tự động được quyết định bên trong Nexus. Pipeline vẫn là bộ điều phối gate và bằng chứng.

### 6.2. Tag một build

Khi CI upload nhiều component, cần gắn chung một tag định danh build:
- Project/job ID.
- Pipeline run/build number.
- Release candidate ID.
- Source commit.

Ví dụ:
~~~text
payments-api-build-1842
payments-api-v2.7.0-rc.1
~~~

Một tag phải xác định một tập component rõ ràng. Tránh tái sử dụng tag cho các build khác hoặc gắn một tag release vào component không thuộc cùng source revision.

### 6.3. Promote từ incoming sang QA rồi release

Luồng ví dụ:
1. Upload component vào maven-incoming.
2. Gắn tag build cho toàn bộ component của lần chạy.
3. CI kiểm tra component list và manifest.
4. Gọi staging API để move/promote component mang tag sang maven-rc hoặc repository QA.
5. QA và security kiểm thử artifact tại stage đó.
6. Sau approval, gọi API move/promote tag tới maven-releases.
7. Ghi lại response, build tag, source/target repository và approver.

Không chép endpoint hoặc payload từ bài hướng dẫn khác mà chưa kiểm tra Swagger/OpenAPI của Nexus version đang chạy. Tên route và request schema cần lấy trực tiếp từ API Reference của instance. Sonatype cung cấp các REST endpoint cho tag, move/promote và delete trong Staging API.

### 6.4. Move, copy và group endpoint

Promotion trong Staging có thể di chuyển component giữa hosted repository; artifact không nhất thiết bị nhân bản thành nhiều bản vật lý. Hành vi cụ thể phụ thuộc operation/version và repository/blob store. Đọc API response và staging documentation trước khi thiết kế audit/rollback.

Group repository chỉ làm endpoint đọc hợp nhất. Thêm hosted repository vào group QA không đồng nghĩa đã promote component từ incoming. Đảm bảo operation đã chuyển component vào hosted target mong muốn trước khi công bố group cho consumer.

### 6.5. Không có Staging entitlement

Nếu instance không có feature Staging/Build Promotion:
- Dùng CI/CD làm bộ điều phối lifecycle.
- Publish RC vào hosted repository riêng bằng client/Components API được hỗ trợ.
- Quality gate và manifest ở pipeline/release system.
- Sau approval, publish đúng artifact đã kiểm tra vào release repository theo cách được hỗ trợ.
- Xác minh checksum của artifact đích khớp RC đã phê duyệt.
- Giữ quyền write release chỉ cho publisher job protected.

Không giả lập move/promotion bằng script copy tùy tiện rồi tuyên bố tương đương Staging API. Phải xác minh metadata, component completeness, classifier, manifest và checksum. Nếu dùng copy, coi đó là một publish operation mới có bằng chứng đối chiếu.

## 7. Release chính thức và tính bất biến

### 7.1. Maven release repository

Hosted repository release nên đặt Deployment Policy là **Disable redeploy**. Sonatype mô tả đây là mặc định: client chỉ deploy một lần cho một component; deployment lặp lại cùng component sẽ bị từ chối. Allow redeploy cho phép ghi đè cùng component và chỉ nên dùng khi quy trình thật sự yêu cầu, có kiểm soát.

Release job cần:
- Version không có -SNAPSHOT.
- Tọa độ chưa tồn tại trong release repo.
- Đủ quality gates và approval.
- Artifact checksum khớp RC đã phê duyệt.
- Publisher identity chỉ ghi đúng hosted release.
- Release manifest, notes và provenance được lưu.

### 7.2. Versioning theo ecosystem

| Ecosystem | Snapshot/development | Candidate | Release |
|---|---|---|---|
| Maven | 2.7.0-SNAPSHOT | 2.7.0-rc.1 hoặc version pre-release theo convention | 2.7.0 |
| npm | 2.7.0-dev.<build> | 2.7.0-rc.1 | 2.7.0 |
| NuGet | 2.7.0-ci.<build> | 2.7.0-rc.1 | 2.7.0 |
| Python | 2.7.0.devN | 2.7.0rc1 | 2.7.0 |
| Docker | Tag build/commit | Tag candidate | Tag release + immutable digest |

Cú pháp version hợp lệ và thứ tự so sánh phụ thuộc chuẩn từng ecosystem. Không bê nguyên format Maven sang npm/NuGet/Python. Release version không được tái sử dụng cho nội dung khác.

### 7.3. Docker tag và digest

Docker tag như 2.7.0, 2.7.0-rc.1 là tên tham chiếu dễ đọc; image content được định danh chắc chắn hơn bằng manifest digest. Trong release manifest, lưu registry/repository, image name, tag candidate/release, manifest digest SHA-256 và platform/architecture manifest nếu dùng multi-arch image.

Nếu promote image bằng cách retag hoặc copy, kiểm tra digest nguồn và đích. Tag có thể thay đổi để trỏ đến digest khác; consumer production nên pin digest khi yêu cầu tính tái lập cao.

### 7.4. Không sửa release đã phát hành

Nếu lỗi được phát hiện sau release:
- Tạo patch version mới.
- Publish artifact mới theo pipeline đầy đủ.
- Cập nhật deployment manifest/rollout.
- Ghi nhận quan hệ supersedes/fixes trong release notes.
- Giữ artifact cũ để phục vụ rollback/điều tra theo retention policy.

Đừng upload bytes mới lên coordinates/version hiện tại bằng Allow redeploy để che lỗi release.

## 8. Group repository và khả năng nhìn thấy artifact theo stage

Group repository giúp giới hạn tập component mà từng nhóm consumer nhìn thấy qua endpoint:
- maven-dev-group: snapshot + proxy public dependencies.
- maven-qa-group: RC/QA hosted + proxy dependencies.
- maven-prod-group: release hosted + proxy dependencies đã duyệt.

Điều này tạo ranh giới phân phối theo lifecycle. Tuy nhiên, quyền đọc group có thể cho phép đọc member thông qua group endpoint. Không đưa repository private hoặc snapshot nhạy cảm vào group rộng hơn phạm vi được phép.

Khi thêm/bỏ member:
1. Kiểm tra consumer nào đang dùng group.
2. Đánh giá thay đổi có làm xuất hiện hoặc biến mất version với cùng tọa độ không.
3. Xem xét cache client/package manager.
4. Kiểm tra quyền group và nested group.
5. Thông báo thay đổi nếu ảnh hưởng dependency resolution.
6. Sau chỉnh sửa, test một account đại diện cho từng nhóm consumer.

Group membership có thể thay đổi nội dung nhìn thấy mà không đổi URL. Vì vậy quản lý group là một phần của release governance; thay đổi member production cần được review.

## 9. Approval, audit và trách nhiệm

### 9.1. Tách vai trò

| Vai trò | Trách nhiệm | Quyền nên có |
|---|---|---|
| Build service | Tạo snapshot/incoming | Add vào dev/incoming |
| Release candidate publisher | Upload RC | Add vào RC repository |
| QA | Kiểm thử và ký kết quả | Read RC, không có quyền overwrite |
| Security/compliance | Scan và duyệt policy | Read artifact/metadata, cập nhật kết quả scan ở hệ thống tương ứng |
| Release approver | Chấp thuận production release | Approval trong CI/release workflow |
| Release publisher | Promote hoặc publish release | Quyền ghi hẹp vào maven-releases / staging API cần thiết |
| Nexus administrator | Cấu hình repository, role, cleanup | Quyền quản trị được giới hạn và audit |

Không cấp quyền ghi release cho mọi developer hoặc job pull request. Người phê duyệt và service identity thực hiện publish nên có ranh giới trách nhiệm rõ ràng.

### 9.2. Audit record

Mỗi release cần lưu release version và candidate version được chọn; source commit/tag; pipeline run/build ID; repository nguồn/đích; component tag nếu dùng Staging; danh sách coordinates/assets hoặc image digests; SHA-256/checksum trước và sau promotion/copy; kết quả từng quality gate; người phê duyệt và thời gian; thời gian promote/publish; release notes và deployment reference.

Không lưu credential/token. Không chỉ dựa vào tên tag; manifest và digest cung cấp bằng chứng liên kết giữa source, build và component.

## 10. Cleanup và retention theo lifecycle

Cleanup cần theo stage, không áp dụng một retention rule chung cho mọi repository.

| Repository | Mục tiêu cleanup | Cần giữ lại |
|---|---|---|
| Snapshots | Xóa bản cũ/ít dùng | Snapshot đang được CI/QA tham chiếu |
| Incoming | Dọn build không được promote sau thời gian hold | Build đang chờ test/điều tra |
| RC | Dọn rejected/expired candidate | RC đang QA hoặc chờ release approval |
| Releases | Retention dài theo policy/audit | Version production được consumer dùng và cần rollback |
| Proxy | Dọn cache không còn sử dụng theo chính sách | Dependency còn được build cần hoặc phục vụ tái lập |

Nexus Cleanup Policies được administrator tạo, gán vào repository và chạy bằng Cleanup Task; policy/task không tự cấu hình mặc định. Criteria có thể xét component age, last download/usage và release type tùy format. Với Maven, -SNAPSHOT được nhận diện là prerelease theo hướng dẫn cleanup của Sonatype.

Trước khi schedule cleanup:
1. Preview danh sách component sẽ bị xóa nếu phiên bản/UI hỗ trợ.
2. Kiểm tra không xóa snapshot đang phục vụ branch/release.
3. Giữ lại RC đang mở hoặc gắn release hold.
4. Không dùng policy prerelease để xóa nhầm version candidate mà tổ chức cần giữ.
5. Kiểm tra lịch backup và retention/audit.
6. Thử trên repository staging/test trước.

Nexus Repository 3.95+ bổ sung tùy chọn gán policy cho repository cụ thể và giữ số phiên bản mới nhất trong New UI theo tài liệu hiện hành. Phiên bản cũ có thể không có trường tương ứng; thiết kế policy theo tính năng thực có của instance.

## 11. Rollback và xử lý release thất bại

### 11.1. RC thất bại trước production

Nếu RC không đạt:
- Không promote.
- Mark build/tag là rejected trong release record.
- Giữ log và report theo thời gian hold.
- Nếu không cần điều tra nữa, xóa component theo Staging API hoặc cleanup policy phù hợp.
- Tạo RC mới từ source sửa lỗi, version candidate mới.

### 11.2. Promotion nhầm repository

Nếu component vừa chuyển nhầm sang stage:
1. Dừng pipeline downstream/deployment đang tiêu thụ artifact đó.
2. Xác định component IDs, coordinates và tag bị ảnh hưởng.
3. Kiểm tra operation là move hay copy.
4. Dùng operation/API được hỗ trợ để đưa component về trạng thái phù hợp hoặc loại bỏ bản sai theo runbook.
5. Xác minh group membership không còn expose artifact ngoài ý muốn.
6. Ghi audit/change event và chạy lại gate.

Không tự xóa blob store/file trên filesystem. Thao tác trực tiếp vào storage có thể làm hỏng database/blob references.

### 11.3. Release production có lỗi

Ưu tiên rollback ở lớp deployment về version/digest đã phát hành trước đó. Nếu cần sửa:
- Tạo patch release version mới.
- Chạy lại build/test/scan/approval.
- Publish immutable artifact.
- Cập nhật production deployment.
- Ghi release incident và mapping version bị thay thế.

Giữ artifact release cũ trong thời hạn cần thiết để rollback và điều tra; chỉ xóa theo retention policy đã được owner phê duyệt.

## 12. Lab: thiết kế pipeline từ snapshot tới release

### Điều kiện

- Nexus staging hoặc môi trường lab được phép.
- Có hosted Maven snapshot, incoming/RC và release repository.
- Có group endpoint cho developer, QA và production.
- Có Maven, CI pipeline và service identities phân quyền riêng.
- Nếu thực hành tag/move/promote trong Nexus, instance cần entitlement Staging/Build Promotion.

### Bước 1 — Chuẩn bị repository

Tạo hoặc xác minh:
- maven-snapshots: hosted, Snapshot policy.
- maven-incoming: hosted nhận build mới.
- maven-rc: hosted nhận ứng viên.
- maven-releases: hosted, Release policy và Disable redeploy.
- maven-dev-group, maven-qa-group, maven-prod-group: member theo đúng lifecycle.

Không thêm snapshot/incoming vào production group.

### Bước 2 — Publish snapshot

Build version 2.7.0-SNAPSHOT, deploy tới snapshot repository bằng Maven. Lưu commit SHA, build ID, timestamped artifact/checksum. Xác minh dependency consumer có thể resolve snapshot từ dev group.

### Bước 3 — Tạo RC

Tạo source tag v2.7.0-rc.1. Build từ tag, loại snapshot dependency không được phép, publish vào incoming/RC và tạo manifest. Tạo component tag theo build nếu sử dụng Staging.

### Bước 4 — Chạy quality gates

Chạy test, scan, compatibility và UAT. Lưu report, kết quả, người approve và digest. Cố tình đánh dấu một gate failed trong lab để xác minh RC không thể được promote.

### Bước 5 — Promote

Nếu có entitlement:
- Dùng Swagger API của đúng instance để tag/inspect/move/promote component.
- Promote tag đã được QA approve sang hosted release.
- Lưu source/target, tag và response trong release record.

Nếu không có entitlement:
- Dùng protected release job publish đúng artifact đã kiểm tra.
- So checksum giữa RC và release repository.
- Ghi rõ operation là republish/copy, không ghi là Nexus Staging promotion.

### Bước 6 — Xác minh release

- Component/version tồn tại trong maven-releases.
- Deployment policy Disable redeploy.
- Maven consumer resolve từ prod group.
- Checksum release trùng artifact RC đã phê duyệt.
- Snapshot/RC không xuất hiện qua prod group.
- Reader không được publish vào release repository.
- Publish cùng release version lần thứ hai bị từ chối.

### Bước 7 — Kiểm thử rollback

Trong lab, phát hiện lỗi sau khi RC được tạo nhưng trước production: reject và tạo RC version mới. Mô phỏng lỗi sau release bằng cách rollback deployment về version trước đó, sau đó publish patch version mới. Không overwrite version release.

### Mẫu biên bản nghiệm thu

| Trường | Giá trị |
|---|---|
| Nexus version/edition/entitlement | |
| Lifecycle repository IDs | |
| Group endpoints | |
| Source commit/tag | |
| Snapshot coordinates/build ID | |
| RC version/build ID | |
| Component tag | |
| Quality gate results | |
| Approval reference | |
| Release version | |
| Source/target repository | |
| SHA-256 before/after promotion | |
| Deployment policy | |
| Negative permission test | |
| Rollback result | |
| Owner/review date | |

Không ghi token hoặc secret vào biên bản.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Maven deploy snapshot vào release repo | URL/profile hoặc version policy sai | Kiểm tra distributionManagement, server ID và repository policy |
| Release version bị từ chối | Disable redeploy và component đã tồn tại | Dùng version mới; kiểm tra component hiện có trước khi retry |
| RC resolve được ở developer nhưng QA không thấy | Group QA chưa chứa RC repo hoặc ACL sai | Kiểm tra group membership và quyền đọc |
| Production thấy snapshot | Prod group chứa snapshot/incoming hoặc nested group quá rộng | Rà soát member/nested group và quyền anonymous |
| RC không thể promote | Thiếu entitlement, privilege, component tag hoặc target repo sai | Xác minh license, API schema, tag và quyền |
| Chỉ một phần component được promote | Tag không bao phủ tất cả modules/assets | Kiểm tra tag membership và manifest trước promotion |
| Promote xong checksum khác | Dùng lại build/redeploy hoặc copy khác bytes | Dừng release, đối chiếu asset và build provenance; không sửa đè |
| QA đang test bản khác bản production | Build lại sau QA hoặc version/tag không bất biến | Promote đúng cùng artifact/digest đã được QA duyệt |
| Cleanup xóa RC đang mở | Policy không xét lifecycle hold | Điều chỉnh criteria, preview và giữ hold marker/record |
| Snapshot consumer nhận bản cũ | Metadata/cache hoặc snapshot update chưa đồng bộ | Kiểm tra metadata, client cache và timestamped version |
| Promotion bị nhầm là group membership | Chỉ thay group member, component vẫn ở source repo | Xác minh component trong hosted target; phân biệt expose và move |
| Rollback không còn artifact | Release retention quá ngắn | Giữ các version cần rollback theo policy và kiểm tra backup |

## 14. Checklist trước khi phát hành

### Repository và version
- [ ] Snapshot, RC và release có version/repository policy riêng.
- [ ] Hosted repository là nơi publish/promotion đích.
- [ ] Group endpoint tách theo developer, QA và production.
- [ ] Production group không chứa snapshot hoặc incoming.
- [ ] Release repository Disable redeploy.

### Build và quality gates
- [ ] Build từ source tag/commit xác định.
- [ ] RC có version/build identity duy nhất.
- [ ] Manifest ghi component/asset/checksum.
- [ ] Tests, security, compliance, UAT và approval đạt.
- [ ] Không build lại sau khi QA duyệt mà vẫn giữ cùng RC identity.

### Promotion và quyền
- [ ] Entitlement Staging/Build Promotion được xác nhận nếu dùng.
- [ ] Component tag bao phủ đủ module/asset.
- [ ] Source/target repository đúng.
- [ ] Promotion được điều phối qua CI/API và có audit record.
- [ ] Release publisher là identity riêng, quyền write hẹp.
- [ ] QA không có quyền overwrite release.

### Retention và rollback
- [ ] Cleanup policy được preview và chạy theo lifecycle.
- [ ] RC rejected có thời gian hold trước cleanup.
- [ ] Release version cũ được giữ đủ cho rollback/audit.
- [ ] Có runbook rollback ở lớp deployment.
- [ ] Kiểm tra checksum/digest sau promotion.
- [ ] Không sửa blob store thủ công để rollback.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao không nên dùng 2.7.0-SNAPSHOT làm version production?

*Gợi ý:* Snapshot có semantics cập nhật theo thời gian; cùng version có thể phân giải đến bytes khác. Production cần version/digest cố định.

**Câu 2.** Release candidate khác release chính thức ở điểm nào?

*Gợi ý:* RC đang chờ hoặc trải qua quality gates và approval. Release chính thức là artifact đã được duyệt, bất biến và phân phối production.

**Câu 3.** Tại sao mỗi RC phải có build identity và checksum riêng?

*Gợi ý:* QA và release cần chứng minh cùng một tập bytes đã được kiểm thử và phát hành; nếu build lại phải phân biệt ứng viên mới.

**Câu 4.** Group repository có tự di chuyển component giữa các hosted repository không?

*Gợi ý:* Không. Group cung cấp endpoint đọc tổng hợp. Promotion/move cần thao tác riêng.

**Câu 5.** Staging/Build Promotion trong Nexus có sẵn ở mọi edition không?

*Gợi ý:* Không. Sonatype liệt kê đây là tính năng theo các entitlement được cấp phép; phải xác minh license.

**Câu 6.** Tại sao release repository nên dùng Disable redeploy?

*Gợi ý:* Ngăn cùng tọa độ/version bị ghi đè, bảo đảm consumer có thể tin rằng version release giữ nguyên nội dung.

**Câu 7.** Khi phát hiện lỗi sau khi release, nên sửa bytes của version hiện có hay phát hành patch version?

*Gợi ý:* Giữ version cũ bất biến, rollback deployment nếu cần và phát hành version mới qua quality gates.

**Câu 8.** Vì sao cần so digest sau promotion/copy?

*Gợi ý:* Đảm bảo bytes production đúng với artifact RC đã được phê duyệt, tránh promote nhầm hoặc thay đổi nội dung.

### Ghi nhớ cuối bài

Thiết kế lifecycle bằng cách tách **snapshot → release candidate → release**, gắn mỗi giai đoạn với repository, group endpoint, identity và quality gate phù hợp. Snapshot phục vụ phát triển; RC là bản đóng băng để kiểm thử; release là artifact bất biến. Dùng component tags và Staging/Build Promotion khi entitlement hỗ trợ; nếu không, để CI publish artifact đã phê duyệt và xác minh checksum. Giữ release repository ở chế độ Disable redeploy, kiểm soát group membership, cleanup theo lifecycle và rollback ở lớp deployment. Mọi release cần truy vết được từ source commit tới build, component, asset, digest và approval.

## 16. Tài liệu tham khảo

1. [Sonatype – Staging](https://help.sonatype.com/en/staging.html): hosted repositories, component tags, REST endpoints, build/test/release promotion workflow.
2. [Sonatype – Staging Concepts](https://help.sonatype.com/en/staging-concepts.html): lifecycle stages, CI-driven promotion, group endpoints, cleanup và migration concepts.
3. [Sonatype – Nexus Repository Pro Features](https://help.sonatype.com/en/nexus-repository-pro-features.html): entitlement cho Staging và Build Promotion.
4. [Sonatype – Repository Types](https://help.sonatype.com/en/repository-types.html): Maven release/snapshot hosted repository và version policy.
5. [Sonatype – Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): distributionManagement, snapshotRepository và credential mapping.
6. [Sonatype – Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): Disable redeploy, Allow redeploy và Read-only deployment policy.
7. [Sonatype – Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): cleanup criteria, release/prerelease và retention.
8. [Sonatype – Nexus Repository Maven Plugin](https://help.sonatype.com/en/nexus-repository-maven-plugin.html): deploy, move và delete package trong staging workflow.
9. [Sonatype – Upgrading Staging](https://help.sonatype.com/en/upgrading-staging.html): khác biệt staging Nexus Repository 2 và 3, tagging và REST workflow.
