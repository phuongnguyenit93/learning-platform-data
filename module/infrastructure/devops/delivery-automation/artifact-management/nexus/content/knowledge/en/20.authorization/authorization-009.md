# Phân tách quyền xuất bản release với xóa hoặc ghi đè dữ liệu

## 1. Mục tiêu và phạm vi

Trong Sonatype Nexus Repository, quyền phát hành artifact và quyền thay đổi hoặc xóa artifact có tác động rất khác nhau. Một CI publisher cần đưa release đã kiểm thử vào repository; điều đó không có nghĩa pipeline phải được phép xóa component, thay đổi nội dung release đã phát hành hoặc quản trị repository.

Bài học thuộc chương **Phân quyền**, tập trung **phân tách quyền xuất bản release với xóa hoặc ghi đè dữ liệu**. Nội dung gồm thiết kế role/privilege theo vòng đời artifact, cấu hình Hosted/Group, deployment policy, khác biệt theo format, service account cho CI, audit và quy trình sửa lỗi có kiểm soát.

Sau bài học, bạn có thể:

1. Phân biệt quyền add, edit, delete, read, browse và repository administration.
2. Thiết kế role publisher chỉ đủ publish vào Hosted được giao.
3. Tách release publish khỏi delete/redeploy/overwrite và quản trị cấu hình.
4. Dùng deployment policy và format-specific controls để bảo vệ release đã phát hành.
5. Thiết kế quy trình staging → validation → promotion/release có dấu vết.
6. Kiểm thử quyền dương tính và âm tính bằng service account riêng.
7. Audit, xử lý yêu cầu xóa hoặc rollback mà không trao quyền phá hủy rộng cho CI.
8. Áp dụng mô hình phù hợp cho Maven, npm, Docker, PyPI, APT, Yum, NuGet và Raw.

> **Nguyên tắc xuyên suốt:** tài khoản được phép phát hành một phiên bản không mặc nhiên được phép xóa hoặc thay đổi phiên bản đó sau phát hành. Quyền destructive phải được giới hạn theo vai trò, repository, thời điểm và quy trình phê duyệt.

## 2. Vì sao phải tách publish với delete/overwrite?

Một artifact release là đầu vào của CI/CD, production deployment, SBOM/signature verification, audit, incident response và rollback. Nếu một token vừa có quyền publish vừa có quyền delete/redeploy, pipeline bị xâm phạm có thể thay nội dung cùng version mà không tạo release mới, xóa component production đang sử dụng, phá dependency graph hoặc làm mất bằng chứng điều tra.

Tách quyền giới hạn tác động của credential bị lộ và làm rõ trách nhiệm. Publisher hoàn thành công việc release; destructive action cần operator hoặc workflow riêng có phê duyệt và audit.

### 2.1. Phân loại thao tác

| Thao tác | Mục đích | Tác động | Vai trò phù hợp |
|---|---|---|---|
| Read | Tải asset | Không thay đổi repository | Consumer |
| Browse | Xem component/metadata | Không thay đổi repository | Developer/auditor |
| Add | Tạo component/asset mới | Thêm dữ liệu | Publisher |
| Edit | Cập nhật dữ liệu/cấu hình được phép | Có thể thay đổi nội dung hiện có | Operator có scope |
| Delete | Xóa asset/component | Có thể làm consumer/build hỏng | Repository operator qua approval |
| Redeploy/overwrite | Đưa lại cùng version/tag/path | Có nguy cơ thay đổi artifact đã phát hành | Chỉ quy trình ngoại lệ |
| Repository administration | Tạo/xóa/chỉnh recipe, member, blob store/policy | Ảnh hưởng nhiều consumer | Nexus administrator/operator |

Ý nghĩa cụ thể của privilege add, edit, delete phụ thuộc format và API. Không giả định privilege có cùng tác dụng trên Maven, Docker, Raw, npm hay PyPI. Kiểm tra privilege matrix và thử trên đúng repository/build.

### 2.2. Luồng quyền khái quát

