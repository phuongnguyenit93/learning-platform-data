# Lập kế hoạch phân mảnh để tránh lệch tải và khóa nóng trong Redis Cluster

Redis Cluster chia dữ liệu giữa nhiều primary để tăng khả năng mở rộng **dung lượng lưu trữ và tổng công suất xử lý**. Nhưng một cluster có ba primary, phân bổ gần bằng nhau số hash slot, vẫn có thể gặp cảnh một node dùng 95% CPU trong khi hai node còn lại khá rảnh. Lý do thường không nằm ở số slot mà ở **mẫu truy cập**: một key được đọc hàng trăm nghìn lần mỗi giây, một tenant có lưu lượng vượt trội, một Stream tập trung mọi event, hoặc một hash tag gom cả miền dữ liệu vào một slot.

**Lập kế hoạch phân mảnh (sharding)** không chỉ là “bật Redis Cluster rồi để nó tự chia key”. Người thiết kế cần hiểu **key được ánh xạ tới slot nào**, nghiệp vụ cần những key nào **được đặt cùng slot**, tải CPU/băng thông/dung lượng thực tế của từng nhóm key và cách dịch chuyển hay tái thiết kế dữ liệu khi hotspot xuất hiện.

Bài thuộc chương **Redis Cluster** trong mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Chúng ta sẽ xây dựng cách phân tích phân phối key, QPS, hot key/hot slot, thiết kế hash tag, xử lý counter/Streams/Sorted Set nóng, chọn topology/công suất, lập kế hoạch reshard/rebalance, viết Java client cluster-aware và thực hành trên Redis Cluster sáu node.

**Mục tiêu:** sau bài, bạn có thể giải thích tại sao **số slot cân bằng không đồng nghĩa tải cân bằng**, biết tìm nguyên nhân lệch tải trước khi thêm primary, thiết kế key tránh hotspot mà vẫn giữ ranh giới tính nguyên tử cần thiết, và đưa ra kế hoạch mở rộng có tiêu chí kiểm chứng.

## 1. Redis Cluster phân mảnh dựa trên 16.384 hash slot

Redis Cluster có **16.384 hash slot**, đánh số từ **0 đến 16.383**. Với key bình thường, slot được xác định bằng:

\[
\operatorname{slot}(key)=\operatorname{CRC16}(key)\bmod 16384
\]

Mỗi hash slot thuộc quyền quản lý của **một primary tại một thời điểm** trong cấu hình ổn định. Nhiều slot có thể cùng nằm trên một primary. Replica nhận dữ liệu từ primary tương ứng để phục vụ replication/failover, không phải một phân vùng dữ liệu ghi độc lập.

```text
                        16.384 hash slots
          ┌───────────────────────────────────────┐
          │ 0       5460 5461     10922     16383│
          └──────┬─────────┬─────────┬────────────┘
                 │         │         │
              Primary A  Primary B  Primary C
                 │         │         │
              Replica A  Replica B  Replica C

Các dải trên là một ví dụ chia đều slot, không phải thứ tự
vĩnh viễn hoặc sơ đồ được Redis buộc phải áp dụng.
```

Nếu chia đều theo số lượng:

| Primary | Slot minh họa | Số slot |
| --- | --- | ---: |
| A | 0–5460 | 5.461 |
| B | 5461–10922 | 5.462 |
| C | 10923–16383 | 5.461 |
| **Tổng** | **0–16383** | **16.384** |

Khi tăng số primary, Redis có thể **di chuyển quyền sở hữu slot** và các key bên trong slot tới node khác. Tuy nhiên, **một slot vẫn không thể được chia nhỏ đồng thời cho hai primary để xử lý ghi cùng một key**. Đây là giới hạn quan trọng khi gặp hot key.

### Hệ quả đối với lệnh đa key

Các lệnh như `MGET`/`MSET` trên nhiều key, `MULTI/EXEC` dùng nhiều key, hoặc một Lua script truy cập nhiều key thường cần các key liên quan nằm **cùng slot** trong Redis Cluster. Nếu không, Redis có thể báo `CROSSSLOT` hoặc client phải thay đổi cách tổ chức thao tác.

Không được coi việc lệnh đơn key chạy thành công ở nhiều primary là bảo đảm một transaction nguyên tử trải trên toàn cluster.

## 2. Hash tag: đặt nhiều key cùng slot một cách có chủ đích

Redis Cluster hỗ trợ **hash tag**: với cú pháp một cặp dấu ngoặc nhọn hợp lệ `{...}`, phần bên trong được dùng để xác định slot thay vì toàn bộ tên key. Ví dụ:

```text
edu:v1:course:{t42:c7}:seats
edu:v1:course:{t42:c7}:members
edu:v1:course:{t42:c7}:stats
```

Ba key có cùng hash tag `{t42:c7}` nên **cùng slot**. Ngược lại:

```text
edu:v1:course:{t42:c7}:seats
edu:v1:course:{t42:c8}:seats
edu:v1:course:{t43:c7}:seats
```

Chúng thuộc **các nhóm tag khác nhau**; có khả năng nằm ở các slot khác nhau, dù vẫn có thể trùng slot do hàm băm.

### Khi nào nên dùng hash tag?

Khi nghiệp vụ cần **thao tác nguyên tử trên một nhóm key có ranh giới rõ**, chẳng hạn:

- `seats` và `members` của cùng khóa học trong một thao tác kiểm tra rồi đặt chỗ.
- Trạng thái giỏ hàng và tổng tiền của cùng một đơn hàng, nếu dùng transaction/Lua phù hợp.
- Những key metadata và counter của một thực thể nhỏ cần được cập nhật cùng nhau.

### Khi nào hash tag tạo hotspot?

Nếu mọi key được đặt:

```text
edu:v1:{all}:course:1
edu:v1:{all}:course:2
edu:v1:{all}:course:3
edu:v1:{all}:user:1000000
```

thì **toàn bộ** sẽ rơi vào **một hash slot** bất kể có bao nhiêu primary. Tương tự, dùng `{tenant42}` cho mọi key của một tenant cực lớn có thể dồn hàng triệu key và phần lớn traffic vào một slot.

**Quy tắc:** hash tag nên bám theo **ranh giới cần atomicity** (ví dụ một course hoặc order), không theo một tập quá lớn chỉ để “mọi thứ của tenant ở gần nhau”.

## 3. Không nhầm cân bằng slot, key, RAM và tải thực tế

Một cụm Redis có thể cân bằng ở một chỉ số nhưng lệch nghiêm trọng ở chỉ số khác:

| Chỉ số | Đơn vị | Phản ánh gì? | Không phản ánh gì? |
| --- | --- | --- | --- |
| Số slot/primary | Slot | Phân chia không gian băm | Chi phí CPU/QPS thực tế |
| Số key/primary | Key | Lượng key đang có | Kích thước trung bình, tần suất truy cập |
| Dung lượng data | Byte | Bộ nhớ các object và overhead liên quan | QPS và thao tác CPU nặng |
| Ops/s | Lệnh mỗi giây | Lượng lệnh được xử lý | Cost mỗi lệnh, kích thước reply |
| Network in/out | Byte mỗi giây | Băng thông tiêu thụ | Data consistency hoặc độ trễ ứng dụng |
| CPU utilization | % / core-seconds | Sức ép CPU | Nguyên nhân hotspot cụ thể |
| p95/p99 latency | Mili giây | Độ trễ đuôi của workload | Phân bố chính xác của từng key |
| Replication lag | Byte/giây ACK | Tình trạng replica theo primary | Dữ liệu ghi đã fsync |

