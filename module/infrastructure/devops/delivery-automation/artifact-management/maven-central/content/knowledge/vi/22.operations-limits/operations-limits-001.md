# Phân biệt lỗi tải phụ thuộc với lỗi gửi bản phát hành

Một build Maven hoặc Gradle có thể thất bại khi tải dependency từ Maven Central, trong khi một pipeline khác lại thất bại khi gửi release lên Central Publisher Portal. Cả hai đều thường được mô tả chung là “lỗi Maven Central”, nhưng chúng đi qua hai luồng mạng, hai endpoint và hai nhóm hạn mức khác nhau.

**Tải phụ thuộc (consumption)** là lúc Maven/Gradle gửi GET để lấy POM, JAR hoặc metadata từ repository công khai. **Gửi bản phát hành (publishing)** là lúc nhà phát hành gửi bundle lên Central Publisher Portal, theo dõi validation và yêu cầu publish. Lỗi 429 khi tải dependency không có nghĩa tổ chức đã vượt hạn mức publishing; ngược lại, giới hạn publishing theo tổ chức không phải giới hạn tải dependency.

Bài học thuộc chương **Vận hành và hạn mức** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**. Bài giúp xác định đúng luồng bị lỗi, đọc HTTP response và trạng thái deployment, giảm tải tiêu thụ, theo dõi Usage Center và chuẩn bị thông tin khi cần Sonatype hỗ trợ.

## 1. Nhận diện hai luồng trước khi chẩn đoán

| Tiêu chí | Tải dependency | Gửi bản phát hành |
| --- | --- | --- |
| Ai thực hiện? | Consumer: developer workstation, CI build, scanner hoặc công cụ phân tích dependency. | Publisher: Maven/Gradle release job, plugin hoặc client dùng Publisher API. |
| Mục đích | Lấy artifact đã được công bố để build/test/runtime. | Đưa artifact mới lên Central để validation và phát hành. |
| Endpoint thường gặp | repo.maven.apache.org hoặc repo1.maven.org, theo Maven Repository Layout. | central.sonatype.com, thường là Publisher API hoặc Maven Publishing Plugin. |
| HTTP method điển hình | GET/HEAD để lấy POM, JAR, metadata và checksum. | POST multipart để upload bundle; POST status/publish để quản lý deployment. |
| Định danh | GAV, classifier, extension và đường dẫn repository. | Bundle, deployment name và deployment ID; bên trong bundle có thể có nhiều GAV. |
| Lỗi/giới hạn thường gặp | 404 sai tọa độ hoặc chưa có file; 429 tiêu thụ quá mức; 403 bị chặn theo chính sách; 5xx hoặc lỗi mạng. | Upload archive sai/quá lớn; token hoặc namespace không hợp lệ; validation FAILED; giới hạn publishing theo tổ chức. |
| Bằng chứng cần xem | URL GET, HTTP status/body, response headers, egress IP, cache và dependency resolution log. | Upload response, deployment ID, deploymentState, errors, bundle size và Usage Center. |

Luồng tổng quát:

~~~mermaid
flowchart LR
    A[Build Maven/Gradle] --> B[Resolve dependency]
    B --> C[GET POM/JAR]
    C --> D{HTTP response}
    D -->|200| E[Build tiếp tục]
    D -->|404/429/403| F[Điều tra consumption]

    G[Release pipeline] --> H[Build và tạo bundle]
    H --> I[POST upload Portal]
    I --> J[Deployment ID]
    J --> K[Poll deployment status]
    K --> L{Deployment state}
    L -->|VALIDATING/VALIDATED| M[Validation hoặc approval]
    M --> K
    L -->|PUBLISHING| K
    L -->|PUBLISHED| N[Release hoàn tất]
    L -->|FAILED| O[Điều tra publishing]
~~~

Đừng bắt đầu bằng cách thay token, đổi URL hoặc retry toàn bộ pipeline. Hãy xác định request nào thất bại và host nào trả response. Một lệnh GET tới repo.maven.apache.org là consumption; một lệnh POST tới central.sonatype.com/api/v1/publisher/upload là publishing.

## 2. Phân biệt lỗi HTTP với trạng thái deployment

