# Đọc luồng tải xuống qua proxy và luồng xuất bản vào hosted

## 1. Mục tiêu và bối cảnh kiến trúc

Trong chuỗi build và phát hành, Nexus Repository thường đảm nhận hai luồng dữ liệu có chiều ngược nhau:

- **Luồng tiêu thụ (download/resolve):** developer hoặc CI yêu cầu dependency; Nexus **proxy** tìm trong cache và khi cần sẽ truy vấn **upstream** như Maven Central, npm registry hoặc container registry.
- **Luồng sản xuất (publish/deploy/push):** pipeline tạo artifact rồi **ghi vào hosted repository** để các nhóm hoặc môi trường khác sử dụng.

Hai luồng có thể dùng cùng hệ thống Nexus, nhưng khác **đích truy cập, quyền, thao tác dữ liệu, điểm lỗi và cách kiểm chứng**. Hiểu được chúng giúp vận hành hosted/proxy/group repository, Maven, npm và Docker registry; thiết kế CI/CD, retention, kiểm soát truy cập, sao lưu và xử lý sự cố.

Sau bài này, bạn có thể đọc một sơ đồ hoặc log request để trả lời: request đến repository nào, có đi ra upstream không, bytes và metadata được lưu ở đâu, khi nào client nhận kết quả, điều kiện nào khiến publish bị từ chối, và cần kiểm tra gì khi build lỗi.

### 1.1. Bản đồ các thành phần

| Thành phần | Vai trò khi đọc dữ liệu | Vai trò khi ghi dữ liệu |
|---|---|---|
| **Client** | Maven, npm, Docker CLI hoặc CI agent yêu cầu package/image | Pipeline hoặc tài khoản publisher gửi artifact mới |
| **Group repository** | Cấp một endpoint đọc chung; tìm artifact qua danh sách member theo thứ tự/cơ chế hỗ trợ của format | Không phải đích publish trực tiếp |
| **Proxy repository** | Đại diện một upstream; trả asset đã cache hoặc lấy asset từ remote rồi lưu cache | Không phải nơi pipeline publish bản build nội bộ |
| **Hosted repository** | Phục vụ artifact mà tổ chức đã lưu hoặc phát hành | Nhận upload/publish/push khi quyền và quy tắc repository cho phép |
| **Metadata và blob storage** | Tra cứu thành phần/asset và đọc nội dung file | Ghi metadata, nội dung và liên kết cần thiết để phục vụ tải sau đó |
| **AuthN/AuthZ, policy** | Kiểm tra quyền đọc; các tích hợp bảo mật có thể đánh giá request tới proxy | Kiểm tra quyền ghi và ràng buộc định dạng, version, redeploy |

Trong Nexus, một **component** đại diện cho một đơn vị phần mềm theo package format (ví dụ package Maven với group/artifact/version), còn **asset** là một file hoặc đối tượng được repository quản lý (chẳng hạn `.pom`, `.jar`, file metadata hoặc npm tarball). Nhiều asset có thể thuộc cùng một component. Thông thường, Nexus quản lý **metadata/index trong cơ sở dữ liệu** và **nội dung nhị phân trong blob store**; chi tiết cách triển khai và bố trí dữ liệu phụ thuộc phiên bản/định dạng.

Ví dụ sơ đồ logic:

~~~mermaid
flowchart LR
    subgraph Consumer["Luồng đọc"]
      C["Developer / CI"] --> G["Group (tuỳ chọn)"]
      G --> P["Proxy"]
      G --> H["Hosted"]
      P <--> U["Upstream công cộng"]
    end
    subgraph Publisher["Luồng ghi"]
      B["Build / CI publisher"] --> H
    end
    P <--> S["Metadata và blob store"]
    H <--> S
~~~

> **Điểm mấu chốt:** Một request tải thư viện qua **group** có thể được phục vụ bởi **hosted** hoặc **proxy** tùy thành viên và thứ tự cấu hình. Ngược lại, một lệnh **publish** phải nhắm đến **hosted** phù hợp; không nên trỏ lệnh publish vào endpoint group hoặc proxy.

## 2. Luồng tải xuống qua proxy: đọc từng bước

Giả sử Maven cần tải dependency `org.slf4j:slf4j-api:2.0.13`. Cấu hình của tổ chức:

- `maven-public`: group dành cho client.
- `maven-releases`: hosted chứa thư viện do tổ chức phát hành.
- `maven-central-proxy`: proxy trỏ tới Maven Central.
- Group `maven-public` có các member hosted và proxy theo thứ tự được quản trị viên xác định.

