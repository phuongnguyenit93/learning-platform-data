# Kiểm thử tích hợp với phiên bản InfluxDB được cố định

> **Chương:** Kiểm thử hệ thống. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học hướng dẫn xây dựng kiểm thử tích hợp chạy trên đúng phiên bản InfluxDB mà ứng dụng dự kiến triển khai. Trọng tâm là cố định image theo patch release, xác minh phiên bản server thực tế, khởi động instance dùng riêng cho test, tạo dữ liệu xác định, kiểm tra write/query/auth/schema và làm cho kết quả lặp lại được trên máy phát triển lẫn CI.

Một bài test chỉ chứng minh được hợp đồng với phiên bản database mà nó thật sự chạy. Nếu CI dùng tag trôi nổi, test hôm nay có thể chạy InfluxDB 2.x nhưng ngày mai tự chuyển sang InfluxDB 3 Core. Vì vậy, version pinning là một phần của thiết kế kiểm thử, không phải chi tiết triển khai Docker.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt unit test, integration test, component test và system test có InfluxDB thật.
2. Chọn đúng sản phẩm và phiên bản InfluxDB cần kiểm thử.
3. Cố định Docker image bằng patch tag và digest, đồng thời pin phiên bản client/driver/Testcontainers.
4. Khởi động InfluxDB 1.x, 2.x và 3 Core bằng Docker Compose hoặc Testcontainers.
5. Chờ readiness đúng endpoint của từng thế hệ thay vì chỉ chờ container ở trạng thái running.
6. Xác minh version/build thực tế của server trong test setup.
7. Tạo database, retention policy, organization, bucket và token riêng cho test.
8. Nạp fixture line protocol với timestamp và precision xác định.
9. Kiểm tra write, query, type, tag, field, time range, auth và retention.
10. Xử lý khác biệt giữa InfluxQL, Flux và SQL trong test contract.
11. Cô lập dữ liệu giữa test case, test class và job CI.
12. Thiết kế compatibility matrix để kiểm tra patch hiện tại và patch dự kiến nâng cấp.
13. Thu thập log, request/response và version metadata khi test thất bại.
14. Tránh các lỗi flaky do clock, startup race, shared bucket, retry và dữ liệu tồn dư.

## 2. Kiểm thử tích hợp có ý nghĩa gì với InfluxDB?

### 2.1. Unit test không thay thế database thật

Unit test phù hợp để kiểm tra:
- Logic tạo measurement, tag và field.
- Quy tắc chuyển đổi đơn vị.
- Tạo line protocol và escape ký tự.
- Ánh xạ domain object sang point.
- Chọn bucket/database theo tenant hoặc môi trường.
- Xây dựng câu query từ tham số.

Những test này có thể mock client hoặc dùng fake repository. Chúng chạy nhanh, nhưng không xác minh được hành vi parser, API, auth, type validation, retention hay query engine của InfluxDB.

### 2.2. Integration test dùng server thật

Integration test khởi động một InfluxDB instance thật, kết nối bằng client library hoặc HTTP API giống ứng dụng, sau đó kiểm tra hợp đồng ở tầng persistence.

Ví dụ:
1. Ứng dụng nhận một sensor reading.
2. Repository tạo point gồm measurement, tag, field và timestamp.
3. Client ghi point vào InfluxDB.
4. Query service đọc lại dữ liệu.
5. Test xác minh timestamp, tag, field type và giá trị.
6. Test kiểm tra trường hợp token thiếu quyền hoặc schema không hợp lệ.

Testcontainers hoặc Docker Compose giúp tạo database riêng, có version xác định và không phụ thuộc database đang chạy trên máy developer. Testcontainers mô tả lợi ích này là instance có trạng thái khởi đầu đã biết và không bị nhiễm dữ liệu từ các lần chạy trước. https://java.testcontainers.org/modules/databases/

### 2.3. System test kiểm tra nhiều thành phần

System test kết nối nhiều thành phần cùng lúc, ví dụ:
- Ứng dụng API.
- Telegraf hoặc collector.
- InfluxDB.
- Message broker hoặc MQTT.
- Dashboard/query service.
- Alert worker.

Ở cấp này, kiểm tra luồng dữ liệu từ nguồn tới nơi lưu và truy vấn. Không nên biến mọi test thành system test; chỉ các luồng có rủi ro tích hợp đáng kể mới cần chạy toàn stack.

### 2.4. Phân biệt test version và test migration

- **Version-pinned integration test:** xác minh ứng dụng chạy đúng với một patch version đã chọn.
- **Compatibility test:** xác minh ứng dụng tương thích với nhiều version còn được hỗ trợ.
- **Upgrade regression test:** so sánh hành vi giữa version hiện tại và version ứng viên.
- **Migration test:** kiểm tra dữ liệu/cấu hình sau khi chuyển từ một thế hệ hoặc engine khác.

Một test suite chạy trên InfluxDB 2.x không tự chứng minh ứng dụng tương thích với InfluxDB 3 Core. Data model, query language, API và auth có thể khác nhau.

## 3. Chốt version contract trước khi viết test

### 3.1. Xác định đúng sản phẩm

Ghi rõ trong test plan:
- InfluxDB OSS 1.x hay Enterprise 1.x.
- InfluxDB OSS 2.x hay Cloud TSM.
- InfluxDB 3 Core, Enterprise, Clustered, Cloud Serverless hay Cloud Dedicated.
- Patch version cụ thể.
- Storage engine, nếu edition có nhiều lựa chọn.
- Client library, plugin và protocol được ứng dụng dùng.

Không chỉ ghi “InfluxDB 2” hoặc “InfluxDB 3”. Cùng major version nhưng edition khác có thể có API, auth, storage, retention và khả năng vận hành khác nhau.

### 3.2. Chọn patch version cố định

Các ví dụ patch image trong tài liệu InfluxData hiện hành:

| Thế hệ | Ví dụ image tag cố định | Cổng mặc định |
| --- | --- | ---: |
| InfluxDB 1 OSS | influxdb:1.13.2 | 8086 |
| InfluxDB OSS 2 | influxdb:2.7.12 | 8086 |
| InfluxDB 3 Core | influxdb:3.12.3-core | 8181 |

Đây là ví dụ về cách pin image; khi viết test cho production, hãy thay bằng đúng patch version đã được đội vận hành phê duyệt. Tài liệu Docker v1 minh họa image 1.13.2; tài liệu nhận diện version của OSS v2 minh họa 2.7.12; tài liệu cài đặt Core minh họa tag patch 3.12.3-core. https://docs.influxdata.com/influxdb/v1/introduction/install/docker/ https://docs.influxdata.com/platform/identify-version/ https://docs.influxdata.com/influxdb3/core/install/