HTTP status mô tả kết quả của một request cụ thể. Deployment state mô tả tiến trình xử lý bundle sau khi Portal đã tạo deployment. Hai lớp này không thay thế nhau.

| Tín hiệu | Luồng | Cách hiểu |
| --- | --- | --- |
| GET POM/JAR trả 200 | Consumption | URL đã trả file; tiếp tục kiểm tra nội dung và dependency graph nếu build vẫn lỗi. |
| GET trả 404 | Consumption | Sai GAV/path, classifier, version hoặc artifact chưa được phân phối tại URL. |
| GET trả 429 | Consumption | Traffic tải từ network/egress đã chạm ngưỡng consumption hoặc cơ chế rate limit. |
| GET trả 403 | Consumption | Có thể là policy/abuse block, shared egress bị ảnh hưởng hoặc URL build tạo ra không hợp lệ; cần đọc body. |
| POST upload trả 201 và deployment ID | Publishing | Portal đã tạo deployment; chưa có nghĩa artifact đã được publish. |
| POST upload thất bại và không có deployment ID | Publishing | Request chưa tạo được deployment; kiểm tra archive, endpoint, credential và response body. |
| Status là VALIDATING | Publishing | Portal đang kiểm tra bundle. |
| Status là VALIDATED | Publishing | Bundle đã qua validation; USER_MANAGED còn chờ thao tác Publish. |
| Status là PUBLISHING | Publishing | Portal đang phân phối release lên Maven Central. |
| Status là PUBLISHED | Publishing | Portal xác nhận deployment đã được đưa lên Central. |
| Status là FAILED | Publishing | Deployment gặp lỗi; đọc trường errors và lưu bằng chứng. |

Publisher API upload trả deployment ID khi tạo deployment thành công. Dùng ID đó gọi status endpoint để theo dõi; không kết luận từ việc request upload đã trả HTTP success. Tương tự, lỗi gọi status API không tự làm deployment chuyển sang FAILED.

## 3. Lỗi tải dependency: 404, 429, 403 và các response khác

### 404 Not Found

404 thường liên quan tới tọa độ hoặc vị trí file:

- groupId, artifactId hoặc version bị gõ sai.
- Dấu chấm trong groupId chưa được đổi thành dấu gạch chéo trong URL.
- Classifier hoặc extension không đúng.
- Version chưa được publish hoặc chưa xuất hiện tại repository đang truy cập.
- POM tham chiếu dependency không tồn tại.
- Consumer đang dùng mirror/repository khác với nơi artifact được công bố.

Hãy tạo URL từ GAV, thử GET POM và JAR trực tiếp, kiểm tra deployment state nếu đây là release mới, rồi so sánh effective POM/dependency tree. Không xem 404 là rate limit.

### 429 Too Many Requests

Sonatype đang áp dụng các cơ chế giới hạn consumption đối với traffic tải có volume cao. 429 có thể phản ánh traffic tổng hợp từ nhiều build, scanner, tool, CI runner, container, repository manager hoặc workload dùng chung egress IP. Build bị lỗi chưa chắc là nguồn tạo ra toàn bộ traffic.

Đặc điểm cần nhớ:

- Đây là tín hiệu rate limit cho consumption, không phải publishing usage limit.
- Block thường có tính tạm thời và tự hết hạn.
- Nếu pattern overconsumption tiếp tục tái diễn, block có thể lặp lại và thời lượng có thể tăng; tài liệu Sonatype nêu mức tối đa tới 30 ngày cho overconsumption kéo dài hoặc tái phạm.
- Retry dồn dập thường làm vấn đề nặng hơn.
- Một egress IP có thể đại diện cho nhiều nhóm, runner hoặc hệ thống.

Không cố khắc phục bằng cách tăng số lần retry, tạo nhiều runner mới, xoay IP hoặc né cơ chế phát hiện. Tìm nguồn traffic, giảm request không cần thiết và dùng caching/repository manager phù hợp.

### 403 Forbidden

403 khi tải từ Central cần được đọc cùng response body. Sonatype phân biệt:

- **429:** tín hiệu rate limit, thường tạm thời và có thể phục hồi sau khi block hết hạn.
- **403:** có thể là block do abuse detection, policy hoặc vi phạm Terms of Service; một số pattern 429 kéo dài hoặc hành vi né hạn mức có thể bị nâng cấp thành 403.

