# Phân biệt chế độ CLASSPATH, LOCAL và REMOTE

Spring Cloud Contract Stub Runner giúp consumer test gọi một dịch vụ giả lập được tạo từ contract của provider. Thay vì tự viết WireMock mappings hoặc tự khởi chạy một server giả cho từng test, Stub Runner tìm stub artifact theo tọa độ và phiên bản, tải/đọc các mappings, rồi khởi động stub server để consumer gọi như gọi provider thật.

Stub Runner có ba chế độ tìm nguồn stub thường dùng:

- **CLASSPATH**: lấy stub đã có sẵn trên runtime classpath của test.
- **LOCAL**: tìm stub artifact trong Maven local repository trên máy/runner.
- **REMOTE**: lấy stub artifact từ repository từ xa đã cấu hình.

Ba chế độ khác nhau ở **nơi Stub Runner tìm artifact**, không phải ở nội dung HTTP contract hay logic response. Cùng một stub artifact có thể được sử dụng theo các chế độ khác nhau nếu nó có mặt ở nguồn tương ứng và tọa độ/version khớp. Chọn sai mode thường dẫn đến lỗi không tìm thấy stub, dùng nhầm phiên bản hoặc test chạy được trên máy cá nhân nhưng fail trong CI.

Bài học thuộc chương **Stub Runner** của module thực hành contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là phân biệt nguồn classpath, local repository và remote repository; cấu hình tọa độ stub; quản lý version/classifier/port; chọn mode theo vòng đời phát triển; và xử lý lỗi resolution, credentials, network trong CI/CD.

## 1. Stub artifact đến từ đâu?

Trong Spring Cloud Contract, provider project chứa contract DSL. Build plugin có thể sinh:

1. Generated provider tests để kiểm tra provider implementation.
2. Stub mappings (ví dụ WireMock mappings) để consumer dùng trong test.
3. Stub artifact/JAR có classifier, thường là `stubs`, để publish hoặc đưa vào classpath.

Luồng khái quát:

```mermaid
flowchart TD
    A[Provider contract DSL]
    B[SCC plugin generates tests and stubs]
    C[Stub artifact with classifier stubs]
    D[Consumer test runtime]
    E[CLASSPATH]
    F[LOCAL Maven repository]
    G[REMOTE artifact repository]
    H[Stub Runner starts stub server]
    I[Consumer HTTP client calls stub]
    A --> B --> C
    C --> E --> H
    C --> F --> H
    C --> G --> H
    H --> I
```

Stub artifact thường được định danh bằng Maven coordinates:

```text
groupId : artifactId : version : classifier : port
com.acme : inventory-service : 1.4.2 : stubs : 18081
```

Ví dụ trên có:

- `groupId`: nhóm artifact.
- `artifactId`: tên artifact provider/stub.
- `version`: phiên bản contract/stub được publish.
- `classifier`: thường là `stubs` cho artifact mappings.
- `port`: cổng HTTP mà Stub Runner dùng cho stub server theo cấu hình.

Chuỗi tọa độ và cách diễn giải các phần tùy API/phiên bản Stub Runner; cần dùng format được SCC version của dự án hỗ trợ. Không nhầm classifier `stubs` với version hoặc tên provider.

## 2. CLASSPATH: stub đã nằm trong test runtime classpath

Chế độ `CLASSPATH` yêu cầu stub artifact có sẵn trên classpath mà test runtime nhìn thấy. Stub Runner tìm mappings từ các dependency/resource đã được đưa vào classpath. Nó không cần đi tìm artifact trong local Maven repository hay tải trực tiếp từ remote repository theo cơ chế của hai mode còn lại.

### Khi nào dùng?

- Consumer project có khai báo stub artifact làm test dependency.
- Muốn test độc lập với repository lookup trong lúc chạy.
- Stub version đã được chọn rõ trong build dependency.
- Test cần chạy offline sau khi dependencies đã được resolve/cached.

### Ví dụ Maven dependency

