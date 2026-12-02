# Client-side caching và invalidation trong Redis

## 1. Vì sao cần cache ngay tại ứng dụng khi đã có Redis?

Redis thường được đặt giữa dịch vụ Java và cơ sở dữ liệu chính để tăng tốc đọc. Tuy nhiên, ngay cả khi dữ liệu đã nằm trong Redis, mỗi lần gọi `GET` hay `HGET` vẫn cần giao tiếp qua mạng và được Redis xử lý. Với các giá trị được đọc lặp lại rất nhiều, **cache cục bộ trong tiến trình Java** có thể loại bỏ phần lớn round-trip.

Ví dụ một nền tảng học tập có 20 instance Java, mỗi instance thường xuyên đọc cấu hình khóa học:

```text
Không có local cache:

HTTP request -> Java -> GET course:42:title -> Redis -> Java -> Response
HTTP request -> Java -> GET course:42:title -> Redis -> Java -> Response
HTTP request -> Java -> GET course:42:title -> Redis -> Java -> Response

Có local cache:

HTTP request -> Java -> local cache HIT --------------------> Response
HTTP request -> Java -> local cache HIT --------------------> Response
HTTP request -> Java -> local cache MISS -> Redis -> cache -> Response
```

**Bài toán khó không phải lưu dữ liệu, mà là loại bỏ bản sao đã cũ.** Nếu admin sửa tiêu đề từ “Redis nhập môn” thành “Redis thực hành”, những JVM còn giữ tiêu đề cũ phải biết dữ liệu đã thay đổi.

Redis hỗ trợ **server-assisted client-side caching**, gọi là **tracking**, từ Redis Open Source 6.0. Server theo dõi những key client có thể đang cache hoặc phát thông báo theo prefix. Khi key thay đổi, server gửi **invalidation** để client tự xóa bản sao cục bộ. Lần đọc tiếp theo sẽ tải lại từ Redis.

**Mục tiêu bài học**

1. Hiểu mối quan hệ giữa cache tại Java, Redis key, thông báo invalidation và TTL.
2. Phân biệt tracking thường, `BCAST`, `OPTIN`, `OPTOUT`, `NOLOOP`, `REDIRECT`.
3. Bật tracking trên RESP3, hiểu mô hình RESP2 hai kết nối ở triển khai có hỗ trợ.
4. Thiết kế cache bounded, xử lý race giữa phản hồi đọc và invalidation, mất kết nối, failover.
5. Áp dụng Java Jedis để cache kết quả đọc và tự động loại bỏ cache cũ.
6. Đo hit rate, lưu lượng invalidation, RAM, p95/p99 và biết khi nào không nên dùng.

## 2. Hai tầng cache và hợp đồng nhất quán

Trong hệ thống điển hình có:

```text
        +-----------------------------------------+
        |             Java Service A              |
        |  Local cache: course:42:title = "..."   |
        +-------------------+---------------------+
                            |
                         cache miss
                            v
                       Redis primary
                            ^
                         writes
                            |
        +-----------------------------------------+
        |         Admin Service / Java B          |
        +-----------------------------------------+

Redis -- key invalidation push --> Java Service A
Java Service A -- evict local key --> next read reloads
```

Redis không gửi giá trị mới như một cơ chế đồng bộ object tự động. **Thông báo invalidation nói rằng bản đang giữ không còn đáng tin**, không phải bản cập nhật payload mới. Client thường:

1. Đọc key từ Redis và lưu kết quả vào bộ nhớ local.
2. Khi cache hit, trả giá trị local mà không hỏi Redis.
3. Nhận invalidation liên quan đến key → loại mọi cache entry bị ảnh hưởng.
4. Lần sau đọc lại từ Redis, cập nhật bản local.

Điểm quan trọng: **`CLIENT TRACKING ON` chỉ bật cơ chế server ghi nhớ/phát invalidation.** Nó không tự tạo một `HashMap` Java, không biến `redis-cli GET` thành cache hit và không tự xóa các object nằm trong ứng dụng. Phần lưu cache, giới hạn dung lượng, xử lý push và khôi phục kết nối thuộc về thư viện client hoặc mã ứng dụng.

### Client-side caching có cho strong consistency không?

Không nên hứa rằng mọi JVM lập tức thấy cùng một phiên bản dữ liệu tại mọi thời điểm. Bản ghi có thể vừa được sửa trong khi push invalidation còn đang trên mạng; một request ở Java có thể đã bắt đầu xử lý với dữ liệu cũ. Redis tracking là **cơ chế thông báo cho cache trở nên không hợp lệ**, không phải giao thức khóa đọc phân tán hay giao dịch ACID giữa các JVM.

Với số dư tài khoản, phân quyền vừa bị thu hồi, tồn kho chính xác hoặc yêu cầu đọc-sau-ghi nghiêm ngặt, phải xác định source of truth và cách kiểm tra tính mới phù hợp; có thể **bỏ qua local cache** ở các điểm quyết định quan trọng.

## 3. Khả năng hỗ trợ: Redis version, RESP và Java client

Các môi trường Redis có thể khác nhau về phiên bản, giao thức và cách triển khai.

| Triển khai | Khả năng/giới hạn cần kiểm tra |
| --- | --- |
| Redis Open Source | Client-side tracking từ Redis 6.0; RESP3 có push trên kết nối dữ liệu, RESP2 có thể dùng redirect sang kết nối thông báo. |
| Redis Cloud / Redis Software | Theo tài liệu tương thích của Redis, client-side caching cần database version 7.4+ và RESP3; không hỗ trợ kiểu **hai kết nối với REDIRECT** như Redis Open Source. |
| Java Jedis | Hỗ trợ client-side caching từ Jedis 5.2+; API builder hiện đại của Jedis 7.x có `CacheConfig` với RESP3. |
| Java Lettuce và các client khác | Cần xác minh **khả năng cache tự động** của phiên bản client, không chỉ việc gửi được lệnh `CLIENT TRACKING`. |

Kiểm tra trên server được phép truy cập:

```redis
INFO server
COMMAND INFO CLIENT
CLIENT TRACKINGINFO
```

`CLIENT TRACKINGINFO` có từ Redis 6.2 và cho biết trạng thái tracking **của chính kết nối đang gọi**. Nếu client không được cấp quyền xem thông tin, phải xử lý `NOPERM` theo chính sách ACL; không mở rộng quyền tài khoản ứng dụng chỉ để thử nghiệm.

Trong `redis-cli`, có thể kết nối RESP3 bằng tùy chọn phù hợp:

```bash
redis-cli -3
```

Đây là phiên tương tác dùng Redis thử nghiệm. Không trộn một ví dụ `REDIRECT` của Redis Open Source RESP2 với giả định nó cũng dùng được trên mọi sản phẩm Redis Cloud.

## 4. Cơ chế tracking thường: chỉ nhớ những key đã đọc

