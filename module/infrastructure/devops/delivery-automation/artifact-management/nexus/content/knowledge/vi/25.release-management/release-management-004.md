# Phân biệt công cụ staging của Nexus Repository 2 với Nexus Repository 3

> **Chương:** Quản lý phát hành  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Phạm vi:** So sánh mô hình staging của Nexus Repository 2 và Nexus Repository 3; hiểu Staging Suite, staging profile/ruleset/repository trong Nexus 2 và mô hình hosted repository, component tags, REST API, CI/CD orchestration trong Nexus 3; lập kế hoạch chuyển đổi quy trình release.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích staging giải quyết vấn đề gì trong vòng đời artifact.
2. Nhận biết Staging Suite và các đối tượng Staging Profile, Staging Repository, Staging Ruleset, Build Promotion của Nexus Repository 2.
3. Mô tả quy trình deploy, close, validate, promote/release hoặc drop trong Nexus 2.
4. Giải thích mô hình staging dựa trên hosted repository, component tag và REST API của Nexus Repository 3.
5. Phân biệt staging repository động theo từng build với một tập hosted repository cố định theo từng giai đoạn.
6. Xác định khác biệt về format, UI, metadata, quyền và cách điều phối workflow.
7. Chọn kiến trúc staging phù hợp cho Maven, npm, Docker/OCI, Helm và Raw trên Nexus 3.
8. Gọi move/delete staging API theo tag và kiểm tra digest/count trước khi promote.
9. Xây dựng access boundary để consumer chỉ thấy artifact phù hợp với giai đoạn.
10. Lập kế hoạch chuyển đổi quy trình từ Nexus 2 sang Nexus 3 mà không giả định dữ liệu staging đang chạy dở được chuyển tự động.

