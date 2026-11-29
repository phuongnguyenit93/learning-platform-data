# RENAME, RENAMENX và COPY trong thiết kế khóa Redis

Redis lưu dữ liệu dưới dạng khóa–giá trị. Khi triển khai phiên bản mới, chuyển tên khóa, tạo bản sao để so sánh hoặc tổ chức lại namespace, cần chọn đúng thao tác để tránh xóa nhầm dữ liệu, làm sai TTL hoặc thay đổi ngoài ý muốn mà các Java client đang sử dụng.

Bài thuộc chương **Thiết kế khóa** của module Redis, tập trung vào **RENAME**, **RENAMENX** và **COPY**. Ba lệnh này dùng được với nhiều kiểu dữ liệu Redis như String, Hash, List, Set, Sorted Set và Streams; chúng thao tác trên **tên khóa và đối tượng lưu trữ**, không chuyển đổi kiểu dữ liệu hay định dạng giá trị.

## 1. So sánh nhanh ba lệnh

| Đặc điểm | RENAME | RENAMENX | COPY |
| --- | --- | --- | --- |
| Cú pháp | **RENAME source destination** | **RENAMENX source destination** | **COPY source destination [DB db] [REPLACE]** |
| Mục đích | Chuyển sang tên mới | Chuyển nếu tên mới chưa tồn tại | Nhân bản sang tên mới |
| Nguồn sau khi thành công | Biến mất | Biến mất | Vẫn tồn tại |
| Nếu đích đã tồn tại | Ghi đè | Trả 0, không thay đổi | Trả 0; thêm REPLACE mới ghi đè |
| Nếu nguồn không tồn tại | Lỗi **ERR no such key** | Lỗi **ERR no such key** | Trả 0 |
| Giá trị trả về khi thành công | **OK** | **1** | **1** |
| TTL của đích mới | Theo nguồn | Theo nguồn | Sao chép thời điểm hết hạn của nguồn |
| Phạm vi database | Trong DB hiện tại | Trong DB hiện tại | Có thể chỉ định DB đích trên standalone |
| Phiên bản | Từ các phiên bản Redis rất sớm | Từ các phiên bản Redis rất sớm | Redis 6.2 trở lên |

Trong bảng, **source** và **destination** là hai **tên khóa**. Lệnh **RENAME cart:42 cart:42:old** sẽ đổi tên khóa, không thay nội dung các trường trong Hash.

~~~mermaid
flowchart TD
    A["Cần thao tác với khóa?"] --> B{"Có cần giữ khóa nguồn?"}
    B -->|Có| C["COPY"]
    C --> D{"Đích đã tồn tại?"}
    D -->|Có, cho phép ghi đè| E["COPY ... REPLACE"]
    D -->|Không muốn ghi đè| F["COPY mặc định"]
    B -->|Không| G{"Cho phép ghi đè khóa đích?"}
    G -->|Có| H["RENAME"]
    G -->|Không| I["RENAMENX"]
~~~

**Lưu ý:** các lệnh thao tác ở Redis server, không tự đồng bộ các phiên bản key khác nhau cho ứng dụng. Sau khi đổi tên, thành phần vẫn ghi tên cũ có thể tạo lại khóa cũ.

## 2. RENAME: đổi tên và thay thế khóa đích

### 2.1. Cú pháp và ví dụ

~~~redis
RENAME source destination
~~~

Khi nguồn tồn tại, Redis đổi tên và trả **OK**. Nếu đích đã có dữ liệu, Redis thay **toàn bộ** đối tượng của đích bằng đối tượng nguồn. Khóa nguồn không còn ở tên ban đầu.

~~~bash
redis-cli SET lab:rename:from "version-2"
redis-cli SET lab:rename:to "version-1"

redis-cli RENAME lab:rename:from lab:rename:to
# "OK"

redis-cli GET lab:rename:to
# "version-2"

redis-cli EXISTS lab:rename:from
# (integer) 0
~~~

