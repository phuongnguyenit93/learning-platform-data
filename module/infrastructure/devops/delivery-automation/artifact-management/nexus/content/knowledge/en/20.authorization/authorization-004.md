# Giới hạn quyền theo repository và định dạng

> **Chương:** Phân quyền  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành; gồm hosted/proxy/group repository, Maven, npm, Docker registry, quyền truy cập, retention, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:
1. Giải thích cách Nexus kết hợp danh tính, role và privilege để quyết định một request được phép thực hiện hay không.
2. Giới hạn quyền theo repository, format và action thay vì cấp quyền rộng trên toàn instance.
3. Thiết kế ma trận quyền khác nhau cho hosted, proxy và group.
4. Phân biệt quyền đọc dependency với publish, sửa/xóa asset và quản trị repository.
5. Xây dựng role cho developer, CI consumer, CI publisher, operator và administrator.
6. Kiểm tra quyền hiệu lực bằng positive/negative tests và chẩn đoán 401/403/404.

## 1. Authorization diễn ra sau authentication

Nexus xác thực request để xác định user, sau đó kiểm tra user đó có đủ quyền cho repository và action đang yêu cầu hay không.

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| User / identity | Danh tính thực hiện request | `developer-a`, `ci-release-bot` |
| Group | Tập hợp user để gán quyền chung | `platform-developers` |
| Role | Tập hợp privilege hoặc role khác | `repo-reader`, `npm-publisher` |
| Privilege | Quyền cụ thể trên tài nguyên/action | Read một repository, add artifact |
| Repository | Phạm vi artifact được truy cập | `maven-releases`, `npm-group` |
| Action | Việc client muốn làm | Browse, read, add, edit, delete |

Token hợp lệ chỉ chứng minh request đã vượt qua authentication. Token không tự có quyền đọc hoặc ghi. Ngược lại, role có privilege phù hợp không giúp ích nếu request không xác thực được.

~~~mermaid
flowchart TD
    A["Request + credential"] --> B["Authentication"]
    B --> C{"Danh tính hợp lệ?"}
    C -->|Không| D["401 / auth challenge"]
    C -->|Có| E["Resolve user, group, roles"]
    E --> F["Match privilege với repository và action"]
    F --> G{"Đủ quyền?"}
    G -->|Không| H["403 / access denied"]
    G -->|Có| I["Thực hiện request"]
~~~

Status code thực tế phụ thuộc endpoint, anonymous access, client, reverse proxy và cách server xử lý. Khi điều tra, xem identity được Nexus nhận diện, privilege được áp dụng và request path; không chỉ nhìn một status code.

## 2. Nguyên tắc giới hạn quyền

**Least privilege:** user chỉ có quyền cần cho nhiệm vụ. Consumer cài dependency không cần publish; publisher không cần quản trị blob store hoặc security realms.

**Repository scope:** giới hạn privilege vào đúng repository hoặc nhóm repository cần dùng. Tránh gán quyền trên mọi repository nếu nhiệm vụ chỉ liên quan một hosted repository.

**Format/action scope:** cùng một format có nhiều thao tác. Người dùng có thể cần browse/read nhưng không cần add/edit/delete; Docker pull và push cũng có tác động khác nhau.

**Tách nhiệm vụ:** tách consumer, publisher, operator và administrator. Không dùng chung credential con người cho CI.

**Kiểm tra hiệu lực:** UI, REST API và client có thể đi qua endpoint khác nhau. Hãy thử thao tác thực tế thay vì chỉ xem tên role.

## 3. Hosted, proxy và group cần ma trận quyền khác nhau

| Repository type | Vai trò | Consumer thông thường | Quyền ghi |
| --- | --- | --- | --- |
| Hosted | Lưu artifact do tổ chức publish | Read/browse theo nhu cầu | Publisher được giao; admin theo nhiệm vụ |
| Proxy | Cache từ upstream | Read/browse | Thường do Nexus quản lý cache |
| Group | Endpoint tổng hợp để client đọc | Read/browse | Thường không dùng làm đích publish |

Ví dụ topology:

~~~text
maven-public (group)
  ├── maven-releases (hosted)
  └── maven-central (proxy)

npm-all (group)
  ├── npm-internal (hosted)
  └── npmjs-proxy (proxy)
~~~

Developer có thể read qua group, còn release pipeline chỉ có quyền publish vào hosted được giao. Không giả định group luôn kế thừa quyền đơn giản từ mọi member. Kiểm tra group endpoint lẫn từng hosted/proxy member nếu consumer được truy cập trực tiếp.

## 4. Phân biệt browse, read, add, edit và delete

Tên privilege và cách nhóm action phụ thuộc Nexus version, repository format và loại API.

| Action/privilege khái niệm | Khả năng | Mức tác động |
| --- | --- | --- |
| Browse | Xem/tìm asset hoặc component qua UI/API được hỗ trợ | Có thể làm lộ tên và cấu trúc artifact |
| Read | Tải metadata hoặc nội dung | Cho phép lấy artifact |
| Add / upload | Thêm component/asset hoặc publish package | Thay đổi nội dung repository |
| Edit | Sửa metadata hoặc nội dung được hỗ trợ | Có thể ảnh hưởng artifact hiện có |
| Delete | Xóa component/asset | Có thể phá build/rollback |
| Repository administration | Tạo/sửa repository, connector, member | Ảnh hưởng nhiều consumer |
| Security administration | Quản lý user, role, realm, privilege | Ảnh hưởng toàn bộ kiểm soát truy cập |

Không phải format nào cũng map 1-1 sang các action trên. Docker push có thể cần nhiều request cho upload session, blob và manifest; publish Maven/NuGet/npm cũng có giao thức riêng. Đừng suy ra một quyền tên add chắc chắn đủ cho mọi client mà không chạy test.

### 4.1. Browse và read không phải lúc nào cũng đồng nghĩa

Người dùng có thể cần tải package nhưng không cần quyền duyệt toàn repository trong UI/API; browse có thể để lộ tên package, version hoặc cấu trúc path. Cấp đúng privilege mà client cần và xác minh cả việc tìm kiếm lẫn tải.

## 5. Thiết kế role theo công việc

Tránh tạo role lớn dùng chung cho mọi developer và pipeline.

| Role ví dụ | Mục đích | Quyền điển hình | Quyền không nên có |
| --- | --- | --- | --- |
| `repo-consumer` | Cài dependency | Browse/read group cần thiết | Add/edit/delete |
| `team-release-reader` | Đọc release của team | Browse/read hosted releases | Publish/admin |
| `maven-publisher` | Publish Maven package | Add/publish hosted Maven được giao | Delete, repository admin |
| `npm-publisher` | Publish npm package | Add/publish npm hosted được giao | Security admin |
| `docker-publisher` | Push container image | Quyền Docker push trên hosted được giao | Xóa toàn repository |
| `raw-uploader` | Upload bundle vào Raw hosted | Add/upload repository/path được giao | Browse/read toàn kho nếu không cần |
| `repository-operator` | Vận hành repository | Cấu hình repository theo nhiệm vụ | User/security administration nếu không cần |
| `nexus-security-admin` | Quản trị security | User, role, realm, privilege administration | Dùng trong CI thường xuyên |

Tên role do tổ chức tự đặt, không phải built-in role mặc định. Khi tạo role, chọn privilege thực tế của instance. Có thể chia role theo team/product nếu ownership khác nhau.

### 5.1. Nhóm người dùng và service account

Gán role qua group giúp quản trị nhiều user dễ hơn. Service account cần owner, mục đích, thời hạn review và vòng đời credential.

- User cá nhân dùng danh tính cá nhân để audit.
- CI consumer và CI publisher là các service identity riêng.
- Mỗi pipeline/release scope có credential phù hợp; tránh một token publish mọi format.
- Thu hồi service account khi pipeline không còn dùng.
- Định kỳ rà user/group không còn thuộc team hoặc dự án.

## 6. Ma trận quyền theo định dạng repository

