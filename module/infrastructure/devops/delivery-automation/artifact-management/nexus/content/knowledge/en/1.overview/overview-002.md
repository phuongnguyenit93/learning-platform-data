# Bài toán phân phối thư viện nội bộ và phụ thuộc bên ngoài

## 1. Vì sao hệ thống phần mềm cần một nơi phân phối artifact?

Giả sử một công ty có hàng chục dịch vụ Java, ứng dụng web JavaScript và các dịch vụ chạy bằng container. Nhiều nhóm cùng phát triển:

- Thư viện Java `com.acme:pricing-core` chứa quy tắc tính giá, được nhiều dịch vụ Maven sử dụng.
- Gói npm `@acme/design-system` chứa các thành phần giao diện dùng chung cho nhiều ứng dụng.
- Docker image `payment-api` được xây dựng một lần rồi triển khai qua môi trường thử nghiệm, staging và production.
- Phụ thuộc bên ngoài như thư viện trên Maven Central, gói từ npm registry và image từ Docker Hub.

Khi một nhóm phát hành `pricing-core:1.4.2`, các nhóm khác cần biết **tải đúng phiên bản ở đâu, ai được phép tải, nội dung có bị thay đổi hay không và bản đó đã được kiểm chứng chưa**. Tương tự, một lần build không nên phụ thuộc hoàn toàn vào trạng thái tức thời của registry công cộng. Đây là bài toán **quản lý và phân phối artifact**, một mắt xích quan trọng của chuỗi build và phát hành (software delivery/supply chain).

**Artifact** là đầu ra được tạo hoặc đóng gói để phân phối, sử dụng lại hay triển khai: file `.jar`, `.pom`, `.tgz`, thư viện npm, Docker image, v.v. Artifact khác với mã nguồn: mã nguồn là đầu vào của quá trình build; artifact là kết quả mà một tiến trình khác có thể tiêu thụ mà không cần biên dịch lại từ đầu. **Repository** trong bài này là kho lưu trữ artifact, không đồng nghĩa với Git repository chứa mã nguồn.

| Thành phần | Ví dụ định danh | Điều cần kiểm soát |
| --- | --- | --- |
| Maven package | `com.acme:pricing-core:1.4.2` | `groupId`, `artifactId`, version, POM và các phụ thuộc bắc cầu |
| npm package | `@acme/design-system@2.3.0` | Tên gói, phạm vi (scope), version, metadata và tarball |
| Docker image | `registry.example.internal:5001/payment-api:1.3.0` | Registry, repository, tag; nên ghi nhận thêm **digest** bất biến |

Trong ví dụ này, `acme`, `nexus.example.internal` và `registry.example.internal` là **tên minh họa**, cần thay bằng tên và endpoint thực tế của tổ chức.

## 2. Hai luồng phân phối khác nhau nhưng liên quan chặt chẽ

### 2.1. Đẩy thư viện nội bộ cho các nhóm cùng sử dụng

Một nhóm phát triển thư viện dùng chung, chạy kiểm thử và tạo artifact có version. CI/CD công bố (publish/deploy) artifact đó lên kho nội bộ. Các dịch vụ khác khai báo phiên bản cần dùng và tải từ kho thay vì sao chép file thủ công hoặc trỏ thẳng tới thư mục build của nhóm tạo ra.

Luồng mong muốn là:

1. **Producer** (nhóm tạo thư viện) build, kiểm thử, gắn phiên bản và xuất bản artifact.
2. **Artifact repository** nhận artifact, lưu metadata, kiểm soát quyền ghi và cung cấp địa chỉ truy xuất ổn định.
3. **Consumer** (ứng dụng sử dụng) khai báo phụ thuộc, xác thực nếu cần, tải bản phù hợp và thực hiện build.
4. **Pipeline phát hành** sử dụng đúng artifact đã kiểm tra, có thể đối chiếu version, checksum hoặc digest.

Việc gửi file JAR qua chat, chép package vào một shared folder hay commit file build lên Git chỉ giải quyết thao tác chia sẻ trước mắt; các cách này thiếu cơ chế chuẩn để quản lý phiên bản, phụ thuộc bắc cầu, quyền truy cập và truy vết xuất bản ở quy mô nhiều nhóm.

