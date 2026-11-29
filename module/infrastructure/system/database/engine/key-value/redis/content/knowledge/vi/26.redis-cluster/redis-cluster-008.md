# Failover, vùng lỗi và khả năng phục vụ khi mất nút trong Redis Cluster

## 1. Bài toán: một node Redis biến mất thì ứng dụng còn phục vụ được không?

Một nền tảng học tập Java dùng Redis để lưu cache bài giảng, String/Hash hồ sơ, Set quyền tạm thời, Sorted Set bảng xếp hạng, Streams, TTL và bộ đếm. Ban đầu hệ có một Redis primary và replica. Khi dữ liệu/QPS lớn hơn khả năng của một primary, nhóm triển khai **Redis Cluster** để phân bố các key vào nhiều primary và có replica cho từng primary.

Đang giờ cao điểm, một máy chủ bị mất điện. Những câu hỏi cần trả lời không chỉ là “Redis có tự chuyển primary không?”:

- Node lỗi là **primary** hay **replica**? Nó đang giữ những hash slots nào?
- Các replica của primary đó có còn hoạt động trên **vùng lỗi khác** không?
- Cluster còn đủ **đa số primary có quyền biểu quyết** để bầu chọn không?
- Những slots bị ảnh hưởng có được primary mới phục vụ trở lại không?
- Java client có kịp cập nhật slot map, xử lý `MOVED`/`ASK`/timeout không?
- Những write nhận `OK` trước khi node chết có thể bị mất không?
- Nếu chỉ mất một availability zone, toàn bộ dịch vụ còn đáp ứng SLO/RPO không?

**Chủ đề trực tiếp của bài là “Failover, vùng lỗi và khả năng phục vụ khi mất nút” trong chương Redis Cluster**, thuộc module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Nội dung kết nối kiến thức String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, clustering, Java clients và chẩn đoán hiệu năng để giải quyết một sự cố phân tán thực tế.

### Mục tiêu học tập

Sau bài này bạn có thể:

1. Đọc topology primary–replica, slot ownership và failure domains.
2. Giải thích `PFAIL`, `FAIL`, thời điểm mất node và cơ chế bỏ phiếu failover.
3. Phân biệt lỗi replica, lỗi primary, mất cả shard, network partition và mất cả AZ.
4. Chọn cách đặt replica để không đồng thời mất primary và replica khi một vùng lỗi hỏng.
5. Phân tích `cluster-require-full-coverage`, minority partition và khả năng phục vụ những slots còn sống.
6. Phân biệt failover **khả dụng** với replication **bền vững**; hiểu async replication, RPO và nguy cơ mất write.
7. Dùng `CLUSTER INFO`, `CLUSTER NODES`, `CLUSTER SHARDS`, `INFO replication` và các chỉ số giám sát.
8. Viết Java Cluster-aware client có refresh topology, phân loại retry và kiểm tra end-to-end recovery.
9. Thiết kế lab/chaos test có giới hạn và runbook xử lý sự cố an toàn.

## 2. Redis Cluster: 16.384 hash slots và nhiều primary

Redis Cluster chia keyspace theo **16.384 hash slots**, đánh số từ 0 đến 16.383. Với một key thông thường:

\[
\text{slot}=\operatorname{CRC16}(\text{key})\bmod 16384
\]

Mỗi slot ở một thời điểm được gán cho một **primary** theo topology cluster. Replica của primary đó lưu bản sao những dữ liệu thuộc primary ấy. Khác mô hình standalone+Sentinel, Cluster vừa **sharding** vừa có **replication và failover** trong mỗi nhóm primary–replica.

```text
                                  Redis Cluster
                    16.384 slots phân cho 3 primary

             +-------------------+-------------------+
             |                   |                   |
         Primary A           Primary B           Primary C
        slots 0..5460      slots 5461..10922    slots 10923..16383
             |                   |                   |
         Replica A           Replica B           Replica C
         (khác AZ)           (khác AZ)           (khác AZ)
             |                   |                   |
             +---------- cluster gossip/bus ----------+

Java Cluster client:
  key -> CRC16 slot -> primary hiện giữ slot
  failover/reshard -> cập nhật routing topology
```

Trong ví dụ có ba primary và ba replica, mất primary B có thể được phục hồi nếu replica B đủ điều kiện được promote và cluster còn đa số primary có quyền biểu quyết. Khi đó **một primary mới** tiếp quản slots 5461..10922.

### 2.1. Replica không chia đôi dữ liệu của primary

Thêm Replica A **không** làm các slots của Primary A bị chia đôi. Replica A giữ bản sao dataset thuộc Primary A, nhằm dự phòng và có thể phục vụ read được định tuyến phù hợp. Nếu Primary A là hot shard do một key nóng, một replica có thể hỗ trợ một phần read load, nhưng **không chuyển các write của hot key sang replica**.

### 2.2. Cluster không có một primary duy nhất cho mọi key

Một Java service không thể dùng một Redis URI cố định tới A và kỳ vọng `SET course:42 ...`, `HSET profile:42 ...`, `XADD stream:42 ...` của mọi slot đều thành công. Client cần **Cluster-aware routing** hoặc theo redirect từ Redis.

| Triển khai | Data ownership | Chuyển primary khi lỗi | Client thường dùng |
|---|---|---|---|
| Standalone Redis | Một server | Không tự failover | RedisClient/Jedis standalone |
| Primary + replicas thuần | Một primary, bản sao | Không tự động chỉ nhờ REPLICAOF | Client topology riêng |
| Redis Sentinel | Một primary cho mỗi nhóm được Sentinel quản lý | Sentinel điều phối | Sentinel-aware |
| **Redis Cluster** | **Nhiều primaries, mỗi primary giữ một tập slots** | **Cluster election theo shard** | **Cluster-aware** |

**Không dùng Redis Sentinel master name để giải quyết việc định tuyến 16.384 slots.** Đó là hai mô hình topology khác nhau.

## 3. Vùng lỗi (failure domain) là gì?

Một failure domain là nhóm tài nguyên có thể **cùng hỏng bởi một nguyên nhân**: cùng máy vật lý, rack, công tắc mạng, nguồn điện, hypervisor, Kubernetes node, availability zone (AZ), trung tâm dữ liệu hoặc cấu hình chung.

Hai Redis processes chạy trên hai cổng khác nhau của cùng một VM là **hai processes**, không phải hai failure domains độc lập.

### 3.1. Bốn tầng lỗi và phạm vi ảnh hưởng

| Tầng | Sự cố điển hình | Nếu primary và replica cùng tầng |
|---|---|---|
| Process | Redis process bị crash | Có thể chỉ mất một process |
| Host/VM | Máy/OS/hypervisor chết | **Mất đồng thời** primary và replica cùng host |
| Rack/network | ToR switch hoặc uplink đứt | Mọi node sau switch có thể mất kết nối |
| AZ/datacenter | Điện, mạng hoặc dịch vụ vùng gặp lỗi | **Mất tất cả node trong AZ** |

Với cluster đặt sáu Redis nodes trên ba AZ, mục tiêu thường là chịu được **một AZ mất hoàn toàn** mà vẫn còn đa số primary và replica cho mỗi primary bị mất.

### 3.2. Anti-pattern: primary và replica cùng AZ

```text
AZ-A: Primary A + Replica A
AZ-B: Primary B + Replica B
AZ-C: Primary C + Replica C
```

Nếu AZ-A mất, cả Primary A và Replica A cùng chết. Cluster không còn bản sao sẵn sàng để tiếp quản slots của A, dù AZ-B/C còn khỏe. Đây là lỗi bố trí **correlated failure**, không phải lỗi cú pháp `CLUSTER FAILOVER`.

### 3.3. Bố trí vòng chéo trên ba AZ

Với ba primary (A/B/C) và ba replica tương ứng (Ra/Rb/Rc), có thể bố trí:

```text
AZ-1: Primary A  + Replica C
AZ-2: Primary B  + Replica A
AZ-3: Primary C  + Replica B

Nếu AZ-1 mất: A chết, Replica A còn ở AZ-2.
Nếu AZ-2 mất: B chết, Replica B còn ở AZ-3.
Nếu AZ-3 mất: C chết, Replica C còn ở AZ-1.
```

Như vậy sau khi một AZ mất, còn **hai trong ba primary ban đầu** và bản sao của primary đã mất trên AZ khác; về nguyên tắc cluster có thể bầu primary thay thế cho shard đó, nếu các điều kiện failover khác đáp ứng.

**Đây là thiết kế placement, không phải lời hứa RTO/RPO bằng 0.** Node còn sống phải đủ CPU/RAM/network để chịu tải sau khi promotion, Sentinel/Cluster links phải hoạt động và client phải refresh topology.

### 3.4. Quorum không sửa được placement sai

Một cluster có thể còn đủ đa số để bỏ phiếu nhưng **không có replica cho shard vừa mất**. Khi đó không có ứng viên bảo đảm tiếp tục phục vụ những slots ấy. Ngược lại, một replica vẫn còn dữ liệu nhưng network partition khiến nó không đạt điều kiện bầu chọn cũng không thể tự promote an toàn.

Độ sẵn sàng cần đồng thời:

\[
\text{Availability}
\Rightarrow
\text{replica alive}
\land \text{majority voting}
\land \text{reachable clients}
\land \text{sufficient resources}
\]

Đây là mô hình điều kiện minh họa, không phải một công thức tính xác suất availability. Kiểm chứng bằng failure injection theo từng vùng lỗi.

## 4. Phát hiện lỗi: PFAIL trước, FAIL sau

Redis Cluster nodes liên lạc qua **cluster bus**, trao đổi gossip và trạng thái peer. Khi một node không phản hồi trong ngưỡng nhất định, node quan sát có thể đánh dấu nó:

- **`PFAIL`** (possible failure): nhận định **cục bộ** rằng một node có thể đã lỗi.
- **`FAIL`**: failure state được cluster nhận diện sau quá trình trao đổi failure reports và điều kiện đa số masters theo giao thức.

### 4.1. cluster-node-timeout

Trong cấu hình cluster:

```conf
cluster-enabled yes
cluster-node-timeout 15000
```

`cluster-node-timeout` tính bằng **mili-giây**. Ví dụ 15.000 ms quy định ngưỡng cơ sở để node coi peer thiếu phản hồi là có khả năng lỗi, đồng thời ảnh hưởng logic failover và các timeout liên quan.

**Không suy ra “cứ đúng 15 giây thì primary mới sẵn sàng”.** Từ lỗi vật lý tới ứng dụng phục hồi còn có detection, propagation, election, promotion, gossip, client refresh và reconnect. Thời gian thực tế có thể lâu hơn.

### 4.2. Một node nghĩ PFAIL chưa đủ để cả cluster đổi chủ slot

```text
T0   Primary A bị mất network
T1   Primary B nghi ngờ A: PFAIL
T2   Primary C cũng báo A không reachable
T3   Các primary đủ điều kiện xác nhận trạng thái lỗi: FAIL
T4   Replica A đủ điều kiện bắt đầu election
T5   Replica A được đa số primary bỏ phiếu: promote
T6   Slot ownership/topology được truyền tới các peers và clients
```

Trạng thái PFAIL/FAIL có thể được quan sát bằng:

```bash
redis-cli -p 7000 CLUSTER NODES
```

Trong kết quả, các flags như `fail?` (possible fail/PFAIL) hoặc `fail` thể hiện trạng thái được node trả lời quan sát, không nhất thiết là một sự thật đồng thời trên mọi node tại cùng thời điểm.

### 4.3. Network partition khác process crash

Một primary có thể vẫn chạy, nhưng mất liên lạc với phần lớn cluster do network partition. Những node phía còn lại có thể thấy nó PFAIL/FAIL và tiến hành failover theo quorum. Đây là lý do Redis Cluster cần cơ chế đa số và không cho mọi phân vùng tự lập primary nhận ghi vô hạn.

**Không dùng PING tới một node riêng lẻ làm bằng chứng cluster vẫn healthy.** Node có thể trả PONG cho Java nhưng đã mất quorum/slot authority để xử lý write an toàn.

## 5. Election và replica promotion: ai được phép thay primary?

Trong Redis Cluster, **các primary có quyền bỏ phiếu**, các replica là **ứng viên** được promote. Khi primary được xác nhận lỗi, một replica đủ điều kiện sẽ thử thực hiện failover election và cần nhận được đa số số phiếu từ các primaries có quyền bỏ phiếu trong cấu hình cluster.

Điều kiện ứng viên thường liên quan đến:

- Nó thực sự là replica của primary bị lỗi.
- Nó có dữ liệu replication đủ mới theo giới hạn cấu hình.
- Nó được cho phép failover (không cấu hình tắt replica failover).
- Nó có thể giao tiếp với những primary còn sống để xin phiếu.
- Nó đáp ứng điều kiện ưu tiên/offset/rank và epoch của thuật toán.

### 5.1. Đa số primaries không bằng đa số tổng nodes

Ví dụ cluster có **3 primary + 3 replica**:

- Majority của **3 primaries** là **2**.
- Không phải “có 3 trong 6 Redis nodes còn sống là đủ”.
- Replica có dữ liệu không thể một mình quyết định trở thành primary nếu không đạt điều kiện bầu chọn tự động.

Ví dụ cluster có **5 primaries**:

- Đa số là 3 trong 5.
- Mất ba primaries ở cùng phân vùng có thể phá điều kiện bầu chọn cho các phần còn lại, bất kể số replica sống trên một phía.

### 5.2. Replica có offset mới hơn thường có lợi thế

Hai replicas của cùng primary có thể nhận dữ liệu đến những replication offsets khác nhau:

```text
Primary A offset=2000000 (trước lỗi)
Replica A1 offset=1999900
Replica A2 offset=1970000
```

Replica A1 thường là ứng viên tốt hơn về độ mới; thuật toán failover có tính đến độ ưu tiên/rank và replication offset. Tuy nhiên, không được tuyên bố chỉ cần offset cao nhất là **chắc chắn** được promote: còn phụ thuộc quyền bỏ phiếu, mạng, replica priority và nhiều điều kiện khác.

### 5.3. Epoch/fencing của chủ sở hữu slot

Redis Cluster sử dụng **configuration epochs** để phân giải những thông tin slot ownership có thể xung đột sau election/failover. Khi primary mới được chọn, thông tin epoch/slots được lan truyền và các node phải hội tụ về chủ sở hữu hợp lệ.

Đây là cơ chế nội bộ quan trọng, nhưng **không thay thế fencing ở hệ thống ngoài Redis**. Ví dụ một worker cũ giữ lease rồi ghi vào database ngoài Redis sau khi bị mất slot/primary, application vẫn phải thiết kế token/version/idempotency phù hợp.

### 5.4. Trường hợp không có ứng viên

Nếu primary A chết và **mọi replica của A cũng chết**, cluster không thể tự tạo dữ liệu của A từ một replica thuộc shard B/C: các replica ấy không giữ dữ liệu slots của A. Cần khôi phục node, backup/restore theo kế hoạch hoặc thay topology bằng quy trình có quyền quản trị.

Nếu replica A còn sống nhưng ở **minority partition** không đủ kết nối/votes, nó cũng không thể tự động đảm bảo được promote hợp lệ ngay lúc đó.

## 6. Timeline từ lỗi máy đến client phục hồi

```mermaid
sequenceDiagram
    participant App as Java Cluster client
    participant PA as Primary A (lỗi)
    participant PB as Primary B (bỏ phiếu)
    participant PC as Primary C (bỏ phiếu)
    participant RA as Replica A
    App->>PA: SET key thuộc slot A
    Note over PA: A mất kết nối / crash
    PA--xApp: Timeout / connection reset
    PB->>PB: Đánh dấu PFAIL rồi FAIL khi đủ báo cáo
    PC->>PC: Xác nhận lỗi A
    RA->>PB: Xin phiếu election
    RA->>PC: Xin phiếu election
    PB-->>RA: Vote theo điều kiện
    PC-->>RA: Vote theo điều kiện
    RA->>RA: Promote thành primary
    RA-->>PB: Quảng bá slot ownership và epoch
    RA-->>PC: Quảng bá slot ownership và epoch
    App->>PB: Request tới slot A (topology cũ)
    PB-->>App: MOVED tới primary mới (khi đã biết)
    App->>RA: Thử lại theo routing/idempotency policy
```

Đây là **timeline khái niệm**, không bảo đảm từng message, thời gian hay thứ tự sự kiện nội bộ đúng hệt trên mọi Redis version. Lỗi client có thể là timeout, `CLUSTERDOWN`, `TRYAGAIN`, `READONLY` hoặc redirect tùy thời điểm/topology.

### 6.1. Các mốc đo thời gian

```text
t0: Primary A không thể phục vụ write
t1: Peers quan sát PFAIL
t2: Peers xác nhận FAIL
t3: Replica A có đủ phiếu và promote
t4: Topology cho slot A hội tụ
t5: Java client ghi thành công trở lại trên slot A
```

\[
\mathrm{FailoverTime}=t_3-t_0
\qquad
\mathrm{ClientRecoveryTime}=t_5-t_0
\]

**Client recovery thường quan trọng hơn thời điểm election kết thúc**. Nếu client giữ cache slot mapping sai, endpoint không reachable hoặc connection pool chưa refresh, Redis có thể đã có primary mới mà ứng dụng vẫn trả 5xx.

### 6.2. Những thứ có thể vẫn hoạt động trong lúc A lỗi

Khi cluster còn đủ majority, các primary B/C vẫn giữ những slots riêng. Tùy cấu hình **full coverage**, lệnh cho các slots này có thể:

- bị chặn theo chính sách toàn cluster dù B/C khỏe;
- hoặc tiếp tục được phục vụ trên phần slot coverage còn lại nếu cho phép partial availability.

Phân tích kỹ chính sách này ở phần sau. **Không đồng nhất một shard mất với mọi primary ngừng chạy**, và cũng không hứa các slots khỏe luôn phục vụ bất kể cấu hình.

## 7. Ma trận sự cố: mất một node khác mất cả shard

Giả sử Cluster có Primary A/B/C, mỗi primary có một replica Ra/Rb/Rc, đặt chéo các AZ. Để đánh giá chính xác, cần tách **mất một tiến trình**, **mất slot ownership**, **mất quorum** và **mất khả năng kết nối của client**.

| Sự cố | Tình trạng dữ liệu/slots | Có thể tự failover? | Ảnh hưởng tới client |
|---|---|---|---|
| Replica A chết, Primary A còn khỏe | Slots của A vẫn có primary | Không cần promote | Ghi/đọc primary vẫn chạy; mất một lớp dự phòng |
| Primary A chết, Replica A khỏe và có quorum | Có bản sao của slots A | **Có thể** promote Ra | Các requests slots A lỗi tạm; hồi phục sau election/topology refresh |
| Primary A và Replica A cùng chết | Không có bản sao trực tuyến cho slots A | Không có ứng viên A | Slots A không phục vụ tới khi phục hồi có dữ liệu |
| Primary A chết, Replica A ở minority partition | Ra có dữ liệu nhưng không đủ phiếu | Có thể **không** promote | Phần dữ liệu slots A gián đoạn |
| Mất một AZ theo bố trí chéo, còn 2/3 primaries | Mỗi primary mất còn replica ở AZ khác | Có thể phục hồi với điều kiện bầu chọn | Có outage tạm trong shards bị ảnh hưởng |
| Mất AZ chứa đồng thời primary A + Replica A | Không còn live copy cho A | Không thể promote A | Slots A unavailable; có thể ảnh hưởng toàn cluster theo policy |
| Mất phần lớn primaries | Thiếu đa số phiếu | Failover tự động bị ngăn | Cluster có thể từ chối write ngay cả với node còn chạy |
| Chỉ client mất mạng tới primary, cluster vẫn khỏe | Cluster có thể chưa coi primary lỗi | Không nhất thiết failover | Client timeout; không tự promote |
| Một primary bị quá tải nhưng vẫn phản hồi | Khả năng failover không rõ | Không bảo đảm | Latency/timeout cao, cần tìm hot shard |

**Không tuyên bố “mất một node thì hệ tự động không gián đoạn”.** Redis Cluster có thể **khôi phục tự động**, nhưng trong quá trình phát hiện lỗi, bầu chọn và cập nhật route vẫn có thời gian gián đoạn. SLA phải đo và thiết kế với khoảng trống này.

### 7.1. Mất replica là tình huống cảnh báo mức dự phòng

Khi Ra chết còn A sống, các request tới A vẫn có primary để phục vụ. Nhưng rủi ro trở nên **cao hơn**: nếu A tiếp tục chết trước khi có replica khác đủ mới, dữ liệu của shard đó có thể không còn bản sao. Vận hành cần ưu tiên bổ sung/rebuild replica và không xem `cluster_state:ok` là đủ để bỏ qua cảnh báo.

### 7.2. Mất primary có replica còn sống

Trong lúc Ra chưa được promote, client hỏi A có thể timeout hoặc nhận redirect/cluster error từ các peers chưa hội tụ. Sau election thành công, Ra được công nhận chủ những slots A từng giữ. Java cluster client phải:

1. Làm mới slot map.
2. Kết nối primary mới.
3. Xử lý lệnh in-flight theo tính chất idempotency.
4. Không để các pool/socket cũ tiếp tục ghi vào A nếu nó quay lại thành replica.

### 7.3. Mất toàn bộ một shard

Khi cả primary và replica của một shard mất, các nodes khác không tự “copy” các key slots đó từ nơi không giữ dữ liệu. Nếu policy cho phép phục vụ các slots còn sống, đó là **partial availability**, không phải khôi phục slots đã mất. Muốn khôi phục shard đó cần dữ liệu/source of truth/backup thích hợp.

## 8. cluster-require-full-coverage: một slot mất có làm toàn cluster dừng?

Redis Cluster có cấu hình:

```conf
cluster-require-full-coverage yes
```

Với lựa chọn mặc định này, cluster có thể chuyển sang trạng thái không phục vụ **các truy vấn thông thường** khi có hash slots không được phục vụ/bao phủ, nhằm tránh trả một phần dữ liệu khiến ứng dụng tưởng toàn cluster vẫn đầy đủ.

Nếu đặt:

```conf
cluster-require-full-coverage no
```

Redis có thể tiếp tục phục vụ những hash slots vẫn có node hợp lệ trong tình huống **thiếu coverage**, thay vì ngừng toàn bộ do một vài slots không phục vụ được.

### 8.1. Hai chính sách khác nhau

| Chính sách | Khi slots của A không còn primary nhưng B/C khỏe, còn đa số |
|---|---|
| `cluster-require-full-coverage yes` | Có thể đánh dấu cluster fail và từ chối queries ở các slots khỏe vì cluster thiếu coverage |
| `cluster-require-full-coverage no` | Có thể tiếp tục xử lý requests cho các slots B/C vẫn được phục vụ; requests tới slots A vẫn lỗi |

**Điều kiện phải hiểu đúng:** đổi sang `no` không thể tạo primary cho slots A, không giải quyết tình trạng **mất majority hoặc network partition** và không bảo đảm mọi command trên phần còn sống được chấp nhận khi cluster bị đánh dấu down vì lý do khác.

### 8.2. Khi nào nên chọn full coverage?

- Hệ phụ thuộc vào việc mọi slot đều truy cập được để hoàn tất một workflow: các request thành công một phần có thể gây trạng thái nghiệp vụ khó giải thích.
- Một ứng dụng phân tán key theo user nhưng giao dịch phải tham chiếu nhiều user/slots; thiếu một vùng có thể khiến kết quả sai hoặc tạo sự bất nhất nghiệp vụ.
- Sản phẩm muốn fail-closed khi không thể bảo đảm cluster đầy đủ.

### 8.3. Khi nào có thể chấp nhận partial availability?

- Cache shard của các user độc lập; mất cache 1/3 users không nên chặn 2/3 users còn lại.
- Read-heavy service có database nguồn để fallback riêng cho missing slots.
- Hệ chấp nhận lỗi có giới hạn ở một phân đoạn và có policy rõ ràng cho `CLUSTERDOWN`/¬reachable slots.

**Lựa chọn là quyết định sản phẩm**, không phải một “mẹo làm Redis HA hơn”. Nếu đặt `no` mà application không có isolation/fallback giữa các nhóm keys, partial success có thể làm vấn đề khó phát hiện.

### 8.4. cluster-allow-reads-when-down là chuyện khác

Redis còn có lựa chọn như:

```conf
cluster-allow-reads-when-down no
```

Trong những triển khai/phiên bản hỗ trợ, bật phục vụ read khi cluster down có thể cho phép đọc trong các trường hợp bình thường cluster từ chối truy vấn, nhưng **nguy cơ đọc stale/inconsistent tăng**. Nó không cho phép các write an toàn khi thiếu majority và không làm một shard đã mất dữ liệu sống lại.

Không trộn lẫn:

- `cluster-require-full-coverage`: chính sách khi một số slots không được bao phủ.
- `cluster-allow-reads-when-down`: chính sách đọc khi toàn cluster được đánh dấu down.
- Quorum: điều kiện cần cho bầu chọn và tránh phân vùng thiểu số nhận ghi vô hạn.

### 8.5. Test chứ không chỉ đọc file cấu hình

Không thể kết luận policy đã phát huy chỉ từ một dòng config. Trong lab tách biệt:

1. Xác nhận cấu hình runtime trên các nodes liên quan.
2. Chọn key K_A thuộc slots A, K_B thuộc slots B.
3. Làm mất A **và replica A** có kiểm soát (chỉ lab).
4. Thử GET/SET K_B và GET/SET K_A.
5. So sánh khi full-coverage yes/no, giữ nguyên quorum/mạng.
6. Ghi lại `CLUSTER INFO`, mã lỗi của từng slot, và latency tại client.