Ở chế độ tracking mặc định, Redis ghi nhận các key được đọc bởi kết nối có tracking. Khi key bị thay đổi, Redis phát invalidation tới những kết nối đã theo dõi key đó.

```text
Java A / connection A            Redis                     Java B
        |                            |                           |
        | -- CLIENT TRACKING ON ---> |                           |
        | -- GET lab:profile:42 --> |                           |
        | <-- "An" ------------------|                           |
        | [cache 42 -> "An"]         |                           |
        |                            | <-- SET ... "Binh" --------|
        | <-- invalidate: 42 -------|                           |
        | [delete local cache]       |                           |
        | -- GET lab:profile:42 --> |                           |
        | <-- "Binh" ---------------|                           |
```

Lệnh tối thiểu trên một kết nối RESP3:

```redis
CLIENT TRACKING ON
GET lab:profile:42
```

Client khác ghi:

```redis
SET lab:profile:42 "Binh"
```

Kết nối có tracking sẽ nhận thông báo invalidate (trong RESP3 là một dạng **push message**) nếu đọc và theo dõi key đó theo quy tắc lệnh. Ứng dụng phải xử lý thông báo và xóa bản local tương ứng.

### Những thay đổi nào dẫn tới invalidation?

- Cập nhật giá trị key bằng `SET`, `HSET`, `INCR`, v.v.
- Xóa key hoặc thay đổi dữ liệu liên quan đến key theo ngữ nghĩa Redis.
- Key hết hạn hoặc bị eviction do chính sách bộ nhớ.
- Các sự kiện yêu cầu vô hiệu hóa rộng hơn, chẳng hạn flush database; client phải xử lý tín hiệu xóa toàn cache khi giao thức yêu cầu.

Redis có thể phát invalidation **ngay cả khi local client chưa thực sự lưu giá trị đó**, vì server chỉ biết key được đọc/đăng ký. Đây là thông báo loại bỏ bản cache có thể tồn tại, không phải bằng chứng “giá trị đã thực sự thay đổi” theo mọi quy tắc business.

### Tracking table có giới hạn

Ở mode mặc định, Redis giữ một **invalidation table** liên hệ key đã theo dõi với client ID. Nếu bảng đạt giới hạn cấu hình, Redis có thể chủ động invalidation một số key để giải phóng metadata theo dõi. Như vậy cache client có thể miss nhiều hơn nhưng không nên bị giữ stale chỉ vì tracking table quá lớn.

```redis
CONFIG GET tracking-table-max-keys
INFO memory
```

Quyền truy vấn `CONFIG GET` và cách điều chỉnh cấu hình tùy sản phẩm. Không tăng giới hạn tracking table trên production mà chưa tính RAM cho số key và số client.

## 5. BCAST: phát invalidation theo tiền tố thay vì từng key đã đọc

`BCAST` (*broadcasting mode*) thay mô hình “nhớ những key client đã đọc” bằng mô hình “đăng ký prefix”. Redis không phải lưu bảng quan hệ mọi key đã đọc, nhưng gửi thông báo **cho mọi thay đổi khớp prefix**, kể cả khi ứng dụng chưa cache key đó.

```redis
CLIENT TRACKING ON BCAST PREFIX lab:catalog:
```

Với cấu hình này, các thay đổi:

```redis
SET lab:catalog:course:42 "Redis cơ bản"
SET lab:catalog:course:77 "Mạng máy tính"
```

sẽ phù hợp prefix `lab:catalog:`, nên kết nối theo dõi nhận invalidation. Thay đổi ở `lab:session:42` không thuộc prefix đó.

### BCAST và tracking thường khác nhau ở đâu?

| Tiêu chí | Tracking thường | BCAST |
| --- | --- | --- |
| Server ghi nhớ key client đã đọc? | Có. | Không cần bảng key→client cho mode này. |
| Client nhận invalidation cho key chưa đọc? | Thường không. | Có, nếu key khớp prefix đã đăng ký. |
| RAM theo dõi phía server | Tăng theo key/client được theo dõi. | Thường tiết kiệm RAM tracking table, nhưng vẫn có prefix metadata. |
| Chi phí mạng invalidation | Chủ yếu cho những key từng được đọc. | Có thể lớn nếu prefix rộng và nhiều key được ghi. |
| Khi phù hợp | Key được đọc chọn lọc, số theo dõi quản lý được. | Namespace được thiết kế rõ, ghi vừa phải, có nhu cầu invalidate theo nhóm prefix. |

Redis cho phép nhiều `PREFIX` với `BCAST`, nhưng cần **tránh prefix chồng lấn** trong cùng cấu hình, chẳng hạn `foo` và `foobar`. Khi không chỉ định prefix với `BCAST`, phạm vi mặc định rất rộng; Redis có thể gửi invalidation cho mọi key bị thay đổi. Không dùng `BCAST` toàn keyspace trên hệ thống ghi dày đặc chỉ vì muốn bỏ chi phí tracking table.

`PREFIX` là tùy chọn của `BCAST`, **không phải filter tên key tùy ý cho mode tracking thường**.

## 6. OPTIN và OPTOUT: chọn những câu đọc cần tracking

Không phải mọi dữ liệu đọc được từ Redis đều đáng cache. Một key đếm lượt xem thay đổi liên tục và một cấu hình khóa học thay đổi mỗi tháng cần chiến lược rất khác.

### OPTIN: mặc định không tracking, chỉ chọn lệnh cụ thể

```redis
CLIENT TRACKING ON OPTIN
CLIENT CACHING YES
GET lab:course:42:title
GET lab:metrics:views
```

`CLIENT CACHING YES` tác động tới **lệnh kế tiếp** trên cùng connection, vì vậy `GET lab:course:42:title` được opt-in. Lệnh `GET lab:metrics:views` tiếp theo **không tự được opt-in**. Nếu muốn cache thêm một key, cần opt-in trước lệnh tương ứng.

Trong trường hợp lệnh ngay sau `CLIENT CACHING YES` là `MULTI` hoặc một Lua script, phạm vi các thao tác được tracking có đặc điểm riêng theo Redis; không giả định một pipelined command ở giữa vẫn giữ opt-in cho lệnh đọc mong muốn.

### OPTOUT: mặc định tracking, có thể loại trừ một lần đọc

```redis
CLIENT TRACKING ON OPTOUT
GET lab:course:42:title
CLIENT CACHING NO
GET lab:metrics:views
GET lab:course:77:title
```

`CLIENT CACHING NO` loại câu đọc **kế tiếp** khỏi tracking. Hai câu đọc title được track theo mặc định; câu đọc bộ đếm `views` bị loại. Đây là cơ chế server-side; để local cache không giữ bộ đếm đó, client cũng phải quyết định **không lưu** phản hồi vào local cache.

### Chọn mode nào?

