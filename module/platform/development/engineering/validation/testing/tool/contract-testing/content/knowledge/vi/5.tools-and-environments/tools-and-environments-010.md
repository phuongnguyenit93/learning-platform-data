# Ghim phiên bản công cụ và chọn nguồn tài liệu tương ứng

Một bài kiểm thử hợp đồng có thể chạy thành công trên máy của lập trình viên nhưng thất bại trong CI dù mã ứng dụng và hợp đồng không thay đổi. Nguyên nhân đôi khi không nằm ở API: Maven hoặc Gradle đã lấy phiên bản thư viện khác, plugin sinh test đổi hành vi, Stub Runner chọn stub mới hơn, hoặc người viết làm theo hướng dẫn dành cho phiên bản Pact JVM hay Spring Cloud Contract khác với phiên bản thực tế.

**Ghim phiên bản (version pinning)** là quyết định và ghi nhận rõ các phiên bản công cụ, thư viện, plugin, runtime và hợp đồng mà một build sử dụng. **Chọn đúng tài liệu** là đọc hướng dẫn API và ví dụ tương thích với những phiên bản đó, sau đó xác minh giả định trong chính dự án. Hai việc phải đi cùng nhau: ghim đúng nhưng đọc tài liệu sai có thể khiến triển khai không biên dịch; tài liệu đúng nhưng build thay đổi dependency ngầm có thể khiến kết quả không tái lập được.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, bài thuộc chương **Công cụ và môi trường**. Phạm vi gồm Java/Spring, Pact JVM, Pact Broker, Spring Cloud Contract Verifier và Stub Runner, từ consumer interaction, provider verification và stub đến phiên bản hợp đồng và các bước CI/CD. Mục tiêu sau bài học là biết xác định **tập phiên bản đã chọn**, tìm **nguồn tài liệu tương ứng**, và tránh để một thay đổi công cụ vô tình trở thành thay đổi hành vi giao tiếp.

## 1. Vì sao version pinning quan trọng đối với contract testing?

Trong contract testing, một dự án có nhiều lớp phụ thuộc:

- **Môi trường chạy:** phiên bản JDK, Gradle/Maven wrapper, Spring Boot, Spring Framework.
- **Bộ công cụ kiểm thử:** Pact JVM consumer/provider modules, Spring Cloud Contract Verifier, Stub Runner, WireMock và thư viện test.
- **Plugin build:** plugin Gradle/Maven dùng để sinh test, tạo pact, sinh stub và publish artifact.
- **Định dạng hợp đồng:** phiên bản Pact specification hoặc DSL Spring Cloud Contract.
- **Hệ thống chia sẻ:** Pact Broker/PactFlow hoặc Maven artifact repository chứa các stub có phiên bản.
- **Hợp đồng cụ thể:** pact file do một phiên bản consumer sinh ra, hay `stubs` JAR gắn với một phiên bản provider.

Các lớp này không nhất thiết có cùng số phiên bản. Ví dụ Spring Boot có một chuỗi release, Spring Cloud có **release train**, Spring Cloud Contract có phiên bản thư viện/plugin, còn `catalog-service` có phiên bản ứng dụng riêng. Không thể lấy số version của một thành phần rồi áp đặt cho tất cả thành phần khác.

### Một tình huống dễ gây nhầm

Ngày thứ Hai, pipeline consumer lấy stub:

```text
com.example:catalog-service:1.3.7:stubs
```

Ngày thứ Ba, người viết thay version bằng `+` hoặc “latest” để không phải cập nhật thủ công. Provider vừa publish stub cho bản mới, trong đó `price.amount` trở thành chuỗi thay vì số. Consumer test bắt đầu thất bại dù không có commit nào ở consumer. Kết quả mới có thể là tín hiệu tương thích quan trọng, nhưng build đã mất khả năng **tái hiện điều kiện của lần chạy trước**.

Cách tổ chức tốt là ghim một baseline rõ ràng, cập nhật nó bằng thay đổi có thể review, rồi chạy test với bản mới theo quy trình nâng cấp.

## 2. Phân biệt các loại phiên bản trước khi chọn

| Thành phần | Định danh phiên bản | Cần ghim ở đâu? | Lưu ý |
|---|---|---|---|
| JDK | `17`, `21`… và toolchain/release | Toolchain, CI image | Mã bytecode và thư viện phải phù hợp |
| Spring Boot | `x.y.z` | Parent/BOM và plugin Boot | Phải kiểm tra hỗ trợ JDK và Spring Cloud |
| Spring Cloud | Release train, ví dụ dạng `202x.0.x` | Spring Cloud BOM | Không suy từ số Boot để tự chọn |
| Spring Cloud Contract | Phiên bản Verifier, Stub Runner và build plugin | BOM, dependency và plugin | Plugin Maven không tự được BOM quản lý |
| Pact JVM | Phiên bản thư viện consumer/provider | Maven/Gradle dependencies và plugin liên quan | Chọn module tương ứng JUnit/Spring |
| Pact specification | Phiên bản định dạng pact file | Cấu hình/metadata pact sinh ra | Không đồng nhất với version Pact JVM |
| Pact Broker | Phiên bản server hoặc dịch vụ được quản lý | Image tag/digest hoặc dịch vụ | Phân biệt version server với client CLI |
| Pact Broker CLI | Phiên bản binary/container chạy lệnh publish, `can-i-deploy` | CI image/action/tool install | Khác version của Pact JVM và Broker server |
| Stub artifact | `group:artifact:version:stubs` | Test consumer | Version thường gắn với provider phát hành |
| Maven/Gradle | Wrapper/distribution | `mvnw`/`gradlew` và CI | Plugin có thể cần version build tool tối thiểu |

