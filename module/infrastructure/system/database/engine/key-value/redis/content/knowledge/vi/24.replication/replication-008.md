# Quy định số replica tối thiểu trước khi chấp nhận ghi

Redis thường triển khai theo mô hình **primary–replica**: primary xử lý lệnh ghi rồi truyền các thay đổi tới một hoặc nhiều replica. Cơ chế này giúp mở rộng khả năng đọc và tạo tiền đề cho failover, nhưng replication của Redis về cơ bản là **bất đồng bộ**. Primary có thể trả `OK` cho client trước khi một replica kịp nhận thay đổi; nếu primary gặp sự cố đúng thời điểm đó, một bản ghi đã được ứng dụng coi là thành công vẫn có thể bị mất.

Redis cung cấp hai tham số cấu hình để **giảm cửa sổ ghi khi không còn đủ replica khả dụng**:

```text
min-replicas-to-write <N>
min-replicas-max-lag <M>
```

Khi được bật, primary chỉ **chấp nhận lệnh ghi** nếu có đủ ít nhất `N` replica đang kết nối và vừa xác nhận trạng thái replication trong ngưỡng thời gian `M` giây. Cơ chế này đặc biệt hữu ích để giảm tình trạng một primary cũ bị cô lập mạng vẫn tiếp tục nhận ghi trong thời gian dài. Tuy nhiên, nó **không phải synchronous replication của từng lệnh**, **không phải quorum consensus**, và **không bảo đảm mọi ghi đã được xác nhận sẽ sống sót qua mọi failover**.

Bài học thuộc chương **Nhân bản** của mô-đun Redis. Ta sẽ đi từ cách Redis theo dõi replica, thiết lập ngưỡng chấp nhận ghi, diễn giải lỗi `NOREPLICAS` và các metric, tới lựa chọn giữa tính sẵn sàng và an toàn dữ liệu, phối hợp `WAIT`/`WAITAOF`, ví dụ ứng dụng Java và kịch bản vận hành với Sentinel/Cluster.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích tại sao **replica count** và **replica lag** quyết định Redis primary có nhận ghi hay không.
- Cấu hình `min-replicas-to-write` và `min-replicas-max-lag` bằng `redis.conf` hoặc `CONFIG SET` trong môi trường phù hợp.
- Phân biệt **replica đang kết nối**, **replica đang đủ điều kiện (good)** và **replica đã xác nhận một write cụ thể**.
- Dự đoán tình huống primary trả `NOREPLICAS`, khi nào ghi có thể tiếp tục và tại sao đọc vẫn có thể chạy.
- Phân tích trade-off giữa **write availability** và khả năng hạn chế mất dữ liệu khi mạng bị phân vùng.
- So sánh ngưỡng tối thiểu toàn cục với `WAIT` và `WAITAOF` trên **cùng connection của write**.
- Đọc `INFO replication`, `ROLE`, `CONFIG GET` và các tín hiệu giám sát liên quan.
- Thiết kế xử lý lỗi Java khi thiếu replica mà không mất idempotency hoặc retry mù.
- Kiểm thử các trường hợp mất replica, lag vượt ngưỡng, reconnect, failover và Redis Cluster.
- Lập runbook khôi phục ghi có kiểm soát, không tắt ngưỡng an toàn theo phản xạ.

## 2. Mô hình Redis replication và cửa sổ mất dữ liệu

Trong cấu hình thường gặp:

```mermaid
flowchart LR
    C["Client ghi"] -->|"SET / HSET / INCR"| P["Redis primary"]
    P -->|"Replication stream"| R1["Replica A"]
    P -->|"Replication stream"| R2["Replica B"]
    R1 -->|"ACK replication offset định kỳ"| P
    R2 -->|"ACK replication offset định kỳ"| P
```

Một lệnh ghi diễn ra theo trình tự logic:

1. Client gửi `SET order:101 paid` đến primary.
2. Primary thực thi thay đổi trong bộ nhớ.
3. Primary trả kết quả lệnh ghi theo cơ chế bình thường.
4. Primary lan truyền lệnh/hiệu ứng ghi qua replication stream tới replica.
5. Replica xử lý stream và định kỳ thông báo vị trí đã xử lý bằng **replication offset**.

Các bước truyền replication và phản hồi client có thể xảy ra rất gần nhau hoặc xen kẽ theo thời gian thực, nhưng **primary mặc định không đợi mỗi replica ACK write rồi mới trả `OK` cho client**.

### 2.1. Vì sao ACK một write có thể mất sau failover?

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary cũ
    participant R as Replica
    participant F as Bộ điều phối failover
    C->>P: SET k v2
    P-->>C: OK
    Note over P,R: v2 chưa tới replica
    P--xR: Mất kết nối / primary chết
    F->>R: Promote replica
    Note over R: Replica có thể vẫn giữ v1
    C->>R: GET k
    R-->>C: v1 hoặc giá trị cũ
```

Đây là hệ quả của replication bất đồng bộ, không phải một lỗi riêng của `GET`. Ngay cả khi một hệ thống có vài replica, nếu không có cơ chế chờ ACK tương ứng hoặc tất cả replica phù hợp đều mất cập nhật đó, failover có thể làm mất dữ liệu.

### 2.2. Ngưỡng replica chỉ hạn chế thời gian ghi khi replica không còn phản hồi

Khi primary bị cô lập khỏi replica, Redis vẫn có thể chấp nhận ghi **trong khoảng thời gian phát hiện thiếu replica đủ điều kiện**. Bật ngưỡng giúp nó dừng chấp nhận ghi sau khi điều kiện không còn đạt.

Vì thế Redis mô tả đây là **cơ chế an toàn dữ liệu theo nỗ lực tốt nhất** (*best effort*): giảm khoảng chênh lệch có thể xảy ra, không xóa sạch rủi ro mất những write đã phản hồi thành công.

## 3. Hai tham số cấu hình chính

Trong `redis.conf`:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

Đây là ví dụ được Redis dùng để minh họa. Ý nghĩa:

| Tham số | Ví dụ | Ý nghĩa |
| --- | ---: | --- |
| `min-replicas-to-write` | `1` | Cần ít nhất **1 replica đủ điều kiện** để primary tiếp tục nhận write |
| `min-replicas-max-lag` | `10` | Một replica phải có phản hồi/ACK replication đủ gần đây, trong khoảng ngưỡng 10 giây |

Nếu một primary có hai replica, nhưng cả hai đều ngắt mạng hoặc không ACK trong khoảng thời gian ngưỡng, primary sẽ từ chối các lệnh ghi phải chịu kiểm tra này.

### 3.1. Quy tắc quyết định

Có thể hình dung:

```text
good_replicas = số replica đang kết nối, online,
                có ACK đủ mới theo min-replicas-max-lag

if min-replicas-to-write > 0
   and good_replicas < min-replicas-to-write:
       reject writes with NOREPLICAS
else:
       accept writes according to other Redis checks