- **OPTIN** hợp với số ít key rất nóng nhưng ít thay đổi; tiết kiệm metadata và thông báo.
- **OPTOUT** hợp khi đa số truy vấn có ích cho cache và chỉ cần loại vài kiểu đọc.
- **Tracking mặc định** đơn giản hơn nếu client cache nhiều kết quả nhưng muốn server theo dõi tự động.
- **BCAST** giải quyết một đánh đổi khác: không ghi nhớ từng key được đọc, đổi lại nhiều invalidation theo prefix.

Chế độ thực tế được một **client library hỗ trợ** có thể ít hơn các khả năng giao thức Redis. Không tự viết `CLIENT CACHING YES` xen vào kết nối do thư viện cache tự động điều khiển nếu chưa xác định nó quản lý state như thế nào.

## 7. NOLOOP: hạn chế invalidation do chính kết nối đó ghi

Ví dụ một Java instance vừa đọc `lab:course:42` và tự ghi giá trị mới. Nếu nhận invalidation ngay do chính thao tác ghi của mình, local cache mà nó vừa cập nhật có thể bị xóa không cần thiết.

```redis
CLIENT TRACKING ON NOLOOP
```

`NOLOOP` yêu cầu Redis **không gửi invalidation tới kết nối đó do thay đổi mà chính kết nối đó thực hiện**. Tùy chọn này dùng được với tracking thường và BCAST.

**Cạm bẫy quan trọng:** ở tracking thường, khi một key được ghi bởi connection của mình, Redis vẫn loại quan hệ tracking cũ đối với key đó, dù `NOLOOP` đã chặn thông báo. Client muốn tiếp tục được invalidation khi **một client khác** ghi lần sau phải **đọc/track lại key**.

Không dùng `NOLOOP` như giấy phép luôn giữ local cache sau bất kỳ thao tác ghi nào:

- Nếu ghi thất bại, cache mới được cập nhật trước có thể sai.
- Nếu có hai client ghi liên tiếp, phải giữ đúng thứ tự và xử lý invalidation bên ngoài.
- Nếu write thay đổi nhiều field hoặc TTL, local cache cần biết toàn bộ hiệu ứng, không chỉ một String.
- Nếu Redis failover hoặc kết nối mất, phải loại local cache có thể đã không còn đáng tin.

Với thư viện Java đã có cơ chế invalidation/write-through, nên dùng cấu hình do thư viện cung cấp thay vì tự bật `NOLOOP` mà không hiểu vòng đời tracking.

## 8. RESP3 push và RESP2 redirect khác nhau

### RESP3: nhận invalidation cùng kết nối

RESP3 hỗ trợ **push message**, cho phép một kết nối nhận reply của các lệnh thông thường và thông báo bất đồng bộ. Đây là cách thường dễ tích hợp với client có hỗ trợ caching:

```redis
HELLO 3
CLIENT TRACKING ON
GET lab:course:42:title
```

Khi client khác `SET lab:course:42:title ...`, cùng kết nối có tracking có thể nhận push invalidate. Client Java phải có bộ giải mã giao thức biết **phân biệt push với reply lệnh đang chờ**.

### RESP2: mô hình hai kết nối của Redis Open Source

RESP2 không có khả năng multiplex push cùng kiểu như RESP3. Redis Open Source hỗ trợ nhận thông báo trên một kết nối khác bằng `REDIRECT`:

```text
Connection I (notification, RESP2):
    CLIENT ID                  -> ví dụ 18
    SUBSCRIBE __redis__:invalidate

Connection D (data, RESP2):
    CLIENT TRACKING ON REDIRECT 18
    GET lab:course:42:title

Connection W (writer):
    SET lab:course:42:title "Tên mới"

Connection I nhận thông báo invalidation cho key đã track.
```

**Đây là sơ đồ cho ba connection riêng**: giá trị client ID `18` chỉ là ví dụ, phải dùng ID Redis trả thật ở connection I. Thông báo nhận qua `__redis__:invalidate` được gửi **đến connection được chỉ định**, không phải một thông báo Pub/Sub thường được broadcast tới mọi subscriber của channel đó.

Payload thông báo có thể chứa danh sách key, không nên parse như một String key duy nhất. Sự kiện flush có thể mang dấu hiệu *null* để yêu cầu xóa toàn bộ cache.

**Giới hạn theo sản phẩm:** Redis Cloud/Redis Software theo tài liệu tương thích hiện tại **không hỗ trợ REDIRECT/two-connections mode** và yêu cầu RESP3, nên không thể sao chép ví dụ RESP2 này sang mọi môi trường. Kiểm tra khả năng thực tế trước khi chọn kiến trúc notification connection.

## 9. Invalidation không phải keyspace notifications hay Pub/Sub nghiệp vụ

Redis cũng có keyspace notifications và lệnh `PUBLISH`/`SUBSCRIBE`, nhưng mục tiêu khác tracking:

| Cơ chế | Mục tiêu | Điều cần lưu ý |
| --- | --- | --- |
| **CLIENT TRACKING** | Server-assisted invalidation cho cache client. | Gắn với kết nối đọc/prefix; hỗ trợ push hoặc redirect theo sản phẩm. |
| **Keyspace notifications** | Theo dõi một số loại sự kiện keyspace theo cấu hình Redis. | Cấu hình, kiểu sự kiện và phạm vi khác; không tự biết local cache entry nào đang dùng. |
| **Pub/Sub nghiệp vụ** | Phát sự kiện do application tạo, ví dụ “course published”. | Thường cần producer chủ động phát, thiết kế xử lý mất kết nối và subscriber. |
| **TTL local tự quản** | Sau một thời gian thì bỏ cache. | Không biết ngay khi Redis bị đổi; giá trị có thể stale đến hạn. |

Tracking không đảm bảo phát một **business event** có thể replay. Invalidation là tín hiệu phải bỏ bản sao, không phải nhật ký thay đổi có khả năng phát lại. Nếu cần audit, event stream hoặc message delivery bền vững, dùng Redis Streams hay hệ thống messaging phù hợp.

Không xây nghiệp vụ “trừ tiền khi nhận invalidation”; notification có thể được gửi nhiều hoặc do thay đổi không mang ý nghĩa nghiệp vụ mà client giả định.

## 10. Race condition giữa GET response và invalidation

Một trường hợp nguy hiểm xuất hiện khi dùng **hai kết nối**: connection D để đọc dữ liệu, connection I nhận invalidation.

```text
T1: D -> Redis: GET foo          (đọc giá trị "old")
T2: Writer -> Redis: SET foo new
T3: I -> Java: invalidate foo   (Java xóa local cache foo)
T4: D -> Java: "old"            (reply đến muộn)
T5: Java cache lại "old"        (BUG: vừa hồi sinh dữ liệu stale)
```