Client yêu cầu một đường dẫn asset kiểu Maven:

~~~http
GET /repository/maven-public/org/slf4j/slf4j-api/2.0.13/slf4j-api-2.0.13.pom HTTP/1.1
Host: nexus.example.org
~~~

Đây là **URL minh họa**. Một lệnh Maven có thể tạo thêm nhiều request khác như `.jar`, checksum, metadata hoặc plugin.

### 2.1. Sơ đồ tuần tự: cache hit và cache miss

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Maven / CI
    participant G as Nexus group
    participant P as Nexus proxy
    participant M as Metadata / blob store
    participant U as Maven Central (upstream)

    C->>G: GET artifact / metadata
    G->>P: Resolve qua member phù hợp
    P->>M: Tra metadata và cache
    alt Cache hit, bản lưu có thể phục vụ
        M-->>P: Dữ liệu asset
        P-->>G: Nội dung trong cache
        G-->>C: 200 + nội dung
    else Cache miss hoặc cần kiểm tra upstream
        P->>U: Yêu cầu asset / kiểm tra metadata
        alt Upstream có nội dung
            U-->>P: Asset + thông tin phản hồi
            P->>M: Ghi cache / cập nhật metadata
            P-->>G: Dữ liệu asset
            G-->>C: 200 + nội dung
        else Upstream không có hoặc gặp lỗi
            U-->>P: 404 / lỗi upstream
            P-->>G: Kết quả lỗi phù hợp
            G-->>C: Không lấy được asset
        end
    end
~~~

Sơ đồ thể hiện luồng **logic**. Hệ thống có thể tải theo luồng (streaming) và xử lý cache/metadata theo nhiều bước nội bộ; không nên hiểu rằng Nexus bắt buộc phải tải xong toàn bộ file mới bắt đầu gửi byte đầu tiên cho client.

### 2.2. Đọc từng giai đoạn của request

**Bước 1 — Client truy cập Nexus.** Maven xác định registry/repository từ `settings.xml`, `pom.xml` hoặc cấu hình build. Từ góc nhìn Maven, URL `maven-public` là nơi cung cấp dependency; client không cần biết Nexus đang truy vấn hosted hay upstream.

**Bước 2 — Xác thực và định tuyến.** Nếu endpoint yêu cầu đăng nhập, Nexus xác thực tài khoản/token, kiểm tra quyền đọc và định tuyến request tới group. Group kiểm tra member phù hợp với định dạng/cấu hình. Nếu hosted đã cung cấp asset và được ưu tiên, request có thể kết thúc tại hosted mà **không đi qua proxy**.

**Bước 3 — Proxy kiểm tra cache.** Nếu request đến proxy, Nexus tra cứu xem đã có asset phù hợp chưa và trạng thái cache/metadata có cho phép trả ngay không. **Cache hit** tiết kiệm truy cập upstream; **cache miss** có thể phát sinh truy vấn mạng.

**Bước 4 — Proxy trao đổi với upstream.** Nexus truy cập upstream đã cấu hình, có thể dùng credential riêng cho upstream. Credential dùng bởi **client → Nexus** và **Nexus → upstream** là hai quan hệ độc lập. Nhiều loại metadata có thời gian kiểm tra lại; không phải mọi lần client gọi Nexus đều tạo request HTTP đến upstream.

**Bước 5 — Nhận, lưu, phản hồi.** Với nội dung hợp lệ, proxy cập nhật metadata và cache, rồi trả dữ liệu cho client. Request khác về cùng asset có thể dùng bản cache. Chính sách kiểm soát đầu vào (nếu tích hợp Repository Firewall) có thể can thiệp vào các thành phần mới được tải qua proxy.

**Bước 6 — Client tiếp tục build.** Maven có cache riêng tại `~/.m2/repository`; npm cũng có cache client. Vì vậy việc chạy lại build mà không thấy request mới trên Nexus **không chứng minh** cache Nexus đã hoạt động hay chưa: có thể client đã dùng cache cục bộ.

### 2.3. Phân biệt bốn trạng thái dữ liệu

