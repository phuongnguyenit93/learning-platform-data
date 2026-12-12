# Không tải được stub artifact hoặc dùng nhầm classifier

Spring Cloud Contract Stub Runner tìm một **stub artifact** đã được đóng gói, đọc HTTP mappings bên trong và khởi chạy stub server cho consumer test. Khi artifact không tải được, lỗi thường nằm ở tọa độ, repository, version hoặc quyền truy cập. Khi tải được JAR nhưng không có mappings, producer có thể đã publish nhầm application JAR. Một trường hợp khác là consumer yêu cầu sai **classifier**, khiến resolver tìm một artifact variant không tồn tại.

Với convention phổ biến của Spring Cloud Contract, stub JAR dùng classifier `stubs`, trong khi application JAR thường không có classifier. Hai artifact có thể cùng group, artifact và version nhưng nội dung khác nhau:

```text
orders-api-1.4.2.jar
orders-api-1.4.2-stubs.jar
```

Nếu consumer yêu cầu classifier `stubs` nhưng producer chỉ publish application JAR, dependency ứng dụng thông thường vẫn có thể resolve thành công trong khi Stub Runner không tìm được stub. Ngược lại, nếu consumer bỏ classifier hoặc cấu hình sai classifier, resolver có thể tải nhầm artifact hoặc không tìm thấy mappings.

Bài thuộc chương **Chẩn đoán sự cố** của module thực hành contract testing Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Bài tập trung vào cách đọc tọa độ Maven, hiểu classifier trong Gradle/Maven publication, tạo và publish stub JAR, cấu hình Stub Runner LOCAL/REMOTE/CLASSPATH, phân tích lỗi resolution và xác nhận artifact thực sự chứa mappings. Tên task, property và API có thể thay đổi theo Spring Cloud Contract version; hãy đối chiếu với plugin và dependency đang được dự án ghim.

## 1. Phân biệt application artifact và stub artifact

Producer `orders-api` thường tạo ít nhất hai loại artifact:

| Artifact | Ví dụ tên file | Nội dung | Consumer dùng khi nào? |
|---|---|---|---|
| Application JAR | `orders-api-1.4.2.jar` | Bytecode/runtime application và resources | Deploy hoặc chạy provider |
| Stub JAR | `orders-api-1.4.2-stubs.jar` | WireMock-compatible mappings sinh từ contract | Stub Runner khởi chạy HTTP stub |
| Sources/Javadoc | `orders-api-1.4.2-sources.jar` | Source hoặc documentation | IDE/developer tooling |
| Test artifact | Tùy build | Test classes/reports nếu dự án publish | Không phải stub mặc định |

Application JAR có thể được publish thành công nhưng consumer test vẫn thất bại vì Stub Runner cần artifact chứa mappings. Đừng kết luận “artifact đã tồn tại” chỉ từ việc thấy `orders-api:1.4.2` trong repository manager. Phải xác nhận **file có classifier và nội dung đúng**.

### 1.1. Stub JAR chứa gì?

Stub JAR thường đóng gói các mapping files được tạo từ SCC contracts. Các mapping mô tả:
- HTTP method và URL/path.
- Query parameters.
- Request headers/body matchers.
- Response status, headers và body.
- Priority hoặc metadata nếu generator sử dụng.

Stub Runner đọc các mappings này để cấu hình mock HTTP server. Nó không cần application classes hoặc database của provider để trả response theo contract.

### 1.2. Stub JAR không phải provider verification evidence

Có file `*-stubs.jar` chỉ chứng minh artifact được đóng gói. Nó không tự chứng minh provider tests đã chạy và PASS. Quy trình publish “verified stubs” cần gate độc lập: generated provider tests phải thực thi trên provider implementation, sau đó stub artifact được tạo từ cùng contract revision và publish theo policy.

## 2. Classifier trong tọa độ Maven là gì?

Tọa độ Maven cơ bản gồm:

```text
groupId : artifactId : version : packaging
```

Khi cần phân biệt nhiều artifact cùng group/artifact/version, Maven dùng classifier:

```text
groupId : artifactId : version : classifier : extension
```

Ví dụ:

```text
com.example.platform:orders-api:1.4.2:stubs:jar
```

Tọa độ này chỉ ra JAR có classifier `stubs`. File path trong Maven repository thường có dạng:

```text
com/example/platform/orders-api/1.4.2/
    orders-api-1.4.2.pom
    orders-api-1.4.2.jar
    orders-api-1.4.2-stubs.jar
```

Đây là layout minh họa của Maven repository. Metadata, checksums và file phụ trợ có thể xuất hiện thêm. Classifier nằm trong tên file artifact; nó không phải group ID hoặc artifact ID khác.

### 2.1. Classifier khác artifact ID

Hai khai báo sau không tương đương:

- Artifact ID `orders-api`, classifier `stubs`.
- Artifact ID `orders-api-stubs`, không classifier.

Chúng resolve tới những tọa độ khác nhau. Không tự thêm hậu tố `-stubs` vào artifact ID nếu producer đã publish classifier. Hãy xem publication coordinates thực tế.

### 2.2. Classifier khác version

`1.4.2:stubs` và `1.4.3:stubs` là hai phiên bản khác nhau của cùng loại artifact. Nếu consumer pin sai version, thay classifier sẽ không sửa được lỗi. Cần xác định chính xác thành phần nào sai: group, artifact, version, classifier hay extension.

## 3. Tọa độ Stub Runner thường sử dụng

Stub Runner thường nhận một danh sách stub coordinates theo convention:

```text
groupId:artifactId:version:classifier:port
```

Ví dụ:

```text
com.example.platform:orders-api:1.4.2:stubs:0
```

Trong convention này:
- `com.example.platform`: group ID.
- `orders-api`: artifact ID.
- `1.4.2`: version.
- `stubs`: classifier.
- `0`: yêu cầu port động trong các cấu hình hỗ trợ convention này.

Ví dụ annotation JUnit/Spring thường gặp:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example.platform:orders-api:1.4.2:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CheckoutOrderClientTest {
    // Test client thật của consumer.
}
```

Đây là ví dụ theo convention phổ biến của SCC. Cú pháp `ids`, thứ tự các phần và cách chỉ định port phải được xác nhận theo phiên bản đang dùng. Nếu version hỗ trợ property-based configuration, consumer có thể cấu hình tương đương trong application test properties.

**Đừng bỏ classifier chỉ vì application dependency resolve được.** Stub Runner cần variant chứa mappings, thường là `stubs`.

## 4. Dấu hiệu dùng nhầm classifier

| Triệu chứng | Khả năng |
|---|---|
| Maven/Gradle báo artifact `...:stubs` not found | Producer chưa publish classifier hoặc consumer yêu cầu sai |
| Resolve được JAR nhưng Stub Runner báo không có mappings | Consumer tải nhầm application JAR hoặc JAR không chứa stub resources |
| Local chạy, CI không chạy | Local repository có stub artifact nhưng remote repository thiếu |
| Application dependency compile được nhưng Stub Runner fail | Dependency thường không phải stub classifier |
| Artifact path có `-stubs.jar` nhưng consumer yêu cầu classifier khác | Coordinate mismatch |
| Artifact ID có hậu tố `-stubs` nhưng classifier cũng là `stubs` | Consumer có thể đang yêu cầu tọa độ kép sai |
| Version mới chỉ có application JAR | Stub publication task chưa chạy hoặc publication thiếu artifact |

Hãy lấy **tọa độ consumer yêu cầu** và **tọa độ producer đã publish** rồi so từng thành phần. Không bắt đầu bằng cách xóa cache; việc đó có thể xóa mất bằng chứng cho thấy artifact nào đã được resolve.

## 5. Sinh stub JAR ở producer bằng Gradle

Trong project sử dụng Spring Cloud Contract Gradle plugin, contract DSL thường nằm trong thư mục như `src/test/resources/contracts`. Plugin có thể sinh provider verification tests và stub mappings/JAR.

Cấu hình định hướng:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'io.spring.dependency-management' version '<dependency-version>'
    id 'org.springframework.cloud.contract' version '<scc-version>'
    id 'maven-publish'
}

dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-verifier'
}

contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.orders.contract.BaseContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}
```

