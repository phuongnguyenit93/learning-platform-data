# Phân biệt nhận định lỗi chủ quan và khách quan trong Redis Sentinel

> **Chương:** Sentinel  
> **Dịch vụ:** `DATABASE_ENGINE_KEY_VALUE_REDIS`  
> **Trọng tâm:** Nhận định lỗi chủ quan (*Subjectively Down — SDOWN*), lỗi khách quan (*Objectively Down — ODOWN*), cấu hình `down-after-milliseconds`, `quorum`, đa số bầu leader, điều kiện failover, sự cố mạng, kiểm tra CLI và tích hợp Java Jedis.

Một hệ thống Redis có một primary lưu String, Hash, Set, Sorted Set, Streams, dữ liệu TTL cùng các replica được nhân bản bất đồng bộ. Nếu Sentinel S1 không liên hệ được primary trong 30 giây nhưng Sentinel S2 và S3 vẫn liên hệ bình thường, **primary có thật sự chết không**? Một lỗi đường mạng riêng của S1 có thể tạo ra nhận định sai. Nếu S1 lập tức promote replica mà không hỏi ai khác, hệ thống có nguy cơ xuất hiện hai primary trong hai phía mạng, dữ liệu ghi phân kỳ hoặc mất acknowledged writes.

Redis Sentinel cố ý tách ba câu hỏi:

1. **SDOWN:** Sentinel **riêng lẻ** có cho rằng instance đang down hay không?
2. **ODOWN:** Đã có **đủ Sentinel**, theo ngưỡng `quorum`, cùng đánh giá **primary** down hay chưa?
3. **Failover authorization:** Đã có một Sentinel được **đa số** bầu làm leader, đủ điều kiện chọn replica và thực hiện đổi vai trò hay chưa?

```text
Một Sentinel mất phản hồi PING hợp lệ đủ lâu
        |
        v
     SDOWN — nhận định riêng của Sentinel ấy
        |
        | Các Sentinel khác cùng báo master SDOWN?
        | Đủ quorum đã cấu hình?
        v
     ODOWN — đánh giá primary không khả dụng
        |
        | Có majority ủy quyền bầu leader?
        | Có replica phù hợp?
        v
     Failover — cố gắng đưa replica thành primary
        |
        v
     +switch-master — địa chỉ primary logic thay đổi
```

**Không đồng nhất các trạng thái:** một `+sdown` không có nghĩa đã ODOWN, một `+odown` không có nghĩa failover đã hoàn tất, và một `+switch-master` không bảo đảm rằng các write đã ACK trước đó còn nguyên vẹn sau promotion do Redis replication mặc định là bất đồng bộ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt chính xác SDOWN, ODOWN và giai đoạn bầu leader.
- Giải thích Sentinel theo dõi primary, replica và các Sentinel khác thế nào.
- Mô tả `PING` và `down-after-milliseconds` khi hình thành SDOWN.
- Nêu những phản hồi PING được Sentinel chấp nhận.
- Phân tích quorum và majority bằng các tình huống 3/5 Sentinel.
- Biết ODOWN **chỉ áp dụng cho primary**, còn replica và Sentinel khác có thể SDOWN.
- Đọc event `+sdown`, `-sdown`, `+odown`, `-odown`, `+try-failover`, `+elected-leader` và `+switch-master`.
- Sử dụng lệnh `SENTINEL MASTER`, `SENTINEL SENTINELS`, `SENTINEL REPLICAS` và `SENTINEL CKQUORUM` để chẩn đoán.
- Phân tích lỗi process, quá tải, TLS/ACL, network partition và mất liên lạc giữa Sentinel.
- Phân biệt Sentinel quorum với ACK replication hoặc consensus commit dữ liệu.
- Tổ chức Java Jedis kết nối qua Sentinel và xử lý timeout quanh failover.
- Thiết kế metric, runbook và lab an toàn không chủ động phá cụm dùng chung.

## 2. Redis Sentinel là control plane, không phải nơi lưu dữ liệu ứng dụng

Redis Sentinel giám sát một hay nhiều **master set**: mỗi nhóm gồm primary và những replica của primary ấy. Sentinel cung cấp ba vai trò chính: theo dõi sức khỏe, tự động điều phối failover, và công bố địa chỉ primary hiện tại cho client.

```mermaid
flowchart TB
  J["Java Jedis Sentinel-aware"] -->|Hỏi primary hiện tại| S1["Sentinel S1"]
  J -->|SET/HSET/XADD| P[("Redis primary")]
  P -->|Async replication| R1[("Replica R1")]
  P -->|Async replication| R2[("Replica R2")]
  S1 -.PING/INFO.-> P
  S2["Sentinel S2"] -.PING/INFO.-> P
  S3["Sentinel S3"] -.PING/INFO.-> P
  S1 <-. Trao đổi .-> S2
  S2 <-. Trao đổi .-> S3
  S1 <-. Trao đổi .-> S3
```

Sentinel **không** thay primary để xử lý `GET`/`SET`/`XADD` và không lưu một bản copy transactional của dữ liệu thay cho replica. **Replicas**, chứ không phải Sentinel, tham gia lưu bản sao dữ liệu Redis.

Với Redis Cluster có hash slots, bộ phát hiện lỗi/failover nằm trong **Redis Cluster** và có các quy tắc riêng. Bài này nói về **Sentinel + Redis replication không sharding**, không dùng SDOWN/ODOWN của Sentinel để giải thích trực tiếp thuật toán failover Cluster.

### 2.1. Một master set có tên logic

Ví dụ cấu hình trong file Sentinel:

```conf
sentinel monitor mymaster 10.10.0.10 6379 2
```

- `mymaster` là tên logic của nhóm Redis.
- `10.10.0.10:6379` là địa chỉ primary ban đầu mà Sentinel giám sát.
- `2` là **quorum để xác nhận ODOWN**, không phải số replica hay số lần thử PING.

Sau failover, địa chỉ primary theo tên logic `mymaster` có thể đổi. Ứng dụng nên truy vấn Sentinel hoặc dùng client library Sentinel-aware thay vì hardcode IP primary từ lúc triển khai.

## 3. Bảng so sánh SDOWN và ODOWN

| Khía cạnh | SDOWN — Subjectively Down | ODOWN — Objectively Down |
| --- | --- | --- |
| Bản chất | Nhận định lỗi **cục bộ** của một Sentinel | Kết luận một Sentinel tổng hợp từ **đủ nhận định** theo quorum |
| Căn cứ | Không nhận `PING` hợp lệ suốt ngưỡng thời gian | Chính Sentinel thấy primary SDOWN và hỏi được đủ Sentinel khác cùng thấy down |
| Đối tượng | Primary, replica, Sentinel khác | **Chỉ primary** |
| Ngưỡng | `down-after-milliseconds` | `quorum` theo master set |
| Event vào trạng thái | `+sdown` | `+odown` |
| Event rời trạng thái | `-sdown` | `-odown` |
| Có thể xảy ra chỉ tại S1? | Có | Với quorum=2 cần thêm nhận định khác |
| Đủ để promote replica? | Không | Chưa đủ; phải có leader được ủy quyền và replica hợp lệ |
| Khi network bị chia cắt? | Có thể là góc nhìn sai của một observer | Có thể là góc nhìn chung của một nhóm observer, không chứng minh máy chủ đã chết |
| Liên quan data safety? | Chỉ giúp phát hiện và phân loại tình trạng | Chỉ là điều kiện để xét failover, không chứng minh độ bền write |

