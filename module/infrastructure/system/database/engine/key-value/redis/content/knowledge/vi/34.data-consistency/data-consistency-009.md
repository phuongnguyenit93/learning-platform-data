# Đối soát, xây lại cache và khôi phục sau mất dữ liệu

## 1. Mục tiêu và bối cảnh

Một hệ thống có thể dùng Redis để tăng tốc đọc dữ liệu sản phẩm, lưu phiên đăng nhập có TTL, tính bảng xếp hạng bằng Sorted Set hoặc xử lý công việc qua Streams. Sau sự cố Redis restart, mất toàn bộ node/volume, xóa nhầm key, đổi cấu trúc dữ liệu, cập nhật bản ứng dụng hoặc chậm sự kiện đồng bộ, người vận hành cần trả lời ba câu hỏi:

1. **Redis đang khác nguồn dữ liệu đáng tin cậy ở điểm nào?** Đây là bài toán *đối soát (reconciliation)*.
2. **Có thể tạo lại phần cache bị mất hoặc không còn đúng mà vẫn giữ dịch vụ hoạt động không?** Đây là bài toán *xây lại cache (rebuild/repopulation)*.
3. **Nếu dữ liệu thực sự không còn ở nơi nào khác, phục hồi được đến thời điểm nào và mất bao nhiêu?** Đây là bài toán *khôi phục sau mất dữ liệu (recovery)*.

Bài học thuộc chương **Nhất quán dữ liệu**, trong module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Nội dung sử dụng kiến thức về Redis String, Hash, Set, Sorted Set, Streams, TTL, persistence RDB/AOF, replication, Redis Cluster, cache-aside, Java client và giám sát. Điểm nhấn là kết nối tính đúng đắn của dữ liệu với quy trình vận hành có bằng chứng, thay vì chỉ chạy một lệnh làm đầy cache.

Sau bài, người học có thể:

- Phân loại dữ liệu Redis theo khả năng tái tạo, xác định nguồn sự thật, RPO, RTO và mức dữ liệu cũ được phép.
- Thiết kế phép đối soát phát hiện **thiếu key, sai giá trị, version cũ, TTL bất thường, key thừa, chỉ mục lệch và sai trạng thái Streams**.
- Chọn đối soát sampling, toàn bộ, theo sự kiện, theo bucket và theo bản chụp phù hợp khối lượng dữ liệu.
- Xây lại cache bằng batch, snapshot/CDC, version check, giới hạn tốc độ, nạp nóng (warmup) và chuyển thế hệ key (generation).
- Ngăn một reader hoặc event cũ ghi đè cache mới trong lúc rebuild.
- Phục hồi khi Redis mất dữ liệu bằng RDB/AOF, bản sao, backup và replay nguồn sự kiện khi có điều kiện; nhận diện giới hạn không thể phục hồi.
- Viết runbook kiểm tra, triển khai, xác minh, rollback và bàn giao cho hệ thống Java dùng Redis.

## 2. Trước tiên phải xác định Redis đang đóng vai trò gì

**Không phải mọi dữ liệu nằm trong Redis đều là cache.** Khả năng xây lại phụ thuộc vào việc tồn tại nguồn dữ liệu khác đáng tin hơn.

| Loại dữ liệu | Ví dụ Redis | Nguồn có thẩm quyền | Có thể xây lại? | Khi mất dữ liệu |
|---|---|---|---|---|
| Cache đọc (derived cache) | `product:{42}:detail`, `user:{9}:profile` | SQL/NoSQL primary, API gốc | Thường có | Xóa/đánh dấu phiên bản rồi nạp lại, tránh bão truy vấn DB |
| Chỉ mục/tổng hợp dẫn xuất | Set danh mục, Sorted Set top sản phẩm | DB + quy tắc tính toán có version | Có nếu đủ input | Recompute toàn phần hoặc incremental, kiểm tra tính đầy đủ |
| Negative cache | Marker `NOT_FOUND` có TTL | DB có semantics create/delete | Có | Không để marker cũ che dữ liệu mới |
| Cache cục bộ + Redis | JVM Caffeine/L1 + Redis/L2 | DB | Có nhưng nhiều tầng | Cần thay đổi/invalidate **tất cả** tầng có liên quan |
| Session/token | Session String/Hash, TTL | Tùy kiến trúc xác thực | Tùy | Có thể phải buộc đăng nhập lại; không giả vờ phục hồi session đã mất |
| Rate limit/counter | `INCR`, TTL, sliding window | Redis hoặc log sự kiện | Tùy | Không dựng lại số đếm nếu không có lịch sử đủ tin cậy |
| Streams/hàng đợi | `XADD`, consumer group, pending | Streams có thể là nguồn duy nhất | Tùy | Có thể mất message, ACK/pending và thứ tự; cần backup/replay nguồn ngoài |
| Dữ liệu Redis làm nguồn sự thật | Sorted Set/Hash không có DB tương ứng | Redis + persistence/backup | Không thể tự tái tạo từ DB | Phải restore đến điểm khôi phục có thật hoặc chấp nhận mất theo RPO |

Định nghĩa *nguồn sự thật (source of truth)* theo từng **đơn vị dữ liệu**, không theo công nghệ. Nếu `product:42` được tạo từ hàng SQL thì SQL là nguồn sự thật. Nếu một job chỉ từng được lưu qua `XADD` vào Redis Streams và không còn trong log hay outbox khác, Streams chính là nguồn có thẩm quyền đối với job đó.

Không được tùy tiện chạy “rebuild từ DB” cho mọi namespace Redis. Điều đó có thể xóa trạng thái consumer group, khiến rate limit bị reset, mất session còn hiệu lực hoặc che giấu sự cố mất message.

### 2.1. Những mục tiêu phải ghi trước sự cố

- **RTO (Recovery Time Objective)**: thời gian tối đa từ lúc dịch vụ bị ảnh hưởng đến khi phục vụ ổn định trở lại.
- **RPO (Recovery Point Objective)**: mức dữ liệu được phép mất, đo theo thời gian hoặc số bản ghi/sự kiện đã được xác nhận.
- **Staleness budget**: sau DB commit, cache được phép cũ tối đa bao lâu.
- **Coverage**: phần trăm đối tượng cần có sẵn trong cache, không nhất thiết 100% nếu cache-aside tự nạp.
- **Cache warmup SLO**: thời gian và khối lượng tải chấp nhận khi làm ấm các key phổ biến.
- **Độ tin cậy đối soát**: kiểm tra toàn bộ hay sampling; kết quả có thể khẳng định được điều gì.

Ví dụ, cache mô tả sản phẩm có thể chấp nhận miss và vài chục giây để làm ấm lại. Nhưng tồn kho và số tiền thanh toán phải được xác nhận tại hệ thống giao dịch có thẩm quyền: một cache vừa rebuild xong không phải bằng chứng đủ để xác nhận thanh toán.

## 3. Mô hình tham chiếu và trạng thái trước sự cố

Giả sử `catalog-api` (Spring Boot + Lettuce) dùng PostgreSQL làm DB chính và Redis Cluster làm cache, với bảng:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name TEXT NOT NULL,
    price NUMERIC(18, 2) NOT NULL,
    category_id BIGINT NOT NULL,
    active BOOLEAN NOT NULL,
    version BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
