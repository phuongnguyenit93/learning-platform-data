# Hiểu tác động khi cùng tọa độ xuất hiện ở nhiều kho trong Nexus Repository

## 1. Tình huống mở đầu: cùng tên, cùng phiên bản, khác nội dung

Nhóm Platform phát hành thư viện Maven:

~~~text
com.example.platform:payment-client:2.4.0
~~~

vào Nexus hosted repository `maven-releases`. Một repository thành viên khác của cùng Maven group cũng có artifact mang tọa độ **giống hệt**. Ví dụ một kho `maven-partner-proxy` đã cache một bản được nhà cung cấp phát hành dưới tên `com.example.platform:payment-client:2.4.0`, nhưng file JAR bên trong **không giống** bản của Platform.

Người dùng chỉ khai báo một endpoint:

~~~text
https://nexus.example.internal/repository/maven-public/
~~~

Vậy Maven hay Gradle sẽ tải bản nào? Có phải tất cả request cho cùng tọa độ đều luôn chọn một repository? Đổi thứ tự thành viên group có sửa được toàn bộ cache đang tồn tại không? Nếu CI build hôm qua nhận một JAR và hôm nay lại nhận JAR khác, ta tìm nguyên nhân ở đâu?

Đây là vấn đề **trùng tọa độ giữa các repository** (*coordinate collision*). Nó ảnh hưởng đến khả năng tái hiện build, lựa chọn nguồn phụ thuộc, tính toàn vẹn của artifact và mức độ an toàn của chuỗi cung ứng phần mềm.

Bài thuộc chương **Group và định tuyến** của nội dung học vận hành **Sonatype Nexus Repository**: quản lý artifact qua hosted/proxy/group, Maven, npm, Docker, CI/CD, retention, phân quyền và xử lý sự cố. Đề bài trực tiếp là **hiểu tác động khi cùng tọa độ xuất hiện ở nhiều kho**. Các ví dụ dưới đây tập trung vào việc phát hiện và ngăn xung đột, chứ không coi thay thứ tự group là một phương pháp thay thế cho quản trị namespace.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tọa độ artifact**, tên repository, asset path, metadata và checksum/digest.
2. Giải thích vì sao nhiều repository thành viên có thể cung cấp **cùng đường dẫn hoặc danh tính package**, kể cả khi byte khác nhau.
3. Hiểu vai trò và giới hạn của **thứ tự repository thành viên** trong Nexus group.
4. Mô tả tác động của cache, metadata, client resolver và quyền truy cập đối với kết quả đọc.
5. Phân tích các dạng xung đột tương tự ở **Maven, npm và Docker** mà không áp dụng nhầm quy tắc của định dạng này cho định dạng khác.
6. Kiểm chứng đường đọc thực tế qua hosted/proxy/group bằng checksum/digest và bằng chứng từ log.
7. Đề xuất thiết kế group, phân quyền, quy tắc namespace, routing và migration giúp giảm trùng tọa độ.

> **Giới hạn phiên bản:** hành vi tìm member, gộp metadata, caching và format-specific resolution phụ thuộc phiên bản Nexus Repository, trạng thái repository, yêu cầu client và các loại asset liên quan. Đừng tuyên bố chỉ dựa vào tên group rằng “member đứng đầu luôn thắng trong mọi trường hợp”. Hãy dùng các phép thử với **asset cụ thể** và log để chứng minh kết quả trên hệ thống được quản trị.

## 2. Tọa độ, repository và byte là ba khái niệm độc lập

### 2.1. Với Maven

Tọa độ Maven thường có:

~~~text
groupId    = com.example.platform
artifactId = payment-client
version    = 2.4.0
packaging  = jar
classifier = (không có)
~~~

Cùng một tọa độ có thể tồn tại trong nhiều repository:

~~~text
maven-releases        (hosted)
maven-partner-proxy   (proxy)
maven-legacy          (hosted)
~~~

Ví dụ asset JAR có đường dẫn Maven:

~~~text
com/example/platform/payment-client/2.4.0/payment-client-2.4.0.jar
~~~

Nếu cả ba member đều trả nội dung tại cùng **asset path**, thì việc group phục vụ đường dẫn nào trở thành vấn đề chọn **nguồn**. Tên repository không phải một phần của `groupId:artifactId:version`, do đó client có thể không phát hiện sự trùng lặp khi chỉ nhìn dependency notation.

### 2.2. Component khác asset và metadata

| Đối tượng | Ví dụ | Vai trò trong xung đột |
| --- | --- | --- |
| **Repository** | `maven-releases` | Nguồn chứa artifact |
| **Component** | `payment-client:2.4.0` | Đơn vị package/version theo định dạng |
| **Asset** | `payment-client-2.4.0.jar` | Byte cụ thể được tải |
| **Metadata** | `payment-client-2.4.0.pom`, `maven-metadata.xml` | Mô tả module, phiên bản, thông tin phục vụ resolution |
| **Checksum** | SHA-256 của JAR/POM | Kiểm tra hai nguồn có cùng byte hay không |
| **Consumer cache** | Maven local repository, Gradle cache | Có thể tiếp tục phục vụ nội dung tải trước đó |

Một Maven component có thể có **nhiều asset**: POM, JAR, sources, Javadoc, checksum và metadata liên quan. Chỉ kiểm tra JAR là chưa đủ để bảo đảm một package đồng nhất: POM ở kho này có thể khai báo dependency khác POM ở kho kia.

### 2.3. Khi nào thật sự có xung đột?

Hai repository cùng có `com.example.platform:payment-client:2.4.0` chưa chắc gây hỏng build. Cần phân loại:

| Tình huống | Rủi ro chính | Hướng đánh giá |
| --- | --- | --- |
| Cùng tọa độ, mọi asset có byte giống hệt | Dữ liệu trùng lặp, khó xác định nguồn chính, tăng chi phí vận hành | Xác định authoritative source và kế hoạch hợp nhất |
| Cùng tọa độ, **JAR khác byte** | Build khác nhau dù khai báo cùng version | Sự cố toàn vẹn artifact và khả năng tái lập |
| Cùng JAR nhưng **POM khác** | Dependency graph, license hoặc metadata thay đổi | So sánh toàn bộ asset cần thiết |
| Hai member chỉ chứa một phần asset của cùng version | Có nguy cơ kết quả không đầy đủ hoặc không nhất quán | Kiểm tra từng đường dẫn/asset, tránh giả định lựa chọn ở mức component là nguyên tử |
| Cùng package nhưng version khác nhau | Có thể là use case bình thường | Xét metadata, dynamic versions và chính sách release |
| Cùng tên version SNAPSHOT | Nội dung có thể đổi theo thời gian theo cơ chế Maven | Xem metadata timestamped snapshot và update policy |

Điểm khác biệt cốt lõi là **một tọa độ phải có nguồn có thẩm quyền và ý nghĩa ổn định** nếu đó là release phục vụ production.

## 3. Nexus group chọn nguồn như thế nào?