**Phiên bản thư viện, phiên bản định dạng và phiên bản hợp đồng không phải một.** Ví dụ một Pact JVM release có thể đọc nhiều thế hệ Pact specification, nhưng tính năng cụ thể như interaction V4 hoặc plugin transport cần kiểm tra trong compatibility docs. Không tự động đặt Pact specification V4 chỉ vì thấy chữ “4” trong số version của thư viện.

Tương tự, **Spring Cloud Contract thuộc hệ sinh thái Spring Cloud**, nhưng “có cùng major” không phải bằng chứng tương thích với Spring Boot. Cần đọc bảng tương thích và release notes của dòng đang chọn.

## 3. Chọn tập phiên bản theo thứ tự phụ thuộc

Một quy trình dễ kiểm soát là đi từ nền tảng đến thư viện ứng dụng, thay vì chọn mỗi package độc lập.

1. **Chốt JDK được tổ chức hỗ trợ.** Ví dụ dự án chọn Java 21; phải chắc runtime CI và môi trường deploy cùng hỗ trợ.
2. **Chọn một dòng Spring Boot** được dự án và thư viện yêu cầu hỗ trợ. Ghi chính xác bản patch đã chọn.
3. **Tra release train Spring Cloud tương thích** với dòng Spring Boot đó trong tài liệu chính thức về supported versions. Ghi cả bản patch của train.
4. **Chọn Spring Cloud Contract Verifier/Stub Runner và plugin** từ tập release tương ứng; xem release notes nếu có thay đổi API hoặc yêu cầu Java.
5. **Chọn Pact JVM consumer/provider modules** có cùng baseline tương thích với JUnit, Spring và pact specification cần dùng.
6. **Chọn cách truy cập Pact Broker** (CLI, Maven/Gradle plugin, action hoặc API client) và version của công cụ thực hiện thao tác.
7. **Chốt version stub artifact và pact consumer/provider application version**; đây là những phiên bản được kiểm thử và triển khai, không phải version của library test.
8. **Ghi lại nguồn tài liệu và bằng chứng tương thích** cho từng thành phần để lần nâng cấp sau có thể đối chiếu.

Không có một “bộ phiên bản mới nhất” đúng cho mọi dự án. Một bản mới có thể tăng yêu cầu Java, đổi plugin DSL, thay đổi WireMock transitive dependency hoặc ngừng hỗ trợ một dòng Spring Boot. Chính sách chọn version cần dựa trên **tập tương thích đã kiểm chứng**, không dựa vào việc release nào đứng đầu trang tải xuống.

### Bảng baseline nên được duy trì

| Vai trò | Version được ghim | Nơi lấy thông tin tương thích | Bằng chứng cần giữ |
|---|---|---|---|
| Java | Phiên bản toolchain đã chốt | Tài liệu build và yêu cầu Java của Boot/SCC/Pact | CI dùng đúng JDK |
| Spring Boot | Exact patch | Spring Boot release notes | Build và test context khởi động |
| Spring Cloud train | Exact release | Bảng supported versions của Spring Cloud | Tương thích với Boot được chọn |
| Contract Verifier | Exact library/plugin version | Spring Cloud Contract docs đúng phiên bản | Sinh và chạy provider tests |
| Stub Runner | Exact version tương ứng | Spring Cloud Contract docs đúng phiên bản | Resolve và phục vụ đúng stub |
| Pact JVM | Exact version cho từng module | Pact JVM release notes/docs theo tag | Sinh/đọc pact cần dùng |
| Pact Broker CLI | Exact binary/image version | Pact Broker CLI release notes | Publish/verify/`can-i-deploy` chạy được |
| Stub `catalog-service` | Exact application version | Maven artifact/release metadata | Consumer test đúng hợp đồng phát hành |

Các giá trị ở cột “Version được ghim” là những chỗ cần điền bản thực tế sau khi đối chiếu tài liệu. Đừng đưa một version bất kỳ vào báo cáo rồi coi nó đã được xác minh tương thích chỉ vì build tải dependency thành công.

## 4. Maven: ghim dependency bằng BOM và plugin bằng cấu hình riêng

Trong Maven, có ít nhất ba nguồn version thường bị trộn lẫn:

- **Parent/BOM Spring Boot** quản lý những dependency thuộc phạm vi của nó.
- **Spring Cloud BOM** (ví dụ artifact `spring-cloud-dependencies`) quản lý phiên bản thư viện thuộc release train được chọn.
- **Build plugin** như `spring-cloud-contract-maven-plugin` được chọn riêng trong `<build><plugins>`; không nên mặc định rằng dependency BOM tự ghim phiên bản plugin Maven.

Một bộ khung cấu hình trong `pom.xml`:

```xml
<properties>
    <java.version>21</java.version>

    <!-- Điền version đã xác minh tương thích với Spring Boot. -->
    <spring-cloud.version>CHOSEN_SPRING_CLOUD_TRAIN</spring-cloud.version>
    <spring-cloud-contract.version>CHOSEN_SCC_VERSION</spring-cloud-contract.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>${spring-cloud.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-contract-verifier</artifactId>
        <version>${spring-cloud-contract.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-contract-maven-plugin</artifactId>
            <version>${spring-cloud-contract.version}</version>
            <extensions>true</extensions>
            <configuration>
                <baseClassForTests>
                    com.example.catalog.ContractVerifierBase
                </baseClassForTests>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Đây là **khung minh họa**, chưa chạy được nếu chưa thay `CHOSEN_...` bằng số phiên bản hợp lệ và cấu hình Spring Boot parent hoặc BOM, repository, base class cùng test framework. Mục đích là thể hiện: **thư viện Verifier và plugin dùng một version SCC đã chọn có chủ đích**.

Nếu toàn bộ SCC dependencies đã do Spring Cloud BOM quản lý đúng phiên bản được chọn, nhóm có thể để BOM cung cấp version thư viện. Tuy nhiên, nếu vẫn khai báo version riêng, phải chắc nó khớp với baseline và tránh vô tình ghi đè một tập phiên bản được quản lý đồng bộ.

### 4.1. Pin Spring Boot parent hoặc BOM riêng

Một dự án dùng `spring-boot-starter-parent` thường khai báo số version Boot ở thẻ parent. Dự án dùng parent riêng có thể import `spring-boot-dependencies` BOM. Cần chỉ có **một chiến lược quản lý dependency rõ ràng** và hiểu thứ tự ưu tiên khi nhiều BOM hoặc direct version cùng quản lý một artifact.

**BOM quản lý dependency**, không bảo đảm mọi plugin Maven sẽ dùng version mong muốn. Kiểm tra cả phần `<pluginManagement>` và `<plugins>` khi một plugin có thể được kế thừa từ parent.

### 4.2. Cách quan sát version thực sự được Maven dùng

Khi dự án thực thi build, các lệnh hữu ích là:

```bash
./mvnw help:effective-pom
./mvnw dependency:tree
./mvnw verify
```

`effective-pom` giúp xem cấu hình sau khi kế thừa parent/profile/plugin management. `dependency:tree` giúp phát hiện nhiều phiên bản library, nhất là Jackson, WireMock, JUnit và Spring Cloud Contract. Test và build thành công mới là một phần bằng chứng kỹ thuật; **nó không thay thế việc xác minh compatibility matrix và các interaction nghiệp vụ**.

Không sửa file generated test để phù hợp một phiên bản mới. Nếu quá trình sinh test thay đổi, hãy kiểm tra plugin version, DSL contract và base class mà plugin đang sử dụng.

## 5. Gradle: wrapper, plugin và dependency locking

Với Gradle, version xuất hiện ở nhiều chỗ: distribution Gradle wrapper, Java toolchain, plugin Spring Boot, plugin Spring Cloud Contract, các dependency test và BOM. Nhìn một dòng trong `build.gradle` chưa chắc cho thấy toàn bộ phiên bản được resolve.

Ví dụ khung Gradle Groovy DSL:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version 'CHOSEN_BOOT_VERSION'
    id 'org.springframework.cloud.contract' version 'CHOSEN_SCC_VERSION'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

dependencies {
    implementation platform(
        'org.springframework.cloud:spring-cloud-dependencies:' +
        'CHOSEN_SPRING_CLOUD_TRAIN'
    )

    testImplementation(
        'org.springframework.cloud:spring-cloud-starter-contract-verifier:' +
        'CHOSEN_SCC_VERSION'
    )
}
```

Đoạn trên mang tính định hướng: các token `CHOSEN_...` phải được thay bằng version đã được xác minh; chính sách build có thể dùng convention plugin, version catalog hoặc dependency management plugin. Cách áp dụng Spring Cloud BOM cũng phải phù hợp cơ chế quản lý dependency thực tế của Gradle trong dự án.

Nếu dự án dùng `libs.versions.toml`, hãy giữ version ở một nơi để dễ review. Nhưng **version catalog không tự động bảo đảm mọi dependency bắc cầu đều bất biến**. Có thể sử dụng dependency locking của Gradle để khóa toàn bộ resolution graph cho các configuration quan trọng.

Ví dụ ý tưởng:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

Khi cấu hình chính sách locking đúng, Gradle ghi nhận phiên bản dependency đã resolve. Việc cập nhật lockfile phải là thay đổi chủ đích và được review. Bên cạnh đó, giữ Gradle wrapper và checksum/distribution theo chính sách tổ chức để build máy cá nhân và CI dùng cùng công cụ.

### Kiểm tra version sau resolution

```bash
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-cloud-contract
./gradlew test
```

Với một lỗi do nhiều phiên bản WireMock hoặc Pact được kéo vào, `dependencyInsight` giúp truy ra dependency nào đã chọn version cuối. Nếu thấy version trực tiếp “đúng” nhưng test vẫn nạp thư viện khác, nguyên nhân có thể là dependency bắc cầu hoặc plugin classpath.

## 6. Pact JVM: giữ nhất quán consumer/provider modules và specification

Pact JVM thường có các artifact riêng cho consumer, provider, JUnit 5 và Spring. Ví dụ nhóm có thể dùng:

- `au.com.dius.pact.consumer:junit5` cho consumer test.
- `au.com.dius.pact.provider:junit5spring` cho provider verification tích hợp Spring.
- Pact Gradle/Maven plugin tương ứng nếu dự án dùng plugin cho publish hoặc verify.

Ví dụ Maven test dependencies:

```xml
<properties>
    <pact.jvm.version>CHOSEN_PACT_JVM_VERSION</pact.jvm.version>
</properties>

<dependencies>
    <dependency>
        <groupId>au.com.dius.pact.consumer</groupId>
        <artifactId>junit5</artifactId>
        <version>${pact.jvm.version}</version>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>au.com.dius.pact.provider</groupId>
        <artifactId>junit5spring</artifactId>
        <version>${pact.jvm.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Tách consumer và provider thành các service/module thực tế tùy nhu cầu; không cần kéo cả hai bộ vào mọi module nếu nó chỉ đóng một vai trò. Dùng **một property version chung** giúp tránh tình huống consumer tests sử dụng dòng Pact JVM mới trong khi provider verification đang dùng API của dòng cũ.

### 6.1. Version của pact file khác version thư viện

Pact specification định nghĩa cấu trúc pact file. Một thư viện Pact JVM có thể sinh và đọc pact theo nhiều mức specification nhưng không phải mọi tính năng đều có ở mọi kết hợp. Cần ghi rõ:

- Consumer phát hành pact ở mức specification nào.
- Provider verifier có hỗ trợ định dạng/tính năng đó không.
- Pact Broker có lưu và phục vụ pact ấy trong workflow hiện hành không.
- Nếu dùng message pact, plugin/transport hoặc V4 interaction, phần hỗ trợ cụ thể có sẵn ở cả hai phía chưa.

Không giả định “Pact JVM 4.x” đồng nghĩa với “pact specification V4” trong mọi trường hợp. Xem metadata của pact file được sinh, cấu hình và tài liệu phiên bản của consumer/provider library.

### 6.2. Ví dụ kiểm thử bị hỏng vì đọc nhầm tài liệu

Giả sử người viết copy một annotation, DSL hoặc cách cấu hình provider state từ trang “latest”, nhưng dependency của dự án ghim phiên bản Pact JVM cũ. IDE báo không tìm thấy method hoặc JUnit extension không hoạt động. Đây chưa phải bằng chứng hợp đồng sai; trước hết cần xem ví dụ đó áp dụng cho:

- Phiên bản Pact JVM và package namespace nào.
- JUnit 4 hay JUnit 5.
- Spring Boot/Spring Framework version nào.
- Pact specification và interaction type nào.

Sau khi đồng nhất tài liệu với version, mới đánh giá lỗi test thực sự.

## 7. Spring Cloud Contract: phân biệt version của Verifier, Stub Runner và stub JAR

Trong hệ sinh thái Spring Cloud Contract, ba phiên bản thường dễ bị đặt nhầm:

1. **Version SCC:** dùng cho `spring-cloud-starter-contract-verifier`, `spring-cloud-starter-contract-stub-runner` và plugin tạo test/stub.
2. **Version provider application:** ví dụ `catalog-service 1.3.7`; có thể đồng thời là version của stub artifact.
3. **Version của một contract hoặc schema nghiệp vụ:** có thể được phản ánh bằng API version, artifact release hoặc metadata do nhóm quy định; không tự đồng nhất với version SCC.

Ví dụ Stub Runner sử dụng artifact:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:catalog-service:1.3.7:stubs",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutCatalogContractTest {
    // Test gọi HTTP adapter thật của checkout.
}
```

Trong chuỗi `com.example:catalog-service:1.3.7:stubs`, **`1.3.7` là version của provider/stub artifact**, không phải version của thư viện Stub Runner đang chạy. Việc Stub Runner được nâng từ một dòng SCC lên dòng khác không có nghĩa provider tự chuyển thành bản `1.3.8`.

Để CI dễ tái hiện, nên chỉ định chính xác `groupId`, `artifactId`, `version` và `classifier`. Cần tránh việc để consumer chọn wildcard `+`, version range mở hoặc `latest.release` trong những bài test phải cho kết quả giống nhau giữa các lần chạy.

### 7.1. Khi provider còn dùng SNAPSHOT

`-SNAPSHOT` có thể được rebuild và publish lại dưới cùng một version, nên một test consumer ở hai thời điểm khác nhau có thể resolve nội dung khác nhau. SNAPSHOT có thể hữu ích ở luồng phát triển, nhưng cần biết rõ:

- Artifact được lấy từ repository nào.
- Metadata/cache có thể thay đổi khi nào.
- Build nào đã sinh artifact đó.
- Có cần lưu checksum/digest hoặc commit SHA để truy vết không.

Với baseline dùng cho release/deploy, nên ưu tiên artifact **bất biến** hoặc chiến lược định danh duy nhất, kết hợp retention và kiểm tra checksum theo quy định của tổ chức.

## 8. Pact Broker, Broker CLI và version của các pact

Pact Broker là dịch vụ lưu trữ pact, kết quả provider verification, phiên bản ứng dụng và thông tin triển khai. Một luồng phổ biến:

```mermaid
flowchart LR
    C[Consumer build] -->|Sinh pact theo consumer version| B[Pact Broker]
    B -->|Lấy pact cần verify| P[Provider build]
    P -->|Publish verification theo provider version| B
    B -->|Compatibility decision| D[Deploy gate]
```

Có ít nhất bốn thứ cần quản lý riêng:

| Đối tượng | Version định danh | Tác dụng |
|---|---|---|
| Pact JVM library | Library `x.y.z` | Sinh hoặc xác minh pact |
| Pact Broker server | Server image/release | Lưu pact và hỗ trợ API/workflow |
| Pact Broker CLI | Binary/container/action release | Chạy publish, `can-i-deploy`, record deployment |
| Consumer/provider application | Commit SHA hoặc build version | Xác định bản ứng dụng nào sinh/verify pact |

