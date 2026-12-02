# Cấu hình version policy, layout policy và kiểm tra kiểu nội dung

> **Chương:** Kho Maven  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành; bao gồm hosted, proxy, group, Maven, npm, Docker registry, tích hợp CI/CD, chính sách lưu giữ, quyền truy cập, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **version policy** của repository Maven 2 trong Nexus và chọn `RELEASE`, `SNAPSHOT` hoặc `MIXED` theo vòng đời artifact.
2. Giải thích **layout policy** `STRICT` và `PERMISSIVE`, nhận diện đường dẫn Maven đúng quy ước.
3. Phân biệt **strict content type validation** với kiểm tra bố cục, version, checksum và quét bảo mật.
4. Cấu hình một cặp Maven hosted repository cho release/snapshot, kết nối Maven client và kiểm tra đường đi từ CI đến Nexus.
5. Chẩn đoán các lỗi publish hoặc resolve thường gặp do chọn sai policy, sai đường dẫn, MIME type, quyền hoặc endpoint.

## 1. Bối cảnh: repository Maven 2 trong Nexus quản lý gì?

Nexus Repository cung cấp các repository theo **format** và **type**. Đối với Maven:

- **Format `maven2`:** tuân theo cấu trúc Maven 2 repository, gồm tọa độ package, POM, JAR/WAR và metadata.
- **Hosted:** nơi CI hoặc nhà phát triển có quyền **publish** artifact nội bộ.
- **Proxy:** điểm truy cập/cache đến một repository Maven upstream, ví dụ Maven Central.
- **Group:** một endpoint **đọc** kết hợp nhiều Maven hosted/proxy thành viên.

Đây là các chiều khác nhau: một Maven repository vẫn có thể là hosted, proxy hoặc group. Những policy trong bài giúp Nexus xử lý **artifact Maven** theo đúng vòng đời và bố cục. Chúng không thay thế phân quyền, retention, backup hay kiểm tra bảo mật.

Ví dụ tổ chức vận hành:

| Tên ví dụ | Format | Type | Mục đích |
| --- | --- | --- | --- |
| `maven-releases` | `maven2` | Hosted | CI xuất bản bản ổn định |
| `maven-snapshots` | `maven2` | Hosted | CI xuất bản bản phát triển |
| `maven-central-proxy` | `maven2` | Proxy | Cache dependency từ Maven Central |
| `maven-public` | `maven2` | Group | Developer/CI tải dependency qua một URL |

**Phạm vi thao tác:** Các bước thiết lập cụ thể tập trung vào **Maven 2 hosted** vì đây là nơi áp dụng chính sách chấp nhận bản upload rõ nhất. Tùy phiên bản/edition Nexus và recipe, một số trường cũng xuất hiện ở proxy/group, nhưng không nên suy luận rằng mọi repository đều có cùng hành vi upload.

## 2. Maven định danh và sắp xếp artifact như thế nào?

Maven nhận diện gói bằng **tọa độ**:

~~~text
groupId : artifactId : version [: packaging / extension] [: classifier]

Ví dụ:
com.example.platform : pricing-client : 1.7.0
~~~

Giả sử artifact là JAR với group `com.example.platform`, artifact `pricing-client` và version `1.7.0`. Layout Maven 2 thông dụng sẽ có đường dẫn:

~~~text
com/example/platform/pricing-client/1.7.0/pricing-client-1.7.0.jar
com/example/platform/pricing-client/1.7.0/pricing-client-1.7.0.pom
com/example/platform/pricing-client/maven-metadata.xml
~~~

Với các biến thể classifier, chẳng hạn `sources`:

~~~text
com/example/platform/pricing-client/1.7.0/pricing-client-1.7.0-sources.jar
~~~

**Giải thích từng phần:**

1. `groupId` đổi dấu chấm thành dấu gạch chéo trong đường dẫn: `com.example.platform` → `com/example/platform`.
2. `artifactId` tạo thư mục gói: `pricing-client`.
3. `version` tạo thư mục phiên bản: `1.7.0`.
4. Tên file ghép `artifactId-version[-classifier].extension`.
5. POM và metadata giúp Maven biết dependency, các phiên bản hiện có và cách resolve artifact; checksum có thể đi kèm để hỗ trợ kiểm tra toàn vẹn.

Vì vậy, **có một file `.jar` trên máy chủ chưa đủ** để Maven nhận ra nó là package hợp lệ. Repository phải có format, đường dẫn và metadata đúng kỳ vọng của Maven.

### Với SNAPSHOT, tên file có thể chứa timestamp

Khi dự án dùng version `1.8.0-SNAPSHOT`, Maven deploy thông thường có thể sinh snapshot định danh duy nhất theo timestamp và build number:

~~~text
com/example/platform/pricing-client/1.8.0-SNAPSHOT/
  pricing-client-1.8.0-20261130.023000-1.jar
  pricing-client-1.8.0-20261130.023000-1.pom
  maven-metadata.xml
~~~

Đây là ví dụ cấu trúc, **không phải tên file cần tự đặt thủ công**. Maven deploy plugin phối hợp metadata để ánh xạ phiên bản logic `1.8.0-SNAPSHOT` với file snapshot thực tế. Thời điểm, build number và các tệp phụ thuộc cấu hình công cụ.