Các pattern có thể dẫn tới block gồm scraping, catalog enumeration, systematic mirroring, traffic tiêu thụ quá mức kéo dài, commercial infrastructure use không được cho phép hoặc hành vi né cơ chế bảo vệ. Không xoay IP, giả mạo User-Agent hay vòng qua proxy để né block; các cách đó có thể làm enforcement nghiêm trọng hơn.

403 cũng có thể xuất phát từ cấu hình build tạo URL sai. Nếu URL chứa placeholder chưa được thay bằng giá trị thực — ví dụ phần groupId/version vẫn còn ký hiệu biến — resolver có thể tạo hàng loạt request tới đường dẫn vô nghĩa và bị chặn. Kiểm tra full URL trong log Maven/Gradle trước khi kết luận IP bị block.

### 301, 5xx và lỗi kết nối

- **301 Moved Permanently:** một số artifact lớn được chuyển hướng sang kênh phân phối do dự án quản lý. Đây không phải 429. Custom script/plugin cần theo redirect.
- **5xx:** kiểm tra Central Status, DNS, TLS, proxy và thời điểm lỗi; retry có backoff nếu là sự cố tạm thời.
- **501 HTTPS Required:** kiểm tra repository URL có dùng HTTPS hay vẫn còn endpoint HTTP cũ.
- **TLS/DNS/timeout:** kiểm tra từ đúng máy/runner bị lỗi; laptop và CI runner có thể đi qua egress khác nhau.

## 4. Xử lý 429 consumption theo đúng nguyên nhân

Sonatype khuyến nghị giảm request không cần thiết thay vì retry nhiều hơn. Một quy trình điều tra có thể đi theo các bước:

1. Ghi lại URL, HTTP status, response body, thời gian và egress IP của request bị lỗi.
2. Xác định các hệ thống cùng đi qua NAT gateway, proxy, VPN hoặc hosted CI egress đó.
3. Kiểm tra build, container build, SCA scanner, SBOM generator, dependency analysis, security scanner, data cluster provisioning và script tải runtime.
4. Kiểm tra request nào đi thẳng ra Maven Central thay vì đi qua repository manager.
5. Kiểm tra cache hit/miss, cache expiration và việc build sạch trên runner tạm thời có tải lại cùng artifact hay không.
6. Sửa cấu hình, sau đó quan sát traffic và block trong các lần chạy tiếp theo.

### Dùng repository manager và cache đúng cách

Với tổ chức có nhiều developer/CI job, một repository manager như Nexus Repository hoặc Artifactory có thể làm proxy/cache cho Maven Central. Các build nội bộ tải qua một điểm cache chung; repository manager lấy file từ Central khi cache miss và tái sử dụng file đã có cho những build sau.

Lợi ích:

- Giảm các request trùng lặp từ nhiều runner.
- Giảm tải trực tiếp lên Central.
- Có một nơi để quan sát cache, remote requests và traffic.
- Hạn chế developer workstation hoặc job riêng lẻ truy cập trực tiếp ngoài chính sách.

Tuy nhiên, có repository manager chưa chắc mọi traffic đã đi qua nó. Kiểm tra CI, container build, scanner, SBOM tool, script cũ và máy developer có đang dùng URL Central trực tiếp hay không. Sonatype ghi nhận nhiều trường hợp 429/403 bắt nguồn từ traffic bypass repository manager.

### Không dùng Maven Central như CDN cho runtime artifact

Maven Central chủ yếu phục vụ build-time dependency: build tool resolve, cache rồi tái sử dụng theo version. Nếu một archive lớn được tải ở mỗi lần deploy, mỗi lần boot server hoặc từ hàng trăm node, đó là operational dependency với pattern traffic khác.

Với server distribution, runtime tarball hoặc binary lớn:

- Ưu tiên kênh phân phối chính thức của dự án như GitHub Releases, CDN hoặc download service phù hợp.
- Nếu buộc phải tải từ Central, cache một lần trong repository manager, artifact store hoặc object storage nội bộ.
- Phân phối từ hạ tầng của tổ chức tới các node thay vì để từng node tải lặp lại từ Central.
- Hướng dẫn người dùng tới kênh tải phù hợp cho runtime package.

