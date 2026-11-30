# Sắp xếp thứ tự thành viên trong group theo nguồn ưu tiên

> **Chương:** Group và định tuyến
> **Học phần:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`
> **Phạm vi:** Sonatype Nexus Repository 3 vận hành các kho hosted, proxy và group cho Maven, npm và Docker trong CI/CD. Bài tập trung vào **thứ tự thành viên (member order)** trong group: cách Nexus chọn nguồn, xung đột khi hai kho chứa cùng artifact, hiệu năng, bảo mật và quy trình thay đổi an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **group repository**, danh sách **Members** và ý nghĩa của thứ tự từ trên xuống trong Nexus.
2. Phân biệt **ưu tiên khi tìm asset trùng đường dẫn** với **hợp nhất metadata**; tránh hiểu rằng mọi phản hồi đều chỉ lấy từ thành viên đầu tiên.
3. Thiết kế thứ tự hosted/proxy theo mức tin cậy, tỷ lệ khớp yêu cầu, hiệu năng và tính bất biến của artifact.
4. Vận dụng mô hình đó cho Maven, npm và Docker, nhận biết khác biệt về metadata, dist-tag, manifest và registry endpoint.
5. Phân tích xung đột tọa độ giữa kho nội bộ và nguồn công cộng, giảm nguy cơ dependency confusion.
6. Thực hiện thay đổi thứ tự group có **baseline, thử nghiệm, xác minh, kế hoạch rollback** mà không làm gián đoạn pipeline khác.
7. Chẩn đoán lỗi khi thay đổi thứ tự nhưng client vẫn tải bản cũ do cache, group metadata, quyền hoặc cơ chế định tuyến.

**Điểm chính:** Thứ tự trong group là **quy tắc tra cứu**, không phải công cụ ký số, trình quét bảo mật hay chính sách cho phép publish. Đúng thứ tự giúp trả nội dung mong muốn và giảm chi phí tìm kiếm; muốn bảo vệ nguồn cung ứng phần mềm vẫn cần quyền, phân tách namespace, kiểm tra checksum/digest và chính sách nguồn tin cậy.

## 2. Group repository là gì và vì sao có danh sách Members?

Trong Nexus, một **group repository** tập hợp các repository **cùng định dạng** thành một endpoint đọc. Group có thể chứa các kho hosted, proxy và trong trường hợp được hỗ trợ, group khác. Maven/Gradle, npm hoặc Docker client sử dụng URL group thay vì khai báo nhiều URL khác nhau.

Ví dụ kiến trúc Maven:

```text
Nexus Repository
├── maven-releases             [Maven hosted]
├── maven-snapshots            [Maven hosted]
├── maven-thirdparty           [Maven hosted]
├── maven-central-proxy        [Maven proxy -> Maven Central]
├── maven-vendor-proxy         [Maven proxy -> kho đối tác]
└── maven-public               [Maven group]
      Members theo thứ tự ưu tiên:
      1. maven-releases
      2. maven-snapshots
      3. maven-thirdparty
      4. maven-vendor-proxy
      5. maven-central-proxy
```

Ở mô hình này, tất cả Maven clients có thể đọc qua:

```text
https://nexus.example.internal/repository/maven-public/
```

**Group không mặc nhiên nhân bản toàn bộ artifact** vào một blob store mới. Nó cung cấp một góc nhìn hợp nhất từ các thành viên; mỗi hosted/proxy vẫn quản lý nội dung và cache theo cấu hình của mình. Group cũng có thể có phần dữ liệu/metadata liên quan riêng tùy định dạng và phiên bản, nên không nên hiểu nó chỉ là một HTTP reverse proxy ngây thơ.

### 2.1. Member order là thứ tự ưu tiên, không phải thứ tự hiển thị thuần túy

Sonatype mô tả khi Nexus tra cứu một component trong group, nó xét repository thành viên theo danh sách và **trả kết quả khớp đầu tiên** đối với loại request có thể chọn một asset cụ thể. Nếu thành viên trên không có nội dung tương ứng và có thể tiếp tục tra cứu, Nexus chuyển tới thành viên dưới.

- **Thành viên nằm cao hơn**: có cơ hội cung cấp kết quả trước.
- **Thành viên thấp hơn**: thường được tra cứu nếu chưa tìm thấy nội dung hợp lệ ở phía trên.
- **Không có thành viên nào chứa artifact**: client có thể nhận `404 Not Found`, sau khi xét cache, policy và trạng thái backend.
- **Trùng asset giữa hai thành viên**: asset phía trên thường được ưu tiên cho đường dẫn cụ thể.

**Ngoại lệ cần nhớ:** Với metadata như Maven `maven-metadata.xml` hoặc npm package metadata, Nexus có thể **tổng hợp/hợp nhất** dữ liệu từ nhiều member. Vì vậy không thể suy ra rằng mọi phiên bản được công bố, giá trị `latest` hoặc metadata cuối cùng đều thuộc kho đầu danh sách. Quy tắc thật phụ thuộc format, trạng thái cache và phiên bản.

### 2.2. Sơ đồ tìm kiếm minh họa

```mermaid
flowchart TD
    CLIENT["Maven/npm/Docker client"] --> GROUP["Nexus repository group"]
    GROUP --> A{"Member 1: hosted nội bộ"}
    A -->|"Có asset phù hợp"| RESP["Trả asset từ nguồn ưu tiên"]
    A -->|"Không có"| B{"Member 2: hosted khác"}
    B -->|"Có"| RESP
    B -->|"Không có"| C{"Member 3: proxy được duyệt"}
    C -->|"Có trong cache/upstream"| RESP
    C -->|"Không có"| D{"Member 4: proxy công cộng"}
    D -->|"Có"| RESP
    D -->|"Không"| MISS["Không tìm thấy / lỗi thích hợp"]
    GROUP -.-> META["Metadata có thể cần hợp nhất riêng"]
