# Quản lý phiên bản runtime, database và dịch vụ phụ trợ

Một test có thể pass trên máy của lập trình viên nhưng fail trong CI hoặc staging dù mã nguồn không thay đổi. Nguyên nhân đôi khi nằm ở môi trường: runtime khác phiên bản, database dùng engine hoặc cấu hình khác, migration chưa được áp dụng, cache còn dữ liệu cũ, hoặc dịch vụ phụ trợ phản hồi theo cách khác với môi trường phát triển. Nếu nhóm không ghi nhận và kiểm soát các thành phần này, kết quả kiểm thử khó tái lập và việc phân tích lỗi dễ đi sai hướng.

Quản lý môi trường kiểm thử cần xác định **thành phần nào đang chạy, phiên bản nào được sử dụng, cấu hình nào có ảnh hưởng và các thành phần phụ thuộc tương tác ra sao**. Runtime, database và dịch vụ phụ trợ phải được quản lý như một phần của đối tượng kiểm thử. Khi chúng thay đổi, nhóm cần đánh giá tác động, cập nhật baseline và xác minh lại môi trường trước khi dùng kết quả để đưa ra quyết định.

## 1. Phân biệt các thành phần trong môi trường

Một môi trường kiểm thử thường có nhiều lớp. Mỗi lớp có vòng đời và cách định danh khác nhau; chỉ ghi tên môi trường như `staging` hoặc `test` không đủ để tái lập điều kiện đã chạy.

| Thành phần | Nội dung cần quản lý | Ví dụ thông tin cần ghi |
|---|---|---|
| Runtime | Nền tảng thực thi ứng dụng và thư viện runtime | JDK/JVM, Node.js, Python, .NET runtime, phiên bản và kiến trúc |
| Build tool và dependency | Công cụ biên dịch, đóng gói và thư viện ứng dụng | Maven/Gradle, npm/pnpm, lockfile, package version |
| Database engine | Hệ quản trị cơ sở dữ liệu và phiên bản máy chủ | PostgreSQL, MySQL, SQL Server, phiên bản và image digest |
| Database schema | Cấu trúc dữ liệu và trạng thái migration | Schema revision, migration đã áp dụng, extension, collation |
| Dịch vụ phụ trợ | Dịch vụ mà ứng dụng hoặc test gọi đến | Redis, message broker, object storage, search engine, email sandbox |
| Cấu hình kết nối | Endpoint, giao thức, timeout, pool và cơ chế xác thực | Host nội bộ, TLS mode, connection pool, retry policy |
| Hạ tầng thực thi | Nền tảng cung cấp tài nguyên cho các thành phần | Container image, OS, architecture, Kubernetes version hoặc runner |
| Dữ liệu kiểm thử | Seed, fixture, snapshot và trạng thái dữ liệu | Dataset revision, fixture version, ngày tạo và phạm vi sử dụng |

Runtime không đồng nghĩa với phiên bản ngôn ngữ được ghi trong mã nguồn. Ví dụ, ứng dụng Java có thể được biên dịch bằng một JDK nhưng chạy trên JVM khác. Tương tự, phiên bản package được khai báo trong manifest có thể khác phiên bản thực tế nếu dependency không được khóa hoặc quá trình cài đặt resolve theo quy tắc động.

Database engine version cũng không đồng nghĩa với schema version. Hai môi trường có thể cùng chạy một phiên bản PostgreSQL nhưng khác migration, extension, collation hoặc cấu hình. Một test cần dữ liệu và schema cụ thể có thể fail dù engine đã đúng phiên bản.

## 2. Quản lý phiên bản runtime

Runtime quyết định cách chương trình được thực thi. Khác biệt giữa các phiên bản có thể ảnh hưởng đến API, garbage collection, xử lý lỗi, bảo mật, TLS, Unicode, định dạng ngày giờ, hiệu năng và hành vi của thư viện nền tảng.

### 2.1. Xác định runtime cần pin

Trước khi chạy test, xác định runtime mà sản phẩm hỗ trợ và runtime mà pipeline thực tế sử dụng. Các thông tin cần ghi gồm:

- Tên runtime và phiên bản đầy đủ, bao gồm patch hoặc build nếu có ý nghĩa.
- Nhà cung cấp hoặc distribution khi các bản phân phối có khác biệt.
- Kiến trúc CPU như x64 hoặc ARM64.
- Hệ điều hành hoặc base image cung cấp runtime.
- Phiên bản dùng khi build và phiên bản dùng khi chạy.
- Các tùy chọn runtime có ảnh hưởng đến hành vi, chẳng hạn memory limit, timezone, locale, encoding hoặc JVM flags.

