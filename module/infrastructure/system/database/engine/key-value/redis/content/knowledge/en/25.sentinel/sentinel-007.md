# Tham số thời gian, giới hạn chuyển đổi và chống dao động trong Redis Sentinel

Một Redis primary có thể đột ngột mất kết nối vì tiến trình bị dừng, máy chủ mất điện, mạng bị chia cắt hoặc chỉ vì hệ thống đang quá tải. Nếu mọi ứng dụng tiếp tục ghi vào địa chỉ của primary cũ, dịch vụ có thể ngừng hoạt động dù replica vẫn chứa phần lớn dữ liệu. **Redis Sentinel** giám sát primary và replica, phát hiện sự cố, phối hợp chọn replica để thăng cấp, rồi công bố địa chỉ primary mới cho client.

Tuy nhiên, **failover càng nhanh không phải lúc nào cũng càng an toàn**. Một ngưỡng phát hiện lỗi quá ngắn có thể biến một đợt giật mạng thành failover không cần thiết. Ngược lại, ngưỡng quá dài làm tăng thời gian gián đoạn thật. Khi vừa chuyển đổi xong, các replica còn phải được cấu hình lại và bắt kịp; nếu mạng tiếp tục chập chờn, một vòng failover mới có thể khiến hệ thống **dao động (flapping)**.

Bài thuộc chương **Sentinel** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, liên hệ trực tiếp tới Redis replication, RDB/AOF, TTL, Java client, hiệu năng và vận hành. Trọng tâm là **`down-after-milliseconds`, `failover-timeout`, `parallel-syncs`**, sự khác nhau giữa **quorum** với **đa số Sentinel**, quy trình chống dao động, xử lý phân vùng mạng và xác minh kết quả chuyển đổi. Sentinel không phải Redis Cluster: nó cung cấp **high availability cho một nhóm primary–replica**, không tự chia dữ liệu theo hash slot.

**Mục tiêu học tập:**

1. Phân biệt trạng thái **SDOWN** (subjectively down) và **ODOWN** (objectively down) khi một primary mất liên lạc.
2. Hiểu vai trò riêng của ngưỡng phát hiện lỗi, quorum, majority, timeout failover và số replica đồng bộ song song.
3. Giải thích vì sao các thông số này là **đòn bẩy điều chỉnh**, không phải cam kết RTO cố định hoặc bằng chứng dữ liệu không mất.
4. Thiết kế biện pháp chống flapping, tránh split-brain write và chẩn đoán các sự cố failover lặp lại.
5. Quan sát Sentinel bằng Redis CLI, đọc sự kiện và cấu hình Java client để khám phá primary mới.
6. Thực hành failover trong lab cô lập và xây runbook, bảng kiểm thử, metric và ngưỡng cảnh báo.

## 1. Redis Sentinel làm gì và không làm gì?

Một triển khai phổ biến gồm một Redis primary, hai Redis replica và ba tiến trình Sentinel ở các failure domain độc lập.

```mermaid
flowchart TD
    A["Java / Spring Boot client"] -->|"Khám phá tên mymaster"| S1["Sentinel 1"]
    A --> S2["Sentinel 2"]
    A --> S3["Sentinel 3"]
    S1 <-->|"Trao đổi trạng thái"| S2
    S2 <-->|"Trao đổi trạng thái"| S3
    S1 <-->|"Trao đổi trạng thái"| S3
    A -->|"Read/write tới primary hiện tại"| P["Redis primary"]
    P -->|"Replication bất đồng bộ"| R1["Redis replica 1"]
    P -->|"Replication bất đồng bộ"| R2["Redis replica 2"]
    S1 -.->|"Monitor"| P
    S2 -.->|"Monitor"| P
    S3 -.->|"Monitor"| P
    S1 -.->|"Monitor"| R1
    S2 -.->|"Monitor"| R2
```

Sentinel chịu trách nhiệm:

- **Monitoring:** quan sát tính sẵn sàng của Redis primary và replica.
- **Notification:** phát sự kiện khi trạng thái monitored master, replica hoặc Sentinel thay đổi.
- **Automatic failover:** điều phối việc chọn một replica phù hợp và thăng cấp khi primary bị xác định là không khả dụng.
- **Configuration discovery:** trả địa chỉ primary hiện tại theo tên logic, giúp client kết nối lại sau chuyển đổi.

Sentinel **không**:

- Tự phân tán dữ liệu theo hash slot như Redis Cluster.
- Biến Redis replication bất đồng bộ thành một giao thức commit đồng thuận mạnh.
- Bảo đảm mọi lệnh ghi đã được ACK sẽ tồn tại qua mọi tình huống failover.
- Bảo đảm các client cũ lập tức biết primary đã đổi.
- Tự thêm idempotency, distributed transaction hoặc replay cho Pub/Sub.

### 1.1. Phân biệt ba vai trò

| Thành phần | Ví dụ cổng | Trách nhiệm |
| --- | --- | --- |
| Redis primary | `6379` | Tiếp nhận write, cung cấp replication stream |
| Redis replica | `6380` | Nhân bản dữ liệu, có thể được chọn để thăng cấp |
| Sentinel process | `26379` | Theo dõi, bỏ phiếu, thực hiện failover và cung cấp discovery |

Các cổng chỉ là ví dụ. Một Sentinel không trở thành Redis primary chỉ vì nó bầu được leader; **leader Sentinel điều phối chuyển đổi**, còn **Redis replica** mới là node có thể được thăng cấp thành primary.

## 2. Vì sao cần nhiều Sentinel độc lập?

Một Sentinel đơn lẻ cũng có thể phát hiện mất kết nối, nhưng chính Sentinel ấy có thể quan sát sai do sự cố mạng **của nó**. Mục tiêu của nhiều Sentinel là tránh quyết định failover dựa trên một góc nhìn đơn lẻ và tránh một process quản lý trở thành điểm lỗi duy nhất.

Thực hành thường dùng là **ít nhất ba Sentinel**, bố trí trên các máy/zone khác nhau, đủ để có đa số khi một Sentinel gặp sự cố. Tăng số Sentinel không có nghĩa mỗi Sentinel phải chạy trên một Redis server; có thể triển khai tách biệt theo kiến trúc hạ tầng thực tế.

### 2.1. Ba Sentinel cùng máy không tạo HA thực sự

Trong lab, ba Sentinel chạy trên ba cổng của cùng một laptop giúp học cách bỏ phiếu. Nhưng nếu laptop tắt, cả ba Sentinel đều chết. **Đây chỉ là lab chức năng**, không phải mô hình chống sự cố máy chủ hay availability zone.

### 2.2. Sentinel trao đổi thông tin ra sao?

Các Sentinel dùng các kết nối Redis và kênh trao đổi nội bộ để khám phá nhau, gửi thông tin monitoring và chia sẻ trạng thái. Một số thông tin liên quan tới discovery/hello được truyền qua cơ chế Pub/Sub nội bộ của Sentinel. Bản thân notification đó **không tạo nhật ký sự kiện bền vững**.

Không đánh giá sự ổn định của Sentinel chỉ qua CPU thấp: độ trễ mạng, DNS, firewall, đồng hồ hệ thống và khả năng Sentinel ghi lại cấu hình cũng quan trọng.

## 3. SDOWN và ODOWN: hai tầng đánh giá lỗi

Khi một Sentinel không nhận được phản hồi hợp lệ từ primary đủ lâu theo ngưỡng cấu hình, **Sentinel đó** có thể đánh dấu primary **SDOWN — Subjectively Down**. Đây là **nhận định cục bộ**.

Để coi primary là **ODOWN — Objectively Down**, Sentinel cần đủ số Sentinel đánh giá primary đang down theo **quorum** đã đặt cho master tương ứng. Khi điều kiện ODOWN và các điều kiện bầu leader được đáp ứng, các Sentinel mới có thể điều phối failover tự động.

```mermaid
flowchart TD
    A["Primary không trả lời như kỳ vọng"] --> B["Sentinel A phát hiện vượt down-after-milliseconds"]
    B --> C["SDOWN theo góc nhìn Sentinel A"]
    C --> D{"Đủ số Sentinel đồng ý theo quorum?"}
    D -->|"Chưa"| E["Tiếp tục giám sát; chưa đủ ODOWN"]
    D -->|"Có"| F["ODOWN cho monitored master"]
    F --> G{"Có đa số Sentinel ủy quyền leader?"}
    G -->|"Không"| H["Không có automatic failover hợp lệ"]
    G -->|"Có"| I["Một leader điều phối failover"]
    I --> J["Chọn replica, promote, reconfigure"]
```

**Không coi sơ đồ là máy trạng thái từng mili giây** của mọi phiên bản Redis; nó diễn giải sự tách biệt giữa đánh giá tình trạng primary và quyền bắt đầu failover.

