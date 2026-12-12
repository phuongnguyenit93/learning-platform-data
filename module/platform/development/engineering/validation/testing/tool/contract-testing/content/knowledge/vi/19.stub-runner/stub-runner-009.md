# Ghim phiên bản stub và nguy cơ dùng phiên bản mới nhất

Trong kiểm thử tích hợp giữa các service Java/Spring, consumer thường cần mô phỏng provider để kiểm tra HTTP client mà không phải khởi động toàn bộ hệ thống. Spring Cloud Contract Stub Runner giải quyết việc này bằng cách tìm và chạy stub artifact do provider tạo ra. Consumer gửi request tới stub server, rồi xác minh method, URL, query, headers, body và cách xử lý response.

Vấn đề xuất hiện khi consumer không ghim phiên bản stub rõ ràng mà dùng selector động như **+** hoặc một quy tắc “latest”. Cùng một commit consumer có thể chạy với stub version khác nhau ở hai lần build. Test có thể xanh hôm nay và đỏ ngày mai dù source consumer không đổi; hoặc tệ hơn, một stub mới làm test xanh nhưng provider version đang deploy ở môi trường đích vẫn chưa hỗ trợ contract mới.

**Ghim phiên bản stub là một phần của khả năng tái lập và độ tin cậy của contract tests.** Consumer test cần biết chính xác artifact nào đã được resolve, từ repository nào và được tạo từ provider build nào. “Phiên bản mới nhất” là một lựa chọn phân giải phụ thuộc metadata và trạng thái repository tại thời điểm chạy, không phải một định danh bất biến.

Bài học thuộc chương **Stub Runner**, trong phạm vi tự động hóa kiểm thử hợp đồng bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm ở đây là Spring Cloud Contract Stub Runner: cách định danh stub artifact, chọn chế độ CLASSPATH/LOCAL/REMOTE, ghim version chính xác, hiểu rủi ro của dynamic version và thiết kế CI/CD để consumer luôn kiểm tra với đúng stub. Cuối bài cũng phân biệt rõ Stub Runner với Pact Broker để không áp dụng nhầm cơ chế version selection giữa hai công cụ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích stub artifact là gì và vì sao nó có version riêng gắn với provider build.
2. Đọc tọa độ artifact gồm group, artifact, version, classifier và port.
3. Cấu hình Stub Runner bằng annotation hoặc application properties.
4. Phân biệt chế độ CLASSPATH, LOCAL và REMOTE.
5. Ghim một version chính xác thay vì phụ thuộc selector động.
6. Giải thích vì sao **+**, snapshot hoặc latest selector có thể làm test thay đổi giữa các lần chạy.
7. Thiết kế versioning và publishing để stub artifact có provenance rõ ràng.
8. Quản lý cache, repository metadata và dependency locking.
9. Điều tra lỗi resolve sai version, stale artifact hoặc artifact không tồn tại.
10. Tổ chức CI/CD để consumer test, provider verification và deployment compatibility dùng đúng evidence.
11. Phân biệt Stub Runner artifact resolution với Pact Broker version selectors.
12. Thiết lập guardrails để không phát hành dựa trên một stub chưa được provider verify.

## 2. Stub artifact nằm ở đâu trong contract testing?

Giả sử **catalog-service** cung cấp API tra cứu sản phẩm và **order-service** gọi API đó. Provider team viết Spring Cloud Contract DSL mô tả request/response. Plugin của provider có thể sinh provider tests và stub mappings. Stub artifact được đóng gói để consumer test tải về và chạy như một HTTP server mô phỏng.

~~~mermaid
flowchart TD
    A["Provider contract DSL"]
    B["Spring Cloud Contract plugin"]
    C["Generated provider tests"]
    D["Stub mappings"]
    E["Stub artifact: catalog-service version"]
    F["Artifact repository"]
    G["Order consumer test"]
    H["Stub Runner"]
    I["Local HTTP stub server"]

    A --> B
    B --> C
    B --> D
    D --> E
    E --> F
    F --> H
    G --> H
    H --> I
    G --> I
~~~

Có hai nhánh bằng chứng khác nhau:

- **Provider verification:** generated tests chạy trên implementation catalog thật trong test environment. Kết quả cho biết provider build đó có đáp ứng contract được chọn hay không.
- **Consumer stub test:** order client gọi stub được sinh từ contract. Kết quả cho biết client tạo request và xử lý response mẫu phù hợp với stub.

Consumer test không tự chứng minh provider version đã deploy có behavior đó. Stub artifact có thể tồn tại và chạy tốt ngay cả khi provider chưa triển khai endpoint, hoặc provider đang chạy ở production là version cũ hơn.

### Vì sao version stub quan trọng?

Một stub artifact là một đầu vào của consumer test. Nếu đầu vào thay đổi mà không có thay đổi source consumer, kết quả test có thể thay đổi. Do đó, test report cần ghi được:

- Consumer build/version.
- Provider stub group/artifact/version/classifier.
- Repository hoặc mode dùng để resolve.
- Contract/provider build đã tạo artifact.
- Kết quả provider verification liên quan, nếu policy yêu cầu.

## 3. Cấu trúc tọa độ stub artifact

Stub Runner thường nhận danh sách stub IDs. Dạng tọa độ phổ biến:

~~~text
groupId:artifactId:version:classifier:port
~~~

Ví dụ:

~~~text
com.example:catalog-service:2.4.1:stubs:0
~~~

Ý nghĩa:

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| groupId | com.example | Namespace artifact |
| artifactId | catalog-service | Tên provider artifact |
| version | 2.4.1 | Phiên bản cụ thể của stub artifact |
| classifier | stubs | Phân biệt stub artifact với application JAR |
| port | 0 | Cấu hình cổng theo cú pháp/behavior Stub Runner đang dùng |

Cú pháp ID cho phép các thành phần tùy chọn theo phiên bản Stub Runner; hãy dùng format được tài liệu của release đang áp dụng hỗ trợ. Nếu bỏ classifier, Stub Runner có default phù hợp với cấu hình plugin; tuy nhiên khai báo tường minh **stubs** giúp reviewer hiểu artifact được lấy là stub classifier.

Port có thể được cấu hình hoặc cấp theo port range của Stub Runner. Đừng mặc định rằng số port trong ví dụ có thể được copy nguyên cho mọi test. Nếu test cần port động, dùng cơ chế Stub Finder/Stub Runner cung cấp để truy xuất URL/port thực, không hard-code endpoint của stub.

### Version là định danh của artifact, không phải “độ mới” chung chung

**2.4.1** là một version cụ thể. **+** là selector động trong ngữ cảnh Stub Runner hỗ trợ dynamic version. Hai cách này có tính chất khác nhau:

- Exact version chỉ ra artifact mà consumer yêu cầu.
- Dynamic selector để resolver lựa chọn một version theo metadata và repository state.
- Snapshot có thể được cập nhật dưới cùng tên version logic, tùy repository policy.
- “Stub mới nhất” không chứng minh provider đã deploy version mới đó.

## 4. Ghim version chính xác trong Stub Runner

Một cấu hình consumer test có thể dùng annotation:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:catalog-service:2.4.1:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CatalogClientContractTest {

    // Consumer HTTP client tests.
}
~~~

Đây là ví dụ minh họa; package imports, Spring Boot setup, repository root và plugin versions cần tương thích với dependency của dự án. Điểm quan trọng là version **2.4.1** được ghi rõ, thay vì **+**.

Một cấu hình tương tự có thể đặt trong properties:

~~~yaml
stubrunner:
  ids:
    - "com.example:catalog-service:2.4.1:stubs"
  stubs-mode: REMOTE
~~~

Cấu hình annotation hoặc property nào được chọn phụ thuộc cách project tổ chức test. Không nên khai báo một version trong annotation rồi override bằng property/profile khác mà không biết precedence. Hãy có một nguồn cấu hình rõ cho mỗi test suite.

### Khi nào exact pin là lựa chọn đúng?

- CI pull request cần tái lập cùng một đầu vào.
- Regression suite phải so sánh kết quả giữa các commit consumer.
- Release branch cần kiểm tra với contract version đã được duyệt.
- Một consumer được hỗ trợ trong production cần xác minh behavior tương ứng với provider version được chọn.
- Điều tra incident cần tái tạo chính xác stub đã được dùng trong lần build cũ.

Exact pin không có nghĩa là không bao giờ nâng stub. Nó có nghĩa việc nâng version là một thay đổi có chủ đích, có review và có test evidence.

## 5. Stub Runner resolution modes

Spring Cloud Contract Stub Runner hỗ trợ các chế độ resolve phổ biến:

| Mode | Nguồn stub | Trường hợp sử dụng |
|---|---|---|
| CLASSPATH | Stub mappings có sẵn trên classpath | Test dùng stub artifact đã được thêm vào test runtime |
| LOCAL | Local Maven repository | Developer đã publish/install stub vào local repository |
| REMOTE | Artifact repository từ xa | CI hoặc môi trường cần tải artifact theo tọa độ |

### 5.1. CLASSPATH

Dùng khi stub artifact đã có trên test classpath. Ví dụ project consumer có test dependency tới artifact chứa stubs:

~~~kotlin
dependencies {
    testImplementation(
        "com.example:catalog-service:2.4.1:stubs"
    )
    testImplementation(
        "org.springframework.cloud:spring-cloud-starter-contract-stub-runner"
    )
}
~~~

Cách khai báo classifier trong dependency notation cần khớp Gradle/Maven và repository publishing của project. Stub Runner tìm mappings trên classpath; không có bước resolve latest từ remote repository trong luồng này. Tuy nhiên, dependency graph vẫn phải pin version và lock dependency nếu muốn build tái lập.

### 5.2. LOCAL

Mode LOCAL tìm stub artifact trong local Maven repository, thường là repository mà Maven hoặc Gradle publish-to-local đã cài artifact. Cách này thuận tiện cho phát triển:

1. Provider sinh stubs.
2. Provider publish artifact vào local Maven repository.
3. Consumer test chạy Stub Runner ở LOCAL mode.
4. Developer có thể kiểm tra contract mà không upload lên remote repository.

Nhược điểm: local repository có thể chứa artifact cũ hoặc snapshot được cập nhật từ lần chạy trước. Nếu provider chưa publish lại sau khi sửa DSL, consumer có thể test với stub stale. Ghi rõ tọa độ version và kiểm tra provenance thay vì cho rằng local artifact là output mới nhất.

### 5.3. REMOTE

Mode REMOTE tải stub artifact từ repository được cấu hình, ví dụ Maven repository nội bộ. Đây là lựa chọn thường phù hợp CI:

- Artifact được publish theo version.
- Consumer test resolve đúng tọa độ đã khai báo.
- Repository có thể quản lý quyền truy cập và retention.
- Build report có thể ghi version artifact đã tải.

Remote mode không tự làm version bất biến. Nếu consumer khai báo dynamic version, repository metadata hoặc snapshot metadata vẫn có thể làm version được chọn thay đổi. Exact pin và immutable publishing vẫn cần thiết.

## 6. Dynamic version và nguy cơ “latest”

Một cấu hình như:

~~~java
@AutoConfigureStubRunner(
    ids = "com.example:catalog-service:+:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
~~~

yêu cầu resolver chọn version phù hợp với dynamic selector **+** theo khả năng của Stub Runner/repository resolver. Trong thực tế, nhiều nhóm dùng dạng này để lấy version mới nhất có sẵn.

Đây là tiện ích cho thử nghiệm hoặc nhánh phát triển, nhưng có rủi ro cho regression và release:

- Provider publish version mới, consumer build sau tự động nhận stub mới.
- Cùng một consumer commit có thể nhận stub khác ở lần chạy kế tiếp.
- Một branch feature có thể publish stub chưa ổn định và ảnh hưởng branch khác.
- Cache/repository metadata có thể khiến hai máy resolve khác nhau hoặc không thấy version mới cùng thời điểm.
- “Stub mới nhất” có thể chưa được provider verification hoặc chưa deploy.
- Nếu artifact repository giữ nhiều version, resolver có thể chọn version mới nhất theo metadata/version ordering, không nhất thiết là version nhóm đang muốn dùng.

**Dynamic resolution làm đầu vào test phụ thuộc trạng thái repository tại thời điểm chạy.** Nó giảm công sức cập nhật cấu hình nhưng làm yếu khả năng tái lập.

### Đừng nhầm + với mọi cú pháp latest

Một số hệ thống build hỗ trợ version ranges, latest.release, latest.integration hoặc dynamic selectors theo quy tắc riêng. Stub Runner ID parser và Maven artifact resolver có thể có tập cú pháp khác nhau. Không suy ra mọi cú pháp Gradle/Maven dynamic version đều được chấp nhận trong trường **ids**.

Hãy dùng đúng selector được tài liệu Stub Runner của phiên bản dự án hỗ trợ. Nếu không chắc, exact pin là lựa chọn rõ ràng nhất.

## 7. Tại sao latest làm test không tái lập?

Giả sử order-service commit **a1b2c3** chạy vào sáng thứ Hai và resolve catalog stub **2.4.1**. Chiều thứ Hai provider publish **2.5.0**, thay đổi response field **available** thành **stockAvailable**. Consumer source không thay đổi.

~~~mermaid
sequenceDiagram
    participant C as Consumer build
    participant R as Artifact repository
    participant P as Provider team

    C->>R: Resolve catalog-service:+
    R-->>C: 2.4.1
    Note over C: Consumer tests PASS

    P->>R: Publish catalog-service 2.5.0
    C->>R: Resolve catalog-service:+ (rerun same commit)
    R-->>C: 2.5.0
    Note over C: Consumer tests may FAIL
~~~

Kết quả:

- Lần đầu: test PASS.
- Lần sau cùng source commit: test FAIL.
- Diff consumer: không có.
- Đầu vào thay đổi: stub version.

Điều này không nhất thiết có nghĩa một trong hai lần test sai. Có thể contract mới thật sự không tương thích. Nhưng nếu không ghi version resolved, khó tái tạo và phân tích nguyên nhân.

Trường hợp nguy hiểm hơn: stub version mới mô tả API mà server thực chưa deploy. Consumer test PASS với stub mới, rồi consumer deploy trước provider và production trả 404 hoặc schema cũ. Test đã kiểm tra một **tương lai dự kiến**, không kiểm tra trạng thái provider đang phục vụ.

## 8. Semantic versioning không thay thế pinning

Nhóm có thể đặt version:

- **2.4.1**: patch release.
- **2.5.0**: minor release.
- **3.0.0**: major release.

SemVer hữu ích nếu provider tuân thủ quy tắc tương thích. Nhưng consumer dùng **+** vẫn có thể nhận bất kỳ version mới nào mà repository resolver lựa chọn. SemVer không làm cho dynamic selection trở nên tái lập.

Ngay cả patch version cũng có thể chứa lỗi tương thích nếu release process không kiểm soát. Ngược lại, một version major mới có thể giữ API cũ trong thời gian migration. Consumer nên pin artifact cụ thể đã được kiểm tra, sau đó nâng version qua PR có chủ đích.

### Version artifact nên phản ánh provider build

Một stub artifact cần ánh xạ được về:

- Provider source commit.
- Provider artifact version.
- Contract source version/commit.
- Build pipeline/run.
- Kết quả generated provider tests.
- Thời điểm publish và repository.

Nếu hai build khác nhau publish nội dung khác nhau dưới cùng version immutable, provenance bị phá vỡ. Repository nên từ chối redeploy/rewrite release artifact đã publish.

## 9. Snapshot và version mutable

Một tọa độ **2.5.0-SNAPSHOT** có thể trỏ đến nội dung khác qua các lần publish. Maven snapshot repository thường dùng metadata để ánh xạ snapshot version logic tới timestamped artifact. Vì vậy:

- Cùng tên **-SNAPSHOT** không nhất thiết là cùng bytes.
- Cache có thể giữ một snapshot cũ.
- Remote metadata có thể cập nhật sau khi consumer build đã resolve.
- Hai CI job đồng thời có thể resolve snapshot khác nhau tùy thời điểm publish.

Snapshot hữu ích cho tích hợp liên tục trên branch phát triển, nhưng không nên là bằng chứng duy nhất cho release regression hoặc production compatibility.

### Chiến lược an toàn hơn

- Với feature branch: publish version unique theo build ID hoặc commit identity.
- Với integration branch: có thể dùng snapshot nếu chấp nhận tính mutable và report rõ timestamp/resolved version.
- Với release: publish version bất biến, không overwrite.
- Với consumer regression: pin exact version đã được phê duyệt.
- Với incident reproduction: lưu resolved coordinates và checksum/provenance của artifact.

## 10. Cấu hình Stub Runner cho consumer test

Một ví dụ đầy đủ hơn:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:catalog-service:2.4.1:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE,
    repositoryRoot = "https://artifacts.example.test/maven"
)
class CatalogClientTest {

    @Autowired
    StubFinder stubFinder;

    @Autowired
    CatalogClient catalogClient;

    @Test
    void readsProductFromPinnedStub() {
        URL stubUrl =
            stubFinder.findStubUrl("com.example", "catalog-service");

        catalogClient.setBaseUrl(stubUrl.toString());

        Product product = catalogClient.findById("KB-42");

        assertEquals("KB-42", product.id());
    }
}
~~~

Đây là ví dụ khái niệm; cách cấu hình base URL cho client, lifecycle bean và **repositoryRoot** phụ thuộc phiên bản và ứng dụng. Trong code production, không nhất thiết có setter; có thể inject URI qua Spring test properties hoặc một cấu hình client được tạo riêng cho test.

Các điểm cần lưu ý:

- **ids** ghim chính xác provider stub version **2.4.1**.
- **stubsMode=REMOTE** chọn remote repository resolution.
- **repositoryRoot** chỉ tới repository chứa artifact.
- **StubFinder** cho phép tìm URL của stub được khởi chạy; không giả định port cố định.
- Test gọi **CatalogClient** thật, không gọi stub mapping bằng helper thay thế client.
- Không đưa credential repository vào source; dùng CI secret hoặc credential provider.

### Không hard-code stub port

Nếu nhiều stubs chạy đồng thời, mỗi stub có thể được cấp port theo cấu hình runner. Lấy URL qua Stub Finder hoặc port injection được hỗ trợ. Hard-code **localhost:8080** có thể gọi nhầm application hoặc stub khác, nhất là khi JUnit/Gradle chạy song song.

## 11. Cấu hình bằng application properties

Có thể đặt cấu hình trong test profile:

~~~yaml
stubrunner:
  ids:
    - "com.example:catalog-service:2.4.1:stubs"
  stubs-mode: REMOTE
  repository-root: "https://artifacts.example.test/maven"
~~~

Tên property và binding cần đối chiếu release Stub Runner đang dùng. Spring Boot relaxed binding thường hỗ trợ kebab-case cho properties, nhưng không nên trộn nhiều nguồn cấu hình có giá trị khác nhau.

Một pattern dễ review:

- Default test config chứa exact stub version.
- Feature branch update version bằng thay đổi file cấu hình rõ ràng.
- CI có thể inject repository credentials/URL theo environment.
- Release profile không override version bằng dynamic selector.
- Build report in ra resolved coordinates.

Tránh khai báo **+** ở một file rồi exact version ở file khác mà không biết profile nào được kích hoạt. Đó là nguyên nhân phổ biến khiến local và CI chạy với stub khác nhau.

## 12. Ghim version trong Gradle dependency graph

Nếu stubs được đưa vào classpath như dependency, Gradle có thể quản lý chúng như dependency bình thường:

~~~kotlin
dependencies {
    testImplementation(
        "com.example:catalog-service:2.4.1:stubs"
    )
    testImplementation(
        "org.springframework.cloud:spring-cloud-starter-contract-stub-runner"
    )
}
~~~

Trong ví dụ này, stub artifact được resolve qua Gradle dependency resolution. Nếu dùng Stub Runner REMOTE mode, Stub Runner có thể tự resolve IDs theo repository config. Chọn một cơ chế rõ ràng cho mỗi test setup; đừng vừa thêm stub artifact vào classpath vừa yêu cầu Stub Runner resolve một version khác mà không có lý do.