| Trạng thái | Client nhận gì? | Có truy cập upstream? | Ý nghĩa vận hành |
|---|---|---|---|
| Asset tồn tại trong **hosted member** và được group chọn | Artifact nội bộ | Không | Thành phần được phục vụ từ hosted |
| Proxy có **positive cache** còn dùng được | Asset đã cache | Thường không cần tải lại nội dung; metadata có thể được kiểm tra theo chính sách | Tốc độ nhanh, giảm phụ thuộc mạng bên ngoài |
| Proxy **cache miss** | Thành công sau khi fetch hoặc lỗi từ upstream | Có thể có | Phụ thuộc upstream, DNS, TLS, rate limit và firewall mạng |
| Proxy có **negative cache** cho kết quả không tồn tại | Có thể trả “không tìm thấy” trước khi thử upstream lại | Thường không trong thời hạn cache âm | Package mới xuất hiện upstream nhưng client còn gặp 404 cho đến khi cache âm hết hạn/được xử lý |

**Positive cache** là nội dung/metadata đã lấy được; **negative cache** lưu kết quả truy vấn không tồn tại trong khoảng thời gian cấu hình, tránh hỏi upstream lặp lại. Các tùy chọn như *maximum component age*, *maximum metadata age* và *negative cache TTL* có ngữ nghĩa khác nhau tùy định dạng/phiên bản. Không suy rằng “cache TTL hết” đồng nghĩa Nexus sẽ tự xóa ngay artifact đã tải xuống.

**Lưu ý với lỗi mạng:** khi upstream chậm hoặc mất kết nối, một số nội dung đã cache vẫn có thể phục vụ được. Hành vi cụ thể tùy dạng request, trạng thái metadata/cache và phiên bản Nexus; không thể kết luận mọi cache hit đều thành công nếu upstream offline.

## 3. Luồng publish vào hosted: ghi từng bước

Ngược chiều với tải thư viện, luồng này bắt đầu từ **artifact do pipeline đã tạo**: JAR, package npm hoặc image Docker. Tổ chức cần ghi vào hosted để phát hành theo version và dùng lại khi triển khai.

Ví dụ Maven:

~~~text
Mã nguồn -> compile -> test -> package -> artifact
                                     |
                                     v
                             Maven deploy
                                     |
                                     v
                   Nexus hosted: maven-releases
                                     |
                                     v
                   Client/CD tải lại cùng version
~~~

### 3.1. Sơ đồ tuần tự của publish

~~~mermaid
sequenceDiagram
    autonumber
    participant CI as CI / publisher
    participant N as Nexus hosted
    participant A as AuthN / AuthZ
    participant S as Metadata / blob store
    participant CD as Client / CD

    CI->>CI: Build, test và đóng gói
    CI->>N: Gửi artifact + metadata + credentials
    N->>A: Xác thực và kiểm tra quyền ghi
    alt Không có quyền hoặc không hợp lệ
        A-->>N: Từ chối
        N-->>CI: 401 / 403 / lỗi validation
    else Hợp lệ
        A-->>N: Cho phép
        N->>N: Kiểm tra định dạng, version, redeploy policy
        alt Trùng version bị cấm ghi đè
            N-->>CI: Lỗi conflict / invalid deploy
        else Được phép publish
            N->>S: Lưu nội dung và metadata
            S-->>N: Xác nhận ghi
            N-->>CI: Kết quả thành công
            CD->>N: GET artifact theo version
            N->>S: Đọc file đã xuất bản
            S-->>N: Nội dung
            N-->>CD: Artifact
        end
    end
~~~

Điểm kiểm soát đáng chú ý:

1. **Xác thực:** publisher cung cấp credential/token qua secret của CI, không ghi trực tiếp vào source.
2. **Quyền ghi:** repository hosted đích phải cấp quyền upload phù hợp; quyền `read` trên group không cho phép `deploy`.
3. **Kiểm tra định dạng:** package phải hợp lệ với format của repository (Maven/npm/Docker); không được gửi một JAR tùy ý bằng phương thức không được format hỗ trợ rồi kỳ vọng metadata tự khớp.
4. **Quy tắc phiên bản và ghi đè:** nhiều tổ chức đặt release immutable, nghĩa là đã có phiên bản thì không được ghi đè. Cấu hình *deployment policy* trên hosted có thể từ chối redeploy.
5. **Lưu metadata và nội dung:** publish chỉ được xem là thành công khi Nexus trả kết quả thành công của giao thức tương ứng. Với Maven, một lần deploy có thể gửi **nhiều file** (POM, JAR, checksums và metadata); lỗi ở giữa chuỗi cần kiểm tra để xác nhận trạng thái từng asset.
6. **Xác minh tiêu thụ:** sau publish, nên thử resolve/pull lại đúng coordinate hoặc digest dự kiến qua endpoint đọc dành cho consumer.

### 3.2. Tại sao không publish qua group hay proxy?