Nếu app chỉ kiểm tra “đã có reply GET chưa” rồi đưa vào cache, có thể lưu lại giá trị **sau khi invalidation đã đến**.

### Nguyên tắc bảo vệ: reservation + generation/version

Một cách thiết kế ở phía client là đặt placeholder *đang tải* hoặc lưu **generation** của key trước khi gửi GET:

```text
onCacheMiss(key):
    generationAtStart = generation[key]
    markFetchInProgress(key, generationAtStart)
    sendGET(key)

onInvalidation(key):
    generation[key] = generation[key] + 1
    removeCachedValueAndInFlightReservation(key)

onGETReply(key, value, generationAtStart):
    if generation[key] != generationAtStart:
        doNotStore(value)
        optionallyRefetch(key)
    else:
        storeWithLocalTTL(key, value)
```

**Điểm then chốt:** nếu một lần invalidation xảy ra sau khi bắt đầu đọc nhưng trước khi phản hồi được nhận, **không đưa reply cũ vào cache**. Dữ liệu trả về cho request hiện tại cũng phải theo hợp đồng nhất quán đã chọn; với ứng dụng nhạy cảm, có thể đọc lại hoặc yêu cầu version/checkpoint.

Với một kết nối RESP3 duy nhất, thứ tự reply và push được bảo toàn theo luồng giao thức, nên rủi ro đảo thứ tự giữa **hai connection** giảm đáng kể. Nhưng khi ứng dụng dùng thread pool, callback bất đồng bộ hoặc chia sẻ cache giữa nhiều connection, cần tiếp tục kiểm soát race tại tầng Java. Không được tự coi “dùng RESP3” là đủ để loại mọi bug đồng thời trong mã.

## 11. Mất kết nối, reconnect và failover: phải fail-safe

Nếu kết nối nhận invalidation bị đứt, Java có thể tiếp tục giữ bản sao local mà **không biết** Redis vừa thay đổi những key nào. Đây là tình huống dễ tạo stale cache kéo dài.

**Quy tắc an toàn:** khi mất hoặc nghi ngờ mất kênh invalidation, **xóa toàn bộ phần cache phụ thuộc kênh đó**, bỏ các lần nạp đang dở, sau đó khởi tạo tracking lại và chỉ cache tiếp khi kênh đã sẵn sàng.

```text
Tracking OK:
   local cache ENABLED
          |
          +-- disconnect / heartbeat timeout / broken redirect
          v
   local cache FLUSH
          |
   reconnect + re-enable tracking
          |
   reload khi cache miss
          v
   local cache ENABLED
```

Với connection pool, cần xác định **tất cả connection tham gia tracking**; một connection bị ngắt có thể làm một phần key không còn được theo dõi. Thư viện cache được thiết kế đúng thường flush khi kết nối liên quan mất; đừng chỉ xóa các entry gắn với một connection ID nếu bạn không thể chứng minh phép ánh xạ vẫn chính xác.

### Những tín hiệu cần phát hiện

- TCP/TLS disconnect, timeout, reconnect hoặc đổi node.
- Connection redirect không còn tồn tại (`broken_redirect` trong `CLIENT TRACKINGINFO` ở môi trường hỗ trợ).
- Mất heartbeat/PING lâu hơn giới hạn cho phép.
- Failover/Redis Cluster resharding làm kết nối và state tracking thay đổi.
- Tín hiệu invalidation toàn bộ cache như flush database.

**Không** dùng một local TTL rất dài làm cơ chế duy nhất để che mất notification channel. TTL tối đa là lớp bảo vệ bổ sung; khi phát hiện mất kênh invalidation, nên flush ngay.

## 12. TTL, negative caching và phạm vi invalidation

### TTL phía Redis và TTL phía Java là hai đồng hồ khác nhau

```redis
SET lab:course:42:title "Redis nhập môn" EX 300
TTL lab:course:42:title
```

Key trên Redis có hạn 300 giây. Nếu client cache trong JVM nhưng **không biết hoặc không theo TTL**, nó có thể giữ dữ liệu đã hết hạn khi notification bị chậm hoặc mất.

Chính sách an toàn thường yêu cầu:

```text
localExpireAt <= min(redisExpireAt (nếu biết), now + maxLocalTTL)
```

Không tự giả định `GET` của Redis trả kèm TTL. Để biết TTL, client có thể dùng `PTTL` hoặc cơ chế thư viện hỗ trợ; vì đây là các lệnh riêng, phải tính đến race và chọn policy bảo thủ. Không được dùng TTL cũ đã từng đọc để khẳng định chắc key chưa thay đổi hạn sau đó.

### Negative caching

Khi `GET` trả nil vì key không tồn tại, cache local có thể muốn nhớ “không tìm thấy” để tránh liên tục hỏi Redis. Tuy nhiên một client khác có thể `SET` key mới ngay sau đó.

Chỉ negative-cache khi thư viện tracking/hợp đồng bảo đảm invalidation cho key đã đọc nhưng chưa tồn tại, kèm **local TTL ngắn** và xử lý reconnect. Không coi “nil trong lần đọc trước” là bằng chứng key sẽ mãi không tồn tại.

### Invalidation thường theo key, còn local entries có thể theo truy vấn

Một Hash có thể được đọc qua:

```redis
HGET lab:profile:42 name
HGET lab:profile:42 city
HGETALL lab:profile:42
```

Ứng dụng/thư viện có thể cache các phản hồi theo **command + arguments**, khác với chỉ dùng `key` làm tên cache entry. Khi key Hash được thay đổi, client phải loại **tất cả phản hồi cache phụ thuộc key đó**, không chỉ phản hồi `HGET name`.

Tương tự, `MGET a b` và `MGET b a` là hai truy vấn khác thứ tự kết quả. Một invalidation cho `a` cần loại những kết quả cache phụ thuộc `a`, bất kể entry thuộc truy vấn nào. Hãy dùng cache client có cơ chế dependency/index phù hợp thay vì tự viết map đơn giản rồi bỏ sót các dạng truy vấn.

## 13. Kết nối giữa pipelining và client-side caching

**Pipelining** và **client-side caching** đều giảm chi phí giao tiếp nhưng giải quyết vấn đề khác nhau:

```text
Pipeline:
   gửi nhiều lệnh -> giảm round-trip/đợi reply tuần tự
   server vẫn thực hiện những lệnh được gửi

Client-side cache:
   cache HIT -> hoàn toàn không gửi lệnh đọc tới Redis
```

Ví dụ 100 key chưa từng được đọc: pipeline `MGET` hoặc nhiều `GET` có thể tối ưu chuyến mạng. Nhưng nếu 90 key đã có bản local hợp lệ, client-side caching có thể tránh gửi 90 lượt đọc. Hai cách có thể kết hợp, nhưng pipeline không tự cung cấp khả năng invalidation.

### Các điểm phải kiểm thử khi kết hợp

