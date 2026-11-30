# Nexus Repository là gì và vai trò trong quản lý sản phẩm build

> **Chương:** Tổng quan  
> **Phạm vi module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành; từ hosted/proxy/group repository, Maven, npm, Docker đến quyền truy cập, chính sách lưu giữ, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **artifact** là gì, vì sao cần kho lưu trữ artifact riêng và Nexus Repository giải quyết vấn đề nào.
2. Phân biệt **hosted**, **proxy**, **group repository** và chọn loại phù hợp cho thao tác xuất bản hoặc tải dependency.
3. Mô tả hành trình của một artifact từ source code, CI build, Nexus, đến môi trường triển khai.
4. Nhận diện các yêu cầu nền tảng khi vận hành Nexus: phiên bản, quyền truy cập, tính toàn vẹn, chính sách lưu giữ, sao lưu và giám sát.

## 1. Từ source code đến sản phẩm build

Trong hệ thống phát triển phần mềm, mã nguồn thường được lưu bằng Git. Tuy nhiên, thứ được triển khai hoặc được ứng dụng khác sử dụng thường là **sản phẩm của quá trình build** (build artifact), chẳng hạn:

| Hệ sinh thái | Ví dụ artifact | Ai thường sử dụng |
| --- | --- | --- |
| Java/Maven | Tệp JAR, WAR, POM | Ứng dụng Java, job build, máy chủ triển khai |
| JavaScript/npm | Gói npm dạng tarball và metadata gói | Ứng dụng Node.js, frontend, thư viện nội bộ |
| Container/Docker | Image gồm manifest và các layer | Kubernetes, Docker Engine, hệ thống CD |
| Các kiểu đóng gói khác | Bản phân phối, thư viện, gói cài đặt | Hệ thống triển khai hoặc nhóm phát triển tương ứng |

**Artifact** là đầu ra có thể lưu trữ, định danh, tải xuống và sử dụng lại trong quy trình phát triển/phát hành. Một bản build có thể tạo nhiều artifact; ví dụ một dịch vụ Java có thể tạo JAR, báo cáo kiểm thử và image container. Không phải mọi đầu ra đều cần đưa vào cùng một loại repository.

**Tình huống:** Nhóm A build thư viện Java dùng chung. Nhóm B và C cần thư viện đó để build sản phẩm. Nếu mỗi nhóm tự copy tệp JAR qua thư mục chia sẻ hoặc build lại từ Git, rất dễ gặp lỗi “máy tôi chạy được”, dùng nhầm phiên bản hoặc mất dấu tệp nào đã lên production. Một artifact repository giúp các nhóm xuất bản một phiên bản có tên rõ ràng và tải đúng phiên bản khi cần.

Quản lý artifact cần trả lời được những câu hỏi thực tế:

- **Lấy ở đâu?** Endpoint nào cung cấp gói hoặc image?
- **Lấy phiên bản nào?** Phiên bản, tọa độ Maven, tên gói npm hoặc image digest nào?
- **Ai được xuất bản hoặc tải xuống?** Quyền đọc/ghi được kiểm soát ra sao?
- **Có thể tái tạo và kiểm chứng không?** Dữ liệu có checksum, nguồn gốc và lịch sử pipeline tương ứng không?
- **Lưu bao lâu?** Bản nào cần giữ để rollback; bản nào có thể dọn dẹp?

## 2. Nexus Repository là gì?

**Sonatype Nexus Repository** là một **repository manager**: hệ thống tập trung lưu trữ, cung cấp và kiểm soát các artifact, package và container image thông qua giao thức/định dạng mà các công cụ build quen dùng. Thay vì mỗi dự án quản lý một thư mục chứa bản build hoặc truy cập trực tiếp mọi kho công cộng, tổ chức sử dụng các repository trên Nexus làm đầu mối chung.

Nexus có vai trò khác với các công cụ lân cận:

| Thành phần | Trách nhiệm chính | Ví dụ câu hỏi nó trả lời |
| --- | --- | --- |
| **Git** | Lưu mã nguồn và lịch sử thay đổi | Mã nguồn ở commit nào? |
| **CI** (Jenkins, GitLab CI, v.v.) | Chạy kiểm thử, build, đóng gói, xuất bản | Job nào build artifact? |
| **Nexus Repository** | Lưu và phân phối artifact theo định dạng, quyền, phiên bản | Artifact phiên bản 1.4.0 được tải ở đâu? |
| **CD / nền tảng chạy** | Đưa phiên bản được chọn vào môi trường, vận hành ứng dụng | Artifact nào đang chạy ở staging/production? |

