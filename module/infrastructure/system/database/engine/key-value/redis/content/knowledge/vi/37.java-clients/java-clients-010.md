# Ghi nhận số liệu, tracing và đóng tài nguyên đúng cách

## 1. Quan sát đủ để hiểu lỗi và kết thúc đủ để giữ trách nhiệm

Một request Java mất 500 mili giây ở đường đọc cache nhưng Redis báo thời gian xử lý lệnh rất nhỏ. Một dịch vụ đã nhận tín hiệu dừng nhưng JVM vẫn còn luồng Netty. Một worker biến mất trong khi thông điệp đã được ACK trước khi ghi kết quả. Những tình huống này không thể giải thích chỉ bằng câu “Redis còn kết nối”.

Bài này kết nối ba vấn đề:

- **Metrics:** hệ thống đang làm bao nhiêu việc, mất bao lâu và lỗi theo xu hướng nào?
- **Tracing:** một yêu cầu cụ thể đã đi qua những thao tác Redis nào và thời gian nằm ở đâu?
- **Vòng đời tài nguyên:** ai sở hữu client, connection, pool, subscription và executor; khi dừng thì chúng được đóng theo thứ tự nào?

Quan sát tốt giúp phân biệt lỗi ở ứng dụng, client, mạng và Redis. Đóng tài nguyên đúng giúp kết quả quan sát phản ánh một lần dừng có kiểm soát, thay vì một tập command bị cắt ngang mà không biết trách nhiệm còn ở đâu.

## 2. Đo ở nhiều ranh giới thời gian

Một thao tác nghiệp vụ có Redis có thể bao gồm:

```text
nhận yêu cầu
  → chờ executor hoặc giới hạn in-flight
  → chờ mượn/tạo kết nối nếu có pool
  → encode/serialize
  → gửi lệnh, chờ Redis và nhận response
  → decode/deserialize
  → áp dụng kết quả, fallback hoặc retry
  → trả kết quả nghiệp vụ
```

Không phải thư viện nào cũng đo toàn bộ chuỗi này trong một timer command. Trước khi so sánh hai số liệu, cần biết chúng bắt đầu và kết thúc ở đâu.

| Ranh giới | Câu hỏi được trả lời |
| --- | --- |
| Thời gian nghiệp vụ dùng Redis | Người gọi phải chờ bao lâu để có kết quả usable? |
| Pool wait | Có thiếu kết nối hoặc giữ kết nối quá lâu không? |
| Command latency của driver | Một lệnh nhìn từ driver mất bao lâu theo semantics của recorder? |
| Encode/decode | CPU và allocation cho định dạng dữ liệu có đáng kể không? |
| Thời gian thực thi phía Redis | Server có đang bận với lệnh tốn tài nguyên không? |
| Retry/fallback | Độ trễ có đến từ nhiều lần gọi hoặc nguồn dự phòng không? |

Ví dụ minh họa cho một request:

```text
chờ pool               180 ms
đường command            8 ms
decode                    2 ms
fallback tới database   260 ms
phần xử lý còn lại       10 ms
```

Một command timer khoảng 8 ms không phủ nhận request đã mất khoảng 460 ms. Không cộng các timer một cách máy móc nếu các công việc chạy song song hoặc timer lồng nhau; dùng trace và định nghĩa ranh giới để giải thích.

Để đo khoảng thời gian trong JVM, dùng đồng hồ đơn điệu như `System.nanoTime()` hoặc timer của thư viện. Không dùng chênh lệch thời gian lịch vốn có thể bị điều chỉnh đồng hồ như một phép đo duration chính xác.

## 3. Bộ số liệu nền tảng cho Redis client

