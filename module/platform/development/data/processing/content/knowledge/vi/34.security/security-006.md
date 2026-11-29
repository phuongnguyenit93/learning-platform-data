# Quản lý bí mật của nguồn và nơi ghi ngoài mã chương trình

## 1. Vì sao pipeline xử lý dữ liệu cần quản lý bí mật riêng?

Một pipeline dữ liệu thường phải kết nối đến **nguồn (source)** để đọc dữ liệu và **đích ghi (sink)** để lưu hoặc phát kết quả. Ví dụ, một tác vụ batch đọc đơn hàng từ PostgreSQL, chuẩn hóa và lọc dữ liệu bằng Java Collections/Stream API, gom nhóm theo khách hàng rồi ghi bảng tổng hợp vào database khác. Một tác vụ streaming có thể đọc message từ broker và ghi xuống object storage, một topic khác hoặc API bên ngoài.

Các kết nối này có thể cần **bí mật (secret)**: mật khẩu database, API key, access token, client secret, khóa riêng TLS, thông tin xác thực đến broker hoặc dịch vụ đám mây. Nếu đặt bí mật trực tiếp vào source code, file cấu hình được commit, Docker image hoặc log, người có quyền đọc những nơi đó có thể dùng bí mật để truy cập dữ liệu ngoài ý muốn.

Bài học thuộc chương **Bảo mật** của module **DATA_PROCESSING**, nơi người học thiết kế các bước chuẩn hóa, lọc, biến đổi, join và tổng hợp cho batch, streaming và xử lý phân tán; đồng thời quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả. Nội dung tập trung vào **đưa bí mật của source và sink ra ngoài mã chương trình, giới hạn quyền sử dụng và vận hành an toàn trong suốt vòng đời pipeline**.

Sau bài này, người học cần có thể:

- Nhận diện thông tin xác thực nào phải được quản lý như bí mật trong pipeline.
- Phân biệt **giá trị secret**, **tham chiếu secret** và **cấu hình không nhạy cảm**.
- Tách danh tính/quyền đọc source và quyền ghi sink theo nguyên tắc quyền tối thiểu.
- Tiêm bí mật vào ứng dụng Java qua cấu hình runtime hoặc nhà cung cấp bí mật, không hard-code.
- Xây dựng quy trình kiểm thử, xoay vòng, thu hồi bí mật và xử lý lỗi xác thực mà không làm rò rỉ giá trị.

## 2. Nhận diện bí mật và các vị trí dễ lộ

| Thành phần pipeline | Ví dụ thông tin cần bảo vệ | Quyền nên cấp |
| --- | --- | --- |
| Source database | Mật khẩu tài khoản đọc, token IAM, khóa xác thực | `SELECT` trên bảng/view cần thiết |
| Source Kafka/message broker | SASL password, OAuth client secret, private key | Đọc topic và consumer group được giao |
| Source object storage | Access key/secret key, credential tạm thời | Chỉ đọc bucket/prefix đầu vào |
| Sink database | Mật khẩu tài khoản ghi, token | `INSERT`/`UPDATE` trên schema/bảng đích cần thiết |
| Sink Kafka/message broker | Producer credential hoặc token | Chỉ ghi topic đích |
| Sink REST API | API key, bearer token, client certificate | Chỉ gọi endpoint/phạm vi nghiệp vụ được phép |
| Hệ thống quản lý secret | Danh tính workload để lấy bí mật | Chỉ được đọc đúng secret của môi trường |

**Secret không nhất thiết chỉ là chuỗi mật khẩu.** Private key, refresh token, certificate kèm khóa riêng và chuỗi kết nối có embedded password đều phải được bảo vệ. Endpoint, tên database và tên topic thường là cấu hình không nhạy cảm; tuy nhiên địa chỉ nội bộ hoặc thông tin định tuyến có thể cần giới hạn truy cập theo chính sách tổ chức.

Không đặt bí mật ở những vị trí dễ sao chép hay bị lưu lâu dài:

- Hằng số Java, source code, unit test fixture, notebook hoặc file `.properties`/`.yaml` được commit.
- Tham số trong URL như `jdbc:...?...password=...`; URI chứa token có thể đi vào log, exception, monitoring.
- Lệnh shell có bí mật dưới dạng tham số CLI, vì có thể bị lưu trong history hoặc hiển thị trong thông tin tiến trình.
- Dockerfile `ENV`/`ARG` chứa credential thực, image layer hoặc cấu hình image.
- Log debug, stack trace tùy tiện, message lỗi trả về client, trace baggage, span attribute, metric label.
- File checkpoint/state snapshot, dead-letter queue (DLQ), file tạm hoặc bản dump bộ nhớ nếu ghi kèm credential.

**Nguyên tắc:** mã nguồn và artifact triển khai chỉ nên chứa **cách lấy bí mật** hoặc **tham chiếu đến bí mật**, không chứa **giá trị bí mật thật**.

## 3. Ba lớp cấu hình: ứng dụng, tham chiếu và bí mật thực

Một thiết kế dễ kiểm soát tách ba lớp:

1. **Cấu hình ứng dụng:** tên topic, URL không chứa mật khẩu, kích thước batch, cửa sổ thời gian, timeout, số lần retry.
2. **Tham chiếu secret:** định danh logic như `data-processing/prod/source-db-reader`; không phải mật khẩu. Chỉ thị nơi runtime tìm secret.
3. **Giá trị secret:** được cung cấp tại runtime qua hệ thống quản lý bí mật hoặc danh tính ngắn hạn; truy cập hạn chế và không ghi log.

Ví dụ cấu hình mang ý nghĩa mô tả, **không phải một chuẩn URL secret chung**:

~~~yaml
pipeline:
  name: daily-order-aggregation
  source:
    jdbcUrl: jdbc:postgresql://source.internal:5432/orders
    credentialsRef: data-processing/prod/orders-reader
  sink:
    jdbcUrl: jdbc:postgresql://sink.internal:5432/analytics
    credentialsRef: data-processing/prod/analytics-writer
  batchSize: 1000
~~~

Trên môi trường local, tham chiếu có thể được ánh xạ đến biến môi trường dành cho phát triển; trên production, một adapter có thể đọc từ secret manager dựa trên workload identity. File cấu hình trên không đủ để truy cập database vì không có secret thực. Cần kiểm soát quyền đọc cả cấu hình nếu tên nội bộ có tính nhạy cảm.

### Sơ đồ đường đi của bí mật

~~~mermaid
flowchart LR
    Deploy["Cấu hình: endpoint + secret reference"] --> App["Java data processing pipeline"]
    Identity["Danh tính workload"] --> Manager["Secret manager / identity service"]
    Manager -->|"Giá trị bí mật qua kênh được bảo vệ"| App
    App -->|"Chỉ đọc"| Source[("Source")]
    App -->|"Chỉ ghi"| Sink[("Sink")]
    App --> Telemetry["Metrics/log đã lọc dữ liệu nhạy cảm"]
~~~

Runtime phải xác thực được danh tính của workload với kho secret; bản thân việc biết `credentialsRef` không được đủ để tải bí mật. Cần mã hóa khi truyền (TLS), cơ chế cấp quyền, nhật ký truy cập secret và quy trình thu hồi.

## 4. Ví dụ Java: lấy credential ở runtime

Ví dụ này minh họa nguyên tắc **không hard-code** mật khẩu vào Java. Để dễ chạy ở máy phát triển, adapter `EnvironmentSecretProvider` nhận bí mật từ biến môi trường. Trong production, có thể thay adapter bằng client của secret manager hoặc cơ chế xác thực dựa trên danh tính workload mà không đổi logic xử lý.

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

interface SecretProvider {
    String required(String key);
}

final class EnvironmentSecretProvider implements SecretProvider {
    @Override
    public String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            // Chỉ nêu tên cấu hình bị thiếu; không in secret.
            throw new IllegalStateException("Missing required setting: " + key);
        }
        return value;
    }
}

final class PipelineConnections {
    private final SecretProvider secrets;

    PipelineConnections(SecretProvider secrets) {
        this.secrets = secrets;
    }

    Connection openSource() throws SQLException {
        String url = secrets.required("SOURCE_JDBC_URL");
        String user = secrets.required("SOURCE_DB_USER");
        String password = secrets.required("SOURCE_DB_PASSWORD");

        Connection connection = DriverManager.getConnection(url, user, password);
        connection.setReadOnly(true); // Gợi ý driver; quyền DB mới là bảo vệ chính.
        return connection;
    }

