# Đọc từ replica và giới hạn nhất quán trong Redis

## 1. Mục tiêu bài học và vấn đề thực tế

Trong Redis, **replication (nhân bản)** cho phép một hoặc nhiều **replica** duy trì bản sao dữ liệu từ **primary**. Nhờ đó, ứng dụng có thể mở rộng lượng request đọc, giảm tải cho primary và hỗ trợ các quy trình dự phòng/failover. Nhưng khi một service Java ghi vào primary rồi đọc ngay từ replica, đôi khi kết quả lại là **giá trị cũ hoặc chưa có key**.

Đây không phải lỗi ngẫu nhiên của lệnh `GET`. Redis replication mặc định **bất đồng bộ**: primary có thể trả lời lệnh ghi thành công trước khi replica nhận và áp dụng thay đổi. Khoảng trễ đó tạo ra các hiện tượng như *stale read*, thiếu *read-your-writes* và thay đổi kết quả khi router chuyển giữa nhiều replica.

Bài thuộc chương **Nhân bản** của module `DATABASE_ENGINE_KEY_VALUE_REDIS` — hệ thống học Redis từ String, Hash, Set, Sorted Set, Streams tới TTL, persistence, clustering, Java client và chẩn đoán hiệu năng.

Sau bài học, bạn có thể:

1. Giải thích topology **primary–replica** và luồng đồng bộ hóa dữ liệu.
2. Phân biệt **giá trị mới trên primary** với **bản sao có thể bị trễ trên replica**.
3. Nêu đúng giới hạn của *eventual consistency*, *read-after-write*, *monotonic reads* và độ bền dữ liệu khi failover.
4. Sử dụng `ROLE`, `INFO replication` và `REPLICAOF` trong môi trường thực hành có kiểm soát.
5. Đọc trên replica trực tiếp hoặc thông qua `READONLY` của Redis Cluster, hiểu điều kiện routing và `READWRITE`.
6. Sử dụng `WAIT` và `WAITAOF` đúng ý nghĩa, không quảng cáo chúng là giao dịch nhất quán mạnh.
7. Đặt chính sách read routing theo mức độ quan trọng của dữ liệu, độ trễ và lưu lượng.
8. Viết ví dụ Java/Jedis và Lettuce, kiểm thử replica lag, failover và truy vấn không được phép stale.
9. Giám sát độ trễ replication, xử lý `READONLY`, `MASTERDOWN`, `NOREPLICAS` cùng kịch bản reconnect.

> **Nguyên tắc quan trọng:** replica cung cấp khả năng mở rộng đọc nhưng có thể trả dữ liệu cũ. Dù dùng `WAIT`, `WAITAOF` hay đọc primary, ứng dụng vẫn phải đánh giá giới hạn failover, persistence và nguồn sự thật theo yêu cầu nghiệp vụ.

## 2. Kiến trúc primary–replica và luồng ghi/đọc

Một Redis primary nhận những lệnh ghi như `SET`, `HSET`, `INCR` và `XADD`. Các replica nhận luồng thay đổi từ primary để duy trì bản sao trong RAM và có thể dùng persistence riêng theo cấu hình.

```text
                        Java services
                      /       |        \
                    write    read       read
                     |        |          |
                     v        v          v
                 +---------+ +---------+ +---------+
                 | Primary | | Replica | | Replica |
                 |  P      | |   R1    | |   R2    |
                 +---------+ +---------+ +---------+
                     |            ^          ^
                     | replication|          |
                     +------------+----------+
                     (truyền thay đổi bất đồng bộ)

    P xử lý SET trước; R1 và R2 có thể nhìn thấy
    SET đó tại những thời điểm khác nhau.
```

### 2.1. Một primary có thể có nhiều replica

Ví dụ:

- `P` nhận các lệnh ghi và là nguồn của luồng replication.
- `R1` phục vụ một phần request đọc dashboard.
- `R2` phục vụ một phần request đọc catalog.
- Nếu failover xảy ra, một replica đủ điều kiện có thể được chọn làm primary mới, tùy Redis Sentinel hoặc Redis Cluster.

**Không nên coi tất cả replica luôn tương đương nhau tại mọi thời điểm.** Chúng có thể khác nhau về độ trễ, network, tiến trình đồng bộ, vùng triển khai và thời điểm nhận thay đổi.

### 2.2. Replica thường chỉ đọc

Trong triển khai Redis thông thường, replica có cấu hình `replica-read-only yes`. Lệnh đọc như `GET`, `HGET`, `ZRANGE` có thể chạy trên replica, nhưng lệnh sửa dữ liệu `SET` sẽ bị từ chối:

```text
(error) READONLY You can't write against a read only replica.
```

Không tắt `replica-read-only` chỉ để ứng dụng ghi “cho tiện”. Những ghi cục bộ trái mô hình replica không trở thành ghi chính thức trên primary và có thể bị xóa/ghi đè khi đồng bộ lại.

### 2.3. Replication không phải sharding

| Thuộc tính | Replication | Sharding/Redis Cluster |
| --- | --- | --- |
| Mục tiêu | Bản sao của cùng tập dữ liệu/slot | Phân bố các phần dữ liệu cho nhiều primary |
| Redis key | Có trên primary và các replica của nó | Một key thuộc một hash slot; slot do primary sở hữu |
| Scale ghi | Replica không trở thành primary ghi độc lập | Nhiều primary chịu các slot khác nhau |
| Scale đọc | Có thể gửi đọc sang replica | Có thể dùng nhiều primary và replica |
| Rủi ro | Stale reads và lag đồng bộ | Routing/MOVED/ASK/CROSSSLOT, cộng thêm replica lag |

Trong Redis Cluster, **mỗi primary sở hữu một nhóm slot và có các replica của chính nhóm đó**. Một replica bất kỳ không chứa mọi key của toàn cluster.

## 3. Redis replication mặc định bất đồng bộ

Một chuỗi sự kiện:

```text
T0: Primary chứa order:42 = PENDING
    Replica chứa order:42 = PENDING

T1: Client A -> Primary: SET order:42 PAID
T2: Primary ghi vào RAM, trả OK cho Client A

T3: Client A -> Replica: GET order:42
    Replica chưa nhận thay đổi -> "PENDING"

T4: Replica nhận và áp dụng update từ primary

T5: Client A -> Replica: GET order:42
    Replica trả "PAID"
```

Trong tình huống bình thường, khi kết nối replication lành mạnh và thay đổi vẫn nằm trong lịch sử được đồng bộ, replica sẽ **hội tụ** về dữ liệu của primary. Nhưng không có thời hạn cứng “mọi replica cập nhật sau đúng N mili giây”.

### 3.1. Primary trả OK xác nhận điều gì?

Đối với một lệnh ghi thông thường, `OK` cho biết primary đã thực thi thành công lệnh ở mức Redis tại thời điểm đó. Nó **không mặc nhiên xác nhận**:

- Mọi replica đều đã áp dụng lệnh.
- Replica cụ thể mà client sắp đọc đã thấy dữ liệu mới.
- Giá trị đã được fsync vào AOF hoặc có trong RDB mới nhất.
- Giá trị chắc chắn không mất sau failover.
- Một service khác đã nhận event và hoàn tất nghiệp vụ.

### 3.2. Replica có thể nhận dữ liệu khác thời điểm

Giả sử primary ghi thứ tự `v1 → v2 → v3`.

```text
Primary:  v3
Replica1: v3
Replica2: v1
Replica3: v2
```

Một load balancer đọc tùy ý từ ba replica có thể trả:

```text
Request 1 -> Replica1 -> v3
Request 2 -> Replica2 -> v1
Request 3 -> Replica3 -> v2
```

Điều này tạo cảm giác dữ liệu “quay ngược” dù từng replica riêng lẻ đang tiến theo luồng đồng bộ của nó. Để đảm bảo **monotonic reads** ở cấp phiên ứng dụng, cần định tuyến và kiểm tra version phù hợp, không chỉ bật replica reads.

### 3.3. Replica lag không chỉ là độ trễ mạng

Các yếu tố ảnh hưởng:

- RTT và băng thông mạng giữa primary–replica.
- Tốc độ primary sinh replication stream.
- CPU và bộ nhớ của replica, lệnh/script nặng.
- I/O và persistence như AOF/RDB.
- Full resynchronization hoặc partial resynchronization.
- Mất kết nối, failover, retry và topology change.
- Tải đọc trên replica và nghẽn connection.

**Replication lag không phải một hằng số được cam kết bởi cấu hình.** Cần đo bằng metrics và bài test theo workload thực tế.

## 4. Các mức nhất quán cần phân biệt

| Khái niệm | Ý nghĩa | Redis replica mặc định |
| --- | --- | --- |
| Eventual convergence | Khi mạng/replication ổn định, replica dần bắt kịp primary | Có thể đạt trong vận hành bình thường |
| Read-your-writes | Chính client vừa ghi sẽ đọc thấy ghi mới của mình | **Không bảo đảm** nếu chuyển sang replica chưa bắt kịp |
| Monotonic reads | Một client không đọc trạng thái cũ hơn sau khi đã đọc trạng thái mới | **Không bảo đảm** khi đổi replica |
| Bounded staleness | Giá trị không cũ hơn một giới hạn thời gian/phiên bản nhất định | **Không mặc định có SLA cứng** |
| Linearizability | Đọc/ghi có thể được xem như xảy ra nguyên tử theo thời gian thực trên toàn hệ | **Không được bảo đảm chỉ bởi replication** |
| Durable acknowledged write | Ghi đã ACK sẽ còn sau mọi lỗi đã cam kết | **Không mặc nhiên được bảo đảm** |
| Strong transactional consistency | Nhiều object có ràng buộc nguyên tử/nhất quán rộng | Không được tạo ra chỉ nhờ một replica |

