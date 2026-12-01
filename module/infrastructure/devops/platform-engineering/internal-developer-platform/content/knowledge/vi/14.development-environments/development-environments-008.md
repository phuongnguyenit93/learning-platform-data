# Giữ trải nghiệm phát triển tương thích với quy trình build và kiểm thử

Lập trình viên cần một vòng lặp phát triển nhanh: lấy mã nguồn, chạy ứng dụng, thay đổi code, kiểm tra kết quả và nhận phản hồi trước khi tạo pull request. Quy trình build và kiểm thử trong CI cần tái hiện được những điều kiện quan trọng của vòng lặp đó. Nếu máy cá nhân dùng một phiên bản runtime, thư viện hoặc dịch vụ phụ thuộc khác với CI, lỗi có thể chỉ xuất hiện sau khi đẩy code. Ngược lại, nếu môi trường phát triển quá nặng và chậm chỉ để giống CI, lập trình viên sẽ mất thời gian chờ và tìm cách bỏ qua công cụ chuẩn.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Môi trường phát triển cần được xem như một phần của sản phẩm nền tảng: có cấu hình được quản lý, công cụ nhất quán, dependency dễ khởi tạo, dữ liệu thử nghiệm an toàn và cách chạy kiểm tra giống với CI ở những điểm có ảnh hưởng đến kết quả. Mục tiêu là giảm khác biệt gây lỗi giữa các môi trường, đồng thời giữ vòng lặp local nhanh và phù hợp với cách làm việc của từng nhóm.

## 1. Hiểu đúng về tính tương thích giữa các môi trường

Môi trường phát triển, môi trường build, môi trường kiểm thử và môi trường chạy thật có mục đích khác nhau. Chúng không cần giống hệt nhau về kích thước, quyền truy cập hay topology. Điều cần tương thích là những yếu tố có thể làm thay đổi kết quả build, hành vi ứng dụng hoặc độ tin cậy của kiểm thử.

### 1.1. Các môi trường trong vòng đời phát triển

| Môi trường | Mục đích | Đặc điểm thường gặp |
|---|---|---|
| Developer workstation | Viết code và chạy vòng lặp nhanh | Có editor, debugger, runtime và dependency tối thiểu; có thể chạy trên máy cá nhân hoặc môi trường remote |
| Local development environment | Chạy ứng dụng cùng dependency gần với cấu hình chuẩn | Dùng container, service giả lập hoặc dịch vụ development dùng chung |
| Build environment | Biên dịch, đóng gói và tạo artifact | Tự động, sạch, có toolchain và dependency được pin; hạn chế trạng thái tồn dư |
| Test environment | Chạy unit, integration, contract, end-to-end hoặc performance test | Dữ liệu và dependency được kiểm soát theo mục tiêu kiểm thử |
| Preview environment | Kiểm tra thay đổi trên một môi trường tạm thời | Được tạo theo branch hoặc pull request, có TTL và dữ liệu phù hợp |
| Staging/pre-production | Xác minh cấu hình và tích hợp gần với production | Dùng profile, network và quy trình triển khai tương tự production trong phạm vi an toàn |
| Production | Phục vụ người dùng thật | Có kiểm soát truy cập, dữ liệu thật, SLO và quy trình vận hành nghiêm ngặt |

Mỗi môi trường có thể khác về quy mô và quyền. Ví dụ, developer không nên có quyền truy cập dữ liệu production chỉ để đạt tính tương thích. Thay vào đó, cần dùng dữ liệu giả hoặc dữ liệu đã được xử lý phù hợp, cùng contract và cấu hình kết nối có thể kiểm tra.

### 1.2. Tương thích không đồng nghĩa với đồng nhất

Một môi trường local có thể chỉ chạy một instance database nhỏ, trong khi production có cluster nhiều node. Hai môi trường vẫn có thể tương thích nếu dùng cùng engine major version, schema, extension quan trọng, collation, cách migrate và semantics truy vấn.

Tương tự, local có thể dùng một message broker đơn giản hoặc test container, còn production dùng dịch vụ managed. Điều quan trọng là contract, delivery semantics và cách ứng dụng xử lý retry, ordering, acknowledgement và lỗi phải được kiểm tra. Nếu dependency giả lập không mô phỏng được một hành vi quan trọng, cần có integration test với dịch vụ thật ở môi trường được kiểm soát.

Hãy xác định rõ:

- **Phải giống nhau:** những phiên bản, định dạng và semantics có thể ảnh hưởng trực tiếp đến kết quả.
- **Có thể khác nhau:** quy mô, số instance, dữ liệu và quyền được điều chỉnh theo môi trường.
- **Cần được kiểm chứng riêng:** những hành vi phụ thuộc cloud, network, concurrency, performance hoặc dịch vụ managed.

## 2. Xác định nguồn sự thật cho toolchain và cấu hình

Khác biệt môi trường thường bắt đầu từ những cấu hình được quản lý ở nhiều nơi: README ghi một phiên bản runtime, máy lập trình viên cài phiên bản khác, Dockerfile dùng phiên bản thứ ba và CI tự động tải phiên bản mới nhất. Nền tảng cần xác định nguồn có thẩm quyền cho từng thành phần.

