# Phân biệt định dạng kho với loại hosted, proxy hoặc group

> **Chương:** Mô hình repository  
> **Phạm vi module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành; bao gồm hosted/proxy/group, Maven, npm, Docker registry, chính sách lưu giữ, quyền truy cập, tích hợp CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt hai thuộc tính **định dạng (format)** và **loại repository (type/recipe)** trong Nexus Repository.
2. Giải thích đúng vai trò của `hosted`, `proxy` và `group` mà không nhầm chúng với `maven2`, `npm`, `docker` hay các định dạng gói khác.
3. Thiết kế một bộ repository cơ bản cho Maven, npm và Docker theo nhu cầu **publish artifact nội bộ**, **tải dependency từ upstream** và **cung cấp một endpoint đọc**.
4. Nhận biết ràng buộc về giao thức, URL, thành viên group, quyền truy cập, cache và cách đặt tên.
5. Chẩn đoán các lỗi thường xuất phát từ việc chọn nhầm format hoặc type, đặc biệt trong quy trình CI/CD.

## 1. Hai câu hỏi độc lập khi tạo repository

Trong Sonatype Nexus Repository, một repository được xác định bởi **ít nhất hai chiều khái niệm**:

- **Format — Định dạng kho:** *Artifact/package thuộc hệ sinh thái nào và client dùng giao thức gì để truy cập?* Ví dụ Maven 2, npm, Docker, PyPI, NuGet, Raw.
- **Type — Loại kho:** *Repository này phục vụ vai trò gì trong việc lưu trữ hoặc phân phối artifact?* Ví dụ hosted, proxy hoặc group.

Một cách đọc tên repository là:

> `maven2 (format) + hosted (type) = kho nhận các artifact Maven nội bộ`

Hoặc:

> `npm (format) + proxy (type) = điểm truy cập/cache các package npm từ registry upstream`

**Tên do quản trị viên đặt không quyết định format hoặc type.** Chẳng hạn, đổi tên repository thành `docker-public` không tự biến một Maven repository thành Docker registry. Khi tạo repository trong giao diện Nexus, quản trị viên chọn một công thức (recipe) tương ứng với **cặp format + type** mà phiên bản/edition đang dùng hỗ trợ, rồi đặt tên và cấu hình các tham số.

| Câu hỏi | Thuộc tính cần xem | Ví dụ câu trả lời |
| --- | --- | --- |
| Tôi sẽ publish file JAR/POM bằng Maven `deploy`? | **Format** | `maven2` |
| JAR đó do chính CI của công ty xuất bản? | **Type** | `hosted` |
| Tôi muốn cache package từ npm registry ngoài Internet? | **Format + Type** | `npm` + `proxy` |
| Tôi muốn một URL để pull cả image nội bộ và image từ nguồn upstream? | **Format + Type** | `docker` + `group`, với các thành viên Docker tương thích |
| Tôi có thể để `maven2` và `npm` trong cùng một group không? | **Ràng buộc format** | Không: group tập hợp repository **cùng định dạng**, theo khả năng hỗ trợ của format đó |

**Lưu ý:** Không phải mọi format đều có đầy đủ ba type ở mọi phiên bản Nexus hoặc mọi edition. Bài này tập trung vào bộ ba hosted/proxy/group điển hình của Maven, npm và Docker; khi mở rộng sang format khác, cần kiểm tra các recipe thực sự xuất hiện trong phiên bản Nexus của tổ chức.

## 2. Format là gì? Giao thức và quy tắc của từng hệ sinh thái

**Format** quy định cách client nhận diện gói, truy vấn metadata, đẩy lên và tải xuống các asset. Nó bao gồm quy ước tên, version, cấu trúc đường dẫn, content type và API cần thiết cho package manager tương ứng. Format không đơn thuần là phần mở rộng của tệp.