**Group** là điểm hợp nhất đường đọc. Nếu cho client ghi vào group, Nexus không có hợp đồng rõ ràng để xác định phải ghi vào hosted member nào và xử lý xung đột phiên bản ra sao. **Proxy** phản ánh nội dung của upstream; nếu pipeline “đẩy release” vào proxy, nội dung tự tạo có thể phá ý nghĩa nguồn gốc của cache. Vì vậy luồng đúng là:

~~~text
READ / DOWNLOAD:  developer, CI, CD -> group / proxy / hosted
WRITE / PUBLISH:  CI publisher -> hosted cụ thể
~~~

Phân chia này cũng là ranh giới phân quyền: tài khoản build tiêu thụ thường chỉ cần read/browse; tài khoản publisher cần quyền ghi vào một hosted nhất định; tài khoản vận hành mới có quyền thay đổi cấu hình repository.

## 4. Đọc hai luồng theo Maven, npm và Docker

Cùng một kiến trúc logic nhưng mỗi định dạng có giao thức, cấu trúc metadata và ngữ nghĩa version riêng. Một thành công khi tải `.jar` chưa đủ chứng minh `.pom` hay checksum cũng có sẵn; một thành công khi push một Docker layer chưa đủ chứng minh manifest cuối cùng đã được công bố.

### 4.1. Maven: coordinate, POM, JAR, snapshot và release

Maven định danh một dependency theo tọa độ `groupId:artifactId:version`, kèm packaging/classifier nếu có. Ví dụ:

~~~text
org.example:billing-api:1.4.0

Hosted path (minh họa):
/repository/maven-releases/org/example/billing-api/1.4.0/
  billing-api-1.4.0.pom
  billing-api-1.4.0.jar
~~~

Một Maven proxy có thể phải giải quyết đồng thời dependency metadata, parent POM, transitive dependencies, plugin và checksum. Group có thể chứa hosted cho thư viện nội bộ và proxy tới Maven Central cho thư viện công cộng.

Cấu hình download qua group trong `settings.xml`:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Cấu hình publish vào hosted trong `pom.xml`:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.org/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.org/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Trong `settings.xml`, cấu hình `<server><id>nexus-releases</id>...</server>` và `nexus-snapshots` phải khớp các ID dùng khi deploy; dùng biến môi trường/secret injection trong CI để cấp credential. Chạy `mvn -B deploy` sẽ thực thi các phase build/test trước deploy theo Maven lifecycle, với điều kiện dự án và cấu hình build phù hợp.

**Release** thường dùng version cố định (như `1.4.0`) và cấm ghi đè để đảm bảo khả năng tái lập. **Snapshot** dùng phiên bản `-SNAPSHOT`, có metadata theo thời điểm build; hệ thống có thể triển khai các snapshot có timestamp/build number và chính sách giữ lại riêng. Không nên áp dụng một quy tắc redeploy cho cả hai mà không cân nhắc yêu cầu audit và vận hành.

### 4.2. npm: metadata package, tarball và dist-tag

Một yêu cầu `npm install`/`npm ci` thường liên quan đến:

- **Metadata** của package: danh sách version, dependency, `dist-tags` và URL tarball.
- **Tarball** `.tgz`: nội dung package thực tế.
- **Lockfile** `package-lock.json`: định danh phiên bản và `integrity`; có thể chứa URL registry/tarball đã được ghi trước đó.

Ví dụ `.npmrc` cho luồng download:

~~~ini
registry=https://nexus.example.org/repository/npm-all/
~~~

Với package đã có lockfile, CI thường dùng:

~~~bash
npm ci
~~~

Ví dụ publish vào hosted bằng endpoint riêng:

~~~bash
npm publish --registry=https://nexus.example.org/repository/npm-hosted/
~~~

Token npm phải được CI cung cấp dưới dạng secret, gắn phạm vi với registry hosted. Với package có scope, có thể định tuyến `@team` tới hosted hoặc group tùy quy trình tiêu thụ/phát hành; cần kiểm tra kỹ cấu hình scoped registry.

**Dấu hiệu dễ nhầm:** `npm view` xem được metadata từ group chưa chắc có nghĩa tarball đã tải/cached. Ngược lại, lockfile có thể trỏ sang một URL registry cũ: khi đổi sang Nexus, kiểm tra cả registry mặc định, registry theo scope và URL được client thực sự gọi. `dist-tag` như `latest` là nhãn có thể thay đổi; sử dụng version cố định và lockfile giúp build dễ tái lập hơn.

### 4.3. Docker/OCI: manifest và layer blob

