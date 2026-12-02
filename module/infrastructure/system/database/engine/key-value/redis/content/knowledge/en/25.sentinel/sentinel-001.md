# Vai trò Sentinel và kiến trúc khả dụng cao trong Redis

## 1. Redis Sentinel giải quyết bài toán gì?

Trong nền tảng học tập và các dịch vụ Java, Redis thường lưu cache, session, bộ đếm, Sorted Set, khóa có TTL và Streams phục vụ xử lý sự kiện. Nếu ứng dụng chỉ kết nối tới **một Redis primary duy nhất**, khi primary hoặc máy chủ bị lỗi, cả những dịch vụ vẫn khỏe có thể không đọc/ghi Redis được.

**Redis Sentinel** là cơ chế **giám sát, phát hiện lỗi, tự động chuyển vai primary** (*automatic failover*) và **cung cấp thông tin địa chỉ primary hiện tại** cho ứng dụng Redis kiểu primary–replica. Sentinel giúp giảm thời gian gián đoạn khi primary không còn phục vụ được, nhưng **không bảo đảm mọi write đã được xác nhận sẽ tồn tại sau failover**.

Ví dụ trước và sau lỗi:

```text
Trước lỗi:
Java services ----> Redis primary A:6379
                         |          |
                         v          v
                   Replica B     Replica C
                         ^          ^
                         |          |
                   Sentinel giám sát

Khi primary A mất:
Sentinels phát hiện, đạt quorum, bầu leader
                  |
                  v
             Promote B
                  |
                  v
Java (Sentinel-aware client) ---> Primary B
                                      |
                                      v
                                  Replica C
```

**Mục tiêu học tập:** giải thích bốn vai trò Sentinel; nắm sơ đồ triển khai nhiều Sentinel và replica; phân biệt `SDOWN`, `ODOWN`, quorum và majority; mô tả bầu chọn leader và failover; cấu hình/kiểm tra bằng Redis CLI; sử dụng Java Lettuce qua Sentinel; hiểu ảnh hưởng tới RTO, RPO, split-brain, ACL và vận hành.

**Ngữ cảnh:** tài liệu thuộc module `DATABASE_ENGINE_KEY_VALUE_REDIS`, phục vụ thiết kế hệ thống Redis có cache, Streams, TTL, persistence, replication, clustering và Java client. Bài tập triển khai lỗi chỉ thực hiện trên môi trường thử nghiệm được phép.

## 2. Phân biệt Redis primary–replica, Sentinel, Cluster và persistence

| Thành phần | Chức năng chính | Không tự bảo đảm |
| --- | --- | --- |
| **Redis primary–replica replication** | Sao chép dữ liệu từ primary sang replica, hỗ trợ scale đọc và thay thế primary. | Tự động bầu primary mới khi primary hỏng; ghi đã ACK trên primary luôn có ở replica. |
| **Redis Sentinel** | Theo dõi các node, phát hiện lỗi, điều phối failover, công bố primary mới. | Sharding dữ liệu, exactly-once, zero data loss, khôi phục backup. |
| **Redis Cluster** | Phân tán key theo hash slot, có mô hình replication/failover riêng. | Tự động sử dụng Sentinel; khả năng ghi trên mọi phân vùng mạng. |
| **RDB/AOF persistence** | Lưu trạng thái Redis trên đĩa để phục hồi sau restart/sự cố. | Chuyển role primary tự động; DR khi mất toàn bộ storage và không có backup. |
| **Backup/restore** | Khôi phục sau xóa nhầm, hỏng storage, mất máy/vùng tùy thiết kế. | RTO thấp nếu chưa diễn tập, hoặc dữ liệu luôn mới nhất. |

**Không lắp Sentinel vào Redis Cluster như một thành phần bắt buộc.** Redis Cluster có cơ chế phát hiện lỗi và failover riêng; Sentinel thường dùng khi dữ liệu được quản lý bằng **một nhóm primary–replica không shard**, hoặc nhiều nhóm độc lập được Sentinel giám sát riêng.

Ví dụ hai dịch vụ đều dùng Redis: một nhóm Redis Sentinel cho session, một Redis Cluster cho key phân tán. Chúng là **hai kiến trúc khác nhau**, không phải hai chế độ của một lệnh Sentinel.

## 3. Bốn vai trò của Sentinel

### 3.1. Monitoring — giám sát

Sentinel chủ động kiểm tra Redis primary và replica có phản hồi đúng không. Những Sentinel cũng trao đổi thông tin trạng thái với nhau. Các kết nối và chu kỳ kiểm tra được Redis quản lý nội bộ, không phải một Java cron job do ứng dụng phải tự viết.

### 3.2. Notification — gửi thông báo

Sentinel có các event mô tả thay đổi trạng thái như server bị nghi ngờ mất kết nối, master bị đánh giá down, bắt đầu failover hoặc master được chuyển. Client/ops có thể quan sát các event, log hoặc tích hợp script theo cơ chế được cấu hình.

**Thông báo không phải durable event log:** nếu ứng dụng bỏ lỡ một event Sentinel, nó vẫn cần tự truy vấn trạng thái hiện tại từ Sentinel/Redis. Không dùng Sentinel Pub/Sub làm queue bắt buộc có replay.

### 3.3. Automatic failover — chuyển primary

Khi nhiều Sentinel đồng thuận primary đã down và bầu được leader, Sentinel điều phối việc chọn một replica thích hợp để promote thành primary mới, rồi yêu cầu các replica còn lại theo primary mới.

### 3.4. Configuration provider — nguồn khám phá địa chỉ primary

Ứng dụng có thể hỏi Sentinel primary của nhóm được giám sát đang ở host/port nào. Khi failover, **client hỗ trợ Sentinel** có thể tìm lại primary mới và kết nối lại.

```redis
SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

Lệnh trên gửi tới **Sentinel** (mặc định port `26379`), không gửi tới Redis data node `6379`. Nó thường trả hai thành phần địa chỉ và cổng primary được Sentinel biết.

Sentinel **không phải proxy chuyển tiếp GET/SET**: Java sử dụng địa chỉ mà Sentinel cung cấp để kết nối tới **Redis data node**.

## 4. Kiến trúc khả dụng cao tối thiểu

Một mô hình điển hình: một primary, ít nhất một replica, và **ba tiến trình Sentinel độc lập** đặt ở các miền lỗi phù hợp. Ví dụ minh họa:

```text
                  Java Service A / Java Service B
                       |             |
                       | Query sentinels
                       v             v
       +----------------+-------------+----------------+
       |                |                              |
  Sentinel S1       Sentinel S2                  Sentinel S3
  host A:26379      host B:26379                 host C:26379
       \                |                           /
        \               | Quorum / election        /
         +--------------+--------------------------+
                        |
             Monitored group: mymaster
                        |
                     Primary A
                  10.0.10.11:6379
                        |
               asynchronous replication
                    /           \
                   v             v
              Replica B      Replica C
           10.0.10.12:6379 10.0.10.13:6379
