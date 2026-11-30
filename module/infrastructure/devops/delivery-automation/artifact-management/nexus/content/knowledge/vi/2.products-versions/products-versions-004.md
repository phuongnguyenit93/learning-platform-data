# Kiểm tra định dạng, loại kho và tính năng theo phiên bản Nexus Repository

## Mục tiêu và phạm vi

Trong chuỗi build và phát hành, **Sonatype Nexus Repository** đóng vai trò điểm tập trung để lưu trữ, phân phối và kiểm soát artifact. Trước khi cấu hình Maven, npm, Docker hoặc một công cụ CI/CD, người vận hành phải xác nhận ba câu hỏi độc lập:

1. **Định dạng (format):** máy chủ Nexus hiện tại có hỗ trợ giao thức và cấu trúc artifact cần dùng không?
2. **Loại kho (repository type):** với định dạng đó có thể tạo `hosted`, `proxy` hay `group` không, và loại nào phù hợp với luồng đọc/ghi?
3. **Tính năng theo phiên bản và bản quyền:** bản Nexus đang chạy thực sự cung cấp những API, cơ chế bảo mật, chính sách lưu giữ, sao lưu hoặc khả năng vận hành nào?

Bài học thuộc chương **Sản phẩm và phiên bản**, tập trung vào cách **kiểm tra năng lực của hệ thống đang triển khai** trước khi thiết kế kho artifact. Sau bài học, bạn có thể lập bảng kiểm tương thích, đối chiếu giao diện với REST API, chọn đúng đường đọc/ghi cho Maven/npm/Docker, kiểm tra các tính năng liên quan đến bảo mật và retention, đồng thời lưu bằng chứng để CI/CD không phụ thuộc vào giả định về phiên bản.

> **Nguyên tắc cốt lõi:** Tên sản phẩm, số phiên bản, gói bản quyền, các plugin/format được cài đặt, cấu hình và quyền của tài khoản đều có thể ảnh hưởng đến những gì một máy chủ Nexus thực sự cho phép. Không xem danh sách định dạng hoặc tính năng của một phiên bản khác là bằng chứng cho máy chủ đang dùng.

## 1. Phân biệt định dạng, loại kho và tính năng

Ba khái niệm này thường bị nhầm khi triển khai:

| Lớp kiểm tra | Trả lời câu hỏi | Ví dụ | Dấu hiệu xác minh |
|---|---|---|---|
| **Định dạng** (`format`) | Artifact dùng quy ước lưu trữ, metadata và giao thức nào? | `maven2`, `npm`, `docker`, `raw` | Danh sách format khi tạo kho, API quản trị, kiểm thử bằng client tương ứng |
| **Loại kho** (`type`) | Nexus quản lý dữ liệu theo cách nào? | `hosted`, `proxy`, `group` | Loại kho được phép tạo cho format đó và cấu hình kho đã tồn tại |
| **Tính năng** (`feature/capability`) | Server có chức năng quản trị hoặc vận hành cụ thể không? | Cleanup policy, RBAC, content selector, API, cơ chế backup | Giao diện, endpoint, license/edition, cấu hình, thử nghiệm có kiểm soát |
| **Phiên bản/edition** | Phạm vi hỗ trợ và hành vi nào áp dụng cho bản đang chạy? | Nexus Repository 3.x, bản phân phối/giấy phép cụ thể | Thông tin bản build, license, tài liệu release phù hợp |

Ví dụ: `maven2` là **tên định dạng repository** trong Nexus Repository 3, không có nghĩa là chỉ dùng Maven 2 hoặc đang chạy Nexus Repository 2. Một Maven repository loại `group` có thể phục vụ tải dependency từ nhiều kho thành viên; tuy nhiên pipeline phát hành thường cần một kho `hosted` làm đích `deploy`.

### Ba loại repository

| Loại | Vai trò | Đường sử dụng điển hình | Điều cần kiểm tra |
|---|---|---|---|
| **Hosted** | Nexus nhận và lưu artifact do tổ chức xuất bản | CI ghi bản build vào `maven-releases`, `npm-internal` hoặc `docker-hosted` | Quyền upload, phiên bản bất biến, kiểm soát ghi đè, dung lượng blob store |
| **Proxy** | Nexus truy xuất từ upstream và cache theo chính sách | Maven Central, npm registry công khai, registry container upstream | URL upstream, xác thực upstream, mạng/proxy, thời gian cache và lỗi khi upstream không sẵn sàng |
| **Group** | Tạo một endpoint đọc thống nhất từ nhiều repository thành viên | `maven-public`, `npm-all`, `docker-all` | Format thành viên, thứ tự ưu tiên, khả năng đọc và giới hạn route |