Cùng khái niệm read/publish nhưng request cụ thể khác theo format. Bảng sau là mô hình thiết kế; privilege chính xác phải đối chiếu UI/tài liệu Nexus version đang chạy.

| Format | Consumer thường cần | Publisher thường cần | Điểm cần bảo vệ |
| --- | --- | --- | --- |
| Maven | Read group/proxy/releases theo policy | Publish hosted releases/snapshots được giao | Không cho release pipeline xóa artifact đã phát hành |
| npm | Read group và package private cần thiết | Publish vào npm hosted | Tách read token; tránh nhầm group endpoint |
| Docker | Pull qua group/proxy hoặc hosted | Push vào Docker hosted | Giới hạn repository/image namespace |
| NuGet | Restore từ group | Push vào NuGet hosted | Tách source đọc khỏi upload endpoint |
| PyPI | Install từ group/proxy | Upload vào PyPI hosted | Read/write theo nhiệm vụ |
| Go | Download qua Go group | Upload module ZIP vào Go hosted nếu hỗ trợ | Module path, checksum và read/publish |
| Raw | Download path được cấp | Upload vào Raw hosted/path được giao | Ngăn ghi đè release, manifest và signature |

### 6.1. Maven

Developer/CI consumer read từ `maven-public` group. Snapshot publisher add vào `maven-snapshots` hosted. Release publisher add vào `maven-releases` hosted sau quality gates. Auditor read/browse release cần kiểm toán. Repository operator quản lý cấu hình theo nhiệm vụ.

Không cấp quyền delete release cho pipeline publish thông thường. Chính sách immutable release nên được hỗ trợ bằng repository policy và quy trình phát hành.

### 6.2. npm

Developer và build job dùng read token cho `npm-all`. Release job dùng publisher token cho `npm-internal`. Không dùng publisher credential trong pull request không tin cậy. Scope/package name nội bộ cần được quản trị để giảm rủi ro package confusion.

### 6.3. Docker

Pull user cần đọc manifest/layer từ endpoint được phép. CI publisher cần upload blob/manifest lên Docker hosted. Không cấp push vào group/proxy hoặc delete image tag/repository cho mọi build job. Bearer realm xác thực token; privilege quyết định push/pull được phép.

### 6.4. NuGet, PyPI, Go và Raw

Restore/install thường đi qua group hoặc proxy. Publish dùng hosted và credential chuyên dụng. Một user restore được nhưng push thất bại có thể là kết quả đúng khi role chỉ chứa read. Với Go hosted, chỉ cấp upload nếu Nexus version/deployment hỗ trợ. Với Raw, giới hạn upload vào repository/path được giao và hạn chế overwrite/delete release.

## 7. Anonymous access và quyền mặc định

Anonymous access là danh tính không yêu cầu user credential. Nếu bật, quyền của anonymous user vẫn cần được kiểm soát như một account riêng.

Trước khi bật anonymous read, xác định repository nào được công khai, metadata có làm lộ tên package nội bộ không, group có hosted private member không, và proxy/group có trả nội dung bị giới hạn license/policy không.

Không bật anonymous write/publish cho repository phát hành. Nếu cần public download, chỉ cấp browse/read cho repository hoặc group đã được đánh giá và không chứa nội dung riêng tư. Kiểm tra anonymous behavior qua search/API, không chỉ thử download trực tiếp.

## 8. Privilege inheritance và quyền dư thừa

Role có thể tập hợp privilege hoặc role khác. Khi user thuộc nhiều group và role, quyền hiệu lực là kết quả tổng hợp các grant phù hợp; không nên kỳ vọng role read-only ghi đè quyền write từ role khác.

~~~text
User: developer-a
  Group: developers
    Role: repo-consumer
      Privileges: read maven-public

  Group: release-engineers
    Role: maven-publisher
      Privileges: add maven-releases
~~~

User trên có cả read và publish do thuộc hai group. Nếu rời nhóm release nhưng membership cũ chưa được gỡ, quyền publish vẫn còn. Kiểm tra group membership, role mapping, direct user roles, nested roles nếu có và anonymous identity.

### 8.1. Tránh wildcard và quyền toàn cục

