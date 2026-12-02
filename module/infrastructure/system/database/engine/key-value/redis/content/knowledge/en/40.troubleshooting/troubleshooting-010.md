# Dữ liệu biến mất do TTL, eviction, ghi đè hoặc khôi phục

## Mục tiêu và phạm vi

Trong chương **Xử lý sự cố**, “dữ liệu biến mất” là một triệu chứng cần được kiểm chứng. Key có thể đã hết hạn, bị loại do áp lực bộ nhớ, bị xóa hoặc thay nội dung, không có trong bản phục hồi; cũng có thể ứng dụng đang đọc một key byte hoặc một node khác.

Bài này hướng dẫn điều tra theo bằng chứng thay vì đoán từ một kết quả null. Sau bài học, bạn có thể:

- Phân biệt key không tồn tại với giá trị cũ bị thay, field/member mất và lỗi đọc bị che.
- Đọc TTL cùng cấu hình eviction và lịch sử writer.
- Giải thích tác động của restart, failover và restore tới trạng thái dữ liệu.
- Chọn cách rebuild/khôi phục có bảo vệ dữ liệu mới và deadline.
- Thiết kế truy cập Java giảm lỗi đơn vị thời gian, key collision và race.

Ví dụ dùng Redis Open Source 7.2 làm mốc chung; PEXPIRETIME yêu cầu Redis 7 trở lên. Ví dụ Java dùng Spring Data Redis 3.5 và Java 17. Mọi lệnh tạo/sửa dữ liệu mẫu dành cho namespace thử nghiệm riêng. Với dịch vụ managed hoặc phiên bản khác, cần đối chiếu API, policy và quyền quản trị thực tế.

## 1. Xác định chính xác điều gì đã mất

Một báo cáo “GET trả null” chưa nói nguyên nhân. Trước hết, phân loại trạng thái:

| Quan sát | Câu hỏi cần trả lời |
|---|---|
| GET trả nil/null | Key byte đó có tồn tại ở endpoint/database đang đọc không? |
| TYPE trả none | Key hiện không tồn tại tại thời điểm quan sát; lịch sử ở đâu? |
| Key còn nhưng value cũ không còn | Có writer, restore hoặc cập nhật cạnh tranh nào thay nó? |
| Hash thiếu field | Field bị xóa, tên field/serializer khác hay đọc nhầm schema? |
| Stream thiếu entry cũ | Có trim, XDEL hoặc thay cả key không? |
| CLI đọc được nhưng Java báo miss | Có khác key bytes, routing, codec hoặc xử lý exception không? |
| Key vừa thấy rồi mất | Các quan sát có cùng phiên bản dữ liệu và cùng thời điểm không? |

Giá trị String rỗng khác key không tồn tại. Một object JSON null cũng khác nil Redis. Không gộp parse error, timeout hay lỗi quyền thành “cache miss”, vì khi đó triệu chứng mất dữ liệu bị tạo ra ngay trong ứng dụng.

### 1.1. Bốn nhánh chính và một bước xác minh

```mermaid
flowchart TD
    A[Ứng dụng báo mất dữ liệu] --> B[Xác minh endpoint, role, database và key bytes]
    B --> C[Quan sát TYPE, PTTL và nội dung giới hạn]
    C --> D{Bằng chứng theo thời gian}
    D --> E[TTL hoặc deadline]
    D --> F[Eviction do maxmemory]
    D --> G[Writer xóa, ghi đè hoặc đổi key]
    D --> H[Restart, failover, restore]
    E --> I[Đối soát nguồn chuẩn và sửa nguyên nhân]
    F --> I
    G --> I
    H --> I
```

Một key có thể đi qua nhiều nhánh: writer ghi nhầm TTL, key hết hạn, sau đó restore snapshot cũ làm key xuất hiện lại. Báo cáo nguyên nhân cần có timeline, không chỉ một nhãn.

### 1.2. Key không tồn tại không có “biên bản xóa” mặc định

PTTL trả -2 hoặc TYPE trả none chỉ mô tả trạng thái hiện tại. Nó không trả lý do xóa, writer cuối hay TTL trước khi key biến mất.

Nếu chưa có log/telemetry cần thiết, đôi khi chỉ kết luận được các giả thuyết phù hợp và mức độ chắc chắn. Không nên viết “chắc chắn eviction” chỉ vì node dùng policy LRU.

## 2. Loại trừ việc nhìn nhầm dữ liệu

### 2.1. Endpoint, node, role và logical database

Ghi lại:

```text
môi trường và cluster/service thực
endpoint cấu hình và node thực nhận command
primary/replica hoặc shard liên quan
logical database nếu topology hỗ trợ
phiên bản ứng dụng, connection factory và codec
thời điểm có múi giờ
```

Hai Redis có cùng prefix key không phải cùng dataset. Một local Redis khởi động mới có thể đáp ứng rất nhanh nhưng không chứa dữ liệu production. Trong Redis Cluster, không dùng giả định chuyển database như một Redis standalone; cần hiểu routing và phạm vi node của công cụ.