Nếu provider đã publish/install stub artifact, consumer project có thể khai báo:

```xml
<dependency>
    <groupId>com.acme</groupId>
    <artifactId>inventory-service</artifactId>
    <version>1.4.2</version>
    <classifier>stubs</classifier>
    <scope>test</scope>
</dependency>
```

Sau đó cấu hình Stub Runner tìm trong classpath:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.acme:inventory-service:1.4.2:stubs:18081",
    stubsMode = StubRunnerProperties.StubsMode.CLASSPATH
)
class CheckoutInventoryClientTest {
    // Consumer HTTP client sẽ gọi stub server trên port được cấu hình.
}
```

Đây là ví dụ minh họa cấu hình. Import và annotation cần khớp Spring Cloud Contract version đang dùng. Nếu dependency classifier không có trong test runtime classpath, mode CLASSPATH không thể tự tìm artifact chỉ vì artifact đó tồn tại ở `~/.m2/repository`.

### Ưu điểm và giới hạn

**Ưu điểm**

- Build dependency thể hiện rõ stub version mà test dùng.
- Runtime test không phải tự tải artifact từ remote repository.
- Phù hợp với test module nhỏ hoặc suite cần nguồn dependency cố định.

**Giới hạn**

- Mỗi lần đổi stub version thường phải đổi dependency/build và resolve lại.
- Nếu test module có nhiều stub artifact, classpath có thể phình to.
- Không tiện khi cần chọn version động theo pipeline/environment.
- Có thể nhầm rằng artifact ở local Maven cache là đủ; thực tế mode CLASSPATH cần resource nằm trên classpath.

## 3. LOCAL: lấy stub từ local Maven repository

Chế độ `LOCAL` yêu cầu Stub Runner tìm artifact trong Maven local repository của môi trường chạy, thường là `~/.m2/repository` hoặc vị trí local repository Maven đã cấu hình. Đây là cách tiện cho phát triển trên máy cá nhân khi provider project vừa build và cài stub artifact vào local repository.

### Quy trình điển hình

```text
Provider project:
  generate contract tests and stubs
  build and install stub artifact into local Maven repository

Consumer project:
  configure Stub Runner mode LOCAL
  request the provider stub coordinates/version
  Stub Runner resolves artifact from local repository
  consumer test calls the started stub server
```

Trong provider Maven project, một quy trình build thường cần chạy đến phase cài artifact vào local repository, ví dụ `mvn install` theo lifecycle/plugin được cấu hình. Chỉ chạy `mvn package` có thể tạo file ở `target` nhưng chưa cài artifact vào local repository. Khi đó consumer project ở mode LOCAL vẫn không tìm thấy stub nếu không có một đường dẫn repository khác được cấu hình.

### Ví dụ consumer test

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.acme:inventory-service:1.4.2:stubs:18081",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutInventoryClientTest {
}
```

Trong cấu hình này:

- Stub Runner tìm `com.acme:inventory-service:1.4.2` với classifier `stubs` trong local Maven repository.
- Nó đọc stub mappings từ artifact đã resolve.
- Stub server được khởi động theo port cấu hình.
- Consumer client gọi URL của stub server thay vì inventory provider đang chạy thật.

### Ưu điểm và giới hạn

**Ưu điểm**

- Không cần publish stub lên remote repository cho mỗi vòng lặp local.
- Phù hợp khi developer làm provider và consumer trong cùng workspace.
- Có thể kiểm tra nhanh consumer với stub mới nhất vừa install.

**Giới hạn**

- Local repository là trạng thái riêng của từng máy; đồng nghiệp/CI có thể không có cùng artifact.
- Có thể vô tình dùng stub cũ còn lưu trong `~/.m2`.
- Pipeline sạch hoặc container ephemeral thường không có artifact đã install thủ công.
- Kết quả phụ thuộc vào local repository path và version thực tế được resolve.

**LOCAL không có nghĩa là lấy file từ `target/stubs` tùy ý.** Artifact phải được cài vào repository mà Stub Runner đang truy vấn, hoặc phải dùng cơ chế/configuration khác được phiên bản hỗ trợ.

