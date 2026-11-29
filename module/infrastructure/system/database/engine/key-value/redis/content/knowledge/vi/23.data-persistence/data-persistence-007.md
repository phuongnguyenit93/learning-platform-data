# Thứ tự nạp dữ liệu khi khởi động lại Redis

Redis là một hệ thống lưu trữ dữ liệu chủ yếu trong bộ nhớ. Sau khi tiến trình Redis dừng, các khóa String, Hash, Set, Sorted Set, List, Streams và metadata liên quan **không tự tồn tại trong RAM của lần chạy kế tiếp**. Để khôi phục chúng, Redis cần đọc dữ liệu từ cơ chế lưu trữ bền vững đã được cấu hình, thường là **RDB snapshots**, **AOF (Append Only File)** hoặc cả hai.

Điểm dễ gây nhầm lẫn là **thứ tự nạp dữ liệu**. Khi vừa có RDB vừa có AOF, Redis có nạp RDB trước rồi “bổ sung” AOF không? Trong Redis 7 trở lên, vì sao có nhiều tệp AOF thay vì một tệp duy nhất? Nếu snapshot cũ hơn AOF, Redis chọn dữ liệu nào? Một lệnh đã được ACK trước khi mất điện liệu có chắc chắn xuất hiện sau restart?

Bài học thuộc chương **Lưu trữ bền vững** trong module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Trọng tâm là trình tự quyết định nguồn khôi phục và nạp dataset khi Redis khởi động lại, từ đó liên hệ đến TTL, replication, Redis Cluster, Redis Streams, Java client và giám sát hiệu năng. Phần thực hành dùng môi trường thử nghiệm riêng, **không thao tác trực tiếp trên các tệp persistence của production**.

**Sau bài học, bạn sẽ có thể:**

1. Mô tả các bước từ đọc cấu hình Redis tới lựa chọn và nạp nguồn dữ liệu, rồi chuyển sang trạng thái phục vụ request.
2. Giải thích vì sao **AOF được ưu tiên** khi Redis được cấu hình dùng cả AOF và RDB, nhưng không suy rằng Redis luôn tự fallback từ AOF hỏng sang RDB.
3. Phân tích thứ tự đọc **AOF base → incremental AOF** theo manifest trên Redis 7+ và phân biệt AOF rewrite với nạp lúc startup.
4. Giải thích kết quả phục hồi của dữ liệu TTL, key đã xóa, lệnh chưa được fsync và metadata các kiểu dữ liệu.
5. Chẩn đoán startup chậm, file RDB/AOF lỗi, Redis đang `LOADING` và replica chưa đồng bộ.
6. Thực hành kiểm chứng bằng Docker/`redis-cli` và thiết kế readiness/retry an toàn trong Java.

## 1. Phân biệt bộ nhớ Redis và dữ liệu lưu bền

Redis thực hiện phần lớn thao tác đọc/ghi trên dataset trong RAM. Các cơ chế persistence lưu **trạng thái có thể dùng để xây dựng lại dataset** khi tiến trình khởi động:

| Thành phần | Chứa gì? | Vai trò khi restart |
| --- | --- | --- |
| **RAM của Redis** | Dataset đang được phục vụ, metadata, cấu trúc index nội bộ | Mất khi tiến trình kết thúc; phải tái tạo từ nguồn khôi phục |
| **RDB** | Ảnh chụp dataset tại một thời điểm | Nạp snapshot thành dataset trong RAM |
| **AOF** | Dữ liệu nền và/hoặc chuỗi thao tác ghi cần phát lại | Xây lại trạng thái qua nội dung AOF |
| **AOF manifest (Redis 7+)** | Danh sách các tệp AOF đang thuộc thế hệ có hiệu lực | Xác định tệp base và incremental cần nạp đúng thứ tự |
| **Replication stream** | Những thay đổi truyền từ primary tới replica | Đồng bộ các node, không tự thay thế bản lưu bền địa phương |
| **Backup bên ngoài** | Bản lưu được sao chép/quản lý theo chính sách | Khôi phục khi dữ liệu/tệp tại node bị mất hoặc hỏng |

RDB và AOF có thể **cùng được bật**. Trong trường hợp bình thường, Redis **chọn nguồn khôi phục thích hợp theo cấu hình persistence**, chứ không áp dụng quy tắc “RDB cũ + AOF mới” một cách tùy tiện do người vận hành suy diễn.

### 1.1. Ví dụ về ba thời điểm

```text
T0: SET order:42 new
T1: Tạo RDB snapshot (có order:42=new)
T2: SET order:42 paid
T3: Redis dừng đột ngột
T4: Redis startup
```

Nếu hệ thống chỉ có **RDB tại T1**, giá trị khôi phục có thể là `new`. Nếu **AOF** đã ghi bền vững lệnh ở T2 và được chọn để nạp, kết quả có thể là `paid`. Nếu lệnh ở T2 chưa được ghi bền vững hoặc dữ liệu nguồn bị hỏng, kết quả có thể khác. Vì thế phải đánh giá cả **nguồn được chọn** lẫn **điểm bền vững thực tế**, không chỉ nhìn thời gian trả `OK` cho client.

## 2. Trình tự startup ở mức tổng quát

Một tiến trình Redis khi khởi động cần hoàn tất nhiều bước trước khi có thể phục vụ dataset một cách bình thường. Trình tự khái niệm:

1. **Đọc cấu hình** khởi động: thư mục dữ liệu, các chế độ RDB/AOF, tên file, giới hạn RAM, module và các lựa chọn có liên quan.
2. **Khởi tạo cấu trúc nội bộ** cần thiết, môi trường module/tính năng và các thành phần server.
3. **Xác định cơ chế persistence để nạp** theo cấu hình và trạng thái tệp của phiên bản đang dùng.
4. **Đọc nguồn dữ liệu**: RDB hoặc chuỗi AOF có hiệu lực; tái tạo key/value, kiểu dữ liệu và metadata.
5. **Kiểm tra/hoàn tất quá trình nạp**, khôi phục trạng thái có thể được hỗ trợ, xử lý dữ liệu hết hạn và ghi nhận kết quả/lỗi.
6. **Chuyển sang trạng thái có thể phục vụ request** theo vai trò node; nếu là replica, còn phải xét quá trình đồng bộ với primary.
7. **Ứng dụng xác minh readiness** và chỉ bắt đầu workload phụ thuộc dữ liệu sau khi điều kiện nghiệp vụ thực sự đạt.

```mermaid
flowchart TD
    A["Redis startup + đọc cấu hình"] --> B["Khởi tạo server / runtime"]
    B --> C{"AOF được bật?"}
    C -->|Có| D["Đọc tập AOF có hiệu lực"]
    C -->|Không| E{"Có RDB phù hợp?"}
    E -->|Có| F["Nạp snapshot RDB"]
    E -->|Không| G["Dataset rỗng hoặc xử lý theo cấu hình"]
    D --> H["Xử lý replay, metadata, expiration"]
    F --> H
    G --> H
    H --> I{"Nạp thành công?"}
    I -->|Không| J["Báo lỗi / dừng hoặc chính sách khôi phục được cấu hình"]
    I -->|Có| K["Sẵn sàng theo vai trò node và topology"]
    K --> L["Java readiness / phục hồi workload"]
```

Sơ đồ mang tính **mô hình tư duy**: Redis không nhất thiết có từng bước tách rời y hệt ở mọi phiên bản. Đặc biệt, nhánh AOF phải phân biệt AOF **đang được cấu hình bật** với tình trạng **tệp AOF có tồn tại và hợp lệ**; không được suy diễn có cơ chế fallback tự động không được nhà cung cấp xác nhận.

## 3. Khi cùng bật RDB và AOF, Redis ưu tiên nguồn nào?

**Nguyên tắc thường dùng của Redis:** khi AOF persistence được bật và dữ liệu AOF hợp lệ để nạp, Redis **ưu tiên khôi phục từ AOF** thay vì dùng snapshot RDB độc lập. Lý do: AOF thường chứa những thay đổi mới hơn snapshot, nhờ đó có thể khôi phục trạng thái sát thời điểm dừng hơn.

**Không phải trình tự:** “nạp `dump.rdb` trước, sau đó phát lại mọi AOF bất kể tệp gì”. Với Redis 7+, *AOF base* có thể chính nó chứa dữ liệu mã hóa dạng RDB. Trường hợp đó Redis **đọc phần RDB bên trong chuỗi AOF được chọn**, không có nghĩa nó mặc định nạp cả `dump.rdb` độc lập.

### 3.1. Ma trận lựa chọn cơ bản