~~~mermaid
flowchart TD
    A["CI tạo artifact"] --> B["Test, scan, checksum, attest"]
    B --> C{"Release gate đạt?"}
    C -->|Không| D["Dừng pipeline / giữ ở staging"]
    C -->|Có| E["Publisher: add vào Hosted release"]
    E --> F["Consumer: read qua Group"]
    F --> G["Production sử dụng release"]
    G --> H{"Có yêu cầu xóa/thay đổi?"}
    H -->|Không| I["Giữ artifact bất biến"]
    H -->|Có| J["Ticket + owner + impact review"]
    J --> K["Operator độc lập phê duyệt/thực hiện"]
    K --> L["Audit + verify consumer + rollback record"]
~~~

Publisher và operator là hai trách nhiệm khác nhau. Trong tổ chức nhỏ, cùng một người có thể đảm nhiệm hai vai trò theo quy trình, nhưng credential và thời điểm sử dụng vẫn nên tách.

## 3. Mô hình quyền theo nguyên tắc least privilege

### 3.1. Các vai trò đề xuất

| Role | Phạm vi | Quyền chính | Không cấp |
|---|---|---|---|
| release-consumer | Group đọc | Read/browse | Add/edit/delete |
| release-publisher-team-a | Một Hosted của Team A | Add; edit nếu format/workflow yêu cầu và đã kiểm chứng | Delete, repository admin, quyền kho khác |
| release-approver | Quy trình release | Phê duyệt promotion/ngoại lệ | Admin toàn Nexus mặc định |
| artifact-operator | Repository được giao | Delete/redeploy ngoại lệ sau approval | Admin hệ thống không liên quan |
| security-auditor | Metadata/audit cần thiết | Read/browse/search/audit theo entitlement | Publish/delete |
| nexus-admin | Toàn instance | Cấu hình hệ thống, realms, repositories, roles | Dùng trong CI thông thường |

Tên role chỉ là convention gợi ý. Tạo role theo team, environment và repository thực tế; không dùng một publisher account chung cho mọi pipeline.

### 3.2. Mô hình luồng release

~~~mermaid
flowchart TD
    A["Build artifact"] --> B["Test + scan + SBOM"]
    B --> C["Calculate digest/checksum"]
    C --> D["Release approval"]
    D --> E["CI release publisher"]
    E --> F["Hosted release repository"]
    F --> G["Read-only verification via Group"]
    G --> H["Record release manifest"]
    H --> I["Deploy by version/digest"]
    I --> J{"Need destructive change?"}
    J -->|No| K["Keep release immutable"]
    J -->|Yes| L["Ticket + independent operator"]
    L --> M["Audit + consumer verification"]
~~~

### 3.3. Hosted, Proxy và Group

**Hosted** thường là đích push/upload của CI. Có thể chia theo maturity:

~~~text
maven-snapshots
maven-releases
npm-internal
docker-release
pypi-internal
~~~

Tách snapshots khỏi releases giúp policy và quyền khác nhau. Publisher có thể có quyền upload snapshot trong development, nhưng chỉ release pipeline được add vào release Hosted sau khi gate đạt.

**Proxy** cache artifact từ remote. CI consumer thường chỉ cần read; không cấp quyền sửa/xóa cache cho build job. Cache invalidation hoặc điều chỉnh remote URL là công việc vận hành.

**Group** gộp Hosted/Proxy để consumer đọc từ một URL:

~~~text
maven-public
  ├── maven-releases
  ├── maven-snapshots
  └── maven-central-proxy
~~~

Consumer chỉ cần read/browse Group. Publisher upload vào Hosted cụ thể. Không cấp add/delete trên Group hoặc mọi member khi pipeline chỉ cần phát hành vào một Hosted.

### 3.4. Staging và release

| Vùng | Repository | Ai ghi? | Policy |
|---|---|---|---|
| Staging | Hosted thử nghiệm | CI build/test | Cho phép publish lặp theo convention |
| Release | Hosted production | Release publisher đã qua approval | Disable redeploy/immutable tag/version nếu format hỗ trợ |

Promotion từ staging sang release phải giữ được digest/checksum, metadata và provenance. Kiểm tra hành vi format và privilege cần thiết của API/công cụ promotion. Không cho CI tự xóa artifact release khi promotion thất bại.