Ví dụ ba primary A/B/C mỗi node giữ khoảng 1/3 hash slot, nhưng:

| Node | Key | RAM data | Requests/s minh họa | CPU minh họa |
| --- | ---: | ---: | ---: | ---: |
| A | 1 triệu | 5 GiB | 95.000 | 95% |
| B | 1 triệu | 5 GiB | 12.000 | 25% |
| C | 1 triệu | 5 GiB | 11.000 | 23% |

Ở đây **RAM và số key gần bằng nhau** nhưng A quá tải vì traffic tập trung vào một số key/slot. Di chuyển các slot ngẫu nhiên từ A sang B có thể ít tác dụng nếu **slot chứa key nóng nhất không được xử lý**, hoặc có thể chỉ chuyển hotspot từ A sang B.

### Một câu hỏi bắt buộc trước khi scale

**Nút thắt nằm ở CPU, RAM, network, command nặng, connection, hay một key được truy cập quá nhiều?** Mỗi nguyên nhân có hướng xử lý khác nhau. Redis Cluster không tự tối ưu tất cả.

## 4. Thiết kế phân mảnh từ access pattern, không chỉ từ entity

Trước khi chọn key format, lập **bảng truy cập**:

| Nghiệp vụ | Lệnh chủ yếu | Phạm vi key | Số lần/s dự kiến | Cần atomicity đa key? |
| --- | --- | --- | --- | --- |
| Xem metadata khóa học | `GET` / `HGET` | Một course | Cao với course phổ biến | Thường không |
| Đặt chỗ khóa học | `GET` + `DECR`/Lua + `SADD` | Seats và members cùng course | Có thể bùng nổ | **Có**, nếu ở Redis |
| Đếm lượt xem | `INCR` | Một counter/course | Rất cao ở khóa học hot | Không cần nhiều key cùng slot |
| Ghi sự kiện học tập | `XADD` | Stream theo phân vùng | Cao và liên tục | Phụ thuộc thứ tự xử lý |
| Bảng xếp hạng | `ZADD` / `ZREVRANGE` | ZSET theo phạm vi leaderboard | Cao ở bảng toàn hệ thống | Cần xác định semantics global |
| Dashboard | `MGET` / pipeline `GET` | Nhiều course/tenant | Trung bình | Thường không cần snapshot mạnh |

Sau đó trả lời:

1. **Đơn vị tải** là course, tenant, user, lớp học hay một event partition?
2. Những lệnh nào phải chạy nguyên tử trên **cùng slot**?
3. Key nào có thể được đọc độc lập bằng cluster-aware client/pipeline?
4. Giá trị lớn nhất của một key hoặc một hash/list/stream có thể tăng đến đâu?
5. Có một vài tenant/course chiếm phần lớn traffic không?
6. Dự kiến tăng trưởng và giới hạn độ cũ/độ trễ của từng loại dữ liệu là gì?

Phân mảnh dựa trên **mẫu truy cập thực**, không chỉ thiết kế tên key đẹp và số lượng object cân bằng trên giấy.

## 5. Cách đặt tên key và xác định ranh giới hash tag

Một quy ước ví dụ cho hệ thống đào tạo:

```text
edu:v1:tenant:t42:course:{t42:c7}:seats
edu:v1:tenant:t42:course:{t42:c7}:members
edu:v1:tenant:t42:course:{t42:c7}:metadata

edu:v1:tenant:t42:course:{t42:c8}:seats
edu:v1:tenant:t43:course:{t43:c7}:seats
```

| Thành phần | Vai trò |
| --- | --- |
| `edu:v1` | Namespace + phiên bản schema/key |
| `tenant:t42` | Phân biệt tenant ở đường dẫn logic, tránh nhầm dữ liệu |
| `course:{t42:c7}` | Hash tag co-locate nhóm key cho một course thuộc tenant |
| `seats` / `members` / `metadata` | Loại dữ liệu |

**Không cần đưa mọi key của tenant t42 vào một tag `{t42}`.** Ví dụ trên cho phép các course của cùng tenant phân bố qua nhiều slot, nhưng vẫn có thể chạy một transaction nhỏ trong phạm vi một course.

### Lệnh kiểm tra vị trí thực tế

```redis
CLUSTER KEYSLOT edu:v1:tenant:t42:course:{t42:c7}:seats
CLUSTER KEYSLOT edu:v1:tenant:t42:course:{t42:c7}:members
CLUSTER KEYSLOT edu:v1:tenant:t42:course:{t42:c8}:seats
```

Hai lệnh đầu **phải trả cùng số slot** nếu cú pháp key giống mẫu. Lệnh thứ ba có thể ra slot khác; **không tự đoán số slot** mà chưa gọi Redis.

### Hash tag có những bẫy cú pháp

`{...}` được Redis nhận diện theo quy tắc đặc thù: một cặp ngoặc nhọn hợp lệ với **nội dung không rỗng**, ở vị trí được dùng khi chọn phần băm. Chuỗi `{}` rỗng không phải một tag có ý nghĩa để ép slot.

Tránh key builder tự nối những đoạn tùy ý chứa dấu `{`/`}`, vì dấu ngoặc có thể khiến Redis chọn **phần tag khác với dự kiến**. Kiểm tra `CLUSTER KEYSLOT` cho key do Java tạo ra, không chỉ xem bằng mắt.

## 6. Các anti-pattern làm lệch tải

### 6.1. Một hash tag cho cả tenant cực lớn

```text
edu:{tenant-huge}:user:1
edu:{tenant-huge}:user:2
edu:{tenant-huge}:event:1
edu:{tenant-huge}:event:9999999
```

Điểm tốt: nhiều key cùng slot. Điểm xấu: cả tenant không thể tự phân tán sang nhiều primary; một node có thể chứa quá nhiều RAM/QPS và trở thành single hot shard.

### 6.2. Một counter global cho mọi hoạt động

```text
edu:v1:global:view-count
```

Nếu tất cả request đều `INCR` một key, **bổ sung primary không phân chia được write load của key đó**. Có thể cần counter phân dải hoặc thay đổi yêu cầu cập nhật.

### 6.3. Một Stream cho mọi tenant

```text
edu:v1:events:all
```

Một Stream có thể tích lũy nhiều ghi/đọc trên một node. Consumer group chia việc **giữa consumer**, không tự chuyển một Redis key sang nhiều primary.

### 6.4. Một giant Hash/ZSET

```text
edu:v1:all-courses:hash
edu:v1:global-leaderboard
```

Hash hoặc ZSET rất lớn vừa tăng dung lượng object vừa khiến các thao tác quét toàn bộ hoặc trả lượng lớn dữ liệu trở thành điểm nóng. `HGETALL` và truy vấn `ZRANGE` phạm vi rộng có thể làm CPU/băng thông tăng ngay cả khi request rate không lớn.

### 6.5. TTL đồng loạt gây tải theo đợt

Nếu hàng trăm nghìn key hết TTL cùng lúc, cache misses có thể dồn về một số key upstream. Cân nhắc **jitter TTL, pre-warm có giới hạn và single-flight** khi ứng dụng có cache-aside.

## 7. Hot key đọc: đừng thêm shard trước khi giảm truy vấn

Một khóa học nổi bật có thể tạo 80% traffic đọc:

```text
GET edu:v1:tenant:t42:course:{t42:c7}:metadata
GET edu:v1:tenant:t42:course:{t42:c7}:metadata
GET edu:v1:tenant:t42:course:{t42:c7}:metadata
... hàng chục nghìn request ...
```

