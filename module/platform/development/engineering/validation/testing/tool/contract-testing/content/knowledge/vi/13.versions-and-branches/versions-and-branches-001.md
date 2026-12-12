# Định danh phiên bản ứng dụng bằng commit hoặc build bất biến

Trong hệ thống microservice, câu hỏi **“checkout-service có tương thích với order-service không?”** chưa đủ chính xác để quyết định triển khai. Cần hỏi: **phiên bản cụ thể nào của checkout-service** đã tạo hợp đồng Pact, **phiên bản cụ thể nào của order-service** đã được xác minh với hợp đồng đó, và **phiên bản nào đang chạy trong môi trường đích**?

Nếu pipeline luôn công bố contract bằng version `main`, `latest` hoặc `dev`, các nhãn ấy sẽ trỏ đến mã khác nhau theo thời gian. Một Pact được sinh hôm qua có thể bị ghi nhận cùng “version” với Pact hôm nay; kết quả provider verification từ build cũ có nguy cơ bị diễn giải thành bằng chứng của build mới. Đây là lỗi quản lý danh tính phiên bản, không phải lỗi matcher.

Trong Pact Broker, **application version** (*phiên bản participant*) là khóa nhận diện một bản mã ứng dụng cụ thể dùng khi sinh pact hoặc xác minh pact. Bài học tập trung vào cách tạo khóa nhận diện **bất biến** từ Git commit hoặc định danh build phát hành duy nhất, cách gắn nó với artifact, cách phân biệt **branch** với **version**, và cách duy trì tính truy xuất nguồn gốc trong CI/CD Java/Spring.

Phạm vi học tập gắn với **Pact JVM, Pact Broker và Spring Cloud Contract**: mã consumer sinh hợp đồng, provider xác minh và công bố kết quả, các nhánh phát triển được chọn phù hợp, sau đó pipeline quyết định khả năng triển khai. Mục tiêu không phải đặt tên bản phát hành đẹp mà là giữ được một chuỗi bằng chứng chính xác từ **source → build → contract → verification → deployment**.

## 1. “Phiên bản ứng dụng” nghĩa là gì trong Pact Broker?

Một cặp consumer–provider thường có các đối tượng:

| Đối tượng | Ví dụ | Ý nghĩa |
|---|---|---|
| Consumer participant | `checkout-service` | Ứng dụng sử dụng API |
| Consumer application version | `git-7d21f0...<sha-đầy-đủ>` | Bản consumer đã sinh Pact |
| Provider participant | `order-service` | Ứng dụng cung cấp API |
| Provider application version | `build-1842-git-93a4...` | Bản provider được verification |
| Branch | `main`, `release/2.3` | Nhánh nguồn mà version xuất phát |
| Pact artifact | Pact JSON cho `checkout-service → order-service` | Kỳ vọng của consumer tại một version |
| Verification result | Pass/fail với provider version xác định | Bằng chứng provider đáp ứng pact cụ thể |
| Environment | `staging`, `production` | Nơi một version đã được triển khai hoặc release |
| Artifact identity | Image digest hoặc checksum JAR | Bytes có thể truy xuất của bản build triển khai |

**Application version không phải tên branch, không phải phiên bản Pact Specification, và không phải phiên bản thư viện Pact JVM.** Một ứng dụng `checkout-service` ở commit A có thể dùng Pact JVM phiên bản X và sinh pact theo Pact Specification V3; ba giá trị đó có ý nghĩa hoàn toàn khác nhau.

Mục tiêu chính của Pact Broker là lưu các hợp đồng và kết quả verification theo **participant/version**. Từ đó, các công cụ như `can-i-deploy` có thể xét bằng chứng tương thích của các phiên bản và trạng thái triển khai/release liên quan khi dữ liệu đã được công bố đầy đủ.

## 2. Vì sao tên nhánh và “latest” không phải version bất biến?

### 2.1. Branch là con trỏ có thể thay đổi

Ví dụ Git branch `main` di chuyển theo thời gian:

~~~text
Thứ Hai:
  main -> commit A
  checkout-service ở commit A
  Pact: GET /v1/orders/{id}, response 200

Thứ Ba:
  main -> commit B
  checkout-service ở commit B
  Pact: GET /v2/orders/{id}, response 200

Thứ Tư:
  main -> commit C
  checkout-service ở commit C
  Pact: thêm yêu cầu field "currency"
~~~

Nếu tất cả ba lần publish đều khai báo `consumer-app-version=main`, người quan sát không thể hiểu rõ **bản consumer nào** tạo ra nội dung nào. Các công cụ có thể có cơ chế quản lý revision riêng, nhưng **không nên dựa vào một tên version tái sử dụng để thay thế danh tính build**.

Đúng hơn:

~~~text
Branch: main
  ├─ Version A: <commit-A> → Pact A
  ├─ Version B: <commit-B> → Pact B
  └─ Version C: <commit-C> → Pact C
~~~

**Branch mô tả dòng phát triển; version mô tả một bản cụ thể trên dòng đó.** Branch giúp chọn các pact liên quan; version giúp bảo toàn quan hệ với mã, artifact và verification.

### 2.2. Những nhãn dễ gây sai lệch

