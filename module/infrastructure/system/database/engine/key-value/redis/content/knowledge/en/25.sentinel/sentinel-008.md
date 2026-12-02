# Phân vùng mạng, split-brain và giới hạn đảm bảo dữ liệu trong Redis Sentinel

## 1. Bối cảnh và mục tiêu bài học

Redis Sentinel là hệ thống giám sát và điều phối **high availability (HA)** cho Redis **không dùng Redis Cluster**. Nó có thể phát hiện primary mất liên lạc, phối hợp bầu một Sentinel chịu trách nhiệm failover, thăng cấp replica thành primary mới, cập nhật các replica còn lại và giúp ứng dụng tìm lại địa chỉ primary hiện tại.

Một câu hỏi tưởng đơn giản nhưng có ảnh hưởng lớn tới tính đúng đắn:

> Nếu một nhóm Sentinel cho rằng primary cũ đã chết và promote replica mới, liệu primary cũ **thực sự ngừng nhận ghi** hay chưa? Những lệnh đã trả `OK` trên primary cũ có chắc còn tồn tại khi mạng nối lại không?

Câu trả lời là: **không có bảo đảm tuyệt đối**. Khi mạng bị phân vùng, một primary cũ có thể vẫn hoạt động và vẫn phục vụ những client còn kết nối tới nó, trong lúc đa số Sentinel ở phía khác đã bầu primary mới. Tình huống đó gọi là **split-brain** ở góc nhìn đường ghi. Redis replication mặc định bất đồng bộ nên khi hai phía hội tụ theo cấu hình mới, một số ghi được primary cũ ACK có thể **bị mất**.

Bài thuộc chương **Sentinel** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, kết nối kiến thức về replication, persistence RDB/AOF, giao dịch, Java client và chẩn đoán vận hành.

Sau bài học, bạn có thể:

1. Phân biệt **network partition**, lỗi node thật và lỗi giám sát giả.
2. Hiểu hai mức `SDOWN` và `ODOWN`, vai trò quorum, yêu cầu đa số và leader election.
3. Giải thích split-brain bằng timeline có **primary cũ, primary mới, Sentinel và hai nhóm client**.
4. Giải thích vì sao majority của Sentinel **không phải** quorum xác nhận dữ liệu ghi.
5. Hiểu điều gì xảy ra với những ghi trên primary cũ khi partition lành lại.
6. Dùng `min-replicas-to-write`, `min-replicas-max-lag`, `WAIT` và `WAITAOF` đúng phạm vi giảm rủi ro.
7. Thiết kế Sentinel-aware Java client, xử lý stale topology, timeout, `READONLY` và retry có idempotency.
8. Đọc `SENTINEL CKQUORUM`, `SENTINEL MASTER`, `ROLE`, `INFO replication` và event log để chẩn đoán.
9. Lập bài kiểm thử phân vùng mạng trên **lab cô lập**, đánh giá RPO, correctness và quá trình phục hồi.
10. Chọn nguồn dữ liệu/kiến trúc khác khi nghiệp vụ không chấp nhận mất bất kỳ write đã ACK nào.

> **Phạm vi:** Redis Sentinel trên Redis Open Source, không phải cơ chế failover của Redis Cluster. Tùy phiên bản và bản phân phối, một số lệnh/cấu hình có thể khác; hãy đối chiếu tài liệu và triển khai thực tế. Không điều chỉnh topology hoặc ngắt mạng Redis production để thực hành.

## 2. Sentinel quản lý những thành phần nào?

Một topology cơ bản gồm một **primary** P, các **replica** R1/R2, nhiều tiến trình **Sentinel** S1/S2/S3 và các client Java.

```text
                  Các ứng dụng Java
                   |             |
               Sentinel       Redis data
               discovery       operations
                   |             |
        +----------+----------+  |
        |          |          |  |
      S1          S2          S3 |
        |          |          |  |
        +----------+----------+  |
                   |             v
               Theo dõi       +----------+
                              | Primary P|
                              +----------+
                                |      |
                       Replicate|      |Replicate
                                v      v
                              +----+ +----+
                              | R1 | | R2 |
                              +----+ +----+
```

Bốn nhiệm vụ chính của Sentinel:

- **Monitoring:** kiểm tra primary và replica còn phản hồi/khả dụng theo góc nhìn của các Sentinel hay không.
- **Notification:** phát sự kiện và cung cấp API cho hệ thống giám sát.
- **Automatic failover:** nếu đủ điều kiện, bầu một Sentinel leader để thăng cấp replica thích hợp.
- **Configuration provider:** cho client biết Redis primary hiện tại và cập nhật sau failover.

Sentinel **không lưu thay** dữ liệu nghiệp vụ và **không làm cho replication bất đồng bộ trở thành đồng bộ**.

### 2.1. Sentinel không phải Redis Cluster

| Tiêu chí | Redis + Sentinel | Redis Cluster |
| --- | --- | --- |
| Mục tiêu chính | HA cho Redis primary–replica không sharding | Sharding theo 16.384 hash slot, có HA cho từng shard |
| Keyspace | Primary của một nhóm thường chứa toàn bộ keyspace của nhóm | Keyspace chia theo slot cho nhiều primary |
| Điều phối failover | Các Sentinel độc lập giám sát và bầu leader | Các node Redis Cluster dùng giao thức cluster |
| Địa chỉ primary | Client hỏi Sentinel bằng tên master | Client cluster-aware định tuyến theo slot |
| Bài toán partition | Có split-brain và nguy cơ mất ghi đã ACK | Có rủi ro khác liên quan phân vùng/failover |
| Strong consistency | Không tự có | Không tự có chỉ nhờ bật Cluster |

Không dùng lệnh hoặc thiết kế của Redis Cluster để suy trực tiếp các phiếu bầu Sentinel và ngược lại.

### 2.2. Primary–replica không phải hai nơi ghi độc lập

Trong trạng thái bình thường, client chỉ nên gửi mutation tới **primary hiện tại**. Replica nhận replication stream từ primary và thường được cấu hình `replica-read-only yes`.

Nếu ứng dụng tiếp tục gửi `SET` đến node đã bị demote thành replica, nó thường nhận:

```text
READONLY You can't write against a read only replica.
```

Nhưng trong **network partition**, primary cũ có thể **chưa biết** mình đã bị thay thế. Khi đó nó vẫn có thể coi chính nó là primary và nhận write. Đây là phần khó của bài toán.

## 3. Network partition: mạng chia thành nhiều nhóm nhìn thấy nhau

Một phân vùng mạng (*network partition*) xảy ra khi một số node **không giao tiếp được** với node ở phía khác, dù từng node có thể vẫn chạy bình thường.

```text
                Trước partition
             P --- R1 --- R2
              \   |   /  |
              S1--S2-----S3
                   |
                 Clients

                 Sau partition
       Nhóm A                      Nhóm B
   +----------------+      X    +-------------------+
   | P, S1, Client A| <-------->| R1, R2, S2, S3    |
   +----------------+   network +-------------------+
                       partition       |
                                   Client B
```

Ở phía A:

- P vẫn sống, process Redis vẫn có thể nhận connection từ Client A.
- S1 nhìn thấy P, có thể không coi P mất liên lạc.
- P không nhận được ACK replication từ R1/R2 qua đường mạng bị cắt.

Ở phía B:

- S2/S3 không thể kết nối P.
- R1/R2 không còn nhận dữ liệu từ P.
- S2/S3 có thể hình thành đủ điều kiện để promote một replica.

**Vấn đề cốt lõi:** “không liên lạc được với P” không đồng nghĩa với “P đã ngừng xử lý mọi request của mọi client trên hành tinh”.

### 3.1. Phân biệt crash và partition

| Hiện tượng | Node P có thể còn chạy? | Client gần P có thể còn ghi? | Sentinel phía xa có thể thấy P down? |
| --- | --- | --- | --- |
| Process Redis P crash | Không | Không | Có |
| Máy P mất điện | Không | Không | Có |
| Tường lửa chặn S2/S3 tới P | Có | Có | Có |
| Network partition giữa hai availability zone | Có | Có, nếu client ở cùng phía | Có |
| P rất chậm, không trả PING đúng hạn | Có | Có thể chập chờn | Có |

Điều đó giải thích vì sao một quyết định failover hợp lệ không tự **fence** được primary cũ đang ở phía bị cô lập.

### 3.2. Split-brain theo đường ghi

Trong ngữ cảnh này, *split-brain* mô tả khoảng thời gian **hai Redis process đều hoạt động như primary đối với những client khác nhau**:

- Primary P cũ trên nhóm A vẫn nghĩ mình là master.
- Replica R1 trên nhóm B đã được Sentinel promote và trở thành primary mới.
- Hai nhóm client có thể ghi vào hai nhánh dữ liệu khác nhau.

Không nhầm với việc Sentinel đã **bầu hai leader hợp lệ trong cùng epoch**. Bầu cử theo đa số/epoch hướng tới ngăn failover cạnh tranh trong phần Sentinel; điều đó **không tự chặn writes tại process Redis cũ**.

## 4. Sentinel đánh dấu SDOWN và ODOWN như thế nào?

Sentinel có hai trạng thái quan trọng đối với việc nhận định node mất khả dụng.

### 4.1. SDOWN — Subjectively Down

Một Sentinel đánh dấu instance là **`SDOWN`** khi **chính nó** không nhận được phản hồi phù hợp trong khoảng cấu hình `down-after-milliseconds`.

Ví dụ cấu hình:

```conf
sentinel down-after-milliseconds mymaster 10000
```

Nghĩa là Sentinel bắt đầu coi instance có vấn đề nếu không nhận phản hồi hợp lệ trong khoảng quan sát theo ngưỡng 10.000 ms.

**SDOWN là đánh giá cục bộ**; nó có thể xuất hiện do mạng giữa Sentinel và Redis bị lỗi dù Redis vẫn phục vụ client khác.

### 4.2. ODOWN — Objectively Down

Khi có đủ số Sentinel đồng ý rằng một primary không thể truy cập, trạng thái có thể chuyển thành **`ODOWN`**.

Số Sentinel cần đồng thuận được đặt bằng **quorum** trong cấu hình monitor:

```conf
sentinel monitor mymaster 127.0.0.1 6379 2
```

Con số cuối `2` là quorum của nhóm primary có tên `mymaster`. Ví dụ địa chỉ trên chỉ dùng để minh họa cú pháp; trong nhiều môi trường phân tán, việc trỏ monitor tới `127.0.0.1` trên nhiều máy sẽ là cấu hình **sai**.

**ODOWN không có nghĩa Sentinel đã thay primary thành công.** Nó chỉ là điều kiện về nhận định primary bị lỗi để bước failover có thể được xem xét.

### 4.3. Hình dung hai giai đoạn

```text
S1 không ping được P đủ lâu
         |
         v
S1 đánh dấu P: SDOWN
         |
         v
S1 hỏi/nhận nhận định từ các Sentinel khác
         |
         +-- Chưa đủ quorum --> không ODOWN
         |
         +-- Đủ quorum ------> P: ODOWN
                                    |
                                    v
                              Xem xét leader election
                                    |
                                    v
                           Cần đủ phiếu cấp quyền
                                    |
                                    v
                              Failover có thể bắt đầu
```

Đừng gộp “SDOWN”, “ODOWN”, “leader elected”, “replica promoted” và “client đã chuyển primary” vào một trạng thái duy nhất tên “failover thành công”.

## 5. Quorum khác đa số Sentinel (*majority*)

Đây là hai điều kiện riêng:

- **Quorum:** bao nhiêu Sentinel cần đồng ý primary không thể truy cập để đánh dấu `ODOWN`.
- **Majority/election authorization:** cần **quá bán** tổng số Sentinel biết đến nhóm primary để bầu và cấp quyền thực hiện failover; nếu quorum đặt cao hơn đa số, phải đáp ứng ngưỡng cao hơn đó.

### 5.1. Công thức và bảng ví dụ

Với `N` Sentinel, ngưỡng đa số là:

\[
\operatorname{majority}(N)=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

Trong điều kiện một cấu hình group được các Sentinel biết nhất quán, yêu cầu phiếu cấp quyền ít nhất là:

\[
\operatorname{votesRequired}\ge
\max(\operatorname{quorum},\operatorname{majority}(N))
\]

| N Sentinels | Quorum | Đánh dấu ODOWN cần | Failover được cấp quyền cần ít nhất | Hệ quả |
| ---: | ---: | ---: | ---: | --- |
| 3 | 2 | 2 đồng ý down | 2 phiếu | Cách bố trí thường dùng |
| 5 | 2 | 2 đồng ý down | 3 phiếu | ODOWN có thể xảy ra trước khi đủ phiếu bầu |
| 5 | 4 | 4 đồng ý down | 4 phiếu | Khó trigger hơn, cần mạng/đồng thuận rộng |
| 2 | 2 | 2 đồng ý down | 2 phiếu | Mất một Sentinel thì khó failover |
| 1 | 1 | 1 đồng ý down | 1 phiếu | Không chống được lỗi quan sát đơn lẻ, không HA tốt |

Đừng dựa vào một bảng mẫu để bỏ qua discovery/phần mềm: thành viên Sentinel đã được biết có thể ảnh hưởng mẫu số bầu cử thực tế. Khi vận hành, dùng `SENTINEL CKQUORUM` và kiểm tra danh sách Sentinel.

### 5.2. Vì sao quorum=2 không có nghĩa đủ hai phiếu cho mọi topology?

Với `N=5`, quorum `2` có thể cho phép hai Sentinel cùng thấy P down. Nhưng để thực hiện failover, một Sentinel leader vẫn cần **ít nhất 3 phiếu** (đa số).

Đây là cách Sentinel tránh cho một nhóm thiểu số tự ý tạo một cấu hình primary mới và cạnh tranh với nhóm đa số.

### 5.3. Nếu chỉ còn thiểu số Sentinel liên lạc được

Ví dụ 5 Sentinel, phía nhóm A chỉ còn S1, S2, phía nhóm B có S3, S4, S5:

```text
Group A (2/5)           Group B (3/5)
S1, S2                  S3, S4, S5
   |                        |
Quorum 2 có thể          Có đa số
đủ cho ODOWN            để authorize failover
nhưng thiếu majority     nếu các điều kiện khác đạt
```

Nhóm A **không được** tự tiến hành một failover có đủ authorization. Đây là bảo đảm **quyết định cấu hình Sentinel**, không phải bảo đảm primary ở nhóm A ngừng nhận ghi.

## 6. Vai trò của epoch, leader election và cấu hình thắng cuộc

Sau ODOWN, các Sentinel phối hợp để chọn một Sentinel được quyền thực hiện failover. Mỗi failover hợp lệ được gắn **configuration epoch** — một phiên bản logic dùng để so sánh và truyền bá cấu hình mới.

```text
Cấu hình ban đầu:
  epoch 12 -> primary P

Sentinel leader được cấp quyền:
  epoch 13 -> promote R1

Sau khi thông tin lan truyền:
  các Sentinel hội tụ về epoch 13
  client tìm primary R1
```

Đây là ví dụ về ý nghĩa epoch, không phải log bắt buộc Redis phải in đúng các số trên.

### 6.1. Epoch bảo vệ được điều gì?

- Hỗ trợ xác định cấu hình failover mới hơn.
- Tránh hai Sentinel leader cùng dùng một epoch hợp lệ cho cùng nhóm.
- Hỗ trợ lan truyền và hội tụ cấu hình sau network partition.
- Hạn chế việc các Sentinel có trạng thái cũ ghi đè cấu hình mới một cách tùy tiện.

### 6.2. Epoch không chứng minh điều gì?

- Không xác nhận R1 đã nhận **mọi** write được P cũ ACK.
- Không bảo đảm P cũ đã bị fence tại thời điểm bầu cử.
- Không chứng minh tất cả client Java đã chuyển sang R1.
- Không bảo đảm transaction nghiệp vụ trên Redis có rollback nếu mất ghi.
- Không tạo nguồn dữ liệu có khả năng merge mọi thay đổi trên hai primary.

**Một cấu hình được bầu hợp lệ có thể chiến thắng một nhánh dữ liệu đã tiếp tục nhận ghi ở phía bị cô lập.**

## 7. Timeline split-brain: hai phía có thể cùng nhận ghi

Xét topology:

```text
Primary P, Replica R1, Replica R2
Sentinel S1, S2, S3 (quorum = 2)

Nhóm bị cô lập:
    P + S1 + Client A

Nhóm đa số:
    R1 + R2 + S2 + S3 + Client B
```

Giả sử ban đầu cùng có:

```text
account:42:status = PENDING
```

### 7.1. Diễn biến theo thời gian

| Mốc | Nhóm P/S1/Client A | Nhóm R1/R2/S2/S3/Client B |
| --- | --- | --- |
| T0 | P là primary, R1/R2 bắt kịp | Cùng trạng thái PENDING |
| T1 | Mạng bị chia; P còn phục vụ A | R1/R2 mất đường tới P |
| T2 | A ghi `SET status PAID` lên P; có thể nhận `OK` | S2/S3 thấy P SDOWN rồi ODOWN |
| T3 | P vẫn tưởng là primary | S2/S3 đủ quorum và đa số; bầu leader |
| T4 | A tiếp tục thấy PAID ở P | Leader promote R1 thành primary mới |
| T5 | P và R1 có dữ liệu lệch | B đọc/ghi R1 theo topology mới |
| T6 | Mạng nối lại | Sentinel lan truyền cấu hình mới |
| T7 | P được cấu hình thành replica của R1; thay đổi cục bộ có thể bị loại | Dữ liệu của primary mới trở thành nguồn replication |

**Kết quả có thể xảy ra:** ghi `PAID` từng trả `OK` trên P **không có trên R1** và bị mất khi P quay lại đồng bộ.

Đây là mô hình minh họa một failure mode hợp lệ; kết quả cụ thể phụ thuộc vào thời điểm replication, Sentinel election, network và dữ liệu đã được lưu/nhận trước đó.

### 7.2. Tại sao nhóm đa số không gửi lệnh “STOP WRITES” tới P?

Vì **đường mạng tới P đang bị ngắt**. Nhóm đa số không thể gửi `REPLICAOF`, `CLIENT KILL` hay bất kỳ lệnh điều khiển nào tới tiến trình P mà nó không thể liên lạc.

Không có cơ chế mặc định ép P ở phía khác **chứng minh quyền lease/epoch trước từng write**. Đây là giới hạn *fencing* của kiến trúc.

### 7.3. Sau khi mạng hồi phục, Redis có tự merge hai nhánh không?

Không có cơ chế merge dữ liệu tự động giống merge các phiên bản tài liệu trong một số hệ thống conflict-free.

Sentinel có xu hướng hội tụ về **cấu hình mới nhất theo epoch**. Primary cũ được reconfigure thành replica của primary hiện tại; dữ liệu phát sinh trên nhánh cũ có thể bị **loại bỏ khi đồng bộ lại**.

Nếu những ghi nhánh cũ có giá trị kinh doanh, ứng dụng cần **nguồn sự thật, event log, idempotency và reconciliation** riêng. Không thể kỳ vọng Redis tự cộng hai bộ đếm, hợp nhất hai Hash hay xử lý xung đột thanh toán đúng nghiệp vụ.

## 8. “Split-brain” trong Sentinel khác lỗi bầu hai leader ra sao?

Có hai tầng cần tách bạch:

1. **Control plane (Sentinel):** tìm primary, phát hiện lỗi, quyết định một failover hợp lệ theo quorum/đa số/epoch.
2. **Data plane (Redis nodes):** các Redis process nhận lệnh đọc/ghi từ client và sao chép dữ liệu bất đồng bộ.

Một nhóm thiểu số Sentinel **không thể authorize failover mới** khi thiếu đa số, nhưng Redis primary cũ trong nhóm đó **có thể còn phục vụ client**. Như vậy, control plane cố giữ một chuỗi cấu hình có thứ tự, còn data plane vẫn có thể nhìn thấy **hai đường ghi tạm thời**.

### 8.1. Hai câu khẳng định có thể cùng đúng

- “Sentinel không cho phép một phân vùng thiểu số bầu failover hợp lệ” — **đúng** về quyền failover.
- “Một primary cũ trong phân vùng thiểu số vẫn có thể nhận ghi” — **cũng đúng** khi chưa bị cách ly ghi.

Không đánh đồng bảo đảm của Sentinel election với bảo đảm dữ liệu như linearizability hoặc RPO=0.

### 8.2. Vì sao cần hiểu rõ trước khi tuyên bố HA?

HA giúp hệ thống tự động phục hồi khả năng phục vụ. Nhưng **availability**, **data correctness** và **durability** là các mục tiêu riêng:

| Mục tiêu | Sentinel đóng góp | Giới hạn |
| --- | --- | --- |
| Phát hiện primary lỗi | Theo dõi và đánh dấu SDOWN/ODOWN | Có thể nhầm partition với crash |
| Thăng cấp replica | Tự động failover khi đủ điều kiện | Replica mới có thể thiếu write mới nhất |
| Cập nhật routing | Thông báo địa chỉ primary mới | Client cũ có thể dùng endpoint cũ trong một khoảng |
| Fencing primary cũ | Có thể reconfigure khi liên lạc lại | Không đảm bảo chặn ghi ở phía partition ngay tức thì |
| Durability mỗi write | Không trực tiếp | Cần replication ACK/AOF/nguồn sự thật, vẫn có giới hạn |
| Hợp nhất nhánh dữ liệu | Không | Không tự merge các write xung đột |

## 9. Hai kiểu mất dữ liệu cần nhận diện

### 9.1. Mất ghi vì replica được promote chưa bắt kịp

Không cần hai primary cùng nhận ghi mới có thể mất dữ liệu:

```text
P nhận SET x 10, trả OK
R1 chưa nhận SET
P crash
Sentinel promote R1
R1 không có x=10
```

Đây là rủi ro thông thường của **asynchronous replication** tại thời điểm failover.

### 9.2. Mất ghi được tiếp nhận ở primary cũ trong partition

```text
Network partition
P cũ tiếp tục nhận INCR counter -> OK
R1 đã được promote ở nhóm đa số
Network hồi phục
P cũ trở thành replica, mất delta riêng
```

Đây là failure mode **split-brain** được nhấn mạnh trong bài. Nó có thể kéo dài nếu chính sách ghi không hạn chế primary không còn replica liên lạc.

### 9.3. Mất ghi và “lệnh timeout” khác nhau

Nếu client mất kết nối sau khi gửi `INCR`, có ít nhất ba khả năng:

- Command chưa đến Redis.
- Command đã thực thi nhưng phản hồi bị mất.
- Command đã thực thi trên primary cũ, sau đó bị mất do failover.

Không thể dùng riêng timeout để biết chắc nghiệp vụ đã xảy ra hay chưa. Retry `INCR` mù quáng có thể làm bộ đếm **tăng hai lần**, trong khi không retry có thể bỏ lỡ cập nhật.

Cần request ID, nguồn ghi có thể đối soát và chính sách retry phù hợp.

## 10. Giảm thiểu split-brain bằng min-replicas-to-write

Redis có hai cấu hình quan trọng trên **Redis data server primary**:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

Ý nghĩa: primary chỉ chấp nhận lệnh ghi nếu nó nhìn thấy tối thiểu **1 replica đủ khỏe**, được ước lượng từ ACK replication còn mới trong ngưỡng khoảng 10 giây.

Nếu P bị cô lập khỏi tất cả replica, sau khi không còn replica đủ điều kiện, P có thể **ngừng nhận ghi**.

### 10.1. Tác dụng trong timeline split-brain

```text
Mạng vừa bị chia:
  P có thể vẫn coi replica healthy
  => vẫn nhận ghi trong một khoảng ngắn

ACK replica quá cũ theo max-lag:
  P không còn đủ "good replicas"
  => từ chối mutation với NOREPLICAS

Mạng nối lại:
  Sentinel áp cấu hình primary mới
  => P thành replica của R1
```

Chính sách này có thể **giới hạn thời gian nhánh cũ tiếp tục nhận ghi**, nhưng không loại bỏ mọi rủi ro ghi bị mất.

### 10.2. Đọc cấu hình hiệu lực

Trên primary Redis có quyền đọc cấu hình:

```redis
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
INFO replication
```

Khi policy từ chối ghi vì không đủ replica khỏe, có thể nhận:

```text
NOREPLICAS Not enough good replicas to write.
```

Đây là tín hiệu **an toàn ghi**, không phải lỗi cú pháp hay lệnh không được Redis hỗ trợ.

### 10.3. Tại sao max-lag không phải “đợi 10 giây cho mỗi write”?

Redis **không chờ từng lệnh `SET`** có replica ACK trước khi trả OK chỉ vì cấu hình này. Nó kiểm tra số replica đã liên lạc/ACK gần đây theo ngưỡng.

Do đó, trong cửa sổ cho tới khi ACK replica được coi là quá cũ, primary bị partition có thể vẫn trả OK cho các write **chưa được bất kỳ replica nào nhận**.

### 10.4. Trade-off khả dụng và giới hạn dữ liệu

| Cấu hình | Ưu điểm | Chi phí/giới hạn |
| --- | --- | --- |
| Không đặt minimum replica | Primary có thể nhận ghi dù mọi replica mất liên kết | Dữ liệu có thể phân kỳ dài |
| `min-replicas-to-write 1`, max lag phù hợp | Giới hạn một số trường hợp ghi một mình | Có thể từ chối ghi khi replica/network lỗi |
| Ngưỡng replica cao hơn | Đòi nhiều bản sao khỏe trước khi nhận ghi | Giảm availability khi số replica không đủ |
| Max lag thấp | Phát hiện mất ACK nhanh hơn | Dễ chặn ghi khi mạng dao động |
| Max lag cao | Chịu jitter tốt hơn | Có thể chấp nhận ghi trong partition lâu hơn |

Không bật cấu hình mà không biết hệ thống có bao nhiêu replica và chúng được đặt ở đâu. Ví dụ đặt `min-replicas-to-write 2` khi chỉ có một replica sẽ khiến primary thường xuyên/luôn không đáp ứng điều kiện để ghi.

### 10.5. Không có fencing tuyệt đối

`min-replicas-to-write` **không**:
- Bắt buộc mọi write được ACK bởi replica trước khi trả `OK`.
- Đảm bảo write đến replica sau đó được chọn để failover.
- Ngăn mọi window split-brain ngắn.
- Đảm bảo durability ổ đĩa.
- Thay thế một hệ thống consensus có leader fencing khi yêu cầu RPO=0.

Đây là **giảm thiểu rủi ro**, không phải bằng chứng Redis Sentinel trở thành strongly consistent database.

## 11. WAIT: chờ ACK cho những ghi trước đó

Lệnh Redis:

```redis
WAIT numreplicas timeout
```

`numreplicas` là số replica muốn xác nhận, `timeout` tính bằng **mili giây**; giá trị `0` nghĩa là có thể chờ không giới hạn.

Ví dụ chạy **trên cùng connection tới primary**:

```redis
SET demo:sentinel:lab:order42 "PAID"
WAIT 1 1000
```

Nếu `WAIT` trả `1`, có ít nhất một replica xác nhận đã nhận các ghi trước đó của connection tới offset phù hợp trong thời gian chờ.

### 11.1. Phải kiểm tra số trả về

```text
SET -> OK
WAIT 2 1000 -> 1
```

Kết quả này **không đạt yêu cầu hai replica ACK**. Nhưng nó **không rollback** `SET` và không chứng minh ghi chưa thực thi. Phần lớn nguy cơ nằm ở việc ứng dụng coi kết quả WAIT thiếu ACK là “chưa ghi” rồi gửi lại thao tác không idempotent.

### 11.2. WAIT không bảo đảm không mất dữ liệu khi failover

Khi `WAIT 1` đã trả `1`:
- Một replica đã nhận ghi.
- Nhưng Sentinel có thể **promote replica khác** chưa có ghi đó nếu tình hình topology/ràng buộc buộc phải chọn khác.
- Replica đã nhận ghi có thể mất trạng thái do crash/persistence.
- Không có bảo đảm giao dịch quorum đồng bộ/consensus.

Redis xác nhận `WAIT` **cải thiện an toàn dữ liệu trong thực tế**, không tạo strongly consistent store.

### 11.3. Không gọi WAIT trên connection không liên quan

Redis theo dõi offset các lệnh ghi trong ngữ cảnh **một client connection**. Nếu Java ghi bằng connection A rồi pool cấp connection B để gọi `WAIT`, kết quả trên B **không chứng minh** write trên A đã tới đủ replica.

Hãy giữ transaction kiểm tra này trên đúng connection tới primary, hoặc dùng API có contract tương đương được client hỗ trợ rõ ràng.

### 11.4. Không mong WAIT blocking trong Lua/MULTI

Trong context không cho blocking như script hoặc `MULTI`, `WAIT` không chờ theo cách thông thường. Nếu cần đợi ACK, gọi `WAIT` **sau** thao tác ghi đã hoàn tất trên kết nối phù hợp và kiểm tra giá trị trả về.

## 12. WAITAOF: xác nhận fsync AOF, không phải phép màu

Redis 7.2+ cung cấp:

```redis
WAITAOF numlocal numreplicas timeout
```

Nó có thể chờ các ghi trước đó trên **connection hiện tại** được fsync vào AOF của primary local và/hoặc một số replica.

| Đối số | Ý nghĩa |
| --- | --- |
| `numlocal` | `0` hoặc `1`, có cần local primary fsync AOF không |
| `numreplicas` | Số replica cần xác nhận fsync AOF |
| `timeout` | Giới hạn chờ, mili giây; `0` có thể chờ vô hạn |

Ví dụ, trên instance phù hợp **đã bật AOF**:

```redis
SET demo:sentinel:lab:order42 "PAID"
WAITAOF 1 1 1000
```

Ví dụ response khi đạt điều kiện:

```text
1) (integer) 1    # local primary fsynced
2) (integer) 1    # one replica fsynced
```

Đây là output minh họa; khi timeout có thể trả giá trị thấp hơn. Ứng dụng phải kiểm tra **cả hai số**.

### 12.1. Các điều kiện sử dụng

- Có từ Redis 7.2.
- Không dùng trên replica.
- `numlocal=1` yêu cầu local primary **đã bật AOF**.
- Không chờ blocking bình thường ở context `MULTI`/Lua.
- Không bảo đảm replica được promote sẽ là chính replica đã fsync.
- Không tự bảo đảm transaction nghiệp vụ của database ngoài Redis.

Ngay cả khi dữ liệu đã fsync ở vài instance, các sự kiện như failover chọn nhánh khác và reconfiguration vẫn có thể gây mất dữ liệu được ACK theo những điều kiện ngoài phạm vi chỉ của `WAITAOF`.

## 13. So sánh các cơ chế giảm rủi ro

| Cơ chế | Vấn đề chính nó giải quyết | Vấn đề **không** giải quyết |
| --- | --- | --- |
| Quorum SDOWN/ODOWN | Có đủ Sentinel đồng ý primary mất liên lạc không | Primary cũ còn nhận ghi hay không |
| Majority/epoch | Cấp quyền leader failover và thứ tự cấu hình | Không đồng bộ mọi write trên data nodes |
| `min-replicas-to-write` | Chặn ghi khi số replica khỏe thấp hơn ngưỡng | Mỗi write được replica ACK, split-brain window bằng 0 |
| `WAIT` | Đợi số replica ACK nhận các ghi trên connection | Fsync, bầu chọn chính replica đã ACK |
| `WAITAOF` | Đợi fsync AOF local/replica theo ngưỡng | Consensus, transaction đa hệ thống |
| RDB/AOF | Tăng khả năng phục hồi trạng thái tại node | Tự merge nhánh dữ liệu hoặc bảo vệ mọi ACK failover |
| Client Sentinel-aware | Tìm primary hiện tại, reconnect khi topology đổi | Fencing primary cũ, exactly-once |
| Request idempotency | Giảm ghi trùng khi retry | Cứu một write đã mất nếu không có nguồn kiểm toán |
| Durable source of truth/outbox | Hỗ trợ đối soát/replay nghiệp vụ | Không tự làm Redis Sentinel thành CP store |

Không tìm “một công tắc” để giải quyết toàn bộ split-brain, data loss và retry. Bảo vệ thực tế là **tổ hợp nhiều cơ chế** phù hợp với dữ liệu.

## 14. Tính đúng đắn khi primary cũ vẫn tiếp tục ghi

Giả sử ứng dụng thực hiện:

```redis
INCR demo:sentinel:lab:paid-orders
```

Trên P cũ lúc partition:

```text
P cũ trả 101
R1 mới chỉ có 100

Network nối lại:
  P cũ bị chuyển thành replica
  Dữ liệu được đồng bộ theo R1
  paid-orders trở lại 100
```

Nếu một API đã thông báo cho người dùng “đơn hàng thứ 101 đã được thanh toán”, Redis Sentinel không thể tự giải thích hay sửa sai nghiệp vụ.

### 14.1. Không chỉ là một số đếm

Các dữ liệu sau cũng có thể bị ảnh hưởng:
- Trạng thái thanh toán/đơn hàng.
- Session hoặc quyền đã thu hồi.
- Inventory reserve và số lượng còn lại.
- Job đã thêm vào Stream/List nhưng chưa được nhân bản.
- Token/chỉ số dùng để chống xử lý trùng.
- Trạng thái Saga hoặc outbox nếu chỉ lưu trên nhánh Redis cũ.

### 14.2. Marker idempotency trong Redis cũng có thể bị mất

Một design phổ biến dùng:

```text
SET dedup:{eventId} processed NX EX 86400
```

Nếu marker này chỉ tồn tại trên P cũ và bị mất sau failover, request retry có thể **được xử lý lại** như mới.

Do đó, với nghiệp vụ có giá trị lớn, marker idempotency và lịch sử nghiệp vụ cần đặt trong **nguồn lưu đủ bền** theo SLA. Một Redis key đơn thuần trên Sentinel không thể chứng minh việc chống trùng mãi mãi qua mọi partition.

### 14.3. Công việc bắt buộc không nên chỉ dùng Pub/Sub

Nếu một service publish sự kiện “đã thanh toán” qua Redis Pub/Sub, subscriber offline có thể mất sự kiện ngay cả khi không có split-brain; Pub/Sub không cung cấp log/ACK/replay. Redis Streams có lưu entry/consumer group nhưng vẫn phải đánh giá replication/persistence và failover khi dùng Sentinel.

Nếu **mọi** sự kiện phải được xử lý, cân nhắc transactional outbox, broker/DB phù hợp, retention và idempotency consumer.

## 15. Client Sentinel-aware: discovery cũng có trạng thái cũ

Một client Redis Sentinel-aware thường biết:
- **Tên nhóm primary** (ví dụ `mymaster`), không chỉ một hostname cố định.
- **Danh sách nhiều Sentinel endpoint** để có thể hỏi khi một Sentinel mất liên lạc.
- Chính sách timeout, xác thực và TLS.
- Cách phát hiện role của Redis node và cập nhật connection pool khi topology đổi.

Lệnh discovery trên một Sentinel:

```redis
SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

Phản hồi có dạng:

```text
1) "10.10.0.12"
2) "6379"
```

Đây là một **ví dụ minh họa**, không phải địa chỉ chắc chắn của mọi triển khai.

### 15.1. Quy trình discovery tốt

Theo đặc tả client của Redis, ứng dụng nên:

1. Thử liên lạc một trong các Sentinel đã cấu hình với timeout ngắn.
2. Gọi `SENTINEL GET-MASTER-ADDR-BY-NAME mymaster`.
3. Nếu Sentinel không biết nhóm hoặc không trả lời, thử Sentinel khác.
4. Kết nối tới địa chỉ Redis vừa nhận.
5. Xác minh node thực sự đang là primary bằng `ROLE` (hoặc chỉ số role tương đương).
6. Nếu role không khớp hoặc connection lỗi, bắt đầu lại quy trình discovery.
7. Trên reconnect do timeout/socket error/failover, **hỏi Sentinel lại**, không sử dụng mãi địa chỉ đã cache.

### 15.2. Một Sentinel có thể báo địa chỉ đã cũ

Trong partition, một Sentinel chưa nhận cấu hình epoch mới có thể vẫn trả về primary P cũ. Redis client specification khuyến nghị **kiểm tra ROLE** trên Redis endpoint vừa được discovery.

Nhưng cần hiểu giới hạn còn lại: nếu Sentinel cũ và primary P cũ cùng đang ở một nhánh partition, P có thể vẫn trả `ROLE=master`. Vì vậy **kiểm tra ROLE không đủ để chứng minh P là primary hợp lệ toàn hệ thống ở thời điểm đó**.

Bảo vệ dữ liệu quan trọng cần quy trình failover/fencing/source of truth phù hợp, không chỉ hai lời gọi discovery + ROLE.

### 15.3. Sentinel Pub/Sub event là tín hiệu, không phải nguồn sự thật duy nhất

Sentinel có thể phát các event như `+switch-master`. Client được quyền theo dõi event có thể phản ứng nhanh hơn bằng cách khám phá lại primary.

Tuy nhiên, event Pub/Sub có thể bị **mất khi client offline**. Trên reconnect, vẫn phải gọi discovery theo quy trình; không dùng “đã subscribe event” thay cho xử lý lỗi socket và xác minh role.

### 15.4. Kết nối đã mượn từ pool có thể bị stale

Một connection được lấy từ pool ngay trước failover có thể vẫn đang trỏ tới P cũ. Nếu khi dùng connection đó lại bị lỗi:
- Không tiếp tục gửi write vô hạn vào P.
- Đóng/loại bỏ connection lỗi và để client quản lý pool theo topology mới.
- Phân loại trạng thái write có thể **đã thực thi nhưng mất response**.
- Retry chỉ với hợp đồng idempotency hoặc có thể đối soát.
- Không tự cho phép ghi vào replica để “bỏ qua” lỗi `READONLY`.

Redis Sentinel có cơ chế ngắt một số client connections khi cấu hình lại instance, nhưng không có bảo đảm nó có thể ngắt P qua network partition đang chia cắt.

## 16. Java/Jedis: kết nối qua Sentinel và tránh retry mù

Với Jedis cũ và một số dự án đang hoạt động, `JedisSentinelPool` hỗ trợ định tuyến đến Redis primary qua nhiều Sentinel endpoint. Từ **Jedis 7.2.0**, thư viện giới thiệu `RedisSentinelClient` là API mới thay thế `JedisSentinelPool`; ở những phiên bản mới, lớp cũ được đánh dấu deprecated. Vì vậy hãy kiểm tra phiên bản dependency thực tế khi triển khai.

Ví dụ theo API `JedisSentinelPool` được hỗ trợ trong các bản Jedis liên quan:

```java
import java.util.Set;