## 4. REMOTE: tải stub từ artifact repository từ xa

Chế độ `REMOTE` yêu cầu Stub Runner resolve stub artifact từ repository từ xa được cấu hình, thường là Maven-compatible repository như Nexus Repository hoặc Artifactory. Provider pipeline publish stub artifact sau khi tạo và xác minh; consumer pipeline tải đúng artifact theo coordinates/version.

### Khi nào dùng?

- Nhiều developer hoặc CI agents cần dùng chung stub artifacts.
- Consumer và provider nằm ở repository/build pipeline độc lập.
- Muốn dùng artifact đã publish thay vì phụ thuộc local workspace.
- Cần kiểm tra consumer với phiên bản stub được release/snapshot theo quy trình quản lý artifact.

### Cấu hình Spring Boot

Ví dụ cấu hình trong `application-test.yml`:

```yaml
stubrunner:
  stubs-mode: REMOTE
  repository-root: https://repo.example.com/repository/maven-releases
  ids:
    - com.acme:inventory-service:1.4.2:stubs:18081
```

`repository-root` trỏ tới repository Maven có chứa stub artifacts. URL chỉ là ví dụ; thay bằng endpoint repository được dự án cấp. Tên property và cách bind cần khớp Spring Cloud Contract version đang dùng.

Nếu repository yêu cầu xác thực, cấu hình credentials bằng secret/CI variables theo cơ chế được Stub Runner và repository hỗ trợ. Ví dụ biểu diễn biến môi trường, không phải thông tin đăng nhập thật:

```yaml
stubrunner:
  stubs-mode: REMOTE
  repository-root: ${STUB_REPOSITORY_URL}
  ids:
    - com.acme:inventory-service:1.4.2:stubs:18081
  username: ${STUB_REPOSITORY_USER}
  password: ${STUB_REPOSITORY_PASSWORD}
```

Các trường username/password có thể được cấu hình theo version/transport và cơ chế authentication của repository; nếu hệ thống dùng Maven settings/server credentials hoặc token header riêng, hãy dùng phương thức được môi trường hỗ trợ. **Không commit credential vào source, không in secret trong CI log và không dùng tài khoản cá nhân của developer cho pipeline.**

### Ưu điểm và giới hạn

**Ưu điểm**

- Các team và CI agents dùng cùng nguồn artifact.
- Version stub có thể được pin, truy vết và tái sử dụng.
- Không cần install thủ công stub vào local repository trên từng agent.
- Phù hợp với pipeline độc lập giữa provider và consumer.

**Giới hạn**

- Test phụ thuộc network, DNS, TLS, credentials và khả dụng của repository.
- Resolve dynamic version có thể lấy artifact mới hơn dự kiến.
- Snapshot metadata/cache có thể làm việc chọn version khó tái lập nếu không quản lý rõ.
- Repository permissions hoặc proxy sai làm test fail trước khi consumer code được kiểm tra.

REMOTE là lựa chọn phù hợp cho CI dùng chung, nhưng không tự bảo đảm tính tái lập. **Pin version cụ thể** khi cần build ổn định; nếu dùng version động, hãy hiểu rõ quy tắc metadata, cache và thời điểm resolve.

## 5. Bảng so sánh nhanh ba mode

| Tiêu chí | CLASSPATH | LOCAL | REMOTE |
|---|---|---|---|
| Nguồn Stub Runner tìm mappings | Test runtime classpath | Local Maven repository | Remote Maven-compatible repository |
| Cần khai báo test dependency chứa stub | Có | Không nhất thiết | Không nhất thiết |
| Cần cài stub vào local repo trước | Không, nếu đã có trên classpath | Có, nếu nguồn là Maven local repo | Không |
| Cần truy cập network khi Stub Runner resolve | Không | Thường không | Có |
| Phù hợp nhất | Test module có dependency pin sẵn | Vòng lặp local giữa provider/consumer | CI và nhiều team dùng chung artifacts |
| Rủi ro thường gặp | Artifact không ở classpath | Local repo thiếu/cũ | Credentials/network/version metadata |
| Khả năng tái lập | Tốt khi dependency version được pin | Phụ thuộc state local repo | Tốt khi version pin và repository ổn định |