### 3.3. Không dùng tag trôi nổi

Tránh các tag sau trong integration test bắt buộc tái lập:

- latest: có thể chuyển sang major generation khác.
- influxdb:2: pin major nhưng không cố định patch.
- influxdb:3-core: pin dòng sản phẩm nhưng không cố định patch.
- influxdb:2.7: có thể nhận patch mới trong minor series.

Từ ngày 15-09-2026, Docker image tag latest của InfluxDB chuyển sang InfluxDB 3 Core. Một pipeline từng chạy với InfluxDB 1.x hoặc 2.x có thể âm thầm thay đổi sản phẩm nếu tiếp tục dùng latest. https://docs.influxdata.com/influxdb/v2/tags/upgrade/

### 3.4. Pin digest khi cần tái lập ở mức image

Patch tag là cách đọc dễ hiểu, nhưng digest xác định chính xác image manifest/content đã được tải. Với pipeline yêu cầu tính tái lập cao:
1. Pull patch tag đã chọn.
2. Lấy RepoDigest từ registry/image metadata.
3. Ghi digest vào lock/config của CI.
4. Review digest khi chủ động nâng patch.
5. Giữ lại version label để người đọc hiểu digest tương ứng release nào.

Ví dụ lấy digest sau khi pull:

~~~bash
docker pull influxdb:2.7.12

docker image inspect \
  --format='{{index .RepoDigests 0}}' \
  influxdb:2.7.12
~~~

Không tự điền một digest từ ví dụ trên mạng mà chưa xác minh với registry đang sử dụng. Digest cũng phụ thuộc platform/manifest; hãy xác nhận CI dùng đúng kiến trúc CPU.

### 3.5. Pin cả client và test framework

Server version chỉ là một phần của test environment. Cố định thêm:
- InfluxDB client library.
- Testcontainers và module tương ứng.
- JUnit/test framework.
- Docker Compose version nếu pipeline phụ thuộc tính năng Compose.
- Telegraf image nếu test luồng collector.
- Runtime/JDK hoặc Go/Python/Node version của test runner.

Một client mới có thể thay đổi retry, serialization, default precision hoặc query API dù server image không đổi. Khi test thất bại, cần biết chính xác cả server lẫn client version.

## 4. Chọn công cụ khởi động database

### 4.1. Docker Compose

Compose phù hợp khi:
- Cần chạy cùng ứng dụng, Telegraf hoặc broker.
- Muốn giữ topology dễ đọc trong repository.
- Muốn developer có thể chạy stack bằng một lệnh.
- Cần mô phỏng environment gần CI hoặc staging.

Ví dụ service InfluxDB OSS 2 với patch tag cố định:

~~~yaml
services:
  influxdb:
    image: influxdb:2.7.12
    ports:
      - "127.0.0.1:18086:8086"
    environment:
      DOCKER_INFLUXDB_INIT_MODE: setup
      DOCKER_INFLUXDB_INIT_USERNAME: it-user
      DOCKER_INFLUXDB_INIT_PASSWORD: it-password-only
      DOCKER_INFLUXDB_INIT_ORG: it-org
      DOCKER_INFLUXDB_INIT_BUCKET: it-bucket
      DOCKER_INFLUXDB_INIT_ADMIN_TOKEN: it-token-for-tests
    volumes:
      - influx-it-data:/var/lib/influxdb2
      - influx-it-config:/etc/influxdb2

volumes:
  influx-it-data:
  influx-it-config:
~~~

Ví dụ này tạo volume để tiện chạy stack lặp lại trên máy developer. Với CI cần dữ liệu hoàn toàn mới ở mỗi job, dùng volume riêng theo job hoặc xóa stack/volume do job sở hữu sau khi test kết thúc. Không dùng chung volume giữa hai job chạy song song.

Tài liệu InfluxDB OSS v2 mô tả DOCKER_INFLUXDB_INIT_MODE=setup cùng các biến username, password, org, bucket và token để khởi tạo instance Docker. https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/

### 4.2. Testcontainers

Testcontainers phù hợp với test tự động vì test có thể tự khởi động container, chờ readiness, lấy mapped port và dừng container khi kết thúc.

Module Testcontainers Java cho InfluxDB hiện mô tả InfluxDBContainer cho InfluxDB 1.x và 2.x. Tài liệu không liệt kê InfluxDB 3 Core trong module này; với v3 Core, dùng GenericContainer và tự cấu hình command/readiness. https://java.testcontainers.org/modules/databases/influxdb/

### 4.3. Chọn lifecycle

| Lifecycle | Dùng khi | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| Container cho mỗi test | Test schema/auth có state khác nhau | Cô lập cao | Chậm, tốn tài nguyên |
| Container cho mỗi test class | Nhiều test dùng chung cấu hình | Cân bằng tốc độ và cô lập | Phải tạo namespace riêng từng test |
| Container cho cả test suite | Test suite nhỏ, fixture chung | Startup ít lần | Dễ nhiễm dữ liệu nếu cleanup kém |
| Compose service dùng chung | System test nhiều service | Mô phỏng topology | Phải quản lý volume, port và startup order |

Không chia sẻ một bucket/database mutable giữa nhiều test chạy song song nếu test không có cơ chế namespace và cleanup rõ ràng.

## 5. Readiness: chờ server sẵn sàng, không chỉ chờ container chạy

### 5.1. Endpoint theo thế hệ

| Sản phẩm | Endpoint kiểm tra | Kết quả/ý nghĩa |
| --- | --- | --- |
| InfluxDB 1.x | GET /ping | Mặc định 204 No Content; header chứa version |
| InfluxDB OSS 2.x | GET /health | JSON có status, checks và version; 200 healthy, 503 unhealthy |
| InfluxDB 3 Core | GET /health | 200 nếu service đang chạy; yêu cầu token theo mặc định |
| InfluxDB 3 Core | GET /ping | Trả version/build/revision; yêu cầu token theo mặc định |

InfluxDB 1.x /ping trả 204 mặc định; v2 /health trả trạng thái health; v3 Core /health yêu cầu authentication mặc định và /ping phải dùng GET, vì HEAD trả 404. https://docs.influxdata.com/influxdb/v1/api/system-information/ https://docs.influxdata.com/influxdb/v2/api/health/ https://docs.influxdata.com/influxdb3/core/api/server-information/

### 5.2. Không dùng chung một health check cho mọi version

Ví dụ sai:
- Chờ /health cho InfluxDB 1.x.
- Mong /ping trả 200 cho InfluxDB 1.x trong chế độ mặc định.
- Gọi v3 /ping không token rồi coi 401 là server chưa chạy.
- Dùng HEAD /ping cho InfluxDB 3 Core.

