# Kiểm thử chuyển đổi, khôi phục và xác minh sau sự cố với Redis Sentinel

Một hệ thống Redis dùng **primary** để ghi và **replica** để nhân bản có thể hoạt động ổn định nhiều tháng nhưng vẫn thất bại đúng lúc primary ngừng phản hồi: Sentinel không đạt quorum, replica không đủ điều kiện được nâng vai trò, Java vẫn kết nối IP cũ, hoặc primary cũ quay trở lại và nhận ghi ngoài ý muốn. Vì vậy, **có ba Sentinel và một replica** chưa đồng nghĩa với việc đã kiểm chứng khả năng chịu sự cố.

Bài này xây dựng một quy trình **diễn tập failover có thể quan sát và có tiêu chí đạt/không đạt**: kiểm tra trước khi gây lỗi; tạo sự cố trên Redis lab cô lập; theo dõi quá trình Sentinel đánh dấu `SDOWN`, `ODOWN`, bầu leader và quảng bá primary mới; xác minh dữ liệu, đường ghi và client Java; đưa node cũ trở lại dưới vai trò replica; cuối cùng đo RTO/RPO và đối soát những thay đổi có thể thiếu.

Đây là bài thuộc chương **Sentinel** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`, nơi Redis được dùng cho cache, counter, cấu trúc dữ liệu, giao dịch, replication, Java client và chẩn đoán vận hành. Các nguyên tắc áp dụng cho **Redis primary–replica được Sentinel điều phối**, **không phải cơ chế failover của Redis Cluster**.

**Ranh giới an toàn:** Những lệnh gây lỗi, dừng container hoặc thay đổi topology trong bài **chỉ dành cho môi trường lab sở hữu riêng**. Không chạy trên production, môi trường dùng chung hoặc instance có dữ liệu khách hàng. Nội dung minh họa là hướng dẫn để người học tự thực hành, **không phải kết quả đã được thực thi khi biên soạn**.

## 1. Phân biệt failover, recovery, failback và hậu kiểm

| Khái niệm | Nghĩa | Câu hỏi kiểm chứng |
| --- | --- | --- |
| **Failure detection** | Nhận ra primary không còn đáp ứng đủ tin cậy | Sentinel có phát hiện đúng? Có phát hiện nhầm? |
| **Failover** | Sentinel phối hợp nâng một replica thành primary mới | Có đủ quorum, đa số phiếu và ứng viên hợp lệ không? |
| **Client recovery** | Ứng dụng tìm primary mới, nối lại và tiếp tục thao tác | Java có tự bỏ connection cũ không? |
| **Node reintegration** | Node primary cũ trở lại, thường được cấu hình theo primary mới | Node cũ có ngừng nhận ghi trái phép không? |
| **Failback** | Chủ động chuyển vai trò trở lại node cũ nếu có lý do | Có cần làm không? Ai phê duyệt và kiểm tra dữ liệu? |
| **Post-incident verification** | Xác minh dữ liệu, replication, availability, log và business effect | Có phát sinh mất ghi, ghi trùng hoặc trạng thái lệch không? |

**Failover và failback không giống nhau.** Trong Sentinel, khi replica R được nâng thành primary mới, node P cũ quay lại thường phải trở thành **replica của R**, chứ không mặc nhiên lấy lại vai trò primary chỉ vì hostname của nó chứa chữ `primary`.

Một bài diễn tập thành công phải kiểm chứng cả **data plane** (GET/SET/INCR trên Redis thật) lẫn **control plane** (đánh giá và quảng bá topology từ Sentinel), không chỉ nhìn log có dòng `+switch-master`.

## 2. Mô hình triển khai và ranh giới của Sentinel

```mermaid
flowchart TD
    A["Java client / worker"] -->|"Sentinel discovery"| S1["Sentinel S1"]
    S1 <-->|"HELLO / election"| S2["Sentinel S2"]
    S1 <-->|"HELLO / election"| S3["Sentinel S3"]
    A -->|"Ghi vào primary được tìm thấy"| P["Redis P: primary ban đầu"]
    P -->|"Replication async"| R["Redis R: replica ban đầu"]
    S1 -.->|"Giám sát"| P
    S1 -.->|"Giám sát"| R
    S2 -.->|"Giám sát"| P
    S3 -.->|"Giám sát"| P