### 2.1. Các thành phần cần được quản lý

| Thành phần | Thông tin cần thống nhất | Nguồn quản lý có thể dùng |
|---|---|---|
| Ngôn ngữ và runtime | Phiên bản, bản vá, kiến trúc CPU | Toolchain manifest hoặc image nền đã pin |
| Build tool | Phiên bản compiler, package manager và build system | Wrapper, manifest và lockfile |
| Dependency | Phiên bản trực tiếp và bắc cầu | Lockfile, dependency constraints và artifact registry |
| Container | Base image, digest, OS package | Dockerfile và image registry |
| Database | Engine version, extension, migration tool | Service profile và IaC/module version |
| Message broker | Protocol, version và cấu hình liên quan | Local compose profile và môi trường integration |
| Test tools | Framework, browser, driver, test runner | Test manifest và CI image |
| Configuration | Tên biến môi trường, kiểu dữ liệu và default | Config schema và template |
| Certificate/timezone/locale | CA bundle, timezone, locale và encoding | Image hoặc environment profile |

Không phải mọi thành phần đều cần một file riêng. Điều quan trọng là có một nguồn được review và các công cụ khác tiêu thụ nguồn đó thay vì mỗi nơi tự khai báo một giá trị khác nhau.

### 2.2. Pin phiên bản và quản lý nâng cấp

Pin version giúp cùng một commit có thể được build và test với cùng bộ công cụ. Tùy công nghệ, có thể dùng:

- Lockfile cho dependency ứng dụng.
- Wrapper hoặc manifest cho build tool.
- Phiên bản runtime rõ ràng trong toolchain file.
- Container image được pin bằng tag bất biến hoặc digest.
- Version constraint có chủ đích cho module IaC và plugin.

Không nên dùng `latest` cho toolchain quan trọng trong build có yêu cầu tái lập. Tag có thể thay đổi theo thời gian; digest hoặc version cố định giúp biết chính xác image nào đã được dùng.

Pin version không có nghĩa đóng băng công nghệ. Nền tảng cần quy trình cập nhật có lịch, kiểm thử tương thích, thông báo deprecation và hướng dẫn nâng cấp. Khi có bản vá bảo mật khẩn cấp, cần có cơ chế cập nhật nhanh nhưng vẫn ghi lại version và kết quả kiểm tra.

### 2.3. Một manifest minh họa

Ví dụ sau mô tả toolchain cho một dịch vụ HTTP. Tên file và cấu trúc chỉ mang tính minh họa; nhóm có thể dùng định dạng phù hợp với ngôn ngữ và build system.

```yaml
schemaVersion: 1
service: orders-api
toolchain:
  language:
    name: java
    version: "21.0.5"
  build:
    tool: gradle
    version: "8.10.2"
    wrapperRequired: true
  container:
    baseImage: "registry.example.internal/platform/java-runtime@sha256:abc123..."
  tests:
    unit: enabled
    integration: enabled
    contract: enabled
environment:
  timezone: UTC
  locale: en_US.UTF-8
  database:
    engine: postgresql
    majorVersion: "16"
    profile: development-small
```

Manifest có thể được đọc bởi bootstrap tool, local environment setup và CI pipeline. Nên kiểm tra manifest trong pull request để phát hiện cấu hình không hợp lệ hoặc version không còn được hỗ trợ.

## 3. Tạo môi trường phát triển có thể tái lập

Môi trường phát triển có thể được tạo trên máy cá nhân, trong container hoặc trên một workspace remote. Mỗi cách có trade-off khác nhau, nhưng đều cần có quy trình khởi tạo rõ và có thể lặp lại.

### 3.1. Container hóa toolchain

Container giúp đóng gói runtime, system libraries và một phần công cụ cần thiết. Nó giảm khác biệt giữa các máy và hỗ trợ onboarding nhanh.

Ví dụ một Dockerfile development đơn giản:

```dockerfile
FROM registry.example.internal/platform/java-dev:21.0.5@sha256:abc123...

WORKDIR /workspace

COPY gradlew settings.gradle build.gradle ./
COPY gradle ./gradle

RUN ./gradlew --no-daemon dependencies

CMD ["./gradlew", "--no-daemon", "bootRun"]
```

Trong thực tế, không nhất thiết phải copy toàn bộ mã nguồn trước khi tải dependency; cách sắp xếp layer cần cân bằng cache và tính chính xác. Không đưa credential vào Dockerfile hoặc image layer. Dependency download cần dùng registry và credential mechanism được tổ chức hỗ trợ.

### 3.2. Dev container hoặc remote workspace

Một dev container có thể khai báo image, extension editor, port, lệnh khởi tạo và dependency cần bật. Remote workspace có thể cung cấp môi trường phát triển trên hạ tầng được quản lý, hữu ích khi cần tài nguyên lớn hoặc quyền truy cập mạng nội bộ.

Ví dụ cấu hình dev container:

```json
{
  "name": "orders-api-dev",
  "image": "registry.example.internal/platform/java-dev:21.0.5",
  "workspaceFolder": "/workspace",
  "postCreateCommand": "./gradlew --no-daemon dependencies",
  "forwardPorts": [8080, 5005],
  "customizations": {
    "vscode": {
      "extensions": [
        "vscjava.vscode-java-pack",
        "redhat.java"
      ]
    }
  }
}
```

Đây là ví dụ về một loại cấu hình dev container; tổ chức cần kiểm tra extension, image và quyền truy cập trước khi đưa vào template. Không nên cài extension hoặc chạy script không được kiểm duyệt từ nguồn tùy ý.

### 3.3. Khởi tạo bằng một lệnh có thể kiểm tra

Developer nên có lệnh chuẩn để kiểm tra prerequisite, tải dependency, khởi tạo cấu hình local và chạy các service cần thiết. Ví dụ:

```bash
make dev-setup
make dev-up
make test-fast
make dev-down
```

Các lệnh này nên gọi script hoặc task có version trong repository. Chúng cần trả lỗi dễ hiểu, có thể chạy lại an toàn và không yêu cầu người dùng tự chỉnh nhiều file máy cá nhân.

### 3.4. Tránh biến môi trường local thành máy chủ dùng chung không kiểm soát

Nếu nhiều developer dùng chung database hoặc broker development, dữ liệu và trạng thái có thể ảnh hưởng lẫn nhau. Cần có namespace/schema riêng, naming convention, quyền hạn chế và cleanup policy. Với integration test cần trạng thái sạch, ephemeral dependency thường đáng tin cậy hơn một dịch vụ dùng chung có dữ liệu thay đổi liên tục.

## 4. Đồng bộ quy trình build giữa local và CI

Một nguyên tắc quan trọng là local và CI nên gọi cùng các task build/test có định nghĩa trong repository. Nếu local chạy `gradle test` nhưng CI tự chạy một chuỗi lệnh khác, hai môi trường có thể kiểm tra các tập điều kiện khác nhau.

### 4.1. Một bộ lệnh dùng chung

Ví dụ Makefile:

```makefile
.PHONY: build test-fast test-integration verify

build:
	./gradlew --no-daemon clean assemble

test-fast:
	./gradlew --no-daemon test

test-integration:
	./gradlew --no-daemon integrationTest

verify: build test-fast test-integration
```

CI có thể gọi `make verify` hoặc trực tiếp các task Gradle đã được định nghĩa. Developer có thể chạy `make test-fast` trong vòng lặp nhanh và chạy `make verify` trước khi gửi thay đổi. Cùng task giúp giảm sự khác biệt về logic; CI vẫn cần chạy trong môi trường sạch và có các kiểm tra bổ sung phù hợp với pipeline.

### 4.2. Phân biệt fast feedback với full verification

Không nên bắt developer chạy toàn bộ test suite sau mỗi lần sửa nhỏ nếu thời gian chạy quá dài. Có thể tổ chức các lớp:

| Lớp | Mục tiêu | Nơi chạy thường gặp |
|---|---|---|
| Format/lint | Phát hiện lỗi style và một số lỗi tĩnh | Editor, local và CI |
| Unit test | Kiểm tra logic nhỏ, nhanh và cô lập | Local và CI |
| Component test | Kiểm tra một thành phần cùng dependency được kiểm soát | Local hoặc CI |
| Integration test | Kiểm tra tích hợp với database, broker hoặc API thật/được giả lập phù hợp | Local tùy chọn và CI |
| Contract test | Kiểm tra tương thích giữa producer/consumer hoặc API contract | CI và môi trường tích hợp |
| End-to-end test | Kiểm tra luồng người dùng qua nhiều thành phần | CI hoặc preview/staging |
| Performance/security test | Kiểm tra đặc tính tải và rủi ro chuyên sâu | Pipeline hoặc môi trường chuyên biệt |

Mỗi lớp cần có thời gian phản hồi và phạm vi rõ. Local nên ưu tiên kiểm tra nhanh, trong khi CI có thể thực hiện đầy đủ hơn trước khi merge hoặc release.

### 4.3. CI không nên phụ thuộc vào trạng thái máy cá nhân

Build CI cần bắt đầu từ workspace sạch hoặc được làm sạch theo quy tắc rõ. Không dựa vào file chưa commit, biến môi trường bí mật trên máy developer hoặc cache không có kiểm soát. Nếu local build thành công nhờ một thư viện đã cài toàn cục nhưng repository không khai báo dependency, CI sẽ thất bại.

Một build tốt phải xác định được đầu vào: source commit, toolchain, dependency lock, build configuration, environment variables không bí mật và artifact được tạo. Khi có cache, cache key cần phản ánh những đầu vào có thể thay đổi kết quả.

## 5. Reproducible build và hermetic build

Hai khái niệm này liên quan nhưng không hoàn toàn giống nhau.

- **Reproducible build:** cùng đầu vào được xác định có thể tạo ra artifact giống nhau hoặc tương đương theo tiêu chí đã định nghĩa.
- **Hermetic build:** build chỉ sử dụng những dependency và input được khai báo, không âm thầm phụ thuộc vào trạng thái ngoài kiểm soát như package cài sẵn trên máy hoặc network resource không được pin.