## 3. Version policy: RELEASE, SNAPSHOT và MIXED

**Version policy** cho biết repository Maven chấp nhận nhóm version nào. Đây là cách tách dữ liệu đang phát triển khỏi dữ liệu đã phát hành.

| Version policy | Phù hợp với | Ví dụ được kỳ vọng | Tình huống không phù hợp |
| --- | --- | --- | --- |
| **RELEASE** | Bản đã phát hành, có danh tính ổn định | `1.7.0`, `2.0.1`, `3.0.0-rc1` nếu được tổ chức coi là bản không có hậu tố SNAPSHOT | `1.8.0-SNAPSHOT` |
| **SNAPSHOT** | Bản phát triển còn thay đổi | `1.8.0-SNAPSHOT` | `1.7.0` |
| **MIXED** | Cần chấp nhận cả release lẫn snapshot theo chủ đích | Cả `1.7.0` và `1.8.0-SNAPSHOT` | Không phù hợp nếu muốn tách quyền, retention và kỳ vọng bất biến theo vòng đời |

Tên UI có thể viết `Release`, `Snapshot`, `Mixed`, còn API thường dùng `RELEASE`, `SNAPSHOT`, `MIXED`. Cần đọc cấu hình thực tế của phiên bản Nexus đang vận hành.

### 3.1. RELEASE

Chọn `RELEASE` cho repository chứa những artifact ổn định mà các đội khác dùng làm dependency hoặc CD dùng để triển khai. Ví dụ:

~~~text
com.example.platform:pricing-client:1.7.0
com.example.platform:pricing-client:2.0.0
~~~

Trong một quy trình tốt, release đã công bố được xem là **bất biến**: một tọa độ version phải trả cùng nội dung theo thời gian. Điều này cần **thêm deployment/write policy**, quyền truy cập và quy trình CI phù hợp; **version policy RELEASE không tự cấm ghi đè bản phát hành**.

### 3.2. SNAPSHOT

Chọn `SNAPSHOT` cho bản build đang phát triển, được CI publish thường xuyên:

~~~text
com.example.platform:pricing-client:1.8.0-SNAPSHOT
~~~

SNAPSHOT có thể thay đổi nội dung giữa các lần build và tạo nhiều bản snapshot có timestamp. Điều đó hữu ích để kiểm thử tích hợp nhưng đòi hỏi retention/cleanup riêng, tránh làm đầy blob store và metadata. Khi cần phát hành bản ổn định, pipeline đổi version thành `1.8.0` rồi publish vào release repository.

**Điểm cần nhớ:** Maven client có chính sách cập nhật snapshot và metadata; nếu một nhóm không nhận được bản mới, nguyên nhân có thể là Maven local cache/update policy, metadata hoặc repository group, chứ không chỉ Nexus version policy.

### 3.3. MIXED

`MIXED` chấp nhận cả release và snapshot. Nó có thể hữu ích cho môi trường thử nghiệm hoặc hệ thống legacy có quy trình chưa tách được hai dòng artifact. Tuy nhiên, với CI/CD production, nhiều đội thường chọn **hai hosted repository riêng** để:

- Quy định rõ ai được publish release.
- Áp dụng thời gian lưu snapshot ngắn hơn release.
- Đặt deployment policy khác nhau giữa hai luồng.
- Giảm nguy cơ pipeline dùng nhầm bản phát triển trong môi trường ổn định.
- Điều tra, backup và cấp dung lượng theo vòng đời rõ ràng hơn.

MIXED **không phải** cơ chế tự động chuyển SNAPSHOT thành RELEASE, và cũng không tự làm phiên bản “ổn định hơn”.

### 3.4. Version policy và Maven version không giống nhau

| Khái niệm | Được định nghĩa ở đâu? | Ví dụ |
| --- | --- | --- |
| **Project version** | `pom.xml` hoặc cấu hình build Maven | `1.8.0-SNAPSHOT` |
| **Repository version policy** | Cấu hình repository trên Nexus | `SNAPSHOT` |
| **Deployment/write policy** | Cấu hình lưu trữ của hosted repository | Cho phép ghi, chỉ ghi lần đầu hoặc không nhận deploy |
| **Retention/cleanup policy** | Quy trình và task dọn artifact | Giữ snapshot theo thời hạn hoặc tiêu chí đã phê duyệt |

Nếu Maven `pom.xml` còn `-SNAPSHOT` nhưng CI deploy vào repository `RELEASE`, Nexus có thể từ chối vì không khớp version policy. Không thể sửa đúng bằng cách đổi tên repository: phải chỉnh version hoặc chọn đúng endpoint.

## 4. Layout policy: STRICT và PERMISSIVE

**Layout policy** kiểm soát mức độ tuân thủ **bố cục đường dẫn Maven 2**.

| Layout policy | Cách hiểu | Đề xuất dùng |
| --- | --- | --- |
| **STRICT** | Yêu cầu nội dung/đường dẫn phù hợp layout Maven 2 chuẩn | Mặc định tốt cho kho Maven mới, đặc biệt hosted của CI |
| **PERMISSIVE** | Cho phép những đường dẫn không tuân thủ chặt bố cục Maven theo khả năng của recipe | Chỉ khi cần tương thích một nguồn hoặc quy trình legacy đã được kiểm chứng |