### 3.1. SDOWN chưa đủ để failover

Ví dụ Sentinel A bị lỗi tuyến mạng tới primary nhưng B và C vẫn thấy primary hoạt động:

- A có thể báo `SDOWN`.
- Nếu quorum là 2, chỉ nhận định của A **chưa đủ** để xác lập `ODOWN`.
- Ứng dụng có thể vẫn truy cập primary từ khu vực của B/C.

Điều này bảo vệ hệ thống khỏi một số lỗi quan sát cục bộ, nhưng **không loại bỏ hoàn toàn false positive** nếu nhiều Sentinel cùng chịu một kiểu phân vùng hoặc nghẽn mạng.

### 3.2. ODOWN không chứng minh dữ liệu đã mất

ODOWN mô tả **khả năng liên lạc/đánh giá tình trạng primary** từ các Sentinel. Một primary vẫn có thể đang chạy trong một partition mạng khác và tiếp nhận write từ client vẫn kết nối tới nó. Đây là nền tảng của rủi ro **split brain**.

## 4. Quorum và majority là hai điều kiện khác nhau

Trong lệnh cấu hình:

```text
sentinel monitor mymaster 10.0.0.10 6379 2
```

Số `2` cuối cùng là **quorum** dành cho monitored master tên `mymaster`. Nó xác định số Sentinel phải cùng đồng ý master down để hình thành ODOWN.

Tuy nhiên, để một Sentinel được **ủy quyền điều phối failover**, nó còn cần **sự chấp thuận của đa số Sentinel đã biết**, không chỉ quorum. Trên thực tế, failover cần đạt cả **quorum** lẫn **đa số**.

### 4.1. Ví dụ với ba Sentinel

| Cấu hình | Quorum ODOWN | Đa số ủy quyền | Điều kiện có ý nghĩa |
| --- | ---: | ---: | --- |
| 3 Sentinel, quorum `2` | 2 | 2 | Hai Sentinel đồng ý và đa số có thể bầu leader |
| 3 Sentinel, quorum `1` | 1 | 2 | Một Sentinel có thể kết luận ODOWN, **nhưng không thể tự bầu leader khi mất đa số** |
| 3 Sentinel, quorum `3` | 3 | 2 | Cần cả ba nhận định down để ODOWN, dễ giảm availability |
| 5 Sentinel, quorum `3` | 3 | 3 | Chịu được hai Sentinel không tham gia trong điều kiện các phần khác khỏe |

Không chọn quorum chỉ bằng quy tắc “càng lớn càng an toàn”: quá cao làm tăng nguy cơ **không failover được khi primary thật sự hỏng**, quá thấp làm ODOWN nhạy hơn với lỗi quan sát mạng. Hãy xét topology/failure domains và **đa số Sentinel** song song.

### 4.2. Ví dụ phân vùng 2–1

Ba Sentinel A, B, C, quorum 2. Nếu A và B còn liên lạc với nhau nhưng C bị cô lập:

- Phía A/B có thể tạo đa số hai Sentinel.
- C một mình không thể được đa số Sentinel ủy quyền failover.
- Quyết định ODOWN vẫn phụ thuộc A/B có nhìn thấy primary down theo ngưỡng hay không.

**Đa số Sentinel là đa số các tiến trình Sentinel, không phải đa số Redis replicas và cũng không phải số Java client.**

## 5. down-after-milliseconds: thời gian nghi ngờ primary không khỏe

Cấu hình:

```text
sentinel down-after-milliseconds mymaster 15000
```

Giá trị tính bằng **mili giây**. Ví dụ `15000` tương ứng 15 giây. Đây là ngưỡng để **một Sentinel** có thể coi instance là không phản hồi phù hợp và đánh dấu **SDOWN**, không phải cam kết “sau đúng 15 giây sẽ có primary mới”.

Trong nhiều cấu hình Redis Sentinel, giá trị thường thấy mặc định là **30000 ms**; khi vận hành nên đọc **giá trị hiệu lực** trên từng Sentinel thay vì giả định mọi môi trường dùng mặc định.

### 5.1. Điều gì làm một Sentinel nghĩ primary không phản hồi?

- Các request kiểm tra sức khỏe không nhận được phản hồi phù hợp trong khoảng thời gian.
- Kết nối bị ngắt hoặc network path bị phân vùng.
- Redis bị nghẽn lâu, event loop không xử lý đúng lúc.
- Proxy, firewall, NAT hoặc hệ thống DNS gây gián đoạn.
- Chính Sentinel bị quá tải/GC không liên quan (nếu chạy dưới runtime có GC) hoặc bị lập lịch CPU chậm; process Sentinel không chạy Java nhưng hạ tầng host có thể tạo độ trễ.

**SDOWN phản ánh quan sát của Sentinel, không phải chẩn đoán nguyên nhân root cause.**

### 5.2. Chọn ngưỡng quá ngắn

Giả sử mạng đôi khi giật 3–5 giây. Nếu đặt:

```text
sentinel down-after-milliseconds mymaster 2000
```

một số Sentinel có thể liên tục báo `+sdown` khi mạng chậm tạm thời. Với nhiều Sentinel cùng chịu vấn đề, khả năng tiến tới ODOWN/failover không cần thiết tăng lên.

**Hệ quả:** nhiều lần reconnect, replica phải đổi role, cache connection invalidation, truy vấn ghi bị từ chối, dữ liệu chưa replicate có nguy cơ mất khi chuyển role.

### 5.3. Chọn ngưỡng quá dài

Nếu đặt `120000` (hai phút), primary có thể thực sự chết nhưng hệ thống phải đợi ngưỡng quan sát lớn hơn trước khi ra quyết định. Tổng thời gian ứng dụng bị ảnh hưởng còn gồm leader election, replica promotion, reconfiguration và client reconnect.

Không dùng `down-after-milliseconds` làm **một mình** RTO mà người dùng cuối nhìn thấy.

### 5.4. Ngưỡng giữa các Sentinel nên nhất quán

Nếu A đặt 5 giây, B đặt 30 giây, C đặt 60 giây:

- A có thể SDOWN sớm.
- Quorum sẽ phụ thuộc thời điểm B/C đồng ý.
- Khó giải thích độ trễ và sự kiện khi debug.

Một chiến lược dễ vận hành hơn là **quản lý cấu hình chung và kiểm tra drift** giữa các Sentinel. Không mặc định thay `SENTINEL SET` tại một node sẽ tự cập nhật mọi thông số tuning trên tất cả Sentinel còn lại.

## 6. failover-timeout: giới hạn một chu kỳ chuyển đổi và việc thử lại

Cấu hình:

```text
sentinel failover-timeout mymaster 180000
```

Giá trị `180000` tương ứng 180 giây, thường gặp trong ví dụ/mặc định Redis Sentinel. Tên lệnh dễ tạo hiểu nhầm: **đây không phải SLA rằng một failover chắc chắn hoàn tất trong 180 giây**.

`failover-timeout` tham gia vào nhiều phần của cơ chế quản lý failover, bao gồm việc phát hiện một vòng chuyển đổi kéo dài, kiểm soát khi nào có thể bắt đầu một nỗ lực chuyển đổi mới sau nỗ lực trước và thời gian liên quan đến cấu hình lại replicas. Cách dùng chính xác có thể thay đổi theo phiên bản Redis; không nên coi một giá trị duy nhất là deadline cho toàn bộ request của ứng dụng.

### 6.1. Thời gian phát hiện lỗi khác thời gian failover

Giả sử:

```text
down-after-milliseconds = 15000 ms
failover-timeout        = 180000 ms
parallel-syncs         = 1
```

Không được cộng 15 + 180 rồi khẳng định mọi failover mất **195 giây**. Sentinel có thể bầu leader, chọn replica và chuyển role **nhanh hơn** failover-timeout khi điều kiện thuận lợi. Ngược lại, nếu không có replica phù hợp, thiếu đa số Sentinel hoặc network rất xấu, **không có mốc nào bảo đảm hệ thống tự phục hồi trước 180 giây**.

### 6.2. Tác dụng đối với chống chuyển đổi lặp

Khi một nỗ lực failover thất bại hoặc chưa hoàn tất, cơ chế thời gian của Sentinel giúp **tránh thử lại liên tục không giới hạn ngay lập tức**. Đây là một lớp giảm dao động của control plane, nhưng không thay thế:

- Cấu hình `down-after-milliseconds` phù hợp.
- Quorum/đa số ở các failure domain độc lập.
- Replica đủ khỏe để được promote.
- Sửa lỗi packet loss, overload, DNS hoặc storage.
- Quy trình vận hành khi hệ thống thực sự split brain.

