# Retention, replay và khôi phục luồng xử lý trên Alibaba Cloud

## 1. Bối cảnh: consumer ngừng 36 giờ, backlog tăng và dữ liệu dần hết hạn

Ứng dụng Orders chạy trên Spring Boot và ACK, lưu đơn hàng/thanh toán trong RDS/PolarDB, phát `OrderPaid` tới hạ tầng message để cập nhật loyalty, gửi email và đồng bộ báo cáo. Một lỗi deploy khiến consumer loyalty ngừng nhận message từ tối thứ Sáu đến sáng Chủ nhật. Producer vẫn ghi vào broker. Khi dịch vụ khôi phục, có hai câu hỏi:

1. **Message còn trong broker không?** Nếu thời gian lưu là 24 giờ, một phần dữ liệu của 36 giờ trước có thể đã bị dọn; đổi consumer offset không thể phục hồi bytes đã hết hạn.
2. **Nếu đọc lại, business effect có bị chạy hai lần không?** Những message đã xử lý nhưng chưa ACK/commit có thể xuất hiện lại; gọi API cộng điểm/thanh toán/gửi email mà không có idempotency có thể gây hậu quả thật.

Một runbook chỉ nói “restart Pod rồi reset offset về đầu” vì vậy **không đủ an toàn**. Cần xác định **retention window, vị trí xử lý, điểm dữ liệu bị thiếu, khả năng replay, đích đã ghi gì, thứ tự events và tốc độ xử lý bù**.

Trong chương **Nhắn tin và xử lý sự kiện** của module **CLOUD_PROVIDERS_ALIBABA**, bài này tập trung vào **ApsaraMQ for RocketMQ 5.x**, đối chiếu với **ApsaraMQ for Kafka**, **Simple Message Queue (SMQ, formerly MNS)** và **EventBridge**. Kiến thức liên hệ kiến trúc VPC, ECS/ACK/Function Compute, RDS/PolarDB, OSS, RAM, monitoring và kiểm soát chi phí. Ví dụ được dựng bằng dữ liệu giả lập, không thay thế hướng dẫn tương ứng với edition/Region của tài khoản thật.

### 1.1. Mục tiêu học tập

Sau bài học, học viên có thể:

1. Phân biệt **message retention, offset retention, visibility timeout, ACK/commit, retry, DLQ, replay, re-drive, backfill và disaster recovery**.
2. Xác định **điểm sớm nhất còn có thể đọc**, mức backlog, tuổi message cũ nhất và nguy cơ mất dữ liệu trước khi quyết định replay.
3. Thực hiện runbook **RocketMQ 5.x reset consumer progress theo thời điểm hoặc latest** có kiểm soát; biết giới hạn message đang delay/retry.
4. Giải thích Kafka **log offsets**, consumer-group committed offsets, reset theo timestamp/partition và sự khác nhau giữa hai chế độ retention.
5. Hiểu tại sao **SMQ queue sau DeleteMessage không thể tua lại**, phải thiết kế business ledger/OSS/outbox để phát lại.
6. Phân biệt **EventBridge event bus routing**, event streams có khả năng đọc lại tùy nguồn, event tracking và cơ chế lỗi tại target.
7. Thiết kế **idempotent consumer**, aggregate version, durable inbox/outbox, checkpoint sau commit, ledger và hoạt động re-drive an toàn.
8. Tính capacity backlog/catch-up, chọn **retention ≥ thời gian phát hiện + gián đoạn + phục hồi + biên an toàn** có cân nhắc chi phí.
9. Viết cảnh báo, escalation, quyền thao tác reset, runbook khôi phục có audit và một lab kiểm chứng đầy đủ.

**Thông điệp cốt lõi:** *Retention là cửa sổ có thể đọc được; replay là hành vi đọc lại; recovery là quá trình khôi phục kết quả nghiệp vụ.* Ba khái niệm này không tương đương nhau.

## 2. Từ điển: 10 khái niệm thường bị dùng lẫn

| Thuật ngữ | Định nghĩa ngắn | Ví dụ và giới hạn |
| --- | --- | --- |
| **Message retention** | Broker giữ bản ghi message trong bao lâu | Sau hạn, message có thể bị xóa dù consumer chưa ACK |
| **Consumer offset/progress** | Điểm mà một group tiếp tục đọc trong stream/log | Kafka commit offset theo partition; RocketMQ group progress |
| **Offset retention** | Broker giữ metadata tiến độ của group bao lâu | **Khác** thời gian giữ message payload |
| **Visibility/invisible duration** | Khoảng thời gian một message đã được nhận không hiện cho worker khác | SMQ queue/RocketMQ SimpleConsumer theo protocol |
| **Retry** | Broker/consumer thử lại xử lý message thất bại | Bị giới hạn retry count/interval và DLQ policy |
| **Dead-letter topic/queue (DLQ)** | Nơi lưu message lỗi cuối đường retry | Có retention và quyền xử lý riêng |
| **Replay / rewind** | Cho consumer đọc lại message vẫn còn lưu, thường bằng reset progress | Có thể tạo business effect trùng |
| **Re-drive** | Đưa message lỗi/đã lưu sang luồng xử lý trở lại | Có thể phát một **message mới** với broker MessageId mới |
| **Backfill** | Dựng lại sự kiện/state từ nguồn bền vững ngoài broker | RDS outbox, OSS event archive, CDC/transaction log |
| **Recovery / reconciliation** | Xác minh và sửa **business state** sau lỗi | So order/payment/points với authoritative ledger |

### 2.1. Bốn đồng hồ khác nhau

```text
eventOccurredAt       = lúc nghiệp vụ thực sự phát sinh tại nguồn
brokerStoredAt        = lúc broker nhận/lưu message, tính retention theo sản phẩm
consumerProcessedAt   = lúc consumer hoàn tất business transaction
consumerCommittedAt   = lúc ACK/offset được ghi nhận
```

Một producer có thể publish lại sự kiện của hôm qua **vào hôm nay**; khi đó `eventOccurredAt` cũ nhưng `brokerStoredAt` mới. Với RocketMQ, tài liệu phân biệt client send time và **broker message retention timestamp**. Khi đo data freshness, dùng event/business time; khi tính broker retention, kiểm tra mốc do broker định nghĩa. **Không lấy máy client làm đồng hồ duy nhất** cho điều tra retention.

### 2.2. Message còn nhưng dữ liệu ứng dụng vẫn sai

Một message `OrderPaid` có thể vẫn nằm trong broker, nhưng consumer đã ACK nhầm khi lỗi database. Replay giúp chạy lại, **nếu còn retained**. Nhưng nếu consumer nhận hai lần và cộng điểm hai lần, việc “nhận đủ mọi message” còn làm hỏng trạng thái. Sự đúng đắn cần ba lớp:

```text
Broker:     event bytes còn và được phân phối đúng.
Consumer:   offset/ACK phản ánh transaction đã xử lý.
Business:   side effect có đúng một kết quả logic, được đối soát.
```

## 3. Khác biệt retention/replay giữa các dịch vụ Alibaba Cloud

| Dịch vụ | Đối tượng giữ dữ liệu | Đường replay thông thường | Sau khi dữ liệu đã hết hạn/xóa |
| --- | --- | --- | --- |
| **ApsaraMQ for RocketMQ 5.x** | Message theo storage duration của instance; group có consumption progress | Reset progress theo thời điểm hoặc latest cho group/topic; DLQ có đường xử lý riêng | Không lấy lại từ broker; backfill từ source/outbox/archive |
| **ApsaraMQ for Kafka** | Append log theo topic/partition retention; offsets của group giữ riêng | Stop group, reset consumer offsets theo timestamp/partition hoặc latest | Không thể đọc log segment đã xóa; lấy từ archive/source |
| **SMQ queue** | Message trong queue tới khi `DeleteMessage` hoặc hết retention | Redelivery nếu chưa delete và visibility timeout hết; re-drive từ DLQ/nguồn riêng | `DeleteMessage` là kết thúc trong queue; không có reset offset như Kafka |
| **SMQ topic** | Định tuyến/fan-out tới subscriptions, giữ message theo policy topic | Phát lại từ source/journal hoặc từng target queue nếu còn | Không coi topic như durable event log tự tua lịch sử |
| **EventBridge event bus** | Nhận/lọc/route events tới targets | Retry/target DLQ; phát lại nguồn nếu đã có durable archive | Event tracking không tự trở thành kho message replay |
| **EventBridge event stream** | Luồng từ một nguồn có offset/retention riêng, theo connector | Chọn start offset/time hoặc khôi phục checkpoint **nếu nguồn cho phép** | Bị giới hạn bởi retention thực tế của nguồn |

**Lưu ý version:** Thời gian lưu, phương thức reset và tính năng replay phụ thuộc product edition, broker/SDK, instance và Region. Ví dụ **RocketMQ 5.x** không thể dùng trực tiếp một quy trình offset của **RocketMQ 4.x**; **Kafka consumer group offsets** không phải SMQ ReceiptHandle.

### 3.1. Không có “exactly-once end-to-end” chỉ bằng retention dài

Retain message 30 ngày không tự bảo đảm một email chỉ được gửi một lần. Replay có thể làm tăng số lần delivery. Nếu business effect cần tính đúng, consumer phải có **idempotency key, transaction/inbox, dedup và reconciliation**; các dịch vụ ngoài RDS như email/payment gateway cũng phải có idempotency hoặc phương án đối chiếu riêng.

### 3.2. Phân biệt storage cleanup với group tiến độ

- **RocketMQ:** thời gian giữ message chạy kể từ thời điểm broker lưu/hiển thị theo message type; trạng thái tiêu thụ của group không giữ message mãi mãi.
- **Kafka:** topic log và group offset metadata có hai lifecycle; message còn nhưng group offset hết hạn vẫn có thể khôi phục theo offset/time còn được broker giữ.
- **SMQ:** delete message sau xử lý khác commit vị trí; một queue không thiết kế để hai consumer groups độc lập đọc lại toàn bộ lịch sử.
- **EventBridge:** rule matching/target delivery và event tracking không tương đương Kafka log replay.

## 4. Retention budget và RPO/RTO của messaging

Chọn retention theo **một chuỗi thời gian lỗi thực tế**, không dựa duy nhất vào mặc định dịch vụ:

```text
T0     message đầu tiên mà group chưa xử lý
T1     hệ thống phát hiện lỗi
T2     on-call phân loại và sửa lỗi
T3     consumer được bật lại
T4     backlog được xử lý bù xong
T5     business reconciliation hoàn tất
```

**Cửa sổ lưu broker** cần bao đủ `T4 - T0` nếu muốn giữ mọi message chưa tiêu thụ. Với dữ liệu bị lệch đã xử lý trước đó, đôi khi phải **replay lại cả một khoảng xa hơn**; vì vậy thêm retrospective investigation window.

```text
Required retention window > detection delay
                          + maximum outage/repair
                          + backlog drain duration
                          + replay investigation window
                          + safety margin
```

Đây là phương pháp lập kế hoạch capacity, **không phải điều kiện kỹ thuật bắt buộc của API**. Nếu nhu cầu phục hồi vượt max broker retention, cần **kho event bền vững khác** như outbox ledger/OSS/MaxCompute hoặc cơ chế CDC có retention dài hơn.

### 4.1. RPO, RTO và Data Freshness khác nhau

| SLO | Câu hỏi | Cách đánh giá |
| --- | --- | --- |
| **Recovery Point Objective (RPO)** | Tối đa có thể mất bao nhiêu dữ liệu nghiệp vụ sau sự cố? | So source event journal với processed ledger |
| **Recovery Time Objective (RTO)** | Bao lâu để luồng phục vụ trở lại? | Đo downtime, không gộp với lúc xử lý hết backlog |
| **Consumer lag SLO** | Consumer chậm hơn producer bao nhiêu? | Lag count + oldest pending age |
| **End-to-end freshness** | Event nguồn đã phản ánh ở BI/API sau bao lâu? | `businessEffectCommittedAt - eventOccurredAt` |
| **Reconciliation SLA** | Khi nào đối soát và sửa sai hoàn tất? | Report count/amount/state theo cutoff |

