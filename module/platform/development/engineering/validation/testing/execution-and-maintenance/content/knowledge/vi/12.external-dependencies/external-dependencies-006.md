# Đồng bộ phiên bản image, dữ liệu khởi tạo và cấu hình kết nối

Một bộ kiểm thử tích hợp chỉ có thể tái lập khi các dependency bên ngoài được khởi chạy với phiên bản, dữ liệu và cấu hình tương thích. Database image có thể đã được nâng cấp nhưng seed script vẫn theo schema cũ; service giả lập có thể dùng đúng image nhưng endpoint hoặc chứng thư kết nối lại trỏ tới môi trường khác. Những sai lệch này khiến test thất bại không ổn định và khó xác định nguyên nhân.

Đồng bộ dependency nghĩa là quản lý các thành phần liên quan như một cấu hình môi trường có phiên bản: image và digest, schema/migration, seed dataset, endpoint, protocol, credential reference, TLS và các tham số kết nối. Mỗi lần chạy cần biết chính xác đã sử dụng tổ hợp nào, kiểm tra tổ hợp đó sẵn sàng trước khi test bắt đầu và lưu đủ metadata để tái tạo.

Bài viết tập trung vào cách đồng bộ ba nhóm chính: **phiên bản image**, **dữ liệu khởi tạo** và **cấu hình kết nối**. Các nguyên tắc áp dụng cho database, message broker, cache, object storage, API sandbox, service giả lập và những dependency được cung cấp bằng container hoặc dịch vụ dùng chung.

## 1. Vì sao phải đồng bộ dependency?

Một test có thể thất bại dù mã ứng dụng không thay đổi, chỉ vì dependency hoặc môi trường đã thay đổi. Một số tình huống thường gặp:

- Image database được đổi từ một phiên bản sang phiên bản khác, làm thay đổi extension, collation hoặc hành vi mặc định.
- Schema đã chạy migration mới nhưng seed script vẫn chèn dữ liệu theo cấu trúc cũ.
- Service test được nâng cấp nhưng contract response khác với client đang dùng.
- Ứng dụng kết nối tới endpoint staging thay vì container cục bộ do biến môi trường có độ ưu tiên cao hơn.
- Chứng thư TLS hoặc CA bundle đã hết hạn.
- Message broker được cấu hình với topic hoặc retention khác với test mong đợi.
- Image tag dùng dạng latest bị thay đổi giữa hai lần chạy.
- Seed data bị sửa tại chỗ nên cùng một fixture ID tạo ra trạng thái khác nhau.

Những khác biệt này có thể tạo ra lỗi giả, che khuất defect thật hoặc làm kết quả local và CI không giống nhau.

### 1.1. Ba lớp phải khớp nhau

~~~text
Dependency image/version
          |
          v
Schema + migration + seed data
          |
          v
Effective connection configuration
          |
          v
Application / test runner
          |
          v
Readiness checks + integration tests
~~~

Image quyết định khả năng và hành vi của dependency. Schema và seed xác định dữ liệu mà dependency cung cấp. Cấu hình kết nối quyết định ứng dụng có thực sự truy cập đúng instance với đúng protocol, credential và chính sách bảo mật hay không.

Chỉ đồng bộ một lớp là chưa đủ. Ví dụ, image database có đúng phiên bản nhưng dữ liệu seed được tạo từ migration khác vẫn có thể làm test lỗi.

### 1.2. Đồng bộ không có nghĩa mọi dependency phải cùng phiên bản

Các thành phần cần tương thích theo contract, không nhất thiết có cùng số phiên bản. Ứng dụng phiên bản A có thể tương thích với database image B và mock service C. Điều quan trọng là tổ hợp đó được xác định, kiểm chứng và lưu lại.

## 2. Lập danh mục dependency và ma trận tương thích

Trước khi pin phiên bản, cần biết test suite đang phụ thuộc vào những thành phần nào, ai sở hữu chúng và phiên bản nào được hỗ trợ.

### 2.1. Lập dependency inventory

Một inventory tối thiểu có thể gồm:

| Thành phần | Thông tin cần ghi | Ví dụ |
|---|---|---|
| Database | Engine, image, digest, schema revision. | PostgreSQL image và migration revision. |
| Message broker | Product/version, protocol, topic/queue definitions. | Kafka hoặc RabbitMQ. |
| Cache | Image/version, eviction policy, persistence mode. | Redis với cấu hình test. |
| Object storage | Service/version, bucket policy, API compatibility. | S3-compatible test service. |
| External API | Contract version, sandbox endpoint, response fixture. | Payment sandbox API. |
| Identity provider | Version, issuer, audience, signing keys. | Test identity service. |
| Mock/stub service | Image digest, contract fixture revision. | Mock server với response set có version. |
| Network/TLS | Hostname, port, protocol, CA/certificate revision. | HTTPS endpoint và CA bundle. |

