# Tổ chức module hợp đồng và ứng dụng trong Maven reactor

Một hệ thống Java/Spring có thể gồm nhiều ứng dụng độc lập nhưng cùng phát triển trong một repository: `pricing-service` cung cấp API báo giá, `checkout-service` gọi API đó, còn contract tests bảo vệ request/response giữa hai bên. Khi dùng Maven multi-module, nhóm có thể đặt các project trong một **Maven reactor** để quản lý version, plugin, dependency và build theo một quy trình thống nhất.

Điểm cần phân biệt là **Maven reactor điều phối build các project trong cùng lần chạy**, còn **contract testing xác minh các ứng dụng có giao tiếp đúng thỏa thuận hay không**. Việc đưa hai ứng dụng vào cùng reactor không tự chứng minh chúng tương thích; việc đặt một file contract trong module dùng chung cũng không tự làm provider và consumer được kiểm tra.

Bài thuộc chương **Tích hợp nhiều dự án** của module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. Phạm vi thực hành là tổ chức contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract (SCC), từ consumer interactions tới provider verification, sinh stub, version hóa và tích hợp CI/CD.

**Mục tiêu:** thiết kế Maven reactor có parent/aggregator rõ ràng; quyết định contract source nằm ở producer hay module riêng; khai báo dependency và plugin đúng vai trò; hiểu thứ tự reactor; chạy chọn lọc module; và xây dựng pipeline để consumer tests, provider verification và stub artifacts luôn gắn với đúng application version.

## 1. Vì sao cần Maven reactor?

Maven reactor là cơ chế Maven thu thập các project trong một lần build, sắp xếp theo quan hệ phụ thuộc và thực thi lifecycle/goals cho từng project theo thứ tự phù hợp.

Giả sử repository có:

- `pricing-service`: Spring Boot provider, xử lý báo giá.
- `checkout-service`: Spring Boot consumer, gọi pricing API.
- `platform-parent`: quản lý dependency/plugin versions và cấu hình chung.
- `contract-test-support`: thư viện test support dùng chung nếu thực sự có fixture hoặc helper ổn định.
- Có thể có module `pricing-contracts` nếu tổ chức chủ động tách contract artifact thành sản phẩm riêng.

Một lần build ở root có thể compile, test, package và verify các module liên quan. Reactor giúp tránh phải cài từng module vào local Maven repository theo cách thủ công mỗi khi thay đổi project dependency trong cùng reactor.

Nhưng Maven reactor **không phải** contract registry, không tự tạo compatibility matrix, không biết ứng dụng nào đang chạy production và không thay Pact Broker. Nó chỉ cung cấp build orchestration cho những project được đưa vào reactor.

## 2. Phân biệt aggregator POM, parent POM và module

Ba khái niệm thường cùng xuất hiện trong multi-module build nhưng có vai trò khác nhau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Aggregator POM** | Khai báo các project con qua `<modules>` để Maven đưa chúng vào reactor | Root `pom.xml` |
| **Parent POM** | Cung cấp cấu hình kế thừa: properties, dependency management, plugin management, build defaults | `platform-parent` |
| **Child module** | Project có POM riêng, có thể kế thừa parent và được aggregator đưa vào reactor | `pricing-service` |

Một POM có thể vừa là aggregator vừa là parent, nhưng đây là hai chức năng độc lập. Một aggregator không bắt buộc phải là parent của mọi module; một parent POM cũng không bắt buộc liệt kê các child modules.

Mô hình phổ biến cho monorepo là root POM vừa làm aggregator vừa làm parent:

```text
contract-platform/
  pom.xml
  pricing-service/
    pom.xml
  checkout-service/
    pom.xml
  contract-test-support/
    pom.xml
```

Root POM có `packaging=pom`. Các child POM khai báo root làm parent và được root liệt kê trong `modules`.

### 2.1. Packaging pom không tạo JAR ứng dụng

POM packaging dùng để tổng hợp hoặc quản lý project. Root aggregator thường không tạo Spring Boot executable JAR. Mỗi application module có packaging mặc định `jar` hoặc cấu hình phù hợp với project.

Không nên đặt toàn bộ source code của hai ứng dụng vào một module chỉ vì chúng có chung parent. Mỗi service vẫn cần artifact, version, test lifecycle và deployment identity riêng.

## 3. Kiến trúc reactor tham khảo cho contract testing

Một cấu trúc thực dụng:

```text
contract-platform/
  pom.xml                         # aggregator + parent
  contract-test-support/
    pom.xml                       # helpers/fixtures dùng chung nếu cần
    src/main/java/...
  pricing-service/
    pom.xml                       # provider application
    src/main/java/...
    src/test/java/...
    src/test/resources/contracts/
      checkout/
        create-quote.groovy
        missing-sku.groovy
  checkout-service/
    pom.xml                       # consumer application
    src/main/java/...
    src/test/java/...
```