Việc thay các config trên production hoặc cố tình xóa replica để “xem có gì xảy ra” không phải bài lab an toàn.

## 9. Network partition: vì sao minority không thể tự nhận ghi?

Xét ba primary A/B/C và các replicas. Một sự cố mạng chia cluster thành hai nhóm:

```text
Partition 1                 Partition 2
  Primary A                   Primary B
  Replica A (?)               Primary C
  một vài replicas            các replicas khác

       X  mạng bị chia cắt  X
```

Nếu A ở phía **thiểu số** và B/C ở phía **đa số**, hệ phải tránh hai phía cùng cấp primary quyền ghi cho cùng một tập slots mãi mãi. Redis Cluster dùng cơ chế failure detection, majority election và slot configuration epochs để giảm nguy cơ split-brain.

### 9.1. Phía đa số có thể phục hồi

Nếu Replica A nằm ở phía có B/C và dữ liệu đủ hợp lệ, nó có thể nhận phiếu, trở thành primary mới giữ slots A. Client phía B/C sau khi topology hội tụ gửi requests slots A tới Replica A mới.

### 9.2. Phía thiểu số không nên được xem là primary writable an toàn

A có thể còn process và trả PING một lúc nhưng không còn liên lạc với majority. Cluster có cơ chế ngừng nhận các write trên một node không đủ liên lạc/quorum trong tình huống cần thiết. Trong khoảng phát hiện lỗi hữu hạn vẫn có thể tồn tại cửa sổ ghi chưa replicate.

Vì thế **không dùng ping một primary cô lập làm bằng chứng rằng những write trên đó chắc chắn sẽ tồn tại sau khi mạng nối lại**.

### 9.3. Partition healing và old primary rejoin

Sau khi mạng hồi phục, A có thể phát hiện cluster hiện chọn Replica A mới làm primary, rồi được cấu hình thành replica của primary hợp lệ. Những write riêng từng được ACK trên A nhưng không được replication sang bên được chọn **có thể mất** khi nó đồng bộ lại.

Cluster không tự thực hiện merge mọi bản ghi xung đột theo business semantics. Nếu hệ cần sổ cái/đơn hàng chính xác xuyên failover, phải có nguồn dữ liệu chính, idempotency và cơ chế reconciliation.

### 9.4. Không biến failover thành multi-primary bằng lệnh quản trị

Các thao tác như ép node nhận slots, `CLUSTER FAILOVER TAKEOVER` hoặc can thiệp node config có thể vượt qua những cơ chế bảo vệ khi sử dụng sai ngữ cảnh. **Không dùng trong sự cố chưa phân tích** để “chữa CLUSTERDOWN” vì có thể tạo tình trạng hai node tin mình sở hữu cùng slot.

## 10. Failover không bảo đảm không mất write

Redis Cluster nhân bản dữ liệu từ primary sang replica chủ yếu **bất đồng bộ**. Một write có thể được primary ghi và trả `OK` trước khi replica nhận/applies thay đổi.

```text
T1 Java -> Primary A: INCR views:{42}             (100 -> 101)
T2 Primary A -> Java: (integer) 101
T3 Primary A đột ngột chết trước khi Replica A nhận write
T4 Replica A được promote: vẫn giữ views:{42} = 100
```

Java từng nhận response “101” nhưng primary mới có thể thấy “100”. Redis Cluster failover nhằm phục hồi quyền phục vụ slots, **không tạo bảo đảm synchronous replication mặc định**.

### 10.1. RPO và RTO phải được định nghĩa

- **RPO (Recovery Point Objective):** lượng dữ liệu/thời gian thay đổi chấp nhận có thể mất.
- **RTO (Recovery Time Objective):** khoảng thời gian chấp nhận để phục hồi khả năng phục vụ sau lỗi.

Một ứng dụng cache tái tạo được từ database có thể chấp nhận RPO lớn hơn nhiều so với ledger thanh toán. RTO cho mục tiêu đọc có thể khác RTO ghi của những slots mất primary.

### 10.2. WAIT và WAITAOF tăng điều kiện xác nhận, không thay giao dịch

Redis có `WAIT numreplicas timeout`, cho phép client chờ một số replicas ACK những write trước đó **trên cùng Redis connection**. Một số phiên bản Redis có `WAITAOF` để chờ các điều kiện AOF persistence thích hợp.

```text
Trên connection tới Primary A:
  SET order:{42}:preview ready
  WAIT 1 1000

WAIT reply = 1: một replica đã ACK theo ngữ nghĩa lệnh.
WAIT reply = 0: chưa đủ ACK trong timeout/điều kiện hiện tại.
```

**WAIT không bảo đảm**:

- Mọi replica đã fsync dữ liệu xuống disk.
- Replica đã ACK chắc chắn là node sau này được election chọn.
- Không có dữ liệu bị mất trong mọi dạng failover/network partition.
- Redis và database bên ngoài commit chung một transaction.
- Timeout/connection reset là bằng chứng write chưa thực thi.

Trong Redis Cluster, ứng dụng còn phải bảo đảm `WAIT` được gửi theo đúng connection/node của write, không phát bừa đến một slot/primary khác. Với nhiều writes trải nhiều slots, một lần WAIT trên một node không tự xác nhận tất cả shards.

### 10.3. min-replicas-to-write là write guard, không là synchronous commit

Redis có cấu hình:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

Nó có thể khiến primary từ chối ghi khi không còn đủ replica khỏe theo ngưỡng, nhằm giảm rủi ro nhận write khi không có bản sao phù hợp. Nhưng primary **không đợi replica ACK mỗi write** chỉ vì guard này đã bật.

Với Cluster nhiều shards, guard phải được xem theo mỗi primary và tác động tới availability của từng shard. Thiếu replicas có thể làm API mất khả năng ghi, vì vậy cần cân nhắc SLO và diễn tập khi bảo trì node.

### 10.4. Dữ liệu có thể mất cũng có thể xử lý trùng

Giả sử ứng dụng gửi:

```text
INCR attempts:{user42}
```

Primary thực thi thành công, nhưng response bị mất trong lúc failover. Java retry trên primary mới:

- Nếu write cũ đã được replicate: counter có thể tăng **hai lần**.
- Nếu write cũ không được replicate: counter có thể tăng **một lần**, nhưng không thể biết chỉ từ một timeout.
- Nếu retry tiếp tục lỗi: kết quả vẫn không rõ.

Giải pháp cho nghiệp vụ cần chính xác là **idempotency key/ledger/unique constraint**, yêu cầu business có mã giao dịch duy nhất và đối soát với nguồn dữ liệu có thẩm quyền. Bản thân Cluster không dedup HTTP requests.

### 10.5. Replication, persistence và backup là ba lớp riêng

| Lớp | Giúp giải quyết | Không tự giải quyết |
|---|---|---|
| Replication | Replica có bản sao để failover/đọc | Mất write chưa truyền, xóa nhầm |
| RDB/AOF persistence | Khôi phục dữ liệu Redis từ disk theo policy | Replica failover/định tuyến |
| Backup/restore | Khôi phục khi xóa nhầm/lỗi logic hoặc sự cố lớn | Real-time serving tự động |
| Application ledger/outbox | Đối soát trạng thái giao dịch qua hệ thống | Tự chuyển Redis primary/slots |

Nếu một client `DEL` nhầm key trên primary, lệnh DEL cũng được replicate: **có replicas không nghĩa là có backup**.

## 11. Auto failover, CLUSTER FAILOVER và những lựa chọn nguy hiểm

### 11.1. Auto failover là đường ưu tiên

Khi primary thực sự lỗi, replica đủ điều kiện có thể được chọn tự động. Với cluster ổn định và sự cố được hệ tự xử lý, **không nên ép role bằng tay** chỉ vì vài giây `CLUSTERDOWN`: làm vậy có thể thêm conflict/epoch phức tạp.

### 11.2. Chuyển vai trò có kế hoạch: CLUSTER FAILOVER

Redis Cluster có lệnh (gửi đến replica cần promote):

```text
CLUSTER FAILOVER
CLUSTER FAILOVER FORCE
CLUSTER FAILOVER TAKEOVER
```

| Biến thể | Mục đích chung | Rủi ro |
|---|---|---|
| `CLUSTER FAILOVER` | Switchover có kế hoạch, phối hợp với primary hiện tại khi có thể | Cần kiểm tra replication và client routing |
| `CLUSTER FAILOVER FORCE` | Yêu cầu failover khi primary không phối hợp được, vẫn có điều kiện bầu chọn | Có thể mất write chưa replicate |
| `CLUSTER FAILOVER TAKEOVER` | Ép tiếp quản trong tình huống đặc biệt, bỏ qua một số cơ chế đồng thuận | **Rất nguy hiểm** nếu primary cũ hoặc phân vùng khác còn hoạt động |

**Không thực hành FORCE/TAKEOVER trên production hay lab dùng chung.** Chúng là công cụ điều phối khẩn cấp, không là cách làm cluster “sẵn sàng cao hơn” tự động. Nếu cần disaster recovery qua partition, phải có runbook fencing và đánh giá dữ liệu trước khi thao tác.

### 11.3. Lựa chọn manual failover không phải workaround cho client sai

Nếu Redis đã có primary mới nhưng Java vẫn giữ slot map cũ, lỗi nằm ở **topology refresh của client**, không phải Redis chưa failover. Chạy `CLUSTER FAILOVER` lần nữa có thể làm gián đoạn thêm.

### 11.4. So sánh Redis Sentinel

Redis Sentinel cung cấp failover cho nhóm primary–replica theo logical master name. Redis Cluster quản lý **nhiều nhóm primary–replica và slots**. Trong Cluster, client cần hiểu `MOVED`/`ASK` và tái phân phối slot mapping; không chỉ gọi `SENTINEL get-master-addr-by-name` một lần.

## 12. Placement theo AZ phải tính cả network và capacity

Thiết kế AZ tốt phải giải quyết **hai bài toán**: đặt replicas xa primary về failure domain và bảo đảm các AZ còn lại đủ tài nguyên sau khi một AZ mất.

### 12.1. Topology ban đầu

```text
AZ-A                         AZ-B                         AZ-C
Primary A                    Primary B                    Primary C
Replica C                    Replica A                    Replica B

Slots A                      Slots B                      Slots C
Server load ~40%             Server load ~40%             Server load ~40%
```

Khi AZ-A chết, Replica A tại AZ-B phải trở thành primary mới của Slots A. Trên AZ-B còn Primary B; tổng CPU/RAM/network/connection ở AZ-B có thể tăng mạnh. Không chỉ xét replica được chọn còn process; nó phải **chịu được tải ghi** như một primary.

### 12.2. Failure domains chồng lấn

Ba AZ khác nhau vẫn có thể phụ thuộc chung:

- Một control plane hoặc bộ DNS duy nhất mà app không có fallback.
- Một gateway/NAT hoặc đường kết nối chung.
- Redis credentials/TLS certificate cùng hết hạn.
- Một service discovery bug công bố cùng một địa chỉ sai cho mọi node.
- Quota capacity vùng còn lại không đủ tài nguyên khi promotion.

Do đó phân AZ là **necessary nhưng chưa sufficient** cho HA. Đánh giá single points of failure của application, network, certificate, secret management và logging/monitoring.

### 12.3. Replica migration và khả năng phủ dự phòng

Redis Cluster có cơ chế **replica migration** trong những trường hợp phù hợp, cho phép một replica từ shard dư bản sao chuyển sang theo primary khác thiếu replica. Tùy cấu hình như `cluster-allow-replica-migration` và `cluster-migration-barrier`, tính năng này có thể cải thiện độ phủ dự phòng sau lỗi.

**Không được coi migration là cứu tinh tức thời**:

- Không khôi phục được dữ liệu của shard mất hết mọi bản sao ngay lập tức.
- Cần thời gian để replica mới đồng bộ full/partial.
- Trong lúc di chuyển, topology và ưu tiên failover thay đổi.
- Migration không giải quyết sai thiết kế placement lúc một AZ chết.

### 12.4. Tránh replica chỉ tồn tại trên cùng host

Trên Kubernetes, các pod Redis không tự nhiên được đặt ở các AZ khác nhau chỉ vì đặt tên primary/replica khác nhau. Dùng **node affinity, pod anti-affinity/topology spread constraints**, kiểm soát zone labels và quan sát placement thực tế. Cần chú ý PersistentVolume/StorageClass có thể ràng buộc một AZ, khiến pod không thể tự chạy ở vùng khác khi storage AZ mất.

## 13. Các cấu hình Redis Cluster tác động tới failover và availability

Một đoạn config mẫu cho **một node Cluster** (chỉ minh họa, không áp dụng trực tiếp trên production):

```conf
port 7000
bind 127.0.0.1
protected-mode yes

cluster-enabled yes
cluster-config-file nodes-7000.conf
cluster-node-timeout 15000
cluster-require-full-coverage yes
cluster-allow-reads-when-down no

appendonly yes
```