| Nhóm | Số đo nên cân nhắc | Điều cần diễn giải |
| --- | --- | --- |
| Lưu lượng | Lượt thao tác và lượt command mỗi giây | Một nghiệp vụ có thể có nhiều command/retry |
| Kết quả | Thành công, lỗi, timeout, từ chối, hủy | Cache miss không tự là lỗi hạ tầng |
| Độ trễ | p50, p95, p99, histogram theo thao tác | Không chỉ nhìn trung bình |
| Tài nguyên | Kết nối active/idle, pool wait, in-flight, queue | Nơi tạo hàng chờ trước Redis |
| Phục hồi | Reconnect, redirect, topology refresh | Phân biệt một sự kiện với lỗi kéo dài |
| Dữ liệu | Cache hit/miss, kích thước request/response | Hit rate phải đo ở đúng lớp cache |
| Vòng đời | Thời gian drain, close, số việc còn lại | Shutdown có hoàn tất trong ngân sách không? |

Tên metric của driver, framework và agent có thể khác nhau theo phiên bản. Các tên do bài này dùng với tiền tố `app.*` là ví dụ metric ứng dụng tự định nghĩa, không phải tên được mọi Redis client cung cấp sẵn.

Đếm riêng lỗi theo nhóm hữu hạn như `timeout`, `connection`, `permission`, `data`, `capacity` và `other`. Không dùng toàn bộ exception message làm nhãn vì message thường chứa chi tiết thay đổi theo từng request.

Một phép đọc không thấy khóa là cache miss nếu ứng dụng định nghĩa đó là cache. `GET` timeout là không có kết quả đọc đáng tin, không phải bằng chứng khóa không tồn tại. Nếu gộp hai trường hợp, dashboard có thể trông như hit rate giảm trong khi thực tế là Redis đang mất kết nối.

## 4. Cardinality quyết định chi phí quan sát

Mỗi tổ hợp tên metric và nhãn có thể tạo một chuỗi thời gian. Nếu dùng key thật hoặc `userId` làm nhãn, số chuỗi sẽ tăng theo dữ liệu người dùng.

| Nhãn có phạm vi thường kiểm soát được | Nhãn cần tránh trong metric thông thường |
| --- | --- |
| Loại command: GET, SET, HGET | Toàn bộ key Redis |
| Nhóm dữ liệu: profile, session | userId, orderId, sessionId |
| Kết quả: hit, miss, error | Trace ID hoặc request ID |
| Môi trường, service, vai trò client | Nội dung payload, URI có credentials |
| Endpoint theo chính sách có giới hạn | Local port thay đổi liên tục nếu không cần phân biệt |

Băm key thành một chuỗi khác không làm cardinality giảm: một triệu key vẫn có thể thành một triệu giá trị hash. Muốn phân nhóm, dùng loại key/namespace đã chuẩn hóa, chẳng hạn `profile`, thay vì định danh từng bản ghi.

Endpoint theo node có ích khi chẩn đoán Cluster, nhưng cần tính tới node được tạo/xóa, địa chỉ tạm và retention của meter. Không bật phân biệt từng connection chỉ vì có tùy chọn đó nếu không có nhu cầu và ngân sách dữ liệu tương ứng.

Trace/log có thể chứa định danh tương quan theo chính sách riêng; đó không phải lý do đưa chúng thành nhãn của mọi timer. Khi cần nối metric sang trace, dùng cơ chế liên kết như exemplar nếu hệ thống hỗ trợ, thay vì tạo time series theo trace ID.

## 5. Histogram và percentile phải được tổng hợp đúng

p99 của một instance không thể lấy trung bình cùng p99 của instance khác để thành p99 toàn dịch vụ. Percentile tính sẵn theo từng nhóm không có tính cộng gộp như tổng số lượt hoặc tổng thời gian.

Nếu backend hỗ trợ, dùng histogram với bucket phù hợp để tổng hợp theo service/command rồi tính percentile. Phân bố bucket cần tập trung quanh SLO và khoảng latency có ý nghĩa; bật quá nhiều bucket trên quá nhiều nhãn cũng tăng chi phí. Micrometer giải thích hai cách histogram và client-side percentile tại [Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html).

Đặt cảnh báo dựa trên khoảng thời gian có đủ mẫu. Một p99 từ vài request có thể dao động mạnh. Đồng thời xem tỷ lệ lỗi và in-flight: lúc server treo, chỉ đo các command đã hoàn tất có thể chưa phản ánh đầy đủ những command vẫn đang chờ.