### 2.2. Tải phụ thuộc bên ngoài một cách chủ động

Một dự án thường cần hàng chục hoặc hàng trăm package trực tiếp và gián tiếp từ Maven Central, npm registry hoặc Docker Hub. Nếu mọi runner CI đều truy cập trực tiếp Internet, tổ chức có thể gặp các vấn đề:

- Build chậm hoặc thất bại khi upstream chậm, gián đoạn, giới hạn lượt tải hoặc thay đổi chính sách truy cập.
- Các runner tải lặp lại cùng package, làm tăng lưu lượng ra Internet và khiến khó kiểm soát nguồn tải.
- Máy build ở môi trường hạn chế mạng không có đầu mối truy cập được phép.
- Khó biết phiên bản phụ thuộc nào đã đi qua hệ thống và áp dụng quy tắc kiểm soát tập trung.
- Khi tên package nội bộ trùng với package ngoài, cấu hình phân giải không đúng có thể tạo rủi ro **dependency confusion**.

Giải pháp là có một điểm truy xuất thống nhất cho công cụ build. Kho trung gian lấy artifact từ nguồn bên ngoài khi cần và lưu bản cache; ở lần tải sau, nó có thể trả từ cache theo chính sách metadata và thời hạn kiểm tra. **Cache làm tăng tính sẵn sàng, nhưng không cam kết mọi phụ thuộc sẽ tải được khi mất Internet**: một artifact chưa từng được cache hoặc cần kiểm tra metadata mới vẫn có thể cần upstream.

## 3. Những yêu cầu thực tế đối với hệ thống phân phối

| Bài toán | Biểu hiện nếu thiếu quản lý | Yêu cầu đặt ra |
| --- | --- | --- |
| Khả dụng | CI lỗi vì upstream gián đoạn hoặc máy phát hành nghỉ việc | Endpoint ổn định, cache phụ thuộc, sao lưu và phương án khôi phục |
| Nhất quán | Cùng tên/version nhưng nội dung thay đổi; nhiều nhóm dùng bản khác nhau | Version rõ ràng, khóa phụ thuộc và chính sách hạn chế ghi đè bản release |
| Bảo mật | Token public registry bị đưa vào mã nguồn; người dùng ghi đè thư viện chung | TLS, phân quyền đọc/ghi, secret do CI cấp, audit log |
| Tin cậy nguồn gốc | Không biết artifact nào do nội bộ build, artifact nào đến từ bên ngoài | Phân loại kho, kiểm soát nguồn upstream và dấu vết pipeline |
| Hiệu năng/chi phí | Nhiều runner lặp lại cùng lượt tải qua Internet | Proxy cache, theo dõi dung lượng, chính sách lưu giữ |
| Vận hành | Ổ đĩa đầy hoặc khôi phục thiếu metadata | Theo dõi dung lượng, cleanup phù hợp, backup/restore được thử nghiệm |

Không có một công cụ nào tự động bảo đảm tất cả các mục tiêu trên. Repository manager giúp tập trung lưu trữ và phân phối; **quy trình kiểm thử, quét lỗ hổng, chính sách chất lượng, ký và kiểm chứng artifact** vẫn cần được triển khai bằng các công cụ hoặc cơ chế phù hợp khác.

## 4. Sonatype Nexus Repository giải bài toán này ra sao?

Sonatype Nexus Repository là một **repository manager** có thể phục vụ nhiều định dạng artifact. Ba kiểu repository cốt lõi là:

| Kiểu kho | Chức năng | Ví dụ | Lưu ý |
| --- | --- | --- | --- |
| **Hosted** | Lưu artifact do tổ chức xuất bản | `maven-releases`, `npm-hosted`, `docker-hosted` | Đích **ghi/publish** cho producer; cần kiểm soát deploy và ghi đè |
| **Proxy** | Đại diện một registry bên ngoài và lưu cache | `maven-central-proxy`, `npmjs-proxy`, `dockerhub-proxy` | Phụ thuộc cấu hình upstream, cache, thời hạn làm mới metadata và mạng |
| **Group** | Cung cấp một endpoint **đọc** gom các kho cùng định dạng | `maven-public`, `npm-group`, `docker-group` | Consumer đọc qua group; thứ tự kho thành viên có thể ảnh hưởng cách tìm package |

