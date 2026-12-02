# Nâng cấp tuần tự khi được hỗ trợ và điều kiện dừng triển khai

## 1. Tình huống: ba node vẫn online nhưng nâng cấp sai thứ tự có thể làm mất quorum

Một hệ thống bán hàng dùng RabbitMQ làm message broker cho `OrderCreated`, `PaymentCaptured` và `InventoryReserved`. Ba node `mq-1`, `mq-2`, `mq-3` chạy trong một cluster; một số queue là **quorum queue ba voting members**, ứng dụng Java/Spring AMQP dùng publisher confirms, manual/automatic consumer acknowledgement và retry/DLQ.

Đội vận hành chuẩn bị nâng cấp RabbitMQ. Kế hoạch sơ sài là “đổi image rồi lần lượt restart ba pod, mỗi pod chạy lại được là tiếp tục”. Tuy nhiên, sau khi `mq-3` khởi động lại, replica của `payments.q` chưa catch up, một node khác vừa có disk alarm, publisher confirm p99 tăng cao. Nếu ngay lập tức dừng `mq-2`, queue có thể thiếu majority và không xử lý được ghi.

**Rolling upgrade (nâng cấp tuần tự)** là quy trình nâng cấp **từng node một** khi đường nâng cấp, trạng thái cluster và kiểu queue cho phép. Nó **không đồng nghĩa zero-downtime tuyệt đối**, không bảo đảm mọi queue luôn sẵn sàng trong mọi lỗi, và không phải lý do để bỏ qua health checks giữa các bước.

Bài thuộc chương **Vận hành và nâng cấp** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Phạm vi module gồm messaging bất đồng bộ với exchange, queue, binding, routing, Java/Spring AMQP và thực hành publisher confirms, consumer ACK, retry, DLQ, quorum queues, bảo mật, giới hạn tải và vận hành cluster.

**Sau bài học, bạn sẽ có thể:**

1. Phân biệt rolling in-place upgrade với blue-green migration, full-stop maintenance và thay node.
2. Xác minh cặp phiên bản RabbitMQ/Erlang, feature flags, plugins, queue types và giới hạn mixed-version trước khi nâng cấp.
3. Tính được điều kiện majority/quorum trước và sau khi một node tạm offline.
4. Thiết kế runbook **mỗi lần chỉ một node**, có drain/stop/restart/rejoin/catch-up/GO gate.
5. Xác định điều kiện **HOLD** (tạm dừng), **STOP** (dừng rollout) và **ROLL FORWARD/RECOVERY** với các tín hiệu đo được.
6. Xử lý client reconnect, unknown publisher confirms, redeliveries, retries và idempotency khi node bị restart.
7. Kiểm chứng RTO/RPO, nghiệp vụ, bảo mật, monitoring và tính tương thích trước khi đóng change.

## 2. Rolling upgrade thực sự thay đổi những gì?

```mermaid
flowchart LR
    P["Publishers / Consumers"] --> LB["AMQP TCP Service / LB"]
    LB --> A["mq-1 vOld"]
    LB --> B["mq-2 vOld"]
    LB --> C["mq-3 vOld"]
    A --- B
    B --- C
    C --- A
    A --> Q["orders.q — 3 voting members"]
    B --> Q
    C --> Q
```

Một lượt nâng cấp khả thi có dạng:

```text
Trước:         mq-1=old, mq-2=old, mq-3=old
Lượt 1:        mq-1=new, mq-2=old, mq-3=old
  -> đợi rejoin, replica catch-up, quorum/alerts/client SLO ổn
Lượt 2:        mq-1=new, mq-2=new, mq-3=old
  -> đợi rejoin, replica catch-up, quorum/alerts/client SLO ổn
Lượt 3:        mq-1=new, mq-2=new, mq-3=new
  -> kiểm tra toàn cluster và ứng dụng
Sau cùng:      xét bật stable feature flags mới, theo tài liệu phiên bản
```

Khoảng thời gian có cả node cũ và mới gọi là **mixed-version window**. Chỉ tồn tại an toàn nếu RabbitMQ chính thức cho phép các phiên bản ấy coexist trong **cùng một cluster**; không thể suy từ việc image cũ và image mới tự khởi động thành công khi chạy độc lập.

### 2.1. Các loại thao tác thường bị nhầm

| Chiến lược | Bản chất | Ưu điểm | Điều kiện/rủi ro |
| --- | --- | --- | --- |
| **Rolling in-place** | Stop → upgrade → start **mỗi node**, tiếp tục sau khi health gate đạt. | Giữ nguyên cluster và hạ tầng chính, có thể duy trì dịch vụ khi đủ redundancy. | Version path hỗ trợ, majority, headroom, clients recover; có mixed-version window. |
| **Blue-green** | Dựng cluster mới, migrate topology/messages và chuyển clients theo kế hoạch. | Tách môi trường mới và cũ, có phương án chuyển ngược traffic rõ hơn. | Tốn hạ tầng, chuyển message/order, consistency, duplicate/idempotency và rủi ro cutover. |
| **Full-stop** | Dừng dịch vụ/cluster có kế hoạch rồi nâng cấp/khôi phục. | Thích hợp khi vận hành chấp nhận downtime hoặc môi trường đơn node. | Không làm cặp phiên bản **không hỗ trợ in-place** trở thành tương thích; downtime và phục hồi dữ liệu phải có kế hoạch. |
| **Grow-then-shrink** | Thêm node mới, di chuyển replica/leader rồi loại node cũ. | Có thể phù hợp thay **một** node cần decommission. | Cluster-wide upgrade có thể gây chuyển dữ liệu lớn và rủi ro replica identity; không mặc định chọn thay rolling. |

**Nguyên tắc:** không có một lệnh CLI đơn lẻ tự biến mọi nâng cấp RabbitMQ thành rolling upgrade an toàn. **Chọn chiến lược sau khi kiểm tra version support matrix, release notes, Erlang runtime và trạng thái cluster thực tế.**

### 2.2. Nếu chỉ có một node?

Với RabbitMQ **single-node**, không có node còn lại phục vụ trong lúc dừng tiến trình. Nâng cấp từng node lúc này thực chất có một **maintenance window với downtime**. Nếu không chấp nhận downtime, phải thiết kế kiến trúc khác (replicas/cluster, blue-green hay chuyển tải) và kiểm chứng semantics dữ liệu. Không viết “rolling” vào kế hoạch rồi tuyên bố không gián đoạn.

## 3. Gate số 0: cặp phiên bản phải có đường rolling upgrade được hỗ trợ

Trước khi quyết định số node dừng cùng lúc, hãy lập **version compatibility sheet**:

| Mục cần xác minh | Ghi nhận | Điều kiện GO |
| --- | --- | --- |
| RabbitMQ hiện tại | Version đầy đủ, release series, package/container digest. | Xác định chính xác, không chỉ “đang chạy 4.x”. |
| RabbitMQ mục tiêu | Version đích/digest đã kiểm thử, release notes liên quan. | Có trong **version upgradability matrix** của tài liệu RabbitMQ cho cặp source/target. |
| Erlang/OTP | Version đang chạy và phiên bản cài trong image/package mới. | Được hỗ trợ bởi **cả các giai đoạn tương ứng** và phù hợp target RabbitMQ. |
| Plugins | Plugins đi kèm và community/custom plugins. | Tất cả plugins cần thiết có bản tương thích, startup và hành vi đã test. |
| Feature flags | Stable flags hiện hành, flags bắt buộc trước upgrade. | Trạng thái đáp ứng đúng điều kiện của cặp version; không enable flags mới giữa mixed-version window. |
| Metadata store | Mnesia/Khepri theo release và deployment đang dùng. | Không vướng incompatibility/migration restrictions của version đích. |
| Queue types | Classic/quorum/streams, phiên bản client/protocol. | Không dùng các tính năng bị gỡ bỏ hoặc chuyển semantics bất ngờ. |
| Operator/chart | RabbitMQ Cluster Operator/Helm chart/StatefulSet, hooks. | Hỗ trợ target version và có safe-stop/readiness logic được thử nghiệm. |

### 3.1. Không suy luận “cứ tăng một minor là hợp lệ”

Các dòng RabbitMQ hiện đại có **bảng đường nâng cấp cụ thể**. Patch upgrades thường có đường đi trong cùng release series, nhưng **việc bỏ qua một release series chỉ được phép nếu upgradability matrix ghi rõ**.

Ví dụ **minh họa theo tài liệu RabbitMQ 4.3**: khi đang ở `4.2.x` có đường nâng lên `4.3.x`, trong khi một triển khai cũ hơn có thể cần các release trung gian. Không áp một ví dụ cũ cho mọi thời điểm: trước change phải tra đúng bảng hiện hành ở `https://www.rabbitmq.com/docs/upgrade` và bản tài liệu tương ứng với target release.

Đặc biệt, từng có ràng buộc riêng cho **RabbitMQ 3.13 bật experimental Khepri** khi đi lên các bản 4.x. Vì vậy cần ghi nhận **metadata store và feature flags**, không chỉ số phiên bản.

### 3.2. Kiểm tra version tại node

Các lệnh **chỉ đọc** chạy trong máy/container được ủy quyền:

```bash
rabbitmq-diagnostics status
rabbitmqctl cluster_status
rabbitmqctl list_feature_flags
```

Tìm RabbitMQ version, Erlang/OTP, nodes đang running, cluster membership, resource alarms và feature flags. Trên Kubernetes, còn phải kiểm tra image digest và bản ứng dụng thực tế bên trong các pod, không chỉ giá trị mong muốn trong YAML.

### 3.3. Feature flags: xử lý hai thời điểm khác nhau

1. **Trước nâng cấp:** những **stable flags được yêu cầu bởi đường nâng cấp** phải được bật và cluster phải có trạng thái nhất quán; kiểm tra `rabbitmqctl list_feature_flags` và tài liệu version.
2. **Trong mixed-version window:** **không** tự bật những feature flags mới chỉ được node bản mới hỗ trợ, vì node cũ có thể không join/rejoin được.
3. **Sau khi toàn bộ nodes chạy bản mới và healthy:** xét bật **stable flags mới** theo tài liệu và change approval, ví dụ `rabbitmqctl enable_feature_flag all` ở phiên bản có hỗ trợ. Việc bật có thể **không hoàn tác được** và không bảo đảm downgrade.

```bash
# Read-only preflight:
rabbitmqctl list_feature_flags

# THAO TÁC THAY ĐỔI CÓ THỂ KHÔNG HOÀN TÁC:
# Chỉ thực hiện ở đúng giai đoạn, sau approval và kiểm tra version.
# rabbitmqctl enable_feature_flag all
```

**Không bật feature flags “all” giữa chừng** chỉ để sửa một node mới không join được. Nếu đã bật một flag mà node cũ không hỗ trợ, không được giả định có lệnh tắt nó. Đây có thể là điểm **không thể rollback bằng package downgrade**.

### 3.4. Downgrade không phải rollback mặc định