```

| Thành phần | Chạy ở đâu? | Trách nhiệm |
| --- | --- | --- |
| Redis primary | Node A | Nhận write, cung cấp dữ liệu cho replica. |
| Redis replica B/C | Node B/C | Nhận bản sao dữ liệu, là ứng viên được promote. |
| Sentinel S1/S2/S3 | Ba môi trường độc lập | Giám sát, trao đổi nhận định, bầu leader, điều phối failover. |
| Java clients | Application nodes | Tìm primary từ Sentinel, tự reconnect và xử lý lỗi/timeout. |

**Sentinel là tiến trình riêng** (mặc định nghe port `26379`); nó không lưu toàn bộ dataset thay Redis. Redis primary/replicas giữ dữ liệu. Có thể colocate một Sentinel với mỗi Redis node trong mô hình nhỏ, **nhưng** phải đánh giá miền lỗi: ba Sentinel nằm trên cùng một VM/host vật lý không mang lại khả năng sống sót qua lỗi host đó.

Ba Sentinel là **khuyến nghị triển khai phổ biến**, không phải điều kiện cú pháp bắt buộc; một hay hai Sentinel vẫn có thể khởi chạy, nhưng không đáp ứng mức chịu lỗi/bầu chọn mong muốn khi gặp phân vùng hoặc mất node. Dùng số lượng **lẻ, thường từ ba trở lên**, giúp vận hành quorum/majority rõ ràng. Với nhiều site hoặc vùng mạng, placement và latency cần được thiết kế dựa trên failure domain thực tế.

## 5. Quorum khác majority như thế nào?

Đây là một trong những điểm dễ hiểu sai nhất của Sentinel.

- **Quorum**: số Sentinel tối thiểu phải cùng cho rằng primary không còn hoạt động để đánh dấu primary **Objectively Down (ODOWN)**.
- **Majority**: đa số Sentinel được biết trong tập giám sát phải bỏ phiếu để cho phép một Sentinel leader tiến hành failover; một quorum nhỏ **không tự cho phép** chuyển primary nếu thiếu đa số phiếu.

Ví dụ:

```conf
sentinel monitor mymaster 10.0.10.11 6379 2
```

Số `2` cuối là **quorum ODOWN**, không phải số replica hay tổng Sentinel. Với 3 Sentinel, đa số là 2. Với 5 Sentinel, đa số là 3.

| Số Sentinel biết nhau | Quorum cấu hình | Để đánh dấu ODOWN | Để bầu leader failover |
| ---: | ---: | --- | --- |
| 3 | 2 | Có ít nhất 2 Sentinel cùng nhận định down | Cần đa số 2 phiếu và yêu cầu quorum |
| 5 | 2 | Có ít nhất 2 Sentinel cùng nhận định down | Vẫn cần đa số 3 phiếu, không chỉ 2 |
| 5 | 3 | Có ít nhất 3 Sentinel cùng nhận định down | Cần đa số 3 phiếu và quorum |
| 5 | 4 | Có ít nhất 4 Sentinel cùng nhận định down | Cần đáp ứng điều kiện quorum 4, dù majority là 3 |

Về nguyên tắc, để thực hiện failover phải đạt **cả quorum và majority** (đối với tập Sentinel được biết ở thời điểm đó). Quorum quá thấp có thể tăng khả năng phán đoán ODOWN khi mạng chập chờn; quorum quá cao có thể khiến một nhóm mất kết nối không thể xác nhận ODOWN.

### Ví dụ mất mạng

Có 5 Sentinel, quorum = 2. Một phân vùng còn 2 Sentinel thấy primary down: họ có thể đi đến đánh giá ODOWN, **nhưng không thể tự bầu leader đủ 3 phiếu**, nên không chuyển primary nếu thiếu sự đồng thuận cần thiết.

Ngược lại, với 3 Sentinel và quorum 2, khi chỉ còn một Sentinel sống, nó có thể tiếp tục giám sát/ghi log nhưng **không được tự ý failover**.

## 6. SDOWN và ODOWN: hai cấp độ phát hiện lỗi

### SDOWN — Subjectively Down

Một Sentinel độc lập đánh giá một Redis instance không phản hồi phù hợp trong khoảng `down-after-milliseconds` do nó cấu hình. Đây là **nhận định cục bộ**; có thể do Redis crash, CPU/IO overload, mạng giữa Sentinel và Redis bị gián đoạn hoặc thời gian chờ quá ngắn.

```conf
sentinel down-after-milliseconds mymaster 10000
```

Ví dụ `10000` tương ứng 10 giây. Không suy ra master sẽ luôn được phát hiện chết đúng sau 10,000 ms; kết quả còn phụ thuộc lịch kiểm tra, timeout, mạng và tải. Giá trị này có thể quá nhạy với môi trường có pause/latency dài; cần thử nghiệm và dùng runbook xác định chính sách.

### ODOWN — Objectively Down

Một Sentinel thu thập đủ nhận định của các Sentinel khác để đáp ứng **quorum** đối với **primary được theo dõi**, từ đó đánh dấu ODOWN. Trạng thái này dùng để tiến đến việc bầu leader và failover.

```text
Primary bị timeout
    |
    v
S1 -> SDOWN (nhận định cục bộ)
S2 -> SDOWN (nhận định cục bộ)
S3 -> vẫn thấy primary bình thường
    |
    v
Nếu quorum=2: S1/S2 có thể đánh giá ODOWN
    |
    v
Bầu leader, cần majority/quorum hợp lệ
    |
    v
Failover hoặc dừng nếu không đủ điều kiện
```

**Không nhầm ODOWN với “mọi Redis data node đều mất”.** Một primary có thể bị đánh giá down nhưng các replica vẫn khỏe. Sentinel có nhiệm vụ chọn replica đủ điều kiện thay primary. Ngược lại, nếu mọi replica đều chết hoặc lệch quá xa, Sentinel có thể phát hiện down nhưng không có ứng viên promote.

**SDOWN/ODOWN không phải bằng chứng mất dữ liệu** và cũng không phải tín hiệu cho phép retry write không idempotent vô điều kiện.

## 7. Leader election và failover theo từng giai đoạn

Sentinels trao đổi thông tin trạng thái, cấu hình giám sát và epoch. Khi primary được đánh giá ODOWN và có khả năng failover, các Sentinel cố gắng bầu một **Sentinel leader trong epoch tương ứng**. Leader điều phối việc chuyển vai.

Luồng điển hình:

```text
1. Một/một số Sentinel đánh dấu primary SDOWN
                     |
2. Đủ quorum -> ODOWN
                     |
3. Sentinel xin phiếu trong một epoch
                     |
4. Đạt majority + quorum -> có leader
                     |
5. Leader chọn replica đủ điều kiện
                     |
6. Gửi yêu cầu promote replica (REPLICAOF NO ONE)
                     |
7. Xác nhận replica đã trở thành primary
                     |
8. Yêu cầu các replica khác theo primary mới
                     |