| Nhãn dùng làm version | Vì sao không phù hợp | Cách thay |
|---|---|---|
| `main`, `develop` | Ref thay đổi sau mỗi commit | Commit SHA hoặc build ID duy nhất; branch lưu riêng |
| `latest` | Tag/container ref luôn có thể trỏ sang artifact mới | Image digest hoặc version cụ thể |
| `SNAPSHOT` chung | Nhiều build có thể cùng tên | Build version có run ID và provenance |
| `local`, `dev` | Nhiều developer và CI job trùng tên | ID dành riêng cho từng lần build |
| `2026-12-12` | Một ngày có thể nhiều build | Thêm ID pipeline hoặc commit |
| `v2.3.0` tái sử dụng | Một tag có thể bị di chuyển hoặc artifact bị xây lại | Bảo vệ tag và gắn commit + artifact digest |
| SHA rút gọn quá ngắn | Có thể gây nhập nhằng khi repository lớn | Dùng SHA đầy đủ hoặc độ dài được quản trị |

Một tên bản phát hành như `2.3.0` **có thể dùng làm version** nếu quy trình bảo đảm nó chỉ trỏ tới **một mã/artifact bất biến**. Vấn đề không nằm ở cú pháp, mà ở chính sách có cho phép ghi đè/di chuyển hay không.

## 3. Chiến lược A — dùng Git commit SHA

Một Git commit được nhận diện bởi object ID; ví dụ dạng 40 ký tự hex đối với repository dùng SHA-1:

~~~text
checkout-service
branch = main
commit = 7d21f0c6a1b24d849e7f731bfa62c4e0d9815a32
version = 7d21f0c6a1b24d849e7f731bfa62c4e0d9815a32
~~~

Trong một CI checkout đúng commit và build sạch, **Git SHA đầy đủ** là lựa chọn phổ biến, dễ tra lịch sử và có thể tái tạo nguồn của một version. Một pipeline thường lấy Git SHA từ metadata của CI hoặc lệnh:

~~~bash
git rev-parse HEAD
~~~

Lệnh minh họa cho người học; trong bài học không cần thực thi. Nếu dùng CI provider (GitHub Actions, GitLab CI, Jenkins...), nên ưu tiên **biến định danh commit chính xác của job**. Đừng lấy SHA từ trạng thái branch sau khi job đã bắt đầu, vì branch có thể đã di chuyển.

### 3.1. Cam kết mà commit SHA thực sự mang lại

Commit SHA nhận diện snapshot Git: code và một phần cấu hình được lưu trong Git. Nó **không tự chứng minh JAR/container build ra luôn có cùng bytes**. Hai build từ một commit có thể khác vì:

- Dependency không khóa phiên bản hoặc repository dependency đổi nội dung.
- Base image tag như `eclipse-temurin:21` được cập nhật.
- Build chèn timestamp, random UUID hoặc thông tin môi trường.
- Generated code/configuration từ nguồn bên ngoài thay đổi.
- Một profile build khác tạo artifact khác dù source giống nhau.
- CI build với biến môi trường hoặc feature flag khác.

Vì vậy, với mục tiêu **bản ứng dụng đang kiểm thử bằng đúng bản sẽ triển khai**, commit SHA cần được liên kết với **artifact identity** như checksum JAR hoặc image digest, hoặc quy trình reproducible build kiểm soát chặt đầu vào.

### 3.2. Điều kiện dùng SHA làm Pact application version

Dùng commit SHA nếu:

1. Cả consumer Pact test và artifact consumer đều được build từ **cùng checkout commit**.
2. Provider verification chạy trên provider binary của **đúng commit đã khai báo**.
3. Mỗi commit không bị dùng để gắn bừa nhiều bản build có **hành vi contract khác nhau**.
4. Pipeline lưu image digest/JAR checksum để biết chính artifact nào được triển khai.
5. Các lệnh publish sử dụng SHA của **mã dịch vụ tương ứng**, không phải SHA ngẫu nhiên của một repository orchestration khác.

Nếu monorepo chứa nhiều service, commit SHA toàn repository có thể được dùng cho các service cùng source snapshot. Tuy vậy, mỗi service vẫn là một **participant riêng** trong Pact Broker. Nếu chỉ một module thay đổi, nhiều service có thể có cùng commit SHA trong tên version, nhưng không có nghĩa chúng là cùng một ứng dụng hoặc cùng artifact.

### 3.3. Commit SHA ở pull request

Một số CI tạo **merge commit tạm** để test PR trên kết quả hợp nhất giả định. SHA đó khác với SHA của HEAD trên feature branch. Đây không nhất thiết là lỗi, nhưng phải chọn đúng điều cần chứng minh:

- Nếu đang test **merge result**, version nên nhận diện chính source tree/build merge result ấy.
- Nếu đang publish contract của **feature branch HEAD**, version và branch nên phản ánh đúng HEAD được build.
- Không được publish Pact của merge result dưới SHA của feature HEAD rồi coi hai mã là giống nhau.

Một quy tắc an toàn: **lấy version từ nguồn thực sự được build và đã chạy test**, và giữ provenance của commit gốc, merge commit và PR riêng nếu pipeline cần.

## 4. Chiến lược B — dùng định danh build bất biến

Không phải hệ thống nào cũng muốn application version bằng commit SHA. Một lựa chọn khác là dùng **build ID duy nhất**, ví dụ:

~~~text
participant = order-service
branch = release/2.3
gitCommit = 93a4...<SHA đầy đủ>

CI run = 1842
CI attempt = 2
applicationVersion = order-service-1842-2
artifactDigest = sha256:...<digest của image thực>
~~~

Build ID phải **duy nhất trong phạm vi tổ chức và công cụ phát hành**. Nếu hai pipeline khác nhau đều bắt đầu đếm từ 1, dùng một số `1842` đơn độc có thể trùng. Có thể đưa vào participant, pipeline identifier, run number và attempt hoặc một định danh artifact/release được cấp tập trung.

