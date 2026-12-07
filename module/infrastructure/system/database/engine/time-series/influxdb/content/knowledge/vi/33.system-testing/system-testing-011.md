# Tự động hóa kiểm tra tương thích khi nâng cấp máy chủ hoặc client

> **Chương:** Kiểm thử hệ thống. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học xây dựng bộ kiểm thử tự động để xác nhận ứng dụng, client library, Telegraf và các API vẫn hoạt động đúng khi nâng cấp InfluxDB server hoặc thư viện client. Phạm vi bao gồm InfluxDB 1.x, InfluxDB OSS 2.x và InfluxDB 3 Core/Enterprise; các dịch vụ Cloud phải được kiểm tra theo đúng sản phẩm và plan.

Kiểm thử tương thích phải xác minh hành vi thực tế của cặp **server version + client version + API/query language**. Việc một client kết nối thành công hoặc nhận HTTP 204 chưa chứng minh dữ liệu được ghi đúng, truy vấn trả đúng kết quả hay các semantics cũ còn được giữ.

## 1. Mục tiêu và phạm vi

Sau bài này, người học có thể:

1. Lập ma trận phiên bản server, edition, client library, Telegraf và giao thức.
2. Nhận diện server đang chạy bằng endpoint và HTTP headers.
3. Tự động khởi tạo InfluxDB cô lập cho integration test.
4. Kiểm tra API write, query, authentication, timestamp precision và error handling.
5. Phân biệt tương thích ghi dữ liệu với tương thích truy vấn.
6. Phát hiện thay đổi semantics giữa TSM engine của v1/v2 và InfluxDB 3.
7. Kiểm tra client library cũ khi server được nâng cấp và client mới khi server cũ còn được triển khai.
8. Đưa compatibility suite vào CI, canary và release gate.

**Phạm vi phiên bản và sản phẩm:**