import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisSentinelPool;
import redis.clients.jedis.exceptions.JedisConnectionException;
import redis.clients.jedis.exceptions.JedisDataException;

public final class SentinelOrderDemo {
    private static final String SERVICE = "mymaster";

    public static void main(String[] args) {
        Set<String> sentinels = Set.of(
            "127.0.0.1:26379",
            "127.0.0.1:26380",
            "127.0.0.1:26381"
        );

        // Chỉ dành cho môi trường lab không bật auth/TLS.
        // Production: cấu hình user/password/TLS và timeout riêng
        // cho Redis data nodes và Sentinel endpoints.
        try (JedisSentinelPool pool =
                 new JedisSentinelPool(SERVICE, sentinels)) {

            try (Jedis primary = pool.getResource()) {
                String key = "demo:sentinel:order:42";
                primary.set(key, "PENDING");
                System.out.println("Primary read: " + primary.get(key));
            }
        } catch (JedisConnectionException error) {
            // Không thể kết luận ghi chưa được Redis thực thi
            // nếu socket mất phản hồi sau khi request đã gửi.
            System.err.println("Redis connection/topology error: " + error);
        } catch (JedisDataException error) {
            // Ví dụ: READONLY, NOREPLICAS, lỗi command.
            System.err.println("Redis command rejected: " + error);
        }
    }
}
```

**Chú ý:** các port `26379..26381` là Sentinel, còn cổng Redis data node thường khác (ví dụ `6379`). Java client phải liên lạc với **Sentinel để discovery**, sau đó dùng connection tới **Redis primary** để gọi `SET`/`GET`.

### 16.1. Không “fix” lỗi bằng ghi thẳng tới endpoint cũ

Ví dụ xấu:

```java
// Sai về kiến trúc HA: hard-code primary cũ.
try (Jedis redis = new Jedis("10.10.0.11", 6379)) {
    redis.incr("prod:shop:payments");
}
```

Nếu topology đổi, ứng dụng có thể gửi write vào node cũ, replica hoặc primary cũ trong partition. Cần **khám phá primary qua Sentinel**, nhưng vẫn nhớ cơ chế discovery không tự đảm bảo RPO=0.

### 16.2. Retry INCR không có idempotency

Giả sử:

```text
Java -> INCR counter -> Redis thực thi, trả 101
Connection rớt trước khi Java nhận phản hồi
Java retry INCR counter -> tăng thêm một lần
```

Không đủ căn cứ để phân biệt lỗi này bằng một `catch (Exception)` rồi retry. Hướng xử lý:
- Dùng `requestId` nghiệp vụ cố định qua retry.
- Thiết kế cập nhật idempotent/từ nguồn giao dịch đáng tin.
- Ghi nhận outcome **unknown** nếu không thể chứng minh kết quả.
- Reconcile sau failover trước khi phát hành giao dịch hoặc thay đổi số dư.

Marker idempotency **chỉ lưu trong Redis nhánh cũ** có thể mất trong failover, nên với thanh toán/inventory quan trọng cần nguồn kiểm toán và trạng thái bền vững phù hợp.

### 16.3. Không trộn các connection khi dùng WAIT

Nếu workflow gồm `SET` rồi `WAIT`, hãy dùng **cùng Jedis resource/connection** và kiểm tra số ACK:

```java
try (Jedis jedis = pool.getResource()) {
    jedis.set("demo:sentinel:lab:status", "PAID");
    long acknowledged = jedis.waitReplicas(1, 1000);
    if (acknowledged < 1) {
        // Ghi trên primary có thể đã thành công.
        // Không được coi thao tác là "chưa ghi" để retry mù.
        throw new IllegalStateException(
            "Required replica ACK was not observed");
    }
}
```

Ví dụ này minh họa ý tưởng; **chữ ký method WAIT của Jedis có thể thay đổi giữa phiên bản**. Xác minh API của dependency trước khi biên dịch. Khi exception, service cần chính sách đối soát thay vì ném lỗi rồi tự động retry write.

### 16.4. API mới RedisSentinelClient

Ở dự án dùng Jedis 7.2+ mới, ưu tiên hướng dẫn `RedisSentinelClient` theo phiên bản thư viện để thay thế các class deprecated. Không giả định constructor/builder của API mới giống hoàn toàn `JedisSentinelPool`; xác minh tài liệu/kiểu cấu hình cho Sentinel auth, Redis auth, TLS, timeout và pool.

## 17. Bố trí Sentinel và network topology

Redis khuyến nghị triển khai **ít nhất ba Sentinel trên các máy/failure domain khác nhau** cho một nhóm HA thông thường. Ba Sentinel chạy chung một host/VM không mang lại bảo vệ trước việc host đó mất hoàn toàn.

Ví dụ:

```text
Failure domain A            Failure domain B       Failure domain C
+------------------+       +------------------+   +------------------+
| Redis P           |       | Redis R1         |   | Redis R2         |
| Sentinel S1       |       | Sentinel S2      |   | Sentinel S3      |
+------------------+       +------------------+   +------------------+
          |                           |                      |
          +---------------------------+----------------------+
                        Quorum=2 / Majority=2