9. Công bố cấu hình primary mới (+switch-master)
                     |
10. Nếu primary cũ quay lại: chuyển nó thành replica
```

Sơ đồ là trình tự khái quát. Thời điểm xuất hiện event, việc đồng bộ replica và hoàn tất chuyển cấu hình có thể chồng nhau; một quá trình thất bại có thể được thử lại ở epoch tiếp theo theo cơ chế Sentinel.

Các event vận hành thường gặp gồm `+sdown`, `+odown`, `+try-failover`, `+elected-leader`, `+selected-slave`, `+promoted-slave` và `+switch-master`. Tên và chi tiết log có thể thay đổi theo phiên bản; hãy đọc theo ngữ nghĩa trạng thái thay vì chỉ dựa vào một thông báo.

### Tại sao phải bầu leader?

Nếu nhiều Sentinel cùng tự promote các replica khác nhau, sẽ xuất hiện nguy cơ hai primary độc lập do điều phối mâu thuẫn. Bầu leader theo epoch nhằm **phối hợp một hướng failover** trong nhóm Sentinel có thẩm quyền. Tuy nhiên, khả năng **primary cũ vẫn nhận write trong phân vùng mạng** là rủi ro riêng cần quản lý; không suy ra Sentinel loại bỏ mọi dạng split-brain.

## 8. Sentinel chọn replica nào để promote?

Không phải replica nào cũng hợp lệ. Sentinel xem trạng thái kết nối, mức độ cập nhật, ưu tiên được cấu hình và khả năng có dữ liệu thích hợp để chọn.

Các nguyên tắc quan trọng:

1. Replica phải đủ khỏe, có kết nối/trạng thái phù hợp và không bị loại do quá cũ.
2. `replica-priority 0` làm replica **không đủ điều kiện** được chọn làm primary bởi Sentinel.
3. Trong nhóm ứng viên phù hợp, ưu tiên replica theo cấu hình (giá trị priority thấp thường được ưu tiên).
4. Replication offset và các tiêu chí tie-break giúp so sánh mức dữ liệu đã nhận, nếu những yếu tố trước tương đương.
5. Nếu **không có replica đủ điều kiện**, tự động failover có thể không hoàn thành.

Ví dụ trong cấu hình replica:

```conf
replicaof 10.0.10.11 6379
replica-priority 100
```

Một replica phục vụ DR ở địa điểm xa và không được muốn promote có thể cấu hình `replica-priority 0` theo chính sách vận hành, nhưng **làm vậy giảm số ứng viên failover**. Không đặt toàn bộ replica priority bằng 0 rồi kỳ vọng Sentinel vẫn tự chuyển primary.

**Ưu tiên không đồng nghĩa dữ liệu đầy đủ:** một replica priority tốt nhưng replication lag, quá hạn hoặc không đủ điều kiện vẫn có thể bị loại. Cần quan sát `INFO replication` và kiểm tra rủi ro mất write trên replica được promote.

## 9. Replication bất đồng bộ và rủi ro mất ghi khi failover

Redis replication thông thường là **bất đồng bộ**. Primary có thể gửi thành công reply tới Java trước khi replica nhận write.

```text
T1 Java -> primary A: INCR event:count
T2 primary A tăng counter và ACK tới Java
T3 primary A crash, chưa truyền thay đổi tới B
T4 Sentinel promote B
T5 B không chứa lần INCR đã ACK ở T2
```

Đây là một dạng **data loss window** có thể xảy ra, dù Sentinel failover thành công. **RTO thấp không chứng minh RPO bằng 0.**

### Split-brain trong phân vùng mạng

Giả sử primary A bị tách mạng khỏi đa số Sentinel, nhưng một Java client cũ vẫn kết nối và ghi vào A. Đa số Sentinel có thể promote B và các client mới ghi vào B. Trong khoảng ngắn, cả hai phía đều có thể nhận write theo góc nhìn client nếu thiếu cơ chế bảo vệ.

Khi A nối lại, Sentinel thường yêu cầu A trở thành replica của B; những write chỉ tồn tại trên A có thể không được giữ lại theo cách người dùng mong đợi.

### Giảm rủi ro bằng kiểm soát replica

Redis có các cấu hình trên primary, ví dụ:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

Trong một số trạng thái mạng, cấu hình này khiến primary từ chối ghi nếu không có đủ replica phản hồi trong điều kiện lag yêu cầu. Nó **giảm khả năng primary cô lập tiếp tục ghi**, nhưng **không làm replication thành đồng bộ** và không đảm bảo zero data loss.

Lệnh `WAIT` có thể yêu cầu chờ xác nhận replication từ một số replica; từ Redis 7.2 một số deployment có `WAITAOF` để chờ xác nhận AOF fsync theo ngữ nghĩa lệnh. Phải kiểm reply thực, topology và timeout; chúng không thay thế nguồn dữ liệu nghiệp vụ có durability thích hợp hoặc bảo đảm tất cả sự cố đều không mất dữ liệu.

### Retry của ứng dụng sau failover

Nếu Java gửi `INCR`, nhận timeout rồi tự gửi lại sang primary mới, **có thể tăng hai lần hoặc không lần nào** tùy trạng thái ghi trước lỗi. Với thao tác tính phí, gửi email, cấp quyền hoặc khấu trừ tồn kho, cần `operationId`, idempotency, kiểm tra trạng thái hoặc source of truth có giao dịch phù hợp.

## 10. Cấu trúc HA phụ thuộc miền lỗi và placement

Một hệ thống có ba Sentinel **không tự trở thành HA** nếu cùng nằm trên một host, một nguồn điện, một storage volume hay một availability zone có thể mất đồng thời.

| Kịch bản | Placement kém | Placement nên thử |
| --- | --- | --- |
| Mất một máy vật lý | 3 Sentinel + mọi Redis trên cùng máy | Sentinel và replicas trên nhiều máy độc lập |
| Mất một availability zone | 3 Sentinel + Redis đều cùng zone | Phân bố Sentinel/replica giữa các zone phù hợp độ trễ |
| Network partition | Hai Sentinel không liên lạc với nhóm còn lại | Đảm bảo phía được phép failover còn majority và replica khỏe |
| Mất storage primary | Không có replica/backup ngoài host | Replica + backup kiểm thử trên storage tách miền lỗi |
| Mất toàn region | Chỉ có HA trong region | Cần thiết kế DR cross-region phù hợp RPO/RTO |

Với **3 Sentinel**, cần tối thiểu **2 Sentinel có thể phối hợp** để đạt đa số bầu leader. Khi đặt ở ba zone, phải đánh giá trường hợp một zone mất và replica ở vùng còn lại có thể được promote. Không nên “giải quyết” bằng cách đặt hàng trăm Sentinel: tăng số node bỏ phiếu cũng làm tăng yêu cầu phối hợp và vận hành.

**Chọn placement dựa trên lỗi muốn chịu đựng**, không chỉ dựa trên số process. Client Java phải có thể truy cập cả Sentinel và **địa chỉ Redis primary/replica do Sentinel công bố**, kể cả khi đổi node.

## 11. sentinel.conf: cấu hình tối thiểu để hiểu cơ chế

Một file cấu hình Sentinel riêng trên mỗi host thường có dạng:

```conf
# Sentinel instance (ví dụ trên host S1)
port 26379
dir /var/lib/redis/sentinel

