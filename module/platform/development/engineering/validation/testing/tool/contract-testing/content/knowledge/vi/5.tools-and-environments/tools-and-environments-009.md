# Chuẩn bị môi trường chạy cục bộ bằng Docker khi cần

## 1. Docker có phải điều kiện bắt buộc để học contract testing?

**Không.** Để bắt đầu với kiểm thử hợp đồng (*contract testing*), một dự án Java/Spring có thể chạy trực tiếp trên máy phát triển:

- Consumer test dùng Pact JVM tạo **Pact Mock Server** trong quá trình chạy JUnit, gửi HTTP request từ client thật và sinh pact file.
- Provider verification có thể khởi động Spring Boot bằng `@SpringBootTest` hoặc trỏ tới một provider local đang chạy, rồi xác minh pact file trong thư mục hoặc hợp đồng lấy từ Broker.
- Spring Cloud Contract có thể sinh và chạy provider test, tạo stub với cấu hình build thích hợp, không bắt buộc phải đóng gói mọi dịch vụ thành container.

Docker trở nên hữu ích khi bài thực hành cần **hạ tầng phụ thuộc có thể tạo và hủy nhanh**, chẳng hạn Pact Broker để chia sẻ hợp đồng và kết quả xác minh, PostgreSQL để lưu dữ liệu Broker, hoặc một database riêng cho provider test. Docker giảm sự khác biệt giữa máy các thành viên và giúp môi trường dễ tái lập; nó không tự thay thế consumer test, provider verification hoặc logic chuẩn bị dữ liệu.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, mục tiêu là thực hành Pact JVM, Pact Broker và Spring Cloud Contract trong Java/Spring, cô lập dữ liệu, quản lý version hợp đồng, nhận diện thay đổi phá vỡ tương thích và kết nối CI/CD. Vì vậy, câu hỏi phù hợp không phải “làm sao container hóa toàn bộ hệ thống?” mà là **“đang thiếu phụ thuộc nào để hoàn thành vòng kiểm thử hợp đồng?”**

## 2. Chọn mức môi trường theo nhu cầu

Không nên dựng một hệ thống Docker Compose phức tạp chỉ để chạy một consumer Pact test. Hãy chọn mức đơn giản nhất có thể tạo được bằng chứng mong muốn.

| Tình huống | Cần Docker? | Môi trường phù hợp | Bằng chứng thu được |
|---|---|---|---|
| Consumer tạo pact cho `GET /v1/inventory/{sku}` | Không | JUnit + Pact mock server chạy trong JVM | Client gửi request đúng và hiểu response mẫu |
| Provider Spring xác minh pact bằng fixture trong bộ nhớ | Không | Spring Boot test + Pact verifier | Provider thực thi interaction phù hợp |
| Provider phải dùng PostgreSQL thật thay vì H2 | Tùy | Testcontainers hoặc DB test local | Kiểm tra provider với database phù hợp hơn |
| Nhiều dự án cần công bố pact và verification độc lập | Có ích | Pact Broker + database trên Docker Compose hoặc Broker được quản lý | Hợp đồng, version và kết quả được chia sẻ |
| Thử `can-i-deploy` theo thông tin môi trường | Cần một Broker có dữ liệu phù hợp | Broker local, staging hoặc được quản lý | Đánh giá tương thích theo version đã ghi nhận |
| Consumer dùng stub thay provider trong test | Không bắt buộc | Mock/stub chạy trên JVM hoặc Pact stub server tùy workflow | Kiểm tra client với giao diện mô phỏng |
| Kiểm thử cả gateway, network policy, message broker thật | Thường hữu ích nhưng không phải luôn đủ | Hạ tầng container/test environment riêng | Kiểm tra thuộc tính tích hợp nằm ngoài phạm vi pact cơ bản |

**Nguyên tắc chọn:** lần chạy đầu có thể dùng Pact file cục bộ; thêm Broker khi cần quản lý nhiều phiên bản; chỉ container hóa các dependency cần tái lập. Mục tiêu thí điểm là một đường đi tin cậy từ consumer test đến provider verification, không phải số lượng container đã khởi động.

## 3. Kiến trúc cục bộ điển hình

Giả sử `order-service` tiêu thụ API `GET /v1/inventory/{sku}` của `inventory-service`.