| Cấu hình và trạng thái | Nguồn nạp thông thường | Điều cần nhớ |
| --- | --- | --- |
| RDB bật, AOF tắt | Snapshot RDB phù hợp (nếu có) | Có thể mất các ghi sau snapshot cuối |
| RDB tắt, AOF bật | AOF theo format/manifest được hỗ trợ | Phụ thuộc mức fsync, AOF integrity và rewrite |
| RDB bật, AOF bật | **Ưu tiên AOF hợp lệ** | Không ghép `dump.rdb` tùy ý với AOF |
| Cả hai tắt | Không có nguồn phục hồi dataset qua RDB/AOF | Restart có thể bắt đầu với dataset rỗng |
| AOF được bật nhưng file/manifest thiếu hoặc hỏng | **Cần kiểm tra hành vi đúng phiên bản và log** | Không mặc định Redis tự đọc RDB cũ làm “bản cứu” |
| Chỉ có file cũ nhưng cấu hình trỏ sang `dir` khác | Có thể không thấy dữ liệu mong muốn | Kiểm tra đường dẫn, quyền file, volume mount |

**Cẩn thận với trường hợp AOF trống/mới tạo:** tính năng bật AOF không tự chứng minh máy có một tập AOF chứa đầy đủ dữ liệu trước đó. Nếu thay đổi cấu hình, đổi đường dẫn hoặc xóa tệp AOF, cách phục hồi có thể khác. Luôn xác minh file thật, cấu hình khởi động và log Redis; không xây runbook dựa trên giả định fallback.

### 3.2. Tại sao AOF có thể mới hơn RDB?

Giả sử RDB được lưu khi bộ đếm là 10; sau đó ba lệnh `INCR` đã được ghi vào AOF:

```text
RDB snapshot: counter = 10
AOF (minh họa): INCR counter; INCR counter; INCR counter
Trạng thái sau những thay đổi: counter = 13
```

Những thông tin này chỉ là một ví dụ ý tưởng. **Một AOF thực tế không nhất thiết chỉ gồm ba lệnh incremental nói trên**: nó phải có trạng thái nền phù hợp hoặc toàn bộ lịch sử cần thiết. Redis 7+ thường dùng AOF base và các phần incremental để khôi phục dataset đầy đủ.

Không tự nối ba lệnh `INCR` vào một `dump.rdb` độc lập nếu chúng không thuộc một quy trình persistence được Redis ghi/định danh phù hợp.

## 4. RDB: Redis nạp ảnh chụp theo trạng thái đã lưu

**RDB (Redis Database file)** là ảnh chụp nhị phân của dataset tại một thời điểm. Có thể tạo RDB từ chính sách `save` trong cấu hình hoặc bằng `BGSAVE`. Khi AOF không được dùng để khôi phục, Redis nạp snapshot RDB tương ứng từ đường dẫn được cấu hình.

### 4.1. Cấu hình RDB liên quan

```text
dir /var/lib/redis
dbfilename dump.rdb
save 900 1
save 300 10
save 60 10000
```

Các dòng `save` trên là **ví dụ** trigger chụp RDB, không phải giá trị bắt buộc của mọi Redis deployment. Chúng mô tả việc lưu nếu đạt ngưỡng số thay đổi trong khoảng thời gian, và có thể được thay đổi hoặc vô hiệu hóa.

`dir` là thư mục làm việc cho dữ liệu persistence và `dbfilename` là tên snapshot. Nếu chạy trong Docker, đường dẫn phải tương ứng với volume được mount bên trong container.

### 4.2. RDB khôi phục cái gì?

Một snapshot có thể lưu:

- Tên key và giá trị Redis String, List, Hash, Set, Sorted Set, Streams...
- Kiểu dữ liệu và thông tin cần thiết để Redis dựng lại cấu trúc.
- Metadata thời hạn hết hạn của key.
- Metadata tương ứng của các cấu trúc hỗ trợ persistence, chẳng hạn thông tin consumer group trong Redis Streams.

Nó **không** lưu các kết nối TCP hay phiên subscriber Pub/Sub hiện tại. Sau restart, client cần reconnect và subscribe lại; dữ liệu có thể được nạp, nhưng **trạng thái kết nối mạng cũ không được tái sinh**.

### 4.3. Tại sao RDB có thể nhanh khi nạp?

RDB ghi một biểu diễn nhị phân tương đối cô đọng cho snapshot. Redis có thể đọc và dựng lại trạng thái mà không phải phát lại từng lệnh ghi kể từ thời điểm rất xa trong quá khứ. Thời gian thực tế vẫn phụ thuộc:

- Dung lượng tệp RDB, tốc độ ổ đĩa và bộ nhớ.
- Số key, cardinality của các cấu trúc lớn, số lượng object.
- Phiên bản RDB/Redis, module và cách dữ liệu được mã hóa.
- CPU, RAM trống, môi trường container và các giới hạn tài nguyên.

**Không kết luận RDB luôn khởi động nhanh hơn mọi AOF**. Một AOF đã rewrite và có base RDB có thể có đặc tính tải dữ liệu gần với RDB cộng phần incremental.

## 5. AOF là gì và vì sao liên quan đến “thứ tự”?

**AOF (Append Only File)** ghi lại thông tin thao tác sửa đổi cần thiết để phục hồi trạng thái. So với snapshot RDB theo khoảng thời gian, AOF có thể giữ nhiều cập nhật hơn giữa hai lần snapshot.

Một mô tả đơn giản theo lịch sử:

```text
SET inventory:sku1 8
DECRBY inventory:sku1 2
HSET order:42 status paid
DEL cache:order:42
```

Khi nạp AOF dạng lệnh, Redis phát lại những thao tác được ghi để tái tạo dataset. AOF thực tế được lưu bằng định dạng mà Redis hiểu (thường dựa trên protocol), không phải tệp shell có thể chạy bằng `source`.

### 5.1. Ba chính sách appendfsync thường gặp

```text
appendonly yes
appendfsync always
appendfsync everysec
appendfsync no
```

**Đây là ba lựa chọn thay thế cho `appendfsync`, không phải cấu hình hợp lệ khi đặt cả ba dòng cùng lúc.**

| Chính sách | Ý nghĩa khái quát | Đánh đổi |
| --- | --- | --- |
| `always` | Yêu cầu fsync rất thường xuyên theo từng thao tác/đợt ghi liên quan | Bền hơn trong điều kiện phù hợp nhưng tốn I/O |
| `everysec` | Fsync định kỳ khoảng mỗi giây | Cân bằng hiệu năng và cửa sổ có thể mất dữ liệu |
| `no` | Để hệ điều hành quyết định thời điểm flush | Hiệu năng cao hơn trong vài workload, cửa sổ rủi ro rộng/khó dự đoán |

`everysec` thường được mô tả là có thể mất khoảng một giây thay đổi trong các trường hợp xấu thông thường, **không phải cam kết cứng rằng mọi sự cố chỉ mất tối đa chính xác 1 giây**. Fsync bị trì hoãn, lỗi ổ đĩa, failover và loại sự cố khác có thể làm kết quả khác đi.

### 5.2. Phản hồi OK và fsync là hai mốc khác nhau

```text
Client gửi SET k v
    -> Redis xử lý và trả OK
    -> Dữ liệu liên quan có thể còn trong các buffer
    -> Fsync xảy ra theo cấu hình/hệ điều hành
```

Vì vậy, đọc lại key ngay sau lệnh thành công **không chứng minh** dữ liệu sẽ có mặt sau sự cố mất điện đột ngột. Muốn đánh giá độ bền, phải hiểu cấu hình fsync, replication, thiết bị lưu trữ và kết quả thử khôi phục.

## 6. Redis 7+: AOF đa phần (multi-part AOF)

Từ **Redis 7.0**, mô hình AOF đa phần giúp quản lý quá trình rewrite và khởi động. Thay vì chỉ hình dung một tệp `appendonly.aof` duy nhất, cần hiểu ba khái niệm:

1. **Base AOF file**: chứa trạng thái nền đầy đủ ở một mốc phù hợp. Nội dung base có thể ở **định dạng RDB** hoặc **định dạng AOF** theo cấu hình và phiên bản.
2. **Incremental AOF file(s)**: chứa những cập nhật tiếp theo cần phát lại sau base.
3. **AOF manifest**: liệt kê các file thuộc tập AOF **đang có hiệu lực**, theo loại và thứ tự được Redis quản lý.

Ví dụ tên file minh họa:

```text
/var/lib/redis/
  appendonlydir/
    appendonly.aof.manifest
    appendonly.aof.1.base.rdb
    appendonly.aof.1.incr.aof
    appendonly.aof.2.incr.aof
```

