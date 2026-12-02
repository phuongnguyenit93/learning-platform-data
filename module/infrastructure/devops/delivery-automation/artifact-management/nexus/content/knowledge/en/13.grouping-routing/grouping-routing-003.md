# Phân biệt quyền truy cập qua group và truy cập trực tiếp thành viên trong Nexus Repository

## 1. Bối cảnh: cùng một artifact, hai URL, hai kết quả

Trong hệ thống **Sonatype Nexus Repository**, các **group repository** thường là điểm truy cập duy nhất để Maven, Gradle, npm hoặc Docker tải dependency từ nhiều **hosted** và **proxy repository**. Nhờ group, developer không phải cấu hình từng kho riêng lẻ; quản trị viên có thể thay đổi danh sách thành viên, thứ tự tra cứu và upstream mà không sửa hàng loạt pipeline.

Tuy nhiên, group còn tạo ra một quy tắc **phân quyền rất quan trọng**:

> **Quyền được cấp trên group cho phép truy cập nội dung của các member thông qua endpoint của group, kể cả member lồng nhau; nhưng không tự cấp quyền dùng endpoint trực tiếp của member.**

Ví dụ, user `dev-a` chỉ được cấp quyền `read` trên `maven-team-a`. Group này chứa `team-a-releases` và `maven-central`. User có thể tải JAR đang nằm trong `team-a-releases` qua:

```text
GET https://nexus.example.com/repository/maven-team-a/com/acme/team-a/sdk/1.2.0/sdk-1.2.0.jar
```

Nhưng khi dùng URL trực tiếp:

```text
GET https://nexus.example.com/repository/team-a-releases/com/acme/team-a/sdk/1.2.0/sdk-1.2.0.jar
```

user này **không đương nhiên được phép đọc**. Nếu không có privilege khác cấp quyền trực tiếp, thao tác sẽ bị từ chối. Trái lại, nếu một user đã có quyền đọc member nhưng không có quyền đọc group, không thể suy ra họ được phép dùng URL group.

**Vì sao phải hiểu điều này?** Việc vô tình đặt một repository bí mật vào group mà nhiều người được đọc có thể khiến artifact bí mật xuất hiện qua group **mặc dù người dùng không thể tải trực tiếp từ repository đó**. Đây là hệ quả thiết kế của quyền group, không phải cơ chế “member luôn ưu tiên chặn” như nhiều người tưởng.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả cách group repository tìm kiếm component và cách quyền group có hiệu lực với các **member trực tiếp và gián tiếp**.
2. Phân biệt `read`, `browse`, `add`, `edit`, `delete` và quyền quản trị repository.
3. Dự đoán kết quả khi user gọi **URL group** hoặc **URL member** với những role khác nhau.
4. Thiết kế group riêng theo nhóm người dùng để tránh lộ repository nội bộ.
5. Kiểm thử quyền qua API/client Maven, npm và Docker, phân biệt lỗi quyền với lỗi group order, URL hoặc cache.
6. Nhận diện các vấn đề bảo mật từng được Sonatype công bố đối với quyền group/member và áp dụng bản vá thích hợp.

> **Phạm vi:** Tài liệu áp dụng cho Sonatype Nexus Repository 3 trong chuỗi artifact/CI-CD. Tên kho, URL và người dùng đều là ví dụ. Những tính năng đặc thù format, edition hoặc Nexus Cloud có thể khác nhau; đối chiếu tài liệu và bản đang triển khai trước khi thay đổi quyền production.

## 2. Group repository thực sự hoạt động thế nào?

Một **group repository** tập hợp các repository **cùng format tương thích** thành một endpoint để tải nội dung. Thành viên có thể là hosted, proxy hoặc một group khác khi format và cấu hình cho phép. Ví dụ Maven:

```mermaid
flowchart TD
    C["Maven / Gradle / CI"] -->|"GET /repository/maven-team-a/..."| G["maven-team-a<br/>group"]
    G -->|"1. tìm trước"| H["team-a-releases<br/>hosted"]
    G -->|"2. tìm tiếp"| P["maven-central<br/>proxy"]
    P --> UP["Maven Central upstream"]
    CI["Publisher CI"] -->|"PUT /repository/team-a-releases/..."| H
```

**Thứ tự member** có ý nghĩa: khi các thành viên chứa cùng một tọa độ/path, thành viên được ưu tiên có thể quyết định phiên bản mà group trả về. Phân quyền và thứ tự tra cứu là **hai chiều độc lập**. User có thể được đọc group nhưng vẫn nhận artifact không mong đợi nếu group member order hoặc cache không đúng.

### 2.1. Ba lớp URL

| Loại | Ví dụ NXRM3 | Mục đích |
|---|---|---|
| Group endpoint | `/repository/maven-team-a/` | Download dependency từ nhiều member |
| Hosted member endpoint | `/repository/team-a-releases/` | Download trực tiếp khi được cấp quyền, thường cũng là đích publish |
| Proxy member endpoint | `/repository/maven-central/` | Download trực tiếp qua proxy nếu được cấp quyền |

Tên endpoint nằm sau `/repository/` do cấu hình Nexus quyết định. Nếu triển khai có reverse proxy hoặc context path, đường dẫn public phải được điều chỉnh đúng. Docker có cơ chế registry routing riêng, không thể áp dụng nguyên vẹn cách ghép URL Maven cho Docker image.

### 2.2. Group không phải bản sao của member

Group không tự nhân bản mọi artifact về một blob store riêng rồi cấp quyền lên bản sao đó. Đường tải qua group thực chất truy xuất dữ liệu của các member theo thứ tự/định tuyến hiện hữu. Vì vậy:

- Sửa **membership/order** của group có thể thay đổi ngay tập nội dung mà user được đọc qua URL group.
- Xóa một member khỏi group **không tự xóa artifact** đang nằm trong hosted/proxy member đó.
- Cấp quyền đọc member **không tự cấp quyền đọc group**.
- Cấp quyền đọc group làm cho nội dung của member có thể truy cập **qua group**, ngay cả khi user không được gọi trực tiếp URL member.