## 5. Phân biệt 403 tải artifact với 403 khi publish

Cùng là HTTP 403 nhưng host, method và response body có thể cho biết hai nguyên nhân rất khác nhau.

| Dấu hiệu | 403 trên repository download | 403 trên Publisher API |
| --- | --- | --- |
| URL thường gặp | repo.maven.apache.org hoặc repo1.maven.org | central.sonatype.com/api/v1/publisher/... |
| Request | GET/HEAD artifact hoặc metadata | POST upload/status/publish hoặc DELETE deployment |
| Nhóm nguyên nhân cần kiểm tra | IP/egress bị chặn, policy, traffic bất thường, URL build sai, shared NAT | User token, quyền account/namespace, quyền thao tác deployment, publishing policy hoặc giới hạn tổ chức |
| Bằng chứng | Full URL, response body, egress IP, nguồn traffic, proxy/NAT | API endpoint, request method, response body, deployment ID nếu đã có, namespace và quyền account |
| Hướng xử lý | Điều tra consumption và network policy | Kiểm tra Portal token, namespace/publisher permissions, Usage Center và deployment state |

Không dùng Central Portal user token để sửa lỗi tải dependency công khai. Ngược lại, việc GET một JAR thành công không chứng minh account có quyền POST release bundle.

## 6. Lỗi gửi bản phát hành: kiểm tra upload trước khi kiểm tra validation

Central Publisher Portal hỗ trợ upload một archive cho mỗi publishing request; tài liệu upload liệt kê các định dạng phổ biến như ZIP và TAR.GZ. Một archive có thể chứa nhiều component theo Maven Repository Layout; tài liệu cũng nêu giới hạn một ZIP cho mỗi publishing request.

Các giới hạn upload cần tách riêng:

- Archive tối đa **1 GB cho mỗi lần upload**.
- Một archive cho mỗi publishing request; một archive có thể chứa nhiều component.
- Archive phải giải nén được và root phải đúng Maven Repository Layout.
- Một archive có thể chứa nhiều component; không cần tạo một request riêng cho mỗi JAR nếu release bundle đã được tổ chức đúng.

Đây là giới hạn kích thước của một archive upload. Nó không phải giới hạn dung lượng release cộng dồn hàng tháng trong Usage Center.

### Kiểm tra bundle trước khi upload

Ví dụ Linux:

~~~bash
ls -lh build/central-bundle.zip
unzip -t build/central-bundle.zip
unzip -l build/central-bundle.zip | head -80
~~~

Kiểm tra:

- Kích thước archive nhỏ hơn 1 GB.
- ZIP/TAR.GZ giải nén thành công.
- Các thư mục groupId/artifactId/version theo Maven Repository Layout.
- POM, artifact, signature và checksum cần thiết có mặt.
- Không có thư mục bao ngoài sai cấp.
- Không có component version đã publish bị gửi lại ngoài chủ đích.

Nếu upload lỗi và không tạo deployment, kiểm tra kích thước, archive integrity và response trước. Nếu archive hợp lệ, nhỏ hơn 1 GB nhưng vẫn không upload được, lưu log/ảnh chụp và liên hệ Central Support.

## 7. Upload thành công chưa có nghĩa release đã được publish

Publisher API nhận bundle qua POST multipart tới endpoint upload. Khi Portal tạo deployment, response trả về deployment ID. Lưu ID và dùng nó để truy vấn status.

Ví dụ request rút gọn:

~~~bash
set +x

curl --fail --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  --form "bundle=@build/central-bundle.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=retry-client-1.6.0&publishingType=USER_MANAGED"
~~~

CENTRAL_AUTH là Bearer value được tạo từ Central Portal user token và được inject từ secret store. Không ghi token hoặc Authorization header vào log.

Sau khi có deployment ID, gọi status API:

~~~bash
curl --fail --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
~~~

Các trạng thái:

| State | Ý nghĩa | Việc tiếp theo |
| --- | --- | --- |
| PENDING | Portal đã nhận deployment và đang chờ validation service. | Tiếp tục theo dõi. |
| VALIDATING | Portal đang thẩm định bundle. | Đọc validation result khi hoàn tất. |
| VALIDATED | Bundle đã qua validation. | Nếu USER_MANAGED, review và publish thủ công. |
| PUBLISHING | Portal đang phân phối artifact lên Maven Central. | Tiếp tục poll; chưa đánh dấu release hoàn tất. |
| PUBLISHED | Deployment đã được upload thành công lên Maven Central. | Ghi release record và kiểm tra artifact công khai. |
| FAILED | Deployment gặp lỗi; response có thể chứa errors. | Lưu errors, bundle và log để điều tra. |

Nếu upload trả deployment ID, đừng gửi lại bundle chỉ vì job hết timeout khi đang poll. Truy vấn deployment cũ bằng ID. Nếu upload timeout trước khi nhận ID, tra cứu Deployments theo tên/thời điểm và xác định Portal đã tiếp nhận chưa trước khi retry.

## 8. Publishing limits theo tổ chức khác với consumption limits

Sonatype theo dõi publishing usage theo **tổ chức**, có thể bao gồm một hoặc nhiều namespace. Các metric hàng tháng gồm:

| Metric | Ý nghĩa |
| --- | --- |
| File count | Tổng số file được publish, gồm component files và file đi kèm theo chính sách tính usage. |
| Release size | Tổng dung lượng release được tính trong tháng. |
| Release count | Số release events được tính trong tháng. |

Các metric được đánh giá theo usage của tháng dương lịch hiện tại; mỗi tháng bắt đầu lại. Một release lớn hoặc một đợt phát hành bảo mật khẩn cấp vẫn được tính vào tháng phát sinh.

Điểm cần nhớ:

- Đây là publishing limits, không phải giới hạn tải dependency.
- Phạm vi đánh giá là organization và có thể gồm nhiều namespace.
- Usage Center hiển thị mức sử dụng, ngưỡng hiện hành, cảnh báo, namespace breakdown và xu hướng.
- Ngưỡng có thể được điều chỉnh; Usage Center là nguồn sự thật cho ngưỡng áp dụng với tổ chức.
- Các bảng percentile trong tài liệu Sonatype là số liệu phân bố hoạt động của publishers, không nên dùng thay cho ngưỡng cụ thể của tổ chức.

### Grace period và khi vượt ngưỡng

Theo tài liệu Sonatype hiện hành, vượt hard threshold trong một tháng khởi tạo grace period 30 ngày thay vì chặn ngay lập tức. Grace period được reset sau hai tháng liên tiếp ở dưới ngưỡng. Nếu hết grace period mà usage vẫn vượt, các release mới khiến metric đó tiếp tục vượt sẽ không được chấp nhận cho phạm vi organization/namespace bị ảnh hưởng.

Điều này không đồng nghĩa mọi hoạt động publish của tổ chức đều bị khóa:

- Enforcement áp dụng cho metric và scope đã vượt ngưỡng.
- Namespace/artifact có higher limit hoặc exemption được duyệt có thể được đánh giá theo ngưỡng riêng.
- Artifact đã publish vẫn giữ nguyên và tiếp tục có thể tải theo chính sách bất biến của Central.
- Nếu dự kiến release lớn hoặc urgent security fix có thể vượt ngưỡng, liên hệ Sonatype trước khi phát hành.

### Commercial publishing là một điều kiện riêng

Theo chính sách Sonatype hiện hành tại ngày **30-11-2026**, từ **01-10-2026**, artifact có tính chất thương mại — hỗ trợ việc adoption, integration hoặc operation của sản phẩm/dịch vụ thương mại — yêu cầu Maven Central Publisher Pro, bất kể file count, release size hoặc release count. Đây là tiêu chí phân loại thương mại riêng, không thể suy ra chỉ từ việc có vượt volume limit hay không.

Các SDK, client library, driver, integration, agent hoặc developer tooling do tổ chức thương mại phát hành có thể thuộc phạm vi này nếu hỗ trợ go-to-market của sản phẩm/dịch vụ. Dự án open source do công ty hỗ trợ không tự động bị xem là commercial; cần xem mục đích và cách artifact được sử dụng. Kiểm tra chính sách hiện hành và Usage Center của tổ chức trước khi thiết kế release workflow.

## 9. Theo dõi Usage Center và giảm publishing usage