## 4. Privileges và phạm vi quyền

Các repository-view privileges thường có dạng:

~~~text
nx-repository-view-<format>-<repository>-read
nx-repository-view-<format>-<repository>-browse
nx-repository-view-<format>-<repository>-add
nx-repository-view-<format>-<repository>-edit
nx-repository-view-<format>-<repository>-delete
~~~

Ví dụ cụ thể phụ thuộc format/repository. Tạo privilege từ Administration → Security → Privileges và xác nhận tên/scope trong chính instance.

### 4.1. Cách nghĩ an toàn khi cấp quyền

- **Read/browse:** cấp cho consumer theo Group hoặc repository cần tải.
- **Add:** cấp cho publisher để tạo artifact/component mới trên Hosted.
- **Edit:** chỉ cấp khi thao tác upload/update format thực sự yêu cầu; xác minh rằng quyền này không mở rộng destructive capability ngoài dự kiến.
- **Delete:** không cấp cho CI publisher thông thường. Dành cho operator có quy trình phê duyệt.
- **Repository admin:** tách khỏi quyền publish artifact; không cần cho Maven deploy hoặc Docker push.

Không suy rằng chỉ cần bỏ privilege delete là đã bảo đảm immutable. Nếu format cho phép thay cùng version/tag qua add/edit hoặc deployment policy vẫn cho redeploy, cần kiểm soát thêm ở repository và CI.

### 4.2. Content Selector

Nếu một Hosted chứa package nhiều team, dùng Content Selector (khi format/edition hỗ trợ) để giới hạn privilege theo repository/path/coordinate. Ví dụ publisher Team A chỉ được thao tác trên namespace:

~~~text
com/acme/team-a/**
~~~

Selector phải gắn vào privilege phù hợp. Kiểm thử riêng add/edit/delete; selector được thiết kế cho read không tự động giới hạn privilege write. Nếu layout không thể scope an toàn, tách Hosted theo team sẽ dễ audit hơn.

## 5. Repository policy bảo vệ release bất biến

### 5.1. Disable redeploy

Nexus có deployment policy cho một số format, thường gồm Allow redeploy và Disable redeploy. Một số Docker configuration có tùy chọn chỉ cho phép redeploy một tag cụ thể như latest. Tên tùy chọn và mức áp dụng khác nhau theo format/version. Kiểm tra UI/API của repository được dùng, không coi đây là global toggle có cùng semantics trên mọi format.

### 5.2. Immutable release và versioning

Một release nên có định danh bất biến:

| Format | Định danh release |
|---|---|
| Maven | GAV (groupId, artifactId, version, classifier/extension) |
| npm | Package name và version |
| PyPI | Normalized project name và version/distribution |
| NuGet | Package ID và version |
| Docker | Image path + tag + manifest digest |
| Raw | Path/object name và checksum |
| APT | Package/version/architecture + Release metadata |
| Yum | NEVRA + repodata + signature |

Nếu nội dung cần thay đổi, phát hành **version mới** và lưu liên kết tới version cũ. Không dùng cùng version để sửa nhanh binary đã phát hành.

### 5.3. Docker là trường hợp riêng

Docker image tag thường mutable tùy repository policy. Tag latest, stable hoặc production có thể trỏ tới manifest khác khi được redeploy. Để release có thể tái lập:

- Dùng version tag riêng, ví dụ 1.8.4.
- Lưu manifest digest trong release manifest/deployment record.
- Bật Disable redeploy cho release tag nếu phù hợp; chỉ cho phép mutable alias nếu policy cho phép.
- Consumer production pin digest thay vì chỉ dùng latest.
- Tách quyền publish release tag và quyền cập nhật alias.

Tag immutability không thay thế kiểm tra signature/provenance. Digest là định danh nội dung; quyền thay tag và quyền xóa image vẫn phải được kiểm soát riêng.

## 6. Format-specific safeguards

Không phải mọi format xử lý overwrite giống nhau. Bảng dưới đây là checklist thiết kế; feature chính xác phụ thuộc recipe/build.

| Format | Định danh | Kiểm soát cần xem | Mô hình quyền |
|---|---|---|---|
| Maven | GAV + classifier/extension | Release/Snapshot repository, deployment policy, redeploy behavior | Publisher add; edit/delete riêng |
| npm | Name + version | Version immutability và dist-tag; tránh republish cùng version | CI publish Hosted; operator xử lý unpublish |
| Docker | Image path + tag + digest | Disable redeploy, mutable alias, manifest/index | Publisher push tag phát hành; alias role riêng |
| PyPI | Project + version + wheel/sdist | Upload cùng version, files thuộc release, index metadata | Twine publisher Hosted; delete riêng |
| NuGet | Package ID + version | Package version, symbols, client behavior | Publisher Hosted; delete qua change |
| Raw | Path/object key | HTTP PUT overwrite semantics và path scope | Add/edit theo path selector; delete operator |
| APT | Package/version/architecture | Hosted signing, distribution/component, rebuild metadata | Publisher upload DEB; key/metadata admin riêng |
| Yum | NEVRA + repodata | Metadata generation, RPM package signing, metadata signing | Publisher PUT RPM; signing/config quyền riêng |

### 6.1. Maven

Tách Maven Releases và Maven Snapshots. Với release repository, chọn deployment policy không cho redeploy theo recipe/version được hỗ trợ. CI release có quyền deploy vào releases sau gate; developer snapshot chỉ ghi vào snapshots. Không cấp privilege delete cho mọi Maven publisher.

Một Maven component có nhiều asset như POM, JAR, sources, javadoc và signatures. Delete một asset riêng có thể làm component không đầy đủ. Khi cần gỡ artifact, operator phải đánh giá toàn bộ component và consumer dependency trước.

### 6.2. npm

npm publish gắn với package version. Dùng version mới cho mọi release mới. Dist-tag như latest là con trỏ phân phối có thể cập nhật, không thay thế version bất biến.

Tách service account publish package khỏi account có quyền quản trị/unpublish. Kiểm thử hành vi với đúng npm client và Nexus recipe; không cho pipeline release tự xóa version đã phát hành.

### 6.3. Docker

Tách endpoint Hosted dùng push khỏi Group dùng pull. Publisher chỉ có quyền push vào repository image được giao. Tách quyền cập nhật mutable tag khỏi version tag; pin production bằng digest.

Nếu có cleanup policy, tránh xóa tag hoặc manifest còn được deployment/rollback tham chiếu. Test multi-architecture index và child manifests trước khi dọn.

### 6.4. PyPI và NuGet

Publisher upload vào Hosted; consumer install qua Group. Package version đã phát hành cần bất biến. Với Python, một version có thể chứa nhiều wheel và sdist; với NuGet có thể có package chính và symbol package. Xóa một asset/version ảnh hưởng consumer, lockfile và reproducibility.

### 6.5. APT, Yum và Raw

APT Hosted tạo metadata được ký; Nexus không ký từng DEB. Yum RPM package signature và metadata signature là hai lớp khác nhau. Tách quyền upload package khỏi quyền thay signing key/rebuild metadata khi workflow cho phép. Với Raw, dùng path-specific scope và kiểm tra PUT có ghi đè object cùng path không.

## 7. Thiết kế service account cho CI/CD

### 7.1. Một principal cho một mục đích

Tránh dùng một tài khoản ci chung cho build, release, cleanup và admin:

| Service account | Nhiệm vụ | Quyền Nexus |
|---|---|---|
| ci-dependency-reader | Resolve dependency | Read/browse Group |
| ci-snapshot-publisher | Publish snapshot | Add vào snapshot Hosted |
| ci-release-publisher | Publish release | Add vào release Hosted sau gate |
| ci-container-publisher | Push Docker image | Add/push vào Docker Hosted mục tiêu |
| cleanup-operator | Dọn artifact theo policy | Chỉ privilege cleanup/delete cần thiết, job riêng |
| nexus-config-operator | Quản trị cấu hình | Repository/security admin trong scope được giao |

Không nhất thiết phải có một account cho mỗi pipeline nếu cùng scope/trust boundary; nhưng không gộp publisher với destructive/admin chỉ vì thuận tiện.

### 7.2. Quản lý credential

- Dùng User Token hoặc service credential được Nexus/format hỗ trợ.
- Lưu token trong CI secret manager; mask log.
- Một token cho một app/job hoặc nhóm job có cùng owner.
- Đặt expiry/rotation, thu hồi khi runner/job không còn tin cậy.
- Không commit token vào source, Docker image, Maven settings mẫu hoặc npmrc.
- Không dùng tài khoản administrator cho deploy.

### 7.3. Release manifest

Release manifest tối thiểu ghi repository URL và format; package/component identity và version/tag; asset paths, SHA-256 hoặc manifest digest; build ID, source commit, pipeline run; approval/change reference; signing key ID hoặc provenance reference; thời điểm publish và publisher identity.

## 8. Promotion và rollback không cần quyền delete thường trực

Một release lỗi không phải lúc nào cũng cần xóa artifact. Các chiến lược ít phá hủy hơn:

1. Dừng rollout hoặc revert deployment về digest/version trước.
2. Đánh dấu release lỗi trong release metadata/catalog.
3. Publish version mới đã sửa.
4. Thay mutable alias/dist-tag nếu policy cho phép, giữ version cũ để audit.
5. Chỉ xóa package khi có yêu cầu chính thức, đánh giá dependency và approval.

### 8.1. Quy trình yêu cầu xóa

Yêu cầu xóa cần ghi artifact coordinates/name/tag/digest và repository; lý do (legal, security, accidental publish, cleanup hoặc corruption); môi trường và consumer bị ảnh hưởng; owner, approver, operator; backup/retention evidence; và kết quả xác minh sau xóa.

Operator kiểm tra component có phụ thuộc hoặc release record còn tham chiếu hay không. Nếu chỉ một asset sai, đánh giá liệu xóa asset có làm component hỏng. Không xóa trực tiếp blob file trong filesystem/object store để thay cho Nexus API/UI.

### 8.2. Ghi đè ngoại lệ

1. Mở change ticket có owner và lý do cụ thể.
2. Xác định repository, component, version và asset.
3. Lưu checksum/digest và bản artifact cũ nếu policy cho phép.
4. Xác định consumer có thể đã cache version cũ.
5. Phê duyệt bởi người không trực tiếp chạy pipeline publish.
6. Operator thực hiện trong cửa sổ có kiểm soát.
7. Xác minh checksum, metadata và consumer.
8. Ghi audit evidence và đóng ngoại lệ.

Không biến exception thành deployment policy mặc định lâu dài.

## 9. Tạo quyền trên Nexus UI

Tên menu có thể khác giữa Nexus One UI và Classic UI; thực hiện theo menu của build đang chạy.

### 9.1. Tạo privilege read/browse cho Group

1. Mở Administration → Security → Privileges.
2. Chọn loại repository-view privilege.
3. Chọn format/repository Group cụ thể.
4. Tạo read và browse privileges theo thao tác consumer cần.
5. Ghi tên privilege vào role consumer.

### 9.2. Tạo publisher privilege cho Hosted

1. Chọn repository-view privilege.
2. Chọn format và Hosted release repository cụ thể.
3. Chỉ bật add; chỉ thêm edit nếu test cho thấy workflow cần.
4. Không chọn delete.
5. Không thêm repository administration privileges.
6. Tạo role publisher và gán cho service account/LDAP group.

### 9.3. Tạo destructive operator role

1. Tạo role riêng cho operator.
2. Gán delete privilege chỉ trên repository cụ thể.
3. Tách permission quản lý repository configuration khỏi artifact delete.
4. Không gán role này cho CI build/release account.
5. Gắn quyền với change/approval và audit.

Nếu UI privilege generator không thể biểu diễn đúng scope, cân nhắc tách repository hoặc dùng Content Selector được hỗ trợ. Không giải quyết bằng wildcard delete rộng.

## 10. REST API và automation quyền

Nexus có Security Management API để quản lý users, roles và privileges. Endpoint/payload thay đổi theo version; dùng System → API trên instance để lấy OpenAPI spec.

Quy trình automation an toàn:

1. Đọc role/privilege hiện hành trước khi thay đổi.
2. Tạo role theo tên rõ ràng, có owner và purpose.
3. Gắn đúng privilege repository-scoped.
4. Gán role vào service account/group.
5. Chạy positive/negative tests bằng principal thực.
6. Ghi diff cấu hình và audit reference.

Ví dụ liệt kê roles (read-only, endpoint tùy Nexus version):

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_AUDIT_USER" \
  -H "Accept: application/json" \
  "https://nexus.example.internal/service/rest/v1/security/roles"
~~~

Không thực hiện POST/PUT/DELETE production chỉ dựa trên mẫu. Kiểm tra schema của instance, dùng service credential scope tối thiểu và có approval nội bộ cho privilege mutations.

## 11. Kiểm thử quyền: positive và negative

Mọi release publisher role phải được kiểm thử theo cả hai hướng:

| Test | Principal | Thao tác | Kỳ vọng |
|---|---|---|---|
| P01 | Release publisher | Add version mới vào Hosted được giao | PASS |
| P02 | Release publisher | Read/verify artifact sau publish | PASS nếu workflow cần |
| N01 | Release publisher | Delete component vừa publish | DENY |
| N02 | Release publisher | Redeploy cùng release version | DENY theo immutable policy |
| N03 | Release publisher | Publish sang Hosted của team khác | DENY |
| N04 | Release publisher | Sửa repository configuration | DENY |
| P03 | Consumer | Pull/download qua Group | PASS |
| N05 | Consumer | Upload vào Hosted | DENY |
| P04 | Operator được phê duyệt | Delete artifact nằm trong ticket scope | PASS |
| N06 | Operator | Delete artifact ngoài scope | DENY |

### 11.1. Phân biệt status code

- **401:** credential/token không hợp lệ, thiếu hoặc không được chấp nhận bởi authentication policy.
- **403:** principal đã được xác định nhưng không có privilege cần thiết.
- **404:** sai URL/content; một số endpoint có thể che việc resource không được phép truy cập.
- **409/400:** có thể là redeploy conflict, validation hoặc request sai; phụ thuộc format/API.

Lưu HTTP status, endpoint đã loại secret, repository, principal, client version và request timestamp. Không ghi header Authorization hoặc token.

### 11.2. Test redeploy an toàn

Thực hiện trên staging/canary repository:

1. Publish artifact version 1.0.0.
2. Ghi checksum/digest.
3. Thử publish lại cùng version với nội dung khác.
4. Xác minh server từ chối hoặc hành vi đúng policy.
5. Thử version mới 1.0.1 và xác minh thành công.
6. Dùng consumer read-only tải lại và so digest.

Không dùng release production hiện hành làm test overwrite.

## 12. Audit, monitoring và phát hiện thay đổi trái phép

Theo dõi:

- Principal nào upload artifact, repository nào, coordinates/path nào, thời gian nào.
- Upload/redeploy cùng version hoặc tag mutable.
- Delete component/asset và người yêu cầu/phê duyệt.
- Thay đổi deployment policy hoặc repository configuration.
- Thay role/privilege/content selector hoặc gán role cho service account.
- Tạo, rotate, revoke hoặc sử dụng credential bất thường.
- Repository storage giảm đột ngột hoặc số component thay đổi không giải thích được.

Đưa log/audit tới hệ thống tập trung theo khả năng Nexus edition/deployment. Gắn sự kiện với CI build ID, commit, release ticket và publisher account để truy nguyên. Cảnh báo khi publisher gọi delete, update cùng version hoặc thao tác ngoài repository scope.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Publisher login được nhưng upload 403 | Thiếu add privilege hoặc role mapping sai | Kiểm tra principal và privilege trên Hosted |
| Publisher upload được nhưng cũng delete được | Role có delete/wildcard rộng hoặc user có role khác | Tính quyền hiệu lực từ mọi role; loại privilege thừa |
| Publisher không thể upload do thiếu edit | Format/client workflow cần edit ngoài add | Thử trên staging; chỉ cấp edit đúng repository nếu chứng minh cần |
| Redeploy cùng Maven release bị từ chối | Disable redeploy đang hoạt động | Đây là hành vi bảo vệ release; phát hành version mới |
| Redeploy Docker tag thành công ngoài ý muốn | Hosted policy cho phép mutable tag/redeploy | Cấu hình tag policy, tách alias, pin digest và tách role |
| npm publish cùng version thất bại | Package version đã tồn tại/immutability | Tăng version; không xóa để publish lại như workflow thường |
| User có quyền trên Hosted khác nhưng không publish được | Scope privilege đúng repository | Gán role publisher cho đúng Hosted |
| Consumer download 403 | Thiếu read/browse trên Group/member permissions | Cấp read scope cho Group/member theo thiết kế |
| Content Selector chặn nhầm | Selector/path pattern không khớp | Thử fixture positive/negative |
| CI release token bị lộ | Secret exposure | Revoke/rotate token, kiểm tra audit và artifact thay đổi |
| Xóa component gây build lỗi | Consumer phụ thuộc artifact đã xóa | Phục hồi theo backup/restore runbook, cập nhật dependency plan |
| Group vẫn thấy artifact cũ sau promote | Cache/metadata hoặc member order | Kiểm tra membership, cache, digest/version |
| 401 khi CI deploy | Credential/realm/token issue | Kiểm tra token, expiry, auth policy |
| 403 khi delete theo ticket | Operator thiếu delete privilege hoặc selector scope | Xác minh approval/scope; không dùng admin token chung |

### 13.1. Role hiệu lực từ nhiều nguồn

Khi user có quyền quá rộng, nguyên nhân có thể là role khác được gán trực tiếp, qua LDAP group hoặc external mapping. Audit tất cả role assignments và anonymous role nếu request không có credential.

Không chỉ nhìn một role rồi kết luận. Tính tập privilege hiệu lực từ mọi role/principal mapping, sau đó kiểm thử bằng đúng credential mà pipeline sử dụng.

## 14. Bài thực hành: release publisher không thể xóa hoặc ghi đè

**Bối cảnh:** tổ chức có Maven Hosted maven-releases, Maven Group maven-public, Docker Hosted docker-release và Docker Group docker-public. CI hiện dùng tài khoản ci-admin có thể deploy, delete và chỉnh repository policy. Security yêu cầu giới hạn tài khoản release.

### Nhiệm vụ A — khảo sát quyền

1. Liệt kê mọi role được gán cho ci-admin, kể cả LDAP/external mapping.
2. Liệt kê privilege của role, tìm add/edit/delete và repository admin.
3. Xác định CI job cần Maven publish, Docker push, consumer read hoặc cleanup.
4. Lập bảng quyền hiện tại và quyền tối thiểu cần có.

### Nhiệm vụ B — tạo role mới

1. Tạo ci-maven-release-publisher với add trên maven-releases.
2. Chỉ thêm edit nếu Maven deployment workflow chứng minh cần.
3. Không cấp delete hoặc repository admin.
4. Tạo ci-docker-release-publisher có quyền push vào docker-release.
5. Cấu hình Docker redeploy policy bảo vệ version tags.
6. Tạo release-consumer read/browse trên Group.
7. Tạo artifact-operator riêng cho delete ngoại lệ.

### Nhiệm vụ C — chuyển pipeline

1. Tạo token riêng cho Maven publisher và Docker publisher.
2. Cập nhật CI secret store; không lưu token trong repository.
3. Chạy publish thử vào staging/canary.
4. Xác minh release artifact qua Group bằng read-only credential.
5. Thu hồi ci-admin khỏi pipeline sau khi xác minh.
6. Lưu release manifest chứa digest/checksum và build identity.

### Nhiệm vụ D — negative tests

- Maven publisher deploy version mới vào Maven Releases: PASS.
- Maven publisher redeploy cùng GAV với nội dung khác: DENY theo policy.
- Maven publisher delete component: DENY.
- Docker publisher push version tag mới: PASS.
- Docker publisher cập nhật mutable alias khi không được giao: DENY.
- Docker publisher delete image/tag: DENY.
- Consumer pull qua Group: PASS.
- Consumer push vào Hosted: DENY.
- Operator xóa artifact ngoài ticket scope: DENY.

### Kết quả cần nộp

| Bằng chứng | Yêu cầu |
|---|---|
| Role matrix | User/service account → role → privilege |
| Repository policy | Redeploy policy và format-specific setting |
| CI config | Chỉ dùng token publisher scope hẹp |
| Release manifest | Version, path, checksum/digest, build ID |
| Positive tests | Publish và consumer download thành công |
| Negative tests | Delete/overwrite/repository admin bị từ chối |
| Audit record | Có publisher identity, thời gian và release reference |

**Tiêu chí đạt:** publisher có thể hoàn thành release nhưng không thể xóa, ghi đè ngoài policy hoặc quản trị repository; operator thực hiện destructive action theo change control; consumer vẫn tải artifact qua Group.

## 15. Checklist production

- [ ] Publisher và destructive operator là vai trò/credential riêng.
- [ ] CI không dùng tài khoản nx-admin hoặc admin chung.
- [ ] Read/browse chỉ cấp cho consumer trên Group/repository cần thiết.
- [ ] Add được giới hạn vào Hosted cụ thể.
- [ ] Edit chỉ cấp khi workflow chứng minh cần và đã kiểm thử.
- [ ] Delete không nằm trong publisher role.
- [ ] Repository administration tách khỏi artifact publish/delete.
- [ ] Deployment policy/redeploy controls được kiểm tra cho từng format.
- [ ] Maven snapshots và releases được tách.
- [ ] Docker version tags/digest và mutable aliases có policy riêng.
- [ ] npm/PyPI/NuGet release version được quản lý theo nguyên tắc immutable.
- [ ] Raw path, APT distribution/signing và Yum Repodata/signing được bảo vệ đúng scope.
- [ ] Content Selector được test positive/negative nếu dùng.
- [ ] CI token được lưu secret manager, expiry/rotation/revocation có owner.
- [ ] Release manifest lưu version, checksum/digest, build ID và provenance.
- [ ] Delete/redeploy ngoại lệ có ticket, approval, backup/impact assessment.
- [ ] Có positive/negative test sau mỗi thay đổi role/policy.
- [ ] Audit log ghi publisher, artifact, repository và destructive action.
- [ ] Có phương án rollback/deploy version trước; không dựa vào xóa artifact.

## 16. Tài liệu tham khảo chính thức

1. [Sonatype — Access Control](https://help.sonatype.com/en/access-control.html): role, privilege, authorization và least privilege.
2. [Sonatype — Repository Management](https://help.sonatype.com/en/repository-management.html): Hosted/Proxy/Group và repository configuration.
3. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): deployment policy và field theo format.
4. [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): Maven Hosted/Proxy/Group và release/snapshot workflows.
5. [Sonatype — Docker Registry](https://help.sonatype.com/en/docker-registry.html): Docker authentication, push/pull và repository settings.
6. [Sonatype — Hosted Repository for Docker](https://help.sonatype.com/en/hosted-repository-for-docker.html): redeploy/tag policy cho Docker Hosted.
7. [Sonatype — Security Management API](https://help.sonatype.com/en/security-management-api.html): quản lý users, roles và privileges.
8. [Sonatype — User Tokens](https://help.sonatype.com/en/user-tokens.html): token cho service/client authentication và lifecycle.

**Ghi nhớ:** cấp quyền publish không đồng nghĩa cấp quyền xóa hoặc ghi đè. Publisher chỉ cần quyền add vào Hosted cụ thể; consumer chỉ cần read/browse qua Group; delete, redeploy ngoại lệ và repository administration phải được tách thành vai trò độc lập. Dùng deployment policy và bất biến version/digest theo từng format, kiểm thử cả thao tác được phép lẫn bị từ chối, lưu release manifest và audit mọi destructive action. Khi cần rollback, ưu tiên redeploy version/digest trước thay vì xóa artifact release đang được consumer sử dụng.
