# Đánh giá staging, tagging và khả năng hỗ trợ theo edition

## 1. Bài toán: release candidate cần được kiểm soát thế nào?

Một nhóm phát triển dùng Sonatype Nexus Repository để lưu artifact của nhiều dịch vụ. Mỗi lần CI build, pipeline tạo JAR, npm package, container image và file cấu hình. Các artifact cần được kiểm thử ở môi trường UAT trước khi công bố cho consumer production.

Nếu mọi build đều publish thẳng vào repository production, consumer có thể tải nhầm bản chưa kiểm thử. Nếu tạo repository mới cho từng build, số repository sẽ tăng nhanh, việc dọn dẹp và quản trị trở nên phức tạp. Nhóm cần một quy trình có thể:

- Gom các component của cùng một build thành một release candidate.
- Đưa candidate vào endpoint chỉ dành cho nhóm kiểm thử.
- Theo dõi candidate qua các giai đoạn development, UAT và production.
- Promote một build đã được chấp thuận sang repository tiếp theo.
- Loại bỏ build không đạt mà không xóa nhầm release khác.
- Giữ được metadata để truy vết build nào đã đến production.
- Xác định chức năng tagging/staging có sẵn trong edition đang sử dụng.

Nexus Repository cung cấp các building block cho quy trình này: hosted repositories, component tags và REST endpoints để move hoặc delete component. CI/CD điều phối các bước kiểm thử và quyết định khi nào gọi promotion. Khả năng Staging và Build Promotion chỉ có trong các Nexus Repository entitlements được cấp phép phù hợp; không thể mặc định rằng Community Edition có chức năng này.

Bài thuộc chương **Quản lý phát hành** trong module vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành. Đề bài trực tiếp là **đánh giá staging, tagging và khả năng hỗ trợ theo edition**.

Sau bài học, bạn có thể:

1. Giải thích staging giải quyết vấn đề gì trong vòng đời artifact.
2. Phân biệt hosted repository theo từng giai đoạn với group repository dùng làm endpoint đọc.
3. Giải thích tagging, phạm vi tag ở cấp component và cách gắn tag build.
4. Đánh giá khả năng sử dụng Staging/Build Promotion theo Community, Pro và Pro+.
5. Nhận diện các format hosted được staging hỗ trợ và các giới hạn version policy.
6. Dùng REST API move/delete một cách có kiểm soát.
7. Thiết kế pipeline incoming → UAT → production có quality gate và approval.
8. Tránh nhầm Staging của Nexus 3 với mô hình staging cũ của Nexus 2.
9. Xử lý tag collision, move thất bại, build không đạt và cleanup.
10. Kiểm chứng promotion, repository visibility, audit evidence và rollback plan.

> Bài dựa trên tài liệu Sonatype hiện hành được kiểm tra ngày 30/11/2026. Edition, entitlement, phiên bản Nexus và loại repository quyết định capability thực tế. Hãy đối chiếu feature matrix và API Reference của instance trước khi lập kế hoạch triển khai. Ví dụ tên repository, project, build ID và endpoint là minh họa.

## 2. Staging trong Nexus Repository giải quyết điều gì?

### 2.1. Staging tạo các điểm kiểm soát trong vòng đời artifact

Staging là cách đưa component qua một chuỗi hosted repository tương ứng với các giai đoạn phát hành. Ví dụ:

~~~text
maven-incoming
      |
      v
maven-uat
      |
      v
maven-releases
~~~

Mỗi repository đại diện cho một trạng thái sử dụng:
- Incoming: artifact vừa được CI publish, chưa sẵn sàng cho consumer rộng.
- UAT: artifact đã qua kiểm tra ban đầu, đang được tester hoặc hệ thống acceptance test sử dụng.
- Releases: artifact đã được phê duyệt để consumer production tải về.

Nexus hỗ trợ chuyển component giữa các hosted repository. Nhờ đó, tổ chức có thể cô lập release candidate, promote khi đạt yêu cầu hoặc xóa candidate bị loại khỏi quy trình.

### 2.2. Vì sao không dùng một repository duy nhất?

Nếu mọi build đều xuất hiện trong cùng một release repository:
- Consumer có thể resolve nhầm snapshot hoặc candidate chưa được duyệt.
- Không dễ phân biệt artifact đã qua UAT với artifact mới publish.
- Quyền truy cập khó chia theo giai đoạn.
- Cleanup có thể vô tình xóa artifact đang được dùng production.
- Audit khó trả lời build nào đã được release.

Tách repository theo lifecycle stage cho phép operator tạo group tương ứng:
- Group development cho developer.
- Group UAT cho tester.
- Group production cho consumer.

