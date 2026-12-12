# Tọa độ group, artifact, version và classifier của stub

## 1. Tại sao cần định danh chính xác stub?

Trong hệ thống microservice Java/Spring, một consumer có thể gọi nhiều provider khác nhau. Ví dụ `order-service` cần gọi API của `inventory-service` để biết sản phẩm còn hàng hay không. Để test client mà không cần khởi chạy toàn bộ hệ thống, consumer dùng **Spring Cloud Contract Stub Runner** tải và chạy stub mô phỏng provider.

Vấn đề đầu tiên là: **Stub Runner phải biết lấy artifact nào, ở phiên bản nào, từ kho nào**.

Provider có thể phát hành nhiều bản:

~~~text
inventory-service 1.7.0   -> stubs cho API trước khi thêm reservation
inventory-service 1.8.0   -> stubs cho API có reservation
inventory-service 1.9.0   -> stubs cho API bổ sung warehouse location
~~~

Nếu consumer test tải nhầm stubs của `1.7.0` trong khi production dependency tương thích với `1.8.0`, kết quả test sẽ thiếu giá trị. Nếu stub artifact đúng version nhưng classifier sai, Maven repository có thể trả về application JAR thay vì JAR chứa WireMock mappings.

Vì thế, tọa độ thường được mô tả bằng bốn phần:

`group:artifact:version:classifier`

Trong một số cấu hình Stub Runner, thêm **port** làm phần thứ năm:

`group:artifact:version:classifier:port`

Port không phải thành phần của tọa độ artifact trong Maven repository. Nó chỉ hướng dẫn cách **chạy stub HTTP server** sau khi artifact đã được phân giải.

Bài này thuộc chương **Stub Runner** của module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. Phạm vi module là thực hành tự động hóa contract testing Java/Spring với Pact, Pact Broker và Spring Cloud Contract, bao gồm provider verification, sinh stub, quản lý phiên bản và tích hợp CI/CD. Trọng tâm riêng là nhận diện chính xác **group, artifact, version, classifier** để lấy đúng stub cho consumer.

## 2. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích ý nghĩa của group, artifact, version và classifier.
2. Đọc tọa độ Maven và nhận biết tệp JAR stub mà nó trỏ đến.
3. Phân biệt classifier với packaging/type và cổng Stub Runner.
4. Viết cấu hình `stubrunner.ids` và `@AutoConfigureStubRunner` cho consumer Spring Boot.
5. Phân biệt lấy stub từ local Maven repository và remote artifact repository.
6. Chọn cách cố định version để CI có thể tái lập.
7. Chẩn đoán lỗi artifact không tìm thấy, sai classifier, sai version hoặc port conflict.
8. Phân biệt SCC stub artifacts với Pact files và Pact Broker.

## 3. Bốn thành phần của tọa độ stub

Ví dụ:

`com.example.platform:inventory-service:1.8.0:stubs`

| Thành phần | Giá trị ví dụ | Chức năng |
|---|---|---|
| **group** | `com.example.platform` | Namespace của nhà xuất bản artifact; thường giống Maven groupId |
| **artifact** | `inventory-service` | Tên module/artifact chứa stubs; thường giống Maven artifactId |
| **version** | `1.8.0` | Phiên bản được phát hành của artifact |
| **classifier** | `stubs` | Phân biệt stub JAR với application JAR hoặc các biến thể artifact khác |

Đây không phải bốn giá trị tùy ý đặt theo tên folder. Chúng phải **khớp metadata của artifact đã được publish hoặc install** vào repository mà Stub Runner dùng.

Trong Maven, các trường tương ứng thường là:

~~~xml
<groupId>com.example.platform</groupId>
<artifactId>inventory-service</artifactId>
<version>1.8.0</version>
<packaging>jar</packaging>
~~~

Classifier thường không được đặt làm field trong tọa độ chính của project. Nó được gắn khi build tạo **artifact phụ** (attached artifact), chẳng hạn stub JAR.

## 4. Minh họa từ tọa độ đến file vật lý

Với tọa độ:

`com.example.platform:inventory-service:1.8.0:stubs`

JAR stub được phát hành theo convention Maven thường có tên:

`inventory-service-1.8.0-stubs.jar`

Trong local Maven repository, đường dẫn thường tương ứng:

~~~text
~/.m2/repository/
└── com/example/platform/
    └── inventory-service/
        └── 1.8.0/
            ├── inventory-service-1.8.0.pom
            ├── inventory-service-1.8.0.jar
            └── inventory-service-1.8.0-stubs.jar
~~~

Đây là ví dụ cấu trúc repository chuẩn, không phải danh sách file bắt buộc có trong mọi project. Nếu ứng dụng đóng gói kiểu khác, artifact chính có thể không phải một JAR thông thường; tuy nhiên stub classifier artifact vẫn cần tồn tại ở repository theo workflow đang dùng.

### Cách đọc đường dẫn

1. `com.example.platform` ánh xạ thành các phân đoạn `com/example/platform`.
2. `inventory-service` là artifact directory.
3. `1.8.0` là version directory.
4. `inventory-service-1.8.0-stubs.jar` là binary có classifier `stubs`.

Nếu truyền classifier `tests`, công cụ sẽ tìm biến thể tương ứng với `tests`, **không** tự đổi thành `stubs` vì thư mục có các mappings.

## 5. Group: namespace sở hữu artifact

Group thường là namespace Maven/Gradle để phân biệt các tổ chức hoặc các dòng sản phẩm.

Ví dụ:

~~~text
com.example.platform
com.example.billing
com.partner.integrations
~~~

Hai provider có artifact name giống nhau vẫn có thể phân biệt nhờ group:

~~~text
com.example.platform:inventory-service:1.8.0:stubs
com.partner.integrations:inventory-service:1.8.0:stubs
~~~

**Cùng artifact name không có nghĩa cùng provider.** Stub Runner và Maven cần group để xác định đúng artifact.

### Những lỗi về group

- Dùng Java package name của controller thay vì Maven `groupId` thật.
- Copy group từ một module cha nhưng module publish có group khác.
- Dùng group của consumer thay cho provider.
- Đổi group khi tách repository mà không cập nhật consumer configuration.
- Truy cập repository không có quyền xem namespace đó.

Một cách quản lý tốt là công bố group/artifact trong tài liệu tích hợp của provider cùng artifact repository được dùng.

## 6. Artifact: định danh module xuất bản stub

Artifact thường ánh xạ tới Maven `artifactId` hoặc Gradle project publication name.