Hermeticity hỗ trợ reproducibility, nhưng không phải build nào cũng có thể hermetic tuyệt đối. Một số công việc cần tải dependency hoặc truy vấn nguồn bên ngoài; khi đó, cần kiểm soát registry, version, checksum và cache.

### 5.1. Những nguồn gây khác biệt

- Dependency được tải từ registry mà version không được pin.
- Runtime hoặc compiler khác phiên bản.
- OS package, locale, timezone hoặc encoding khác nhau.
- Thời gian hệ thống hoặc random seed ảnh hưởng artifact/test.
- Build script đọc biến môi trường không được khai báo.
- Network resource thay đổi trong lúc build.
- Generated file còn sót từ lần build trước.
- Cache chứa artifact không tương ứng với source hoặc toolchain hiện tại.

### 5.2. Các biện pháp cải thiện

- Dùng lockfile và checksum cho dependency.
- Pin toolchain và base image.
- Build trong workspace sạch hoặc container có cấu hình xác định.
- Khai báo rõ biến môi trường, locale và timezone cần thiết.
- Tránh dùng timestamp hoặc dữ liệu ngẫu nhiên không kiểm soát trong artifact.
- Dùng artifact registry có retention và provenance.
- Tách cache có thể tái sử dụng khỏi output cần được tạo mới.
- Ghi nhận source commit, build image, toolchain và dependency metadata.

### 5.3. Ví dụ về dependency locking

Một lockfile nên được commit cùng mã nguồn nếu package manager hỗ trợ. CI cần dùng chế độ cài đặt từ lockfile và thất bại khi manifest với lockfile không đồng bộ, thay vì tự cập nhật dependency ngoài ý muốn.

Với container image, pin digest cho base image giúp biết chính xác nội dung image. Tag dễ đọc vẫn có thể được ghi để người dùng nhận diện, nhưng digest mới là định danh bất biến trong build cần tái lập.

## 6. Giữ dependency local tương thích với CI và môi trường tích hợp

Ứng dụng thường phụ thuộc database, message broker, cache, object storage, identity provider hoặc API bên ngoài. Cần quyết định dependency nào chạy local, dependency nào dùng giả lập và dependency nào chỉ kiểm tra ở môi trường tích hợp.

### 6.1. Ma trận lựa chọn dependency

| Dependency | Cách chạy local | Cách kiểm chứng bổ sung |
|---|---|---|
| Database | Container cùng major version và schema/extension cần thiết | Integration test trên engine/profile gần production |
| Message broker | Container hoặc emulator phù hợp | Test delivery semantics, ordering, retry và dead-letter trên dịch vụ tương thích |
| Cache | Local instance với version được pin | Kiểm tra eviction, failover hoặc behavior managed nếu có yêu cầu |
| Object storage | Local emulator nếu phù hợp | Contract/integration test với provider thật cho IAM, lifecycle và consistency |
| External API | Mock hoặc stub cho unit/component test | Contract test và sandbox integration test |
| Identity provider | Test identity hoặc local token issuer được kiểm soát | Test authorization flow với provider tích hợp ở môi trường riêng |

Không nên dùng mock để thay thế mọi integration test. Mock có thể xác nhận ứng dụng phản ứng đúng với response đã định nghĩa, nhưng không chứng minh provider thật có cùng semantics hoặc cấu hình.

### 6.2. Compose dependency cho local

Một file compose có thể khởi động database và broker cần cho ứng dụng. Ví dụ:

```yaml
services:
  postgres:
    image: postgres:16.4
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders_dev
      POSTGRES_PASSWORD: local-only-password
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders_dev -d orders"]
      interval: 5s
      timeout: 3s
      retries: 10

  redis:
    image: redis:7.4
    ports:
      - "6379:6379"
```

Ví dụ chỉ dùng cho local development. Trong repository thực tế, không dùng mật khẩu mặc định này ở môi trường chia sẻ hoặc production. Nên pin image bằng digest khi cần tái lập nghiêm ngặt, giới hạn port exposure và dùng volume/cleanup policy phù hợp.

### 6.3. Health check và readiness

Ứng dụng không nên bắt đầu integration test ngay khi container process vừa khởi chạy. Cần đợi dependency sẵn sàng qua health check hoặc readiness probe. Nếu không, test có thể flaky do race condition.

Health check nên xác nhận khả năng phục vụ cần thiết, không chỉ kiểm tra process còn sống. Tuy nhiên, health endpoint cũng không nên chạy truy vấn nặng hoặc tạo side effect mỗi lần được gọi.

### 6.4. Quản lý schema và migration

Database local và CI cần dùng cùng migration scripts với thứ tự xác định. Test nên kiểm tra migration từ schema cũ đến schema mới, không chỉ khởi tạo database đã ở trạng thái cuối. Điều này giúp phát hiện lỗi triển khai migration và tương thích ngược.

Không nên để developer sửa schema local thủ công mà không cập nhật migration. Một môi trường local đã bị drift có thể làm test thành công dù CI hoặc production thất bại.

## 7. Đồng bộ cấu hình mà không chia sẻ secrets