~~~mermaid
flowchart LR
    subgraph Host["Máy phát triển"]
        CT["order-service: JUnit + Pact Mock Server"]
        PT["inventory-service: Spring Boot + Pact Verifier"]
        CL["Docker CLI / Compose"]
    end
    subgraph Docker["Docker Engine: mạng Compose nội bộ"]
        PB["Pact Broker :9292"]
        PG["PostgreSQL :5432"]
        PB --> PG
    end
    CT -->|"Publish pact qua localhost:9292"| PB
    PT -->|"Lấy pact và gửi verification"| PB
    CL --> Docker
    CT -.->|"Không cần container"| CT
~~~

Ở kiến trúc này, **ứng dụng Java/Spring chạy trên host**, còn Broker và PostgreSQL ở Docker. Từ máy host, các test truy cập Broker qua cổng được publish, ví dụ `http://localhost:9292`. Trong mạng Compose, container Broker gọi database bằng tên service, ví dụ `db:5432` — không phải `localhost:5432`.

Nếu cả consumer/provider cũng chạy trong container, URL lại khác: `localhost` trong container là chính container đó. Khi đó các service trên cùng mạng Compose có thể gọi Broker theo tên DNS dịch vụ, ví dụ `http://broker:9292`. Cần phân biệt hai tình huống trước khi cấu hình Pact JVM và Pact Broker.

## 4. Chuẩn bị công cụ trên máy phát triển

Trước khi dựng hạ tầng mẫu, môi trường nên có:

1. JDK phiên bản tương thích với ứng dụng Spring và Pact JVM.
2. Maven hoặc Gradle đã có dependency test của dự án; không cần cài Pact Mock Server như một dịch vụ riêng cho consumer JUnit test thông thường.
3. Docker Engine đang chạy; trên Windows và macOS thường thông qua Docker Desktop, trên Linux có thể sử dụng Docker Engine phù hợp.
4. Docker Compose v2 thông qua lệnh `docker compose` (có dấu cách), không mặc định là tiện ích `docker-compose` đời cũ.
5. Các cổng trên host dự kiến publish chưa bị ứng dụng khác chiếm; ví dụ `9292` cho Broker.
6. Khả năng tải image từ registry hoặc image đã có sẵn, nhất là trong mạng doanh nghiệp dùng proxy.

Một vài lệnh **để người học tự kiểm tra trên máy riêng**:

~~~powershell
docker version
docker info
docker compose version
~~~

`docker version` cho biết client/server tương ứng; nếu client có nhưng không kết nối được daemon, Compose sẽ không thể tạo container. Với Docker Desktop, cần đảm bảo engine đã khởi động. Trên Windows, điều kiện WSL 2/virtualization tùy cấu hình Docker Desktop và chính sách máy; không tự suy rằng mọi máy đều đã bật.

**Các lệnh trong bài chỉ là ví dụ hướng dẫn.** Không cần chạy Docker để đọc, viết hoặc kiểm tra tính tồn tại của hợp đồng ở bước đầu.

## 5. Ví dụ Docker Compose tối thiểu cho Pact Broker và PostgreSQL

Khi muốn thử publish pact, ghi verification và quản lý phiên bản từ máy cục bộ, có thể thiết kế một cấu hình Compose như sau. Đây là **nội dung mẫu** cho file giả định `compose.pact.yml` trong dự án thực hành, không phải yêu cầu tạo file đó khi chỉ đọc bài.

~~~yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: pact_broker
      POSTGRES_USER: pact
      POSTGRES_PASSWORD: local_pact_password
    volumes:
      - broker-db-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U pact -d pact_broker"]
      interval: 5s
      timeout: 3s
      retries: 15

  broker:
    image: pactfoundation/pact-broker:latest
    depends_on:
      db:
        condition: service_healthy
    environment:
      PACT_BROKER_DATABASE_ADAPTER: postgres
      PACT_BROKER_DATABASE_HOST: db
      PACT_BROKER_DATABASE_NAME: pact_broker
      PACT_BROKER_DATABASE_USERNAME: pact
      PACT_BROKER_DATABASE_PASSWORD: local_pact_password
      PACT_BROKER_BASE_URL: http://localhost:9292
      PACT_BROKER_PORT: "9292"
    ports:
      - "127.0.0.1:9292:9292"

volumes:
  broker-db-data:
~~~

### Ý nghĩa của từng phần