**Không coi danh sách trên là cấu trúc cố định của mọi bản Redis.** Số lượng file, sequence, extension và cách đặt tên phụ thuộc trạng thái rewrite/phiên bản/cấu hình.

### 6.1. Ý nghĩa của manifest

Một manifest được Redis quản lý có thể mô tả những file tương tự:

```text
file appendonly.aof.1.base.rdb seq 1 type b
file appendonly.aof.1.incr.aof seq 1 type i
file appendonly.aof.2.incr.aof seq 2 type i
```

Đây là **ví dụ đọc hiểu**, không phải chỉ thị để tự tạo hoặc chỉnh sửa manifest trên production.

- `type b`: file **base**.
- `type i`: file **incremental**.
- `seq`: sequence mà Redis dùng trong quản lý các phần.
- Các file đã cũ thuộc thế hệ lịch sử, hoặc file phát sinh từ rewrite dang dở, **không nhất thiết** là thành phần của tập AOF đang được chọn để nạp.

Điểm quan trọng: **Redis quyết định chuỗi nạp theo manifest có hiệu lực**, không phải người vận hành sắp xếp tên file bằng thứ tự chữ cái rồi phát lại tất cả.

### 6.2. Trình tự nạp multi-part AOF

```mermaid
flowchart TD
    M["Đọc manifest AOF có hiệu lực"] --> B{"Base hiện hành thuộc loại gì?"}
    B -->|Base RDB| R["Nạp snapshot RDB trong AOF base"]
    B -->|Base AOF| A["Phát lại base dạng AOF"]
    R --> I1["Phát lại incremental AOF #1"]
    A --> I1
    I1 --> I2["Phát lại incremental AOF #2"]
    I2 --> IN["Tiếp tục theo thứ tự manifest"]
    IN --> D["Dataset cuối sau replay"]
```

Nếu manifest chỉ có một số phần, Redis nạp đúng các phần đó. Sơ đồ thể hiện hai incremental như ví dụ; nó không có nghĩa mọi server luôn có đúng hai incremental.

**Thứ tự là bắt buộc**: thay đổi cùng một key không có tính giao hoán. Nếu base có `counter=10` và hai incremental lần lượt `SET counter 20` rồi `INCR counter`, nạp đúng cho kết quả `21`; đảo thứ tự có thể dẫn tới kết quả khác.

### 6.3. Base ở định dạng RDB có ý nghĩa gì?

Khi bật lựa chọn như `aof-use-rdb-preamble yes` (nếu phiên bản hỗ trợ), Redis có thể tạo phần base chứa ảnh chụp theo định dạng RDB. Vì vậy lúc startup:

```text
AOF base (nội dung RDB) -> incremental AOF 1 -> incremental AOF 2 -> ...
```

Trong tình huống này, Redis **có bước nạp RDB**, nhưng đó là **RDB base nằm trong chuỗi AOF**, không phải mặc định mở thêm `dump.rdb` độc lập trước đó.

## 7. AOF rewrite và mối quan hệ với startup

Khi AOF tăng dài theo thời gian, Redis có thể rewrite AOF để tạo một biểu diễn ngắn hơn của **dataset hiện tại**, không cần giữ mọi thao tác lịch sử đã trở nên dư thừa.

Ví dụ lịch sử lệnh:

```text
SET cache:x old
SET cache:x new
SET cache:x newest
```

Không cần cả ba lệnh `SET` để xây lại trạng thái cuối của `cache:x` trong mọi trường hợp; một base mới có thể trực tiếp biểu diễn giá trị hiện tại. Tuy nhiên rewrite thực tế cần bảo đảm trạng thái các key/metadata và những thay đổi đến trong lúc rewrite vẫn được giữ đúng.

### 7.1. Điều gì xảy ra khi rewrite đang chạy?

Mô hình Redis 7+ theo khái niệm:

1. Redis đang phục vụ lệnh ghi và có tập AOF active.
2. Bắt đầu quá trình rewrite trong background để tạo **base mới**.
3. Những thay đổi mới trong lúc rewrite tiếp tục được ghi qua **incremental AOF phù hợp**.
4. Khi rewrite hoàn thành thành công, Redis chuyển **manifest active** sang tập base/incremental mới bằng cơ chế an toàn của phiên bản.
5. Các phần cũ không còn active có thể được dọn theo chính sách/quy trình Redis.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Redis primary
    participant D as Disk / AOF files
    R->>D: Base rewrite bắt đầu
    C->>R: SET order:42 paid
    R->>D: Append thay đổi vào incremental AOF
    R->>D: Hoàn tất base mới
    R->>D: Chuyển manifest active an toàn
    Note over R,D: Startup sau này nạp tập file active theo manifest