Nhớ một câu: **SDOWN = một Sentinel nghĩ không kết nối được; ODOWN = đã đủ Sentinel cùng nghĩ primary không kết nối được.**

## 4. SDOWN hình thành từ PING và down-after-milliseconds

Redis Sentinel kiểm tra những instance nó theo dõi bằng các thao tác định kỳ. Một instance đạt SDOWN theo góc nhìn một Sentinel khi Sentinel ấy **không nhận được phản hồi PING hợp lệ trong toàn bộ khoảng `down-after-milliseconds`**.

Ví dụ:

```conf
sentinel down-after-milliseconds mymaster 30000
```

Giá trị `30000` tính bằng **milliseconds = 30 giây**. Một lần network packet bị mất không nhất thiết đủ để SDOWN.

### 4.1. Phản hồi PING nào hợp lệ?

Theo hướng dẫn Redis Sentinel, các phản hồi PING được chấp nhận gồm:

- `+PONG`: Redis phản hồi bình thường.
- `-LOADING`: Redis đang nạp dữ liệu; có phản hồi được Sentinel coi là hợp lệ cho liveness.
- `-MASTERDOWN`: một phản hồi lỗi đặc biệt cũng được tính là hợp lệ theo phép kiểm tra PING này.

Các phản hồi khác hoặc **không có phản hồi** được coi là không hợp lệ cho mục đích đánh giá. Ngoài ra, một **logical primary** lại tự báo mình là replica qua `INFO` có thể bị xem là down trong ngữ cảnh master set.

**Lưu ý:** `-LOADING` được coi hợp lệ cho phép kiểm tra PING **không có nghĩa** Redis sẵn sàng xử lý mọi request nghiệp vụ. Phân biệt liveness của process với readiness của data service.

### 4.2. Khoảng không phản hồi phải liên tục

Giả sử ngưỡng 30 giây:

```text
t=0s   PONG
t=12s  PING không nhận response
t=29s  PONG
t=40s  Một request timeout
t=55s  PONG

Không có khoảng 30 giây liên tục không có phản hồi hợp lệ.
=> Chưa đủ bằng chứng cho SDOWN trong kịch bản này.
```

Nếu Redis chỉ trả phản hồi hợp lệ mỗi 29 giây, việc nhận định SDOWN sẽ khác với trường hợp nó im lặng hoàn toàn hơn 30 giây. Ngưỡng không phải “sau khi có một lệnh GET chậm 30 giây thì chắc chắn primary đã chết”.

### 4.3. Vì sao SDOWN vẫn xảy ra khi primary còn sống?

- Một Sentinel bị mất mạng tới Redis.
- Firewall, routing hoặc NAT chặn đường PING.
- Redis đang quá tải CPU, có Lua script dài hoặc bị nghẽn event loop.
- Sentinel thiếu quyền ACL, lỗi TLS hoặc password nên không kiểm tra được.
- Host chạy Sentinel bị pause hoặc không có network ổn định.
- Primary bị restart/load dữ liệu hoặc trả phản hồi không hợp lệ.
- Một logical master bất ngờ báo role là replica.

Vì vậy SDOWN là **cảm nhận tại một điểm quan sát**, không phải chứng nhận vật lý rằng tiến trình Redis đã dừng.

## 5. Chỉ một Sentinel thấy SDOWN thì chuyện gì xảy ra?

Giả sử S1, S2, S3 giám sát primary P với quorum=2:

```text
S1 --X--> P  : không nhận phản hồi đủ 30s -> S1 SDOWN
S2 -----> P  : nhận PONG                  -> S2 không SDOWN
S3 -----> P  : nhận PONG                  -> S3 không SDOWN

Số Sentinel thấy P down: 1
Quorum yêu cầu: 2
=> Chưa ODOWN.
=> Không thực hiện failover chỉ dựa vào S1.
```

Đây là cơ chế quan trọng để **giảm false positive** do lỗi đường mạng của một Sentinel. Khi S1 lại nhận phản hồi hợp lệ, nó có thể phát `-sdown`, nghĩa là **S1 không còn coi P ở SDOWN**.

`-sdown` không đồng nghĩa các dịch vụ Java đã phục hồi, mọi replica đang bắt kịp hoặc không có write mất. Nó chỉ là việc **gỡ một nhận định của một observer**.

## 6. ODOWN cần quorum — nhưng “khách quan” có giới hạn

ODOWN được hình thành khi một Sentinel đánh giá **primary** là SDOWN và nhận đủ báo cáo từ các Sentinel giám sát cùng primary, đạt ít nhất `quorum`.

```text
S1: P down   \
S2: P down    +--> quorum 2 đạt -> S1/S2 có thể ODOWN P
S3: P khỏe   /
```

Các Sentinel trao đổi qua giao thức nội bộ, trong đó có lệnh `SENTINEL is-master-down-by-addr` dùng để hỏi Sentinel peer có cho rằng primary down hay không.

```text
SENTINEL is-master-down-by-addr <ip> <port> <epoch> <runid>
```

Đây không phải health check bình thường cho ứng dụng; lệnh nội bộ còn liên quan tới bầu chọn theo epoch. Để quan sát, dùng `SENTINEL MASTER` và `SENTINEL CKQUORUM` thay vì tự gửi RPC này tùy tiện.

### 6.1. ODOWN không phải chứng minh máy chủ đã tắt

Nếu S1/S2 ở cùng phía một network partition không thấy P nhưng nhóm client phía P vẫn ghi được, S1/S2 có thể đạt quorum ODOWN **dù P vẫn đang chạy**. Tên “Objectively Down” nghĩa là dựa trên **nhiều nhận định theo quy tắc**, không phải có người kiểm tra nguồn điện máy chủ.

### 6.2. ODOWN không áp dụng cho replica/Sentinel

Sentinel giám sát replica và peer Sentinel nhưng chỉ **primary** mới được đánh dấu ODOWN. Replica bị SDOWN có thể bị loại khỏi danh sách ứng viên promote; không có trạng thái “ODOWN của replica” theo cơ chế Sentinel.

### 6.3. ODOWN có thể được xóa

Khi nhận định từ các peer không còn đủ hoặc trạng thái P phục hồi, Sentinel có thể phát `-odown`. Event chỉ phản ánh quá trình **đánh giá** tại thời điểm đó, không phủ nhận từng có sự cố hay từng có failover.

## 7. Quorum phát hiện lỗi khác majority ủy quyền failover

**Quorum** là số Sentinel cần cùng cho rằng primary down để đạt ODOWN. **Majority** là số Sentinel cần ủy quyền một Sentinel làm leader tiến hành failover.

```mermaid
flowchart TD
 A["Sentinel S1 không nhận PING hợp lệ"] --> B["SDOWN trên S1"]
 B --> C{"Đủ nhận định theo quorum?"}
 C -->|Không| D["Chỉ ghi nhận SDOWN và điều tra"]
 C -->|Có| E["ODOWN của primary"]
 E --> F{"Đủ majority ủy quyền leader?"}
 F -->|Không| G["Chưa được phép failover"]
 F -->|Có| H{"Có replica đủ điều kiện?"}
 H -->|Không| I["Chưa thể hoàn tất failover"]
 H -->|Có| J["Promote replica, cập nhật cấu hình"]
 J --> K["+switch-master"]
```