Dùng một số version duy nhất cho cả bốn đối tượng là sai về bản chất. Pact Broker CLI có thể hoạt động với nhiều phiên bản Broker server; mức hỗ trợ tính năng cụ thể cần tra tài liệu hoặc release notes của **đúng client và server**.

### 8.1. Pin phiên bản ứng dụng giúp `can-i-deploy` có ý nghĩa

Ví dụ consumer publish hợp đồng với version bằng commit SHA:

```text
consumer = checkout-service
consumerVersion = 8c4d1e2
provider = catalog-service
pactSpecification = version đã được consumer sinh ra
```

Provider publish verification gắn với version thực tế của mình, ví dụ `catalog-service@9b2f7c1`. Trước deploy, pipeline kiểm tra khả năng tương thích của version sắp triển khai với các version còn chạy trong môi trường đích.

Nếu provider verification được publish thiếu/mismatch metadata version, hoặc thông tin deployment không được ghi nhận đầy đủ, quyết định tương thích có thể không dựa trên đúng cặp ứng dụng. **Pin công cụ** giúp pipeline tái lập; **định danh pact/provider version** giúp ma trận tương thích truy vết được. Hai thứ bổ sung nhau.

### 8.2. Nếu tự vận hành Broker

Với Pact Broker tự host, có thể ghim container **tag** và tốt hơn là **digest bất biến** khi chính sách triển khai yêu cầu. Tag có thể bị thay đổi ở một số registry; digest cho biết đúng artifact image đã lấy.

Với dịch vụ Pact Broker được quản lý, không phải lúc nào người dùng điều khiển server version. Khi đó cần ghi nhận khả năng/tính năng dịch vụ được công bố, version của CLI hoặc client do mình kiểm soát và những API mà pipeline đang gọi.

## 9. Chọn nguồn tài liệu: đúng sản phẩm, đúng phiên bản, đúng tính năng

Một trang tài liệu đúng chủ đề nhưng sai release vẫn có thể đưa ra câu trả lời sai cho dự án. Khi đọc, hãy xác định **ba tọa độ**:

1. **Sản phẩm và thành phần:** Spring Cloud Contract Verifier, Stub Runner, Pact JVM consumer/provider, Pact Broker CLI hay Spring Framework?
2. **Version/tag:** bản thư viện/plugin được ghim, một release train tương thích, hay trang đang mặc định “current/latest”?
3. **Ngữ cảnh:** Maven/Gradle, JUnit 5, Spring MVC/WebFlux, pact specification V3/V4, HTTP hay message contract?

Bảng lựa chọn nguồn tham khảo:

| Cần biết | Nguồn ưu tiên | Phải kiểm tra |
|---|---|---|
| Boot tương thích với Spring Cloud train nào | Official Spring Cloud supported-versions page và release train docs | Cặp release train + Boot đúng minor |
| Cấu hình Contract Verifier/Stub Runner | Spring Cloud Contract reference docs theo version | DSL, property, plugin và yêu cầu JDK |
| API `RestClient`/`WebClient`/Jackson tích hợp Spring | Spring Framework/Boot docs theo version | API có tồn tại trong framework ghim không |
| `@Pact`, matcher, provider state, JUnit extension | Pact JVM docs, release notes và tag source tương ứng | Package/module, API, spec level |
| Pact Broker CLI commands | Pact Broker CLI docs/release notes | Option có tồn tại trong CLI ghim không |
| `can-i-deploy` và deployment records | Pact docs, Broker docs tương ứng | Version/branch/environment semantics |
| Artifact `stubs` | SCC docs và metadata của artifact repository | Coordinates, classifier, version, repository |
| JUnit/WireMock transitive conflict | Release notes và dependency metadata của phiên bản resolve | Không dựa vào ví dụ của version khác |

Một số **điểm bắt đầu chính thức** để tra phiên bản:

- Spring Cloud Contract reference: https://docs.spring.io/spring-cloud-contract/reference/
- Spring Cloud overview và release train: https://spring.io/projects/spring-cloud
- Spring Boot reference: https://docs.spring.io/spring-boot/
- Pact documentation: https://docs.pact.io/
- Pact JVM repository và release tags: https://github.com/pact-foundation/pact-jvm
- Pact Broker repository và release notes: https://github.com/pact-foundation/pact_broker

Đây là **điểm truy cập**, không phải cam kết rằng landing page đang hiển thị đúng version đã ghim. Trong giao diện tài liệu, hãy chọn version tương ứng hoặc mở release/tag đã chốt; nếu đường dẫn cũ thay đổi thì tra mục versions/releases trên website chính thức. Khi cần đọc ví dụ mã, ưu tiên example source ở **tag release khớp version** thay vì code trên nhánh `main`.

### 9.1. Thứ tự tin cậy của nguồn thông tin

Nên ưu tiên theo thứ tự:

1. **Tài liệu chính thức versioned** của component.
2. **Release notes, migration guide và compatibility/support matrix**.
3. **Javadoc/API docs, source và example project tại tag release**.
4. **Test hoặc issue chính thức** liên quan đúng phiên bản và cấu hình.
5. Bài blog, gist, Stack Overflow hoặc video như tài liệu bổ sung.

Một bài blog có thể đúng khi xuất bản nhưng đã lỗi thời sau khi plugin đổi group ID, property hay API test. Nếu dùng, hãy ghi thời điểm, version được bài viết sử dụng và đối chiếu với nguồn chính thức.

### 9.2. Không lấy ngẫu nhiên ví dụ ở trang “latest”