### Dependency locking

Gradle dependency locking có thể ghi lại resolved dependency versions cho configurations được bật locking. Nó hữu ích khi dependency graph có version constraints/dynamic selectors. Nhưng:

- Locking chỉ có hiệu lực cho configurations được cấu hình và lock state được commit.
- Lock file không tự khóa artifact bytes nếu repository cho phép overwrite cùng version.
- Stub Runner tự resolve artifact theo **ids** có thể có đường resolution riêng với Gradle configuration.
- Cần kiểm tra chính xác stub artifact có nằm trong dependency graph được lock hay không.

Exact version trong Stub Runner ID là tín hiệu rõ hơn so với trông chờ một lock file không bao phủ resolver của nó.

## 13. Maven dependency management và stub resolution

Nếu dùng Maven, quản lý dependency versions bằng parent/BOM hoặc properties có thể giúp đồng bộ Stub Runner library và các test dependencies. Nhưng version của **provider stub artifact** vẫn phải được khai báo rõ trong ID hoặc dependency coordinates.

Ví dụ khái niệm:

~~~xml
<properties>
    <catalog.stub.version>2.4.1</catalog.stub.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-contract-stub-runner</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Sau đó consumer test config có thể dùng version property trong ID nếu cách binding của dự án hỗ trợ; nếu không, tạo test profile có giá trị cụ thể. Không đặt version provider stub trong **dependencyManagement** rồi giả định Stub Runner annotation tự đọc property Maven. Maven dependency management và Stub Runner **ids** là hai cơ chế cấu hình khác nhau.

### Parent POM/BOM

BOM có thể quản lý version của Spring Cloud Contract dependencies/plugin theo release train. Nó không tự động quyết định provider stub version cần được consumer kiểm tra. Hãy quản lý hai nhóm riêng:

- Version của toolchain (Stub Runner library/plugin).
- Version của provider stub artifact.

## 14. Publish stub artifact có provenance

Provider project tạo stubs từ contract DSL. Một quy trình publish nên đảm bảo:

1. Checkout commit provider cụ thể.
2. Generate provider tests và stubs từ contracts trong commit đó.
3. Chạy provider verification tests.
4. Thu thập report, bao gồm skipped/ignored/in-progress counts.
5. Publish stub artifact với version bất biến.
6. Lưu commit SHA, build URL, provider version và contract source identity.
7. Không overwrite release version đã publish.
8. Thông báo hoặc ghi artifact coordinates để consumer update có chủ đích.

Một artifact repository có thể lưu stub classifier bên cạnh provider artifact. Ví dụ:

~~~text
com.example:catalog-service:2.4.1:jar
com.example:catalog-service:2.4.1:stubs
~~~

Đây là cách biểu diễn tọa độ classifier theo Maven artifact model; định dạng packaging và publishing thực tế phụ thuộc plugin. Consumer cần lấy classifier **stubs**, không phải application JAR.

### Không publish stubs như thể provider đã verified khi tests chưa chạy

Một số contract có thể là **inProgress** hoặc ignored; plugin behavior có thể tạo stub trong khi provider test không được sinh/chạy như bình thường. Vì vậy publish artifact cần kèm status/provenance:

- Có provider tests được sinh không?
- Có bao nhiêu test thực sự chạy?
- Có test skipped/ignored không?
- Có contract in-progress không?
- Provider verification có PASS cho version đó không?

Stub artifact là một gói mô phỏng, không phải chứng nhận deployment.

## 15. Local development: tránh stale stubs

Một lỗi thường gặp:

1. Developer sửa contract DSL trong catalog.
2. Chạy consumer test ở order.
3. Stub Runner LOCAL resolve artifact cũ từ local Maven repository.
4. Consumer test fail vì stub không chứa thay đổi mới.
5. Developer sửa consumer code theo stub cũ hoặc thêm workaround.
6. Thực tế, provider chưa publish stub mới vào local repository.

Cách điều tra:

- Kiểm tra tọa độ group/artifact/version/classifier.
- Xác nhận mode đang là LOCAL, CLASSPATH hay REMOTE.
- Xác nhận timestamp và checksum của artifact local.
- Xác nhận provider generation/publishing task vừa chạy.
- Xác nhận consumer đang resolve đúng version.
- Xóa cache/local artifact chỉ khi đã xác định đúng artifact stale; đừng xóa toàn bộ repository như một phản xạ.

### Một workflow local có chủ đích

~~~text
1. Sửa contract source ở catalog-service.
2. Chạy provider generation và provider verification.
3. Publish stubs vào local Maven repository với version dev rõ.
4. Cập nhật stub version trong order-service test config.
5. Chạy consumer Stub Runner tests.
6. Commit version/config change nếu contract được chấp thuận.
~~~

Nếu dùng dynamic **+** cho local exploration, ghi rõ đây là shortcut; trước khi merge, đổi về exact version hoặc một version unique được xác định trong PR.

## 16. CI: không để latest thay đổi đầu vào âm thầm

Một pipeline consumer có thể:

1. Checkout consumer commit.
2. Đọc exact stub coordinates từ cấu hình.
3. Resolve stub artifact từ remote repository.
4. Ghi resolved coordinate và artifact provenance vào report.
5. Chạy consumer tests.
6. Upload report và test artifact.
7. Chạy compatibility gate với provider/deployed versions theo policy.

~~~mermaid
flowchart TD
    A["Consumer commit"]
    B["Read pinned stub coordinates"]
    C["Resolve immutable artifact"]
    D["Record coordinate and provenance"]
    E["Run Stub Runner tests"]
    F{"Tests PASS?"}
    G["Continue compatibility/deploy gate"]
    X["Fail and investigate"]

    A --> B --> C --> D --> E --> F
    F -->|"Yes"| G
    F -->|"No"| X
~~~

Trong provider pipeline:

- Generate stubs từ contract source của provider commit.
- Chạy generated provider tests.
- Publish provider verification evidence.
- Publish immutable stub artifact.
- Chỉ công bố version để consumer nâng cấp sau khi có kết quả theo policy.

### Vì sao không dùng latest trong CI release?

Một release build cần đầu vào có thể tái lập. Nếu CI resolve **+**, cùng commit có thể nhận artifact mới chỉ vì một team khác vừa publish. Điều đó làm:

- Regression result khó so sánh.
- Bisect khó xác định commit gây lỗi.
- Build cache có thể giữ output không khớp metadata hiện tại.
- Release audit không biết artifact nào đã được kiểm thử.
- Một stub mới chưa verify có thể lọt vào consumer tests.

Có thể dùng dynamic selector trong một job “compatibility against newest provider stub” riêng để phát hiện thay đổi sớm. Nhưng không thay thế suite release dùng exact pin.