Ví dụ provider repository có nhiều module:

~~~text
inventory-platform/
├── inventory-api/
├── inventory-application/
└── inventory-contracts/
~~~

Module sinh và publish stubs có thể tên `inventory-application`, `inventory-api` hoặc `inventory-contracts` tùy kiến trúc. Consumer không được tự suy đoán artifact bằng tên repository hoặc HTTP host.

Nếu artifact được publish là:

`com.example.platform:inventory-application:1.8.0:stubs`

thì tọa độ:

`com.example.platform:inventory-service:1.8.0:stubs`

có thể không tồn tại dù provider tên service là `inventory-service`.

### Phân biệt bốn tên khác nhau

| Tên | Ví dụ | Nơi sử dụng |
|---|---|---|
| Service/application name | `inventory-service` | Service discovery, logs, domain |
| Git repository name | `inventory-platform` | Source control |
| Maven artifactId | `inventory-application` | Artifact repository |
| Pacticipant name | `inventory-service` | Pact Broker |

Chúng có thể giống nhau theo convention nhưng **không có yêu cầu bắt buộc phải trùng**. Với Stub Runner, dùng artifact coordinates thật.

## 7. Version: chọn đúng bộ stubs của provider

Version xác định một snapshot/release artifact mà consumer muốn sử dụng.

Ví dụ:

| Version | Ý nghĩa ví dụ | Tác động |
|---|---|---|
| `1.8.0` | Release cụ thể | Thích hợp cho CI cần tái lập nếu artifact bất biến |
| `1.8.1` | Patch release | Cần xác minh contract behavior có giữ tương thích không |
| `1.9.0` | Bổ sung capability | Consumer có thể cần kiểm tra tính năng mới |
| `1.9.0-SNAPSHOT` | Build đang phát triển | Nội dung có thể thay đổi theo thời gian nếu repository cho phép cập nhật |
| `+` hoặc dynamic selector | Cơ chế chọn version động khi Stub Runner/version resolver hỗ trợ | Có thể lấy version khác giữa các lần chạy |

Không suy ra semantic versioning bảo đảm compatibility. Ngay cả patch release cũng có thể thay đổi response hoặc trạng thái lỗi. Chứng cứ nằm ở provider verification và consumer contract tests.

### Version artifact không nhất thiết là API version

~~~text
HTTP path:       /v1/inventory/SKU-42
Artifact version: 1.8.0
Git commit:      9f3420a8...
~~~

Ba giá trị có ý nghĩa khác nhau. Provider có thể phát hành version `1.9.0` vẫn cung cấp endpoint `/v1/inventory`. Không lấy `v1` từ URL làm tọa độ artifact version.

## 8. Classifier: vì sao phổ biến là `stubs`?

Maven cho phép xuất bản nhiều artifacts cùng group, artifact và version bằng các **classifiers** khác nhau.

Ví dụ cùng một provider build:

~~~text
inventory-service-1.8.0.jar
inventory-service-1.8.0-sources.jar
inventory-service-1.8.0-javadoc.jar
inventory-service-1.8.0-stubs.jar
~~~

| File | Classifier | Mục đích |
|---|---|---|
| `inventory-service-1.8.0.jar` | Không có classifier | Application/library artifact chính |
| `inventory-service-1.8.0-sources.jar` | `sources` | Source code đính kèm |
| `inventory-service-1.8.0-javadoc.jar` | `javadoc` | Tài liệu API |
| `inventory-service-1.8.0-stubs.jar` | `stubs` | Stubs/mappings cho consumer tests |

Spring Cloud Contract thường sử dụng classifier **`stubs`** cho artifact được build từ contracts. Một số dự án có thể cấu hình convention khác; khi đó consumer phải dùng đúng classifier đã publish.

**Classifier không phải version.** Thay `stubs` bằng `1.8.0` không có nghĩa yêu cầu stub của phiên bản đó; parser sẽ hiểu nhầm vị trí hoặc tìm sai artifact.

## 9. Classifier khác packaging/type như thế nào?

Đây là một nhầm lẫn phổ biến khi đọc Maven metadata.

- **Packaging/type** mô tả loại artifact hoặc loại đầu ra, ví dụ `jar`.
- **Classifier** đặt nhãn biến thể cụ thể cùng group/artifact/version, ví dụ `stubs`.
- **Version** định danh build/release.

Ví dụ về ý nghĩa:

~~~text
groupId    = com.example.platform
artifactId = inventory-service
version    = 1.8.0
type       = jar
classifier = stubs
~~~

Kết quả thường là file `inventory-service-1.8.0-stubs.jar`. Trong Maven dependency declaration, classifier và type là hai thông tin riêng.

~~~xml
<dependency>
    <groupId>com.example.platform</groupId>
    <artifactId>inventory-service</artifactId>
    <version>1.8.0</version>
    <type>jar</type>
    <classifier>stubs</classifier>
    <scope>test</scope>
</dependency>
~~~

Đây là ví dụ Maven dependency tọa độ đầy đủ cho stub JAR. **Không phải mọi project cần khai báo dependency này trực tiếp**: Stub Runner có thể tự phân giải artifact dựa trên `ids` và repository configuration. Ví dụ nhằm phân biệt những khái niệm, không áp đặt một kiểu tích hợp duy nhất.

## 10. Cú pháp `ids` của Spring Cloud Contract Stub Runner

Khi dùng Stub Runner, một mẫu thường gặp là:

`group:artifact:version:classifier:port`

Ví dụ:

`com.example.platform:inventory-service:1.8.0:stubs:8085`

Giải mã:

| Vị trí | Giá trị | Ý nghĩa |
|---|---|---|
| 1 | `com.example.platform` | Group |
| 2 | `inventory-service` | Artifact |
| 3 | `1.8.0` | Version |
| 4 | `stubs` | Classifier |
| 5 | `8085` | Cổng HTTP WireMock stub server |

**Điểm cần nhớ:** bốn vị trí đầu dùng để chọn artifact; vị trí thứ năm dùng để chạy stub. Cổng **không nằm trong Maven GAVC**, không làm thay đổi tên file JAR và không cần publish một artifact mới cho mỗi port.

Một số phiên bản Stub Runner cho phép bỏ port hoặc chỉ định giá trị để dùng port động. Quy tắc cụ thể và các giá trị đặc biệt phụ thuộc version/configuration. Khi dạy hoặc thiết lập lần đầu, nên dùng ví dụ **năm thành phần rõ ràng** và kiểm tra format mà phiên bản đang chạy hỗ trợ.