Mở Maven Central Portal, vào **Publishing → Usage Center**. Chọn đúng organization để xem:

- Usage tổng hợp theo release size, file count và release count trong tháng.
- Trạng thái trong ngưỡng, đang tiến gần hoặc đã tới mức cảnh báo.
- Bảng chi tiết theo namespace nếu account có quyền.
- Xu hướng ba tháng để phân biệt spike đơn lẻ với pattern lặp lại.
- Khả năng export CSV để phân tích nội bộ.

Khi gần ngưỡng, trước hết xác định metric nào đang tăng. Không cắt giảm artifact bắt buộc chỉ để làm đẹp con số. Tài liệu Sonatype khuyến nghị xem xét các file dư thừa và tối ưu quy trình build:

**Giảm file count**

- Chỉ publish artifact mà consumer cần.
- Kiểm tra classifier bổ sung có thật sự cần thiết không.
- Bỏ archive trùng nội dung hoặc alternate packaging không có giá trị.
- Không publish generated output không dành cho consumer.
- Kiểm tra Gradle có sinh checksum cho file chữ ký .asc hay không; những checksum bổ sung này thường không cần cho Central.

POM, artifact chính, Sources/Javadoc và chữ ký theo requirements vẫn là phần của release tiêu chuẩn; không bỏ các file bắt buộc để giảm count.

**Giảm release size**

- Loại resource không được consumer sử dụng.
- Không đóng gói ảnh, font, media hoặc binary tĩnh lớn vào JAR nếu không cần.
- Giữ Sources/Javadoc tập trung vào nội dung phân phối.
- Kiểm tra tài nguyên dư thừa trong Javadoc và archive.

**Giảm release frequency**

- Publish release-ready artifacts thay vì mọi intermediate build.
- Gộp các thay đổi nhỏ khi phù hợp với versioning/release policy.
- Tránh tạo release mới chỉ để cập nhật tài liệu hoặc metadata nếu không cần thiết.
- Không tạo version mới cho mỗi lần retry upload; điều tra deployment hiện có trước.

## 10. Ma trận chẩn đoán theo triệu chứng

| Triệu chứng | Luồng cần kiểm tra | Bằng chứng đầu tiên | Hướng xử lý |
| --- | --- | --- | --- |
| Maven/Gradle không tải được một JAR, GET trả 404 | Consumption | GAV, URL, repository/mirror, Portal PUBLISHED nếu release mới | Sửa tọa độ/path hoặc xác minh artifact đã được phân phối. |
| Nhiều build khác nhau đồng loạt nhận 429 | Consumption | Egress IP, NAT/proxy, CI/scanner traffic, cache hit/miss | Tìm traffic aggregate, dùng repository manager và giảm request trùng. |
| GET nhận 403 với thông báo IP blocked | Consumption | Full body, egress IP/range, endpoint, nguồn traffic | Kiểm tra policy/abuse block và liên hệ support; không xoay IP hoặc giả mạo header. |
| GET nhận 403 với URL có placeholder chưa expand | Consumption/configuration | Full URL và effective POM/build properties | Sửa property/BOM/build script tạo URL sai. |
| Upload bundle không tạo deployment ID | Publishing/upload | Archive size, ZIP integrity, response body, endpoint và token | Kiểm tra 1 GB limit, layout, archive, credential và quyền. |
| Upload trả ID nhưng validation FAILED | Publishing/validation | Deployment ID và errors | Sửa bundle/POM/signature/checksum rồi tạo deployment mới phù hợp. |
| Deployment ở VALIDATED nhưng release chưa có | Publishing/approval | publishingType và deployment state | Thực hiện manual Publish nếu USER_MANAGED. |
| Deployment ở PUBLISHING lâu | Publishing | Deployment ID, status history và Central Status | Tiếp tục poll; không upload trùng. |
| Portal từ chối release mới dù bundle hợp lệ | Publishing limits | Usage Center, metric, organization/namespace, grace period | Giảm usage, kiểm tra grouping, xin higher limit/exemption hoặc chọn phương án phù hợp với chính sách thương mại. |
| Release đã PUBLISHED nhưng consumer vẫn lỗi | Consumer/download | Direct GET, GAV, cache/mirror, checksum, egress | Điều tra consumption, repository mirror hoặc dependency graph; không upload lại version bất biến. |

