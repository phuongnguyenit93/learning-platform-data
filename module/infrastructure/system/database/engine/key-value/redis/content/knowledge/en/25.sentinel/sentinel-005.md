# Lựa chọn replica và quá trình failover trong Redis Sentinel

Trong một hệ thống Redis dùng mô hình **primary–replica**, primary nhận ghi và nhân bản dữ liệu bất đồng bộ tới các replica. Khi primary không còn truy cập được, ai xác định rằng nó thực sự gặp sự cố? Replica nào sẽ được chọn để trở thành primary mới? Một client Java đang ghi tới primary cũ phải kết nối lại thế nào? Và nếu Redis replica có tiến độ khác nhau thì việc chọn sai có thể làm mất những ghi đã được primary cũ xác nhận ra sao?

**Redis Sentinel** cung cấp một lớp điều phối **high availability** cho các Redis instance **không dùng Redis Cluster sharding**. Sentinel theo dõi primary và replica, cùng nhau đánh giá sự cố, bầu một Sentinel điều phối failover, chọn một replica phù hợp, chuyển replica đó thành primary mới và cấu hình lại những replica còn lại. Sentinel cũng cung cấp dịch vụ khám phá địa chỉ primary hiện tại cho các client.

Trọng tâm của bài là hai khâu thường bị hiểu nhầm:

1. **Lựa chọn replica (replica selection):** không đơn giản là “replica nào có offset lớn nhất”. Sentinel phải loại replica không đủ điều kiện, sau đó đánh giá **`replica-priority`**, tiến độ replication và những tiêu chí phân xử khác.
2. **Quá trình failover:** không chỉ đổi tên hai Redis instance. Nó gồm phát hiện lỗi, xác nhận khách quan qua quorum, bầu leader có đủ phiếu, promote replica, chuyển những replica khác sang primary mới, công bố cấu hình và giúp client tìm lại đúng endpoint.

Bài nằm trong chương **Sentinel** của mô-đun Redis, liên hệ với nhân bản dữ liệu, replication backlog/PSYNC, lưu bền, Redis Cluster, thiết kế client Java và chẩn đoán hiệu năng. Các ví dụ thực hành dùng một lab cô lập; **không chủ động dừng primary production** để thử failover.

> **Giới hạn quan trọng:** Sentinel cải thiện khả năng sẵn sàng, nhưng **không biến Redis replication bất đồng bộ thành đồng bộ mạnh**, không bảo đảm RPO bằng 0, không tạo backup và không cung cấp sharding. Một primary cũ có thể vẫn chấp nhận ghi trong một khoảng phân vùng mạng; khi hội tụ về topology mới, những ghi chỉ tồn tại trên nhánh cũ có thể bị mất.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt vai trò **Redis primary**, **Redis replica** và **Sentinel process**.
2. Giải thích **SDOWN**, **ODOWN**, `down-after-milliseconds`, **quorum**, majority và vì sao quorum đủ chưa chắc đã failover được.
3. Mô tả quá trình **leader election** và cách một Sentinel nhận quyền điều phối một đợt failover.
4. Nêu các điều kiện loại replica không đủ điều kiện promote, bao gồm tình trạng kết nối và `replica-priority 0`.
5. Giải thích thứ tự lựa chọn theo **replica priority**, **replication offset** rồi **run ID** khi các điều kiện khác tương đương.
6. Trình bày các bước chọn replica, `REPLICAOF NO ONE`, đợi promotion, cấu hình lại replica khác và cập nhật master configuration.
7. Dùng `SENTINEL master`, `SENTINEL replicas`, `SENTINEL sentinels`, `SENTINEL CKQUORUM`, `SENTINEL get-master-addr-by-name` và `INFO replication` để chẩn đoán.
8. Thiết kế kết nối Java Lettuce/Jedis có hỗ trợ Sentinel discovery thay vì hard-code IP primary.
9. Phân biệt failover tự động với switchover có kế hoạch, Redis Cluster failover và khôi phục dữ liệu sau sự cố.
10. Thực hành lab 1 primary + 2 replicas + 3 Sentinels, quan sát thay đổi vai trò và xác minh dữ liệu.
11. Nhận diện rủi ro **split-brain, stale reads, ghi bị mất, failover lặp, client retry trùng**.
12. Xây checklist cấu hình, bảo mật, metric và kịch bản nghiệm thu HA.

## 2. Sentinel quản lý Redis như thế nào?

Một triển khai mẫu:

```mermaid
flowchart TB
    Java["Java services / Sentinel-aware client"] -->|"Khám phá primary"| S1["Sentinel S1"]
    Java --> S2["Sentinel S2"]
    Java --> S3["Sentinel S3"]
    S1 --- S2
    S2 --- S3
    S1 --- S3
    Java -->|"Ghi dữ liệu"| P["Redis primary A"]
    P -->|"Async replication"| R1["Redis replica B"]
    P -->|"Async replication"| R2["Redis replica C"]
    S1 -.-> P
    S2 -.-> P
    S3 -.-> P
    S1 -.-> R1
    S2 -.-> R2
```

Trong topology này:

- **Redis primary A:** hiện nhận ghi và phát replication stream.
- **Redis replica B/C:** nhận dữ liệu bất đồng bộ từ primary, có thể được chọn promote.
- **Sentinel S1/S2/S3:** các tiến trình Redis chạy ở **Sentinel mode**; mỗi Sentinel theo dõi trạng thái, trao đổi nhận định và tham gia bỏ phiếu.
- **Client hỗ trợ Sentinel:** hỏi Sentinel về primary hiện tại, kết nối tới đúng Redis endpoint, xử lý đổi topology khi primary bị thay.

**Sentinel process không thay thế Redis data node.** Nó quản lý topology và phát hiện sự cố; các lệnh `GET`, `SET`, `HSET` vẫn được gửi tới Redis data instance, không gửi qua Sentinel như một proxy dữ liệu.

### 2.1. Sentinel khác Redis Cluster

| Tiêu chí | Redis Sentinel | Redis Cluster |
| --- | --- | --- |
| Tổ chức keyspace | Một tập dữ liệu logical primary cùng replica | Keyspace được chia thành các hash slot |
| Mục tiêu chủ yếu | Theo dõi và failover primary–replica không sharding | Sharding + replication/failover theo từng slot |
| Khám phá primary | `SENTINEL get-master-addr-by-name` | Client dùng Cluster topology/slot mapping |
| Số primary ghi dữ liệu | Thông thường một primary cho mỗi master name | Nhiều primary, mỗi primary sở hữu một tập slot |
| Ràng buộc đa key | Theo cấu hình Redis standalone | Cùng hash slot cho nhiều lệnh key liên quan |
| Có chống mất dữ liệu tuyệt đối? | Không | Không |
| Có thể dùng Sentinel thay Cluster failover? | Không nên xem là lớp thay thế của Cluster | Cluster tự quản lý failover theo giao thức riêng |

Nếu ứng dụng chỉ cần HA cho một dataset không cần phân mảnh, Sentinel là lựa chọn phù hợp. Nếu cần phân phối keyspace theo shard, phải thiết kế Redis Cluster và sử dụng client Cluster-aware.

## 3. Thuật ngữ cơ bản: SDOWN, ODOWN, quorum và majority

Redis Sentinel không nên promote một replica chỉ vì một Sentinel mất mạng tới primary. Nhiều quy trình cần phối hợp giữa các Sentinel.

### 3.1. SDOWN — Subjectively Down

Một Sentinel riêng lẻ đánh dấu instance là **SDOWN** khi nó không nhận được phản hồi hợp lệ theo cơ chế giám sát trong khoảng `down-after-milliseconds` đã cấu hình.

Ví dụ:

```ini
sentinel down-after-milliseconds mymaster 5000
```

Giá trị 5000 ms đặt ngưỡng để một Sentinel **tự đánh giá** primary đang không phản hồi đủ lâu. Đây không phải timer cam kết “sau đúng 5 giây hệ thống sẽ có primary mới”.

Các yếu tố thực tế còn có:

- PING/hello và kết nối mạng đang diễn ra.
- Sentinel có bị quá tải/treo/scheduler delay không.
- Primary còn trả lời tại nơi khác dù Sentinel hiện không liên lạc được.
- Thời gian xác nhận giữa các Sentinel, bầu leader và chuyển cấu hình.

**SDOWN là quan sát cục bộ của một Sentinel, không phải chứng cứ rằng mọi client đều đã mất kết nối tới primary.**

### 3.2. ODOWN — Objectively Down

Đối với primary được giám sát, Sentinel liên lạc với các Sentinel khác để xác định liệu đã đủ số ý kiến cho tình trạng **ODOWN** hay chưa.

Tham số `quorum` được khai báo trong `sentinel monitor`:

```ini
sentinel monitor mymaster 10.20.0.10 6379 2
```