| Cấu hình | Tác dụng | Điều cần lưu ý |
|---|---|---|
| `postgres:16-alpine` | Database để Broker lưu pact, kết quả và metadata | Version ví dụ; kiểm tra khả năng tương thích và pin version/digest trong pipeline chính thức |
| `pactfoundation/pact-broker:latest` | Image phục vụ Pact Broker local | `latest` tiện thử nghiệm nhưng **không tái lập tuyệt đối**; dự án thật nên pin một tag/digest đã kiểm chứng |
| `db` | Tên service kiêm DNS nội bộ của database | Broker dùng `db` thay vì `localhost` |
| `POSTGRES_*` | Tạo database và user local khi volume trống | Mật khẩu minh họa, **không dùng trong môi trường thật** |
| `PACT_BROKER_DATABASE_*` | Cấu hình kết nối database cho Broker | Các giá trị phải khớp service DB |
| `healthcheck` cho DB | Kiểm tra PostgreSQL đã nhận kết nối trước khi khởi động phụ thuộc | Đạt healthcheck DB không có nghĩa Broker đã sẵn sàng HTTP |
| `depends_on: condition: service_healthy` | Đợi DB đạt trạng thái khỏe trước khi khởi động Broker | Nếu cấu hình DB sai, Broker vẫn có thể báo lỗi sau đó |
| `127.0.0.1:9292:9292` | Chỉ publish Broker ra loopback của host | Giảm phơi lộ ra LAN; không thay thế cơ chế xác thực trong môi trường chia sẻ |
| `broker-db-data` | Volume bền vững lưu dữ liệu PostgreSQL | `down` thông thường giữ volume; `down -v` xóa dữ liệu volume liên quan |
| `PACT_BROKER_BASE_URL` | Địa chỉ canonical dùng khi Broker tạo link | Ví dụ này dành cho client chạy **trên host**, không mặc định phù hợp với client trong container khác |

Image và các biến cấu hình phụ thuộc phiên bản Pact Broker được chọn; trước khi đưa ví dụ vào CI hoặc hệ thống dùng chung, phải đối chiếu yêu cầu image/tag cụ thể. Không coi cấu hình minh họa với `latest` là cam kết tương thích dài hạn. Trong một số môi trường cần bổ sung reverse proxy, TLS, authentication, migration hoặc thiết lập URL công khai.

### Vì sao không publish PostgreSQL ra host?

Broker cần kết nối database qua mạng Docker nội bộ bằng `db:5432`. Máy host không cần kết nối trực tiếp tới database để chạy Pact JVM test. Do đó ví dụ **không khai báo `ports` cho PostgreSQL**. Giảm số cổng mở giúp tránh xung đột với PostgreSQL đã cài trên máy và hạn chế truy cập ngoài ý muốn.

Nếu cần dùng công cụ quản trị DB chạy trên host, có thể bổ sung port mapping chỉ dành cho local và bảo đảm không trùng cổng; đó là nhu cầu riêng, không phải bước bắt buộc của contract testing.

## 6. Khởi động, kiểm tra sẵn sàng và dừng môi trường

Giả sử người học đã lưu cấu hình mẫu dưới tên `compose.pact.yml` trong **thư mục làm việc riêng của mình**. Trình tự thông thường:

~~~powershell
docker compose -f compose.pact.yml up -d
docker compose -f compose.pact.yml ps
docker compose -f compose.pact.yml logs --tail 100 broker
~~~

Ý nghĩa:

1. `up -d` khởi tạo và chạy các service nền.
2. `ps` cho biết service nào đang chạy và cổng nào được publish.
3. `logs` giúp kiểm tra lỗi khởi động database hoặc Broker nếu HTTP chưa đáp ứng.

Khi Broker đã sẵn sàng, thử một request HTTP từ **host**:

~~~powershell
curl.exe -i http://localhost:9292/
~~~

Không nên chỉ dựa vào kết quả `docker compose ps` là “running” rồi kết luận ứng dụng bên trong đã sẵn sàng nhận request. Quá trình kết nối database, migration hoặc khởi tạo HTTP server có thể tiếp diễn sau khi container được tạo. Dùng healthcheck phù hợp hoặc một request HTTP kiểm tra thực tế trước khi chạy các bài test cần Broker.

Để xem log trong quá trình điều tra:

~~~powershell
docker compose -f compose.pact.yml logs -f broker
docker compose -f compose.pact.yml logs -f db
~~~

Để **dừng và xóa container/mạng do Compose tạo, giữ lại dữ liệu trong volume**:

~~~powershell
docker compose -f compose.pact.yml down
~~~

Để làm mới **toàn bộ dữ liệu Broker cục bộ**, có thể dùng:

~~~powershell
# CẢNH BÁO: xóa cả named volume do dự án Compose quản lý.
docker compose -f compose.pact.yml down -v
~~~