## 11. Quy trình chẩn đoán thực tế

Đi theo thứ tự này để không trộn hai loại lỗi:

1. **Xác định URL và HTTP method.** GET từ repository download là consumption; POST upload ở Central Portal là publishing.
2. **Lưu response đầy đủ.** Ghi HTTP status, body, headers liên quan, thời điểm và request URL. Che token và credential.
3. **Nếu là GET:** kiểm tra GAV, path, mirror, cache, egress IP và xem 404/429/403/5xx thuộc trường hợp nào.
4. **Nếu là upload:** kiểm tra archive dưới 1 GB, cấu trúc Maven layout, token, namespace và response tạo deployment.
5. **Nếu đã có deployment ID:** dùng status API theo dõi state; phân biệt VALIDATED, PUBLISHING, PUBLISHED và FAILED.
6. **Nếu nghi publishing usage limit:** mở Usage Center và kiểm tra file count, release size, release count theo organization/namespace.
7. **Chỉ retry đúng thao tác cần retry.** Status query có thể retry có backoff; upload không nên gửi lại mù khi chưa biết Portal đã nhận bundle hay chưa.
8. **Ghi kết quả và nguyên nhân.** Lưu log, deployment ID, bundle digest, URL, egress IP và hành động khắc phục để các job sau không lặp lại lỗi.

## 12. Chuẩn bị thông tin khi liên hệ Sonatype

### Với 429 consumption hoặc 403 download block

Sonatype cần **egress IP hoặc IP range** mà Maven Central nhìn thấy. Đây có thể là IP của cloud NAT gateway, corporate proxy/firewall, VPN, hosted CI provider hoặc shared build platform.

Chuẩn bị:

- Egress IP/range của từng môi trường và region bị ảnh hưởng.
- Full HTTP status/body và thời điểm xảy ra.
- Endpoint đang truy cập: repository download, search hay publishing.
- Công cụ tạo traffic: Maven, Gradle, CI, scanner, SCA, SBOM, container, data cluster hoặc script.
- Có repository manager không; traffic nào đi qua và traffic nào bypass.
- Các team/tenant khác có dùng chung egress không.
- Những thay đổi gần đây trong build tool, scanner, network, proxy hoặc CI.
- Những bước điều tra và điều chỉnh đã thực hiện.

Với 429, dùng contact path riêng của Sonatype cho rate-limit issues. Với 403, gửi full error và thông tin egress qua Central Support. Không gửi token, password hoặc Authorization header.

### Với publishing limits

Chuẩn bị:

- Organization và namespace liên quan.
- Export CSV hoặc ảnh chụp Usage Center.
- Metric đang vượt hoặc tiến gần ngưỡng: file count, release size hay release count.
- Thời gian/tháng phát sinh và release dự kiến.
- Giải thích loại dự án, mục đích phân phối và pattern phát hành.
- Nếu namespace grouping có vẻ sai, mô tả namespace đang bị gom vào organization nào.

Nếu cần higher limit hoặc exemption cho community open-source project có pattern bất thường, liên hệ central-support@sonatype.com để review. Nếu artifact thuộc phạm vi commercial publishing, kiểm tra điều kiện Publisher Pro theo chính sách hiện hành.

## 13. Bài thực hành: hai pipeline cùng báo lỗi Maven Central

Một tổ chức Acme có hai pipeline:

**Pipeline A — consumer build**

- Maven tải dependency từ repo.maven.apache.org.
- Nhiều runner CI, SCA scanner và container build dùng chung NAT gateway.
- Một số job nhận 429; retry nhiều lần khiến job chạy lâu hơn.

**Pipeline B — release**

- Upload bundle ZIP lên Central Publisher Portal.
- Bundle có kích thước 1,2 GB nên request không tạo deployment ID.
- Usage Center cũng cảnh báo organization gần ngưỡng release size trong tháng.

**Câu hỏi:**

1. 429 của Pipeline A có phải do organization vượt publishing limit không?
2. Vì sao tăng retry không giải quyết được Pipeline A?
3. Cần kiểm tra những hệ thống nào đang chia sẻ egress IP?
4. Pipeline B cần xử lý giới hạn nào trước?
5. Giới hạn archive 1 GB và monthly release size trong Usage Center có phải cùng một con số không?
6. Nếu một deployment đã có ID và đang PUBLISHING, có nên upload lại bundle không?