Số `2` nghĩa là cần đạt **quorum hai Sentinel** đồng thuận primary có vấn đề theo cơ chế ODOWN. Nó không phải số replica, không phải số Redis data node và không phải số phiếu luôn đủ để bầu leader.

### 3.3. Majority — đa số Sentinel cho quyền failover

Để một Sentinel trở thành **leader của lượt failover**, cần số phiếu theo cơ chế election, bao gồm **đa số (majority) số Sentinel đã biết cho master đó**.

Với **3 Sentinel**, majority là **2**. Với **5 Sentinel**, majority là **3**. Nếu chỉ có một Sentinel còn hoạt động trong một nhóm ba, nó có thể tự đánh dấu SDOWN nhưng thường **không đủ điều kiện hoàn tất một failover đã được ủy quyền**.

**Quorum và majority giải quyết hai việc khác nhau:**

- **Quorum:** xác nhận điều kiện ODOWN.
- **Majority:** trao quyền điều phối failover, hạn chế hai leader cùng lúc.

Trong thực tế, một đợt failover phải đáp ứng cả các điều kiện cần thiết; đạt ODOWN không bảo đảm sẽ có primary mới nếu không đủ phiếu bầu hoặc không có replica đủ tiêu chuẩn.

## 4. Lựa chọn quorum và số lượng Sentinel

Một thiết kế thường dùng **3 Sentinel ở 3 failure domain** cùng theo dõi primary, với quorum 2.

| Số Sentinel đã biết | Quorum ví dụ | Majority cần cho election | Tình huống cần nhớ |
| ---: | ---: | ---: | --- |
| 1 | 1 | 1 | Không chống được Sentinel đơn lẻ lỗi hoặc mất đường quan sát |
| 2 | 2 | 2 | Mất một Sentinel có thể làm failover bị chặn |
| 3 | 2 | 2 | Mất một Sentinel vẫn có cơ hội failover |
| 5 | 3 | 3 | Có thể chịu lỗi một số Sentinel, chi phí quản lý cao hơn |

Các cấu hình trên minh họa lựa chọn phổ biến chứ không phải thuật toán sizing cho mọi cụm.

### 4.1. Không đặt mọi Sentinel trong cùng một failure domain

Ba Sentinel cùng chạy trên một VM giúp đạt “số lượng 3” nhưng **không độc lập khi VM chết**. Tương tự, ba container trên cùng một máy vật lý không tạo ba failure domain độc lập.

Production nên bố trí theo VM/host/zone phù hợp với chiến lược HA, với network đủ ổn định để Sentinel có thể thăm dò lẫn nhau và kết nối data node.

### 4.2. Quorum thấp không thay thế majority

Ví dụ có 5 Sentinel, cấu hình quorum 2. Hai Sentinel có thể đánh giá ODOWN, nhưng việc authorize failover vẫn phải tuân thủ cơ chế majority của tập Sentinel đã biết. Không suy ra “quorum 2 thì mất 3 Sentinel vẫn luôn promote được”.

### 4.3. Chọn timeout cần cân bằng độ nhạy và nhiễu mạng

`down-after-milliseconds` quá ngắn có thể làm Sentinel nhạy với network hiccup hoặc CPU pause; quá dài làm RTO tăng. `failover-timeout` không phải “đúng số milliseconds là toàn bộ hệ thống khôi phục” mà tham gia các cơ chế trạng thái/retry và nhịp quản lý failover.

Nên nghiệm thu ngưỡng với **mạng, số node, thời gian reconnect và độ trễ thực tế**, không sao chép thông số nhỏ từ môi trường lab sang production.

## 5. Từ SDOWN đến ODOWN: các bước phát hiện lỗi

Ví dụ primary A ngừng phản hồi:

```mermaid
sequenceDiagram
    participant A as Primary A
    participant S1 as Sentinel S1
    participant S2 as Sentinel S2
    participant S3 as Sentinel S3
    A--xS1: Không phản hồi đủ lâu
    S1->>S1: Đánh dấu SDOWN
    S1->>S2: Hỏi đánh giá primary A
    S1->>S3: Hỏi đánh giá primary A
    S2-->>S1: Đồng ý primary có sự cố
    S3-->>S1: Ý kiến theo quan sát riêng
    S1->>S1: Đạt quorum => ODOWN
    Note over S1,S3: Tiếp theo: election leader + chọn replica
```

Cần phân biệt hai loại mất kết nối:

1. **Primary thực sự lỗi hoặc bị stop:** nhiều Sentinel không liên lạc được; ODOWN và failover có thể diễn ra nếu điều kiện đủ.
2. **Một Sentinel đơn lẻ mất kết nối:** Sentinel đó có thể thấy SDOWN, còn đa số khác vẫn thấy primary khỏe; việc promote không nên được khởi động vô điều kiện.

Quá trình phát hiện lỗi và election cùng hoạt động dựa trên network. Không có cơ chế nào luôn phân biệt chính xác “node đã chết” và “node sống nhưng không liên lạc được” trong mọi tình huống phân vùng mạng.

## 6. Bầu leader failover giữa các Sentinel

Sau khi nhận định primary đã ODOWN, các Sentinel tham gia **bầu một Sentinel điều phối lượt failover**.

### 6.1. Epoch và vote

Redis Sentinel dùng cơ chế **configuration epoch** để xác định thế hệ cấu hình/đợt bỏ phiếu. Mỗi Sentinel chỉ ủng hộ một ứng viên phù hợp trong một epoch theo thuật toán, giúp tránh việc hai leader cùng hợp thức hóa những cấu hình mâu thuẫn.

Quy trình khái quát:

1. Một Sentinel nhận thấy đủ điều kiện để khởi xướng failover.
2. Nó yêu cầu phiếu ủng hộ ở một epoch.
3. Các Sentinel khác đánh giá yêu cầu và quy tắc vote.
4. Chỉ khi đạt số phiếu cần thiết (đặc biệt **majority**) thì một Sentinel mới được quyền tiến hành failover.
5. Nếu không đủ phiếu, failover không tiến triển ngay; hệ thống có thể thử lại theo cơ chế scheduling/retry.

**Leader được bầu là Sentinel process, không phải Redis replica.** Sau khi leader được xác định, nó mới chọn Redis replica để promote.

### 6.2. Vì sao phải có election riêng?

Giả sử hai Sentinel ở hai phía phân vùng mạng cùng thấy primary cũ down. Nếu cả hai có thể tự chọn replica và promote, hệ thống dễ tồn tại **hai primary**. Election với majority làm giảm nguy cơ đó trong phạm vi các Sentinel đã biết và quorum hợp lệ.

Tuy vậy, election **không phải cơ chế khóa cứng primary cũ**: nếu primary cũ vẫn tiếp nhận client write trên nhánh mạng bị cô lập, các ghi vẫn có thể xảy ra trước khi nó nhận cấu hình mới. Vấn đề này cần xử lý bằng read/write routing, guardrail và reconciliation ở ứng dụng.

## 7. Replica nào đủ điều kiện trở thành primary mới?

Sau khi một Sentinel được bầu leader, nó phải chọn một replica đủ điều kiện. Bước đầu tiên không phải sắp xếp priority: phải **lọc những replica không nên hoặc không thể promote**.

Một replica có thể bị loại hoặc không phù hợp vì:

- Instance không phản hồi hoặc đang bị Sentinel coi là down.
- Sentinel không có thông tin replica đủ mới hoặc không xác nhận được trạng thái cần thiết.
- Replica đã mất liên lạc tới primary quá lâu so với chính sách/giới hạn freshness mà Sentinel áp dụng.
- Replica đang ở trạng thái replication không đủ tin cậy hoặc không báo cáo thông tin hợp lệ.
- **`replica-priority 0`**: replica được cấu hình **không được chọn để promotion**.

Cơ chế chọn cụ thể còn xét nhiều trường nội bộ và thời gian. Không tự diễn giải một replica “đang chạy process” là chắc chắn hợp lệ để promote.

### 7.1. Vai trò của `replica-priority`

Trong file cấu hình Redis replica:

```ini
replica-priority 100
```

Một số phiên bản/config/log vẫn dùng thuật ngữ lịch sử `slave-priority`. Ý nghĩa của priority:

- **0:** không được chọn để trở thành primary trong Sentinel failover.
- **Số dương nhỏ hơn:** được ưu tiên hơn trong các replica đều đạt điều kiện.
- **Số dương lớn hơn:** ưu tiên thấp hơn.

Ví dụ replica B priority 50, C priority 100 thì B **có lợi thế chọn trước** C nếu cả hai đều hợp lệ, ngay cả khi C có offset cao hơn một chút.

**Không nhầm** priority này với `replica-announce-ip`, `replica-read-only`, `replica-priority` trong Redis Cluster election, hay `min-replicas-to-write` ở primary.

### 7.2. Replica priority 0 vẫn nhân bản dữ liệu bình thường

