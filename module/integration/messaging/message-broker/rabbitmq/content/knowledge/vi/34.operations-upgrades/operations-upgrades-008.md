# Feature flags và điều kiện nâng cấp qua các phiên bản

Giả sử một cụm RabbitMQ ba node đang chạy `4.2.x`, xử lý đơn hàng qua exchange, quorum queue và Spring AMQP. Bạn muốn nâng cấp lần lượt từng node lên `4.4.x` mà không ngừng toàn hệ thống. Node đầu tiên đã được thay image và khởi động, nhưng log báo **required feature flag chưa bật**, không thể tham gia lại cluster. Ngay cả khi container mới chạy được, một thao tác bật flag quá sớm cũng có thể khiến các node phiên bản cũ **không thể rejoin**. Đây không phải lỗi Kubernetes scheduler hay chỉ là thiếu package: đó là **vấn đề tương thích trạng thái và giao thức giữa các phiên bản RabbitMQ**.

Bài thuộc chương **Vận hành và nâng cấp** của module RabbitMQ, giải thích **feature flags**, ranh giới **compatible/unsupported/required**, điều kiện nâng cấp qua từng release series, thứ tự bật flags, xử lý chuyển đổi **Mnesia → Khepri**, vai trò của Erlang/OTP và plugins, cùng runbook rolling upgrade hoặc blue-green migration. Ví dụ gắn với RabbitMQ trên VM/Docker/Kubernetes, quorum queues, publisher confirms, consumer ACK, retry/DLQ, Java Client và Spring AMQP.

> **Nguyên tắc an toàn:** Feature flags không phải công tắc cấu hình tùy thích. Khi một flag đã bật, RabbitMQ **không hỗ trợ tắt**. Phải xác minh **đường nâng cấp được hỗ trợ**, **flags ổn định của release nguồn**, **cluster health/quorum**, **Erlang/plugins tương thích**, **backup/DR** và **khả năng rollback** *trước khi* thay binary hoặc image. Sau khi **toàn bộ nodes** lên release đích và cluster ổn định, mới bật các stable flags mới của release đích.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao RabbitMQ có feature flags khi một cluster tạm thời chạy **nhiều release versions** trong rolling upgrade.
2. Phân biệt các trạng thái `enabled`, `disabled`, `unsupported` và mức trưởng thành `experimental`, `stable`, `required`.
3. Đọc kết quả `rabbitmqctl list_feature_flags`, xác định thiếu flags cần bật và dự đoán lý do node từ chối khởi động/rejoin.
4. Hiểu vì sao `rabbitmqctl enable_feature_flag all` bật **stable**, không tự bật **experimental** flags, và hành động này **không thể rollback bằng disable**.
5. Tra bảng **supported upgrade paths** thay vì giả định mọi release series đều nâng cấp trực tiếp tới bản mới nhất.
6. Lập upgrade gate theo thứ tự **preflight → enable source stable flags → rolling node-by-node → validate → enable target stable flags**.
7. Biết tại sao từ `4.2 → 4.3+` cần đặc biệt kiểm tra `khepri_db`; khi nào cluster `3.13 + experimental Khepri` phải **blue-green**.
8. Tách **RabbitMQ broker version**, **Erlang/OTP version**, **third-party plugins**, **client libraries** và **Kubernetes Operator version** thành những yêu cầu tương thích riêng.
9. Viết checklist CLI, tiêu chí giữ/rollback, quan sát publisher confirms/consumer ACK, queue member health và alarms.
10. Thiết kế lab/diễn tập với dữ liệu giả, phân biệt “quay lại image cũ” với một **rollback thực sự khả thi**.

## 2. Feature flag là gì, và vì sao RabbitMQ cần nó?

Trong một rolling upgrade, sẽ có thời điểm cluster gồm các node chạy **phiên bản cũ và mới** cùng lúc:

```mermaid
flowchart TB
  subgraph C["RabbitMQ cluster — rolling upgrade"]
    A["rabbit@a — phiên bản cũ"]
    B["rabbit@b — phiên bản mới"]
    D["rabbit@c — phiên bản cũ"]
  end
  A <-->|"Protocol/metadata compatibility"| B
  D <-->|"Protocol/metadata compatibility"| B
  F["Feature flags chung\nGiữ behavior tương thích giữa nodes"] -.-> A
  F -.-> B
  F -.-> D
```

Một bản phát hành có thể thêm định dạng metadata, thay protocol semantics hoặc tối ưu queue/stream. Nếu node mới sử dụng ngay một hành vi mà node cũ **không hiểu**, cluster có thể không truyền dữ liệu hoặc bầu leader an toàn. **Feature flag subsystem** là cách các node thống nhất tính năng/hành vi nào đã có thể dùng chung trong giai đoạn mixed-version.

| Nếu không có feature flags | Khi dùng feature flags đúng |
|---|---|
Node mới bật ngay protocol/metadata mới, node cũ không hiểu | Node mới giữ behavior tương thích khi flag mới chưa bật |
Khó làm rolling upgrade không dừng cả cluster | Có thể thay từng node trong **supported upgrade path** |
Không phân biệt “đã có code” với “được phép dùng code mới” | `supported` nhưng `disabled` nghĩa code đã có, behavior chưa bật |
Quản trị khó biết điểm nào không thể quay về release cũ | Bật flag tạo **irreversible compatibility boundary** rõ |

**Nhưng:** Không phải thay đổi nào cũng được bọc trong feature flag. Release notes có thể chứa **breaking changes, deprecations, protocol changes, plugin API changes** cần migration riêng. Bởi vậy “flags đủ” là điều kiện **cần**, chưa phải điều kiện **đủ** cho một nâng cấp an toàn.

## 3. Trạng thái enabled, disabled, unsupported

Khi chạy:

```bash
rabbitmqctl list_feature_flags
```

Các trạng thái quan trọng:

| State | Ý nghĩa | Có thể bật ngay? |
|---|---|---|
| `enabled` | Feature flag đang bật trên cluster theo state được trả về | Không cần bật lại |
| `disabled` | Code/feature có thể được hỗ trợ nhưng chưa kích hoạt | **Chỉ khi mọi nodes hỗ trợ**, cluster healthy và đã duyệt |
| `unsupported` | Ít nhất một node trong cluster **không biết/hỗ trợ** flag | **Không thể bật** cho đến khi tương thích |

Lệnh liệt kê chi tiết (theo CLI hiện hành):

```bash
rabbitmqctl -q --formatter pretty_table list_feature_flags \
  name state stability provided_by desc doc_url
```

Trong đó:

- `name`: tên flag, ví dụ `khepri_db` trong các release có hỗ trợ.
- `state`: enabled/disabled/unsupported.
- `stability`: required/stable/experimental.
- `provided_by`: RabbitMQ core hay một plugin cung cấp flag.
- `desc`, `doc_url`: mô tả và link tham chiếu. Một số flags chỉ có ý nghĩa ở release nhất định.

**Lưu ý:** Output không cố định giữa `3.13`, `4.0`, `4.2` và `4.4`. Tên flags từng bị **graduated thành required**, được gộp hoặc bỏ khỏi danh sách khi compatibility code không còn cần. Không đối chiếu thuần túy số lượng dòng của hai release để kết luận hỏng.

### Ví dụ output giả lập

```text
name                     state         stability    provided_by
some_existing_flag       enabled       required     rabbit
some_new_stable_flag     disabled      stable       rabbit
newer_release_flag       unsupported   stable       rabbit
experimental_demo_flag   disabled      experimental rabbit
```

Các tên `some_*` và `experimental_demo_flag` **chỉ minh họa trạng thái, không phải flags tồn tại thật**. Trong mixed-version cluster, một flag do node mới biết nhưng node cũ không biết sẽ có thể hiện `unsupported`. Đừng chạy enable theo ví dụ tên giả.

## 4. Mức trưởng thành: experimental, stable và required

| Mức | Định nghĩa vận hành | Cách xử lý |
|---|---|---|
| **Experimental** | Tính năng mới/thử nghiệm, có thể không tương thích cho production/upgrade | Không tự bật; đọc riêng release docs và thử trong lab |
| **Stable** | Được hỗ trợ và nên bật sau khi **mọi cluster node** nâng cấp xong | Review tác động + enable trong cửa sổ được duyệt |
| **Required** | Tính năng/behavior đã thành yêu cầu của release; compatibility code cũ có thể đã xóa | Phải bật trong **release nguồn** trước khi đi lên release yêu cầu |

RabbitMQ không cam kết một flag luôn trở thành required sau đúng một hoặc hai versions. Do đó **không viết công thức “skip hai minor releases cũng được nếu chỉ cần enable all”**. Dùng **bảng supported upgrade path hiện hành** cộng release notes.

### Vòng đời điển hình

```mermaid
flowchart LR
  N["Release N\nfeature introduced stable\n(thường disabled sau upgrade)"] --> E["Cluster đã nâng hết N\noperator enables stable flag"]
  E --> T["Release N+1 hoặc sau\nflag có thể graduate required"]
  T --> R["Compatibility code cũ bị loại\nold nodes không hỗ trợ behavior"]
```

Điểm quan trọng: **stable flag chưa bật của release N có thể trở thành required ở release N+1**. Nếu bỏ qua bước enable sau đợt nâng cấp trước, lần nâng cấp sau có thể thất bại **ngay ở startup**, không phải khi client publish.

## 5. Quy tắc tương thích khi join/rejoin cluster

RabbitMQ áp các nguyên tắc:

1. Một flag chỉ bật được khi **mọi node trong cluster đều hỗ trợ**.
2. Node mới có thể join/rejoin khi nó **hỗ trợ toàn bộ flags đã bật trên cluster**.
3. Các cluster members khác cũng phải **hỗ trợ flags đã bật trên node định join**.
4. Flag một khi đã bật **không thể tắt**.

Ví dụ hai node:

```text
Cluster đang chạy:
  rabbit@old: version V1, hỗ trợ A, B
  rabbit@new: version V2, hỗ trợ A, B, C

Trước upgrade đủ nodes:
  enabled: A, B
  C: unsupported do rabbit@old chưa biết C
  -> mixed-version có thể tương thích nếu upgrade path hỗ trợ.

Nếu node mới đang độc lập có C ENABLED:
  old node không biết C
  -> không thể giả định new node join vào cluster cũ.
```

**Không bật flag mới ở node đầu tiên trong lúc các node khác còn bản cũ.** Đừng coi `RabbitmqCluster.spec.replicas: 3` hay `kubectl get pod Ready` là bằng chứng các flags có cùng compatibility state.

## 6. Quy tắc không thể đảo ngược: enable không phải toggle

Lệnh đúng:

```bash
# Chỉ đọc:
rabbitmqctl list_feature_flags

# Thay đổi trạng thái, cần cluster healthy và change approval:
rabbitmqctl enable_feature_flag <ten-flag-that>

# Sau khi review tác động: bật toàn bộ STABLE flags chưa bật.
rabbitmqctl enable_feature_flag all
```

Sau khi bật, RabbitMQ **không có** thao tác tương đương `disable_feature_flag` được hỗ trợ để quay về state cũ. Lệnh `all` chỉ chọn **stable flags**, **không** tự bật experimental flags; tuy vậy trong các versions có `khepri_db` stable, `all` **có thể kích hoạt cả việc chuyển metadata store Mnesia → Khepri**. Đây là thay đổi kiến trúc lớn, **không nên chạy lệnh chỉ vì muốn “cho dashboard hết cảnh báo”**.

**Điểm rủi ro rollback:** Sau khi bật flags mới của target release, các nodes cũ thiếu support có thể **không join trở lại**, ngay cả khi bạn đổi binary/image về version cũ. Một số migration dữ liệu/metadata còn làm downgrade **không được hỗ trợ** kể cả khi chưa bật target flags. Phải định nghĩa **rollback window** trước thời điểm enable.

## 7. Tại sao fresh node và upgraded node có flag states khác nhau?

RabbitMQ khi khởi tạo **một node chưa từng chạy lần nào** sẽ bật **mọi stable flags mặc định**. Khi một node đã có data directory/feature flag state và được nâng cấp lên binary mới, **các flags mới chưa có ở bản cũ thường vẫn bị disabled** cho đến khi operator chủ động bật sau rolling upgrade.

| Tình huống | State điển hình |
|---|---|
Cluster `4.2` khởi tạo mới hoàn toàn | Các stable flags của 4.2 đã enabled mặc định |
Cluster `4.1` có PVC cũ, nâng lên `4.2` | Các flags mới của 4.2 có thể disabled sau upgrade |
Node `4.4` mới tinh, volume rỗng | Các stable flags 4.4 enabled |
Thay image của một Pod đang có PVC `4.2` thành `4.4` | Node giữ feature flag state trên data directory cũ |
Xóa PVC để “refresh flags” | **Rủi ro mất dữ liệu/node identity**, không phải cách sửa flags |

### Biến môi trường RABBITMQ_FEATURE_FLAGS

RabbitMQ có `RABBITMQ_FEATURE_FLAGS` để **tùy biến initial startup** của **node hoàn toàn mới**; giá trị này **chỉ được xem xét ở lần boot đầu tiên**, không thay đổi flag state của một node có persistent data cũ. Nó là cơ chế đặc biệt để tương thích khi thêm một new-version node vào old-version cluster, không phải thay thế `rabbitmqctl enable_feature_flag`.

**Không copy danh sách flags tùy tiện vào manifest Kubernetes hay reset PVC để áp dụng biến này.** Khi join cluster đã có members/data, phải dựa trên trạng thái thật của các nodes và compatibility checks.

## 8. Phân biệt bốn loại khả năng tương thích

Để nâng cấp RabbitMQ, cần vượt qua **nhiều cổng kiểm tra độc lập**:

| Loại tương thích | Nội dung phải xác minh | Ví dụ lỗi nếu bỏ qua |
|---|---|---|
| **RabbitMQ release path** | Version nguồn có được nâng trực tiếp lên target không? | `4.0 → 4.4` rolling trực tiếp không được hỗ trợ |
| **Feature flags** | Required flags của target đã enabled trong source? New flags chưa bật sớm? | Node mới từ chối boot; old node không rejoin |
| **Erlang/OTP** | Release nguồn/đích hỗ trợ OTP version nào? | Broker không start dù image/package cài được |
| **Plugins** | Bundled/community plugins tương thích target và API? | Plugin boot error, exchange type mất |
| **Data/metadata storage** | Khepri, queue types, deprecated features, existing data | Khepri migration hoặc removed classic mirroring |
| **Client/app behavior** | AMQP 0-9-1/1.0, Java Client/Spring AMQP, reconnect/ACK | Client retry storm, duplicate side effects |
| **Deployment operator** | StatefulSet lifecycle, Operator CRD/version, PDB/volume | PVC mới rỗng, Pod stuck, quorum loss |

**Feature flags enabled chưa có nghĩa release notes đã được đáp ứng.** Tương tự, Erlang version đúng không cứu được quorum queue đã mất majority hoặc không có đủ storage headroom.

## 9. Bảng đường nâng cấp được hỗ trợ giữa các release series

Theo tài liệu RabbitMQ **4.4** về **rolling/in-place upgrade**, các đường nâng trực tiếp được hỗ trợ hiện gồm:

| Source release series | Target có thể nâng trực tiếp | Lưu ý |
|---|---|---|
| `4.3.x` | `4.4.x` | Kiểm tra stable flags nguồn, Erlang, plugins, release notes |
| `4.2.x` | `4.3.x` hoặc `4.4.x` | **Khepri phải enabled/migrated** trước target 4.3+ |
| `4.1.x` | `4.2.x` | Sau đó mới lên 4.3/4.4 |
| `4.0.x` | `4.1.x` hoặc `4.2.x` | Sau 4.2 mới lên 4.3/4.4 |
| `3.13.x` | `4.0.x`, `4.1.x` hoặc `4.2.x` | **Experimental Khepri 3.13** không thể in-place lên 4.x |
| `3.12.x` | `3.13.x` | Cần trung gian trước 4.x |
| `3.11.18` | `3.12.x` | Tài liệu nêu patch tối thiểu cho nhánh này |
| `3.10.x` | `3.11.x` | Tiến theo các nhánh được cho phép |
| `3.9.x` | `3.10.x` | Version rất cũ cần plan riêng |
| `3.8.x` | `3.9.x` | Chỉ triển khai nếu còn được hỗ trợ/đã có DR |
| `3.7.18` | `3.8.x` | Migration từ legacy, cân nhắc blue-green |

**Bảng là snapshot theo tài liệu phát hành 4.4, không phải cam kết vĩnh viễn.** Với dự án thực tế, luôn mở trang [Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade) và release notes của **source/target versions chính xác**. Những release sau 4.4 hoặc các bản EOL không được tự thêm vào bảng theo suy đoán.

### Một số đường nâng cấp minh họa

```text
Supported:
  4.3.x -> 4.4.x
  4.2.x -> 4.4.x
  3.13.x -> 4.2.x -> 4.4.x
  4.0.x -> 4.2.x -> 4.3.x
  3.12.x -> 3.13.x -> 4.2.x -> 4.4.x

NOT a supported direct rolling path:
  4.0.x -X-> 4.4.x
  4.1.x -X-> 4.3.x
  3.12.x -X-> 4.4.x
```

**Có những đường được phép skip release series** (ví dụ 4.2→4.4 hoặc 3.13→4.2); vì vậy câu “bắt buộc phải tăng đúng một minor version” cũng không chính xác. **Chỉ skip khi có mũi tên/đường chính thức**, không tự áp quy tắc số học vào version.

### Patch upgrades

Trong **cùng release series** (ví dụ 4.2.0→4.2.5), RabbitMQ hỗ trợ rolling upgrade qua các patch releases, không bắt buộc dừng ở từng patch. Tuy vậy phải xem **security fixes, Erlang compatibility, plugin binaries và release notes**; không lấy patch upgrade làm lý do bỏ qua health/quorum checks.

## 10. Thứ tự chuẩn của feature flags trong rolling upgrade

```mermaid
flowchart TD
    S["Cluster ở bản SOURCE"] --> H{"Healthy? quorum, disk, alarms, plugins"}
    H -->|Không| FIX["STOP: fix source cluster"]
    H -->|Có| U{"Supported path & Erlang/OTP hợp lệ?"}
    U -->|Không| BG["Chọn intermediate release hoặc blue-green"]
    U -->|Có| PRE["List source flags;\nreview & enable missing stable flags"]
    PRE --> VERIFY["Verify flags source enabled,\nall nodes reachable"]
    VERIFY --> ROLL["Rolling upgrade TỪNG NODE\nđợi rejoin/catch-up"]
    ROLL --> ALL{"All nodes target + cluster healthy?"}
    ALL -->|Không| HOLD["STOP, triage / runbook rollback"]
    ALL -->|Có| POST["Review & enable TARGET stable flags"]
    POST --> FINAL["Verify states + data correctness + SLO\nRecord irreversible checkpoint"]
```

Hai điểm dễ sai nhất:

1. **Trước khi nâng node đầu tiên:** source cluster phải có mọi **stable flags cần cho upgrade** đã enabled; với đường 4.2→4.3/4.4, điều này bao gồm việc chuyển Khepri có chủ đích.
2. **Trong khi cluster còn mixed-version:** **không** enable các feature flags mới của target release (node cũ có thể unsupported). Chờ **mọi node** nâng xong, xác minh stable/quorum rồi mới enable.

Điểm cuối gọi là **feature-flag activation checkpoint**: từ đây một đường downgrade/old-member rejoin có thể không còn khả thi. Chỉ thực hiện khi change owner xác nhận release mới và applications đã ổn.

## 11. Khepri: flag đặc biệt cần hiểu khi qua 4.2 → 4.3+

`khepri_db` không giống các flags nhỏ chỉ điều chỉnh một tối ưu. Nó thay **metadata store** (schema/definitions metadata) từ **Mnesia** sang **Khepri**, hệ thống metadata dựa trên Raft. Việc này liên quan cluster membership, vhosts, exchanges, bindings, queues metadata và có tính không thể đảo ngược theo rollback thông thường.

| RabbitMQ version | Trạng thái Khepri liên quan nâng cấp |
|---|---|
| **3.13** | Khepri chỉ **experimental**; cluster đã bật experimental Khepri **không thể nâng in-place lên 4.x** |
| **4.0–4.1** | Khepri được hỗ trợ chính thức dưới feature flag `khepri_db`; cần chủ động thử nghiệm nếu chuyển |
| **4.2** | Khepri là **default đối với cluster tạo mới**; cluster đã nâng từ các bản cũ có thể vẫn Mnesia cho đến khi bật flag |
| **4.3+** | Khepri là **required/always enabled**; cần migrate cluster 4.2 đang Mnesia **trước** khi nâng |

Với cluster lâu năm đang ở 4.2:

```text
4.2 cluster hiện tại (metadata Mnesia)
        |
        | 1) kiểm tra quorum/health, backup, maintenance window
        v
rabbitmqctl list_feature_flags
        |
        | 2) kích hoạt stable flags, gồm khepri_db
        v
rabbitmqctl enable_feature_flag all
        |
        | 3) chờ schema/metadata migration thành công,
        |    xác minh toàn cluster đang dùng Khepri
        v
4.2 Khepri cluster
        |
        | 4) rolling upgrade theo supported path
        v
4.3.x hoặc 4.4.x cluster
```

