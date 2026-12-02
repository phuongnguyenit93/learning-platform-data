# Đánh giá tương thích lệnh, định dạng và phần mở rộng khi sao lưu, nâng cấp Redis

Nâng cấp Redis không chỉ là thay executable từ phiên bản A sang B. Một hệ thống có thể khởi động thành công trên phiên bản mới nhưng ứng dụng Java vẫn lỗi do command mới không có ở node cũ, cấu trúc reply của RESP3 khác RESP2, quyền ACL không cho lệnh mới, dữ liệu **RDB/AOF** không thể phục hồi trên phiên bản đích, hoặc module như **RedisJSON, Redis Search, RedisTimeSeries, RedisBloom** không tương thích với runtime đang chạy.

Rủi ro lớn nhất thường xuất hiện ở hai hướng tưởng đối xứng nhưng thực tế không đối xứng: **nâng cấp lên phiên bản mới** có thể đọc được nhiều dữ liệu cũ sau khi kiểm tra đúng điều kiện; **quay lại phiên bản cũ** có thể không đọc được snapshot/file đã được phiên bản mới ghi. Do đó **backup có kiểm chứng**, **compatibility matrix**, **phép thử phục hồi độc lập** và **rollback không phụ thuộc vào dữ liệu đã bị thay đổi** là các thành phần bắt buộc của một kế hoạch nâng cấp an toàn.

Bài thuộc chương **Sao lưu và nâng cấp** của module Redis, kết nối kiến thức String, Hash, Set, Sorted Set, Streams, TTL, AOF/RDB, transactions, replication, Redis Cluster, Java client và chẩn đoán hiệu năng. Mục tiêu là xây một quy trình **đánh giá có bằng chứng** trước khi chuyển môi trường, thay vì dựa vào khẳng định chung “Redis tương thích ngược”.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt tương thích **API lệnh**, **giao thức RESP**, **định dạng lưu bền**, **kiểu dữ liệu**, **modules** và **topology**.
2. Lập inventory Redis server, các phiên bản Java clients, modules, ACL và phần mềm giám sát.
3. Kiểm tra sự hiện diện của lệnh và option bằng **COMMAND INFO**, **COMMAND DOCS** và kiểm thử thực tế trên môi trường đích.
4. Phân tích sự khác biệt giữa tính khả dụng của command và **semantics/response type**.
5. Hiểu tại sao **RESP2 và RESP3** có thể khác nhau dù tên lệnh giống nhau.
6. Đánh giá khả năng đọc/ghi **RDB**, **AOF**, **multi-part AOF**, **DUMP/RESTORE** và giới hạn khi downgrade.
7. Giải thích vì sao restore dữ liệu module yêu cầu module và phiên bản serialization tương thích.
8. Tìm hiểu tác động của **Lua scripts, Redis Functions, ACL, Redis Cluster**, expiration và client-side caching khi nâng cấp.
9. Xây ma trận tương thích cho **source version → target version → rollback version**.
10. Thiết kế staging và canary tests: smoke, contract, restore, data comparison, load, failover.
11. Viết runbook nâng cấp có **go/no-go gates, RPO/RTO, backup, rollback và quan sát hậu kiểm**.
12. Nhận diện dấu hiệu mất tương thích trong Java/Spring Data Redis/Lettuce/Jedis trước khi hệ thống production gặp lỗi.

## 2. Tương thích Redis là một bài toán nhiều chiều

~~~mermaid
flowchart TD
    A["Kế hoạch nâng cấp Redis"] --> B["Server version và command semantics"]
    A --> C["RESP2/RESP3, client driver và ACL"]
    A --> D["RDB/AOF/DUMP và thời hạn TTL"]
    A --> E["Module và custom data formats"]
    A --> F["Standalone, Sentinel, Cluster"]
    A --> G["Rollback, backup, restore và RPO/RTO"]
    B --> H["Compatibility matrix + staging gates"]
    C --> H
    D --> H
    E --> H
    F --> H
    G --> H
~~~

| Chiều tương thích | Câu hỏi bắt buộc | Ví dụ rủi ro |
| --- | --- | --- |
| **Command** | Tất cả lệnh và options được ứng dụng dùng có tồn tại không? | Client gửi FCALL tới server chưa hỗ trợ Redis Functions |
| **Semantics** | Lệnh có cùng precondition, side effect và error contract không? | Điều kiện TTL/SET làm key mất hạn không như dự tính |
| **Wire protocol** | Driver và server thống nhất RESP mode và reply type? | Client parser giả định array nhưng nhận map/set/push |
| **Data encoding** | Server đích đọc được RDB/AOF từ nguồn? | Restore phiên bản cũ từ RDB mới bị từ chối |
| **Modules** | Runtime có load được module, module có decode dữ liệu cũ? | RDB chứa module data nhưng node restore thiếu module |
| **Topology** | Node/slot/replica roles và client routing có phù hợp? | Multi-key MGET bị CROSSSLOT |
| **Security** | ACL, TLS, authentication và command renames còn đúng? | New command bị NOPERM hoặc HELLO 3 không được phép |
| **Operational** | Monitoring, backup, load, failover và rollback có chạy được? | Tool sao lưu chỉ copy một file .aof trong multi-part AOF |

### 2.1. Ba loại kết quả đánh giá

- **PASS**: đã có bằng chứng qua test đúng phiên bản, data và topology đích.
- **CONDITIONAL**: chỉ hoạt động nếu áp dụng config/module/client version hoặc migration đã được mô tả, có test xác minh.
- **BLOCKED**: thiếu khả năng đọc dữ liệu, command không hỗ trợ, rollback không an toàn hoặc risk vượt ngưỡng được chấp nhận.

Đừng gộp tất cả thành một cờ “compatible=true” vì một API pass không chứng minh restore pass.

### 2.2. Tương thích hướng nâng cấp khác hướng hạ cấp

~~~text
Redis version cũ ----upgrade----> Redis version mới
        ^                         |
        |---- downgrade ? --------|
~~~

**Không giả định mũi tên ngược được hỗ trợ**. Phiên bản mới có thể dùng RDB format/command/module persistence khác. Kế hoạch rollback phải xác định rõ có cần **khôi phục backup trước nâng cấp** hay không và xử lý các writes phát sinh sau cutover thế nào.

### 2.3. Binary khởi động thành công chưa đủ

Một instance Redis trả **PONG** sau khởi động nhưng vẫn có thể:

- Không load được module-dependent keys.
- Đọc sai dữ liệu ứng dụng vì serializer thay đổi.
- Chạy được GET nhưng không chạy XAUTOCLAIM/FCALL.
- Trả lỗi ACL khi lệnh mới được Java client dùng.
- Bị Cluster redirection/slot migration mà driver cũ không xử lý.
- Failover thành node có cấu hình persistence không đồng nhất.

**Health check phải đo chức năng**, không chỉ kiểm tra TCP/PING.

## 3. Inventory trước khi thay đổi

Ghi lại **hiện trạng nguồn**, **đích dự kiến** và **môi trường rollback** trước khi viết kế hoạch.

### 3.1. Server và topology

Trên instance được phép đọc:

~~~bash
redis-cli INFO server
redis-cli INFO replication
redis-cli INFO persistence
redis-cli INFO memory
redis-cli INFO keyspace
redis-cli ROLE
~~~

Với Redis Cluster (nếu có):

~~~bash
redis-cli CLUSTER INFO
redis-cli CLUSTER SHARDS
redis-cli CLUSTER SLOTS
~~~

**CLUSTER SHARDS** cần phiên bản hỗ trợ; không chạy lệnh Cluster trên Redis standalone và kỳ vọng thành công.

### 3.2. Các thông tin phải lưu

| Nhóm | Thông tin |
| --- | --- |
| Redis server | redis_version, build, OS/platform, container image digest |
| Topology | Standalone/Sentinel/Cluster, primary/replicas, node IDs/slots |
| Persistence | appendonly, appendfsync, RDB save schedule, dir/appenddirname |
| Dataset | db size, key count, expire count, loại dữ liệu và large keys |
| Security | TLS, ACL roles, authentication mode, allowed commands |
| Modules | Module names, module versions, load arguments, custom data types |
| Java | JDK, Spring Data Redis, Spring Boot, Lettuce/Jedis versions |
| Operations | Exporters, backup agents, restore scripts, alert policies |
| SLO | Latency p99, allowed read staleness, RPO, RTO |
| Deploy | Current/future image, change window, rollback owner |

Không đưa plaintext secrets, token hay credentials vào compatibility report.

### 3.3. Module inventory

~~~bash
redis-cli MODULE LIST
~~~

Trên một số bản Redis mới, tính năng formerly shipped as separate modules có thể được đóng gói/tích hợp khác đi. **Đừng suy luận chỉ từ tên sản phẩm “Redis” rằng mọi module command đều hiện diện**. Kiểm tra bằng **MODULE LIST** khi được hỗ trợ, command introspection và integration tests.

### 3.4. Client inventory

Ngoài phiên bản Maven/Gradle dependencies, cần biết:

- App dùng RedisTemplate, ReactiveRedisTemplate, Lettuce async/sync hay Jedis?
- Redis connection có dùng RESP2/RESP3?
- Driver có tự retry MOVED/ASK không?
- Có pipelines, transactions, Lua, Redis Functions hoặc client-side caching?
- Serializer của key/value là UTF-8 String, JSON, JDK serialization hay binary?
- Có server-side modules yêu cầu codec hoặc client API đặc thù?
- Có tooling cũ dùng redis-cli, backup scripts hoặc custom health checks?

Chỉ liệt kê dependency là chưa đủ; cần biết **những tính năng thực sự được gọi trên đường chạy production**.

## 4. Kiểm tra command availability trước khi rollout

Redis có các lệnh introspection giúp biết server đang chạy hỗ trợ command nào.

~~~bash
redis-cli COMMAND INFO GET
redis-cli COMMAND INFO SET
redis-cli COMMAND INFO XREADGROUP
redis-cli COMMAND INFO FCALL
redis-cli COMMAND INFO JSON.GET
redis-cli COMMAND DOCS GET
~~~

**COMMAND DOCS** và cấu trúc output của command metadata phụ thuộc Redis version; Redis cũ có thể chưa hỗ trợ lệnh introspection mới. Khi không có introspection, dựa vào tài liệu phiên bản đích và integration test trên Redis test.

### 4.1. Một tên lệnh có thể tồn tại nhưng option không

Ví dụ **SET** là lệnh lâu đời nhưng các options như **GET**, **KEEPTTL**, các điều kiện expire bổ sung, hoặc các lệnh chuyên biệt khác được thêm ở các phiên bản khác nhau. COMMAND INFO SET có thể cho thấy SET tồn tại nhưng chưa đủ chứng minh mọi option bạn định truyền đều được hỗ trợ.

Hãy test **đúng command syntax và options**, không chỉ tên lệnh.