```

Sơ đồ mô tả **cách tra một asset cụ thể**. Việc xử lý lỗi upstream, metadata, negative cache, timeout và định dạng Docker/npm có thể phức tạp hơn. Không giả định một lỗi HTTP từ member bất kỳ luôn tương đương “không có” để Nexus tiếp tục tra cứu.

## 3. Tại sao Sonatype khuyến nghị đặt hosted trước proxy?

Tài liệu Sonatype khuyến nghị **hosted repositories cao hơn proxy repositories** trong nhiều cấu hình group. Có ba lý do chính:

1. **Đúng ý định nguồn nội bộ:** nếu công ty phát hành `com.acme:billing-api:2.0.0` vào Maven hosted, group nên ưu tiên artifact do công ty quản lý thay vì bản trùng tên ở nguồn ngoài.
2. **Hiệu năng:** hosted tra cứu dữ liệu tại Nexus; proxy có thể phải đối chiếu cache/metadata, liên hệ upstream hoặc chờ timeout. Đặt các member có xác suất khớp cao ở đầu giúp giảm lượt kiểm tra.
3. **Vận hành:** cách sắp xếp rõ ràng giúp người trực giải thích vì sao một dependency được tải từ đâu và khi nào có quyền dùng nguồn dự phòng.

Tuy nhiên, nguyên tắc “hosted trước proxy” **không phải thuật toán xếp hạng duy nhất**. Nếu có nhiều proxy cùng loại, cần cân nhắc kho nào có artifact hay được dùng, namespace của đối tác, khả năng kết nối và độ tin cậy. Đặt nguồn ít dùng và chậm ở trên cùng có thể tăng số request không cần thiết.

### Ví dụ mức ưu tiên

| Nhóm nguồn | Vị trí khởi đầu thường hợp lý | Lý do | Kiểm tra bổ sung |
| --- | --- | --- | --- |
| Hosted release nội bộ | Ưu tiên cao | Source of truth của bản nội bộ đã duyệt | Version immutability, quyền publish |
| Hosted snapshot nội bộ | Ưu tiên cao nếu group phục vụ snapshot | Build dev/CI cần phiên bản đang phát triển | Chính sách snapshot, metadata freshness |
| Hosted bên thứ ba đã được duyệt | Trước proxy công cộng nếu có thể trùng namespace | Kiểm soát bản được chấp thuận | Provenance/checksum của artifact nhập vào |
| Proxy đối tác có nội dung chuyên biệt | Tùy namespace/tần suất | Giảm kết nối tới các proxy không liên quan | Credential, routing rule, ưu tiên và lỗi upstream |
| Proxy Maven Central/npmjs/Docker Hub | Thường sau nguồn nội bộ | Phục vụ phần lớn thư viện công cộng | Tỷ lệ hit, cache TTL và tên trùng |
| Proxy phụ ít dùng | Thường thấp hơn nếu không có yêu cầu tin cậy khác | Tránh thêm RTT ở phần lớn lượt tìm | Nguồn đã ngừng dùng thì loại khỏi group có kiểm soát |

Nếu doanh nghiệp có yêu cầu **mọi artifact của namespace nội bộ phải đến từ hosted**, chỉ dựa vào member order vẫn chưa đủ. Phải thiết kế chặn namespace trên proxy công cộng hoặc phân tách endpoint, kiểm soát thành viên/quyền và xác minh bằng test.

## 4. Bài toán xung đột: cùng tọa độ nhưng nội dung khác

Giả sử Maven hosted `maven-releases` và proxy `maven-central-proxy` đều có:

```text
com/acme/billing/billing-sdk/2.0.0/billing-sdk-2.0.0.jar
```

Nhưng checksum khác nhau:

| Thành viên | Asset | SHA-256 minh họa |
| --- | --- | --- |
| `maven-releases` | Bản SDK do công ty ký và publish | `<digest-A>` |
| `maven-central-proxy` | Bản trùng tên đã xuất hiện upstream | `<digest-B>` |
| `maven-public` | Group trỏ tới các member | Kỳ vọng theo thứ tự và trạng thái request |

Nếu `maven-releases` đứng đầu, request cụ thể tới đường dẫn JAR có khả năng nhận **bản A**. Khi đổi proxy lên đầu, group có thể trả **bản B**, dù tọa độ Maven không đổi.

Hậu quả có thể nghiêm trọng:

- Pipeline build có dependency graph giống nhau nhưng bytes khác.
- Checksum trong lockfile, dependency verification hoặc bản ghi release không khớp.
- API có thể thay đổi hành vi hoặc có mã độc bị đưa vào qua tên package trùng.
- Một phiên bản production không còn tái lập được từ group sau khi đảo thứ tự.

**Không chấp nhận việc “chỉnh thứ tự là xong” nếu đã có collision.** Cần điều tra nguồn nào được phê duyệt, khóa version/digest, xác minh signing/provenance và loại bỏ hoặc cô lập nguồn không được phép. Nếu artifact cùng tọa độ nhưng hai member chứa POM và JAR không đồng nhất, có thêm nguy cơ metadata và binary bị lấy từ các nguồn khác nhau; phải kiểm tra toàn bộ tập asset, không chỉ JAR.

### 4.1. Phân biệt “ưu tiên asset” và “danh sách version”

Đường dẫn JAR cố định là một **asset request**. Nhưng `maven-metadata.xml` có thể mô tả nhiều version hoặc snapshot timestamp từ các member. Khi Maven hỏi “có những version nào?”, Nexus có thể cần hợp nhất metadata.

Ví dụ:

```text
maven-releases:
  com/acme/billing/billing-sdk/1.9.0/
  com/acme/billing/billing-sdk/2.0.0/

maven-central-proxy:
  com/acme/billing/billing-sdk/1.8.0/
  com/acme/billing/billing-sdk/2.0.0/

maven-public (group):
  metadata có thể biểu diễn các version từ nhiều thành viên
  nhưng asset 2.0.0 có thể được lấy theo ưu tiên member
```

Vì vậy kết quả `mvn versions:display-dependency-updates`, dependency version range hoặc snapshot resolution có thể chịu ảnh hưởng bởi **metadata hợp nhất, cache của Nexus, cache Maven**, không chỉ thứ tự JAR lookup.

**Lưu ý phiên bản:** Sonatype có ghi nhận một vấn đề ở các bản Nexus Repository 3.90.x–3.92.x khiến group Maven với proxy thành viên trực tiếp có thể giữ merged `maven-metadata.xml` quá lâu dù proxy đã có cập nhật. Vấn đề được giải quyết trong dòng 3.93.x. Khi gặp hiện tượng phiên bản mới không xuất hiện, kiểm tra release notes của **đúng bản cài** và cache của group trước khi quy kết do member order.

## 5. Thiết kế một Maven group theo nguồn ưu tiên

### 5.1. Kiến trúc tham khảo

```text
maven-public                  (group, đọc)
  1. maven-releases           (hosted, release nội bộ)
  2. maven-snapshots          (hosted, snapshot nội bộ)
  3. maven-thirdparty         (hosted, artifact đối tác đã kiểm định)
  4. maven-vendor-proxy       (proxy, kho đối tác được phép)
  5. maven-central-proxy      (proxy, Maven Central)