### 4.1. Điều gì khiến một đường dẫn “đúng layout”?

Đường dẫn chuẩn cho tọa độ `com.example.platform:pricing-client:1.7.0`:

~~~text
/repository/maven-releases/com/example/platform/pricing-client/1.7.0/pricing-client-1.7.0.jar
~~~

Các đường dẫn **không** phải đường dẫn artifact Maven 2 chuẩn cho cùng tọa độ:

~~~text
/repository/maven-releases/shared/pricing-client.jar
/repository/maven-releases/com.example.platform/pricing-client/1.7.0/pricing-client-1.7.0.jar
/repository/maven-releases/com/example/platform/pricing-client/latest/pricing-client.jar
~~~

Trong các đường dẫn ví dụ trên, `shared/` bỏ qua tọa độ GAV, `com.example.platform` chưa được chuyển thành đường dẫn và `latest` không phải phiên bản artifact thực tế đã khai báo.

Maven deploy plugin thông thường sinh đúng layout dựa trên POM. Các trường hợp upload thủ công bằng `curl`, công cụ copy file hoặc pipeline custom dễ tạo path sai hơn.

### 4.2. STRICT giúp gì?

- Giảm khả năng đưa các tệp tùy ý, không theo bố cục Maven vào hosted repository.
- Giữ endpoint nhất quán với cách Maven và Gradle tìm POM/JAR/metadata.
- Giúp phát hiện sớm pipeline tự tạo path sai, thay vì để lỗi xuất hiện ở downstream.

Tuy nhiên, `STRICT` **không bảo đảm** rằng POM là XML đúng ngữ nghĩa, rằng JAR an toàn, rằng version đúng quy trình release hoặc rằng mọi dependency có thể resolve thành công. Nó tập trung vào **layout**, không phải mọi mặt của nội dung.

### 4.3. PERMISSIVE dùng trong trường hợp nào?

Có những repository legacy chứa asset Maven ở đường dẫn không chuẩn, hoặc dùng một công cụ publish cũ không tuân thủ hoàn toàn Maven 2 layout. Trong phạm vi giải pháp được Nexus hỗ trợ, chế độ permissive có thể phục vụ yêu cầu tương thích.

Đổi sang `PERMISSIVE` có thể làm tăng khả năng nhận/phục vụ đường dẫn không chuẩn, nhưng Maven client vẫn cần **tọa độ và metadata có thể resolve**. Permissive không tự sửa POM, sinh metadata đúng hay làm cho layout lỗi trở thành artifact Maven chuẩn.

Với hệ thống mới, ưu tiên **sửa pipeline thành publish Maven đúng giao thức và GAV** trước khi nới layout policy. Nếu cần ngoại lệ cho dữ liệu legacy, nên tách repository riêng và ghi lại lý do.

### 4.4. Layout policy và repo format

Một Maven 2 hosted strict layout khác hoàn toàn với Raw hosted:

- Maven 2 strict kỳ vọng GAV và Maven layout.
- Raw cho phép quản lý file HTTP theo đường dẫn tùy quy ước nhưng không tự đóng vai trò Maven registry đầy đủ.

Đổi `STRICT` sang `PERMISSIVE` **không chuyển format Maven thành Raw** hoặc làm repository phục vụ npm/Docker registry protocol.

## 5. Strict Content Type Validation: kiểm tra kiểu nội dung

**Strict Content Type Validation** là một thiết lập kiểm tra kiểu nội dung upload (nếu recipe/phiên bản Nexus cung cấp), thường nằm trong nhóm **Storage** của repository. Khi bật, Nexus kiểm tra rằng media type của nội dung được đưa vào phù hợp quy tắc/định dạng mong đợi đối với asset.

Mục tiêu là giảm nguy cơ một client đặt nội dung không phù hợp vào kho, ví dụ file tuy mang tên `.jar` nhưng có kiểu nội dung không tương thích. Việc triển khai và danh sách MIME type chấp nhận cụ thể phụ thuộc **phiên bản và format**; cần xác minh bằng thử nghiệm trên đúng hệ thống đang dùng.

### 5.1. Phân biệt bốn kiểu kiểm tra

| Cơ chế | Nó kiểm tra gì? | Nó **không** thay thế cho |
| --- | --- | --- |
| **Version policy** | Version có thuộc nhóm release/snapshot được phép không? | Cấm ghi đè release, quét bảo mật |
| **Layout policy** | Asset có tuân thủ đường dẫn/bố cục Maven được yêu cầu không? | Kiểm tra MIME type, nội dung byte |
| **Strict Content Type Validation** | Kiểu nội dung được tải lên có phù hợp quy tắc của repository/asset không? | Phân tích POM đầy đủ, kiểm tra mã độc, chữ ký |
| **Checksum/digest và chữ ký** | Tính toàn vẹn nội dung và/hoặc nguồn phát hành theo cơ chế xác minh | Policy version/layout hoặc quản trị quyền |

**Strict content type validation không phải công cụ quét malware, SBOM hay phân tích lỗ hổng dependency.** Khi cần kiểm tra an toàn chuỗi cung ứng, tổ chức phải bổ sung quét dependency/image, xác minh chữ ký, provenance và quy trình phê duyệt tương ứng.

