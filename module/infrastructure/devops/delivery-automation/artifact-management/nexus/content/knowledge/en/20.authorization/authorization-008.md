# Tránh cấp wildcard hoặc quyền quản trị cho tài khoản CI

## 1. Vì sao tài khoản CI không nên có quyền quản trị?

Máy build và pipeline release thường cần đọc dependency, tải base image hoặc đẩy package lên một repository hosted. Những thao tác đó không yêu cầu quyền quản trị toàn bộ **Sonatype Nexus Repository**. Tuy nhiên, trong thực tế, một pipeline bị lỗi 403 đôi khi được xử lý bằng cách gán role administrator hoặc privilege wildcard để “chạy cho nhanh”.

Đây là quyết định nguy hiểm. Nếu token CI bị lộ hoặc runner bị chiếm quyền, kẻ tấn công có thể tận dụng quyền của account để đọc package riêng tư, thay thế artifact, xóa nội dung, sửa repository, thay đổi user/role hoặc tạo thêm đường truy cập.

Trong Nexus, quyền được cấp qua privilege và role theo mô hình RBAC. Các quyền thường **cộng dồn**: một role read-only không thể phủ định privilege add/delete được cấp từ role khác. Wildcard có thể bao gồm nhiều action hơn dự kiến; quyền quản trị còn cho phép thay đổi chính sách và danh tính trong repository manager.

Bài học thuộc chương **Phân quyền**, trong module vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành. Trọng tâm là thiết kế role CI tối thiểu, nhận diện wildcard/admin privilege, giới hạn theo repository/namespace, kiểm thử quyền được phép và bị từ chối, đồng thời xử lý an toàn khi pipeline nhận 403.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao CI runner và release pipeline không nên dùng nx-admin hoặc wildcard toàn cục.
2. Phân biệt read, browse, add, edit, delete và repository-admin privilege.
3. Tạo role riêng cho build reader, publisher và metadata auditor.
4. Dùng repository view privilege hoặc content selector để giới hạn phạm vi.
5. Phát hiện privilege nguy hiểm trong role kế thừa, anonymous user và nested role.
6. Xác minh effective permissions bằng positive/negative test thay vì thử cấp admin.

> **Phạm vi:** Ví dụ dùng Nexus Repository 3. Tên privilege và tính năng có thể phụ thuộc format, repository đã tạo và phiên bản Nexus. Đối chiếu Security → Privileges, Roles và API Reference của instance thực tế trước khi thay đổi quyền.

## 2. Hiểu mô hình RBAC và nguyên tắc quyền cộng dồn

Nexus mô hình hóa phân quyền theo chuỗi:

~~~mermaid
flowchart TD
    PRIV["Privileges"] --> ROLE["Role"]
    NESTED["Nested role"] --> ROLE
    ROLE --> USER["User / Service identity"]
    GROUP["External group / IdP group"] --> USER
    USER --> REQUEST["HTTP request to repository/API"]
    REQUEST --> CHECK["Effective permission check"]
    CHECK --> ALLOW["Allow if a matching privilege grants action"]
~~~

Privilege là quyền cụ thể trên chức năng hoặc nội dung. Role gom các privilege theo mục đích. User/service identity có thể nhận nhiều role trực tiếp hoặc thông qua group/realm. Khi request đến Nexus, quyền hiệu lực được tính từ các quyền được cấp.

### 2.1. Quyền được cấp không phải quy tắc deny

Sonatype mô tả rõ: privilege cấp quyền truy cập, không dùng để thu hồi quyền do privilege khác đã cấp. Ví dụ:

~~~text
Role A:
  nx-repository-view-maven2-maven-public-read

Role B:
  nx-repository-view-maven2-maven-public-*
~~~

Identity mang cả hai role có các quyền của Role B. Role A không thể giới hạn Role B thành read-only. Một role “CI-Restricted” rỗng hoặc chỉ chứa read cũng không thể vô hiệu hóa quyền nx-admin/wildcard đã được gán từ role khác.

**Quy tắc thiết kế:** muốn thu hẹp quyền, phải gỡ privilege/role rộng khỏi toàn bộ đường cấp quyền. Không tạo thêm một role hẹp với hy vọng nó sẽ ghi đè role rộng.

### 2.2. Phân biệt các nhóm privilege

| Nhóm | Mục đích | Ví dụ |
|---|---|---|
| Application | Dùng chức năng của repository manager | Quản lý user, role, task, settings |
| Repository view | Truy cập nội dung của một repository/format | Read, browse, add, edit, delete |
| Repository admin | Quản trị cấu hình repository | Tạo/sửa/xóa repository hoặc cấu hình theo format |
| Content selector | Truy cập phần nội dung được lọc trong repository | Chỉ một namespace/path được chọn |
| Script | Dùng Groovy script-related API | Browse/read/edit/run script |
| Wildcard | Khớp nhiều permission bằng wildcard pattern | nx-all, nx-repository-view-*-* |