```

Đây là **điểm xuất phát để thiết kế**, không phải yêu cầu cứng cho mọi công ty. Với hệ thống chỉ dùng release production, tạo riêng group release-only có thể đơn giản và an toàn hơn group hỗn hợp snapshot. Maven snapshot và release có chính sách khác nhau; group chứa snapshot không tự bật snapshots trong Maven client.

### 5.2. Cách thay đổi thứ tự bằng giao diện

Tùy phiên bản/UI Nexus Repository 3, đường dẫn thường là:

1. Vào **Settings → Repositories** (Classic UI có thể hiển thị **Repository → Repositories**).
2. Chọn group cần chỉnh, ví dụ `maven-public`; xác minh **Format = maven2, Type = group**.
3. Ghi lại **Members hiện tại theo đúng thứ tự**, backup cấu hình hoặc chụp lại trước thay đổi.
4. Trong danh sách **Members**, kéo-thả từng thành viên hoặc dùng các nút điều khiển tương ứng để đổi vị trí.
5. Sắp xếp từ nguồn được ưu tiên cao nhất ở **trên cùng** đến thấp nhất.
6. Nhấn **Save**; kiểm tra thứ tự đã được lưu sau khi mở lại group.
7. Chạy kiểm chứng request bằng client/cache riêng, quan sát log và so nội dung trả về.

Thao tác chỉ thay đổi **thứ tự tra cứu**; không nên giả định đã xóa các blob bị cache hoặc đã tự động invalidate mọi metadata. Nếu dùng IaC/API, cần đối chiếu schema group repository của phiên bản Nexus hiện hành và giữ thứ tự trong danh sách `memberNames`, không suy ra thứ tự từ tên alphabet.

### 5.3. Tránh đổi thứ tự không có bằng chứng

Một quy trình thay đổi được duyệt nên có:

- **Mục đích:** ưu tiên hosted, giảm latency hoặc tránh collision đã biết.
- **Hiện trạng:** group name, format, URL, danh sách member cũ, số lượng client/pipeline đang dùng.
- **Đánh giá tác động:** các tọa độ trùng, metadata, cache, quyền, upstream status, snapshots và downstream consumers.
- **Kế hoạch thử:** artifact test chắc chắn tồn tại ở hosted, chỉ có ở proxy và tồn tại **ở cả hai** với nội dung phân biệt.
- **Điểm dừng:** nếu checksum/digest không đúng kỳ vọng hoặc có 401/403/404 bất thường thì rollback.
- **Thông báo:** thông tin tới chủ sở hữu pipeline sử dụng chung group và khung thời gian thay đổi.

## 6. Maven client: kiểm tra group đã trả đúng nguồn

### 6.1. Maven mirror tới Nexus group

Ví dụ `settings.xml` tối thiểu:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

Khi group yêu cầu xác thực, bổ sung `<servers><server>` với `id` khớp `nexus-maven` và credential đọc từ secret manager. Chỉ dùng ví dụ này khi group thực tế có đủ nguồn cần cho dependency và Maven plugin; `mirrorOf=*` hướng nhiều remote requests đến Nexus, không chỉ một repository nhất định.

### 6.2. Kiểm tra không bị Maven local cache che kết quả

```bash
# Trong project lab, dùng local repo mới để thật sự request Nexus.
mvn -B -s settings-nexus.xml \
  -Dmaven.repo.local=/tmp/maven-order-test \
  dependency:resolve
```

- Dùng artifact đã biết tên/version; ghi URL group mà Maven sử dụng.
- Muốn thử collision, kiểm tra riêng JAR, POM và metadata cần thiết.
- Nếu không có dependency plugin sẵn trong local repo, Maven cũng phải resolve `maven-dependency-plugin`. Group cần chứa plugin Maven Central hoặc hosted tương ứng.
- `-U` không đảm bảo Nexus đã xóa negative/metadata cache; đừng xem `-U` là phép reset toàn bộ.
- Chạy trên **một runner/test project**; không xóa `~/.m2/repository` của đội khác.

### 6.3. So bytes giữa từng member và group

Ví dụ với một repository **lab** có quyền anonymous read, hai hosted member cố ý chứa cùng đường dẫn nhưng nội dung test khác nhau:

```bash
BASE="https://nexus.example.internal/repository"
PATH_IN_REPO="com/acme/lab/order-demo/1.0.0/order-demo-1.0.0.jar"

curl -fsSL "$BASE/maven-hosted-a/$PATH_IN_REPO" -o from-a.jar
curl -fsSL "$BASE/maven-hosted-b/$PATH_IN_REPO" -o from-b.jar
curl -fsSL "$BASE/maven-order-lab/$PATH_IN_REPO" -o from-group.jar

sha256sum from-a.jar from-b.jar from-group.jar
```

**Mục tiêu:** so digest `from-group.jar` với `from-a.jar` và `from-b.jar` trước/sau khi đảo thứ tự. Các tên `maven-hosted-a`, `maven-hosted-b` và `maven-order-lab` phải được tạo trong lab; không dùng artifact thật đã phát hành. Với repo private, dùng cấu hình auth an toàn của công cụ; **không chèn password vào URL** hoặc in token ra logs.

**Điều kiện:** nếu hai hosted chứa **POM khác nhau cùng tọa độ**, các client Maven có thể thêm cache behavior và validation; bài thử ở mức HTTP asset giúp quan sát ưu tiên của Nexus trực tiếp trước khi kiểm tra đầy đủ Maven build.

## 7. npm group: ưu tiên hosted nhưng cần hiểu metadata và dist-tag

Kiến trúc npm thường là:

```text
npm-group                    (npm group)
  1. npm-internal             (hosted, package công ty)
  2. npm-thirdparty-approved  (hosted, package bên thứ ba đã review)
  3. npmjs-proxy              (proxy -> registry.npmjs.org)
```

Client có thể dùng:

```ini
# .npmrc để tải dependencies qua group
registry=https://nexus.example.internal/repository/npm-group/
```

Với package nội bộ có scope, có thể cấu hình thêm nguồn đọc rõ ràng:

```ini
@acme:registry=https://nexus.example.internal/repository/npm-group/
```

### 7.1. Vì sao đặt npm hosted lên đầu?

Nếu công ty có `@acme/build-utils@1.4.0` và package cùng tên/version cũng xuất hiện ở nguồn khác, cần ưu tiên nguồn do công ty kiểm soát. Tuy nhiên:

- npm client thường đọc **package metadata** trước, rồi tarball theo URL/metadata.
- `dist-tags` như `latest` là các **con trỏ phiên bản**, không phải artifact bất biến.
- Metadata group có thể kết hợp dữ liệu từ nhiều member, nên không bảo đảm `latest` của hosted luôn thắng chỉ bằng việc hosted nằm đầu.
- `package-lock.json` có `resolved` và `integrity`; cache npm ở client còn có thể che sự thay đổi group.
- Nếu package nội bộ trùng tên với package công cộng, khả năng dependency confusion vẫn tồn tại khi developer yêu cầu phiên bản khác hoặc metadata merge có khác biệt.

**Khuyến nghị:** dùng npm scope do công ty quản lý, hạn chế namespace công cộng, khóa version qua lockfile, kiểm tra integrity và cấu hình registry theo scope khi cần. Thứ tự member là một kiểm soát hỗ trợ, không thay thế các biện pháp này.

### 7.2. Kiểm chứng từ npm client

```bash
# Dùng URL group thực tế và package trong lab.
npm view @acme/build-utils versions --json \
  --registry=https://nexus.example.internal/repository/npm-group/