Các version placeholder cần được thay bằng tổ hợp Spring Boot/SCC/Gradle/Java tương thích. Plugin version và dependency BOM phải đồng bộ theo release train dự án.

Task thường gặp để tạo stub JAR là:

```text
verifierStubsJar
```

Tên task và dependency graph có thể thay đổi theo plugin version. Kiểm tra task list và output của build thực tế thay vì giả định mọi SCC version có cùng wiring.

### 5.1. Các bước phía producer

1. Contract DSL được đặt trong đúng contracts directory.
2. Plugin đọc contract và sinh provider tests.
3. Provider tests compile và chạy trên implementation.
4. Plugin tạo stub mappings.
5. Stub mappings được đóng gói thành stub JAR.
6. Publication gắn JAR với classifier phù hợp.
7. Artifact được publish lên repository dùng chung.

Chỉ chạy task tạo JAR không tự chứng minh provider verification đã PASS. CI phải gate publication theo kết quả test.

### 5.2. Kiểm tra output artifact

Sau khi build, tìm artifact stub trong output directory do plugin cấu hình. Không hardcode path nếu version/project dùng output directory khác. Kiểm tra:
- File có tên tương ứng `artifact-version-stubs.jar`.
- File không có kích thước 0.
- JAR có thể mở như ZIP/JAR.
- Bên trong có các mapping resources.
- Mapping được sinh từ đúng contract source revision.

Nếu chỉ có application JAR, kiểm tra stub packaging task và publication configuration.

## 6. Publish classifier bằng Gradle Maven Publish

Có stub JAR trong `build/libs` chưa có nghĩa nó đã được publish. Gradle `maven-publish` cần đưa artifact có classifier vào publication. Spring Cloud Contract plugin có thể tích hợp một số phần tùy version, nhưng không nên giả định publication custom của mọi dự án đã bao gồm stub artifact.

Ví dụ cấu trúc publication minh họa:

```groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java

            artifact(tasks.named('verifierStubsJar')) {
                classifier = 'stubs'
            }
        }
    }

    repositories {
        maven {
            name = 'internal'
            url = uri('https://repo.example.invalid/releases')
            credentials {
                username = findProperty('repoUser')
                password = findProperty('repoPassword')
            }
        }
    }
}
```

Đây là mẫu minh họa, không phải cấu hình dùng nguyên văn cho mọi SCC Gradle plugin version. Nếu plugin đã tự gắn stub artifact vào publication, thêm lại artifact có thể tạo duplicate classifier hoặc publication error. Hãy kiểm tra publication model/task output trước khi tùy chỉnh.

### 6.1. Kiểm tra publication artifact list

Trước khi publish, xác nhận publication có:
- Application JAR nếu cần.
- Stub JAR classifier `stubs`.
- POM đúng group/artifact/version.
- Không có hai artifact trùng classifier/extension.
- Repository đích đúng snapshot/release policy.

Nếu chỉ thấy application JAR trong publication, consumer sẽ không thể tải stub classifier từ repository đó.

### 6.2. Cẩn thận với credentials

Không hardcode repository username/password trong build file. Dùng CI secrets hoặc Gradle properties được bảo vệ. Log publication không nên in token. 401 thường liên quan authentication; 403 thường là quyền publish/read không đủ.

## 7. Publish stub artifact bằng Maven

Với Maven, SCC plugin có thể tạo stub artifact trong lifecycle/package theo cấu hình version. Cần xác định file output có classifier `stubs` và được install/deploy vào repository.

