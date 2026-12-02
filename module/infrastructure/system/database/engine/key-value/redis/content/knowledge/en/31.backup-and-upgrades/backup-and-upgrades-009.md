# Di chuyển dữ liệu bằng DUMP, RESTORE hoặc MIGRATE trong Redis

## 1. Bối cảnh và mục tiêu bài học

Redis lưu trữ dữ liệu dưới nhiều cấu trúc như String, Hash, List, Set, Sorted Set, Streams; ứng dụng Java có thể cần **đưa một số key từ instance Redis này sang instance khác** trong quá trình phân tách dịch vụ, thay đổi hạ tầng, nâng cấp hệ thống hoặc tái tổ chức keyspace.

Đối với **một key**, Redis có hai cách tiếp cận chính:

- **`DUMP` + `RESTORE`:** ứng dụng hoặc công cụ lấy payload nhị phân từ source rồi tái tạo key ở target.
- **`MIGRATE`:** Redis source tự kết nối target, thực hiện các bước tương tự DUMP/RESTORE và **xóa source sau khi đích xác nhận thành công**, trừ khi chỉ định `COPY`.

Những thao tác này rất hữu ích, nhưng **không thay thế kế hoạch backup toàn bộ hệ thống** và không tự bảo đảm tính nhất quán của một luồng nghiệp vụ đang liên tục ghi vào Redis.

Bài thuộc chương **Sao lưu và nâng cấp** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, gắn với kiến thức thiết kế key/TTL, replication, Redis Cluster, persistence, Java client và chẩn đoán vận hành.

Sau khi học, bạn có thể:

1. Phân biệt chuyển **một key/một nhóm key** với backup RDB/AOF, replication và resharding Redis Cluster.
2. Giải thích payload của `DUMP`, tính nhị phân, checksum, RDB version và **việc không chứa expire metadata**.
3. Thực hiện `RESTORE` với TTL tương đối, `ABSTTL` và `REPLACE`; hiểu `BUSYKEY`.
4. Sử dụng `PTTL` và `PEXPIRETIME` để quản lý vòng đời key khi sao chép.
5. Giải thích cú pháp `MIGRATE` và các tùy chọn `COPY`, `REPLACE`, `KEYS`, `AUTH`/`AUTH2`.
6. Nhận diện `OK`, `NOKEY`, `IOERR`, timeout và **trạng thái nguồn/đích không rõ** sau lỗi truyền.
7. Xây dựng công cụ Java/Jedis chuyển key mà không phá payload nhị phân.
8. Thiết kế **preflight, đối soát, freeze writes, rollback, canary, observability và cutover**.
9. Đánh giá memory, latency, TTL race, ACL/TLS và khác biệt phiên bản Redis trước khi chạy.
10. Phân biệt Redis standalone/Sentinel với Redis Cluster, không tự dùng `MIGRATE` làm “cluster rebalance”.
11. Thực hành các lệnh trên **hai Redis lab độc lập**, có key test, không đụng dữ liệu production.
12. Đưa ra quyết định: khi nào dùng `MIGRATE`, khi nào cần ứng dụng dual-write hoặc quy trình backup/restore khác.

> **Cảnh báo:** `MIGRATE` mặc định có thể **xóa key nguồn** sau khi target xác nhận RESTORE; `RESTORE ... REPLACE` có thể **ghi đè key đích**. Mọi ví dụ thay đổi dữ liệu chỉ thực hiện trên lab hoặc theo change plan được phê duyệt. Không dùng key nghiệp vụ đang có traffic thật để thử lệnh.

## 2. Bức tranh ba công cụ và điều chúng không bảo đảm

```text
                          Source Redis
                           key -> value
                                |
               +----------------+----------------+
               |                                 |
             DUMP                              MIGRATE
               |                                 |
       RESP bulk bytes                          |
               |                         Redis source kết nối
       Công cụ/ứng dụng Java                 Redis target
               |                                 |
             RESTORE                              |
               |                     DUMP + RESTORE tại target
               v                                 |
          Target Redis                  target OK -> source DEL
                                         (trừ tùy chọn COPY)
```

### 2.1. Bảng lựa chọn nhanh

| Nhiệm vụ | Công cụ phù hợp | Vì sao |
| --- | --- | --- |
| Lấy snapshot **giá trị một key** | `DUMP` | Trả payload nhị phân Redis-specific |
| Tái tạo key từ payload | `RESTORE` | Deserialize ra data type tương ứng |
| Sao chép một key và giữ nguồn | `DUMP` + `RESTORE` hoặc `MIGRATE ... COPY` | Không xóa key nguồn |
| Di chuyển một key và xóa nguồn sau khi đích OK | `MIGRATE` không `COPY` | Redis phối hợp việc gửi/nhận rồi DEL |
| Di chuyển nhiều key trong một lệnh | `MIGRATE ... KEYS ...` | Pipelining nhiều key trong một invocation |
| Chuyển cả hàng triệu key | Migration plan có batching/SCANNING, copy/cutover phù hợp | Tránh lệnh dài và blocking/timeout |
| Khôi phục toàn Redis từ bản sao lưu | RDB/AOF/backup chính thức | Giữ scope lớn hơn key-level payload |
| Thay primary khi primary chết | Replication/Sentinel/Cluster failover | Không phải công việc của MIGRATE |
| Cân bằng slot Redis Cluster | Resharding/cluster orchestration hợp lệ | Phải cập nhật slot ownership và redirect |

### 2.2. Không đồng nhất “sao lưu” với DUMP

Một `DUMP` không phải một backup chiến lược vì:
- Chỉ chứa **giá trị của một key**, không tự chứa tên key.
- **Không chứa TTL/expire metadata**.
- Không tự bao gồm các key liên quan, user ACL, Redis config hoặc cluster topology.
- Không tạo ảnh chụp nhất quán của hàng nghìn key nếu ứng dụng vẫn ghi.
- Phải dùng đúng cơ chế truyền/lưu binary và lưu metadata riêng nếu cần phục hồi lâu dài.
- Format có version/checksum, không phải chuẩn độc lập Redis mãi mãi.
- Không bảo đảm bảo vệ trước lỗi ổ đĩa, sự cố region hoặc mất backup storage.

Khi mục tiêu là RPO/RTO, retention, disaster recovery, hãy thiết kế backup RDB/AOF, bản sao ngoài máy, kiểm tra restore và replica/failover đúng SLA.

## 3. DUMP: trả về những gì?

Cú pháp:

```redis
DUMP key
```

Ví dụ trên Redis lab:

```redis
SET demo:move:source "hello" EX 600
DUMP demo:move:source
```

`DUMP` trả về **một RESP bulk string chứa bytes nhị phân**. Khi redis-cli hiển thị payload, có thể xuất hiện các ký tự escaped như `\\x00`; đó chỉ là **cách hiển thị**, không phải chuỗi JSON/UTF-8 cần tự copy bằng tay.

### 3.1. Payload là Redis-specific binary format

Một payload của DUMP chứa thông tin serial hóa value, dùng cùng dạng biểu diễn cơ bản của RDB, cùng checksum 64-bit và thông tin RDB version để xác minh khi RESTORE.

```text
          DUMP key
             |
             v
  [ serialized value ... ]
  [ RDB version metadata ]
  [ checksum ]
             |
             v
  RESP bulk bytes (opaque)
```

Sơ đồ mang tính mô hình; **không** dùng để tự parse hoặc ghép payload ở production.

### 3.2. DUMP không chứa TTL

Đây là bẫy quan trọng nhất:

```redis
SET demo:move:ttl "short-lived" PX 120000
DUMP demo:move:ttl
PTTL demo:move:ttl
```

DUMP chỉ trả binary representation của value. Để giữ thời hạn, ứng dụng phải **đọc `PTTL` hoặc `PEXPIRETIME` riêng** rồi truyền TTL thích hợp cho RESTORE.

Không được giả định RESTORE có thể “phát hiện lại TTL” từ payload.

### 3.3. Nếu key không tồn tại

```redis
DUMP demo:move:not-found
```

Kết quả là nil/null. Không tạo một payload rỗng giả để RESTORE; phải xem đây là key không tồn tại và xử lý ở migration report.

### 3.4. Không dùng String để chứa payload

Sai về mặt dữ liệu:

```java
byte[] payload = source.dump("demo:move:source");
String text = new String(payload);       // Có thể làm hỏng binary
byte[] roundtrip = text.getBytes();      // Không bảo đảm giống payload
```

Đúng:

```java
byte[] payload = source.dump("demo:move:source");
target.restore("demo:move:target", 0L, payload);
```

Giữ **nguyên byte array**, không qua UTF-8 string, JSON hay Base64 rồi chuyển ngược sai cách. Base64 chỉ dùng khi bạn chủ động thiết kế một container/storage transport phù hợp, có checksum và metadata riêng.

### 3.5. Không coi DUMP là lệnh miễn phí

Với key rất lớn, serializing cần thời gian CPU, RAM tạm và tạo lưu lượng network; DUMP có thể làm tăng latency trên Redis event loop. Trước khi xử lý key hàng trăm MB, hãy đo `MEMORY USAGE`/`TYPE`, kích thước RESP, băng thông và load test.

## 4. TTL: vì sao phải đọc và chuyển cùng payload?

`RESTORE` nhận tham số TTL **tính bằng mili giây** (khác `EXPIRE` thường dùng giây). Nếu truyền `0`, key được tạo **không có expiration**.

Các kết quả `PTTL` thường gặp:

| `PTTL key` | Diễn giải | Quyết định |
| ---: | --- | --- |
| `-2` | Key không còn tồn tại | Bỏ qua, không restore từ dữ liệu cũ |
| `-1` | Key tồn tại, không có expire | RESTORE với ttl `0` |
| `0` | Key gần hết hạn (còn dưới 1 ms hoặc sát biên) | Đánh giá race; không biến thành persistent key |
| Giá trị dương | Thời gian còn lại, mili giây | Dùng TTL phù hợp và xét thời gian truyền |