Nexus **không tự thay Git, CI hay hệ thống triển khai**. CI vẫn làm việc build và publish, còn Nexus là nơi nhận artifact và phục vụ những lần download tiếp theo. Một số tính năng kiểm thử bảo mật, kiểm soát phát hành hay quảng bá phiên bản có thể cần sản phẩm bổ sung hoặc tích hợp riêng; không nên mặc định rằng việc lưu trên Nexus đồng nghĩa artifact đã được quét lỗ hổng hoặc phê duyệt.

### Các khái niệm cần biết

- **Repository:** Kho có tên, loại và định dạng cụ thể, ví dụ một Maven hosted repository hoặc một npm proxy repository.
- **Format:** Quy tắc của hệ sinh thái package, như Maven, npm và Docker. Không thể giả định một endpoint Maven phục vụ đúng giao thức Docker.
- **Component:** Đơn vị gói logic mà Nexus quản lý (tùy định dạng), chẳng hạn một package gắn với phiên bản.
- **Asset:** Tệp hoặc đối tượng thuộc component, ví dụ JAR, POM hoặc metadata liên quan. Mô hình hiển thị component/asset thay đổi theo format.
- **Blob store:** Vùng lưu dữ liệu nhị phân mà các repository được cấu hình sử dụng. Cấu hình và sao lưu blob store cần đồng bộ với dữ liệu/metadata quản lý repository.
- **Endpoint repository:** Địa chỉ client kết nối để tải hoặc publish. Với Docker, endpoint thường cần cấu hình connector hoặc reverse proxy phù hợp cho Docker Registry API.

Một cách hình dung luồng dữ liệu:

~~~mermaid
flowchart LR
    G["Git / mã nguồn"] --> C["CI: test, build, package"]
    C --> H["Nexus: hosted repositories"]
    U["Kho upstream bên ngoài"] --> P["Nexus: proxy repositories"]
    H --> R["Nexus: group repositories"]
    P --> R
    R --> D["CI tiêu thụ / nhà phát triển"]
    H --> CD["CD lấy artifact đã chọn"]
    CD --> E["Staging / Production"]
~~~

Sơ đồ là mô hình khái niệm. Trên thực tế, mỗi format có repository/endpoint riêng; CD cũng có thể lấy từ một group hoặc hosted repository tùy chính sách.

## 3. Hosted, proxy và group: ba loại repository trọng tâm

Đây là ba kiểu repository bạn sẽ gặp thường xuyên khi vận hành Nexus.

| Loại | Nó làm gì? | Trường hợp sử dụng | Publish vào đây? |
| --- | --- | --- | --- |
| **Hosted** | Lưu artifact do tổ chức chủ động đưa lên | JAR nội bộ, package npm nội bộ, Docker image của dịch vụ | **Có**, nếu format và quyền cho phép |
| **Proxy** | Đại diện cho kho upstream; tải và cache nội dung theo yêu cầu | Maven Central, npm registry công cộng, Docker registry upstream | **Không** dùng làm đích publish gói nội bộ |
| **Group** | Cung cấp một endpoint đọc tổng hợp từ nhiều repository thành viên cùng format | Cho developer/CI dùng một URL để resolve cả gói nội bộ và bên ngoài | Thông thường **không**; publish vào hosted đích |

### 3.1. Hosted repository: nơi lưu sản phẩm của đội ngũ

Ví dụ cấu hình Maven:

- **maven-releases**: nhận các phiên bản phát hành ổn định như 1.4.0.
- **maven-snapshots**: nhận các phiên bản đang phát triển như 1.5.0-SNAPSHOT.

Một nhóm Java build thư viện dùng chung, CI chạy kiểm thử rồi deploy JAR/POM vào hosted repository phù hợp. Các dự án khác có thể tải phiên bản đã publish mà không phải build lại từ source.

Với npm, bạn có thể dùng **npm-hosted** để publish package nội bộ. Với Docker, dùng **docker-hosted** để nhận image do pipeline build. Tên repository là tên quy ước ví dụ, không phải tên bắt buộc của Nexus.

### 3.2. Proxy repository: đầu mối cache dependency

Ví dụ **maven-central-proxy** trỏ đến Maven Central. Khi client yêu cầu một dependency mà cache chưa có hoặc cần kiểm tra lại theo quy tắc cache:

1. Client gửi yêu cầu đến endpoint Nexus.
2. Nexus tìm nội dung/metadata trong bộ nhớ đệm và áp dụng chính sách cache.
3. Khi cần, Nexus gửi yêu cầu đến upstream; nội dung phù hợp được lưu/cập nhật tại Nexus.
4. Nexus trả nội dung cho client.

Nhờ vậy, doanh nghiệp có thể giảm số lần truy cập trực tiếp Internet, tập trung kiểm soát upstream và cải thiện tốc độ của các lần tải lặp lại. **Proxy không có nghĩa “mọi dependency đều luôn tải được khi mất Internet”**: gói chưa có trong cache, metadata hết hạn hoặc nội dung bị xóa vẫn có thể cần upstream. Kết quả còn phụ thuộc cấu hình cache, mạng, quyền truy cập và trạng thái upstream.

### 3.3. Group repository: một URL cho nhiều nguồn đọc

Ví dụ **maven-public** gom **maven-releases**, **maven-snapshots** và **maven-central-proxy**. Client chỉ cần dùng một endpoint cho phần lớn thao tác resolve dependency.

Thứ tự member và quy tắc resolve có thể ảnh hưởng nguồn trả về khi trùng tọa độ gói. Tránh đặt cùng một tọa độ/phiên bản nhưng khác nội dung ở nhiều repository; thiết kế naming, versioning và thành viên group phải thống nhất.

**Quy tắc thực dụng:** client thường **đọc từ group**; pipeline **publish đến hosted**. Mỗi format nên được cấu hình endpoint đúng với client tương ứng. Group Docker có thể cần endpoint Docker riêng và cấu hình connector/reverse proxy.

## 4. Nexus đứng ở đâu trong chuỗi build và phát hành?

Giả sử công ty phát triển dịch vụ **inventory-api** phiên bản **1.4.0**.

1. **Commit và kích hoạt CI.** Developer đẩy commit; CI checkout đúng revision.
2. **Build và kiểm thử.** CI biên dịch, chạy test, đóng gói JAR và/hoặc Docker image.
3. **Định danh bản build.** Pipeline ghi nhận version, commit, build ID và checksum/image digest; có thể sinh SBOM hoặc provenance nếu quy trình yêu cầu.
4. **Publish lên hosted repository.** CI dùng tài khoản chỉ có quyền ghi cần thiết để upload artifact.
5. **Tiêu thụ qua Nexus.** Một pipeline khác tải đúng tọa độ Maven hoặc đúng image tag/digest. Dependency bên ngoài có thể được resolve qua proxy/group.
6. **Triển khai.** CD chọn artifact đã kiểm thử, rồi deploy cùng nội dung đó lần lượt qua các môi trường.
7. **Theo dõi và rollback.** Khi cần khôi phục, CD dùng lại phiên bản/digest đã được giữ trong kho.

Nguyên tắc vận hành quan trọng là **build một lần, triển khai nhiều lần**: cùng một artifact đã được kiểm chứng được đưa qua staging rồi production, thay vì build lại riêng ở mỗi môi trường và vô tình tạo nội dung khác nhau. Nexus góp phần bằng khả năng lưu và phân phối bản build, nhưng pipeline cần chủ động bảo đảm nhận diện và không ghi đè bản phát hành.

### Vì sao không chỉ dùng artifact tạm của CI?

Artifact tạm trên CI thường gắn với thời gian lưu của job, hệ thống runner hoặc quyền truy cập theo pipeline. Repository manager chuyên dụng cung cấp endpoint chuẩn cho từng package manager, quản trị truy cập, quản lý cache và chính sách lưu giữ độc lập với vòng đời của một CI job. Hai loại lưu trữ có thể cùng tồn tại: CI giữ log/báo cáo phục vụ kiểm thử; Nexus giữ sản phẩm cần chia sẻ, phát hành hoặc sử dụng lâu dài.

## 5. Ba ví dụ tương tác thực tế

Các URL dưới đây là **minh họa**. Đường dẫn repository, tên người dùng, endpoint Docker và chứng chỉ HTTPS phải khớp cấu hình Nexus thực tế. Không commit mật khẩu hoặc token vào Git; dùng cơ chế secret của CI.

### 5.1. Maven: publish JAR lên hosted, tải dependency từ group

Một dự án Maven có thể chỉ định đích deploy trong **pom.xml**:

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