```

Đây là mô hình **diễn giải**. Redis triển khai trên primary với trạng thái replica và các chu kỳ cập nhật nội bộ; không nên xem mẫu pseudo-code trên là hợp đồng về thứ tự mọi kiểm tra server hoặc thời điểm chính xác từng millisecond.

### 3.2. min-replicas-to-write = 0

```conf
min-replicas-to-write 0
```

Giá trị `0` **tắt ràng buộc số replica tối thiểu**. Primary không từ chối ghi chỉ vì số replica tốt thấp hơn một ngưỡng đã đặt; các nguyên nhân khác như ACL, `READONLY`, `OOM`, lỗi persistence hoặc cấu hình Redis vẫn có thể khiến write thất bại.

Không dùng `0` như “giải pháp chữa mọi lỗi ghi” mà chưa hiểu trade-off: nó có thể cho primary tiếp tục nhận ghi khi **không còn bản sao nào cập nhật**, khiến khả năng mất dữ liệu sau failover cao hơn.

### 3.3. min-replicas-max-lag tính theo giây

```conf
min-replicas-max-lag 10
```

Con số `10` là **giây**, không phải millisecond và cũng không phải số command đang trễ.

Redis replica định kỳ gửi ACK cho primary về vị trí replication stream đã xử lý. Primary theo dõi **thời điểm ACK gần nhất** và xét replica có đủ gần đây hay không. `lag` trong ngữ cảnh này thiên về **độ cũ của phản hồi**, không phải đo trực tiếp “write cụ thể đã nằm trên bao nhiêu disk” hoặc “replica còn cách primary bao nhiêu entry”.

**Đừng gán ngưỡng 10 giây cho mọi hệ thống một cách máy móc**. Ngưỡng quá nhỏ dễ tạo false alarm trong tình trạng network/CPU jitter; ngưỡng quá lớn để primary cũ tiếp tục nhận ghi lâu hơn trong partition.

### 3.4. Tính mới của ACK không đồng nghĩa offset đã bắt kịp hoàn toàn

Replica có thể gửi ACK mới nhưng replication offset vẫn thấp hơn primary khi truyền dữ liệu bị nghẽn. Ngưỡng `min-replicas-max-lag` đánh giá **độ gần đây của phản hồi**, chứ không yêu cầu mọi replica đang có đúng offset của **lệnh sắp thực thi**.

Nếu ứng dụng cần biết **write do chính connection vừa gửi** đã được replica tiếp nhận hay chưa, cân nhắc `WAIT` sau write thay vì chỉ dựa vào ngưỡng global.

## 4. “Replica tốt” khác gì “Replica kết nối”?

`connected_slaves:2` trong `INFO replication` nói có **hai replica được liệt kê đang kết nối** với primary; nó không tự bảo đảm cả hai đều đã hoàn tất synchronization, ACK còn mới và được tính là đủ điều kiện.

Các trạng thái khác nhau:

| Trạng thái | Có thể được tính là replica tốt không? | Tại sao |
| --- | --- | --- |
| Replica online, ACK mới | Có | Đáp ứng điều kiện tối thiểu |
| Replica ngắt kết nối | Không | Primary không nhận ACK mới |
| Replica vừa kết nối, đang full sync | Chưa chắc | Chưa sẵn sàng/online theo kiểm tra replication |
| Replica online nhưng ACK quá cũ | Không | Vượt `min-replicas-max-lag` |
| Replica ACK mới nhưng offset còn sau primary | Có thể được tính | Ngưỡng không đợi ACK từng write mới |
| Một replica phục vụ read với dữ liệu hơi cũ | Không đủ thông tin | Khả năng phục vụ read và good-replica check là hai khái niệm khác |

### 4.1. Tại sao không dùng `connected_slaves` làm kết luận cuối?

Hãy xem:

```redis
INFO replication
```

Ví dụ đầu ra **minh họa**:

```text
# Replication
role:master
connected_slaves:2
slave0:ip=10.0.0.21,port=6380,state=online,offset=102400,lag=1
slave1:ip=10.0.0.22,port=6381,state=online,offset=99700,lag=12
master_repl_offset:103000
```

Trong ví dụ đã giả định `min-replicas-max-lag 10`:

- `slave0` có `lag=1` giây, có khả năng đáp ứng điều kiện ACK mới.
- `slave1` có `lag=12` giây, **không đáp ứng** ngưỡng 10 giây.
- Dù `connected_slaves=2`, trong tình huống này chỉ có **một** replica đủ điều kiện lag.

Với `min-replicas-to-write 1`, primary có thể tiếp tục nhận ghi; với `min-replicas-to-write 2`, nó sẽ từ chối ghi vì thiếu replica đủ điều kiện.

**Không dùng bảng minh họa làm kết quả test thực tế:** những offset, IP và lag trên là giá trị giả định. Trong production còn phải xem trạng thái link, đồng bộ ban đầu, failover và độ mới của metric.

### 4.2. Thời gian từ ACK cuối và độ lệch offset là hai phép đo khác nhau

- `slaveN:...lag=...` trong phản hồi primary cho biết thời gian kể từ phản hồi ACK gần nhất (giây).
- `master_repl_offset` và `slaveN:...offset=...` giúp xem vị trí replication stream.
- **Chênh lệch offset** là số byte stream, không phải số event nghiệp vụ hoặc số giây trễ.
- ACK đúng hạn nhưng offset tụt xa vẫn có thể cần cảnh báo replication throughput; điều kiện minimum replicas không giải quyết mọi loại lag.

## 5. Cấu hình bằng redis.conf và CONFIG

### 5.1. Cấu hình bền vững trong redis.conf

Trong file cấu hình của Redis instance hoạt động như primary:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

Với Redis do systemd, Docker, Kubernetes hoặc managed service quản lý, nguồn cấu hình thật có thể là ConfigMap, Helm values, command line, service policy hay tham số của nhà cung cấp. **Đừng sửa một file redis.conf không được process sử dụng**, rồi tưởng cấu hình đã thay đổi.

Kiểm tra trên node thực tế:

```redis
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
```

Kết quả kỳ vọng sau khi áp cấu hình ví dụ:

```text
min-replicas-to-write
1
min-replicas-max-lag
10
```

### 5.2. Thay đổi runtime với CONFIG SET

Trong **Redis test được phép quản trị**, có thể chạy:

```redis
CONFIG SET min-replicas-to-write 1
CONFIG SET min-replicas-max-lag 10
```

`CONFIG SET` áp cấu hình tại runtime, **không tự bảo đảm cấu hình vẫn còn sau restart**. Muốn áp lâu dài, sửa nguồn cấu hình do deployment quản lý hoặc dùng `CONFIG REWRITE` khi được phép và phù hợp với hạ tầng.

**Không chạy `CONFIG SET` trên primary production chỉ để làm bài thực hành**: điều chỉnh ngưỡng có thể lập tức làm ứng dụng ngừng ghi, gây lỗi cho nhiều service khác.

### 5.3. Thay đổi theo thứ tự kiểm tra

Một quy trình an toàn hơn:

1. Liệt kê các primary, replica, site/availability zone và hiện trạng Sentinel/Cluster.
2. Đọc `INFO replication` ở từng primary; xác minh số replica online và độ mới ACK.
3. Đo thời gian ACK bình thường, jitter, thời gian full resync và tình trạng network.
4. Chọn `N` và `M` phù hợp mục tiêu dữ liệu và SLA, không chỉ theo số node được cấp phát.
5. Đặt alert trước hoặc đồng thời khi bật ngưỡng.
6. Áp ở môi trường thử nghiệm, chủ động ngắt replica để kiểm tra kết quả.
7. Triển khai theo kế hoạch thay đổi có rollback cấu hình rõ ràng.
8. Xác nhận thông số trên **mọi primary được phép nhận ghi sau failover**.

### 5.4. Tên cấu hình cũ

Trong tài liệu/cấu hình Redis cũ có thể gặp tên `min-slaves-to-write` hoặc `min-slaves-max-lag`. Hướng dẫn hiện tại sử dụng **`min-replicas-to-write`** và **`min-replicas-max-lag`**. Khi nâng cấp, kiểm tra khả năng tương thích của chính phiên bản Redis đang chạy, không trộn tên cũ/mới theo giả định.

## 6. Khi nào primary trả NOREPLICAS?

Nếu điều kiện minimum good replicas không đáp ứng, Redis primary từ chối những lệnh ghi chịu ràng buộc này với lỗi điển hình:

```text
(error) NOREPLICAS Not enough good replicas to write.
```

Đây là **lỗi chủ động bảo vệ an toàn dữ liệu**, không phải lỗi phân tích cú pháp `SET` hoặc lỗi thiếu Redis key.

### 6.1. Ví dụ một replica

Cấu hình:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

Khi replica A kết nối và gửi ACK đều đặn, primary có thể chấp nhận:

```redis
SET demo:replication:order:101 paid
```

Nếu A mất kết nối hoặc không ACK quá lâu, primary sẽ chuyển sang trạng thái không có replica tốt. Sau khoảng thời gian phát hiện điều kiện thiếu:

```redis
SET demo:replication:order:102 paid
```

có thể nhận `NOREPLICAS`. Ghi trên **không được chấp nhận** ở thời điểm đó.

### 6.2. READ vẫn có thể hoạt động

Khi primary từ chối write vì thiếu replica tốt, các lệnh đọc như:

```redis
GET demo:replication:order:101
INFO replication
PING
```

vẫn có thể chạy theo điều kiện và quyền thông thường. **Hệ thống đang suy giảm khả năng ghi, không nhất thiết toàn bộ Redis chết**.

Tuy nhiên, một replica phục vụ read có thể thấy dữ liệu cũ do lag, và các lệnh khác còn có ràng buộc riêng. Không kết luận “đọc mọi thứ luôn ổn” chỉ từ một `PING`.

### 6.3. NOREPLICAS khác READONLY, OOM và MISCONF

| Lỗi/triệu chứng | Ý nghĩa điển hình | Hướng điều tra |
| --- | --- | --- |
| `NOREPLICAS` | Primary không đủ replica tốt theo cấu hình | `INFO replication`, link, lag, N/M |
| `READONLY` | Client gửi ghi tới replica chỉ đọc | Routing/role/client failover |
| `OOM command not allowed` | Cấu hình memory và lệnh ghi | `INFO memory`, `maxmemory` |
| `MISCONF` liên quan RDB | Redis không thể lưu bền như cấu hình yêu cầu | `INFO persistence`, disk/permissions |
| Timeout/connection reset | Không nhận phản hồi trong thời gian chờ | Network, server, trạng thái write **có thể không xác định** |

Vì hướng xử lý khác nhau, Java phải nhận biết mã lỗi thay vì coi mọi exception như “Redis không available”.

## 7. Bảng tình huống N/M và trade-off

Giả sử mọi replica trong ví dụ đã có trạng thái online và những con số lag là **thời điểm đo**.

| Replica A lag | Replica B lag | N | M (giây) | Số good replica | Primary có thể chấp nhận ghi? |
| ---: | ---: | ---: | ---: | ---: | --- |
| 1s | 2s | 1 | 10 | 2 | Có |
| 1s | 12s | 1 | 10 | 1 | Có |
| 1s | 12s | 2 | 10 | 1 | **Không** |
| Mất kết nối | 2s | 1 | 10 | 1 | Có |
| Mất kết nối | 12s | 1 | 10 | 0 | **Không** |
| Mất kết nối | Mất kết nối | 0 | 10 | 0 | Ràng buộc này đã tắt |
| 1s | 2s | 3 | 10 | 2 | **Không** |

**Không diễn giải số good replica thành một phiếu bỏ phiếu consensus.** Đây là phép kiểm tra health/ACK để cho phép ghi, không phải quorum commit của một hệ đồng thuận kiểu Raft.

### 7.1. Chọn N lớn tăng an toàn hay giảm sẵn sàng?

Ví dụ một primary có **hai replica**:

- `N=1`: có thể tiếp tục ghi khi một replica mất; an toàn hơn trường hợp không có replica, nhưng vẫn có rủi ro replication bất đồng bộ.
- `N=2`: yêu cầu cả hai replica tốt; nếu một replica lag, ghi dừng → **write availability thấp hơn**.
- `N=0`: không dùng cơ chế này; primary có thể chấp nhận ghi ngay cả khi mọi replica không phản hồi.

Không có N nào **tối ưu cho mọi workload**. Bài toán là chọn giữa **khả năng ghi liên tục khi một replica gặp sự cố** và **giới hạn rủi ro các ghi chỉ tồn tại trên primary**.

### 7.2. Chọn M nhỏ hay lớn?

- `M` nhỏ: phát hiện replica mất phản hồi sớm hơn; dễ từ chối ghi do network jitter, stop-the-world, CPU overload hoặc thời điểm resync.
- `M` lớn: giảm false alarm do gián đoạn ngắn, nhưng cho primary có thể tiếp tục ghi lâu hơn khi không còn replica phản hồi thực sự.

Ví dụ `M=10` là điểm khởi đầu để học, không phải khuyến nghị thống nhất cho ứng dụng giao dịch tài chính hoặc mọi khu vực mạng.

### 7.3. N nhiều hơn số replica thực tế

Đặt `min-replicas-to-write 3` trên hệ thống tối đa chỉ có hai replica là một cấu hình tự làm primary **không đủ điều kiện nhận ghi** khi ràng buộc hoạt động. Đừng nhầm tham số này với “nếu có ba replica thì dùng ba, còn không thì tự hạ xuống”.

## 8. Dòng thời gian khi mạng bị phân vùng

Giả sử primary P có một replica R, cấu hình `N=1, M=10`:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary P
    participant R as Replica R
    C->>P: SET k v1
    P-->>C: OK
    P->>R: Replication stream
    R-->>P: ACK offset
    Note over P,R: Bắt đầu network partition
    C->>P: SET k v2 (trong cửa sổ ACK còn mới)
    P-->>C: Có thể OK
    Note over P: Qua M giây không có ACK mới
    C->>P: SET k v3
    P-->>C: NOREPLICAS
```