Privilege rộng áp dụng cho nhiều repository/format làm tăng blast radius. Chỉ dùng khi nhiệm vụ thực sự cần phạm vi toàn instance, có owner, approval và audit. Hạn chế quyền create/delete repository, manage security và administer blob store cho operator phù hợp.

## 9. Cấu hình role: quy trình thực hiện

Tên menu có thể thay đổi theo version/edition. Quy trình tổng quát:

1. Đăng nhập bằng administrator được phê duyệt.
2. Mở Security → Roles hoặc khu vực role tương ứng.
3. Tạo role với tên và mô tả phản ánh nhiệm vụ.
4. Chọn privilege theo repository, format và action.
5. Không thêm delete/admin nếu nhiệm vụ không yêu cầu.
6. Gán role cho group/service account phù hợp.
7. Kiểm thử bằng user thử nghiệm, không dùng admin để chứng minh quyền consumer.
8. Ghi change record và thời hạn review.
9. Kiểm tra lại sau khi repository/group membership thay đổi.

Khi chọn privilege, đọc mô tả và repository selector trong UI. Không suy đoán tên privilege từ phiên bản khác; một số format có permission đặc thù.

### 9.1. Ví dụ thiết kế role

| Role | Privilege logic |
| --- | --- |
| `java-build-reader` | Browse/read `maven-public` |
| `java-snapshot-publisher` | Add/publish `maven-snapshots` |
| `java-release-publisher` | Add/publish `maven-releases` |
| `frontend-build-reader` | Browse/read `npm-all` |
| `frontend-release-publisher` | Add/publish `npm-internal` |

Nếu CI release cũng cần đọc dependency, role publisher có thể kết hợp với reader role. Không cấp quyền admin chỉ vì pipeline có cả restore và publish.

## 10. Kiểm thử quyền hiệu lực

Mỗi role cần positive và negative tests. Positive test chứng minh thao tác cần thiết hoạt động; negative test chứng minh thao tác không được cấp bị từ chối.

| Persona | Test được phép | Test phải bị từ chối |
| --- | --- | --- |
| Consumer | Browse/read group và tải artifact | Publish, edit, delete |
| Publisher | Read dependency cần thiết; publish hosted được giao | Publish sang hosted khác; delete không được giao |
| Operator | Thao tác repository trong phạm vi quản trị | Manage security nếu không có quyền |
| Anonymous | Read public repository được duyệt | Đọc private hosted, publish |
| Disabled/revoked user | Không có thao tác authenticated | Read/write yêu cầu đăng nhập |

Test cả API/client, không chỉ UI. Ví dụ Maven có thể dùng dependency:get; npm thử npm view và publish package lab; Docker thử pull/push image lab. Endpoint và credential phải theo repository cụ thể.

### 10.1. Ví dụ test Maven và npm

~~~bash
mvn dependency:get \
  -Dartifact=org.example:sample-lib:1.2.0 \
  -DremoteRepositories=nexus::default::https://nexus.example.com/repository/maven-public/

npm view @example/ui-kit version \
  --registry=https://nexus.example.com/repository/npm-all/
~~~

Các ví dụ yêu cầu credential được cấu hình riêng trong Maven settings hoặc npmrc. Không đặt password trực tiếp trong lệnh hay commit file credential.

### 10.2. Test âm tính

Thử trong repository lab:
- Consumer cố publish vào hosted.
- Publisher cố publish vào repository của team khác.
- Publisher cố xóa release đã công bố.
- Anonymous cố đọc hosted private.
- User đã bị gỡ khỏi group tiếp tục dùng credential.
- CI read token được dùng để push Docker image hoặc npm package.

Ghi identity, request, endpoint, status và log reference. Nếu test âm tính vẫn thành công, sửa role/group mapping trước khi production.