Trong mô hình này:

- Contract source của SCC có thể nằm trong `pricing-service/src/test/resources/contracts` vì provider module chịu trách nhiệm sinh provider tests và stub artifact.
- `checkout-service` chứa Pact consumer tests hoặc Stub Runner tests, tùy chiến lược.
- `contract-test-support` chỉ chứa mã test support dùng chung, không nên trở thành nơi gom tất cả API DTO chỉ để tránh viết contract.
- Root POM quản lý versions và build defaults.

Nếu dùng Pact, consumer tests thường sinh pact files và publish lên Pact Broker. Provider verification có thể chạy trong `pricing-service`, truy xuất pact từ Broker và publish result. Các thao tác này vẫn có thể được thực hiện từ module riêng trong reactor; điều quan trọng là version truyền vào Broker phải nhận diện đúng application build.

### 3.1. Sơ đồ quan hệ

```mermaid
flowchart TD
    R[Root aggregator / parent POM] --> H[Contract test support]
    R --> P[pricing-service provider]
    R --> C[checkout-service consumer]
    P --> S[SCC contract source]
    S --> G[Generated provider tests]
    S --> ST[Generated stub artifact]
    C --> PC[Pact consumer tests]
    C --> SR[Stub Runner tests]
    PC --> B[Pact Broker]
    B --> PV[Provider verification in pricing-service]
    G --> PV
    PV --> Q[Provider artifact + verification evidence]
    ST --> SR
```

Sơ đồ mô tả các thành phần và luồng bằng chứng. Quan hệ Maven dependency thực tế cần được khai báo có chủ đích; không phải mọi mũi tên trong sơ đồ đều là dependency compile giữa các module.

## 4. Root POM: aggregator và parent

Một root POM tối giản:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.platform</groupId>
    <artifactId>contract-platform</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <modules>
        <module>contract-test-support</module>
        <module>pricing-service</module>
        <module>checkout-service</module>
    </modules>

    <properties>
        <java.version>21</java.version>
        <maven.compiler.release>21</maven.compiler.release>
        <spring-boot.version>3.x.y</spring-boot.version>
        <spring-cloud-contract.version>4.x.y</spring-cloud-contract.version>
        <pact.version>4.x.y</pact.version>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
</project>
```

Các version có hậu tố `x.y` chỉ là placeholder; thay bằng version tương thích đã được đội lựa chọn. Spring Boot, Spring Cloud Contract, Pact JVM, Maven plugins và Java version cần được quản lý theo compatibility matrix của dự án, không copy số version từ ví dụ.

### 4.1. Child module kế thừa parent

Ví dụ POM của provider:

```xml
<parent>
    <groupId>com.example.platform</groupId>
    <artifactId>contract-platform</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <relativePath>../pom.xml</relativePath>
</parent>

<artifactId>pricing-service</artifactId>
<packaging>jar</packaging>
```

Consumer module khai báo parent tương tự nhưng có artifactId riêng. Parent giúp hai ứng dụng dùng chung properties và plugin versions mà vẫn giữ lifecycle/artifact độc lập.

## 5. dependencyManagement và pluginManagement không tự thêm dependency/plugin

Parent POM thường quản lý version ở hai nơi:

- `dependencyManagement`: quản lý version/scope mặc định cho dependencies khi child khai báo chúng.
- `pluginManagement`: quản lý version/configuration của plugins khi child kích hoạt plugin.

Ví dụ:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <version>${spring-boot.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

Đưa plugin vào `pluginManagement` không có nghĩa mọi module tự động chạy plugin đó như một plugin được khai báo trực tiếp. Child hoặc parent cần kích hoạt plugin trong `build/plugins`, hoặc plugin được cấu hình qua cơ chế extension/lifecycle phù hợp.

Tương tự, dependency trong `dependencyManagement` chỉ quản lý cách khai báo; child vẫn cần thêm dependency trong `dependencies` nếu thực sự sử dụng.

### 5.1. Vì sao cần quản lý version tập trung?

Nếu checkout dùng Pact JVM version A, pricing dùng version B không tương thích hoặc SCC plugin thay đổi ngoài ý muốn, kết quả contract tests có thể khó tái lập. Parent POM giúp:

- Pin Java/compiler và plugin versions.
- Đồng bộ Spring Boot/Spring Cloud dependencies.
- Tránh dependency drift giữa module.
- Nâng version có review và kiểm tra tập trung.
- Làm CI và local build dùng cùng cấu hình.

Không ép tất cả module dùng cùng mọi dependency nếu chúng có vai trò khác nhau; chỉ quản lý chung những gì thực sự cần đồng bộ.

## 6. Maven reactor sắp xếp module theo dependency graph

Maven reactor không đơn giản chạy theo thứ tự thư mục hoặc thứ tự dòng trong `<modules>`. Reactor xây dựng thứ tự từ các quan hệ project mà Maven nhận diện, chẳng hạn:

- Dependency giữa các project trong reactor.
- Plugin declaration/dependency trong một số trường hợp.
- Build extension.
- Thứ tự khai báo module khi không có quan hệ cần ưu tiên.

Ví dụ nếu `checkout-service` khai báo dependency vào artifact stub được tạo từ `pricing-service`, reactor cần có thông tin dependency phù hợp để sắp xếp provider trước consumer khi artifact đó được build trong cùng reactor. Tuy nhiên, attached artifacts có classifier và lifecycle riêng có thể làm cách resolve trong reactor phức tạp hơn; phải xác nhận plugin/package strategy thực tế thay vì giả định mọi classifier luôn sẵn ở thời điểm consumer cần.

**Không dùng thứ tự `<modules>` như cơ chế orchestration contract.** Nếu provider verification cần Pact được consumer publish lên Broker trước, đó là quan hệ giữa các bước CI và side effects bên ngoài, không nhất thiết là Maven project dependency.

### 6.1. Dependency graph minh họa

```mermaid
flowchart LR
    F[contract-test-support] --> P[pricing-service]
    F --> C[checkout-service]
    P -. "stub artifact nếu được resolve trong reactor" .-> C