Với `N` Sentinel đã biết:

```text
majority = floor(N / 2) + 1

N = 3 -> majority = 2
N = 5 -> majority = 3
N = 7 -> majority = 4
```

Khi bầu leader, số ủy quyền cần đáp ứng **đa số** và **không thấp hơn quorum**. Có thể tóm tắt điều kiện về số lượng:

```text
minimum authorizations = max(quorum, majority)
```

Đây là cách nhớ **ngưỡng phiếu**, không thay toàn bộ logic epoch/timeouts và state machine Sentinel.

### 7.1. Vì sao không đủ ODOWN là tự failover?

ODOWN chỉ là kết luận về primary. Redis còn cần:
1. Sentinel leader được bầu để tránh nhiều node tự promote khác nhau.
2. Cấu hình version/epoch hợp lệ.
3. Replica khỏe và đủ điều kiện được chọn.
4. Thao tác đổi role và truyền cấu hình mới thành công.

Một trạng thái `+odown` có thể tồn tại mà **không xuất hiện `+switch-master`** do thiếu majority, không có replica phù hợp hoặc failover đang thất bại.

## 8. Bài toán số học với 3 và 5 Sentinel

| N Sentinel | Quorum | Số nhận định cần để ODOWN | Số ủy quyền leader tối thiểu | Điểm cần nhớ |
| ---: | ---: | ---: | ---: | --- |
| 3 | 1 | 1 | 2 | Một người có thể ODOWN nhưng **không tự failover** |
| 3 | 2 | 2 | 2 | Cấu hình phổ biến |
| 3 | 3 | 3 | 3 | Một người không reachable có thể chặn failover |
| 5 | 2 | 2 | 3 | Đủ ODOWN chưa chắc đủ majority |
| 5 | 3 | 3 | 3 | Quorum trùng majority |
| 5 | 4 | 4 | 4 | Khó failover hơn khi mất nhiều Sentinel |
| 5 | 5 | 5 | 5 | Cần tất cả cùng đủ điều kiện |

Bảng là bài tập **cơ chế quyết định**, không phải mọi lựa chọn đều là cấu hình production tốt.

### 8.1. Năm Sentinel, quorum=2: nhóm S1/S2 bị cô lập

```text
S1 thấy P down.
S2 thấy P down.
S1 và S2 trao đổi được với nhau.
S3/S4/S5 không reachable từ S1/S2.

=> Quorum 2 có thể đạt ODOWN ở S1/S2.
=> Majority của 5 là 3, nhưng chỉ có 2 Sentinel.
=> Nhóm này KHÔNG đủ ủy quyền leader.
=> Không được failover từ phía thiểu số.
```

### 8.2. Năm Sentinel, quorum=4: ba người thấy down

```text
S1/S2/S3 cùng báo SDOWN.
S4/S5 báo P còn khỏe hoặc không có phản hồi.
Quorum = 4, majority = 3.

=> Dù ba người là majority, chưa đạt quorum 4.
=> Không ODOWN và không failover theo cơ chế này.
```

### 8.3. Ba Sentinel, quorum=1: một người đủ để ODOWN

`quorum=1` khiến detection nhạy với góc nhìn đơn lẻ, nhưng nếu **ba Sentinel đã biết nhau**, bầu leader vẫn cần majority=2. Vì vậy chỉnh quorum về 1 **không phải mẹo bỏ qua majority** khi mất hai Sentinel.

## 9. Cấu hình ảnh hưởng nhận định lỗi

Ví dụ cho một Sentinel trong **lab riêng**:

```conf
port 26379
sentinel monitor mymaster 10.10.0.10 6379 2
sentinel down-after-milliseconds mymaster 30000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
```

Mỗi Sentinel production cần cấu hình/port/host và đường mạng riêng, file cấu hình có thể ghi lại trạng thái (Sentinel thường cập nhật cấu hình khi topology/epoch thay đổi). Các IP trên chỉ là ví dụ, không chỉ dẫn kết nối tới một instance thật.

| Tham số | Định nghĩa | Nhầm lẫn phổ biến |
| --- | --- | --- |
| `sentinel monitor ... 2` | Quorum cho đánh giá master ODOWN | **Không** phải 2 replica ACK |
| `down-after-milliseconds 30000` | Khoảng không có PING hợp lệ trước SDOWN | Không bảo đảm promote trong 30 giây |
| `failover-timeout 180000` | Điều phối/giới hạn các hoạt động failover | Không phải thời gian bắt đầu SDOWN |
| `parallel-syncs 1` | Số replica tái cấu hình/đồng bộ song song sau promotion | Không tạo quorum |
| `replica-priority` trên replica | Giới hạn/thứ tự lựa chọn replica promote | Không trực tiếp xác định ODOWN |

Không chỉnh các ngưỡng ngay trên production khi chưa đo network jitter, p99, lỗi false positive và mục tiêu RTO/RPO. **Giảm quá thấp** `down-after-milliseconds` có thể gây nhận định down do gián đoạn ngắn; **tăng quá cao** làm phát hiện lỗi chậm.

## 10. Ví dụ timeline từ +sdown tới +switch-master

Cho 3 Sentinel, quorum=2, `down-after-milliseconds=10000`, primary thật sự không phản hồi:

```text
T0          Primary ngừng đáp ứng PING hợp lệ.
T0 + ~10s   S1 phát +sdown master mymaster ...
T0 + ~11s   S2 phát +sdown master mymaster ...
T0 + ...    S1/S2 trao đổi, ít nhất hai nhận định -> +odown.
Sau đó      Một Sentinel thử bầu leader -> +try-failover.
Tiếp theo   Đủ majority 2/3 -> +elected-leader.
Tiếp theo   Chọn replica, yêu cầu REPLICAOF NO ONE.
Cuối cùng   Sentinel quan sát role mới và phát +switch-master.
```

Các mốc `~10s` và `~11s` **chỉ minh họa**, không phải SLA chính xác. Thực tế còn phụ thuộc tần suất PING, network, peer RPC, election, config epoch và thời gian promote/resync.

### 10.1. Ba event có ý nghĩa khác nhau

- `+sdown`: **một observer** đánh dấu lỗi.
- `+odown`: observer ấy đã đạt **quorum** đánh giá primary lỗi.
- `+switch-master`: Sentinel đã biết **địa chỉ primary logic mới** sau thay đổi cấu hình.

Không tự động công bố “failover thành công” khi log mới có `+odown`.

### 10.2. Event có thể không đồng bộ giữa Sentinels

S1 đã ODOWN trong khi S3 vẫn thấy primary bình thường có thể là trạng thái nhất thời đúng theo mô hình phân tán. Log của một Sentinel không đại diện cho mọi Sentinel ngay lập tức.

## 11. Network partition và nguy cơ nhận định sai

Sơ đồ:

```text
Zone A                                 Zone B
------                                 ------
Primary P còn sống                     Sentinel S1 không thấy P
Client A vẫn ghi P                      Sentinel S2 không thấy P
                                       Replica R vẫn có thể được S1/S2 thấy
Sentinel S3 có thể liên hệ P            Liên kết giữa các bên bị phân vùng
```