Không có bước ghép dữ liệu giữa nguồn và đích. Nếu nguồn là Hash còn đích là String, sau RENAME thì đích là Hash. Nếu nguồn là Sorted Set thì đích vẫn là Sorted Set, giữ nguyên các member và score.

### 2.2. Trường hợp nguồn không tồn tại

~~~bash
redis-cli DEL lab:rename:missing
redis-cli RENAME lab:rename:missing lab:rename:other
# (error) ERR no such key
~~~

Khóa nguồn có thể không tồn tại vì chưa từng được tạo, đã bị xóa hoặc đã hết thời gian sống (TTL). Trước khi điều tra, xem lại tên key, database đang SELECT và khả năng một worker khác đã di chuyển khóa đó.

Nếu hai tên nguồn và đích giống nhau thì thao tác không có ích cho việc đổi schema khóa. Không nên dựa vào trường hợp này; một số phiên bản Redis rất cũ xử lý khác nhau.

### 2.3. Nguy cơ ghi đè

Giả sử:

~~~text
orders:42:current -> Hash đơn hàng hiện tại
orders:42:backup  -> Hash bản lưu cần đối soát
~~~

Lệnh:

~~~redis
RENAME orders:42:current orders:42:backup
~~~

sẽ **phá dữ liệu backup trước đó** nếu cả hai khóa tồn tại. Chạy RENAME chỉ khi nghiệp vụ thực sự cho phép thay thế đích. Việc thực thi một lệnh có tính nguyên tử không có nghĩa là thao tác có thể hoàn tác tự động.

## 3. RENAMENX: đổi tên có điều kiện

### 3.1. Cú pháp và phản hồi

~~~redis
RENAMENX source destination
~~~

**NX** là “nếu đích chưa tồn tại”. Nếu nguồn tồn tại và đích trống, Redis đổi tên, trả **1**. Nếu đích tồn tại, Redis giữ nguyên cả hai tên, trả **0**. Nếu nguồn không tồn tại, Redis báo lỗi.

~~~bash
redis-cli SET lab:nx:draft draft-content
redis-cli SET lab:nx:final published-content

redis-cli RENAMENX lab:nx:draft lab:nx:final
# (integer) 0

redis-cli GET lab:nx:draft
# "draft-content"
redis-cli GET lab:nx:final
# "published-content"
~~~

Sau khi chủ động xóa đích trong **môi trường thử nghiệm**:

~~~bash
redis-cli DEL lab:nx:final
redis-cli RENAMENX lab:nx:draft lab:nx:final
# (integer) 1

redis-cli EXISTS lab:nx:draft
# (integer) 0
redis-cli GET lab:nx:final
# "draft-content"
~~~

### 3.2. Vì sao không kiểm tra EXISTS rồi RENAME?

~~~text
Client A: EXISTS article:final -> 0
Client B: SET article:final "Published by B"
Client A: RENAME article:draft article:final
          -> dữ liệu B bị ghi đè
~~~

Có một khoảng thời gian giữa **EXISTS** và **RENAME** mà client khác có thể tạo khóa đích. **RENAMENX** kết hợp điều kiện và việc chuyển tên trong một lệnh nguyên tử phía Redis nên không tạo khoảng hở này.

Đây là lựa chọn phù hợp cho **đưa bản nháp thành bản chính thức**, **di chuyển tên cache nếu chưa có kết quả mới**, hoặc **giành quyền đặt một tên đích duy nhất**. Tuy vậy, nếu đích đã tồn tại, trả 0 chỉ mô tả trạng thái xung đột; ứng dụng vẫn phải quyết định giữ đích, kiểm tra version, retry có kiểm soát hay báo lỗi.

### 3.3. Không nhầm với SET NX

**SET key value NX** chỉ thiết lập một giá trị String khi key chưa tồn tại. **RENAMENX** di chuyển **toàn bộ một khóa sẵn có**, kể cả các kiểu Hash, List hoặc Sorted Set, với điều kiện đích chưa tồn tại. Chúng có quy tắc điều kiện tương tự nhưng tác dụng khác nhau.