### 6.3. Timeout quá thấp hoặc quá cao

| Tuning | Rủi ro |
| --- | --- |
| `failover-timeout` quá thấp | Các vòng phục hồi hợp lệ có thể bị xem là kéo dài, tăng churn khi replica/đường mạng chậm |
| `failover-timeout` quá cao | Sau một nỗ lực thất bại, khả năng thử lại/reconfigure có thể bị trì hoãn không cần thiết |
| Chỉ tăng `failover-timeout` để chữa false positive | Không sửa nguyên nhân phát hiện down quá nhạy hoặc mạng chập chờn |
| Coi timeout là yêu cầu business RTO | Sai mô hình đo: RTO là quan sát end-to-end của ứng dụng |

## 7. parallel-syncs: giới hạn số replica cấu hình lại đồng thời

Cấu hình:

```text
sentinel parallel-syncs mymaster 1
```

Tham số `parallel-syncs` giới hạn **số replica có thể được yêu cầu đồng thời chuyển sang nhân bản primary mới** sau failover. Giá trị nhỏ giảm số replica cùng lúc phải tái đồng bộ/chuyển hướng, nhưng có thể kéo dài quá trình đưa **toàn bộ nhóm replication** trở lại trạng thái ổn định.

### 7.1. Ví dụ có bốn replica

```text
Trước failover:
    Primary P -> R1, R2, R3, R4

Sau khi R1 được promote:
    New primary R1 -> R2, R3, R4 và P khi P quay lại
```

Với `parallel-syncs 1`, Sentinel cố gắng **điều phối lại từng replica** thay vì yêu cầu tất cả replica chuyển nguồn đồng thời. Với giá trị lớn hơn, nhiều replica được reconfigure cùng lúc, có thể làm convergence nhanh hơn nhưng tạo tải mạng/CPU/I/O hoặc ảnh hưởng số replica có thể phục vụ đọc trong giai đoạn chuyển tiếp.

**Đừng hiểu nhầm:** `parallel-syncs` không phải “số failover được phép diễn ra đồng thời” và không phải “số replica mà `WAIT` phải nhận ACK”. Hai khái niệm này hoàn toàn khác.

### 7.2. Đánh đổi giữa availability đọc và tốc độ hội tụ

| Giá trị | Đặc điểm | Khi cân nhắc |
| --- | --- | --- |
| `1` | Điều phối reconfiguration lần lượt, dễ kiểm soát tải | Ít replica, cần giữ dịch vụ đọc ổn định trong lúc chuyển |
| `2` hoặc cao hơn | Nhiều replica đổi hướng đồng thời | Nhiều replica, mạng/IO đủ capacity, cần hội tụ nhanh hơn |
| Lớn gần số replica | Có thể gây đỉnh tải khi tất cả đồng bộ với new primary | Cần load test và giới hạn tài nguyên |

Thực tế một replica đã bắt kịp phần lớn dữ liệu có thể resync nhanh; một replica quá tụt hoặc phải full synchronization sẽ tốn thời gian hơn. `parallel-syncs` không bảo đảm mọi replica online trở lại trong một khoảng cố định.

## 8. Trình tự failover và vai trò của từng tham số

Một lần failover tự động thường đi qua các pha khái niệm:

1. **Giám sát:** Sentinel kiểm tra tính sống của primary/replicas.
2. **SDOWN:** Sentinel riêng lẻ không nhận được phản hồi hợp lệ đủ lâu theo `down-after-milliseconds`.
3. **ODOWN:** đủ số Sentinel đồng ý theo quorum.
4. **Leader election/authorization:** một Sentinel được đa số cho phép điều phối failover.
5. **Chọn replica:** đánh giá replica khả dụng và phù hợp để được thăng cấp.
6. **Promotion:** yêu cầu replica được chọn ngừng nhân bản primary cũ và trở thành primary mới.
7. **Công bố master mới:** cập nhật trạng thái monitored master, phát sự kiện `+switch-master` khi chuyển đổi được ghi nhận.
8. **Reconfiguration:** yêu cầu những replica khác nhân bản từ primary mới, giới hạn bởi `parallel-syncs`.
9. **Ổn định và monitoring tiếp tục:** theo dõi role, độ trễ replication, reconnect của client và tính nhất quán sau failover.

```mermaid
sequenceDiagram
    participant P as Redis primary cũ
    participant S1 as Sentinel leader
    participant S2 as Sentinel khác
    participant R1 as Replica ứng viên
    participant R2 as Replica còn lại
    P-xS1: Mất kết nối quá ngưỡng
    S1->>S2: Trao đổi nhận định down
    Note over S1,S2: ODOWN + majority authorization
    S1->>R1: Yêu cầu trở thành primary
    R1-->>S1: Role mới được xác nhận
    S1-->>S2: Công bố primary mới
    S1->>R2: REPLICAOF primary mới
    R2->>R1: Replication sync
    Note over R1,R2: Reconfiguration chịu ảnh hưởng parallel-syncs
```

**Điểm cốt lõi:** `down-after-milliseconds` ảnh hưởng **khi bắt đầu nghi ngờ down**, quorum/đa số ảnh hưởng **quyền chuyển đổi**, `failover-timeout` ảnh hưởng **vòng đời/nhịp thử lại**, còn `parallel-syncs` ảnh hưởng **tái cấu hình replica sau promotion**.

## 9. RTO thực tế: cần đo toàn bộ đường phục hồi

**RTO (Recovery Time Objective)** là mục tiêu thời gian khôi phục dịch vụ. Với Sentinel, thời gian mà ứng dụng Java chịu ảnh hưởng thường phụ thuộc:

```text
T_detect + T_agreement + T_election
       + T_promotion + T_route_update + T_client_reconnect
       + T_data_or_application_ready
```

Đây là biểu thức **phân tích**, không phải công thức timing nội bộ Redis hay một upper bound.

### 9.1. Ví dụ lập ngân sách thời gian giả định

Giả sử một nhóm đặt mục tiêu ứng dụng phục hồi trong 30 giây và **giả định** các giai đoạn:

| Thành phần | Ngân sách giả định |
| --- | ---: |
| Phát hiện mất kết nối | 12 giây |
| Hội đủ quorum và bầu leader | 3 giây |
| Chọn/promote replica | 4 giây |
| Client reconnect + route cập nhật | 6 giây |
| Health check, resubscribe, resync | 5 giây |
| **Tổng ngân sách** | **30 giây** |

Đây là **bài tính kế hoạch**, không phải số đo hoặc cam kết của Redis. Các giai đoạn có thể chồng lấp hoặc dài hơn nhiều. Phải xác minh bằng phép thử failover có kiểm soát trên **topology tương tự production**, trong các tình huống khác nhau.

### 9.2. Vì sao cùng cấu hình vẫn có RTO khác nhau?

- Một replica rất khỏe được promote ngay, nhưng lần khác replica đang full resync.
- DNS/connection pool của client có cache địa chỉ cũ.
- Hạ tầng đặt ba Sentinel ở cùng một failure domain.
- Network partition gây bất đồng về tình trạng primary.
- Dữ liệu lớn khiến replica hoặc ứng dụng cần thêm thời gian readiness.
- Thiếu đa số Sentinel hoặc thiếu replica đủ điều kiện.

## 10. Chống dao động (flapping) là gì?

**Flapping** là trạng thái hệ thống liên tục thay đổi giữa healthy và unhealthy, hoặc chuyển primary nhiều lần trong một khoảng ngắn vì tín hiệu không ổn định.

```text
Network jitter
  -> Sentinel A báo SDOWN
  -> primary lại trả lời
  -> SDOWN bị gỡ
  -> lại mất mạng
  -> SDOWN mới
```

Nếu sự cố đủ rộng để đạt ODOWN và điều kiện bầu leader, một đợt flapping còn có thể dẫn tới nhiều lần failover, ảnh hưởng đến:

- Đường ghi và khả năng phục vụ traffic của ứng dụng.
- Kết nối Java và hàng đợi request đang chờ.
- Tốc độ nhân bản, RPO, tail latency và khả năng stale read.
- Khả năng phát hiện root cause thật trong hàng loạt sự kiện.

### 10.1. Phân biệt hai kiểu flapping

| Kiểu | Mô tả | Phương án |
| --- | --- | --- |
| **Flapping trạng thái quan sát** | `+sdown`/`-sdown` lặp, chưa có failover | Điều tra mạng/tải, chỉnh ngưỡng hợp lý |
| **Flapping role/failover** | Nhiều lần `+switch-master` hoặc attempt failover trong thời gian ngắn | Kiểm tra đa số/quorum, replica, failover-timeout, network partition và config drift |

**Đừng gọi mọi sự kiện SDOWN là một failover.** Cần xem chuỗi sự kiện, ID primary và thời điểm chuyển role thực tế.

