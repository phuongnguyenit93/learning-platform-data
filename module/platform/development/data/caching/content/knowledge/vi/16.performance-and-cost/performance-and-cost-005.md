# So sánh một lần đọc lớn với nhiều lần đọc nhỏ

> **Chương:** Hiệu năng và chi phí  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Lựa chọn độ hạt của dữ liệu cache và cách truy xuất sao cho giảm độ trễ, tải nguồn, CPU, băng thông và bộ nhớ mà không đánh đổi tính đúng đắn, độ mới hoặc khả năng mở rộng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **một lần đọc payload lớn**, **nhiều lần đọc các entry nhỏ**, **đọc theo batch** và **pipeline**; nhận diện ranh giới giữa số lần gọi API, số command Redis và số round-trip mạng.
2. Lập mô hình chi phí gồm latency mạng, kích thước byte truyền, serialize/deserialize, số lệnh xử lý, memory footprint, cache miss và tải nguồn.
3. Xác định điều kiện nào khiến một blob lớn có lợi và điều kiện nào khiến cách chia nhỏ tốt hơn.
4. Lựa chọn `GET`, `MGET`, `HGET`, `HMGET`, `HGETALL` hoặc pipelining trong Redis với các giới hạn của Redis Cluster.
5. Thiết kế Caffeine L1, Redis L2 và Spring Cache theo access pattern thật, tránh tải quá nhiều dữ liệu không cần dùng.
6. Kiểm soát TTL, invalidation, phiên bản dữ liệu, nhất quán snapshot, stampede và chi phí khi thay đổi một phần dữ liệu.
7. Thiết kế benchmark và phép đo end-to-end để quyết định dựa trên dữ liệu thay vì trực giác “ít request hơn luôn nhanh hơn”.

## 1. Bài toán điển hình

Một API xây dựng trang tổng quan cho cửa hàng. Trong Redis hiện có một value lớn chứa:

```text
dashboard:{tenantId}:{storeId}:v4
  - thông tin cửa hàng
  - 200 sản phẩm nổi bật
  - số liệu tồn kho
  - đánh giá
  - cấu hình hiển thị
  - các chỉ số khuyến mại
  - thống kê của 30 ngày
```

Payload sau serialize là 1,5 MiB. Nhưng một request trên điện thoại chỉ cần thông tin cửa hàng và 12 sản phẩm, tương đương khoảng 96 KiB.

Hai thiết kế cực đoan:

**Phương án A — Một lần đọc lớn**

```text
GET dashboard:t42:s17:v4  -> 1,5 MiB
Ứng dụng parse toàn bộ -> lấy ra phần cần hiển thị
```

**Phương án B — Nhiều lần đọc nhỏ**

```text
GET store:t42:s17
GET product:t42:p1
GET product:t42:p2
...
GET product:t42:p12
```

Phương án A có ít command và ít round-trip nhưng truyền/giải mã dư dữ liệu. Phương án B truyền ít byte hơn nhưng nếu gọi tuần tự, độ trễ mạng tích lũy.

**Phương án C — Đọc chọn lọc theo batch**

```text
MGET các key thích hợp trong cùng phạm vi hỗ trợ
hoặc pipeline nhiều GET để gửi chung đợt
```

Phương án C có thể giữ lợi thế **chỉ lấy phần cần dùng** và giảm round-trip so với B. Tuy nhiên, batch/pipeline vẫn phải tuân thủ quy tắc Redis Cluster, ranh giới version, và giới hạn kích thước/đồng thời.

**Câu hỏi đúng không phải “một hay nhiều GET?” mà là:**
*Người dùng cần bao nhiêu phần dữ liệu, dữ liệu thay đổi ở mức nào, và chi phí thật nằm ở mạng, Redis, JVM hay database?*

## 2. Bốn kích thước của quyết định

Trong một phép so sánh cần tách ít nhất bốn trục:

| Trục | Một blob lớn | Nhiều entry nhỏ | Ý nghĩa |
| --- | --- | --- | --- |
| **Độ hạt lưu trữ** | Nhiều trường/entity trong một value | Một entity/field/nhóm field mỗi key | Ảnh hưởng TTL, invalidation, memory, update |
| **Độ hạt truy xuất** | Đọc toàn bộ value | Chọn các key/field cần thiết | Ảnh hưởng bytes trên wire và số lệnh |
| **Số round-trip** | Thường một | Có thể nhiều hoặc ít nhờ batching | Ảnh hưởng network latency |
| **Đơn vị nhất quán** | Có thể giữ một snapshot chung | Các entry có thể thuộc revision khác nhau | Ảnh hưởng correctness |

Hai lựa chọn **không chỉ** khác số lần đọc. Có thể lưu một Redis hash lớn nhưng chỉ truy cập vài field; có thể lưu nhiều Redis key mà lấy bằng một lệnh `MGET`; hoặc dùng một API đọc nhóm nhưng server gọi Redis theo nhiều command.

Do đó phải đo đúng **tầng thực hiện lệnh**: HTTP request, RPC từ ứng dụng tới Redis, Redis commands, DB queries và object được deserialize là những số lượng khác nhau.

## 3. Phân biệt request, command và round-trip

Một câu “12 lần đọc nhỏ” có thể chỉ 12 thao tác logic nhưng được thực hiện theo ít nhất ba cách:

1. **Tuần tự:** gửi GET K1, chờ response, rồi GET K2.
2. **Song song:** gửi nhiều request trên các connection hoặc qua API bất đồng bộ, có giới hạn concurrency.
3. **Batch/pipeline:** gom nhiều key/lệnh trong một đợt truyền để giảm số lần phải chờ mạng.

```text
Tuần tự:
Client -> GET K1 -> response -> GET K2 -> response -> ...

Pipeline:
Client -> GET K1, GET K2, ... GET K12
       <- response1, response2, ... response12

MGET:
Client -> MGET K1 K2 ... K12
       <- array(value1, value2, ... value12)
```

**MGET không đồng nghĩa pipelining:**

- `MGET` là **một command** đọc nhiều string key theo semantics của Redis.
- Pipeline gửi **nhiều command** mà không chờ từng response giữa các command.
- Cả hai có thể giảm số đợt chờ mạng, nhưng Redis vẫn phải xử lý dữ liệu tương ứng.
- Pipeline **không tạo transaction nguyên tử** cho toàn nhóm command.
- Trong Redis Cluster, phạm vi key, slot và cách driver chia lệnh ảnh hưởng khả năng dùng MGET/pipeline.

**Không tự suy ra “một command = một lần serialize/parse”.** Response MGET vẫn có nhiều phần tử và payload ứng dụng vẫn cần giải mã.

## 4. Công thức độ trễ: bắt đầu từ nơi chi phí nằm

Một mô hình đơn giản cho một lần đọc cache:

\[
T_{\text{read}} \approx
T_{\text{queue}}+
T_{\text{network round trips}}+
T_{\text{server}}+
T_{\text{transfer}}+
T_{\text{decode}}+
T_{\text{application}}
\]

Trong đó:

- `T_queue`: chờ connection, executor, rate-limit hoặc Redis server.
- `T_network round trips`: thời gian chờ mỗi đợt request/response.
- `T_server`: tra key, đọc cấu trúc dữ liệu, tạo response; không mặc định bằng 0.
- `T_transfer`: số byte thực tế truyền / thông lượng hiệu dụng trong điều kiện tương ứng.
- `T_decode`: parse JSON/binary, allocate object, decompress nếu có.
- `T_application`: chọn field, map DTO, validate schema, kiểm tra revision.

### Nhiều GET tuần tự

Với `N` key, mỗi GET có round-trip trung bình `R` và tổng payload `B_s`:

\[
T_{\text{small,seq}}\approx
N\times R+\frac{B_s}{W}
+\sum_i T_{\text{server},i}
+\sum_i T_{\text{decode},i}
\]

Đây là mô hình minh họa; Redis commands và thời gian xử lý có thể có sự chồng lắp tùy client/protocol. Nhưng nếu code **đợi từng response rồi mới gửi request tiếp**, round-trip là chi phí thực.