# Tên nhóm là "mymaster"; primary ban đầu 10.0.10.11:6379
# Quorum nhận định ODOWN = 2 Sentinel
sentinel monitor mymaster 10.0.10.11 6379 2

# Dùng giá trị thực tế dựa trên network/latency và thử nghiệm
sentinel down-after-milliseconds mymaster 10000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
```

**Cần hiểu từng tham số:**

| Cấu hình | Công dụng | Ghi chú |
| --- | --- | --- |
| `port 26379` | Port giao thức Sentinel | Khác Redis data port 6379 thông thường |
| `sentinel monitor mymaster IP PORT 2` | Theo dõi một nhóm primary, quorum = 2 | Tên `mymaster` phải được client dùng đúng |
| `down-after-milliseconds` | Ngưỡng thời gian để SDOWN | Quá ngắn dễ false positive khi mạng chập chờn |
| `failover-timeout` | Tham số điều phối thời gian failover/retry | **Không phải** bảo đảm RTO tối đa |
| `parallel-syncs` | Số replica được cấu hình đồng bộ lại song song ở giai đoạn failover | Đánh đổi phục hồi nhanh và tải primary mới |
| `dir` | Thư mục làm việc Sentinel | Cần writable và được quản lý an toàn |

Trong một triển khai thật, file có thể chứa nhiều phần **được Sentinel tự ghi lại** (known replicas, known sentinels, epoch, leader/config state). **Sentinel phải ghi được file cấu hình** để lưu trạng thái và cập nhật topology. Không vận hành nó với file read-only nếu cần failover và trạng thái bền, và không ghi đè file runtime bằng một bản template cũ mỗi lần restart.

Các ví dụ IP là địa chỉ minh họa nội bộ; không đưa cấu hình này vào production mà không điều chỉnh ACL, TLS, firewall và kiến trúc thực tế.

### Khởi chạy Sentinel

Các lựa chọn phổ biến trên một bản Redis hỗ trợ Sentinel:

```bash
redis-sentinel /path/to/sentinel.conf
# Hoặc dạng server:
redis-server /path/to/sentinel.conf --sentinel
```

Trên container/systemd/Kubernetes, cách quản lý tiến trình, volume và network quảng bá địa chỉ sẽ khác. **Không** dùng một Redis data-server process như thể đó là Sentinel; chúng có role và port riêng.

## 12. Cấu hình Redis primary và replicas

Sentinel **không tạo ra bản sao dữ liệu từ hư không**. Đầu tiên phải có một primary và các replica có khả năng replication.

Trên replica B và C, ví dụ:

```conf
replicaof 10.0.10.11 6379
replica-read-only yes
replica-priority 100
```

Kiểm tra các data nodes:

```redis
ROLE
INFO replication
```

- Primary phải có `role:master` và thấy replica phù hợp trong `INFO replication`.
- Replica phải có `role:slave` theo cách đặt tên trường Redis truyền thống và trạng thái link/master phù hợp; command `ROLE` thể hiện role và metadata replication.
- Với Sentinel, cần cung cấp thông tin authentication thích hợp để nó đọc trạng thái và cấu hình Redis node.
- Có thể chọn RDB/AOF phù hợp dữ liệu nghiệp vụ; **HA không thay backup/persistence**.

Khi Sentinel promote replica, role thay đổi và các replica khác sẽ được cấu hình theo primary mới. Không duy trì một cron job ngoài Sentinel cứ vài phút chạy `REPLICAOF primary-cũ`, vì nó có thể **ghi đè quyết định failover** của Sentinel.

## 13. Kiểm tra Sentinel bằng Redis CLI

Kết nối tới **Sentinel port 26379** để xem trạng thái nhóm:

```bash
redis-cli -h 10.0.10.11 -p 26379 SENTINEL MASTERS
redis-cli -h 10.0.10.11 -p 26379 SENTINEL MASTER mymaster
redis-cli -h 10.0.10.11 -p 26379 SENTINEL REPLICAS mymaster
redis-cli -h 10.0.10.11 -p 26379 SENTINEL SENTINELS mymaster
redis-cli -h 10.0.10.11 -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
redis-cli -h 10.0.10.11 -p 26379 SENTINEL CKQUORUM mymaster
redis-cli -h 10.0.10.11 -p 26379 INFO sentinel
```

| Lệnh | Câu hỏi trả lời |
| --- | --- |
| `SENTINEL MASTERS` | Sentinel này đang theo dõi những nhóm primary nào? |
| `SENTINEL MASTER mymaster` | Primary được biết, trạng thái/flags, số replicas và thông tin nhóm? |
| `SENTINEL REPLICAS mymaster` | Các replica nào được Sentinel biết, trạng thái và địa chỉ của chúng? |
| `SENTINEL SENTINELS mymaster` | Các Sentinel đồng cấp nào đã được phát hiện cho nhóm? |
| `SENTINEL GET-MASTER-ADDR-BY-NAME mymaster` | Địa chỉ primary hiện tại theo Sentinel này? |
| `SENTINEL CKQUORUM mymaster` | Có đủ điều kiện quorum và quyền bầu chọn để failover hay không? |
| `INFO sentinel` | Thông tin về Sentinel mode, số primary được theo dõi và trạng thái cơ bản. |

Một lệnh `CKQUORUM` thành công là **dấu hiệu quorum/authorization hiện tại đủ**, không phải bằng chứng replica còn khỏe, dữ liệu không mất, network từ Java tới primary thông suốt hoặc lần failover chắc chắn đạt RTO mục tiêu.

### Đối chiếu cả Sentinel và data node

```bash
# Data node primary hoặc replica, KHÔNG phải Sentinel port:
redis-cli -h 10.0.10.11 -p 6379 ROLE
redis-cli -h 10.0.10.12 -p 6379 INFO replication
redis-cli -h 10.0.10.13 -p 6379 INFO replication
```

**Không dựa vào duy nhất một Sentinel đang bị tách mạng** để kết luận topology toàn hệ thống. Hỏi các Sentinel còn lại và đối chiếu data nodes, đặc biệt ngay trong lúc bầu chọn/failover chưa hoàn tất.

### Khi cấu hình có ACL/TLS

Các dòng `redis-cli` trên dùng ví dụ Redis lab không yêu cầu auth. Trong môi trường bảo mật, phải truyền TLS, username/password hoặc credential store bằng cách được tổ chức cho phép, tránh để password trong shell history. Không cung cấp mật khẩu thật trong tài liệu bài học hoặc log.

## 14. Sentinel không tự chuyển hướng mọi Java client

Sau failover, địa chỉ primary có thể đổi từ `10.0.10.11:6379` sang `10.0.10.12:6379`. Nếu ứng dụng Java cấu hình cố định:

```text
redis://10.0.10.11:6379
```

nó có thể tiếp tục kết nối đến node cũ, gặp timeout, hoặc cố ghi lên một replica khi A quay lại. Sentinel **không đứng giữa đường** để tự động chuyển tiếp mỗi `GET`/`SET`.

Một **Sentinel-aware Redis client** có nhiệm vụ:

1. Biết tên nhóm `mymaster` và nhiều Sentinel endpoints.
2. Khám phá primary hiện tại qua Sentinel.
3. Kết nối trực tiếp tới Redis primary phù hợp.
4. Khi node đổi role hoặc kết nối lỗi, tìm lại primary; tránh dùng cấu hình IP cố định cũ.
5. Phân loại các write chưa rõ kết quả trước khi thử lại.
6. Giám sát reconnect/topology changes và kiểm tra hiệu năng sau failover.

**Không chỉ cấu hình một Sentinel endpoint** nếu muốn ứng dụng vẫn khám phá primary khi Sentinel đó chết. Cung cấp nhiều Sentinel endpoints thuộc các failure domain khác nhau.

## 15. Java Lettuce: kết nối qua Sentinel

Ví dụ minh họa cho Lettuce client hỗ trợ Redis Sentinel:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.List;

public class SentinelConnectionExample {
    public static void main(String[] args) {
        RedisURI uri = RedisURI.Builder
                .sentinel("10.0.10.11", 26379, "mymaster")
                .withSentinel("10.0.10.12", 26379)
                .withSentinel("10.0.10.13", 26379)
                .build();

        RedisClient client = RedisClient.create(uri);
        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            var commands = connection.sync();
            System.out.println("Redis ping: " + commands.ping());

            // Chỉ ghi một key test nếu đây là Redis lab được cho phép.
            commands.set("lab:sentinel:health", "ok");
            System.out.println(
                    "Read back: " + commands.get("lab:sentinel:health"));
        } finally {
            client.shutdown();
        }
    }
}
```