Node Cluster phải có thư mục riêng và file cấu hình runtime **writable**; `cluster-config-file` lưu trạng thái node/topology được Redis tự quản lý, **không phải file để người vận hành tự tay sửa slot assignments**. Khi có sáu processes trên một máy, mỗi process phải có port, directory và cluster config file riêng.

### 13.1. Các tùy chọn chính

| Tùy chọn | Ý nghĩa cơ bản | Cần tránh |
|---|---|---|
| `cluster-enabled yes` | Bật chế độ Cluster | Bật nhầm trên server standalone đang có dữ liệu thật |
| `cluster-config-file` | File Redis tự ghi về trạng thái cluster node | Dùng chung một file giữa processes |
| `cluster-node-timeout` | Ngưỡng cơ sở failure detection và các thời gian liên quan | Coi là failover completion deadline chính xác |
| `cluster-require-full-coverage` | Chính sách khi slots chưa được phục vụ | Bật no mà app không chịu được partial success |
| `cluster-allow-reads-when-down` | Chính sách đọc khi cluster fail ở các bản hỗ trợ | Nhầm read allowance với write consensus |
| `cluster-replica-validity-factor` | Giới hạn độ cũ của replica ứng viên theo điều kiện failover | Đặt 0/tăng vô hạn mà không đánh giá RPO |
| `cluster-replica-no-failover` | Cấm một replica tự failover trong những kịch bản cấu hình | Vô tình loại hết ứng viên của shard |
| `cluster-migration-barrier` | Ngưỡng bảo vệ replica tối thiểu cho replica migration | Điều chỉnh tùy tiện gây thiếu dự phòng |
| `min-replicas-to-write` | Primary guard dựa trên số replicas khỏe | Đổi consistency lấy write downtime không chủ đích |
| `cluster-announce-ip/port/bus-port` | Địa chỉ/cổng node tự công bố trong Cluster | Quảng bá địa chỉ container/private không reachable |

**Tên cấu hình/giá trị hợp lệ thay đổi theo phiên bản Redis.** Trước khi sửa production, kiểm tra phiên bản, tài liệu tương ứng và đọc giá trị runtime bằng `CONFIG GET` khi tài khoản được cấp quyền.

### 13.2. Replica validity và đánh đổi availability–freshness

Redis Cluster có điều kiện để replica có dữ liệu quá cũ **không được ưu tiên/tự promote**. Một cấu hình như:

```conf
cluster-replica-validity-factor 10
```

liên hệ độ cũ replication với `cluster-node-timeout` theo thuật toán của Redis. Đặt hệ số 0 theo các phiên bản hỗ trợ có thể **bỏ qua giới hạn age check** để tăng cơ hội failover, nhưng cũng tăng nguy cơ promote một replica rất stale và mất nhiều write.

Vì vậy không nói “tăng validity factor luôn tốt”: với dữ liệu cache tái dựng được có thể ưu tiên availability hơn; với dữ liệu nghiệp vụ quan trọng phải hiểu RPO và thiết kế nguồn giao dịch riêng.

### 13.3. Khi không muốn một replica tham gia failover

Một replica dành cho tác vụ đặc biệt như backup/analytics có thể không phù hợp để nhận full write load. Redis có tùy chọn cấm replica failover trong một số trường hợp. Nhưng nếu đó là **replica duy nhất của primary**, việc cấm failover đồng nghĩa shard không còn ứng viên tự động khi primary chết.

Trước khi bật, hãy hỏi:

1. Replica còn lại nào có thể thay primary?
2. Các replica còn lại có ở AZ khác không?
3. Việc mất primary có làm slots mất toàn bộ tính sẵn sàng không?
4. Mục tiêu cần tránh promote replica hay cần tăng tài nguyên để nó có thể promote?

### 13.4. Cluster bus và firewall

Redis Cluster nodes cần trao đổi cluster bus messages ngoài traffic Redis command thông thường. Trong bố cục cổng mặc định, cluster bus thường sử dụng **data port + 10000** (ví dụ data 7000, bus 17000); Redis có hỗ trợ cấu hình cổng bus tường minh ở các bản phù hợp.

Trong mạng thực, phải cho phép kết nối **data port** giữa client–nodes và **cluster bus port** giữa cluster nodes theo topology. Chỉ mở 7000 nhưng chặn 17000 có thể khiến node vẫn PING được qua Redis protocol nhưng cluster gossip/failover không hoạt động.

### 13.5. Không tự sửa nodes.conf để chữa CLUSTERDOWN

Thông tin node IDs, config epochs, slots, peers và vai trò phải được thay đổi qua **Redis Cluster protocol và các lệnh quản trị có kiểm soát**. Mở `nodes.conf` rồi viết tay số slot hoặc node ID dễ tạo trạng thái mâu thuẫn, khó recover, hoặc làm sai dữ liệu.

Việc một node khởi động lại với volume chứa cluster-config-file cũ cũng có thể khiến nó nhìn thấy topology cũ; cần runbook join/rejoin và storage identity đúng, không tự copy file identity của node khác.

## 14. CLUSTER INFO: đánh giá sức khỏe cả cluster

Lệnh:

```bash
redis-cli -p 7000 CLUSTER INFO
```

Ví dụ đầu ra **minh họa** trên cluster có 3 primary + 3 replica:

```text
cluster_state:ok
cluster_slots_assigned:16384
cluster_slots_ok:16384
cluster_slots_pfail:0
cluster_slots_fail:0
cluster_known_nodes:6
cluster_size:3
cluster_current_epoch:12
cluster_my_epoch:10
cluster_stats_messages_ping_sent:12345
cluster_stats_messages_pong_received:12340
```

Các số chỉ minh họa và thay đổi liên tục trong hệ thật.

### 14.1. Những field cần đọc đúng

| Field | Câu hỏi | Cảnh báo |
|---|---|---|
| `cluster_state` | Node này đang đánh giá cluster `ok` hay `fail`? | Một node `ok` không phải health check đủ cho mọi client/shard |
| `cluster_slots_assigned` | Bao nhiêu slots đã có ownership? | Lý tưởng 16384 cho cluster đầy đủ |
| `cluster_slots_ok` | Bao nhiêu slots node thấy healthy? | Giảm là dấu hiệu impact dữ liệu |
| `cluster_slots_pfail` | Slots liên quan node bị nghi lỗi? | Cần điều tra PFAIL |
| `cluster_slots_fail` | Slots liên quan node bị FAIL? | Có thể mất availability của shard |
| `cluster_known_nodes` | Node này biết bao nhiêu nodes? | Không phải số healthy nodes |
| `cluster_size` | Số primary groups phục vụ slots theo view node | Không phải tổng primaries + replicas |
| `cluster_current_epoch` | Configuration epoch tổng quát | Hữu ích khi điều tra election |
| `cluster_my_epoch` | Epoch của node được hỏi | Không phải client request ID |

Trong network partition, mỗi node có thể có một **view tạm thời khác nhau**. Nên lấy `CLUSTER INFO` từ nhiều seed nodes/quorum perspectives, không chỉ một địa chỉ.

### 14.2. cluster_state:ok không chứng minh vẫn có bản sao dự phòng

Khi Replica A chết nhưng Primary A sống, cluster vẫn có thể báo:

```text
cluster_state:ok
cluster_slots_ok:16384
```

Dù vậy shard A không còn replica sẵn sàng. Dashboard phải có tín hiệu:

- số replicas trên từng primary;
- AZ placement của mỗi replica;
- replica link/offset lag;
- trạng thái node flags ở `CLUSTER NODES`;
- số shard chỉ còn **một live copy**.

Mục tiêu vận hành không chỉ là “mọi slots có primary”, mà còn **đủ dự phòng cho lỗi tiếp theo**.

### 14.3. Cluster state có thể đổi nhanh

Một snapshot `cluster_state:ok` tại T0 có thể khác hoàn toàn T1 khi AZ mất. Quan sát nên liên tục (monitoring + alerts), kết hợp test GET/SET đến đại diện từng shard với deadline và policy rõ ràng.

## 15. CLUSTER NODES, CLUSTER SHARDS và slot ownership

### 15.1. CLUSTER NODES

```bash
redis-cli -p 7000 CLUSTER NODES
```

Một dòng có cấu trúc khái quát:

```text
<node-id> <host:port@bus-port> <flags> <master-id> <ping> <pong> <epoch> <link-state> <slots>
```

Ví dụ rút gọn **không phải node ID hợp lệ đầy đủ**, chỉ để nhận dạng:

```text
aaaa... 127.0.0.1:7000@17000 myself,master - ... connected 0-5460
bbbb... 127.0.0.1:7001@17001 master - ... connected 5461-10922
cccc... 127.0.0.1:7002@17002 master - ... connected 10923-16383
dddd... 127.0.0.1:7003@17003 slave aaaa... ... connected
eeee... 127.0.0.1:7004@17004 slave bbbb... ... connected
ffff... 127.0.0.1:7005@17005 slave cccc... ... connected
```

Các trường phản ánh node ID, địa chỉ Redis+cluster bus, flags, upstream master ID, các mốc ping/pong, config epoch, connection link và slots của primary.

### 15.2. Những flags hay gặp

| Flag | Diễn giải |
|---|---|
| `myself` | Node được hỏi tự nhận diện |
| `master` | Primary |
| `slave` | Replica (tên protocol legacy) |
| `fail?` | PFAIL/possible failure |
| `fail` | Failure đã được cluster đánh dấu |
| `handshake` | Node đang trong quá trình bắt tay/được giới thiệu |
| `noaddr` | Chưa có địa chỉ sử dụng được cho node |
| `nofailover` | Replica không tham gia auto failover trong điều kiện cấu hình |

Không dựa vào số thứ tự dòng để suy ra “node thứ tư là replica của node thứ nhất”. Dùng master ID, slots, flags và các lệnh topology có cấu trúc.

### 15.3. CLUSTER SHARDS và CLUSTER SLOTS

Ở những phiên bản Redis hiện đại, có thể dùng:

```bash
redis-cli -p 7000 CLUSTER SHARDS
redis-cli -p 7000 CLUSTER SLOTS
```

- `CLUSTER SHARDS` trả thông tin các shards, phạm vi slots và nodes kèm role/health theo khả năng của phiên bản.
- `CLUSTER SLOTS` cung cấp thông tin routing theo slot ranges, thường được clients dùng.
- `CLUSTER NODES` hữu ích để chẩn đoán node IDs, flags, epochs và cluster links.

`CLUSTER SHARDS` được thêm ở Redis 7.0; nếu cần hỗ trợ server cũ, dùng API thay thế tương ứng. Các reply RESP có cấu trúc phức tạp; trong Java, **ưu tiên cluster client library** thay parser tùy hứng.

### 15.4. CLUSTER KEYSLOT cho một key

```bash
redis-cli -p 7000 CLUSTER KEYSLOT 'course:{42}:status'
redis-cli -p 7000 CLUSTER KEYSLOT 'course:{42}:views'
redis-cli -p 7000 CLUSTER KEYSLOT 'course:{43}:status'
```

Hai key có hash tag `{42}` được băm theo nội dung trong braces, nên vào **cùng slot**; key có tag `{43}` có thể vào slot khác.

Hash tag hữu ích khi nhiều key cần thao tác nguyên tử trong cùng shard, nhưng **không dùng tag `{all}` cho mọi key** vì dồn write vào một slot/hot shard.

## 16. Java cluster-aware client: slot map, MOVED và ASK

Redis Cluster yêu cầu client biết key thuộc slot nào. Khi slot ownership thay đổi vì failover/resharding, một request gửi tới node sai có thể nhận redirect:

```text
-MOVED 1234 10.0.1.20:6379
-ASK 1234 10.0.1.21:6379
```

### 16.1. MOVED và ASK khác nhau

| Phản hồi | Thường xảy ra khi | Client xử lý |
|---|---|---|
| `MOVED` | Node được hỏi không sở hữu slot theo topology hiện tại | Gửi command tới node được chỉ, làm mới slot map |
| `ASK` | Slot đang **migrate/import** trong quá trình reshard | Gửi `ASKING` tới node đích cho **request cụ thể** rồi thực hiện command; không coi đó là ownership vĩnh viễn |
| `CLUSTERDOWN` | Cluster không phục vụ command theo trạng thái/policy | Backoff, health check; không retry vô hạn |
| `TRYAGAIN` | Trạng thái tạm thời như migrating/unavailable theo command | Retry có giới hạn, xem business idempotency |
| `READONLY` | Ghi tới node không được phép ghi | Refresh routing/role, kiểm tra kết quả command trước |
| Network timeout | Không nhận được reply | Kết quả thực thi có thể **không rõ** |

Một redirect **không đồng nghĩa** một request write vừa được thực hiện thành công; nhưng không khái quát mọi exception có thể retry an toàn. Cần phân biệt Redis error reply từ server với **mất kết nối sau khi gửi lệnh**.

### 16.2. Không tự viết redirect loop vô hạn

```text
for (;;):
    sendCommand()
    if MOVED or ASK:
        retry()
```