Health check phải biết image đang chạy. Nếu dùng endpoint cần auth, cung cấp test token hoặc kiểm tra một endpoint không yêu cầu auth được cấu hình rõ trong môi trường test.

### 5.3. Kiểm tra version sau readiness

Đừng chỉ tin vào tên image tag. Sau khi server healthy, đọc version từ server:
- v1: GET /ping, kiểm tra X-Influxdb-Version.
- v2: GET /health, kiểm tra trường version; có thể kiểm tra thêm /ping.
- v3 Core/Enterprise: GET /ping, kiểm tra x-influxdb-version, x-influxdb-build và JSON version, revision.

InfluxData cũng khuyến nghị dùng /ping để nhận diện product/build. SQL version() trong InfluxDB 3 trả phiên bản DataFusion query engine, không phải phiên bản sản phẩm InfluxDB. https://docs.influxdata.com/platform/identify-version/

## 6. Khởi động InfluxDB 1.x trong integration test

### 6.1. Dùng Testcontainers Java module

Thêm dependency module vào test scope:

~~~xml
<dependency>
  <groupId>org.testcontainers</groupId>
  <artifactId>testcontainers-influxdb</artifactId>
  <version>2.0.5</version>
  <scope>test</scope>
</dependency>
~~~

Module này không tự thêm InfluxDB Java client; khai báo driver/client tương ứng riêng và cũng pin version của dependency đó.

Ví dụ khởi động image 1.x:

~~~java
DockerImageName image =
    DockerImageName.parse("influxdb:1.13.2");

InfluxDBContainer<?> influx =
    new InfluxDBContainer<>(image)
        .withDatabase("it_metrics")
        .withUsername("it_user")
        .withPassword("it_password");

influx.start();

String baseUrl = influx.getUrl();
~~~

Testcontainers module cung cấp cấu hình database, username và password cho InfluxDB 1.x. Nếu cần xác minh behavior auth thật, giữ auth enabled và dùng credentials do container cung cấp. https://java.testcontainers.org/modules/databases/influxdb/

### 6.2. Health check và version assertion

Ví dụ request từ test runner:

~~~bash
curl -i http://localhost:8086/ping
~~~

Trong Testcontainers, dùng host và mapped port mà container trả về thay vì hard-code localhost:8086. Chấp nhận 204 theo behavior mặc định của v1 và đọc header version. Nếu bật verbose=true, endpoint trả 200; test phải thống nhất với cấu hình health check đã chọn.

### 6.3. Tạo dữ liệu và query bằng InfluxQL

Tạo database nếu image chưa tự khởi tạo database:

~~~bash
curl --request POST \
  "http://localhost:8086/query" \
  --data-urlencode "q=CREATE DATABASE it_metrics"
~~~

Ghi fixture line protocol với timestamp cố định:

~~~bash
curl --request POST \
  "http://localhost:8086/write?db=it_metrics&precision=ns" \
  --data-binary 'temperature,site=plant-01,sensor=s-001 value=24.7,quality=1i 1735689600000000000'
~~~

Query lại:

~~~bash
curl --get \
  "http://localhost:8086/query" \
  --data-urlencode "db=it_metrics" \
  --data-urlencode "q=SELECT \"value\",\"quality\" FROM \"temperature\" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-02T00:00:00Z'"
~~~

Assert:
- Measurement đúng.
- Tag site và sensor đúng.
- Field value là float.
- Field quality là integer.
- Timestamp đúng với fixture.
- Query chỉ trả record trong time window.

Trong môi trường bật auth, truyền credentials theo cơ chế auth đang dùng; không tắt auth trong test vốn nhằm kiểm tra permission.

## 7. Khởi động InfluxDB OSS 2.x trong integration test

### 7.1. Dùng Testcontainers Java module

Ví dụ với patch image 2.7.12:

~~~java
DockerImageName image =
    DockerImageName.parse("influxdb:2.7.12");

InfluxDBContainer<?> influx =
    new InfluxDBContainer<>(image)
        .withUsername("it_user")
        .withPassword("it_password")
        .withOrganization("it_org")
        .withBucket("it_bucket")
        .withAdminToken("it_token_for_tests");

influx.start();

String baseUrl = influx.getUrl();
~~~

API module cho phép đặt username, password, organization, bucket và admin token. Hãy xác nhận các giá trị setup thực tế sau startup và không dùng token production trong test. https://java.testcontainers.org/modules/databases/influxdb/

### 7.2. Health và version

InfluxDB OSS 2.x có endpoint:

~~~bash
curl --request GET \
  "http://localhost:8086/health" \
  --header "Authorization: Token it_token_for_tests"
~~~

Health response có status, checks, message, version và commit tùy quyền caller. Với hardening/auth mode, response body có thể bị rút gọn cho caller không có operator permission. Test version nên dùng token có quyền phù hợp. https://docs.influxdata.com/influxdb/v2/api/health/

### 7.3. Ghi dữ liệu bằng v2 write API

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=it_org&bucket=it_bucket&precision=ns" \
  --header "Authorization: Token it_token_for_tests" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'temperature,site=plant-01,sensor=s-001 value=24.7,quality=1i 1735689600000000000'
~~~

API /api/v2/write yêu cầu org, bucket, precision và token; precision mặc định là nanoseconds nếu không chỉ định. Trong test, luôn truyền rõ precision để fixture không phụ thuộc default. https://docs.influxdata.com/influxdb/v2/write-data/developer-tools/api/

### 7.4. Query bằng Flux

Ví dụ query trong cùng time window:

~~~flux
from(bucket: "it_bucket")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-02T00:00:00Z,
    )
    |> filter(fn: (r) => r._measurement == "temperature")
    |> filter(fn: (r) => r._field == "value")
    |> filter(fn: (r) => r.site == "plant-01")
    |> sort(columns: ["_time"])
~~~

Assert số dòng, _time, _value, _field và tag. Flux range() dùng start inclusive và stop exclusive; dùng ranh giới cố định giúp test không phụ thuộc thời điểm hiện tại.

### 7.5. Tạo bucket riêng cho mỗi test

Testcontainers module mặc định có thể tạo bucket có retention vô hạn. Để tránh dữ liệu test cũ:
- Tạo bucket riêng cho test case nếu cần test retention hoặc schema riêng.
- Hoặc tạo bucket theo test class và measurement prefix duy nhất.
- Dọn dữ liệu sau test bằng API/CLI phù hợp.
- Không dùng một bucket chung cho các job CI chạy song song.

Retention vô hạn thuận tiện cho fixture timestamp cố định trong quá khứ, nhưng cần cleanup hoặc container ephemeral để tránh dữ liệu tích tụ.

