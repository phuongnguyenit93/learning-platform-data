# Lộ trình học, kiến thức nền và môi trường thực hành Redis

Redis là hệ thống dữ liệu **khóa–giá trị (key–value)** xử lý dữ liệu làm việc chủ yếu trong bộ nhớ. Điểm khác biệt của Redis không chỉ nằm ở thao tác đọc/ghi nhanh mà còn ở các cấu trúc **String, Hash, Set, Sorted Set, Streams**, khả năng đặt **TTL**, thực hiện một số phép toán nguyên tử, lưu bền bằng RDB/AOF và triển khai replication hoặc clustering.

Bài học thuộc chương **Tổng quan Redis**, trong mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Mục tiêu là chuẩn bị nền tảng và môi trường thực hành để người học có thể đi từ các lệnh đầu tiên đến thiết kế cache, xử lý đồng thời, kết nối từ Java và chẩn đoán hiệu năng. Bạn không cần biết toàn bộ Redis trước khi bắt đầu, nhưng cần xác định một mục tiêu cho từng giai đoạn và có cách kiểm tra kết quả trực tiếp.

## 1. Sau lộ trình này, bạn cần làm được gì?

Một người học hoàn thành các phần cốt lõi có thể:

1. Giải thích Redis nằm ở đâu trong kiến trúc ứng dụng và phân biệt dữ liệu **cache có thể tái tạo** với dữ liệu nghiệp vụ phải lưu bền.
2. Kết nối Redis bằng `redis-cli`; tạo, đọc, sửa, xóa khóa; giải thích kết quả của `TYPE`, `EXISTS`, `TTL`.
3. Chọn String, Hash, List, Set, Sorted Set hoặc Stream cho một yêu cầu cụ thể và dùng đúng lệnh tương ứng.
4. Thiết kế tên khóa, TTL, cache-aside và chiến lược vô hiệu hóa cache khi dữ liệu nguồn thay đổi.
5. Nhận biết race condition, dùng lệnh nguyên tử, `MULTI`/`EXEC`, `WATCH` hoặc script khi phù hợp; phân biệt chúng với giao dịch SQL.
6. Mô tả đánh đổi giữa RDB, AOF, replication, Sentinel và Redis Cluster; không nhầm replication với bảo đảm không mất dữ liệu.
7. Gọi Redis từ một ứng dụng Java bằng Jedis/Lettuce/Spring Data Redis, có timeout và cách xử lý cache miss/lỗi kết nối.
8. Thu thập tín hiệu vận hành cơ bản: độ trễ, tỷ lệ cache hit, số khóa, bộ nhớ, eviction, slow commands và kết nối.

Các mục tiêu này đi cùng một nguyên tắc: **luôn có dữ liệu thử, thao tác thực tế và đầu ra kiểm chứng được**. Ghi nhớ tên lệnh mà không hiểu tác dụng và tình huống lỗi chưa đủ để sử dụng Redis trong hệ thống thật.

## 2. Những kiến thức nền cần có

| Kiến thức | Mức cần biết trước | Vì sao cần khi học Redis? | Tự kiểm tra nhanh |
| --- | --- | --- | --- |
| Client–server, IP, port, TCP | Cơ bản | Ứng dụng kết nối Redis qua mạng, có thể gặp timeout hoặc connection refused | Giải thích `127.0.0.1:6379` có ý nghĩa gì |
| Key–value, kiểu dữ liệu, JSON | Cơ bản | Redis truy cập theo khóa; String có thể chứa JSON nhưng Redis không tự hiểu mọi thuộc tính của chuỗi JSON | Phân biệt một khóa String chứa JSON với Hash |
| Thao tác CRUD và nguồn dữ liệu chính | Cơ bản | Cần biết dữ liệu nào có thể nạp lại khi cache miss | Nêu ví dụ cache thông tin sản phẩm |
| Bộ nhớ RAM, đĩa, tiến trình | Cơ bản | Redis dùng RAM; persistence ghi xuống đĩa và không bảo đảm giống nhau ở mọi cấu hình | Giải thích vì sao cache có thể biến mất |
| Đồng thời và thao tác nguyên tử | Nên biết | Nhiều request cùng cập nhật bộ đếm hoặc cùng nạp cache | Nhận biết vấn đề của `GET` rồi `SET` để tăng số |
| Độ phức tạp thuật toán | Nên biết | Lệnh có thể xử lý một phần tử hoặc duyệt tập rất lớn | Phân biệt thao tác `O(1)` và `O(N)` ở mức khái niệm |
| Java, Maven/Gradle, ngoại lệ | Cần khi đến phần Java client | Khởi tạo client, quản lý kết nối, chuyển đổi dữ liệu | Chạy chương trình Java gọi một dịch vụ qua mạng |
| Docker và terminal | Có thể học song song | Dựng một Redis riêng, xóa và tạo lại môi trường thực hành | Chạy `docker --version` và xem container |