```

Nếu hai application không có dependency compile/runtime trực tiếp, đừng tạo dependency giả chỉ để ép thứ tự. Hãy điều phối bằng CI stages, artifact repository hoặc một lifecycle/verification module được thiết kế rõ.

## 7. Quyết định contract source nằm ở đâu?

Có hai mô hình thường gặp, với trade-off khác nhau.

| Mô hình | Canonical contract source | Sinh provider tests/stubs ở đâu? | Khi phù hợp |
|---|---|---|---|
| SCC producer-owned | Trong provider module | Provider build | Producer sở hữu contract artifact, consumer cùng review yêu cầu |
| Contract module riêng | Module chuyên biệt hoặc artifact contract | Provider module consume contract artifact rồi sinh/verify | Nhiều ứng dụng cần dùng một contract package hoặc muốn version hóa độc lập |
| Pact consumer-generated | Consumer tests tạo pact, publish Broker | Consumer sinh/publish; provider verify pact từ Broker | Muốn consumer interaction là nguồn trực tiếp của pact và quản lý compatibility qua Broker |

Không nên tạo một module `contracts` chỉ để chứa DTO dùng chung rồi kết luận đã có contract testing. Java DTO dependency có thể khiến consumer và provider cùng compile với một model, che giấu sự khác biệt ở wire format. Contract testing cần xác minh serialization, HTTP/message behavior và những expectation mà consumer thật sự dùng.

### 7.1. SCC producer-owned trong Maven reactor

Cấu trúc:

```text
pricing-service/
  pom.xml
  src/main/java/...
  src/test/resources/contracts/
    checkout/create-quote.groovy
```

Provider module cấu hình Spring Cloud Contract Maven plugin để sinh provider tests và stubs. Consumer module dùng stub artifact đã phát hành hoặc được resolve theo workflow của tổ chức.

Ưu điểm: contract gần provider implementation; generated tests chạy ngay trong provider build; stub được phát hành cùng version có provenance.

Rủi ro: nếu producer thay đổi contract đơn phương, consumer có thể bị buộc theo interface mới. Governance cần consumer review/approval và contract chỉ nên chứa phần consumer thực sự cần.

### 7.2. Module contract riêng

Một module riêng có thể hữu ích nếu contract source được nhiều provider/application cùng consume, hoặc tổ chức cần version hóa contract artifact độc lập. Nhưng phải định nghĩa:

- Ai sở hữu canonical source?
- Artifact chứa source, schema, generated stubs hay test fixtures?
- Provider nào chịu trách nhiệm verify implementation?
- Consumer lấy version contract/stub nào?
- Breaking change được phát hành theo version nào?
- Có tránh được dependency cycle giữa contract module và applications không?

Một module contract nên chứa **giao diện công khai hoặc contract artifacts**, không nên trở thành thư viện domain model buộc các ứng dụng dùng chung class nội bộ.

## 8. Khai báo Spring Cloud Contract ở provider module

Ví dụ cấu hình định hướng trong `pricing-service/pom.xml`:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-contract-maven-plugin</artifactId>
            <version>${spring-cloud-contract.version}</version>
            <extensions>true</extensions>
            <configuration>
                <baseClassForTests>
                    com.example.pricing.BaseContractTest
                </baseClassForTests>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Đây là skeleton; cấu hình source directory, test framework, test mode, stub publication và lifecycle goals phụ thuộc SCC version và conventions của project. Dùng plugin version được quản lý ở parent hoặc pluginManagement; không để từng module resolve phiên bản khác nhau ngoài chủ đích.

Contract source thường được đặt trong thư mục test resources theo cấu hình plugin. Plugin có thể:

1. Đọc contract DSL.
2. Sinh provider-side tests.
3. Sinh stub mappings.
4. Đưa generated tests vào test compile/test lifecycle theo cấu hình.
5. Đóng gói/publish stubs theo plugin goals và build setup.

### 8.1. Base class là nơi chuẩn bị provider test target

Ví dụ:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract-test")
public abstract class BaseContractTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget() {
        RestAssured.baseURI = "http://localhost";
        RestAssured.port = port;
    }
}
```