`replica-priority 0` **không tắt replication**. Replica vẫn có thể nhận dữ liệu và phục vụ đọc theo chính sách, nhưng bị loại khỏi ứng viên promotion do Sentinel thực hiện.

Trường hợp phù hợp: một replica đặt ở xa, có độ trễ cao hoặc chỉ dùng cho reporting/backup workflow, không muốn nó trở thành primary chính khi có các replica tốt hơn. Tuy nhiên, nếu **mọi replica đều priority 0**, Sentinel có thể không còn ứng viên failover.

## 8. Thứ tự ưu tiên lựa chọn: priority, offset, run ID

Sau khi lọc những replica không phù hợp, Sentinel áp dụng các tiêu chí xếp hạng. Một thứ tự cốt lõi được Redis Sentinel sử dụng:

1. **`replica-priority` nhỏ nhất nhưng khác 0** được ưu tiên.
2. Nếu bằng priority, **replication offset lớn hơn** được ưu tiên — biểu thị đã nhận được nhiều luồng replication hơn trong cùng lịch sử.
3. Nếu vẫn hòa, có thể dùng **run ID** theo thứ tự từ điển làm tiêu chí phân xử ổn định.

```text
Replica eligibility filter
        |
        v
Priority thấp hơn (nhưng > 0)
        |
        v  nếu bằng priority
Offset cao hơn
        |
        v  nếu bằng cả hai
Run ID để phân xử
        |
        v
Ứng viên promotion
```

Đây là **nguyên tắc lựa chọn**, không phải API bảo đảm cụ thể cho mọi tình trạng. Một replica có offset rất cao vẫn có thể bị loại nếu trạng thái kết nối không đạt tiêu chuẩn.

### 8.1. Ví dụ ba replica

Giả sử primary gặp sự cố và Sentinel thấy:

| Replica | `replica-priority` | Offset đã áp dụng | Tình trạng | Có thể được chọn? |
| --- | ---: | ---: | --- | --- |
| B | 100 | 980.000 | Hợp lệ | Có |
| C | 50 | 965.000 | Hợp lệ | **Ưu tiên cao nhất** theo priority |
| D | 0 | 990.000 | Hợp lệ nhưng priority 0 | **Không** |

**Kết luận:** C là ứng viên được ưu tiên dù B có offset cao hơn và D có offset cao nhất. Điều này có thể làm mất nhiều dữ liệu hơn khi failover nếu C chậm hơn B. Do đó, cấu hình priority cần được lựa chọn **cùng với yêu cầu RPO**, không chỉ theo vị trí địa lý hoặc khả năng CPU.

Nếu C không còn hợp lệ vì mất liên lạc lâu, B có thể trở thành ứng viên tốt nhất. Nếu B và C cùng priority, một offset lớn hơn thường quyết định.

### 8.2. Vì sao offset không phải thước đo duy nhất?

Offset phản ánh tiến độ của **replication stream**, không phải độ khỏe của node, dung lượng còn trống, năng lực network tới các client hay mức độ phù hợp của failure domain. Một node mới hơn về dữ liệu nhưng bị ngắt kết nối kéo dài hoặc được đặt priority 0 vẫn không nên được chọn.

Mặt khác, chọn priority thấp hơn bất chấp offset có thể làm tăng RPO. Sự cân bằng giữa **ít mất dữ liệu nhất** và **primary mới có vị trí/năng lực tốt** là quyết định kiến trúc cần kiểm thử.

### 8.3. Run ID không phải ưu tiên nghiệp vụ

Run ID dùng cho một số tình huống phân xử khi các tiêu chí quan trọng khác hòa. Không thiết kế độ ưu tiên theo việc đổi tên container, tên host hoặc dự đoán run ID sẽ “đẹp hơn”.

## 9. Failover state machine: từ leader đến primary mới

Sau election và selection, leader Sentinel điều phối các bước chuyển vai trò.

```mermaid
flowchart TD
    Failure["Primary A ODOWN"] --> Elect["Bầu leader Sentinel<br/>đủ phiếu majority"]
    Elect --> Select["Chọn replica B đủ điều kiện"]
    Select --> Promote["Yêu cầu B: REPLICAOF NO ONE"]
    Promote --> Wait["Đợi B báo role=master"]
    Wait --> Reconf["Yêu cầu C/D theo B"]
    Reconf --> Publish["Cập nhật config epoch<br/>và thông báo switch-master"]
    Publish --> Clients["Client tái khám phá primary B"]
    Publish --> Old["A quay lại<br/>được cấu hình theo B"]
```

### 9.1. Chọn replica và gửi yêu cầu promotion

Leader lựa chọn ứng viên rồi yêu cầu nó thôi nhân bản từ primary cũ, về bản chất tương ứng lệnh:

```redis
REPLICAOF NO ONE
```

Lệnh này được gửi **tới Redis replica được chọn**, không phải lệnh nên cho ứng dụng Java tự phát khi muốn “bầu primary”. Sentinel mới là thành phần điều phối các bước, và **không nên can thiệp thủ công** vào một hệ thống Sentinel đang chạy trừ khi có quy trình vận hành cụ thể.

### 9.2. Đợi replica trở thành primary

Leader quan sát role của ứng viên cho tới khi nó trở thành primary mới theo cơ chế. Chỉ gửi lệnh promotion rồi lập tức coi mọi client có thể ghi tới đó là hoàn tất quá trình sẽ bỏ qua các bước quan sát và xử lý lỗi cần thiết.

### 9.3. Cấu hình lại các replica khác

Các replica còn lại được yêu cầu follow primary mới, tương ứng:

```redis
REPLICAOF <new-primary-ip> <new-primary-port>
```

Quá trình này có thể cần partial resync hoặc full sync tùy replication ID, offset và backlog còn phù hợp.

Thông số `sentinel parallel-syncs` giới hạn số replica được **đồng thời cấu hình lại** trong pha failover theo cơ chế của Sentinel:

```ini
sentinel parallel-syncs mymaster 1
```

Giá trị 1 là cách hạn chế áp lực đồng thời; tăng số có thể giảm thời gian cấu hình toàn bộ topology nhưng cũng tăng tải replication lên primary mới.

### 9.4. Primary cũ quay lại

Khi A (primary cũ) hoạt động lại, Sentinel không mặc định biến A thành primary lần nữa. Nó có thể được cấu hình thành **replica của primary B mới**, để hội tụ về topology được đồng thuận.

**Rủi ro dữ liệu:** A có thể mang những ghi mà B chưa từng nhận. Khi A được cấu hình theo B, lịch sử A không còn phù hợp có thể bị thay thế trong quá trình resync. Không coi đó là cơ chế merge dữ liệu giữa hai primary.

### 9.5. Client nhận cấu hình mới

Sentinel có thể công bố các sự kiện như `+switch-master`, và client hỗ trợ Sentinel có thể hỏi địa chỉ primary hiện tại:

```bash
redis-cli -p 26379 SENTINEL get-master-addr-by-name mymaster
```

Đây là cách tìm **endpoint dữ liệu** sau failover. Đừng hard-code Redis A là primary vĩnh viễn.

## 10. Ví dụ timeline failover và những cửa sổ không chắc chắn

Một timeline minh họa (không phải SLA):

```text
T0        Primary A mất kết nối
T0 + ?    S1 thấy SDOWN sau down-after-milliseconds
T0 + ?    Quorum xác nhận ODOWN
T0 + ?    Một Sentinel thắng election với majority
T0 + ?    Leader chọn replica B
T0 + ?    B nhận REPLICAOF NO ONE, trở thành primary
T0 + ?    C và các replica khác được cấu hình theo B
T0 + ?    Client discovery cập nhật endpoint B
T0 + ?    A quay lại và theo B
```

**Không nên cộng đơn giản `down-after-milliseconds + failover-timeout` để tính RTO chính xác.** Có những thời gian chờ phụ thuộc heartbeat, network, election, promotion, replica catch-up, client retry và giới hạn quản trị.

### 10.1. Hai góc nhìn RTO

- **Redis-side recovery:** đã có primary mới chấp nhận command và topology hội tụ.
- **Application-side recovery:** Java client đã cập nhật endpoint, connection pool sạch, retry an toàn, endpoint HTTP hoạt động và các request mới thành công.

Hai mốc có thể cách nhau. Chỉ quan sát log `+switch-master` không đủ chứng minh người dùng đã được phục vụ trở lại.

### 10.2. Những thời điểm có thể lỗi tạm thời

- Client vẫn nối tới A nhưng A không truy cập được.
- Client nối tới B quá sớm khi B chưa promote xong.
- Replica chưa chuyển cấu hình, nên một API đọc replica nhận dữ liệu cũ.
- Địa chỉ Sentinel công bố không truy cập được từ mạng ứng dụng do NAT/DNS.
- Retry `INCR` hoặc trừ tồn kho sau timeout bị lặp tác động.
- Network partition kéo dài khiến hai nhánh data khác nhau.