**Không nhầm RTO đã đạt với backlog đã hết**: hệ thống có thể hoạt động trở lại sau 10 phút nhưng vẫn còn 3 giờ backlog. Với payment/stock cần chỉ rõ “service restored” khác “all business effects reconciled”.

### 4.2. Tính backlog và thời gian bắt kịp

Giả sử producer phát `5.000 events/s`, consumer chỉ xử lý `3.000/s` trong 20 phút:

```text
Backlog increase = (5000 - 3000) × 20 × 60
                 = 2,400,000 events

Sau khi sửa, consumer đạt 8.000/s, producer vẫn 5.000/s:
Net drain rate = 8,000 - 5,000 = 3,000 events/s
Estimated drain time = 2,400,000 / 3,000 = 800s ≈ 13 phút 20 giây
```

Số liệu chỉ để luyện capacity. Retry, FIFO hot group, network, broker throttling và downstream RDS/OSS có thể khiến throughput thực thấp hơn. **Nếu tốc độ xử lý ≤ tốc độ sinh mới, backlog không thể tự hết**; tăng retention chỉ trì hoãn nguy cơ data expiry.

## 5. RocketMQ 5.x: lưu message theo thời gian, không theo trạng thái ACK

Theo **ApsaraMQ for RocketMQ 5.x — Message storage and cleanup** cập nhật **11/03/2026**, broker lưu message trong một **storage duration**; khi hết khoảng này, message được dọn dù đã tiêu thụ hay chưa. Thời điểm bắt đầu lưu do **broker** ghi nhận; với scheduled/transaction messages, cần xem thời điểm message có hiệu lực theo metadata sản phẩm, không tự cộng từ client send timestamp.

### 5.1. Giới hạn và chính sách lưu

Tài liệu **RocketMQ 5.x instance specifications/usage limits năm 2026** nêu storage duration:

| Tham số | Giá trị tham khảo RocketMQ 5.x managed | Ý nghĩa |
| --- | --- | --- |
| Thời gian lưu nhỏ nhất | **24 giờ** | Ngắn hơn không phải lựa chọn hợp lệ theo bảng limit |
| Thời gian lưu lớn nhất | **720 giờ = 30 ngày** | Nhu cầu replay vài tháng phải có archive riêng |
| Mặc định nhiều instance types | **3 ngày** | Phải kiểm tra cấu hình thật, không coi là bất biến |
| Cơ chế dọn | Theo thời gian lưu, không chờ group ACK | Consumer offline lâu có thể mất khả năng replay |
| Cấp cấu hình | Theo instance/edition và control plane | Không nhầm với retry interval/group policy |

Hệ RocketMQ managed cloud-native của Alibaba Cloud có **bảo đảm retention trong khoảng đã cấu hình** theo tài liệu, không ép dọn trước hạn chỉ vì local broker disk thiếu như một số self-managed OSS configurations. Tuy nhiên **outage, sai cấu hình, xóa resource, human error và lỗi dữ liệu nguồn** vẫn cần runbook/backup. Không diễn giải retention guarantee là bảo đảm business exactly-once hay DR vô điều kiện.

### 5.2. Ví dụ nguy cơ backlog

| Thời điểm (UTC) | Diễn biến |
| --- | --- |
| 2026-11-27 00:00 | Message `OrderPaid` được broker lưu |
| 2026-11-27 06:00 | Consumer loyalty lỗi, ngừng ACK |
| 2026-11-28 06:00 | Nếu retention 24h, message đầu của cửa sổ có thể hết hạn |
| 2026-11-29 00:00 | Khôi phục consumer; message 27/11 đã ngoài cửa sổ |

**Không thể đặt offset về 27/11 để đọc message đã bị cleanup.** Nếu nguồn OLTP còn `orders/payments` hoặc outbox event ledger, phải phục hồi bằng **backfill có idempotency** và kiểm tra số lượng/đúng version, không tự tạo lại event theo trạng thái hiện tại mà làm sai lịch sử.

### 5.3. Retention không bị kéo dài khi retry

Message đang chờ retry hoặc bị xử lý chậm vẫn chịu vòng đời lưu trữ/broker state theo sản phẩm. Đừng giả định một message “đang được consumer xử lý” sẽ được giữ vĩnh viễn; kiểm tra **Ready, Inflight/Processing, WaitingRetry, Commit, DLQ, Discard**. **DLQ retained** có vòng đời bắt đầu khi được chuyển thành **message mới trong DLQ topic**, không phải tiếp tục giữ bản gốc vô hạn.

### 5.4. Lựa chọn độ dài retention

- **Email notification đơn giản:** thời gian gián đoạn dự kiến ngắn; retention có thể vài ngày kết hợp outbox và DLQ.
- **Analytics T+1:** nếu hệ downstream thường nghỉ/upgrade 3 ngày, retention phải đủ để bắt kịp và đối soát; nếu cần backfill lịch sử tháng, dùng event archive.
- **Thanh toán/inventory:** broker retention ngắn có thể chấp nhận **chỉ khi** authoritative transaction ledger/outbox cho phép khôi phục đầy đủ.
- **Vận hành nhiều Region/DR:** lập kế hoạch mỗi Region, replicated data path và failover semantics; storage duration không đồng nghĩa cross-Region recovery.

## 6. RocketMQ 5.x: replay bằng reset ConsumerGroup progress

**Consumer progress** là vị trí để một **group** tiếp tục tiêu thụ một topic. Trong RocketMQ 5.x, các nhóm độc lập: reset `cg_loyalty` **không** tự tua `cg_email` khi cả hai subscribe cùng topic.

### 6.1. Các kiểu reset có hỗ trợ

| Thao tác | Tác động | Mức rủi ro |
| --- | --- | --- |
| **Start from time** (`SPECIFIED_TIME`) | Nhóm đọc lại các message gần timestamp được chọn **còn hiển thị/còn lưu** | Business side effects trùng, tăng cold reads |
| **Start from latest** (`LATEST_OFFSET`) | Nhóm bỏ qua backlog và bắt đầu ở đầu log mới nhất | **Có thể bỏ qua công việc chưa hoàn thành** |
| **Không reset, restart consumer** | Tiếp tục theo progress hiện tại với retry/reconnect | Có thể giữ lỗi poison/lag, nhưng ít thay đổi phạm vi |
| **Tạo group mới** | Tiến độ ban đầu riêng theo chính sách/version | Không đảm bảo đọc toàn bộ lịch sử; dễ fan-out trùng |

Tài liệu **Consumer progress management** nêu broker chọn offset **gần timestamp yêu cầu** chứ không hứa đúng tuyệt đối ranh giới transaction. Với 5.x, initial consumer offset có thể được định nghĩa là **maximum offset tại thời điểm consumer bắt đầu nhận**; vì thế tạo group mới **không phải cách replay toàn bộ event cũ đáng tin cậy**.

### 6.2. Phạm vi reset và ngoại lệ

**ResetConsumerOffset** theo OpenAPI áp dụng cho **instance, ConsumerGroup và topic**, với các giá trị `SPECIFIED_TIME` và `LATEST_OFFSET`. Tài liệu nhấn mạnh **chỉ reset được consumption progress đối với messages ở trạng thái hiển thị**, không reset trực tiếp các message vẫn đang **scheduled/delayed hoặc WaitingRetry**.

Reset có thể làm hệ thống đọc lượng lớn **cold historical data**, gây áp lực broker, RDS, OSS, Function Compute và quota. Đây là một **hành động vận hành ảnh hưởng nghiệp vụ**, cần least privilege và approval.

### 6.3. Quy trình trên Console

**Đừng áp các bước bên dưới cho Production nếu chưa được phê duyệt.**

1. Ghi nhận **Region, instance ID, topic, group ID, message type, broker/SDK version**, lag, oldest age và mục đích replay.
2. Khảo sát bằng **Message Trace** và đối chiếu event IDs trong business ledger để xác định cửa sổ bị lỗi.
3. Kiểm tra timestamp mong muốn nằm **trong storage duration**; nếu message đã hết hạn, không reset vì thao tác này không giúp phục hồi.
4. Tạm điều tiết/pause consumer deployment theo quy trình; xử lý in-flight commits/ACK trước khi đổi progress để tránh đọc không nhất quán. Với phiên bản cụ thể, tuân thủ yêu cầu client state trong Console.
5. Vào **ApsaraMQ for RocketMQ Console → Instances → Groups → Group Details → Reset Consumer Offset**, chọn topic và **Start from time** cho replay, hoặc latest **chỉ khi có quyết định chấp nhận bỏ backlog**.
6. Xác nhận time zone và khoảng thời gian; dùng timestamp có **safety overlap** để không bỏ event gần ranh giới, dựa vào inbox để deduplicate.
7. Bật consumer **có throttle** và audit. Theo dõi oldest message age, consumer lag, retries, DLQ, throughput và business uniqueness.
8. Đối soát nguồn với đích theo `eventId`/aggregate version, lưu biên bản, kết thúc chế độ replay khi lag về mức chấp nhận.

Tài liệu **Manage groups** 2026 cho biết `Start from latest` có thể mất **2–3 phút để áp dụng**, trong thời gian đó tất cả consumers trong group bị tạm dừng; không bấm lại liên tục. Đây **không** phải nút “khắc phục mọi backlog”. Nó là lựa chọn **skip** và có thể làm mất business effects.

### 6.4. Ví dụ OpenAPI (mang tính minh họa)

```http
PATCH /instances/{instanceId}/consumerGroups/{consumerGroupId}/consumeOffsets/{topicName}
Content-Type: application/json

{
  "resetType": "SPECIFIED_TIME",
  "resetTime": "2026-11-28 10:00:00"
}
```

API thực cần endpoint, authentication/signature, Region, version và quyền RAM `rocketmq:ResetConsumeOffset`; không copy request này để chạy trực tiếp. `resetTime` cần kiểm tra múi giờ/định dạng theo OpenAPI. **Không hardcode AccessKey** vào hướng dẫn vận hành.

### 6.5. Trường hợp không nên reset

- Consumer lỗi vì schema code mới không parse được event cũ: **fix compatibility trước**, nếu không replay chỉ tạo lại lỗi.
- Hàng triệu `OrderPaid` đã xử lý thành công nhưng ACK không lưu: cần inbox/reconciliation trước để tránh cộng điểm/gửi email trùng.
- Message nằm ngoài retention: phải backfill từ nguồn bền vững.
- FIFO một MessageGroup có poison message: cần phân tích retry/DLQ và ordering; reset toàn topic có thể làm tăng head-of-line blocking.
- Nhóm có nhiều topics, chỉ một topic cần sửa: không đụng tiến độ topics khác nếu API/UI cho phép chọn scope hẹp.

## 7. RocketMQ 5.x retry và dead-letter: một đường phục hồi khác với replay

### 7.1. Retry là xử lý một message lỗi, replay là đọc lại cả khoảng

**Retry:** consumer trả FAILURE/timeout, broker thử giao lại theo policy, thông thường với cùng business event. **Replay:** operator reset progress khiến group đọc lại **hàng loạt events đã từng nhận hoặc xử lý**. Không dùng replay toàn bộ một ngày để xử lý **một poison message** nếu DLQ/tracing giải quyết được.

Theo **Consumption retries** tháng 06/2026, RocketMQ 5.x gRPC **PushConsumer** có retry step interval cho non-ordered, fixed interval cho ordered; **SimpleConsumer** dùng `InvisibleDuration` và có thể điều chỉnh trước khi timeout/commit. Retry policy do broker group cấu hình cho gRPC, còn một số Remoting SDK dùng client-side setting. Không áp mặc định của một SDK lên SDK khác.

### 7.2. DLQ có thể không lưu message nếu không bật

Theo **Dead-letter messages** (2026):

