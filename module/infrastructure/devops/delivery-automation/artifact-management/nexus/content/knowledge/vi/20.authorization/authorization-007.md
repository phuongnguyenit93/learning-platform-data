# Kiểm tra tác động của quyền qua repository group trong Nexus Repository

## 1. Bài toán: một URL group, nhiều repository và nhiều quyền

Một tổ chức dùng **Sonatype Nexus Repository** để quản lý artifact nội bộ và proxy các nguồn bên ngoài. Để developer chỉ cần cấu hình một URL, nhóm vận hành tạo group tên:

~~~text
maven-public
  - maven-releases (hosted)
  - maven-snapshots (hosted)
  - maven-central (proxy)
~~~

Nhóm muốn developer đọc dependency qua group, publisher chỉ upload vào hosted releases, còn operator quản trị repository. Sau khi gán quyền, kết quả kiểm thử khiến nhóm bất ngờ:

- User có quyền read trên group tải được artifact từ hosted member qua group URL.
- Cùng user đó gọi trực tiếp hosted URL lại bị từ chối.
- Một user được gán role read-only vẫn có thể upload vì role khác cấp wildcard.
- Một user Browse được repository nhưng không tải được artifact.
- Đổi thứ tự group member khiến request trả về nội dung khác khi nhiều member có cùng path.

Đây là những hành vi quan trọng khi kiểm soát quyền qua repository group. **Group gom endpoint và nội dung; quyền trên group và quyền trực tiếp trên member là hai phạm vi request khác nhau.** Đồng thời, Nexus cấp quyền theo mô hình grant/additive: thêm một privilege không tự thu hồi privilege được cấp từ role khác.

Bài thuộc chương **Phân quyền** trong module vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành. Chủ đề trực tiếp là **kiểm tra tác động của quyền qua repository group**.

Sau bài học, bạn có thể:

1. Giải thích request qua group khác request trực tiếp vào member như thế nào.
2. Dự đoán quyền hiệu lực khi user có nhiều role và privilege.
3. Phân biệt browse, read, add, edit và delete.
4. Kiểm tra tác động của group membership và thứ tự member.
5. Dùng content selector để giới hạn quyền theo path/namespace khi format hỗ trợ.
6. Thiết kế role cho consumer, publisher và operator theo least privilege.
7. Kiểm tra anonymous access và tránh vô tình công khai hosted member.
8. Tạo ma trận kiểm thử group URL, member URL, search, browse, download và upload.
9. Điều tra 401/403/404 bằng bằng chứng từ client, Nexus và cấu hình RBAC.

> Ví dụ repository, username, role và endpoint trong bài là minh họa. Quyền cụ thể phụ thuộc Nexus version, repository format, edition, realm và privilege được tạo trong instance. Hãy kiểm tra privilege thực tế trong UI/API của môi trường. Bài tập trung vào cơ chế phân quyền repository group; không tự suy ra rằng mọi format hoặc mọi phiên bản hỗ trợ content selector và cùng một tập hành động.

## 2. Các khái niệm authorization cần nắm

### 2.1. Authentication và authorization khác nhau

**Authentication** xác định request thuộc về ai. **Authorization** quyết định identity đó được làm gì trên repository hoặc chức năng Nexus.

Ví dụ:

- Docker client gửi credential và Nexus xác thực user.
- Sau khi xác thực, Nexus kiểm tra user có quyền pull image trên repository hay không.
- Một user có thể đăng nhập UI thành công nhưng không có quyền tải Maven artifact.
- Một user có thể tải được artifact public theo anonymous role mà không cần login.

Vì vậy, khi điều tra một request thất bại, hãy tách câu hỏi:
1. Nexus có nhận diện đúng identity không?
2. Identity có privilege tương ứng với hành động và repository không?

### 2.2. Mô hình RBAC

Nexus sử dụng Role-Based Access Control. Các thành phần chính:

| Thành phần | Vai trò |
| --- | --- |
| User | Identity cá nhân hoặc hệ thống gửi request tới Nexus |
| User group / external group | Nhóm identity được quản lý nội bộ hoặc từ IdP |
| Privilege | Một quyền cụ thể, ví dụ read trên một repository |
| Content Selector | Điều kiện chọn nội dung theo path/namespace |
| Role | Nhóm privilege và/hoặc role khác |
| Realm / identity provider | Nguồn xác thực và user/group |

Luồng khái quát:

~~~mermaid
flowchart TD
  U["User hoặc service account"] --> M["User / external group mapping"]
  M --> R["Role"]
  R --> P["Privileges"]
  P --> V["Repository view hoặc content selector"]
  V --> A["Authorization decision"]
  A --> E["Cho phép hoặc từ chối request"]
~~~

Một user có thể có nhiều role. Role có thể chứa nhiều privilege và có thể bao gồm role khác. Vì thế, kiểm tra một role riêng lẻ chưa đủ; cần tính toàn bộ role hiệu lực của user.