### 4.1. Đọc DUMP rồi PTTL có race

```text
T0: source DUMP key  -> bytes A
T1: ứng dụng khác SET key -> value B
T2: source PTTL key  -> TTL của B
T3: target RESTORE  -> value A + TTL của B
```

Vì DUMP và PTTL là **hai lệnh riêng**, chúng không tạo một snapshot thống nhất khi key đang bị sửa.

Ngược lại, nếu đọc `PTTL` trước `DUMP`, key có thể expire hoặc thay đổi trong khoảng giữa. Đổi thứ tự **không giải quyết đầy đủ vấn đề concurrency**.

### 4.2. TTL tương đối bị tiêu hao trong lúc chuyển

Giả sử key còn 5 giây ở source:

```text
12:00:00 PTTL = 5000 ms
12:00:03 target RESTORE key 5000 payload
12:00:08 target key mới hết hạn
```

Tại thời điểm restore, nếu bạn truyền nguyên `5000`, thời hạn target **muộn hơn khoảng 3 giây** so với source.

Điều này có thể chấp nhận với cache nhưng nguy hiểm cho token, lease hoặc session cần expire không muộn hơn deadline gốc.

### 4.3. Giữ hạn tuyệt đối với PEXPIRETIME và ABSTTL

Redis 7.0+ có:

```redis
PEXPIRETIME demo:move:ttl
```

Lệnh trả **Unix timestamp mili giây** của expiration, hoặc `-1` khi không có expire, `-2` khi không tồn tại.

Kết hợp với `RESTORE ... ABSTTL` (có từ Redis 5.0) có thể truyền deadline tuyệt đối:

```redis
RESTORE demo:move:target <unix-expire-ms> <binary-payload> ABSTTL
```

Đây là **mẫu cú pháp** vì binary payload không thể thay bằng literal `<binary-payload>`. Thực hiện qua client hỗ trợ truyền bytes hoặc cơ chế di chuyển đã kiểm thử.

Với key không có expire, truyền ttl `0`. Với expiration timestamp đã qua hoặc sát hiện tại, không phục hồi thành key “sống thêm” ngoài mục tiêu nghiệp vụ; xác định policy **skip/expire/reconcile**.

### 4.4. ABSTTL vẫn không làm DUMP và deadline atomic

Một phiên khác có thể thay value/TTL giữa hai lệnh. `ABSTTL` chỉ xử lý tốt hơn **deadline drift**, không cung cấp snapshot nguyên tử của value+expire metadata giữa hai Redis instances.

Nếu cần consistency mạnh, phải **quiesce writes**, khóa theo protocol ứng dụng hoặc dùng chiến lược source of truth/versioning có thể đối soát.

## 5. RESTORE: tạo key từ binary payload

Cú pháp chính thức:

```redis
RESTORE key ttl serialized-value [REPLACE] [ABSTTL] [IDLETIME seconds] [FREQ frequency]
```

Tham số:

| Tham số | Ý nghĩa |
| --- | --- |
| `key` | Tên key sẽ tạo ở Redis đích |
| `ttl` | TTL tương đối (ms), `0` là không expire |
| `serialized-value` | Binary payload từ `DUMP` |
| `REPLACE` | Cho phép ghi đè key đích đã tồn tại |
| `ABSTTL` | Hiểu `ttl` là Unix timestamp **ms** tuyệt đối |
| `IDLETIME seconds` | Đặt idle time metadata dùng cho LRU |
| `FREQ frequency` | Đặt access frequency metadata dùng cho LFU |

### 5.1. Các trường hợp RESTORE

- Target chưa có key, payload hợp lệ → trả `OK`, tạo key.
- Target có key, không `REPLACE` → trả lỗi `BUSYKEY` (target key is busy).
- Target có key và `REPLACE` → key cũ bị **thay thế**.
- Payload checksum sai/RDB version không tương thích → trả lỗi, không phục hồi value như kỳ vọng.
- TTL bằng 0 → key **không có expire** dù source trước đó từng có TTL.
- TTL dương → key sẽ expire theo giá trị được truyền, không theo source tự động.

### 5.2. RESTORE có thể tốn CPU

Redis cần deserialize và tạo cấu trúc tương ứng; với Hash/Set/Sorted Set/Stream cực lớn, chi phí có thể lớn đáng kể. `RESTORE` thuộc nhóm command có thể ảnh hưởng latency; không nên gửi một key hàng trăm MB trong giờ cao điểm mà không load test và capacity plan.

### 5.3. IDLETIME và FREQ không phải TTL

`IDLETIME`/`FREQ` đặt metadata liên quan eviction policy (LRU/LFU). Chúng **không** thay đổi TTL và không bảo đảm target bị evict giống source. Nếu dự án cần giữ access statistics, phải xem server version, eviction policy và API có hỗ trợ; không tự coi DUMP lưu đầy đủ LRU/LFU history.

### 5.4. RESTORE không thực thi business merge

Nếu target đang có version mới hơn còn payload DUMP lấy từ source cũ, `RESTORE ... REPLACE` **ghi đè** target, không tự so version hoặc merge JSON/Hash.

Vì vậy, lệnh này **không an toàn** như một cơ chế đồng bộ hai chiều nếu ứng dụng vẫn có thể ghi vào cả hai bên.

## 6. BUSYKEY và quyết định có được REPLACE không

Ví dụ:

```text
Source: order:42 = PENDING (version=3)
Target: order:42 = PAID    (version=4)

RESTORE order:42 ... (không REPLACE)
-> BUSYKEY

RESTORE order:42 ... REPLACE
-> target có thể thành PENDING
```

`BUSYKEY` không phải lỗi phải “fix bằng REPLACE cho chạy qua”. Nó thường là **tín hiệu có key collision** cần phân loại.

### 6.1. Chính sách ba lựa chọn

1. **Fail on collision:** không REPLACE; ghi nhận conflict, dừng/đối soát.
2. **Skip existing:** bỏ key đích khi đã tồn tại theo quy tắc migration cụ thể.
3. **Replace intentionally:** chỉ ghi đè khi có bằng chứng nguồn đúng và target có thể bỏ, qua change approval.

Nếu target chứa dữ liệu do client khác ghi trong thời gian chuyển, `REPLACE` có thể gây mất dữ liệu nghiệp vụ dù Redis trả `OK`.

### 6.2. EXISTS preflight không loại bỏ race

`EXISTS targetKey` rồi `RESTORE` là hai thao tác riêng. Một client khác có thể tạo targetKey ở giữa. Đừng tự viết fallback “nếu BUSYKEY thì RESTORE REPLACE” mà chưa có policy conflict.

## 7. RDB version, checksum và khả năng tương thích

`DUMP` payload có metadata **RDB version** và checksum; `RESTORE` sẽ kiểm tra trước khi tạo key.

### 7.1. Vì sao cùng là Redis vẫn có thể restore lỗi?

Một source Redis mới có thể tạo serialized format mà target Redis cũ **không hiểu**. Không thể suy rằng DUMP trên version bất kỳ luôn RESTORE được ở version khác.

Trước khi migration:
- Ghi Redis source/target version.
- Kiểm tra module/data type cần thiết trên target.
- Chạy canary DUMP/RESTORE trên **một key thử đại diện**, không có dữ liệu quan trọng.
- Kiểm tra TTL và encoding sau restore.
- Xác minh API/client không đổi bytes.
- Không chọn kiểu “source mới hơn target nên vẫn ổn” nếu chưa có compatibility test.

### 7.2. Checksum bảo vệ gì?

Checksum phát hiện **payload bị hỏng** trong quá trình truyền/lưu hoặc bị chỉnh sửa không nhất quán. Nó không chứng minh:
- Payload chứa đúng version nghiệp vụ.
- Target đủ memory.
- ACL đã cho phép lệnh.
- Source và target đã ngừng nhận write.
- Multi-key transaction được chuyển nguyên tử.

Không tự sửa checksum hoặc ghép byte để vượt kiểm tra version; cần quy trình nâng cấp và chuyển đổi phù hợp.

### 7.3. Các Redis module có thể cần điều kiện riêng

Nếu một key thuộc RedisJSON, Search index metadata hay module type khác, khả năng phục hồi phụ thuộc target có module/type serializer tương thích. Không coi “cả hai đều Redis” là đủ.

Một số Redis managed service có hạn chế hỗ trợ DUMP/RESTORE hoặc MIGRATE theo gói dịch vụ; kiểm tra quyền và sản phẩm thực tế trước khi chạy.

## 8. MIGRATE: Redis source tự chuyển key sang target

Cú pháp:

```redis
MIGRATE host port key destination-db timeout [COPY] [REPLACE] [AUTH password | AUTH2 username password] [KEYS key [key ...]]
```

Trong đó:
- Lệnh được gửi đến **Redis source**.
- `host port` là **Redis target** mà **source server** sẽ mở connection đến.
- `key` là key đơn lẻ cần chuyển; dùng `""` nếu chọn chế độ `KEYS` nhiều key.
- `destination-db` là DB index ở target.
- `timeout` là timeout truyền tính bằng **mili giây**; Redis mô tả chủ yếu là thời gian idle tối đa của đường truyền.
- `COPY` giữ key ở source sau khi chuyển.
- `REPLACE` cho phép ghi đè key đã có ở target.
- `AUTH`/`AUTH2` xác thực source server với target nếu target yêu cầu.

### 8.1. Sơ đồ nội bộ của MIGRATE

```text
Client / admin -> MIGRATE trên SOURCE
                    |
                    v
           DUMP serializes key
                    |
          Redis source mở kết nối
                 tới target
                    |
                    v
             TARGET RESTORE
                    |
                +---+---+
                |       |
             target OK  Error/timeout
                |       |
           SOURCE DEL   Không thể coi
           (nếu !COPY) outcome đã rõ
                |
                v
               OK
```