# Test cài đặt từ project có lockfile được duyệt.
npm ci --registry=https://nexus.example.internal/repository/npm-group/
```

Nếu gặp package vừa publish nhưng vẫn nhận `404` hoặc tag cũ, điều tra **npm metadata của group, TTL của proxy, negative cache và npm local cache**. Sonatype có thay đổi về cache metadata npm group theo từng phiên bản; đừng suy ra rằng đổi thứ tự member tự làm mới mọi kết quả.

### 7.3. Lưu ý riêng về publish npm group

Mục đích phổ biến của group là **read**. Đối với npm, một số **edition có giấy phép** hỗ trợ chọn **Writable Repository** để nhận `npm publish` qua group và ghi vào một hosted member. Nếu tổ chức không cấu hình tính năng này, CI nên publish **trực tiếp vào npm hosted**. Trong mọi trường hợp, vị trí member **không quyết định ngầm** đích publish; cần cấu hình writable target hoặc registry publish riêng đúng chức năng.

## 8. Docker group: thứ tự member và registry endpoint

Docker group cung cấp endpoint chung để pull từ Docker hosted/proxy:

```text
docker-public                (Docker group)
  1. docker-internal          (hosted, image nội bộ)
  2. docker-approved          (hosted, image đã kiểm định)
  3. dockerhub-proxy          (proxy -> Docker Hub)
```

Tài liệu Sonatype cho phép tạo `docker (group)` và sắp thành viên theo thứ tự mong muốn. Docker client thường kết nối qua **registry connector port, hostname hoặc cơ chế path-based routing được phiên bản hỗ trợ**, không thể tùy tiện dùng cú pháp Maven `/repository/maven-group/...` cho `docker pull`.

Ví dụ chỉ khi admin đã cấu hình `registry.example.internal:5001` là endpoint group:

```bash
docker login registry.example.internal:5001
docker pull registry.example.internal:5001/library/alpine:3.20
```

### 8.1. Cùng image name:tag ở hai member

Nếu `docker-internal` và `dockerhub-proxy` đều có `team/api:1.0` nhưng manifest khác nhau, độ ưu tiên member có thể tác động kết quả Docker pull của client. Cần xác minh digest **thực tế** và hiểu index/manifest đa kiến trúc:

```bash
docker buildx imagetools inspect registry.example.internal:5001/team/api:1.0
```

Kết quả còn phụ thuộc auth, Docker manifest negotiation, platform, trạng thái cache và phiên bản Nexus. **Tag có thể thay đổi**; CI/CD production nên ghi và deploy theo digest đã duyệt, đồng thời kiểm tra chữ ký/provenance nếu chính sách yêu cầu.

### 8.2. Những điểm cần thử riêng với Docker

- Quyền anonymous/authentication trên endpoint group và từng member, Docker Bearer Token Realm và proxy/nginx routing.
- Mapping repository name/namespace: `library/alpine` hoặc `team/api` có thể cần cấu hình path/connector phù hợp.
- Docker Hub authentication và rate limits: để proxy lên trước không có nghĩa không bị rate limit.
- Khi trả manifest bị lỗi hoặc upstream timeout, Nexus có thể trả 5xx, không được mặc định coi đó là “không có” và tiếp tục member khác.
- Nếu group có tính năng ghi ở edition được dùng, phải xác định writable target riêng; đừng hiểu group order là chính sách push.
- Kiểm tra các image references trong Kubernetes manifest/Helm chart sau khi đổi order, đặc biệt những tag không pin digest.

## 9. Group lồng nhau: kiểm soát độ phức tạp của chuỗi ưu tiên

Nexus hỗ trợ **group chứa group khác** ở các định dạng/cấu hình thích hợp. Ví dụ:

```text
maven-apps                   (group)
  1. maven-releases          (hosted)
  2. maven-shared            (group)
       1. maven-thirdparty   (hosted)
       2. maven-central      (proxy)
  3. maven-vendor            (proxy)