Hãy thiết kế retry có giới hạn, idempotency và metrics end-to-end.

## 11. Sentinel khám phá và báo cáo trạng thái thế nào?

Cổng Sentinel thường dùng là **26379**, khác Redis data port mặc định 6379.

### 11.1. Khám phá primary hiện tại

```bash
redis-cli -h sentinel-host -p 26379 \
  SENTINEL get-master-addr-by-name mymaster
```

Kết quả thường chứa địa chỉ và cổng Redis primary hiện tại được Sentinel biết. Đây không phải guarantee rằng endpoint sẽ sẵn sàng tới vô hạn: topology vẫn có thể đổi ngay sau khi client nhận kết quả.

### 11.2. Truy vấn master, replica và các Sentinel

```bash
redis-cli -h sentinel-host -p 26379 SENTINEL master mymaster
redis-cli -h sentinel-host -p 26379 SENTINEL replicas mymaster
redis-cli -h sentinel-host -p 26379 SENTINEL sentinels mymaster
redis-cli -h sentinel-host -p 26379 SENTINEL CKQUORUM mymaster
```

- `SENTINEL master` cho biết Sentinel đang nghĩ gì về primary được giám sát.
- `SENTINEL replicas` hiển thị các replica Sentinel đã phát hiện, gồm thông tin trạng thái và priority/offset theo phiên bản.
- `SENTINEL sentinels` hiển thị những Sentinel khác mà node này biết.
- `SENTINEL CKQUORUM` hỗ trợ xác minh tình trạng đủ điều kiện quorum/majority để failover trong trạng thái hiện tại.

**Không kết luận cả cụm khỏe chỉ từ một Sentinel** nếu mạng đang chia cắt. Nên hỏi nhiều Sentinel độc lập và đối chiếu với `INFO replication` trên Redis data nodes.

### 11.3. Các sự kiện log thường gặp

| Sự kiện Sentinel | Ý nghĩa khái quát |
| --- | --- |
| `+sdown` | Một Sentinel đánh dấu down chủ quan |
| `-sdown` | Bỏ trạng thái down chủ quan |
| `+odown` | Đủ điều kiện down khách quan đối với primary |
| `+try-failover` | Thử khởi động failover |
| `+elected-leader` | Sentinel được bầu điều phối |
| `+selected-slave` | Đã chọn replica để promote |
| `+promoted-slave` | Replica được quan sát là đã promote |
| `+switch-master` | Chuyển master configuration sang primary mới |
| `+slave-reconf-*` | Các bước cấu hình lại replica |
| `-odown` | Kết thúc trạng thái down khách quan |

Từ ngữ, mức độ chi tiết và thời điểm ghi log có thể thay đổi theo phiên bản. Một sự kiện chưa xuất hiện không tự chứng minh failover không diễn ra; phải xem trạng thái thực, không chỉ grep một dòng.

## 12. Các tham số cấu hình ảnh hưởng lựa chọn và failover

Ví dụ cấu hình Sentinel:

```ini
port 26379

sentinel monitor mymaster 10.20.0.10 6379 2
sentinel down-after-milliseconds mymaster 5000
sentinel failover-timeout mymaster 60000
sentinel parallel-syncs mymaster 1
```

Ví dụ cấu hình replica:

```ini
replicaof 10.20.0.10 6379
replica-priority 100
replica-read-only yes
```

| Tham số | Vai trò | Sai lầm phổ biến |
| --- | --- | --- |
| `sentinel monitor ... quorum` | Xác định primary logic và ngưỡng ODOWN | Hiểu quorum là số Redis replicas |
| `down-after-milliseconds` | Ngưỡng SDOWN cục bộ | Coi là thời gian failover chắc chắn |
| `failover-timeout` | Tham gia timeout/scheduling của quá trình failover | Coi là tổng thời gian RTO tối đa |
| `parallel-syncs` | Giới hạn số replica được cấu hình lại đồng thời | Đặt quá lớn khi primary mới yếu |
| `replica-priority` | Ưu tiên promotion; 0 loại khỏi ứng viên | Hiểu số lớn hơn được ưu tiên |
| `replicaof` | Cấu hình quan hệ replication | Khai báo địa chỉ không thể truy cập trong môi trường thật |
| `replica-read-only` | Chính sách nhận lệnh ghi trên replica | Coi là cơ chế đồng thuận leader |
| `min-replicas-to-write` | Guardrail primary với số replica gần đây | Tưởng là cơ chế synchronous quorum commit |

### 12.1. Sentinel cần ghi lại cấu hình của chính mình

Redis Sentinel duy trì metadata, các Sentinel đã biết và thế hệ cấu hình; nó có thể **viết lại file cấu hình Sentinel** khi trạng thái thay đổi. Vì vậy file config Sentinel phải nằm ở vị trí có quyền ghi phù hợp, không mount read-only một file mà Sentinel cần quản lý.

Trong container/Kubernetes, cần tính tới khả năng ghi config, DNS/IP quảng bá, persistence thích hợp cho trạng thái Sentinel và việc khởi động lại. Một container có đường cấu hình bị khóa có thể gặp lỗi runtime dù ban đầu chạy được.

### 12.2. Địa chỉ NAT, Docker và Kubernetes

Sentinel sử dụng địa chỉ mà các instance thông báo và mà client cần kết nối. NAT, port mapping và IP container riêng có thể khiến:

- Sentinel thấy Redis bằng một IP nội bộ, nhưng Java client ở ngoài container không truy cập được.
- Replica công bố địa chỉ sai làm Sentinel tìm sai endpoint.
- Sentinel không phát hiện đầy đủ các Sentinel khác do địa chỉ announce không phù hợp.

Các tùy chọn như `replica-announce-ip`, `replica-announce-port` và cấu hình announce của Sentinel có thể giúp, nhưng cần đánh giá **đúng topology**. Bài lab dưới đây đặt mọi node trong cùng Docker network và điều khiển bằng `docker exec` để không nhầm đường port mapping host với địa chỉ service discovery.

## 13. Lab Docker: một primary, hai replica, ba Sentinel

Lab dùng Docker CLI và image Redis tương thích (ví dụ `redis:7.4`). Mục tiêu là **quan sát và học**, không phải mẫu production có auth/TLS, phân vùng failure domain, persistence hoặc storage bền vững.

**Điều kiện:** Docker có sẵn; cổng host nếu được map phải trống. Lệnh dưới đây không publish Redis ra Internet; mọi container liên lạc qua một Docker network riêng. Đừng chạy nếu đã có container cùng tên.

### Bước 1. Tạo network

```bash
docker network create redis-sentinel-lab
```

### Bước 2. Khởi tạo Redis primary

```bash
docker run -d --name redis-primary-ha \
  --network redis-sentinel-lab \
  redis:7.4 redis-server --save "" --appendonly no
```

### Bước 3. Tạo hai Redis replica

```bash
docker run -d --name redis-replica-b \
  --network redis-sentinel-lab \
  redis:7.4 redis-server \
  --replicaof redis-primary-ha 6379 \
  --replica-priority 100 \
  --save "" --appendonly no

docker run -d --name redis-replica-c \
  --network redis-sentinel-lab \
  redis:7.4 redis-server \
  --replicaof redis-primary-ha 6379 \
  --replica-priority 100 \
  --save "" --appendonly no
```

Hai replica mặc định nhân bản bất đồng bộ từ primary. Vì lab tắt persistence, dữ liệu có thể mất khi container bị xóa/recreate.

### Bước 4. Tạo ba Sentinel với cấu hình ghi được

Mỗi Sentinel process lắng nghe cổng 26379 trong một container riêng. Lệnh tạo file config **trong container lab**, không đụng file của repository:

```bash
docker run -d --name redis-sentinel-s1 \
  --network redis-sentinel-lab redis:7.4 sh -c \
  'printf "port 26379\nsentinel resolve-hostnames yes\nsentinel monitor mymaster redis-primary-ha 6379 2\nsentinel down-after-milliseconds mymaster 5000\nsentinel failover-timeout mymaster 60000\nsentinel parallel-syncs mymaster 1\n" > /tmp/sentinel.conf; exec redis-server /tmp/sentinel.conf --sentinel'

docker run -d --name redis-sentinel-s2 \
  --network redis-sentinel-lab redis:7.4 sh -c \
  'printf "port 26379\nsentinel resolve-hostnames yes\nsentinel monitor mymaster redis-primary-ha 6379 2\nsentinel down-after-milliseconds mymaster 5000\nsentinel failover-timeout mymaster 60000\nsentinel parallel-syncs mymaster 1\n" > /tmp/sentinel.conf; exec redis-server /tmp/sentinel.conf --sentinel'

docker run -d --name redis-sentinel-s3 \
  --network redis-sentinel-lab redis:7.4 sh -c \
  'printf "port 26379\nsentinel resolve-hostnames yes\nsentinel monitor mymaster redis-primary-ha 6379 2\nsentinel down-after-milliseconds mymaster 5000\nsentinel failover-timeout mymaster 60000\nsentinel parallel-syncs mymaster 1\n" > /tmp/sentinel.conf; exec redis-server /tmp/sentinel.conf --sentinel'
```