Đây là anti-pattern: trong failover, slot map có thể thay đổi nhiều lần, node đích có thể chưa ready; retry vô hạn làm tăng load và tạo cascading failure. Đặt:

- request deadline và tối đa số redirect/retry;
- exponential backoff + jitter cho transient errors;
- adaptive/periodic topology refresh;
- circuit breaker khi cluster không healthy;
- giới hạn concurrency vào shard vừa phục hồi;
- logic idempotency cho non-idempotent writes.

### 16.3. Lettuce RedisClusterClient

Ví dụ Java với API Lettuce cho Cluster:

```java
import java.time.Duration;
import java.util.List;
import io.lettuce.core.RedisURI;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;

public final class RedisClusterFailoverDemo {
    public static void main(String[] args) {
        List<RedisURI> seeds = List.of(
                RedisURI.create("redis://127.0.0.1:7000"),
                RedisURI.create("redis://127.0.0.1:7001"),
                RedisURI.create("redis://127.0.0.1:7002"));

        RedisClusterClient client = RedisClusterClient.create(seeds);
        ClusterTopologyRefreshOptions refresh =
                ClusterTopologyRefreshOptions.builder()
                        .enableAllAdaptiveRefreshTriggers()
                        .enablePeriodicRefresh(Duration.ofSeconds(30))
                        .build();
        client.setOptions(ClusterClientOptions.builder()
                .topologyRefreshOptions(refresh)
                .autoReconnect(true)
                .build());

        try (StatefulRedisClusterConnection<String, String> connection =
                     client.connect()) {
            String key = "course:{42}:status";
            connection.sync().set(key, "published");
            String status = connection.sync().get(key);
            System.out.println(status);
        } finally {
            client.shutdown();
        }
    }
}
```

**Điều kiện:** phiên bản Lettuce hỗ trợ các phương thức trên, Redis Cluster lab chạy với node ports 7000–7005. Cấu hình seed URLs chỉ là điểm **bootstrap**, không bảo đảm mọi node về sau có thể truy cập được nếu cluster announce IP/NAT/TLS bị sai.

Khuyến cáo production:

1. Dùng nhiều seed endpoints ở các failure domains, không chỉ một IP.
2. Bật topology refresh theo phiên bản Lettuce/triển khai phù hợp.
3. Không coi refresh interval 30 giây là cam kết RTO; adaptive refresh giúp phản ứng theo sự kiện.
4. Cấu hình TLS/ACL và timeout ở cả seed lẫn discovered nodes.
5. Không dùng một `RedisClient` standalone để tự gửi tất cả key.
6. Test `MOVED`/failover/resharding với chính framework, connection pool và transaction sử dụng.

### 16.4. JedisCluster và Spring Data Redis

Với Jedis có client Cluster-aware (ví dụ `JedisCluster` trong các phiên bản hỗ trợ), và Spring Data Redis có cấu hình cluster nodes. Ví dụ Spring Boot 3.x:

```yaml
spring:
  data:
    redis:
      cluster:
        nodes:
          - 127.0.0.1:7000
          - 127.0.0.1:7001
          - 127.0.0.1:7002
```

**Phải kiểm tra đúng phiên bản Spring Boot/Spring Data Redis**; các phiên bản cũ có thể dùng prefix cấu hình khác. Không dùng đồng thời Sentinel và Cluster config mà chưa rõ chế độ được connection factory chọn.

Một RedisTemplate khởi động được không chứng minh nó xử lý failover đúng: cần integration test mất primary, refresh routing và ghi/đọc sau election, cùng kiểm tra retry của những command đang in-flight.

### 16.5. ReadFrom.REPLICA_PREFERRED có làm đọc nhất quán?

Cluster-aware client có thể định tuyến một số lệnh đọc tới replicas tùy read preference. Replica được nhân bản bất đồng bộ; GET từ replica có thể **stale**, kể cả khi node vừa trở thành primary mới và một số write chưa kịp replicate trước sự cố.

Nếu nghiệp vụ cần read-your-writes, ưu tiên đọc primary hoặc dùng version fence/nguồn có thẩm quyền. Việc chọn “replica preferred” chỉ quyết định **đường đọc**, không tăng consistency của dữ liệu.

## 17. Lab sáu Redis Cluster nodes trên localhost

**Mục đích:** nhìn thấy ba primary, ba replica, các hash slots, rồi đo điều gì xảy ra khi một node primary ngừng chạy. Lab chạy sáu Redis processes trên **cùng một máy**, vì thế **không mô phỏng HA theo AZ/host thật**. Tất cả thao tác ở phần này chỉ hợp lệ trên môi trường tự học cô lập, không có dữ liệu sản xuất.

### 17.1. Điều kiện chuẩn bị

- Có `redis-server` và `redis-cli` tương thích với Redis Cluster.
- Ports `7000..7005` và các cluster bus ports tương ứng `17000..17005` chưa được sử dụng.
- Có sáu thư mục dữ liệu riêng, không trỏ vào Redis production.
- Đủ RAM/CPU/network loopback cho sáu processes.
- Chấp nhận dữ liệu lab **không bền** và có thể bị mất khi dừng tiến trình.

Tạo thư mục trên Linux/macOS/WSL:

```bash
mkdir -p /tmp/redis-cluster-lab/node-7000
mkdir -p /tmp/redis-cluster-lab/node-7001
mkdir -p /tmp/redis-cluster-lab/node-7002
mkdir -p /tmp/redis-cluster-lab/node-7003
mkdir -p /tmp/redis-cluster-lab/node-7004
mkdir -p /tmp/redis-cluster-lab/node-7005
```

Trên Windows hoặc hệ điều hành khác, thay bằng sáu thư mục riêng có quyền ghi. Cấu hình lab sử dụng localhost, không dùng `bind 0.0.0.0` hay mở Redis ra Internet.

### 17.2. Khởi động sáu Redis processes

Ở **sáu terminal riêng**, khởi động một process mỗi terminal với một port/dir khác nhau. Ví dụ node 7000:

```bash
redis-server --port 7000 --bind 127.0.0.1 --protected-mode yes --dir /tmp/redis-cluster-lab/node-7000 --cluster-enabled yes --cluster-config-file nodes.conf --cluster-node-timeout 5000 --save "" --appendonly no
```

Node 7001:

```bash
redis-server --port 7001 --bind 127.0.0.1 --protected-mode yes --dir /tmp/redis-cluster-lab/node-7001 --cluster-enabled yes --cluster-config-file nodes.conf --cluster-node-timeout 5000 --save "" --appendonly no
```

Tương tự, khởi động các nodes 7002, 7003, 7004, 7005 bằng cách **đổi cả hai** `--port` và `--dir`. Tên `nodes.conf` có thể giống nhau vì mỗi process có **data directory khác nhau**. Không trỏ hai processes vào cùng một directory; Redis sẽ tự ghi node state vào file đó.

Tùy chọn `--save "" --appendonly no` chỉ dành cho lab tạm. Redis có thể dùng snapshot tạm phục vụ replication. Không sử dụng tổ hợp này để lưu dữ liệu quan trọng, và đừng sao chép thẳng config lab sang production.

Kiểm tra sáu instances reachable:

```bash
redis-cli -p 7000 PING
redis-cli -p 7001 PING
redis-cli -p 7002 PING
redis-cli -p 7003 PING
redis-cli -p 7004 PING
redis-cli -p 7005 PING
```

Sáu lần PONG chỉ chứng minh các processes chạy; **chưa có Redis Cluster hoàn chỉnh** cho tới khi tạo topology/slots.

### 17.3. Tạo cluster ba primary, một replica mỗi primary

Trong một terminal riêng:

```bash
redis-cli --cluster create \
  127.0.0.1:7000 127.0.0.1:7001 127.0.0.1:7002 \
  127.0.0.1:7003 127.0.0.1:7004 127.0.0.1:7005 \
  --cluster-replicas 1
```

Lệnh quản trị tương tác có thể yêu cầu **xác nhận sơ đồ node/slot assignments**. Chỉ xác nhận khi sáu endpoints là processes lab vừa tạo và trống dữ liệu, không trùng server production.

Redis CLI sẽ phân slots và gán replicas theo thuật toán/constraints hiện tại. Không giả định chắc chắn “7003 là replica của 7000” mà chưa đọc kết quả thật.

### 17.4. Kiểm tra slot coverage và role

```bash
redis-cli --cluster check 127.0.0.1:7000
redis-cli -p 7000 CLUSTER INFO
redis-cli -p 7000 CLUSTER NODES
redis-cli -p 7000 CLUSTER SHARDS
```

Kỳ vọng có `cluster_state:ok` và 16.384 slots được gán đầy đủ. Đọc `CLUSTER NODES` để biết primary/replica thực tế, không dựa vào số port như một quy tắc Redis.

### 17.5. Thử routing client

```bash
redis-cli -c -p 7000 SET 'course:{42}:status' published
redis-cli -c -p 7001 GET 'course:{42}:status'
redis-cli -c -p 7002 INCR 'course:{42}:views'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'course:{42}:views'
```

`-c` bật chế độ `redis-cli` tự theo redirects của Cluster. Nhờ đó, dù kết nối ban đầu tới port 7000/7001/7002, lệnh theo key có thể được chuyển tới đúng primary sở hữu slot.

**Hai key `course:{42}:status` và `course:{42}:views` cùng hash tag `{42}`**, nên cùng slot. Việc có hash tag không có nghĩa Redis transaction tự trải rộng các primary; nó chỉ giúp đồng vị trí các keys được thiết kế để đi cùng.

### 17.6. Ghi nhận baseline trước khi tạo sự cố

Trước khi dừng bất kỳ node nào, ghi lại:

```text
timestamp0
cluster_state
cluster_slots_ok
primary nodes và các slot ranges
replica -> primary IDs
replication offsets / lag
client GET/SET p95, p99 cho mỗi nhóm slot
```

Nếu không có baseline, rất khó phân biệt mất availability do failover với bug trong code Java hoặc lệnh lab tạo nhầm cluster.

## 18. Lab điều khiển sự cố: mất replica và mất primary

### 18.1. Thử mất một replica

1. Qua `CLUSTER NODES` xác định một node có flag `slave` và upstream primary ID.
2. **Chỉ trong terminal của replica lab ấy**, dùng `Ctrl+C` để dừng process.
3. Trên một node còn sống, xem `CLUSTER NODES` và `CLUSTER INFO`.
4. Thử GET/SET key thuộc primary của replica vừa chết.
5. Quan sát phần lớn requests vẫn có thể thực hiện, nhưng shard **không còn replica dự phòng**.
6. Khởi động lại đúng replica lab với data directory/config state đã tạo, kiểm tra nó quay lại theo primary và sync.

Đây là minh họa rằng **replica loss trước hết là loss of redundancy**, không nhất thiết là loss of slot ownership.

### 18.2. Thử mất một primary có replica

1. Đảm bảo mọi nodes healthy, các replicas đã sync.
2. Đọc `CLUSTER NODES` để xác định **primary thực tế** của một nhóm slots và replica tương ứng; không suy từ port.
3. Chọn một key `lab:cluster:failover:{n}` có slot thuộc primary đang thử.
4. Bắt đầu một Java/CLI workload có giới hạn GET/SET ở key đó.
5. **Chỉ dừng process primary lab trong terminal đã khởi động**, bằng Ctrl+C.
6. Quan sát các peers đổi `PFAIL`/`FAIL`, replica election, promoted primary và slot mapping.
7. Ghi các khoảng thời gian requests tới slot đó nhận timeout/CLUSTERDOWN/redirect.
8. Sau failover, tiếp tục dùng `redis-cli -c` hoặc cluster-aware Java client để kiểm tra write thành công.

Kết quả tốt là client **phục hồi sau khi topology hội tụ**, không phải “không có bất kỳ request lỗi nào”.

### 18.3. Những gì phải ghi sau failover

```text
primaryBefore = node ID cũ, AZ/host, slots
primaryAfter  = node ID mới, AZ/host, slots
failDetectedAt
replicaPromotedAt
firstJavaWriteSuccessAt
redirectsByType = MOVED/ASK
errorsByType    = CLUSTERDOWN/TRYAGAIN/timeout/READONLY
staleOrLostWriteEvidence
retryAttempts
RTOObserved
```

Nếu những write có phản hồi không rõ và người học retry, cần phân biệt **duplicate effects** với write bị mất do replication, không chỉ so số request HTTP thành công.

### 18.4. Không thao tác phá hoại chỉ để “thử” trong hệ chung

Các lệnh như `CLUSTER FAILOVER TAKEOVER`, `CLUSTER RESET HARD`, `FLUSHALL` hoặc chặn network/kill processes có thể làm dữ liệu phân kỳ hoặc gián đoạn toàn cụm. Chỉ thực hiện nếu **đã có kế hoạch, quyền và rollback trên lab cô lập**.

Không làm giả AZ failure bằng cách ngắt network toàn bộ production hoặc dừng cả rack mà không có quy trình chaos engineering đã phê duyệt.

### 18.5. Dọn lab