```

Group lồng nhau giúp tái sử dụng chính sách nguồn giữa các team, nhưng gây khó khi điều tra:

- Có **ít nhất hai cấp thứ tự**: vị trí group con trong group cha và vị trí members trong group con.
- Từ góc nhìn client, một artifact có thể tồn tại ở member con hoặc một member khác ở group cha.
- Metadata merge, caching và privileges có thể có hành vi phụ thuộc format/phiên bản.
- Nếu một proxy trỏ vào group khác và nhóm đó lại tham chiếu ngược, dễ tạo **vòng lặp proxy** hoặc lỗi cấu hình; tránh kiến trúc proxy chéo không được kiểm soát.

**Khuyến nghị:** chỉ dùng group lồng nhau khi có nhu cầu reuse rõ, lập sơ đồ cây và test các tọa độ trùng theo toàn bộ đường truy cập. Không giả định một lần kéo-thả ở group cha sẽ thay đổi vị trí mọi member ở group con.

## 10. Bảo mật: thứ tự member không thay thế ranh giới tin cậy

### 10.1. Dependency confusion

Giả sử namespace `com.acme` thuộc nội bộ; client muốn `com.acme:auth-sdk:3.1.0`. Nếu hosted chưa có bản đó nhưng proxy công cộng nằm trong group, request có thể đi tới upstream. Một bên thứ ba có thể lợi dụng tên package hoặc version gây nhầm lẫn; **hosted ở đầu vẫn không ngăn các request bị miss rơi xuống public proxy**.

Các kiểm soát cần phối hợp:

1. **Namespace rõ ràng:** dùng groupId/scope/repository name do tổ chức sở hữu; cân nhắc đăng ký/bảo vệ tên công cộng.
2. **Kiểm soát nguồn:** không cho proxy công cộng phục vụ namespace nội bộ trong trường hợp yêu cầu source-only.
3. **Group riêng theo mục đích:** release production, snapshot development, plugin hoặc các partner repositories có thể tách endpoint.
4. **Pin version/integrity:** Maven checksum/dependency verification, npm integrity/lockfile, Docker digest và chữ ký.
5. **Quyền tối thiểu:** phân tách read, publish và quyền cấu hình group/proxy.
6. **Kiểm tra artifact:** SBOM, SCA, policy và provenance theo yêu cầu.

### 10.2. Routing rules trong Nexus 3 khác member order

Nexus Repository 3 có **Routing Rules** áp trên **proxy repositories** để `ALLOW` hoặc `BLOCK` các request path phù hợp biểu thức chính quy. Khác với một số mô hình routing cũ của Nexus Repository 2, routing rule của Nexus 3 **không phải bảng lệnh điều hướng một request đến thành viên thứ N trong group**.

Ví dụ thiết kế:

- Trong proxy Maven Central, chặn đường dẫn thuộc namespace nội bộ `/com/acme/.*` nếu policy yêu cầu các artifact đó chỉ lấy từ hosted.
- Giữ `maven-releases` ở đầu group để các bản nội bộ được tra trước.
- Xác minh đường dẫn thực của Maven assets và metadata, ví dụ `/com/acme/auth/auth-sdk/...`.
- Dùng chức năng **Preview/Test** hoặc môi trường lab theo UI/version trước khi áp biểu thức vào production.
- Kiểm tra cả trường hợp artifact **chưa có trong hosted**: yêu cầu phải không vô tình lấy từ public proxy.

Một biểu thức regex viết sai có thể làm mất khả năng resolve dependency hợp lệ. Quy tắc `ALLOW/BLOCK` được áp trên proxy tương ứng **dù request đến qua group hay proxy trực tiếp**; đặt group order không vô hiệu hóa chúng.

### 10.3. Content selector và quyền group

**Content selector** giúp biểu diễn quy tắc quyền truy cập tới nội dung phù hợp trong những cấu hình Nexus hỗ trợ. Nó **khác routing rules** và **không phải một cách xếp thứ tự members**.

Sonatype mô tả quyền trên group có thể áp dụng đến các member theo quan hệ transitively **khi yêu cầu đi qua endpoint group**; nhưng request trực tiếp tới URL member vẫn cần quyền tương ứng trên member. Do đó:

- Kiểm tra quyền client với **URL group** và **URL member** riêng khi thử.
- Không dùng tài khoản admin khi cần chứng minh account CI read-only hoạt động.
- Đừng nghĩ cho phép đọc group đồng nghĩa cho phép upload mọi hosted bên trong.
- Kiểm tra chính sách content selectors, realm và edition/phiên bản khi thấy group trả 403 dù member có nội dung.

## 11. Hiệu năng: thứ tự nào làm group nhanh hơn?

Sonatype khuyến nghị đặt các nguồn **có xác suất khớp cao** gần đầu danh sách. Nhưng tối ưu nên dựa trên **đường truy cập thật** thay vì thứ tự dự đoán.

Ví dụ 10.000 lượt Maven resolve mỗi ngày:

| Loại request | Tỷ lệ minh họa | Thành viên thường khớp |
| --- | ---: | --- |
| SDK nội bộ | 25% | `maven-releases` |
| Snapshot dev | 10% | `maven-snapshots` |
| Thư viện công cộng | 60% | `maven-central-proxy` |
| Gói đối tác | 5% | `maven-vendor-proxy` |

Đây là số liệu **giả định**, không phải dữ liệu đo từ Nexus thực tế. Nếu kho đối tác ít khi khớp nhưng được đặt ngay trước Maven Central, Nexus có thể kiểm tra proxy đối tác thêm ở phần lớn request công cộng, tạo latency và tải upstream không cần thiết. Tuy nhiên nếu một namespace đối tác phải ưu tiên trước Central để bảo vệ nguồn, **tính đúng đắn và trust policy được ưu tiên hơn vài mili giây**.

### 11.1. Những thứ tác động hiệu năng ngoài thứ tự

- Cache hit/miss của proxy và khả năng kết nối upstream.
- Maximum Component Age, Maximum Metadata Age và Negative Cache TTL.
- Maven local cache, Gradle dependency cache, npm cache hoặc Docker layer cache của client.
- Group metadata merging, tần suất cập nhật snapshot/npm dist-tag.
- TLS/auth, DNS, network RTT, request rate, limit upstream.
- Storage I/O, blob store, database, JVM/CPU và cleanup tasks của Nexus.
- Số member trong group: càng nhiều proxy ít dùng, chi phí tìm kiếm miss càng có thể tăng.

**Không đưa proxy không cần dùng vào mọi group** chỉ để “phòng trường hợp thiếu package”. Hãy tạo group theo team/use-case và review thành viên định kỳ.

### 11.2. Đo hiệu quả trước/sau thay đổi

Ghi lại:

- P50/P95 thời gian download/resolve ở một bộ artifact **cố định**.
- HTTP 200/401/403/404/5xx và latency từ client qua Nexus.
- Tỷ lệ cache/requests upstream nếu hệ thống có metric đáng tin cậy.
- Các request tới thành viên nào và số lần thử upstream với package nội bộ chưa tồn tại.
- Sự khác biệt checksum/digest của artifact đã có ở nhiều member.

**Điều kiện so sánh:** cùng workload, cùng credential, kiểm soát cache local và lưu lại thứ tự member cũ/mới. Việc kết quả nhanh hơn ngay sau một lần chạy không chứng minh member order là nguyên nhân nếu cache vừa được làm ấm.

## 12. Cache: lý do đảo thứ tự mà client vẫn thấy bản cũ

Khi thay member order, một phần kết quả có thể bị ảnh hưởng bởi:

| Tầng | Dữ liệu có thể giữ | Cách điều tra |
| --- | --- | --- |
| **Maven local** | `~/.m2/repository`, metadata và file `.lastUpdated` | Dùng `-Dmaven.repo.local` trên client lab, kiểm tra `-U` nếu phù hợp |
| **Gradle local** | Dependency/metadata cache theo repository identity | Thử `--refresh-dependencies` hoặc Gradle user home riêng |
| **npm client** | Tarball/metadata, lockfile `resolved` và `integrity` | Xem `npm ci`, URL lockfile, cache và registry thật |
| **Docker client** | Image/layer/manifest theo tag/digest | Kiểm tra digest của image đã pull và registry endpoint |
| **Nexus proxy** | Component cache, metadata age, negative cache | Xem trạng thái proxy, TTL và upstream |
| **Nexus group** | Một số metadata/kết quả hợp nhất theo format | Xem version release notes, group cache và hành động invalidate |
| **Reverse proxy/CDN** | HTTP cache hoặc chuyển tuyến khác | Xem cache headers, upstream, request logs |

**Invalidate Cache** có thể được dùng có chọn lọc khi cần làm mới metadata hoặc negative cache. Theo tài liệu Sonatype, invalidate cache của **group** có thể tác động đến các member và làm sạch một số dữ liệu cache như Maven metadata hợp nhất. Nó không phải lệnh “xóa toàn bộ artifact” hay “đổi thứ tự cấp quyền”; cũng không tự xóa cache trên từng máy Maven/npm/Docker.

**Không chạy invalidate trên group production dùng chung chỉ để kiểm tra nhanh**. Hành động có thể tăng request upstream và ảnh hưởng các nhóm khác. Ưu tiên kiểm thử trên group lab, thu thập log, xác định nguyên nhân rồi mới chọn thao tác ít tác động nhất.

## 13. Quy trình thay đổi member order trong production

### Bước 1 — Kiểm kê và baseline

Ghi nhận:

- Tên group, định dạng, URL, member order đầy đủ và group lồng nhau.
- Mapping mỗi member: hosted/proxy/group, URL remote, cache TTL, trạng thái online, auth, blob store.
- Danh sách pipeline Maven/Gradle/npm/Docker đang đọc qua group.
- Các namespace/version dễ trùng nhau hoặc có lưu ý bảo mật.
- Hai hoặc ba artifact mẫu: **chỉ có ở hosted**, **chỉ có ở proxy**, **trùng đường dẫn ở hai member**.

### Bước 2 — Thiết kế thứ tự mới có rationale

Ví dụ:

```text
TRƯỚC:
1. maven-vendor-proxy
2. maven-central-proxy
3. maven-releases
4. maven-snapshots