### 3.1. Group là điểm đọc, không phải kho copy mọi dữ liệu

Một Maven group ví dụ:

~~~text
maven-public (maven2 / group)
  1. maven-releases       (hosted)
  2. maven-partner-proxy  (proxy)
  3. maven-central-proxy  (proxy)
~~~

Consumer sử dụng:

~~~text
https://nexus.example.internal/repository/maven-public/
~~~

Nexus xem các repository thành viên để đáp ứng request theo cơ chế routing của **group** và định dạng tương ứng. Nhìn chung, **thứ tự member** có ý nghĩa đối với cách nhóm tìm nguồn đủ điều kiện trả asset. Khi có cùng đường dẫn ở nhiều thành viên, thứ tự có thể ảnh hưởng nguồn được trả cho một request cụ thể.

Tuy nhiên, kết quả còn phụ thuộc loại request, tình trạng cache/metadata, trạng thái member, path có tồn tại hay không, quyền truy cập, cơ chế đánh giá của phiên bản Nexus và hành vi resolver của client.

### 3.2. Vì sao không thể chỉ nói “repository đầu tiên luôn thắng”?

Hãy phân biệt ba yêu cầu:

1. **GET một JAR có đường dẫn chính xác**: có thể quan sát member nào thực sự phục vụ byte khi có nhiều nguồn cùng trả được.
2. **GET `maven-metadata.xml`**: metadata có ý nghĩa riêng; tùy định dạng và cách Nexus xử lý group, phản hồi có thể dựa trên nhiều member, cache hoặc quy tắc tổng hợp, thay vì đơn thuần “file metadata từ member đầu tiên”.
3. **Resolve dependency theo version động/SNAPSHOT**: Maven hoặc Gradle có thể truy vấn nhiều metadata/asset và dùng cache, update policy hay quy tắc chọn version riêng.

Vì vậy, thứ tự member là **một tín hiệu cấu hình quan trọng**, nhưng kết luận về tính nhất quán phải dựa trên **đường dẫn POM/JAR/metadata cụ thể và client thật**.

### 3.3. Sơ đồ một group có tọa độ trùng nhau

~~~mermaid
flowchart TD
  C["Maven / Gradle consumer"] --> G["maven-public group"]
  G --> R1["1. maven-releases (hosted)"]
  G --> R2["2. maven-partner-proxy (proxy)"]
  R1 -->|"GAV payment-client:2.4.0"| A["JAR SHA-256 = A"]
  R2 -->|"Cùng GAV payment-client:2.4.0"| B["JAR SHA-256 = B"]
  A --> Q{"A có bằng B?"}
  B --> Q
  Q -->|"Không"| X["Xung đột nội dung: cần xác định nguồn chính"]
  Q -->|"Có"| Y["Cùng byte nhưng vẫn nên xác định ownership"]
~~~

Sơ đồ mô tả **hai ứng viên** trong cùng group, không khẳng định Nexus sẽ luôn tải cả hai hoặc chọn theo phép so sánh hash. Nexus **không tự thực hiện phép đối chiếu SHA-256 giữa mọi member trước khi phục vụ mỗi request** theo mô hình trên. Đó là công việc kiểm chứng của người vận hành.

## 4. Ví dụ truy cập cùng một Maven asset từ ba URL

Cho package:

~~~text
com.example.platform:payment-client:2.4.0
~~~

đường dẫn JAR là:

~~~text
com/example/platform/payment-client/2.4.0/payment-client-2.4.0.jar
~~~

Ba URL:

~~~text
Hosted:
https://nexus.example.internal/repository/maven-releases/com/example/platform/payment-client/2.4.0/payment-client-2.4.0.jar

Proxy:
https://nexus.example.internal/repository/maven-partner-proxy/com/example/platform/payment-client/2.4.0/payment-client-2.4.0.jar

Group:
https://nexus.example.internal/repository/maven-public/com/example/platform/payment-client/2.4.0/payment-client-2.4.0.jar
~~~

Nếu từng repository cho phép tài khoản kiểm thử đọc, lấy và đối chiếu ba file. Với hệ thống private, sử dụng credential store hoặc công cụ bảo vệ secret theo chính sách nội bộ; ví dụ lệnh dưới đây chỉ phù hợp khi endpoint được quyền đọc không cần truyền secret trên command line:

~~~bash
curl --fail --location --silent --show-error \
  --output hosted.jar \
  "https://nexus.example.internal/repository/maven-releases/com/example/platform/payment-client/2.4.0/payment-client-2.4.0.jar"

curl --fail --location --silent --show-error \
  --output partner.jar \
  "https://nexus.example.internal/repository/maven-partner-proxy/com/example/platform/payment-client/2.4.0/payment-client-2.4.0.jar"

curl --fail --location --silent --show-error \
  --output group.jar \
  "https://nexus.example.internal/repository/maven-public/com/example/platform/payment-client/2.4.0/payment-client-2.4.0.jar"

sha256sum hosted.jar partner.jar group.jar
~~~

Lệnh `sha256sum` thường có trên Linux/macOS hoặc shell tương ứng. Trên Windows PowerShell có thể dùng `Get-FileHash -Algorithm SHA256`. **Đừng so sánh một response lỗi HTML với JAR**: `--fail` giúp phát hiện nhiều lỗi HTTP, nhưng vẫn nên kiểm tra status, kích thước, Content-Type và việc công cụ tải thành công.

### 4.1. Đọc kết quả

Giả sử kết quả minh họa:

| Đường tải | SHA-256 rút gọn *minh họa* | Kết luận |
| --- | --- | --- |
| Hosted `maven-releases` | `aaaa...` | Ứng viên A |
| Proxy `maven-partner-proxy` | `bbbb...` | Ứng viên B |
| Group `maven-public` | `aaaa...` | Ở lần thử này group trả byte giống A |

Không suy ra từ một lần đo rằng **mọi lần tải hoặc mọi asset đều luôn lấy A**. Cần lặp lại trong điều kiện có kiểm soát, đọc POM, metadata, đối chiếu log và ghi trạng thái cache/client. Khi sửa member order, kết quả cũ trong cache có thể tiếp tục làm nhiễu phép thử.

### 4.2. Phải so thêm POM và metadata

Với cùng version, hãy đối chiếu ít nhất:

~~~text
payment-client-2.4.0.pom
payment-client-2.4.0.jar
payment-client-2.4.0-sources.jar (nếu phát hành)
payment-client-2.4.0-javadoc.jar (nếu phát hành)
~~~

POM khai báo dependencies và các thông tin Maven quan trọng; hai JAR cùng byte nhưng POM khác nhau có thể làm **dependency graph khác nhau**. Metadata version như `maven-metadata.xml` cần xem riêng theo đúng vai trò của nó, nhất là khi consumer dùng dynamic versions/SNAPSHOT.

## 5. Thứ tự member: hữu ích nhưng không phải kiểm soát đủ mạnh

### 5.1. Chọn thứ tự theo mục đích

