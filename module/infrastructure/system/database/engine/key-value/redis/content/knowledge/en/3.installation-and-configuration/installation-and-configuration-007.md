# Đọc và thay đổi cấu hình Redis bằng CONFIG GET và CONFIG SET

Redis là hệ thống dữ liệu khóa–giá trị chủ yếu hoạt động trong RAM, cung cấp String, Hash, Set, Sorted Set, Streams, TTL và các cơ chế lưu bền. Khi triển khai cache, session, giao dịch, replication, clustering hoặc sử dụng Redis từ ứng dụng Java, những thiết lập như `maxmemory`, `maxmemory-policy`, `save` và `appendfsync` ảnh hưởng trực tiếp đến hiệu năng và hành vi sau sự cố.

Trong phần **Cài đặt và cấu hình** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, hai lệnh cần nắm là:

- **`CONFIG GET`:** đọc giá trị cấu hình mà tiến trình Redis hiện đang sử dụng.
- **`CONFIG SET`:** yêu cầu Redis thay đổi một tham số hỗ trợ chỉnh sửa trong lúc chạy.

Điểm quan trọng nhất: **thay đổi cấu hình đang chạy không tự đồng nghĩa đã lưu thay đổi để dùng lại sau khi Redis khởi động**. Để vận hành an toàn, cần biết các lớp cấu hình, cách xác minh giá trị mới, cách rollback và khi nào dùng `CONFIG REWRITE`.

## 1. Redis nạp và sử dụng cấu hình như thế nào?

Khi khởi động, Redis xác định giá trị các tham số từ mặc định tích hợp, tệp cấu hình (nếu dùng), các tham số dòng lệnh hoặc cơ chế cấu hình của môi trường triển khai. Trong quá trình chạy, một số tham số có thể thay đổi bằng `CONFIG SET`.

```mermaid
flowchart TD
    Default["Giá trị mặc định của Redis"] --> Launch["Khởi động tiến trình Redis"]
    File["redis.conf / tùy chọn khi khởi động"] --> Launch
    Launch --> Runtime["Cấu hình hiệu lực trong Redis đang chạy"]
    Read["CONFIG GET"] -->|Đọc| Runtime
    Set["CONFIG SET"] -->|Đổi tham số cho phép chỉnh runtime| Runtime
    Runtime -->|Nếu có thể ghi lại cấu hình| Rewrite["CONFIG REWRITE"]
    Rewrite --> File
    Runtime --> Operate["Ảnh hưởng đến lệnh, bộ nhớ, logging, persistence..."]
    Restart["Restart / tạo lại instance"] --> Launch
```

Sơ đồ thể hiện đường đi khái quát. Trong container, Kubernetes hoặc dịch vụ Redis được quản lý, cấu hình có thể được tạo từ template, ConfigMap, chart hoặc một control plane. Ở những môi trường đó, **nguồn cấu hình thực sự cần quản lý** có thể nằm ngoài tệp `redis.conf` bên trong tiến trình.

Ba trạng thái cần phân biệt:

| Trạng thái | Ý nghĩa | Cách xác minh |
| --- | --- | --- |
| **Giá trị trong nguồn cấu hình** | Giá trị mà một lần khởi động hoặc triển khai mới dự kiến sử dụng | Kiểm tra file, deployment manifest hoặc trang cấu hình của dịch vụ |
| **Giá trị runtime** | Giá trị Redis đang sử dụng ngay tại thời điểm truy vấn | `CONFIG GET` |
| **Trạng thái vận hành thực tế** | Redis đang dùng bao nhiêu RAM, có eviction, có AOF và snapshot thành công hay không | `INFO`, `SLOWLOG` và metrics từ OS/monitoring |

Ví dụ, nguồn cấu hình đặt `maxmemory 1gb`. Người vận hành đổi runtime thành `2gb` bằng `CONFIG SET`. `CONFIG GET maxmemory` sẽ phản ánh giá trị mới; nhưng nếu Redis khởi động lại bằng file cũ và không lưu thay đổi, tiến trình có thể quay về `1gb`.

## 2. Cú pháp và cách đọc `CONFIG GET`

Cú pháp cơ bản:

```text
CONFIG GET parameter
```