## 17. Latest stub không có nghĩa provider mới nhất đã deploy

Giả sử catalog publish stub version **2.5.0** sau khi merge code mới. Consumer resolve **+** và test PASS. Nhưng production catalog vẫn chạy **2.4.1**.

Có ba version cần phân biệt:

- **Stub artifact version** được consumer test resolve.
- **Provider application version** được build và deploy.
- **Provider version đang chạy tại environment** (deployment state).

Chúng có thể cùng một số version nhưng không nên giả định luôn đồng nhất. Một artifact có thể được publish trước deployment; deployment có thể rollback; stub artifact có thể được tái sử dụng trong consumer test dù provider version chưa được rollout.

Vì vậy:

- Stub Runner test bảo vệ client với một stub contract.
- Provider verification bảo vệ implementation build.
- Deployment record cho biết version nào đang chạy.
- Compatibility gate cần so sánh provider candidate với consumer versions đang deployed/released.

Không suy ra production readiness chỉ từ việc Stub Runner đã tải được version mới nhất.

## 18. Nâng stub version như một thay đổi có review

Khi update từ **2.4.1** lên **2.5.0**, PR consumer nên thể hiện rõ:

- Tọa độ cũ và mới.
- Provider commit/build tạo stub mới.
- Thay đổi request/response contract có ảnh hưởng consumer không.
- Consumer client có cần sửa không.
- Test report với stub mới.
- Provider verification result hoặc link tới evidence.
- Release/deployment order dự kiến nếu có breaking change.

Một bảng thay đổi:

| Thành phần | Trước | Sau |
|---|---|---|
| Stub coordinate | catalog-service:2.4.1:stubs | catalog-service:2.5.0:stubs |
| Provider build | commit cũ | commit mới |
| Request contract | GET /api/products/{id} | giữ nguyên |
| Response | available: boolean | thêm field optional stockLabel |
| Consumer behavior | đọc available | tiếp tục bỏ qua field mới |
| Decision | Pin 2.4.1 | Có thể nâng sau verification |

Nếu provider đổi field bắt buộc hoặc xóa field consumer đang đọc, việc nâng version cần consumer code change hoặc migration. Đừng dùng **+** để buộc consumer tự nhận breaking stub.

## 19. Stub version selector và branch strategy

Một monorepo hoặc multi-branch workflow có thể có:

- Main branch provider.
- Feature branch provider.
- Release branch provider.
- Hotfix branch provider.
- Nhiều consumer branches.

Nếu mọi consumer đều resolve **+** từ một repository chung, feature branch publish stub mới có thể làm thay đổi test của release branch. Một chiến lược tốt:

- Dùng version unique cho build branch.
- Không publish mọi provisional stub vào cùng một coordinate/version.
- Tách repository hoặc namespace cho snapshots nếu cần.
- Release branch pin release stub version.
- Main branch cập nhật exact version sau khi contract được review.
- Compatibility job riêng kiểm tra với candidate mới nhất.

Dynamic selector có thể tiện trong một branch tích hợp, nhưng cần cô lập metadata và repository để không làm các branch khác thay đổi đầu vào.

## 20. CLASSPATH mode: pin dependency, không chỉ pin ID

Trong CLASSPATH mode, Stub Runner lấy mappings từ classpath. Nếu consumer dependency graph có nhiều stub artifacts cùng artifactId và version khác nhau, cần biết artifact nào thực sự được đưa vào runtime classpath.

Ví dụ:

~~~kotlin
dependencies {
    testImplementation(
        "com.example:catalog-service:2.4.1:stubs"
    )
}
~~~

Những rủi ro:

- Transitive dependency kéo theo stub artifact khác.
- Hai version của cùng provider stub xuất hiện do dependency conflict.
- Classpath order ảnh hưởng resource discovery trong một số cấu hình.
- Local build dùng dependency cache khác CI.
- Consumer test không ghi rõ stub version được dùng.

Dùng dependencyInsight hoặc dependency report của build tool khi điều tra dependency resolution; kiểm tra resource/classpath thực tế nếu có xung đột. Không assume version ghi trong build file luôn là version cuối cùng nếu conflict resolution/constraints có thể thay đổi nó.

## 21. LOCAL mode: repository local không phải nguồn sự thật dùng chung

Local Maven repository có thể chứa:

- Release artifacts đã install.
- Snapshot artifacts được ghi đè.
- Stub artifacts từ branch cũ.
- Artifact cùng version được tạo từ source chưa commit.
- Nhiều version khác nhau của cùng provider.

Điều này tốt cho tốc độ local nhưng không phù hợp làm nguồn evidence release. Một developer có thể test với stub chưa được publish cho team, trong khi CI không có artifact đó.

Quy tắc:

- Local development có thể dùng LOCAL mode.
- Ghi rõ version và nguồn artifact.
- Không dựa vào local repo để kết luận CI/production tương thích.
- Publish artifact lên repository chia sẻ trước khi consumer PR phụ thuộc.
- Release build dùng artifact bất biến từ repository được quản trị.

## 22. REMOTE mode: kiểm soát repository và cache

REMOTE mode cần repository resolution rõ:

- URL repository.
- Credentials.
- Release/snapshot policy.
- Artifact retention.
- Metadata consistency.
- Proxy/network availability.
- Cache policy.

Nếu resolve **+**, metadata cache có thể ảnh hưởng thời điểm nhận version mới. Nếu resolve exact version nhưng repository cho phép overwrite cùng version, pin vẫn không bảo đảm bytes bất biến. Hai điều kiện phải cùng có:

1. Exact coordinate.
2. Immutable artifact publishing.

Không đưa credential vào annotation hoặc source code. Dùng secret store và repository credentials mechanism của build/runtime. Không log token khi bật debug resolution.

### Offline mode

Offline mode có thể khiến Stub Runner dùng artifact đã cache hoặc fail nếu artifact chưa có. Nó không đảm bảo artifact cache là version mới nhất hay đúng version được phê duyệt. Nếu dùng offline trong CI, hãy ghi nhận cache key/provenance và exact coordinates.

## 23. Dependency verification và checksum

Đối với build quan trọng, có thể tăng độ tin cậy bằng checksum/dependency verification của build tool và repository policy:

- Xác minh checksum của artifact tải về.
- Không cho phép thay đổi bytes của release version đã publish.
- Lưu artifact digest cùng build evidence.
- Kiểm tra repository mirror/proxy không trả artifact khác.
- Giữ dependency lock/verification metadata được review.

Cần nhớ rằng Stub Runner có thể resolve stubs theo cơ chế riêng, không hoàn toàn thông qua Gradle configuration graph. Hãy xác nhận checksum/verification mechanism đang bao phủ artifact stub được resolve. Nếu không, cần một bước provenance/verification riêng thay vì cho rằng Gradle dependency verification tự động bảo vệ mọi đường tải.

