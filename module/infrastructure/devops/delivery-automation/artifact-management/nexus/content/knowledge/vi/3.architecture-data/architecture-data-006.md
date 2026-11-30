# Xác định cổng giao diện quản trị và endpoint giao thức kho

## 1. Mục tiêu và bối cảnh kiến trúc

Khi triển khai **Sonatype Nexus Repository 3** cho hệ thống build và phát hành, nhóm vận hành thường nhận hai câu hỏi tưởng như giống nhau:

- “Đăng nhập giao diện quản trị Nexus ở cổng nào?”
- “Maven, npm và Docker phải truy cập endpoint nào để tải hoặc phát hành artifact?”

Hai câu trả lời có liên quan nhưng **không đồng nhất**. Nexus có một **cổng ứng dụng web** dùng cho giao diện, REST API và nhiều giao thức repository dựa trên HTTP; từng repository lại có **đường dẫn và vai trò riêng**. Docker Registry sử dụng quy ước endpoint của Docker Registry HTTP API V2 và thường được đưa ra bằng **Docker connector hoặc reverse proxy** riêng.

Trong chương **Kiến trúc và dữ liệu**, việc xác định đúng cổng và endpoint là bước đầu để xây dựng dịch vụ artifact dùng chung: developer truy cập đúng kho, CI publish vào hosted repository, công cụ triển khai pull đúng phiên bản, còn đội vận hành có thể hạn chế quyền truy cập giao diện và theo dõi luồng dữ liệu.

Sau bài học, bạn có thể:

1. Phân biệt **port**, **base URL**, **repository path** và **protocol endpoint**.
2. Xác định cổng web mặc định của Nexus và cổng thực tế sau proxy, container hoặc Kubernetes.
3. Lập bảng ánh xạ endpoint cho **Maven, npm, Docker**, tách **download** và **publish**.
4. Kiểm tra từng endpoint bằng client/giao thức phù hợp, phân biệt lỗi mạng, xác thực và sai repository.
5. Thiết kế URL dễ duy trì khi Nexus phục vụ nhiều nhóm qua HTTPS.

> Các hostname, tên repository và cổng connector trong bài là **ví dụ minh họa**, không phải cấu hình hiện có của một hệ thống cụ thể. Hãy lấy cấu hình thực tế từ Nexus và lớp mạng đang triển khai trước khi công bố endpoint cho người dùng.

## 2. Phân biệt bốn khái niệm cần ghi nhớ

### 2.1. Port và endpoint

**Port** là số cổng TCP nơi một tiến trình hoặc lớp mạng nhận kết nối. Ví dụ, một bản cài Nexus Repository 3 thường phục vụ giao diện HTTP trên cổng ứng dụng mặc định **8081**.

**Base URL** là địa chỉ gốc mà người dùng hoặc client thấy, có thể gồm scheme, hostname, port và context path. Ví dụ:

~~~text
http://nexus-lab.internal:8081/
https://nexus.example.internal/
~~~

Ở ví dụ thứ hai, client kết nối tới cổng HTTPS mặc định **443**, trong khi reverse proxy có thể chuyển tiếp vào cổng **8081** của Nexus ở mạng nội bộ. Vì vậy, không thể kết luận “người dùng phải mở cổng 8081” chỉ vì tiến trình Nexus đang lắng nghe tại 8081.

**Repository path** xác định kho chứa gói, thường theo mẫu:

~~~text
https://nexus.example.internal/repository/<repository-name>/
~~~

**Protocol endpoint** là địa chỉ mà công cụ cụ thể hiểu để trao đổi theo giao thức của nó. Maven và npm có thể sử dụng repository path trên; Docker client cần endpoint tuân theo **Docker Registry API V2**, chẳng hạn `https://docker-push.example.internal/v2/`.

### 2.2. Một dịch vụ có nhiều bề mặt truy cập

| Bề mặt | Ví dụ URL công khai | Đối tượng sử dụng |
| --- | --- | --- |
| Giao diện web | `https://nexus.example.internal/` | Người dùng được phân quyền, quản trị viên |
| Nexus REST API | `https://nexus.example.internal/service/rest/v1/...` | Công cụ tự động hóa, vận hành; tùy API cần xác thực |
| Maven group để tải | `https://nexus.example.internal/repository/maven-public/` | Maven, Gradle và CI |
| Maven hosted để publish | `https://nexus.example.internal/repository/maven-releases/` | Pipeline phát hành |
| npm group để cài đặt | `https://nexus.example.internal/repository/npm-group/` | npm client, runner |
| npm hosted để publish | `https://nexus.example.internal/repository/npm-hosted/` | Pipeline phát hành package |
| Docker group để pull | `https://docker-read.example.internal/v2/` | Docker/OCI client |
| Docker hosted để push | `https://docker-push.example.internal/v2/` | Docker/OCI publisher |