### 4.1. Cần phân biệt build run và retry

Hai lần chạy lại một job có thể cùng mã nhưng khác đầu ra hoặc khác môi trường. Nếu CI dùng **run ID** cho cả lần chạy thử lại, phải xác định điều đó có đủ đảm bảo tính bất biến không. Một công thức gợi ý:

~~~text
<service>-<pipeline-id>-<run-id>-<attempt>
~~~

Không bắt buộc mọi hệ thống dùng công thức này. Điều bắt buộc là **không có hai artifact khác nhau cùng được tuyên bố là một version** nếu chúng có thể dẫn đến kết quả contract khác nhau.

Nếu CI có **immutable build number** duy nhất cho mỗi lần build, chỉ số build đã có thể đủ. Quan trọng hơn tên là liên kết có thể kiểm chứng:

~~~text
Application version
  ↕
Git commit
  ↕
Build run / configuration
  ↕
Image digest hoặc JAR checksum
  ↕
Pact artifact / verification result
  ↕
Deployment record
~~~

### 4.2. Khi nào ưu tiên build ID hơn SHA?

Dùng build ID có lợi nếu:

- Cùng commit có thể tạo nhiều bản với cấu hình hoặc dependency khác nhau.
- Cần phân biệt rebuild/retry có artifact khác.
- CI dùng pipeline version có ý nghĩa vận hành rõ ràng.
- Đã có hệ thống artifact repository bảo đảm build không thể bị ghi đè.
- Một release được xây từ nhiều nguồn Git/submodule hoặc generated inputs.

Nhược điểm là nhìn build ID không biết ngay commit nào; vì vậy cần lưu metadata SHA và nguồn artifact. Ngược lại, dùng SHA có lợi cho khả năng tra cứu code nhanh nhưng đòi quản lý chính xác tính nhất quán của build.

## 5. Quan trọng: một version phải ánh xạ ổn định tới một bản ứng dụng

Bất biến không chỉ là “chuỗi version không thay đổi”. Bất biến về ngữ nghĩa nghĩa là:

> Với một participant và application version cụ thể, ta luôn biết **mã và artifact nào** đã sinh pact hoặc được provider verification, và không thể âm thầm thay thế chúng bằng bản khác.

Ví dụ vi phạm:

~~~text
Thứ Hai:
  checkout-service version = 2.3.0-SNAPSHOT
  Artifact A
  Pact A

Thứ Ba:
  checkout-service version = 2.3.0-SNAPSHOT
  Artifact B (khác API)
  Pact B

Thứ Tư:
  order-service verification được gắn version provider B
  nhưng test lại chạy container tag latest trỏ tới provider C
~~~

Chỉ riêng một bước sai đã làm chuỗi bằng chứng thiếu tin cậy. Nếu consumer version bị tái dùng khi Pact thay đổi, lịch sử kỳ vọng của consumer khó được hiểu chính xác. Nếu provider version không trùng artifact đang kiểm thử, verification result có thể bị dùng sai khi đánh giá phát hành.

**Quy tắc vận hành:** một **build đã được kiểm thử** nên được **promote cùng artifact** qua các môi trường, thay vì rebuild lại từ cùng tên commit rồi mong bytes vẫn giống nhau.

## 6. Phân biệt version, branch, tag và environment trong Pact Broker

Có bốn câu hỏi độc lập:

| Câu hỏi | Trả lời bằng | Ví dụ |
|---|---|---|
| Đang nói về bản code/build nào? | **Application version** | Full commit SHA hoặc immutable build ID |
| Bản đó đến từ dòng phát triển nào? | **Branch** | `main`, `release/2.3`, `feature/checkout-v2` |
| Bản đó được phát hành dưới tên nào? | **Git/release tag** | `v2.3.0` được bảo vệ |
| Bản đó hiện chạy ở đâu? | **Environment/deployment record** | `production`, `staging` |

Những thuộc tính này không nên được nhồi vào một trường. Version có thể chứa thông tin branch để dễ đọc, nhưng **branch vẫn nên được công bố như metadata riêng** khi công cụ hỗ trợ.

Một feature branch có nhiều commit; một commit có thể được xây và deploy vào nhiều môi trường; một release tag trỏ đến một commit; một environment thay đổi bản được deploy theo thời gian.

~~~mermaid
flowchart TD
  B["Branch: main<br/>con trỏ di động"] --> C1["Commit A"]
  B --> C2["Commit B"]
  C2 --> R["Build run #1842"]
  R --> I["Image digest cố định"]
  R --> V["Pact application version"]
  V --> PB["Pact Broker<br/>pact/verification"]
  I --> S["Staging"]
  I --> P["Production"]
  S --> D["Deployment record"]
  P --> D
  D --> PB
~~~

Không nên diễn giải việc có branch `production` nghĩa là application version đang chạy trong production. Trạng thái triển khai phải được ghi nhận riêng theo cơ chế của Pact Broker/CI phù hợp.

## 7. Ví dụ consumer Pact Java/Spring: tạo version đúng

Giả sử **checkout-service** có Pact consumer test trong JUnit 5, viết các interaction bằng Pact JVM rồi sinh artifact JSON. Pipeline cần lấy version từ chính source/build checkout-service, không dùng tên branch làm version.

Ví dụ về các biến metadata:

~~~text
PACT_CONSUMER_NAME = checkout-service
GIT_COMMIT         = 7d21f0c6a1b24d849e7f731bfa62c4e0d9815a32
GIT_BRANCH         = feature/payment-status
BUILD_ID           = 2451
APPLICATION_VERSION= 7d21f0c6a1b24d849e7f731bfa62c4e0d9815a32
PACT_BROKER_BASE_URL = <URL của Pact Broker>
PACT_BROKER_TOKEN    = <secret do CI cung cấp>
~~~

Các giá trị trên là ví dụ, không phải environment đang dùng thật. `APPLICATION_VERSION` được tính **một lần** ở đầu job và tái sử dụng qua build, consumer test và publish. Nếu có bước khác checkout source giữa chừng, cần xác minh version vẫn nhận diện đúng nguồn Pact.

### 7.1. Khái niệm publish Pact lên Broker

Sau khi Pact JVM sinh các file JSON vào thư mục build (ví dụ **build/pacts**, tùy công cụ), Pact Broker CLI có thể công bố chúng với consumer version và branch.

Ví dụ lệnh dạng minh họa, cần đối chiếu cú pháp và phiên bản Pact Broker CLI được khóa trong dự án:

~~~bash
pact-broker publish ./build/pacts   --consumer-app-version "$APPLICATION_VERSION"   --branch "$GIT_BRANCH"   --broker-base-url "$PACT_BROKER_BASE_URL"   --broker-token "$PACT_BROKER_TOKEN"
~~~

Với các công cụ khác, có thể cấu hình publish thông qua plugin Gradle/Maven hoặc task CI, nhưng **ngữ nghĩa** không thay đổi:

- Participant là consumer đã chạy test.
- Version là commit/build bất biến.
- Branch là branch metadata riêng.
- Các file Pact thực sự đến từ consumer test của version đó.
- Token Broker đến từ CI secrets, không hard-code trong repository.

**Không dùng `--consumer-app-version main`** chỉ vì CI đang checkout nhánh main. Cũng không publish một Pact được lấy từ cache của version cũ dưới version mới mà không có cơ chế xác minh nguồn.

### 7.2. Nguồn build metadata trong GitHub Actions / GitLab / Jenkins

Mỗi nền tảng có biến riêng:

| Nền tảng | Giá trị cần tìm | Cần thận trọng |
|---|---|---|
| GitHub Actions | Commit đã checkout, run ID, run attempt, ref/branch | PR merge SHA có thể khác HEAD của PR |
| GitLab CI | Commit SHA, pipeline ID/job ID, branch | Pipeline chạy trên tag hoặc merge request có ngữ nghĩa ref khác |
| Jenkins | Commit SHA từ SCM checkout, build number, job identifier | Build number có thể trùng giữa các job khác nhau |
| CI tự quản | Revision/commit được checkout, build record ID | Không suy version từ branch thay vì source đã build |

Trong project sử dụng build cache, phải bảo đảm artifact Pact được sinh cho revision hiện tại. Một thư mục build còn sót có thể khiến pipeline publish cả Pact của interaction đã bị xóa. Quy trình publish cần chỉ lấy những file từ task consumer test đã chạy và quản lý output lifecycle phù hợp.

## 8. Provider verification: version phải thuộc build đang chạy

Pact provider verification trong Java/Spring có thể được viết bằng JUnit 5, tải pact từ Pact Broker và xác minh bằng HTTP target tới Spring Boot server thật. Một ví dụ cấu trúc:

~~~java
@Provider("order-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void beforeEach(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order ORD-42 is paid")
    void orderIsPaid() {
        // Chuẩn bị dữ liệu fixture của provider.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

Các annotation và class ở đây minh họa **đường verification**; dự án cần dependency/import và cấu hình nguồn pact phù hợp với phiên bản Pact JVM. Điều liên quan trực tiếp tới bài học là **version gắn với kết quả verification phải đúng version của provider đang chạy trong test**.

Một số Pact JVM integration sử dụng cấu hình như `pact.provider.version` và `pact.verifier.publishResults` để công bố version/kết quả; cách cấu hình qua system property, Gradle, Maven hay environment tùy setup và phiên bản. Hãy đối chiếu tài liệu của bộ công cụ đang dùng trước khi áp dụng.

### 8.1. Ví dụ mapping trong CI

~~~text
order-service source checkout:
  commit: 93a4... (SHA đầy đủ)

Build:
  build-id: 1842
  artifact: registry.example/order-service@sha256:<digest>

Verification:
  provider-name: order-service
  provider-version: order-service-1842-1
  test-target: đúng Spring Boot instance từ artifact build 1842
  selected pact: từ các consumer version cần hỗ trợ

Publish result:
  provider-version: order-service-1842-1
  result: pass/fail theo từng pact
~~~

Không nên thực hiện:

~~~text
Provider verification chạy artifact build #1842
Nhưng provider version báo cho Broker lại là "main"
Hoặc báo là build #1843
~~~

Lúc đó, một phiên bản **không được kiểm tra** có thể bị hiểu nhầm là đã xác minh. Cần lưu metadata version ở một nơi trong pipeline và truyền nhất quán cho verifier, publish result và deployment.

### 8.2. Khi test chạy source khác artifact deploy

Nếu provider verification chạy một Spring Boot instance từ source checkout A nhưng release pipeline sau đó rebuild container từ source A với dependency mới và deploy B, Pact Broker chỉ có bằng chứng cho bản được kiểm tra, không mặc nhiên cho B.

Cách mạnh hơn là:

1. Xây **một artifact bất biến**.
2. Chạy verification trên đúng build/artifact ấy hoặc cùng lớp code đầu ra theo chính sách được bảo đảm.
3. Ghi SHA/digest và build metadata.
4. Promote **chính artifact** đó tới staging/production.
5. Ghi nhận deployment theo application version đúng.

Đây là sự khác biệt giữa **source identification** và **release provenance**.

## 9. Sử dụng branch để chọn Pact mà không phá vỡ versioning

Pact Broker có cơ chế chọn những phiên bản consumer liên quan khi provider verify, dựa trên branch/tag/deployment selectors tùy phiên bản Broker và Pact JVM. Chính sách thông dụng:

- Xác minh các pact của consumer hiện **đang triển khai hoặc được release** trong môi trường cần hỗ trợ.
- Xác minh pact mới nhất của branch chính của consumer.
- Có thể xác minh các pact của feature branch/PR để cho phản hồi sớm.
- Dùng các cơ chế pending/WIP khi phù hợp để chuyển đổi dần mà không khiến thay đổi mới làm gián đoạn toàn bộ provider build; phải hiểu rõ ý nghĩa của pass/fail trong policy.

Điều quan trọng: **branch là bộ lọc chọn các application version**, không phải application version. Ví dụ:

~~~text
checkout-service
  Branch main:
    Version C100 → Pact P100
    Version C101 → Pact P101

  Branch feature/new-currency:
    Version F200 → Pact PF200

  Production:
    Deployed version C100
~~~

Một provider build mới có thể cần verify **P100** (để bảo vệ consumer đang chạy production) và **P101/PF200** (để chuẩn bị tích hợp sắp tới), tùy chính sách. Chỉ kiểm tra Pact mới nhất trên main chưa chắc bảo vệ những consumer đã deploy trước đó, nếu chúng vẫn phụ thuộc hành vi cũ.

Tương tự, việc PR verification fail với một pact chưa deploy cần được hiểu theo chính sách phát hành: điều đó cho biết provider chưa đáp ứng kỳ vọng mới, nhưng có thể chưa có breaking change đối với consumer đang chạy. Không nên sửa application version bằng tên feature branch để phân biệt hai trạng thái này.

## 10. Can-I-Deploy cần version và dữ liệu môi trường chính xác

Ví dụ, trước khi deploy checkout-service version **C101** vào production, cần biết provider version đang chạy có từng được xác minh với Pact của **C101** hay chưa.

Một phép tra cứu ở mức khái niệm:

~~~text
Can checkout-service version C101 deploy to production?

Broker biết:
  checkout-service C101 -> Pact P101
  order-service P45 -> verification P101: PASS
  order-service P45 -> currently deployed in production

Kết luận: bằng chứng contract tương thích đã có
           (còn tùy quy tắc và dữ liệu môi trường đang quản lý)
~~~

Nếu verification thuộc **order-service P44** nhưng production đã lên **P45** chưa được kiểm tra, không nên tự dùng kết quả P44 thay cho P45. Nếu checkout-service được deploy với một artifact khác version C101 đã công bố Pact, cũng không thể dựa hoàn toàn vào kết quả C101.

Ví dụ cú pháp CLI minh họa cho quyết định trước khi triển khai, cần sử dụng phiên bản CLI và cách xác thực phù hợp:

~~~bash
pact-broker can-i-deploy   --pacticipant checkout-service   --version "$APPLICATION_VERSION"   --to-environment production   --broker-base-url "$PACT_BROKER_BASE_URL"   --broker-token "$PACT_BROKER_TOKEN"
~~~

Lệnh chỉ đáng tin khi các kết quả verification, application version và deployment/release records cần thiết đã được Broker ghi nhận. **Can-I-Deploy không tự chạy provider test** và không thay thế security, performance hay smoke tests.

### 10.1. Record deployment sau khi triển khai thực tế

Khi deployment thành công, pipeline có thể công bố phiên bản đã deploy bằng công cụ Broker CLI hoặc API thích hợp. Ví dụ minh họa:

~~~bash
pact-broker record-deployment   --pacticipant checkout-service   --version "$APPLICATION_VERSION"   --environment production   --broker-base-url "$PACT_BROKER_BASE_URL"   --broker-token "$PACT_BROKER_TOKEN"
~~~

Phải ghi **sau khi phiên bản ấy thực sự được triển khai thành công**, theo chính sách release của hệ thống. Không được record deployment chỉ vì CI build xanh nhưng chưa deploy. Khi rollback, cũng phải phản ánh bản đang chạy theo cơ chế quản lý môi trường phù hợp.

Một nhãn branch `main` không thể thay thế cho deployment record. Không nên nói “production đang ở main” khi chính xác phải là “production đang chạy application version C100, image digest D100”.

## 11. Bảng so sánh commit SHA, build ID, SemVer và image digest

| Định danh | Bất biến khi có quy trình đúng? | Điểm mạnh | Giới hạn cần quản lý |
|---|---|---|---|
| **Git commit SHA đầy đủ** | Có đối với nội dung Git được tham chiếu | Tra source dễ; có trong mọi Git CI | Một commit có thể tạo nhiều artifact khác nhau |
| **Build ID duy nhất** | Có khi không tái sử dụng hoặc ghi đè | Phân biệt rebuild, run và attempt | Phải truy ra source SHA, config, artifact |
| **SemVer release tag** | Có nếu tag/artifact được bảo vệ và không sửa | Dễ giao tiếp với nhóm phát hành | Dễ bị dùng lại nếu không có chính sách |
| **Docker image tag** | Không mặc định | Thuận tiện cho deploy | Tag mutable, ví dụ latest hoặc release đổi đích |
| **Image digest** | Có cho nội dung image xác định | Nhận diện chính xác image bytes | Không tự diễn đạt branch và phiên bản source |
| **Branch name** | Không | Chọn dòng phát triển | Luôn có thể thay đổi |
| **Timestamp** | Không bảo đảm duy nhất | Dễ xem lịch | Trùng khi build song song; timezone/clock sai |

Một cách thiết kế tốt là **dùng application version dạng SHA hoặc build ID** trong Pact Broker, đồng thời lưu **artifact digest** ở build/deploy provenance. Không nhất thiết phải đưa toàn bộ digest vào chuỗi version, miễn ánh xạ version→artifact ổn định và truy xuất được.

Đối với ứng dụng Java/Spring, Maven artifact `groupId:artifactId:version` hoặc Gradle project version là nhãn phát hành hữu ích, nhưng nếu version có hậu tố SNAPSHOT hoặc artifact repository cho ghi đè, nó chưa đáp ứng yêu cầu bất biến. Có thể bổ sung build metadata hoặc dùng build number đầy đủ để đảm bảo mỗi binary có identity riêng.

## 12. Các bẫy khi ứng dụng có nhiều module và nhánh song song

### 12.1. Monorepo có nhiều service

Giả sử một Git repository chứa:

~~~text
services/
  checkout-service/
  order-service/
  notification-service/
~~~

Commit R có thể thay đổi chỉ checkout-service. Cả ba service có thể dùng R làm Git revision reference nhưng không tự nhiên có nghĩa cả ba đã được **build và test** từ R.

Cần tách:

~~~text
checkout-service:
  pactVersion = R
  artifactDigest = D-checkout-R
  consumer Pact tests đã chạy

order-service:
  providerVersion = B-order-847
  artifactDigest = D-order-847
  provider verification đã chạy
~~~

Không publish một verification result cho order-service version R nếu job đó không thực sự build và verify order-service từ revision R. Danh tính participant + version phải gắn với công việc đã diễn ra.

### 12.2. Feature branch bị rebase

Rebase thay đổi lịch sử commit SHA. Những commit cũ có thể không còn là HEAD sau rebase, nhưng Pact đã được công bố dưới version cũ vẫn phản ánh bản đã từng được build.

Không nên “sửa” application version cũ thành SHA mới bằng tay. Hãy sinh và publish Pact từ commit mới với version mới, đồng thời chọn pact mới nhất của branch theo cơ chế Broker nếu phù hợp. Lịch sử cũ không nhất thiết phải xóa; chính sách cleanup/retention thuộc vận hành Broker.

### 12.3. Build tag di chuyển hoặc container tag bị ghi đè

Nếu `registry.example/checkout:latest` trỏ từ image D1 sang D2, deployment khai báo `latest` không chứng minh nó đang dùng artifact nào. Pipeline cần resolve digest hoặc bản release immutable. Với Git tag, tương tự: bảo vệ tag và giữ mapping tag→commit để tránh một release version có nhiều nghĩa.

### 12.4. Pact publication từ một build “sai SHA”

Ví dụ job checkout commit A, nhưng script đọc `origin/main` sau khi branch đã di chuyển tới B và dùng SHA B làm version. Kết quả là Pact của A bị gắn nhãn B. Đây là lỗi **provenance** khó phát hiện vì lệnh publish vẫn thành công.

Cách phòng: nhận phiên bản từ checkout commit của job ở thời điểm test, không query ref mutable bên ngoài. Giữ metadata đó cùng build artifact để các job downstream không phải suy lại.

## 13. Tình huống minh họa: breaking change được phát hiện đúng phiên bản

Giả sử `checkout-service` đang chạy production ở version C100 và dùng:

~~~http
GET /v1/orders/ORD-42
Accept: application/json
~~~

Kỳ vọng response chứa:

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "currency": "VND"
}
~~~