Một group **không phải là kho lưu riêng** và thường **không phải đích deploy**. CI phải publish vào hosted thích hợp. Mỗi định dạng có hệ repository và endpoint tương ứng: không thể gộp Maven, npm và Docker vào cùng một group dùng chung giao thức.

```mermaid
flowchart LR
    Producer["Nhóm phát triển / CI publish"] --> Hosted["Hosted: artifact nội bộ"]
    Consumer["Ứng dụng / CI tải phụ thuộc"] --> Group["Group: endpoint đọc"]
    Group --> Hosted
    Group --> Proxy["Proxy: cache phụ thuộc ngoài"]
    Proxy --> Upstream["Maven Central / npm / Docker Hub"]
```

**Đọc sơ đồ:** Khi consumer yêu cầu `pricing-core:1.4.2`, group tìm trong hosted. Khi consumer yêu cầu một thư viện công cộng không có trong hosted, group có thể tìm qua proxy; proxy lấy từ upstream nếu cần. Cách tìm thực tế phụ thuộc cấu hình từng định dạng và thứ tự thành viên. Tổ chức cần tránh tên gói trùng hoặc thứ tự phân giải khiến nội dung không mong muốn được chọn.

### Phác thảo cấu trúc kho theo hệ sinh thái

| Hệ sinh thái | Hosted nội bộ | Proxy bên ngoài | Group cho consumer |
| --- | --- | --- | --- |
| Maven | `maven-releases`, `maven-snapshots` | `maven-central-proxy` | `maven-public` |
| npm | `npm-hosted` | `npmjs-proxy` | `npm-group` |
| Docker | `docker-hosted` | `dockerhub-proxy` | `docker-group` |

Với Maven, bản **release** như `1.4.2` cần có nội dung cố định. Bản **snapshot** như `1.5.0-SNAPSHOT` phục vụ thử nghiệm và có thể được xuất bản lại theo cấu hình; consumer cần hiểu rằng snapshot không phù hợp làm mốc triển khai bất biến. Docker tag như `1.3.0` chỉ là tên trỏ tới image và **về mặt kỹ thuật có thể được gán lại**; khi yêu cầu khả năng tái lập, nên lưu và triển khai theo `sha256` digest.

## 5. Ví dụ đầy đủ: phát hành một thư viện Maven dùng chung

Nhóm nền tảng phát triển `pricing-core` và cần cho dịch vụ `order-service` sử dụng. Giả sử Nexus có các repository Maven theo mô hình ở trên.

### Bước 1: Producer xác định nơi publish

Trong `pom.xml` của thư viện, `distributionManagement` chọn **hosted releases** cho bản ổn định và **hosted snapshots** cho bản phát triển:

```xml
<distributionManagement>
  <repository>
    <id>nexus-maven-releases</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-maven-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Pipeline gọi `mvn -B deploy` sau khi bảo đảm các bước kiểm thử/kiểm tra chất lượng bắt buộc đều đã đạt. Maven thực thi các giai đoạn lifecycle tương ứng và dùng thông tin trong `distributionManagement` để xuất bản package. Tài khoản CI cần quyền **ghi vào hosted** đích; không nên cấp quyền quản trị toàn bộ Nexus cho job publish.

Trong `settings.xml` dành cho CI, định danh `server.id` phải khớp với `id` ở `distributionManagement`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-maven-releases</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_TOKEN}</password>
    </server>
    <server>
      <id>nexus-maven-snapshots</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_TOKEN}</password>
    </server>
  </servers>
</settings>
```

Đây là cấu hình minh họa: CI cấp `NEXUS_USER` và `NEXUS_TOKEN` qua hệ thống quản lý secret. Không commit token thật hay `settings.xml` có mật khẩu vào Git; giới hạn quyền và xoay vòng credential theo chính sách tổ chức.