| Format trong Nexus | Client phổ biến | Đối tượng/định danh thường gặp | Điểm cần nhớ |
| --- | --- | --- | --- |
| **Maven 2 (`maven2`)** | Maven, Gradle | `groupId:artifactId:version`, POM, JAR, WAR | Client cần metadata và bố cục repository Maven; release/snapshot có chính sách riêng |
| **npm (`npm`)** | npm, yarn, pnpm | `@scope/package@version`, tarball và package metadata | Dùng npm registry API, token và thông tin registry; scope là một phần tên package |
| **Docker (`docker`)** | Docker Engine, containerd, các công cụ OCI tương thích | `registry/namespace/image:tag` hoặc digest | Sử dụng Docker Registry HTTP API; cần endpoint registry/connector/reverse proxy thích hợp |
| **PyPI (`pypi`)** | pip, twine | Tên và phiên bản Python distribution | Client làm việc với chỉ mục và cơ chế upload tương ứng |
| **NuGet (`nuget`)** | dotnet/NuGet client | Package ID, version, metadata | Endpoint và hành vi theo giao thức NuGet, phụ thuộc phiên bản được hỗ trợ |
| **Raw (`raw`)** | HTTP client, curl, công cụ nội bộ | Đường dẫn/tên tệp tùy quy ước | Lưu/phân phối tệp phổ thông; **không tự cung cấp** metadata/API Maven, npm hay Docker |

Ví dụ cùng là `inventory-service-2.1.0.jar`:

- Đưa file vào **Raw hosted** qua HTTP thì file có thể tải được bằng URL raw. Nhưng một bản build Maven thông thường **không** vì thế tự resolve được tọa độ `com.example:inventory-service:2.1.0`.
- Publish đúng POM/JAR vào **Maven 2 hosted** theo tọa độ Maven sẽ cho Maven/Gradle truy cập bằng cơ chế repository Maven.
- Muốn deploy container chạy dịch vụ này, cần build image rồi push vào **Docker hosted**, vì Docker client yêu cầu Registry API và manifest/layer chứ không chỉ một file JAR.

Như vậy, **một artifact cụ thể có thể là nội dung của nhiều quy trình phân phối khác nhau**, nhưng repository format phải khớp công cụ tiêu thụ.

### Phân biệt format với loại file và blob store

Ba khái niệm dễ nhầm:

| Khái niệm | Nó trả lời câu hỏi nào? | Ví dụ |
| --- | --- | --- |
| **File/artifact** | Đầu ra thực tế là gì? | `.jar`, `.tgz`, image manifest/layer |
| **Repository format** | Client và Nexus giao tiếp theo giao thức/package metadata nào? | Maven 2, npm, Docker |
| **Blob store/storage backend** | Dữ liệu nhị phân của repository nằm ở đâu? | Blob store dạng file hoặc backend được cấu hình/hỗ trợ |

Một blob store có thể lưu nội dung của nhiều repository theo cấu hình; điều đó **không** làm các repository có chung format. Ngược lại, hai repository `maven2` cùng format có thể dùng blob store khác nhau theo chiến lược dung lượng và quản trị.

## 3. Type là gì? Hosted, proxy và group

Sau khi xác định format, cần chọn **vai trò** của repository.

### 3.1. Hosted: nơi công ty tự publish artifact

**Hosted repository** giữ các artifact do đội ngũ hoặc pipeline chủ động xuất bản. Tùy format và cấu hình, CI thực hiện Maven deploy, npm publish hoặc Docker push tới một hosted repository thích hợp.

Ví dụ:

- `maven-releases`: chứa artifact Maven phiên bản release, như `1.2.3`.
- `maven-snapshots`: chứa artifact Maven phiên bản `1.2.4-SNAPSHOT`.
- `npm-internal`: chứa package npm do nhóm phát triển.
- `docker-internal`: chứa image container do CI tạo.

Đọc và ghi đều có thể thực hiện qua hosted **nếu user/service account có quyền phù hợp**. Việc chọn hosted không tự làm tài khoản có quyền publish. Cần đặt đúng chính sách release/snapshot, kiểm soát ghi đè và quy tắc lưu giữ.

### 3.2. Proxy: đại diện cho registry upstream và cache nội dung