Tọa độ dự kiến:

```text
com.example.platform:orders-api:1.4.2:stubs:jar
```

Nếu project có application JAR và stub JAR, Maven publication cần attach stub JAR với classifier. Một cấu hình plugin hoặc execution cụ thể phụ thuộc SCC Maven plugin version; hãy dùng đúng lifecycle goals của version đã ghim.

Kiểm tra repository sau deploy:
- POM chính tồn tại.
- Application JAR (nếu publish) tồn tại.
- `*-stubs.jar` tồn tại.
- Checksum/metadata được cập nhật.
- Repository có thể đọc artifact từ consumer identity.

Không dùng `install:install-file` để gắn nhãn classifier cho một JAR bất kỳ nếu chưa xác nhận nội dung. Nó có thể khiến repository có artifact mang tọa độ hợp lệ nhưng không chứa mappings đúng.

## 8. Local repository khác thư mục build output

Một lỗi thường gặp là producer tạo stub JAR trong `build/libs`, developer thấy file và nghĩ Stub Runner local mode sẽ tự tìm được. Thực tế, **LOCAL mode thường tra local Maven repository**, không nhất thiết đọc trực tiếp `build/libs`.

Cần phân biệt:

| Vị trí | Ý nghĩa |
|---|---|
| `build/libs/orders-api-1.4.2-stubs.jar` | File output của build |
| Local Maven repository | Artifact được install theo Maven coordinates |
| Remote Maven repository | Artifact được publish cho các máy/CI khác |
| Test classpath | Resources/JAR được đưa trực tiếp vào classpath |
| Gradle cache | Cache dependency/artifact đã resolve |

Nếu dùng Stub Runner LOCAL, hãy bảo đảm artifact đã được install vào local repository theo đúng group/artifact/version/classifier. Nếu dùng REMOTE, cần publish lên repository mà resolver được cấu hình. Nếu dùng CLASSPATH, stub resources phải thực sự có trong test classpath theo layout mà SCC version hỗ trợ.

### 8.1. Khi nào dùng LOCAL?

- Developer vừa build producer và install stub artifact local.
- Consumer test chạy trên cùng máy và cần feedback nhanh.
- Có quy trình local install rõ ràng, không dựa vào file build output tùy tiện.

LOCAL không có nghĩa “đọc mọi JAR trong workspace”. Nếu artifact chưa install, resolver có thể báo không tìm thấy dù file nằm trong `build/libs`.

### 8.2. Khi nào dùng REMOTE?

- Consumer repository độc lập producer repository.
- CI tải stub artifact từ Nexus/Artifactory/Maven repository.
- Muốn test đúng version đã publish và có thể truy vết.

REMOTE yêu cầu repository root, credentials, TLS và network được cấu hình đúng cho Stub Runner. Đừng mặc định resolver dùng mọi repository được Gradle/Maven khai báo cho application dependencies; hãy kiểm tra cấu hình Stub Runner riêng.

### 8.3. Khi nào dùng CLASSPATH?

- Stub mappings được đóng gói/đưa trực tiếp vào test classpath.
- Demo hoặc module test cần không phụ thuộc repository artifact.
- Có thể kiểm soát resources và dependency packaging.

Nếu dùng CLASSPATH nhưng chỉ có application classes, không có stub resources, Stub Runner sẽ không thể tạo server. Đừng đổi mode sang CLASSPATH như một workaround nếu artifact nguồn thực tế nằm ở remote repository.

## 9. Cấu hình Stub Runner repository

Stub Runner có các thuộc tính/cấu hình để chọn nguồn và repository. Tên chính xác phụ thuộc SCC version, nhưng cần xác định những thông tin sau:

```properties
stubrunner.ids=com.example.platform:orders-api:1.4.2:stubs:0
stubrunner.stubs-mode=REMOTE
stubrunner.repository-root=https://repo.example.invalid/maven
```