### 2.3. Quyền được cấp, không phải quy tắc deny

Một nguyên tắc quan trọng trong Nexus: **privilege cấp quyền truy cập, không phải cơ chế thu hồi quyền của privilege khác**. Nếu user có:

~~~text
nexus:repository-view:maven2:maven-public:read
nexus:repository-view:maven2:maven-central:*
~~~

thì quyền wildcard trên maven-central bổ sung các hành động cho repository đó. Một role khác chỉ có read trên maven-public không thể giới hạn hoặc gỡ quyền wildcard đã cấp.

Khi một user có quyền quá rộng:
- Kiểm tra tất cả direct roles và inherited roles.
- Kiểm tra external role mapping/group mapping.
- Kiểm tra default/anonymous role.
- Kiểm tra wildcard privilege.
- Gỡ privilege rộng ở nguồn đã cấp; không cố thêm role hẹp hơn để “deny”.

## 3. Repository group và phạm vi của privilege

### 3.1. Group là một repository endpoint tổng hợp

Group repository kết hợp nhiều repository, kể cả group khác nếu format/cấu hình hỗ trợ, để consumer sử dụng một URL. Ví dụ:

~~~text
maven-public
  ├── maven-releases
  ├── maven-snapshots
  └── maven-central
~~~

Consumer cấu hình một URL:

~~~text
https://nexus.example.internal/repository/maven-public/
~~~

Nexus xử lý request qua group và tìm content trong các member. Admin có thể thêm repository phù hợp vào group mà consumer không cần đổi URL.

### 3.2. Quyền group chỉ có hiệu lực khi request đi qua group

Tài liệu Sonatype nêu rõ: khi user được cấp privilege trên một group repository, user nhận quyền đó với các member bắc cầu **chỉ khi request được gửi tới endpoint group**. Request trực tiếp tới member repository chỉ hoạt động nếu user có privilege riêng trên member đó.

Ví dụ:

| Request | User có read trên maven-public | User không có read trên maven-releases |
| --- | --- | --- |
| GET artifact qua maven-public | Có thể được phép | Group privilege áp dụng cho nội dung qua group |
| GET cùng artifact qua maven-releases | Không được cấp từ group | Cần quyền trực tiếp trên member |
| Browse member trực tiếp | Không được cấp từ group | Cần browse privilege trên member |
| Search theo group | Theo quyền search/browse/read và version | Không đồng nghĩa quyền trực tiếp member |

Đây là điều cần kiểm thử trên URL thật. Không kết luận từ việc user tải được artifact qua group rằng user có thể truy cập thẳng mọi member.