Đường dẫn REST API **không phải** nơi Maven deploy hay npm publish. Tương tự, việc mở trang web Nexus thành công **không chứng minh** mọi endpoint package và quyền publish đều hoạt động.

## 3. Cổng mặc định 8081 và cổng bên ngoài

### 3.1. Cổng ứng dụng Nexus

Với cấu hình phổ biến của **Nexus Repository 3**, ứng dụng web mặc định lắng nghe trên TCP **8081**. Cổng này phục vụ trang giao diện, API và các đường dẫn repository HTTP mà Nexus hỗ trợ.

Trong môi trường cài đặt trực tiếp, tệp cấu hình `nexus.properties` nằm trong khu vực dữ liệu/cấu hình phù hợp với bản triển khai; một giá trị thường gặp là:

~~~properties
application-port=8081
~~~

Vị trí và cách quản lý cấu hình có thể khác nhau theo phiên bản, package hoặc mô hình container. Không nên suy ra cổng đang chạy từ giá trị mặc định nếu dịch vụ đã được tùy chỉnh. Kiểm tra cả cấu hình thực tế và cổng tiến trình đang lắng nghe.

Nếu triển khai bằng container, hãy phân biệt:

- **Container port:** cổng mà tiến trình Nexus lắng nghe bên trong container, thường 8081.
- **Host port:** cổng mà runtime container công bố ra mạng máy chủ, có thể là 8081 hoặc một số khác.
- **Public port:** cổng client thật sự kết nối, thường là 443 khi có HTTPS reverse proxy hoặc ingress.

Ví dụ, ánh xạ `127.0.0.1:8081 → container:8081` chỉ dùng được từ chính máy host; để cho máy khác truy cập phải có tuyến mạng hoặc reverse proxy phù hợp. Trong Kubernetes, thêm hai lớp **Service port/targetPort** và **Ingress/Gateway** vào đường đi.

### 3.2. Vì sao có HTTPS 443 khi Nexus chạy 8081?

Trong vận hành production, một cấu trúc thường gặp là:

~~~mermaid
flowchart LR
    Dev["Developer / CI / CD"] -->|"HTTPS :443"| LB["DNS + reverse proxy / ingress"]
    LB -->|"HTTP nội bộ :8081"| NX["Nexus Repository 3"]
    NX --> DB["Metadata / database"]
    NX --> BS["Blob stores"]
    NX -->|"HTTPS outbound"| UP["Registry upstream"]

    DockerC["Docker / OCI client"] -->|"HTTPS :443"| DR["Reverse proxy registry"]
    DR -->|"HTTP :5001 hoặc :5002 (ví dụ)"| NX
~~~

Sơ đồ dùng cổng **5001/5002 làm ví dụ cho Docker connectors do quản trị viên tạo**, không phải cổng mặc định được bật sẵn. Có thể đặt proxy trên cùng hoặc khác máy với Nexus. Nếu kết nối giữa proxy và Nexus đi qua vùng mạng không đáng tin cậy, thiết kế mã hóa TLS cả chặng nội bộ thay vì mặc định dùng HTTP.

Cấu trúc trên đem lại địa chỉ bên ngoài ổn định, quản lý chứng chỉ TLS tập trung và giúp đổi cổng backend mà không bắt mọi dự án sửa pipeline.

### 3.3. Cổng truy cập UI không phải một “cổng admin” chuyên biệt

Khi nói “cổng giao diện quản trị”, cần hiểu đó là **điểm mở giao diện web**. Người dùng thấy cùng giao diện nhưng các chức năng thay đổi theo tài khoản/quyền. Cổng HTTP 8081 **không mặc nhiên chỉ dành cho admin**; nếu không có proxy hoặc cấu hình khác, client Maven/npm cũng có thể lấy gói qua đường dẫn repository trên chính cổng này.

Muốn giới hạn quản trị, cần xem xét đường mạng, xác thực, phân quyền và cách đưa giao diện/API ra ngoài. Không nên coi việc đổi cổng 8081 thành một số khác là biện pháp bảo mật đầy đủ.

## 4. Hosted, proxy, group quyết định URL đọc và ghi

Trước khi lập endpoint, phải biết **repository loại gì** và **định dạng gì**:

| Repository type | Chức năng | Client nên sử dụng thế nào |
| --- | --- | --- |
| **Hosted** | Lưu artifact nội bộ do nhóm phát hành | Publish vào đây; có thể đọc trực tiếp nếu được phân quyền |
| **Proxy** | Cache nội dung từ upstream bên ngoài | Thường được consumer truy cập thông qua group |
| **Group** | Gom nhiều repository **cùng định dạng** thành một điểm đọc | Dùng làm endpoint chung để resolve/pull; không phải nơi publish |

Ví dụ Maven:

~~~text
maven-releases   (hosted) ──┐
maven-snapshots  (hosted) ──┤
maven-central    (proxy)  ──┼──> maven-public (group: READ)
                           │
CI deploy release ─────────> maven-releases (WRITE)
CI deploy snapshot ────────> maven-snapshots (WRITE)
~~~

Cả `maven-releases` và `maven-snapshots` đều là hosted; `maven-public` là một group. Group không cung cấp API publish Maven tương đương hosted. Với npm và Docker cũng cần tách đường **đọc qua group** với **ghi vào hosted**.

Tên `maven-public`, `maven-releases`, `docker-read` và những tên tương tự là **quy ước đặt tên**. Nexus cho phép người quản trị tạo tên khác; endpoint phải dùng chính xác **repository name** đã cấu hình.

## 5. Thiết kế bảng ánh xạ cổng và endpoint

Giả sử một tổ chức chọn URL giao diện `https://nexus.example.internal/` và hai hostname Docker riêng. Bảng thiết kế ban đầu có thể như sau:

| Mục đích | URL client sử dụng | Repository đích | Cổng Nexus phía trong |
| --- | --- | --- | --- |
| Truy cập UI | `https://nexus.example.internal/` | Giao diện ứng dụng | 8081 |
| Sử dụng REST API | `https://nexus.example.internal/service/rest/v1/...` | API ứng dụng | 8081 |
| Maven resolve | `https://nexus.example.internal/repository/maven-public/` | maven-public (group) | 8081 |
| Maven release deploy | `https://nexus.example.internal/repository/maven-releases/` | maven-releases (hosted) | 8081 |
| Maven snapshot deploy | `https://nexus.example.internal/repository/maven-snapshots/` | maven-snapshots (hosted) | 8081 |
| npm install | `https://nexus.example.internal/repository/npm-group/` | npm-group (group) | 8081 |
| npm publish | `https://nexus.example.internal/repository/npm-hosted/` | npm-hosted (hosted) | 8081 |
| Docker pull | `https://docker-read.example.internal/` | docker-group | 5002, **ví dụ connector** |
| Docker push | `https://docker-push.example.internal/` | docker-hosted | 5001, **ví dụ connector** |

Mọi URL HTTPS trong bảng đều dùng **cổng công khai 443** khi client không chỉ định port. Docker connector và số cổng được khai báo trong cấu hình repository rồi liên kết với proxy và firewall; nếu không khai báo thì chúng **không tồn tại**.

Một bản bàn giao endpoint nên ghi ít nhất: `environment`, `scheme`, `hostname`, `publicPort`, `path` hoặc `registryHost`, định dạng, repository type, quyền đọc/ghi, lớp reverse proxy, backend port, owner và phương thức kiểm tra. Nhờ đó nhóm ứng dụng không phải suy đoán URL qua ảnh chụp giao diện.

## 6. Cách xác định cổng và URL thực tế trên một hệ thống

Không dùng một giá trị cấu hình đơn lẻ làm đáp án cuối cùng. Hãy kiểm tra từ **Nexus ra đến client**:

### Bước 1: Xác nhận địa chỉ giao diện đang dùng

Trên máy quản trị hoặc trình duyệt được cấp quyền, mở hostname dịch vụ được công bố. Ghi rõ scheme và cổng:

~~~text
http://nexus-lab.internal:8081/
https://nexus.example.internal/
~~~

Nếu truy cập bằng `https://...` không có cổng tường minh, client mặc định dùng 443. Nếu ứng dụng được cài dưới context path riêng, phải ghi cả tiền tố đó và kiểm tra nó nhất quán qua proxy. Các ví dụ còn lại trong bài giả định Nexus được phục vụ tại đường dẫn gốc `/`.

### Bước 2: Đối chiếu cấu hình Nexus

Trong giao diện quản lý **Repositories** của Nexus, kiểm tra danh sách repository, **format**, **type**, **name** và URL/connector tương ứng. Với Maven và npm, kiểm tra URL có dạng `/repository/<name>/`. Với Docker, kiểm tra từng kho có **HTTP/HTTPS connector** hay được công bố qua reverse proxy theo hostname nào.