**Các điểm chính:**

- `sentinel(host, port, masterId)` khai báo Sentinel đầu tiên và **tên nhóm primary** đã đăng ký trong `sentinel monitor`.
- `withSentinel` bổ sung endpoints để client có thể khám phá khi một Sentinel hỏng.
- Dùng `RedisClient` theo chế độ Sentinel, **không** dùng `RedisClusterClient` trừ khi kiến trúc thật là Redis Cluster.
- Sau khi tìm primary, `connection.sync()` gửi lệnh tới Redis data server; không gửi `SET` vào Sentinel.
- Khi primary đổi, cơ chế reconnect/topology refresh tùy phiên bản Lettuce và cấu hình. **Không kết luận mọi lệnh đang in-flight sẽ được thực hiện chính xác một lần.**
- Ví dụ không dùng auth/TLS vì chỉ dành cho môi trường thử nghiệm; production cần thông số bảo mật đầy đủ cho cả Sentinel và data nodes.

Cụ thể về API builder, timeouts, read-from-replica, retry và Sentinel authentication nên đối chiếu theo dependency Lettuce đã khóa của dự án. Không tự giả định tên method hoặc cách truyền credential cho mọi phiên bản.

### Dùng pool và reconnect đúng cách

Trong một Java service thực, quản lý Redis client/connection theo lifecycle của application. Đặt connect timeout, command timeout và **deadline nghiệp vụ**. Với failover:

- Lỗi kết nối trước khi ghi chưa chứng minh Redis không nhận write.
- Timeout sau khi gửi `INCR` hoặc `XADD` tạo **unknown outcome**; retry không điều kiện có thể gây đếm trùng hoặc event trùng.
- Các thao tác trạng thái quan trọng cần `operationId`/dedup/idempotency ở nơi có side effect.
- Dùng metrics/trace ghi thời điểm mất primary, reconnect, tần suất `READONLY` và độ trễ app thực.
- Connection pool có thể còn socket kết nối node cũ; phải kiểm tra thư viện quản lý invalid/refresh theo đúng phiên bản.

### Nếu ứng dụng cần đọc từ replica

Replica read có thể giúp scale đọc nhưng kết quả có thể **stale** do replication lag. Trong thời điểm failover và đổi role, các kết nối replica cũng phải được cập nhật đúng. Với một thao tác nghiệp vụ cần read-your-writes hoặc kiểm tra quota chính xác, không đọc từ replica chậm chỉ để giảm latency.

## 16. Sự kiện Sentinel và cách ứng dụng nhận thay đổi

Sentinel phát các sự kiện vận hành qua cơ chế Pub/Sub của riêng Sentinel. Một số event quan trọng:

| Event thường gặp | Ý nghĩa gần đúng |
| --- | --- |
| `+sdown` | Sentinel thấy một instance subjectively down |
| `-sdown` | Nhận định sdown được rút lại |
| `+odown` | Primary được đánh giá objectively down |
| `+try-failover` | Bắt đầu cố gắng điều phối failover |
| `+elected-leader` | Sentinel giành được vai trò leader trong lượt bầu |
| `+selected-slave` | Chọn replica ứng viên |
| `+promoted-slave` | Replica được xác nhận đã promote |
| `+switch-master` | Cập nhật master được giám sát sang địa chỉ mới |
| `+failover-end` | Một giai đoạn failover hoàn tất theo event |

Trên một Sentinel test, có thể quan sát:

```bash
redis-cli -h 10.0.10.11 -p 26379 PSUBSCRIBE '*'
```

**Chỉ dùng để debug/lab.** Không dựa vào Pub/Sub event để khẳng định ứng dụng sẽ luôn nhận tất cả thay đổi khi offline: Pub/Sub không có persistence/replay. Sau reconnect, ứng dụng cần **hỏi lại địa chỉ master hiện tại** thay vì chỉ giữ event `+switch-master` cuối cùng từng thấy.

Các cấu hình như `sentinel notification-script` và `sentinel client-reconfig-script` có thể tích hợp tác vụ vận hành trong một số môi trường, nhưng đó là **mã được Sentinel thực thi**, có tác động bảo mật và timeout riêng. Phải kiểm soát quyền script, idempotency, số lần retry, log và không đưa script không tin cậy vào shared production.

## 17. Bảo mật Sentinel, ACL và TLS

Một topology HA có nhiều endpoint cần được bảo vệ cả ở **Redis data plane** lẫn **Sentinel control plane**.

### Xác thực Sentinel tới Redis nodes

Sentinel cần có quyền cần thiết để đọc trạng thái, điều phối replica và failover. Redis hỗ trợ cấu hình như:

```conf
# Ví dụ placeholder; không lưu mật khẩu thật trong tài liệu.
sentinel auth-user mymaster sentinel-user
sentinel auth-pass mymaster <secret-from-secure-store>
```