**Proxy repository** trỏ tới một **remote/upstream registry** cùng format. Client truy cập Nexus; Nexus lấy hoặc kiểm tra dữ liệu ở upstream theo chính sách cache, rồi cung cấp cho client.

Ví dụ:

- `maven-central-proxy` trỏ tới Maven Central.
- `npmjs-proxy` trỏ tới registry npm công cộng.
- `dockerhub-proxy` trỏ tới nguồn Docker registry được cho phép.

Tác dụng thường thấy là tập trung outbound access, giảm tải lặp lại, giúp quản trị cấu hình registry và cải thiện thời gian tải khi cache hợp lệ.

**Proxy là nguồn đọc qua upstream; không phải nơi CI đẩy artifact nội bộ.** Nội dung cache có thể hết hạn, bị cleanup hoặc chưa từng được tải. Proxy **không đảm bảo** rằng mọi dependency vẫn sẵn có khi Internet mất. Metadata cache, negative cache và việc xác minh upstream có thể khiến một package vừa xuất hiện ở remote chưa thấy ngay trong Nexus; cần xử lý theo TTL/cache policy khi phù hợp.

### 3.3. Group: cung cấp một điểm đọc cho nhiều repository

**Group repository** gom các repository thành viên **cùng format** thành một endpoint phục vụ yêu cầu đọc.

Ví dụ group `maven-public` có:

1. `maven-releases` (hosted)
2. `maven-snapshots` (hosted)
3. `maven-central-proxy` (proxy)

Khi Maven yêu cầu dependency, client gửi request đến URL của `maven-public`; Nexus tìm trong các thành viên theo cơ chế phân giải của group. Nhờ vậy developer/CI không phải khai báo ba URL ở mỗi dự án.

Một group npm tương tự có thể gồm `npm-internal` và `npmjs-proxy`. Group Docker có thể gom Docker hosted và Docker proxy để client pull image từ một registry endpoint được cấu hình thích hợp.

**Nguyên tắc vận hành điển hình:** developer/CI dùng **group để đọc**; pipeline **publish tới hosted đúng đích**. Không mặc định group hỗ trợ publish/forward push. Nếu sản phẩm hoặc phiên bản có cơ chế ghi đặc biệt thì cần xác minh tài liệu và cấu hình riêng.

### 3.4. Nhìn cùng một định dạng dưới ba vai trò

| Type | Dữ liệu xuất phát từ đâu? | Client thường làm gì? | Ví dụ format Maven 2 |
| --- | --- | --- | --- |
| **Hosted** | Pipeline hoặc người được phép publish lên Nexus | Upload/deploy và download | CI đưa `library:1.0.0` vào `maven-releases` |
| **Proxy** | Registry upstream; Nexus cache theo chính sách | Download/resolve từ nguồn ngoài | Maven tải `junit` qua `maven-central-proxy` |
| **Group** | Tổng hợp các hosted/proxy thành viên | Download/resolve qua URL chung | Maven lấy cả gói nội bộ và công cộng từ `maven-public` |

~~~mermaid
flowchart LR
    CI["CI build / publish"] -->|ghi artifact nội bộ| H["Maven hosted"]
    U["Maven Central"] -->|upstream| P["Maven proxy"]
    H --> G["Maven group"]
    P --> G
    D["Developer / CI consumer"] -->|đọc dependency| G
    subgraph N["Nexus Repository (cùng format Maven 2)"]
        H
        P
        G
    end
~~~

Mũi tên group đến thành viên trong sơ đồ biểu diễn **nguồn cung cấp nội dung** của group. Nó không có nghĩa group sao chép vĩnh viễn mọi artifact vào một repository hosted mới.

## 4. Ma trận hai chiều: format × type

Hãy xem **format là hàng** và **type là cột**. Mỗi ô biểu diễn một repository có trách nhiệm rõ ràng.