Giả sử dự án ghim Spring Cloud Contract một bản cũ trong dòng 4.x nhưng trang reference mặc định đã ở dòng mới. Một DSL, annotation hoặc tên property có thể đã thay đổi. Cách xử lý:

- Xác định version SCC từ `pom.xml`/`build.gradle` và graph sau resolution.
- Chuyển reference sang version đó hoặc mở docs/source tag của release đó.
- Kiểm tra đoạn code áp dụng cho provider Verifier hay consumer Stub Runner.
- Nếu cần API chỉ có ở bản mới, coi đó là **đề xuất nâng cấp có chủ đích**, thay vì copy code rồi tăng version một dependency đơn lẻ.
- Ghi lại đường dẫn tài liệu, version và lý do thay đổi cùng commit.

## 10. Lập hồ sơ nguồn tài liệu và quyết định phiên bản

Dự án nên lưu một bảng nhỏ đi cùng cấu hình build, với những thông tin mà người review dễ kiểm tra. Ví dụ **mẫu nội dung**:

```yaml
toolchain:
  java: "<JDK_EXACT_VERSION>"
  mavenWrapper: "<WRAPPER_VERSION>"
framework:
  springBoot: "<BOOT_EXACT_VERSION>"
  springCloudTrain: "<CLOUD_TRAIN_EXACT_VERSION>"
contractTesting:
  springCloudContract: "<SCC_EXACT_VERSION>"
  pactJVM: "<PACT_JVM_EXACT_VERSION>"
  pactSpecification: "<PACT_SPEC_VERSION_USED>"
  pactBrokerCLI: "<CLI_EXACT_VERSION>"
contractArtifacts:
  catalogStub: "com.example:catalog-service:1.3.7:stubs"
documentation:
  springCloudContract: "<VERSIONED_OFFICIAL_DOC_URL>"
  pactJVM: "<RELEASE_TAG_OR_VERSIONED_DOC_URL>"
decision:
  rationale: "Versions checked as a compatible set"
  lastReviewed: "<YYYY-MM-DD>"
```

Đây là **ví dụ nội dung hồ sơ**, không phải yêu cầu tạo thêm file cho một bài học hay thay thế version declaration trong build. Những token trong dấu `<...>` phải được điền từ dự án thực tế. Version sử dụng cho dependency và plugin **vẫn phải được kiểm soát ở build configuration**, để hồ sơ không trở thành thông tin dễ bị lệch.

Nếu có nhiều module, nên hạn chế duplicate version bằng parent POM, version catalog hoặc convention plugin. Mọi thay đổi version có thể được review tại một vị trí, nhưng phải xác nhận từng service đang thực sự thừa kế baseline mong muốn.

## 11. Minh họa một lỗi phát sinh khi nâng lệch phiên bản

Giả sử nhóm provider có:

- Spring Boot theo một minor đã chốt.
- SCC Verifier cùng release train được hỗ trợ.
- Plugin SCC cùng version với Verifier.
- Một contract Groovy định nghĩa `GET /api/products/SKU-42`.
- Stub artifact `catalog-service:1.3.7:stubs`.

Một thành viên chỉ nâng **Maven plugin SCC** lên bản mới, giữ nguyên `spring-cloud-starter-contract-verifier`. Build có thể gặp một trong các vấn đề:

1. Generated test dùng API không có ở runtime test hiện tại.
2. Tên hoặc vị trí generated test thay đổi, CI không còn chạy đúng test.
3. Cách diễn giải DSL/matcher khác, khiến stub hoặc provider verification hành xử khác dự kiến.
4. Transitive dependencies bị kéo sang version khác, tạo lỗi classpath.

Cần xử lý theo **cặp plugin + verifier library**, cùng với Boot/Cloud compatibility đã chọn. Không coi việc thay một dòng trong POM là thao tác độc lập nếu thành phần đó cùng tham gia code generation và runtime test.

### Quy trình phân tích sự cố

| Câu hỏi | Bằng chứng cần thu thập |
|---|---|
| Version plugin nào đã chạy? | Effective POM/Gradle plugin resolution |
| Version library nào được nạp? | Dependency tree/test runtime classpath |
| Test sinh ra có thay đổi không? | Generated test output và release notes |
| Contract DSL có đổi ý nghĩa không? | Versioned SCC reference và migration guide |
| Provider thực trả gì? | HTTP response của test provider trong môi trường cô lập |
| Stub consumer lấy từ đâu? | Maven coordinates, repository, checksum/version |
| Đã thay đổi mã consumer/provider chưa? | Commit/build metadata, pact/stub artifact ID |

Sau khi rõ nguyên nhân mới chọn sửa cấu hình, nâng đầy đủ các phiên bản tương thích hoặc điều chỉnh hợp đồng theo thay đổi nghiệp vụ đã được chấp nhận.

## 12. Quy trình nâng cấp có kiểm soát

Nâng cấp công cụ kiểm thử hợp đồng nên là một thay đổi có thể review độc lập, có phạm vi và bằng chứng rõ ràng. Một quy trình thực tế:

1. **Chụp baseline:** ghi version và artifact đang dùng, luồng consumer/provider và những contract đang được xác minh.
2. **Chọn target:** dựa trên supported versions, release notes và yêu cầu JDK; tránh chọn version chỉ vì nó được đánh dấu “latest”.
3. **Đọc migration guide:** tìm breaking changes ở DSL, matcher, annotation, test framework, plugin/task, JUnit hoặc WireMock.
4. **Nâng theo tập tương thích:** Boot + Cloud train + SCC/plugin khi cần; các Pact modules cần thiết đồng bộ; cập nhật wrapper/toolchain nếu target yêu cầu.
5. **Resolve dependency và plugin thực tế:** kiểm tra effective POM/dependency tree hoặc Gradle dependency insight/locking.
6. **Sinh lại contract artifacts:** regenerate provider tests, stubs hoặc pact từ mã hiện tại; xem diff bất thường do tool đổi mặc định.
7. **Chạy consumer contract test và provider verification** với dữ liệu cô lập, gồm cả các kịch bản lỗi được consumer dùng.
8. **Đánh giá tương thích phiên bản ứng dụng:** dùng Pact Broker compatibility matrix/`can-i-deploy` nếu workflow dùng Pact; với SCC, kiểm tra consumers đang dùng phiên bản stub nào và điều kiện hỗ trợ.
9. **Review và phát hành:** cập nhật version declaration, lockfile (nếu có), tài liệu tham chiếu, release note nội bộ và artifact metadata.
10. **Giữ cách quay lại baseline:** version và artifact cũ còn truy vết được để tái hiện lỗi hoặc rollback khi cần.

Không nên vừa nâng Spring Boot, SCC, Pact JVM và đồng thời đổi toàn bộ hợp đồng nghiệp vụ trong một thay đổi lớn mà không có lý do. Tách các nhóm thay đổi giúp xác định nguyên nhân khi test bắt đầu thất bại.

### 12.1. Thay đổi công cụ không nhất thiết là thay đổi hợp đồng

Khi nâng Pact JVM, file pact có thể xuất hiện khác biệt ở metadata hoặc format. Khi nâng SCC, generated stub mappings có thể thay đổi cấu trúc dù request/response không đổi. Cần so sánh **ngữ nghĩa giao tiếp** và kiểm tra khả năng đọc artifact ở hai phía.

Một diff lớn trong generated artifact không tự chứng minh đã thay đổi business API. Ngược lại, test xanh cũng không chứng minh không có thay đổi breaking nếu matcher quá rộng hoặc chưa bao phủ kịch bản consumer quan trọng.

## 13. CI/CD: cố định môi trường và dữ liệu nguồn

Ghim dependency trong dự án là cần thiết nhưng chưa đủ để mọi build giống nhau. CI cũng có thể biến động ở:

- Container image chứa JDK/Maven/Gradle.
- Version của GitHub Action, reusable workflow hoặc CLI được tải lúc chạy.
- Maven/Gradle repository mirror, proxy, cache và chính sách snapshot.
- Bản Pact Broker CLI hoặc WireMock standalone.
- Phiên bản pact/stub artifact mà test thực sự resolve.
- Múi giờ, locale hoặc cấu hình Java làm thay đổi serialization.

Một pipeline chuẩn nên ghi ra hoặc lưu cùng artifact build:

```text
Git commit SHA
JDK runtime/toolchain version
Maven/Gradle wrapper version
Spring Boot + Spring Cloud release train
SCC Verifier/Stub Runner/plugin version
Pact JVM modules + pact specification
Broker CLI version
Resolved consumer/provider application versions
Stub artifact coordinates and repository source
Provider verification result and build ID
```

Khi cần tái hiện lỗi, bộ thông tin này giúp phân biệt lỗi mã, lỗi hợp đồng và lỗi môi trường. Không in secret, token hoặc credential vào log để “ghi nhận môi trường”.

### 13.1. Ví dụ gate cho Pact

Luồng minh họa, không chứa credential:

```text
Consumer build -> Pact consumer tests -> publish pact
Provider build -> provider verification -> publish results
Pre-deploy gate -> can-i-deploy(target app version, environment)
Deploy -> record deployed version
```

Bản Pact CLI chạy các thao tác cần được ghim; ứng dụng consumer/provider phải dùng version identifier có thể truy ngược commit. Nếu công cụ publish và verify dùng pact specification không tương thích, gate có thể thiếu bằng chứng hoặc lỗi sớm. Cần giải quyết vấn đề version ở tầng toolchain trước khi hiểu một lỗi kỹ thuật thành mismatch hợp đồng.

### 13.2. Ví dụ gate cho Spring Cloud Contract

```text
Provider build -> generated tests pass -> build stubs JAR
             -> publish immutable versioned stub artifact
Consumer build -> resolve pinned stub version
             -> Stub Runner -> consumer HTTP integration tests
Deploy decision -> team checks compatibility of supported versions
```

Stub Runner giúp consumer kiểm tra với một artifact được phát hành. Nếu provider update API nhưng consumer vẫn ghim stub rất cũ, test consumer vẫn có thể xanh dù phiên bản provider sắp deploy không còn tương thích. Vì vậy phải phối hợp chính sách hỗ trợ phiên bản giữa các nhóm, không xem chỉ số test xanh là bằng chứng đủ cho mọi cặp deployment.

## 14. Các sai lầm thường gặp

**Chọn thư viện theo “latest” nhưng copy tài liệu của bản cũ.** Một method hoặc annotation có thể đã đổi. Gắn version docs với version resolved, đồng thời đọc migration notes.

**Ghim một dependency nhưng để build plugin trôi.** Maven BOM không tự ghim mọi plugin. Kiểm tra cả `<build><plugins>` và cấu hình từ parent.

**Đọc version SCC như version Spring Cloud release train.** Hai thứ dùng cách đánh số khác nhau; cần bảng tương thích.

**Suy Pact specification từ version Pact JVM.** Library release và định dạng pact là hai trục phiên bản khác nhau.