### 5.2. Nội dung Maven thường gặp

| Asset | Vai trò | Kiểu nội dung thường thấy (tham khảo) |
| --- | --- | --- |
| `.pom` | Metadata dự án và dependency theo POM XML | XML (`application/xml`, `text/xml` tùy client/hệ thống) |
| `.jar`, `.war` | Artifact nhị phân/ZIP cấu trúc theo loại đóng gói | Thường `application/java-archive`, `application/zip` hoặc `application/octet-stream` tùy công cụ |
| `maven-metadata.xml` | Danh sách version và thông tin snapshot | XML |
| Các tệp checksum | Hỗ trợ kiểm tra hash artifact | Văn bản hoặc loại MIME được hệ thống chấp nhận |

Các giá trị ở bảng là **minh họa về MIME type có thể gặp**, không phải danh sách chấp nhận chính thức của Nexus cho từng suffix. Nhiều Maven client/upload tool sử dụng kiểu truyền phù hợp mà không cần thao tác thủ công.

### 5.3. Khi có lỗi content type

Ví dụ một pipeline HTTP thủ công gửi request upload với header `Content-Type` sai hoặc tải lên một file không đúng loại được nhận diện. Khi strict validation bật, Nexus có thể từ chối request. Tùy phiên bản/route, mã HTTP và thông báo lỗi khác nhau.

Quy trình xử lý:

1. Ghi lại **URL, phương thức upload, tên file, HTTP status và thông báo từ Nexus**.
2. Kiểm tra file có thực sự là JAR/POM/metadata Maven hợp lệ theo yêu cầu của pipeline hay không.
3. Kiểm tra MIME type mà client gửi, proxy trung gian có sửa header hay không và đường dẫn trong request.
4. Ưu tiên dùng `mvn deploy` hoặc `mvn deploy:deploy-file` được cấu hình đúng thay vì ghép HTTP request thủ công.
5. Nếu cần ngoại lệ, đánh giá vì sao MIME type không tương thích và thử cấu hình phù hợp trong repository **lab** trước khi thay production policy.

**Không tắt strict validation ngay khi thấy HTTP 4xx:** lỗi cũng có thể do version policy, layout, quyền, thành viên group hoặc version đã tồn tại. Chỉ thay setting sau khi xác định nguyên nhân.

## 6. Thiết kế policy cho release và snapshot

Một cấu hình điển hình trên Nexus Repository dùng hai Maven 2 hosted repository:

| Trường cấu hình | `maven-releases` | `maven-snapshots` |
| --- | --- | --- |
| Format / Type | Maven 2 / Hosted | Maven 2 / Hosted |
| Version policy | **RELEASE** | **SNAPSHOT** |
| Layout policy | **STRICT** | **STRICT** |
| Strict Content Type Validation | Bật khi phù hợp và được hỗ trợ; kiểm thử với Maven client | Bật khi phù hợp và được hỗ trợ; kiểm thử với Maven client |
| Deployment/write policy | **Không cho ghi đè** sau publish lần đầu | Có thể cho phép cập nhật/snapshot theo quy trình CI |
| Blob store | Chọn backend bền vững có đủ dung lượng | Chọn backend phù hợp với tốc độ ghi và retention |
| Cleanup | Giữ release theo vòng đời hỗ trợ/rollback | Giữ snapshot theo hạn dùng ngắn hơn |
| Quyền publish | Chỉ release pipeline/tài khoản có thẩm quyền | CI development theo repository/project |
| Quyền đọc | Consumer/CD được phép | CI tích hợp/dev theo nhu cầu |

**Lưu ý:** Tên trường **Deployment policy** (ví dụ Allow redeploy, Disable redeploy, Read-only) và tên **writePolicy** của REST API (ví dụ `ALLOW`, `ALLOW_ONCE`, `DENY`) có thể khác cách hiển thị theo phiên bản. Policy `ALLOW_ONCE` giúp từ chối ghi đè nội dung đã có tại cùng đường dẫn; cần kiểm chứng cả metadata và cơ chế snapshot trên môi trường thật.

### 6.1. Bốn lớp kiểm soát đi cùng nhau

~~~mermaid
flowchart LR
    A["CI build Maven"] --> B["Xác định version từ POM"]
    B --> C{"Repository version policy"}
    C -->|RELEASE / SNAPSHOT phù hợp| D{"Layout policy"}
    C -->|Không phù hợp| X["Từ chối deploy"]
    D -->|Đường dẫn phù hợp| E{"Content type validation"}
    D -->|Sai layout| X
    E -->|Chấp nhận nội dung| F{"Quyền và deployment/write policy"}
    E -->|Không hợp lệ| X
    F -->|Được phép ghi| G["Hosted Maven + blob / metadata"]
    F -->|Thiếu quyền hoặc ghi đè bị chặn| X
~~~

Sơ đồ thể hiện **các câu hỏi chính sách cần đạt** khi xuất bản; không đại diện thứ tự xử lý nội bộ cố định của Nexus. Nexus có thể kiểm tra xác thực/quyền trước các validation khác; mã lỗi đầu tiên phụ thuộc đường đi request.

### 6.2. Cấu hình trong giao diện quản trị