SAU:
1. maven-releases
2. maven-snapshots
3. maven-vendor-proxy
4. maven-central-proxy
```

**Giải thích:** hosted nội bộ được ưu tiên; vendor nằm trước Central nếu có namespace cần giữ từ đối tác. Nếu namespace hai nguồn không trùng và Maven Central đáp ứng phần lớn request, có thể đặt Central trước vendor để giảm độ trễ; chỉ thực hiện sau đánh giá đúng đắn và kiểm chứng.

### Bước 3 — Chạy thử ở staging hoặc group riêng

Tạo group lab với members/định dạng giống production nhưng scope người dùng hạn chế; nếu dùng cùng member thật trong lab, **không đổi metadata/cache/permission trên member production một cách không kiểm soát**. Dùng artifact thử nghiệm ở hosted riêng nếu có thể.

Kiểm thử ít nhất:

1. GAV/npm name/Docker image chỉ có ở hosted.
2. Tọa độ chỉ có ở public proxy.
3. Tọa độ trùng nhưng có checksum/digest khác giữa hai hosted **của lab**.
4. Metadata Maven/npm có nhiều version/snapshot/dist-tag.
5. Lỗi quyền 401/403 và lỗi upstream 5xx.
6. Cache ấm/lạnh phía client và Nexus; ghi rõ điều kiện.

### Bước 4 — Lưu lại thứ tự cũ, review và thay đổi

Review với chủ sở hữu Nexus/security/CI nếu có thay đổi rủi ro nguồn. Chụp cấu hình/ghi vào IaC và tài liệu change. Thực hiện kéo-thả **Members** rồi Save tại UI hoặc update qua API hỗ trợ. Nếu tự động hóa, xác minh payload `memberNames` được giữ **đúng thứ tự**, không sort theo alphabet.

### Bước 5 — Xác minh tức thời và theo dõi

- Gửi request trực tiếp tới group trên một client sạch.
- So SHA-256 hoặc registry digest với nguồn được phê duyệt.
- Kiểm tra Maven POM/JAR/metadata, npm metadata/tarball, Docker manifest và đúng endpoint.
- Kiểm tra CI/CD đọc được dependency, plugin, package và image cần thiết.
- Theo dõi 401/403/404/5xx, latency, traffic upstream và cảnh báo bảo mật.
- Nếu có sự cố với version vừa publish, kiểm tra group metadata/negative cache và release notes trước khi invalidate.

### Bước 6 — Rollback có điều kiện

Nếu phát hiện member order mới gây sai bytes/namespace hoặc tăng lỗi, phục hồi **danh sách Members cũ chính xác**. Sau đó xác minh lại các test cases và cache/metadata liên quan. Rollback **thứ tự** không xóa artifact đã được client tải hoặc khôi phục những phiên bản package đã bị ghi đè/xóa ở backend; có thể cần xử lý riêng cache và release records.

Không dùng cleanup/compact blob store, xóa DB hoặc xóa toàn bộ proxy cache để “rollback nhanh” một thay đổi member order.

## 14. Các lỗi phổ biến và cách khoanh vùng

| Hiện tượng | Khả năng nguyên nhân | Kiểm tra và cách xử lý |
| --- | --- | --- |
| JAR lấy qua group khác JAR của hosted | Proxy/hosted khác đứng cao hơn hoặc collision | So member order, URL, SHA-256 của từng member; phục hồi nguồn ưu tiên |
| Maven release đúng nhưng version list/snapshot sai | Merged `maven-metadata.xml`, cache stale hoặc vấn đề phiên bản | Kiểm tra direct proxy/hosted metadata, group metadata và release notes |
| Dependency mới chỉ có trên upstream nhưng group trả 404 | Negative cache, remote blocked/offline, routing rule, auth | Kiểm tra upstream, proxy state, TTL và cache có chọn lọc |
| npm `latest` không như mong đợi | Dist-tag/metadata nhiều member, cache npm/group | So `npm view` qua hosted/proxy/group và lockfile; không chỉ kéo-thả member |
| Docker pull theo tag ra image khác | Tag trùng giữa member, platform/manifest hoặc registry mapping | Kiểm tra endpoint group, tag→digest, manifest/index |
| Build chỉ sai trên một máy | Maven/npm/Gradle/Docker local cache hoặc settings khác | Thử client cache sạch và kiểm tra group URL thực tế |
| Nhóm nội bộ bị tải từ nguồn public khi hosted thiếu version | Member fallback xuống proxy, namespace chưa bị chặn | Áp routing rule/namespace isolation và pin dependency |
| Chỉ admin tải được nhưng account CI 403 | Privilege group/member, content selector, realm | Kiểm tra quyền trên URL group với identity CI |
| Group đổi order mà hiệu năng kém hơn | Proxy chậm/ít hit được đặt quá cao, miss qua nhiều member | Đo request/latency, sắp lại dựa dữ liệu và nguồn tin cậy |
| Lỗi 502/503/504 chứ không 404 | Proxy remote, firewall/timeout hoặc backend Nexus | Kiểm tra log, health và trạng thái upstream; không coi lỗi là miss |
| npm publish qua group bị từ chối | Chưa bật/không hỗ trợ writable repository trong edition | Publish đúng npm hosted hoặc cấu hình writable target được hỗ trợ |
| Docker CLI không pull được từ `/repository/docker-group/` | Chưa cấu hình registry connector hoặc path routing | Dùng endpoint Docker đúng định dạng và TLS/auth |
| Đã đổi order nhưng UI Search vẫn hiển thị artifact cũ | Search index có phạm vi khác cách group resolve | Test GET theo URL và bytes thật; không dùng UI search làm chứng cứ duy nhất |
| Metadata group giữ bản cũ sau khi proxy đã cập nhật | Cache group hoặc lỗi đã biết ở một số phiên bản | So direct proxy/group, kiểm tra bản cài và invalidate có kiểm soát nếu cần |

### Lệnh chẩn đoán theo thứ tự

1. **Request thuộc định dạng nào?** Maven artifact, Maven metadata, npm package metadata/tarball hay Docker manifest?
2. **Client dùng endpoint nào?** Group, direct member, hoặc mirror/CDN khác?
3. **Asset có ở member nào?** Kiểm tra tọa độ/path/version, không chỉ tên package.
4. **Độ ưu tiên nào có hiệu lực?** Xem danh sách Members thực tế và nested groups.
5. **Có policy nào lọc đường đi?** Routing Rule, permissions, content selector, version policy.
6. **Metadata/cache nào có thể làm lệch nhận định?** Client cache, proxy cache, group merged metadata.
7. **Bằng chứng bytes?** Tải từng member hợp lệ và group, so digest trước/sau.
8. **Kết quả khi rollback?** Chỉ kết luận sau khi cùng testcase trở lại giá trị mong đợi.

## 15. Bài thực hành: ưu tiên hosted và kiểm chứng collision

### 15.1. Điều kiện

Chuẩn bị trong **Nexus lab**:

- Hai Maven hosted `maven-hosted-a` và `maven-hosted-b`.
- Một group `maven-order-lab` có đủ hai member.
- Một bộ artifact test dùng tọa độ `com.acme.lab:order-demo:1.0.0` với **hai phiên bản bytes khác nhau** trên A và B (chỉ thực hành trong lab và phù hợp version/redeploy policy).
- Tài khoản đọc group và tài khoản quản trị chỉnh Members, quyền tách biệt.
- Máy có `curl` và `sha256sum`; có thể dùng Maven để kiểm thử dependency resolution.
- URL `nexus.example.internal` là placeholder; thay bằng địa chỉ thật.

Không tạo collision thực nghiệm trên `maven-releases` production và không tái sử dụng tọa độ của artifact đang deploy.

### 15.2. Bước A — Quan sát thứ tự A trước B

1. Đặt group `maven-order-lab`: **A trước B**.
2. Tải `order-demo-1.0.0.jar` trực tiếp từ A, B và group.
3. Tính SHA-256 cho cả ba.
4. Ghi nhận digest của group trùng member nào.
5. Kiểm tra POM của hai bản, tránh demo chỉ thay JAR còn POM không có.

Bảng kết quả:

| Tài nguyên | Tọa độ thử | SHA-256 thực tế | Kết quả |
| --- | --- | --- | --- |
| Hosted A | `order-demo:1.0.0` | Điền khi thực hành | Bản A |
| Hosted B | `order-demo:1.0.0` | Điền khi thực hành | Bản B |
| Group (A → B) | `order-demo:1.0.0` | Điền khi thực hành | Kỳ vọng A |
| Group (B → A) | `order-demo:1.0.0` | Điền khi thực hành | Kỳ vọng B |

### 15.3. Bước B — Đảo thứ tự rồi kiểm chứng

1. Trong group, kéo B lên đầu và A xuống sau.
2. Save, mở lại group để kiểm tra.
3. Tải lại cùng asset qua group và so SHA-256.
4. Kiểm tra có HTTP/intermediate cache hoặc group metadata ảnh hưởng không; dùng request URL trực tiếp thay vì dựa Maven local cache.
5. Khôi phục A trước B và kiểm tra digest trở về A.

**Quan sát cần nêu:** với đường dẫn asset xác định và hai hosted hợp lệ, thay đổi order nên thay đổi nguồn được ưu tiên. Nếu kết quả khác dự kiến, không gắn nhãn bài học “thứ tự không hoạt động” trước khi kiểm tra auth, cache và path/version thực sự trùng.

### 15.4. Bước C — Thử hosted và proxy

Tạo group lab khác gồm Maven hosted và Maven Central proxy. Chọn một dependency **chỉ có ở proxy** và một artifact **chỉ có ở hosted**. Xác minh:

- Hosted được phục vụ từ member nội bộ dù proxy có hoặc không còn hoạt động.
- Artifact công cộng vẫn tải được qua proxy khi group không có nội dung tương ứng tại hosted.
- Một artifact chưa có ở cả hai trả lỗi thích hợp và có thể chịu negative cache.
- Metadata `maven-metadata.xml` có hành vi khác request JAR; quan sát và diễn giải.

### 15.5. Bước D — Viết phương án triển khai thực tế

Trả lời các câu hỏi:

1. Nếu công ty sở hữu namespace `com.acme`, bạn sẽ đặt hosted, proxy vendor, proxy Central theo thứ tự nào? Vì sao?
2. Nếu muốn **cấm** lấy `com.acme` từ public proxy khi hosted thiếu, ngoài đổi order còn phải cấu hình gì?
3. Nếu hai member có cùng GAV nhưng khác bytes, bạn làm thế nào để chứng minh nguồn ưu tiên đúng?
4. Nếu chỉ thấy npm dist-tag `latest` lạ, có đủ căn cứ kết luận group order sai không?
5. Nếu CI bị lỗi sau đổi order, những cache nào cần kiểm tra trước khi rollback hoặc invalidate?
6. Vì sao không publish artifact release vào group Maven dù group là endpoint đọc chung?

**Tiêu chí đạt:** mô tả đúng tra cứu theo thứ tự, chỉ ra ngoại lệ metadata, giữ được sự khác biệt giữa source priority và security policy, chứng minh bằng checksum/digest và có kế hoạch khôi phục member order.

## 16. Tình huống doanh nghiệp

### Tình huống 1 — Maven Central proxy đứng trước hosted

Một đội phát hành `com.acme:auth-sdk:3.0.0` vào hosted. Proxy Central cùng group đã cache artifact có tọa độ trùng. Hosted nằm thứ ba, proxy đứng thứ nhất; một số build tải bytes không như release manifest.

**Định hướng:** lấy digest từ hosted, proxy và group; kiểm tra thứ tự, collision, metadata/POM. Đưa hosted lên trên là bước sửa tra cứu, nhưng cần thêm namespace policy/routing rule trên proxy để không fallback sang nguồn công cộng nếu bản nội bộ thiếu. Gắn kết quả release vào checksum đáng tin, kiểm thử với client cache sạch.

### Tình huống 2 — npm hosted đặt đầu nhưng `latest` sai

Group chứa `npm-internal` trước `npmjs-proxy`. Developer cài `@acme/ui-kit@latest` và nhận version không như team UI mong đợi.

**Định hướng:** kiểm tra npm metadata và dist-tag trên hosted, proxy và group; xem cache/TTL, `package-lock.json`, registry source, hiệu lực scope. Không giả định chỉ chuyển hosted lên đầu là đủ để sửa metadata đã merge hoặc cache.

### Tình huống 3 — Nhóm Java thấy version SNAPSHOT mới rất chậm

`maven-public` có hosted snapshots và proxy upstream. Một SNAPSHOT vừa publish nhưng Maven client không thấy, dù group order đúng.

**Định hướng:** kiểm tra metadata snapshot ở hosted/proxy, merged metadata của group và Maven cache/update policy. Kiểm tra phiên bản Nexus nếu thuộc dòng có issue group metadata, sau đó invalidate có chọn lọc hoặc áp bản sửa theo hướng dẫn chính thức; không đổi member order ngẫu nhiên.

### Tình huống 4 — Docker group có hai image cùng tag

Docker hosted lưu `team/api:1.0` đã ký, Docker proxy có `team/api:1.0` từ remote khác. Sau khi đổi order, image chạy production có digest khác.

**Định hướng:** ngay lập tức kiểm tra tag→manifest digest thực tế, phiên bản/platform, endpoint, auth và nhóm. CD nên pin digest đã duyệt và xác minh signature/provenance. Phục hồi source priority, đồng thời cô lập namespace Docker nội bộ và giới hạn quyền publish.

### Tình huống 5 — Tối ưu tốc độ vô tình làm lộ nội dung nội bộ

Đội hạ tầng chuyển Maven Central proxy lên đầu do đáp ứng 80% dependency requests. Khi build yêu cầu version SDK nội bộ chưa publish, Nexus thử tìm trên public upstream.

**Định hướng:** performance không được vượt trust boundary. Tách namespace nội bộ, dùng routing rule ở proxy, kiểm tra group có member phù hợp và tổ chức mirror/endpoint theo team. Chỉ tối ưu các proxy public **sau khi** đảm bảo artifact nội bộ không rơi ra ngoài.

### Tình huống 6 — Chỉnh group order nhưng tải xuống không đổi

Admin kéo `maven-releases` lên đầu. Một developer chạy build nhiều lần vẫn nhận JAR cũ.

**Định hướng:** kiểm tra Maven local cache, repository ID, URL group thật và digest trên HTTP. Nếu một asset đã cache local, Maven không cần gọi Nexus. Thử local repo riêng và so digest qua group; đừng lập tức xóa blob hoặc database.

## 17. Checklist sắp xếp thứ tự group

- [ ] Xác định **format và type** của group, chỉ thêm các member phù hợp định dạng.
- [ ] Ghi lại danh sách Members **đúng thứ tự**, kể cả nested group và chủ sở hữu.
- [ ] Xác định source of truth của artifact nội bộ và ưu tiên hosted tương ứng.
- [ ] Đánh giá xung đột tọa độ giữa hosted, proxy vendor và public proxy; có digest/lockfile để kiểm chứng.
- [ ] Đã phân biệt **asset first match** và **metadata merge**, đặc biệt Maven snapshots/npm dist-tags.
- [ ] Cân nhắc độ trễ proxy, tỷ lệ match và số member trước khi tối ưu hiệu năng.
- [ ] Có kiểm soát namespace/routing rule và quyền; không coi order là phòng chống dependency confusion hoàn chỉnh.
- [ ] Biết Nexus 3 routing rules áp trên proxy, không dùng để chỉ định member thứ N.
- [ ] Có nhóm read rõ ràng cho Maven/Gradle/npm/Docker và publish hosted riêng hoặc writable target hỗ trợ.
- [ ] Kiểm tra Docker registry connector/path routing và image digest thực tế.
- [ ] Kiểm tra npm scope/metadata/lockfile thay vì chỉ đổi thứ tự khi `latest` không đúng.
- [ ] Đã có artifact lab thử **hosted-only, proxy-only và collision**.
- [ ] Đã kiểm tra với client cache sạch và quan sát log/request thực tế.
- [ ] Chỉ invalidate cache khi có bằng chứng cần làm mới; hiểu tác động tới group/members và upstream.
- [ ] Có baseline latency/error rate, thông báo thay đổi và rollback member order.
- [ ] Đã xác minh checksum/digest, quyền read, snapshots và các pipeline liên quan sau Save.
- [ ] Có audit trail và không trực tiếp chỉnh database/blob để khắc phục lỗi tra cứu.

## 18. Tài liệu tham khảo

Các nguồn chính thức và thảo luận kỹ thuật sau giúp đối chiếu chi tiết theo **phiên bản/edition Nexus đang chạy**:

1. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): cách thêm/xóa/đổi thứ tự Members; first-match, khuyến nghị hosted trước proxy và tối ưu theo xác suất khớp.
2. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): group repository, transitive member privileges và vai trò thứ tự thành viên.
3. [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): group Maven `maven-public` và member order.
4. [Sonatype — npm Registry](https://help.sonatype.com/en/npm-registry.html): tạo npm group và chọn thành viên.
5. [Sonatype — Grouping Docker Repositories](https://help.sonatype.com/en/grouping-docker-repositories.html): Docker group và registry connector.
6. [Sonatype — Routing Rules](https://help.sonatype.com/en/routing-rules.html): block/allow theo regex cho proxy, khác cơ chế routing của Nexus Repository 2.
7. [Sonatype — Repository Actions](https://help.sonatype.com/en/repository-actions.html): Invalidate Cache, group metadata và negative cache.
8. [Sonatype — Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html): số lượng proxy trong group, hiệu năng và vòng lặp giữa proxy/group.
9. [Sonatype — Publishing npm Packages](https://help.sonatype.com/en/publishing-npm-packages.html): writable group target trong các edition hỗ trợ.
10. [Sonatype — 3.93.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-93-0-release-notes.html): sửa lỗi cập nhật metadata Maven group cho một số phiên bản trước.
11. [Sonatype Community — Same-path asset in multiple group members](https://community.sonatype.com/t/if-a-group-repository-contains-two-repos-and-each-one-has-a-package-with-the-same-path-and-same-name-which-one-will-the-group-repo-take-precedence-what-are-the-rules-in-this-situation/10637): ví dụ khi các member có cùng path nhưng nội dung khác.

## 19. Tổng kết

Trong Nexus Repository, **thứ tự Members của group là một quyết định vận hành có tác động đến nội dung thực sự mà client nhận được**. Với asset cụ thể, Nexus thường tra cứu từ trên xuống và trả kết quả phù hợp đầu tiên; vì thế đặt **hosted nội bộ trước proxy** thường giúp ưu tiên bản phát hành do tổ chức kiểm soát và giảm overhead. Các proxy còn lại nên xếp theo độ tin cậy, phạm vi namespace và xác suất khớp.

Tuy nhiên, **metadata hợp nhất, cache và cơ chế riêng của Maven/npm/Docker** khiến không phải mọi câu trả lời đều là “member đầu tiên thắng”. Muốn sửa đúng khi có xung đột, phải xác minh bytes bằng checksum/digest, xem metadata thực tế, kiểm tra cache và đường client sử dụng. Để duy trì chuỗi cung ứng phần mềm an toàn, hãy kết hợp member order với namespace isolation, routing rules trên proxy, quyền truy cập tối thiểu và kiểm chứng artifact trước khi phát hành hoặc triển khai.