### 4.1. Eventual consistency không có nghĩa luôn nhìn được giá trị mới

Trong điều kiện bình thường, replica sẽ bắt kịp. Tuy nhiên, lúc mất kết nối dài, failover hoặc replica được phục hồi từ trạng thái cũ, ứng dụng có thể quan sát những bất thường tạm thời hoặc mất cập nhật đã được primary cũ ACK.

Vì vậy, chỉ nói “Redis replica có eventual consistency” là **chưa đủ** cho một hợp đồng nghiệp vụ. Phải nêu giả định về kết nối ổn định, không mất dữ liệu đã ACK, chính sách failover và khả năng đọc stale.

### 4.2. Read-after-write cần xét đúng đường đi

```text
Client -> SET key newValue -> Primary P: OK
Client -> GET key          -> Replica R: oldValue
```

Khi service yêu cầu đọc được **chính ghi của nó ngay lập tức**, một giải pháp thực dụng là **đọc primary** cho chuỗi thao tác cần liên tiếp. Không thể chỉ dựa vào `SET` vừa trả OK rồi cho load balancer chọn replica bất kỳ.

### 4.3. Đọc primary cũng không phải lời hứa mạnh tuyệt đối

Đọc trên primary hiện tại tránh được **độ trễ replication giữa primary và replica** trong trạng thái hoạt động bình thường. Nhưng nếu failover xảy ra ngay sau ghi, primary mới có thể chưa chứa một số thay đổi từ primary cũ.

Vì vậy, “đọc primary” là lựa chọn **freshness tốt hơn cho đường đọc nhạy cảm** trong topology ổn định, không phải bằng chứng Redis đã thành hệ thống có linearizability xuyên mọi failover.

## 5. Ví dụ nghiệp vụ: cache, session, inventory và đơn hàng

Mỗi loại dữ liệu có mức chấp nhận stale khác nhau.

| Trường hợp | Nếu replica chậm 1–2 giây | Chiến lược gợi ý |
| --- | --- | --- |
| Danh sách sản phẩm ít thay đổi | Có thể chấp nhận tùy UX | Đọc replica, TTL/cache, kiểm tra lỗi |
| Số lượt xem ước lượng | Thường chấp nhận | Replica cho dashboard/analytics |
| Trang chủ hiển thị top sản phẩm | Có thể chấp nhận nếu không ra quyết định tài chính | Replica read và cập nhật định kỳ |
| Trạng thái đơn hàng ngay sau thanh toán | Dễ hiển thị “chưa thanh toán” sai | Đọc primary hoặc đảm bảo cập nhật phiên bản |
| Số lượng tồn kho để quyết định đặt hàng | Có thể oversell nếu dùng stale làm nguồn kiểm tra | Quyết định/ghi nguyên tử trên primary |
| Số dư ví/điểm thưởng có giá trị tiền | Thông tin cũ có thể gây quyết định sai | Nguồn giao dịch phù hợp, chính sách đọc nhất quán |
| Session vừa logout/thu hồi quyền | Replica stale có thể tiếp tục cho phép truy cập | Kiểm tra primary hoặc cơ chế revocation mạnh |
| Config feature flag không khẩn cấp | Có thể chấp nhận trễ | Replica nếu đã định nghĩa SLA |

**Không lấy dữ liệu stale để ra quyết định không thể đảo ngược.** Một hệ thống có thể đọc tồn kho từ replica để hiển thị “ước tính còn hàng” nhưng phải kiểm tra và giảm số lượng trên primary bằng thao tác nguyên tử khi xác nhận mua.

## 6. Cấu hình và kiểm tra replica trong Redis standalone

Một replica có thể được cấu hình theo primary bằng `REPLICAOF` (lệnh cũ: `SLAVEOF`).

Ví dụ minh họa topology lab:

```text
Primary P  -> 127.0.0.1:6379
Replica R  -> 127.0.0.1:6380
```

Trên **instance replica trong môi trường lab đã được cô lập**, người vận hành có thể cấu hình:

```redis
REPLICAOF 127.0.0.1 6379
```

**Cảnh báo:** `REPLICAOF` là lệnh quản trị làm thay đổi vai trò và có thể khiến dataset của instance được đồng bộ/thay thế theo primary. **Không chạy trên production** hoặc replica chứa dữ liệu cần giữ chỉ để thử bài học.

### 6.1. Xem vai trò bằng ROLE

Trên từng instance, dùng:

```redis
ROLE
```

Phản hồi primary có vai trò `master`, kèm replication offset và thông tin replica. Phản hồi replica có vai trò `slave` (tên trong giao thức/metrics vẫn có thể dùng thuật ngữ cũ), địa chỉ primary, trạng thái kết nối và offset.

**Không chỉ dựa vào hostname `redis-replica`** để suy role: sau failover, role có thể thay đổi.

### 6.2. Xem INFO replication trên primary

```redis
INFO replication
```

Những trường thường gặp ở primary:

| Trường | Ý nghĩa |
| --- | --- |
| `role:master` | Instance đang là primary |
| `connected_slaves` | Số replica được primary theo dõi như đã kết nối |
| `master_repl_offset` | Offset hiện tại của replication stream |
| `slave0:ip=...,port=...,state=...,offset=...,lag=...` | Thông tin một replica mà primary biết |
| `repl_backlog_active` | Backlog phục vụ khả năng partial resync |
| `repl_backlog_size` | Kích thước backlog cấu hình |
| `repl_backlog_histlen` | Dữ liệu hiện có trong backlog |

**Lưu ý:** trường `lag` trong thông tin replica trên primary thường mô tả khoảng thời gian từ lần tương tác/ACK gần đây, **không phải số giây chậm chính xác của từng key**.

### 6.3. Xem INFO replication trên replica

```redis
INFO replication
```

Những trường thường gặp:

| Trường | Ý nghĩa |
| --- | --- |
| `role:slave` | Node là replica |
| `master_host` / `master_port` | Địa chỉ primary mà replica cấu hình theo |
| `master_link_status` | `up`/`down` của đường replication |
| `master_last_io_seconds_ago` | Thời gian từ I/O gần nhất với primary |
| `master_sync_in_progress` | Có full synchronization đang chạy không |
| `slave_repl_offset` | Offset đã xử lý của replica |
| `slave_read_repl_offset` / `slave_repl_offset` | Một số phiên bản có chỉ số offset đọc/áp dụng tách biệt; không giả định mọi phiên bản đều có |

Các trường cụ thể có thể khác giữa các bản Redis; luôn dựa trên output của instance đang sử dụng.

### 6.4. Không lấy offset từ hai thời điểm lệch nhau để kết luận tuyệt đối

Nếu lấy `master_repl_offset` ở primary tại thời điểm T1 và `slave_repl_offset` tại replica tại thời điểm T2, chênh lệch có thể bị ảnh hưởng bởi **thời điểm đo** và dữ liệu mới liên tục tới.

Có thể theo dõi **ước lượng byte lag** bằng những offset phù hợp cùng replication stream, nhưng offset không tự cho biết “trễ bao nhiêu mili giây” hoặc “mất bao nhiêu record”. Đặc biệt, sau full sync/failover, phải xét replication ID và topology.

## 7. Full sync, partial sync và khả năng stale

### 7.1. Khi replica mới bắt đầu

Replica kết nối tới primary và yêu cầu đồng bộ. Nếu không thể tiếp tục từ lịch sử replication hiện có, Redis thực hiện **full resynchronization**: truyền snapshot RDB (hoặc cơ chế tương đương tùy phiên bản và cấu hình), rồi áp dụng các thay đổi phát sinh trong thời gian đồng bộ.

```text
Replica mới
    |
    | PSYNC
    v
Primary
    |
    | Full sync: snapshot + các thay đổi tiếp theo
    v
Replica bắt kịp primary
    |
    v
Có thể phục vụ đọc theo chính sách vận hành
```

Trong quá trình full sync, không nên mặc định replica đã có **trạng thái mới nhất** hoặc thậm chí đã sẵn sàng phục vụ tất cả loại request đọc.

### 7.2. Partial resynchronization

Nếu kết nối tạm đứt, replica có thể reconnect và xin phần replication stream còn thiếu từ **backlog** của primary. Khi lịch sử và replication ID vẫn phù hợp, Redis có thể tránh full sync.

Nếu backlog không đủ hoặc topology/replication history thay đổi khiến partial sync không hợp lệ, replica phải full sync.

### 7.3. Lợi ích và giới hạn của backlog

Replication backlog giúp **nối lại luồng nhân bản** sau mất kết nối ngắn. Nó **không phải** event log ứng dụng để client `GET` những trạng thái đã bỏ lỡ, và không bảo đảm mọi replica có thể phục hồi từ mọi khoảng downtime.

Một replica chưa bắt kịp có thể phục vụ stale read hoặc tạm không phục vụ đọc tùy cấu hình `replica-serve-stale-data`.

## 8. replica-read-only và replica-serve-stale-data

Hai cấu hình này giải quyết **hai câu hỏi khác nhau**:

| Cấu hình | Câu hỏi |
| --- | --- |
| `replica-read-only yes` | Có cho phép client ghi dữ liệu trực tiếp vào replica không? |
| `replica-serve-stale-data yes/no` | Khi replica mất liên kết với primary hoặc đang sync, có cho phép phục vụ dữ liệu có thể cũ không? |

### 8.1. replica-read-only

```redis
CONFIG GET replica-read-only
```

Cấu hình thông thường:

```conf
replica-read-only yes
```

Nếu client thử:

```redis
SET demo:replica:test "new"
```

trực tiếp trên replica read-only, sẽ nhận lỗi `READONLY`. Điều này khác với lệnh `READONLY` không đối số trong Redis Cluster dùng để **cho phép đọc trên replica**; tên gần giống nhau nhưng ý nghĩa khác nhau.

### 8.2. replica-serve-stale-data

```redis
CONFIG GET replica-serve-stale-data
```

Nếu cấu hình `yes`, replica có thể tiếp tục trả dữ liệu cũ trong một số tình trạng mất kết nối hoặc đồng bộ. Nếu cấu hình `no`, nhiều lệnh đọc dữ liệu sẽ bị từ chối trong những trạng thái đó, thay vì tiếp tục trả state cũ; các lệnh chẩn đoán/quản trị được Redis cho phép vẫn có thể sử dụng.

Trường hợp thường gặp là lỗi:

```text
MASTERDOWN Link with MASTER is down and replica-serve-stale-data is set to 'no'.
```

**Không được kết luận rằng `replica-serve-stale-data no` tạo read freshness tuyệt đối.** Nó chủ yếu điều khiển khả năng phục vụ khi đường liên kết/sync không khỏe; một replica đang kết nối bình thường vẫn có thể chậm hơn primary do replication bất đồng bộ.

### 8.3. Chọn theo mức rủi ro

- Dữ liệu cache không quan trọng có thể chấp nhận đọc stale khi primary tạm mất liên kết.
- Dữ liệu xác thực/thu hồi quyền cần đánh giá nghiêm ngặt: phục vụ dữ liệu cũ có thể làm sai chính sách.
- Hệ thống giám sát thường muốn nhận lỗi rõ ràng khi dữ liệu không đáng tin, thay vì trả giá trị cũ như mới.
- Mọi thay đổi cấu hình runtime cần quyền, đánh giá SLA và quy trình vận hành; không `CONFIG SET` bừa trong production.

## 9. Đọc replica trên Redis Cluster với READONLY

Trong Redis Cluster, một replica chỉ chứa dữ liệu của những slot mà primary của nó phục vụ. Mặc định, client gửi truy vấn thuộc slot có primary ở nơi khác thường bị redirect về primary.

Lệnh:

```redis
READONLY
```

đặt **kết nối hiện tại** vào chế độ cho phép truy vấn đọc trên Redis Cluster replica, trong đó client chấp nhận **dữ liệu có thể cũ**.

### 9.1. Ví dụ trên Cluster lab

Giả sử:

- Primary đang sở hữu slot của key `demo:replica:{acct42}:balance`.
- Replica R thuộc primary đó ở `127.0.0.1:7003`.
- Client đang kết nối trực tiếp đến R.

```redis
ROLE
READONLY
GET demo:replica:{acct42}:balance
```

Nếu key thực sự thuộc nhóm slot replica R đang phục vụ, `GET` có thể được xử lý trên R. Nếu key thuộc slot của primary khác hoặc cluster đã reshard, Redis có thể trả `MOVED` để client định tuyến đúng.

**Không** giả định port `7003` luôn là replica: phải kiểm tra `ROLE` và slot map của Cluster thử nghiệm.

### 9.2. READWRITE thay đổi gì?

```redis
READWRITE
```

Lệnh này **xóa trạng thái READONLY của connection** theo giao thức Redis Cluster. Nó **không biến replica thành primary**, không tự cấp quyền ghi lên replica và không thay `replica-read-only yes`.

Khi client ở chế độ mặc định READWRITE nhưng vẫn kết nối tới replica, truy vấn có thể bị redirect về primary cho slot tương ứng.

### 9.3. READONLY chỉ có hiệu lực trên kết nối

Sau reconnect hoặc khi pool cấp connection khác, ứng dụng **không nên giả định** cờ READONLY từ connection cũ còn tồn tại. Dùng cluster-aware client có cấu hình read preference được hỗ trợ hoặc bảo đảm thiết lập đúng cho connection mới.

### 9.4. Lệnh nhiều key vẫn chịu quy tắc hash slot

`READONLY` không cho phép tự do `MGET` qua những key ở nhiều hash slot trên Redis Cluster chuẩn. Redis vẫn áp dụng quy tắc co-location của lệnh nhiều key:

```redis
MGET demo:replica:{acct42}:a demo:replica:{acct42}:b
```

Hai key trên cùng tag và có thể được đọc tại replica đúng slot, nếu client có READONLY và replica phù hợp. Nếu nhiều key thuộc slot khác nhau, lệnh vẫn có thể bị `CROSSSLOT`.

## 10. Đọc replica trong Redis Sentinel và standalone

Với **Redis Sentinel**, các Sentinel quan sát primary/replica, hỗ trợ discovery và failover. Sentinel **không tự làm một giá trị stale trên replica trở thành mới**.

Một ứng dụng thường có hai nhu cầu:

- Định tuyến **ghi** và **đọc nhạy cảm** tới primary hiện tại.
- Định tuyến **đọc chấp nhận stale** tới replica đang khỏe và đúng topology.

### 10.1. Endpoint cố định có thể lỗi sau failover

Giả sử ứng dụng ghi trực tiếp tới `redis-a:6379`. Sau failover, node A có thể trở thành replica; cùng lệnh `SET` có thể trả:

```text
READONLY You can't write against a read only replica.
```

Đây thường là dấu hiệu **client đang gửi write tới node đã đổi vai trò**, không phải yêu cầu nên bật ghi trên replica.

Dùng client Sentinel-aware hoặc service discovery cập nhật topology; không hardcode host primary mãi mãi trong production.

### 10.2. Sentinel discovery không thay thế chính sách consistency

Kết nối tới replica mới nhất mà Sentinel nhìn thấy có thể giúp read scaling, nhưng Sentinel **không cung cấp snapshot nhất quán xuyên các replica** hoặc tự ghim phiên người dùng vào một offset đã thấy.

Hệ thống phải có chính sách freshness riêng và điều kiện fallback sang primary khi replica không đáp ứng.

## 11. WAIT: chờ replica xác nhận đã nhận các ghi trước đó

Redis cung cấp lệnh:

```redis
WAIT numreplicas timeout
```

- `numreplicas`: số replica tối thiểu muốn chờ xác nhận.
- `timeout`: số mili giây chờ tối đa; `0` có nghĩa chờ không giới hạn, nên tránh trong request production khi chưa có kiểm soát.
- Lệnh trả số replica đã **ACK replication offset tương ứng** của những ghi trước đó trên **cùng kết nối client**.

Ví dụ, trong **cùng một connection tới primary**:

```redis
SET demo:replica:{acct42}:balance 150
WAIT 1 1000
```

Nếu có ít nhất một replica đã xác nhận ghi trong 1 giây, `WAIT` có thể trả:

```text
(integer) 1
```

Nếu timeout hoặc số replica sẵn có không đủ, kết quả có thể là `0` hoặc số nhỏ hơn mức yêu cầu.

### 11.1. Giá trị trả về phải được kiểm tra

Một mẫu sai:

```text
SET -> OK
WAIT 2 1000 -> (integer) 1

Ứng dụng: "replicated to 2 replicas, success"
```

Mẫu đúng:

```text
SET -> OK
WAIT 2 1000 -> 1

Ứng dụng: chỉ 1 replica ACK trong thời gian chờ.
Policy cần xử lý kết quả < 2 (cảnh báo,
reconciliation hoặc trạng thái không đạt yêu cầu).
```

`WAIT` **không hủy/rollback** lệnh `SET` nếu thiếu ACK. Ghi trên primary có thể đã hoàn tất trước khi WAIT hết hạn; không thể đơn giản retry SET/INCR như thể lệnh chưa chạy.

### 11.2. Vì sao cùng connection quan trọng?

`WAIT` dựa trên offset những lệnh ghi **trước đó của client trên cùng connection**. Nếu:

1. Service gửi `INCR` bằng connection A tới primary P.
2. Pool cấp connection B rồi gọi `WAIT`.
3. Connection B chưa có các ghi đó trong ngữ cảnh cần chờ.

thì kết quả `WAIT` trên B **không phải bằng chứng** ghi trên A đã đến số replica yêu cầu.

Với Redis Cluster, còn phải bảo đảm `WAIT` được thực thi trên **đúng primary của slot đã được ghi**, do đây là lệnh không mang key để router mặc nhiên chọn slot. Không tự gọi một API cluster generic rồi giả định client luôn route `WAIT` tới đúng primary.

### 11.3. WAIT có làm replica-read ngay sau đó chắc chắn mới không?

**Không, nếu chỉ biết rằng “một replica nào đó” đã ACK.** Giả sử có R1 và R2:

```text
P ghi v2
R1 nhận v2 và ACK
R2 vẫn có v1
WAIT 1 1000 -> 1
Ứng dụng đọc từ R2 -> v1
```