Các cách xử lý:

1. **L1 cache trong Java** (Caffeine/Map có maximum size, TTL và chính sách invalidation).
2. **Server-assisted client-side caching** bằng `CLIENT TRACKING` nếu SDK và topology hỗ trợ; có xử lý disconnect/reconnect.
3. **Cache CDN/HTTP** cho dữ liệu công khai ít thay đổi nếu workload phù hợp.
4. Đọc từ **replica** theo chính sách freshness đã thỏa thuận, nhớ replication bất đồng bộ có thể trả stale.
5. Gộp những request đồng thời cùng key qua **single-flight** để giảm cache stampede.
6. Chia payload quá lớn thành những key/phần dữ liệu độc lập nếu pattern đọc cho phép.

**Không sao chép cùng dữ liệu sang nhiều key rồi đọc ngẫu nhiên** nếu chưa có chiến lược cập nhật và invalidation: nhiều bản sao dễ trả khác nhau sau một lần ghi.

| Cách | Giảm tải gì? | Đánh đổi |
| --- | --- | --- |
| L1/HTTP cache | Số GET Redis | Stale và invalidation |
| Replica reads | Tải đọc của primary | Replication lag và routing |
| Smaller object | Bytes mỗi reply và cost giải mã | Thêm metadata/key và logic ghép |
| Thêm primary | Tải tổng khi nhiều key độc lập | **Không chia một key đơn thành nhiều node** |

## 8. Hot key ghi: phân dải counter khi semantics cho phép

Một counter toàn hệ thống:

```redis
INCR edu:v1:global:views
```

được xử lý trên **một primary duy nhất** vì nó là một key. Nếu nghiệp vụ **cho phép tổng hợp bất đồng bộ** hoặc đọc tổng không cần là một lệnh nguyên tử tức thời, có thể phân dải counter:

```text
edu:v1:global:views:bucket:00
edu:v1:global:views:bucket:01
edu:v1:global:views:bucket:02
...
edu:v1:global:views:bucket:15
```

Mỗi request chọn bucket một cách cân bằng (ví dụ hash của request ID/actor ID kết hợp phân phối), rồi `INCR` bucket đó. Các bucket là **key riêng** có thể rơi vào nhiều slot; ứng dụng đọc và **tổng hợp SUM** khi cần.

### Điều cần chứng minh trước khi áp dụng

- Tổng là bao nhiêu tại **một thời điểm cụ thể**? Đọc nhiều bucket không có snapshot nguyên tử xuyên slot.
- Mỗi event có thể bị retry và tăng hai lần không? Cần **idempotency** nếu không được chấp nhận đếm trùng.
- Bucket bị mất hoặc reset TTL có gây sai tổng không?
- Một bucket vẫn còn quá nóng? Tăng số bucket hoặc cân nhắc ngữ nghĩa khác.
- Key naming có vô tình dùng **chung hash tag** cho tất cả bucket không? Nếu có, phân dải logic **không phân tán tải vật lý**.

**Không áp dụng phân dải cho semaphore/tồn kho/rate-limit nghiêm ngặt chỉ dựa vào “sau đó cộng lại”.** Khi quyết định “chỉ được phép N lần/giây” hoặc “chỉ còn 1 ghế”, các bucket độc lập có thể cùng chấp nhận request vượt giới hạn nếu không có cơ chế điều phối phù hợp.

## 9. Một khóa nóng khác với một slot nóng

**Hot key** là key có tần suất hoặc chi phí truy cập lớn bất thường. **Hot slot** là slot có tổng tải lớn (có thể do **nhiều key**), và **hot primary** là node chứa những slot có tải cộng lại cao.

```text
Hot key:
  một key "global:views" -> slot 4000 -> primary A nóng

Hot slot:
  10.000 key dùng chung {tenant-huge} -> cùng slot 4000
  không key nào quá nóng riêng lẻ, nhưng tổng tải vẫn lớn

Hot primary:
  primary A có nhiều slot phổ biến hoặc object lớn
  mỗi slot vừa phải nhưng tổng CPU/RAM/network vượt ngưỡng
```

Hướng khắc phục khác nhau:

| Chẩn đoán | Điều thường có tác dụng | Điều dễ thất bại |
| --- | --- | --- |
| Một hot key đọc | L1, replicas, điều chỉnh payload | Reshard nguyên slot sang primary khác mà không giảm QPS |
| Một hot key ghi | Split/stripe theo semantics, redesign | Thêm primary nhưng vẫn ghi một key |
| Một hot slot nhiều key cùng tag | Thu hẹp/đổi phạm vi hash tag, migrate dần | Rebalance nhưng giữ toàn bộ tenant trong một slot |
| Một primary có nhiều slot nóng độc lập | Rebalance các slot sang node khác | Chỉ tăng RAM nếu CPU là nút thắt |
| Một primary đầy RAM với key nguội | Tách keys/slots, capacity planning | L1 cache ở Java không giải phóng dữ liệu Redis |

**Định vị nguyên nhân trước khi thay topology.** Việc di chuyển một hot slot sang node khác có thể giúp nếu node đích còn dư công suất, nhưng **không loại bỏ giới hạn xử lý của slot đó**.

## 10. Streams, Sorted Set và dữ liệu có tính tổng hợp

### Streams: chia theo partition có ý nghĩa

Một Stream `events:all` tập trung tất cả `XADD` và consumer-group metadata vào một slot. Có thể phân chia:

```text
edu:v1:events:partition:00
edu:v1:events:partition:01
...
edu:v1:events:partition:31
```

Chọn partition bằng hash ổn định của **entity cần giữ thứ tự** (ví dụ `courseId` hoặc `userId`), không chọn ngẫu nhiên nếu yêu cầu các event cùng một entity được xử lý theo thứ tự.

Đánh đổi:

- **Thứ tự** có thể được bảo toàn trong một Stream/partition, nhưng không có total order tự nhiên giữa tất cả Stream.
- Consumer group và PEL là **trên từng Stream/group**, không tự hợp nhất giữa các partition.
- Retry, idempotency, trimming, dead-letter queue và đo backlog phải quản lý theo partition.
- Các partition không nhất thiết chia đều: một entity cực nóng có thể vẫn tạo một partition nóng. Khi đó phải xem yêu cầu ordering trước khi chia nhỏ hơn.

### Sorted Set: leaderboard toàn cục

Một ZSET global cho `ZADD` + `ZREVRANGE` tập trung write/read. Có thể tổ chức leaderboard theo season, tenant, game mode hoặc cohort, miễn là yêu cầu UI cho phép:

```text
edu:v1:leaderboard:{t42:season26}:scores
edu:v1:leaderboard:{t43:season26}:scores
```

Nếu sản phẩm **bắt buộc xếp hạng toàn hệ thống ngay tức thời**, chia ZSET sẽ làm việc tính rank/top-k toàn cục khó hơn. Có thể cần tập hợp nhiều shard, cập nhật một materialized view hoặc chọn hệ thống phân tích/xếp hạng chuyên dụng; không hứa rằng `ZUNION` xuyên nhiều slot sẽ hoạt động nguyên tử trong Cluster.

### Hash và Set

Thay vì một giant Hash, có thể dùng Hash theo thực thể/nhóm nhỏ. Với Set membership, cần cân nhắc `SINTER`/`SUNION` đa key: nếu các Set ở khác slot, không thể gọi trực tiếp như trên Redis standalone. Thiết kế query phải đi cùng thiết kế sharding.

## 11. Atomicity đặt giới hạn cho cách phân mảnh