Tên menu có thể thay đổi theo phiên bản, nhưng quy trình thường là:

1. Mở mục **Repositories** trong phần quản trị Nexus và tạo **Maven 2 (hosted)**.
2. Đặt tên rõ vai trò, ví dụ `maven-releases`.
3. Chọn **Version policy = Release** và **Layout policy = Strict**.
4. Trong phần storage, chọn blob store, thiết lập chính sách deploy không cho ghi đè và bật kiểm tra content type khi có và phù hợp.
5. Lưu cấu hình, kiểm tra repository online, đường dẫn URL, role/privilege dành cho CI và policy lưu giữ.
6. Tạo `maven-snapshots` tương tự nhưng chọn **Snapshot** và deployment policy theo quy trình phát triển.
7. Tạo Maven proxy/group cho luồng resolve dependency nếu cần, rồi thiết lập đúng member và thứ tự ưu tiên.

**Đừng chọn `maven2 (group)` làm đích upload**: group chủ yếu phục vụ một URL đọc tổng hợp. Pipeline phải deploy vào hosted phù hợp.

### 6.3. Ví dụ cấu hình REST API để hiểu các field

Một số phiên bản Nexus Repository 3 cung cấp REST API quản lý repository như `POST /service/rest/v1/repositories/maven/hosted`. JSON sau là **mẫu cấu hình minh họa**, cần kiểm tra schema API/Swagger của **phiên bản Nexus đang vận hành** trước khi chạy:

~~~json
{
  "name": "maven-releases",
  "online": true,
  "storage": {
    "blobStoreName": "default",
    "strictContentTypeValidation": true,
    "writePolicy": "ALLOW_ONCE"
  },
  "maven": {
    "versionPolicy": "RELEASE",
    "layoutPolicy": "STRICT"
  }
}
~~~

Trường `storage.strictContentTypeValidation` thể hiện chính sách kiểm tra kiểu nội dung; `maven.versionPolicy` và `maven.layoutPolicy` là hai policy độc lập. Cấu trúc payload và các field bổ sung/thay đổi có thể phụ thuộc API thực tế. Không gửi request này tới hệ thống production trước khi xác minh tên repository, blob store, quyền và quy trình triển khai cấu hình.

## 7. Cấu hình Maven client để publish vào đúng hosted repository

### 7.1. Dự án Maven khai báo đích phát hành

Ví dụ trong `pom.xml` của thư viện:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.platform</groupId>
  <artifactId>pricing-client</artifactId>
  <version>1.7.0</version>
  <packaging>jar</packaging>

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
</project>
~~~

Maven dùng `<repository>` khi version là release và `<snapshotRepository>` cho SNAPSHOT. **ID** trong `distributionManagement` liên kết với **server credentials** trong Maven `settings.xml` của CI; URL trong ví dụ phải thay theo môi trường.

### 7.2. Credentials và mirror đọc dependency

Ví dụ đoạn `settings.xml` minh họa trên CI:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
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
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Đây là **placeholder**, không phải dữ liệu xác thực. Pipeline phải đưa credential từ secret manager vào môi trường build một cách an toàn, tránh commit `settings.xml` có mật khẩu/token thật lên Git. Nếu mirror/private repositories cần xác thực, phải cấu hình một `server` phù hợp với ID `nexus-public` (tùy chính sách).

**Phân biệt rõ:**

- `distributionManagement`: đích **deploy/publish** vào Maven **hosted**.
- `mirror`: đích **resolve/download** dependency, thường qua Maven **group**.
- Version trong POM quyết định Maven dùng release hay snapshot deployment endpoint.
- Chính Nexus kiểm tra version policy/layout/content type, còn quyền ghi được quyết định bởi role/privilege và deployment policy.

### 7.3. Publish bằng CI

Với dự án release `1.7.0`:

~~~bash
mvn -B -s /path/to/ci-settings.xml clean deploy
~~~

Để thử SNAPSHOT, thay version của dự án thành `1.8.0-SNAPSHOT` trong quy trình release/versioning được kiểm soát, rồi chạy cùng lệnh. Maven deploy plugin sẽ chọn `snapshotRepository` nếu đã cấu hình.

Để xác nhận dependency có thể tải từ Maven group:

~~~bash
mvn -B -U -s /path/to/ci-settings.xml \
  dependency:get \
  -Dartifact=com.example.platform:pricing-client:1.7.0
~~~

`-U` yêu cầu Maven chủ động kiểm tra cập nhật đối với snapshot và một số trạng thái dependency; việc resolve thực tế còn phụ thuộc mirror, metadata, local repository và policy client. Kiểm tra bằng pipeline/host khác giúp tránh hiểu lầm rằng bản build chạy được chỉ vì local `~/.m2/repository` đã có file.

### 7.4. Một số kiểm tra đọc không cần deploy

Trong môi trường có quyền đọc phù hợp, có thể kiểm tra URL của artifact đã publish:

~~~bash
curl -fI \
  https://nexus.example.com/repository/maven-releases/com/example/platform/pricing-client/1.7.0/pricing-client-1.7.0.jar
~~~