```

Ứng dụng có key:

| Key Redis | Kiểu | Nội dung | Nguồn đối soát |
|---|---|---|---|
| `product:{42}:detail` | Hash | `version`, `payload`, TTL 300 giây | `products.id=42` |
| `category:8:active-ids` | Set | ID sản phẩm active của category 8 | Truy vấn DB theo category/active |
| `category:8:top-sales` | Sorted Set | Member ID và score doanh số | Bảng/luồng tổng hợp có định nghĩa cửa sổ |
| `product:{42}:not-found` | String | Marker không tìm thấy, TTL 15 giây | Trạng thái tồn tại ở DB |
| `cache:product:active-generation` | String | Tên thế hệ dữ liệu hiện dùng | Runbook cutover/ứng dụng |
| `jobs:thumbnail` | Stream | Sự kiện tạo ảnh | Phải kiểm tra có nguồn replay ngoài Streams không |

Trong ví dụ, `product:detail` là bản sao dẫn xuất. Còn `jobs:thumbnail` chỉ có thể được tái tạo nếu hệ thống giữ event ở nơi khác; không suy từ dòng sản phẩm mà khôi phục được đầy đủ thứ tự message, trạng thái ACK hoặc pending.

### 3.1. Ba trạng thái khác nhau cần phân biệt

1. **Cache mất key nhưng DB đúng**: cache miss dự kiến, cần nạp lại có kiểm soát.
2. **Cache còn key nhưng chứa dữ liệu sai hoặc cũ**: phải xác minh version/giá trị và vô hiệu hóa có chọn lọc.
3. **Cả Redis và nguồn sự thật thiếu dữ liệu**: phải chuyển sang recovery, xác định backup hoặc replay log; không có đủ dữ liệu để “rebuild” đúng bằng tưởng tượng.

Với một key có TTL 60 giây, “không tồn tại ở Redis” có thể là **đúng theo chính sách cache**, không phải một sai lệch. Với một Stream được thiết kế phải giữ message 7 ngày, mất message chưa được xử lý có thể là sự cố nghiêm trọng ngay cả khi `XLEN` vẫn lớn.

## 4. Những nguyên nhân dẫn tới lệch dữ liệu

Có thể chia thành năm nhóm:

| Nhóm | Tình huống | Dấu hiệu thường gặp |
|---|---|---|
| Bỏ sót invalidation | DB commit nhưng `DEL` Redis timeout, process chết, outbox/CDC kẹt | Cache version thấp hơn DB; event backlog |
| Ghi ngược dữ liệu cũ | Reader cache miss đọc DB cũ, writer commit + DEL, reader SET sau | Redis nhận bản cũ dù invalidation đã chạy |
| Bất đồng bộ / lệch thứ tự | DB read replica lag; sự kiện update v2 đến sau v3 | Event out of order, version giảm nếu không có kiểm soát |
| Lỗi hạ tầng | Redis restart không persistence, disk lỗi, failover mất ghi chưa replica, mất AZ/volume | Key biến mất hàng loạt, RDB/AOF lỗi, replication lag |
| Lỗi logic/triển khai | Đổi schema/serializer, thay naming, sai TTL, bug `DEL` pattern, ghi nhầm shard | Deserialization lỗi, key thừa, tập chỉ mục không đồng bộ |

Một tình huống khác là **partial rebuild**: quá trình nạp lại bị dừng ở giữa nhưng dashboard chỉ nhìn tổng số key, khiến tưởng rằng đã phục hồi đầy đủ. Phải đo tiến độ theo phạm vi dữ liệu và watermark rõ ràng.

Một lỗi đáng chú ý là **split of responsibility**: backend Java A cập nhật Redis còn batch job B cập nhật DB trực tiếp, bypass quy trình invalidate. Đối soát định kỳ có thể phát hiện kết quả, nhưng cần sửa nguồn gây drift để tránh tái diễn.

## 5. Mức độ đối soát: tồn tại, version, nội dung, TTL và quan hệ

Một bản kiểm tra `EXISTS product:42` chỉ trả lời key có hay không. Nó **không chứng minh** cache khớp DB.

| Mức | Cần so sánh | Lưu ý |
|---|---|---|
| Presence | Key tồn tại/không tồn tại so với chính sách | TTL khiến thiếu key có thể hợp lệ |
| Version | `cache.version` so với `DB.version` | Version phải tăng theo quy tắc DB, không reset tùy tiện |
| Value | Field/JSON chuẩn hóa, business fields, hash/checksum | Tránh so byte-for-byte khi serialization thay đổi thứ tự field |
| TTL | TTL hiện tại, có expire đúng không, negative marker | TTL sắp hết hạn không nhất thiết là sai |
| Relationship | Set index chứa ID hợp lệ, Sorted Set score đúng, key cross-entity | Cần đối soát hai chiều, không chỉ tìm ID thiếu |
| Event/state | Stream entry, consumer group, pending/ACK, event version | Không phải cứ so số lượng entry là suy ra không mất job |
| Thời điểm | Snapshot/watermark DB và Redis state | Hệ thống đang ghi có thể tạo chênh lệch hợp lệ tạm thời |

### 5.1. Chuẩn hóa nội dung trước khi so sánh

Đối soát JSON nên chỉ kiểm các trường có ý nghĩa với cache contract, ví dụ `id, price, active, version`. Những trường như thời điểm serializer tạo payload, thứ tự field hoặc metadata tracing có thể khác mà không phải lỗi.

Với Sorted Set, score có thể là giá trị tính toán theo quy tắc nghiệp vụ; phải xác định **cửa sổ thời gian, cách làm tròn, phiên bản thuật toán** và dữ liệu nguồn. Với một phép tính gần đúng có chủ đích, chênh lệch score nhỏ có thể là hợp lệ theo tolerance được phê duyệt.

### 5.2. Version là bằng chứng có điều kiện

Version ở DB phải tăng trong **transaction cập nhật chính dữ liệu**. Nếu batch job sửa hàng mà không tăng version, cache có version bằng DB vẫn có thể chứa dữ liệu khác. Nếu object bị xóa rồi tạo lại với cùng ID và version bắt đầu lại từ 1, so sánh version đơn thuần dễ mắc lỗi ABA; cần generation, tombstone hoặc sequence tăng đơn điệu xuyên vòng đời ID.

Không nên dùng mỗi `updated_at` của máy ứng dụng làm version vì clock giữa các máy lệch hoặc update cùng độ phân giải thời gian. Số phiên bản DB/sequence và commit position của log là tín hiệu đáng tin hơn khi được thiết kế đúng.

## 6. Đối soát với hệ thống vẫn đang ghi

Một **full scan trên DB** và một **full scan trên Redis** thực hiện ở hai thời điểm khác nhau không tạo ra một ảnh chụp nhất quán tự động.

Ví dụ:

```text
10:00:00 DB có product 42 version 7
10:00:01 Job đối soát đọc DB -> v7
10:00:02 API commit DB -> v8, invalidate Redis
10:00:03 Job đối soát đọc Redis -> MISS
```

Không thể kết luận Redis sai chỉ vì so bản DB v7 ở 10:00:01 với Redis miss sau khi update. Phải xác định **hệ thống được phép thay đổi gì trong cửa sổ kiểm tra**.

Có ba cách:

1. **Sampling online**: đọc một tập ID nhỏ, so sánh version/value trong khoảng thời gian ngắn; chấp nhận false positive ngắn do concurrent write, xác minh lại sau delay.
2. **Snapshot có watermark**: cố định một ảnh DB phù hợp và kết hợp log thay đổi với điểm bắt đầu/offset rõ ràng; xét trạng thái cache tương ứng với watermark thay vì so thời điểm tùy ý.
3. **Quiesce hoặc maintenance window**: tạm dừng một lớp ghi/áp dụng sự kiện khi nghiệp vụ cho phép; kiểm tra toàn bộ trên trạng thái ổn định rồi mở lại.

Trong hệ thống lớn đang chạy liên tục, snapshot + CDC/outbox thường phù hợp hơn việc giữ DB transaction snapshot quá lâu hoặc cố “dừng toàn bộ” mà chưa có kế hoạch.

### 6.1. Đối soát theo sample

Lấy ngẫu nhiên hoặc phân tầng theo tenant/category/hot-key, với ưu tiên cho:

- Key có tỷ lệ hit cao hoặc gây hậu quả lớn nếu sai.
- Sản phẩm vừa cập nhật, vừa xóa, vừa tạo.
- Key đọc từ DB replica có replication lag.
- Key vừa trải qua Redis failover/eviction.
- Bản ghi có schema/serializer mới.

Quy trình: đọc DB primary hoặc snapshot được định nghĩa, lấy version → đọc Redis → phân loại lệch → kiểm chứng lại nếu có thể có writer đồng thời → phát metric/ticket. Mọi kết luận “sai” nên gắn ID đã được bảo vệ, version và timestamp của phép đối chiếu.

### 6.2. Đối soát theo toàn bộ / bucket

Khi cần kiểm tra hàng triệu khóa, có thể phân vùng theo range ID, tenant hoặc hash bucket. Với mỗi bucket, tính:

- Tổng số thực thể DB **đủ điều kiện cache** (không đồng nghĩa tổng key phải có vì cache-aside lười nạp).
- Số key Redis phát hiện, số key stale, số key thừa/không hợp lệ.
- Số lần parse payload lỗi, TTL không đúng quy tắc.
- Checksum/hash được chuẩn hóa nếu hai phía đang nhìn cùng tập đối tượng và watermark.

Một checksum tổng nhanh giúp phát hiện bucket nghi ngờ nhưng không chứng minh từng object đúng nếu có collision hoặc tập khóa khác nhau. Khi phát hiện khác biệt, **drill-down** đến ID cụ thể.

### 6.3. Không dùng Redis SCAN như một snapshot nguyên tử

Redis `SCAN` là phép duyệt tăng dần. Trong quá trình keyspace thay đổi, một key có thể xuất hiện nhiều lần; cũng có giới hạn về những gì được đảm bảo xuất hiện khi key được thêm/xóa đồng thời. `COUNT` là hint, không phải số lượng trả về chính xác. Không chạy `KEYS *` lên Redis production lớn để đối soát hàng loạt.

Ví dụ chỉ để khám phá một namespace trong môi trường được cấp quyền:

```bash
# Kết nối qua kênh TLS được bảo vệ, sử dụng danh tính chỉ đọc.
redis-cli -h redis-a.internal -p 6379 --tls \
  --cacert /etc/redis/tls/ca.crt --user audit_ro --askpass \
  --scan --pattern 'product:*'