Không suy ra rằng **mọi định dạng đều có đủ ba loại**. Các tổ hợp có thể khác nhau theo phiên bản, plugin, cấu hình hoặc mô hình triển khai; hãy xác nhận trên chính instance cần vận hành. Quy tắc thực hành an toàn là **publish vào hosted, consume qua group hoặc hosted/proxy phù hợp**, trừ khi khả năng ghi qua endpoint khác đã được xác minh rõ ràng.

## 2. Xác định đúng sản phẩm, phiên bản và môi trường

Trước khi xem các format, ghi lại một bộ nhận diện kỹ thuật:

| Thuộc tính | Giá trị cần ghi nhận | Vì sao cần |
|---|---|---|
| Sản phẩm | Nexus Repository; phân biệt với sản phẩm Sonatype khác | Tránh áp dụng nhầm tài liệu của Firewall, Lifecycle hoặc sản phẩm khác |
| Dòng phiên bản | Nexus Repository 3 và **số build/version đầy đủ** | API, hành vi và format có thể thay đổi theo release |
| Edition/license | Edition, trạng thái license và quyền sử dụng đang có | Một số tính năng chỉ hiện khi gói tương ứng được cấp phép |
| Cách chạy | VM, container, Kubernetes, cloud hoặc nền tảng khác | Quyết định cách kiểm tra image, volume, mạng, backup và phục hồi |
| Endpoint | URL UI/API, đường repository, hostname/port Docker | Giúp phân biệt lỗi format với lỗi reverse proxy/connector |
| Cấu hình bổ sung | Plugin, blob store, security realm, quyền tài khoản | Tính năng tồn tại nhưng có thể bị ẩn hoặc chưa bật |

Ưu tiên kiểm tra số phiên bản từ giao diện **About/System Information** hay khu vực thông tin hệ thống hiện diện trong bản đang chạy. Có thể đối chiếu với thông tin bản phân phối, image **digest** hoặc gói cài đặt thực tế. Tag container như `latest` hay `3` không phải bằng chứng chắc chắn về build đang phục vụ, vì tag có thể được cập nhật hoặc container chưa được thay thế.

Đối với môi trường nhiều node hoặc nhiều lớp proxy, xác minh request thực sự đi đến server nào. Một endpoint công khai và một node thử nghiệm có thể khác phiên bản, khác cấu hình hoặc khác license.

Sau khi xác định build, tra tài liệu và release notes **đúng dòng phiên bản** trong bộ tài liệu chính thức của Sonatype, nhất là khi đang đánh giá tính năng mới, thay đổi API hoặc tính năng trả phí. Không dùng một bảng tính năng cố định cho mọi bản Nexus Repository.

## 3. Quy trình kiểm tra format và repository type

### Bước 1 — Kiểm tra từ giao diện quản trị

Với tài khoản có quyền quản trị kho:

1. Vào khu vực **Administration / Repositories** (tên menu có thể khác theo giao diện).
2. Xem danh sách repository hiện có; ghi lại `name`, `format`, `type`, trạng thái online và URL.
3. Mở chức năng **Create repository** để xem danh sách các tổ hợp format/type mà instance đang cho phép tạo. **Chỉ xem danh sách**, không nhất thiết tạo kho mới.
4. Đối với một tổ hợp dự kiến sử dụng, xem các trường cấu hình tương ứng: blob store, upstream, thành viên group, cleanup policy, cổng Docker hoặc lựa chọn xác thực.
5. Nếu một mục không xuất hiện, kiểm tra thêm license, plugin và quyền quản trị trước khi kết luận là sản phẩm không hỗ trợ.

Danh sách repository **đang tồn tại** và danh sách **có thể tạo mới** là hai thông tin khác nhau. Việc chưa có `docker-hosted` không chứng minh server không hỗ trợ Docker; ngược lại, một kho Docker đã tồn tại không chứng minh mọi tính năng Docker mới đều có.

### Bước 2 — Đối chiếu REST API

Trong Nexus Repository 3, API quản trị thường có endpoint liệt kê repository:

```bash
# Chạy trên máy quản trị có curl; nhập mật khẩu/token khi curl yêu cầu.
export NEXUS_BASE_URL="https://nexus.example.internal"
export NEXUS_USER="operator"

curl --fail --silent --show-error \
  --user "$NEXUS_USER" \
  "$NEXUS_BASE_URL/service/rest/v1/repositories"
```

Để lọc nhanh bằng `jq`:

```bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER" \
  "$NEXUS_BASE_URL/service/rest/v1/repositories" |
  jq -r '.[] | [.name, .format, .type, (.online | tostring), .url] | @tsv'
```

Một kết quả **minh họa**, không phải cấu hình mặc định của Nexus:

```json
[
  {
    "name": "maven-releases",
    "format": "maven2",
    "type": "hosted",
    "url": "https://nexus.example.internal/repository/maven-releases/",
    "online": true
  },
  {
    "name": "maven-public",
    "format": "maven2",
    "type": "group",
    "url": "https://nexus.example.internal/repository/maven-public/",
    "online": true
  },
  {
    "name": "npm-cache",
    "format": "npm",
    "type": "proxy",
    "url": "https://nexus.example.internal/repository/npm-cache/",
    "online": true
  }
]
```

**Cách diễn giải:** API liệt kê những repository đã cấu hình, không phải một ma trận hoàn chỉnh về mọi format/type có thể tạo. Nếu endpoint trả `401` hoặc `403`, kiểm tra thông tin xác thực và quyền API; nếu trả `404`, kiểm tra base URL, route reverse proxy và phiên bản API. Mở tài liệu API/Swagger được cung cấp ngay trên **instance** để xác nhận endpoint và schema hỗ trợ cho các thao tác tạo/cập nhật kho.

**Lưu ý bảo mật:** ví dụ trên chỉ truyền username để `curl` hỏi mật khẩu tương tác; không ghi mật khẩu hoặc user token trực tiếp vào lệnh, log pipeline hay file đưa vào Git. Trong CI/CD hãy lấy credential từ secret manager và chỉ cấp quyền cần thiết.

### Bước 3 — Đối chiếu với client thật

API quản trị chứng minh cấu hình, còn client chứng minh khả năng sử dụng theo đường mạng và quyền thực tế. Thực hiện một bài thử **chỉ đọc** với artifact thử nghiệm/đã được phép sử dụng:

| Hệ sinh thái | Lệnh kiểm tra gợi ý | Kết quả mong đợi |
|---|---|---|
| Maven | `mvn -s ./settings.xml -U dependency:get -Dartifact=group:artifact:version` | Dependency resolve qua mirror/group Nexus đã cấu hình; xác nhận bằng log URL hoặc server logs |
| npm | `npm view lodash version --registry=https://nexus.example.internal/repository/npm-all/` | Đọc được metadata package qua endpoint đã chọn |
| Docker | `docker login registry.example.internal` rồi `docker manifest inspect registry.example.internal/team/app:1.2.3` | Xác thực và đọc manifest qua đúng Docker registry endpoint |
| Raw | `curl --fail --silent --show-error -O https://nexus.example.internal/repository/raw-public/tools/tool.tar.gz` | Tải đúng nội dung và đối chiếu checksum |

Lệnh Maven phải chạy với `settings.xml` thực sự trỏ mirror về Nexus; nếu nó âm thầm truy cập trực tiếp Maven Central, kết quả thành công **không xác nhận** kho Nexus. Với npm, xác minh cả registry cho scope nếu dùng package có scope. Với Docker, endpoint Registry V2 thường được ánh xạ qua hostname/port hoặc reverse proxy riêng; không tự giả định rằng URL `/repository/<name>/` của giao diện web có thể dùng nguyên xi làm địa chỉ `docker login`.

Để xác nhận khả năng **ghi**, dùng pipeline thử nghiệm và một hosted repository riêng hoặc namespace đã được cho phép; kiểm tra upload, đọc lại, checksum, chính sách ghi đè và xóa/cleanup. Không thử deploy ngẫu nhiên vào kho release đang phục vụ người dùng.

## 4. Bảng lựa chọn ban đầu cho các hệ sinh thái

Bảng dưới là **gợi ý thiết kế**, không phải cam kết tính năng ở mọi phiên bản. Với mỗi hàng, vẫn cần thực hiện kiểm tra giao diện, API và client ở phần trước.