## 4. COPY: sao chép mà vẫn giữ nguyên nguồn

### 4.1. Cú pháp

~~~redis
COPY source destination [DB destination-db] [REPLACE]
~~~

Từ Redis 6.2, **COPY** tạo một khóa mới mang bản sao của giá trị nguồn. Nếu thành công, trả **1**, nguồn vẫn tồn tại. Nếu không thể copy, chẳng hạn đích đã tồn tại mà không có **REPLACE**, hoặc nguồn không tồn tại, trả **0**.

~~~bash
redis-cli SET lab:copy:original "active"
redis-cli DEL lab:copy:snapshot

redis-cli COPY lab:copy:original lab:copy:snapshot
# (integer) 1

redis-cli MGET lab:copy:original lab:copy:snapshot
# 1) "active"
# 2) "active"

redis-cli SET lab:copy:snapshot "archived"
redis-cli GET lab:copy:original
# "active"
~~~

Nguồn và đích là hai khóa **độc lập sau khi sao chép**. COPY không thiết lập alias, không tự cập nhật khóa đích khi nguồn thay đổi.

### 4.2. COPY với Hash và kiểu dữ liệu phức hợp

~~~bash
redis-cli HSET lab:copy:product name "Keyboard" stock 8
redis-cli DEL lab:copy:product:snapshot

redis-cli COPY lab:copy:product lab:copy:product:snapshot
# (integer) 1

redis-cli HINCRBY lab:copy:product:snapshot stock -1
# (integer) 7

redis-cli HGET lab:copy:product stock
# "8"
~~~

Thay đổi stock trong Hash bản sao không ảnh hưởng Hash nguồn. Quy tắc này cũng áp dụng cho việc sửa member của Set hay score của Sorted Set sau khi copy. Một bản sao chỉ mô tả dữ liệu ở **thời điểm lệnh COPY được thực hiện**.

### 4.3. REPLACE cho phép ghi đè

~~~bash
redis-cli SET lab:copy:source "new"
redis-cli SET lab:copy:destination "old"

redis-cli COPY lab:copy:source lab:copy:destination
# (integer) 0; nguồn và đích giữ nguyên

redis-cli COPY lab:copy:source lab:copy:destination REPLACE
# (integer) 1

redis-cli GET lab:copy:source
# "new"
redis-cli GET lab:copy:destination
# "new"
~~~

**REPLACE** làm COPY thay toàn bộ giá trị và TTL của đích. Nguồn vẫn tồn tại, khác với RENAME.

### 4.4. COPY qua database logic khác

Trong Redis standalone với nhiều database logic:

~~~bash
redis-cli -n 0 SET lab:config:source ready
redis-cli -n 0 COPY lab:config:source lab:config:backup DB 1
# (integer) 1

redis-cli -n 1 GET lab:config:backup
# "ready"
~~~

**DB 1** chỉ là database logic 1 **trên cùng Redis server**. Tham số này không chỉ định máy chủ từ xa và không chuyển dữ liệu giữa các cụm Redis. Redis Cluster chỉ sử dụng database 0 nên không áp dụng ví dụ DB 1 trong Cluster.

## 5. TTL được xử lý thế nào?

**TTL** quy định thời gian còn lại trước khi Redis cho khóa hết hạn. Một lỗi thường gặp khi đổi tên key cache là vô tình thay TTL của đích.

| Tình huống | TTL sau thao tác |
| --- | --- |
| **RENAME** thành công | TTL nguồn được chuyển theo khóa sang đích; TTL cũ của đích bị loại bỏ. |
| **RENAMENX** trả 1 | TTL nguồn chuyển theo khóa sang đích. |
| **RENAMENX** trả 0 | TTL của cả hai khóa vẫn như trước. |
| **COPY** trả 1 | Đích nhận thời điểm hết hạn của nguồn tại lúc sao chép. |
| **COPY ... REPLACE** trả 1 | TTL cũ của đích bị thay bằng thời điểm hết hạn của nguồn. |