`WAIT 1` cho biết ít nhất **một** replica phù hợp đã ACK; nó không chỉ rõ rằng một replica **bất kỳ do load balancer chọn** đã bắt kịp. Nếu ứng dụng cần đọc đúng từ một bản sao có offset xác định, phải thiết kế cách chọn/kiểm chứng bản sao, thay vì dùng WAIT như “bùa chú” biến mọi GET thành đọc mới.

### 11.4. WAIT không tạo strong consistency hay durable write tuyệt đối

Redis nhấn mạnh `WAIT` **không biến hệ thống thành strongly consistent store**. Replica có thể đã nhận/applied thay đổi trong RAM nhưng chưa fsync xuống đĩa; failover vẫn có thể mất một số ghi tùy persistence, topology và thời điểm lỗi.

### 11.5. Không đặt WAIT vào script/MULTI rồi mong nó chặn

Trong một số context không cho blocking như **Lua script** hoặc `MULTI`, `WAIT` không hoạt động như một thao tác chờ thông thường; nó có thể trả số replica đã ACK mà không chặn tới timeout.

Nếu quy trình cần đợi ACK replication, hãy đặt `WAIT` sau khi thao tác ghi đã hoàn tất, trên **đúng kết nối/primary** được bảo đảm bởi client.

## 12. WAITAOF: chờ fsync của AOF trong điều kiện phù hợp

Redis 7.2+ có lệnh:

```redis
WAITAOF numlocal numreplicas timeout
```

Khác `WAIT` chỉ chờ ACK replication offset, `WAITAOF` yêu cầu xác nhận những ghi trước đó trên connection đã được **fsync vào AOF** ở local primary và/hoặc số replica yêu cầu.

Các tham số:

| Tham số | Ý nghĩa |
| --- | --- |
| `numlocal` | `0` hoặc `1`: có yêu cầu fsync AOF ở primary local không |
| `numreplicas` | Số replica cần xác nhận đã fsync AOF |
| `timeout` | Thời gian chờ tối đa, mili giây |

Ví dụ trong môi trường đã bật AOF phù hợp:

```redis
SET demo:replica:{acct42}:balance 180
WAITAOF 1 1 1000
```

Phản hồi có **hai số**: số xác nhận fsync local và số replica xác nhận fsync.

```text
1) (integer) 1
2) (integer) 1
```

Đây chỉ là output minh họa khi cả hai điều kiện đều đạt. Nếu timeout, giá trị trả về có thể thấp hơn yêu cầu.

### 12.1. Các giới hạn của WAITAOF

- `WAITAOF` chỉ có từ Redis 7.2 trở lên.
- `numlocal=1` yêu cầu local Redis có **AOF được bật**.
- Không dùng `WAITAOF` trên replica; lệnh dùng ở primary.
- Tương tự `WAIT`, không mong nó blocking bình thường ở context không cho chặn như Lua/MULTI.
- Cần kiểm tra **cả hai số trả về** so với ngưỡng yêu cầu.
- Fsync AOF làm tăng an toàn dữ liệu nhưng **không tự tạo transaction nhất quán mạnh** xuyên failover, nhiều primary hoặc hệ thống bên ngoài Redis.

### 12.2. WAITAOF có bắt buộc cho mọi GET không?

Không. `WAITAOF` là lựa chọn cho yêu cầu **an toàn dữ liệu ghi** trước những sự cố nhất định, không phải lệnh để mọi replica đọc mới ngay tức thời.

Nếu một ứng dụng cần đọc trạng thái vừa ghi, hãy chọn nguồn đọc và kiểm tra version/ràng buộc của luồng nghiệp vụ. Đừng dùng fsync ở replica như một cơ chế routing mù.

## 13. min-replicas-to-write: hạn chế nhận ghi khi replica không khỏe

Redis có hai cấu hình thường được dùng cùng nhau:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

Ví dụ này yêu cầu primary chỉ tiếp tục chấp nhận một số lệnh ghi khi nó đánh giá có ít nhất **một replica đủ khỏe**, tức đã gửi ACK replication gần đây trong ngưỡng khoảng 10 giây theo cách Redis đánh giá.

Đây là **chính sách an toàn vận hành gần đúng**, khác với việc mỗi `SET` phải đợi replica xác nhận trước khi trả OK.

### 13.1. Hai tham số có tác động riêng

| Cấu hình | Công dụng |
| --- | --- |
| `min-replicas-to-write` | Số replica tối thiểu được coi là đủ điều kiện để primary chấp nhận ghi |
| `min-replicas-max-lag` | Ngưỡng thời gian ACK gần đây để Redis đánh giá replica là đủ khỏe |
| `WAIT 1 1000` | Trên đúng primary/connection, đợi xác nhận các ghi trước đó trong tối đa 1 giây |
| `WAITAOF 1 1 1000` | Đợi xác nhận fsync AOF theo policy trên Redis 7.2+ |

### 13.2. Khi không đủ replica

Nếu số replica đủ khỏe thấp hơn ngưỡng cấu hình, primary có thể từ chối lệnh ghi bằng lỗi dạng:

```text
NOREPLICAS Not enough good replicas to write.
```

Lúc này, primary **không nhất thiết đã chết** hoặc key bị mất. Đó có thể là chủ đích fail-closed theo chính sách replication. Không tự giảm `min-replicas-to-write` để phục hồi ghi mà chưa đánh giá rủi ro dữ liệu và nguyên nhân đường replication lỗi.

### 13.3. Điều min-replicas-to-write không làm được

- Không đảm bảo **ghi vừa gửi** đã được ACK bởi đủ replica cụ thể.
- Không đảm bảo một replica bất kỳ mà client sẽ đọc có **giá trị mới nhất**.
- Không biến replication bất đồng bộ thành giao thức consensus.
- Không tự bảo đảm mọi ghi đã trả OK còn tồn tại sau failover.
- Không kiểm tra được chính xác SLA stale từng key chỉ dựa trên `lag` ACK.

Vì vậy, `min-replicas-to-write`, `WAIT` và chính sách đọc đều cần được thiết kế **bổ sung nhau** thay vì coi một cấu hình là đủ.

### 13.4. Đọc cấu hình không phá trạng thái

```redis
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
```

Đây là những lệnh kiểm tra cấu hình hiệu lực, có thể yêu cầu quyền admin. Không tự `CONFIG SET` trên Redis production chỉ để làm một bài thực hành.

## 14. Failover: replica có thể trở thành primary với dữ liệu cũ

Một trong những rủi ro quan trọng nhất của replication bất đồng bộ là **mất ghi đã được primary cũ xác nhận** khi failover xảy ra tại thời điểm không thuận lợi.

```text
T0: P có balance=100, R có balance=100

T1: Client -> P: SET balance 150
T2: P trả OK cho client
T3: P lỗi trước khi R nhận value=150

T4: Sentinel/Cluster promote R làm primary
T5: Client đọc primary mới -> balance=100
```

**Hệ quả:** Redis có thể hoạt động trở lại sau failover, nhưng một số ghi gần thời điểm sự cố **có thể không tồn tại trên primary mới**.

### 14.1. Có nhiều replica thì vẫn phải chọn đúng replica khi failover

Nếu R1 bắt kịp offset mới hơn R2, hệ thống giám sát có thể ưu tiên một replica phù hợp tùy các điều kiện. Tuy nhiên, không được suy rằng thuật toán failover **luôn** chọn bản sao đã nhận mọi ghi vừa được client ACK, hoặc replica đã ACK `WAIT` luôn được promote.

Cần đánh giá thời điểm failover, các trạng thái mạng, replication offset, AOF và chiến lược bầu chọn của Sentinel/Cluster đúng phiên bản.

### 14.2. Sau failover, hướng replication thay đổi

```text
Trước:
  P -> R1, R2

Sau:
  R1 được promote -> primary mới
  P cũ sau khi trở lại -> có thể thành replica của R1
  R2 -> đồng bộ theo primary mới
```

Một client dùng hostname cố định có thể tiếp tục gửi ghi tới node đã thành replica và nhận `READONLY`. Nếu lệnh đọc lại từ node cũ, dữ liệu được quan sát có thể thay đổi khi node tái đồng bộ.

Sử dụng Sentinel-aware hoặc Cluster-aware client, cùng logic xử lý lỗi/timeout và cập nhật topology.

### 14.3. Sự khác biệt với tính bền vững

- **Replication ACK:** một replica đã nhận/áp dụng replication stream tới offset tương ứng.
- **AOF fsync ACK:** dữ liệu được xác nhận đã fsync theo điều kiện `WAITAOF`.
- **Snapshot RDB:** trạng thái có tại mốc chụp thành công, không bao gồm mọi ghi sau đó.
- **Application commit:** quy tắc và nguồn dữ liệu riêng của ứng dụng, có thể bao gồm database ngoài Redis.

Các cấp độ này không tương đương. Không dùng replica read như bằng chứng giao dịch tài chính đã được commit bền vững.

## 15. Một replica có thể trả dữ liệu không tồn tại hoặc đã hết hạn khác kỳ vọng

Stale read không chỉ là “số cũ”. Replica có thể ở những trạng thái quan sát sau:

| Primary hiện tại | Replica chưa bắt kịp | Hiện tượng |
| --- | --- | --- |
| `SET k v1` vừa tạo key | Không có `k` | `GET k` trả nil |
| `HSET user:42 status active` | Hash thiếu field mới | `HGET` trả nil/giá trị cũ |
| `DEL session:42` | Replica còn dữ liệu trước khi xử lý thay đổi | Kiểm tra session có thể không an toàn nếu dựa riêng replica |
| `ZADD score ...` | Sorted Set chưa có điểm mới | Bảng xếp hạng không phản ánh cập nhật mới |
| `XADD events ...` | Stream chưa có entry mới | `XREAD` đọc replica chưa thấy event |
| `EXPIRE`/thay TTL | Metadata expiration có thể chưa đồng bộ hoàn toàn theo tiến trình replication | Thời gian còn lại có thể không phản ánh góc nhìn primary mới nhất |

Với TTL, Redis có những quy tắc nội bộ về expiration/replica và nhận lệnh xóa từ primary; không nên suy tất cả đường đọc sẽ chỉ nhìn thấy một chuỗi trạng thái TTL đơn giản. **Quyết định bảo mật hoặc thanh toán phải dựa trên nguồn tin cậy với bảo đảm phù hợp**, không chỉ dựa vào stale replica.

### 15.1. Đọc bảo mật: logout và thu hồi quyền

Giả sử primary đã xóa token phiên người dùng, nhưng một replica chưa bắt kịp. Một hệ thống xác thực đọc token từ replica có thể tạm thời coi phiên cũ vẫn hợp lệ.

Do đó, nếu yêu cầu **thu hồi quyền tức thời**, không nên chỉ đọc replica không có ràng buộc freshness. Một số lựa chọn:

- Đọc primary cho thao tác xác thực nhạy cảm.
- Sử dụng token có thời hạn ngắn và kiểm tra server-side version/revocation.
- Áp dụng nguồn trạng thái và cơ chế đồng bộ mạnh hơn theo SLA.
- Có chiến lược fail-closed khi không thể xác minh trạng thái hiện tại.

### 15.2. Stream và consumer group

Đọc một Stream bằng `XREAD` trên replica có thể không thấy entry mới. Trong khi đó `XREADGROUP` ảnh hưởng tới trạng thái consumer group/pending entries và không nên được coi như một lệnh đọc thuần phù hợp mọi replica read-only. Với luồng xử lý **cần ACK/retry**, nên vận hành consumer group theo primary/broker topology và quy trình durability đã thiết kế.

## 16. Chọn chính sách đọc theo yêu cầu nghiệp vụ

Một ứng dụng Java không nhất thiết có duy nhất một cấu hình “đọc ở đâu”. Có thể phân loại theo độ nhạy:

| Read policy | Đích | Phù hợp | Giới hạn |
| --- | --- | --- | --- |
| `PRIMARY_ONLY` | Primary hiện tại | Đọc ngay sau ghi, session/revocation, quyết định nghiệp vụ | Tăng tải primary, không loại bỏ toàn bộ rủi ro failover |
| `REPLICA_PREFERRED` | Ưu tiên replica, có thể fallback primary | Catalog, dashboard, dữ liệu chấp nhận stale | Độ trễ replication; fallback không tạo bảo đảm freshness đồng nhất |
| `REPLICA_ONLY` | Replica đủ điều kiện | Batch báo cáo/đọc không quan trọng | Có thể lỗi khi không có replica; kết quả stale |
| `PRIMARY_AFTER_WRITE` | Ghim đường đọc primary sau một ghi | Trang xác nhận, request liên tiếp | Thời gian ghim mang tính heuristic; cần session/state |
| `VERSION_VALIDATED` | Đọc replica, kiểm tra version kỳ vọng | UI/API có metadata version | Cần cách xác minh đúng version và retry/fallback |

### 16.1. PRIMARY_AFTER_WRITE: “stick to primary” theo phiên

Sau khi user cập nhật profile, có thể buộc các request tiếp theo trong cùng session đọc primary trong khoảng ngắn.

```text
POST /profile -> ghi primary -> OK
GET /profile  -> đọc primary -> thấy giá trị mới

Sau khoảng dự kiến replica bắt kịp:
GET /profile  -> có thể đọc replica
```

**Nhược điểm:** “ghim 2 giây” không chứng minh mọi replica đồng bộ trong 2 giây. Nếu có lag kéo dài, chuyển về replica vẫn có thể thấy giá trị cũ. Một chính sách nghiêm ngặt hơn cần đo offset/version hoặc fallback kiểm chứng, không chỉ đặt một timer.

### 16.2. VERSION_VALIDATED: dùng số phiên bản dữ liệu

Khi cập nhật, ứng dụng lưu:

```text
profile:{u42}
  name = "An"
  version = 18
```

Response của thao tác ghi trả `version=18`. Request tiếp theo cần ít nhất version 18:

1. Đọc replica.
2. Nếu version đọc được `>=18`, ứng dụng có thể sử dụng nếu contract phiên bản phù hợp.
3. Nếu replica trả version `17` hoặc không có key, fallback đọc primary hoặc báo tạm thời không đạt freshness.
4. Không dùng dữ liệu version thấp hơn làm câu trả lời mới nhất.

**Cảnh báo:** version phải được tăng đúng trong thao tác ghi nguyên tử và không tự quay ngược qua failover. Redis replication đơn lẻ **không bảo đảm version từ primary cũ luôn tồn tại sau failover**. Nếu đây là yêu cầu không được phép mất, phải có nguồn sự thật/durability tương ứng.

### 16.3. Không dùng cache local để che stale vĩnh viễn

Local cache có TTL, cơ chế version hoặc invalidation riêng; đọc một replica stale rồi lưu lại local cache lâu có thể **khuếch đại** khoảng thời gian lỗi quan sát. Cần TTL hợp lý và đường làm mới/đối soát sau failover.

### 16.4. Không bật replica read cho tất cả command

Một client cluster-aware có thể định tuyến các lệnh chỉ đọc sang replica theo cờ/metadata command. Không tùy tiện gửi `MULTI`, script ghi, `XREADGROUP` hoặc lệnh có side effect tới replica và mong chúng hoạt động.

## 17. Java/Jedis: demo đọc primary và replica trực tiếp

Đoạn code sau chỉ phù hợp **Redis standalone hoặc một cặp primary–replica lab được biết rõ**. Nó không tự nhận biết Sentinel/Cluster failover.

```java
import redis.clients.jedis.Jedis;

public final class RedisReplicaReadDemo {
    public static void main(String[] args) {
        String key = "demo:replication:lab:profile:42";

        // Hai endpoint CHỈ LÀ ví dụ lab.
        try (Jedis primary = new Jedis("127.0.0.1", 6379);
             Jedis replica = new Jedis("127.0.0.1", 6380)) {

            primary.set(key, "version-1");
            String valueFromPrimary = primary.get(key);
            String valueFromReplica = replica.get(key);

            System.out.println("Primary: " + valueFromPrimary);
            System.out.println("Replica: " + valueFromReplica);

            primary.set(key, "version-2");
            String immediate = replica.get(key);
            System.out.println("Replica right after write: " + immediate);

            // Do replication khong dong bo, gia tri doc duoc
            // tai mot thoi diem co the la cu hoac moi.
        }
    }
}
```

### 17.1. Vì sao demo có thể không bao giờ “bắt được lag”?

Nếu hai Redis chạy trên cùng máy và mạng khỏe, replication có thể bắt kịp **rất nhanh**. Bạn có thể quan sát replica luôn trả `version-2`. Điều đó **không chứng minh** ứng dụng được bảo đảm read-after-write.

Để kiểm chứng stale một cách có kiểm soát, dùng fault injection hoặc tạo delay đường replication trong **môi trường lab riêng**. Không phá network hoặc tạm dừng primary/replica production để cố “thấy lỗi”.

### 17.2. Ghi bằng primary, đọc với đường client khác

Đoạn code không đặt `WAIT` vì nhiều phiên bản Jedis có API/overload riêng. Nếu bổ sung `WAIT`, hãy bảo đảm gọi đúng **primary và cùng connection đã gửi ghi**, đồng thời kiểm tra số replica ACK trước khi ra quyết định.

### 17.3. Production cần discovery và credentials

Không hardcode `localhost` trong dịch vụ production. Cần cấu hình:
- Kết nối TLS/ACL.
- Timeout và connection pool.
- Endpoint discovery từ Sentinel/Cluster.
- Chính sách route sau failover.
- Read preference theo loại request.
- Metrics phân biệt read primary/replica.

## 18. Java/Lettuce Cluster: cấu hình read preference

Trong Lettuce, cluster-aware connection có thể đặt `ReadFrom` để chọn nguồn của lệnh đọc:

```java
import io.lettuce.core.ReadFrom;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.api.sync.RedisAdvancedClusterCommands;

public final class LettuceReplicaRoutingDemo {
    public static void main(String[] args) {
        RedisClusterClient client =
            RedisClusterClient.create("redis://127.0.0.1:7000");

        StatefulRedisClusterConnection<String, String> primaryPath =
            client.connect();
        StatefulRedisClusterConnection<String, String> replicaPath =
            client.connect();

        try {
            // Connection mac dinh thuong doc tu primary.
            // Read preference nay co the fallback ve primary.
            replicaPath.setReadFrom(ReadFrom.REPLICA_PREFERRED);

            RedisAdvancedClusterCommands<String, String> writer =
                primaryPath.sync();
            RedisAdvancedClusterCommands<String, String> reader =
                replicaPath.sync();

            String key = "demo:replication:{acct42}:balance";

            writer.set(key, "180");
            String primaryValue = writer.get(key);
            String preferredReplicaValue = reader.get(key);

            System.out.println("Primary read = " + primaryValue);
            System.out.println("Read preference result = "
                + preferredReplicaValue);
        } finally {
            replicaPath.close();
            primaryPath.close();
            client.shutdown();
        }
    }
}
```