Khi kết thúc, chỉ dừng sáu Redis processes do bạn tự tạo. Không xóa các data directories nếu chưa xác minh chính xác chúng nằm trong `/tmp/redis-cluster-lab`. Trong môi trường học tập, các cấu hình cluster node và persistence đã tắt được xem là dữ liệu tạm.

## 19. Kịch bản network partition cần mô phỏng như thế nào?

Mất một process khác hoàn toàn với network partition:

- Process crash: node không phục vụ cả client lẫn cluster peers.
- Network partition: node có thể phục vụ một số clients nhưng không liên lạc được với peers/majority.
- Asymmetric connectivity: A thấy B nhưng B khó thấy A, gây trạng thái quan sát khác nhau.
- Datacenter outage: nhiều primaries/replicas và clients mất đồng thời.

Trong một chaos test **được phê duyệt** ở môi trường cô lập, định nghĩa failure scenario và invariants thay vì chạy một chuỗi lệnh firewall bất kỳ:

```text
Scenario: partition AZ-A khỏi AZ-B và AZ-C
Precondition: 3 primaries, replicas đặt chéo AZ
Expected: nhóm còn majority có thể bầu primary thay thế
Invariant: không có hai active primaries được app dùng cho cùng slot
Check: request success/error theo từng slot, epochs, role, offset
Stop: vượt lỗi budget hoặc có dấu hiệu dữ liệu ngoài lab bị ảnh hưởng
Recovery: restore network, allow topology convergence, reconcile writes
```

### 19.1. Test chủ động theo fault matrix

| Scenario | Điều muốn đo | Tiêu chí dừng |
|---|---|---|
| Mất một replica | Replica redundancy và alert | Backup replica không phục hồi trong thời gian kế hoạch |
| Mất một primary | Election RTO, client redirect | Requests lỗi vượt error budget |
| Mất toàn bộ một AZ | Quorum, replica placement, capacity | Quorum/multi-shard availability ngoài dự kiến |
| Mất cluster bus, data TCP còn | Failure gossip và topology | Cluster state phân kỳ kéo dài |
| Replica lag trước failover | RPO, write loss | Mất dữ liệu vượt chính sách |
| Application không thể reach advertised primary | Client recovery | Không có data endpoint writable |
| Resharding đồng thời mất node | ASK/MOVED, slot transitions | Redirect storms hoặc request deadline |

Không cần cố tạo ra các kịch bản nguy hiểm nhất trong bài STEP 4; mục tiêu là hiểu các invariant và biết **đơn vị nào thật sự lỗi**, không phải “phá cho tới khi clusterdown”.

### 19.2. Test theo slot chứ không chỉ theo một key

Nếu bài test chỉ gửi `GET healthy:key` thuộc slots B, có thể báo success 100% dù slots A đã mất. Muốn phản ánh availability Cluster cần workload trên **đại diện mỗi shard**, gồm read/write khi policy cho phép.

Một metric tổng QPS với 70% requests ở B/C cũng có thể che việc 30% users thuộc slots A bị outage. Dashboard cần breakdown theo shard/slot group mà không gây metric cardinality quá cao.

## 20. Quan sát và SLO: đo failover từ Redis đến Java

### 20.1. Dashboard Redis Cluster cần những gì?

| Nhóm metric | Chỉ số | Giá trị chẩn đoán |
|---|---|---|
| Cluster coverage | `cluster_state`, `cluster_slots_ok/fail/pfail` | Toàn bộ slots có được phục vụ không |
| Membership | `cluster_known_nodes`, flags `fail`/`fail?` | Nodes mất/mới join |
| Election | `cluster_current_epoch`, primary IDs | Failover/slot ownership change |
| Replication | offsets, `master_link_status`, lag | Replica sẵn sàng/độ mới |
| Topology | AZ/host/rack của từng primary và replicas | Có correlated failure risk |
| System | CPU, RSS, network, disk I/O, fork/copy-on-write | Tải tăng khi promotion |
| Client | MOVED/ASK/TRYAGAIN/CLUSTERDOWN/timeout | Khả năng phục vụ thực tế |
| Business | Error rate, p95/p99, unknown writes, reconciliation lag | SLO của ứng dụng |

### 20.2. Không chỉ xem cluster_state

```text
cluster_state:ok
cluster_slots_ok:16384
```

không loại trừ:

- Replica của shard A đã chết, **không còn dự phòng**.
- Application ở AZ-D không connect tới endpoint primary được announce.
- Một hot shard chiếm 95% CPU gây request timeouts.
- Key/stream có dữ liệu thiếu sau lần failover trước.
- Java client vẫn gửi tới node cũ vì không refresh slot map.

Health phải được đánh giá **end-to-end**, từ user request qua Java tới đúng Redis data node.

### 20.3. Metric ứng dụng đề xuất

```text
redis_cluster_primary_change_total{shard="A"}
redis_cluster_slot_unavailable_seconds{shard="A"}
redis_cluster_redirect_total{type="MOVED"}
redis_cluster_redirect_total{type="ASK"}
redis_cluster_error_total{type="CLUSTERDOWN"}
redis_cluster_error_total{type="READONLY"}
redis_cluster_error_total{type="TRYAGAIN"}
redis_cluster_unknown_write_outcome_total
redis_cluster_client_reconnect_total
redis_cluster_topology_refresh_total{reason="adaptive"}
redis_cluster_failover_to_first_success_seconds
```

*Các tên trên là series đề xuất, Redis không tự xuất sẵn tất cả.* Tránh label theo key/userId hoặc requestId vì vừa tốn memory monitoring vừa có thể làm lộ dữ liệu. Dùng nhóm shard/node/zone giới hạn số lượng và phân biệt error theo operation type.

### 20.4. Một ví dụ budget

Giả sử API có SLO p99 100 ms, availability 99,95%/tháng. Khi mất primary, các requests tới slots của primary đó có thể bị lỗi trong vài giây. Dù Redis tự failover, một cụm crash lặp lại có thể vượt error budget.

Phải đo:

```text
RTO (first successful write) =
  failure detection
  + election/promotion
  + topology propagation
  + Java routing refresh
  + connect/auth/retry
```

Tổng thành phần là cách chia **khái niệm**, không phải phép cộng các pha luôn tuần tự; có những bước chồng nhau. Trong report, ưu tiên timestamp đo được trên application và Redis metrics.

### 20.5. Cảnh báo nên ưu tiên

1. Một shard mất **toàn bộ replicas** dù primary còn sống.
2. `cluster_slots_fail` hoặc `cluster_slots_pfail` tăng.
3. Một primary bị đánh dấu FAIL và chưa có replacement quá budget.
4. Failover/primary changes tăng bất thường.
5. Replica lag tăng, offsets không tiến.
6. Java CLUSTERDOWN/READONLY/redirect loops tăng.
7. p99 của mỗi slot group giảm chất lượng kéo dài.
8. Redis memory/CPU/network ở AZ còn lại không đủ sau promotion.

Không đánh đổi notification fatigue với việc bỏ cảnh báo mất replica: đó là **mất lớp bảo vệ cho sự cố kế tiếp**.

## 21. Runbook xử lý CLUSTERDOWN hoặc mất primary trong production

### 21.1. Tầng 1: đọc-only diagnosis

Ưu tiên các lệnh đọc trạng thái:

```bash
redis-cli -h <healthy-seed-host> -p <port> CLUSTER INFO
redis-cli -h <healthy-seed-host> -p <port> CLUSTER NODES
redis-cli -h <healthy-seed-host> -p <port> CLUSTER SHARDS
redis-cli -h <healthy-seed-host> -p <port> INFO replication
```

Các placeholders phải được thay bằng endpoint đã xác minh; không chạy nguyên văn dấu `<...>` trên shell. Trong môi trường TLS/ACL, dùng phương pháp đăng nhập bí mật an toàn được tổ chức phê duyệt, không đặt mật khẩu trong lịch sử shell.

Xác định:

1. Nút nào lỗi? Primary/replica? ID và AZ?
2. Những slots nào bị PFAIL/FAIL/uncovered?
3. Còn replica phù hợp của primary đã mất không, nằm AZ nào?
4. Phía majority còn đủ để elect không?
5. `cluster-require-full-coverage` đang là yes hay no?
6. Client errors xảy ra trên toàn cluster hay chỉ một slot group?
7. Endpoint Redis công bố có reachable từ ứng dụng không?

### 21.2. Tầng 2: xác minh client và blast radius

- Kiểm tra seed endpoints Java, `MOVED`/`ASK` responses và topology refresh.
- Phân tích requests theo slot/shard, không chỉ theo status tổng.
- Dừng hoặc hạn chế retries tự động cho non-idempotent commands.
- Nếu cache có DB fallback, kích hoạt degraded mode có giới hạn.
- Nếu write không thể bảo đảm tính đúng, trả lỗi có kiểm soát thay vì ghi bừa lên replica.

### 21.3. Tầng 3: kiểm tra election và năng lực mới

Nếu cluster đã promote primary mới:

- So `CLUSTER NODES` trước và sau để xác định node mới thực sở hữu slots.
- Kiểm tra `INFO replication` và role của node.
- Đo CPU/memory/network của AZ còn lại.
- Theo dõi Java first-success time; không kết luận recovery từ `CLUSTER INFO ok` đơn lẻ.

Nếu **chưa có primary mới**, điều tra quorum, replica validity, replica link/offset, node timeout và placement trước khi quyết định thao tác quản trị.

### 21.4. Tầng 4: phục hồi dữ liệu/topology

Nếu mất toàn bộ live copies một shard, cần kế hoạch restore/rehydrate từ backup hoặc nguồn dữ liệu chính. **Không** dùng `CLUSTER FAILOVER TAKEOVER` tùy tiện để gán một replica không có dữ liệu thành “primary cứu hộ” rồi coi keys đã được khôi phục.

Khi node cũ quay lại, đảm bảo nó được đưa vào topology đúng qua cơ chế cluster, không còn nhận write độc lập. Những write có thể bị mất/trùng trong lúc failover phải được **reconcile theo business event IDs hoặc ledger**.

### 21.5. Những việc không nên làm

| Hành động sai | Vì sao nguy hiểm |
|---|---|
| Restart tất cả nodes ngay | Phá thêm dữ liệu/replication và mất dấu nguyên nhân |
| Chạy `CLUSTER RESET HARD` | Mất node identity/slot config, hỏng topology |
| Dùng `FLUSHALL` để “clear stuck slots” | Xóa dữ liệu hợp lệ |
| Edit `nodes.conf` bằng tay | Gây mâu thuẫn node ID/epoch/slots |
| Ép TAKEOVER khi old primary còn alive | Split-brain/slot ownership conflict |
| Cho mọi write retry vô hạn | Duplicate effects và retry storm |
| Tăng output/connections vô hạn | OOM hoặc overload primary mới |
| Đổi `cluster-require-full-coverage no` ngay không đánh giá | Che mất slots và tạo partial success ngoài ý muốn |

**Runbook tốt là runbook đọc–đánh giá–giới hạn tác động trước khi đổi topology.** Những hành động force failover/restore phải có điều kiện dừng, phương án rollback và đúng quyền vận hành.

## 22. An toàn và vận hành: cluster bus, ACL, TLS và quyền đổi topology

Redis Cluster tự động quảng bá topology cho các nodes và clients, vì vậy security không chỉ là đặt password cho một seed node.

### 22.1. Hai loại kết nối cần bảo vệ

```text
Data path:
  Java client -> Redis primary/replica data port
  GET, SET, CLUSTER SLOTS/SHARDS, redirects

Cluster node path:
  Redis node <-> Redis node cluster bus
  Gossip, failure detection, configuration/election
```

Trên Redis hỗ trợ TLS, deployment có thể cần cấu hình TLS cho **cả client-facing traffic và cluster bus traffic** (chẳng hạn các lựa chọn liên quan `tls-cluster`). Mở nhầm bus port cho Internet hoặc không mã hóa đường truyền theo chính sách hạ tầng là rủi ro lớn.

### 22.2. Announced addresses sau failover

```text
Cluster returns: MOVED 1234 10.12.0.5:6379
Java actually runs outside the private VPC
```

Java không thể connect nếu `10.12.0.5` không reachable, dù Redis nodes có thể nói chuyện với nhau. Cần giải quyết network architecture, hostname, routing, thông tin `cluster-announce-ip/port/bus-port` và TLS certificates. Không “sửa nhanh” bằng cách tắt TLS hostname verification hoặc mở mọi node public.

### 22.3. Least privilege

- Redis application user chỉ được thực thi commands cần thiết cho nghiệp vụ; không cần quyền `CLUSTER FAILOVER`, `CLUSTER RESET` hoặc `CONFIG SET`.
- Tài khoản quản trị vận hành phải tách khỏi application credentials, giới hạn truy cập/ghi log thao tác thay đổi topology.
- Credentials của replication/cluster và certificate phải được quản lý, xoay vòng có kế hoạch.
- Không đưa secret hay network topology nhạy cảm vào log client phổ thông.
- Không dùng wildcard ACL keys gây cross-tenant data access nếu key design mang tenant scope.
- Không tự trả danh sách `CLUSTER NODES` cho HTTP client công khai.