Tên ACL user và quyền cụ thể phải tương thích với các lệnh Sentinel cần thực hiện trên Redis data nodes, và chính sách ACL Redis tương ứng. Không chỉ cấp quyền `PING` nếu Sentinel còn cần cấu hình replication/failover.

### Xác thực client tới Sentinel

Client Java cần quyền hỏi topology trên các Sentinel endpoints. Có thể có **hai tập credential riêng**: client → Sentinel, client → Redis data nodes. Đừng mặc định password cho Redis primary cũng chính là password của Sentinel.

### TLS và network

- Cấu hình TLS/certificate phù hợp cho kết nối app→Sentinel, Sentinel→Redis và các liên kết Redis node theo deployment.
- Firewall cho phép kết nối giữa các Sentinel, các Redis data nodes và các Java service cần thiết; không mở port control plane ra Internet.
- Giới hạn ACL cho nhóm command/key/channel theo vai trò; hạn chế quyền `SENTINEL FAILOVER`, `SENTINEL RESET`, `CONFIG` và thao tác quản trị.
- Mã hóa secret khi lưu/backup và tránh ghi vào argv/log/shell history.
- Kiểm tra quyền đọc/ghi `sentinel.conf` vì file runtime có metadata topology và có thể chứa cấu hình nhạy cảm.

**Sentinel không phải lớp ủy quyền nghiệp vụ.** Một client truy cập sai tenant hoặc sai key vẫn phải được chặn bởi authz ứng dụng và ACL/key namespace tương ứng, bất kể failover có hoạt động tốt.

## 18. Container, NAT, Kubernetes và địa chỉ được quảng bá

Sentinels và Redis nodes chia sẻ thông tin về **địa chỉ của nhau**. Trong môi trường Docker/NAT, một node có thể tự báo IP nội bộ mà Java hoặc Sentinel ở network khác **không truy cập được**.

Ví dụ:

```text
Sentinel A công bố: 172.18.0.5:6379
Java chạy ngoài Docker network: không route được 172.18.0.5
Result: GET-MASTER-ADDR-BY-NAME trả địa chỉ, client vẫn timeout
```

Những điểm cần kiểm tra:

1. IP/hostname và port Redis node được Sentinel phát hiện có thể route từ các bên cần truy cập.
2. Địa chỉ/port Sentinel công bố tới Sentinel khác phù hợp với bridge/NAT.
3. Tùy phiên bản và deployment, dùng tùy chọn announce như `sentinel announce-ip`/`sentinel announce-port`, cùng Redis node announce settings phù hợp.
4. Headless service/DNS, host networking, service IP và endpoint ổn định trong Kubernetes không bị hiểu nhầm như IP của một Redis primary cố định.
5. Volume lưu `sentinel.conf` writable và tồn tại đúng vòng đời pod/restart nếu cần giữ state.
6. Khi failover, **địa chỉ mới** cũng phải truy cập được từ Java, không chỉ primary ban đầu.

Không dùng ba container trên một host làm bằng chứng đã chịu được mất host hoặc mất zone. Đó chỉ là bài lab thuận tiện để quan sát bầu chọn và chuyển vai.

## 19. RTO và RPO: đo Sentinel failover bằng bằng chứng

### RTO — thời gian ứng dụng phục vụ trở lại

```text
T0 primary failure
T1 Sentinel detect SDOWN/ODOWN
T2 leader elected
T3 replica promoted
T4 Java refresh master + reconnect
T5 API/worker chạy ổn định
Business RTO = T5 - T0
```

Dùng timestamp từ fault controller, Sentinel logs, Redis data nodes và Java telemetry. **Không** lấy `failover-timeout` làm RTO bảo đảm: nó là tham số điều phối các chu kỳ failover, không tính toàn bộ client reconnect, retry, cache warm-up và phục hồi workflow.

Một bảng giả định:

| Mốc | Thời điểm từ sự cố |
| --- | ---: |
| Primary ngừng phục vụ | 0 giây |
| Quorum xác nhận ODOWN | 12 giây |
| Promote replica xong | 19 giây |
| Java tìm primary và kết nối lại | 24 giây |
| API p95 + Stream worker ổn định | 38 giây |

Nếu RTO mục tiêu 30 giây, kịch bản này **không đạt**, dù Redis đã có primary mới sau 19 giây.

### RPO — dữ liệu được ACK còn đến đâu?

Tạo external ACK ledger trong lab, ghi `writeId`, timestamp, checksum và trạng thái đã được client xác nhận, **lưu ở nơi độc lập với Redis đang thử**. Sau failover, kiểm tra toàn bộ marker được ACK thay vì chỉ xem `DBSIZE` hoặc write cuối.

```text
ACKed before failure: write #1 ... write #1000
Promoted replica has:  #1 ... #997
Observed missing ACKed writes: 3
```

Phải phân biệt write có ACK, write unknown outcome và write business logic có TTL/eviction. Khi dữ liệu Stream có consumer group, kiểm tra cả entry, group và PEL sau failover; side effect ngoài Redis vẫn cần dedup/đối soát.

**Một lần failover không mất dữ liệu không có nghĩa RPO luôn bằng 0.** Thử nhiều lần với lag, tải, network partition, restart và các độ lớn dataset khác nhau trong staging.

## 20. Quan sát Sentinel ở production

| Metric / nguồn | Điều cần biết | Cách diễn giải |
| --- | --- | --- |
| `SENTINEL CKQUORUM` | Có quorum và điều kiện bầu leader? | Cần kiểm trên nhiều Sentinel; không chứng minh replica khỏe |
| `SENTINEL MASTER/REPLICAS` | Các flags, địa chỉ, role và độ khỏe theo Sentinel | Có thể khác tạm thời giữa Sentinel khi mạng phân vùng |
| `INFO sentinel` | Sentinel mode và số primary được theo dõi | Không phải business readiness |
| `INFO replication` | Role, replica links, offsets, lag | Giám sát nguy cơ mất ghi/failover |
| Sentinel logs | SDOWN, ODOWN, leader vote, promote, switch | Theo dõi false positive/flapping |
| Java connection metrics | Reconnect count, exception, primary URI changes | Đo mức app thực sự chịu ảnh hưởng |
| API/worker p95/p99 | Thời gian khôi phục workflow | Điều kiện business-ready |
| RDB/AOF/backup metrics | Bảo vệ dữ liệu khi nhiều node hỏng | Sentinel không thay persistence |
| Disk/network/CPU/memory | Overload, timeout giả, replica lag | Tránh chẩn đoán nhầm crash với nghẽn |

### Những alert đáng có

- Không đạt `CKQUORUM` hoặc thiếu số Sentinel khỏe.
- Primary SDOWN/ODOWN lặp lại nhiều lần (*flapping*).
- Không có replica đủ điều kiện promotion, hoặc replica lag vượt ngưỡng.
- Java reconnect liên tục sau `+switch-master`.
- Tỉ lệ `READONLY`/connection timeout tăng hoặc p99 API vượt SLO.
- Failover kéo dài hơn ngưỡng được phê duyệt.
- Backup lỗi, AOF/RDB lỗi hoặc data disk sắp hết dung lượng.