Ghi rõ dependency nào là container riêng của test, dependency nào là dịch vụ dùng chung và dependency nào được thay bằng stub. Điều này ảnh hưởng đến cách cấp quyền, cleanup và replay.

### 2.2. Xác định compatibility matrix

Ma trận tương thích mô tả tổ hợp phiên bản được phép dùng:

| Ứng dụng | Database image | Schema revision | Seed revision | Trạng thái |
|---|---|---|---|---|
| app 4.2 | db image 16.x digest A | schema v12 | seed v7 | Đã xác minh |
| app 4.3 | db image 16.x digest A | schema v13 | seed v8 | Đã xác minh |
| app 4.3 | db image 17.x digest B | schema v13 | seed v8 | Chờ kiểm tra |

Đây là ví dụ minh họa. Trạng thái cần dựa trên kết quả kiểm thử thực tế, không suy ra từ việc các phiên bản có vẻ gần nhau.

Ma trận nên trả lời:

- Phiên bản ứng dụng nào đã được kiểm tra với dependency nào?
- Migration nào được hỗ trợ?
- Seed data nào tương thích với schema đó?
- Có yêu cầu feature flag hoặc cấu hình đặc biệt không?
- Phiên bản nào đang được dùng trong CI?
- Ai chịu trách nhiệm cập nhật ma trận khi dependency thay đổi?

### 2.3. Chỉ rõ phiên bản được hỗ trợ và phiên bản đang chạy

Một dependency có thể hỗ trợ nhiều phiên bản nhưng pipeline chỉ chạy một phiên bản mặc định. Ghi riêng hai khái niệm này để không nhầm kết quả của một cấu hình CI với phạm vi tương thích đã cam kết.

Nếu cần kiểm tra nhiều phiên bản, định nghĩa rõ ma trận test và chọn các tổ hợp đại diện theo rủi ro. Không nhân toàn bộ số phiên bản của mọi dependency với nhau nếu không có lý do, vì số tổ hợp có thể tăng rất nhanh.

## 3. Pin phiên bản container image

Container image thường được tham chiếu bằng repository, tag và digest. Cần hiểu ý nghĩa từng phần trước khi đưa vào cấu hình kiểm thử.

### 3.1. Tag và digest khác nhau

Tag là tên dễ đọc, ví dụ 16.4 hoặc stable. Tag có thể được registry cập nhật để trỏ tới nội dung khác. Digest là định danh nội dung theo hash của manifest image; nó cho phép xác định chính xác artifact được tải.

Ví dụ cấu hình:

~~~yaml
services:
  database:
    image: postgres:16.4@sha256:REPLACE_WITH_VERIFIED_DIGEST
~~~

Digest trong ví dụ là placeholder, cần thay bằng digest đã xác minh từ registry tin cậy. Nếu chỉ ghi postgres:latest hoặc một tag có thể thay đổi, hai lần chạy có thể tải hai image khác nhau dù file cấu hình không đổi.

### 3.2. Chọn mức pin phù hợp

Có thể dùng các mức:

- **Tag cụ thể:** dễ đọc và dễ nâng cấp, nhưng tag vẫn có thể bị thay đổi theo chính sách registry.
- **Digest:** xác định nội dung image chính xác hơn và phù hợp với build tái lập.
- **Tag kèm digest:** giữ khả năng nhận diện bằng mắt và tính bất biến theo digest.
- **Version range:** hữu ích khi sản phẩm hỗ trợ nhiều phiên bản, nhưng không nên dùng làm nguồn lựa chọn ngẫu nhiên cho một test run cần tái lập.

Trong CI, ưu tiên digest đã được kiểm tra. Với local development, có thể cung cấp tag dễ đọc nhưng cần đảm bảo lock hoặc manifest của môi trường ghi lại digest thực tế.

### 3.3. Chú ý multi-architecture image

Một digest có thể trỏ tới manifest list/index chứa image cho nhiều kiến trúc. Cùng một tham chiếu có thể chọn image con khác nhau trên amd64 và arm64.

Nếu khác biệt kiến trúc có ảnh hưởng tới test, ghi thêm platform và image digest thực tế đã được resolve. Khi cần tái lập byte-for-byte, xác định cả platform và artifact tương ứng.

### 3.4. Không nâng cấp image âm thầm

Nâng cấp image cần có thay đổi được review:

1. Xác định lý do nâng cấp và release note liên quan.
2. Chọn tag và digest mới từ registry tin cậy.
3. Kiểm tra tương thích với ứng dụng và schema.
4. Chạy smoke test và integration test.
5. So sánh hành vi, hiệu năng và log.
6. Cập nhật manifest/lock file.
7. Ghi lại revision trước để có thể rollback.