`parameter` là tên cấu hình Redis, ví dụ `maxmemory`, `maxmemory-policy`, `appendonly` hoặc `timeout`. Có thể truyền mẫu tên chứa dấu `*` để tìm các tham số khớp mẫu. Một số phiên bản Redis mới hỗ trợ nhiều tên/mẫu trong một lệnh; để tương thích rộng và dễ đọc, ví dụ dưới đây chủ yếu dùng một tên mỗi lần.

Giả sử Redis chạy ở máy thực hành trên `127.0.0.1:6379`:

```bash
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET maxmemory
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET maxmemory-policy
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET timeout
```

Redis trả về cặp **tên tham số – giá trị hiện hành**. Định dạng trình bày phụ thuộc `redis-cli` và phiên bản giao thức RESP (ví dụ hiển thị mảng hoặc map). Với tùy chọn `--raw`, kết quả có thể hiển thị thành các dòng gọn hơn:

```bash
redis-cli --raw CONFIG GET maxmemory
```

Đầu ra minh họa nếu giới hạn bộ nhớ được đặt là 512 MiB:

```text
maxmemory
536870912
```

**Đơn vị cần chú ý:** `maxmemory` thường được Redis báo về dưới dạng **byte**. Một giá trị dạng cấu hình như `512mb` tương ứng `512 × 1024 × 1024 = 536870912` byte, không phải chuỗi “512mb” trong kết quả trả về.

### 2.1. Tìm các tham số có cùng tiền tố

```bash
redis-cli CONFIG GET "maxmemory*"
redis-cli CONFIG GET "slowlog-*"
redis-cli CONFIG GET "aof-*"
```

Mẫu `maxmemory*` có thể trả về `maxmemory`, `maxmemory-policy`, `maxmemory-samples` và những tham số khác tùy phiên bản. Dấu ngoặc kép quanh mẫu giúp shell không xử lý ký tự `*` trước khi lệnh được gửi đến Redis.

Về mặt cú pháp, có thể truy vấn `CONFIG GET "*"` để xem các tham số mà server cho phép hiển thị. Nhưng **không nên đưa toàn bộ đầu ra vào log công khai hoặc hệ thống hỗ trợ bên ngoài**, vì một số cấu hình có thể là thông tin nhạy cảm, và việc Redis che giá trị nào còn phụ thuộc phiên bản cũng như cơ chế bảo mật.

### 2.2. Tham số nào có ý nghĩa gì?

| Tham số | Nội dung | Điều cần chú ý |
| --- | --- | --- |
| `maxmemory` | Ngưỡng Redis dùng cho chính sách kiểm soát bộ nhớ | Không tương đương giới hạn RAM cứng của toàn tiến trình/container |
| `maxmemory-policy` | Chính sách khi Redis đạt ngưỡng bộ nhớ | Cache và dữ liệu nghiệp vụ cần những chính sách khác nhau |
| `timeout` | Thời gian chờ trước khi đóng một số kết nối client nhàn rỗi | Đơn vị giây; `0` thường biểu thị không đóng theo timeout này |
| `tcp-keepalive` | Khoảng thời gian liên quan TCP keepalive | Có tác động tới việc nhận diện kết nối chết, không thay thế application timeout |
| `save` | Điều kiện tạo snapshot RDB | Có thể chứa nhiều cặp thời gian/số thay đổi |
| `appendonly` | Có bật AOF hay không | Bật/tắt có tác động đến cơ chế persistence |
| `appendfsync` | Chính sách yêu cầu đồng bộ AOF | `always`, `everysec` hoặc `no` có đánh đổi về I/O và rủi ro |
| `slowlog-log-slower-than` | Ngưỡng ghi nhận lệnh vào slow log | Đơn vị **microsecond**; `10000` tương ứng 10 ms |
| `slowlog-max-len` | Số mục lịch sử slow log được giữ tối đa | Giữ nhiều mục hơn cần thêm bộ nhớ |
| `loglevel` | Mức độ thông báo của Redis | Đổi mức log có thể làm tăng lượng log ghi ra |

Một số tham số chỉ có thể thiết lập khi khởi động hoặc bị giới hạn theo phiên bản, cấu hình máy chủ hay nhà cung cấp. **`CONFIG GET` đọc được một tham số không có nghĩa `CONFIG SET` được phép sửa tham số đó.**

## 3. Cú pháp và cách dùng `CONFIG SET`

Cú pháp cơ bản:

```text
CONFIG SET parameter value
```

Nếu tham số có thể chỉnh động và giá trị hợp lệ, Redis thường trả `OK`. Lệnh áp dụng trên **instance/tiến trình Redis đang nhận lệnh**. Kết quả không có nghĩa là file cấu hình đã được cập nhật và cũng không có nghĩa mọi rủi ro vận hành đã được xử lý.

Ví dụ ít ảnh hưởng tới dữ liệu, phù hợp trên một Redis lab riêng:

```bash
# 1. Xem giá trị ban đầu
redis-cli CONFIG GET slowlog-log-slower-than

# 2. Đặt ngưỡng ghi slow log thành 20.000 microsecond = 20 ms
redis-cli CONFIG SET slowlog-log-slower-than 20000

# 3. Đọc lại để xác minh
redis-cli CONFIG GET slowlog-log-slower-than

# 4. Xem slow log hiện có
redis-cli SLOWLOG GET 10
```

Ví dụ này cho thấy một quy trình đầy đủ: **đọc → thay đổi → đọc lại → quan sát kết quả**. Trước khi đổi, cần ghi nhận giá trị ban đầu. Chẳng hạn nếu trước đó là `10000`, hoàn tác bằng:

```bash
redis-cli CONFIG SET slowlog-log-slower-than 10000
redis-cli CONFIG GET slowlog-log-slower-than
```

Giá trị `10000` trong bước hoàn tác chỉ là ví dụ; môi trường thực tế phải dùng **giá trị đã ghi nhận trước khi đổi**, không giả định đó là mặc định.

### 3.1. Dấu ngoặc kép và tham số có nhiều giá trị

Một số tham số biểu diễn nhiều thành phần trong một giá trị chuỗi, ví dụ `save` định nghĩa các cặp `giây số_lần_thay_đổi`. Khi nhập từ command line, cần giữ những thành phần đó trong cùng một đối số:

```bash
# Chỉ minh họa cú pháp; không áp dụng vào instance production khi chưa đánh giá.
redis-cli CONFIG GET save
redis-cli CONFIG SET save "300 10 60 10000"
redis-cli CONFIG GET save
```

Ví dụ này đặt điều kiện RDB snapshot khi có ít nhất 10 thay đổi trong 300 giây **hoặc** 10.000 thay đổi trong 60 giây. Việc chỉnh `save` thay đổi chính sách tạo snapshot, nên cần cân nhắc mức dữ liệu có thể mất, thời gian chụp và overhead copy-on-write.

### 3.2. Những thông báo lỗi có thể gặp

| Tình huống | Biểu hiện thường gặp | Cách xử lý |
| --- | --- | --- |
| Tên tham số không tồn tại | Redis báo tham số không hợp lệ/không được nhận diện | Kiểm tra tên, phiên bản và tài liệu cấu hình |
| Giá trị sai định dạng | Lệnh trả lỗi, giá trị không được áp dụng | Kiểm tra đơn vị, phạm vi và tập giá trị được phép |
| Tham số không hỗ trợ thay đổi runtime | Server từ chối `CONFIG SET` | Sửa nguồn cấu hình và dùng quy trình restart/rollout |
| Client thiếu quyền | Lỗi ACL hoặc bị chặn nhóm lệnh quản trị | Dùng tài khoản quản trị có quyền thích hợp |
| Dịch vụ managed Redis hạn chế `CONFIG` | Lệnh có thể bị chặn hoặc có hành vi phụ thuộc nhà cung cấp | Dùng parameter group, console/API hoặc cơ chế cấu hình của nền tảng |
| Thay đổi gây áp lực tài nguyên | Lệnh thành công nhưng sau đó xuất hiện lỗi ghi, eviction, I/O hoặc latency | Theo dõi metric và rollback nếu vượt ngưỡng an toàn |

Không nên thử lại `CONFIG SET` liên tục khi server báo lỗi. Hãy phân loại nguyên nhân: sai giá trị, thiếu quyền, bất tương thích phiên bản hay tham số cần thay khi restart.

## 4. Thực hành `maxmemory` và `maxmemory-policy`

Đây là hai tham số thường được thay đổi khi Redis dùng để cache.

### 4.1. Đọc cấu hình trước khi sửa

```bash
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli INFO memory
redis-cli INFO stats
```