## 11. Chẩn đoán lỗi phân quyền

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `401 Unauthorized` | Chưa xác thực, credential sai/hết hạn, realm/client flow không phù hợp | Kiểm tra realm, token, username và challenge |
| `403 Forbidden` | Xác thực thành công nhưng thiếu privilege hoặc action không được hỗ trợ | Xác minh identity, role và repository/action |
| `404 Not Found` | Sai endpoint/path, package không tồn tại hoặc server che giấu resource | Kiểm tra URL, format và log |
| Browse được nhưng tải lỗi | Có browse nhưng thiếu read hoặc endpoint tải khác | Kiểm tra content privilege và request path |
| Cài được nhưng publish thất bại | Chỉ có read hoặc publish tới group/proxy | Kiểm tra hosted target và add/publish privilege |
| Publish được nhưng xóa thất bại | Release policy hoặc privilege không cho phép | Kiểm tra immutable/version policy |
| User có quyền ngoài dự kiến | Nhiều group/role hoặc grant trực tiếp | Kiểm tra toàn bộ membership và role inheritance |
| CI hoạt động khác developer | Credential/config/source khác nhau | Xác minh identity thật của từng request |
| Anonymous đọc được nội dung riêng | Anonymous privilege hoặc group quá rộng | Kiểm tra anonymous user, group và browse/read |
| Chỉ một format lỗi | Privilege format-specific hoặc auth realm khác | Kiểm tra repository recipe và action |

### 11.1. Trình tự điều tra

1. Ghi thời điểm, user/service account, client version, repository URL và action.
2. Xác minh request đã xác thực thành user nào; không chia sẻ token thô.
3. Kiểm tra toàn bộ group membership và role trực tiếp/gián tiếp.
4. Tìm privilege phù hợp repository, format và action.
5. Kiểm tra group members, repository type và endpoint client thực sự gọi.
6. So sánh request thành công/thất bại qua log Nexus và reverse proxy.
7. Tạo user lab với role tối thiểu để tái hiện.
8. Sau khi sửa, chạy lại positive/negative tests.

Không xử lý mọi 403 bằng cách thêm nx-admin hoặc quyền wildcard. Cấp quyền rộng có thể làm mất dấu nguyên nhân và tạo rủi ro xóa/sửa/publish ngoài ý muốn.

## 12. CI/CD và vòng đời quyền

~~~mermaid
flowchart TD
    A["Pull request job"] --> R["Read-only token"]
    R --> G["Read dependency qua group"]
    G --> T["Test / build / scan"]
    T --> Q{"Được duyệt release?"}
    Q -->|Không| X["Không có publisher secret"]
    Q -->|Có| P["Release job + publisher token"]
    P --> H["Publish vào hosted được giao"]
    H --> V["Readback và verify"]
~~~

Tách secret giữa job không tin cậy và release job được bảo vệ. Pipeline build thông thường không cần token có quyền delete repository hoặc quản trị Nexus.

Vòng đời role/credential:
- **Provision:** owner, mục đích, repository và expiry/review date.
- **Use:** cấp token vào đúng job/runtime, mask secret trong log.
- **Review:** kiểm tra role, membership và hoạt động theo chu kỳ.
- **Rotate:** thay token theo policy, xác nhận consumer mới hoạt động.
- **Revoke:** gỡ user/service account khi không còn cần quyền.
- **Audit:** lưu ai cấp/thay đổi quyền và pipeline nào sử dụng identity.

Khi rotate token, chạy thử credential mới trước khi thu hồi credential cũ theo khoảng chuyển tiếp được phê duyệt. Khi nghi compromise, revoke theo quy trình incident và điều tra request bất thường.

## 13. Bài thực hành: phân quyền theo repository và format

**Bối cảnh:** Nexus có Maven hosted/proxy/group, npm hosted/proxy/group, Docker hosted/group và Raw hosted. Ba nhóm cần truy cập: developer, CI build và release publisher.

### Nhiệm vụ A — xây dựng role
1. `dev-read`: read các group được phép.
2. `ci-build-read`: chỉ read Maven/npm/Docker dependency cần cho build.
3. `java-release-publish`: publish Maven release vào hosted được giao.
4. `frontend-release-publish`: publish npm package vào hosted được giao.
5. `container-release-publish`: push Docker image vào hosted được giao.
6. `raw-release-upload`: upload bundle vào Raw hosted/path được giao.