### Nhiều key được gom thành batch

Trong trường hợp mọi key hợp lệ cho cùng một batch và một lần trao đổi mạng:

\[
T_{\text{small,batch}}\approx
R+\frac{B_s}{W}
+T_{\text{server,batch}}
+T_{\text{decode,batch}}
\]

Không nên khẳng định batch “chỉ có một round-trip” khi client phải fan-out tới nhiều node Redis Cluster hoặc cần nhiều batch do giới hạn payload. Đo physical requests theo driver mới là bằng chứng.

### Một blob lớn

\[
T_{\text{large}}\approx
R+\frac{B_L}{W}
+T_{\text{server,large}}
+T_{\text{decode,large}}
\]

Ở đây `B_L` là toàn bộ payload lớn. Một blob có thể thắng khi overhead round-trip của nhiều GET nhỏ áp đảo; ngược lại có thể thua khi byte truyền và parse phần không dùng lớn.

**Không dùng công thức mean này để kết luận p99.** Queue, tranh chấp connection, GC, hot key, network jitter và bất cân xứng kích thước value có thể làm tail latency khác rất xa giá trị trung bình.

## 5. Ví dụ số học: một blob 1,5 MiB hay 12 key nhỏ?

Các số liệu sau **chỉ là giả định để hiểu điểm hòa vốn**, không phải benchmark Redis:

- Round-trip hiệu dụng giữa service và Redis: `R = 2 ms`.
- Thông lượng dữ liệu hiệu dụng: `W = 50 MiB/s`.
- Một blob đầy đủ: `B_L = 1,5 MiB`.
- 12 key nhỏ, mỗi value 8 KiB: `B_s = 96 KiB`.
- Tạm bỏ qua Redis CPU, serialization, queue, headers và GC để tách ảnh hưởng network.

### A. Một GET lớn

\[
T_A\approx 2+
\frac{1,5\ \text{MiB}}{50\ \text{MiB/s}}\times1000
= 2+30=32\text{ ms}
\]

### B. Mười hai GET nhỏ gọi tuần tự

\[
T_B\approx 12\times2+
\frac{96\ \text{KiB}}{50\ \text{MiB/s}}\times1000
=24+1,875=25,875\text{ ms}
\]

### C. Đọc 12 key trong một batch lý tưởng

\[
T_C\approx 2+
\frac{96\ \text{KiB}}{50\ \text{MiB/s}}\times1000
=3,875\text{ ms}
\]

| Phương án | RTT component | Transfer component | Tổng minh họa, chưa tính CPU/queue |
| --- | ---: | ---: | ---: |
| 1 GET lớn, 1,5 MiB | 2 ms | 30 ms | **32 ms** |
| 12 GET nhỏ, tuần tự | 24 ms | 1,875 ms | **25,875 ms** |
| 12 key theo batch | 2 ms | 1,875 ms | **3,875 ms** |

**Đọc kết quả đúng cách:**

- Trong ví dụ này, dữ liệu không dùng quá lớn nên ngay cả nhiều GET tuần tự vẫn có thể nhanh hơn GET blob lớn về mặt network.
- Batch là phương án có độ trễ mạng thấp nhất **theo các giả định đã nêu**; server/serialization cost thực tế phải đo thêm.
- Nếu mỗi value chỉ 64 B, overhead mỗi key/command có thể chiếm ưu thế.
- Nếu mọi request đều dùng toàn bộ 1,5 MiB, blob lớn có thể có lợi vì không phải quản lý/tra hàng trăm key.
- Nếu 12 key nằm trên nhiều Redis Cluster slot, không được giả định một Redis MGET server-side sẽ đọc được cả 12 key trong cùng lệnh.

## 6. Khi nào một lần đọc lớn có lợi?

Một payload lớn có thể phù hợp khi:

1. **Read pattern luôn lấy gần như tất cả dữ liệu:** ví dụ cấu hình màn hình được dùng nguyên khối.
2. **Dữ liệu thay đổi cùng nhau:** cả nhóm có một revision/TTL/generation và invalidation đồng thời.
3. **Snapshot phải nhất quán như một đơn vị:** trả toàn bộ một bảng quy tắc đã phát hành theo version.
4. **Chi phí round-trip lớn:** kết nối qua network có RTT đáng kể và payload thực tế vừa phải.
5. **Serializer hỗ trợ đọc blob hiệu quả:** compact binary hoặc cấu trúc có thể giải mã theo nhu cầu.
6. **Số key nhỏ:** giảm metadata per-key, indexing, lookup và logic quản lý.
7. **Tần suất đọc nhóm cao:** một lần cache hit phục vụ được toàn bộ nghiệp vụ.

Ví dụ một bảng cấu hình tham chiếu bất biến `ruleset:v18` dài 40 KiB, được dùng nguyên vẹn cho mỗi phép tính. Một GET với key versioned có thể hợp lý hơn 100 GET mỗi field.

**Nhưng blob lớn không mặc nhiên tạo tính nhất quán mạnh.** Nó chỉ giúp một lần đọc nhìn thấy một value được lưu như một đơn vị; nếu value đã cũ so với DB commit, cả blob có thể sai. Với Redis Cluster, thao tác snapshot có nhiều key khác nhau cần thiết kế thêm.

## 7. Khi nào nhiều lần đọc nhỏ có lợi?

Granularity nhỏ thường phù hợp nếu:

- Request chỉ cần một phần nhỏ trong tổng dữ liệu.
- Từng entity/trường thay đổi với nhịp khác nhau.
- Từng nhóm có TTL hoặc quyền truy cập khác nhau.
- Cần invalidate chính xác một sản phẩm thay vì rebuild toàn bộ danh mục.
- Có hotness khác biệt: một phần được đọc rất nhiều, phần còn lại rất ít.
- Cache L1 chỉ đủ chỗ cho một subset, không nên giữ blob lớn trong heap.
- Có thể batch hoặc pipeline để tránh nhân round-trip.
- Dữ liệu có kích thước rất lệch, và oversized entry khiến một GET gây GC hoặc network spike.

**Đánh đổi:** nhiều entry tăng số key/metadata, serialization overhead và chi phí quản lý; nhiều key cũng mở thêm vấn đề consistency giữa các revision.

Ví dụ giá sản phẩm thay đổi mỗi phút nhưng mô tả sản phẩm hiếm khi đổi. Nếu gộp chúng vào cùng một blob, mỗi lần cập nhật giá có thể invalidate hoặc ghi lại toàn bộ mô tả. Tách thành `price:{id}` và `description:{id}` có thể giảm write amplification, miễn là read path kiểm tra giá hiện hành ở điểm quyết định.

## 8. Chi phí “đọc dư” và read amplification

**Read amplification** ở đây là tỷ lệ dữ liệu/chi phí hệ thống đã đọc so với phần thực sự cần cho request.

Một chỉ số dễ hiểu:

\[
A_{\text{bytes}}=
\frac{\text{byte transferred from cache}}
{\text{byte of fields actually required}}
\]

Nếu blob 1,5 MiB nhưng UI chỉ cần 96 KiB:

\[
A_{\text{bytes}}=
\frac{1536}{96}=16
\]

Ứng dụng truyền **16 lần** số byte payload thực sự cần trong ví dụ; chưa tính Redis protocol overhead, compression và các phần bắt buộc để parse.

### Khi read amplification không tệ như tưởng

Nếu blob nằm trong **Caffeine L1** dạng object đã deserialize, lấy vài field có thể không cần truyền 1,5 MiB qua mạng mỗi request. Tuy nhiên heap vẫn giữ toàn bộ object graph và một hit có thể ảnh hưởng GC/locality. Cần phân biệt:

- Redis L2 hit: network bytes, deserialize và buffer.
- Caffeine L1 hit: lookup/reference trong JVM, không có network Redis.
- HTTP response: dữ liệu gửi tới người dùng có thể là 96 KiB dù Redis đã truyền 1,5 MiB.