Phản hồi HTTP thành công cho thấy endpoint có thể trả asset tại đường dẫn; để xác thực artifact hoàn chỉnh, cần **download thực tế**, kiểm tra checksum theo quy trình và dùng Maven resolve trong một dự án khác. Repository riêng tư cần cung cấp credentials bằng phương thức an toàn.

## 8. Kịch bản kiểm tra policy trong môi trường lab

Để xác nhận cấu hình đã hoạt động, tạo repository test riêng với tài khoản CI có quyền tối thiểu. Không cố ý publish dữ liệu sai hoặc thay policy trực tiếp trên production.

| Ca kiểm thử | Kho và policy | Thao tác | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| **A — Release hợp lệ** | `maven-releases` / RELEASE, STRICT | `mvn deploy` bản `1.7.0` lần đầu | Publish thành công nếu có quyền và artifact hợp lệ |
| **B — Snapshot vào release** | `maven-releases` / RELEASE | Thử deploy `1.8.0-SNAPSHOT` tới release URL | Bị từ chối do version policy |
| **C — Snapshot hợp lệ** | `maven-snapshots` / SNAPSHOT, STRICT | `mvn deploy` bản `1.8.0-SNAPSHOT` | Publish thành công nếu cấu hình phù hợp |
| **D — Release vào snapshot** | `maven-snapshots` / SNAPSHOT | Thử deploy bản `1.7.0` tới snapshot URL | Bị từ chối do version policy |
| **E — Đường dẫn không chuẩn** | Maven hosted / STRICT | Dùng công cụ test gửi asset theo path không đúng Maven layout | Có thể bị từ chối theo layout policy |
| **F — MIME type không phù hợp** | Hosted có bật strict content validation | Upload asset lab với content type hoặc nội dung không khớp | Có thể bị từ chối theo cơ chế validation của phiên bản |
| **G — Ghi đè release** | Hosted / `ALLOW_ONCE` | Publish lại cùng asset path đã có với nội dung khác | Bị chặn theo write/deployment policy |
| **H — Tải qua group** | `maven-public` / Maven group | Resolve GAV đã publish với Maven từ client mới | Lấy được artifact từ hosted member phù hợp |

**Để test B và D có chủ đích:** chạy trên một repository lab hoặc điều chỉnh `distributionManagement` của dự án test, vì Maven bình thường tự chọn đúng `repository` hoặc `snapshotRepository` theo version. Việc “đưa nhầm” vào một URL không mặc định xảy ra chỉ bằng cách chạy `mvn deploy` trên POM đã cấu hình đúng.

**Khi đánh giá E và F:** “có thể bị từ chối” phản ánh kiểm tra phụ thuộc recipe/phiên bản, cách request được gửi và nội dung asset. Ghi chính xác lỗi và đối chiếu cấu hình thực tế; không suy luận máy chủ đang kiểm tra byte content, extension hay header theo một thuật toán cố định khi chưa xác minh.

### Biên bản kiểm thử nên ghi những gì?

- Phiên bản Nexus và format/type của repository.
- Version/layout/content validation/deployment policy đang đặt.
- Lệnh publish, Maven version, POM version và URL đích.
- HTTP status, log Maven/Nexus, checksum và GAV được lưu.
- Hành vi download sau khi publish, kể cả từ một CI runner sạch.
- Với SNAPSHOT, metadata và các file timestamped được tạo như thế nào.

Điều này giúp phân biệt **lỗi policy** với lỗi client/network/credentials.

## 9. Những lỗi thường gặp và cách tìm nguyên nhân

| Biểu hiện | Nguyên nhân đáng kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `mvn deploy` bản `-SNAPSHOT` bị từ chối tại release repository | Version policy là RELEASE hoặc URL sai | Đối chiếu POM version, `distributionManagement` và target hosted |
| Release upload lên snapshot repository bị từ chối | Version policy SNAPSHOT | Dùng release endpoint hoặc sửa quy trình version |
| HTTP 4xx khi upload path tự dựng | Không tuân thủ Maven layout, sai content type hoặc policy khác | Xem path thật, MIME/header, message server và dùng Maven plugin chuẩn |
| Cùng release version publish lần hai bị từ chối | `ALLOW_ONCE`/Disable redeploy hoặc asset đã tồn tại | Tăng version để tạo bản mới; tránh ghi đè release |
| Có JAR trên Nexus nhưng Maven không resolve GAV | File nằm ở Raw hoặc layout/POM/metadata sai | Xác nhận format `maven2`, tọa độ, tên file, POM và URL |
| `401 Unauthorized` | Client chưa xác thực, server ID thiếu hoặc token sai | Kiểm tra `settings.xml`, CI secret, authentication realm |
| `403 Forbidden` | Tài khoản không có quyền write/read tương ứng | Kiểm tra role/privilege trên repository; không cấp quyền quản trị tràn lan |
| `404 Not Found` khi resolve qua group | Không có artifact, group thiếu member, URL/GAV sai hoặc metadata/cache chưa cập nhật | Kiểm tra hosted trực tiếp, group members, Maven local cache và proxy |
| SNAPSHOT cũ vẫn được sử dụng | Client cache/update policy, `maven-metadata.xml` hoặc snapshot version | Kiểm tra metadata, clean runner và Maven update policy |
| Thông báo validation về content type | Client gửi MIME không phù hợp, file sai loại, proxy sửa header | Đối chiếu file, tên extension, request header; thử tool chuẩn trong lab |
| Nexus publish chậm hoặc lỗi ghi | Blob store đầy, DB/metadata lỗi, quyền thư mục hoặc storage I/O | Đo filesystem/inode, log Nexus và health của backend |