### Bước 2: Consumer sử dụng artifact đã phát hành

Trong `pom.xml` của `order-service`:

```xml
<dependency>
  <groupId>com.acme</groupId>
  <artifactId>pricing-core</artifactId>
  <version>1.4.2</version>
</dependency>
```

Maven có thể được cấu hình để tải qua group `maven-public` bằng một mirror trong `settings.xml` của runner:

```xml
<mirrors>
  <mirror>
    <id>nexus-maven-public</id>
    <mirrorOf>*</mirrorOf>
    <url>https://nexus.example.internal/repository/maven-public/</url>
  </mirror>
</mirrors>
```

`mirrorOf=*` hướng các yêu cầu repository của Maven qua mirror này, vì vậy group phải được cấu hình chứa **đủ nguồn được phép dùng** (kể cả repository plugin/phụ thuộc cần thiết và snapshot nếu tổ chức cho phép). Nếu group chỉ chứa release, các dự án cần snapshot sẽ không phân giải được dù snapshot có trên một hosted khác. Khi group yêu cầu đăng nhập, thêm một `<server>` có `id=nexus-maven-public` và quyền **đọc** tương ứng. Thông tin xác thực dành cho đọc nên tách khỏi tài khoản publish.

### Bước 3: Xác nhận khả năng truy vết

Từ `order-service` phải xác định được tối thiểu: version `pricing-core` đang dùng, pipeline đã phát hành version ấy, thời điểm publish và checksum của tệp được tải. Với release, nên **cấm redeploy/overwrite** sau khi phát hành thành công theo khả năng và chính sách cấu hình repository. Thay đổi mã nguồn yêu cầu tạo phiên bản mới, ví dụ `1.4.3`.

## 6. Ví dụ npm và Docker: cùng bài toán, giao thức khác nhau

### 6.1. Thư viện giao diện npm nội bộ

Gói `@acme/design-system@2.3.0` được publish vào hosted npm; các ứng dụng cài dependency qua group để lấy đồng thời gói nội bộ và gói công cộng:

```bash
# Từ dự án ứng dụng; group phục vụ việc cài dependency.
npm ci --registry=https://nexus.example.internal/repository/npm-group/

# Từ pipeline của thư viện; hosted là đích xuất bản.
npm publish --registry=https://nexus.example.internal/repository/npm-hosted/
```

Đối với npm, cần cấu hình xác thực tương ứng endpoint và tránh để token thật trong `.npmrc` được commit. `package-lock.json` có thể lưu URL `resolved` của registry ban đầu; trước khi tuyên bố mọi request đi qua Nexus, cần **kiểm tra lockfile và log mạng** của CI. `npm ci` cài theo lockfile, do đó việc chuyển `--registry` không luôn tự đổi các URL đã khóa.

Nên dùng tên có namespace rõ ràng (chẳng hạn scope `@acme`) và kiểm soát quyền publish. Việc có group riêng không tự loại bỏ rủi ro dependency confusion nếu tên nội bộ va chạm với registry ngoài hoặc trình quản lý package được cấu hình sai.

### 6.2. Phân phối image Docker qua registry nội bộ

Docker registry sử dụng endpoint theo **hostname và cổng** (hoặc hostname riêng), không vận hành giống đường dẫn `/repository/...` của Maven/npm trong lệnh Docker CLI. Ví dụ có endpoint hosted ghi ở cổng `5001` và group đọc ở cổng `5000`, được cấu hình với TLS và reverse proxy/connector phù hợp:

```bash
docker build -t registry.example.internal:5001/payment-api:1.3.0 .
docker login registry.example.internal:5001
docker push registry.example.internal:5001/payment-api:1.3.0

# Consumer kéo qua endpoint đọc nếu group đã gồm docker-hosted.
docker login registry.example.internal:5000
docker pull registry.example.internal:5000/payment-api:1.3.0
```