    Connection openSink() throws SQLException {
        String url = secrets.required("SINK_JDBC_URL");
        String user = secrets.required("SINK_DB_USER");
        String password = secrets.required("SINK_DB_PASSWORD");

        return DriverManager.getConnection(url, user, password);
    }
}
~~~

Ví dụ cách dùng kết nối với `try-with-resources`:

~~~java
SecretProvider provider = new EnvironmentSecretProvider();
PipelineConnections connections = new PipelineConnections(provider);

try (Connection source = connections.openSource();
     Connection sink = connections.openSink()) {
    // Đọc dữ liệu từ source, chuẩn hóa/lọc/tổng hợp,
    // rồi ghi vào sink qua câu lệnh có tham số (PreparedStatement).
    // Không ghi user/password vào log hoặc payload kết quả.
}
~~~

Một số lưu ý quan trọng:

- `SOURCE_DB_USER` và `SINK_DB_USER` phải thuộc **hai danh tính riêng**, với quyền đọc và ghi phù hợp. `setReadOnly(true)` là hint/đặc tính kết nối; nó **không thay thế** quyền `GRANT`/`REVOKE` ở database.
- `System.getenv` là cách tiêm cấu hình đơn giản, nhưng **biến môi trường vẫn chứa secret dạng rõ trong tiến trình** và có thể bị lộ qua công cụ quản trị, lỗi cấu hình hoặc process dump. Môi trường được quản lý nên ưu tiên workload identity, short-lived credentials hoặc secret manager nếu nền tảng hỗ trợ.
- Java `String` là immutable, không thể xóa nội dung trong bộ nhớ theo cách đáng tin cậy. Tránh giữ, sao chép hoặc truyền password qua nhiều thành phần không cần thiết. Khi cơ chế xác thực hỗ trợ token ngắn hạn hoặc kết nối không cần mật khẩu lâu dài, nên ưu tiên.
- `DriverManager` phù hợp làm ví dụ, nhưng ứng dụng thực thường dùng connection pool. Khi xoay vòng credential, cần có cách cập nhật hoặc tái tạo các kết nối trong pool.
- Không nhầm việc tách secret khỏi source code với việc **mã hóa dữ liệu** đang truyền hoặc lưu trữ; cả xác thực, phân quyền và TLS đều cần được thiết kế riêng.

### Tiêm nguồn secret để kiểm thử

Việc dùng interface `SecretProvider` giúp unit test truyền **giá trị giả** mà không cần truy cập credential thật:

~~~java
import java.util.Map;

final class FakeSecretProvider implements SecretProvider {
    private final Map<String, String> settings;

    FakeSecretProvider(Map<String, String> settings) {
        this.settings = settings;
    }

    @Override
    public String required(String key) {
        String value = settings.get(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing required setting: " + key);
        }
        return value;
    }
}

SecretProvider fake = new FakeSecretProvider(Map.of(
        "SOURCE_JDBC_URL", "jdbc:postgresql://localhost:5432/source_test",
        "SOURCE_DB_USER", "test_reader",
        "SOURCE_DB_PASSWORD", "dummy-source-value",
        "SINK_JDBC_URL", "jdbc:postgresql://localhost:5432/sink_test",
        "SINK_DB_USER", "test_writer",
        "SINK_DB_PASSWORD", "dummy-sink-value"
));
~~~

Các giá trị `dummy-...` chỉ là dữ liệu giả cho môi trường thử nghiệm. Không chạy `openSource()`/`openSink()` với fixture này nếu chưa có database test được cấu hình tương ứng. Khi test logic xử lý dữ liệu, có thể mock việc kết nối để không cần database; khi integration test, dùng tài khoản test có quyền hạn riêng.

## 5. Chiến lược quản lý bí mật theo môi trường

### 5.1. Local development

- Dùng credential chỉ dành cho database/broker **phát triển**, không sao chép tài khoản production.
- Có thể nạp secret từ file local nằm ngoài version control, biến môi trường hoặc công cụ quản lý secret của nhóm. Thêm file local vào quy tắc bỏ qua commit, nhưng nhớ rằng `.gitignore` không gỡ secret đã từng được commit.
- Cung cấp mẫu `.env.example` hoặc tài liệu **chỉ có tên biến và placeholder**, tuyệt đối không đưa giá trị thật vào mẫu.
- Không dùng tài khoản quản trị database để chạy ví dụ xử lý dữ liệu thường ngày.