## 8. Khởi động InfluxDB 3 Core trong integration test

### 8.1. Không giả định module Java InfluxDBContainer hỗ trợ v3

Testcontainers Java InfluxDB module hiện mô tả các ví dụ InfluxDB 1.x và 2.x. Với InfluxDB 3 Core, sử dụng GenericContainer hoặc Docker Compose và tự khai báo:
- Image patch tag.
- Command influxdb3 serve.
- Node ID.
- Object store.
- Auth mode.
- Exposed port.
- Readiness strategy.

Không truyền image v3 vào InfluxDBContainer rồi giả định module đã cấu hình đúng CLI, token và endpoint của v3.

### 8.2. GenericContainer cho test semantics không cần auth

Ví dụ dưới đây dùng in-memory object store để dữ liệu không tồn tại sau khi container dừng. --without-auth chỉ phù hợp cho container test cô lập, không phơi port ra mạng tin cậy thấp:

~~~java
@Testcontainers
class InfluxDB3CoreIT {

    @Container
    static final GenericContainer<?> influx =
        new GenericContainer<>(
            DockerImageName.parse("influxdb:3.12.3-core")
        )
        .withExposedPorts(8181)
        .withCommand(
            "influxdb3", "serve",
            "--node-id", "it-node",
            "--object-store", "memory",
            "--without-auth"
        )
        .waitingFor(
            Wait.forHttp("/ping")
                .forStatusCode(200)
        );

    @Test
    void startsPinnedCoreVersion() {
        String host = influx.getHost();
        Integer port = influx.getMappedPort(8181);

        // GET /ping, assert x-influxdb-version và x-influxdb-build.
        // Tạo database, write line protocol, query SQL và assert.
    }
}
~~~

--object-store memory giữ dữ liệu trong RAM và không persist khi server shutdown; phù hợp test nhanh, không phù hợp test restart/recovery. --without-auth tắt authentication cho mọi server action, vì vậy không dùng container này để kết luận auth/token production hoạt động đúng. InfluxData mô tả memory object store là lựa chọn cho testing/development. https://docs.influxdata.com/influxdb3/core/get-started/setup/ https://docs.influxdata.com/influxdb3/core/reference/config-options/

### 8.3. Kiểm tra version/build của Core

Sau khi readiness thành công:

~~~bash
curl --request GET \
  "http://localhost:8181/ping"
~~~

Assert:
- HTTP status 200.
- Header x-influxdb-version đúng patch version.
- Header x-influxdb-build là Core.
- JSON body có version và revision.

InfluxDB 3 yêu cầu GET cho /ping; HEAD trả 404. Khi auth được bật mặc định, request cần token có quyền ping. https://docs.influxdata.com/influxdb3/core/api/server-information/

### 8.4. Tạo database và ghi fixture

Tạo database qua CLI trong container:

~~~bash
influxdb3 create database itdb
~~~

Trong Testcontainers có thể dùng execInContainer để chạy lệnh này sau khi container sẵn sàng và xác nhận exit code bằng 0.

Ghi fixture qua v3 write API:

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=itdb&precision=nanosecond&accept_partial=false" \
  --header "Content-Type: text/plain" \
  --data-binary 'temperature,site=plant-01,sensor=s-001 value=24.7,quality=1i 1735689600000000000'
~~~

Đặt accept_partial=false để test nhận kết quả toàn batch: nếu một line không hợp lệ thì không ghi một phần batch. API v3 write_lp mặc định accept_partial=true, nghĩa là line hợp lệ có thể được ghi trong khi response vẫn báo lỗi partial write. Test cần cố định hành vi này để tránh assertion sai. https://docs.influxdata.com/influxdb3/core/api/write-data/

### 8.5. Query bằng SQL

Ví dụ query SQL qua HTTP:

~~~bash
curl --get \
  "http://localhost:8181/api/v3/query_sql" \
  --data-urlencode "db=itdb" \
  --data-urlencode "q=SELECT time, site, sensor, value FROM temperature WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-02T00:00:00Z' ORDER BY time"
~~~

Assert row count, column name, type, timestamp và giá trị. Nếu ứng dụng dùng InfluxQL thay vì SQL, chạy contract test bằng đúng endpoint/query language ứng dụng sử dụng. InfluxDB 3 Core hỗ trợ query bằng SQL và InfluxQL qua HTTP API. https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/

### 8.6. Test auth riêng

Để kiểm tra auth, chạy Core với preconfigured admin token file hoặc khởi tạo token sau khi server sẵn sàng:
- Tạo token test ngẫu nhiên, không dùng token thật.
- Cấp quyền tối thiểu cho database cần test.
- Gửi request không token và xác minh 401.
- Gửi token không đủ quyền và xác minh 403 khi endpoint trả trạng thái này.
- Gửi token đúng quyền và xác minh write/query thành công.
- Không bật --without-auth trong suite auth.

InfluxDB 3 Core hỗ trợ offline admin token file qua --admin-token-file, phù hợp automated deployment/CI. File token phải được bảo vệ; không commit secret vào repository. https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/preconfigured/

## 9. Thiết kế fixture xác định và có thể lặp lại

### 9.1. Không dùng timestamp hiện tại trong fixture

Nếu test ghi point không có timestamp, InfluxDB dùng thời gian hiện tại của server. Test sẽ phụ thuộc clock, timezone và thứ tự chạy. Hãy dùng timestamp cố định:

~~~text
temperature,site=plant-01,sensor=s-001 value=24.7,quality=1i 1735689600000000000
temperature,site=plant-01,sensor=s-002 value=25.1,quality=1i 1735689660000000000
temperature,site=plant-02,sensor=s-003 value=19.8,quality=0i 1735689720000000000
~~~

Các timestamp này tương ứng một khoảng thời gian xác định; test query theo UTC window chứa các point. Đồng bộ clock vẫn cần cho test các luồng nhận timestamp từ hệ thống thật.

### 9.2. Giữ fixture nhỏ nhưng có ý nghĩa

Một bộ fixture tốt có:
- Nhiều tag set để kiểm tra filter/group.
- Nhiều timestamp để kiểm tra ordering và time range.
- Field float, integer, boolean và string nếu ứng dụng dùng các kiểu này.
- Một measurement không có record trong một window để kiểm tra empty result.
- Một sample có tag value chứa ký tự cần escape nếu ứng dụng xử lý trường hợp đó.

Không dùng hàng triệu point trong integration test thông thường. Dataset lớn thuộc performance/load test riêng.

### 9.3. Precision phải nhất quán

Line protocol có timestamp Unix; API write nhận precision cụ thể. Nếu fixture là nanoseconds, đặt precision=ns hoặc precision=nanosecond theo API. Nếu test milliseconds, tạo timestamp milliseconds và đặt precision tương ứng.