Lệnh `down -v` có tính phá hủy dữ liệu, chỉ dùng khi đã xác nhận đây là project Docker Compose thử nghiệm, không chứa dữ liệu cần giữ. **Không dùng `docker volume prune`, xóa toàn bộ volume hệ thống hoặc reset Docker Engine** để khắc phục một lỗi pact đơn lẻ.

## 7. Kết nối Pact JVM tới Broker local

Pact JVM consumer test và provider verifier có thể chạy trực tiếp từ Maven/Gradle trên máy host. Để dùng Broker mẫu, cấu hình URL mà các bước publish/verify truy cập:

~~~text
Pact Broker URL (ứng dụng chạy trên host): http://localhost:9292

Consumer test:
  JUnit + Pact mock server -> pact file
  publish pact tới Broker với consumer version/branch

Provider verification:
  lấy pact liên quan từ Broker
  chạy request lên Spring provider thật trong test environment
  publish verification result với provider version/branch
~~~

**Broker không phải mock provider.** Lúc consumer test chạy, HTTP request của `order-service` vẫn gửi tới Pact mock server do test dựng lên. Broker là nơi **lưu và chia sẻ artifact hợp đồng** sau test; nó không tự phản hồi thay cho `inventory-service` trong provider verification.

Các điểm cấu hình cần thống nhất:

- Tên consumer và provider phải nhất quán trong DSL, verifier và Broker, ví dụ `order-service` và `inventory-service`.
- Consumer version phải gắn với bản dựng rõ ràng (commit SHA hoặc build ID bất biến).
- Provider version tương ứng với chính bản dựng đang được xác minh; không dùng một nhãn `latest` tùy ý để ghi đè.
- Branch, selector và version ghi nhận triển khai phải phản ánh quy trình phát hành nếu muốn sử dụng `can-i-deploy`.
- Nếu Broker có authentication, token cần được đưa qua cấu hình bảo mật phù hợp của công cụ, không đưa vào mã nguồn hoặc tài liệu hợp đồng công khai.

Lệnh CLI và tên property/annotation Pact JVM có thể thay đổi theo phiên bản. **Đừng giả định chỉ cần đặt một biến môi trường tên bất kỳ là Pact JVM tự nhận.** Hãy cấu hình theo API/runner đang sử dụng (ví dụ annotation nguồn Broker của Pact JUnit, Gradle task hoặc Pact Broker CLI được cài riêng), và kiểm tra log để chắc chắn verifier truy xuất đúng nguồn.

### Giai đoạn chưa dùng Broker

Một cấu hình đơn giản hơn là consumer tạo pact file rồi provider verifier đọc **chính file đó** từ đường dẫn test đã được cung cấp. Điều này có thể đủ cho pilot ban đầu. Sau khi hai phía đã xác minh thành công, mới bổ sung bước publish Broker và các quy tắc phiên bản. Cách tiếp cận này tách khó khăn cấu hình hạ tầng khỏi câu hỏi chính: **consumer yêu cầu điều gì và provider có đáp ứng không?**

## 8. Kết nối giữa host và container: tránh nhầm `localhost`

Một lỗi thường gặp khi học Docker là dùng cùng `localhost` ở mọi nơi.

| Nơi phát request | Đích muốn gọi | URL/hostname phù hợp trong ví dụ |
|---|---|---|
 JUnit trên host | Broker publish port trên host | `http://localhost:9292` |
 Broker container | PostgreSQL container cùng Compose network | `db:5432` (giao thức PostgreSQL, không phải HTTP) |
 Ứng dụng khác trong **cùng** Compose network | Broker container | `http://broker:9292` |
 JUnit trên host | Spring Boot chạy trên host cổng 8081 | `http://localhost:8081` |
 Container trên Linux | Service đang chạy trực tiếp trên host | Cần cấu hình địa chỉ host có thể truy cập từ container; không mặc định `localhost` |
 Container trên Docker Desktop | Service đang chạy trên host | `host.docker.internal` có thể dùng trong cấu hình được hỗ trợ; cần xác minh môi trường |

Trên mạng Compose, tên `broker` và `db` được phân giải bởi DNS nội bộ Compose. Container được tạo bởi **project Compose khác** không tự nhiên nằm trong mạng này; muốn kết nối cần cấu hình mạng dùng chung hoặc một địa chỉ được publish phù hợp.