## 6. Ví dụ Lettuce ghi command latency vào Micrometer

Lettuce có tích hợp Micrometer để ghi latency. Hai timer được tài liệu nêu là `lettuce.command.firstresponse` và `lettuce.command.completion`, với các chiều như command và remote endpoint. Chúng đo ở lớp driver, không phải toàn bộ nghiệp vụ cache. Xem [Lettuce Observability](https://redis.github.io/lettuce/advanced-usage/observability/).

Ví dụ Java 17 dưới đây dùng `SimpleMeterRegistry` để minh họa trong bộ nhớ. Nó chưa tự xuất số liệu tới Prometheus hoặc một collector bên ngoài. Cần dependency Lettuce và Micrometer tương thích với bộ phiên bản dự án.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.metrics.MicrometerCommandLatencyRecorder;
import io.lettuce.core.metrics.MicrometerOptions;
import io.lettuce.core.resource.ClientResources;
import io.lettuce.core.resource.DefaultClientResources;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import java.util.concurrent.TimeUnit;

public final class LettuceMetricsDemo {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("REDIS_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("REDIS_URI is required");
        }

        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        MicrometerOptions options = MicrometerOptions.builder()
            .localDistinction(false)
            .build();

        ClientResources resources = DefaultClientResources.builder()
            .commandLatencyRecorder(
                new MicrometerCommandLatencyRecorder(registry, options)
            )
            .build();

        RedisClient client = RedisClient.create(resources, RedisURI.create(uri));
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            connection.sync().set(
                "demo:observability:status", "ready", SetArgs.Builder.ex(30)
            );
            connection.sync().get("demo:observability:status");

            registry.getMeters().forEach(meter ->
                System.out.println(meter.getId().getName())
            );
        } finally {
            try {
                client.shutdown(0, 5, TimeUnit.SECONDS);
            } finally {
                try {
                    resources.shutdown(0, 5, TimeUnit.SECONDS)
                        .get(6, TimeUnit.SECONDS);
                } finally {
                    registry.close();
                }
            }
        }
    }
}
```

Điểm chính là cấp recorder qua `ClientResources` trước khi tạo kết nối, và đóng resources do chương trình tự cấp sau client. Các con số timeout là tham số demo, chưa phải ngân sách shutdown chuẩn cho mọi dịch vụ.

Trong ứng dụng thật, registry thường do framework quản lý. Khi đó không đóng registry trong một DAO hoặc một Redis adapter. Cũng không dùng đoạn demo mở/đóng client cho từng request; client và resources thường có vòng đời dài.

Nếu bật histogram hoặc tracing ở một cấu hình khác, kiểm tra các meter/span thực sự xuất hiện và quy tắc tổng hợp. Tránh cộng hai timer ở hai lớp khác nhau như thể chúng là hai nhóm request độc lập.

## 7. Đo thao tác nghiệp vụ ở ngoài driver

Một lớp adapter có thể ghi riêng timer cho việc đọc profile. Với Jedis hoặc một lời gọi đồng bộ tương đương:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import redis.clients.jedis.RedisClient;

import java.util.Map;

final class ProfileLookup {
    private final RedisClient client;
    private final Map<String, Timer> timers;

    ProfileLookup(RedisClient client, MeterRegistry registry) {
        this.client = client;
        this.timers = Map.of(
            "hit", timer(registry, "hit"),
            "miss", timer(registry, "miss"),
            "error", timer(registry, "error")
        );
    }

    String get(String key) {
        Timer.Sample sample = Timer.start();
        String outcome = "error";
        try {
            String value = client.get(key);
            outcome = value == null ? "miss" : "hit";
            return value;
        } finally {
            sample.stop(timers.get(outcome));
        }
    }

    private static Timer timer(MeterRegistry registry, String outcome) {
        return Timer.builder("app.redis.profile.lookup")
            .tag("outcome", outcome)
            .register(registry);
    }
}
```