Chú ý:

- Ghi `v2` **có thể được chấp nhận** trước khi ACK bị coi là quá cũ; nếu replica được promote mà không có `v2`, thay đổi này có thể mất.
- Khi `v3` nhận `NOREPLICAS`, write đó bị từ chối trước khi được chấp nhận tại primary theo cơ chế gate.
- Khi mạng hồi phục và có đủ ACK tốt, primary có thể chấp nhận ghi trở lại — **không có nghĩa dữ liệu xung đột giữa các primary đã tự được hòa giải**.
- Nếu Sentinel/Cluster đã chuyển vai trò, application phải cập nhật endpoint chính xác, thay vì tiếp tục ghi vào primary cũ chỉ vì TCP còn kết nối.

### 8.1. Tại sao điều kiện này không chống split-brain tuyệt đối?

Trong tình huống Sentinel quản lý failover, một phần mạng có thể tiếp tục thấy primary cũ, phần khác promote replica mới. Redis không dùng ngưỡng N/M để triển khai một giao thức **consensus cho mỗi write**; primary cũ vẫn có thể trả `OK` trong cửa sổ ACK gần nhất hoặc dưới những điều kiện phân vùng khác.

Khi topology hợp nhất, bản sao lịch sử của primary cũ có thể bị loại để đồng bộ theo primary mới; một số write đã được client nhìn thấy là thành công vẫn mất. Do đó, ngưỡng chỉ **giảm thời gian và phạm vi rủi ro**, không hứa zero data loss.

## 9. WAIT: khác với ngưỡng tối thiểu

Nếu ứng dụng cần đợi **lệnh đã gửi qua cùng connection** được replica xác nhận tới một replication offset cụ thể, Redis có:

```redis
WAIT numreplicas timeout
```

Ví dụ:

```redis
SET demo:replication:payment:101 captured
WAIT 1 1000
```

**Hai lệnh phải được gửi qua cùng một client connection** để WAIT theo dõi đúng các write trước đó của connection. `WAIT 1 1000` yêu cầu chờ tối đa 1.000 millisecond để ít nhất một replica xác nhận replication offset bao gồm các write đó.

### 9.1. Kết quả WAIT

`WAIT` trả một **integer** là số replica đã ACK, kể cả khi timeout:

```text
SET -> OK
WAIT 1 1000 -> 1     # đạt yêu cầu một replica ACK
```

Hoặc:

```text
SET -> OK
WAIT 1 1000 -> 0     # chưa đủ replica ACK trước hạn
```

`WAIT` trả `0` **không chứng minh `SET` đã bị hủy hoặc rollback**. `SET` có thể đã áp dụng trên primary; replica có thể chỉ đang chậm, mất ACK hoặc vẫn chưa được cập nhật.

### 9.2. Ngưỡng global khác WAIT ở chỗ nào?

| Đặc điểm | `min-replicas-to-write` + `max-lag` | `WAIT` |
| --- | --- | --- |
| Cấu hình ở đâu | Primary/server | Client gọi sau các write |
| Phạm vi | Chặn tiếp nhận ghi theo health replica | Chờ ACK offset của **write trước đó trên connection** |
| Đợi từng write trước khi primary phản hồi lệnh ghi? | **Không** | Client chủ động đợi sau write |
| Điều kiện | Số replica online/ACK mới | Số replica đã ACK offset cần thiết |
| Kết quả khi không đạt | Write trả `NOREPLICAS` | `WAIT` trả **số ACK thực tế** sau timeout |
| Có rollback write trước đó khi thiếu replica? | Write bị từ chối theo gate trước khi chấp nhận | **Không** |
| Bảo đảm fsync AOF? | Không | **Không** |
| Mạnh consistency/consensus? | Không | Không |

### 9.3. WAIT không nên đặt trong MULTI hoặc Lua để mong chặn

Khi `WAIT` được gọi trong context không cho phép blocking, như `MULTI` hoặc Lua/Function, Redis không đợi như một lời gọi bình thường; nó trả ngay số ACK đã có theo ngữ nghĩa tương ứng (từ Redis 7.0 áp dụng rộng cho non-blocking contexts).

Thay vì:

```redis
MULTI
SET demo:k v
WAIT 1 1000
EXEC
```

và tưởng toàn bộ transaction chờ ACK ở bên trong, hãy thực hiện `WAIT` **sau `EXEC` trên cùng connection**, kiểm tra cả từng kết quả `EXEC` và kết quả số lượng replica của `WAIT`.

### 9.4. WAIT timeout cũng là trạng thái nghiệp vụ khó

Giả sử ứng dụng yêu cầu đạt 2 replica:

```redis
SET demo:replication:task:41 done
WAIT 2 2000
```

Nếu `WAIT` trả `1`, write có thể đang tồn tại trên primary và một replica. Ứng dụng nên ghi nhận **chưa đạt mức replication acknowledgment mong muốn**, chứ không tự gửi `SET`/`INCR` lại như thể write ban đầu chưa chạy.

Đặc biệt với `INCR`, `LPUSH`, `XADD` hoặc thao tác trừ điểm, retry mù có thể gây tác động trùng. Cần operation ID, idempotency hoặc đối soát với nguồn dữ liệu chuẩn.

## 10. WAITAOF: chờ ghi bền vào AOF, không chỉ ACK replication

Từ Redis **7.2**, có thể dùng `WAITAOF` để chờ những write trên connection hiện tại được **fsync vào AOF** trên Redis local và/hoặc một số replica:

```redis
WAITAOF numlocal numreplicas timeout
```

Các tham số:

| Tham số | Miền/đơn vị | Ý nghĩa |
| --- | --- | --- |
| `numlocal` | `0` hoặc `1` | Có cần local Redis fsync những write trước đó vào AOF? |
| `numreplicas` | Số nguyên không âm | Số replica cần xác nhận fsync AOF |
| `timeout` | Millisecond | Thời gian chờ tối đa; `0` có nghĩa chờ không giới hạn |

Ví dụ chỉ có mục tiêu fsync trên primary đã bật AOF:

```redis
SET demo:replication:aof:101 v1
WAITAOF 1 0 2000
```

Phản hồi `WAITAOF` có dạng **mảng hai số**, ví dụ:

```text
1) (integer) 1   # local Redis da fsync
2) (integer) 0   # so replica da fsync
```

Muốn đồng thời yêu cầu AOF trên primary và **một** replica:

```redis
SET demo:replication:aof:102 v2
WAITAOF 1 1 2000
```

Đối với yêu cầu này, response `[1,1]` mới cho thấy cả hai mức đều đã đạt; response `[1,0]` cho biết local đã fsync nhưng chưa đạt yêu cầu một replica trong khoảng chờ.

### 10.1. Điều kiện sử dụng

- `WAITAOF` chỉ khả dụng trên phiên bản Redis hỗ trợ, từ Redis 7.2.0.
- Không gọi trên một replica với kỳ vọng nó hoạt động như primary.
- `numlocal=1` yêu cầu local Redis **đã bật AOF**, nếu không Redis từ chối.
- Cần dùng **cùng connection** của các write cần được đợi, tương tự `WAIT`.
- Khi gọi từ context không cho blocking như `MULTI`/script, Redis không đợi như lời gọi bình thường.
- Dù đáp ứng mục tiêu, `WAITAOF` **không tạo một hệ đồng thuận mạnh** và không loại bỏ mọi dạng dữ liệu mất sau failover.

### 10.2. So sánh ba tầng bảo vệ

| Công cụ | Điều gì được kiểm tra/chờ? | Có tự rollback nếu thiếu? | Giới hạn |
| --- | --- | --- | --- |
| `min-replicas-to-write` + `max-lag` | Replica tốt đủ số lượng **trước khi chấp nhận write** | Write bị từ chối khi gate không đạt | Không chờ ACK offset cho write mới |
| `WAIT` | Replica đã ACK offset chứa write trước đó của connection | Không | ACK không có nghĩa fsync vào AOF |
| `WAITAOF` | Local/replica đã xác nhận fsync write trước đó vào AOF | Không | Chưa đủ bảo đảm consensus/zero-loss failover |