Ví dụ nghiệp vụ “đặt một chỗ học nếu còn chỗ, và ghi ID thành viên” cần hai key:

```text
edu:v1:course:{t42:c7}:seats
edu:v1:course:{t42:c7}:members
```

Nếu cả hai ở cùng slot, một Lua script có thể kiểm tra counter và cập nhật Set trong một lần thực thi server-side, theo yêu cầu version/client. Nếu hai key ở slot khác nhau, Redis Cluster không cho script đơn xử lý nguyên tử các key xuyên hai primary.

Một mô hình Lua minh họa (**kiểm tra hợp lệ trước side effect**):

```lua
-- KEYS[1]: seats, KEYS[2]: members (cùng hash slot)
-- ARGV[1]: userId
local raw = redis.call('GET', KEYS[1])
local seats = tonumber(raw or '0')
if not seats or seats <= 0 or seats ~= math.floor(seats) then
    return 0
end
if redis.call('TYPE', KEYS[2]).ok ~= 'none' and
   redis.call('TYPE', KEYS[2]).ok ~= 'set' then
    return redis.error_reply('ERR expected Set')
end
if redis.call('SISMEMBER', KEYS[2], ARGV[1]) == 1 then
    return 2  -- Đã có thành viên, không giảm thêm
end
redis.call('DECR', KEYS[1])
redis.call('SADD', KEYS[2], ARGV[1])
return 1  -- Đặt chỗ thành công
```

Đây là **ví dụ định hướng**, chưa xử lý đầy đủ String không nguyên, ACL, Redis OOM sau lệnh ghi, consistency với database hay hậu quả lỗi runtime. Redis script **không tự rollback** nếu một lệnh ghi sau đó thất bại. Mục đích là cho thấy **hash tag cùng slot giúp thao tác liên quan có thể chạy tại một node**, không phải bảo đảm giao dịch nghiệp vụ ngoài Redis.

### Kỹ thuật tránh hotspot khi cần atomicity

- Đặt **nhóm key thực sự cần commit cùng nhau** vào một hash tag nhỏ.
- Phân chia nghiệp vụ theo entity/cohort để có nhiều nhóm độc lập.
- Nếu một nhóm đơn đã vượt khả năng một node, cần **đổi contract**, thiết kế coordinator/queue, hoặc tách miền nghiệp vụ; không có switch Cluster tự chia một transaction đa key sang nhiều primary mà vẫn giữ tính nguyên tử của Redis.

## 12. Capacity planning: bao nhiêu primary, replica và dung lượng dự phòng?

Một kế hoạch nên tính **memory, CPU, network và failure headroom** thay vì chỉ tổng số key.

### Memory

Dung lượng thực tế gồm:

```text
Key payload + object metadata/encoding + allocator fragmentation
+ connection buffers + replication buffers/backlog
+ AOF/RDB fork copy-on-write và workload nền
+ dự phòng khi node khác hỏng, di chuyển slot
```

Đừng lấy “1 triệu key x 1 KiB = 1 GiB” làm kích thước RAM đúng của Redis. Mỗi key có overhead, kiểu dữ liệu ảnh hưởng encoding và memory fragmentation. Đo bằng `INFO memory`, `MEMORY USAGE` trên mẫu có kiểm soát, metric OS/cgroup và dataset thực.

### CPU và thao tác

```text
Tổng ops/s = tổng tải workload
      KHÔNG đồng nghĩa mỗi lệnh có cost như nhau.
```

`GET` một String nhỏ, `HGETALL` một Hash lớn, `ZRANGE` trả hàng trăm nghìn member và Lua vòng lặp có chi phí khác nhau. Cần benchmark **đúng mix lệnh/payload**, tính cả replication, TLS, client concurrency và rebalancing.

### Replica và dự phòng failover

Ví dụ 3 primary + 3 replica là topology lab thường dùng, nhưng production cần xác định số replica trên mỗi primary, anti-affinity theo host/zone và **khả năng chịu thêm tải khi primary failover**. Một replica được nâng thành primary sẽ phải tiếp quản workload của primary cũ; nếu replica đang quá tải vì đọc, failover có thể không ổn định.

| Thành phần | Cần dự phòng |
| --- | --- |
| RAM node | Dataset, fragmentation, buffers, fork COW, migration |
| CPU node | Peak traffic, command nặng, failover/promote |
| Network | Payload, replication stream, reshard |
| Disk/AOF | Durability, fsync và rewrite nếu bật |
| Client pool | MOVED/ASK, reconnect và thay đổi topology |
| Slot distribution | Tránh chuyển nhiều slot nóng vào một node có ít headroom |

### Ước lượng minh họa

Nếu ba primary có peak **120.000 ops/s** và tải phân bố đều, mỗi node có khoảng 40.000 ops/s. Nếu một course hot chiếm 70.000 ops/s trên **một key**, dù thêm hai primary, phần lớn 70.000 ops/s đó vẫn đi tới **một node**. Khả năng node xử lý được bao nhiêu ops/s phải đo bằng workload thực, không suy từ ví dụ.

## 13. Cân bằng tải ban đầu và khi thêm primary

Lúc khởi tạo cluster, một số công cụ có thể phân slot gần đều giữa các primary. Nhưng **sự phân bố key và traffic không cố định** theo thời gian:

- Tenants mới xuất hiện với QPS rất khác nhau.
- Một khóa học trở nên cực phổ biến.
- Data retention hoặc TTL làm kích thước slot thay đổi.
- Một Stream tích lũy nhiều entry và pending.
- Các key dùng tag không phân bố độc lập.

Khi thêm primary, cần hai loại hành động khác nhau:

1. **Reshard/rebalance slot:** chuyển quyền sở hữu và key của những slot có thể tách ra khỏi node nóng.
2. **Thay đổi data model/key scheme:** khi **một key hoặc một slot** quá nóng, không thể giải quyết tận gốc chỉ bằng cách chuyển nguyên slot.

### Các mức can thiệp, từ ít tới nhiều

| Mức | Ví dụ | Chi phí/rủi ro |
| --- | --- | --- |
| 1. Giảm đọc | L1 cache, TTL, single-flight | Cache stale, invalidation |
| 2. Tối ưu lệnh | Tránh `HGETALL` khổng lồ, giới hạn range | Cần sửa query |
| 3. Tối ưu key cục bộ | Tách payload, chia counter nếu được | Thay đổi semantics |
| 4. Rebalance slot | Chuyển slot độc lập sang primary rảnh | Migration I/O, redirect, latency |
| 5. Đổi hash tag/partition | Tách tenant/course/Stream | Dual-read/write, migration, routing |
| 6. Tăng số primary / kiến trúc | Bổ sung node, thậm chí split domain | Chi phí vận hành và dữ liệu |

Không nên chọn mức 6 khi vấn đề đơn giản là **một hot read key có thể cache ở Java**.

## 14. Reshard và rebalance: không phải thao tác “miễn phí”

Redis Cluster có thể di chuyển slot trong lúc hệ thống chạy. Quá trình này liên quan việc **migrate key**, cập nhật slot owner và xử lý chuyển tiếp cho client qua `MOVED`/`ASK`.

Các lệnh quan sát an toàn hơn:

```redis
CLUSTER INFO
CLUSTER SHARDS
CLUSTER NODES
CLUSTER KEYSLOT edu:v1:course:{t42:c7}:seats
```

Một số Redis version cũ có thể dùng `CLUSTER SLOTS` thay vì `CLUSTER SHARDS`. Với Redis 7+, `CLUSTER SHARDS` cung cấp cấu trúc topology hiện đại hơn để client khám phá shard/node.