Theo hướng dẫn RabbitMQ, **downgrades không được bảo đảm hỗ trợ chính thức**; metadata format, feature flags và data layout có thể đã thay đổi. Kế hoạch rollback không được viết đơn giản “đổi image về bản cũ” rồi dùng lại data directory.

Thay vào đó phải chọn trước: **pause rollout + giữ cluster mixed-version nếu đường đó cho phép**, khắc phục bản mới để tiếp tục (**forward recovery**) hoặc **blue-green** có môi trường cũ được giữ và kế hoạch đồng bộ/cutover dữ liệu. Mọi phương án phải được kiểm thử, không suy diễn từ khái niệm rollback của ứng dụng stateless.

## 4. Gate số 1: đủ quorum và redundancy cho từng queue quan trọng

Quorum queue dựa trên replicated log và majority. Khi một voting member bị dừng, tính khả dụng phụ thuộc **thành viên voting của queue ấy**, không chỉ số broker nodes còn trả TCP.

\[
\text{majority}(N)=\left\lfloor \frac{N}{2}\right\rfloor+1
\]

| Voting members | Majority | Chịu được số member không khả dụng tối đa khi còn kết nối | Hệ quả khi nâng cấp |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | Dừng member là dừng availability queue đó. |
| 2 | 2 | 0 | Dừng một member sẽ thiếu majority; không thích hợp kỳ vọng bảo trì node không gián đoạn. |
| 3 | 2 | 1 | Có thể dừng **một** member nếu hai member còn lại healthy và kết nối. |
| 4 | 3 | 1 | Không chịu được hai thành viên lỗi cùng lúc. |
| 5 | 3 | 2 | Có headroom chịu hai lỗi member nhưng phải tính vị trí/health thực. |

**Bẫy phổ biến:** cluster có 5 broker nodes, nhưng `payments.q` chỉ có ba voting members `mq-1`, `mq-2`, `mq-3`. Việc `mq-4`/`mq-5` vẫn chạy **không** làm queue tự có 5 replicas.

### 4.1. “Đủ majority” chưa chắc “đủ dự phòng cho bước tiếp theo”

Giả sử queue có N=3:

```text
Ban đầu:  A online, B online, C online   = 3/3, majority=2
Dừng C:   A online, B online, C offline  = 2/3, vẫn đủ majority
Khởi C:   A online, B online, C đang catch-up = có thể chưa đủ healthy 3/3
Dừng B ngay: A online, B offline, C chưa bắt kịp
  => rủi ro queue không commit được, failover khó hoặc backlog tăng.
```

Vì thế: sau khi C trở lại, phải xác minh **C đã đồng bộ và phục vụ đúng** trước khi cho phép dừng B. Một lệnh `rabbitmq-diagnostics ping` trả thành công cho C không chứng minh queue member của C đã catch up.

### 4.2. Kiểm tra queue-specific

```bash
rabbitmqctl cluster_status
rabbitmqctl list_queues -p orders \
  name type messages_ready messages_unacknowledged consumers

# Kiểm tra CLI đúng version trước khi dùng:
rabbitmq-queues help quorum_status
# Nếu subcommand được hỗ trợ:
rabbitmq-queues quorum_status -p orders payments.q
```

Không chỉ nhìn `cluster_status` mà bỏ qua leader, online members, stream replicas hoặc replica synchronization. Đối với streams, replica/leader và lưu trữ theo kiểu stream có semantics riêng, cần kiểm tra theo tooling/version hỗ trợ.

### 4.3. Lệnh kiểm tra an toàn trước khi stop node

Một số bản RabbitMQ và workflow của **RabbitMQ Cluster Operator** dùng:

```bash
# Chỉ quan sát hướng dẫn trước:
rabbitmq-upgrade help await_online_quorum_plus_one

# PreStop gate trong môi trường được hỗ trợ; không thay thế mọi health checks:
# rabbitmq-upgrade await_online_quorum_plus_one
```

Tên lệnh này đề cập điều kiện “online quorum plus one” cho các queues liên quan trước khi node được dừng; nó không tự xác minh tất cả business SLO, storage, streams, external integrations hay thành công của lần nâng cấp. Khi không có binary/subcommand tương ứng, **không tự đoán tên lệnh khác**; dùng tooling/operator đã được version hỗ trợ.

## 5. Gate số 2: có đủ capacity khi mất tạm một node

Khi một node rời cluster, các connections có thể nối lại tới nodes khác; queue leaders có thể chuyển, replication/consumer traffic tăng và backlog tích lũy. Rolling upgrade an toàn phải chịu được tải trong cấu hình **N-1 broker nodes đang phục vụ**.

| Nguồn áp lực | Điều cần đo trước | Vì sao ảnh hưởng bước tiếp |
| --- | --- | --- |
| CPU/GC | P95 CPU, GC pause, scheduler/load. | Node còn lại phải tiếp nhận thêm connections/leadership. |
| Memory / file descriptors | Headroom, memory alarm, FD/socket count. | Reconnect storm gây thêm channels, connections. |
| Disk free / IOPS / latency | Disk alarm margin, oldest backlog, write/flush p99. | Replication và catch-up tăng I/O, ảnh hưởng publisher confirm. |
| Inter-node network | RTT, packet loss, bandwidth, partition. | Quorum consensus và replica catch-up phụ thuộc network. |
| Connections/channels | Số kết nối từng node, LB target distribution. | Đột biến reconnect gây tải khi stop/drain. |
| Quorum/stream members | Online members, lag/catch-up status. | Member chưa đồng bộ có thể làm mất headroom cho node tiếp theo. |
| Application throughput | Published/confirmed/s, consumed/committed/s, error rate. | Tải nghiệp vụ vẫn phải tiến triển khi một node offline. |
| Backlog/freshness | Ready/unacked, oldest event age, DLQ trend. | “Broker chạy” nhưng event đang trễ hơn SLA. |

Ví dụ tính tải đơn giản (giả định phân bố tương đối đều): cluster 3 nodes xử lý `9.000 publish/s`, tức bình quân `3.000/s` trên mỗi node. Khi một node mất, hai nodes còn lại có thể phải phục vụ tổng `9.000/s`, tương đương `4.500/s` mỗi node **nếu tải phân bố đều**. Thực tế queue leader placement và per-node I/O có thể rất lệch nên phép tính chỉ là **ước tính định hướng**, không thay load test N-1.

**Điều kiện HOLD:** nếu node còn lại đã sát disk alarm/CPU saturation, đang có partition hoặc replica catch-up quá lâu, **đừng bắt đầu lượt tiếp theo** dù node vừa nâng cấp đã ping thành công.

## 6. Preflight: bảng quyết định GO / HOLD / STOP trước khi thay đổi node đầu tiên

Một change ticket thực tế nên có **đủ ba nhóm tín hiệu**: tính tương thích, mức an toàn hiện tại và kế hoạch hồi phục. Mục tiêu là có **quyền nói “không nâng cấp”** dựa trên bằng chứng, ngay cả khi lịch bảo trì đã được đặt.

| Điều kiện | GO — cho phép bắt đầu | HOLD — chưa đủ thông tin hoặc chưa đạt | STOP — không tiếp tục theo rolling |
| --- | --- | --- | --- |
| Version path | Source → target xuất hiện trong support matrix, release notes đã review. | Chưa chắc cặp phiên bản/Erlang/plugin tương thích. | Matrix nói không hỗ trợ coexist/migration có ràng buộc không đáp ứng. |
| Feature flags | Stable flags yêu cầu trước upgrade đã bật, cluster nhất quán. | Flags chưa được rà soát hoặc chưa hoàn tất enabling theo kế hoạch. | Node mới không thể join do flag incompatibility; không tự bật/tắt giữa lượt. |
| Cluster | Running nodes đủ, không partitions, không disk/memory alarms. | Có cảnh báo chưa được giải thích, node đang catch-up. | Mất majority của queue quan trọng, đang có partition nghiêm trọng. |
| Replica placement | Mỗi queue/stream quan trọng còn availability khi một node tạm offline. | Chưa kiểm kê membership hoặc một replica đang lag. | Dừng node dự kiến sẽ làm mất quorum theo topology thật. |
| N-1 capacity | Test/tính toán cho thấy còn headroom CPU/IO/network/FD/disk. | N-1 chưa được thử, tải cao bất thường, storage margin thấp. | Alarm, quá tải hoặc confirm/consumer SLIs đã vượt ngưỡng dừng. |
| Client recovery | App Java/Spring nối lại được, idempotency/outbox đã thử. | Client connection list, publisher confirm windows chưa được xác minh. | Restart một node làm ứng dụng mất message/side effect sai theo thử nghiệm. |
| Recovery | Có bản snapshot/backup phù hợp, runbook forward recovery/blue-green. | Chưa thử restore hoặc kế hoạch đối soát. | Không có cách xử lý dữ liệu nếu node nâng cấp lỗi hoặc metadata không tương thích. |
| Observability | Metrics, logs, queue status, synthetic test sẵn sàng. | Dashboard im lặng/metrics trễ, chưa có baseline. | Không thể biết sản xuất còn phục vụ đúng hay không. |

### 6.1. Mẫu ngưỡng có thể đo (chỉ là ví dụ)

**Không** dùng những ngưỡng sau làm mặc định RabbitMQ. Chúng là mẫu để đội SRE thay bằng SLO, baseline và capacity thực tế trước change:

| SLI | Baseline ví dụ | GO/HOLD đề xuất trong lab | STOP ví dụ cần điều tra |
| --- | --- | --- | --- |
| Publisher valid confirm success | `≥99,99%` trong cửa sổ đo. | Không giảm có ý nghĩa so baseline. | Confirm unknown/NACK/returned tăng ngoài error budget. |
| Confirm p99 | `45 ms` dưới offered load chuẩn. | ≤ ngưỡng SLO đã phê duyệt. | Vượt `100 ms` liên tục `5 phút` sau reconnect, không hồi phục. |
| Oldest pending business event | `<30 s`. | Không vượt freshness SLO. | Vượt `120 s` và backlog tiếp tục tăng. |
| DLQ new messages/s | Gần 0 ở nhóm sự kiện thử. | Không có spike bất thường. | DLQ tăng theo rollout hoặc schema mismatch. |
| Quorum queue replica health | Đủ online members và không catch-up tồn đọng. | Có đủ redundancy cho lần stop kế tiếp. | Member không bắt kịp hoặc mất majority. |
| Broker alarms/partitions | 0. | 0. | Có disk/memory alarm mới hoặc partition. |
| Client reconnection | Spike ngắn rồi giảm. | Tất cả ứng dụng cần thiết hồi phục theo RTO. | Reconnect storm kéo dài / client không chuyển backend. |