Cấu hình là một trong những nguyên nhân phổ biến gây khác biệt. Tên biến môi trường, default, kiểu dữ liệu và cách validate cần được quản lý cùng ứng dụng. Giá trị thực tế có thể khác nhau theo môi trường; secrets phải được cấp theo cơ chế riêng.

### 7.1. Quản lý config schema

Có thể định nghĩa schema cho cấu hình:

```yaml
application:
  port:
    type: integer
    default: 8080
  databaseUrl:
    type: string
    required: true
  databasePoolSize:
    type: integer
    default: 10
  featureFlags:
    type: object
    default: {}
```

Schema giúp local, CI và runtime dùng cùng tên trường, kiểu dữ liệu và quy tắc validation. Giá trị default phải an toàn; cấu hình production không nên được suy ra từ giá trị local.

### 7.2. Phân biệt config và secret

Config thường chứa thông tin không bí mật như port, log level hoặc feature flag. Secret gồm password, token, private key và credential. Không commit secret vào `.env`, Dockerfile, test fixture hoặc manifest.

Local development có thể dùng secret giả hoặc credential ngắn hạn được cấp qua cơ chế đăng nhập của tổ chức. CI dùng secret store và workload identity; production dùng identity runtime với quyền tối thiểu. Cùng một tên biến có thể được sử dụng ở các môi trường, nhưng nguồn cấp và giá trị phải tách biệt.

### 7.3. Mẫu file môi trường

Repository có thể cung cấp `.env.example` với tên biến và giá trị không nhạy cảm:

```dotenv
APP_PORT=8080
LOG_LEVEL=debug
DATABASE_HOST=localhost
DATABASE_PORT=5432
DATABASE_NAME=orders
DATABASE_USER=orders_dev
DATABASE_PASSWORD=replace-with-local-secret
```

`.env.example` là tài liệu cấu hình, không phải nơi lưu credential thật. Cần đưa file chứa secret vào ignore rules và kiểm tra bằng secret scanning.

## 8. Làm cho test data có thể tái lập và an toàn

Test phụ thuộc dữ liệu thường flaky khi dùng database dùng chung hoặc dữ liệu thay đổi theo thời gian. Môi trường local và CI cần có cách tạo, reset và dọn test data rõ ràng.

### 8.1. Các loại test data

- **Fixture tĩnh:** dữ liệu nhỏ, version hóa cùng test để kiểm tra trường hợp xác định.
- **Factory:** tạo dữ liệu theo yêu cầu của test, tránh phụ thuộc ID hoặc thứ tự chạy.
- **Seed data:** dữ liệu nền để khởi động môi trường hoặc kiểm tra luồng phổ biến.
- **Synthetic data:** dữ liệu giả lập có cấu trúc giống thực tế nhưng không chứa dữ liệu cá nhân thật.
- **Sanitized snapshot:** bản sao đã được xử lý và phê duyệt, chỉ dùng khi chính sách cho phép.

### 8.2. Quy tắc cho test data

- Test nên tự tạo dữ liệu cần thiết và không dựa vào test khác chạy trước.
- Có thể reset database hoặc dùng schema/namespace riêng giữa các test suite.
- Dùng ID ổn định hoặc factory thay vì giả định sequence toàn cục.
- Không dùng dữ liệu production chưa được xử lý phù hợp.
- Dọn dữ liệu tạm sau test và bảo đảm cleanup có thể chạy lại.
- Kiểm tra test có thể chạy song song mà không ghi đè dữ liệu của nhau.

### 8.3. Kiểm tra timezone, locale và encoding

Lỗi chỉ xuất hiện trên CI đôi khi đến từ timezone hoặc locale khác. Test nên dùng timestamp có timezone rõ ràng, tránh phụ thuộc locale của máy và kiểm tra encoding nhất quán. Nếu ứng dụng hỗ trợ nhiều timezone, cần có test cho ranh giới ngày, giờ mùa hè ở khu vực liên quan và định dạng dữ liệu.

## 9. Xây dựng test pyramid và kiểm soát độ flaky

Môi trường tương thích chỉ có ý nghĩa nếu test cho phản hồi đáng tin cậy. Một suite test flaky khiến developer không biết lỗi đến từ code hay môi trường.

### 9.1. Chọn lớp test theo câu hỏi

| Loại test | Câu hỏi chính | Đặc điểm |
|---|---|---|
| Unit | Hàm hoặc module xử lý logic đúng không? | Nhanh, cô lập, ít dependency |
| Component | Một thành phần hoạt động đúng với dependency kiểm soát không? | Kiểm tra cấu hình và tích hợp cục bộ |
| Contract | Hai bên có hiểu cùng một giao diện và schema không? | Kiểm tra tương thích API/message |
| Integration | Ứng dụng giao tiếp đúng với dịch vụ thật hoặc tương thích không? | Có thể chậm hơn và cần môi trường quản lý |
| End-to-end | Luồng nghiệp vụ qua nhiều thành phần có hoạt động không? | Giá trị cao nhưng thường tốn thời gian và dễ flaky hơn |
| Performance | Hành vi dưới tải có đáp ứng mục tiêu không? | Cần workload, dữ liệu và hạ tầng kiểm soát |