Không cập nhật image tag dùng chung giữa lúc pipeline đang chạy. Mỗi run nên lấy cấu hình bất biến đã được chốt khi bắt đầu.

## 4. Đồng bộ image với schema và migration

Image database và schema ứng dụng có quan hệ chặt chẽ. Một image mới có thể hỗ trợ nhiều schema, nhưng migration và ứng dụng phải tuân theo thứ tự tương thích.

### 4.1. Phân biệt image version, engine version và schema version

- Image version xác định container artifact được triển khai.
- Engine version là phiên bản phần mềm database bên trong image.
- Schema version mô tả cấu trúc dữ liệu mà ứng dụng mong đợi.
- Migration revision xác định các thay đổi schema đã áp dụng.

Các giá trị này không thay thế nhau. Một image database không tự cho biết migration nào đã chạy.

### 4.2. Thứ tự khởi tạo đúng

Một trình tự phổ biến:

1. Khởi chạy database image đã pin.
2. Chờ health/readiness.
3. Tạo database, role và quyền cần thiết.
4. Áp dụng migration theo thứ tự.
5. Xác minh schema revision.
6. Nạp seed data tương thích.
7. Kiểm tra các record tham chiếu và ràng buộc.
8. Mới cho integration test kết nối.

Nếu seed chạy trước migration hoặc ứng dụng bắt đầu khi schema chưa sẵn sàng, test có thể lỗi do race trong quá trình khởi tạo.

### 4.3. Migration cần có version và lịch sử

Dùng công cụ migration có khả năng lưu revision đã áp dụng, chẳng hạn Flyway hoặc Liquibase, hoặc cơ chế tương đương của dự án. Không chỉ dựa vào việc một bảng đã tồn tại để kết luận schema đúng.

Lưu các thông tin:

- Migration tool và version.
- Migration revision cuối cùng.
- Checksum của migration scripts nếu công cụ hỗ trợ.
- Database image digest và engine version.
- Kết quả migration.
- Thời gian và môi trường áp dụng.

Nếu migration checksum thay đổi sau khi đã được áp dụng trong môi trường được quản lý, xử lý theo chính sách migration của dự án; không âm thầm sửa lịch sử.

### 4.4. Tương thích giữa các phiên bản ứng dụng

Trong quá trình rollout, có thể có thời điểm ứng dụng cũ và mới cùng truy cập schema. Integration test nên kiểm tra các tổ hợp được hỗ trợ, ví dụ:

- Ứng dụng cũ với schema mới trong giai đoạn tương thích ngược.
- Ứng dụng mới với schema đã migration.
- Migration mở rộng và migration loại bỏ ở các release khác nhau.

Dùng chiến lược expand-and-contract khi cần triển khai schema thay đổi không tương thích ngay lập tức. Test cần xác minh hành vi trong từng bước, không chỉ trạng thái cuối.

## 5. Quản lý seed data và dữ liệu khởi tạo

Seed data tạo trạng thái ban đầu để test có thể bắt đầu từ một môi trường đã biết. Seed cần được quản lý cùng schema và application contract.

### 5.1. Phân biệt seed, migration và fixture

| Thành phần | Mục đích |
|---|---|
| Migration | Thay đổi cấu trúc schema hoặc dữ liệu theo phiên bản. |
| Seed data | Nạp danh mục hoặc dữ liệu nền cần có trong môi trường. |
| Test fixture | Tạo dữ liệu cụ thể cho một test hoặc một nhóm test. |
| Snapshot | Lưu trạng thái dữ liệu tại một thời điểm để khôi phục. |
| Runtime-generated data | Bản ghi do test hoặc ứng dụng tạo trong lúc chạy. |

Không dùng seed data để lén thay đổi schema, và không dùng migration như một nơi chứa toàn bộ dữ liệu test của từng case. Tách vai trò giúp biết thay đổi nào thuộc schema, dữ liệu nền hay test scenario.

### 5.2. Version hóa seed dataset

Mỗi seed dataset nên có ID và revision. Ví dụ:

~~~yaml
seed_dataset:
  id: commerce-baseline
  revision: "v8"
  compatible_schema: "schema-v13"
  source_revision: "<git-commit>"
  content_sha256: "<verified-checksum>"
  applied_at: "<run-time>"
~~~

Các giá trị trong ngoặc nhọn là placeholder. Manifest thực tế cần ghi revision và checksum đã xác minh, không giữ placeholder.

Nếu seed nằm trong repository, liên kết nó với commit. Nếu seed được tải từ artifact store, ghi artifact ID và checksum. Không chỉ lưu tên file vì nội dung có thể bị sửa mà tên không đổi.