### 22.4. Ranh giới nghiệp vụ không trùng ranh giới hash slot

Một tag `{customer42}` giúp các keys liên quan nằm cùng slot cho script/giao dịch Redis, nhưng **không phải security boundary**. App vẫn phải xác minh caller có quyền đọc/sửa dữ liệu customer42; Redis Cluster không hiểu quan hệ tenant/user trong API.

### 22.5. Nguy cơ thao tác quản trị tự động

Không cho ứng dụng tự sửa `cluster-node-timeout`, kích hoạt `CLUSTER FAILOVER TAKEOVER` hoặc thay slot ownership khi thấy một vài request timeouts. Control plane phải được quản lý bởi đội vận hành/quy trình đã kiểm chứng, không phải logic request handler.

## 23. Case study: nền tảng học tập qua ba AZ

### 23.1. Yêu cầu đầu bài

Hệ có:

- 30 triệu Redis keys từ cache bài giảng, trạng thái phiên, bảng xếp hạng và data đã chia key.
- 3 primary shards, mỗi shard một replica, phân bố qua AZ-A/AZ-B/AZ-C.
- 15.000 GET/s, 2.000 SET/HSET/ZADD/s trong giờ cao điểm.
- Database quan hệ là nguồn chuẩn cho bài giảng, tài khoản và giao dịch quan trọng.
- Redis Cluster dùng làm cache/trạng thái tốc độ cao và một số Streams có policy durability riêng.

Mục tiêu: chịu được lỗi một host/AZ với outage có giới hạn; **không đánh đồng** “tự bầu primary” với “mọi write trước đó không thể mất”.

### 23.2. Bố trí sơ bộ

```text
AZ-A                    AZ-B                    AZ-C
P1 (slots group 1)      P2 (slots group 2)      P3 (slots group 3)
R3 (replica of P3)      R1 (replica of P1)      R2 (replica of P2)

Java API instances tại 3 AZ:
  Cluster-aware client, seed endpoints xuyên AZ
  Read/write theo data criticality
  DB fallback cho cache reconstructable
```

Giả sử AZ-A chết:

1. Primary P1 mất.
2. Replica R3 của P3 cũng mất, nên P3 **giảm mức dự phòng** dù vẫn phục vụ.
3. Primary P2 và P3 còn alive (2/3 majority).
4. Replica R1 còn ở AZ-B có thể được promote để phục vụ slots của P1.
5. Redis Cluster thông báo slot ownership mới, Java client refresh topology.
6. AZ-B hiện có P2 và R1 vừa thành primary; cần đủ CPU/network để gánh tăng tải.
7. Cần khôi phục replica cho P3 và cho shard vừa promote theo placement policy trước sự cố tiếp theo.

### 23.3. Những thứ phải xác minh sau khi AZ-A mất

| Hạng mục | Tiêu chí chấp nhận |
|---|---|
| Cluster election | Primary mới giữ slots P1, không có split-brain kéo dài |
| Slot health | Số slots unavailable trở về mức policy chấp nhận |
| Client routing | Java không còn dùng primary P1 cũ |
| Business outage | Đo request errors/latency trên slots P1, không chỉ tổng QPS |
| Replication safety | Thống kê những write có khả năng mất/trùng |
| Capacity | AZ-B/C còn headroom |
| Security | TLS/ACL đúng cho primary mới |
| Backups | Dữ liệu không phục hồi chỉ từ replica đã được backup/ledger |
| Redundancy | Thay thế replicas đã mất trước sự cố tiếp theo |

### 23.4. Khi nào dùng partial availability?

Giả sử cache bài giảng theo user có thể tải lại từ DB, nhưng một shard không phục hồi được. Có thể chọn `cluster-require-full-coverage no` để tiếp tục phục vụ các slots còn khỏe **nếu majority và các điều kiện cluster khác còn đúng**, trong khi API của users thuộc slots mất sẽ fallback.

Ngược lại, nếu một quy trình nghiệp vụ cần kiểm tra Set quyền ở shard A và cập nhật quota ở shard B, “B vẫn sống” không đảm bảo **toàn bộ nghiệp vụ** có thể thành công an toàn. Tầng application phải có transaction/compensation/fail-closed policy riêng.

### 23.5. Bài học về SLO

Không đặt chỉ tiêu “cluster tự failover” làm SLO duy nhất. SLO nên bao gồm:

- p99 latency và success rate theo API/shard.
- Tỉ lệ unknown-result writes.
- Time-to-first-success sau mất primary.
- Replica redundancy theo AZ.
- RPO/rate reconciliation cho dữ liệu quan trọng.
- Thời gian khôi phục khả năng chịu lỗi tiếp theo sau một lần failover.

## 24. Bài thực hành có đáp án định hướng

Tất cả bài tập chỉ dùng thông tin/commands trong **Redis Cluster lab cô lập**; không tự thử những lệnh phá hoại trên production.

### Bài 1 — Nhận diện slot ownership

```bash
redis-cli -p 7000 CLUSTER INFO
redis-cli -p 7000 CLUSTER NODES
redis-cli -p 7000 CLUSTER SHARDS
```

**Yêu cầu:** nêu ba primaries, slots của từng primary, replicas tương ứng và vì sao `cluster_known_nodes:6` không đồng nghĩa `cluster_size:6`.

**Đáp án:** `cluster_known_nodes` đếm nodes mà node hiện biết; `cluster_size` phản ánh số primary groups giữ slots theo cluster view. Với ba primary + ba replica, cluster_size thường là 3, không phải 6.

### Bài 2 — Chọn hash tag cùng slot

```bash
redis-cli -p 7000 CLUSTER KEYSLOT 'quiz:{42}:score'
redis-cli -p 7000 CLUSTER KEYSLOT 'quiz:{42}:attempts'
redis-cli -p 7000 CLUSTER KEYSLOT 'quiz:{43}:score'
```

**Yêu cầu:** giải thích vì sao hai key có tag `{42}` cùng slot. Có thể kết luận tag 43 ở slot khác không?

**Đáp án:** CRC16 của phần trong braces giống nhau nên hai key tag 42 cùng slot. Hai tag khác nhau **thường** khác slot nhưng có thể hash collision; xác minh bằng `CLUSTER KEYSLOT`, không khẳng định luôn khác.

### Bài 3 — Mất replica đơn lẻ

Primary A đang có Replica A. Dừng Replica A trong lab, A vẫn khỏe.

**Yêu cầu:** các slots của A còn phục vụ không? Điều gì thay đổi quan trọng nhất?

**Đáp án:** thường vẫn phục vụ qua Primary A; lớp dự phòng cho shard A giảm. Cần báo động redundancy và phục hồi replica.

### Bài 4 — Primary chết nhưng replica đủ điều kiện

Cluster có 3 primaries, primary A chết, B/C còn sống, Replica A ở cùng partition với B/C và đủ mới.

**Yêu cầu:** majority cần mấy phiếu primary, ứng viên là ai, client có thể lỗi tạm thời không?

**Đáp án:** đa số 3 primary là 2. Replica A có thể được bầu. Trong detection/election/topology-refresh requests slots A vẫn có thể lỗi.

### Bài 5 — Mất cả primary và replica cùng AZ

```text
AZ-A: Primary A + Replica A
AZ-B: Primary B + Replica B
AZ-C: Primary C + Replica C
```

**Yêu cầu:** AZ-A mất thì Cluster có thể tự tái tạo dataset slots A từ Replica B/C không?

**Đáp án:** không. Replica B/C không giữ dữ liệu của A. Mất hai bản sao A nghĩa không có live candidate; phải phục hồi dataset phù hợp.

### Bài 6 — Đề xuất bố trí chịu mất một AZ

**Yêu cầu:** sắp xếp P1/P2/P3 và R1/R2/R3 qua 3 AZ sao cho replica không ở AZ của primary cùng shard và khi mất bất kỳ một AZ vẫn có hai primaries ban đầu còn sống.

**Đáp án:** AZ-A: P1+R3, AZ-B: P2+R1, AZ-C: P3+R2 là một bố trí hợp lệ. Còn phải kiểm tra capacity và network/quorum.

### Bài 7 — PFAIL hay FAIL?

Một node đánh dấu peer A là `fail?`; node khác vẫn thấy A bình thường.

**Yêu cầu:** có đủ để promote replica tự động và tuyên bố cluster down không?

**Đáp án:** `PFAIL` là nghi ngờ cục bộ, chưa tương đương `FAIL` đã được đa số xác nhận. Cần failure reports/consensus theo cluster protocol.

### Bài 8 — Tính majority của 5 primaries

Cluster có năm primaries, không tính replicas.

**Yêu cầu:** cần tối thiểu mấy phiếu primary cho majority?

**Đáp án:** 3 trong 5. Không lấy đa số của toàn bộ số processes khi tính phiếu bầu primary.

### Bài 9 — Đánh đổi cluster-require-full-coverage

Cluster còn majority, nhưng 1.000 slots không có primary phục vụ.

**Yêu cầu:** mô tả khác nhau giữa `yes` và `no`; `no` có khôi phục 1.000 slots đó không?

**Đáp án:** `yes` có thể làm toàn cluster từ chối queries khi thiếu coverage; `no` cho phép phần slots vẫn healthy phục vụ theo điều kiện cluster. Không phục hồi slots mất và không bỏ qua yêu cầu majority.

### Bài 10 — Minority partition còn PING

Primary A cô lập khỏi B/C nhưng Java trong cùng AZ vẫn PING A thành công.

**Yêu cầu:** có được coi A tiếp tục là writable primary an toàn không?

**Đáp án:** không. PING chỉ xác minh process sống; có thể thiếu quorum/slot authority. Chuyển write theo cluster-aware topology và chống duplicate/lost writes.

### Bài 11 — WAIT và mất dữ liệu

Client SET vào A, `WAIT 1 1000` trả 1, A chết và cluster promote một replica khác.

**Yêu cầu:** điều đó bảo đảm write không mất tuyệt đối không?

**Đáp án:** không. WAIT không buộc fsync, không đảm bảo replica được bầu là replica đã ACK, không thay thế durable transaction.

### Bài 12 — MOVED và ASK

```text
-MOVED 1234 10.0.1.20:6379
-ASK   1234 10.0.1.21:6379
```

**Yêu cầu:** cái nào ngụ ý ownership đã đổi theo routing, cái nào thường là chuyển tạm thời trong resharding?

**Đáp án:** MOVED báo chuyển đúng owner theo topology; ASK là redirect tạm thời cho request khi slot đang migrate, client dùng ASKING cho request cụ thể, không ghi đè slot map như một MOVED bền vững.

### Bài 13 — Vì sao refresh topology nhưng vẫn timeout?

Redis đã promote Replica A, nhưng Java có thể connect tới seed B mà không connect được node A mới được announce.

**Yêu cầu:** tìm hai nguyên nhân.

**Đáp án:** announced IP/port chỉ hợp lệ trong Redis VPC, firewall/TLS hostname thiếu, container loopback nhầm hoặc client pool giữ stale connection. Không phải mọi lỗi sau failover là Redis election lỗi.

### Bài 14 — Java retry INCR sau mất reply

Primary A đã `INCR rate:{42}` rồi mất reply; Java reconnect primary mới.

**Yêu cầu:** có nên retry vô điều kiện?

**Đáp án:** không. Có thể gây double increment nếu write đã replicate; nếu chưa replicate, việc retry có thể cho kết quả khác. Cần idempotency/policy nghiệp vụ.

### Bài 15 — Đo RTO ứng dụng

Timeline minh họa:

```text
t0 = 00.000 s: node A lỗi
t1 = 05.000 s: PFAIL được nhìn thấy
t2 = 08.000 s: FAIL được xác nhận
t3 = 10.000 s: Ra được promote
t4 = 11.500 s: gossip topology mới
t5 = 14.000 s: Java ghi thành công
```

**Yêu cầu:** tính thời gian failover tới promotion và client recovery.

**Đáp án:** promotion khoảng 10 giây, client recovery 14 giây. Đừng thay 14 bằng cấu hình `cluster-node-timeout=5000`.

### Bài 16 — Capacity sau AZ loss

Trước lỗi, AZ-B tiêu thụ 65% CPU và 65% network. AZ-A mất khiến AZ-B phải chạy thêm một promoted primary tương đương 25% capacity.

**Yêu cầu:** có thể chỉ nhìn “còn máy alive” để xác nhận đủ headroom không?

**Đáp án:** không. Tổng tải sơ bộ lên gần 90% và burst/fork/TLS/network có thể vượt ngưỡng; cần resource headroom, load test và autoscaling/rebalance kế hoạch.

### Bài 17 — Phân biệt read stale và write safety

Cluster không đủ quorum để phục vụ writes, nhưng có thể cấu hình cho phép một số reads khi cluster down.