## 11. Các lớp chống flapping và tính giới hạn của chúng

Một chiến lược giảm dao động thường có nhiều lớp:

1. **Ngưỡng down hợp lý:** `down-after-milliseconds` đủ lớn so với jitter/RTT và các đợt quá tải có thể chấp nhận.
2. **Nhiều góc nhìn độc lập:** ba hoặc năm Sentinel ở failure domain khác nhau.
3. **Quorum + đa số:** không dựa vào chỉ một nhận định cục bộ để promote.
4. **Nhịp thử failover:** `failover-timeout` giúp tránh những vòng lặp thử lại quá gấp.
5. **Replica đủ khỏe:** độ trễ replication thấp, không ép promote replica lỗi thời/thiếu tài nguyên.
6. **Giới hạn reconfiguration:** chọn `parallel-syncs` cân bằng tốc độ hội tụ và tải.
7. **Đường kết nối đúng:** client tự phát hiện primary mới, không ghi vào địa chỉ hardcode.
8. **Monitoring và quy trình vận hành:** phát hiện sự kiện lặp lại, điều tra root cause trước khi chỉnh thông số.

### 11.1. Sentinel không tự fail back vì primary cũ quay lại

Sau failover thành công, Redis primary cũ khi trở lại thường được Sentinel **cấu hình lại thành replica của primary mới**. Việc nó vừa online trở lại **không tự kích hoạt một vòng đổi vai trở về primary ban đầu**.

Đây là một đặc điểm giúp tránh ping-pong đơn giản giữa hai node. Nếu đội vận hành muốn chuyển lại primary cũ vì lý do capacity/location, cần một **kế hoạch planned switchover/failover riêng**, không mong Sentinel tự đảo ngược ngay lập tức.

### 11.2. Chống flapping không phải loại trừ mọi split brain

Khi partition mạng khiến nhóm Sentinel đa số không liên lạc được primary cũ, Sentinel có thể promote replica mới. Primary cũ **có thể vẫn trả lời một số client trong partition của nó** và nhận ghi nếu không có ràng buộc ngăn ghi thích hợp.

Không tham số Sentinel nào biến toàn bộ Redis deployment thành distributed consensus với fencing token mạnh như một DB có giao thức commit đồng thuận.

## 12. TILT mode và đồng hồ hệ thống

Sentinel có cơ chế bảo vệ gọi là **TILT mode** trong các tình huống có dấu hiệu thời gian không đáng tin hoặc vòng lặp xử lý bị đình trệ bất thường. Ví dụ:

- Đồng hồ hệ thống nhảy lùi/tiến đột ngột.
- Máy chủ bị suspend/resume hoặc quá tải làm vòng xử lý bị gián đoạn lâu.
- Những khoảng đo thời gian không phù hợp với hoạt động bình thường.

Khi ở trạng thái bảo vệ, Sentinel có thể tạm **hạn chế các quyết định failover** cho tới khi quan sát trở nên đáng tin hơn. Mục đích là tránh biến một sự cố đồng hồ hoặc scheduler thành kết luận failover sai.

### 12.1. TILT có phải lỗi Redis data server?

Không nhất thiết. Primary có thể vẫn khỏe trong khi host chạy Sentinel có vấn đề về clock/CPU. Khi thấy event liên quan TILT, hãy kiểm tra:

- NTP/chrony và độ lệch đồng hồ.
- Suspend/resume, VM pause, CPU throttling, host overload.
- Network timeouts và lịch hệ thống.
- Sentinel log, thời điểm SDOWN/ODOWN trước/sau TILT.

**Không giải quyết bằng cách hạ `down-after-milliseconds` thật thấp** khi Sentinel đang thiếu ổn định về thời gian; điều đó có thể tăng false positive.

## 13. Replica nào được chọn để promote?

Sentinel không bắt buộc thăng cấp replica có hostname đẹp nhất hoặc cổng nhỏ nhất. Quá trình chọn xem xét **khả năng phù hợp** của replica, gồm:

- Replica có đang online, đủ cập nhật và có trạng thái replication đủ tốt không?
- Replica đã mất liên lạc với primary quá lâu so với các ngưỡng liên quan chưa?
- `replica-priority` có cho phép nó được promote không?
- Khi so sánh những ứng viên phù hợp, replication offset và các tiêu chí ưu tiên/tie-break được áp dụng như thế nào?

```text
replica-priority 100
```

Trên một Redis replica, đặt `replica-priority 0` có thể làm nó **không được chọn để tự động thăng cấp** bởi Sentinel. Điều này hữu ích cho replica chỉ phục vụ đọc chậm, backup hoặc node không đạt yêu cầu để trở thành primary.

### 13.1. Không phải cứ có replica là failover được

Ví dụ một nhóm có hai replica nhưng:

- R1 đã mất replication link quá lâu.
- R2 có `replica-priority 0`.

Ngay cả khi Sentinel đạt ODOWN và bầu được leader, **có thể không tìm được replica đủ điều kiện** để promote. Tăng `failover-timeout` không tự làm xuất hiện ứng viên hợp lệ.

### 13.2. Priority không phải bảo đảm zero data loss

Một replica được ưu tiên cao có thể kém cập nhật hơn replica khác hoặc vừa mất đồng bộ trong thời điểm sự cố. Cần phối hợp policy về replica health, vị trí địa lý, dữ liệu/lag và kiểm thử failover. Không coi `replica-priority` như một chứng chỉ durability.

## 14. Split brain, replication bất đồng bộ và nguy cơ mất ghi

Giả sử primary P có hai replica R1/R2 và ba Sentinel. P bị cô lập với đa số Sentinel nhưng một số Java client vẫn truy cập được P:

```mermaid
flowchart LR
    A["Client cũ"] -->|"SET x 1"| P["Primary cũ P — bị cô lập"]
    S["Đa số Sentinel"] -->|"Promote"| N["Primary mới R1"]
    B["Client đã cập nhật"] -->|"SET x 2"| N
    P -.- X["Hai nhánh dữ liệu có thể phân kỳ"]
    N -.- X
```

Khi partition hết, Sentinel có thể tái cấu hình P thành replica của primary mới. Các ghi chỉ tồn tại trên nhánh P, chưa được nhân bản vào primary mới, **có thể bị mất trong quá trình hội tụ**.

### 14.1. min-replicas-to-write giảm rủi ro trong một số điều kiện

Trên **Redis primary**, các cấu hình:

```text
min-replicas-to-write 1
min-replicas-max-lag 10
```

có thể khiến primary **từ chối write** khi không có đủ replica đang được xem là tương đối bắt kịp trong ngưỡng lag.

Điểm khác biệt:

- Cấu hình này chạy ở **Redis data server**, không phải tham số `sentinel monitor`.
- Nó giới hạn một số tình huống primary cô lập vẫn nhận ghi.
- Nó **không** bảo đảm các ghi được replica ACK từng operation trước khi primary trả thành công.
- Nếu primary còn ít nhất một replica cùng partition, điều kiện có thể vẫn đạt dù đa số Sentinel ở partition khác.
- Đặt ngưỡng cao có thể làm giảm availability khi replica bị lỗi.

### 14.2. WAIT và WAITAOF có giúp gì?

`WAIT numreplicas timeout` chờ số replica ACK **replication offset** của các ghi trước đó trên **cùng client connection**. Nó không bảo đảm fsync hay failover chắc chắn chọn replica đã ACK.

`WAITAOF` (trên bản Redis có hỗ trợ và được cấu hình phù hợp, thường từ Redis 7.2) có thể chờ thêm các mốc **AOF fsync** local/replica. Tuy vậy nó cũng **không tạo một hệ thống consensus hoặc exactly-once**.

Nếu hệ thống cần commit bền vững và nhất quán mạnh qua partition/failover, cần đánh giá database/message broker có bảo đảm phù hợp và thiết kế nguồn sự thật nghiệp vụ rõ ràng. Sentinel chủ yếu giải quyết **availability**, không phải một cơ chế transaction xuyên node.

## 15. Ba tham số chính nên được tinh chỉnh theo mục tiêu nào?

| Tham số Sentinel | Đơn vị | Tác động chính | Cần tránh |
| --- | --- | --- | --- |
| `down-after-milliseconds` | Mili giây | Độ nhạy SDOWN | Quá thấp gây false positive; quá cao tăng thời gian phát hiện |
| `failover-timeout` | Mili giây | Thời gian/quy tắc của các pha và vòng thử failover | Coi nó là RTO tuyệt đối |
| `parallel-syncs` | Số replica | Số replica được yêu cầu tái cấu hình song song | Nghĩ đó là quorum hoặc số ACK replication |
| `quorum` trong `sentinel monitor` | Số Sentinel | Ngưỡng đồng ý ODOWN | Nhầm với đa số bầu leader |