### Trước khi di chuyển slot

1. Xác định node/slot nào thực sự gây CPU, network hay RAM pressure.
2. Tính tải **của slot dự định di chuyển**, không chỉ số key.
3. Xác nhận primary đích còn **headroom RAM, CPU, replication và băng thông**.
4. Kiểm tra các key lớn, Stream/ZSET, TTL và độ trễ migration.
5. Dự phòng `MOVED`/`ASK` và việc client cần refresh slot mapping.
6. Lập điều kiện dừng, backup/rollback và kế hoạch observability.
7. Tiến hành theo từng lô nhỏ trên lab/staging trước production.

### MOVED khác ASK

- **`MOVED`:** gợi ý slot hiện được quản lý ở node khác; client cần cập nhật routing.
- **`ASK`:** chuyển tiếp tạm thời trong giai đoạn migration; client phải tuân thủ semantics `ASKING` khi gửi đến đích trong trường hợp được yêu cầu, thay vì vội xem đó là owner ổn định.

Một client Java cluster-aware như JedisCluster/Lettuce Cluster thường cung cấp logic xử lý redirect, nhưng **không mặc nhiên bảo đảm mọi phiên bản client tự retry an toàn cho command có side effect sau timeout**. Phải kiểm thử riêng lỗi network và migration.

**Không chạy `redis-cli --cluster rebalance` trên production chỉ để thử công cụ**. Đây là thao tác thay đổi topology và dữ liệu, cần phê duyệt và kế hoạch kiểm thử; lệnh khám phá `--cluster check` cũng cần kiểm tra đúng địa chỉ cluster trước khi dùng.

## 15. Monitoring: phát hiện skew và xác định thủ phạm

Một dashboard tốt theo dõi **mỗi primary và từng slot/nhóm key quan trọng**, không chỉ số liệu cluster tổng:

| Metric/quan sát | Nguồn gợi ý | Diễn giải |
| --- | --- | --- |
| Slot ownership | `CLUSTER SHARDS`/`NODES` | Ai đang giữ slot nào? |
| Key count | `DBSIZE` trên từng node; sampling | Độ lệch số key |
| RAM | `INFO memory`, OS/cgroup | Dung lượng + fragmentation |
| Command throughput | `INFO stats`, per-command stats | Node nào nhận nhiều lệnh? |
| Command cost | `INFO commandstats` | Lệnh nào tiêu thụ nhiều CPU/time |
| Slow commands | `SLOWLOG GET` | Lệnh tốn thời gian xử lý ở Redis |
| Latency anomalies | `LATENCY LATEST` và p95/p99 ứng dụng | Spike liên quan CPU/network/fork? |
| Network input/output | `INFO stats` + OS NIC | Response payload hoặc replication |
| Replication backlog/lag | `INFO replication` | Replica có theo kịp node nóng? |
| Evictions/keyspace | `INFO stats`, `INFO keyspace` | RAM pressure và TTL |
| Hot key candidates | Sampling key access ở ứng dụng, metric per-entity | Xác định key có QPS cao |

Một vài lệnh **chỉ đọc** để điều tra trong môi trường được phép:

```redis
CLUSTER INFO
CLUSTER SHARDS
INFO memory
INFO stats
INFO commandstats
INFO replication
SLOWLOG GET 10
LATENCY LATEST
```

### Không chỉ nhìn SLOWLOG

`SLOWLOG` chủ yếu bắt **lệnh tốn thời gian thực thi** trên Redis; một `GET` rất nhanh nhưng bị gọi 100.000 lần/s có thể không nổi bật trong SLOWLOG. Ngược lại, một `HGETALL` trả quá nhiều dữ liệu có thể gây network/heap pressure mà cách quan sát chỉ qua CPU không đủ.

### Công cụ phát hiện hot key

Một số phiên bản `redis-cli` có `--hotkeys`, nhưng thường yêu cầu Redis dùng **LFU maxmemory policy** để lấy thống kê tần suất. Không bật `allkeys-lfu` trên production chỉ để thử một lệnh; thay eviction policy có thể làm thay đổi tính đúng/khả năng giữ key.

`redis-cli --bigkeys` giúp khảo sát key có kích thước lớn, **không tương đương hot key**. `MONITOR` có thể gây overhead lớn và rò dữ liệu command; tránh chạy lâu trên production. Nếu cần thu thập heatmap, ưu tiên metric ở Java, tracing có sampling, thống kê API/tenant và công cụ giám sát đã được phê duyệt.

## 16. Chỉ số mất cân bằng: tự đặt thước đo có ý nghĩa

Với chỉ số dương như ops/s, memory hay CPU, có thể theo dõi **tỷ lệ max/average**:

\[
\text{skew ratio}(m)
= \frac{\max_i(m_i)}{\operatorname{avg}_i(m_i)}
\]

Ví dụ ba primary nhận lần lượt **90.000, 15.000, 15.000 ops/s**:

\[
\text{trung bình}=40.000,\qquad
\text{skew ratio}=\frac{90.000}{40.000}=2{,}25
\]

Tỷ lệ 2,25 cho thấy traffic không đều, **không tự nói node 90.000 ops/s đã hết công suất**. Cần kết hợp khả năng xử lý thực và p99. Ngược lại, nếu cả ba node đều 95% CPU, skew ratio gần 1 nhưng cluster vẫn sắp quá tải.

### Xem thêm độ tập trung của key và workload

| Tín hiệu | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Top-1 key share | Một key chiếm 40% Redis reads | Hot read key |
| Top-10 slot share | 10 slot chiếm 65% CPU ước tính | Slot skew |
| Largest tenant share | Một tenant tạo 70% writes | Thiết kế tenant boundary cần xem lại |
| Memory max/avg | Node A 18 GiB, B/C 8 GiB | Dữ liệu/overhead lệch |
| CPU max/avg | 90%, 30%, 20% | Workload lệch hoặc command cost |

Redis không tự cung cấp “CPU theo từng slot” như một trường chuẩn phổ quát. Nếu muốn tính heatmap theo slot, thường phải **thu thập QPS/byte/latency theo key hoặc tag ở client, tính slot rồi tổng hợp**, chú ý sampling và không log giá trị nhạy cảm.

## 17. Thiết kế Java client cluster-aware

Trong Java, **không chọn node bằng cách tự tính modulo số primary** rồi gửi `GET` đến host đã chọn. Redis Cluster có **slot mapping động**, có `MOVED`/`ASK` và topology thay đổi khi failover/reshard.

Một ví dụ Jedis Cluster đơn giản (kiểm tra constructor tương ứng với phiên bản thư viện đang dùng):

```java
import redis.clients.jedis.JedisCluster;
import redis.clients.jedis.HostAndPort;

public class RedisClusterReadDemo {
    public static void main(String[] args) throws Exception {
        // Host/port của một entry node trong Cluster, không phải
        // địa chỉ localhost bên ngoài Docker nếu cluster không expose.
        try (JedisCluster cluster =
                 new JedisCluster(new HostAndPort("redis-cluster-entry.internal", 6379))) {
            String key = "edu:v1:tenant:t42:course:{t42:c7}:metadata";
            cluster.set(key, "Redis Cluster");
            System.out.println(cluster.get(key));
        }
    }
}
```

Tên host trong ví dụ là **placeholder nội bộ**. Production cần password/ACL, TLS, connection timeout, pooling và cấu hình endpoint có thể truy cập từ ứng dụng. Cú pháp constructor/API có thể khác tùy Jedis version.