**Không dùng lệnh trên như script chạy mù.** Ở 4.2, nếu `khepri_db` disabled, `enable_feature_flag all` có thể **bắt đầu migration ngay** và cần thêm CPU/memory/network/IO. Lập maintenance window riêng, kiểm thử staging với metadata volume thực tế, có backup/DR plan và owner chấp thuận.

### Cơ chế migration và tác động tới lưu lượng

Trong quá trình Mnesia→Khepri, RabbitMQ đồng bộ membership và metadata records. Phần lớn công việc có thể diễn ra khi dịch vụ vẫn hoạt động, nhưng **có một giai đoạn ngắn chặn metadata writes / tạm dừng một số hoạt động** để hoàn tất đồng bộ. Publisher/consumer hoặc các thao tác declare/update bindings có thể timeout trong cửa sổ đó. Không ước tính cửa sổ bằng 0 chỉ vì queue message throughput đang thấp.

Các bước thực tế phải có:

1. Xác minh all nodes 4.2 và cùng cluster, không partition.
2. Kiểm tra metadata size: vhosts, connections, exchanges/queues/bindings, policies/users, operator reconciliation activity.
3. Giảm churn/declare/delete topology trong migration; tránh campaign tạo queue hàng loạt.
4. Xác minh client retries/backoff và outbox khi có timeout.
5. Bật flag ở **cửa sổ có monitoring**, xác nhận command success và state sau đó.
6. Theo dõi RabbitMQ logs, cluster metadata, queue/stream quorum, publisher returns/confirms, consumer ACK.
7. Không khởi động rolling upgrade 4.3/4.4 nếu migration còn lỗi hoặc health chưa ổn.

**Khepri đã enabled không có con đường được hỗ trợ để “switch back Mnesia”.** Một số lỗi trong **quá trình** migration có cơ chế rollback nội bộ về Mnesia, nhưng **không đồng nghĩa người vận hành được phép disable Khepri sau khi migration hoàn tất**. Nếu bắt buộc dùng Mnesia trở lại, thường phải chuyển qua **blue-green data migration** phù hợp.

## 12. Trường hợp đặc biệt: 3.13 có experimental Khepri

RabbitMQ 3.13 có hỗ trợ Khepri ở mức **experimental**, nhưng thay đổi lớn trong Khepri support từ RabbitMQ 4.0 khiến các cluster 3.13 **đã bật experimental `khepri_db`** không có đường **in-place rolling upgrade** lên RabbitMQ 4.x.

```mermaid
flowchart LR
    OLD["3.13 + experimental Khepri ON"] --x BAD["Không hỗ trợ in-place 4.x"]
    OLD --> NEW["Tạo cluster mới 4.x\n(blue-green)"]
    NEW --> MIG["Import definitions\nFederation/Shovel/relay"]
    MIG --> CUT["Cutover clients, drain, verify"]
```

**Không “chữa” bằng cách tắt feature flag ở 3.13**: RabbitMQ không hỗ trợ disable. Nếu gặp trạng thái này, dùng **blue-green**: tạo cluster đích độc lập, nhập definitions và chuyển message workload theo Federation/Shovel hoặc application outbox; phải thiết kế RPO/RTO, retention, ordering và dedup.

### Cũng cần kiểm tra RabbitMQ 4.0 breaking changes

RabbitMQ **4.0 loại bỏ classic queue mirroring**. Nếu cluster 3.13 còn classic mirrored queues/policies `ha-mode`, không thể coi “bật đầy đủ flags” là cách giữ HA như cũ. Phải migration sang **quorum queues hoặc streams** theo workload, thường cần xây queue mới/cutover vì không phải đổi queue type tại chỗ. Kiểm thử durable routing, TTL/DLX/retry, publisher confirms và consumer ACK. Đây là **breaking change độc lập** với `khepri_db`.

## 13. Erlang/OTP: điều kiện ngoài feature flags

RabbitMQ chạy trên Erlang/OTP. Một RabbitMQ release chỉ hỗ trợ **một khoảng OTP versions cụ thể**. Khi nâng từ release nguồn sang target, phải lấy bảng tương thích chính thức **của target**, không mặc định “OTP mới nhất luôn chạy được” hoặc “OTP cũ chạy ổn trên source sẽ chạy trên target”.

| Bước | Câu hỏi kiểm tra |
|---|---|
| Source | RabbitMQ hiện tại đang dùng OTP version nào? |
| Target | RabbitMQ đích yêu cầu OTP minimum/maximum nào? |
| Giao nhau | Có một OTP version được cả source và target hỗ trợ không? |
| Packages/images | Apt/RPM/Docker image có đi kèm đúng OTP libraries và OpenSSL không? |
| Cluster | Các nodes đã được kiểm thử trong planned mixed-version window chưa? |
| Rollback | Version OTP mới có còn chạy với RabbitMQ version cũ không? |

```bash
# Read-only diagnostics, tùy CLI/version trả output khác nhau:
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Từ `rabbitmq-diagnostics status` có thể đọc broker/Erlang release info, paths và trạng thái Erlang VM. Với Docker/Kubernetes, kiểm tra **OCI image digest** và image release notes, vì mỗi image có thể đóng gói Erlang và hệ điều hành khác nhau. Dùng [Erlang Version Requirements](https://www.rabbitmq.com/docs/which-erlang) trước mọi bước upgrade.

**Không hard-code một danh sách OTP versions vào runbook sống nhiều năm.** Chỉ chốt phiên bản vào **change record cụ thể**, cùng ngày kiểm tra source chính thức và checksum/digest của image/package.

### Ví dụ vì sao phải kiểm tra đúng patch, không chỉ major OTP

Tài liệu Erlang compatibility của RabbitMQ 4.4 ghi các bản patch 4.2/4.3 khác nhau có mức hỗ trợ **Erlang 27, 28, 29** khác nhau. Một số patch 4.2/4.3 cũ có cảnh báo cụ thể khi **rolling upgrade cluster dùng Khepri từ Erlang 27 sang Erlang 28**, dù Erlang 28 có thể chạy với **cluster mới tinh** trên patch đó. Vì vậy checklist phải đối chiếu **exact RabbitMQ patch + Erlang patch + cluster đang có metadata store nào**, không chỉ thấy “RabbitMQ 4.x và Erlang 28” là đủ điều kiện. Nếu gặp ghi chú “new clusters only”, không thực hiện in-place OTP upgrade theo kiểu bỏ qua cảnh báo.

## 14. Plugin compatibility và plugin-provided feature flags

RabbitMQ plugins bundled với broker distribution thường được build cùng release và tương thích với chính release đó. **Third-party/community plugins** cần kiểm thử/bản build tương thích riêng; không thể chỉ copy `enabled_plugins` cũ và hy vọng mọi plugin đều chạy.

Các loại rủi ro:

| Plugin/feature | Khi nâng version có thể xảy ra | Cách phòng |
|---|---|---|
| `rabbitmq_management` | UI/API format thay đổi, browser cache cũ | Kiểm tra UI/API, refresh cache sau upgrade |
| `rabbitmq_prometheus` | Metric names/family/labels thay đổi | Test PromQL/Grafana alerts |
| `rabbitmq_shovel` / Federation | Link versions, URI/auth/protocol compatibility | Drill relay/backlog/duplicates |
| `rabbitmq_stream`/stream client | Semantics protocol/consumer replay khác | Test stream offsets/retention/ACL |
| Consistent-hash/custom exchange | Plugin type không load hoặc plugin binary lỗi | Verify plugin trước restart; topology audit |
| Custom auth/backend | API/OTP dependency đổi | Hợp đồng auth/TLS và smoke test |

Feature flag có `provided_by` là plugin cần nhìn trong **plugin inventory**. Nếu plugin thay đổi/mất trên một node, trạng thái flags và compatibility có thể khác kỳ vọng. Đặc biệt, **đừng disable plugin dùng để khai báo exchange type hiện hữu** trong lúc traffic còn đi qua những exchanges đó.

```bash
rabbitmq-plugins list -e
rabbitmqctl -q --formatter pretty_table list_feature_flags \
  name state stability provided_by
```

Trước nâng cấp, lưu một **inventory có kiểm soát**: names/versions của third-party plugins, checksum artifacts, permissions, vhosts/exchanges sử dụng plugin. Không giả định một plugin không có feature flags thì đã tương thích.

### Feature flags không giống deprecated-feature controls

RabbitMQ còn có **Deprecated Features subsystem** để báo những hành vi sẽ bị loại bỏ (ví dụ classic queue mirroring trong quá trình chuyển lên 4.0). Nó dựa trên ý tưởng tương tự nhưng **không phải cùng một phép kiểm tra với `list_feature_flags`**:

```bash
# Liệt kê deprecated features của release hiện tại:
rabbitmq-diagnostics list_deprecated_features

