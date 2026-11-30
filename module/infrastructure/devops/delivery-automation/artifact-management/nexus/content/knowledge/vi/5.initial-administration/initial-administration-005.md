# Thiết lập truy cập ẩn danh theo chính sách tổ chức

## 1. Vì sao phải quyết định quyền truy cập ẩn danh ngay khi quản trị Nexus?

**Sonatype Nexus Repository** quản lý và phân phối artifact cho các quy trình build và phát hành: thư viện Maven, package npm, Docker/OCI image và những định dạng được phiên bản đang triển khai hỗ trợ. Một Nexus có thể chứa đồng thời thư viện công khai, dependency được cache từ Internet, artifact phát triển nội bộ và bản phát hành production. Vì vậy, quyết định có cho **truy cập ẩn danh (anonymous access)** hay không ảnh hưởng trực tiếp đến việc ai có thể tải và khám phá các artifact đó.

Trong chương **Quản trị ban đầu**, bước thiết lập này nên thực hiện sau khi xác định phân loại dữ liệu và trước khi công bố endpoint cho lập trình viên hoặc pipeline CI/CD. Không có một lựa chọn mặc định phù hợp cho mọi tổ chức: kho artifact nội bộ thường cần xác thực, trong khi một kho phát hành SDK công khai có thể chủ động cho phép tải không cần đăng nhập.

Mục tiêu của bài học là:

1. Hiểu anonymous access hoạt động thế nào cùng với tài khoản, role và privilege của Nexus.
2. Quyết định khi nào được phép bật quyền đọc ẩn danh theo chính sách của tổ chức.
3. Thiết lập phạm vi tối thiểu cho **repository được phép công khai**, tránh vô tình mở repository nội bộ.
4. Kiểm thử quyền của client Maven, npm, Docker, các endpoint group/proxy và REST API có liên quan.
5. Ghi bằng chứng, giám sát và biết cách thu hồi quyền nếu phát hiện rò rỉ.

> **Nguyên tắc điều hành:** Chỉ cho phép anonymous access khi có mục đích và phạm vi được chấp thuận; người dùng không xác thực chỉ được những privilege thật sự cần cho nội dung được phép phân phối.

## 2. Anonymous access hoạt động thế nào trong Nexus Repository?

Khi một client gửi request đến Nexus mà **không có thông tin xác thực hợp lệ**, ứng dụng sẽ xử lý request dựa trên cơ chế anonymous access đã cấu hình:

- Nếu anonymous access **bị tắt**, yêu cầu đến tài nguyên được bảo vệ sẽ cần xác thực; client có thể nhận HTTP 401 Unauthorized hoặc phản hồi phù hợp với endpoint.
- Nếu anonymous access **được bật**, Nexus có thể xử lý request dưới danh tính người dùng ẩn danh đã được cấu hình, với **role và privilege** gắn với danh tính đó.
- Bật anonymous access không có nghĩa là mọi hành động mặc nhiên được cho phép. **Quyền thực tế của anonymous principal** quyết định repository hoặc API nào có thể đọc hay duyệt.
- Tài khoản đăng nhập bằng mật khẩu/token và tài khoản CI/CD tiếp tục sử dụng quyền riêng của chúng; quyền anonymous không thay thế cơ chế RBAC.

Trên nhiều cài đặt Nexus Repository 3, danh tính ẩn danh là người dùng <code>anonymous</code> và có thể được gán role như <code>nx-anonymous</code>. **Tên account, role mặc định và privilege sẵn có cần kiểm tra trực tiếp ở đúng phiên bản/instance**, bởi cấu hình đã thay đổi có thể khác cấu hình khởi tạo.

### Mô hình quyết định quyền

~~~mermaid
flowchart TD
    C["Client yêu cầu artifact / API"] --> A{"Có thông tin xác thực phù hợp?"}
    A -- "Có" --> U["Xác định user / token và role tương ứng"]
    A -- "Không" --> E{"Anonymous access được bật?"}
    E -- "Không" --> N["Yêu cầu xác thực / từ chối truy cập"]
    E -- "Có" --> G["Xử lý theo anonymous user và role"]
    U --> P{"Có privilege cho tài nguyên và hành động?"}
    G --> P
    P -- "Có" --> R["Phục vụ nội dung / thao tác được cho phép"]
    P -- "Không" --> D["Từ chối theo cơ chế authn/authz của endpoint"]
~~~

