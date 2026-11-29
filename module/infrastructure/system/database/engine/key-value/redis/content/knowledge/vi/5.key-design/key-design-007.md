# Cơ sở dữ liệu logic, `SELECT` và giới hạn trong Redis Cluster

## 1. Bài toán thiết kế: cùng một Redis có thể chứa nhiều không gian khóa?

Redis là hệ quản trị dữ liệu khóa–giá trị trong bộ nhớ, có các kiểu String, Hash, Set, Sorted Set, Streams và những cơ chế như TTL, lưu bền, replication, giao dịch. Khi tổ chức dữ liệu cache hoặc trạng thái phiên làm việc, chúng ta cần quyết định **khóa nào thuộc cùng một không gian tên**, thao tác nào được phép tác động đến chúng và cách bố trí đó có còn hoạt động khi hệ thống chuyển sang Redis Cluster hay không.

Ở chế độ Redis **standalone**, một Redis server có thể cung cấp nhiều *logical database* (cơ sở dữ liệu logic), đánh số nguyên từ `0`. Mỗi database có tập khóa riêng. Lệnh `SELECT` chọn database mà một **kết nối** đang thao tác. Ví dụ hai khóa cùng tên `user:42` ở database 0 và database 1 là hai khóa độc lập.

Tuy nhiên, đây không phải các Redis server độc lập: các database logic nằm trong cùng tiến trình, cùng chia sẻ tài nguyên và nhiều thiết lập vận hành. Đặc biệt, **Redis Cluster chỉ hỗ trợ database 0**. Vì vậy, khi thiết kế khóa cho một hệ thống có thể mở rộng sang Cluster, cần xem việc phân chia database logic như một lựa chọn có giới hạn, không phải nền tảng bắt buộc của kiến trúc.

**Mục tiêu học tập**

- Hiểu database logic là gì, database mặc định và cách `SELECT` thay đổi phạm vi lệnh.
- Kiểm chứng sự khác biệt giữa các database qua `SET`, `GET`, `DBSIZE`, `SCAN` và `INFO keyspace`.
- Hiểu giới hạn của database logic về tài nguyên, bảo mật, kết nối, sao lưu và vận hành.
- Giải thích vì sao Redis Cluster không dùng `SELECT` để phân vùng dữ liệu.
- Thiết kế namespace của khóa tương thích với standalone, Sentinel và Cluster; nhận biết rủi ro khi chuyển từ nhiều database logic sang Cluster.

## 2. Database logic trong Redis standalone hoạt động ra sao?

Một máy chủ Redis standalone thường được cấu hình `databases 16`: có các database mang chỉ số **0 đến 15**. Đây là giá trị mặc định thường gặp, **không phải giới hạn bất biến**: số lượng database phụ thuộc cấu hình thực tế. Kết nối mới bắt đầu ở **database 0**, trừ khi client chọn database khác theo cấu hình hoặc gửi `SELECT` sau khi kết nối.

Hình dung sơ đồ:

```text
Redis standalone (một tiến trình, một vùng tài nguyên chung)
│
├── DB 0
│   ├── user:42             -> "An"
│   └── cart:42             -> {...}
│
├── DB 1
│   ├── user:42             -> "Bình"
│   └── session:42          -> "..."
│
└── DB 2 ... DB N-1

Tất cả vẫn dùng chung: maxmemory, tài nguyên CPU,
cấu hình máy chủ, chính sách lưu bền và cơ chế eviction.
```

Lưu ý rằng tên `user:42` **không mang theo chỉ số database**. Cặp *(chỉ số database, tên khóa)* mới xác định vị trí logic của khóa trong một Redis standalone. Các lệnh truy cập khóa thông thường chỉ tác động đến database mà kết nối hiện tại đang chọn; những lệnh quản trị phạm vi toàn instance như `FLUSHALL` là ngoại lệ.