InfluxDB 3 có bảng precision khác nhau cho API v1, v2 và v3:
- v1 /write: s, ms, u/µ, ns, ngoài ra hỗ trợ m, h.
- v2 /api/v2/write: s, ms, us, ns.
- v3 /api/v3/write_lp: second, millisecond, microsecond, nanosecond và auto.

Đừng gửi timestamp nanoseconds nhưng khai báo seconds; test phải bắt được lỗi lệch thời gian này. https://docs.influxdata.com/influxdb3/core/api/write-data/

### 9.4. Point identity và duplicate

Point được xác định bởi measurement, tag set và timestamp; khi ghi lại cùng key, field set có thể được merge/ghi đè theo semantics của engine. Do đó:
- Không chạy lại fixture có field values khác nhau trên cùng key nếu test không nhằm kiểm tra overwrite.
- Tạo timestamp khác nhau cho test case độc lập.
- Hoặc dùng database/bucket/measurement namespace riêng.
- Kiểm tra sample value sau retry, không chỉ kiểm tra count.

### 9.5. Không phụ thuộc thứ tự mặc định

Nếu assertion cần thứ tự:
- Sắp xếp kết quả ở query (ORDER BY time hoặc sort()).
- Hoặc sort trong test trước khi so sánh.
- Không giả định thứ tự response ổn định nếu query không chỉ định.

## 10. Bộ test contract nên có

### 10.1. Write/read round trip

1. Tạo database/bucket.
2. Ghi 2–3 point có timestamp cố định.
3. Chờ write hoàn tất.
4. Query cùng time window.
5. Assert measurement/table, tag, field, type và timestamp.

Đây là test nền tảng, phải chạy trên patch version mà ứng dụng triển khai.

### 10.2. Query filter và aggregate

Kiểm tra:
- Filter theo measurement/table.
- Filter theo tag.
- Filter theo field.
- Time range start inclusive/stop exclusive.
- Grouping theo tag.
- Aggregate min/max/mean/count.
- Empty result.
- Sort và limit.

Với v1/v2 TSM, COUNT(field) đếm field values. Với InfluxDB 3 SQL, COUNT(*) đếm rows. Không dùng cùng một expected count khi hai query đang đếm hai loại đơn vị khác nhau.

### 10.3. Type và schema

Ghi các kiểu field mà ứng dụng sử dụng:
- Float cho sensor readings.
- Integer cho counter.
- Boolean cho trạng thái.
- String cho mã lỗi hoặc label.

Kiểm tra type conflict, field thiếu, tag thiếu, tên case-sensitive và ký tự escape. Với InfluxDB 3, test cả tag/field naming và giới hạn schema mà ứng dụng có thể chạm tới.

### 10.4. Authentication và authorization

Ít nhất có các tình huống:
- Token hợp lệ có quyền ghi và đọc.
- Token chỉ read không thể write.
- Token chỉ write không thể query nếu policy không cấp read.
- Token sai/đã revoke bị từ chối.
- Database/bucket khác không truy cập được.

Không chỉ test happy path với operator/admin token. Ứng dụng production thường dùng token có quyền hẹp hơn.

### 10.5. Retention và lifecycle

Test cấu hình retention:
- Bucket/database được tạo với retention dự kiến.
- Metadata/API trả đúng retention.
- Point nằm ngoài retention không được coi là dữ liệu bền vĩnh viễn.
- Hành vi expire thực tế cần một test riêng có thời gian chờ hoặc cơ chế kiểm soát phù hợp.

Không đặt test mặc định chờ nhiều ngày để xác minh retention. Có thể kiểm tra cấu hình retention trong integration suite nhanh; chạy expiry behavior trong test suite chuyên biệt với retention ngắn và polling có timeout.

### 10.6. Error handling và retry

Kiểm tra:
- HTTP 400 khi line protocol sai.
- HTTP 401/403 khi auth sai.
- HTTP 413 nếu batch vượt giới hạn request.
- Timeout/connection reset.
- Retry có backoff.
- Không nhân đôi dữ liệu khi retry.
- Partial write behavior ở v3 nếu dùng accept_partial=true.
- All-or-nothing behavior khi dùng accept_partial=false.

Test retry cần xác minh dữ liệu cuối cùng, không chỉ assert rằng client đã gọi retry method.

## 11. Ví dụ JUnit 5 với Testcontainers

### 11.1. InfluxDB 2.x

Ví dụ khung test dùng container theo class. Các import client được lược bớt; dependency client phải pin riêng:

~~~java
@Testcontainers
class TemperatureRepositoryIT {

    @Container
    static final InfluxDBContainer<?> influx =
        new InfluxDBContainer<>(
            DockerImageName.parse("influxdb:2.7.12")
        )
        .withUsername("it_user")
        .withPassword("it_password")
        .withOrganization("it_org")
        .withBucket("it_bucket")
        .withAdminToken("it_token_for_tests");

    @Test
    void writesAndReadsTemperaturePoint() {
        String url = influx.getUrl();

        // Tạo client bằng URL, token, organization và bucket của container.
        // Ghi fixture có timestamp cố định.
        // Query đúng time range và assert tag/field/value.
    }
}
~~~

Đây là khung tích hợp; thêm client implementation và assertion theo repository của ứng dụng. Không thay 2.7.12 bằng latest hoặc tag 2 trong test baseline.

### 11.2. InfluxDB 3 Core

Ví dụ khung container cho v3:

~~~java
@Testcontainers
class InfluxDB3CoreIT {

    @Container
    static final GenericContainer<?> influx =
        new GenericContainer<>(
            DockerImageName.parse("influxdb:3.12.3-core")
        )
        .withExposedPorts(8181)
        .withCommand(
            "influxdb3", "serve",
            "--node-id", "it-node",
            "--object-store", "memory",
            "--without-auth"
        )
        .waitingFor(
            Wait.forHttp("/ping")
                .forStatusCode(200)
        );

    @Test
    void startsPinnedCoreVersion() {
        String host = influx.getHost();
        Integer port = influx.getMappedPort(8181);

        // GET /ping, assert x-influxdb-version và x-influxdb-build.
        // Tạo database, write line protocol, query SQL và assert.
    }
}
~~~

Test này cố ý dùng --without-auth để tập trung vào write/query semantics trong container ephemeral. Tạo một suite khác có admin token file để kiểm tra auth. Nếu cần kiểm tra restart/persistence, dùng file object store và thư mục tạm riêng thay cho memory object store.

## 12. Kiểm tra readiness và version bằng mã test

### 12.1. Pseudocode cho setup chung