| Format | Hosted — publish nội bộ | Proxy — truy cập upstream | Group — endpoint đọc hợp nhất |
| --- | --- | --- | --- |
| **Maven 2** | `maven-releases`, `maven-snapshots` | `maven-central-proxy` | `maven-public` |
| **npm** | `npm-internal` | `npmjs-proxy` | `npm-all` |
| **Docker** | `docker-internal` | `dockerhub-proxy` | `docker-all` |

Đây là **tên minh họa**, không phải repository Nexus tạo sẵn hay bắt buộc. Việc có thể tạo từng ô phụ thuộc recipe được sản phẩm hỗ trợ, cấu hình và chính sách tổ chức.

Một môi trường có thể dùng:

- Ba repository `maven2` nhưng khác type.
- Hai repository đều là `hosted` nhưng khác format (`npm` và `docker`).
- Nhiều hosted Maven cho release, snapshot hoặc các team khác nhau.
- Một group chỉ gồm các repository đọc cần thiết; không bắt buộc mọi hosted/proxy đều phải tham gia.

**Hai mệnh đề không được nhầm:**

1. **Cùng format không đồng nghĩa cùng type.** `maven-releases` hosted và `maven-central-proxy` proxy đều là Maven 2.
2. **Cùng type không đồng nghĩa cùng format.** `npm-internal` hosted và `docker-internal` hosted phục vụ hai giao thức client khác nhau.

### Mỗi repository có URL và chính sách riêng

Với Maven hoặc npm, URL thường có dạng:

~~~text
https://nexus.example.com/repository/maven-public/
https://nexus.example.com/repository/maven-releases/
https://nexus.example.com/repository/npm-all/
https://nexus.example.com/repository/npm-internal/
~~~

Những URL này chỉ là ví dụ về **repository path** khi Nexus được công bố dưới một hostname. Không dùng URL `.../repository/maven-public/` làm Docker registry endpoint chỉ vì cả hai nằm trên cùng máy Nexus.

Với Docker, client thường cần địa chỉ registry theo hostname/port hoặc route reverse proxy đã cấu hình riêng, chẳng hạn:

~~~text
registry.example.com/team/inventory-api:2.1.0
~~~

Nexus Docker hosted, proxy và group có thể có connector/port/virtual host khác nhau. TLS, reverse proxy, Docker Bearer Token Realm/quyền và lựa chọn endpoint phải được kiểm tra với cấu hình thực tế.

## 5. Thiết kế đường đi của artifact: ba kịch bản

### 5.1. Maven: release nội bộ, dependency công cộng

**Yêu cầu:** CI build thư viện `com.example:pricing-core:2.3.0`; các dự án sử dụng nó và thư viện từ Maven Central.

**Thiết kế:**

| Mục đích | Repository | Format | Type |
| --- | --- | --- | --- |
| CI upload `pricing-core:2.3.0` | `maven-releases` | Maven 2 | Hosted |
| CI upload `2.4.0-SNAPSHOT` | `maven-snapshots` | Maven 2 | Hosted |
| Nexus lấy dependency công cộng | `maven-central-proxy` | Maven 2 | Proxy |
| Build client dùng một URL chung | `maven-public` | Maven 2 | Group |

Trong `pom.xml`, `distributionManagement` của dự án có thể trỏ về hai hosted repository:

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

Ví dụ `settings.xml` trên client có mirror để resolve dependency qua group:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

ID server dùng để xác thực publish cần được cấu hình tương ứng trong `settings.xml` của CI, với secret từ môi trường an toàn; không đặt password/token trong `pom.xml` đưa lên Git.

**Điểm phân biệt:** `distributionManagement` xác định **hosted upload target**; `mirror` giúp resolve dependency qua **group read endpoint**. Nếu trỏ lệnh Maven deploy vào `maven-public`, có thể gặp lỗi do group không phải đích publish.

### 5.2. npm: dùng group để cài, hosted để publish

**Yêu cầu:** Frontend cài package công cộng và nội bộ `@acme/ui-kit@1.6.0`.