**Lưu ý về `PACT_BROKER_BASE_URL`:** nếu Broker công bố URL `http://localhost:9292`, những link mà Broker tạo có thể không dùng được trong client chạy ở container khác, vì `localhost` lúc đó là container của client. Khi chuyển consumer/provider CI vào container, hãy thiết kế một URL Broker mà mọi client liên quan truy cập được (có thể qua ingress/reverse proxy hoặc DNS nội bộ) và cập nhật cấu hình base URL tương ứng. Đừng sửa `/etc/hosts` hoặc ánh xạ cổng tùy tiện chỉ để làm mất triệu chứng.

## 9. Cô lập database provider test bằng Docker/Testcontainers

PostgreSQL phục vụ Pact Broker và database nghiệp vụ của `inventory-service` là **hai loại dữ liệu khác nhau**:

- Broker DB lưu pact, verification, version và dữ liệu quản lý phát hành.
- Provider test DB lưu dữ liệu nghiệp vụ như `SKU-42`, tồn kho hoặc reservation để verifier nhận response phù hợp.

Không nên dùng chung database Broker cho nghiệp vụ. Nếu provider Spring cần PostgreSQL thật khi xác minh, có hai hướng thường gặp:

| Hướng | Cách hoạt động | Khi nào phù hợp? |
|---|---|---|
| Docker Compose thêm DB của provider | Một service DB nữa phục vụ nhiều bài test local | Nhóm muốn khởi động bộ môi trường cố định, có quản lý fixture rõ ràng |
| **Testcontainers** từ JUnit | Java test tạo container DB tạm, lấy cổng động và hủy sau khi chạy | Muốn môi trường mỗi test suite độc lập, ít cấu hình tay |

Với Testcontainers, Docker Engine vẫn phải có sẵn, nhưng **không cần viết Compose riêng cho database**. Minh họa thiết lập Spring test:

~~~java
@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderVerificationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("inventory_test")
            .withUsername("test_user")
            .withPassword("test_password");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    // Pact provider verifier, setup state và các test theo cấu hình dự án.
}
~~~

Đây là **khung minh họa**, chưa phải lớp Pact verifier hoàn chỉnh. Cần dependency Testcontainers cho JUnit 5/PostgreSQL và driver JDBC, import thích hợp; Spring application cần migration/schema và fixture tương ứng. Việc dùng `static @Container` thường chia sẻ container trong phạm vi lớp test; nó **không** có nghĩa các dữ liệu hàng tồn tự được reset giữa interaction.

Trong Pact provider verification, mỗi provider state phải chuẩn bị dữ liệu theo trường hợp:

~~~java
@State("SKU-42 is available")
void availableSku() {
    // Tạo/reset SKU-42 có quantity = 5 trong test database.
}

@State("UNKNOWN-SKU does not exist")
void missingSku() {
    // Bảo đảm không có SKU UNKNOWN-SKU trong test database.
}
~~~

`@State` chỉ kích hoạt handler; **Pact không tự thêm bản ghi vào PostgreSQL**. Testcontainers hỗ trợ tạo môi trường DB tạm, còn việc seed/cleanup là trách nhiệm mã test. Dữ liệu phải có thể tái lập khi test chạy lại hoặc chạy song song. Khi một interaction thất bại, cần phân biệt sai khác hợp đồng với fixture sai hoặc migration chưa chạy.

### Khi nào không cần Testcontainers?

Nếu provider test chỉ kiểm tra controller với service giả lập và không cần database thực, có thể dùng test slice/mocks phù hợp. Ngược lại, nếu mapping hoặc serialization phụ thuộc nhiều vào hành vi JDBC, PostgreSQL thật có thể mang lại tín hiệu đáng tin cậy hơn một database in-memory không tương đương.

Quyết định dùng Testcontainers nên bắt đầu từ **phụ thuộc cần kiểm tra**, không phải từ xu hướng công nghệ.

## 10. Chạy cả consumer và provider trong container: có nên không?

Có thể container hóa toàn bộ `order-service` và `inventory-service`, nhưng đây thường **không phải lựa chọn đơn giản nhất cho vòng Pact đầu tiên**:

- Consumer test cần truy cập mock server và chạy mã client trong cùng test runtime; đóng gói thêm có thể làm khó cấu hình URL, cổng động và thời gian khởi động.
- Provider verifier cần gửi request đến đúng phiên bản provider và phối hợp provider state. Nếu provider là container, phải cung cấp endpoint kiểm thử và cách nạp/reset dữ liệu rõ ràng.
- Các cổng được publish ra host không giống port nội bộ; dùng `localhost` sai vị trí dễ tạo lỗi kết nối.
- Chạy cả hệ thống thực tế có thể biến một bài contract test nhanh thành một bài end-to-end chậm và chập chờn.