# Mã thoát khác 0 khi phát hiện các deprecated features đang sử dụng
# (khả năng phát hiện tùy từng feature):
rabbitmq-diagnostics check_if_any_deprecated_features_are_used
```

Những kiểm tra này giúp tìm rủi ro trước upgrade; chúng **không phát hiện được mọi sử dụng** (ví dụ một số global QoS usages). Vì vậy kết hợp static config/code review và release notes; đừng coi CLI trả “không có deprecated feature đang dùng” là chứng minh mọi app đã tương thích.

## 15. Client compatibility: Java Client và Spring AMQP

Trong rolling upgrade, RabbitMQ broker có thể thay endpoint leader/node, hoặc đóng TCP connections khi từng node restart. **Client compatibility** bao gồm:

- **AMQP 0-9-1 Java Client** phiên bản đã được thử với target RabbitMQ.
- **Spring AMQP/Spring Boot** dependency và config cho publisher confirms, returns, listener acknowledgement, retry/DLQ.
- **TLS versions/cipher suites**, certificate CN/SAN, auth mechanism, vhost permissions.
- **Connection recovery**: reconnect tới một RabbitMQ node/Service còn sống trong **cùng cluster**, không trộn endpoints hai clusters độc lập.
- **Publisher outcome unknown**: mất socket trước confirm không chứng minh broker chưa nhận.
- **Consumer redelivery**: crash/restart khi chưa ACK có thể giao lại; event ID/idempotency bắt buộc nếu business side effects quan trọng.
- Queue types, quorum majority/leader election, deprecated semantics (ví dụ global prefetch trong các RabbitMQ 4.x mới) và client side backpressure.

### Ví dụ cấu hình Spring Boot 3.5 cho smoke test

```yaml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES:rabbitmq-a:5672,rabbitmq-b:5672,rabbitmq-c:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
```

**Đây chỉ là mẫu cho một cluster lab, không phải production security config.** Khi dùng production, bật AMQPS/TLS, xác minh certificates và không ghi credentials vào Git/logs. Client addresses phải trỏ về **cùng một RabbitMQ cluster**; với blue-green, cấu hình hai clusters thành hai connection factories/service discovery scopes riêng.

### Smoke test không được bỏ qua

1. Gửi event giả có stable `eventId` vào exchange với routing key đúng.
2. Đợi **publisher confirm ACK**; đồng thời xác minh **không có mandatory return**.
3. Consumer nhận, thực hiện side effect idempotent trong test data, ACK sau commit.
4. Restart **một RabbitMQ node** theo runbook, đo reconnect/confirm UNKNOWN/redelivery.
5. Sau khi node rejoin, kiểm tra queue/stream status, outbox pending, DLQ/retry backlog và duplicates.

**Không dùng `messages_ready=0` hoặc publisher confirm ACK đơn lẻ** làm bằng chứng business event đã xử lý thành công.

## 16. Preflight checklist trước khi nâng cấp

Đừng bắt đầu bằng việc sửa Docker tag hoặc chạy `apt upgrade`. Một checklist dùng cho production cần **có bằng chứng** cho từng điều kiện:

| Gate | Cần thu thập | Nếu không đạt |
|---|---|---|
| **Version path** | Source/target exact versions, supported upgrade table, release notes | Dừng, thêm intermediate release/blue-green |
| **Erlang/OTP** | Running OTP + supported range target, image/package compatibility | Dừng, chuẩn bị OTP upgrade |
| **Feature flags** | `list_feature_flags name state stability` trên cluster | Bật source stable flags khi cluster healthy; nếu unsupported thì điều tra |
| **Metadata store** | Mnesia/Khepri current; 4.2→4.3 cần Khepri | Lập riêng Khepri migration trước |
| **Cluster health** | Running nodes, partitions, alarms, FD/memory/disk | Khôi phục source cluster trước |
| **Quorum/streams** | Queue leader/members, minority/critical nodes, replication catch-up | Không dừng node đang cần cho majority |
| **Load/headroom** | Publish/ACK rates, backlog/age, disk I/O, node RSS, CPU, connection churn | Giảm tải/scale capacity trước |
| **Plugins** | Bundled + third-party list/versions, exchange types, auth providers | Chưa có binary compatible thì dừng |
| **Clients** | Java/Spring versions, reconnect strategy, confirm/return, idempotency | Chạy test trước |
| **Data safety** | Definitions backup, message backup/DR, outbox replay, verified restore | Không nâng |
| **Security** | TLS/Secret, least privilege, changed cipher/auth mechanisms | Fix để tránh mass reconnect |
| **Change management** | Owner, maintenance window, alerts, rollback/cutover plan | Chưa đủ kiểm soát |

### Cách lưu evidence

```text
Upgrade plan ID : RMQ-UPG-2026-001 (minh họa)
Environment     : staging-3node
Source          : 4.2.x + Erlang OTP <actual>
Target          : 4.4.x + Erlang OTP <supported>
Path verified   : official upgrade table checked on <date>
Source flags    : stable enabled? true/false, attach CLI snapshot
Khepri          : enabled? migration completed?
Nodes           : rabbit@a/rabbit@b/rabbit@c
Queue replicas  : critical queues, 3 members, healthy/critical list
Alarms          : none
Plugins         : inventory + compatible builds
Backups         : restore drill ID + RPO/RTO
App baseline    : confirmed/s, returned/s, ACK/s, p95/p99, DLQ, age
Owner/rollback  : on-call + approved procedure
```

**Không ghi passwords, Erlang cookie, bearer tokens, TLS private key hoặc raw customer payload vào change record.** Log “source flags” là metadata được kiểm soát, còn backup definitions có thể chứa cấu hình/credential-derived data nên cần lưu ở vị trí bảo mật.

## 17. Lệnh read-only thu thập bằng chứng ở từng node

Từ một RabbitMQ node đã chạy, có quyền CLI:

```bash
# Broker + Erlang runtime, memory/disk, ports, paths:
rabbitmq-diagnostics status

# Cluster membership, running nodes, partitions:
rabbitmqctl cluster_status

# Những alarms đang ảnh hưởng publishers:
rabbitmq-diagnostics alarms

# Feature flags có cả stability và plugin provider:
rabbitmqctl -q --formatter pretty_table list_feature_flags \
  name state stability provided_by

# Plugin inventory:
rabbitmq-plugins list -e

# Quorum queue mẫu thuộc vhost /:
rabbitmq-queues quorum_status -p / orders.created.q

# Node này có phải quorum-critical không:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Nếu cluster được triển khai trên Kubernetes qua RabbitMQ Cluster Operator, không chỉnh StatefulSet trực tiếp:

```bash
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get statefulset,pods,pvc,pdb -o wide
kubectl -n messaging get events --sort-by=.metadata.creationTimestamp

# Chỉ đọc trạng thái trong Pod đang Ready:
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmqctl -q --formatter pretty_table list_feature_flags \
  name state stability provided_by
```

**Không dựa vào một node duy nhất nếu cluster đang partition hoặc nodes không reachable.** Xác minh tất cả running members và đối chiếu output; trong cluster healthy, feature flags là cluster state, nhưng node rời cluster/failed chưa chắc tương thích sau rejoin.

### Kiểm tra từ UI

Trong RabbitMQ Management UI, mục **Admin → Feature Flags** liệt kê và cho phép bật flags theo quyền thích hợp. Production phải hạn quyền quản trị flag, vì hành động này có thể thay đổi **compatibility boundary vĩnh viễn**. Tốt nhất thực hiện bằng một runbook có review, không để người thử nghiệm click trực tiếp trên broker đang phục vụ message quan trọng.

## 18. Rolling upgrade ba nodes: quy trình từng bước

Ví dụ cluster `rabbit@a`, `rabbit@b`, `rabbit@c` với quorum queue 3 members và stable flags nguồn đã enabled.

### Giai đoạn A — Trước node đầu tiên

1. Đối chiếu supported path, Erlang/OTP matrix, release notes source→target.
2. Xác nhận stable flags của **source** enabled; nếu thiếu, **phải hoàn thành enabling/migration trước**.
3. Sao lưu definitions và dữ liệu theo quy trình RabbitMQ-consistent đã được kiểm thử; xác nhận outbox/replay plan.
4. Đảm bảo **3/3 nodes healthy**, queue members/streams đã bắt kịp, **không** có memory/disk alarms hoặc network partitions.
5. Lưu baseline metrics trong khoảng thời gian đại diện: publish confirm latency, consumer ACK/s, Ready/Unacked, DLQ/redelivery, quorum/leader, node disk.
6. Chọn node đầu tiên; kiểm tra node này **có thể dừng mà không làm một queue mất majority**.
7. Kiểm tra cache/temporary capacity, Pv storage, image tags/checksums, backup credentials và rollback window.

### Giai đoạn B — Mỗi node một lượt

```mermaid
sequenceDiagram
    participant O as Operator/On-call
    participant A as rabbit@a (new)
    participant B as rabbit@b (old)
    participant C as rabbit@c (old)
    O->>B: Check healthy, quorum, alarms
    O->>C: Check healthy, quorum, alarms
    O->>A: Stop one node (graceful)
    Note over B,C: 2/3 quorum continues
    O->>A: Install target version + supported Erlang
    A->>B: Rejoin mixed-version cluster
    A->>C: Sync metadata + queue/stream replicas
    O->>A: Verify cluster_status/health/flags
    Note over A,B,C: Only after healthy, repeat for next node
```

Tại từng node:

1. Kiểm tra quorum-safe drain/preStop; khi có hỗ trợ, Operator sử dụng guardrails và lệnh như `rabbitmq-upgrade await_online_quorum_plus_one` nhằm giảm rủi ro dừng node quorum-critical.
2. **Dừng đúng một node** (qua service manager/Operator theo mô hình triển khai), không force-kill một lượt cả cluster.
3. Giữ **node identity, data directory/PVC và Erlang cookie** theo runbook. Không xóa PVC để “tạo node 4.4 sạch”.
4. Thay RabbitMQ image/package và Erlang nếu cần; **không** tự nâng tất cả nodes cùng lúc.
5. Khởi động node, đợi cluster rejoin và queue/stream members bắt kịp.
6. Xem `cluster_status`, node logs, alarm, metrics; xác nhận old nodes vẫn chạy và clients healthy.
7. **Không bật target-release flags mới** khi còn một node nguồn cũ.
8. Chỉ sau khi cả node vừa upgrade và remaining nodes khỏe mới chuyển node kế tiếp.

**Một node được upgrade chưa đồng nghĩa upgrade hoàn tất.** Mixed-version hoạt động là trạng thái **tạm thời có giới hạn**, không nên để cluster mixed suốt nhiều tuần. RabbitMQ đảm bảo tương thích chỉ trong **các đường nâng được hỗ trợ**, không phải cho bất kỳ tổ hợp versions tùy ý.

### Giai đoạn C — Sau node cuối cùng

1. Đọc tất cả running versions trong cluster, xác nhận **toàn bộ** nodes đã ở target release.
2. Kiểm tra queue/stream leader/member placement, catch-up, alarms, network partitions, traffic/drain.
3. Chạy lại smoke tests publisher confirmed+routable và consumer ACK+business success.
4. So baseline trước/sau về p95/p99, errors, redelivery, disk/CPU/memory, backlog oldest age.
5. **Chỉ sau các bước trên:** review/enable **stable flags mới** của target release:

   ```bash
   rabbitmqctl -q --formatter pretty_table list_feature_flags \
     name state stability provided_by

   # THAY ĐỔI KHÔNG THỂ TẮT, chỉ sau approval:
   rabbitmqctl enable_feature_flag all

   # Đọc lại state sau lệnh:
   rabbitmqctl -q --formatter pretty_table list_feature_flags \
     name state stability provided_by
   ```

6. Ghi vào change record: flags nào mới enabled, versions, thời điểm **irreversible checkpoint**, evidence.
7. Kiểm tra lại traffic, schema/topology, producer/consumer correctness sau enabling.
8. Đóng change chỉ khi SLO và data reconciliation đạt; không dừng ở “all Pods Ready”.

### Khi node chưa healthy sau một bước

**STOP.** Không tiếp tục upgrade node thứ hai để “xem cả cluster bản mới có tự hết lỗi không”. Quá trình này có thể làm mất quorum và khiến sự cố nhỏ thành outage. Phân loại lỗi: incompatible flags, Erlang/OTP, plugin crash, peer discovery, node identity, Khepri metadata, disk, TLS, quorum status. Xem runbook xử lý lỗi phía sau.

## 19. Nâng cấp trên Kubernetes/Cluster Operator