Không có tỷ lệ test cố định phù hợp cho mọi dự án. Hãy tối ưu suite theo rủi ro và chi phí bảo trì. Các lỗi logic nên được bắt ở lớp nhanh nhất có thể; test end-to-end dùng cho những luồng tích hợp quan trọng.

### 9.2. Phân loại flaky test và môi trường

Khi test thất bại không ổn định, thu thập:

- Test name, seed và attempt number.
- Toolchain, image và dependency version.
- Thời gian chạy, timeout và tài nguyên được cấp.
- Log ứng dụng và dependency cùng correlation ID.
- Trạng thái service health và network.
- Sự khác biệt giữa local, CI và lần chạy trước.

Không nên tự động retry mọi test thất bại rồi chỉ báo kết quả cuối là pass. Retry có thể che lỗi race condition hoặc độ tin cậy thấp. Cần ghi nhận flaky retry rate và tạo công việc xử lý nguyên nhân.

### 9.3. Cô lập tài nguyên giữa các lần chạy

CI nên dùng database/schema, namespace hoặc resource prefix riêng theo job. Khi chạy song song, test không được ghi vào cùng một record hoặc queue nếu không có cơ chế cô lập. Cleanup cần chạy cả khi job thất bại hoặc bị hủy, và tài nguyên tạm nên có TTL để xử lý trường hợp cleanup bị gián đoạn.

## 10. Đồng bộ local và CI bằng cùng pipeline contract

Một cách thực tế để giảm drift là định nghĩa các bước build/test trong repository và để cả local lẫn CI gọi chúng. CI vẫn chịu trách nhiệm chạy trong môi trường sạch, kiểm soát quyền và lưu artifact.

### 10.1. Pipeline minh họa

```mermaid
flowchart TD
    A[Developer edits code] --> B[Local format and lint]
    B --> C[Local unit tests]
    C --> D[Local component/integration tests]
    D --> E[Commit and push]
    E --> F[CI creates clean workspace]
    F --> G[Resolve pinned toolchain and dependencies]
    G --> H[Build artifact]
    H --> I[Run unit, contract and integration tests]
    I --> J[Scan artifact and verify provenance]
    J --> K[Publish immutable artifact]
```

Các bước local có thể là một tập con để phản hồi nhanh. CI cần chạy lại những kiểm tra bắt buộc vì kết quả local không phải bằng chứng đáng tin cậy cho commit được merge.

### 10.2. Ví dụ CI gọi task dùng chung

```yaml
name: verify
on:
  pull_request:
  push:
    branches: [main]

jobs:
  build-and-test:
    runs-on: linux-standard
    steps:
      - uses: checkout-source
      - name: Verify toolchain
        run: ./scripts/check-toolchain.sh
      - name: Build and test
        run: make verify
      - name: Publish test reports
        if: always()
        run: ./scripts/collect-test-reports.sh
```

Đây là pseudoconfiguration để mô tả cấu trúc; cú pháp action/runner thực tế phụ thuộc CI provider. Runner image và action version cần được pin hoặc quản lý theo policy của tổ chức.

### 10.3. Kiểm tra môi trường trước khi chạy test

CI nên xác minh:

- Runtime và build tool đúng version.
- Lockfile không bị thay đổi ngoài ý muốn.
- Dependency registry có thể truy cập và checksum hợp lệ.
- Các dependency service đã sẵn sàng.
- Biến cấu hình bắt buộc tồn tại và có kiểu hợp lệ.
- Test data được khởi tạo từ trạng thái sạch.
- Không có secret bị in vào log.

Nếu prerequisite không đạt, báo lỗi môi trường cụ thể thay vì để test suite thất bại hàng loạt với thông báo khó hiểu.

## 11. Giảm khoảng cách giữa local, preview, staging và production

Không phải khác biệt nào cũng có thể loại bỏ. Thay vào đó, hãy quản lý khác biệt có chủ đích và kiểm tra những rủi ro không thể mô phỏng local.

### 11.1. Environment profile

Một profile có thể mô tả:

| Thuộc tính | Development | CI | Preview | Staging | Production |
|---|---|---|---|---|---|
| Toolchain | Pin theo project | Cùng manifest, image sạch | Cùng build artifact | Cùng artifact | Cùng artifact |
| Data | Synthetic/local | Fixture riêng từng job | Synthetic hoặc dữ liệu đã xử lý | Dữ liệu kiểm thử được phê duyệt | Dữ liệu thật theo policy |
| Scale | Nhỏ | Tối thiểu cho test | Theo nhu cầu PR | Gần cấu hình production cần kiểm tra | Theo tải và SLO |
| Identity | Developer identity | CI workload identity | Preview workload identity | Environment identity | Production workload identity |
| Secrets | Local secret mechanism | CI secret store | Scoped secret | Scoped secret | Runtime secret manager |
| Dependency | Container/emulator hoặc dev service | Ephemeral test services | Managed/ephemeral | Gần production | Production services |
| Access | Developer/team | Pipeline only | Team-scoped | Restricted | Strictly controlled |
| Lifetime | Theo máy hoặc workspace | Theo job | TTL | Theo lịch release/test | Long-lived |