1. **RESP3 push có thể xuất hiện xen với reply**: thư viện phải giải mã đúng; không lấy thông báo invalidate làm reply của một `GET` đang pipelined.
2. Với `OPTIN`/`OPTOUT`, `CLIENT CACHING YES/NO` ảnh hưởng lệnh kế tiếp **trên cùng connection**; thứ tự gửi command phải được giữ chính xác.
3. `MGET` là một kết quả chứa nhiều key: invalidation của bất kỳ key liên quan nào phải loại dữ liệu tương ứng.
4. Pipeline **không nguyên tử** và không phải transaction; thay đổi có thể xảy ra trong lúc nhiều lệnh được xử lý.
5. Không dùng pipeline lớn và local cache để che những invariant bắt buộc cần `MULTI/EXEC` hay Lua.

Đối với workload chủ yếu **cache hit**, pipeline ít hữu ích hơn vì gần như không còn thao tác Redis. Với workload cache miss theo batch, kết hợp pipeline/command đa key có thể giảm latency tải lại.

## 14. Java Jedis: bật RESP3 client-side caching thực sự

Jedis cung cấp khả năng client-side caching trong các phiên bản phù hợp. Ví dụ dưới đây dựa trên **Jedis 7.x API** sử dụng `RedisClient` và `CacheConfig`, Redis Open Source/Redis deployment có hỗ trợ RESP3 tracking. Khóa được đặt trong namespace thử nghiệm `lab:`.

```java
import redis.clients.jedis.RedisClient;
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.DefaultJedisClientConfig;
import redis.clients.jedis.RedisProtocol;
import redis.clients.jedis.csc.Cache;
import redis.clients.jedis.csc.CacheConfig;

public class RedisClientSideCacheExample {
    public static void main(String[] args) {
        var protocolConfig = DefaultJedisClientConfig.builder()
                .protocol(RedisProtocol.RESP3)
                .build();

        CacheConfig cacheConfig = CacheConfig.builder()
                .maxSize(1000)
                .build();

        try (RedisClient client = RedisClient.builder()
                .hostAndPort(new HostAndPort("localhost", 6379))
                .clientConfig(protocolConfig)
                .cacheConfig(cacheConfig)
                .build()) {

            String key = "lab:course:42:title";
            client.set(key, "Redis co ban");

            String first = client.get(key);   // Cache miss: đọc Redis.
            String second = client.get(key);  // Cache hit nếu không bị invalidation.

            System.out.println("first = " + first);
            System.out.println("second = " + second);

            // Chủ động xóa những phản hồi local phụ thuộc key.
            Cache cache = client.getCache();
            cache.deleteByRedisKey(key);

            // Lần đọc kế tiếp sẽ nạp lại từ Redis.
            System.out.println("after local eviction = " + client.get(key));

            // Khi cần khởi tạo lại toàn bộ cache local:
            cache.flush();
        }
    }
}
```

**Diễn giải và giới hạn:**

- `CacheConfig.builder().maxSize(1000)` giới hạn số lượng entry theo cơ chế client, **không phải 1.000 byte** và không bảo đảm JVM chỉ dùng một lượng RAM tuyệt đối.
- `RedisProtocol.RESP3` hỗ trợ việc nhận push/invalidation theo thư viện; thư viện cần xử lý các thay đổi khi connection bị đóng.
- `client.get()` lần đầu phải hỏi Redis, lần sau có thể được phục vụ từ local cache. Chỉ xuất hiện cache hit nếu cache không bị xóa giữa hai lần.
- `cache.deleteByRedisKey(key)` là xóa **cục bộ**, không phải `DEL key` trên Redis.
- `cache.flush()` xóa cache của client, không phải `FLUSHDB`/ `FLUSHALL` của Redis.
- Với nhiều JVM, mỗi instance quản lý local cache riêng; invalidation phải được nhận và xử lý bởi từng instance tương ứng.

Ví dụ không có password vì chỉ dành cho Redis thử nghiệm trên máy cục bộ. **Production** phải cấu hình auth/ACL, TLS, timeout, connection pool và cache policy theo hạ tầng. Các API/khả năng chi tiết thay đổi giữa Jedis 5.x, 6.x, 7.x, 8.x; khóa dependency và kiểm tra docs/Javadoc đúng version.

### Thử invalidation giữa hai Java client

Để kiểm chứng tự động, giữ client có cache **đang mở**, sau đó sửa key từ một kết nối khác:

```redis
SET lab:course:42:title "Redis nang cao"
```

Sau khi client đã **nhận và xử lý invalidation**, lần gọi `client.get(key)` kế tiếp phải tải giá trị mới. Đừng chạy script Java bên trên rồi đóng ngay client trước khi viết từ Redis CLI: khi đó không có client sống để quan sát thông báo.

Một integration test nên dùng synchronization/điều kiện có giới hạn chờ thay vì `Thread.sleep(100)` cố định rồi kết luận luôn đúng. Việc push đến qua network và thread xử lý cần được kiểm chứng bằng sự kiện hoặc polling có deadline.

## 15. Kiểm thử bằng redis-cli: ba kết nối và một thay đổi

**Chuẩn bị:** dùng Redis thử nghiệm, Redis Open Source 6+ hỗ trợ tracking, redis-cli có RESP3. Những dòng sau là lệnh chạy **tại các terminal khác nhau**, không dán liên tiếp vào một connection nếu muốn mô phỏng nhiều client.

### Terminal C — Kết nối đọc với tracking

```bash
redis-cli -3
```

Trong terminal C:

```redis
CLIENT TRACKING ON
GET lab:tracking:hello
CLIENT TRACKINGINFO
```

Để thấy giá trị có thật, có thể đặt key trước khi bắt đầu thử trên terminal W. Nếu key chưa tồn tại, `GET` có thể trả nil; tracking vẫn cần được hiểu theo cách Redis xử lý read key đó.

### Terminal W — Writer độc lập

```bash
redis-cli -3
```

Trong terminal W:

```redis
SET lab:tracking:hello "version-1"
SET lab:tracking:hello "version-2"
```

Terminal C có thể hiển thị push invalidate cho key được track. Sau khi nhận invalidation, thử đọc lại để đăng ký tracking tiếp:

```redis
GET lab:tracking:hello
```

**Lưu ý:** `redis-cli` tương tác giúp **quan sát protocol**, nhưng không có nghĩa Redis CLI tự triển khai local cache như Jedis. Khi C gửi `GET` lần sau, đây vẫn là lệnh gửi đến Redis; không được coi nó là cache hit.

### Kiểm tra BCAST bằng key chưa đọc

Ở một connection RESP3 khác:

```redis
CLIENT TRACKING ON BCAST PREFIX lab:catalog:
```

Từ writer:

```redis
SET lab:catalog:course:42 "updated"
```