### 5.2. CI/CD và kiểm thử tự động

- Lưu secret ở kho bí mật của CI/CD hoặc lấy credential tạm bằng cơ chế danh tính tích hợp; giới hạn scope theo environment/job.
- Chỉ cấp secret cho job cần dùng; tránh cấp cho build hoặc test không cần kết nối thật.
- Không in toàn bộ environment, file cấu hình, request header có authorization hoặc stack trace chứa connection string ra log job.
- Với pull request từ mã không tin cậy, không tự động cung cấp quyền truy cập credential production.
- Khi tạo artifact/container image, kiểm tra không đóng gói file secret hoặc output debug nhạy cảm.

### 5.3. Staging và production

- Ưu tiên **managed identity / workload identity** và credential có thời hạn ngắn khi source/sink hỗ trợ.
- Nếu buộc dùng mật khẩu hoặc API key dài hạn, lưu tại secret manager có mã hóa, kiểm soát quyền truy cập, audit và chính sách rotation.
- Ánh xạ riêng theo ứng dụng, môi trường, source và sink; không tái sử dụng một tài khoản cho mọi pipeline.
- Với container orchestration, secret được mount thành file hoặc inject qua môi trường đều đòi hỏi kiểm soát runtime. Việc mount file giúp thay đổi giá trị trên đĩa tùy nền tảng, nhưng **ứng dụng/pool phải chủ động nạp lại**; không thể mặc định rằng đang mở kết nối sẽ tự đổi credential.
- Cần bảo vệ cả quyền đọc secret trên cluster, quyền truy cập node, nhật ký và bản sao lưu.

| Lựa chọn | Ưu điểm | Giới hạn cần hiểu |
| --- | --- | --- |
| Biến môi trường runtime | Đơn giản, tiện cho local/ứng dụng nhỏ | Giá trị hiện diện trong môi trường tiến trình; khó tự cập nhật khi rotation |
| File secret được mount hạn chế quyền | Tách khỏi image; có thể thay thế file tại runtime | Phụ thuộc quyền file, cách mount và cơ chế reload |
| Secret manager qua SDK | Quản lý phiên bản, audit, policy và rotation tập trung | Cần bootstrap danh tính, TLS, cache, xử lý lỗi dịch vụ |
| Workload identity/token ngắn hạn | Giảm lưu credential dài hạn | Phụ thuộc cơ chế IAM của source/sink, refresh token và quyền cấu hình |
| Mật khẩu/khóa hard-code | Không phù hợp | Khó thu hồi, dễ rò rỉ và khó tách môi trường |

## 6. Phân quyền tối thiểu cho source và sink

Tách quyền không dừng ở việc có hai biến password. Mỗi tài khoản cần đúng quyền phục vụ chức năng:

| Danh tính | Quyền đủ dùng | Quyền không nên có |
| --- | --- | --- |
| `orders-reader` ở source database | `SELECT` trên bảng/view được phép đọc | `INSERT`, `UPDATE`, `DELETE`, thay schema, quyền admin |
| `metrics-writer` ở sink database | `INSERT`/`UPDATE` vào bảng tổng hợp cần ghi | Đọc bảng chứa PII ngoài phạm vi, xóa schema, admin |
| `events-consumer` ở broker | Consume topic đầu vào, dùng consumer group tương ứng | Publish topic bất kỳ, sửa cấu hình cluster |
| `results-producer` ở broker | Produce vào topic đích | Read topic nhạy cảm hoặc quản trị broker |
| `archive-writer` ở object storage | Ghi vào bucket/prefix kết quả | Đọc hoặc xóa toàn bộ bucket dữ liệu nguồn |

Trong pipeline **phân tán**, nhiều worker cùng chạy có thể dùng cùng danh tính workload theo thiết kế, nhưng quyền của danh tính đó vẫn phải được giới hạn chính xác. Với yêu cầu isolation giữa tenant hoặc nhóm dữ liệu, cân nhắc tách danh tính theo tenant, namespace hoặc tài nguyên, tránh một lỗi ở worker cho phép đọc hoặc ghi mọi dữ liệu.