**Yêu cầu:** có thể dùng dữ liệu đó làm căn cứ trừ tiền hoặc cấp quyền mới không?

**Đáp án:** không mặc định; reads có thể stale, authorization/transaction phải dùng nguồn nhất quán phù hợp và fail-closed khi cần.

### Bài 18 — Rejoin node cũ sau failover

Primary A cũ có write `order:42=confirmed` chưa kịp replicate. Replica A mới được promote với `order:42=pending`. A cũ khởi động trở lại.

**Yêu cầu:** Redis Cluster tự merge hai giá trị không? Điều gì cần làm?

**Đáp án:** không tự merge theo business semantics. Old primary có thể được tái cấu hình replica và mất các thay đổi không tồn tại ở primary mới. Cần reconcile từ ledger/database/outbox, đánh giá RPO và idempotency.

### Bài 19 — Mất Cluster bus

Client vẫn connect data port 7000, nhưng các nodes không giao tiếp được trên bus port.

**Yêu cầu:** vì sao PING PONG không chứng minh cluster healthy?

**Đáp án:** Gossip/failure reports/election/slot state cần cluster bus. Data TCP sống không đủ; kiểm tra `CLUSTER INFO`, `CLUSTER NODES` và kết nối bus giữa nodes.

### Bài 20 — Bài tổng hợp: chọn policy cho cache và đơn hàng

Một app có hai luồng:

1. Cache danh sách bài học, có thể tái tạo từ DB.
2. Đơn hàng trả tiền, phải có transaction không mất và audit.

**Yêu cầu:** quyết định policy partial availability, read path, retry, idempotency và source of truth khi mất một primary.

**Đáp án:** cache có thể dùng `cluster-require-full-coverage no` cùng fallback/rebuild nếu workload và đa số còn phù hợp; order/tiền phải được quản lý bằng DB transaction/ledger/outbox, không phụ thuộc chỉ vào async replication Redis; retry theo request ID và reconcile.

## 25. Câu hỏi tự kiểm tra

1. Redis Cluster chia keyspace thành bao nhiêu hash slots?
2. Một primary giữ những gì và replica của nó sao chép những gì?
3. Tại sao thêm replica không làm một hot write key chia ra nhiều primary?
4. Khác biệt nền tảng giữa Redis Sentinel và Redis Cluster là gì?
5. Failure domain là gì? Vì sao hai Redis pods khác nhau trên cùng host chưa đủ an toàn?
6. Nếu Primary A và Replica A cùng ở AZ-A, mất AZ-A ảnh hưởng gì đến slots A?
7. Hãy đề xuất một bố trí chéo 3 primaries + 3 replicas trên 3 AZ.
8. Tại sao một AZ còn đa số primary vẫn cần replica hợp lệ cho shard đã mất?
9. PFAIL khác FAIL ở điểm nào?
10. `cluster-node-timeout` là thời gian failover hoàn tất tuyệt đối hay một ngưỡng cơ sở?
11. Node ở minority partition còn trả PING thì write tới nó chắc chắn bền vững không?
12. Với 3 primary, majority election cần bao nhiêu primary votes?
13. Với 5 primary, cần bao nhiêu phiếu majority?
14. Khi một shard mất primary và **toàn bộ replica**, Redis Cluster có tự tạo lại dữ liệu từ shard khác không?
15. Replication offset lớn hơn có luôn bảo đảm được chọn thành primary mới không?
16. Configuration epoch có vai trò gì với slot ownership sau failover?
17. `cluster-replica-validity-factor` liên quan đến điều kiện gì?
18. Đặt validity factor 0 có thể tăng availability nhưng gây rủi ro dữ liệu gì?
19. `cluster-replica-no-failover` có thể làm một shard mất khả năng self-heal như thế nào?
20. `cluster-require-full-coverage yes` thường ưu tiên khía cạnh gì?
21. `cluster-require-full-coverage no` có khôi phục những slots chưa có primary không?
22. Một cluster mất majority nhưng giữ phần slots khỏe có thể mặc nhiên tiếp tục ghi không?
23. `cluster-allow-reads-when-down` khác `cluster-require-full-coverage` ở đâu?
24. Khi nào API cache có thể chấp nhận partial availability?
25. Khi nào nên fail-closed thay vì trả dữ liệu stale khi cluster down?
26. Vì sao Replica A vẫn có thể thiếu write từng được Primary A trả OK?
27. Redis `WAIT` có bảo đảm replica được election chọn đã fsync write không?
28. `WAITAOF` có thay được application transaction ledger không?
29. Cấu hình `min-replicas-to-write` có làm Redis sync replication từng write không?
30. Khi Java timeout sau `INCR`, retry vô điều kiện có thể sai thế nào?
31. `CLUSTER FAILOVER`, `FORCE` và `TAKEOVER` khác nhau về mức độ rủi ro ra sao?
32. Vì sao không nên edit `nodes.conf` thủ công?
33. Cluster bus port khác data port ra sao trong topology network?
34. Nếu chỉ mở data ports mà chặn cluster bus, rủi ro gì xảy ra?
35. `CLUSTER INFO` cho biết những trường nào liên quan slot coverage?
36. `cluster_state:ok` có chứng minh mỗi primary còn ít nhất một replica khỏe không?
37. `CLUSTER NODES` cho biết gì mà `CLUSTER INFO` không thể hiện rõ?
38. `CLUSTER SHARDS` khác `CLUSTER SLOTS` về dạng thông tin ra sao?
39. Hai keys có hash tag `{42}` giống nhau sẽ vào cùng slot như thế nào?
40. Vì sao hash tags không phải authorization boundary?
41. Lệnh `MOVED` thường báo điều gì cho client?
42. Khi nhận `ASK` trong resharding, client cần gửi lệnh gì cho destination cho request đó?
43. Tại sao client không được retry vô hạn sau `CLUSTERDOWN` hoặc `TRYAGAIN`?
44. Lettuce `RedisClusterClient` cần làm gì khi node được promote?
45. Kết nối thành công tới seed node có đủ chứng minh client reach mọi announced node không?
46. Tại sao người dùng ngoài VPC có thể không connect được IP trong MOVED reply?
47. Khi mất primary, RTO client phải đo đến thời điểm nào?
48. Nếu AZ-B đang 90% network, promotion thêm primary có thể gây hậu quả gì?
49. Sau khi primary cũ rejoin, liệu Redis có merge write conflict theo business semantics không?
50. Vì sao “Cluster tự failover” không đồng nghĩa ứng dụng tài chính có RPO=0?

## 26. Checklist thiết kế, triển khai và xác nhận sau sự cố

### 26.1. Checklist trước production

| Hạng mục | Cần xác minh |
|---|---|
| **Slots** | Tổng 16.384 slots được phân đầy đủ theo topology mong muốn |
| **Primaries** | Đủ số primary shards; không có hot slot bất thường |
| **Replicas** | Mỗi shard có ít nhất số replica phù hợp với SLO |
| **Failure domains** | Replica không cùng host/rack/AZ với primary của nó |
| **AZ majority** | Mất một AZ vẫn còn majority primaries theo thiết kế |
| **Capacity N-1** | Vùng còn lại đủ RAM/CPU/network sau promotion |
| **Cluster bus** | Data port và bus port reachable theo đúng hướng, có security |
| **Node identity** | Mỗi node có riêng data directory, nodes.conf và Redis node ID |
| **Config** | `cluster-node-timeout`, coverage policy, replica validity, migration rõ ràng |
| **Write guard** | `min-replicas-to-write` nếu phù hợp với durability/availability tradeoff |
| **Persistence** | RDB/AOF/backup/restore có policy và kiểm thử |
| **Client** | Cluster-aware Lettuce/Jedis/Spring Data Redis, nhiều seed endpoints |
| **Routing** | MOVED/ASK, adaptive refresh, topology reconnect, redirect limits |
| **Networking** | Redis announced endpoints reachable từ mọi Java deployment |
| **TLS/ACL** | User permissions, CA/hostname verification, secret rotation |
| **Read policy** | Replica reads stale được chấp nhận ở endpoint nào |
| **Retry** | Định nghĩa rõ GET vs idempotent/non-idempotent writes |
| **Business** | Ledger/outbox/idempotency nếu mất/nhân đôi event có hậu quả |
| **Metrics** | Slot health, PFAIL/FAIL, replica loss, p95/p99, redirects, failover RTO |
| **Chaos test** | Mất replica, mất primary, mất AZ, network partition trên lab/staging |
| **Runbook** | Có bảng trách nhiệm, cách điều tra, fencing và reconciliation |

### 26.2. Checklist ngay sau failover

```text
[ ] Node ID primary cũ và mới đã được ghi lại
[ ] CLUSTER NODES/SHARDS xác nhận slots chuyển đúng owner
[ ] cluster_slots_ok trở về mức mong đợi
[ ] Không có hai write endpoints bị ứng dụng dùng đồng thời cho cùng slot
[ ] Java cluster client refresh slot map và first write thành công
[ ] Requests bị timeout/unknown outcome được đối soát
[ ] p95/p99 theo shard trở lại trong budget
[ ] CPU/RAM/network của primary mới không bị quá tải
[ ] Replica redundancy và placement được phục hồi
[ ] RPO/RTO quan sát được ghi vào incident report
[ ] Backups/persistence vẫn hoạt động
[ ] Không còn stale primary cũ được route nhận write
```

### 26.3. Bảng quyết định nhanh

| Điều gì xảy ra? | Kiểm tra đầu tiên | Hành động tiếp theo |
|---|---|---|
| Mất một replica, slots vẫn OK | Replica count/AZ placement | Khôi phục replica và đo lag |
| Mất primary, replica còn khỏe | Quorum, election, CLUSTER NODES | Đợi/promote tự động theo cluster, refresh client |
| Mất primary và tất cả replicas shard | Slot coverage, backup/source of truth | Khôi phục dữ liệu, không ép fake primary |
| Có MOVED liên tục | Slot map, routing, advertised IP | Bật/kiểm tra topology refresh |
| Có ASK trong reshard | Migrating/importing state | Client dùng ASKING theo command, retry giới hạn |
| CLUSTERDOWN trên mọi slot | Majority, cluster_state, full-coverage | Chẩn đoán cluster-wide trước khi đổi config |
| Chỉ một số slots lỗi | Primary/replica group, full coverage policy | Isolate blast radius, fallback theo shard |
| Node trả PING nhưng write không được | Role, quorum, cluster bus | Không suy khỏe từ PONG |
| Client SET timeout sau failover | Outcome unknown | Không replay mù; xác minh/idempotency |
| Mất AZ khiến AZ khác quá tải | Capacity N-1 | Limit load và mở rộng sau khi đảm bảo dữ liệu |
| Dữ liệu business thiếu sau promotion | Replication RPO, event IDs | Reconcile từ nguồn giao dịch chính |

**Kết luận:** Redis Cluster có thể **tự phát hiện và thay primary của một shard** khi điều kiện bầu chọn, replica và majority được đáp ứng. Nhưng sự sống sót của một node không quyết định toàn bộ khả năng phục vụ. Điều quan trọng là **slot ownership, số bản sao còn lại, bố trí qua failure domains, chính sách full coverage, network partition, năng lực vùng còn sống và hành vi của Java client sau topology change**. Đối với dữ liệu cần chính xác, replication bất đồng bộ và failover không thay được persistence, backup, idempotency và transaction ledger. Hãy thiết kế để mất một node/AZ là tình huống đã được mô phỏng và đo lường, không phải điều chỉ được hy vọng sẽ hoạt động.

### Tài liệu Redis chính thức

- [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — slots, election, failure detection, epochs và consistency.
- [Redis Cluster tutorial / scaling](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) — tạo Cluster, replication, failover và resharding.
- [CLUSTER INFO](https://redis.io/docs/latest/commands/cluster-info/) — trạng thái cluster và slot coverage.
- [CLUSTER NODES](https://redis.io/docs/latest/commands/cluster-nodes/) — nodes, flags, roles, slots và configuration epochs.
- [CLUSTER SHARDS](https://redis.io/docs/latest/commands/cluster-shards/) và [CLUSTER SLOTS](https://redis.io/docs/latest/commands/cluster-slots/) — routing topology.
- [CLUSTER KEYSLOT](https://redis.io/docs/latest/commands/cluster-keyslot/) — xác định hash slot của key.
- [CLUSTER FAILOVER](https://redis.io/docs/latest/commands/cluster-failover/) — failover có kế hoạch và các tùy chọn đặc biệt.
- [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — async replication và PSYNC.
- [WAIT](https://redis.io/docs/latest/commands/wait/) / [WAITAOF](https://redis.io/docs/latest/commands/waitaof/) — chờ replication/persistence với những giới hạn đã nêu.
- [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — RDB/AOF và phục hồi.
- [Lettuce Redis client](https://redis.io/docs/latest/develop/clients/lettuce/) — Java client và Cluster topology.
- [Jedis Redis client](https://redis.io/docs/latest/develop/clients/jedis/) — Java client và Cluster support.