### 4.2. Lệnh dùng module không tự thuộc Redis core

~~~text
GET         -> lệnh core
HGET        -> lệnh core
XREADGROUP  -> lệnh core cho Streams
JSON.GET    -> lệnh cung cấp bởi RedisJSON/packaging tương thích
TS.ADD      -> lệnh cung cấp bởi RedisTimeSeries
FT.SEARCH   -> lệnh thuộc khả năng search/query được hỗ trợ
BF.ADD      -> lệnh thuộc Bloom functionality khi có
~~~

Availability phụ thuộc **server version, distribution, module version và config**. Không dùng “Redis version X” như bằng chứng duy nhất rằng FT.SEARCH hoặc JSON.GET chắc chắn tồn tại.

### 4.3. Unknown command không phải lỗi mạng

Ví dụ:

~~~text
(error) ERR unknown command 'FCALL'
~~~

Điều tra **server capability** (version/command enabled), không tăng TCP timeout hoặc retry nguyên lệnh mãi.

Một lệnh có thể bị vô hiệu hóa/rename hoặc hạn chế bởi môi trường managed. Cần phân biệt **unknown command**, **NOPERM**, **WRONGTYPE**, **CROSSSLOT**, **MOVED**, **TRYAGAIN** và **OOM**.

### 4.4. Command metadata và runtime test bổ trợ nhau

| Kiểm tra | Cho biết | Không chứng minh |
| --- | --- | --- |
| COMMAND INFO | Lệnh có trong command table không | Mọi tổ hợp option đúng |
| COMMAND DOCS | Cấu trúc, flags, docs nếu hỗ trợ | App serializer vẫn tương thích |
| MODULE LIST | Module được server liệt kê | Dữ liệu module chắc chắn restore được |
| Integration test | Đúng command/path cụ thể hoạt động | Mọi dữ liệu production đều đúng |
| Restore test | Dữ liệu backup có thể load trên đích | Mọi Java workflow đều chạy |
| Load/failover test | Tải và topology behavior | Hướng downgrade có đọc file mới hay không |

### 4.5. Cách tạo danh sách commands thực sự sử dụng

Kết hợp:

- Source-level inventory trong mã Java, Lua, configuration.
- Client instrumentation theo loại command (low-cardinality).
- Redis INFO commandstats để thấy commands thực thi gần đây.
- Phân tích scripts/Functions và operational commands.
- Special jobs chạy định kỳ, command chỉ xuất hiện khi failover/backup.

**INFO commandstats là counter từ khi server khởi chạy** và không đảm bảo nhìn thấy các paths hiếm khi chạy. Không dùng nó làm bằng chứng lệnh không được dùng trong toàn hệ thống.

## 5. Tương thích semantics và kiểu phản hồi

Ngay cả khi command tồn tại, cấu trúc response và side effects có thể khác giữa modes, versions, libraries hoặc options.

Ví dụ String key:

~~~redis
SET lab:upgrade:session "abc" EX 300
TTL lab:upgrade:session
GET lab:upgrade:session
~~~

Nếu ứng dụng giả định TTL luôn được giữ khi cập nhật:

~~~redis
SET lab:upgrade:session "updated"
TTL lab:upgrade:session
~~~

Lệnh SET thường **gỡ expire cũ** trừ khi dùng option/phương pháp giữ TTL thích hợp. Đây là **bug semantics**, không phải lỗi format RDB.

### 5.1. Những hợp đồng cần kiểm thử

- GET khi key không tồn tại: nil/null được client map ra sao?
- TTL -1 (không TTL) khác -2 (không có key).
- MGET nhiều key: thứ tự response ứng với thứ tự input.
- HGETALL: map field/value được parser nào xử lý?
- ZRANGE options: score ordering/representation.
- Streams: XREADGROUP/XACK/XAUTOCLAIM với PEL và consumer.
- SCAN: cursor dạng protocol và iteration semantics.
- Transaction: MULTI/EXEC có bao nhiêu replies và errors?
- Lua/Functions: KEYS/ARGV và error replies.

### 5.2. Không có rollback tự động trong MULTI/EXEC

Việc nâng cấp server không biến Redis MULTI/EXEC thành SQL transaction rollback-on-runtime-error. Nếu một lệnh trong EXEC lỗi kiểu dữ liệu sau khi những lệnh trước đã chạy, Redis không tự quay ngược tất cả writes.

Ứng dụng phải giữ invariant và retry/idempotency semantics qua upgrade.

### 5.3. Binary data và serializer

Redis lưu bytes, không biết Java value là JSON, Java native serialization hay protobuf. Cùng GET trên server mới vẫn có thể trả đúng bytes nhưng Java client mới dùng serializer khác sẽ không decode được.

**Compatibility không chỉ kiểm tra Redis command reply**, mà còn phải test end-to-end serialization qua ứng dụng thật.

## 6. RESP2, RESP3 và HELLO

RESP là giao thức trao đổi command/reply giữa client và Redis. **RESP2** vẫn phổ biến; **RESP3** cung cấp thêm types như maps, sets, booleans, nulls và push messages.

Trên môi trường thử nghiệm và client hỗ trợ:

~~~redis
HELLO 2
HELLO 3
~~~

**HELLO** được hỗ trợ ở các phiên bản Redis tương ứng, và thay đổi protocol cho chính connection. Không gửi HELLO 3 qua driver chưa hỗ trợ RESP3 rồi kỳ vọng parser tự thích nghi.

### 6.1. Những nơi response type ảnh hưởng Java

| Tình huống | Rủi ro |
| --- | --- |
| HGETALL | Driver/raw parser giả định flat array, nhưng RESP3 có map reply |
| Null reply | Thư viện cũ giả định một kiểu nil cụ thể |
| Client tracking | RESP3 push messages yêu cầu driver xử lý bất đồng bộ |
| Pub/Sub | Push frames khác request/reply thông thường |
| Admin tooling | Parser text tự viết dựa trên redis-cli output có thể sai |

**Redis official client có thể chuẩn hóa trả về theo API của nó**, nên không có nghĩa Java application luôn trực tiếp thấy từng RESP type. Vẫn cần test đúng client configuration và decoder.

### 6.2. Thử contract hai protocol modes

Tạo một bảng:

~~~text
Feature             RESP2 test      RESP3 test
GET String          PASS            PASS
HGETALL Hash        PASS            PASS
ZSCAN cursor        PASS            PASS
Pub/Sub             PASS            PASS
Client tracking     N/A/conditional PASS/conditional
Unknown reply type  FAIL?           PASS?
~~~

Thay các kết quả giả định bằng **kết quả chạy thật**. Không tuyên bố RESP3 luôn nhanh hơn hoặc an toàn hơn RESP2; lựa chọn theo driver và tính năng.

### 6.3. Kết nối TLS và xác thực

Thay Redis executable có thể đi cùng cập nhật TLS library, cipher suite, ACL hoặc certificate policy. Khi client nhận **SSL handshake failure** hay **NOAUTH**, phải điều tra kết nối/bảo mật chứ không gán lỗi cho RDB.

## 7. ACL, command renames và quyền runtime

Redis ACL cho phép hạn chế command categories và key patterns. Khi ứng dụng nâng cấp thư viện và bắt đầu gọi command mới, quyền cũ có thể không đủ.

Trên môi trường được cấp quyền:

~~~bash
redis-cli ACL WHOAMI
redis-cli ACL CAT
redis-cli ACL CAT read
redis-cli COMMAND INFO GET
~~~

### 7.1. Lệnh tồn tại nhưng bị từ chối

~~~text
(error) NOPERM this user has no permissions to run the 'fcall' command
~~~

Đây là **authorization failure**, không phải Redis không hỗ trợ Redis Functions. Cần kiểm tra effective ACL của connection đó, log và key patterns.

### 7.2. Upgrade lệnh admin cũng phải kiểm tra quyền

Một backup agent có thể dùng INFO, CONFIG GET hoặc lệnh phục vụ snapshot. Một upgrade script có thể cần MODULE LIST, FUNCTION LIST hoặc CLUSTER SHARDS.

**Không cấp @all hoặc ACL wildcard cho toàn ứng dụng** chỉ để vượt qua lỗi trong upgrade. Tách quyền giữa runtime service, exporter, backup agent và operator.

### 7.3. Command rename/disable và ứng dụng cũ

Một số deployment dùng rename-command hoặc chế độ quản trị đặc thù để hạn chế lệnh. Command introspection và ACL có thể phản ánh các điều kiện ấy. Khi thay image, kiểm tra những thiết lập bảo mật có còn được hỗ trợ/áp dụng như trước không.

### 7.4. Không lưu ACL secrets trong report

Hồ sơ compatibility chỉ cần user roles và quyền command/key categories; không xuất nguyên ACL LIST có hash/secrets hoặc connection strings chứa mật khẩu lên tài liệu công khai.

## 8. Redis Cluster và lệnh đa key

Một ứng dụng standalone dùng MGET trên các key bất kỳ có thể lỗi **CROSSSLOT** khi chuyển sang Cluster hoặc thay driver.

Ví dụ:

~~~text
cart:{cart:1001}:items
cart:{cart:1001}:coupon
cart:{cart:1002}:items
~~~

Hai key đầu cùng hash tag, được đảm bảo cùng slot theo Redis Cluster. Key cart 1002 không được đảm bảo cùng slot với key cart 1001.

### 8.1. Tính slot trước khi kiểm tra lệnh

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 'cart:{cart:1001}:items'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'cart:{cart:1001}:coupon'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'cart:{cart:1002}:items'
~~~

Slot bằng CRC16/XMODEM modulo 16.384 trên key hoặc hash tag hợp lệ. Cùng primary không nhất thiết cùng slot. Redis Cluster không tự gộp nhiều slots vào một transaction.

### 8.2. Những tính năng phải kiểm tra

- MGET/MSET, DEL với nhiều keys.
- RENAME/COPY source và destination.
- UNION/INTER/DIFF cho Set/Sorted Set.
- WATCH/MULTI/EXEC nhiều keys.
- Lua EVAL/FCALL truy cập nhiều keys.
- XREAD/XREADGROUP nhiều stream keys.
- Pipeline trên nhiều shards và response ordering.
- Read replica routing, MOVED/ASK/TRYAGAIN khi reshard.

### 8.3. Driver có thể scatter–gather, nhưng không phải transaction

Một Java Cluster client có thể chia logical multi-key operation thành nhiều commands rồi ghép results. Hành vi tùy API/driver và **không tương đương một server-side atomic multi-key command**.

Nếu nghiệp vụ cần transaction, phải đặt các keys cùng slot hoặc thay kiến trúc; không chỉ cập nhật Lettuce rồi giả định CROSSSLOT sẽ biến mất.

### 8.4. Topology cũng là compatibility contract

Trong upgrade/failover, slot owners có thể đổi. Client phải refresh topology và xử lý redirects. Test Cluster không được chỉ chạy GET trên một primary; cần thử MOVED/ASK, replica promotion và read routing trên môi trường cách ly.