Với RabbitMQ Cluster Operator, chỉnh **RabbitmqCluster custom resource** (image/version field theo CRD đang cài) để Operator cập nhật StatefulSet; không sửa trực tiếp các resources do Operator quản lý.

### Ví dụ diff có tính minh họa

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: orders-rmq
  namespace: messaging
spec:
  replicas: 3
  image: rabbitmq:4.4-management
  persistence:
    storage: 100Gi
  resources:
    requests:
      cpu: "2000m"
      memory: 4Gi
    limits:
      cpu: "4000m"
      memory: 4Gi
```

Đây là **mẫu cú pháp/ý tưởng**, không phải thay đổi production sẵn sàng áp: thực tế phải dùng image **exact patch + digest** và Operator/CRD version đã kiểm thử; spec persistence, TLS, affinity, Service, config không được vô tình bị thay/mất trong một manifest rút gọn. Khi nâng từ source không được nhảy trực tiếp 4.4, trước tiên nâng qua **4.2** theo bảng.

### Trước khi sửa resource

```bash
kubectl config current-context
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get statefulset,pods,pvc,pdb -o wide
kubectl -n messaging get events --sort-by=.metadata.creationTimestamp
```

Sau khi deploy theo pipeline/IaC được phê duyệt, theo dõi **một Pod một lượt** (thường StatefulSet rolling updates dừng Pod ordinal lớn trước), preStop/quorum guards, readiness, volume reattach và member catch-up. Với RabbitMQ **4.3+ Khepri**, phải chú ý StatefulSet `podManagementPolicy: Parallel` để tránh startup deadlock nếu readiness đợi metadata majority; Operator version và upgrade procedure cần xác minh.

### Không bỏ qua PVC lifecycle

Pod được recreate trong upgrade phải giữ **volume chứa RabbitMQ state cũ**. Xóa PVC hoặc thay tên StatefulSet có thể khiến broker coi node như mới và mất quorum membership/data. Nếu PVC bị kẹt `Multi-Attach`, xử lý CSI/fencing, **không** xóa data để rollout tiếp.

### PDB và quorum

`PodDisruptionBudget` giúp giới hạn **voluntary evictions** nhưng **không tự kiểm tra Raft majority cho mọi queue**. Kết hợp PDB và RabbitMQ quorum-aware preStop/checks; không đặt `maxUnavailable: 2` với cluster ba node chỉ để rolling upgrade nhanh hơn. Nếu một node đã unavailable, **dừng đợt upgrade** để khôi phục đủ headroom trước.

## 20. Điều kiện tạm dừng và rollback: phân biệt trước/sau enable

Một kế hoạch rollback phải chia **hai giai đoạn**:

| Giai đoạn | Có thể làm gì? | Ràng buộc |
|---|---|---|
| **Chưa enable flags mới target** | Có thể cân nhắc quay lại image/binary nguồn **nếu chính release/data/OTP hỗ trợ downgrade** | Không phải mọi downgrade đều supported; cần backup/snapshot nhất quán |
| **Đã enable stable flags mới target** | Thường **không thể** đưa old nodes rejoin; không thể disable | Blue-green/restore từ backup trước checkpoint, theo RPO/RTO |
| **Đã migrate Khepri** | Không thể chuyển về Mnesia bằng disable | DR/blue-green nếu cần thay metadata store |
| **Đã sửa topology/queue type** | Đổi image không khôi phục queue data/semantics cũ | Versioned topology/dual-run/replay |

Ngay cả **trước** khi bật target flags, downgrade binary có thể không được hỗ trợ do thay đổi data store/WAL/schemas. Vì thế production phải **kiểm chứng rollback trên bản sao dữ liệu của môi trường test**, không hứa “đổi image 4.4 về 4.2 là xong”.

### Rollback decision tree

```mermaid
flowchart TD
    F["Node sau upgrade lỗi"] --> FF{"Đã enable target flags mới chưa?"}
    FF -->|Chưa| V{"Downgrade được docs + test xác nhận?"}
    V -->|Có| D["Theo runbook restore/redeploy node\nkhông làm mất quorum"]
    V -->|Không| DR["Blue-green/restore/replay\nchấp nhận RPO/RTO"]
    FF -->|Rồi| DR
    D --> TEST["Verify quorum, confirms, ACK, backlog"]
    DR --> TEST
```

**Không dùng `rabbitmqctl reset`, `force_reset`, `forget_cluster_node` hoặc xóa PVC như công cụ rollback feature flags**. Những thao tác này thay membership/data và có thể gây mất dữ liệu. Chỉ sử dụng khi có runbook disaster recovery xác định rõ tác động, backup và người duyệt.

## 21. Blue-green: khi rolling upgrade không phù hợp

Blue-green phù hợp khi:

- Không tồn tại supported direct rolling path, và intermediate upgrades không khả thi/đủ an toàn.
- Cluster 3.13 đã bật experimental Khepri nên **không thể in-place lên 4.x**.
- Có breaking changes topology/queue type/plugin cần migration riêng.
- Cần rollback bằng cách chuyển client traffic lại cluster cũ thay vì cố downgrade binary.
- Có ngân sách dựng **hai clusters** trong cửa sổ migration.

```mermaid
flowchart LR
    BLUE["BLUE cluster\nRabbitMQ source"] -->|"Definitions export/import"| GREEN["GREEN cluster\nRabbitMQ target"]
    BLUE -.->|"Federation / Shovel / App relay\nmessages + controlled retries"| GREEN
    PUB["Publishers"] -->|"Cutover có điều phối"| GREEN
    CON["Consumers"] -->|"Cutover có điều phối"| GREEN
```

Quy trình tham khảo:

1. Dựng **cluster GREEN riêng biệt**, version mới với Erlang/plugins hợp lệ; không nhập GREEN như node vào BLUE.
2. Import **definitions** (vhosts, users/permissions, exchange/queue/binding/policies) theo schema và queue-type migration plan. **Definitions không bao gồm message data**.
3. Thiết lập Federation/Shovel/application relay theo hướng **BLUE → GREEN** phù hợp, tránh loop/duplicate/unroutable.
4. Đổi consumer traffic sang GREEN khi bridge/replay đã được kiểm thử; hoặc dừng cả publishers/consumers nếu dùng phương án có downtime.
5. Drain backlog còn trên BLUE, so đối chiếu **unique business eventIds**, DLQ/retry, age và unacked.
6. Đổi publishers sang GREEN bằng cấu hình/Service/LB riêng; bật confirms + mandatory returns.
7. Giữ BLUE ở trạng thái có thể khôi phục trong **rollback window**, không decommission khi còn unconfirmed/UNKNOWN events.
8. Chỉ bỏ BLUE sau khi đạt acceptance criteria về RPO/RTO, ordering, idempotency và business outcomes.

**Không dùng một client connection list gồm endpoints của BLUE và GREEN**: chúng là hai clusters **khác queues và metadata**. Automatic recovery có thể nối nhầm vào cluster khác, khiến client đọc/ghi sai namespace.

**Rủi ro ordering:** Dùng Federation và Shovel đồng thời để drain có thể làm thay đổi thứ tự so với source queue. Với payments/orders cần ordering theo key, lập cutover window, sequence guard và idempotency trước. Không quảng cáo blue-green mặc định exactly-once.

## 22. Điều kiện dừng upgrade khi cluster đang thiếu majority

Một cluster ba nodes có quorum queue ba members cần **2/3 majority**. Sau khi dừng một node, còn hai members; dừng tiếp một node trước khi member đầu rejoin/catch-up khiến queue không có majority.

| Snapshot | Quyết định |
|---|---|
| 3/3 nodes healthy, quorum queues 3/3 synced, không alarm | Có thể cân nhắc upgrade node đầu theo plan |
| 2/3 members còn hoạt động, một node đang upgrading | **Không dừng node khác** |
| 3/3 nodes Running nhưng một quorum member chưa catch-up | Đợi bắt kịp, không chỉ nhìn Pod Ready |
| 2/3 members và một node bị quorum-critical | **STOP**, khôi phục node lỗi hoặc giải quyết critical state |
| Node disk_alarm hoặc memory_alarm đang blocked publishers | Xử lý alarms trước, không upgrade thêm |
| Khepri metadata mất majority/leader | Không tiếp tục upgrade; xử lý metadata quorum/DR |

### Lệnh kiểm tra

```bash
rabbitmqctl cluster_status
rabbitmq-diagnostics alarms
rabbitmq-queues quorum_status -p / orders.created.q
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Với stream/partitioned streams, phải kiểm tra leader/followers và offset/catch-up riêng; không lấy quorum_status của một queue thường làm đại diện cho mọi streams. Một cluster có thể healthy ở tầng TCP nhưng một queue leader vẫn unavailable, nên **rolling upgrade acceptance = queue/member health + ứng dụng SLO**, không chỉ node process alive.

## 23. Lab Docker: so sánh trạng thái feature flags qua 4.2 → 4.3

**Mục tiêu lab:** trên một RabbitMQ instance riêng, dùng **một volume bền** để thấy khác nhau giữa **new node bootstrap** và **upgraded node giữ data cũ**; dùng Management API tạo queue/message giả, đọc feature flags trước và sau khi đổi image. Đây là **single-node stop/start upgrade**, **không phải rolling upgrade**, **không có khả năng chịu mất node**, và không nên dùng như bằng chứng quorum/HA production.

### 23.1. Điều kiện

- Docker host đủ memory/disk cho RabbitMQ hai image versions.
- Host ports `5673` và `15673` chưa được dùng.
- Chỉ payload **synthetic**, không có credentials thật.
- Có internet/container registry cung cấp image tags `rabbitmq:4.2-management` và `rabbitmq:4.3-management`; với tổ chức dùng registry riêng, pin **exact patch + image digest** đã kiểm chứng.
- Chọn path 4.2→4.3 vì được official upgrade table hỗ trợ. **Không dùng volume production**.

### 23.2. Tạo named volume và node 4.2

```bash
# CHỈ trên máy lab, password ở đây không an toàn cho production.
docker volume create rmq-featureflag-lab-data

docker run -d --rm \
  --name rmq-featureflag-lab \
  --hostname rmq-featureflag-lab \
  -e RABBITMQ_NODENAME=rabbit@rmq-featureflag-lab \
  -e RABBITMQ_DEFAULT_USER=flag_lab \
  -e RABBITMQ_DEFAULT_PASS=flag_lab_only \
  -p 127.0.0.1:5673:5672 \
  -p 127.0.0.1:15673:15672 \
  -v rmq-featureflag-lab-data:/var/lib/rabbitmq \
  rabbitmq:4.2-management

docker exec rmq-featureflag-lab rabbitmq-diagnostics status
docker exec rmq-featureflag-lab rabbitmqctl list_feature_flags
```