Nếu chưa có nền tảng Java, vẫn có thể học toàn bộ phần lệnh Redis bằng CLI trước. Nếu chưa biết Docker, chỉ cần hiểu image là mẫu tạo container, container là tiến trình được cô lập và cổng `-p` giúp máy của bạn kết nối tới dịch vụ bên trong.

### Những khái niệm nên phân biệt từ đầu

- **Key** là tên định danh; **value** là dữ liệu nằm dưới tên đó. Mỗi khóa có một kiểu Redis tại một thời điểm.
- **TTL (time to live)** là thời gian còn lại trước khi khóa hết hạn; **eviction** là loại dữ liệu do chính sách bộ nhớ; hai cơ chế có nguyên nhân khác nhau.
- **Persistence** liên quan khả năng phục hồi sau khởi động lại; **replication** chuyển dữ liệu từ primary sang replica và có thể có độ trễ.
- **Tính nguyên tử của một lệnh** không tự động khiến một chuỗi nhiều lệnh của ứng dụng trở thành một giao dịch nguyên tử.
- **Cache** là bản sao phục vụ truy cập nhanh. Nếu Redis chỉ là cache, hệ thống phải có hành vi hợp lý khi khóa không tồn tại hoặc Redis không sẵn sàng.

## 3. Lộ trình học theo năng lực

Thời lượng phụ thuộc nền tảng và mức độ thực hành. Có thể dành một hoặc vài buổi cho mỗi giai đoạn; chỉ chuyển giai đoạn khi kiểm tra được đầu ra.

| Giai đoạn | Chủ đề | Điều cần thực hành | Tiêu chí hoàn thành |
| --- | --- | --- | --- |
| **0. Tổng quan** | Redis giải quyết vấn đề gì; so sánh cache và database | Vẽ đường đi `Client → API → Redis → Database` | Giải thích khi nào không nên dùng Redis làm nguồn dữ liệu duy nhất |
| **1. Kết nối và khóa** | `redis-cli`, `PING`, `SET`, `GET`, `DEL`, `TYPE`, `TTL` | Tạo khóa tên `lab:*` và cho một khóa tự hết hạn | Dự đoán được kết quả khi khóa tồn tại, hết hạn hoặc sai kiểu |
| **2. Cấu trúc dữ liệu** | String, Hash, List, Set, Sorted Set, Streams | Làm bộ đếm, hồ sơ học viên, tập thành viên, leaderboard và nhật ký sự kiện | Chọn kiểu phù hợp mà không phải tuần tự hóa mọi thứ vào JSON |
| **3. Thiết kế dữ liệu** | Quy ước tên khóa, cardinality, hot key, TTL, memory | Thiết kế khóa của một hệ thống khóa học | Chỉ rõ khóa nào có TTL và khóa nào cần lưu lâu |
| **4. Cache** | Cache-aside, cache hit/miss, invalidation, stampede | Đặt Redis giữa Java API và database giả lập hoặc thật | Mô tả đường đi khi cache trống, cũ hoặc Redis lỗi |
| **5. Đồng thời** | `INCR`, `MULTI`/`EXEC`, `WATCH`, script/function | Mô phỏng nhiều yêu cầu tăng chung bộ đếm hoặc giới hạn tần suất | Chỉ ra thao tác nào nguyên tử và thao tác nào có race |
| **6. Lưu bền và HA** | RDB, AOF, replica, Sentinel, Cluster | Khởi động lại Redis, kiểm tra dữ liệu; vẽ sơ đồ failover | Nêu nguy cơ mất dữ liệu khi primary hỏng trước khi replica bắt kịp |
| **7. Java client** | Jedis/Lettuce, Spring Data Redis, serialize, connection pool | Viết ứng dụng Java tăng bộ đếm và cache thông tin | Ứng dụng xử lý được cache miss và timeout theo chính sách |
| **8. Vận hành** | `INFO`, `SLOWLOG`, latency, bộ nhớ, eviction, bảo mật | Quan sát số liệu dưới một workload thử nhỏ | Nêu được ít nhất ba nguyên nhân khiến độ trễ Redis tăng |