**Lưu ý thực hành:**

- Sentinel có thể tự ghi lại `/tmp/sentinel.conf` sau khi khám phá topology; khi xóa container, metadata đó không bền.
- Docker hostname `redis-primary-ha` được phân giải trong cùng network; ba cấu hình đã bật `sentinel resolve-hostnames yes` để Redis Sentinel 7.4 chấp nhận hostname. Với phiên bản cũ hoặc topology khác, cần xác minh hỗ trợ hostname và địa chỉ IP được công bố.
- Nếu có NAT/port mapping hoặc Sentinel tự công bố IP sai, các Sentinel có thể không thấy đủ nhau. Không ép kết luận failover logic sai trước khi kiểm tra discovery.
- Ba container cùng một Docker host **không đại diện ba failure domain thật**.
- Không dùng `docker stop` cho một primary production.

### Bước 5. Kiểm tra Sentinel discovery

```bash
docker exec redis-sentinel-s1 redis-cli -p 26379 \
  SENTINEL get-master-addr-by-name mymaster

docker exec redis-sentinel-s1 redis-cli -p 26379 \
  SENTINEL CKQUORUM mymaster

docker exec redis-sentinel-s1 redis-cli -p 26379 \
  SENTINEL replicas mymaster

docker exec redis-primary-ha redis-cli INFO replication
docker exec redis-replica-b redis-cli INFO replication
docker exec redis-replica-c redis-cli INFO replication
```

Kỳ vọng sau khi topology ổn định:

- Sentinel nhận diện primary và các replica.
- `CKQUORUM` báo đủ điều kiện nếu ba Sentinel đã khám phá và liên lạc đúng.
- Primary thấy hai replica đã kết nối.
- Replica B/C có `master_link_status:up`.

Nếu `CKQUORUM` không đạt, **không tiếp tục cố ép failover**, hãy kiểm tra log Sentinel, hostname và địa chỉ công bố.

## 14. Lab: xem replica selection rồi thực hiện failover có kiểm soát

### 14.1. Chuẩn bị dữ liệu và quan sát tiến độ

```bash
docker exec redis-primary-ha redis-cli SET demo:sentinel:order:1001 pending
docker exec redis-primary-ha redis-cli HSET demo:sentinel:customer:42 name Linh tier gold

docker exec redis-replica-b redis-cli INFO replication
docker exec redis-replica-c redis-cli INFO replication

docker exec redis-replica-b redis-cli GET demo:sentinel:order:1001
docker exec redis-replica-c redis-cli GET demo:sentinel:order:1001
```

Kiểm tra B và C đã bắt kịp trong giới hạn thích hợp trước khi mô phỏng lỗi. Vì replication bất đồng bộ, lần GET đầu tiên có thể còn thiếu nếu lệnh được thực hiện quá sát thời điểm primary ghi.

### 14.2. Chỉnh priority để quan sát lựa chọn (tùy chọn)

Trên lab riêng, bạn có thể đặt C có priority ưu tiên hơn B:

```bash
docker exec redis-replica-b redis-cli CONFIG SET replica-priority 100
docker exec redis-replica-c redis-cli CONFIG SET replica-priority 50
```

Kiểm tra:

```bash
docker exec redis-replica-b redis-cli CONFIG GET replica-priority
docker exec redis-replica-c redis-cli CONFIG GET replica-priority

docker exec redis-sentinel-s1 redis-cli -p 26379 \
  SENTINEL replicas mymaster
```

**Kỳ vọng hợp lý:** Nếu B và C đều đạt điều kiện và thông tin Sentinel đã cập nhật, **C với priority 50** có lợi thế được chọn. Điều này không cam kết tuyệt đối vì khả năng eligible, độ trễ báo cáo và trạng thái thực quyết định bước lọc ban đầu.

### 14.3. Dừng primary trong lab

```bash
docker stop redis-primary-ha
```

Sau đó kiểm tra log và trạng thái Sentinel:

```bash
docker logs --tail 100 redis-sentinel-s1
docker logs --tail 100 redis-sentinel-s2
docker logs --tail 100 redis-sentinel-s3

docker exec redis-sentinel-s1 redis-cli -p 26379 \
  SENTINEL get-master-addr-by-name mymaster

docker exec redis-replica-b redis-cli INFO replication
docker exec redis-replica-c redis-cli INFO replication
```

Quan sát:

1. Một hoặc nhiều Sentinel đánh dấu `+sdown`.
2. Khi đạt quorum, Sentinel có thể ghi `+odown`.
3. Một Sentinel được bầu leader.
4. Replica hợp lệ được chọn và promote.
5. Sentinel cập nhật địa chỉ primary mới.
6. Replica còn lại follow primary mới.

Không đòi hỏi tất cả dòng log xuất hiện tức thời, đúng một thứ tự giữa ba log độc lập hoặc ở đúng cùng một Sentinel.

### 14.4. Ghi lên primary mới

Sau khi xác định **container nào đã có role=master** trong B/C:

```text
Nếu B là primary mới:
  docker exec redis-replica-b redis-cli SET demo:sentinel:order:1001 shipped

Nếu C là primary mới:
  docker exec redis-replica-c redis-cli SET demo:sentinel:order:1001 shipped
```

Trên CLI, chỉ chạy **một lệnh phù hợp** sau khi kiểm tra role. Dữ liệu ví dụ ở trên chỉ minh họa, không phải lệnh shell chạy hai nhánh tự động.

Đọc qua replica còn lại và so `INFO replication` để thấy quá trình bắt kịp. Nếu đọc quá sớm, replica có thể còn stale.

### 14.5. Khởi động lại primary cũ và kiểm tra hội tụ

```bash
docker start redis-primary-ha
docker exec redis-primary-ha redis-cli INFO replication

docker exec redis-sentinel-s1 redis-cli -p 26379 \
  SENTINEL get-master-addr-by-name mymaster
```

**Kỳ vọng:** Sentinel có thể cấu hình A theo primary mới, A trở thành replica. Trường hợp A còn dữ liệu mà B/C không nhận được trước failover, **không giả định Redis sẽ tự merge dữ liệu**.

### 14.6. Dọn tài nguyên lab

Chỉ khi chắc chắn đây là các container/network lab riêng của bạn:

```bash
docker rm -f redis-sentinel-s1 redis-sentinel-s2 redis-sentinel-s3
docker rm -f redis-primary-ha redis-replica-b redis-replica-c
docker network rm redis-sentinel-lab
```

Không dùng lệnh xóa toàn bộ Docker resources hoặc `FLUSHALL` trên môi trường dùng chung.

## 15. Cách xác minh leader chọn replica nào và vì sao

Bài lab không nên dừng ở “có một primary mới”. Hãy thu thập các dữ liệu để giải thích **quyết định lựa chọn**.

### 15.1. Trước failover

Ghi lại đối với từng replica:

```text
replica-priority
replica link status
replication offset
last I/O / down time
SDOWN flags theo Sentinel
run ID
```

Nguồn tham khảo vận hành:

```bash
docker exec redis-sentinel-s1 redis-cli -p 26379 SENTINEL replicas mymaster
docker exec redis-replica-b redis-cli INFO replication
docker exec redis-replica-c redis-cli INFO replication
```

### 15.2. Trong failover

Quan sát log Sentinel với các sự kiện election và selection. Nếu C đã priority 50 nhưng B được promote, **không tự kết luận Sentinel xếp hạng sai**: C có thể đã bị loại vì không đủ khỏe, link quá stale, báo cáo không đủ mới hoặc thông tin tới leader khác thời điểm đo.

### 15.3. Sau failover

Kiểm tra:

- Địa chỉ mới từ `SENTINEL get-master-addr-by-name`.
- `INFO replication` của Redis B/C.
- Các replica khác có đang follow primary mới không.
- Ghi thử chỉ trên primary mới, đọc lại dữ liệu sau khi đã bắt kịp.
- Offset/history sau promotion và khả năng partial/full sync khi A quay lại.

**Một Redis instance có role=master không tự chứng minh toàn bộ Sentinel topology đã hội tụ.** Cần so thông tin discovery từ các Sentinel và kết nối thực của ứng dụng.

## 16. Mất dữ liệu: Sentinel failover và replication bất đồng bộ

Ví dụ:

```mermaid
sequenceDiagram
    participant Client as Java client
    participant A as Primary A
    participant B as Replica B
    participant S as Sentinel quorum
    Client->>A: INCR demo:sentinel:counter
    A-->>Client: 1 (đã trả thành công)
    Note over A,B: Byte replication chưa tới B
    A-xB: A lỗi / network partition
    S->>B: Promote B
    Client->>B: GET demo:sentinel:counter
    B-->>Client: Giá trị cũ
```