### 5.3. Seed phải xác định và có thể lặp lại

Seed script nên tạo ra trạng thái cuối xác định khi chạy với cùng phiên bản và cùng tham số. Cần cân nhắc:

- Khóa định danh ổn định.
- Giá trị ngày giờ cố định hoặc được truyền vào rõ ràng.
- Thứ tự tạo record và quan hệ foreign key.
- Unique constraint và dữ liệu trùng.
- Upsert/reset strategy.
- Transaction và xử lý lỗi giữa chừng.

Idempotent không nhất thiết có nghĩa luôn chạy câu lệnh insert giống nhau. Nó có nghĩa chạy lại theo hợp đồng không tạo trạng thái sai hoặc nhân bản ngoài dự kiến.

### 5.4. Chia seed nền và dữ liệu riêng của test

Seed nền thường gồm danh mục và giá trị dùng chung, ví dụ currency, country, tax category hoặc product catalog snapshot. Dữ liệu riêng như customer, cart và order nên được tạo theo namespace của test.

Không để một test thay đổi seed dùng chung trong khi test khác đang đọc. Nếu test cần kiểm tra việc cập nhật danh mục, hãy dùng dataset hoặc namespace riêng cho kịch bản đó.

### 5.5. Xác minh seed sau khi nạp

Sau seed, kiểm tra:

- Revision đúng với manifest.
- Record count nằm trong phạm vi mong đợi.
- Mã định danh quan trọng tồn tại.
- Unique constraint không bị vi phạm.
- Quan hệ tham chiếu hợp lệ.
- Trạng thái active/disabled đúng.
- Không có dữ liệu ngoài phạm vi seed bị xóa hoặc ghi đè.

Nếu preflight thất bại, dừng các test phụ thuộc vào dataset đó và báo setup error. Không gộp thành hàng loạt assertion failure của sản phẩm.

## 6. Đồng bộ dữ liệu khởi tạo với contract của service

Khi test nhiều service, mỗi service có thể sở hữu schema hoặc API contract riêng. Seed data cần tương thích với phiên bản contract mà ứng dụng đang sử dụng.

### 6.1. Theo dõi schema version của message và API

Với message broker hoặc event-driven system, ghi schema version cho từng event type. Với API, ghi contract version hoặc OpenAPI revision. Không chỉ lưu image tag của service phát event.

Ví dụ:

~~~yaml
contracts:
  - service: order-service
    api_revision: "v4"
    event_schema: "order-created-v3"

  - service: payment-service
    api_revision: "v2"
    event_schema: "payment-authorized-v2"
~~~

Ví dụ trên minh họa quan hệ contract, không phải một định dạng bắt buộc. Cần xác định phiên bản consumer và producer tương thích, đặc biệt khi event được lưu trong queue hoặc replay từ artifact cũ.

### 6.2. Kiểm tra backward/forward compatibility

Một thay đổi schema có thể:

- Thêm trường tùy chọn.
- Thêm trường bắt buộc.
- Đổi kiểu dữ liệu.
- Đổi enum.
- Xóa hoặc đổi tên trường.
- Thay đổi semantics mà không đổi cấu trúc.

Kiểm tra tương thích cấu trúc chưa đủ nếu semantics thay đổi. Dùng contract test và integration test để xác minh producer/consumer hiểu cùng ý nghĩa của payload.

### 6.3. Version hóa response fixture cho dịch vụ giả lập

Nếu dùng mock server hoặc recorded response, mỗi bộ response nên có contract revision và source revision. Khi API sandbox thay đổi, không sửa response fixture cũ tại chỗ nếu nó còn được dùng để replay lịch sử; tạo revision mới và cập nhật test cần thiết.

## 7. Quản lý cấu hình kết nối

Cấu hình kết nối quyết định ứng dụng kết nối tới đâu, bằng cách nào và với quyền gì. Cấu hình phải được lấy từ nguồn xác định và có thể truy vết.

### 7.1. Những trường cấu hình phổ biến

| Nhóm | Trường thường gặp |
|---|---|
| Địa chỉ | Hostname, service name, port, base URL. |
| Giao thức | HTTP/HTTPS, JDBC, AMQP, TLS mode. |
| Database | Database name, schema, role, connection options. |
| Authentication | Username, credential reference, token audience. |
| TLS | CA bundle, certificate reference, hostname verification. |
| Timeout | Connect timeout, read timeout, request deadline. |
| Pool | Min/max connections, idle timeout, max lifetime. |
| Retry | Số lần thử, backoff, retryable error classes. |
| Routing | Proxy, service discovery, namespace, region. |