- **Mặc định không retain dead-letter messages** trong một số cấu hình RocketMQ 5.x.
- Khi vượt maximum retries, nếu **Retain Dead-letter Messages** bật, broker gửi message tới **DLQ topic chỉ định**; nếu tắt, message có thể bị **discard**.
- DLQ topic phải là **NORMAL hoặc FIFO** theo giới hạn; không dùng original topic làm DLQ của chính nó.
- Khi chuyển vào DLQ, broker tạo **MessageId mới**, trong khi user properties/body được giữ theo tài liệu.
- **Retention DLQ tính từ lúc được ghi vào DLQ**. Xác định cả hạn lưu của original và DLQ riêng.
- DLQ tồn tại độc lập: xóa consumer group không tự xóa DLQ topic; quyền DLQ/re-drive cũng cần quản trị.

### 7.3. Ví dụ đường phục hồi

```mermaid
flowchart TD
    EVENT["OrderPaid e1001"] --> READY["RocketMQ topic ready"]
    READY --> CONS["cg_loyalty consumer"]
    CONS --> VALID{"Business commit OK?"}
    VALID -->|Có| ACK["ACK / Commit"]
    VALID -->|Lỗi tạm| RET["Retry policy"]
    RET --> CONS
    VALID -->|Hết số retry| POLICY{"Retain DLQ enabled?"}
    POLICY -->|Có| DLQ["Separate dead-letter topic"]
    POLICY -->|Không| LOST["Discard; needs source reconciliation"]
    DLQ --> TRIAGE["Classify + patch + controlled re-drive"]
```

**Cấm re-drive tự động DLQ → original topic → DLQ không giới hạn**: dễ gây loop, duplicate business effects và phí cao. DLQ processing phải có owner, rate limit, kiểm chứng business state và audit.

### 7.4. Bảng quyết định retry, DLQ hay replay

| Triệu chứng | Lựa chọn | Vì sao |
| --- | --- | --- |
| OSS trả 503 vài giây | Retry có backoff và giới hạn | Lỗi transient, chưa cần reset toàn group |
| SchemaVersion 7 chưa được consumer hỗ trợ | Quarantine/DLQ, sửa code | Retry cùng payload vô hạn vô ích |
| 2.000 events đã ACK trước DB commit vì bug | Replay window + inbox/reconciliation | Cần khôi phục các side effects bị thiếu |
| Event bị discard sau max retries | Backfill từ source/outbox nếu còn | Không thể lấy từ DLQ nếu chưa bật retention |
| Topic còn 7 ngày nhưng group mất 1 giờ | Reset đúng topic/time sau khi fix | Retained bytes còn, có thể reprocess |
| Message đã hết hạn 10 ngày | Reconstruct/source replay | Offset reset không thể tạo lại bytes đã xóa |

## 8. Kafka: retention của log khác retention của consumer offset

Kafka lưu messages theo **topic/partition log** và giữ **committed offsets** của từng consumer group ở metadata riêng. Hai vòng đời này độc lập:

```text
Kafka topic orders-events, partition 0:
  earliest available offset = 1200
  log end offset            = 8000

Group cg-analytics committed offset = 4500
  -> có thể đọc lại 4500..7999 (nếu log vẫn còn)

Group cg-loyalty committed offset = 250
  -> offset 250 đã ngoài retention, không còn nguyên dữ liệu
  -> phải xử lý out-of-range và đối soát phần bị thiếu
```

**Offset không phải timestamp và không tự quay về 0 sau khi xóa log.** Khi retention dọn segments, `logStartOffset` tăng. Reset tới một số offset cũ hơn log start **không** mang message về.

### 8.1. Các kiểu retention trong ApsaraMQ for Kafka

| Retention | Áp dụng cho | Khi hết hạn | Không suy ra |
| --- | --- | --- | --- |
| **Message retention** | Bytes trong partition segments | Segments đủ điều kiện được dọn | Offset group cũng bị xóa ngay |
| **Consumer offset retention** | Metadata của group/topic/partition | Offset hết hạn khi group inactive theo engine behavior | Message payload cũng bị xóa |
| **Application dedup retention** | Inbox/outbox hoặc processed IDs | Không còn nhận diện retry cũ nếu xóa | Broker bảo đảm exactly-once cho external DB |
| **DLQ/archived log retention** | Separate topic/OSS audit stream | Hết window phục hồi error events | Tương đương retention của topic nguồn |

Theo **Kafka instance specification** và **Modify message configurations** tháng 09/2026, console cho phép điều chỉnh message retention/offset retention tùy edition và Region. Một số trang tài liệu ghi **message retention mặc định 7 ngày, dải 24 giờ–365 ngày**, trong khi trang **Reset consumer offsets** ví dụ default **3 ngày**. **Điểm cần ghi trong runbook là giá trị cấu hình thực tế của instance/topic**, không tuyên bố một con số mặc định chung cho mọi sản phẩm/edition. Consumer offset retention mặc định được trang instance config mô tả **7 ngày, dải 24 giờ–30 ngày** tùy khả năng.

### 8.2. Kafka dọn theo segment, không theo từng message

Theo tài liệu **Why is an expired message retained?** (03/2026), Kafka dọn message theo **log segment**. Một message đã quá TTL vẫn có thể xuất hiện tạm thời nếu segment chứa nó chưa đủ điều kiện xóa hoặc cleanup chạy theo lịch. **Không coi việc còn đọc được message đã hết TTL là một SLA hay backup**; hệ thống có quyền xóa khi điều kiện dọn thoả mãn.

### 8.3. Offset retention và active groups

Kafka consumer group được coi là **active** khi còn consumers sử dụng subscription method phù hợp; theo tài liệu 2026, offsets của **active group** có thể vẫn được giữ ngay cả khi vượt thời hạn offset retention cấu hình. Khi group inactive đủ lâu, offsets có thể bị xóa. Mất offset **không có nghĩa mất dữ liệu nếu topic log còn**, nhưng consumer mới phải chọn start policy đúng (`earliest`, `latest` hoặc explicit seek/reset).

### 8.4. Thay đổi retention có thể gây restart

**ApsaraMQ for Kafka — Modify message configurations** lưu ý thay đổi cấu hình message retention/maximum size/offset retention có thể làm **rolling restart**, ngắt kết nối tạm thời và đòi client reconnect. Đừng thay retention trong incident mà bỏ qua kế hoạch maintenance và throughput/lag; phải tính tác động tới các groups khác dùng chung instance.

## 9. Kafka replay: reset theo timestamp/partition, không reset group đang online

### 9.1. Các lựa chọn reset ApsaraMQ for Kafka

| Lựa chọn | Kết quả | Khi dùng |
| --- | --- | --- |
| **Latest** | Bỏ toàn bộ backlog chưa tiêu thụ của group/topic | Chỉ khi có business acceptance bỏ dữ liệu |
| **Specified point in time** | Bắt đầu tại records gần thời gian đã chọn còn retained | Replay khoảng lỗi đã xác định |
| **Specific partition offset** | Reset đúng các partitions chọn, giữ partitions khác | Sửa một partition bị consumer lỗi/mismatch |
| **Reprocess bằng new group** | Group mới có starting position theo policy | Test độc lập nếu kiểm soát retention/dedup/side effects |

Theo trang **Reset consumer offsets**, **ApsaraMQ for Kafka không hỗ trợ reset offsets của active consumers**. Phải **dừng tất cả clients trong group**, đợi tối thiểu thời gian broker nhận diện consumer offline theo `session.timeout.ms` (mặc định ví dụ 10.000 ms), rồi mới thao tác. Nếu một Pod còn chạy và tự commit, giá trị reset có thể bị ghi đè.

### 9.2. Runbook reset nhóm Kafka

1. **Inventory:** ghi instance/Region, group, topics, partitions, broker version, max retention, log start/end, committed offsets, consumer client version và quota.
2. **Diagnose:** phân biệt code lỗi/business bug, rebalance liên tục, timeout, partition assignment sai; offset reset không tự sửa nguyên nhân.
3. **Target:** chọn UTC/timestamp và convert sang offset theo per-partition tool; xác định earliest available để không reset ngoài window.
4. **Freeze:** scale consumer Deployment về 0, stop job/FC connector cùng group; chờ hết `session.timeout.ms` và xác nhận group offline.
5. **Review scope:** reset **topic và partitions bị ảnh hưởng**, không tick Reset All Topics mặc định nếu không cần.
6. **Apply:** vào **ApsaraMQ for Kafka Console → Instances → Groups → Group Details → Reset Consumer Offset**, chọn latest/time/partition đúng quyết định có phê duyệt.
7. **Resume:** khởi động consumer với **manual commit sau business commit** hoặc cơ chế idempotent an toàn; giới hạn max.poll/inflight và rate.
8. **Measure:** xem offsets mới, lag, oldest age, business processed IDs, duplicate suppressed, DLQ và downstream health.
9. **Validate:** so ledger nguồn với sink theo ngày/currency/aggregate; lưu before/after offsets và thời điểm operator thực hiện.

### 9.3. Vì sao commit trước khi xử lý là nguy hiểm?

```text
BAD:
  poll batch [100..199] -> commit offset 200 -> process
  worker crash after processing 100..120
  broker thinks next is 200 -> messages 121..199 can be skipped

BETTER:
  poll message 100 -> durable business effect / idempotent inbox commit
  -> commit offset 101
  on crash before offset commit: message 100 may replay, inbox suppresses duplicate
```

**Kafka offset commit semantics:** committed offset thường là **vị trí message kế tiếp cần đọc**, không phải index của record cuối đã xử lý. Khi xử lý song song một partition, không commit offset 200 trong lúc message 150 chưa xong; phải track contiguous completion/watermarks.

### 9.4. Ví dụ Kafka Consumer pseudocode có kiểm soát

```java
// Pseudocode, không phải class hoàn chỉnh hoặc production-ready.
props.put("enable.auto.commit", "false");
props.put("group.id", "cg-orders-recovery-lab");
props.put("auto.offset.reset", "earliest"); // chỉ cho group mới, nếu offset chưa có

while (running) {
    ConsumerRecords<String, String> records = consumer.poll(Duration.ofSeconds(1));
    for (ConsumerRecord<String, String> record : records) {
        // Dedup + business write trong durable transaction;
        // record.key() KHÔNG mặc định là eventId thật.
        processExactlyOneBusinessEffect(record);
        // Chỉ cập nhật offset sau khi đã xử lý đủ records đứng trước
        // của cùng partition; với parallel workers cần watermark.
    }
    consumer.commitSync(); // minh họa tuần tự, theo committed records
}
```

Trong code thật phải quản lý **rebalance listener, shutdown, in-flight processing, offset commit failures, poison messages** và dữ liệu phân vùng. `auto.offset.reset=earliest` **không tự ghi đè committed offset đã tồn tại** của group. Muốn tua group đang có progress, sử dụng reset procedure với group đã offline.

### 9.5. Khi nào tạo group mới tốt hơn reset?

Một **recovery group** mới có thể đọc bản sao lịch sử còn retained rồi ghi vào **staging/quarantine sink**, giúp tránh ảnh hưởng group Production. Tuy nhiên group mới có thể bắt đầu ở latest tùy default; phải **set explicit starting offset/timestamp** và kiểm chứng trước. Không cho recovery group gọi cùng email/payment side effects nếu chưa có dedup hoặc sandbox guard.

## 10. SMQ queue: visibility, retention và DeleteMessage

**Simple Message Queue (formerly MNS)** có **queue model**: producer gửi message, consumer `ReceiveMessage`, nhận **ReceiptHandle**, xử lý và `DeleteMessage` để hoàn thành. Message chưa xóa có thể xuất hiện lại khi **visibility timeout** kết thúc.

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as SMQ Queue
    participant A as Worker A
    participant B as Worker B
    P->>Q: SendMessage m100
    A->>Q: ReceiveMessage
    Q-->>A: Body + ReceiptHandle (invisible)
    alt A commits and deletes
        A->>Q: DeleteMessage(current ReceiptHandle)
        Note over Q: m100 no longer available in queue
    else A crashes/no delete
        Note over Q: Visibility timeout expires
        B->>Q: ReceiveMessage
        Q-->>B: Redelivery, new receipt context
    end