`maxmemory` xác định mức sử dụng bộ nhớ mà Redis căn cứ vào để kích hoạt chính sách eviction hoặc từ chối một số thao tác ghi; đây **không phải** giới hạn cứng cho tổng RSS. Bộ đệm của client, replication, overhead allocator và các tác vụ nền có thể khiến RAM thực tế vượt ngưỡng đó.

### 4.2. Thay đổi trong Redis lab chuyên dùng cho cache

```bash
# Áp dụng trên instance test riêng, không chứa dữ liệu nguồn không thể tái tạo
redis-cli CONFIG SET maxmemory 512mb
redis-cli CONFIG SET maxmemory-policy allkeys-lru

# Xác minh kết quả
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli INFO memory
redis-cli INFO stats
```

`allkeys-lru` cho phép Redis lựa chọn loại bỏ key khi cần, dựa trên ước lượng mức độ sử dụng gần đây. Nó phù hợp với **cache có thể tạo lại từ cơ sở dữ liệu gốc**. Nếu trong Redis còn có session hoặc dữ liệu nghiệp vụ không được phép mất, đổi chính sách trên cùng instance có thể dẫn đến mất key ngoài mong muốn.

**Không hạ `maxmemory` xuống dưới mức dữ liệu đang dùng trên production để thử nghiệm.** Redis có thể bắt đầu eviction, hoặc từ chối ghi nếu chính sách là `noeviction`. Cần tính trước dung lượng thực tế và dự phòng RAM khi tiến trình chụp RDB, rewrite AOF hoặc có nhiều client.

### 4.3. Kiểm chứng bằng dữ liệu và metrics

```bash
# Tạo các key thử nghiệm nhỏ; không ép Redis đầy bộ nhớ
redis-cli SET lab:config:product:1 "Ban lam viec" EX 60
redis-cli SET lab:config:product:2 "Ghe cong thai hoc" EX 60
redis-cli GET lab:config:product:1
redis-cli TTL lab:config:product:1

# Giám sát trạng thái, không chỉ tin vào phản hồi OK
redis-cli INFO memory
redis-cli INFO stats
```

Các trường `evicted_keys`, `keyspace_hits`, `keyspace_misses` từ `INFO stats` giúp quan sát hiệu ứng cache; tuy nhiên, tỉ lệ hit/miss phải được hiểu trong ngữ cảnh workload và các phép đo ở ứng dụng. `CONFIG GET` xác nhận **đã đặt gì**, còn `INFO` cho biết **Redis đang hoạt động ra sao**.

## 5. Đọc cấu hình lưu bền RDB và AOF

Redis phục vụ keyspace chủ yếu từ RAM. RDB và AOF cung cấp dữ liệu phục hồi sau khi tiến trình/máy chủ gặp sự cố, nhưng có đánh đổi riêng.

```bash
redis-cli CONFIG GET save
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appendfsync
redis-cli INFO persistence
```

| Cấu hình | Ý nghĩa | Rủi ro khi đổi sai |
| --- | --- | --- |
| `save` | Điều kiện chụp snapshot RDB | Snapshot thưa hoặc tắt snapshot làm thay đổi cửa sổ mất dữ liệu |
| `appendonly` | Bật/tắt AOF | Thay đổi phương án khôi phục sau sự cố, tác động I/O |
| `appendfsync always` | Đồng bộ AOF rất thường xuyên | Thêm I/O và có thể tăng độ trễ ghi |
| `appendfsync everysec` | Đồng bộ thường khoảng mỗi giây | Các ghi sát thời điểm crash vẫn có thể mất |
| `appendfsync no` | Để OS quyết định thời điểm đồng bộ | Thời gian dữ liệu chưa được đồng bộ khó dự đoán hơn |

**Không dùng `CONFIG SET appendonly no` hoặc xóa điều kiện `save` như một thao tác tối ưu hiệu năng tùy tiện.** Những thay đổi này phải dựa trên yêu cầu RPO, backup/restore và khả năng tái tạo dữ liệu.

Ví dụ cú pháp thay đổi chính sách `appendfsync` trong môi trường kiểm thử đã bật AOF:

```bash
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appendfsync
redis-cli CONFIG SET appendfsync everysec
redis-cli CONFIG GET appendfsync
redis-cli INFO persistence
```