### 5.1. RENAME không khởi động lại TTL

~~~bash
redis-cli SET lab:ttl:from token-value EX 300
redis-cli SET lab:ttl:to old-value EX 10
redis-cli RENAME lab:ttl:from lab:ttl:to

redis-cli TTL lab:ttl:to
# xấp xỉ 300 giây, giảm theo thời gian
~~~

Nguồn có TTL 300 giây nên đích nhận hạn hết hạn từ nguồn; TTL 10 giây cũ của đích không còn. Nếu nguồn không có TTL, đích sau RENAME cũng không có TTL, kể cả khi đích cũ từng có TTL.

### 5.2. COPY sao chép thời điểm hết hạn

~~~bash
redis-cli SET lab:ttl:otp 123456 EX 120
redis-cli COPY lab:ttl:otp lab:ttl:otp-copy

redis-cli PTTL lab:ttl:otp
redis-cli PTTL lab:ttl:otp-copy
# Hai kết quả gần nhau; khác biệt do thời điểm gọi từng lệnh.
~~~

COPY **không cấp lại một chu kỳ 120 giây mới** nếu nguồn đã tồn tại một khoảng thời gian trước khi copy. Cả hai khóa kế thừa cùng thời điểm hết hạn tại lúc thao tác.

**TTL key** trả số giây còn lại; **PTTL key** trả mili giây. Kết quả **-1** nghĩa là khóa tồn tại nhưng không có TTL, còn **-2** nghĩa là khóa không tồn tại.

### 5.3. Đặt TTL riêng cho bản sao

Nếu cần bản sao sống lâu hơn hoặc ngắn hơn nguồn, có thể gọi **EXPIRE** sau COPY:

~~~bash
redis-cli COPY lab:ttl:otp lab:ttl:archive REPLACE
redis-cli EXPIRE lab:ttl:archive 3600
~~~

Đây là **hai lệnh riêng biệt**. Nếu client khác có thể đọc/sửa khóa đích giữa chúng, hãy thiết kế giao dịch hoặc script phù hợp. Không tự kéo dài TTL của session, OTP hoặc dữ liệu nhạy cảm chỉ vì muốn tạo bản lưu: thời gian lưu phải dựa trên chính sách nghiệp vụ.

## 6. Nguyên tử và các tình huống đồng thời

Mỗi lệnh **RENAME**, **RENAMENX** hoặc **COPY** là một thao tác nguyên tử trên Redis node. Một client khác không quan sát được nửa đầu của thao tác RENAME, hoặc một Hash mới chỉ được COPY một phần.

Tuy nhiên, **chuỗi nhiều lệnh không tự trở thành giao dịch**.

~~~text
T0: Worker A kiểm tra old-key tồn tại.
T1: Worker B ghi lại old-key.
T2: Worker A đổi tên old-key -> new-key.
T3: Worker B vẫn tiếp tục ghi old-key.
T4: Redis có cả old-key mới và new-key được di chuyển.
~~~

Việc đổi tên là nguyên tử, nhưng **ứng dụng vẫn sử dụng tên cũ có thể tạo lại tên đó**. Đây là vấn đề cutover, cần phối hợp reader/writer giữa các phiên bản ứng dụng.

### 6.1. Những bảo đảm có và không có

- **RENAME** đảm bảo chuyển khóa trong một thao tác, nhưng ghi đè đích nếu đích đã tồn tại.
- **RENAMENX** đảm bảo kiểm tra đích trống và đổi tên trong cùng một thao tác.
- **COPY** đảm bảo bản sao được tạo trong cùng một thao tác, nhưng các lần cập nhật nguồn sau đó không truyền sang đích.
- Redis không biến chuỗi **COPY → EXPIRE → DEL** thành giao dịch chỉ vì ba lệnh được gửi liên tiếp.
- Một thao tác atomic ở Redis primary không đồng nghĩa dữ liệu đã bền vững trên toàn bộ replica hoặc storage.