Nếu S1/S2 đạt quorum và có majority, chúng có thể bầu leader promote R dù P còn sống ở phía bên kia. Sentinel ra quyết định theo **khả năng liên lạc**, không bằng phép đo trạng thái điện/ổ cứng của P.

### 11.1. Hệ quả với acknowledged writes

Redis replication mặc định là **bất đồng bộ**. Nếu primary cũ tiếp tục ACK write nhưng replica mới chưa nhận write ấy, khi hai phía mạng nối lại primary cũ có thể bị đưa về replica và đồng bộ theo primary mới. **Các write chỉ nằm trên primary cũ có thể biến mất.**

Sentinel tăng khả dụng nhưng không bảo đảm **zero acknowledged write loss**. Cần xem RPO, AOF/RDB, replica ACK, ứng dụng idempotent và dữ liệu nguồn có thẩm quyền.

### 11.2. Placement quan trọng hơn việc chỉ đếm ba process

Ba Sentinel đặt chung một máy ảo/availability zone có thể cùng chịu một network fault. Đặt Sentinel phân tán theo fault domains, network paths đại diện cho client và Redis nodes giúp quyết định lỗi đáng tin hơn.

## 12. Một replica SDOWN khác một primary ODOWN

Sentinel có thể đánh dấu:
- Primary SDOWN và sau đó primary ODOWN.
- Replica SDOWN.
- Peer Sentinel SDOWN.

Nhưng **không có ODOWN cho replica/Sentinel**. Lý do: chuyển primary chỉ cần khi primary gặp lỗi; mất một replica là vấn đề **capacity/HA redundancy** và ảnh hưởng chọn ứng viên.

Nếu replica R1 đang SDOWN, leader thường **không chọn R1 để promote**. Những replica còn lại còn phải đạt điều kiện phù hợp như network, thời gian mất liên kết, `replica-priority` và replication offset.

### 12.1. Có ODOWN nhưng không có replica tốt

```text
Primary P: ODOWN.
Leader S2: được majority bầu.
Replica R1: SDOWN.
Replica R2: quá cũ hoặc không được phép promote.
=> Không có ứng viên promotion đủ điều kiện.
=> Chưa thể hoàn tất failover dù đã đạt ODOWN/election.
```

Đừng ép manual promote một replica không đủ điều kiện chỉ vì status ODOWN gây lo lắng.

## 13. Epoch và bầu leader

Sentinel sử dụng **configuration epoch** để version hóa cấu hình master set sau failover và tránh nhiều Sentinel tạo cấu hình cạnh tranh cùng phiên bản.

- Khi ODOWN, Sentinel có thể đề nghị thực hiện failover.
- Các Sentinel tham gia **bầu chọn** một leader theo quy tắc và epoch.
- Leader phải được **đa số** ủy quyền, ít nhất đáp ứng ngưỡng quorum tương ứng.
- Leader chọn replica, điều phối role changes, phát tán cấu hình mới.
- Sentinel khác nhận cấu hình với epoch mới để biết primary hiện hành.

### 13.1. Majority của control plane không đồng nghĩa quorum commit dữ liệu

Bầu leader là phiếu **ai được điều hành chuyển primary**, không phải phiếu **mỗi replica đã fsync write X**. Một write có thể bị mất sau failover dù epoch/leader election được thực hiện đúng.

### 13.2. Vì sao không có nhiều leader cùng hợp lệ?

Cơ chế voting/epoch và majority được thiết kế để không hai Sentinel cùng có quyền thay đổi cấu hình bằng một epoch như nhau. Tuy nhiên việc truyền cấu hình mới tới mọi node/client vẫn có thể có độ trễ, và trạng thái hai phía partition vẫn cần được hội tụ.

## 14. Event logs và Pub/Sub

Sentinel phát nhiều event log/notification. Một số tên rất có ích:

| Event | Đọc là | Không chứng minh |
| --- | --- | --- |
| `+sdown` | Instance bị Sentinel này coi là down | ODOWN hay failover |
| `-sdown` | Sentinel không còn đánh giá SDOWN | Mọi khách hàng đã phục hồi |
| `+odown` | Quorum đủ để đánh giá primary down | Leader được bầu |
| `-odown` | Quorum down không còn theo góc nhìn hiện tại | Chưa từng có sự cố |
| `+try-failover` | Sentinel bắt đầu một nỗ lực failover | Failover chắc chắn thành công |
| `+elected-leader` | Leader được bầu theo epoch | Replica đã promote |
| `+selected-slave` | Một replica được chọn | Đã xong đổi vai trò |
| `+failover-end` | Quá trình failover đạt trạng thái kết thúc | Mọi client đã reconnect |
| `+switch-master` | Địa chỉ primary logic đã đổi | Không mất dữ liệu |
| `+sentinel` | Phát hiện một Sentinel khác | Peer đó luôn reachable |
| `+tilt`/`-tilt` | Sentinel vào/ra TILT | Primary chết |

Tên event có thể giữ cách gọi legacy `slave` trong output dù tài liệu dùng từ replica.

### 14.1. Theo dõi event trong lab

Trên Sentinel endpoint (không phải Redis data node):

```bash
redis-cli -h 127.0.0.1 -p 26379 PSUBSCRIBE '+sdown' '-sdown' '+odown' '-odown' '+switch-master'
```

Đây là thao tác **quan sát**. Không cần chủ động gây lỗi; nếu không có sự kiện trong một cụm khỏe mạnh, đó là bình thường.

Sentinel cung cấp Pub/Sub event nhưng **không phải durable event stream**. Một client mất kết nối có thể bỏ lỡ thông báo, nên cần đọc lại trạng thái qua `SENTINEL MASTER`/`GET-MASTER-ADDR-BY-NAME`.

## 15. SENTINEL MASTER: trạng thái từ một góc nhìn

Chạy trên Sentinel đang giám sát nhóm:

```redis
SENTINEL MASTER mymaster
```

Một phản hồi dạng key-value minh họa:

```text
name                     mymaster
ip                       10.10.0.10
port                     6379
flags                    master,s_down
last-ok-ping-reply       31000
down-after-milliseconds  30000
quorum                   2
num-slaves               2
num-other-sentinels      2
config-epoch             17
```

Ý nghĩa:

- `flags`: trạng thái **Sentinel đang được hỏi** đánh giá, có thể có `s_down` hoặc `o_down`.
- `last-ok-ping-reply`: thời gian từ phản hồi PING hợp lệ cuối, thường **milliseconds**.
- `down-after-milliseconds`: ngưỡng SDOWN, **milliseconds**.
- `quorum`: số nhận định down cần cho ODOWN.
- `num-other-sentinels`: số Sentinel peer đã **biết tới**, không nhất thiết đều khỏe.
- `config-epoch`: thông tin version của cấu hình failover.

Không giả định mọi phiên bản RESP trả các field theo cùng thứ tự; nên parse theo tên field và xác minh phiên bản.

### 15.1. Hỏi cả S1, S2 và S3

```bash
redis-cli -p 26379 SENTINEL MASTER mymaster
redis-cli -p 26380 SENTINEL MASTER mymaster
redis-cli -p 26381 SENTINEL MASTER mymaster
```

Khác nhau về `flags` hoặc thời gian PING có thể là dấu hiệu network partition hoặc thời điểm quan sát khác nhau. Không phủ nhận quan sát từ S1 chỉ vì S2 chưa thấy lỗi.