Đây là ví dụ khái niệm; property prefix, kebab/camel naming và binding có thể khác theo version. Với annotation `@AutoConfigureStubRunner`, có thể khai báo IDs và mode trực tiếp. Đừng đồng thời cấu hình annotation và properties với các giá trị mâu thuẫn.

Kiểm tra:
- Stub IDs được resolve như dự kiến.
- Repository root là endpoint đúng, không phải URL UI.
- Release/snapshot repository phù hợp version.
- Credentials có quyền đọc.
- Proxy/TLS được cấu hình trong test runtime.
- Mode đúng với nơi artifact thực sự được cài/publish.

### 9.1. Repository manager có nhiều repository

Nexus/Artifactory có thể có group/virtual repository tổng hợp releases và snapshots. Producer publish vào repository A nhưng consumer resolver đọc repository B. Artifact tồn tại ở server nhưng không tồn tại trong repository group mà consumer query.

Kiểm tra artifact path qua chính URL/root consumer sử dụng, không chỉ tìm bằng UI administrator. Nếu repository manager dùng routing rules hoặc content filters, xác nhận artifact classifier không bị loại.

## 10. Cấu hình classifier ở consumer

Trong Stub Runner IDs, classifier thường là thành phần riêng của tọa độ. Ví dụ:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = {
        "com.example.platform:orders-api:1.4.2:stubs:0",
        "com.example.platform:inventory-api:2.1.0:stubs:0"
    },
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CheckoutIntegrationTest {
}
```

Đây là minh họa nhiều producer stubs trong một test context. Cần xác nhận ID parsing của SCC version; không được nhầm thứ tự version/classifier/port. Nếu project có wrapper/property, dùng một nguồn cấu hình duy nhất và log resolved coordinates.

### 10.1. Bỏ classifier có thể tải nhầm artifact

Nếu ID chỉ chứa group/artifact/version mà resolver dùng default classifier khác, có thể nó tìm artifact không phải stub hoặc không tìm được. Không mặc định default classifier luôn là `stubs`; hãy khai báo rõ theo convention của version và publication.

### 10.2. Dùng sai tên classifier

Producer publish classifier `stubs`, consumer yêu cầu `stub`, `contract-stubs` hoặc `tests`. Đây là tọa độ khác nhau. Tên classifier không được chuẩn hóa tự động. Sửa consumer ID hoặc publication để hai phía thống nhất.

### 10.3. Dùng classifier kép

Nếu producer có artifact ID `orders-api-stubs` và classifier `stubs`, file có thể thành `orders-api-stubs-1.4.2-stubs.jar`. Điều đó có thể hợp lệ về mặt Maven nhưng thường không phải convention mong muốn. Đối chiếu publication thực tế, không suy luận từ tên file.

## 11. Kiểm tra artifact có đúng mappings không

Khi resolver tải được JAR nhưng Stub Runner báo không có stubs, kiểm tra nội dung package.

Một stub JAR thường là ZIP/JAR chứa mapping resources. Tên folder/layout phụ thuộc SCC/WireMock integration version. Đừng tự tạo layout bằng cách copy file JSON tùy tiện; plugin phải đóng gói theo convention mà Stub Runner loader nhận biết.

Cần xác nhận:
- JAR mở được.
- Có mapping files.
- Mapping JSON parse được.
- Nội dung tương ứng contract expected.
- Artifact được sinh từ module/provider đúng.
- Version/digest là version consumer đang resolve.
- Không chỉ chứa generated Java tests hoặc application classes.

Nếu JAR chỉ có compiled application classes, có thể consumer đang tải application JAR thay vì stub JAR.

### 11.1. Phân biệt “no stubs found” với “request unmatched”

- **No stubs found:** Stub Runner không tìm thấy mapping resources để khởi chạy server.
- **Request unmatched:** server đã chạy nhưng request không match mapping nào; thường thấy HTTP 404/near-miss.
- **Wrong response:** request match mapping nhưng mapping trả response không đúng scenario.

Ba lỗi cần ba cách xử lý khác nhau. Đừng sửa classifier khi server đã khởi chạy và chỉ request path/header bị sai.

## 12. Version mismatch và artifact cache

Consumer có thể yêu cầu `1.4.2:stubs`, nhưng remote repository chỉ có `1.4.1:stubs`. Hoặc version `1.4.2` tồn tại nhưng không có classifier. Kiểm tra:
- Version được khai trong annotation/property.
- Version producer thực sự publish.
- Snapshot hay release.
- Repository metadata.
- Local Maven cache.
- Gradle cache/resolution result.
- Profile/environment override.

Không dùng `+`, `latest` hoặc wildcard trong release test nếu cần repeatability. Nếu dùng dynamic version trong development, log resolved version và không coi đó là một artifact identity ổn định.

### 12.1. Snapshot và release

Snapshot metadata có thể thay đổi theo timestamp/build; release artifact nên immutable. Nếu repository cho phép redeploy release classifier cùng version, consumer cache có thể giữ nội dung cũ trong khi server có nội dung mới. Cần phát hành version mới thay vì overwrite cùng coordinates.

### 12.2. Cache không phải nguồn gốc của mọi lỗi

Chỉ refresh cache sau khi ghi nhận resolved coordinates và repository response. Nếu lỗi do producer chưa publish classifier, xóa cache không tạo ra file. Nếu lỗi do sai classifier, refresh cache vẫn yêu cầu cùng tọa độ sai.

## 13. Các lỗi HTTP/repository khi tải artifact

| Kết quả | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| 404 Not Found | Artifact/version/classifier chưa publish hoặc sai repository path | Kiểm tra Maven artifact path |
| 401 Unauthorized | Credentials thiếu/sai/hết hạn | Kiểm tra secret và auth config |
| 403 Forbidden | Identity không có quyền đọc | Kiểm tra repository permission |
| 407 Proxy Authentication | Proxy yêu cầu xác thực | Kiểm tra proxy config runner |
| TLS/certificate error | Trust store/certificate mismatch | Kiểm tra CA/cert và endpoint |
| Timeout | Network/DNS/repository quá tải | Kiểm tra runner/network và retry policy |
| Metadata parse error | Repository metadata hỏng hoặc response không phải Maven metadata | Kiểm tra endpoint/content type |
| Artifact downloaded but no mappings | Nhầm classifier hoặc package sai | Kiểm tra JAR contents |

Một trang HTML đăng nhập có thể được trả về thay vì artifact nếu endpoint/proxy sai. Không coi HTTP 200 là đủ; resolver cần nhận đúng file JAR.

## 14. Ma trận so sánh producer và consumer

| Trường | Producer | Consumer | Phải thống nhất? |
|---|---|---|---|
| Group ID | Publication group | Stub Runner ID | Có |
| Artifact ID | Publication artifact | Stub Runner ID | Có |
| Version | Published version | Requested/resolved version | Có |
| Classifier | `stubs` | `stubs` | Có |
| Extension | JAR | JAR | Có |
| Repository | Publish target | Resolve root | Consumer phải đọc được artifact producer publish |
| Mode | Install/publish location | LOCAL/REMOTE/CLASSPATH | Phải phù hợp nguồn |
| Contract revision | Revision dùng sinh stub | Revision dự kiến | Cần truy vết |
| Provider verification | Test report/result | Evidence được tham chiếu | Cần gate nếu gọi verified |

Khi có lỗi, đặt hai bên cạnh nhau. Đừng sửa từng trường ngẫu nhiên.

## 15. Runbook: consumer không tải được stub artifact

1. Ghi lại exact Stub Runner ID đã resolve.
2. Tách group/artifact/version/classifier/port.
3. Xác nhận `stubsMode` hiện tại.
4. Nếu LOCAL, kiểm tra artifact đã install vào local Maven repository chưa.
5. Nếu REMOTE, kiểm tra repository root và quyền đọc.
6. Kiểm tra repository có file `artifact-version-stubs.jar` đúng tọa độ.
7. Xác nhận extension/package type là JAR.
8. Kiểm tra producer đã chạy stub packaging task.
9. Kiểm tra publication có attach classifier `stubs`.
10. Xác nhận version và snapshot/release metadata.
11. Tải/đọc đúng artifact và kiểm tra mappings bên trong.
12. Chạy lại một consumer test sau khi đã cố định resolved coordinates.

Không đổi sang application artifact chỉ để hết lỗi resolution. Consumer cần mappings, không cần provider runtime JAR.

## 16. Runbook: artifact tải được nhưng không có stub mappings

1. Ghi coordinates và digest của file đã tải.
2. Xác nhận classifier thực tế.
3. Kiểm tra JAR contents.
4. Xác nhận file là stub JAR do SCC generator tạo.
5. Kiểm tra contracts directory và generation task ở producer.
6. Xác nhận publication không thay thế stub JAR bằng application JAR.
7. Tái sinh artifact từ đúng contract revision.
8. Publish version mới, immutable.
9. Cập nhật consumer tới version mới và xác nhận server khởi chạy.

Nếu JAR chứa generated test classes nhưng không có mappings, có thể đang đóng gói nhầm output directory. Sửa packaging source, không thêm một mapping giả vào consumer repository.

## 17. Runbook: local pass nhưng CI fail

Các nguyên nhân hay gặp:
- Developer dùng LOCAL, CI dùng REMOTE.
- Stub đã install ở local Maven repository nhưng chưa publish remote.
- Credentials local có sẵn, CI secret thiếu.
- Repository mirror local khác CI.
- Snapshot cache khác nhau.
- Windows filesystem không phân biệt case như Linux runner.
- Consumer CI yêu cầu version/classifier khác do profile.
- Stub Runner lifecycle hoặc port mapping khác.

Cách điều tra:
1. Log exact mode và coordinates ở cả local/CI.
2. Log repository root, redact credentials.
3. So sánh resolved version và classifier.
4. Kiểm tra artifact path từ repository mà CI thật sự đọc.
5. Kiểm tra JAR digest.
6. Xác nhận cùng test source/configuration được chạy.

Không coi “máy tôi chạy được” là bằng chứng artifact đã publish đúng cho các consumer khác.

## 18. Publication gate: stub classifier phải đi sau provider verification

Một release pipeline an toàn nên nối:
- Contract DSL revision.
- Generated provider verification tests.
- Test execution report.
- Stub JAR generation.
- Artifact coordinates/digest.
- Publication result.

Luồng khái niệm:

```mermaid
flowchart TD
    A["Contract DSL at commit C"] --> B["Generate provider tests"]
    A --> D["Generate stub mappings"]
    B --> E["Run tests against provider"]
    E --> F{"Required interactions PASS?"}
    F -->|No| X["Block verified publication"]
    F -->|Yes| G["Package stub JAR with classifier stubs"]
    D --> G
    G --> H["Publish immutable coordinates"]
    H --> I["Consumer Stub Runner resolves exact artifact"]