Nếu cần kiểm tra image cuối cùng sẽ được triển khai hoặc gateway routing, việc chạy container provider là hợp lý. Tuy nhiên nên giữ **vùng trách nhiệm** rõ: contract test chứng minh request/response tương thích, còn hạ tầng và kết nối thực tế có thể cần integration/e2e test bổ sung.

Một kế hoạch tăng dần:

1. Consumer Pact test chạy trên JVM local.
2. Provider Pact verification chạy với Spring Boot local và dữ liệu test xác định.
3. Khi cần quản lý hợp đồng, đưa Broker + DB vào Compose.
4. Khi cần database thật để test provider, thêm Testcontainers hoặc DB container riêng.
5. Chỉ container hóa ứng dụng/gateway nếu đó là phần rủi ro cần kiểm chứng.

## 11. Quản lý phiên bản image, dữ liệu và bí mật

Môi trường local nên tái lập đủ tốt để hai người chạy cùng bài test không nhận hai hành vi khác nhau.

**Version image.** Ví dụ dùng `latest` chỉ để dễ đọc cấu hình học tập. Với nhóm và CI, nên thay bằng tag hoặc digest đã kiểm chứng cho Pact Broker, PostgreSQL và các image phụ thuộc. Tag và digest cần được cập nhật có kiểm soát, có phương án migration database nếu Broker nâng cấp schema. Không tự nâng đồng thời tất cả thành phần rồi giả định tương thích.

**Dữ liệu.** Named volume giúp Broker giữ pact khi container dừng. Đổi thông tin `POSTGRES_USER`/`POSTGRES_PASSWORD` trong Compose **không nhất thiết cập nhật user/password của database đã khởi tạo trong volume cũ**. Nếu đổi credential, cần hiểu trạng thái DB và cách cập nhật an toàn; không xóa volume có dữ liệu cần giữ.

**Bí mật.** Mật khẩu `local_pact_password` ở ví dụ chỉ dành cho môi trường thử nghiệm cô lập. Không commit token thật, mật khẩu production hoặc khóa CI vào source, pact file hay Compose. Với môi trường nhóm có thể sử dụng secrets, biến môi trường do CI cấp hoặc cơ chế quản lý bí mật của tổ chức.

**Bề mặt mạng.** Publish Broker trên `127.0.0.1` nếu chỉ cần truy cập từ host. Nếu phải chia sẻ Broker cho nhóm, cần authentication, TLS, chính sách mạng và quản lý quyền; một Broker local không cấu hình bảo vệ không nên mở ra Internet.

**Tách dự án.** Compose tạo network/volume gắn với project; đặt project name hoặc sử dụng thư mục nhất quán giúp tránh vô tình thao tác nhầm stack khác. Khi dọn dẹp, luôn xác định đúng Compose project trước khi dùng lệnh có thể xóa volume.

## 12. Lỗi thường gặp và cách xác định đúng nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý tại đúng lớp |
|---|---|---|
| `docker compose up` báo không kết nối daemon | Docker Engine chưa chạy hoặc tài khoản không có quyền | Kiểm tra `docker info`, trạng thái engine và cấu hình máy |
| Không kéo được image | Proxy/firewall, DNS hoặc registry bị giới hạn | Kiểm tra mạng và image registry; không tự sửa pact để giải quyết |
| Port `9292` đã được sử dụng | Một tiến trình khác đang bind cổng | Xác định tiến trình hoặc chọn host port khác rồi cập nhật URL client |
| Broker container chạy nhưng HTTP chưa sẵn sàng | Database đang khởi tạo/migration, cấu hình sai | Kiểm tra `logs broker`/`logs db`, health/readiness, không dùng sleep cố định |
| Broker không nối được PostgreSQL | Dùng `localhost` thay `db`, sai DB user/password, DB chưa sẵn sàng | Kiểm tra host nội bộ, env và healthcheck DB |
| Test trên host không truy cập Broker | Cổng không publish, Broker khởi động lỗi, sai URL | Kiểm tra `ps` và request `http://localhost:9292` |
| Test trong container không truy cập `localhost:9292` | `localhost` trỏ vào container hiện tại | Dùng DNS `broker` trên cùng network hoặc URL có thể truy cập được |
| Link Broker sinh ra sai trong container | Base URL dùng `localhost` trong khi client ở container khác | Chọn base URL/hostname hợp lệ cho các client |
| Pact không xuất hiện trong Broker | Chưa publish, sai credentials, tên pacticipant hoặc version | Kiểm tra log publish và cấu hình cụ thể của consumer build |
| Provider verification đỏ vì `404` | Route thay đổi, target sai hoặc provider state thiếu dữ liệu | Xác nhận interaction, target URL và fixture trước khi sửa pact |
| Test thất bại không ổn định | Dữ liệu DB bị chia sẻ, container chưa ready, port cố định bị tranh chấp | Dùng fixture cô lập, healthcheck hoặc Testcontainers/port động |
| `can-i-deploy` không đủ cơ sở quyết định | Chưa publish verification hoặc chưa ghi nhận phiên bản đang triển khai | Bổ sung version/branch/deployment metadata và kiểm tra selector |
| Dữ liệu Broker biến mất sau reset | Đã xóa volume bằng `down -v` hoặc đổi Compose project | Dùng volume có quản lý, sao lưu khi cần, xác nhận lệnh cleanup |