## 9. RDB: định dạng snapshot và giới hạn tương thích

**RDB** là biểu diễn nhị phân của trạng thái Redis tại một thời điểm snapshot. RDB có header/version và những encoding/type identifiers riêng; Redis phiên bản mới có thể viết dữ liệu bằng encoding/semantics mà bản cũ không hiểu.

~~~mermaid
flowchart LR
    A["Redis nguồn"] --> B["RDB snapshot nhất quán"]
    B --> C["Bản sao bất biến"]
    C --> D{"Redis đích đọc được?"}
    D -->|Có| E["Load rồi đối soát"]
    D -->|Không| F["BLOCKED: restore/format"]
~~~

### 9.1. Những gì RDB có thể chứa

- Key names, values String/Hash/List/Set/ZSet/Streams và metadata.
- Thời điểm expire của các key có TTL.
- Stream IDs, consumer groups, PEL và các thông tin liên quan.
- Auxiliary metadata và checksum/format version.
- Serialized values của module data types khi có.

Không nên giả định RDB chỉ chứa những cặp key–value văn bản.

### 9.2. Nâng cấp khác hạ cấp

Redis mới có thể đọc nhiều format RDB cũ **trong phạm vi hỗ trợ**, nhưng không mặc định mọi cặp version/module đều tương thích. Redis cũ có thể **không đọc được RDB mới** dù ứng dụng chỉ lưu String; format version hoặc payload encoding có thể khác.

### 9.3. Kiểm tra trên bản sao snapshot

~~~bash
redis-check-rdb /path/to/copied-dump.rdb
~~~

Chỉ chạy với **bản sao**, không sửa file production. Công cụ kiểm tra cấu trúc/integrity **không chứng minh dữ liệu có nghĩa nghiệp vụ đúng**.

Tiếp tục chạy Redis đích trong môi trường cô lập với data directory riêng, xem logs, INFO persistence, đếm keys, so TYPE/PTTL và chạy command/Java contract tests. Thành công nghĩa là **đã kiểm chứng chính cặp version và dataset này**, không phải giấy bảo hành mọi deployment.

### 9.4. Tránh copy tệp đang thay đổi

Một file RDB đang được tạo hoặc bị thay thế có thể chưa hoàn tất. Dùng backup method/provider snapshot được hỗ trợ, xác minh background save thành công và tính nhất quán của bộ dữ liệu trước khi đem đi restore.

### 9.5. Không sửa header RDB thủ công

Đổi vài byte chỉ để làm phiên bản cũ chấp nhận file không thay đổi được encodings thực sự. Kết quả có thể là corrupted data hoặc bypass được một check nhưng hỏng khi load.

## 10. AOF: từ command log đến multi-part AOF

**AOF** giúp Redis tái dựng state từ writes được append theo policy persistence. AOF không chỉ là một file văn bản đơn giản; Redis 7+ dùng **multi-part AOF** với manifest, base và incremental files.

### 10.1. Dạng command stream

AOF có thể chứa những lệnh dưới dạng RESP-encoded command stream. Nếu bản mới ghi commands/options chưa được bản cũ hỗ trợ, downgrade đọc AOF mới có thể thất bại.

### 10.2. Redis 7+ multi-part AOF

Ví dụ cấu trúc:

~~~text
appendonlydir/
    appendonly.aof.manifest
    appendonly.aof.1.base.rdb
    appendonly.aof.2.incr.aof
    appendonly.aof.3.incr.aof
~~~

Tên và số thứ tự chỉ minh họa; manifest xác định file hợp lệ.

- **Base file** chứa state nền sau rewrite; có thể dùng RDB hoặc AOF encoding.
- **Incremental files** chứa commands phát sinh tiếp theo.
- **Manifest** khai báo file sequence/type mà Redis dùng khi recovery.

### 10.3. Không backup mỗi một file .aof

Với multi-part AOF, phải giữ **manifest và toàn bộ files nó tham chiếu**, nhất quán tại thời điểm snapshot. Copy từng file lúc Redis đang ghi có thể tạo tổ hợp manifest/base/incremental không đồng bộ.

Không xóa file cũ chỉ vì timestamp/sequence thấp: Redis mới là thành phần quyết định file đang được dùng.

### 10.4. BGREWRITEAOF không tạo format downgrade

Rewrite tạo biểu diễn gọn hơn của trạng thái hiện hành, không hứa làm AOF tương thích với Redis cũ. Base có thể là RDB encoding mới, incremental có thể chứa commands mới.

### 10.5. Kiểm tra AOF đúng phiên bản và trên bản sao

~~~bash
redis-check-aof /path/to/copied-aof-or-manifest
~~~

Cú pháp và khả năng nhận manifest khác theo Redis version; kiểm tra hướng dẫn của **đúng binary tool** trước khi chạy. Không dùng **--fix** trên bản duy nhất vì có thể truncate/cắt dữ liệu. Luôn theo sau bằng restore thực tế.

## 11. DUMP/RESTORE: binary payload có version

**DUMP** trả serialized representation của một key dưới dạng binary-safe bytes. **RESTORE** nạp payload vào key đích, với TTL và options.

Cú pháp minh họa:

~~~redis
RESTORE lab:restore:example 0 <binary-payload> REPLACE
~~~

Phần **<binary-payload>** là placeholder, không phải payload có thể paste vào Redis CLI.

### 11.1. Quy tắc quan trọng

- **DUMP** không tự mang theo TTL ở dạng trực tiếp ứng dụng có thể bỏ qua; nếu cần bảo toàn hạn, phải thu TTL/deadline.
- **RESTORE key ttl payload** nhận TTL tính bằng **milliseconds**.
- **ttl=0** thường nghĩa key không có hạn.
- **REPLACE** ghi đè key đích nếu hợp lệ.
- **ABSTTL** ở các phiên bản hỗ trợ diễn giải ttl là mốc Unix milliseconds tuyệt đối.
- Payload có định dạng/phiên bản/checksum, phải được runtime đích hỗ trợ.

### 11.2. Không xem DUMP/RESTORE là đường tắt downgrade

Serialized payload từ phiên bản mới có thể không được bản cũ hiểu, hoặc chứa module data đòi decoder đang thiếu. RESTORE có thể trả lỗi checksum/version/module.

### 11.3. Không copy raw DUMP như terminal text

Output là bytes nhị phân; có thể chứa NUL/control bytes. Dùng Java binary-safe client hoặc migration tooling hỗ trợ giữ nguyên payload, đừng copy thủ công qua terminal.

### 11.4. TTL là business contract

Key còn 90 giây trước backup nhưng restore sau 30 giây có thể cần deadline cũ (còn 60 giây), không phải reset về 90 giây. Quy định rõ giữ absolute deadline hay mở hạn mới trước khi chạy migration.

## 12. Ma trận hướng RDB/AOF/RESTORE và rollback

| Nguồn → đích | Đánh giá mặc định | Bằng chứng bắt buộc |
| --- | --- | --- |
| RDB cũ → Redis mới | Có thể được hỗ trợ | Restore test theo exact version/module |
| RDB mới → Redis cũ | **Không được giả định** | Vendor support + thử; thường cần backup trước upgrade |
| AOF cũ → Redis mới | Có điều kiện | Replay/load test và parity |
| AOF mới → Redis cũ | Rủi ro cao | Không chọn khi chưa chứng minh |
| DUMP cũ → RESTORE mới | Có thể | Bytes/TTL/type/module tests |
| DUMP mới → RESTORE cũ | Không mặc định | Test riêng hoặc export/migrate |
| RDB module data → thiếu module | BLOCKED | Module capability + decoder |
| Cluster → Cluster | Nhiều node/shards | Backup đủ shards và topology plan |

### 12.1. Chốt cặp phiên bản cụ thể

~~~text
SOURCE: redis-x.y.z + module versions
TARGET: redis-a.b.c + module versions
BACKUP: RDB / multi-part AOF / managed snapshot
TEST: load, TYPE/PTTL, module, Java command paths
RESULT: PASS / CONDITIONAL / BLOCKED
~~~

Không kết luận cả một dải major versions PASS nếu chỉ test một patch version trên sample nhỏ.

### 12.2. Rollback không tự giữ những writes mới

Giả sử sau cutover Redis mới nhận 1000 đơn hàng. Nếu rollback bằng **RDB chụp trước cutover**, 1000 writes đó có thể mất nếu không có replay, dual-write, transaction log hoặc reconciliation.

**RPO/RTO thực tế** phải dựa trên toàn bộ rollback plan, không chỉ tốc độ copy snapshot.

### 12.3. Chiến lược khác nhau theo vai trò Redis

- **Cache có thể rebuild**: có thể chấp nhận cold cache; phải chống cache stampede và DB overload.
- **Streams/queues/idempotency markers**: cần replay/dedup để không mất/trùng work.
- **Nguồn sự thật quan trọng**: cần migration/durability/recovery nghiêm ngặt, không đơn giản copy file và restart.

## 13. Module Redis và khả năng decode dữ liệu khi restore

Redis core quản lý những kiểu dữ liệu chuẩn. **Modules** hoặc các khả năng được phân phối tích hợp có thể bổ sung commands, custom data types, indexes và serialization riêng. Vì thế JSON.GET hoạt động ở nguồn không chứng minh nó được hỗ trợ ở đích, hoặc JSON document đã được restore với cùng semantics.

### 13.1. Bốn lớp kiểm tra module

1. **Runtime/binary:** module tương thích với Redis server version, OS và kiến trúc CPU đích không?
2. **Command API:** lệnh/options, ACL categories và reply types có tương thích Java driver không?
3. **Data serialization:** module ở đích có đọc được serialized module data trong RDB/AOF không?
4. **Index/behavior:** query schema, analyzer, scoring, retention và compaction rules có cho cùng kết quả không?

### 13.2. Vì sao thiếu module có thể khiến RDB không load?

Module có thể đăng ký kiểu dữ liệu và callbacks riêng để Redis serialize/deserialize payload. Redis core không nhất thiết biết cách đọc payload đó nếu module không được load hoặc version không hỗ trợ format.

Vì vậy restore có thể fail **ngay cả khi nhiều key chuẩn trong cùng RDB không có vấn đề**.

### 13.3. Version module không đồng nghĩa version Redis

Ví dụ Redis server target đã nâng cấp nhưng RedisTimeSeries binary chưa tương thích với server ABI. Hoặc module mới load thành công nhưng không đọc format của phiên bản cũ.

Cần kiểm tra release/compatibility information của **cặp version cụ thể**, không chỉ module name. Với custom module, cần test serialized datatype versions và kiểm tra migration path do nhà phát triển module cung cấp.

### 13.4. Managed service khác self-hosted

Provider có thể tích hợp Redis Search/JSON theo cách đóng gói riêng, hạn chế MODULE LOAD hoặc cung cấp snapshot proprietary. Không giả định có thể đem binary .so hoặc file backup của provider A nạp trực tiếp vào provider B.