## 11. Ví dụ nhiều `ids` trong một consumer

Giả sử `order-service` cần mô phỏng hai providers:

~~~text
Inventory:
  com.example.platform:inventory-service:1.8.0:stubs:8085

Payments:
  com.example.billing:payment-service:3.2.1:stubs:8086
~~~

Hai stub servers chạy trên hai cổng khác nhau, nhưng tọa độ Maven khác nhau ngay cả khi thay đổi port.

Đừng viết:

~~~text
com.example.platform:inventory-service:8085:stubs:1.8.0
~~~

vì thứ tự đó đặt `8085` ở vị trí version và `1.8.0` ở vị trí port. Hãy luôn đọc từ trái sang phải theo schema cố định.

### Cùng provider, nhiều consumer test suites

Cả `order-service` và `checkout-service` có thể cùng tải:

`com.example.platform:inventory-service:1.8.0:stubs`

nhưng chạy trên các port khác nhau trong từng tiến trình test. Port là ràng buộc của test runtime, không phải phần danh tính artifact.

## 12. Cấu hình bằng `@AutoConfigureStubRunner`

Trong một Spring Boot consumer integration test, có thể dùng annotation:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = {
        "com.example.platform:inventory-service:1.8.0:stubs:8085"
    },
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class OrderInventoryClientContractTest {

    @Test
    void readsInventoryFromProviderStub() {
        // Gọi HTTP client thật của order-service tới stub port 8085.
        // Khẳng định response đã được client deserialize đúng.
    }
}
~~~

Trong ví dụ:

1. Spring test context của consumer được khởi động.
2. Stub Runner nhận `ids` và tìm đúng stub artifact.
3. `LOCAL` hướng tới local artifact repository theo workflow được hỗ trợ.
4. Stub server phục vụ mappings từ JAR trên cổng `8085`.
5. Consumer HTTP client gửi request đến stub URL và kiểm tra kết quả.

Đây là **khung minh họa**, chưa phải test hoàn chỉnh. Dự án phải khai báo dependency đúng phiên bản Spring Cloud Contract Stub Runner, import annotation/enum phù hợp, cấu hình client base URL và bảo đảm artifact tồn tại trong local repository.

### Không dùng Stub Runner để xác minh implementation provider

Stub Runner khởi chạy **stub** cho consumer test. Provider implementation thật phải được kiểm tra bằng generated provider tests hoặc quy trình verification tương ứng trước khi stub artifact được publish.

## 13. Cấu hình bằng Spring properties

Thay vì hard-code `ids` trong test annotation, nhiều workflow dùng application properties/YAML cho test profile:

~~~yaml
stubrunner:
  ids:
    - com.example.platform:inventory-service:1.8.0:stubs:8085
    - com.example.billing:payment-service:3.2.1:stubs:8086
  stubs-mode: LOCAL
~~~

Đây là cách cấu hình điển hình, cần xác nhận tên property và enum/case theo phiên bản Spring Cloud Contract đang dùng. Test profile phải là cấu hình dành cho CI/test; không đưa stubs-mode hoặc địa chỉ test vào cấu hình production nếu ứng dụng không có nhu cầu đó.

Để đổi version mà không sửa source test, CI có thể cung cấp property/environment value theo quy trình của dự án. Tuy nhiên, phải lưu lại **version resolved cuối cùng** vào report để biết consumer test đã kiểm với artifact nào.

### Ưu tiên một nguồn cấu hình

Không vừa đặt `ids` cố định trên annotation, vừa truyền một tập `stubrunner.ids` hoàn toàn khác qua test properties nếu chưa nắm quy tắc precedence. Nếu cả hai cùng có hiệu lực, test có thể không dùng artifact dự kiến.

## 14. Khi không muốn cố định port

Cổng cố định giúp ví dụ dễ hiểu, nhưng khi nhiều test suites chạy song song, `8085` có thể bị chiếm.

Một số phiên bản Stub Runner hỗ trợ cấp port động, thường bằng cách bỏ port hoặc sử dụng một giá trị port đặc biệt theo convention của version. Với cách này, consumer test cần **lấy URL thực tế từ Stub Runner**, không hard-code `localhost:8085`.

Một ví dụ ý niệm với `StubFinder`:

~~~java
@Autowired
StubFinder stubFinder;

@Test
void resolvesInventoryStubUrl() {
    URL inventoryUrl = stubFinder.findStubUrl(
        "com.example.platform", "inventory-service"
    );
    assertThat(inventoryUrl).isNotNull();
}
~~~

API/kiểu trả về và imports cần kiểm tra theo phiên bản Stub Runner thực tế. `StubFinder` giúp client test định vị stub đã chạy; nó không thay thế thông tin group/artifact/version/classifier cần thiết để tải artifact.

### Khác biệt quan trọng

~~~text
Artifact identity:
  com.example.platform:inventory-service:1.8.0:stubs

Runtime address:
  http://localhost:8085
  hoặc http://localhost:<port do runner cấp>
~~~

Không cho client production tự ý gọi địa chỉ stub. Chỉ override base URL trong test context, và nếu nhiều consumer tests chạy song song, bảo đảm mỗi test không bị định tuyến nhầm sang stub của suite khác.

## 15. `LOCAL`: lấy stub từ Maven repository trên máy test

Trong chế độ LOCAL, Stub Runner thường phân giải artifact từ local Maven repository hoặc nguồn local tương ứng theo cấu hình. Ví dụ:

~~~text
Local repository:
  ~/.m2/repository/com/example/platform/
    inventory-service/1.8.0/
      inventory-service-1.8.0-stubs.jar

Consumer test:
  ids = com.example.platform:inventory-service:1.8.0:stubs:8085
  stubsMode = LOCAL
~~~

Workflow phát triển cục bộ:

1. Provider đã tạo source contracts và sinh generated provider tests.
2. Provider tests pass trên implementation thật.
3. Provider build tạo stub JAR có classifier `stubs`.
4. Artifact được install vào local repository bằng build workflow phù hợp.
5. Consumer test dùng tọa độ GAVC để tải stub từ local repository.

Ví dụ lệnh mà provider build **có thể** dùng:

~~~bash
./mvnw clean install
~~~

Lệnh trên chỉ là minh họa quy trình build, **không được thực thi trong bài này**. Cần xác nhận Spring Cloud Contract Maven plugin được cấu hình đúng và lifecycle thực sự tạo/install stub JAR. Không phải mọi lệnh `install` trên mọi project đều sinh ra classifier artifact nếu plugin chưa được bật.