**Ví dụ phân tích lỗi:** nếu consumer Pact test xanh và provider verification thất bại vì `available` đổi thành `inStock`, đây có thể là sai khác hợp đồng thật. Nếu verifier không kết nối được Broker, đây là lỗi hạ tầng; nếu Broker hoạt động nhưng provider chưa tạo `SKU-42`, đây là lỗi fixture. Không giải quyết cả ba bằng cách sửa expectation thành một response trống.

## 13. Docker trong CI/CD và giới hạn của môi trường local

Những gì thành công trên máy cá nhân cần được chuyển thành quy trình có thể chạy lại:

| Bước CI | Có phụ thuộc Docker không? | Điều cần bảo đảm |
|---|---|---|
| Consumer Pact test dùng mock server | Thông thường không | JDK/test runtime và client code đúng |
| Provider verification với Spring + in-memory state | Thông thường không | Có ứng dụng/provider target và handler state |
| Provider verification dùng Testcontainers PostgreSQL | Có | Runner truy cập được Docker Engine, image và tài nguyên |
| Publish pact và verification lên Broker dùng chung | Không nhất thiết ở runner | Runner có mạng/credentials tới Broker |
| Dựng Broker ephemeral để thử quy trình | Có nếu dùng Compose | Không thay thế việc kiểm tra version trên Broker chính thức |
| Kiểm tra khả năng triển khai với `can-i-deploy` | Không nhất thiết | Broker có dữ liệu verification/deployment đáng tin cậy |

Một Broker local với các pact mới được tạo không tự chứng minh rằng provider mới tương thích với những consumer **đang được triển khai**. Để bảo vệ phát hành độc lập, CI phải tham chiếu đúng Broker và những version thực có liên quan, publish verification rồi đánh giá khả năng triển khai theo chính sách. Với môi trường ephemeral, không nên ghi nhận sai rằng một version đã triển khai production.

Nếu runner không có Docker Engine, không nên mặc định rằng Testcontainers hoạt động. Tùy CI có thể dùng runner hỗ trợ Docker, dịch vụ database test có sẵn hoặc môi trường kiểm thử được quản lý. Các phương án `Docker-in-Docker`, Docker socket và quyền đặc biệt có ảnh hưởng bảo mật, cần tuân theo chính sách của tổ chức.

### Một quy trình học tập có khả năng mở rộng

~~~mermaid
flowchart TD
    A["Chọn ranh giới consumer-provider"] --> B["Chạy consumer Pact test local"]
    B --> C{"Cần chia sẻ version/kết quả?"}
    C -->|Không| D["Dùng pact file local"]
    C -->|Có| E["Dùng Broker local/được quản lý"]
    E --> F{"Cần database provider thật?"}
    D --> F
    F -->|Không| G["Spring provider test trực tiếp"]
    F -->|Có| H["Testcontainers hoặc DB Compose"]
    G --> I["Provider verification"]
    H --> I
    I --> J["Publish result nếu dùng Broker"]
    J --> K["CI đánh giá tương thích theo version"]
~~~

Sơ đồ mô tả **lựa chọn phụ thuộc** chứ không ép người học phải triển khai đủ mọi thành phần trong cùng một buổi thực hành.

## 14. Bài tập: chọn môi trường tối thiểu cho một pilot

Nhóm `order-service` và `inventory-service` đều dùng Java/Spring. Consumer cần kiểm tra ba trường hợp: SKU còn hàng, SKU hết hàng và SKU không tồn tại. Hai nhóm có repository và lịch phát hành riêng.