## 14. Ma trận RedisJSON, Search, TimeSeries, Bloom và custom modules

| Thành phần | Commands ví dụ | Kiểm thử bắt buộc |
| --- | --- | --- |
| **RedisJSON** | JSON.SET, JSON.GET, JSON.MGET | Paths, nulls, numeric values, UTF-8, TTL |
| **Search/Query** | FT.CREATE, FT.SEARCH, FT.INFO | Schema, indexing, query, scoring, vector search |
| **RedisTimeSeries** | TS.CREATE, TS.ADD, TS.MRANGE | Retention, labels, compaction, samples |
| **RedisBloom** | BF.RESERVE, BF.ADD, BF.EXISTS | Parameters, false positives, import/export |
| **Custom module** | Lệnh riêng nhà phát triển | Module ABI, data type format, backward reader |
| **Redis Functions** | FUNCTION LOAD, FCALL | Function engine, persistence, ACL, Cluster keys |

Các command chỉ có ở môi trường **được hỗ trợ** và có thể khác tên/đóng gói theo version/distribution. Không chạy lệnh ghi vào production chỉ để kiểm tra capability.

### 14.1. RedisJSON: dữ liệu và client representation

Test:

- Nested object/array, null và string Unicode.
- JSONPath expressions như ứng dụng đang dùng.
- Số nguyên lớn, decimal/float và mapping sang Java types.
- JSON.MGET qua Cluster với chính keys thật của workload.
- TTL trên Redis key so với field-level semantics nếu có.
- Update/delete JSON path rồi đọc lại sau restore/failover.

**String key chứa JSON do Java tự serialize** khác **RedisJSON-native data type**. Hai cách có yêu cầu module/restore hoàn toàn khác nhau.

### 14.2. Search: index có thể là dữ liệu vận hành quan trọng

Test:

- Index schema/field types với FT.INFO.
- Full-text, exact-match, prefix, language tokenizer.
- Numeric/tag filters, sorting, pagination.
- Vector similarity và distance metrics nếu dùng vector.
- Dữ liệu source Hash/JSON có được index đầy đủ không.
- Thời gian backfill/rebuild và khả năng serve queries khi index đang rebuild.

Không giả định mọi packaging/version sẽ restore index metadata và internal structures giống nhau. Nếu phải rebuild index, đó là một **giai đoạn deployment**, phải đo thời gian và xác định readiness riêng.

### 14.3. RedisTimeSeries: dữ liệu và quy tắc

Test TS.RANGE/TS.MRANGE trên dataset đại diện với retention, label filters, duplicate timestamps, compaction rules, aggregation buckets, timezone/timestamp conventions.

Chỉ kiểm tra TS.ADD trả OK không đủ chứng minh các rule aggregation vẫn đúng.

### 14.4. Bloom filter: false positive là đặc tính

Filter có thể trả positive nhầm theo xác suất. Test cấu hình capacity/error rate, expansion, import/export và behavior phiên bản mới. Nếu rebuild filter theo thứ tự khác, bit pattern không nhất thiết giống dù ý nghĩa sử dụng vẫn chấp nhận được.

Định nghĩa acceptance criteria theo **false-positive-rate**, khả năng không bỏ sót phần tử đã thêm theo contract và dữ liệu test.

### 14.5. Custom module cần tài liệu serialization

Kiểm tra C/Rust module binary, Redis Modules API compatibility, dynamic linking, dữ liệu cũ trong RDB, snapshots, code load callbacks và cách phát hiện lỗi. Không nạp một module tự tìm thấy trên mạng vào instance có dữ liệu thật.

## 15. TTL, expiration và mốc thời gian restore

TTL là phần semantics dễ sai vì thời gian backup, downtime và restore có thể khiến key bị xóa đúng theo clock dù chúng tồn tại lúc snapshot.

~~~redis
SET lab:upgrade:token abc EX 120
PTTL lab:upgrade:token
~~~

### 15.1. Expiration dùng deadline

Redis lưu thời điểm hết hạn của key. Key còn hai phút lúc backup nhưng restore sau mười phút có thể đã expired và bị loại khi load/lookup.

Vì vậy **key count sau restore khác trước backup chưa nhất thiết do file hỏng**.

### 15.2. Kiểm tra TTL có hệ thống

- TTL=-2 (key không có), -1 (còn key nhưng không TTL), giá trị không âm.
- PTTL theo milliseconds nếu cần độ phân giải cao.
- Snapshot timestamp và restoration start time.
- Expiry/renewal của session, lock và idempotency markers.
- Behavior khi key hết hạn trong lúc app đang xử lý.

### 15.3. SET thường và KEEPTTL

Một service mới có thể thay code refresh cache và vô tình gỡ TTL qua SET thường. File restore vẫn đúng nhưng key sau update trở nên persistent ngoài ý muốn.

Test logic Java với **SET ... KEEPTTL**, EX/PX hoặc API Duration tương ứng.

### 15.4. Expiration có thể là rủi ro bảo mật

Giữ token lâu hơn deadline có thể nghiêm trọng hơn mất một cache key. Acceptance tests cần bao gồm **security invariants**: revoke, expire, refresh, stale window.

## 16. Kiểu dữ liệu chuyên biệt và trạng thái ẩn

Kiểm tra GET/SET là chưa đủ khi module Redis dùng Streams, Sorted Sets, Lists, Hashes và các cấu trúc chuyên biệt.

### 16.1. Streams và consumer groups

Trên **dataset lab** với group tồn tại:

~~~bash
redis-cli XINFO STREAM lab:upgrade:stream
redis-cli XINFO GROUPS lab:upgrade:stream
redis-cli XPENDING lab:upgrade:stream group-name
~~~

So sánh:

- Entry IDs và payload.
- Group last-delivered ID.
- Pending Entries List (PEL).
- Consumer ownership và delivery count theo contract.
- XACK/XAUTOCLAIM behavior sau restore.
- Trimming, retention và retry/dedup.

**Chỉ khôi phục XADD entries mà thiếu PEL/consumer group state** có thể khiến work được xử lý lặp hoặc bỏ sót.

### 16.2. Sorted Sets

Test score precision, ordering của những members đồng điểm, ZRANGE, ZSCORE, range-by-score, pagination. Redis dùng floating-point score và không phải mọi số thập phân tùy ý đều được biểu diễn chính xác.

### 16.3. Encodings nội bộ không phải application contract

Redis có thể thay đổi encoding của Hash/Set/List giữa releases. OBJECT ENCODING là tool chẩn đoán, không nên dùng làm điều kiện nghiệp vụ, không nên dựa vào thứ tự scan như một thứ tự ổn định.

### 16.4. Bitmap, HyperLogLog, Geo

Test GETBIT/BITCOUNT với offsets, PFCOUNT với sai số ước lượng, GEOSEARCH radius/co-ordinates và boundary cases. Nếu serializer đổi, binary values có thể bị hỏng mà DB size vẫn bình thường.

### 16.5. Data parity phải có invariant

Không chỉ so key count. Một RDB 1 triệu keys có thể chứa cùng số lượng key nhưng sai TTL, Streams offsets, ZSet scores hay module index. Kiểm tra invariants gắn nghiệp vụ.

## 17. Lua scripts, Redis Functions và khả năng khôi phục

Redis hỗ trợ Lua scripting qua EVAL/EVALSHA; các phiên bản mới có **Redis Functions** với hệ thống quản lý library riêng.

### 17.1. Lua script cache không phải cơ chế lưu source bền vững thay cho ứng dụng

Ứng dụng dùng EVALSHA có thể nhận **NOSCRIPT** khi script không có trong script cache, ví dụ sau restart hoặc failover. Cần chiến lược load/retry bằng EVAL hoặc SCRIPT LOAD phù hợp.

**Không giả định script cache sống vĩnh viễn qua mọi upgrade** hoặc NOSCRIPT có nghĩa Redis command bị mất tương thích.

### 17.2. Redis Functions có lifecycle riêng

Tại các phiên bản hỗ trợ:

~~~bash
redis-cli FUNCTION LIST
redis-cli FUNCTION STATS
~~~

Library functions có cơ chế persistence/replication phù hợp server, nhưng trong migration vẫn phải kiểm tra liệu library source, function names, engine version và ACL có sẵn trên target sau restore.

### 17.3. Mỗi function/script cũng cần same-slot ở Cluster

Một FCALL/EVAL truy cập nhiều keys phải khai báo và tuân thủ Cluster key routing; nâng cấp library không xóa ràng buộc CROSSSLOT.

### 17.4. Test rollback behavior và idempotency

MULTI/EXEC hoặc script có thể trả runtime error sau khi một số writes đã chạy. Nâng cấp không mang đến rollback SQL. Test retry khi timeout hoặc NOSCRIPT và dùng operation ID/dedup với workflow có side effects.

### 17.5. Function code được quản lý như artifact có version

Lưu library code ở source control/deployment pipeline, ghi checksum/version và test tính đúng. Không dựa duy nhất vào việc function tồn tại trên Redis hiện tại để có thể khôi phục nó trong disaster recovery.

## 18. Compatibility của Java client và serializer

Một nâng cấp Redis server thường đi kèm đổi Java client (Lettuce/Jedis), Spring Data Redis, Spring Boot hoặc JDK. Đó là **một bề mặt tương thích khác**.

### 18.1. Những thứ cần khóa phiên bản

| Thành phần | Kiểm thử |
| --- | --- |
| JDK runtime | TLS, DNS, virtual threads, timeouts, charset |
| Lettuce/Jedis | RESP mode, Cluster topology, retries, command support |
| Spring Data Redis | RedisTemplate/Reactive API, transactions, serializers |
| Jackson/JSON codec | JSON numeric/null/date compatibility |
| Binary codec | Schema version/protobuf/Java serialization |
| Cache abstraction | TTL, serialization, cache key generation |
| Observability | Micrometer, native command latency metrics |
| Connection security | ACL username, password, TLS CA/SNI |
| Operational scripts | CLI version, shell tools, backup/restore code |

### 18.2. Java serializer không phải Redis encoding

Redis nhận bytes. Khi chuyển một service từ **JdkSerializationRedisSerializer** sang **GenericJackson2JsonRedisSerializer** hoặc String codec, key cũ vẫn nằm ở server nhưng client mới có thể không giải mã được.

Cần test **old writes → new reads**, **new writes → old reads** nếu rollback client cần đọc dữ liệu mới, và migration schema/TTL.

### 18.3. Key serializer thay đổi có thể đổi Cluster slot

Nếu Java client trước dùng StringRedisSerializer UTF-8 còn bản mới gắn prefix, đổi charset hoặc dùng binary serialized key, Redis tính CRC16 trên **bytes khác**, nên slot routing thay đổi.

Điều này có thể biến MGET cùng slot thành CROSSSLOT hoặc khiến application “mất key” vì tên thực thay đổi.