## 3. Quy tắc cốt lõi: quyền group có hiệu lực theo đường request

Theo tài liệu **Privileges** và **Repository Types** của Sonatype:

1. User được cấp `read`/`browse` trên group có thể thực hiện hành động tương ứng với **nội dung của các member** khi request **đi qua endpoint group**.
2. Quyền này áp dụng cho các member **trực tiếp và gián tiếp** (transitive members), nghĩa là member trong group lồng nhau cũng có thể được truy xuất qua group cha.
3. **Quyền group không tự cấp quyền gọi trực tiếp member endpoint.** Direct request phải được cấp privilege hợp lệ cho member đó, hoặc có một privilege rộng hơn khác thật sự cho phép.
4. Quyền kiểm soát theo **endpoint và privilege** được dùng trong request. Không thể chỉ nhìn tên repository đang giữ blob rồi kết luận user được/không được tải.

### 3.1. Ma trận ba tài khoản

Giả sử có:

```text
maven-team-a (group)
  - team-a-releases (hosted)
  - maven-central   (proxy)

Các URL cần thử:
  Group : /repository/maven-team-a/...
  Member: /repository/team-a-releases/...
```

Và ba user lab:

| User / role | Quyền `read` trên group | Quyền `read` trên member | GET qua group | GET trực tiếp member |
|---|---:|---:|---|---|
| `group-reader` | Có | Không | **Được phép** nếu artifact tồn tại | **Không được phép**, nếu không có quyền khác |
| `member-reader` | Không | Có | **Không mặc nhiên được phép** | **Được phép** nếu artifact tồn tại |
| `both-reader` | Có | Có | **Được phép** | **Được phép** |
| `no-reader` | Không | Không | **Không được phép** | **Không được phép** |

Các kết quả trên giả định đã **xác thực thành công**, đúng version/URL, artifact có thật, không có privilege bổ sung, không có content selector hạn chế đường dẫn, anonymous role không vô tình cấp quyền và không có tình trạng lỗi mạng. Một số endpoint có thể trả HTTP **401, 403 hoặc 404** khi từ chối; không dùng duy nhất mã HTTP để suy ra chắc chắn nguyên nhân nếu chưa xem log/quyền.

### 3.2. Group lồng nhau

```mermaid
flowchart TD
    GA["team-a-public<br/>group cha"] --> GH["team-a-internal<br/>group con"]
    GA --> MC["maven-central<br/>proxy"]
    GH --> HR["team-a-releases<br/>hosted"]
    GH --> HS["team-a-snapshots<br/>hosted"]
```

Nếu user có quyền đọc `team-a-public`, theo cơ chế quyền group họ có thể đọc nội dung từ `team-a-releases` và `team-a-snapshots` **qua URL của `team-a-public`**, dù không có quyền trực tiếp vào hai hosted member. Không nên coi group con hay quyền trực tiếp trên member là một lớp “chặn cuối” đối với user đã được quyền đọc group cha.

### 3.3. Privilege của Nexus là quyền cho phép, không phải lệnh từ chối

Nexus sử dụng mô hình **role-based access control (RBAC)**. Privilege gắn vào role, role gắn cho user/group. Một user có nhiều role sẽ nhận **hợp quyền được cấp**.

Ví dụ:

```text
Role A:
  nx-repository-view-maven2-maven-team-a-read

Role B:
  nx-repository-view-maven2-*-read

User có cả hai role:
  Role A không thể "thu hồi" quyền wildcard đã được Role B cấp.
```

Vì vậy, nếu user tải trực tiếp một member “dù chỉ được cấp group read trong role vừa xem”, hãy kiểm tra **toàn bộ role, wildcard privilege và anonymous access** của tài khoản đó. Một privilege hẹp không giới hạn được privilege rộng hơn đã cấp ở role khác.

