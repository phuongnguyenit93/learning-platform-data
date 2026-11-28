# Kế hoạch khôi phục khi nâng cấp lỗi và giới hạn hạ phiên bản

> **Chương:** Vận hành và nâng cấp  
> **Phạm vi:** RabbitMQ AMQP 0-9-1, cụm classic/quorum queues và streams, Java/Spring AMQP, server Linux/systemd và Kubernetes Cluster Operator. Nội dung tham chiếu cách RabbitMQ **4.4** công bố upgrade path tại thời điểm biên soạn; phải đối chiếu **đúng tài liệu phiên bản đang chạy** trước mỗi change.  
> **Nguyên tắc an toàn:** Những lệnh tác động tới broker, Pod, volume và traffic trong bài là **mẫu runbook cho môi trường lab/được phê duyệt**, không phải chỉ dẫn thực thi ngay trên production. Không xóa PVC, reset node, hạ binary hoặc phục hồi snapshot khi chưa xác định tình trạng dữ liệu.

## 1. Tình huống: nâng cấp một node bị lỗi, có được cài lại phiên bản cũ?

Giả sử cụm RabbitMQ có ba node `rabbit@rmq-a`, `rabbit@rmq-b` và `rabbit@rmq-c`, chạy release series `4.2.x`. Ứng dụng xử lý đơn hàng gửi persistent messages tới quorum queue ba replicas, bật publisher confirms và consumer acknowledgements. Kế hoạch nâng cấp lên `4.4.x` đã được duyệt theo version upgradability matrix.

Sau khi drain `rmq-b`, dừng service và cài binary mới, node **không khởi động được** vì cấu hình một plugin không còn tương thích. Nodes A/C vẫn phục vụ được phần lớn queue. Người trực định gỡ package 4.4, cài lại 4.2 rồi dùng **nguyên data directory đã được binary 4.4 mở**.

Đây là tình huống cực kỳ nguy hiểm: **RabbitMQ không hỗ trợ chính thức việc downgrade in-place**. Kể cả hạ một patch version không được bảo đảm; data format, metadata, quorum log hoặc feature flags có thể không tương thích. Nếu một node/cluster đã kích hoạt feature flag mà phiên bản cũ không hiểu, node cũ có thể không join lại được.

**Thứ tự quyết định đúng** không phải “thử cài lại phiên bản cũ xem có lên không”, mà là:

1. **STOP THE LINE:** Tạm dừng nâng cấp các node còn lại, giữ quorum và trạng thái hiện có.
2. **PRESERVE EVIDENCE:** Thu logs, version, feature flags, topology và trạng thái queue; không reset/xóa data.
3. **CLASSIFY:** Lỗi config/plugin/TLS/Erlang, mất quorum, lỗi dữ liệu, nâng cấp sai đường hay business SLO suy giảm?
4. **CHOOSE RECOVERY PATH:** Sửa nguyên nhân và tiếp tục trên phiên bản mục tiêu; hoặc dùng blue-green/restore từ bản sao **trước nâng cấp** khi phù hợp.
5. **VALIDATE DATA AND BUSINESS:** Đối soát event ID, publisher confirms, consumer ACK, backlog, DLQ và RPO/RTO.
6. **RESUME ONLY AFTER GATES:** Tiếp tục nâng cấp từng node chỉ khi đã chứng minh cluster và ứng dụng phục hồi.

### Mục tiêu học tập

Sau bài này, học viên cần:

- Giải thích vì sao **rollback traffic** khác **downgrade binary/data directory**.
- Đọc version upgradability, Erlang compatibility, release notes và feature flags.
- Lập backup/restore plan phân biệt **definitions** và **messages**.
- Xây runbook xử lý một node không khởi động, mixed-version cluster và mất quorum.
- Đánh giá khi nào nên **fix-forward**, khi nào chuyển sang **blue-green** hoặc restore có kiểm soát.
- Dùng ứng dụng Spring AMQP có publisher confirms, bounded retries, transactional outbox và idempotent consumers để không biến sự cố nâng cấp thành lỗi nghiệp vụ.
- Thiết kế GO/NO-GO/ABORT gates, quan sát và bài kiểm thử khôi phục có thể lặp lại.

## 2. Các từ “rollback”, “restore” và “downgrade” không đồng nghĩa

| Thuật ngữ | Nghĩa thực tế | Có cần chạy binary cũ trên dữ liệu mới? |
| --- | --- | --- |
| **Pause rollout** | Dừng nâng cấp những node chưa thay đổi, không phá dữ liệu | Không |
| **Fix-forward** | Sửa cấu hình/plugin/Erlang/TLS để node nâng cấp khởi động được trên **phiên bản đích** | Không |
| **Revive maintenance** | Hủy `drain` nếu node vẫn đang chạy, chưa restart | Không |
| **Application rollback** | Đưa ứng dụng Java/consumer về bản code trước đó, nếu schema/event còn tương thích | Không |
| **Traffic rollback (blue-green)** | Chuyển producer/consumer trở lại **cluster blue độc lập** còn lành mạnh | Không, nếu giữ cluster blue nguyên bản |
| **Restore từ pre-upgrade backup** | Tạo lại môi trường từ snapshot hợp lệ được chụp **trước nâng cấp**, đúng phiên bản/identity | Không đọc dữ liệu mới bằng binary cũ; nhưng có RPO/cutover risk |
| **In-place downgrade** | Cài RabbitMQ version thấp hơn lên data directory/cluster đã chạy version cao hơn | **Có — không được RabbitMQ hỗ trợ** |
| **Cluster re-creation** | Tạo cluster mới, import definitions, khôi phục dữ liệu bằng cơ chế được kiểm chứng | Không, nhưng không tự giữ message đã lưu |
| **Reset/force rejoin** | Xóa/rebuild metadata node để join lại | Có thể phá dữ liệu/membership; **không** là rollback an toàn |

**Nguyên tắc:** Nếu muốn quay về code cũ, hãy giữ **một môi trường cũ độc lập và nhất quán** để chuyển traffic, hoặc restore một trạng thái cũ nguyên vẹn theo quy trình được hỗ trợ. Đừng biến data directory đã nâng cấp thành “nơi thử nghiệm” nhiều phiên bản.

## 3. Vì sao RabbitMQ không hỗ trợ hạ phiên bản?

RabbitMQ chính thức nêu rõ **downgrades không được thử nghiệm và không được hỗ trợ**. Một số cặp patch versions có thể tình cờ chạy được, nhưng cũng có patch releases **không thể hạ xuống patch ngay trước**. Vì vậy không thể viết runbook “nếu lỗi thì luôn `apt install rabbitmq-server=OLD`” như một bước rollback bình thường.

### 3.1. Những dạng thay đổi làm old binary không còn đọc được state

- **Feature flags:** Có thể kích hoạt migration metadata/schema; khi đã bật, cờ **không thể tắt**.
- **Metadata/schema format:** Internal database, queue metadata, versioned records và plugin-defined structures có thể đổi.
- **Quorum/stream durable state:** Raft logs, stream segments, indexing/retention, on-disk encoding hoặc migration theo release.
- **Queue semantics:** Optional arguments, delivery-limit, dead-letter handling, feature behavior có thể thay đổi.
- **Plugin/runtime ABI:** Community plugin biên dịch theo version cũ có thể không tương thích; Erlang/OTP và TLS dependencies cũng thay đổi.
- **Mixed-version cluster compatibility:** Một node cũ không nhất thiết hỗ trợ feature flags mà cluster mới đã enable.

Không phải **mọi** lần upgrade đều thay đổi mọi định dạng, nhưng operator không có cơ sở để mặc định binary cũ đọc an toàn state mới.

### 3.2. Hai câu phải ghi rõ trong change ticket

> **“Rollback hỗ trợ” không đồng nghĩa “downgrade binary hỗ trợ”.**

> **Bản snapshot trước upgrade phải được restore với release/identity tương thích, không ghi đè tùy ý lên một member còn đang ở cluster mới.**

Có thể đưa traffic về blue cluster vì blue giữ state độc lập; hành vi đó khác bản chất với yêu cầu 4.2 đọc một volume đã được 4.4 sửa đổi.

## 4. Version upgradability: kiểm tra **đúng đường đi**, không đoán theo số phiên bản

Không phải mọi cặp release series đều cho phép rolling upgrade trực tiếp. Tài liệu RabbitMQ **4.4** có bảng các cạnh được hỗ trợ. Ví dụ:

| Từ release series | Đích | Cách hiểu |
| --- | --- | --- |
| `4.3.x` | `4.4.x` | Có đường rolling được công bố, vẫn phải đọc release notes |
| `4.2.x` | `4.4.x` | Có đường **trực tiếp** theo bảng hiện hành; không bắt buộc phải ghé 4.3 |
| `4.2.x` | `4.3.x` | Có đường trực tiếp |
| `4.1.x` | `4.4.x` | **Không** đi trực tiếp; nâng tới `4.2.x` trước |
| `4.0.x` | `4.4.x` | **Không** đi trực tiếp; nâng tới `4.2.x` trước |
| `3.13.x` | `4.4.x` | **Không** đi trực tiếp; nâng tới `4.2.x` trước |
| `3.13.x` với experimental Khepri | `4.x` | Không dùng đường in-place thông thường; cân nhắc **blue-green** |
| Hai patch trong cùng series (ví dụ `4.2.0 → 4.2.5`) | Cùng series | Có thể bỏ qua patch trung gian, nhưng vẫn đọc release notes |

Bảng trên **mang tính thời điểm của tài liệu RabbitMQ 4.4**, không phải quy luật “luôn phải nâng từng minor” hoặc “mọi hai version bất kỳ đều tương thích”. Khi RabbitMQ công bố release mới, operator phải đọc **Version Upgradability table của release đó**. Ví dụ từ các trang tài liệu cũ có thể đã khác vì bảng hỗ trợ được cập nhật.

### 4.1. Preflight version, Erlang và plugins

```bash
# READ ONLY — chạy với RabbitMQ CLI credentials của cluster LAB.
rabbitmqctl -n rabbit@rmq-a version
rabbitmqctl -n rabbit@rmq-a cluster_status
rabbitmq-diagnostics -n rabbit@rmq-a status
rabbitmq-plugins -n rabbit@rmq-a list -e
rabbitmqctl -n rabbit@rmq-a list_feature_flags
```

`rabbitmqctl version` và `rabbitmq-diagnostics status` giúp kiểm tra RabbitMQ/Erlang runtime; với cụm, phải kiểm tra **mỗi node** để phát hiện đã có mixed version. Plugin output cho biết plugins được bật, nhưng **không chứng minh** plugin tương thích với target: cần xem release notes, plugin vendor và kiểm thử trên clone/staging.

Lập bảng trước khi thay binary:

| Hạng mục | Nguồn sự thật | Gate |
| --- | --- | --- |
| RabbitMQ source/target release | CLI, package/image digest, version matrix | Supported path |
| Erlang/OTP source/target | Node status, compatibility guide | Phiên bản tương thích với target |
| Enabled stable feature flags | `list_feature_flags` | Đủ prerequisites theo target |
| Plugins bundled/third party | `rabbitmq-plugins list`, release notes | Tương thích hoặc có kế hoạch thay |
| Queue types, stream, quorum membership | Management API/CLI | Không có queue unavailable, leaders khỏe |
| App client version | Maven/Gradle BOM của dự án, runtime logs | Không phụ thuộc protocol behavior bị bỏ |
| Disk/schema backups | Snapshot manifest + restore rehearsal | Có điểm phục hồi được xác minh |
| Traffic capacity N-1 | PerfTest/application test và SLO | Đạt publish/ACK/latency trong bảo trì |

**Không đổi Erlang và RabbitMQ theo cảm tính.** Nếu target cần OTP mới, dùng cặp phiên bản được RabbitMQ hỗ trợ; không cài OTP quá mới hoặc quá cũ chỉ vì package manager cho phép.

## 5. Feature flags: “điểm không thể quay lại” ở cluster

Feature flags là cơ chế để các node khác version trong một **đường upgrade được hỗ trợ** chung sống tạm thời. Không phải nút bật/tắt ứng dụng tùy ý.

### 5.1. Những quy tắc bất biến

1. Một feature flag chỉ bật được khi các node còn liên quan **đều hỗ trợ** flag đó.
2. Node cũ không thể join/rejoin cluster nếu nó không hiểu flag đã enable trong cluster.
3. Khi đã enable, **không thể disable** feature flag đó.
4. Một số flags trở thành `required` ở release sau; upgrade có thể bị chặn nếu stable flags từ trước chưa bật.
5. Feature flags không phải công cụ rollback; việc bật có thể kéo theo schema/state migration.

```text
Cluster chạy mixed versions:
  Node A = 4.4.x
  Node B = 4.2.x
  Node C = 4.2.x

Không enable feature flags mới chỉ 4.4.x hỗ trợ
trong khi B/C vẫn cần kết nối lại.

Nếu flag mới được bật sau khi tất cả node đã 4.4.x:
  Bản 4.2.x có thể không đọc hoặc join cluster đó nữa.
  => Không còn "quay lại 4.2" bằng cách cài lại package.
```

### 5.2. Lệnh read-only và lệnh thay đổi có tác động

```bash
# Read-only, xem cờ và trạng thái trên node lab.
rabbitmqctl -n rabbit@rmq-a list_feature_flags
rabbitmqctl -n rabbit@rmq-a list_feature_flags name state

# LỆNH THAY ĐỔI CLUSTER: KHÔNG CHẠY
# khi còn mixed versions hoặc chưa có sign-off.
# rabbitmqctl -n rabbit@rmq-a enable_feature_flag all
```

Với RabbitMQ 4.4, quy trình khuyến nghị **kiểm tra stable flags đã enable trước upgrade** và **enable stable flags mới sau khi toàn cluster upgrade thành công**. Hai thời điểm khác nhau, không mâu thuẫn: prerequisites cũ phải đạt trước, cờ mới chỉ bật khi tất cả nodes hỗ trợ và quyết định giữ version mới đã được phê duyệt.

### 5.3. Vì sao trạng thái flag quan trọng với rollback?

Nếu vừa upgrade xong node đầu tiên và **chưa** kích hoạt flags mới, bạn vẫn **không được mặc định** in-place downgrade node đó là an toàn. Chưa bật flag mới chỉ bỏ đi **một** rào cản; data format, package dependencies và plugin có thể vẫn không tương thích.

Ngược lại, khi stable flags mới đã enable trên toàn cluster, việc đưa binary cũ quay lại có thể **không thể join**, ngay cả khi bạn giữ version package cũ. Vì vậy chỉ bật cờ mới sau khi xác nhận bản upgrade đã ổn định và tổ chức chấp nhận vượt qua mốc đó.

## 6. RPO/RTO và ranh giới khôi phục: xác định trước incident

“Khôi phục nhanh” chưa đủ; phải ghi rõ **khôi phục đến đâu** và **mất tối đa cái gì**.

| Đại lượng | Ví dụ giả định | Phải đo bằng |
| --- | --- | --- |
| `RPO` | Không mất một **business event đã được xác nhận** | Stable event IDs, outbox, confirms, consumer receipts |
| `RTO` | Khôi phục luồng publish/consume trong 15 phút | Từ phát hiện sự cố tới business service đạt SLO |
| Publish confirm p99 | Dưới 300 ms khi hoạt động khỏe | Timer phía producer |
| Processing end-to-end p99 | Dưới 5 giây | Từ event tạo tới DB commit |
| Backlog recovery | Drain backlog trong 10 phút sau incident | Ready/Unacked và incoming/ACK rates |
| Degraded capacity | 80% peak critical workload khi một node down | Test N-1 dưới traffic đại diện |
| Duplicate handling | At-least-once với dedup theo `eventId` | Unique inbox/outbox, audit counts |
| Maximum outage | Ví dụ 20 phút cho luồng không trọng yếu | Business owner phê duyệt |

**Mọi số trong bảng là ví dụ, không phải mục tiêu do RabbitMQ bảo đảm.** Người học phải chọn SLA theo mức quan trọng (thanh toán, thông báo, telemetry) và thử bằng workload thực.

### 6.1. Event nào được coi là “đã an toàn”?

Phân biệt:

- **Event được tạo trong DB/outbox:** event tồn tại trong business database, có thể phát lại khi RabbitMQ lỗi.
- **`basic.publish` được gọi:** producer đã thử gửi, không chứng minh broker đã nhận.
- **Publisher confirm ACK:** broker xác nhận publish theo queue type/durability; cần xử lý `mandatory` returns nếu không route.
- **Consumer delivery:** broker đã giao, nhưng chưa biết DB commit.
- **Consumer ACK:** broker đã ghi nhận client xác nhận delivery; nếu ACK quá sớm vẫn có thể mất business effect.
- **Business commit + inbox:** xác nhận tác dụng phụ nghiệp vụ đã hoàn tất/idempotent.

Kế hoạch restore phải đối soát các mức trên, **không** suy “RabbitMQ queue depth=0 ⇒ không có mất event”.

## 7. Backup trước upgrade: definitions khác messages

Theo tài liệu RabbitMQ, node data directory chứa **definitions** (users, vhosts, queues, exchanges, bindings, policies, runtime parameters) và **message store** (dữ liệu classic/quorum/stream). Chúng có vòng đời và cách restore khác nhau.

| Bản sao | Chứa | Không chứa | Cách dùng |
| --- | --- | --- | --- |
| **Definitions export JSON** | Topology, users, vhosts, permissions, policies… theo định dạng export | **Messages**, quorum logs, stream data | Dựng cluster mới, audit cấu hình, chuẩn bị blue-green |
| **Node data-directory backup** | Definitions và message store cục bộ, tùy phạm vi copy | Không tự chứa toàn bộ dữ liệu phân tán của các members khác | Phục hồi node cùng identity trong phương án được thử nghiệm |
| **Coordinated cluster-level backup/snapshot** | Các node/volumes được giữ trạng thái nhất quán theo quy trình dừng/backup | Không tự đảm bảo exactly-once khi restore thiếu đối soát event | Recovery môi trường từ điểm trước upgrade |
| **Application transactional outbox** | Các business events cần được phát/đã phát theo trạng thái ứng dụng | Không thay thế broker topology/queue logs | Replay an toàn sau sự cố và đối soát |
| **External DR/standby cluster** | Một luồng dữ liệu/metadata được đồng bộ theo giải pháp DR | Không tự bảo đảm RPO=0 nếu replication async hoặc mapping sai | Chuyển traffic khi cluster chính lỗi |

### 7.1. Definitions export chỉ là bước đầu

```bash
# READ-ONLY về mặt nghiệp vụ, nhưng tạo file backup trên host;
# đây là VÍ DỤ cho runbook đã phê duyệt.
rabbitmqctl -n rabbit@rmq-a export_definitions \
  /secure/backup/definitions-pre-upgrade.json

# Xác minh file được lưu trên máy có quyền, mã hóa, checksum,
# phân quyền và lifecycle theo chính sách backup.
```

**Cần chú ý:** Export definitions có thể chứa cấu hình user/credentials hash, policy/URI hoặc runtime parameters nhạy cảm. Không commit nguyên JSON vào Git công khai hoặc chat. Để chuyển definitions sang green cluster, review conflicts, plugin requirements và secrets trước khi import.

**Export definitions không sao lưu messages.** Sau khi import vào cluster mới, các queue/exchange có thể tồn tại nhưng queue **rỗng**.

### 7.2. Node data directory phải nhất quán và giữ nguyên node identity

RabbitMQ 3.8+ lưu dữ liệu theo node identity. Khi restore từ disk, RabbitMQ yêu cầu **đúng cùng node name** như khi backup; nếu có quorum queues hoặc streams thì đổi tên node không được hỗ trợ.

Ví dụ không phải bước thực thi:

```text
Snapshot nguồn:
  RabbitMQ version = 4.2.x
  Erlang node name  = rabbit@rmq-b
  Data directory    = /var/lib/rabbitmq/mnesia/...
  Backup timestamp  = T0 trước upgrade

Restore hợp lệ cần đánh giá:
  Môi trường đích dùng release/OTP tương thích với snapshot T0.
  Node identity vẫn là rabbit@rmq-b.
  Erlang cookie, DNS, peers, cluster metadata đồng bộ theo plan.
  Đã xác minh snapshot thật sự nhất quán và message data đủ.
  Không đưa bản sao cũ vào cụm đang xử lý dữ liệu mới tùy tiện.
```

**Không copy thư mục message store từ một node đang chạy rồi xem là snapshot nhất quán.** RabbitMQ cảnh báo snapshot trên node đang chạy có thể không nhất quán; sao lưu messages yêu cầu node **được dừng**. Với cluster có replicated queues, coordinated backup có thể cần dừng cả cluster theo quy trình đã được kiểm thử để tránh sai lệch/duplicates giữa replicas.

**Không trộn** volume snapshot từ T0 của node B với A/C đang ghi dữ liệu T1 sau upgrade rồi coi đó là “cluster rollback an toàn”. Raft/metadata và lịch sử confirm có thể khác nhau; phải restore/rebuild theo **kế hoạch cluster-level** nhất quán và test trước.

## 8. Phân biệt restore pre-upgrade với “downgrade” đang cấm

Ví dụ:

```text
Trước upgrade (T0):
  Blue cluster A/B/C đều dùng RabbitMQ 4.2.x
  Có bản snapshot hợp lệ của các nodes/definitions tại T0

Sau upgrade (T1):
  Node B đã boot 4.4.x và có thể đã ghi metadata/log mới
  A/C vẫn dùng 4.2.x
  Traffic vẫn tới cluster

SAI:
  Cài lại binary 4.2 lên data directory T1 của B, chạy thử.

ĐÚNG CÓ ĐIỀU KIỆN:
  1. Ưu tiên fix-forward B trên 4.4.x, giữ A/C hoạt động.
  2. Nếu cần phục hồi về trạng thái T0:
     chọn môi trường cô lập/khôi phục được phê duyệt,
     dùng snapshot T0 đầy đủ, node names tương ứng,
     xác định RPO/replay trong khoảng T0–T1,
     đối soát dữ liệu và chỉ sau đó mới cutover traffic.
  3. Hoặc dùng blue-green độc lập từ trước để chuyển traffic
     về Blue, theo kế hoạch fencing/outbox/cutover.
```

Đường “restore T0” có thể **mất các message/event broker nhận sau T0** nếu không có outbox/replay; do đó không được tuyên bố đạt RPO=0 chỉ nhờ có snapshot. Với dữ liệu kinh doanh, cần danh sách event IDs, confirmed publishes, business commits và policy replay/dedup rõ ràng.

**Điểm quyết định:** Nếu chưa có backup đã kiểm thử và không có đường blue-green, operator có thể chỉ còn **fix-forward** và phục hồi node/cluster đúng version, thay vì thử hạ phiên bản không được hỗ trợ.

## 9. Runbook chung: “stop the line” trước khi làm thay đổi thêm

Một sự cố nâng cấp cần được điều phối như **incident** chứ không phải tiếp tục một script đã lên lịch bất kể kết quả.

### 9.1. Các mốc trạng thái và quyết định

```mermaid
flowchart TD
    A["Rolling upgrade gặp lỗi"] --> STOP["STOP: không nâng node tiếp theo"]
    STOP --> E["Thu evidence, giữ logs/volumes/versions"]
    E --> Q{"Quorum và business traffic còn an toàn?"}
    Q -->|"Không"| P0["P0: bảo vệ dữ liệu, giữ node còn sống, ưu tiên khôi phục quorum"]
    Q -->|"Có"| P1["Giữ mixed-version window ngắn; đo capacity N-1"]
    P0 --> CAUSE["Phân loại root cause"]
    P1 --> CAUSE
    CAUSE --> F{"Có thể fix-forward trên target?"}
    F -->|"Có"| FF["Sửa config/plugin/OTP/TLS; restart target node"]
    F -->|"Không"| DR{"Có blue-green hoặc verified pre-upgrade restore?"}
    DR -->|"Blue-green"| BG["Fencing & traffic switch tới blue"]
    DR -->|"Backup"| REST["Cô lập, restore trạng thái T0, replay/đối soát"]
    DR -->|"Không"| ESC["Escalate vendor/SRE; tránh thử downgrade hoặc reset"]
    FF --> VERIFY["Quorum, confirms, ACK, event IDs, RPO/RTO, SLO"]
    BG --> VERIFY
    REST --> VERIFY
    VERIFY --> G{"Đủ recovery gates?"}
    G -->|"Không"| STOP
    G -->|"Có"| CLOSE["Quyết định tiếp tục rollout hoặc kết thúc incident"]
```

**Stop the line** bao gồm:

1. **Không nâng node kế tiếp**; không chạy batch restart/rollout song song.
2. Không bật thêm feature flags mới hoặc thực hiện schema migration khác.
3. Không xóa pod/PVC, data directory, queue hoặc cluster member để “làm sạch”.
4. Không thử cài binary cũ trực tiếp lên state mới.
5. Giữ các nodes còn khỏe phục vụ traffic trong capability budget, hoặc thực hiện backpressure có kiểm soát.
6. Chỉ thay đổi LB/routing/publisher retry theo quy trình có owner và có metric xác nhận.
7. Ghi lại exact package/image digest và thời điểm từng node bắt đầu chạy version nào.

### 9.2. Runbook command: đọc trạng thái, không làm thay đổi

```bash
# Chạy từ host có RabbitMQ CLI credentials hợp lệ, vào CLUSTER LAB.
rabbitmqctl -n rabbit@rmq-a cluster_status
rabbitmq-diagnostics -n rabbit@rmq-a status
rabbitmq-diagnostics -n rabbit@rmq-a check_running
rabbitmq-diagnostics -n rabbit@rmq-a check_local_alarms
rabbitmqctl -n rabbit@rmq-a list_feature_flags
rabbitmq-plugins -n rabbit@rmq-a list -e

# Trên node target B, nếu Erlang/RabbitMQ còn có thể liên lạc:
rabbitmq-diagnostics -n rabbit@rmq-b status
rabbitmqctl -n rabbit@rmq-b cluster_status

# Trên Linux host có systemd:
sudo systemctl status rabbitmq-server
sudo journalctl -u rabbitmq-server --since "30 minutes ago"
```

**Lưu ý:** Một số lệnh CLI sẽ fail nếu Erlang VM hoặc RabbitMQ app chưa lên; đó cũng là **bằng chứng**, không có nghĩa được phép reset. Nếu B chết hoàn toàn, lấy systemd/container logs từ host, kiểm tra disk, permissions, config, OTP và environment trước.

### 9.3. Tập thông tin tối thiểu cần thu

| Bằng chứng | Lý do |
| --- | --- |
| Source và target RabbitMQ/Erlang version, plugin builds | Phát hiện sai compatibility path |
| `list_feature_flags` trên nodes còn chạy | Biết đã vượt điểm không quay lại chưa |
| Cluster membership, partitions và quorum status từng queue | Không để lỗi một node biến thành outage toàn cụm |
| Pending quorum/stream replica sync | Không dừng thêm node khi chưa sync |
| Memory/disk alarms và IO latency | Phân biệt startup error do resource |
| Node log 10–30 phút trước/sau lỗi | Xác định exception ngay thời điểm startup/migration |
| RabbitMQ configs, certs, secrets **metadata** | Phát hiện cấu hình/TLS/cookie đổi nhầm |
| PVC/PV/disk identity, snapshot timestamps | Xác nhận data dir không bị mount sai |
| Client connection errors, confirm timeouts, redeliveries | Đánh giá tác động ứng dụng |
| Outbox/inbox counts và event IDs | Đối soát RPO/duplicate |
| Change diff và sequence từng bước | Biết thao tác nào thực sự đã diễn ra |

Không đưa password, Erlang cookie, OAuth tokens, private keys hoặc payload nhạy cảm vào incident chat/log. Có thể lưu fingerprint, hash hoặc metadata cần thiết.

## 10. Nhánh A: node mới không khởi động sau upgrade

Ví dụ B vừa đổi image/package sang target 4.4.x, A/C vẫn khỏe. **Ưu tiên fix-forward** nếu lỗi có thể sửa được mà không cần thay đổi durable state một lần nữa.

### 10.1. Phân loại lỗi startup

| Log/triệu chứng | Nguyên nhân khả dĩ | Điều tra trước khi sửa |
| --- | --- | --- |
| OTP version incompatible / unsupported | Erlang ngoài dải hỗ trợ của RabbitMQ target | Compatibility guide, OTP thực tại runtime |
| Plugin failed to load / undefined function | Plugin bên thứ ba không hợp ABI hoặc bị gỡ | Plugin vendor release, plugin list, dependency |
| Invalid rabbitmq.conf / unknown configuration variable | Setting đổi/bị loại, lỗi cú pháp | Config diff với release notes |
| TLS cert expired / CA unknown | Chứng chỉ hết hạn, SAN/CA không đúng | Certificate metadata, keystore/paths/permissions |
| Erlang cookie mismatch / node cannot join | Cookie hoặc node name không nhất quán | So hash/secret ref, DNS, longname |
| Data directory not writable | User/permissions/PVC mount/SELinux | Filesystem permissions, PV mount; không chown bừa |
| Disk full/IO errors | Không còn free space hoặc volume/backend lỗi | `df`, IOPS, kernel logs, storage metrics |
| Feature flag unsupported/required | Bật cờ khi còn node cũ hoặc thiếu prerequisites | `list_feature_flags` và version matrix |
| Cluster metadata/queue error | Mismatch quorum state, network partition, stale snapshot | Queue-specific quorum, node logs, escalate |
| Memory allocation failure/OOMKilled | Container RAM/host thiếu, watermark config | cgroup limits, node memory, restart history |

**Đừng mặc định mọi lỗi startup là “dữ liệu hỏng do upgrade”**. Rất nhiều sự cố xuất phát từ cấu hình, Erlang, plugin, certificate, filesystem permission hoặc Kubernetes Secret.

### 10.2. Quy trình fix-forward an toàn

1. Giữ A/C hoạt động và đo quorum theo từng critical queue.
2. Xác nhận B **không cần** cho đa số của queue hiện tại trước khi thao tác tiếp.
3. Đọc logs, tìm **lỗi đầu tiên** chứ không chỉ các exception phụ xuất hiện sau nó.
4. So target RabbitMQ/OTP/third-party plugin/config với release notes và staging.
5. Sửa **một biến cấu hình** đã được xác minh; giữ nguyên data directory và node identity.
6. Khởi động lại B trên **cùng target release** theo service manager/Operator được hỗ trợ.
7. Xác minh B rejoin cluster, queue replicas sync, leaders và app traffic bình thường.
8. Quan sát trong cửa sổ đủ dài; không upgrade C cho đến khi B đã hoàn toàn khỏe.
9. Nếu lỗi tái diễn, dừng và chuyển nhánh escalation/DR thay vì lặp restart vô hạn.

**Không dùng `rabbitmqctl reset`/`forget_cluster_node`/xóa PVC** như cách sửa nhanh cho mọi lỗi join. Các lệnh đó có thể làm mất durable state hoặc tác động cluster metadata, chỉ thuộc **runbook phục hồi thành viên** riêng và đã được phê duyệt.

### 10.3. Một ví dụ sai và đúng

```text
Sai:
  B không start với 4.4
  -> apt remove rabbitmq-server
  -> apt install version 4.2
  -> chạy lại trên /var/lib/rabbitmq/mnesia đã mở bằng 4.4

Đúng:
  B không start với 4.4
  -> giữ A/C, dừng rollout
  -> kiểm tra lỗi "plugin X compiled for version 4.2"
  -> thay plugin bản hỗ trợ 4.4 hoặc tạm vô hiệu plugin
     chỉ khi tính năng/plugin đó không thiết yếu và đã được duyệt
  -> khởi động B với 4.4
  -> verify quorum, message flow và SLO
```

Không tự vô hiệu auth/TLS/feature thiết yếu chỉ để RabbitMQ start được; cần đánh giá tính năng đó có đang phục vụ ứng dụng không.