Trong lần boot đầu của một node mới ở 4.2, các stable flags mặc định được enabled, bao gồm Khepri default. **Lab này không tái hiện migration Mnesia→Khepri của một cluster nâng cấp từ 4.1 trở về trước.** Để thử migration đó, cần dựng môi trường riêng có lịch sử data Mnesia và health đúng, không dùng lab mới tinh rồi suy ra migration “không gây gián đoạn”.

### 23.3. Tạo queue/message giả bằng Management HTTP API

```bash
# Tạo classic durable queue chỉ cho lab.
curl --fail --user flag_lab:flag_lab_only \
  -X PUT 'http://127.0.0.1:15673/api/queues/%2F/lab.upgrade.q' \
  -H 'content-type: application/json' \
  -d '{"durable":true,"auto_delete":false,"arguments":{}}'

# Publish một persistent message qua default exchange,
# routing_key trùng queue name; body hoàn toàn giả.
curl --fail --user flag_lab:flag_lab_only \
  -X POST 'http://127.0.0.1:15673/api/exchanges/%2F/amq.default/publish' \
  -H 'content-type: application/json' \
  -d '{
        "properties":{"delivery_mode":2},
        "routing_key":"lab.upgrade.q",
        "payload":"eventId=FAKE-001;order=DEMO",
        "payload_encoding":"string"
      }'

docker exec rmq-featureflag-lab rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged
```

Management publish API chỉ phục vụ **lab/troubleshooting**, không thay publisher confirms/correlated returns của ứng dụng production. HTTP response cần có `routed=true`; không mặc định coi HTTP 2xx là đã được xử lý nghiệp vụ. Cần kiểm tra queue có message Ready trước khi dừng.

### 23.4. Dừng 4.2 và khởi động 4.3 từ CÙNG volume

```bash
# Dừng sạch node lab; giữ named volume.
docker stop rmq-featureflag-lab

# Khởi động RabbitMQ 4.3 trên đúng data volume,
# cùng hostname và RABBITMQ_NODENAME.
docker run -d --rm \
  --name rmq-featureflag-lab \
  --hostname rmq-featureflag-lab \
  -e RABBITMQ_NODENAME=rabbit@rmq-featureflag-lab \
  -p 127.0.0.1:5673:5672 \
  -p 127.0.0.1:15673:15672 \
  -v rmq-featureflag-lab-data:/var/lib/rabbitmq \
  rabbitmq:4.3-management

docker exec rmq-featureflag-lab rabbitmq-diagnostics status
docker exec rmq-featureflag-lab rabbitmqctl list_feature_flags
docker exec rmq-featureflag-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged
```

Quan sát:

1. RabbitMQ 4.3 có khởi động với volume 4.2 hợp lệ không?
2. `rabbitmqctl list_feature_flags` hiện tên/state nào khác so với 4.2? Các stable flags mới của 4.3 có thể **disabled** trên node đã được nâng cấp.
3. Queue `lab.upgrade.q` có còn dữ liệu giả không? Có lỗi schema/feature flags trong logs không?
4. Nếu phát hiện lỗi, **dừng** và điều tra, không tiếp tục “enable all để chắc” khi chưa có change plan.

**Cần chú ý:** trên node 4.3 có persistent data đã chạy upgrade, flags có thể không giống cluster 4.3 boot mới với empty volume. Đó là chủ đề chính của lab.

### 23.5. Bật target stable flags sau khi đã kiểm tra

**Trong lab một node**, không có mixed-version peers:

```bash
# Tính chất thay đổi không thể disable; chỉ chạy trên lab.
docker exec rmq-featureflag-lab \
  rabbitmqctl enable_feature_flag all

docker exec rmq-featureflag-lab \
  rabbitmqctl -q --formatter pretty_table list_feature_flags \
  name state stability provided_by
```

Lệnh `all` có thể chỉ cho kết quả **không cần thay đổi gì** nếu các flags đã enabled. Nếu có flags mới, ghi lại state trước/sau. **Không thử downgrade lại image 4.2 trên volume đã bật flags 4.3**: đây là đường đi có thể không tương thích, mất data và không phải bài tập rollback an toàn.

### 23.6. Dọn lab và tác động dữ liệu

```bash
# Chỉ container do bài lab tạo.
docker stop rmq-featureflag-lab

# Xóa named volume CHỈ nếu muốn bỏ hoàn toàn dữ liệu LAB.
# Lệnh dưới là thao tác DESTRUCTIVE, không chạy ở production:
docker volume rm rmq-featureflag-lab-data
```

**Mật khẩu demo và việc dùng Management API publish qua HTTP không đủ an toàn cho production**. Các port bind loopback; image pin digest, TLS, no secrets in shell history, backup encryption và ACL cần được bổ sung trong môi trường tổ chức.

### 23.7. Giới hạn của lab

Một RabbitMQ node mới 4.2 **không** mô phỏng rolling upgrade ba node; không chứng minh được mixed-version compatibility, quorum-critical checks, leader election, PDB, replica catch-up, ứng dụng reconnect hoặc cluster-wide flag support. Để kiểm tra các yếu tố đó, dựng **ba RabbitMQ nodes có PV riêng** trên lab VM/Kubernetes/Cluster Operator, chạy theo đúng supported upgrade table và đảm bảo nội dung message giả/qa.

## 24. Lab nâng cao: thiết kế diễn tập trên ba nodes

Thay vì đưa ra một script “kill rồi upgrade” trên cluster production, bài lab ba node nên là **một kế hoạch kiểm thử có tiêu chí rõ**:

| Phase | Bước thực hiện | Điều phải chứng minh |
|---|---|---|
| Baseline | 3 nodes cùng release nguồn, quorum queue 3 members | Queue majority, confirms/ACK, metrics/alerts |
| Preflight flags | List stability/state, bật missing source stable flags | Không còn required missing |
| Upgrade node C | Graceful stop, thay image/package, rejoin | Hai nodes còn majority, C catch-up |
| Upgrade node B | Chỉ sau C healthy | Không có replica sync pending |
| Upgrade node A | Chỉ sau B healthy | 3/3 nodes cùng release đích |
| Target flags | Review rồi enable stable flags mới | Old nodes không còn; flags enabled |
| Failure drill | Consumer reconnect, publisher confirm unknown, replay | Không duplicate business side effect |
| Rollback drill | Trên **một clone riêng trước activation checkpoint** | Recovery plan/RPO/RTO được xác minh |

### Khepri migration drill

Nếu tập trung vào `4.1 → 4.2 → 4.3` với cluster có data cũ, nên kiểm tra riêng:

1. Snapshot/backup được tạo **theo quy trình consistency của RabbitMQ**; không chụp ba PV đang ghi ở các thời điểm tùy tiện.
2. Trước khi enable Khepri ở 4.2, ghi baseline metadata count, traffic, disk/memory, connection churn.
3. Giảm workload topology churn, bật `khepri_db` trong maintenance window.
4. Quan sát giai đoạn metadata write pause/timeout; app retries không được tạo double-charge.
5. Xác minh migration xong, definitions vẫn đủ, queue/stream members, publish/consume bình thường.
6. **Chỉ khi 4.2 healthy Khepri** mới bắt đầu 4.3/4.4 path.

Không thực hiện trên production khi chưa được chủ sở hữu RabbitMQ data phê duyệt.

## 25. Troubleshooting: feature flags và upgrade failure

| Triệu chứng | Giả thuyết thường gặp | Kiểm tra | Hướng xử lý an toàn |
|---|---|---|---|
| Node target từ chối start | Source required flag chưa bật | Logs, flags source, release notes | Khôi phục/migrate trong release nguồn theo runbook; không reset data |
| Flag mới hiện `unsupported` | Cluster còn node cũ không biết flag | `cluster_status`, per-node versions | Đợi nâng hết nodes rồi mới enable |
| `enable_feature_flag all` thất bại | Node offline, unsupported flag, migration error | Logs, cluster partitions, stability | **STOP**, sửa health/compatibility |
| Node cũ không rejoin sau khi bật flag | Target flag mới enabled, old node không support | Flags/versions logs | Không disable; dùng supported recovery/blue-green |
| 4.2→4.3 boot fail | Khepri chưa enabled/migration incomplete | `khepri_db` state, 4.2 migration logs | Hoàn thành migration ở 4.2 trước |
| 3.13 Khepri ON không nâng 4.x | Experimental format incompatible | Flags/source docs | **Blue-green**, không in-place |
| Erlang VM crash khi update package | OTP version unsupported/libraries | `rabbitmq-diagnostics status`, version matrix | Cài OTP compatible theo target |
| Cluster 3/3 Pods nhưng 2/3 running nodes | Peer discovery/cookie/TLS/plugin boot | RabbitMQ cluster_status/logs | Sửa root cause, không upgrade node kế |
| `Plugin not found/failed to start` | Third-party plugin không build cho target | `rabbitmq-plugins list -e`, logs | Build/release compatible, không xóa exchange data |
| Management UI lỗi JavaScript sau upgrade | Browser cache/localStorage version cũ | UI devtools, API health | Clear domain browser data/cache |
| Publisher confirm latency tăng sau node upgrade | Quorum leader election/IO/metadata migration | Disk/leader/alarms/confirms | Đợi catch-up, giảm load, không upgrade thêm |
| Consumer redelivery tăng | Node restart, unacked messages requeued | Unacked, DLQ, app logs | Idempotency/retry; reconcile side effects |
| Queue mất leader khi node dừng | Quorum queue thiếu majority | `quorum_status` / critical checks | Khôi phục replicas, dừng rolling |
| Disk alarm/blocked publishers | Headroom thiếu lúc replica catch-up | `rabbitmq-diagnostics alarms`, disk metrics | Thêm capacity/giảm tải |
| “Rollback đổi image cũ” thất bại | Target flags/schema đã irreversible | Activation checkpoint, backups | DR/blue-green restore |
| `RABBITMQ_FEATURE_FLAGS` không có tác dụng | Node đã boot trước, state persistent | Data directory/PV state | Dùng approved CLI/management ở cluster healthy |

### Mẹo phân biệt lỗi startup và lỗi ứng dụng

- **Node không start:** ưu tiên logs, Erlang/OTP, required flags, metadata store, permissions/PV.
- **Node start nhưng không join:** ưu tiên flag compatibility hai chiều, Erlang cookie, node name, inter-node networking, partition.
- **Node join nhưng queue unavailable:** ưu tiên queue member majority/leader và replica catch-up; không chỉ `cluster_status`.
- **Queue available nhưng app không xử lý:** ưu tiên routing keys, mandatory returns, consumer permissions, listener exceptions, DB/outbox.