```

Một topology tối thiểu để **thử chuyển vai trò** gồm:

- 1 Redis primary P.
- 1 Redis replica R.
- 3 Redis Sentinel S1, S2, S3, giám sát cùng tên nhóm (ví dụ `learning-primary`), quorum 2.
- Một client thử nghiệm đóng vai trò ứng dụng Java, hỏi Sentinel về primary thay vì pin cứng IP của P.

**Giới hạn:** Khi R được nâng làm primary, topology chỉ còn **một node Redis data đang hoạt động** cho tới lúc P quay trở lại hoặc có replica mới. Failover thành công **không có nghĩa redundancy đã được khôi phục**.

Để đánh giá HA production, Sentinel phải nằm ở những **failure domain độc lập** (máy/zone khác nhau). Ba container Sentinel trên cùng một Docker host trong bài lab chỉ minh họa cơ chế đồng thuận, **không thử được trường hợp mất cả host**.

## 3. Đặt mục tiêu RTO, RPO và tiêu chí PASS trước khi thử

Một bài diễn tập không nên dừng ở câu “cuối cùng Redis có thể ghi được”. Cần đo:

- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận được để ứng dụng thực sự hoạt động trở lại.
- **RPO (Recovery Point Objective):** phạm vi dữ liệu đã xác nhận trước sự cố mà nghiệp vụ có thể chấp nhận mất.
- **Detection time:** từ lúc tạo lỗi tới khi Sentinel phát hiện `SDOWN`.
- **Election/promotion time:** thời gian đến khi chọn replica, nâng vai trò và công bố endpoint mới.
- **Client recovery time:** thời gian Java bỏ endpoint cũ, refresh topology và có write thành công trên primary mới.

Ví dụ **chỉ là giả định để lập kế hoạch**, không phải SLA mặc định của Redis:

| Tiêu chí | Ngưỡng thử nghiệm minh họa | Cách chứng minh |
| --- | --- | --- |
| Discovery trước sự cố | 3 Sentinel biết nhau, `CKQUORUM` đạt | Hỏi từ nhiều Sentinel |
| Replica trước sự cố | Link up, sync không đang chạy, đã thấy marker | `INFO replication`, `GET` |
| Phát hiện primary ngừng hoạt động | Trong khoảng cửa sổ quan sát do bài test định nghĩa | Timestamp `+sdown`/`+odown` |
| Có primary mới | Một Redis data node trả `ROLE master` | `ROLE` và `GET-MASTER-ADDR-BY-NAME` |
| RTO ứng dụng | Ví dụ không quá 30–60 giây trong lab | Thời điểm lỗi tới lệnh nghiệp vụ thành công đầu tiên |
| RPO | Không mất marker đã xác nhận trên replica trước khi dừng P | So sánh readback marker |
| Node cũ khi quay lại | Trở thành replica, không tiếp tục giữ hai primary | `ROLE`, `INFO replication`, route ghi |
| Hậu kiểm | Không còn cảnh báo quorum, replication hoạt động | `CKQUORUM`, offsets, health/metrics |

Trong production, giá trị RTO/RPO phải do **nghiệp vụ và vận hành** chấp nhận. Redis replication là **bất đồng bộ**, nên RPO bằng 0 **không tự được đảm bảo** chỉ vì có Sentinel và replica.

### Lập mốc thời gian đủ chính xác

```text
T0: lệnh ghi cuối cùng được ứng dụng xác nhận
T1: bắt đầu cố tình dừng primary trong lab
T2: Sentinel ghi +sdown
T3: Sentinel ghi +odown
T4: xuất hiện +switch-master hoặc sự kiện promotion hoàn tất
T5: Java ghi thành công trên primary mới
T6: node cũ tham gia lại dưới vai trò replica
```

Ví dụ cách đo:

\[
RTO_{\text{ứng dụng}} \approx T5-T1
\]

**Không lấy `T4-T1` làm RTO đầy đủ** nếu Java vẫn chưa ghi/đọc được. Ngược lại, đừng suy luận latency thực bằng cách so timestamp trên hai host chưa đồng bộ đồng hồ. Khi đo trên nhiều máy, cần đồng bộ clock (NTP) hoặc dùng monotonic clock cho các khoảng trong một process.

## 4. Preflight: phải có topology khỏe trước khi gây lỗi

Trước khi diễn tập, tất cả điều kiện sau cần được xác minh:

1. S1, S2, S3 giám sát **cùng tên master** và đúng endpoint P.
2. `SENTINEL CKQUORUM learning-primary` đạt từ các Sentinel còn hoạt động, không chỉ một node vừa boot.
3. Mỗi Sentinel đã khám phá các peer; `SENTINEL SENTINELS` trên S1 thông thường thấy S2 và S3.
4. Primary có replica R `online`, R báo `master_link_status:up`, không trong full sync.
5. Dữ liệu test đã xuất hiện trên R; có thể dùng `WAIT` **trên cùng connection** với lệnh ghi để quan sát ACK.
6. R có cấu hình phù hợp để ứng cử: liên lạc được, không bị đánh dấu `s_down`, priority khác 0 nếu cần.
7. Java dùng **Sentinel-aware discovery** hoặc test client đã có cơ chế hỏi primary mới.
8. Log, metric, giờ hệ thống, alert và vị trí backup đã sẵn sàng; có người/biện pháp dừng diễn tập.
9. Đã xác nhận đây là tài nguyên lab riêng; không có traffic khách hàng và không mở port Redis ra Internet.

Các lệnh đọc trạng thái từ Sentinel:

```redis
PING
SENTINEL MASTERS
SENTINEL MASTER learning-primary
SENTINEL REPLICAS learning-primary
SENTINEL SENTINELS learning-primary
SENTINEL CKQUORUM learning-primary
SENTINEL GET-MASTER-ADDR-BY-NAME learning-primary
INFO sentinel
```

Trên **Redis data node**, không phải cổng Sentinel:

```redis
ROLE
INFO replication
INFO persistence
```

**Preflight không đạt → không gây sự cố.** Nếu replica chưa đồng bộ hoặc quorum chưa đủ, việc dừng primary có thể tạo outage kéo dài mà không kiểm chứng được điều gì về hành vi HA mong muốn.

## 5. Hiểu chính xác SDOWN, ODOWN và bầu leader

Sentinel có hai mức nhận định:

- **SDOWN (Subjectively Down):** một Sentinel tự đánh giá node không đáp ứng trong khoảng `down-after-milliseconds`.
- **ODOWN (Objectively Down):** một Sentinel nhận đủ số Sentinel đánh giá **primary** down theo `quorum`.

Nhận định ODOWN **không đồng nghĩa** quá trình chuyển vai trò đã hoàn tất. Các Sentinel còn cần điều kiện bầu **leader cho epoch failover** và replica đủ điều kiện.

```mermaid
flowchart TD
    A["P ngừng phản hồi"] --> B["S1: SDOWN sau timeout"]
    B --> C["S1 hỏi S2/S3 về P"]
    C --> D{"Đủ quorum 2?"}
    D -->|"Không"| E["Chưa ODOWN; điều tra mạng"]
    D -->|"Có"| F["ODOWN"]
    F --> G{"Có đủ đa số để ủy quyền leader?"}
    G -->|"Không"| H["Chưa failover; cảnh báo thiếu quyền bầu"]
    G -->|"Có"| I{"Có replica hợp lệ?"}
    I -->|"Không"| J["Không thể promote"]
    I -->|"Có"| K["Chọn R, promote, quảng bá primary mới"]
```

Với ba Sentinel và quorum 2, thông thường phải có **hai Sentinel đồng thuận** để ODOWN và **đa số hai trong ba** để ủy quyền leader. Với năm Sentinel quorum 2, hai ý kiến có thể đủ ODOWN nhưng **không đủ đa số ba trong năm** cho leader.

### Những sự kiện log hữu ích

```text
+sdown       : Sentinel cục bộ coi primary không đáp ứng
+odown       : đạt đồng thuận ODOWN
+try-failover: bắt đầu thử failover
+elected-leader / +selected-slave / +promoted-slave: các bước điều phối
+switch-master: Sentinel công nhận endpoint primary mới
-sdown / -odown: gỡ nhận định down khi điều kiện thay đổi
```

Đây là **tên sự kiện thường gặp**, không phải mọi phiên bản đều xuất tất cả theo cùng thứ tự/định dạng. Có thể có retry, leader election nhiều epoch, thay đổi network hoặc event log bị chậm. **Không viết bộ kiểm thử dựa cứng vào một chuỗi log tuyệt đối** mà bỏ qua dữ liệu `ROLE` và lệnh nghiệp vụ thật.

## 6. Chọn replica để promote: không phải node có tên đẹp nhất

Khi primary P hỏng, Sentinel lựa chọn replica theo các tiêu chí gồm **khả năng liên lạc**, trạng thái replication, khoảng thời gian mất liên kết, priority và replication offset. Thông tin replica chưa được cập nhật hoặc quá stale có thể khiến node bị loại khỏi danh sách ứng viên.

| Chỉ số | Nguồn | Tại sao quan trọng |
| --- | --- | --- |
| `slave-priority` / `replica-priority` | `INFO replication`, cấu hình | Giá trị `0` ngăn replica được chọn làm primary trong failover |
| `master-link-status` | Replica / Sentinel metadata | Replica có theo được upstream không |
| `slave-repl-offset` | `SENTINEL REPLICAS` hoặc `INFO replication` | Tiến độ nhận stream, hỗ trợ phân biệt ứng viên |
| `flags` chứa `s_down`/`disconnected` | `SENTINEL REPLICAS` | Node không liên lạc tốt không phù hợp |
| Thời gian mất liên kết / sync | Thống kê replica | Giảm nguy cơ chọn bản sao quá cũ |

**Không suy rằng replica có offset lớn nhất trong một snapshot chắc chắn sẽ được chọn.** Thuật toán còn xét điều kiện loại trừ và priority; offset từ các thời điểm khác nhau cũng khó so sánh. Nếu có nhiều replica, ghi lại các tiêu chí trước và sau diễn tập để giải thích tại sao Sentinel chọn một node cụ thể.

Nếu chỉ có một replica và node này down trước lúc P down, Sentinel có thể nhận định P ODOWN nhưng **không có ứng viên để promote**. Đây là một bài kiểm thử failure mode khác với kiểm thử primary chết khi replica khỏe.

## 7. Cơ chế client recovery: Sentinel không phải proxy

Sau `+switch-master`, Sentinel có thể trả endpoint mới:

```redis
SENTINEL GET-MASTER-ADDR-BY-NAME learning-primary
```

Nhưng connection TCP mà Java đã mở tới primary P cũ **không tự di chuyển** sang R. Driver phải hỗ trợ phát hiện primary mới, bỏ connection lỗi và tạo connection tới endpoint mới.

```text
Java request -> P (primary cũ): SET k v
                         |
                    mất kết nối
                         |
             Redis Sentinel chọn R làm primary
                         |