Hãy thực hiện:

1. **Vòng 1 — không dùng Docker:** viết consumer Pact test dùng mock server trong JUnit; lưu pact file và chạy provider verification trên Spring Boot với fixture tái lập.
2. **Vòng 2 — khi cần chia sẻ:** lựa chọn Broker local từ ví dụ Compose hoặc một Broker được quản lý; publish pact kèm consumer version và verification kèm provider version.
3. **Vòng 3 — khi cần DB thật:** dùng PostgreSQL riêng cho provider test bằng Testcontainers hoặc Compose; bảo đảm provider-state handler tạo/reset dữ liệu cho cả ba tình huống.
4. **Kiểm tra kết nối:** giải thích vì sao JUnit trên host truy cập Broker qua `localhost:9292` nhưng Broker container truy cập PostgreSQL qua `db:5432`.
5. **Thử thay đổi phá vỡ:** trên một nhánh thử nghiệm, đổi field JSON `available` thành `inStock`; quan sát provider verification báo interaction không tương thích, sau đó hoàn nguyên.
6. **Giải thích CI:** đề xuất nơi chạy consumer test, provider verification, bước publish, cách chọn version liên quan và cách tránh nhầm Broker local với Broker theo dõi triển khai thật.

Một kết quả tốt phải chỉ ra được **thành phần nào thực sự cần Docker**, **cách phân biệt lỗi hợp đồng với lỗi hạ tầng** và **cách giữ dữ liệu/test độc lập**. Nếu cả ba tình huống đã xác minh ổn định mà không cần database thật hoặc Broker, không có lý do học thuật để ép Docker vào vòng đầu tiên.

### Checklist trước khi kết thúc thực hành

- [ ] Consumer Pact test gọi client thật qua mock server, không chỉ khai báo mock.
- [ ] Provider verification được chạy trên ứng dụng provider thật ở môi trường test.
- [ ] Provider state cho các tình huống tồn kho có thể tạo/reset độc lập.
- [ ] Nếu dùng Broker: publish đúng pact/version và verification/result; xác nhận có thể truy cập từ nơi chạy test.
- [ ] Nếu dùng Docker: Docker Engine hoạt động, container đã ready, host port và container DNS được cấu hình đúng.
- [ ] Không dùng credentials thật trong file ví dụ hoặc log.
- [ ] Nếu dùng Testcontainers: runner có Docker và không phụ thuộc dữ liệu DB từ lần chạy trước.
- [ ] Nếu đánh giá deploy: có dữ liệu version/branch/deployment phù hợp, không chỉ kết quả từ môi trường local.
- [ ] Chỉ dọn volume test khi đã xác nhận không cần giữ dữ liệu.

## 15. Ghi nhớ

1. **Docker là công cụ hỗ trợ môi trường**, không phải một bước bắt buộc của mọi contract test.
2. **Pact Mock Server ≠ Pact Broker ≠ provider thật.** Mock được dùng trong consumer test; Broker lưu artifact và kết quả; provider verification chạy trên triển khai provider.
3. **Chỉ container hóa những dependency cần thiết.** Broker và database là ví dụ thường gặp; consumer Pact test trên JVM có thể chạy không cần Docker.
4. **`localhost` phụ thuộc nơi chạy.** Dùng `db` hoặc `broker` trong mạng Compose; dùng cổng publish trên host khi test chạy ở host.
5. **Dữ liệu provider test phải cô lập.** Testcontainers hỗ trợ DB tạm nhưng không tự viết provider-state handler.
6. **Readiness khác running.** Container còn sống không bảo đảm ứng dụng đã sẵn sàng; cần healthcheck/log hoặc HTTP probe.
7. **Version và compatibility gate cần dữ liệu thật.** Broker local hữu ích để học cách publish; CI phát hành cần trạng thái triển khai liên quan và kết quả verification tương ứng.
8. **Cleanup có thể phá hủy dữ liệu.** `docker compose down -v` xóa volume của Compose project; dùng thận trọng.

Chuẩn bị môi trường contract testing bằng Docker đúng cách là **giảm công sức thiết lập mà vẫn giữ đường đi consumer test → hợp đồng → provider verification → quyết định phát hành rõ ràng**. Bắt đầu từ vòng kiểm tra đơn giản nhất; chỉ thêm Compose, PostgreSQL, Testcontainers hoặc Broker khi có một nhu cầu kiểm thử hoặc phối hợp cụ thể cần chúng.