### 15.1. Mẫu cấu hình minh họa

```conf
port 26379
bind 127.0.0.1

sentinel monitor mymaster 127.0.0.1 6380 2
sentinel down-after-milliseconds mymaster 15000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
```

Đây là **mẫu lab một host**, không phải cấu hình production. Trên production phải đặt địa chỉ Redis/Sentinel mà các node, client và monitoring thật sự truy cập được; dùng authentication/TLS/firewall và phân bố các Sentinel ở failure domain độc lập.

### 15.2. Các giá trị trên không là preset tối ưu chung

Các workload có RTT liên vùng, batch AOF nặng, replica phục vụ read traffic, VM pause hoặc network service mesh khác nhau. Hãy dùng **số đo thực** của hệ thống để chọn ngưỡng, không chép nguyên `15000/180000/1` vào mọi cluster.

## 16. Đọc và thay đổi cấu hình Sentinel đúng phạm vi

Trên cổng **Sentinel**, các lệnh thường dùng:

```bash
redis-cli -p 26379 SENTINEL MASTER mymaster
redis-cli -p 26379 SENTINEL REPLICAS mymaster
redis-cli -p 26379 SENTINEL SENTINELS mymaster
redis-cli -p 26379 SENTINEL CKQUORUM mymaster
redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

`SENTINEL MASTER mymaster` có thể hiển thị các thông số như `down-after-milliseconds`, `failover-timeout`, `parallel-syncs`, cờ trạng thái và địa chỉ đang được theo dõi. Tên field và phạm vi hiển thị phụ thuộc phiên bản.

### 16.1. Sentinel SET là lệnh thay tham số từng monitored master

Ví dụ:

```text
SENTINEL SET mymaster down-after-milliseconds 15000
SENTINEL SET mymaster failover-timeout 180000
SENTINEL SET mymaster parallel-syncs 1
```

Lệnh `SENTINEL SET` được gửi tới **một tiến trình Sentinel** và thay đổi cấu hình monitored master trên tiến trình đó theo API được hỗ trợ. **Không được mặc định** một lần gọi tại Sentinel A sẽ tự cập nhật các tham số tuning giống hệt ở mọi Sentinel khác.

Quy trình vận hành đúng hướng:

1. Đọc cấu hình hiệu lực ở **tất cả** Sentinel.
2. Đề xuất thay đổi, mô tả lý do và mục tiêu giảm false positive/RTO.
3. Áp dụng tuần tự theo công cụ quản lý cấu hình hoặc API được phép.
4. Kiểm tra lại mỗi Sentinel và bảo đảm cấu hình được lưu bền vững.
5. Quan sát event rate, latency, RTO và replica reconfiguration sau thay đổi.

### 16.2. Sentinel phải ghi được cấu hình

Sentinel cập nhật cấu hình để nhớ topology/epoch/những thay đổi cần thiết của nó. Tệp cấu hình Sentinel cần **có khả năng ghi theo cơ chế mà triển khai sử dụng**.

Nếu chạy với file chỉ đọc hoặc volume không phù hợp, Sentinel có thể gặp lỗi khi lưu trạng thái hay khởi động, tùy phiên bản và môi trường. Trên Kubernetes/managed Redis, dùng cách cấu hình chính thức của nền tảng; không tùy tiện sửa trực tiếp file do Sentinel tự quản lý.

### 16.3. Không nhầm Redis CONFIG SET và Sentinel SET

`CONFIG SET min-replicas-to-write ...` (nếu được phép) tác động đến **Redis data server**. `SENTINEL SET mymaster down-after-milliseconds ...` tác động đến **tham số theo dõi của Sentinel**. Đây là hai control plane khác nhau.

## 17. CKQUORUM và các lệnh quan sát

Lệnh quan trọng:

```text
SENTINEL CKQUORUM mymaster
```

Nó giúp kiểm tra Sentinel hiện có đủ điều kiện liên quan đến **quorum và majority** để thực hiện failover hay không. Đây là một phép kiểm tra trạng thái **tại thời điểm truy vấn**, không phải bảo hiểm rằng mạng sẽ còn ổn sau năm phút.

### 17.1. Ví dụ quan sát một nhóm ba Sentinel

```bash
redis-cli -p 26379 SENTINEL CKQUORUM mymaster
redis-cli -p 26380 SENTINEL CKQUORUM mymaster
redis-cli -p 26381 SENTINEL CKQUORUM mymaster
```

Nếu mọi Sentinel cùng nhìn thấy nhóm hợp lệ, kết quả thường báo đủ điều kiện. Nếu một Sentinel đang cô lập, kết quả có thể khác giữa các tiến trình; đó là bằng chứng **góc nhìn mạng không giống nhau**, không phải lý do để lấy kết quả tốt nhất rồi coi toàn hệ thống ổn.

### 17.2. Phân biệt Sentinel port và Redis data port

```bash
# Trạng thái nhóm điều phối.
redis-cli -p 26379 INFO sentinel

# Trạng thái replication của Redis data server.
redis-cli -p 6380 INFO replication
```

Một Sentinel báo quorum OK không chứng minh Redis replica đã bắt kịp. Ngược lại, `INFO replication` báo hai replica online không chứng minh các Sentinel có đủ majority để tự động failover.

### 17.3. Lấy địa chỉ primary hiện tại

```bash
redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

Lệnh trả địa chỉ/port primary mà Sentinel **đó** đang tin là chủ hiện tại. Khi vừa failover, các góc nhìn có thể cần thời gian hội tụ. Ứng dụng nên dùng Sentinel-aware client, không tự xây luồng “query một lần lúc startup rồi cache IP mãi mãi”.

## 18. Sentinel events: phân biệt cảnh báo và chuyển đổi thật

Sentinel có thể phát sự kiện/trạng thái với tên thường thấy như:

```text
+sdown
-sdown
+odown
-odown
+try-failover
+elected-leader
+selected-slave
+promoted-slave
+switch-master
+slave-reconf-sent
+failover-end
```

Tên event và thứ tự chính xác thay đổi theo nguyên nhân và phiên bản; không cần mọi sự kiện trên xuất hiện trong mỗi ca.

| Sự kiện | Ý nghĩa vận hành |
| --- | --- |
| `+sdown` | Một Sentinel bắt đầu xem instance là subjectively down |
| `-sdown` | Nhận định SDOWN đã được gỡ |
| `+odown` | Monitored master đạt điều kiện objectively down |
| `+try-failover` | Bắt đầu thử quy trình failover |
| `+elected-leader` | Sentinel điều phối được ủy quyền theo quy tắc bầu |
| `+promoted-slave` | Replica ứng viên được thăng cấp |
| `+switch-master` | Primary được giám sát đã đổi sang node khác |
| `+failover-end` | Một vòng failover được ghi nhận kết thúc |

### 18.1. Không lấy +sdown làm thời điểm hoàn tất failover

Nếu dashboard đo RTO từ `+sdown` đến `-sdown`, có thể sai hoàn toàn vì trạng thái SDOWN có thể hồi phục **mà không failover**. Để đo thời gian chuyển role, cần correlation:

- Thời điểm client bắt đầu thất bại.
- Sentinel phát hiện down và ODOWN.
- Thời điểm new primary sẵn sàng.
- Thời điểm client kết nối lại và request nghiệp vụ thành công.

### 18.2. Notification không phải event log bền vững

Các sự kiện Sentinel hữu ích cho monitoring nhưng bản thân Pub/Sub notification không bảo đảm replay sau khi một observer ngắt kết nối. Nếu muốn phân tích lịch sử flapping, hệ thống logging/metrics phải **lưu lại sự kiện** ở nơi bền vững do vận hành kiểm soát.

## 19. Java Spring Data Redis: client phải khám phá primary mới

Trong ứng dụng Java, **không hardcode Redis primary IP** nếu mục tiêu là sử dụng Sentinel failover. Tốt hơn, khai báo:

- Tên monitored master, ví dụ `mymaster`.
- Danh sách nhiều Sentinel endpoints.
- Connection và command timeouts.
- Authentication/TLS cần thiết cho **Sentinel** và **Redis data servers**.
- Chiến lược retry/idempotency khi một write có kết quả không chắc chắn.

### 19.1. Ví dụ cấu hình LettuceConnectionFactory

```java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisSentinelConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceClientConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;

@Configuration
public class RedisSentinelClientConfig {
    @Bean
    public LettuceConnectionFactory redisConnectionFactory() {
        RedisSentinelConfiguration sentinel = new RedisSentinelConfiguration()
            .master("mymaster")
            .sentinel("127.0.0.1", 26379)
            .sentinel("127.0.0.1", 26380)
            .sentinel("127.0.0.1", 26381);

        LettuceClientConfiguration lettuce = LettuceClientConfiguration.builder()
            .commandTimeout(Duration.ofSeconds(2))
            .build();

        return new LettuceConnectionFactory(sentinel, lettuce);
    }
}
```