Base class có thể cấu hình random port, test profile, fixture và security test setup. Cần đảm bảo generated tests gọi provider application qua ranh giới HTTP mà contract mô tả. Nếu base class mock chính controller/serializer cần kiểm chứng, test có thể không còn xác minh provider behavior thật.

### 8.2. Fixture và database thuộc provider module

Provider tests có thể cần dữ liệu xác định cho các scenario như SKU tồn tại, SKU không tồn tại hoặc giá hết hạn. Giữ fixture gần provider tests để tránh consumer phải biết database schema nội bộ.

Nếu fixture dùng module test support chung, module đó chỉ nên chứa helper độc lập và ổn định. Tránh đặt repository/entity của pricing vào một thư viện mà checkout phải phụ thuộc.

## 9. Consumer module dùng stub artifact mà không phụ thuộc implementation provider

`checkout-service` cần test client với stub của `pricing-service`. Với SCC, provider build có thể đóng gói stub artifact với classifier `stubs`. Consumer có thể resolve artifact từ Maven repository/local repository theo Stub Runner configuration.

Một dependency minh họa:

```xml
<dependency>
    <groupId>com.example.platform</groupId>
    <artifactId>pricing-service</artifactId>
    <version>${pricing-stubs.version}</version>
    <classifier>stubs</classifier>
    <scope>test</scope>
</dependency>
```

Cách khai báo chính xác phụ thuộc cách plugin publish stub artifact, groupId/artifactId/version và Stub Runner mode. Một số dự án cấu hình Stub Runner bằng coordinates thay vì khai báo trực tiếp dependency. Điều quan trọng là consumer chỉ dùng **stub artifact trong test scope**, không phụ thuộc provider executable classes hoặc internal domain classes.

### 9.1. Không nhầm dependency vào provider JAR với dependency vào stub JAR

Nếu checkout compile với `pricing-service.jar`, hai ứng dụng bị coupling ở mức Java implementation. Consumer có thể gọi class trực tiếp và không đi qua HTTP contract; điều này làm mất mục tiêu kiểm tra giao tiếp độc lập.

Stub artifact có vai trò khác: cung cấp HTTP stub mappings để client gửi request qua network-like boundary trong test.

### 9.2. Pin stub version

Trong release/CI, tránh `LATEST` hoặc `SNAPSHOT` trôi nếu nội dung có thể thay đổi giữa hai lần chạy. Ghi rõ stub version đã dùng, liên kết nó với provider build và contract source revision. Consumer tests phải có thể tái lập bằng đúng artifact đó.

## 10. Pact trong multi-module Maven: Broker là nơi trao đổi contract

Pact workflow không yêu cầu consumer và provider phải phụ thuộc Maven artifact của nhau.

Luồng phổ biến:

1. `checkout-service` chạy Pact consumer tests.
2. Pact files được sinh trong consumer build.
3. Consumer publish pact lên Pact Broker với immutable consumer application version và branch metadata.
4. `pricing-service` chạy provider verification, lấy pact phù hợp từ Broker.
5. Provider publish verification result với immutable provider application version.
6. CI dùng compatibility gate như `can-i-deploy` cho target environment.
7. Sau deployment thành công, ghi nhận đúng application version đã deploy.

Trong Maven reactor, hai module có thể nằm cùng root nhưng vẫn giữ độc lập. Consumer publish pact là một side effect của consumer pipeline; provider verification là một bước khác. Không nên chỉ dựa vào module ordering để đảm bảo consumer publish đã hoàn tất trước provider verification.

### 10.1. Version phải nhận diện application artifact

Ví dụ:

```text
checkout-service version: c-a1b2c3-build-104
pricing-service version:  p-d4e5f6-build-209
consumer branch: main
provider branch: main
```

Tên chỉ minh họa. Version cần theo policy của đội và map được tới artifact/image digest. Branch là metadata riêng, không thay application version. Retry publish cùng artifact có thể giữ version; rebuild ra artifact khác phải được định danh theo policy.

### 10.2. Provider verification không nên verify một pact bất kỳ

Provider selectors cần bao phủ consumer versions/branches đang được hỗ trợ và những pact mới cần kiểm tra. Một provider build pass Pact của checkout không chứng minh nó tương thích với invoicing hoặc các consumer khác.

Maven module chỉ là đơn vị build; compatibility matrix vẫn phải dựa trên consumer/provider versions và pact content trong Broker.

## 11. Maven lifecycle: compile, test, verify và publish