```

### 17.1. Cân bằng availability và mức độ cô lập

Bố trí S1/S2/S3 trải trên ba failure domain giúp đa số Sentinel còn tồn tại nếu một domain mất. Nhưng:
- Một mạng phân vùng có thể cắt primary cũ khỏi phần lớn Sentinels.
- Client ở phía primary cũ vẫn có thể tiếp tục ghi trong một cửa sổ.
- Replica được chọn thăng cấp có thể chưa bắt kịp.
- Không nên coi “3 AZ” là bảo đảm strong consistency.

### 17.2. Sentinel cần ghi cấu hình runtime

Sentinel lưu trạng thái và thông tin cấu hình mới để duy trì sau restart. Đường dẫn/config được quản lý phải có quyền ghi cần thiết theo cách Sentinel được deploy, và cấu hình không nên được quản lý bằng cách ghi đè mù gây mất state vừa được tự cập nhật.

Trong container/orchestrator, cần thiết kế persistence/volume và quy trình cập nhật configuration phù hợp. Không dùng file read-only sai cách khiến Sentinel không thể lưu thông tin cần thiết cho hoạt động.

### 17.3. Các endpoint công khai và private networking

Một vấn đề vận hành thực tế là địa chỉ/IP mà Redis và Sentinel quảng bá có thể không truy cập được từ nơi client/peer chạy, ví dụ NAT, container networking hoặc DNS thay đổi. Phải kiểm tra:
- Redis node có thể liên lạc các Sentinel cần thiết.
- Sentinels có thể liên lạc nhau theo những địa chỉ mà chúng khám phá.
- Sentinel có thể liên lạc data Redis nodes.
- Client Java có thể truy cập địa chỉ primary trả về từ `GET-MASTER-ADDR-BY-NAME`.
- Firewall không chỉ mở Sentinel port mà quên Redis data port.
- TLS/ACL được cấu hình đúng ở **cả** Sentinel và Redis.

Một cấu hình HA về mặt logic đúng nhưng endpoint unreachable vẫn có thể khiến client không tìm được primary sau failover.

## 18. Các cấu hình Sentinel tác động failover

Ví dụ cấu hình **minh họa**, không dùng nguyên xi cho production:

```conf
port 26379
sentinel monitor mymaster 10.10.0.11 6379 2
sentinel down-after-milliseconds mymaster 10000
sentinel failover-timeout mymaster 60000
sentinel parallel-syncs mymaster 1
```

### 18.1. sentinel monitor

`sentinel monitor mymaster <ip> <port> <quorum>` định danh nhóm primary và quorum cần để đánh dấu ODOWN. Tên `mymaster` là tên logic mà client dùng cho discovery.

Nếu dùng DNS, thay đổi địa chỉ động hoặc cơ sở hạ tầng khác, cần xét hỗ trợ/thiết lập phù hợp theo phiên bản; không tự cho rằng mọi phiên bản resolve lại DNS như nhau.

### 18.2. down-after-milliseconds

Đặt ngưỡng để **một Sentinel** chuyển node sang SDOWN.

- Quá thấp: có thể phản ứng với jitter, GC pause, disk stall hoặc mạng chập chờn.
- Quá cao: phát hiện lỗi và phục hồi lâu hơn.
- Không bảo đảm sau đúng N ms thì failover đã hoàn tất.

### 18.3. failover-timeout

`failover-timeout` liên quan timeout và lịch phối hợp các pha failover; nó không phải một con số đơn giản “Redis sẽ failover xong đúng 60 giây”.

Trong một số tình huống, Sentinel sẽ trì hoãn thử lại khi một failover đã không thành công để tránh nhiều nỗ lực đồng thời thiếu kiểm soát.

### 18.4. parallel-syncs

`parallel-syncs` giới hạn số replica được cấu hình đồng bộ theo primary mới **song song** sau failover. Giá trị lớn có thể thúc đẩy quá trình tái đồng bộ nhưng tăng tải primary mới; giá trị nhỏ có thể kéo dài thời gian phục hồi replica.

### 18.5. Quorum khác chính sách min-replicas

Hai nhóm cấu hình nằm ở **những phần khác nhau**:

```conf
# Sentinel config (control plane)
sentinel monitor mymaster 10.10.0.11 6379 2