Redis mô tả `MIGRATE` là chuyển key mang tính **atomic** giữa hai instance trên đường thành công, theo nghĩa key được chuyển và xóa nguồn theo quy trình. Nhưng không được mở rộng điều này thành **distributed transaction** của toàn bộ dataset hoặc bảo đảm khi timeout.

### 8.2. Lệnh cơ bản trong lab

Giả sử có hai Redis standalone lab:

```text
Source: 127.0.0.1:6379
Target: 127.0.0.1:6380
DB index: 0
```

Trong kết nối tới source:

```redis
SET demo:migrate:move:1 "from-source" EX 180
MIGRATE 127.0.0.1 6380 demo:migrate:move:1 0 3000
```

Nếu thành công, nguồn thường không còn key này; target có key được RESTORE với expiration phù hợp.

**Không chạy MIGRATE trên Redis production có key thật**, vì mặc định di chuyển **và xóa nguồn**.

### 8.3. Tại sao timeout không phải “thời lượng toàn lệnh”?

Theo Redis, timeout của MIGRATE là khoảng **idle tối đa ở các điểm truyền thông với target**, không nhất thiết tổng thời gian hoàn tất chuyển toàn bộ dữ liệu.

Với key lớn hoặc nhiều key, tổng thời gian có thể vượt con số timeout nếu data transfer tiếp tục tiến triển. Nên giới hạn batch/key size và quan sát latency, thay vì coi `timeout=3000` nghĩa lệnh chắc chắn trả trong 3 giây.

## 9. MIGRATE COPY: sao chép, không xóa source

Ví dụ trong **source Redis lab**:

```redis
SET demo:migrate:copy:1 "keep-source" EX 240
MIGRATE 127.0.0.1 6380 demo:migrate:copy:1 0 3000 COPY
```

Khi thành công:
- Source vẫn giữ key `demo:migrate:copy:1`.
- Target có bản sao key, với TTL được MIGRATE xử lý.
- Từ thời điểm này, **hai key có thể phân kỳ** nếu ứng dụng tiếp tục ghi một hoặc cả hai nơi.

`COPY` không thiết lập replication, CDC hay dual-write tự động. Nó chỉ giữ lại source.

### 9.1. Khi nào nên dùng COPY?

- Thử canary trước khi cutover.
- Di chuyển cache có thể tái tạo và vẫn muốn rollback.
- Chuẩn bị target trước khi dừng ghi.
- So sánh dữ liệu nguồn/đích trong cửa sổ tạm thời.

### 9.2. Khi nào COPY không đủ?

Nếu source đang nhận write liên tục, snapshot tại T0 sẽ cũ dần sau T0. Muốn chuyển workflow quan trọng, phải có bước **quiesce writes/delta replay/version reconciliation** trước khi client chuyển hẳn target.

## 10. MIGRATE REPLACE: xử lý collision có chủ đích

Ví dụ trong lab, target cố ý có key cùng tên:

```redis
SET demo:migrate:copy:1 "existing-target"
```

Nếu chạy lại `MIGRATE` **không REPLACE**, target có thể từ chối vì key đã tồn tại.

Khi có phê duyệt rõ rằng target được ghi đè:

```redis
MIGRATE 127.0.0.1 6380 demo:migrate:copy:1 0 3000 COPY REPLACE
```

**REPLACE không tự so data version, không merge và không kiểm tra requestId.**

### 10.1. Không bao giờ auto-REPLACE chỉ vì retry

Nếu MIGRATE lần đầu timeout sau khi target đã nhận key, lần retry không REPLACE có thể báo BUSYKEY. Đây là dấu hiệu cần **kiểm tra trạng thái ở cả hai phía**, không phải bằng chứng phải REPLACE mù.

Đặc biệt nếu target đã bắt đầu nhận write mới sau cutover, REPLACE từ source cũ có thể hủy thay đổi mới nhất.

## 11. MIGRATE KEYS: nhiều key trong một lệnh

Từ các phiên bản có hỗ trợ `KEYS`, có thể di chuyển danh sách key trong một invocation:

```redis
MIGRATE 127.0.0.1 6380 "" 0 3000 COPY KEYS demo:migrate:k1 demo:migrate:k2 demo:migrate:k3
```

**Điểm quan trọng:** khi dùng `KEYS`, đối số `key` đơn lẻ phải là chuỗi **rỗng `""`**. Nếu điền key khác và đồng thời thêm `KEYS`, command có thể không hợp lệ.

### 11.1. Vì sao KEYS hữu ích?

Redis có thể pipeline chuyển nhiều key trong một lệnh, tránh phải thực hiện connection/setup đầy đủ cho từng key và tăng throughput cho batch nhỏ.

### 11.2. KEYS không đồng nghĩa một transaction nghiệp vụ đa key

- Một lệnh MIGRATE nhiều key không bảo đảm các command ứng dụng khác trên hai Redis dừng ghi.
- Không tạo transaction ACID xuyên hai Redis servers.
- Không tự di chuyển các key phụ có liên hệ nếu chưa liệt kê.
- Khi lỗi/timeout, cần kiểm kê trạng thái từng key theo quy trình chứ không giả định cả batch thành công hay thất bại đồng loạt.

### 11.3. Giới hạn batch

Không gửi hàng trăm nghìn key trong một `MIGRATE ... KEYS` đơn lẻ mà chưa benchmark. Chia batch theo:
- Tổng payload bytes.
- Số key.
- Độ lớn key lớn nhất.
- TTL còn lại.
- Latency SLO.
- Băng thông/CPU/cluster bus và load Redis target.

Tốt hơn là dùng batching có thể **tạm dừng, checkpoint, kiểm toán và chạy lại có điều kiện**.

## 12. MIGRATE AUTH, AUTH2 và ACL

Khi target yêu cầu xác thực:

```redis
MIGRATE 127.0.0.1 6380 demo:migrate:1 0 3000 COPY AUTH LAB_ONLY_PASSWORD
```

Với named ACL user trên Redis 6+:

```redis
MIGRATE 127.0.0.1 6380 demo:migrate:1 0 3000 COPY AUTH2 svc_migration LAB_ONLY_SECRET
```

- `AUTH` cung cấp một password cho target, thường phù hợp user `default` tương thích cũ.
- `AUTH2` cung cấp username + password cho target.
- Hai tùy chọn **loại trừ nhau**.
- User ở source cần quyền thực hiện `MIGRATE`; user target phải cho phép những command Redis cần trong quá trình restore và chọn DB theo triển khai.
- Production phải bảo vệ secret khỏi history, log và command tracing.

### 12.1. Quyền trên target không giống quyền đọc

Một user `svc_migration` dùng cho target có thể cần `RESTORE`, `SELECT` (nếu có DB selection) và các command handshake theo implementation, cùng key pattern đúng namespace. Đây là **quyền ghi mạnh**, không cấp cho user chỉ GET cache.

### 12.2. Source phải đi được tới target

Khác với Java `DUMP` rồi `RESTORE` (client kết nối hai Redis), `MIGRATE` yêu cầu **source Redis process mở TCP/TLS connection tới target**. Firewall/routing/NAT/Service Mesh có thể cho Java→target nhưng lại chặn Redis source→target.

Sơ đồ:

```text
Java admin tool
    |
    v
Source Redis -----------------> Target Redis
             server-to-server
                 network path
```

Nếu source không đi được target, tăng timeout hoặc cấp quyền ACL cho Java **không tự giải quyết lỗi mạng**.

### 12.3. TLS và managed service caveat

Cách MIGRATE tự mở connection đến target có thể không phù hợp một số mô hình TLS-only/proxy/managed Redis; cú pháp command không cung cấp một switch TLS chung cho mọi topology. **Kiểm thử rõ khả năng transport/ACL của đúng phiên bản và môi trường**. Nếu hệ thống yêu cầu TLS end-to-end mà MIGRATE không hỗ trợ đường truyền phù hợp, dùng Java client TLS ở hai phía hoặc migration tool chính thức thay vì hạ chính sách TLS.

### 12.4. Bảo vệ quyền và network

- Chỉ admin/migration job được cấp `+migrate`.
- Hạn chế outbound Redis source→target bằng network policy khi không cần migration.
- Không cấp `+@all` cho runtime user.
- Không đưa password vào command arguments ghi lại trong audit/log ngoài ý muốn.
- Thu hồi user/secret migration sau khi kết thúc.
- Đảm bảo người quản lý có thể dừng job trước khi gây quá tải.

## 13. IOERR và timeout: kết quả chuyển key không chắc chắn

Redis mô tả `MIGRATE` là **atomic trong đường thành công**: Redis source gửi dữ liệu, đợi target xác nhận rồi mới xóa source nếu không có `COPY`. Tuy vậy, khi gặp lỗi truyền thông `IOERR`, ứng dụng không được suy rằng “không có gì đã xảy ra”.

Hai khả năng Redis nêu rõ khi lỗi I/O/timeout là:

1. Key chỉ tồn tại ở source.
2. Key tồn tại ở **cả source và target**.

```text
T0  Source K=v1, target chưa có K
T1  MIGRATE gửi DUMP/RESTORE
T2  Target đã tạo K=v1
T3  Response bị mất trước khi source nhận
T4  Source báo IOERR, vẫn có K
T5  Target cũng có K
```

Nếu code retry với `REPLACE` không kiểm tra, nó có thể ghi đè giá trị mới được cập nhật ở target sau T2. Nếu tự `DEL` source ngay, bạn có thể xóa điểm rollback duy nhất.

### 13.1. Quy tắc sau lỗi IOERR