**Hướng giải:**

1. Không. 429 của GET là consumption rate limit; publishing limits là metric riêng theo organization.
2. Retry dồn dập tạo thêm request và có thể làm block lặp lại hoặc kéo dài.
3. Kiểm tra mọi CI job, SCA/SBOM tool, scanner, container build, developer workstation, NAT/proxy/VPN và traffic bypass repository manager.
4. Bundle 1,2 GB vượt giới hạn archive 1 GB cho một upload request; cần xem lại nội dung/đóng gói theo yêu cầu và kiểm tra ZIP integrity trước khi gửi lại.
5. Không. 1 GB là giới hạn kích thước một archive upload; release size trong Usage Center là metric publishing cộng dồn theo tháng của organization.
6. Không. Dùng deployment ID để poll trạng thái hiện tại; PUBLISHING chưa phải kết quả cuối, nhưng upload lại có thể tạo deployment trùng.

## 14. Checklist vận hành

| Kiểm tra | Tải dependency | Gửi bản phát hành |
| --- | --- | --- |
| Đúng endpoint | Repository download URL | Central Publisher Portal/API |
| Đúng request | GET/HEAD artifact/metadata | POST upload bundle, POST status/publish |
| Định danh | GAV, classifier, extension | Deployment ID và danh sách GAV trong bundle |
| Kích thước | Theo artifact và policy consumption | Archive không vượt 1 GB mỗi request |
| HTTP evidence | Status/body/headers/URL | Status/body/headers/API endpoint |
| Network | Egress IP, NAT, proxy, VPN, shared traffic | Egress và kết nối tới Portal; credential/namespace |
| Cache | Repository manager, local cache, tránh bypass | Không upload lại khi deployment cũ còn xử lý |
| 429 | Consumption rate limit; giảm request và cache | Kiểm tra response endpoint; không nhầm với monthly publishing usage |
| 403 | Đọc body, policy block hoặc URL placeholder sai | Kiểm tra token, quyền và response API |
| Portal state | Không áp dụng cho GET dependency | Theo dõi PENDING đến PUBLISHED/FAILED |
| Usage Center | Không phải metric download | Kiểm tra file count, release size, release count |
| Evidence | GAV, URL, egress IP, response, dependency log | Bundle, deployment ID, errors, Usage Center, approval |
| Support | Egress IP và nguồn traffic | Organization/namespace và publishing usage |

Phân biệt consumption với publishing giúp xác định đúng nơi phát sinh giới hạn. Lỗi GET cần điều tra tọa độ, cache, traffic aggregate và egress; lỗi upload/publish cần kiểm tra archive, credential, deployment state và publishing usage của tổ chức. Khi lưu đúng response và định danh ngay từ đầu, nhóm có thể khắc phục sự cố mà không tạo thêm traffic hoặc deployment trùng.

## Tài liệu chính thức

- [Sonatype – 429 Too Many Requests and Maven Central consumption limits](https://central.sonatype.org/faq/429-error/) — consumption thresholds, traffic aggregate, thời gian block và cách giảm request.
- [Sonatype – 403 Forbidden error downloading from Central Repository](https://central.sonatype.org/faq/403-error-central/) — phân biệt 403 với 429, policy block, egress IP, shared traffic và URL placeholder chưa expand.
- [Sonatype – 429: Operational and runtime artifacts](https://central.sonatype.org/faq/429-operational-dependencies/) — build dependencies, operational dependencies và hướng phân phối runtime artifact.
- [Sonatype – Maven Central Publishing Limits](https://central.sonatype.org/publish/maven-central-publishing-limits/) — file count, release size, release count, grace period và chính sách commercial publishing.
- [Sonatype – Usage Center](https://central.sonatype.org/publish/publish-portal-usage-center/) — usage theo organization/namespace và ngưỡng hiện hành.
- [Sonatype – Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/) — giảm file count, release size và release frequency.
- [Sonatype – Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/) — Maven Repository Layout và giới hạn archive 1 GB.
- [Sonatype – Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — upload, deployment ID, status, publish và drop.