```

**Không chỉnh sửa thủ công manifest hoặc xóa incremental đang active.** Một file nhìn giống “cũ” theo timestamp vẫn có thể cần thiết để phục hồi, nhất là sau rewrite bị gián đoạn.

### 7.2. BGREWRITEAOF không tương đương BGSAVE

| Lệnh | Mục đích | Liên quan tới startup |
| --- | --- | --- |
| `BGSAVE` | Tạo snapshot RDB | Tệp RDB có thể được dùng khi startup ở chế độ RDB |
| `BGREWRITEAOF` | Viết lại representation AOF gọn hơn | Thay đổi cấu trúc base/incremental active của AOF |
| `CONFIG SET appendonly yes` | Thay đổi chế độ persistence đang chạy khi được hỗ trợ | Cần hiểu bootstrap AOF và cấu hình tồn tại sau restart |
| `SAVE` | Snapshot đồng bộ, có thể chặn Redis | Không nên dùng tùy tiện trên production |

Đừng cho rằng chỉ cần `BGREWRITEAOF` thành công là mọi dữ liệu đã được backup sang nơi khác. Rewrite là cơ chế **duy trì AOF tại node**, không phải một chiến lược backup/DR độc lập.

## 8. Tại sao AOF replay phải giữ đúng thứ tự?

AOF có thể chứa nhiều thao tác liên quan đến **cùng key**, thậm chí các thao tác có điều kiện phụ thuộc trạng thái trước đó.

Ví dụ:

```text
1. SET stock:sku1 10
2. DECRBY stock:sku1 3
3. INCRBY stock:sku1 1
4. EXPIRE stock:sku1 3600
```

Nội dung lưu bền phù hợp phải giúp Redis phục hồi giá trị và deadline tương ứng tại thời điểm nạp. Nếu thay đổi thứ tự:

- `DECRBY` trước `SET` có thể tạo giá trị trung gian khác.
- `SET` sau `EXPIRE` có thể thay đổi TTL.
- `DEL` trước hay sau `HSET` tạo kết quả khác.
- `XADD` vào Redis Streams phụ thuộc entry ID và thứ tự append.

Vì vậy **không được** nạp các incremental AOF dựa trên thời điểm sửa file trong file explorer, hoặc lấy ngẫu nhiên một incremental từ lần rewrite khác.

### 8.1. AOF có luôn ghi lại đúng cú pháp client gửi?

Không nên xem AOF là bản ghi audit từng request nguyên văn. Redis có thể lưu lệnh dưới dạng đã chuyển đổi để bảo đảm replay; ví dụ các thao tác hết hạn cần giữ **thời điểm hết hạn thực tế** thay vì chỉ thời lượng tương đối, và rewrite có thể biểu diễn trực tiếp trạng thái cuối.

Vì vậy:

- AOF phục vụ **khôi phục dữ liệu**, không thay thế audit log nghiệp vụ.
- Không suy từ một file AOF đã rewrite rằng mọi câu lệnh lịch sử đều còn.
- Không dùng tên lệnh đã nhìn thấy trong AOF như bằng chứng duy nhất về ai đã thay đổi dữ liệu.

## 9. TTL và thời gian thực: điều gì xảy ra khi Redis tắt lâu?

Redis lưu thông tin hết hạn theo một **mốc thời gian thực tế**, không phải một bộ đếm “đứng yên” khi tiến trình dừng. Khi khởi động lại, key có deadline đã qua có thể bị loại khỏi dataset trong quá trình nạp hoặc cơ chế expiration của Redis, thay vì xuất hiện với TTL ban đầu.

Ví dụ:

```text
09:00:00  SET session:42 token EX 60
09:00:10  Redis dừng
09:02:00  Redis restart
```

Deadline hết hạn của key đã là `09:01:00`. Tại `09:02:00`, không nên kỳ vọng key được “trả lại 60 giây TTL” chỉ vì nó tồn tại trong snapshot hoặc AOF.

### 9.1. TTL trong RDB

RDB có thể lưu thời điểm hết hạn của key. Khi nạp lại, Redis kiểm tra thời điểm đó với đồng hồ hệ thống và trạng thái node, rồi xử lý theo cơ chế expiration. Key hết hạn khi Redis offline **không nhất thiết được phục hồi như key còn sống**.

### 9.2. TTL trong AOF

Để tái tạo thời điểm hết hạn, Redis có cơ chế biểu diễn deadline trong nội dung AOF thích hợp, tránh việc phát lại `EXPIRE 60` ở startup rồi vô tình gia hạn thời gian sống thêm 60 giây.

Không đọc một đoạn AOF rời rạc rồi kết luận thời hạn của một key nếu chưa tính đến base, incremental và thời điểm reload.

### 9.3. Đồng hồ hệ điều hành là một ràng buộc

Nếu đồng hồ server bị sai hoặc thời gian nhảy mạnh:

- Key có thể bị xem là đã hết hạn sớm.
- Key có thể giữ lâu hơn kỳ vọng.
- Kết quả khác nhau giữa primary/replica và quá trình phục hồi có thể gây khó chẩn đoán.

Redis không giải quyết thay ứng dụng vấn đề thời gian đáng tin cậy. Hãy vận hành đồng bộ giờ, ghi metric clock drift và dùng deadline nghiệp vụ rõ ràng nếu TTL mang ý nghĩa an toàn.

## 10. Những tình huống khôi phục thường gặp

| Tình huống | Điều Redis có thể làm khi restart | Điểm cần xác minh |
| --- | --- | --- |
| Chỉ RDB, snapshot gần nhất ở T1 | Nạp trạng thái T1 | Những ghi T2..crash có thể mất |
| Chỉ AOF với fsync everysec | Nạp tập AOF hợp lệ hiện có | Các ghi chưa flush có thể mất |
| Cả RDB và AOF bật | Ưu tiên AOF hợp lệ | Không coi RDB độc lập là nguồn nạp chính |
| Redis 7+ AOF multi-part | Đọc manifest, base và incremental theo thứ tự active | Không tự xếp file dựa vào tên |
| AOF base chứa RDB preamble | Đọc RDB ở base rồi replay incremental | Khác với `dump.rdb` độc lập |
| AOF rewrite đang dang dở khi crash | Phục hồi theo metadata/tập file có hiệu lực và quy tắc phiên bản | Không xóa/move file thủ công |
| Key hết TTL lúc Redis offline | Có thể không xuất hiện sau nạp | Deadline tuyệt đối, đồng hồ server |
| AOF bị cắt ở cuối | Tùy `aof-load-truncated` và trạng thái file | Kiểm tra log, đánh giá mất lệnh cuối |
| RDB/AOF lỗi nghiêm trọng | Redis có thể không startup bình thường | Không mặc định fallback/repair |
| Replica vừa khởi động | Có thể tải từ local persistence rồi đồng bộ với primary | Dữ liệu cuối chịu tác động replication |
| Redis Cluster failover | Primary mới có thể có tập dữ liệu khác phần cuối chưa replicate | RPO, replication lag, resync client |

**Không đồng nhất hai loại mất dữ liệu:** mất ghi **chưa fsync** và mất ghi **chưa replicate** là hai cửa sổ rủi ro khác nhau. Một RDB/AOF tốt ở primary không tự bảo đảm replica được promote đã có mọi ghi đó.

## 11. Khi AOF bị lỗi: không dựa vào fallback tưởng tượng

Một nguyên nhân startup thất bại là tệp AOF thiếu, bị cắt, hỏng, sai quyền đọc hoặc manifest không khớp với các tệp thành phần.

### 11.1. AOF truncated ở cuối

Khi hệ thống crash trong lúc ghi append, đoạn cuối AOF có thể là một command chưa ghi đủ byte. Redis có cấu hình:

```text
aof-load-truncated yes
```

Ở các phiên bản hỗ trợ, lựa chọn này có thể cho phép Redis xử lý AOF bị cắt **ở phần cuối** trong một số tình huống, khôi phục phần hợp lệ và tiếp tục khởi động. Việc đó **có thể làm mất các thao tác cuối chưa hoàn chỉnh**, nên phải ghi nhận trong sự cố.

**Không suy mọi dạng AOF corruption đều được sửa tự động.** Lỗi bên trong file, manifest không hợp lệ, disk I/O hoặc tệp base thiếu là vấn đề khác với một đoạn command cuối bị cắt.

### 11.2. RDB checksum/version không hợp lệ

Nếu snapshot RDB bị hỏng hoặc dùng định dạng không được bản Redis hiện tại hỗ trợ, Redis có thể từ chối nạp. Hạ cấp Redis xuống phiên bản cũ sau khi đã ghi dữ liệu bằng phiên bản mới cũng cần kiểm tra format compatibility.

### 11.3. Công cụ chẩn đoán offline

Các tiện ích Redis có thể gồm:

```text
redis-check-rdb <rdb-file>
redis-check-aof <aof-file-or-manifest-as-supported>
```

Kiểu đối số chính xác của `redis-check-aof` với **multi-part AOF** phụ thuộc phiên bản công cụ. Phải đọc trợ giúp của **cùng phiên bản Redis** và xác định đúng manifest/file; không chạy command trên file production đang được Redis ghi.

**Cực kỳ quan trọng:** tùy chọn sửa như `redis-check-aof --fix` có thể **cắt bỏ phần dữ liệu hỏng**, dẫn đến mất thêm thông tin. Chỉ cân nhắc sau khi **sao lưu nguyên trạng các tệp liên quan**, xác nhận quy trình và đánh giá RPO/RTO, tốt nhất thực hiện trên bản copy offline.

### 11.4. Checklist trước khi sửa file

1. Dừng các thao tác ghi vào tập file cần phân tích theo quy trình vận hành an toàn.
2. Sao lưu **toàn bộ** AOF manifest, base, incremental và RDB liên quan, giữ timestamp/permission nếu có thể.
3. Thu thập Redis startup logs và phiên bản chính xác.
4. Kiểm tra `dir`, `appenddirname`, mount point, owner/quyền file và dung lượng ổ.
5. Chạy công cụ kiểm tra **chỉ đọc** trên bản copy nếu phù hợp.
6. Xác định khoảng dữ liệu có thể mất và phương án khôi phục từ nguồn nghiệp vụ/backup.
7. Chỉ sau đó mới đánh giá sửa/cắt AOF hoặc chuyển nguồn khôi phục, theo runbook đã phê duyệt.

Không tự xóa manifest hoặc rename `appendonly.aof.*` vì thấy “tệp thừa”. Một thao tác sai có thể biến lỗi có thể cứu được thành mất dataset.

## 12. Đọc cấu hình để biết Redis sẽ tìm file ở đâu

Trên **Redis đang chạy và tài khoản được phép**, có thể quan sát:

```bash
redis-cli CONFIG GET dir
redis-cli CONFIG GET dbfilename
redis-cli CONFIG GET save
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appendfilename
redis-cli CONFIG GET appenddirname
redis-cli CONFIG GET appendfsync
redis-cli CONFIG GET aof-use-rdb-preamble
```

Không phải mọi tùy chọn đều xuất hiện hoặc được phép xem trên mọi phiên bản/managed service. Đặc biệt, `appenddirname` gắn với layout AOF đa phần của Redis mới, không nên dùng để suy layout Redis cũ.

### 12.1. Runtime config và file config khác nhau

`CONFIG SET appendonly yes` (nếu được phép và được hỗ trợ) thay đổi trạng thái chạy hiện tại và có thể bắt đầu quá trình chuẩn bị persistence. Nhưng **thay đổi runtime không mặc nhiên tồn tại sau restart** nếu không được ghi vào file/config deployment bền vững tương ứng.

Để biết **lần khởi động tiếp theo** Redis chọn nguồn nào, phải kiểm tra:

- File `redis.conf` hoặc command-line arguments được dùng khi startup.
- ConfigMap, environment, Helm values hoặc cấu hình của managed service.
- `dir`/volume mount thật và trạng thái file.
- Phiên bản Redis và cơ chế nạp AOF của bản đó.

**Không chỉ nhìn `CONFIG GET` trên tiến trình hiện tại rồi kết luận container mới sẽ có cùng cấu hình.**

## 13. Thực hành an toàn: nhìn quá trình restart trong Docker

Lab dưới đây tạo **container và Docker volume riêng**, không đụng vào Redis production. Cần có Docker và image Redis hỗ trợ RDB/AOF. Ví dụ dùng image `redis:7.4` làm môi trường Redis 7.x; phiên bản này là lựa chọn cho bài lab, không phải cam kết đây là bản mới nhất.

### 13.1. Chuẩn bị volume và chạy Redis với cả RDB, AOF

```bash
docker volume create redis-startup-lab