~~~text
startContainer(imagePinned)
waitUntil(productSpecificReadinessEndpoint)
actualVersion = readServerVersion()
assert actualVersion == expectedVersion
createTestDatabaseOrBucket()
runIntegrationTests()
collectLogsIfFailure()
stopContainer()
~~~

Mỗi bước cần timeout rõ ràng. Không retry vô hạn; khi readiness timeout, lưu container logs để phân biệt image pull chậm, auth sai, cấu hình sai hay server crash.

### 12.2. Assert product/build, không chỉ major version

Ví dụ một server trả version 3.12.3 chưa đủ nếu test yêu cầu Core nhưng image thực tế là Enterprise. Kiểm tra cả:
- Version patch.
- Build/edition.
- Endpoint/port.
- Query language đang dùng.
- Storage mode nếu test phụ thuộc behavior đó.

### 12.3. Log khi setup fail

Khi startup hoặc version assertion fail, lưu:
- Docker image ref và digest.
- Server version/build header.
- Container logs.
- Testcontainers version.
- Client library version.
- Environment variables đã lọc secret.
- Health response và status code.
- OS/architecture và Docker engine version.

Không ghi token/password vào log hoặc artifact CI.

## 13. Kiểm thử Telegraf và pipeline ingest

### 13.1. Cố định version Telegraf

Nếu ứng dụng dùng Telegraf để thu thập metrics, pin Telegraf image/version riêng với InfluxDB. Test nên biết rõ:
- Input plugin.
- Processor/aggregator.
- Output plugin.
- Flush interval và batch size.
- Token/bucket/database.
- Timestamp precision.

### 13.2. Test luồng từ collector đến database

Một test system có thể:
1. Khởi động InfluxDB version cố định.
2. Khởi động Telegraf với file config test.
3. Gửi một metric đầu vào xác định.
4. Chờ flush.
5. Query InfluxDB.
6. Assert measurement, tag, field và timestamp.

Không chỉ kiểm tra Telegraf process đang running; điều đó không chứng minh output ghi thành công.

### 13.3. Tách test plugin khỏi test server

- Test processor/aggregator bằng fixture độc lập nếu có thể.
- Test output plugin với InfluxDB thật để xác minh auth, URL, bucket và protocol.
- Test end-to-end với toàn pipeline ở mức ít test hơn.
- Kiểm tra retry và dropped metrics khi InfluxDB tạm ngừng nhận request.

## 14. CI pipeline và khả năng tái lập

### 14.1. Ma trận version có chủ đích

Ví dụ ma trận:

| Job | InfluxDB image | Mục đích |
| --- | --- | --- |
| Baseline | influxdb:2.7.12 | Patch đang được production pin |
| Candidate | influxdb:2.7.12 và patch mới được phê duyệt | So sánh regression trước nâng cấp |
| Legacy compatibility | influxdb:1.13.2 | Chỉ khi ứng dụng còn hỗ trợ v1 |
| v3 contract | influxdb:3.12.3-core | Kiểm tra riêng client/query/API v3 |

Không cần chạy mọi major version trong mọi pull request. Chạy baseline ở PR; chạy matrix đầy đủ theo lịch hoặc khi thay đổi client/query/schema. Không tự động đổi baseline theo latest image.

### 14.2. Ví dụ pipeline logic

~~~yaml
jobs:
  integration:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run InfluxDB integration tests
        run: ./gradlew integrationTest
        env:
          INFLUXDB_IMAGE: influxdb:2.7.12
          TEST_PROFILE: influxdb-v2
~~~

Đây là minh họa cách truyền version pin vào test. Trong CI thực tế, cố định action/toolchain version theo policy repository, dùng image digest nếu cần reproducibility cao và không đưa credential thật vào job test.

### 14.3. Không hard-code host port

Hai job chạy song song có thể cùng muốn bind 8086. Dùng port ngẫu nhiên do Testcontainers cấp hoặc port mapping riêng cho từng Compose project. Ứng dụng test phải đọc endpoint runtime từ container, không assume localhost:8086.

### 14.4. Cleanup có ownership

Sau test:
- Đóng client connection.
- Dừng container.
- Xóa volume/Compose project do job tạo.
- Giữ log và report cần thiết.
- Không xóa volume dùng chung của developer hoặc job khác.

Testcontainers tự quản lý lifecycle khi test kết thúc đúng cách. Nếu test bị kill cứng hoặc CI runner bị mất, vẫn cần cơ chế dọn container/volume theo job label và chính sách runner.

### 14.5. Cache image mà không làm trôi version

Có thể cache image để giảm thời gian pull, nhưng cache key phải chứa version/digest. Không dùng cache key chỉ là influxdb hoặc latest; nếu không, test có thể chạy một image cũ nhưng report lại ghi version mới.

## 15. Compatibility test và nâng cấp có kiểm soát

### 15.1. Baseline và candidate

Giữ hai nhóm:
- **Baseline:** patch đang chạy ở production.
- **Candidate:** patch mới hoặc version dự kiến nâng cấp.

Chạy cùng fixture và cùng test contract trên hai nhóm. Lưu:
- Version/build.
- Request/response.
- Query result.
- Schema snapshot.
- Latency ở mức smoke test.
- Known differences đã được chấp thuận.

### 15.2. Không ép mọi thế hệ dùng cùng query

| Thế hệ | Write API thường dùng | Query language/API thường dùng |
| --- | --- | --- |
| InfluxDB 1.x | /write | InfluxQL qua /query |
| InfluxDB 2.x | /api/v2/write | Flux qua /api/v2/query; InfluxQL nếu cấu hình DBRP phù hợp |
| InfluxDB 3 Core | /api/v3/write_lp, /api/v2/write, /write compatibility | SQL/InfluxQL qua v3 query APIs |

Test contract phải khớp API/query language thực tế của ứng dụng. Flux test cho v2 không chứng minh SQL test cho v3 đúng; cần suite riêng hoặc adapter contract riêng.

### 15.3. Thay đổi behavior cần có test rõ ràng

Khi nâng patch hoặc major:
- So sánh field type handling.
- So sánh precision và time boundary.
- Kiểm tra auth/permission.
- Kiểm tra retention và downsampling.
- Kiểm tra query function/window behavior.
- Kiểm tra batch error/partial write.
- Kiểm tra client retry và timeout.
- Kiểm tra API response format mà code đang parse.

Không chấp nhận upgrade chỉ vì server start được và một query đơn giản trả dữ liệu.