Maven lifecycle có các phase tiêu chuẩn như:

- `validate`: kiểm tra project/build configuration.
- `compile`: compile application source.
- `test`: chạy unit tests qua Surefire.
- `package`: đóng gói artifact.
- `integration-test`: chạy integration test setup qua plugin phù hợp.
- `verify`: kiểm tra kết quả/gates bổ sung trước install/deploy.
- `install`: đưa artifact vào local repository.
- `deploy`: publish artifact lên remote repository.

Plugin SCC có thể gắn goals vào lifecycle hoặc được gọi qua execution/configuration cụ thể. Pact integration cũng có thể dùng JUnit provider/consumer extensions, Maven plugin hoặc CI step. Không giả định mọi contract test mặc định chạy đúng phase `test`; cần xác nhận lifecycle binding của plugin/version.

### 11.1. Surefire và Failsafe

Một convention phổ biến:

| Plugin | Vai trò |
|---|---|
| Maven Surefire | Unit tests và test classes chạy ở phase test |
| Maven Failsafe | Integration tests thường qua integration-test và verify |

Provider verification cần Spring application, database hoặc external test resources có thể phù hợp với integration-test lifecycle. Nhưng nếu SCC plugin đã tích hợp generated tests vào Surefire/test lifecycle, không cấu hình Failsafe thêm một cách mù quáng khiến test chạy hai lần.

### 11.2. Profile không thay gate

Có thể có profile như `contract-tests` để bật các test tốn tài nguyên. Ví dụ:

```bash
mvn -Pcontract-tests -pl pricing-service -am verify
```

Profile giúp chọn cấu hình build, nhưng nếu release pipeline quên bật profile thì suite không chạy. Ghi rõ profile trong CI stage và kiểm tra report/test count.

## 12. Chạy chọn lọc module bằng Maven reactor flags

Một số lệnh thường dùng từ root aggregator:

```bash
# Build provider và các module mà provider phụ thuộc
mvn -pl pricing-service -am verify

# Build consumer và các module mà consumer phụ thuộc
mvn -pl checkout-service -am verify

# Build module cùng các module phụ thuộc vào nó
mvn -pl contract-test-support -amd verify

# Build toàn bộ reactor
mvn verify
```

Ý nghĩa:

- `-pl` chọn project/module.
- `-am` (also make) thêm các project mà module được chọn cần phụ thuộc.
- `-amd` (also make dependents) thêm các project phụ thuộc vào module được chọn.
- `-rf` có thể resume reactor từ project cụ thể sau khi xử lý lỗi, nhưng cần hiểu các module trước đó đã được build hay chưa.

Đường dẫn module cũng có thể được dùng với `-pl` nếu phù hợp với Maven version/cấu trúc project. Tên artifactId và path cần chính xác.

### 12.1. -am không tự chạy mọi consumer liên quan

`mvn -pl pricing-service -am verify` build provider và prerequisites của nó. Nó không tự thêm checkout chỉ vì checkout gọi pricing qua HTTP. Nếu muốn build dependents, `-amd` có thể giúp khi Maven nhận diện quan hệ dependency. Nhưng nếu contract interaction không được biểu diễn bằng Maven dependency, phải gọi consumer stage rõ ràng trong CI.

### 12.2. Không tạo dependency giả chỉ để -amd hoạt động

Thêm compile dependency từ checkout sang pricing application JAR chỉ để ép reactor build consumer có thể làm sai kiến trúc. Hãy dùng artifact stub/test dependency thật nếu đó là dependency có ý nghĩa; nếu không, điều phối CI stages bằng artifact/version references và explicit jobs.

## 13. Quản lý version giữa parent, applications và contract artifacts

Một reactor có thể dùng một version chung hoặc version độc lập cho từng module. Quyết định phụ thuộc release model:

- **Single-version monorepo:** các module phát hành cùng release version, đơn giản hóa dependency alignment.
- **Independent application versions:** pricing và checkout có version riêng, phù hợp service deploy độc lập.
- **Contract/stub artifact version riêng:** stub artifact có thể theo provider version hoặc version policy riêng, nhưng cần provenance rõ.

Maven CI-friendly versions có thể dùng properties như `revision` hoặc `changelist` trong POM theo cấu hình Maven hỗ trợ. Ví dụ minh họa:

```xml
<version>${revision}${changelist}</version>

<properties>
    <revision>1.4.0</revision>
    <changelist>-SNAPSHOT</changelist>
</properties>
```

Đây là ví dụ version interpolation; cần kiểm tra Maven version và cách publish/flatten POM để consumer resolve đúng version. Không dùng cùng một version mutable cho nhiều artifact content khác nhau mà không có quy tắc.

### 13.1. Dependency management cho Spring Boot và Spring Cloud