### Điểm dễ sai

Local repository trên **máy developer** không phải local repository bên trong **container CI**. Test pass trên laptop vì có một JAR cũ trong `~/.m2` không đảm bảo CI có artifact đó. Để test tái lập, dùng remote artifact repository hoặc chuẩn bị local artifacts có kiểm soát.

## 16. `REMOTE`: lấy stub từ artifact repository

Trong chế độ REMOTE, Stub Runner có thể lấy stub artifact từ Maven-compatible repository được cấu hình:

~~~yaml
stubrunner:
  ids:
    - com.example.platform:inventory-service:1.8.0:stubs:8085
  stubs-mode: REMOTE
  repository-root: https://artifacts.example.invalid/repository/releases
~~~

URL chỉ là placeholder minh họa, không phải endpoint thật. Tên property và cách khai báo credentials phụ thuộc Spring Cloud Contract version, artifact resolver và chính sách của repository.

Workflow:

1. Provider pipeline chạy generated provider tests.
2. Nếu pass, build sinh `inventory-service-1.8.0-stubs.jar`.
3. Pipeline publish artifact vào Maven repository có quyền phù hợp.
4. Consumer CI chạy Stub Runner ở chế độ REMOTE.
5. Stub Runner dùng tọa độ GAVC để tìm và tải đúng JAR.
6. Stub server khởi động từ mappings, consumer test gọi client và assert behavior.

### Không hard-code credentials

Không commit token, username/password hoặc URL chứa secret vào `application-test.yml`. Cấu hình xác thực bằng CI secret store, Maven settings hoặc cơ chế được resolver hỗ trợ. Dùng HTTPS và quyền đọc tối thiểu cho consumer CI.

Với repository nội bộ cần authentication, lỗi 401/403 không có nghĩa artifact không tồn tại. Phải phân biệt lỗi quyền với lỗi tọa độ và lỗi network.

## 17. So sánh LOCAL, REMOTE và các cách nạp stub khác

| Cách lấy stubs | Nguồn | Khi phù hợp | Giới hạn |
|---|---|---|---|
| `LOCAL` | Local Maven/artifact repository | Dev nhanh, kiểm tra artifact vừa build | Có nguy cơ dùng artifact cũ; CI container có kho riêng |
| `REMOTE` | Maven-compatible artifact repository | CI đa repository, nhiều team | Phụ thuộc network, credentials và artifact publication |
| Classpath/file-based modes nếu version hỗ trợ | Tài nguyên có sẵn trong classpath hoặc đường dẫn được cấu hình | Test độc lập với remote repo | Cú pháp/khả năng khác từng version; có thể không dùng GAVC theo cùng cách |

Không nên suy ra chế độ từ tọa độ GAVC. **Mode nói lấy ở đâu; tọa độ nói lấy artifact nào.**

Một test dùng cùng GAVC nhưng đổi LOCAL sang REMOTE có thể lấy nội dung khác nếu repository cho phép overwrite snapshot. Vì vậy cần quản lý version và cache chặt chẽ.

## 18. Sinh stub JAR từ Spring Cloud Contract

Trong một provider Spring Boot có contracts dưới:

`src/test/resources/contracts`

build plugin thường có thể:

1. Đọc Groovy/YAML DSL.
2. Sinh provider-side tests.
3. Dùng test base class/fixture để xác minh HTTP behavior.
4. Sinh stub mappings.
5. Đóng gói stub JAR có classifier `stubs` để publish.

Ví dụ source:

~~~text
inventory-service/
├── pom.xml
├── src/main/java/...
├── src/test/java/.../ContractTestBase.java
└── src/test/resources/contracts/
    └── order-service/
        └── inventory/
            ├── get_existing_200.groovy
            └── get_missing_404.groovy
~~~

Ví dụ một stub JAR có thể chứa tài nguyên WireMock mappings và contract resources dưới convention `META-INF/...` của SCC. Đường dẫn chính xác bên trong JAR phụ thuộc plugin/version và có thể chịu ảnh hưởng cấu hình, nên không đoán chỉ bằng tên file nguồn.

**JAR có đúng tên chưa bảo đảm hợp đồng đúng.** Provider generated tests phải chạy trên implementation thật; consumer tests phải đọc được stub mapping đúng với version đã publish.

## 19. Maven stub classifier khác thông tin về test dependencies

Một nhầm lẫn:

> “Đã khai báo dependency vào inventory-service nên Stub Runner sẽ có stubs.”

Không nhất thiết. Maven artifact:

`com.example.platform:inventory-service:1.8.0`

thường là ứng dụng/library artifact không có classifier. Artifact:

`com.example.platform:inventory-service:1.8.0:stubs`

là biến thể được yêu cầu cho Stub Runner.

Ví dụ Maven consumer có thể dùng test-scoped dependency:

~~~xml
<dependency>
    <groupId>com.example.platform</groupId>
    <artifactId>inventory-service</artifactId>
    <version>1.8.0</version>
    <classifier>stubs</classifier>
    <type>jar</type>
    <scope>test</scope>
</dependency>
~~~

Nhưng nếu Stub Runner tự resolve artifact trong chế độ REMOTE, việc thêm dependency trực tiếp có thể không cần và có thể khiến build mang cả stub JAR trên classpath mà không có mục đích rõ. Chọn **một workflow phân giải** phù hợp và hiểu nguồn stubs thực sự.

## 20. Gradle notation và Stub Runner IDs không hoàn toàn giống nhau

Gradle có dependency notation của riêng nó. Ví dụ Gradle project cần tải variant có classifier `stubs`:

~~~groovy
dependencies {
    testImplementation(
        "com.example.platform:inventory-service:1.8.0:stubs"
    )
}
~~~

Đây là ví dụ cú pháp dependency notation thường thấy; cách Gradle chọn artifact/classifier, metadata và variant-aware resolution có thể khác theo plugin/publication, nên cần kiểm tra project thực tế.

**Đừng nhầm**:

~~~text
Gradle dependency notation:
  group:artifact:version:classifier

Stub Runner ids notation:
  group:artifact:version:classifier:port
~~~

Thành phần cuối `8085` trong Stub Runner ids là port, không phải kiểu JAR, Maven packaging hay Gradle variant.

## 21. Phiên bản cố định và reproducibility

Ví dụ consumer CI:

~~~text
Run 101:
  order-service commit C120
  inventory-service stub 1.8.0
  test PASS

Run 102:
  order-service commit C120
  inventory-service stub 1.8.0
  test PASS
~~~

Khi artifact `1.8.0` bất biến, hai lượt test có thể dùng cùng một stub behavior. Dĩ nhiên kết quả còn phụ thuộc test environment và code, nhưng việc cố định version giảm một nguồn biến động.

Ngược lại:

~~~text
Run 101:
  ids version = +
  resolved = 1.8.0

Run 102:
  ids version = +
  resolved = 1.9.0
~~~

Hai lượt có thể nhận stubs khác nhau dù source consumer không đổi. Dynamic version selection có thể hữu ích khi thử compatibility với provider mới, nhưng **không phù hợp nếu cần tái hiện chính xác một failure** mà không lưu resolved version.

### Quy tắc khuyến nghị

- Release gate hoặc regression suite yêu cầu tái lập: pin version cụ thể hoặc artifact digest/immutable reference nếu hệ thống hỗ trợ.
- Thử nghiệm sớm với provider changes: có thể chọn snapshot/dynamic version nhưng phải đánh dấu là không hoàn toàn tái lập.
- Khi có failure: ghi resolved group, artifact, version, classifier và repository source.

## 22. Snapshot, release và nguy cơ cache

Version `1.9.0-SNAPSHOT` có thể bị publish lại nhiều lần trong quá trình phát triển, tùy chính sách repository. Đó là điểm hữu ích khi consumer muốn chạy nhanh với provider đang thay đổi, nhưng cũng tạo rủi ro:

- Local Maven cache giữ snapshot cũ.
- CI dùng bản snapshot mới trong khi laptop dùng bản cũ.
- Cùng string version nhưng nội dung JAR đã khác.
- Một pipeline xanh trở nên khó tái hiện sau vài giờ.

Nếu dùng snapshot:

1. Ghi lại resolved artifact timestamp/build identifier nếu repository hỗ trợ.
2. Quản lý Maven update/cache policy.
3. Không dùng snapshot không bất biến để đại diện cho release đã nghiệm thu.
4. Khi chuẩn bị phát hành, chuyển sang artifact version đã được pin.

Version `1.8.0` cũng có thể bị overwrite trên repository cấu hình sai. **Tính tái lập cần cả pin version và chính sách không ghi đè artifact release.**

## 23. SemVer không thay thế contract compatibility

Giả sử:

~~~text
inventory-service 1.8.0:
  GET /v1/inventory/{sku} -> quantity: number

inventory-service 1.8.1:
  GET /v1/inventory/{sku} -> quantity: string
~~~

Dù version chỉ tăng patch, thay đổi JSON type có thể phá consumer. Một Stub Runner test chỉ biết artifact `1.8.1` được tải và mock đúng response trong contract `1.8.1`; nó không tự xác nhận các consumer cũ sẽ chịu được thay đổi.

Quy trình cần:

- Consumer test kiểm tra client thực tế.
- Provider tests xác minh implementation đáp ứng contract.
- Compatibility/deprecation policy quyết định có cho thay đổi phá vỡ không.
- CI chọn đúng version stubs trước khi quyết định release.

Tên version là metadata, **không phải bằng chứng về compatibility**.

## 24. Cần phân biệt stub version với provider deployment version

Provider build P41 có thể tạo stub artifact version `1.8.0`, trong khi production vẫn chạy P40. Nếu consumer test dùng `1.8.0:stubs`, nó đang kiểm thử client trước **behavior được mô phỏng của artifact đó**, không nhất thiết behavior của provider đang deployed.

Một bảng giúp quản lý:

| Khái niệm | Ví dụ | Câu hỏi trả lời |
|---|---|---|
| Stub artifact version | `1.8.0` | Consumer test tải bundle stubs nào? |
| Provider commit/build | `P41` | Implementation nào đã được provider tests kiểm tra? |
| Provider deployed version | `P40` | Production đang chạy build nào? |
| API version | `v1` | Endpoint/path contract version nào? |

Nếu tổ chức cần release gate dựa trên những version **đang deployed**, Stub Runner không tự cung cấp cùng một ma trận deployment như Pact Broker. Cần deployment metadata và kiểm thử/kiểm soát bổ sung.

## 25. Stub Runner phối hợp với consumer HTTP client thế nào?

Một consumer Spring Boot thường có cấu hình base URL:

~~~yaml
inventory:
  base-url: http://inventory-service.internal
~~~

Trong test profile, URL phải được thay bằng stub server URL:

~~~text
http://localhost:8085
~~~

Test thật không nên chỉ gọi Stub Runner URL trực tiếp rồi assert body bằng tay; cần gọi **HTTP client thật** của consumer để kiểm tra serialization/deserialization, headers và behavior xử lý response.

Ví dụ code minh họa:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example.platform:inventory-service:1.8.0:stubs:8085",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class InventoryClientTest {

    @Autowired
    InventoryClient inventoryClient;

    @Test
    void readsAvailableQuantityFromStub() {
        InventoryView actual = inventoryClient.getInventory("SKU-42");

        assertThat(actual.sku()).isEqualTo("SKU-42");
        assertThat(actual.quantity()).isEqualTo(5);
        assertThat(actual.available()).isTrue();
    }
}
~~~

Đây là skeleton; `InventoryClient`, `InventoryView`, imports, client URL override và test dependencies cần được bổ sung trong dự án. Nếu không cấu hình client chuyển đến stub port, test có thể gọi service thật hoặc fail connection dù Stub Runner đã chạy.

## 26. Stub Runner và nhiều provider cùng lúc

Ví dụ một checkout flow gọi inventory, pricing và payment:

~~~yaml
stubrunner:
  ids:
    - com.example.platform:inventory-service:1.8.0:stubs:8085
    - com.example.pricing:pricing-service:2.4.0:stubs:8086
    - com.example.billing:payment-service:3.2.1:stubs:8087
  stubs-mode: REMOTE
  repository-root: https://artifacts.example.invalid/repository/releases
~~~

Các điểm cần kiểm soát:

1. Tất cả provider names/artifact coordinates đúng với publications.
2. Mỗi stub server có port riêng trong cùng test process.
3. Consumer clients được cấu hình trỏ tới đúng server.
4. Nếu test chạy song song, không giữ các port cố định gây collision ở host chung.
5. Không nhầm stubs giữa providers khi artifactId giống nhau nhưng group khác.
6. Version từng provider phải được ghi nhận trong test report.