### 18.4. Reply contract Java null/empty/exception

Test ít nhất:

- GET missing key map ra null/empty Optional.
- MGET nếu có missing values và preserve ordering.
- HGETALL empty Hash và map types.
- Streams consumer group replies và ack behavior.
- ZSet double score/BigDecimal conversion.
- Lua integer/array replies.
- Module JSON/Search/TimeSeries reply formats.

### 18.5. Cảnh giác implicit retry

Một phiên bản driver mới có thể thay timeout, backoff hoặc topology refresh defaults. Với INCR, XADD, payment idempotency marker, mất reply rồi retry có thể nhân đôi effect.

Đo retry attempts, responses ambiguous, và có **application-level idempotency** cho operations không an toàn khi lặp.

## 19. Smoke test Java trên Redis đích

Ví dụ Java 17+ và Lettuce để test command cơ bản trên **Redis test**:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisUpgradeSmokeTest {

    public static void main(String[] args) {
        RedisClient client =
            RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {

            RedisCommands<String, String> redis = connection.sync();
            String prefix = "lab:upgrade:smoke:";

            String a = prefix + "value";
            String counter = prefix + "counter";
            String map = prefix + "hash";

            redis.setex(a, 60, "v1");
            require("v1".equals(redis.get(a)), "GET mismatch");
            require(redis.ttl(a) > 0, "Missing TTL");

            redis.set(counter, "0");
            require(redis.incr(counter) == 1L, "INCR mismatch");

            redis.hset(map, "field1", "value1");
            require(
                "value1".equals(redis.hget(map, "field1")),
                "HGET mismatch"
            );

            redis.del(a, counter, map);
            System.out.println("PASS: core commands and TTL");
        } finally {
            client.shutdown();
        }
    }

    private static void require(boolean ok, String reason) {
        if (!ok) {
            throw new IllegalStateException(reason);
        }
    }
}
~~~

### 19.1. Giới hạn của ví dụ

- Chỉ dùng local Redis test, không chạy trên data production.
- Mã chưa cấu hình TLS/ACL, retry, Cluster và command modules.
- Không phải bộ compatibility test đầy đủ.
- RedisClient production nên được quản lý/tái sử dụng theo lifecycle service.

### 19.2. Mở rộng bằng contract tests

Một test suite thực cần kiểm tra Streams, JSON, Search, scripts, ACL, RESP3, Cluster routing, failover và restore parity theo những tính năng ứng dụng sử dụng.

### 19.3. Test đúng serialized bytes

Đừng chỉ test key mới tự tạo với serializer mới. Phải lấy **dataset cũ thực tế đã được scrub** và thử decode bằng client mới; nếu cần rollback, thử đọc **new writes bằng old client** trong môi trường cách ly.

## 20. Ma trận compatibility contract có thể tự động hóa

Trước nâng cấp, chuyển assumptions của ứng dụng thành một bảng có **test owner, input, expected output, source result, target result và rollback result**.

| ID | Nhóm | Hợp đồng cần kiểm tra | Mức quan trọng |
| --- | --- | --- | --- |
| CMD-01 | Core commands | GET/SET EX/MGET/INCR, nil và error handling | High |
| CMD-02 | Streams | XREADGROUP, XACK, XAUTOCLAIM, group/PEL | Critical nếu làm queue |
| CMD-03 | Transactions | WATCH/MULTI/EXEC và result decoding | Critical |
| CMD-04 | Functions | FCALL/library/ACL/NOSCRIPT path | High nếu sử dụng |
| CLI-01 | Java serializers | Old-value → new-reader và chiều ngược khi cần | Critical |
| CLI-02 | RESP | RESP2/RESP3 reply maps, arrays, nulls, push | High |
| CLI-03 | Routing | Cluster hash slot, MOVED/ASK, failover | Critical với Cluster |
| DATA-01 | RDB | Restore đầy đủ trên exact target build | Critical |
| DATA-02 | AOF | Manifest/base/incremental load đầy đủ | Critical nếu dùng AOF |
| DATA-03 | TTL | Deadlines/session/lock, expiry semantics | High |
| MOD-01 | JSON | JSON paths, encoding, native value | High |
| MOD-02 | Search | Index schemas, query/result parity | High |
| MOD-03 | TimeSeries | Retention, aggregation và sample parity | High |
| SEC-01 | ACL/TLS | Least privilege và handshake client | Critical |
| OPS-01 | Monitoring | Exporter, slowlog, latency metrics | High |
| OPS-02 | Backup | Backup fresh + restore drill | Critical |
| OPS-03 | Rollback | RPO/RTO, new writes và recovery path | Critical |

### 20.1. Mỗi test cần bằng chứng

Một dòng không nên chỉ ghi PASS bằng cảm nhận. Nên kèm:

~~~text
Test ID: DATA-01
Source: Redis vX.Y.Z; module list/checksums
Target: Redis vA.B.C; module list/checksums
Fixture: sanitized_snapshot_2026-11-29
Input: immutable RDB with integrity checksum
Steps: boot isolated target; compare invariants
Expected: key types, PTTL semantics, Stream PEL, JSON queries
Observed: exact counts/results + logs
Result: PASS / CONDITIONAL / BLOCKED
Owner: SRE + data owner
Evidence: test run link/approved artifact
~~~

### 20.2. Cấm biến UNKNOWN thành PASS

Nếu chưa kiểm thử RedisTimeSeries compaction rule hoặc legacy Java serializer, đánh dấu **NOT TESTED** và có risk owner. Không tự điền PASS vì PING thành công.

### 20.3. Phân cấp mức nghiêm trọng

- **Critical**: dữ liệu bị mất, sai quyền, không restore được, hoặc command nghiệp vụ chính lỗi.
- **High**: chức năng quan trọng lỗi nhưng có phương án tạm thời đã kiểm chứng.
- **Medium**: chỉ ảnh hưởng công cụ quản trị hoặc latency không đạt kỳ vọng, có workaround.
- **Low**: tài liệu/metrics hiển thị khác nhưng không ảnh hưởng correctness.

Mức độ phải dựa theo yêu cầu hệ thống, không cứng nhắc theo một mẫu chung.

## 21. Thiết kế staging bằng bản sao dữ liệu đại diện

Một compatibility test chỉ với 5 key String thường không phát hiện lỗi của thực tế có hàng triệu Hash, Stream PEL, module JSON và key TTL.

### 21.1. Nguyên tắc an toàn

1. Sử dụng **backup/snapshot nhất quán** theo quy trình được chấp thuận.
2. Tạo **bản sao bất biến** có checksum và version metadata.
3. Khử dữ liệu nhạy cảm hoặc chọn dataset synthetic có cùng profile.
4. Restore vào environment cô lập, **không kết nối nhầm production**.
5. Khởi động binary đích với module/config tương ứng.
6. Chờ restore/index rebuild và quan sát server logs.
7. Chạy contract tests và data parity tests.
8. Mô phỏng workload đại diện.
9. Thử failover/restart/backup/restore của target.
10. Ghi lại PASS/FAIL, mốc thời gian và artifact evidence.

### 21.2. Dataset đại diện nên có

- String với bytes lớn, ký tự Unicode, binary NUL nếu có.
- Hash/Set/ZSet/List với nhiều phần tử và encoding edge cases.
- Một số key không có TTL; TTL rất ngắn và rất dài.
- Streams, consumer groups, PEL và pending deliveries.
- Lua/Functions libraries.
- JSON documents có nested values, nulls và numeric boundaries.
- Search indexes với query suite chuẩn.
- TimeSeries có retention/compaction labels.
- Bloom filters và custom module data types khi được dùng.
- Key names/hash tags với dấu ngoặc đặc biệt.
- Large keys và hot-key profiles phù hợp production.

### 21.3. Không sao chép PII không cần thiết

Nếu phải dùng production-like snapshot, tuân thủ quyền truy cập, encryption, retention và môi trường cách ly. Đừng xuất session tokens, credentials hoặc dữ liệu thanh toán ra máy developer.

### 21.4. Kiểm tra module index readiness

Module khởi động thành công có thể vẫn đang rebuild index. Readiness test cần kiểm tra query parity hoặc indexing completion theo API module; không chỉ đợi TCP port mở.

### 21.5. Giữ mẫu test có tính lặp lại

Mỗi run ghi snapshot ID, Redis image digest, module binaries/checksums, Java dependency versions, config, command contract fixture và expected results. Nếu không thể lặp lại, một PASS lịch sử không đủ cho release mới.

## 22. Backup nhất quán trước khi upgrade

Một backup có giá trị khi **khôi phục được với quy trình đã test**. Chỉ tồn tại file chưa chứng minh tính đúng.

### 22.1. Những thành phần cần bảo toàn

| Loại | Tối thiểu cần xét |
| --- | --- |
| RDB standalone | Snapshot hoàn chỉnh, đúng version, config, checksum |
| AOF multi-part | Manifest và tất cả base/incremental files được tham chiếu |
| Redis Cluster | Từng shard dataset, topology và chính sách phối hợp thời điểm |
| Redis Functions | Libraries hoặc triển khai source artifacts được kiểm chứng |
| Modules | Module binaries/packages, versions, config và dữ liệu custom |
| Java app | Serializer/version contract, migrations, seed metadata |
| Security | ACL/TLS configuration được sao lưu an toàn và tách quyền |
| Operations | Backup restore scripts, monitoring và alerting config |

### 22.2. Redis Cluster backup không phải một snapshot cluster-wide tự động

Mỗi primary sở hữu một phần dataset, mỗi replica có trạng thái riêng. Sao lưu một node không sao lưu đủ cả Cluster; sao lưu các nodes lần lượt không nhất thiết tạo **một ảnh chụp giao dịch nguyên tử toàn Cluster**.

Nếu ứng dụng đòi consistency xuyên shard, phải định nghĩa phương pháp phối hợp writes/application checkpoint và kiểm tra RPO phù hợp.

### 22.3. Chụp trước cutover và sau khi ổn định

Một chiến lược thường có:

- **Pre-upgrade immutable backup** với compatibility đã kiểm tra cho rollback binary cũ.
- **Cutover checkpoint** lưu mốc writes/topology.
- **Post-upgrade backup** sau khi hệ thống mới ổn định, không dùng thay thế bản trước cutover.
- **Offsite/cross-failure-domain copy** theo RPO và chính sách bảo mật.
- **Restore drill** không phụ thuộc duy nhất vào môi trường production còn sống.

### 22.4. Vấn đề encryption/checksum

Backup trong cloud cần mã hóa, kiểm soát keys, quyền đọc và retention. Checksum giúp phát hiện hỏng bytes khi vận chuyển nhưng không chứng minh data parity hoặc correctness. Thử giải mã và restore trên máy độc lập.

### 22.5. Không chạm file active Redis