**Lưu ý độ trễ:** `WAITAOF` có thể chờ đĩa và replica, nên cần đo P95/P99 của workload nếu áp cho mọi write. Đừng đặt `timeout=0` trong đường API có SLA thời gian ngắn rồi chờ vô hạn khi replica offline.

### 10.3. Không nhầm WAITAOF với BGSAVE

`WAITAOF` liên quan **fsync AOF**; nó không tự tạo RDB snapshot bằng `BGSAVE`. Cũng không phải `WAIT` “được viết bằng tên dài hơn”. Nếu ứng dụng chỉ dùng RDB và không bật AOF, yêu cầu local fsync qua `WAITAOF 1 ...` không phù hợp.

## 11. Sentinel: hạn chế primary bị cô lập tiếp tục nhận ghi

Redis Sentinel phát hiện sự cố, giám sát primary và tổ chức failover theo chính sách/quorum Sentinel. **Quorum Sentinel** là quyết định về trạng thái/failover; nó **khác** con số `min-replicas-to-write` là điều kiện một Redis primary sử dụng khi chấp nhận ghi.

Ví dụ topology:

```mermaid
flowchart TB
    A["Ứng dụng Java"] --> P["Primary P"]
    P --> R1["Replica R1"]
    P --> R2["Replica R2"]
    S1["Sentinel S1"] -.-> P
    S2["Sentinel S2"] -.-> P
    S3["Sentinel S3"] -.-> P
    S1 -.-> R1
    S2 -.-> R2
```

### 11.1. Partition khiến hai phía nhìn hệ thống khác nhau

Giả sử phần mạng A chứa primary cũ P và một số client, phần mạng B chứa Sentinels và replica có thể được promote. Một thời gian ngắn:

- Client ở A vẫn gửi write tới P.
- Sentinels ở B có thể thúc đẩy failover sang R1.
- P chưa biết chuyện đổi vai trò, vẫn có thể trả `OK` khi điều kiện write gate còn đạt.
- Khi mạng nối lại, P thường phải theo primary mới và các cập nhật chỉ có ở P có thể bị loại.

`min-replicas-to-write 1` và `min-replicas-max-lag 10` giúp P **ngừng nhận ghi** sau khi ACK replica cũ trở nên quá hạn, giảm nguy cơ viết vào một primary bị cô lập lâu dài.

### 11.2. Vì sao chỉ là mitigation?

Ngưỡng N/M không giải quyết:

- Cửa sổ trước khi mất ACK được phát hiện.
- Đường truyền không đối xứng hoặc topology phức tạp.
- Một replica vẫn ACK primary cũ, trong khi một nhóm khác promote primary mới.
- Những write đã được xác nhận trước đó nhưng chưa tới replica được chọn.
- Client không khám phá kịp primary mới sau failover.

Vì vậy, đừng mô tả hệ Redis + Sentinel là một database mạnh theo quorum commit chỉ vì có `min-replicas-to-write` và một số Sentinel.

### 11.3. Sau failover, phải xem ngưỡng trên primary **mới**

Khi replica được promote, nó trở thành primary nhận ghi. Người vận hành phải xác minh:

```redis
INFO replication
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
```

Hãy kiểm tra các tham số được cấu hình **nhất quán trên những node có thể thành primary**, không chỉ trên node đang làm primary lúc triển khai. Một giá trị N quá lớn trên primary mới có thể khiến cả cụm **không ghi được ngay sau failover**, khi những replica khác còn đang theo primary cũ hoặc full resync.

## 12. Redis Cluster: ngưỡng áp dụng theo primary/shard

Redis Cluster phân phối các key theo **hash slot** giữa nhiều primary. Mỗi primary có thể có các replica riêng.

```mermaid
flowchart TB
    C["Cluster client"] -->|"hash slot nhóm A"| P1["Primary P1"]
    C -->|"hash slot nhóm B"| P2["Primary P2"]
    P1 --> R1["Replica P1-R1"]
    P2 --> R2["Replica P2-R1"]
```

Nếu P1 có `min-replicas-to-write 1` nhưng R1 không còn ACK, P1 có thể từ chối ghi tới các key thuộc slot của P1. Trong lúc đó P2 vẫn có thể nhận ghi bình thường nếu replica của P2 đủ điều kiện.

### 12.1. Không có một “N tốt” toàn cluster

- Mỗi primary đánh giá các replica **thuộc replication topology của chính mình**.
- `min-replicas-to-write 1` trên P1 không có nghĩa P1 được tính một replica thuộc P2.
- `INFO replication` phải được đọc ở **node đang nắm vai trò primary của slot liên quan**.
- Client cluster-aware có thể route và retry topology, nhưng không thể biến replica P2 thành bản sao của dữ liệu slot P1.

### 12.2. Sau promote/reshard phải kiểm tra lại

Khi Cluster chuyển primary hoặc replica đồng bộ dữ liệu, số replica good có thể thay đổi trong một khoảng thời gian. Nếu đặt N bằng đúng số replica lý thuyết và không có dự phòng khi một node đang sync, có thể dẫn tới từ chối ghi rộng hơn dự kiến.

Phải kết hợp:

- Giới hạn data-loss chấp nhận được.
- Số replica mỗi shard và failure domain.
- Khả năng chịu một/từ hai replica mất.
- Thời gian full sync, partial sync, replication backlog.
- Cấu hình trên những node có thể được promote.
- Giám sát `NOREPLICAS` theo shard, không chỉ theo một endpoint.

### 12.3. WAIT trong Redis Cluster cần đúng connection tới đúng primary

`WAIT` theo dõi các write trước đó **trên cùng connection**. Với Cluster, nếu một API Java gửi write qua client cluster wrapper rồi gọi `WAIT` trên một connection khác hoặc một primary khác, lời gọi đó **không mặc nhiên đợi write vừa rồi**.

Một số Redis Java client không hỗ trợ `WAIT` hoặc `WAITAOF` qua API cluster-level vì không có một replication offset duy nhất cho toàn cluster. Cần kiểm tra thư viện đã dùng và cách truy cập **connection/node sở hữu write**; không xây một abstraction “WAIT cho toàn cluster” không có cơ sở kỹ thuật.

## 13. Những kiểu lag khác nhau phải đo riêng

Từ “lag” có thể chỉ nhiều thứ:

| Tên thực hành | Đo bằng | Ý nghĩa |
| --- | --- | --- |
| ACK recency / `slaveN lag` | Giây kể từ ACK replica gần nhất trong `INFO replication` trên primary | Dùng trực tiếp để đánh giá ngưỡng `max-lag` |
| Offset gap | `master_repl_offset - slaveN.offset` trên cùng lịch sử replication | Số byte stream chưa bắt kịp; không phải số giây |
| Client-observed read staleness | Đọc key/version qua primary và replica | Dữ liệu replica còn cũ tới đâu theo nghiệp vụ |
| Network RTT | Ping/telemetry network | Thời gian vận chuyển packet, không bằng ACK recency |
| Full sync duration | Metrics/log replication | Thời gian cần nạp snapshot ban đầu |
| AOF fsync lag | Metrics persistence/WAITAOF | Write đã bền xuống đĩa tới đâu |

### 13.1. Replica ACK mỗi giây không có nghĩa N/M chạy theo millisecond

Redis replica gửi các phản hồi ACK theo nhịp định kỳ, và primary đánh giá ngưỡng theo thời gian. Hệ thống thật có scheduling, network jitter và các vòng kiểm tra nội bộ.

**Không viết test** “ngắt replica đúng lúc T=0, đến chính xác T=10.000 ms thì câu ghi đầu tiên phải NOREPLICAS”. Hãy đo thời điểm chuyển trạng thái trong một khoảng chấp nhận và kiểm tra trạng thái thật thay vì trói test vào millisecond.

### 13.2. Replica gửi ACK mới nhưng phía sau nhiều megabyte

Giả sử:

```text
Primary master_repl_offset:       8,000,000
Replica A offset:                 7,100,000
Replica A lag:                    1 sec
```

Replica vẫn ACK gần đây nhưng offset thấp hơn 900.000 byte. Ngưỡng `min-replicas-max-lag 10` không yêu cầu offset bằng primary. Nếu liên tục thấy offset gap tăng, phải điều tra băng thông network, CPU, disk/I/O, write throughput và backlog.

`WAIT` có thể giúp xác minh một write cụ thể đã tới bao nhiêu replica, nhưng vẫn không tạo strong consistency sau failover.

## 14. Java Jedis: ghi và đợi ACK trên cùng connection

Ví dụ dùng API `Jedis.waitReplicas(int replicas, long timeout)` được hỗ trợ trong nhiều phiên bản Jedis. Vì `WAIT` dựa trên **replication offset của connection**, chương trình giữ cùng một đối tượng `Jedis` để gửi `SET` rồi đợi.

```java
import redis.clients.jedis.Jedis;

public final class ReplicationWaitExample {
    public static void main(String[] args) {
        String key = "demo:replication:java:order:101";

        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // Phải đang kết nối trực tiếp tới primary tương ứng.
            String result = jedis.set(key, "paid");
            if (!"OK".equals(result)) {
                throw new IllegalStateException("Unexpected SET result");
            }

            // Redis WAIT 1 1500: cùng connection vừa thực hiện SET.
            long acknowledged = jedis.waitReplicas(1, 1500L);
            if (acknowledged < 1L) {
                // SET có thể ĐÃ THỰC THI. Không tự SET/INCR lần nữa.
                throw new IllegalStateException(
                    "Write accepted; replica ACK target not reached");
            }

            System.out.println(
                "SET accepted; acknowledged replicas=" + acknowledged);
        }
    }
}
```