## 11. Nhánh B: mixed-version cluster còn chạy nhưng SLO suy giảm

Một số node đã chạy target version, số còn lại đang chạy source version. **Mixed-version chỉ được phép tạm thời trong upgrade path hỗ trợ**, không nên kéo dài thành cấu hình production cố định.

### 11.1. Các nguyên nhân thường gặp

- Chênh lệch CPU/disk/memory giữa bản mới và cũ.
- Queue leaders bị dồn trên hai nodes còn lại sau drain.
- Client reconnect vào ít nodes hơn, gây memory/disk alarm.
- Plugin hoặc management API response khác version làm monitoring/script lỗi.
- Quorum election/replica sync chậm khiến publisher confirms p99 tăng.
- Consumer retry/redelivery tăng do connection close.
- Third-party plugin chỉ hỗ trợ một phần tổ hợp mixed version.
- Traffic burst trùng với maintenance khiến capacity N-1 không đủ.

### 11.2. GO/NO-GO theo SLO

| Chỉ số | Khi đạt có thể tiếp tục | Khi fail phải dừng |
| --- | --- | --- |
| Majority mỗi quorum/stream | Đủ online members và trạng thái ổn | Queue unavailable, partition |
| Publisher confirmed/s | Đáp ứng critical workload, không backlog outbox vô hạn | Pending confirms/timeouts kéo dài |
| Consumer ACK/business success/s | Phục hồi theo SLO | Business success giảm, duplicate side effect |
| Queue Ready/Unacked | Ổn định hoặc drain đúng kế hoạch | Backlog tăng quá budget |
| Redelivery/DLQ | Spike ngắn có giải thích, không hot loop | Redelivery liên tục, DLQ tăng |
| Memory/disk alarms | Không có alarm bất thường | Publisher bị block/resource exhaustion |
| CPU/network/disk degraded | Có headroom | Nút khác gần bão hòa, không đủ N-1 |
| App p95/p99 & error rate | Trong giới hạn nghiệp vụ | Timeout/error vượt mức phê duyệt |

**Nếu SLO fail nhưng quorum vẫn khỏe**, chưa chắc phải chuyển sang DR: có thể sửa load balancer, config client, shard distribution, resource limits hoặc plugin trên phiên bản mới. Nhưng vẫn **không được upgrade node tiếp theo** trước khi có GO gate.

### 11.3. Có thể “quay lại node chưa upgrade” bằng cách nào?

Trong rolling upgrade, việc **ngừng tiếp tục** để giữ các nodes cũ chưa upgrade là hành động an toàn về quy trình. Nó **không** cho phép cài bản cũ lên node đã nâng cấp.

Nếu có thể phục hồi B bằng fix-forward, hãy làm trên target release. Nếu bắt buộc phục hồi **toàn cluster về old release**, cần thiết kế **blue-green** hoặc **full consistent pre-upgrade restore**, không cố gắng reverse rolling upgrade trên live data.

**Không dùng feature flags mới** để giải quyết một lỗi mixed-version nếu còn old nodes và chưa xác nhận tương thích; điều này có thể làm các old nodes không join lại được.

## 12. Nhánh C: mất quorum, partitions hoặc queue unavailable

Đây là tình huống ưu tiên **bảo toàn data và majority**, không phải rollback version.

### 12.1. Nhìn đúng quorum

Với quorum queue ba members, cần đa số **2/3** online. Nếu một member A down và member B đang nâng cấp, chỉ C còn online thì queue không còn quorum. Nhưng cluster-level `cluster_status` có thể vẫn liệt kê nodes online theo cách không nói được toàn bộ trạng thái từng queue.

```bash
# Read-only, chạy từ node đang hoạt động trong CLUSTER LAB.
rabbitmqctl -n rabbit@rmq-c cluster_status
rabbitmq-diagnostics -n rabbit@rmq-c check_local_alarms
rabbitmq-queues -n rabbit@rmq-c quorum_status -p orders orders.work

# Khi cần kiểm tra một node có thể tạm dừng hay không:
rabbitmq-diagnostics -n rabbit@rmq-c \
  check_if_node_is_quorum_critical
```

Lệnh `quorum_status` cần điều chỉnh tên vhost/queue theo thực tế và help của tool đang chạy. Nếu sử dụng stream, dùng `rabbitmq-streams stream_status` và checks tương ứng.

### 12.2. Thứ tự xử lý khi mất majority

1. **Dừng rollout/evictions**, không dừng thêm nodes.
2. Xác định chính xác member/leader nào thiếu, disk/VM/network nào lỗi.
3. Ưu tiên phục hồi **node có durable data và identity cũ** theo hướng được hỗ trợ, không reset.
4. Kiểm tra version/OTP/feature flags; node phục hồi phải tương thích với cluster hiện tại.
5. Chờ quorum queue/stream replica synchronization, đo `Ready/Unacked` và confirm/ACK.
6. Chỉ cân nhắc node replacement/replica reconfiguration theo runbook RabbitMQ riêng nếu không thể phục hồi member cũ, đã đánh giá RPO và được phê duyệt.
7. Nếu quá mức RTO và không thể có quorum, kích hoạt kế hoạch DR/blue-green theo ràng buộc RPO.

**Không thực hiện “force bootstrap quorum” hoặc xóa replica member tùy tiện** khi đang thiếu majority. Các thao tác thay đổi membership có thể khiến tổn thất dữ liệu nghiêm trọng hoặc làm cluster không nhất quán.

### 12.3. Lệnh “quorum-critical” không đủ cho mọi queue

`check_if_node_is_quorum_critical` giúp đánh giá liệu dừng node ảnh hưởng majority của các thành phần liên quan, **không thay** kiểm tra disk, classic queue availability, leader placement, client reconnect, network capacity hay business success.

## 13. Nhánh D: lỗi chỉ ở ứng dụng sau nâng cấp RabbitMQ

Có trường hợp broker/queue hoàn toàn khỏe nhưng người dùng báo mất đơn hàng hoặc latency tăng.

### 13.1. Những lỗi phổ biến ở client/integration

| Triệu chứng | Giả thuyết | Điều tra |
| --- | --- | --- |
| App `ACCESS_REFUSED` | Vhost/user/permission hoặc auth mechanism đổi | User rights, TLS, app Secret |
| `PRECONDITION_FAILED` khi declare queue | Optional args/type khác, app tự declare topology cũ | Spring `RabbitAdmin`, broker definitions |
| Consumer không recover | Listener container config/restart, endpoint chỉ một node | App logs, host list, connection factory |
| Publish confirmed nhưng queue không nhận | Routing key/binding thay đổi, mandatory return bị bỏ qua | Exchange, bindings, returned messages |
| Message duplicate sau reconnect | Publisher retry mơ hồ hoặc unacked redelivery | Stable event ID, inbox/outbox |
| ACK thấp, Unacked cao | DB/API chậm, prefetch lớn, thread pool kẹt | JDBC/Hikari pool, processing p99 |
| DLQ tăng sau upgrade | Retry/delivery-limit/dead-letter semantics đổi | Effective policy, broker version, x-death |
| Classic queue unavailable khi node down | Không có HA replication classic mirror trên 4.x | Queue type, owning node, plan migrate |
| Metrics dashboard thiếu series | Plugin/API metric name/labels đổi | Exporter, Management API, monitoring config |

**Đừng vội rollback RabbitMQ binary khi chỉ application configuration sai.** Trong nhiều trường hợp, sửa version BOM/Spring listener, policy hoặc routing và redeploy app đủ để phục hồi mà không chạm durable broker data.

### 13.2. App rollback cũng có điều kiện

Ứng dụng cũ có thể không hiểu **schema event mới** hoặc DB migration đã xảy ra. Vì vậy application rollback an toàn phải đánh giá:

- Message payload schema compatibility.
- Consumer idempotency và transaction/inbox version.
- RabbitMQ publisher confirm/ACK behavior.
- API contracts, secrets và TLS.
- Cấu hình exchange, queue type, mandatory routing, requeue/DLQ policy.

Không dùng “rollback app” như lời hứa không mất message nếu producer/event schema đã thay đổi không tương thích.

## 14. Nhánh E: Blue-green là lối quay traffic, không phải hạ binary

**Blue-green** có hai cluster **tách biệt**:

- **Blue:** Cluster hiện tại còn nguyên phiên bản cũ và vẫn có thể phục vụ.
- **Green:** Cluster mới đã dựng trên RabbitMQ target version, schema topology được đồng bộ và test.
- Ứng dụng kết nối tới một trong hai cluster theo kế hoạch migration/failover.

Đây là chiến lược RabbitMQ đánh giá rất an toàn cho nâng cấp khó/không hỗ trợ rolling hoặc có yêu cầu safety cao, đổi lại **tạm dùng thêm hạ tầng**.

### 14.1. Vì sao rollback blue-green dễ hơn về mặt version?

```mermaid
flowchart LR
    SRC["Business DB / Outbox"] --> ROUTER["Publisher routing / traffic switch"]
    ROUTER -->|"Blue path, OLD version"| BLUE[("Blue RabbitMQ cluster")]
    ROUTER -->|"Green path, NEW version"| GREEN[("Green RabbitMQ cluster")]
    BLUE --> BC["Blue consumers"]
    GREEN --> GC["Green consumers"]
    BC --> DB["Idempotent business DB"]
    GC --> DB
    CTRL["Change controller"] -. "fence one active writer path" .-> ROUTER
```

Khi Green lỗi, ta chuyển applications về **Blue vẫn đang dùng old binary và old data format**. Không yêu cầu đọc durable state của Green bằng old RabbitMQ. Đó chính là ranh giới an toàn hơn so với in-place downgrade.

**Nhưng rollback traffic không tự rollback dữ liệu**: Event đã publish/consume thành công trên Green có thể không nằm ở Blue. Nếu chuyển ngược mà bỏ qua những event ấy, có thể tạo mất message nghiệp vụ. Phải dùng fencing, drain/transfer messages, outbox replay và idempotency có kiểm soát.

### 14.2. Kế hoạch chuyển Blue → Green trước khi incident

1. Deploy Green độc lập với node identities, volumes, network và credentials riêng.
2. Import/khai báo definitions tương thích, xác minh exchanges, bindings, queues, vhosts, users, DLX và policies.
3. Kiểm thử publisher confirms, consumer ACK, backlog, DLQ, quorum health và SLO trên Green.
4. Chọn cơ chế **di chuyển message đang nằm ở Blue**: queue federation, Shovel, controlled drain/replay hoặc dừng ứng dụng ngắn để chuyển.
5. Định nghĩa thứ tự migrate **consumers** và **publishers** theo chiến lược: tài liệu RabbitMQ trình bày phương án consumers → drain → publishers.
6. Dùng `eventId` và đối soát số events đã commit/consumed ở hai phía.
7. Chỉ chuyển hẳn khi Green đủ capacity, data lineage và producer confirms ổn định.
8. **Không decommission Blue ngay** nếu chính sách rollback window vẫn còn mở.