Ghi cấu hình hiệu lực và nguồn cấp giá trị. Không chỉ ghi tên file cấu hình vì biến môi trường hoặc secret manager có thể ghi đè giá trị trong file.

### 7.2. Dùng cấu hình theo môi trường

Có thể tách cấu hình theo local, CI, staging hoặc môi trường kiểm thử khác nhau, nhưng contract và schema cấu hình nên nhất quán.

Ví dụ:

~~~yaml
dependencies:
  database:
    host: database
    port: 5432
    database: test_catalog
    ssl_mode: require
    connect_timeout_seconds: 5
    read_timeout_seconds: 15

  payment_api:
    base_url: https://payment-sandbox.example.test
    timeout_seconds: 10
    credential_ref: secret://ci/payment-sandbox-token
~~~

Đây là ví dụ minh họa. Hostname database có thể là service name trong mạng container; trên máy local, giá trị có thể khác. Credential reference là đường dẫn tới secret, không phải token thật.

### 7.3. Ghi lại nguồn và độ ưu tiên

Khi nhiều nguồn cấu hình cùng tồn tại, cần biết thứ tự ưu tiên, ví dụ:

1. Giá trị mặc định an toàn trong ứng dụng.
2. File cấu hình theo profile.
3. Biến môi trường của process.
4. Tham số được truyền rõ khi chạy.
5. Secret manager hoặc config provider cho các trường nhạy cảm.

Thứ tự cụ thể phụ thuộc framework và ứng dụng. Hãy ghi lại effective config sau khi resolve, cùng nguồn của từng giá trị nếu có thể. Không giả định thứ tự ưu tiên của Spring, Quarkus, Micronaut hoặc thư viện khác giống nhau.

### 7.4. Không hardcode credential

Không đưa password, API key, token hoặc private key vào repository, image layer, test report hoặc command line được lưu trong log. Dùng secret manager hoặc CI secret variable và chỉ ghi reference/version của secret.

Nếu cần tái lập, ghi secret version hoặc secret identifier theo chính sách, không ghi giá trị bí mật. Khi secret được rotate, cần biết run nào dùng version nào để giải thích khác biệt xác thực.

## 8. Hostname, port và service discovery

Một dependency có thể sẵn sàng nhưng ứng dụng vẫn kết nối sai do hostname hoặc port không phù hợp với network context.

### 8.1. Phân biệt địa chỉ host và địa chỉ container

Trong Docker Compose, service thường kết nối tới nhau bằng tên service và port nội bộ. Host machine kết nối tới container qua port được publish. Hai địa chỉ này không nhất thiết giống nhau.

Ví dụ:

~~~yaml
services:
  database:
    image: postgres:16.4@sha256:REPLACE_WITH_VERIFIED_DIGEST
    ports:
      - "15432:5432"

  app-test:
    environment:
      DB_HOST: database
      DB_PORT: "5432"
~~~

Trong mạng Compose, app-test dùng hostname database và port 5432. Một công cụ chạy trực tiếp trên host có thể dùng localhost và port 15432. Không dùng localhost trong container để kết nối tới container khác trừ khi topology thực sự yêu cầu.

### 8.2. Service discovery và DNS

Với môi trường có service discovery, ghi rõ namespace, service name và DNS context. DNS record có thể thay đổi khi container hoặc service được tạo lại. Không lưu IP tạm thời làm cấu hình cố định nếu hệ thống có tên dịch vụ ổn định.

### 8.3. Port collision

Khi nhiều pipeline cùng chạy trên một runner, port host cố định có thể bị chiếm. Ưu tiên port được cấp động hoặc network riêng. Ghi port được resolve trong manifest để người điều tra biết test đã kết nối tới endpoint nào.

## 9. TLS, chứng thư và xác thực kết nối

Kết nối an toàn phụ thuộc vào trust chain và identity, không chỉ vào việc port có mở hay không.

Cần kiểm soát:

- TLS mode và protocol được hỗ trợ.
- CA bundle revision.
- Certificate fingerprint hoặc secret reference.
- Hostname verification.
- Client certificate nếu mutual TLS được dùng.
- Token issuer, audience và expiry.
- Đồng hồ hệ thống để kiểm tra thời hạn chứng thư/token.

Không tắt xác minh chứng thư để làm integration test chạy qua. Nếu dùng CA test riêng, phân phối CA rõ ràng và giới hạn trong môi trường test.

### 9.1. Rotation và thời hạn

Certificate hoặc token có thể được rotate giữa các lần chạy. Ghi revision/identifier và thời điểm hiệu lực để điều tra lỗi. Không ghi nội dung private key hoặc token vào manifest.

### 9.2. Phân biệt lỗi mạng với lỗi xác thực