Điểm cần rút ra:

- `SET` chạy trên primary; `WAIT` là **bước kiểm tra riêng sau write**.
- Nếu `SET` trả `NOREPLICAS`, Java nhận lỗi trước khi gọi `WAIT` trong luồng này.
- Nếu `WAIT` trả nhỏ hơn mục tiêu, điều đó **không rollback `SET`**.
- Nếu xảy ra timeout/mất mạng trong `SET` hoặc `WAIT`, kết quả thực thi write có thể **chưa xác định từ góc nhìn ứng dụng**.
- Không dùng lại một connection đang bị luồng khác gửi lệnh chen vào giữa; nên cấp connection riêng cho logical operation cần kết nối liên tục.

Ví dụ sử dụng kết nối localhost không xác thực chỉ để học. Production cần URL/host theo discovery Sentinel/Cluster, TLS, authentication, timeout, pool, retry policy và giám sát. Kiểm tra API Jedis version của dự án trước khi sử dụng.

### 14.1. Xử lý NOREPLICAS tách khỏi lỗi chưa xác định

Một phương án cơ bản:

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.exceptions.JedisDataException;

public final class SafeWriteGateExample {

    public static enum WriteOutcome {
        ACCEPTED,
        REJECTED_INSUFFICIENT_REPLICAS
    }

    public WriteOutcome updateState(String key, String value) {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            jedis.set(key, value);
            return WriteOutcome.ACCEPTED;
        } catch (JedisDataException e) {
            // Chỉ phân loại lỗi chặn ghi được Redis trả rõ ràng.
            String message = e.getMessage();
            if (message != null && message.startsWith("NOREPLICAS")) {
                return WriteOutcome.REJECTED_INSUFFICIENT_REPLICAS;
            }
            throw e;
        }
    }
}
```

Đây là một ví dụ đơn giản về **phân loại lỗi Redis server đã trả**, không phải implementation failover/retry hoàn chỉnh. Một library/proxy có thể bọc thông báo lỗi khác nhau; production cần dùng mã lỗi/exception taxonomy của client đã chọn, thay vì parse bất kỳ text exception nào không rõ nguồn gốc.

Đặc biệt:

- `NOREPLICAS`: Redis **đã trả lỗi write gate**, ứng dụng biết lời gọi đó không được chấp nhận theo quy tắc gate.
- **Mất response/timeout**: không thể kết luận write chưa chạy; không đưa loại lỗi này vào `REJECTED_INSUFFICIENT_REPLICAS`.
- Nếu business API trả HTTP `503 Service Unavailable` vì không đủ replica, client cần retry có kiểm soát và request ID với các thao tác không idempotent.
- Không tự đổi cấu hình Redis trong exception handler để “tăng tỷ lệ thành công”.

### 14.2. Vì sao không dùng connection pool tùy tiện khi WAIT?

Sai về ý tưởng:

```text
connection A: SET k v
connection A được trả về pool
connection B: WAIT 1 1500
```

`WAIT` ở B không nhất thiết theo dõi replication offset từ `SET` tại A, vì Redis gắn thông tin write theo connection.

Lựa chọn đúng: mượn một connection riêng, gửi write, gửi WAIT/WAITAOF, kiểm tra kết quả rồi mới trả connection về pool. Với client managed Cluster, kiểm tra API có bảo đảm cùng node/connection hay không.

### 14.3. Java nên hiểu kết quả ACK như một mức chất lượng, không phải một lệnh retry

Một kết quả cấp ứng dụng có thể phân biệt:

```text
WRITE_REJECTED_NOREPLICAS
WRITE_APPLIED_ACK_TARGET_REACHED
WRITE_APPLIED_ACK_TARGET_NOT_REACHED
WRITE_OUTCOME_UNKNOWN_TRANSPORT
```

Trong hệ thống cần chắc chắn, operation ID và ledger có thể cần ghi ở nguồn bền vững để đối soát; không nên suy từ một kết quả timeout mà sinh ngay một write mới có side effect.

## 15. Khi cần tính sẵn sàng hơn tính an toàn replication

Không phải mọi dữ liệu Redis đều cần chính sách giống nhau:

| Dữ liệu | Khi mất replica, nên ưu tiên điều gì? | Gợi ý |
| --- | --- | --- |
| Cache có thể xây lại | Write availability/latency | Có thể không bật minimum replicas, nếu mất cache không gây sai dữ liệu |
| Session/giỏ hàng có thể phục hồi một phần | Tùy SLA và rủi ro người dùng | Đánh giá N/M, persistence và luồng re-login/recover |
| Bộ đếm analytics không nghiêm ngặt | Chấp nhận một lượng dữ liệu mất | Đo chi phí dừng ghi so với mất event |
| Quota/điểm ảnh hưởng nghiệp vụ | Cần độ an toàn cao hơn | N/M, WAIT hoặc ledger và idempotency |
| Thanh toán/hóa đơn cần chính xác | Không dùng Redis replication một mình làm bằng chứng thanh toán | Database giao dịch và ledger bền vững |

Ngưỡng N/M là một công cụ an toàn dữ liệu, nhưng sẽ chuyển một phần rủi ro **data loss** thành **write unavailability**. Lựa chọn phải dựa vào SLO/RPO nghiệp vụ, không chỉ tên cấu hình nghe có vẻ bảo mật hơn.

### 15.1. Kiểu phản ứng API phù hợp

Khi backend gặp `NOREPLICAS`:

- Ghi log lỗi có correlation ID, Redis shard, số replica tốt và tình trạng lag.
- Trả trạng thái dịch vụ tạm thời không thể ghi; không tạo phản hồi thành công giả.
- Không âm thầm ghi sang replica đang read-only hoặc sang một primary khác không sở hữu key.
- Với event được phép ghi lại sau, sử dụng queue/outbox bền vững có khả năng retry theo thứ tự/ID.
- Chỉ bật cơ chế **degraded mode** nếu được thiết kế, chẳng hạn cache invalidation có thể bỏ qua hoặc dùng nguồn dữ liệu chính.

Một ứng dụng có thể tiếp tục phục vụ read trong lúc Redis write gate chặn, nhưng phải hiển thị đúng trạng thái nghiệp vụ và không cho người dùng nghĩ rằng thay đổi đã được lưu.

### 15.2. Có nên hạ N khi sự cố?

Giảm `min-replicas-to-write` hoặc tắt bằng `0` có thể **khôi phục khả năng nhận ghi**, nhưng cũng có thể chấp nhận những write không có bản sao cập nhật. Việc này chỉ hợp lý nếu đội trực sự cố hiểu rõ:

1. Dữ liệu nào bị ảnh hưởng và RPO được phép.
2. Primary có persistence độc lập đang hoạt động không.
3. Sentinel/Cluster có khả năng failover sang một replica cũ hơn không.
4. Có bao nhiêu bản sao đang mất và khi nào có thể phục hồi.
5. Có cơ chế backup/outbox/replay từ nguồn sự thật khác không.

Không tự động hạ ngưỡng trong cron/job khi nhận `NOREPLICAS`. Nếu hệ thống được yêu cầu **không mất transaction**, việc chặn write có thể là trạng thái an toàn hơn.

## 16. Các metric cần giám sát trên primary và replica

Chỉ thiết lập `min-replicas-to-write` mà không có metric/alert sẽ khiến ứng dụng bị `NOREPLICAS` mà đội vận hành khó xác định nguyên nhân.

### 16.1. Trên primary

```redis
INFO replication
INFO stats
INFO memory
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
```

Các giá trị đáng quan sát:

| Metric | Dùng để làm gì? | Lưu ý |
| --- | --- | --- |
| `role` | Xác minh endpoint thực sự là primary | Vai trò có thể đổi sau failover |
| `connected_slaves` | Số replica đang được liệt kê | **Không bằng good replica count trong mọi tình huống** |
| `slaveN.state` | Online, đang đồng bộ hay trạng thái khác | Chưa online có thể chưa được tính |
| `slaveN.lag` | Độ cũ của ACK, tính bằng giây | So sánh với `min-replicas-max-lag` |
| `slaveN.offset` | Offset stream replica đã ACK | So với `master_repl_offset` |
| `master_repl_offset` | Offset hiện tại trên primary | Không phải timestamp |
| `repl_backlog_size` | Kích thước backlog replication được cấu hình | Quan trọng với partial resync |
| `sync_full` / `sync_partial_ok` / `sync_partial_err` | Tần suất full/partial sync theo phiên bản | Full sync nhiều lần có thể gây lag |
| `min-replicas-to-write` | N của write gate | Có thể khác giữa các node |
| `min-replicas-max-lag` | M của write gate (giây) | Không phải ms |
| `NOREPLICAS` rate ở ứng dụng | Mức độ ghi bị từ chối | Redis không nhất thiết có counter riêng cho mọi kiểu lỗi |

### 16.2. Trên replica

```redis
INFO replication
ROLE
```

Một số trường hay gặp trên replica:

```text
role:slave
master_host:10.0.0.10
master_port:6379
master_link_status:up
master_last_io_seconds_ago:1
master_sync_in_progress:0
slave_repl_offset:...
slave_read_repl_offset:...
```

Tên `slave` có thể vẫn xuất hiện trong trường giao thức/metric vì tương thích lịch sử, dù tài liệu hiện nay dùng từ **replica**. Đừng tự đổi tên field `role:slave` thành `role:replica` trong parser mà chưa xem output của phiên bản cụ thể.

Trong quá trình điều tra:

- `master_link_status:down`: replica không duy trì được liên kết với primary.
- `master_sync_in_progress:1`: replica đang đồng bộ dataset từ primary.
- `master_last_io_seconds_ago` cao: có thể liên quan kết nối/traffic.
- Chênh lệch offset lớn hoặc tăng liên tục: replication không theo kịp.

Một replica báo link `up` **không khẳng định primary đang chấp nhận ghi**: N có thể lớn hơn số replica hiện có hoặc có replica khác đang lag.

### 16.3. Alert sớm trước khi NOREPLICAS

Ví dụ một primary có hai replica, N=2, M=10:

```text
Warning:
  replica A lag tiệm cận 7 giây
  hoặc replica B mất link