Đây là sơ đồ **nguyên tắc**. Mã HTTP cụ thể còn phụ thuộc loại request, giao thức registry, realm, reverse proxy và phiên bản. Đặc biệt, Docker Registry API có bước trao đổi Bearer token; một phản hồi HTTP 401 kèm <code>WWW-Authenticate</code> đôi khi chỉ là **bước challenge của giao thức**, không chứng minh rằng pull ẩn danh đã bị chặn.

### Ba ranh giới cần phân biệt

| Ranh giới | Ý nghĩa | Câu hỏi vận hành |
|---|---|---|
| **Xác thực (authentication)** | Client là user/token nào, hay chỉ là anonymous principal? | Request này có gửi credential không? |
| **Phân quyền (authorization)** | Principal có privilege trên repository/tác vụ không? | Anonymous có quyền đọc đúng repository được công bố không? |
| **Khả năng tiếp cận qua mạng** | Endpoint có thể truy cập từ Internet, VPN hoặc mạng nội bộ nào? | URL có đang mở ngoài phạm vi dự kiến, kể cả qua reverse proxy không? |

Một Nexus chỉ có thể truy cập từ intranet **vẫn cần phân quyền**; và một endpoint dùng HTTPS **không đồng nghĩa** với yêu cầu đăng nhập. Anonymous access là một chính sách ứng dụng riêng, không thể thay bằng kỳ vọng rằng URL “khó đoán”.

## 3. Xác định chính sách tổ chức trước khi bật

Trước khi sửa cấu hình, lập danh sách tất cả repository và phân loại artifact theo mục đích sử dụng. Quyết định nên được chủ sở hữu dữ liệu hoặc bộ phận quản trị bảo mật chấp thuận.

| Loại nội dung | Ví dụ | Đề xuất chính sách anonymous |
|---|---|---|
| Bản phát hành công khai được phê duyệt | SDK Maven, npm package để khách hàng tải tự do | Có thể cho phép quyền đọc ở repository công khai đã chỉ định |
| Thư viện nội bộ | Thư viện dùng trong hệ thống công ty | Không cho anonymous |
| Docker image triển khai nội bộ | Image backend hoặc công cụ vận hành | Không cho anonymous |
| Proxy tới registry bên ngoài | Maven Central, npm registry công khai | Cân nhắc chính sách chi phí, giấy phép, bảo mật và đối tượng sử dụng |
| Repository group trộn nội bộ với công khai | Group gồm hosted nội bộ và proxy Internet | Không duyệt anonymous cho group đó nếu chưa kiểm chứng mọi đường truy cập |
| Dữ liệu tạm, snapshot, thử nghiệm | Feature build, prerelease | Thông thường yêu cầu đăng nhập và giới hạn quyền |
| API quản trị, quản lý người dùng, cấu hình hệ thống | Role, secret, repository settings, task | Không cấp cho anonymous |

Ví dụ một tổ chức muốn phát hành thư viện Java công khai nhưng vẫn có registry Docker nội bộ. Có thể dùng <code>maven-sdk-public</code> để công bố SDK, <code>maven-internal</code> để lưu thư viện riêng và <code>docker-private</code> để chứa image production. Chỉ repository công khai mới được cân nhắc cấp quyền đọc cho anonymous.

**Bật anonymous access toàn instance là thay đổi có tác động rộng.** Nếu user/role ẩn danh đã có privilege dạng wildcard, việc bật chức năng có thể ngay lập tức làm lộ những repository khác. Vì vậy, **kiểm tra và thu hẹp role/privilege trước khi bật** là điều kiện tiên quyết.

### Bộ câu hỏi để phê duyệt

1. Artifact nào **được phép phát hành công khai**? Chủ sở hữu dữ liệu là ai?
2. Ai cần truy cập không tài khoản: khách hàng, đối tác, tác vụ tự động hay bất kỳ người nào trên Internet?
3. Có thể dùng tài khoản dịch vụ/token chỉ đọc thay cho anonymous không? Nhiều pipeline nội bộ dùng token sẽ thuận lợi kiểm toán hơn.
4. Truy cập có thể qua những endpoint nào: repository trực tiếp, group, reverse proxy, hostname Docker, REST API?
5. Yêu cầu về audit, rate limit, băng thông, thời gian lưu log và thu hồi quyền là gì?
6. Khi artifact được đổi từ công khai sang nội bộ, có quy trình **thu hồi, xử lý cache và đánh giá dữ liệu đã tải** chưa?

Một khi byte artifact đã được người ngoài tải xuống, tắt quyền không thể thu hồi bản sao đó. Do đó, quyết định công bố phải xem xét dữ liệu và giấy phép **trước khi cấp quyền**.

## 4. Role và privilege: giới hạn quyền đến từng repository