Không dựa vào alias động như `latest`, `stable` hoặc một major version chưa được resolve. Các alias này có thể trỏ đến phiên bản khác vào lần chạy sau. Hãy pin phiên bản cụ thể hoặc pin image digest, sau đó lưu lại phiên bản thực tế đã được resolve.

Ví dụ, với ứng dụng Java, cần ghi JDK dùng để biên dịch, JVM chạy ứng dụng, mức bytecode mục tiêu và các JVM options liên quan. Với Node.js, ghi phiên bản Node và package manager; với Python, ghi phiên bản interpreter và công cụ quản lý dependency; với .NET, phân biệt SDK dùng build và runtime dùng thực thi.

### 2.2. Khóa dependency và build tool

Pin runtime nhưng không khóa thư viện vẫn có thể khiến hai lần chạy tạo ra môi trường khác nhau. Dùng cơ chế lock phù hợp với hệ sinh thái:

- Java: khóa phiên bản plugin và dependency trong Maven/Gradle; dùng dependency locking hoặc cơ chế tương đương khi phù hợp.
- JavaScript/TypeScript: commit lockfile của npm, pnpm hoặc Yarn và dùng chế độ cài đặt tôn trọng lockfile trong CI.
- Python: khóa phiên bản package và hash theo công cụ quản lý dependency của dự án.
- .NET: khóa SDK qua `global.json` khi cần, quản lý package version và nguồn package.

Không chỉ pin thư viện trực tiếp. Dependency bắc cầu (transitive dependencies), plugin build, compiler và image nền cũng có thể thay đổi kết quả. Khi nâng cấp, ghi lại tập thay đổi và chạy kiểm thử phù hợp với phạm vi ảnh hưởng.

### 2.3. Xác minh runtime thực tế

Thông tin cấu hình mong muốn cần được đối chiếu với runtime đang chạy. Có thể kiểm tra từ lệnh phiên bản, metadata tiến trình, health endpoint hoặc thông tin do ứng dụng công bố. Ví dụ:

```bash
java -version
node --version
python --version
dotnet --info
```

Chỉ chạy lệnh phù hợp với stack của dự án. Trong CI, lưu kết quả vào metadata của lần chạy. Với container, ghi image reference và digest; với Kubernetes, có thể đối chiếu image của Pod đang chạy thay vì chỉ xem tag trong manifest triển khai.

Nếu ứng dụng có endpoint health hoặc diagnostics, chỉ công bố thông tin phiên bản cần thiết trong môi trường có kiểm soát. Không để endpoint công khai tiết lộ biến môi trường, đường dẫn nội bộ, thông tin xác thực hoặc cấu hình nhạy cảm.

### 2.4. Kiểm tra thay đổi runtime

Khi nâng runtime, kiểm thử không nên chỉ xác nhận ứng dụng khởi động. Cần đánh giá các hành vi có thể thay đổi:

- Khởi động, dừng và xử lý lỗi khi thiếu tài nguyên.
- Kết nối TLS, chứng chỉ và giao tiếp với dịch vụ phụ thuộc.
- Xử lý ngày giờ, timezone, locale, encoding và Unicode.
- Tương thích thư viện, reflection, module hoặc API nền tảng.
- Serialization, định dạng dữ liệu và giao tiếp giữa các service.
- Memory, CPU, thread, garbage collection và giới hạn concurrency.
- Logging, metrics, tracing và cơ chế shutdown.

Chọn test theo rủi ro của stack. Ví dụ, nâng JDK có thể cần unit test, integration test, kiểm tra tương thích dependency và một số bài kiểm thử hiệu năng đại diện. Không mặc định rằng mọi test đều phải chạy trên mọi runtime nếu kiến trúc không sử dụng runtime đó.

## 3. Quản lý phiên bản và trạng thái database

Database là một phần của môi trường thực thi và dữ liệu kiểm thử. Cần quản lý cả phiên bản engine, cấu trúc schema, extension, cấu hình và dữ liệu. Chỉ kiểm tra kết nối thành công chưa chứng minh database phù hợp với test.

### 3.1. Pin database engine và image

Ghi tên hệ quản trị, phiên bản major/minor/patch khi cần, kiến trúc, image hoặc package distribution và cấu hình khởi động. Với container, nên dùng image tag cụ thể kết hợp digest để nhận diện chính xác nội dung đã chạy.

Ví dụ, `postgres:16` chỉ thể hiện một major line và có thể được cập nhật patch. Nếu cần tái lập chính xác, nhóm nên pin patch phù hợp và ghi digest của image đã resolve. Cần có quy trình cập nhật bảo mật để pin phiên bản không biến thành việc giữ mãi một bản cũ.