Cũng phải kiểm tra dữ liệu cấu hình phía triển khai: cổng ứng dụng Nexus, host/container port mapping và thiết lập proxy/ingress. Đừng sử dụng trực tiếp một connector Docker chưa được mở trong firewall rồi mặc định cho rằng client ngoài mạng truy cập được.

### Bước 3: Kiểm tra lớp mạng

Tùy cách vận hành, những lệnh đọc trạng thái sau giúp tìm cổng thật, không thay thế phép thử từ client:

~~~bash
# Trên Linux: xem tiến trình đang lắng nghe trên TCP.
ss -lnt

# Nếu chạy container Docker: xem cổng được publish ra host.
docker ps --format "table {{.Names}}\t{{.Ports}}"

# Trong Kubernetes: kiểm tra cách Service ánh xạ port/targetPort.
kubectl get svc -n <namespace>
kubectl get ingress -n <namespace>
~~~

Các lệnh dùng `<namespace>` là ký hiệu cần thay bằng tên namespace; danh sách tài nguyên Kubernetes phụ thuộc môi trường. Với Kubernetes hiện đại cũng có thể sử dụng Gateway/HTTPRoute thay Ingress. Nếu chạy trên Windows hoặc hệ quản trị khác, dùng công cụ liệt kê listener và service tương ứng.

### Bước 4: Kiểm thử từ đúng vị trí người dùng

Mở URL từ ít nhất một runner CI và một máy client có cùng điều kiện mạng với người dùng dự kiến. Xác nhận DNS, kết nối TCP, bắt tay TLS, HTTP response và quyền repository. Việc kiểm thử chỉ trên chính máy chủ Nexus có thể bỏ sót lỗi firewall, proxy, SNI hoặc truststore.

### Bước 5: Ghi lại và công bố nguồn sự thật

Ghi **URL công khai dùng cho client** làm dữ liệu cấu hình được hỗ trợ chính thức, cùng ngày kiểm chứng và người sở hữu. Cổng backend 8081 hoặc Docker connector là chi tiết vận hành; chỉ đưa vào tài liệu hạ tầng nếu nhóm cần quản trị. Khi đổi cổng backend, dùng reverse proxy để giữ URL công khai ổn định khi có thể.

## 7. Endpoint Maven: mirror để tải, hosted để phát hành

### 7.1. Dạng URL Maven

Maven dùng đường dẫn dưới `/repository/<repository-name>/`. Ví dụ:

~~~text
GET https://nexus.example.internal/repository/maven-public/
PUT https://nexus.example.internal/repository/maven-releases/
PUT https://nexus.example.internal/repository/maven-snapshots/
~~~

Dòng `GET`/`PUT` thể hiện vai trò đọc/ghi, **không phải yêu cầu gửi HTTP trực tiếp vào gốc repository**. Maven tự phát sinh đường dẫn tệp theo tọa độ `groupId:artifactId:version`. Với:

~~~text
org.apache.commons:commons-lang3:3.14.0
~~~

đường dẫn POM tương ứng trong repository Maven là:

~~~text
/repository/maven-public/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom
~~~

Đường dẫn này giúp kiểm tra rõ repository group có truy xuất được một artifact hợp lệ; chỉ mở `/repository/maven-public/` và thấy 404/403 không đủ để kết luận mọi package trong kho bị lỗi, vì các endpoint gốc có thể không cung cấp directory listing.

### 7.2. Maven settings: URL đọc

Ví dụ rút gọn trong `settings.xml`:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

`mirrorOf=*` chỉ phù hợp khi Nexus group/proxy bao phủ những repository dự án cần; với kho đặc thù hoặc yêu cầu routing riêng, phải điều chỉnh mirror pattern và repository configuration. Nếu group yêu cầu xác thực, tạo thông tin `<server>` có **ID khớp với mirror ID**, và lấy bí mật từ cơ chế an toàn của máy/CI.

### 7.3. Maven POM: URL ghi

Trong `pom.xml` của producer:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Maven chọn `snapshotRepository` cho phiên bản kết thúc bằng `-SNAPSHOT` và `repository` cho bản release. Khai báo server credentials với ID `nexus-releases` và `nexus-snapshots` ở nơi quản lý Maven settings/CI secrets. Không đưa mật khẩu vào POM hoặc repository Git.

**Lỗi thường gặp:** lấy URL group `maven-public` cho `distributionManagement`. Pipeline cần deploy vào **hosted** vì group là điểm đọc, còn policy release/snapshot áp dụng trên hosted tương ứng.

## 8. Endpoint npm: registry đọc và registry publish

npm cũng làm việc với URL repository path chuẩn của Nexus, nhưng dùng giao thức npm Registry chứ không phải Maven:

~~~text
https://nexus.example.internal/repository/npm-group/
https://nexus.example.internal/repository/npm-hosted/
~~~

Ví dụ `.npmrc` cho dependency resolution:

~~~ini
registry=https://nexus.example.internal/repository/npm-group/
~~~

Để publish package nội bộ, chỉ định hosted registry và cơ chế xác thực của npm đã được cấu hình cho CI:

~~~bash
npm publish --registry=https://nexus.example.internal/repository/npm-hosted/
~~~

Có thể cấu hình registry riêng cho một package scope nội bộ nếu cần chia tách artifact công khai và riêng tư. Token và credentials phải được đưa vào bằng cơ chế được hỗ trợ, ví dụ secret variable/secret file cấp quyền hạn chế; không commit token thật vào `.npmrc`.

Nếu `npm install` chạy được nhưng `npm publish` thất bại, hãy xem đúng URL **hosted**, quyền publish và thiết lập auth; hai lệnh có mục tiêu khác nhau.

## 9. Docker Registry: cổng connector và đường dẫn `/v2/`

### 9.1. Vì sao Docker khác Maven/npm?

Docker client mong muốn registry có dạng:

~~~text
docker-push.example.internal/team/billing-api:1.2.3
~~~

Client liên hệ API registry qua:

~~~text
https://docker-push.example.internal/v2/
~~~

Docker không dùng URL Maven-style như:

~~~text
https://nexus.example.internal/repository/docker-hosted/
~~~

làm tên registry chuẩn trong `docker login`, `docker push` hoặc `docker pull`. Đó là nguyên nhân cấu hình “web UI vào được nhưng Docker báo lỗi” rất phổ biến.

### 9.2. Hai cách đưa Docker repository ra mạng

**Cách A — Docker connector riêng:** trên từng Docker repository, bật connector HTTP hoặc HTTPS và đặt cổng không trùng nhau, ví dụ `5001` cho `docker-hosted` và `5002` cho `docker-group`. Phải có đường mạng và ánh xạ container/host tương ứng. Khi client kết nối trực tiếp qua port công bố, URL có thể là `registry.internal:5001`.

**Cách B — Reverse proxy theo hostname:** client dùng `docker-push.example.internal:443` và `docker-read.example.internal:443`; reverse proxy định tuyến mỗi hostname tới đúng Docker connector hoặc endpoint backend được Nexus/version hỗ trợ. Ví dụ:

~~~text
Client                                       Backend Nexus (minh họa)
docker-push.example.internal:443  -------->  docker-hosted  connector :5001
docker-read.example.internal:443  -------->  docker-group   connector :5002
nexus.example.internal:443        -------->  web UI / Maven / npm :8081
~~~

Các cổng 5001/5002 ở đây là lựa chọn của người quản trị. Không cấu hình cổng thì Nexus không tự lắng nghe trên các số đó. Trong container, nếu connector lắng nghe ở `5001` nhưng port không được publish hoặc đi qua proxy, client ngoài container sẽ không kết nối được.

Một Docker group thường dùng cho **pull** image từ hosted/proxy; pipeline **push** tới Docker hosted. Với nhiều Docker repository hoặc nhiều môi trường, tách hostname/connector giúp giảm nhầm lẫn giữa nhóm quyền và routing.

### 9.3. Docker login, push, pull

Giả định `docker-push.example.internal` đã có TLS hợp lệ và đi đến Docker hosted:

~~~bash
docker login docker-push.example.internal
docker tag billing-api:1.2.3 docker-push.example.internal/team/billing-api:1.2.3
docker push docker-push.example.internal/team/billing-api:1.2.3
~~~

Máy consumer có thể pull qua Docker group được công bố ở hostname khác, nếu group chứa hosted và tài khoản có quyền đọc:

~~~bash
docker login docker-read.example.internal
docker pull docker-read.example.internal/team/billing-api:1.2.3
~~~

Docker registry thường dùng **Bearer token challenge** khi yêu cầu xác thực. Nexus cần có cơ chế realm phù hợp, ví dụ **Docker Bearer Token Realm** theo hướng dẫn bản cài. Khi gọi `GET /v2/`, phản hồi **401 kèm `WWW-Authenticate`** có thể là bước xác thực bình thường, không nhất thiết là lỗi cấu hình. Lệnh `docker login` và hoạt động pull/push mới kiểm tra đầy đủ vòng xác thực.

### 9.4. HTTPS, chứng chỉ và reverse proxy