Giả sử tổ chức muốn nội bộ có ưu tiên khi consumer dùng một Maven group chung. Có thể đề xuất:

~~~text
maven-public
  1. maven-releases
  2. maven-snapshots
  3. maven-central-proxy
~~~

Thiết kế này tạo **ý định ưu tiên nguồn nội bộ** cho các request phù hợp. Tuy nhiên, không nên coi đây là bảo đảm an toàn nếu package nội bộ còn có thể xuất hiện ở Maven Central, metadata bị trùng hoặc client đã lưu nội dung từ nguồn khác.

Khi group gồm nhiều proxy upstream, một nhà cung cấp thay dữ liệu trên remote hoặc một cache member chưa cập nhật cũng có thể tạo kết quả khác kỳ vọng. Trước khi đưa group vào production, phải kiểm tra xung đột theo tọa độ, trust boundary và quyền.

### 5.2. Những yếu tố khiến đổi thứ tự không tạo kết quả như mong đợi

| Yếu tố | Hiệu ứng | Cách kiểm tra |
| --- | --- | --- |
| **Gradle dependency cache** | Gradle có thể dùng artifact đã lưu, không gọi Nexus | Thử trên runner/client có cache phù hợp; kiểm tra request thực |
| **Maven local repository** | Maven có thể tái sử dụng JAR/POM đã tải | Xác minh file local và thử resolve trong môi trường sạch |
| **Nexus proxy cache** | Proxy có thể phục vụ bản đã cache hoặc metadata chưa cập nhật | So request direct proxy, cache policy và remote state |
| **Negative cache** | Request trước đã 404, asset mới có thể chưa hiện ra | Xem not-found cache/TTL và log theo thời điểm |
| **Metadata/version resolution** | Client chọn version dựa trên metadata có thể khác nguồn JAR | Kiểm tra `maven-metadata.xml`, POM và version đã chọn |
| **Repository bị offline hoặc lỗi** | Thành viên không đáp ứng như trạng thái mong muốn | Xem trạng thái và log của member |
| **RBAC/quyền đọc** | Tài khoản nhìn thấy/đọc được phạm vi khác nhau | So vai trò và HTTP status cùng endpoint |
| **Nexus group membership** | Kho nội bộ có thể chưa được thêm vào group | Kiểm tra danh sách thành viên được lưu |
| **Routing rule trên proxy** | Có thể chặn việc truy vấn một path tới upstream | Xem rule và kết quả kiểm thử request cụ thể |

Thứ tự là cấu hình **lựa chọn nguồn theo nhóm**; để có quy tắc “namespace này chỉ ở hosted nội bộ”, giải pháp có thể cần **group tách nguồn, filter phía client và quản trị upstream**.

## 6. Maven: trùng phiên bản release nguy hiểm thế nào?

### 6.1. Cùng GAV, khác byte, không còn build tái lập

Hai service dùng cùng dependency:

~~~xml
<dependency>
  <groupId>com.example.platform</groupId>
  <artifactId>payment-client</artifactId>
  <version>2.4.0</version>
</dependency>
~~~

Service A có cache JAR với checksum A; Service B trên runner sạch nhận JAR với checksum B. Cả hai báo đang dùng `2.4.0`, nhưng runtime có thể khác nhau. Điều này gây khó cho:

- Tái hiện lỗi và điều tra sự cố.
- Đánh giá lỗ hổng, SBOM và license của artifact.
- Ký/phê duyệt release và kiểm tra tính toàn vẹn.
- Rollback từ version đã phát hành.
- Audit CI để xác định commit và pipeline tạo byte hiện tại.

Đặc biệt, nếu POM và JAR khác nguồn, dependency graph hoặc API có thể bất nhất; hãy kiểm tra **từng asset**, không chỉ xem tọa độ ở giao diện Browse.

### 6.2. Policy `Disable redeploy` bảo vệ một hosted, không bảo vệ mọi nguồn

Ví dụ `maven-releases` dùng:

~~~text
Version policy:    Release
Deployment policy: Disable redeploy
~~~

Chính sách này giúp ngăn ghi đè một **asset/path đã tồn tại trong hosted** qua luồng deploy thông thường. Nhưng nó **không ngăn** một repository hosted khác, proxy cache khác hoặc upstream registry tạo artifact có cùng GAV.

Vì thế, để bảo vệ release phải phối hợp:

1. Chính sách không ghi đè ở hosted chính.
2. Quyền CI publisher tối thiểu.
3. Quy ước namespace và nguồn có thẩm quyền.
4. Thiết kế group tránh các nguồn trùng phạm vi.
5. Kiểm tra hash/provenance trước và sau publish.
6. Cơ chế dependency locking/verification khi cần.

Không thể chữa một xung đột nhiều nguồn chỉ bằng `Disable redeploy` trên một repository.

### 6.3. Cùng version nhưng khác classifier

Các asset Maven có thể phân biệt bằng **classifier**:

~~~text
payment-client-2.4.0.jar
payment-client-2.4.0-sources.jar
payment-client-2.4.0-tests.jar
~~~

Cùng một GAV cơ bản nhưng classifier khác **không tự động** là xung đột: đây có thể là các asset hợp lệ của cùng component. Tuy nhiên, nếu cùng **đường dẫn classifier** ở nhiều member mà nội dung khác nhau, vẫn cần xác định bản được phép sử dụng. So sánh chính xác **groupId, artifactId, version, packaging/extension, classifier** và nội dung liên quan trước khi kết luận.

### 6.4. Mối quan hệ giữa metadata và phiên bản động

Khai báo Gradle:

~~~kotlin
implementation("com.example.platform:payment-client:2.+")
~~~

hoặc Maven snapshot có thể phải truy vấn metadata để xác định version/bản build. Với nhiều nguồn, metadata có thể mang danh sách phiên bản hay timestamp khác nhau. Hành vi tổng hợp metadata Maven trong Nexus group và logic chọn version ở client phải được kiểm chứng theo phiên bản và format.

Với release CI, ưu tiên version cố định và cơ chế verification. Không dùng `2.+` trong production khi yêu cầu tái hiện chính xác, nhất là khi group có nhiều nguồn có thể xuất bản cùng namespace.

## 7. SNAPSHOT: trùng tọa độ có thể là hành vi dự kiến nhưng vẫn rủi ro

Maven dùng base version như:

~~~text
2.5.0-SNAPSHOT
~~~

và có thể tạo asset timestamped:

~~~text
payment-client-2.5.0-20261130.010100-1.jar
payment-client-2.5.0-20261130.021500-2.jar
maven-metadata.xml
~~~

Trong một hosted snapshot, sự thay đổi metadata/timestamp giữa các lần build có thể là **hành vi bình thường**. Nhưng nếu `2.5.0-SNAPSHOT` xuất hiện ở **hai hosted khác nhau**, mỗi nơi có metadata khác nhau, consumer qua group có thể nhận bản không như ý định của CI.

Bảng phân biệt:

| Trường hợp | Có bình thường không? | Cần làm gì? |
| --- | --- | --- |
| Một hosted snapshot có nhiều timestamped builds | Thường phù hợp Maven snapshot | Thiết kế retention, theo dõi build |
| Hai hosted snapshot cùng base version do **cùng pipeline** publish hai bản khác nhau | Có thể là thiết kế thiếu ranh giới | Chọn một đích publish rõ ràng |
| Hosted nội bộ và proxy chứa cùng base SNAPSHOT từ hai producer | Rủi ro nguồn gốc và metadata | Tách nguồn hoặc kiểm soát namespace |
| Snapshot bị cleanup rồi consumer còn cache metadata cũ | Có thể dẫn tới 404 | Kiểm tra update policy, metadata và cleanup |
| Production chỉ khai báo `2.5.0-SNAPSHOT` | Khó tái hiện và rollback | Sử dụng release bất biến hoặc pin bản cụ thể |

Nếu cần truy vết một phiên bản snapshot, ghi **timestamp/build number, CI run và checksum**, không chỉ ghi base version.

## 8. npm: cùng `name@version` giữa nhiều registry

npm không dùng `groupId:artifactId:version` như Maven. Danh tính package có thể là:

~~~text
@company/ui-kit@2.1.0
~~~

Một Nexus npm group có thể kết hợp:

~~~text
npm-group (group)
  - npm-hosted (hosted)
  - npm-npmjs-proxy (proxy)
~~~

Nếu cùng **`@company/ui-kit@2.1.0`** tồn tại ở hosted và upstream/proxy, cần kiểm tra cách Nexus npm group phục vụ **package metadata**, **tarball** và các trường liên quan đến version, dist-tag. Đừng suy từ hành vi Maven `GET ...jar` rằng npm metadata luôn được chọn y như một file đơn lẻ.

### 8.1. Ví dụ xung đột npm

| Nguồn | Package | Nội dung | Nguy cơ |
| --- | --- | --- | --- |
| `npm-hosted` | `@company/ui-kit@2.1.0` | Tarball A | Bản do CI nội bộ phát hành |
| `npm-npmjs-proxy` | `@company/ui-kit@2.1.0` | Tarball B | Bản cùng tên/version từ upstream |
| `npm-group` | Cùng package | Phụ thuộc routing và metadata thực tế | Consumer có thể tải không đúng nguồn mong muốn |

Điều tra cần ghi chính xác `name`, `version`, nguồn registry, `dist.tarball`, `dist.integrity` (nếu hiện diện) và nội dung tarball. Một `npm install` thành công không chứng minh package là bản nội bộ.

### 8.2. Kiểm tra npm qua từng endpoint

Trong lab với package có thật, có thể xem metadata version:

~~~bash
npm view @company/ui-kit@2.1.0 version \
  --registry=https://nexus.example.internal/repository/npm-hosted/

npm view @company/ui-kit@2.1.0 dist.integrity \
  --registry=https://nexus.example.internal/repository/npm-group/
~~~

Đối với registry private, cần cấu hình auth an toàn trong npm client; không đưa token vào URL hoặc command line minh họa. Tùy response upstream và cơ chế registry, trường `dist.integrity` có thể không hiện hoặc dùng thuật toán cụ thể; khi đó tải tarball và tính checksum bằng công cụ tin cậy.

Nên so sánh các metadata và nội dung từ **hosted, proxy, group** riêng, ghi lại thời gian, cache và thông tin source. Nếu cần phát hành npm package nội bộ, CI phải dùng **hosted URL** để `npm publish`, không publish vào npm group.

### 8.3. Scope và ranh giới tin cậy

Npm scope `@company` không tự bảo đảm package nội bộ được lấy từ hosted. Trong hệ thống có thể có `.npmrc`:

~~~ini
@company:registry=https://nexus.example.internal/repository/npm-hosted/
registry=https://nexus.example.internal/repository/npm-group/
~~~

Đây là ví dụ **phân nguồn theo scope**. Nó có thể tránh hỏi group chứa upstream đối với package `@company`, nếu consumer có quyền đọc hosted và tổ chức phê duyệt cấu hình. Với ứng dụng cần package nội bộ và bên ngoài, cần kiểm tra hoàn chỉnh quá trình resolve và auth. Có thể thiết kế một endpoint group nội bộ riêng để tiện phân phối mà vẫn giữ được ranh giới nguồn.

## 9. Docker: cùng `image:tag` ở nhiều repository

Với Docker, đối tượng trùng là **image name/tag hoặc manifest digest**, không phải Maven GAV. Ví dụ:

~~~text
team/payment-api:2.4.0
~~~

Nexus có thể cung cấp Docker hosted `docker-internal`, Docker proxy `docker-upstream` và Docker group `docker-read` qua các connector hoặc hostname registry được cấu hình.

### 9.1. Hai nguồn trả cùng tag

~~~text
docker-internal (hosted):
team/payment-api:2.4.0 → manifest digest sha256:A

docker-upstream (proxy):
team/payment-api:2.4.0 → manifest digest sha256:B
~~~

Nếu cùng image path/tag ở hai group members, kết quả pull qua Docker group phụ thuộc cơ chế định tuyến/caching và trạng thái thực tế. **Tag có thể di chuyển** theo chính sách của nguồn; vì thế so sánh mỗi chuỗi `team/payment-api:2.4.0` là không đủ.

### 9.2. Kiểm chứng bằng registry endpoint thật

Trong ví dụ, ba registry hostname công khai có thể là:

~~~text
docker-internal.example.internal  → Docker hosted connector
docker-upstream.example.internal  → Docker proxy connector
docker-read.example.internal      → Docker group connector
~~~

**Không mặc định** Docker client dùng `/repository/docker-internal/` như Maven. Registry V2 sử dụng `/v2/` qua connector hoặc reverse proxy phù hợp.

Trên môi trường được cấp quyền:

~~~bash
docker pull docker-internal.example.internal/team/payment-api:2.4.0
docker pull docker-upstream.example.internal/team/payment-api:2.4.0
docker pull docker-read.example.internal/team/payment-api:2.4.0

docker image inspect \
  --format '{{json .RepoDigests}}' \
  docker-read.example.internal/team/payment-api:2.4.0
~~~

`RepoDigests` có thể không đầy đủ trong mọi hoàn cảnh; image multi-platform có **manifest list/index digest** và digest riêng của manifest theo nền tảng. Khi đối chiếu, cần giữ cùng platform và dùng công cụ truy vấn manifest/digest mà môi trường hỗ trợ, không chỉ so image ID cục bộ hoặc tag.

### 9.3. Khi nào nên pin digest?

Đối với deployment cần nội dung chính xác, tham chiếu digest được phê duyệt giúp tránh việc tag bị trỏ lại:

~~~text
docker-read.example.internal/team/payment-api@sha256:<manifest-digest>
~~~

`<manifest-digest>` là placeholder, phải thay bằng digest thật có thể truy cập qua registry đã chọn. Pin digest **không tự bảo đảm** registry luôn giữ nội dung hoặc tài khoản vẫn có quyền; cần retention, backup và kiểm thử pull.