Không dùng một database engine phiên bản bất kỳ chỉ vì máy phát triển đã cài sẵn. Phiên bản kiểm thử cần phản ánh phiên bản được hỗ trợ hoặc phiên bản production mục tiêu. Nếu cần kiểm tra nâng cấp, tạo một kịch bản riêng mô tả phiên bản nguồn, phiên bản đích và trạng thái dữ liệu trước/sau migration.

### 3.2. Phân biệt engine version và schema revision

Engine version cho biết phần mềm database đang chạy. Schema revision cho biết cấu trúc dữ liệu đã được cập nhật đến migration nào. Cần ghi cả hai.

Các yếu tố schema thường cần theo dõi:

- Bảng, cột, kiểu dữ liệu, index, constraint và trigger.
- Migration đã áp dụng, chưa áp dụng hoặc bị lỗi giữa chừng.
- Extension và phiên bản extension.
- Character set, collation, timezone và quy tắc so sánh dữ liệu.
- User, role và quyền truy cập mà ứng dụng sử dụng.
- Stored procedure, function, view và cấu hình có ảnh hưởng đến query.

Hai môi trường cùng engine version nhưng khác schema có thể cho kết quả khác. Ví dụ, test tìm kiếm không phân biệt hoa thường có thể hoạt động khác khi collation khác; test thời gian có thể lệch khi timezone của database hoặc session không được đặt nhất quán.

### 3.3. Quản lý migration

Migration cần được lưu trong source control, có thứ tự hoặc version rõ ràng và có thể xác định trạng thái đã áp dụng. Pipeline nên kiểm tra schema trước khi chạy test chính.

Một quy trình migration có kiểm soát gồm:

1. Xác định phiên bản schema hiện tại và phiên bản đích.
2. Kiểm tra migration mới trong môi trường tương đương với môi trường kiểm thử.
3. Áp dụng migration theo đúng công cụ và thứ tự của dự án.
4. Xác minh migration history và cấu trúc thực tế sau khi áp dụng.
5. Chạy test liên quan đến đọc/ghi dữ liệu, constraint, query và luồng nghiệp vụ bị ảnh hưởng.
6. Ghi lại trạng thái migration vào metadata của lần chạy.

Không chỉnh sửa migration đã được áp dụng ở các môi trường dùng chung nếu quy trình dự án yêu cầu migration bất biến. Với thay đổi schema đã phát hành, tạo migration mới để tiến về trạng thái mong muốn. Khi có lỗi, cần biết migration nào đã hoàn tất, migration nào dở dang và cách phục hồi được hỗ trợ.

### 3.4. Quản lý dữ liệu kiểm thử

Dữ liệu là một phần của baseline. Nên phân biệt:

- **Seed data:** dữ liệu nền ổn định, thường dùng chung và chủ yếu đọc.
- **Fixture:** dữ liệu được tạo cho một test hoặc nhóm test với vòng đời rõ ràng.
- **Snapshot:** bản sao trạng thái tại một thời điểm, dùng để khởi tạo môi trường hoặc tái lập lỗi.
- **Synthetic data:** dữ liệu giả lập được tạo theo quy tắc để kiểm thử nhiều trường hợp.
- **Production-derived data:** dữ liệu có nguồn từ production; cần được phê duyệt, giảm thiểu và ẩn danh trước khi sử dụng.

Mỗi bộ dữ liệu nên có version hoặc revision, nguồn tạo, thời điểm, phạm vi sử dụng và cách khôi phục. Không để test ghi đè seed chung hoặc dùng cùng một bản ghi mutable cho nhiều worker. Khi chạy song song, cấp namespace hoặc dữ liệu riêng cho từng test run/worker.

Snapshot không tự động an toàn hoặc luôn tái lập được. Cần ghi engine version, schema revision, extension, cấu hình và cách tạo snapshot. Nếu snapshot có dữ liệu nhạy cảm, áp dụng ẩn danh và quyền truy cập trước khi chia sẻ.

## 4. Quản lý dịch vụ phụ trợ

Ứng dụng thường phụ thuộc vào nhiều dịch vụ ngoài database chính: cache, message broker, search engine, object storage, email/SMS gateway, identity provider, payment sandbox, dịch vụ định tuyến hoặc API của đối tác. Những dịch vụ này có thể làm test không ổn định nếu phiên bản, endpoint, dữ liệu hoặc trạng thái không được kiểm soát.

### 4.1. Lập danh mục phụ thuộc

Với từng dịch vụ, ghi nhận:

| Trường | Câu hỏi cần trả lời |
|---|---|
| Tên và vai trò | Ứng dụng dùng dịch vụ để làm gì? |
| Phiên bản hoặc nhà cung cấp | Đang dùng bản nào, API version nào hoặc sandbox nào? |
| Endpoint và giao thức | Kết nối qua host, port, TLS hay protocol nào? |
| Cấu hình | Timeout, retry, pool, topic, queue, namespace hoặc quota là gì? |
| Xác thực | Dùng service account, certificate hay secret reference nào? |
| Dữ liệu và trạng thái | Có cần seed, reset, topic, bucket hoặc index riêng không? |
| Readiness | Kiểm tra điều kiện sẵn sàng bằng health check hoặc probe nào? |
| Chủ sở hữu | Nhóm nào quản lý dịch vụ và xử lý sự cố? |
| Fallback | Khi dịch vụ không khả dụng, test bị block, retry hay dùng sandbox/mock? |

Danh mục này giúp xác định phụ thuộc thực tế thay vì chỉ ghi một danh sách tên service. Ví dụ, hai dịch vụ cùng có health endpoint nhưng một dịch vụ có thể trả lời health trong khi queue chưa nhận message; cần readiness check phù hợp với hành vi mà test cần.

### 4.2. Pin phiên bản và hợp đồng API

Với dịch vụ tự quản lý, pin image hoặc package version và lưu digest khi cần tái lập. Với dịch vụ bên ngoài, ghi nhà cung cấp, môi trường sandbox, API version, endpoint logic và thời điểm xác minh. Không dùng endpoint production thật trong test tự động nếu chưa có quy trình cho phép và kiểm soát tác động.

Hợp đồng API cần được quản lý cùng phiên bản schema request/response, authentication scope, error code và giới hạn. Khi một service nâng phiên bản, chạy contract test và integration test trên các consumer bị ảnh hưởng. Nếu service có thể thay đổi độc lập, ghi rõ phiên bản mà môi trường test đã kết nối tại thời điểm chạy.

### 4.3. Chọn dịch vụ thật, sandbox, mock hay stub

Không phải mọi test đều cần gọi dịch vụ bên ngoài thật. Chọn cách tích hợp theo mục tiêu:

- **Service thật trong môi trường kiểm thử:** phù hợp để xác minh tích hợp thực tế, nhưng cần quản lý phiên bản, dữ liệu, chi phí và tính sẵn sàng.
- **Sandbox của nhà cung cấp:** phù hợp khi cần xác minh giao thức hoặc luồng tích hợp mà không tác động production; hành vi sandbox có thể khác hệ thống thật.
- **Mock:** mô phỏng hành vi và phản hồi do test điều khiển, hữu ích cho unit test hoặc kiểm tra nhánh lỗi.
- **Stub/fake:** cung cấp một triển khai đơn giản hoặc phản hồi cố định, hữu ích cho test lặp lại và độc lập.
- **Service virtualization:** mô phỏng một dịch vụ hoặc chuỗi tương tác phức tạp khi môi trường thật không sẵn có hoặc khó điều khiển.

Mock và stub giúp test ổn định nhưng không chứng minh tích hợp thật hoạt động. Cần có một tập contract/integration test gọi dịch vụ thật hoặc sandbox phù hợp để kiểm tra ranh giới giao tiếp. Ngược lại, dùng dịch vụ thật cho mọi unit test khiến test chậm, khó tái lập và dễ bị ảnh hưởng bởi sự cố bên ngoài.

### 4.4. Quản lý queue, cache và storage

Các dịch vụ trạng thái như Redis, message broker và object storage cần được cô lập theo test run hoặc namespace khi có thể.

- Cache: ghi phiên bản, TTL, eviction policy và cách xóa hoặc làm mới cache trước test.
- Message broker: ghi broker version, topic/queue, partition hoặc routing, retention và cách cô lập consumer group.
- Object storage: dùng bucket hoặc prefix riêng, kiểm soát quyền và cleanup theo tài nguyên của lần chạy.
- Search engine: ghi engine version, index mapping và trạng thái reindex; không dùng index mutable chung cho các test ghi đồng thời.
- Email/SMS sandbox: dùng mailbox hoặc recipient giả lập, giới hạn gửi và xóa dữ liệu theo chính sách.

Một health check chỉ xác nhận dịch vụ đang hoạt động ở mức cơ bản. Test cần xác minh readiness theo chức năng, chẳng hạn producer có thể gửi message và consumer nhận được, hoặc ứng dụng có thể ghi rồi đọc lại một object trong bucket thử nghiệm.

## 5. Mô hình hóa môi trường bằng cấu hình có thể tái lập