Không đo **HTTP response size** rồi coi đó là lượng traffic Redis; cả hai nằm ở các chặng khác nhau.

## 9. Chi phí “nhiều key” và write amplification

Nhiều entry nhỏ làm tăng:

- Số key được quản lý và byte của tên key.
- Metadata/expire/indexing ở Redis, object graph ở Caffeine.
- Số thao tác write/invalidate khi một sự kiện ảnh hưởng nhiều entry.
- Logic tìm dependency, retry, audit, version và cleanup.
- Khả năng nhiều key cùng hết hạn hoặc bị evict.
- Số lệnh cần đọc khi một request thực sự cần nhiều field.

Với blob lớn, chi phí đảo ngược:

- Một update nhỏ có thể phải serialize và ghi lại toàn bộ blob.
- Invalidate một field có thể đẩy cả dashboard thành miss.
- Refresh blob có thể yêu cầu đọc nhiều bảng/nguồn và đồng bộ snapshot.
- Hot blob lớn tạo network/CPU pressure và head-of-line delay.

### Mô hình kích thước lưu trữ

Giả sử `N` mục nhỏ, mỗi mục có payload trung bình `v` byte, key `k` byte và overhead đo/ước lượng `o` byte:

\[
M_{\text{small}}\approx N(v+k+o)
\]

Nếu gom tất cả thành một blob có serialized size `B_L` và một entry overhead:

\[
M_{\text{large}}\approx B_L+k_L+o_L
\]

Hai phép tính chỉ mang tính định hướng: compression, serializer, Redis object encoding, allocator, expiry và JVM object sharing làm kết quả thay đổi. **Không dùng hằng số overhead không được đo** để chốt capacity.

### Ví dụ key nhỏ có overhead lớn

Với một million entry mỗi value 40 B, key 60 B và overhead giả định 150 B, tổng trung bình 250 B/entry ≈238,4 MiB. Value logic chỉ chiếm 40/250 = **16%** footprint ước lượng.

Con số 150 B là giả định minh họa, không phải định mức chung của Redis. Hãy đo `MEMORY USAGE`, `INFO memory` và heap delta theo provider thực.

## 10. Redis GET và MGET: batching có điều kiện

Với Redis String keys trong cùng phạm vi command được hỗ trợ:

```redis
GET product:t42:p17
MGET product:t42:p17 product:t42:p18 product:t42:p19
```

`MGET` trả một dãy giá trị theo thứ tự key đầu vào; key không tồn tại hoặc không phải String value có thể trả vị trí nil theo semantics Redis. Caller phải giữ **tương quan key–value**, không chỉ lọc nil rồi giả định các item còn lại đúng vị trí cũ.

### Lợi ích tiềm năng

- Giảm số command phía client so với N GET.
- Giảm số đợt round-trip nếu tất cả key phù hợp một request.
- Dễ xử lý một nhóm ID được chọn bởi API.

### Giới hạn

1. Response có thể rất lớn khi `MGET` hàng nghìn key; cần batch size hữu hạn.
2. Một value lớn làm toàn bộ response tốn network/buffer, ảnh hưởng tail latency.
3. MGET **không phải** một snapshot transaction liên kết với DB; các key có thể đã được nạp từ các revision khác nhau trước đó.
4. Redis Cluster yêu cầu lệnh nhiều key trên server đáp ứng ràng buộc hash slot. Các key ở khác slot có thể bị lỗi `CROSSSLOT`; một số client cluster-aware có thể tự phân nhóm/fan-out, nhưng phải kiểm chứng đúng driver/version.
5. MGET không thay thế kiểm tra key tenant/schema/permission/revision.
6. Client cũng có thể có giới hạn memory để chứa toàn bộ list kết quả.

**Không suy từ một HTTP endpoint gọi `multiGet` ra “chỉ một network hop tới Redis”** khi key nằm trên nhiều shard.

## 11. Redis Hash: một cấu trúc nhưng đọc chọn field

Một phương án giữa hai cực đoan là lưu dữ liệu liên quan dưới cùng một **Redis hash** và đọc field cần thiết.

```redis
HSET store:t42:s17 name "Demo Store" city "HCMC" currency "VND"
HGET store:t42:s17 name
HMGET store:t42:s17 name city
HGETALL store:t42:s17
```

So sánh:

- `HGET` lấy một field.
- `HMGET` lấy nhiều field được chỉ định.
- `HGETALL` lấy toàn bộ field/value trong hash.

Một hash có thể giảm metadata per-key khi nhiều field nhỏ nằm chung một key, nhưng **không mặc định rẻ hơn** nhiều String key. Redis có nhiều encoding nội bộ và ngưỡng encoding tùy phiên bản/cấu hình. Một hash cực lớn cũng có thể trở thành hot key, làm một slot/node nhận nhiều thao tác.

### TTL cần lưu ý

TTL thông thường ở cấp key áp dụng cho **toàn bộ hash**, không phải tự động một TTL độc lập cho mỗi field. Một số phiên bản Redis mới có tính năng expiry theo field, nhưng không được giả định provider, client hoặc môi trường của dự án hỗ trợ mà chưa xác minh. Nếu field thay đổi với vòng đời khác nhau, tách key hoặc dùng cơ chế deadline riêng có thể đơn giản hơn.

**Không dùng HGETALL mặc định** khi UI chỉ cần hai field trong một hash hàng nghìn trường. Nó có thể tạo read amplification giống một blob lớn.

## 12. Redis pipelining: giảm latency chờ, không giảm lượng công việc

Pipelining giúp gửi nhiều command tới Redis mà không chờ response từng command. Nó hữu ích với nhiều GET độc lập hoặc nhiều thao tác nhỏ khi có thể gom batch.

```text
Không pipeline:
GET K1 -> đợi -> GET K2 -> đợi -> GET K3 -> đợi

Có pipeline:
GET K1
GET K2
GET K3
-> nhận các response tương ứng
```

Điểm phải nhớ:

- Pipeline **không nguyên tử**. Một writer khác có thể xen giữa thao tác, và một lỗi ở command không tự rollback các command trước.
- Redis server vẫn xử lý nhiều lệnh; batching chủ yếu giảm chi phí round-trip/socket/driver overhead.
- Batch quá lớn có thể tăng response buffer, connection contention và head-of-line blocking.
- Trên Redis Cluster, driver phải đưa lệnh tới đúng shard và xử lý `MOVED/ASK`; một pipeline kết nối cố định không dùng được tùy tiện cho mọi key khác slot.
- Timeout của cả pipeline khó phân biệt lệnh nào đã chạy nếu client/network lỗi; retry phải idempotent hoặc có logic xác minh.
- Không gửi một pipeline vô hạn khiến Redis/client giữ hàng trăm MiB response memory.

### Chọn MGET hay pipeline?

| Tiêu chí | MGET | GET pipeline |
| --- | --- | --- |
| Số Redis command logic | Một | Nhiều |
| Dữ liệu | Nhiều String key | Có thể nhiều GET và command hỗ trợ |
| Cross-slot trong Redis Cluster | Có ràng buộc multi-key; driver có thể fan-out | Driver cần phân lệnh theo shard |
| Tính nguyên tử DB snapshot | Không | Không |
| Kích thước response | Toàn bộ nhóm | Tổng response các command |
| Bounded batching | Vẫn cần | Vẫn cần |
| Tính đơn giản của mapping | Array theo thứ tự key | Response theo thứ tự command/trình tự của driver |

Chọn theo topology/serializer/driver và benchmark thực tế, không dựa vào giả định rằng MGET hoặc pipeline **luôn** thắng.

## 13. Redis Cluster: locality ảnh hưởng chiến lược đọc

Redis Cluster chia key vào 16.384 hash slot. Với các lệnh nhiều key phải ở cùng slot, có thể chủ động thiết kế key:

```text
cart:{t42:cart17}:summary
cart:{t42:cart17}:items
cart:{t42:cart17}:totals
```