docker run -d --name redis-startup-lab \
  -p 16379:6379 \
  -v redis-startup-lab:/data \
  redis:7.4 redis-server \
    --dir /data \
    --appendonly yes \
    --appendfsync everysec \
    --save 60 1
```

Nếu tên container hoặc volume đã tồn tại, **kiểm tra và dọn đúng tài nguyên lab được sở hữu**, không đổi lệnh thành xóa volume Redis đang dùng bởi dịch vụ khác. Port `16379` là ví dụ; chỉ publish trên môi trường test được phép.

### 13.2. Tạo dữ liệu gồm nhiều kiểu

```bash
redis-cli -p 16379 SET lab:persist:007:counter 10
redis-cli -p 16379 INCR lab:persist:007:counter
redis-cli -p 16379 HSET lab:persist:007:user name An level 3
redis-cli -p 16379 SADD lab:persist:007:tags redis java
redis-cli -p 16379 RPUSH lab:persist:007:list a b c
redis-cli -p 16379 XADD lab:persist:007:stream '*' eventId evt-1 type CREATED
redis-cli -p 16379 SET lab:persist:007:temp short EX 15
```

Nội dung này cho phép so sánh dữ liệu số, Hash, Set, List, Stream và TTL sau khi restart.

### 13.3. Tạo snapshot và quan sát persistence

```bash
redis-cli -p 16379 BGSAVE
redis-cli -p 16379 INFO persistence
redis-cli -p 16379 CONFIG GET appendonly
redis-cli -p 16379 CONFIG GET dir
redis-cli -p 16379 CONFIG GET appenddirname
```

`BGSAVE` là thao tác bất đồng bộ. Redis có thể đang chạy snapshot trong background khi `INFO persistence` được đọc; cần kiểm tra trạng thái hoàn tất trước khi kết luận đã có snapshot đầy đủ.

**Chú ý:** vì AOF cũng đang bật, việc bạn vừa gọi `BGSAVE` không làm Redis chuyển ưu tiên startup sang snapshot `dump.rdb`.

### 13.4. Restart và kiểm tra dữ liệu

```bash
docker stop redis-startup-lab
docker start redis-startup-lab

docker logs redis-startup-lab
redis-cli -p 16379 PING
redis-cli -p 16379 INFO persistence
redis-cli -p 16379 GET lab:persist:007:counter
redis-cli -p 16379 HGETALL lab:persist:007:user
redis-cli -p 16379 SMEMBERS lab:persist:007:tags
redis-cli -p 16379 LRANGE lab:persist:007:list 0 -1
redis-cli -p 16379 XRANGE lab:persist:007:stream - +
redis-cli -p 16379 TTL lab:persist:007:temp
```

Kỳ vọng các key **chưa hết hạn** xuất hiện nếu dữ liệu đã được ghi và phục hồi thành công. Key `temp` có thể đã hết hạn nếu quá 15 giây. Quan sát logs để biết Redis đã khôi phục từ các AOF file tương ứng; thông điệp log chính xác phụ thuộc phiên bản.

**Giới hạn của lab này:** `docker stop` là dừng **có kiểm soát**, không mô phỏng mất điện đột ngột. Nó không chứng minh giới hạn mất dữ liệu khi kernel crash hoặc ổ đĩa mất điện. Ngoài ra, Redis có thể cập nhật RDB khi shutdown, vì vậy chỉ so sánh giá trị cuối **không đủ làm bằng chứng thực nghiệm độc lập cho thứ tự ưu tiên AOF/RDB**; cần đối chiếu cấu hình và log nạp thực tế.

### 13.5. Quan sát multi-part AOF mà không sửa tay

Trong container lab:

```bash
docker exec redis-startup-lab redis-cli CONFIG GET appenddirname
docker exec redis-startup-lab redis-cli INFO persistence
```

Để xem nội dung thư mục volume, sử dụng công cụ đọc/list được phép trong Docker lab. **Không chỉnh sửa tệp `*.manifest`, `*.base.rdb` hoặc `*.incr.aof` trong lúc Redis đang chạy.**

Nếu muốn thử `BGREWRITEAOF` trên lab:

```bash
redis-cli -p 16379 BGREWRITEAOF
redis-cli -p 16379 INFO persistence
```

Theo dõi quá trình rewrite hoàn tất. Sau đó quan sát số lượng file/manifest bằng phương thức đọc của môi trường lab, và so sánh với trạng thái trước rewrite. **Không chạy rewrite nhiều lần liên tục trên cluster production** chỉ để xem thay đổi tên tệp.

### 13.6. Dọn lab

```bash
docker stop redis-startup-lab
docker rm redis-startup-lab
```

Nếu muốn xóa **volume của lab** và chấp nhận mất toàn bộ dữ liệu thử:

```bash
docker volume rm redis-startup-lab
```

Chỉ thực hiện dòng cuối sau khi xác nhận **đúng tên volume lab**, không phải volume production hoặc volume được dùng chung với container khác. Bài học không yêu cầu chạy các lệnh này trong workspace hiện tại.

## 14. Lab bổ sung: RDB-only và ý nghĩa checkpoint

Để phân biệt việc “nạp snapshot” với “replay các ghi mới hơn”, có thể tạo một **Redis lab thứ hai với AOF tắt**:

```bash
docker volume create redis-rdb-only-lab

docker run -d --name redis-rdb-only-lab \
  -p 16380:6379 \
  -v redis-rdb-only-lab:/data \
  redis:7.4 redis-server --dir /data --appendonly no --save ""
```

Vì `--save ""` tắt snapshot tự động trong ví dụ, ứng dụng sẽ chủ động gọi `BGSAVE`:

```bash
redis-cli -p 16380 SET lab:persist:007:rdb-point A
redis-cli -p 16380 BGSAVE
redis-cli -p 16380 INFO persistence
```

Sau khi xác nhận `BGSAVE` **đã hoàn tất thành công**, ghi thêm giá trị B:

```bash
redis-cli -p 16380 SET lab:persist:007:rdb-point B
```

Để minh họa **mất thay đổi chưa nằm trong RDB** trong một lab riêng, bạn có thể dừng với chế độ **không tạo thêm snapshot**:

```bash
redis-cli -p 16380 SHUTDOWN NOSAVE
docker start redis-rdb-only-lab
redis-cli -p 16380 GET lab:persist:007:rdb-point
```

Trong điều kiện lab không có thao tác khác và RDB tại mốc A đã hoàn tất, giá trị được nạp có thể là **A**, không phải B. Đây là hệ quả của việc chỉ giữ RDB cũ và chủ động không snapshot thêm, **không phải mô phỏng crash thật**.

Không dùng `SHUTDOWN NOSAVE` trên production khi chưa có kế hoạch và quyền vận hành phù hợp; nó có thể làm mất các thay đổi chưa nằm trong snapshot.

## 15. Khi Redis đang LOADING: ứng dụng nhìn thấy gì?

Trong quá trình nạp dataset, Redis có thể chưa thể đáp ứng các lệnh ứng dụng bình thường. Client có thể gặp phản hồi kiểu:

```text
LOADING Redis is loading the dataset in memory
```

Một số lệnh quản trị/chẩn đoán có thể được cho phép trong lúc loading theo phiên bản/cấu hình, nhưng **không nên dựa vào `GET`/`SET` thành công cho tới khi Redis thực sự sẵn sàng**.

### 15.1. Quan sát bằng INFO persistence

```bash
redis-cli INFO persistence
```

Các field thường hữu ích (khả năng xuất hiện phụ thuộc phiên bản):

| Thông tin | Ý nghĩa |
| --- | --- |
| `loading` | Redis có đang ở giai đoạn nạp dữ liệu hay không |
| `rdb_bgsave_in_progress` | Có tiến trình snapshot RDB background đang chạy |
| `aof_rewrite_in_progress` | Có tiến trình rewrite AOF background đang chạy |
| `aof_enabled` | Trạng thái AOF của tiến trình |
| `aof_last_write_status` | Tình trạng các thao tác ghi AOF gần đây |
| `rdb_last_bgsave_status` | Kết quả snapshot gần đây |
| `aof_last_bgrewrite_status` | Kết quả rewrite AOF gần đây |

**Không nhầm:** `rdb_bgsave_in_progress=1` là trạng thái tạo snapshot **khi server đang chạy**; nó không có nghĩa Redis đang nạp RDB từ disk ở startup.

### 15.2. Vì sao khởi động có thể chậm?

- Dataset/append log lớn.
- Quá nhiều incremental AOF phải replay hoặc file AOF chưa rewrite phù hợp.
- Disk chậm, IOPS bị giới hạn, môi trường ảo hóa/container tranh chấp I/O.
- RAM không đủ, memory cgroup limit quá thấp, swap hoặc OS OOM killer.
- Chi phí khởi tạo dữ liệu chuyên biệt/module, dữ liệu có cardinality lớn.
- Redis phải xử lý metadata và kiểm tra dữ liệu hết hạn.
- Sau khi local loading xong, replica còn phải đồng bộ với primary hoặc cluster còn phải ổn định topology.

Không khắc phục “Redis loading chậm” bằng cách mặc định xóa AOF hoặc tăng timeout vô hạn. Cần đo dung lượng dữ liệu, thời gian từng giai đoạn, RAM/IOPS và tính bền vững mong muốn trước.

## 16. Replica và Redis Cluster: nạp local chưa phải toàn bộ câu chuyện

Redis replication tạo một tầng khác với persistence:

```text
Primary có dataset được phục vụ
         |
         | Replication / full sync / incremental sync
         v