Nếu cần kiểm tra nhiều điều kiện rồi thao tác nhiều khóa, có thể cân nhắc **WATCH với MULTI/EXEC** hoặc **Lua scripting**, tuân thủ quy tắc hash slot khi dùng Cluster. Không dùng các cơ chế phức tạp này thay RENAMENX nếu bài toán chỉ là đổi tên khi đích chưa tồn tại.

### 6.2. Race condition khi dọn khóa cũ

Sau **RENAME old-key new-key**, tên **old-key** đã biến mất. Không cần gọi thêm **DEL old-key** để “dọn cho chắc”. Nếu ứng dụng khác đã tạo lại old-key trong lúc này, một lệnh DEL thiếu điều kiện có thể xóa dữ liệu mới.

Tương tự, **COPY** không tự đặt khóa nguồn thành chỉ đọc. Trong lúc migration, hai tên có thể được cập nhật theo hai luồng khác nhau. Cần quy định rõ nguồn dữ liệu đáng tin cậy và thời điểm kết thúc giai đoạn song song.

## 7. Redis Cluster và hash slot

Trong Redis Cluster, các lệnh thao tác đồng thời với hai khóa như RENAME, RENAMENX và COPY thường yêu cầu **nguồn và đích có cùng hash slot**. Chỉ việc cùng nằm trên một Redis node không đủ nếu chúng thuộc hai slot khác nhau.

Các tên sau **không đảm bảo** cùng slot:

~~~redis
RENAME cart:42:v1 cart:42:v2
~~~

Để tạo nhóm khóa cùng slot, dùng Redis hash tag:

~~~redis
RENAME cart:{42}:v1 cart:{42}:v2
RENAMENX draft:{42}:profile final:{42}:profile
COPY cart:{42}:v2 cart:{42}:backup
~~~

Redis tính slot dựa trên phần trong dấu ngoặc nhọn theo quy tắc hash tag. Trong ba ví dụ trên, hai khóa trong mỗi lệnh đều chứa **{42}** nên cùng slot.

~~~mermaid
flowchart LR
    A["cart:{42}:v1"] --> S["Hash slot của {42}"]
    B["cart:{42}:v2"] --> S
    C["cart:{42}:backup"] --> S
    D["cart:{43}:v1"] --> T["Hash slot của {43}"]
~~~

**Không gắn cùng một hash tag như {global} cho toàn bộ khóa** chỉ để các lệnh đổi tên hoạt động. Điều đó có thể khiến toàn bộ tải dồn về một slot/shard và làm Redis Cluster mất khả năng chia đều dữ liệu. Nên nhóm theo thực thể có quan hệ thật sự: đơn hàng, người dùng, giỏ hàng hoặc tenant.

Nếu cần di chuyển giữa các slot/nodes hoặc giữa hai cluster khác nhau, phải dùng quy trình migration thích hợp. **COPY ... DB 1** không phải giải pháp chuyển sang cluster khác và Redis Cluster không hỗ trợ các database logic ngoài 0.

## 8. Hiệu năng, bộ nhớ và rủi ro vận hành

**RENAME** và **RENAMENX** có độ phức tạp điển hình O(1) đối với việc đổi tên. Tuy nhiên, khi RENAME **ghi đè một khóa đích rất lớn**, chi phí giải phóng đối tượng đích cũ có thể gây ra độ trễ đáng kể. Cần thử nghiệm trên dữ liệu tương đương production.