Những key dùng cùng hash tag hợp lệ `{t42:cart17}` được gán vào cùng slot.

### Lợi ích

- Một số thao tác multi-key được Redis chấp nhận trên cùng slot.
- Dễ nhóm dữ liệu của một aggregate thật sự cần cùng nhau.
- Đơn giản hóa một số batch hoặc Lua script trên những key đồng vị trí.

### Rủi ro

- Nếu gom toàn bộ key của một tenant lớn vào `{tenantId}`, chúng có thể dồn về một hot slot.
- Mở rộng cluster không tự chia được một **key nóng** qua nhiều primary.
- Dữ liệu của các nhóm có vòng đời khác nhau có thể khiến một hash tag quá rộng gây skew CPU/memory.
- Thiết kế key có thể thay đổi khi version hoặc tenant scope đổi, tạo migration/invalidations phức tạp.

**Khuyến nghị:** nhóm chỉ những key thực sự cần thao tác cùng slot; nếu kết quả là phân tán theo shard, để client thực hiện bounded fan-out theo khả năng driver và đo độ trễ thực.

## 14. Caffeine L1: một object lớn khác nhiều object nhỏ như thế nào?

Trong JVM, một blob lớn có thể được giữ như:

- Một `byte[]` serialized lớn.
- Một object graph gồm nhiều DTO/list/map đã deserialize.
- Một cấu trúc immutable cùng tham chiếu được chia sẻ.
- Một view/projection nhỏ đã được tách ra từ blob.

Chúng có footprint và CPU khác nhau.

### Một object graph lớn

Khi cache một `DashboardDto` chứa 200 sản phẩm, request chỉ dùng 12 sản phẩm nhưng L1 giữ toàn bộ graph. Heap residency có thể cao; việc tạo một graph mới khi refresh gây allocation và GC.

### Nhiều object nhỏ

Nếu cache từng `ProductDto`:

- Các request chỉ chạm một số key và tránh giữ cả dashboard nếu không có nhu cầu.
- Nhưng mỗi entry có key/reference/node/metadata của Caffeine.
- Việc đọc 12 object cùng lúc cần 12 lookup cục bộ; overhead trong JVM có thể thấp hơn một network RTT, nhưng không phải luôn bằng 0.
- Khi nhiều entry nhỏ cùng expire/evict, miss cascade có thể tạo tải Redis hoặc DB.

### Admission, maximumSize và maximumWeight

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Cache;

Cache<String, byte[]> smallCache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, byte[] value) -> {
        // Ước lượng minh họa: chưa phản ánh chính xác JVM heap.
        long estimated = 128L + key.length() * 2L + value.length;
        return Math.toIntExact(estimated);
    })
    .recordStats()
    .build();
```

**Quan trọng:**

- `maximumWeight` giới hạn theo weight do app gán, **không cam kết tổng heap thực**.
- `key.length()*2` chỉ là giả định biểu diễn/chi phí sơ bộ, không phải kích thước String thực trên mọi JDK.
- `Math.toIntExact` ném exception nếu weight vượt range `int`. Production nên từ chối entry quá lớn trước khi cache.
- Weight không tự thay đổi nếu mảng mutable bị sửa sau put; nên dùng immutable/copy.
- Caffeine có overhead riêng; đo JOL/heap delta, GC pause và allocation với workload đại diện.

Đừng chọn “một blob lớn” chỉ vì số entry ít, cũng đừng chọn “hàng triệu entry nhỏ” nếu metadata làm footprint vượt ngân sách.

## 15. Spring Cache: annotation không tự batch nhiều key

Trong Spring Cache:

```java
@Cacheable(cacheNames = "product-details",
           key = "#tenantId + ':' + #productId")
public ProductDto getProduct(String tenantId, String productId) {
    return repository.find(tenantId, productId);
}
```

Nếu một service gọi `getProduct` 12 lần theo thứ tự và mỗi lần đi qua proxy cache, có thể là 12 cache lookups độc lập. Spring Cache abstraction **không mặc nhiên gộp** chúng thành một Redis MGET. Hành vi thực phụ thuộc CacheManager/provider và cách code tổ chức.

Với yêu cầu batch, nên có một phương thức rõ nghĩa:

```java
public Map<ProductKey, ProductDto> getProducts(
        String tenantId, List<String> productIds) {
    // 1. Truy vấn những key hợp lệ từ local cache.
    // 2. Gom những key local miss.
    // 3. Redis MGET/pipeline có giới hạn theo driver/topology.
    // 4. Gom key tiếp tục miss để gọi DB batch API.
    // 5. Populate cache theo key/revision/TTL, trả đúng thứ tự.
    throw new UnsupportedOperationException("Pseudocode");
}
```

Ví dụ trên diễn đạt **hợp đồng batch** chứ không phải implementation production. Cần xử lý duplicate IDs, input ordering, not-found, per-item errors, tenant scope và security.

### Một bẫy về @Cacheable

Self-invocation như `this.getProduct(...)` trong cùng bean có thể không chạy qua Spring proxy, dẫn đến số lời gọi nguồn khác dự kiến. Khi benchmark batch logic, phải kiểm tra đường gọi thực và instrumentation, không chỉ đọc annotation.

### CompositeCacheManager

Ghép Caffeine và Redis manager vào `CompositeCacheManager` không tự tạo cơ chế L1 miss→Redis L2 hit→populate L1. Với multi-level caching, cần một read coordinator/custom cache adapter đã được kiểm thử cho từng nhánh.

## 16. Độ trễ network không phải toàn bộ câu chuyện

Một phép benchmark chỉ đo Redis `PING` hoặc lệnh `GET` với payload 16 B không đủ quyết định trường hợp đọc blob 2 MiB.

Những chi phí khác:

- TLS và kết nối, connection pool contention.
- Redis server CPU tạo response; một value lớn tốn network và buffer.
- Serialization và deserialization (JSON/Binary).
- Compression/decompression và cấp phát buffer tạm.
- GC pause khi decode nhiều object.
- Cross-zone traffic giữa API và Redis.
- Fan-out tới nhiều shard của Redis Cluster.
- Request queuing khi hot key/slot tranh chấp tài nguyên.
- Downstream transformation/validation các trường thực sự dùng.
- DB batch query hoặc N+1 query khi cả cache miss.

**Mô hình p99:** một request phải chờ cả 12 kết quả có latency tổng phụ thuộc **max latency** của các tác vụ song song. Nếu xác suất một tác vụ chậm là p, xác suất có ít nhất một tác vụ chậm trong 12 tác vụ độc lập là:

\[
1-(1-p)^{12}
\]

Với `p=1%`, kết quả gần **11,36%**. Đây chỉ là minh họa thống kê độc lập; các truy vấn thực thường có **correlated latency**, và network/pool contention làm tail khác. Fan-out có thể khuếch đại xác suất gặp một shard chậm, dù mean latency từng GET nhỏ.

## 17. Đọc song song: không phải cứ tăng concurrency là nhanh

Gửi 100 GET đồng thời thay vì tuần tự có thể giảm wall-clock latency khi đủ capacity, nhưng concurrency quá lớn tạo:

- Queue trong Redis client và network connection.
- Nhiều object/result tồn tại cùng lúc trên heap.
- Hot shard/single Redis event loop tăng tải xử lý.
- Khuếch đại số read khi cache miss xuống DB.
- Khó hủy các tác vụ còn chạy khi request hết deadline.

**Một mô hình điều tiết:**

```text
API request cần 120 sản phẩm
       |
       +-- validate, chuẩn hóa, loại ID trùng
       +-- local Caffeine bulk lookup
       +-- chia phần miss thành batch kích thước hữu hạn
       +-- Redis multi-get / pipeline theo topology
       +-- DB batch query chỉ cho phần còn thiếu
       +-- publish kết quả có version guard
       +-- dựng response theo thứ tự gốc