Endpoint của từng giai đoạn ổn định trong khi member có thể được quản lý theo thiết kế. Quyền read của mỗi nhóm người dùng được gán theo repository/group phù hợp.

### 2.3. Staging không phải một môi trường compute

Nexus không chạy test ứng dụng thay cho CI và cũng không tự quyết định release đạt chất lượng. Staging là năng lực quản lý artifact và di chuyển component giữa repository. CI/CD, test platform, security scanning và release approval phải cung cấp kết quả để quyết định khi nào move hoặc delete.

### 2.4. Lợi ích chính

| Nhu cầu | Staging hỗ trợ |
| --- | --- |
| Cô lập candidate | Giữ component trong hosted repository dành cho giai đoạn hiện tại |
| Gom một build | Tag nhiều component thành một nhóm logic |
| Promote | Move component được chọn sang hosted repository tiếp theo |
| Discard | Xóa component của candidate không đạt |
| Truy vết | Giữ tag/metadata liên quan build và lifecycle |
| Quản lý visibility | Cấp read theo group/repository của từng stage |
| Cleanup | Áp dụng retention theo lifecycle |

Tài liệu: [Sonatype Staging](https://help.sonatype.com/en/staging.html), [Staging Concepts](https://help.sonatype.com/en/staging-concepts.html).

## 3. Đánh giá edition và entitlement

### 3.1. Không suy luận capability từ việc cài được Nexus

Nexus Repository có nhiều edition và kiểu triển khai. Feature matrix phân biệt tính năng Community, Pro và Pro+. Staging & Build Promotion là capability có trong các entitlements trả phí phù hợp; Community Edition không cung cấp Staging & Build Promotion.

Theo feature availability hiện hành:

| Edition | Deployment model | Staging & Build Promotion | Tagging |
| --- | --- | --- | --- |
| Community | Self-hosted | Không có | Không có capability Pro này |
| Pro | Cloud/SaaS, SAGE, self-hosted | Có | Có |
| Pro+ | Cloud/SaaS, SAGE, self-hosted | Có | Có |
| Enterprise | Cloud/SaaS, SAGE, self-hosted | Có theo trang Staging chuyên biệt; xác minh entitlement của tenant/deployment | Xác minh entitlement và API hiện có trên instance |

Trang Staging chuyên biệt liệt kê Nexus Repository Pro, Pro+, Enterprise Sonatype Cloud và Self-Hosted là các entitlement có Staging. Trang editions tổng quan hiện hành không trình bày Staging thành một dòng riêng trong bảng so sánh. Vì vậy, đối với Enterprise hoặc Cloud tenant, xác minh capability thực tế trong entitlement và API/UI của instance thay vì suy ra chỉ từ bảng tổng quan.

Nguồn: [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html), [Nexus Repository Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html).

### 3.2. Các câu hỏi cần xác minh trước khi thiết kế

1. Instance chạy Community, Pro hay Pro+?
2. Đây là self-hosted hay Nexus Repository Cloud?
3. Entitlement có Staging & Build Promotion không?
4. Tagging có được cấp trong entitlement không?
5. Nexus version có các REST endpoint cần dùng không?
6. Các repository format đang dùng có được staging hỗ trợ không?
7. Các hosted repository có cùng version policy ở source và destination không?
8. Có Docker group writable member nào ảnh hưởng đến luồng promotion không?

Không triển khai workflow dựa trên một ví dụ API trước khi xác nhận endpoint có trên đúng phiên bản instance.

### 3.3. Khi Community không có Staging & Build Promotion

Tổ chức vẫn có thể quản lý hosted repository và tạo quy trình phát hành bằng automation riêng, nhưng không được mô tả điều đó như feature Staging/Build Promotion của Nexus Community.

Các lựa chọn:
- Giữ candidate trong hosted incoming và dùng script/orchestrator được tổ chức quản lý.
- Tạo hosted repository theo stage nhưng dùng cơ chế chuyển artifact phù hợp format và đã kiểm chứng.
- Chuyển sang entitlement có Staging nếu cần dùng chức năng native.
- Giữ release metadata và approval trong hệ thống CI/release catalog.

Tự viết automation thay thế phải xử lý tính nhất quán, conflict, checksum, quyền, retry, audit và cleanup. Không giả định script copy file tương đương mọi hành vi move native của Nexus.

## 4. Các building block của Staging

### 4.1. Hosted repositories

Staging dùng các hosted repository làm điểm đầu/cuối cho component. Một luồng Maven ví dụ:

~~~text
maven-incoming  (hosted)
maven-uat       (hosted)
maven-releases  (hosted)
~~~

Producer upload vào incoming. Khi build đạt bước kiểm tra, CI gọi API để move component được lựa chọn sang UAT. Sau approval, CI hoặc release manager move tiếp sang releases.

Các repository cần cùng format tương thích và tuân thủ version policy constraints. Repository hosted cũng cần được cấu hình quyền và deployment policy đúng lifecycle.

### 4.2. Component tags

Tag gắn một nhãn logic để gom component. Ví dụ:

~~~text
project-billing-build-8421
release-train-2026-q4
hotfix-2026-11-30-01
~~~

Nexus Staging dùng tag để lựa chọn component của một build trong lệnh move/delete. Tag có thể mang thông tin mô tả qua attributes theo khả năng tagging API.

Điểm quan trọng: **tag được áp dụng ở cấp component, không phải từng asset**. Một Maven component có POM, JAR, sources JAR và checksum assets; tagging component sẽ nhận diện component như một đơn vị logic. Không lập kế hoạch gắn tag riêng cho một asset bên trong component.

### 4.3. REST endpoints

Staging dùng REST API để move component từ một hosted repository sang hosted repository khác, hoặc delete component phù hợp tiêu chí tìm kiếm.

Endpoint move:

~~~http
POST /service/rest/v1/staging/move/{repository}
~~~

Endpoint delete:

~~~http
POST /service/rest/v1/staging/delete
~~~

Tagging có REST API riêng để tạo và quản lý tag. Chi tiết schema/privilege cần tra API Reference của instance.

### 4.4. CI/CD là bộ điều phối

Nexus cung cấp thao tác repository/tag. CI/CD quyết định:
- Build ID nào được tag.
- Khi nào candidate sẵn sàng.
- Test nào phải pass.
- Ai có quyền approve.
- Khi nào move sang UAT/production.
- Candidate nào bị discard.
- Metadata nào cần lưu làm evidence.

Không để một bước upload tự động được hiểu là release approval.

## 5. Tagging: tạo định danh cho build

### 5.1. Vì sao tag quan trọng?

Một build có thể tạo nhiều component:

~~~text
billing-api:2.8.0
billing-common:2.8.0
billing-client:2.8.0
billing-migration:2.8.0
~~~

Nếu chỉ move theo một component name hoặc version, pipeline có thể bỏ sót artifact phụ thuộc. Gắn cùng build tag cho tất cả component của cùng release candidate cho phép thao tác theo batch.

Ví dụ tag:

~~~text
billing-api-build-8421
~~~

Tag này là key để truy vấn toàn bộ component được đánh dấu cùng build.

### 5.2. Quy tắc đặt tên tag

Nên có convention ổn định và duy nhất:
- Project/service.
- Build ID hoặc pipeline run ID.
- Có thể thêm release train nếu gom nhiều project.
- Tránh tên dài không cần thiết.
- Tránh ký tự khó encode trong API.
- Không tái sử dụng tag cho build khác.

Ví dụ:

~~~text
billing-api-build-8421
release-train-2026q4-07
payments-hotfix-20261130-01
~~~

Tag collision có thể khiến một lệnh move chọn nhầm component từ các lần build khác nhau. Tag phải unique trong phạm vi quản lý và có quy trình cleanup.

### 5.3. Gắn tag cho component

Quy trình điển hình:
1. CI build component.
2. Upload component vào incoming hosted.
3. Lấy component ID hoặc xác định component bằng tiêu chí phù hợp.
4. Tạo/gắn tag cho các component thuộc build.
5. Lưu build ID, tag và danh sách component vào CI record.
6. Xác minh số component được tag trùng với manifest build.

Tài liệu Tagging có API để tạo tag và áp dụng tag. Ví dụ endpoint tạo tag:

~~~http
POST /service/rest/v1/tags
~~~

Non-administrator cần nx-tags privilege phù hợp để gọi tagging API. Privilege cụ thể phải được kiểm tra trong API Reference của instance.

Nguồn: [Sonatype Tagging](https://help.sonatype.com/en/tagging.html), [Automation](https://help.sonatype.com/en/automation.html).

### 5.4. Tag attributes và metadata

Tag có thể chứa attributes JSON phục vụ truy vết, ví dụ:

~~~json
{
  "pipeline": "billing-release",
  "runId": "8421",
  "gitCommit": "a1b2c3d4",
  "createdBy": "ci-release-service",
  "releaseCandidate": "2.8.0-rc.1"
}
~~~

Đây là dữ liệu minh họa. Không đưa token/password, thông tin nhạy cảm hoặc nội dung rất lớn vào tag attributes.

Tag và metadata có thể hỗ trợ tìm kiếm/truy vết, nhưng không tự tạo authorization boundary. Không dựa vào metadata tag để cấp quyền theo namespace hoặc thay RBAC/content selector.

### 5.5. Tag lifecycle

Tag cần được quản trị:
- Tạo đúng lúc upload hoàn tất.
- Không gắn trước khi biết đầy đủ component của build.
- Ghi mapping tag → pipeline run → commit.
- Không dùng lại tag cũ cho build mới.
- Xử lý tag còn sót khi build thất bại.
- Dọn tag hết hạn theo policy.
- Không xóa tag khi còn cần cho audit hoặc release traceability.

Sonatype best practices khuyến nghị tag ngắn, có quy ước để tránh trùng, và dùng Admin - Cleanup tags task để dọn tag cũ/không còn dùng. Attributes quá lớn có thể làm giảm hiệu năng và tăng dung lượng lưu trữ.

Nguồn: [Component Lifecycle Best Practices](https://help.sonatype.com/en/component-lifecycle-best-practices.html).

## 6. Workflow incoming → UAT → production

### 6.1. Build phase

Developer push code. CI:
1. Checkout source và ghi commit SHA.
2. Resolve dependency qua group/proxy đã duyệt.
3. Build và chạy unit/integration tests.
4. Publish component vào incoming hosted.
5. Gắn cùng build tag cho toàn bộ component của batch.
6. Lưu manifest, component list, checksum và pipeline run ID.

Ví dụ:

~~~text
Incoming repository: maven-incoming
Tag: project-billing-build-8421
Components:
  com.acme:billing-api:2.8.0-rc.1
  com.acme:billing-common:2.8.0-rc.1
  com.acme:billing-client:2.8.0-rc.1
~~~

Không publish vào production release repository ở giai đoạn này.

### 6.2. Test phase

Khi candidate sẵn sàng, CI gọi move sang UAT:

~~~text
maven-incoming
      |
      | move components with tag
      v
maven-uat
~~~

Tester/deployment test job đọc qua group UAT. Test:
- Functional và integration.
- Compatibility.
- Security policy/SCA.
- License checks.
- Signature/checksum/provenance.
- Smoke test trên môi trường gần production.

Nếu một bước fail, candidate được hold hoặc discard theo quyết định có thẩm quyền. Không tự động xóa ngay khi một test tạm thời timeout; cần phân biệt lỗi môi trường với lỗi artifact.

### 6.3. Release phase

Sau khi UAT và approvals đạt, CI/release manager move build sang production hosted:

~~~text
maven-uat
    |
    | approved move by tag
    v
maven-releases
~~~

Consumer production chỉ dùng group/repository được phê duyệt. Ghi lại:
- Tag.
- Build ID.
- Source commit.
- Destination repository.
- Danh sách component.
- Approval và approver.
- Timestamp.
- Digest/manifest.
- API response và log reference.

### 6.4. Discard candidate

Nếu build fail và không cần giữ trong UAT/incoming, Staging delete endpoint có thể xóa component khớp tiêu chí tìm kiếm/tag. Đây là thao tác destructive. Cần kiểm tra:
- Tag chỉ match build bị loại.
- Repository scope đúng.
- Không có release khác dùng chung tag.
- Approval/chính sách retention cho phép.
- Candidate không còn được tester hoặc incident team giữ làm bằng chứng.

Không dùng delete endpoint như cleanup mặc định cho mọi build cũ. Cleanup policy và lifecycle retention có thể phù hợp hơn cho việc dọn định kỳ.

## 7. REST API move và delete

### 7.1. Move theo tag

Tài liệu Sonatype minh họa endpoint:

~~~http
POST /service/rest/v1/staging/move/uat?tag=project-abc-142
~~~

Ví dụ curl trong lab:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --request POST \
  "https://nexus.example.internal/service/rest/v1/staging/move/uat?tag=billing-api-build-8421"
~~~

Path repository đích trong ví dụ là uat. Query tag chọn nhóm component cần move. Trong production:
- Lấy URL và parameter từ Swagger đúng instance.
- Encode query parameter đúng chuẩn URL.
- Dùng identity chỉ có quyền move theo workflow.
- Kiểm tra source/destination repository và version policy.
- Kiểm tra response body, không chỉ HTTP 200.
- Đối chiếu component list trước/sau.

Tài liệu API có thể hỗ trợ thêm search criteria khác ngoài tag. Không tự tạo biểu thức search khi chưa kiểm tra schema.

### 7.2. Delete theo tag

Endpoint:

~~~http
POST /service/rest/v1/staging/delete?tag=billing-api-build-8421
~~~

Ví dụ:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --request POST \
  "https://nexus.example.internal/service/rest/v1/staging/delete?tag=billing-api-build-8421"
~~~

Không chạy lệnh minh họa trên production. Trước khi delete:
1. Preview danh sách component matching tag bằng API/search.
2. Xác nhận repository scope.
3. Xác nhận tag duy nhất.
4. Lưu manifest/component IDs và approval.
5. Gọi delete trong lab hoặc production change được duyệt.
6. Kiểm tra response liệt kê component đã xóa.
7. Xác minh release khác không bị ảnh hưởng.

### 7.3. API move là thao tác có tác động trạng thái

Không retry POST mù quáng. Nếu request timeout, move có thể đã hoàn tất ở server nhưng client chưa nhận response. Trước khi gọi lại:
- Query destination repository.
- Kiểm tra component/tag ở source và destination.
- Đối chiếu API response nếu có request ID/log.
- Xác định trạng thái hiện tại.
- Chỉ tiếp tục khi biết call trước đã thành công, thất bại hay dở dang.

Thiết kế job có idempotency ở cấp workflow: query trạng thái, kiểm tra target, ghi movement record rồi mới quyết định bước tiếp.

### 7.4. Authorization

Staging/tagging có privilege riêng. Non-admin cần quyền phù hợp với operation. Không cấp nx-admin cho pipeline chỉ để gọi một endpoint move. Tách:
- Identity upload vào incoming.
- Identity tag/select build.
- Identity move/promote.
- Identity delete/discard.
- Identity chỉ read cho consumer.

Nếu dùng cùng một CI service account, role chỉ nên chứa những action thực sự cần cho pipeline đó và không được đưa vào PR job không tin cậy.

## 8. Version policy và các giới hạn staging

### 8.1. Chỉ move giữa repository cùng version policy

Staging chỉ hỗ trợ chuyển giữa các repository có cùng version policy. Không chuyển từ snapshot repository sang release repository bằng staging move.

Ví dụ:
- maven-incoming với version policy Release → maven-uat Release → maven-releases Release.
- Snapshot candidate cần ở hệ snapshot tương thích, không move sang Release bằng endpoint staging.

Trước khi tạo pipeline, đối chiếu version policy của source và destination. Nếu khác nhau, thiết kế cơ chế phát hành phù hợp thay vì gọi move và chờ lỗi.

### 8.2. Hosted formats được hỗ trợ

Tài liệu Staging hiện hành liệt kê các hosted repository format hỗ trợ:

| Format | Staging support |
| --- | --- |
| Apt | Có |
| Docker | Có, với giới hạn cấu hình |
| Helm | Có |
| Maven | Có |
| npm | Có |
| NuGet | Có |
| PyPI | Có |
| Raw | Có |
| Yum | Có |

Đây là danh sách format trong tài liệu hiện hành; xác minh Nexus version/entitlement đang chạy trước khi triển khai.

Không suy ra rằng mọi repository type hoặc mọi tính năng format đều có thể move như nhau. Staging áp dụng cho hosted repository theo capability đã hỗ trợ.

### 8.3. Docker writable member của group có giới hạn đặc biệt

Staging move không được hỗ trợ với Docker hosted repository được cấu hình làm writable member của Docker group repository. Gọi move cho repository thuộc trường hợp này sẽ lỗi.

Nguyên nhân liên quan cách Docker image deployment hoạt động: image gồm tag, manifest và layers. Khi deploy qua Docker group, manifest/layer đã tồn tại trong bất kỳ member nào có thể không được upload vào target hosted repository. Docker client kiểm tra file từ remote trước khi upload; vì vậy một số layer có thể đã có trong proxy hoặc repository khác ngoài tập component được tag.

Trước khi dùng staging cho Docker:
- Kiểm tra hosted repository có là writable member của Docker group không.
- Thiết kế endpoint push/pull tách biệt.
- Không giả định move batch có thể tái tạo toàn bộ manifest/layers.
- Kiểm tra image digest, manifest và layer sau promotion.
- Thử end-to-end trong lab với cấu hình tương đương production.

### 8.4. Repository format và version compatibility

Bảng format hỗ trợ không đồng nghĩa mọi client, endpoint hoặc deployment configuration đều tương thích. Cần test:
- Source và destination format.
- Version policy.
- Docker group membership.
- Path collision.
- Group consumer sau move.
- Download và checksum/digest sau promotion.
- Các task/cleanup policy không làm mất candidate.

Nguồn giới hạn: [Sonatype Staging](https://help.sonatype.com/en/staging.html).

## 9. Repository layout và visibility theo stage

### 9.1. Hosted và group cho mỗi giai đoạn

Một layout có thể là:

~~~text
maven-incoming       hosted
maven-uat            hosted
maven-releases       hosted

maven-dev-group      group
  - maven-incoming
  - maven-proxy

maven-uat-group      group
  - maven-uat
  - maven-proxy

maven-prod-group     group
  - maven-releases
  - maven-proxy
~~~

Các group cho consumer một endpoint theo stage. Thành phần trong group có thể được điều chỉnh mà không bắt client đổi URL, miễn là access policy vẫn đúng.

### 9.2. Quyền theo stage

| Identity | Incoming | UAT | Releases |
| --- | --- | --- | --- |
| CI publisher | Add | Không | Không |
| Developer | Read theo policy | Không hoặc read hạn chế | Không hoặc read |
| UAT tester | Không | Read | Không |
| Release manager | Read/browse và promotion theo workflow | Read/browse và promotion | Theo approval |
| Production consumer | Không | Không | Read |
| Cleanup operator | Theo quy trình | Theo retention | Quyền hẹp, có approval |

Đây là ma trận thiết kế gợi ý. Quyền thực tế phải xét privilege cộng dồn, group membership, anonymous access và action riêng trên repository.

### 9.3. Không expose incoming cho consumer production

Production group không nên chứa incoming/uat nếu các candidate chưa được duyệt có thể resolve từ đó. Đây là lỗi configuration có thể vô hiệu hóa mục tiêu staging dù API move hoạt động đúng.

Kiểm tra:
- Group member list.
- Anonymous/default role.
- Consumer URL.
- Direct member URL.
- Cache của package manager.
- Role của production deploy identity.

## 10. Tagging và metadata cho audit

### 10.1. Thông tin cần truy vết

Một build tag có thể đi kèm các trường:
- Project/service.
- CI pipeline và run ID.
- Git commit.
- Build timestamp.
- Release candidate/version.
- SBOM/report URL.
- Provenance/attestation reference.
- Approval/change ID.
- Owner/team.

Không đưa secret, token, password, private key hoặc dữ liệu có độ nhạy cao vào tag attributes.

### 10.2. Tag không thay release manifest

Tag gom component. Release manifest mô tả artifact cụ thể và digest. Một manifest có thể chứa:

~~~json
{
  "release": "billing-api-2.8.0",
  "buildTag": "billing-api-build-8421",
  "sourceCommit": "a1b2c3d4",
  "artifacts": [
    {
      "repository": "maven-releases",
      "path": "com/acme/billing-api/2.8.0/billing-api-2.8.0.jar",
      "sha256": "replace-with-real-digest"
    }
  ]
}
~~~

Các giá trị là placeholder. Manifest cần được tạo từ pipeline thật, lưu ở nơi có quyền phù hợp và ký nếu assurance yêu cầu.

### 10.3. Giữ evidence qua promotion

Khi component được move:
- Giữ build tag theo policy.
- Lưu danh sách component/asset trước move.
- Lưu destination repository và thời gian.
- Ghi actor/service account thực hiện.
- Lưu approval và pipeline run.
- Sau move, tải thử một số asset đại diện và so digest.
- Ghi trạng thái complete/partial/failed.

Đừng giả định tag tự động chứa đầy đủ provenance hoặc chứng minh phê duyệt.

## 11. Cleanup và retention theo lifecycle

### 11.1. Candidate và release có vòng đời khác nhau

| Stage | Retention gợi ý |
| --- | --- |
| Incoming | Ngắn; giữ build đang kiểm thử và cần tái hiện |
| UAT | Giữ theo thời gian acceptance/review |
| Production release | Giữ theo vòng đời hỗ trợ, rollback và audit |
| Failed candidate | Giữ ngắn để điều tra; sau đó cleanup theo policy |
| Tag | Dọn khi không còn consumer/process/audit cần |
| Release evidence | Theo policy audit/compliance |

Đây là gợi ý, không phải số ngày mặc định. Owner, SLA, rollback và nghĩa vụ lưu trữ quyết định retention thực tế.

### 11.2. Kết hợp Cleanup Policies

Staging có thể phối hợp Cleanup Policies để làm sạch repository theo lifecycle. Ví dụ incoming có thể dọn build cũ nhanh hơn production releases. Trước khi áp dụng:
- Xác định repository stage và owner.
- Kiểm tra component được tag còn ở stage nào.
- Bảo đảm cleanup không xóa candidate đang UAT.
- Giữ bản release theo chính sách rollback/audit.
- Test policy trên lab và review danh sách match.

### 11.3. Cleanup tags

Tag không còn dùng có thể tích lũy. Sonatype khuyến nghị dùng Admin - Cleanup tags task cho tag cũ/không dùng và chọn naming scheme ngắn để giảm collision/chi phí. Không xóa tag chỉ dựa tuổi nếu release record còn tham chiếu tag.

## 12. Nâng cấp từ Nexus Repository 2

### 12.1. Nexus 2 staging không tương thích mô hình Nexus 3

Staging Nexus Repository 3 được thiết kế lại so với Nexus Repository 2 và không tương thích trực tiếp với Nexus 2 staging. Nexus 2 có các staging repository theo build; Nexus 3 sử dụng hosted repository, tags và REST endpoints như building blocks.

Không giả định:
- Staging repository cũ được tự động chuyển thành tag.
- Rules hoặc workflow cũ hoạt động như cũ.
- In-flight staging repositories tự được migrate.
- Script promotion Nexus 2 dùng được với endpoint Nexus 3.

### 12.2. Checklist migration

1. Lập danh sách Nexus 2 staging repositories đang hoạt động.
2. Xác định candidate/build chưa release.
3. Lưu metadata, ownership và approval.
4. Thiết kế hosted repository cho từng lifecycle stage trong Nexus 3.
5. Định nghĩa naming convention cho tag.
6. Map CI pipeline sang REST API mới.
7. Kiểm tra privilege/tagging role.
8. Test move/delete và version policy.
9. Xác minh consumer endpoint/visibility.
10. Có kế hoạch cho in-flight candidate trước khi chuyển hệ thống.

Tài liệu: [Upgrading Staging](https://help.sonatype.com/en/upgrading-staging.html).

## 13. Troubleshooting staging và tagging

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xác minh |
| --- | --- | --- |
| Không thấy Staging UI/API | Edition/entitlement không hỗ trợ hoặc version khác | Feature matrix, license và Swagger |
| POST tag trả 403 | Thiếu nx-tags privilege | Kiểm tra role và API security |
| Move trả 404 | Sai repository đích hoặc path/URL | Kiểm tra endpoint và repository tồn tại |
| Move trả 400/validation error | Search/tag/version policy không hợp lệ | Đọc response body và repository settings |
| Move từ snapshot sang release thất bại | Version policy khác nhau | Kiểm tra source/destination version policy |
| Docker move lỗi | Hosted là writable member của Docker group | Kiểm tra Docker group configuration |
| Một phần component không được move | Build tag chưa gắn đủ component hoặc query không match | So component manifest và tag listing |
| Move thành công nhưng consumer chưa thấy | Group member/permission/cache chưa đúng | Kiểm tra direct destination, group và client cache |
| Tag trùng giữa build | Naming convention không unique | Query tag/component mapping |
| Delete xóa nhầm component | Tag dùng chung hoặc search quá rộng | Audit selector, preview và change record |
| POST timeout nhưng không rõ đã move chưa | Server xử lý xong nhưng client mất response | Query source/destination trước khi retry |
| Candidate không được UAT nhìn thấy | UAT group thiếu member hoặc tester thiếu read | Group membership và RBAC |
| Production consumer thấy incoming | Production group chứa member chưa được duyệt | Kiểm tra member list và anonymous privilege |
| Tag/attribute tăng làm chậm | Tag dài hoặc attributes lớn/nhiều | Audit tag lifecycle và cleanup task |
| Nexus 2 script không chạy trên Nexus 3 | API/model staging đã thay đổi | Tham khảo migration guide và API Reference |

### 13.1. Runbook khoanh vùng

1. Xác nhận Nexus version, edition và entitlement.
2. Xác nhận source/destination đều là hosted repository được hỗ trợ.
3. Kiểm tra format và version policy.
4. Kiểm tra tag tồn tại và component mapping.
5. Kiểm tra identity có privilege tagging/move/delete phù hợp.
6. Kiểm tra Docker writable group member nếu là Docker.
7. Đọc response body và Nexus logs.
8. Nếu timeout, query trạng thái trước khi retry.
9. Kiểm tra group visibility và client cache.
10. Lưu evidence và cập nhật release record.

## 14. Bài thực hành: tạo build tag và promote qua hai stage

### 14.1. Bối cảnh lab

Lab có entitlement hỗ trợ Staging/Build Promotion và ba Maven hosted repository:

~~~text
maven-incoming-lab
maven-uat-lab
maven-releases-lab
~~~

Có group:
~~~text
maven-uat-group-lab
  - maven-uat-lab
maven-prod-group-lab
  - maven-releases-lab
~~~

Tạo một release candidate gồm ít nhất hai component Maven.

Nếu lab dùng Community Edition không có Staging entitlement, hoàn thành phần đánh giá edition và mô phỏng workflow ngoài Nexus; không báo rằng native staging đã chạy.

### 14.2. Phần A — Kiểm tra capability

1. Ghi edition, Nexus version và deployment model.
2. Kiểm tra feature matrix/entitlement.
3. Xác nhận Staging/Tagging API trong Swagger instance.
4. Kiểm tra hosted formats và version policy.
5. Kiểm tra destination repositories và group membership.

### 14.3. Phần B — Publish build

1. CI build hai component lab.
2. Upload cả hai vào maven-incoming-lab.
3. Lưu component IDs và manifest.
4. Tạo tag duy nhất, ví dụ billing-api-build-8421.
5. Gắn tag cho từng component.
6. Query tag và xác nhận có đúng hai component.
7. Ghi pipeline run ID và source commit.

### 14.4. Phần C — Promote vào UAT

Dùng endpoint move trong lab:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_MOVE_USER:$NEXUS_MOVE_TOKEN" \
  --request POST \
  "https://nexus.example.internal/service/rest/v1/staging/move/maven-uat-lab?tag=billing-api-build-8421"
~~~

Sau khi gọi:
- Kiểm tra response body.
- Xác nhận component ở maven-uat-lab.
- Tải artifact qua maven-uat-group-lab.
- So checksum với manifest.
- Chạy integration/acceptance tests.

Không gọi lại nếu timeout trước khi query trạng thái source/destination.

### 14.5. Phần D — Promote production hoặc discard

Nếu UAT đạt:
1. Lưu approval của tester/release manager.
2. Gọi move từ repository phù hợp đến maven-releases-lab theo workflow.
3. Xác nhận consumer qua maven-prod-group-lab tải đúng component.
4. So checksum và ghi release record.

Nếu UAT không đạt:
1. Giữ evidence test fail.
2. Xác nhận tag chỉ chọn candidate này.
3. Review retention/approval.
4. Dùng delete endpoint trong lab nếu quyết định discard.
5. Xác nhận artifact không còn trong stage bị xóa.
6. Giữ release evidence theo policy.

### 14.6. Phần E — Thử giới hạn

Trong lab riêng:
- Cố move từ snapshot policy sang release policy để thấy validation.
- Kiểm tra tag bị trùng.
- Kiểm tra component bị bỏ sót khi không gắn tag.
- Thử quyền read-only gọi move/tag.
- Nếu có Docker lab, kiểm tra writable member của Docker group và ghi nhận staging limitation.
- Kiểm tra Community Edition không expose Staging capability nếu dùng edition đó.

Không thử thao tác delete hoặc thay group production.

### 14.7. Phiếu bằng chứng

~~~text
Nexus version:
Edition/deployment/entitlement:
Staging API available:
Tagging API available:
Source hosted repository:
Destination hosted repository:
Format:
Source version policy:
Destination version policy:
Build tag:
Pipeline run ID:
Git commit:
Component IDs/count:
Tag verification:
Move request/status:
Move response:
UAT test result:
Approval reference:
Production move result:
Checksum verification:
Discard/delete result (nếu có):
Docker group writable member check:
Nexus log/audit reference:
Known limitations:
Reviewer/owner:
~~~

### 14.8. Checklist nghiệm thu

| Hạng mục | Bằng chứng đạt |
| --- | --- |
| Edition được xác nhận | Feature matrix và entitlement |
| Staging/Tagging capability | API/UI đúng với instance |
| Repository layout | Hosted riêng cho incoming/UAT/release |
| Version policy | Source/destination tương thích |
| Format support | Nằm trong danh sách được hỗ trợ |
| Build tag unique | Tag mapping trùng manifest |
| Component tagging | Đúng cấp component |
| Promotion | Move response và destination được xác minh |
| Quality gate | Test/approval trước production |
| Discard safety | Tag scope và approval được kiểm tra |
| Visibility | Group từng stage đúng member/RBAC |
| Auditability | Build ID, commit, tag, approval, digest |
| Docker caveat | Writable group member được kiểm tra nếu áp dụng |
| Cleanup | Retention và tag cleanup có owner |

## 15. Câu hỏi tự đánh giá

1. Staging giải quyết vấn đề gì trong lifecycle artifact?
2. Vì sao cần hosted repository riêng cho incoming, UAT và production?
3. Tag giúp gom nhiều component của một build như thế nào?
4. Tag áp dụng ở cấp component hay asset?
5. Staging & Build Promotion có ở Community Edition không?
6. Pro và Pro+ khác Community về capability này ra sao?
7. Những hosted format nào được tài liệu Staging hiện hành hỗ trợ?
8. Vì sao không move từ snapshot repository sang release repository?
9. Tại sao Docker hosted là writable member của Docker group không hỗ trợ staging move?
10. Move endpoint và delete endpoint khác mục đích thế nào?
11. Vì sao phải query trạng thái trước khi retry move POST bị timeout?
12. Group repository có vai trò gì với visibility theo stage?
13. Vì sao staging không thay unit/integration/security testing?
14. Nexus 2 staging khác Nexus 3 staging như thế nào?
15. Những metadata/evidence nào cần lưu để trả lời build nào đã được promote production?

**Tiêu chí hoàn thành:** người học đánh giá đúng edition/entitlement trước khi thiết kế staging, tạo tag duy nhất cho component của build, hiểu giới hạn format/version policy/Docker group, xây dựng incoming → UAT → release workflow qua REST API, và chứng minh promotion/discard bằng component list, API response, checksum, approval cùng audit evidence.