**COPY** phải tạo bản sao giá trị. Độ phức tạp phụ thuộc loại dữ liệu và số phần tử: với nhiều cấu trúc lồng nhau, có thể là O(N) theo số phần tử; đối với String, phần sao chép có ngữ nghĩa độ phức tạp khác. Đối tượng nguồn và đích cùng tồn tại nên dùng thêm bộ nhớ. Đặt số lượng snapshot và kích thước giá trị trong ngân sách RAM, quan sát **used_memory**, **maxmemory**, chính sách eviction và latency thực tế.

Bảng cân nhắc:

| Tác vụ | Rủi ro quan trọng | Cách kiểm soát |
| --- | --- | --- |
| RENAME một key lớn vào tên đích đang có cấu trúc lớn | Ghi đè mất dữ liệu; giải phóng dữ liệu đích có thể gây chậm | Xác nhận quy tắc ghi đè; thử trên staging; theo dõi latency. |
| RENAMENX trong nhiều worker | Một worker thắng, các worker khác gặp xung đột | Phải kiểm tra phản hồi 1/0, báo hoặc xử lý xung đột. |
| COPY hàng loạt Hash/Sorted Set lớn | Tăng RAM và CPU, có thể ảnh hưởng cache và eviction | Chia giai đoạn, hạn chế tốc độ và đo tài nguyên. |
| COPY một key sắp hết TTL | Bản sao cũng sớm hết hạn | Đánh giá TTL và có thể đặt TTL bản sao theo chính sách. |
| RENAME khi các pod cũ còn ghi vào tên cũ | Key cũ được tạo lại, dữ liệu phân nhánh | Thống nhất cutover reader/writer và quan sát namespace cũ. |

**COPY không phải backup độc lập.** Nó tạo khóa mới trong cùng Redis deployment, không bảo vệ đầy đủ khỏi xóa nhầm, sự cố node, dữ liệu bị mất khi failover hoặc lỗi chính hệ thống Redis. Muốn khôi phục sau thảm họa cần có chiến lược persistence, snapshot, replication và restore được kiểm thử.

## 9. Dùng trong ứng dụng Java

Trong hệ thống Java sử dụng Lettuce, Jedis hoặc Spring Data Redis, cần dựa vào kết quả trả về của lệnh để phân biệt **thành công**, **xung đột do đích đã tồn tại**, **nguồn không tồn tại** và **lỗi mạng/timeout**.