| Thuộc tính | Các database logic trong một Redis standalone |
| --- | --- |
| Không gian tên khóa | Riêng theo từng database: DB 0 và DB 1 có thể cùng có `user:42`. |
| Giá trị, kiểu dữ liệu, TTL | Mỗi khóa của từng database có giá trị, kiểu và thời gian hết hạn riêng. |
| Số lượng khóa và quét khóa | `DBSIZE`, `SCAN`, `KEYS` hoạt động trong database đang được chọn. |
| Bộ nhớ và eviction | Dùng chung giới hạn bộ nhớ và chính sách eviction của Redis instance. |
| CPU, event loop, cấu hình | Dùng chung tiến trình và năng lực phục vụ của server. |
| Lưu bền, sao chép và khôi phục | Thuộc phạm vi của Redis instance, không tạo đơn vị sao lưu/replica độc lập cho từng DB. |
| Cô lập quyền truy cập | Không phải ranh giới bảo mật dành cho các tenant hay môi trường không tin cậy nhau. |

Việc có nhiều database logic thuận tiện cho ứng dụng nhỏ hoặc môi trường phát triển khi cần tách các tập khóa đơn giản. Nó không tự cấp thêm bộ nhớ, CPU, khả năng mở rộng ngang hay khả năng chịu lỗi.

## 3. Lệnh `SELECT`: chọn database theo từng kết nối

Cú pháp:

```redis
SELECT index
```

`index` là số nguyên không âm, phải nằm trong tập database được máy chủ cấu hình. `SELECT` làm thay đổi database hiện tại của **kết nối TCP đó**, không đổi database mặc định của cả máy chủ, và không đổi database trên các kết nối khác.

Thực hành trên **Redis standalone thử nghiệm**, có DB 0 và DB 1. Các dòng dưới đây là các lời gọi gửi trong cùng một phiên `redis-cli`:

```redis
SELECT 0
SET demo:user:42 "An"
GET demo:user:42
SELECT 1
GET demo:user:42
SET demo:user:42 "Binh"
GET demo:user:42
SELECT 0
GET demo:user:42
```

Kết quả quan sát mong đợi:

| Lệnh tại thời điểm đó | Database đang chọn | Kết quả mong đợi |
| --- | --- | --- |
| `SET demo:user:42 "An"` | 0 | `OK` |
| `GET demo:user:42` | 0 | `"An"` |
| `GET demo:user:42` ngay sau `SELECT 1` | 1 | Giá trị rỗng (`nil`) nếu khóa chưa tồn tại ở DB 1. |
| `SET demo:user:42 "Binh"` | 1 | `OK` |
| `GET demo:user:42` | 1 | `"Binh"` |
| `GET demo:user:42` ngay sau `SELECT 0` | 0 | `"An"` |

Trong `redis-cli`, dấu nhắc tương tác thường hiển thị chỉ số database hiện tại, ví dụ `127.0.0.1:6379[1]>`. Khi dùng `redis-cli` ở chế độ một lệnh, có thể chỉ định database qua tùy chọn `-n`:

```bash
redis-cli -n 0 GET demo:user:42
redis-cli -n 1 GET demo:user:42
```

**Một phiên kết nối mới không kế thừa lựa chọn `SELECT 1` của phiên cũ.** Nếu ứng dụng dùng connection pool, mỗi kết nối trong pool có trạng thái database riêng. Gửi `SELECT` tùy hứng trên một kết nối được tái sử dụng có thể khiến request tiếp theo đọc nhầm database. Nên khai báo database khi cấu hình client hoặc pool, cố định theo ứng dụng, thay vì chuyển database trong luồng xử lý mỗi request.

Nếu `SELECT` nhận chỉ số không tồn tại, server trả lỗi và lựa chọn database của kết nối không được thay đổi thành một chỉ số không hợp lệ. Không giả định mọi máy chủ đều có DB 1: một số cấu hình chỉ có DB 0, và Redis Cluster cũng không hỗ trợ chuyển sang DB khác.

### Database là thuộc tính của kết nối, không phải của lệnh `GET` hoặc tên khóa

Sơ đồ tình huống:

```text
Connection A ── SELECT 0 ── GET user:42 ──> DB 0
Connection B ── SELECT 1 ── GET user:42 ──> DB 1
Connection C ── kết nối mới ── GET user:42 ──> DB 0 (mặc định)
```

Hai connection chạy cùng lệnh `GET user:42` có thể nhận hai giá trị khác nhau mà không có xung đột, bởi chúng đang chọn hai database khác nhau.

## 4. Kiểm tra database, số lượng khóa và phạm vi các lệnh

### Xem cấu hình và thông tin database

Trên môi trường quản trị phù hợp:

```redis
CONFIG GET databases
INFO keyspace
```

`CONFIG GET databases` thường hiển thị số database đã cấu hình trên server; dịch vụ quản lý Redis có thể hạn chế quyền dùng `CONFIG`. `INFO keyspace` cung cấp thống kê tổng quan cho các database có dữ liệu, ví dụ:

```text
# Keyspace
db0:keys=1200,expires=980,avg_ttl=45000
db1:keys=75,expires=60,avg_ttl=250000
```

Các con số trên chỉ là minh họa. `INFO keyspace` không phải danh sách mọi tên khóa, cũng không bảo đảm mọi database rỗng đều có dòng hiển thị. `expires` là số khóa có TTL tại thời điểm lấy mẫu; `avg_ttl` là chỉ số thống kê TTL trung bình do máy chủ báo.

### Đếm và duyệt khóa trong database đang chọn

```redis
SELECT 1
DBSIZE
SCAN 0 MATCH demo:* COUNT 100
```

- `DBSIZE` trả số khóa của database đang chọn, không phải số khóa trên toàn bộ các DB.
- `SCAN` trả một **cursor tiếp theo** và một danh sách khóa. Cần tiếp tục gọi `SCAN <cursor>` cho đến khi cursor quay về `0` để duyệt một vòng hoàn chỉnh. `COUNT 100` chỉ là gợi ý lượng công việc, không bảo đảm mỗi lần có đúng 100 khóa.
- `SCAN` là công cụ quét tăng dần, thường phù hợp hơn `KEYS demo:*` trên máy chủ nhiều dữ liệu. Trong khi dữ liệu thay đổi, kết quả quét có thể lặp khóa hoặc phản ánh trạng thái biến động; bộ gọi phải xử lý điều đó.
- `TTL demo:user:42` cũng chỉ xem TTL của khóa trong database đang chọn. Cùng một tên khóa ở DB 0 và DB 1 có thể có TTL khác nhau.

Các lệnh có phạm vi và mức tác động khác nhau:

| Lệnh | Phạm vi trong standalone | Điểm cần chú ý |
| --- | --- | --- |
| `GET`, `SET`, `DEL`, `EXPIRE`, `TTL` | Khóa thuộc DB đang chọn. | Các lệnh thông thường không nhận thêm tham số DB. |
| `DBSIZE`, `SCAN`, `KEYS` | DB đang chọn. | `SCAN` cần duyệt cursor đầy đủ. |
| `FLUSHDB` | Xóa các khóa của DB đang chọn. | Lệnh phá hủy dữ liệu; chỉ thực hiện khi có quy trình và xác định đúng mục tiêu. |
| `FLUSHALL` | Xóa các khóa thuộc mọi DB của Redis instance. | Có phạm vi rộng hơn `FLUSHDB`; phân DB không bảo vệ trước lệnh này. |
| `INFO keyspace` | Thống kê nhiều DB trên server. | Không giới hạn ở DB của kết nối như `DBSIZE`. |
| `SELECT` | Đổi DB hiện tại của kết nối. | Không di chuyển, sao chép hay đổi tên các khóa. |

Nếu một Redis được nhân bản bằng replication/Sentinel, dữ liệu và lựa chọn cấu hình database thuộc cùng một Redis instance/nhóm replica. Sentinel giám sát và điều phối failover; nó không biến các database logic thành những shard độc lập.

## 5. Vì sao database logic không phải biện pháp cô lập hệ thống?