```

Phép `--scan` của lệnh này chỉ duyệt keyspace trên endpoint đang kết nối. Trong Redis Cluster phải **duyệt từng master/shard** nếu muốn quan sát toàn bộ keyspace, xử lý duplicate, node migration/reshard và biến động giữa các lần quét. Không suy ra key toàn Cluster từ một node.

Đối soát chính xác ở quy mô lớn thường dùng nguồn danh sách ID của DB hoặc change log làm trục, rồi đọc các key Redis tương ứng với giới hạn concurrency; kết hợp xử lý riêng **orphan keys** bằng scan có kiểm soát.

## 7. Đối soát hai chiều: DB → Redis và Redis → DB

### 7.1. DB → Redis: cache miss hợp lệ hay dữ liệu cũ?

Với từng đối tượng DB:

1. Xác định có **bắt buộc** nằm trong Redis không. Nếu cache-aside thuần túy, thiếu key có thể bình thường.
2. Nếu key có, so version và những trường đã được chuẩn hóa.
3. Nếu cache có `version < DB.version`, ghi nhận stale. Nếu Redis báo `version > DB.version`, điều tra khả năng đọc DB replica chậm, rollback DB, nhầm nguồn version, sự kiện ghi sai.
4. Kiểm TTL theo từng loại cache. Key không TTL trong namespace yêu cầu TTL có thể là rò bộ nhớ/stale kéo dài.
5. Không tự sửa mọi sai lệch ngay trong job đọc nếu chưa có runbook, vì điều đó làm mất bằng chứng và có thể tạo thêm race.

### 7.2. Redis → DB: key thừa, entity đã xóa, chỉ mục hỏng

Với tập key Redis:

- ID trong Set đã bị xóa khỏi DB hoặc không còn thuộc category.
- Sorted Set giữ score cũ hoặc member không còn đủ điều kiện.
- Negative marker tồn tại khi DB đã tạo bản ghi.
- Value parse được nhưng schema version cũ.
- Key thuộc generation cũ đáng lẽ đã hết hạn.
- Key chứa thông tin từ tenant khác do naming thiếu tenant scope.

Khi key thừa do TTL chưa hết trong một namespace cho phép stale có hạn, đó có thể là tình huống được chấp nhận. Khi đã định nghĩa invalidate bắt buộc sau delete, orphan key có thể là vi phạm cần xử lý.

### 7.3. Bộ kết quả đối soát nên có mã nguyên nhân

Ví dụ enum:

```text
MATCH
EXPECTED_MISS
MISSING_REQUIRED
STALE_VERSION
VALUE_MISMATCH
TTL_POLICY_VIOLATION
ORPHAN_KEY
INDEX_MEMBERSHIP_MISMATCH
SERIALIZATION_ERROR
INDETERMINATE_DUE_TO_CONCURRENT_WRITE
SOURCE_UNAVAILABLE
```

Dùng `INDETERMINATE` khi có đồng thời khiến chưa thể kết luận, thay vì gắn sai lệch giả. Không gộp lỗi không đọc được DB và lỗi cache sai vào cùng một con số.

## 8. Lập kế hoạch xây lại cache an toàn

Trước khi nạp lại, phải biết chính xác:

| Câu hỏi | Hành động |
|---|---|
| Có cần xây lại toàn bộ không? | Đối soát để chọn key, namespace, partition hoặc generation lỗi |
| DB chịu được thêm bao nhiêu QPS? | Giới hạn batch/concurrency, đo p99 DB và bảo vệ nguồn sự thật |
| Cần warmup phần nào trước? | Dựa trên hot key, tenant trọng yếu, các API có SLO cao |
| Có writer/CDC đang cập nhật? | Định nghĩa version, watermark, nguyên tắc chống event cũ |
| Có đủ RAM/disk không? | Kiểm `maxmemory`, eviction, fragmentation, persistence rewrite |
| Cache key có TTL không? | Xác định TTL, jitter, negative TTL và cách loại generation cũ |
| Có nhiều lớp cache không? | Lập danh sách Redis, cache trong JVM, CDN và API gateway |
| Rebuild có phải bất biến nghiệp vụ? | Khóa quyền truy cập, không sửa DB trừ khi nghiệp vụ yêu cầu |
| Nếu chạy giữa chừng rồi crash? | Checkpoint cursor, idempotency, resume và cách hủy |
| Làm sao nghiệm thu? | SLO, sample checksum/version, Redis health, DB load và lỗi người dùng |

**Ưu tiên chạy sửa có chọn lọc** nếu chỉ một số ID lỗi. Full rebuild có thể tạo ra hàng triệu cache miss và flood DB trong khi phần lớn key hiện đúng.

### 8.1. Chi phí không nằm chỉ ở số key

Một product detail có thể 2 KiB nhưng đi kèm nhiều index và object con. Khi giữ hai generation song song, memory headroom phải tính **cả thế hệ cũ và mới**, fragmentation, AOF rewrite, replication buffer và quá trình snapshot.

Trong Redis Cluster, mỗi key được phân phối theo hash slot; một key có hash tag cố định cho **toàn bộ tập dữ liệu** có thể gây hot shard. Chỉ dùng hash tag theo entity khi cần nhóm các key của **một** entity ở cùng slot, không đặt mọi product vào cùng `{all-products}`.

### 8.2. Rebuild idempotent

Nếu worker crash sau khi ghi 40.000/100.000 ID, chạy lại không được gây trùng dữ liệu hoặc giảm version. Lưu checkpoint ở nơi đáng tin và có chính sách replay:

- Detail cache: `SET/HSET` có version check và TTL, chạy lại cùng version cho kết quả như nhau.
- Set index: `SADD` idempotent cho cùng member nhưng **không tự loại member cũ**; cần rebuild tập đầy đủ hoặc sự kiện remove tương ứng.
- Sorted Set: `ZADD` có thể cập nhật score nhưng phải xử lý member đã bị loại; cần xác định phiên tính toán/epoch.
- Streams: `XADD` lại **không idempotent** nếu ID mới tự sinh; replay cần event ID/dedup và semantics đã thiết kế.
- Counter: `INCR` lại tăng thêm, không idempotent; cần tính lại từ nguồn hoặc use case có dedup.

## 9. Xây lại theo hai cách: on-demand hoặc batch có kiểm soát

### 9.1. On-demand bằng cache-aside

Cách đơn giản cho cache dẫn xuất:

```text
Redis miss
    |
    v
DB primary / nguồn đáng tin -> payload + version
    |
    v
Populate cache (TTL, version check)
    |
    v