Ví dụ với Lettuce sync API:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RenameIfAbsentExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");

        try {
            try (StatefulRedisConnection<String, String> connection =
                    client.connect()) {
                RedisCommands<String, String> redis = connection.sync();

                String source = "cache:{42}:profile:v1";
                String destination = "cache:{42}:profile:v2";

                // Lệnh điều kiện: chỉ di chuyển nếu đích chưa có.
                Boolean moved = redis.renamenx(source, destination);

                if (Boolean.TRUE.equals(moved)) {
                    System.out.println("Moved");
                } else {
                    System.out.println("Destination already exists");
                }
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

Ví dụ giả sử **source** đã có từ trước. Nếu source không có, Redis sẽ báo lỗi lệnh và client có thể ném ngoại lệ, **không** trả false chỉ để diễn đạt việc nguồn thiếu.

Để thao tác trên Redis Cluster thực tế, cần dùng cluster-aware client phù hợp; cách khởi tạo trong ví dụ là cho Redis standalone. Khi dùng COPY từ Java, kiểm tra phiên bản Redis tối thiểu **6.2** và API của phiên bản thư viện tương ứng trước khi áp dụng lựa chọn **REPLACE**.

### Timeout và retry

Một Java client có thể gửi RENAME/RENAMENX/COPY rồi gặp **command timeout** do mạng chậm. Timeout ở phía client **không chứng minh Redis chưa thực hiện thao tác**.

Nếu tự động gửi lại RENAME, nguồn có thể đã biến mất. Nếu gửi lại COPY, đích có thể đã được tạo; mặc định COPY lần sau trả 0, còn COPY REPLACE lần sau có thể ghi đè dữ liệu mới của client khác. Đối với migration quan trọng:

1. Gắn **operation ID** hoặc version vào kế hoạch chuyển đổi.
2. Quan sát trạng thái nguồn/đích, kiểu và metadata cần thiết.
3. Chỉ retry khi biết tác dụng phụ của việc lặp lại.
4. Thiết kế chiến lược đối soát khi kết quả trả về không chắc chắn.

## 10. Quy trình đổi namespace có kiểm soát

Giả sử hệ thống có khóa **cache:v1:product:42** và muốn chuyển sang **cache:v2:product:42**:

1. **Xác định quy tắc**: dữ liệu v1 có còn được sửa không? v2 có thể đã tồn tại chưa? TTL có phải giữ như cũ không?
2. **Chuẩn bị ứng dụng**: chọn thời điểm reader/writer chuyển sang v2; có cần đọc dự phòng v1 trong giai đoạn tương thích không?
3. **Chọn lệnh**: dùng **COPY** nếu cần giữ v1 để kiểm chứng; dùng **RENAMENX** nếu không được phép ghi đè v2; dùng **RENAME** khi đã chấp thuận thay v2.
4. **Làm việc theo đợt**: tránh copy hoặc đổi tên lượng khóa lớn cùng lúc trên Redis production.
5. **Theo dõi**: kiểm tra EXISTS, TTL, tỷ lệ đọc cache v1/v2, ghi lỗi và xung đột.
6. **Ngừng ghi v1 trước khi dọn**: bảo đảm ứng dụng cũ không tái tạo khóa v1, rồi xử lý khóa dư theo quy trình.

Với Redis Cluster, thiết kế **hash tag ngay từ đầu** nếu những khóa dự kiến sẽ cần RENAME/COPY cùng nhau. Trường hợp hai namespace khác slot cần lộ trình chuyển dữ liệu riêng thay vì chỉ chạy lệnh trực tiếp.

## 11. Chẩn đoán thường gặp

Các lệnh quan sát cơ bản:

~~~bash
redis-cli EXISTS lab:source
redis-cli EXISTS lab:destination
redis-cli TYPE lab:source
redis-cli TYPE lab:destination
redis-cli PTTL lab:source
redis-cli PTTL lab:destination

redis-cli INFO server
redis-cli INFO memory
redis-cli SLOWLOG GET 10
~~~

**EXISTS key1 key2** trả tổng số khóa tồn tại trong các tham số, không trả trạng thái riêng của từng key. Để phân biệt chính xác, nên hỏi từng key.

| Hiện tượng | Cách hiểu và kiểm tra |
| --- | --- |
| **ERR no such key** khi RENAME/RENAMENX | Nguồn không có; kiểm tra TTL, database, namespace và writer khác. |
| **RENAMENX** trả 0 | Đích đã tồn tại; giữ nguyên nguồn, đích và xử lý xung đột. |
| **COPY** trả 0 | Có thể nguồn thiếu hoặc đích đã tồn tại và không cho REPLACE. |
| **ERR unknown command 'COPY'** | Kiểm tra Redis version, chính sách lệnh và lệnh có bị vô hiệu hóa hay không. |
| **CROSSSLOT** | Nguồn và đích thuộc hai hash slot khác nhau trong Redis Cluster. |
| COPY thành công nhưng bản sao hết TTL nhanh | COPY kế thừa thời điểm hết hạn của nguồn. |
| RAM tăng mạnh khi COPY | Nguồn và bản sao cùng chiếm bộ nhớ. |
| Tên khóa cũ xuất hiện trở lại sau RENAME | Một ứng dụng vẫn ghi theo tên cũ. |
| Timeout sau lệnh nhưng dữ liệu đã đổi | Phản hồi có thể bị trễ hoặc mất; cần đối soát, tránh retry mù. |

Khi cần tìm nhiều khóa cùng prefix để làm migration, dùng **SCAN** có phân trang trên dữ liệu lớn. Không dùng **KEYS prefix*** một cách tùy tiện ở production vì có thể làm Redis bị chặn trong lúc liệt kê quá nhiều khóa.

## 12. Bài thực hành tổng hợp

Chỉ thực hiện trên Redis local hoặc staging. Dùng prefix **lab:** cho toàn bộ key.

**Bài 1 — Quan sát RENAME và TTL**

~~~bash
redis-cli SET lab:r:old alpha EX 180
redis-cli SET lab:r:new beta EX 10
redis-cli RENAME lab:r:old lab:r:new
redis-cli GET lab:r:new
redis-cli TTL lab:r:new
redis-cli EXISTS lab:r:old
~~~

Kỳ vọng: tên cũ không còn; đích mang **alpha** và thời gian hết hạn của nguồn (xấp xỉ 180 giây), không giữ TTL 10 giây của đích cũ.

**Bài 2 — Quan sát RENAMENX và xung đột**

~~~bash
redis-cli SET lab:n:draft draft
redis-cli SET lab:n:final published
redis-cli RENAMENX lab:n:draft lab:n:final
# 0

redis-cli GET lab:n:draft
redis-cli GET lab:n:final
~~~

Kỳ vọng: hai khóa giữ nguyên. Nếu tự xóa đích trong môi trường thực hành rồi chạy lại lệnh, kết quả chuyển thành 1 khi nguồn vẫn còn.

**Bài 3 — Quan sát COPY REPLACE**

~~~bash
redis-cli SET lab:c:source payload EX 120
redis-cli SET lab:c:target obsolete EX 10

redis-cli COPY lab:c:source lab:c:target
# 0

redis-cli COPY lab:c:source lab:c:target REPLACE
# 1

redis-cli GET lab:c:source
redis-cli GET lab:c:target
redis-cli PTTL lab:c:source
redis-cli PTTL lab:c:target
~~~

Kỳ vọng: hai khóa cùng mang **payload**, nguồn còn tồn tại, TTL của đích xấp xỉ TTL nguồn.

**Bài 4 — Quy tắc Cluster**

Phân tích vì sao **RENAMENX draft:{42} live:{42}** dùng cùng slot, trong khi **RENAMENX draft:{42} live:{43}** thường không cùng slot. Nêu rủi ro nếu toàn bộ khóa đều dùng hash tag **{global}**.

**Bài 5 — Thiết kế migration cho 30 pod Java**

Giả sử 30 pod đang đọc/ghi **cache:v1:product:42**; nhóm mới muốn dùng **cache:v2:product:42**. Viết phương án chuyển đổi reader/writer, quyết định lệnh khi đích đã tồn tại, chính sách TTL, kết quả khi timeout, thời điểm được xóa v1 và các metric cần giám sát.

### Câu hỏi tự đánh giá

1. Sau RENAME, giá trị và TTL cũ của destination còn được giữ lại không?
2. Vì sao **EXISTS** rồi **RENAME** không tương đương **RENAMENX**?
3. COPY trả 0 có chắc chắn nghĩa là đích đã tồn tại không?
4. COPY một key gần hết TTL có làm key mới được cấp lại toàn bộ TTL không?
5. Vì sao một Hash đã COPY không tự cập nhật theo Hash nguồn?
6. Tại sao hai key có cùng prefix trong Cluster chưa chắc được RENAME cho nhau?
7. Nếu Java client timeout sau khi RENAMENX đã gửi đi, có thể khẳng định thao tác thất bại không?
8. Khi nào cần COPY thay vì RENAME để hỗ trợ song song hai phiên bản ứng dụng?

**Điểm cần nhớ:** **RENAME** di chuyển và cho phép ghi đè; **RENAMENX** di chuyển khi đích chưa tồn tại; **COPY** tạo bản sao và giữ nguồn. Cả ba đều cần được đặt vào thiết kế namespace, TTL, cấu trúc dữ liệu, đồng thời và phân phối slot thực tế của Redis trước khi dùng để thay đổi dữ liệu đang phục vụ ứng dụng.