- DNS lookup failure thường chỉ ra hostname hoặc network context.
- Connection refused thường chỉ ra port/service chưa lắng nghe hoặc route sai.
- Timeout có thể do network, readiness, saturation hoặc server xử lý chậm.
- TLS handshake failure có thể do CA, hostname, protocol hoặc certificate.
- HTTP 401/403 thường liên quan authentication/authorization.
- HTTP 404 có thể do base path hoặc API version.
- HTTP 5xx thường cần xem service health và dependency phía sau.

Log nên giữ error class và correlation ID, đồng thời redaction thông tin xác thực.

## 10. Readiness và thứ tự khởi động dependency

Container ở trạng thái running không đồng nghĩa ứng dụng có thể sử dụng nó. Database có thể đang replay WAL hoặc chạy migration; broker có thể chưa tạo topic; API sandbox có thể chưa hoàn tất initialization.

### 10.1. Phân biệt liveness và readiness

- **Liveness** cho biết process còn sống và có khả năng tiếp tục chạy.
- **Readiness** cho biết dependency đã sẵn sàng nhận loại request mà test cần.

Một health endpoint chỉ trả HTTP 200 có thể chưa đủ nếu test cần schema revision cụ thể hoặc topic đã được tạo.

### 10.2. Readiness theo điều kiện nghiệp vụ

Ví dụ database readiness có thể yêu cầu:

- Kết nối được bằng credential test.
- Database và schema tồn tại.
- Migration revision đúng.
- Seed dataset đã được nạp.
- User/role có quyền cần thiết.

Với message broker, readiness có thể cần topic/queue, permission và consumer group. Với API giả lập, readiness có thể cần response fixture đã được load.

### 10.3. Thứ tự dependency graph

Nếu service A cần database B và service C, pipeline nên khởi động B và C, đợi readiness, rồi mới khởi động A. Không dựa vào thời gian sleep cố định nếu có thể kiểm tra readiness trực tiếp.

Dùng timeout và retry có giới hạn. Khi readiness thất bại, lưu trạng thái health, log startup và dependency graph để xác định bước bị chặn.

## 11. Tạo manifest cho môi trường có thể tái lập

Một manifest ghi lại tổ hợp dependency, dữ liệu và cấu hình đã dùng trong một test run. Nó giúp so sánh local/CI, tái hiện lỗi và xác định drift.

Ví dụ:

~~~yaml
environment_manifest:
  schema_version: "1.0"
  run:
    run_id: "ci-8421"
    commit: "<application-commit>"
    platform: "linux/amd64"

  images:
    database:
      reference: "postgres:16.4"
      digest: "sha256:<verified-digest>"
    mock_payment:
      reference: "registry.example.test/payment-mock:4.2"
      digest: "sha256:<verified-digest>"

  database:
    engine_version: "16.4"
    schema_revision: "schema-v13"
    migration_revision: "<migration-revision>"
    seed:
      dataset_id: "commerce-baseline"
      revision: "v8"
      checksum: "<seed-checksum>"

  services:
    payment_api:
      contract_revision: "payment-api-v2"
      endpoint: "https://payment-sandbox.example.test"
      credential_ref: "secret://ci/payment-sandbox-token"
      tls_ca_revision: "test-ca-v3"

  configuration:
    profile: "ci-integration"
    config_revision: "<config-commit>"
    effective_config_checksum: "<redacted-config-checksum>"

  readiness:
    database: "ready"
    payment_api: "ready"
    checked_at: "<timestamp>"
~~~

Các giá trị trong dấu ngoặc nhọn là placeholder. Manifest thật cần chứa giá trị đã resolve và đã xác minh. Không đưa secret vào manifest; chỉ ghi secret reference hoặc version theo chính sách.

### 11.1. Những gì cần checksum

Checksum hữu ích cho file cấu hình, seed archive, fixture bundle và artifact image manifest. Không hash các secret có entropy thấp rồi công bố hash; điều đó có thể hỗ trợ dò giá trị. Với cấu hình chứa secret, tạo bản redacted trước khi checksum hoặc dùng fingerprint được bảo vệ theo chính sách.

### 11.2. Lưu manifest cùng test report

Liên kết manifest với:

- Commit SHA.
- Pipeline/build ID.
- Test suite revision.
- Test run và attempt ID.
- Surefire/Failsafe hoặc Gradle report.
- Dependency logs và traces.
- Seed/setup result.
- Cleanup result.

Nhờ đó, khi test thất bại, nhóm có thể so sánh hai run và xác định image, seed hoặc effective config nào đã thay đổi.

## 12. Kiểm tra drift giữa local, CI và môi trường dùng chung