Java hỏi Sentinel / driver cập nhật pool
                         |
Java request -> R (primary mới): SET k v
```

Những chi tiết cần kiểm chứng:

1. Java không pin cứng `host:port` của P làm primary vĩnh viễn.
2. Có nhiều endpoint Sentinel để chịu lỗi một Sentinel bị ngắt.
3. Driver sử dụng cùng tên master logic như cấu hình Sentinel.
4. Auth/TLS/DNS/ACL và network route đúng cho **cả Sentinel lẫn data node**.
5. Connection pool loại bỏ connection cũ, không giữ vô hạn những socket không còn hợp lệ.
6. Request bị timeout được phân loại: **không biết chắc lệnh có chạy trước khi mất reply hay chưa**.
7. Retry có giới hạn, backoff và idempotency theo nghiệp vụ.

**Với Java:** ưu tiên kiểm chứng bằng một thao tác **ghi qua chính API/connection pool của ứng dụng**, không chỉ chạy `redis-cli SET` trên R. CLI ghi thành công mà Java vẫn lỗi đồng nghĩa data plane đã sẵn sàng nhưng quá trình phục hồi **ở client** chưa đạt.

## 8. Đọc và ghi sau failover: ba trạng thái phải phân biệt

| Trạng thái | Điều quan sát | Kết luận |
| --- | --- | --- |
| Sentinel công bố R là primary | `GET-MASTER-ADDR-BY-NAME` trả R | Control plane đã cập nhật |
| Redis R thực sự là master | `ROLE` hoặc `INFO replication` trên R | Data node đã đổi vai trò |
| Java ghi/đọc thành công qua discovery | API nghiệp vụ chạy trên primary mới | Client recovery đạt, cần đối soát dữ liệu tiếp |

Một kết quả `PING` từ R không chứng minh lệnh `SET` sẽ được phép ghi: nếu R vẫn là replica read-only, lệnh ghi có thể trả `READONLY`. Ngược lại, một lần `SET` thủ công tới R không chứng minh Java đã chuyển được pool.

### Hãy dùng marker có ý nghĩa

```redis
SET lab:sentinel:checkpoint:001 "before-failover"
SET lab:sentinel:workflow:phase "prepared"
```

Sau khi R được promote:

```redis
GET lab:sentinel:checkpoint:001
SET lab:sentinel:workflow:phase "after-failover"
GET lab:sentinel:workflow:phase
```

Các tên key bắt đầu bằng `lab:sentinel:` nhằm tránh chạm dữ liệu khác. Marker trước sự cố nên được kiểm tra **trên replica trước khi dừng P**; nếu không, thiếu marker sau failover không phân biệt được replica lag hay lỗi quá trình failover.

## 9. RPO và mất ghi đã ACK: làm thế nào đo đúng?

Replication Redis mặc định **bất đồng bộ**:

```text
T0: P nhận INCR counter, trả 101 cho Java
T1: P mất kết nối/đột ngột hỏng trước khi R nhận stream
T2: Sentinel promote R
T3: R chỉ có counter=100
```

**Sentinel có thể chuyển vai trò thành công nhưng ứng dụng vẫn mất giá trị đã được primary xác nhận.** Đây là trường hợp nhất thiết phải kiểm thử/thảo luận nếu Redis giữ dữ liệu không thể tái tạo.

### WAIT hỗ trợ kiểm tra ACK nhưng không phải fsync

Trong **cùng một kết nối tới P**:

```redis
SET lab:sentinel:checkpoint:001 "before-failover"
WAIT 1 2000
```

`WAIT 1 2000` yêu cầu chờ tối đa 2.000 ms để ít nhất **một replica ACK** các lệnh ghi trước đó trên **connection này**. Khi trả `1`, ta có tín hiệu rằng replica đã tiến tới offset liên quan; nhưng:

- `WAIT` **không đảm bảo** dữ liệu replica đã `fsync` xuống đĩa.
- `WAIT` **không biến replication thành hệ thống đồng thuận** và không loại bỏ mọi kịch bản failover mất dữ liệu.
- Nếu có nhiều replica, replica ACK có thể khác với replica sau đó được Sentinel chọn.
- Nếu client timeout khi chờ ACK, phải kiểm tra reply thực tế và dữ liệu thay vì mặc định “đã replicate”.

Trong lab một replica, ta **đọc marker trực tiếp từ R trước khi gây lỗi** để xác nhận trạng thái, thay vì chỉ dựa vào `WAIT`.

### Đo dữ liệu mất bằng ID nghiệp vụ, không chỉ số offset

Để thử với nhiều write, gán ID hoặc số thứ tự nghiệp vụ:

```text
write id=evt-0001 -> Redis trả OK
write id=evt-0002 -> Redis trả OK
write id=evt-0003 -> Redis trả OK
... failover ...
đọc từ primary mới xem còn các ID nào
```

Nếu muốn biết chính xác **bao nhiêu write từng được xác nhận nhưng không tồn tại sau failover**, danh sách write thành công phải được lưu ở nơi độc lập/đáng tin cậy so với Redis đang thử; chỉ dựa vào counter trong Redis có thể khiến bằng chứng cũng bị mất.

## 10. Rejoin primary cũ: tránh hai writer và mất dữ liệu ngoài ý muốn

Khi node P cũ trở lại sau failover, một diễn tập đúng cần xác minh:

1. Sentinel vẫn công nhận **R là primary**.
2. P được cấu hình **theo R như replica**, không tiếp tục phục vụ ghi với role master.
3. P báo `master_link_status:up`, đồng bộ xong và đã áp dụng marker ghi **sau** failover.
4. Client Java vẫn ghi vào primary R qua Sentinel, **không quay lại P** chỉ vì P sống lại.
5. Không còn hai endpoint độc lập nhận ghi ứng dụng ngoài chính sách.

**Đừng mặc định node cũ lấy lại vai trò primary.** Việc chuyển ngược lại (failback) là thay đổi topology chủ động, có nguy cơ gián đoạn, và phải có kế hoạch kiểm tra dữ liệu/đồng bộ riêng.

### Nguy cơ split-brain trong network partition

Nếu P cũ vẫn còn chạy ở một phân vùng mạng mà Sentinel không liên lạc được, một client **pin IP** có thể tiếp tục gửi lệnh ghi tới P, đồng thời các client khác đã ghi vào R mới. Khi kết nối hồi phục, những lệnh chỉ tồn tại ở nhánh P cũ **có thể không được giữ** khi P chuyển sang replica của R.

```text
Mạng A: Sentinel đa số + R (primary mới) -> ghi B
Mạng B: P (primary cũ) + client pin IP   -> ghi A
Khôi phục mạng -> phải xử lý dữ liệu phân nhánh và fencing
```

Vì thế, trong incident thật cần biện pháp **fencing/route control** để hạn chế client ghi vào primary cũ, kết hợp `min-replicas-to-write` nếu phù hợp (chỉ giảm rủi ro, **không đảm bảo fencing hoàn hảo**). Không chạy thử phân vùng mạng trên production nếu không có quy trình phê duyệt và kế hoạch đối soát.

## 11. Cần chuẩn bị runbook và điểm dừng an toàn

| Giai đoạn | Thao tác | Điều kiện dừng/không thực hiện tiếp |
| --- | --- | --- |
| Chuẩn bị | Kiểm tra Sentinel quorum, replica, backup/marker | Không đủ Sentinel hoặc replica đang sync |
| Trước fault | Ghi mốc t0, version marker, trạng thái primary/replica | Không thể đọc dữ liệu marker từ R |
| Gây fault | Dừng **duy nhất P của lab** | Lệnh hướng tới môi trường khác/không sở hữu |
| Theo dõi | Đọc log Sentinel, `ROLE`, discovery | Không có leader/quorum, cần điều tra trước bước khôi phục |
| Xác minh | Ghi marker trên R và thử Java reconnect | R vẫn READONLY hoặc Java vẫn dùng P |
| Rejoin | Khởi động P cũ, chờ thành replica của R | P tiếp tục báo master/nhận ghi ngoài ý muốn |
| Hậu kiểm | So sánh marker, offset, alert, RTO/RPO | Có mất/ghi trùng cần ghi incident và đối soát |

Trong diễn tập thật, định nghĩa ai có quyền **dừng test**, cách giữ log và bằng chứng (timeline), chính sách quay lại topology bình thường và cách chặn traffic tới primary cũ nếu phát hiện split-brain. Không hạ quorum hay force failover liên tục chỉ để bảng trạng thái chuyển xanh.

## 12. Bài lab: tạo Redis primary/replica và ba Sentinel

Toàn bộ bài lab dùng **Docker network riêng**, **không publish Redis/Sentinel port ra host** và **không truy cập dữ liệu sản xuất**. Redis 7.4 được chọn làm phiên bản ví dụ; hãy dùng đúng image/version có sẵn trong môi trường của bạn khi tái hiện.

### Bước A — Tạo network, volume và hai Redis data node

Trên host có Docker và shell POSIX/Bash:

```bash
docker pull redis:7.4
docker network create redis-sentinel-failover-lab-net
docker volume create redis-sentinel-failover-p-data
docker volume create redis-sentinel-failover-r-data