Khi nguồn chứa dữ liệu nhạy cảm, giới hạn **dữ liệu được phép đọc** bằng view/row-level policy nếu phù hợp. Khi sink ghi dữ liệu đã tổng hợp, kiểm soát bảng đích và chính sách giữ lại dữ liệu để tránh biến quyền ghi thành con đường rò rỉ dữ liệu.

## 7. Xoay vòng, hết hạn và thu hồi bí mật

**Rotation** là thay secret cũ bằng secret mới theo lịch hoặc khi nghi ngờ lộ. Nếu thay mật khẩu mà pipeline vẫn giữ connection pool cũ, tác vụ có thể thất bại ngay trong giờ xử lý. Quy trình cần tính đến các kết nối đang tồn tại và khả năng replay:

1. **Chuẩn bị:** xác định source/sink dùng secret nào, ai sở hữu, thời hạn token, chu kỳ chạy batch và checkpoint/offset của streaming.
2. **Cấp phiên bản mới:** cập nhật ở hệ thống nguồn và kho secret. Khi hệ thống hỗ trợ song song hai credential, có thể tạo giai đoạn chuyển tiếp có kiểm soát.
3. **Triển khai làm mới:** client tải credential mới, làm mới pool/producer/consumer theo khả năng của thư viện và khôi phục kết nối đã mất.
4. **Kiểm chứng:** kết nối với quyền tối thiểu, xử lý một lô thử, kiểm tra độ chính xác tổng hợp và tác dụng phụ ở sink.
5. **Thu hồi:** vô hiệu hóa credential cũ khi ứng dụng đã chuyển hoàn toàn; xác nhận không còn workload cũ phụ thuộc nó.
6. **Quan sát:** theo dõi tỷ lệ lỗi xác thực, retry, hàng chờ, độ trễ, lag và số checkpoint/offset được commit.

Không tự động xoay bằng cách thay secret ở một nơi rồi giả định mọi JVM đang chạy đều đọc lại. Nhiều connection pool, HTTP client và broker client giữ credential trong object hoặc connection cho đến khi tái tạo. Token ngắn hạn cũng cần cơ chế refresh và xử lý clock skew phù hợp.

Khi nghi ngờ **secret bị rò rỉ**, ưu tiên thu hồi/đổi credential, rà soát audit truy cập và đánh giá dữ liệu có thể đã bị truy cập. Việc chỉ xóa chuỗi khỏi commit mới không làm credential đã phát tán trở nên an toàn. Nếu từng đưa vào git, cần phối hợp xử lý lịch sử theo quy trình của kho mã, nhưng **rotation/thu hồi** là bước bảo vệ trực tiếp trước.

## 8. Xử lý lỗi xác thực mà không làm lộ bí mật

Pipeline cần phân biệt lỗi **cấu hình thiếu**, **credential không hợp lệ/đã bị thu hồi**, **hết hạn token**, **không đủ quyền**, **mất kết nối tạm thời** và **đích quá tải**. Chúng có hành vi xử lý khác nhau.

| Tình huống | Phản ứng phù hợp | Điều cần tránh |
| --- | --- | --- |
| Thiếu tham chiếu hoặc secret bắt buộc | Fail fast; báo tên key cấu hình bị thiếu | In toàn bộ map môi trường hoặc password |
| Password/token bị từ chối | Đánh dấu lỗi xác thực, kiểm tra rotation/quyền; dừng hoặc retry có giới hạn khi có khả năng làm mới credential | Retry vô hạn với cùng mật khẩu sai |
| Token hết hạn | Refresh từ identity provider khi được hỗ trợ, retry có giới hạn | Ghi token cũ/mới ra log |
| Không đủ quyền ở source/sink | Báo lỗi phân quyền, chặn thao tác không được phép | Tự nâng quyền lên tài khoản admin |
| Secret manager tạm thời không sẵn sàng | Backoff có giới hạn; dùng cache ngắn hạn nếu chính sách cho phép và còn hiệu lực | Dùng credential lỗi thời vô hạn hoặc fallback sang bí mật hard-code |
| Lỗi mạng tạm thời | Retry có backoff, jitter và giới hạn tải | Tạo retry storm gây backpressure |