**Hiện tượng:** primary A đã trả kết quả ghi cho client, nhưng replica B chưa nhận được lệnh đó. Nếu B được promote, thay đổi có thể không xuất hiện trên primary mới.

Đây là rủi ro có thật của asynchronous replication.

### 16.1. `WAIT` có thể giảm rủi ro nhưng không tạo guarantee tuyệt đối

```redis
SET demo:sentinel:important v2
WAIT 1 1000
```

Hai lệnh phải được gửi **trên cùng client connection** để `WAIT` theo dõi tiến độ ghi trước đó theo ngữ nghĩa Redis. `WAIT 1 1000` chờ tối đa khoảng 1000 ms để ít nhất một replica xác nhận tiến độ replication, rồi trả **số replica đã ACK**.

Những giới hạn:

- `WAIT` không tự rollback `SET` nếu trả 0.
- Replica ACK không có nghĩa đã fsync bền vào disk.
- Failover vẫn có thể chọn một replica khác với replica vừa ACK.
- Không thể kết luận RPO bằng 0 sau mọi loại lỗi.

### 16.2. `min-replicas-to-write` là guardrail, không phải consensus

Cấu hình primary có thể yêu cầu số replica đủ mới để tiếp tục chấp nhận ghi:

```ini
min-replicas-to-write 1
min-replicas-max-lag 10
```

Nếu không có replica đáp ứng điều kiện, primary có thể từ chối ghi. Cơ chế này có thể giảm thời gian primary bị cô lập tiếp tục nhận write, nhưng **không chờ quorum đồng bộ cho từng command**.

Đánh đổi: hệ thống có thể từ chối ghi khi primary vẫn chạy nhưng mất replica; đây là lựa chọn giữa rủi ro dữ liệu và availability cần được đặt rõ trong SLA.

### 16.3. Vì sao đọc từ replica còn khó hơn sau failover?

Ngay sau promote, các replica khác có thể đang đổi primary, nạp RDB hoặc còn lag. Một API đọc replica có thể trả dữ liệu cũ dù đường ghi mới đã phục hồi.

Nên có chính sách:

- Request cần **read-your-writes**: đọc primary hoặc dùng version/đảm bảo phù hợp.
- Request chỉ hiển thị thống kê: có thể chấp nhận replica stale trong một thời gian giới hạn.
- Khi topology đổi: tạm đánh dấu những read path chưa xác minh là không đáng tin, rồi phục hồi sau health check.

## 17. Split-brain: hai nhánh primary có thể tồn tại tạm thời

Giả sử primary A bị phân vùng mạng với đa số Sentinel, nhưng vẫn còn kết nối với một nhóm ứng dụng. Phần còn lại của hệ thống đủ quorum/majority để promote B.

```text
             Partition
                |
Apps X ->  A (primary cũ)  ||  Sentinel majority -> promote B
                             ||
Apps Y -----------------------------> B (primary mới)
```

Trong một khoảng, hai nhóm ứng dụng có thể ghi tới **hai node khác nhau**. Sentinel không trực tiếp khóa hoặc tắt process A trên phần mạng nó không tiếp cận được.

Sau khi mạng khôi phục, A thường sẽ được cấu hình thành replica của B. Những ghi vào A mà B chưa nhận có thể biến mất khỏi lịch sử dữ liệu mới.

### 17.1. Giảm rủi ro split-brain

- Triển khai Sentinel ở failure domains phù hợp để không dễ đưa ra kết luận sai vì một lỗi network đơn lẻ.
- Sử dụng client hiểu Sentinel và **không ghim IP primary cũ**.
- Áp dụng `min-replicas-to-write` và `min-replicas-max-lag` khi phù hợp.
- Dùng idempotency/transaction ID ở nghiệp vụ để nhận diện write trùng hoặc thiếu.
- Thiết kế nguồn dữ liệu bền vững nếu không chấp nhận mất một số ghi.
- Theo dõi các epoch, sự kiện promote, mạng phân vùng và trạng thái primary từ nhiều góc nhìn.

Không tuyên bố Redis Sentinel tự bảo đảm **strict serializability** hay fencing token ở tất cả client; cần cơ chế thích hợp nếu hệ thống đòi tính chất mạnh đó.

## 18. Java Lettuce: khám phá primary thông qua Sentinel

Một ứng dụng Java nên dùng client có hỗ trợ **Sentinel master discovery**, không chỉ hỏi Sentinel một lần khi startup rồi giữ mãi một IP.

Ví dụ với Lettuce/Java 17:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.time.Duration;