Phân chia DB 0 cho cache và DB 1 cho session nghe có vẻ giống hai dịch vụ độc lập, nhưng chúng vẫn có liên hệ mạnh về vận hành:

1. **Bộ nhớ chung:** dữ liệu DB 1 có thể gây áp lực lên `maxmemory`, làm tăng eviction hoặc lỗi ghi ở cả hệ thống theo chính sách cấu hình. TTL là thuộc tính từng khóa, còn chính sách eviction và giới hạn bộ nhớ là của instance.
2. **Tài nguyên chung:** nhiều thao tác nặng ở một DB có thể ảnh hưởng độ trễ các DB khác vì cùng dùng tài nguyên xử lý và mạng của máy chủ.
3. **Lưu bền/chịu lỗi chung:** RDB, AOF, replication và sự cố instance ảnh hưởng các database logic; không thể coi từng DB là đơn vị phục hồi hoàn toàn độc lập.
4. **Quyền hạn không tách tuyệt đối:** `SELECT` thay đổi ngữ cảnh truy cập; database index không tự tạo tài khoản, vai trò hoặc ranh giới bảo mật giữa tenant. Redis ACL cho phép kiểm soát lệnh, mẫu khóa và một số tài nguyên khác; cần thiết kế quyền thực tế thay vì tin rằng mỗi DB là một tenant được cách ly.
5. **Thao tác quản trị phạm vi rộng:** một quyền quản trị như `FLUSHALL` vẫn có thể ảnh hưởng đến mọi DB trong instance.

Nếu ứng dụng có yêu cầu tách môi trường production/staging, tách khách hàng không tin cậy nhau, mức SLA khác nhau hoặc nhu cầu cấp phát tài nguyên riêng, hãy xem xét **Redis instance/cluster riêng** cùng chính sách kết nối, ACL và hạ tầng phù hợp. Database logic không thay thế các cơ chế đó.

## 6. Redis Cluster: chỉ có database 0

Redis Cluster phân phối khóa của toàn bộ cụm theo **16.384 hash slot**. Các node chính (master/primary) chịu trách nhiệm những tập slot; replica sao chép dữ liệu của primary tương ứng. Một khóa được định tuyến dựa trên hash slot của **tên khóa**, không dựa trên một chỉ số database logic tùy chọn.

```text
Redis Cluster — một không gian khóa logic (DB 0)

Key: cart:42             ─┐
Key: session:42          ─┼── tính hash slot từ tên khóa
Key: inventory:SKU-99    ─┘
                               │
               ┌───────────────┼───────────────┐
               v               v               v
         Primary A        Primary B        Primary C
         một dải slot     một dải slot     một dải slot

Không có SELECT 1 để tạo một không gian khóa thứ hai.
```

Điểm cốt lõi:

- **Redis Cluster hỗ trợ DB 0, không hỗ trợ cơ chế chọn nhiều logical DB bằng `SELECT`.** Không dùng `SELECT 1` trong ứng dụng kết nối Cluster; máy chủ sẽ từ chối vì Cluster không có DB 1.
- Các khóa đặt tại những node khác nhau vẫn thuộc **cùng một không gian khóa DB 0 của toàn cluster**. Slot là cơ chế phân phối và định tuyến, không tương đương DB index.
- Với thao tác liên quan nhiều khóa, một số lệnh yêu cầu tất cả khóa nằm trong **cùng hash slot**; ví dụ `MGET a b` có thể lỗi `CROSSSLOT` nếu `a` và `b` thuộc hai slot khác nhau.
- Một Cluster client thường tự tìm node chứa slot, xử lý chuyển hướng `MOVED` và trường hợp `ASK` khi tái phân bổ slot. Không dùng `SELECT` để chọn node hoặc phân vùng.

Ví dụ đối chiếu trên **Redis Cluster thử nghiệm**:

```redis
SELECT 1
```