### Key builder phải nhất quán trên toàn ứng dụng

```java
public final class CourseKeys {
    private CourseKeys() {}

    // tenantId/courseId phải được chuẩn hóa/encode an toàn trước khi
    // đưa vào key; ví dụ không cho chứa ký tự ngoặc nhọn.
    public static String tag(String tenantId, String courseId) {
        return "{" + tenantId + ":c" + courseId + "}";
    }

    public static String seats(String tenantId, String courseId) {
        return "edu:v1:course:" + tag(tenantId, courseId) + ":seats";
    }

    public static String members(String tenantId, String courseId) {
        return "edu:v1:course:" + tag(tenantId, courseId) + ":members";
    }
}
```

Đây là ví dụ cách tập trung key format, **chưa phải hàm encode/validate input hoàn chỉnh**. Khi ID đến từ HTTP, phải chuẩn hóa/escape dấu `{`, `}` và dấu phân cách, chống va chạm tên và đảm bảo phạm vi tenant. **Key cùng tag** cần được xác thực qua `CLUSTER KEYSLOT` trong test tự động.

### Những điều Java phải làm khi chuyển slot

1. Dùng **cluster-aware driver** và theo dõi số `MOVED`/`ASK`/timeout.
2. Không tái tạo connection cho mỗi request; dùng pool theo SDK.
3. Không retry `INCR`, `XADD` hoặc thao tác có side effect một cách mù quáng sau timeout không rõ kết quả.
4. Với batch/pipeline đa slot, kiểm tra SDK có hỗ trợ chia theo node và ghép reply đúng lệnh không.
5. Khi cache cục bộ, chú ý invalidation và topology; failover/reshard có thể làm dữ liệu L1 cũ không đáng tin.
6. Không chuyển mọi lệnh đa key thành các GET/SET riêng rồi giả định vẫn nguyên tử.

## 18. Kế hoạch migration khi phải đổi hash tag hoặc stripe

**Đổi key scheme** là một thay đổi dữ liệu và code, không đơn giản là chạy lệnh `RENAME` xuyên slot. Với Redis Cluster, `RENAME` cũng có ràng buộc slot, và key cũ/mới khác slot có thể không đổi tên trực tiếp như trên standalone.

Một kế hoạch mẫu:

| Bước | Hoạt động | Điều kiện đi tiếp |
| --- | --- | --- |
| 1. Chuẩn hóa thiết kế | Xác định key mới, slot, ranh giới atomicity | Key builder và test `KEYSLOT` đúng |
| 2. Đo baseline | Peak QPS/CPU/RAM/p99 theo primary và key/tag | Có số liệu trước thay đổi |
| 3. Backfill hạn chế | Copy/chuyển dữ liệu theo batch đã kiểm tra | Không vượt headroom |
| 4. Dual-read có chính sách | Đọc nguồn mới rồi fallback key cũ trong thời gian chuyển | Không tạo stale data vô hạn |
| 5. Đồng bộ write | Chọn source of truth/ordering; tránh ghi đôi không kiểm soát | Không mất/nhân đôi side effect |
| 6. Cutover | Chuyển write path và monitor | Error/latency trong ngưỡng |
| 7. Decommission key cũ | Chỉ gỡ sau thời gian đối soát/backup | Có bằng chứng dữ liệu hoàn chỉnh |

**Không tự chọn dual-write cho các counter/event** mà không có idempotency/versioning. Một timeout giữa hai write có thể khiến hai hệ key lệch nhau; cần event log, replay, đối soát và kế hoạch chuyển đổi có tính đến failure.

### Phân biệt reshard và đổi key

- **Reshard:** key **giữ nguyên tên/slot**, slot được chuyển tới node khác.
- **Rekey/repartition:** thay cách nhóm key/tag, nên **slot của key có thể thay đổi** và ứng dụng phải biết tên/đường đọc mới.

Nếu một hash tag duy nhất đang chiếm 70% traffic, reshard chỉ chuyển 70% traffic sang primary khác; **repartition** hoặc giảm QPS mới xử lý nguyên nhân.

## 19. Bài lab Docker: quan sát slot và lệch tải có kiểm soát

**Chỉ chạy trên môi trường lab cá nhân, không publish port Redis ra ngoài.** Ví dụ sử dụng Redis 7.4 và Docker network riêng, sáu node gồm **3 primary + 3 replica**. Tất cả chạy trên một máy Docker nên **không thể chứng minh HA theo failure domain**.

### Bước A — Tạo mạng và sáu node

Trong shell Bash/POSIX có Docker:

```bash
docker pull redis:7.4
docker network create redis-sharding-lab-net

for n in 1 2 3 4 5 6; do
  docker run --name "redis-sharding-lab-$n" --rm \
    --network redis-sharding-lab-net \
    -d redis:7.4 redis-server \
    --cluster-enabled yes \
    --cluster-config-file nodes.conf \
    --cluster-node-timeout 5000 \
    --appendonly no --save "" \
    --protected-mode no
done
```

`--protected-mode no` chỉ để các container **trong Docker network lab cô lập** kết nối nhau; không áp dụng trên production/mạng public. `--appendonly no --save ""` chủ động tắt persistence vì bài tập chỉ đo slot và routing, không dùng cho dữ liệu quan trọng.

Redis Cluster dùng cả cổng dịch vụ và **cluster bus** (mặc định cổng dịch vụ + 10000); các container trên cùng Docker network có thể liên lạc qua cổng nội bộ. Nếu Docker network bị hạn chế, cần kiểm tra kết nối giữa các node.

### Bước B — Tạo Cluster 3 primary, mỗi primary 1 replica

Từ container thứ nhất:

```bash
docker exec redis-sharding-lab-1 redis-cli --cluster create \
  redis-sharding-lab-1:6379 redis-sharding-lab-2:6379 \
  redis-sharding-lab-3:6379 redis-sharding-lab-4:6379 \
  redis-sharding-lab-5:6379 redis-sharding-lab-6:6379 \
  --cluster-replicas 1 --cluster-yes
```

Nếu CLI của phiên bản khác không chấp nhận `--cluster-yes`, chạy ở chế độ tương tác và chỉ xác nhận **sau khi kiểm tra đúng sáu node của lab**. Tuyệt đối không dán một danh sách node production vào `--cluster create`.

Kiểm tra:

```bash
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER INFO
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER SHARDS
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER NODES
docker exec redis-sharding-lab-1 redis-cli --cluster check redis-sharding-lab-1:6379
```

**Kỳ vọng:** `cluster_state:ok` và tổng cộng 16.384 slot được phân bổ cho ba primary, không thiếu slot. Nếu đang tạo topology, trạng thái ban đầu có thể chưa hội tụ; xác minh các node và log trước khi tạo dữ liệu.

### Bước C — Kiểm tra cách key rơi vào slot

`redis-cli -c` là CLI hiểu redirect của Cluster. Chạy:

```bash
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER KEYSLOT 'edu:v1:course:{t42:c7}:seats'
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER KEYSLOT 'edu:v1:course:{t42:c7}:members'
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER KEYSLOT 'edu:v1:course:{t42:c8}:seats'
```

Hai key đầu **phải cùng slot**; key cuối không buộc khác slot nhưng dùng hash tag khác. Thử ghi:

```bash
docker exec redis-sharding-lab-1 redis-cli -c SET 'edu:v1:course:{t42:c7}:seats' 5
docker exec redis-sharding-lab-1 redis-cli -c SADD 'edu:v1:course:{t42:c7}:members' student7
docker exec redis-sharding-lab-1 redis-cli -c GET 'edu:v1:course:{t42:c7}:seats'
```