Replica có dataset của mình
```

Khi replica khởi động:

1. Nó có thể đọc dữ liệu persistence địa phương nếu cấu hình/phiên bản cho phép.
2. Nó kết nối tới primary và thực hiện đồng bộ theo cơ chế replication.
3. Khi cần **full resynchronization**, replica có thể phải tiếp nhận dataset từ primary và thay thế trạng thái địa phương tương ứng.
4. Sau sync, trạng thái phục vụ đọc phụ thuộc cấu hình read replica, replication lag và mức đồng bộ.

**Không coi dữ liệu vừa đọc từ local RDB/AOF của replica là final state của hệ thống** nếu replication còn đang diễn ra.

### 16.1. Cluster failover và các ghi chưa replicate

Giả sử primary P nhận `SET k latest` và trả `OK`. Trước khi replica R nhận thay đổi đó, P chết; R được promote thành primary mới. Dù P có AOF tốt trên ổ đĩa riêng, cluster đang hoạt động có thể phục vụ trạng thái từ R **chưa có thay đổi mới nhất**.

Vì vậy:

- **AOF/RDB giải quyết recovery của từng node.**
- **Replication/failover giải quyết việc chuyển trạng thái giữa node và availability.**
- Hai cơ chế bổ sung cho nhau nhưng không tạo tính nhất quán mạnh tuyệt đối một cách mặc định.

Những nghiệp vụ không được phép mất ghi phải đánh giá RPO/RTO và kiến trúc nguồn dữ liệu, không coi Redis `WAIT` hoặc AOF fsync là một transaction đồng bộ trên mọi node trong mọi trường hợp.

### 16.2. Redis Cluster và số database

Redis Cluster thường chỉ hỗ trợ database logic `0`, khác với Redis standalone có thể sử dụng nhiều logical database trong cấu hình phù hợp. Khi phục hồi backup từ standalone sang cluster, không thể mặc định các namespace DB logical trước đó được giữ y nguyên.

Thiết kế Redis Cluster phải xét slot distribution, key namespace, replica topology và tương thích restore. Việc Redis startup nạp thành công tệp persistence **không tự chứng minh** topology cluster đã sẵn sàng phục vụ toàn bộ slot.

## 17. Thứ tự nạp và các kiểu dữ liệu Redis

Redis RDB/AOF phục hồi dataset được hỗ trợ, không chỉ riêng String. Mỗi kiểu dữ liệu có yêu cầu kiểm tra riêng:

| Kiểu dữ liệu | Trạng thái cần kiểm tra sau restart |
| --- | --- |
| String và counter | Giá trị số, TTL, bất biến không âm |
| Hash | Field/value, kiểu schema ở ứng dụng |
| Set | Membership, không giả định thứ tự |
| Sorted Set | Member và score, thứ tự khi truy vấn theo score |
| List | Thứ tự phần tử, số item tồn tại |
| Streams | Entry ID, field/value, độ dài, retention |
| Streams consumer groups | Cursor, trạng thái PEL/pending còn phù hợp, ACK |
| HyperLogLog/Bitmap/Bitfield | Trạng thái ước lượng/bit, nguồn để rebuild nếu cần |
| JSON/Search/TimeSeries/Vector bổ sung | Tương thích module/bản phân phối, index, schema và thời gian rebuild |

### 17.1. Streams sau restart

Nếu Stream và metadata consumer group đã được ghi bền vững, Redis có thể phục hồi chúng theo cơ chế persistence. Tuy nhiên:

- Không coi một entry trong Stream là “đã xử lý” chỉ vì Redis nạp thành công.
- Worker có thể crash **sau DB commit nhưng trước `XACK`**, dẫn tới retry và cần idempotency.
- Nếu retention đã xóa payload trước khi khôi phục PEL, cần đối soát nguồn.
- `XREADGROUP ... >` không tự lấy pending cũ của consumer; dùng cơ chế recovery riêng.

Điều này giúp thấy rõ: **phục hồi dữ liệu Redis** khác với **phục hồi tiến độ nghiệp vụ** của Java worker.

### 17.2. Pub/Sub subscriber không được nạp lại

`SUBSCRIBE`/`SSUBSCRIBE` là trạng thái đăng ký trên connection. Redis restart không “nạp lại subscriber” từ RDB/AOF. Java phải reconnect và subscribe lại; mọi thông điệp phát trong thời gian offline có thể bị bỏ lỡ.

### 17.3. Search index và dữ liệu chuyên biệt

Khi ứng dụng dùng Redis Search/JSON/Vector/Time Series:

1. Kiểm tra Redis distribution/version sau restart có hỗ trợ kiểu dữ liệu/lệnh tương ứng.
2. Xác định các file persistence có được restore trong môi trường cùng capability không.
3. Đánh giá index có cần rebuild hoặc trở lại trạng thái ready sau khi nạp dataset không.
4. Kiểm tra các truy vấn đặc trưng bằng client thực tế, không chỉ `PING`.

Không cố sửa `unknown command FT.SEARCH` bằng cách đổi thứ tự RDB/AOF nếu server đích thật sự thiếu Search capability.

## 18. Java: readiness sau Redis restart

Một ứng dụng Java/Spring Boot có thể reconnect TCP rất nhanh nhưng Redis vẫn đang nạp dataset, đang failover, replica đang sync hoặc index chưa ready. Khi đó một kiểm tra `PING` là **tín hiệu sống**, không phải bằng chứng mọi dữ liệu nghiệp vụ đã phục hồi.

### 18.1. Tách liveness và readiness

| Kiểm tra | Câu hỏi |
| --- | --- |
| TCP/connect | Có thể kết nối đến endpoint không? |
| `PING` | Server phản hồi lệnh cơ bản không? |
| `INFO persistence` | Có đang `loading`, có lỗi persistence không? |
| `INFO replication` | Node có đúng role; replica sync/lag chấp nhận được không? |
| Đọc một key/cấu trúc đại diện | Dataset cần thiết có truy cập được không? |
| Kiểm tra Search/Functions nếu bắt buộc | Index/function/library đã sẵn sàng chưa? |
| Readiness nghiệp vụ | Có an toàn để nhận traffic/khởi chạy worker không? |

**Một key có thể vắng mặt do TTL hợp lệ**. Vì vậy không dùng riêng `GET key == null` làm bằng chứng “Redis phục hồi thất bại”; cần định nghĩa marker/readiness hay dữ liệu đại diện không hết hạn phù hợp với kiến trúc.

### 18.2. Ví dụ Java với Lettuce

Đoạn code sau minh họa việc **đọc thông tin trạng thái**, không tự tạo dữ liệu hoặc sửa file Redis:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisStartupInspection {
    public static void main(String[] args) {
        RedisClient client =
            RedisClient.create("redis://127.0.0.1:16379");
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisCommands<String, String> commands = connection.sync();

            String pong = commands.ping();
            String persistence = commands.info("persistence");
            String replication = commands.info("replication");

            System.out.println("PING=" + pong);
            System.out.println(persistence);
            System.out.println(replication);
        } finally {
            client.shutdown();
        }
    }
}
```

**Lưu ý:**

- Đây là ứng dụng Java sử dụng phiên bản Lettuce có các API trên; xác minh với dependency thực tế.
- Đọc thông tin `INFO` có thể cần ACL, và managed service có thể giới hạn.
- Không parse `INFO` bằng cách chỉ tìm một chuỗi bất kỳ rồi coi đó là hợp đồng vĩnh viễn; cần kiểm tra key/value theo phiên bản.
- **Không log toàn bộ thông tin cấu hình chứa dữ liệu nhạy cảm** trong hệ thống production.
- Ví dụ chưa phải một HealthIndicator production; cần timeout, exception handling, TLS/ACL, topology và ngữ nghĩa role phù hợp.