Trả response
```

Ưu điểm: chỉ nạp các key có người dùng yêu cầu; không cần scan toàn DB. Hạn chế: nếu hàng loạt key bị mất đồng thời, nhiều request cùng miss dễ gây **cache stampede**, tăng p99 API hoặc làm DB overload.

Nên có singleflight theo key, giới hạn concurrency, timeout/backpressure và fallback phù hợp. TTL jitter giúp các key không hết hạn cùng thời điểm; không ngăn hoàn toàn cache mất toàn bộ sau failover.

### 9.2. Batch warmup

Batch chủ động nạp một tập key dự kiến sẽ được truy cập:

1. Lấy danh sách ID từ DB theo keyset pagination, không quét vô hạn bằng `OFFSET` lớn.
2. Đọc payload và version có kiểm soát; giới hạn số worker và DB QPS.
3. Ghi Redis bằng pipeline có giới hạn kích thước, đặt TTL/jitter và xác minh kết quả; **pipeline không phải transaction xuyên DB/Redis**.
4. Checkpoint cursor/processed count và ghi lỗi theo từng ID để retry.
5. Tạm giảm tốc hoặc dừng khi DB latency, Redis memory, network hay error rate vượt ngưỡng.
6. Ưu tiên hot-key hoặc tenant quan trọng trước, sau đó mới nạp phần ít truy cập.

Truy vấn keyset ví dụ:

```sql
SELECT id, name, price, category_id, active, version
FROM products
WHERE id > :last_seen_id
ORDER BY id
LIMIT :batch_size;
```

Nếu DB tiếp tục có ghi hoặc insert, keyset theo ID **không tạo snapshot nhất quán**: dòng có ID thấp hơn cursor vừa được sửa sẽ không được đọc lại, dòng được tạo trong quá trình quét có thể có hoặc không nằm trong kết quả. Phải kết hợp watermark + replay những thay đổi trong lúc quét hoặc chọn nghĩa vụ eventual consistency có đo đạc.

Trên hệ thống lớn, truy vấn phục vụ warmup nên đọc từ nguồn chuyên dụng đủ khả năng phục vụ, song nguồn đó phải có yêu cầu độ mới rõ ràng. Nếu read replica chậm, bộ warmup có thể nạp bản cũ; version fence hoặc kiểm tra lại bằng primary cần được cân nhắc.

## 10. Chuyển thế hệ cache (generation) để tránh lộ trạng thái xây dở

Khi cần thay toàn bộ cách serialization, khóa hoặc chỉ mục, có thể xây một **shadow generation** trước khi người dùng đọc từ đó.

Ví dụ:

```text
Generation đang phục vụ: gen17
    product:gen17:{42}:detail
    product:gen17:{43}:detail

Generation chuẩn bị: gen18
    product:gen18:{42}:detail
    product:gen18:{43}:detail

Pointer đọc:
    cache:product:active-generation = gen17
```

Luồng:

```text
Ứng dụng GET active generation => gen17
             |
           Reads
             |
           gen17

Rebuild worker ---> DB snapshot --> ghi gen18 theo batch
                           |
                     replay change events
                           |
                    đối soát gen18
                           |
                      GO/NO-GO
                           |
                SET active-generation gen18
                           |
             ứng dụng đọc gen18 (warmup sẵn)
```

**Ưu điểm:** người dùng không phải nhìn thấy một namespace đang nạp dở; việc đổi một pointer key trên Redis là nguyên tử **đối với riêng key pointer**. Cũng dễ giữ bản cũ một khoảng để phân tích/khôi phục khi có điều kiện.

**Giới hạn cần thiết kế:**

- Nếu mỗi JVM cache pointer quá lâu, một thời gian sẽ có client dùng gen17 và client dùng gen18. Muốn cutover nhanh, dùng cơ chế cập nhật pointer rõ ràng, invalidate cache local hoặc TTL pointer ngắn có đo staleness.
- Pointer nằm trên Redis có thể bị mất/rollback sau failover, vì Redis replication thường bất đồng bộ; lưu generation mong muốn vào hệ thống quản lý cấu hình đáng tin và có quy trình reconcile.
- Pointer switch không nguyên tử với SQL commit hay CDC consumer. Phải đạt watermark/replay barrier trước cutover hoặc chấp nhận một stale window có ràng buộc.
- Gen17 và gen18 cùng tồn tại có thể làm tăng bộ nhớ gần gấp đôi cho phần dữ liệu trùng nhau; cần tính eviction, AOF/RDB và headroom trước.
- Không xóa gen17 tức thì. Phải đợi tất cả client nhận pointer mới, hết request đang dùng generation cũ và có chính sách TTL/garbage collection an toàn.
- **Không tự động rollback sang gen17** nếu nó chứa dữ liệu đã cũ ngoài contract hoặc schema cũ không tương thích. Rollback phải đánh giá replay và khả năng giữ đúng dữ liệu.

### 10.1. Khi nào generation phù hợp?

Dùng khi cần đổi schema cache, thuật toán tạo index hoặc nạp lại tập dữ liệu lớn mà đọc trạng thái dở dang không chấp nhận được. Với cache-aside chỉ có vài key stale, invalidate có chọn lọc đơn giản hơn và tiết kiệm bộ nhớ hơn.

Generation cũng không thay thế version check. Trong lúc xây gen18, reader/CDC cũ vẫn có thể ghi một payload version thấp vào gen18 nếu writer không có quy tắc ordering.

## 11. Snapshot + CDC/outbox: xây lại mà không bỏ sót thay đổi

Giả sử DB vẫn nhận cập nhật trong suốt 20 phút rebuild. Nếu chỉ đọc tuần tự tất cả hàng và chuyển pointer, phần đã đọc từ phút đầu có thể cũ ngay khi cutover.

Một quy trình chuẩn cần **điểm nhất quán** giữa snapshot và change stream:

1. Thiết lập cơ chế snapshot và change capture có **offset/watermark liên kết đúng** theo công cụ DB/CDC đang dùng; không ước lượng bằng timestamp tùy ý.
2. Ghi generation mới từ ảnh chụp dữ liệu tại watermark đó.
3. Thu nhận **mọi thay đổi đã commit** sau watermark, bao gồm update, delete, create và thay đổi liên quan đến secondary index.
4. Replay vào generation mới bằng thứ tự/phiên bản được xác định; có dedup và không để event cũ đè event mới.
5. Bắt kịp event backlog đến ngưỡng cho phép và đối soát có kiểm soát.
6. Cutover khi điều kiện nghiệm thu đạt; tiếp tục áp dụng event cho generation đang phục vụ.
7. Sau cutover, kiểm tra độ trễ event và xác minh những thay đổi mới vẫn được invalidate/apply đúng.

Một kiến trúc minh họa:

```text
           +--------------------+
           | DB primary         |
           +--------------------+
               |          |
        snapshot at S      | commit log / outbox / CDC
               |          |
               v          v
       Batch backfill   Durable change feed
               |          |
               v          v
       gen18 populate <- replay version-aware
               |
         validate at W
               |
        promote generation
               |
       application reads gen18
```

**Vấn đề khó nhất là không có khoảng trống (no gap)** giữa ảnh snapshot và thời điểm bắt đầu đọc change log. Nếu tự đọc bảng lúc 10:00 rồi mới bật CDC lúc 10:05, các commit 10:00–10:05 có thể không được ghi lại và gen18 có thể sai. Hãy dùng chức năng snapshot/incremental snapshot/offset của connector phù hợp hoặc giao thức DB transaction/outbox được thiết kế rõ.

Một snapshot DB `REPEATABLE READ` kéo dài lâu có thể giữ tài nguyên và ảnh hưởng bảo trì DB; không mặc định đó là phương án an toàn duy nhất. Với workload lớn cần phối hợp DBA và kiến trúc CDC.

### 11.1. Event cũ và thao tác delete

Gọi `ProductChanged(id=42, version=20)` có thể đến sau version 21. Nếu consumer nạp payload v20 vào Redis và không so version, generation mới sẽ bị ghi cũ.

Với delete, cần biểu diễn trạng thái **không còn tồn tại** (tombstone) cùng version. Nếu chỉ `DEL` key và quên version, event cũ có thể tạo lại record đã bị xóa.

Một giao thức đơn giản:

- Khi UPSERT v21: ghi data và version 21 nếu version mới không thấp hơn version hiện có/fence.
- Khi DELETE v22: ghi tombstone hoặc fence v22 để từ chối UPSERT v21 đến muộn.
- Khi recreation: version/generation mới phải lớn hơn v22; không reset ID một cách tùy tiện.
- Tombstone có thời gian giữ và quy trình dọn dẹp phù hợp với **thời gian replay tối đa**. Hết hạn quá sớm có thể khiến event cũ sống lại.

### 11.2. Event delivery không mặc nhiên exactly-once

Outbox/CDC và message broker thường có khả năng phát lại. Consumer phải idempotent theo event ID và version. Dedup bằng key Redis có TTL ngắn không đủ nếu message có thể replay sau TTL; cần thiết kế thời hạn lưu dấu hoặc kiểm version có ý nghĩa nghiệp vụ lâu hơn.

Đo oldest pending event, CDC lag, tỷ lệ retry, DLQ và số event bị từ chối do version cũ. Nếu không biết offset đã áp dụng tới đâu, không thể kết luận gen18 bao phủ mọi cập nhật.

## 12. Cập nhật an toàn trong Redis bằng version check

Một loader nạp DB version 10 có thể chạy chậm hơn loader version 11. Nếu dùng `HSET` trực tiếp, loader v10 hoàn thành sau sẽ đè v11.

Ở mỗi key, có thể dùng Lua thực hiện compare-and-set phiên bản trên Redis một cách nguyên tử. Ví dụ **key cache thuộc cùng shard**, minh họa với version dạng số nguyên an toàn cho Lua:

```lua
-- KEYS[1] = product:gen18:{42}:detail
-- ARGV[1] = loadedVersion
-- ARGV[2] = payload
-- ARGV[3] = ttlMilliseconds
local incoming = tonumber(ARGV[1])
local existing = redis.call('HGET', KEYS[1], 'version')