docker run --name redis-sentinel-failover-p --rm --network redis-sentinel-failover-lab-net -v redis-sentinel-failover-p-data:/data -d redis:7.4 redis-server --appendonly yes --appendfsync everysec --save "" --protected-mode no
docker run --name redis-sentinel-failover-r --rm --network redis-sentinel-failover-lab-net -v redis-sentinel-failover-r-data:/data -d redis:7.4 redis-server --replicaof redis-sentinel-failover-p 6379 --appendonly yes --appendfsync everysec --save "" --protected-mode no

docker exec redis-sentinel-failover-p redis-cli PING
docker exec redis-sentinel-failover-r redis-cli INFO replication
```

**Lưu ý bảo mật:** `--protected-mode no` trong ví dụ chỉ để các container Redis lab liên lạc qua **Docker network riêng**, khi **không publish port** và không có workload khác tham gia network đó. **Không dùng cấu hình này với Redis public hoặc mạng không tin cậy.** Production cần ACL/auth, TLS, firewall và cấu hình bảo mật riêng.

Hai named volume giữ AOF qua việc xóa/recreate container của lab. Dữ liệu trong volume không được xóa tự động khi `--rm` xóa container, giúp ta quan sát node P cũ quay lại. Không có volume nào được dùng chung giữa P và R.

### Bước B — Tạo ba Sentinel với cấu hình có thể ghi

Sentinel cần file cấu hình writable để tự ghi thông tin topology/epoch. Ba container dưới đây tạo file riêng trong `/tmp` của từng container; phù hợp lab, không phải cấu hình persistence production.

```bash
docker run --name redis-sentinel-failover-s1 --rm --network redis-sentinel-failover-lab-net -d redis:7.4 sh -c 'printf "%s\n" "port 26379" "protected-mode no" "sentinel resolve-hostnames yes" "sentinel monitor learning-primary redis-sentinel-failover-p 6379 2" "sentinel down-after-milliseconds learning-primary 8000" "sentinel failover-timeout learning-primary 60000" "sentinel parallel-syncs learning-primary 1" > /tmp/sentinel.conf; exec redis-server /tmp/sentinel.conf --sentinel'
docker run --name redis-sentinel-failover-s2 --rm --network redis-sentinel-failover-lab-net -d redis:7.4 sh -c 'printf "%s\n" "port 26379" "protected-mode no" "sentinel resolve-hostnames yes" "sentinel monitor learning-primary redis-sentinel-failover-p 6379 2" "sentinel down-after-milliseconds learning-primary 8000" "sentinel failover-timeout learning-primary 60000" "sentinel parallel-syncs learning-primary 1" > /tmp/sentinel.conf; exec redis-server /tmp/sentinel.conf --sentinel'
docker run --name redis-sentinel-failover-s3 --rm --network redis-sentinel-failover-lab-net -d redis:7.4 sh -c 'printf "%s\n" "port 26379" "protected-mode no" "sentinel resolve-hostnames yes" "sentinel monitor learning-primary redis-sentinel-failover-p 6379 2" "sentinel down-after-milliseconds learning-primary 8000" "sentinel failover-timeout learning-primary 60000" "sentinel parallel-syncs learning-primary 1" > /tmp/sentinel.conf; exec redis-server /tmp/sentinel.conf --sentinel'
```

`sentinel resolve-hostnames yes` cho phép Sentinel nhận hostname Docker trong cấu hình trên những phiên bản hỗ trợ. Nếu DNS/announce address không kết nối được từ peer, Sentinel có thể không đạt quorum dù tiến trình còn chạy. Không thay thế tên container bằng hostname không phân giải được trong Docker network.

**Vì cả ba Sentinel chạy cùng một host, bài lab này không chứng minh được khả năng chịu lỗi mất cả host hoặc zone.** Nó chỉ mô phỏng failover khi container primary bị dừng.

## 13. Lab preflight: phải đạt rồi mới dừng primary

Sau khi các node và peer discovery có thời gian hội tụ, chạy từ host:

```bash
docker exec redis-sentinel-failover-s1 redis-cli -p 26379 PING
docker exec redis-sentinel-failover-s2 redis-cli -p 26379 PING
docker exec redis-sentinel-failover-s3 redis-cli -p 26379 PING