# Redis data server config (data plane)
min-replicas-to-write 1
min-replicas-max-lag 10
```

Quorum dùng để **nhận định down/failover**, min-replicas dùng để **điều kiện primary nhận ghi**. Không đánh đồng hoặc đặt sai chỗ rồi tin rằng một giá trị thay đổi cả hai cơ chế.

## 19. Quan sát Sentinel bằng lệnh chỉ đọc

Trên Sentinel endpoint (ví dụ `127.0.0.1:26379` trong lab), dùng:

```redis
SENTINEL MASTERS
SENTINEL MASTER mymaster
SENTINEL REPLICAS mymaster
SENTINEL SENTINELS mymaster
SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
SENTINEL CKQUORUM mymaster
```

Một số phiên bản cũ có command/alias `SENTINEL SLAVES`; trong tài liệu hiện đại dùng `SENTINEL REPLICAS`.

### 19.1. Ý nghĩa từng lệnh

| Lệnh | Câu hỏi | Không suy ra được |
| --- | --- | --- |
| `SENTINEL MASTERS` | Sentinel này biết những nhóm primary nào | Trạng thái mọi client |
| `SENTINEL MASTER mymaster` | Góc nhìn về nhóm, flags/epoch/cấu hình | Toàn hệ thống không thể split-brain |
| `SENTINEL REPLICAS mymaster` | Những replica mà Sentinel đang theo dõi | Mỗi replica giữ đủ mọi write đã ACK |
| `SENTINEL SENTINELS mymaster` | Những peer Sentinel đang được biết | Khả năng kết nối từ mọi client mạng khác |
| `SENTINEL GET-MASTER-ADDR-BY-NAME` | Địa chỉ primary theo Sentinel này | Endpoint chắc chắn có dữ liệu mới nhất |
| `SENTINEL CKQUORUM mymaster` | Có đủ Sentinel để đạt quorum/authorization không | Failover đã thành công hoặc không còn rủi ro mất dữ liệu |

### 19.2. CKQUORUM và thông báo NOQUORUM

```redis
SENTINEL CKQUORUM mymaster
```

Khi không đủ số Sentinel liên lạc được để đạt quorum hoặc majority authorization, có thể nhận lỗi `NOQUORUM`.

Đây là chỉ số quan trọng cho monitoring vì một Sentinel đơn lẻ vẫn chạy có thể **không đủ quyền failover**. Tuy nhiên `CKQUORUM` chỉ phản ánh góc nhìn tại một thời điểm; phải kiểm tra trên nhiều Sentinel/partition phù hợp.

### 19.3. Dữ liệu runtime của Redis data nodes

Trên primary và replica, dùng:

```redis
ROLE
INFO replication
INFO persistence
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
```

- `ROLE`: master hay slave/replica theo chính node.
- `INFO replication`: link, offset, số replica, sync state.
- `INFO persistence`: RDB/AOF status; không thay thế replication.
- `min-replicas-*`: chính sách chặn ghi khi không đủ replica khỏe.

Nếu Sentinel trả địa chỉ P nhưng `ROLE` trên P báo `slave`, client phải **khám phá lại**, không tiếp tục ghi.

## 20. Event log Sentinel: dựng lại timeline sự cố

Sentinel phát log/event cho các trạng thái và thao tác failover. Những tên phổ biến gồm:

| Event | Diễn giải khái quát |
| --- | --- |
| `+sdown` | Sentinel cục bộ coi một instance down |
| `-sdown` | Sentinel bỏ đánh giá SDOWN |
| `+odown` | Có đủ đánh giá để chuyển sang ODOWN |
| `-odown` | Không còn ODOWN trong góc nhìn Sentinel |
| `+try-failover` | Sentinel thử khởi tạo failover |
| `+elected-leader` | Sentinel giành quyền leader |
| `+selected-slave` | Chọn replica ứng viên để promote (log có thể giữ tên cũ) |
| `+promoted-slave` | Replica ứng viên đã được promote |
| `+switch-master` | Cấu hình master được chuyển sang địa chỉ mới |
| `+failover-end` | Một chu kỳ failover đã kết thúc |
| `+slave-reconf-done` | Một replica được cấu hình lại sau failover |

Tên event và số lượng log phụ thuộc phiên bản và tình trạng hệ thống; không giả định **mỗi** failover đều tạo ra đúng một dòng cho **mọi** event ở **mọi** Sentinel.

### 20.1. Đọc log theo thứ tự thời gian của từng nguồn

Khi điều tra:
1. Ghi timestamp (đồng bộ đồng hồ giữa máy nếu có thể).
2. Thu log của **từng Sentinel**, không chỉ một.
3. Thu log **primary cũ**, **primary mới**, replica và Java client.
4. Đối chiếu thời điểm mất network, ODOWN, bầu leader, promote, switch-master, reconnect.
5. Xác định khoảng thời gian **P cũ vẫn nhận ghi**.
6. Đối soát những write đã ACK nhưng không xuất hiện trên primary mới.

Một log `+switch-master` không phải chứng cứ mọi application đã chuyển xong, càng không phải chứng cứ RPO=0.

### 20.2. Event Pub/Sub không phải log lưu lịch sử

Các event qua Sentinel Pub/Sub chỉ đến client đang subscribe; nếu consumer offline, nó có thể bỏ lỡ event. Vì vậy, công cụ observability nên lưu log/metric bền ở hệ thống giám sát độc lập, thay vì chỉ trông vào một subscriber nhận mọi event.

## 21. Lab A — Kiểm tra quorum và topology mà không phá mạng

**Điều kiện:** có Redis Sentinel lab chứa **3 Sentinel + 1 primary + ít nhất 1 replica**, không có dữ liệu production. Mọi địa chỉ trong ví dụ là minh họa, phải thay theo lab thực.

Trên terminal kết nối Sentinel:

```bash
redis-cli -h 127.0.0.1 -p 26379
```

Sau khi vào prompt:

```redis
PING
SENTINEL MASTER mymaster
SENTINEL REPLICAS mymaster
SENTINEL SENTINELS mymaster
SENTINEL CKQUORUM mymaster
SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

**Kỳ vọng:** nhìn thấy nhóm primary `mymaster`, các replica/Sentinel đã được biết, có điều kiện CKQUORUM phù hợp và nhận địa chỉ primary theo góc nhìn Sentinel.

### 21.1. Chạy từ nhiều Sentinel

Trên S1/S2/S3, chạy cùng nhóm lệnh quan sát. Nếu các Sentinel có thông tin khác nhau tạm thời, ghi lại nguyên nhân và mốc thời gian. Không tự cho rằng Sentinel đầu tiên trả một primary address là chân lý duy nhất trong mọi partition.

### 21.2. Xác minh role Redis data node

Từ endpoint primary vừa discovery:

```redis
ROLE
INFO replication
```

Hãy xác minh `ROLE` báo master. Sau đó kết nối replica theo thông tin Sentinel, chạy `ROLE` và xem trạng thái replication. Đây là dữ kiện cần thiết trước khi tạo một test failover có kiểm soát.

### 21.3. Câu hỏi

1. `CKQUORUM` thành công có chứng minh rằng P cũ không thể nhận ghi khi network partition không?
2. Quorum=2 với 5 Sentinel, cần mấy phiếu cấp quyền failover?
3. `SENTINEL MASTER` trên hai Sentinel khác nhau có thể tạm lệch nhau trong partition không?
4. `ROLE` trả `master` trên P cũ có đủ chứng minh đó là primary được đa số Sentinel công nhận không?

## 22. Lab B — Phân tích partition bằng mô hình trên giấy

Không cần chạy bất cứ lệnh phá mạng nào để hiểu timeline.

Đặt topology:

```text
Nhóm A: P, S1, client A
Nhóm B: R1, R2, S2, S3, client B
Quorum: 2
```

Đọc các bước:

1. T0: P, R1, R2 cùng có `counter=10`.
2. T1: mạng chia nhóm, P không liên lạc được R1/R2.
3. T2: client A gửi `INCR counter` tới P.
4. T3: S2/S3 nhận định P SDOWN rồi ODOWN.
5. T4: đủ majority; R1 được promote làm primary mới.
6. T5: client B gửi `INCR counter` tới R1.
7. T6: mạng hồi phục; P trở thành replica của R1.

Câu hỏi:

- Nếu P tại T2 trả `11` và R1 tại T5 cũng trả `11`, hai lần tăng có được cộng lại thành `12` tự động không?
- Nếu ứng dụng đã ghi hóa đơn dựa trên giá trị `11` ở P, dữ liệu Redis sau T6 còn chứng cứ không?
- Nếu bật `min-replicas-to-write 1` với max-lag=10, những write nào **có thể** được chặn và vì sao không chặn tức thì?
- Nếu client A dùng một Sentinel S1 không cập nhật, điều gì xảy ra với master discovery?

**Đáp án định hướng:** Redis không merge hai bộ đếm nhánh như CRDT; một nhánh có thể bị bỏ khi P đồng bộ lại. Cần durable event log/source of truth để tính toán đúng các sự kiện nghiệp vụ.

## 23. Lab C — Kiểm thử partition thật nhưng chỉ trong môi trường cô lập

Thử nghiệm mạng phân vùng phải được **đội vận hành cho phép** và chạy trong một Cluster/VM/container **dành riêng cho thử nghiệm**, có snapshot/reset script và không có dữ liệu thật. Không cung cấp một lệnh phá network production có thể được copy vô tình.

### 23.1. Chuẩn bị

- Ba Redis data instance riêng: P, R1, R2.
- Ba Sentinel S1, S2, S3 ở các failure domain/network namespace phù hợp.
- Hai client A/B được đặt có chủ đích ở hai phía.
- Một key lab `demo:sentinel:partition:counter`.
- Bộ ghi log ngoài Redis theo dõi requestId, server endpoint, response và timestamp.
- Phương án rollback/reset toàn bộ topology khi kết thúc.
- Baseline `ROLE`, `INFO replication` và `SENTINEL CKQUORUM` đều khỏe.

### 23.2. Thứ tự thử nghiệm

1. Khởi tạo `counter=0` trên P, chờ các replica bắt kịp.
2. Tạo partition theo sơ đồ **P+S1+A / R1+R2+S2+S3+B** bằng công cụ mạng trong môi trường cô lập.
3. Ghi nhận thời điểm S2/S3 chuyển từ SDOWN sang ODOWN.
4. Ghi nhận thời điểm failover được authorize và R1 trở thành primary.
5. Trong khoảng partition, thử các write **chỉ với key demo** từ A tới P; ghi nhận thành công hay `NOREPLICAS`.
6. Thử các write từ B tới primary mới; ghi nhận endpoint.
7. Phục hồi mạng, cho Sentinel hội tụ, quan sát P được reconfigure.
8. So sánh dữ liệu cuối với **nhật ký external của từng request**, phân loại write tồn tại/mất/trùng.
9. Reset lab trước khi chạy lại với cấu hình `min-replicas-*` khác.

### 23.3. Hai biến thể cần so sánh

| Biến thể | Chính sách Redis data node | Điều cần quan sát |
| --- | --- | --- |
| A — Không hạn chế replica khỏe | Không yêu cầu minimum replica cho write | P cũ có thể nhận ghi lâu khi A vẫn truy cập được |
| B — Yêu cầu replica khỏe | `min-replicas-to-write 1`, `min-replicas-max-lag 10` | P cũ có thể ngừng nhận ghi sau khi ACK replica quá cũ |

**Không suy từ một lần test** rằng mọi write được bảo vệ. Kiểm tra nhiều timing, độ trễ mạng và cách failover chọn replica.

### 23.4. Không phá mạng của máy host đang làm việc

Tránh chạy những lệnh chỉnh firewall toàn hệ thống, tắt interface mạng của host hoặc ngắt port Redis production. Dùng network namespace/virtual network của testbed hoặc cơ chế lỗi giả lập đã được kiểm soát, đảm bảo có đường quản trị ngoài băng để khôi phục.

## 24. Lab D — WAIT/WAITAOF và dữ liệu đã ACK

Với Redis lab có replica, dùng **một connection interactive tới primary**:

```redis
SET demo:sentinel:lab:payment:req-001 "PENDING"
WAIT 1 1000
```