Không copy đè, đổi tên, xóa hay “fix” AOF manifest/base/incremental khi Redis đang chạy. Muốn thay dữ liệu, hãy dùng quy trình restore offline trên instance cô lập hoặc cơ chế backup/provider chính thức.

## 23. Chiến lược nâng cấp standalone, Sentinel và Cluster

Không có một cách nâng cấp tối ưu cho mọi deployment. Tác động phụ thuộc HA, downtime, module compatibility và target versions.

### 23.1. Standalone Redis

Những lựa chọn:

- Stop/start có maintenance window với backup/restore đã chuẩn bị.
- Dựng instance mới song song và migrate dữ liệu theo quy trình nhất quán.
- Thực hiện application cutover sau contract tests.

Đối với single standalone không có replica, việc dừng thường ảnh hưởng availability. Phải có RTO và phương án rollback.

### 23.2. Sentinel với primary/replica

Có thể thiết kế rolling upgrade khi **đúng cặp Redis versions hỗ trợ replication compatibility** và topology an toàn. Không giả định nâng replica lên target rồi attach primary cũ luôn hoạt động với mọi major versions/modules.

Trước khi promote:

- Replica mới hoàn tất sync, offset/lag chấp nhận được.
- Mọi module commands và Redis Functions cần thiết có trên node mới.
- Cấu hình persistence/ACL/TLS không lệch.
- Java client/Sentinel discovery nhìn đúng primary.
- Có rollback theo hướng binary/data đã được thử.

### 23.3. Redis Cluster

Mỗi shard có primary/replica và slot ownership riêng. Trong rolling upgrade, có thể cùng lúc tồn tại các versions khác nhau **chỉ trong phạm vi compatibility được vendor hỗ trợ và kiểm thử**.

Kiểm tra:

- Cluster bus/protocol và node join behavior.
- Routing MOVED/ASK/TRYAGAIN qua client.
- Slot states migrating/importing; hạn chế reshard trùng upgrade nếu không có kế hoạch.
- Replica synchronization giữa versions và module data.
- Failover election và role changes.
- Persistence của primary mới sau promotion.
- Health/coverage của 16.384 slots.

### 23.4. Blue-green migration

Dựng toàn bộ Redis đích song song cho phép kiểm thử dài hơn và giảm rủi ro trực tiếp với nguồn. Tuy vậy **data synchronization giữa blue và green** và cutover writes mới là phần khó: không tự bảo đảm atomicity hoặc exactly-once.

Có thể cần application dual-read/dual-write có versioning, event log/replay và reconciliation; với cache có thể rebuild, bỏ dữ liệu cũ có thể đơn giản hơn.

### 23.5. Managed Redis

Cloud provider có thể có in-place major upgrade hỗ trợ/dừng các cặp version nhất định. Theo hướng dẫn provider thực tế, không cố thay file binary/dir/config thủ công như self-hosted. Xác minh hành vi backup, module availability, rollback và maintenance window theo chính provider.

## 24. Thứ tự nâng cấp client và server

Một trong những lựa chọn quan trọng là nâng Java client trước hay Redis server trước.

### 24.1. Quy tắc an toàn có điều kiện

Nếu Java client version mới **hỗ trợ cả Redis version cũ và mới**, có thể nâng client trước để chuẩn bị protocol/telemetry và giữ API ở feature level cũ.

Sau đó nâng server; cuối cùng **bật những features mới theo feature flag** sau khi tất cả nodes sẵn sàng.

### 24.2. Vì sao không bật command mới khi fleet còn mixed versions?

Giả sử application bắt đầu gọi FCALL nhưng một số Redis nodes chưa hỗ trợ hoặc chưa có function library. Request routing tới node cũ có thể trả unknown command hoặc function not found.

Giữ feature flag tắt cho tới khi toàn fleet và ACL đã được kiểm chứng. Tránh split-brain behavior giữa những shard hoặc AZ.

### 24.3. Rolling client upgrade và serializer

Ngay cả khi server đã cùng version, hai nhóm Java pods với serializer cũ/mới có thể **ghi đè dữ liệu của nhau theo hai formats**. Nếu rolling app, phải bảo đảm old-read/new-write contract hoặc dùng versioned namespace.

### 24.4. Client rollback cần dữ liệu đọc được hai chiều

Nếu Java mới ghi format mới, rollback ứng dụng cũ có thể fail. Đây là **backward/forward compatibility của application schema**, độc lập với Redis RDB file version.

### 24.5. Một đề xuất deployment phases

~~~text
Phase 0: Inventory / compatibility matrix
Phase 1: Target build, modules and backups verified
Phase 2: Java clients compatible with both versions
Phase 3: Redis staging restore + contract tests
Phase 4: Canary shard/node or blue-green subset
Phase 5: Full rollout; old features still enabled
Phase 6: Enable new commands/serializer via flags
Phase 7: Monitor; post-upgrade backup; close rollback window
~~~

Đây là trình tự mẫu, phải điều chỉnh theo khả năng HA/compatibility của phiên bản và yêu cầu dữ liệu.

## 25. Go/no-go gates cho cutover

Một kế hoạch nên có cổng quyết định rõ ràng để tránh “chắc ổn, cứ thử”.

| Gate | Điều kiện PASS | BLOCK nếu |
| --- | --- | --- |
| Inventory | Chốt exact server/client/module versions | Không biết module/runtime đang dùng |
| Backup | Restore test đủ dữ liệu và dependencies | Chỉ có file nhưng chưa thử |
| Commands | All critical paths PASS | Unknown command/unsupported option |
| Protocol | RESP2/3 parser/driver PASS | Null/map/push decoding sai |
| Module data | Load/query parity PASS | Decoder/index incompatible |
| TTL/Streams | Expiry/PEL invariants PASS | Mất pending work hoặc TTL sai |
| ACL/TLS | Least privilege và connectivity PASS | NOPERM/handshake blocking |
| Topology | Cluster/Sentinel failover tests PASS | Missing slots/redirect loop |
| Performance | Latency p99, CPU/RAM/Disk/NIC headroom | Thua SLO/RTO |
| Rollback | Thử rollback và đối soát writes mới | Không có cách giữ RPO chấp nhận được |
| Observability | Dashboard, alerts, runbook active | Không biết phát hiện lỗi sau cutover |

### 25.1. Gate quan trọng không được bỏ vì gần hết thời gian

Nếu restore RDB thất bại hoặc chưa có plan cho writes sau rollback, đó là **BLOCKED** với dữ liệu quan trọng. Không chuyển sang production chỉ vì phần command GET/SET đã PASS.

### 25.2. Tài liệu hóa acceptance thresholds

Ví dụ (cần đổi theo dịch vụ):

~~~text
Restore test: no missing critical keys beyond expected TTL expiry
Java command contract pass: 100% critical paths
Redis API error rate during canary: under agreed threshold
p99 GET/SET: within service SLO
Replication lag: within defined stale-read budget
Backup age: within RPO
Rollback drill duration: within RTO
~~~

Một ngưỡng p99 10 ms có thể hợp lý với service này nhưng không phải chuẩn chung của Redis.

## 26. Đo tương thích hiệu năng và resource limits

Một command tương thích cú pháp vẫn có thể **đổi latency, CPU hoặc memory footprint** sau khi engine, module index hoặc client đổi.

### 26.1. Những metric phải đo

~~~bash
redis-cli INFO stats
redis-cli INFO commandstats
redis-cli INFO latencystats
redis-cli INFO memory
redis-cli INFO cpu
redis-cli INFO persistence
redis-cli INFO replication
~~~

Đi kèm Java call histograms, pool wait, retries, output bytes, OS CPU RSS/cgroup, disk I/O và TCP RTT.

### 26.2. So cùng workload và sample window

So Redis A với B cần giữ tương đương dataset, key sizes, hit/miss, request mix, concurrency, load duration, warm-up, modules và persistence settings.

Nếu target bật Search index mới còn source không có, đừng kết luận mọi thay đổi CPU đều do core Redis server nâng version.

### 26.3. Key encoding và memory overhead

Một Redis release có thể thay internal encoding và memory overhead. Dù dữ liệu giống, used_memory hoặc RSS có thể thay đổi. Cần đủ headroom cho upgrade, index rebuild, replication full sync và background rewrite.

### 26.4. Cold cache sau cutover

Nếu migration cache chọn rebuild thay vì copy, p99 và SQL fallback có thể tăng tạm thời. Cần giới hạn refill concurrency, warm selected keys và kiểm soát database overload. Không đánh giá target bằng load test không đại diện cold-start window.

### 26.5. Module query performance

FT.SEARCH/TS.MRANGE/JSON.MGET có thể thay cách xử lý và memory profile. Đo query latency và result parity; throughput tăng mà results sai không đạt compatibility.

## 27. Rollback, downgrade và kiểm soát writes sau cutover

Rollback gồm **hai vấn đề riêng**:

1. Có thể khởi động hệ thống/binary cũ an toàn?
2. Có thể khôi phục dữ liệu đúng, không mất hoặc nhân đôi writes đã phát sinh trên hệ mới?

### 27.1. Vì sao chỉ giữ image cũ không đủ?

Redis cũ có thể không đọc RDB/AOF mới. Module cũ có thể không decode dữ liệu mới. Java cũ có thể không đọc serializer format mới. Rollback chỉ bằng đổi image tag là **rủi ro mất dữ liệu**.

### 27.2. Rollback về backup trước cutover

Đây là một lựa chọn khi RPO cho phép mất writes từ cutover tới lúc rollback, hoặc khi có event log/replay để bù.

Cần xác định **write freeze/quiesce boundary**, operation IDs, consumer group positions và cách đối soát sau phục hồi.

### 27.3. Dual-write không tự là transaction

Ghi A rồi B là hai thao tác độc lập có thể thành công một phần. Một lỗi mạng giữa hai writes có thể tạo divergence. Muốn dùng dual-write, cần idempotency, versioning, reconciliation, queue/outbox và runbook khi một chiều thất bại.

### 27.4. Feature flag cho schema/command mới

Hãy giữ các command/format mà bản cũ không hiểu **chưa được bật** trong cửa sổ rollback nếu architecture cho phép. Nhưng điều này cũng không bảo đảm rollback format RDB nếu Redis mới đã đổi encoding khi save. Cần test thực tế.

### 27.5. Điều kiện đóng rollback window

Chỉ tuyên bố kết thúc rollback window khi:

- Post-upgrade backup đã restore test được.
- Có data reconciliation đạt yêu cầu.
- Java clients và modules ổn định.
- SLO/monitoring đạt ngưỡng trong thời gian xác định.
- Disaster recovery plan cho target đã được cập nhật.
- Người chịu trách nhiệm chấp thuận rủi ro downgrade đã thay đổi.

## 28. Runbook nâng cấp Redis có kiểm chứng tương thích

Đây là **khung quy trình**, không phải lệnh production có thể sao chép nguyên xi. Cần điều chỉnh theo topology, nhà cung cấp, phiên bản, độ quan trọng của dữ liệu và quyền vận hành.