docker exec redis-sentinel-failover-s1 redis-cli -p 26379 SENTINEL MASTER learning-primary
docker exec redis-sentinel-failover-s1 redis-cli -p 26379 SENTINEL REPLICAS learning-primary
docker exec redis-sentinel-failover-s1 redis-cli -p 26379 SENTINEL SENTINELS learning-primary
docker exec redis-sentinel-failover-s1 redis-cli -p 26379 SENTINEL CKQUORUM learning-primary
docker exec redis-sentinel-failover-s2 redis-cli -p 26379 SENTINEL CKQUORUM learning-primary
docker exec redis-sentinel-failover-s3 redis-cli -p 26379 SENTINEL CKQUORUM learning-primary

docker exec redis-sentinel-failover-p redis-cli ROLE
docker exec redis-sentinel-failover-r redis-cli ROLE
docker exec redis-sentinel-failover-r redis-cli INFO replication
```

**Điều kiện để tiếp tục:**

- `CKQUORUM` báo có đủ quorum và đa số để thực hiện failover.
- `SENTINEL SENTINELS` của S1 đã phát hiện S2/S3 (thường hai peer).
- `SENTINEL REPLICAS` biết R và R không `s_down`.
- P trả `ROLE master`; R trả `ROLE slave` và `master_link_status:up`, `master_sync_in_progress:0`.

Nếu bất kỳ điều kiện trọng yếu nào không đạt, **dừng ở bước này** và kiểm tra log, DNS, `protected-mode`, cổng hoặc file cấu hình. Đừng dùng thao tác dừng P để “thử xem Sentinel tự sửa được không” khi topology ban đầu chưa khỏe.

### Ghi checkpoint với WAIT trên cùng connection

Mở **một phiên CLI tương tác** tới P:

```bash
docker exec -it redis-sentinel-failover-p redis-cli
```

Trong phiên đó:

```redis
SET lab:sentinel:checkpoint:001 "before-failover"
SET lab:sentinel:workflow:phase "prepared"
WAIT 1 2000
GET lab:sentinel:checkpoint:001
```

`WAIT` nên trả **1** khi replica duy nhất đã ACK; nếu trả `0`, **không tiếp tục test failover**. Rời phiên bằng `exit`. Đọc trên R:

```bash
docker exec redis-sentinel-failover-r redis-cli GET lab:sentinel:checkpoint:001
docker exec redis-sentinel-failover-r redis-cli GET lab:sentinel:workflow:phase
```

R phải trả `before-failover` và `prepared`. Đây là baseline để phát hiện mất marker sau failover. **WAIT không chứng minh fsync**, kể cả khi lab đang bật AOF.

## 14. Lab fault injection: dừng primary và quan sát failover

**Chỉ khi preflight đạt, trên đúng container lab**, ghi nhận mốc T1 (bằng log/test harness của bạn) rồi dừng P:

```bash
docker stop redis-sentinel-failover-p
```

`docker stop` gửi yêu cầu dừng có kiểm soát; với `--rm`, container được xóa sau khi dừng nhưng **named volume vẫn còn**. Đây là mô phỏng **process/node unavailable**, không phải phép đo đầy đủ về mất điện đột ngột: Redis có thể có cơ hội flush dữ liệu khi dừng sạch.

Quan sát từng Sentinel:

```bash
docker exec redis-sentinel-failover-s1 redis-cli -p 26379 SENTINEL MASTER learning-primary
docker exec redis-sentinel-failover-s2 redis-cli -p 26379 SENTINEL MASTER learning-primary
docker exec redis-sentinel-failover-s3 redis-cli -p 26379 SENTINEL MASTER learning-primary
docker exec redis-sentinel-failover-s1 redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME learning-primary
docker exec redis-sentinel-failover-s1 redis-cli -p 26379 SENTINEL CKQUORUM learning-primary
docker exec redis-sentinel-failover-r redis-cli ROLE
docker exec redis-sentinel-failover-r redis-cli INFO replication
```

Xem log bằng công cụ Docker:

```bash
docker logs --tail 100 redis-sentinel-failover-s1
docker logs --tail 100 redis-sentinel-failover-s2
docker logs --tail 100 redis-sentinel-failover-s3
```

**Kỳ vọng sau khi failover hội tụ** (không cam kết thời gian chính xác):

1. Sentinel có thể ghi `+sdown`, `+odown` và các sự kiện election/promotion.
2. Một Sentinel được ủy quyền làm leader cho epoch; R được chọn và promote.
3. `SENTINEL GET-MASTER-ADDR-BY-NAME learning-primary` không còn trả endpoint P cũ; trả endpoint R mới.
4. `ROLE` trên R là `master`, ghi trên R không còn trả `READONLY`.
5. Marker đã tồn tại trên R trước fault vẫn có thể đọc được.

### Xác minh data plane

Chỉ **sau khi R đã là master**:

```bash
docker exec redis-sentinel-failover-r redis-cli GET lab:sentinel:checkpoint:001
docker exec redis-sentinel-failover-r redis-cli SET lab:sentinel:workflow:phase after-failover
docker exec redis-sentinel-failover-r redis-cli GET lab:sentinel:workflow:phase
docker exec redis-sentinel-failover-r redis-cli INCR lab:sentinel:postfailover:writes
```

Kết quả dự kiến: marker `before-failover` còn, phase là `after-failover` và counter tăng từ nil lên **1**. Không dùng `SET` lên R khi nó vẫn báo `slave`/`READONLY` rồi coi lỗi là failover thành công.

## 15. Lab recovery: đưa primary cũ trở lại làm replica

Sau failover, node R hiện là primary. Khởi động lại **container P với cùng named volume đã tạo**:

```bash
docker run --name redis-sentinel-failover-p --rm --network redis-sentinel-failover-lab-net -v redis-sentinel-failover-p-data:/data -d redis:7.4 redis-server --appendonly yes --appendfsync everysec --save "" --protected-mode no
```

**Cảnh báo:** Do tên container `P` được dùng lại, lúc vừa chạy P có thể tạm khởi động theo cấu hình cũ và báo `role:master` trước khi Sentinel kịp tái cấu hình. Không cho ứng dụng kết nối trực tiếp P hoặc gửi ghi trong giai đoạn này. Trong diễn tập production cần cơ chế fencing/route control trước khi đưa node cũ vào mạng phục vụ.

Kiểm tra nhiều lần theo trạng thái hội tụ:

```bash
docker exec redis-sentinel-failover-s1 redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME learning-primary
docker exec redis-sentinel-failover-s1 redis-cli -p 26379 SENTINEL REPLICAS learning-primary
docker exec redis-sentinel-failover-p redis-cli ROLE
docker exec redis-sentinel-failover-p redis-cli INFO replication
docker exec redis-sentinel-failover-r redis-cli ROLE
```

**Đạt yêu cầu khi:**

- Sentinel vẫn công nhận R là primary.
- R vẫn báo `master`.
- P báo `slave`/replica, upstream trỏ tới R, link up và full sync (nếu có) hoàn thành.
- `GET lab:sentinel:workflow:phase` trên P cuối cùng trả `after-failover`, chứng minh P nhận được ghi sau promotion.

```bash
docker exec redis-sentinel-failover-p redis-cli GET lab:sentinel:workflow:phase
docker exec redis-sentinel-failover-r redis-cli GET lab:sentinel:workflow:phase
```

Nếu P vẫn báo master trong một khoảng thời gian bất thường, **dừng gửi traffic tới P, giữ log và điều tra Sentinel reconfiguration**, không giả định “P trở lại nên cứ dùng P làm primary”. Đặc biệt, khi P trở thành replica của R, dữ liệu/ghi từng tồn tại riêng trên P cũ nhưng **chưa được chuyển sang R** có thể không còn trong topology hiện hành.

### Không tự làm failback

Sau khi P đã trở thành replica, **không** đổi R về replica của P chỉ để khôi phục lại tên gọi ban đầu. Nếu thật sự phải chuyển vai trò trở lại, cần quy trình thay đổi riêng: xác minh độ mới dữ liệu, quorum, ứng viên, client routing, khả năng rollback và rủi ro mất ghi.

## 16. Dọn lab và bảo vệ bằng chứng

Sau khi ghi lại kết quả kiểm tra, đối chiếu marker và lưu log/thời điểm cần thiết, có thể xóa đúng dữ liệu lab **trên primary hiện tại R**:

```bash
docker exec redis-sentinel-failover-r redis-cli UNLINK lab:sentinel:checkpoint:001 lab:sentinel:workflow:phase lab:sentinel:postfailover:writes
```

Chỉ dừng các container được tạo cho bài này:

```bash
docker stop redis-sentinel-failover-s3
docker stop redis-sentinel-failover-s2
docker stop redis-sentinel-failover-s1
docker stop redis-sentinel-failover-p
docker stop redis-sentinel-failover-r
docker network rm redis-sentinel-failover-lab-net
```

**Hai named volume vẫn tồn tại** (Redis dùng `--rm` chỉ xóa container). Không tự xóa volume chứa bằng chứng cần điều tra. Nếu đã xác minh đây là volume lab do bạn tạo, và chắc chắn không còn cần dữ liệu, có thể quyết định xóa **hai tên volume lab** theo quy trình quản lý Docker của riêng bạn. Không dùng `FLUSHALL` hoặc xóa volume của hệ thống khác.

Nếu trong bước thử xảy ra lỗi ngoài dự kiến (R chưa promote, P không thể rejoin, Sentinel split-brain), **chưa cleanup vội**: giữ log và trạng thái để phân tích, sau đó mới dọn theo quy trình an toàn.

## 17. Java: kiểm thử ứng dụng thật thay vì chỉ dùng redis-cli

Jedis, Lettuce và Spring Data Redis có cách cấu hình Sentinel khác nhau theo phiên bản. Với Jedis, khái niệm phổ biến là `JedisSentinelPool` kết nối nhiều Sentinel với một tên master logic:

```java
import java.util.Set;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisSentinelPool;