### Sơ đồ

~~~mermaid
flowchart LR
    C["checkout-service consumer test"] --> I["inventory stub :8085"]
    C --> P["pricing stub :8086"]
    C --> B["payment stub :8087"]
    R["Artifact repository"] -->|GAVC inventory| I
    R -->|GAVC pricing| P
    R -->|GAVC payment| B
~~~

Trong sơ đồ, các mũi tên từ repository biểu thị quá trình Stub Runner tải artifact trước khi khởi động server; repository **không phải HTTP service nghiệp vụ**.

## 27. GAVC đúng nhưng Stub Runner vẫn không chạy: phân loại lỗi

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Artifact not found | Group/artifact/version sai | So coordinates với artifact đã publish |
| Không tìm được `-stubs.jar` | Classifier sai hoặc provider chưa publish attached artifact | Kiểm tra stub classifier publication |
| Lấy nhầm application JAR | Bỏ classifier hoặc cấu hình resolver sai | Yêu cầu rõ classifier `stubs` |
| LOCAL chạy trên máy A nhưng fail CI | CI không có local artifact | Publish REMOTE hoặc chuẩn bị local repository |
| HTTP 401/403 khi tải | Credentials hoặc quyền đọc repository | Kiểm tra secret/scope, không đổi version mù |
| Repository timeout | DNS, proxy, TLS, network | Kiểm tra endpoint/network policy |
| Snapshot không cập nhật | Maven cache hoặc update policy | Kiểm tra resolved timestamp và cache |
| Port 8085 đã bị chiếm | Test suites khác cùng host | Chọn port khác hoặc dùng dynamic port |
| Stub server chạy nhưng client nhận connection refused | Client trỏ sai URL/port | Kiểm tra client test configuration |
| Stub trả 404 | Request không match mapping | Đọc WireMock mappings và raw request |
| Stub trả response cũ | Artifact version hoặc cache không đúng | Ghi resolved coordinates và checksum |
| Có JAR nhưng không có mappings phù hợp | Packaging/plugin/stub generation lỗi | Kiểm tra nội dung artifact theo quy trình build |
| Multiple providers bị nhầm | Group hoặc artifact convention trùng | Dùng đầy đủ GAVC, validate URLs |

Không dùng thông báo “artifact missing” để kết luận API provider đã bị xóa. Đây là lỗi phân giải test dependency hoặc publication, cần kiểm tra lớp công cụ trước.

## 28. Khi provider đổi group hoặc artifactId

Giả sử provider từng publish:

`com.example.platform:inventory-service:1.8.0:stubs`

sau khi tách module, nó publish:

`com.example.inventory:inventory-api-provider:1.9.0:stubs`

Đây là đổi artifact identity, không chỉ đổi version.

Một kế hoạch migration cần:

1. Provider công bố tọa độ mới chính xác.
2. Consumer CI cập nhật group/artifact.
3. Đảm bảo version mới đã có `stubs` classifier artifact.
4. Giữ artifact cũ theo retention policy để các nhánh cần tái dựng vẫn tải được.
5. Kiểm tra cả local/remote resolver nơi cần.
6. Chạy consumer tests trên stub artifact mới.

Không tự đổi group bằng cách thay tên package Java nếu Maven publication thực tế chưa thay.

## 29. Artifact JAR chứa những gì?

Trong workflow HTTP contract, stub JAR thường mang các mappings và response body resources mà WireMock cần. Một cấu trúc minh họa có thể là:

~~~text
inventory-service-1.8.0-stubs.jar
└── META-INF/
    └── com.example.platform/
        └── inventory-service/
            └── 1.8.0/
                ├── mappings/
                │   ├── get_inventory_existing_200.json
                │   └── get_inventory_missing_404.json
                └── contracts/
                    └── ...
~~~

Đây là ví dụ logic, không bảo đảm tên/đường dẫn chính xác trên mọi phiên bản SCC. Kiểm tra cấu trúc artifact build thực tế nếu gặp lỗi stub discovery.

Phân biệt:

- **Groovy/YAML contracts:** nguồn mô tả interaction.
- **WireMock stub mappings:** đầu ra để stub server trả response.
- **Stub JAR:** gói versioned chứa mappings/resources.
- **Stub Runner:** công cụ tải gói và khởi động HTTP stub server.

Một JAR trống hoặc sai layout sẽ không mô phỏng đúng behavior dù Maven đã giải quyết coordinates thành công.

## 30. Kiểm tra cung cấp stub trong provider CI

Provider pipeline có thể được tổ chức:

~~~mermaid
flowchart TD
    A["Checkout provider và SCC contracts"] --> B["Generate provider tests"]
    B --> C["Run provider tests trên implementation thật"]
    C --> D{"Verification pass?"}
    D -->|Không| E["Fail, không publish stub release"]
    D -->|Có| F["Generate mappings và package stubs JAR"]
    F --> G["Xác nhận GAVC, classifier và nội dung artifact"]
    G --> H["Publish versioned artifact"]
    H --> I["Consumer CI resolve cùng tọa độ"]
    I --> J["Stub Runner start + consumer client tests"]
~~~

Khi artifacts được publish, lưu:

~~~text
Group:      com.example.platform
Artifact:   inventory-service
Version:    1.8.0
Classifier: stubs
Type:       jar
Repository: corporate-releases
Commit:     provider-build-P41
~~~

Không có bước test provider thì stubs có thể mô phỏng response mà implementation hiện tại không cung cấp. Không có bước xác nhận artifact thì consumer có thể được hướng dẫn tải tọa độ không tồn tại.

## 31. Stub coordinate là hợp đồng phân phối giữa hai repository

Trong mô hình provider và consumer có CI riêng:

~~~text
Provider repository:
  contracts + implementation
  generated tests PASS
  publish com.example.platform:inventory-service:1.8.0:stubs

Consumer repository:
  Stub Runner resolves same GAVC
  client tests run against stub
  test report records selected version
~~~

Tọa độ artifact là một **giao diện phân phối**: provider team cam kết artifact tồn tại với một namespace/version rõ ràng; consumer team biết phải tải gì.

Nên duy trì:

- Định danh group/artifact ổn định.
- Policy version và retention.
- Classifier nhất quán.
- Repository location và quyền đọc.
- Release notes về thay đổi contract behavior.
- Cách phản hồi khi stub publication hoặc compatibility test thất bại.

Không phụ thuộc việc hai repository có chung tên Git branch hoặc cùng ngôn ngữ build.