**Dùng wildcard cho stub artifact trong test CI.** Test có thể dùng artifact mới không nằm trong commit consumer. Pin version và nguồn repository.

**Đồng nhất version Broker server và CLI.** Chúng phát hành độc lập; tương thích tính năng phải tra riêng.

**Dùng sample trên nhánh `main` thay cho tag release.** Sample có thể dùng API chưa phát hành hoặc đã bị loại khỏi bản ghim.

**Không kiểm tra dependency bắc cầu.** Một phiên bản WireMock, JUnit, Jackson hoặc Spring module thực sự được nạp có thể khác giả định khi có nhiều BOM/plugin.

**Để snapshot/mutable artifact làm baseline release.** Khó tái hiện kết quả sau khi artifact cùng tọa độ bị publish lại.

**Chỉ kiểm tra “build pass”.** Một test pass có thể dùng stub cũ, matcher quá rộng hoặc không bao phủ endpoint mà consumer thực sự gọi.

**Tự nâng version chỉ để sửa lỗi compile khi copy ví dụ.** Trước hết xác minh ví dụ có thuộc tài liệu của bản đang sử dụng không; nâng cấp nếu cần phải là quyết định tương thích có chủ đích.

## 15. Bài thực hành: thiết kế ma trận phiên bản cho hai service

Giả sử nhóm phát triển:

- `checkout-service` dùng Spring Boot và Pact JVM để gọi `catalog-service`.
- `catalog-service` dùng Spring Cloud Contract Verifier để xác minh endpoint `GET /api/products/{sku}` và publish `stubs` JAR.
- Consumer còn có test với Stub Runner để kiểm tra mapping lỗi `404`.
- Pipeline dùng Pact Broker để quản lý một số hợp đồng khác.

Bạn nhận được yêu cầu: “Nâng công cụ kiểm thử hợp đồng lên bản mới hơn, nhưng không thay đổi hành vi API hiện tại”.

Hãy xác định:

1. Những version nào thuộc **toolchain/framework**, những version nào thuộc **artifact của ứng dụng**?
2. Vì sao không thể lấy số version của Spring Cloud Contract để quyết định Spring Cloud release train?
3. Với Verifier và plugin Maven, cần kiểm tra điều gì trước khi chỉ tăng version plugin?
4. Với Pact JVM JUnit 5, cần tìm tài liệu nào trước khi dùng một annotation mới?
5. Nếu consumer dùng `catalog-service:+:stubs`, vì sao hai build liên tiếp có thể cho kết quả khác nhau?
6. Pact Broker CLI đã đổi version, nhưng pact consumer vẫn dùng cùng app commit: hai version này khác vai trò thế nào?
7. Khi Stub Runner test pass còn provider verification fail, bước nào phải được xử lý trước khi publish stub mới?
8. Bạn sẽ ghi nguồn tài liệu và bằng chứng tương thích ở đâu để reviewer kiểm tra được?

**Gợi ý:** xây bảng version cho JDK, Boot, Cloud train, SCC Verifier/Stub Runner/plugin, Pact JVM, pact specification, Broker/CLI và application/stub artifacts. Dùng docs phiên bản tương ứng và release notes để chọn một tập tương thích. Kiểm tra generated provider tests trước khi phát hành stub. Pin version của stub artifact, lưu dependency resolution và xác minh rằng các consumer còn được hỗ trợ thực sự chạy được với provider mới.

## 16. Checklist khi chốt phiên bản và nguồn tài liệu

- [ ] Đã ghi rõ JDK, build wrapper và Spring Boot patch version.
- [ ] Đã chọn Spring Cloud release train dựa trên supported-versions matrix chính thức.
- [ ] Đã đồng nhất phiên bản SCC Verifier, Stub Runner và plugin theo baseline tương thích.
- [ ] Đã kiểm tra plugin version riêng, không mặc định BOM ghim plugin.
- [ ] Đã ghi chính xác phiên bản Pact JVM cho consumer/provider modules và pact specification cần dùng.
- [ ] Đã phân biệt Pact Broker server, Pact Broker CLI, pact file version và application version.
- [ ] Đã ghim stub artifact bằng coordinates đầy đủ và biết nguồn repository.
- [ ] Đã kiểm tra dependency tree/lockfile để biết phiên bản thực sự được resolve.
- [ ] Đã mở tài liệu chính thức đúng version, tag hoặc release train tương ứng.
- [ ] Đã đọc migration guide và release notes trước khi nâng API/DSL/plugin.
- [ ] Đã chạy provider verification và consumer contract tests sau khi thay version.
- [ ] Đã đánh giá ảnh hưởng của thay đổi lên consumer/provider còn được hỗ trợ.
- [ ] Đã cập nhật hồ sơ version, đường dẫn docs và bằng chứng build trong cùng thay đổi review.
- [ ] Đã bảo đảm CI sử dụng cùng wrapper/toolchain và các công cụ publish/verify đã ghim.

**Version pinning tạo khả năng tái hiện; tài liệu đúng phiên bản tạo khả năng triển khai chính xác.** Với contract testing, còn phải ghép hai yếu tố đó với version của hợp đồng và bằng chứng xác minh của cả consumer lẫn provider. Khi biết rõ mình đang chạy công cụ nào, đọc đúng tài liệu nào và kiểm tra tương thích giữa những ứng dụng nào, nhóm sẽ phát hiện được thay đổi phá vỡ tích hợp mà không bị nhiễu bởi các biến động ngoài ý muốn của môi trường build.