Profile cần mô tả cả những khác biệt có chủ ý. Ví dụ, production dùng nhiều zone còn local dùng một instance; nhưng schema, migration và major engine version vẫn cần tương thích.

### 11.2. Dùng cùng artifact qua các môi trường

Build một artifact bất biến từ một commit rồi promote artifact đó qua preview, staging và production. Tránh build lại ở mỗi môi trường với dependency hoặc toolchain khác nhau, vì artifact có thể không còn tương đương.

Khác biệt theo môi trường nên được đưa vào cấu hình runtime và secret reference, không thay đổi nội dung artifact. Nếu cần build variant vì yêu cầu kiến trúc, phải có provenance và quy tắc kiểm thử rõ.

### 11.3. Kiểm tra parity cho những hành vi quan trọng

Các điểm cần kiểm tra ở môi trường gần production gồm:

- Network policy, DNS, TLS và certificate chain.
- Identity, authorization và secret rotation.
- Database engine behavior, extension, migration và connection pool.
- Queue delivery, ordering, retry và dead-letter behavior.
- Resource limits, autoscaling, concurrency và timeout.
- Observability, alerting và shutdown behavior.
- Deployment, rollback và backward compatibility.

Local test không thay thế được mọi kiểm tra này. Hãy chọn integration hoặc staging test cho những khác biệt có rủi ro cao.

## 12. Tích hợp môi trường phát triển vào IDP và project template

IDP có thể cung cấp trải nghiệm phát triển như một phần của template dự án. Khi tạo service mới, template nên thiết lập các file và lệnh cần thiết để developer bắt đầu mà không phải tự tìm hướng dẫn ở nhiều nơi.

### 12.1. Thành phần của template môi trường

- Toolchain manifest và lockfile ban đầu.
- Dev container hoặc script bootstrap.
- Docker Compose profile hoặc dependency launcher phù hợp.
- Lệnh build, lint, test và run dùng chung.
- Config schema cùng `.env.example` không chứa secret thật.
- Test fixture/factory và migration setup.
- CI workflow gọi cùng task build/test.
- Hướng dẫn debug, log, port forwarding và troubleshooting.
- Hướng dẫn teardown và cleanup tài nguyên local/ephemeral.

### 12.2. Không khóa mọi nhóm vào một IDE

Template có thể cung cấp cấu hình cho editor phổ biến, nhưng build và test phải chạy độc lập với editor. Developer dùng terminal, IDE hoặc remote workspace vẫn cần nhận cùng kết quả từ task chuẩn.

Nếu template yêu cầu một extension cụ thể, nên giải thích mục đích và cung cấp cách thực hiện tương đương qua CLI. Không để logic quan trọng chỉ tồn tại trong một nút bấm của IDE.

### 12.3. Cập nhật template và migration

Khi toolchain hoặc dependency nền thay đổi, đội nền tảng cần cập nhật template version và hướng dẫn nâng cấp cho project hiện có. Không tự động ghi đè file cấu hình local hoặc thay đổi dependency mà không có review.

Có thể dùng automated pull request để đề xuất nâng cấp version, cập nhật container image và lockfile. Nhóm ứng dụng kiểm tra thay đổi trong CI rồi merge theo quy trình thông thường.

## 13. Bảo mật trong môi trường phát triển và kiểm thử

Môi trường phát triển cần tiện lợi nhưng không được trở thành đường vòng cho kiểm soát bảo mật.

- Dùng dữ liệu synthetic hoặc dữ liệu đã xử lý phù hợp; không sao chép dữ liệu production tùy tiện.
- Không commit secret, token, private key hoặc certificate private.
- Giới hạn quyền của dev container, CI runner và workload theo nhu cầu.
- Không chạy script bootstrap không tin cậy với quyền quản trị máy hoặc credential rộng.
- Quét dependency và image; có quy trình cập nhật lỗ hổng.
- Tách network và identity của development, CI, preview, staging và production.
- Kiểm soát artifact và provenance để tránh build từ dependency không đáng tin cậy.
- Dọn credential và tài nguyên tạm khi workspace hoặc job kết thúc.

Local development có thể dùng mock credential hoặc identity ngắn hạn. CI cần identity riêng để truy cập registry và dependency; không dùng token cá nhân của developer trong pipeline.

## 14. Đo lường tính tương thích và trải nghiệm phát triển

Đo lường cần phản ánh cả chất lượng build/test và tốc độ phản hồi cho developer.