Không thêm quyền delete hoặc security administration nếu đề bài không yêu cầu.

### Nhiệm vụ B — gán identity
- Gán developer users vào group có role dev-read.
- Gán CI consumer service account vào group ci-build-read.
- Gán từng release pipeline vào publisher role tương ứng.
- Ghi owner, mục đích và thời hạn review cho mỗi service account.
- Xác nhận publisher không kế thừa quyền từ group rộng hơn ngoài dự kiến.

### Nhiệm vụ C — kiểm thử

| Test | Persona | Kết quả mong đợi |
| --- | --- | --- |
| A | Developer | Đọc group được giao |
| B | Developer | Publish hosted bị từ chối |
| C | CI consumer | Restore dependency thành công |
| D | CI consumer | Push/publish bị từ chối |
| E | Maven publisher | Publish release vào Maven hosted được giao |
| F | Maven publisher | Publish npm/Docker ngoài phạm vi bị từ chối |
| G | Docker publisher | Push image vào Docker hosted được giao |
| H | Raw uploader | Upload bundle path được giao |
| I | Anonymous | Chỉ đọc public repo đã duyệt |
| J | User revoked | Request mới không được tiếp tục quyền cũ |

### Biên bản nghiệm thu

| Trường | Giá trị cần ghi |
| --- | --- |
| Nexus version/edition | Phiên bản thực tế |
| Repository topology | Format, hosted/proxy/group |
| Role | Tên, mô tả, owner |
| Privileges | Repository/action cụ thể |
| Identities | User/group/service account |
| Positive tests | Thao tác cần thiết thành công |
| Negative tests | Thao tác ngoài phạm vi bị từ chối |
| Anonymous | Repository và quyền public |
| CI secrets | Phạm vi, owner, expiry/rotation |
| Audit | Thời điểm thay đổi, người phê duyệt |
| Review | Ngày rà soát tiếp theo |

### Câu hỏi tự đánh giá
1. Authentication khác authorization như thế nào?
2. Vì sao hosted, proxy và group cần ma trận quyền riêng?
3. Browse và read có nhất thiết giống nhau không?
4. Tại sao consumer không nên có quyền add/edit/delete?
5. Publisher có cần quyền quản trị repository không?
6. Vì sao token hợp lệ vẫn có thể nhận 403?
7. Khi user có nhiều group, quyền hiệu lực được xác định thế nào?
8. Anonymous access có thể làm lộ metadata nào ngoài file download?
9. Vì sao mỗi format cần test publish bằng client thật?
10. Làm thế nào chứng minh read-only token không thể publish?
11. Vì sao không dùng wildcard hoặc nx-admin để sửa nhanh lỗi 403?
12. CI publisher nên được cấp credential ở stage nào và thu hồi ra sao?

## 14. Ghi nhớ

- **Authentication xác định ai đang gọi; authorization quyết định họ được làm gì trên repository nào.**
- Thiết kế privilege theo repository, format và action. Hosted thường nhận publish; proxy/group thường phục vụ read.
- Tạo role theo công việc, tách developer, CI consumer, publisher, operator và administrator.
- Browse/read/add/edit/delete có tác động khác nhau; quyền thật phải đối chiếu repository recipe và Nexus version.
- Một user nhận quyền tổng hợp từ group/role/direct grants; role read-only không xóa quyền write từ membership khác.
- Dùng positive và negative tests cho từng client/format. 401 thường hướng tới authentication; 403 thường hướng tới authorization, nhưng phải xác minh identity và request cụ thể.
- Anonymous read chỉ bật trên repository đã duyệt; không mở anonymous publish.
- Tách CI read token khỏi publisher token, review/rotate/revoke credential và lưu audit change record.

## Tài liệu tham khảo

- [Sonatype — Security in Nexus Repository](https://help.sonatype.com/en/security.html)
- [Sonatype — Privileges](https://help.sonatype.com/en/privileges.html)
- [Sonatype — Roles](https://help.sonatype.com/en/roles.html)
- [Sonatype — Repository Management](https://help.sonatype.com/en/repository-management.html)