## 24. Tránh dùng cùng một version cho nhiều nội dung khác nhau

Giả sử provider publish:

- catalog-service:2.4.1:stubs từ commit A.
- Sau đó overwrite cùng 2.4.1 bằng stub từ commit B.

Consumer pin 2.4.1 nhưng hai lần chạy có thể nhận bytes khác nhau. Đây là vi phạm tính bất biến của release artifact và làm mọi report theo version mất ý nghĩa.

Cách phòng tránh:

- Release repository từ chối redeploy/overwrite.
- Snapshot/provisional artifacts dùng version unique hoặc repository riêng.
- Gắn commit SHA và build ID vào metadata.
- Không tái sử dụng version sau khi rollback.
- Nếu nội dung phải thay đổi, publish version mới.

**Pinning chỉ có ý nghĩa khi repository giữ version bất biến.**

## 25. Nhiều stub artifacts trong một consumer test

Một consumer có thể gọi nhiều provider:

- catalog-service
- inventory-service
- pricing-service

Ví dụ:

~~~java
@AutoConfigureStubRunner(
    ids = {
        "com.example:catalog-service:2.4.1:stubs",
        "com.example:inventory-service:1.9.0:stubs",
        "com.example:pricing-service:3.2.2:stubs"
    },
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CheckoutClientContractTest {
}
~~~

Mỗi provider có version độc lập. Không dùng một **+** chung hoặc giả định tất cả service cùng release train. Consumer test report nên ghi rõ từng tọa độ.

### Port và identity

Stub Runner có thể khởi động nhiều stub servers. Lấy port/URL theo groupId và artifactId qua API Stub Finder hoặc cơ chế port mapping của version đang dùng. Không giả định tất cả stubs đều dùng cùng một port hay một server.

## 26. Phân biệt Stub Runner với Pact Broker

Đây là hai cơ chế có mục đích liên quan nhưng khác nhau.

| Câu hỏi | Spring Cloud Contract Stub Runner | Pact Broker |
|---|---|---|
| Artifact/record được resolve | Stub artifact từ repository/classpath/local | Pacticipant versions, Pact documents và verification metadata |
| Consumer test dùng gì? | Chạy stub server từ mappings | Pact mock server thường được tạo trong consumer test |
| Version pinning | Stub artifact coordinates | Consumer/provider version và selector policy |
| “Latest” có ý nghĩa gì? | Dynamic artifact resolution theo resolver/repository | Chọn Pact versions theo Broker selectors/tags/branches/WIP policy |
| Provider verification | SCC generated tests từ DSL | Provider verifier chạy interactions của Pact |
| Deployment compatibility | Cần pipeline/release policy và version metadata | Có thể dùng can-i-deploy theo environment |
| Stub artifact classifier | Có thể là stubs | Không phải cơ chế classifier Maven Stub Runner |

Nếu hệ thống dùng Pact:

- Consumer test tạo Pact từ client interaction.
- Publish Pact lên Broker theo consumer version.
- Provider verification ghi kết quả theo provider version.
- Selector chọn Pact phù hợp với branch/deployed/released policy.
- can-i-deploy đánh giá compatibility evidence.

Không dùng Stub Runner **ids** để mô tả Pact Broker selector. Ngược lại, không dùng Pact Broker latest/WIP semantics để suy luận cách SCC Stub Runner resolve Maven artifact.

## 27. WIP/pending Pact không phải dynamic stub version

Pact Broker có khái niệm pending pacts và work-in-progress pacts trong provider verification. Chúng điều khiển việc chọn Pact và xử lý mismatch mới theo policy. Chúng không phải một version selector Maven cho stub artifact.

Một Pact mới được chọn làm WIP không đồng nghĩa:

- Provider đã pass.
- Consumer đã deploy.
- Stub Runner đã tải artifact mới nhất.
- Một SCC contract in-progress đã có generated provider test.

Tương tự, Spring Cloud Contract **inProgress()** có thể tạo stub nhưng không sinh provider test tương ứng. Đây là một vùng thiếu provider evidence. Hãy ghi rõ công cụ nào đang quản lý contract và artifact nào đang được pin.

## 28. Chẩn đoán lỗi version resolution

| Hiện tượng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Không tìm thấy stub | Sai group/artifact/version/classifier | So sánh tọa độ và repository contents |
| Local chạy, CI fail | Artifact chỉ có trong local Maven repo | Publish lên remote repository và pin version |
| CI chạy khác local | Dynamic selector, metadata/cache khác | Ghi resolved version, bỏ dynamic selector |
| Rerun cùng commit nhận behavior khác | +, snapshot hoặc artifact overwrite | Kiểm tra resolved coordinate/digest |
| Consumer test pass với provider chưa deploy | Stub mới hơn deployed provider | Đối chiếu deployment record và provider verification |
| Stub cũ dù provider đã publish mới | Cache hoặc repository metadata stale | Kiểm tra cache policy và exact version |
| Sai stub khi nhiều providers | ID/port/artifact mapping nhầm | Dùng Stub Finder và log tọa độ |
| Stub mapping thiếu interaction | Contract source/build output khác version | Kiểm tra commit và provenance của artifact |
| Build offline fail | Artifact chưa cache | Warm cache hoặc chạy online với exact pin |
| Test report không rõ stub version | Không log resolved artifact | Thêm logging/provenance vào test pipeline |

### Trình tự debug

1. Ghi lại exact consumer commit.
2. Xác định Stub Runner mode.
3. Lấy toàn bộ stub IDs từ annotation/properties.
4. Xác nhận group/artifact/version/classifier đã resolve.
5. Xác nhận repository/local/classpath nguồn.
6. Kiểm tra timestamp, digest và provider commit metadata.
7. Kiểm tra stub mapping có interaction cần thiết không.
8. Xác định consumer test fail do request mismatch hay response behavior.
9. Đối chiếu provider verification result và version đang deploy.
10. Re-run với exact artifact để tái lập.

Đừng thay **+** bằng một version bất kỳ chỉ để làm build xanh; hãy xác định version mà consumer cần hỗ trợ.

## 29. Một quy trình nâng cấp stub version an toàn

Giả sử consumer hiện pin **2.4.1**, provider publish **2.5.0**.

**Bước 1 — Xem thay đổi contract.** So sánh interaction giữa provider versions; chú ý method/path/query/headers/body/status/response schema.

**Bước 2 — Xác nhận provider evidence.** Kiểm tra provider generated tests thực sự chạy và PASS cho artifact/build 2.5.0.

**Bước 3 — Xác định consumer impact.** Consumer đang dùng field nào, status nào, error behavior nào? Có breaking change không?

**Bước 4 — Update exact pin.** Thay 2.4.1 bằng 2.5.0 trong cấu hình có review.

**Bước 5 — Chạy consumer tests.** Test client thật với stub mới, ghi tọa độ được resolve.

**Bước 6 — Kiểm tra deployed provider.** Nếu consumer chuẩn bị deploy, xác định provider version ở environment có đáp ứng contract mới không.

**Bước 7 — Compatibility gate.** Dùng policy của hệ thống; với Pact có thể dùng can-i-deploy, còn SCC cần evidence provider verification và deployment/version records phù hợp.

**Bước 8 — Ghi provenance.** Commit, stub coordinate, artifact digest, test report và deployment decision.

Không cần update stub version tự động theo lịch. Chỉ nâng khi có lý do và bằng chứng rõ.

## 30. Chiến lược dùng latest có kiểm soát

Dynamic selector vẫn có chỗ dùng:

- Job nightly kiểm tra consumer với candidate stub mới nhất.
- Feature branch muốn nhận feedback sớm khi provider liên tục cập nhật contract.
- Developer local khám phá contract trong giai đoạn thiết kế.

Nhưng hãy cô lập job này:

- Không dùng kết quả dynamic job làm release evidence duy nhất.
- Ghi resolved version chính xác trong report.
- Không publish consumer release từ một build chưa pin.
- Khi candidate được chấp thuận, tạo PR đổi sang exact version.
- Re-run regression với exact version trước merge/release.
- Không dùng chung dynamic selector cho branch release và main nếu metadata repository không được phân vùng.

Một chiến lược hai lane:

~~~mermaid
flowchart TD
    A["Consumer source"]
    B["Pinned regression lane"]
    C["Candidate latest lane"]
    D["Exact stub version"]
    E["Dynamic selector"]
    F["Release evidence"]
    G["Early compatibility signal"]

    A --> B --> D --> F
    A --> C --> E --> G
~~~

Lane pinned bảo vệ tính tái lập. Lane candidate giúp phát hiện sớm thay đổi từ provider. Chúng phục vụ hai mục tiêu khác nhau và cần report tách biệt.

## 31. Versioning stub và provider contract khi có nhiều branch

Một mô hình versioning có thể dùng:

~~~text
2.5.0-feature-reservation.184
2.5.0-main.927
2.5.0-rc.2
2.5.0
~~~

Đây là ví dụ version label; cần bảo đảm hợp lệ với Maven repository và version ordering mà resolver đang dùng. Maven có quy tắc so sánh version riêng; không nên giả định mọi suffix theo SemVer được sắp xếp như npm.

Một lựa chọn khác là version unique theo build ID, kèm metadata commit/branch. Release version cuối cùng chỉ publish sau khi contract/provider verification đạt policy.

### Branch metadata không thay thế artifact pin

Branch metadata giúp tìm build hoặc chọn candidate; consumer test cuối cùng vẫn cần ghi lại artifact version cụ thể được resolve. Không để “branch main” trở thành một tham chiếu mutable không thể tái tạo.

## 32. Quản lý cache đúng cách

Có nhiều lớp cache:

- Gradle dependency cache.
- Maven local repository.
- Artifact proxy/cache.
- Stub Runner resolver cache.
- CI workspace cache.
- Docker/build cache nếu stub artifact được đóng trong image/test environment.

Cache có thể tăng tốc nhưng không nên làm mất provenance.

Quy tắc:

- Exact release versions nên immutable; cache là an toàn hơn khi repository tuân thủ immutability.
- Dynamic/snapshot versions cần metadata refresh policy phù hợp khi candidate lane chạy.
- Không xóa toàn bộ cache để chữa mọi resolution error.
- Ghi rõ resolved artifact version và digest.
- Tách cache key theo build tool/dependency inputs.
- Không dùng cache từ branch khác nếu có thể đưa provisional artifact vào classpath/repository cục bộ.
- Kiểm tra cache behavior của Stub Runner resolver, không giả định hoàn toàn giống Gradle dependency cache.

Nếu test phải chạy offline, chuẩn bị trước đúng exact artifact và kiểm tra artifact identity; offline không có nghĩa “latest”.

## 33. Guardrails cho pull request và release

Một policy đơn giản:

| Kiểm soát | Pull request | Release |
|---|---|---|
| Exact stub version | Nên dùng | Bắt buộc |
| Dynamic + | Chỉ candidate job riêng | Không dùng làm evidence duy nhất |
| Snapshot | Có thể trong branch development | Không dùng thay release artifact |
| Artifact immutable | Khuyến nghị | Bắt buộc |
| Resolved version log | Bắt buộc | Bắt buộc |
| Provider verification evidence | Theo phạm vi change | Bắt buộc theo policy |
| Consumer tests | Chạy | Chạy với exact pin |
| Deployed provider compatibility | Nếu consumer sắp rollout | Kiểm tra theo environment |
| Provenance/digest | Khuyến nghị | Bắt buộc |
| can-i-deploy | Khi dùng Pact workflow | Theo release policy Pact |

Đây là khuyến nghị quản trị. Mỗi tổ chức có thể thêm gate, nhưng không nên giảm mức evidence mà không ghi rõ rủi ro.

### Kiểm tra automated config

Có thể có một CI check đọc cấu hình test và từ chối dynamic selectors trong release profile. Nếu dùng script kiểm tra, script đó phải được bảo trì như build logic; không chỉ dựa vào reviewer nhớ tìm ký tự **+**.

Một policy có thể:

- Cho phép **+** trong candidate-latest test task.
- Cấm **+** trong contractRegression và releaseVerification.
- Cấm snapshot trong release profile.
- Yêu cầu exact version trong manifest consumer dependencies.
- In resolved coordinates ra report.

## 34. Những anti-pattern phổ biến

| Anti-pattern | Hậu quả | Cách thay thế |
|---|---|---|
| Dùng + trong mọi consumer tests | Kết quả thay đổi theo repository | Exact pin cho regression/release |
| Coi latest stub là latest deployed provider | Consumer deploy trước provider | Đối chiếu deployment record |
| Dùng snapshot cho release evidence | Artifact mutable, khó tái lập | Release artifact bất biến |
| Ghi đè cùng release version | Version không còn định danh bytes | Publish version mới |
| Dùng LOCAL trong CI shared | Phụ thuộc workspace/cache | Remote immutable repository |
| Không ghi resolved coordinate | Không tái hiện được test | Log ID/version/repository/digest |
| Trộn CLASSPATH và REMOTE không chủ đích | Stub khác nguồn/version | Chọn một resolution mode rõ |
| Nâng tất cả provider stubs cùng lúc | Phạm vi thay đổi quá rộng | Update từng boundary |
| Coi consumer stub test là provider verification | False confidence | Chạy provider verification riêng |
| Coi Pact WIP là Stub Runner latest | Nhầm hai resolver | Quản lý Pact Broker selector riêng |
| Xóa cache trước mọi lỗi | Mất evidence và tốn thời gian | Chẩn đoán resolved version trước |
| Pin version nhưng repository cho overwrite | Exact pin vẫn nhận bytes khác | Enforce immutable publishing |

## 35. Checklist review cấu hình Stub Runner

- [ ] Provider stub groupId và artifactId đúng.
- [ ] Version exact được dùng cho regression/release.
- [ ] Classifier stubs đúng với artifact provider publish.
- [ ] Port/URL được lấy theo cơ chế Stub Runner, không hard-code sai.
- [ ] Resolution mode CLASSPATH/LOCAL/REMOTE được chọn rõ.
- [ ] Repository root và credentials cấu hình ngoài source.
- [ ] Không dùng dynamic + làm release evidence duy nhất.
- [ ] Snapshot không được coi là release artifact bất biến.
- [ ] Provider release version không bị overwrite.
- [ ] Artifact có commit/build provenance.
- [ ] Consumer test report ghi resolved coordinates.
- [ ] Test dùng HTTP client thật của consumer.
- [ ] Stub artifact có interaction cần thiết và đúng version.
- [ ] Provider verification result được theo dõi riêng.
- [ ] Deployment record được đối chiếu trước rollout.
- [ ] Nhiều provider stubs được pin độc lập.
- [ ] Cache/lock/verification behavior được hiểu cho resolver thực tế.
- [ ] Pact Broker selectors không bị nhầm với Stub Runner IDs.
- [ ] Release gate kiểm tra consumer/provider compatibility theo policy.

## 36. Bài tập tình huống

### Tình huống A — Cùng commit, hai lần chạy khác kết quả

Order commit **abc123** chạy sáng nhận catalog stub **2.4.1** và PASS. Chiều chạy lại nhận **2.5.0** và FAIL.

**Phân tích:** Consumer source không đổi, đầu vào dynamic đã đổi. Ghi resolved version, tái chạy với exact 2.4.1 và 2.5.0 để so sánh; thay **+** bằng pin rõ trong regression suite. Điều tra contract change trước khi quyết định update.

### Tình huống B — Consumer test PASS nhưng production trả 404

Stub **catalog-service:2.5.0** đã publish; consumer resolve **+** và PASS. Production vẫn chạy catalog **2.4.1**, chưa có endpoint mới.

**Phân tích:** Stub artifact version không chứng minh deployed provider version. Kiểm tra deployment records và provider compatibility; rollout provider theo thứ tự an toàn hoặc giữ consumer tương thích version cũ.

### Tình huống C — Local PASS, CI không tìm thấy stub

Developer đã publish stub vào local Maven repository. CI chạy LOCAL mode nhưng workspace CI không có artifact đó.

**Phân tích:** LOCAL là local repository của process/máy đang chạy, không phải repository chia sẻ. Publish artifact vào remote repository và dùng REMOTE mode trong CI, với version exact.

### Tình huống D — Version exact nhưng nội dung thay đổi

Hai build publish artifact khác nhau dưới **catalog-service:2.4.1:stubs**. Consumer vẫn pin 2.4.1 nhưng response khác.

**Phân tích:** Repository cho phép overwrite release coordinate, phá immutability. Chặn redeploy cùng version, publish version mới và lưu digest/provenance.

### Tình huống E — Snapshot stale

Provider publish **2.5.0-SNAPSHOT** mới nhưng consumer LOCAL mode vẫn nhận stub cũ.

**Phân tích:** Snapshot metadata/cache và local repository có thể đang trỏ tới timestamp cũ. Xác định resolved timestamp/digest, refresh theo policy và tốt hơn dùng unique build version cho candidate artifacts.

### Tình huống F — CLASSPATH không nhận stub mới

Provider đã publish **2.5.0**, nhưng consumer dùng CLASSPATH mode và vẫn thấy mapping cũ.

**Phân tích:** CLASSPATH lấy resource đã có trong test runtime; nó không tự resolve remote latest. Cập nhật dependency/classpath artifact version hoặc chuyển sang resolution mode phù hợp.

### Tình huống G — Nhiều service cùng dùng dynamic selector

Checkout test dùng **+** cho catalog, inventory và pricing. Một provider publish version mới làm test fail nhưng report không rõ stub nào đổi.

**Phân tích:** Pin từng provider version và log đầy đủ coordinates. Có thể giữ một candidate lane dynamic, nhưng report phải ghi resolved version của từng stub.

### Tình huống H — Pact Broker được dùng như repository Maven

Nhóm cố cấu hình Stub Runner REMOTE trỏ thẳng vào Pact Broker URL để tải stub artifact.

**Phân tích:** Pact Broker quản lý Pact documents và verification/deployment metadata, không phải Maven repository của Spring Cloud Contract stub artifacts. Dùng artifact repository cho Stub Runner; dùng Pact Broker và provider verifier cho Pact workflow.

### Tình huống I — Release pipeline dùng + vì muốn luôn test mới nhất

Nhóm cho rằng lấy latest sẽ bảo đảm consumer luôn tương thích.

**Phân tích:** Latest chỉ tạo candidate signal và có thể thay đổi theo thời gian. Dùng một job candidate-latest riêng, nhưng release regression cần exact pin; compatibility với deployed provider phải được kiểm tra theo environment/version evidence.

### Tình huống J — Stub mới nhưng provider tests chưa chạy

Provider pipeline tạo stub artifact từ contract in-progress, publish lên repository. Consumer pin version đó và PASS.

**Phân tích:** Consumer test chỉ chứng minh client tương tác với stub. Contract in-progress không sinh provider test tương ứng. Không coi artifact này là verified; chặn release theo policy cho đến khi provider implementation được kiểm tra.

## Kết luận

Ghim phiên bản stub giúp consumer test **tái lập, có thể điều tra và gắn với một provider contract cụ thể**. Với Spring Cloud Contract Stub Runner, hãy xác định đúng group/artifact/version/classifier, chọn rõ CLASSPATH/LOCAL/REMOTE và ưu tiên exact version bất biến cho regression và release. Dynamic selector như **+** hữu ích cho candidate feedback nhưng khiến đầu vào test phụ thuộc repository metadata, cache và thời điểm publish.

Quan trọng nhất, **stub version không phải provider deployment version**. Consumer test với stub mới không chứng minh provider đang chạy ở production đã hỗ trợ behavior đó. Hãy kết hợp consumer Stub Runner tests, provider verification, artifact provenance và deployment compatibility gate; dùng Pact Broker selectors riêng cho Pact workflow. Khi version được ghim, artifact không bị overwrite và report ghi rõ resolved coordinates, nhóm có thể tái tạo chính xác bằng chứng tích hợp qua từng lần build.