## 10. Client cache và hành vi resolver: tại sao hai người thấy khác nhau?

Cùng một Nexus group có thể cho kết quả khác giữa các lần build vì client không nhất thiết gọi lại repository mỗi lần.

### 10.1. Maven local repository

Maven lưu artifact và metadata trong local repository của người dùng/runner (thường dưới `~/.m2/repository`, tùy settings). Nếu file đã có, một build có thể dùng nội dung trước đó.

Khi điều tra collision, cần:

- Ghi môi trường và local cache state.
- So checksum file JAR thực sự được đưa vào build.
- Kiểm tra effective settings/mirror để biết request mới lẽ ra phải đi đâu.
- Thử bằng môi trường có cache riêng để không làm hỏng cache developer hoặc CI production.

Một cách **không phá cache hiện hữu** trong lab là dùng local repo tạm riêng:

~~~bash
mvn -B -ntp \
  -Dmaven.repo.local=./.m2-collision-lab \
  dependency:get \
  -Dartifact=com.example.platform:payment-client:2.4.0
~~~

Lệnh `dependency:get` phụ thuộc Maven plugin và có thể cần tải plugin đầu tiên; để kiểm soát đường mạng, dùng `settings.xml` đã khai báo Nexus mirror cùng quyền đọc phù hợp. Chỉ chạy trong lab với package thật; không coi thành công một command là bằng chứng mọi asset cùng nguồn.

### 10.2. Gradle dependency cache và repository stickiness

Gradle lưu metadata/artifact trong cache và có hành vi gắn nguồn repository của một module trong những trường hợp đã resolve. Khi thay danh sách repository hoặc thứ tự, việc Gradle chọn lại nguồn có thể chịu ảnh hưởng cache và cơ chế kiểm chứng metadata.

Các kiểm tra hữu ích:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
  --dependency payment-client \
  --configuration runtimeClasspath
~~~

`dependencyInsight` cung cấp nguyên nhân chọn module/version, nhưng **không luôn ghi chính xác URL HTTP** đã trả byte khi cache hợp lệ. Phải đối chiếu access log của Nexus/reverse proxy. `--refresh-dependencies` có thể yêu cầu kiểm tra lại trạng thái cache, nhưng không bảo đảm tải lại mọi JAR nếu nội dung đã được xác nhận là hợp lệ.

### 10.3. npm và Docker cache

npm có cache cục bộ và lockfile liên quan tới URL/tính toàn vẹn tarball. Docker có layer/manifest đã tải. Vì vậy:

- Một lần `npm install` không tạo HTTP request mới chưa chứng minh npm group đang phục vụ đúng nguồn.
- Một lần `docker pull` có thể bỏ qua layer đã có; so tổng thời gian tải không phản ánh nội dung ở mọi member.
- Lockfile hoặc digest có thể giúp phát hiện khác biệt, nhưng cũng có thể tạo lỗi khi một kho mới trả byte không khớp bản đã khóa.

Trước khi so sánh hai endpoint, dùng môi trường test với trạng thái cache được ghi rõ và **kiểm tra hash/digest của artifact thực tế**, không chỉ số request.

## 11. Cách phát hiện xung đột trước khi người dùng bị ảnh hưởng

### 11.1. Nơi bắt đầu: danh sách member và namespace

Đầu tiên, kiểm tra cấu hình group:

| Câu hỏi | Bằng chứng |
| --- | --- |
| Group gồm những hosted/proxy nào? | Danh sách thành viên và thứ tự trong Administration |
| Có member offline/không còn quyền truy cập? | Trạng thái repository và log tương ứng |
| Các member có chung format đúng yêu cầu? | Format/type của từng repository |
| Có hai nguồn cùng sở hữu một namespace? | Repository catalog và danh sách tọa độ |
| Có hosted nội bộ đang chứa namespace được proxy từ upstream? | Đối chiếu đường dẫn/module cụ thể |
| Có rule định tuyến làm thay đổi kết quả remote? | Cấu hình routing rule phù hợp nếu có |
| Có consumer vẫn dùng endpoint khác group? | Maven settings, Gradle settings, npmrc, Docker registry hostname |

Tổ chức nên có **repository catalog** ghi owner, producer, consumer, namespace, URL, group members, upstream, retention và quyền. Không nhất thiết tạo thêm kho chỉ để tránh va chạm nếu một kho đã đáp ứng quyền và vòng đời; nhưng tránh gộp các nguồn có cùng namespace mà chưa kiểm soát.

### 11.2. Kiểm tra artifact trực tiếp theo nguồn

Quy trình tìm collision cho một Maven GAV:

1. Xác định **full coordinates** và các asset/classifier cần kiểm tra.
2. Mở Browse/Search từng **hosted/proxy** có quyền đọc; ghi những repository thực sự chứa component.
3. Tải **JAR, POM và asset cần thiết** trực tiếp từ mỗi member, so SHA-256.
4. Tải cùng asset qua group từ một client test để đối chiếu byte trả về.
5. Ghi thời điểm, HTTP status, cache state, group members/order và log.
6. Nếu khác byte, xác định **authoritative source** với nhóm phát hành trước khi sửa cấu hình.
7. Đánh giá consumer hiện có đang dùng bản nào qua checksum, build log, lockfile hoặc digest.

### 11.3. Không tự động coi hai hash khác nhau là bản mới hợp lệ

Nếu release `2.4.0` ở hai kho có hash A và B, cần điều tra:

- Ai publish mỗi bản, từ commit/pipeline nào?
- Có CI rebuild cùng version với dependency/toolchain khác không?
- Có hành động redeploy hoặc migration làm thay đổi nội dung không?
- POM và JAR có liên kết cùng đợt build không?
- Bản nào đã được phê duyệt, kiểm thử và đang chạy production?
- Có upstream package cùng tên do bên không có thẩm quyền phát hành không?
- Có bằng chứng chữ ký, checksum, SBOM hoặc release record để xác nhận nguồn không?

**Không chọn bản “mới hơn” chỉ vì timestamp**. Một nội dung sửa sau có thể là chưa qua kiểm thử hoặc không thuộc nguồn có thẩm quyền.

## 12. Phân biệt collision do metadata với collision do binary

Vấn đề có thể xuất hiện ngay cả khi file JAR trùng byte.

### 12.1. Trùng metadata Maven

Hai POM của cùng GAV có thể khai báo:

~~~text
Hosted A: payment-client:2.4.0
  dependency foo:1.0

Proxy B: payment-client:2.4.0
  dependency foo:2.0
~~~

Khi client chọn POM khác, dependency graph thay đổi. Nếu cache POM và JAR ở những trạng thái khác nhau, người vận hành có thể gặp hiện tượng “JAR đúng nhưng build vẫn đổi hành vi”. Do đó, hãy so POM, JAR và dependency graph, thay vì kiểm tra một file.