```

Hãy giới hạn **batch size** và **số batch chạy đồng thời**. Ví dụ chia 120 key thành batch 20 không đồng nghĩa nhất định 6 round-trip, vì driver, Redis Cluster và các tầng còn chi phí riêng. Đo physical Redis commands và số shard bị gọi.

## 18. Một blob lớn đôi khi tốt hơn batch: tính nhất quán snapshot

Giả sử API trả quy tắc tính phí gồm:

```text
rule:shipping:base
rule:shipping:zone
rule:shipping:discount
rule:shipping:tax
```

Nếu từng key được refresh độc lập, một request có thể nhận:

- Base fee revision 12.
- Zone fee revision 13.
- Discount revision 12.
- Tax revision 13.

Phép tính kết quả có thể **không tương ứng bất kỳ bộ quy tắc nào đã từng được publish**.

Một blob immutable:

```text
shipping-rules:tenant42:rulesVersion-13
```

chứa toàn bộ ruleset cùng version giúp một read có thể lấy một snapshot tương thích. Nhưng reader phải chọn đúng `currentRulesVersion` đáng tin cậy; blob version 12 vẫn có thể tồn tại và được hit.

### Giữ dữ liệu nhỏ nhưng cùng generation

Nếu phải lưu từng key để đọc chọn lọc, có thể:

1. Đưa `rulesVersion` hoặc `generation` vào mỗi cache key.
2. Dựng các entry của version mới trước.
3. Công bố pointer current generation bằng thao tác được quản trị phù hợp.
4. Reader chốt một generation trong suốt một request và chỉ đọc entry thuộc generation đó.
5. Nếu thiếu entry hoặc có revision mismatch, đọc nguồn/snapshot có thẩm quyền hoặc xử lý lỗi.

**Không mặc định MGET là transaction snapshot của toàn bộ DB.** MGET trả các giá trị Redis đang có theo trạng thái ở thời điểm command được xử lý, nhưng chúng có thể đã được populate từ những revision nguồn khác nhau. Nó không làm các field trở thành cùng một source snapshot.

## 19. TTL, invalidation và độ hạt của cập nhật

Độ hạt lưu trữ quyết định phạm vi invalidation:

| Kiến trúc | Một product đổi tên | Hệ quả |
| --- | --- | --- |
| Một blob danh mục | Invalidate hoặc rebuild cả blob | Miss lớn, serialize nhiều dữ liệu, có thể stampede |
| Một key mỗi product | Invalidate đúng product key | Ít byte/công việc hơn, nhưng list/search cache vẫn cần xử lý |
| Redis hash một danh mục | HSET một field hoặc rebuild cấu trúc | Key-level expiry/consistency cần thiết kế |
| Snapshot versioned | Publish generation mới rồi chuyển pointer | Tránh đọc pha trộn nếu chọn generation đúng, tốn bộ nhớ hai version |
| Hybrid summary + detail | Invalidate summary/detail bị ảnh hưởng | Cần dependency map rõ |

**Một thay đổi nguồn có thể ảnh hưởng nhiều key dẫn xuất.** Tách product key không tự làm danh sách tìm kiếm, aggregation hay recommendation đúng nếu những key này phụ thuộc vào product.

### TTL không tự bảo đảm dữ liệu mới nhất

Nếu value có TTL 60 giây nhưng DB commit revision mới ngay sau khi cache load, request vẫn có thể đọc bản cũ gần 60 giây hoặc lâu hơn nếu multi-tier cấp lại TTL. Với dữ liệu yêu cầu bounded staleness/read-your-writes, cần event invalidation, revision/generation hoặc bypass/read validation.

### Nhiều key có thể hết hạn đồng thời

Một batch tạo 10.000 entry nhỏ với cùng TTL có thể gây **cache avalanche** khi nhiều key đến hạn gần nhau. TTL jitter, refresh-ahead, single-flight theo key và global source load budget có thể giảm đỉnh; nhưng với update nguồn cần đúng đắn, không được kéo dài TTL bất chấp policy chỉ để giữ hit rate.

## 20. Một lần đọc lớn có thể là một lần miss rất đắt

Khi blob lớn bị eviction hoặc invalidation, request có thể cần:

1. Chạy nhiều truy vấn DB.
2. Xây dựng hàng trăm entity/aggregate.
3. Serialize hàng MiB.
4. Ghi toàn bộ vào Redis.
5. Truyền lại toàn bộ value cho caller.
6. Nạp vào Caffeine L1 ở các instance khác.

Nếu nhiều request cùng miss blob, chi phí rebuild có thể tạo **hot-key stampede**. Nếu nhiều blob lớn cùng hết hạn, có thể thành avalanche.

Với thiết kế chia nhỏ, chỉ một số entry cần load lại; nhưng hàng nghìn key miss khác nhau cũng cần **global DB QPS budget**. Chia nhỏ không tự loại bỏ stampede.

### Quy tắc bảo vệ

- Single-flight per key trong JVM, và phối hợp phân tán nếu thực sự cần.
- Giới hạn số source loads đang chạy, số batch và tổng QPS.
- Timeout/retry với backoff và jitter, không retry tất cả đồng thời.
- Bounded queue và load shedding khi nguồn vượt năng lực.
- Chỉ trả stale trong giới hạn nghiệp vụ cho phép.
- Version-aware populate để loader cũ không ghi đè dữ liệu mới.

Đối với cache quyết định giao dịch, không dùng stale giá/tồn kho/hạn mức chỉ để bảo vệ nguồn; đọc có thẩm quyền hoặc trả lỗi rõ ràng.

## 21. Nhiều key nhỏ có thể tạo N+1 tại nguồn

Không chỉ cần tối ưu truy cập Redis. Khi L1 và L2 miss, một API lấy 50 sản phẩm có thể vô tình chạy:

```text
SELECT * FROM product WHERE id = p1
SELECT * FROM product WHERE id = p2
...
SELECT * FROM product WHERE id = p50
```

Năm mươi query tuần tự có thể đắt hơn một query batch:

```sql
SELECT product_id, name, price, revision
FROM products
WHERE tenant_id = :tenant_id
  AND product_id = ANY(:product_ids);