Không đánh đồng repository-view với repository-admin. Một account có thể cần publish artifact vào hosted (repository-view add) nhưng không cần quyền thay đổi URL, blob store, deployment policy hoặc member của repository (repository-admin).

Nguồn: [Sonatype – Access Control](https://help.sonatype.com/en/access-control.html), [Privileges](https://help.sonatype.com/en/privileges.html).

## 3. Hiểu từng action trước khi cấp

Các action thường gặp trong repository view và content selector:

| Action | Ý nghĩa | Build reader | Publisher |
|---|---|---:|---:|
| read | Tải nội dung/artifact | Có | Có thể cần để verify |
| browse | Xem danh sách/nội dung trong UI/search, không tải artifact | Khi chỉ cần metadata | Thường không đủ để publish |
| add | Thêm content vào repository | Không | Có, trên hosted target |
| edit | Sửa content đã có qua HTTP PUT hoặc thao tác tương ứng | Không | Chỉ khi thực sự cần |
| delete | Xóa content hoặc cấu hình tùy privilege type | Không | Không cấp mặc định |
| create | Tạo item/cấu hình trong application privilege | Không | Không cấp mặc định |
| update | Cập nhật cấu hình repository manager qua UI/API | Không | Không cấp mặc định |
| * | Wildcard nhóm action được privilege type hỗ trợ | Không | Tránh dùng cho CI thông thường |

Một số điểm dễ nhầm:

- read cho phép tải nội dung nhưng không tự cấp browse.
- browse cho phép hiển thị/duyệt nội dung nhưng không cho tải artifact.
- add cho phép upload/thêm content; không tự cấp edit hoặc delete.
- edit trong repository-view và edit trong repository-admin có phạm vi khác nhau.
- * trong một privilege type bao gồm các action của loại privilege đó; permission wildcard tổng quát có thể rộng tới mức quản trị toàn instance.

Từ Nexus 3.76.0, Sonatype bổ sung luồng search/browse không cần read trong trường hợp chỉ xem nội dung. Có thể dùng nx-search-read cùng repository browse privilege để xem kết quả mà không cấp quyền download. Trên phiên bản cũ hơn, search có thể yêu cầu read và làm lộ khả năng tải artifact ngoài dự kiến.

Nguồn: [Sonatype – Privileges](https://help.sonatype.com/en/privileges.html).

## 4. Những quyền rộng cần nhận diện và tránh trong CI

### 4.1. nx-admin và nx-all

Role mặc định nx-admin có quyền quản trị rộng trên Nexus. Application privilege nx-all cấp wildcard permission nexus:*, bao phủ chức năng của repository manager. Không gán các role/privilege này cho build, test, package scan hoặc release job thông thường.

Một pipeline có nx-admin có thể vượt xa nhu cầu publish artifact: sửa user/role, thay repository configuration, thay quyền truy cập và thao tác quản trị. Khi credential bị compromise, phạm vi tác động là cả Nexus instance chứ không chỉ một package.

### 4.2. Wildcard repository view

Các privilege mặc định có thể sinh theo từng repository, ví dụ:

~~~text
nx-repository-view-maven2-maven-public
nx-repository-view-maven2-*
nx-repository-view-*-*
~~~

Privilege đầu tiên bao gồm action của repository Maven cụ thể. Hai ví dụ sau rộng hơn theo format hoặc nhiều repository. Đặc biệt, nx-repository-view-*-* cấp quyền repository-view trên mọi format/repository theo action được privilege bao gồm.

Không dùng wildcard repository view để chữa một lỗi 403 trên duy nhất một hosted repository. Tạo privilege cụ thể theo format, repository và action.

### 4.3. Wildcard repository admin

Repository admin privilege kiểm soát cấu hình repository. Wildcard repository-admin có thể cho phép quản trị nhiều repository/format. CI publish artifact không cần thay:

- Remote URL của proxy.
- Blob store.
- Routing/member order của group.
- Deployment policy.
- Repository format, connector hoặc cấu hình security.

Vì vậy không cấp repository-admin wildcard cho release pipeline.

### 4.4. Quyền quản lý user có thể trở thành đường leo thang

Sonatype cảnh báo nexus:users:update có thể tương đương quyền admin: người có privilege này có thể sửa role của bất kỳ user nào, kể cả chính mình, rồi tự gán nx-admin qua REST API. Đây là quyền đặc biệt nhạy cảm.

Không cấp nx-users-all, nx-users-update hoặc privilege tương đương cho pipeline build/publish. Quyền quản lý identity chỉ dành cho luồng quản trị được kiểm soát, có owner, approval và audit.

### 4.5. Các quyền nhạy cảm khác

| Quyền | Rủi ro khi cấp cho CI |
|---|---|
| nx-roles-all / roles update | Có thể sửa role và mở rộng quyền của identity khác |
| nx-privileges-all / privilege update | Có thể tạo/sửa quyền truy cập |
| nx-users-all / users update | Có thể sửa account/role và tự nâng quyền |
| nx-repository-admin-*-* | Thay đổi cấu hình nhiều repository |
| nx-script-* với run | Chạy script quản trị tùy theo privilege |
| nx-tasks-all hoặc quyền task rộng | Chạy/sửa tác vụ quản trị |
| nx-security-* hoặc realm/LDAP configuration | Thay đổi cơ chế xác thực/phân quyền |
| nx-all / nx-admin | Quản trị toàn instance |

Tên và danh sách privilege thay đổi theo Nexus release; hãy rà soát permission string trong UI/API hiện tại, không dựa duy nhất vào một danh sách hard-code.

Nguồn: [Sonatype – Privileges](https://help.sonatype.com/en/privileges.html), [Sonatype – Roles](https://help.sonatype.com/en/roles.html).

## 5. Thiết kế role hẹp theo loại pipeline

Không bắt đầu bằng câu hỏi “CI cần role nào?”, hãy liệt kê request mà job thực sự phải gửi.

### 5.1. Build reader

Một CI job chỉ restore dependency từ Maven group:

~~~text
Role: ci-payments-maven-read
  nx-repository-view-maven2-maven-public-read
~~~

Nếu job cần hiển thị danh sách artifact trong UI/search mà không tải file, cân nhắc:

~~~text
Role: ci-payments-metadata-browse
  nx-search-read
  nx-repository-view-maven2-maven-public-browse
~~~

Đây là hai mục đích khác nhau. Đừng cấp read chỉ vì job cần tìm metadata nếu Nexus version hỗ trợ browse/search riêng.

### 5.2. Release publisher

Job phát hành version release vào một hosted repository:

~~~text
Role: ci-payments-release-publish
  nx-repository-view-maven2-payments-releases-add
  nx-repository-view-maven2-payments-releases-read
~~~

Read chỉ được thêm nếu job cần xác minh/tải lại artifact sau publish. Không thêm edit/delete mặc định. Tùy format/client, privilege thực tế có thể cần thêm action riêng; thử publish package test để xác định tối thiểu.

### 5.3. Snapshot/nightly publisher

Tách snapshot khỏi release:

~~~text
Role: ci-payments-snapshot-publish
  nx-repository-view-maven2-payments-snapshots-add
~~~

Không cấp quyền add vào payments-releases nếu nightly chỉ phát hành snapshot. Hosted repository riêng giúp đặt deployment policy và cleanup khác nhau.

### 5.4. Docker pull-only và push

~~~text
Role: ci-container-pull
  nx-repository-view-docker-docker-group-read

Role: ci-container-push
  nx-repository-view-docker-docker-releases-add
  nx-repository-view-docker-docker-releases-read
~~~

Privilege suffix và repository ID phải khớp đúng repository đã tạo. Docker connector/path routing có thể ảnh hưởng endpoint client gọi, nhưng không phải lý do cấp repository admin hoặc wildcard view.

### 5.5. Quyền cho các vai trò khác

| Role | Quyền tối thiểu cần xem xét | Không cấp mặc định |
|---|---|---|
| Package scanner | Read repository cần quét | Add/edit/delete/admin |
| Inventory/reporting | Search + browse nếu chỉ lấy metadata | Read/download nếu không cần |
| Promotion job | Read nguồn và add đích đã duyệt | Wildcard add hoặc repository admin |
| Cleanup automation | Delete đúng repository/nội dung trong scope | Delete mọi repository, nx-admin |
| Repository configuration automation | Privilege admin cụ thể cho repository được giao | nx-all hoặc wildcard repository-admin |

Cleanup và promotion có thể gây tác động lớn. Nếu bắt buộc cấp delete hoặc edit, dùng identity riêng, chỉ chạy ở workflow bảo vệ, review thao tác và lưu audit trail.

## 6. Dùng Content Selector để thu hẹp namespace

Repository view privilege áp dụng lên toàn bộ nội dung trong repository. Nếu nhiều team chia sẻ một hosted repository nhưng chỉ được publish namespace của mình, có thể cân nhắc **Content Selector**.

Chuỗi cấu hình:

~~~text
Content Selector
      ↓
Repository Content Selector Privilege
      ↓
Role
      ↓
User / service identity
~~~

### 6.1. Khi nào cần selector?

- Một Maven hosted chứa nhiều groupId và team chỉ được deploy vào groupId của họ.
- Raw repository có thư mục artifact theo team/project.
- Một repository format hỗ trợ selector và metadata/path đủ để lọc đúng nội dung.
- Muốn giới hạn browse/read/edit/delete/add theo một phạm vi hẹp hơn toàn repository.

Không phải format nào cũng có cùng thuộc tính selector. CSEL expression phải được kiểm tra với metadata/path thực tế của format; đừng sao chép selector Maven cho Docker hoặc NuGet mà không xác minh.

### 6.2. Ví dụ thiết kế namespace Maven

Giả sử repository hosted company-releases chứa:

~~~text
com/acme/payments/...
com/acme/platform/...
com/acme/identity/...
~~~

Team Payments chỉ được thêm nội dung trong namespace com.acme.payments. Operator tạo selector bằng CSEL syntax phù hợp với Maven component/path trên phiên bản Nexus, sau đó tạo repository content selector privilege cho action add/read cần thiết và gán vào role của service identity Payments.

Không tự điền expression chưa kiểm thử rồi cấp quyền production. Dùng Content Selector preview/test trong UI, kiểm tra cả ví dụ phải match và không được match; kiểm tra URL upload thực tế của client và các file metadata mà format cần tạo.

### 6.3. Giới hạn của selector

- Selector không thay thế authentication; client vẫn cần credential.
- Selector không tự cấp quyền nếu role chưa chứa privilege dựa trên selector.
- Selector không thể phủ định một privilege repository-wide đã cấp từ role khác.
- Một số thao tác metadata/format cần thêm quyền hoặc đường dẫn ngoài namespace tưởng tượng.
- Nếu selector match sai hoặc quá rộng, scope thực tế có thể lớn hơn mục tiêu.

**Kiểm thử bắt buộc:** identity được phép thao tác trên namespace của team; bị từ chối khi thử namespace khác; không có role khác cấp quyền rộng làm kết quả test sai.

Nguồn: [Sonatype – Content Selectors](https://help.sonatype.com/en/content-selectors.html), [Privileges](https://help.sonatype.com/en/privileges.html).

## 7. Group repository và anonymous access có thể mở rộng phạm vi

### 7.1. Read trên group cho phép đọc member qua group endpoint

Nexus group repository kết hợp hosted/proxy member dưới một endpoint. Khi identity có read/browse trên group, nó có thể truy cập nội dung của member **thông qua URL group**, ngay cả khi không có quyền gọi trực tiếp URL member. Quyền group không tự cấp direct permission vào member.

Ví dụ:

~~~text
Group: maven-public
  - maven-central-proxy
  - company-internal-hosted

Identity:
  nx-repository-view-maven2-maven-public-read
~~~

Identity có thể tải nội dung từ company-internal-hosted qua group. Nếu group được cấp cho mọi CI/team nhưng member chứa package hạn chế, group đã trở thành ranh giới dữ liệu quá rộng.

Thiết kế tách:

~~~text
maven-public
  - maven-central-proxy

maven-payments
  - maven-central-proxy
  - payments-internal-hosted

maven-identity
  - maven-central-proxy
  - identity-internal-hosted
~~~

Chỉ cấp read cho group phù hợp với team. Kiểm tra nested group/member order và quyền anonymous.

### 7.2. Anonymous user

Một số instance bật anonymous access để cho phép tải package công khai. Nếu anonymous user được gán role mặc định có browse/read trên mọi repository, tất cả content trong phạm vi đó có thể bị đọc mà không cần credential.

Khi cần anonymous access:

1. Xác định chính xác repository public.
2. Tạo role anonymous riêng chỉ có read/browse trên repository public đó.
3. Gỡ role anonymous rộng mặc định nếu chính sách yêu cầu hạn chế.
4. Kiểm tra anonymous access qua endpoint trực tiếp và group.
5. Xác minh hosted private không đọc được khi không có credential.

Không vô hiệu hóa bảo vệ private repository chỉ vì một số package public cần cho phép restore không xác thực.

Nguồn: [Sonatype – Access Control](https://help.sonatype.com/en/access-control.html), [Sonatype Support – Grant anonymous access to a specific repository](https://support.sonatype.com/hc/en-us/articles/360050779593-How-to-grant-anonymous-access-to-a-specific-repository).

## 8. Cách rà soát role hiệu lực trước khi cấp cho CI

Một role có tên read-only không chứng minh account thực sự read-only. Cần kiểm tra cả role lồng, group/realm mapping và anonymous access.

### 8.1. Rà soát privilege theo thứ tự

1. Mở Settings → Security → Users và xác định account/service identity.
2. Kiểm tra các role được gán trực tiếp.
3. Mở từng role, kiểm tra toàn bộ privilege và nested role.
4. Tìm privilege có ký tự wildcard, nx-all, nx-admin hoặc repository-admin.
5. Kiểm tra role được cấp qua LDAP/IdP group.
6. Kiểm tra account có nx-users-update, nx-roles-all, nx-privileges-all, nx-script-run hoặc quyền quản trị khác không.
7. Kiểm tra anonymous user và nhóm default.
8. Ghi effective permission theo repository/action vào biên bản.

### 8.2. Tìm dấu hiệu wildcard

Trong Settings → Security → Privileges/Roles, rà soát các permission string:

| Mẫu cần xem xét | Mức độ cần review |
|---|---|
| nexus:* / nx-all | Quản trị toàn instance |
| nx-admin | Role administrator mặc định |
| nexus:repository-view:*:*:* | Mọi repository-view action trong nhiều format/repository |
| nexus:repository-admin:*:*:* | Quản trị repository trên phạm vi rộng |
| nexus:users:update | Có khả năng thay đổi role và tự nâng quyền |
| nexus:roles:* / nexus:privileges:* | Quản lý cơ chế phân quyền |
| nexus:script:*:run | Thực thi script được cấu hình |
| nexus:tasks:* | Quản lý/chạy task theo phạm vi privilege |

Không phải mọi dấu * đều có cùng scope; wildcard trong privilege content selector có thể chỉ áp dụng các action trên selector/repository được chọn. Đọc permission string đầy đủ và privilege type, không đánh giá chỉ dựa vào tên hiển thị.

### 8.3. Tạo inventory quyền

| Identity | Roles | Repository | Read | Browse | Add | Edit | Delete | Admin |
|---|---|---|---:|---:|---:|---:|---:|---:|
| ci-payments-build | ci-payments-read | maven-public | Có | Không | Không | Không | Không | Không |
| ci-payments-release | ci-payments-publish | payments-releases | Có | Không | Có | Không | Không | Không |
| scan-images | container-scan-read | docker-group | Có | Không | Không | Không | Không | Không |
| nexus-audit | metadata-browse | selected repos | Không | Có | Không | Không | Không | Không |

Điền theo kết quả effective permission, không chỉ theo dự định của role. Nếu một quyền được kế thừa từ group khác, phải ghi nhận nguồn cấp quyền.

## 9. Quy trình xử lý 403 mà không cấp wildcard

### 9.1. Chẩn đoán

Khi CI trả 403:

1. Lấy HTTP method, request path và repository ID từ log client đã loại bỏ secret.
2. Xác định thao tác là download, search/browse, upload, PUT edit hay delete.
3. Xác định format và endpoint: hosted, proxy hay group.
4. Xác minh account/token mà client thật sự gửi.
5. Kiểm tra role trực tiếp, nested role, LDAP/IdP mapping và effective permission.
6. Kiểm tra deployment policy, repository state, content selector và routing.
7. Cấp đúng privilege còn thiếu; chạy lại positive và negative tests.

403 không phải lúc nào cũng là thiếu quyền đơn giản. Deployment policy có thể chặn redeploy; repository có thể không hỗ trợ thao tác; content selector có thể không match; proxy hoặc reverse proxy có thể trả response khác. Phân biệt nguyên nhân trước khi sửa role.

### 9.2. Phân biệt 401, 403, 404 và 405

| Mã | Diễn giải cần kiểm tra | Bước đầu |
|---|---|---|
| 401 | Credential thiếu, sai hoặc không được chấp nhận | Authentication method, token, realm, URL |
| 403 | Identity đã được nhận diện nhưng action bị từ chối hoặc policy chặn | Role, privilege, selector, deployment policy |
| 404 | Sai endpoint hoặc tài nguyên không có/không hiển thị | Repository path, format, package/version, group |
| 405 | HTTP method không được endpoint hỗ trợ | Client/protocol, upload API, method |

Không tự động biến 401/403 thành quyền admin. Ghi lại request đã làm lộ lỗi và thử bằng account có quyền vừa đủ trong staging.

### 9.3. Sửa role theo diff nhỏ nhất

Trước:

~~~text
ci-payments-release
  nx-admin
~~~

Sau:

~~~text
ci-payments-release
  nx-repository-view-maven2-payments-releases-add
  nx-repository-view-maven2-payments-releases-read
~~~

Role cụ thể phải được điều chỉnh theo format/endpoint thực tế. Khi thay, xóa quyền rộng khỏi mọi role/group mapping đã cấp cho account; thêm role hẹp không làm quyền rộng tự biến mất.

## 10. Kiểm thử positive và negative permissions

Kiểm thử quyền bị từ chối có giá trị ngang với kiểm thử thao tác thành công. Nếu chỉ kiểm tra publish được, ta chưa biết token có xóa repository khác hay thay package team khác được không.

### 10.1. Ma trận kiểm thử đề xuất

| Test | Build reader | Release publisher | Kỳ vọng |
|---|---|---|---|
| Download dependency từ group được cấp | Cho phép | Cho phép nếu role có read | 200/restore thành công |
| Download từ private group không được cấp | Từ chối | Từ chối | 401/403 theo cấu hình |
| Publish vào release hosted được giao | Từ chối | Cho phép | 403 / publish thành công |
| Publish vào hosted của team khác | Từ chối | Từ chối | 403 |
| Delete artifact | Từ chối | Từ chối | 403 |
| Sửa repository configuration | Từ chối | Từ chối | 403 |
| Tạo user/role hoặc thay role | Từ chối | Từ chối | 403 |
| Gọi script admin | Từ chối | Từ chối | 403 |

Kết quả 401 hay 403 có thể thay đổi theo authentication realm, anonymous configuration và cách endpoint che giấu tài nguyên. Điều quan trọng là thao tác không được phép thực sự thất bại và không làm thay đổi trạng thái repository.

### 10.2. Kiểm thử bằng API/client

Ưu tiên client chính thức để kiểm thử:

- Maven/Gradle: resolve dependency và deploy package test.
- npm: npm ci và npm publish vào hosted lab.
- NuGet: dotnet restore và dotnet nuget push.
- Docker: pull base image và push image lab.
- Raw: GET/PUT đúng path được cấp.

Với mỗi account, thêm request vào repository khác để chứng minh scope giới hạn. Không dùng thao tác delete production làm test âm tính; dùng staging/test repository hoặc API kiểm tra quyền không gây thay đổi.

### 10.3. Kiểm tra effective role qua REST API

Nexus Security Management API cung cấp endpoint để đọc user, role, privilege và các quan hệ. Tùy phiên bản, API có thể phân trang hoặc yêu cầu quyền quản lý security.

Ví dụ endpoint chỉ đọc cần tra trong API Reference của instance:

~~~http
GET /service/rest/v1/security/users
GET /service/rest/v1/security/roles
GET /service/rest/v1/security/privileges
~~~

Không giả định danh sách role trả về đã giải quyết đầy đủ mọi nested/external group permission nếu không kiểm tra response schema và identity provider mapping. Kết hợp API, UI và request test để xác minh effective permission.

Nguồn: [Sonatype – Security Management API](https://help.sonatype.com/en/security-management-api.html), [API Reference](https://help.sonatype.com/en/api-reference.html).

## 11. Ví dụ pipeline an toàn

### 11.1. Tách read và publish secret

GitHub Actions minh họa:

~~~yaml
name: build-and-release

on:
  pull_request:
  push:
    tags: ["v*"]

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - name: Restore and test
        env:
          NEXUS_READ_TOKEN: ${{ secrets.NEXUS_READ_TOKEN }}
        run: |
          ./ci/configure-nexus-reader.sh
          ./mvnw -B verify

  release:
    if: startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-latest
    environment: production-release
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - name: Publish release
        env:
          NEXUS_RELEASE_TOKEN: ${{ secrets.NEXUS_RELEASE_TOKEN }}
        run: |
          ./ci/configure-nexus-publisher.sh
          ./mvnw -B deploy
~~~

Workflow minh họa ranh giới: build job nhận reader token, release job nhận publisher token và chạy trong protected environment. Các script cấu hình phải tạo settings.xml tạm từ secret store, không in credential và dọn file sau job. Cần cấu hình branch/tag protection, environment reviewer và quyền thay đổi workflow phù hợp; chỉ điều kiện tag không đủ bảo vệ secret production.

### 11.2. Quyền trên Nexus tương ứng

| Secret | Role | Repository scope |
|---|---|---|
| NEXUS_READ_TOKEN | ci-payments-maven-read | maven-public |
| NEXUS_RELEASE_TOKEN | ci-payments-release-publish | payments-releases |

Release job có thể cần read trên group nếu phải resolve dependency. Khi đó thêm đúng read privilege trên group; không cấp wildcard hoặc nx-admin.

### 11.3. Dọn credential runtime

- Dùng file tạm có quyền chỉ owner đọc.
- Không chạy set -x hoặc in settings.xml.
- Tránh truyền password trong command line nếu process list/log có thể quan sát.
- Cleanup trong trap/finally và xóa credential helper/config sau job.
- Dùng ephemeral runner cho job có quyền publish.
- Kiểm soát quyền chỉnh sửa workflow và script CI.

## 12. Review và loại bỏ quyền dư thừa

### 12.1. Review định kỳ

Theo chu kỳ hoặc sau thay đổi team/CI:

1. Liệt kê service identities và owner.
2. Lấy toàn bộ role trực tiếp và kế thừa.
3. Tìm nx-admin, nx-all, wildcard repository view/admin và privilege quản lý user/role.
4. Đối chiếu với pipeline/job còn chạy.
5. Kiểm tra Last Used/audit/request logs nếu có.
6. Gỡ role/token không còn dùng sau khi xác nhận owner.
7. Chạy lại positive/negative tests sau thay đổi.

Không revoke token chỉ vì không thấy request trong một khoảng ngắn nếu workload chạy theo lịch tháng/quý. Liên hệ owner hoặc đối chiếu scheduler trước khi thu hồi.

### 12.2. Quy trình loại bỏ quyền rộng

1. Xác định nguồn gán quyền rộng (role trực tiếp, nested role, external group, default role).
2. Tạo role hẹp với privilege repository/action cần thiết.
3. Gán role hẹp cho identity.
4. Kiểm thử workflow trong staging/canary.
5. Gỡ quyền wildcard/admin khỏi mọi đường kế thừa.
6. Chạy lại negative tests để xác nhận không còn quyền thừa.
7. Lưu change record và người phê duyệt.

Thứ tự này giảm thời gian gián đoạn nhưng không để trạng thái quyền rộng tồn tại sau khi chuyển đổi. Có thể dùng change window khi việc gỡ quyền ảnh hưởng release đang chạy.

## 13. Lab: sửa một CI account đang có nx-admin

### Tình huống

Pipeline Maven có service identity ci-orders-release. Hiện account được gán role nx-admin vì trước đây gặp lỗi 403 khi deploy package. Yêu cầu mới: chỉ resolve từ maven-public và publish artifact vào orders-releases.

### Bước 1 — Ghi quyền hiện tại

Kiểm tra user, role trực tiếp, role lồng và external group. Ghi lại mọi privilege rộng, đặc biệt nx-admin/nx-all và repository-admin wildcard.

### Bước 2 — Tạo role hẹp

~~~text
Role: ci-orders-read
  nx-repository-view-maven2-maven-public-read

Role: ci-orders-publish
  nx-repository-view-maven2-orders-releases-add
  nx-repository-view-maven2-orders-releases-read
~~~

Tên repository và privilege phải khớp instance. Nếu client cần thêm metadata/action, xác minh từng request rồi mới bổ sung.

### Bước 3 — Gán role và kiểm thử canary

Tạm gán role hẹp, xác minh pipeline canary có thể resolve và deploy package version test. Kiểm tra Browse/component/asset và tải lại artifact.

### Bước 4 — Gỡ nx-admin

Gỡ nx-admin khỏi account và mọi group/nested role cấp quyền tương đương. Rà soát xem user có nx-users-update hoặc nx-roles-all từ nguồn khác hay không.

### Bước 5 — Negative test

Thử bằng account lab hoặc môi trường staging:

- Publish sang other-team-releases: phải bị từ chối.
- Delete artifact: phải bị từ chối.
- Sửa repository config: phải bị từ chối.
- Thay role user: phải bị từ chối.

### Bước 6 — Ghi nhận

| Trường | Trước | Sau |
|---|---|---|
| Role | nx-admin | ci-orders-read, ci-orders-publish |
| Read scope | Toàn instance | maven-public |
| Publish scope | Toàn instance | orders-releases |
| Delete/admin | Có thể có | Không |
| Owner | Team Orders | Team Orders |
| Test | Pipeline có quyền rộng | Positive/negative tests đạt |

Không đóng change chỉ vì build xanh; phải chứng minh quyền ngoài phạm vi bị từ chối.

## 14. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| CI 403 khi tải dependency | Thiếu read trên group/member, sai role hoặc URL | Kiểm tra endpoint, format và read privilege |
| CI 403 khi publish | Thiếu add trên hosted, gửi nhầm group URL hoặc policy cấm redeploy | Kiểm tra hosted target, add privilege, version/deployment policy |
| Role read-only nhưng vẫn push được | Một role/group khác cấp add hoặc wildcard | Rà soát effective roles và nested/external groups |
| Gỡ read role nhưng vẫn tải được | Một privilege khác hoặc anonymous access vẫn cấp read | Kiểm tra mọi đường cấp quyền và anonymous role |
| Browse được nhưng download 403 | Chỉ có browse, thiếu read | Chỉ thêm read nếu workload thực sự cần download |
| Search 403 dù browse có | Thiếu nx-search-read hoặc version có behavior khác | Kiểm tra Nexus version và search privilege |
| User tự nâng được quyền | Có nx-users-update/users admin permission | Thu hồi privilege, kiểm tra audit và role changes |
| CI có repository admin nhưng không publish được | Repository-view add vẫn thiếu hoặc endpoint/action không đúng | Phân biệt repository-admin với repository-view |
| Group đọc được private member | Private repository nằm trong group mà identity có read | Tách group hoặc thu hẹp member/access |
| Anonymous tải được package private | Anonymous role có read rộng hoặc group chứa private member | Hạn chế anonymous role và group |
| Selector không cho upload | Expression không match path/metadata, privilege thiếu action | Preview selector và kiểm tra client request path |
| Gỡ wildcard làm pipeline hỏng | Pipeline phụ thuộc quyền dư thừa trước đó | Ghi request, thêm privilege cụ thể rồi kiểm thử lại |

## 15. Checklist trước khi duyệt CI permission

### Identity và role

- [ ] Account có owner/team và mục đích rõ ràng.
- [ ] Build reader và release publisher được tách khi có thể.
- [ ] Không gán nx-admin, nx-all hoặc wildcard repository-wide.
- [ ] Không có users-update, roles-all, privileges-all hoặc script-run không cần thiết.
- [ ] Đã kiểm tra nested role và external group mapping.

### Repository và namespace

- [ ] Read chỉ trên group/repository cần dùng.
- [ ] Add chỉ trên hosted target cần publish.
- [ ] Edit/delete chỉ cấp khi có use case cụ thể.
- [ ] Group không làm lộ private member.
- [ ] Anonymous role chỉ đọc repository public đã duyệt.
- [ ] Content selector được kiểm tra match và non-match nếu dùng.

### Kiểm thử và audit

- [ ] Positive tests: restore/download/publish trong phạm vi được cấp thành công.
- [ ] Negative tests: read/publish/delete/admin ngoài phạm vi bị từ chối.
- [ ] Không chỉ dựa vào tên role để kết luận quyền hiệu lực.
- [ ] Change có owner, reviewer và record.
- [ ] Có lịch review role/token và xử lý quyền dư thừa.
- [ ] Pipeline không log secret hoặc credential file.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Một user có role read-only và role wildcard add/delete. Role read-only có hạn chế được role wildcard không?

*Gợi ý:* Không. Quyền Nexus được cấp cộng dồn; phải gỡ privilege rộng khỏi mọi đường gán.

**Câu 2.** Tại sao CI publish package không cần repository-admin privilege?

*Gợi ý:* Publish là thêm artifact vào nội dung repository, thường cần repository-view add. Repository-admin thay đổi cấu hình repository.

**Câu 3.** Vì sao nx-users-update được xem là quyền nhạy cảm tương đương admin?

*Gợi ý:* Người có quyền này có thể thay đổi role của user khác, kể cả chính mình, và tự gán nx-admin qua API.

**Câu 4.** Build reader có browse nhưng không có read. Điều gì được phép và bị chặn?

*Gợi ý:* Có thể xem/duyệt metadata theo privilege, nhưng không tải artifact.

**Câu 5.** User không có direct read trên hosted nhưng có read trên group chứa hosted. User có tải package hosted qua group được không?

*Gợi ý:* Có thể, vì group privilege cho phép truy cập nội dung member thông qua group endpoint; direct member access vẫn là phạm vi riêng.

**Câu 6.** Khi CI nhận 403, vì sao không nên gán nx-admin ngay?

*Gợi ý:* 403 có thể do endpoint, method, content selector, deployment policy hoặc thiếu đúng một action; cần xác định request và cấp quyền hẹp.

### Ghi nhớ cuối bài

Tránh wildcard và quyền quản trị cho CI bằng cách **thiết kế quyền từ workload và request thực tế**. Dùng repository-view read cho reader, add trên đúng hosted cho publisher, browse/search khi chỉ cần metadata, và content selector khi phải giới hạn namespace. Kiểm tra cả role kế thừa, group, anonymous access và privilege quản lý identity. Vì quyền Nexus cộng dồn, cách duy nhất để bỏ quyền rộng là loại bỏ nó khỏi mọi nguồn gán; sau đó chứng minh bằng cả positive lẫn negative tests.

## 17. Tài liệu tham khảo

1. [Sonatype – Access Control](https://help.sonatype.com/en/access-control.html): RBAC, least privilege, access review và nguyên tắc quyền cộng dồn.
2. [Sonatype – Privileges](https://help.sonatype.com/en/privileges.html): action, wildcard, repository view/admin, browse/read và privilege mặc định.
3. [Sonatype – Roles](https://help.sonatype.com/en/roles.html): tạo role, gán privilege và nested roles.
4. [Sonatype – Content Selectors](https://help.sonatype.com/en/content-selectors.html): giới hạn quyền theo path/namespace.
5. [Sonatype – Repository Types](https://help.sonatype.com/en/repository-types.html): quyền qua group và repository member.
6. [Sonatype – Users](https://help.sonatype.com/en/users.html): user, security realm và anonymous identity.
7. [Sonatype – Security Management API](https://help.sonatype.com/en/security-management-api.html): quản lý users, roles, privileges và content selectors.
8. [Sonatype – API Reference](https://help.sonatype.com/en/api-reference.html): REST endpoints cho security management.
9. [Sonatype Support – Grant anonymous access to a specific repository](https://support.sonatype.com/hc/en-us/articles/360050779593-How-to-grant-anonymous-access-to-a-specific-repository): thu hẹp anonymous read/browse theo repository.