Các thông báo vận hành nên chứa **mã lỗi**, **tên kết nối logic** và **correlation ID** thay vì credential. Ví dụ:

~~~text
WARN pipeline=orders-daily component=source-db
     code=AUTH_REFRESH_FAILED attempt=2 correlationId=7b2f...
~~~

Không gửi log chứa `Authorization` header, JDBC connection string có password, payload chứng chỉ hoặc token. Chú ý: một số exception do thư viện bên thứ ba tạo ra có thể chứa endpoint, URL hoặc tham số nhạy cảm. Trước khi đưa lỗi vào log tập trung, cần cấu hình redaction, kiểm soát mức log và xem xét cách ghi exception.

### Liên hệ với tính đúng của batch và streaming

- Nếu **source** không xác thực được, không nên ghi một kết quả tổng hợp trống vào sink rồi coi là thành công: đây là kết quả sai do thiếu dữ liệu.
- Nếu **sink** từ chối quyền ghi, cần giữ cơ chế checkpoint/offset và retry phù hợp với hợp đồng xử lý để không âm thầm mất bản ghi.
- Nếu sink đã ghi thành công nhưng client không nhận ACK do timeout, retry có thể ghi trùng. Cần kiểm soát idempotency/upsert/transaction/outbox tùy kiến trúc; quản lý secret tốt không tự giải quyết vấn đề duplicate.
- Với window có trạng thái, việc restart sau rotation phải khôi phục state/checkpoint nhất quán; không đưa token, password vào state hay checkpoint.
- Trong pipeline phân tán, một pod/worker lỗi xác thực không nên liên tục retry đến mức gây quá tải source/sink; dùng backoff và giới hạn đồng thời.

## 9. Kiểm thử quản lý bí mật trong pipeline

Các trường hợp nên có trong bộ test phù hợp:

| Nhóm kiểm thử | Đầu vào/mô phỏng | Kết quả mong đợi |
| --- | --- | --- |
| Thiếu secret | `SOURCE_DB_PASSWORD` không tồn tại | Lỗi cấu hình rõ ràng, không có secret trong log |
| Secret rỗng | Provider trả chuỗi trắng | Từ chối trước khi mở kết nối |
| Tách danh tính | Fake provider cấp hai bộ credential khác nhau | Source dùng key SOURCE, sink dùng key SINK |
| Phân quyền nguồn | Tài khoản read-only thử chạy thao tác ghi | Database từ chối dù Java gọi `setReadOnly` hay không |
| Phân quyền sink | Tài khoản sink thử truy cập tài nguyên ngoài scope | Access denied |
| Secret manager tạm lỗi | Provider ném lỗi tạm thời | Retry giới hạn, metric có mã lỗi, không lộ credential |
| Rotation | Provider chuyển từ phiên bản A sang B | Kết nối mới dùng B sau reload, không dùng A mãi |
| Token hết hạn | Client nhận lỗi expired/unauthorized | Làm mới nếu hợp đồng cho phép, không loop vô hạn |
| Kiểm tra log | Thử lỗi DB hoặc API và ghi log | Không chứa password, token, header nhạy cảm |
| Xử lý lại sau lỗi sink | Ghi thành công nhưng ACK bị mất | Không tăng sai số lượng hoặc tác dụng phụ nghiệp vụ |

Một unit test rất nhỏ cho provider có thể dùng dữ liệu giả và kiểm tra trường hợp thiếu key:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

import java.util.Map;

class SecretProviderTest {
    @Test
    void returnsConfiguredValue() {
        SecretProvider provider =
                new FakeSecretProvider(Map.of("SOURCE_DB_USER", "test_reader"));

        assertEquals("test_reader", provider.required("SOURCE_DB_USER"));
    }

    @Test
    void missingSettingReportsOnlyItsName() {
        SecretProvider provider = new FakeSecretProvider(Map.of());

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> provider.required("SOURCE_DB_PASSWORD"));

        assertEquals(
                "Missing required setting: SOURCE_DB_PASSWORD",
                error.getMessage());
    }
}
~~~

`FakeSecretProvider` là lớp giả đã trình bày ở mục 4, dùng cùng một package trong project thử nghiệm. Test này xác nhận cách đọc cấu hình giả và thông báo lỗi; nó **chưa chứng minh** credential thực sự an toàn trên hạ tầng. Cần kết hợp kiểm thử tích hợp quyền database/broker, kiểm tra log, cấu hình CI và kịch bản xoay vòng.