Một ticket “RabbitMQ 4.4 lỗi sau upgrade” chưa đủ để phân loại. Cần **exact source/target versions, flag states, cluster membership, queue type, Erlang/plugins versions, logs/metrics và mốc thời gian**.

## 26. Observability và SLO trước/sau nâng cấp

Feature flag activation/metadata migration là **control-plane event** có thể ảnh hưởng data plane. Để biết nâng cấp thành công, cần so trước/sau cùng workload và health:

| Chỉ số | Vì sao cần xem? | Tình huống xấu cần dừng |
|---|---|---|
| Node versions/health | Đủ nodes đã target và rejoin | Mixed-version kéo dài hoặc node unavailable |
| Feature flag states | Source stable/target stable đúng checkpoint | Required disabled hoặc unsupported sau rollout |
| Queue/stream leader & members | Replicated data có majority/catch-up? | Thiếu leader/majority hoặc sync pending |
| Memory/disk alarms, FD | Recovery/IO có làm hết headroom? | Publishers blocked, disk_alarm |
| Publisher confirm p95/p99, NACK/return | Có thay đổi chấp nhận publish/routing? | Timeout/unroutable tăng bất thường |
| Connections opened/closed | Có reconnect storm do mỗi Pod restart? | Client thrash/heartbeat/TLS lỗi |
| Queue Ready/Unacked, oldest age | Backlog và in-flight có phục hồi? | Queue drain chậm vượt SLA |
| ACK/s, redelivery/s, DLQ rate | Consumer xử lý hữu ích hay retry loop? | Redelivery cao và business success giảm |
| App latency/error rates | End-to-end business SLO | Transaction timeout/double-charge |
| Outbox pending/oldest age | Publish không có confirm đã được reconcile? | Outbox age vượt SLO |
| DB audit/inbox duplicates | Business correctness | Duplicate side effects hoặc missing event |
| Prometheus target health | Monitoring có thật đang thấy từng node? | `up=0` bị hiểu nhầm là metric 0 |

### Dashboard tối thiểu

```text
RabbitMQ cluster versions: 4.4.x / 4.4.x / 4.4.x
Feature flags (target): stable enabled, unsupported none
Node healthy: 3/3; alarms: none
Quorum queue A: leader present; members 3/3
Publisher confirms: p99 <= defined SLO, no unexpected returns
Consumer ACK: successful business commits consistent with ACKs
Backlog oldest age: <= defined SLO
Retry/DLQ: no unexplained spike
Outbox: pending growth controlled
```

**Các dòng là hình mẫu tiêu chí chứ không phải giá trị thực đã đo.** Với RabbitMQ 4.4, monitoring production nên dùng Prometheus/Grafana và thu theo từng node, không scrape một Service VIP ngẫu nhiên rồi cộng metrics cluster-wide nhiều lần.

### Vì sao performance có thể thay đổi dù flags đúng?

Một release mới có thể đổi scheduling, memory management, queue leader behavior, Khepri metadata path hoặc plugin implementation. “No errors in RabbitMQ logs” không chứng minh throughput/latency giữ nguyên. Chạy load test có **persistent messages, publisher confirms, consumer ACK, quorum queue members** và payload distributions gần production; nếu benchmark bật autoAck/nonpersistent thay vì production semantics, kết quả không so sánh được.

## 27. Case study: lựa chọn upgrade path và checkpoint

### Case A — `4.3 → 4.4`, rolling supported

Cluster ba nodes chạy 4.3, stable feature flags của 4.3 đều enabled, quorum queues ba members healthy. Target 4.4 nằm trong supported rolling table.

**Kế hoạch:** kiểm tra OTP/plugin versions, backup, lần lượt nâng node C→B→A; mỗi lần đợi rejoin/catch-up; không enable flags mới 4.4 cho đến khi **3/3** nodes 4.4. Sau khi smoke tests đạt, owner duyệt `enable_feature_flag all` của 4.4 rồi ghi activation checkpoint.

**Không đúng:** nâng C lên 4.4 và lập tức enable mọi flag mới trên C; nodes A/B 4.3 có thể không còn support flags đã bật.

### Case B — `4.1 → 4.4`, cần intermediate

Operator muốn đổi image trực tiếp 4.1 sang 4.4 vì “cùng major version”. Bảng chính thức **không** có đường 4.1→4.4 trực tiếp.

**Kế hoạch:** 4.1 stable flags→upgrade 4.2→test/enable Khepri và stable flags 4.2→upgrade 4.4 (direct path 4.2→4.4 được hỗ trợ)→enable 4.4 stable flags. Không gộp **4.1→4.2 migration và 4.2→4.4 rolling** thành một change không có checkpoint/DR.

### Case C — `3.13 + experimental khepri_db ON → 4.x`

Đây là trường hợp **không thể rolling in-place** do khác biệt schema/metadata. 

**Kế hoạch:** dựng GREEN 4.x, kiểm thử queue types/definitions/plugin compatibility, Federation/Shovel/outbox replay, cutover consumers rồi publishers với xác nhận và đối soát eventIds. Giữ BLUE cho rollback window. Không cố dùng `enable_feature_flag all` rồi coi Khepri 3.13 tương thích.

### Case D — `4.2 Mnesia → 4.3`, missing `khepri_db`

Một cluster được tạo từ 4.1, đã lên 4.2 nhưng chưa enable `khepri_db`. Upgrade trực tiếp node đầu tiên sang 4.3 gặp required flag/metadata incompatibility.

**Kế hoạch:** dừng rollout, khôi phục cluster nguồn theo runbook (không xóa data), đảm bảo mọi node về 4.2 healthy, làm **Mnesia→Khepri** riêng có monitoring và verified backup, đợi migration hoàn tất rồi mới nâng sang 4.3. Đây là ví dụ vì sao flags là **gate trước version bump**.

### Case E — `3.13 → 4.0` còn mirrored classic queues

Đường release có thể hỗ trợ nhưng workload vẫn phụ thuộc classic queue mirroring `ha-mode` đã bị loại trong 4.0. **Bật feature flags không tự chuyển dữ liệu sang quorum queues**.

**Kế hoạch:** đánh giá/migrate queue types, queue naming và topology versioning, outbox/inbox, retry/DLQ, member distribution, cutover clients trước khi đổi broker binaries. Không biến migration queue semantics thành thao tác redeclare trên queue đang có dữ liệu.

### Case F — Sau nâng cấp, Grafana báo queue depth “bằng 0”

Prometheus metric chi tiết không còn xuất hiện vì endpoint/family/labels đã thay đổi hoặc scrape target sai. Không thấy series **không có nghĩa queue rỗng**.

**Kế hoạch:** đối chiếu `rabbitmqctl list_queues`/Management API, `/metrics` aggregated vs `/metrics/detailed`, actual queue labels và Prometheus target `up`. Chỉ kết luận data loss sau khi có bằng chứng queue state, publish/ACK/TTL/DLX/audit.

## 28. Runbook quyết định “go / hold / abort”

| Thời điểm | **GO** khi | **HOLD/ABORT** nếu |
|---|---|---|
| **T-Preflight** | Path, OTP, plugins, backups, flags, quorum đều được xác minh | Một gate chưa có evidence |
| **Trước node 1** | 3/3 healthy, no critical, load/headroom đủ | Partition, disk/memory alarm, sync pending |
| **Sau node 1** | Rejoin, queue members catch-up, SLO okay | Node failed/unsupported flags, quorum degraded |
| **Trước node 2** | Node 1 đã ổn, không critical, two-node majority sẵn | Bất kỳ member chưa catch-up |
| **Sau node cuối** | 3/3 target, app smoke tests pass | Lẫn version/queue backlog bất thường |
| **Trước target flags** | Final acceptance, owner đồng ý irreversible checkpoint | Chưa chắc rollback hoặc unresolved incident |
| **Sau target flags** | States enabled, data/metrics checks pass | Failures → DR/blue-green; không disable |

### Mẫu change record có thể review

```text
CHANGE: RMQ-CHANGE-2026-008
SOURCE / TARGET: RabbitMQ 4.2.latest-patch -> 4.4.latest-patch
UPGRADE PATH: official direct 4.2 -> 4.4
ERLANG/OTP: [actual current] -> [supported target]
PLUGINS: bundled + third-party inventory, compatible builds signed
CLUSTER: 3 nodes / AZ placement / queue quorum 3 members
PRE-FLAGS: all source stable enabled; khepri_db migrated
PRE-SLO: confirm p99, ACK rate, DLQ, oldest age, CPU/disk
STEPS: C -> B -> A (one at a time), wait sync & health
GO/NO-GO: verified at each step
TARGET-FLAGS: enable only after 3/3 target; approval recorded
ROLLBACK: pre-checkpoint tested restore/DR; after-checkpoint blue-green
RECOVERY: outbox/inbox/duplicate reconciliation owner
FINAL: evidence attached, no blocked publishers, SLO pass
```

**Không có giá trị “latest-patch” cố định trong file mẫu**: phải thay bằng exact version/digest đã được chốt trong ngày thay đổi, và đính kèm release notes đó. Không tự đưa bảng 4.4 vào một playbook chạy năm sau mà không cập nhật.

## 29. Các anti-pattern nguy hiểm khi nâng cấp

| Anti-pattern | Vì sao sai | Thực hành đúng |
|---|---|---|
| “Bật all flags trên node đầu tiên đã nâng lên target” | Old nodes có thể không support flags mới | Chờ all nodes target |
| Bỏ qua stable flags sau một đợt upgrade | Flag có thể trở thành required ở release sau | Enable + verify sau mỗi release hop |
| Dùng feature flags như runtime config toggle | Không thể disable | Chọn RabbitMQ config/policies cho cấu hình |
| Nghĩ `all` chỉ bật flags nhỏ | Có thể migrate Khepri trên 4.2 | Review từng flag, maintenance window |
| Bật experimental feature chỉ để thử production | Có thể không hỗ trợ upgrade sau | Lab riêng, docs và review |
| Xem `unsupported` là bug CLI | Old node có thể không biết flag | Kiểm tra mixed-version membership |
| Fresh node flags giống upgraded PVC node | Fresh boot bật stable flags mặc định | So actual state, không đoán |
| Đặt `RABBITMQ_FEATURE_FLAGS` để sửa node đang chạy lâu | Chỉ xét initial boot | Dùng approved enable CLI |
| Đổi 4.0→4.4 trực tiếp | Không được hỗ trợ rolling path | Qua 4.2 hoặc blue-green |
| Bỏ qua Erlang OTP matrix | Broker có thể không start | Check release-specific supported range |
| Copy third-party plugins cũ sang target | Plugin API/binary có thể đổi | Build/test compatible release |
| Classic mirrored queue trên 4.0 vẫn HA như 3.x | Mirroring bị loại ở 4.0 | Migration quorum/streams |
| `3.13 + Khepri` “rollback flag rồi nâng” | Flags không disable; data incompatible | Blue-green |
| Xóa PVC để node có flag mới sạch | Mất node identity/data/quorum | Giữ PV và dùng proper upgrade |
| Upgrade hai quorum members cùng lúc | Mất 2/3 majority | Dừng từng node, chờ catch-up |
| Dừng khi PDB/quorum-critical cảnh báo | Bypass bảo vệ replica | Khôi phục quorum, bảo trì sau |
| Chỉ xem Kubernetes 3/3 Pods Ready | RabbitMQ queue có thể mất majority | Cluster/queue metrics + app smoke |
| Coi publisher confirm là DB commit | Hai ACK khác tầng | Consumer audit/idempotency |
| Thay image về old version sau target flags | Old node có thể không boot/rejoin | Restore/blue-green theo runbook |
| Backups chỉ có definitions | Không chứa messages | Queue data/DR/outbox replay |
| Benchmark autoAck để chứng minh quorum HA throughput | Đổi reliability semantics | Test real durability/ACK/confirm |
| Xóa queue backlog để pass post-check | Mất data/ẩn lỗi | Diagnose TTL/DLQ/handler lag |
| Kết nối Java client list sang hai clusters | Có thể publish/consume sai cluster | Hai connection scopes và cutover |
| Bật flags khi cluster partition | State propagation không an toàn | Fix cluster health trước |
| Chỉ đọc release notes target | Intermediate changes/deprecations bị bỏ | Review release notes toàn tuyến |