**Cách ghi nhớ:** CLASSPATH tìm trong classpath; LOCAL tìm trong local artifact repository; REMOTE tải từ repository từ xa. Chúng không phải ba loại contract hoặc ba loại response.

## 6. Chọn mode theo vòng đời phát triển

Một workflow phổ biến:

```mermaid
flowchart TD
    A[Developer thay đổi provider contract]
    B[Build và tạo stub artifact]
    C{Consumer test chạy ở đâu?}
    D[CLASSPATH: dependency đã pin]
    E[LOCAL: provider vừa install stub]
    F[REMOTE: artifact đã publish]
    G[Stub Runner resolve mappings]
    H[Khởi động stub server]
    I[Consumer client test]
    A --> B --> C
    C -->|Module có dependency sẵn| D --> G
    C -->|Cùng máy phát triển| E --> G
    C -->|CI/team dùng chung| F --> G
    G --> H --> I
```

Ví dụ lựa chọn:

- Developer đang sửa provider và muốn thử consumer nhanh với stub vừa sinh: LOCAL thuận tiện sau khi install artifact.
- Consumer module cần một stub version đã khóa trong build, không muốn Stub Runner tự tải lúc test: CLASSPATH phù hợp.
- CI consumer chạy trên agent sạch và cần lấy artifact đã publish từ provider pipeline: REMOTE phù hợp.

Không bắt buộc một project chỉ được dùng một mode cho mọi tác vụ. Có thể dùng profile test khác nhau, miễn mỗi profile nói rõ nguồn stub và CI kiểm tra đúng profile được dùng cho release gate.

## 7. Cấu hình mode trong annotation và application properties

Có thể cấu hình bằng annotation trên test:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.acme:inventory-service:1.4.2:stubs:18081",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE,
    repositoryRoot = "https://repo.example.com/repository/maven-releases"
)
class CheckoutInventoryClientTest {
}
```

Hoặc đặt trong test properties:

```yaml
stubrunner:
  stubs-mode: LOCAL
  ids:
    - com.acme:inventory-service:1.4.2:stubs:18081
```

Không cần cấu hình đồng thời mọi thuộc tính ở cả annotation và YAML nếu gây nhập nhằng. Chọn một nơi làm nguồn cấu hình rõ ràng; nếu test profile override, kiểm tra profile thực sự được bật trong CI.

### Đọc port stub server từ test

Nếu không muốn hard-code port hoặc cần nhiều stub server, có thể dùng cơ chế Stub Runner cung cấp để tra port/URL của artifact đã khởi chạy, ví dụ thông qua `StubFinder` hoặc annotation port binding trong phiên bản tương ứng. Ý tưởng sử dụng:

```java
@Autowired
StubFinder stubFinder;