- `npm-internal` (**npm hosted**) lưu package nội bộ do CI publish.
- `npmjs-proxy` (**npm proxy**) kết nối upstream được duyệt.
- `npm-all` (**npm group**) là endpoint thường dùng khi `npm ci`.

Ví dụ:

~~~bash
npm ci --registry=https://nexus.example.com/repository/npm-all/
npm publish --registry=https://nexus.example.com/repository/npm-internal/
~~~

Hai lệnh cùng dùng **npm format** nhưng khác **repository type/endpoint**. Cần thiết lập authentication/token phù hợp cho hosted, bảo vệ token trong secret của CI, và kiểm tra cấu hình `.npmrc`/lockfile. Một package-lock có URL registry được khóa có thể ảnh hưởng việc tải dù `--registry` đã thay đổi.

Nhầm lẫn thường thấy: tạo một Maven hosted tên `npm-internal`, rồi cấu hình npm publish vào đó. Tên không thể làm Maven endpoint hiểu npm registry protocol.

### 5.3. Docker: hosted registry để push image, group để pull

**Yêu cầu:** CI build image `inventory-api:2.1.0`; production cần pull chính image đã kiểm thử.

- `docker-internal` (**Docker hosted**) nhận image push từ CI.
- `dockerhub-proxy` (**Docker proxy**) cung cấp image upstream theo cấu hình.
- `docker-all` (**Docker group**) tạo endpoint pull chung nếu tổ chức có nhu cầu.

Ví dụ **giả sử** Docker hosted đã được công bố qua `docker-push.example.com`, còn group qua `docker-pull.example.com` (hai host đều là địa chỉ được reverse proxy/connector trỏ đúng):

~~~bash
docker build -t inventory-api:2.1.0 .
docker tag inventory-api:2.1.0 docker-push.example.com/team/inventory-api:2.1.0
docker login docker-push.example.com
docker push docker-push.example.com/team/inventory-api:2.1.0

docker login docker-pull.example.com
docker pull docker-pull.example.com/team/inventory-api:2.1.0
~~~

Các tên miền và đường dẫn trong ví dụ **chưa phải cấu hình chạy được** nếu thiếu DNS, HTTPS, connector/reverse proxy và cơ chế xác thực thực tế. Nếu không có group Docker, CD có thể pull trực tiếp từ hosted registry.

**Tag không phải cam kết bất biến** nếu chính sách cho phép đổi tag: CI/CD nên lưu digest sau push và ưu tiên triển khai bằng `image@sha256:...` khi cần ghim chính xác nội dung. Đây là vấn đề định danh artifact, độc lập với lựa chọn hosted/proxy/group.

## 6. Quy tắc chọn đúng format và type

Có thể đặt hai câu hỏi liên tiếp:

~~~mermaid
flowchart TD
    A["Client là gì?"] --> B{"Giao thức nào?"}
    B -->|Maven / Gradle| M["Format Maven 2"]
    B -->|npm / pnpm| N["Format npm"]
    B -->|Docker / OCI client| D["Format Docker"]
    B -->|HTTP file đơn giản| R["Format Raw nếu phù hợp"]
    M --> T{"Nhu cầu truy cập?"}
    N --> T
    D --> T
    R --> T
    T -->|Publish nội bộ| H["Chọn hosted nếu format hỗ trợ"]
    T -->|Tải/cache từ upstream| P["Chọn proxy nếu format hỗ trợ"]
    T -->|Một URL đọc nhiều nguồn| G["Chọn group nếu format hỗ trợ"]
~~~

**Cách dùng khi thiết kế thực tế:**

1. Xác định **client và protocol**: Maven deploy/resolve, npm install/publish hay Docker pull/push?
2. Xác định **nguồn artifact**: do CI của đội tạo ra hay tải từ registry upstream?
3. Xác định **mục đích endpoint**: upload, proxy remote hay aggregate read?
4. Chọn recipe `format + type` tương ứng trong phiên bản Nexus thực tế.
5. Đặt tên repository có quy ước rõ ràng, ví dụ `<format>-<purpose>-<type>`, nhưng **xác nhận recipe trong cấu hình**.
6. Thiết lập URL upstream, blob store, thành viên group, policy version và quyền theo đúng vai trò.
7. Kiểm tra bằng client thật: `mvn deploy`/`mvn dependency:resolve`, `npm publish`/`npm ci`, `docker push`/`docker pull`.