## 30. Câu hỏi tự kiểm tra

1. Tại sao RabbitMQ cần feature flags để cho phép mixed-version cluster khi rolling upgrade?
2. `enabled`, `disabled` và `unsupported` khác nhau thế nào?
3. Cột `stability` trong `list_feature_flags` có những giá trị gì?
4. Vì sao `provided_by` hữu ích khi kiểm tra third-party plugin?
5. Node có được bật flag mà một cluster member chưa hỗ trợ không?
6. Sau khi enable flag, có thể disable để rollback không?
7. `rabbitmqctl enable_feature_flag all` có tự bật experimental flags không?
8. Khi nào nên bật stable flags của release đích?
9. Tại sao không bật target flags khi vẫn còn old-version nodes?
10. Khi nào phải bật source stable flags?
11. Vì sao fresh node và upgraded node có thể có flag state khác nhau?
12. `RABBITMQ_FEATURE_FLAGS` có tác dụng trên node đã có persistent data không?
13. Trong bảng nâng cấp 4.4, 4.0 có nâng trực tiếp 4.4 không?
14. Có thể nâng trực tiếp 4.2 lên 4.4 theo bảng hiện hành không?
15. Vì sao không suy mọi release phải qua đúng một minor increment?
16. RabbitMQ 4.2 có điểm mới gì về metadata store đối với cluster tạo mới?
17. RabbitMQ 4.3+ yêu cầu metadata store gì?
18. `khepri_db` có thể gây thay đổi gì khi bật trên 4.2 cluster cũ?
19. Vì sao Mnesia→Khepri migration nên diễn ra ngoài peak load?
20. Có thể quay lại Mnesia bằng cách disable Khepri sau migration không?
21. Vì sao `3.13 + experimental Khepri` không có rolling path sang 4.x?
22. Classic queue mirroring bị loại trong phiên bản nào?
23. Vì sao RabbitMQ version và Erlang/OTP version cần được kiểm tra riêng?
24. Bundled plugin và third-party plugin khác nhau ở trách nhiệm compatibility?
25. Trong cluster ba node có quorum queue ba members, có thể dừng hai nodes cùng lúc không?
26. Tại sao phải chờ replica catch-up trước khi upgrade node kế?
27. `rabbitmqctl cluster_status` có thay `rabbitmq-queues quorum_status` cho mọi queue không?
28. RabbitMQ feature flags enabled có chứng minh client business SLO đạt không?
29. Khi publisher mất connection trước confirm, outcome là gì?
30. Vì sao consumer phải xử lý idempotent sau node restart?
31. Definitions backup có giữ message bodies không?
32. Vì sao blue-green tạo được rollback window tốt hơn cố downgrade image?
33. Khi chuyển messages bằng Federation/Shovel, phải kiểm tra những gì về ordering/duplicate?
34. Trên Kubernetes, vì sao không xóa PVC để giải quyết node boot lỗi?
35. Nếu Prometheus series theo queue biến mất sau upgrade, có thể kết luận queue rỗng không?
36. Khi stable flag target đã bật, liệu node old version có luôn rejoin được không?
37. Một patch upgrade cùng release series có được phép skip patch versions không?
38. Feature flag “required” được bật trước target hay chỉ sau khi nâng xong?
39. Trong case 4.1→4.4, intermediate release nên đi qua phiên bản nào?
40. Những bằng chứng nào xác nhận upgrade hoàn thành thực sự?

**Đáp án gợi ý:** (1) giữ behavior/metadata tương thích giữa old/new nodes; (2) đã bật/chưa bật/old member không hỗ trợ; (3) experimental/stable/required; (4) nhận biết plugin dependency; (5) không; (6) không; (7) không; (8) sau khi mọi node lên target và healthy; (9) old node không hiểu/không rejoin; (10) trước upgrade source→target; (11) fresh boot stable default on, upgraded node giữ flags cũ; (12) không; (13) không, qua 4.2; (14) có theo bảng 4.4 nếu đủ các điều kiện; (15) supported paths có ngoại lệ được duyệt; (16) Khepri default cho cluster mới; (17) Khepri required; (18) migrate metadata Mnesia→Khepri; (19) resource load và pause operations; (20) không; (21) schema/protocol thay đổi từ 4.0; (22) 4.0; (23) runtime compatibility riêng; (24) third-party phải build/test tương thích; (25) không nếu muốn giữ majority; (26) tránh mất quorum; (27) không; (28) không; (29) UNKNOWN; (30) redelivery/duplicate; (31) không; (32) cluster nguồn vẫn độc lập/chưa đổi data format; (33) routing, lag, duplicates, sequence IDs; (34) data/node identity; (35) không, metric scraping/labels có thể sai; (36) không; (37) có trong cùng series nếu release notes/OTP cho phép; (38) trước target version yêu cầu; (39) 4.2; (40) flags/version/quorum healthy + confirms/ACK/business SLO + logs/DR evidence.

## 31. Ghi nhớ

- **Feature flags là cơ chế tương thích để rolling upgrade RabbitMQ**, không phải thông số tùy biến bật/tắt tự do. **Enabled không thể disabled**.
- Trước khi nâng: kiểm tra **supported upgrade path**, Erlang/OTP matrix, release notes, plugins, resource headroom, quorum health, backup/restore và **source stable flags**.
- Trong mixed-version cluster, **không bật target stable flags mới** khi old members chưa được nâng. Sau node cuối cùng khỏe mạnh, mới review rồi bật flags mới.
- Với RabbitMQ 4.4 upgrade table, **4.2→4.4** trực tiếp được hỗ trợ; **4.0/4.1/3.13→4.4** cần đi qua 4.2. Một path không trong bảng không được tự suy hợp lệ.
- Khepri là default cho cluster mới từ **4.2**, required từ **4.3**; cluster 4.2 còn Mnesia phải hoàn tất `khepri_db` migration **trước khi lên 4.3+**.
- Cluster **3.13 đã bật experimental Khepri** không có in-place rolling path lên 4.x, cần blue-green. RabbitMQ 4.0 cũng **loại bỏ classic mirrored queues**, phải migration queue type riêng.
- Fresh node thường boot với stable flags enabled, upgraded node giữ state qua data directory/PVC; **không xóa PVC** để sửa flag/version.
- Nâng từng node, giữ majority của quorum queues/Khepri metadata, đợi leader/member catch-up; **PDB/Pod Ready không thay được RabbitMQ queue health checks**.
- Rollback sau target flag activation **không phải đổi image cũ**; phải có DR/blue-green/restore và business event reconciliation.
- Chỉ đóng change khi **RabbitMQ versions + flags + queue membership + publisher confirms + consumer ACK/business correctness + SLO + DR evidence** đều đạt.

## Tài liệu tham khảo

- [RabbitMQ — Feature Flags](https://www.rabbitmq.com/docs/feature-flags): state, stability, compatibility rules, CLI và irreversible enable.
- [RabbitMQ — Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade): supported rolling upgrade paths theo release series, strategies, Erlang/plugins.
- [RabbitMQ — Rolling (in-place) Upgrade](https://www.rabbitmq.com/docs/rolling-upgrade): preflight flags, node-by-node, quorum safety và enable target flags sau upgrade.
- [RabbitMQ — Blue-Green Deployment](https://www.rabbitmq.com/docs/blue-green-upgrade): definitions/Federation/Shovel, migration/cutover/rollback window.
- [RabbitMQ — Grow-Then-Shrink Upgrade](https://www.rabbitmq.com/docs/grow-then-shrink-upgrade): member replacement và cảnh báo không nên dùng cho cluster-wide upgrades.
- [RabbitMQ — Erlang Version Requirements](https://www.rabbitmq.com/docs/which-erlang): version matrix cho RabbitMQ target.
- [RabbitMQ — 4.2 Khepri: How to Enable](https://www.rabbitmq.com/docs/4.2/metadata-store/how-to-enable-khepri): Mnesia→Khepri migration, data copy/pause và initial boot.
- [RabbitMQ — Khepri and Upgrades](https://www.rabbitmq.com/docs/metadata-store/how-to-enable-khepri): Khepri always enabled từ 4.3, migration precondition.
- [RabbitMQ — 4.2 Khepri FAQ](https://www.rabbitmq.com/docs/4.2/metadata-store/khepri-faq): disable Khepri unsupported, migration/definitions.
- [RabbitMQ — 4.0 What's New](https://blog.rabbitmq.com/docs/4.0/whats-new): classic queue mirroring removed và Khepri support.
- [RabbitMQ — Deprecated Features](https://www.rabbitmq.com/docs/deprecated-features): những behavior không còn ở phiên bản mới.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_feature_flags`, `enable_feature_flag`, `cluster_status`.
- [RabbitMQ — rabbitmq-diagnostics Manual](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): status, alarms, quorum-critical checks.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): leader election, majority, member placement, data safety.
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): definitions vs message data, consistency/restore.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): membership, partitions, metadata and Khepri.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): node/queue/connection metrics và upgrade acceptance.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): connection recovery, publisher confirms, consumer ACK.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms, mandatory returns, RabbitTemplate.
- [RabbitMQ Cluster Operator — Using the Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator): RabbitmqCluster image updates, StatefulSet lifecycle và PDB.