Nexus Repository dùng mô hình **role-based access control (RBAC)**. User nhận các role; role tập hợp các privilege xác định hành động được phép. Với repository có định dạng cụ thể, các privilege thường có dạng:

~~~text
nx-repository-view-<format>-<repository>-read
nx-repository-view-<format>-<repository>-browse
~~~

Ví dụ, với repository Maven tên <code>maven-sdk-public</code>, quyền đọc có thể được thể hiện theo mẫu <code>nx-repository-view-maven2-maven-sdk-public-read</code>. Tên **format nội bộ** của Maven trong Nexus Repository 3 thường là <code>maven2</code>; phải chọn privilege thực tế từ UI của instance, không tự tạo chuỗi và giả định nó tồn tại.

| Privilege | Tác dụng cần cân nhắc | Có nên cấp anonymous? |
|---|---|---|
| Quyền <code>read</code> đối với repository được phép công bố | Tải nội dung artifact | Chỉ khi chính sách cho phép |
| Quyền <code>browse</code> đối với repository đó | Duyệt danh sách/tài nguyên theo API hoặc UI phù hợp | Cân nhắc riêng; nhiều trường hợp không cần lộ danh mục |
| Quyền <code>add</code>, <code>edit</code>, <code>delete</code> | Tải lên, thay đổi hoặc xóa asset | Không cấp |
| Quyền tạo/sửa repository, quản trị bảo mật, task, blob store | Thay đổi cấu hình hoặc trạng thái toàn dịch vụ | Không cấp |
| Privilege wildcard như <code>nx-repository-view-*-*-read</code> | Có nguy cơ áp dụng cho nhiều format/repository | Tránh dùng nếu chỉ muốn công khai một kho |

**Quyền browse và read không đồng nghĩa.** Có thể một tài khoản tải được artifact khi biết đường dẫn nhưng không có quyền duyệt danh sách, tùy endpoint và các điều kiện quyền khác. Ngược lại, chỉ cấp browse không nên được xem là cách bảo đảm khả năng download. Hãy kiểm thử hành vi thực tế của Maven, npm và Docker thay vì dự đoán chỉ từ tên privilege.

### Nguyên tắc cấu hình an toàn

- Tạo hoặc chỉnh **role chỉ đọc**, giới hạn đúng repository/format được phê duyệt.
- Gán role đó cho **anonymous user** đã được cấu hình và kiểm tra mọi role kế thừa của user.
- Gỡ những privilege mặc định quá rộng khỏi phạm vi anonymous trước khi bật chức năng.
- Không gắn vai trò quản trị như <code>nx-admin</code>, privilege wildcard write hoặc role của account CI vào anonymous user.
- Khi cần tách package công khai và private, nên tách repository hoặc endpoint rõ ràng. **Một role không biến một thư mục con trong repository thành kho bí mật**, trừ khi có cơ chế hạn chế nội dung chi tiết được cấu hình và kiểm chứng phù hợp.

Nexus có các kiểu privilege khác nhau như repository view, application hoặc content selector tùy phiên bản/edition. Nếu sử dụng **content selector** để lọc theo path/name, cần đặc biệt thử cả việc **tải trực tiếp asset**, không chỉ thử chức năng tìm kiếm. Biểu thức lọc sai có thể cho phép tải tài nguyên ngoài ý muốn.

## 5. Hosted, proxy và group làm thay đổi phạm vi rủi ro thế nào?

### Hosted repository: dữ liệu do tổ chức sở hữu

Với Maven hosted hoặc npm hosted công khai, anonymous read cho phép client tải artifact mà không gửi token. Điều này thuận tiện cho SDK nhưng đặt trách nhiệm lên quy trình phát hành: không upload nhầm credential, source map chứa dữ liệu nhạy cảm, tài liệu bí mật hoặc bản thử nghiệm.

Khi cùng một định dạng có cả artifact public và private, tách thành **hai hosted repository** giúp phân quyền, retention và kiểm tra nội dung rõ ràng hơn.

### Proxy repository: dữ liệu và băng thông từ upstream

Một proxy như <code>maven-central-proxy</code> phục vụ dependency từ upstream và có thể cache chúng vào blob store. Cấp quyền anonymous đọc proxy có thể tạo lưu lượng và dung lượng cache lớn, kể cả khi không chứa artifact của tổ chức. Quyết định cần tính đến quota, điều khoản upstream, kiểm soát dependency và khả năng lạm dụng download.

Proxy kết nối tới registry bên ngoài **không có nghĩa** là mọi yêu cầu anonymous đến Nexus đều nên được cho phép. Nexus là một điểm kiểm soát độc lập, có thể yêu cầu tài khoản ngay cả khi upstream công khai.