### 18.1. Ý nghĩa của REPLICA_PREFERRED

`ReadFrom.REPLICA_PREFERRED` nghĩa là **ưu tiên replica nếu có thể**, không phải cam kết sẽ **luôn** đọc replica. Khi replica không khả dụng, client có thể fallback primary theo chính sách.

Vì vậy một kết quả luôn mới trong test có thể do:
- Replica đã bắt kịp rất nhanh; hoặc
- Client đã fallback primary; hoặc
- Topology chỉ có ít node; hoặc
- Client/version không áp dụng read preference theo cách bạn giả định.

Để kết luận, cần quan sát endpoint đã phục vụ request, topology và connection metrics.

### 18.2. Chọn upstream cho đường đọc cần freshness

Connection `primaryPath` trong ví dụ dùng định tuyến mặc định tới primary cho các lệnh đọc/ghi thông thường. Nếu một client/connection đã thay read preference, phải cấu hình lại theo API thư viện và đảm bảo đường **primary-only** thực sự được dùng cho request nhạy cảm.

Không nhận tham số `readFrom=replica` từ user cho mọi API mà không có chính sách do server kiểm soát.

### 18.3. Cluster client phải cập nhật topology

Khi slot được reshard hoặc failover, client cần xử lý `MOVED`/`ASK`, refresh topology và replica membership. Giữa thời điểm chuyển đổi, một request đọc có thể lỗi, retry hoặc nhận trạng thái cũ; xử lý đúng không có nghĩa client “đã tìm được replica nên giá trị luôn mới”.

### 18.4. Kiểm tra dependency thực tế

API `RedisClusterClient`, `StatefulRedisClusterConnection` và `ReadFrom` được minh họa theo dòng Lettuce hiện đại. Trước khi biên dịch project thực, hãy xác nhận chính xác version, package, cơ chế SSL/auth, event loop và cấu hình timeout của dependency đang dùng.

## 19. Thiết kế một API Java theo consistency requirement

Thay vì cấu hình “mọi GET đều gọi replica”, service có thể khai báo mức consistency ở **tầng nghiệp vụ**.

Ví dụ ý tưởng:

```java
public enum ReadConsistency {
    PRIMARY_REQUIRED,
    STALE_ACCEPTABLE,
    MIN_VERSION_REQUIRED
}

public record ReadRequest(
    String entityId,
    ReadConsistency consistency,
    Long minVersion
) {}
```

Trong service:

```java
public final class ProfileReadService {
    private final ProfileReader primary;
    private final ProfileReader replica;

    public ProfileReadService(ProfileReader primary,
                              ProfileReader replica) {
        this.primary = primary;
        this.replica = replica;
    }

    public Profile load(ReadRequest request) {
        return switch (request.consistency()) {
            case PRIMARY_REQUIRED -> primary.read(request.entityId());
            case STALE_ACCEPTABLE -> replica.read(request.entityId());
            case MIN_VERSION_REQUIRED -> {
                if (request.minVersion() == null) {
                    throw new IllegalArgumentException(
                        "minVersion is required");
                }
                Profile candidate = replica.read(request.entityId());
                if (candidate != null
                        && candidate.version() >= request.minVersion()) {
                    yield candidate;
                }

                Profile fallback = primary.read(request.entityId());
                if (fallback == null
                        || fallback.version() < request.minVersion()) {
                    throw new IllegalStateException(
                        "Required version is unavailable");
                }
                yield fallback;
            }
        };
    }

    public interface ProfileReader {
        Profile read(String entityId);
    }

    public record Profile(String id, String name, long version) {}
}
```

Đây là **mẫu policy**, không phải một client Redis đầy đủ. Các adapter `ProfileReader` phải:
- Truy vấn đúng topology.
- Parse dữ liệu an toàn.
- Có timeout/backoff phù hợp.
- Phân biệt key không tồn tại với lỗi kết nối/READONLY.
- Không biến lỗi replica thành giá trị mặc định giả.
- Đảm bảo việc tăng `version` nguyên tử tại nguồn ghi.

### 19.1. Không phải request nào cũng được tự đòi strong consistency

`PRIMARY_REQUIRED` trong ví dụ có nghĩa **đọc từ primary hiện tại**; nó không chứng minh sự kiện đã persist ở một quorum nhất quán mạnh. Tên policy được chọn để diễn đạt routing, không quảng cáo Redis có giao dịch mạnh xuyên failover.

### 19.2. Khi version tối thiểu không còn tồn tại

Nếu client đã được trả `version=18`, nhưng sau failover primary mới chỉ có `17`, yêu cầu min-version phải **báo không thể đáp ứng** hoặc chuyển sang nguồn sự thật đáng tin hơn. Không âm thầm trả version 17 rồi coi đó là kết quả đạt ràng buộc.

## 20. Kiểm thử replica reads và lag: những case bắt buộc

Một bộ kiểm thử cần **hai hoặc nhiều kết nối độc lập** và đúng topology replication thực tế. Các phép thử ở Redis lab nên tách khỏi hạ tầng production.

### 20.1. Ma trận kiểm thử

| Kịch bản | Cách thiết lập | Bất biến/kết quả cần xác nhận |
| --- | --- | --- |
| Normal read | Primary và replica link healthy | Replica có thể đọc những dữ liệu đã replicate |
| Immediate read-after-write | Ghi P và đọc R ngay | Có thể cũ hoặc mới, không đòi stale phải xuất hiện |
| Primary read-after-write | Ghi P rồi đọc P | Thường thấy ghi vừa thực thi trong topology ổn định |
| Mất liên kết replication | Fault injection chỉ trên lab | R có thể stale hoặc trả lỗi theo config |
| `replica-serve-stale-data no` | Trên replica lab với link down | Đọc data có thể bị `MASTERDOWN` thay vì trả stale |
| `WAIT 1 1000` | P có replica healthy | Kiểm tra số ACK, không chỉ gọi command |
| WAIT thiếu replica | P đòi quá số replica sẵn có | Trả số nhỏ hơn yêu cầu khi hết timeout |
| WAITAOF | AOF enabled, phiên bản hỗ trợ | Xác minh hai số local/replica fsync |
| Min replicas | Policy bật ở primary lab, replica mất kết nối | Lệnh ghi có thể trả `NOREPLICAS` |
| Redis Cluster READONLY | Kết nối tới replica của slot | Đọc đúng key; kết nối READONLY không cho phép ghi |
| Failover | Test Sentinel/Cluster lab | Client refresh role, không nối cứng node cũ |
| Reader đổi R1 -> R2 | Hai replica lag khác nhau | Có thể thấy non-monotonic reads |
| Replica full sync | Tạo replica mới trong lab | Quan sát sync, không đọc như bản sao đã hoàn tất |
| Client retry sau timeout | Ghi rồi mất phản hồi | Idempotency/reconciliation, không tự tăng lần nữa |

### 20.2. Không đồng nhất “test không gặp stale” với “stale không thể xảy ra”

Ở máy cá nhân, Redis replication có thể nhanh tới mức mọi lần đọc thấy dữ liệu mới. Đây không phải bằng chứng `REPLICA_PREFERRED` đảm bảo read-your-writes.

Kiểm thử đúng gồm:
- Đọc và ghi qua **đường kết nối khác nhau**.
- Kiểm tra role của endpoint.
- Xác minh request thực sự đến replica, không fallback.
- Sử dụng fault injection trên lab khi muốn tái hiện lag có chủ đích.
- Quan sát metrics và kết quả thay vì một sleep cố định.
- Giữ riêng test “giá trị phải mới” cho đường primary hoặc cơ chế version validation.

### 20.3. Test version monotonic

Giả sử có R1 gần primary, R2 bị trễ:

```text
Client thấy version 12 từ R1
Router chuyển đọc sang R2
R2 trả version 10
```

Nếu ứng dụng yêu cầu không quay ngược, hãy kiểm tra `version >= lastSeenVersion` và fallback/đợi/báo lỗi theo policy. Không coi `version 10` là thành công chỉ vì lệnh `GET` trả một chuỗi hợp lệ.

### 20.4. Test failover và dữ liệu đã ACK

Trong Redis Cluster/Sentinel lab:
1. Ghi một chuỗi version vào primary.
2. Ghi nhận kết quả và offset.
3. Tạo tình huống failover **chỉ trong lab**.
4. Kiểm tra primary mới và dữ liệu còn tồn tại.
5. Thử lại ứng dụng qua topology-aware client.
6. Đo sự khác biệt giữa ghi bình thường và ghi kèm `WAIT`/`WAITAOF` theo cấu hình.
7. Không kết luận một lần pass là bảo đảm không mất dữ liệu ở mọi failure mode.

## 21. Observability: đo replication lag như thế nào?

Ở primary và replica, những công cụ hữu ích:

```redis
ROLE
INFO replication
INFO persistence
INFO stats
```

### 21.1. Chỉ số cần theo dõi