### 12.2. Trùng `maven-metadata.xml`

Metadata ở cấp artifact có thể liệt kê versions, `latest`, `release` và thông tin snapshot theo layout. Một Maven group phục vụ metadata theo cơ chế format-specific; cách merge hoặc phục vụ metadata cần được kiểm tra thực tế. Nếu client dùng version range, dynamic version hoặc snapshot, xung đột metadata có thể khiến nó chọn **version khác** trước khi tải JAR.

Đối với production:

- Pin release version.
- Dùng Maven/Gradle dependency locking hoặc verification nếu phù hợp.
- Xác định source có thẩm quyền của namespace.
- Theo dõi dependency tree và checksum ở CI.
- Kiểm soát update policy và cache riêng với snapshot.

### 12.3. Một member có artifact nhưng thiếu POM/JAR

Một repository có thể có POM nhưng thiếu JAR, hoặc chỉ có classifier. Khi group tìm từng đường dẫn, đừng giả định có một phép chọn **component nguyên tử** cho mọi asset. Cần kiểm tra các asset thực của build, thông điệp resolver và cấu hình package publication. Nếu pipeline publish dở rồi retry, kho có thể ở trạng thái chưa đầy đủ, khác vấn đề trùng byte thuần túy.

## 13. Giảm nguy cơ bằng thiết kế group và định tuyến nguồn

### 13.1. Tách group theo ranh giới tin cậy

Một thiết kế có kiểm soát hơn:

~~~text
maven-internal (group):
  - maven-releases
  - maven-snapshots (chỉ khi consumer được phép)

maven-external (group):
  - maven-central-proxy
  - maven-partner-proxy (nếu được duyệt)

maven-public (group dùng chung, nếu thật sự cần):
  - các member đã được xem xét va chạm namespace
~~~

Consumer có yêu cầu bảo mật cao có thể chỉ truy cập **maven-internal** cho package nội bộ, thay vì để một group chứa mọi nguồn tự quyết theo thứ tự. Ở Docker/npm, áp dụng ý tưởng phân nguồn theo định dạng và endpoint thực tế, không cố ép mọi công cụ dùng URL giống Maven.

### 13.2. Gradle `exclusiveContent` ngăn fallback sai nguồn

Nếu Gradle phải nhìn thấy hai Maven endpoints, có thể khóa `com.example.platform` vào nguồn internal:

~~~kotlin
dependencyResolutionManagement {
    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = "nexusInternal"
                    url = uri("https://nexus.example.internal/repository/maven-internal/")
                }
            }
            filter {
                includeGroupByRegex("""com\.example\.platform(\..*)?""")
            }
        }

        maven {
            name = "nexusExternal"
            url = uri("https://nexus.example.internal/repository/maven-external/")
        }
    }
}
~~~

Filter này giúp Gradle **không chuyển module khớp group nội bộ sang external** khi internal không có package. Nó là quy tắc của client; nó không bảo đảm internal group không có proxy ngoài, không chặn người dùng sửa build script, và không thay thế quyền upload của Nexus.

Với Maven, có thể dùng thiết kế mirror/repository phù hợp, ràng buộc namespace ở hạ tầng và pipeline theo chính sách tổ chức. Không khẳng định Maven `settings.xml` có một bộ lọc group tương đương nguyên xi `exclusiveContent` của Gradle.

### 13.3. Nexus routing rules: tác dụng và giới hạn

Nexus có thể hỗ trợ **routing rules** để cho phép hoặc chặn một số path khi proxy repository gửi request tới remote upstream, theo tính năng và phiên bản được cài. Chẳng hạn, operator muốn proxy công khai **không tải** các đường dẫn tương ứng với namespace Maven nội bộ từ upstream. Đây có thể là một lớp giảm rủi ro khi định tuyến.

Tuy nhiên:

- Routing rule trên proxy không đồng nghĩa với quyền truy cập group, và không tự xóa dữ liệu đã cache.
- Rule theo **path pattern** cần đúng layout định dạng; Maven path khác npm package path và Docker manifest path.
- Một biểu thức quá rộng có thể chặn dependency hợp lệ.
- Thay rule cần thử một package được phép và một package bị chặn trong lab.
- Không giả định mọi bản Nexus/format có cùng loại hoặc khả năng áp dụng routing rule.
- Routing rule **không thay thế** việc tách nguồn, quản trị namespace hoặc kiểm tra byte.

Với xung đột giữa **hai hosted repository**, routing rule cho **proxy → remote** không giải quyết tận gốc nguồn trùng; cần phân định publisher/namespace và lifecycle.

### 13.4. Cấu hình quyền theo nguồn

| Danh tính | Quyền cần có | Không nên có |
| --- | --- | --- |
| Consumer nội bộ | Read/browse endpoint được duyệt | Publish/delete hoặc sửa group |
| CI publisher Platform | Publish vào hosted của Platform | Ghi sang hosted nhóm khác |
| CI publisher đối tác | Publish vào phạm vi được ủy quyền riêng | Ghi namespace nội bộ không thuộc quyền |
| Repository owner | Duyệt group members, source of truth, retention | Tự ý thay byte release đã phát hành |
| Nexus operator | Thực thi cấu hình, RBAC, backup và điều tra sự cố | Dùng admin account làm credential thông thường của CI |

Chính sách quyền giúp giảm số bên có thể đưa ra “bản thứ hai” cùng tọa độ. Tuy nhiên, một service account có quyền publish hợp lệ vẫn có thể tạo va chạm **nếu namespace không được phân định**. Hãy kết hợp RBAC với quy ước package ownership.

## 14. Quy trình xử lý khi đã phát hiện trùng tọa độ

### 14.1. Đừng sửa ngay thứ tự member khi chưa có dữ liệu

Đối với production incident, một thao tác thay member order có thể làm nhiều build mới bắt đầu tải bản khác, trong khi các runner cũ vẫn giữ cache. Điều này có thể **mở rộng sự không nhất quán**.

Thứ tự điều tra hợp lý:

1. **Đóng băng bằng chứng:** tên group, members/order, tọa độ, log, timestamp, checksum/digest, pipeline run và version đang triển khai.
2. **Xác định phạm vi:** chỉ một package hay toàn namespace; chỉ Maven hay cả npm/Docker; consumer nào đã tải bản nào.
3. **Xác định authoritative source:** nhóm nào có quyền phát hành và có bằng chứng build/phê duyệt.
4. **Kiểm tra nội dung:** so JAR/POM hoặc tarball/manifest, xác định trường hợp nào khác byte.
5. **Giảm rủi ro phân phối tiếp:** cân nhắc giới hạn nguồn, khóa quyền ghi hoặc chỉnh group/routing theo change control có thể hoàn tác.
6. **Chọn phương án xử lý:** version mới, tách group, chuyển endpoint hoặc migration artifact có kiểm chứng.
7. **Xác minh consumer:** build sạch, dependency graph, checksum/digest, test và log request qua endpoint đúng.
8. **Ghi hậu kiểm:** nguyên nhân, biện pháp phòng ngừa và owner.