### Group repository: đường truy cập gián tiếp cần kiểm thử

Group tổng hợp nhiều repository thành viên. Ví dụ:

~~~text
maven-company (group, phục vụ CI nội bộ)
  ├─ maven-internal (hosted, private)
  └─ maven-central-proxy (proxy)

maven-sdk-public (hosted, phát hành thư viện công khai)

maven-external (group nếu tổ chức cần endpoint công khai)
  └─ maven-sdk-public (hosted đã được phê duyệt)
~~~

Sơ đồ chỉ minh họa một cách tách phạm vi. Nếu cấp quyền anonymous lên một group trộn nội bộ với công khai, **không được kết luận rằng dữ liệu nội bộ an toàn chỉ từ quyền ở repository thành viên**. Cách Nexus đánh giá privilege qua group, member và đường phân giải package cần được xác nhận trên phiên bản thực tế bằng các bài kiểm thử dương tính/âm tính.

**Quy tắc thiết kế:** Endpoint công khai chỉ nên bao gồm những repository và nội dung đã được phân loại công khai. Đặc biệt, cần thử đường dẫn trực tiếp tới **một asset private đã biết tồn tại** qua group, chứ không chỉ kiểm tra giao diện duyệt danh mục.

## 6. Quy trình cấu hình trong giao diện quản trị

Các bước sau áp dụng về mặt nguyên tắc cho Nexus Repository 3. Tên menu và trường hiển thị có thể thay đổi theo phiên bản, edition và quyền quản trị.

### Bước 1 — Kiểm kê cấu hình hiện tại

Đăng nhập bằng tài khoản quản trị được ủy quyền và ghi nhận:

1. **Administration → Repositories:** danh sách hosted, proxy, group; format, endpoint, thành viên group, tình trạng online.
2. **Security → Users/Roles/Privileges:** anonymous user đang tồn tại hay chưa; các role và privilege hiện có là gì, đặc biệt privilege dùng wildcard.
3. **Security → Anonymous** hoặc mục có tên tương đương: trạng thái anonymous access hiện tại, user ẩn danh được chọn.
4. Reverse proxy, firewall, hostname và Docker connector: các tuyến có thể truy cập từ ngoài mạng.

Nếu phiên bản cụ thể bố trí khác, tra cứu tài liệu quản trị của đúng release. Tránh “thử bật” trực tiếp ở production trước khi biết các quyền ẩn danh hiện hữu.

### Bước 2 — Ghi rõ quyết định chính sách

Ví dụ chính sách tổ chức:

| Repository | Loại/format | Anonymous read | Anonymous browse | Lý do |
|---|---|---|---|---|
| <code>maven-sdk-public</code> | hosted / Maven | Có | Tùy nhu cầu | Phân phối SDK đã phê duyệt |
| <code>maven-internal</code> | hosted / Maven | Không | Không | Thư viện nội bộ |
| <code>npm-private</code> | hosted / npm | Không | Không | Package dùng bởi ứng dụng công ty |
| <code>docker-production</code> | hosted / Docker | Không | Không | Container image triển khai |
| <code>maven-central-proxy</code> | proxy / Maven | Không trong ví dụ này | Không | Chỉ sử dụng qua CI có tài khoản |
| <code>maven-company</code> | group / Maven | Không | Không | Có khả năng chứa artifact nội bộ |

Đây là **bảng chính sách minh họa**, không phải cấu hình YAML/API có thể import trực tiếp vào Nexus. Đơn vị triển khai phải xác định người phê duyệt, ngày áp dụng và những ngoại lệ thật sự.

### Bước 3 — Chuẩn bị role ẩn danh giới hạn

Trong màn hình Roles/Privileges, chọn hoặc tạo role có **chỉ những privilege đọc được phê duyệt**. Với ví dụ trên, role chỉ được cấp quyền đọc nội dung của <code>maven-sdk-public</code> (và quyền bổ sung tối thiểu nếu client thực sự cần).

Kiểm tra lại:

- Không có role kế thừa chứa wildcard mở toàn bộ Maven/npm/Docker.
- Không có quyền add, edit, delete, cấu hình repository, quyền user hoặc task.
- Không có group chứa dữ liệu private được anonymous truy cập qua đường khác.
- Những role cũ được cấp cho anonymous user đã được kiểm tra, tránh cộng dồn privilege ngoài chính sách.

Nếu muốn hạn chế cả tên package trong kết quả duyệt, đánh giá riêng việc cấp browse; đồng thời kiểm tra những API công khai khác có trả metadata hay không.