public class SentinelFailoverSmokeTest {
    public static void main(String[] args) {
        Set<String> sentinels = Set.of(
            "sentinel-a.internal:26379",
            "sentinel-b.internal:26379",
            "sentinel-c.internal:26379"
        );
        // Endpoint là ví dụ nội bộ, không phải hostname Docker có thể dùng trực tiếp.
        try (JedisSentinelPool pool =
                 new JedisSentinelPool("learning-primary", sentinels)) {
            try (Jedis jedis = pool.getResource()) {
                String key = "lab:sentinel:java:readiness";
                jedis.set(key, "ok");
                System.out.println(jedis.get(key));
            }
        }
    }
}
```

Đây là **ví dụ định hướng**, không phải bài test failover tự động hoàn chỉnh: constructor/auth/TLS/timeout có thể khác theo bản Jedis, và tên host phải cấu hình phù hợp với network ứng dụng. Một chương trình chỉ ghi một lần sau khi tạo pool **chưa kiểm chứng chuyển vai trò**; cần giữ client chạy **trước, trong và sau** khi tạo lỗi.

### Thiết kế kịch bản kiểm thử liên tục

Một harness Java dùng Sentinel-aware driver nên:

1. Tạo một ID bất biến cho mỗi request thử nghiệm.
2. Định kỳ ghi một marker hoặc kiểm tra heartbeat trên primary do pool tìm được.
3. Ghi log **timestamp, request ID, endpoint thực, kết quả/exception**, không log secrets.
4. Khi tạo lỗi, tiếp tục thử theo nhịp có giới hạn, ghi nhận timeout/READONLY/connection refused.
5. Khi Sentinel đổi primary, xác minh pool kết nối lại và ghi thành công.
6. Đối chiếu các request báo thành công với dữ liệu thực sau failover.
7. Tách **không nhận được reply** khỏi **Redis trả lỗi xác định**.

Ví dụ pseudocode cho logic báo cáo:

```java
// Pseudocode: không phải API biên dịch nguyên xi.
for (Request request : plannedRequests) {
    try {
        RedisEndpoint endpoint = sentinelAwarePool.currentMasterEndpoint();
        WriteResult result = writeIdempotently(endpoint, request.id(), request.payload());
        audit.record(request.id(), endpoint, result, monotonicNow());
    } catch (TimeoutException unknown) {
        audit.recordUnknown(request.id(), unknown);
        // Không retry INCR/XADD mù quáng: lệnh có thể đã chạy.
    } catch (ReadOnlyException wrongRole) {
        sentinelAwarePool.refreshTopology();
        audit.recordRoleChange(request.id());
    }
}
```

**Các class/method ở pseudocode là placeholder.** Không đưa một API tự chế vào dự án và giả định SDK tự cung cấp. Khi build bài test thật, kiểm tra phiên bản thư viện, hợp đồng exception, thời gian refresh discovery và nguyên tắc thread safety.

## 18. Xử lý ghi không rõ kết quả và idempotency

Sự cố phổ biến:

```text
Java -> P: INCR course:42:views
P thực thi INCR
Đường TCP mất trước khi Java nhận reply
Java thấy timeout
Sentinel promote R
Java retry INCR lên R
```

Nếu lệnh đầu đã replicate tới R, retry có thể làm counter **tăng hai lần**. Nếu chưa replicate, retry có thể khôi phục một thao tác bị mất. Chỉ từ timeout, Java **không phân biệt được hai trường hợp**.

Các cách giảm rủi ro:

- Gắn **request/event ID ổn định** và lưu trạng thái dedup khi workflow cho phép.
- Nếu cần kiểm tra–ghi trong Redis, dùng Lua/Functions với ID nghiệp vụ và các key hợp lệ cùng slot (nếu dùng Cluster), lưu ý script **không tự rollback** khi lỗi sau side effect.
- Với nghiệp vụ có database chính, dùng outbox/ledger hoặc cơ chế lưu nhận sự kiện đáng tin rồi reconcile Redis.
- Đặt retry limit, exponential backoff + jitter, timeout và chiến lược retry riêng theo loại lệnh.
- Khi có `READONLY` hoặc endpoint cũ, refresh discovery; nhưng vẫn xác định tác động của request ban đầu.

**Không đánh đồng** “Sentinel đã tự động chuyển primary” với “tất cả request Java đã được thực hiện exactly-once”.

## 19. Những kịch bản bổ sung cần có trong test suite

Lab trên kiểm thử **primary process unavailable** khi replica và Sentinel khỏe. Một chương trình HA thực tế cần ma trận rộng hơn:

| Kịch bản | Mục tiêu kiểm chứng | Rủi ro/điểm phải quan sát |
| --- | --- | --- |
| Dừng primary có kiểm soát | Sentinel phát hiện và promote replica | `SDOWN/ODOWN`, RTO, client reconnect |
| Primary crash bất ngờ trong môi trường test cô lập | Đánh giá mất ghi chưa fsync/replicate | RPO, crash consistency, bằng chứng |
| Mất đường mạng P–Sentinel nhưng P còn sống | Khả năng split-brain và fencing | Client pin P, quorum, hai nhánh ghi |
| Chỉ mất một Sentinel | Đủ quorum/đa số còn không | `CKQUORUM`, peer discovery |
| Mất đa số Sentinel | Không thể ủy quyền failover an toàn | Failover bị chặn dù primary hỏng |
| Replica down trước khi primary hỏng | Không có ứng viên hợp lệ | ODOWN nhưng không promote |
| Replica quá stale hoặc `replica-priority 0` | Quy tắc lựa chọn ứng viên | `SENTINEL REPLICAS`, log rejection |
| Sentinel cấu hình sai DNS/NAT | Endpoint discovery không dùng được | Advertised IP/port từ Java |
| Kết nối Java pooling giữ endpoint cũ | Client recovery không hoàn tất | READONLY/timeout, refresh topology |
| P cũ quay lại | Demote và đồng bộ với R mới | Role, offset, marker sau failover |
| Replica mới đọc bị stale | RPO/read-after-write contract | Query từ node cụ thể, version |
| AOF/đĩa lỗi sau failover | Durability của primary mới | `INFO persistence`, backup, alert |

Không chạy đồng thời mọi sự cố. Mỗi kịch bản cần baseline riêng, phạm vi cô lập, điểm dừng và đánh giá dữ liệu. Các test gây split-brain/crash phải được thiết kế trên hạ tầng lab có thể xóa và tái tạo.

### Một yêu cầu quan trọng: lặp lại thử nghiệm

Một lần thành công không đủ để suy ra độ tin cậy lâu dài. Lặp lại với tải thấp và tải phù hợp, theo dõi p95/p99 RTO, tỷ lệ failover không hoàn tất, số request unknown và dữ liệu thiếu/trùng. Nhưng đừng biến việc này thành job tự động phá hỏng production.

## 20. Hậu kiểm: kiểm tra hệ thống sau khi tưởng như đã hồi phục

Hậu kiểm không nên chỉ là “Redis trả PONG”. Cần kiểm tra **bốn lớp**:

### 20.1. Sentinel/control plane

```redis
SENTINEL MASTER learning-primary
SENTINEL REPLICAS learning-primary
SENTINEL SENTINELS learning-primary
SENTINEL CKQUORUM learning-primary
SENTINEL GET-MASTER-ADDR-BY-NAME learning-primary
```

- Các Sentinel còn đủ quorum và đa số để xử lý sự cố tiếp theo.
- Cùng công nhận primary R sau khi hội tụ.
- Không có `s_down`/`o_down` không giải thích được hoặc vòng `+switch-master` lặp lại.
- `config-epoch`/log không cho thấy split-brain chưa giải quyết.

### 20.2. Redis data plane

Trên R:

```redis
ROLE
INFO replication
INFO persistence
GET lab:sentinel:checkpoint:001
GET lab:sentinel:workflow:phase
```

Trên P sau rejoin:

```redis
ROLE
INFO replication
GET lab:sentinel:workflow:phase
```

- Có **một primary được các client sử dụng**, node khác là replica hợp lệ.
- Replication link up, offset gap bắt kịp theo ngưỡng đã định.
- Trạng thái đồng bộ toàn bộ đã hoàn tất nếu có.
- Marker trước/sau failover còn đúng theo kỳ vọng.
- AOF và volume khỏe; **failover không thay thế backup**.

### 20.3. Java/application plane

- Tỷ lệ request thất bại, loại lỗi và timeout theo thời gian đã trở về mức chấp nhận được.
- Sentinel-aware pool kết nối đúng endpoint, không giữ đường ghi tới P cũ.
- Các request báo thành công đều có side effect mong muốn; các request `UNKNOWN` đã được đối soát.
- Không có double `INCR`/duplicate `XADD` do retry.
- Nếu dùng local cache, invalidation/reconnect sau failover không để lại bản cũ được coi là mới.

### 20.4. Tổ chức và khả năng chịu lỗi tiếp theo

- Đã ghi nhận timeline T1–T6, RTO và những thành phần góp vào downtime.
- Đã ghi nhận RPO quan sát được và phạm vi **chưa thể khẳng định**, không báo “zero data loss” chỉ vì một marker còn nguyên.
- Có ít nhất một replica hoạt động trở lại; redundancy không còn ở trạng thái suy giảm.
- Kiểm tra backup và restore plan, dữ liệu snapshot, dung lượng đĩa/AOF.
- Alert được đóng bằng bằng chứng, không tắt giám sát chỉ để trạng thái xanh.

## 21. Troubleshooting: vì sao diễn tập không đạt?

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm chứng và xử lý |
| --- | --- | --- |
| Dừng P nhưng Sentinel không `SDOWN` | Sai endpoint, timer chưa đạt, log bị trễ | `SENTINEL MASTER`, `down-after-milliseconds`, log S1/S2/S3 |
| Có `SDOWN` nhưng không `ODOWN` | Thiếu ý kiến/quorum hoặc network peer | `SENTINEL SENTINELS`, `CKQUORUM` |
| Có `ODOWN` nhưng không failover | Không bầu được leader, thiếu replica hợp lệ | Log election, `SENTINEL REPLICAS`, priority/link |
| Sentinel đã `+switch-master` nhưng R vẫn READONLY | Role chưa hội tụ hoặc truy vấn sai node | `ROLE` trực tiếp trên R, endpoint thực |
| CLI ghi vào R được nhưng Java lỗi | Connection pool/driver không cập nhật primary | Sentinel discovery và log reconnect của Java |
| Java nhận endpoint Docker IP không route được | NAT/announce hostname sai | Kiểm tra kết nối từ **góc nhìn Java** |
| Marker trước failover biến mất | Replica chưa nhận write hoặc sự cố dữ liệu | Baseline đọc R, replication offset, log/AOF |
| Counter tăng hai lần | Retry sau timeout không idempotent | Request ID, audit log, dedup/đối soát |
| P cũ quay lại báo `master` | Chưa được Sentinel reconfigure, sai discovery | Cô lập P khỏi client, kiểm tra Sentinel/log |
| P đã là replica nhưng thiếu ghi mới | Sync chưa xong, link down | `INFO replication` và GET lại sau khi online |
| Failover nhanh nhưng RTO Java cao | DNS TTL, pool giữ connection cũ, backoff | Đo riêng control-plane và client recovery |
| Hai Sentinel trả primary khác nhau | Góc nhìn chưa hội tụ hoặc phân vùng mạng | Epoch, topology theo từng Sentinel, log |
| `CKQUORUM` đạt nhưng không còn replica | Sentinel đủ phiếu, **data redundancy suy giảm** | `SENTINEL REPLICAS`, `INFO replication` |
| Lab không khởi động vì protected mode | Container Redis/Sentinel không cho peer remote | Chỉ trong lab cô lập, dùng cấu hình mạng hợp lệ; production phải có ACL/TLS |
| Cleanup thất bại sau pause | Container bị pause nên không xử lý stop bình thường | Unpause **đúng lab container** rồi stop |

**Không xử lý lỗi bằng cách hạ quorum xuống 1, vô hiệu hóa security hoặc force một node thành primary chỉ để đạt bài test.** Việc “ép xanh” có thể biến một sự cố có thể chẩn đoán thành nguy cơ split-brain hoặc mất dữ liệu thật.

## 22. Câu hỏi tự kiểm tra và tình huống

1. Một bài kiểm thử Sentinel chỉ thấy `+switch-master` trong log đã đủ kết luận ứng dụng hồi phục chưa? Còn phải kiểm tra những lớp nào?
2. `SDOWN` khác `ODOWN` thế nào? Vì sao phải phân biệt quorum với đa số phiếu bầu leader?
3. Tại sao một replica `master_link_status:up` chưa chắc là ứng viên failover hợp lệ?
4. Vì sao trong lab phải đọc checkpoint trên **R trước khi dừng P**?
5. `WAIT 1 2000` trên connection ghi có đảm bảo checkpoint được fsync trên replica không?
6. Điều gì xảy ra nếu chỉ có một replica, mà replica này đã mất kết nối trước khi P ngừng hoạt động?
7. Tại sao `GET-MASTER-ADDR-BY-NAME` đổi endpoint không tự sửa TCP connection Java đang dùng?
8. Trong phép đo RTO, vì sao phải dùng thời điểm Java có thao tác nghiệp vụ thành công, không chỉ thời điểm `+switch-master`?
9. Nếu Java timeout ở `INCR` trước failover rồi retry sau failover, những kết quả sai nào có thể xảy ra?
10. Node P cũ quay lại có nên tự động làm primary trở lại vì tên Docker chứa chữ `p` không?
11. Vì sao P có thể tạm báo `master` khi mới khởi động lại và nên cách ly khỏi client trong giai đoạn đó?
12. Network partition có thể khiến cả P cũ và R mới nhận ghi ở hai vùng mạng khác nhau như thế nào?
13. `min-replicas-to-write` có ngăn mọi split-brain không? Vì sao vẫn cần fencing và điều phối client?
14. Sau khi R promote, hệ thống đã chịu được một sự cố Redis data node tiếp theo chưa? Vì sao?
15. Cách dùng request ID và audit log độc lập để đo RPO chính xác hơn một counter Redis đơn lẻ là gì?
16. Nếu Sentinel quorum khỏe nhưng Java vẫn giữ endpoint cũ, lỗi thuộc control plane hay application/client recovery?
17. Sau rejoin, bạn cần đọc những trường `INFO replication` nào để khẳng định P bắt kịp R?
18. Một lần `docker stop` rồi thấy dữ liệu còn có chứng minh hệ thống chịu được mất điện đột ngột không?
19. Những tình huống nào trong ma trận cần lab cô lập hơn là chạy trên môi trường đang phục vụ người dùng?
20. Khi diễn tập thất bại giữa chừng, vì sao không nên xóa volume/log trước khi phân tích?

**Ghi nhớ:** Diễn tập Redis Sentinel phải theo một chu trình **baseline → fault injection có kiểm soát → quan sát SDOWN/ODOWN/leader → xác nhận primary mới → kiểm tra Java reconnect → đưa node cũ về replica → đối soát dữ liệu và RTO/RPO**. Quorum/đa số, replication ACK và trạng thái AOF giải quyết các câu hỏi khác nhau. Sentinel có thể nâng replica thành primary, nhưng **không tự đồng bộ hóa mọi ghi đã ACK, không tự sửa mọi connection Java, không rollback retry và không tự ngăn split-brain ở primary cũ**. Một hệ thống chỉ thực sự hồi phục khi **đường ghi, dữ liệu, client, replication, quorum và giám sát** đều được xác minh bằng bằng chứng.

### Tài liệu tham khảo chính thức

- [Redis Sentinel — giám sát, SDOWN/ODOWN, failover và client discovery](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/).
- [Redis replication — asynchronous replication và partial resync](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).
- [SENTINEL CKQUORUM — kiểm tra quorum và đa số](https://redis.io/docs/latest/commands/sentinel-ckquorum/).
- [SENTINEL GET-MASTER-ADDR-BY-NAME — tìm primary](https://redis.io/docs/latest/commands/sentinel-get-master-addr-by-name/).
- [ROLE — kiểm tra vai trò Redis data node](https://redis.io/docs/latest/commands/role/).
- [WAIT — replica acknowledgement, không phải fsync](https://redis.io/docs/latest/commands/wait/).
- [Redis persistence — AOF/RDB, độ bền dữ liệu](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).