Kết nối BCAST có thể nhận invalidation ngay cả khi chưa `GET lab:catalog:course:42`. Đây là sự khác biệt trực quan so với tracking thường.

## 16. Thiết kế cache local an toàn cho Java service

Nếu tự triển khai hoặc tùy biến cache, cần quyết định ít nhất sáu thành phần:

| Thành phần | Câu hỏi thiết kế |
| --- | --- |
| **Cache key** | Lưu theo Redis key hay theo lệnh + args? Có phụ thuộc tenant/locale/schema version không? |
| **Value encoding** | String, Hash field, JSON DTO có cần serializer/version riêng không? |
| **Dung lượng** | Giới hạn entries và byte heap, eviction LRU/LFU hay TTL? |
| **Thời gian sống** | Local TTL tối đa, Redis TTL và cách xử lý TTL thay đổi ra sao? |
| **Invalidation** | Ai nhận push, ánh xạ key→cache entry, xử lý flush/null, race với GET? |
| **Recovery** | Reconnect/failover, pool disconnect, tracking state, generation và clearing cache? |

### Một chiến lược cache phù hợp

```text
cacheKey = (tenantId, redisKey, command, orderedArguments, schemaVersion)
cacheEntry = (value, expireAt, generation)

get():
    if entry tồn tại và chưa hết hạn -> trả entry
    else -> đọc Redis đã bật tracking
            nhận reply an toàn trước/so với invalidation
            lưu có TTL và giới hạn bộ nhớ
```

Không trực tiếp cho người dùng nhập Redis key rồi đưa vào cache mà chưa kiểm tra tenant/authorization. Một cache dùng chung cho nhiều tài khoản có thể gây lộ dữ liệu nếu cache key bỏ mất phạm vi quyền hoặc ứng dụng tái sử dụng phản hồi của một người cho người khác.

### Cache stampede sau invalidation

Một key `catalog:homepage` cực nóng có thể được cache ở 100 JVM. Khi key đổi, cả 100 JVM đồng thời xóa bản local và cùng truy vấn Redis, gây **thundering herd**.

Biện pháp:

- Dùng single-flight/coalescing request trong **mỗi JVM** khi nhiều thread cùng miss.
- Có jitter cho refresh hoặc cơ chế warm-up trên những key được đo là rất nóng.
- Giữ TTL local hợp lý và tránh refresh tất cả key cùng thời điểm.
- Cân nhắc read-through cache client và batching khi tải lại.
- Với yêu cầu cho phép stale-while-revalidate, mô tả rõ **giới hạn stale** và không áp dụng cho dữ liệu bảo mật/quyết toán.

## 17. Đo hiệu quả: cache hit, mạng và chi phí invalidation

Không thể kết luận client-side caching tốt chỉ vì một `GET` lần thứ hai trông nhanh hơn. Cần đo trên workload gần thực tế:

```text
cacheHitRate = localHits / (localHits + localMisses)
missRate     = 1 - cacheHitRate
```

Ví dụ 1 triệu lần đọc trong một giai đoạn, 850.000 trả local và 150.000 phải hỏi Redis:

```text
hitRate = 850000 / 1000000 = 85%
```

Khoảng 85% lượt đọc trong phép đo không phải chạy lại truy vấn Redis (nếu client được tích hợp đúng và không có lệnh khác cho mỗi hit). Nhưng không tự suy ra CPU Redis giảm đúng 85%, vì:

- Ghi vẫn phải đến Redis.
- Miss có thể yêu cầu các lệnh liên quan khác.
- Invalidation pushes và metadata tracking vẫn tạo tải.
- Giá trị cache khác nhau về byte/CPU.
- Tác động lên queue, network, Redis pipelining/connection pool có thể không tuyến tính.

**Bộ metric khuyến nghị**

| Metric | Mục tiêu quan sát |
| --- | --- |
| Local hits/misses và hit rate | Tỷ lệ đọc tránh Redis, theo endpoint/key class. |
| Invalidation received/sec | Tần suất key cache bị đổi và chi phí push. |
| Local evictions TTL/capacity | Có đang cache quá nhiều key ít sử dụng? |
| Reconnect/flush count | Mức mất ổn định của tracking channel. |
| Cache memory bytes và entry count | Rủi ro heap/GC, out-of-memory. |
| Redis ops/sec, network bytes/sec | Có thật sự giảm tải Redis/network không? |
| API p50/p95/p99 latency | Tác động lên trải nghiệm request, đặc biệt lúc invalidation burst. |
| Redis `INFO memory`, `INFO clients` | Theo dõi tài nguyên server và kết nối. |

`MONITOR` trên Redis thử nghiệm có thể dùng xác nhận `GET` lặp lại có còn đến server không. **Không bật `MONITOR` lâu dài trong production** chỉ để đo hit rate: nó tạo overhead và có thể phơi bày các lệnh chứa dữ liệu nhạy cảm.

### So sánh bốn cấu hình

1. Không local cache.
2. Local cache chỉ có TTL cố định.
3. Tracking thường với client cache.
4. BCAST với prefix hợp lý (chỉ khi client/deployment hỗ trợ).

Đo dưới cùng tải, tập key, tỷ lệ đọc/ghi, kích thước value và thời gian warm-up. Đặc biệt thử workload có key vừa rất nóng vừa được cập nhật thường xuyên; cache hit thấp cộng invalidation lớn có thể khiến tracking **tệ hơn** không bật cache.

## 18. Cluster, replication, bảo mật và triển khai nhiều instance

### Redis Cluster

Redis Cluster phân phối key theo hash slot tới nhiều node. Khi client đọc từ nhiều primary/replica, cache tracking và các thông báo invalidation phải hoạt động phù hợp với **topology mà client đang kết nối**. Không được mặc định một `CLIENT TRACKING ON` trên một socket sẽ theo dõi mọi key ở mọi node theo cách mong muốn.

Chọn **cluster-aware client có hỗ trợ CSC**, kiểm tra đặc biệt:

- Các kết nối tới mỗi node và trạng thái tracking sau `MOVED`/`ASK`.
- Failover, thay đổi slot, replica read và reconnect.
- Bất kỳ cơ chế fan-out invalidation hoặc cache flush do thư viện thực hiện.
- Những request đọc đã được gửi trong khi topology thay đổi.

Nếu không thể chứng minh các key ở node mới được track và invalidation đúng, giải pháp an toàn là **flush cache và tái thiết lập tracking** sau thay đổi topology.

### Replication và tính mới

Khi dùng replica reads, dữ liệu replica có thể chậm hơn primary vì replication bất đồng bộ. Client-side caching không biến dữ liệu lấy từ replica thành “mới tuyệt đối”, ngay cả nếu invalidation hoạt động. Cần phân biệt **staleness do replication lag** với **staleness do local cache không được invalidate**.

### Bảo mật/ACL và dữ liệu nhạy cảm