Nguồn: [Sonatype Privileges](https://help.sonatype.com/en/privileges.html) và [Repository Types](https://help.sonatype.com/en/repository-types.html).

### 3.3. Sơ đồ hai đường request

~~~mermaid
flowchart TD
  U["Consumer có read trên maven-public"] --> G["GET /repository/maven-public/..."]
  G --> GM["Group authorization"]
  GM --> M["Member nội dung: maven-releases"]
  U --> D["GET /repository/maven-releases/..."]
  D --> DM["Direct member authorization"]
  GM --> OK["Có thể cho phép theo group privilege"]
  DM --> NO["Không có member privilege: từ chối"]
~~~

Group privilege không biến member thành public. Nó cho phép một request được ủy quyền qua group truy cập nội dung mà group tổng hợp.

### 3.4. Quyền group không phải quyền quản lý group

Phân biệt:
- **Repository content privilege:** đọc, browse, thêm/sửa/xóa content.
- **Repository administration privilege:** tạo, cập nhật, xóa cấu hình repository.
- **System privilege:** quản lý user, role, realm, task hoặc chức năng quản trị.

User có read trên group không mặc nhiên được thêm member, đổi remote URL hay xóa repository. Tách role consumer khỏi role repository administrator.

## 4. Member order và kết quả request qua group

### 4.1. Thứ tự member có ý nghĩa

Nexus tìm content từ member theo thứ tự cấu hình trong group; member đứng trước được kiểm tra trước khi tiếp tục tới member sau. Điều này quan trọng khi nhiều member có cùng path hoặc cùng tọa độ artifact.

Ví dụ:

~~~text
maven-public
  1. maven-releases
  2. maven-central
~~~

Nếu cùng tọa độ xuất hiện trong nhiều member, thứ tự có thể ảnh hưởng content được trả về. Không xem group là một phép merge metadata không xung đột.

### 4.2. Path collision và nguồn authoritative

Một artifact cùng path có thể xuất hiện trong hosted và proxy. Ví dụ:

~~~text
com/acme/payment-core/4.2.0/payment-core-4.2.0.pom
~~~

Nếu cả hosted lẫn proxy có tọa độ này, cần biết member nào là nguồn chuẩn. Một package nội bộ bị trùng với public package có thể gây nhầm nguồn hoặc dependency confusion.

Biện pháp:
- Dùng namespace nội bộ được quản lý.
- Không đưa proxy không tin cậy vào group phục vụ package private nếu chưa có source policy.
- Giữ release nội bộ ở hosted có owner rõ ràng.
- Kiểm tra member order và content thực tế.
- Ghi URL/repository source trong điều tra release.
- Nếu có xung đột, xử lý source of truth; không chỉ đổi thứ tự để che vấn đề.

### 4.3. Thay đổi group là thay đổi hành vi consumer

Thêm hoặc sắp xếp lại member có thể làm thay đổi:
- Artifact nào được trả về khi có path trùng.
- Nội dung mới có khả năng resolve hay không.
- Request nào đi tới upstream.
- Latency và cache hit/miss.
- Nội dung consumer nhìn thấy mà không cần đổi URL.

Quản lý thay đổi group như change có tác động phát hành. Kiểm tra trước/sau bằng một số tọa độ artifact đại diện, bao gồm tọa độ có xung đột.

## 5. Hiểu các hành động browse, read, add, edit và delete

### 5.1. Repository view privileges

Repository view privilege kiểm soát các hành động trên repository/format:

| Action | Ý nghĩa vận hành |
| --- | --- |
| Browse | Xem/list nội dung hoặc metadata qua browse UI/API |
| Read | Đọc/tải artifact |
| Add | Thêm nội dung, upload artifact |
| Edit | Chỉnh sửa nội dung hoặc metadata theo cơ chế format |
| Delete | Xóa nội dung |

Tên privilege thường có dạng:

~~~text
nexus:repository-view:<format>:<repository>:<action>
~~~

Ví dụ minh họa:

~~~text
nexus:repository-view:maven2:maven-public:read
nexus:repository-view:maven2:maven-public:browse
nexus:repository-view:maven2:maven-releases:add
~~~

Tên format và repository phải khớp đối tượng được tạo trong Nexus. Chọn privilege thực tế từ UI/API; không tự gõ wildcard khi không hiểu phạm vi.

### 5.2. Browse không đồng nghĩa download

Một người có thể cần xem package tồn tại, version hoặc metadata nhưng không được tải nội dung. Nexus phân biệt browse và read.

Lịch sử version có ảnh hưởng: Nexus 3.57.0 thay đổi hành vi search và yêu cầu read trong một số trường hợp; từ 3.76.0, tìm kiếm được khôi phục để không còn đòi read theo cách cũ. Với use case chỉ xem qua search/browse mà không tải, tài liệu Sonatype hướng dẫn dùng nx-search-read và repository browse privilege theo format/repository. Kiểm tra hành vi đúng version đang triển khai.

Không cho rằng browse là một quyền đọc file khác tên. Hãy test:
- UI Browse.
- Search API/UI.
- Direct artifact GET.
- Group artifact GET.
- Download bằng package manager.

Nguồn: [Sonatype Privileges](https://help.sonatype.com/en/privileges.html).

### 5.3. Add không phải quyền trên mọi repository

Publisher được cấp add trên một hosted cụ thể có thể upload vào repository đó. Việc có read trên group không tự cấp add trên hosted member. Ngược lại, có quyền add trên hosted không tự cấp direct read trên group.

Một thiết kế thường gặp:
- Consumer: read trên group.
- Publisher: add trên hosted release hoặc snapshot.
- Release manager: browse/read hosted và thao tác promote theo quy trình.
- Operator: repository administration.
- Auditor: browse/search nhưng không download nếu policy hỗ trợ và đã test.

### 5.4. Delete cần tách riêng

Không cấp delete chỉ vì publisher cần upload. Xóa release có thể làm hỏng build tái lập, rollback hoặc deployment đang chạy. Cấp delete cho cleanup/operator theo quy trình retention và audit riêng.

### 5.5. Privilege wildcard

Privilege wildcard có thể cấp nhiều hành động trên repository/format. Ví dụ quyền kiểu:

~~~text
nexus:repository-view:maven2:maven-central:*
~~~

có phạm vi rộng hơn read/browse. Nếu user vẫn upload/xóa được dù role consumer chỉ có read, tìm wildcard ở các role khác hoặc role lồng nhau.

## 6. Content Selectors: giới hạn theo namespace/path

### 6.1. Khi nào dùng?

Repository view privilege thường áp dụng toàn repository. Nếu nhiều team chia sẻ cùng hosted repository và cần giới hạn upload/read theo namespace/path, **Content Selector** có thể nhắm đến nội dung cụ thể trong repository.

Mô hình:

~~~text
Content Selector
      ↓
Custom Privilege
      ↓
Role
      ↓
User hoặc Group
~~~

Ví dụ một selector nhắm Maven path dưới namespace com/acme/payments. Cú pháp CSEL và field có thể phụ thuộc format; phải thử trên repository test trước khi áp dụng production.

### 6.2. Quy trình cấu hình

1. Tạo Content Selector ở Settings → Content Selectors.
2. Đặt tên và search expression theo CSEL.
3. Kiểm tra selector match đúng artifact cần thiết.
4. Tạo custom privilege loại Repository Content Selector.
5. Chọn selector, format, repository và action (browse/read/edit/add/delete) được yêu cầu.
6. Gắn privilege vào role.
7. Gán role cho user hoặc group.
8. Test positive và negative cases.
9. Review các role khác để bảo đảm không có wildcard/direct privilege mở rộng hơn.

Nguồn: [Sonatype Content Selectors](https://help.sonatype.com/en/content-selectors.html).

### 6.3. Ví dụ logic namespace

Giả sử team Payments quản lý Maven groupId:

~~~text
com.acme.payments
~~~

Mục tiêu:
- Team Payments được upload/read trong namespace này theo cấu hình selector.
- Team Analytics không được sửa namespace Payments.
- Consumer chung vẫn read group theo policy.
- Publisher Payments không được delete release nếu không có quyền.

Không lấy ví dụ selector trong bài làm biểu thức production dùng ngay. Viết CSEL đúng theo component path của format và test với tọa độ thực. Một selector match sai có thể cấp quyền quá rộng hoặc khiến publish lỗi.

### 6.4. Content Selector không tạo deny rule

Content Selector privilege cũng là cơ chế cấp quyền cho content phù hợp. Nó không phủ định repository-wide privilege đã được user nhận từ role khác. Nếu user có wildcard add/delete trên toàn repository, selector read-only không làm giảm quyền đó.

## 7. Thiết kế role cho repository group

### 7.1. Vai trò consumer

Consumer cần cài dependency qua group. Role ví dụ:

~~~text
role: artifact-consumer
privileges:
  - read on maven-public
  - browse on maven-public (nếu cần)
~~~

Đây là logic role, không phải YAML cấu hình Nexus. Consumer không cần add/edit/delete, repository administration hoặc user management.

### 7.2. Publisher

Publisher phát hành vào hosted cụ thể:

~~~text
role: billing-release-publisher
privileges:
  - add on maven-releases (hoặc hosted được giao)
  - read/browse nếu quy trình publish cần kiểm tra artifact
~~~

Không cấp quyền add trên group chỉ vì group là URL consumer. Không cấp delete nếu publisher không thực hiện cleanup.

Nếu cần giới hạn publisher theo namespace trong repository dùng chung, cân nhắc content selector và custom privilege được hỗ trợ cho format. Nếu không thể giới hạn an toàn, chia hosted repository theo team/product.

### 7.3. Operator

Operator cần quản lý repository config, group membership, proxy URL, connector, blob store hoặc policy tùy trách nhiệm. Những quyền đó nằm ở nhóm quản trị repository/system, không phải consumer content role.

Phân biệt operator với global administrator. Chỉ cấp chức năng quản trị cần thiết và duy trì ít nhất một nhóm admin khẩn cấp được bảo vệ theo quy trình.

### 7.4. Ma trận vai trò tham khảo

| Vai trò | Group read | Group browse | Hosted add | Hosted delete | Manage repository |
| --- | --- | --- | --- | --- | --- |
| Developer consumer | Có | Theo nhu cầu | Không | Không | Không |
| CI consumer | Có | Thường không cần | Không | Không | Không |
| CI publisher | Theo nhu cầu | Theo nhu cầu | Có, đúng hosted | Không | Không |
| Release manager | Có | Có | Theo quy trình | Theo approval | Không hoặc hạn chế |
| Repository operator | Theo nhu cầu | Có | Theo trách nhiệm | Theo quy trình | Có, theo phạm vi |
| Auditor | Theo policy | Có | Không | Không | Không |

Quyền thực tế cần được kiểm tra cùng các role khác của user. Bảng không phải một deny matrix; privilege từ nhiều role được cộng lại.

## 8. Anonymous access và default role

### 8.1. Anonymous là một identity

Nexus có user anonymous và role mặc định có thể cấp browse/read trên repository. Nếu anonymous access bật và privilege quá rộng, người không đăng nhập có thể đọc nội dung qua group endpoint.

Một group có member hosted private không tự làm member private nếu anonymous có quyền read group. Group privilege cấp quyền truy cập nội dung member khi request qua group. Vì vậy, một group public có thể làm lộ artifact hosted được đưa vào group.

### 8.2. Kiểm tra anonymous ở cả hai đường

Kiểm tra từ client sạch không có credential:

~~~bash
curl --silent --show-error --output /dev/null --write-out "%{http_code}\n" \
  https://nexus.example.internal/repository/maven-public/com/acme/app/1.0/app-1.0.jar

curl --silent --show-error --output /dev/null --write-out "%{http_code}\n" \
  https://nexus.example.internal/repository/maven-releases/com/acme/app/1.0/app-1.0.jar
~~~

Các URL là ví dụ. So:
- Group endpoint.
- Member endpoint trực tiếp.
- Browse/search endpoint nếu dùng.
- Consumer có credential.
- Anonymous không có credential.

Máy developer có thể còn credential trong Maven settings, npm config hoặc Docker credential store; hãy sử dụng profile sạch để kiểm tra anonymous thật.

### 8.3. Quy tắc bảo vệ group

Nếu group chứa nội dung private:
- Không cấp anonymous read trên group đó.
- Tạo group public riêng với member đã được phân loại public.
- Kiểm tra direct hosted endpoint và group endpoint.
- Kiểm tra proxy/group không expose private upstream credential.
- Test từ ngoài network trust boundary theo thiết kế.

Nguồn: [Sonatype Access Control](https://help.sonatype.com/en/access-control.html) và [Users](https://help.sonatype.com/en/users.html).

## 9. Tác động của group với từng đường truy cập

### 9.1. Bảng quyết định

Giả sử:
- User U có read/browse trên group G.
- G chứa hosted H và proxy P.
- U không có privilege trực tiếp trên H hoặc P.

| Request | Kết quả cần hiểu |
| --- | --- |
| Đọc artifact qua G | Có thể được phép theo quyền G |
| Browse qua G | Có thể được phép theo browse G |
| Search theo G | Phụ thuộc search privilege/version |
| Đọc trực tiếp qua H | Không được suy ra từ quyền G |
| Browse trực tiếp H | Không được suy ra từ quyền G |
| Đọc trực tiếp P | Không được suy ra từ quyền G |
| Upload trực tiếp H | Cần add privilege trên H |
| Upload qua G | Không phải thiết kế publish; cần endpoint và quyền format phù hợp |
| Thay group member | Cần quyền quản lý repository/group |
| Đọc group khác | Cần privilege của group đó |

Điểm quyết định là **URL/repository nhận request**. Cùng một file có thể truy cập qua group thành công nhưng truy cập trực tiếp member thất bại.

### 9.2. Search là một luồng riêng cần kiểm thử

Search có privilege riêng và hành vi từng thay đổi theo Nexus release. Không suy ra rằng browse/read group sẽ luôn cho phép mọi dạng search hoặc ngược lại. Nếu yêu cầu audit chỉ xem tên/version mà không download, kiểm tra nx-search-read cùng browse privileges theo tài liệu version.

### 9.3. Package client có thể tạo nhiều request

Maven/npm/Docker không chỉ gửi một request. Client có thể:
- Tra metadata/index.
- Resolve version/dependency.
- Tải manifest/descriptor.
- Tải asset/layer/tarball.
- Gửi checksum hoặc request kiểm tra bổ sung.

Một user có thể vượt qua metadata request nhưng thất bại khi lấy asset nếu privilege hoặc endpoint khác. Khi test, dùng client gốc và log verbose đã lọc secret để nhìn toàn bộ flow.

## 10. Kiểm thử tác động của quyền một cách có hệ thống

### 10.1. Xác định identity và privilege hiệu lực

Trước khi kiểm thử, thu thập:

- User hoặc service account đang dùng.
- Local/external realm và external group mapping.
- Tất cả role trực tiếp và role lồng nhau.
- Default/anonymous role nếu request không auth.
- Repository view privilege.
- Content selector privilege.
- Wildcard privilege.
- Admin/system privileges.
- Group membership, member order và repository status.

Không chỉ nhìn một role được gán trong ticket. Cần biết toàn bộ quyền hiệu lực.

### 10.2. Ma trận kiểm thử tối thiểu

| Identity | Group read | Group browse | Direct member read | Hosted add | Hosted delete |
| --- | --- | --- | --- | --- | --- |
| Consumer | Cho phép | Theo policy | Từ chối nếu không được cấp trực tiếp | Từ chối | Từ chối |
| Publisher | Theo nhu cầu | Theo nhu cầu | Theo privilege riêng | Cho phép trên hosted được giao | Từ chối |
| Operator | Theo nhiệm vụ | Cho phép | Theo nhiệm vụ | Theo nhiệm vụ | Theo approval |
| Anonymous | Theo public policy | Theo public policy | Theo member policy | Từ chối | Từ chối |

Đây là kết quả kỳ vọng cho mô hình thiết kế, không phải kết quả bắt buộc của mọi instance. Role khác, default role và wildcard có thể làm kết quả khác.

### 10.3. Test positive và negative

Mỗi privilege cần ít nhất:
- **Positive test:** hành động được phép thành công.
- **Negative test:** hành động ngoài phạm vi bị từ chối.
- **Boundary test:** cùng content qua group và member trực tiếp.
- **Identity test:** request có credential và không credential.
- **Inheritance test:** user có nhiều role hoặc external group.
- **Collision test:** hai member có cùng path/version.

Ví dụ consumer:
1. GET asset qua group: thành công.
2. GET cùng asset qua hosted trực tiếp: bị từ chối nếu không có direct privilege.
3. PUT asset vào hosted: bị từ chối.
4. Browse group: theo policy.
5. Anonymous request: kết quả theo default anonymous role.

## 11. Thực hành kiểm tra qua HTTP và client gốc

### 11.1. Kiểm tra HTTP read

Dùng URL artifact đã biết:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --output /tmp/group-artifact.jar \
  "https://nexus.example.internal/repository/maven-public/com/acme/app/1.0/app-1.0.jar"
~~~

Sau đó thử direct member URL với cùng account. Không bật shell tracing hoặc in credential. Ghi status, endpoint và hash để so nội dung.

### 11.2. Kiểm tra upload

Publisher upload vào hosted đã được cấp:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_PUBLISHER:$NEXUS_PUBLISH_TOKEN" \
  --upload-file smoke-test.txt \
  "https://nexus.example.internal/repository/raw-staging/authz-test/smoke-test.txt"
~~~

Consumer read-only thực hiện cùng thao tác trong repository lab; request phải bị từ chối. Không dùng production release path cho negative upload test.

### 11.3. Kiểm tra bằng Maven

Cấu hình một Maven mirror tới group và chạy resolve dependency bằng account consumer. Sau đó thử direct member endpoint trong môi trường test hoặc dùng URL được cấu hình riêng để xác định quyền member.

~~~bash
mvn -U dependency:get \
  -Dartifact=com.acme:payment-core:4.2.0 \
  -DremoteRepositories=nexus-group::default::https://nexus.example.internal/repository/maven-public/
~~~

Lệnh và option có thể khác với cấu hình settings.xml của tổ chức. Không để password trong command line; dùng Maven settings server credentials hoặc secret injection phù hợp. Client có thể cache artifact local; dùng local repository riêng trong lab khi cần chứng minh request thực sự tới Nexus.

### 11.4. Kiểm tra bằng npm hoặc Docker

Với npm, phân biệt group URL cài package và hosted URL publish; với Docker, phân biệt endpoint group/pull và hosted/push. Không giả định một user có quyền read group cũng có quyền publish vào member hosted.

Dùng lệnh client gốc, credential store sạch và image/package chưa có trong cache khi kiểm tra. Kết hợp Nexus access logs để xác định request đi qua group hay direct member.

## 12. Search, browse và quyền tối thiểu

### 12.1. Use case chỉ xem metadata

Một số team audit cần xem tên, version hoặc metadata để đối chiếu inventory, nhưng không được download binary. Có thể thiết kế bằng:
- nx-search-read.
- Repository browse privilege.
- Không cấp repository read nếu version/use case cho phép tách biệt.

Tài liệu Sonatype nêu hành vi search đã thay đổi: Nexus 3.57.0 từng yêu cầu nx-repository-view read để search; từ 3.76.0, hành vi được khôi phục để search không cần read theo cách đó. Vì vậy, test trên đúng version và không sao chép role cũ một cách máy móc.

### 12.2. Browse không đồng nghĩa không có rủi ro

Metadata có thể tiết lộ tên package private, version nội bộ, path và thời điểm phát hành. Dù không tải binary, browse/search vẫn có thể làm lộ thông tin kiến trúc. Cấp browse theo nhu cầu và đánh giá dữ liệu metadata.

### 12.3. Role theo công việc

Cấu trúc role có thể gồm:
- artifact-consumer.
- team-a-publisher.
- release-manager.
- repository-operator.
- artifact-auditor.

Tên role là convention. Mỗi role cần mô tả owner, privilege, repository, selector nếu có, review date và quy trình cấp/thu hồi.

## 13. Troubleshooting quyền qua group

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xác minh |
| --- | --- | --- |
| Group URL trả 403 | User thiếu privilege trên group hoặc anonymous policy | Xem role hiệu lực và group read |
| Group URL tải được nhưng direct member trả 403 | Chỉ có quyền group | Đây là hành vi dự kiến; kiểm tra member privilege |
| Direct member vẫn tải được dù không có role dự kiến | Role khác, wildcard hoặc anonymous | Kiểm tra tất cả role/default role |
| Consumer upload được | Add/wildcard được cấp từ role khác | Tìm repository-view add và wildcard |
| Browse được nhưng download bị từ chối | Có browse nhưng thiếu read | Test GET artifact cụ thể |
| Search hoạt động ngoài dự kiến | Search privilege và version behavior | Kiểm tra nx-search-read, browse/read và version |
| Group trả artifact sai version/content | Member order hoặc path collision | Tải từ từng member và so checksum |
| Hosted có artifact nhưng group không thấy | Group thiếu member, trạng thái member hoặc path | Kiểm tra membership và request log |
| Anonymous đọc được hosted qua group | Anonymous có read trên group | Thử client sạch và xem anonymous role |
| Gỡ một role nhưng user vẫn có quyền | Privilege được cấp từ role khác/group mapping | Tính lại quyền hợp nhất |
| Content selector không giới hạn như mong đợi | Selector expression sai hoặc privilege rộng hơn | Test CSEL, custom privilege và wildcard |
| UI Browse khác REST/client | API path và privilege khác nhau | Ghi chính xác endpoint/action |
| Sau thay role vẫn thấy hành vi cũ | Permissions cache hoặc client credential/cache | Kiểm tra version, role change, thử lại từ client sạch |

### 13.1. Checklist điều tra

1. Ghi user/service account và realm.
2. Xác định URL request là group hay member trực tiếp.
3. Xác định HTTP method và action (browse/read/add/edit/delete).
4. Liệt kê toàn bộ role hiệu lực.
5. Kiểm tra wildcard và default/anonymous role.
6. Kiểm tra repository privilege đúng format/name.
7. Kiểm tra selector nếu dùng.
8. Kiểm tra group members và thứ tự.
9. Kiểm tra member trực tiếp bằng cùng identity.
10. Đối chiếu log và phiên bản Nexus.
11. Lặp lại bằng profile credential sạch.
12. Ghi root cause và kiểm thử positive/negative sau sửa.

### 13.2. Permissions cache

Tài liệu Access Control nêu Permissions Cache được giới thiệu mới trong 3.89.0 và bật mặc định; nó lưu kết quả permission đã tính để tái sử dụng. Nexus tự clear cache khi có một số thay đổi security như cập nhật role hoặc authorization settings. Trước khi kết luận quyền cũ vẫn tồn tại sau thay đổi, kiểm tra thay đổi đã lưu, version và log. Không tự sửa cấu hình cache chỉ vì một lần test chưa phản ánh thay đổi.

Nếu cần điều chỉnh cache theo hướng dẫn hỗ trợ, phải dùng đúng thuộc tính và hướng dẫn của version đang chạy. Không tắt cache production theo phản xạ; xác định vấn đề bằng test lặp lại và audit evidence.

Nguồn: [Sonatype Access Control](https://help.sonatype.com/en/access-control.html).

## 14. Quản trị thay đổi quyền và audit

### 14.1. Mọi thay đổi quyền cần có lý do

Change record nên có:
- Requester và approver.
- User/group/service account.
- Role được thêm/gỡ.
- Privilege và repository/group.
- Content selector nếu có.
- Hành động được phép.
- Negative tests cần đạt.
- Thời điểm áp dụng và review date.

Không chỉ ghi “cấp quyền Nexus”. Nêu rõ endpoint, repository và hành động.

### 14.2. Audit định kỳ

Định kỳ rà soát:
- User không còn owner.
- Service account token/role đã lỗi thời.
- User có wildcard hoặc admin role không cần thiết.
- Anonymous role được cấp read trên group private.
- Group membership thay đổi làm lộ member.
- Content selector không còn phù hợp.
- Publisher có delete privilege.
- User có quyền trực tiếp trên member ngoài nhu cầu.
- External group mapping không đồng bộ với trách nhiệm.

Nexus không tự đồng bộ mọi thay đổi user/group từ IdP trong mọi mô hình; kiểm tra provisioning/deprovisioning theo cơ chế identity được cấu hình. Xem [Authentication](https://help.sonatype.com/en/authentication.html).

### 14.3. Khi quyền bị cấp quá rộng

1. Xác định privilege nguồn và toàn bộ user bị ảnh hưởng.
2. Gỡ wildcard/admin privilege ở role nguồn.
3. Kiểm tra inherited/nested roles và external role mappings.
4. Kiểm tra default anonymous role.
5. Test lại group URL và member URL.
6. Xác nhận publisher/consumer vẫn làm đúng nhiệm vụ.
7. Ghi audit/change evidence.
8. Theo dõi các request bị từ chối sau khi thu hẹp.

Không thêm một role “deny” giả định để che quyền rộng; mô hình là grant-based.

## 15. Bài thực hành: chứng minh quyền group và member khác nhau

### 15.1. Bối cảnh lab

Tạo ba repository cùng format Maven2:

~~~text
maven-hosted-lab (hosted)
maven-proxy-lab (proxy)
maven-group-lab (group)
  - maven-hosted-lab
  - maven-proxy-lab
~~~

Chuẩn bị artifact thử:

~~~text
com.acme.training:demo-lib:1.0.0
~~~

Tạo ba identity:
- consumer-lab: đọc qua group.
- publisher-lab: upload vào hosted.
- operator-lab: quản trị repository/role theo lab.

### 15.2. Phần A — Cấp role

Consumer:
- Read trên maven-group-lab.
- Browse trên group nếu cần.
- Không cấp trực tiếp read/add/delete trên member.

Publisher:
- Add trên maven-hosted-lab.
- Read/browse nếu quy trình upload cần.
- Không cấp delete hoặc repository administration.

Operator:
- Quyền quản trị cần thiết cho lab.
- Không dùng identity này để chạy test consumer.

Trước khi test, xác nhận consumer không nhận role từ external group hoặc default role làm thay đổi kết quả.

### 15.3. Phần B — Kiểm tra đường group và direct member

Với consumer-lab:
1. GET artifact qua maven-group-lab.
2. GET cùng artifact qua maven-hosted-lab trực tiếp.
3. Browse group.
4. Browse hosted trực tiếp.
5. Thử upload vào hosted.
6. Ghi status và nội dung response.

Kết quả dự kiến: request qua group được cho phép theo group read; direct member không được cấp quyền từ group; upload bị từ chối.

### 15.4. Phần C — Kiểm tra additive privilege

Tạo role lab rộng có privilege wildcard trên hosted. Gán thêm role read-only cho cùng user. Kiểm tra user có upload/delete được không.

Sau đó gỡ wildcard từ role nguồn, lặp lại. Quan sát rằng role read-only không thể phủ định quyền wildcard; phải thu hồi privilege ở nơi đã cấp.

Chỉ làm trong repository/user lab.

### 15.5. Phần D — Kiểm tra Content Selector

Nếu format/version hỗ trợ:
1. Tạo selector nhắm namespace com/acme/training.
2. Tạo custom privilege cho selector và action add/read phù hợp.
3. Gán role cho publisher-lab.
4. Upload vào namespace match.
5. Thử namespace khác.
6. Kiểm tra direct repository-wide privilege hoặc wildcard có làm vượt selector không.

Ghi expression đã dùng và các sample path match/non-match; không đưa selector vào production khi chưa review.

### 15.6. Phần E — Kiểm tra anonymous và group order

1. Dùng client sạch không credential để GET group URL.
2. GET direct hosted URL.
3. Đối chiếu anonymous role.
4. Đổi thứ tự member trong lab nếu có hai artifact trùng path.
5. Gửi lại request group và so checksum/version.
6. Khôi phục member order sau test.

Không đưa artifact private vào group public trong môi trường production để thử.

### 15.7. Phiếu bằng chứng

~~~text
Nexus version/edition:
Repository format:
Group name and members/order:
User/service account:
Realm/external group:
Direct roles:
Inherited roles:
Default/anonymous role:
Group privilege:
Member privilege:
Content selector/custom privilege:
Group GET status:
Direct member GET status:
Group browse result:
Member browse result:
Search result:
Upload positive/negative:
Delete positive/negative:
Anonymous test:
Artifact path/version/hash:
Nexus log/audit reference:
Root cause:
Corrective change:
Reviewer/owner:
~~~

### 15.8. Checklist nghiệm thu

| Hạng mục | Bằng chứng đạt |
| --- | --- |
| Group/member được phân biệt | URL và repository name ghi rõ |
| Group read được kiểm tra | Consumer đọc qua group |
| Direct member được kiểm tra | Không suy quyền từ group |
| Additive role được chứng minh | Wildcard từ role khác không bị role hẹp phủ định |
| Browse/read tách biệt | Metadata view và artifact download test |
| Member order được kiểm tra | Collision/path và checksum |
| Content Selector được test | Match/non-match và privilege thực |
| Anonymous được test | Client sạch, group và member |
| Publisher least privilege | Upload đúng hosted, không delete/admin |
| Audit evidence đầy đủ | Identity, request, action, status và thời điểm |
| Version behavior được ghi | Search/permission cache theo Nexus version |

## 16. Câu hỏi tự đánh giá

1. Authentication khác authorization như thế nào trong Nexus?
2. Vì sao read privilege trên group có thể cho phép đọc nội dung hosted member qua group URL?
3. Vì sao cùng request tới hosted URL trực tiếp có thể bị từ chối?
4. User có hai role read-only và wildcard thì quyền hiệu lực ra sao?
5. Browse và read khác nhau thế nào?
6. Vì sao search behavior cần đối chiếu Nexus version?
7. Member order có thể ảnh hưởng kết quả group khi path trùng ra sao?
8. Content Selector giải quyết bài toán gì và được gắn vào role theo chuỗi nào?
9. Vì sao Content Selector không thu hồi privilege wildcard đã được cấp?
10. Anonymous read trên group có thể làm lộ hosted member như thế nào?
11. Vì sao publisher chỉ cần add trên hosted và thường không cần delete?
12. Khi role thay đổi nhưng kết quả request chưa khác, cần kiểm tra những thành phần nào?
13. Một client package manager có thể gửi những request nào ngoài GET file cuối cùng?
14. Cách kiểm tra quyền hiệu lực của user được gán qua external group?
15. Cần lưu bằng chứng gì để audit một thay đổi quyền trên repository group?

**Tiêu chí hoàn thành:** người học giải thích và kiểm chứng được khác biệt giữa quyền trên group và quyền truy cập trực tiếp member, hiểu quyền cộng dồn qua nhiều role, tách browse/read/add/delete, áp dụng content selector khi phù hợp, kiểm thử anonymous/member order và chứng minh least privilege bằng positive/negative tests trên endpoint thật.