```

Không để `publish` chạy dù test failure/skip. Cũng không publish stub JAR được sinh từ commit khác với contract đã verify. Nếu generated test count là 0 trong khi dự án kỳ vọng interactions, gate phải fail hoặc báo trạng thái chưa có evidence.

### 18.1. Generated không đồng nghĩa verified

Một artifact có classifier `stubs` có thể được sinh mà provider tests chưa chạy. Gọi nó là “verified stub” chỉ khi quy trình đã kiểm tra provider implementation và lưu được evidence. Classifier chỉ định loại artifact, không phải chứng nhận chất lượng.

### 18.2. Không overwrite cùng version

Nếu mappings thay đổi, phát hành version mới. Overwrite cùng tọa độ làm cache và verification reports không còn đáng tin. Gắn commit SHA hoặc digest vào metadata/log để truy vết.

## 19. Phân biệt SCC stub artifact với Pact artifact

Module dùng cả Pact và Spring Cloud Contract, nhưng artifact không thay thế nhau:

| Chủ đề | SCC Stub Runner | Pact |
|---|---|---|
| Contract source | SCC Groovy/YAML DSL | Pact interactions từ consumer test |
| Consumer mock | Generated WireMock-compatible stub mappings/JAR | Pact mock server |
| Provider verification | Generated tests từ SCC contract | Pact provider verifier |
| Distribution | Maven/Ivy artifact, thường classifier `stubs` | Pact Broker lưu Pact và verification records |
| Classifier `stubs` | Thường có ý nghĩa với stub JAR | Không phải classifier chuẩn để nhận diện Pact |
| Compatibility evidence | Provider test reports + publication gate | Broker verification records |
| Deployment decision | Release policy của tổ chức | Broker có thể hỗ trợ `can-i-deploy` |

Không tìm Pact JSON trong classifier `stubs` nếu workflow dùng Pact Broker. Không upload SCC stub JAR lên Pact Broker rồi coi đó là Pact contract. Chẩn đoán đúng tool/source trước khi tìm file.

## 20. Checklist kiểm tra classifier và artifact

- [ ] Đã xác định consumer dùng SCC Stub Runner hay một cơ chế Pact khác.
- [ ] Stub Runner ID được ghi lại đầy đủ.
- [ ] Group ID khớp producer publication.
- [ ] Artifact ID khớp producer publication.
- [ ] Version tồn tại và đúng release/snapshot policy.
- [ ] Classifier consumer yêu cầu đúng, thường là `stubs`.
- [ ] Extension/package type đúng là JAR.
- [ ] Producer đã chạy task tạo stub JAR.
- [ ] Publication thực sự attach stub JAR với classifier.
- [ ] Không nhầm application JAR với stub JAR.
- [ ] JAR chứa mapping resources đúng layout.
- [ ] LOCAL mode có artifact đã install vào local Maven repository.
- [ ] REMOTE mode trỏ đúng repository root.
- [ ] CLASSPATH mode có stub resources trên test classpath.
- [ ] Repository credentials có quyền đọc artifact.
- [ ] Consumer và producer dùng cùng repository coordinates.
- [ ] Version resolved và digest được log.
- [ ] Không dùng dynamic/latest version trong release verification nếu cần repeatability.
- [ ] Không overwrite artifact cùng version.
- [ ] Provider verification chạy và PASS trước verified publication.
- [ ] Generated test count không bằng 0 ngoài chủ đích.
- [ ] CI chặn publish khi provider verification fail/skip.
- [ ] Không nhầm SCC stub artifact với Pact file/Pact Broker.

## Kết luận

Khi Stub Runner không tải được stub artifact hoặc tải nhầm classifier, hãy kiểm tra tọa độ theo từng phần: **group ID, artifact ID, version, classifier và extension**. Với Spring Cloud Contract, application JAR và stub JAR thường cùng group/artifact/version nhưng khác classifier; convention phổ biến của stub JAR là `stubs`. Producer phải sinh và publish đúng stub artifact, còn consumer phải yêu cầu đúng classifier và dùng đúng nguồn LOCAL, REMOTE hoặc CLASSPATH.

Nếu artifact tải được nhưng không có mappings, kiểm tra nội dung JAR và packaging task thay vì sửa HTTP request. Nếu local chạy nhưng CI fail, so sánh repository mode, credentials, coordinates, version và digest. Cuối cùng, classifier chỉ cho biết loại artifact; nó không chứng minh provider đã được xác minh. Muốn gọi stub là verified, CI cần chạy các provider interactions trên đúng contract revision, lưu kết quả và chỉ publish artifact tương ứng sau khi verification đạt.