Môi trường nên được định nghĩa bằng cấu hình được quản lý phiên bản, chẳng hạn Docker Compose, Kubernetes manifests, Helm values hoặc công cụ infrastructure-as-code. Cấu hình cần thể hiện phiên bản runtime, database, dịch vụ phụ trợ, cổng kết nối, health check và cách cấp secret.

Ví dụ Docker Compose minh họa một môi trường tích hợp tối giản:

```yaml
services:
  app:
    image: "registry.example.test/order-api:<app-version>@sha256:<app-digest>"
    environment:
      APP_PROFILE: "test"
      DB_HOST: "db"
      DB_PORT: "5432"
      DB_NAME: "orders_test"
      DB_USER: "app_test"
      DB_PASSWORD_FILE: "/run/secrets/db_password"
      CACHE_HOST: "cache"
    depends_on:
      db:
        condition: service_healthy
      cache:
        condition: service_healthy
    secrets:
      - db_password

  db:
    image: "postgres:<pinned-version>@sha256:<db-digest>"
    environment:
      POSTGRES_DB: "orders_test"
      POSTGRES_USER: "app_test"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app_test -d orders_test"]
      interval: 5s
      timeout: 3s
      retries: 10

  cache:
    image: "redis:<pinned-version>@sha256:<cache-digest>"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  db_data:

secrets:
  db_password:
    file: "./secrets/db_password.txt"
```

Đây là ví dụ cấu trúc để minh họa việc pin image, kiểm tra health và cấp secret qua file. Placeholder như `<pinned-version>` và `<db-digest>` phải được thay bằng giá trị hợp lệ của dự án; không commit secret thật vào repository. Cú pháp `depends_on` với điều kiện health phụ thuộc phiên bản Docker Compose được sử dụng. Nếu công cụ không hỗ trợ điều kiện đó, cần triển khai readiness check tương đương trong entrypoint hoặc pipeline.

### 5.1. Dùng manifest môi trường

Ngoài file cấu hình triển khai, có thể tạo một manifest không chứa bí mật để mô tả trạng thái thực tế:

```yaml
environment:
  id: "integration-test"
  revision: 12
  application:
    build_id: "build-1842"
    artifact_digest: "sha256:<app-digest>"
    profile: "test"
  runtime:
    name: "Java"
    version: "<resolved-runtime-version>"
    image_digest: "sha256:<runtime-image-digest>"
  database:
    engine: "PostgreSQL"
    version: "<resolved-db-version>"
    schema_revision: "2026.12.04"
    extensions:
      - "<extension-name>@<extension-version>"
  dependencies:
    cache: "Redis <resolved-version>"
    message_broker: "<broker-name> <resolved-version>"
    payment: "sandbox-api-v2"
  configuration:
    timezone: "UTC"
    locale: "vi_VN"
    feature_flags:
      new_checkout: true
```

Manifest cần phản ánh giá trị thực tế đã resolve, không chỉ giá trị mong muốn trong file cấu hình. Nếu runtime hoặc service được cập nhật tự động, lưu phiên bản thực tế và digest sau khi môi trường khởi động.

## 6. Kiểm tra readiness trước khi chạy test

Một container ở trạng thái running chưa chắc ứng dụng đã sẵn sàng. Database có thể đang recovery, migration chưa hoàn tất, broker chưa tạo topic hoặc ứng dụng chưa kết nối được với dịch vụ phụ thuộc. Nhóm cần phân biệt:

- **Liveness:** tiến trình còn sống và không ở trạng thái cần khởi động lại.
- **Readiness:** thành phần đã sẵn sàng nhận công việc hoặc phục vụ test.
- **Dependency readiness:** các dịch vụ và tài nguyên mà test cần đã sẵn sàng theo mục tiêu cụ thể.

Một trình tự readiness check có thể gồm:

1. Xác nhận runner và container image đúng phiên bản/digest.
2. Xác nhận runtime khởi động và ứng dụng đang dùng đúng phiên bản.
3. Kiểm tra database có thể kết nối bằng tài khoản kiểm thử.
4. Xác minh schema revision và migration history ở trạng thái mong đợi.
5. Kiểm tra extension, quyền, collation và timezone cần thiết.
6. Xác minh cache, broker, storage và dịch vụ phụ trợ cần cho test.
7. Kiểm tra endpoint readiness của ứng dụng và một thao tác smoke có kiểm soát.
8. Ghi kết quả cùng thời điểm, phiên bản và bằng chứng vào manifest của lần chạy.