Docker registry khác Maven/npm ở chỗ client làm việc với API Registry V2/OCI, thường theo trình tự:

**Pull từ proxy:**

1. Docker client kết nối registry endpoint của Nexus (host/port/TLS phù hợp).
2. Client yêu cầu manifest theo image name và tag hoặc digest.
3. Registry trả manifest; client yêu cầu các config/layer blob theo digest chưa có trong cache cục bộ.
4. Nexus proxy kiểm tra dữ liệu đã cache và khi cần thì lấy các manifest/blob còn thiếu từ upstream.

**Push vào hosted:**

1. CI build image và gắn tag đích như `registry.example.org:5001/team/billing:1.4.0`.
2. Client `docker login` tới registry endpoint dành cho publish.
3. Docker client kiểm tra blob có tồn tại chưa; upload các blob cần thiết theo giao thức registry.
4. Client gửi manifest; khi manifest được chấp nhận, image/tag có thể được consumer pull.
5. CD nên ưu tiên tham chiếu **digest** khi cần định danh nội dung bất biến; tag là tên có thể đổi đích tùy cấu hình/quy trình.

Ví dụ minh họa, giả sử Nexus đã cấu hình Docker hosted connector tại `registry.example.org:5001` và proxy connector tại `registry.example.org:5002`:

~~~bash
# Đọc image bên ngoài qua Docker proxy (nếu namespace/định tuyến đã cấu hình đúng)
docker pull registry.example.org:5002/library/alpine:3.20

# Publish image do nhóm xây dựng vào Docker hosted
docker build -t billing:1.4.0 .
docker tag billing:1.4.0 registry.example.org:5001/team/billing:1.4.0
docker login registry.example.org:5001
docker push registry.example.org:5001/team/billing:1.4.0

# Xác minh kéo lại image từ hosted
docker pull registry.example.org:5001/team/billing:1.4.0
~~~

Đây là **địa chỉ và hình thức triển khai minh họa**, không phải cấu hình mặc định. Endpoint Docker phụ thuộc vào connector, reverse proxy, context path, SSL/TLS và cách Nexus ánh xạ repository. Đừng tự thêm `/repository/docker-hosted/` vào Docker CLI theo suy đoán từ URL Maven/npm; nhiều triển khai dùng host hoặc port riêng cho registry Docker. Hỗ trợ group/proxy, path hay namespace cũng phải xác minh theo phiên bản và cách triển khai.

## 5. Theo dõi dữ liệu: cache, metadata, blob và chính sách lưu giữ

Để phân tích lỗi hoặc dung lượng, cần phân biệt **artifact được client nhìn thấy** và **dữ liệu mà Nexus lưu giữ**.

| Loại dữ liệu | Xuất hiện trong luồng nào? | Cần quan sát điều gì? |
|---|---|---|
| **Component metadata** | Resolve và publish | Tên, version, format, repository, quan hệ với các asset |
| **Asset metadata** | Cả hai | Path, checksum/digest, kích thước, thời điểm tạo/tra cứu, thuộc tính theo format |
| **Blob nội dung** | Fetch qua proxy hoặc upload vào hosted | Dung lượng, checksum, độ sẵn sàng và khả năng đọc lại |
| **Cache proxy** | Resolve qua proxy | Cache hit/miss, metadata refresh, negative cache và upstream |
| **Maven/npm metadata** | Resolve/publish theo format | Version, timestamp, dist-tag, nội dung phụ trợ và tính nhất quán |
| **Audit/request log** | Cả hai | Thời gian, repo, phương thức, path, mã phản hồi, chủ thể, upstream (nếu có) |

Không phải mọi thứ có tên “metadata” đều chỉ nằm trong database. Một số metadata của định dạng (ví dụ `maven-metadata.xml`) đồng thời là **asset** có nội dung được phục vụ qua HTTP. Tương tự, các blob Docker được định danh bằng digest, còn manifest liên kết những digest ấy để tạo image.

### 5.1. Hosted và proxy có chu kỳ sống khác nhau