### Bảng quyết định ngắn

| Nhu cầu | Chọn gì? | Cần tránh |
| --- | --- | --- |
| Lưu JAR release do CI tạo | `maven2` + `hosted` | Publish vào Maven proxy |
| Cache Maven Central | `maven2` + `proxy` | Nhập URL upstream npm vào Maven proxy |
| Developer đọc JAR nội bộ và dependency public | `maven2` + `group` | Trộn `maven2` với `npm` trong group |
| Công bố package npm nội bộ | `npm` + `hosted` | Tưởng hosted Maven nhận được `npm publish` |
| Cache Docker Hub theo cấu hình doanh nghiệp | `docker` + `proxy` | Trỏ Docker client vào URL Maven |
| Pull image nội bộ và upstream từ endpoint chung | `docker` + `group` | Dùng group làm đích push mặc định |
| Lưu tệp zip/tar để HTTP download, không cần package metadata | `raw` + loại được phiên bản hỗ trợ | Mong Raw tự mô phỏng npm/Maven/Docker API |

## 7. Những thuộc tính không được đánh đồng với format và type

Format và type giúp quyết định **cách client giao tiếp và nguồn dữ liệu**. Chúng không tự giải quyết các chính sách vận hành dưới đây.

### 7.1. Quyền truy cập và xác thực

- Tài khoản developer/CD thường cần **read** ở endpoint đọc tương ứng.
- Tài khoản CI publish cần quyền **ghi** vào đúng hosted repository, không phải quyền quản trị toàn bộ Nexus.
- Tài khoản cấu hình proxy/group cần quyền quản lý theo vai trò quản trị.
- Docker cần phối hợp xác thực client với Docker registry endpoint; npm và Maven cũng cần token/credentials theo từng client.
- Việc một repository là hosted không tự có nghĩa public hoặc private; quyền truy cập được quyết định bởi role/privilege, cơ chế anonymous access, reverse proxy và chính sách tổ chức.

### 7.2. Blob store, quota và cleanup

- **Blob store** quyết định dữ liệu nằm ở backend nào; các repository có thể có phân bổ khác nhau.
- **Cleanup policy** quyết định cách xác định và dọn nội dung cũ theo tính năng được hỗ trợ; nó không định nghĩa format hoặc type.
- Proxy có cache policy và có thể cần cleanup; hosted giữ artifact do tổ chức publish và thường yêu cầu retention riêng.
- Maven snapshot có thể xóa theo vòng đời ngắn hơn release; Docker image có thể có tag/digest đang được production dùng; npm release có thể đang là dependency của ứng dụng khác.

Không xóa artifact chỉ vì nghĩ repository là proxy hay snapshot. Cần kiểm tra dependency, phiên bản đang chạy, khả năng rollback và quy trình cleanup của chính tổ chức.

### 7.3. Release, snapshot, tag và version

`release`/`snapshot` thường là **chính sách version** trong Maven hosted, không phải một loại repository thứ tư ngang hàng với hosted/proxy/group.

- `maven-releases` và `maven-snapshots` đều có thể là **Maven 2 hosted**, chỉ khác chính sách version.
- Một repository npm hosted có thể chứa nhiều phiên bản package tuân theo quy tắc publish/npm.
- Docker hosted có thể chứa nhiều tag và image digest; tag và digest không phải type repository.

### 7.4. Backup và di chuyển dữ liệu

Nexus cần giữ **metadata/cơ sở dữ liệu** và **nội dung blob** nhất quán. Có thể dùng nhiều hosted, proxy và group nhưng lưu trữ dữ liệu ở một hoặc nhiều backend; thay đổi type/format không tự tạo backup. Khi khôi phục cần kế hoạch phù hợp với phiên bản Nexus, vị trí blob store và database.