| Chỉ số | Mục đích | Giới hạn |
| --- | --- | --- |
| `master_link_status` | Biết replica có link replication healthy không | Link `up` không đồng nghĩa lag bằng 0 |
| `master_last_io_seconds_ago` | Phát hiện không nhận I/O từ primary lâu | Không đo trực tiếp freshness từng key |
| `master_sync_in_progress` | Xác định replica đang full sync | Không đủ để khẳng định đã bắt kịp |
| `master_repl_offset` | Vị trí replication trên primary | Offset byte, không phải timestamp |
| `slave_repl_offset` | Vị trí replica đã xử lý | Cần so đúng history và mốc đo |
| `connected_slaves` | Số replica kết nối theo góc nhìn primary | Không chứng minh đã ACK ghi mới |
| `lag` trong `slaveN` | Độ trễ ACK/last interaction | Không phải số giây stale của một key |
| `rdb_last_bgsave_status`, `aof_last_write_status` | Persistence của từng node | Không thay thế metrics replication |
| Tỷ lệ `READONLY`/`NOREPLICAS` | Dấu hiệu routing/failover/quy tắc an toàn ghi | Phải kết hợp topology và logs |
| `WAIT` timeout/insufficient ACK | Khả năng đáp ứng điều kiện replication | Không tự làm ghi đã thành công bị rollback |

### 21.2. Không so offset byte như độ trễ mili giây

Nếu primary offset = 1000000, replica offset = 995000, chênh 5000 là **byte trong replication stream** (theo các giả định offset/history phù hợp), không phải “replica chậm 5000 ms”.

Đo lag theo thời gian có thể dùng event/marker với timestamp và kiểm chứng tại replica trong lab, nhưng kết quả còn phụ thuộc đồng hồ đồng bộ và đường truy vấn. Tốt nhất kết hợp **lag đo tại ứng dụng** với INFO và signal hạ tầng.

### 21.3. Chỉ số mỗi node khác nhau

Một Redis Cluster có nhiều primary/replica. Gọi `INFO replication` vào một node chỉ cho biết góc nhìn của node đó; không thể coi một giá trị `master_link_status:up` là “toàn cluster không lag”.

Monitoring cần khám phá topology hiện tại và thu thập từ từng node/replica phù hợp.

## 22. Chẩn đoán lỗi thường gặp khi đọc replica

| Lỗi/triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `READONLY You can't write...` | Client gửi lệnh ghi tới replica sau failover/routing sai | `ROLE`, topology, primary endpoint |
| `MASTERDOWN` | Replica mất primary link và cấm phục vụ stale | `INFO replication`, `replica-serve-stale-data` |
| `NOREPLICAS` | Primary bật chính sách tối thiểu replica khỏe | `min-replicas-to-write`, `min-replicas-max-lag` |
| `MOVED` | Gửi key tới node không sở hữu slot | Cluster-aware client cập nhật slot map |
| `ASK` | Slot đang di chuyển | Client xử lý redirect tạm |
| `TRYAGAIN` | Cluster tạm không phục vụ thao tác do migration | Retry có backoff và giới hạn |
| Replica trả nil | Chưa có dữ liệu, đang sync hoặc đọc nhầm node/DB | `ROLE`, key slot, INFO |
| Replica trả giá trị cũ | Lag replication hoặc read router đổi replica | Offset, link, app version |
| Đọc được nhưng một vài field chưa cập nhật | Dữ liệu được ghi trong nhiều thao tác/batch; replica chưa bắt kịp hoặc app ghi không nguyên tử | Kiểm tra transaction/script và version |
| Sau failover một số ghi mất | Primary cũ đã ACK trước khi bản sao mới có state | Persistence, offset, failover logs |
| WAIT trả ít ACK | Replica offline/lag, timeout quá ngắn | Kết quả WAIT, replica topology |
| WAITAOF lỗi | Redis cũ, replica target sai, AOF local tắt | Redis version, INFO persistence |
| GET thành công nhưng service trả lỗi nghiệp vụ | Policy consistency không được đáp ứng | Phiên bản tối thiểu, fallback, retry |

### 22.1. Không chữa READONLY bằng cách biến replica thành writable

Nếu hệ thống ghi nhầm lên replica, sửa **routing và discovery**. Tắt `replica-read-only` không bảo đảm những write đó được đồng bộ về primary và có thể dẫn tới dữ liệu không nhất quán.

### 22.2. Không chữa NOREPLICAS bằng cách vô hiệu hóa policy ngay

Nếu primary được cấu hình từ chối write khi thiếu replica khỏe, trước hết kiểm tra:
- Link network và health replica.
- Tài nguyên, persistence, độ trễ và full resync.
- Giá trị timeout/lag của chính sách.
- Mức độ quan trọng của dữ liệu và SLO.

Chỉ thay policy ghi sau khi có người chịu trách nhiệm phê duyệt rủi ro.

## 23. Bài thực hành Redis CLI: nhận diện stale và read routing

Các bài thực hành sử dụng **Redis lab có primary + replica thật**. Các endpoint chỉ minh họa, cần kiểm tra `ROLE` trước khi chạy. Không dùng lệnh `REPLICAOF` hoặc `CONFIG SET` trên production.

### Bài 1 — Xác nhận topology

Tại primary:

```redis
ROLE
INFO replication
```

Tại replica:

```redis
ROLE
INFO replication
```

**Kỳ vọng:** primary có `role:master`, replica có `role:slave`; nếu link healthy, replica báo `master_link_status:up`.

### Bài 2 — Ghi ở primary, đọc ở replica

Trên primary:

```redis
SET demo:replication:lab:item "v1"
```

Trên replica:

```redis
GET demo:replication:lab:item
```

Sau đó primary:

```redis
SET demo:replication:lab:item "v2"
```

Đọc lại ngay trên replica. **Kỳ vọng:** cuối cùng replica hội tụ về `v2` nếu replication healthy, nhưng có thể đã thấy `v2` tức thì và không quan sát được `v1` cũ ở lần thử cụ thể.

### Bài 3 — WAIT cùng connection primary

Trên **cùng một terminal connection tới primary**, chạy:

```redis
SET demo:replication:lab:item "v3"
WAIT 1 1000
```

**Kỳ vọng:** `WAIT` trả số ACK trong phạm vi timeout. Ghi lại kết quả và nêu vì sao nó **không** chứng minh mọi replica đã thấy `v3`.

### Bài 4 — WAIT thiếu số replica

Nếu lab chỉ có một replica:

```redis
SET demo:replication:lab:item "v4"
WAIT 2 1000
```

**Kỳ vọng:** kết quả thấp hơn 2 khi chỉ có một replica xác nhận; WAIT không rollback `SET`.

### Bài 5 — WAITAOF khi được hỗ trợ

Chỉ chạy nếu Redis >= 7.2 và **AOF đã được bật** đúng theo policy:

```redis
SET demo:replication:lab:item "v5"
WAITAOF 1 0 1000
```

**Kỳ vọng:** hai số được trả về; số đầu phản ánh local AOF fsync. Nếu không bật AOF, không thử ép `numlocal=1` như một thủ thuật; đó là cấu hình không đáp ứng tiền đề.

### Bài 6 — Redis Cluster READONLY

Trên **replica đúng slot** ở Cluster lab:

```redis
ROLE
READONLY
GET demo:replication:{acct42}:balance
READWRITE
```

**Kỳ vọng:** khi ở READONLY, replica có thể trả dữ liệu thuộc slot của primary mà nó nhân bản. READWRITE chỉ reset flag connection, không cho phép ghi lên replica.

### Bài 7 — Thực hành với session logout

Giả sử primary xóa:

```redis
DEL demo:replication:lab:session:42
```

Ngay sau đó, kiểm tra replica. **Kỳ vọng:** không dùng một lần quan sát nil hay có key để chứng minh mọi thời điểm replica đủ mới cho xác thực. Viết policy “thu hồi session phải được kiểm chứng từ nguồn có độ nhất quán yêu cầu”.

### Bài 8 — Đọc cấu hình bảo vệ

```redis
CONFIG GET replica-read-only
CONFIG GET replica-serve-stale-data
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
```

Giải thích cách mỗi policy liên quan stale read hay fail-closed. Không sửa các cấu hình trong bài lab dùng chung.

### Bài 9 — Tính “lag” từ dữ liệu đo

Giả sử sample:
- Primary offset = 1001000 ở T1.
- Replica offset = 1000900 ở T2.
- `master_last_io_seconds_ago` = 1.

**Câu hỏi:** có thể kết luận replica chậm đúng 100 ms hay không? **Đáp án:** không; offset chênh lệch là byte và thời điểm đo khác nhau, còn `last_io` không đo trực tiếp staleness của key.

### Bài 10 — Thiết kế đọc ngay sau cập nhật

Khi người dùng đổi profile, API phải trả lại thông tin vừa ghi. Hãy chọn chính sách primary read hoặc min-version validation, giải thích rõ khi nào replica read được phép và điều gì xảy ra nếu min-version không thể đáp ứng sau failover.

## 24. Tình huống thiết kế: trang đơn hàng sau thanh toán

Một dịch vụ thanh toán ghi trạng thái:

```text
order:42
  status=PAID
  version=8
```

Sau khi ghi thành công, trình duyệt gọi ngay API lấy thông tin đơn hàng. Service đọc từ một replica chưa bắt kịp và trả:

```text
status=PENDING
version=7
```

Người dùng thấy đơn hàng vẫn chưa thanh toán và có thể nhấn thanh toán lần nữa.

### 24.1. Giải pháp không nên chọn