## 16. SENTINEL CKQUORUM: khả năng đạt quorum và majority

Cú pháp:

```redis
SENTINEL CKQUORUM mymaster
```

Trên nhóm đủ Sentinel reachable, kết quả có thể dạng:

```text
OK 3 usable Sentinels. Quorum and failover authorization can be reached
```

Nếu không đủ:

```text
NOQUORUM <count> usable Sentinels. Not enough available Sentinels ...
```

Lệnh này kiểm tra **control plane có thể đạt quorum và đa số để ủy quyền failover hay không**.

**CKQUORUM không xác nhận:**
- Primary đang down/ODOWN hay không.
- Replica có đủ dữ liệu mới nhất hay không.
- Failover đã diễn ra hoặc sắp thành công.
- Redis có AOF/backup an toàn hay không.
- Các client đang kết nối đúng primary hay không.

Nó là **một health check quan trọng của Sentinel**, nhưng không thay health check toàn bộ data plane.

### 16.1. NOQUORUM không phải lý do tự giảm quorum

Khi thấy `NOQUORUM`, kiểm tra peer discovery, mạng giữa Sentinel, số process sống và cấu hình master set. Nếu giảm quorum chỉ để chỉ một Sentinel có thể ra quyết định, có thể làm tăng nguy cơ false failover và vẫn chưa đủ majority. Mọi thay đổi cần review HA/RPO.

## 17. Các lệnh quan sát Sentinel cần biết

Chạy trên Sentinel endpoint:

```redis
PING
SENTINEL MASTER mymaster
SENTINEL MASTERS
SENTINEL SENTINELS mymaster
SENTINEL REPLICAS mymaster
SENTINEL CKQUORUM mymaster
SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

| Lệnh | Tác dụng | Cạm bẫy |
| --- | --- | --- |
| `SENTINEL MASTER` | Trạng thái master set theo Sentinel hiện tại | Không đại diện mọi observer |
| `SENTINEL MASTERS` | Các master set được Sentinel biết | Không có nghĩa đều khỏe |
| `SENTINEL SENTINELS` | Peer Sentinel mà local Sentinel đã phát hiện | Đã biết không đồng nghĩa reachable |
| `SENTINEL REPLICAS` | Danh sách replica và flags | Có replica không đồng nghĩa có replica promote được |
| `SENTINEL CKQUORUM` | Kiểm tra khả năng đạt quorum/majority | Không tự xét lỗi primary |
| `SENTINEL GET-MASTER-ADDR-BY-NAME` | Địa chỉ primary logic hiện hành | Có thể thay đổi theo failover |

`SENTINEL FAILOVER` và `SENTINEL RESET` **không** phải lệnh chẩn đoán read-only; chúng có thể tác động role/topology/metadata. Không dùng để kiểm tra bài học trên production.

### 17.1. Đừng quên so với Redis data node

Một primary/replica còn có:

```redis
ROLE
INFO replication
PING
```

Các lệnh này chạy trên **Redis data node**, không phải Sentinel. Kết hợp kết quả từ hai tầng để phân biệt “Sentinel không thấy P” với “P vẫn phục vụ ở một phía mạng”.

## 18. Peer discovery và giao tiếp giữa Sentinel

Sentinels có cơ chế tự khám phá nhau khi giám sát cùng master set, thông qua message trên channel nội bộ `__sentinel__:hello` của Redis data nodes và trao đổi trực tiếp giữa Sentinel.

Do đó, muốn có quorum thực sự, cần:
- Sentinel→primary/replica kết nối đúng.
- Sentinel↔Sentinel kết nối đúng.
- IP/port công bố có thể truy cập giữa các zone/network.
- Đồng nhất tên master set và thông tin chủ đạo.
- ACL/TLS và quyền cần thiết cho monitoring/discovery.
- Sentinel config được lưu và có khả năng viết lại khi cấu hình đổi.

Một cấu hình lỗi NAT, địa chỉ `announce-ip`/`announce-port` sai hoặc firewall chặn peer-to-peer có thể khiến S1 SDOWN primary nhưng không hỏi được S2/S3 để đạt ODOWN.

### 18.1. Tại sao không cứ chạy cả ba Sentinel trên một VM?

Số lượng process ba không tương đương chịu ba lỗi độc lập khi VM, ổ đĩa, switch hoặc power domain là một. Đặt Sentinel ở các fault domains khác nhau và kiểm thử network partitions theo thiết kế mới có ý nghĩa cho HA.

## 19. False positives do CPU, Lua, disk, host pause và clock

Một Redis process còn chạy nhưng có long-running Lua script, command nặng, overload CPU hoặc host pause có thể chậm phản hồi. Nếu nhiều Sentinel cùng thấy P không đáp ứng `down-after-milliseconds`, họ có thể đạt ODOWN và failover mặc dù quá trình chưa crash.

Ngoài network/CPU, Redis Sentinel có **TILT mode** khi phát hiện thời gian hệ thống trôi bất thường hay tiến trình bị pause đủ nghiêm trọng. Sự kiện `+tilt`/`-tilt` chỉ báo Sentinel cần thận trọng với phép đo thời gian; nó không đồng nghĩa primary đã chết.

### 19.1. Điều tra nguyên nhân nào?

- Redis `SLOWLOG` và latency metrics.
- CPU, RAM, disk I/O, fork/COW, AOF rewrite/RDB save và network.
- TLS, ACL, authentication và certificate rotation.
- Thời gian host, NTP, VM suspensions.
- Sentinel logs, Redis logs, packet loss từ **từng Sentinel**.
- Các lệnh/script nặng hoặc data scans làm event loop bị chặn.

**Không** sử dụng `DEBUG SLEEP` trên Redis đang phục vụ người dùng để “thử xem Sentinel có SDOWN không”. Nó có thể gây outage thật và kích hoạt failover.

## 20. Nhìn lỗi theo thời gian thay vì kết luận từ một flag

Một timeline sự cố mẫu:

```text
10:00:00  Redis P còn sống; firewall chặn đường S1->P.
10:00:30  S1 +sdown P.
10:00:32  S2 và S3 vẫn nhận PONG từ P.
10:00:35  S1 hỏi peer; không đủ quorum.
10:00:50  Firewall phục hồi; S1 -sdown.
10:01:00  Mọi Sentinel nhận PONG; không có +odown.
```

Nếu operator chỉ đọc S1 lúc 10:00:33 sẽ thấy primary `s_down`, nhưng không nên chủ động promote replica. Nếu operator chỉ đọc lúc 10:01:00 lại có thể bỏ lỡ gián đoạn trước đó; phải lưu event logs để dựng lại.

### 20.1. Giữ timestamp UTC trong incident

Mỗi log từ Sentinel, Redis data node, Java API và load balancer nên có timestamp quy đổi thống nhất. Nếu đồng hồ lệch nhau vài chục giây, việc suy ra thứ tự SDOWN→ODOWN→switch-master dễ sai.

## 21. Sentinel failover không loại bỏ mất dữ liệu do replication bất đồng bộ

Redis primary có thể ACK trước khi replica được chọn đã nhận write.

```text
t0 Primary P: stock=10; replica R: stock=10
t1 Java DECRBY stock 1 gửi P
t2 P trả 9 cho Java; R vẫn stock=10
t3 S1/S2: P ODOWN
t4 R được promote thành primary
t5 Java đọc stock=10 từ primary mới
```

Đây là **acknowledged write loss** có thể xảy ra dù Sentinel làm đúng quá trình quorum/election/promotion.

Giảm rủi ro:
- `WAIT` sau write **trên cùng connection** để đợi replica ACK offset.
- `WAITAOF` ở Redis/version có AOF phù hợp để đợi fsync.
- `min-replicas-to-write`/`min-replicas-max-lag` để từ chối writes khi không đủ replica khỏe.
- AOF/RDB, backup và restore drill.
- Business operation ID, idempotency và nguồn dữ liệu giao dịch có thẩm quyền.

Nhưng **WAIT/WAITAOF không biến Redis thành strongly consistent database hoặc bảo đảm zero-loss tuyệt đối**; replica đã ACK có thể không phải replica được promote, còn network partition và lỗi thiết bị vẫn có thể gây rủi ro.

## 22. Java Jedis: dùng Sentinel-aware connection thay vì IP cố định

Ví dụ dùng `JedisSentinelPool` trên **lab**:

```java
import java.util.HashSet;
import java.util.Set;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisSentinelPool;