Hai tên đầy đủ khác nhau vì khác endpoint; image được publish vào hosted sẽ chỉ kéo qua group nếu group được cấu hình phục vụ cùng repository. Cần bảo đảm nền tảng triển khai có quyền pull, máy build có quyền push, và ghi nhận **image digest** để xác định chính xác nội dung đã phát hành. Khi chuyển từ staging sang production, ưu tiên promote/deploy cùng image đã kiểm tra thay vì build lại từ một nhánh Git có thể thay đổi.

## 7. Từ mô hình kho đến quy trình CI/CD có kiểm soát

Một quy trình triển khai thực tế thường gồm hai đường chính:

**Đường publish nội bộ:** mã nguồn → build/test/scan → tạo artifact có version → publish vào hosted → lưu thông tin phiên bản, checksum/digest, pipeline và commit nguồn → cho consumer tải.

**Đường consume:** đọc manifest (`pom.xml`, `package.json`, Docker reference) và lockfile nếu có → gửi yêu cầu tới group → group tìm hosted hoặc proxy → proxy kiểm tra cache và upstream theo cấu hình → trả artifact về runner.

Các nguyên tắc cần áp dụng xuyên suốt:

1. **Phân quyền tối thiểu:** tách quyền đọc, publish và quản trị; các job CI dùng credential riêng và chỉ được phép ghi đúng kho.
2. **Tái lập build:** cố định dependency theo version, lockfile hoặc digest; quản lý plugin, base image và phụ thuộc bắc cầu; hạn chế dùng version động hoặc `latest` ở pipeline phát hành.
3. **Kiểm soát nội dung:** áp dụng kiểm thử, quét lỗ hổng, kiểm tra license và chính sách phê duyệt ở các bước phù hợp. Việc một gói được cache trong Nexus **không có nghĩa** gói đó an toàn hoặc được phép sử dụng theo mọi license.
4. **Quản lý lifecycle:** tách snapshot khỏi release, hạn chế overwrite release, xác định thời gian giữ artifact và thời hạn dọn cache. Không tự động xóa bản đang được production sử dụng.
5. **Khôi phục:** sao lưu nhất quán **cả metadata/cơ sở dữ liệu và blob store**, cùng cấu hình, secret cần thiết theo quy trình vận hành; thử restore định kỳ. Chỉ sao chép một thư mục chứa binary mà không có metadata có thể không đủ để khôi phục.
6. **Quan sát:** theo dõi tỷ lệ thành công tải artifact, độ trễ, lỗi kết nối upstream, dung lượng lưu trữ, tốc độ tăng cache và các lỗi xác thực.

### Những nhầm lẫn hay gặp

| Cách làm dễ gây lỗi | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Publish vào group thay vì hosted | Yêu cầu deploy thất bại | Chỉ publish vào hosted đã cấp quyền ghi |
| Coi snapshot hoặc Docker tag là bất biến | Môi trường khác nhau có thể chạy nội dung khác nhau dù nhãn giống nhau | Dùng release bất biến và Docker digest cho phát hành |
| Cho tất cả CI dùng tài khoản admin Nexus | Lộ secret có thể tác động toàn bộ kho | Dùng tài khoản/token theo ứng dụng, quyền tối thiểu |
| Thêm mọi upstream vào group mà không kiểm soát tên | Khó truy nguyên package được chọn; nguy cơ xung đột tên | Chuẩn hóa namespace, kiểm tra thứ tự member và policy nguồn |
| Xóa artifact chỉ dựa theo tuổi | Không thể rollback hoặc dựng lại bản cũ | Xác định retention theo vòng đời triển khai và nhu cầu audit |
| Coi proxy cache là bản sao đầy đủ của upstream | Build offline lỗi với gói chưa cache | Kiểm tra phạm vi cache và kế hoạch vận hành khi upstream không sẵn sàng |

## 8. Tình huống xử lý sự cố thường gặp