Nếu AOF đang tắt, `appendfsync` không tạo ra độ bền dữ liệu tương ứng cho đến khi AOF được kích hoạt và hoạt động phù hợp. Giá trị runtime mới không phải bằng chứng backup đã thành công; cần quan sát `aof_enabled`, các trạng thái ghi/rewrite và khôi phục thực tế.

## 6. Phân biệt `CONFIG SET`, `CONFIG REWRITE` và sửa `redis.conf`

Đây là điểm dễ nhầm khi cấu hình Redis.

| Hành động | Tác động chính | Có đảm bảo sau restart không? |
| --- | --- | --- |
| `CONFIG GET key` | Đọc cấu hình đang chạy | Không thay đổi gì |
| `CONFIG SET key value` | Đổi một tham số hỗ trợ chỉnh runtime | **Chưa chắc**; phụ thuộc cấu hình khởi động lần sau |
| `CONFIG REWRITE` | Yêu cầu Redis ghi các giá trị runtime phù hợp vào file cấu hình khi có thể | Có thể giữ lại sau restart **nếu** Redis tiếp tục dùng file đã được rewrite |
| Sửa `redis.conf` trên đĩa | Thay đổi nguồn cấu hình cho lần khởi động | Thường có hiệu lực ở lần khởi động/rollout tiếp theo; không tự tác động runtime |
| Sửa cấu hình ở container/orchestrator/managed service | Thay đổi nguồn khai báo của nền tảng | Phụ thuộc rollout và cơ chế áp dụng của nền tảng |

Ví dụ quy trình khi dùng **Redis self-managed** được khởi động từ file cấu hình có thể ghi:

```bash
# 1. Ghi nhận giá trị ban đầu
redis-cli CONFIG GET slowlog-log-slower-than

# 2. Thử thay đổi và đọc lại
redis-cli CONFIG SET slowlog-log-slower-than 20000
redis-cli CONFIG GET slowlog-log-slower-than

# 3. Chỉ thực hiện nếu đã quyết định giữ thay đổi qua restart,
#    biết file nguồn đang được sử dụng và có quyền ghi file.
redis-cli CONFIG REWRITE
```

`CONFIG REWRITE` cố gắng ghi lại cấu hình runtime trong file cấu hình mà Redis đã dùng khi khởi động. Nó có thể cập nhật các directive hiện có và bổ sung tham số cần thiết; không nên coi tệp sau rewrite là byte-for-byte giống trước ngoại trừ một dòng.

Các tình huống cần kiểm tra:

1. Nếu Redis khởi động **không có file cấu hình**, `CONFIG REWRITE` có thể thất bại vì không có tệp đích.
2. Nếu file hoặc thư mục **không có quyền ghi**, Redis không thể rewrite thành công.
3. Nếu Redis sử dụng `include`, template hoặc nhiều nguồn cấu hình, cần hiểu file nào sẽ được rewrite và thứ tự áp dụng các giá trị khi khởi động.
4. Nếu Redis chạy trong **Docker/Kubernetes** với nguồn cấu hình được mount read-only hoặc tái tạo khi deploy, việc rewrite trong container có thể bị từ chối hoặc không giữ được qua lần tạo container tiếp theo.
5. Với **managed Redis**, nhà cung cấp thường có API/parameter group và có thể chặn `CONFIG SET`, `CONFIG REWRITE` hoặc tự đồng bộ cấu hình theo cách riêng.

Đặc biệt, `CONFIG REWRITE` **không phải lệnh sao lưu keyspace**. Nó ghi cấu hình, không tạo backup dữ liệu RDB/AOF và không thay thế diễn tập khôi phục.

### Ví dụ thay đổi được giữ khi restart

Giả sử file nguồn có:

```conf
slowlog-log-slower-than 10000
```

Nếu chỉ gọi `CONFIG SET slowlog-log-slower-than 20000`, Redis đang chạy có ngưỡng 20 ms; nhưng restart từ file vẫn ghi 10 ms có thể đưa cấu hình trở lại 10 ms. Để giữ thay đổi, có thể cập nhật file nguồn bằng quy trình triển khai của tổ chức hoặc dùng `CONFIG REWRITE` khi tự vận hành và kiểm soát được file.

Nếu đã rewrite và muốn rollback bền vững, cần **khôi phục giá trị runtime cũ và đồng bộ lại nguồn cấu hình**, không chỉ đổi tạm bằng một lệnh `CONFIG SET`.