Spring Cloud Contract version cần tương thích với Spring Boot/Spring Cloud release train mà dự án dùng. Có thể import BOM phù hợp hoặc quản lý plugin/dependency versions ở parent. Pact JVM modules cũng cần pin cùng một version family phù hợp.

Không nâng riêng plugin mà bỏ qua generated test runtime dependency; có thể sinh code/test API không tương thích với runtime.

### 13.2. Parent version và application version không nhất thiết là deployment identity

Root parent POM có thể có version build chung, trong khi mỗi application module có version/deployment identity riêng. Nếu tổ chức phát hành độc lập, phải đảm bảo Broker nhận version của ứng dụng thực tế, không lấy parent version làm consumer/provider version một cách máy móc.

## 14. Tránh dependency cycle giữa contract và application modules

Một anti-pattern:

```mermaid
flowchart LR
    C[checkout-service] --> K[contracts]
    K --> P[pricing-service]
    P --> C
```

Cycle làm reactor không thể sắp xếp dependency graph hợp lệ và thường phản ánh contract module đang phụ thuộc implementation của provider, trong khi consumer lại phụ thuộc contract.

Thiết kế tốt hơn:

```mermaid
flowchart TD
    K[contract API/schema artifact] --> P[pricing-service provider]
    K --> C[checkout-service consumer]
    P -. "verify contract" .-> V[Provider verification]
    C -. "publish/consume pact" .-> B[Pact Broker]
```

Contract artifact nếu có phải độc lập với implementation. Với SCC producer-owned, có thể không cần module contracts riêng: provider chứa source và publish stubs; consumer chỉ lấy stub artifact. Với Pact, Broker là kênh trao đổi pact/evidence; không cần consumer compile phụ thuộc provider module.

### 14.1. Shared DTO không phải contract test

Nếu cả hai ứng dụng import cùng class `QuoteResponse`, compile có thể thành công dù Jackson configuration, field naming, null handling hoặc HTTP status khác kỳ vọng. DTO shared có thể là lựa chọn API design có chủ đích, nhưng không thay việc kiểm tra serialized request/response qua HTTP boundary.

### 14.2. Contract test support module nên nhỏ

Module helper dùng chung có thể chứa:

- Fixture builders không gắn với schema nội bộ của consumer.
- Test utilities cho WireMock/Testcontainers nếu nhiều module dùng.
- Shared test configuration ổn định.
- Assertions hoặc test data factories.

Không đặt provider repository/entity, consumer production client hoặc application service vào module support chỉ để tái sử dụng.

## 15. Tích hợp test suite theo module

Một chiến lược có thể phân chia:

| Module | Suite | Vai trò |
|---|---|---|
| `checkout-service` | Unit/Surefire | Consumer logic |
| `checkout-service` | Pact consumer tests | Sinh pact từ client interactions |
| `checkout-service` | SCC Stub Runner tests | Kiểm tra HTTP client với stub artifact |
| `pricing-service` | Unit/Surefire | Provider logic |
| `pricing-service` | SCC generated provider tests | Verify contract source |
| `pricing-service` | Pact provider verification | Verify pacts đã publish |
| Root/CI | Compatibility gate | Đối chiếu version/environment |

Không bắt buộc mọi module phải chạy mọi loại suite. Consumer module không cần chạy provider verification của chính provider khác nếu không sở hữu implementation. Mỗi test cần nằm gần code và trách nhiệm phù hợp.

### 15.1. Tách unit và integration tests

Có thể đặt unit tests trong `src/test/java` và integration/contract tests theo naming convention/plugin configuration, hoặc source set riêng nếu cần classpath. Surefire/Failsafe include/exclude phải rõ ràng để một test không bị chạy hai lần hoặc bị bỏ sót.

Nếu dùng SCC generated tests, xác nhận generated test sources được compile và chạy đúng phase theo plugin version. Không sửa trực tiếp generated source.

### 15.2. Report theo module

Maven Surefire/Failsafe tạo reports trong từng module dưới `target/surefire-reports` hoặc `target/failsafe-reports` theo plugin. CI cần thu thập reports từ tất cả module, không chỉ root. Khi build fail ở provider, report giúp phân biệt contract mismatch với Spring context/DB startup failure.

## 16. CI/CD: reactor build không thay deployment orchestration

Pipeline multi-module có thể được chia thành các stage:

```mermaid
flowchart TD
    A[Checkout monorepo] --> B[Build shared parent/support]
    B --> C[Consumer tests + publish Pact]
    B --> D[Provider SCC generated tests]
    C --> E[Provider Pact verification]
    D --> F[Publish verified stub artifact]
    E --> G[Compatibility gate]
    F --> H[Consumer Stub Runner tests]
    G --> I[Build/package candidate applications]
    H --> I
    I --> J[Deploy exact artifacts]
    J --> K[Record deployment versions]
```