Thông tin xác thực được cấp qua **settings.xml** ở môi trường build, với server ID trùng các ID trong cấu hình deploy:

~~~xml
<settings>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>CI_USER_FROM_SECRET</username>
      <password>CI_TOKEN_FROM_SECRET</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>CI_USER_FROM_SECRET</username>
      <password>CI_TOKEN_FROM_SECRET</password>
    </server>
  </servers>
</settings>
~~~

Đây là giá trị giữ chỗ; pipeline phải tạo/cấp file settings an toàn từ secret rồi hạn chế quyền đọc file. Một lệnh publish thông dụng là:

~~~bash
mvn -B -s /path/to/ci-settings.xml clean deploy
~~~

Lifecycle **deploy** của Maven chạy các pha cần thiết trước khi upload. Với bản thường như **1.4.0**, Maven dùng repository release; với **1.5.0-SNAPSHOT**, dùng snapshot repository theo cấu hình. Việc resolve dependency có thể cấu hình qua mirror/group trong settings.xml, chẳng hạn trỏ về **maven-public**; **distributionManagement** chỉ xác định đích publish, không tự cấu hình mọi lượt tải dependency.

### 5.2. npm: group để cài đặt, hosted để xuất bản

Ví dụ khi tổ chức có **npm-group** tổng hợp **npm-hosted** và **npm-proxy**:

~~~bash
npm ci --registry=https://nexus.example.com/repository/npm-group/
npm publish --registry=https://nexus.example.com/repository/npm-hosted/
~~~

Lệnh thứ nhất cài dependency theo lockfile và registry được cấu hình; lệnh thứ hai publish package hiện tại lên hosted registry với điều kiện tài khoản có quyền ghi và xác thực hợp lệ. Cần kiểm tra các URL được lưu trong lockfile, phạm vi package (scope), cấu hình auth/token và quy tắc version; đừng mặc định một thay đổi registry trên CLI sẽ tự sửa tất cả URL đã khóa trong lockfile.

### 5.3. Docker: publish image rồi pull đúng bản

Giả sử Docker hosted registry được công bố qua **nexus.example.com:5000** với TLS và Docker connector/reverse proxy đã cấu hình:

~~~bash
docker build -t inventory-api:1.4.0 .
docker tag inventory-api:1.4.0 nexus.example.com:5000/team/inventory-api:1.4.0
docker login nexus.example.com:5000
docker push nexus.example.com:5000/team/inventory-api:1.4.0
docker pull nexus.example.com:5000/team/inventory-api:1.4.0
~~~