Lệnh chuyển sang DB 1 không hợp lệ trong Cluster. Thông báo cụ thể phụ thuộc Redis/client, thường cho biết `SELECT` không được phép trong cluster mode. Mọi ứng dụng kết nối Cluster cần hoạt động với DB 0 theo đúng cách client hỗ trợ.

### Hash tag giải quyết yêu cầu nhiều khóa cùng slot, không tạo DB riêng

Redis Cluster có quy tắc *hash tag*: nếu tên khóa chứa một cặp ngoặc nhọn hợp lệ, phần nằm trong `{...}` được dùng để xác định hash slot. Ví dụ:

```text
shop:{customer:42}:cart
shop:{customer:42}:profile
shop:{customer:42}:points
```

Ba khóa cùng hash tag `{customer:42}` nên cùng slot, dù các hậu tố khác nhau. Khi thao tác nhiều khóa hợp lệ với Cluster, có thể kiểm tra vị trí slot qua:

```redis
CLUSTER KEYSLOT shop:{customer:42}:cart
CLUSTER KEYSLOT shop:{customer:42}:profile
```

Hai lời gọi sẽ trả cùng số slot trên cùng cấu hình hashing của Cluster. Tuy nhiên, **không** đặt mọi khóa trong hệ thống vào chung một hash tag: điều đó dồn toàn bộ tải vào một slot và làm mất lợi ích phân phối dữ liệu. Chỉ nhóm các khóa thực sự cần thao tác cùng slot, chẳng hạn nhiều khóa của một đơn hàng hoặc khách hàng khi yêu cầu nghiệp vụ đòi hỏi.

## 7. Thiết kế tên khóa để dùng được trong standalone lẫn Cluster

Thay vì phụ thuộc vào DB 1, DB 2 để phân biệt loại dữ liệu, dùng namespace có cấu trúc ngay trong **tên khóa**, ví dụ:

```text
<application>:<environment>:<domain>:<entity-id>[:<attribute>]
```

Minh họa:

```text
checkout:prod:cart:42
checkout:prod:session:42
checkout:staging:cart:42
catalog:prod:product:SKU-99
```

Quy tắc đặt tên cần nhất quán giữa mã Java, TTL, key pattern của ACL, quy trình dọn cache và công cụ chẩn đoán.

| Quy tắc | Lý do | Ví dụ |
| --- | --- | --- |
| Dùng prefix ổn định của ứng dụng hoặc miền dữ liệu. | Dễ xác định chủ sở hữu và tránh va chạm tên. | `checkout:cart:42` |
| Đặt environment trong prefix khi có lý do vận hành. | Giúp nhận biết dữ liệu; môi trường cần cách ly mạnh vẫn nên dùng instance riêng. | `checkout:dev:cart:42` |
| Chọn định danh duy nhất, escape/encode ký tự đặc biệt khi cần. | Tránh nhầm lẫn giữa các thành phần tên. | `catalog:product:SKU-99` |
| Định nghĩa rõ kiểu dữ liệu và TTL theo nhóm khóa. | Giảm lỗi `WRONGTYPE`, dữ liệu lưu vô hạn ngoài ý muốn. | `session:42` có TTL theo phiên. |
| Dùng hash tag có chủ đích khi cần nhiều khóa cùng slot. | Thỏa giới hạn lệnh nhiều khóa trong Cluster. | `shop:{order:901}:items` |
| Không lấy thứ tự quét `SCAN` làm cơ chế truy vấn nghiệp vụ. | `SCAN` không bảo đảm sắp xếp, không phải chỉ mục tìm kiếm theo thuộc tính. | Dùng Set/Sorted Set hoặc cấu trúc thích hợp khi cần truy vấn. |

**Ví dụ chọn thiết kế:**

- Một cache nhẹ trên Redis standalone không có kế hoạch sử dụng Cluster có thể chọn DB 1, nhưng cần cấu hình nhất quán cho toàn bộ kết nối và hiểu rõ giới hạn chia sẻ instance.
- Một hệ thống Java được dự kiến triển khai trên Redis Cluster nên bắt đầu với DB 0 cùng prefix như `order:prod:...`, kèm hash tag khi thực sự cần.
- Hai nhóm dịch vụ có yêu cầu cô lập nguồn lực hoặc an toàn dữ liệu rõ rệt nên được bố trí trên các Redis deployment riêng; prefix chỉ giúp tổ chức tên khóa.