### Bước 4 — Đặt trạng thái anonymous access

Trong **Security → Anonymous** hoặc màn hình tương ứng:

- **Chính sách chỉ cho phép người dùng xác thực:** tắt tùy chọn cho phép anonymous access và lưu cấu hình.
- **Chính sách cho phép một số artifact công khai:** chọn đúng anonymous user, bảo đảm role đã thu hẹp rồi bật anonymous access theo quy trình thay đổi được phê duyệt.

Ghi lại cấu hình trước/sau, người thực hiện và phạm vi đã thay đổi. Không gán mọi pipeline vào tài khoản anonymous: pipeline nội bộ nên dùng service account/token có quyền đọc/ghi riêng để hỗ trợ kiểm toán và thu hồi.

### Bước 5 — Xác minh và triển khai theo từng môi trường

Kiểm thử trên môi trường thử nghiệm có cấu hình gần production, sau đó mới áp dụng theo quy trình quản lý thay đổi. Người kiểm thử cần dùng client **không có credential hoặc token còn lưu**. Nên xác minh cả trường hợp cho phép và trường hợp buộc phải từ chối trước khi công bố URL ra Internet.

## 7. Kiểm thử bằng HTTP và client thực tế

### Tạo phép thử không dùng thông tin đăng nhập

Giả sử Nexus có endpoint Maven qua HTTPS:

~~~text
https://nexus.example.internal/repository/maven-sdk-public/
https://nexus.example.internal/repository/maven-internal/
~~~

Địa chỉ và tên repository trên chỉ là **ví dụ**. Chọn hai **asset đã biết có thật**: một POM/JAR được phê duyệt công khai và một POM/JAR private chỉ dùng để kiểm thử từ phía người quản trị.

~~~bash
# -q ở đầu giúp curl bỏ cấu hình trong ~/.curlrc có thể chứa credential.
# Không cung cấp -u, token hoặc Authorization header.
PUBLIC_URL="https://nexus.example.internal/repository/maven-sdk-public/com/example/sdk/1.0.0/sdk-1.0.0.pom"
PRIVATE_URL="https://nexus.example.internal/repository/maven-internal/com/example/private-lib/1.0.0/private-lib-1.0.0.pom"

curl -q -sS -o /dev/null -w 'public: HTTP %{http_code}\n' "$PUBLIC_URL"
curl -q -sS -o /dev/null -w 'private: HTTP %{http_code}\n' "$PRIVATE_URL"
~~~

Kết quả mong đợi khi **được phê duyệt công khai SDK**:

- Với asset public đã xác nhận tồn tại, request không credential phải tải được: thường là HTTP 200.
- Với asset private đã xác nhận tồn tại, request không credential phải **không** tải được: thường là HTTP 401 hoặc 403, tùy cơ chế.
- Kiểm tra tương tự trên các **group URL** có liên quan. Đặc biệt không được có đường vòng trả HTTP 200 cho private artifact.
- Thử tiếp bằng account CI/CD **có credential hợp lệ**: account phải đọc được những repository đúng vai trò của nó.

Tránh kiểm tra quyền truy cập bằng cách yêu cầu một đường dẫn **không tồn tại**: HTTP 404 không chứng minh nội dung private đã được bảo vệ. Tương tự, kết quả HTTP 200 từ trang login hoặc UI tổng quát không chứng minh artifact có thể đọc được.

### Kiểm thử chắc chắn nội dung đã được tải

Đối với một gói public, có thể tải về file tạm rồi đối chiếu checksum với bản phát hành:

~~~bash
curl -q --fail --location --show-error --silent \
  -o /tmp/sdk-1.0.0.pom "$PUBLIC_URL"
sha256sum /tmp/sdk-1.0.0.pom
~~~

So SHA-256 với checksum tham chiếu độc lập được ghi nhận trong quy trình phát hành. Không coi thành công khi chỉ tải được trang HTML của proxy hoặc trang login; kiểm tra nội dung, content type và digest khi có thể.

**Lưu ý về môi trường thử nghiệm:** Proxy hệ điều hành, biến môi trường HTTP(S)_PROXY, plugin xác thực và credential được trình duyệt lưu có thể ảnh hưởng kết quả. Kiểm tra từ một máy hoặc profile sạch, ghi rõ network vantage point và bỏ những cấu hình xác thực tự động có thể đang hoạt động.

### Maven và npm

Maven có thể lấy thông tin xác thực từ <code>settings.xml</code>, npm có thể dùng <code>.npmrc</code> hoặc token môi trường. Khi kiểm tra anonymous, hãy dùng môi trường client riêng không lưu credentials. Với Maven, kiểm tra đường tải POM/JAR thực tế; với npm, kiểm tra metadata package và tarball URL do registry trả về.