Giải thích:
- Nếu WAIT trả 1, một replica ACK các ghi trước đó.
- Nếu WAIT trả 0, dữ liệu vẫn có thể **đã được primary ghi**.
- Nếu primary crash sau đó, Redis không hứa mọi write có WAIT=1 đều được promote đúng replica đã nhận.

Trên Redis 7.2+ có AOF thích hợp:

```redis
SET demo:sentinel:lab:payment:req-001 "PAID"
WAITAOF 1 1 1000
```

Kiểm tra hai giá trị trả về. Không cho rằng giá trị `(1,1)` đồng nghĩa business transaction có exactly-once hay đã commit vào database thanh toán.

### 24.1. Sai lầm phổ biến với redis-cli

Hai lệnh `redis-cli -p 6379 SET ...` và `redis-cli -p 6379 WAIT 1 1000` chạy từ **hai process/connection riêng** không tạo cùng ngữ cảnh client offset như khi gõ hai lệnh trên một connection interactive.

Khi muốn test WAIT, giữ đúng connection đã thực hiện ghi.

### 24.2. Kiểm thử bị thiếu replica

Nếu yêu cầu `WAIT 2 1000` nhưng chỉ có một replica online, response có thể là `1` hoặc thấp hơn. Lệnh `WAIT` không biến ghi trước đó thành một transaction tự rollback; cần lưu trạng thái outcome riêng.

## 25. Runbook khi nhận cảnh báo partition/split-brain

### Bước 1. Khoanh vùng nhưng không làm mất chứng cứ

- Có bao nhiêu primary Redis process vẫn báo `ROLE=master`?
- Các client đang gửi write tới node nào?
- Sentinel nào thấy `SDOWN`/`ODOWN`, epoch nào được quảng bá?
- Có Sentinel majority reachable không?
- Data replication link đang `up` hay `down`?
- Có dấu hiệu dữ liệu hai nhánh phân kỳ không?
- Có service nào đã phát side effect ngoài Redis dựa trên nhánh cũ không?

Không restart P cũ hoặc ép `REPLICAOF` ngay trước khi thu đủ bằng chứng/backup phục vụ đối soát; thao tác đồng bộ lại có thể làm mất trạng thái nhánh cũ còn nằm trong RAM.

### Bước 2. Thu thông tin ở từng thành phần

Trên Sentinel:

```redis
SENTINEL MASTER mymaster
SENTINEL SENTINELS mymaster
SENTINEL REPLICAS mymaster
SENTINEL CKQUORUM mymaster
SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

Trên Redis data node:

```redis
ROLE
INFO replication
INFO persistence
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
```

Ở client:
- Endpoint đã gửi lệnh ghi, requestId và kết quả.
- Timeout, `READONLY`, `NOREPLICAS`, chuyển primary/connection.
- Các lần retry và thời điểm nhận acknowledgement.

### Bước 3. Ngăn viết thêm vào nhánh sai theo runbook

Mục tiêu là **chấm dứt các đường ghi mâu thuẫn** mà không làm mất dữ liệu có thể phục hồi:

- Cho ứng dụng ngừng/giới hạn ghi hoặc tạm fail-closed với nghiệp vụ quan trọng.
- Dùng cơ chế định tuyến, firewall/fencing đã được tổ chức thiết kế và kiểm soát.
- Xác nhận primary hiện tại theo Sentinel majority/topology trước khi đưa lại traffic.
- Không tùy tiện gửi `REPLICAOF NO ONE` hoặc `SENTINEL FAILOVER` để “tạo thêm primary”.
- Không tắt `min-replicas-to-write` chỉ để mở lại traffic trong lúc điều tra.

Nếu dữ liệu tài chính không thể chấp nhận sai khác, có thể cần **dừng thao tác nhạy cảm** cho tới khi kết quả được đối soát.

### Bước 4. Thu và bảo vệ dữ liệu nhánh cũ khi cần

Khi P cũ đã bị cô lập và trước khi nó bị reconfigure thành replica, có thể còn những write chưa được nhân bản. Nếu giá trị kinh doanh yêu cầu kiểm tra, nhân viên có quyền cần theo **quy trình lưu chứng cứ/an toàn dữ liệu** phù hợp.

Không tự động đọc file RDB cũ rồi merge nguyên khối vào primary mới. Redis không biết semantics của từng request; merge phải dựa trên event ID và quy tắc nghiệp vụ, tránh cộng đếm hoặc thanh toán trùng.

### Bước 5. Xác minh hội tụ

- Sentinels có cùng tên primary/cấu hình epoch đã thống nhất.
- `ROLE` trên primary mới là master, các node khác là replica đúng hướng.
- Replication links phục hồi và offset tiếp tục tiến.
- Client pool đã khám phá lại địa chỉ; lỗi READONLY/connection giảm.
- Những write thử nghiệm được phép không còn đi vào P cũ.
- Nguồn dữ liệu nghiệp vụ đã đối soát các request có kết quả uncertain.

### Bước 6. Rút kinh nghiệm

- Vì sao mạng bị phân vùng?
- Thời gian từ SDOWN tới ODOWN/election/promote mất bao lâu?
- P cũ nhận ghi trong bao lâu?
- `min-replicas-*` đã giúp gì? Có false positive ngăn ghi?
- Các client có dùng stale Sentinel hoặc endpoint hardcode không?
- Có write ACK nào không xuất hiện trên primary mới?
- Monitoring/outbox/backup có đủ để tái dựng nghiệp vụ không?

## 26. Bảng điều kiện thất bại cần kiểm thử

| Kịch bản | Tình huống | Điều mong đợi |
| --- | --- | --- |
| Process primary crash | P ngừng hẳn | Đủ quorum/majority thì failover có thể tiến hành |
| Sentinel minority mất liên lạc | 2/5 Sentinels ở một nhánh | Nhánh thiếu đa số không authorize failover |
| Primary + client bị cô lập | P còn phục vụ client A | Có nguy cơ split-brain nếu R1 được promote |
| Không có min-replicas policy | P mất mọi replica nhưng còn client | P có thể tiếp tục nhận write |
| min-replicas policy bật | P không có replica ACK đủ mới | `NOREPLICAS` sau khi điều kiện không thỏa |
| Replica được promote chậm | P đã ACK write gần đây | Primary mới có thể không giữ write |
| WAIT ACK đủ | Ghi rồi WAIT>=N | Đã có N ACK theo connection, nhưng không strong consistency |
| WAIT thiếu ACK | Ghi rồi WAIT<N | Ghi trên P có thể vẫn thành công |
| WAITAOF thiếu fsync | Local/replica chưa fsync đủ | Response dưới ngưỡng, không rollback ghi |
| Sentinel discovery stale | S1 chưa học epoch mới | Có thể trả P cũ; client cần role/retry và policy |
| Old primary trở lại | P thấy cấu hình mới | P có thể bị demote/resync, dữ liệu lệch có thể mất |
| Reconnect Java | Socket rớt giữa write | Outcome unknown; không retry lệnh không idempotent |
| Một Sentinel chết | S1 chết, S2/S3 còn hoạt động | Kiểm tra quorum/majority và failure domain |
| Sentinel event Pub/Sub mất | Listener offline | Re-discover, không phụ thuộc event backlog |
| Dữ liệu quan trọng ở Redis-only | Write bị mất sau failover | Reconciliation có thể không đủ nếu không có log nguồn |

## 27. Tình huống nghiệp vụ: thanh toán đơn hàng bị phân vùng

Một dịch vụ `checkout` có bước:

```text
1. Payment gateway xác nhận thanh toán req-007.
2. Service ghi Redis status(order42)=PAID.
3. Service trả HTTP 200 cho người dùng.
```

Sau network partition:
- HTTP service A vẫn ghi vào P cũ và nhận `OK`.
- Sentinel ở phía R1 promote R1 thành primary.
- Client B đọc primary mới, thấy `PENDING`.
- Người dùng có thể nhấn thanh toán lần nữa nếu ứng dụng tin mỗi Redis key là source of truth.

### 27.1. Rủi ro cụ thể

- Nhắc khách hàng trả lại cho đơn đã thanh toán.
- Gửi email/fulfillment hai lần.
- Ghi thiếu đơn trong dashboard.
- Marker requestId chống trùng bị mất theo P cũ.
- Redis counter lệch báo cáo kế toán.
- Retry sau timeout tạo một yêu cầu thanh toán thứ hai.

### 27.2. Thiết kế an toàn hơn

1. Payment giao dịch có **idempotency key** và nguồn transaction của payment gateway.
2. Database nghiệp vụ có transaction, order status và outbox bền vững theo yêu cầu.
3. Redis dùng làm cache/read model hoặc làm trạng thái phụ trợ, không là bằng chứng duy nhất.
4. Consumer xử lý event theo requestId/eventId và **idempotent**.
5. Sau failover, đối soát Redis với database/payment gateway thay vì chỉ hỏi primary mới.
6. Nếu Redis data mới nhất thấp hơn expected version, service trả trạng thái **chưa xác minh**, không tự phát sinh thanh toán mới.
7. Theo dõi báo cáo sự kiện bị thiếu hoặc được xử lý lại có chủ đích.

### 27.3. Trường hợp cache có thể tái tạo

Với cache sản phẩm hoặc trang giới thiệu không quan trọng, mất vài ghi trong failover có thể chấp nhận nếu cache miss/TTL sẽ tái tạo. Khi đó Sentinel vẫn hữu ích; chi phí của một hệ dữ liệu quorum mạnh hơn có thể không cần thiết.

Chọn kiến trúc theo **giá trị dữ liệu**, không phải theo mong muốn “Redis có một cấu hình giải quyết tất cả”.

## 28. Những sai lầm phổ biến

| Hiểu lầm | Hậu quả | Cách hiểu đúng |
| --- | --- | --- |
| Sentinel quorum = số bản sao dữ liệu đã ghi | Hứa sai durability | Quorum là đồng thuận giám sát |
| Có quorum là failover ngay | Thiếu phiếu majority | Cần quyền bầu leader/epoch |
| Một Sentinel SDOWN nghĩa primary đã chết thật | False failover assessment | SDOWN là đánh giá cục bộ |
| ODOWN là replica đã promote thành công | Đánh giá sớm | ODOWN chỉ là điều kiện bắt đầu |
| Majority đã chọn R1 thì P cũ tự ngừng ghi | Split-brain khi mạng phân vùng | Không có fencing ngay qua mạng đứt |
| Không bao giờ có hai node nhận write | Bỏ sót nhánh P cũ | Control plane và data plane khác nhau |
| Sentinel tự merge hai nhánh | Mất write nhánh cũ | Cấu hình mới thắng, không merge CRDT |
| Redis replication = synchronous quorum | Mất ghi đã ACK | Replication mặc định async |
| `min-replicas-to-write 1` chờ từng write ACK | Tin RPO bằng 0 | Chỉ kiểm tra ACK replica còn mới |
| `WAIT 1` nghĩa replica sẽ được promote | Mất write | Replica cụ thể được promote không được bảo đảm |
| `WAIT` timeout rollback SET | Retry sai, duplicate | SET có thể đã thành công |
| `WAITAOF` làm Redis strongly consistent | Hứa quá mức | Fsync cải thiện safety, không consensus |
| AOF chỉ ở P cũ cứu được mọi write | Nhầm recovery với topology hiện tại | Nhánh P cũ có thể bị reconfigure và dữ liệu bị loại |
| Một Sentinel discovery reply luôn mới | Client ghi vào P cũ | Reconnect, ROLE và kiểm tra policy |
| ROLE=master trên P cũ là đủ | Tiếp tục ghi vào nhánh cô lập | ROLE không chứng minh majority đã chọn P |
| Không cần quan sát CKQUORUM | Sentinel đang chạy nhưng thiếu quyền failover | Quan sát quorum và majority |
| Đăng ký `+switch-master` là đủ | Mất event khi offline | Rediscover khi reconnect |
| Hardcode Redis host dù dùng Sentinel | Ghi vào replica/old primary | Sentinel-aware client/pool |
| Tắt `NOREPLICAS` để hết lỗi | Tăng nguy cơ mất dữ liệu | Đánh giá rủi ro và sửa replication |
| Retry mọi timeout | Double charge/double INCR | Idempotency, outcome unknown |
| Một lần test failover đạt chứng minh RPO=0 | Bỏ sót timing/network khác | Test partition và đối soát |
| Redis Sentinel = Redis Cluster | Thiết kế sai sharding/slot | Hai cơ chế HA khác nhau |
| Snapshot RDB đúng nghĩa rollback giao dịch | Không khôi phục mọi write mới nhất | RDB là snapshot theo thời điểm |

## 29. Checklist production trước khi dùng Redis Sentinel

1. **Đã phân loại dữ liệu?** Cache tái tạo được hay dữ liệu giao dịch cần RPO gần 0?
2. **Đã biết giới hạn replication async?** Không hứa acknowledged-write durability tuyệt đối.
3. **Đã bố trí Sentinel trên các failure domain khác nhau?** Không để ba Sentinel cùng host.
4. **Đã chọn quorum và kiểm chứng majority?** Kiểm tra `SENTINEL CKQUORUM` từ những vị trí phù hợp.
5. **Đã hiểu SDOWN/ODOWN?** Không đồng nhất phát hiện lỗi với failover hoàn tất.
6. **Đã kiểm thử partition, không chỉ kill primary?** Hai failure mode khác nhau.
7. **Đã biết primary cũ có thể nhận ghi?** Cần policy/fencing khi dữ liệu quan trọng.
8. **Đã đánh giá `min-replicas-to-write`?** Chọn lag/quorum theo topology và availability SLO.
9. **Không cho rằng min-replicas=WAIT?** Mỗi cơ chế phục vụ mục tiêu khác nhau.
10. **Đã kiểm tra kết quả `WAIT`/`WAITAOF`?** Không bỏ qua response dưới ngưỡng.
11. **Đã có idempotency?** Cùng requestId qua retry; trạng thái bền khi cần.
12. **Đã có source of truth?** Dữ liệu thanh toán/đơn hàng cần cơ chế transaction/reconciliation riêng.
13. **Jedis/Lettuce Sentinel-aware?** Không hardcode primary cũ; chọn API đúng version.
14. **Đã kiểm tra Redis ROLE sau discovery?** Xử lý Sentinel stale và reconnect.
15. **Không dùng ROLE đơn lẻ như chứng minh authority trong partition?** Cần policy nghiệp vụ.
16. **Đã kiểm tra auth/TLS Sentinel và Redis riêng?** Không lộ credentials.
17. **Đã kiểm tra advertised addresses/NAT?** Client và peers liên lạc được endpoint trả về.
18. **Có giám sát election/failover timeline?** SDOWN, ODOWN, epoch, switch-master, reconnect.
19. **Có giám sát data plane?** Role, replica offset/link, lag, RDB/AOF.
20. **Có alerting cho NOQUORUM/NOREPLICAS/READONLY?** Các lỗi có bản chất khác nhau.
21. **Đã kiểm thử stale replica/read routing?** Không dùng stale cho revocation/tiền.
22. **Đã bảo vệ dữ liệu cũ khi điều tra split-brain?** Tránh resync làm mất bằng chứng trước đối soát.
23. **Đã có quy trình giải quyết conflict nghiệp vụ?** Không tự merge key tùy ý.
24. **Đã test restore/backup ngoài node?** Replica không phải backup độc lập.
25. **Đã có runbook và diễn tập an toàn?** Mọi lệnh phá mạng/failover chỉ trên lab.
26. **Đã hạn chế quyền quản trị?** Không để service bất kỳ gọi `SENTINEL FAILOVER`.
27. **Đã có test tải và network jitter?** Threshold quá thấp có thể gây failover giả.
28. **Đã xác định SLO availability vs consistency?** Mục tiêu nào được ưu tiên khi partition.
29. **Đã có cơ chế ghi nhận outcome unknown?** Không tự đổi timeout thành thất bại chắc chắn.
30. **Đã diễn tập đối soát sau failover?** Đúng dữ liệu nghiệp vụ quan trọng hơn chỉ có primary online.

## 30. Câu hỏi tự đánh giá

1. Network partition khác process crash ở điểm nào?
2. Một primary cũ còn sống nhưng không liên lạc Sentinel majority có thể vẫn nhận ghi không?
3. `SDOWN` khác `ODOWN` thế nào?
4. Với 5 Sentinel, quorum 2 cần ít nhất bao nhiêu phiếu authorize failover?
5. Với 3 Sentinel quorum 2, nhánh chỉ có S1 có thể tự promote replica không?
6. Vì sao quorum Sentinel không phải quorum replication data?
7. Epoch bảo vệ tính thứ tự cấu hình gì; không bảo vệ write nào?
8. Tại sao R1 được promote có thể không có write P vừa ACK?
9. Sau khi partition lành, Redis có tự merge counter của P và R1 không?
10. `min-replicas-to-write 1` và `min-replicas-max-lag 10` hoạt động ra sao?
11. Vì sao chính sách đó vẫn có split-brain window?
12. `WAIT 1 1000` xác nhận điều gì, và không xác nhận điều gì?
13. Nếu WAIT yêu cầu 2 nhưng trả 1, có nên retry `INCR` vô điều kiện không?
14. `WAITAOF` tăng an toàn ở khía cạnh nào?
15. Khi Sentinel trả một IP primary, tại sao client cần `ROLE`?
16. Khi P cũ bị partition, `ROLE`=master trên P có đủ chứng minh authority không?
17. Vì sao Sentinel Pub/Sub event không thể thay thế reconnect/discovery?
18. Vì sao marker idempotency chỉ lưu Redis cũng có thể biến mất khi failover?
19. Trong quy trình thanh toán, hệ nào nên giữ source of truth?
20. Bạn sẽ thiết kế một lab ra sao để phân biệt crash failover với split-brain?

## 31. Tài liệu tham khảo chính thức

- Redis — [High availability with Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/): SDOWN/ODOWN, quorum, đa số, epoch, network partition, split-brain và giới hạn an toàn dữ liệu.
- Redis — [Sentinel client specification](https://redis.io/docs/latest/develop/reference/sentinel-clients/): discovery qua `GET-MASTER-ADDR-BY-NAME`, xác minh `ROLE` và reconnect.
- Redis — [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/): replication bất đồng bộ, partial/full sync và rủi ro mất acknowledged write.
- Redis — [WAIT](https://redis.io/docs/latest/commands/wait/): ACK replication offset và giới hạn consistency.
- Redis — [WAITAOF](https://redis.io/docs/latest/commands/waitaof/): chờ xác nhận fsync AOF trên Redis 7.2+.
- Redis — [SENTINEL CKQUORUM và các lệnh Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/): giám sát quorum và trạng thái master.
- Redis — [ROLE](https://redis.io/docs/latest/commands/role/) và [INFO](https://redis.io/docs/latest/commands/info/): quan sát vai trò, replication và persistence.
- Redis — [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): RDB/AOF, fsync và giới hạn mất dữ liệu.
- Redis — [Jedis guide](https://redis.io/docs/latest/develop/clients/jedis/): API Java, bao gồm hướng tiếp cận Redis Sentinel theo phiên bản Jedis.
- Redis — [Redis Sentinel security](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/): auth, ACL, cấu hình và vận hành Sentinel.

**Kết luận:** Redis Sentinel nâng cao tính khả dụng bằng cơ chế phát hiện lỗi, bầu leader theo quorum/đa số và promote replica. Tuy nhiên, một **network partition** có thể làm primary cũ tiếp tục phục vụ client trong lúc primary mới được bầu ở phía đa số; các nhánh dữ liệu **không được Redis tự merge**, và write đã trả `OK` có thể mất. `min-replicas-to-write` giúp rút ngắn khoảng phân kỳ; `WAIT`/`WAITAOF` tăng an toàn ở phạm vi ACK/fsync nhưng **không biến Sentinel thành hệ thống nhất quán mạnh**. Đối với ứng dụng Java, hãy dùng discovery/reconnect đúng cách, idempotency, nguồn sự thật đáng tin, giám sát toàn topology và diễn tập partition/failover trong lab để bảo vệ tính đúng đắn của nghiệp vụ.