Nếu nghi ngờ dependency bị thay bởi tác nhân không có thẩm quyền, chuyển sang quy trình ứng phó sự cố bảo mật và bảo tồn chứng cứ thay vì tự xóa package.

### 14.2. Khi nào cần phát hành version mới?

Nếu hai JAR `2.4.0` khác byte, **không** chọn cách upload lại bản “đúng” lên mọi nguồn dưới version `2.4.0` mà không có kế hoạch. Các client/cache có thể tiếp tục giữ bản cũ và release mất tính bất biến.

Thường cần đánh giá phát hành **version mới** (ví dụ `2.4.1`), ghi rõ bản nguồn và thông báo consumer, đồng thời giữ đủ chứng cứ về artifact bị xung đột để audit. Nếu artifact cũ thực sự gây rủi ro, việc vô hiệu hóa hoặc gỡ phải tuân thủ quy trình được phê duyệt và xem xét tác động tới rollback.

### 14.3. Ví dụ phương án an toàn

~~~text
Trạng thái ban đầu:
maven-public = [maven-partner-proxy, maven-releases]
payment-client:2.4.0 có ở cả hai; hash khác nhau

Sau điều tra:
- Platform Libraries được xác nhận là owner của namespace
- Bản hosted là bản đã được kiểm thử/phê duyệt
- Bản proxy có nguồn khác, cần tách khỏi đường consumer nội bộ

Phương án đề xuất:
- Công bố maven-internal chỉ chứa hosted đã được duyệt
- Cập nhật client để package nội bộ chỉ resolve từ maven-internal
- Kiểm tra lại POM/JAR/hash và pipeline
- Xử lý cache và group cũ qua thay đổi có kiểm soát
- Đánh giá phát hành version mới nếu bản 2.4.0 đã phân phối lẫn lộn
~~~

Đây là **kịch bản minh họa**, không tự động đúng cho mọi doanh nghiệp. Nếu bản authoritative nằm ở upstream đối tác, thiết kế có thể khác; quyết định phải dựa trên ownership và bằng chứng thực.

## 15. Migration, sao lưu và retention khi có nhiều nguồn

### 15.1. Đổi URL hoặc member order là thay đổi hợp đồng sử dụng

Repository group URL có thể xuất hiện trong Maven `settings.xml`, Gradle `settings.gradle[.kts]`, npm `.npmrc`, CI variables và Docker registry hostname. Một thay đổi trong group có thể tác động đồng loạt nhiều nhóm dù họ **không sửa build file**.

Khi thay đổi:

- Lập danh sách producer và consumer theo endpoint.
- Chụp cấu hình group/member order, proxy upstream và RBAC trước thay đổi.
- Đối chiếu artifact quan trọng ở các nguồn bằng checksum/digest.
- Kiểm tra đặc thù client cache và lockfile.
- Thử trong lab, rollout theo đợt, đo lỗi 401/403/404/5xx và kết quả build.
- Chuẩn bị phương án quay lại, ghi owner và thời điểm thực hiện.

Nếu cần chuyển artifact giữa hosted repositories, dữ liệu và metadata phải được di chuyển bằng phương pháp Nexus hỗ trợ trên phiên bản triển khai. Không copy/xóa trực tiếp file blob store rồi hy vọng metadata tự đồng bộ.

### 15.2. Retention và cleanup có thể tạo ra xung đột mới

Ví dụ group chứa:

~~~text
maven-releases (hosted)  -> payment-client:2.4.0
maven-partner-proxy      -> payment-client:2.4.0
~~~

Nếu cleanup làm mất bản ở member trước đó, request mới có thể được đáp ứng từ member khác. Kết quả nhìn từ consumer có thể thay đổi **mà không ai chỉnh Gradle hay Maven**.

Do đó, trước khi áp dụng cleanup/retention:

1. Xác định asset nào đang được dùng trong production và cần rollback.
2. Kiểm tra có cùng tọa độ ở member khác không.
3. Dự đoán ảnh hưởng khi một member không còn trả asset.
4. Ghi kết quả và quyền phê duyệt.
5. Theo dõi lỗi resolve và checksum sau cleanup.

Đây là lý do chính sách lưu trữ và group routing phải được quản trị cùng nhau, không tách rời hoàn toàn.

### 15.3. Backup/restore và tính nhất quán nội dung

Nexus cần sao lưu dữ liệu theo kiến trúc được hỗ trợ, xét tới **metadata/database, blob store và cấu hình repository**. Backup của một blob store riêng lẻ không đủ để bảo đảm các asset còn được Nexus truy cập đúng sau restore.

Với hệ thống có xung đột đã xảy ra, restore test nên:

- Đọc một artifact tiêu biểu từ **mỗi nguồn** có liên quan.
- So SHA-256/digest của bản authoritative.
- Xác minh group members/order và URL public đã khôi phục đúng.
- Chạy một Maven/npm/Docker consumer đại diện.
- Kiểm tra không có package từ nguồn không được phép xuất hiện ở endpoint nội bộ.

Không lấy việc giao diện Browse có tên package làm bằng chứng duy nhất rằng restore chính xác.

## 16. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân đáng xem | Bằng chứng cần thu |
| --- | --- | --- |
| Cùng GAV nhưng hai runner có JAR khác byte | Collision, redeploy hoặc cache cũ | SHA-256 JAR/POM, cache state, group member |
| Group trả byte khác hosted | Group chọn member khác, cache/routing | GET direct từng member và group, access log |
| Đổi member order nhưng build không đổi | Maven/Gradle cache, metadata hoặc artifact vẫn có ở nguồn cũ | Test runner sạch, log request |
| Metadata liệt kê version nhưng JAR 404 | Metadata/asset lệch, cleanup hoặc upstream/cache | Kiểm tra POM/JAR path, TTL và repository state |
| Maven SNAPSHOT ra bản khác kỳ vọng | Timestamp/metadata của nhiều nguồn, update policy | `maven-metadata.xml`, timestamp, source |
| npm cùng name/version nhưng integrity khác | Tarball khác nguồn hoặc nội dung đổi | `dist.integrity`, tarball checksum và registry URL |
| Docker cùng image:tag nhưng digest khác | Tag trùng ở Docker members hoặc tag đã đổi | Manifest digest và platform |
| Chỉ một nhóm user thấy artifact | RBAC, URL/repository hoặc cache khác | Account, endpoint và 401/403/404 |
| Build sạch lỗi sau cleanup | Source có thẩm quyền bị xóa, fallback không mong muốn hoặc 404 | Cleanup task, retained assets, member order |
| Package nội bộ bị lấy từ public | Source boundary không được thực thi, group lẫn upstream | Group members, exclusive filters, upstream logs |
| Group search thấy package nhưng client resolve sai | Search không đại diện đầy đủ routing/caching | Client GET actual asset, metadata và checksum |
| Sau nâng cấp Nexus kết quả resolve khác | Hành vi metadata/cache/config đổi hoặc dữ liệu chưa nhất quán | Release notes, backup, so trước/sau theo test |