```

### 10.1. Retention của SMQ

Tài liệu **SMQ Limits 14/05/2026** nêu **queue model tối đa 7 ngày** và **topic model 1 ngày** đối với chính sách được mô tả; một trang FAQ tháng 06/2026 nêu **queue default 345.600 giây = 4 ngày**, cấu hình `MessageRetentionPeriod` từ **60–604.800 giây** (1 phút–7 ngày). Phải đọc **QueueAttributes/TopicAttributes thật** trước incident. Đặc tính edition/Region có thể khác.

**Message retention chạy kể từ lúc message được enqueue**, không reset lại khi worker ReceiveMessage nhiều lần. **Visibility timeout không kéo dài retention**. Queue có thể xóa message do TTL hết ngay cả khi chưa được consumer xử lý thành công.

### 10.2. DeleteMessage không thể undo bằng offset

Sau **DeleteMessage thành công**, message không còn thuộc queue để receive lại. SMQ không hỗ trợ reset committed consumer offset kiểu Kafka. Nếu email-worker đã delete dù gửi email thất bại, phương án là tra **source event journal/outbox/OSS archive** rồi **publish một message mới** với cùng application `eventId` (và re-drive ID riêng) để xử lý bù có kiểm soát.

### 10.3. Visibility timeout phù hợp p99 xử lý

| Thời gian xử lý job | Visibility chọn thử | Kiểm tra |
| --- | --- | --- |
| 1–3 giây | 30 giây mặc định tham khảo | Retry sớm sau crash có chấp nhận? |
| 30–60 giây | Lớn hơn p99 có margin hoặc extend | Worker restart/scale-down có xử lý lease? |
| 5–10 phút | Có `ChangeMessageVisibility` và heartbeat | Nếu crash, bao lâu được giao lại? |
| Lâu hơn max allowable | Chia job/checkpoint hoặc dùng workflow engine | Không tăng timeout vô hạn |

`ReceiptHandle` **thay đổi theo lần nhận**. Sau redelivery, dùng handle mới; không lưu handle đầu tiên rồi delete sau nhiều giờ. Consumer phải có idempotency vì hai workers có thể làm business effect trùng quanh timeout/network partition.

### 10.4. SMQ topic fan-out và subscription

SMQ topic có **subscriptions** tới các queues/HTTP endpoints. Với fan-out tới `email_queue` và `analytics_queue`, mỗi queue xử lý/retention riêng. **Retry đưa event từ topic đến queue** khác **retry worker xử lý message trong queue**. Nếu một subscription push thất bại, phải kiểm tra chính sách delivery/retry của topic; nếu queue worker lỗi, xem Receive/Delete/DLQ và retention của queue.

### 10.5. Khôi phục một message SMQ lỗi

1. Kiểm tra message đã **delete**, đang invisible, ở DLQ hay đã hết retention.
2. Nếu **invisible**, đợi visibility timeout hoặc thay đổi visibility có kiểm soát, không tự tạo bản sao trước khi xác định worker cũ có còn xử lý.
3. Nếu **DLQ**, validate payload/schema, xác nhận side effect chưa có, re-drive sang queue đích với **business eventId giữ nguyên**.
4. Nếu **đã delete/expired**, chỉ còn cách **reconstruct** từ nguồn durable; đừng “reset queue offset”.
5. Khi phát lại, rate limit và reconcile, tránh cộng điểm/gửi email lặp.

## 11. EventBridge: event bus, event stream và Event Tracking không giống nhau

**EventBridge event bus** chủ yếu nhận events, match **event rules** và phân phối tới targets; **event streams** là tuyến vận chuyển liên tục từ nguồn đến đích, một số nguồn có khả năng chọn **starting offset** và đọc lại theo retention của nguồn; **Event Tracking** là hệ quan sát trace/routing. Không đồng nhất cả ba thành “event archive tự replay vô hạn”.

### 11.1. Vai trò từng thành phần

| Thành phần | Điểm mạnh | Phục hồi thường gặp | Giới hạn |
| --- | --- | --- | --- |
| **Event bus** | N:M routing, filter, transform tới nhiều targets | Retry delivery / DLQ target theo policy, phát lại từ nguồn nếu có | Không mặc định là append log có committed offsets |
| **Event stream** | 1:1 transfer, event-source/sink connectivity | Chọn earliest/latest/starting position theo nguồn, resume/restart stream | Chỉ replay được bytes nguồn còn retained |
| **Event Tracking** | Xem event receive/filter/deliver traces | Điều tra nơi event bị bỏ/lỗi | Trace **không phải** business event archive đảm bảo replay |
| **EventHouse** (khi sử dụng) | Lưu trữ, quản trị, query historical event data | Có thể làm durable event store theo product/feature thật | Không suy mọi event bus đã tự lưu ở EventHouse |

Tài liệu **EventBridge — What is EventBridge?** cập nhật năm 2026 nêu event streams có **consumption replay** tùy nguồn; nhưng mô hình bus tập trung routing. **Tính năng “replay” trên trang sản phẩm marketing có thể còn được đánh dấu đang phát triển**, vì vậy không dùng để hứa replay đầy đủ từ bus khi chưa kiểm tra SDK/Console/Region và archive path thật.

### 11.2. Event stream lấy SLS làm nguồn: earliest vs latest

Theo tài liệu **Create an event stream from Simple Log Service** (03/2026), lựa chọn:

- **Earliest Offset:** bắt đầu từ logs còn tồn tại ở vị trí sớm nhất của SLS nguồn.
- **Latest Offset:** bỏ qua logs đã viết trước khi stream bắt đầu.

Điều này chỉ có ý nghĩa trong **retention của SLS Logstore** và các checkpoints/event stream được hỗ trợ. Không tự áp `Earliest Offset` cho mọi EventBridge connector nếu Connector đó không expose thao tác này.

### 11.3. EventBridge retry và DLQ thuộc tuyến delivery

```mermaid
flowchart LR
    SOURCE["Event source / SLS / Queue"] --> EB["EventBridge rule or event stream"]
    EB --> DEST["FC / SMQ / RocketMQ / HTTP target"]
    EB --> ERR["Retry policy for delivery failure"]
    ERR --> DLQ["Configured dead-letter target"]
    DEST --> APP["Downstream app processing / ACK"]
```

**EventBridge delivery success** chứng minh event đến target tương ứng, không chứng minh target app đã commit payment/analytics job. Nếu target là SMQ queue, còn một vòng **SMQ visibility/delete/DLQ** ở downstream. Nếu target là Function Compute, còn errors/retries của invocation hoặc business transaction. Phải có correlation ID và quan sát từng hop.

### 11.4. Event Tracking không thay event archive

Trong **EventBridge → Event Tracking**, có thể query theo Event ID hoặc time range tùy custom/system event bus, xem các pha **Receive → Filter → Deliver**, response/error của target. Tính năng quan sát có retention/quota riêng; **không nên thiết kế RPO=0 dựa trên khả năng mở trang trace**. Nếu cần phục hồi nhiều tháng, ghi các events cần thiết vào **OSS/SLS/EventHouse hoặc journal được quản trị** với versioning/immutability/retention.

## 12. Chọn phương án phục hồi theo trạng thái dữ liệu

Trước khi thao tác, phân loại **message bytes** và **business effect**:

| Broker còn message? | Business effect đã commit? | Chiến lược phù hợp |
| --- | --- | --- |
| Có | Chưa | Retry hoặc replay **đúng event/window** rồi commit và ACK |
| Có | Đã đúng | Replay có thể được nhưng **inbox/idempotency** phải suppress duplicate |
| Có | Đã sai | Correction/compensation theo business ledger trước khi re-drive |
| Không | Chưa | Backfill từ RDS outbox/OSS durable journal/CDC có metadata nguồn |
| Không | Đã đúng | Không nhất thiết phải publish lại; ghi nhận reconciliation và khoảng thiếu trong broker |
| Không | Không biết | Điều tra ledger/destination state, **không** phát lại side effects bừa |

### 12.1. Có thể chỉ cần xử lý DLQ

Nếu nhóm lỗi chỉ có 20 messages schema version 3 bị consumer v2 reject, **không reset cả topic 3 ngày**. Nên fix schema parser, validate 20 messages trong DLQ, re-drive từng batch nhỏ và kiểm tra business idempotency.

### 12.2. Có thể chỉ cần reset một partition

Nếu Kafka partition 7 có đoạn consumer commit sai từ offsets 100000–100250 còn partitions khác đúng, dừng toàn group rồi **reset đúng partition 7** theo procedure được hỗ trợ. Không reset tất cả partitions khi không cần; việc này làm tăng tải và duplicate suppression.

### 12.3. Có thể cần rebuild toàn projection

Nếu một lỗi schema/aggregate logic trong consumer ảnh hưởng nhiều tuần và messages gốc đã hết retention, không có “offset thần kỳ”. Phải **rebuild projection** từ nguồn authoritative: RDS/PolarDB snapshot + outbox/journal events + changelog hoặc analytics source có lịch sử. Đọc snapshot và events phải có **điểm nhất quán** để không hở/nhân thay đổi khi chuyển từ snapshot sang delta.

### 12.4. Reset latest là bỏ dữ liệu, không phải fix

Đối với group business-critical, `LATEST_OFFSET` chỉ được phép nếu có **business acceptance** rằng backlog bỏ qua có thể tái tạo bằng phương án khác hoặc không còn giá trị. Audit danh sách phạm vi bỏ, số messages ước lượng, người phê duyệt và các bước reconciliation. Không dùng latest để “xóa cảnh báo lag” cho đẹp dashboard.

## 13. Durable event journal: thiết kế nền tảng để backfill sau expiry

### 13.1. Transactional outbox trong RDS/PolarDB

Giả sử Orders DB thực hiện hai tác vụ trong **cùng transaction**:

```sql
-- MySQL mẫu trong môi trường lab, không chạy vào Production.
CREATE TABLE outbox_events (
  event_id VARCHAR(80) PRIMARY KEY,
  aggregate_id VARCHAR(80) NOT NULL,
  aggregate_version BIGINT NOT NULL,
  event_type VARCHAR(64) NOT NULL,
  schema_version INT NOT NULL,
  payload_json JSON NOT NULL,
  status VARCHAR(16) NOT NULL DEFAULT 'PENDING',
  created_at DATETIME(6) NOT NULL,
  published_at DATETIME(6) NULL,
  KEY idx_outbox_status_created (status, created_at)
) ENGINE=InnoDB;

START TRANSACTION;
UPDATE orders SET status='PAID', version=version+1
WHERE order_id=1001 AND status='CREATED';
-- Ứng dụng phải kiểm tra affectedRows=1 trước khi tạo event:
INSERT INTO outbox_events (
  event_id, aggregate_id, aggregate_version, event_type,
  schema_version, payload_json, created_at
) VALUES (
  'evt-order-1001-v7','1001',7,'OrderPaid',
  1,JSON_OBJECT('orderId','1001','status','PAID'),NOW(6)
);
COMMIT;
```

Mẫu SQL cần cột `version` trên bảng `orders` và logic kiểm tra transition trong application; không phải một transaction hoàn chỉnh có thể copy chạy ngay. Nếu update thất bại hoặc duplicate event ID, toàn transaction phải rollback. Dispatcher đọc outbox, publish stable `eventId`, rồi đánh dấu `SENT` có kiểm soát. Broker ACK **không** thay thế inbox ở consumer vì dispatcher có thể publish lại sau crash.

### 13.2. Outbox retention phải độc lập broker retention

Nếu broker giữ 3 ngày nhưng business cần replay 90 ngày, không xóa payload/journal ngay sau publish. Có thể:

1. Giữ **immutable compact event journal** trong OSS với manifest, partition theo ngày, checksum.
2. Giữ **metadata outbox** trong RDS để truy nguồn, bàn giao từ hot → cold retention đúng policy.
3. Ghi nhãn **schemaVersion, source aggregateVersion, eventOccurredAt**, source DB transaction/offset khi có.
4. Chỉ xóa/archival theo chính sách PII/retention và kiểm tra khả năng restore bằng diễn tập.
5. Thiết kế claim-check cho payload lớn, bảo đảm object có mặt trong toàn bộ replay window.

**OSS object không tự là event log được sắp thứ tự**: cần manifest/index, ordering key, event ID và checkpoint để khi backfill vẫn tái dựng được luồng hợp lý.

### 13.3. Khi replay từ journal thành message mới

```text
Source event E:
    eventId          = evt-order-1001-v7
    sourceVersion    = 7
    occurredAt       = 2026-11-28T05:00:00Z
    replayRunId      = null