## 16. Những lỗi khiến integration test flaky

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Test lúc pass lúc fail ngay startup | Chỉ chờ container running | Chờ readiness endpoint đúng version |
| Test query không thấy point vừa ghi | Async flush/visibility hoặc query window sai | Chờ write response, dùng timestamp cố định và time range chính xác |
| Test fail sau khi Docker image được cập nhật | Dùng latest hoặc minor tag | Pin patch tag và digest |
| v1 health check trả 204 nhưng test mong 200 | /ping mặc định trả 204 | Assert 204 hoặc dùng verbose=true |
| v2 trả 503 lúc startup | Health checks chưa pass | Chờ /health pass và ghi log khi timeout |
| v3 /ping trả 401 | Auth mặc định bật | Cấp token test hoặc dùng --without-auth chỉ cho suite không kiểm tra auth |
| v3 HEAD /ping trả 404 | Endpoint yêu cầu GET | Dùng GET |
| v3 write trả partial write | accept_partial=true mặc định | Đặt accept_partial=false cho test all-or-nothing |
| Query ra kết quả sai thời gian | Precision không khớp | Ghi rõ precision và assert timestamp |
| Test song song ghi đè nhau | Shared database/measurement/timestamp | Namespace riêng hoặc container riêng |
| Retention test không ổn định | Dựa vào thời gian chờ cố định | Poll với deadline, tách test cấu hình và test expiry |
| Token bị lộ trong artifact | Log full environment/request | Redact secrets trước khi lưu report |
| Test v3 chạy bằng container helper v2 | Dùng nhầm Testcontainers module | Dùng GenericContainer và v3 CLI/API |
| CI hết disk | Volume/cache/container tồn dư | Cleanup theo job ownership và giới hạn cache |
| Test query order fail ngẫu nhiên | Không chỉ định sort | ORDER BY time hoặc sort result trong assertion |

## 17. Bài lab: kiểm tra write/query trên InfluxDB OSS 2.x cố định

### 17.1. Mục tiêu

- Khởi động influxdb:2.7.12.
- Tạo organization, bucket và token test.
- Ghi hai point với timestamp cố định.
- Query bằng Flux.
- Xác minh version và dữ liệu.

### 17.2. Khởi động container

Dùng Testcontainers Java module hoặc Compose theo mục 4 và 7. Chờ /health trả 200 và status pass. Đọc version, assert 2.7.12.

### 17.3. Ghi fixture

~~~text
temperature,site=plant-01,sensor=s-001 value=24.7,quality=1i 1735689600000000000
temperature,site=plant-01,sensor=s-002 value=25.1,quality=1i 1735689660000000000
~~~

Gửi hai dòng trong một write request với precision=ns.

### 17.4. Query và assert

Flux query:

~~~flux
from(bucket: "it_bucket")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-02T00:00:00Z,
    )
    |> filter(fn: (r) => r._measurement == "temperature")
    |> filter(fn: (r) => r._field == "value")
    |> filter(fn: (r) => r.site == "plant-01")
    |> sort(columns: ["_time"])
~~~

Expected:
- Hai record.
- Sensor lần lượt s-001, s-002.
- Value lần lượt 24.7, 25.1.
- Timestamp đúng fixture.
- Không có record ngoài time window.

### 17.5. Negative test

- Dùng token sai và xác minh unauthorized.
- Ghi field type không hợp lệ và xác minh error.
- Query bucket không tồn tại và xác minh behavior API.
- Gửi timestamp sai precision trong một test riêng và chứng minh assertion phát hiện lệch thời gian.

## 18. Bài lab: kiểm tra InfluxDB 3 Core

### 18.1. Mục tiêu

- Khởi động influxdb:3.12.3-core bằng GenericContainer.
- Dùng memory object store và auth-disabled mode cho suite semantics.
- Chờ GET /ping.
- Assert version/build.
- Tạo database, write line protocol và query SQL.

### 18.2. Tạo database

~~~bash
influxdb3 create database it_db
~~~

Xác minh lệnh exit code thành công. Trong suite auth, tạo database bằng token admin được cấp qua secret/token file thay vì --without-auth.

### 18.3. Write

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=it_db&precision=nanosecond&accept_partial=false" \
  --header "Content-Type: text/plain" \
  --data-binary 'temperature,site=plant-01,sensor=s-001 value=24.7 1735689600000000000'
~~~

Assert status 204. Với dữ liệu không hợp lệ, assert batch bị từ chối khi accept_partial=false.

### 18.4. Query SQL

~~~bash
curl --get \
  "http://localhost:8181/api/v3/query_sql" \
  --data-urlencode "db=it_db" \
  --data-urlencode "q=SELECT time, site, sensor, value FROM temperature WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-02T00:00:00Z' ORDER BY time"
~~~

Assert một row, đúng sensor, value và timestamp. Sau đó chạy suite auth riêng bằng preconfigured admin token để xác minh 401 khi thiếu token và thành công khi token đúng.

## 19. Checklist nghiệm thu integration test

### Version và environment

- [ ] Chốt product/edition/patch version.
- [ ] Image dùng patch tag cố định.
- [ ] Digest được lưu nếu yêu cầu reproducibility cao.
- [ ] Client, driver, Testcontainers, Telegraf và runtime được pin.
- [ ] CI architecture/platform đã được xác định.
- [ ] Runtime version/build được assert sau startup.

### Lifecycle và isolation

- [ ] Container có lifecycle rõ ràng.
- [ ] Readiness dùng endpoint đúng thế hệ.
- [ ] Port mapping động hoặc project-specific.
- [ ] Database/bucket riêng cho test.
- [ ] Fixture không phụ thuộc thời gian hiện tại.
- [ ] Test song song không ghi đè cùng point key.
- [ ] Container/volume được cleanup theo ownership.

### Data contract

- [ ] Write round trip thành công.
- [ ] Measurement/table, tag, field và type đúng.
- [ ] Timestamp precision đúng.
- [ ] Query filter và time window đúng.
- [ ] Aggregate/count semantics đúng với engine.
- [ ] Schema conflict và partial write được kiểm tra.
- [ ] Retention được kiểm tra ở cấp cấu hình và expiry test riêng.

### Security và CI

- [ ] Token chỉ dùng trong test.
- [ ] Auth success/failure được kiểm tra.
- [ ] Log/artifact không chứa secret.
- [ ] Image cache có version/digest trong key.
- [ ] CI lưu logs và version metadata khi fail.
- [ ] Baseline và candidate upgrade chạy riêng.
- [ ] Test report ghi rõ product, patch và client version.

## 20. Bài tập tự kiểm tra

### Bài 1 — Version pinning

Vì sao influxdb:latest không phù hợp cho integration test?

**Đáp án:** Tag có thể đổi nội dung hoặc major generation. Trong năm 2026, tag latest của InfluxDB Docker chuyển sang InfluxDB 3 Core; test có thể đổi product mà không sửa code.