**Phân biệt các nhóm lỗi:**

- `401/403` thường gợi ý xác thực/quyền, không phải version policy.
- `404` khi tải dependency thường liên quan đường dẫn, GAV, member và metadata.
- Một lỗi `400/409/4xx` lúc deploy có thể liên quan validation hoặc write policy; **đọc thông điệp chính xác** thay vì gán cứng một status cho một chính sách.
- HTTP status có thể bị tác động bởi reverse proxy, authentication và phiên bản Nexus.

### Quy trình chẩn đoán ưu tiên

1. **Ghi nhận yêu cầu thực tế:** Maven command, POM version, URL, repository name, HTTP status, response và timestamp.
2. **Xác minh format/type:** phải là `maven2 + hosted` cho đích deploy; đích resolve có thể là `maven2 + group`.
3. **Kiểm tra version policy:** release hay snapshot? Maven có chọn đúng phần `distributionManagement`?
4. **Kiểm tra layout:** đường dẫn có khớp groupId/artifactId/version và naming chuẩn?
5. **Kiểm tra kiểu nội dung:** MIME/header/file hợp lệ? Strict Content Type Validation đang bật không?
6. **Kiểm tra triển khai:** account có quyền? Repo có `ALLOW_ONCE` hay read-only? Artifact đã tồn tại?
7. **Kiểm tra metadata/cache/storage:** POM/metadata đã publish, blob/database còn chỗ, group member có đúng?
8. **Thử lại có kiểm soát** trong môi trường lab hoặc runner sạch và lưu log để đối chiếu.

Không dùng cách “thử cho chạy” bằng cách đổi cả version policy thành MIXED, layout thành PERMISSIVE, tắt content validation và cho phép ghi đè cùng lúc; như vậy sẽ che mất nguyên nhân và mở rộng rủi ro cho hệ thống phát hành.

## 10. Tích hợp với CI/CD và vận hành dài hạn

Ba policy trọng tâm có giá trị lớn nhất khi liên kết với **quy trình phát hành**.

### 10.1. Một luồng build – publish – deploy nhất quán

~~~mermaid
flowchart LR
    Git["Git commit"] --> CI["CI: test / package"]
    CI --> V{"POM version"}
    V -->|Release| RH["Maven RELEASE hosted"]
    V -->|SNAPSHOT| SH["Maven SNAPSHOT hosted"]
    RH --> GR["Maven group đọc"]
    SH --> GR
    PR["Maven upstream"] --> PX["Maven proxy"]
    PX --> GR
    GR --> CL["CI consumer / developer"]
    RH --> CD["CD lấy release đã chọn"]
~~~

Trong ví dụ, CI chọn repository theo version; người dùng/CI khác thường tải qua group. CD cần ghi nhận **GAV, checksum và commit/build ID** để triển khai đúng bản đã kiểm thử.

### 10.2. Quyền truy cập và bảo mật

- Tách tài khoản CI publish release khỏi tài khoản dùng thử/snapshot khi chính sách yêu cầu.
- Chỉ cấp quyền upload đúng hosted repository; developer/CD có quyền đọc theo nhu cầu.
- Cất token trong CI secret manager, tránh in header hoặc credentials trong log.
- Dùng HTTPS, kiểm tra chứng chỉ và proxy; từ chối giao thức không an toàn theo chính sách tổ chức.
- Dùng cơ chế quét dependency/SBOM, ký artifact hoặc xác minh provenance nếu yêu cầu kiểm soát chuỗi cung ứng.

**Chọn RELEASE + STRICT + strict content validation không chứng minh rằng artifact không có lỗ hổng.**

### 10.3. Dung lượng, retention và sao lưu

- SNAPSHOT thường phát sinh liên tục, cần cleanup phù hợp và giám sát tăng trưởng metadata/blob.
- RELEASE thường giữ lâu hơn; `ALLOW_ONCE` kết hợp versioning giúp phục vụ rollback đáng tin cậy.
- Proxy cache còn cần policy riêng; group không phải một bản sao đầy đủ của tất cả member.
- Backup phải nhất quán giữa **database/metadata và blob store**, có diễn tập restore. Chỉ sao chép riêng file JAR hoặc riêng blob không bảo đảm khôi phục đầy đủ repository.
- Tính dung lượng và inode cho cả hosted/proxy, database, logs và temporary files. Khi cleanup Nexus xóa asset ở mức logic, dung lượng vật lý có thể cần tác vụ thu hồi blob theo phiên bản/loại storage.

### 10.4. Khi nào nên thay policy?

Thay chính sách trên repository đang dùng có thể ảnh hưởng pipeline, metadata và artifact cũ. Chẳng hạn đang dùng MIXED rồi chuyển sang RELEASE có thể chặn các snapshot tiếp theo nhưng **không tự chuyển hoặc xóa snapshot đã lưu**. Tương tự, đổi PERMISSIVE thành STRICT không bảo đảm sửa lại đường dẫn cũ.