@Test
void consumerCanCallInventoryStub() {
    URI stubUrl = stubFinder.findStubUrl("inventory-service");
    // Cấu hình InventoryClient test target bằng stubUrl.
}
```

Tên method overload và cách trả về URL cần kiểm tra trong API Stub Runner version cụ thể. Một số cấu hình có thể gán port cố định ngay trong tọa độ; cách khác dùng port được cấp khi khởi chạy. Đừng giả định port mặc định giống nhau trên mọi máy hoặc mọi test run.

## 8. Version, classifier và port: ba thứ không nên nhầm

Một ID minh họa:

```text
com.acme:inventory-service:1.4.2:stubs:18081
```

| Thành phần | Câu hỏi | Quyết định |
|---|---|---|
| Version `1.4.2` | Dùng contract/stub revision nào? | Pin version đã publish |
| Classifier `stubs` | Artifact nào chứa mappings? | Dùng classifier do producer publish |
| Port `18081` | Stub server nhận request ở đâu? | Chọn port không xung đột hoặc dùng cơ chế dynamic port |

Port là thông tin runtime của stub server, không phải một phần của contract API. Provider thật có thể nghe ở 8080 trong production, trong khi stub server dùng 18081 ở consumer test. Consumer test phải cấu hình base URL trỏ tới stub, không gọi nhầm provider thật.

### Dynamic version và tính tái lập

Một số cấu hình cho phép version selector như `+` để chọn phiên bản phù hợp theo metadata repository. Nó tiện cho thử nghiệm, nhưng kết quả có thể đổi khi artifact mới được publish. Trong CI/release gate, ưu tiên version cụ thể để cùng một commit không vô tình kiểm thử với stub revision khác ở hai lần chạy.

Nếu chủ đích kiểm tra với latest compatible snapshot, hãy tách tác vụ đó khỏi gate tái lập, lưu version thực tế đã resolve trong log/artifact metadata và kiểm soát cache/metadata theo repository policy.

## 9. Producer phải publish đúng stub artifact

Consumer chỉ có thể resolve artifact nếu provider build đã tạo và publish đúng classifier/version. Quy trình producer thường:

1. Viết/chỉnh contract DSL.
2. Chạy generated provider tests để xác minh implementation.
3. Sinh stub mappings từ cùng contract revision.
4. Đóng gói stub artifact theo classifier mà consumer yêu cầu.
5. Cài vào local repository cho vòng lặp LOCAL hoặc publish lên remote repository cho REMOTE.
6. Giữ application/stub version gắn với commit/build bất biến.

Nếu consumer dùng LOCAL nhưng provider mới chỉ tạo artifact trong thư mục build mà chưa install, Stub Runner có thể không resolve được. Nếu consumer dùng REMOTE nhưng producer chỉ install vào `~/.m2`, remote repository cũng không có artifact.

**Stub artifact phải là output của contract revision được provider xác minh.** Không sửa WireMock mapping đã generate rồi publish như thể nó là contract nguồn mới. Khi contract thay đổi, regenerate tests/stubs và publish version phù hợp.

## 10. Dùng nhiều stub provider trong cùng consumer test

Một consumer có thể gọi nhiều provider. Stub Runner có thể được cấu hình với nhiều stub IDs, miễn các artifact được resolve từ mode đã chọn và mỗi server có port/identity không xung đột:

```yaml
stubrunner:
  stubs-mode: REMOTE
  repository-root: https://repo.example.com/repository/maven-releases
  ids:
    - com.acme:customer-service:2.1.0:stubs:18081
    - com.acme:inventory-service:1.4.2:stubs:18082
    - com.acme:payment-service:5.0.1:stubs:18083
```

Trong ví dụ, mỗi provider stub được resolve riêng theo coordinates. Consumer HTTP clients cần được cấu hình base URL tương ứng:

| Client | Stub server | Base URL trong test |
|---|---|---|
| `CustomerClient` | customer-service | `http://localhost:18081` |
| `InventoryClient` | inventory-service | `http://localhost:18082` |
| `PaymentClient` | payment-service | `http://localhost:18083` |

Port phải duy nhất trong cùng test process và không xung đột với service khác. Nếu dùng port động, lấy URL/port thực từ Stub Runner API thay vì tự giả định. Nếu nhiều test class cùng khởi động Stub Runner, cân nhắc Spring context caching và lifecycle để tránh cùng một port bị bind hai lần.

### Nhiều stub không phải một workflow integration hoàn chỉnh

Ba stub server có thể trả response đúng theo từng contract, nhưng chúng không tự phối hợp state như ba provider thật. Ví dụ inventory stub trả reservation ID R-700 và payment stub trả authorization A-700; Stub Runner không tự đảm bảo order stub chỉ chấp nhận tạo đơn khi hai ID đó hợp lệ.

Consumer orchestration test vẫn cần xác minh cách consumer ghép response và xử lý lỗi. Integration test với các service thật/container hoặc môi trường test riêng cần thiết nếu muốn kiểm tra consistency/side effects xuyên provider.