Configuration drift xảy ra khi các môi trường được cho là tương đương nhưng thực tế khác nhau. Một file Compose giống nhau không bảo đảm image digest, secret version, DNS, schema hoặc dữ liệu đều giống.

### 12.1. Các nguồn drift phổ biến

- Tag image bị cập nhật.
- Local dùng cache image cũ còn CI pull image mới.
- Environment variable ghi đè config file.
- Seed data local được sửa thủ công.
- Migration chạy ở CI nhưng không chạy ở local.
- CA bundle hoặc certificate đã rotate.
- Port mapping và hostname khác nhau.
- Profile hoặc feature flag không giống nhau.
- Architecture khác nhau dẫn tới image con khác nhau.

### 12.2. Cách phát hiện

Trước khi test, so sánh manifest dự kiến với trạng thái thực tế:

- Image digest đã resolve.
- Engine và schema version.
- Seed dataset revision/checksum.
- Effective endpoint, protocol và port.
- Config revision và profile.
- Secret reference/version.
- TLS CA/certificate revision.
- Platform/architecture.

Nếu khác biệt nằm ngoài compatibility matrix, chặn test hoặc đánh dấu environment mismatch thay vì tiếp tục và tạo kết quả khó diễn giải.

### 12.3. Không sửa drift bằng thao tác thủ công không lưu dấu

Nếu cần sửa cấu hình hoặc seed, thực hiện qua source được quản lý và tạo revision mới. Thao tác chỉnh trực tiếp trong container hoặc database dùng chung sẽ khiến trạng thái không thể tái lập và khó biết lần chạy sau đã nhận thay đổi nào.

## 13. Quy trình nâng cấp dependency có kiểm soát

Mỗi lần nâng cấp image, schema, seed hoặc config nên được thực hiện như một thay đổi có thể review.

1. **Xác định thay đổi:** dependency nào cần nâng cấp và lý do.
2. **Kiểm tra compatibility:** đối chiếu ứng dụng, schema, contract và seed.
3. **Cập nhật pin:** thay tag/digest hoặc version trong manifest.
4. **Cập nhật migration/seed:** chỉ thay khi schema hoặc dữ liệu nền cần đổi.
5. **Cập nhật cấu hình:** endpoint, TLS, timeout hoặc protocol nếu cần.
6. **Chạy preflight:** kiểm tra image pull, readiness, migration, seed và kết nối.
7. **Chạy test:** smoke test, contract test và integration test liên quan.
8. **So sánh:** xem logs, metrics, response, latency và cleanup.
9. **Phê duyệt và phát hành:** ghi revision mới và cập nhật compatibility matrix.
10. **Giữ rollback path:** giữ cấu hình và artifact cũ trong thời hạn phù hợp.

Không nâng cấp nhiều dependency lớn cùng lúc nếu không có cách xác định nguyên nhân khi test thất bại. Thay đổi theo từng nhóm giúp giảm phạm vi điều tra.

### 13.1. Xử lý schema thay đổi không tương thích

Nếu image hoặc service mới yêu cầu schema mới, kiểm tra khả năng tương thích ngược. Có thể cần hai giai đoạn migration:

- Expand: thêm cấu trúc mới trong khi vẫn hỗ trợ ứng dụng cũ.
- Migrate: chuyển dữ liệu và cập nhật ứng dụng.
- Contract: loại bỏ cấu trúc cũ sau khi không còn consumer sử dụng.

Test mỗi giai đoạn trong tổ hợp phiên bản tương ứng. Không chạy migration phá hủy trước khi xác minh dữ liệu và khả năng rollback.

## 14. Bảo mật và quản lý secret trong môi trường test

Môi trường test vẫn cần bảo vệ credential và dữ liệu. Sandbox không đồng nghĩa với việc mọi thông tin có thể công khai.

### 14.1. Tách secret khỏi cấu hình thông thường

Cấu hình thường có thể lưu trong repository nếu không nhạy cảm. Secret nên được inject khi chạy qua secret manager hoặc cơ chế CI được bảo vệ.

Không:

- Đưa token vào Dockerfile hoặc image layer.
- Commit file .env chứa credential thật.
- Ghi password vào command line hoặc log.
- Đưa private key vào test artifact.
- Sao chép credential production vào môi trường test.

### 14.2. Least privilege

Tạo user/role riêng cho test với quyền tối thiểu. Integration test không nên dùng tài khoản admin nếu chỉ cần đọc/ghi một schema. Với service ngoài, dùng sandbox credential có phạm vi và hạn mức phù hợp.

### 14.3. Redaction và retention

Log connection string có thể chứa username hoặc password. Trước khi lưu artifact, redaction các trường nhạy cảm. Đặt retention cho log, seed snapshot, config manifest và response capture. Ghi owner và thời hạn giữ dữ liệu.