- Tài khoản ứng dụng cần quyền cho các lệnh tracking/cache được sử dụng và các key được phép đọc; không yêu cầu toàn bộ quyền quản trị.
- Local cache giữ dữ liệu trong heap của JVM; tăng rủi ro lộ trong heap dump, log hoặc memory inspection. Không cache token, secret, session nhạy cảm theo mặc định nếu chưa có chính sách bảo vệ.
- Cache phải tách theo tenant/authorization khi cùng Redis key có thể được diễn giải khác nhau tùy người dùng.
- Với quyền vừa bị thu hồi, cần cơ chế kiểm tra bảo mật đáng tin cậy thay vì giả định invalidation đến tức thì.

## 19. Lỗi phổ biến và cách chẩn đoán

| Hiện tượng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `CLIENT TRACKING ON` trả `OK`, nhưng Java vẫn gửi mọi `GET`. | Mới bật server tracking, chưa cấu hình local cache trong client. | Dùng client/cache implementation hỗ trợ thực sự; kiểm tra hit rate. |
| Không thấy push invalidate trong `redis-cli`. | Chưa dùng RESP3, chưa track key, đã nhận invalidation lần trước hoặc kết nối sai. | `redis-cli -3`, đọc lại key, xem `CLIENT TRACKINGINFO`. |
| `CLIENT TRACKINGINFO` không tồn tại. | Redis version cũ hơn khả năng lệnh hoặc endpoint khác. | Kiểm tra `INFO server`; xác minh tương thích phiên bản. |
| `REDIRECT` hoạt động trên OSS nhưng lỗi ở Cloud. | Product có giới hạn RESP3 và không hỗ trợ two-connections mode. | Dùng RESP3 CSC phù hợp sản phẩm. |
| BCAST đẩy quá nhiều notifications. | Prefix quá rộng hoặc không khai báo prefix. | Thu hẹp prefix, đo write rate; cân nhắc tracking thường. |
| `PREFIX` bị từ chối. | Dùng không có BCAST hoặc các prefix chồng lấn. | Kiểm tra cú pháp/quan hệ prefix và độ chọn lọc. |
| `OPTIN` không track key mong muốn. | Thiếu `CLIENT CACHING YES` ngay trước lệnh hoặc khác connection. | Kiểm tra thứ tự command và connection affinity. |
| `OPTOUT` vẫn cache counters. | Client lưu reply dù server được yêu cầu không track. | Loại ở cả client cache policy lẫn server tracking. |
| `NOLOOP` giữ dữ liệu cũ sau ghi khác. | Không re-track key sau khi chính connection ghi. | Re-read/track lại hoặc dùng cache library quản lý đúng. |
| Đã nhận invalidate nhưng dữ liệu cũ lại được cache. | GET reply đến sau invalidate trên hai connection. | Placeholder/generation check trước khi lưu reply. |
| Sau network outage Java trả dữ liệu stale rất lâu. | Không flush cache khi mất invalidation channel. | Flush fail-safe, reconnect và re-enable tracking. |
| Cache hết bộ nhớ JVM. | Không có max size, value lớn hoặc quá nhiều command/args variants. | Giới hạn cache bytes/entries, TTL, policy eviction. |
| `MGET` trả một phần dữ liệu cũ. | Local cache không invalidate entry phụ thuộc key được sửa. | Cơ chế dependency theo Redis key, test multi-key. |
| Redis latency tăng sau khi bật CSC. | Invalidation rate lớn, nhiều key/client tracking, prefix BCAST rộng. | Đo traffic và tracking table, giảm đối tượng được cache. |
| Cluster failover làm cache sai. | Tracking không được tái thiết lập tại topology mới. | Dùng cluster-aware client, flush/reconfigure khi failover. |
| Thay title nhưng dashboard vẫn thấy cũ. | Có nhiều tầng cache/CDN/app khác hoặc cache key sai. | Kiểm tra toàn bộ cache layers và authorization scope. |

## 20. Chọn giải pháp theo workload

| Loại dữ liệu | Khuyến nghị ban đầu | Lý do |
| --- | --- | --- |
| Cấu hình khóa học, metadata sản phẩm ít đổi | Thử client-side cache tracking thường/OPTIN. | Đọc lặp nhiều, invalidation hiếm. |
| Hồ sơ user đọc nhiều, thỉnh thoảng cập nhật | Thử tracking và giới hạn TTL local. | Tiết kiệm round-trip nhưng phải bảo vệ tenant/auth. |
| Bảng xếp hạng thay đổi mỗi giây | Không cache hoặc TTL cực ngắn theo SLO; benchmark kỹ. | Invalidation dày, hit rate có thể thấp. |
| Bộ đếm API quota/giao dịch | Ưu tiên đọc/ghi trạng thái đúng trực tiếp. | Quyết định cần độ chính xác; local cache có thể stale. |
| Namespace catalog có prefix riêng, cập nhật vừa phải | Có thể thử BCAST nếu hỗ trợ. | Không cần server nhớ từng key, đánh đổi notification traffic. |
| Hàng triệu key đọc rất rải rác | Cân nhắc không cache/OPTIN chọn lọc. | Tỷ lệ hit thấp, metadata và heap tăng. |
| Ứng dụng cần tương thích Redis Cloud | RESP3, API CSC client được hỗ trợ; tránh giả định REDIRECT. | Khác biệt tính năng theo sản phẩm. |
| Dữ liệu nhạy cảm có quyền thu hồi tức thời | Không dựa duy nhất vào local cache. | Invalidation bất đồng bộ không phải kiểm tra quyền mạnh. |

Quy trình quyết định:

```text
Thực sự có nhiều lượt đọc cùng dữ liệu?
        |
     Không ----> Chưa cần CSC
        |
       Có
        v
Giá trị thay đổi ít và có thể stale trong thời gian rất ngắn?
        |
     Không ----> Đọc trực tiếp / chọn chiến lược nhất quán mạnh hơn
        |
       Có
        v
Server + Java client hỗ trợ protocol/CSC phù hợp?
        |
     Không ----> Cache TTL tự quản hoặc nâng cấp có kiểm soát
        |
       Có
        v
Thử tracking / OPTIN / BCAST theo workload
        |
        v
Kiểm tra race, reconnect, failover, cache bounds, p95/p99
        |
        v
Đạt SLO và giảm Redis traffic thực sự? -> Triển khai giám sát
```

## 21. Bài thực hành và câu hỏi tự kiểm tra

### Bài A — Quan sát tracking và invalidation

Trên Redis Open Source thử nghiệm:

1. Mở terminal C với RESP3, bật `CLIENT TRACKING ON`.
2. Đọc `lab:lesson:title:42` từ C, ghi nhớ kết quả.
3. Từ terminal W, thay đổi key bằng `SET`.
4. Quan sát invalidation tại C và chạy lại `GET`.
5. Giải thích vì sao `redis-cli` vẫn phải gửi `GET` mặc dù tracking đã bật.