**Phạm vi:** các cổng và địa chỉ trên dành cho lab cùng máy. Ví dụ dùng các API Spring Data Redis/Lettuce cần kiểm chứng với dependency thực tế; authentication/TLS, reconnect, topology refresh và pool settings chưa được triển khai đầy đủ.

Trong production:

1. Dùng nhiều Sentinel endpoints thực sự độc lập.
2. Cấu hình **Sentinel authentication** và **Redis authentication** riêng nếu hệ thống yêu cầu.
3. Nếu bật TLS, kiểm chứng cả kết nối Sentinel và data connections.
4. Thêm health indicators/readiness và theo dõi thời điểm client lấy địa chỉ master mới.
5. Không dựa duy nhất vào việc bean Java khởi tạo thành công để kết luận failover an toàn.

### 19.2. Ví dụ application.yml (mang tính định hướng)

```yaml
spring:
  data:
    redis:
      sentinel:
        master: mymaster
        nodes:
          - 127.0.0.1:26379
          - 127.0.0.1:26380
          - 127.0.0.1:26381
      timeout: 2s
```

Cấu trúc thuộc dòng cấu hình **Spring Boot hiện đại**; ở phiên bản Spring Boot cũ tên prefix/property có thể khác. Không copy cứng password vào YAML trong Git; dùng secret manager/biến môi trường với phân quyền phù hợp.

### 19.3. Auto-reconnect không bảo đảm exactly-once

Ví dụ Java gọi:

```text
INCR processed:orders
<network disconnect trước khi Java nhận reply>
<Sentinel failover>
<Lettuce reconnect đến primary mới>
```

Java **không biết chắc** `INCR` đã chạy ở primary cũ, được replicate, tồn tại ở primary mới hay chưa. Không retry mù các lệnh có tác dụng phụ chỉ vì client đã tìm được endpoint mới.

Cần:

- Operation ID/idempotency.
- Tách trạng thái `CONFIRMED_SUCCESS`, `CONFIRMED_FAILURE`, `UNKNOWN`.
- Reconciliation với nguồn sự thật.
- Backoff và giới hạn in-flight requests.

Đây là vấn đề **consistency và network uncertainty**, không thể chữa chỉ bằng chỉnh Sentinel timers.

## 20. Ảnh hưởng của failover tới Redis Streams, TTL và Pub/Sub

Sentinel chuyển **vai trò primary/replica**, nhưng dữ liệu và connection có các quy tắc riêng:

### 20.1. Redis Streams

Nếu một `XADD` đã được xử lý trên primary cũ nhưng chưa replicate tới primary mới trước failover, entry có thể **không xuất hiện** ở dataset mới. Nếu Java mất reply rồi retry `XADD *`, có thể tạo entry khác hoặc duplicate nghiệp vụ. Consumer groups cũng cần cơ chế khôi phục pending/ACK và idempotency.

### 20.2. TTL và cache

TTL dựa trên thời điểm hết hạn và metadata được replicate/persist theo cơ chế Redis. Failover không tự làm TTL “bắt đầu lại” như mới. Tuy vậy replica được promote có thể còn dữ liệu khác mức cập nhật của primary cũ nếu replication lag.

Không dùng một key cache đơn giản làm bằng chứng toàn bộ transaction nghiệp vụ đã commit bền vững.

### 20.3. Pub/Sub và client caching

Các kết nối `SUBSCRIBE`/`SSUBSCRIBE` hay Redis client-side tracking gắn với connection/node. Khi endpoint đổi hoặc kết nối đứt:

- Subscriber cần reconnect và subscribe lại.
- Pub/Sub messages trong khoảng ngắt có thể **mất**, không có backlog tự phát lại.
- Client L1 cache có thể bỏ lỡ invalidation; nếu coherence quan trọng, phải invalidate/flush cache chịu ảnh hưởng rồi khôi phục tracking.

Do đó RTO của ứng dụng không dừng ở việc Sentinel đã phát `+switch-master`; còn **phục hồi connection và tính đúng của trạng thái client**.

## 21. Lab cô lập: ba Sentinel, một primary và hai replica

**Chỉ thực hành trên máy thử nghiệm** và các cổng do bạn sở hữu. Bài học mô tả các bước để người học chạy khi được phép; không yêu cầu tự tạo file cấu hình hay chạy Redis trong workspace module đang biên soạn.

### 21.1. Khởi động ba Redis data processes

Trên một máy đã cài Redis bản phù hợp, có thể dùng ba cổng:

```bash
# Cần chạy trong ba terminal/process độc lập ở môi trường lab.
redis-server --port 6380 --bind 127.0.0.1 --protected-mode yes --save "" --appendonly no
redis-server --port 6381 --bind 127.0.0.1 --protected-mode yes --replicaof 127.0.0.1 6380 --save "" --appendonly no
redis-server --port 6382 --bind 127.0.0.1 --protected-mode yes --replicaof 127.0.0.1 6380 --save "" --appendonly no
```

Các lựa chọn `--save ""` và `--appendonly no` **tắt persistence trong lab** để tập trung vào failover logic. Vì vậy **không dùng lab này để kiểm chứng durability sau mất điện**. Redis thực tế cần file config/đường dẫn bảo đảm quyền và isolation phù hợp; không mở các cổng ra Internet.

Kiểm tra:

```bash
redis-cli -p 6380 INFO replication
redis-cli -p 6381 INFO replication
redis-cli -p 6382 INFO replication
```

Trước khi tiếp tục, xác minh 6380 là primary và 6381/6382 đã bắt kịp theo cơ chế replication.

### 21.2. Ba tệp cấu hình Sentinel riêng trong lab

Tạo **ba file cấu hình trong thư mục lab được phép ghi** (không phải tệp của module bài học). Nội dung mỗi file tương tự:

```conf
# sentinel-1.conf
port 26379
bind 127.0.0.1
sentinel monitor mymaster 127.0.0.1 6380 2
sentinel down-after-milliseconds mymaster 12000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
```

```conf
# sentinel-2.conf
port 26380
bind 127.0.0.1
sentinel monitor mymaster 127.0.0.1 6380 2
sentinel down-after-milliseconds mymaster 12000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
```

```conf
# sentinel-3.conf
port 26381
bind 127.0.0.1
sentinel monitor mymaster 127.0.0.1 6380 2
sentinel down-after-milliseconds mymaster 12000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
```

Các file phải **có quyền ghi** để Sentinel cập nhật topology/metadata. Đảm bảo mỗi instance có file riêng và không bị hai tiến trình cùng ghi vào một file config.

Khởi động trong ba terminal:

```bash
redis-server sentinel-1.conf --sentinel
redis-server sentinel-2.conf --sentinel
redis-server sentinel-3.conf --sentinel
```

Ba Sentinel cùng máy chỉ dùng để mô phỏng vote/quorum. Trong production cần tách failure domains, bảo vệ bằng ACL/TLS và cấu hình network thật.

### 21.3. Quan sát quorum và primary