**Cửa sổ đo** phải đủ dài để phân biệt dao động nhỏ với sự cố nhưng đủ ngắn để dừng trước khi vượt giới hạn lưu trữ/RTO. Quyết định có thể có nhiều mức: ngay lập tức STOP nếu thiếu quorum, còn p99 tăng nhẹ trong 10 giây có thể HOLD để quan sát. Phải ghi rõ **ai có quyền ra quyết định** trước giờ chạy.

### 6.2. Không được chỉ nhìn `cluster_status`

Một cluster có ba running nodes vẫn có thể gặp:

- Một quorum queue thiếu online voting member hoặc queue leader đang phục hồi.
- Stream replica lag, không đủ headroom cho lượt nâng cấp tiếp.
- RabbitMQ Management API healthy nhưng consumers đang không ACK do DB lỗi.
- Có tính năng/cấu hình của plugin bị thay đổi khiến Spring AMQP publish trả confirm/return khác mong đợi.
- App đã reconnect thành công nhưng phát lại cùng event làm duplicate side effects.

Vì vậy **bằng chứng GO** phải bao gồm cả node/queue/application và business SLIs.

## 7. Trình tự chuẩn cho mỗi node: drain → stop → upgrade → start → verify

Một lượt nâng cấp mẫu, **chỉ khi đường version đã được duyệt**:

```mermaid
flowchart TD
    A["Preflight version + cluster + queue + N-1"] --> B{"GO?"}
    B -->|Không| X["HOLD / STOP: không thay đổi node"]
    B -->|Có| C["Chọn 1 node, kiểm tra replica placement"]
    C --> D["Drain/maintenance theo version/operator"]
    D --> E["Stop đúng node, không xóa volume/identity"]
    E --> F["Cập nhật RabbitMQ/Erlang/plugins tương thích"]
    F --> G["Start và rejoin mixed-version cluster"]
    G --> H["Queue/stream replica catch-up và health tests"]
    H --> I{"GO gate cho node tiếp theo?"}
    I -->|Không| J["HOLD, điều tra, không stop node khác"]
    I -->|Có| K["Lượt node tiếp theo hoặc hoàn tất cluster"]
```

### Bước 1 — Chọn node canary, không chọn ngẫu nhiên

Chọn một node mà việc tạm dừng **không làm bất kỳ queue quan trọng nào mất majority**. Kiểm kê queue leaders, streams, online replicas và phân bổ client connections. Cân nhắc chọn node ít tải hơn, nhưng **không** chỉ nhìn CPU: một node ít connections vẫn có thể giữ leader/member quan trọng.

Trước thao tác phải lưu:

```text
Change ID / operator / time window:
Source RabbitMQ/Erlang version:
Target RabbitMQ/Erlang version, image/package digest:
Selected node / nodename / host / persistent volume:
Critical queue/stream leader + voting members:
Cluster partitions/alarms:
Baseline publisher confirm / consumer throughput / DLQ / backlog:
Recovery option, incident lead, abort contact:
```

### Bước 2 — Drain traffic bằng công cụ được phiên bản hỗ trợ

RabbitMQ có **maintenance mode** và các lệnh hỗ trợ nâng cấp như `rabbitmq-upgrade` trong những phiên bản phù hợp. Drain có thể ngừng nhận kết nối mới, đóng client connections và chuyển một số trách nhiệm/leadership khi an toàn. **Phạm vi chính xác phụ thuộc phiên bản, kiểu queue và operator.**

```bash
# Trên đúng broker, trước khi làm gì:
rabbitmq-upgrade --help
rabbitmq-upgrade help drain
rabbitmq-upgrade help revive
```

**Không dùng** một câu lệnh mẫu để bật maintenance trên production khi chưa review bản RabbitMQ/Operator; trong môi trường Kubernetes Operator, thay đổi thủ công có thể bị reconcile ngược. Với LB, loại node khỏi danh sách nhận **new connections** chưa chắc đã kết thúc long-lived AMQP connections. Chọn cơ chế drain phù hợp và kiểm tra clients thực sự reconnect.

### Bước 3 — Dừng đúng một node

Stop node bằng **cơ chế service/packaging được triển khai chính thức**: systemd/service manager, container orchestration hoặc RabbitMQ Cluster Operator. Không dùng lệnh xóa dữ liệu/cluster membership để mô phỏng stop.

- **Không** chạy `rabbitmqctl reset`, `force_reset` hay `forget_cluster_node` như thao tác nâng cấp chuẩn.
- **Không** xóa PVC/data directory, đổi `RABBITMQ_NODENAME` hoặc Erlang cookie trong lượt nâng cấp.
- **Không** dừng node thứ hai trước khi node đầu tiên đã rejoin và dữ liệu/replicas bắt kịp theo gate.

Với queue N=3 có một member trên node đang dừng, các member còn lại cần majority 2/3; nếu một trong hai member ấy cũng lỗi, availability có thể mất. Vì vậy **giám sát ngay trong lúc một node offline** và có ngưỡng STOP riêng.

### Bước 4 — Thay phần mềm, không thay identity vô ý

- Cài RabbitMQ target và Erlang version đã được xác nhận tương thích.
- Với plugins ngoài distribution, cài bản tương thích; tránh tự copy binary plugin cũ sang broker mới.
- Bảo toàn persistent data, đúng permissions/owner của volume, nodename, Erlang cookie và hostname resolution.
- So sánh `rabbitmq.conf`, environment/secret mounts, TLS certificates, listeners, feature flag state với kế hoạch.
- Trong Kubernetes, kiểm tra image digest/operator version, StatefulSet update strategy, PVC mounting và các hooks.

**Không coi “pod Running” là RabbitMQ đã phục hồi.** Liveness/readiness pod, RabbitMQ application, Erlang peer membership, queue/stream members và business result là các tầng khác nhau.

### Bước 5 — Start và chờ rejoin

Các kiểm tra chủ yếu **chỉ đọc**:

```bash
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics listeners
rabbitmq-diagnostics -q check_local_alarms
rabbitmqctl cluster_status
rabbitmqctl list_feature_flags
```

Kiểm tra nodename target được liệt kê là **running**, không có partition, resource alarms, lỗi plugin/metadata/feature flags và TLS/listener đã khôi phục. Nếu node không rejoin, **HOLD ngay**; đừng sửa bằng cách `reset` hay bật flags mới bừa bãi.

### Bước 6 — Đợi queue/stream members catch up

Node mới join cluster rồi vẫn có thể cần thời gian để sync metadata và replicas. Kiểm tra:

- Các queue/stream leaders và online voting members trở lại mức dự phòng yêu cầu.
- Không còn các catch-up operations ảnh hưởng khả năng stop node kế tiếp.
- Replication/network/storage IO không vượt safe budget.
- Publisher confirm latency và consumer throughput quay về baseline/SLO.
- Ready/unacked backlog đang ổn định hoặc giảm, oldest event age không vượt SLO.

**Lưu ý:** không lấy việc “thấy đủ số nodes trong `cluster_status`” làm bằng chứng các queue đã an toàn trước lần restart tiếp theo.

### Bước 7 — Đưa node trở lại nhận client connections

Khi node và queue healthy, thực hiện **revive/return-to-LB** theo runbook/version. Xác minh:

- New AMQP connections có thể tới đúng endpoint với TLS/hostname verification và account/vhost.
- Clients Java/Spring AMQP phục hồi, listener consumers đăng ký lại và publishers tiếp tục confirms.
- Không còn reconnect storm hoặc queue leader thrashing.
- App không duplicate business side effects khi redeliveries/retries sau restart.

Mỗi lượt chỉ được đánh dấu **GO for next node** sau khi các bước 5–7 đạt đủ điều kiện và được ghi lại vào change record.

## 8. Bằng chứng kỹ thuật tối thiểu sau từng node

| Cấp | Kiểm tra | Kết quả phải ghi |
| --- | --- | --- |
| Runtime | `rabbitmq-diagnostics ping` / `check_running` | Node có phản hồi, app đang chạy. |
| Listeners | `rabbitmq-diagnostics listeners` | AMQP/AMQPS/Management endpoints đúng, không lộ port mới. |
| Cluster | `rabbitmqctl cluster_status` | Node target running, không partitions, nodes còn lại khỏe. |
| Feature flags | `rabbitmqctl list_feature_flags` | Không xuất hiện flag incompatibility. |
| Queue/stream | `rabbitmq-queues`/Management API/stream tools phiên bản hỗ trợ | Majority, leaders/replicas và catch-up đạt mức dự phòng. |
| Resources | Alarm checks, disk/CPU/memory/network metrics | Không có alarm và đủ N-1 headroom. |
| Publisher | Correlated confirms, returns, pending age và p99 | Valid ACK rate/SLO, unknown/NACK không spike. |
| Consumer | Ready/unacked, committed/s, redelivery/DLQ | Business processing đang tiến triển; không duplicate side effects. |
| Business | Synthetic event, outbox/processed-event ledger | Event test đã đến đúng queue và được commit ở đích. |

### 8.1. Mẫu canary kiểm tra event sau rejoin

Ví dụ một sự kiện test có `eventId=upgrade-check-2026-001` được publish vào một **vhost/queue synthetic an toàn** rồi chờ consumer ghi kết quả nghiệp vụ. Trong Java/Spring AMQP:

```text
Publisher:
  eventId = "upgrade-check-2026-001"
  correlationId = "maintenance-window-42"
  publish attempt ID = distinct UUID
  mandatory = true, publisher confirms = correlated

Consumer:
  nhận eventId, xử lý trong transaction
  deduplicate bằng (consumer, eventId)
  ACK sau processing/commit theo contract

Validation:
  confirm ACK + no returned
  processed-event ledger có eventId đúng một lần
  latency end-to-end trong SLO
  không tăng terminal DLQ
```

**Không dùng canary event làm phát sinh thanh toán/hủy đơn thật**. Trong production cần topology synthetic hoặc quy trình có kiểm soát để đo end-to-end mà không tạo side effect thực.

## 9. Điều kiện dừng triển khai: phân biệt HOLD, STOP và RECOVERY

Trong incident, “dừng rollout” phải được hiểu chính xác: **không stop thêm nodes, không enable features mới, không xóa dữ liệu**, nhưng tiếp tục các hoạt động an toàn nhằm khôi phục dịch vụ đã ảnh hưởng.

### 9.1. Ba trạng thái quyết định

| Quyết định | Ý nghĩa | Hành động tiếp theo |
| --- | --- | --- |
| **GO** | Tất cả hard gates đạt, SLIs đúng ngưỡng và còn đủ redundancy để dừng node kế tiếp. | Ghi bằng chứng, người duyệt, tiếp tục đúng **một** node. |
| **HOLD** | Có chỉ số/điều kiện chưa đạt hoặc chưa rõ nguyên nhân, nhưng chưa có sự cố nghiêm trọng. | Không thay node tiếp; tăng quan sát, đợi catch-up/khắc phục nguyên nhân, đặt deadline xem xét. |
| **STOP / ABORT ROLLOUT** | Có điều kiện ảnh hưởng availability, an toàn dữ liệu, support compatibility hoặc SLO nghiêm trọng. | Dừng các bước nâng cấp, kích hoạt incident/change rollback/forward recovery theo phương án được phê duyệt. |