### 28.1. Preflight: chốt phạm vi và artifacts

~~~text
Source Redis + module versions:
Target Redis + module versions:
Old/new Java clients and serializers:
Standalone/Sentinel/Cluster topology:
Services and key groups affected:
Maintenance window and availability requirement:
Latency SLO, RPO and RTO:
Rollback owner, incident commander:
Target build and backup tool checksum:
~~~

Ghi thông tin không nhạy cảm, tuyệt đối không đưa passwords/tokens vào report.

### 28.2. Kiểm tra command/module/config

Trên nguồn và Redis đích **test**:

~~~bash
redis-cli INFO server
redis-cli INFO persistence
redis-cli INFO replication
redis-cli MODULE LIST
redis-cli COMMAND INFO GET
redis-cli COMMAND INFO XREADGROUP
redis-cli COMMAND INFO FCALL
~~~

Khi lệnh introspection không hỗ trợ do version/ACL, ghi **NOT TESTED** và dùng cách xác minh được vendor hỗ trợ. Không sửa production ACL chỉ để chạy thử.

### 28.3. Backup pre-upgrade bất biến

Tạo snapshot theo phương pháp được hỗ trợ. Với RDB cần file hoàn chỉnh; AOF multi-part cần manifest và các file nó tham chiếu. Với Cluster cần đủ shards và đánh giá tính nhất quán xuyên shard.

Sao lưu thêm module binaries/config và Java serializer contracts; có checksum, quyền truy cập và bản sao ngoài failure domain.

### 28.4. Restore drill

Khởi động server đích trên dữ liệu **copy trong môi trường cô lập**. Quan sát startup logs, INFO persistence, key counts, sample values/TYPE/PTTL, Stream PEL, module queries và Java contract tests.

### 28.5. Staging regression/failover

Chạy:

- Core commands/options, RESP2/RESP3.
- ACL/TLS và module commands.
- Redis Cluster same-slot, MOVED/ASK.
- Sentinel/Cluster failover trên staging theo quy trình cho phép.
- RDB/AOF restart/recovery.
- Performance/cold cache/module index rebuild.
- Rollback drill và reconciliation writes sau cutover.

### 28.6. Go/no-go

Không cutover nếu critical tests fail hoặc không biết phục hồi dữ liệu. Một PASS phải có exact version, expected vs actual results và evidence.

### 28.7. Cutover có kiểm soát

- Xác định mốc dữ liệu và writes đang in-flight.
- Nâng theo chiến lược đã test, không trộn reshard và module migration tùy hứng.
- Chạy smoke Java trên đường đi thực.
- Giữ features mới tắt nếu fleet mixed-version.
- Theo dõi lỗi lệnh, ACL, serializer, network, replication, p99 và restore readiness.

### 28.8. Rollback theo điều kiện đã phê duyệt

Nếu lỗi critical, dừng rollout và áp dụng rollback đã được drill. **Không đơn giản chạy binary Redis cũ với data dir mới** nếu format không được xác minh. Phải tính writes sau cutover, RPO và replay/dedup.

### 28.9. Post-upgrade

Sau khi hệ mới ổn định:

- Ghi snapshot mới và test restore.
- Đối soát dữ liệu còn sai lệch.
- Chốt Java/Redis/module versions đang chạy.
- Cập nhật exporter, alerts, runbook và on-call docs.
- Đóng rollback window khi người chịu trách nhiệm chấp thuận.

## 29. Bảng lỗi sau nâng cấp và cách phân loại

| Lỗi/dấu hiệu | Nhóm nguyên nhân | Hướng xác minh |
| --- | --- | --- |
| **ERR unknown command** | Command/module/option thiếu hoặc disabled | COMMAND INFO, MODULE LIST, version |
| **NOPERM** | ACL thiếu quyền | Effective ACL, client identity |
| **NOAUTH/WRONGPASS** | Auth/secret/config sai | TLS/ACL/credentials |
| **MOVED/ASK** | Cluster routing/topology | Slot ownership, driver |
| **CROSSSLOT** | Keys trong một command khác slot | CLUSTER KEYSLOT, hash tags |
| **TRYAGAIN** | Slot đang migration | Migration state, bounded retry |
| **NOSCRIPT** | Lua script cache thiếu | Script load/EVAL fallback |
| **Function not found** | Function library thiếu | FUNCTION LIST, deploy |
| **WRONGTYPE** | Schema hoặc value serializer sai | TYPE, migration mapping |
| **RDB unsupported version** | RDB mới không được runtime đọc | Target version, redis-check-rdb copy |
| **AOF manifest/load error** | Thiếu/inconsistent base/incremental | Manifest, snapshot, redis-check-aof |
| **Module type load failure** | Thiếu/không tương thích decoder | Module version, logs |
| **JSON/FT/TS unknown** | Module command capability thiếu | Distribution/provider support |
| **Java deserialization exception** | Client codec/schema/RESP mismatch | Old/new client contract |
| **TTL thay đổi** | SET bỏ expire, backup TTL policy sai | TTL/PTTL và write paths |
| **Data mismatch** | Expired data, snapshot inconsistency | Restore timeline/parity |
| **p99 tăng** | Driver, network, indexes, fork, data encoding | Java/Redis/OS metrics |
| **Mất writes sau rollback** | Snapshot cũ hơn cutover | Replay/reconciliation/RPO |

### 29.1. Không “fix” bằng cách xóa key production

Nếu module data load fail, đừng xóa những keys đó để vượt lỗi. AOF corrupt cần giữ bản gốc, không chạy --fix trên bản duy nhất. Java decode lỗi không đồng nghĩa được phép FLUSHDB/FLUSHALL: chỉ tái tạo khi biết tất cả dữ liệu là cache có thể rebuild và đã có quy trình.

### 29.2. Retry vô hạn không chữa compatibility

Unknown command, NOPERM, CROSSSLOT thường cần sửa capability/ACL/key design. Retry storm chỉ tăng tải, có thể dẫn tới nhiều side effects nếu lỗi thực sự là timeout reply.

### 29.3. Log tối thiểu nhưng không lộ dữ liệu

Ghi command name, node, version, module versions, error class, trace ID và timestamp. Không lưu payload bí mật, session tokens hoặc key names chứa thông tin cá nhân trên dashboard công khai.

### 29.4. Module query lỗi chưa chắc là RDB corruption

Khả năng module keys restore rồi nhưng index đang rebuild hoặc query analyzer thay đổi. Phân biệt **data restore**, **index readiness** và **query contract** trước khi chọn biện pháp.

## 30. Case study A: Java + Streams + RedisJSON + Search

Một service Java sử dụng:

~~~text
cache:profile:{userId}     -> String, TTL 10 phút
stream:orders              -> Stream + consumer group
profile:json:{userId}      -> RedisJSON-native values
search:profile             -> Search index
~~~

Đội triển khai muốn nâng Redis server, modules và Java client trong cùng một maintenance window.

### 30.1. Rủi ro cần tách riêng

- Serializer Java mới có thể không đọc String cache value cũ.
- Stream entries tồn tại nhưng consumer PEL/last-delivered ID có thể cần đối soát.
- RedisJSON module binary/data format của target có thể không phù hợp.
- Search index có thể cần rebuild hoặc thay query analyzer/scoring.
- RESP3 có thể thay raw reply representations.
- Java client mới gửi command chưa sẵn trên mọi Redis node.
- Backup AOF copy thiếu manifest hoặc incremental.
- Rollback image cũ không đọc được data format target.

### 30.2. Ma trận kiểm thử

| Nhóm | Fixture | Acceptance |
| --- | --- | --- |
| Cache | Unicode String, TTL và missing key | Byte/TTL parity |
| Stream | Pending+acked messages | PEL, IDs, group offsets |
| JSON | Nested object/null/numeric/path | Query parity |
| Search | Full text/tag/numeric/vector queries | Result parity và index ready |
| Java | Old data → new codec | Decode PASS |
| App rollback | New data → old codec nếu cần | Decode PASS hoặc migration |
| RDB | Restore isolated target | Không lỗi + invariants |
| AOF | Manifest/base/incremental snapshot | Load + parity |
| Cluster failover | Replica test promotion | Routing/correctness |
| Performance | Workload đại diện | p99/CPU/RAM budget đạt |

### 30.3. Quyết định kiến trúc

Cache có thể rebuild, Stream chứa công việc chưa ack thì không thể xem như cache. Nếu rollback bằng snapshot cũ, những messages mới có thể mất hoặc được xử lý lặp; cần event source, idempotency và reconciliation.

### 30.4. Không được lấy PING làm tiêu chí duy nhất

PING success không kiểm tra module decode, Search indexing, Redis Functions, consumer groups hoặc Java serializer. Go/no-go phải dựa trên end-to-end workflows.

## 31. Case study B: Redis self-hosted sang managed service

Nguồn là Redis tự quản có modules cài riêng; đích là managed Redis với capabilities và quyền hạn do provider quyết định.

### 31.1. Những assumption dễ sai

- Có thể dùng MODULE LOAD tùy ý trên đích.
- Provider hỗ trợ đúng JSON.GET/FT.SEARCH/TS.MRANGE.
- Có quyền đọc appendonlydir trực tiếp.
- Có thể lấy AOF/RDB qua shell.
- CONFIG SET/BGREWRITEAOF được phép.
- Có quyền truy cập Redis Cluster node endpoints giống nguồn.
- Có thể ghim minor patch version hoặc module binary tùy ý.

### 31.2. Quy trình kiểm tra

1. Lấy provider-supported versions và feature/command matrix.
2. Dựng một service instance test ở chính provider đích.
3. Test module commands với fixture và effective ACL.
4. Xác định import/export/snapshot mechanism có hỗ trợ.
5. Test Java DNS/TLS/auth/topology routing.
6. So key/value/TTL parity và module query result.
7. Đo cross-AZ/region RTT, bandwidth và module index rebuild.
8. Drill rollback không phụ thuộc quyền chạm filesystem provider.
9. Ghi provider-specific limitations trong compatibility matrix.

### 31.3. Chọn phương án di chuyển dữ liệu

Nếu provider không hỗ trợ RDB/AOF import tương thích, có thể cần **application-level data migration** với source of truth, versioning và cutover writes có kiểm soát. Với data module, tái tạo index hoặc chuyển thành format trung gian chỉ theo phương án được kiểm chứng.

### 31.4. Managed không tự đồng nghĩa tương thích

Cùng tên Redis nhưng khác distribution, module packaging và provider API vẫn có thể khác mạnh. **Test trên đúng môi trường đích** thay vì chỉ nâng image Redis local rồi kết luận PASS.

## 32. Bài thực hành trên Redis lab/staging

Chỉ thực hiện trên Redis **local hoặc staging dành riêng cho lab**, sử dụng dữ liệu giả. Không đổi cấu hình, module, topology hoặc xóa file trên Redis production để làm bài.