- **Hosted:** tổ chức quyết định khi nào phát hành và khi nào dọn artifact cũ. Với release quan trọng, cân nhắc bảo lưu immutable, backup và retention đủ lâu cho rollback; tránh xóa artifact vẫn được CD triển khai.
- **Proxy:** nội dung gốc nằm tại upstream; bản cache của Nexus giúp giảm phụ thuộc và tăng hiệu năng. Cleanup proxy cần cân bằng dung lượng với khả năng build khi upstream mất kết nối. Xóa cache rồi fetch lại có thể lấy metadata hoặc nội dung đã thay đổi, tùy hệ sinh thái.
- **Group:** là lớp tổng hợp đường đọc; chính sách cleanup/storage thực tế gắn với các repository thành viên và blob store liên quan, không phải một bản sao độc lập của mọi artifact trong group.
- **Storage reclamation:** xóa logic asset/component hoặc chạy cleanup policy chưa chắc giải phóng dung lượng blob ngay lập tức. Có thể cần các công việc quản trị lưu trữ theo hướng dẫn đúng phiên bản; luôn kiểm tra dữ liệu được bảo lưu và phương án khôi phục trước khi dọn.

### 5.2. Backup và restore không chỉ là sao chép một thư mục

Muốn khôi phục được kho artifact, cần tính tới **tính nhất quán giữa database và blob store**, cấu hình repository, thông tin kết nối/auth và các tài nguyên phụ thuộc. Phương pháp backup khác nhau theo edition/phiên bản/kiểu lưu trữ; ví dụ snapshot đồng bộ hoặc workflow backup được Sonatype hỗ trợ. Không giả định sao chép nóng riêng blob store là đủ để restore thành công. Tập dượt khôi phục vào môi trường kiểm thử rồi xác minh resolve từ proxy cache và pull/deploy từ hosted theo quyền thích hợp.

## 6. Phân quyền và an toàn trên mỗi tuyến

Hai tuyến truy cập cần ranh giới quyền khác nhau:

| Đối tượng | Quyền mục tiêu | Ví dụ |
|---|---|---|
| Developer/CI resolve | Quyền đọc repository/group cần thiết | `maven-public`, `npm-all`, Docker proxy/group |
| CI publisher | Quyền thêm hoặc ghi vào **hosted đích**; có thể cần quyền đọc để xác minh | `maven-releases`, `npm-hosted`, `docker-hosted` |
| CI/CD deployer hoặc runtime | Quyền kéo artifact/image đã được phát hành | Hosted/group/registry phục vụ triển khai |
| Repository admin | Quản trị cấu hình upstream, group member, quyền, blob store, cleanup | Tài khoản riêng, ghi nhận audit |

Trong Nexus, quyền thường gắn với **privileges/roles** theo repository và thao tác như browse/read/add/edit/delete; chi tiết tên privilege tùy hệ sinh thái và phiên bản. Đừng cấp quyền `delete` hoặc `edit` cho publisher nếu chỉ cần phát hành phiên bản mới. Nếu cần chặn redeploy, cấu hình chính sách trên hosted và kiểm tra hiệu lực bằng tình huống thử nghiệm có kiểm soát.

Về bảo mật dependency, **Repository Firewall** (nếu được cấp phép và tích hợp) có thể đánh giá và cách ly component **mới** khi đi vào proxy. Nó không thay thế quyền đọc/ghi Nexus, cũng không tự bảo đảm mọi artifact đã có trong cache là an toàn. **Sonatype Lifecycle** tập trung đánh giá dependency trong ngữ cảnh ứng dụng và policy ở các giai đoạn CI/CD; bước kiểm tra ấy thường nằm trong pipeline trước khi publish. Vì thế một pipeline có thể nhận được package từ proxy nhưng vẫn bị Lifecycle chặn ở cổng phát hành.

## 7. Đọc một request log: tìm đúng tuyến và đúng điểm lỗi

Khi xử lý sự cố, nên hình dung request thành một bản ghi gồm:

~~~text
timestamp | client / service account | method | repository | path
          | status | bytes | duration | correlation/request id (nếu có)
~~~

Log thực tế và tên trường tùy phiên bản, format, cấu hình log và reverse proxy. Ví dụ ba dòng **minh họa**, không phải format log mặc định:

~~~text
10:12:03 GET  maven-public   .../slf4j-api-2.0.13.jar   200  68KB
10:12:06 GET  npm-all        /some-package              404  -
10:13:22 PUT  maven-releases .../billing-api-1.4.0.jar  403  -
~~~

Cách đọc:

- Dòng 1: client đã lấy được JAR qua group. Muốn biết served from hosted hay proxy, cần quan sát repository member, request trace, cache hoặc thông tin quản trị liên quan; mã `200` **không tự nói đó là cache hit**.
- Dòng 2: `404` có thể do package/version sai, upstream không tồn tại hoặc negative cache; nếu client dùng URL/registry khác với dự kiến thì log có thể không xuất hiện trên Nexus.
- Dòng 3: publisher bị từ chối khi ghi hosted; kiểm tra principal, privilege và deployment policy. `403` thường liên quan quyền hoặc kiểm soát truy cập, nhưng không thể kết luận nguyên nhân duy nhất mà chưa xem chi tiết response/log.