Re-drive copy:
    eventId          = evt-order-1001-v7          # GIỮ NGUYÊN
    sourceVersion    = 7
    occurredAt       = original time
    replayRunId      = recovery-20261129-001       # METADATA MỚI
    brokerMessageId  = NEW ID (broker sinh)
```

Giữ `eventId` để consumer có thể nhận diện sự kiện cũ và không tính business effect lần hai. `replayRunId` phục vụ audit; nếu cần **tính lại projection từ đầu**, có thể dùng **recovery sink hoặc consumerName/version riêng** và business approval thay vì tắt idempotency của group đang phục vụ.

### 13.4. Event snapshot + delta đúng ranh giới

Đối với rebuild projection lớn:

```text
1. Snapshot authoritative source tại logical point L0.
2. Lưu snapshot + source watermark/CDC offset L0.
3. Apply delta events SAU L0 với dedup/transaction ordering.
4. Verify counts, aggregate versions, sums and checksums.
5. Switch readers sang projection mới sau quality gates.
```

Nếu chỉ lấy snapshot 01:00 rồi bắt đầu đọc events từ 03:00, **lỗ hổng 2 giờ** có thể làm mất dữ liệu. Nếu lấy delta sớm hơn L0, có thể có overlap và phải deduplicate. Đây là cùng nguyên tắc snapshot + CDC trong migration, nhưng áp dụng cho phục hồi event-driven projection.

## 14. Idempotent inbox: an toàn khi replay nhiều lần

### 14.1. Inbox dùng unique constraint

```sql
CREATE TABLE processed_events (
  consumer_name VARCHAR(80) NOT NULL,
  event_id VARCHAR(80) NOT NULL,
  payload_sha256 CHAR(64) NOT NULL,
  result_code VARCHAR(32) NOT NULL,
  processed_at DATETIME(6) NOT NULL,
  PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;
```

Trong **cùng transaction RDS**, consumer thử `INSERT processed_events` và ghi side effect (ví dụ cộng loyalty points). Nếu unique key trùng, kiểm tra stored result/hash rồi **không cộng lần nữa**, ACK nếu đã được xử lý đúng. **Không làm `SELECT EXISTS` rồi update side effect không khóa**; hai workers có thể race.

### 14.2. Commit trước ACK/offset

```mermaid
sequenceDiagram
    participant C as Consumer
    participant DB as RDS/PolarDB Inbox + Business
    participant M as Message Broker
    M-->>C: Event E
    C->>DB: BEGIN; dedup E; apply effect; COMMIT
    DB-->>C: Committed (or already processed)
    C->>M: ACK / Commit offset
    Note over C,M: Crash before ACK -> redelivery; DB dedup suppresses duplicate
```

Trường hợp **ACK trước DB commit** tạo khả năng mất side effect vĩnh viễn. Trường hợp **DB commit trước ACK** có thể gây redelivery, nhưng xử lý được bằng durable inbox. Với external payment/email providers, DB inbox **không** kéo theo external API trong cùng transaction; cần provider idempotency key hoặc trạng thái `PENDING/CONFIRMED` để reconcile outcome mơ hồ.

### 14.3. Vấn đề đặc biệt với Kafka parallel processing

Committed offset là **vị trí kế tiếp để đọc**, cần đảm bảo mọi records trước offset đó của **cùng partition** đã hoàn tất. Nếu batch `[100, 101, 102]` xử lý bất đồng bộ, record 102 xong trước 101, không được commit offset 103 ngay. Phải track contiguous completed offsets, xử lý rebalance/assignment và tránh commit trên partition đã mất quyền sở hữu.

### 14.4. Retention của inbox đủ dài

```text
Inbox dedup retention >= broker retention
                      + max retry/DLQ re-drive delay
                      + manual incident replay window
                      + margin
```

Nếu inbox xóa event IDs sau 3 ngày nhưng DLQ được re-drive sau 30 ngày, event cũ có thể được tính lần hai. Với side effect tiền bạc, giữ idempotency ledger theo chính sách kế toán/audit phù hợp; tránh giữ PII raw quá mức.

### 14.5. Idempotency không tự sửa thứ tự nghiệp vụ

Consumer nhận `OrderShipped(version=9)` trước `OrderPaid(version=7)` dù cả hai unique. Inbox giúp xử lý đúng một lần mỗi event, nhưng không sửa **causal ordering**. Dùng `aggregateVersion` và state machine `CREATED → PAID → SHIPPED`, có thể chờ/reconcile missing version. **FIFO per MessageGroup** giúp giữ thứ tự broker nhận, không tự sửa producer gửi sai business sequence.

## 15. Thiết kế một recovery lane riêng thay vì tua Production bừa bãi

Một nguyên tắc thực tiễn là **tách phần khôi phục khỏi traffic đang phục vụ** khi có thể, đặc biệt nếu replay một khối lịch sử lớn.

```mermaid
flowchart LR
    SRC["Orders RDS/outbox"] --> MAIN["RocketMQ/Kafka main topic"]
    SRC --> OSS["Durable OSS event archive"]
    MAIN --> PROD["Production consumer group"]
    OSS --> CHECK["Recovery manifest + validator"]
    CHECK --> RL["Recovery publisher (rate limited)"]
    RL --> RT["Recovery topic / isolated group"]
    RT --> ST["Staging projection"]
    ST --> VERIFY["Business reconciliation"]
    VERIFY --> SWITCH["Controlled publish/switch"]
```

**Lợi ích:** có thể thử schema/parser mới, tính toán lại state, theo dõi lag riêng và không vô tình làm gián đoạn group Production. Tuy nhiên tạo recovery topic/group, staging DB và publisher có phí; cần **permitted resource** và tắt/cleanup sau khi nghiệm thu.

### 15.1. Ba chiến lược

| Chiến lược | Ưu điểm | Rủi ro | Chọn khi |
| --- | --- | --- | --- |
| **In-place offset reset** | Nhanh, không cần topic mới | Ảnh hưởng toàn group, đọc lại dữ liệu/side effects | Cửa sổ nhỏ, inbox an toàn, có maintenance |
| **Isolated replay group/sink** | Giảm rủi ro Production, so sánh song song | Tài nguyên thêm, cần starting offset rõ | Cần test code/schema mới và quality gates |
| **Rebuild từ snapshot + outbox/OSS journal** | Có thể phục hồi sau retention expiry | Phức tạp logical cutoff, throughput, schema evolution | Message bytes gốc đã mất hoặc cần lịch sử dài |

### 15.2. Manifest của một lần replay

```yaml
# Tài liệu operator, KHÔNG phải YAML API của Alibaba Cloud.
replayRunId: replay-orders-20261129-001
environment: staging
source:
  product: apsaramq-rocketmq-5x
  instance: REPLACE_WITH_LAB_INSTANCE
  topic: orders_events_normal_lab
scope:
  consumerGroup: cg_loyalty_lab
  startUtc: "2026-11-28T00:00:00Z"
  endUtc: "2026-11-28T06:00:00Z"
strategy: isolated-replay
reason: loyalty-projection-correction
sourceLedger: orders-outbox
maxEventsPerSecond: 100
businessSideEffectsEnabled: false
requiresApproval: true
expected:
  distinctEventIds: 1200
  duplicateEffects: 0
  reconciledAggregateCount: 1200
cleanup:
  recoveryTopic: after-review
  manifestAndAudit: retain-by-policy
```

Số lượng trong biểu mẫu hoàn toàn giả lập. Một manifest tốt chứa **time zone, topics/groups/partitions, nguồn events, snapshot/offset, schema version, replay run ID, sink, throttling, allowed side effects, cost cap, owner và rollback**. Không lưu secret/access token trong manifest.

### 15.3. Tải bù: điều tiết và thứ tự

Đọc lại 10 triệu messages và gọi `UPDATE RDS` 10 triệu lần có thể làm chết hệ thống đích. Dùng `maxInflight`, bounded worker pool, rate limiter, batching có điều kiện, backoff và quota. Nếu thứ tự theo `orderId` là business invariant, giữ **per-aggregate ordering** hoặc version checks; không xáo trộn chỉ để đạt maximum throughput.

### 15.4. Điều kiện publish/merge

```text
Recovered event count vs source journal: PASS
Distinct business event IDs: PASS
Per-aggregate highest version: PASS
Critical sums/payment/loyalty balances: PASS
No unexpected downstream side effects: PASS
Consumer lag and oldest age acceptable: PASS
Approval from data/business owner: PASS
```

Chỉ sau khi đạt quality gates mới chuyển reader sang projection mới hoặc áp correction có kiểm soát. Nếu side effect không thể đảo (đã gửi email/charge), phải áp dụng reconciliation/compensation thay vì “replay cho chạy lại lần nữa”.

## 16. Phân loại lỗi trước khi quyết định phục hồi

| Lỗi | Dữ liệu còn khả năng phục hồi? | Bước ưu tiên |
| --- | --- | --- |
| Consumer Pod OOM/restart nhưng broker còn data | Có, trong retention | Sửa OOM, resume progress, đo catch-up |
| Schema mismatch khiến 50 events vào DLQ | Có nếu retain DLQ | Sửa parser, canary re-drive DLQ |
| Consumer ACK trước DB commit | Có thể nếu message retained hoặc journal còn | Reconcile DB, replay thiếu effects, sửa code |
| Producer gửi message trước DB commit | Event có thể không có business transaction | Validate source state; không áp event vô điều kiện |
| Kafka offset reset nhầm latest | Backlog bị bỏ qua; bytes có thể vẫn còn log | Stop group, chọn retained timestamp/partition, reset lại |
| RocketMQ latest reset làm skip một ngày | Bytes còn trong storage duration thì có thể replay | Time reset với approval, inbox dedup |
| Source message hết retention | Không còn trong broker | RDS/outbox/OSS/CDC backfill, ghi nhận RPO nếu thiếu source |
| SMQ queue message đã DeleteMessage | Không còn qua queue receive | Durable source journal/re-publish |
| DLQ không bật retention, poison bị discard | Không còn trong DLQ | Reconstruct từ ledger hoặc incident record |
| FIFO một hot group bị poison | Message sau có thể bị chặn | Triage retry/DLQ, giữ aggregate order |
| EventBridge target HTTP bị lỗi | Có thể còn trong retry/DLQ theo rule policy | Kiểm tra Event Tracking, target retry và side effects |
| Region outage | Tùy multi-AZ/multi-region architecture | DR plan, đổi nguồn routing sau xác minh authoritative writer |
| Replay tạo trùng loyalty/payment | Business effect sai dù broker healthy | Dedup/reconcile/compensate; tạm dừng re-drive |
| Consumer lag bằng 0 nhưng dashboard thiếu data | Offset ACK nhưng sink chưa commit hoặc ETL chậm | Trace end-to-end source → sink, kiểm tra transactional effects |

### 16.1. Không xóa DLQ/offset trước khi thu thập bằng chứng

Giữ message ID, original event ID, topic, group, attempt, broker stored timestamp, schemaVersion, source aggregateVersion, error code, DLQ transfer time và relevant business row state. Nếu phải che PII, lưu **hash/IDs đã masking** thay vì dump raw body vào ticket. Một offset reset không nên là thao tác đầu tiên khi chưa biết lỗi xảy ra ở tầng nào.

### 16.2. Reset latest có thể giảm chi phí nhưng làm hỏng nghiệp vụ

Khi consumer chậm, chọn latest có thể làm dashboard báo lag = 0 ngay. Nhưng business bỏ qua 100.000 `OrderPaid` cũ là sai trừ khi đã có plan để rebuild analytics/loyalty từ nguồn. **Không cho điều kiện báo động kỹ thuật ép operator bỏ dữ liệu nghiệp vụ**. Nếu thật sự được duyệt skip, ghi rõ `acceptedDataLossWindow`, `reconciliationOwner` và ticket.

## 17. Giám sát retention headroom, lag và end-to-end recovery

### 17.1. Bộ chỉ số tối thiểu

| Metric | Dùng để làm gì? | Ví dụ cảnh báo |
| --- | --- | --- |
| **Consumer lag count** | Group còn bao nhiêu messages | Tăng liên tục so producer rate |
| **Consumer lag latency / oldest age** | Message lâu nhất chưa xử lý đã chờ bao lâu | Vượt 25% retention window |
| **Retention headroom** | `configuredRetention - oldestPendingAge` | Sắp bằng 0 hoặc dưới recovery SLA |
| **Incoming publish rate** | TPS/message size vào topic | Burst vượt downstream capacity |
| **Successful processing rate** | Thực tế business commits/s | Thấp hơn publish rate kéo dài |
| **Retry rate/count** | Consumer failure đang lặp | Tăng nhanh sau deploy |
| **DLQ ingress/count** | Poison/failed messages cần triage | >0 cho business-critical group |
| **Offset commit progress** | Group có đang tiến lên không? | Stalled offsets dù consumer Running |
| **Consumer online/concurrency** | Pod/SDK/connection health | Group offline hoặc HPA thiếu replicas |
| **Source outbox pending age** | Producer chưa publish thành công | Broker lag tốt nhưng outbox trễ |
| **Sink business validation** | Business correctness/completeness | Source 1000 events nhưng sink 995 effects |
| **Application p95/p99 latency** | Sức khỏe endpoint đích khi replay | RDS/OSS/FC nghẽn sau tăng concurrency |
| **Cost and storage** | Retained bytes, DLQ, archive, request traffic | Vượt budget khi mở rộng retention |

### 17.2. Metric headroom và quyết định hành động

```text
retention_headroom = broker_retention_window - oldest_pending_message_age

Ví dụ:
  broker retention = 72 giờ
  oldest pending age = 60 giờ
  headroom = 12 giờ

Nếu dự kiến sửa code 8h + drain backlog 10h:
  cần 18h > headroom 12h
  => hiện tại KHÔNG có đủ thời gian bảo đảm bắt kịp.
```

Đây là cách tính gần đúng; broker có thể có giới hạn retention theo message type và nguồn timestamp khác nhau. Khi thiếu headroom: bảo toàn nguồn events khác, tăng retention **nếu trong giới hạn sản phẩm và được phê duyệt**, giảm thời gian sửa, tăng target throughput **khi downstream chịu được**, hoặc lập kế hoạch backfill từ journal.

### 17.3. Metrics Alibaba Cloud theo sản phẩm

**RocketMQ 5.x:** xem Dashboard/CloudMonitor các metrics **ConsumerLagPerGidTopic**, **ConsumerLagLatencyPerGidTopic**, producer send/receive throttling, DLQ event count và message trace. Với FIFO cần kiểm tra retry/head-of-line blocking theo message group.

**Kafka:** xem per-partition committed offset, log start/end, accumulated messages, rebalance frequency, consumer online status và offset commit errors. **Nếu committed offset không tồn tại**, lag hiển thị có thể là 0/blank hoặc cách tính khác tùy Console; không kết luận backlog đã hết chỉ từ màn hình một số.

**SMQ:** xem visible/invisible/delayed message counts, receive/delete rates, message age, topic push errors, queue DLQ. Invisible count có thể tăng do worker crash hoặc processing dài; chưa chắc do queue không phát được.

**EventBridge:** xem event receive/filter/delivery trace, target errors, retry/DLQ, event stream source lag/starting offset, Function Compute invocation status và downstream queue health. Không gộp `event delivered to SMQ` với `order processed`.

### 17.4. Alert ít nhưng có hành động rõ

- **Warning:** oldest age > 20–30% retention hoặc tốc độ backlog tăng 10 phút, on-call chuẩn bị capacity.
- **Critical:** headroom nhỏ hơn thời gian khôi phục dự kiến cộng biên; ưu tiên data preservation và escalation.
- **Correctness:** inbox duplicate hash conflict, payment/loyalty count mismatch; **chặn replay** tới khi có owner điều tra.
- **DLQ:** số messages vào DLQ > 0 hoặc tăng đột biến; bảo đảm retention toggle/topic tồn tại.
- **Security:** thay retention, offset reset hoặc quyền replay khi không có change request.

Đây là **ngưỡng minh họa**. Cần hiệu chỉnh theo SLO thực, volume, message size, retention và lịch on-call. Với broker 24h, “alert sau 23h” gần như không đủ thời gian để khôi phục.

## 18. Runbook chung: Before → Execute → Verify → Close

### 18.1. Before: xác định có thể replay không

1. **Phân loại sự cố:** lost consumption, wrong business effect, poison message, source publication gap hay stream routing error?
2. **Chốt scope:** environment/Region, service, instance, topics, groups, time window UTC, partition/message groups và schema versions.
3. **Xác nhận dữ liệu:** retention configured, earliest readable timestamp/offset, oldest pending age, last good business checkpoint, DLQ policy, outbox archive có sẵn?
4. **Chốt single-writer:** trong giai đoạn phục hồi, không để cả original và recovery consumers cùng ghi một projection với rules xung đột nếu chưa có idempotency/locking.
5. **Thẩm định side effect:** consumer có payment/email/loyalty/stock changes? Đã có durable inbox/provider idempotency chưa?
6. **Chọn phương án:** retry/DLQ, in-place reset, isolated replay hoặc source backfill theo bảng ở mục 12.
7. **Ước tính nguồn lực:** số events, size, retry %, broker quota, downstream writes/s, total cost và window.
8. **Approval/audit:** owner business/data, SRE, security, runbook ID và rollback plan.

### 18.2. Execute: canary, throttle và trace

1. Backup/export **manifest/offsets/group status** theo quyền và chính sách, không sao chép raw PII.
2. Fix root cause (code/schema/network/credentials), deploy canary trước.
3. Pause/stop affected consumers đúng yêu cầu reset của sản phẩm; với Kafka bắt buộc stop mọi members.
4. Chọn correct starting point với overlap an toàn; không chọn latest mặc định.
5. Mở recovery ở **rate limit thấp**, xử lý canary 10–100 events; verify duplicate suppression và business output.
6. Tăng gradual throughput nhưng luôn theo dõi sink CPU/locks/IO và broker throttling.
7. Với long-running replay, checkpoint progress độc lập theo `replayRunId`, không ack trước sink commit.
8. Ghi sự kiện lỗi và tạm dừng nếu phát hiện data mismatch, unexpected side effects hoặc retry loop.

### 18.3. Verify: không chỉ đếm message

```text
Producer/source event journal:
  distinctEventIds, aggregateVersions, source transaction status
      |
      v
Consumer inbox:
  committedEventIds, duplicateSuppressed, errors/quarantine
      |
      v
Business sink:
  orders/loyalty/inventory, amounts per currency, state versions
      |
      v
Monitoring:
  lag count, oldest age, DLQ, end-to-end freshness, latency SLO
```

Business correctness có thể đòi so **sum(points)**, count(OrderPaid) và payment ledger theo cùng cutoff; một group lag 0 nhưng 100 events ACK sai thì vẫn fail. Nếu có eventual consistency, chốt window quan sát và reconciliation SLA rõ.

### 18.4. Close: sửa quy trình và cleanup

1. Lưu manifest, time window, before/after offsets, event counts, skipped/failed IDs, cost estimate và approval.
2. Xác nhận **recovery group/topic** không còn producer/consumer phụ thuộc trước khi xóa.
3. Đặt lại HPA/concurrency/quota từ incident mode về vận hành thường.
4. Bổ sung tests cho schema evolution, ack-before-commit, DLQ disabled, retention expiry và consumer restart.
5. Chốt ngày review retention & recovery drill tiếp theo; nếu đã phải chạm gần hết retention, cần nâng buffer hoặc archive design.

## 19. Bảo mật replay: reset offset là quyền có thể gây hại

### 19.1. Tách quyền đọc, xử lý và điều phối

| Vai trò | Quyền cần | Không nên cấp |
| --- | --- | --- |
| Orders producer | Publish vào topics được phép | Reset offset của mọi group, xóa topic |
| Loyalty consumer runtime | Subscribe/ACK group loyalty; đọc DB projection đúng schema | Full topic management/Replay production |
| Analytics consumer | Subscribe group analytics, ghi data mart | Gọi payment provider hoặc xem raw secrets |
| Incident operator | Xem metrics, traces, DLQ, status | Tự reset latest hoặc purge DLQ khi chưa có approval |
| Recovery lead/SRE | Reset offset/re-drive theo scope, approval và ghi audit | Unrestricted admin across regions/accounts |
| Security/auditor | Audit reset actions, policy changes, data access | Thay đổi source transactions |
| Data/business owner | Phê duyệt scope, loss acceptance, publish corrected state | Truy cập production credentials không cần thiết |

**RAM** là lớp quyền control plane Alibaba Cloud. API RocketMQ `ResetConsumeOffset` có action `rocketmq:ResetConsumeOffset` theo OpenAPI 2026. Giới hạn resource scope tới instance/group phù hợp và theo JIT approval nếu nền tảng hỗ trợ; không cho ứng dụng runtime quyền tự tua group. Với Kafka/SMQ/EventBridge, quyền tương đương có tên policy khác: xác nhận theo tài liệu từng service, **không copy nguyên policy RocketMQ**.

### 19.2. Network và dữ liệu nhạy cảm

```text
VPC/application ACK/ECS
  -> private broker endpoint / relevant SDK TLS & credentials
  -> consumer business DB/OSS

Recovery environment:
  -> restricted service identity
  -> read-only OSS event archive
  -> staging topic/sink
  -> approved publish/correction path
```

- Không mở broker/RDS public endpoint để “fix nhanh” việc replay; kiểm tra Region, VPC, SG/CIDR, TLS/CA và client protocol.
- **OSS event archive** có thể chứa lịch sử PII nhiều năm: áp bucket policy, KMS encryption, object versioning/retention khi phù hợp, least-privilege access và audit.
- DLQ/traces thường chứa payload lỗi: **mask email, số điện thoại, token, PAN/payment details**, chỉ xuất `eventId`, hash hoặc metadata cần thiết vào ticket.
- Không ghi AccessKey/secret/SAS/signed OSS URLs trong manifest, console screenshots hoặc sample scripts.
- Khi phát lại events lâu năm, kiểm tra **privacy deletion/consent/legal retention**: một user từng yêu cầu xóa dữ liệu không nên bị replay làm tái xuất thông tin đã phải xóa.

### 19.3. Quyền replay, overwrite và retention phải có audit

Những thay đổi cần ghi nhận:

1. Thay **message retention policy** của RocketMQ/Kafka/SMQ.
2. Reset Kafka consumer offsets hoặc RocketMQ consumption progress.
3. Tạo/dừng/recreate consumer group, đổi starting position và subscriptions.
4. Tắt/bật DLQ retain policy, thay max retries hoặc DLQ target.
5. Re-drive DLQ, rebuild từ archive hoặc bật recovery publisher.
6. Xóa topic, queue, archive objects hoặc làm sạch inbox/outbox.
7. Chuyển business projection từ staging sang Production.

Mỗi change record nên có **ai, tại sao, phạm vi, thời gian UTC, trước/sau, người duyệt, số events ảnh hưởng và kết quả đối soát**.

## 20. FinOps: retention dài và replay có chi phí ẩn

### 20.1. Dung lượng lưu trữ xấp xỉ

Nếu producer gửi **2.000 messages/s**, trung bình mỗi payload **2 KiB**, retention **7 ngày**:

```text
Messages per day = 2,000 × 86,400 = 172,800,000
Payload bytes per day ≈ 172,800,000 × 2 KiB ≈ 329.6 GiB
Payload bytes for 7 days ≈ 2.25 TiB (chưa gồm overhead)
```

Đây là **ước lượng payload thô**, không phải storage bill thực. Broker có metadata, replication, compression, control-plane policies, disk/network accounting và edition-specific billing. Kafka topic log có segment/retention overhead; RocketMQ managed có model riêng. Không dựa vào một hệ số replication tự đoán để xuất báo giá.

### 20.2. Những nguồn chi phí khi replay

| Hạng mục | Phát sinh từ | Kiểm soát |
| --- | --- | --- |
| Broker storage | Retention dài, message size, replay archive/DLQ | Giữ thời hạn phù hợp SLO và legal policy |
| Broker read/write requests | Reset/replay gây đọc lại; re-drive tạo writes mới | Throttle, khoanh đúng topic/partition/window |
| Kafka log partitions | Replication/segment storage và broker throughput | Tránh tăng partitions vô điều kiện |
| DLQ/quarantine | Payload lỗi giữ lâu và retry có thể nhân lưu lượng | Owner + cleanup sau khi verify, giữ audit metadata |
| OSS event archive | Objects, requests, versioning, KMS và archive retrieval | Nén phù hợp, partition/manifest, lifecycle hợp lý |
| Recovery group/topic | Thêm tài nguyên broker và consumer | Dùng staging có quota, xóa sau approval |
| ECS/ACK/FC/ECI | Worker CPU/memory/replicas/invocations | Capacity guard, HPA max, avoid retry storm |
| RDS/PolarDB/OSS sink | Thêm reads/writes/locks/IO/network | Bounded concurrency, batch và dedup |
| Monitoring/audit | Log payloads/traces/SLS/CloudMonitor | Sampling, redact, retention controls |
| Network | Cross-AZ/Region egress và endpoint transfers | Chọn Region và path phù hợp data residency |
| Incident labor | Khôi phục/đối soát/backfill nhiều lần | Test drill và runbook có automation review |

### 20.3. Khi nào tăng retention, khi nào archive?

| Mục tiêu | Lựa chọn có thể hợp lý | Trade-off |
| --- | --- | --- |
| Consumer outage thường 2–6 giờ | Broker retention vài ngày + inbox | Đơn giản, có safety margin |
| Consumer outage có thể 2 tuần | Broker retention nếu edition hỗ trợ và chi phí hợp lý | RocketMQ 5.x giới hạn 30 ngày; tăng metering |
| Replay lại 6 tháng lịch sử | OSS/warehouse event journal | Cần index/manifest/replay pipeline và audit |
| Truy vết đúng một payment event | RDS immutable ledger + Message Trace | Trace broker không phải source of truth |
| Báo cáo T+1 dựa trên events | Event archive + MaxCompute batch/CDC | Thêm độ trễ và chi phí ETL |
| Khôi phục sau Region outage | Multi-region replicated journal/DR | RPO/RTO phụ thuộc topology, xung đột và phí |

**Không tối ưu bằng giảm retention dưới thời gian khôi phục thực tế** chỉ để giảm storage bill. Một sự cố mất một ngày sự kiện thanh toán có thể tốn nhiều hơn phí broker của cả năm. Ngược lại, giữ mọi payload nhạy cảm 365 ngày trong broker khi chỉ cần metadata audit cũng tạo rủi ro bảo mật/chi phí.

### 20.4. Cảnh báo thay đổi config có thể tác động dịch vụ

Một số thao tác đổi Kafka message configuration kích hoạt **rolling restart**, client reconnection; phải có maintenance window. Retention RocketMQ 5.x và DLQ policy thay đổi cần kiểm tra edition/feature restrictions và ảnh hưởng hiện hành. **Không xem thay retention là cách phục hồi message đã bị cleanup**: tăng TTL hôm nay không hồi sinh segments đã xóa hôm qua.

## 21. Bài thực hành: consumer offline, replay đúng cửa sổ và đối soát

### 21.1. Môi trường và giả định

Sử dụng **Alibaba Cloud lab account** đã cấp quyền và budget, không dùng Production:

```text
Region:                  Region lab được duyệt
Primary broker:          ApsaraMQ for RocketMQ 5.x (NORMAL topic)
Topic:                   orders_replay_lab
ConsumerGroup:           cg_loyalty_replay_lab
Consumer mode:           concurrent delivery
Dead-letter topic:       orders_replay_dlq_lab
DB:                      RDS MySQL lab (orders, outbox, processed_events)
SDK:                     RocketMQ 5.x gRPC hoặc client được instance hỗ trợ
Retention:               Giá trị cấu hình lab >= 24h, xác minh thực tế
Producer events:         20 OrderPaid giả lập với distinct event IDs
Optional Kafka:          1 topic, 2 partitions, group cg_kafka_replay_lab
Optional SMQ:            1 queue, 2 workers, TTL/visibility hợp lệ
Optional EventBridge:    event stream từ source cho phép earliest/latest
Rate limit:              nhỏ, theo quota lab; không test overload Production
```

Nếu không có quyền tạo broker/cơ sở dữ liệu, nộp **manifest thiết kế, truy vấn/kịch bản giả lập và kết quả dự kiến**, không khẳng định đã thao tác trên Alibaba Cloud. Ghi rõ edition, Region, SDK và resource IDs nếu thực chạy (che thông tin nhạy cảm).

### 21.2. Chuẩn bị event journal và inbox

Tạo `outbox_events` và `processed_events` từ các ví dụ mục 13–14 trong **RDS lab**. Các bảng cần business keys độc nhất và indexes phù hợp. Một producer thử nghiệm phát events:

```json
{
  "eventId": "evt-order-1001-paid-v1",
  "eventType": "OrderPaid",
  "aggregateId": "1001",
  "aggregateVersion": 1,
  "schemaVersion": 1,
  "occurredAt": "2026-11-29T05:00:00Z",
  "data": {
    "orderId": "1001",
    "points": 100
  }
}
```

Tạo 20 messages với `eventId` khác nhau, content hoàn toàn giả lập; lưu source journal/manifest `expectedDistinctEventIds=20`. Consumer loyalty dùng `(consumer_name,event_id)` làm inbox unique key và **cộng điểm trong cùng DB transaction**; chỉ ACK sau commit. Ghi `processed_count`, `duplicate_suppressed`, points theo user/order.

### 21.3. Thử 1 — baseline delivery

1. Tạo RocketMQ NORMAL topic và consumer group trên Console; không dựa auto-create.
2. Cấu hình subscribe filter nhất quán giữa các consumers cùng group.
3. Publish 10 events đầu, đợi handler xử lý, xác nhận **10 unique inbox rows** và đúng số điểm.
4. Ghi producer send receipts, broker MessageIds, business eventIds và group progress.
5. Không dùng số lần callback consumer làm bằng chứng duy nhất, vì có thể redeliver; dùng **business durable ledger**.

### 21.4. Thử 2 — tạm dừng consumer, quan sát backlog

1. Dừng/scaledown consumer lab, không xóa group hoặc topic.
2. Publish 10 events còn lại, xem `ConsumerLagPerGidTopic` và `ConsumerLagLatencyPerGidTopic` tăng.
3. Tính `retention_headroom` từ cấu hình và age của message chờ lâu nhất.
4. Khôi phục consumer, đợi xử lý nốt 10 messages, verify inbox count **20**, duplicate effects = 0.
5. So thời gian drain thực với công thức `backlog / net drain rate`; giải thích khác biệt do retries, start delay, processing time.

### 21.5. Thử 3 — replay cùng window đã xử lý

1. Lấy time window UTC tương ứng 10 events đầu, xác nhận còn trong retention.
2. **Cô lập business effects** nếu chưa hoàn thiện inbox, không cho chạy một external email/payment provider thật.
3. Thực hiện **Reset Consumer Offset → Start from specified time** trên group/topic lab theo Console.
4. Chạy consumer có rate limit; message callbacks có thể tăng, nhưng **inbox unique rows vẫn đúng 20** và tổng loyalty points không đổi.
5. Ghi event IDs duplicate suppressed, broker MessageIds và before/after group progress.
6. Nếu reset chọn thời điểm gần ranh giới, dùng overlap và dedup; không kết luận broker đảm bảo timestamp chính xác từng microsecond.

### 21.6. Thử 4 — poison message và DLQ

1. Trong lab bật **Retain Dead-letter Messages** và tạo DLQ topic phù hợp (NORMAL/FIFO theo policy).
2. Publish một event có `schemaVersion=999` hoặc validation error được kiểm soát.
3. Set retries nhỏ trong môi trường lab nếu được phép, xác nhận chuyển vào DLQ sau giới hạn.
4. Ghi original `eventId`, broker MessageId trước/sau DLQ transfer, DLQ arrival time và retention riêng.
5. Sửa consumer/transform, **canary re-drive một event**; business ledger không được ghi đúp.
6. Khẳng định DLQ chỉ hữu ích vì retain policy đã bật; nếu tắt thì event có thể bị discard.

### 21.7. Thử 5 — Kafka reset có kiểm soát (tùy quyền)

1. Tạo Kafka topic lab có 2 partitions, group với `enable.auto.commit=false` và handler commit sau DB transaction.
2. Publish các records với keys ổn định, ghi per-partition offsets và timestamps.
3. Cho group xử lý, ghi committed offset và log start/end.
4. **Stop toàn bộ consumers**, đợi group offline theo session timeout.
5. Console **Reset Consumer Offset → Selected topic → Specified time hoặc partition offset**.
6. Resume; verify replayed records có inbox suppress duplicates, và không ghi over-offset khi còn in-flight records.
7. **Không thực hiện Latest reset trên dữ liệu quan trọng**. Nếu muốn minh họa, dùng topic riêng không có business effects và ghi rõ skip semantics.

### 21.8. Thử 6 — SMQ visibility và no-offset replay (tùy quyền)

1. Tạo SMQ queue lab, xác nhận **MessageRetentionPeriod** và visibility timeout.
2. Send một message với `eventId` cố định, `ReceiveMessage` nhưng **không DeleteMessage**.
3. Đợi visibility timeout rồi nhận lại từ worker khác; kiểm tra **ReceiptHandle mới** và inbox dedup.
4. Delete bằng handle hiện hành, thử receive lại: message đã delete không còn trong queue.
5. Từ outbox journal, **publish một message mới** cùng application event ID; consumer phải suppress duplicate effect.
6. Giải thích vì sao Kafka/RocketMQ offset reset không phải thao tác có sẵn trong SMQ.

### 21.9. Thử 7 — EventBridge/SLS (tùy quyền)

Tạo event stream lab dùng SLS làm nguồn nếu connector được phép, chọn earliest/latest trong source settings và xác nhận events mà sink nhận. Thử target delivery failure có DLQ theo policy, dùng **Event Tracking** tìm Receive/Filter/Deliver. Không kết luận trace có thể replay như event archive. Nếu không có SLS, nộp sơ đồ flow và runbook.

### 21.10. Thử 8 — expiry và source backfill bằng mô phỏng

**Không cần đợi nhiều ngày** để message thật expire. Dựng một manifest giả định: broker chỉ retain 24h, consumer outage 36h, một ngày messages đã bị cleanup. Thiết kế lại:

```text
Source orders/outbox journal
  -> query eventIds trong thời gian thiếu
  -> generate recovery manifest + checksums
  -> publish to staging topic with replayRunId
  -> validated consumer inbox/aggregateVersion
  -> reconcile business sink and publish if PASS
```

Xác nhận **retained events được replay qua broker** và **expired events chỉ phục hồi được từ durable source**, không coi hết hạn là lỗi broker. Với journal bị xóa theo retention/privacy, lập biên bản data gap/RPO thay vì tự bịa message đã biến mất.

## 22. Ma trận nghiệm thu và mẫu báo cáo khôi phục

| Mã | Kiểm thử | Điều kiện đạt |
| --- | --- | --- |
| T01 | Phân loại product | Không áp offset reset Kafka cho SMQ/EventBridge bus |
| T02 | Retention inventory | Có thông số thật của RocketMQ/Kafka/SMQ/nguồn EventBridge |
| T03 | Time semantics | Phân biệt occurredAt/brokerStoredAt/processedAt/committedAt |
| T04 | Group isolation | Replay group loyalty không làm group email đổi progress |
| T05 | RocketMQ pause/restart | Consumer tiếp tục theo group progress khi còn retention |
| T06 | RocketMQ reset time | Đọc lại retained events đúng window gần timestamp yêu cầu |
| T07 | RocketMQ reset latest | Có mô tả **skip backlog** và approval trước thao tác |
| T08 | RocketMQ delayed/retry | Biết reset không xử lý trực tiếp scheduled/waiting-retry |
| T09 | RocketMQ DLQ | Retain bật, topic khác original, eventId giữ nguyên |
| T10 | DLQ MessageId | Biết DLQ broker MessageId có thể đổi, application eventId ổn định |
| T11 | Kafka dual retention | Phân biệt message payload retention với group offset retention |
| T12 | Kafka stop group | Không reset khi consumer còn active |
| T13 | Kafka partition reset | Chỉ affected partitions/topics được tua nếu có thể |
| T14 | Kafka manual commit | Chỉ commit offsets sau business commit và contiguous completion |
| T15 | Kafka expired log | Không tuyên bố reset có thể lấy log segment đã xóa |
| T16 | SMQ visibility | No delete → redelivery, receipt handle hiện hành |
| T17 | SMQ DeleteMessage | Không có reset offset sau xóa; backfill từ durable source |
| T18 | EventBridge tracing | Phân biệt receive/filter/deliver trace với lưu event bền vững |
| T19 | Event stream source | Starting earliest/latest chỉ khi connector/retention nguồn hỗ trợ |
| T20 | Durable outbox | Business transaction và event record cùng commit |
| T21 | Idempotent inbox | Replayed event không tạo duplicate business effect |
| T22 | Aggregate ordering | Replay giữ/kiểm tra version hợp lệ, không phá state machine |
| T23 | Retention headroom | Tính được cửa sổ còn đủ so với recovery/drain estimate |
| T24 | Business reconciliation | Source journal count và sink effects khớp theo cutoff |
| T25 | Rate limit | Replay không làm RDS/OSS/FC quá tải hoặc vi phạm SLO |
| T26 | Security & audit | Offset reset/re-drive có owner, approval, least privilege |
| T27 | FinOps | Có ước lượng broker retention, DLQ, OSS, group, processing và egress |
| T28 | Source expiry backfill | Biết rebuild từ journal/snapshot + delta, không invent missing bytes |
| T29 | Incidents | Có các runbook ACK-before-commit, poison, topic expired, wrong reset |
| T30 | Cleanup | Tài nguyên replay không tiếp tục tiêu thụ phí ngoài kế hoạch |

### 22.1. Biểu mẫu evidence

```text
Environment / Region / Broker product / edition / SDK:
Incident ID / UTC start / UTC end / detectedAt:
Topic(s) / group(s) / partition(s) / message types:
Broker retention and earliest readable timestamp/offset:
Offset retention and consumer state (where applicable):
Oldest pending message age / retention headroom:
Source event journal/checkpoint/snapshot availability:
Last good business event ID / aggregate version:
Cause: producer, broker, consumer, network, schema or target:
Selected strategy: retry, DLQ, reset, isolated replay or source backfill:
Approval / audit ticket / operator identity:
Replay start/end in UTC / estimated distinctEventIds:
Before and after offsets or group progress:
Canary result / throughput / retry / DLQ / application p99:
Number of events replayed / duplicate suppressed / failures:
Business counts, monetary totals (by currency), state versions:
Data gap and approved RPO impact if any:
Costs by broker, archive, workers, DB, network and monitoring:
Remaining blockers and cleanup action/date:
```

### 22.2. Những điểm cần báo cáo khi chưa chạy thực nghiệm

Nếu chỉ có quyền đọc tài liệu mà không có tài nguyên lab, nộp sơ đồ, thông số mẫu, phép tính và expected outcomes; các trường về metrics/IDs của hệ thật phải ghi **Not executed / Hypothetical**. Không tự tạo ảnh chụp giả mạo từ Console hoặc khai báo PASS khi chưa thực hiện.

## 23. Checklist Production: có thể phục hồi khi consumer lỗi và message hết hạn

### 23.1. Thiết kế trước sự cố

- [ ] Mỗi event có **stable application eventId**, eventType, schemaVersion, aggregateId/version và occurredAt.
- [ ] Producer quan trọng có transactional outbox hoặc cơ chế bảo đảm publication tương đương với business contract.
- [ ] Consumer có durable inbox/idempotency; ACK/commit sau business transaction.
- [ ] External payment/email APIs có provider idempotency key và plan reconcile ambiguous timeout.
- [ ] Có chính sách **broker retention riêng** và không nhầm với offset retention/visibility.
- [ ] Broker retention đủ phát hiện + sửa lỗi + drain backlog + safety margin.
- [ ] Với nhu cầu replay dài hơn giới hạn broker, có OSS/journal/snapshot+CDC archive và restore drills.
- [ ] Có data retention/legal hold/privacy deletion policy cho archive, DLQ, log và inbox.
- [ ] Có **FIFO/per-aggregate order** hoặc state version checks khi business yêu cầu.
- [ ] Group subscriptions/filters/version được kiểm soát; thay group không làm bỏ events không kiểm soát.
- [ ] RocketMQ 5.x DLQ retention được bật cho group quan trọng và dead-letter topic đã tạo đúng type.
- [ ] Kafka consumer manual/auto commit strategy được review, handler rebalance/inflight rõ.
- [ ] SMQ visibility timeout và ReceiptHandle lifecycle được kiểm thử với worker crash.
- [ ] EventBridge retry/DLQ/stream source offset được mô hình hóa theo connector, không gọi mọi event bus là archive.

### 23.2. Quan sát và ứng phó

- [ ] Có producer send errors, outbox pending age và broker/group delivery metrics.
- [ ] Theo dõi **lag count + oldest pending age + retention headroom**, không chỉ một dashboard tổng.
- [ ] Có alert consumer failures, retry count, DLQ ingress, source business completeness.
- [ ] Có approved escalation khi headroom nhỏ hơn recovery estimate.
- [ ] Có runbook inventory topic/group/partition/offset, time zone, SDK/version/Region.
- [ ] Recovery scopes khoanh đúng group/topic/partition/window, không reset tất cả mặc định.
- [ ] Kafka reset chỉ được chạy khi toàn bộ group members offline theo requirement.
- [ ] RocketMQ reset được thực hiện trong retention window, không coi latest là “fix data”.
- [ ] Không cố reset messages trong delayed/retry pending states hoặc logs đã bị cleanup.
- [ ] Có canary replay với application side effects disabled hoặc dedup được chứng minh.
- [ ] Có rate limiting, bounded inflight và bảo vệ RDS/OSS/FC khi catch up.
- [ ] Có audit operator, approval, before/after progress, data gap và correction outcome.
- [ ] Có quality gates business totals, aggregate version và duplicate suppression.

### 23.3. Quyền hạn và chi phí

- [ ] RAM/API quyền reset/retention/DLQ chỉ cấp theo least privilege và approval.
- [ ] Broker/private endpoints, TLS, credentials và OSS archive policies phù hợp security.
- [ ] Không chứa raw PII/secrets trong message keys, logs, DLQ triage hoặc replay manifest.
- [ ] Có ước lượng retained bytes, re-drive operations, retry amplification và downstream load.
- [ ] Có budget/cost alert cho recovery topics, groups, EventBridge streams, OSS journal và temporary workers.
- [ ] Tài nguyên recover/test được cleanup có kiểm soát, audit và data retention vẫn được bảo vệ.
- [ ] Có diễn tập định kỳ **consumer offline > TTL, DLQ poison, offset reset nhầm, source/archive backfill**.

## 24. Tài liệu Alibaba Cloud chính thức tham khảo

Các nguồn chính thức dưới đây được đối chiếu với sản phẩm năm **2026**. Thông số retention, API, message type, mode reset và chi phí thay đổi theo Region, instance edition, source connector và phiên bản. Khi thao tác thật phải xác minh console hiện tại, điều kiện SDK, hành động RAM và maintenance impact.

### 24.1. ApsaraMQ for RocketMQ 5.x

- [Message storage and cleanup](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/message-storage-and-cleanup) — broker retention theo thời gian, không phụ thuộc consumption state (03/2026).
- [Usage limits](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/usage-limits) — retention 24–720 giờ, quotas (2026).
- [Instance specifications](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/instance-specifications) — default retention, edition/instance capabilities (2026).
- [Consumer progress management](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-progress-management) — reset latest/time và hạn chế scheduled/retry states.
- [Manage consumer groups](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/manage-groups) — reset Console, latest skipping, client pause 2–3 phút (07/2026).
- [ResetConsumeOffset OpenAPI](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/api-rocketmq-2022-08-01-resetconsumeoffset) — group/topic time-based reset và RAM action (08/2026).
- [Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries) — Push/Simple retry policy và retry state machine (06/2026).
- [Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages) — retain policy, DLQ topic, new broker MessageId (2026).
- [Messages and timestamps](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/messages) — broker storage timestamp và retry metadata (2026).

### 24.2. ApsaraMQ for Kafka

- [Reset consumer offsets](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/reset-consumer-offsets) — stop group, timestamp/partition/latest reset (09/2026).
- [Manage consumer offsets](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/how-can-i-manage-consumer-offsets-in-the-console) — manual/auto offset commit và phục hồi (03/2026).
- [Modify message configurations](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/modify-message-configurations) — retention và rolling restart impact (09/2026).
- [Instance specifications and retention](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/instance-specification-configuration-and-management) — message và offset retention theo edition (2026).
- [Why expired messages are retained](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/why-is-an-expired-message-retained) — segment cleanup (03/2026).
- [Why expired consumer offsets remain](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/why-are-expired-consumer-offsets-retained) — active group và offset metadata lifecycle (08/2026).
- [Consumer lag display may be blank](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/why-is-the-accumulated-messages-value-of-a-group-0-or-empty) — offset chưa commit hoặc expired (03/2026).

### 24.3. Simple Message Queue (formerly MNS)

- [SMQ product limits](https://www.alibabacloud.com/help/en/mns/product-overview/limits) — retention của queue/topic, message size và quota (05/2026).
- [Extend SMQ message retention](https://www.alibabacloud.com/help/en/mns/support/how-do-i-extend-the-retention-period-of-a-message-in-mns) — default 4 ngày, queue MessageRetentionPeriod 60–604800 giây (06/2026).
- [Message visibility](https://www.alibabacloud.com/help/en/mns/developer-reference/visible-messages) — visible/invisible, receive/delete và redelivery (03/2026).
- [ChangeMessageVisibility](https://www.alibabacloud.com/help/en/mns/developer-reference/changemessagevisibility) — điều chỉnh processing lease.
- [Get started with queues](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-queues) — send, receive, delete.
- [Get started with topics](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-topics) — fan-out subscriptions, destinations.

### 24.4. EventBridge

- [What is EventBridge?](https://www.alibabacloud.com/help/en/eventbridge/product-overview/what-is-eventbridge) — bus, stream, EventHouse, replay concepts (2026).
- [Manage event streams](https://www.alibabacloud.com/help/en/eventbridge/user-guide/manage-event-streams) — source/filter/transform/sink, retry/DLQ (03/2026).
- [Use Simple Log Service as event source](https://www.alibabacloud.com/help/en/eventbridge/user-guide/log-service) — earliest/latest offset từ SLS (03/2026).
- [Event Tracking overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-query-overview) — query Receive/Filter/Deliver traces (08/2026).
- [Query events by ID/time](https://www.alibabacloud.com/help/en/eventbridge/user-guide/query-events) — event details và traces (2026).
- [EventBridge feature updates 2026](https://www.alibabacloud.com/help/en/eventbridge/product-overview/2026) — EventHouse và commercial availability.

**Kết luận:** Một hệ thống có khả năng khôi phục không chỉ “giữ message lâu hơn”. Nó cần biết **dữ liệu còn ở đâu, consumer đã commit gì, business side effects có thật sự đúng không**, và có cách điều tiết đọc lại từ broker hoặc nguồn bền vững mà không tạo trùng hay phá thứ tự. Chọn retention đủ cửa sổ phản ứng; bật và quản lý DLQ; chỉ reset offsets theo scope có phê duyệt; dùng outbox/inbox, archive, metrics và business reconciliation để biến **replay** thành **recovery có thể kiểm chứng**.