### 9.2. Hard STOP không được thay bằng “theo dõi thêm”

Các dấu hiệu này thường là **hard STOP** cho rolling deployment:

1. **Không có đường rolling upgrade hỗ trợ:** phát hiện target version/Erlang/plugin/metadata store không thể coexist; chưa được phép mixed-version.
2. **Node mới không rejoin cluster**, báo lỗi feature flags, metadata schema, nodename/cookie hoặc plugin incompatible.
3. **Mất majority** của quorum queue quan trọng hoặc dừng node tiếp theo chắc chắn làm mất majority.
4. **Network partition** hoặc inter-node connectivity mất ổn định; leader elections lặp lại.
5. **Disk/memory alarm** mới, storage free margin dưới ngưỡng an toàn, queue/stream data không phục vụ.
6. **Publisher confirmed outcomes suy giảm nghiêm trọng:** unknown/NACK tăng, valid confirms không đáp ứng error budget.
7. **Business event loss/duplicate side effect không chấp nhận được**, DLQ tăng vọt hoặc xử lý sai schema.
8. **Không có telemetry đáng tin cậy** khi đang trải mixed-version/maintaining availability và không thể xác minh trạng thái.
9. **Security regression:** TLS/listener/permissions/secret bị thay đổi làm lộ endpoint hoặc client auth fail trên diện rộng.
10. **Thời gian phục hồi vượt RTO hoặc deadline maintenance**, backlog/freshness vượt business SLO mà không có cách giảm tải.

Không có nghĩa phải tắt toàn bộ cluster ngay khi thấy STOP. Thường đúng nhất là **giữ các nodes còn lại tiếp tục phục vụ**, cô lập lượt nâng cấp đang lỗi và xử lý theo playbook. “STOP deployment” khác hoàn toàn “STOP RabbitMQ”.

### 9.3. Soft HOLD cần timebox

Ví dụ sau khi nâng cấp `mq-3`:

- Node đã rejoin, nhưng stream replica còn catch-up với lag giảm dần.
- P99 publisher confirm tăng 20% trong một phút rồi dần phục hồi, vẫn dưới SLO.
- Oldest event age tăng nhưng vẫn trong business budget.
- Có một số connection reestablish/consumer redelivery nhưng idempotency hoạt động đúng.

Trong trường hợp đó, **HOLD** để theo dõi một cửa sổ đã quy định; không nâng cấp node tiếp theo cho tới khi replica redundancy trở lại và SLI không xấu thêm. Nếu lag không giảm hoặc vượt deadline, **nâng mức thành STOP** và mở incident.

### 9.4. Mẫu decision record

```text
Window: 2026-11-28T08:00Z... (ví dụ)
Change ID: RMQ-UPG-LAB-42
Node vừa nâng cấp: mq-3
Old -> new RabbitMQ/Erlang: <ghi thực tế>
Rolling compatibility: VERIFIED / NOT_VERIFIED
Node rejoin: YES / NO
Queue majority (critical queues): HEALTHY / DEGRADED / LOST
Replica catch-up: DONE / IN_PROGRESS / STALLED
Disk/memory/partition alerts: NONE / PRESENT
Confirmed publish rate + p99: <giá trị đo>
Oldest event age / DLQ change: <giá trị đo>
Synthetic business flow: PASS / FAIL / NOT_RUN
Decision: GO / HOLD / STOP
Decider / timestamp / next checkpoint / reason:
```

Không viết “node Up” thay cho cả bộ evidence. Record phải cho phép người trực ca sau hiểu **tại sao** có quyền nâng cấp node kế tiếp hoặc phải dừng.

## 10. Khi một node nâng cấp thất bại: khôi phục mà không phá dữ liệu

### 10.1. Node mới không start hoặc không rejoin

Sơ đồ điều tra:

```mermaid
flowchart TD
    A["Node mới không rejoin"] --> B["STOP rollout, không stop nodes còn lại"]
    B --> C{"Có majority cho queues quan trọng?"}
    C -->|Không| D["Incident: bảo toàn bản sao, phục hồi network/node theo playbook"]
    C -->|Có| E["Giữ cluster phục vụ ở trạng thái hiện tại"]
    E --> F["Thu thập logs, version, Erlang, flags, nodename, cookie, plugins"]
    F --> G{"Có fix tương thích được hỗ trợ?"}
    G -->|Có| H["Forward repair trên node lỗi, start lại, verify rejoin"]
    G -->|Không| I["Mở phương án recovery/migration đã phê duyệt"]
```

Các kiểm tra không phá dữ liệu:

```bash
rabbitmq-diagnostics status
rabbitmqctl cluster_status
rabbitmqctl list_feature_flags

# Chạy trên đúng host/pod và phiên bản tool; xem application logs theo môi trường.
```

Đối chiếu release notes, Erlang requirement, plugin startup logs, certificates, hostname resolution, `RABBITMQ_NODENAME` và Erlang cookie. **Không chạy `rabbitmqctl reset` / `force_reset` hoặc xóa PVC** chỉ để khiến process “sạch” vì chúng có thể phá khả năng phục hồi state/replica.

### 10.2. Quorum queue mất majority

Đây là sự cố **dữ liệu/availability**, không chỉ readiness. Ưu tiên:

1. Dừng nâng cấp thêm nodes.
2. Giữ nguyên các data volumes của voting members, kể cả member đang offline.
3. Xác định queue nào thiếu majority, online members nào còn khả dụng và có partition/disk lỗi không.
4. Khôi phục **thành viên cũ hoặc đường mạng** bằng quy trình an toàn để lấy lại majority.
5. Không cố “force promote” một minority replica nếu chưa đánh giá consistency/data loss và chưa theo playbook chính thức.
6. Sau khi quorum hồi phục, đo confirmed publishes, queue leader, consumers và reconciliation.

Một node thêm mới vào cluster chưa chắc là voting member của queue thiếu quorum. Không chỉ tăng số broker pods để sửa sự cố majority.

### 10.3. Có thể downgrade bằng đổi image không?

**Không mặc định.** RabbitMQ không cam kết hỗ trợ downgrade data/metadata state. Khi package mới đã khởi động, feature flags hoặc storage/metadata migrations có thể khiến binary cũ không đọc/join an toàn.

Phương án khả thi phải được **chọn và thử trước change**, ví dụ:

- Khắc phục vấn đề cấu hình/plugin ở bản mới rồi tiếp tục rolling (**forward recovery**).
- Dừng rollout và vận hành tạm mixed-version cluster **chỉ trong giới hạn support của cặp version**.
- Blue-green: cutover trở lại cluster cũ nếu dữ liệu/traffic đã được đồng bộ theo contract và không tạo split-brain.
- Restore từ **backup/snapshot được version hỗ trợ** theo RPO/RTO (có thể mất dữ liệu sau snapshot, cần replay/outbox).

**Không lấy image rollback của Deployment stateless làm kế hoạch rollback RabbitMQ stateful.**

### 10.4. Blue-green là migration, không phải DNS đổi một dòng

Khi rolling không hỗ trợ hoặc rủi ro quá lớn, blue-green có thể sử dụng hai cluster độc lập:

```text
Old cluster A (source of truth trước migration)
  | exports definitions/creates target topology
  | replication/forwarding theo Shovel/Federation/application bridge
  v
New cluster B (target version)

Switch consumers/publishers theo một kế hoạch có gate và đối soát
Giữ A trong thời gian rollback window theo policy
```

Cần thiết kế **event ordering, exactly-once illusion, at-least-once duplicates, idempotency, cutover routing, backlog catch-up, topology/permissions và end-to-end business state**. Definitions export **không chứa toàn bộ message data**. Chỉ đổi DNS cho tất cả Java clients từ A sang B không làm các queues ở B tự có dữ liệu của A.

## 11. Spring AMQP/Java Client chịu được việc node được dừng thế nào?

Rolling upgrade khiến clients đang giữ TCP connection tới node bị dừng **mất kết nối và phải phục hồi**. Đây là sự kiện bình thường trong một kế hoạch rolling nhưng không có nghĩa không có tác động:

- Connection/channel cũ đóng; publisher future confirms còn pending có thể chuyển thành **unknown outcome**.
- Consumer đã nhận message chưa ACK có thể bị broker redeliver sau khi connection đóng và queue phục vụ trở lại.
- Auto topology recovery của client/connection factory có thể khôi phục consumers/bindings được app khai báo, nhưng không thay thế topology provisioning owner.
- Long-running listener có side effects ngoài DB transaction vẫn cần idempotency để xử lý redelivery.
- In-flight RPC request có thể timeout; response đến muộn cần correlation ID/pending map cleanup.

### 11.1. Spring Boot cấu hình một endpoint LB ổn định

```yaml
# Ví dụ Spring Boot 3.x/Spring AMQP; cần AMQPS listener + trust CA thực.
spring:
  rabbitmq:
    host: orders-mq.internal.example
    port: 5671
    virtual-host: orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    connection-timeout: 10s
    requested-heartbeat: 30s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        prefetch: 50
        acknowledge-mode: auto
```

Địa chỉ `orders-mq.internal.example` là **AMQP client-facing endpoint**, không phải `rabbit@mq-1`. LB cần health/drain policy phù hợp; AMQPS phải có cert SAN hợp lệ với hostname client và trust chain. Secrets chỉ được lấy từ secret manager/env injection.

Nếu client sử dụng danh sách node addresses, cần đảm bảo tất cả addresses thuộc **cùng cluster và vhost/topology**:

```yaml
spring:
  rabbitmq:
    addresses: "mq-1.internal.example:5671,mq-2.internal.example:5671,mq-3.internal.example:5671"
```

Hai mô hình trên là **các lựa chọn**; không nên đặt `host/port` và `addresses` không nhất quán rồi không kiểm tra effective configuration. Không trộn addresses của hai RabbitMQ clusters độc lập như một kiểu failover trong cùng data store.

### 11.2. Publisher confirms và cửa sổ kết quả không rõ

```mermaid
sequenceDiagram
    participant P as Publisher Java/Spring
    participant A as RabbitMQ node A
    participant Q as Quorum queue
    P->>A: basic.publish(eventId=evt-101)
    A->>Q: Route + commit theo queue type
    Note over A: Node được drain/restart
    A-xP: Connection đóng trước confirm đến client
    Note over P: Outcome UNKNOWN
    P->>Q: Retry evt-101 qua node khác
    Note over Q: Có thể có hai deliveries của evt-101
```

**Không suy “không nhận confirm = broker chưa lưu”.** Lần gửi đầu có thể đã commit nhưng ACK bị mất. Do đó:

1. Persist event vào **transactional outbox** khi yêu cầu không mất sự kiện.
2. Publisher confirm ACK hợp lệ (và không returned theo routing contract) mới là tín hiệu xác nhận broker accepted.
3. Nếu timeout/disconnect, giữ logical `eventId`, tạo `attemptId` mới khi retry.
4. Consumer deduplicate bằng unique constraint/processed-event ledger trước business side effect.
5. Không retry nóng vô hạn khi node đang restart; backoff/jitter và outstanding confirm limit.

### 11.3. Consumer redelivery và ACK

```text
Listener nhận eventId=evt-101
  -> ghi processed_event(consumer, eventId) bằng transaction
  -> thực hiện business update trong cùng transaction phù hợp
  -> transaction COMMIT
  -> listener hoàn tất, container ACK theo AcknowledgeMode

Node/client connection đóng trước ACK được broker ghi nhận:
  -> broker có thể redeliver evt-101
  -> unique constraint cho biết event đã xử lý
  -> không thực hiện side effect trùng, ACK theo policy
```

Trong Spring listener `acknowledge-mode: auto`, container thường ACK sau khi handler thành công theo quy tắc cấu hình; **không nhầm** với Java method tự ACK business DB. Với manual ACK, chỉ gọi `basicAck` sau khi đủ điều kiện nghiệp vụ, dùng delivery tag đúng channel; `basicAck` không có confirm hồi đáp giống publisher confirm.

### 11.4. Những dấu hiệu app không chịu được rolling

| Dấu hiệu | Ảnh hưởng | Cách xử lý |
| --- | --- | --- |
| App chỉ biết một pod IP/nodename không thay đổi. | Reconnect về endpoint đã dừng. | Dùng LB/Service hoặc node list đúng cluster, kiểm tra recovery. |
| Khi connection closed app crash loop. | SLO downtime kéo dài dù cluster còn khỏe. | Bounded reconnect/backoff/jitter và readiness phù hợp. |
| Producer báo success ngay khi `convertAndSend` trả về. | Mất/unknown publish không được nhận biết. | Correlated confirms, returns, outbox/attempt ledger. |
| Consumer không idempotent. | Redelivery có thể trừ tiền/trừ kho hai lần. | Unique constraint/transaction và logical event ID. |
| Listener retry requeue ngay mãi. | Retry storm khi broker failover. | Backoff, retry budget, terminal DLQ. |
| Tăng prefetch không giới hạn. | Nhiều unacked in-flight và replay sau reconnect. | Bounded prefetch/concurrency theo processing capacity. |
| RPC pending map không có timeout cleanup. | Memory leak/late response ghép sai. | Correlation ID, bounded timeout, cleanup và idempotency. |
| Spring RabbitAdmin được cấp admin và tự redeclare topology sai version. | Declaration mismatch/`PRECONDITION_FAILED`. | Tách topology owner/provisioning, kiểm tra converter/arguments trước rollout. |

## 12. Nâng cấp trên Kubernetes/Operator so với VM/systemd

### 12.1. RabbitMQ Cluster Operator trên Kubernetes

Nếu broker được quản lý qua RabbitMQ Cluster Operator, thay đổi desired state (ví dụ image RabbitMQ) có thể kích hoạt `StatefulSet` rolling update. Operator/StatefulSet hooks có thể kiểm tra an toàn trước khi stop pod, trong những phiên bản/workflow hỗ trợ.

**Không mặc định** mọi deployment Kubernetes đều tự gọi `rabbitmq-upgrade await_online_quorum_plus_one`. Cần kiểm tra manifest/Operator version/release notes và test preStop behavior. Dùng operator làm **nguồn quản lý desired state**, tránh vừa chỉnh thủ công pod vừa để operator ghi đè.

Một ví dụ lệnh **chỉ quan sát**:

```bash
# Thay namespace và tên resource bằng môi trường đã được cấp quyền.
kubectl -n messaging get rabbitmqclusters
kubectl -n messaging get statefulsets
kubectl -n messaging get pods -o wide
kubectl -n messaging get events --sort-by=.metadata.creationTimestamp
```

Kiểm tra readiness, `StatefulSet` update strategy, PodDisruptionBudget, replica count, PVC và resource limits. Không đặt `maxUnavailable`/parallel restarts tùy tiện cho RabbitMQ quorum queue cluster. **PDB chỉ là một lớp phòng vệ:** không tự kiểm chứng mọi quorum/stream members hay business SLO, và không thay thế readiness/change gate.

### 12.2. VM/systemd hoặc container orchestration khác

Trên VM/physical host, việc dừng RabbitMQ service, cài package, nâng Erlang và khởi động lại được thực hiện theo service manager và OS packaging. Các lệnh điều hành minh họa:

```bash
# Read-only: xác minh đơn vị systemd hoặc OS release (nếu dùng systemd).
systemctl status rabbitmq-server
rabbitmq-diagnostics status
rabbitmqctl cluster_status

# Thao tác stop/start/cập nhật package là MUTATING:
# chỉ dùng quy trình đã duyệt, đúng OS/version và đúng một node.
```

**Không đưa một bộ `apt/yum/docker/kubectl` “upgrade tất cả nodes” vào script copy-paste** nếu chưa có pre/post gates. Thứ tự restart, cách giữ nodename/cookie/volume và migration dependencies khác nhau theo packaging.

### 12.3. Khi dùng load balancer

- LB drain thường ngừng **new connections**; existing AMQP connections vẫn có thể tồn tại lâu.
- RabbitMQ maintenance/drain có thể chủ động đóng connections để clients reconnect; kiểm tra tính tương thích của phiên bản.
- Đừng để backend unhealthy vừa rejoin nhận toàn bộ connections đột ngột; quan sát alarms/leader/catch-up trước.
- Trong upgrade window, điều chỉnh clients để retry có jitter và tránh reconnect đồng loạt.
- Connection health ở TCP chưa đủ: một node nhận TCP có thể không phục vụ queue thiếu majority.

## 13. Giám sát phải bao phủ từ RabbitMQ đến kết quả nghiệp vụ

### 13.1. Tập metrics dành cho rollout gate

| Nhóm | Chỉ số | Điều kiện cần quan sát |
| --- | --- | --- |
| Broker node | Running nodes, partitions, Erlang/RabbitMQ versions. | Các phiên bản pha trộn phải nằm trong hỗ trợ; node nâng cấp rejoin đúng. |
| Alarms | Memory, disk free, file descriptor/socket pressure. | Không phát sinh alarm mới; vẫn đủ headroom N-1. |
| Queue/stream | Online members, leader, replica lag/catch-up. | Đủ majority và redundancy cho **lượt stop kế tiếp**. |
| Publishers | Attempts/s, valid confirms/s, returned/NACK/unknown. | Throughput ổn định; lỗi không vượt budget. |
| Confirm tail latency | P50/p95/p99, oldest outstanding confirm. | Không tăng kéo dài sau reconnect/catch-up. |
| Consumers | Consume/commit/s, redelivery rate, unacked. | Tiến trình nghiệp vụ còn hoạt động, không retry storm. |
| Backlog | Messages ready/unacked, oldest event age. | Backlog tăng do maintenance nằm trong budget và có tốc độ xả đủ. |
| DLQ | New DLQ rate, poison/schema mismatch. | Không có spike mới do upgrade/plugin/converter thay đổi. |
| Java client | Reconnect count, open channels, listener registered. | Kết nối phục hồi theo RTO và không duplicate side effects. |
| E2E business | Order/payment state, idempotency ledger, synthetic transactions. | SLO nghiệp vụ đạt, không có event không đối soát được. |

Không đặt `eventId`, `traceId` hoặc `attemptId` của từng message làm **Prometheus label**: cardinality có thể tăng không giới hạn. Những ID này nên ở logs/traces hoặc durable ledger; metrics dùng labels ổn định như `service`, `vhost`, `queue` và `outcome` với giới hạn phù hợp.

### 13.2. Ba chuỗi đo độc lập

```text
Broker health:
  mq-3 started -> cluster member running -> queue replica caught up

Producer reliability:
  outbox event -> publish attempt -> confirm ACK/no return
  hoặc -> UNKNOWN/NACK/returned -> retry policy

Business progress:
  event routed -> delivery -> consumer commit -> ACK
```

Nếu chỉ có `cluster_status` healthy nhưng `business progress` không thay đổi, **không GO**. Nếu publisher confirm ACK tốt nhưng consumer commit/s giảm một nửa, backlog sẽ tăng và end-to-end RTO có thể không đạt.

### 13.3. Logs có ngữ cảnh theo thay đổi

Nên lưu mỗi dòng thay đổi/kiểm tra với:

```json
{
  "changeId": "RMQ-UPGRADE-LAB-42",
  "phase": "post-node-rejoin",
  "node": "mq-3",
  "decision": "HOLD",
  "reason": "replica_catchup_in_progress",
  "queue": "payments.q",
  "rabbitmqRelease": "target-release-from-inventory",
  "observedAt": "2026-11-28T08:02:00Z"
}
```

Đây là **log minh họa**, không phải RabbitMQ tự xuất ra fields như trên. Tránh log secret, Erlang cookie, full config hoặc payload nhạy cảm. Dùng change ID để nối deployment events, broker logs và application traces.

## 14. Dự báo capacity và backlog trong cửa sổ nâng cấp

### 14.1. Dùng tốc độ ròng, không chỉ số lượng queue ready

Gọi:

- `λ`: số event/giây producer tiếp tục tạo.
- `μ`: số event/giây consumer có thể commit trong giai đoạn nâng cấp.
- `Q`: backlog đang chờ xử lý.
- `D`: thời gian một thành phần bị gián đoạn.

```text
Nếu μ < λ:
  backlog tăng khoảng (λ - μ) × D.

Nếu μ = 0:
  backlog tăng khoảng λ × D.

Khi hồi phục có μ > λ:
  tốc độ xả backlog ròng = μ - λ.
  thời gian xả backlog gần đúng = Q / (μ - λ).
```

**Ví dụ đo thử**: producer tiếp tục tạo `1.200 event/s`; consumer capacity giảm từ `1.500` xuống `700 event/s` trong `20 phút` do một node bảo trì:

```text
Backlog mới ≈ (1.200 - 700) × (20 × 60)
             = 500 × 1.200
             = 600.000 events

Sau phục hồi, nếu consumer xử lý 1.500 event/s:
  tốc độ xả = 1.500 - 1.200 = 300 event/s
  thời gian xả ≈ 600.000 / 300 = 2.000 s ≈ 33 phút 20 giây
```

Vậy dù maintenance chỉ `20 phút`, freshness của một số events có thể trễ thêm **hơn 30 phút**. Nếu business SLO chỉ cho phép 5 phút lag, quy trình nâng cấp **chưa đủ điều kiện GO** nếu không giảm nguồn, tăng consumer headroom, tách tuyến hoặc dùng chiến lược khác.

### 14.2. Disk capacity trong giai đoạn mất replica

Nếu payload trung bình `2 KiB`, backlog mới 600.000 events có khoảng:

```text
600.000 × 2 KiB = 1.200.000 KiB ≈ 1,14 GiB
```