**Theo dõi số lần failover không đủ**: một failover trông thành công nhưng gây mất write đã ACK hoặc phát sinh retry trùng vẫn là sự cố nghiêm trọng với ứng dụng.

## 21. Các tình huống lỗi và kết quả kỳ vọng

| Tình huống | Điều Sentinel có thể làm | Điều ứng dụng phải làm |
| --- | --- | --- |
| Primary crash, replicas khỏe, đủ phiếu | Phát hiện, bầu leader, promote replica | Reconnect primary mới, kiểm unknown writes |
| Mất một Sentinel trong nhóm ba | Hai Sentinel còn lại có thể giữ majority | Tiếp tục; khôi phục Sentinel, theo dõi quorum |
| Chỉ còn một Sentinel trong nhóm ba | Không đủ majority cho failover mới | Cảnh báo; không kỳ vọng failover tự động |
| Primary bị cô lập khỏi majority nhưng vẫn nhận traffic cũ | Có thể promote primary mới ở phía majority | Chặn/giới hạn write cũ, xử lý split-brain/idempotency |
| Không có replica đủ điều kiện | Failover không hoàn tất | Khôi phục replica hoặc dùng runbook thủ công |
| Replica bị lag cao | Có thể bị loại/không phù hợp để promote | Đo RPO, xác minh dữ liệu trên primary mới |
| Java chỉ biết một Sentinel bị hỏng | Không khám phá được topology dù hệ còn khỏe | Cấu hình nhiều Sentinel endpoints |
| NAT công bố IP không route được | Sentinel vẫn báo địa chỉ theo hiểu biết của nó | Sửa announce/network và kiểm từ Java |
| Sentinel config read-only | Không lưu được thay đổi topology/epoch đúng cách | Cấp writable runtime volume, kiểm log |
| Server Redis trả `PING` nhưng Java lỗi | Sentinel failover có thể đã hoàn tất | Điều tra client pool, auth, DNS, TLS và API readiness |
| Mất toàn zone chứa nhiều thành phần | Có thể thiếu majority hoặc replica | Thiết kế failure domain/DR ngoài zone |

## 22. Sentinel không giải quyết những bài toán nào?

**Không có sharding:** mỗi nhóm Sentinel chỉ quản lý một primary và các replica. Nếu dung lượng/keyspace lớn hơn một máy hoặc cần scale write theo nhiều shard, cần xem Redis Cluster hoặc kiến trúc phân vùng do ứng dụng quản lý.

**Không bảo đảm zero data loss:** replication bất đồng bộ, split-brain, crash và mất response vẫn có thể gây mất hoặc trùng hiệu ứng. RDB/AOF, backup, replication policy và idempotency là lớp bổ sung.

**Không thay circuit breaker hay retry policy:** Java vẫn cần phát hiện lỗi kết nối, giới hạn retry, deadline và xử lý unknown outcomes. Retry vô hạn trong thời gian failover có thể biến gián đoạn ngắn thành retry storm.

**Không làm durability cho hệ thống ngoài Redis:** `MULTI/EXEC`, Lua/Functions và Sentinel không tạo distributed transaction với PostgreSQL/Kafka/HTTP. Cần outbox/saga hoặc giao thức nghiệp vụ phù hợp.

**Không thay nguồn backup:** có ba replica trên cùng một storage hỏng không giúp restore dữ liệu đã bị xóa nhầm đồng loạt.

## 23. Quy trình triển khai từng bước

Một checklist triển khai ban đầu có thể như sau:

1. **Xác định yêu cầu:** RTO/RPO, dữ liệu có thể tái tạo, lượng write, chấp nhận consistency sau failover.
2. **Thiết kế topology:** primary + ít nhất một replica, ba Sentinel ở failure domain phù hợp, network mở đúng hướng.
3. **Thiết lập replication:** xác nhận `ROLE` và `INFO replication` trên tất cả data nodes.
4. **Cấu hình Sentinel:** tên nhóm, quorum, `down-after-milliseconds`, `failover-timeout`, `parallel-syncs`, writable config.
5. **Cấu hình bảo mật:** ACL/TLS và credential riêng cho Sentinel/app/data nodes nếu cần.
6. **Kiểm tra discovery:** từ nhiều Sentinel chạy `SENTINEL GET-MASTER-ADDR-BY-NAME`, `SENTINEL REPLICAS`, `CKQUORUM`.
7. **Kết nối Java:** dùng Sentinel-aware client, cấu hình nhiều endpoints, xác minh read/write trên key lab.
8. **Thử failover trong staging:** dùng runbook có cho phép, ghi timeline, lỗi và duplicate, không gây lỗi production.
9. **Kiểm tra RPO:** đối soát external ACK ledger, TTL/Streams và side effects.
10. **Kiểm tra RTO:** từ fault T0 tới Java API/worker ổn định theo SLO.
11. **Triển khai observability:** logs, metrics, alert cho quorum, replica lag, reconnect, backup và business readiness.
12. **Diễn tập định kỳ:** mất primary, mất Sentinel, network partition, restore backup và sự cố nhiều miền lỗi.

### Thao tác failover chủ động

Redis có lệnh quản trị:

```redis
SENTINEL FAILOVER mymaster
```

Lệnh này yêu cầu thử failover **không cần đợi master được đánh giá objectively down**, thường dùng cho tình huống được phép như diễn tập/chuyển vai có kiểm soát. **Chỉ thực hiện trên Redis lab hoặc production khi có runbook và phê duyệt rõ ràng**; không dùng để “xem lệnh có chạy không” trên hệ thống đang phục vụ người dùng.

Các lệnh `SENTINEL RESET`, `SENTINEL FLUSHCONFIG` và việc sửa file runtime cũng có thể ảnh hưởng topology/epoch; không dùng chúng để “xóa báo lỗi” khi chưa hiểu trạng thái.

## 24. Bài thực hành trên Redis thử nghiệm

### Bài A — Vẽ topology và đánh giá failure domain

Thiết kế một nhóm Redis có một primary, hai replicas, ba Sentinels. Đặt trên ba máy độc lập. Vẽ đường kết nối từ hai Java instances tới Sentinel và primary.

Trả lời:

- Mất máy A chứa primary + Sentinel S1 có còn hai Sentinel đủ majority và replica khỏe không?
- Mất network giữa site 1 và site 2 có tạo hai vùng cùng ghi không?
- Có thể triển khai ba Sentinels trên một máy rồi báo “chịu được mất máy” không? Vì sao?

### Bài B — Phân biệt quorum và majority

Một nhóm có 5 Sentinel và `quorum = 2`. Một network partition chia 2 Sentinel và 3 Sentinel.