public final class SentinelClientDemo {
    public static void main(String[] args) {
        Set<String> sentinels = new HashSet<>();
        sentinels.add("127.0.0.1:26379");
        sentinels.add("127.0.0.1:26380");
        sentinels.add("127.0.0.1:26381");

        try (JedisSentinelPool pool =
                     new JedisSentinelPool("mymaster", sentinels)) {
            try (Jedis jedis = pool.getResource()) {
                jedis.set("lab:sentinel:004:demo", "v1");
                System.out.println(jedis.get("lab:sentinel:004:demo"));
            }
        }
    }
}
```

Cấu hình `mymaster` phải trùng tên trong Sentinel. Cách tạo client, TLS/ACL, auth, pooling, reconnect và class names có thể khác theo Jedis version; đoạn code dùng API truyền thống để minh họa và cần kiểm tra dependency thực tế trước khi chạy.

### 22.1. Khi primary đổi địa chỉ

Client bám cố định `10.10.0.10:6379` có thể nhận `READONLY` hoặc timeout khi node cũ thành replica. Sentinel-aware pool/client có thể theo dõi primary mới, nhưng:
- In-flight request có thể thất bại.
- Một write đã chạy có thể bị mất phản hồi.
- Không retry side effect `INCR`/`DECRBY`/`XADD` vô điều kiện.
- Dùng `operationId` để tra cứu trạng thái và thực hiện idempotent retry.
- Kiểm tra contract consistency/read-after-write và Redis persistence.

### 22.2. Không để ứng dụng tự promote vì một +sdown

Chuyển primary chỉ vì nghe một event `+sdown` bỏ qua quorum/majority và có thể dẫn tới split brain. Hãy dùng cơ chế topology chính thức của Sentinel và thư viện client thay vì tự viết “nếu S1 thấy down thì gửi REPLICAOF NO ONE tới R1”.

## 23. Monitoring: đo điều kiện HA, không chỉ đếm Sentinels

| Metric/event | Nguồn | Câu hỏi trả lời |
| --- | --- | --- |
| `+sdown`/`-sdown` theo observer | Log/Event của từng Sentinel | Ai không thấy instance và khi nào? |
| `+odown`/`-odown` | Log/Event | Đã đạt quorum hay chưa? |
| `+try-failover`/`+elected-leader` | Event | Leader election diễn ra thế nào? |
| `+switch-master` | Event | Đã đổi primary logic tới đâu? |
| `flags`, `quorum`, `down-after-milliseconds` | `SENTINEL MASTER` | Trạng thái và policy local |
| `num-other-sentinels` | `SENTINEL MASTER` | Có phát hiện đủ peer? |
| `SENTINEL CKQUORUM` | Sentinel | Có thể đạt quorum và majority? |
| `last-ok-ping-reply` | `SENTINEL MASTER` | PING hợp lệ gần đây nhất bao lâu? |
| Replica link/offset | `INFO replication` | Replica đã theo kịp primary chưa? |
| Role | `ROLE` | Node đang là primary hay replica? |
| Java `READONLY`/timeouts/reconnect | Application | Failover đang ảnh hưởng request? |
| Network/CPU/TILT | Host/Sentinel logs | Có nguyên nhân SDOWN giả không? |
| AOF/RDB backup status | Persistence metrics | Data safety có phù hợp RPO? |

**Không đánh giá bằng duy nhất `num-other-sentinels=2`**: có hai peer đã biết không có nghĩa hai peer luôn reachable hoặc đang cùng đánh giá primary.

### 23.1. Alert khác nhau theo mức độ

- Một Sentinel liên tục `+sdown`/`-sdown`: kiểm tra flapping network/CPU.
- Có `+odown`: khẩn cấp hơn, theo dõi election/replica.
- `CKQUORUM=NOQUORUM`: mất khả năng đủ phiếu để failover khi cần.
- Có `+switch-master`: cần xác minh ứng dụng reconnect, read/write routing, data loss và replica resync.
- Primary ODOWN nhưng không failover: kiểm tra majority, leader và ứng viên replica.

## 24. Runbook chẩn đoán an toàn

Khi nhận `+sdown` hoặc `+odown`:

1. Ghi **Sentinel nào** phát event, tên master set, IP/port và thời điểm.
2. Từ Sentinel ấy, chạy `SENTINEL MASTER mymaster` để xem `flags`, `last-ok-ping-reply`, quorum.
3. Từ các Sentinel khác, hỏi **cùng master set** để đối chiếu góc nhìn.
4. Chạy `SENTINEL CKQUORUM mymaster` từ nhiều Sentinel khi có thể.
5. Kiểm tra `SENTINEL SENTINELS mymaster` và kết nối peer-to-peer.
6. Kiểm tra primary/replicas bằng `PING`, `ROLE`, `INFO replication` từ các đường mạng phù hợp.
7. Xem CPU, I/O, TLS/ACL, firewall, route/NAT và log.
8. Nếu ODOWN, theo dõi `+try-failover`/`+elected-leader` và replica selection.
9. Nếu đã `+switch-master`, kiểm tra Java reconnect, lệch replica, business invariants và các write có kết quả chưa rõ.
10. Chỉ tiến hành hành động đổi role/force failover nếu **được phê duyệt bởi runbook vận hành**.

Không dùng `SENTINEL FAILOVER`, `SENTINEL RESET`, `REPLICAOF`, `DEBUG SLEEP`, kill process hoặc chặn mạng trên production làm “thí nghiệm chẩn đoán”.

### 24.1. Khi thấy +odown nhưng chưa +switch-master

Có thể:
- Đủ quorum nhưng **thiếu majority** để bầu leader.
- Replica đều SDOWN hoặc bị loại theo priority/lag.
- Leader election thất bại/timeout.
- Không gửi được lệnh promote hoặc role mới chưa được xác nhận.
- Network partition khiến các Sentinels không có góc nhìn đồng nhất.

Không cố tăng số lượt retry bằng việc chủ động force failover liên tục.

## 25. Bài thực hành quan sát trên môi trường test

**Điều kiện:** Redis Open Source có ba Sentinel lab riêng giám sát primary/replica test. Mọi lệnh đều hướng tới **quan sát**, không gây failover thật. Giả định Sentinel ở cổng `26379`, `26380`, `26381` và master set `mymaster`; thay bằng địa chỉ lab thực tế nếu khác.

### 25.1. Kiểm tra Sentinel endpoints

```bash
redis-cli -h 127.0.0.1 -p 26379 PING
redis-cli -h 127.0.0.1 -p 26380 PING
redis-cli -h 127.0.0.1 -p 26381 PING
```

Nếu cả ba trả `PONG`, chỉ có thể kết luận ba Sentinel endpoints đang đáp ứng; **không chứng minh primary healthy hoặc quorum peer connectivity**.

### 25.2. Đọc master state ở ba observer

```bash
redis-cli -p 26379 SENTINEL MASTER mymaster
redis-cli -p 26380 SENTINEL MASTER mymaster
redis-cli -p 26381 SENTINEL MASTER mymaster
```

Tạo bảng so sánh: `flags`, `last-ok-ping-reply`, `down-after-milliseconds`, `quorum`, `num-other-sentinels` và `config-epoch`. Dùng timestamp khi đọc.

### 25.3. Kiểm tra quorum và majority có thể đạt

```bash
redis-cli -p 26379 SENTINEL CKQUORUM mymaster
redis-cli -p 26380 SENTINEL CKQUORUM mymaster
redis-cli -p 26381 SENTINEL CKQUORUM mymaster
```

Kỳ vọng ở lab khỏe: lệnh cho biết có đủ Sentinel usable để đạt quorum và majority. Nếu `NOQUORUM`, ghi nhận lỗi và kiểm tra peer connectivity; **không** tự tắt service/giảm quorum để “thử nghiệm”.

### 25.4. Xem peer, replica và primary logic

```bash
redis-cli -p 26379 SENTINEL SENTINELS mymaster
redis-cli -p 26379 SENTINEL REPLICAS mymaster
redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