- Tăng thời gian `Thread.sleep(200)` rồi coi chắc chắn replica đã bắt kịp.
- Gọi `WAIT 1` rồi đọc từ replica bất kỳ trong một pool nhiều replica mà không kiểm tra replica đã ACK.
- Ghi trạng thái thanh toán lần nữa khi GET trả `PENDING`.
- Tắt `replica-read-only` để tất cả instance tự ghi.
- Dùng TTL dài cho cache trạng thái cũ rồi chỉ phát Pub/Sub invalidation không có fallback.
- Coi `PUBLISH` là bằng chứng thanh toán đã hoàn thành ở mọi hệ thống.

### 24.2. Hướng xử lý an toàn hơn

1. Thanh toán có **idempotency key** và nguồn ghi có bảo đảm giao dịch phù hợp (thường database giao dịch bên ngoài Redis).
2. Sau commit, API trả `orderId` và `version` đã ghi.
3. Lượt đọc ngay sau đó yêu cầu **ít nhất version 8**.
4. Đường đọc ưu tiên primary hoặc đọc replica nhưng fallback nếu thấy version thấp hơn.
5. Nếu primary sau failover chỉ có version 7, API phải thể hiện **không đạt freshness/không chắc trạng thái** và đối soát nguồn sự thật, không tự tạo giao dịch mới.
6. Với dashboard dài hạn, các trang ít nhạy cảm có thể dùng replica để giảm tải khi đã định nghĩa SLA stale.
7. Log/metrics cần cho biết request đọc từ đâu và vì sao fallback.

### 24.3. Ranh giới Redis với hệ thống thanh toán

Redis replication không thay thế transaction của ngân hàng, payment gateway hoặc database order. Nếu hệ thống cần correctness tài chính, trạng thái Redis có thể là **cache/read model**, còn source of truth có cơ chế transaction, outbox, audit và idempotency phù hợp.

## 25. Những sai lầm phổ biến

| Nhầm lẫn | Hậu quả | Cách hiểu đúng |
| --- | --- | --- |
| Replica luôn có giá trị mới | Read-after-write thấy dữ liệu cũ | Replication mặc định async |
| GET replica thành công nghĩa dữ liệu fresh | Trả stale mà không phát hiện | Kiểm tra policy/version/lag |
| Replica đang link up nghĩa lag = 0 | Bỏ qua backlog | Link khỏe chưa chứng minh bắt kịp tức thì |
| Primary OK nghĩa đã fsync và replicate hết | Mất ghi sau crash/failover | Xem WAIT, WAITAOF, persistence và SLA |
| WAIT 1 nghĩa mọi replica đều cập nhật | Đọc R2 còn dữ liệu cũ | Chỉ ít nhất 1 replica ACK |
| WAIT timeout nghĩa SET đã rollback | Retry gây duplicate | SET đã có thể thực thi |
| WAIT gọi ở một connection khác | Đợi nhầm replication offset | Giữ đúng primary và connection |
| WAIT trong Lua/MULTI luôn blocking | Không đạt ngưỡng chờ | Dùng ngoài context không cho blocking |
| WAITAOF = strong consistency | Hứa quá mức | Fsync tăng data safety, không thành consensus |
| min-replicas-to-write = synchronous replication | Tin mọi write đã được replicate | Chỉ xét replica healthy/lag gần đúng |
| ReadFrom.REPLICA_PREFERRED luôn đọc replica | Sai kết luận từ benchmark | Có thể fallback primary |
| READWRITE trên replica cho phép SET | `READONLY` vẫn xuất hiện | READWRITE chỉ reset flag Cluster connection |
| replica-serve-stale-data no = mọi đọc mới nhất | Lộ stale trên link healthy | Chỉ kiểm soát phục vụ khi link/sync không khỏe |
| Sentinel tự tạo snapshot nhất quán | Đổi replica làm đọc ngược version | Vẫn phải kiểm soát version/read policy |
| Replication offset là thời gian lag | Alerting sai | Offset đo byte, không phải mili giây |
| Có nhiều replica = không thể mất dữ liệu | Failover chọn bản sao chưa bắt kịp | Thiết kế persistence/failover phù hợp |
| Script đọc trên replica là cách ghi nhanh | Runtime error/READONLY | Replica read-only; script phải thật sự chỉ đọc |
| Đọc replica cho xác thực thu hồi quyền | Quyết định dựa trên stale | Dùng nguồn đủ mới hoặc fail-closed |
| XREADGROUP giống GET và luôn chạy replica | Lỗi do consumer group state | Phân biệt pure reads với command có side effect |
| Code chỉ retry READONLY vô hạn | Không tìm lại primary | Refresh topology và giới hạn retry |

## 26. Checklist trước khi bật replica reads trong production

1. **Phân loại request:** dữ liệu nào chịu được stale, dữ liệu nào cần primary/freshness validation?
2. **Hiểu topology:** standalone, Sentinel hay Cluster; primary và replica của slot nào?
3. **Đảm bảo write routing:** mọi mutation đến đúng primary hiện tại.
4. **Read preference rõ ràng:** primary-only, replica-preferred, replica-only hoặc min-version.
5. **Không hứa read-your-writes khi đọc replica tùy ý** sau một SET.
6. **Không hứa strong consistency chỉ nhờ WAIT/WAITAOF**.
7. **Xác minh WAIT:** cùng connection/primary với những ghi cần chờ; kiểm tra ACK count.
8. **WAITAOF có điều kiện:** Redis >= 7.2, AOF phù hợp, kiểm tra cả hai số fsync.
9. **Đánh giá min replicas:** hiểu `NOREPLICAS` và policy fail-closed khi replication không khỏe.
10. **Kiểm tra replica-read-only:** không cho client ghi tùy ý vào replica.
11. **Kiểm tra serve-stale-data:** quyết định khi link down/full sync có phục vụ state cũ không.
12. **Cluster-aware routing:** `READONLY` per-connection, `MOVED`/`ASK` và slot/replica membership.
13. **Sentinel-aware discovery:** không hardcode địa chỉ primary qua failover.
14. **Đo per-node metrics:** role, master link, offset, sync status, lag ACK, persistence.
15. **Không dùng offset byte như millisecond stale**.
16. **Kiểm tra failover:** giá trị đã ACK nhưng chưa replicate có thể mất.
17. **Version/idempotency:** response ghi có version, reader không tự quay ngược trạng thái; retry ghi an toàn.
18. **Không dùng stale cho quyết định tài chính/bảo mật** khi SLA không cho phép.
19. **Có fallback/reconciliation:** đọc primary hoặc nguồn sự thật khi replica không đáp ứng min-version.
20. **Có kế hoạch latency/capacity:** phân tán đọc và giám sát replica overload.
21. **Test đủ failure cases:** disconnect, sync, full resync, replica lag, failover, WAN latency.
22. **Phân biệt live và durable state:** replication không thay backup/AOF/RDB.
23. **Giám sát chất lượng đọc:** tỉ lệ stale detected, fallback primary và version mismatch.
24. **Chỉ áp dụng chính sách được kiểm soát:** không thay đổi runtime config trên production để thử.
25. **Không tự nhận mọi GET là cùng độ nhất quán:** ghi yêu cầu freshness trong API contract.

## 27. Tài liệu tham khảo chính thức

- Redis — [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/): replication bất đồng bộ, partial/full resynchronization, WAIT và giới hạn consistency.
- Redis — [READONLY](https://redis.io/docs/latest/commands/readonly/), [READWRITE](https://redis.io/docs/latest/commands/readwrite/): đọc từ replica ở Redis Cluster qua trạng thái per-connection.
- Redis — [WAIT](https://redis.io/docs/latest/commands/wait/): chờ ACK replication offset, kết quả và giới hạn consistency.
- Redis — [WAITAOF](https://redis.io/docs/latest/commands/waitaof/): xác nhận fsync AOF từ Redis 7.2.
- Redis — [ROLE](https://redis.io/docs/latest/commands/role/), [INFO](https://redis.io/docs/latest/commands/info/): vai trò node và metrics replication.
- Redis — [REPLICAOF](https://redis.io/docs/latest/commands/replicaof/): cấu hình replication trong môi trường được phép quản trị.
- Redis — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): READONLY, slot mapping, redirect và failover.
- Redis — [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/): discovery primary và failover cho topology phù hợp.
- Redis — [Common Redis errors: READONLY](https://redis.io/docs/latest/develop/reference/errors/common/readonly/): lỗi ghi nhầm replica và cách khắc phục.
- Redis — [Lettuce read preference](https://redis.github.io/lettuce/ha-sharding/): read routing và bản sao trong client Java.
- Redis — [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): RDB/AOF và bền vững dữ liệu.

**Kết luận:** đọc từ Redis replica là cách tăng thông lượng đọc hữu ích, nhưng **không miễn phí về tính nhất quán**. Replication bất đồng bộ tạo ra stale read, có thể phá read-your-writes và monotonic reads khi client chuyển giữa các replica; failover có thể làm mất ghi primary cũ đã ACK nhưng chưa được lưu/nhân bản đủ. `READONLY` cho phép đọc replica trong Cluster, còn `WAIT` và `WAITAOF` giúp chờ xác nhận trong phạm vi nhất định nhưng **không tạo strong consistency**. Một hệ thống Java đáng tin cậy phải chọn read policy theo mức độ quan trọng của dữ liệu, xử lý version và failover, quan sát lag theo từng node, và dựa vào nguồn sự thật có bảo đảm phù hợp cho nghiệp vụ không chấp nhận sai lệch.