Lệnh **docker login** sẽ yêu cầu thông tin xác thực trong môi trường tương tác; trong CI cần dùng secret và cách xác thực không làm lộ mật khẩu trong log (ví dụ tùy chọn **--password-stdin**). Không suy ra rằng đường dẫn Maven dạng **/repository/.../** cũng là địa chỉ Docker Registry API. Docker thường được truy cập qua host/port hoặc route của reverse proxy đã cấu hình riêng.

**Chú ý:** Docker **tag** có thể bị thay đổi để chỉ đến image khác nếu chính sách cho phép. Khi yêu cầu triển khai đúng nội dung bất biến, hãy ghi nhận **image digest** sau push và ưu tiên triển khai bằng digest, kết hợp quy định không ghi đè release.

## 6. Quản lý phiên bản, tính toàn vẹn và khả năng truy vết

Nexus lưu giữ phiên bản, nhưng chất lượng truy vết phụ thuộc cả cách tổ chức **đặt tên**, **xuất bản** và **ghi metadata** trong pipeline.

| Khía cạnh | Thực hành nên áp dụng | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Version | Dùng quy tắc nhất quán (Maven version, npm SemVer, Docker tag) | Không phân biệt bản thử nghiệm và bản phát hành |
| Bất biến | Không ghi đè phiên bản release; với container lưu digest | Cùng tên phiên bản nhưng nội dung thay đổi |
| Liên kết source-build | Gắn commit SHA, CI run ID và version vào build metadata hoặc hồ sơ phát hành | Không biết artifact đến từ mã nguồn nào |
| Tính toàn vẹn | Kiểm tra checksum/digest khi phân phối; dùng ký số/xác minh chữ ký khi quy trình yêu cầu | Không phát hiện nội dung sai hoặc bị thay đổi theo kỳ vọng |
| Truy cập | Tách quyền đọc, publish và quản trị; cấp quyền theo repository | Tài khoản build có thể xóa/sửa artifact ngoài phạm vi |
| Lưu giữ | Định nghĩa rõ thời hạn của snapshot, cache và release còn được triển khai | Hết dung lượng hoặc không còn bản để rollback |

**Release** và **snapshot** có ý nghĩa đặc biệt với Maven: release lý tưởng được phát hành một lần và giữ nguyên; snapshot phục vụ phát triển liên tục và có thể thay đổi theo build. Với npm, version được publish cần đi cùng chính sách không thay thế bản đã công bố. Với Docker, tag dễ đọc nhưng digest là định danh nội dung mạnh hơn.

Việc Nexus có thể lưu checksum hoặc hiển thị asset metadata **không thay thế** cho một quy trình quản trị nguồn gốc artifact. Chữ ký, SBOM, kiểm tra lỗ hổng và chính sách chặn phát hành cần được thiết kế theo yêu cầu của tổ chức; các khả năng cụ thể phụ thuộc phiên bản/edition và những công cụ tích hợp.

## 7. Khi vận hành Nexus cần quan tâm điều gì?

Mặc dù đây là bài tổng quan, vận hành artifact repository không dừng ở việc tạo ba loại repository.

### 7.1. Quyền và bí mật truy cập

- Cấp **quyền đọc** cho developer/CI tiêu thụ gói; cấp **quyền ghi** đúng hosted repository cho pipeline phát hành; giới hạn tài khoản quản trị.
- Dùng tài khoản dịch vụ hoặc token/credential lưu trong secret manager của CI, có chính sách thay vòng đời phù hợp.
- Bật HTTPS, quản lý chứng chỉ và hạn chế công khai repository nội bộ. Với Docker, kiểm tra TLS/connector và quyền của client tại endpoint registry.
- Ghi nhận các sự kiện publish, delete và lỗi xác thực từ log/giám sát phù hợp.

### 7.2. Dung lượng và chính sách lưu giữ

Hosted repository tích lũy bản build theo thời gian; proxy repository tích lũy nội dung cache. Cần định rõ chính sách nào áp dụng cho snapshot không còn dùng, cache cũ và bản phát hành đã hết hỗ trợ. Không áp dụng cleanup lên mọi repository một cách máy móc: một bản production đang chạy hoặc bản cần rollback có thể phải giữ lâu hơn bản thử nghiệm.

Việc dọn dẹp metadata/asset, blob và thu hồi dung lượng vật lý có thể có các bước/tác vụ khác nhau tùy cấu hình và phiên bản Nexus; sau khi thay chính sách cần theo dõi cả số artifact lẫn dung lượng lưu trữ thực tế.

### 7.3. Sao lưu và phục hồi

Khả năng khôi phục đòi hỏi sao lưu nhất quán **dữ liệu thành phần/metadata** và **blob store**, kèm cấu hình và thông tin cần thiết để dựng lại dịch vụ. Không thể coi việc chỉ sao chép riêng blob store là bản backup đầy đủ. Cách backup chính xác tùy phiên bản Nexus, kiến trúc lưu trữ và hướng dẫn tương ứng; cần thử restore định kỳ để kiểm chứng.

Một sự cố repository manager có thể chặn nhiều pipeline cùng lúc. Hệ thống vận hành nên giám sát dung lượng, thời gian phản hồi, tỷ lệ lỗi tải/publish, kết nối upstream, trạng thái dịch vụ và khả năng phục hồi.

### 7.4. Các lỗi thường gặp và hướng điều tra ban đầu

| Triệu chứng | Các giả thuyết cần kiểm tra trước |
| --- | --- |
| Maven trả **401/403** khi deploy | Sai credentials, server ID trong settings không khớp hoặc thiếu quyền ghi |
| Maven nhận **404** khi tải dependency | Sai URL/group, gói không tồn tại, version sai hoặc cấu hình thành viên group |
| npm cài dependency thất bại | Registry/auth config, lockfile, upstream proxy hoặc package/version không tồn tại |
| Docker push/pull lỗi | Host/port connector, TLS, quyền registry, tên image hoặc cấu hình reverse proxy |
| Tải gói công cộng chậm/timeout | Kết nối upstream, proxy/cache, DNS, hệ thống mạng hoặc dung lượng |
| Publish thành công nhưng không còn dung lượng | Blob store, cleanup, chính sách giữ lại phiên bản và tác vụ bảo trì |

Đọc chính xác HTTP status, log của client, log Nexus và đường dẫn repository trước khi sửa quyền hoặc xóa dữ liệu. **401** thường cần xem lại xác thực, còn **403** thường cần xem lại quyền; nhưng hành vi thực tế phụ thuộc luồng auth, reverse proxy và cách client gửi yêu cầu.

## 8. Mô hình triển khai mẫu cho một tổ chức

Một thiết kế khởi đầu có thể là:

| Format | Hosted | Proxy | Group dùng để đọc |
| --- | --- | --- | --- |
| Maven | maven-releases, maven-snapshots | maven-central-proxy | maven-public |
| npm | npm-hosted | npm-proxy | npm-group |
| Docker | docker-hosted | docker-proxy (khi cần) | docker-group (khi cần) |

Các tên trên chỉ minh họa. Mỗi format có cơ chế xác thực, endpoint và hành vi cache khác nhau; **không** trộn Maven/npm/Docker vào cùng một repository. Group có thể gồm nhiều hosted/proxy cùng format, nhưng việc chọn group cần xét chính sách và thứ tự member.

Ví dụ phân quyền:

- **Developer:** quyền đọc group; không có quyền xóa release.
- **CI build của thư viện:** quyền đọc dependency và publish vào hosted đúng format/team.
- **CD:** quyền đọc đúng artifact dùng để triển khai.
- **Quản trị Nexus:** quản lý repository, blob store, backup, cleanup, vai trò và kiểm tra vận hành.

Khi quy mô tăng, có thể tách repository theo nhóm sản phẩm, mức nhạy cảm hoặc môi trường phát hành. Việc tách phải giúp kiểm soát quyền và vòng đời, không nên tạo hàng loạt repository không có quy ước.

## 9. Bài tập tình huống

Một công ty có 15 dự án Java, ba frontend Node.js và năm dịch vụ chạy Docker. Hiện tại các job tự tải package trực tiếp từ Internet, còn JAR và image nội bộ được gửi qua thư mục dùng chung. Công ty muốn giảm tải lặp lại, phát hành có phiên bản, và rollback đáng tin cậy.

**Thiết kế tối thiểu với Nexus:**

1. Tạo **proxy** cho các nguồn bên ngoài được cho phép: Maven Central và npm upstream; thêm Docker proxy nếu thật sự cần.
2. Tạo **hosted** để nhận JAR release/snapshot, npm nội bộ và Docker image của các dịch vụ.
3. Tạo **group đọc** theo từng format để rút gọn cấu hình client, và quy định rõ pipeline publish thẳng vào hosted nào.
4. Cấu hình CI ghi version, commit, build ID và checksum/digest; chỉ cấp quyền publish phù hợp.
5. Thiết lập lưu giữ và backup: giữ các release đang dùng và bản rollback; dọn snapshot/cache theo chính sách đã kiểm tra.
6. Kiểm thử toàn tuyến: build → publish → download từ máy/CI khác → deploy staging → rollback về đúng bản cũ.

**Câu hỏi tự kiểm tra:**

- Nếu nhóm Java cần tải thư viện public và private qua cùng một URL, nên cấu hình loại repository nào, và vì sao?
- Nếu CI cần đưa JAR 1.4.0 của công ty lên Nexus, vì sao không publish vào proxy?
- Vì sao việc có image tag **1.4.0** vẫn chưa bảo đảm hai lần triển khai dùng cùng nội dung?
- Backup blob store nhưng bỏ qua metadata có thể gây vấn đề gì khi khôi phục?
- Khi mất kết nối Internet, vì sao một proxy có thể tải được dependency A nhưng không tải được dependency B?

## 10. Ghi nhớ

**Nexus Repository là điểm phân phối artifact giữa nơi tạo ra phần mềm và nơi tiêu thụ/triển khai phần mềm.** Hosted lưu sản phẩm nội bộ; proxy truy cập và cache kho upstream; group gom nguồn đọc theo format. Khi kết hợp với CI/CD, Nexus giúp phiên bản build có địa chỉ rõ ràng, được tái sử dụng giữa các môi trường và có thể kiểm soát quyền, thời hạn lưu giữ, tính toàn vẹn và quy trình phục hồi. Giá trị lớn nhất đến từ **quy trình phát hành nhất quán**: mỗi artifact có định danh, có dấu vết nguồn gốc, có chính sách lưu trữ và được triển khai đúng phiên bản đã kiểm chứng.