Một phiên bản mới của `order-service` là P501 muốn bỏ field `currency`.

| Bước | Artifact/version | Bằng chứng |
|---|---|---|
| Consumer C100 | Pact yêu cầu `currency` | Đã publish với C100 |
| Provider P500 | Trả `currency` | Verification pass với pact C100 |
| Provider P501 | Bỏ `currency` | Verification fail với pact C100 |
| Pre-deploy P501 | C100 vẫn đang chạy production | Không thể coi P501 tương thích với C100 |
| Hướng xử lý | Khôi phục `currency`, hoặc phối hợp nâng consumer | Phát hành theo trình tự có bằng chứng |

Nếu thay vì C100 và P501, cả hai bên đều dùng version chung `main`, người xem có thể không phân biệt được **hợp đồng nào đang được production sử dụng** và **provider nào đang được deploy**. Nhận diện version bất biến làm breaking change có thể được truy nguyên cụ thể.

Một phản ví dụ khác: checkout-service C101 không còn cần field currency. Chỉ có pact C101 pass với P501 **không đủ** để triển khai P501 nếu C100 vẫn chạy production và chưa được chuyển đổi. Cần xem dữ liệu môi trường và các consumer versions thực tế liên quan.

## 14. Liên hệ với Spring Cloud Contract