### 7.1. Bảng chẩn đoán theo triệu chứng

| Triệu chứng | Điểm kiểm tra ưu tiên | Điều cần làm rõ |
|---|---|---|
| Build không hề xuất hiện request trên Nexus | Cache client, `settings.xml`, `.npmrc`, Docker image cache, URL thực tế | Client đã dùng cache cục bộ hay đang đi registry khác? |
| Chỉ tải lần đầu rất chậm | Upstream, DNS, TLS, timeout, băng thông, cache miss | Có request đi ra upstream và phải fetch nhiều asset không? |
| Package vừa có trên upstream nhưng Nexus trả `404` | Proxy URL, negative cache TTL, metadata cache, repo group member | Có kết quả không tồn tại đã cache không? |
| Group lấy nhầm version/nguồn | Thứ tự members, cùng coordinate ở nhiều member, upstream/proxy | Thành viên nào đã phục vụ asset? |
| Client thấy `401`/`403` | AuthN/AuthZ, token, quyền read/add, reverse proxy, quarantine tích hợp | Lỗi xác thực/quyền hay kiểm soát chính sách? |
| Proxy `5xx` hoặc timeout | Kết nối upstream, rate limit, chứng chỉ, health của Nexus | Hỏng ở client → Nexus hay Nexus → upstream? |
| `mvn deploy` lỗi khi release đã tồn tại | Hosted đích, deployment policy, version, quyền edit | Có cấm redeploy một version bất biến không? |
| `npm publish` tới sai kho | `--registry`, `publishConfig.registry`, scope, token | Client đang gửi vào hosted hay group? |
| `docker push` upload layer xong nhưng image không pull được | Bước push manifest, registry connector/TLS, tag/digest, quyền | Manifest đã được chấp nhận và tag có tồn tại không? |
| Dung lượng tăng sau nhiều build | Blob store, số version/snapshot, cleanup, cache proxy | Dữ liệu hosted và proxy chiếm bao nhiêu; cleanup đã reclaim chưa? |

### 7.2. Trình tự điều tra gọn nhưng đủ bằng chứng

1. **Xác nhận client và hành động:** Maven `dependency:get` hay `deploy`? npm `ci` hay `publish`? Docker `pull` hay `push`?
2. **Xác nhận endpoint thực tế:** hostname, scheme, port, repository, group/hosted/proxy, cấu hình override, proxy HTTP và registry theo scope.
3. **Kiểm tra danh tính:** ai gửi request, quyền read/add/edit tương ứng, token còn hiệu lực không; với proxy còn có quyền truy cập upstream độc lập.
4. **Theo dõi asset cụ thể:** coordinate/path/digest, response status, thời điểm, log Nexus/reverse proxy, cache client và cache server.
5. **Phân biệt thành công từng phần:** Maven deploy có thể đã gửi POM nhưng JAR lỗi; npm có thể xem metadata nhưng không lấy được tarball; Docker có thể upload blob nhưng manifest chưa được push.
6. **Chọn biện pháp ít gây tác động:** sửa sai URL/quyền, kiểm tra cache TTL và kết nối trước khi xóa cache hoặc thay chính sách redeploy. Nếu phải invalidate cache, hiểu rõ phạm vi ảnh hưởng tới upstream và build.
7. **Thử lại có thể tái lập:** dùng đúng version/digest, kiểm tra kết quả từ một client/runner sạch và ghi lại nguyên nhân, không chỉ kết luận “lần thử sau chạy được”.

## 8. Bài thực hành đọc hai luồng

Bài thực hành sử dụng các repository mẫu `maven-public`, `maven-central-proxy` và `maven-releases`, cùng Maven client có quyền phù hợp. Không cần quyền admin để quan sát những request mà client tạo, nhưng để kết luận hit/miss cần quyền xem thông tin vận hành hoặc log phía Nexus.

### Bài A — Tải qua proxy và xác định đường đi

**Chuẩn bị:** Maven `settings.xml` trỏ `maven-public`; group có thành viên `maven-central-proxy`; dependency thử chưa được cache tại client hoặc Nexus theo giả định bài lab.

~~~bash
mvn -s settings.xml -B dependency:get -Dartifact=org.slf4j:slf4j-api:2.0.13
~~~

Quan sát đường dẫn Maven yêu cầu (POM, JAR và các metadata liên quan). Ghi nhận lần đầu và lần chạy lại:

| Lần chạy | Client có cache? | Nexus proxy có cache? | Dự kiến |
|---|---|---|---|
| 1 | Chưa | Chưa | Có thể fetch từ upstream và lưu cache |
| 2 | Có | Có | Có thể không gọi Nexus vì Maven dùng `~/.m2` |
| 3 | Không (client khác) | Có | Có thể lấy từ cache Nexus, không cần tải lại asset |
| 4 | Không | Cache/metadata hết hạn hoặc negative cache đang hiệu lực | Có thể kiểm tra upstream hoặc trả kết quả cache âm tùy cấu hình |

**Kết quả cần đọc được:** chỉ nói “proxy cache hit” khi có quan sát hỗ trợ từ phía Nexus, không suy từ tốc độ chạy. Trong môi trường sản xuất, đừng tùy tiện xóa cache chung chỉ để tạo lại case cache miss.

### Bài B — Publish vào hosted và xác minh tiêu thụ

**Chuẩn bị:** một dự án Maven demo có `distributionManagement` trỏ `maven-releases`, version release chưa tồn tại, credential publisher có quyền ghi, pipeline build/test thành công.

~~~bash
mvn -s settings.xml -B deploy
~~~

Kiểm tra:

1. Maven báo thành công tại bước deploy và hiển thị repo đích đúng là hosted.
2. Nexus Browser/REST API (nếu được phép) cho thấy các asset kỳ vọng như POM, JAR và metadata/checksum.
3. Một client chỉ có **quyền đọc** resolve được đúng coordinate/version qua group hoặc hosted.
4. Nếu cố publish **lại cùng version**, dự đoán trạng thái dựa trên deployment policy của hosted và kiểm chứng trên môi trường thử nghiệm, tránh tác động tới release đang được sử dụng.

**Kết quả cần đọc được:** một lệnh deploy gồm nhiều giao dịch HTTP; không đánh đồng “đã upload một file” với “release hoàn chỉnh, tiêu thụ được”.

### Bài C — So sánh Docker pull và push

Nếu hệ thống đã cấu hình Docker proxy và hosted connector, theo dõi request manifest và blob cho một `docker pull` qua proxy; sau đó build/push image demo với một tag riêng vào hosted. Ghi nhận HTTP operations ở mức registry và kiểm tra pull lại bằng **digest** nếu cần xác minh tính bất biến. Đối chiếu kết quả với các điểm kiểm soát: đăng nhập, TLS/port, dung lượng blob store và quy tắc ghi đè tag.

## 9. Kết luận qua hai câu hỏi vận hành

**“Khi client tải dependency, bytes đến từ đâu?”** Hãy tìm **endpoint đọc → group/member → proxy cache hoặc hosted → upstream nếu cần → client**. Truy vết cả cache tại client, metadata và negative cache trước khi kết luận nguyên nhân.

**“Khi pipeline publish, artifact đã đi đâu và có thể tải lại không?”** Hãy tìm **pipeline → endpoint hosted → xác thực/quyền → validation/deployment policy → metadata và blob store → consumer resolve/pull lại đúng version hoặc digest**. Một bản build thực sự sẵn sàng phát hành khi vừa được publish đúng nơi vừa có thể được tiêu thụ theo cách dự kiến.

## Tài liệu tham khảo

- [Sonatype Nexus Repository Documentation](https://help.sonatype.com/en/nexus-repository.html) — kiến trúc repository manager, định dạng, quản trị và vận hành.
- [Repository Types](https://help.sonatype.com/en/repository-types.html) — hosted, proxy và group.
- [Sonatype Nexus Repository: Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — nguyên tắc kho Maven.
- [Sonatype Nexus Repository: npm Repositories](https://help.sonatype.com/en/npm-repositories.html) — registry npm qua Nexus.
- [Sonatype Nexus Repository: Docker Repositories](https://help.sonatype.com/en/docker-repositories.html) — registry Docker, connector và registry workflow.
- [Apache Maven: Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html) và [Maven Settings Reference](https://maven.apache.org/settings.html).
- [npm CLI: Configuring npm](https://docs.npmjs.com/cli/v11/configuring-npm/) và [Docker Distribution HTTP API V2](https://distribution.github.io/distribution/spec/api/).

*Các tên repository, host, port, phiên bản, quyền và thao tác CLI trong ví dụ là minh họa. Hành vi cache, kiểm soát truy cập, hỗ trợ định dạng và đường dẫn API cụ thể phải đối chiếu với edition và phiên bản Nexus Repository đang triển khai.*