**Không đồng thời bật Shovel và Federation cho cùng message path** khi chưa hiểu ordering/duplicate; tài liệu RabbitMQ cảnh báo chúng có thể chuyển message song song, gây lệch thứ tự.

### 14.3. Kế hoạch Green → Blue khi Green nâng cấp thất bại

```text
T0: Blue healthy, Green newly deployed; outbox/event IDs được theo dõi.
T1: Một phần consumers đã sang Green.
T2: Green lỗi: confirm p99 tăng, một số queues unavailable.

Recovery:
  1. Đóng băng migration, ngăn producers mới đi Green.
  2. Đảm bảo một authoritative publisher route; tránh dual-active
     nếu nghiệp vụ không có dedup/ordering tương ứng.
  3. Xác định message/event đã thành công ở Green,
     message còn tồn tại, message đang in-flight.
  4. Chọn phương án drain/transfer/replay hợp lệ về Blue,
     xử lý events bị mơ hồ qua outbox.
  5. Mở Blue consumers/publishers theo cutover gate.
  6. Đối soát event IDs, DB commits, duplicates, DLQ.
  7. Giữ Green cô lập để forensic, không xóa ngay.
```

**Fencing:** Nếu cả Blue và Green cùng nhận writes không được kiểm soát, split-brain ở **tầng ứng dụng** có thể xảy ra ngay cả khi mỗi RabbitMQ cluster nội bộ vẫn khỏe. Traffic switch phải có rõ ràng **writer epoch/owner**, không chỉ đổi DNS rồi kỳ vọng tất cả TCP connections cũ ngắt ngay.

### 14.4. Điều kiện để rollback Blue khả thi

- Blue **chưa bị xóa/decommission**, còn đủ disk/CPU và có topology/credentials hợp lệ.
- Đã xác minh cách kết nối lại Blue từ Java/Spring consumers/producers.
- Có cách chuyển/replay message từ Green hoặc outbox để RPO đạt hợp đồng.
- Consumer idempotent cho event xử lý ở cả hai cluster; không tạo double charge/double send.
- Có plan ordering theo business key nếu yêu cầu; concurrent bridge có thể reorder.
- Có test thực tế cho “chuyển ngược” trước khi cần dùng.

Không ghi “Blue-green cho rollback tức thời, RPO=0” khi chưa có những điều kiện này.

## 15. Khôi phục từ snapshot T0 khi không thể fix-forward

Khôi phục pre-upgrade backup là một **disaster recovery operation** có thể gây downtime và mất dữ liệu phát sinh sau snapshot. Nó **không** phải lệnh “downgrade broker đang chạy”.

### 15.1. Điều kiện tiên quyết

- Backup definitions **và** message data phù hợp với RPO đã xác định.
- Đã diễn tập restore trên môi trường cô lập, kiểm tra checksum và khả năng startup.
- Biết exact RabbitMQ/Erlang versions, plugins, feature flags, node names, Erlang cookie, namespace/hostnames và volume layout tại **T0**.
- Có đầy đủ snapshot của thành viên cần thiết theo chiến lược cluster-level; không trộn backup của B với A/C còn đang chạy tại T1.
- Có cách **tắt đường ghi vào cluster lỗi** trong lúc restore/cutover (fencing), tránh producer tiếp tục publish vào địa chỉ cũ.
- Có nguồn replay những event từ T0 đến T1, hoặc business chấp nhận RPO tương ứng.
- Có bảo mật secret/vault, network isolation và owner phê duyệt recovery.

### 15.2. Mẫu runbook khôi phục có kiểm soát

| Pha | Hành động | Gate để đi tiếp |
| --- | --- | --- |
| 0 — Freeze | Dừng rollout, fence publish vào môi trường sẽ restore, bảo tồn logs/PVC | Không còn nguồn ghi không kiểm soát |
| 1 — Inventory | Chốt source snapshot ID, T0, versions, node names, queues, quorum/stream memberships | Snapshot đủ và checksum hợp lệ |
| 2 — Isolate | Tạo mạng/cluster recovery **cô lập**, không trùng endpoints với cụm đang phục vụ | Không có split-brain hai cluster cùng hostname |
| 3 — Restore | Phục hồi node/cluster từ backup **T0 nhất quán**, cùng node names và software tương thích | Các node boot không error |
| 4 — Reconcile | Kiểm tra vhosts, queues, exchanges, policies, quorum/streams, plugin state | Definitions và durable state hợp lệ |
| 5 — Replay | Phát lại event thiếu từ outbox/nguồn nghiệp vụ theo ID ổn định | Không mất event ngoài RPO; duplicate idempotent |
| 6 — Smoke | Publisher confirms, mandatory returns, consumer ACK, DLQ, business commit | End-to-end và quorum PASS |
| 7 — Cutover | Đổi authoritative endpoint/traffic sang recovered cluster, giám sát | Không có dual writers, RTO/SLO PASS |
| 8 — Audit | Ghi message/event gaps, downtime, checksum, incident timeline | Được owner và SRE ký duyệt |

**Không tự chạy lệnh copy/snapshot trên production từ ví dụ này.** Quy trình backup messages trên RabbitMQ phụ thuộc queue type, replica state và volume backend; phải tham khảo tài liệu và dùng hệ thống backup đã được thử nghiệm.

### 15.3. Restore không giống replay

- **Restore:** Khôi phục dữ liệu RabbitMQ về **trạng thái T0**, có thể bao gồm những message đã được ACK sau T0 nhưng hiện lại trong snapshot. Điều này có thể gây **duplicate delivery**.
- **Replay:** Phát lại các business events còn thiếu/không rõ kết quả từ outbox/event store sau T0. Có thể sinh ra **message trùng event ID** với message đã được restore.
- **Reconcile:** Đối soát từ business ledger/inbox, khẳng định mỗi tác dụng phụ nghiệp vụ chỉ được áp một lần.

Đối với thanh toán, **không** dựa vào “queue depth sau restore” để quyết định có charge khách hàng lần nữa. Dùng transaction/ledger và idempotency keys ở các hệ thống phía sau.

### 15.4. Ghi nhớ ràng buộc node identity

Theo hướng dẫn RabbitMQ 4.4, restore từ on-disk backup chỉ được hỗ trợ với **đúng cùng node name**. Quorum queues và streams không hỗ trợ đổi tên node khi restore như một tiện ích di chuyển dữ liệu. K8s Pod identity, PVC mapping, `RABBITMQ_NODENAME`, Erlang cookie, DNS và cluster peer discovery phải cùng kế hoạch, không chỉ thay RabbitMQ image tag.

Nếu mục đích là chuyển cluster sang **tên node/region mới**, blue-green với import definitions và migration/replay ở tầng messaging có thể phù hợp hơn việc copy on-disk snapshot sang identity khác.

## 16. RabbitMQ trên Kubernetes: lỗi rolling image và giới hạn “kubectl rollback”

Trên Kubernetes, Cluster Operator quản lý `RabbitmqCluster`, StatefulSet, Pods, Services và PVC. Nâng phiên bản RabbitMQ thông thường thay `spec.image` của `RabbitmqCluster` (theo tài liệu/phiên bản đang dùng), Operator reconcile StatefulSet và Kubernetes rolling update Pod.

**Hạ image tag không đồng nghĩa rollback an toàn.** Nếu Pod đã boot phiên bản mới và dùng PVC cũ, việc đổi image về tag cũ vẫn bắt nó đọc **durable state mới**, tức có thể là **downgrade in-place không hỗ trợ**.

### 16.1. Lệnh read-only nên dùng khi rollout lỗi

```bash
# Chỉ đọc trạng thái, không thay đổi resources.
kubectl -n messaging-lab get rabbitmqcluster rabbit-prod -o yaml
kubectl -n messaging-lab get statefulset
kubectl -n messaging-lab get pods -o wide
kubectl -n messaging-lab get pvc
kubectl -n messaging-lab get poddisruptionbudgets

# Thay rabbit-prod-server-2 bằng Pod target thật.
kubectl -n messaging-lab describe pod rabbit-prod-server-2
kubectl -n messaging-lab logs rabbit-prod-server-2 \
  -c rabbitmq --previous --tail=200

# Khi cần xem StatefulSet template/image:
kubectl -n messaging-lab get statefulset rabbit-prod-server -o yaml
```

Pod/StatefulSet names, container name và namespace chỉ là ví dụ. Phải `kubectl get` để xác minh tên thật và xem event logs. `--previous` chỉ có dữ liệu khi container đã restart và logs còn được lưu.

### 16.2. Triệu chứng và giải pháp không phá PVC

| Triệu chứng | Điều cần kiểm tra | Điều **không** nên làm ngay |
| --- | --- | --- |
| Pod `ImagePullBackOff` | Registry/tag/digest, imagePullSecret, proxy | Gỡ PVC hoặc đổi version ngẫu nhiên |
| Pod `CrashLoopBackOff` | RabbitMQ config, OTP, plugin, cookie, TLS, storage | Đổi image về old binary trên new data |
| Pod `Pending` | PVC binding, zone, affinity, storage quota | Force delete PV/PVC |
| Pod `Terminating` dài | `preStop` chờ quorum và grace period | `--force --grace-period=0` để bỏ qua check |
| StatefulSet rollout đứng | Pod readiness, quorum sync, Operator errors | Đổi StatefulSet trực tiếp trái ownership |
| Pod chạy nhưng Queue unavailable | Members/leader/quorum riêng của queue | Kết luận ổn chỉ vì Pod Running |
| Operator mới làm Pod restart ngoài ý muốn | Release notes và reconcile PodSpec changes | Tự đổi CRD/Operator liên tục |
| Metrics biến mất sau upgrade | Exporter/plugin/service monitor | Hạ binary khi có thể sửa dashboard |

Cluster Operator có thể cập nhật defaults hoặc PodSpec qua từng release, và **nâng Cluster Operator** khác với **nâng RabbitMQ broker image**. Một số phiên bản Cluster Operator cần rolling restart các RabbitmqCluster Pods; phải đọc release notes Operator riêng.

### 16.3. Điều khiển Operator khi cần “freeze”

RabbitMQ Cluster Operator có nhãn `rabbitmq.com/pauseReconciliation=true` để tạm dừng reconciliation của một `RabbitmqCluster`. Đây là **công cụ break-glass có điều kiện**, không phải rollback dữ liệu.