Client Docker đặc biệt nhạy với hostname, scheme và chứng chỉ TLS. Đảm bảo chứng chỉ bao phủ tên registry và client tin cậy chuỗi CA. Reverse proxy cần chuyển đúng `Host`, scheme/forwarded headers, hỗ trợ truyền request body lớn và có timeout phù hợp cho việc upload layer. Điều chỉnh giới hạn kích thước upload ở proxy nếu image lớn; kiểm tra log cả proxy và Nexus khi lỗi xảy ra.

Trong production, ưu tiên HTTPS thay vì buộc từng client cấu hình `insecure-registries`. Đừng sửa cấu hình bảo mật trên toàn bộ developer/runner chỉ để bỏ qua lỗi chứng chỉ có thể sửa ở server.

## 10. Một sơ đồ kết nối đủ cho ba hệ sinh thái

~~~mermaid
flowchart TB
  subgraph C["Clients"]
    Browser["Browser / Admin"]
    Maven["Maven / Gradle"]
    Npm["npm"]
    Dock["Docker / OCI"]
    Pipe["CI publisher"]
  end

  subgraph Edge["Đường vào HTTPS công khai"]
    Main["nexus.example.internal:443"]
    Read["docker-read.example.internal:443"]
    Push["docker-push.example.internal:443"]
  end

  subgraph NX["Nexus Repository 3"]
    Web["Ứng dụng Nexus :8081"]
    MR["maven-public / releases / snapshots"]
    NR["npm-group / npm-hosted"]
    DG["Docker group connector :5002"]
    DH["Docker hosted connector :5001"]
  end

  Browser --> Main
  Maven --> Main
  Npm --> Main
  Pipe --> Main
  Dock --> Read
  Pipe --> Push

  Main --> Web
  Web --> MR
  Web --> NR
  Read --> DG
  Push --> DH
~~~

Sơ đồ nhấn mạnh rằng **hostname và port bên ngoài** là hợp đồng giao tiếp của người dùng; **port backend và repository type** là quyết định kiến trúc bên trong. Khi công ty thay proxy hoặc cách đóng gói Nexus, nên giữ hợp đồng bên ngoài càng ổn định càng tốt.

## 11. Kiểm tra endpoint theo lớp

Thay các hostname bằng địa chỉ thực và chạy phép thử từ đúng mạng của consumer/CI. Không sử dụng credential thật trong câu lệnh có thể bị lưu lịch sử hoặc log CI.

### 11.1. Kiểm tra DNS, HTTPS và UI

~~~bash
curl -I https://nexus.example.internal/
~~~

HTTP `200`, `301` hoặc `302` có thể cho thấy server đang trả lời; cần kiểm tra đích redirect, scheme HTTPS và certificate. HTTP `401/403` có thể đến từ lớp xác thực/ACL; kiểm tra theo tài khoản được phép thay vì kết luận Nexus bị sập. Lỗi DNS, TCP timeout hoặc TLS handshake không phải lỗi tọa độ Maven.

### 11.2. Kiểm tra Maven bằng một tệp tồn tại

~~~bash
curl -I "https://nexus.example.internal/repository/maven-public/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom"
~~~

Nếu group gồm một Maven Central proxy hoạt động và cho phép đọc, thường nhận `200`. Nếu private repo bắt buộc xác thực, `401` chưa đủ để xem là hỏng; hãy lặp lại bằng cơ chế xác thực an toàn của môi trường. `404` cần đối chiếu path, name, version, group members và khả năng proxy lấy từ upstream. Với client Maven, phép thử xác nhận cuối cùng là một dự án **build thành công** với settings đã cấp.

### 11.3. Kiểm tra npm registry

~~~bash
npm ping --registry=https://nexus.example.internal/repository/npm-group/
~~~

Tùy chính sách và phiên bản, kiểm tra này có thể cần credential; phép thử thực tế nên dùng `npm view <package>@<version>` hoặc `npm install` với package đã biết tồn tại. Khi kiểm tra publish phải dùng endpoint hosted và tài khoản publisher; một `npm ping` thành công **không chứng minh có quyền publish**.

### 11.4. Kiểm tra Docker V2

~~~bash
curl -i https://docker-read.example.internal/v2/
~~~

Các kết quả cần phân biệt:

| Phản hồi | Ý nghĩa có thể | Bước tiếp theo |
| --- | --- | --- |
| `200 OK` | Endpoint V2 trả lời không cần challenge tại bước đó | Thử pull image có thật |
| `401 Unauthorized` + `WWW-Authenticate` | Registry yêu cầu luồng xác thực | Dùng `docker login`/pull với quyền đúng |
| `404 Not Found` | Proxy sai upstream/path hoặc chưa tới Docker registry | Kiểm tra routing hostname, connector và URL `/v2/` |
| `502/504` | Gateway không kết nối được backend hoặc timeout | Kiểm tra proxy log, listener backend, timeout |
| TLS/certificate error | Hostname/CA/chứng chỉ không hợp lệ | Sửa chứng chỉ, trust chain hoặc SNI |