Việc **chuyển một repository từ Maven sang npm hoặc từ proxy sang hosted** không nên được hiểu là đổi tên repository. Khi phải thay cấu trúc, thường cần tạo repository đích đúng recipe, cập nhật URL trong các client, chuyển/publish dữ liệu theo quy trình được hỗ trợ và kiểm thử trước khi dừng endpoint cũ.

## 8. Các lỗi thiết kế và cách chẩn đoán

| Biểu hiện | Khả năng nhầm lẫn | Kiểm tra trước |
| --- | --- | --- |
| `npm publish` thất bại dù URL có chữ `npm` | Tên repository đúng ý nhưng format không phải npm, hoặc đích là group/proxy | Kiểm tra recipe `npm + hosted`, URL và quyền publish |
| Maven tải JAR không được dù file tồn tại trong Raw | Nhầm tệp `.jar` với Maven repository format | Kiểm tra POM, tọa độ `groupId:artifactId:version`, layout và `maven2` repository |
| Maven `deploy` vào `maven-public` bị lỗi | Group dùng để đọc | Trỏ `distributionManagement` sang hosted phù hợp |
| Dependency công cộng trả `404` qua group | Proxy upstream sai, group thiếu member, negative cache hoặc sai tọa độ | Kiểm tra từng member, remote URL, cache policy và log |
| Nhận package ngoài ý muốn khi group có tên/version trùng | Nguồn group trùng tọa độ; thứ tự/logic resolve ảnh hưởng kết quả | Kiểm tra thứ tự member, chính sách xuất bản và nguồn từng artifact |
| Docker client báo lỗi registry API/TLS | Dùng sai endpoint Docker hoặc proxy không chuyển tiếp đúng request | Kiểm tra Docker connector/virtual host, TLS, `/v2/`, authentication |
| `401 Unauthorized` hoặc `403 Forbidden` | Thiếu xác thực hoặc quyền tương ứng | Kiểm tra realm, token, role/privilege và log; không đổi format để chữa lỗi quyền |
| Sau khi tạo proxy mới vẫn truy cập registry ngoài trực tiếp | Client vẫn cấu hình URL upstream cũ | Kiểm tra Maven `settings.xml`, `.npmrc`, Docker registry config và proxy URL |
| CI publish thành công nhưng CD kéo bản khác | Version/tag bị ghi đè, endpoint đọc khác hoặc group resolve nguồn khác | Kiểm tra tọa độ, checksum/digest, hosted source và bản được deploy |

**Hướng xử lý theo thứ tự:** ghi nhận lệnh và URL client thực sự gọi → kiểm tra format → kiểm tra type → kiểm tra thành viên/upstream/connector → kiểm tra quyền → kiểm tra version, metadata/cache → đọc log rồi thử lại. Việc đổi ngẫu nhiên URI hoặc cấp quyền quản trị cho CI có thể che nguyên nhân và tạo rủi ro.

## 9. Bài thực hành thiết kế repository cho một hệ thống CI/CD

**Bối cảnh:** Công ty vận hành ba nhóm sản phẩm:

- Backend Java đóng gói Maven JAR, sử dụng dependency từ Maven Central.
- Frontend Node.js dùng package npm công cộng và package nội bộ `@example/design-system`.
- Dịch vụ triển khai bằng Docker image, đôi khi dựa trên base image từ registry công cộng.

Yêu cầu: CI có thể publish artifact nội bộ; developer và CD chỉ cần đọc; dependency công cộng đi qua Nexus khi có thể; release phải có khả năng truy vết.

### Nhiệm vụ A — điền format và type

Chọn một repository phù hợp cho mỗi mục:

| Nhu cầu | Format | Type |
| --- | --- | --- |
| CI upload `backend-core:1.8.0` dạng Maven | ? | ? |
| CI tải dependency từ Maven Central qua Nexus | ? | ? |
| Developer dùng một URL cho Maven nội bộ và công cộng | ? | ? |
| Frontend CI publish `@example/design-system@3.0.0` | ? | ? |
| Build frontend cài npm packages qua endpoint hợp nhất | ? | ? |
| CI push Docker image nội bộ | ? | ? |
| CD pull Docker image từ hosted/proxy qua endpoint chung | ? | ? |