```bash
redis-cli -p 26379 SENTINEL CKQUORUM mymaster
redis-cli -p 26379 SENTINEL MASTER mymaster
redis-cli -p 26379 SENTINEL REPLICAS mymaster
redis-cli -p 26379 SENTINEL SENTINELS mymaster
redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

Sentinel cần thời gian khám phá nhau qua network/hello. Nếu CKQUORUM chưa đạt ngay khi vừa chạy, trước tiên kiểm tra cổng, config, discovery và log; không lập tức giảm quorum xuống 1 để buộc test thành công.

### 21.4. Tạo dữ liệu và mô phỏng primary dừng

```bash
redis-cli -p 6380 SET lab:sentinel:007:state before-failover
redis-cli -p 6380 INCR lab:sentinel:007:counter
redis-cli -p 6380 SHUTDOWN NOSAVE
```

**Cảnh báo:** `SHUTDOWN NOSAVE` chỉ ở **Redis primary lab không có dữ liệu quan trọng**. Không chạy lệnh này trên primary production.

Kiểm tra Sentinel:

```bash
redis-cli -p 26379 SENTINEL MASTER mymaster
redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
redis-cli -p 26380 SENTINEL MASTER mymaster
redis-cli -p 26381 SENTINEL MASTER mymaster
```

Chờ tới khi hệ thống lab có primary mới, không ấn định nó **phải** là 6381 hay 6382: Sentinel chọn replica đủ điều kiện. Kết quả chỉ có ý nghĩa sau khi có quorum/majority và ứng viên tốt.

### 21.5. Đọc dữ liệu trên primary mới

Khi `GET-MASTER-ADDR-BY-NAME` trả cổng mới, dùng Redis CLI kết nối tới **đúng cổng đó**:

```text
GET lab:sentinel:007:state
GET lab:sentinel:007:counter
INFO replication
```

Giải thích rằng dữ liệu đã có trên replica được promote phụ thuộc tiến độ replication trước failover. Với lab persistence tắt, không có bảo đảm dữ liệu sống qua mọi trường hợp restart/mất điện.

### 21.6. Đưa node cũ quay lại

Sau failover, có thể khởi động lại Redis trên cổng 6380 **trong lab** với cấu hình phù hợp. Sentinel có thể phát hiện nó quay lại và yêu cầu nó **nhân bản primary mới**.

Quan sát:

```bash
redis-cli -p 26379 SENTINEL REPLICAS mymaster
redis-cli -p 6380 INFO replication
```

Nếu node 6380 được cấu hình lại làm replica, đó là hành vi mong muốn để không tự đổi vai trở lại primary cũ. **Đừng ép `REPLICAOF NO ONE` trên node cũ chỉ để thử lại** khi Sentinel vẫn đang điều phối; thao tác đó có thể tạo phân kỳ và false diagnosis.

### 21.7. Kết thúc lab an toàn

Tắt đúng các process Redis/Sentinel của lab và dọn các file config trong thư mục lab **sau khi xác nhận không còn tiến trình nào dùng chúng**. Không dùng `FLUSHALL` hoặc xóa bất kỳ tệp/volume Redis production nào.

## 22. Bảng kiểm thử thay đổi tham số và chống flapping

Khi tinh chỉnh cấu hình trong staging, thử tối thiểu các tình huống:

| Kịch bản | Điều quan sát | Kết quả mong muốn |
| --- | --- | --- |
| Primary bình thường | `CKQUORUM`, events | Không SDOWN/ODOWN bất thường |
| Mạng giật ngắn hơn ngưỡng | `+sdown`/`-sdown`, client errors | Không failover sai |
| Primary dừng thật | ODOWN, election, promotion | Failover diễn ra khi đủ điều kiện |
| Một Sentinel mất | Majorities và topology | Nhóm ba Sentinel còn hai vẫn có thể hoạt động |
| Hai Sentinel mất | Election authorization | Không có majority để failover |
| Replica ứng viên quá lag | Selection/events | Không promote replica không đủ điều kiện |
| Replica có `replica-priority 0` | Candidate selection | Không tự promote replica đó |
| Primary cũ hồi phục | `INFO replication` | Nó được reconfigure thành replica |
| Một replica chậm sync | `parallel-syncs`, lag, read availability | Không gây nghẽn không kiểm soát |
| Nhiều reconnect đồng thời | Java errors, connection count | Backoff/rate limits tránh storm |
| Network partition | Role, split brain risk | Phát hiện giới hạn bảo đảm; không tuyên bố zero data loss |
| Restart Sentinel | Config persistence, discovery | Học lại topology chính xác, không mất cấu hình cần thiết |

### 22.1. Đo tối thiểu bốn mốc thời gian

1. Thời điểm **request Java đầu tiên** phát hiện primary mất.
2. Thời điểm **ODOWN** và quyền failover được hình thành.
3. Thời điểm **primary mới** sẵn sàng nhận write.
4. Thời điểm **request Java thành công trở lại** sau reconnect/retry.

Đừng kết luận đạt RTO từ riêng `+switch-master`. Nếu ứng dụng mất thêm 20 giây vì connection pool/DNS, người dùng vẫn chịu downtime.

## 23. Monitoring và cảnh báo theo triệu chứng

Các nhóm thông tin nên theo dõi:

| Nguồn | Metric/event gợi ý | Dấu hiệu |
| --- | --- | --- |
| Sentinel | `+sdown`/`-sdown` per master | Phát hiện lỗi ngắn lặp lại |
| Sentinel | `+odown`, `+try-failover` | Các nỗ lực chuyển đổi |
| Sentinel | `+switch-master` | Role thực sự đổi |
| Sentinel | CKQUORUM fail | Không đủ điều kiện failover |
| Redis data server | Replication link/lag/offset | Replica ứng viên không theo kịp |
| Redis persistence | AOF/RDB errors, loading duration | Recovery bị chậm hoặc mất dữ liệu |
| Host/network | Packet loss, RTT, CPU throttling, clock drift | Root cause false positive/TILT |
| Java client | Connect errors, reconnect latency, UNKNOWN writes | Ảnh hưởng ứng dụng |
| Business | Readiness/reconciliation pending | Dịch vụ khôi phục chưa đầy đủ |

### 23.1. Cách đặt cảnh báo thực tế

Không nhất thiết page on-call ngay khi một Sentinel có `+sdown` đơn lẻ trong vài trăm mili giây. Có thể phân loại:

- **Warning:** SDOWN xuất hiện lặp hoặc latency/lag tăng.
- **Critical:** ODOWN kéo dài, CKQUORUM fail hoặc primary không thể phục vụ write.
- **Incident:** nhiều `+switch-master` trong cửa sổ ngắn, dữ liệu xuất hiện phân kỳ, hoặc application RTO vượt SLO.

Ngưỡng cụ thể phải dựa trên thống kê môi trường, không tự lấy mọi số trong bài làm threshold bắt buộc.

### 23.2. Không log thông tin nhạy cảm

Log tên monitored master, IDs node/zone, event type, elapsed time và replication lag. Không log password Redis/Sentinel, token người dùng, payload cá nhân hoặc toàn bộ URL chứa credentials. Sentinel events và outputs có thể có địa chỉ IP nội bộ, cần xử lý theo chính sách vận hành.

## 24. Runbook khi failover chậm hoặc lặp đi lặp lại

**Bước 1 — Xác minh ảnh hưởng:** Redis primary thật sự không trả lời hay chỉ client/proxy bị lỗi? Xác định endpoint, role, thời điểm lỗi và hoạt động của các Java service.

**Bước 2 — Quan sát tất cả Sentinel:** chạy `SENTINEL MASTER` và `CKQUORUM` trên nhiều Sentinel, xem SDOWN/ODOWN, leader election và config drift.

**Bước 3 — Kiểm tra mạng/host:** RTT, packet loss, firewall, DNS, CPU, VM pause, clock/NTP và event TILT.

**Bước 4 — Kiểm tra replication:** `INFO replication` trên primary/replicas, offset/lag, online status và `replica-priority`. Xác định có ứng viên hợp lệ không.

**Bước 5 — Đánh giá tuning:** ba thông số `down-after-milliseconds`, `failover-timeout`, `parallel-syncs` có phù hợp network/CPU/replica count thực tế không?

**Bước 6 — Kiểm tra old primary:** nó còn nhận write ở partition khác không? Có nguy cơ split brain/data divergence hay không? Không dùng công cụ tự đổi role thủ công nếu chưa hiểu trạng thái Sentinel.

**Bước 7 — Kiểm tra client:** Lettuce/Jedis có Sentinel-aware, kết nối đúng master name, timeouts và authentication; có reconnect storm hoặc DNS stale không?

**Bước 8 — Đối soát dữ liệu:** những operation có outcome UNKNOWN, Redis Streams pending, transaction DB hoặc key cache có khác nhau giữa các phiên bản trạng thái không?

**Bước 9 — Phục hồi theo runbook:** ưu tiên hành động có thể đảo ngược, tránh manual failover liên tục; nếu cần điều chỉnh config, áp dụng có kiểm soát và theo dõi.

**Bước 10 — Postmortem:** tách lỗi detection, failover authorization, promotion, replica sync và client reconnect; cập nhật SLA/RTO và bài kiểm thử chaos.

### 24.1. Một số trường hợp không nên vội sửa timer

| Triệu chứng | Nguyên nhân có thể có | Vì sao sửa timer không đủ |
| --- | --- | --- |
| `CKQUORUM` không đạt | Thiếu đa số Sentinel hoặc firewall | Không thể tạo majority bằng cách giảm down-after |
| ODOWN nhưng không promote | Không có replica phù hợp | failover-timeout thấp không sinh ra replica |
| Primary đã đổi nhưng Java vẫn lỗi | Client hardcode IP, không reconnect | Sentinel timer đã hết vai trò |
| `+sdown` lặp trên mọi node | Packet loss, CPU/host overload | Cần sửa hạ tầng, không chỉ tăng ngưỡng |
| Primary cũ nhận write song song | Partition và thiếu write fencing | Sentinel không cung cấp strict consensus |
| Failover nhanh nhưng mất cập nhật | Replication async/durability | RTO tốt không chứng minh RPO bằng 0 |
| Nhiều replica sync chậm | Network/IO và parallel-syncs | Thử tăng parallel-syncs có thể làm overload nặng hơn |

## 25. Những hiểu nhầm phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “down-after=15000 bảo đảm failover hoàn tất sau 15 giây.” | Đây chỉ là ngưỡng đánh giá SDOWN cục bộ |
| “Một Sentinel SDOWN là đủ thăng cấp replica.” | Cần quorum ODOWN và majority ủy quyền failover |
| “Quorum=1 nghĩa là một Sentinel tự quyết nếu có ba Sentinel.” | Leader vẫn cần đa số Sentinel |
| “Quorum là số Redis replica phải còn sống.” | Quorum tính **Sentinel đồng ý ODOWN** |
| “failover-timeout là RTO tuyệt đối.” | Nó điều chỉnh vòng đời failover/retry, không có SLA end-to-end |
| “parallel-syncs=2 nghĩa là hai Sentinel bỏ phiếu.” | Nó giới hạn số replica reconfigure đồng thời |
| “parallel-syncs=1 nghĩa là chỉ được có một Redis replica.” | Vẫn có thể có nhiều replica; chúng được điều phối theo đợt |
| “Ba Sentinel cùng máy có HA mạnh như ba zone.” | Cùng một failure domain vẫn là SPOF |
| “Primary cũ quay lại sẽ tự được nâng lên primary.” | Sau failover thường được cấu hình lại làm replica |
| “Sentinel là Redis Cluster với hash slot.” | Sentinel không tự phân mảnh keyspace |
| “ODOWN nghĩa primary process chắc chắn đã chết.” | Có thể do network partition |
| “Đạt CKQUORUM hôm nay thì ngày mai chắc chắn failover.” | Chỉ phản ánh trạng thái tại thời điểm kiểm tra |
| “Không thấy +sdown là không có outage.” | Client/proxy có thể lỗi trước khi Sentinel đạt ngưỡng |
| “Có +sdown nghĩa là đã failover.” | SDOWN có thể được gỡ mà không chuyển primary |
| “TILT là một Redis key hoặc replica bị hỏng.” | TILT liên quan khả năng quan sát thời gian của Sentinel |
| “Đặt replica-priority 0 giúp replica được chọn sớm hơn.” | Priority 0 có thể làm replica không được chọn |
| “Sentinel ACK bảo đảm fsync.” | Sentinel chủ yếu điều phối HA, không fsync thay client |
| “Thêm WAIT bảo đảm không mất write sau mọi failover.” | WAIT không tạo consensus/durability tuyệt đối |
| “Client hardcode IP cũ vẫn tự tới master mới.” | Cần Sentinel-aware discovery/reconnect |
| “Tăng timeout vô hạn luôn giúp ổn định.” | Có thể kéo dài downtime và che giấu lỗi thật |
| “Manual FAILOVER liên tục là cách chữa flapping.” | Có thể làm churn/data loss nghiêm trọng hơn |
| “SENTINEL SET ở một tiến trình tự đồng bộ mọi node.” | Phải kiểm tra/sửa config từng Sentinel theo quản lý tập trung |
| “+switch-master là lúc ứng dụng chắc chắn đã phục hồi.” | Java reconnect/readiness có thể còn chậm |
| “Mỗi lần failover đều mất hết Redis dataset.” | Dữ liệu còn hay mất phụ thuộc replication/persistence/lag |
| “Sentinel loại trừ được split brain ghi.” | Không cung cấp fencing/commit consensus mạnh |

## 26. Câu hỏi ôn tập và tình huống thiết kế

1. Redis Sentinel khác Redis Cluster về mục tiêu và cơ chế phân phối dữ liệu như thế nào?
2. Một triển khai có ba Sentinel cùng máy khác ba Sentinel ở ba availability zone ở điểm nào?
3. Phân biệt SDOWN và ODOWN, kèm ví dụ một Sentinel bị lỗi mạng cục bộ.
4. `down-after-milliseconds 15000` đo điều gì và không chứng minh điều gì?
5. Với ba Sentinel và quorum 1, một Sentinel cô lập có thể tự failover hợp lệ không? Vì sao?
6. Quorum và majority khác nhau ở vai trò nào trong failover?
7. Vì sao quorum quá cao có thể làm giảm availability?
8. `failover-timeout 180000` có bảo đảm RTO đúng 180 giây không?
9. Nếu failover-timeout quá thấp trong hệ thống replica chậm, loại sự cố nào có thể tăng?
10. `parallel-syncs 1` có ảnh hưởng giai đoạn chọn replica hay chủ yếu tới điều phối replica sau promotion?
11. Khi nào tăng `parallel-syncs` có thể làm convergence nhanh hơn? Khi nào lại tạo rủi ro?
12. Nêu ít nhất năm pha trong quy trình automatic failover của Sentinel.
13. Tại sao `+sdown` và `+switch-master` không nên được dùng thay thế nhau để đo outage?
14. Sentinel phát hiện network jitter tạo `+sdown`/`-sdown` liên tục nhưng chưa ODOWN. Bạn nên đo gì trước khi sửa config?
15. Primary cũ trở lại sau failover, vì sao nó thường trở thành replica thay vì tự giành lại vai trò?
16. TILT mode giúp giảm loại sai lầm nào? Cần kiểm tra gì ở host?
17. `replica-priority 0` có ý nghĩa gì đối với candidate promotion?
18. Nếu cả hai replica đều không đủ điều kiện promote, việc giảm failover-timeout có giúp hệ thống có primary mới không?
19. Mô tả split brain khi primary cũ vẫn nhận write ở một partition và một replica được promote ở partition khác.
20. `min-replicas-to-write` và `min-replicas-max-lag` giúp gì, có tạo zero RPO không?
21. Tại sao `WAIT` và `WAITAOF` không biến Sentinel thành distributed transaction?
22. `SENTINEL CKQUORUM mymaster` trả kết quả tốt ở một node; bạn nên kiểm tra thêm điều gì?
23. Tại sao cần kiểm tra cấu hình `down-after`/`failover-timeout` trên **tất cả** Sentinel?
24. Một Sentinel có tệp config chỉ đọc: rủi ro gì khi topology được thay đổi?
25. Với Spring Data Redis/Lettuce, thành phần nào cho phép client tìm master mới theo tên logic?
26. Nếu client timeout sau `INCR` đúng lúc failover, có nên retry tự động không? Thiết kế idempotency ra sao?
27. Vì sao Pub/Sub subscriber và Redis client tracking cần phục hồi riêng sau failover?
28. Một lần `+switch-master` xảy ra nhanh nhưng Java API ngừng hoạt động 45 giây. RTO nên đo ở đâu?
29. Kể các metric giúp phân biệt network jitter, thiếu quorum, replica quá lag và client reconnect storm.
30. Thiết kế phép thử lab: dừng primary, đo SDOWN/ODOWN, leader election, promotion và read/write readiness.
31. Hãy so sánh hai cấu hình giả định: A với down-after 2 giây/failover-timeout 20 giây; B với down-after 15 giây/failover-timeout 180 giây. Những loại độ trễ/false positive nào phải đo để quyết định?
32. Sau failover, Redis Streams worker nhận lại một event đã ghi DB trước khi crash. Sentinel có tự bảo đảm exactly-once không? Cần bổ sung gì?
33. Bạn sẽ xây cảnh báo nào để phân biệt một SDOWN đơn lẻ với flapping role liên tục?
34. Đề xuất runbook xử lý khi CKQUORUM không đạt dù cả hai Redis replicas đang online.
35. Với ứng dụng đặt hàng cần RPO rất nhỏ và RTO dưới 30 giây, hãy nêu giới hạn của Sentinel và phương án kiến trúc bảo vệ dữ liệu bổ sung.

**Ghi nhớ:** Redis Sentinel phát hiện primary không khỏe theo **`down-after-milliseconds`**, hình thành **SDOWN/ODOWN** dựa trên quan sát và **quorum**, nhưng tự động failover còn cần **đa số Sentinel** ủy quyền leader. `failover-timeout` điều chỉnh vòng đời và nhịp thử lại của failover, **không** phải cam kết RTO; `parallel-syncs` giới hạn replica được tái cấu hình song song, **không** phải số phiếu hay số ACK. Chống dao động cần cấu hình nhất quán, Sentinel ở các failure domain độc lập, replica đủ khỏe, quan sát TILT và sửa gốc network/CPU/clock. Sau chuyển đổi, primary cũ thường được đưa về làm replica; client Java phải tìm primary mới, reconnect và đối soát các operation có kết quả không chắc chắn. **Sentinel tăng khả năng sẵn sàng, không tự bảo đảm zero data loss, strict consistency hoặc exactly-once**.