Nếu request tới `/v2/` lại trả HTML của giao diện Nexus, rất có thể hostname Docker đang bị chuyển vào endpoint web/UI thay vì Docker connector.

### 11.5. Kiểm tra publish riêng với download

Một danh mục phép thử nghiệm thu nên gồm ít nhất bốn hướng:

1. **Maven read** từ group: Maven resolve được artifact.
2. **Maven write** vào hosted: CI publish release/snapshot đúng nơi.
3. **npm install/publish**: đọc qua group, ghi vào hosted.
4. **Docker pull/push**: kéo image qua group endpoint, đẩy image tới hosted endpoint.

Thử cả tài khoản **chỉ đọc** để xác nhận không thể ghi. Thử tài khoản publisher không có quyền ghi các repository khác. Việc một hostname mở được chỉ xác nhận lớp kết nối, không thay thế các phép thử quyền và giao thức.

## 12. Phân tích lỗi theo nguyên nhân gốc

| Hiện tượng | Nhận định ban đầu | Kiểm tra ưu tiên |
| --- | --- | --- |
| UI chạy ở `:8081`, nhưng URL HTTPS không mở | Reverse proxy/ingress, DNS, firewall hoặc TLS | Client → proxy → backend:8081 |
| UI mở được, Maven `404` | Sai repository path, group name, version hoặc group không có member mong đợi | URL thực trong Nexus và đường dẫn một POM có thật |
| Maven tải được nhưng deploy `400/405/409` | Trỏ vào group hoặc chính sách hosted từ chối | `distributionManagement`, version policy, redeploy policy |
| npm `install` được nhưng `publish` bị từ chối | Đang publish vào group hoặc thiếu quyền | Hosted registry, token, quyền upload |
| Docker `/v2/` trả HTML/404 | Request tới UI hoặc định tuyến sai connector | DNS/hostname, proxy rule, Docker connector |
| Docker `/v2/` trả `401` | Có thể là challenge xác thực bình thường | `WWW-Authenticate`, Docker realm, `docker login` |
| Docker push bị `413` hoặc timeout | Giới hạn body size, timeout proxy hoặc thiếu tài nguyên | Proxy error/access log, Nexus log, dung lượng |
| Docker push thành công nhưng pull từ hostname đọc thất bại | Docker group chưa gồm hosted, quyền đọc hoặc routing sai | Members, endpoint đọc, image path/tag |
| CI nhận `403` | Tài khoản bị hạn chế quyền | Role/privilege trên đúng repository, không nâng lên admin tùy tiện |
| URL công khai bị redirect về `http://...:8081` | Scheme/Host/base URL/forwarded headers cấu hình chưa thống nhất | Reverse proxy forwarding và cấu hình URL của Nexus |
| Container đã mở cổng nhưng máy khác timeout | Publish port tới loopback, firewall hoặc sai network path | Host bind address, port mapping, ACL, load balancer |

Khi có lỗi, ghi lại **client**, thời điểm, hostname, public port, HTTP status, repository format/type, artifact hoặc image name và chính sách xác thực. Nếu cần chia sẻ log, xóa token, cookie hoặc header `Authorization`. Tách lỗi DNS/TCP/TLS, HTTP routing, repository policy và RBAC sẽ giúp tránh sửa cấu hình ngẫu nhiên.

## 13. Bảo mật và khả năng vận hành lâu dài

Dịch vụ Nexus dùng chung cần phân biệt **đường vào** với **quyền được thực hiện hành động**:

- **TLS:** ưu tiên `https://` cho UI, Maven, npm và Docker; xác minh chứng chỉ với runner thật.
- **Ít quyền nhất:** consumer chỉ đọc, CI publisher chỉ ghi vào hosted được giao, admin quản trị riêng.
- **Không đưa port nội bộ ra ngoài khi không cần:** ví dụ cho phép người dùng qua proxy 443, hạn chế truy cập trực tiếp port 8081 và connectors theo sơ đồ mạng.
- **Log truy cập:** giữ đủ thông tin xác định request nào đi vào URL nào, tránh log bí mật.
- **Giới hạn và timeout:** đặt phù hợp kích thước upload Maven/npm/Docker và mức tải của CI.
- **Giám sát endpoint:** health web không đồng nghĩa Docker push/Maven deploy khỏe; nên có smoke test theo các giao thức trọng yếu.
- **Quản lý thay đổi:** đổi hostname, port, group member hoặc connector đều có thể phá build; ghi rõ owner và kiểm thử client trước/sau khi thay đổi.
- **Sao lưu và khôi phục:** khi chuyển máy phải khôi phục được cả metadata, blob store và cấu hình mạng/endpoint theo kiến trúc triển khai; URL phía client nên được giữ ổn định nếu có thể.