if existing and tonumber(existing) > incoming then
    return 0
end

redis.call('HSET', KEYS[1],
    'version', ARGV[1],
    'payload', ARGV[2])
redis.call('PEXPIRE', KEYS[1], tonumber(ARGV[3]))
return 1
```

Đoạn script giúp ngăn **version thấp hơn đè version cao hơn đang ở cùng key**. Nó **chưa đủ** nếu một invalidation xóa key sau khi DB commit: loader đọc version cũ từ trước có thể nạp lại sau lần xóa vì Redis không còn version nào để so.

Với yêu cầu mạnh hơn, dùng **fence/tombstone key** lưu version tối thiểu đã công bố, tách khỏi cache value. Đặt `product:gen18:{42}:detail` và `product:gen18:{42}:fence` cùng hash tag `{42}` nếu Lua cần truy cập cả hai trong Redis Cluster. Writer sau commit công bố fence/version và invalidate trong một script; loader từ chối bản DB thấp hơn fence. Song vẫn tồn tại cửa sổ từ DB commit đến công bố fence nếu event xử lý bất đồng bộ hoặc bị lỗi.

**Cảnh báo kỹ thuật:**

- Số nguyên Lua được biểu diễn bằng kiểu số của runtime; với version rất lớn, cần giải pháp so sánh tránh mất độ chính xác, không dùng `tonumber` tùy tiện.
- Redis Lua script nguyên tử đối với các lệnh trên server/slot, **không** làm DB transaction và Redis cùng commit nguyên tử.
- Không đọc DB replica trễ rồi giả định vừa miss Redis thì dữ liệu đó là mới.
- Nếu Redis failover làm mất fence chưa replicate, cần replay/reconcile từ nguồn bền vững; không dựa một mình Redis replication để cam kết zero loss.

## 13. Xây lại các kiểu dữ liệu ngoài String/Hash

### 13.1. Set làm chỉ mục phụ

Ví dụ Redis Set `category:8:active-ids` chứa tất cả ID đang active của category 8.

Xây lại bằng cách `SADD` từng ID chỉ **thêm** phần tử, không loại bỏ ID đã ngừng active. Có hai cách:

- **Rebuild toàn bộ Set ở key tạm/generation mới**, sau đó cutover theo giao thức thống nhất.
- **Incremental update**, khi DB change từ category 8 sang 9 thì `SREM` ở 8 và `SADD` ở 9, kết hợp version/ordering của event.

Nếu Set là nguồn truy vấn quan trọng, phải kiểm tra cả **missing members** lẫn **extra members** so với DB snapshot cùng watermark.

### 13.2. Sorted Set và score

Với bảng xếp hạng doanh số, key `category:8:top-sales` có score do một phép tính. Cần xác nhận:

- Score có phải tổng tích lũy hay cửa sổ 7 ngày?
- Dữ liệu nguồn là đơn hàng đã thanh toán hay sự kiện click?
- Trùng event có làm cộng score hai lần không?
- Hoàn tiền/xóa đơn tác động thế nào?
- Score là số thực; việc chuẩn hóa, precision và tie-breaking được xử lý ra sao?

Không dùng `ZINCRBY` để replay từ đầu nếu không có dedup; replay trùng sẽ nhân đôi tổng. An toàn hơn có thể là tính điểm tại nguồn rồi `ZADD score member` theo version/window, hoặc duy trì ledger sự kiện có event ID.

### 13.3. Negative cache và tombstone

Negative cache có TTL ngắn nhằm giảm truy vấn vào DB khi entity không tồn tại. Sau khi dữ liệu mới được tạo, phải invalidate marker và chặn reader cũ ghi marker `NOT_FOUND` trở lại; dùng version/generation nếu cần.

Tombstone phục vụ **chống resurrect dữ liệu đã xóa** có mục tiêu khác negative cache thuần túy. Không tự xóa tombstone cùng thời điểm cache value hết hạn nếu vẫn còn event cũ có thể được replay.

### 13.4. Streams, consumer group và pending entries

Redis Streams có các thành phần như `XADD` entry ID, consumer group, pending entries list (PEL) và ACK. Không thể xem một stream là “cache list sự kiện” rồi tự động `FLUSHDB` và tạo lại nhóm mà vẫn giữ semantics cũ.

Khi khôi phục Streams:

1. Xác định event đã tồn tại ở nguồn ngoài Redis hay không: DB outbox, broker log hoặc audit ledger.
2. Nếu có, biết event ID, thứ tự, giới hạn retention và điểm checkpoint consumer nào được lưu bền.
3. Nếu restore từ RDB/AOF, kiểm tra entry, group, consumer, PEL và dấu mốc đã xử lý; mức đầy đủ phụ thuộc **đúng bản backup và thời điểm chụp**.
4. Khi replay lại event từ nguồn ngoài, dùng business event ID để chống trùng, vì Stream ID mới không đồng nghĩa với ID công việc cũ.
5. Không tự động xác nhận ACK cho message chỉ dựa vào việc đã thấy nó trong cache; kiểm tra đầu ra nghiệp vụ đã commit chưa.
6. Xử lý message pending của consumer cũ bằng quy trình claim/retry phù hợp với mức idempotency của worker.

**Nếu event không được lưu ở đâu khác và không có backup chứa nó, Redis không thể tái tạo entry đã mất.** Đó là tình huống dữ liệu thật sự đã mất, phải đánh giá impact và RPO.

### 13.5. Session và rate limit

Sau khi Redis mất session, tùy kiến trúc có thể phải yêu cầu đăng nhập lại, phục hồi qua session store bền vững khác hoặc vô hiệu hóa token. Không tự dựng session từ bản ghi người dùng, vì session còn chứa thời hạn, trạng thái đăng xuất và thông tin bảo mật.

Nếu bộ đếm rate limit không có log các request trước đó, không thể tái tạo chính xác cửa sổ đếm. Cần một chính sách fail-open/fail-closed được phê duyệt, có điều chỉnh khi Redis unavailable; tránh reset bộ đếm rồi tuyên bố không có ảnh hưởng bảo mật.

## 14. Kiểm soát tải và cache stampede trong quá trình phục hồi

Mất hàng triệu key Redis có thể khiến mọi request đồng thời truy vấn DB nguồn.

```text
Redis mất cache
      |
      v
10.000 request / giây -> MISS
      |
      +--> cùng đọc DB một key nóng
      |
      +--> DB CPU / connection pool bão hòa
      |
      +--> timeout ứng dụng
      |
      +--> retry vô hạn -> tăng tải tiếp