```

Câu SQL chỉ minh họa cách bind mảng PostgreSQL; kiểu và driver cần cấu hình đúng. Query batch có thể giảm round-trip DB, nhưng cần:

- Cẩn trọng với batch quá lớn, cardinality và execution plan.
- Giữ thứ tự output theo ID đầu vào, không mặc định DB trả đúng thứ tự.
- Xử lý ID không tồn tại và duplicate input.
- Không làm rò dữ liệu giữa tenant.
- Đọc từ nguồn đạt revision tối thiểu nếu có read-your-writes.
- Giới hạn tải khi nhiều request cùng cache miss.

**Tối ưu end-to-end:** nếu Redis MGET tiết kiệm 10 ms nhưng DB fallback tạo 50 query và gây p99 800 ms, cần cải thiện đường miss trước khi kết luận chiến lược đúng.

## 22. Compression và partial decoding

Nén một blob có thể giảm byte truyền, nhưng sẽ thêm:

- CPU nén khi cập nhật cache.
- CPU giải nén mỗi lần đọc.
- Bộ nhớ buffer tạm.
- Độ trễ để có thể truy cập một field nằm trong blob.

Nếu một blob 1,5 MiB nén còn 200 KiB, nó có thể cạnh tranh tốt với batch 96 KiB. Nhưng kết quả phụ thuộc **dữ liệu thật**, tốc độ nén/giải nén, cache hit rate và số field được dùng.

### Binary serialization

Protobuf/MessagePack hoặc định dạng tự thiết kế có thể giảm overhead tên field/JSON, nhưng:

- Schema evolution cần kiểm soát.
- Một số decoder vẫn deserialize toàn bộ object.
- Partial access/zero-copy không tự có nếu thư viện không hỗ trợ.
- Payload nhạy cảm phải được bảo vệ; binary format không phải encryption.

**Tối ưu đúng:** benchmark tổng `network transfer + decode + GC + object mapping`, không chỉ so kích thước nén trên disk.

## 23. Chi phí tài nguyên: tiền không chỉ nằm ở Redis RAM

Một quyết định đọc lớn/nhỏ có thể ảnh hưởng các nhóm chi phí:

| Nhóm | Một blob lớn | Nhiều entry nhỏ |
| --- | --- | --- |
| **Redis memory** | Ít metadata per-key, payload có thể chứa phần không dùng | Nhiều key/metadata, nhưng chỉ giữ nhóm cần thiết |
| **Network traffic** | Truyền toàn blob trên mỗi L2 hit | Truyền subset, thêm headers/command |
| **Redis CPU/ops** | Ít lookup, response lớn | Nhiều lookup, có thể batch/pipeline |
| **App CPU/GC** | Decode/copy large object | Decode nhiều object nhỏ, allocation per-entry |
| **DB read QPS** | Miss blob có thể cần build lớn | Miss chọn lọc; có nguy cơ N+1 |
| **DB write/cache refresh** | Update nhỏ có thể rebuild blob | Update/invalidate từng key, hoặc fan-out dependency |
| **Replication/backup** | Cập nhật blob lớn tạo traffic lớn | Nhiều thao tác nhỏ nhưng byte thay đổi có thể ít |
| **Observability** | Ít key nhưng khó biết field hot | Nhiều key/tag, nguy cơ metric cardinality |
| **Complexity** | Đơn giản lookup, phức tạp partial update | Phức tạp batch/consistency, đơn giản invalidation đơn vị |
| **Availability** | Một hot blob bị miss có thể là nút thắt | Nhiều key cùng miss có thể là avalanche |

Tùy hạ tầng cloud, network egress, Redis nodes, storage, CPU hoặc số command có thể ảnh hưởng hóa đơn theo những cách khác nhau. **Không áp một bảng giá cố định giả định** cho mọi provider; lấy đúng đơn giá/điều khoản của môi trường triển khai.

### Mô hình chi phí một tháng

\[
C_{\text{total}} \approx
C_{\text{cache RAM}}+
C_{\text{cache CPU}}+
C_{\text{network}}+
C_{\text{DB}}+
C_{\text{app CPU/GC}}+
C_{\text{operations}}
\]

Không nên gán mọi khoản thành con số tiền trước khi có dữ liệu định giá. Nhưng có thể đo các **đơn vị kỹ thuật**: GiB-hour, CPU-seconds, MiB truyền, Redis commands/s, DB queries/s và số instance.

## 24. Ví dụ tính băng thông theo traffic

Giả sử **1.000 Redis L2 hits/s**, và so sánh:

- Một blob lớn cần đọc: **1 MiB/hit**.
- Bản chia nhỏ chỉ lấy tổng: **80 KiB/hit**.
- Giả định các request đều trả payload đầy đủ, không nén, không L1 hit, không protocol overhead.

Tốc độ truyền dữ liệu từ Redis:

\[
B_{\text{large}}=1000\times1\ \text{MiB/s}
=1000\ \text{MiB/s}
\]

\[
B_{\text{small}}=1000\times80\ \text{KiB/s}
=78{,}125\ \text{MiB/s}
\]

Tỷ lệ byte:

\[
\frac{1024\text{ KiB}}{80\text{ KiB}}=12{,}8
\]

Trong một giờ liên tục:

- Blob: 1000 MiB/s × 3600 ≈ **3,43 TiB**.
- Chia nhỏ: 78,125 MiB/s × 3600 ≈ **0,268 TiB**.

Đây là lượng **payload chiều Redis → service**, không phải traffic HTTP tới người dùng hay tổng network bill. Thêm headers, replica, TLS, retries và truyền giữa zone có thể làm kết quả khác.

### Nếu 90% request hit Caffeine L1?

Số lần đọc Redis thực có thể thấp hơn nhiều. Ví dụ 1.000 API requests/s nhưng 90% dừng ở L1 thì chỉ khoảng 100 request/s đi L2, nếu không có các lời gọi Redis bổ sung. Traffic tiết kiệm sẽ khác đáng kể.

**Do đó khi tính tiền, đo đúng cache-layer hit rates.** Không lấy tổng API request count nhân payload Redis khi phần lớn request không hề gọi Redis.

## 25. Hybrid pattern: summary + detail + optional fields

Một thiết kế thường thực dụng hơn hai cực đoan:

```text
product-summary:{tenantId}:{productId}:v3
product-detail:{tenantId}:{productId}:v3
product-inventory:{tenantId}:{productId}:v5
product-price:{tenantId}:{productId}:rules-v8
```

API danh sách chỉ đọc summary. API detail đọc summary + detail; bước chốt đơn xác minh giá/tồn kho từ nguồn có thẩm quyền hoặc snapshot phù hợp.

### Ưu điểm

- Không trả cả ảnh/mô tả dài khi chỉ cần ID, tên và thumbnail.
- Có thể đặt TTL/invalidation khác cho summary, detail, inventory.
- Batch nhiều summary key để giảm round-trip.
- Hotness được phân biệt, giúp L1 giữ đúng nhóm.

### Rủi ro

- Một update tên sản phẩm có thể ảnh hưởng summary và detail, cần invalidation cả hai.
- Summary revision 10 và detail revision 11 có thể tạo hiển thị không nhất quán nếu không có hợp đồng version.
- Key cardinality tăng, cần memory budgeting và eviction phù hợp.
- Nếu ghép 50 summary trong một API, vẫn cần giới hạn batch và DB fallback.

Một **materialized view/projection** có version rõ đôi khi là lựa chọn tốt hơn nhiều key nhỏ tùy ý.

## 26. Lựa chọn độ hạt không thay thế thiết kế cache key

Dù chọn blob hay từng item, key phải chứa các yếu tố ảnh hưởng kết quả:

```text
catalog:v4:{tenantId}:{locale}:{sort}:{filterDigest}
product:v3:{tenantId}:{productId}:{locale}
```

Sai key có thể dẫn tới trả dữ liệu tenant khác, sai locale hoặc sai permission. Đây là lỗi correctness/security, không được sửa bằng TTL ngắn hoặc batch logic.

Khi dùng hash digest để rút ngắn key, phải canonicalize input, giữ đủ entropy và kiểm tra phạm vi tenant/version. Không đưa thông tin nhạy cảm vào key/log nếu không cần.

**Một read lớn đúng tên key vẫn có thể chứa các thành phần stale bên trong.** Nếu các field thay đổi độc lập, metadata `revision` cần thể hiện được đúng hợp đồng của cả payload. Không gắn một revision tùy ý rồi coi mọi trường có chung nguồn/snapshot.

## 27. TTL, invalidation, outbox và phiên bản trong chiến lược đọc

Chọn granularity cần gắn với cách dữ liệu thay đổi:

1. **Một blob lớn:** invalidation theo một sự kiện có thể loại cả blob, tạo đợt rebuild lớn. Hợp lý nếu toàn bộ dữ liệu được publish theo một snapshot.
2. **Nhiều key nhỏ:** event phải tính đúng danh sách key bị ảnh hưởng. Có thể xóa chính xác, nhưng event fan-out và xử lý sai thứ tự tăng.
3. **Versioned snapshot:** reader dùng version pointer đủ tin cậy; các entry bất biến theo version có thể được đọc nhiều mà không cần refresh trong cùng generation.
4. **Negative caching:** cần phân biệt NOT_FOUND với cache miss và lỗi nguồn; khi CREATE phải invalidate negative entry đúng tầng.
5. **Read-after-write:** client mới ghi phải có min revision hoặc đọc nguồn phù hợp, không trông chờ một TTL.

Transactional outbox có thể lưu **ý định phát event cùng DB commit** để tránh mất invalidation, nhưng delivery/consumer vẫn có thể chậm, trùng hoặc đảo thứ tự. Cần retry idempotent và version-aware populate.

**Race quan trọng:** loader A đọc revision 10, writer B commit revision 11 và invalidate, sau đó A hoàn tất muộn rồi put revision 10 với TTL mới. Điều này xảy ra ở cả blob và key nhỏ. Không chữa bằng batch hoặc compression; cần fencing/generation/source revision đủ tin cậy ở đường populate.

## 28. Benchmark đúng: bốn phương án cần so trên cùng dữ liệu

Ít nhất so sánh:

1. **GET một blob lớn**.
2. **N GET nhỏ tuần tự**.
3. **GET nhỏ theo batch/pipeline**, có giới hạn kích thước.
4. **Hybrid/projection**, chỉ lưu trường nhóm thường được đọc.

Nếu nghiệp vụ có nhóm field thay đổi độc lập, thêm scenario update/invalidation/refresh, không chỉ benchmark đọc trong cache nóng.

### Dữ liệu test

Tập dữ liệu cần phản ánh:

- Phân bố kích thước payload p50/p95/p99, không chỉ một object nhỏ.
- Hot/cold keys, tenant skew và duplicate ID.
- Tỷ lệ request lấy 1, 5, 12, 100 hay toàn bộ field.
- Cache hit/miss thực ở L1/L2 và source.
- Tỷ lệ write/update/delete và sự kiện invalidation.
- TTL, eviction, version rollout và source load cost.
- Số instance, Redis Cluster nodes, network RTT và topology theo zone.

### Công cụ đo gợi ý

- Redis: `INFO stats`, `INFO memory`, `MEMORY USAGE key`, command latency, network bytes, ops/s.
- Java: JMH cho microbenchmark serialize/decode có kiểm soát; JFR/JVM metrics cho allocation/GC; Micrometer/tracing cho end-to-end.
- Database: query count, execution time, connection pool và p95/p99.
- API: latencies, error rate, throughput và kết quả correctness/revision.

**JMH không thay thế load test**: microbenchmark encode/decode không mô phỏng network contention, Redis Cluster redirects, cache miss hoặc DB overload. Nên kết hợp ba cấp: microbenchmark, integration benchmark và end-to-end workload.

## 29. Ma trận đo và tiêu chí nghiệm thu

| Chỉ số | Vì sao cần |
| --- | --- |
| API p50/p95/p99 | Người dùng chịu độ trễ toàn tuyến |
| Redis GET/MGET/pipeline latency | Lợi ích batching ở đúng tầng |
| Physical round-trip count | Xác nhận giả định network của batch |
| Bytes/s Redis→app | Đọc dư và network cost |
| Redis commands/s, CPU | Chi phí nhiều lookup so với một lookup lớn |
| JVM allocation rate, GC pause | Chi phí decode và object graph |
| L1/L2 hit rate có điều kiện | Biết bao nhiêu request thật sự vào Redis |
| Cache evictions, memory per entry | Footprint và capacity |
| Source DB QPS và query duration | Tải khi miss hoặc rebuild |
| Cache fill/refresh bytes per second | Chi phí ghi và tái nạp |
| Stale-served và revision mismatch | Độ mới, correctness |
| Batch size p95/p99 | Phát hiện request gom quá nhiều key |
| Timeout/retry/load rejected | Bảo vệ khi một phương án quá tải |
| Network/CPU price units | Quy đổi chi phí theo provider thực |

### Tránh benchmark sai kết luận

- Chạy test với cache luôn hit 100% rồi áp kết quả cho workload nhiều miss.
- Dùng p50 payload để đại diện cho dữ liệu có đuôi object lớn.
- So N GET tuần tự với một blob rồi bỏ qua batch/pipeline.
- Đo localhost Redis khi production ở zone khác hoặc nhiều shard.
- Gộp mean latency và p99 thành một chỉ số “nhanh”.
- Không kiểm soát warm-up JIT, GC, connection reuse và cache warmness.
- Chỉ đo read latency, bỏ qua write/invalidation/refresh cost.
- Dùng một phép thử ngắn thiếu load peak và không ghi test environment.

## 30. Bảng quyết định theo workload

| Dữ liệu/workload | Phương án nên thử đầu tiên | Lý do |
| --- | --- | --- |
| Quy tắc bất biến được dùng nguyên khối | Blob/versioned snapshot | Ít request, cùng revision |
| API chỉ cần 5–10% của một payload lớn | Key nhỏ + batch/projection | Giảm byte truyền và decode |
| 100 field nhỏ, cùng TTL, thay đổi cùng nhau | Redis hash hoặc blob nhỏ | Giảm overhead per-key |
| Nhiều field thay đổi độc lập | Key nhỏ hoặc nhóm field | Invalidate/refresh chính xác |
| UI list cần summary, detail dùng riêng | Hybrid summary + detail | Tối ưu cho các access pattern khác nhau |
| Hot key vài KiB, rất nhiều lượt đọc | Caffeine L1 + Redis L2 | Tránh network Redis lặp lại |
| Nhiều key trên nhiều Redis shards | Bounded fan-out qua cluster client | Tránh CROSSSLOT/latency burst |
| Dữ liệu cần snapshot nhất quán giữa field | Versioned blob hoặc generation-key | Tránh phối hợp nhiều revision |
| Dataset lớn, long-tail, TTL ngắn | Chia nhóm và admission | Tránh giữ blob/entry ít đọc lại |
| Dữ liệu quyết định giao dịch | Authoritative read/validation | Cache không được là bằng chứng cuối |

Bảng chỉ là **hướng bắt đầu để thử nghiệm**, không phải công thức tối ưu cố định. Độ lớn payload, network RTT, serializer, topology và yêu cầu nhất quán có thể đảo chiều lựa chọn.

## 31. Tình huống triển khai: trang danh mục đa tenant

Một hệ thống gồm:

- 12 replica Spring Boot, mỗi replica có Caffeine L1.
- Redis Cluster L2 dùng chung.
- Database chứa sản phẩm và tồn kho.
- Một trang hiển thị 20 sản phẩm, nhưng một bản catalog blob chứa 500 sản phẩm.
- Mỗi product summary trung bình 4 KiB serialized.
- Blob catalog đầy đủ có kích thước xấp xỉ 2.000 KiB trước compression, chưa tính metadata.
- Redis hit rate trong những request miss L1 là 90%.
- Danh mục thay đổi ít, nhưng giá và tồn kho cập nhật thường xuyên.
- Yêu cầu p95 API dưới 100 ms; bước chốt đơn phải xác minh giá/tồn kho đúng version.

### Thiết kế A: một blob catalog

```text
GET catalog:v3:t42:category17
-> khoảng 2.000 KiB
-> decode toàn bộ
-> lấy 20 sản phẩm = khoảng 80 KiB
```

Read amplification payload ≈ 2.000/80 = **25 lần**. Khi một sản phẩm thay đổi, invalidation có thể làm rebuild cả blob.

### Thiết kế B: 20 product summary key

```text
20 summary keys x 4 KiB
-> 80 KiB
-> batch/pipeline theo Redis Cluster
```

Nếu các key phân bố khác slot, read coordinator hoặc driver cluster-aware phải chia nhóm theo shard. Redis sẽ xử lý nhiều entry và mỗi entry thêm metadata. Khi một sản phẩm đổi mô tả, có thể invalidate chính xác summary key của nó; danh sách ID/ordering cũng có thể là một key riêng cần cập nhật.

### Thiết kế C: hybrid

```text
category-index:v3:t42:category17
  -> ordered list of product IDs + indexVersion