```bash
# CHỈ MINH HỌA, CÓ THAY ĐỔI CONTROL PLANE, LAB/CHANGE APPROVAL:
kubectl -n messaging-lab label rabbitmqclusters rabbit-prod \
  rabbitmq.com/pauseReconciliation=true

# Resume sau khi đã rõ root cause và lên kế hoạch:
kubectl -n messaging-lab label rabbitmqclusters rabbit-prod \
  rabbitmq.com/pauseReconciliation-
```

**Cảnh báo:** Khi pause reconciliation, Operator không khôi phục các child resources bị xóa và bỏ qua các thay đổi đến CR. Điều đó làm tăng rủi ro khi cluster đang lỗi. Chỉ dùng khi hiểu rõ phiên bản Operator, có owner và kế hoạch resume; không mặc định chạy label này cho mọi incident.

Đặc biệt, **không dùng lệnh này để che một StatefulSet đang rolling bằng cách đổi đi đổi lại image tag**. Trước tiên lưu trạng thái và điều tra root cause.

### 16.4. PreStop, quorum gate và graceful termination

Theo RabbitMQ Cluster Operator, preStop có thể chạy `rabbitmq-upgrade await_online_quorum_plus_one` để chờ thời điểm node tắt mà không mất quorum. Nếu rollout dừng ở một Pod lâu, lý do có thể là **quorum safety gate** đang chờ chứ không phải Kubernetes “bị treo”.

- Không force kill Pod khi check đang báo mất quorum.
- Không cho phép hai pods mang quorum members dừng đồng thời nếu thiếu đa số.
- Kiểm tra `terminationGracePeriodSeconds` và PDB; grace quá ngắn có thể bỏ qua guardrail.
- Không xoá PVC để “tạo pod sạch” khi log chưa phân tích.

**Hướng đúng:** phục hồi member/replica bị lỗi, fix-forward config trên target version, hoặc kích hoạt DR/blue-green theo plan; không hạ image trên PVC đã được phiên bản mới sử dụng.

## 17. Java/Spring AMQP: chống mất/nhân đôi event khi chuyển phiên bản

Một lần broker rolling upgrade sẽ ngắt connections trên từng node. RabbitMQ Java clients và Spring AMQP có cơ chế recovery, nhưng chúng **không bảo đảm tự replay an toàn mọi publish chưa confirm**.

### 17.1. Configuration ví dụ cho Spring Boot 3.5

```yaml
spring:
  rabbitmq:
    addresses: "rmq-a.internal.example:5671,rmq-b.internal.example:5671,rmq-c.internal.example:5671"
    virtual-host: orders
    username: orders-app
    password: PLACEHOLDER_INJECT_FROM_VAULT
    ssl:
      enabled: true
    requested-heartbeat: 30s
    connection-timeout: 5s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 2
        default-requeue-rejected: false
```

**Chỉ là baseline mẫu:** TLS certificate/CA/hostname validation phải được cấu hình đúng, không đưa password vào repo. `addresses` giúp client chọn node khi **tạo connection mới**; không bảo đảm không có downtime và không tự di chuyển một TCP connection đang mở. Heartbeat, prefetch, concurrency chỉ điều chỉnh theo workload thực.

`default-requeue-rejected=false` có thể làm message không được requeue và bị drop nếu không có DLX. Chỉ dùng khi retry/DLQ policy đã được xác minh hoặc business chấp nhận loại message. Trong production, quán triệt ACK sau business commit.

### 17.2. Transactional outbox cần làm gì khi broker fail?

Producer nghiệp vụ không nên chỉ:

```java
// Chưa đủ an toàn khi broker upgrade / connection loss.
rabbitTemplate.convertAndSend("orders.events",
    "orders.created", payload);
```

Lệnh gửi trả về không chứng minh đã nhận publisher confirm. Nếu cluster mất connection sau khi đã lưu message nhưng trước khi client nhận confirm, producer không biết message được nhận chưa. Retry có thể tạo duplicate.

**Mô hình được khuyến nghị:**

1. Trong **cùng database transaction** ghi business record và `outbox_event(event_id, payload, status=PENDING)`.
2. Outbox worker đọc event chưa được confirmed.
3. Publish persistent message có `messageId/eventId` ổn định.
4. Theo dõi `CorrelationData.getFuture()`, ACK/NACK/timeout và mandatory returns.
5. Chỉ đánh dấu outbox CONFIRMED khi có confirm ACK và không có return.
6. Khi lỗi/timeout, giữ event để retry **cùng ID**, với backoff/window hữu hạn.
7. Consumer dùng inbox/unique constraint và transaction để xử lý một tác dụng phụ dù có nhiều AMQP messages.

### 17.3. Ví dụ publisher theo dõi kết quả confirm

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OutboxPublisher {
    private final RabbitTemplate template;
    private final OutboxRepository outbox;

    public OutboxPublisher(
            RabbitTemplate template,
            OutboxRepository outbox) {
        this.template = template;
        this.outbox = outbox;
    }

    public void publish(OutboxEvent event) {
        CorrelationData cd = new CorrelationData(event.id());
        cd.getFuture().whenComplete((confirm, error) -> {
            if (error != null || confirm == null || !confirm.isAck()) {
                outbox.markRetryableIfNotConfirmed(event.id());
                return;
            }

            if (cd.getReturned() != null) {
                outbox.markRetryableIfNotConfirmed(event.id());
                return;
            }

            outbox.markConfirmedIdempotently(event.id());
        });

        try {
            template.convertAndSend(
                "orders.events", "orders.created",
                event.payload(),
                message -> {
                    message.getMessageProperties().setMessageId(event.id());
                    return message;
                },
                cd);
        } catch (RuntimeException e) {
            outbox.markRetryableIfNotConfirmed(event.id());
        }
    }
}
```

`OutboxRepository` và `OutboxEvent` là **abstractions do ứng dụng tự cung cấp**, không phải Spring APIs có sẵn. Logic `markRetryableIfNotConfirmed` và `markConfirmedIdempotently` phải dùng transaction/CAS để callback tới muộn không ghi đè trạng thái confirmed. Ví dụ chưa có scheduler, timeout futures, bounded in-flight, locking outbox row, metrics hay dead-letter review, nên **không production-ready**.

Đặc biệt, callback phía ứng dụng có thể bị gián đoạn khi process chết. **Không chỉ chờ future mãi**: durable outbox record và timeout scan giúp worker xử lý sự kiện chưa được xác nhận sau restart.

### 17.4. Consumer idempotent và ACK sau commit

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersConsumer {
    private final OrderService service;

    public OrdersConsumer(OrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work")
    public void consume(String payload) {
        service.processAndCommitIdempotently(payload);
        // Spring AUTO: container ACK sau khi method trả thành công.
    }
}
```

Service nghiệp vụ tự cài đặt cần **parse eventId**, ghi unique inbox + business side effect trong **một DB transaction**, commit trước khi return. Nếu commit xong nhưng connection với RabbitMQ mất trước consumer ACK, message có thể được giao lại; lần sau inbox nhận ra đã xử lý và listener vẫn ACK delivery mới.

**Không tự cho rằng** RabbitMQ 4.4 hay Spring có exactly-once end-to-end. Quorum + confirms + consumer ACK là nền tảng mạnh cho at-least-once delivery; exactly-once *business effect* chỉ đạt theo các ràng buộc idempotency/transaction bên ngoài broker.

## 18. Monitoring và bằng chứng phục hồi sau nâng cấp thất bại

Incident chỉ có thể coi là hồi phục khi **broker health và kết quả nghiệp vụ** đồng thời đạt. Một node `Running` hoặc queue `messages_ready=0` chưa đủ.

### 18.1. Dashboard tối thiểu theo thời gian

| Panel | Số đo | Ý nghĩa khi recovery |
| --- | --- | --- |
| RabbitMQ/Erlang version per node | Package/image digest, `status` | Biết node nào old/new/mixed |
| Cluster members, partitions, alarms | Running nodes, memory/disk alarms | Còn quorum và không bị resource block |
| Quorum queue/stream members/leader | Queue-specific member status | Phát hiện queue unavailable dù node online |
| Publish confirmed/s, p99 | Correlated confirm ACK/NACK/timeout | Producer đang hoàn tất broker handoff |
| Mandatory returns/unroutable | Returned/drop counters | Route sai sau import definitions hay migration |
| Consumer ACK/s | Queue message ack counters | Delivery đã được consumer xác nhận |
| Business completed/s | DB commit/counter phía app | Luồng đơn hàng thật đã phục hồi |
| Ready và Unacked | Queue depth gauges | Backlog và in-flight delivery thay đổi |
| Redeliver/s, retry và dedup | Redelivery + app duplicate records | Ảnh hưởng reconnect/restore |
| DLQ length and ingress | Dead-letter rates, poison messages | Lỗi nghiệp vụ hoặc policy đổi |
| Outbox pending age/count | DB outbox metrics | Publisher đang bị kẹt hay backlog chưa phát |
| p95/p99 end-to-end + timeout | App timers/trace | SLO thật có đạt không |
| Disk/RAM/CPU/Network | Host/node/PVC/cgroup | Sức tải degraded/mixed-version |
| Pod restarts, Operator logs | Kubernetes control plane | Root cause ở image/volume/control plane |

**Đừng đánh đồng** ACK rate với business success: nếu ứng dụng ACK trước DB commit hoặc bỏ qua lỗi, queue có thể trống dù tác dụng phụ chưa đúng. Đối soát event IDs và trạng thái DB.

### 18.2. RabbitMQ Management API và Prometheus

```bash
# Management API (read only), ví dụ trên broker lab có account chỉ đọc.
# Default vhost "/" phải URL encode thành %2F.
curl --fail --silent --show-error -u monitor \
  https://rabbit-admin.internal.example:15671/api/overview

curl --fail --silent --show-error -u monitor \
  https://rabbit-admin.internal.example:15671/api/queues/%2F/orders.work
```

Thông số hữu ích trong HTTP API: `message_stats.publish`, `message_stats.ack`, `message_stats.redeliver`, `messages_ready`, `messages_unacknowledged`, `consumers`. Một số fields có thể không xuất hiện khi không có hoạt động; phải xử lý missing theo semantics exporter.

Ví dụ Prometheus detailed metrics (cần chọn đúng family và không double-count cluster-wide metrics):

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_acked_total[5m])
)
```

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_redelivered_total[5m])
)
```

```promql
sum by (vhost, queue) (
  rabbitmq_detailed_queue_messages_ready
)
```

`messages_ready` là **gauge**, không dùng `rate(messages_ready[5m])`. Với cluster nhiều nodes, cần kiểm tra từng metric node-local hay cluster-wide và labels thực trước khi sum.

### 18.3. Timeline phục hồi cần lưu