Đây là **payload thô**; phải cộng overhead lưu trữ, message metadata, WAL/log segments, replication factor, retained history của stream, DLQ và headroom. Không lấy “1,14 GiB × N” làm công thức chính xác cho mọi queue type mà chưa đo. Trong lúc replica catch-up, network/disk có thể phải đọc/ghi thêm dữ liệu tồn đọng.

**GO gate capacity** nên trả lời:

1. Broker còn đủ disk margin để giữ backlog trong thời gian bảo trì **và catch-up** không?
2. Khi chuyển leaders, hai nodes còn lại có đủ CPU/IO/network để nhận tải?
3. Sau khi node quay lại, `μ` có lớn hơn `λ` để backlog thực sự giảm?
4. Queue TTL/retention có khiến messages hết hạn trước khi catch-up hoàn tất?
5. DLQ và retry queues có đủ dung lượng nếu error rate tăng?
6. Tại điểm nào phải tạm dừng upstream ingest/backpressure để không vượt giới hạn?

**STOP** nếu số liệu cho thấy sẽ chạm disk alarm/retention deadline trước khi replica phục hồi, ngay cả khi current messages_ready chưa quá lớn.

### 14.3. Phân bổ workload không đều

Quorum queue có một leader; không thể giả định mỗi node xử lý đúng `1/N` của mọi queue. Nếu hot queue leader nằm trên node sắp dừng, lúc failover một node còn lại có thể chịu nhiều write load hơn dự báo trung bình. Nên ghi **leader placement** và xem metrics per-node trước/sau từng lượt.

## 15. Runbook một change cụ thể: cluster ba node với quorum queues

Giả định lab:

```text
Cluster:     mq-1, mq-2, mq-3
Queues:      orders.created.q, payments.confirmed.q
Queue type:  quorum; mỗi queue có 3 voting members
Vhost:       orders
Clients:     Spring Boot 3 / Java AMQP 0-9-1
Strategy:    rolling, chỉ vì pair version đã được support matrix xác nhận
Plan order:  mq-3 -> mq-2 -> mq-1 (ví dụ, không phải quy tắc toàn cầu)
```

### 15.1. Preflight change record

| Kiểm tra | Lệnh/nguồn dữ liệu | PASS khi |
| --- | --- | --- |
| Source/target support | Official RabbitMQ upgrade docs + release notes. | Version pair cho phép rolling. |
| Erlang/plugin | `rabbitmq-diagnostics status`, package inventory. | Bản mới tương thích, dependencies sẵn. |
| Feature flags | `rabbitmqctl list_feature_flags`. | Các stable flags được yêu cầu đã enable. |
| Nodes/alarms | `rabbitmqctl cluster_status`, diagnostics. | 3/3 running, không partition/alarms. |
| Queue members | `rabbitmq-queues`/Management API theo version. | 3/3 online và có khả năng mất một member. |
| Backlog/performance | Metrics p99, ready/unacked, DLQ, consumer committed/s. | Trong SLO và còn headroom. |
| Recovery | Snapshot/backup + replay/outbox plan. | Đã thử trên staging, RPO/RTO chấp nhận. |
| Client | Canary restart/reconnect test. | Producers/consumers phục hồi, không duplicate effects. |

Nếu bất kỳ hard gate FAIL, không được chỉ tick “acknowledged” rồi bắt đầu. Mọi ngoại lệ cần được phê duyệt ở cấp phù hợp và có bằng chứng rủi ro được kiểm soát; với unsupported version path hoặc mất majority, phải **đổi chiến lược**.

### 15.2. Lượt `mq-3`

1. Chụp metrics/status trong 5–15 phút baseline phù hợp workload.
2. Kiểm tra `mq-3` không phải single điểm giữ data/leader quan trọng không thể chuyển và dừng nó không làm mất majority.
3. Drain/maintenance theo bản RabbitMQ/Operator được hỗ trợ; giảm new connections/đợi clients chuyển.
4. Stop `mq-3` đúng service/Operator; không reset/đổi nodename/volume.
5. Cài bản RabbitMQ/Erlang/plugins đã khóa phiên bản; start `mq-3`.
6. Kiểm tra logs, running cluster status, queue/stream members và data catch-up.
7. Chạy synthetic event và quan sát confirm ACK/no return + consumer commit/idempotency.
8. Đặt **GO/HOLD/STOP** dựa trên SLO và queue redundancy. Ghi decision.

### 15.3. Lượt `mq-2` và `mq-1`

**Chỉ bắt đầu** khi lần trước có bằng chứng GO và cluster đã trở về mức headroom đủ cho node tiếp theo. Lặp đúng các bước 1–8. **Không đặt cron tự restart tất cả mỗi 30 giây** mà không có health gate. Trong Kubernetes, xác minh rolling controller và preStop/readiness đảm bảo từng lượt không phá quorum.

### 15.4. Kết thúc cluster và feature flags

Khi cả ba nodes ở target version và hệ thống ổn định:

1. Kiểm tra cluster healthy, plugin/feature flags compatibility, replica catch-up hoàn tất.
2. So sánh baseline với confirm p99/throughput, consumer rates, DLQ/oldest lag, TLS/permissions.
3. Chạy lại test event/endpoint theo business contract.
4. Bật stable feature flags **mới** nếu tài liệu và change plan yêu cầu, **sau** khi không còn old nodes; hiểu rằng bật flags có thể không đảo ngược.
5. Reread feature flags, kiểm tra sau thay đổi và cập nhật runbook/alert thresholds.
6. Đóng change khi đủ bằng chứng RPO/RTO/SLO, không chỉ số nodes upgraded.

### 15.5. Quy trình dừng giữa chừng

Nếu sau `mq-3` consumer lag tăng vượt SLO:

```text
HOLD:
  không dừng mq-2/mq-1
  kiểm tra queue/stream catch-up, disk IO và reconnect
  áp backpressure nếu backlog tăng nhanh
  đo lại trong cửa sổ có deadline

Nếu chuyển thành hard STOP:
  giữ các nodes còn khỏe phục vụ
  kích hoạt incident lead và recovery plan
  bảo toàn data volumes, outbox và logs
  không enable feature flags mới
  không force_reset/forget_cluster_node
  chỉ tiếp tục/đổi chiến lược sau khi có approval & evidence
```

Điểm mấu chốt: **dừng rollout để bảo vệ hệ thống, không phải làm hệ thống dừng theo rollout**.

## 16. Tự động hóa gate: script quan sát khác script nâng cấp

Một automation tốt **thu thập dữ liệu, báo HOLD/STOP và yêu cầu người chịu trách nhiệm duyệt** trước bước thay đổi. Nó không nên tự gọi `stop_app`/`reset`/`forget_cluster_node` hay xóa data directory khi bất kỳ health check nào thất bại.

### 16.1. Preflight chỉ đọc trên một broker

Ví dụ Bash chạy ở host/container có RabbitMQ CLI và quyền phù hợp:

```bash
#!/usr/bin/env bash
set -euo pipefail

NODE="rabbit@mq-3"
VHOST="orders"

echo "[READ-ONLY] node ping: $NODE"
rabbitmq-diagnostics -n "$NODE" -q ping

echo "[READ-ONLY] app running: $NODE"
rabbitmq-diagnostics -n "$NODE" -q check_running

echo "[READ-ONLY] local alarms: $NODE"
rabbitmq-diagnostics -n "$NODE" -q check_local_alarms

echo "[READ-ONLY] cluster status"
rabbitmqctl -n "$NODE" cluster_status

echo "[READ-ONLY] feature flags"
rabbitmqctl -n "$NODE" list_feature_flags

echo "[READ-ONLY] queue depth"
rabbitmqctl -n "$NODE" list_queues -p "$VHOST" \
  name type messages_ready messages_unacknowledged consumers

echo "[COLLECTED] Manual quorum/stream, version and business gates remain"
```

**Giới hạn quan trọng:** script trên **không** chứng minh support matrix, actual queue voting members/stream lag, data catch-up, SLO của applications, khả năng rollback hoặc việc stop `mq-3` có an toàn. Nó chỉ thu thập **một phần read-only evidence**, không thể tự phát hành GO.

Nếu tool versions khác nhau có cú pháp/field names khác, kiểm tra `rabbitmqctl help`/`rabbitmq-diagnostics help` trước khi đưa script vào pipeline. Một số lệnh liệt kê rất nhiều queues/connections có thể gây tải đáng kể; đặt frequency/timeout phù hợp, không chạy mỗi vài giây trên cluster lớn.

### 16.2. Logic decision engine (pseudocode)

```text
function approveNextNode(state):
    if !supportedVersionPath || !erlangCompatible || !pluginsCompatible:
        return STOP("unsupported rolling path")

    if !requiredFeatureFlagsEnabled:
        return STOP("feature-flag prerequisites failed")

    if clusterPartition || brokerResourceAlarm:
        return STOP("cluster health unsafe")

    if anyCriticalQueueMissingMajority:
        return STOP("critical queue unavailable")

    if stoppingNextNodeWouldRemoveMajority:
        return STOP("insufficient quorum for planned stop")

    if currentNodeNotRejoined || replicasStillCatchingUp:
        return HOLD("waiting for recovery")

    if applicationSLIBreachesHardStop || businessReconciliationFailed:
        return STOP("application SLO or data integrity breach")

    if telemetryMissing || capacityHeadroomUnknown:
        return HOLD("insufficient evidence")

    if inFlightRecoveryNotComplete || reconnectRateStillHigh:
        return HOLD("client recovery pending")

    return GO("record approval and proceed with exactly one node")
```

Pseudocode không phải RabbitMQ command, không tính majority tự động, và phải được thay bằng kiểm tra supported API/version-specific tooling. Khi metrics unavailable, **fail closed**: HOLD chứ không tự coi `null` là giá trị 0/healthy.

### 16.3. Tách trách nhiệm

| Vai trò | Quyền cần thiết | Phạm vi |
| --- | --- | --- |
| Monitoring/collector | Read-only metrics/API/CLI trong giới hạn. | Thu số liệu, lưu artifacts, phát cảnh báo. |
| Change controller | Quyền approve, gate transitions. | Quyết định GO/HOLD/STOP theo policy. |
| Broker operator | Quyền drain/upgrade node được ủy quyền. | Thao tác **một node**, báo trạng thái. |
| Application owner | Quan sát confirms, consumer SLA và business state. | Chấp nhận/không chấp nhận tác động nghiệp vụ. |
| Incident lead | Quyền kích hoạt recovery/rollback plan. | Dừng rollout và điều phối xử lý sự cố. |

Không trao Erlang cookie, cluster admin hoặc Kubernetes quyền xóa PVC cho mọi pipeline chỉ để chạy vài lệnh kiểm tra.

## 17. Ma trận kiểm thử trước khi cho phép nâng cấp production

Thử nghiệm trên **cluster lab/staging độc lập**, không phá mạng hoặc dừng voting members của broker production để “xem chịu lỗi tốt không”. Tất cả test events phải có logical `eventId` riêng, giới hạn tải/timeouts và cleanup được thiết kế an toàn.