```

Cách kiểm soát theo nhiều lớp:

| Kỹ thuật | Lợi ích | Giới hạn |
|---|---|---|
| Singleflight per key | Gộp request cùng tải một key trong một JVM | Không tự đồng bộ nhiều instance Java |
| Lease/lock per key | Hạn chế loader giữa nhiều process | Lock TTL, crash và stale holder; cần fencing khi yêu cầu |
| Rate limit warmup | Bảo vệ DB/Redis bằng QPS có ngân sách | Kéo dài thời gian làm nóng |
| TTL jitter | Giảm hiện tượng nhiều key hết hạn cùng lúc | Không chữa mất cache toàn bộ |
| Stale-while-revalidate | Giảm p99 nếu bản cũ còn dùng được | Phải được nghiệp vụ cho phép trả stale |
| Admission control | Chỉ cache hot keys, tránh nạp dữ liệu ít dùng | Cần dữ liệu access frequency chính xác |
| Bounded retry/backoff | Giảm retry storm khi Redis/DB lỗi | Có thể trả lỗi hợp lệ thay vì vô hạn chờ |
| Circuit breaker/bulkhead | Cô lập DB/cache đang quá tải | Phải có chính sách fallback chính xác |

Với Redis có `maxmemory-policy` dùng eviction, nạp batch quá nhanh có thể khiến key nóng bị evict liên tục; kết quả “nạp nhiều” nhưng hit ratio không phục hồi. Dừng/throttle khi eviction spike, Redis latency hoặc DB p99 vượt ngưỡng đã định.

### 14.1. Chọn thứ tự warmup

Có thể dùng các nhóm ưu tiên:

1. Key phục vụ đường API có SLO nghiêm ngặt và không thể fallback.
2. Hot key được xác định từ telemetry đã được bảo vệ.
3. Key của tenant hoặc vùng kinh doanh cần phục hồi trước theo SLA.
4. Phần còn lại theo batch, hoặc để cache-aside nạp theo nhu cầu.

Tránh “đưa hết 100% DB lên Redis” nếu thiết kế ban đầu chỉ cache một tập con. Cần định nghĩa **warmup target** dựa trên hit ratio, tỉ lệ request được phục vụ, thời gian nạp và tải nguồn.

## 15. Kế hoạch khôi phục khi Redis thực sự mất dữ liệu

Khi Redis chứa dữ liệu nguồn sự thật hoặc việc làm lại cache từ DB không đủ, chuyển sang **data recovery**. Quy trình:

1. **Chặn làm sự cố lan rộng:** cô lập thao tác xóa nhầm/automation lỗi, xác định cluster/namespace bị ảnh hưởng, ngăn tiến trình ghi đè chứng cứ khi cần.
2. **Lập inventory nguồn phục hồi:** các node còn dữ liệu, replica, RDB, AOF, backup ngoài cluster, snapshot storage, DB outbox, event log ngoài Redis.
3. **Chọn điểm khôi phục có thật:** file/backup timestamp, LSN/offset, retention, dữ liệu đã ACK nhưng chưa lưu bền; đánh giá RPO có thể đạt.
4. **Thử restore trong môi trường cô lập:** giữ bản nguồn, kiểm kích thước/định dạng, Redis version, quyền tệp, trạng thái load, số key đại diện, TTL và nghiệp vụ.
5. **Quyết định phạm vi restore:** toàn instance, một shard, một namespace hay khôi phục qua snapshot sang cluster mới; tránh ghi đè dữ liệu mới hợp lệ.
6. **Tái hòa nhập thay đổi:** nếu có event replay/backfill, đối soát duplicate, delete, thứ tự và version.
7. **Chuyển lưu lượng có kiểm soát:** health check, client Java reconnect/Cluster topology, bảo vệ DB trong giai đoạn cache lạnh.
8. **Đo kết quả:** RTO thực tế, RPO thực tế, key thiếu, trạng thái Streams, công việc bị ảnh hưởng, điều kiện cần báo người sở hữu nghiệp vụ.

### 15.1. RDB và AOF

- **RDB** chứa snapshot dữ liệu tại một thời điểm; các thay đổi sau snapshot có thể không có trong file backup.
- **AOF** lưu các thao tác ghi để khôi phục theo chính sách fsync và trạng thái file; cũng có thể thiếu những thao tác chưa được flush/durable tại thời điểm lỗi.
- **Replication** thường bất đồng bộ; một replica không nhất thiết đã nhận mọi write primary từng ACK.
- **Backup ngoài cluster** giúp bảo vệ trước mất chung failure domain hoặc xóa nhầm đã propagate sang replica.

Không tuyên bố AOF `appendfsync everysec` là cam kết mất tối đa đúng một giây trong **mọi** loại sự cố; rủi ro phụ thuộc hệ điều hành, filesystem, thiết bị, thời điểm fsync và cơ chế phục hồi. Cần kiểm tra RPO thực tế và tài liệu phiên bản Redis.

### 15.2. Không restore đè dữ liệu mới một cách mù quáng

Ví dụ DB đã lên product version 25, trong khi Redis backup chỉ có cache version 20. Khôi phục backup có thể đưa cache cũ trở lại và gây stale read; cách xử lý đúng với **derived cache** có thể là bỏ/đánh dấu thế hệ cache cũ rồi nạp từ DB hiện tại. Còn với Redis Stream không có nguồn ngoài, backup version cũ có thể là nguồn duy nhất còn khả dụng.

Restore một Redis node trên Cluster đang chạy có thể xung đột node ID, slot ownership hoặc trạng thái replication; phải dùng quy trình được hỗ trợ cho đúng topology. Không tự chép `nodes.conf` của node cũ vào node đang mang vai trò khác hoặc tùy tiện gắn AOF cũ vào cluster đang hoạt động.

### 15.3. Đo RPO thực tế bằng bằng chứng

Có thể ghi sequence/business event ID vào nguồn log ngoài Redis, sau đó so:

- Lần ghi cuối cùng ứng dụng **đã nhận ACK** trước sự cố.
- Lần ghi cuối cùng tồn tại trong dữ liệu sau restore.
- Những ID bị mất, bị trùng hoặc thiếu kết quả xử lý.

Nếu ứng dụng retry một lệnh ghi không idempotent sau timeout, một event có thể thực tế đã được server thực thi rồi được gửi lại. Đếm sai do retry không phải cùng bản chất với mất dữ liệu từ persistence; phải phân biệt trong báo cáo.

## 16. Runbook từng bước cho sự cố mất cache

Ví dụ phạm vi **cache sản phẩm có thể tái tạo từ PostgreSQL**, Redis Cluster đang hoạt động nhưng nhiều key bị mất sau failover.

### Giai đoạn A — Nhận diện và giới hạn ảnh hưởng

1. Ghi thời điểm, service, AZ/shard, version, namespace và số key/metric bất thường.
2. Xác minh Redis Cluster health, replication, memory, persistence, eviction, CPU và network; kiểm tra có mất slot hay redirect lỗi.
3. So các chỉ số trước/sau: hit ratio, DB QPS, p99 API, error rate, eviction, key count ước lượng.
4. Xác nhận DB primary và dữ liệu nguồn còn đúng; thử đọc các ID mẫu quan trọng.
5. Bật các biện pháp bảo vệ DB: warmup throttle, giới hạn retry/concurrency, fallback hợp lệ.
6. Tạm dừng tác nhân gây phá hủy nếu có, ví dụ job invalidation sai namespace hoặc script xóa key.

### Giai đoạn B — Phân loại lỗi và quyết định

1. Cache thực sự mất key, hay chuyển shard/seed node khiến client Java không truy cập được?
2. Key thiếu có phù hợp TTL/eviction policy không?
3. Lỗi serializer/schema mới, version cũ hay lỗi DB replication lag?
4. Có dữ liệu chỉ tồn tại trong Redis không? Nếu có, chuyển phần đó sang recovery đặc thù.
5. Chọn targeted invalidation, on-demand fill, batch warmup, generation rebuild hoặc restore.

### Giai đoạn C — Xây lại

1. Lấy watermark/snapshot và change feed phù hợp nếu dữ liệu đang cập nhật liên tục.
2. Tạo namespace generation mới khi cần, ghi config/cursor/checkpoint và giới hạn QPS.
3. Nạp dữ liệu theo batch; dùng version-aware CAS/fence nếu có writer cạnh tranh.
4. Áp dụng create/update/delete events sau watermark; kiểm tra backlog và retry.
5. Kiểm tra TTL/negative cache, index Set/Sorted Set và chính sách memory.
6. Xác minh key mẫu, hot keys, số lỗi và độ lệch; chỉ cutover nếu đạt điều kiện.

### Giai đoạn D — Chuyển sang trạng thái phục vụ

1. Cutover pointer hoặc bật lại loader theo runbook.
2. Kiểm tra ứng dụng Java từ nhiều instance/zone; xác nhận local cache tier và Redis Cluster topology.
3. Theo dõi p99, cache hit, DB QPS, refill rate và event lag trong khoảng hậu triển khai.
4. Dọn generation cũ theo TTL/GC được phê duyệt, tránh bùng bộ nhớ.
5. Ghi lại RTO, RPO nếu có, dữ liệu không phục hồi được, tác nhân gốc và biện pháp ngăn tái diễn.

**Điểm chặn:** nếu DB đang overload, Redis đang mất slot, version trong gen mới chưa vượt watermark, outbox backlog còn lớn hoặc sample critical sai, không cutover chỉ vì số lượng key trông “đủ”.

## 17. Minh họa Java: warmup có giới hạn và ghi theo version

Đây là pseudocode Java/Spring gần thực tế, nhằm thể hiện cấu trúc điều phối. Hàm `putIfVersionNotOlder` là gateway triển khai bằng Lua/Redis CAS đã được review cho topology và schema đang dùng.

```java
record ProductRow(
    long id, long version, String name,
    BigDecimal price, long categoryId, boolean active
) {}

record RebuildCursor(long lastId, String generation) {}