Nếu client đọc replica, đọc ngay sau ghi có thể chưa thấy dữ liệu vì replication chưa bắt kịp. Đối chiếu trên primary đang có thẩm quyền trước khi gọi đó là mất bền vững. Không sửa ứng dụng bằng cách ghi lại vào replica.

### 2.2. Cùng String Java chưa chắc cùng key byte

Ví dụ hai đường truy cập có thể dùng:

```text
app:profile:v1:tenant-a:42
app:profile:v2:tenant-a:42
```

Khác prefix/schema version tạo key khác. Ngay cả cùng text `profile:42`, String serializer và object serializer có thể tạo hai dãy byte khác nhau.

Kiểm tra key builder, tenant, phân biệt hoa thường, khoảng trắng, charset, serializer key và connection factory thực. Không chỉ xem generic `RedisTemplate<String, Profile>` rồi suy ra key chắc là UTF-8 text.

Nếu Java bỏ qua exception deserialize và trả Optional.empty, dữ liệu có thể vẫn còn trong Redis. Đó là lỗi hợp đồng đọc, cần giữ nguyên nhân thay vì tạo thêm một key thay thế.

### 2.3. Một trang SCAN không chứng minh key đã mất

Khi biết key chính xác, ưu tiên TYPE, EXISTS và PTTL trực tiếp. Nếu phải tìm theo phạm vi, dùng SCAN với cursor và pattern có mục tiêu:

```text
SCAN 0 MATCH app:profile:v2:tenant-a:* COUNT 100
```