| Case | Mục tiêu | Kích hoạt trong lab | Tiêu chí PASS |
| --- | --- | --- | --- |
| **T01 — Supported version pair** | Version gate | Tra support matrix/release notes cho cặp source→target. | Có supported rolling path, Erlang/plugins/flags phù hợp. |
| **T02 — Unsupported version pair** | Hard STOP | Dùng một source/target *được ghi rõ* không hỗ trợ coexist. | Change controller từ chối rolling trước khi dừng node. |
| **T03 — Missing stable feature flag** | Preflight gate | Tạo tình huống stable prerequisite chưa bật ở lab. | HOLD/STOP theo runbook; không nâng node trước khi sửa theo tài liệu. |
| **T04 — Old node chưa hỗ trợ new flag** | Mixed-version safety | Giả lập yêu cầu enable flag mới khi old node còn tồn tại. | Không bật flags mới; không khiến old node mất khả năng rejoin. |
| **T05 — Erlang incompatible** | Runtime compatibility | Chọn package/image test không khớp requirements. | Pipeline chặn trước khi install/start production. |
| **T06 — Plugin incompatible** | Startup/dependency | Mock một third-party plugin không tương thích target version. | Canary fail và STOP, không rolling tiếp. |
| **T07 — Baseline healthy** | Read-only evidence | Chạy diagnostics/ctl, quorum queue health, app synthetic event. | 0 alarms/partitions, queue members healthy, SLO pass. |
| **T08 — Queue N=3 stop một member** | Majority gate | Stop một member trong lab có healthy 3/3 trước đó. | Queue còn majority 2/3, publisher/consumer behavior theo SLO. |
| **T09 — Stop node thứ hai quá sớm** | Hard STOP | Một member còn down/catch-up, lên kế hoạch stop member nữa. | Gate chặn vì mất redundancy/majority risk. |
| **T10 — Quorum N=2** | Hiểu số members | Tạo queue N=2 lab rồi xét stop một member. | Gate không tuyên bố HA; majority 2/2, không chịu lỗi member. |
| **T11 — Leader failover** | Confirm/consumer continuity | Stop queue leader test khi còn majority. | Clients recover, unknown outcomes được ghi, dữ liệu/side effects đối soát. |
| **T12 — Replica catch-up slow** | HOLD timebox | Giới hạn network/IO của một member trong lab có kiểm soát. | HOLD khi chưa sync; chỉ GO sau healthy/catch-up. |
| **T13 — Disk alarm** | Hard STOP | Trong test giả lập/storage pressure an toàn có budget, hoặc inject trạng thái gate. | STOP trước rollout tiếp; không purge dữ liệu để giảm alert. |
| **T14 — Partition** | Hard STOP | Fault injection network partition **chỉ trong staging**. | Gate không tiếp tục; giữ volumes/restore connectivity theo playbook. |
| **T15 — Publisher confirm unknown** | Retry/correctness | Đứt connection sau broker nhận publish nhưng trước client nhận confirm. | Retry cùng event ID, consumer không double business commit. |
| **T16 — Consumer redelivery** | Idempotency | Stop node/consumer khi delivery unacked. | Redelivered message xử lý đúng, unique constraint chặn duplicate side effects. |
| **T17 — Returned message** | Routing proof | Mandatory publish tới exchange không có binding. | Confirm ACK và returned được phân biệt; không đánh dấu đã giao vào queue. |
| **T18 — DLQ growth** | Business stop gate | Fault injection schema/processing errors trong lab. | Ghi rejected/retry/DLQ, STOP nếu vượt budget. |
| **T19 — Client reconnect storm** | Capacity under N-1 | Restart một node với nhiều clients test. | Backoff/jitter, connections ổn định, FD/memory không vượt ngân sách. |
| **T20 — N-1 capacity** | Performance gate | Gửi offered load chuẩn khi chỉ còn hai node phục vụ. | Confirm p99, consumer throughput, disk/CPU/network vẫn đạt SLO. |
| **T21 — Backlog catch-up** | Recovery time | Bảo trì node 20 phút giả lập và phục hồi. | Backlog giảm, oldest age đạt deadline, μ vượt λ. |
| **T22 — TLS/permissions** | Security gate | Cập nhật image/plugin liên quan, test AMQPS/auth. | Certificate SAN, CA, vhost/least privilege unchanged. |
| **T23 — Operator rolling behavior** | StatefulSet safety | Test image upgrade với RabbitMQ Cluster Operator version thực. | Mỗi lần đúng một pod theo runbook, preStop/readiness/gates phù hợp. |
| **T24 — Node fails rejoin** | STOP & recover | Cố ý dùng config/plugin sai ở canary lab. | Không dừng nodes còn lại; điều tra lỗi, forward repair an toàn. |
| **T25 — CLI/Management API changed** | Versioned observability | Nâng Management plugin/CLI trong lab. | Metrics/automation còn hoạt động; cú pháp/trường output được cập nhật. |
| **T26 — Feature flags post-upgrade** | Finalization gate | Chỉ sau khi tất cả nodes target healthy mới xét enable flags mới. | Feature flags đúng trạng thái; biết đây có thể là điểm không thể downgrade. |
| **T27 — Blue-green alternative** | Unsupported rolling path | Dựng hai clusters test, chuyển event/consumer/publisher. | Message ledger, route/cutover/idempotency và rollback window được kiểm chứng. |
| **T28 — Business SLO under mixed versions** | End-to-end gate | Synthetic event qua publish, queue, consumer DB khi 1/3 nodes mới. | Valid confirm, no return, consumer commit, trong SLO, không duplicate. |

### 17.1. Không dùng `sleep` làm bằng chứng

Trong integration tests, nếu chờ node/consumer readiness, hãy **poll điều kiện** với deadline và kết quả lỗi rõ ràng thay vì `Thread.sleep(30000)` rồi đánh dấu success. Ví dụ pseudocode:

```text
deadline = now + recoveryBudget
while now < deadline:
    clusterState = readClusterStatus()
    queueState = readCriticalQueueStatus()
    metrics = readPublisherAndConsumerSLIs()

    if hardStopCondition(clusterState, queueState, metrics):
        abortRollout("hard STOP")

    if allPostNodeGatesPass(...):
        recordGO()
        break

    wait bounded polling interval

if deadline exceeded:
    HOLD or STOP according to explicit runbook
```

Các lời gọi `read...()` là **pseudocode**, không phải API có sẵn của RabbitMQ. Cần hỗ trợ cho queue types, APIs và tool versions thật. Giới hạn poll frequency để không tạo overload trên Management API/CLI trong giai đoạn phục hồi.

### 17.2. Kết quả test cần có số liệu

```text
Test ID:
Source / target RabbitMQ and Erlang:
Cluster nodes, queue type, actual voting members:
Feature flag state before / after:
N-1 offered load, confirmed/s, confirm p99:
Pending confirms, NACK, returns, unknown:
Consumer commit/s, redelivery, duplicate side effects:
Backlog, oldest age, DLQ new rate:
Replica catch-up time / leader election effect:
Resource alarms/partitions/CPU/disk:
Recovery time and business state:
Decision: PASS / HOLD / STOP
Evidence links in approved incident storage:
```

**Không** đưa passwords, Erlang cookie, private keys hoặc raw payload nhạy cảm vào test report.

## 18. Bài tập thực hành

### Bài A — Quyết định version path

Đội vận hành có RabbitMQ `4.1.x` và muốn nâng lên một release series mới hơn. Hãy:

1. Ghi phiên bản source/target **chính xác** và tra `https://www.rabbitmq.com/docs/upgrade` ở bản tài liệu đích.
2. Đánh dấu đường rolling có được hỗ trợ **trực tiếp** hay phải qua intermediate release.
3. Kiểm tra Erlang/OTP requirements, plugins, release notes và stable feature flags.
4. Trình bày tình huống khi nên **không** rolling mà chọn blue-green.
5. Viết một câu quyết định GO/STOP có dẫn căn cứ từ support matrix, không chỉ “cùng major version”.

**Tiêu chí:** không được suy từ việc một Docker image mới chạy được rằng nó sẽ join mixed-version cluster cũ.

### Bài B — Majority và thứ tự stop node

Cluster gồm năm broker nodes `A,B,C,D,E` nhưng:

- `payments.q` có voting members `A,B,C`.
- `shipping.q` có voting members `B,D,E`.
- `orders.q` có voting members `A,C,E`.

Với từng queue, xác định majority, tình trạng online members và node nào có thể dừng **nếu giả định tất cả hiện tại healthy**. Sau đó giả lập một member đang catch-up/unhealthy. Hãy giải thích vì sao tập nodes có thể stop sẽ thay đổi, và vì sao không được dừng hai nodes song song chỉ vì cluster có hơn ba members.

**Biến thể:** nếu bản inventory đột nhiên ghi queue `orders.q` có voting member `F` nhưng cluster chỉ có A–E, phải điều tra dữ liệu bất nhất và **HOLD** thay vì tính majority bằng một bảng chưa được xác minh.

### Bài C — N-1 load budget

Cluster ba node xử lý `9.000 publish/s` với p99 confirmed latency baseline `40 ms`. Theo load test, hai nodes còn lại chỉ giữ được `7.500 publish/s` trong SLO. Nếu vẫn nâng cấp khi producer tiếp tục `9.000/s`:

1. Tốc độ backlog có thể tăng bao nhiêu theo mô hình đơn giản khi consumer không bù được?
2. Sau 20 phút, backlog mới là bao nhiêu?
3. Nếu sau maintenance có capacity `11.000/s`, thời gian xả ròng mất bao lâu khi producer vẫn tạo `9.000/s`?
4. Đề xuất GO/HOLD/STOP và các biện pháp giảm tải không làm mất event bắt buộc.

**Lời giải định hướng:** mức thiếu `1.500/s` tạo `1.800.000` events sau 1.200 giây; tốc độ xả ròng sau đó `2.000/s` cho thời gian lý thuyết khoảng `900 giây = 15 phút`, trước khi cộng retry/overhead. Dù có thể xả, vẫn phải kiểm tra disk/retention/freshness SLO.

### Bài D — Viết runbook với hard STOP

Cho tình huống `mq-3` đã nâng xong nhưng:

- `rabbitmq-diagnostics ping` PASS.
- `cluster_status` báo ba nodes running.
- `payments.q` replica trên `mq-3` đang catch-up.
- Publisher confirm p99 đang tăng; oldest pending event age gần SLO.

Hãy viết một decision record theo mục 9, nêu lý do **HOLD**, điều kiện chuyển GO và ngưỡng nào biến thành **STOP**. Không được viết “chờ thêm 10 phút rồi tự động nâng cấp `mq-2`” nếu chưa có bằng chứng replica/queue healthy.

### Bài E — Thử cửa sổ confirm không rõ kết quả