| Nhu cầu | Format thường gặp | Nơi publish | Nơi consume | Điểm cần xác minh |
|---|---|---|---|---|
| Java/JVM dependencies và bản phát hành | `maven2` | Maven **hosted** cho releases/snapshots | Maven **group** gộp hosted và proxy | Snapshot/release policy, cấu hình mirror, checksums, quyền deploy |
| JavaScript/Node.js packages | `npm` | npm **hosted** | npm **group** hoặc proxy phù hợp | Scoped packages, `.npmrc`, auth token, URL registry, hành vi publish |
| OCI/Docker images | `docker` | Docker **hosted** | Docker **group** hoặc proxy phù hợp | V2 API, connector/reverse proxy, TLS, auth realm, port/hostname |
| File build không theo chuẩn package manager | `raw` | Raw **hosted** | Endpoint đọc phù hợp với format/type đang có | Quy tắc đặt tên/path, checksum, metadata, tính sẵn có của proxy/group |
| Python wheels/sdist | `pypi` nếu instance hỗ trợ | Hosted tương ứng | Group/proxy nếu có | URL `simple`, `pip.conf`, upload client và quyền |
| NuGet packages | `nuget` nếu instance hỗ trợ | Hosted tương ứng | Proxy/group nếu có | Giao thức client, version NuGet API, auth và URL feed |
| Helm chart/package format khác | Format/plugin tương ứng nếu có | Theo khả năng được xác nhận | Theo khả năng được xác nhận | Có thể khác nhau giữa Helm repository, OCI registry và plugin; kiểm tra tại chỗ |

Không đồng nhất **file ZIP/TAR được upload vào Raw** với **package có metadata chuẩn**. Một package npm đặt trong Raw không tự biến thành npm registry; một image tar lưu trong Raw không tự có Docker Registry V2 API. Client tương ứng thường đòi hỏi layout, endpoint và metadata đúng format.

### Ví dụ: tách luồng Maven

```mermaid
flowchart LR
    CI[CI build] -->|mvn deploy| HR[(maven-releases hosted)]
    Dev[Developer / CI dependency resolve] -->|mvn dependency:get| G[(maven-public group)]
    G --> HR
    G --> HS[(maven-snapshots hosted)]
    G --> PX[(maven-central proxy)]
    PX -->|fetch/cache| UP[Upstream Maven Central]
```

Sơ đồ thể hiện **luồng truy cập**, không nói rằng mọi thành viên group phải luôn có thứ tự như trên. Thứ tự và thành viên thực tế ảnh hưởng đến kết quả resolve, nhất là khi trùng tọa độ artifact hoặc có repository proxy lỗi.

### Ví dụ: tách luồng npm

Với dự án dùng package công khai lẫn package nội bộ, có thể đặt `npm-private` (hosted) và `npm-proxy` trong `npm-all` (group). Máy phát triển trỏ `npm install` về `npm-all`; job phát hành dùng địa chỉ `npm-private` làm registry cho `npm publish`. Cần kiểm tra cấu hình scope và token của CI để tránh phát hành nhầm package nội bộ ra public registry.

### Ví dụ: tách luồng Docker

Pipeline build đẩy image vào Docker hosted; các môi trường triển khai kéo image qua hostname của registry được phép truy cập. Khi dùng group để gom hosted/proxy, xác minh đường pull trên chính hệ thống triển khai, vì DNS, cổng connector, reverse proxy, TLS và cơ chế token của Docker có thể khác hoàn toàn URL quản trị Nexus. Dùng tag bất biến hoặc image digest khi yêu cầu tái lập chính xác bản phát hành.

## 5. Kiểm tra tính năng theo phiên bản và edition

Không nên lập bảng tuyệt đối kiểu “mọi Nexus Repository 3 đều có tính năng X”. Thay vào đó, dùng **bảng kiểm khả năng** có bằng chứng từ phiên bản đang chạy:

| Nhóm chức năng | Câu hỏi xác minh | Cách xác nhận |
|---|---|---|
| Quản lý repository | Format/type cần tạo có xuất hiện không? Có quản lý online, members, upstream không? | Create repository UI, cấu hình repo, REST API |
| Xác thực và phân quyền | Có realm và quyền repository cần thiết không? Có hỗ trợ mô hình đăng nhập tổ chức mong muốn không? | Security UI, thử tài khoản đọc/ghi, thông tin edition/license |
| Cleanup/retention | Có gán policy cho repository này không? Tiêu chí xóa/giữ gì? | Cleanup policy UI/API, preview/dry-run nếu phiên bản hỗ trợ |
| Blob store và dung lượng | Repository gắn blob store nào, dung lượng ra sao, có công cụ bảo trì/thu hồi phù hợp không? | Repository/blob store settings, metrics, tài liệu vận hành theo build |
| CI/CD integration | Có endpoint và quyền cần cho Maven/npm/Docker, REST automation không? | Swagger của instance, smoke test client, token trong secret store |
| Giám sát và xử lý sự cố | Có health check, log, task, metric hoặc cảnh báo tương ứng không? | System/tasks/logs/metrics và tài liệu build |
| Sao lưu/khôi phục | Cơ chế sao lưu dữ liệu và cấu hình được hỗ trợ trên mô hình triển khai này là gì? | Tài liệu backup theo version, thực nghiệm restore có kiểm soát |
| Các khả năng nâng cao | Tính năng có bị ràng buộc license, plugin, edition hay kiến trúc triển khai không? | License thực tế, menu/API khả dụng, điều khoản sản phẩm và release notes |

**Một tính năng “có trên tài liệu” chưa chắc đã sẵn sàng sử dụng:** tài khoản thiếu quyền có thể không thấy menu, license có thể chưa kích hoạt, thành phần phụ trợ có thể chưa cấu hình, hoặc một tính năng chỉ áp dụng cho một số format/type.

### Quy trình xác minh một tính năng cụ thể

1. **Đặt tiêu chí đo được.** Ví dụ: “Kho `maven-snapshots` có thể áp dụng cleanup policy để giữ artifact theo quy tắc đã duyệt”.
2. **Khóa thông tin phiên bản.** Ghi build, edition/license, plugin và cách triển khai trước khi so với tài liệu.
3. **Kiểm tra điều kiện hiển thị.** Xem UI và schema của REST API từ cùng instance; đối chiếu quyền tài khoản đang dùng.
4. **Thử ở phạm vi an toàn.** Tạo hoặc dùng repository thử nghiệm có dữ liệu mẫu; chạy kiểm tra chỉ đọc hoặc preview khi chức năng cho phép.
5. **Ghi kết quả và giới hạn.** Phân biệt `SUPPORTED`, `NOT_AVAILABLE`, `NOT_PERMITTED`, `NOT_CONFIGURED` và `NOT_TESTED` thay vì đánh đồng thành “không hỗ trợ”.
6. **Chuẩn hóa trước triển khai.** Ghi lại lựa chọn repository, permission, điều kiện bảo mật, cấu hình và bước rollback trong thay đổi vận hành.

## 6. Những kiểm tra đặc biệt cho retention, bảo mật và CI/CD

### Retention không đồng nghĩa xóa là đã giải phóng dung lượng

Đối với artifact dài hạn, nên tách **quy tắc giữ phiên bản** khỏi **cơ chế dọn dữ liệu vật lý**:

- Xác định artifact bất biến cần giữ: release được gắn với production, image digest, dependency của bản build có thể tái lập.
- Xác định đối tượng có thể dọn: snapshot cũ, cache proxy theo chính sách, bản build thử nghiệm đã hết hạn; không dùng cùng một policy cho mọi repository.
- Với Docker, cân nhắc mối quan hệ tag, manifest và layer; xóa một tag không nhất thiết ngay lập tức thu hồi số byte tương ứng.
- Với blob store, việc component bị xóa, blob được đánh dấu xóa và dung lượng vật lý được thu hồi có thể là các bước khác nhau. Kiểm tra cơ chế/tác vụ hỗ trợ **đúng phiên bản**, không mặc định chạy tác vụ dọn tự động trong giờ cao điểm.
- Kiểm tra policy bằng mẫu nhỏ và kế hoạch khôi phục trước khi áp dụng với kho artifact của production.

### Phân quyền theo hành động, không chỉ theo tên kho

Một tài khoản dùng để download dependency thường chỉ cần quyền **browse/read** phù hợp; tài khoản của job publish có thể cần **add/edit** đối với đúng hosted repository. Quyền xóa, thay đổi cấu hình và quản trị blob store nên được tách riêng. Xác minh quyền theo đường đi thực tế: người dùng có thể đọc qua group nhưng CI cần upload trực tiếp vào hosted.