Sơ đồ chỉ là một cách sắp xếp. Thực tế, consumer test và SCC provider tests có thể chạy song song nếu độc lập. Pact provider verification thường cần pact đã publish, nên phải chờ consumer publication stage. Compatibility gate cần version/deployment metadata hợp lệ.

### 16.1. Artifact promotion

Build ứng dụng một lần rồi promote cùng artifact qua môi trường. Không rebuild riêng staging và production nếu điều đó tạo binary khác mà vẫn dùng cùng application version. Lưu:

- Git commit.
- Module/application version.
- Artifact checksum/image digest.
- Pact content/version association.
- SCC stub artifact version.
- Provider verification result.
- Deployment environment và timestamp.

### 16.2. CI matrix theo module

Khi thay đổi chỉ ở `checkout-service`, có thể chạy checkout unit/consumer tests trước; khi thay đổi pricing controller/DTO/serialization, cần provider contract tests. Nhưng release gate vẫn phải xét mọi consumer/provider versions liên quan.

Maven reactor flags giúp chọn module dependency graph; CI change detection cần bổ sung mapping từ file paths tới contract suites. Không dùng path filtering để bỏ qua contract tests khi thay đổi shared parent, dependency BOM hoặc serializer có thể ảnh hưởng nhiều module.

## 17. Build song song và cô lập tài nguyên

Maven reactor hỗ trợ parallel build, ví dụ `-T 1C` hoặc số thread phù hợp. Tuy nhiên, contract tests có thể dùng chung:

- Database/schema test.
- Port cố định.
- Pact Broker test account.
- Stub Runner ports.
- Testcontainers resources.
- Shared fixture records.

Nếu hai module chạy song song và cùng dùng một resource, test có thể flaky. Cần random ports, database/schema riêng theo module/build, test data namespaced và token/namespace cô lập.

Không bật parallel chỉ vì build nhanh hơn trên lý thuyết. Đo thời gian và xác nhận test isolation trước. Cũng không tắt parallel toàn reactor nếu chỉ một suite có shared state; có thể điều chỉnh plugin/test fork cho suite đó.

## 18. Những lỗi thường gặp trong Maven multi-module contract testing

**Root POM có `<modules>` nhưng child không dùng parent như dự kiến.** Aggregation và inheritance là hai cơ chế riêng; kiểm tra parent coordinates/relativePath.

**Chỉ đổi thứ tự module trong POM để ép contract sequence.** Reactor có dependency sorting rules; publish Broker và deployment là side effects cần CI orchestration.

**Consumer phụ thuộc provider executable JAR.** Coupling vào implementation; dùng stub/contract artifact trong test scope hoặc Broker.

**Lệnh `mvn package` được coi là đủ.** Package không đảm bảo mọi verify/integration/contract gates đã chạy; chọn phase/gates phù hợp, thường có verify hoặc pipeline stages riêng.

**Lệnh `mvn -pl pricing-service -am verify` không chạy checkout tests.** Checkout không phải prerequisite dependency của pricing; gọi consumer stage hoặc `-amd` nếu có dependency graph hợp lệ.

**`dependencyManagement` được kỳ vọng tự thêm dependency.** Nó chỉ quản lý version/scope; child phải khai báo dependency thực tế.

**`pluginManagement` được kỳ vọng tự kích hoạt plugin.** Child cần activate plugin hoặc cấu hình extension/lifecycle phù hợp.

**SCC plugin version lệch generated test runtime.** Pin plugin/dependencies cùng release train và kiểm tra generated output.

**Stub artifact chưa được publish nhưng consumer cố resolve.** Thiết kế reactor/repository stage đúng; đừng giả định classifier artifact đã sẵn trước lifecycle goal sinh nó.

**Pact provider verification chạy trước consumer publish.** Đặt dependency giữa CI stages; Maven module ordering không thay Broker workflow.

**Pact result gắn sai application version.** Lấy immutable version từ artifact build đang verify, không dùng branch hoặc parent version tùy tiện.

**Contract module tạo cycle.** Giữ contract/schema artifact độc lập với implementation; tránh dependency ngược.

**Shared DTO làm tests xanh giả.** Kiểm tra wire payload thực qua HTTP boundary và client/provider serializers.

**SCC generated tests không chạy.** Xác nhận plugin generation, compile/test source wiring và reports.

**Chỉ thu report ở root.** Reports nằm trong từng child module; cấu hình CI artifact collection recursive.

## 19. Bài tập: tổ chức pricing và checkout trong một reactor

Một tổ chức có một repository:

- `pricing-service`: provider, dùng SCC để quản lý contract source và sinh stub.
- `checkout-service`: consumer, dùng Pact consumer tests cho một số interactions và SCC Stub Runner cho stub artifact.
- `contract-test-support`: fixture/test utilities nhỏ.
- Cả ba module dùng chung Java/Spring dependency versions.
- CI cần build chọn lọc theo module nhưng release phải kiểm tra compatibility.

### 19.1. Câu hỏi thiết kế