## 15. Phân tích lỗi do dependency không đồng bộ

Khi integration test thất bại, điều tra theo lớp để tìm ra nguồn sai lệch.

| Triệu chứng | Khả năng cần kiểm tra | Bằng chứng nên thu |
|---|---|---|
| Container không khởi động | Image reference, registry auth, architecture, resource limit. | Pull log, digest, platform, container log. |
| Database connection refused | Host/port, network, readiness, listener. | Resolved endpoint, health check, network log. |
| Authentication failed | Credential reference/version, role, token audience. | Auth error class, secret version reference, principal. |
| Migration failed | Engine/schema compatibility, migration order/checksum. | Migration report, engine version, schema revision. |
| Seed insert error | Seed revision, duplicate key, foreign key, schema mismatch. | Seed log, dataset checksum, record validation. |
| API 404/contract error | Base path, API revision, mock fixture. | Effective URL đã redacted, contract revision, response. |
| TLS handshake failed | CA bundle, hostname, certificate validity, protocol. | TLS error, CA revision, certificate metadata. |
| Test flaky sau nâng cấp | Timing, readiness, behavior change, shared state. | Run manifest, attempt history, trace, latency. |
| Local Pass, CI Fail | Drift về image, architecture, config, secret hoặc data. | So sánh hai environment manifest. |

Không tăng timeout ngay khi thấy lỗi connection hoặc readiness. Trước tiên xác định dependency đã được khởi động đúng, cấu hình hiệu lực đúng và điều kiện sẵn sàng đã đạt hay chưa.

### 15.1. Phân biệt environment failure và product defect

Nếu preflight không xác nhận được image, schema, seed hoặc endpoint, test chưa có điều kiện hợp lệ để kết luận hành vi sản phẩm. Ghi trạng thái environment/setup failure và chặn test phụ thuộc.

Nếu dependency đã đúng phiên bản, readiness đạt, dữ liệu hợp lệ và request vẫn cho kết quả sai theo contract, lúc đó mới có đủ cơ sở điều tra product defect.

## 16. Checklist vận hành đồng bộ dependency

### Trước khi chạy

- [ ] Inventory liệt kê đủ dependency của test suite.
- [ ] Image tag và digest được pin, platform được xác định khi cần.
- [ ] Compatibility matrix xác định tổ hợp ứng dụng, engine, schema và contract.
- [ ] Migration revision đã được xác minh.
- [ ] Seed dataset có ID, revision và checksum.
- [ ] Cấu hình kết nối có schema và nguồn cấp giá trị rõ.
- [ ] Secret chỉ được tham chiếu từ secret manager hoặc CI secret store.
- [ ] Hostname, port, protocol và TLS được xác định theo network context.

### Khi khởi tạo

- [ ] Dependency image được pull đúng digest.
- [ ] Container/service đạt readiness.
- [ ] Migration chạy đúng thứ tự.
- [ ] Schema revision khớp manifest.
- [ ] Seed data được nạp và xác minh.
- [ ] Endpoint và effective config được resolve.
- [ ] Kết nối được kiểm tra bằng credential test phù hợp.
- [ ] Namespace riêng được cấp cho dữ liệu mutable.

### Trong khi chạy

- [ ] Run ID và attempt ID được gắn vào resource.
- [ ] Image, seed và config revision được ghi.
- [ ] Không thay đổi dependency hoặc seed dùng chung giữa run.
- [ ] Log/trace được thu thập với secret đã redaction.
- [ ] Test setup failure được phân biệt với product failure.

### Sau khi chạy

- [ ] Manifest được lưu cùng test report.
- [ ] Cleanup chỉ xóa resource thuộc run.
- [ ] Cleanup failure và resource tồn dư được ghi nhận.
- [ ] Artifact được giữ theo retention.
- [ ] Drift và thay đổi dependency được phản ánh trong compatibility matrix.
- [ ] Lần nâng cấp tiếp theo có rollback path và bằng chứng xác minh.

## Kết luận

Đồng bộ dependency cần quản lý image, schema/seed và cấu hình kết nối như một tổ hợp có phiên bản. Pin image bằng digest, gắn migration và seed với revision, xác định endpoint và effective config, quản lý secret qua reference, rồi kiểm tra readiness trước khi test bắt đầu.

Khi mỗi run lưu environment manifest cùng test report, nhóm có thể biết chính xác test đã chạy với image nào, schema và seed nào, endpoint nào và cấu hình nào. Quy trình nâng cấp có review, compatibility matrix và rollback path giúp giảm drift giữa local và CI, phân biệt lỗi môi trường với defect sản phẩm và duy trì kết quả kiểm thử có thể tái lập.