## 8. Di chuyển từ nhiều database logic sang Redis Cluster

**Tình huống:** hệ thống đang dùng một Redis standalone:

```text
DB 0: user:42       -> "An"       (thông tin người dùng)
DB 1: user:42       -> "session"  (giá trị phiên đăng nhập)
```

Nếu đưa hai tập dữ liệu này vào **DB 0 của Redis Cluster** với tên khóa giữ nguyên, chúng sẽ **va chạm tên khóa**. Một database logic trong Cluster không thể chứa đồng thời hai khóa `user:42` với hai giá trị khác nhau.

Cần lập ánh xạ rõ ràng trước khi di chuyển:

| Nguồn | Khóa cũ | Khóa đích trên Cluster |
| --- | --- | --- |
| Standalone DB 0 | `user:42` | `app:account:user:42` |
| Standalone DB 1 | `user:42` | `app:session:user:42` |
| Standalone DB 1 | `login-token:99` | `app:session:login-token:99` |

Quy trình chuyển đổi ở mức thiết kế:

1. **Kiểm kê:** dùng `INFO keyspace` để thấy DB nào có dữ liệu; kiểm kê các nhóm khóa theo từng DB và kiểm tra mẫu qua `SCAN`, có giới hạn tốc độ để không gây áp lực quá lớn.
2. **Phân loại:** xác định namespace, kiểu dữ liệu, TTL, quan hệ khóa với nhau, chính sách bảo mật và những truy vấn nhiều khóa hiện có.
3. **Định nghĩa tên đích:** đảm bảo không trùng tên sau khi gộp vào DB 0, dự kiến hash tag cho các thao tác cần cùng slot.
4. **Lập phương án dữ liệu:** chuyển cả **giá trị, kiểu và TTL còn lại** khi cần. Không đặt lại mọi TTL thành cùng giá trị mặc định nếu yêu cầu nghiệp vụ phải giữ thời gian sống ban đầu.
5. **Cập nhật client Java:** bỏ DB index khác 0; cấu hình Cluster topology, định tuyến slot và cách xử lý lỗi chuyển hướng theo thư viện.
6. **Kiểm thử:** thực hiện trên môi trường thử nghiệm với các tình huống `CROSSSLOT`, khóa trùng tên, khóa hết hạn giữa lúc sao chép và thao tác có yêu cầu tính nguyên tử.
7. **Chuyển lưu lượng có kiểm soát:** lên kế hoạch đồng bộ thay đổi trong giai đoạn chuyển đổi, xác minh số lượng và nội dung theo từng nhóm dữ liệu, chuẩn bị rollback phù hợp.

Việc đọc dữ liệu ở các DB cũ cần chọn DB đúng trên kết nối tới standalone. Ví dụ các lệnh chỉ đọc:

```bash
redis-cli -n 0 --scan --pattern "user:*"
redis-cli -n 1 --scan --pattern "user:*"
```

Trong Cluster, muốn liệt kê **toàn bộ** khóa cần có chiến lược quét đủ các primary/node chứa slot; chạy `SCAN` trên một node không đồng nghĩa đã quét toàn cluster. Không sử dụng `KEYS *` trên production để thay thế việc lập kế hoạch di chuyển.

Không coi `MOVE key 1` trên standalone là cách di chuyển sang Cluster: `MOVE` xử lý giữa database logic của cùng Redis instance, không chuyển khóa sang một cụm khác.

## 9. Thiết lập database trong Java client và connection pool