Cần kiểm tra các tính năng được hỗ trợ theo **phiên bản và gói Nexus đang dùng**, đặc biệt với cơ chế Docker connector, realm, phương thức auth và các khả năng quản trị nâng cao. Tài liệu này tập trung vào phương pháp xác định endpoint; nó không xác nhận trạng thái hoặc cấu hình của một máy Nexus cụ thể.

## 14. Tình huống thực hành: xuất bản bảng endpoint cho ba nhóm

**Bối cảnh:** tổ chức có một Nexus Repository nội bộ. Nhóm Java dùng Maven, nhóm frontend dùng npm, nhóm backend triển khai Docker image. Nexus chạy ứng dụng web cổng 8081; hạ tầng định dùng HTTPS 443 bên ngoài. Người quản trị đã cấu hình Maven releases/snapshots/group, npm hosted/group và Docker hosted/group.

**Yêu cầu:** xây dựng bảng endpoint có thể bàn giao cho từng nhóm, bao gồm chính xác cột sau:

| Cột cần điền | Nội dung |
| --- | --- |
| Client/mục đích | Browser admin, Maven read/deploy, npm install/publish, Docker pull/push |
| Host + public port | Tên miền và cổng client kết nối thực tế |
| Protocol/path | `/repository/<name>/` hay Docker `/v2/` |
| Repository | Tên, format và hosted/proxy/group |
| Backend | Port app 8081 hay connector Docker, service/ingress liên quan |
| Quyền | Anonymous read, read user, publisher, admin hoặc cơ chế thực tế |
| Phép thử | Câu lệnh/đường dẫn và HTTP response hoặc kết quả build kỳ vọng |
| Owner | Nhóm chịu trách nhiệm khi thay đổi endpoint |

**Một đáp án thiết kế tham khảo:**

~~~text
Browser      https://nexus.example.internal/                              -> UI :8081
Maven read   https://nexus.example.internal/repository/maven-public/       -> group :8081
Maven write  https://nexus.example.internal/repository/maven-releases/     -> hosted :8081
npm read     https://nexus.example.internal/repository/npm-group/          -> group :8081
npm write    https://nexus.example.internal/repository/npm-hosted/         -> hosted :8081
Docker pull  docker-read.example.internal                                  -> group connector :5002
Docker push  docker-push.example.internal                                  -> hosted connector :5001
~~~

Bổ sung `maven-snapshots` cho producer phát hành snapshot. Hai Docker host ở ví dụ truy cập công khai qua **HTTPS 443**, còn 5001/5002 là port backend **do người quản trị lựa chọn và đã cấu hình**.

**Kiểm chứng:** từ runner CI thử Maven resolve một POM, npm install một package đã biết, Docker login/pull một image đã biết, rồi publish package/image thử nghiệm vào đúng hosted với tài khoản chuyên dụng. Ghi response và kết quả có kiểm soát; xóa artifact thử nghiệm chỉ theo chính sách quản lý repository được phép.

### Câu hỏi tự đánh giá

1. Nếu tiến trình Nexus lắng nghe 8081 nhưng người dùng vào `https://nexus.example.internal/`, client đang kết nối TCP tới cổng nào?
2. Vì sao một repository Maven group có URL `/repository/maven-public/` nhưng không nên là đích `mvn deploy`?
3. Vì sao không thể lấy nguyên URL `/repository/docker-hosted/` đưa vào tên image Docker khi `push`?
4. HTTP `401` khi gọi `GET /v2/` có luôn chứng minh Docker registry bị lỗi không? Cần kiểm tra thêm gì?
5. Một client npm tải package thành công nhưng không publish được: bạn sẽ kiểm tra endpoint, quyền và token theo thứ tự nào?
6. Khi đổi port backend của Nexus, làm thế nào để pipeline của hàng chục nhóm không phải đổi URL?

**Tiêu chí hoàn thành bài:** người học lập được bản đồ **public URL → lớp mạng → Nexus application/connector → đúng repository**, có phép thử đọc/ghi riêng theo Maven, npm và Docker, và phân biệt được lỗi port với lỗi endpoint giao thức hoặc quyền truy cập.