## 11. Chọn profile để tách CLASSPATH, LOCAL và REMOTE

Có thể dùng Spring profiles để làm rõ mode ở từng môi trường. Ví dụ:

```yaml
# application-contract-local.yml
stubrunner:
  stubs-mode: LOCAL
  ids:
    - com.acme:inventory-service:1.4.2:stubs:18081
```

```yaml
# application-contract-ci.yml
stubrunner:
  stubs-mode: REMOTE
  repository-root: https://repo.example.com/repository/maven-releases
  ids:
    - com.acme:inventory-service:1.4.2:stubs:18081
```

Với CLASSPATH profile, stub dependency cần được đưa vào test runtime classpath; có thể chọn dependency profile/build configuration tương ứng. Không bật CLASSPATH trong CI sạch nếu stub artifact chưa được khai báo làm dependency.

Khi chạy test, xác nhận profile đã active. Nếu cấu hình YAML được đặt trong `application-contract-ci.yml` nhưng CI chỉ chạy profile mặc định, Stub Runner có thể vẫn dùng mode khác hoặc không có stub IDs. Tránh cấu hình `stubs-mode` khác nhau giữa annotation và properties mà không biết precedence của version đang dùng.

## 12. Version selector và snapshot/release repository

Stub Runner có thể hỗ trợ version selector theo quy tắc version resolution của SCC/Aether hoặc resolver được cấu hình. Ví dụ:

```text
com.acme:inventory-service:1.4.2:stubs:18081
com.acme:inventory-service:+:stubs:18081
```

Version chính xác `1.4.2` cho biết consumer test đang yêu cầu một stub revision cụ thể. Selector `+` có thể yêu cầu resolver chọn phiên bản phù hợp mới nhất theo metadata mà repository cung cấp. Cách giải quyết snapshot, range và cache phụ thuộc resolver/SCC version và repository metadata.

### Khi nên pin version?

- Release pipeline cần kết quả có thể tái lập.
- Một lỗi consumer cần tái hiện với đúng stub revision.
- Consumer cần kiểm soát thời điểm nâng contract artifact.
- Nhiều CI agents cần dùng cùng một đầu vào.

### Khi nào selector động có ích?

- Developer muốn nhanh chóng thử với stub mới nhất của provider.
- Một job chuyên biệt kiểm tra consumer với contract mới nhất đã publish.
- Pipeline discovery muốn cảnh báo sớm khi provider contract tiến triển.

Nên tách job exploratory/latest khỏi release gate pin version. Nếu dùng dynamic selector trong release gate, hai lần chạy cùng commit có thể resolve hai stub khác nhau, làm kết quả khó so sánh.

## 13. REMOTE repository: release, snapshot và credentials

Maven repository có thể tách releases và snapshots. Cần trỏ Stub Runner tới repository có chứa đúng loại artifact:

- Release artifact thường là version bất biến, ví dụ `1.4.2`.
- Snapshot artifact thường có metadata và timestamp/build suffix được repository quản lý.
- Một version không tồn tại ở repository được cấu hình sẽ không resolve được dù nó có trên repository khác.

Nếu consumer cần snapshot, repository root và policy phải cho phép snapshot resolution. Không giả định endpoint releases chứa snapshots hoặc ngược lại. Với nhiều repository, dùng repository manager/group endpoint theo chính sách tổ chức thay vì hard-code một loạt URL không ổn định trong từng test.

### Credentials và least privilege

REMOTE mode thường cần đọc artifact. Token của consumer CI nên chỉ có quyền đọc repository cần thiết; provider publish pipeline dùng credential riêng có quyền ghi. Không dùng cùng credential write cho mọi consumer test.

Nếu repository dùng TLS certificate nội bộ, proxy hoặc custom trust store, cấu hình Java trust và network runner phù hợp. Lỗi TLS/DNS/401/403 là lỗi resolve artifact/hạ tầng, không phải provider contract mismatch.