Sau đó dùng `CLUSTER NODES` hoặc `CLUSTER SHARDS` để tìm **primary đang sở hữu slot thực tế**, không dựa vào số lượng key để đoán vị trí.

### Bước D — Minh họa CROSSSLOT

```bash
docker exec redis-sharding-lab-1 redis-cli -c SET 'edu:v1:course:{t42:c7}:metadata' course7
docker exec redis-sharding-lab-1 redis-cli -c SET 'edu:v1:course:{t42:c8}:metadata' course8
docker exec redis-sharding-lab-1 redis-cli -c MGET 'edu:v1:course:{t42:c7}:metadata' 'edu:v1:course:{t42:c8}:metadata'
```

**Kỳ vọng nếu hai hash tag nằm ở khác slot:** `MGET` báo `CROSSSLOT`. Nếu tình cờ chúng hash về cùng slot, chọn hai tag khác và xác minh bằng `CLUSTER KEYSLOT` trước; lỗi đa key được xác định bởi **slot khác nhau**, không chỉ tên tag khác nhau.

Để đọc hai key ở khác slot, client cluster-aware có thể gửi **hai GET độc lập** hoặc pipeline được SDK hỗ trợ. Nhưng đó không phải một snapshot nguyên tử trên hai node.

### Bước E — Minh họa hotspot do hash tag

```bash
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER KEYSLOT 'edu:v1:{all}:course:1'
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER KEYSLOT 'edu:v1:{all}:course:999'
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER KEYSLOT 'edu:v1:{all}:user:100'
```

**Cả ba lệnh phải trả cùng số slot** vì tag `{all}` giống nhau. Kết quả đó chứng minh **co-location vật lý**, chưa chứng minh node quá tải; để tạo hotspot thật cần workload có volume và concurrency đã kiểm soát, kèm metric trước/sau.

So sánh với:

```bash
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER KEYSLOT 'edu:v1:course:{t42:c7}:views'
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER KEYSLOT 'edu:v1:course:{t42:c8}:views'
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER KEYSLOT 'edu:v1:course:{t43:c7}:views'
```

Các course có tag độc lập nên có cơ hội phân tán lên nhiều slot/primary. Không yêu cầu một ví dụ ba key phải rơi vào đúng ba primary khác nhau; hash slot không có bảo đảm như vậy với một tập mẫu nhỏ.

### Bước F — Quan sát RAM/QPS và lựa chọn cải thiện

Đọc từ từng primary đang có role master (xác định qua `CLUSTER NODES`):

```redis
INFO memory
INFO stats
INFO commandstats
SLOWLOG GET 10
CLUSTER SHARDS
```

Nếu chỉ tạo vài key lab, **không kỳ vọng có CPU skew đáng kể**. Để kiểm thử tải, dùng benchmark script ở môi trường riêng, có thời hạn và giới hạn ops/s; so sánh **một key nóng** với **nhiều key cùng tag** và **nhiều key phân tán**, cùng tổng request và payload. Đừng benchmark bằng vòng lặp vô hạn gây cạn CPU/RAM của máy đang dùng cho công việc khác.

### Bước G — Dọn key và toàn bộ container lab

Chỉ dọn các key đã tạo:

```bash
docker exec redis-sharding-lab-1 redis-cli -c UNLINK 'edu:v1:course:{t42:c7}:seats'
docker exec redis-sharding-lab-1 redis-cli -c UNLINK 'edu:v1:course:{t42:c7}:members'
docker exec redis-sharding-lab-1 redis-cli -c UNLINK 'edu:v1:course:{t42:c7}:metadata'
docker exec redis-sharding-lab-1 redis-cli -c UNLINK 'edu:v1:course:{t42:c8}:metadata'

for n in 1 2 3 4 5 6; do
  docker stop "redis-sharding-lab-$n"
done
docker network rm redis-sharding-lab-net
```

Không dùng `FLUSHDB`/`FLUSHALL`. Các container có `--rm` và không gắn volume trong lab này nên dữ liệu không được giữ khi container dừng. **Chỉ dừng những container/network do chính bạn tạo**, không xóa những tài nguyên trùng tên chưa được xác minh.

## 20. Benchmark và tiêu chí nghiệm thu kế hoạch sharding

Để kết luận một thiết kế mới tốt hơn, chạy cùng workload trước/sau trên môi trường staging có cấu hình tương đương:

| Kiểm thử | Dữ liệu cần thu | Tiêu chí cần xác định |
| --- | --- | --- |
| Hash distribution | Slot của các key mẫu và phân phối toàn dataset | Không có nhóm tag khổng lồ ngoài ý muốn |
| Memory skew | RAM max/avg, fragmentation, key count | Headroom khi thêm dữ liệu/replica |
| Write hotspots | QPS per entity/tag, CPU node | Không còn một key/slot vượt công suất |
| Read hotspots | L1 hit rate, GET QPS, p95/p99 | Giảm lượt GET thật chứ không chỉ tăng cache hit sai |
| Multi-key correctness | `MGET`, Lua, transaction có cùng slot | Không còn `CROSSSLOT` cho thao tác phải atomic |
| Reshard behavior | MOVED/ASK, latency, timeout, error | Client hội tụ, không retry sai side effect |
| Failure | Primary down, replica promote | Sau failover có đủ capacity, dữ liệu đúng RPO |
| Data integrity | Tổng counter/Stream IDs, số event dedup | Không mất/nhân đôi dữ liệu khi migration |

**Không dùng “cluster_state:ok” làm điều kiện nghiệm thu duy nhất.** Cluster có thể báo OK, đủ slot và replica nhưng một primary vẫn quá nóng hoặc một nhóm key phải dùng multi-key operation đang báo CROSSSLOT.

### Cách chạy benchmark công bằng

1. Dùng **cùng tập truy cập thật** hoặc phân phối Zipfian/hot-key được mô phỏng có chủ đích.
2. Giữ tổng số request, payload, client connection, network và phiên bản Redis tương đương.
3. Benchmark cả khi có replica, persistence và traffic nền tương ứng.
4. Ghi **throughput lẫn p95/p99** và lỗi/timeouts; không chỉ đo ops/s.
5. Thử peak/burst, full sync và thời điểm migration nếu phù hợp.
6. Dừng sớm khi vượt ngưỡng memory/latency/availability đã đặt.

Kết quả của một benchmark với key phân bố đều **không đại diện** workload có một khóa học cực kỳ nổi tiếng. Mô hình traffic là một phần của thiết kế phân mảnh.

## 21. Tình huống phân tích: chọn giải pháp theo nguyên nhân

### Tình huống A — Một course có 90% lượt xem

Hầu hết request đều GET metadata của một course, QPS primary giữ slot đó tăng cao; data nhỏ và ít thay đổi.

**Hướng ưu tiên:** dùng cache L1/HTTP, single-flight và invalidation. Nếu cho phép stale, có thể đọc replica. **Thêm primary** không tự chia một key ra nhiều primary.

### Tình huống B — Một counter toàn hệ thống được INCR liên tục

`INCR` tăng nhanh khiến primary bị write-hot; yêu cầu dashboard chỉ cần tổng theo phút, không cần giá trị tuyến tính tức thời.

**Hướng ưu tiên:** counter theo bucket phân tán, tổng hợp ở read path/materialized view, có idempotency cho event. Kiểm tra tag mỗi bucket khác nhau qua `CLUSTER KEYSLOT`. Nếu nghiệp vụ cần một giới hạn tuyệt đối ngay lúc ghi, không áp dụng chiến lược này thiếu cơ chế đồng bộ.