**Điểm cần nhớ:** Nexus Repository 2 và Nexus Repository 3 có hai mô hình staging khác nhau. Nexus 2 dùng Staging Suite với repository tạm được tạo cho từng build; Nexus 3 dùng tag để gom các component/assets và REST API để move chúng giữa các hosted repository theo workflow do CI/CD điều phối. Sonatype xác nhận không có tương thích trực tiếp giữa hai mô hình. [Sonatype — Upgrading Staging](https://help.sonatype.com/en/upgrading-staging.html)

## 2. Staging là gì và vì sao cần?

Staging là giai đoạn giữ artifact sau khi build nhưng trước khi cung cấp cho người dùng production hoặc repository release công khai. Một release candidate được cô lập để chạy các bước kiểm tra:
- Unit/integration/acceptance test.
- Kiểm tra dependency, license và vulnerability.
- Xác minh checksum, signature, provenance và SBOM.
- Kiểm thử tương thích với môi trường UAT.
- Phê duyệt của release manager hoặc change authority.

Nếu đạt yêu cầu, artifact được promote tới giai đoạn tiếp theo. Nếu không đạt, candidate bị loại bỏ hoặc giữ lại để điều tra.

Staging giúp tổ chức trả lời:
- Build nào đang được kiểm thử?
- Những artifact nào thuộc cùng một build/release candidate?
- Ai đã phê duyệt và dựa trên kết quả nào?
- Chính xác component nào đã tới production?
- Artifact chưa kiểm thử có bị consumer production tải nhầm không?

```mermaid
flowchart LR
  B["Build"] --> I["Incoming / Candidate"]
  I --> T["Test / UAT"]
  T --> G{"Quality gate"}
  G -->|Pass| P["Production / Release"]
  G -->|Fail| D["Drop / Quarantine"]
  P --> C["Consumer"]
```

Staging không thay CI tests, security scan hoặc approval. Repository manager cung cấp nơi lưu trữ, kiểm soát visibility và cơ chế chuyển artifact; CI/CD hoặc release process quyết định khi nào chuyển.

## 3. Nexus Repository 2: Staging Suite

### 3.1. Mô hình repository tạm theo từng build

Trong Nexus Repository 2 Professional, Staging Suite tổ chức quy trình build promotion quanh staging profile và repository tạm:
- CI deploy component vào một profile phù hợp.
- Nexus tạo staging repository để giữ component của build.
- Người vận hành/CI đóng staging repository (close).
- Staging ruleset kiểm tra các điều kiện.
- Build đã close có thể được promote/release tới repository đích hoặc drop nếu không đạt.
- Repository tạm có thể được dọn theo policy/task.

Nexus 2 thường tạo repository riêng cho từng build, thay vì giữ một repository cố định cho mọi build. Cách này giúp cô lập candidate nhưng nếu housekeeping yếu có thể tích tụ rất nhiều staging repository.

### 3.2. Các đối tượng trong Staging Suite

| Đối tượng | Vai trò |
|---|---|
| Staging Profile | Xác định cách deployment được bắt vào staging, repository target và quy tắc liên quan |
| Staging Repository | Repository tạm giữ artifact của một build/release candidate |
| Staging Ruleset | Rule kiểm tra component trước khi staging repository được đóng |
| Staging Upload | Chức năng UI upload component thủ công theo staging profile |
| Build Promotion | Luồng thao tác close, promote/release hoặc drop build |

Menu và tên có thể khác theo bản Nexus 2, edition và cấu hình. Staging Suite là tính năng của Nexus Repository 2 Professional; không áp dụng các hướng dẫn UI này cho Nexus 3. [Sonatype — Nexus Repository 2 Help](https://cdn.download.sonatype.com/repository/downloads-prod-group/2/Sonatype%20Nexus%20Repository%202%20Help.pdf)

### 3.3. Quy trình Nexus 2

```mermaid
flowchart TD
  A["Maven build / deploy"] --> B["Staging Profile bắt deployment"]
  B --> C["Tạo staging repository riêng"]
  C --> D["Upload components"]
  D --> E["Close staging repository"]
  E --> F{"Staging Ruleset pass?"}
  F -->|No| G["Drop staging repository"]
  F -->|Yes| H{"Release decision"}
  H -->|Promote| I["Build Promotion repository"]
  H -->|Release| J["Release repository"]
  I --> K["Consumer access"]
  J --> K
```

Cách triển khai cụ thể phụ thuộc profile và Maven plugin/Ant task:
1. Maven/CI deploy vào staging profile.
2. Nexus tạo staging repository tạm.
3. CI hoặc release manager xác định repository ID.
4. Close staging repository để chạy rule/kiểm tra.
5. Nếu fail, drop repository hoặc giữ lại để điều tra.
6. Nếu pass, promote theo build promotion profile hoặc release repository.
7. Kiểm tra artifact đã xuất hiện tại repository đích.
8. Cleanup staging repository cũ theo lifecycle.

### 3.4. Close, promote, release và drop

| Thao tác | Ý nghĩa trong workflow Nexus 2 |
|---|---|
| Open | Candidate đang nhận deployment |
| Close | Ngừng nhận nội dung và chạy bước kiểm tra/đóng staging repository |
| Promote | Chuyển nội dung đã close tới build promotion repository/profile theo cấu hình |
| Release | Hoàn tất phát hành để consumer dùng từ repository release |
| Drop | Loại bỏ staging candidate không được chấp nhận |

Không đồng nhất close với release. Close là điểm kiểm soát candidate; release là hành động công bố sau khi đạt policy. Promote/release phải được giới hạn cho role thích hợp.

### 3.5. Maven Staging Plugin

Nexus Repository 2 Professional có Nexus Staging Maven Plugin/Ant Tasks để điều khiển flow từ build:
- Chỉ rõ staging profile.
- Deploy theo cơ chế staging thay vì deploy trực tiếp vào release repository.
- Liệt kê staging repository mà user có quyền truy cập.
- Close, drop, promote hoặc release staging repository theo goal/task.

Một số goal được tài liệu plugin nêu gồm rc-list, rc-close, rc-drop, rc-release và rc-promote. Ví dụ minh họa:

```bash
mvn nexus-staging:rc-list \
  -DserverId=nexus \
  -DnexusUrl=https://nexus2.example.internal/nexus

mvn nexus-staging:rc-close \
  -DserverId=nexus \
  -DnexusUrl=https://nexus2.example.internal/nexus \
  -DstagingRepositoryId=project-1234

mvn nexus-staging:rc-drop \
  -DserverId=nexus \
  -DnexusUrl=https://nexus2.example.internal/nexus \
  -DstagingRepositoryId=project-1234 \
  -DstagingDescription="Rejected by QA"
```

Đây là ví dụ nhận biết workflow, không phải cấu hình đầy đủ. Phải lấy plugin version, serverId, profile ID và repository ID từ môi trường thực tế. Không đặt password literal trong POM hoặc command line; cấu hình server credentials trong Maven settings.xml được bảo vệ.

Maven plugin dùng cho Nexus Repository 2 staging khác Nexus Repository Maven Plugin dùng cho Nexus Repository 3. Không thay plugin chỉ bằng cách đổi URL. [Sonatype Support — Nexus Staging Maven Plugin](https://support.sonatype.com/hc/en-us/articles/213465438-Advantages-of-using-the-Nexus-Staging-Maven-Plugin-and-Ant-Tasks) [Plugin goals](https://github.com/sonatype/nexus-maven-plugins/blob/main/staging/maven-plugin/README.md)

### 3.6. Giới hạn của mô hình Nexus 2

Sonatype chỉ ra các nhược điểm chính:
- Staging Suite tập trung vào Maven 2 format.
- Workflow deployment/approval ngày càng được quản lý bên ngoài repository manager.
- Mỗi build tạo staging repository nên số repository có thể tăng rất lớn nếu housekeeping yếu.
- Khi build được hấp thụ vào release repository, build identity có thể khó truy dấu hơn nếu metadata không được lưu đầy đủ.

Nexus Repository 2 đã chính thức sunset từ ngày 30-06-2025; sản phẩm không còn nhận feature hoặc bug fix mới từ mốc này. Với hệ thống còn đang chạy, cần lập kế hoạch nâng cấp/migration thay vì xây quy trình mới dài hạn trên nền tảng đã sunset. [Sonatype — Nexus Repository 2 Version Status](https://help.sonatype.com/en/sonatype-nexus-repository-2-version-status.html)

## 4. Nexus Repository 3: Tagging và REST-based Staging

### 4.1. Mô hình hosted repository theo từng giai đoạn

Nexus Repository 3 thay mô hình staging repository riêng cho mỗi build bằng một số hosted repository cố định đại diện cho các giai đoạn, ví dụ:
- maven-dev-hosted
- maven-uat-hosted
- maven-prod-hosted

Mỗi build là một tập component được nhận diện bằng tag. CI gắn cùng một tag cho mọi artifact thuộc release candidate; REST API dùng tag đó để move đúng tập component sang hosted repository tiếp theo.

Đặc điểm:
- Tập hosted repository theo stage tương đối cố định.
- Mỗi build/release candidate được định danh bằng component tag.
- Workflow và approval do CI/CD hoặc hệ thống release bên ngoài điều phối.
- Nexus cung cấp REST endpoints để move hoặc delete component/assets khớp điều kiện.
- Có thể gắn metadata tùy chỉnh vào tag/build.
- Có thể áp quyền đọc theo từng stage để candidate chưa duyệt không lộ cho production consumer.

**Staging của Nexus 3 thuộc các entitlement được cấp phép** như Nexus Repository Pro, Pro+, Nexus Repository Enterprise Sonatype Cloud/Self-Hosted theo feature documentation. Cần xác minh edition/license và API thực tế trước khi thiết kế pipeline. Không giả định mọi Nexus Repository Community instance đều có staging endpoints. [Sonatype — Staging](https://help.sonatype.com/en/staging.html)

### 4.2. Ba building block

| Building block | Mục đích |
|---|---|
| Hosted repositories | Lưu component ở mỗi stage; là source/destination cho move |
| Component tags | Gom nhiều component/assets thành một build logic |
| REST endpoints | Move hoặc delete tập component phù hợp điều kiện search/tag |

Tag là nhãn định danh build, ví dụ billing-api-build-1842. Có thể gắn metadata như commit SHA, CI job, pipeline run, source branch hoặc release candidate ID. Tag không thay signature/digest, không tự chứng minh source đáng tin và không phải permission boundary.

### 4.3. Quy trình Nexus 3

```mermaid
flowchart TD
  A["CI build"] --> B["Upload vào dev/incoming hosted"]
  B --> C["Associate component tag"]
  C --> D["Test / scan / verify"]
  D --> E{"Quality gate"}
  E -->|Fail| F["Delete tagged candidate hoặc quarantine"]
  E -->|Pass| G["REST move sang UAT hosted"]
  G --> H["UAT validation"]
  H --> I{"Release approval"}
  I -->|Reject| F
  I -->|Approve| J["REST move sang production hosted"]
  J --> K["Production group: read"]
```

Ví dụ tên tag:
- billing-api-build-1842
- billing-api-commit-a1b2c3d
- release-1.4.2-rc1

Nên dùng một tag duy nhất, ổn định cho một candidate và không tái sử dụng tag cho build khác. Tag cần ngắn, có ý nghĩa và duy nhất để tránh nhầm lẫn; metadata bổ sung giúp truy lại nguồn build.

### 4.4. Cấu hình repository theo stage

Một kiến trúc phổ biến có một group read cho mỗi stage và một hosted writable cho stage đó:

| Stage | Group consumer đọc | Hosted stage ghi/move | Proxy dependency |
|---|---|---|---|
| Development | maven-dev | maven-dev-hosted | maven-central-proxy |
| Testing/UAT | maven-uat | maven-uat-hosted | maven-central-proxy |
| Production | maven-prod | maven-prod-hosted | maven-central-proxy |

Group có thể bao gồm hosted repository ở stage sau nếu cần dependency cross-stage, nhưng phải xác định policy và quyền. Consumer production không nên đọc candidate repository chỉ vì tiện cấu hình. Một group read endpoint cho mỗi stage giúp build tool và developer nhận tập dependency phù hợp.

Các stage hosted nên dùng cùng Blob Store nếu có thể. Khi source và destination cùng Blob Store, thao tác move có thể chỉ cần cập nhật metadata trong database; khác Blob Store có thể cần copy/soft-delete, tăng tải server và dung lượng tạm. [Sonatype — Staging Concepts](https://help.sonatype.com/en/staging-concepts.html)

### 4.5. Gắn tag cho build

Tạo tag:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_PASSWORD" \
  -H "Content-Type: application/json" \
  -X POST \
  "https://nexus3.example.internal/service/rest/v1/tags" \
  -d '{
    "name": "billing-api-build-1842",
    "attributes": {
      "built-by": "ci-release",
      "commit": "FULL_GIT_SHA",
      "pipeline-run": "1842",
      "source-ref": "refs/tags/v1.4.2"
    }
  }'
```

Endpoint và body cần xác minh theo API Reference của Nexus instance. Có thể tạo tag trước rồi associate components, hoặc gắn tag ngay lúc upload nếu upload API/tooling tích hợp hỗ trợ. Sonatype khuyến nghị gắn tag qua automation để artifact cùng build được nhóm nhất quán.

Associate artifact bằng search criteria:

```http
POST /service/rest/v1/tags/associate/{tagName}
```

Không dùng search quá rộng. Nếu điều kiện trùng artifact của build khác, tag có thể gom cả component không thuộc candidate. Kiểm tra danh sách component đã gắn tag trước khi move.

## 5. REST API Move và Delete trong Nexus 3

### 5.1. Move

Endpoint:

```http
POST /service/rest/v1/staging/move/{destinationRepository}
```

Có thể chọn source repository và tag bằng query parameter. Ví dụ chuyển mọi component mang tag billing-api-build-1842 từ hosted dev sang hosted UAT:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_STAGING_USER:$NEXUS_STAGING_TOKEN" \
  -X POST \
  "https://nexus3.example.internal/service/rest/v1/staging/move/maven-uat-hosted?repository=maven-dev-hosted&tag=billing-api-build-1842"
```

Đây là request thay đổi trạng thái repository; cần chạy sau quality gate và approval phù hợp. Response trả về thông tin component được move. CI nên kiểm tra:
- HTTP status và response body.
- Destination repository đúng.
- Danh sách component moved khớp release manifest.
- Không có component thiếu hoặc component ngoài dự kiến.
- Tag/build identity được giữ lại để audit.

### 5.2. Delete candidate không đạt

Endpoint:

```http
POST /service/rest/v1/staging/delete
```

Ví dụ xóa candidate mang tag đã fail trong source repository xác định:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_STAGING_USER:$NEXUS_STAGING_TOKEN" \
  -X POST \
  "https://nexus3.example.internal/service/rest/v1/staging/delete?repository=maven-dev-hosted&tag=billing-api-build-1842"
```

Delete có tác động không thể đảo ngược thông qua chính thao tác đó. Trước khi gọi:
1. Xác minh repository và tag.
2. Đếm/list component sẽ bị xóa.
3. Kiểm tra release manifest và build ID.
4. Lưu evidence, log và digest cần thiết.
5. Chỉ cho job cleanup/release authority được phép delete.
6. Dùng quarantine/preserve nếu cần điều tra hoặc rollback.

Không bỏ query repository nếu policy yêu cầu giới hạn source; không dùng tag chung như candidate cho nhiều build.

### 5.3. Quyền cho move

Theo tài liệu Staging của Sonatype, move cần:
- Source repository: nx-repository-view-<repo-format>-<repoId>-delete.
- Destination repository: nx-repository-view-<repo-format>-<repoId>-add.

Điều này phản ánh thao tác chuyển component khỏi source và thêm vào destination. Cấp đúng quyền cho stage cụ thể; không cấp nx-admin chỉ để move. Delete endpoint và REST API khác phải phân quyền theo API Reference/version. [Sonatype — Staging](https://help.sonatype.com/en/staging.html)

## 6. Những khác biệt cốt lõi giữa Nexus 2 và Nexus 3

| Tiêu chí | Nexus Repository 2 | Nexus Repository 3 |
|---|---|---|
| Cơ chế | Staging Suite | Component tagging + REST staging APIs |
| Đơn vị staging | Staging repository tạm theo build | Tag đại diện nhóm component/build |
| Số repository | Có thể tăng theo số build | Tập hosted repository cố định theo stage |
| Workflow | Nhiều thao tác trong Nexus UI/profile/ruleset | CI/CD/release system điều phối |
| Rule/approval | Staging Ruleset và workflow Nexus 2 | Quality gate/approval thường external |
| Format | Tập trung Maven 2 | Nhiều hosted format được hỗ trợ |
| Promotion | Build Promotion/release từ staging repository | Move component theo search/tag giữa hosted |
| Metadata build | Dễ mất dấu build identity khi repository staging biến mất | Tag/build metadata tồn tại qua promotion |
| Automation | Nexus 2 Maven Staging Plugin/Ant Tasks và legacy APIs | REST API, plugin/integration CI phù hợp Nexus 3 |
| Migration | Profile/repository/ruleset riêng | Phải thiết kế lại repository, tag, role và pipeline |

Theo tài liệu Sonatype, Nexus 3 staging hiện hỗ trợ Apt, Docker, Helm, Maven, npm, NuGet, PyPI, Raw và Yum hosted repositories. Chỉ move giữa repository có cùng version policy; không move trực tiếp snapshot repository sang release repository. [Sonatype — Staging](https://help.sonatype.com/en/staging.html)

### 6.1. Build identity

Trong Nexus 2, mỗi build có staging repository riêng; sau promotion, staging repository biến mất/được hấp thụ theo workflow, làm truy dấu build identity khó hơn nếu không lưu metadata riêng.

Trong Nexus 3, tag gắn với nhóm component đại diện build. Tag và custom attributes có thể lưu CI build ID, commit, source branch, pipeline URL hoặc release candidate. Khi move component qua stage, build identity vẫn hữu ích cho audit và truy vết.

Tuy nhiên tag không thay digest, signature hoặc provenance. Pipeline phải liên kết tag với release manifest và kiểm tra đúng tập component.

### 6.2. Khác biệt về format

Nexus 2 staging suite chủ yếu áp dụng cho Maven 2. Nexus 3 staging mở rộng sang nhiều hosted format, nhưng không phải mọi repository type đều hỗ trợ:
- Staging move chỉ hỗ trợ hosted repository được Sonatype liệt kê.
- Destination và source phải có cùng version policy.
- Docker có giới hạn khi source/destination là writable member của Docker group.
- Docker staging move copy layers sang destination nhưng không loại bỏ layers ở source; không dùng move làm cơ chế thu hồi dung lượng Docker.
- Với Docker, có thể cần push trực tiếp tới repository đích phù hợp thay vì move qua writable group member.

Kiểm tra version, format và entitlement của instance trước khi xây workflow; không suy rộng từ Maven sang mọi format.

## 7. Những điều staging không tự làm

Staging không tự bảo đảm:
- Source branch đã được bảo vệ.
- Build đến từ CI runner đáng tin.
- Người phê duyệt độc lập với publisher.
- Signature/provenance hợp lệ.
- Vulnerability/license policy đạt.
- Release version không bị ghi đè ở mọi repository.
- Backup/rollback đã sẵn sàng.

CI/CD phải thực hiện build, test, scan, approval và provenance verification. Nexus cung cấp storage isolation, component tags, repository access controls và transfer endpoints. Release manager quyết định điều kiện promote.

Candidate có tag hợp lệ nhưng được build từ branch không được phép vẫn phải bị từ chối. Move API trả thành công không phải bằng chứng artifact an toàn; cần so digest với kết quả test/scan và release evidence.

## 8. Thiết kế quyền đọc/ghi cho từng stage

| Role | Dev group | Dev hosted | UAT group | UAT hosted | Prod group | Prod hosted |
|---|---|---|---|---|---|---|
| Developer | Read | Add theo policy | Read nếu cần | Không | Không | Không |
| CI build | Read | Add | Không | Không | Không | Không |
| QA | Read | Không | Read | Không | Không | Không |
| Release promoter | Read | Source delete/move | Destination add | Source delete/move | Destination add | Theo workflow |
| Production consumer | Không | Không | Không | Không | Read | Không |
| Nexus admin | Theo nhiệm vụ | Theo nhiệm vụ | Theo nhiệm vụ | Theo nhiệm vụ | Theo nhiệm vụ | Theo nhiệm vụ |

Các cột thể hiện quyền logic; tạo role với privilege ID chính xác trên instance. Với move, promoter cần delete từ source và add vào destination. Không đồng nghĩa consumer production cần read trực tiếp trên mọi source repository.

Tách CI writer vào dev/incoming; tester reader từ UAT group; release promoter chỉ move sau approval; production consumer chỉ read từ prod group; cleanup operator có delete giới hạn và audit.

## 9. Housekeeping, cleanup và retention

### Nexus 2

Mỗi build có staging repository riêng; cần dọn:
- Repository open/closed/promoted không còn sử dụng.
- Candidate fail cần giữ evidence hoặc drop theo policy.
- Repository cũ cần retention theo thời gian và audit.
- Đặt scheduled cleanup phù hợp version, nhưng kiểm tra state và inactivity trước xóa.

Không xóa staging repository còn được test hoặc incident tham chiếu. Nexus 2 có scheduled task để xóa staging repository cũ ở một số phiên bản; cách cấu hình phụ thuộc bản đang chạy. [Sonatype Support — Automatically dropping old staging repositories](https://support.sonatype.com/hc/en-us/articles/213465448-Automatically-dropping-old-staging-repositories)

### Nexus 3

Dùng cleanup policy theo từng stage:
- Development/candidate: retention ngắn hơn, có thể xóa build không còn tham chiếu sau thời hạn.
- UAT: giữ đủ lâu cho test, sign-off và audit.
- Production: giữ theo release retention, rollback và compliance.
- Tag: quy định thời gian giữ và quy trình xóa tag cũ.
- Blob store: theo dõi soft delete/compaction và task phù hợp.

Staging move giữa repository không tự giải phóng toàn bộ dung lượng vật lý. Đặc biệt Docker layers có thể chia sẻ giữa image/repository; cleanup policy phải được thiết kế riêng.

## 10. Chuyển quy trình từ Nexus 2 sang Nexus 3

Không có phép chuyển đổi một-một từ Staging Suite sang tagging/REST staging. Sonatype nói rõ staging Nexus 3 không tương thích staging Nexus 2; staging repository đang hoạt động dở (in-flight) của Nexus 2 không tự được migrate. [Sonatype — Upgrading Staging](https://help.sonatype.com/en/upgrading-staging.html)

### 10.1. Inventory hiện trạng

Ghi lại:
- Staging Profile và target/repository liên quan.
- Staging Ruleset và rule bắt buộc.
- Build Promotion Profile và destination release repository.
- Maven plugin/Ant task version, goal và parameter.
- CI job, credential, approval và notification.
- Staging repository còn open/closed/promoted.
- Build identity, tag, coordinates, checksum và retention requirement.

Phân biệt rule cần duy trì, rule cần thay bằng CI test/policy và workflow đã lỗi thời.

### 10.2. Thiết kế mô hình đích

1. Tạo hosted repository cho các stage dev/UAT/prod theo format.
2. Tạo group read endpoint cho từng stage.
3. Xác định Blob Store; cân nhắc cùng store để giảm chi phí move.
4. Thiết kế tag naming convention duy nhất theo build/release candidate.
5. Xác định metadata cần gắn với tag.
6. Tạo role riêng cho uploader, tester, promoter và consumer.
7. Tích hợp move/delete REST API vào CI/CD.
8. Dùng cleanup policy cho từng stage.
9. Kiểm tra format/version policy và Docker limitation.
10. Ghi rollback và audit evidence.

### 10.3. Xử lý build đang staging dở

Trước cutover:
- Quyết định release, drop hoặc giữ lại mỗi staging repository đang in-flight trong Nexus 2.
- Nếu cần giữ lịch sử, export/backup metadata và artifact identity theo retention policy.
- Không giả định staging repository cũ sẽ xuất hiện thành tag trên Nexus 3.
- Với build cần tiếp tục test, publish/associate component tag theo workflow Nexus 3 mới.
- Đóng băng deployment vào Nexus 2 trong cửa sổ cutover và kiểm tra consumer đã chuyển endpoint.

### 10.4. Pilot và cutover

Chạy pilot cho một project:
1. Chọn project có một build và dependency scope rõ.
2. Tạo candidate/UAT/prod hosted và group.
3. Gắn tag từ CI build.
4. Move candidate sang UAT.
5. Test, scan và approval.
6. Move cùng tag sang prod, so component list và digest.
7. Kiểm tra consumer chỉ đọc đúng group.
8. Thử drop candidate fail trong lab.
9. Đo thời gian, storage và log.
10. Chuẩn hóa runbook rồi mới mở rộng.

Không migrate hàng loạt trước khi xác minh permission, version policy, format support và rollback.

## 11. Xử lý sự cố staging

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Nexus 2 không tạo staging repo | Profile/target sai hoặc deployment không khớp | Profile activation, repository target, logs |
| Close thất bại | Staging ruleset không đạt hoặc thiếu permission | Rule output, component metadata, user role |
| Promote/release bị từ chối | Repository/profile/permission sai | Build Promotion profile và staging state |
| Quá nhiều staging repository Nexus 2 | Không housekeeping | Scheduled task, age/state, retention |
| Nexus 3 move trả 403 | Thiếu delete source hoặc add destination | Privileges hai repository |
| Nexus 3 move không tìm thấy component | Tag/source search sai hoặc tag chưa associate | Search theo tag và repository trước |
| Move không được giữa snapshot/release | Version policy khác nhau | Source/destination policy |
| Docker staging move fail | Writable group member limitation | Source/destination Docker group config |
| Docker source không giảm dung lượng sau move | Layer được copy/shared, không bị thu hồi | Cleanup policy và unused manifests/images task |
| UAT thấy thiếu artifact | Tag không bao gồm mọi component hoặc upload chưa hoàn tất | Release manifest và tagged component list |
| Production đọc candidate | Group member/access policy quá rộng | Group membership, roles và direct URL |
| Tag trùng nhiều build | Naming không unique hoặc tái sử dụng | Tag inventory, CI build ID |
| Sau migration không thấy in-flight build | Không có direct conversion | Inventory Nexus 2, republish/tag tại Nexus 3 |
| API move thành công nhưng deployment lỗi | Digest, dependency hoặc runtime khác | Release evidence, group URL, artifact readback |

Chẩn đoán theo trình tự: entitlement/version → repository layout → source/tag selector → permission source/destination → version policy/format limit → API response → audit/log → consumer endpoint.

## 12. Lab: mô phỏng hai mô hình staging

### Phần A — mô hình Nexus 2 (môi trường lab/legacy)

1. Xác định Staging Profile.
2. Kiểm tra Staging Ruleset và Build Promotion Profile.
3. Deploy một Maven test build qua profile.
4. Ghi staging repository ID.
5. Close staging repository.
6. Quan sát rule pass/fail.
7. Promote/release build pass hoặc drop build fail.
8. Ghi state transitions và repository được tạo.
9. Quan sát staging repository lifecycle sau promotion.
10. Không thực hiện lab này trên Nexus 2 production đã sunset nếu chưa có change approval.

### Phần B — mô hình Nexus 3

1. Kiểm tra edition/license có Staging feature.
2. Tạo dev/UAT/prod hosted repository và group read endpoint.
3. Tạo publisher và promoter role riêng.
4. Upload 2–3 artifact vào dev hosted.
5. Tạo tag duy nhất và associate các artifact.
6. Search theo tag, so danh sách với release manifest.
7. Move tag sang UAT qua REST API.
8. Test và approval; move cùng tag sang prod.
9. Kiểm tra artifact từ production group và so digest.
10. Tạo candidate fail trong lab, xóa bằng staging delete API sau khi xác minh scope.

### Phần C — so sánh và migration

Ghi lại workflow cũ dùng profile/ruleset/repository ID nào; workflow mới dùng hosted stage/tag/REST endpoint nào; rule nào chuyển thành CI test/approval; permission nào thay đổi; format nào cần thiết kế riêng; in-flight staging build được xử lý ra sao; rollback, retention và audit evidence.

### Bảng kết quả lab

```text
Nexus 2 version / edition: ________________________________
Nexus 3 version / edition: ________________________________
Staging feature entitlement: ______________________________
Nexus 2 staging profile: __________________________________
Nexus 2 ruleset: __________________________________________
Nexus 2 staging repository ID: ____________________________
Nexus 2 state transitions: ________________________________
Nexus 3 source hosted: ____________________________________
Nexus 3 destination hosted: _______________________________
Build tag: ________________________________________________
Tagged component count: __________________________________
Move API result: __________________________________________
Source/destination version policy: ________________________
Publisher/promoter roles: _________________________________
Digest and component-list verification: ___________________
Docker limitation tested (if applicable): _________________
In-flight migration decision: _____________________________
Cleanup/retention policy: _________________________________
Evidence / owner / review date: ___________________________
```

## 13. Câu hỏi tự kiểm tra

1. Staging giải quyết vấn đề gì giữa build và production?
2. Staging Suite của Nexus 2 gồm những thành phần chính nào?
3. Staging Profile khác Staging Ruleset ở vai trò nào?
4. Close khác promote/release trong Nexus 2 ra sao?
5. Vì sao Nexus 2 có thể tích tụ hàng trăm staging repository?
6. Nexus 2 Staging Suite tập trung hỗ trợ format nào?
7. Nexus 3 dùng tag để đại diện cho điều gì?
8. Ba building block staging của Nexus 3 là gì?
9. Vì sao workflow staging Nexus 3 thường do CI/CD điều phối?
10. Tag metadata có thay digest/signature/provenance không?
11. Move API cần quyền gì ở source và destination?
12. Vì sao source/destination phải cùng version policy?
13. Những hosted format nào được Nexus 3 staging hỗ trợ theo tài liệu?
14. Vì sao staging move không phù hợp với Docker writable group member?
15. Vì sao move Docker không tự giảm dung lượng source repository?
16. Vì sao in-flight staging repository Nexus 2 không tự migrate thành tag Nexus 3?
17. Cần inventory những thành phần nào trước cutover?
18. Làm sao chứng minh tập component được promote khớp release manifest?

## 14. Tài liệu tham khảo chính thức

1. [Sonatype — Upgrading Staging](https://help.sonatype.com/en/upgrading-staging.html) — khác biệt staging Nexus 2/3, migration và in-flight repositories.
2. [Sonatype — Staging](https://help.sonatype.com/en/staging.html) — entitlement, hosted repositories, tags, REST move/delete, privilege và format limitations.
3. [Sonatype — Staging Concepts](https://help.sonatype.com/en/staging-concepts.html) — kiến trúc hosted/group theo stage, tags, move API và CI/CD workflow.
4. [Sonatype — Nexus Repository 2 Help, Staging Suite](https://cdn.download.sonatype.com/repository/downloads-prod-group/2/Sonatype%20Nexus%20Repository%202%20Help.pdf) — profile, staging repository, ruleset, upload và build promotion trong Nexus 2.
5. [Sonatype Support — Nexus Staging Maven Plugin and Ant Tasks](https://support.sonatype.com/hc/en-us/articles/213465438-Advantages-of-using-the-Nexus-Staging-Maven-Plugin-and-Ant-Tasks) — close/promote/release/drop trong Nexus 2.
6. [Sonatype — Nexus Repository 2 Version Status](https://help.sonatype.com/en/sonatype-nexus-repository-2-version-status.html) — ngày sunset và trạng thái hỗ trợ Nexus 2.
7. [Sonatype — Nexus Repository Maven Plugin](https://help.sonatype.com/en/nexus-repository-maven-plugin.html) — plugin Maven cho deploy/move/delete trong Nexus 3 staging.

> **Tiêu chí hoàn thành:** người học giải thích được Staging Suite của Nexus 2 và tag/REST staging của Nexus 3; xác định format/entitlement/version policy phù hợp; xây hosted/group stage và tag duy nhất; move/delete có quyền, approval và digest verification; đồng thời có inventory, quyết định xử lý in-flight build, retention và cutover plan khi chuyển từ Nexus 2.