Trong RabbitMQ cluster lab có publisher Java/Spring AMQP:

1. Publish một message có `eventId=evt-upgrade-test-101` vào durable/quorum queue test với correlated confirms.
2. Trong một test được thiết kế an toàn, làm publisher mất kết nối khi confirm còn pending.
3. Đánh dấu outcome `UNKNOWN` thay vì “không gửi được”.
4. Retry cùng `eventId`, tạo `attemptId` mới.
5. Tại consumer, dùng unique constraint `(consumer, eventId)` và transaction để chứng minh side effect chỉ xảy ra một lần dù có redelivery/duplicate.
6. Ghi lại queue state, confirms, redelivery, database outcome và thời gian recovery.

**Không** thử lỗi bằng cách kill broker production hoặc làm đứt network giữa voting members thật.

### Bài F — Thiết kế blue-green thay thế

Giả sử support matrix xác nhận cặp phiên bản **không thể rolling trực tiếp**, nhưng hệ thống không chấp nhận downtime dài:

- Dựng cluster mới với queue/exchange/binding/policies và credentials đúng contract.
- Xây đường đồng bộ messages qua Shovel/Federation/bridge được hỗ trợ; làm rõ at-least-once/duplicate/order.
- Xác định thứ tự switch consumers và publishers theo kế hoạch có kiểm chứng.
- Thiết kế đối soát missing/duplicate messages và cutover checkpoint.
- Viết điều kiện STOP khi backlog sync không giảm, RPO tăng hoặc consumer DB xảy ra lỗi.
- Định nghĩa khoảng thời gian giữ cluster cũ và điều kiện có thể switch back một cách an toàn.

Điểm quan trọng: **definitions export không chứa toàn bộ messages trong queues**; DNS cutover không phải phép đồng bộ dữ liệu.

## 19. Checklist sản xuất: 1 trang để duyệt GO

### Version và dependency

- [ ] Source/target RabbitMQ **exact versions** được ghi lại; cặp có supported rolling path.
- [ ] Erlang/OTP requirements và hệ điều hành/image/packaging được xác minh.
- [ ] Đã đọc mọi release notes liên quan, removed/deprecated features và migration caveats.
- [ ] Stable feature flags bắt buộc **trước nâng cấp** đã bật và thống nhất.
- [ ] Không bật new feature flags trong mixed-version window.
- [ ] Third-party plugins, metadata store, queue type và Management API/metrics tương thích.
- [ ] Có image/package digests cố định và staging/canary thử đúng cặp version.

### Cluster/queue

- [ ] Mọi nodes dự kiến running, không network partition, resource alarm hoặc cluster inconsistency.
- [ ] Đã kiểm kê leader/voting members và replica placement **theo từng queue/stream quan trọng**.
- [ ] Planned node stop không phá majority của bất kỳ queue bắt buộc nào.
- [ ] Node vừa nâng trước đã rejoin, replica/stream members catch-up hoàn tất.
- [ ] Có N-1 CPU/disk/network/memory/FD headroom và retry capacity.
- [ ] Backlog, retention/TTL và oldest event age còn trong business budget.
- [ ] Không có các lỗi storage/replica sync hiện hữu chưa điều tra.

### Client/ứng dụng

- [ ] Java/Spring AMQP có endpoint LB/Service hoặc node list thực sự reachable và TLS đúng.
- [ ] Reconnect/backoff/jitter và listener recovery đã thử khi một node restart.
- [ ] Publisher confirms/returns được theo dõi, unknown outcomes không bị coi là thất bại chắc chắn.
- [ ] Outbox/retry giữ logical event IDs, consumers có durable idempotency.
- [ ] Consumer ACK/DB transaction/retry/DLQ hoạt động sau redelivery.
- [ ] Synthetic test phát sự kiện không có side effect thật và xác minh business commit.
- [ ] End-to-end SLA được đo riêng với broker health.

### Change và điểm dừng

- [ ] Có incident lead, decision owner, cửa sổ bảo trì, change ID và điều kiện rollback/forward recovery.
- [ ] Có preflight read-only snapshot, backup/restore test và RPO/RTO đã thỏa thuận.
- [ ] Drain/maintenance/stop/start dùng đúng service/Operator và đúng **một node**.
- [ ] Không tự reset node, xóa PVC, đổi Erlang cookie/nodename hoặc forget member.
- [ ] Có hard STOP khi mất quorum, unsupported path, alarm, client SLO breach hoặc dữ liệu sai.
- [ ] Có HOLD có deadline cho replica catch-up, metrics missing hoặc reconnect chưa ổn.
- [ ] Có quyết định GO được lưu **sau mỗi node**, không chỉ sau toàn bộ deployment.
- [ ] Feature flags mới chỉ được xét sau khi tất cả nodes target khỏe; hiểu tác động không thể downgrade.
- [ ] Thu hồi node/LB backend cũ chỉ sau khi queue membership, client connections và monitoring đúng.

### Kết thúc change

- [ ] Baseline và post-upgrade performance có thể so sánh theo cùng workload.
- [ ] Quorum/stream replicas và leader distribution đáp ứng SLO.
- [ ] Publisher valid confirms/s, timeout/NACK/returned, p95/p99 trở lại ngưỡng.
- [ ] Ready/unacked backlog giảm, DLQ không có spike, business freshness ổn.
- [ ] Đối soát outbox/event ledger không có mất data hoặc duplicate side effect ngoài contract.
- [ ] TLS/user/vhost/permissions/feature flags/monitoring không có regression.
- [ ] Change record mô tả đúng mọi HOLD/STOP, workarounds và những rủi ro còn lại.

## 20. Câu hỏi tự kiểm tra

1. Rolling upgrade RabbitMQ khác một đợt restart toàn bộ cluster như thế nào?
2. Vì sao không thể khẳng định “cứ nâng minor version là rolling được” mà phải tra version support matrix?
3. Một RabbitMQ 1-node có thể nâng cấp không gián đoạn chỉ bằng “rolling strategy” không?
4. Vì sao Erlang/OTP version và third-party plugins phải được kiểm tra trước khi nâng RabbitMQ?
5. Feature flags giúp mixed-version clusters ở những khía cạnh nào?
6. Tại sao không nên bật new feature flags khi old nodes còn đang chạy?
7. Vì sao package/image downgrade có thể không phục hồi được cluster đã thay đổi metadata/feature flags?
8. N=3 quorum queue cần majority bao nhiêu; nếu một voting member offline, có thể dừng tiếp một member khác không?
9. Vì sao cluster có năm RabbitMQ nodes không tự chứng minh một quorum queue có năm voting members?
10. Node đã `ping` và `cluster_status` running nhưng stream replica còn catch-up; quyết định GO hay HOLD?
11. `rabbitmq-upgrade await_online_quorum_plus_one` có thể hỗ trợ điều gì; nó có thay thế được business health checks không?
12. Trong một rolling upgrade, stop node và `rabbitmqctl forget_cluster_node` có giống nhau không?
13. Load balancer drain có đóng mọi AMQP connections lâu dài chưa?
14. Nếu N-1 capacity nhỏ hơn offered load, backlog tăng theo công thức nào?
15. Tại sao p99 publisher confirm vẫn có thể đẹp khi một số publishes đang pending rất lâu?
16. Publisher mất connection khi confirm còn pending, kết quả publish là thất bại chắc chắn hay unknown?
17. Vì sao consumer cần durable idempotency sau khi broker/node được nâng cấp?
18. Confirm ACK có chứng minh message đã route tới queue hoặc được consumer commit không?
19. Vì sao một DLQ spike sau upgrade có thể là điều kiện STOP thay vì chỉ cảnh báo chung?
20. GO/HOLD/STOP khác nhau thế nào, và ai cần chịu trách nhiệm quyết định?
21. Trong trường hợp mất majority, tại sao không dùng `force_reset` tùy tiện?
22. Cần ghi gì trong decision record sau mỗi node?
23. Có thể tin vào `kubectl get pods` tất cả Running để cho phép nâng node tiếp theo không?
24. Khi RabbitMQ Cluster Operator có preStop hooks, vẫn cần kiểm tra gì ở cấp business?
25. Definitions backup có chứa message data không? Phương án khôi phục dữ liệu cần bổ sung gì?
26. Khi nào nên cân nhắc blue-green thay vì rolling in-place?
27. Tại sao grow-then-shrink không phải lựa chọn mặc định cho cluster-wide upgrades?
28. Những rủi ro nào có thể xuất hiện khi bật feature flags mới sau khi cả cluster đã nâng cấp?
29. Một change đã nâng xong package tất cả nodes nhưng backlog tăng và oldest age vượt SLO; có được đóng change không?
30. Những bằng chứng nào xác nhận **an toàn dữ liệu và tính liên tục nghiệp vụ** thay vì chỉ package upgrade thành công?

## 21. Nguồn tham khảo chính thức và điều kiện áp dụng

RabbitMQ nâng cấp và compatibility là lĩnh vực **phụ thuộc phiên bản**. Trước mỗi lần triển khai, đối chiếu với tài liệu chính thức của **target release**, không copy mù quáng các lệnh hoặc chính sách từ bài học:

- **Upgrading RabbitMQ — strategies và version upgradability:** https://www.rabbitmq.com/docs/upgrade
- **Rolling (in-place) Upgrade — preflight/stop-start/rejoin:** https://www.rabbitmq.com/docs/rolling-upgrade
- **Feature Flags — prerequisites và tính không thể đảo ngược:** https://www.rabbitmq.com/docs/feature-flags
- **Erlang Version Requirements:** https://www.rabbitmq.com/docs/which-erlang
- **Quorum Queues — leader/members/majority:** https://www.rabbitmq.com/docs/quorum-queues
- **Monitoring:** https://www.rabbitmq.com/docs/monitoring
- **RabbitMQ Cluster Operator:** https://www.rabbitmq.com/kubernetes/operator/operator-overview

Các URLs là nơi **xác minh thông tin hiện hành**; nếu website chuyển hướng hoặc thay đổi version selector, hãy chọn đúng bản tài liệu tương ứng. Ví dụ CLI hoặc biểu đồ trong bài không phải một SOP áp dụng trực tiếp cho mọi phiên bản RabbitMQ/Operator.

**Tiêu chí hoàn thành:** người học chứng minh được **cặp version được hỗ trợ rolling**, xác minh Erlang/plugins/feature flags trước khi nâng cấp, kiểm kê quorum queue/stream replicas theo từng queue, đo N-1 capacity, và điều hành từng lượt drain → stop → upgrade → start → rejoin → catch-up → ứng dụng kiểm chứng. Người học đưa ra quyết định **GO / HOLD / STOP** dựa trên số liệu và có phương án forward recovery/blue-green khi không an toàn; xử lý publisher confirm unknown và consumer redelivery bằng outbox/idempotency; và chỉ đóng change khi **publisher, consumer, queue và kết quả nghiệp vụ** đạt SLO, không phải khi “tất cả pod đều Running”.