### Tình huống C — Tenant lớn dùng tag `{tenant-42}` cho mọi key

Toàn tenant dồn một slot; primary khác gần như rảnh. Rebalance chỉ chuyển **cả slot** sang primary khác.

**Hướng ưu tiên:** xét chia theo course/order/user và chỉ co-locate nhóm cần atomicity. Lập kế hoạch rekey có version, migration, dual-read/reconciliation thay vì thay tên key trực tiếp trong production.

### Tình huống D — Ba primary cân RAM nhưng một node CPU 95%

Node đó xử lý nhiều `HGETALL` trả Hash lớn và lệnh `ZRANGE` phạm vi rộng.

**Hướng ưu tiên:** tối ưu query, giới hạn phần tử trả về, cache và đổi data model. Reshard slot khác sang node rảnh chỉ hữu ích khi tải chia được mà không phải một key quá nóng.

### Tình huống E — Mở rộng từ 3 lên 6 primary

Dataset tiếp tục tăng, nhiều nhóm key độc lập và đa số node gần memory limit. Không có một hot key chiếm phần lớn traffic.

**Hướng ưu tiên:** capacity planning + thêm primary + rebalance/reshard từng lô, đo migration latency, replication và Redis client redirect. Phải dự phòng failure headroom; đừng di chuyển slot nóng ồ ạt vào node đích vừa thêm mà chưa kiểm chứng giới hạn.

## 22. Checklist thiết kế phân mảnh trước production

1. Xác định **nguồn sự thật**, RPO/RTO, SLA latency và dữ liệu được phép stale.
2. Vẽ bảng **access pattern** theo tenant/entity/API/command, gồm peak và traffic spike.
3. Dùng `CLUSTER KEYSLOT` để kiểm chứng hash tag, không dựa vào suy đoán tên key.
4. Chỉ co-locate các key cần atomicity; tránh tag `{all}` hoặc `{tenant}` quá rộng.
5. Đánh giá riêng **slot count, key count, RAM, CPU, network, p95/p99**.
6. Tìm **hot key** bằng metric/tracing có sampling và **hot slot** bằng tổng hợp QPS theo tag/slot.
7. Với read hotspot, thử cache, single-flight và tối ưu payload trước khi thêm primary.
8. Với write hotspot, xác nhận nghiệp vụ có cho phép **striping/partitioning** hay bắt buộc một thao tác nguyên tử.
9. Với Streams/ZSET lớn, xác định thứ tự xử lý, tính toàn cục của rank và chi phí cross-partition.
10. Không dùng transaction/Lua đa key khác slot; thiết kế key và command cùng nhau.
11. Tính headroom khi failover, replica lag, AOF/rewrite, COW và migration.
12. Dùng Java cluster-aware client, xử lý `MOVED`/`ASK` và timeout không rõ kết quả.
13. Migration key scheme phải có backfill, đối soát, rollback/điểm dừng và bảo vệ idempotency.
14. Nghiệm thu bằng workload sát thực tế, không chỉ `cluster_state:ok` hoặc slot đều.
15. Duy trì dashboard per-primary/per-tenant, theo dõi xu hướng thay vì chỉ snapshot.

## 23. Câu hỏi tự kiểm tra

1. Redis Cluster có bao nhiêu hash slot? Slot key bình thường được tính như thế nào?
2. Vì sao chia số slot đều giữa ba primary **không đảm bảo** CPU hoặc RAM bằng nhau?
3. Các key có tag `{t42:c7}` được xếp vào slot theo phần nào của tên key?
4. Tại sao việc đặt mọi key trong `{all}` vô hiệu hóa lợi ích scale nhiều primary?
5. Với một tenant cực lớn, khi nào hash tag theo **course** tốt hơn tag theo **tenant**?
6. Vì sao hai tag khác nhau **có thể** vẫn rơi vào cùng slot?
7. Lệnh Redis Cluster nào giúp kiểm tra slot của một key mà không cần tự tính CRC16?
8. Thế nào là hot key, hot slot và hot primary? Mỗi loại cần giải pháp nào?
9. Vì sao SLOWLOG không nhất thiết thấy một GET rất nhanh được gọi 100.000 lần/giây?
10. Khi nào nên dùng L1 client-side cache/replica cho hot read key? Rủi ro stale là gì?
11. Khi striping counter thành 16 bucket, làm thế nào tính tổng và vì sao không có snapshot nguyên tử xuyên slot?
12. Vì sao striping không phù hợp trực tiếp cho kiểm tra “còn đúng một chỗ”?
13. Vì sao một Stream có nhiều consumer group vẫn có thể là hot key trên một primary?
14. Chia một leaderboard global thành nhiều ZSET ảnh hưởng thế nào đến việc tính top-k toàn cục?
15. Khi nào Redis Cluster báo `CROSSSLOT`? Đặt hash tag giúp Lua/MULTI thế nào?
16. Reshard và rekey khác nhau như thế nào? Tại sao di chuyển một hot slot không tự loại bỏ hotspot?
17. `MOVED` khác `ASK` ra sao khi client Java được redirect trong lúc migrate slot?
18. Một dashboard nên hiển thị những metric nào để phân biệt RAM skew và CPU skew?
19. Với ba primary 90k/15k/15k ops/s, skew ratio max/avg là bao nhiêu? Nó có chứng minh node đầu hết công suất không?
20. Khi thêm primary, bạn phải dự phòng những chi phí nào ngoài dung lượng key/value?
21. Vì sao Java không nên tự phân node bằng hash modulo số primary?
22. Một key format mới làm thay đổi slot có thể migration ra sao mà không làm mất/nhân đôi side effect?
23. Vì sao “cluster_state:ok” chưa đủ để chứng minh thiết kế sharding thành công?

**Ghi nhớ:** Redis Cluster phân dữ liệu bằng **16.384 hash slot**. **Hash tag** giúp các key cần thao tác cùng nhau được đặt cùng slot, nhưng tag quá rộng sẽ dồn nhiều key vào một hot slot. **Phân bố slot đều không tương đương phân bố CPU, RAM, network hay QPS đều**. Khi một key nóng, thêm primary không chia được key đó; phải giảm đọc, thay command/data model hoặc phân dải dữ liệu **khi nghiệp vụ cho phép**. Với nhiều slot nóng độc lập, reshard/rebalance và thêm primary có thể hữu ích, nhưng cần headroom và kiểm thử redirect/migration. Thiết kế đúng bắt đầu từ **access pattern, ranh giới atomicity, số liệu theo node/key và RPO/RTO**, rồi mới quyết định key tag và topology.

### Tài liệu tham khảo chính thức

- [Redis Cluster specification — hash slot, hash tag, MOVED và ASK](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).
- [Scale with Redis Cluster — tạo và vận hành cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/).
- [CLUSTER KEYSLOT — xác định slot của một key](https://redis.io/docs/latest/commands/cluster-keyslot/).
- [CLUSTER SHARDS — cấu trúc shard và node](https://redis.io/docs/latest/commands/cluster-shards/).
- [CLUSTER NODES — topology và slot ownership](https://redis.io/docs/latest/commands/cluster-nodes/).
- [Redis memory optimization — kích thước dữ liệu và overhead](https://redis.io/docs/latest/operate/oss_and_stack/management/memory-optimization/).
- [Redis pipelining — batching và giới hạn atomicity](https://redis.io/docs/latest/develop/using-commands/pipelining/).