```text
T0   Chụp pre-upgrade snapshot/definitions và baseline.
T1   Drain node B, client connections chuyển sang A/C.
T2   B start với target version, gặp lỗi startup.
T3   Stop rollout, phát incident, giữ A/C còn quorum.
T4   Sửa root cause / quyết định chuyển blue-green / restore T0.
T5   Queue/stream quorum khỏe, publisher confirms hồi phục.
T6   Consumer ACK và business success đạt SLO.
T7   Backlog/outbox drain, event ID đối soát xong.
T8   Incident closed, evidence và follow-up đã lưu.
```

Tính riêng:

- **Time to detect (TTD):** T2 → T3.
- **Time to broker recovery:** T2 → T5.
- **Time to business recovery:** T2 → T6.
- **Backlog recovery time:** T2/T6 → T7 theo định nghĩa.
- **RPO gap:** Số business events bị thiếu vĩnh viễn sau replay/restore, nếu có.

Không lấy “Pod restart sau 5 giây” làm RTO nếu consumer mất 20 phút mới drain được outbox và backlog.

## 19. Bảng quyết định: tiếp tục, fix-forward, failover hay restore?

| Trạng thái thực | Quyết định đề xuất | Điều kiện an toàn |
| --- | --- | --- |
| Một node 4.4 lỗi plugin, hai node 4.2 khỏe và có quorum | **Pause + fix-forward** node mới | Plugin tương thích, không phá durable state |
| Một node không khởi động do thiếu disk | Pause, xử lý storage/resource | Không xóa volume; quorum còn an toàn |
| Upgrade path bị khai báo sai từ đầu | Stop, đọc matrix; cân nhắc **blue-green** | Không cố ép mixed-version trái hỗ trợ |
| Feature flag mới bật khi vẫn còn old nodes | Stop; không thử tắt flag | Escalate/DR; old nodes có thể không rejoin |
| Quorum mất majority | P0 data-safety, phục hồi member/DR | Không reset/force membership |
| Broker khỏe, app listener lỗi config | App-level fix/rollback | Event schema & transaction compatible |
| Green cluster không đạt p99, Blue vẫn khỏe và có replay plan | **Traffic rollback** qua Blue | Writer fencing + message transfer/replay |
| Có consistent T0 snapshots, mất cluster, business chấp nhận RPO | **Isolated restore** từ T0 | Same identity/version, replay events thiếu |
| Không có blue-green, không có valid backup, target node fail | Fix-forward/escalate vendor | Không mạo hiểm in-place downgrade |
| Mọi node new version khỏe, stable flags mới đã bật | Hoàn tất upgrade; rollback chỉ theo DR/blue-green | Không đưa old binary vào cluster |
| Đã có confirm ACK nhưng business chưa thành công | Điều tra consumer/outbox/inbox | Không purge/replay mù quáng |
| Backlog tăng nhưng node health bình thường | Xem consumer/DB/lưu lượng | Không mở rộng broker mù quáng |

### 19.1. Năm điều kiện STOP tuyệt đối trong một runbook mẫu

1. **Mất majority** của một queue/stream phục vụ dữ liệu quan trọng.
2. **Uncertain data safety:** Không có cách xác định trạng thái publish/restore mà nghiệp vụ không chấp nhận mất event.
3. **Unsupported version path hoặc downgrade:** Các node cần cluster với version/flag không tương thích.
4. **Không còn khả năng rollback/fix-forward được kiểm chứng:** Backup không đọc được hoặc Blue đã bị decommission quá sớm.
5. **Không đủ SLO/capacity:** N-1 cluster bị memory/disk alarm, producer/consumer không thể phục hồi.

Trong các trường hợp này, người trực change phải **dừng quy trình theo kế hoạch**, kích hoạt incident/DR, chứ không chạy phần còn lại của script và đánh dấu xanh.

### 19.2. Khi nào được bật feature flags mới?

Một **gate riêng sau upgrade**, không phải bước mặc định trước mọi node restart:

- Tất cả nodes chạy đúng target release.
- Cluster/queues/streams khỏe, không partitions/resource alarms.
- Client/apps đạt SLO qua soak period được thống nhất.
- Snapshot/DR/blue-green strategy đã xét đến trạng thái feature flags mới.
- Owner đồng ý vượt mốc không thể quay về old binary/old node.
- Bật stable flags theo hướng dẫn target release và kiểm tra trạng thái sau.

Việc **chưa bật flags mới** trong mixed-version window không tự làm downgrade được hỗ trợ. Nhưng **bật quá sớm** có thể cắt đường rejoin của old nodes.

## 20. Tám bài thực hành khôi phục (chỉ trên môi trường lab)

Các bài này yêu cầu **cluster hoặc Docker/Kubernetes lab hoàn toàn cô lập**, volumes disposable, backup test có thể xóa và client dùng tài khoản test. **Không** làm mất quorum, cố tình làm hỏng data directory, sửa feature flags hoặc cắt network trên production/shared cluster.

### Bài A — Viết version matrix trước khi nâng

1. Lấy RabbitMQ/Erlang versions trên ba nodes lab.
2. Ghi target RabbitMQ và phiên bản Erlang được hỗ trợ.
3. Mở version upgradability table của **target release**.
4. Liệt kê mọi intermediate release bắt buộc, plugin constraints và stable flags prerequisites.
5. Đánh dấu GO/NO-GO khi thiếu bất kỳ thông tin nào.

**Đạt:** Không suy 4.1 → 4.4 trực tiếp nếu matrix yêu cầu qua 4.2; phân biệt source/target/patch với version khác.

### Bài B — Đọc feature flags và xác định điểm không quay lại

1. Chạy `rabbitmqctl list_feature_flags` trước upgrade.
2. Tạo bảng supported/enabled/required theo release docs.
3. Mô phỏng trên giấy một mixed-version cluster (A new, B/C old).
4. Phân tích vì sao enable flag mới chưa supported trên old nodes sẽ ngăn rejoin.
5. **Không** bật feature flags thật chỉ để thử hạ phiên bản.

**Đạt:** Giải thích được vì sao flag enabled không thể disable và không dùng downgrade như rollback.

### Bài C — Backup definitions và giới hạn restore

1. Tạo topology lab có một exchange, quorum queue, binding, user/permission.
2. Xuất definitions JSON trên broker lab, lưu có checksum và quyền hạn chế.
3. Kiểm tra nội dung có những resource nào và có **không** chứa message payload.
4. Tạo **cluster khác hoàn toàn** trong lab, import definitions qua CLI/Topology Operator phù hợp.
5. Xác minh queue được tạo nhưng không có message store gốc nếu chưa chuyển dữ liệu.
6. Không xem việc export/import definitions như full recovery.

**Đạt:** Phân biệt definitions recovery với message recovery, hiểu dữ liệu nhạy cảm trong backup.

### Bài D — Fail one node nhưng giữ quorum, diễn tập fix-forward

1. Cụm lab ba nodes với quorum queue ba members; xác minh replica sync.
2. Chuẩn bị lỗi **cấu hình vô hại** ở node được nâng (ví dụ chọn plugin test không tương thích trong môi trường disposable).
3. Drain/stop/restart một node theo runbook; quan sát startup error.
4. Dừng nâng nodes còn lại, thu logs/versions/feature flags.
5. Sửa cấu hình trên **target release**, không thay binary về old trên new data.
6. Khởi động node, kiểm tra cluster membership, queue quorum, confirms và ACK.
7. Ghi TTD, TTR, backlog impact và p99.

**Đạt:** Có evidence cho fix-forward và không mất quorum/không can thiệp data directory.

### Bài E — Mixed-version và capacity budget

1. Trên một **supported rolling path**, đưa một node lab lên version target.
2. Giữ hai nodes chưa nâng trong khoảng đo có giới hạn.
3. Gửi traffic đại diện, theo dõi leaders, CPU/disk, confirms, ACK, p99, queue lag.
4. Cố tình giảm capacity consumer test thay vì phá broker để mô phỏng SLO fail.
5. Dừng rollout, phục hồi capacity, chỉ tiếp tục khi GO gates đạt.
6. Không enable flags mới khi cluster còn old nodes.

**Đạt:** Không đồng nhất “cluster up” với “business recovered”.

### Bài F — Restore pre-upgrade snapshot trên môi trường cô lập

1. Trên lab disposable, chuẩn bị điểm backup T0 nhất quán theo tài liệu.
2. Ghi RabbitMQ/Erlang versions, node names, cookie references và volume IDs tại T0.
3. Tạo một số event mới sau T0 với IDs có thể đối soát.
4. Khôi phục snapshot **vào môi trường cô lập**, đúng identity/version và theo quy trình lab.
5. So message/event IDs được giữ tại T0 với events phát sau T0.
6. Replay sự kiện thiếu từ outbox và kiểm tra duplicate handling.
7. Tính RPO thực; **không** kết luận RPO=0 chỉ vì RabbitMQ lên lại.

**Đạt:** Có report rõ trạng thái T0/T1 và bù dữ liệu sau restore.

### Bài G — Blue-green rollback drill

1. Dựng hai RabbitMQ clusters lab **độc lập**, khác endpoint/volume.
2. Đồng bộ topology, tạo queue test và consumer idempotent.
3. Publish lên Blue, chuyển consumers → Green bằng kế hoạch transfer được kiểm chứng.
4. Chuyển publishers sang Green, tạo một số events có stable IDs.
5. Giả lập Green **không đạt SLO** bằng cách dừng consumer test (không phá dữ liệu broker).
6. Fence new publishes tới Green, di chuyển/replay events chưa hoàn tất về Blue.
7. Chuyển traffic về Blue, kiểm tra mọi event ID chỉ có một business side effect.
8. Đối soát backlog/returns/duplicates/RTO.

**Đạt:** Hiểu traffic rollback khác downgrade, giải thích được vì sao phải kiểm soát dual writers.

### Bài H — Kubernetes failed rolling image nhưng không phá PVC

1. Trên RabbitMQ Cluster Operator lab, pin image digest/versions, ghi Pod/PVC identities.
2. Quan sát một rolling update được phép và preStop/quorum gates.
3. Gây lỗi **cấu hình dễ đảo ngược** khiến Pod mới không Ready.
4. Thu logs, StatefulSet/PVC/CR status và đưa rollout vào trạng thái dừng theo quy trình.
5. Sửa config trên target image và cho Pod phục hồi, không dùng `kubectl delete pvc` hoặc hạ image trên new data.
6. Xác minh replica catch-up, consumer recovery, publisher confirms và data IDs.
7. Viết bản báo cáo sự cố có owner, root cause và rollback/DR decision.

**Đạt:** Phân biệt app/Operator reconciliation rollback với broker durable state compatibility.

## 21. Checklist và câu hỏi tự kiểm tra

### 21.1. Checklist trước khi ký GO upgrade