## 10. Checklist triển khai và sai lầm thường gặp

Trước khi đưa một pipeline Java vào môi trường có dữ liệu thật, đối chiếu:

1. **Phát hiện secret:** kiểm tra mã nguồn, cấu hình, file test, log và image không có credential thật; có thể dùng công cụ secret scanning trong CI.
2. **Cấp quyền:** source và sink dùng danh tính phù hợp với nhiệm vụ, phân tách môi trường và tài nguyên; không dùng tài khoản quản trị cho job thường.
3. **Tiêm tại runtime:** adapter lấy từ workload identity/secret manager hoặc cơ chế runtime đã kiểm soát; giá trị không nằm trong mã đã build.
4. **Truyền và lưu trữ:** dùng TLS khi kết nối, kiểm soát quyền đọc file/socket/secret store, hạn chế cache và vùng nhớ chứa secret.
5. **Vận hành:** có quy trình rotation/revocation, cơ chế reload connection pool/client, audit truy cập và cảnh báo hết hạn.
6. **Xử lý lỗi:** không ghi secret ra log/metric/tracing, không retry mãi khi credential sai, không bỏ qua lỗi thiếu dữ liệu.
7. **Tính đúng pipeline:** đo và kiểm thử chạy lại, checkpoint, commit sink, khả năng phục hồi sau rotation và tránh tác dụng phụ trùng.
8. **Tài liệu:** ghi tên biến/tham chiếu, quyền cần có và cách cấu hình môi trường thử nghiệm; không ghi giá trị bí mật trong tài liệu.

Các lỗi dễ mắc cần tránh:

- Chuyển password từ file Java sang một `application.yml` vẫn được commit, rồi tưởng đã bảo vệ.
- Dùng một credential có mọi quyền cho cả source, sink và tác vụ quản trị.
- Đưa password vào JDBC URL để “tiện debug” hoặc log nguyên cấu hình khi startup.
- Để token tồn tại vô hạn trong biến static, pool kết nối và bản checkpoint, khiến rotation không có tác dụng.
- Chạy integration test bằng dữ liệu production và credential production chỉ để tiết kiệm thời gian tạo fixture.
- Chỉ kiểm tra kết nối hoạt động mà bỏ qua quyền tối thiểu, lỗi thu hồi và khả năng phục hồi.

## 11. Bài tập vận dụng

**Bài tập 1 — cấu hình source và sink.** Với pipeline đọc bảng đơn hàng, lọc và tổng hợp bằng Java Stream rồi ghi bảng báo cáo, liệt kê các biến/tham chiếu cấu hình cần có. Phân chia thành cấu hình thông thường và secret; mô tả hai danh tính database với quyền tối thiểu.

**Bài tập 2 — refactor mã không an toàn.** Từ đoạn code chứa `DriverManager.getConnection("jdbc:...","admin","password123")`, thay bằng `SecretProvider` và hai kết nối source/sink riêng biệt. Bảo đảm mọi giá trị mật khẩu thật chỉ được cấp ở runtime.

**Bài tập 3 — xử lý lỗi rotation.** Thiết kế kịch bản một consumer streaming bị thu hồi token khi đang xử lý cửa sổ thời gian. Trình bày cách tải token mới, khởi tạo lại client, giữ checkpoint nhất quán, retry có giới hạn và không làm tăng số bản ghi/tác dụng phụ ở sink.

**Bài tập 4 — kiểm thử.** Dùng `FakeSecretProvider` viết test trường hợp thiếu secret, secret rỗng, tách source/sink và thông báo lỗi không lộ giá trị. Nếu có database test, xác nhận quyền read-only/read-write bị giới hạn đúng như thiết kế.

**Tiêu chí đạt:** Người học có thể chạy pipeline với credential được cấp từ bên ngoài mã chương trình; trình bày rõ cách quản lý từng secret của source/sink, nguyên tắc quyền tối thiểu, kế hoạch rotation/thu hồi và các kiểm thử bảo đảm không lộ bí mật cũng như không làm hỏng kết quả xử lý khi gặp lỗi xác thực.