COUNT là gợi ý, không phải kích thước trang đảm bảo. Một trang rỗng có thể vẫn trả cursor khác 0; phải tiếp tục tới khi vòng lặp hoàn tất. SCAN không tạo snapshot nhất quán khi keyspace đang đổi và có thể trả trùng. Trong Cluster còn phải xử lý phạm vi các node. Xem [SCAN](https://redis.io/docs/latest/commands/scan/).

Không dùng KEYS toàn database như bước mặc định để tìm một đối tượng đã biết ID. Dù một lần liệt kê thấy key, writer hoặc TTL vẫn có thể thay trạng thái trước lệnh tiếp theo.

## 3. Nhánh TTL: thời hạn đã được đặt như thế nào?

### 3.1. Đọc TTL đúng nghĩa

```text
TYPE demo:missing:ttl
PTTL demo:missing:ttl
```

| Kết quả PTTL | Ý nghĩa tại thời điểm lệnh |
|---|---|
| Số dương hoặc 0 | Còn thời hạn theo độ phân giải command |
| -1 | Key tồn tại, không có expiration cấp key |
| -2 | Key không tồn tại |

TTL dùng giây, PTTL dùng milliseconds. Không coi mọi kết quả âm là “không hết hạn”. Xem [TTL](https://redis.io/docs/latest/commands/ttl/) và [PTTL](https://redis.io/docs/latest/commands/pttl/).

Các lệnh chẩn đoán riêng lẻ không phải một snapshot nguyên tử. TYPE có thể thấy key còn, rồi PTTL thấy -2 vì key vừa hết hạn/xóa. Hãy ghi thời điểm và không coi hai kết quả như mâu thuẫn bắt buộc.

### 3.2. Tái hiện mất do expiration

Trên namespace thử nghiệm chưa dùng:

```text
SET demo:missing:ttl "payload-v1" PX 5000
PTTL demo:missing:ttl
```

Sau khi thời gian vượt deadline, đọc lại có thể nhận nil và PTTL -2. Con số PTTL ban đầu sẽ nhỏ hơn hoặc xấp xỉ 5000, không cần đúng tuyệt đối vì thời gian đã trôi.

Khi điều tra thật, cần tìm command đã đặt TTL và policy mong muốn, không chỉ nhìn TTL còn lại. TTL 5000 milliseconds hợp lệ về cú pháp nhưng sai nếu nghiệp vụ muốn 5000 giây.

### 3.3. Đơn vị và loại thời gian

| Nhóm | Ý nghĩa |
|---|---|
| EXPIRE hoặc SET EX | Khoảng thời gian tính bằng giây |
| PEXPIRE hoặc SET PX | Khoảng thời gian tính bằng milliseconds |
| EXPIREAT hoặc SET EXAT | Unix timestamp bằng giây |
| PEXPIREAT hoặc SET PXAT | Unix timestamp bằng milliseconds |

Không đưa `Duration.toMillis()` vào API yêu cầu giây. Không đưa số 300 với ý nghĩa “còn 300 giây” vào API đòi Unix timestamp.

Một timestamp tương đối nhỏ bị hiểu thành thời điểm trong quá khứ có thể khiến key hết hạn ngay. Tham chiếu [EXPIREAT](https://redis.io/docs/latest/commands/expireat/) và [PEXPIRE](https://redis.io/docs/latest/commands/pexpire/).

Giá trị zero cũng phải đọc theo từng command: EXPIRE với timeout không dương xóa key; SET EX/PX yêu cầu giá trị expiration hợp lệ; RESTORE với TTL bằng 0 lại có nghĩa không đặt hạn. Không dùng một quy tắc “0 luôn là vĩnh viễn” cho mọi API.

### 3.4. Deadline vẫn trôi khi Redis dừng

Redis lưu expiration theo mốc thời gian tuyệt đối; dừng tiến trình không làm đồng hồ TTL tạm dừng. Một key còn 30 giây trước khi dừng 5 phút có thể không còn khi server phục hồi.

Chuyển file sang máy có đồng hồ lệch hoặc thay đổi lớn wall clock có thể ảnh hưởng việc đánh giá deadline. Cần kiểm tra đồng bộ thời gian và múi giờ hiển thị log; Unix timestamp không tự mang múi giờ. Xem [Keys and values](https://redis.io/docs/latest/develop/using-commands/keyspace/).

Không “sửa” bằng cách gia hạn mọi key sau restart. Một token hoặc session đã hết hạn theo hợp đồng không nên được hồi sinh chỉ để số lượng key giống trước sự cố.

### 3.5. Deadline tuyệt đối hỗ trợ điều tra

Với Redis 7+, PEXPIRETIME trả mốc hết hạn bằng Unix milliseconds:

```text
PEXPIRETIME demo:missing:ttl
```

Nó giúp đối chiếu deadline với log writer và thời điểm restart. Vẫn cần xử lý -1/-2 và race. Xem [PEXPIRETIME](https://redis.io/docs/latest/commands/pexpiretime/).

Không suy ra thời điểm key được tạo chỉ từ deadline nếu chưa biết TTL ban đầu và lịch sử refresh.

## 4. Writer có thể đổi TTL mà không đổi tên key

### 4.1. SET thông thường bỏ TTL cũ

Trong lab:

```text
SET demo:missing:overwrite "old" EX 120
SET demo:missing:overwrite "new"
PTTL demo:missing:overwrite
```

Kết quả cuối thường là -1 nếu không có writer khác: SET thành công đã thay value và không giữ hạn cũ.

Ngược lại, SET với EX/PX đặt deadline mới. Một writer tưởng chỉ cập nhật value có thể vô tình xóa hạn hoặc đặt hạn ngắn hơn. Xem [SET](https://redis.io/docs/latest/commands/set/).

KEEPTTL giữ expiration hiện có khi SET thành công; nó không tự tạo TTL cho key mới và không có nghĩa “đặt lại đủ thời gian sống ban đầu”. Chọn giữa giữ deadline, refresh timeout hay đặt deadline tuyệt đối theo yêu cầu nghiệp vụ.

### 4.2. HSET và cập nhật tại chỗ không tự gia hạn cấp key

Ví dụ:

```text
HSET demo:missing:hash name An
EXPIRE demo:missing:hash 60
HSET demo:missing:hash locale vi
PTTL demo:missing:hash
```

Ở mốc Redis 7.2, HSET field không tự reset TTL của cả Hash. Một field vừa cập nhật vẫn biến mất cùng key khi deadline cũ tới.

Các thao tác thay toàn key và thao tác sửa nội dung tại chỗ có semantics expiration khác nhau. Không suy “vừa ghi thì còn đủ 60 giây”. Xem [EXPIRE](https://redis.io/docs/latest/commands/expire/). Các phiên bản có TTL cấp field cần được xem thêm theo đúng tính năng được sử dụng.

### 4.3. RENAME chuyển cả vòng đời của source

RENAME có thể ghi đè destination. Khi đổi tên, cần xét expiration gắn với source và việc dữ liệu cũ ở destination bị thay.

Ví dụ một job rename key staging có TTL ngắn lên key live có thể làm key live biến mất sớm hơn người đọc mong đợi. Điều tra cả source/destination, không chỉ tìm DEL của tên live. Xem [RENAME](https://redis.io/docs/latest/commands/rename/).

Trong Cluster còn cần đáp ứng ràng buộc slot của command; đừng áp dụng một kịch bản rename standalone cho mọi topology.

### 4.4. Đọc cũng có thể thay expiration qua API được chọn

GET thông thường không tự refresh TTL. GETEX có thể đọc và đặt/thay expiration; tùy option còn có thể bỏ expiration.

Nếu cơ chế sliding expiration phụ thuộc GETEX nhưng một code path chỉ GET, session/cache có thể hết hạn dù vẫn đang được truy cập qua đường đó. Ngược lại, refresh mỗi lần đọc có thể kéo dài dữ liệu quá policy absolute lifetime. Xem [GETEX](https://redis.io/docs/latest/commands/getex/).

Khi điều tra Java, kiểm tra method thực được gọi và cache manager/session framework, không chỉ tên “read” của method service.

## 5. Race giữa ghi và đặt TTL

### 5.1. Hai command có khoảng trống

Mẫu dễ lỗi:

```text
SET key value
EXPIRE key timeout
```

Nếu ứng dụng chết giữa hai command, key có thể tồn tại không hạn. Đây thường là rò dữ liệu hơn là mất sớm, nhưng còn có race nguy hiểm hơn:

```text
A: SET key generation-A
B: SET key generation-B PX 600000
A: EXPIRE key 5
```

TTL của A áp vào generation-B. Sau 5 giây, dữ liệu mới của B biến mất, dù B đã yêu cầu 10 phút.

Trong mô hình không có kiểm tra generation, EXPIRE chỉ biết key hiện tại, không biết “phiên bản do A vừa ghi”.

### 5.2. Ghi value và TTL trong một command

Nếu hợp đồng là thay value cùng một timeout mới, SET EX/PX hoặc API Java tương ứng loại bỏ khoảng trống giữa SET và EXPIRE cho lần ghi đó.

Điều này không giải quyết mọi cạnh tranh: một writer tới sau vẫn có thể ghi đè, policy eviction vẫn có thể loại key và persistence vẫn có cửa sổ mất dữ liệu.

Nếu hợp đồng là “chỉ gia hạn khi token/version còn đúng”, cần CAS, transaction có điều kiện hoặc script/function phù hợp. Chỉ gộp EXPIRE với một thao tác bất kỳ không tự bảo vệ ownership.

### 5.3. Conditional write phải kiểm tra kết quả

SET NX/XX có thể không ghi vì điều kiện không thỏa. Nếu code bỏ qua phản hồi rồi log “stored”, lần đọc sau báo mất sẽ bị hiểu sai.

Trong async/reactive, phải quan sát completion/subscription. Gửi một future rồi không kiểm tra lỗi không phải bằng chứng ghi thành công.

Với pipeline/transaction, một giá trị trả về trực tiếp từ wrapper có thể chưa là kết quả server cuối. Cần đọc đúng API result, không gộp pending, null và miss.

## 6. Nhánh eviction: key chưa hết TTL vẫn có thể bị loại

### 6.1. TTL không bảo vệ key trước áp lực bộ nhớ

Eviction là loại key theo policy khi Redis cần kiểm soát bộ nhớ. Nó khác expiration theo deadline. Một key còn TTL dài vẫn có thể bị eviction.

Ở nhóm allkeys, key không TTL cũng có thể là ứng viên. Vì vậy, PTTL -1 trước sự cố không chứng minh key không thể biến mất.

Bảng khái quát cho các policy phổ biến ở mốc Redis 7.2:

| Nhóm policy | Phạm vi ứng viên |
|---|---|
| allkeys-lru / allkeys-lfu / allkeys-random | Key trong dataset theo cơ chế tương ứng |
| volatile-lru / volatile-lfu / volatile-random | Key có expiration |
| volatile-ttl | Key có expiration, ưu tiên hạn còn ngắn |
| noeviction | Không loại key để giải quyết maxmemory; ghi cần thêm bộ nhớ có thể bị từ chối |

LRU/LFU của Redis dùng cơ chế xấp xỉ; không hứa một thứ tự loại key chính xác trong lab. Xem [Key eviction](https://redis.io/docs/latest/develop/reference/eviction/).

### 6.2. Tác dụng phụ của việc trộn trách nhiệm

Nếu session quan trọng và cache tái tạo được dùng chung một instance với allkeys policy, cache tăng tải có thể làm session bị loại.

Dùng prefix khác không tạo vùng bộ nhớ độc lập. Có thể cần tách instance/policy và ngân sách tài nguyên theo mức độ mất dữ liệu chấp nhận được.

Với volatile policy, gắn TTL không chỉ đặt deadline; còn có thể đưa key vào tập ứng viên eviction. Không bỏ TTL để lách eviction mà chưa xét rò bộ nhớ và yêu cầu sống của dữ liệu.

### 6.3. noeviction không bảo đảm dữ liệu không mất

noeviction không chặn DEL, TTL, overwrite, restart từ bản cũ hoặc lỗi ứng dụng. Nó cũng không biến maxmemory thành giới hạn RSS tuyệt đối của host.

Khi không còn bộ nhớ cho ghi, ứng dụng phải xử lý lỗi thay vì giả định Redis đã lưu. Nếu host/container OOM và tiến trình bị kill, cần chuyển điều tra sang persistence/recovery; đó không phải cùng cơ chế với tăng evicted_keys. Xem [Redis OOM error](https://redis.io/docs/latest/develop/reference/errors/common/oom/).

### 6.4. Đọc số liệu theo khoảng thời gian

Thu có mục tiêu:

```text
INFO memory
INFO stats
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

Các metric thường dùng:

```text
used_memory
maxmemory
maxmemory_policy
mem_not_counted_for_evict
expired_keys
evicted_keys
keyspace_hits
keyspace_misses
```

Định nghĩa trường tại [INFO](https://redis.io/docs/latest/commands/info/). Counter expired và evicted là tổng trên phạm vi node, không phải lịch sử riêng của key đang điều tra.

Ví dụ hai mẫu cùng node/tiến trình:

```text
10:00 expired_keys=10000  evicted_keys=200
10:05 expired_keys=10020  evicted_keys=6200
```

Delta eviction lớn củng cố giả thuyết áp lực bộ nhớ trong khoảng đó. Nó chưa chứng minh một key cụ thể đã bị loại.

Nếu node restart, failover sang node khác hoặc counter bị reset, phép trừ có thể vô nghĩa. Luôn gắn sample với identity node/tiến trình, uptime và sự kiện cấu hình. Không reset metric giữa điều tra chỉ để biểu đồ dễ nhìn.

## 7. Nhánh ghi đè, xóa và mất một phần dữ liệu

### 7.1. Key còn nhưng trạng thái cũ đã mất

Một writer cũ có thể hoàn thành muộn:

```text
A đọc nguồn ở version 7
B đọc nguồn ở version 8
B SET cache version 8
A SET cache version 7
```

Redis không tự biết version 8 mới hơn nếu code chỉ SET một payload. Người dùng thấy dữ liệu “quay lại” hoặc mất cập nhật, dù key luôn tồn tại.

Giải pháp thuộc hợp đồng cache/write: version, generation, kiểm tra điều kiện hoặc quy trình invalidation phù hợp. Tăng TTL không sửa thứ tự ghi sai.

### 7.2. Xóa có thể nằm sau một API tưởng chỉ đọc

Tìm các đường:

- DEL/UNLINK hoặc cache eviction từ ứng dụng.
- GETDEL hay API get-and-delete.
- Job cleanup, logout, revoke token, xử lý công việc hoàn tất.
- Script/function/transaction có thao tác xóa.
- Test/admin tool chạy nhầm môi trường.
- FLUSHDB/FLUSHALL hoặc restore/import thay dataset.

GETDEL đọc rồi xóa String trong một command, khác GET. Xem [GETDEL](https://redis.io/docs/latest/commands/getdel/).

Không chỉ tìm một lệnh DEL đúng key trong source hiện tại; phiên bản ứng dụng cũ, background worker và công cụ vận hành cũng có thể là writer.

### 7.3. Field/member mất khác key mất

HDEL field cuối làm Hash key bị loại. Với một số collection, lấy/xóa phần tử cuối cũng khiến key không còn. Xem [HDEL](https://redis.io/docs/latest/commands/hdel/).

Stream có thể mất entry do trim mà key vẫn tồn tại. XTRIM thực thi retention trên entry, không phải expiration của toàn key. Xem [XTRIM](https://redis.io/docs/latest/commands/xtrim/).

Vì vậy, TYPE còn đúng và PTTL -1 không chứng minh entry/member nghiệp vụ còn đầy đủ. Cần đọc cardinality và các ID/field liên quan bằng lệnh có giới hạn.

### 7.4. Collision namespace và tên key thiếu ngữ cảnh

Một key `user:42` có thể bị hai tenant/service cùng sử dụng nếu key builder thiếu tenant hoặc domain. Prefix có ý nghĩa cần được quy định giữa tất cả writer.

Chốt ownership gồm:

```text
service/domain
environment
tenant
data purpose
schema/namespace version
entity ID
type Redis và format
policy TTL/eviction
```

Không nhất thiết nhét mọi trường vào từng key, nhưng phải có cách phân biệt rõ trách nhiệm để tránh hai hợp đồng dùng cùng byte key.

## 8. Restart và restore có thể đưa dataset về trạng thái khác

### 8.1. RDB là trạng thái tại một thời điểm

Ví dụ:

```text
12:00 snapshot thành công
12:02 tạo key A
12:03 xóa key B
12:05 sự cố; phục hồi snapshot 12:00
```

A có thể không xuất hiện vì chưa có trong snapshot. B có thể xuất hiện lại nếu còn hợp lệ theo deadline, vì snapshot được tạo trước thao tác xóa.

Đây không phải Redis ngẫu nhiên chọn key để mất. Nó là kết quả phục hồi một trạng thái quá khứ. Khi đánh giá, phải xét cả dữ liệu mất mới và dữ liệu cũ bị hồi sinh.

### 8.2. AOF và cấu hình load phải được xác minh

AOF thường giảm cửa sổ mất dữ liệu so với snapshot thưa, nhưng mức bảo vệ phụ thuộc policy sync và lỗi thực tế. Không suy mọi ACK đều còn sau crash.

Nếu cả RDB và AOF bật, cần biết nguồn được Redis dùng khi khởi động. Với Redis 7+, AOF có thể gồm manifest, base và incremental file, không chỉ một file đơn.

Kiểm tra log startup, cấu hình hiệu lực, đường mount, bộ file và bản backup cụ thể. Tham chiếu [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).

### 8.3. Đường dữ liệu sai có thể tạo instance rỗng

Sau redeploy, Redis có thể đang dùng thư mục khác hoặc volume mới/rỗng. Tiến trình chạy khỏe không chứng minh đã mount đúng dữ liệu cũ.

Đối chiếu identity volume, path cấu hình, log load, số lượng key theo phạm vi và thời điểm thay đổi triển khai. Không copy file vào vị trí đoán từ tên container rồi restart để thử.

Nếu persistence trước đó lỗi kéo dài, file còn lại có thể rất cũ. Một lần restart lúc này làm khoảng khác biệt RAM/disk trở thành tác động thực tế.

### 8.4. Restore toàn bộ là thay đổi trạng thái lớn

Restore một backup không đơn thuần “thêm key còn thiếu”. Nó có thể mang value cũ, TTL cũ, dữ liệu đã bị xóa và trạng thái consumer/counter cũ trở lại.

Với cache có nguồn chuẩn, rebuild có thể phù hợp hơn restore snapshot cũ. Với session, queue, lock hoặc ledger, phải xét deadline, idempotency, side effects và đối soát nghiệp vụ trước khi đưa dữ liệu trở lại.

## 9. Failover và đọc replica

Replication Redis thông thường bất đồng bộ. Một primary có thể đã trả ACK nhưng replica được promote chưa nhận thay đổi đó. Sau failover, key mới nhất có thể không có trên primary mới.

Ngược lại, nếu chỉ reader dùng replica trễ, key có thể vẫn tồn tại trên primary hiện hành; đây là vấn đề read consistency trong khoảng thời gian đó.

Thu timeline:

```text
ghi được ACK ở node nào, lúc nào
replication link/lag và offset quan sát được
sự kiện disconnect/failover/promotion
client cập nhật topology khi nào
đọc miss ở node/role nào
```

Offset/lag là bằng chứng hỗ trợ, không phải bản ghi per-key. Xem [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

Không tự ghi lại mọi miss vào primary mới từ một bản local cũ. Một bản cũ có thể ghi đè dữ liệu hợp lệ hoặc hồi sinh trạng thái đã hết hạn. Phương án phải dựa trên nguồn chuẩn và version.

## 10. Xây timeline và chọn bằng chứng đúng mức

### 10.1. Quy trình điều tra một key đã biết

1. Giữ lỗi/giá trị trả về gốc; xác nhận không bị ứng dụng che.
2. Xác định endpoint, node/role, database và key bytes.
3. Đọc TYPE, PTTL; chỉ đọc value/field cần thiết và được phép.
4. Đối chiếu mốc ghi thành công cuối, writer, TTL yêu cầu và kết quả conditional write.
5. Xem delta expired/evicted, policy memory và thời điểm restart/failover.
6. Kiểm tra log triển khai, cleanup, persistence và restore.
7. Phân loại nguyên nhân có bằng chứng, giả thuyết còn thiếu dữ liệu và phạm vi tác động.
8. Sửa nguyên nhân rồi mới rebuild/restore theo kế hoạch.

Không thêm PERSIST, EXPIRE hay SET vào giữa điều tra chỉ để giữ key lại mà không ghi nhận việc đó. Chính công cụ chẩn đoán có thể làm thay đổi triệu chứng và vòng đời dữ liệu.

### 10.2. Keyspace notification hữu ích nhưng không là audit log

Có thể quan sát expired/evicted và các sự kiện cần thiết qua keyspace notifications. Ví dụ cấu hình lab cho keyevent expiration/eviction:

```text
CONFIG SET notify-keyspace-events Exe
PSUBSCRIBE __keyevent@0__:expired __keyevent@0__:evicted
```

Chỉ bật cấu hình quan sát theo phạm vi đã thiết kế; thu tên key cũng có thể liên quan dữ liệu nhạy cảm.

Thông báo dùng Pub/Sub nên subscriber mất kết nối có thể mất sự kiện. Expired event xuất hiện khi Redis thực sự phát hiện/xóa key hết hạn, không được đảm bảo đúng thời khắc TTL về zero. Trong Cluster, cần quan sát các node liên quan, không giả định một subscription bao trùm toàn bộ. Xem [Redis keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/).

Không có event không chứng minh key chưa expired/evicted. Event cũng không tự cung cấp đầy đủ writer, payload cũ hoặc lịch sử generation.

### 10.3. MONITOR không phải máy quay quá khứ

MONITOR quan sát command khi công cụ đang chạy, có overhead và có thể lộ thông tin truy cập. Không bật lâu trên production như phương án mặc định, cũng không mong nó cho biết lệnh xảy ra hôm qua. Xem [MONITOR](https://redis.io/docs/latest/commands/monitor/).

Để truy nguyên writer, telemetry có chủ đích ở ứng dụng thường hữu ích hơn: namespace/purpose, writer version, operation, requested TTL, result và correlation ID. Không log toàn payload hoặc dùng từng key làm label metric cardinality cao.

Commandstats/counter tổng hỗ trợ tìm pattern nhưng không thay audit per-key. Một lần DEL tăng không chỉ ra service nào xóa key cần điều tra.

## 11. Khôi phục có kiểm soát và bảo toàn deadline

### 11.1. Xác định dữ liệu được phép tái tạo

Trước khi sửa, hỏi:

```text
Nguồn chuẩn là gì?
Dữ liệu mất có thể rebuild hay là trạng thái không tái tạo được?
Có writer đang hoạt động không?
Có dữ liệu mới hơn tại đích không?
Deadline cũ còn hợp lệ không?
Khôi phục có phát lại một công việc/side effect không?
Nếu sai, rollback và đối soát thế nào?
```

Cache profile có thể rebuild từ database theo version hiện tại. Token hết hạn, lock cũ hoặc task đã xử lý không thể được hồi sinh như một bản cache thông thường.

### 11.2. Restore trước vào môi trường tách biệt

Kiểm tra backup trên instance phục hồi riêng: phiên bản/module, type, schema, keyspace và TTL. Từ đó lựa chọn dữ liệu cần đối soát, thay vì nạp toàn bộ backup lên môi trường đang có ghi mới.

Nếu phải nhập dữ liệu về hệ thống phục vụ, cần kiểm soát writer, version/CAS, conflict policy và phạm vi. REPLACE không có nghĩa “chỉ thay nếu bản đích cũ hơn”; nó có thể đè dữ liệu mới.

### 11.3. DUMP không mang expiration

DUMP tạo biểu diễn binary của value, không kèm thời hạn hết hạn. Đọc DUMP rồi RESTORE với TTL 0 có thể biến dữ liệu vốn có deadline thành key không hạn. Xem [DUMP](https://redis.io/docs/latest/commands/dump/).

Nếu quy trình cần giữ TTL/deadline, phải thu và xử lý metadata riêng, đồng thời giải quyết race giữa đọc value và đọc thời hạn. Hai command tách rời có thể quan sát hai generation khác nhau.

### 11.4. RESTORE và thời gian tương đối/tuyệt đối

RESTORE nhận TTL bằng milliseconds; 0 là không đặt expiration. ABSTTL diễn giải tham số thời gian thành Unix milliseconds tuyệt đối ở phiên bản hỗ trợ. REPLACE quyết định xử lý key đích đã tồn tại. Xem [RESTORE](https://redis.io/docs/latest/commands/restore/).

Ví dụ một key còn 10 phút khi chụp nhưng đã chờ 8 phút mới nhập. Đặt lại TTL 10 phút sẽ kéo dài deadline khoảng 8 phút nếu không có điều chỉnh.

Giữ deadline tuyệt đối có thể tránh gia hạn ngoài ý muốn, nhưng vẫn phải xử lý clock, key đã hết hạn và cập nhật cạnh tranh. Nếu deadline đã qua, không tự chuyển TTL thành 0 để làm import thành công.

Không sửa trực tiếp binary payload bằng công cụ text hoặc copy một chuỗi hiển thị escaped rồi giả định đó là byte gốc.

## 12. Ví dụ Java giảm lỗi key và TTL

Ví dụ sau dành riêng cho cache String UTF-8 thông qua StringRedisTemplate, có nguồn chuẩn bên ngoài. Key builder và khoảng TTL là policy minh họa, không phải quy định chung cho session/lock/queue.

```java
import java.time.Duration;
import java.util.Objects;
import java.util.Optional;
import java.util.regex.Pattern;

import org.springframework.data.redis.core.StringRedisTemplate;

public final class ProfileCache {
    private static final Pattern ID =
        Pattern.compile("[a-zA-Z0-9_-]{1,64}");

    private final StringRedisTemplate redis;

    public ProfileCache(StringRedisTemplate redis) {
        this.redis = Objects.requireNonNull(redis);
    }

    public void put(
            String tenant, String profileId,
            String value, Duration ttl) {
        Objects.requireNonNull(value);
        Objects.requireNonNull(ttl);
        if (ttl.compareTo(Duration.ofMillis(1)) < 0
                || ttl.compareTo(Duration.ofDays(7)) > 0) {
            throw new IllegalArgumentException("TTL outside cache policy");
        }
        redis.opsForValue().set(key(tenant, profileId), value, ttl);
    }

    public Optional<String> get(String tenant, String profileId) {
        return Optional.ofNullable(
            redis.opsForValue().get(key(tenant, profileId)));
    }

    private static String key(String tenant, String profileId) {
        if (tenant == null || !ID.matcher(tenant).matches()
                || profileId == null || !ID.matcher(profileId).matches()) {
            throw new IllegalArgumentException("Invalid cache identity");
        }
        return "app:profile-cache:v2:" + tenant + ":" + profileId;
    }
}
```

Ở đây value và TTL được yêu cầu trong cùng thao tác set có timeout; không có bước set rồi expire riêng. Duration giúp bộc lộ đơn vị ở tầng Java; giới hạn TTL loại bớt zero/âm và giá trị lệch lớn so với policy.

API tương ứng được mô tả tại [ValueOperations 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/core/ValueOperations.html). Ví dụ dùng luồng đồng bộ bình thường, không dựa trên giá trị placeholder trong pipeline/transaction.

Những điều vẫn cần thiết:

- Khai báo rõ bean/factory và môi trường kết nối.
- Quy định format value và schema bên trong String.
- Xử lý lỗi ghi/đọc; không đổi mọi exception thành Optional.empty.
- Ngăn writer cũ ghi đè version mới nếu ứng dụng có yêu cầu đó.
- Chấp nhận và kiểm soát miss do eviction nếu đây là cache.
- Có nguồn rebuild, giới hạn tải và policy freshness.

Hàm get chỉ đọc, không sliding TTL. Nếu nghiệp vụ cần sliding expiration, chọn API tương ứng và kiểm soát cả giới hạn sống tuyệt đối; không lén thêm refresh vào mọi đường đọc rồi thay hợp đồng.

## 13. Kiểm chứng và phòng tái diễn

### 13.1. Kiểm tra hợp đồng thay vì chỉ happy path

Các ca kiểm tra có giá trị:

| Ca | Điều cần chứng minh |
|---|---|
| Ghi cùng TTL | Deadline/đơn vị đúng trong khoảng dung sai |
| SET cập nhật | Giữ, bỏ hay refresh TTL theo policy đã chọn |
| HSET trên key có TTL | Field mới không được hiểu nhầm là key mới sống lâu hơn |
| Hai writer cạnh tranh | Generation mới không bị TTL/cleanup cũ tác động sai |
| Conditional write không ghi | Ứng dụng không báo thành công giả |
| Cache bị eviction | Miss được rebuild có giới hạn, không mất nguồn chuẩn |
| Restart/restore | Dữ liệu và deadline phù hợp RPO, không hồi sinh trạng thái cấm |
| Đọc replica | Có policy consistency phù hợp, không gộp lag với mất dữ liệu |
| Lỗi codec/timeout | Không bị che thành miss |
| Version keyspace mới/cũ | Rollout không đọc nhầm hoặc bỏ quên dữ liệu cần chuyển |

Không assert TTL phải đúng một con số milliseconds tuyệt đối sau network I/O. Dùng khoảng hợp lý, deadline hoặc poll có timeout; vẫn phải đủ chặt để phát hiện nhầm đơn vị.

Không thử eviction bằng cách hạ maxmemory trên instance dùng chung. Dựng môi trường riêng và tải giới hạn; đừng phụ thuộc thứ tự chính xác của thuật toán xấp xỉ.

### 13.2. Theo dõi triệu chứng gắn với mục đích dữ liệu

Theo dõi miss rate, expiration/eviction delta, lỗi ghi, tuổi dữ liệu/version, policy memory, identity node và sự kiện restore/failover.

Miss tăng có thể do TTL quá ngắn, working set lớn, cache cold sau deploy hoặc đọc nhầm namespace. Cần nối metric với timeline, không tự tăng maxmemory hoặc TTL cho mọi trường hợp.

Với dữ liệu không được phép mất do eviction, thiết kế tách trách nhiệm và quản lý bộ nhớ ngay từ đầu. Backup, replication, TTL và eviction giải quyết các vấn đề khác nhau; có một cơ chế không tự bù cho cấu hình sai của cơ chế khác.

### 13.3. Bài thực hành điều tra

Trên instance và namespace thử nghiệm riêng:

1. Tạo String có PX ngắn, ghi PTTL trước/sau hạn và giải thích -1/-2.
2. SET lại key có TTL, so sánh không option với giữ TTL hoặc đặt timeout mới.
3. Cập nhật field Hash khi TTL cấp key gần hết, giải thích field vừa ghi vẫn mất.
4. Tái hiện timeline hai writer với EXPIRE tách rời, rồi đổi sang ghi value/TTL cùng command.
5. Quan sát eviction trên instance riêng, phân biệt delta eviction với expiration.
6. Tạo ghi đè version cũ và sửa bằng policy cạnh tranh phù hợp.
7. Phục hồi một backup vào instance riêng, đối chiếu dữ liệu mới thiếu và dữ liệu cũ xuất hiện lại.
8. Thiết kế import giữ deadline và tránh đè bản mới, gồm trường hợp deadline đã qua.
9. Viết hồ sơ kết luận với bằng chứng, giới hạn chắc chắn và phương án phòng tái diễn.

Mẫu hồ sơ:

```text
Dữ liệu/key/field/entry nào được báo mất:
Endpoint, node, role, database, key bytes:
Lần ghi thành công cuối và generation:
TTL/deadline yêu cầu và quan sát:
Eviction policy, counter delta, node identity:
Writer/cleanup/overwrite liên quan:
Restart/failover/backup/restore timeline:
Nguyên nhân có bằng chứng và điểm còn chưa rõ:
Nguồn phục hồi, conflict policy và deadline:
Bằng chứng sau sửa và kiểm tra phòng tái diễn:
```

Mục tiêu là giải thích được một thay đổi trạng thái cụ thể: hết deadline, bị loại do bộ nhớ, bị writer thay/xóa hay được thay bằng trạng thái phục hồi. Một kết quả miss hiện tại chỉ là điểm bắt đầu của điều tra.