- [ ] Có exact source/target RabbitMQ versions và **supported upgrade path** theo tài liệu đúng release.
- [ ] Đã xác minh Erlang/OTP compatibility, plugin version, release notes và deprecated features.
- [ ] Stable feature flags cần có trước upgrade đã enabled, nhưng **chưa** bật flags mới khi còn mixed-version nodes.
- [ ] Không có network partition, memory/disk alarms hoặc queue/stream unavailable.
- [ ] `check_if_node_is_quorum_critical` và replica synchronization checks đạt.
- [ ] Biết queue types, replica members và mức N-1 capacity của từng workload quan trọng.
- [ ] Có snapshot/data directory backup nhất quán và **restore rehearsal** phù hợp.
- [ ] Có definitions export, bảo vệ hashes/secrets và xác minh import compatibility.
- [ ] Có event ID/outbox/inbox để đối soát publish mơ hồ và duplicates.
- [ ] Biết rõ rollback **application**, rollback **traffic**, restore **T0**, và **downgrade** khác nhau.
- [ ] Blue cluster hoặc DR được giữ nguyên nếu chiến lược rollback yêu cầu.
- [ ] Có quy tắc fencing để tránh Blue/Green cùng trở thành nguồn ghi không kiểm soát.
- [ ] Mỗi node upgrade có checkpoint: healthy node, quorum, reconnect, confirm/ACK, business SLO.
- [ ] Có điểm dừng rollout, escalations, change owner và liên hệ khẩn cấp.
- [ ] Không có automation nào “nếu lỗi thì đổi binary về version cũ trên same PVC”.
- [ ] Feature flag enablement sau upgrade có **approval gate** riêng.

### 21.2. Checklist khi đang phục hồi lỗi

- [ ] **Stop rollout**: không nâng/dừng node tiếp theo.
- [ ] Lưu logs, version, time, active queues, event IDs và snapshots; không ghi đè evidence.
- [ ] Không thực hiện `reset`, `forget_cluster_node`, xóa queue, data directory hoặc PVC tùy tiện.
- [ ] Đánh giá majority/quorum riêng cho critical queues và streams.
- [ ] Đo publisher confirm timeout/return, consumer redelivery và business success.
- [ ] Phân loại root cause: config, OTP/plugin, volume, network, feature flag, quorum, client.
- [ ] Xác định **fix-forward** có thể làm được trên target version không.
- [ ] Nếu cần DR, xác minh backup T0/Blue khả dụng **trước khi fence và chuyển traffic**.
- [ ] Không cùng lúc để Blue và Green nhận authoritative writes mà thiếu hợp đồng dual-write/dedup.
- [ ] Sau restore/replay, đối soát event IDs, outbox/inbox, DB commits và RPO.
- [ ] Theo dõi RTO tới lúc **business success** phục hồi, không chỉ node Running.
- [ ] Đóng incident khi đã có phê duyệt và các SLO ổn định trong nhiều cửa sổ đo.

### 21.3. Những sai lầm phổ biến

| Sai lầm | Vì sao nguy hiểm | Thay thế |
| --- | --- | --- |
| “Chỉ lùi 4.4.1 về 4.4.0 thôi mà” | RabbitMQ không hỗ trợ downgrade kể cả patch | Fix-forward hoặc blue-green/restore T0 |
| Roll back Docker image trên PVC mới | Old binary có thể đọc new durable state không được | Giữ target image, sửa config hoặc phục hồi backup cô lập |
| Xóa Pod/PVC rồi tạo lại | Có thể mất quorum logs, metadata và messages | Phân tích startup/quorum, recovery có plan |
| Copy message store khi node đang chạy | Snapshot có thể không nhất quán | Dừng node/cluster theo hướng dẫn backup |
| Chỉ export definitions rồi công bố có full backup | Definitions không có messages | Phân loại backup message/data và outbox |
| Restore B T0 vào A/C T1 | Raft/cluster metadata có thể không tương thích | Cluster-level restore nhất quán, có diễn tập |
| Bật flags mới khi còn node old | Old node có thể không rejoin; flag không thể tắt | Chỉ bật sau toàn cluster upgrade thành công |
| Tiếp tục nâng nodes vì một node lỗi nhưng A/C vẫn up | Có thể mất majority hoặc N-1 capacity | Stop, quorum checks và SLO gates |
| Bỏ qua client confirm timeout khi drain | Publish trạng thái mơ hồ gây lost/duplicate event | Outbox, retry cùng eventId, dedup |
| Tin Blue có đủ mọi Green messages | Traffic rollback không tự chuyển message | Fencing + bridge/drain/replay/reconcile |
| Chỉ kiểm tra Pod/cluster Running | Business processing/queue quorum có thể lỗi | Queue members + confirms + ACK + DB success |
| Dùng `rabbitmqctl reset` để “fix join” | Xóa state/membership cục bộ | Root cause + member recovery runbook |
| Bỏ qua release notes và plugin compatibility | Runtime code/config/OTP có thể lỗi | Supported matrix + staging exercise |
| Hạ phiên bản mà không đọc feature flags | Schema/cluster compatibility không thể đảo | Kiểm tra flags và DR strategy |
| Không lưu incident timeline | Không biết phát sinh lost events ở pha nào | T0–T8, event IDs, logs, raw metrics |

### 21.4. Câu hỏi tự kiểm tra

1. Vì sao rollback traffic và downgrade binary là hai thao tác khác nhau?
2. RabbitMQ có hỗ trợ chính thức hạ phiên bản kể cả giữa các patch releases không?
3. Vì sao không cài RabbitMQ cũ lên data directory đã được RabbitMQ mới mở?
4. Một RabbitMQ node mới không start, bước đầu tiên đối với các nodes khác là gì?
5. “Fix-forward” nghĩa là gì và phù hợp với những lỗi nào?
6. Ví dụ version path `4.2.x → 4.4.x` khác `4.1.x → 4.4.x` theo RabbitMQ 4.4 ở đâu?
7. Vì sao phải xem đúng version upgradability matrix của target release?
8. Erlang/OTP và community plugins ảnh hưởng kế hoạch recovery thế nào?
9. Vì sao feature flags không phải công cụ cấu hình tùy ý?
10. Khi nào có thể bật stable feature flags mới?
11. Một feature flag đã bật có thể tắt để cho node cũ join lại không?
12. Chưa enable feature flags mới có làm downgrade in-place trở thành được hỗ trợ không?
13. Vì sao `rabbitmqctl export_definitions` chưa phải full backup?
14. Backup definitions có thể chứa dữ liệu nhạy cảm nào?
15. Data directory backup cần giữ điều kiện gì về node name khi restore?
16. Vì sao snapshot message store trên node đang chạy có nguy cơ không nhất quán?
17. Tại sao restore backup của riêng node B T0 vào A/C T1 có thể sai?
18. RPO và RTO khác nhau thế nào trong sự cố upgrade?
19. Publisher nhận confirm ACK có chứng minh consumer đã commit DB không?
20. Vì sao publisher mất connection trước confirm ACK có trạng thái mơ hồ?
21. Outbox và inbox unique constraint giảm rủi ro gì khi replay sau restore?
22. Nếu DB commit rồi consumer ACK mất, RabbitMQ có thể làm gì?
23. Trên quorum queue ba replicas, khi còn hai online thì có thể dừng thêm một node không?
24. Vì sao cluster_status healthy chưa đủ chứng minh mọi queue đều phục vụ?
25. Những log nào có thể giúp phân biệt lỗi OTP, plugin, TLS và disk?
26. Vì sao không dùng `rabbitmqctl reset` như một bước sửa lỗi startup thông thường?
27. Khi nào cần xem Pod `CrashLoopBackOff`, PVC và StatefulSet thay vì chỉ RabbitMQ logs?
28. Vì sao `kubectl rollout undo` hoặc đổi image tag có thể là downgrade bị cấm?
29. RabbitMQ Cluster Operator pause reconciliation giúp gì và có rủi ro gì?
30. Điều gì xảy ra nếu preStop đang chờ quorum mà ta force-delete Pod?
31. Blue-green có ưu điểm gì so với rolling upgrade khi rollback là yêu cầu chính?
32. Vì sao Blue cluster phải được giữ lại cho tới khi hết rollback window?
33. Fencing authoritative writers trong blue-green giải quyết vấn đề gì?
34. Vì sao chuyển Green → Blue cần xử lý event đã hoàn tất hoặc còn trên Green?
35. Queue federation và Shovel khi chạy đồng thời có thể tác động ordering thế nào?
36. Restore T0 và replay event T0–T1 có thể gây duplicate ở đâu?
37. Làm sao đo RPO gap bằng business event IDs?
38. Vì sao p99 tính trên chỉ các event thành công có thể đẹp giả khi timeout tăng?
39. Khi nào phải STOP THE LINE dù broker còn hai nodes chạy?
40. Những metric nào giúp chứng minh consumer đã thực sự phục hồi?
41. Vì sao một lỗi `PRECONDITION_FAILED` ở Spring có thể xuất hiện sau upgrade?
42. Nếu publisher confirms ổn nhưng user chưa nhận đơn hàng, phải điều tra lớp nào?
43. Tại sao phải xem config changes/plugin differences trước khi coi state đã hỏng?
44. Điều kiện nào cho phép đánh dấu GO để tiếp tục nâng node tiếp theo?
45. Điều kiện nào phải đạt trước khi bật flags mới và đóng change ticket?

## 22. Tài liệu tham khảo chính thức

- [RabbitMQ 4.4 — Upgrading RabbitMQ; supported paths, downgrades, maintenance](https://www.rabbitmq.com/docs/upgrade)
- [RabbitMQ 4.4 — Rolling (in-place) Upgrade](https://www.rabbitmq.com/docs/rolling-upgrade)
- [RabbitMQ 4.4 — Feature Flags](https://www.rabbitmq.com/docs/feature-flags)
- [RabbitMQ 4.4 — Blue-Green Deployment](https://www.rabbitmq.com/docs/blue-green-upgrade)
- [RabbitMQ 4.4 — Backup and Restore](https://www.rabbitmq.com/docs/backup)
- [RabbitMQ 4.4 — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions)
- [RabbitMQ 4.4 — Erlang Version Requirements](https://www.rabbitmq.com/docs/which-erlang)
- [RabbitMQ — RabbitMQ and Erlang Compatibility Matrix](https://www.rabbitmq.com/docs/which-erlang)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Network Partitions](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — rabbitmqctl CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — rabbitmq-diagnostics CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8)
- [RabbitMQ — Upgrading Kubernetes Operators](https://www.rabbitmq.com/kubernetes/operator/upgrade-operator)
- [RabbitMQ — Using RabbitMQ Cluster Kubernetes Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [RabbitMQ — Kubernetes Operator Overview](https://www.rabbitmq.com/kubernetes/operator/operator-overview)
- [Spring Boot — AMQP Messaging](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — Connection Recovery](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Kubernetes — StatefulSet Rolling Updates](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes — Pod Lifecycle and Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