Critical:
  số replica good < 2
  hoặc ứng dụng bắt đầu nhận NOREPLICAS

Incident:
  primary không ghi được trong thời gian vượt SLO
  hoặc failover và mất dữ liệu đã xác nhận
```

Ngưỡng cảnh báo `7 giây` trong ví dụ chỉ để minh họa mức cảnh báo **trước** M=10, không phải mặc định Redis. Các hệ có M nhỏ hoặc jitter lớn cần chọn cảnh báo theo đặc điểm riêng.

### 16.4. Đừng xem điểm đo một giây là chân lý lâu dài

`INFO replication` thể hiện trạng thái ở thời điểm nhận lệnh. Giữa hai lần scrape, replica có thể kết nối/ngắt kết nối hoặc ACK bị trễ.

Nên lưu chuỗi thời gian, tối thiểu gồm N/M, `lag` từng replica, offset gap, số lỗi `NOREPLICAS` và thời điểm failover. Một snapshot đơn lẻ khó xác định nguyên nhân gốc của một lỗi ghi xuất hiện 30 giây trước.

## 17. Runbook khi hệ thống trả NOREPLICAS

Một quy trình xử lý sự cố có thể chia thành bảy bước.

### Bước 1 — Phân biệt lỗi phản hồi và lỗi mạng

Lấy log ứng dụng:

```text
requestId = req-3005
operation = reserveInventory
redisError = NOREPLICAS Not enough good replicas to write.
redisNode = redis-primary-A
```

Nếu có thông báo `NOREPLICAS` từ Redis, đây là **phản hồi lỗi có cấu trúc**. Nếu chỉ có timeout, không phân loại thành `NOREPLICAS` và không kết luận write chưa chạy.

### Bước 2 — Xác minh role và cấu hình

Trên node mà application gửi ghi:

```redis
INFO replication
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
```

Xem:

- Có phải primary hiện tại của key/shard?
- N/M là giá trị được mong đợi hay bị drift?
- Có bao nhiêu replica online? ACK của từng replica gần đây không?

### Bước 3 — Kiểm tra replica mất hoặc lag

Với từng replica:

```redis
INFO replication
ROLE
```

Xem kết nối primary, tình trạng resync, CPU, memory, disk, network, replication backlog và log lỗi xác thực/ACL. Một replica không thể kết nối primary do mật khẩu `masterauth` sai cũng có thể dẫn tới mất replica tốt.

### Bước 4 — Xác định có failover/partition không

Với Sentinel, xem sự kiện phát hiện lỗi, promote, thay đổi primary và trạng thái các Sentinels. Với Redis Cluster, xem topology slot/role trên các node bằng công cụ quản trị phù hợp, không tự promote node bằng `REPLICAOF NO ONE` khi hệ thống đang được orchestrator quản lý.

### Bước 5 — Khôi phục replica hoặc mạng trước

Ưu tiên sửa:

- Replica process đã chết, đang OOM hoặc không khởi động.
- Network/firewall/security group giữa primary và replica.
- Dung lượng đĩa/IOPS làm replica chậm.
- Quyền ACL/mật khẩu replication.
- DNS/NAT/địa chỉ announce khiến replica nối sai endpoint.
- Full resync kéo dài do dataset lớn hoặc backlog quá nhỏ.

Đợi replica quay lại trạng thái online và ACK đủ mới để trở thành good replica, chứ không chỉ thấy TCP port mở.

### Bước 6 — Đánh giá có cần degraded-write mode không

Nếu khôi phục replica cần nhiều thời gian và nghiệp vụ không thể chờ, đội chịu trách nhiệm có thể **phê duyệt có điều kiện** việc giảm N trên các primary liên quan.

Trước khi làm phải ghi rõ:

1. Rủi ro dữ liệu mất khi primary chết hoặc khi failover.
2. Thời gian áp dụng ngoại lệ và thời điểm khôi phục ngưỡng.
3. Loại dữ liệu nào bị ảnh hưởng.
4. Hệ thống backup/ledger/outbox có đủ để tái lập thay đổi không.
5. Ai phê duyệt và ai chịu trách nhiệm đối soát sau sự cố.

### Bước 7 — Kiểm chứng và khôi phục chuẩn

Sau khi các replica hoạt động trở lại:

- Đọc `INFO replication`, xác minh good replicas đủ N.
- Thử một write **không có tác động nghiệp vụ** trên key test được phép, cùng một flow Java thực.
- Kiểm tra replica bắt kịp offset; nếu cần dùng `WAIT` hoặc `WAITAOF` theo SLA.
- Xác nhận ứng dụng ngừng nhận `NOREPLICAS`.
- Đối soát những request đã thất bại/chưa rõ kết quả.
- Nếu đã tạm hạ N, **khôi phục giá trị mục tiêu và xác minh lại cấu hình trên mọi primary**.

## 18. Phòng thí nghiệm: cấu hình hai replica và kiểm tra write gate

Các bước bên dưới chỉ dành cho **Redis test cô lập**; các thao tác ngắt replica, thay `CONFIG` hoặc tạo partition **không được thực hiện trực tiếp trên production**.

Giả định có:

```text
Primary test P: port 6379
Replica test R1: port 6380
Replica test R2: port 6381
```

Replica đã được cấu hình theo P bằng công cụ bootstrap/test. Nếu cần tạo topology tạm ở môi trường được phép, lệnh thiết lập quan hệ replica thường là:

```redis
REPLICAOF 127.0.0.1 6379
```

Lệnh này **phải chạy trên replica thử nghiệm**, không chạy trên primary production. Sau khi thay upstream, replica có thể đồng bộ lại dữ liệu và thay thế dataset cũ; tránh chạy trên instance có dữ liệu cần giữ.

### 18.1. Đọc trạng thái ban đầu

Trên P:

```redis
INFO replication
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
```

Đảm bảo `connected_slaves` cho thấy R1/R2 và các dòng `slave0`/`slave1` có `state=online`, ACK lag đủ nhỏ. Nếu replica đang full sync, đợi nó online trước khi kỳ vọng ghi được.

### 18.2. Cấu hình N=2, M=10

Trên **P thử nghiệm**:

```redis
CONFIG SET min-replicas-to-write 2
CONFIG SET min-replicas-max-lag 10
```

Ghi key demo:

```redis
SET demo:replication:lab:1 alive
```

Khi R1 và R2 đều good, lệnh được chấp nhận.

### 18.3. Ngắt một replica

Trong môi trường test, dùng cơ chế điều phối (Docker Compose/test harness hoặc service manager) để **tạm dừng R2** hoặc mô phỏng lỗi mạng giữa P và R2. Không yêu cầu chạy lệnh phá mạng trên host production.

Sau khi trạng thái replica không còn đạt ngưỡng và P cập nhật tình trạng:

```redis
INFO replication
SET demo:replication:lab:2 should-be-rejected
```

Kỳ vọng sau khi điều kiện thiếu được phát hiện: câu lệnh `SET` bị từ chối với `NOREPLICAS` vì N=2 nhưng chỉ còn một replica tốt.

**Lưu ý thời gian:** không nhất thiết nhận lỗi ngay trong cùng millisecond R2 bị ngắt. Primary cần nhận ra ACK không còn hợp lệ theo M và chu kỳ kiểm tra nội bộ.

### 18.4. Đổi N=1 trên Redis test

Trong môi trường thử nghiệm đã được phép:

```redis
CONFIG SET min-replicas-to-write 1
SET demo:replication:lab:3 accepted-with-one-good-replica
```

Nếu R1 còn online/ACK mới, write có thể được chấp nhận. Đây là bằng chứng rõ trade-off: giảm N cho phép ghi khi có ít replica hơn, nhưng giảm độ dự phòng.

### 18.5. Ngắt cả hai replica

Nếu R1 cũng ngừng ACK, sau khi primary cập nhật tình trạng:

```redis
SET demo:replication:lab:4 should-be-rejected
GET demo:replication:lab:1
```

`SET` sẽ bị từ chối khi N=1 không còn good replica. `GET` có thể tiếp tục trả dữ liệu cũ đã ghi trên primary.

### 18.6. Khôi phục kết nối và kiểm tra resume

Khởi động lại các replica test, chờ sync hoàn tất. Khi đủ replica good, Redis sẽ có thể chấp nhận ghi theo ngưỡng đã cấu hình.

```redis
INFO replication
SET demo:replication:lab:5 recovered
```

Không cần restart primary chỉ để write gate đánh giá lại sau khi replica tốt quay lại.

### 18.7. Thử WAIT trên cùng connection

Trong `redis-cli` **tương tác, giữ một connection** đến P:

```redis
SET demo:replication:lab:6 version-2
WAIT 1 2000
```

Kiểm tra số ACK trả về. Nếu muốn đợi hai replica:

```redis
WAIT 2 2000
```

Nếu chỉ có một replica sẵn sàng, lệnh sau có thể trả `1` sau timeout, không tự hoàn tác `SET`.

### 18.8. Phục hồi cấu hình sau bài lab

Ghi lại N/M ban đầu trước khi test và **khôi phục đúng giá trị** khi kết thúc. Không mặc định giá trị chuẩn của mọi Redis test là `0`/`10`: môi trường cụ thể có thể được cấu hình khác. Nếu có management tool áp cấu hình, khôi phục qua đúng nguồn được quản lý để tránh drift.

## 19. Kịch bản xử lý lỗi đồng thời ở tầng ứng dụng

### 19.1. Hai worker cùng cập nhật tồn kho

Giả sử stock=2, hai worker dùng lệnh:

```redis
DECR inventory:sku-1
```

`DECR` là một lệnh nguyên tử với dữ liệu phù hợp, nhưng nếu primary chặn write do `NOREPLICAS`, **bản thân thao tác decrement bị từ chối** và không tự xếp vào một hàng đợi chờ replica phục hồi.

Nếu worker A nhận `NOREPLICAS` còn B nhận `OK` trong thời điểm state chuyển tiếp, kết quả phụ thuộc **thời điểm** mỗi write tới primary. Ứng dụng phải căn cứ phản hồi thực tế, không phán đoán cả hai cùng thành công/thất bại vì gọi gần nhau.

Ngoài ra, `DECR` tự thân không ngăn số âm. Nếu nghiệp vụ yêu cầu stock không âm, vẫn phải có check-and-update nguyên tử riêng, ví dụ Lua/Function được thiết kế đúng, độc lập với write gate.

### 19.2. NOREPLICAS không phải write queue

Redis không tự cất những lệnh ghi bị từ chối `NOREPLICAS` để phát lại khi replica tốt. Vì vậy ứng dụng không được:

```text
SET order:1 paid  -> NOREPLICAS
return HTTP 200 "payment saved"
```

Thay vào đó:

- Trả lỗi tạm thời chính xác nếu request chưa được chấp nhận.
- Nếu nghiệp vụ buộc phải giữ yêu cầu, ghi nó vào nguồn/queue **bền vững và đáng tin** rồi xử lý lại khi Redis sẵn sàng.
- Đảm bảo việc xử lý lại có operation ID tránh lặp.
- Không dùng một in-memory retry queue không durable rồi khẳng định chắc chắn không mất event.

### 19.3. Lỗi NOREPLICAS trong transaction/Lua

Lệnh quản trị gate có thể tác động đến những context ghi như transaction và scripting; cách Redis kiểm tra flag lệnh, trạng thái transaction và lỗi có thể khác nhau theo loại thao tác/phiên bản. Không xây kiến trúc với giả định:

```text
MULTI đã QUEUED -> mọi ghi chắc chắn sẽ được thực thi
Lua đã bắt đầu -> mọi ghi chắc chắn bypass min-replicas
```

Đối với nghiệp vụ nhiều bước, hãy thử đúng lệnh và phiên bản Redis trong môi trường test, kiểm tra kết quả `EXEC`/callback và phân biệt lỗi trước thực thi với lỗi runtime. Đồng thời nhớ **Redis transaction và Lua không có rollback tự động khi đã có ghi thành công rồi một lệnh khác lỗi**.

### 19.4. Retry có điều kiện

| Tình huống | Có thể retry như thế nào? |
| --- | --- |
| Nhận `NOREPLICAS` rõ ràng | Chờ replica tốt/phê duyệt degraded mode; retry có giới hạn và hiểu request đã bị từ chối |
| `WAIT` trả ít hơn mục tiêu | Không lặp write chỉ vì thiếu ACK; theo dõi trạng thái write đã áp dụng |
| Timeout sau khi gửi `INCR` | Trạng thái chưa xác định; kiểm tra qua operation ID/ledger |
| Thất bại do routing sang replica read-only | Khám phá primary hiện tại và retry theo client policy |
| Failover đang diễn ra | Re-discover topology, xác minh kết quả và áp idempotency |
| API trả success nhưng persistence chưa bền | Dùng `WAIT`/`WAITAOF` hoặc nguồn bền vững phù hợp, không coi success là consensus |

## 20. Bài toán lựa chọn N/M theo yêu cầu sản phẩm

Giả sử có ba loại hệ thống:

**Hệ A — cache hot keys**: dataset có thể xây lại từ PostgreSQL, mất một phần cache khi failover chấp nhận được. Hệ này có thể ưu tiên write availability, không bật ngưỡng N quá cao.

**Hệ B — session có ảnh hưởng trải nghiệm**: mất session sẽ buộc đăng nhập lại, có chi phí hỗ trợ người dùng. Hệ này có thể chọn N=1 và theo dõi lag để giảm rủi ro mất session.

**Hệ C — trừ hạn mức nghiệp vụ**: thao tác cần audit, không được trừ hai lần khi retry, phải đối soát. Hệ này không nên dựa chỉ vào `min-replicas-to-write`; cần ledger/idempotency/transaction ở nguồn phù hợp, và có thể bổ sung WAIT/WAITAOF cho các thay đổi Redis quan trọng.

### 20.1. Bảng phân tích trước khi quyết định

| Câu hỏi | Vì sao quan trọng? |
| --- | --- |
| Nếu primary chết, chấp nhận mất bao nhiêu giây ghi? | Xác định RPO thực tế |
| Có mấy replica thực tế mỗi primary? | N không thể vượt khả năng topology |
| Replica ở cùng máy, cùng AZ hay khác AZ? | N bản sao cùng failure domain chưa chắc giảm đủ rủi ro |
| Khi một replica down, hệ thống có được ngừng ghi? | SLO availability |
| Full sync kéo dài bao lâu? | N cao có thể chặn ghi trong giai đoạn hồi phục |
| Replica ACK jitter thế nào? | Giúp chọn M tránh false alarm |
| Ghi có side effect không idempotent không? | Retry cần request ID hoặc ledger |
| AOF/RDB và failover đang được cấu hình ra sao? | Replication không bằng durability |
| Có hoạt động đa shard không? | Cần kiểm soát N theo primary và write routing |
| Có nguồn dữ liệu khác để rebuild không? | Quyết định chấp nhận mất ghi Redis hay không |

### 20.2. Ước lượng tỷ lệ chịu lỗi theo số replica

Một primary có 3 replica:

- N=1: vẫn ghi được khi **2 replica không đủ điều kiện**, miễn còn 1 tốt.
- N=2: vẫn ghi được khi **1 replica không đủ điều kiện**, miễn còn 2 tốt.
- N=3: chỉ ghi khi **cả 3** đều tốt.

Đây là khả năng chịu lỗi **theo điều kiện write gate**, không phải mức consensus quorum, và không khẳng định một client write cụ thể đã tới từng replica ngay khi primary chấp nhận.

## 21. Những hiểu lầm thường gặp

| Ngộ nhận | Thực tế |
| --- | --- |
| “N=1 nghĩa mỗi write chờ 1 replica ACK rồi mới OK” | N/M chỉ kiểm tra replica đủ điều kiện, không chờ ACK từng write |
| “Replica đang connected thì chắc chắn là good” | Replica có thể sync, lag hoặc chưa online |
| “M=10 nghĩa replica chỉ trễ tối đa 10 command” | M tính **giây từ ACK gần nhất**, không đo số command |
| “ACK mới nghĩa replica đã bắt kịp offset của primary” | Replica có thể vẫn còn offset gap |
| “N=2 thì Redis dùng quorum consensus” | Đây không phải giao thức Raft/Paxos |
| “Không đủ replica, Redis giữ write vào queue chờ” | Redis trả `NOREPLICAS`, không tự buffer write để phát lại |
| “SET bị NOREPLICAS nghĩa Redis toàn bộ down” | Redis có thể vẫn phục vụ reads và lệnh kiểm tra |
| “Hạ N=0 là luôn an toàn” | Tắt bảo vệ trong tình trạng replica không theo kịp |
| “WAIT 2 1000 trả 1 nghĩa SET đã rollback” | SET có thể đã thành công; WAIT trả số ACK thực tế |
| “WAIT xác nhận replica đã fsync AOF” | WAIT chỉ chờ ACK replication offset |
| “WAITAOF là BGSAVE” | WAITAOF đợi fsync AOF, không tạo RDB snapshot |
| “WAITAOF thành công bảo đảm zero-loss failover” | Không tạo hệ consistency mạnh hoặc consensus |
| “Sentinel quorum chính là min-replicas-to-write” | Hai cơ chế giải quyết vấn đề khác nhau |
| “Redis Cluster có một bộ N/M toàn cluster” | Mỗi primary đánh giá replica của chính nó |
| “CONFIG SET chắc chắn tồn tại sau restart” | Cần nguồn cấu hình bền vững/CONFIG REWRITE phù hợp |
| “Replica lag=1s thì dữ liệu chậm chính xác 1 giây” | Lag là độ cũ ACK; staleness ứng dụng cần đo riêng |
| “Nếu timeout, cứ gửi lại INCR” | Có thể tăng hai lần vì write đầu đã thực thi |

## 22. Bài tập và câu hỏi kiểm tra

### Bài 1 — Ngưỡng tối thiểu

Cấu hình:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

Primary có một replica online với `lag=2` giây. Có thể chấp nhận write không?

**Đáp án:** Có thể, nếu các điều kiện khác của Redis đều đạt; replica được xem có ACK gần đây đủ điều kiện.

### Bài 2 — Replica lag

Primary có hai replica, `lag=1` và `lag=15` giây; N=2, M=10. Kết quả ghi?

**Đáp án:** Không đủ hai replica tốt; primary trả `NOREPLICAS` cho write chịu ngưỡng.

### Bài 3 — Connected không đủ

`INFO replication` báo `connected_slaves:2`. Có thể khẳng định N=2 sẽ nhận ghi không?

**Đáp án:** Không. Cần kiểm tra trạng thái online và ACK lag của từng replica.

### Bài 4 — Đơn vị M

`min-replicas-max-lag 10` nghĩa là 10 ms, 10 giây hay 10 command?

**Đáp án:** 10 **giây**.

### Bài 5 — Tắt ràng buộc

`min-replicas-to-write 0` có tác động gì?

**Đáp án:** Tắt gate số replica tốt tối thiểu; không vô hiệu các lỗi ACL/OOM/READONLY/persistence khác.

### Bài 6 — Cửa sổ partition

Replica mất kết nối từ T0 nhưng primary vừa nhận ACK trước đó. Với M=10, client có thể nhận `OK` cho write trong giây đầu sau T0 không?

**Đáp án:** Có thể, khi primary chưa đánh giá replica là không đủ điều kiện. Vì thế N/M chỉ giảm rủi ro chứ không bảo đảm zero loss.

### Bài 7 — WAIT

Sau `SET k v`, `WAIT 2 1000` trả `1`. Có nghĩa `SET` bị hủy không?

**Đáp án:** Không. `SET` có thể đã áp dụng; chỉ có một replica ACK trước timeout.

### Bài 8 — Connection

Java gửi `SET` trên connection A và `WAIT` trên connection B. Có chắc WAIT xác nhận write trên A không?

**Đáp án:** Không. Redis theo dõi replication offset của những write theo connection.

### Bài 9 — Số replica tối thiểu và WAIT

N=1, M=10. Primary có một replica ACK mới nhưng chưa nhận write mới nhất. Có thể trả `OK` cho write mới trước khi replica đó xử lý nó không?

**Đáp án:** Có. Vì N/M dựa vào tính đủ điều kiện của replica, không đợi ACK từng write.

### Bài 10 — WAITAOF

`WAITAOF 1 1 2000` trả `[1, 0]`. Có đạt yêu cầu không?

**Đáp án:** Chưa. Local Redis đã fsync, nhưng chưa có replica nào được xác nhận fsync AOF tới offset yêu cầu.

### Bài 11 — WAITAOF không bật AOF

Server không bật AOF, application gọi `WAITAOF 1 0 1000`. Có hợp lệ không?

**Đáp án:** Không; yêu cầu local fsync khi local không có AOF là không phù hợp và Redis từ chối.

### Bài 12 — Sentinel quorum

Một nhóm Sentinel cần quorum 2 để xác nhận primary lỗi. Có đồng nghĩa mỗi write cần 2 replica ACK không?

**Đáp án:** Không. Quorum Sentinel liên quan phát hiện lỗi/failover, khác ngưỡng minimum replicas và WAIT.

### Bài 13 — Cluster

P1 và P2 là hai primary của Cluster. P1 không có replica tốt nhưng P2 có hai replica tốt. Với N=1 trên cả hai, key thuộc slot P1 có được phép ghi nhờ replica của P2 không?

**Đáp án:** Không. P1 chỉ đánh giá replica của chính nó khi áp gate.

### Bài 14 — HTTP/API

Ứng dụng gọi `INCR` và bị timeout mạng, không biết lệnh đã chạy chưa. Có nên retry vô hạn để “đảm bảo thành công” không?

**Đáp án:** Không. Có thể đã tăng trước khi response mất; cần idempotency hoặc xác minh từ nguồn đáng tin.

### Bài 15 — Chi phí N cao

Primary có hai replica nhưng được cấu hình N=2. Mất một replica trong 30 phút. Điều gì xảy ra?

**Đáp án:** Primary có thể từ chối ghi trong thời gian không đủ hai replica tốt, dù còn một replica và reads vẫn hoạt động. Đây là trade-off availability.

### Bài 16 — Phục hồi NOREPLICAS

NOREPLICAS xuất hiện do replica mất network. Những bước nào nên làm trước khi hạ N?

**Đáp án:** Kiểm tra role, N/M, `INFO replication`, ACK lag, replica links, trạng thái sync, network, CPU/IO và quá trình failover; ưu tiên khôi phục replica hoặc đường truyền trước khi cân nhắc ngoại lệ.

### Bài 17 — Chênh lệch offset

Primary offset 8.000.000, replica offset 7.100.000, replica lag 1s. Con số 1s có chứng minh mọi write gần đây đã đến replica không?

**Đáp án:** Không. Replica ACK mới nhưng vẫn có 900.000 byte stream chưa bắt kịp.

### Bài 18 — Chọn chính sách

Một Redis chỉ là cache có thể xây lại, ứng dụng ưu tiên hoạt động liên tục hơn giữ cache sau failover. Có bắt buộc bật N=2 không?

**Đáp án:** Không. N phải phụ thuộc dữ liệu và SLO/RPO; với cache có nguồn dữ liệu chính, N thấp hoặc tắt gate có thể là lựa chọn phù hợp sau khi đánh giá rủi ro.

## 23. Checklist triển khai chính sách số replica tối thiểu

- [ ] Đã xác định Redis primary/replica topology, Redis version và nguồn cấu hình thực sự.
- [ ] Hiểu replication mặc định bất đồng bộ và primary có thể trả `OK` trước replica.
- [ ] Đã định nghĩa RPO/SLO nghiệp vụ, không coi N/M là consensus hoặc synchronous replication từng write.
- [ ] Đã chọn `min-replicas-to-write` không lớn hơn số replica có thể vận hành.
- [ ] Đã chọn `min-replicas-max-lag` theo đơn vị **giây**, đo jitter và failure-detection needs.
- [ ] Đã kiểm tra `connected_slaves` **và** từng replica state/ACK lag, không chỉ tổng kết nối.
- [ ] Đã theo dõi chênh lệch `master_repl_offset` và `slaveN.offset` riêng với ACK recency.
- [ ] Đã xác minh N/M trên mọi primary hoặc node có thể được promote sau failover.
- [ ] Với Redis Cluster, đã thiết lập monitor theo **shard/primary**.
- [ ] Đã hiểu lỗi `NOREPLICAS` là gate từ chối write, không tự giữ write trong hàng đợi.
- [ ] Ứng dụng phân biệt `NOREPLICAS` với `READONLY`, `OOM`, `MISCONF` và timeout.
- [ ] Không retry những write không idempotent khi outcome chưa rõ chỉ vì timeout.
- [ ] Khi dùng `WAIT`, write và WAIT trên **cùng connection**; kiểm tra số ACK trả về.
- [ ] Không kỳ vọng `WAIT` fsync AOF hoặc rollback write đã chạy.
- [ ] Nếu dùng `WAITAOF`, đã xác nhận Redis >=7.2, AOF bật và parse cặp kết quả local/replica.
- [ ] Đã xác nhận API Java/Sentinel/Cluster hỗ trợ đúng luồng WAIT trên node sở hữu write.
- [ ] Đã xây dashboard good-replica health, lag, offset, `NOREPLICAS` rate và failover timeline.
- [ ] Có cảnh báo khi số replica gần thấp hơn N hoặc ACK lag tiến sát M.
- [ ] Đã chạy lab mất một replica, mất cả hai, reconnect và recovery trong Redis test cô lập.
- [ ] Đã thử tình huống full sync/resync, primary promote, client reconnect và config drift.
- [ ] Có quy trình phân quyền `CONFIG SET` và duy trì cấu hình bền vững qua restart.
- [ ] Không tự động tắt min-replicas constraint để che lỗi mà chưa có phê duyệt/RPO rõ ràng.
- [ ] Đã lập runbook khi NOREPLICAS: xác minh, sửa replica, restore gate, đối soát các request lỗi.
- [ ] Với tiền/quota/sự kiện quan trọng, có idempotency và nguồn dữ liệu bền vững ngoài ngưỡng replication.

**Ghi nhớ:** `min-replicas-to-write N` và `min-replicas-max-lag M` cho phép Redis primary **chỉ chấp nhận ghi khi có ít nhất N replica đủ điều kiện với ACK còn mới trong ngưỡng M giây**. Khi không đạt, primary trả `NOREPLICAS` để giảm nguy cơ tiếp tục ghi trên một primary không còn bản sao đáng tin. Đây là **cơ chế bảo vệ theo trạng thái replica, không phải cam kết mỗi write đã được sao chép, fsync hay được một quorum đồng thuận**. Muốn đợi write cụ thể, dùng `WAIT`/`WAITAOF` đúng cách trên cùng connection; muốn đảm bảo nghiệp vụ quan trọng, vẫn cần thiết kế idempotency, persistence, failover và đối soát.

## Tài liệu tham khảo

- [Redis — Replication: allow writes only with N attached replicas](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis — NOREPLICAS: thiếu replica tốt và cách điều tra](https://redis.io/docs/latest/develop/reference/errors/common/noreplicas/)
- [Redis — Sentinel: network partitions, failover và min-replicas mitigation](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)
- [Redis — WAIT: chờ ACK replication offset trên cùng connection](https://redis.io/docs/latest/commands/wait/)
- [Redis — WAITAOF: chờ fsync local và replica (Redis 7.2+)](https://redis.io/docs/latest/commands/waitaof/)
- [Redis — CONFIG GET: đọc tham số cấu hình runtime](https://redis.io/docs/latest/commands/config-get/)
- [Redis — CONFIG SET: đổi tham số runtime](https://redis.io/docs/latest/commands/config-set/)
- [Redis — INFO: các metric role, replica và replication offset](https://redis.io/docs/latest/commands/info/)
- [Redis — ROLE: vai trò replication của Redis instance](https://redis.io/docs/latest/commands/role/)
- [Redis — Redis Cluster specification và failover](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Jedis — waitReplicas và waitAOF trong ServerCommands API](https://javadoc.io/static/redis.clients/jedis/8.0.1/redis/clients/jedis/commands/ServerCommands.html)