### Nhiệm vụ B — sơ đồ đường đi

Vẽ ba luồng ngắn, mỗi luồng gồm **client → endpoint đọc hoặc đích publish → nguồn thực tế**:

1. Maven deploy `backend-core:1.8.0`.
2. npm install một package công cộng từ group.
3. Docker pull một image nội bộ qua group Docker (nếu tổ chức cấu hình group).

Với mỗi luồng, chỉ rõ bước nào gọi upstream; tránh nhầm rằng group tự là một registry độc lập chứa bản sao vĩnh viễn của mọi gói.

### Nhiệm vụ C — phân quyền và kiểm tra

Xác định ai được **read**, ai được **publish** và ai được **admin**. Chọn một artifact thử nghiệm cho mỗi format; thực hiện upload, download, so sánh checksum/digest và kiểm tra CI/CD dùng đúng endpoint. Ghi nhận `repository name`, `format`, `type`, `URL`, `upstream/group members`, `blob store` và chính sách giữ lại.

### Gợi ý đáp án cho nhiệm vụ A

| Nhu cầu | Format + type đề xuất |
| --- | --- |
| Maven internal publish | `maven2 + hosted` |
| Maven Central through Nexus | `maven2 + proxy` |
| Maven one read endpoint | `maven2 + group` |
| npm internal publish | `npm + hosted` |
| npm consolidated download | `npm + group` (thường gồm npm hosted và npm proxy) |
| Docker internal push | `docker + hosted` |
| Docker consolidated pull | `docker + group` (nếu được hỗ trợ/cấu hình) |

## 10. Câu hỏi tự kiểm tra

1. Một repository tên `npm-proxy` nhưng được tạo từ recipe `maven2 (proxy)` có thể làm npm registry chuẩn không? Vì sao?
2. Group repository có thể gồm một Maven hosted và một npm proxy không?
3. Khác biệt giữa dùng một `maven2 hosted` để publish và dùng `maven2 group` để resolve dependency là gì?
4. Vì sao `maven-releases` và `maven-snapshots` là ví dụ phân chia **chính sách phiên bản** thay vì một cặp format/type mới?
5. Vì sao cache proxy còn dữ liệu không đồng nghĩa mọi artifact public đều sẵn sàng khi mất kết nối upstream?
6. Vì sao Docker registry thường phải thiết lập endpoint/connector hoặc reverse proxy riêng thay vì dùng ngay URL Maven?
7. Nếu thấy `401` khi CI publish, có nên lập tức tạo repository khác type không? Cần kiểm tra gì?
8. Một blob store có thể là nơi đặt dữ liệu của nhiều repository; liệu điều đó có nghĩa các repository dùng chung giao thức package không?

## 11. Ghi nhớ

**Format trả lời “gói thuộc hệ sinh thái/giao thức nào?”; type trả lời “repository phục vụ vai trò gì?”** Trong Nexus Repository, đây là hai thuộc tính khác nhau, phối hợp để tạo endpoint đúng chức năng:

- **Maven 2 / npm / Docker** là các **format**; client phải nói đúng giao thức và tuân thủ metadata tương ứng.
- **Hosted / proxy / group** là các **type**: lưu artifact do đội publish, truy cập/cache upstream, hoặc hợp nhất các nguồn đọc cùng format.
- Pipeline thường **publish vào hosted** và **đọc từ group**; proxy đại diện upstream. Không trộn repository khác format trong cùng group.
- **Tên, URL, quyền, blob store, cleanup và chính sách version** là các cấu hình bổ sung; chúng không làm một repository đổi format hay type.
- Khi gặp lỗi, hãy kiểm tra riêng hai chiều này trước khi xử lý cache, xác thực, metadata hay sự cố CI/CD.