## 14. Chẩn đoán lỗi theo mode

| Triệu chứng | Mode thường liên quan | Cách kiểm tra |
|---|---|---|
| `No stubs found on classpath` | CLASSPATH | Test dependency có classifier đúng? Artifact có ở runtime classpath? |
| Không tìm thấy artifact trong local repository | LOCAL | Provider đã install đúng GAV/classifier? Maven local repo path có giống không? |
| Không resolve được version | LOCAL/REMOTE | Version/metadata/repository chứa artifact? |
| HTTP 401/403 khi tải | REMOTE | Token, quyền read, repository endpoint |
| Connection timeout/TLS error | REMOTE | DNS, proxy, certificate, network egress |
| Stub server không bind được port | Mọi mode | Port đang dùng? Hai test khởi động trùng server? |
| Consumer nhận connection refused | Mọi mode | Stub server đã start? Base URL có trỏ đúng port? |
| Consumer gọi provider thật ngoài ý muốn | Mọi mode | Client URL config/profile có override stub URL không? |
| Dùng response cũ dù producer vừa sửa contract | LOCAL/REMOTE/CLASSPATH | Artifact version, cache, classpath dependency, publish/install step |
| CI fail nhưng máy cá nhân pass | Thường LOCAL | CI agent có local artifact thủ công không? Chuyển sang REMOTE hoặc dependency CLASSPATH |

### Trình tự điều tra

1. Xác nhận test đang chạy đúng mode/profile.
2. Đọc coordinates được Stub Runner yêu cầu: group, artifact, version, classifier, port.
3. Xác nhận artifact tồn tại ở nguồn tương ứng của mode.
4. Kiểm tra version thực tế đã resolve và stub mappings được load.
5. Xác nhận stub server start thành công và port không xung đột.
6. Kiểm tra consumer client base URL đang trỏ tới stub server.
7. Chỉ sau đó mới điều tra response mismatch so với contract.

Không sửa response matcher khi lỗi thực tế là artifact chưa được resolve hoặc consumer vẫn gọi provider thật.

## 15. So sánh mode với các bước trong Pact Broker

Stub Runner và Pact Broker có vai trò khác nhau:

| Thành phần | Vai trò |
|---|---|
| Spring Cloud Contract Stub Runner | Tìm và khởi chạy stub mappings để consumer test gọi |
| Stub mode CLASSPATH/LOCAL/REMOTE | Chọn nguồn artifact cho Stub Runner |
| Spring Cloud Contract producer plugin | Sinh provider tests và stub artifacts từ contract DSL |
| Pact Broker | Lưu Pact, verification results và deployment/release metadata; hỗ trợ compatibility gates |
| Pact provider verification | Chạy Pact interactions với provider implementation để xác minh |

**CLASSPATH/LOCAL/REMOTE không phải mode của Pact Broker.** Chúng là cách Stub Runner resolve stub artifacts trong hệ sinh thái Spring Cloud Contract. Một tổ chức có thể dùng SCC Stub Runner cho consumer tests và Pact Broker cho Pact lifecycle của các dịch vụ khác, nhưng cần phân biệt loại artifact và nguồn evidence.

Không publish một SCC stub JAR như thể đó là Pact JSON. Không coi Stub Runner tải được artifact là bằng chứng provider verification đã PASS. Việc artifact có mặt chỉ chứng minh consumer test có thể dùng stub; verification của provider phải được thực hiện riêng.