## 32. Phân biệt Stub Runner với Pact Broker

Spring Cloud Contract và Pact có thể cùng tồn tại trong chiến lược contract testing, nhưng các artifact và resolver khác nhau.

| Khía cạnh | SCC Stub Runner | Pact + Pact Broker |
|---|---|---|
| Artifact đầu vào chính | Stub JAR, thường classifier `stubs` | Pact JSON do consumer SDK tạo |
| Định danh phổ biến | Maven GAVC | Consumer/provider pacticipant và versions |
| Nơi lưu | Maven-compatible artifact repository hoặc nguồn cấu hình khác | Pact Broker |
| Cách test consumer | Stub Runner/WireMock phục vụ HTTP stubs | Pact consumer test chạy mock server theo DSL |
| Cách test provider | Generated provider tests từ SCC DSL | Pact provider verification trên implementation |
| Release evidence | Provider test results + artifact/deployment workflow riêng | Broker verification matrix, deployment records và can-i-deploy |

Đừng truyền chuỗi:

`com.example.platform:inventory-service:1.8.0:stubs`

vào Pact Broker như một consumer Pact version rồi mong Broker tìm được Maven artifact. Cũng không nên cho Stub Runner nhận URL Pact Broker rồi mong nó phân giải Pact JSON thành classifier JAR một cách tự động.

Nếu project dùng cả hai, phải chỉ định boundary nào dùng SCC stub workflow và boundary nào dùng Pact.

## 33. Consumer-specific stub mappings và GAVC

Một provider có thể có contracts dành cho nhiều consumers:

~~~text
contracts/
├── order-service/
│   └── inventory/get_existing_200.groovy
├── checkout-service/
│   └── inventory/get_reserved_200.groovy
└── warehouse-ui/
    └── inventory/get_summary_200.groovy
~~~

Thông thường stub JAR vẫn được version theo provider artifact GAVC. Một số workflow SCC cho phép điều khiển việc nạp/lọc stubs theo consumer convention, nhưng cách chọn tùy phiên bản plugin/Stub Runner.

Điểm phân biệt:

- Tọa độ `com.example.platform:inventory-service:1.8.0:stubs` xác định **gói stubs**.
- Đường dẫn hoặc metadata bên trong JAR có thể tổ chức các interactions theo consumer.
- `ids` không tự động giải thích mọi tên folder bên trong JAR thành một artifact version khác.

Nếu consumer thấy các mappings không mong muốn hoặc thiếu mapping, kiểm tra cả artifact identity lẫn chính sách lọc stubs. Không sửa group để chữa lỗi folder selection.

## 34. Cổng Stub Runner và chạy song song trong CI

Định danh artifact không ràng buộc một port:

~~~text
Job A:
  com.example.platform:inventory-service:1.8.0:stubs:8085

Job B:
  com.example.platform:inventory-service:1.8.0:stubs:8095
~~~

Hai job có thể dùng cùng artifact nhưng chạy port khác nhau. Nếu chúng chạy trong container cô lập, có thể dùng trùng số port mà không xung đột ở network namespace riêng; nếu cùng host, collision có thể xảy ra.

Các chiến lược:

1. Đặt port cố định riêng cho từng provider trong một suite.
2. Dùng dynamic port nếu Stub Runner version hỗ trợ và đọc URL thực tế bằng API.
3. Chạy suites trong containers/namespaces cô lập.
4. Không hard-code URL test trong production configuration.
5. Với parallel tests, tránh share mutable stub state giữa các suites nếu test cần tình huống độc lập.

Lỗi “address already in use” nói về runtime port, không liên quan classifier hoặc Maven artifact publication.

## 35. Repository credentials và supply-chain hygiene

Stub artifact là một dependency của test pipeline. Do đó cần quan tâm nguồn gốc và tính toàn vẹn:

- Chỉ tải từ repository được tổ chức phê duyệt.
- Dùng HTTPS và xác thực phù hợp.
- Không ghi token vào logs/YAML được commit.
- Pin version hoặc artifact immutable khi cần tái lập.
- Giữ checksum/signature hoặc provenance metadata nếu repository hỗ trợ.
- Không cho phép version release bị overwrite tùy ý.
- Phân biệt snapshot và release repositories.
- Chỉ cấp quyền publish cho provider CI được phép.

Một bản stubs JAR bị thay thế có thể khiến consumer tests xanh giả hoặc cung cấp response không còn khớp provider. Quản lý GAVC tốt cũng là kiểm soát chất lượng của CI.

## 36. Ví dụ end-to-end từ provider sang consumer

Giả sử provider `inventory-service` chuẩn bị contract:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Returns inventory for an existing SKU"

    request {
        method GET()
        url "/v1/inventory/SKU-42"
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-42",
            available: true,
            quantity: 5
        )
    }
}
~~~

Tệp có thể đặt tại:

`src/test/resources/contracts/order-service/inventory/get_existing_200.groovy`

Provider build (theo SCC plugin/version đã cấu hình) sinh provider tests và stubs. Sau khi verification pass, nó publish:

~~~text
group      com.example.platform
artifact   inventory-service
version    1.8.0
classifier stubs

filename   inventory-service-1.8.0-stubs.jar
~~~

Consumer `order-service` cấu hình:

~~~yaml
stubrunner:
  ids:
    - com.example.platform:inventory-service:1.8.0:stubs:8085
  stubs-mode: REMOTE
  repository-root: https://artifacts.example.invalid/repository/releases
~~~

Consumer test thực thi:

~~~text
GET http://localhost:8085/v1/inventory/SKU-42

Expected:
  status = 200
  body.sku = SKU-42
  body.quantity = 5
  body.available = true
~~~

Điều consumer nên assert là dữ liệu đã được **client code của chính consumer** đọc và xử lý đúng. Test gọi thẳng WireMock bằng một HTTP client khác chỉ chứng minh stub server phản hồi, chưa kiểm tra logic consumer.

## 37. Bài tập 1: đọc tọa độ và dự đoán tên file

Cho ba định danh:

~~~text
A. com.example.platform:inventory-service:1.8.0:stubs
B. com.example.billing:payment-service:3.2.1:stubs:8086
C. com.partner.shipping:shipping-api:0.4.0-SNAPSHOT:stubs:8090
~~~

Yêu cầu:

1. Phân tích group, artifact, version và classifier của A.
2. Dự đoán tên JAR stub Maven convention của A.
3. Giải thích thành phần `8086` của B có được publish vào Maven repository không.
4. Chỉ ra artifactId của C là gì, nó có bắt buộc trùng service discovery name không.
5. Phân tích rủi ro khi C dùng snapshot trong CI regression.
6. Nếu B đổi port 8086 thành 8096, có cần provider build lại JAR không? Vì sao?

### Gợi ý đáp án

~~~text
A:
  group      = com.example.platform
  artifact   = inventory-service
  version    = 1.8.0
  classifier = stubs
  file       = inventory-service-1.8.0-stubs.jar

B:
  port = 8086, chỉ ảnh hưởng stub runtime

C:
  artifactId = shipping-api
  version = 0.4.0-SNAPSHOT, cần quản lý cache/timestamp
~~~

## 38. Bài tập 2: chẩn đoán lỗi stub resolution

**Bối cảnh:** Provider CI báo đã publish `inventory-service-1.8.0-stubs.jar` vào Maven repository. Consumer cấu hình:

~~~yaml
stubrunner:
  ids:
    - com.example.platform:inventory-service:1.8.0:tests:8085
  stubs-mode: REMOTE
  repository-root: https://artifacts.example.invalid/repository/releases
~~~

Consumer test thất bại vì không tìm được artifact.

Hãy trả lời:

1. Phần nào trong tọa độ có dấu hiệu sai?
2. Vì sao `tests` và `stubs` không tương đương?
3. Viết lại `ids` theo classifier đúng.
4. Nếu sửa classifier rồi vẫn 404, cần kiểm tra group/artifact/version và repository URL như thế nào?
5. Nếu nhận 403 thay vì 404, nên kiểm tra gì trước?
6. Nếu artifact được tải nhưng stub trả 404 cho request, đó còn là lỗi phân giải GAVC hay lỗi khác?

Gợi ý: tên file `-stubs.jar` chỉ ra classifier đang được publish. Nếu chưa có bằng chứng khác, `tests` không thể được tự động hiểu thành `stubs`.

## 39. Bài tập 3: thiết kế consumer CI tái lập

**Bối cảnh:** `checkout-service` phụ thuộc hai providers:

~~~text
inventory-service 1.8.0
payment-service 3.2.1
~~~

Provider artifacts:

~~~text
com.example.platform:inventory-service:1.8.0:stubs
com.example.billing:payment-service:3.2.1:stubs
~~~

Yêu cầu:

1. Viết `stubrunner.ids` với hai cổng riêng.
2. Chọn LOCAL hay REMOTE cho CI hoàn toàn mới không có Maven cache.
3. Xác định cách cấp repository credentials mà không đưa token vào Git.
4. Giải thích cách ghi resolved stub versions vào test report.
5. Nêu cách xử lý nếu inventory artifact đã có nhưng payment artifact chưa publish.
6. Đề xuất chiến lược tránh port collision khi chạy song song.
7. Nếu muốn thử version `1.9.0-SNAPSHOT` của inventory, làm sao tách job khám phá khỏi release regression job?
8. Giải thích vì sao Stub Runner test pass không đủ chứng minh provider hiện đang deployed tương thích.

### Cấu hình tham khảo

~~~yaml
stubrunner:
  ids:
    - com.example.platform:inventory-service:1.8.0:stubs:8085
    - com.example.billing:payment-service:3.2.1:stubs:8086
  stubs-mode: REMOTE
  repository-root: https://artifacts.example.invalid/repository/releases
~~~

Đây chỉ là ví dụ cấu hình. Việc resolve thật cần repository truy cập được, credentials phù hợp, artifacts tồn tại và plugin/Stub Runner version hỗ trợ các properties đã chọn.

## 40. Checklist áp dụng

- [ ] Đã xác nhận đúng group của provider artifact publisher.
- [ ] ArtifactId là module publish stub, không chỉ tên repository/service.
- [ ] Version được chọn có chủ đích và phù hợp với test mục tiêu.
- [ ] Classifier là `stubs` hoặc classifier đã thực sự được publish.
- [ ] Không nhầm classifier với packaging/type JAR.
- [ ] Không đưa port vào Maven artifact coordinates.
- [ ] Dùng đúng thứ tự `group:artifact:version:classifier:port` cho Stub Runner ids.
- [ ] Đã phân biệt mode LOCAL và REMOTE.
- [ ] Remote repository URL và quyền đọc được cấu hình bằng secrets an toàn.
- [ ] Artifact `-stubs.jar` tồn tại và chứa mappings/resources hợp lệ.
- [ ] Provider generated tests pass trước khi publish stubs release.
- [ ] Consumer client được trỏ tới đúng stub URL/port.
- [ ] Có chiến lược port riêng hoặc dynamic port cho parallel tests.
- [ ] Consumer test dùng HTTP client thật của consumer.
- [ ] Test report ghi resolved GAVC, repository và provider build nếu có.
- [ ] SNAPSHOT/dynamic versions được quản lý cache và tách khỏi regression gate.
- [ ] Release artifacts không bị overwrite tùy tiện.
- [ ] Stub coordinates không bị nhầm với Pact Broker pacticipant/version.
- [ ] Khi đổi group/artifact, đã có migration và retention cho consumers cũ.
- [ ] Không xem “Stub Runner khởi động được” là bằng chứng provider đang chạy production đã tương thích.

## 41. Tổng kết

**Tọa độ group, artifact, version và classifier của stub** là chìa khóa để Spring Cloud Contract Stub Runner tìm đúng gói stubs đã được provider build và publish. Group xác định namespace, artifact xác định module xuất bản, version chọn bản phát hành, còn classifier — thường là `stubs` — phân biệt JAR chứa stub mappings với application JAR.

Trong cấu hình Stub Runner, dạng `group:artifact:version:classifier:port` thêm cổng HTTP như một tham số **runtime**, không phải thành phần của Maven artifact. Mode LOCAL/REMOTE quyết định nguồn phân giải; version pinning, repository credentials và chính sách không ghi đè artifacts giúp consumer CI có thể tái lập.

Tọa độ đúng chỉ là bước đầu: provider phải verify implementation bằng generated tests, publish stub JAR có nội dung hợp lệ, còn consumer cần chạy client thật trên stub server đã khởi động. Khi lưu đầy đủ GAVC, resolved version và bằng chứng test trong CI/CD, các nhóm Java/Spring có thể phát triển độc lập mà vẫn biết chính xác mỗi bài kiểm tra đang sử dụng hợp đồng và phiên bản stub nào.