Khi muốn siết policy, quy trình an toàn hơn là:

1. Kiểm kê repository, version đang lưu, client và endpoint sử dụng.
2. Xác định policy đích, những client cần sửa, dữ liệu legacy cần giữ.
3. Kiểm thử trên hosted repository mới trong lab.
4. Thay `distributionManagement`/credentials và luồng CI theo đích mới; cập nhật group đọc khi cần.
5. Di chuyển hoặc publish lại artifact theo cơ chế được hỗ trợ; không copy/sửa file trong blob store trực tiếp.
6. Giám sát lỗi publish/resolve và giữ phương án rollback cấu hình phù hợp.

## 11. Bài thực hành: kiểm soát kho Maven theo vòng đời

**Bối cảnh:** Một nhóm xây thư viện `com.example.platform:pricing-client`. Nhánh phát triển tạo SNAPSHOT hằng ngày; pipeline release xuất bản các bản `1.7.0`, `1.8.0` để nhiều dịch vụ sử dụng. Nexus cũng proxy Maven Central cho CI.

**Yêu cầu:**

1. Thiết kế ba endpoint: Maven release hosted, snapshot hosted và group để download. Ghi rõ format/type.
2. Chọn version, layout, content validation và deployment policy cho hai hosted repository; giải thích chính sách giữ lại.
3. Cấu hình `distributionManagement` trong POM và `servers` trong Maven settings sao cho CI publish được đúng loại.
4. Publish `pricing-client:1.7.0` và `pricing-client:1.8.0-SNAPSHOT` trong lab; kiểm tra đường dẫn/POM/metadata sau upload.
5. Thực hiện hai thử nghiệm âm tính trong **repository lab**: đưa SNAPSHOT vào release repository và một đường dẫn không chuẩn vào strict repository. Ghi HTTP response và log.
6. Từ runner sạch, resolve `pricing-client:1.7.0` qua Maven group, ghi checksum và build ID.
7. Giải thích vì sao không nên xử lý một lỗi content type bằng cách tắt mọi policy cùng lúc.

### Bảng điền cấu hình đề xuất

| Thuộc tính | Hosted release | Hosted snapshot | Group đọc |
| --- | --- | --- | --- |
| Format | ? | ? | ? |
| Type | ? | ? | ? |
| Version policy | ? | ? | Theo recipe/config; không dùng làm đích publish |
| Layout policy | ? | ? | Theo recipe/config; nguồn thành viên phải phù hợp |
| Strict content validation | ? | ? | Xác minh theo chức năng/phiên bản |
| Deployment/write policy | ? | ? | Thông thường không publish vào group |
| CI URL | ? | ? | Resolve/download |

**Đáp án định hướng:** Release: `maven2 + hosted + RELEASE + STRICT`, kiểm tra kiểu nội dung khi hỗ trợ và dùng policy không ghi đè. Snapshot: `maven2 + hosted + SNAPSHOT + STRICT`, cho phép cơ chế publish snapshot theo quy trình phát triển. Group: `maven2 + group`, đọc từ hai hosted và Maven proxy được cấu hình. Xác thực/URL/blob store/retention phụ thuộc môi trường.

### Câu hỏi tự đánh giá

1. `RELEASE` có tự ngăn ghi đè bản `1.7.0` không? Cần thêm policy nào?
2. `1.8.0-SNAPSHOT` được deploy đúng vào repository nào? Vì sao tên file có thể chứa timestamp?
3. Khác biệt giữa một đường dẫn sai Maven layout và một file có MIME type không phù hợp là gì?
4. Vì sao permissive layout không tự sửa metadata hay làm Maven resolve được mọi file đặt tùy ý?
5. Nếu `mvn deploy` trả `401`, bạn nên kiểm tra version policy hay credentials trước?
6. Tại sao strict content type validation không thể thay thế kiểm tra chữ ký và quét lỗ hổng?
7. Vì sao đổi version policy của kho đang chạy không tự di chuyển artifact cũ sang repository mới?
8. Vì sao CI nên publish vào hosted nhưng tải dependency qua group?

## 12. Ghi nhớ

- **Version policy** (`RELEASE`, `SNAPSHOT`, `MIXED`) xác định nhóm version Maven mà repository chấp nhận; nên tách release và snapshot khi cần quyền, retention và bất biến khác nhau.
- **Layout policy** (`STRICT`, `PERMISSIVE`) liên quan mức tuân thủ bố cục đường dẫn Maven 2; STRICT phù hợp phần lớn repository mới.
- **Strict Content Type Validation** kiểm tra tính phù hợp của kiểu nội dung upload theo khả năng sản phẩm, không thay quét bảo mật, xác minh chữ ký hay kiểm tra toàn bộ ngữ nghĩa POM/JAR.
- **Deployment/write policy** và phân quyền quyết định khả năng ghi đè/phát hành; RELEASE tự nó không bảo đảm immutable artifact.
- **CI publish vào Maven hosted phù hợp và client resolve qua Maven group**; cần kiểm tra POM version, `distributionManagement`, `settings.xml`, URL, quyền và metadata khi có lỗi.
- Các policy cần đi cùng cleanup, dung lượng, giám sát, backup và kiểm thử publish/download để bảo đảm chuỗi build/phát hành đáng tin cậy.