### Bài 1 — Inventory đúng version

~~~bash
redis-cli INFO server
redis-cli INFO persistence
redis-cli INFO replication
redis-cli MODULE LIST
~~~

Ghi version, role, persistence mode, module versions và các field unavailable. Nếu MODULE LIST bị hạn chế, đánh dấu **NOT TESTED**, không suy ra không có module.

### Bài 2 — Command availability và option semantics

~~~bash
redis-cli COMMAND INFO GET
redis-cli COMMAND INFO SET
redis-cli COMMAND INFO FCALL
redis-cli COMMAND INFO XAUTOCLAIM
~~~

Trên các Redis lab phiên bản khác nhau, so command availability và test **đúng option** mà ứng dụng dùng. Vì sao COMMAND INFO SET tồn tại không đảm bảo mọi SET options được hỗ trợ?

### Bài 3 — Unknown command khác NOPERM

Trong Redis test có hai ACL roles, cho một role không được gọi command đang tồn tại, thử thêm một command không hỗ trợ. Phân biệt kết quả NOPERM với unknown command và nêu remediation.

### Bài 4 — RESP2, RESP3 và kiểu phản hồi

Dùng connections độc lập hỗ trợ **HELLO 2** và **HELLO 3** trên Redis test. Thử GET missing, HGETALL và một command trả collections. So raw protocol/reply với API Java đã normalize.

### Bài 5 — TTL, SET và KEEPTTL

~~~bash
redis-cli SET lab:upgrade:key alpha EX 120
redis-cli TTL lab:upgrade:key
redis-cli SET lab:upgrade:key beta
redis-cli TTL lab:upgrade:key
~~~

Sau đó trên Redis lab hỗ trợ KEEPTTL, thử SET ... KEEPTTL và đo PTTL. Giải thích vì sao sửa code Java có thể khiến session không hết hạn.

### Bài 6 — RDB restore thực tế

Tạo dữ liệu mẫu gồm String, Hash, Set, ZSet, Stream và TTL. Dùng backup RDB theo phương pháp của lab, sao bản copy, kiểm tra với redis-check-rdb rồi restore vào Redis **riêng biệt**, data directory sạch. Đối chiếu TYPE, value, TTL và logs.

### Bài 7 — Multi-part AOF

Trong Redis lab 7+ nếu có multi-part AOF, xác định manifest/base/incremental; ghi sơ đồ phụ thuộc. Giải thích vì sao copy một file incremental riêng lẻ không phải backup. Chỉ thực hiện restore từ **snapshot nhất quán** trong môi trường thứ hai.

### Bài 8 — DUMP/RESTORE binary-safe

Dùng Java binary-safe client để DUMP một key giả và RESTORE lên Redis test khác version (nếu có). Đọc TTL/deadline và báo version/serialization failure. Không copy payload nhị phân bằng clipboard text.

### Bài 9 — Modules và query parity

Nếu lab có RedisJSON, Search hoặc TimeSeries, tạo fixture và lưu baseline queries. Thử restore trên target lab tương thích rồi so JSON paths, index results, TimeSeries aggregation/retention. Nếu không có module, ghi **NOT APPLICABLE**, không báo PASS.

### Bài 10 — Streams/consumer group PEL

Tạo Stream/group trên Redis lab, đọc một message nhưng chưa XACK; backup rồi restore theo quy trình. So XINFO GROUPS, XPENDING, IDs, delivery counts; thử XACK để kiểm tra workflow recovery.

### Bài 11 — Java serializer migration

Ghi dữ liệu bằng codec cũ, đọc bằng codec mới. Dùng fixture Unicode, JSON null/numeric boundary, binary payload và schema version. Nếu rollback Java cần thiết, thử old codec đọc new writes.

### Bài 12 — Redis Cluster cùng slot

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 'lab:{42}:a'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'lab:{42}:b'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'lab:{99}:c'
~~~

Xác minh hai key đầu cùng slot, key tag khác **không được đảm bảo** khác slot vì CRC collision. Thử MGET same-slot và cross-slot sau khi xác nhận slots thực tế.

### Bài 13 — Java retry/redirect khi failover

Trên Cluster/Sentinel staging riêng, mô phỏng failover bằng quy trình được cấp quyền. Đo retries, timeouts, MOVED/ASK, connection lifecycle và data correctness, không chỉ thời gian reconnection.

### Bài 14 — Rollback rehearsal

Sau cutover giả lập, ghi thêm 10 operations. Thử restore từ backup pre-upgrade vào Redis cũ cô lập. Tính RPO thực tế và đề xuất event log/replay hoặc reconciliation để bảo vệ những writes phát sinh sau backup.

### Bài 15 — Go/no-go matrix

Tạo bảng gồm command, RESP, module, RDB/AOF, Streams, TTL, Java serialization, ACL, Cluster và rollback. Đặt PASS/CONDITIONAL/BLOCKED cùng evidence. Chọn một critical blocker để giải thích lý do dừng cutover.

### Bài 16 — Full upgrade rehearsal

Viết mini runbook có inventory, backup, restore, integration tests, canary, latency benchmark, failover drill, rollback và hậu kiểm. Nộp logs đã khử secrets, dữ liệu parity và ít nhất một giới hạn chưa được kiểm thử.

## 33. Câu hỏi tự đánh giá

1. Vì sao binary Redis khởi động thành công chưa chứng minh ứng dụng tương thích?
2. Tương thích command khác tương thích RDB format ở đâu?
3. Vì sao hướng upgrade và downgrade không đối xứng?
4. COMMAND INFO giúp kiểm tra gì?
5. COMMAND INFO SET tồn tại có đủ chứng minh mọi SET option hoạt động không?
6. MODULE LIST có chứng minh module RDB load thành công không?
7. ERR unknown command khác NOPERM thế nào?
8. RESP3 bổ sung những reply types đáng chú ý nào?
9. Tại sao Java driver dùng RESP2 parser không tự hiểu mọi RESP3 reply?
10. Tại sao Redis lưu raw bytes làm tương thích serializer trở thành vấn đề?
11. Thay key serializer có thể làm đổi Cluster hash slot ra sao?
12. Vì sao cùng primary không đảm bảo MGET keys khác slots?
13. Driver scatter–gather có transaction atomicity xuyên shards không?
14. RDB có thể chứa TTL và module data types không?
15. Vì sao không nên đổi header RDB thủ công để Redis cũ chấp nhận?
16. redis-check-rdb thành công đã chứng minh Java data parity chưa?
17. Multi-part AOF trong Redis 7+ gồm những thành phần nào?
18. BGREWRITEAOF có tự tạo định dạng backward-compatible không?
19. redis-check-aof --fix có nguy cơ mất dữ liệu như thế nào?
20. DUMP có bảo toàn TTL theo cách RESTORE dùng ngay không?
21. RESTORE với ttl=0 có nghĩa gì?
22. Vì sao không copy/paste DUMP binary payload trên terminal?
23. Module data types trong RDB cần điều kiện gì trên Redis đích?
24. Module binary ABI khác module data serialization ra sao?
25. RedisJSON-native value khác String chứa JSON ở đâu?
26. Vì sao Search index rebuild phải đưa vào RTO?
27. Với TimeSeries, cần test những retention/compaction rules nào?
28. Bloom filter false-positive rate liên quan compatibility thế nào?
29. Vì sao Stream PEL quan trọng khi khôi phục message processing?
30. Lua EVALSHA có thể gặp NOSCRIPT sau restart không?
31. Redis Functions/library có thể thiếu ở target không?
32. Vì sao TTL khiến key count sau restore có thể thấp hơn snapshot?
33. Làm sao phân biệt TTL expiry hợp lệ với corruption?
34. Java cũ rollback có thể không đọc được values Java mới ghi tại sao?
35. Khi rolling app, cần contract old-read/new-write gì?
36. Vì sao phải đo memory footprint và p99 sau upgrade?
37. Redis Cluster cần kiểm tra những khả năng khác standalone?
38. Sentinel failover test có chứng minh downgrade format an toàn không?
39. Pre-upgrade backup rollback có thể làm mất những writes nào?
40. Dual-write có bảo đảm atomicity/exactly-once không?
41. Khi nào bật feature mới làm rollback khó hơn?
42. Vì sao cần lưu exact module versions và container image digest?
43. Vì sao không sao chép active AOF files lần lượt trên production?
44. Go/no-go gates nào là critical với dữ liệu quan trọng?
45. Làm thế nào kiểm tra RedisBloom behavior sau migration?
46. Vì sao PING và TCP connection check chưa đủ?
47. Có nên retry CROSSSLOT/unknown command vô hạn không?
48. Managed Redis có thể khác self-hosted dù cùng major version vì sao?
49. Restore drill tốt cần lưu bằng chứng gì?
50. Khi nào cold-cache rebuild phù hợp hơn file-level restore?

## 34. Tổng kết: checklist tương thích trước khi đổi phiên bản

Để đánh giá an toàn một lần nâng cấp Redis, hãy trả lời đủ tám câu hỏi:

1. **Lệnh/options có được hỗ trợ?** Kiểm tra COMMAND INFO/DOCS, module commands và code paths thật.
2. **Client/protocol có đọc reply đúng?** Thử RESP2/RESP3, Java serializers, null/map/array và error handling.
3. **Data backup có restore được?** Thử RDB, multi-part AOF và DUMP/RESTORE trên exact target build.
4. **Module có tương thích toàn diện?** Binary load, command API, serialized data và index/query semantics.
5. **TTL/Streams và complex types đúng nghiệp vụ?** So PEL, ZSet scores, JSON paths, Search readiness, expire deadlines.
6. **Topology và bảo mật vẫn ổn?** Cluster slots, Sentinel failover, ACL, TLS và retry routing.
7. **Performance đạt SLO?** p99 latency, RAM, CPU, disk, network, indexing và cold-cache refill.
8. **Rollback có thể thực hiện thật?** Không giả định Redis cũ đọc được file mới; bảo vệ hoặc đối soát writes sau cutover.

**Điểm cần nhớ:** **Tương thích Redis là quan hệ giữa phiên bản server, command/option, Java client/protocol, dữ liệu lưu bền, module và topology.** Một GET thành công, PING trả PONG hoặc file backup tồn tại không chứng minh upgrade an toàn. Hãy dựa vào **compatibility matrix**, **restore trên môi trường cô lập**, **integration tests**, **go/no-go gates** và **rollback drill có tính đến những writes mới**.

Tài liệu tham khảo chính thức: [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/), [Redis protocol specification](https://redis.io/docs/latest/develop/reference/protocol-spec/), [COMMAND INFO](https://redis.io/docs/latest/commands/command-info/), [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/), [DUMP](https://redis.io/docs/latest/commands/dump/), [RESTORE](https://redis.io/docs/latest/commands/restore/) và [Redis Functions](https://redis.io/docs/latest/develop/programmability/functions-intro/).