- Ghi status `UNKNOWN` thay vì `FAILED_NOTHING_CHANGED`.
- Giữ request/migration ID, source/target, tên key đã redact, timestamp.
- Tạm dừng retry hoặc cleanup đối với key bị ảnh hưởng.
- Đọc `EXISTS`, `TYPE`, `PTTL` và **version/value nghiệp vụ** từ hai phía.
- Nếu target đã bắt đầu nhận write mới, không tự `REPLACE` bằng payload cũ.
- Chọn skip/replace/delete/retry theo policy có phê duyệt và có thể đối soát.
- Với dữ liệu tài chính, session quan trọng hoặc event, dựa vào source of truth/event log nếu cần.

### 13.2. Timeout ở client khác IOERR ở server

Nếu client Java gửi lệnh MIGRATE rồi **mất kết nối tới source trước khi nhận response**, kết quả cũng không chắc chắn: Redis source có thể đã hoàn tất lệnh. Một ngoại lệ socket ở Java không chứng minh source chưa xóa key.

### 13.3. MIGRATE không phải distributed transaction của ứng dụng

Một lần MIGRATE trả OK **không** bảo đảm đồng bộ nguyên tử những key liên quan, không fence mọi writer, không cung cấp two-phase commit khi network partition, và không bảo đảm durability sau failover khi Redis dùng replication bất đồng bộ.

## 14. Phân loại NOKEY, BUSYKEY và những lỗi khác

| Phản hồi | Diễn giải đầu tiên | Hành động |
| --- | --- | --- |
| `OK` | Command đã hoàn tất theo giao thức | Xác minh target, TTL, source và business consistency |
| `NOKEY` | Không thấy key trong source cho lệnh đó | Kiểm tra expire, DB index, owner hoặc worker khác |
| `IOERR` | Lỗi I/O/timeout; có thể có hai bản | Dừng auto-retry, kiểm tra source/target |
| `BUSYKEY` | Target đã có key, không cho REPLACE | Phân loại collision/version |
| `WRONGPASS`/`NOAUTH` | Target/source authentication không phù hợp | Kiểm tra AUTH2, ACL, secret |
| `NOPERM` | Lệnh hoặc key namespace bị chặn | Cấp đúng quyền theo migration contract |
| Lỗi checksum/RDB version | Payload không được chấp nhận | Xem compatibility, không sửa bytes thủ công |
| OOM/eviction | Target thiếu RAM hoặc policy memory | Capacity planning, không tăng maxmemory tùy tiện |
| Socket timeout Java | Có thể đã thực thi mà reply mất | Outcome unknown, đối soát |

### 14.1. NOKEY có thể là trạng thái bình thường

Khi key sắp hết TTL, nó có thể expire giữa `SCAN` và `MIGRATE`. Nếu contract cho phép, ghi nhận `EXPIRED/SKIPPED`; không tạo key thay thế rỗng và không tự retry đến vô hạn.

### 14.2. BUSYKEY có thể báo một phiên bản mới

Giả sử target `order:42` là `PAID v4`, source `PENDING v3`. `RESTORE ... REPLACE`/`MIGRATE ... REPLACE` có thể làm target lùi phiên bản, dẫn đến lỗi nghiệp vụ. Cần policy conflict theo version, không dùng REPLACE chỉ để đạt throughput.

### 14.3. Đừng chuyển lỗi Redis thành cache miss

Nếu target chưa sẵn sàng hoặc Redis trả OOM/NOPERM, code Java không nên catch mọi exception rồi trả `null`; điều đó biến sự cố hạ tầng thành “dữ liệu không tồn tại”.

## 15. Preflight: những gì cần xác minh trước khi di chuyển

Trên **cả source và target**, dùng các lệnh quan sát theo quyền được cấp:

```redis
INFO server
INFO replication
INFO persistence
INFO memory
INFO stats
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

### 15.1. Ma trận kiểm tra

| Kiểm tra | Vì sao |
| --- | --- |
| Redis version/RDB compatibility | Target có thể không đọc payload do source mới tạo |
| Data types/module | Module-specific values cần module hỗ trợ tương thích |
| Maxmemory/headroom | RESTORE có thể OOM, COPY tạm giữ hai bản |
| Eviction policy | Target có thể evict key ngay sau chuyển |
| RDB/AOF | Bản sao vừa chuyển cần độ bền theo SLA |
| Replication lag | Target failover có thể mất write vừa RESTORE |
| AUTH2/ACL | Target cho phép RESTORE/key pattern nào |
| Network/TLS | Redis source có mở connection được tới target không |
| DB index | Standalone có thể nhiều DB; Cluster chỉ DB 0 |
| Key collision/version | Target đã tồn tại dữ liệu mới hơn chưa |
| Source writers | Có thể freeze writes/delta reconcile không |
| Rollback | Nếu source bị DEL, có backup/quy trình quay lại không |

### 15.2. Kiểm tra key đại diện

```redis
TYPE demo:move:sample
PTTL demo:move:sample
MEMORY USAGE demo:move:sample
OBJECT ENCODING demo:move:sample
```

Kiểm tra String, Hash, List, Set, Sorted Set, Stream và module type nếu có. Không đo kích thước key lớn bằng giả định "mọi key nhỏ hơn 1 KB".

### 15.3. Không chạy cùng lúc với incident chưa ổn định

Nếu Sentinel đang switch-master liên tục, Cluster đang `fail`, AOF rewrite thất bại hoặc replication lag cao, việc chuyển key có thể tăng rủi ro mất dữ liệu. Dừng để xử lý tình trạng hệ thống trước khi tiếp tục.

## 16. Redis Cluster: di chuyển key khác với resharding slot

Redis Cluster dùng **16.384 hash slot**, mỗi key thuộc một slot với một primary owner. `MIGRATE` tự nó không thay đổi **slot ownership** trong Cluster.

```text
Redis Cluster bình thường:
  Slot 8400 -> Primary A

Dùng MIGRATE thủ công:
  Key thuộc slot 8400 được đặt lên Primary B
  Nhưng slot 8400 vẫn được định tuyến tới A
  => client không tự biết key ở B