**Tình huống A — CI nhận `401 Unauthorized` hoặc `403 Forbidden` khi publish.** Kiểm tra job dùng đúng endpoint hosted, credential có được cấp và còn hiệu lực, `server.id` trong Maven có khớp không, npm token gắn đúng URL registry không, và role có quyền deploy hay chỉ quyền read. Với Docker, kiểm tra `docker login` thực hiện trên đúng host/cổng dùng để push. Phân biệt lỗi **xác thực** (ai đang kết nối) với lỗi **phân quyền** (tài khoản được làm gì).

**Tình huống B — Dependency công cộng trả `404 Not Found`.** Kiểm tra định danh và version, định dạng repository, danh sách/thứ tự thành viên group và upstream URL. Một proxy có thể cache kết quả không tìm thấy (negative cache), vì vậy ngay cả khi upstream vừa xuất hiện package mới, metadata hoặc negative-cache TTL có thể làm việc thử lại chưa thành công. Chỉ vô hiệu hóa/xóa cache có chủ đích sau khi đã xác định nguyên nhân; không xóa tràn lan kho blob.

**Tình huống C — Cùng version nhưng các runner có hành vi khác nhau.** Kiểm tra snapshot hoặc tag có bị thay đổi, dependency lockfile, mirror/registry config, cache cục bộ, metadata và digest. Với npm, tìm URL `resolved` còn trỏ thẳng ra Internet; với Maven, xem effective settings và các repository được mirror; với Docker, so sánh digest thay vì chỉ tag.

**Tình huống D — CI tải chậm, `5xx` hoặc timeout.** Xác minh tải từ cache hay đang liên lạc upstream, tình trạng mạng/TLS/DNS, giới hạn của registry bên ngoài, dung lượng và tài nguyên Nexus. Đo độ trễ và tỷ lệ lỗi trước khi chỉnh cache timeout hoặc tăng dung lượng; tăng thời hạn cache có thể cải thiện hiệu năng nhưng kéo theo độ trễ khi nhận metadata mới.

## 9. Thiết kế một mô hình tối thiểu và kiểm tra kết quả

Với tổ chức mới áp dụng Nexus, có thể bắt đầu bằng `maven-releases`, `maven-snapshots`, `maven-central-proxy` và `maven-public` cho Java; mở rộng từng bộ hosted/proxy/group cho npm hoặc Docker khi có nhu cầu. Tạo tài khoản `ci-publisher` được ghi vào hosted cụ thể và `ci-consumer` chỉ đọc qua group; công bố endpoint, quy tắc version, quy trình cấp quyền và kế hoạch cleanup/backup.

**Bài thực hành đề xuất:** phát hành bản `com.acme:pricing-core:1.4.2` từ một pipeline mẫu, cấu hình một ứng dụng khác tải qua `maven-public`, chạy build trên runner mới, rồi thử ngắt kết nối upstream trong môi trường lab để quan sát sự khác nhau giữa phụ thuộc **đã cache** và **chưa cache**. Tiếp đó thử publish lại cùng release để xem chính sách ghi đè có hoạt động và xác nhận tài khoản consumer không có quyền publish.

Kết quả có thể được đánh giá bằng các câu hỏi kiểm chứng:

- Consumer có khai báo được **một endpoint đọc ổn định** và vẫn giải quyết đúng thư viện nội bộ lẫn phụ thuộc công cộng không?
- Từ artifact đang dùng có truy được **phiên bản, nguồn publish và nội dung chính xác** qua checksum/digest không?
- Chỉ pipeline/tài khoản được ủy quyền mới có thể xuất bản; bản release đã phát hành có được bảo vệ khỏi ghi đè không?
- Khi upstream tạm ngừng, bản đã cache vẫn có thể tải theo chính sách, và giới hạn của cache có được ghi nhận rõ ràng không?
- Kho có chính sách lưu giữ, sao lưu, khôi phục và theo dõi dung lượng để vận hành lâu dài không?

Khi trả lời được các câu hỏi đó, Nexus đã trở thành một điểm phân phối artifact có quản lý trong chuỗi CI/CD: thư viện nội bộ có kênh phát hành rõ ràng, phụ thuộc bên ngoài được truy xuất có kiểm soát, và quá trình build/triển khai có cơ sở tốt hơn để tái lập và kiểm tra nguồn gốc.