Readiness check cần có timeout và thông báo lỗi đủ cụ thể. Tránh dùng vòng lặp retry vô hạn hoặc chỉ chờ một khoảng thời gian cố định mà không kiểm tra trạng thái thực tế. Nếu điều kiện không đạt, đánh dấu môi trường chưa sẵn sàng và chặn đúng test phụ thuộc; không tính những test chưa thực thi thành pass hoặc fail.

## 7. Cô lập, làm mới và dọn dẹp môi trường

Test cần dữ liệu và tài nguyên có thể dự đoán. Có thể dùng môi trường riêng cho từng test run, database/schema riêng, namespace riêng trong cluster hoặc fixture có vòng đời giới hạn.

### 7.1. Chọn chiến lược cô lập

| Chiến lược | Phù hợp khi | Điểm cần kiểm soát |
|---|---|---|
| Môi trường riêng cho mỗi test run | Cần kiểm thử tích hợp sâu hoặc nhiều run chạy đồng thời | Chi phí tạo/hủy, quota và thời gian provision |
| Database/schema riêng | Nhiều test cần dữ liệu độc lập nhưng có thể dùng chung engine | Migration, quyền, connection string và cleanup |
| Namespace riêng | Dịch vụ hỗ trợ namespace, topic, bucket hoặc prefix | Quyền truy cập, quota và TTL |
| Transaction rollback | Test thao tác dữ liệu trong cùng transaction và không cần commit qua service khác | Tác dụng phụ ngoài transaction, sequence và concurrency |
| Fixture dùng chung chỉ đọc | Dữ liệu nền ổn định và không bị test thay đổi | Quyền chỉ đọc, version và quy trình refresh |

Không có một chiến lược phù hợp cho mọi test. Chọn mức cô lập nhỏ nhất vẫn đảm bảo test độc lập và có thể tái lập.

### 7.2. Làm mới dữ liệu có kiểm soát

Khi test phụ thuộc vào dữ liệu cũ, cần có cách khởi tạo lại trạng thái từ seed hoặc snapshot đã định phiên bản. Quy trình refresh cần xác định rõ dữ liệu nào bị thay thế, ai được phép chạy và môi trường nào được áp dụng. Không chạy lệnh reset hoặc xóa dữ liệu rộng trên môi trường dùng chung nếu chưa xác minh phạm vi.

### 7.3. Dọn dẹp sau test

Cleanup cần idempotent và chỉ xóa tài nguyên thuộc test run hiện tại. Dùng ID, namespace hoặc tag sở hữu để tránh xóa nhầm dữ liệu của worker khác. Với môi trường tạm thời, nên có TTL hoặc tác vụ dọn dẹp độc lập để xử lý trường hợp pipeline bị hủy trước khi teardown chạy.

Giữ lại artifact và dữ liệu cần thiết để điều tra theo chính sách lưu trữ. Không xóa database hoặc log ngay khi test kết thúc nếu còn cần phân tích defect. Khi cần giữ snapshot để tái lập lỗi, ghi rõ nguồn, phiên bản và quyền truy cập.

## 8. Quản lý thay đổi và phát hiện environment drift

Environment drift là tình trạng môi trường thực tế lệch khỏi cấu hình hoặc baseline đã được phê duyệt. Drift có thể xuất hiện khi một người cập nhật package thủ công, image tag thay đổi, migration được chạy ngoài pipeline, secret được xoay vòng, feature flag bị bật/tắt hoặc một dịch vụ phụ trợ tự nâng phiên bản.

Để phát hiện drift:

- So sánh manifest mong muốn với trạng thái thực tế của runtime, image, database và service.
- Lưu image digest và phiên bản đã resolve thay vì chỉ lưu tag.
- Theo dõi migration history và schema revision.
- Kiểm tra cấu hình đã áp dụng, feature flag và endpoint phụ thuộc.
- Giới hạn thay đổi thủ công; đưa thay đổi môi trường qua pull request hoặc quy trình có audit.
- Định kỳ tái tạo môi trường từ cấu hình để phát hiện bước setup bị thiếu.
- Gắn cảnh báo khi service version hoặc schema thay đổi ngoài kế hoạch.

Khi phát hiện drift, đánh giá liệu test đã chạy trên môi trường sai hay chưa. Nếu có, xác định khoảng thời gian bị ảnh hưởng, những kết quả cần chạy lại và baseline chính xác. Không sửa manifest sau sự kiện để làm như môi trường đã đúng từ đầu; cần giữ lại trạng thái thực tế đã tạo ra kết quả.

### 8.1. Quy trình nâng phiên bản

Khi nâng runtime, database hoặc dịch vụ phụ trợ:

1. Ghi phiên bản hiện tại, phiên bản đích và lý do nâng cấp.
2. Kiểm tra tương thích giữa ứng dụng, driver, ORM, migration tool và service consumer.
3. Xây dựng môi trường thử nghiệm từ cấu hình mới, giữ lại baseline cũ để so sánh nếu cần.
4. Chạy smoke, contract, integration, regression và kiểm thử hiệu năng theo tác động.
5. Kiểm tra dữ liệu, migration, backup/restore hoặc khả năng phục hồi khi thay đổi database.
6. Ghi kết quả, artifact và các vấn đề còn tồn tại.
7. Chỉ cập nhật baseline dùng chung sau khi quy trình review và chấp nhận rủi ro hoàn tất.

Với database, cần đặc biệt chú ý khả năng tương thích ngược giữa ứng dụng cũ và schema mới trong quá trình triển khai theo nhiều bước. Với message broker hoặc service API, kiểm tra consumer/producer và các phiên bản giao thức có thể cùng tồn tại trong giai đoạn chuyển tiếp.

## 9. Chẩn đoán lỗi môi trường và phân biệt với defect

Khi test fail, cần xác định lỗi đến từ ứng dụng, môi trường, dữ liệu, dịch vụ phụ trợ hay test harness. Không kết luận chỉ dựa vào thông báo lỗi đầu tiên.

Một trình tự điều tra hữu ích:

1. Xác nhận Test Run ID, build, runtime, database engine/schema và phiên bản dịch vụ thực tế.
2. Đối chiếu với baseline đã phê duyệt và kiểm tra drift.
3. Xem health/readiness, log khởi động, kết nối, migration và trạng thái phụ thuộc.
4. Kiểm tra dữ liệu đầu vào, fixture và quyền truy cập.
5. Thử tái hiện bằng cùng artifact và cùng manifest môi trường.
6. Nếu có thể, thay đổi một yếu tố môi trường tại một thời điểm để cô lập nguyên nhân.
7. Ghi kết luận cùng bằng chứng; nếu chưa đủ dữ liệu, giữ trạng thái chưa xác định hoặc blocked theo quy ước.

Ví dụ phân biệt:

| Dấu hiệu | Hướng điều tra | Phân loại có thể phù hợp |
|---|---|---|
| Ứng dụng không khởi động vì thiếu API trong runtime mới | Kiểm tra compatibility và dependency | Defect ứng dụng nếu runtime nằm trong phạm vi hỗ trợ |
| Database kết nối được nhưng thiếu cột do migration chưa chạy | Kiểm tra schema revision và pipeline migration | Blocked do điều kiện môi trường chưa sẵn sàng |
| Query trả kết quả khác vì collation không đồng nhất | So sánh database config và kỳ vọng sản phẩm | Lỗi cấu hình hoặc defect tùy hợp đồng môi trường |
| Payment sandbox timeout trong khi ứng dụng không có phản hồi sai | Kiểm tra trạng thái nhà cung cấp và timeout | Blocked hoặc lỗi phụ thuộc bên ngoài |
| Mock trả dữ liệu không khớp contract hiện hành | Kiểm tra mock fixture và API contract | Lỗi test/configuration; cần cập nhật mock hoặc test |
| Ứng dụng trả tổng tiền sai với database và dependency đúng baseline | Tái hiện và kiểm tra assertion | Failed, có thể mở defect sản phẩm |

Nếu một runtime hoặc service version nằm trong phạm vi hỗ trợ nhưng ứng dụng không hoạt động với nó, không nên tự động gọi đó là lỗi môi trường. Đây có thể là defect tương thích của sản phẩm. Ngược lại, nếu môi trường không đúng phiên bản đã cam kết cho lần chạy, cần khôi phục baseline trước khi đánh giá chức năng.

## 10. Ví dụ một manifest và quy trình kiểm tra môi trường

Giả sử nhóm kiểm thử một API Java dùng PostgreSQL, Redis và payment sandbox. Trước khi chạy regression, nhóm xác định baseline:

| Thành phần | Baseline giả định | Bằng chứng xác minh |
|---|---|---|
| Ứng dụng | Build `build-1842`, artifact digest đã ghi | Deployment metadata và artifact registry |
| Runtime | JDK runtime đã pin | Runtime diagnostics hoặc thông tin image |
| Database | PostgreSQL phiên bản được dự án hỗ trợ | Server version và image digest |
| Schema | Migration revision `2026.12.04` | Migration history table |
| Cache | Redis phiên bản đã pin | Server info và health check |
| Payment | Sandbox API version `v2` | Endpoint/configuration metadata và contract check |
| Cấu hình | Profile `test`, timezone `UTC`, flag đã resolve | Manifest cấu hình đã làm sạch bí mật |