### 18.3. Quy trình readiness minh họa

```text
function redisApplicationReady():
    if cannotConnect:
        return NOT_READY

    info = readPersistenceInfoIfAuthorized()
    if info.loading == 1:
        return NOT_READY

    role = inspectRoleAndReplicationHealth()
    if roleNotAcceptableForWorkload:
        return NOT_READY

    if requiredIndexOrFunctionNotAvailable:
        return NOT_READY

    if requiredDataInvariantNotSatisfied:
        return NOT_READY

    return READY
```

Nếu `INFO` bị cấm, không tự động coi server READY. Hãy dùng health check có quyền tối thiểu được duyệt hoặc cách kiểm tra workload thực tế. Khi hệ thống có nhiều Redis nodes, readiness phải được định nghĩa theo **endpoint/role và các shard mà dịch vụ cần**, không chỉ một node ngẫu nhiên.

### 18.4. Retry và idempotency sau mất kết nối

Giả sử Java gọi:

```text
INCR order:counter
```

nhưng mất kết nối trước khi nhận phản hồi. Redis có thể đã xử lý `INCR` rồi crash/restart. Khi Java reconnect, không thể suy chắc lệnh “chưa chạy” chỉ vì không nhận `OK`/integer reply. Retry mù có thể tăng hai lần.

Hướng xử lý:

1. Phân loại **UNKNOWN outcome** riêng với Redis error reply được xác nhận.
2. Dùng operation ID và cơ chế idempotency cho các ghi quan trọng.
3. Đối soát trạng thái sau restart từ nguồn sự thật nghiệp vụ.
4. Giới hạn retry với backoff và jitter để tránh dồn tải lúc Redis đang LOADING.
5. Với Redis Streams worker, kiểm tra pending, consumer name/claim và commit của DB trước `XACK`.

## 19. Monitoring: chứng minh Redis đã nạp xong

Các nguồn quan sát hữu ích:

### 19.1. Redis startup logs

Logs có thể cho biết:

- Đường dẫn/tên nguồn persistence được sử dụng.
- Bắt đầu và hoàn tất nạp RDB/AOF, thời gian nạp.
- Quá trình đọc base/incremental AOF hoặc phát hiện manifest.
- Lỗi checksum, format, I/O, permission hoặc truncated AOF.
- Các bước replication/sync khi node là replica.

Nội dung log khác nhau giữa phiên bản và cách Redis được chạy. **Đừng dựng script parsing log cứng theo một thông điệp duy nhất mà không kiểm thử.**

### 19.2. INFO persistence

```bash
redis-cli INFO persistence
```

Khi đang startup hoặc sau startup, thông tin có thể phản ánh `loading` và trạng thái RDB/AOF. Nếu Redis chưa chấp nhận kết nối hoặc chỉ hỗ trợ tập lệnh hạn chế khi LOADING, dùng logs/service monitor để đánh giá.

### 19.3. INFO replication và Cluster

```bash
redis-cli INFO replication
redis-cli INFO server
redis-cli INFO memory
```

Trong Redis Cluster khi được phép:

```bash
redis-cli CLUSTER INFO
redis-cli CLUSTER SHARDS
```

Không phải mọi Redis bản cũ hỗ trợ `CLUSTER SHARDS`. Managed service có thể trả lỗi `NOPERM` hoặc không cho xem topology; đó là vấn đề quyền/khả năng endpoint, không tự chứng minh persistence hỏng.

### 19.4. Những metric nên có

| Metric | Ý nghĩa |
| --- | --- |
| Startup load duration | Thời gian từ bắt đầu load tới sẵn sàng phục vụ |
| Dataset keys và memory footprint | Quy mô dữ liệu đã nạp |
| RDB/AOF last status | Có lần snapshot/rewrite/write gần đây thất bại không |
| AOF size và rewrite frequency | Dấu hiệu AOF tăng dài gây tốn I/O |
| Loading progress / errors | Chậm ở load hay bị block bởi lỗi file |
| Redis restart count | Tần suất server phải khởi động lại |
| Replica sync health/lag | Dữ liệu nạp local đã đồng bộ tới đâu |
| Java reconnect/readiness latency | Ứng dụng trở lại READY lúc nào |
| Data invariants drift | Có key/count/Stream entry nào lệch so với nguồn |
| RPO verification | Số ghi đáng lẽ bền vững nhưng thực tế chưa phục hồi |

Các tên metric là **gợi ý vận hành**, không nhất thiết trùng tên metric mặc định của Redis exporter.

## 20. Runbook khi restart và dữ liệu “biến mất”

Giả sử Redis vừa khởi động nhưng API Java báo một key quan trọng không tồn tại. **Đừng lập tức sửa Redis bằng cách ghi đè key mới hoặc xóa toàn bộ persistence.** Dùng quy trình:

1. **Xác nhận đúng endpoint và logical DB**: dev/staging/prod, host/port, Cluster slot, credentials, DB number.
2. **Kiểm tra role**: có đang đọc từ replica lag hoặc một primary vừa bị failover không?
3. **Đọc cấu hình startup**: `appendonly`, `dir`, `dbfilename`, `appenddirname`, file config/volume.
4. **Đọc logs**: nguồn RDB/AOF nào được Redis sử dụng, có báo lỗi/truncated/recovery không?
5. **Quan sát `INFO persistence` và memory**: server đã load xong chưa, có lỗi I/O hoặc OOM không?
6. **Kiểm tra TTL**: key có hết hạn khi server offline không? Đồng hồ server có đúng không?
7. **Đối chiếu AOF/RDB backups** trên bản copy offline theo quy trình: snapshot được tạo lúc nào, AOF có đủ phần không?
8. **Đối soát nguồn nghiệp vụ**: DB/outbox/transaction logs có bản ghi nào mới hơn dữ liệu khôi phục không?
9. **Xác định phạm vi mất dữ liệu** và chạy chiến lược rebuild/replay được phê duyệt.
10. **Sửa nguyên nhân lâu dài**: fsync, volume, backup, replication/failover, readiness, monitoring.

### 20.1. Sự cố “bật AOF nhưng server khởi động rỗng”

Những nghi vấn ưu tiên:

- AOF được bật **sau** khi dữ liệu có sẵn nhưng quá trình khởi tạo/ghi AOF không hoàn tất như mong đợi.
- Redis khởi động với `dir`/`appenddirname` khác, container thiếu volume mount.
- File AOF/manifest không có dữ liệu active như dự kiến.
- Tệp bị xóa/đổi tên hoặc permission không đúng.
- Khôi phục nhầm volume của môi trường khác.
- Redis đã startup thành công nhưng đang phục vụ DB/slot/role khác với ứng dụng yêu cầu.

Không suy “Redis chắc chắn ưu tiên RDB nếu AOF không đủ”. Cần log và dữ liệu thực tế của phiên bản đang chạy.

### 20.2. Sự cố “RDB có key nhưng sau startup không có”

Hãy hỏi:

1. AOF đang bật và được ưu tiên nạp hay không?
2. Key có TTL đã hết hạn tại thời điểm startup không?
3. RDB đang xem có đúng file/path mà Redis hiện dùng không?
4. Có replica sync hoặc key eviction/update sau khi loading không?
5. Key thuộc DB logic/slot khác không?

Một RDB thủ công chứa key **không chứng minh** Redis startup vừa nạp chính RDB đó.

## 21. Backup/restore và chuyển phiên bản

**Persistence không đồng nghĩa backup.** Redis có thể ghi đè snapshot RDB hoặc rewrite AOF tại cùng node; ổ đĩa hỏng, thao tác sai hoặc xóa volume có thể làm mất cả dữ liệu hoạt động lẫn tệp persistence.

Một chiến lược sao lưu cần:

- Bản copy nhất quán của snapshot/AOF theo quy trình hỗ trợ.
- Nơi lưu tách biệt khỏi node/volume đang chạy.
- Quy tắc retention và xác minh khả năng đọc.
- Restore test định kỳ trên môi trường độc lập.
- Tài liệu version/module compatibility và RPO/RTO.
- Quyền truy cập, mã hóa và kiểm toán file backup.

### 21.1. Multi-part AOF cần bản copy nhất quán

Không nên chỉ copy mỗi file `*.incr.aof` mới nhất rồi gọi đó là backup đầy đủ. Bộ AOF có thể cần:

```text
manifest active
base active
incremental file(s) active theo manifest
```