Đây là thứ tự được khuyến nghị vì các bước sau dựa vào cách hiểu ở bước trước: muốn thiết kế cache cần biết TTL; muốn xử lý race condition cần biết ranh giới giữa các lệnh; muốn học Cluster cần hiểu khóa và các thao tác nhiều khóa.

## 4. Chuẩn bị môi trường thực hành

### 4.1. Thành phần tối thiểu

Bạn cần một máy có terminal (PowerShell, Bash hoặc tương đương), Docker Engine/Docker Desktop đang chạy và khả năng tải image từ registry. Khoảng vài trăm MB RAM thường đủ cho các lệnh cơ bản, nhưng nên có thêm dung lượng cho Docker và các công cụ Java. Không cần triển khai nhiều node ở giai đoạn đầu.

Ví dụ dưới đây sử dụng image `redis:7.4` để thực hành các lệnh Redis cơ bản trên một phiên bản xác định. Có thể thay bằng phiên bản Redis được dự án hỗ trợ sau khi kiểm tra tương thích lệnh. Cổng host được ánh xạ vào **127.0.0.1** để tránh cố ý công khai Redis thử nghiệm ra mạng.

Mở terminal trên máy của bạn:

```bash
docker --version
docker pull redis:7.4
docker run --name redis-lab --rm -d -p 127.0.0.1:6379:6379 redis:7.4
docker exec redis-lab redis-cli PING
```

Kết quả của lệnh cuối nên là:

```text
PONG
```

Vào giao diện Redis CLI tương tác:

```bash
docker exec -it redis-lab redis-cli
```

Khi thấy dấu nhắc của `redis-cli`, bạn có thể nhập lần lượt các lệnh ở phần sau; dùng `exit` để rời CLI. Nếu đã cài `redis-cli` trên host, có thể kết nối trực tiếp bằng `redis-cli -h 127.0.0.1 -p 6379`. Redis trong lab này không cấu hình mật khẩu vì chỉ phục vụ môi trường thử nghiệm cục bộ; không sử dụng cấu hình đó khi triển khai trên máy chủ có thể truy cập từ mạng.

### 4.2. Bài thực hành đầu tiên: thao tác đủ năm nhóm dữ liệu

Trong **phiên tương tác `redis-cli`** vừa mở, nhập:

```text
# String với thời gian hết hạn
SET lab:course:42:title "Redis Basics" EX 120
GET lab:course:42:title
TTL lab:course:42:title
TYPE lab:course:42:title

# Counter: tăng giá trị trên server
SET lab:course:42:views 0
INCR lab:course:42:views
INCR lab:course:42:views
GET lab:course:42:views

# Hash: nhiều field dưới một khóa
HSET lab:student:7 name "Lan" level "beginner"
HGET lab:student:7 name
HGETALL lab:student:7

# Set: phần tử là duy nhất
SADD lab:course:42:students student:7 student:8 student:7
SCARD lab:course:42:students
SISMEMBER lab:course:42:students student:7

# Sorted Set: mỗi member có score
ZADD lab:course:42:ranking 95 student:7 87 student:8
ZREVRANGE lab:course:42:ranking 0 -1 WITHSCORES

# Stream: ghi sự kiện có ID được Redis tạo
XADD lab:events * type enroll courseId 42 studentId 7
XRANGE lab:events - + COUNT 10
```

**Các quan sát cần ghi lại:**