1. Hai Sentinel ở phân vùng nhỏ cùng thấy primary down; họ có thể đạt đánh giá ODOWN không?
2. Hai Sentinel này có đủ phiếu bầu leader không?
3. Nhóm ba Sentinel có thể tiến hành failover trong điều kiện nào?
4. Nếu cấu hình quorum thành 4, điều gì xảy ra khi chỉ còn ba Sentinel đồng thuận?

**Đáp án định hướng:** quorum để xác định ODOWN, còn failover cần quyền bầu dựa trên majority và quorum. Không đồng nhất 2 với 3 phiếu.

### Bài C — Quan sát trạng thái mà không gây sự cố

Chạy trên Redis lab:

```bash
redis-cli -h 10.0.10.11 -p 26379 SENTINEL MASTER mymaster
redis-cli -h 10.0.10.11 -p 26379 SENTINEL REPLICAS mymaster
redis-cli -h 10.0.10.11 -p 26379 SENTINEL CKQUORUM mymaster
```

Trong bài thực tế, **thay IP bằng địa chỉ lab có thật**. Xác định primary, số replica, cờ trạng thái và khả năng quorum. So sánh kết quả từ S1/S2/S3: thông tin có trùng khớp không?

### Bài D — Diễn tập failover có giám sát

Chỉ trên staging/lab được phép:

1. Ghi key marker và log ACK vào hệ thống độc lập.
2. Kiểm tra Java Lettuce kết nối qua Sentinel, gọi `GET`/`SET` theo nhịp.
3. Dùng runbook tác động primary hoặc lệnh failover quản trị phù hợp.
4. Quan sát event `+sdown`, `+odown`, `+switch-master` theo tình huống.
5. Ghi T0, thời điểm promote, Java reconnect và API business-ready.
6. Đối soát mọi write đã ACK với primary mới.
7. Cho node cũ quay lại, xác nhận role và replication không tự tạo thêm primary cũ.

Không tạo sự cố production cho bài này.

### Bài E — Rủi ro dữ liệu khi retry

Giả định Java gửi `INCR payment:attempts` tới primary, nhận timeout; Sentinel sau đó promote replica chưa nhận write.

- Những trạng thái nào có thể xảy ra với counter?
- Tại sao retry một `INCR` không đảm bảo kết quả đúng một lần?
- Cần `operationId`/dedup và transaction ở nguồn dữ liệu nào?
- Vì sao `WAIT 1 1000` không thể coi là cam kết zero data loss tuyệt đối?

### Bài F — Chẩn đoán không reconnect sau failover

Redis đã promote B, nhưng Java vẫn dùng endpoint A. Xác định các bước kiểm tra:

1. Client có sử dụng Sentinel discovery hay chỉ hardcode IP?
2. Tên nhóm `mymaster` có khớp `sentinel monitor` không?
3. Java có đủ Sentinel endpoints và có thể kết nối tới các endpoint đó?
4. Địa chỉ B Sentinel trả có route qua Docker/NAT/firewall tới Java không?
5. Client/pool có retry/backoff/topology refresh phù hợp không?
6. Auth/ACL/TLS trên B có khớp cấu hình app?
7. API business-ready sau khi sửa có đạt p95/p99 mục tiêu?

## 25. Câu hỏi tự đánh giá

1. Bốn vai trò chính của Sentinel là gì?
2. Sentinel có lưu dữ liệu ứng dụng giống Redis primary không?
3. Redis Sentinel và Redis Cluster khác nhau ở mục tiêu sharding và failover như thế nào?
4. Tại sao phải có replication trước khi Sentinel có thể promote replica?
5. `SDOWN` và `ODOWN` khác nhau ở mức đồng thuận nào?
6. Với 5 Sentinel, quorum=2, vì sao hai Sentinel không đủ để tự failover?
7. `down-after-milliseconds` có phải giới hạn RTO tối đa không?
8. Một Sentinel leader được bầu để tránh vấn đề gì?
9. `replica-priority 0` ảnh hưởng lựa chọn replica ra sao?
10. Replica offset phản ánh thông tin gì trong việc chọn ứng viên?
11. Tại sao primary đã ACK một write nhưng write có thể mất sau failover?
12. Mô tả một split-brain do network partition.
13. `min-replicas-to-write` có biến replication thành đồng bộ không?
14. Vì sao Java phải hỗ trợ Sentinel discovery thay vì hardcode primary IP?
15. `SENTINEL GET-MASTER-ADDR-BY-NAME` trả địa chỉ của ai?
16. Sentinel có phải proxy chuyển tiếp dữ liệu `GET`/`SET` không?
17. Cần kiểm tra gì nếu Sentinel công bố IP Docker không thể route?
18. Vì sao config Sentinel phải writable?
19. `SENTINEL CKQUORUM` có chứng minh replica chứa mọi write không?
20. Những chỉ số nào chứng minh business RTO đạt yêu cầu?
21. Làm thế nào đo lost ACKed writes sau failover?
22. Vì sao operationId/idempotency vẫn quan trọng với Redis Sentinel?
23. Với Redis Stream, cần kiểm tra thêm những trạng thái nào sau failover?
24. Khi nào cần Redis Cluster thay Sentinel?
25. Vì sao ba Sentinel trên cùng một VM không cung cấp HA trước lỗi VM?

## 26. Kết luận

**Redis Sentinel** cung cấp bốn khả năng quan trọng cho nhóm primary–replica: **monitoring**, **notification**, **automatic failover** và **configuration discovery**. Nhiều Sentinel phối hợp nhận diện primary lỗi qua `SDOWN`/`ODOWN`, đạt **quorum** và **majority**, bầu leader, chọn replica đủ điều kiện rồi chuyển vai và công bố địa chỉ primary mới.

Để kiến trúc thực sự khả dụng cao, cần **failure domains độc lập**, replica theo dõi được, Sentinel config bền và writable, network/ACL/TLS đúng, và **Java client có hỗ trợ Sentinel**. Đặc biệt, Sentinel **không tự bảo đảm zero data loss**, không sharding dữ liệu, không thay backup, không làm transaction xuyên dịch vụ và không khiến retry không idempotent trở nên an toàn.

Đánh giá thành công bằng hai nhóm bằng chứng: **RTO từ sự cố tới API/worker phục vụ ổn định**, và **RPO từ nhật ký write đã ACK độc lập được đối soát sau failover**. Khi hai thước đo, tải hệ thống, bảo mật và runbook khôi phục đạt yêu cầu nghiệp vụ, Sentinel mới thực sự đóng góp vào độ tin cậy của Redis trong hệ thống Java.

### Tài liệu tham khảo

- Redis Docs — [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/).
- Redis Docs — [Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).
- Redis Docs — [High availability](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/): quorum, leader election, failover và các trường hợp phân vùng mạng.
- Redis command reference — [SENTINEL](https://redis.io/docs/latest/commands/sentinel/), [ROLE](https://redis.io/docs/latest/commands/role/), [INFO](https://redis.io/docs/latest/commands/info/).
- Redis Docs — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).
- Redis Docs — [Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/), [WAIT](https://redis.io/docs/latest/commands/wait/).