Trong hệ Java/Spring, **Spring Cloud Contract (SCC)** có thể dùng Groovy/YAML DSL để tạo provider tests và sinh stub artifact. Ở đây, bản hợp đồng không nhất thiết được sinh từ Pact consumer test hay lưu trên Pact Broker, nhưng bài toán nhận diện phiên bản vẫn giống nhau.

Ví dụ một stub artifact:

~~~text
com.example.contracts:order-service-stubs:2.3.0
~~~

Nếu version `2.3.0` được upload lại nhiều lần với nội dung khác, consumer test hôm qua và hôm nay có thể chạy hai bản stub khác nhau dù cấu hình dependency giống hệt. Cần dùng immutable release version, artifact repository policy và checksum hoặc version có build metadata nếu artifact mang tính snapshot.

Một luồng SCC có thể là:

~~~text
Contract DSL versioned in Git
  -> generated provider tests trên build P
  -> build provider verified
  -> publish stubs với artifact identity bất biến
  -> consumer test pin đúng stub version
~~~

Pact và SCC khác nhau về cơ chế trao đổi contract, nhưng cùng có yêu cầu **không được dùng nhãn mutable để chứng minh tương thích của một binary cụ thể**.

Nếu một tổ chức dùng cả Pact Broker và SCC stub repository, cần quy ước độc lập nhưng nhất quán về commit, build ID và artifact digest. Không nên coi `pacticipant version` và `Maven artifact version` tự động giống nhau; có thể liên kết chúng qua metadata build.

## 15. Quy trình CI/CD đề xuất để bảo vệ tính bất biến

Một luồng tham khảo cho mỗi microservice:

~~~mermaid
flowchart TD
  S["Checkout source ở commit C"] --> A["Chọn application version V bất biến"]
  A --> B["Build artifact + ghi digest"]
  B --> T["Chạy unit/integration/contract tests"]
  T --> P["Publish Pact hoặc verification result theo V"]
  P --> G{"can-i-deploy<br/>tới môi trường đích?"}
  G -->|"Có đủ bằng chứng"| D["Promote đúng artifact đã test"]
  G -->|"Không/chưa đủ"| X["Dừng deploy, kiểm tra thiếu tương thích"]
  D --> E["Record deployment của V"]
~~~

Quy tắc áp dụng:

1. **Chọn một version một lần** tại đầu build. Không tự tính lại ở từng job khi branch có thể đổi.
2. **Gắn version vào toàn bộ output có liên quan:** JAR/container, test report, pact publish, provider verification, release metadata.
3. **Không ghi đè artifact** của một version đã phát hành; nếu rebuild khác, cấp version mới hoặc dùng quy trình được chứng minh tương đương.
4. **Chạy test trên bản build thật** sắp được promote, tránh xác minh mã A rồi deploy mã B.
5. **Publish Pact từ đúng test run** của consumer version.
6. **Publish provider verification cho đúng provider version** đã chạy.
7. **Cập nhật branch metadata** để Broker có thể tìm các version liên quan, nhưng không dùng branch thay version.
8. **Kiểm tra can-i-deploy** theo version và môi trường đích khi có đủ bản ghi.
9. **Record deployment** chỉ sau triển khai thực tế thành công; khi rollback cần cập nhật trạng thái chính xác.
10. **Giữ audit trail** gồm commit, build ID, artifact digest, timestamp và người/pipeline phát hành.

Lưu ý: luồng trên là kiến trúc tham khảo, không nhất thiết mỗi job đều thực hiện tất cả bước. Một hệ thống có thể chạy test trước khi đóng gói image hoặc có cơ chế provenance riêng; miễn bằng chứng verification vẫn gắn với **đúng mã/artifact triển khai**.

## 16. Cách phân tích sự cố version trong Pact Broker

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Pact mới “ghi đè” kỳ vọng cũ dưới cùng version | Reuse `main`/`SNAPSHOT` | Kiểm tra application version khi publish và commit thực |
| Provider verification pass nhưng deploy vẫn không chắc chắn | Kết quả gắn provider build khác | Đối chiếu provider version, artifact digest và deployment |
| Can-I-Deploy thiếu bằng chứng | Thiếu verification/deployment record hoặc selector sai | Kiểm tra participant/version và môi trường đích |
| Branch mới không thấy pact | Publish thiếu branch metadata hoặc selector không khớp | Kiểm tra branch đã công bố, consumer version |
| PR test Pact nhưng release source khác | SHA merge commit bị gắn nhầm feature SHA | Xác nhận Git checkout commit và CI metadata |
| Deploy image tag latest nhưng Broker lưu version V | Mutable tag trỏ image khác | Resolve image digest và đối chiếu build provenance |
| Rebuild cùng commit cho hành vi khác | Dependency/base image/config không khóa | Ghi build ID mới hoặc bảo đảm reproducible inputs |
| Stale Pact files từ cache | Thư mục Pact build chứa artifact cũ | Quản lý output test và chỉ publish artifact được sinh đúng run |
| Cùng build ID ở hai pipeline | ID chỉ duy nhất cục bộ | Thêm pipeline/repository identifier vào scheme |
| Kết quả provider test xanh với pact chưa deploy, pact đang deploy chưa được chọn | Selector chưa bao phủ consumer hiện hành | Bổ sung selection theo deployment/release records |

### Checklist điều tra nhanh

Khi một cổng tương thích cho kết quả khó hiểu, hãy truy theo chuỗi:

~~~text
Consumer participant?
  -> Consumer version cụ thể?
  -> Commit/build nào sinh pact?
  -> Nội dung Pact artifact nào?
  -> Provider version nào verify pact đó?
  -> Artifact/digest provider nào đã chạy test?
  -> Kết quả và thời điểm verification?
  -> Version nào đang ở môi trường đích?
  -> Can-I-Deploy đang xét đúng các version đó chưa?