Đối chiếu địa chỉ primary Sentinel trả với `ROLE`/`INFO replication` trên data node, không tự giả định Redis primary lúc nào cũng ở `127.0.0.1:6379`.

### 25.5. Nghe event mà không gây lỗi

```bash
redis-cli -p 26379 PSUBSCRIBE '+sdown' '-sdown' '+odown' '-odown' '+switch-master'
```

Nếu không có event mới trong lab khỏe thì đó là bình thường. Để nhận một failure event thật, cần một bài diễn tập riêng được phê duyệt trên hạ tầng cô lập; bài này không yêu cầu chạy `DEBUG SLEEP` hay giết primary.

### 25.6. Dọn dữ liệu

Các lệnh chỉ đọc không tạo key nên **không cần xóa**. Nếu đã chạy ví dụ Jedis và ghi key lab, chỉ trên đúng primary test:

```redis
UNLINK lab:sentinel:004:demo
```

Không dùng `FLUSHDB`/`FLUSHALL`, không xóa cấu hình Sentinel hay đổi role để dọn bài.

## 26. Các bài tập tình huống

**Tình huống A — Một Sentinel không thấy primary:** Ba Sentinel, quorum=2; S1 SDOWN, S2/S3 thấy P hoạt động. Kết luận: **chưa ODOWN** và không failover chỉ từ S1.

**Tình huống B — Hai Sentinel cùng thấy down:** Ba Sentinel, quorum=2; S1/S2 SDOWN và trao đổi được với nhau. Có thể **ODOWN**. Nếu đủ majority 2/3 và có replica tốt, failover **có thể** được triển khai; P không nhất thiết đã chết vật lý.

**Tình huống C — Năm Sentinel bị chia mạng:** Quorum=2; S1/S2 SDOWN và chỉ liên hệ được nhau. Có thể đạt ODOWN nhưng **không đủ majority 3/5**, không ủy quyền leader hợp lệ.

**Tình huống D — Quorum cao:** Năm Sentinel, quorum=4; ba người thấy P down. **Chưa ODOWN** vì thiếu bốn nhận định, dù ba là majority.

**Tình huống E — Có ODOWN nhưng mọi replica đều lỗi:** Leader election được phép nhưng không có replica phù hợp; **failover không thể hoàn tất** cho tới khi có ứng viên đáp ứng yêu cầu.

**Tình huống F — SDOWN được gỡ:** S1 `+sdown` rồi `-sdown`, không có `+odown`. Đó có thể là một mất kết nối tạm thời, không phải bằng chứng đã promote.

**Tình huống G — CKQUORUM OK, không có replicas:** Control plane đủ quorum và majority, nhưng **data plane không có ứng viên promote**, không thể kết luận HA hoàn chỉnh.

**Tình huống H — Failover thành công, write biến mất:** Replica mới thiếu write đã ACK trên primary cũ do replication async. Sentinel có thể đã vận hành đúng; cần policy RPO, backup và idempotency.

## 27. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Sửa đúng |
| --- | --- | --- |
| Coi một `+sdown` là primary đã chết | Can thiệp failover sai | SDOWN chỉ local observation |
| Coi `+odown` là đã promote xong | Báo phục hồi quá sớm | Theo dõi majority, replica và switch-master |
| Coi quorum Sentinel là ACK hai replicas | Nhầm HA với durability | Quorum đếm Sentinel nhận định down |
| Đặt quorum 1 để vượt qua thiếu majority | Thiểu số vẫn không có quyền failover | Khôi phục peer/majority đúng cách |
| Nghĩ replica có ODOWN | Sai state machine | Chỉ primary có ODOWN |
| Đọc một Sentinel và suy cho tất cả | Bỏ qua network partition | So sánh observer và timestamps |
| Nghĩ `CKQUORUM OK` đồng nghĩa primary khỏe | Health check sai | Kiểm tra data nodes và roles |
| Nghĩ `num-other-sentinels` là peer healthy | Bỏ qua peer không reachable | Kết hợp CKQUORUM và network |
| Down-after là thời gian đổi primary chính xác | Sai RTO estimate | Tính cả quorum/election/promotion |
| Cho rằng `-LOADING` luôn là PING không hợp lệ | Phân loại SDOWN sai | Sentinel chấp nhận LOADING cho PING |
| Dồn 3 Sentinel chung một VM | Một lỗi ảnh hưởng tất cả | Tách fault domains |
| Dùng manual failover như lệnh test thường ngày | Outage/dữ liệu phân kỳ | Chỉ thực hiện theo runbook đã duyệt |
| Java bám IP primary cũ | READONLY/timeout sau failover | Sentinel-aware client |
| Retry `INCR` sau timeout bất kỳ | Có thể double count | Idempotency/reconciliation |
| Nghĩ Sentinel bảo đảm không mất write | Nguy cơ mất ACKed write | Hiểu replication async và RPO |
| Dùng Sentinel làm HA của Redis Cluster | Sai mô hình | Redis Cluster có failover riêng |

## 28. Câu hỏi tự kiểm tra

**Câu 1.** SDOWN là nhận định của một hay nhiều Sentinel? Có cần quorum để xuất hiện SDOWN không?

**Câu 2.** Vì sao ODOWN gọi là khách quan nhưng không chứng minh primary đã tắt vật lý?

**Câu 3.** ODOWN áp dụng cho primary, replica và peer Sentinel hay chỉ một loại?