Nếu hệ thống sử dụng LDAP/SSO, content selector, Docker token realm hoặc một cơ chế xác thực mở rộng, hãy xác nhận sự hiện diện và tính khả dụng của chúng trên instance đó. Lỗi `401` khác lỗi `403`: `401` thường chỉ ra xác thực chưa được chấp nhận; `403` thường cho thấy request đã được nhận diện nhưng bị từ chối quyền, tuy nhiên reverse proxy cũng có thể trả những mã này.

### Cấu hình CI/CD cần tách biến môi trường

Một pipeline thường có **hai URL khác nhau**:

```text
NEXUS_READ_MAVEN_URL=https://nexus.example.internal/repository/maven-public/
NEXUS_WRITE_MAVEN_URL=https://nexus.example.internal/repository/maven-releases/
```

`NEXUS_READ_MAVEN_URL` được đưa vào cấu hình mirror/resolver; `NEXUS_WRITE_MAVEN_URL` được dùng làm đích phát hành, với credentials của job publish. Không đưa user/token thật vào Git; giữ credentials trong kho secrets của CI. Với npm, phân biệt URL dùng cho `npm install` và `npm publish`. Với Docker, dùng hostname registry và TLS hợp lệ theo cách Docker client hỗ trợ, có thể khác base URL giao diện Nexus.

Trước khi nâng cấp Nexus, chụp lại các thuộc tính đã xác minh: danh sách repo/type/format, endpoint, cơ chế auth, retention, các task và một tập smoke test download/publish tối thiểu. Sau nâng cấp chạy lại cùng test để nhận biết sự thay đổi của plugin, API hoặc client compatibility.

## 7. Chẩn đoán khi kiểm tra thất bại

| Triệu chứng | Giả thuyết cần kiểm tra | Hành động đề xuất |
|---|---|---|
| Không thấy format khi tạo repository | Chưa có capability, license/plugin khác, tài khoản thiếu quyền | Đối chiếu build/edition, API/tài liệu instance và quyền quản trị |
| Format có nhưng không có loại kho mong muốn | Tổ hợp format/type không khả dụng trong build đang chạy | Chọn luồng phù hợp được hỗ trợ; đừng ép create qua API |
| API repository trả `401` / `403` | Credentials, token, role hoặc proxy | Kiểm tra đăng nhập, privilege và HTTP response từ đúng endpoint |
| API trả `404` | Sai base path, route hoặc endpoint/version | Đối chiếu URL UI, reverse proxy, tài liệu API từ server |
| Upload trả `400`, `405` hoặc `409` | Sai API/format, publish vào group/proxy, policy chống ghi đè, artifact trùng | Kiểm tra đích hosted, layout package, deployment/version policy và quyền |
| npm resolve được public nhưng không thấy package nội bộ | Group members, scope, URL registry hoặc quyền | Kiểm tra `npm config get registry`, `.npmrc`, thứ tự và quyền group |
| Maven thành công dù Nexus không có log truy cập | Maven đang dùng nguồn khác/mirror không khớp | Kiểm tra effective settings và URL trong log dependency resolution |
| Docker login/pull lỗi qua reverse proxy | TLS, hostname/port, Registry V2 route, auth realm/token | Kiểm tra hostname thực, response `/v2/`, cấu hình proxy/connector |
| Proxy cache không lấy artifact mới | Upstream lỗi, cache metadata hoặc negative cache | Kiểm tra remote reachability, cấu hình cache và log request; chỉ làm mới có kiểm soát |
| Sau cleanup dung lượng chưa giảm | Blob chưa được thu hồi vật lý hoặc metric chưa cập nhật | Kiểm tra blob store/tasks/cơ chế compaction của phiên bản đó |
| Sau nâng cấp feature biến mất hoặc hành vi đổi | Thay đổi edition/license, plugin/API hoặc role | So sánh báo cáo trước/sau nâng cấp và release notes đúng build |

Khi xử lý sự cố, ghi đủ **URL request, thời điểm, mã HTTP, repository name, format/type, client version và correlation/log thông tin phù hợp**. Che token, mật khẩu và thông tin nhạy cảm trước khi chia sẻ log.

## 8. Mẫu biên bản kiểm chứng trước khi đưa vào vận hành

Một bản ghi có thể dùng cho một nhóm repository:

| Trường | Giá trị ví dụ |
|---|---|
| Môi trường | `staging` |
| Product/build | Nexus Repository 3.x — **điền số build thực tế** |
| Edition/license | **Điền trạng thái kiểm tra được**, không suy đoán |
| Use case | Maven release và tải dependency |
| Format | `maven2` — `SUPPORTED` |
| Hosted publish | `maven-releases` — `SUPPORTED`, smoke test upload có kiểm soát |
| Group consume | `maven-public` — `SUPPORTED`, dependency resolve qua Nexus |
| Proxy upstream | `maven-central` — xác minh remote URL và cache |
| Privileges | CI publish: quyền ghi hosted; developer: quyền đọc group |
| Retention | Policy đã review, artifact release quan trọng được bảo vệ |
| Backup | Cơ chế và restore test **cần kiểm chứng theo deployment thực tế** |
| Bằng chứng | Ảnh UI đã ẩn bí mật, bản ghi API, log test client, release notes đúng build |
| Người duyệt/ngày | Điền người chịu trách nhiệm và thời điểm kiểm tra |

### Checklist chấp nhận

- [ ] Đã ghi nhận product, build version, edition/license và môi trường thực tế.
- [ ] Đã xác minh format và các repository type khả dụng trên instance, không chỉ dựa vào trí nhớ.
- [ ] Đã liệt kê các kho hiện có và kiểm tra `online`, upstream, thành viên group, blob store.
- [ ] Đã thử đọc artifact bằng **chính package manager** mà đội phát triển/CI sẽ dùng.
- [ ] Đã xác minh điểm publish là hosted phù hợp và kiểm tra quyền ghi với dữ liệu thử.
- [ ] Đã kiểm tra xác thực, TLS/hostname, quyền theo nhóm sử dụng và cách quản lý credentials.
- [ ] Đã xác minh chính sách retention, tác động dung lượng và yêu cầu bảo vệ release.
- [ ] Đã có phương án sao lưu và bài thử khôi phục đúng kiến trúc lưu trữ.
- [ ] Đã lưu bằng chứng kiểm thử và có kế hoạch chạy lại sau mỗi nâng cấp đáng kể.

## 9. Bài thực hành tự kiểm chứng

**Tình huống:** Nhóm phát triển có một ứng dụng Java, một frontend npm và một image Docker cần đưa qua pipeline CI/CD. Công ty muốn dependency được cache tập trung, artifact phát hành chỉ do CI ghi, các bản build tạm được dọn theo chính sách.

**Nhiệm vụ:**

1. Khảo sát build/edition của Nexus đang dùng và liệt kê những tổ hợp format/type hiện có bằng UI; dùng `GET /service/rest/v1/repositories` để đối chiếu các kho đã tạo.
2. Thiết kế hai endpoint logic cho mỗi hệ sinh thái: **đọc** artifact từ nguồn hợp nhất/phù hợp và **ghi** artifact vào hosted repository. Chú thích trường hợp đặc biệt của Docker hostname/connector.
3. Lập ma trận quyền cho developer, job resolve dependency, job publish và tài khoản vận hành. Không cấp quyền xóa cho tài khoản chỉ cần đọc.
4. Chọn một artifact thử trong từng hệ sinh thái; chạy smoke test tải/resolve, ghi kết quả URL và mã lỗi nếu có. Chỉ kiểm thử publish vào repository thử nghiệm được phép.
5. Đề xuất retention riêng cho release, snapshot, cache và image; giải thích cách xác minh việc thu hồi dung lượng blob store theo phiên bản.
6. Điền mẫu biên bản ở mục 8 với trạng thái `SUPPORTED`, `NOT_AVAILABLE`, `NOT_PERMITTED`, `NOT_CONFIGURED` hoặc `NOT_TESTED` và bằng chứng tương ứng.

**Tiêu chí đạt:** Người khác có thể dùng báo cáo của bạn để tái lập các bước kiểm tra và biết rõ **định dạng nào, loại kho nào, tính năng nào đang dùng được trên instance cụ thể**, cũng như điều kiện cần thiết để tích hợp Maven, npm, Docker vào CI/CD.

## Ghi nhớ

Khi vận hành Nexus, **định dạng quyết định giao thức artifact**, **loại repository quyết định cách lưu hoặc truy xuất**, còn **phiên bản, edition/license, plugin, cấu hình và quyền** quyết định những năng lực thực sự hiện hữu. Hãy xác minh từ server đang chạy, đối chiếu API và thử bằng client thật; lưu kết quả thành bằng chứng vận hành để các thay đổi CI/CD, retention, bảo mật, sao lưu và nâng cấp có thể kiểm soát được.