void warmupGeneration(String generation, long initialCursor, int pageSize) {
    long cursor = initialCursor;

    while (true) {
        // DB paging; cần snapshot + change-feed replay cho toàn vẹn khi ghi đồng thời.
        List<ProductRow> page =
            productRepository.fetchByIdAfter(cursor, pageSize);

        if (page.isEmpty()) {
            break;
        }

        for (ProductRow product : page) {
            String cacheKey = "product:" + generation
                    + ":{" + product.id() + "}:detail";

            // Gateway trả FALSE nếu phiên bản mới hơn đã tồn tại.
            boolean accepted = cacheGateway.putIfVersionNotOlder(
                cacheKey,
                product.version(),
                serializeProduct(product),
                ttlWithJitter(Duration.ofMinutes(5))
            );

            metrics.recordCacheWarmupResult(accepted);
            cursor = product.id();
        }

        checkpointStore.save(new RebuildCursor(cursor, generation));
        rateLimiter.acquireForNextBatch();
    }
}
```

**Điều kiện trước khi dùng trên production:**

- Method phải có giới hạn concurrency, batch timeout, cancellation và retry/backoff cho lỗi tạm thời; lỗi một ID cần được ghi để xử lý lại.
- Tránh giữ SQL transaction lâu theo toàn bộ vòng lặp. Nếu cần snapshot nhất quán, dùng công cụ/giao thức snapshot + change stream phù hợp; không đánh đồng keyset pagination với snapshot.
- Gateway phải so version và điều phối tombstone/invalidation phù hợp; Lua CAS trong mục 12 chỉ xử lý một nhóm race.
- Redis client phải hỗ trợ Cluster/Sentinel và TLS/ACL tương ứng; các key nhiều tham số được group theo hash tag nếu script cần thao tác chung.
- Checkpoint phải lưu ở nơi bền vững, có thể resume an toàn và gắn với generation + snapshot/watermark.
- Nếu record quá lớn, xử lý serialization có streaming/size limit; không gom cả DB vào RAM của Java worker.

### 17.1. Cách xử lý key đang được người dùng đọc trong lúc warmup

Nếu ứng dụng chỉ đọc gen17, worker đang nạp gen18, gen18 không bị traffic đọc của người dùng trong giai đoạn xây. Nhưng writer có thể tiếp tục update DB; sự kiện CDC phải được replay vào gen18. Sau cutover, các cache miss còn lại sẽ được nạp theo generation mới.

Nếu ứng dụng vẫn cache-aside ghi gen17 trong lúc worker xây gen18, phải xác định rõ event nào áp dụng cho cả hai generation. Không để event hoặc loader tới muộn viết v15 đè v16 vào gen18; dùng ordering/version/fence phù hợp.

### 17.2. Bảo vệ hệ thống khỏi retry vô hạn

Worker thất bại vì DB timeout không được tạo ngay hàng nghìn retry ở nhiều instance. Dùng retry với giới hạn, exponential backoff có jitter, queue/concurrency nhỏ, circuit breaker và cảnh báo khi backlog lớn. Với lỗi cố định như schema không parse được hoặc key quá lớn, đưa vào error queue/ticket; retry vô hạn không làm lỗi tự biến mất.

## 18. Kiểm chứng trước và sau cutover

Một báo cáo rebuild không nên chỉ ghi “đã nạp 1.000.000 key”. Cần kiểm tra **đúng dữ liệu, đúng phiên, đúng tác động**.

| Nhóm | Thước đo | Cần quan sát |
|---|---|---|
| Tiến độ | Processed IDs, succeeded/failed, cursor, checkpoint age | Không có vùng ID bị bỏ sót |
| Đúng version | Số key stale, version regression, CAS reject | Không có bản cũ đè bản mới ngoài contract |
| Đúng nội dung | Payload mismatch theo sampling/full audit | Business fields đúng, serializer hợp lệ |
| Keyspace | Unexpected orphan, missing required, negative marker | TTL/eviction và semantics cache-aside rõ |
| Index | Set membership, Sorted Set score/window | Chỉ mục không thiếu/thừa bất thường |
| CDC/outbox | Applied offset/watermark, lag, oldest pending, DLQ | Không có gap từ snapshot đến cutover |
| Redis | Memory used/peak, evictions, latency, replication lag | Không quá tải hay mất slot |
| DB | QPS bổ sung, p95/p99, pool saturation, slow queries | Nguồn sự thật được bảo vệ |
| Java API | Cache hit ratio, p99, error rate, timeout, reconnect | Phục vụ ổn định từ góc nhìn người dùng |
| Recovery | Restore verification, ACKed vs recovered events, RPO/RTO | Mức mất dữ liệu/gián đoạn được ghi nhận |

### 18.1. Ma trận kiểm thử đồng thời

| Mã | Kịch bản | Kỳ vọng |
|---|---|---|
| C1 | Loader đọc DB v1, writer commit v2, invalidate, loader cố nạp v1 | Bị version fence từ chối hoặc stale trong ngân sách đã công bố |
| C2 | CDC event v3 đến trước event v2 | V2 không đè V3; event v2 không làm giảm fence |
| C3 | Delete v4 đến trước UPSERT v3 | Tombstone chặn resurrect v3 |
| C4 | Rebuild worker crash sau checkpoint | Resume không bỏ sót/chạy trùng gây sai dữ liệu |
| C5 | DB replica lag trong lúc warmup | Không coi dữ liệu replica cũ là bản cuối cùng nếu cần độ mới |
| C6 | Redis failover vừa ghi fence/generation pointer | Reconcile pointer/fence từ nguồn bền và replay event |
| C7 | Cutover khi app instance A vẫn cache pointer gen cũ | Staleness đúng chính sách; có cơ chế refresh/invalidate |
| C8 | Redis maxmemory gần ngưỡng, gen cũ và mới cùng tồn tại | Không gây eviction storm/oom vượt ngưỡng |
| C9 | Retry event và worker sau timeout | Không tạo duplicate score/message ngoài contract |
| C10 | Phục hồi Streams từ backup hoặc replay | Dedupe và consumer checkpoint/pending được đánh giá rõ |

Kiểm thử đồng thời nên dùng barrier/latch hoặc fault injection để tạo lịch thực thi có thể lặp lại, không chỉ bắn nhiều thread rồi hy vọng race xuất hiện. Dùng staging có DB/Redis thực cho phép kiểm tra event offset, node failover, serializer và Java client reconnect.

### 18.2. Đo stale window bằng version

Ví dụ nhận bản ghi DB `version=100` tại `t_commit`, sau đó cache vẫn trả `version=99` tới `t_last_stale_response`. Stale window quan sát được là khoảng giữa hai thời điểm theo định nghĩa đo. Khi thu thập dữ liệu trên máy khác nhau, phải tính clock skew và nên dùng trace ID/time interval trong cùng process khi có thể.

Không coi cache miss là stale read. Không coi stale version là dữ liệu **đã mất** theo nghĩa RPO nếu DB vẫn giữ bản đúng. Chỉ gán RPO khi có ghi có thẩm quyền đã ACK nhưng không thể khôi phục.

## 19. Quyết định GO / NO-GO và kế hoạch rollback

| Gate | Đạt khi | NO-GO khi |
|---|---|---|
| G1 — Nguồn sự thật | Xác nhận DB/ledger/backup nào có quyền quyết định từng namespace | Không biết dữ liệu nào có thể tái tạo |
| G2 — Phạm vi ảnh hưởng | Inventory key/tenant/kiểu dữ liệu và dependency đầy đủ | Có nguy cơ xóa session/Streams/counter trái phép |
| G3 — Watermark | Snapshot/change stream không có gap, offset đã được theo dõi | Rebuild trong lúc ghi nhưng bỏ trống khoảng thay đổi |
| G4 — Version/order | Không có event cũ đè bản mới, tombstone/delete được xử lý | Có trường hợp resurrect dữ liệu đã xóa |
| G5 — Load/capacity | DB/Redis trong ngân sách QPS, memory, disk, p99 | Warmup làm nguồn sự thật quá tải |
| G6 — Bằng chứng đối soát | Mẫu/coverage critical đạt ngưỡng; lỗi đã phân loại | Chỉ có số key, không xác minh đúng dữ liệu |
| G7 — Cutover | Java instances nhận generation/slot map theo contract | Một nhóm client bị kẹt generation cũ ngoài stale budget |
| G8 — Recovery | Nếu có data loss thật, backup/replay thử thành công, RPO/RTO ghi rõ | Không biết điểm khôi phục hoặc vượt mức dữ liệu mất cho phép |
| G9 — Monitoring/owner | Alert, runbook, rollback và người phụ trách đã sẵn sàng | Không phát hiện được drift/CDC lag sau cutover |

**Rollback** không có nghĩa là cứ đổi pointer về generation cũ. Cần xác nhận generation đó còn đúng schema, các thay đổi DB đã được đồng bộ và khoảng stale vẫn được chấp nhận. Nếu không, rollback về phương án **bypass cache/đọc DB có kiểm soát** có thể an toàn hơn. Với Redis giữ dữ liệu gốc, rollback cần gắn với restore point và đánh giá dữ liệu mới phát sinh sau snapshot.

## 20. Ví dụ thực tế: dựng lại cache sau khi một shard mất dữ liệu

Giả định hệ thống `catalog-api` sử dụng Redis Cluster với cache `product detail` TTL 5 phút và Set chỉ mục danh mục. DB SQL vẫn hoạt động. Một shard Redis mất dữ liệu sau sự cố lưu trữ; API vẫn chạy nhưng hit ratio giảm từ mức thường ngày, DB QPS tăng đột biến.

**Điều tra ban đầu:** nhóm thấy cache miss tăng ở nhiều key thuộc shard đó, song chỉ một số API chịu ảnh hưởng. `CLUSTER INFO` ổn định; Redis node đang phục vụ slot nhưng keyspace không có đủ dữ liệu. Nhóm kiểm tra chính xác các key được phân phối tới shard mất, không suy diễn toàn bộ Cluster đã trống. Streams của hệ thống job được vận hành ở Redis khác và không nằm trong phạm vi rebuild này.

**Quyết định:** vì SQL là nguồn sự thật của product, nhóm dùng targeted warmup hot keys trước để giảm p99, sau đó xây generation mới cho product details/index. Họ bật giới hạn DB read QPS, dùng batch cursor + watermark/CDC, version check và tombstone cho sản phẩm bị xóa. Khi backlog CDC đã xử lý tới ngưỡng, nhóm so sample version, category Set và latency, rồi cutover.

**Điểm có thể mắc lỗi:**

- Dùng `SCAN` một node rồi kết luận số key toàn Cluster.
- Rebuild Set bằng `SADD` nhưng không xóa member đã rời category.
- Nạp từ DB replica đang lag khiến cache mới là bản cũ.
- Xóa gen17 sớm khi một số JVM còn giữ pointer gen17.
- Chỉ so số key và bỏ qua price/version sai.
- Warmup quá nhanh khiến DB overload và toàn bộ API chậm hơn lúc Redis lạnh.
- Redis failover làm mất một invalidation hoặc pointer vừa ghi; không có reconcile.
- Gộp Streams của job vào nhóm cache có thể tái tạo và xóa nhầm.

**Kết quả cần lưu bằng chứng:** trước/sau hit ratio, DB p99, lỗi API, số key đã đối soát theo version, watermark/outbox lag, memory/headroom, thời gian warmup, thời điểm cutover và số key còn sai sau khi phục hồi. Khi không còn yêu cầu nghiệp vụ bị vi phạm và các gate đạt, mới đóng sự cố.

## 21. Bài thực hành đề xuất

### Bài A — Đối soát cache sản phẩm

Tạo một DB chứa 10.000 product với version và TTL cache ngẫu nhiên hợp lệ. Cố ý gây: 100 key stale version, 50 key orphan, 20 key không TTL, 10 key lỗi payload và 30 key mất nhưng **không bắt buộc** phải tồn tại theo cache-aside.

Viết job xuất bảng `MATCH / EXPECTED_MISS / STALE_VERSION / ORPHAN_KEY / TTL_POLICY_VIOLATION / SERIALIZATION_ERROR`. Kết quả cần phân biệt thiếu key hợp lệ với thiếu key bắt buộc; báo sample rate và giới hạn số false positive do concurrent write.

### Bài B — Dựng generation mới

Từ snapshot DB và event stream có watermark, nạp generation `gen18` trong khi ứng dụng còn đọc `gen17`. Đảm bảo event update v3 đến trước v2 không ghi đè dữ liệu mới. Sau đối soát, chuyển pointer sang gen18; giả lập một JVM giữ pointer cũ và ghi lại staleness cho tới khi nó làm mới.

### Bài C — Phục hồi cache lạnh và bảo vệ DB

Xóa **chỉ namespace cache được phép trong staging**, không thao tác lên session hoặc Streams. Chạy workload đồng thời qua Java API, đo DB QPS và p99. Thêm singleflight, warmup limiter, TTL jitter và retry có giới hạn. So sánh mức tải trước/sau.

### Bài D — Khôi phục sau mất dữ liệu Streams

Tạo một Stream thử và nhóm consumer, lưu event ID nghiệp vụ trong một DB outbox độc lập. Snapshot Redis tại T1, xử lý thêm sự kiện ở T2, giả lập mất Redis và restore snapshot T1 trong môi trường cô lập. Đối chiếu event ACKed, pending và nguồn outbox; replay có dedup, nêu những trạng thái không thể suy ra chỉ từ Stream snapshot.

### Bài E — Viết runbook vận hành

Lập bảng G1–G9 cho tình huống DB bình thường nhưng Redis mất một phần key. Chỉ ra cách kiểm tra nguồn sự thật, shadow generation, watermark, tải DB, validation, cutover, rollback và quan sát sau phục hồi. Giải thích tình huống nào phải chọn NO-GO.

## 22. Câu hỏi tự đánh giá

1. Vì sao không được suy luận rằng mọi dữ liệu ở Redis đều có thể tái tạo từ DB?
2. Khi cache-aside cho phép cache miss, vì sao số key Redis thấp hơn số hàng DB không nhất thiết là lỗi?
3. Vì sao `SCAN` và một lượt quét bảng SQL không tự tạo thành hai snapshot cùng thời điểm?
4. Khi builder đang nạp từ DB version 7, writer commit version 8, điều gì ngăn builder ghi bản cũ vào generation mới?
5. Vì sao một outbox/CDC stream phải được liên kết với watermark snapshot, thay vì bật sau khi chụp dữ liệu một thời gian?
6. Version field trong cache có đủ ngăn stale overwrite sau một `DEL` hay cần fence/tombstone?
7. Vì sao `SADD` toàn bộ ID từ DB có thể vẫn để Set sai sau khi build?
8. Phục hồi Streams từ backup có tự khôi phục mọi sự kiện đã xử lý và ACK không?
9. Redis replication và `appendfsync everysec` có bảo đảm RPO bằng 0 trong mọi sự cố không?
10. Khi nào nên chuyển generation thay cho invalidate chọn lọc? Vì sao pointer có thể làm các JVM đọc hai generation trong một khoảng?
11. Vì sao warmup quá nhanh có thể làm availability kém đi dù cache dần đầy lại?
12. Bằng chứng nào cần trước khi quyết định phục hồi đã xong: key count, version, watermark, API p99, RTO/RPO hay tất cả theo phạm vi?

## 23. Tài liệu để đối chiếu khi triển khai

Các nguồn chính thức sau là điểm bắt đầu. Trước khi thực thi runbook, cần đối chiếu phiên bản Redis và DB/CDC/Java client thực tế, vì tên tham số, hành vi mặc định và tính năng sản phẩm thay đổi theo phiên bản.

- [Redis Keyspace / Scan](https://redis.io/docs/latest/commands/scan/) — semantics của `SCAN`, batch và giới hạn khi keyspace thay đổi.
- [Redis Expire](https://redis.io/docs/latest/commands/expire/) — TTL và hết hạn khóa.
- [Redis Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — RDB, AOF và khôi phục.
- [Redis Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — bất đồng bộ, replication và khả năng mất ghi khi failover.
- [Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) — shard/hash slot, kiểm tra trạng thái và khôi phục node.
- [Redis Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/) — `MULTI/EXEC`, `WATCH` và phạm vi nguyên tử của Redis.
- [Redis Lua scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/) — Lua script và các giới hạn sử dụng trong Redis.
- [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/) — message IDs, consumer groups và xử lý entry.
- [Redis Security](https://redis.io/docs/latest/management/security/) — ACL, bảo vệ kết nối và cấu hình an toàn khi bảo trì.

**Tiêu chuẩn hoàn thành bài học:** người học có thể xác định chính xác dữ liệu nào phải khôi phục, dữ liệu nào có thể dựng lại; chọn cách đối soát có watermark và semantics TTL; xây lại cache mà không để event/loader cũ đè dữ liệu mới; bảo vệ DB khi cache lạnh; đo đúng RPO/RTO và chứng minh bằng kiểm thử rằng ứng dụng Java đã hoạt động ổn định trở lại.