Sau khi khởi động môi trường, pipeline chạy readiness check: xác minh runtime, kết nối database, schema revision, cache ping và một thao tác sandbox an toàn. Nếu tất cả điều kiện đạt, test framework nhận cấu hình đã xác minh và bắt đầu chạy. Nếu schema revision không khớp, pipeline dừng nhóm test phụ thuộc database, lưu log và trạng thái môi trường chưa sẵn sàng. Khi migration được áp dụng và xác minh lại, nhóm tạo một execution mới hoặc attempt mới theo quy ước của hệ thống và tiếp tục test.

Ví dụ này cho thấy kết quả regression cần gắn với trạng thái môi trường thực tế. Một bản report không ghi runtime, schema và service version sẽ thiếu thông tin quan trọng để tái lập lỗi.

## 11. Sai sót thường gặp và cách phòng tránh

| Sai sót | Hệ quả | Cách phòng tránh |
|---|---|---|
| Dùng runtime alias động như `latest` | Phiên bản thay đổi giữa các lần chạy | Pin phiên bản hoặc digest và ghi giá trị đã resolve |
| Chỉ ghi database engine version | Bỏ sót khác biệt schema, extension hoặc collation | Ghi engine, schema revision và cấu hình liên quan |
| Chạy test trước khi migration hoàn tất | Test fail do điều kiện đầu vào chưa sẵn sàng | Kiểm tra migration history và schema readiness |
| Dùng service thật cho mọi test | Test chậm, phụ thuộc mạng và khó tái lập | Dùng mock/stub cho test phù hợp và giữ contract/integration test riêng |
| Dùng mock cho mọi kiểm thử tích hợp | Không phát hiện sai khác với dịch vụ thật | Có tập test gọi sandbox hoặc service thật trong môi trường kiểm soát |
| Dùng chung dữ liệu mutable giữa worker | Test ảnh hưởng lẫn nhau khi chạy song song | Cô lập database/schema/namespace và cleanup theo quyền sở hữu |
| Chỉ kiểm tra container đang chạy | Service có thể chưa readiness hoặc chưa phục vụ được yêu cầu | Dùng health/readiness check theo chức năng |
| Thay đổi môi trường thủ công mà không lưu dấu vết | Environment drift và kết quả không thể tái lập | Quản lý cấu hình qua source control và audit |
| Xóa dữ liệu ngay sau khi test fail | Mất bằng chứng phục vụ điều tra | Giữ snapshot/log cần thiết theo chính sách lưu trữ |
| Xem mọi lỗi khởi động là blocker môi trường | Bỏ sót defect tương thích của ứng dụng | So sánh baseline và xác định nguồn lỗi bằng bằng chứng |

## 12. Checklist quản lý runtime, database và dịch vụ phụ trợ

- [ ] Đã liệt kê runtime, build tool, database và dịch vụ phụ trợ mà test sử dụng.
- [ ] Đã pin runtime, dependency và image theo quy ước của dự án.
- [ ] Đã phân biệt phiên bản build với phiên bản runtime thực tế.
- [ ] Đã ghi database engine version, schema revision và migration history.
- [ ] Đã kiểm tra extension, collation, timezone, role và quyền cần thiết.
- [ ] Đã version hóa seed, fixture hoặc snapshot dữ liệu kiểm thử.
- [ ] Đã ghi phiên bản, endpoint logic, API contract và cấu hình dịch vụ phụ trợ.
- [ ] Đã chọn rõ service thật, sandbox, mock, stub hoặc service virtualization theo mục tiêu test.
- [ ] Đã cô lập dữ liệu, queue, cache, bucket và tài nguyên giữa các lần chạy.
- [ ] Đã cấu hình health/readiness check có timeout và bằng chứng.
- [ ] Đã tạo manifest môi trường phản ánh trạng thái thực tế đã resolve.
- [ ] Đã phát hiện và xử lý environment drift trước khi dùng kết quả.
- [ ] Đã xác định quy trình nâng phiên bản và kiểm thử tương thích.
- [ ] Đã giữ log, snapshot và artifact cần thiết để tái lập lỗi.
- [ ] Đã bảo vệ secret và dữ liệu nhạy cảm trong cấu hình, log và artifact.

Khi runtime, database và dịch vụ phụ trợ được pin, xác minh và ghi nhận nhất quán, nhóm có thể tái tạo môi trường kiểm thử và phân biệt lỗi sản phẩm với lỗi điều kiện thực thi. Đây là nền tảng để kết quả test đáng tin cậy, defect có bằng chứng và các lần chạy trong CI/CD có thể so sánh, truy vết.