product-summary:v3:t42:p17
product-summary:v3:t42:p18
...
product-price:{rulesVersion}:t42:p17
```

Read path:

1. L1 lấy category index và summary hot key.
2. Những summary còn thiếu được gom đọc Redis.
3. Phần vẫn miss được DB batch-load có source budget.
4. Dữ liệu trả phải nhất quán theo index/product generation nếu nghiệp vụ yêu cầu.
5. Caffeine chỉ giữ nhóm hot và payload đúng mức.
6. Giá/tồn kho khi chốt đơn không dựa vào bản hiển thị.

**Đề xuất thử nghiệm:** so A/B/C trên traffic thật, đo p95/p99, byte Redis, CPU/GC, số rebuild sau write, DB QPS và source staleness. Không chốt C chỉ vì nghe có vẻ linh hoạt: nếu 99% request luôn đọc toàn bộ catalog và CPU decode rất rẻ, A có thể thắng về độ đơn giản và hiệu năng.

## 32. Bài thực hành tính điểm hòa vốn

Giả sử bạn được giao thiết kế cache cho một API trả một nhóm dữ liệu:

- Có 30 field, mỗi field trung bình 6 KiB serialized.
- Mỗi request chỉ cần 5 field.
- Nếu cache theo blob, kích thước payload khoảng 180 KiB.
- Nếu cache theo field, cần 5 GET × 6 KiB = 30 KiB.
- Redis RTT giả định 1,5 ms.
- Throughput hiệu dụng giả định 30 MiB/s.
- Bỏ qua CPU/queue/protocol trong phép tính cơ bản.
- Có thể thực hiện một MGET hợp lệ hoặc pipeline với hiệu quả gần một round-trip theo cấu hình test.
- Nguồn cập nhật mỗi giờ một trường; phần lớn field khác gần như bất biến.

### Câu hỏi

1. Tính network latency lý thuyết cho một GET blob 180 KiB.
2. Tính network latency cho 5 GET nhỏ tuần tự.
3. Tính network latency cho 5 field theo batch một round-trip lý tưởng.
4. Read amplification byte của blob so với payload request thực cần là bao nhiêu?
5. Nếu mọi field cùng TTL và đọc cùng snapshot, blob có ưu điểm gì?
6. Nếu một field thay đổi hằng giờ, granularity nhỏ giảm chi phí update/refresh như thế nào?
7. MGET có thể dùng với năm Redis key thuộc các hash slot khác nhau trên Redis Cluster không?
8. Vì sao cùng 30 KiB payload chưa đủ kết luận tổng latency batch là nhỏ nhất?
9. Bạn cần đo những metric nào nếu 90% API request hit Caffeine L1?
10. Điều gì cần bổ sung khi request phải đảm bảo cả năm field thuộc một source revision?

### Gợi ý đáp án

**1. Một blob:**

\[
T_L\approx1{,}5+
\frac{180/1024}{30}\times1000
=1{,}5+5{,}859375
\approx7{,}36\ \text{ms}
\]

**2. Năm GET tuần tự:**

\[
T_S\approx5\times1{,}5+
\frac{30/1024}{30}\times1000
=7{,}5+0{,}97656
\approx8{,}48\ \text{ms}
\]

**3. Batch lý tưởng:**

\[
T_B\approx1{,}5+0{,}97656
\approx2{,}48\ \text{ms}
\]

**4. Read amplification:** `180/30 = 6` lần về byte payload.

**5. Blob snapshot:** nếu nó được dựng từ một snapshot nhất quán và publish nguyên khối, caller dễ lấy các field cùng version.

**6. Invalidation:** có thể sửa/loại một key nhỏ thay vì serialize cả blob 180 KiB, nhưng phải tính thêm số key và transaction/dependency logic.

**7. Redis Cluster:** không thể giả định một MGET server-side đọc các key cross-slot; driver có thể phân nhóm/fan-out, hoặc dùng bounded pipeline theo shard. Phải kiểm chứng driver/version.

**8. Chi phí khác:** server CPU per command, serialization, response buffer, queue/connection và tail latency của fan-out.

**9. L1 hit:** cần L1/L2 conditional hit rates, Redis traffic thực, heap/GC, eviction và API p95/p99. Nếu chỉ 10% request tới Redis, ảnh hưởng network có thể nhỏ hơn chi phí JVM hoặc miss DB.

**10. Nhất quán:** dùng versioned blob/generation-key hoặc source snapshot và một quy tắc đọc cùng revision; MGET hay pipeline đơn thuần không bảo đảm các field được nạp từ cùng source version.

## 33. Bài tập thiết kế mở rộng

Với hệ thống sản phẩm đa tenant, hãy thiết kế ba phương án và lập bảng so sánh:

- **Một key catalog lớn** gồm thông tin 500 sản phẩm.
- **Nhiều key product** lấy bằng batch theo trang 20 sản phẩm.
- **Hybrid** gồm category index, product summary, product detail và price riêng.

Cho mỗi phương án, ghi ít nhất:

1. Cache key format đầy đủ tenant/locale/version.
2. Byte trung bình/p95 được truyền khi API chỉ cần 20/500 sản phẩm.
3. Số Redis command/physical round-trips theo topology.
4. Redis memory và Caffeine heap footprint ước lượng.
5. Hành vi khi một sản phẩm được sửa, xóa hoặc tạo mới.
6. Bảo vệ khi 100 request cùng miss và khi 10.000 key cùng expire.
7. Cách bảo đảm một request không trộn dữ liệu sai version.
8. Chỉ số nghiệm thu: p95, p99, DB QPS, stale-served, memory và chi phí traffic.

Không cần một “đáp án duy nhất”. Mục tiêu là biết **tuyên bố giả định**, tìm ràng buộc thực và chọn bằng số đo có thể lặp lại.

## 34. Checklist trước khi chọn một lần đọc lớn hay nhiều lần đọc nhỏ

- [ ] Đã xác định tỷ lệ field/entity thực sự dùng trong từng request.
- [ ] Có phân bố payload bytes, không chỉ trung bình: p50/p95/p99.
- [ ] Đã phân biệt logical reads, Redis commands và network round-trips.
- [ ] Đã benchmark GET lớn, GET nhỏ tuần tự, batch/pipeline và hybrid.
- [ ] Đã tính thêm CPU/serialization/GC, không chỉ RTT và byte.
- [ ] Đã hiểu Redis MGET/HMGET/HGETALL cùng giới hạn hash slot.
- [ ] Batch size và fan-out concurrency được giới hạn; không tạo queue vô hạn.
- [ ] Đã cân nhắc Caffeine L1 và Redis L2 theo hit rate có điều kiện.
- [ ] Đã đo Redis memory/metadata và JVM object graph thực.
- [ ] Có phương án xử lý cold miss bằng DB batch-load, tránh N+1.
- [ ] TTL/invalidation phù hợp độ hạt và dependency của dữ liệu.
- [ ] Có version/generation để chống trộn snapshot và loader ghi lùi.
- [ ] Không cache kết quả permission/tenant sai phạm vi.
- [ ] Có single-flight cho cùng key và global source QPS budget cho nhiều key.
- [ ] Có chính sách stale/fail closed riêng cho dữ liệu nhạy cảm.
- [ ] Đã tính traffic/CPU/memory theo đơn vị có thể quy đổi chi phí thật.
- [ ] Có chỉ số p95/p99, DB QPS, byte Redis, cache hit, memory và stale age.
- [ ] Đã kiểm thử Redis timeout, event invalidation mất, replica lag và rollout schema.
- [ ] Quyết định được ghi cùng giả định và điều kiện sẽ đánh giá lại.

## Kết luận

**Một lần đọc lớn giảm số lệnh và round-trip, nhưng có thể gây read amplification, chi phí giải mã, memory pressure và invalidation quá rộng. Nhiều lần đọc nhỏ giúp truy xuất chọn lọc và cập nhật theo từng đơn vị, nhưng làm tăng key metadata, command count và rủi ro trộn phiên bản.** Batch, pipeline, Redis hash hoặc projection có thể kết hợp lợi thế của cả hai, miễn là được dùng đúng phạm vi Redis Cluster và đúng semantics của dữ liệu.

Trong DATA_CACHING, lựa chọn tốt phải dựa trên **access pattern thật, phân bố byte, RTT, serialization, Caffeine/Redis hit rate, nguồn khi miss, TTL/invalidation, tính nhất quán và chi phí vận hành**. Hãy đo cả đường nóng lẫn đường lỗi, thử nhiều mức batch/granularity, rồi chọn phương án giữ p95/p99 và tải nguồn trong ngân sách mà vẫn bảo đảm dữ liệu được trả đúng phiên bản, đúng tenant và đủ mới.