- InfluxDB 1.x: InfluxQL, HTTP /write và /query, client v1.
- InfluxDB OSS 2.x / Cloud TSM: Flux và InfluxQL; API /api/v2/*; có các endpoint tương thích v1.
- InfluxDB 3 Core/Enterprise: API native v3, SQL/InfluxQL và Apache Arrow Flight; có API ghi tương thích v1/v2, cùng API query InfluxQL v1.
- InfluxDB Cloud Serverless, Cloud Dedicated và các sản phẩm managed: không mặc định cùng feature set với OSS Core/Enterprise. Phải ghi rõ product, region/plan và API được cung cấp trong test matrix.

Không tồn tại một bảng “mọi client đều tương thích với mọi server”. Tính năng cụ thể phụ thuộc API mà thư viện gọi, phiên bản server, edition và query language. Hãy kiểm tra tài liệu của đúng client package và đúng server build.

## 2. Phân biệt tương thích server, client và API

### 2.1. Bản đồ API theo thế hệ

| Server | Ghi dữ liệu | Truy vấn | Ngôn ngữ chính |
| --- | --- | --- | --- |
| InfluxDB 1.x | POST /write | GET/POST /query | InfluxQL |
| InfluxDB 1.8+ (khi bật thành phần tương thích tương ứng) | /write, /api/v2/write | /query, /api/v2/query tùy cấu hình và query support | InfluxQL, Flux |
| InfluxDB OSS 2.x | POST /api/v2/write; v1 compatibility /write | /api/v2/query; v1 compatibility /query | Flux, InfluxQL qua endpoint tương thích |
| InfluxDB 3 Core/Enterprise | /api/v3/write_lp; tương thích /write, /api/v2/write | /api/v3/query_sql, /api/v3/query_influxql, Flight; v1-compatible /query | SQL, InfluxQL |

Điểm kiểm tra quan trọng khi đích là InfluxDB 3:

- /write tiếp nhận line protocol theo giao thức tương thích v1.
- /api/v2/write tiếp nhận line protocol theo giao thức tương thích v2.
- /query hỗ trợ InfluxQL theo API tương thích v1.
- /api/v2/query và công cụ query của client v2 không truy vấn dữ liệu InfluxDB 3 Core.
- Query mới nên dùng API v3 hoặc client v3; client v3 dùng HTTP API để ghi và Flight để truy vấn SQL/InfluxQL.

Do đó, test “client v2 ghi được vào v3” không được dùng thay cho test “client v2 query được vào v3”. Hai năng lực này khác nhau.

### 2.2. Ma trận tương thích client

| Client/API family | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Core/Enterprise |
| --- | --- | --- | --- |
| Client v1 | Dùng API v1; tài liệu client v1 dựa trên API 1.7 và ghi nhận tương thích server 1.5+ | Dùng v1 compatibility API nếu endpoint và authentication tương ứng được hỗ trợ | Có thể dùng /write; query InfluxQL qua /query, nhưng cần kiểm tra feature parity |
| Client v2 | Có thể tương thích với InfluxDB 1.8+ qua API v2 compatibility trong phạm vi được hỗ trợ | Dùng native /api/v2/* | Dùng /api/v2/write để ghi; không dùng /api/v2/query để query v3 |
| Client v3 | Không dùng như client thay thế cho API v1 | Không dùng như client thay thế cho API v2 | Dùng API v3 để ghi và Flight để query SQL/InfluxQL |
| Telegraf v1 | outputs.influxdb | outputs.influxdb_v2 hoặc plugin tương thích phù hợp | Có thể dùng outputs.influxdb/outputs.influxdb_v2 cho workload cũ; workload mới dùng outputs.influxdb_v3 |

“Tương thích” trong bảng có nghĩa là có đường giao tiếp được tài liệu hóa, không bảo đảm toàn bộ tính năng của thư viện hoạt động giống nhau. Ví dụ v1 client có thể gọi endpoint ghi tương thích nhưng một câu InfluxQL phức tạp vẫn có thể dùng tính năng chưa được triển khai trong InfluxDB 3.

### 2.3. Tương thích giao thức không đồng nghĩa tương thích dữ liệu

Một API có thể chấp nhận cùng cú pháp line protocol nhưng lưu dữ liệu với một số ràng buộc khác:

- InfluxDB 3 yêu cầu tag columns trong một table phải nhất quán/immutable.
- Một tag và một field không thể dùng cùng tên trong một table.
- Endpoint tương thích /write và /api/v2/write của InfluxDB 3 xử lý batch theo kiểu all-or-nothing: một line không hợp lệ làm cả batch bị từ chối.
- Native /api/v3/write_lp hỗ trợ partial write mặc định; có thể tắt bằng accept_partial=false.
- Timestamp precision và tham số được chấp nhận khác nhau giữa endpoint v1, v2 và v3.

Compatibility suite cần kiểm tra các semantics này thay vì chỉ xác minh HTTP status.

## 3. Thiết kế ma trận kiểm thử

### 3.1. Các chiều cần cố định

Mỗi test run phải ghi lại tối thiểu:

| Chiều | Giá trị cần lưu |
| --- | --- |
| Server | Product, edition, version, build/revision, image tag/digest |
| Client | Tên package, version chính xác, runtime/language version |
| API | Endpoint, HTTP method, headers, content type |
| Query | InfluxQL, Flux, SQL hoặc Flight |
| Auth | Token scheme, quyền token, trạng thái auth bật/tắt |
| Telegraf | Version, input/processor/aggregator/output plugin |
| Dữ liệu | Fixture ID, measurement/table, tag/field schema, precision |
| Hệ điều hành | Image architecture, OS và runtime |
| Kết quả | Pass/fail, response, duration, server log và artifact |

Không chạy test với image latest trong release gate. Tag nổi có thể thay đổi giữa hai lần chạy và làm kết quả không thể tái lập. Dùng version tag cố định; nếu cần độ tái lập cao hơn, pin cả image digest.

### 3.2. Chia ma trận theo rủi ro

Không cần chạy mọi tổ hợp server × client × OS trong mỗi pull request. Chia thành ba lớp:

| Lớp | Khi chạy | Phạm vi |
| --- | --- | --- |
| PR smoke | Mỗi pull request | Server đích chính, client production hiện tại, API quan trọng, auth và round trip |
| Compatibility matrix | Nightly hoặc trước release | Các server version được hỗ trợ, client version hiện tại và candidate, Telegraf plugin liên quan |
| Upgrade acceptance | Release candidate/canary | Dữ liệu đại diện, backup/restore hoặc migration, restart, query regression, latency và rollback |

Ma trận phải xuất phát từ các cặp phiên bản được sản phẩm hỗ trợ. Không tạo một kết luận “unsupported” chỉ vì một tổ hợp chưa được đưa vào CI.

### 3.3. Kiểm tra hai chiều khi nâng cấp

Tách riêng hai thay đổi:

1. **Nâng cấp server, giữ nguyên client:** xác minh client đang triển khai tiếp tục ghi, query và xử lý lỗi.
2. **Nâng cấp client, giữ nguyên server:** xác minh client mới vẫn gọi đúng endpoint, auth, query language và payload của server cũ còn trong rollout.

Nếu nâng server và client cùng một commit, khi test fail sẽ khó xác định thay đổi nào gây lỗi. Trong CI, chạy độc lập hai nhánh này trước khi chạy cặp mới hoàn chỉnh.

## 4. Nhận diện server và readiness trước khi test

### 4.1. Dùng GET /ping để nhận diện product

InfluxDB 1.x và 2.x thường dùng cổng 8086 khi self-hosted; InfluxDB 3 Core/Enterprise thường dùng cổng 8181. Cổng chỉ là dấu hiệu ban đầu, không thay thế version detection.

~~~bash
# InfluxDB 1.x / 2.x
curl -i http://localhost:8086/ping

# InfluxDB 3 Core / Enterprise
curl -i http://localhost:8181/ping
~~~

Đọc HTTP headers:

| Header | Ý nghĩa |
| --- | --- |
| x-influxdb-version: 1.x + build OSS | InfluxDB OSS 1.x |
| x-influxdb-version: 1.x + build Enterprise | InfluxDB Enterprise 1.x |
| x-influxdb-version: 2.x + build OSS | InfluxDB OSS 2.x |
| x-influxdb-version: 3.x + build Core | InfluxDB 3 Core |
| x-influxdb-version: 3.x + build Enterprise | InfluxDB 3 Enterprise |

Với InfluxDB 3, dùng **GET** /ping. HEAD /ping trả 404 theo tài liệu hiện hành; test health check bằng HEAD sẽ tạo false negative. InfluxDB 3 trả version, revision và process ID trong response body cùng version/build trong headers. Tùy product và cấu hình authorization, endpoint có thể yêu cầu token; fixture nên dùng cơ chế auth đúng với edition đang kiểm tra.

### 4.2. Phân biệt liveness và readiness

- InfluxDB 1.x: /ping trả 204 khi server phản hồi; verbose mode có thể trả 200.
- InfluxDB OSS 2.x: /health trả JSON với status pass/fail và version; các bản mới có thêm /ready để kiểm tra readiness.
- InfluxDB 3 Core/Enterprise: /health kiểm tra service health; /ping trả version. InfluxDB 3 Cloud có thể không cung cấp /health, nên dùng /ping theo tài liệu sản phẩm.

Đừng coi port mở là server đã sẵn sàng ghi và query. Test fixture phải đợi readiness, tạo database/bucket và token, sau đó mới chạy contract tests. Cũng không hard-code một mã status duy nhất cho mọi thế hệ nếu endpoint có hợp đồng khác nhau.

### 4.3. Ghi nhận build thực tế

Mỗi lần chạy nên lưu:

- Kết quả influxd version hoặc influxdb3 --version nếu có thể chạy CLI.
- Headers và JSON body từ /ping.
- Docker image tag/digest.
- Server log khi khởi động.

Không dùng SQL version() để nhận diện InfluxDB 3 product version: hàm này trả version của DataFusion query engine, không phải version của InfluxDB.

## 5. Khởi tạo môi trường kiểm thử cô lập

### 5.1. Nguyên tắc fixture

Một fixture tốt cần:

1. Khởi động server với version cố định.
2. Cấp port động hoặc port chỉ bind loopback để tránh xung đột.
3. Tạo database/bucket và token riêng cho test.
4. Dùng timestamp cố định để kết quả có thể so sánh.
5. Seed dữ liệu qua cùng API mà ứng dụng thật sử dụng.
6. Chờ dữ liệu queryable trước khi assert.
7. Thu thập logs khi fail.
8. Dừng container và xóa dữ liệu tạm sau test.

Không dùng database production hoặc token production trong integration test. Token test phải có quyền tối thiểu cần thiết và được tạo mới cho mỗi môi trường.

### 5.2. Testcontainers cho InfluxDB 1.x và 2.x

Testcontainers for Java có module InfluxDB với InfluxDBContainer cho server 1.x và 2.x. Ví dụ dưới đây dùng JUnit 5:

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.InfluxDBContainer;
import org.testcontainers.utility.DockerImageName;

class InfluxServerCompatibilityIT {
    static final String IMAGE = System.getProperty(
        "influx.image", "influxdb:2.7.12"
    );

    @Test
    void containerStartsWithPinnedServerImage() {
        try (InfluxDBContainer<?> influx = new InfluxDBContainer<>(
                DockerImageName.parse(IMAGE))) {
            influx.start();

            String baseUrl = influx.getUrl();
            String org = influx.getOrganization();
            String bucket = influx.getBucket();

            // Khởi tạo client adapter bằng URL, org, bucket và
            // credential do container fixture cung cấp.
            // Chạy write/query contract tests tại đây.
        }
    }
}
~~~

Dependency hiện được tài liệu Testcontainers hướng dẫn:

~~~gradle
testImplementation("org.testcontainers:testcontainers-influxdb:2.0.5")
~~~

Phiên bản image trong ví dụ chỉ là cấu hình minh họa. Trong CI thật, thay bằng các tag server được tổ chức hỗ trợ và đưa chúng vào matrix. Module Testcontainers này hiện mô tả ví dụ v1.x và v2.x; không suy ra nó đã có wrapper chuyên biệt cho InfluxDB 3.

### 5.3. Testcontainers generic hoặc Docker cho InfluxDB 3

Với InfluxDB 3 Core, dùng generic container hoặc Docker Compose với image có version cụ thể, ví dụ influxdb:3.12.3-core. Không dùng tag 3-core nổi trong release gate.

~~~bash
docker run --rm --detach \
  --name influxdb3-compat-test \
  --publish 127.0.0.1:18181:8181 \
  influxdb:3.12.3-core \
  influxdb3 serve \
    --node-id compat-test \
    --object-store memory \
    --http-bind 0.0.0.0:8181
~~~

memory phù hợp fixture ngắn hạn cần khởi tạo nhanh; test persistence/restore phải dùng object store file hoặc object store thực tương ứng với môi trường triển khai. Với test tự động, nên cấp admin token bằng offline token file hoặc bootstrap endpoint /api/v3/configure/token/admin, sau đó lưu token trong secret của job. Không mở port test ra mạng ngoài.

Khi dùng GenericContainer, chờ port 8181 mở rồi thực hiện GET /ping có retry; chỉ chạy test sau khi bootstrap token, database và quyền truy cập hoàn tất. Có thể cấu hình wait strategy theo HTTP nếu endpoint và auth đã được chuẩn bị trước.

## 6. Xây contract test cho write API

### 6.1. Dùng fixture line protocol cố định

Ví dụ fixture:

~~~text
cpu,host=ci-host,env=test usage_user=12.5,active=true 1700000000000000000
cpu,host=ci-host,env=test usage_user=13.0,active=false 1700000001000000000
~~~

Hai điểm có:

- Measurement/table cpu.
- Tags host và env.
- Fields usage_user và active.
- Timestamp nanosecond tường minh.

Fixture này kiểm tra được field type, tag filtering, timestamp ordering và khả năng đọc lại. Tránh dùng timestamp hiện tại trong test golden data vì kết quả thay đổi giữa các lần chạy.

### 6.2. Kiểm tra từng endpoint theo đích đến

Ví dụ ghi bằng API tương thích v2 vào InfluxDB 3:

~~~bash
curl -i -X POST \
  "http://localhost:8181/api/v2/write?bucket=compat_db&precision=ns" \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'cpu,host=ci-host usage_user=12.5 1700000000000000000'
~~~

Kiểm tra native v3 write:

~~~bash
curl -i -X POST \
  "http://localhost:8181/api/v3/write_lp?db=compat_db&precision=nanosecond" \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H "Content-Type: text/plain" \
  --data-binary 'cpu,host=ci-host usage_user=12.5 1700000000000000000'
~~~

Đối với InfluxDB 1.x, test /write?db=...&precision=ns. Với InfluxDB 2.x, test /api/v2/write?bucket=...&precision=ns và auth token. Không dùng một URL hoặc query parameter cho mọi server.

### 6.3. Timestamp precision

Kiểm tra các giá trị tương ứng với seconds, milliseconds, microseconds và nanoseconds:

| Endpoint | Giá trị precision thường dùng |
| --- | --- |
| InfluxDB v1 /write | s, ms, u/µ, ns, ngoài ra có m, h |
| InfluxDB v2 /api/v2/write | s, ms, us, ns |
| InfluxDB 3 /api/v3/write_lp | second, millisecond, microsecond, nanosecond, auto |
| InfluxDB 3 compatibility /write | Precision v1; không hỗ trợ auto-detect |
| InfluxDB 3 compatibility /api/v2/write | Precision v2; không hỗ trợ auto-detect |

InfluxDB 3 native write mặc định có thể auto-detect timestamp precision theo magnitude. Không để test ngầm dựa vào heuristic này: truyền precision tường minh và kiểm tra timestamp đọc lại. Nếu ứng dụng chủ động dựa vào auto detection, phải có test riêng cho từng magnitude và biên ngưỡng.

### 6.4. Batch, gzip và lỗi dữ liệu

Test các trường hợp:

- Một point hợp lệ.
- Nhiều point trong cùng batch.
- Payload gzip và Content-Encoding: gzip.
- Field type không nhất quán.
- Measurement/tag/field escaping.
- Timestamp sai precision.
- Một line sai nằm giữa batch hợp lệ.
- Thiếu database/bucket hoặc token.

Điểm khác biệt quan trọng trên InfluxDB 3:

| API ghi | Batch có line sai |
| --- | --- |
| /write tương thích v1 | Từ chối toàn bộ batch |
| /api/v2/write tương thích v2 | Từ chối toàn bộ batch; accept_partial bị bỏ qua |
| /api/v3/write_lp native | Partial write mặc định; có thể đặt accept_partial=false để từ chối toàn bộ |

Test phải assert cả HTTP status và dữ liệu đã thực sự lưu. Với partial write, HTTP 400 có thể đi kèm các line hợp lệ đã được ghi; chỉ kiểm tra status sẽ hiểu sai kết quả. Với compatibility endpoint all-or-nothing, xác minh không có line nào được lưu khi một line bị từ chối.

### 6.5. Schema và point identity

Thêm các contract tests cho:

- Tag set khác nhau tạo series/point identity khác nhau.
- Cùng measurement, tag set và timestamp ghi lại field có hành vi đúng với engine.
- Tag và field không dùng cùng tên trong cùng table của InfluxDB 3.
- Tag column trong InfluxDB 3 không được thay đổi giá trị theo kiểu update schema cũ.
- Field type không tự đổi giữa integer, float, string và boolean.

Đừng giả định duplicate write semantics giống nhau giữa TSM và InfluxDB 3. Trong InfluxDB 3, duplicate point có cùng table, tag set và timestamp sẽ hợp nhất field sets; nếu hai write đặt cùng field, giá trị cuối cùng không được bảo đảm. Với TSM, duplicate field value theo quy tắc ghi sau thắng. Nếu ứng dụng phụ thuộc vào hành vi này, hãy tạo regression test theo từng server family.

## 7. Contract test cho query API và query language

### 7.1. Chia query suite theo ngôn ngữ

| Server | Query suite cần chạy |
| --- | --- |
| InfluxDB 1.x | InfluxQL qua /query; Flux chỉ khi runtime/feature đã được bật |
| InfluxDB 2.x | Flux qua /api/v2/query; InfluxQL qua endpoint tương thích v1 nếu ứng dụng dùng |
| InfluxDB 3 Core/Enterprise | SQL qua /api/v3/query_sql hoặc Flight; InfluxQL qua /api/v3/query_influxql, Flight hoặc /query v1-compatible |

Không chạy Flux query suite trên InfluxDB 3 Core/Enterprise rồi kết luận server bị lỗi: Flux không được hỗ trợ trong các sản phẩm này. Với InfluxDB 3, InfluxQL đang được tái cấu trúc để chạy trên storage engine mới và một số tính năng vẫn có thể chưa được triển khai. Hãy đánh dấu các câu query ứng dụng sử dụng và kiểm thử feature support của đúng release.

### 7.2. Query round trip

Với mỗi fixture đã ghi, kiểm tra:

1. Query theo measurement/table.
2. Filter theo tag và field.
3. Khoảng thời gian bao gồm/loại trừ biên.
4. Aggregate và group by.
5. Sort theo timestamp.
6. Giới hạn số dòng và pagination/chunking nếu client sử dụng.
7. Kết quả rỗng.
8. Query lỗi cú pháp hoặc truy cập database không được cấp quyền.

Ví dụ SQL trên InfluxDB 3:

~~~bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-urlencode "db=compat_db" \
  --data-urlencode "q=SELECT host, usage_user, time FROM cpu ORDER BY time"
~~~

Ví dụ InfluxQL qua API v1-compatible trên InfluxDB 3:

~~~bash
curl --get "http://localhost:8181/query" \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-urlencode "db=compat_db" \
  --data-urlencode "q=SELECT mean(usage_user) FROM cpu WHERE time > now() - 1h GROUP BY time(5m), host"
~~~

Trong test native v3, nên ưu tiên SQL hoặc InfluxQL qua API v3. Dùng /query khi kiểm tra client v1 compatibility.

### 7.3. Kết quả không chỉ so sánh JSON thô

Các API có thể trả kết quả theo định dạng khác nhau: JSON series, JSON row, CSV, Arrow Flight/Arrow record batches. Tạo adapter chuẩn hóa về một mô hình test nội bộ:

~~~text
NormalizedRow {
  measurement_or_table
  tags
  fields
  timestamp_ns
}
~~~

Sau đó so sánh:

- Tập row và số lượng row.
- Timestamp đã chuẩn hóa về nanoseconds.
- Tag keys/values.
- Field names, field types và values.
- Thứ tự chỉ khi query có ORDER BY hoặc client contract yêu cầu.

Không so sánh raw JSON string nếu thứ tự key, định dạng timestamp hoặc envelope response khác nhau giữa các API.

### 7.4. Kiểm tra giới hạn feature của InfluxQL

Lập danh sách query thực tế của ứng dụng: selector, aggregate, GROUP BY time(), fill, subquery, regex, nested query, retention policy, continuous query hoặc các hàm đặc thù. Mỗi query có:

- Query ID và owner.
- Server family/version đích.
- Kết quả mong đợi.
- Feature phụ thuộc.
- Query latency baseline.
- Cách thay thế nếu feature không có ở đích mới.

Không dùng một query đơn giản SELECT * để đại diện cho toàn bộ compatibility của InfluxQL.

## 8. Kiểm tra client library và ứng dụng

### 8.1. Xây adapter theo API family

Ứng dụng nên cô lập cách tạo client và write/query sau một interface. Ví dụ:

~~~java
interface MetricsStore {
    void writeCpu(String host, double usage, Instant time);
    List<CpuSample> queryCpu(Instant start, Instant stop);
}
~~~

Tạo adapter riêng cho:

- Client v1 + InfluxQL/HTTP.
- Client v2 + Flux/HTTP API v2.
- Client v3 + HTTP write và Flight query.

Contract test chạy cùng một bộ fixture trên từng adapter nhưng không ép các client có API khác nhau phải dùng chung cách query nội bộ. Mục tiêu là cùng một hợp đồng nghiệp vụ và cùng kết quả chuẩn hóa.

### 8.2. Client v1 và v2 khi đích là InfluxDB 3

Một test v1/v2 client ghi dữ liệu vào v3 cần xác minh:

- URL và path endpoint.
- Query parameters db/bucket và precision.
- Token scheme hoặc username/password compatibility.
- Content-Type và gzip.
- Batch error semantics.
- Kết quả đọc lại bằng API v3.

Không dùng v2 client query API để đọc lại từ InfluxDB 3 Core. Đọc lại bằng SQL/InfluxQL API v3 hoặc Flight client, sau đó so sánh với expected fixture. Như vậy test xác minh riêng được khả năng write compatibility.

### 8.3. Client v3

Client v3 có thể dùng HTTP API để ghi line protocol và Flight để thực thi SQL/InfluxQL. Test cần xác minh:

- Kết nối Flight/gRPC, TLS và token.
- Batch writer, retry, flush và close/shutdown.
- Query timeout, cancellation và Arrow result mapping.
- Timestamp, null, integer/float và kiểu dữ liệu trả về.
- Network interruption và reconnect.

Không giả định các client language có cùng tính năng; tài liệu InfluxData ghi rõ functionality thay đổi theo từng thư viện và nhiều client do cộng đồng duy trì. Kiểm tra repository của đúng package và pin version trong lockfile.

### 8.4. Kiểm tra Telegraf pipeline

Telegraf có hai chế độ kiểm tra thường dùng:

~~~bash
# Thu thập một lần, in metrics ra stdout.
telegraf --config telegraf.conf --test

# Chạy đầy đủ pipeline một lần, gồm cả output.
telegraf --config telegraf.conf --once
~~~

--test chạy input, processor và aggregator nhưng không chạy output; do đó không chứng minh được kết nối tới InfluxDB. --once chạy cả output và có thể ghi dữ liệu thật vào test server. Với service input cần thời gian nhận event, dùng --test-wait hoặc harness riêng vì Telegraf có thể kết thúc trước khi input nhận dữ liệu.

Để kiểm tra nội dung trước khi gửi server, thêm outputs.file ghi ra stdout hoặc file tạm. Sau đó chạy pipeline end-to-end với output InfluxDB. Matrix nên pin cả Telegraf version và output plugin (outputs.influxdb, outputs.influxdb_v2, outputs.influxdb_v3).

## 9. Kiểm thử upgrade server trên dữ liệu hiện có

### 9.1. Không chỉ test server mới trên database rỗng

Nâng cấp có thể làm thay đổi cách đọc metadata, retention, auth, schema và dữ liệu lịch sử. Tạo fixture snapshot đại diện:

- Database/bucket có nhiều measurement/table.
- Tag cardinality thấp và cao.
- Field type integer, float, string, boolean.
- Dữ liệu có timestamp cũ và mới.
- Retention policy hoặc retention period.
- Token/permission và cấu hình client.
- Query/rollup mà dashboard hoặc ứng dụng đang dùng.

Lưu snapshot trước nâng cấp, clone vào môi trường test và giữ bản gốc read-only để đối chiếu.

### 9.2. Các bước upgrade acceptance

1. Ghi lại version/build và server config nguồn.
2. Seed hoặc restore snapshot vào server nguồn.
3. Chạy baseline contract suite và lưu kết quả.
4. Nâng cấp theo đúng đường dẫn/version được nhà cung cấp hỗ trợ.
5. Kiểm tra version/build mới bằng /ping.
6. Chạy health/readiness và xác minh auth.
7. Chạy lại write/query suite với cùng client version.
8. So sánh dữ liệu lịch sử, timestamp, tag/field và query output.
9. Kiểm tra restart, log và thời gian phục hồi.
10. Chạy thêm candidate client version nếu thay đổi client nằm trong release.

Đối với v1 → v2, dùng quy trình upgrade/migration tương ứng của InfluxDB và kiểm tra database/retention policy được ánh xạ sang bucket. Đối với v2 → v3, đừng giả định đây là in-place binary upgrade: dùng phương án migration/restore/import được hỗ trợ cho đích v3 và test dữ liệu sau chuyển đổi.

Với InfluxDB OSS 2.x, bổ sung test nâng cấp qua mốc 2.9.0 nếu hệ thống còn lưu token cũ. API token hashing được bật mặc định từ 2.9.0; token plaintext cũ được hash khi server khởi động và không thể lấy lại từ database file. Vì vậy, trước upgrade phải capture token còn cần dùng bằng secret store an toàn, sau upgrade phải xác minh token/client authentication hoạt động và có quy trình rotate nếu token cũ bị mất.

### 9.3. Kiểm tra rollback

Rollback test phải dùng bản sao dữ liệu hoặc snapshot riêng:

- Xác định server version cũ có thể mở lại data directory hay cần restore backup.
- Kiểm tra metadata/catalog và format storage có tương thích ngược không.
- Xác định khoảng dữ liệu ghi sau cutover có thể mất khi rollback.
- Kiểm tra token, client config và endpoint routing sau khi quay lại.
- Không chạy binary cũ trực tiếp trên data directory đã được nâng cấp nếu tài liệu version không cho phép.

Một lần restart thành công chưa chứng minh rollback an toàn.

## 10. Bộ kiểm thử negative và regression

| Nhóm | Ca kiểm thử | Kết quả cần xác minh |
| --- | --- | --- |
| Authentication | Token thiếu, sai, hết hạn | 401/403 hoặc lỗi auth theo API contract |
| Authorization | Token chỉ đọc nhưng gọi write | Bị từ chối, không có point mới |
| Request | Content-Type sai, payload rỗng | Lỗi rõ ràng, không ghi dữ liệu ngoài dự kiến |
| Line protocol | Escape sai, field type conflict | Batch/line behavior đúng endpoint |
| Precision | Dùng timestamp ns nhưng khai báo s | Phát hiện lệch thời gian trong assertion |
| Batch | Một line sai trong batch | All-or-nothing hay partial write đúng endpoint |
| Schema v3 | Tag/field cùng tên hoặc tag value thay đổi | Server từ chối/giữ schema theo contract |
| Query | Flux gửi tới v3 Core | Được nhận diện là unsupported, không coi là lỗi dữ liệu |
| Query | InfluxQL dùng feature chưa hỗ trợ ở v3 | Lỗi có thể phân loại và gắn với query ID |
| Network | Ngắt kết nối giữa batch write | Client retry không tạo duplicate ngoài thiết kế |
| Restart | Restart server sau write | Dữ liệu đã xác nhận durability vẫn đọc được |
| Client lifecycle | Không flush/close writer | Test phát hiện mất batch chưa flush |

Mỗi negative test phải kiểm tra side effect. Ví dụ request sai trả 400 nhưng vẫn ghi một phần dữ liệu có thể là hành vi được thiết kế của native v3 partial write; không thể kết luận “không có dữ liệu” chỉ từ status code.

## 11. Ví dụ pytest cho compatibility API

Ví dụ sau minh họa test v2-compatible write trên InfluxDB 3 rồi đọc bằng SQL API v3. Trong CI, INFLUX_URL, INFLUX_TOKEN và database phải đến từ fixture container riêng:

~~~python
import os
import requests

BASE = os.environ["INFLUX_URL"].rstrip("/")
TOKEN = os.environ["INFLUX_TOKEN"]
DB = os.environ["INFLUX_DATABASE"]

def test_v2_compatible_write_is_queryable_with_v3_sql():
    line = "cpu,host=ci-host usage_user=12.5 1700000000000000000"

    write = requests.post(
        f"{BASE}/api/v2/write",
        params={"bucket": DB, "precision": "ns"},
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "text/plain; charset=utf-8",
        },
        data=line,
        timeout=10,
    )
    assert write.status_code == 204, write.text

    query = requests.get(
        f"{BASE}/api/v3/query_sql",
        params={
            "db": DB,
            "q": (
                "SELECT host, usage_user, time FROM cpu "
                "WHERE host = 'ci-host' "
                "AND time >= '2023-11-14T22:13:20Z' "
                "AND time < '2023-11-14T22:13:21Z'"
            ),
        },
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Accept": "application/json",
        },
        timeout=10,
    )
    assert query.status_code == 200, query.text
    payload = query.json()
    series = payload["results"][0]["series"][0]
    columns = series["columns"]
    row = series["values"][0]
    assert row[columns.index("host")] == "ci-host"
    assert abs(row[columns.index("usage_user")] - 12.5) < 1e-9
    assert row[columns.index("time")].startswith("2023-11-14T22:13:20")
~~~

Trong test suite hoàn chỉnh, thêm adapter đọc JSON/CSV/Arrow theo API và assert từng cột; ví dụ trên chỉ tập trung minh họa ranh giới giữa v2 write compatibility và v3 query. Đặt fixture timestamp theo UTC và kiểm tra timestamp đã chuẩn hóa về nanoseconds.

## 12. Tổ chức CI và release gate

### 12.1. Cấu trúc pipeline

~~~mermaid
flowchart TD
    A[Pull request] --> B[Build client and lock dependencies]
    B --> C[Start pinned InfluxDB image]
    C --> D[Wait for readiness and identify build]
    D --> E[Create test database and token]
    E --> F[Run API and client contract tests]
    F --> G[Run Telegraf pipeline test]
    G --> H[Compare normalized query results]
    H --> I{All required checks pass?}
    I -->|No| J[Publish logs and fail gate]
    I -->|Yes| K[Store compatibility report]
    K --> L[Nightly full matrix / upgrade acceptance]
~~~

### 12.2. PR gate

PR gate tối thiểu nên chạy:

- Khởi động server version mục tiêu đã pin.
- Xác minh version/build và readiness.
- Ghi fixture qua client chính của ứng dụng.
- Query và so sánh kết quả đã chuẩn hóa.
- Kiểm tra auth và một trường hợp invalid payload.
- Kiểm tra Telegraf config nếu thay đổi input/output plugin.

### 12.3. Nightly matrix

Nightly nên chạy các server version còn được hỗ trợ, client production hiện tại, client candidate và Telegraf version tương ứng. Chỉ thêm tổ hợp có lý do tương thích cụ thể; tránh ma trận khổng lồ không phản ánh deployment thực tế.

### 12.4. Release gate

Trước phát hành server hoặc client:

- Không còn regression ở các query ID quan trọng.
- Không thay đổi timestamp hoặc schema ngoài dự kiến.
- Không mất dữ liệu đã xác nhận write.
- Auth và least-privilege vẫn hoạt động.
- Retry không tạo duplicate sai nghiệp vụ.
- Có báo cáo version/build/client package chính xác.
- Có canary và rollback plan đã được kiểm chứng.

### 12.5. Artifact khi test fail

Lưu các artifact sau:

- Test report và log theo từng server/client pair.
- Server version/build/revision và image digest.
- Client dependency lockfile.
- Sanitized request/response metadata.
- Server logs và Telegraf logs.
- Fixture ID, query ID và normalized diff.
- Thời gian test và môi trường runtime.

Che token, password, private endpoint và dữ liệu nhạy cảm trước khi lưu artifact. Không ghi raw Authorization header vào log.

## 13. Troubleshooting compatibility suite

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Container đã start nhưng test nhận connection refused | Chỉ đợi process/port, chưa đợi API readiness | Dùng wait/retry và kiểm tra /ping |
| Nhận nhầm server version | Dùng port hoặc image name để suy đoán | Đọc x-influxdb-version, x-influxdb-build và revision |
| Client v2 write thành công nhưng query fail trên v3 | v3 chỉ hỗ trợ v2-compatible write, không hỗ trợ /api/v2/query | Query bằng client/API v3 |
| v1 query trên v3 trả lỗi với một hàm cũ | InfluxQL feature chưa được triển khai trên storage engine mới | Kiểm tra feature support và thay query |
| Timestamp lệch 1.000 hoặc 1.000.000 lần | Precision parameter sai | Gửi precision tường minh và assert nanosecond |
| Batch lỗi nhưng vẫn có point | Native v3 partial write mặc định | Assert rejected lines và stored valid lines; đặt accept_partial=false nếu cần all-or-nothing |
| Batch bị từ chối toàn bộ trên v2 compatibility endpoint | Một line sai làm cả batch invalid | Sửa payload hoặc dùng native v3 endpoint nếu muốn partial writes |
| Client timeout nhưng dữ liệu vẫn xuất hiện | Response mất sau khi server đã commit; client retry | Thiết kế retry/idempotency và kiểm tra point identity |
| Telegraf --test không ghi được InfluxDB | --test không chạy output plugins | Dùng --once với test server hoặc harness end-to-end |
| Testcontainers v3 không khởi động | Wrapper/module không hỗ trợ image v3 hoặc command entrypoint khác | Dùng GenericContainer/Docker Compose và cấu hình image command đúng |
| Test pass cục bộ nhưng fail CI | Image tag nổi, architecture hoặc runtime khác | Pin image digest, OS/runtime và client lockfile |

## 14. Lab: tự động hóa một vòng kiểm tra nâng cấp

### Bước 1. Chọn cặp phiên bản

Chọn một server version hiện tại và một candidate; giữ nguyên client version production. Ghi product/edition và image digest.

### Bước 2. Khởi động fixture

Dùng Testcontainers cho InfluxDB 1.x/2.x hoặc GenericContainer/Docker Compose cho InfluxDB 3. Đợi readiness, tạo database/bucket và token riêng.

### Bước 3. Seed dữ liệu chuẩn

Ghi fixture CPU với timestamp ns cố định, hai host, hai field type và một point có giá trị biên. Lưu fixture ID.

### Bước 4. Chạy client contract suite

Chạy write, query, auth, batch, precision và invalid payload qua client đang dùng trong production. Lưu kết quả normalized.

### Bước 5. Chạy client candidate

Thay duy nhất client library version, giữ server và fixture không đổi. So sánh output, lỗi và latency.

### Bước 6. Nâng server trên snapshot riêng

Khôi phục fixture/snapshot vào server candidate theo đúng upgrade path được hỗ trợ. Chạy lại contract suite và query regression.

### Bước 7. Test Telegraf

Chạy telegraf --test để kiểm tra metrics output, sau đó telegraf --once để xác minh output plugin ghi vào server fixture. Query lại dữ liệu bằng API native của server đích.

### Bước 8. Tạo release report

Báo cáo các cặp server/client đã test, API/query language, pass/fail, feature exception, schema/timestamp diff và rollback readiness.

**Tiêu chí hoàn thành lab:**

- Có ma trận server/client version và endpoint.
- Có fixture timestamp tường minh và dữ liệu có thể tái lập.
- Có test write/read round trip cho từng API family được sử dụng.
- Có negative test cho auth, invalid payload và unsupported query.
- Có test Telegraf --test và --once.
- Có báo cáo so sánh client hiện tại/candidate.
- Có kết quả upgrade test trên snapshot riêng.
- Có log, version/build và image digest để tái lập lỗi.

## 15. Checklist trước khi nâng cấp

- [ ] Đã xác định đúng product, edition, version và build của server.
- [ ] Đã pin server image tag/digest và client package version.
- [ ] Đã liệt kê API endpoint mà ứng dụng thực sự gọi.
- [ ] Đã xác định query language và danh sách query quan trọng.
- [ ] Đã phân biệt write compatibility và query compatibility.
- [ ] Đã xác minh client v1/v2/v3 theo đúng endpoint.
- [ ] Đã kiểm tra Telegraf version và output plugin.
- [ ] Đã tạo fixture có timestamp và field type cố định.
- [ ] Đã kiểm tra precision, escaping, gzip và batch semantics.
- [ ] Đã kiểm tra auth, authorization và token scope.
- [ ] Đã kiểm tra schema tag/field và duplicate point semantics.
- [ ] Đã chạy query regression và so sánh kết quả chuẩn hóa.
- [ ] Đã kiểm tra readiness, restart và persistence.
- [ ] Đã chạy migration/upgrade trên snapshot riêng.
- [ ] Đã kiểm thử rollback và dữ liệu phát sinh trong thời gian cutover.
- [ ] Đã lưu test report, logs và image digest.
- [ ] Đã có canary gate và owner phê duyệt kết quả.

## 16. Câu hỏi tự kiểm tra

1. **Vì sao HTTP 204 chưa đủ chứng minh tương thích?** Vì cần đọc lại dữ liệu và kiểm tra schema, timestamp, field value và query behavior.
2. **InfluxDB 3 hỗ trợ v2 client ở khía cạnh nào?** Có v2-compatible /api/v2/write; không có v2 /api/v2/query để query v3 Core.
3. **Client v3 query bằng gì?** Flight để chạy SQL/InfluxQL; HTTP API v3 cũng có endpoint query.
4. **Vì sao cần GET /ping khi detect v3?** Endpoint trả version/build; HEAD /ping trả 404.
5. **Khác biệt batch quan trọng giữa compatibility API và native v3 write?** Compatibility /write và /api/v2/write all-or-nothing; /api/v3/write_lp hỗ trợ partial write mặc định.
6. **Tại sao phải pin image tag?** Để test có thể tái lập và không thay đổi server ngầm giữa các lần chạy.
7. **telegraf --test có kiểm tra output InfluxDB không?** Không; nó không chạy output plugin. Dùng --once cho pipeline đầy đủ.
8. **Vì sao cần normalized query result?** JSON, CSV và Arrow có biểu diễn khác nhau nhưng cần so sánh cùng dữ liệu nghiệp vụ.
9. **Nên nâng server và client cùng lúc không?** Không trong test chẩn đoán; tách thay đổi để xác định nguồn regression.
10. **Vì sao cần snapshot upgrade test?** Để phát hiện lỗi chỉ xuất hiện với dữ liệu, metadata và auth đã tồn tại.

## 17. Tài liệu tham khảo chính thức

- [Identify your InfluxDB version](https://docs.influxdata.com/platform/identify-version/): version detection bằng /ping, headers, product và port.
- [InfluxDB 3 — Migrate from InfluxDB v1 or v2](https://docs.influxdata.com/influxdb3/core/get-started/migrate-from-influxdb-v1-v2/): API compatibility khi chuyển workload v1/v2 sang v3.
- [InfluxDB 3 — Compatibility APIs and client libraries](https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/): /write, /api/v2/write, auth và semantics compatibility.
- [InfluxDB 3 — Write data API](https://docs.influxdata.com/influxdb3/core/api/write-data/): timestamp precision, partial writes và write endpoints.
- [InfluxDB 3 — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): point identity, timestamp và schema line protocol.
- [InfluxDB 3 — API client libraries](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/): client v1/v2/v3 và Flight.
- [InfluxDB 3 — v2 client libraries](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v2/): giới hạn query /api/v2/query trên InfluxDB 3.
- [InfluxDB 3 — v1 HTTP query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v1-api/): InfluxQL compatibility và feature support.
- [InfluxDB 3 Core — Setup](https://docs.influxdata.com/influxdb3/core/get-started/setup/): Docker, port binding và test environment.
- [InfluxDB 3 Core — Create admin token](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/create/): token bootstrap cho test.
- [InfluxDB 3 Core — Server information](https://docs.influxdata.com/influxdb3/core/api/server-information/): health, metrics và ping endpoint.
- [InfluxDB OSS 1.x — System information](https://docs.influxdata.com/influxdb/v1/api/system-information/): /ping, /health và server status.
- [InfluxDB OSS 2.x — HTTP API](https://docs.influxdata.com/influxdb/v2/api/): endpoints, authentication và API spec.
- [InfluxDB OSS 2.x — Token hashing](https://docs.influxdata.com/influxdb/v2/admin/tokens/): token hashing mặc định từ 2.9.0 và lưu ý khi nâng cấp.
- [Testcontainers for Java — InfluxDB module](https://java.testcontainers.org/modules/databases/influxdb/): fixture containers cho InfluxDB 1.x và 2.x.
- [Telegraf — Commands and flags](https://docs.influxdata.com/telegraf/v1/commands/): --test, --once, --test-wait và plugin filters.
- [Telegraf — Troubleshoot](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/): xác minh config, input và output pipeline.

**Kết quả cần nhớ:** Compatibility test phải gắn với một cặp server/client cụ thể và API/query language cụ thể. InfluxDB 3 có thể nhận write từ client v1/v2 nhưng điều đó không làm cho query API v2 hoạt động trên v3. Hãy pin version, nhận diện server bằng /ping, ghi fixture timestamp cố định, kiểm tra cả side effect của batch/error, so sánh kết quả đã chuẩn hóa và chạy upgrade test trên snapshot riêng trước khi mở release gate.