Nếu các request phụ thuộc vào nhóm repository, thử trực tiếp endpoint hosted/proxy và endpoint group để phát hiện khác biệt trong phân giải quyền. **Client resolve thành công một dependency không đủ chứng minh chính sách đúng**, bởi có thể dependency đã nằm trong cache local; cần dùng phiên bản/path kiểm thử hoặc quan sát request thực tới Nexus.

### Docker/OCI registry

Docker pull có thể thực hiện nhiều request đến endpoint <code>/v2/</code>, trao đổi token, tải manifest và blob/layer. Với Docker Bearer Token Realm, phản hồi HTTP 401 kèm challenge từ <code>/v2/</code> có thể là bước chuẩn của giao thức. Đừng dựa riêng vào <code>curl -I https://registry.example.internal/v2/</code> để kết luận anonymous pull đang bật hay tắt.

Thử từ Docker client **không có credential lưu sẵn**, yêu cầu manifest hoặc pull **một image tag/digest đã biết tồn tại**:

- Image private phải không được pull thành công khi không có credential.
- Image public, nếu tổ chức cố ý công bố Docker registry, phải pull được ở chế độ anonymous theo phạm vi đã cấp.
- Thử cả manifest và layer; một endpoint metadata có thể trả khác với yêu cầu tải toàn bộ image.
- Nếu client dùng Docker Bearer Token Realm, kiểm tra cấu hình realm, hostname, proxy và quyền repository thực tế.

Docker có thể giữ token trong thư mục cấu hình. Để tránh nhầm với phiên đăng nhập trước, hãy thử trong **môi trường Docker mới không chứa config.json/credential helper**, rồi kiểm tra log registry. Không chạy <code>docker logout</code> trên máy làm việc chung nếu thao tác đó ảnh hưởng người khác.

## 8. Ma trận kiểm thử chấp nhận cấu hình

Trước khi chấp nhận thay đổi, có thể dùng ma trận sau:

| Client / Request | Public Maven asset | Private Maven asset | Private Docker image | Quản trị Nexus |
|---|---|---|---|---|
| Không credential | **Được đọc**, nếu đã phê duyệt | **Bị từ chối** | **Bị từ chối** | **Bị từ chối** |
| CI account chuyên build nội bộ | Theo nhu cầu | Được đọc khi có quyền | Theo vai trò | Bị từ chối |
| CD account chuyên triển khai | Theo nhu cầu | Đọc đúng artifact được giao | Đọc đúng image được giao | Bị từ chối |
| Admin được ủy quyền | Theo quyền | Theo quyền | Theo quyền | Được vào tác vụ được ủy quyền |

Các trường hợp phải kiểm thêm:

1. **Đường dẫn trực tiếp và group:** private asset không lọt qua endpoint tổng hợp.
2. **Browse và search:** metadata về package nội bộ không bị phơi bày trái chính sách.
3. **Upload/overwrite/delete:** anonymous không thể ghi, sửa hoặc xóa artifact.
4. **API:** các endpoint quản trị và dữ liệu nhạy cảm không bị truy cập khi thiếu tài khoản.
5. **Đường mạng khác nhau:** nội bộ, VPN, mạng bên ngoài và reverse proxy không tạo tuyến vượt quyền.
6. **Sau logout/token hết hạn:** request mất xác thực phải quay về đúng quyền anonymous; không giữ quyền account trước.

Ghi lại kết quả theo timestamp, Nexus version, repository, URL, trạng thái HTTP, client, identity dùng thử và kết luận pass/fail. **Không lưu token, mật khẩu hoặc payload nhạy cảm** vào bản ghi kết quả.

## 9. Quan sát, kiểm toán và giới hạn rủi ro

Khi cho phép anonymous, Nexus khó gắn từng request với một danh tính người dùng rõ ràng như tài khoản CI. Phân tích thường dựa vào log truy cập, địa chỉ nguồn (qua proxy đáng tin cậy), endpoint, dung lượng truyền tải và thời điểm request.

Nên xác định trước:

- **Phạm vi mạng:** endpoint public chỉ mở những đường được phép; dùng TLS, cấu hình reverse proxy/load balancer đúng.
- **Theo dõi truy cập:** tỷ lệ 2xx/4xx/5xx, lưu lượng download, truy vấn đường dẫn bất thường, lượng dữ liệu xuất ra.
- **Giới hạn abuse:** rate limiting, quota hoặc bảo vệ ở reverse proxy/gateway nếu phù hợp; không dựa vào một biện pháp để bảo vệ dữ liệu private.
- **Thay đổi quyền:** lưu lịch sử role, privilege và trạng thái anonymous; kiểm tra lại sau nâng cấp hoặc thay đổi repository group.
- **Quản lý vòng đời:** chỉ công bố các phiên bản đã được duyệt; tránh lộ snapshot, source map, binary debug hoặc tệp cấu hình có secret.
- **Trách nhiệm sở hữu:** chỉ định người duyệt yêu cầu thêm repo public và người chịu trách nhiệm xử lý sự cố.

**Công khai artifact không đồng nghĩa với quyền ghi công khai.** Ngay cả một npm hoặc Maven hosted repository dùng cho SDK public vẫn nên yêu cầu tài khoản xuất bản có quyền add/edit được kiểm soát. CI/CD dùng secret store, token riêng cho công việc và TLS.

## 10. Thu hồi anonymous access và xử lý sự cố

### Khi chính sách thay đổi

Nếu tổ chức quyết định chuyển một repo từ public sang private:

1. Đánh giá artifact nào đã được phân phối; thông báo chủ sở hữu dữ liệu và bên sử dụng có liên quan.
2. Gỡ privilege đọc ẩn danh cho repository đó hoặc tắt anonymous ở mức instance nếu chính sách yêu cầu.
3. Kiểm tra mọi endpoint trực tiếp, group và Docker connector; xác nhận request không credential bị từ chối.
4. Xem xét cache ở CDN/reverse proxy và đường mirror bên ngoài, vì nội dung có thể vẫn tồn tại ngoài Nexus.
5. Lưu bằng chứng thay đổi và đánh giá tác động đến Maven/npm/Docker client không có token.

Nếu **tắt anonymous toàn instance**, các client trước đây được phép tải public package không đăng nhập có thể bị lỗi resolve hoặc pull. Cần lên kế hoạch chuyển đổi, cấp tài khoản/token phù hợp hoặc công bố một endpoint public riêng nếu đó là nhu cầu kinh doanh hợp lệ.

### Khi phát hiện có thể rò rỉ artifact private

Ưu tiên khoanh vùng quyền và ngừng đường tải ngoài ý muốn theo quy trình ứng phó sự cố, đồng thời giữ log và bằng chứng truy cập. Kiểm tra chính xác asset đã bị đọc hay chỉ bị lộ metadata; xác minh group, role, wildcard privilege và reverse proxy. Nếu artifact có chứa credential, quy trình xử lý còn cần thu hồi/đổi credential đó; chỉ xóa file khỏi Nexus **không** đủ.

### Một số lỗi thường gặp

| Hiện tượng | Giả thuyết ban đầu | Hướng xác minh |
|---|---|---|
| Maven public bị HTTP 401 sau khi bật anonymous | User ẩn danh không có đúng quyền read, sai endpoint hoặc group | Kiểm tra role, repo format, path và log request |
| Nexus trả HTTP 200 từ UI nhưng tải JAR không được | UI khác endpoint repository; browse không thay cho read | Kiểm tra URL JAR/POM thực, mã HTTP và metadata |
| Private artifact tải được không credential | Role ẩn danh có wildcard hoặc group/đường khác làm lộ dữ liệu | Kiểm tra privilege hiệu lực, tất cả endpoint và asset private đã biết |
| Docker <code>/v2/</code> trả HTTP 401 nhưng image vẫn pull được | Bearer challenge của giao thức | Thử pull/manifest trọn quy trình bằng client sạch |
| Docker public không pull được dù Maven public đọc được | Docker realm, connector, hostname hoặc quyền Docker | Kiểm tra Docker Bearer Token Realm và request manifest/layer |
| npm client vẫn cài package khi đã tắt anonymous | Package đã ở npm cache hoặc client còn token | Thử môi trường sạch, truy cập trực tiếp URL registry và kiểm tra log |
| Proxy public tăng mạnh dung lượng hoặc băng thông | Client bên ngoài tải nhiều dependency qua Nexus | Đo log và traffic; xét giới hạn, phạm vi cấp quyền, caching |
| Bị chặn HTTP 403 dù đã đăng nhập | User có auth nhưng thiếu privilege cụ thể | So role user và đường endpoint, không mở anonymous để chữa lỗi |

**Phân biệt HTTP 401, 403 và 404 theo bối cảnh:** 401 thường thể hiện cần xác thực/challenge, 403 thường là quyền bị từ chối, còn 404 có thể là tài nguyên không tồn tại hoặc hành vi che giấu tài nguyên. Không dùng một mã đơn lẻ để kết luận chính sách an toàn.