~~~

Không nên sửa tên version thủ công để “khớp” một cặp kết quả. Nếu metadata sai, nên điều chỉnh pipeline và tạo bằng chứng verification đúng, thay vì diễn giải lại version cũ không có chứng cứ.

## 17. Bài thực hành tình huống: chọn định danh và giải thích lựa chọn

Một nhóm có ba ứng dụng:

- `web-checkout`: dùng GitHub Actions, build một lần cho mỗi commit.
- `order-service`: dùng Jenkins, một commit có thể được rebuild với image base được cập nhật.
- `billing-service`: có release SemVer `2.4.0`, tag đã được bảo vệ và artifact repository không cho ghi đè.

Đề xuất:

| Ứng dụng | Application version đề xuất | Metadata bổ sung |
|---|---|---|
| web-checkout | Full Git commit SHA | Run ID, branch, image digest |
| order-service | Build ID duy nhất theo pipeline/attempt | Full commit SHA, base image digest, artifact digest |
| billing-service | `2.4.0` nếu bất biến được bảo đảm; hoặc immutable build ID | Git tag/commit, JAR/image checksum |

Thử giải thích:

**Tình huống 1:** web-checkout ở commit C1 sinh Pact, nhưng CI publish với version `main`. Sau khi C2 được merge, vì sao verification trước đó không còn đủ rõ để quyết định phát hành C2? Vì tên `main` không nhận diện một bản code duy nhất.

**Tình huống 2:** order-service build P100 và P101 từ cùng commit nhưng khác dependency. Có nên dùng cùng SHA làm provider version cho cả hai? Nếu hành vi có thể khác, không nên gộp chúng thành cùng một version ứng dụng mà không có bảo đảm reproducibility; chọn build ID độc lập hoặc chứng minh artifact tương đương.

**Tình huống 3:** billing-service ở tag 2.4.0 và JAR checksum X đã verify. Có thể deploy JAR checksum Y dưới cùng tag 2.4.0 không? Nếu Y khác mà không được xác minh là tương đương theo quy trình, đó là vi phạm bảo đảm version→artifact.

**Tình huống 4:** checkout C100 đang chạy production; checkout C101 ở main đã có Pact mới. Provider P200 chỉ verify Pact C101. Có đủ căn cứ để deploy P200 không? Chưa, vì cần xem Pact của **consumer version đang chạy** và các phiên bản khác thực sự cần hỗ trợ.

**Tình huống 5:** rollout gặp lỗi, production rollback từ C101 về C100. Bằng chứng Broker sẽ có ý nghĩa gì nếu deployment record không được cập nhật? Quyết định tiếp theo có thể dựa trên một phiên bản không còn chạy; trạng thái môi trường cần phản ánh rollback thật.

## 18. Checklist áp dụng trong dự án Java/Spring

- [ ] Mỗi consumer/provider có participant name nhất quán; không dùng tên branch thay tên ứng dụng.
- [ ] Application version là **Git commit SHA hoặc immutable build ID**, không phải `latest`, `main` hay SNAPSHOT tái sử dụng.
- [ ] Version được xác định từ **source/build thực sự chạy test**, không đọc một ref đã di chuyển.
- [ ] Nếu dùng Git SHA, các đầu vào build khác cần được khóa hoặc artifact digest được lưu để truy xuất.
- [ ] Nếu dùng build ID, ID đủ duy nhất giữa pipeline, run và retry.
- [ ] Version không đổi khi promote **cùng artifact** qua staging và production.
- [ ] Pact publish dùng version và branch **ở hai trường khác nhau** theo khả năng CLI/plugin.
- [ ] Provider verification được gắn đúng version của binary/provider đang chạy.
- [ ] CI không publish Pact cũ từ cache dưới version mới.
- [ ] Các selector xét những Pact của consumer versions phải hỗ trợ, gồm những bản đang triển khai nếu chính sách yêu cầu.
- [ ] Can-I-Deploy được dùng theo version và môi trường với bằng chứng Broker đầy đủ.
- [ ] Deployment record chỉ phản ánh bản triển khai thành công, bao gồm rollout và rollback.
- [ ] Không công bố token Broker vào log; credentials đến từ hệ thống secrets.
- [ ] Release tag, Maven artifact và container tag có chính sách chống ghi đè tương xứng.
- [ ] Phân biệt **application version**, **Pact Specification version**, **Pact JVM library version** và **Spring Cloud Contract/stub version**.
- [ ] Khi test thất bại hoặc dữ liệu tương thích mơ hồ, truy ngược được commit, build, artifact, pact và kết quả verification.

**Kết luận:** Trong Pact Broker, version chỉ có giá trị khi nó nhận diện **một bản ứng dụng cụ thể và không bị tái sử dụng**. Git commit SHA giúp truy xuất mã; immutable build ID giúp phân biệt các lần xây dựng; artifact digest bổ sung bằng chứng về chính bytes đã phát hành. Branch và environment là các chiều thông tin khác, không phải version. Nếu công bố Pact, provider verification và deployment theo cùng một chuỗi định danh có thể kiểm chứng, hệ thống Java/Spring sẽ phát hiện và xử lý thay đổi phá vỡ tích hợp chính xác hơn, đồng thời tránh dùng kết quả test của một build để hợp thức hóa việc triển khai build khác.