### Bài 2 — Patch tag và digest

Patch tag khác digest ở điểm nào?

**Đáp án:** Patch tag dễ đọc và xác định release; digest định danh chính xác image manifest/content đã pull. Với CI cần tái lập cao, lưu digest cùng patch label.

### Bài 3 — Readiness

Vì sao container.isRunning() chưa đủ?

**Đáp án:** Process container có thể chạy trong khi InfluxDB chưa hoàn tất initialization hoặc chưa sẵn sàng nhận query/write. Cần chờ endpoint readiness phù hợp.

### Bài 4 — InfluxDB 1.x

GET /ping mặc định trả mã nào?

**Đáp án:** 204 No Content; dùng verbose=true để nhận 200.

### Bài 5 — InfluxDB 2.x

Endpoint nào kiểm tra health/readiness của OSS v2?

**Đáp án:** GET /health, trả JSON status/checks và version khi caller có quyền phù hợp.

### Bài 6 — InfluxDB 3 Core

Vì sao test /ping bằng HEAD không đúng?

**Đáp án:** InfluxDB 3 /ping yêu cầu GET; HEAD trả 404.

### Bài 7 — Testcontainers

Module Testcontainers Java InfluxDB hiện có ví dụ cho thế hệ nào?

**Đáp án:** InfluxDB 1.x và 2.x. Với InfluxDB 3 Core, dùng GenericContainer hoặc Compose và tự cấu hình CLI/readiness.

### Bài 8 — Fixture

Vì sao nên dùng timestamp cố định?

**Đáp án:** Để test không phụ thuộc clock, timezone, độ trễ ingest hoặc thời điểm chạy.

### Bài 9 — Precision

Fixture chứa timestamp nanoseconds nhưng request khai báo milliseconds sẽ gây rủi ro gì?

**Đáp án:** Server diễn giải timestamp sai theo đơn vị, khiến dữ liệu rơi vào thời điểm khác xa dự kiến.

### Bài 10 — Partial write v3

Vì sao test batch invalid nên đặt accept_partial=false?

**Đáp án:** API v3 write_lp mặc định cho phép ghi các line hợp lệ và trả partial-write error. Đặt false giúp test xác minh toàn batch bị từ chối.

### Bài 11 — Isolation

Vì sao hai test chạy song song không nên dùng chung measurement/tag/timestamp?

**Đáp án:** Cùng point key có thể merge/ghi đè field; test có thể đọc dữ liệu của test khác hoặc tạo kết quả không xác định.

### Bài 12 — Compatibility

Một query Flux chạy thành công trên InfluxDB 2.x có chứng minh ứng dụng tương thích với InfluxDB 3 Core không?

**Đáp án:** Không. V3 dùng SQL/InfluxQL và API/query behavior khác; phải có contract test riêng cho target v3.

## 21. Ghi nhớ

- Integration test phải chạy InfluxDB thật với version được pin, không dựa vào mock để xác minh parser, API, auth hoặc query engine.
- Pin patch tag; dùng digest nếu cần xác định chính xác image content.
- Không dùng latest; Docker tag này đã chuyển sang InfluxDB 3 Core trong năm 2026.
- Testcontainers Java InfluxDB module có ví dụ cho v1/v2; v3 Core cần GenericContainer hoặc Compose.
- Readiness khác nhau theo thế hệ: v1 /ping, v2 /health, v3 /health hoặc GET /ping có auth phù hợp.
- Xác minh version/build từ server sau startup, không chỉ tin image tag.
- Dùng fixture nhỏ, timestamp cố định, precision rõ và database/bucket riêng.
- Test write/query/type/auth/retention/schema/partial-write theo API và engine đích.
- InfluxDB 1.x dùng InfluxQL, v2 thường dùng Flux, v3 Core dùng SQL/InfluxQL; không dùng một query suite cho mọi thế hệ.
- Cô lập container, port, volume và dữ liệu để CI chạy song song ổn định.
- Giữ baseline patch và candidate upgrade tách biệt; mọi thay đổi version cần review và chạy regression.

## Tài liệu tham khảo chính thức

1. [InfluxDB 1 OSS — Run InfluxDB using Docker, patch image tags](https://docs.influxdata.com/influxdb/v1/introduction/install/docker/)
2. [InfluxDB OSS v2 — Install and run using Docker Compose](https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/)
3. [InfluxDB 3 Core — Install, pin a version-specific Docker tag](https://docs.influxdata.com/influxdb3/core/install/)
4. [InfluxDB 3 Core — Set up Core with Docker, memory object store and auth](https://docs.influxdata.com/influxdb3/core/get-started/setup/)
5. [InfluxDB Docker image latest tag change notice](https://docs.influxdata.com/influxdb/v2/tags/upgrade/)
6. [Testcontainers for Java — InfluxDB module for v1.x and v2.x](https://java.testcontainers.org/modules/databases/influxdb/)
7. [Testcontainers for Java — Database containers and isolation](https://java.testcontainers.org/modules/databases/)
8. [InfluxDB 1 OSS — /ping system information](https://docs.influxdata.com/influxdb/v1/api/system-information/)
9. [InfluxDB OSS v2 — /health API](https://docs.influxdata.com/influxdb/v2/api/health/)
10. [InfluxDB 3 Core — Server information, /health and /ping](https://docs.influxdata.com/influxdb3/core/api/server-information/)
11. [InfluxData Platform — Identify product and version from HTTP headers](https://docs.influxdata.com/platform/identify-version/)
12. [InfluxDB OSS v2 — Write data with the API](https://docs.influxdata.com/influxdb/v2/write-data/developer-tools/api/)
13. [InfluxDB 3 Core — Write data and timestamp precision across APIs](https://docs.influxdata.com/influxdb3/core/api/write-data/)
14. [InfluxDB 3 Core — Execute SQL and InfluxQL queries](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/)
15. [InfluxDB 3 Core — Preconfigured admin token for CI/CD](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/preconfigured/)
16. [InfluxDB 3 Core — Create a database](https://docs.influxdata.com/influxdb3/core/admin/databases/create/)
17. [Docker Compose — Service health checks and dependency readiness](https://docs.docker.com/compose/gettingstarted/)

*Các patch version trong ví dụ là giá trị minh họa được đối chiếu với tài liệu chính thức tại thời điểm biên soạn. Khi áp dụng vào dự án, chọn patch version đúng với production contract và pin digest theo registry thực tế. InfluxDB 3 Core test dùng memory object store và --without-auth chỉ để minh họa test semantics cô lập; suite kiểm tra auth/persistence phải cấu hình riêng. Bài chưa qua vòng Content QA chuyên môn STEP 6 NEW.*