Đây là ví dụ cho API Jedis có `RedisClient` mới từ 7.2 trở lên. Client được truyền vào, nên adapter **mượn quyền dùng**, không sở hữu quyền đóng client.

Timer bao phủ lời gọi `client.get()` ở adapter, có thể gồm chờ tài nguyên bên trong client theo cách client thực hiện. Nó chưa bao gồm deserialize hoặc database fallback nếu các phần đó nằm ngoài phương thức. Muốn đo thao tác đầy đủ, đặt ranh giới bao quanh đúng các phần cần tính.

Nhãn chỉ có ba giá trị cố định. Ví dụ để exception đi tiếp và giữ outcome `error`; không biến lỗi thành `null`. Trong sản phẩm có thể tách nhóm lỗi hữu hạn, đồng thời giữ trace/log để biết nguyên nhân cụ thể.

Metric thành công ở đây là có kết quả đọc, không chứng minh profile còn mới hoặc đúng mọi điều kiện nghiệp vụ. Nếu cần kiểm tra schema/revision, thêm bước đó và định nghĩa kết quả theo đúng ranh giới.

## 8. Với async, kết thúc timer khi công việc kết thúc

Đo như sau sẽ chỉ đo thời gian tạo future:

```java
long started = System.nanoTime();
var future = connection.async().get(key);
long elapsed = System.nanoTime() - started;
```

`elapsed` có thể rất nhỏ trong khi command còn chờ response. Với `CompletionStage`, gắn việc ghi số liệu vào completion:

```java
import java.util.concurrent.CompletionStage;
import java.util.concurrent.TimeUnit;

CompletionStage<String> getMeasured(String key) {
    long started = System.nanoTime();
    try {
        return connection.async().get(key).whenComplete((value, error) -> {
            String outcome = error != null ? "error"
                : value == null ? "miss" : "hit";
            timers.get(outcome).record(
                System.nanoTime() - started, TimeUnit.NANOSECONDS
            );
        });
    } catch (RuntimeException dispatchError) {
        timers.get("error").record(
            System.nanoTime() - started, TimeUnit.NANOSECONDS
        );
        throw dispatchError;
    }
}
```

`connection` và `timers` là các thành phần đã được cấp, với tập outcome hữu hạn như ví dụ trước. Nhánh catch ghi lỗi xảy ra trước khi tạo được stage; callback ghi kết quả của stage đã được tạo. Không ghi một lần nữa ở `finally` của phương thức này.

Với reactive, bắt đầu đo ở lúc subscription, không phải lúc tạo publisher; kết thúc theo complete/error/cancel của subscription. Một publisher được subscribe hai lần có thể thực hiện hai lượt command, nên thống kê phải phản ánh đúng semantics đó.

Cần tách thời gian nhìn từ caller và thời gian command của driver. Caller có thể hết deadline hoặc hủy chờ trong khi một command đã gửi vẫn còn có thể được Redis thực hiện. Cancellation không phải một lệnh rollback tại Redis và không đủ chứng minh một lệnh ghi chưa chạy.

Callback quan sát cần nhẹ. Không gửi log mạng đồng bộ, parse payload lớn hoặc chặn chờ một command Redis khác trong callback/event loop chỉ để ghi metric. Hệ thống quan sát cũng phải có hàng đợi và ngân sách riêng khi backend telemetry chậm.

## 9. Tracing nối thao tác Redis với request cụ thể

Một trace có thể thể hiện:

```text
HTTP GET /profiles/{id}
  └── loadProfile
      ├── Redis GET profile
      ├── DB SELECT nếu cache miss
      └── Redis SET cache nếu tái tạo
```

Metrics cho biết p99 tăng; trace giúp thấy request đại diện tăng ở pool wait, nhiều command liên tiếp, fallback hay serialization. Không cần gắn key thật vào tên span để đạt mục đích đó.

Có thể chọn một đường instrumentation phù hợp:

| Đường tích hợp | Khi phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| Native Lettuce tracing/Micrometer | Tự quản lý client resources | Observation registry, bridge và exporter |
| Framework auto-configuration | Spring Boot/Spring Data theo version hỗ trợ | Bean thực sự dùng cấu hình và tài nguyên của framework |
| OpenTelemetry Java agent | Muốn instrument thư viện được agent hỗ trợ | Ma trận version, cấu hình, context propagation và trùng instrumentation |
| Span nghiệp vụ thủ công | Cần ranh giới cache/fallback rõ | Span cha/con và thời điểm kết thúc đúng |

OpenTelemetry Java agent liệt kê hỗ trợ Jedis và Lettuce trong bảng thư viện được instrument. Điều đó không có nghĩa mọi API/phiên bản mới đều đã được kiểm chứng trong hệ thống của bạn; cần đối chiếu phiên bản agent/client và kiểm tra một trace thật. Xem [OpenTelemetry: supported libraries](https://opentelemetry.io/docs/zero-code/java/agent/supported-libraries/).

### 9.1. Ví dụ cấp Micrometer tracing cho Lettuce

```java
import io.lettuce.core.resource.ClientResources;
import io.lettuce.core.tracing.MicrometerTracing;
import io.micrometer.observation.ObservationRegistry;

// observationRegistry do nền tảng đã cấu hình handler/bridge/exporter cung cấp.
ClientResources resources = ClientResources.builder()
    .tracing(new MicrometerTracing(observationRegistry, "profile-cache"))
    .build();
```

Chỉ tạo một `ObservationRegistry` rỗng rồi gắn vào client chưa đủ làm span xuất hiện ở backend. Cần toàn bộ đường handler, tracing bridge, sampling và exporter theo hệ thống sử dụng. Spring Data Redis có ví dụ tích hợp trong [Observability](https://docs.spring.io/spring-data/redis/reference/observability.html).

Nếu Java agent, framework và cấu hình native cùng tạo span cho một command, trace có thể xuất hiện span trùng hoặc nhầm quan hệ. Chọn ranh giới chủ sở hữu instrumentation và giữ span nghiệp vụ riêng nếu nó thể hiện ý nghĩa khác.

### 9.2. Context phải đi qua biên luồng

Request context không tự có mặt trong mọi executor do ứng dụng tạo. Khi chuyển sang `CompletableFuture`, task scheduler hoặc pipeline reactive, kiểm tra parent trace và log correlation có được truyền đúng không.

Không lưu span hiện tại vào một field singleton để các request dùng chung. Không kết thúc span async ngay sau khi trả future. Việc callback chạy trên một luồng khác không thay đổi yêu cầu rằng span phải bao phủ đúng khoảng thời gian của thao tác cần quan sát.

## 10. Nội dung trace và log cũng là dữ liệu cần quản lý

Một command như `SET session:token ...` có thể chứa thông tin nhạy cảm trong key, argument hoặc value. Instrumentation có tùy chọn ghi command arguments cần được kiểm tra trước khi bật; một số integration có thể thu thập nhiều hơn mong đợi.

Nên dùng các thuộc tính có ý nghĩa và phạm vi rõ:

```text
command = GET
key_space = profile
outcome = hit
client_role = request-path
```

Tránh ghi toàn bộ URI, password, access token, payload hoặc key chứa dữ liệu cá nhân. Nếu thực sự cần dấu vết của một bản ghi, dùng cơ chế cho phép có kiểm soát theo chính sách dữ liệu và thời gian lưu giữ phù hợp.

Log kết nối nên có endpoint, loại sự kiện, thời gian và mã lỗi đã chuẩn hóa. Một đợt reconnect có thể tạo rất nhiều log; cần giới hạn mức chi tiết và dùng counter để giữ thông tin tổng thể khi không thể ghi mọi sự kiện.

Sampling trace giảm lượng dữ liệu thu thập nhưng không thay thế metric tổng. Khi cần giữ các request lỗi/chậm, chọn chính sách phù hợp với hệ tracing; không giả định mọi lỗi chắc chắn có trace nếu sampling đã loại chúng trước đó.

## 11. Ghép bằng chứng từ Redis và Java

Các lệnh đọc thường hữu ích khi chẩn đoán:

```redis
INFO clients
INFO memory
INFO stats
INFO commandstats
SLOWLOG GET 10
LATENCY LATEST
```

Cần quyền phù hợp và cấu hình subsystem tương ứng. Không gọi mọi lệnh chẩn đoán trên mỗi request hoặc xuất nguyên dữ liệu có thể nhạy cảm ra log công khai.

SLOWLOG tập trung vào thời gian thực thi lệnh ở server, không bao gồm toàn bộ I/O mạng/caller wait. Do đó request Java chậm nhưng SLOWLOG không có entry tương ứng là một tình huống có thể xảy ra. Xem [SLOWLOG GET](https://redis.io/docs/latest/commands/slowlog-get/).

Lettuce cũng có event bus cho các sự kiện kết nối và topology. Listener/subscription cần có vòng đời rõ, callback ngắn và được hủy khi không còn dùng; xem [Lettuce Events](https://redis.github.io/lettuce/advanced-usage/events/).

| Bằng chứng kết hợp | Giả thuyết cần kiểm tra |
| --- | --- |
| Pool wait tăng, command latency thấp | Thiếu pool hoặc giữ kết nối lâu |
| Command completion tăng với response lớn | Truyền/đọc/giải mã hoặc đường I/O bị ảnh hưởng |
| Nhiều timeout cùng reconnect/refresh | Sự cố mạng/topology hoặc node không truy cập được |
| Latency ứng dụng tăng, CPU/GC JVM tăng | Serialization, callback nặng hoặc heap áp lực |
| Latency server và slowlog tăng | Lệnh tốn tài nguyên, dữ liệu lớn hoặc server quá tải |
| Error thấp nhưng cache miss/fallback tăng | TTL, eviction, namespace hoặc thay đổi dữ liệu |

Bảng là hướng điều tra, không phải kết luận tự động. Ví dụ completion tăng không chỉ có một nguyên nhân; cần đối chiếu thời gian, workload, queue và trace đại diện.

## 12. Quyền sở hữu quyết định ai đóng tài nguyên

| Tài nguyên | Quyền sở hữu thường gặp | Cách kết thúc cần phân biệt |
| --- | --- | --- |
| Lettuce connection tự mở | Thành phần mở connection | Đóng connection sau khi hết công việc |
| Lettuce client tự tạo | Thành phần quản lý client | `shutdown()` khi dừng toàn bộ vai trò đó |
| `ClientResources` tự cấp từ bên ngoài | Thành phần cấp resources | Đóng sau khi mọi client dùng chung đã dừng |
| Jedis pooled client | Thành phần tạo client/pool | Đóng client khi toàn bộ người dùng đã dừng |
| Kết nối mượn từ pool | Tác vụ mượn | Trả về pool theo API, không đóng pool |
| Registry/exporter do framework cấp | Framework/nền tảng | Không đóng trong adapter dùng chung |
| Executor hoặc scheduler tự tạo | Thành phần tạo nó | Ngừng nhận task rồi kết thúc có giới hạn |
| Subscription/listener | Thành phần đăng ký | Hủy/loại bỏ khi hết phạm vi |

Lettuce phân biệt resources nội bộ thuộc client với resources được cấp để chia sẻ. Client không tự đóng toàn bộ `ClientResources` dùng chung do bên ngoài cấp; chủ sở hữu phải đóng khi không còn client nào dùng. Quy tắc có tại [Client Resources](https://redis.github.io/lettuce/advanced-usage/client-resources/).

Một phương thức DAO được inject client không nên đặt client trong try-with-resources cho mỗi lời gọi. Làm vậy có thể đóng tài nguyên mà các request khác vẫn đang dùng. Ngược lại, một kết nối mượn hoặc context pipeline có phạm vi ngắn vẫn cần được trả/đóng theo API ngay khi xong.

## 13. Shutdown theo thứ tự ngược quan hệ phụ thuộc

Một trình tự thường hợp lý cho dịch vụ có worker và Redis:

```text
ngừng tiếp nhận công việc mới
    ↓
ngừng fetch/scheduler/retry tạo thêm việc
    ↓
đợi công việc đang xử lý theo ngân sách drain
    ↓
hoàn tất ghi kết quả, ACK hoặc bàn giao trách nhiệm còn lại
    ↓
đóng connection, context, subscription phục vụ công việc
    ↓
đóng Redis client/pool
    ↓
đóng resources và executor dùng chung do mình sở hữu
    ↓
flush/đóng telemetry do mình sở hữu theo ngân sách còn lại
```

Thứ tự cụ thể phụ thuộc hệ thống. Chẳng hạn subscription nhận message cần ngừng nhận đầu vào sớm, còn listener quan sát kết nối có thể được giữ tới lúc client đóng để ghi được các sự kiện cuối. Nguyên tắc là không đóng một dependency khi công việc còn cần nó để hoàn tất trách nhiệm.

### 13.1. Dừng nhận và drain là hai bước

Một cờ `stopping` giúp báo trạng thái nhưng cần phối hợp đúng với cơ chế cấp quyền nhận việc. Nếu một request vẫn có thể vượt qua admission đồng thời với lúc shutdown tính in-flight bằng 0, client có thể bị đóng ngay trước khi request đó gọi Redis.

Cần state machine hoặc cơ chế đồng bộ phù hợp để sau điểm ngừng nhận không còn tác vụ mới được cấp quyền, trong khi các tác vụ đã nhận vẫn được theo dõi tới khi kết thúc hoặc hết ngân sách.

### 13.2. Giữ Redis đủ lâu để giải quyết công việc đang chạy

Worker Streams có thể cần Redis để ghi trạng thái, gửi retry hoặc ACK sau khi xử lý. Đóng client trước rồi chờ worker hoàn tất làm worker không còn dependency để hoàn tất.

Không ACK chỉ để số pending/in-flight về 0. Nếu chưa hoàn tất hoặc chưa bàn giao an toàn, giữ khả năng phục hồi theo giao thức của công việc. Khi hết ngân sách drain, phải ghi nhận số việc chưa biết kết quả và dựa vào idempotency/recovery, không tự gán thành công.

Một pipeline cần được flush/sync và kiểm tra kết quả theo API trước khi kết luận đã ghi thành công. `close()` của một đối tượng không phải bằng chứng nghiệp vụ rằng mọi lệnh dự định đã được server thực hiện.

### 13.3. Hạn chế thời gian chờ

Shutdown cần ngân sách tổng, không chỉ một timeout riêng cho từng phần rồi cộng thành thời gian quá dài. Dùng deadline còn lại khi chờ drain, đóng client và flush exporter.

Nếu Redis đang mất mạng, một lệnh blocking hoặc reconnect không nên làm shutdown chờ vô hạn. Dùng cơ chế đóng/hủy kết nối chuyên dụng, timeout hoặc lệnh đọc chờ có thời hạn theo thiết kế. Chỉ interrupt một thread không luôn bảo đảm thao tác socket hiện tại dừng ngay.

Không chặn chờ shutdown của event loop ngay trên chính event loop đó. Chuyển điều phối lifecycle sang luồng phù hợp hoặc dùng API bất đồng bộ theo framework.

## 14. Spring và tài nguyên dùng chung

Nếu framework tạo connection factory, client resources, registry và exporter, hãy dùng cơ chế lifecycle của framework để sắp xếp thứ tự dừng. Không thêm nhiều shutdown hook độc lập cùng đóng một tài nguyên chỉ vì mỗi ví dụ riêng đều có một hook.

Với bean tự tạo, xác định rõ phương thức destroy hoặc lifecycle callback. Một bean cấp resources cho nhiều client cần sống tới sau các client đó. Một bean dùng client không tự sở hữu client chỉ vì giữ một field tham chiếu.

Các tình huống khởi tạo thất bại cũng cần cleanup. Nếu đã tạo event loop/resources rồi `connect()` lỗi, đường exception vẫn phải giải phóng những phần đã tạo. Khối `finally` trong ví dụ metrics thể hiện nguyên tắc cố gắng cleanup lớp sau ngay cả khi lớp trước lỗi; ứng dụng thực tế còn cần ghi lại và bảo toàn các lỗi cleanup thay vì che mất lỗi gốc.

Thời gian dừng có thể quan sát bằng metric riêng như `app.redis.shutdown.duration` với phase hữu hạn, và log tổng kết số việc còn lại. Không tạo phase theo một UUID hay tên thread bất kỳ.

## 15. Kiểm chứng cả quan sát và lifecycle

Một bài thực hành có ích không chỉ kiểm tra “dashboard có số”. Cần xác nhận số liệu phản ánh đúng sự kiện và tài nguyên kết thúc đúng.

| Kịch bản | Kết quả cần kiểm tra |
| --- | --- |
| GET có dữ liệu và thiếu key | Hit/miss tăng đúng, không tăng lỗi kết nối |
| Redis timeout | Timer/error có dữ liệu; không bị tính thành miss |
| Pool nhỏ với request đồng thời | Pool wait/in-flight thể hiện chờ đợi |
| Async response cố ý chậm | Timer kết thúc lúc completion, không lúc tạo future |
| Reactive không subscribe | Không tính như command đã thực hiện |
| Chuyển executor | Trace vẫn có quan hệ parent phù hợp |
| Bật agent và native cùng lúc | Phát hiện span/meter trùng trước khi sử dụng số liệu |
| Backend telemetry không khả dụng | Ứng dụng vẫn giữ giới hạn queue và thời gian chờ |
| Shutdown bình thường | Ngừng nhận, drain rồi đóng; exporter kết thúc sau các span cần giữ |
| Shutdown trong khi Redis lỗi | Kết thúc trong ngân sách, số việc chưa xong được ghi nhận |
| Hai client chia sẻ resources | Đóng một client không làm client còn lại mất event loop |
| Connect thất bại sau khi tạo resources | Không giữ lại tài nguyên của lần khởi tạo lỗi |

Có thể quan sát thread dump, số kết nối server, pool và log lifecycle sau mỗi bài thử. Không đòi mọi connection count ở Redis bằng 0 nếu còn thành phần khác đang dùng Redis; cần theo dõi đúng các kết nối/tài nguyên thuộc thành phần được thử.

Đo overhead của instrumentation trên workload thật: thời gian, allocation, số time series, số span và queue exporter. Hệ thống quan sát cần đủ chi tiết để giải thích sự cố nhưng vẫn có ngân sách tài nguyên rõ ràng.

## 16. Câu hỏi tự kiểm tra

1. Vì sao request cache chậm nhưng command latency và SLOWLOG vẫn thấp là điều có thể xảy ra?
2. Vì sao băm `userId` rồi dùng làm metric tag chưa giải quyết cardinality?
3. Trung bình p99 của nhiều instance có phải p99 toàn dịch vụ không?
4. Timer async phải kết thúc ở đâu, và vì sao `finally` quanh lời gọi tạo future chưa đủ?
5. Trace kết thúc khi caller timeout có chứng minh Redis chưa thực hiện lệnh ghi không?
6. Ai đóng `ClientResources` được dùng chung bởi nhiều Lettuce client?
7. Vì sao phải giữ Redis client hoạt động trong giai đoạn drain worker Streams?
8. Khi shutdown hết ngân sách mà còn công việc, cần ghi nhận trách nhiệm gì thay vì ACK cho sạch pending?

Một tích hợp Redis có thể vận hành tốt khi số liệu thể hiện đúng ranh giới, trace giữ đúng ngữ cảnh và lifecycle phản ánh đúng quyền sở hữu. Ba phần này cùng giúp trả lời không chỉ “Redis có phản hồi không”, mà cả “ứng dụng đang chờ ở đâu, còn trách nhiệm gì và đã kết thúc an toàn tới mức nào”.