```

### 16.1. Phải phối hợp cluster migration protocol

Resharding hợp lệ gồm bước chuẩn bị owner nguồn/đích, trạng thái `MIGRATING`/`IMPORTING`, chuyển key, đổi ownership, cập nhật epoch và client redirect `ASK`/`MOVED`.

Redis có `RESTORE-ASKING` dành cho đường di chuyển cluster nội bộ; không dùng nó như RESTORE thông thường trong application.

### 16.2. Dùng công cụ đúng mục tiêu

```bash
redis-cli --cluster check 127.0.0.1:7000
redis-cli --cluster reshard 127.0.0.1:7000
```

`check` giúp quan sát; `reshard` **thay đổi topology và di chuyển dữ liệu**. Chỉ chạy reshard theo kế hoạch được duyệt; không tự gọi `CLUSTER SETSLOT` hay `RESTORE-ASKING` để “chữa MOVED”.

### 16.3. Cluster chỉ hỗ trợ DB 0

Ở Redis standalone, MIGRATE có thể dùng đích DB index khác 0 nếu được cấu hình/hỗ trợ. Redis Cluster chỉ dùng DB 0; không cố migrate vào DB 1 rồi xem đó là namespace mới của cluster.

### 16.4. Import standalone vào Cluster cần workflow riêng

Redis CLI có công cụ `--cluster import` cho một số luồng nhập dữ liệu vào Cluster có sẵn; lệnh có thể **di chuyển/xóa keys nguồn**. Phải đánh giá key naming, hash tags, conflicts, TTL, versions, ACL, source/target transports và client routing trước khi chạy.

### 16.5. Hash tags và nhiều key

Nếu ứng dụng dùng `{tenant42}` để giữ nhiều key cùng slot cho `MULTI`/Lua, đổi tên key trong migration có thể gây `CROSSSLOT`. Tính `CLUSTER KEYSLOT` khi cần; không thay đổi key format mà chưa kiểm tra atomicity của nghiệp vụ.

## 17. Replication, Sentinel và failover trong migration

`MIGRATE` không cô lập source/target khỏi các failover độc lập.

### 17.1. Source failover giữa chuyển dữ liệu

Source primary có thể đã trả OK cho một số lệnh, nhưng replica được promote chưa có toàn bộ thay đổi. Client Java có thể rớt kết nối giữa lệnh. Cần đối soát target và primary mới của source nếu failover xen vào migration.

### 17.2. Target failover sau RESTORE

Target có thể trả OK khi replica chưa kịp nhận hoặc fsync value. Nếu target primary fail, key mới RESTORE có thể mất theo giới hạn replication async. Không tuyên bố RPO=0 chỉ vì một MIGRATE OK.

### 17.3. Khi nào tạm dừng

- Replication link down hoặc lag quá SLA.
- RDB/AOF báo lỗi.
- Cluster `fail` hoặc reshard còn dở.
- Sentinel liên tục thay primary.
- Target memory sát giới hạn, eviction/OOM.
- Không thể quiesce writers và không có version/event log.
- IOERR/conflict vượt error budget.

### 17.4. WAIT/WAITAOF không thay phép kiểm tra nghiệp vụ

`WAIT`/`WAITAOF` có thể cải thiện mức bảo đảm ACK/fsync ở phạm vi connection/version phù hợp, nhưng không biến migration thành distributed transaction hoặc đảm bảo replica nào sẽ được promote. Không xem chúng là bằng chứng Redis Cluster/Sentinel có linearizability.

## 18. Concurrent writes và quyền sở hữu dữ liệu

`COPY`/DUMP+RESTORE là ảnh chụp **tại thời điểm được thực hiện**, không tạo replication stream.

```text
T0 Source: K=v1
T1 COPY -> Target: K=v1
T2 API Java vẫn SET Source: K=v2
T3 Target còn K=v1
T4 Cutover thiếu delta -> đọc dữ liệu cũ
```

### 18.1. Freeze writes phải bao phủ mọi producer

Không chỉ dừng API HTTP: còn job scheduler, consumer Streams, cron, admin scripts và các service liên quan. Nếu không thể freeze, cần CDC/outbox/event log và reconciliation theo version.

### 18.2. Business versions và fencing

Với dữ liệu quan trọng:
- Có `eventId`/requestId cố định qua retry.
- Giá trị có business version tăng đơn điệu từ nguồn đáng tin.
- Target không được ghi đè phiên bản mới bằng payload cũ.
- Cutover ghi nhận một marker và danh sách request có outcome unknown.
- Đối soát trước khi xóa source.

Redis `REPLACE` không thực hiện version check.

### 18.3. Multi-key invariant

Nếu một order được lưu qua `order:state`, `order:items`, `order:payment`, di chuyển thiếu một key sẽ tạo trạng thái không nhất quán. `MIGRATE ... KEYS` không tự bảo đảm business transaction toàn cục khi nhiều client vẫn có thể ghi.

### 18.4. Vì sao dual-write không mặc nhiên giải quyết?

Ghi source và target có thể thành công một phía, thất bại phía kia; retry và ordering có thể tạo xung đột. Cần idempotency, retry queue, version order và reconciliation rõ ràng. Đừng chỉ thêm hai câu `SET` trong Java rồi gọi là migration an toàn.

## 19. TTL: relative, absolute và expiry race

| Kỹ thuật | Lợi ích | Giới hạn |
| --- | --- | --- |
| `DUMP + PTTL + RESTORE ttl` | Đơn giản và phổ biến | TTL bị kéo dài do transfer delay, race |
| `DUMP + PEXPIRETIME + RESTORE ABSTTL` | Giữ deadline tuyệt đối gần hơn | Phụ thuộc Redis version và đồng hồ; vẫn race |
| `MIGRATE` | Server xử lý việc truyền key kèm expiration | IOERR/timeout/concurrent writes cần xử lý riêng |

### 19.1. Các giá trị cần giữ đúng

- `PTTL=-1` → key tồn tại nhưng không TTL: RESTORE `0`.
- `PTTL=-2` → key không còn: không restore từ payload cũ.
- `PTTL=0` → key sát expire: **không** chuyển thành RESTORE `0`, vì 0 tạo persistent key.
- `PTTL>0` → TTL mili giây; cần xem delay trước khi restore.

### 19.2. ABSTTL tốt hơn khi deadline là bất biến

Với token/session/lease, việc kéo dài TTL vài giây đôi khi không chấp nhận. Khi target hỗ trợ, `PEXPIRETIME` cung cấp deadline và `RESTORE ... ABSTTL` có thể bảo toàn nó tốt hơn. Tuy nhiên source và target cần đồng bộ giờ và phải xử lý key đã hết hạn.

### 19.3. Không biến TTL thành source of truth về quyền

Ngay cả khi ABSTTL đúng, Redis replication/failover, event lag hay ACL không bảo đảm token đã bị revoke trong mọi trường hợp. Những hệ thống nhạy cảm cần policy authorization và dữ liệu nguồn đáng tin riêng.

## 20. Hiệu năng: độ lớn key, event loop và bộ nhớ tạm

`DUMP` cần serialize, `RESTORE` cần deserialize/allocate, `MIGRATE` thêm network I/O và xóa nguồn. Key nhiều MB hoặc cấu trúc hàng triệu phần tử có thể làm tăng Redis latency.

Một job migration nên có:
- Giới hạn số key/batch và tổng bytes/batch.
- Giới hạn key lớn nhất cần xử lý tự động.
- Concurrency và throughput limit.
- Giới hạn thời gian/timeout theo profile đo được.
- Bounded retries, pause/resume/cancel.
- Thống kê lỗi theo key và checkpoint.
- Memory headroom target/replica đủ cho copy-on-write, replication buffers và AOF.

### 20.1. SCAN thay KEYS

Để tìm key trong namespace lớn:

```redis
SCAN 0 MATCH "cache:catalog:*" COUNT 100
```

Tiếp tục theo cursor cho tới khi trả `0`. `COUNT` là gợi ý chứ không phải giới hạn cứng; SCAN có thể trả duplicate và không cho snapshot nhất quán trong khi keyspace thay đổi. Trên Redis Cluster, cần scan **từng primary**, không tự coi một connection bao phủ mọi slot.

### 20.2. COPY tăng sử dụng bộ nhớ hệ thống

Trong giai đoạn copy, source và target cùng giữ dữ liệu. Target còn tốn RAM cho client buffers/AOF/replica và COW. Không sizing chỉ bằng `used_memory_dataset`; so `INFO memory`, `maxmemory` và host/container RSS.

### 20.3. Không chuyển một key cực lớn bằng batch mặc định

Nếu `MEMORY USAGE` một key là hàng trăm MB, cần thử trên lab với kích thước thực và đo p99 latency. Có thể phải đổi schema, tách key hoặc chọn maintenance window. `MIGRATE` với timeout nhỏ **không biến thao tác lớn thành non-blocking**.

## 21. Manifest và ghi nhận kết quả theo key

Một migration plan có thể lưu **metadata** (không lưu plaintext payload nhạy cảm):

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `migration_id` | `catalog-2026-q4` | Nhận diện đợt di chuyển |
| `source/target` | `redis-a`/`redis-b` | Phạm vi instance |
| `namespace` | `cache:catalog:*` | Chỉ phần được phép |
| `key_hash` | Hash/ID đã bảo vệ | Không bắt buộc xuất raw key |
| `source_type` | `hash` | Kiểm tra kiểu dữ liệu |
| `source_ttl` | `300000` | TTL lúc khảo sát |
| `business_version` | `42` | So sánh phiên bản |
| `action` | COPY/MOVE/SKIP | Quy tắc |
| `result` | OK/IOERR/BUSYKEY | Kết quả command |
| `verify_status` | verified/unknown | Sau đối soát |
| `timestamp` | UTC | Điều tra race |

### 21.1. Trạng thái cần phân biệt

- `COPIED_VERIFIED`: target có nội dung theo chính sách, source còn.
- `MOVED_VERIFIED`: target đúng và source đã chuyển/xóa theo chính sách.
- `SKIPPED_EXPIRED`: source key đã hết hạn.
- `CONFLICT`: target tồn tại và chưa có quyết định replace/skip.
- `UNKNOWN`: I/O/timeout/role changes, cần điều tra.

### 21.2. Không log raw DUMP

Payload có thể chứa session, token và PII. Nếu cần lưu payload dài hạn phải dùng backup storage mã hóa và policy truy cập/retention riêng; bài này không khuyến nghị ghi raw payload vào logs.

## 22. Cutover plan an toàn

```text
Inventory -> Preflight -> Canary COPY -> Batch copy
    -> Freeze / delta reconcile -> Validate
    -> Switch Java endpoint -> Observe
    -> Grace window -> Decommission/rollback
```

### 22.1. Inventory và tiêu chí thành công

Trước khi chạy, ghi:
- Namespace, owner, người phê duyệt.
- Data types và key sizes.
- TTL contract, nguồn dữ liệu bền.
- Những client đọc/ghi, workflow liên quan.
- Redis topology, source/target version/module.
- Conflict policy, rollback plan.
- Mức lỗi được chấp nhận, RPO/RTO/SLO.

### 22.2. Canary bằng COPY

Chọn một số key lab/không quan trọng có String, Hash, Stream, có TTL/không TTL, key lớn và case collision. COPY rồi xác minh type, value, TTL và latency trước khi xử lý batch lớn.

### 22.3. Freeze/delta reconciliation

Trước khi chuyển production writers, dừng tất cả producers hợp lệ hoặc replay update từ outbox/event log theo thứ tự. Không dùng COPY từ T0 rồi đến T5 trỏ client sang target khi source đã có thêm write mà không replay.

### 22.4. Cutover và grace window

- Cập nhật endpoint/client pool/Cluster routing theo topology.
- Kiểm tra key sample trên target từ client Java thực.
- Quan sát error rates, latency, memory, evictions, stale reads.
- Giữ source an toàn theo policy trong cửa sổ rollback nếu có thể.
- Chỉ delete/decommission sau khi đối soát và có approval.

## 23. Rollback không chỉ là đổi endpoint ngược

Nếu dùng `MIGRATE` không COPY, source có thể đã bị xóa; đưa Java trỏ lại source sẽ làm nhiều key **không tồn tại**.

### 23.1. Nếu muốn rollback nhanh

Ưu tiên giai đoạn COPY + verify + freeze/delta replay + cutover; giữ source ở trạng thái có thể phục hồi theo chính sách. Khi target đã nhận write mới, không tự COPY payload cũ ngược lại với `REPLACE`.

### 23.2. Nếu đã MOVE

Muốn quay lại có thể phải:
- Freeze writes tại target.
- Lập manifest key đang ở đâu.
- So sánh version/value, xử lý xung đột.
- Chuyển ngược với tool được thử và approval.
- Xác minh TTL và business invariants.
- Đối soát request timeout.
- Cutover clients một lần nữa.

### 23.3. Dữ liệu quan trọng

Redis cache có thể tái tạo từ source of truth, nhưng job queue, session hay payment marker có thể không. Một rollback script chỉ xử lý keys không tự khôi phục mọi side effect nghiệp vụ.

## 24. Bảo mật dữ liệu khi DUMP/MIGRATE

- `DUMP` chứa raw value, phải bảo vệ như dữ liệu gốc.
- Bảo vệ credential AUTH2 trong secret manager; không đưa vào shell history/ticket/log.
- Sử dụng TLS khi môi trường yêu cầu; xác minh khả năng **source→target** cho MIGRATE.
- Với Java DUMP/RESTORE, dùng hai Redis connections có TLS và certificate validation thích hợp.
- Hạn chế `+migrate`/`+restore`/`+dump` theo role và namespace. Không cấp `+@all` cho web service.
- Hạn chế outbound network source→target và ACL key patterns.
- Thu hồi user migration sau hoàn tất.
- Managed Redis có thể không hỗ trợ MIGRATE, dùng tool/API chính thức thay vì bypass.

## 25. Observability và tiêu chí dừng

### 25.1. Redis metrics

```redis
INFO memory
INFO persistence
INFO replication
INFO stats
INFO clients
SLOWLOG GET 10
LATENCY LATEST
```

Quan sát trên cả source và target: Redis latency p95/p99, used memory/RSS, eviction/OOM, replication lag, RDB/AOF status, network bytes, source/target connection failures.

### 25.2. Migration metrics

- Keys/bytes scanned, copied, moved, verified.
- Keys expired/skipped.
- BUSYKEY collisions.
- IOERR/timeout/UNKNOWN.
- Thời gian chờ và retry.
- TTL drift vượt policy.
- Versions mismatch.
- Backend cache-miss rate và request errors sau cutover.

### 25.3. Khi nào dừng ngay?

Dừng nếu target bắt đầu eviction key quan trọng, persistence lỗi, IOERR vượt threshold, latency vượt SLO, có writer không kiểm soát hoặc metadata/versions không khớp. Đừng tự tăng concurrency hoặc tự bật REPLACE để đạt tiến độ.

## 26. Ma trận chọn công cụ

| Nhu cầu | Công cụ cân nhắc |
| --- | --- |
| Clone một key, giữ nguồn | DUMP + RESTORE hoặc MIGRATE COPY |
| Chuyển hẳn key, nguồn có thể bị xóa | MIGRATE với kiểm soát và rollback |
| Target chỉ cho TLS mà MIGRATE không đáp ứng | Java TLS connections + DUMP/RESTORE |
| Muốn kiểm soát TTL tuyệt đối | PEXPIRETIME + RESTORE ABSTTL (nếu version hỗ trợ) |
| Một nhóm key, muốn truyền theo batch | MIGRATE KEYS với batch giới hạn |
| Reshard Redis Cluster | Redis Cluster orchestration chính thức |
| Nhập Redis standalone vào Cluster | Tool/import workflow đã kiểm thử |
| Backup cả database | RDB/AOF và backup/restore process |
| Nhiều writers liên tục, tính đúng đắn cao | CDC/outbox/version reconciliation |
| Source và target có module/version khác nhau | Canary/compatibility test trước |

**Điểm quyết định không nằm ở cú pháp ngắn nhất** mà nằm ở TTL, consistency, security, rollback và SLO.

## 27. Java/Jedis: chuyển một key bằng DUMP + RESTORE

Một lý do thực tế chọn Java thay vì `MIGRATE` là **Java client kết nối được cả hai Redis** qua những kết nối bảo mật do driver quản lý, còn Redis source không được phép mở connection tới target.

Ví dụ dưới đây là **copy**, không delete source; chỉ chạy trên **hai Redis lab không bật auth/TLS** tại `127.0.0.1:6379` và `127.0.0.1:6380`. Với production phải dùng named ACL users, TLS, secret manager, timeout, pool và monitoring của tổ chức.

```java
import redis.clients.jedis.Jedis;