public final class SentinelRedisExample {
    public static void main(String[] args) {
        RedisURI uri = RedisURI.Builder
                .sentinel("sentinel1.internal", 26379, "mymaster")
                .withSentinel("sentinel2.internal", 26379)
                .withSentinel("sentinel3.internal", 26379)
                .withTimeout(Duration.ofSeconds(3))
                .build();

        RedisClient client = RedisClient.create(uri);

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String key = "demo:sentinel:java:counter";
            Long updated = redis.incr(key);

            System.out.println("Counter = " + updated);
            System.out.println("Redis key = " + redis.get(key));
        } finally {
            client.shutdown();
        }
    }
}
```

**Lưu ý:**

- `sentinel1.internal`, `sentinel2.internal`, `sentinel3.internal` là **hostname minh họa**; phải thay bằng các endpoint có thể truy cập từ Java service.
- `mymaster` là **tên logical master** đã dùng trong `sentinel monitor`, không phải hostname Redis.
- Tùy phiên bản Lettuce, API builder/connection/reconnect có khác biệt; cần test dependency thật trong dự án.
- Ví dụ chỉ minh họa discovery và một operation đơn, **không phải ứng dụng HA hoàn chỉnh**. Không có cơ chế idempotency hay retry business.
- Sentinel discovery và reconnect không làm `INCR` trở thành **exactly-once**. Nếu client timeout sau gửi lệnh, giá trị đã có thể tăng.
- Client phải xác minh Redis node mới đã sẵn sàng phục vụ, không giữ mãi connection cũ không hợp lệ sau role switch.

### 18.1. Không tự retry mọi write khi có lỗi mạng

Tình huống:

```text
Java gửi INCR tới A
A thực thi nhưng response bị mất
Sentinel promote B
Java reconnect rồi retry INCR
```

Ứng dụng **không biết chắc** lần ghi đầu đã thực thi và có được nhân bản sang B hay chưa. Retry có thể tạo trùng tác động hoặc làm mất tác động tùy nhánh dữ liệu được chọn.

Với cập nhật đơn hàng, điểm thưởng hoặc tồn kho, cần **business operation ID** và lưu trạng thái xử lý đủ bền để đối soát. Không suy ra rằng “client tự reconnect” đồng nghĩa “mỗi write đúng một lần”.

### 18.2. Read routing khi có replica

Một số client hỗ trợ đọc từ replica hoặc chính sách ưu tiên đọc, nhưng cần kiểm thử:

- Sau failover, replica nào đã theo primary mới?
- Có replica đang full sync hoặc bị lag không?
- API cần read-your-writes hay chấp nhận eventual consistency?
- Driver có tự chuyển hướng khi endpoint cũ bị demote không?

Không mở kết nối tới replica bằng danh sách IP cố định mà không có quản lý topology rồi coi nó tương đương discovery qua Sentinel.

## 19. Bảo mật: Sentinel cũng là thành phần cần bảo vệ

Sentinel quản lý việc ai trở thành primary, nên cổng quản trị của nó là tài sản nhạy cảm.

### 19.1. Các yêu cầu chính

1. Chỉ mở cổng Sentinel/Redis tới mạng tin cậy.
2. Thiết lập xác thực giữa Sentinel và Redis data node phù hợp Redis ACL và chính sách công ty.
3. Dùng TLS khi mô hình mạng và Redis deployment yêu cầu.
4. Không nhúng password vào source code hoặc commit file cấu hình chứa secret.
5. Bảo vệ quyền chạy lệnh Sentinel administrative hoặc Redis `REPLICAOF`.
6. Kiểm tra `announce-ip`/hostname để không công bố endpoint nội bộ không thể truy cập hoặc endpoint công khai ngoài ý muốn.
7. Giám sát các thay đổi Sentinel configuration, promote và kết nối không mong đợi.
8. Có kế hoạch xoay secret mà không làm mất giám sát/replication.

### 19.2. Authentication và ACL

Redis có thể dùng ACL user cho Sentinel khi giám sát primary và điều khiển replica. Tùy phiên bản:

```ini
sentinel auth-user mymaster sentinel-svc
sentinel auth-pass mymaster <secret-from-secret-manager>
```

Đây là **mẫu cấu hình**, không phải bộ ACL đầy đủ. Sentinel còn giao tiếp với các Sentinel khác và ứng dụng quản trị; các quyền cần thiết và cách cung cấp secret phải được kiểm tra đúng phiên bản/triển khai.

**Không** để ví dụ secret thẳng trong repo hoặc dán password thật vào log. Trong môi trường managed Redis, các thao tác cấu hình có thể phải làm qua API nhà cung cấp.

## 20. Quan sát quá trình failover: metric và log

Một dashboard HA tốt phải nhìn từ **Sentinel**, **Redis data nodes** và **Java applications**.

| Nhóm | Metric / tín hiệu | Điều cần xác minh |
| --- | --- | --- |
| Sentinel connectivity | Số Sentinel online/known | Có đạt majority? |
| Failure detection | SDOWN/ODOWN, down duration | Sự cố thật hay network hiccup? |
| Leader election | Epoch, leader, số lần retry | Có bầu được leader không? |
| Candidate selection | Priority, offset, eligibility | Replica nào được chọn và vì sao? |
| Promotion | `+selected-slave`, `+promoted-slave` | Đã promote thật chưa? |
| Topology | `+switch-master`, primary address | Client đang dùng endpoint nào? |
| Replication | `INFO replication`, link/offset/backlog | Replica khác đã bắt kịp chưa? |
| Resources | Redis CPU, memory, RDB sync/network | Failover làm tăng tải không? |
| Client recovery | Connection errors, reconnect count/time | Application RTO thực tế? |
| User impact | p95/p99 HTTP latency, error rate | Người dùng bị ảnh hưởng bao lâu? |
| Correctness | Operation ID, stale reads, audit/reconciliation | Có mất hoặc trùng write không? |

### 20.1. Các lệnh chẩn đoán quan trọng

```bash
redis-cli -h sentinel-host -p 26379 SENTINEL master mymaster
redis-cli -h sentinel-host -p 26379 SENTINEL replicas mymaster
redis-cli -h sentinel-host -p 26379 SENTINEL sentinels mymaster
redis-cli -h sentinel-host -p 26379 SENTINEL CKQUORUM mymaster
redis-cli -h redis-primary-host INFO replication
redis-cli -h redis-replica-host INFO replication
redis-cli -h redis-node-host ROLE
redis-cli -h redis-node-host INFO memory
redis-cli -h redis-node-host SLOWLOG GET 10
```

Không chạy lệnh giả định Redis primary vẫn ở địa chỉ cũ khi đang failover. Trước hết hỏi Sentinel về địa chỉ primary logic rồi mới quan sát node phù hợp.

### 20.2. Cảnh báo cần thiết

- Không đạt quorum hoặc majority sau khi deployment.
- ODOWN xuất hiện nhưng **không có ứng viên replica hợp lệ**.
- Replica được promote có replication lag cao hơn ngưỡng nghiệp vụ.
- Nhiều vòng failover trong thời gian ngắn.
- Primary mới đã lên nhưng Java request vẫn lỗi kéo dài.
- Một nhóm ứng dụng còn gửi write tới primary cũ.
- Replica khác liên tục full sync vì backlog không đủ hoặc lệch lịch sử.
- Primary không có replica đủ mới và `min-replicas-to-write` bắt đầu chặn write.
- RPO/RTO vượt ngưỡng thỏa thuận.

## 21. Lỗi phổ biến và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Sentinel thấy `SDOWN` nhưng không failover | Chỉ có nhận định cục bộ, chưa ODOWN | Kiểm tra quorum và network giữa Sentinel |
| Có `ODOWN` nhưng chưa promote | Không đủ majority/election hoặc không có replica hợp lệ | `CKQUORUM`, log election, `SENTINEL replicas` |
| Replica có offset lớn nhất không được chọn | Priority khác hoặc replica bị loại vì stale/down | So priority, eligibility và log leader |
| Mọi replica có `replica-priority 0` | Không có ứng viên promote | Đặt priority dương cho ít nhất một replica phù hợp |
| Failover xong nhưng client vẫn ghi tới A | Client hard-code địa chỉ/connection cũ | Dùng Sentinel-aware client và reconnect/re-discovery |
| Sentinel trả IP không truy cập được | NAT, Docker hostname hoặc announce sai | Điều chỉnh address announce và network reachability |
| Một Sentinel tự thấy down khi các Sentinel khác thấy khỏe | Network partition tại Sentinel đó | Đối chiếu SDOWN với ODOWN, không tự promote |
| Quorum 2 trong 5 Sentinel nhưng chỉ còn 2 online | Có thể không đủ majority bầu leader | Kiểm tra điều kiện election, không chỉ quorum |
| Sau failover Redis B chưa có lệnh vừa ghi | Async replication lag | Phân tích RPO, WAIT và business reconciliation |
| Replica khác tải RDB lớn sau promotion | Không còn replication history tương thích | Kiểm tra replid/offset/backlog, tài nguyên sync |
| Application retry làm INCR hai lần | Timeout không rõ lệnh đã chạy chưa | Idempotency operation ID, đối soát |
| Failover lặp do primary chập chờn | Ngưỡng quá nhạy hoặc network không ổn định | Kiểm tra down-after, timeout, hạ tầng |
| Sentinel không ghi được config | File hệ thống read-only/permission | Cấp writable config path theo chính sách |
| Sentinel không khám phá đủ peers | Lỗi announce-IP, hostname, port, ACL | So log cả ba Sentinel, xác minh discovery |
| Primary cũ trở lại nhưng dữ liệu có ghi khác | Split-brain khi A bị cô lập | Đối soát dữ liệu, tránh tin tự merge |
| Client chỉ hỏi một Sentinel chết | Không có nhiều discovery endpoint | Cấu hình nhiều Sentinel address |
| Replica bị treo vì disk/RAM khi resync | Full sync cần tài nguyên | Giám sát RDB, COW, memory, network |
| HA “thành công” nhưng p99 HTTP vẫn cao | Reconnect/backoff/cache stale | Đo recovery ở Java và end-to-end |

## 22. Case study: lựa chọn replica và RPO trong failover

Một hệ thống có một primary và ba replica, ba Sentinel giám sát với quorum 2. Dữ liệu là bộ đếm đơn hàng. Khi primary ngừng phản hồi, Sentinel có các số liệu giả định sau:

| Node | Priority | Offset | Độ sẵn sàng | Ghi chú |
| --- | ---: | ---: | --- | --- |
| B | 100 | 12.500.000 | Đủ điều kiện | Cùng datacenter với phần lớn client |
| C | 50 | 12.480.000 | Đủ điều kiện | Ưu tiên primary mới theo chính sách |
| D | 0 | 12.520.000 | Đủ điều kiện | Replica chỉ để đọc, cấm promote |

### 22.1. Ai được ưu tiên?

**C** có priority 50, thấp hơn B (100), nên có lợi thế theo thứ tự xếp hạng; D dù offset cao nhất cũng không được promote vì priority 0.

### 22.2. Chọn C có thể mất thêm dữ liệu không?

**Có thể.** Nếu C thiếu một số byte lệnh mà B đã nhận, một số update có thể không tồn tại trên primary mới. Việc có mất **bao nhiêu dữ liệu nghiệp vụ thực sự** cần đối chiếu lịch sử replication và version/operation ID; chênh offset không thể trực tiếp quy đổi thành “20.000 đơn hàng bị mất”.

### 22.3. Nếu C gặp lỗi trong lúc Sentinel chuẩn bị promote?

Sentinel có thể phải chọn lại ứng viên hoặc thử failover khác theo thuật toán/timeout, tùy trạng thái. B chỉ trở thành lựa chọn tốt nhất khi C không còn được chọn hoặc quy trình tiến triển theo logic tương ứng.

### 22.4. Có nên đặt B priority 50 để ưu tiên tiến độ dữ liệu hơn không?

Priority thường phản ánh **mục tiêu promotion cố định** (vị trí, năng lực, ràng buộc tổ chức). Offset mới hơn thay đổi theo thời gian. Nếu mong giảm RPO, đừng chỉ đổi priority mỗi khi đo offset; cần tăng độ mới replica, network, persistence, chính sách ghi, giám sát và dùng election/replica eligibility phù hợp.

### 22.5. Bài học thiết kế

Việc lựa chọn replica không có một tiêu chí tốt nhất cho mọi ứng dụng. Cần phối hợp **khả năng vận hành như primary**, **độ mới dữ liệu**, **failure domains** và **RPO/RTO**. Hãy đo cả những gì Sentinel quyết định và hệ quả với ứng dụng.

## 23. Bài tập tự kiểm tra có đáp án

**Câu 1.** Trong ba Sentinel, chỉ S1 thấy primary A down, S2/S3 còn kết nối được. Failover có bắt đầu chắc chắn không?

**Đáp án:** Không. S1 có thể đánh dấu SDOWN nhưng chưa chắc đạt ODOWN với quorum, và một Sentinel đơn lẻ không tự có đủ phiếu majority.

**Câu 2.** Quorum của `sentinel monitor` là 2. Có phải phải có đúng hai Redis replica không?

**Đáp án:** Không. Quorum nói về **số Sentinel đồng thuận** primary đã xuống, không phải số replica.

**Câu 3.** Nhóm 5 Sentinel có quorum 2, còn hai Sentinel hoạt động. Có chắc failover được không?

**Đáp án:** Không. Majority của năm là ba, vì vậy riêng hai Sentinel thường không đủ quyền election, dù có thể đáp ứng ngưỡng quorum ODOWN.

**Câu 4.** Replica B priority 100 offset 950.000; C priority 50 offset 900.000; cả hai hợp lệ. Ai được ưu tiên?

**Đáp án:** C được ưu tiên theo priority thấp hơn trước khi so offset. Nếu cùng priority, offset cao hơn thường là tiêu chí tiếp theo.

**Câu 5.** `replica-priority 0` có làm replica dừng nhận dữ liệu không?

**Đáp án:** Không. Nó ngăn replica được chọn để promote trong Sentinel failover, không tắt replication.

**Câu 6.** Nếu replica B có offset lớn nhất nhưng đã mất liên lạc với primary quá lâu, Sentinel nhất định chọn B không?

**Đáp án:** Không. Sentinel lọc eligibility/freshness trước khi xếp hạng.

**Câu 7.** Sentinel đã ghi `+switch-master`, có thể kết luận Java API đã phục hồi hoàn toàn không?

**Đáp án:** Không. Cần kiểm tra discovery, reconnect, Redis role, request success, p95/p99 và tình trạng dữ liệu.

**Câu 8.** Primary A trả OK cho một `SET`; ngay sau đó A chết và replica B được promote. Ghi đó có thể mất không?

**Đáp án:** Có. Replication bất đồng bộ có thể khiến B chưa nhận lệnh. `WAIT` giúp giảm rủi ro trong một số điều kiện nhưng không bảo đảm RPO 0 sau mọi lỗi.

**Câu 9.** Tại sao A cũ không tự trở thành primary lại khi hồi phục?

**Đáp án:** Sentinel đã chọn topology mới. A có thể được cấu hình thành replica của primary mới để tránh duy trì hai nhánh primary, nhưng dữ liệu chỉ trên A có thể không được merge.

**Câu 10.** Có thể dùng `SENTINEL get-master-addr-by-name` làm nơi gửi lệnh `INCR` trực tiếp không?

**Đáp án:** Không. Sentinel trả **địa chỉ primary**; client phải kết nối tới Redis data node đó rồi gửi lệnh dữ liệu.

**Câu 11.** Trong Docker lab, tất cả Redis và Sentinel chạy cùng một host. Có phải đã đạt HA production đa vùng không?

**Đáp án:** Không. Host là single point of failure. Lab chỉ giúp quan sát cơ chế, không thay chiến lược failure domains và durability.

**Câu 12.** Vì sao `failover-timeout 60000` không có nghĩa RTO ứng dụng chính xác là 60 giây?

**Đáp án:** Failover có nhiều pha và client còn phải reconnect; timeout là tham số của thuật toán, không phải tổng thời gian đảm bảo.

**Câu 13.** Một client timeout sau khi gửi `INCR` tới A. Sau failover, có nên tự retry mù trên B không?

**Đáp án:** Không. Trạng thái lệnh đầu không chắc; cần cơ chế idempotency/đối soát.

**Câu 14.** Replica đã được promote thành primary mới. Các replica khác có tự giữ lịch sử như trước không?

**Đáp án:** Không mặc định. Chúng cần cấu hình theo primary mới; PSYNC có thể partial nếu lịch sử/offset/backlog tương thích, ngược lại phải full sync.

## 24. Checklist triển khai production

Trước khi triển khai Redis Sentinel cho dịch vụ Java:

1. **Vai trò:** hiểu Sentinel quản lý HA, không phân mảnh keyspace và không thay backup.
2. **Topology:** có đủ Sentinel độc lập (thường 3 hoặc 5), cùng số liệu/configuration phù hợp.
3. **Quorum/majority:** đã kiểm tra `CKQUORUM` và hành vi khi mất một Sentinel hoặc mất một vùng mạng?
4. **SDOWN/ODOWN:** `down-after-milliseconds` được đo theo mạng thực, tránh promote vì jitter ngắn.
5. **Election:** đã hiểu leader là Sentinel và cần majority, không phải replica offset cao nhất tự lên primary?
6. **Replica selection:** mọi replica có `replica-priority` được định nghĩa theo mục tiêu placement/RPO?
7. **Eligibility:** đã kiểm tra link/offset/last I/O/freshness và trường hợp không có replica hợp lệ?
8. **Failover:** đã thử stop primary trên staging, theo dõi `+switch-master` và cấu hình lại replica?
9. **Old primary:** đã thử đưa primary cũ quay lại và xác minh nó không tiếp tục làm primary trái topology?
10. **Persistence:** RDB/AOF và backup độc lập đáp ứng RPO/RTO; không coi Sentinel tự bảo vệ mọi write.
11. **Consistency:** đã xác định API nào cần read-your-writes, cơ chế `WAIT` và giới hạn?
12. **Split-brain:** có guardrail `min-replicas-to-write` nếu phù hợp và có business reconciliation?
13. **Client:** Java dùng Sentinel-aware endpoints, không hard-code primary cũ hoặc connection pool cố định.
14. **Retry:** lệnh không idempotent có operation ID và xử lý kết quả không xác định?
15. **Addressing:** Sentinel/replica announce address hoạt động trong NAT/VM/Kubernetes deployment?
16. **Bảo mật:** ACL, TLS, credentials/secret và quyền quản trị Sentinel/Redis được giới hạn.
17. **Tài nguyên:** primary mới đủ RAM/CPU/network, replica full sync không làm hệ thống cạn headroom?
18. **Đồng bộ:** theo dõi replication offset/backlog và thời gian các replica còn lại catch up.
19. **Observability:** đo Sentinel election/promotion và Java/application recovery end-to-end.
20. **Drill:** mô phỏng failure domain, mất một Sentinel, ngắt network và trường hợp không có ứng viên.
21. **Configuration management:** Sentinel config được ghi lại đúng quyền và không bị mất sau restart.
22. **Rollback/recovery:** có runbook xử lý failover lỗi, không làm `REPLICAOF NO ONE` thủ công tùy tiện.

## 25. Ghi nhớ

- **Sentinel failover có nhiều pha:** phát hiện `SDOWN` → đạt `ODOWN` theo quorum → bầu leader có majority → chọn replica → promote → cấu hình lại các replica → công bố primary mới.
- **Quorum khác majority.** Đủ ý kiến để kết luận primary down không đồng nghĩa đã có quyền thực hiện failover.
- **Chọn replica cần lọc điều kiện trước:** replica không khỏe, stale hoặc có `replica-priority 0` không phải ứng viên hợp lệ.
- **Trong các replica hợp lệ**, priority nhỏ hơn được ưu tiên; nếu bằng thì offset lớn hơn, rồi dùng run ID để phân xử.
- **Offset lớn hơn không tự tạo cam kết RPO 0.** Sentinel vẫn dùng replication bất đồng bộ và primary đã trả OK có thể chết trước khi replica nhận ghi.
- **Leader là Sentinel**, **primary mới là Redis replica được promote**; hai vai trò khác nhau.
- **`REPLICAOF NO ONE`** là thao tác promotion về phía Redis; ứng dụng không nên tự thực hiện thay Sentinel trong failover bình thường.
- **Primary cũ quay lại thường sẽ trở thành replica**; Redis không tự merge hai lịch sử ghi khác nhau do split-brain.
- **Client cần Sentinel discovery và reconnect**, không giữ một IP primary cố định qua failover.
- **`WAIT` và `min-replicas-to-write` có ích nhưng không biến failover thành đồng bộ mạnh tuyệt đối**.
- **Đo HA từ góc nhìn ứng dụng:** một primary mới trong Sentinel log không đủ; cần request success, p99, stale-read rate và reconciliation.

Thiết kế Sentinel hiệu quả không nằm ở việc “promote nhanh nhất bằng mọi giá”. Nó cần **chọn replica vừa đủ điều kiện vừa phù hợp ưu tiên dữ liệu/vị trí**, tránh quyết định từ một Sentinel đơn lẻ, đưa toàn bộ topology về một primary rõ ràng, rồi **giúp ứng dụng hội tụ an toàn** khi network, replication và kết quả ghi có thể không hoàn toàn đồng nhất.

### Tài liệu tham khảo Redis

- [Redis Sentinel high availability](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)
- [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis WAIT](https://redis.io/docs/latest/commands/wait/)
- [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)