## 16. Các anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng LOCAL trong CI sạch nhưng không cài stub | Build phụ thuộc trạng thái máy | REMOTE hoặc dependency CLASSPATH có pin version |
| Dùng CLASSPATH nhưng không khai báo stub dependency | Stub không được tìm thấy | Thêm classifier artifact vào test runtime classpath |
| Dùng REMOTE với dynamic version cho release gate | Cùng commit có thể dùng stub khác nhau | Pin version hoặc tách latest-check job |
| Dùng `latest`/selector động mà không lưu version resolve | Khó tái hiện failure | Log metadata/version thực tế và pin cho gate |
| Producer chỉ chạy package nhưng consumer dùng LOCAL | Artifact chưa được cài vào local repo | Install artifact hoặc publish lên remote |
| Provider publish artifact nhưng consumer trỏ sai repository | Không resolve được | Đồng bộ repository root và repository policy |
| Hard-code port dùng chung giữa test song song | Bind conflict hoặc gọi nhầm server | Port riêng hoặc dynamic port discovery |
| Stub server chạy nhưng consumer vẫn gọi URL thật | Test không thực sự dùng stub | Kiểm tra Spring profile/base URL injection |
| Dùng stub response để kết luận provider thật đúng | Không có provider verification evidence | Chạy generated provider tests |
| Sửa mapping generated thủ công | Contract nguồn và stub lệch nhau | Sửa DSL rồi regenerate/publish |
| Dùng credentials write trong consumer test | Tăng quyền không cần thiết | Token read-only cho REMOTE consumer |

## 17. Ví dụ quyết định cho ba môi trường

Một nhóm phát triển consumer có thể quy định:

| Môi trường | Mode | Version | Lý do |
|---|---|---|---|
| Developer laptop, provider vừa build | LOCAL | Version snapshot cụ thể vừa install | Vòng lặp nhanh giữa hai project |
| Consumer unit/contract test module | CLASSPATH | Dependency version pin | Build khai báo rõ stub input |
| CI integration job | REMOTE | Version release pin | Agent sạch lấy artifact từ nguồn dùng chung |
| CI exploratory job | REMOTE | Selector động theo policy | Phát hiện thay đổi stub mới, không dùng làm release gate chính |

Đây là một policy minh họa, không phải quy tắc bắt buộc cho mọi dự án. Có team dùng REMOTE cho toàn bộ CI và developer; có team đóng gói stub vào test dependency để chạy offline. Điều cần thiết là mode, version và nguồn artifact phải được xác định rõ, có thể tái hiện và phù hợp với mục tiêu của job.

## 18. Checklist trước khi chạy consumer test với Stub Runner

- [ ] Xác định mode đang dùng: CLASSPATH, LOCAL hay REMOTE.
- [ ] Coordinates gồm đúng groupId, artifactId, version, classifier và port theo format SCC version.
- [ ] Stub artifact được tạo từ contract revision mà provider đã xác minh.
- [ ] Với CLASSPATH, stub dependency nằm trên test runtime classpath.
- [ ] Với LOCAL, artifact đã được install vào đúng local Maven repository.
- [ ] Với REMOTE, repository root trỏ đúng release/snapshot repository có artifact.
- [ ] REMOTE credentials có quyền read tối thiểu, được inject qua secret store.
- [ ] Version pin cho release gate; selector động chỉ dùng khi policy chấp nhận.
- [ ] Stub server start thành công và port không xung đột.
- [ ] Consumer client base URL trỏ tới stub server thay vì provider thật.
- [ ] Nhiều provider stubs có IDs/ports được phân biệt rõ.
- [ ] CI agent sạch không phụ thuộc artifact cài thủ công trên máy developer.
- [ ] Khi lỗi, phân biệt resolution/network/port/config với body mismatch.
- [ ] Không coi Stub Runner success là provider verification PASS.
- [ ] Không nhầm SCC stub artifact với Pact Broker Pact/verification record.

**Ghi nhớ:** CLASSPATH lấy stub từ dependency/resource trên classpath; LOCAL resolve stub artifact từ local Maven repository; REMOTE tải artifact từ repository từ xa. Chọn mode theo nơi artifact được quản lý: dependency pin sẵn, vòng lặp local hay pipeline dùng chung. Dù mode nào, hãy pin version cho release gate, bảo đảm consumer thực sự gọi stub server và giữ provider verification như một bước riêng. Khi phân biệt rõ nguồn stub với bằng chứng compatibility, Stub Runner giúp consumer test ổn định mà không tạo cảm giác an toàn giả về provider thật.