Nguồn: [Privileges](https://help.sonatype.com/en/privileges.html), [Repository Types](https://help.sonatype.com/en/repository-types.html), [Access Control](https://help.sonatype.com/en/access-control.html).

## 4. Hiểu đúng từng action và các loại privilege

Quyền đọc artifact, duyệt cây thư mục và quản trị cấu hình repository là các khả năng khác nhau.

| Action / privilege | Ý nghĩa thường gặp | Cần lưu ý khi dùng group |
|---|---|---|
| `read` trong `nx-repository-view` | Tải nội dung artifact qua URL repository | Group read cho phép tải nội dung member **thông qua group** |
| `browse` trong `nx-repository-view` | Xem nội dung qua Browse/tree phù hợp quyền | Không đồng nghĩa tải được JAR; Browse có thể cần quyền xem thư mục trung gian |
| `add` trong `nx-repository-view` | Thêm artifact mới vào repository có cơ chế ghi phù hợp | Nên cấp trực tiếp cho hosted publish; không mặc định mọi group nhận publish |
| `edit` trong `nx-repository-view` | Chỉnh nội dung đã có khi format/policy cho phép | Không vượt qua deployment policy hoặc biến group thành hosted |
| `delete` trong `nx-repository-view` | Xóa nội dung nếu được phép | Hạn chế cho operator; không cấp rộng trên group |
| `nx-repository-admin-...` | Xem/sửa/tạo/xóa **cấu hình repository** tùy action | Đặc biệt nhạy cảm với **thêm/sửa group membership** |
| `nx-search-read` | Cho phép sử dụng chức năng search theo cơ chế bản đang chạy | Không đồng nghĩa có quyền download toàn bộ artifact |

Ví dụ tên privilege (tùy repository/format):

```text
nx-repository-view-maven2-maven-team-a-read
nx-repository-view-maven2-maven-team-a-browse
nx-repository-view-maven2-team-a-releases-add
nx-repository-view-maven2-team-a-releases-read
nx-repository-admin-maven2-maven-team-a-edit
```

**Khác biệt quan trọng:** `nx-repository-view-...-edit` cho phép sửa **nội dung** theo format/quyền; `nx-repository-admin-...-edit` liên quan sửa **cấu hình repository**, bao gồm khả năng thay membership của group. Không cấp nhầm quyền quản trị group cho người chỉ cần đọc dependency.

Trong các bản Nexus có thay đổi quy định search/browse, quyền `nx-search-read` và `browse` có thể cần để tìm kiếm trong UI; xem hành vi theo release đang chạy. Sonatype ghi nhận từ **3.76.0** search/browse không bắt buộc cấp `read` download như một số bản 3.57–3.75, nên không cấp thêm download chỉ vì user cần tra cứu metadata.

Nguồn: [Privileges](https://help.sonatype.com/en/privileges.html), [Creating Repositories](https://help.sonatype.com/en/creating-repositories.html).

## 5. Trường hợp nguy hiểm: private member trong public group

Giả sử nhóm Security có `security-private` (hosted) chứa package nội bộ, chỉ cấp direct read cho nhóm Security. Quản trị viên đưa kho này vào group `maven-public` vốn được tất cả developer đọc.

```mermaid
flowchart LR
    ALL["All developers<br/>read maven-public"] --> PUB["maven-public<br/>group"]
    PUB --> CENTRAL["maven-central<br/>proxy"]
    PUB --> SEC["security-private<br/>hosted / restricted"]
    SOC["Security team only"] -->|"direct read"| SEC
```

**Kết quả:** Developer không có direct read của `security-private` vẫn có thể tải các artifact của kho đó **thông qua group**. Vì vậy một repo được gắn nhãn “private” hoặc có role direct hạn chế **không còn thực sự riêng tư** đối với các tài khoản đã được quyền đọc group chứa nó.

Đây là **quy tắc cấp quyền được thiết kế** trên group; không nên dựa vào một permission “deny” trên member để kỳ vọng ghi đè quyền group. Cũng không nên cho rằng đổi thứ tự member sẽ bảo đảm bảo mật: nếu một artifact không có ở member trước, group có thể tìm sang member sau.

### 5.1. Thiết kế nhóm theo phạm vi nhìn thấy

Một phương án Sonatype khuyến nghị là tạo **group theo team** để giới hạn member mà từng nhóm được thấy:

```text
common-dependencies (group)
  ├── maven-central (proxy)
  └── approved-public-libs (hosted)

maven-team-a (group)
  ├── team-a-private (hosted)
  └── common-dependencies (group)

maven-team-b (group)
  ├── team-b-private (hosted)
  └── common-dependencies (group)
```

| Tài khoản | Group URL được cấp `read` | Có thể thấy private member nào qua group? |
|---|---|---|
| Developer Team A | `maven-team-a` | `team-a-private`, không mặc định thấy `team-b-private` |
| Developer Team B | `maven-team-b` | `team-b-private`, không mặc định thấy `team-a-private` |
| CI shared chỉ cần OSS | `common-dependencies` | Chỉ những kho nằm trong `common-dependencies` |
| Admin/operator | Theo quyền thực tế | Có thể có quyền rộng; phải kiểm thử bằng tài khoản thường |

**Nguyên tắc:** Nếu hai nhóm có yêu cầu bí mật khác nhau, không nên cho cả hai cùng đọc một group chứa toàn bộ kho private. Group là **ranh giới cấp quyền đọc** theo đường truy cập; cách phân vùng group phải phản ánh đúng phân loại dữ liệu.

### 5.2. Đánh đổi số lượng group và hiệu năng

Không tạo hàng nghìn group/member một cách máy móc. Số lượng lớn có thể làm phức tạp quản trị và tăng chi phí vận hành. Nếu nhu cầu phân chia theo namespace/path lớn, cân nhắc **content selector**, kiến trúc repository partitioning hoặc thiết kế lại package namespace, sau khi phân tích quyền đọc thực tế.

### 5.3. Content selector không phải một quyền từ chối

Content selector cho phép cấp quyền đối với **một tập path/namespace** trong repository. Chuỗi áp dụng là:

```text
Content selector → Repository content-selector privilege → Role → User/group
```

Ví dụ điều kiện minh họa muốn giới hạn một namespace Maven:

```text
format == "maven2" and path =^ "/com/acme/team-a/"
```

Điều kiện trên là **ví dụ để hiểu cơ chế**, không bảo đảm đã bao quát metadata, thư mục cha, tên file và cách format được Nexus đánh giá. Trước khi dùng trong production:

1. Dùng giao diện **Preview** selector với đúng repository.
2. Thử `read` và `browse` bằng tài khoản chỉ có privilege selector, bao gồm thư mục trung gian.
3. Kiểm tra cả URL group và URL member.
4. Loại bỏ các wildcard/unrestricted privilege khác có thể cấp quyền rộng hơn.

**Quan trọng:** Content selector **không thu hồi quyền** mà role khác đã cấp. Nếu user có `read` toàn bộ group thì một selector chỉ đọc Team A trên member không thể hạn chế quyền group này. Sonatype khuyến nghị dùng **separate private hosted repositories** nếu mục tiêu là hạn chế đọc dữ liệu bí mật.

Với Docker, selector có thêm phức tạp vì CLI và REST API có cách ánh xạ path khác nhau, bao gồm request `/v2/`. Không sao chép nguyên biểu thức selector Maven vào Docker registry.

Nguồn: [How can I create private repositories in Nexus Repository?](https://support.sonatype.com/hc/en-us/articles/221279107-How-can-I-create-private-repositories-in-Nexus-Repository), [Content Selectors](https://help.sonatype.com/en/content-selectors.html), [Content Selectors and Docker](https://help.sonatype.com/en/content-selectors-and-docker.html).

## 6. Bài thực hành: cùng một JAR, gọi hai endpoint

Mục tiêu lab là chứng minh **đường request quyết định quyền được kế thừa**, không phải chỉ kiểm tra “user có role nào”. Thử trên Nexus **staging**, dùng artifact **không nhạy cảm**, không đổi quyền production.

### 6.1. Chuẩn bị repository và artifact

Tạo hoặc sử dụng ba repository Maven2 trên staging:

| Tên | Type | Nội dung |
|---|---|---|
| `team-a-releases` | Hosted | JAR/POM thử nghiệm `com.acme.team-a:hello-lib:1.0.0` |
| `maven-central` | Proxy | Các dependency công cộng |
| `maven-team-a` | Group | Member theo thứ tự: `team-a-releases`, `maven-central` |

Artifact thử nghiệm phải được publish bằng tài khoản CI riêng có quyền ghi hosted. **Không dùng user admin để kiểm tra quyền đọc**. Xác minh trước rằng JAR và POM thực sự tồn tại khi truy cập bằng một principal có quyền đọc hợp lệ.

Đường dẫn Maven đến JAR:

```text
com/acme/team-a/hello-lib/1.0.0/hello-lib-1.0.0.jar
```

Hai URL cần thử:

```text
https://nexus.example.com/repository/maven-team-a/com/acme/team-a/hello-lib/1.0.0/hello-lib-1.0.0.jar
https://nexus.example.com/repository/team-a-releases/com/acme/team-a/hello-lib/1.0.0/hello-lib-1.0.0.jar
```

### 6.2. Tạo role và tài khoản lab

Trong **Security → Privileges / Roles / Users** hoặc khu vực tương ứng trên Nexus One UI, tạo:

**Role `lab-group-reader`**

```text
nx-repository-view-maven2-maven-team-a-read
nx-repository-view-maven2-maven-team-a-browse
```

**Role `lab-member-reader`**

```text
nx-repository-view-maven2-team-a-releases-read
nx-repository-view-maven2-team-a-releases-browse
```

Tạo user `group-only` và `member-only`, mỗi người chỉ có role tương ứng. Nếu chỉ thử HTTP GET, `read` là privilege quan trọng nhất. Với Browse hoặc Search UI có thể cần thêm `browse` và `nx-search-read`.

Kiểm tra **Anonymous Access** và role của anonymous user. Nếu anonymous được đọc mọi repository, kết quả lab **không thể hiện** sự khác nhau của group/member: cả hai URL có thể thành công dù tài khoản không được cấp trực tiếp. Loại bỏ các privilege wildcard, role admin, role read từ group khác hoặc anonymous read không mong muốn trên môi trường kiểm thử.

### 6.3. Thử bằng HTTP GET

Trên máy lab có `curl`, trong phiên Bash:

```bash
export NEXUS_BASE="https://nexus.example.com"
export JAR_PATH="com/acme/team-a/hello-lib/1.0.0/hello-lib-1.0.0.jar"

GROUP_URL="$NEXUS_BASE/repository/maven-team-a/$JAR_PATH"
MEMBER_URL="$NEXUS_BASE/repository/team-a-releases/$JAR_PATH"

# Đăng nhập với user lab, không dùng admin.
export NEXUS_USER="group-only"
read -r -s -p "Nexus password/token: " NEXUS_PASSWORD
printf '\n'

curl --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --output /tmp/group-download.bin \
  --write-out 'group_http=%{http_code}\n' \
  "$GROUP_URL"

curl --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --output /tmp/member-download.bin \
  --write-out 'member_http=%{http_code}\n' \
  "$MEMBER_URL"
```

**Điều cần quan sát:**

| Principal | Group GET | Direct member GET |
|---|---|---|
| `group-only` (chỉ group read) | Dự kiến 200 | Dự kiến bị từ chối, có thể 401/403/404 theo auth/gateway |
| `member-only` (chỉ member read) | Dự kiến bị từ chối nếu không có quyền khác | Dự kiến 200 |

Để thử `member-only`, thay `NEXUS_USER` và nhập lại secret của tài khoản đó, sau đó chạy lại cả hai lệnh. Không so checksum nội dung phản hồi lỗi; đó có thể là một trang HTML. Trong lab, dọn những file download thử nghiệm sau khi hoàn tất.

Lệnh `curl` ở trên cố ý **không thêm `--fail`** để còn quan sát mã 401/403/404 trong output. Khi test thực tế, mã 200 cần kèm **checksum đúng**. Mã 404 có thể do asset không tồn tại hoặc cách che giấu quyền, nên cần đối chiếu với principal có quyền trước khi kết luận.

### 6.4. Kiểm chứng checksum và sự hiện diện

Với account được phép đọc qua group:

```bash
sha256sum /path/to/original/hello-lib-1.0.0.jar \
          /tmp/group-download.bin
```

Hai giá trị SHA-256 phải giống nhau, với điều kiện cả hai tệp là cùng bản build. Nếu group GET trả 200 nhưng checksum khác direct member, kiểm tra **trùng tọa độ trong member khác**, thứ tự group và cache. Đây không mặc nhiên là lỗi permission.

### 6.5. Thử Browse và Search riêng

Thử đăng nhập giao diện Nexus bằng `group-only`:

1. Duyệt cây `maven-team-a` nếu user có quyền `browse`.
2. Thử duyệt `team-a-releases` trực tiếp; đừng mặc định nó hiển thị chỉ vì có quyền trên group.
3. Với chức năng Search, kiểm tra `nx-search-read` và hành vi phiên bản đang chạy.
4. Nếu dùng content selector, kiểm tra cả **thư mục cha** của namespace. Selector chỉ khớp file nhưng không khớp thư mục trung gian có thể làm Browse hiển thị rỗng dù GET theo path chính xác vẫn thành công.

**Không coi “không thấy Browse” là bằng chứng không tải được file**, hoặc “search thấy metadata” là bằng chứng chắc chắn có thể download. `read`, `browse` và `search` là những phép kiểm tra khác nhau.

## 7. Mô hình CI: đọc qua group, publish trực tiếp hosted

Với CI của Team A:

- **Download dependencies** qua `maven-team-a` bằng quyền `read` trên group.
- **Publish release** vào `team-a-releases` bằng quyền `add` trên hosted và các quyền bổ sung thực sự cần cho Maven metadata, tùy deployment policy.
- **Không cấp** `repository-admin-edit` cho pipeline chỉ cần deploy; pipeline không cần sửa member/group.

```mermaid
flowchart LR
    CI["Team A CI"] -->|"GET dependencies / group read"| G["maven-team-a group"]
    G --> PUB["maven-central proxy"]
    G --> H["team-a-releases hosted"]
    CI -->|"mvn deploy / hosted add"| H
```

### 7.1. Cấu hình Maven client

Ví dụ `settings.xml` có mirror để đọc dependency qua group. Đây là fragment đặt trong `<settings>`:

```xml
<mirrors>
  <mirror>
    <id>team-a-mirror</id>
    <mirrorOf>*</mirrorOf>
    <url>https://nexus.example.com/repository/maven-team-a/</url>
  </mirror>
</mirrors>
```

Khi group yêu cầu authentication, credential **đọc** nằm trong phần `servers` với `server.id = team-a-mirror`. Trong project/parent POM, URL **publish** phải trỏ hosted:

```xml
<distributionManagement>
  <repository>
    <id>team-a-publish</id>
    <url>https://nexus.example.com/repository/team-a-releases/</url>
  </repository>
</distributionManagement>
```

Trong `settings.xml`, thêm `server` có ID `team-a-publish` và credential **ghi** phù hợp. Maven lấy credential theo **ID của endpoint** mà client kết nối; không dựa vào tên member đang giữ blob. Nếu project dùng snapshot, khai báo thêm `snapshotRepository` trỏ hosted snapshot và role publish tương ứng.

**Kết luận:** Cùng một JAR có thể được **đọc** bằng credential chỉ có group read nhưng phải **publish** bằng credential có quyền ghi hosted. Đây là mô hình ủy quyền theo đường request.

### 7.2. Gradle, npm và Docker

Trong Gradle, `repositories { ... }` dùng để **resolve**, còn `publishing.repositories { ... }` dùng để **publish**. Group endpoint nên phục vụ phía đọc; Maven hosted trực tiếp làm đích ghi, kèm credential riêng.

Với npm, client có thể cài package qua `npm-group` rồi publish trực tiếp vào `npm-hosted`. Một số cấu hình npm group có **Writable Repository** cho phép chuyển request ghi đến một hosted target, nhưng phải cấu hình/kiểm thử cụ thể và phụ thuộc format. **Không suy ra quyền read group tự cho phép publish.** Docker cũng có writable group trong format được hỗ trợ; endpoint phụ thuộc registry routing, không giống Maven URL.

Docker còn yêu cầu hiểu đường `/v2/`, Docker Bearer Token Realm và cách content selector được đánh giá khác nhau giữa CLI và REST API. Không dùng nguyên biểu thức selector Maven hoặc cấu trúc URL Maven cho Docker.

Nguồn: [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html), [Content Selectors and Docker](https://help.sonatype.com/en/content-selectors-and-docker.html).

## 8. Phân biệt group membership, routing rule và security privilege

| Cơ chế | Áp dụng ở đâu | Trả lời câu hỏi | Không có tác dụng gì |
|---|---|---|---|
| **Group membership/order** | Group repository | “Những member nào được tra cứu và theo thứ tự nào?” | Không tự cấp quyền trực tiếp vào member |
| **Routing rule** | Rule dùng chung được gắn vào **proxy repository** | “Path/namespace nào được phép truy vấn upstream?” | Không thay thế privilege hay role của user |
| **RBAC + content selector** | Security, repository và namespace | “Ai được đọc/ghi nội dung theo endpoint/path nào?” | Không tự thay đổi group member order |

Ví dụ, routing rule chặn namespace `com/acme/private` không được proxy ra Maven Central. Điều này giúp kiểm soát **lưu lượng tới upstream** và giảm rủi ro dependency confusion, nhưng **không phải quyền từ chối** đối với một hosted member có cùng namespace. Nếu muốn ngăn user đọc package private, cần thiết kế membership và role đúng.

Tương tự, nếu `group-only` bị từ chối khi gọi trực tiếp member, đổi routing rule sẽ không tự tạo direct privilege.

### Trùng cùng một GAV ở hai member

Nếu `com.acme:utils:1.0.0` xuất hiện trong cả `team-a-releases` và `maven-central`:

- Group ưu tiên **thứ tự member**, có thể trả bản từ hosted trước.
- Privilege group quyết định user có thể tải **qua group**.
- Version policy, cache và metadata có thể ảnh hưởng bản client thấy.
- Direct member URL được kiểm tra quyền **riêng** và có thể trả bản khác.

Nếu checksum group khác checksum direct member, điều tra trùng GAV, order và cache; **không tự kết luận có lỗ hổng phân quyền**. Nên quản lý namespace/GAV để tránh xung đột với nguồn công cộng.

Nguồn: [Routing Rules](https://help.sonatype.com/en/routing-rules.html), [Repository Types](https://help.sonatype.com/en/repository-types.html).

## 9. Lưu ý bảo mật và bản vá: quyền group/member năm 2026

**Phân biệt hai loại hiện tượng:**

- **Hành vi có chủ đích:** người đã được quyền đọc group có thể tải nội dung member **qua group endpoint**. Vì thế đưa repository private vào group public là sai sót thiết kế nhóm/role dù phần mềm không có lỗ hổng.
- **Lỗ hổng phân quyền:** ở một số release cũ, user có thể thực hiện hành động mà mô hình permission **không cho phép**, chẳng hạn thêm member vào group khi không được quyền đọc member hoặc truy xuất metadata nội bộ qua API.

Sonatype đã công bố những advisory có liên quan trực tiếp:

| Advisory | Phạm vi ảnh hưởng được công bố | Bản đã sửa | Vấn đề bảo mật |
|---|---|---|---|
| **CVE-2026-113368**, 04/11/2026 | Nexus Repository 3 CE/Pro **3.0.0 đến trước 3.98.0** | **3.98.0** | User có quyền **add/edit group repository** có thể thêm member mà họ không có quyền read/browse, rồi đọc nội dung member qua group |
| **CVE-2026-77122**, 02/09/2026 | Nexus Repository 3 CE/Pro **3.38.0 đến trước 3.96.0** | **3.96.0** | User có quyền read/browse group nhưng không có direct member permission có thể lấy **metadata cấu hình member** qua API, gồm remote URL của proxy trong một số trường hợp |

**CVE-2026-113368 không đồng nghĩa “group read là lỗ hổng”.** Vấn đề nằm ở quyền **thay đổi membership** khi user đáng lẽ không được phép đưa member nhạy cảm vào group. Sonatype cho biết bản vá 3.98.0 kiểm tra **thành viên mới được thêm**, không tự sửa những group có member không phù hợp đã được tạo trước đó. Vì vậy:

1. **Nâng cấp** các instance CE/Pro bị ảnh hưởng lên bản đã sửa hoặc bản mới được hỗ trợ.
2. **Rà soát các group hiện hữu sau nâng cấp**, đặc biệt group public/team shared có member private; loại bỏ member không nên được các user group thấy.
3. Chỉ cấp `nx-repository-admin-<format>-<group>-add/edit` cho người quản trị thực sự đáng tin cậy; không cấp các quyền này cho anonymous hoặc CI chỉ cần read/publish.
4. Theo dõi thay đổi membership qua quy trình change control; kiểm tra người có quyền sửa group có được phép đọc các member mà họ thêm vào.

**CVE-2026-77122 khác với việc download artifact.** Lỗ hổng liên quan **metadata về cấu hình repository member**, không phải việc group read bình thường cho phép client đọc blob qua group. Khi điều tra user đọc được remote URL của proxy bằng API trên một bản cũ, không nên coi đó là hành vi direct member read được cho phép theo thiết kế.

**Phiên bản Cloud:** Nexus Repository Cloud có lịch phát hành/sửa lỗi khác self-hosted. Không tự áp dụng mã phiên bản CE/Pro ở bảng để kết luận Cloud đã vá hay chưa; xem security advisory và release notes tương ứng với deployment.

Nguồn:

- [Sonatype Security Advisory – CVE-2026-113368](https://support.sonatype.com/hc/en-us/articles/56599581299987-CVE-2026-113368-Nexus-Repository-3-Group-Repository-Member-Authorization-Bypass-2026-11-04).
- [Sonatype Security Advisory – CVE-2026-77122](https://support.sonatype.com/hc/en-us/articles/54637328224019-CVE-2026-77122-Nexus-Repository-3-Authorization-Bypass-Exposes-Member-Repository-Metadata-2026-09-02).

## 10. Quy trình kiểm toán trước khi mở group cho một nhóm mới

### 10.1. Kiểm kê cấu hình liên quan

Trước khi cấp read/browse trên group, cần ghi nhận:

| Đối tượng | Câu hỏi cần trả lời |
|---|---|
| Group định cấp | Tên, format, endpoint công khai, member hiện tại, thứ tự, có group lồng nhau không? |
| Member trực tiếp/gián tiếp | Kho nào là hosted private, proxy private, hosted release, snapshot, proxy public? |
| Người nhận quyền | User/team/CI nào sẽ đọc được group? Có anonymous không? |
| Quyền hiện có | Role, wildcard, `read`/`browse` và content selector nào đã cấp? |
| Quyền cấu hình group | Ai có `repository-admin-add/edit`? Có account CI hay người dùng không phù hợp không? |
| Luồng publish | Ai được ghi vào hosted; có group writable npm/Docker hoặc đường ghi khác không? |
| Client | Maven settings, Gradle repositories, npm registry, Docker registry đang dùng endpoint nào? |
| Phiên bản/vá lỗi | Nexus CE/Pro/Cloud, phiên bản và advisory có liên quan |

**Không chỉ nhìn membership cấp đầu:** group có thể chứa một group khác và quyền theo đường group có thể lan tới **transitive members**. Cần duyệt toàn bộ cây group trước khi cấp group read cho một nhóm mới.

### 10.2. Kiểm kê qua API chỉ đọc

REST API của Nexus Repository 3 cho phép liệt kê repository bằng:

```http
GET /service/rest/v1/repositories
```

Ví dụ từ Bash, dùng một service account **được phép xem cấu hình**:

```bash
NEXUS_BASE="https://nexus.example.com"

curl --fail --silent --show-error \
  --user "$NEXUS_AUDIT_USER:$NEXUS_AUDIT_TOKEN" \
  "$NEXUS_BASE/service/rest/v1/repositories"
```

Danh sách tổng quát có thể chỉ chứa name/format/type/url, **không nhất thiết có member list đầy đủ**. Khi cần kiểm tra cấu hình group Maven cụ thể, API chi tiết thường có endpoint theo format:

```http
GET /service/rest/v1/repositories/maven/group/maven-team-a
```

Lưu ý **tên format trong đường API** có thể là `maven`, trong khi privilege dùng `maven2`. Hãy mở OpenAPI/Swagger của phiên bản Nexus hiện có để xác nhận endpoint và field (như `group.memberNames`). Chỉ dùng tài khoản có quyền xem cấu hình; đừng vì tài khoản thường bị 403 mà cấp toàn quyền quản trị.

Không dùng response của API một bản bị ảnh hưởng bởi **CVE-2026-77122** làm bằng chứng quyền direct member đã hợp lệ. Metadata endpoint có cơ chế phân quyền và lịch sử vá lỗi riêng; thao tác **download artifact** phải được kiểm chứng qua đường content URL.

### 10.3. Thử nghiệm phân quyền có chủ đích

Trước và sau thay đổi membership/role, dùng ma trận kiểm thử:

| Kịch bản | Group A GET | Group B GET | Direct Team A member GET | Điều cần xác nhận |
|---|---|---|---|---|
| Developer Team A | Cho phép | Từ chối | Từ chối nếu không có direct privilege | Team A chỉ lấy được namespace/kho đã cấp |
| Developer Team B | Từ chối | Cho phép | Từ chối | Không có quyền qua group A |
| Team A publisher | Cho phép nếu cần resolve | Từ chối | Direct **upload** được phép vào hosted đích | Quyền publish khác với read |
| Anonymous | Theo chính sách công khai | Theo chính sách công khai | Không mặc định được phép | Không có wildcard public ngoài ý muốn |
| Audit account | Chỉ theo vai trò được cấp | Chỉ theo vai trò được cấp | Theo vai trò được cấp | Không sử dụng admin làm principal thử quyền |

Trong kiểm thử, nếu server trả 401/403/404, xác minh trạng thái xác thực, content selector, artifact tồn tại và logs. Không cố khẳng định mọi trường hợp từ chối phải trả đúng **403**, vì registry client và reverse proxy có thể xử lý response khác nhau.

### 10.4. Thay đổi và hoàn nguyên

1. Chụp lại member list/order, role privilege và URL client trước thay đổi.
2. Thực hiện ở staging nếu có thể; dùng một principal hạn chế quyền để thử cả group và direct member.
3. Thêm/xóa member theo phiếu change, **kiểm tra lại cây nested group** sau khi lưu.
4. Thử GET chính xác một artifact đã biết từ từng member; so checksum/digest với bản chuẩn.
5. Thử **negative assertions**: user Team A **không** đọc được private artifact Team B qua bất kỳ group nào họ đã được cấp.
6. Kiểm tra pipeline Maven/Gradle/npm/Docker còn giải quyết dependency đúng, không bị ảnh hưởng bởi thứ tự member hoặc cache.
7. Nếu kết quả không đạt, hoàn nguyên **membership/role** về trạng thái trước, không xóa artifact hay chỉnh blob store để “khôi phục quyền”.

Lưu ý: rút bớt quyền hoặc xóa member khỏi group không xóa bản copy mà client đã tải trước đó. Nếu artifact nhạy cảm đã bị truy cập trái ý định, đây còn là sự cố **quản lý dữ liệu và bảo mật**, cần đánh giá log, rotation của secret nằm trong artifact (nếu có), thông báo và quy trình ứng phó tương ứng.

## 11. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra trước | Phương án |
|---|---|---|
| User GET qua group được nhưng GET member bị 403 | Chỉ có group read, thiếu direct read | Đúng thiết kế; chỉ cấp direct read nếu công việc thật sự cần |
| User GET member được nhưng GET group bị từ chối | Chỉ có member read, thiếu group privilege | Cấp group read nếu mục đích sử dụng group được phê duyệt |
| Không có direct read nhưng vẫn thấy private artifact qua group | Private member nằm trong group được phép đọc | Rà soát membership/nested group; tách group theo team |
| Cấm direct member read trong một role nhưng user vẫn tải được | Role khác hoặc wildcard/anonymous đã cấp read | Kiểm kê tất cả role; privilege chỉ cho phép, không có “deny” |
| Read thành công nhưng UI Browse rỗng | Có `read` nhưng thiếu `browse` hoặc selector không khớp thư mục cha | Thử GET chính xác, kiểm tra Browse/selector |
| Search ra package nhưng download lỗi | Search privilege khác read; kết quả có thể được lọc khác | Kiểm tra `nx-search-read` và download privilege trên endpoint |
| Một artifact qua group khác byte direct member | GAV trùng giữa member, order, metadata/proxy cache | So member order, GET từng member và checksum |
| Sau thêm member, người dùng đọc được package ngoài dự kiến | Quyền group mở rộng theo membership | Hoàn nguyên member, đánh giá phạm vi dữ liệu đã lộ |
| User chỉ có quyền `add/edit` cấu hình group vẫn thêm được member nhạy cảm trên bản cũ | Có thể liên quan CVE-2026-113368 | Kiểm tra phiên bản; nâng cấp lên bản đã vá và rà soát group cũ |
| User không có direct member read vẫn lấy được metadata cấu hình member qua API trên bản cũ | Có thể liên quan CVE-2026-77122 | Kiểm tra phiên bản/advisory, cập nhật bản vá, đánh giá phạm vi lộ metadata |
| npm/Docker publish qua group bị từ chối | Thiếu writable member hoặc thiếu quyền ghi thích hợp | Kiểm tra tính năng và đích ghi, không dùng group read để publish |
| Nexus trả 401/404 khi pull Docker | Realm, token, path/port routing và privilege | Kiểm tra Docker registry endpoint/realm trước khi thay đổi membership |
| Artifact từ proxy không được tìm thấy qua group | Group order, routing rule, cache/blocked upstream hoặc URL sai | Kiểm tra từng member và upstream, không mặc định do privilege |

## 12. Ba tình huống phân tích

### 12.1. Tình huống A — Tài khoản CI resolve được nhưng deploy lỗi

**Hiện trạng:** CI có quyền `read` group `maven-team-a` và download dependency bình thường. `mvn deploy` trả 403 khi gửi vào `team-a-releases`.

**Phân tích:** Không có mâu thuẫn: group read không tự cấp direct hosted `add`. Cần kiểm tra ID credential deploy trong Maven settings, role `add`/`edit` phù hợp và hosted Version/Deployment Policy.

**Hướng giải quyết:** Chỉ cấp quyền publish cho service account được bảo vệ, không cấp quyền admin hoặc read all repositories để “chữa” 403.

### 12.2. Tình huống B — Team B thấy artifact nhạy cảm qua group chung

**Hiện trạng:** `team-a-private` chỉ cấp direct read cho Team A, nhưng cả Team A và B đều đọc group `all-dependencies` có chứa `team-a-private`.

**Phân tích:** Team B có thể tải artifact của Team A qua `all-dependencies` theo mô hình quyền group. Direct read bị từ chối trên `team-a-private` **không bảo vệ nội dung** khi group chung vẫn cấp quyền rộng.

**Hướng giải quyết:** Tách group Team A/Team B; nhóm shared chỉ chứa những kho mà hai bên được phép đọc. Kiểm thử bằng principal Team B và xem lịch sử truy cập để đánh giá lộ dữ liệu.

### 12.3. Tình huống C — Sau nâng cấp vẫn có member không mong muốn

**Hiện trạng:** Nexus self-hosted đã nâng từ bản chịu ảnh hưởng của CVE-2026-113368 lên 3.98.0+, nhưng một group có member private được thêm từ trước.

**Phân tích:** Theo Sonatype, bản vá kiểm tra **member mới được thêm**, không tự xóa member đã tồn tại. Nâng cấp đơn lẻ chưa bảo đảm group hiện tại đúng chính sách.

**Hướng giải quyết:** Audit toàn bộ member trực tiếp/gián tiếp, phân biệt nhóm người dùng được read group, gỡ member vượt phạm vi và giới hạn quyền admin-edit. Sau đó thử negative assertions và ghi lại change evidence.

## 13. Checklist bảo mật trước khi vận hành

### Mô hình group

- [ ] Group chứa đúng hosted/proxy/group member mà user được phép xem, kể cả các **nested members**.
- [ ] Thứ tự member hợp lý, không có GAV trùng dẫn đến dependency confusion hoặc trả bản không mong muốn.
- [ ] Repository private không nằm trong group đọc rộng, trừ khi đó là chủ đích đã được phê duyệt.
- [ ] Group cho từng team nếu chính sách đọc khác nhau; shared group chỉ chứa thành phần công khai nội bộ.
- [ ] Routing rule giới hạn upstream proxy khi cần, không được sử dụng thay cho RBAC.

### Quyền và principal

- [ ] `read` cho dependency group, `add` cho hosted publish, `admin-edit` chỉ cho operator phù hợp.
- [ ] Không có wildcard read/admin hoặc anonymous role cấp quyền trái ý định.
- [ ] Đã kiểm tra content selector không bị role rộng hơn làm mất ý nghĩa.
- [ ] Có test cho cả endpoint group và direct member với các tài khoản độc lập.
- [ ] Browse/Search và HTTP download được kiểm tra riêng.

### Phiên bản và vận hành

- [ ] Xác minh Nexus edition, version, bản vá/security advisory hiện hành.
- [ ] Đã rà soát group tồn tại trước khi vá CVE-2026-113368; không chỉ thử tạo group mới.
- [ ] Không dùng API metadata từ bản bị ảnh hưởng bởi CVE-2026-77122 để suy quyền member trực tiếp.
- [ ] CI Maven/Gradle/npm/Docker sử dụng endpoint/credential theo luồng đọc–ghi thực tế.
- [ ] Có log, thời điểm, principal, repository URL và kết quả checksum cho test được phép.
- [ ] Có kế hoạch hoàn nguyên group member/role và xử lý nếu từng lộ artifact nhạy cảm.

## 14. Câu hỏi tự kiểm tra

**Câu 1.** User chỉ có `read` trên group `maven-public`, group chứa `maven-releases`. User có thể download JAR qua `maven-public` không? Có quyền download trực tiếp từ `maven-releases` không?

**Gợi ý:** Có qua group nếu artifact tồn tại và không có rào cản khác; không mặc nhiên được qua URL trực tiếp của member.

**Câu 2.** User chỉ có quyền `read` trên `team-a-releases`. Liệu họ luôn dùng được `maven-team-a` đang chứa kho đó?

**Gợi ý:** Không. Quyền đọc member không tự cấp quyền gọi group.

**Câu 3.** Một hosted private được thêm vào group mà mọi developer có `read`. Đặt role direct của hosted thành “chỉ Security” có đủ bảo vệ không?

**Gợi ý:** Không; group read có thể đưa nội dung private tới người dùng qua URL group. Cần sửa membership/thiết kế nhóm.

**Câu 4.** Quyền `nx-repository-view-...-edit` và `nx-repository-admin-...-edit` có tương đương?

**Gợi ý:** Không. Một quyền liên quan nội dung artifact; quyền kia sửa cấu hình repository/group và có thể thay membership.

**Câu 5.** Sau khi lên 3.98.0, có thể bỏ qua kiểm toán group đã tồn tại trước khi cập nhật?

**Gợi ý:** Không. Bản vá CVE-2026-113368 kiểm tra member mới, không tự thay các group cũ.

**Câu 6.** Tại sao GET qua group trả khác checksum so với GET direct member chưa đủ chứng minh lỗi phân quyền?

**Gợi ý:** Có thể do trùng GAV, thứ tự member hoặc cache; phải tách **đúng content** và **đúng quyền** thành hai phép thử.

### Ghi nhớ cuối bài

**Group repository là một ranh giới ủy quyền theo endpoint.** Privilege trên group cho phép truy cập nội dung member **khi đi qua group**, kể cả member lồng nhau, nhưng không tự cấp direct permission cho member. Các role của Nexus có hiệu lực cộng dồn; một privilege hẹp không thể phủ định wildcard privilege hoặc quyền khác đã được cấp. Muốn bảo vệ repository private, phải thiết kế **membership và group riêng đúng đối tượng**, kiểm tra cả đường đọc và đường publish, giới hạn quyền sửa group và áp dụng đầy đủ các bản vá bảo mật.

### Tài liệu tham khảo Sonatype

1. [Privileges](https://help.sonatype.com/en/privileges.html) — quyền trên group, quyền trực tiếp member và sự kết hợp privilege.
2. [Repository Types](https://help.sonatype.com/en/repository-types.html) — group repository, transitive members và member order.
3. [Access Control](https://help.sonatype.com/en/access-control.html) — mô hình RBAC, nguyên tắc cấp quyền tối thiểu.
4. [Content Selectors](https://help.sonatype.com/en/content-selectors.html) — phân quyền namespace và giới hạn của selector.
5. [How can I create private repositories in Nexus Repository?](https://support.sonatype.com/hc/en-us/articles/221279107-How-can-I-create-private-repositories-in-Nexus-Repository) — thiết kế nhóm theo team để bảo vệ kho private.
6. [Routing Rules](https://help.sonatype.com/en/routing-rules.html) — quy tắc giới hạn request tới proxy upstream.
7. [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — writable group với npm/Docker, khác Maven.
8. [Content Selectors and Docker](https://help.sonatype.com/en/content-selectors-and-docker.html) — phân quyền đường `/v2/`.
9. [CVE-2026-113368 – Group Repository Member Authorization Bypass](https://support.sonatype.com/hc/en-us/articles/56599581299987-CVE-2026-113368-Nexus-Repository-3-Group-Repository-Member-Authorization-Bypass-2026-11-04).
10. [CVE-2026-77122 – Authorization Bypass Exposes Member Repository Metadata](https://support.sonatype.com/hc/en-us/articles/54637328224019-CVE-2026-77122-Nexus-Repository-3-Authorization-Bypass-Exposes-Member-Repository-Metadata-2026-09-02).