**Câu 4.** `down-after-milliseconds=30000` đo điều gì? PING hợp lệ mỗi 29 giây có SDOWN không?

**Câu 5.** Kể hai phản hồi PING khác `PONG` mà Sentinel vẫn coi hợp lệ.

**Câu 6.** Ba Sentinel quorum=2, một Sentinel SDOWN P. Có thể failover ngay không?

**Câu 7.** Năm Sentinel quorum=2, S1/S2 đạt ODOWN nhưng chỉ nói chuyện được nhau. Thiếu điều kiện gì?

**Câu 8.** Năm Sentinel quorum=4, ba Sentinel SDOWN P. Có ODOWN chưa?

**Câu 9.** Quorum và majority khác nhau ở giai đoạn nào?

**Câu 10.** Điều gì có thể ngăn failover sau khi đã ODOWN?

**Câu 11.** `SENTINEL CKQUORUM` kiểm tra điều kiện nào? Nó có chứng minh primary đang lỗi không?

**Câu 12.** `SENTINEL MASTER` và `SENTINEL SENTINELS` khác nhau ở thông tin gì?

**Câu 13.** Vì sao số `num-other-sentinels=2` không phải bằng chứng có hai Sentinel đang khỏe?

**Câu 14.** Có `+sdown` rồi `-sdown` nhưng không có `+odown`, nên hiểu thế nào?

**Câu 15.** Một replica SDOWN có nên được leader chọn để promote không?

**Câu 16.** Redis Sentinel giúp tăng availability nhưng có bảo đảm không mất writes đã được primary ACK không?

**Câu 17.** Vì sao `WAIT` không thay thế business idempotency/backup?

**Câu 18.** Client Jedis nên làm gì khi một primary được Sentinel thay đổi?

**Câu 19.** Có nên gọi `SENTINEL FAILOVER` để xem trạng thái hiện tại không?

**Câu 20.** Khi Sentinel vào TILT, nên kiểm tra loại lỗi nào?

### Đáp án gợi ý

1. Một Sentinel riêng lẻ, không cần quorum.
2. Chỉ dựa trên quan sát của đủ Sentinel, network partition có thể che primary còn sống.
3. ODOWN **chỉ primary**.
4. Khoảng không nhận PING hợp lệ; nhận đủ sớm thì không SDOWN.
5. `-LOADING`, `-MASTERDOWN`.
6. Không, chưa quorum.
7. Thiếu majority 3/5 để ủy quyền leader.
8. Chưa, cần quorum 4.
9. Quorum để ODOWN; majority/epoch để bầu leader failover.
10. Thiếu majority, không có replica tốt, lỗi promotion/timeout.
11. Khả năng đạt quorum/majority, không phải primary status.
12. Trạng thái primary logic so với danh sách Sentinel peer.
13. Là peer đã biết, có thể mất kết nối.
14. Một observer mất rồi phục hồi kết nối, không chứng minh đã failover.
15. Không, SDOWN replica không phù hợp để promote.
16. Không, replication bất đồng bộ.
17. Replica ACK có thể không được promote; vẫn có failover/timeout/rollback ngoài Redis.
18. Dùng Sentinel-aware connection, refresh topology và xử lý outcome unknown.
19. Không, đó là lệnh can thiệp đổi role.
20. Clock/host pause/time discontinuity và Redis/Sentinel logs.

## 29. Checklist trước khi đưa Sentinel vào production

| Hạng mục | Điều kiện cần kiểm chứng | Bằng chứng |
| --- | --- | --- |
| Số lượng Sentinel | Có majority chịu được lỗi trong failure model | Sơ đồ topology |
| Địa điểm | Phân tán fault domains, không chung VM/network | Review placement |
| Quorum | Phù hợp số Sentinel và độ nhạy mong muốn | `SENTINEL MASTER` |
| Down detection | Ngưỡng cân bằng false positive và RTO | Staging failover test |
| Peer discovery | Biết đúng các Sentinel khác | `SENTINEL SENTINELS` |
| Quorum health | Có thể đạt quorum và majority | `SENTINEL CKQUORUM` |
| Replica candidates | Có replica không SDOWN và có thể promote | `SENTINEL REPLICAS` |
| TLS/ACL | Sentinel↔Redis và Sentinel↔Sentinel đủ quyền | Security/network test |
| Event monitoring | Thu log +sdown/+odown/+switch-master từ mọi observer | Centralized logs |
| Client | Java reconnect theo primary logic | Jedis Sentinel integration test |
| Durability | Chấp nhận nguy cơ write loss do replication async | RPO, AOF/RDB, recovery |
| Idempotency | Không lặp effect khi timeout/failover | OperationId tests |
| Backup | Có bản sao độc lập, restore được | Restore drill |
| TILT/clock | Host time ổn định và có alert | NTP/time sync metrics |
| Runbook | Can thiệp thủ công có trách nhiệm rõ ràng | SRE approval |
| Validation | Đã diễn tập staging partition, lag và failover | Test records |

## Tài liệu tham khảo

- [Redis Sentinel — HA, SDOWN/ODOWN, quorum, election và events](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)
- [Redis Sentinel commands và vận hành](https://redis.io/docs/latest/management/sentinel/)
- [Redis SENTINEL CKQUORUM — kiểm tra quorum và majority](https://redis.io/docs/latest/commands/sentinel-ckquorum/)
- [Redis SENTINEL MASTER](https://redis.io/docs/latest/commands/sentinel-master/)
- [Redis SENTINEL SENTINELS](https://redis.io/docs/latest/commands/sentinel-sentinels/)
- [Redis SENTINEL REPLICAS](https://redis.io/docs/latest/commands/sentinel-replicas/)
- [Redis SENTINEL GET-MASTER-ADDR-BY-NAME](https://redis.io/docs/latest/commands/sentinel-get-master-addr-by-name/)
- [Redis SENTINEL IS-MASTER-DOWN-BY-ADDR](https://redis.io/docs/latest/commands/sentinel-is-master-down-by-addr/)
- [Redis replication — async replication và nguy cơ mất dữ liệu](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis WAIT — replica ACK nhưng không tạo strong consistency](https://redis.io/docs/latest/commands/wait/)
- [Redis WAITAOF — xác nhận fsync](https://redis.io/docs/latest/commands/waitaof/)
- [Redis Cluster specification — failover riêng](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis Jedis — Java connection và clients](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis Pub/Sub — notification không có replay](https://redis.io/docs/latest/develop/pubsub/)
- [Redis server errors — NOQUORUM và các lỗi](https://redis.io/docs/latest/develop/reference/errors/all/redis/)

**Ghi nhớ:** **SDOWN** là kết luận **cục bộ** của từng Sentinel khi không nhận được PING hợp lệ trong khoảng `down-after-milliseconds`. **ODOWN** là đánh giá **primary** đã down theo đủ số Sentinel cấu hình trong `quorum`. **Failover** cần thêm **đa số ủy quyền một leader**, chọn được replica phù hợp và hoàn thành đổi role. “Khách quan” nghĩa là có đủ quan sát cùng nhận định, **không bảo đảm primary vật lý đã tắt**. Sentinel cải thiện độ sẵn sàng nhưng **không xóa bỏ nguy cơ mất acknowledged writes** của replication bất đồng bộ; ứng dụng vẫn cần RPO, persistence, backup, retry idempotent và quan sát nhiều góc nhìn.