## 7. Cấu hình trong Docker, Kubernetes và dịch vụ managed

Trên môi trường hiện đại, thay đổi runtime bằng `CONFIG SET` có thể làm hệ thống rơi vào trạng thái **configuration drift**: Redis đang chạy có một giá trị, trong khi cấu hình khai báo ở Git/chart/template lại có giá trị khác.

Ví dụ đơn giản:

```mermaid
flowchart LR
    Git["Nguồn khai báo: config / manifests"] --> Deploy["Deploy / restart Redis"]
    Deploy --> Redis["Redis đang chạy"]
    Admin["CONFIG SET maxmemory ..."] --> Redis
    Redis --> Runtime["CONFIG GET = giá trị runtime"]
    Git -->|"Lần rollout kế tiếp"| Deploy
```

Sau một rollout, giá trị được khai báo có thể áp dụng lại và ghi đè thay đổi tạm thời. Vì vậy:

- Trong **lab hoặc ứng phó sự cố**, `CONFIG SET` phù hợp để thử thay đổi có kiểm soát, xác minh ngay rồi hoàn tác hoặc cập nhật nguồn cấu hình.
- Trong **hệ thống quản lý bằng GitOps/IaC**, hãy đưa thay đổi đã xác nhận vào file cấu hình/manifest đúng nguồn và triển khai qua pipeline.
- Trong **dịch vụ Redis managed**, dùng giao diện cấu hình do nhà cung cấp hỗ trợ; tính năng và quyền thay đổi có thể khác Redis tự quản lý.

Không nên phụ thuộc việc một lệnh `CONFIG SET` đã trả `OK` để khẳng định một pod mới, replica mới hay toàn bộ cluster sẽ có cùng giá trị.

## 8. Cấu hình Redis Cluster và replication cần kiểm tra theo từng node

`CONFIG SET` được gửi đến **node mà client đang kết nối**; không nên mặc định lệnh thay đổi đồng thời cấu hình của tất cả node trong Redis Cluster hoặc các replica.

Trong một topology có nhiều node, những tham số như giới hạn bộ nhớ, slowlog, chính sách persistence hoặc một số timeout có thể khác nhau giữa các máy. Redis Cluster còn có những tham số liên quan slot, failover và cluster networking mà không nhất thiết đều hỗ trợ thay đổi runtime.

Quy trình hợp lý:

1. Xác định **những node** nằm trong phạm vi thay đổi (primary, replica, môi trường/cụm).
2. Đọc giá trị hiện hành **trên từng node** bằng kết nối trực tiếp có quyền phù hợp.
3. Áp dụng cấu hình trên các node liên quan theo kế hoạch triển khai, theo dõi metric và tình trạng replication/failover.
4. Đồng bộ thay đổi vào nguồn khai báo của **từng node hoặc nhóm node**; xác minh lại sau rollout.

Ví dụ cách truy vấn một node theo hostname/port đã biết:

```bash
redis-cli -h redis-node-a.example.internal -p 6379 CONFIG GET maxmemory
redis-cli -h redis-node-b.example.internal -p 6379 CONFIG GET maxmemory
```

Địa chỉ trong ví dụ chỉ là minh họa. Nếu dùng Sentinel, Redis Cluster hoặc nền tảng managed, phải theo đúng cách xác định node và quyền kết nối trong hạ tầng thực tế. Không đổi `maxmemory` ồ ạt trên cả cluster khi chưa đánh giá dung lượng, skew dữ liệu và khả năng failover.

## 9. Quyền truy cập, ACL và an toàn khi cấu hình

`CONFIG GET` có thể lộ thông tin triển khai; `CONFIG SET`, `CONFIG REWRITE` có thể ảnh hưởng bộ nhớ, persistence, logging và bảo mật. Đây là các lệnh **quản trị máy chủ**, nên chỉ cho phép tài khoản/vai trò vận hành phù hợp.

Nguyên tắc vận hành:

- Không cấp quyền thay đổi cấu hình cho tài khoản Redis mà API nghiệp vụ thông thường sử dụng.
- Dùng Redis ACL để giới hạn những lệnh được phép gọi, theo phiên bản và chính sách của hệ thống. Kiểm soát cả quyền đọc những tham số có thể nhạy cảm.
- Tránh đưa credential hoặc toàn bộ đầu ra cấu hình vào shell history, ticket và log chia sẻ công khai.
- Không đổi tham số mạng, xác thực, TLS hoặc chế độ bảo vệ trong production mà không có kế hoạch kiểm tra đường kết nối và phương án khôi phục.
- Nếu Redis được truy cập qua mạng, sử dụng cơ chế phân quyền, phân đoạn mạng và mã hóa đường truyền phù hợp; không mở Redis cho Internet công khai.

Ứng dụng Java dùng Lettuce/Jedis hoặc Spring Data Redis có thể gọi các lệnh quản trị nếu tài khoản được cấp quyền. Nhưng **không đặt `CONFIG SET` trong đường xử lý mỗi request**, không tự động đổi cấu hình để xử lý một cache miss và không dùng tài khoản ứng dụng có toàn quyền quản trị.

### Phân biệt cấu hình với chỉ số quan sát

```bash
# Giá trị đã cấu hình
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy

# Trạng thái thực tế
redis-cli INFO memory
redis-cli INFO stats
redis-cli INFO persistence

# Thời gian xử lý lệnh theo slow log của Redis
redis-cli SLOWLOG GET 10
```

`CONFIG GET` không thay `INFO`. Ví dụ `maxmemory-policy allkeys-lru` cho biết chính sách, nhưng chỉ `INFO stats` và metric ứng dụng mới giúp xác định liệu đang có nhiều eviction hay cache hit thấp.

## 10. Quy trình thay đổi cấu hình an toàn, có thể hoàn tác

Ví dụ một đội muốn tăng ngưỡng slow log từ **10 ms** lên **20 ms** trong lúc điều tra hiệu năng:

| Bước | Thao tác | Kết quả cần xác nhận |
| --- | --- | --- |
| 1. Đặt mục tiêu | Chỉ thay `slowlog-log-slower-than`, không đổi cache/persistence | Phạm vi rõ ràng |
| 2. Ghi giá trị ban đầu | `CONFIG GET slowlog-log-slower-than` | Ví dụ 10000 microsecond |
| 3. Chụp số liệu | `SLOWLOG GET`, metrics latency ở ứng dụng | Có mốc so sánh |
| 4. Thay đổi | `CONFIG SET slowlog-log-slower-than 20000` | Nhận `OK` |
| 5. Đọc lại | `CONFIG GET slowlog-log-slower-than` | Nhận giá trị 20000 |
| 6. Theo dõi | Slowlog, p95/p99 và các thay đổi quan sát được | Hiểu hiệu ứng; biết khi nào cần rollback |
| 7. Quyết định giữ lâu dài | Sửa nguồn khai báo hoặc `CONFIG REWRITE` nếu phù hợp | Cấu hình nhất quán sau restart |
| 8. Hoàn tác nếu cần | `CONFIG SET` về giá trị đã lưu và đồng bộ nguồn cấu hình | Xác minh lại runtime và nguồn |

Khi thay đổi các tham số nhạy cảm hơn như `maxmemory-policy`, `appendonly` hoặc `appendfsync`, kế hoạch cần bổ sung khả năng phục hồi, báo động, đường dữ liệu bị ảnh hưởng, kiểm tra client error và mức tải thực tế.

### Một đoạn lệnh thực hành có kiểm chứng

```bash
# Chạy trên Redis lab, quyền quản trị được cấp sẵn.
# Ghi lại đầu ra của lệnh đầu tiên để có giá trị rollback.
redis-cli CONFIG GET slowlog-log-slower-than

# Đặt ngưỡng slow log 20 ms.
redis-cli CONFIG SET slowlog-log-slower-than 20000

# Bảo đảm Redis đang áp dụng giá trị vừa đặt.
redis-cli CONFIG GET slowlog-log-slower-than

# Theo dõi lệnh chậm trong thời gian kiểm tra.
redis-cli SLOWLOG GET 5
redis-cli INFO commandstats

# Nếu giá trị ban đầu là 10000, hoàn tác:
redis-cli CONFIG SET slowlog-log-slower-than 10000
redis-cli CONFIG GET slowlog-log-slower-than
```