**Đáp án kỳ vọng:** tracking giúp Redis biết key nào cần phát invalidation; redis-cli không tự lưu rồi phục vụ bản local như thư viện CSC Java.

### Bài B — OPTIN, OPTOUT và BCAST

Với Redis thử nghiệm hỗ trợ:

```redis
CLIENT TRACKING ON OPTIN
CLIENT CACHING YES
GET lab:config:a
GET lab:config:b
```

Vì sao chỉ câu đọc ngay sau `CLIENT CACHING YES` được opt-in? Hãy so sánh với:

```redis
CLIENT TRACKING ON BCAST PREFIX lab:config:
```

Khi writer thay `lab:config:c` (chưa được đọc), vì sao BCAST vẫn có thể gửi invalidation? Thảo luận chi phí mạng khi một prefix có hàng triệu lần ghi mỗi phút.

### Bài C — Race giữa hai kết nối

Vẽ timeline:

```text
GET foo được gửi -> Redis trả old
Writer SET foo new -> invalidate nhận ở I
GET reply old tới ở D -> Java cache old
```

Hãy thiết kế bản sửa bằng **generation token** hoặc placeholder. Viết test giả lập sự kiện invalidation đến giữa request và response, xác nhận cache không thể lưu lại `old` sau khi bị invalidate.

### Bài D — Jedis integration test

Chạy lớp Java ở mục 14 với Jedis đã cấu hình `CacheConfig`. Thêm một thread hoặc connection writer khác, giữ client cache sống và cập nhật `lab:course:42:title`. Quan sát:

1. Lần đọc đầu là cache miss.
2. Lần đọc sau có thể là cache hit.
3. Sau khi nhận invalidate, lần đọc kế tiếp trả dữ liệu mới.
4. Khi đóng/mất tracking connection, cache bị xóa trước khi phục vụ các lần đọc tiếp theo.

So sánh số lần `GET` thấy trên Redis trong môi trường thử nghiệm với khi không bật cache; không bật `MONITOR` dài hạn ở production.

### Bài E — Chọn kiến trúc theo SLO

Một dịch vụ có 60 JVM, mỗi JVM phục vụ 3.000 request/giây, đọc 100.000 key, trong đó 5% key tạo 80% số lượt đọc. Một nửa key thay đổi mỗi giờ, phần còn lại thay đổi vài lần/giây.

Hãy đề xuất cách tách key vào nhóm nên/không nên cache, chọn tracking hay BCAST/OPTIN, đặt max entries/bytes và local TTL. Tính số lượt Redis GET dự kiến nếu đạt hit rate 90%, rồi liệt kê **ít nhất năm yếu tố** khiến hiệu quả thực tế khác phép tính sơ bộ.

### Bài F — Kiểm tra reconnect và bảo mật

Giả định mất kết nối invalidation trong 10 giây trong lúc admin thu hồi quyền xem nội dung. Vì sao TTL local 30 phút không chấp nhận được làm lớp bảo vệ duy nhất? Thiết kế cách flush fail-safe, re-enable tracking, kiểm tra quyền tại nguồn đáng tin cậy và cảnh báo qua metric `cache_invalidation_channel_down`.

### Câu hỏi ôn tập

1. Bật `CLIENT TRACKING ON` có tự tạo cache trong JVM không?
2. Điểm khác nhau giữa invalidation và tự động gửi giá trị mới là gì?
3. Redis gửi thông báo tới client đã đọc key hay tất cả client ở mode mặc định?
4. Vì sao BCAST có thể gửi nhiều invalidation vô ích nhưng tiết kiệm tracking table?
5. `CLIENT CACHING YES` tác động bao nhiêu câu lệnh trong OPTIN?
6. `NOLOOP` có làm key được track mãi sau lần ghi của chính client không?
7. RESP3 push khác mô hình RESP2 REDIRECT thế nào?
8. Vì sao không thể mặc định dùng REDIRECT trên Redis Cloud?
9. Điều gì xảy ra khi invalidation tới trước reply GET trên hai connection?
10. Vì sao phải flush cache khi kênh invalidation bị ngắt?
11. Redis TTL và local TTL có tự động giống nhau không?
12. Tại sao `HGET name` và `HGET city` có thể là các cache entries khác nhưng cùng cần invalidate?
13. Pipelining có thể thay client-side caching trong việc tránh đọc Redis khi cache hit không?
14. Tại sao một bộ đếm được `INCR` liên tục có thể không nên cache?
15. Vì sao cache hit rate cao chưa chắc có nghĩa latency p99 giảm hoặc RAM đủ?
16. Với Redis Cluster, thay đổi topology có thể làm tracking local cache mất tin cậy ra sao?

## 22. Kết luận

**Client-side caching** giúp giảm round-trip và tải Redis khi ứng dụng đọc lặp lại dữ liệu ít thay đổi. Redis **tracking** cung cấp invalidation để client biết lúc nào phải xóa bản local; chính **thư viện hoặc ứng dụng Java** mới lưu cache, giới hạn bộ nhớ và xử lý thông báo. Tracking thường theo dõi các key đã đọc; `BCAST` theo prefix; `OPTIN`/`OPTOUT` chọn những lệnh đọc cần track; `NOLOOP` giảm invalidation do chính kết nối ghi nhưng có rủi ro mất tracking sau ghi.

Để triển khai đúng, hãy dùng client có hỗ trợ giao thức thực sự (ưu tiên RESP3 ở môi trường tương thích), kiểm tra race giữa GET và invalidation, flush cache khi reconnect/failover, đặt local TTL tối đa và giới hạn heap. **Pipelining** giảm số lượt chờ của các lệnh vẫn được gửi; **client-side caching** tránh gửi các lượt đọc được phục vụ từ local cache. Hai cách bổ trợ nhau, không thay thế yêu cầu về tính đúng đắn, bảo mật và quan sát vận hành.

### Tài liệu tham khảo

- Redis Docs — [Client-side caching introduction](https://redis.io/docs/latest/develop/clients/client-side-caching/).
- Redis Docs — [Client-side caching reference](https://redis.io/docs/latest/develop/reference/client-side-caching/).
- Redis Commands — [CLIENT TRACKING](https://redis.io/docs/latest/commands/client-tracking/), [CLIENT TRACKINGINFO](https://redis.io/docs/latest/commands/client-trackinginfo/), [CLIENT CACHING](https://redis.io/docs/latest/commands/client-caching/).
- Redis Docs — [Jedis connection and client-side caching](https://redis.io/docs/latest/develop/clients/jedis/connect/).
- Redis Docs — [Redis Software/Cloud client-side caching compatibility](https://redis.io/docs/latest/operate/rs/references/compatibility/client-side-caching/).