- Hai lần `INCR` sau khi đặt giá trị 0 cho kết quả cuối là `2`. Redis tự tăng giá trị nguyên mà ứng dụng không phải `GET`, cộng rồi `SET`.
- `SCARD` trả về `2` vì Set không lưu bản sao thứ hai của `student:7`.
- `ZREVRANGE ... WITHSCORES` trả về `student:7` trước `student:8` do điểm 95 lớn hơn 87.
- `XADD` sinh ID của bản ghi; `XRANGE` cho phép đọc lại bản ghi trong Stream.
- `TTL` có thể giảm dần về 0 rồi khóa biến mất. `TTL = -2` nghĩa là khóa không tồn tại; `TTL = -1` nghĩa là khóa còn tồn tại nhưng không có hạn hết hạn.

Các dòng mở đầu bằng `#` chỉ là chú thích giải thích ví dụ; **không nhập các dòng đó vào Redis CLI**. Nếu chạy từng câu lệnh qua shell bằng `docker exec redis-lab redis-cli ...`, hãy bỏ dòng chú thích và lưu ý ký tự đặc biệt như `*` có thể được shell xử lý khác nhau.

### 4.3. Kiểm tra và dọn dữ liệu thực hành

Redis là kho khóa phẳng; dấu `:` trong `lab:course:42:title` chỉ là **quy ước đặt tên**, không tạo thư mục. Để tìm khóa theo tiền tố mà không quét chặn toàn bộ dữ liệu bằng `KEYS *` trên môi trường lớn, dùng:

```text
SCAN 0 MATCH lab:* COUNT 20
EXISTS lab:course:42:views
DEL lab:course:42:views
EXISTS lab:course:42:views
```

`SCAN` trả về con trỏ và một nhóm khóa; phải tiếp tục với con trỏ được trả về cho đến khi con trỏ quay lại `0` nếu muốn duyệt hết. `COUNT` chỉ là gợi ý cho số phần tử trả về, không phải bảo đảm đúng 20 khóa. Khi dọn lab, chỉ xóa những khóa đã tạo; tránh dùng `FLUSHALL` trên bất kỳ Redis chia sẻ nào.

## 5. Bài thực hành tiếp theo: vòng đời cache

Hãy giả định một ứng dụng học tập trả thông tin khóa học có ID 42. Database giữ tên khóa học và học phí; Redis chỉ giữ bản sao để đọc nhanh:

```mermaid
flowchart LR
    C[Client] --> A[Java API]
    A -->|GET cache:course:42| R[(Redis)]
    R -->|Cache hit| A
    A -->|Cache miss: truy vấn| D[(Database)]
    D -->|Giá trị nguồn| A
    A -->|SET với TTL| R
```

Mẫu **cache-aside** được mô tả bằng mã giả:

```text
getCourse(42):
    cached = redis.GET("cache:course:42")
    if cached exists:
        return deserialize(cached)

    course = database.findById(42)
    if course exists:
        redis.SET("cache:course:42", serialize(course), EX=300)
    return course

updateCourse(42, newData):
    database.update(42, newData)
    redis.DEL("cache:course:42")
```

Hãy tự kiểm tra bốn tình huống: lượt gọi đầu là **cache miss**, lượt thứ hai là **cache hit**, sau TTL sẽ cần nạp lại, còn sau khi cập nhật dữ liệu nguồn phải vô hiệu hóa bản cache cũ. Mã giả giúp hiểu luồng xử lý nhưng chưa giải quyết mọi trường hợp cạnh tranh: nhiều request có thể cùng nạp một khóa vừa hết hạn (*cache stampede*), hoặc request cũ có thể ghi cache sau khi một request khác đã xóa cache. Khi triển khai thật, cần timeout, chiến lược xử lý khi Redis lỗi và cơ chế kiểm soát nhất quán phù hợp với nghiệp vụ.

## 6. Kết nối Redis từ Java ở mức nhập môn

Sau khi quen với CLI, hãy chuyển một thao tác sang Java. Ví dụ sau dùng **Jedis**, một Redis client cho Java. Trước tiên thêm dependency `redis.clients:jedis` với phiên bản tương thích với Java và hệ thống build đang sử dụng. Mã minh họa sau cần Redis lab đang chạy tại `127.0.0.1:6379`:

```java
import redis.clients.jedis.JedisPooled;

public class RedisFirstClient {
    public static void main(String[] args) {
        try (JedisPooled redis = new JedisPooled("127.0.0.1", 6379)) {
            System.out.println(redis.ping()); // PONG

            String key = "lab:java:article:42:views";
            long count = redis.incr(key);
            System.out.println("Views: " + count);
        }
    }
}
```