| Mục tiêu | Chỉ số gợi ý | Cách diễn giải |
|---|---|---|
| Onboarding nhanh | Thời gian từ clone đến lần test thành công đầu tiên | Phản ánh chất lượng bootstrap và tài liệu |
| Môi trường tái lập | Tỷ lệ setup thành công trên máy/workspace mới | Phát hiện dependency ẩn và cấu hình thiếu |
| Build consistency | Tỷ lệ build local/CI có kết quả tương đương trên cùng commit | Cần phân loại khác biệt do input, OS hoặc toolchain |
| CI reliability | Tỷ lệ pipeline fail do môi trường hoặc dependency | Tách khỏi lỗi code và test assertion |
| Feedback speed | Thời gian chạy lint/unit test và thời gian CI phản hồi | Đánh giá vòng lặp developer |
| Flaky tests | Tỷ lệ test thất bại không ổn định hoặc cần retry | Đánh giá độ tin cậy của suite |
| Dependency drift | Số project dùng toolchain/dependency ngoài phiên bản hỗ trợ | Theo dõi rủi ro và nhu cầu nâng cấp |
| Security hygiene | Secret leak, dependency vulnerability và image compliance | Đánh giá kiểm soát trong dev/build |
| Resource efficiency | Thời gian và chi phí preview/CI resource | Cân bằng chất lượng test và chi phí |

Không nên tối ưu tỷ lệ local/CI pass bằng cách bỏ test hoặc làm yếu điều kiện kiểm tra. Hãy theo dõi loại lỗi và nơi phát hiện để biết liệu tương thích có thực sự tốt hơn hay chỉ ít phát hiện lỗi hơn.

## 15. Những sai lầm thường gặp

- **Đồng nhất mọi môi trường:** cố làm local giống production về mọi chi tiết khiến setup nặng và nguy hiểm. Hãy thống nhất các yếu tố ảnh hưởng kết quả và quản lý khác biệt có chủ đích.
- **Dùng `latest` cho toolchain:** cùng commit có thể build bằng dependency khác nhau theo thời điểm. Hãy pin version và quản lý nâng cấp.
- **Chỉ ghi phiên bản trong README:** máy local, container và CI vẫn có thể dùng cấu hình khác. Hãy dùng manifest được công cụ tiêu thụ.
- **Local và CI chạy lệnh khác nhau:** kết quả không tương đương. Hãy định nghĩa task trong repository và tái sử dụng.
- **Mock tất cả dependency:** bỏ lỡ khác biệt semantics của provider thật. Hãy bổ sung contract và integration test phù hợp.
- **Dùng shared dev database không cô lập:** test và developer ảnh hưởng dữ liệu của nhau. Hãy dùng namespace/schema hoặc dependency ephemeral.
- **Test phụ thuộc thứ tự:** test suite chạy đơn lẻ pass nhưng chạy song song thất bại. Hãy tự tạo fixture và cô lập state.
- **Build phụ thuộc cache hoặc file tồn dư:** máy cá nhân pass nhưng workspace sạch thất bại. Hãy kiểm tra clean build trong CI.
- **Chia sẻ secret để tiện setup:** tăng nguy cơ lộ credential. Hãy dùng secret store và identity theo môi trường.
- **Build lại artifact ở từng môi trường:** tạo ra các binary khác nhau giữa staging và production. Hãy promote cùng artifact bất biến.
- **Retry test flaky mà không điều tra:** che giấu lỗi race hoặc môi trường. Hãy đo và xử lý nguyên nhân.
- **Không cập nhật project cũ:** template mới tốt hơn nhưng codebase hiện tại vẫn dùng toolchain lỗi thời. Hãy có migration guidance và tự động hóa nâng cấp có review.

## 16. Checklist giữ tương thích giữa phát triển, build và kiểm thử

Trước khi công bố template hoặc golden path cho một loại dịch vụ, hãy xác nhận:

- [ ] Đã xác định môi trường nào cần tương thích và những khác biệt nào được phép.
- [ ] Runtime, compiler, build tool, dependency và base image có nguồn version rõ ràng.
- [ ] Lockfile và toolchain manifest được commit và kiểm tra trong CI.
- [ ] Developer có lệnh bootstrap, run, test và teardown có thể lặp lại.
- [ ] Local và CI gọi cùng task build/test đã định nghĩa trong repository.
- [ ] CI chạy trong workspace sạch và không phụ thuộc trạng thái máy cá nhân.
- [ ] Dependency local được pin và có health/readiness check.
- [ ] Mock/emulator được dùng đúng phạm vi và có integration/contract test bổ sung.
- [ ] Migration, fixture và test data có thể tái lập, cô lập và dọn an toàn.
- [ ] Config schema nhất quán; secret được cấp qua cơ chế riêng.
- [ ] Preview/staging dùng artifact bất biến và profile được công bố.
- [ ] Các khác biệt cloud/network/identity/performance được kiểm tra ở môi trường phù hợp.
- [ ] Template có owner, version, changelog và migration guidance.
- [ ] Có chỉ số theo dõi setup, build consistency, flaky test, drift và feedback speed.

Giữ trải nghiệm phát triển tương thích với build và kiểm thử là việc quản lý hợp đồng môi trường xuyên suốt vòng đời phần mềm. Khi toolchain và dependency có nguồn sự thật, local cùng CI dùng chung task, test data có thể tái lập và khác biệt giữa các môi trường được ghi nhận rõ, developer nhận phản hồi nhanh hơn và lỗi do môi trường giảm xuống. IDP có thể đóng gói những thực hành này trong project template và golden path để các nhóm bắt đầu nhanh mà vẫn tạo ra artifact có thể kiểm chứng và vận hành đáng tin cậy.