Sau bài thực hành, cân nhắc: nếu không gọi `CONFIG REWRITE` và không cập nhật file nguồn, ngưỡng nào sẽ được sử dụng sau restart? Hãy trả lời dựa trên **nguồn cấu hình khởi động**, không suy từ việc `CONFIG SET` đã trả `OK`.

## 11. Một số lỗi hiểu sai thường gặp

| Nhận định sai | Điều đúng cần nhớ |
| --- | --- |
| “`CONFIG GET` đọc nội dung redis.conf nguyên văn.” | Lệnh đọc **giá trị cấu hình hiệu lực** mà tiến trình Redis đang biết, không đơn thuần in một file |
| “`CONFIG SET` luôn ghi thẳng vào redis.conf.” | Lệnh tác động đến runtime; việc giữ sau restart cần xử lý riêng |
| “`CONFIG REWRITE` sao lưu dữ liệu Redis.” | Nó ghi cấu hình, không tạo bản backup dữ liệu |
| “Nếu `CONFIG GET` hiển thị tham số thì `CONFIG SET` chắc chắn sửa được.” | Không phải tham số nào cũng thay đổi được khi đang chạy |
| “`maxmemory` hạn chế chính xác RSS của tiến trình.” | RAM thực tế còn chịu overhead, buffer, allocator và copy-on-write |
| “Dùng `allkeys-lru` chỉ xóa key có TTL.” | `allkeys-*` có thể chọn **bất kỳ key** phù hợp chính sách, kể cả key không có TTL |
| “Đổi `appendfsync` là đủ đảm bảo tuyệt đối không mất dữ liệu.” | Độ bền còn phụ thuộc AOF bật/tắt, thiết bị lưu trữ, crash và backup |
| “Đổi cấu hình trên một node Cluster sẽ đồng bộ đến mọi node.” | Phải xác minh cấu hình trên từng node liên quan |
| “Kết quả `CONFIG GET` cho biết Redis đang gặp vấn đề hiệu năng gì.” | Cần đối chiếu `INFO`, slowlog, client latency và metric hệ điều hành |

## 12. Bài tập tự kiểm tra

**Bài tập 1 — Đọc trạng thái.** Một Redis lab trả kết quả `CONFIG GET maxmemory` là `1073741824`. Hãy đổi sang MiB, giải thích giá trị này có phải giới hạn RAM tuyệt đối của tiến trình hay không và nêu ít nhất hai nguồn overhead RAM.

**Bài tập 2 — Thay đổi có hoàn tác.** Viết chuỗi lệnh dùng `CONFIG GET` và `CONFIG SET` để đổi ngưỡng slow log sang 15 ms, xác minh lại và hoàn tác về giá trị đã ghi nhận trước đó. Giải thích vì sao phải lưu giá trị cũ trước khi thực hiện.

**Bài tập 3 — Cấu hình bị mất sau restart.** Một admin chạy `CONFIG SET maxmemory 2gb`, thấy `OK`, nhưng sau khi Kubernetes tạo lại pod thì `CONFIG GET maxmemory` lại trả về 1 GiB. Hãy nêu ít nhất hai nguyên nhân có thể và nơi cần sửa để cấu hình bền vững.

**Bài tập 4 — Quyết định lưu bền.** Một đội muốn đổi `appendfsync always` sang `everysec` để giảm độ trễ ghi. Hãy nêu những câu hỏi cần làm rõ về RPO, I/O, AOF, backup, khả năng mất ghi khi crash và kế hoạch rollback.

**Bài tập 5 — Cluster.** Một cụm Redis có ba primary và ba replica. Người vận hành chỉ gọi `CONFIG SET slowlog-log-slower-than 10000` trên một primary. Những node nào chắc chắn đã áp dụng thay đổi? Bạn cần kiểm tra và quản lý cấu hình tập trung ra sao?

**Điểm cần ghi nhớ:** dùng `CONFIG GET` để **đọc trạng thái cấu hình runtime**, dùng `CONFIG SET` để **đổi tham số hỗ trợ chỉnh động**, dùng `CONFIG REWRITE` hoặc cập nhật nguồn cấu hình triển khai khi muốn giữ giá trị sau restart. Mỗi thay đổi nên có giá trị ban đầu, mục tiêu, bước xác minh, metric theo dõi và cách hoàn tác; với Redis, một cấu hình đúng còn phải phù hợp vai trò cache, dữ liệu lưu bền, giới hạn RAM và topology nhiều node.