Các Java client như Lettuce hoặc Jedis thường hỗ trợ chọn database khi tạo **kết nối standalone**. Ví dụ với Lettuce, URI có thể mang chỉ số DB:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public class StandaloneDbExample {
    public static void main(String[] args) {
        // Ví dụ chỉ dành cho Redis standalone trong môi trường học tập.
        RedisClient client = RedisClient.create("redis://localhost:6379/2");
        try {
            try (StatefulRedisConnection<String, String> connection =
                         client.connect()) {
                String key = "demo:course:redis";
                connection.sync().set(key, "standalone-db-2");
                System.out.println(connection.sync().get(key));
            }
        } finally {
            client.shutdown();
        }
    }
}
```

Phần `/2` trong URI yêu cầu kết nối vào DB 2 trên standalone. Chỉ dùng ví dụ khi server có DB 2 và tài khoản được cấp quyền cần thiết. Trên Redis Cluster, hãy dùng cấu hình Cluster client tương ứng, làm việc với **DB 0** và thiết kế prefix trong tên khóa; không cố thêm `/2` để tạo phân vùng.

Trong ứng dụng thực tế:

- Cấu hình DB index tại một nơi (cấu hình deployment/connection factory). Không `SELECT` lại tùy ý trên kết nối từ pool đang được request khác tái sử dụng.
- Đảm bảo các thành phần đọc và ghi cùng môi trường, cùng Redis deployment và cùng DB index. Một cache miss liên tục đôi khi do client ghi ở DB 1 nhưng client đọc ở DB 0.
- Kiểm tra client có chế độ Redis Cluster riêng, khả năng xử lý `MOVED`/`ASK` và hành vi của lệnh nhiều khóa; đừng dùng giả định của standalone cho Cluster.
- Khi đổi cấu hình DB, cần xử lý dữ liệu hiện hữu: đổi DB index không tự di chuyển khóa hoặc giữ lại nội dung cache ở database cũ.

## 10. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `SELECT 1` báo lỗi trên Redis Cluster. | Cluster chỉ hỗ trợ DB 0. | Bỏ phụ thuộc `SELECT`, thiết kế lại namespace và dùng client hỗ trợ Cluster. |
| `SELECT 2` lỗi trên standalone. | Server có thể cấu hình ít hơn 3 DB, hoặc tài khoản không có quyền. | Kiểm tra `CONFIG GET databases` khi được phép và phân biệt lỗi chỉ số với `NOPERM`. |
| `GET key` trả `nil` dù biết đã ghi. | Hai kết nối dùng DB khác nhau; tên khóa/prefix khác; TTL đã hết; khác deployment. | Kiểm tra DB index ở client, tên khóa, `TTL`, endpoint và log cấu hình. |
| `DBSIZE` và `INFO keyspace` không cùng số. | `DBSIZE` chỉ tính DB hiện tại, `INFO keyspace` thống kê nhiều DB; dữ liệu cũng có thể biến động. | So sánh đúng DB ở cùng thời điểm gần nhau. |
| Dữ liệu cache ở DB 0 bị ảnh hưởng khi DB 1 tăng tải. | Dùng chung bộ nhớ/CPU và chính sách eviction. | Đo `INFO memory`, độ trễ, eviction; chia deployment nếu cần cô lập. |
| Chuyển từ standalone nhiều DB sang Cluster bị mất/đè dữ liệu. | Các khóa cùng tên ở DB khác nhau va chạm khi gộp vào DB 0. | Chuẩn hóa prefix theo nguồn, lập mapping và xác minh trước khi nhập. |
| `MGET` trên Cluster báo `CROSSSLOT`. | Khóa nằm ở các hash slot khác nhau. | Kiểm tra slot, cân nhắc hash tag hoặc tách thao tác. |
| Quét một node Cluster cho ra thiếu khóa. | `SCAN` trên node không bao phủ toàn bộ các primary. | Duyệt các primary chứa slot với chiến lược quét phù hợp. |
| Ứng dụng Java bị đọc nhầm dữ liệu sau khi trả kết nối về pool. | Kết nối từng bị đổi DB bằng `SELECT`. | Cố định DB cho pool, không chuyển DB theo request, kiểm tra cấu hình connection factory. |

## 11. Bài thực hành

**Bối cảnh:** dịch vụ Java hiện chạy trên Redis standalone với DB 0 chứa cache sản phẩm và DB 1 chứa session. Nhóm phát triển dự kiến triển khai Redis Cluster để tăng khả năng mở rộng.

### Phần A — Quan sát hai database trên standalone

Thực hiện trong Redis thử nghiệm (tránh dùng các khóa đang có của ứng dụng):

```redis
SELECT 0
SET lab:item:101 "cache-value"
DBSIZE
SELECT 1
GET lab:item:101
SET lab:item:101 "session-value" EX 60
TTL lab:item:101
SELECT 0
GET lab:item:101
```

Giải thích vì sao `GET` trong DB 1 ban đầu là `nil` dù DB 0 đã có khóa, vì sao TTL của khóa ở DB 1 có thể khác DB 0, và vì sao `DBSIZE` không phải tổng số khóa của cả Redis instance. Nếu máy chủ chỉ có DB 0, hãy điều chỉnh môi trường học tập standalone trước khi chạy bài thực hành này.

### Phần B — Thiết kế cho Cluster

Ánh xạ hai nhóm dữ liệu thành những tên khác nhau trong DB 0:

```text
DB 0, lab:item:101  ->  store:cache:item:101
DB 1, lab:item:101  ->  store:session:item:101
```

Trả lời:

1. Vì sao chuyển cả hai nguồn sang cùng tên `lab:item:101` sẽ sai?
2. Nếu cần đọc nhiều khóa của cùng một giỏ hàng bằng một lệnh `MGET` trên Cluster, sẽ dùng cấu trúc hash tag nào để chúng chung slot? Việc gom tất cả giỏ hàng vào một hash tag có vấn đề gì?
3. Cần giữ các thông tin TTL và kiểu dữ liệu nào khi di chuyển?
4. Trong Java, phải thay đổi cấu hình connection factory và cách nhận biết Cluster như thế nào?
5. Vì sao không nên dùng DB 0 cho production, DB 1 cho staging trong một Redis instance để coi như đã tách môi trường an toàn?

### Phần C — Tự đánh giá lựa chọn thiết kế

| Tình huống | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Chỉ cần tách nhóm khóa trong một standalone nhỏ | Prefix; có thể thêm database logic nếu cấu hình kết nối rõ ràng. | Đơn giản, nhưng phải quản lý ràng buộc chung của instance. |
| Có kế hoạch sử dụng Redis Cluster | DB 0 + namespace trong tên khóa. | Tương thích mô hình một keyspace chia 16.384 slot. |
| Cần thao tác nhiều khóa trong cùng một slot | Hash tag theo thực thể/ngữ cảnh nghiệp vụ. | Thỏa điều kiện định tuyến của các lệnh nhiều khóa; tránh dồn tải vào một slot toàn cục. |
| Cần cách ly tài nguyên hoặc quyền giữa hệ thống quan trọng | Redis deployment riêng và chính sách truy cập rõ ràng. | Database logic không tạo ranh giới tài nguyên/bảo mật độc lập. |

## 12. Ghi nhớ

**Database logic** là cách phân chia không gian khóa bên trong một Redis standalone. **`SELECT`** lựa chọn database cho từng kết nối; các kết nối khác vẫn giữ lựa chọn riêng. Mọi database của cùng instance vẫn chia sẻ tài nguyên và nhiều tác động vận hành.

**Redis Cluster chỉ sử dụng DB 0** và phân phối khóa theo hash slot. Vì thế, khi thiết kế khóa có định hướng mở rộng, hãy ưu tiên namespace rõ ràng trong tên khóa, TTL phù hợp, phân nhóm khóa bằng hash tag có kiểm soát và cấu hình Java client đúng kiểu triển khai. Nếu đang dùng nhiều DB trên standalone, cần lập ánh xạ tránh trùng tên, giữ dữ liệu/TTL và kiểm tra giới hạn đa khóa trước khi chuyển sang Cluster.