Nếu copy các file vào những thời điểm khác nhau trong lúc rewrite và manifest chuyển thế hệ, có thể thu được tập file **không nhất quán**. Dùng snapshot/backup mechanism được Redis hoặc nhà cung cấp hỗ trợ, sau đó **restore test**.

### 21.2. Tương thích giữa phiên bản

Khi nâng/hạ cấp Redis:

- Kiểm tra RDB/AOF format compatibility.
- Kiểm tra cách Redis 7+ quản lý multi-part AOF so với bản cũ.
- Kiểm tra các module/dữ liệu chuyên biệt được cài trên đích.
- Không hạ cấp rồi mong bản cũ đọc mọi file mới mà không cần thử nghiệm.
- Bảo đảm rollback plan có bản backup **trước nâng cấp** và thử restore cụ thể.

Với Redis managed service, không tự chỉnh file persistence trên host nếu nhà cung cấp không hỗ trợ. Thay vì vậy, dùng phương thức snapshot/export/import chính thức và xác minh bằng workload thực.

## 22. Những hiểu nhầm phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Redis chỉ chạy trong RAM nên restart luôn mất hết.” | Redis có thể phục hồi từ RDB/AOF nếu cấu hình và dữ liệu hợp lệ |
| “Có RDB và AOF thì luôn nạp dump.rdb trước rồi cộng AOF.” | Khi AOF bật, **AOF hợp lệ thường được ưu tiên** |
| “Base AOF .rdb là dump.rdb độc lập.” | Nó có thể là **RDB preamble bên trong bộ AOF** |
| “Manifest chỉ để đọc cho vui, file nào mới nhất cứ nạp.” | Manifest xác định **tập file active và thứ tự** |
| “Có thể bỏ mọi file AOF cũ theo timestamp.” | Một số file vẫn cần để replay hoặc phục hồi rewrite |
| “BGREWRITEAOF xóa mọi lịch sử lỗi và là backup.” | Nó tối ưu biểu diễn AOF, không thay backup/DR |
| “appendfsync everysec chắc chắn không mất quá 1 giây.” | Đây là đặc tính thực hành gần đúng, không phải SLA cứng |
| “Client nhận OK là dữ liệu đã fsync mọi nơi.” | Reply, fsync và replication là các mốc khác nhau |
| “TTL dừng đếm khi server tắt.” | Deadline tiếp tục trôi theo thời gian thực |
| “Key còn trong RDB thì nhất định phải có sau restart.” | Có thể hết hạn hoặc AOF được ưu tiên |
| “AOF bị hỏng thì Redis tự fallback sang RDB.” | Không được mặc định; phải xem phiên bản, log, recovery policy |
| “redis-check-aof --fix luôn an toàn.” | Có thể phải cắt phần dữ liệu; chỉ chạy trên bản copy/được duyệt |
| “Loading=1 nghĩa là BGSAVE đang chạy.” | Loading là **nạp dataset**; BGSAVE là **ghi snapshot** |
| “PING thành công chứng minh Redis phục hồi đủ nghiệp vụ.” | Cần kiểm tra dataset, role, replication, index/readiness |
| “Replica có local AOF đầy đủ thì failover không thể mất ghi.” | Replica có thể chưa nhận các ghi mới từ primary |
| “Redis Streams nạp xong thì mọi event đã được xử lý.” | PEL/ACK và commit DB là vấn đề ứng dụng |
| “Pub/Sub subscriber được lưu trong RDB.” | Connection/subscription không được replay |
| “CONFIG SET luôn tồn tại qua restart.” | Cần kiểm tra cấu hình deployment/file thực |
| “AOF file lớn chỉ ảnh hưởng dung lượng đĩa.” | Replay, I/O, startup time và RAM cũng bị tác động |
| “Redis restart thành công là không cần restore test.” | Cần xác minh dữ liệu và RPO/RTO có bằng chứng |

## 23. Câu hỏi tự kiểm tra và tình huống thiết kế

1. Redis lưu dataset phục vụ request ở đâu? RDB và AOF đóng vai trò gì?
2. Redis chọn nguồn nào khi cùng bật RDB và AOF? Vì sao?
3. “Nạp RDB base nằm trong AOF” khác “nạp dump.rdb độc lập” như thế nào?
4. Redis 7+ multi-part AOF gồm những thành phần gì? Manifest dùng để làm gì?
5. Trong multi-part AOF, thứ tự cơ bản của base và các incremental là gì?
6. Tại sao không được lấy mọi file `*.incr.aof` theo timestamp rồi phát lại?
7. `BGREWRITEAOF` giúp điều gì? Khi có write mới lúc rewrite, thông tin đó được giữ bằng cơ chế nào?
8. `BGSAVE` có làm Redis ưu tiên dump.rdb nếu AOF vẫn bật không?
9. So sánh ưu/nhược của chỉ RDB, chỉ AOF và dùng cả hai về thời gian phục hồi, RPO và disk I/O.
10. `appendfsync always`, `everysec` và `no` khác nhau như thế nào? Vì sao không coi everysec là SLA cứng?
11. Một key `SET EX 60` tại 09:00 nhưng Redis restart lúc 09:02. Có nên xuất hiện key với TTL 60 mới không?
12. RDB chứa một key nhưng sau restart không tìm thấy. Kể ba nguyên nhân ngoài “file bị hỏng”.
13. AOF bị cắt ở cuối khi mất điện. `aof-load-truncated` có vai trò gì và rủi ro mất dữ liệu là gì?
14. Tại sao `redis-check-aof --fix` phải được thực hiện cẩn thận trên bản copy offline?
15. Redis server đang `LOADING`, Java nên xử lý request nghiệp vụ ra sao?
16. Trường `loading` khác `rdb_bgsave_in_progress` ở điểm nào?
17. Nếu Redis có AOF hợp lệ nhưng ứng dụng kết nối nhầm node/DB, hiện tượng quan sát có thể là gì?
18. Một replica vừa restart và đang full sync. Dataset đọc từ local file có bảo đảm là trạng thái cuối của primary không?
19. Vì sao primary trả `OK` cho `SET` không bảo đảm replica được promote đã có ghi đó?
20. Redis Streams consumer group được phục hồi nhưng worker crash sau commit DB và trước `XACK`. Worker cần cơ chế gì?
21. Vì sao Pub/Sub subscriber không được khôi phục chỉ bằng RDB/AOF?
22. Java readiness nên kiểm tra những điều gì ngoài `PING`?
23. Thiết kế một phép thử RDB-only an toàn để cho thấy các ghi sau snapshot có thể bị mất.
24. Thiết kế phép thử AOF multi-part trong Docker: đo trước/sau rewrite và xác nhận log nạp mà không sửa file trực tiếp.
25. Nếu một container mới mount nhầm volume rỗng, bạn sẽ chẩn đoán theo thứ tự nào?
26. Một Redis Cluster có Search/Vector index lớn: startup thành công nhưng query còn lỗi. Những kiểm tra nào cần thực hiện?
27. Tại sao copy đúng một file incremental AOF không đủ làm backup?
28. Khi nâng Redis từ bản cũ sang bản mới, vì sao phải thử khả năng restore và rollback trước triển khai?
29. Hãy xây runbook “Redis restart chậm”: metric, log, IOPS, memory, kích thước AOF, số incremental, replication.
30. Hãy thiết kế yêu cầu RPO/RTO cho hệ thống đơn hàng, nêu rõ phần nào Redis persistence có thể đáp ứng và phần nào cần database/outbox.

**Ghi nhớ:** Thứ tự nạp dữ liệu Redis bắt đầu từ **cấu hình persistence và trạng thái tệp thực tế**, không bắt đầu từ giả định rằng Redis luôn đọc mọi file có trên đĩa. Khi AOF được bật và hợp lệ, Redis **ưu tiên AOF** thay cho RDB độc lập; với **multi-part AOF của Redis 7+**, Redis dùng **manifest** để xác định **base trước, incremental theo đúng thứ tự**. Base có thể ở định dạng RDB, nhưng vẫn thuộc chuỗi AOF. TTL được đánh giá theo deadline thực tế; những ghi chưa fsync hoặc chưa replicate có thể không được phục hồi như ứng dụng kỳ vọng. Khi xảy ra sự cố, hãy giữ nguyên tệp, đọc log, kiểm tra cấu hình/volume, đối soát nguồn dữ liệu và chỉ phục hồi theo quy trình có backup. Trong Java, phân biệt `LOADING`, role/replication, dataset readiness và kết quả ghi không chắc chắn; **không coi `PING` hoặc một reply `OK` là bằng chứng dữ liệu đã bền vững trên mọi node**.