1. Root POM nên là aggregator, parent hay cả hai?
2. Module nào nên phụ thuộc compile vào contract-test-support?
3. Có nên để checkout compile dependency vào pricing-service không?
4. Contract source SCC nên đặt ở đâu nếu pricing là producer?
5. Consumer cần lấy stub artifact bằng cách nào?
6. Pact consumer publish và provider verification nên được điều phối ở đâu?
7. Khi chạy `mvn -pl pricing-service -am verify`, module checkout có tự chạy không?
8. Khi thay contract-test-support, nên dùng `-amd` trong trường hợp nào?
9. Parent nên quản lý Pact/SCC/Surefire versions ở đâu?
10. Release pipeline phải lưu metadata nào để truy vết deployment?

### 19.2. Hướng giải

| Câu hỏi | Hướng trả lời |
|---|---|
| Root POM | Có thể vừa aggregator vừa parent, packaging `pom` |
| Test support | Chỉ module thực sự dùng helper mới khai báo test-scope dependency |
| Checkout → pricing | Không compile dependency vào provider implementation; dùng stub/contract boundary |
| SCC contracts | Trong pricing provider module nếu theo producer-owned workflow |
| Stub artifact | Publish từ pricing build, consumer resolve/pin classifier/version theo plugin setup |
| Pact | Consumer stage publish pact; provider stage verify và publish result; CI dependency rõ |
| `-pl ... -am` | Build selected module và prerequisites, không tự thêm mọi consumer |
| `-amd` | Hữu ích khi module thay đổi có dependents thật trong reactor |
| Version management | Parent `dependencyManagement`, `pluginManagement` và properties/BOM |
| Provenance | Git SHA, module version, artifact digest, pact/stub versions, verification, deployment records |

Một lệnh minh họa cho toàn bộ build verification:

```bash
mvn -B -ntp verify
```

Và khi cần tập trung vào provider cùng prerequisites:

```bash
mvn -B -ntp -pl pricing-service -am verify
```

Consumer contract stage vẫn cần được gọi riêng nếu không nằm trong dependency graph của pricing. Không tạo dependency giả chỉ để mọi module xuất hiện trong một lệnh Maven.

## 20. Checklist trước khi đưa Maven reactor vào contract workflow

- [ ] Root aggregator có packaging `pom` và danh sách module đúng.
- [ ] Phân biệt aggregator với parent; child kế thừa parent theo coordinates chính xác.
- [ ] `dependencyManagement` quản lý versions, child khai báo dependencies thực tế.
- [ ] `pluginManagement` quản lý plugin configuration; plugin được activate đúng nơi.
- [ ] Java, Spring Boot, Spring Cloud Contract và Pact versions được pin tương thích.
- [ ] Mỗi application có artifact/module identity độc lập.
- [ ] Contract source ownership rõ: producer-owned, module riêng hoặc Pact Broker workflow.
- [ ] Consumer tham gia review contract nếu dùng SCC producer-owned.
- [ ] Không dùng shared DTO như bằng chứng contract compatibility.
- [ ] SCC plugin chạy trong provider module và generated tests được compile/execute đúng lifecycle.
- [ ] Stub artifacts được publish sau các gate cần thiết, có version/provenance rõ.
- [ ] Consumer dùng stub artifact trong test scope, không phụ thuộc provider implementation.
- [ ] Pact consumer publish và provider verification có CI ordering rõ ràng.
- [ ] Pact application versions là immutable và map tới đúng artifact.
- [ ] Maven reactor dependency graph không có cycle.
- [ ] Không dùng thứ tự `<modules>` thay cho orchestration của Broker/deployment.
- [ ] Hiểu đúng `-pl`, `-am`, `-amd`, `-rf`.
- [ ] Change detection không bỏ sót suites khi parent/BOM/shared serializer thay đổi.
- [ ] Surefire/Failsafe và SCC plugin không chạy trùng hoặc bỏ sót generated tests.
- [ ] Test reports được thu từ từng module.
- [ ] Parallel execution có database/port/fixture isolation.
- [ ] Release chạy đủ verify/contract/compatibility gates, không dừng ở package.
- [ ] Artifact được promote nhất quán giữa môi trường.
- [ ] Deployment records phản ánh đúng application versions đang chạy.

**Maven reactor giúp tổ chức và build nhiều module Java/Spring theo dependency graph; contract testing giúp chứng minh các ứng dụng độc lập vẫn giao tiếp theo thỏa thuận.** Khi parent/aggregator, module boundaries, contract ownership, plugin lifecycle và CI stages được phân định rõ, một repository có thể chứa nhiều application mà vẫn giữ được version độc lập và bằng chứng compatibility. Không nên biến Maven dependency thành liên kết implementation giữa consumer và provider; hãy dùng Pact Broker hoặc SCC stub/contract artifacts ở đúng ranh giới, rồi điều phối verification và deployment bằng version có thể truy vết.