public final class RedisKeyCopyLab {
    public static void main(String[] args) {
        String sourceKey = "demo:migrate:java:source";
        String targetKey = "demo:migrate:java:target";

        try (Jedis source = new Jedis("127.0.0.1", 6379);
             Jedis target = new Jedis("127.0.0.1", 6380)) {

            // Chỉ dữ liệu lab.
            source.setex(sourceKey, 300, "value-for-demo");

            // DUMP trả byte[]: tuyệt đối không chuyển qua String.
            byte[] payload = source.dump(sourceKey);
            if (payload == null) {
                System.out.println("Source key does not exist");
                return;
            }

            // PTTL trả ms; -1 = persistent, -2 = disappeared.
            long pttl = source.pttl(sourceKey);
            if (pttl == -2L) {
                System.out.println("Key expired during copy");
                return;
            }

            // PTTL == 0 là gần hết hạn, RESTORE 0 sẽ tạo
            // persistent key, nên không được làm như vậy.
            if (pttl == 0L) {
                System.out.println("Key is about to expire; skip");
                return;
            }

            long restoreTtlMs = pttl == -1L ? 0L : pttl;
            // Không REPLACE: nếu target tồn tại sẽ báo BUSYKEY.
            // Một số Jedis version có overload với RestoreParams.
            target.restore(targetKey, restoreTtlMs, payload);

            System.out.println("Source value = " + source.get(sourceKey));
            System.out.println("Target value = " + target.get(targetKey));
            System.out.println("Target PTTL = " + target.pttl(targetKey));
        }
    }
}
```

### 27.1. Mã minh họa vẫn có race

Nếu sourceKey bị cập nhật giữa `DUMP` và `PTTL`, code có thể dùng payload value cũ với TTL mới. Vì vậy, **code không đủ để đảm bảo snapshot consistency** cho key đang được ghi. Ví dụ chỉ phù hợp lab hoặc copy dữ liệu đã quiesce writes.

### 27.2. Trên production phải giới hạn kích thước payload

`byte[] payload` đưa toàn bộ serialized key vào heap Java. Với key hàng trăm MB, bộ nhớ JVM và GC có thể quá tải. Thực hiện size preflight, bounded batch, metrics, timeout và heap budget trước khi copy.

### 27.3. Không biến RESTORE BUSYKEY thành REPLACE tự động

Nếu targetKey đã tồn tại, code sẽ gặp Redis error. Đây là chủ đích để **không ghi đè dữ liệu**. Cần so version/giá trị theo policy rồi mới chọn RESTORE có `REPLACE`, không catch mọi exception và đổi sang overwrite.

### 27.4. TTL tương đối và phiên bản API

Code sử dụng TTL tương đối. Với deadline tuyệt đối, ở Redis hỗ trợ cần lấy `PEXPIRETIME` và sử dụng tùy chọn `ABSTTL` thông qua API/params của Jedis version thực tế. Không suy rằng truyền Unix timestamp vào overload không có `ABSTTL` sẽ làm đúng.

### 27.5. Kiểm tra data types

Ví dụ dùng String để dễ thấy kết quả. `DUMP`/`RESTORE` còn áp dụng cho Hash/Set/Sorted Set/List/Stream khi target hỗ trợ data type và RDB format liên quan. Với structured data, kiểm chứng bằng lệnh đúng kiểu như `HLEN`/`HGETALL`/`SCARD`/`ZCARD`/`XLEN` thay vì luôn gọi `GET`.

## 28. Java: thao tác với binary payload và đối soát

Một công cụ migration đáng tin nên có cấu trúc:

```text
sourceClient (authenticated, TLS)
       |
       +-- Validate TYPE, TTL, version
       |
       +-- DUMP -> byte[]
       |
       +-- Check target collision/policy
       |
       +-- RESTORE with selected TTL
       |
       +-- Verify data type/value/expire
       |
       +-- Record per-key status
       |
       +-- Only after approval, cleanup source
```

### 28.1. Không so binary DUMP như một business version duy nhất

Payload RDB là format Redis-specific, có thể khác theo version/encoding mà dữ liệu logic tương đương. So khớp dữ liệu nghiệp vụ nên dựa trên:
- Key identity và data type.
- Count/length của cấu trúc.
- Business version/updatedAt từ nguồn có thẩm quyền.
- Hash/checksum **logic** đã được thiết kế khi cần.
- TTL/expiration deadline theo tolerance.
- Những side effects liên quan, ví dụ event đã xử lý hay chưa.

### 28.2. Không tạo key prefix bằng cách nối input không tin cậy

Nếu tool cho phép user tự nhập key name, phải có namespace allowlist và quyền ACL. Đừng để một tham số HTTP trở thành lệnh copy/delete bất kỳ `session:*` hoặc `payment:*`.

### 28.3. Không tự ghi payload ra log

Log nên có migrationId, key hash có kiểm soát, data type, bytes count, TTL và result. Không log toàn bộ `byte[]`, raw Redis URI có password hoặc bản dump chứa PII.

### 28.4. Retry phải có trạng thái

Một API copy idempotent về mặt nghiệp vụ vẫn cần collision handling: lần đầu RESTORE đã thành công nhưng Java timeout, lần thứ hai có thể gặp BUSYKEY. Không coi BUSYKEY là failure có thể retry REPLACE vô hạn.

## 29. Lab A — hai Redis độc lập và MIGRATE COPY

**Chỉ chạy trong lab cô lập**, có hai Redis standalone độc lập:
- Source: `127.0.0.1:6379`.
- Target: `127.0.0.1:6380`.
- Cùng DB 0.
- Không có dữ liệu production.
- Không cần sửa network trên host để làm bài.

Từ terminal, chuẩn bị key ở source:

```bash
redis-cli -h 127.0.0.1 -p 6379 SET demo:migrate:copy "hello-from-source" EX 180
redis-cli -h 127.0.0.1 -p 6379 PTTL demo:migrate:copy
```

Trên source, chạy:

```bash
redis-cli -h 127.0.0.1 -p 6379 MIGRATE 127.0.0.1 6380 demo:migrate:copy 0 3000 COPY
```

Kiểm tra cả hai phía:

```bash
redis-cli -h 127.0.0.1 -p 6379 GET demo:migrate:copy
redis-cli -h 127.0.0.1 -p 6380 GET demo:migrate:copy