## 11. Tình huống thực hành: công bố SDK nhưng bảo vệ Docker image nội bộ

**Bối cảnh:** Nhóm phát hành thư viện Java <code>com.example:client-sdk:2.0.0</code> để khách hàng sử dụng không cần tài khoản. Cùng một Nexus instance còn chứa <code>com.example:billing-core:5.4.0</code> và Docker image <code>registry.example.internal/billing-api:5.4.0</code>, chỉ phục vụ CI/CD nội bộ.

**Yêu cầu chính sách:**

~~~text
Anonymous
  └─ READ: maven-sdk-public (SDK đã phê duyệt)

Build account
  ├─ READ: maven-internal, maven-central-proxy
  └─ WRITE: hosted repository được phép publish

Deploy account
  ├─ READ: maven-internal (nếu ứng dụng dùng JAR)
  └─ READ: docker-production

Không cấp quyền quản trị cho anonymous/build/deploy account.
~~~

**Các bước thực hiện:**

1. Tạo hoặc xác nhận repository public và private đúng format, dùng endpoint tách biệt.
2. Kiểm kê role hiện có của anonymous; thu hồi wildcard và các quyền đọc private ngoài chính sách.
3. Chỉ cấp read cho <code>maven-sdk-public</code> (thêm browse nếu có yêu cầu và được chấp thuận).
4. Bật anonymous access sau khi xác nhận toàn bộ đường truy cập và quyền hiệu lực.
5. Dùng client không credential tải <code>client-sdk:2.0.0</code>, đối chiếu nội dung.
6. Thử tải <code>billing-core:5.4.0</code> qua repository trực tiếp **và** group; phải bị từ chối.
7. Thử pull <code>billing-api:5.4.0</code> bằng Docker client sạch; phải bị từ chối.
8. Dùng CI/CD account đúng vai trò, xác nhận những thao tác nội bộ vẫn chạy được.
9. Ghi lại kết quả, người phê duyệt và quy trình thu hồi nếu SDK không còn được phép công khai.

**Tiêu chí đạt:** SDK public tải được đúng nội dung mà không cần tài khoản; không có đường anonymous đọc artifact private; anonymous không thể upload, xóa hoặc quản trị Nexus; CI/CD nội bộ tiếp tục dùng credential riêng.

### Câu hỏi tự kiểm tra

1. Anonymous access bật ở cấp dịch vụ có đồng nghĩa mọi repository đều công khai không? Vì sao vẫn phải kiểm tra role?
2. Sự khác nhau giữa browse và read ảnh hưởng thế nào đến việc lộ danh sách package và tải binary?
3. Tại sao một Maven group trộn internal và public phải được kiểm thử riêng?
4. Vì sao HTTP 401 trên <code>/v2/</code> không đủ chứng minh Docker image không thể pull ẩn danh?
5. Tại sao test bằng máy đã có <code>settings.xml</code>, <code>.npmrc</code> hoặc Docker credential có thể tạo kết luận sai?
6. Nếu một artifact private đã bị download, tắt anonymous có thu hồi được bản sao không?
7. Trường hợp nào nên cấp service account chỉ đọc thay cho anonymous access?

## 12. Kết luận và checklist quản trị

Thiết lập anonymous access trong Sonatype Nexus Repository là quyết định **công bố dữ liệu** gắn với chính sách tổ chức. Một cấu hình an toàn cần đồng thời đúng ở ba lớp: **những repository được phép phân phối**, **privilege của anonymous principal** và **đường truy cập thực tế từ client**.

Trước khi chấp nhận cấu hình, xác nhận:

- [ ] Có danh sách repository được phân loại public/private và chủ sở hữu phê duyệt.
- [ ] Đã rà soát tất cả role, privilege kế thừa và wildcard của anonymous user.
- [ ] Chỉ cấp quyền tối thiểu cho repository được công bố; không có quyền ghi hoặc quản trị.
- [ ] Group, proxy, Docker connector và mọi endpoint công khai đã được kiểm tra.
- [ ] Kiểm thử bằng client sạch cho cả **asset public tồn tại** và **asset private tồn tại**.
- [ ] CI/CD dùng account/token riêng với quyền tối thiểu.
- [ ] Có log, giám sát, lịch rà soát quyền và thủ tục thu hồi khi cần.

Khi những điều kiện này được đáp ứng, Nexus có thể phục vụ các artifact được phép công khai mà vẫn duy trì ranh giới truy cập đối với thư viện nội bộ, Docker image production và hệ thống quản trị.