Trong chương trình chạy một lần, `try-with-resources` giúp đóng tài nguyên client sau khi dùng. Trong dịch vụ Java xử lý nhiều request, nên dùng client/pool được cấu hình và quản lý theo vòng đời ứng dụng, đặt timeout, giới hạn kết nối và chuẩn hóa cách serialize dữ liệu. Nếu dùng Spring Boot, `Spring Data Redis` với `StringRedisTemplate` là một lựa chọn; nếu ưu tiên client trực tiếp có thể cân nhắc Jedis hoặc Lettuce.

Bài tập mở rộng: thêm hàm `getCourse` theo cache-aside, giả lập database bằng một `Map` trong Java, sau đó thay bằng truy vấn database nếu có sẵn môi trường. Kiểm tra trường hợp Redis tạm ngừng: API nên phản hồi thế nào khi chỉ cache bị lỗi nhưng nguồn dữ liệu chính vẫn truy cập được?

## 7. Thực hành lưu bền: điều gì xảy ra sau restart?

Redis có thể dùng snapshot **RDB**, nhật ký thao tác **AOF**, kết hợp cả hai hoặc không bật persistence tùy cấu hình. Để quan sát AOF trên lab, trước hết thoát Redis CLI, rồi chạy trên **terminal của máy host**:

```bash
docker stop redis-lab
docker volume create redis-lab-data
docker run --name redis-lab --rm -d -p 127.0.0.1:6379:6379 -v redis-lab-data:/data redis:7.4 redis-server --appendonly yes
docker exec redis-lab redis-cli SET lab:durable:message keep-me
docker exec redis-lab redis-cli GET lab:durable:message
docker stop redis-lab
docker run --name redis-lab --rm -d -p 127.0.0.1:6379:6379 -v redis-lab-data:/data redis:7.4 redis-server --appendonly yes
docker exec redis-lab redis-cli GET lab:durable:message
```

Lần đọc cuối dự kiến trả về `keep-me`: Redis đã ghi dữ liệu AOF vào đường dẫn nằm trong **Docker named volume**, và container mới dùng lại volume đó. Việc dùng volume quan trọng vì filesystem tạm của container có thể bị xóa khi container được gỡ bỏ. Sau khi thử xong, có thể chạy `docker stop redis-lab`; nếu muốn xóa cả dữ liệu lab, chỉ khi không còn cần đến chúng mới chạy `docker volume rm redis-lab-data`.

Thử nghiệm **restart sạch** không chứng minh rằng không thể mất dữ liệu khi mất điện đột ngột. Mức độ an toàn còn phụ thuộc chính sách `appendfsync`, filesystem, replication, cách xác nhận ghi và chiến lược backup/recovery. Tương tự, replica có thể nhận dữ liệu chậm hơn primary; Sentinel giúp giám sát/failover còn Redis Cluster phân vùng khóa qua hash slot. Các nội dung này nên được thực hành chuyên sâu sau khi hiểu lệnh và TTL.

## 8. Cách kiểm tra và chẩn đoán môi trường lab

| Triệu chứng | Kiểm tra trước | Hướng xử lý |
| --- | --- | --- |
| `docker` không chạy | `docker --version`, trạng thái Docker Desktop/Engine | Khởi động Docker Engine hoặc cài Docker theo hệ điều hành |
| Không thể tạo container vì cổng 6379 đã được dùng | Container đang chạy; ứng dụng khác chiếm cổng host | Dừng phiên Redis lab cũ hoặc ánh xạ sang cổng host khác như `127.0.0.1:6380:6379` |
| `Connection refused` từ Java hoặc CLI | `docker ps`, `docker exec redis-lab redis-cli PING` | Kiểm tra Redis đang chạy và host/port kết nối đúng |
| Lệnh báo `WRONGTYPE` | `TYPE ten-khoa` | Dùng lệnh đúng với kiểu khóa hiện có hoặc sửa tên khóa |
| `GET` trả nil hoặc `TTL` trả -2 | `EXISTS`, `TTL`, quá trình xóa/expire | Phân biệt cache miss hợp lệ với lỗi chương trình |
| Sau khi tạo lại container không còn dữ liệu | Cấu hình AOF/RDB và việc gắn volume `/data` | Kiểm tra persistence đã bật và volume có được tái sử dụng hay không |
| Ứng dụng phản hồi chậm | `INFO memory`, `INFO stats`, `SLOWLOG GET 10` | Kiểm tra bộ nhớ, eviction, lệnh chậm, khóa nóng và mạng trước khi kết luận |