redis-cli -h 127.0.0.1 -p 6379 PTTL demo:migrate:copy
redis-cli -h 127.0.0.1 -p 6380 PTTL demo:migrate:copy
```

### 29.1. Kỳ vọng

- `MIGRATE ... COPY` trả `OK` nếu target chưa có key và điều kiện truyền thành công.
- Source và target đều có cùng value ở thời điểm kiểm tra.
- TTL hai bên dương và giảm theo thời gian, không nhất thiết bằng đúng từng mili giây.
- Nếu target không reachable, nhận lỗi và phải phân loại/network debug.

### 29.2. Không chạy lại nguyên lệnh COPY khi target đã tồn tại

Lần chạy thứ hai có thể gặp `BUSYKEY`. Đây là cơ hội thực hành conflict policy: **không tự thêm REPLACE** khi chưa biết target có bản cập nhật mới hay không.

### 29.3. Dọn đúng namespace lab

Sau khi xác minh, có thể xóa **chỉ key demo** trên cả hai Redis:

```bash
redis-cli -h 127.0.0.1 -p 6379 UNLINK demo:migrate:copy
redis-cli -h 127.0.0.1 -p 6380 UNLINK demo:migrate:copy
```

Không dùng `FLUSHALL`/`FLUSHDB` để dọn lab nếu Redis phục vụ bất kỳ chương trình nào khác.

## 30. Lab B — MIGRATE mặc định sẽ xóa key nguồn

Chỉ dùng key mới với prefix `demo:migrate:*` trong lab:

```bash
redis-cli -p 6379 SET demo:migrate:move "lab-move" EX 240
redis-cli -p 6379 MIGRATE 127.0.0.1 6380 demo:migrate:move 0 3000
```

Kiểm tra:

```bash
redis-cli -p 6379 EXISTS demo:migrate:move
redis-cli -p 6380 GET demo:migrate:move
redis-cli -p 6380 PTTL demo:migrate:move
```

Kỳ vọng khi `MIGRATE` trả `OK`:
- Source `EXISTS` trả `0`.
- Target chứa value và TTL còn lại.
- Lần gọi lại từ source có thể trả `NOKEY`.

### 30.1. Giới hạn diễn giải

Đây không phải chứng nhận backup: nếu target bị lỗi ổ đĩa/failover mất dữ liệu sau đó, việc source đã xóa key làm recovery khó hơn. Chỉ dùng MOVE khi target và rollback plan đáp ứng SLA.

### 30.2. Không gọi MIGRATE vào chính source

Trong lab phải có hai Redis instances độc lập. Nếu target port sai hoặc cùng nơi đang phục vụ dữ liệu không mong muốn, lệnh có thể thất bại hoặc gây collision. Xác nhận endpoint/DB trước khi chạy.

## 31. Lab C — RESTORE, TTL và BUSYKEY bằng Java

Một tình huống cần kiểm chứng:

1. Source có key `demo:migrate:java:source` với TTL 5 phút.
2. Java `DUMP` nhận `byte[]`.
3. Java đọc `PTTL`.
4. Java `RESTORE` sang key khác trên target.
5. Java đọc lại `TYPE`/`GET`/`PTTL`.
6. Chạy lại với cùng target key và quan sát `BUSYKEY`.
7. Không thêm `REPLACE` nếu chưa xác nhận người học **được phép ghi đè key lab**.

### 31.1. Khi thử REPLACE trong lab

Nếu muốn quan sát `REPLACE`, chỉ dùng key target tạm do bạn tạo và không chứa dữ liệu quan trọng. Kiểm tra value trước/sau và mô tả việc dữ liệu cũ **biến mất** — không gọi đó là merge.

### 31.2. Kiểm tra key không TTL

Tạo một source key không expire. `PTTL=-1` nên RESTORE với `ttl=0`. Nếu source có TTL dương, không được truyền 0.

### 31.3. Kiểm tra key đã expire giữa hai lệnh

Dùng TTL rất ngắn ở lab rồi cố ý để key hết hạn trước lần đọc PTTL/RESTORE. Khi `DUMP` trả nil hoặc `PTTL=-2`, job phải **skip/expired**, không tạo key persistent.

## 32. Lab D — chuyển nhiều keys bằng KEYS

Tạo ba key lab trên source, bảo đảm target chưa có key cùng tên:

```redis
SET demo:migrate:k1 v1 EX 300
SET demo:migrate:k2 v2 EX 300
SET demo:migrate:k3 v3 EX 300
```

Trong kết nối source Redis:

```redis
MIGRATE 127.0.0.1 6380 "" 0 3000 COPY KEYS demo:migrate:k1 demo:migrate:k2 demo:migrate:k3
```

### 32.1. Cần quan sát gì?

- Các key cùng có ở source/target sau COPY thành công.
- TTL từng key tương ứng.
- Kết quả `NOKEY` hoặc key vừa expire được phân loại theo workflow.
- Không kết luận một batch nhiều key có tính nguyên tử nghiệp vụ toàn cục.
- Khi batch quá lớn, Redis latency tăng; luôn giới hạn batch.

### 32.2. Không gửi KEYS wildcard

`MIGRATE ... KEYS cache:*` **không** có nghĩa tự duyệt mọi key prefix. `KEYS` trong MIGRATE là **danh sách key cụ thể**, không phải pattern-matching scanner.

Muốn chuyển theo prefix, dùng SCAN có giới hạn để lấy danh sách, xử lý cursor, duplicate và các key biến mất trong lúc quét. Không dùng `KEYS *` trên dataset lớn.

## 33. Lab E — phân tích IOERR mà không ngắt mạng thật

Không cần phá firewall/mạng production để học failure mode.

Giả sử tool nhận được:

```text
MIGRATE K -> IOERR
```

Và kết quả đọc sau đó:

| Source K | Target K | Khả năng | Quyết định khởi đầu |
| --- | --- | --- | --- |
| Có v1 | Không có | Target chưa nhận key hoặc restore thất bại | Xem lỗi, có thể retry theo policy |
| Có v1 | Có v1 | Target restore xong nhưng source chưa DEL | Ghi UNKNOWN; xem target writes và TTL |
| Có v1 | Có v2 mới hơn | Target đã được cập nhật | Không REPLACE bằng source v1 |
| Không có | Có v1 | Command có thể đã xong nhưng client mất reply | Verify, không tự chuyển lại |
| Không có | Không có | Có thể expire/failover/eviction hoặc quan sát nhầm node | Điều tra, không xóa chứng cứ |

Hai trường hợp đầu phù hợp với các tình huống I/O error Redis tài liệu hóa; các dòng khác minh họa những hiện tượng **sau lỗi nhìn từ client**, khi thời gian trôi qua, node đổi role hoặc có thêm writes.

**Bài tập:** thiết kế một state machine `PENDING → COPIED → VERIFIED → CUTOVER` và nhánh `UNKNOWN → RECONCILE`. Vì sao không đặt `UNKNOWN → REPLACE` tự động?

## 34. Tình huống nghiệp vụ: chuyển session store

Một service Java lưu session:

```text
session:web:<token>
TTL = 30 phút
```

Khi chuyển Redis:
- Session có thể được đọc/gia hạn liên tục.
- `DUMP` không chứa expiration.
- `PTTL` có thể đổi giữa lệnh.
- COPY để target giữ bản cũ, trong khi source tiếp tục renew TTL.
- Nếu target restore lâu hơn deadline cũ, session có thể sống quá thời hạn mong muốn.
- Nếu dùng MOVE rồi rollback, session có thể không còn ở source.

### 34.1. Hướng an toàn hơn

1. Quyết định **absolute expiry** và idle timeout, không chỉ TTL trôi.
2. Chặn/điều phối session writers trong cutover.
3. Dùng deadline tuyệt đối phù hợp hoặc tái tạo session theo nguồn xác thực.
4. Không overwrite session version mới tại target bằng payload cũ.
5. Kiểm tra logout/revocation, không chỉ key GET tồn tại.
6. Có phương án buộc re-login nếu SLA cho phép, thay vì rủi ro sai authorization.

### 34.2. Vì sao cache đơn giản dễ hơn session?

Một cache sản phẩm có thể bỏ key và tải lại từ database; session cần hợp đồng bảo mật/expiry/revocation. Cùng lệnh MIGRATE nhưng **mức chấp nhận mất hoặc lùi dữ liệu khác nhau**.

## 35. Runbook sự cố sau MIGRATE

### Bước 1. Ngừng thao tác gây thay đổi

Nếu gặp `IOERR`, `BUSYKEY`, OOM, mismatch hay tăng lỗi ứng dụng:
- Tạm dừng worker migration/batch mới.
- Không tự thêm `REPLACE`.
- Không `DEL` nguồn để “dọn phần đã chuyển”.
- Không tự đổi Redis Cluster slot ownership.
- Bảo vệ manifest, logs và backup trước khi retry.

### Bước 2. Xác minh topology

- Source/target nào là primary hiện tại?
- Redis Sentinel/Cluster có failover/reshard không?
- Java client đang ghi vào endpoint nào?
- Source Redis có kết nối được target?
- Target có cùng module/version không?

### Bước 3. Kiểm tra key ở cả hai phía

```redis
EXISTS demo:migrate:example
TYPE demo:migrate:example
PTTL demo:migrate:example
MEMORY USAGE demo:migrate:example
```

Đọc lệnh ở **đúng instance**; khi cần đọc value, chọn command theo type (`GET`/`HGETALL`/`ZCARD`/`XLEN`...). Không đụng raw data nhạy cảm ngoài quyền được cấp.

### Bước 4. Đối soát version và TTL

Kiểm tra nguồn nghiệp vụ, timestamp, eventId, dữ liệu mới nhất, expiration deadline, side effects từ các client từng timeout. Không dùng raw DUMP byte equality làm phiên bản kinh doanh duy nhất.

### Bước 5. Chọn hành động có kiểm soát

- Key source đã hết hạn hợp lệ → `SKIPPED_EXPIRED`.
- Target đúng, source còn và không còn writer → có thể hoàn tất cleanup nếu policy cho phép.
- Target mới hơn → giữ target, đối soát source.
- Target thiếu và source đúng → retry theo hướng an toàn, không REPLACE ngoài ý muốn.
- Trạng thái không phân định → giữ `UNKNOWN`, escalated review.

### Bước 6. Xác minh lại hệ thống

- Sample keys và TTL đúng.
- Không có key conflict chưa giải quyết.
- Chỉ target được dùng cho write sau cutover.
- Redis latency/memory/replication/persistence trong ngưỡng.
- Java không retry lệnh ghi không idempotent vô điều kiện.
- RPO/RTO và side effects nghiệp vụ đã được đối soát.

## 36. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| DUMP đã gồm TTL | Key target sống vô hạn | Đọc PTTL/PEXPIRETIME riêng |
| Coi DUMP là JSON/text | Hỏng binary payload | Giữ byte[] nguyên vẹn |
| Coi DUMP là backup toàn Redis | Thiếu key/config/TTL | RDB/AOF backup/restore phù hợp |
| RESTORE TTL dùng giây | TTL sai gấp 1000 lần | TTL tính ms |
| `RESTORE 0` cho key sắp expire | Key persistent không chủ đích | Phân biệt PTTL 0/-1/-2 |
| RESTORE REPLACE khi BUSYKEY | Ghi đè version mới | Conflict policy/đối soát |
| MIGRATE mặc định giữ nguồn | Xóa nguồn ngoài ý muốn | Dùng COPY khi cần |
| COPY đồng bộ mọi write tương lai | Target stale | Freeze/delta replay |
| KEYS là pattern trong MIGRATE | Không chọn đúng keys | KEYS là danh sách literal |
| Timeout là tổng thời lượng chắc chắn | Lệnh dài hơn dự kiến | Đo idle timeout, batch bounded |
| IOERR = chưa chuyển gì | Trùng key/mất update | Kiểm tra cả hai phía |
| Retry với REPLACE vô điều kiện | Hủy target data mới | State machine và version |
| Dùng MIGRATE làm Cluster reshard | Slot owner không đổi | Cluster migration orchestration |
| Redis Cluster có DB 1 | Lỗi SELECT/target DB | Cluster dùng DB 0 |
| Source→target network luôn mở | IOERR/firewall | Test server-to-server path |
| Tắt TLS cho MIGRATE | Rò rỉ payload/secret | Công cụ TLS tương thích |
| Chỉ nhìn MIGRATE OK | Bỏ sót failover/persistence | Verify data và RPO |
| Không dự trù RAM COPY | Target OOM/evict | Capacity/headroom |
| Xóa source trước đối soát | Rollback khó hoặc không thể | Grace period + approval |
| Retry Java INCR sau timeout | Double count | Idempotency/source of truth |
| SCAN một node trong Cluster | Thiếu key shard khác | Scan từng primary |
| In DUMP payload vào log | Lộ PII/secret | Aggregate metadata, redaction |
| Coi MOVE là transaction đa key | Nửa trạng thái nghiệp vụ | Application protocol |
| Giả định module RDB tương thích | RESTORE lỗi | Compatibility canary |

## 37. Checklist production trước và sau khi chuyển key

1. Phạm vi namespace và owner được xác nhận.
2. Source/target endpoint và Redis version được kiểm tra.
3. Tính năng DUMP/RESTORE/MIGRATE hỗ trợ trong sản phẩm được xác nhận.
4. Data type/module compatibility test đạt.
5. TTL semantics được xác định: no TTL/relative/absolute.
6. Không chuyển PTTL 0 thành RESTORE 0.
7. Có quy tắc collision rõ ràng, không auto-REPLACE.
8. Có migration ID, checkpoint và per-key statuses.
9. Source→target network/TLS/ACL được kiểm thử.
10. Không dùng credential admin của app để migration.
11. Target đủ RAM/CPU/network và headroom cho AOF/replication/COW.
12. Eviction policy tương thích độ quan trọng dữ liệu.
13. RDB/AOF/backup và restore drill đã được chuẩn bị.
14. Sentinel/Cluster topology đủ khỏe để thực hiện.
15. Với Cluster, slot ownership do tooling chính thức quản lý.
16. Writers, workers, cron, consumers được inventory.
17. Có freeze writes hoặc delta reconciliation đáng tin.
18. Có business version và request idempotency khi cần.
19. Có canary COPY trước cutover.
20. Key cực lớn có quy trình riêng, không chuyển hàng loạt vô hạn.
21. SCAN bounded/throttled và biết duplicate/race.
22. Java dùng byte[] cho DUMP payload.
23. Không ghi raw DUMP/secret vào logs.
24. Có error budget, pause/resume/cancel.
25. IOERR/timeout chuyển sang UNKNOWN và reconciliation.
26. Không retry REPLACE theo phản xạ.
27. Xác minh TYPE/value/TTL ở target.
28. Sau cutover, client chỉ ghi nơi chủ đích.
29. Quan sát latency/memory/replication/evictions.
30. Có rollback/restore plan trước khi source bị xóa.
31. Có đối soát business invariants và side effects.
32. Có ngày/hạn decommission source có phê duyệt.
33. Đã thu hồi credential/network rule migration khi hoàn thành.
34. Đã lưu báo cáo kết quả và những key exception theo retention.

## 38. Câu hỏi tự đánh giá

1. DUMP lưu TTL của key hay không?
2. DUMP trả RESP loại gì? Vì sao không chuyển nó thành Java String?
3. Vì sao RESTORE cần kiểm tra checksum và RDB version?
4. `PTTL=-1` khác `PTTL=-2` như thế nào?
5. RESTORE ttl=0 có ý nghĩa gì?
6. Khi nào `ABSTTL` hữu ích hơn TTL tương đối?
7. `REPLACE` có thực hiện merge dữ liệu không?
8. `BUSYKEY` có nên tự động retry bằng REPLACE không?
9. MIGRATE được chạy trên source hay target?
10. Host/port của MIGRATE là endpoint nào?
11. `timeout` trong MIGRATE tính bằng đơn vị gì, có chắc là tổng thời gian không?
12. MIGRATE không COPY sẽ làm gì với source key sau khi target OK?
13. MIGRATE COPY có tự đồng bộ write tiếp theo không?
14. Cách dùng `KEYS` nhiều key yêu cầu giá trị đối số key đơn lẻ ra sao?
15. `AUTH` khác `AUTH2` trong MIGRATE thế nào?
16. Vì sao Java tới được target không bảo đảm MIGRATE tới được?
17. Sau `IOERR`, key có thể ở những đâu?
18. Nếu Java timeout giữa MIGRATE, có thể kết luận command chưa thực hiện không?
19. `NOKEY` có thể xuất hiện khi source key vừa expire không?
20. Vì sao DUMP/RESTORE không phải backup database đầy đủ?
21. Tại sao source/target Redis khác version có thể lỗi restore?
22. Khi nào Redis module phải có trên target?
23. Tại sao không dùng MIGRATE thủ công thay Cluster reshard?
24. Redis Cluster dùng DB index nào?
25. Tại sao COPY + cutover ngay có thể làm target stale?
26. Vì sao cần quiesce mọi writer chứ không chỉ API HTTP?
27. Multi-key workflow cần bảo vệ invariant bằng cách nào?
28. Vì sao target OK không đủ chứng minh durability qua failover?
29. PTTLs ở hai node không bằng nhau có nhất thiết là lỗi không?
30. Một job tốt có những limits/batch checkpoints nào?
31. DUMP một key 500 MB tác động Java heap/Redis latency thế nào?
32. Vì sao source đã bị DEL có thể khiến rollback khó?
33. TTL của session cần policy gì khi migration?
34. Những metrics nào giúp quyết định pause migration?
35. Bạn sẽ thiết kế reconciliation sau IOERR như thế nào?

## 39. Tài liệu tham khảo chính thức

- Redis — [DUMP](https://redis.io/docs/latest/commands/dump/): binary serialization, checksum/RDB version và việc payload không chứa expiration.
- Redis — [RESTORE](https://redis.io/docs/latest/commands/restore/): TTL mili giây, `REPLACE`, `ABSTTL`, `IDLETIME`, `FREQ` và lỗi compatibility.
- Redis — [MIGRATE](https://redis.io/docs/latest/commands/migrate/): source→target transfer, `COPY`, `REPLACE`, `KEYS`, `AUTH2`, `NOKEY` và `IOERR`.
- Redis — [PTTL](https://redis.io/docs/latest/commands/pttl/): TTL còn lại trong milliseconds, `-1`/`-2`.
- Redis — [PEXPIRETIME](https://redis.io/docs/latest/commands/pexpiretime/): Unix expiration deadline theo mili giây.
- Redis — [TYPE](https://redis.io/docs/latest/commands/type/) và [MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/): phân loại và ước lượng key size.
- Redis — [SCAN](https://redis.io/docs/latest/commands/scan/): duyệt keyspace theo cursor và những giới hạn snapshot.
- Redis — [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/): replication bất đồng bộ và hạn chế acknowledged-write durability.
- Redis — [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): backup bằng RDB/AOF, fork/COW và khôi phục.
- Redis — [Scale with Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/): slot migration, redis-cli --cluster reshard/import và kiểm tra cluster.
- Redis — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): 16.384 slots, ASK/MOVED, migration state và failover.
- Redis — [Jedis client](https://redis.io/docs/latest/develop/clients/jedis/): thao tác Redis từ Java và lựa chọn API kết nối.
- Redis — [Redis security/ACL](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/): quyền source/target, user, command/key restrictions.

**Kết luận:** `DUMP` trả payload nhị phân của **giá trị một key nhưng không có TTL**; `RESTORE` tái tạo value với TTL do caller quyết định và có thể ghi đè nếu dùng `REPLACE`; `MIGRATE` cho source tự chuyển key và thường xóa nguồn sau khi target OK, trừ `COPY`. Những tiện ích này **không tự tạo backup toàn database, snapshot nhất quán đa key hoặc distributed transaction**. Khi xảy ra `IOERR`/timeout, phải đối chiếu cả hai Redis thay vì retry/REPLACE mù. Migration an toàn cần preflight version/module/ACL/TLS/RAM, bounded batches, xử lý TTL và collision, freeze/delta reconcile, canary, validation, rollback và giám sát. Với Redis Cluster, hãy dùng quy trình reshard chính thức để bảo vệ slot ownership và tính đúng đắn của ứng dụng Java.