**Nguyên tắc:** một kết quả Search/Browse chứng minh có metadata hoặc asset xuất hiện trong phạm vi người dùng; nó **không thay** kiểm chứng tải thực từ URL group và đối chiếu byte.

## 17. Bài thực hành: kiểm chứng collision trong Maven group

### 17.1. Mục tiêu và điều kiện an toàn

Dùng **Nexus lab** hoặc môi trường thử nghiệm được cấp quyền, không tạo collision trong kho release production. Chuẩn bị:

~~~text
maven-team-a     (maven2 hosted, dùng riêng cho lab)
maven-team-b     (maven2 hosted, dùng riêng cho lab)
maven-collision  (maven2 group, chứa hai hosted)
~~~

Tạo hai artifact từ project thử nghiệm **cùng tọa độ**:

~~~text
com.example.training:collision-demo:0.1.0
~~~

nhưng nội dung khác nhau (ví dụ một class trả chuỗi `A`, bản còn lại trả `B`). Publish **mỗi bản một lần vào hosted riêng** bằng tài khoản được phép. Không cần bật redeploy cho release nếu mỗi hosted chưa có asset đó; không publish trực tiếp vào group.

### 17.2. Các bước thực hành

1. **Xác nhận từng hosted:** mở Browse hai kho, xem có POM/JAR cùng GAV, cùng asset path nhưng checksum khác.
2. **Đọc trực tiếp:** dùng HTTP GET hoặc Maven client tải JAR/POM từ mỗi hosted và ghi SHA-256.
3. **Đọc qua group:** tải asset cùng đường dẫn từ `maven-collision`; ghi checksum, HTTP status, member order và timestamp.
4. **Kiểm tra metadata:** lấy POM, `maven-metadata.xml` liên quan và ghi sự khác nhau nếu có.
5. **Đổi member order trong lab:** theo quyền được cấp, ghi lại thứ tự trước/sau; thử lại bằng client riêng và kiểm tra log. Tránh kết luận từ một client đã cache.
6. **Kiểm tra client cache:** dùng Maven local repository test riêng hoặc Gradle user home riêng và so với lượt đã cache.
7. **Thử hạn chế nguồn:** tạo group nội bộ chứa chỉ hosted authoritative, hoặc Gradle `exclusiveContent` chọn đúng nguồn.
8. **Đánh giá tác động:** nếu cùng GAV có hai JAR khác nhau, mô tả vì sao production build không còn tái lập.
9. **Dọn lab theo quy trình:** chỉ xóa package thử nghiệm khi được owner cho phép và retention không yêu cầu giữ; không can thiệp trực tiếp blob store.

### 17.3. Mẫu bảng bằng chứng

| Thử nghiệm | URL/repository | Checksum JAR | Checksum POM | Cache/metadata | Kết luận |
| --- | --- | --- | --- | --- | --- |
| H1 | `maven-team-a` | SHA-A | POM-A | Không dùng client cache | Bản A |
| H2 | `maven-team-b` | SHA-B | POM-B | Không dùng client cache | Bản B |
| G1 | `maven-collision` | G-SHA-1 | G-POM-1 | Thứ tự A, B | Nguồn phục vụ lượt 1 |
| G2 | `maven-collision` | G-SHA-2 | G-POM-2 | Thứ tự B, A | Nguồn phục vụ lượt 2 |
| C1 | Maven/Gradle cached | Local-SHA | Local-POM | Cache client nóng | Có request mới hay không |
| C2 | Client sạch | Fresh-SHA | Fresh-POM | Cache client trống | Kiểm chứng routing |

Các chuỗi `SHA-A`, `G-SHA-1` là placeholder để ghi hash thật; **không phải checksum hợp lệ**. Nếu G1 và G2 giống nhau, không tự coi thí nghiệm sai: cần kiểm tra thứ tự đã được lưu, cache, trạng thái member và cách Nexus xử lý request.

### 17.4. Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng |
| --- | --- |
| Hiểu collision | Hai member có cùng full coordinates/path |
| Phân biệt cùng tên với cùng byte | SHA-256 JAR/POM của từng member |
| Hiểu vai trò member order | Thử có ghi thứ tự trước/sau và HTTP response |
| Không nhầm cache | Có lượt client sạch và lượt đã cache |
| Kiểm tra metadata | Đối chiếu POM, version metadata và client resolver |
| Tách source đúng phạm vi | Có endpoint nội bộ chỉ dùng authoritative member |
| Phân tích an toàn | Không coi group order là bảo vệ độc quyền namespace |
| Xử lý sự cố | Có phương án version mới/ownership/rollback khi hash khác |
| Không phá production | Chỉ tạo/xóa artifact trên lab được phê duyệt |
| Có báo cáo | Lưu repository name, URL, thời điểm, hash và owner |

## 18. Câu hỏi tự đánh giá

1. Tại sao `com.example.platform:payment-client:2.4.0` có thể xuất hiện đồng thời trong hai repository mà Maven consumer vẫn chỉ khai báo một tọa độ?
2. Trong một Nexus group, thứ tự member ảnh hưởng đường đọc thế nào? Vì sao không thể nói “member đầu tiên luôn thắng” trong mọi request?
3. Vì sao phải so **POM và JAR**, không chỉ checksum JAR?
4. Tại sao thay member order không nhất thiết thay ngay byte mà Gradle/Maven consumer đang sử dụng?
5. Nếu cả hosted release và proxy upstream đều chứa một GAV với byte khác, `Disable redeploy` có giải quyết toàn bộ vấn đề không?
6. Trùng `2.5.0-SNAPSHOT` giữa hai hosted khác gì so với nhiều timestamped build trong một snapshot hosted?
7. Tác động của trùng `@company/ui-kit@2.1.0` ở npm hosted và proxy có thể thể hiện ở những metadata nào?
8. Tại sao trong Docker cần so **manifest digest**, không chỉ image tag?
9. Gradle `exclusiveContent` giúp ngăn kiểu fallback nào? Nó có ngăn proxy upstream nằm sai trong group nội bộ không?
10. Khi phát hiện hai artifact release cùng version nhưng khác byte, vì sao không nên chỉ thay member order hoặc ghi đè lại file?
11. Một cleanup policy xóa bản của member đứng đầu có thể làm thay đổi kết quả resolve qua group như thế nào?
12. Khi migration repository, cần lưu những bằng chứng gì để chứng minh nhóm consumer vẫn lấy đúng byte đã được phê duyệt?

**Tiêu chí hoàn thành:** người học xác định được va chạm cùng tọa độ giữa nhiều Nexus repositories, kiểm chứng asset từ từng member và group bằng checksum/digest, giải thích vai trò của member order, metadata và cache, rồi đề xuất cách phân định nguồn có thẩm quyền, thiết kế routing và xử lý version trùng bảo vệ khả năng tái hiện của Maven/npm/Docker trong CI/CD.