Các lệnh `INFO` và `SLOWLOG` có thể thực hiện bằng `docker exec redis-lab redis-cli INFO memory` hoặc ngay trong CLI. `SLOWLOG` ghi nhận những lệnh vượt ngưỡng chậm được cấu hình, không đo toàn bộ thời gian truyền mạng. Khi benchmark, cần quan sát cả độ trễ p95/p99, lưu lượng, cache-hit ratio và tác động của cache miss; không đánh giá hệ thống chỉ từ một con số “requests/second”.

## 9. Bài tập tổng hợp: thiết kế Redis cho nền tảng học trực tuyến

Để nối các chủ đề thành một bài thực hành có thể review, hãy thiết kế dịch vụ quản lý khóa học với những yêu cầu:

| Nghiệp vụ | Gợi ý cấu trúc Redis | Bằng chứng cần thu được |
| --- | --- | --- |
| Lấy thông tin khóa học thường được xem | String chứa dữ liệu serialize và TTL | Log hai request cho thấy cache miss rồi cache hit |
| Đếm lượt xem khóa học | String số nguyên, `INCR` | Gửi nhiều request; bộ đếm tăng đúng số lần |
| Biết học viên đã tham gia khóa học chưa | Set, `SADD`, `SISMEMBER` | Thêm trùng không làm tăng số phần tử |
| Bảng xếp hạng điểm học viên | Sorted Set, `ZADD`, `ZREVRANGE` | Cập nhật điểm làm thay đổi thứ hạng |
| Nhật ký sự kiện bắt đầu học | Stream, `XADD`, `XRANGE` | Đọc lại ID và dữ liệu sự kiện |
| Đảm bảo hồ sơ, đăng ký và kết quả chính thức | Database có giao dịch và ràng buộc phù hợp | Giải thích dữ liệu nào là nguồn gốc và dữ liệu nào tái tạo được |

Quy ước tên khóa, ví dụ `lab:course:42:views` và `lab:course:42:ranking`, nên thể hiện mục đích và phạm vi dữ liệu. Hãy ghi rõ khóa nào cần TTL, khóa nào có khả năng tăng rất lớn, có trường hợp nhiều client cùng ghi hay không, và điều gì xảy ra nếu Redis mất kết nối. Nếu dùng Streams làm hàng đợi công việc, cần bổ sung cơ chế xác nhận, xử lý lại và idempotency khi học đến phần xử lý sự kiện.

### Tự đánh giá trước khi chuyển sang chương tiếp theo

Hãy thử trả lời mà không mở tài liệu:

1. Khi nào String chứa JSON là đủ, và khi nào nên dùng Hash, Set hoặc Sorted Set?
2. Vì sao `SET` với TTL thích hợp cho cache, nhưng TTL không thể thay thế backup?
3. Có thể mất dữ liệu khi Redis primary đã trả phản hồi thành công nhưng replica chưa kịp nhận ghi không?
4. `INCR` có tính nguyên tử; vậy chuỗi `INCR` sau đó `EXPIRE` có tự động nguyên tử hay không?
5. Dùng `SCAN` như thế nào để duyệt khóa và vì sao không nên phụ thuộc vào `KEYS *` trên tập khóa lớn?
6. Ứng dụng Java cần hành vi gì khi Redis chỉ là cache và Redis tạm thời không thể kết nối?

Nếu chưa trả lời được, hãy quay lại thực hành đúng nhóm lệnh liên quan. Khi đã làm được các bài tập, bạn có đủ nền tảng để đào sâu thiết kế khóa và cấu trúc dữ liệu, TTL/cache, giao dịch và đồng thời, persistence, replication/clustering, Java client và chẩn đoán hiệu năng trong các bài tiếp theo của mô-đun.
