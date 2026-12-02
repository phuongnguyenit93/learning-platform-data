# Ma trận tương thích RabbitMQ, Erlang, plugin và Java client

> **Chương:** Vận hành và nâng cấp  
> **Phạm vi:** RabbitMQ cluster sử dụng AMQP 0-9-1, quorum/classic queues, plugins chính thức và cộng đồng, Java client trực tiếp hoặc Spring AMQP/Spring Boot. Bài học hướng dẫn xây dựng và duy trì **ma trận tương thích nhiều chiều**, xác minh đường nâng cấp, thử nghiệm trước production và chuẩn bị khôi phục khi có phiên bản không tương thích.
>
> **Mốc đối chiếu:** 28/11/2026. Các ví dụ RabbitMQ 4.2–4.4 và Erlang/OTP dưới đây dựa trên tài liệu chính thức đang công bố tại thời điểm đó. **Ma trận phiên bản có thể thay đổi sau ngày này; trước mỗi triển khai phải kiểm tra lại tài liệu RabbitMQ, Erlang, plugin, Spring và release notes cho đúng patch version.** Không coi số trong bài là một lockfile đủ để deploy.

## 1. Vì sao nâng một thành phần lại có thể làm cả hệ thống ngừng chạy?

Một dịch vụ đặt hàng dùng:

- RabbitMQ cluster ba nodes, quorum queue `orders.created.q`, exchange `orders.events`.
- Erlang/OTP do package manager hoặc container image cung cấp.
- Plugin `rabbitmq_management`, `rabbitmq_prometheus` và plugin cộng đồng `rabbitmq_delayed_message_exchange`.
- Java producer sử dụng `com.rabbitmq:amqp-client`, consumer viết bằng Spring Boot/Spring AMQP.
- TLS/AMQPS, publisher confirms, consumer ACK, retry, DLX/DLQ và idempotency ở database.

Khi nâng RabbitMQ từ dòng 4.1 lên 4.4, một người chỉ đổi Docker image tag rồi restart lần lượt. Một số vấn đề có thể xảy ra:

1. **Không có đường rolling upgrade trực tiếp** từ RabbitMQ 4.1.x lên 4.4.x; phải đi qua release series được hỗ trợ.
2. Erlang/OTP quá cũ hoặc quá mới cho **patch RabbitMQ cụ thể** khiến node từ chối khởi động hoặc join cluster.
3. Plugin cộng đồng cũ được biên dịch cho RabbitMQ khác có thể không load hoặc hoạt động khác.
4. Feature flags bị bỏ quên; version mới đòi những flags đã được bật trước bước nâng cấp.
5. Java client hoặc Spring dependencies vẫn mở được TCP nhưng hành vi retry, TLS, confirms, converter hoặc message properties thay đổi.
6. Khi có một node đang offline, restart thêm node có thể làm quorum queue mất majority.
7. Nếu migration cần rollback, **downgrade dữ liệu RabbitMQ không được bảo đảm hỗ trợ**.
8. Queue còn message hoặc producer có `IN_DOUBT`; một phép thử “connect OK” không chứng minh data safety.

**Bài toán không phải tìm một “phiên bản mới nhất” duy nhất.** Phải kiểm tra cả tập phiên bản, đường chuyển trạng thái và các nghiệp vụ cần giữ đúng.

### Kết quả học tập

Sau bài này, người học có thể:

1. Xác định bốn nhóm tương thích: **RabbitMQ ↔ Erlang/OTP**, **RabbitMQ ↔ plugin**, **Java/JDK ↔ client/framework**, **AMQP client ↔ RabbitMQ protocol/feature**.
2. Đọc bảng hỗ trợ Erlang **theo patch RabbitMQ**, không suy đoán theo số major.
3. Phân biệt **version technically runs**, **officially supported**, **tested by team** và **approved for production**.
4. Tìm đường rolling upgrade được hỗ trợ, hiểu feature flags và mixed-version cluster.
5. Xác định rủi ro plugin bundled, third-party `.ez` và plugin không còn bảo trì.
6. Đặt phiên bản Java client/Spring AMQP/Spring Boot theo JDK, protocol và dependency management.
7. Tạo bill of materials, ma trận CI, integration tests, fault tests và tiêu chí nghiệm thu.
8. Lập runbook xử lý startup failure, plugin load error, channel exception và TLS incompatibility.
9. Quyết định khi nào rolling upgrade, khi nào blue-green migration phù hợp hơn.
10. Xây dựng quy trình cập nhật ma trận có nguồn, ngày xác minh, owner và bằng chứng.

## 2. Ma trận tương thích không phải một cặp phiên bản

Một stack RabbitMQ thực tế có nhiều trục:

```mermaid
flowchart TD
    R[RabbitMQ exact patch] --> E[Erlang/OTP and OpenSSL]
    R --> M[Cluster mixed-version + feature flags]
    R --> P[Bundled / third-party plugins]
    R --> Q[Queue type, metadata store, policies]
    J[JDK + OS/architecture] --> C[AMQP Java client version]
    C --> SP[Spring AMQP / Spring Boot BOM]
    SP --> APP[App serialization, retry, ACK semantics]
    C --> PROTO[Protocol AMQP 0-9-1, AMQP 1.0, Stream]
    PROTO --> R
    APP --> SLO[End-to-end business SLO + idempotency]
    Q --> SLO
```

**Cùng một phiên bản RabbitMQ** nhưng kết quả có thể khác vì:

- Node dùng Erlang/OTP khác nhau hoặc metadata store Khepri khác.
- Cluster upgrade in-place so với tạo cluster mới.
- Plugin third-party được build cho RabbitMQ release khác.
- Java client 5.x dùng AMQP 0-9-1 so với Java AMQP 1.0 client hoặc Stream Java Client.
- Spring Boot quản lý dependency qua BOM, nhưng ứng dụng override version thủ công.
- RabbitMQ hỗ trợ protocol nhưng optional arguments hoặc feature đang deprecated/removed.
- Queue có replication, consumer prefetch, Single Active Consumer, retry/DLX hoặc publisher confirms khác.
- TLS client certificates, cipher suites, OpenSSL và hostname verification không tương thích.

Vì vậy cần một **ma trận nhiều tầng**, không chỉ cột `rabbitmq_version` và `erlang_version`.

## 3. Định nghĩa rõ ý nghĩa của nhãn tương thích

| Nhãn trong ma trận | Ý nghĩa | Có được triển khai production ngay? |
| --- | --- | --- |
| **SUPPORTED** | Nhà sản xuất công bố tổ hợp được hỗ trợ cho phiên bản/phạm vi này | Chưa; còn phải test ứng dụng |
| **CONDITIONALLY_SUPPORTED** | Hỗ trợ có điều kiện (ví dụ chỉ cluster mới, plugin cụ thể, migration path riêng) | Chỉ sau khi chứng minh điều kiện |
| **UNSUPPORTED** | Nhà sản xuất không hỗ trợ hoặc version đã EOL | Không, trừ exception rủi ro được phê duyệt |
| **UNVERIFIED** | Chưa có nguồn hoặc chưa chạy test | Mặc định chặn production |
| **TESTED_PASS** | Nhóm đã test một tổ hợp rõ ràng | Chưa tự đồng nghĩa supported/EOL safe |
| **TESTED_FAIL** | CI/staging phát hiện lỗi | Chặn rollout |
| **APPROVED** | Tổ hợp được phê duyệt cho workload và failure model cụ thể | Có thể triển khai theo change procedure |

**Một plugin có thể “chạy trên máy dev” nhưng không officially supported.** Một Java client có thể kết nối và publish nhưng chưa test consumer cancellation, TLS rotation, channel recovery hoặc quorum failover. Một patch hợp lệ trên cluster **mới** chưa chắc có đường **rolling upgrade** từ patch đang chạy.

### Metadata mỗi dòng ma trận

Mỗi decision nên có:

```text
component
current_exact_version
target_exact_version
scope (cluster/node/VM/container/K8s/app)
status (supported/conditional/unsupported/unverified)
source_url + verified_at
conditions/known_issues
test_run_id + environment
owner + approval
rollback_or_migration_plan
```

Không lưu một giá trị `yes` chung chung mà không biết nguồn, phạm vi hoặc ngày kiểm chứng.

## 4. Những nguồn chính thức phải ưu tiên

| Quyết định | Tài liệu nguồn | Câu hỏi |
| --- | --- | --- |
| RabbitMQ ↔ Erlang/OTP | [Erlang Version Requirements](https://www.rabbitmq.com/docs/which-erlang) | Exact patch dùng OTP nào? |
| RabbitMQ upgrade path | [Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade) | Có được rolling trực tiếp? |
| Mixed-version rules | [Rolling Upgrade](https://www.rabbitmq.com/docs/rolling-upgrade) | Hai release series coexist được bao lâu? |
| Feature flags | [Feature Flags](https://www.rabbitmq.com/docs/feature-flags) | Flag nào phải bật trước bước nâng cấp? |
| Built-in plugins | [Plugins](https://www.rabbitmq.com/docs/plugins) | Plugin có đi cùng bản RabbitMQ? |
| Community plugins | [Community Plugins](https://www.rabbitmq.com/community-plugins) | Artifact nào build cho target release? |
| Java AMQP 0-9-1 | [Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) | JDK, recovery, confirms, API? |
| Java library support | [Java Libraries](https://www.rabbitmq.com/client-libraries/java-versions) | Branch nào đang được hỗ trợ? |
| Spring framework integration | [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) | Listener, converter, dependencies, ACK? |
| Spring Boot integration | [Spring Boot AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html) | Starter/protocol/config keys có thay đổi? |
| Actual release changes | RabbitMQ/Spring/GitHub release notes | Breaking changes, removals, security fixes? |

Không lấy một blog cũ hoặc câu trả lời Stack Overflow làm **nguồn duy nhất** cho ma trận của production. Các trang tài liệu có thể cập nhật; vì vậy giữ timestamp và commit/tag source được review.

## 5. RabbitMQ chạy trên Erlang/OTP: hai vòng đời khác nhau

RabbitMQ server chạy trên Erlang VM (BEAM). Erlang/OTP bao gồm runtime, distributed systems components, TLS/crypto libraries và nhiều hệ thống con mà RabbitMQ dựa vào.

**RabbitMQ version không quyết định rằng bất kỳ OTP nào mới hơn cũng chạy được.** Ví dụ thay đổi Erlang distribution/TLS ở OTP major mới có thể làm cluster mixed-version không tương thích hoặc plugin không hoạt động.

```mermaid
flowchart LR
    OS[OS / container base + OpenSSL] --> OTP[Erlang/OTP]
    OTP --> RMQ[RabbitMQ broker]
    RMQ --> PL[Server plugins]
    RMQ --> QC[Quorum / classic / streams]
    JVM[Java runtime] --> CLI[Java AMQP client]
    CLI -->|AMQP over TCP/TLS| RMQ
```

Lưu ý:

- **Erlang/OTP runtime nằm phía broker**, không phải dependency mà Java producer phải nhúng vào JVM.
- **JDK runtime nằm phía ứng dụng Java**, không phải điều kiện để RabbitMQ node startup.
- Java client nói chuyện với RabbitMQ qua AMQP wire protocol và TLS; nó **không join RabbitMQ cluster qua Erlang distribution**.
- Erlang cookie dành cho nodes/CLI, không phải AMQP username/password.

### Tại sao nên pin patch, không chỉ major?

`4.3.5` và `4.3.7` cùng release series 4.3 nhưng **khác mức hỗ trợ OTP**. Với Erlang 29, điểm bắt đầu được hỗ trợ trong RabbitMQ 4.3 là `4.3.7`. Đây là bằng chứng phải thiết kế ma trận ở **exact patch**, không chỉ 4.3.x.

## 6. Ma trận RabbitMQ ↔ Erlang/OTP tham khảo ngày 28/11/2026

Bảng sau tóm tắt **một phần** bảng chính thức của RabbitMQ 4.4 docs. Nó phục vụ hiểu nguyên tắc, **không được dùng thay bảng mới nhất trước deploy**.

| RabbitMQ chính xác / dải patch | Erlang/OTP tối thiểu trong bảng | Erlang/OTP tối đa trong bảng | Lưu ý vận hành |
| --- | --- | --- | --- |
| **4.4.0–4.4.1** | **27.0** | **29.x** | Erlang 28 và 29 được hỗ trợ; chọn patch OTP có hỗ trợ/security fixes |
| **4.3.7–4.3.8** | **27.0** | **29.x** | Hỗ trợ OTP 29 bắt đầu từ `4.3.7` |
| **4.3.6** | **27.0** | **28.x** | Hỗ trợ đầy đủ OTP 28 bắt đầu từ `4.3.6` |
| **4.3.3–4.3.5** | **27.0** | **27.x** | Không chọn OTP 29; OTP 28 có cảnh báo với Khepri/mixed-version |
| **4.3.0–4.3.2** | **26.2** | **27.x** | OTP 26 đã EOL; cần xét đường nâng cả broker và OTP |
| **4.2.9** | **27.0** | **27.x** | Docs ghi chú OTP 28 có điều kiện cluster mới; không tự coi rolling được hỗ trợ |
| **4.2.0–4.2.8** | **26.2** | **27.x** | OTP 28 chỉ hỗ trợ một phần/tình huống đặc biệt; đánh giá Khepri |
| **4.1.0–4.1.8** | **26.2** | **27.x** | OTP 28/29 không hỗ trợ cho dải này |
| **4.0.4–4.0.9** | **26.2** | **27.x** | OTP 27 được hỗ trợ từ 4.0.4 |
| **4.0.1–4.0.3** | **26.2** | **26.2.x** | Dải legacy; không nâng OTP lên 27 mà giữ patch này |
| **3.13.0–3.13.7** | **26.0** | **26.2.x** | Chỉ xem để xây đường migration legacy, không chọn làm new deployment |

Nguồn: [RabbitMQ — Erlang Version Requirements, compatibility matrix](https://www.rabbitmq.com/docs/which-erlang) tại mốc kiểm tra.

**Phân biệt “hỗ trợ kỹ thuật trong bảng” và “bản OTP còn được bảo trì”:** Erlang 26 đã hết vòng đời hỗ trợ theo tài liệu RabbitMQ hiện hành, dù vẫn xuất hiện ở các hàng legacy. Không chọn OTP 26 cho deployment production mới chỉ vì nó thỏa một minimum cũ.

### Cách dùng bảng khi lựa chọn

Ví dụ bạn đang vận hành RabbitMQ `4.3.5` + Erlang `27.x` và muốn đổi Erlang lên `29.x`:

- **Không** nâng mỗi Erlang lên 29 mà giữ RabbitMQ 4.3.5.
- Chọn bản RabbitMQ tương thích OTP 29 (ví dụ ít nhất 4.3.7 theo ma trận tại thời điểm kiểm tra).
- Đọc upgrade path và release notes; xác minh cluster metadata store, plugins và node mixed-version behavior.
- Chạy staging với data/queue topologies tương tự production.
- Chỉ sau khi SLO/failover và plugin test PASS mới thực hiện production rollout.

## 7. Trường hợp Erlang 28 và Khepri đặc biệt dễ sai

Tài liệu RabbitMQ 4.2/4.3 có lưu ý quan trọng: Erlang 28 thay đổi một số thành phần tác động tới **Khepri metadata store** và mixed-version clustering. Một số phiên bản 4.2 hỗ trợ Erlang 28 **chỉ cho cluster mới** hoặc với hạn chế, không đảm bảo nâng Erlang trên cluster có Khepri đang chạy qua rolling upgrade.

**Bài học về logic quyết định:**

```text
Compatible with a fresh standalone cluster
    !=
Supported for rolling upgrade of an existing cluster
    !=
Safe with Khepri, 3rd-party plugins and live quorum queues
```

Tình huống cần ghi riêng trong matrix:

1. Metadata store đang dùng Mnesia hay Khepri?
2. Cluster được **tạo mới** hay **in-place upgrade**?
3. Có node chạy OTP 27 cùng node OTP 28 trong khoảng chuyển không?
4. Target RabbitMQ patch đã xử lý known issue chưa?
5. Erlang distribution protocol giữa các nodes có tương thích không?
6. Có tính năng/plugin dựa vào internal APIs bị thay đổi không?

Khi docs nêu hạn chế, status nên là **CONDITIONALLY_SUPPORTED**, không tự ghi SUPPORTED cho mọi loại cluster.

### Cảnh báo với Khepri ở RabbitMQ 3.13

RabbitMQ 3.13 có hỗ trợ thử nghiệm Khepri; tài liệu upgrade nêu **cluster 3.13 đã bật Khepri không thể nâng in-place lên 4.x** theo đường hỗ trợ thông thường. Cân nhắc **blue-green migration** sang cluster mới; đây là chuyển hệ thống, không phải “đi tắt” rolling upgrade.

## 8. Đồng nhất Erlang trong cluster, không chỉ thỏa mỗi node

Ngay cả khi các RabbitMQ nodes chạy các OTP versions trong danh sách hỗ trợ, RabbitMQ khuyến nghị **cùng Erlang major** trên toàn cluster. Bên ngoài khoảng upgrade ngắn, nên cùng **exact OTP patch**.

| Trạng thái | Đánh giá |
| --- | --- |
| 3 nodes RabbitMQ/OTP đều cùng pinned patch | Cấu hình ổn định dễ support |
| 3 nodes cùng RabbitMQ, OTP 27.2 và 27.3 | Có thể không bị chặn, vẫn phải xác minh/test; không nên duy trì drift |
| RabbitMQ mixed series trong rolling window ngắn | Chỉ chấp nhận khi upgrade path hỗ trợ |
| OTP 27/28 mixed lâu dài, Khepri đang chạy | Không coi là steady-state được hỗ trợ |
| Một node dùng OTP 29 trong khi RabbitMQ patch còn chưa hỗ trợ | Chặn deployment |
| Erlang distribution join từ chối node | Khả năng version/cookie/node-name/TLS conflict; không reset data mù |

RabbitMQ kiểm tra compatibility của Erlang distribution internals khi node join; một node có thể **không được join** dù Erlang version về mặt số học là “cao hơn”.

### Kiểm tra runtime trên từng node

```bash
# Chạy bằng identity được cấp trên các RabbitMQ nodes.
rabbitmq-diagnostics -q status
rabbitmqctl cluster_status

# Kiểm tra command/package/container image version theo nền tảng:
rabbitmqctl version
rabbitmq-diagnostics --version
```

`rabbitmq-diagnostics status` thường hiển thị RabbitMQ/Erlang runtime details; kiểm tra từng node thay vì chỉ xem load balancer. CLI tool binary và broker version có thể khác nếu package/path bị trộn, nên so **runtime info** với **artifact digest/package inventory**.

## 9. Ma trận rolling upgrade RabbitMQ 4.x

Tài liệu [Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade) ngày 28/11/2026 công bố những **đường rolling upgrade trực tiếp giữa release series** sau:

| Từ release series | Có thể rolling trực tiếp đến | Không được suy ra |
| --- | --- | --- |
| **4.3.x** | **4.4.x** | Không tự coi downgrade 4.4 → 4.3 được hỗ trợ |
| **4.2.x** | **4.3.x, 4.4.x** | Vẫn phải kiểm tra Erlang, flags, plugin và release notes |
| **4.1.x** | **4.2.x** | **Không** rolling trực tiếp 4.1 → 4.4 |
| **4.0.x** | **4.1.x, 4.2.x** | **Không** rolling trực tiếp 4.0 → 4.3/4.4 |
| **3.13.x** | **4.0.x, 4.1.x, 4.2.x** | Khepri 3.13 là ngoại lệ quan trọng |
| **3.12.x** | **3.13.x** | Không nhảy thẳng lên 4.4 |
| **Patch trong cùng series** | Có thể bỏ qua patch trung gian theo quy tắc hỗ trợ | Vẫn đọc release notes của tất cả patches giữa hai mốc |

```mermaid
flowchart LR
    A["RabbitMQ 3.13.x"] --> B["4.2.x"]
    C["4.0.x"] --> B
    D["4.1.x"] --> B
    B --> E["4.3.x"]
    B --> F["4.4.x"]
    E --> F
    A -.->|Khepri 3.13 needs separate migration| G["Blue-green fresh cluster"]
```

Sơ đồ là **một phần những cạnh được hỗ trợ**, không hiển thị tất cả. Tài liệu upgrade mới nhất luôn là nguồn quyết định, không dùng biểu đồ tự vẽ làm hợp đồng hỗ trợ vĩnh viễn.

### Ví dụ 4.1.x → 4.4.x

```text
Source: 4.1.x + compatible Erlang/OTP
Hop 1:  4.1.x -> 4.2.x  [supported rolling edge]
        verify health + enable stable flags after completion
Hop 2:  4.2.x -> 4.4.x  [supported rolling edge]
        verify Erlang/OTP version for exact 4.4 patch
        verify plugins, quorum, apps and SLO
Final:  enable new stable flags after all nodes upgraded
```

Không bật các flags chỉ có ở version mới **trước khi những nodes cũ đã rời khỏi mixed-version phase**.

## 10. Feature flags: điều kiện phiên bản chứ không phải feature toggle tùy ý

RabbitMQ feature flags giúp các nodes khác phiên bản cùng tồn tại **trong cửa sổ nâng cấp có hỗ trợ**. Một feature flag được bật chỉ khi các members tương ứng hỗ trợ và sau khi đã bật thì **không thể tắt**.

Điểm cần nhớ:

- Mọi stable flags của **source** phải được bật **trước** khi upgrade sang release đòi chúng.
- Trong mixed-version window, **không** kích hoạt flag chỉ target mới có.
- Sau khi **tất cả nodes** đã lên target và cluster ổn định, enable stable flags mới.
- `rabbitmqctl enable_feature_flag all` chỉ bật **stable flags**, không tự bật experimental ones.
- Một flag sau khi bật có thể chặn node cũ rejoin, ảnh hưởng rollback.
- Nhiều feature flags trở thành **required** trong release tiếp theo.
- Feature flags **không thay thế** đọc release notes của từng upgrade hop.

```bash
rabbitmqctl list_feature_flags

# Xem bảng trạng thái, tùy phiên bản CLI.
rabbitmqctl -q --formatter pretty_table list_feature_flags \
  name state provided_by desc doc_url

# Chỉ chạy sau khi kiểm tra version state và maintenance procedure:
rabbitmqctl enable_feature_flag all
```

Lệnh cuối **thay đổi cluster state, không tự đảo ngược**. Không cài nó thành mỗi `liveness` hoặc chạy bừa trên mọi node trong lúc rolling upgrade. Đưa vào **maintenance gate có người xác nhận**, theo đúng pha được hỗ trợ.

## 11. Mixed-version cluster là trạng thái chuyển tiếp ngắn

Một rolling upgrade hoạt động theo chu trình:

```mermaid
sequenceDiagram
    participant OP as Operator
    participant A as Node A
    participant B as Node B
    participant C as Node C
    participant AP as Java / Spring Clients
    OP->>A: Check not quorum-critical, stop A
    A-->>AP: Connections close, clients recover
    OP->>A: Upgrade RabbitMQ/Erlang and restart
    A-->>OP: Rejoin + replica health
    OP->>B: Only after A healthy, upgrade B
    B-->>OP: Rejoin + replica health
    OP->>C: Only after B healthy, upgrade C
    C-->>OP: Rejoin + replica health
    OP->>A: Enable stable flags after full cluster upgrade
    OP->>AP: Confirm/ACK and business SLO verification
```

**Giới hạn sơ đồ:** có thể queue leadership thay đổi, connections chuyển sang các nodes khác, và không phải node nào cũng an toàn để tắt ở mọi thời điểm. Phải kiểm tra trạng thái quorum queues/streams và alarms trước **mỗi bước**, không chỉ một lần ở đầu đợt.

### Trong cửa sổ mixed-version, tránh

- Thay đổi topology phá hủy dữ liệu hoặc queue type.
- Bật feature flags target-only quá sớm.
- Scale down/restart node thứ hai trước khi node thứ nhất rejoin và replicas khỏe.
- Thêm plugin mới khi chưa chắc mọi node version đều hỗ trợ.
- Tắt publisher confirms hoặc consumer acknowledgements để giảm độ trễ tạm thời.
- Giả định tất cả APIs/metrics đồng nhất trên old/new nodes.
- Để mixed-version cluster chạy nhiều ngày như một trạng thái mục tiêu.

## 12. Erlang và RabbitMQ nên nâng cùng đợt hay tách đợt?

Tài liệu rolling upgrade cho phép **giữ nguyên Erlang** nếu exact Erlang hiện tại được hỗ trợ bởi cả source và target RabbitMQ. Cũng có thể nâng Erlang cùng RabbitMQ để dùng patch được hỗ trợ và tiết kiệm vòng restart, nếu đã test.

| Tình huống | Cách quyết định |
| --- | --- |
| OTP hiện tại nằm trong dải supported của cả source/target | Có thể giữ qua hop, đánh giá security/maintenance |
| Target cần OTP mới hơn mà source không hỗ trợ | Thiết kế version bridge/rolling combination hoặc blue-green |
| Muốn lên OTP 29 với RabbitMQ 4.3.5 | Nâng RabbitMQ patch tới bản hỗ trợ OTP 29 trước/đồng thời theo path |
| Có Khepri và OTP 28 partial support | Tránh suy đoán, kiểm tra chính xác known issue |
| Có plugin Erlang bên thứ ba | Build/test plugin với exact target RabbitMQ/OTP |
| Có TLS/mTLS/Shovel/LDAP | Chạy tests crypto/cert verification sau đổi OTP |

Một cách test thực tế: tạo staging cluster với **source RabbitMQ+OTP**, rồi nâng qua **đúng hops** dự kiến. Đừng chỉ cài fresh RabbitMQ+OTP target và gọi đó là “upgrade tested”; fresh installation có thể không tái hiện metadata/flag/migration state.

## 13. Plugins đi kèm RabbitMQ khác community plugins

RabbitMQ có các plugins đi cùng server distribution, ví dụ:

- `rabbitmq_management`: UI/HTTP API.
- `rabbitmq_prometheus`: Prometheus metrics.
- `rabbitmq_federation` và `rabbitmq_federation_management`.
- `rabbitmq_shovel` và `rabbitmq_shovel_management`.
- `rabbitmq_stream`: RabbitMQ stream protocol.
- `rabbitmq_mqtt`, `rabbitmq_stomp` và các web protocol adapters, khi bản target hỗ trợ.

Các plugin **được đóng gói cùng release RabbitMQ** được nhà sản xuất bảo đảm tương thích với release đi kèm. **Không copy `.ez` built-in của RabbitMQ 4.1 vào plugin folder của RabbitMQ 4.4** để “giữ lại behavior”.

### Ma trận plugin theo nguồn

| Plugin category | Quy tắc phiên bản | Test tối thiểu |
| --- | --- | --- |
| Bundled core plugin | Lấy artifact đi cùng exact RabbitMQ release | Enable/startup/API/routing/metrics |
| Third-party community plugin | Cần artifact được build/đánh giá cho target RabbitMQ/OTP | Startup, topology import, actual message behavior |
| Custom in-house plugin | Rebuild từ source theo target API/OTP/toolchain | Integration/failure/security tests |
| Plugin discontinued | Có thể không còn trong distro/API | Migrate chức năng hoặc dùng replacement |
| Plugin quản lý protocol | Cần client/protocol-specific tests | MQTT/STOMP/Streams handshake và semantics |

Community plugin **không tự được bảo đảm** chỉ vì có tên trên trang chính thức. Trang RabbitMQ Community Plugins nêu bản mới thường build cho release mới, bugfix releases ít ảnh hưởng plugin compatibility nhưng **không có bảo đảm cho mọi phiên bản**.

## 14. Rủi ro `rabbitmq_delayed_message_exchange`

Plugin `rabbitmq_delayed_message_exchange` được nhiều bài thực hành dùng cho delayed events và exchange type `x-delayed-message`. Theo trang [RabbitMQ Community Plugins](https://www.rabbitmq.com/community-plugins) hiện hành, plugin này được đánh dấu **không còn được bảo trì**.

Vì vậy không nên:

- Thấy một binary `.ez` cũ có thể enable trên dev rồi mặc định đưa lên RabbitMQ 4.4.
- Cho production phụ thuộc plugin không có maintainer/security updates mà không có risk acceptance.
- Chuyển mọi retry/DLX sang plugin chỉ vì nó “đơn giản hơn”, bỏ qua tương thích/version roadmap.
- Thay upgrade target để plugin cũ chạy mà không cân nhắc security support của RabbitMQ.

Lựa chọn thay thế phụ thuộc semantics: delayed retry queues với TTL/DLX có giới hạn, application scheduler/outbox, hoặc giải pháp scheduling chuyên dụng. Cần test ordering, duplicate, delay accuracy và xử lý poison messages; không giả định mọi giải pháp có cùng đặc tính.

### Plugin binary `.ez` cần gì?

Một plugin RabbitMQ là compiled Erlang code + metadata, có thể phụ thuộc internal RabbitMQ modules và OTP libraries. Sửa tên file `.ez` hoặc copy artifact từ phiên bản khác **không tạo ra binary compatibility**. Cần kiểm tra:

1. Maintainer, release/tag, commit và checksum/signature.
2. Declared RabbitMQ version/OTP compatibility của plugin.
3. Artifact được build cho target, không lấy binary không rõ nguồn.
4. Chạy `rabbitmq-plugins list`/enable trên staging với exact image.
5. Test exchange/queue/adapter functionality và recovery.
6. Scan CVEs và theo dõi lifecycle/EOL.
7. Kịch bản rollback/migration khi plugin không tải được.

## 15. Kiểm kê plugin ở runtime và packaged artifact

```bash
# Trên từng node, bằng identity được cấp.
rabbitmq-plugins list
rabbitmq-plugins list -e

# Với plugin cụ thể trong lab/staging (thay đổi trạng thái):
rabbitmq-plugins enable rabbitmq_prometheus
```

`rabbitmq-plugins list -e` thường liệt kê enabled plugins; đối chiếu với `enabled_plugins` file/Operator config và RabbitMQ image contents. Tên plugin có thể xuất hiện trong release notes với trạng thái changed/deprecated/discontinued.

**Phải kiểm tra từng node**, vì rollout lệch image/plugin directory có thể khiến một node không load plugin dù Management UI qua load balancer vẫn hoạt động.

### Không đưa credentials vào plugin configuration artifacts công khai

Dynamic Shovel/Federation parameters có thể chứa AMQP URI với username/password. Các definitions exports có runtime parameters. Đừng upload unredacted `definitions.json` hoặc in toàn bộ plugin runtime parameters vào CI logs.

## 16. Ví dụ ma trận plugin có evidence

| Plugin | Source | Target RabbitMQ | Artifact/condition | Test kết quả |
| --- | --- | --- | --- | --- |
| `rabbitmq_management` | Bundled | 4.4.1 | Distro 4.4.1, đúng plugin enablement | HTTP API/UI/login; clear browser cache khi UI lỗi |
| `rabbitmq_prometheus` | Bundled | 4.4.1 | Plugin đi kèm server | `/metrics` scrape, metric families phù hợp |
| `rabbitmq_shovel` | Bundled | 4.4.1 | Shovel links đã được cấu hình | ACK mode, reconnect, duplicate scenario |
| `rabbitmq_stream` | Bundled | 4.4.1 | Stream protocol ports/feature enabled | Stream publish/offset/replay |
| `rabbitmq_delayed_message_exchange` | Third-party, unmaintained | 4.4.1 | **UNVERIFIED**, phải chọn build/plan thay thế | Block until documented support + tests |
| `company.custom_exchange` | In-house | 4.4.1 | Rebuild from source for target API | Routing, persistence, upgrade failure tests |

**Bảng là mẫu đánh giá**, không phải báo cáo rằng những dòng `4.4.1` đã được người viết chạy test. Trạng thái plugin third-party/in-house phải là `UNVERIFIED` cho đến khi CI/staging ghi PASS.

## 17. AMQP protocol là trục tương thích riêng

Không dùng từ “Java client” như thể chỉ có một library/protocol:

| Java library | Protocol | API điển hình | Mục đích |
| --- | --- | --- | --- |
| `com.rabbitmq:amqp-client` 5.x | **AMQP 0-9-1** | `ConnectionFactory`, `Channel`, `basicPublish`, `basicAck` | Exchange/queue/binding, confirms, ACK, RPC, Spring RabbitTemplate nền tảng |
| RabbitMQ AMQP 1.0 Java Client 1.x | **AMQP 1.0** | RabbitMQ AMQP 1.0-specific API | Protocol client khác, semantics/API khác |
| RabbitMQ Stream Java Client 1.x | **RabbitMQ Stream protocol** | `Environment`, stream producers/consumers | Offset/replay/retention, stream clients |
| Spring AMQP Rabbit 0-9-1 | **AMQP 0-9-1** | `RabbitTemplate`, `@RabbitListener` | Integration qua Spring listener containers |
| Spring AMQP RabbitMQ 1.0 integration | **AMQP 1.0** | `RabbitAmqpTemplate`, các API tương ứng | API/framework khác AMQP 0-9-1 |
| JMS client | JMS API trên transport tương ứng | `JMSContext`, producers/consumers | Phụ thuộc JMS implementation, không đồng nhất Spring Rabbit |

**AMQP 0-9-1 và AMQP 1.0 không phải “minor versions” của cùng wire protocol.** Không đổi Maven dependency rồi kỳ vọng `RabbitTemplate`, acknowledgements, prefetch và các queue arguments giữ nguyên.

Spring Boot 4.x tài liệu hiện hành mô tả riêng RabbitMQ AMQP 0.9, RabbitMQ AMQP 1.0 và generic AMQP 1.0 starters. Phải pin đúng starter, dependency/version và configuration prefix của **protocol mà ứng dụng thực sự dùng**.

## 18. Ma trận Java client branch ↔ JDK

Theo RabbitMQ [Java Libraries Support](https://www.rabbitmq.com/client-libraries/java-versions) tại mốc 28/11/2026:

| Library/branch | JDK tối thiểu theo hướng dẫn | Java LTS phù hợp được liệt kê | Ghi chú |
| --- | --- | --- | --- |
| **AMQP 0-9-1 Java Client 5.x** | **JDK 8** | 8, 11, 17, 21, 25 | Branch 5.x đang được hỗ trợ |
| **RabbitMQ AMQP 1.0 Java Client 1.x** | **JDK 11** | 11, 17, 21, 25 | Protocol khác AMQP 0-9-1 |
| **RabbitMQ Stream Java Client 1.x** | **JDK 11** | 11, 17, 21, 25 | Offset/stream semantics khác |
| **JMS Client 3.x** | **JDK 11** | 11, 17, 21, 25 | Cần kiểm tra JMS/API level |
| **JMS Client 2.x** | **JDK 8** | 8, 11, 17, 21, 25 | Branch/API khác |
| **PerfTest 2.x** | **JDK 8** | 8, 11, 17, 21, 25 | Tool benchmark, không phải production client |

JDK intermediate versions được hỗ trợ **best-effort**, không nhất thiết cùng mức bảo đảm như LTS; kiểm tra bảng mới nhất và JDK vendor support. **JDK tối thiểu của RabbitMQ Java Client không phải JDK tối thiểu của Spring Boot project**: Spring Boot/Spring Framework có requirements riêng.

### Ví dụ lựa chọn

Một ứng dụng **Spring Boot 4.2** cần **Java 17 trở lên** theo tài liệu system requirements hiện hành, dù dependency RabbitMQ AMQP 0-9-1 Java client 5.x có thể chạy trên JDK 8. Vì vậy:

```text
effective_min_java_for_application
  = max(min_java_for_boot,
        min_java_for_spring_amqp,
        min_java_for_rabbitmq_client,
        min_java_for_other_libraries)
```

Không giảm Java target của Spring Boot 4.2 xuống 8 chỉ vì amqp-client 5.x công bố JDK 8 support.

## 19. RabbitMQ broker version và AMQP 0-9-1 Java client có bắt buộc cùng số?

**Không.** RabbitMQ Java client 5.x không tương ứng với “RabbitMQ server 5.x”. Đây là các projects/branches khác nhau và kết nối qua protocol AMQP 0-9-1.

Ví dụ cấu hình:

```text
RabbitMQ server: 4.4.x
Erlang/OTP: version supported by exact RabbitMQ patch
Java client: amqp-client 5.x
Application JDK: 17 or 21
Protocol: AMQP 0-9-1 over TLS
```

Đây là **shape hợp lý để đánh giá**, không phải chứng nhận mọi plugin/TLS/queue feature đều hoạt động. Phải chạy integration/chaos tests cho app-specific behavior.

### Compatibility có nhiều lớp

1. **TCP/TLS:** client có kết nối và verify certificate?
2. **Protocol:** AMQP handshake/tune/auth/vhost hoạt động?
3. **Topology:** exchange, queue type và optional arguments hợp lệ?
4. **Feature:** confirms, mandatory returns, consumer ACK, QoS, SAC, retry/DLX, stream plugin?
5. **Recovery:** connection/channel recovery, cancellations, leader failover?
6. **Data safety:** event ID không mất/không double-business-commit?
7. **Performance:** throughput và p95/p99 vẫn trong SLO?

Một `ConnectionFactory.newConnection()` chạy được mới kiểm tra các lớp đầu tiên.

## 20. Spring AMQP/Spring Boot nằm giữa application và Java client

Một ứng dụng Spring có hai vòng đời:

- **Spring Boot/Spring AMQP:** container factory, `RabbitTemplate`, `@RabbitListener`, retry advice, converter, observation, transactions.
- **RabbitMQ Java client:** AMQP socket/channel, automatic recovery, confirms, consumer delivery callbacks, TLS.

```mermaid
flowchart TB
    API[Business code] --> SPRING[Spring Boot + Spring AMQP]
    SPRING --> CLIENT[com.rabbitmq:amqp-client 5.x]
    CLIENT --> TLS[TLS/AMQP 0-9-1]
    TLS --> BROKER[RabbitMQ 4.x]
    API --> DATA[(Database + outbox + idempotency)]
```

**Một library upgrade có thể thay behavior framework** ngay cả khi RabbitMQ server không đổi:

- CachingConnectionFactory connection/channel lifecycle.
- Listener container concurrency/prefetch/acknowledgement mode.
- Message converter trust/type headers và JSON serialization.
- Retry/recoverer default, DLQ requeue decisions.
- Micrometer/observation/metrics labels.
- Publisher confirm/return callbacks.
- TLS/Hostname verification và dependencies.
- Spring Boot autoconfiguration/properties/starter layout.

Đừng override `com.rabbitmq:amqp-client` quá mới/thấp trong Maven/Gradle mà bỏ qua dependency management của Spring Boot. **Ưu tiên Spring Boot BOM**, chỉ override khi có documented compatible requirement và test đầy đủ.


## 21. Dependency management cho Maven/Gradle

Đừng suy luận RabbitMQ Java client version chỉ từ `pom.xml` trực tiếp; nó có thể được đưa vào qua starter, dependency management hoặc một library khác.

### Maven

```bash
# Chỉ là lệnh tham khảo; không chạy trong nhiệm vụ viết bài.
./mvnw dependency:tree \
  -Dincludes=com.rabbitmq:amqp-client

# Xem Spring AMQP/Spring Rabbit transitive dependencies.
./mvnw dependency:tree \
  -Dincludes=org.springframework.amqp:spring-rabbit

# Kiểm tra plugin/parent/BOM có áp dependency override không.
./mvnw help:effective-pom
```

Ví dụ một Spring Boot application dùng dependency quản lý bởi BOM:

```xml
<dependencies>
  <!-- Đối với Spring Boot 4.x với RabbitMQ AMQP 0-9-1 starter.
       Cần kiểm tra starter name trong phiên bản Boot cụ thể. -->
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
  </dependency>
</dependencies>
```

Trong **Spring Boot 3.x**, starter RabbitMQ thường là `spring-boot-starter-amqp`. **Không copy artifact name của Boot 4.x sang project Boot 3.x mà không xem documentation/BOM**. Tên `RabbitTemplate`/`@RabbitListener` có thể quen thuộc nhưng cách đóng gói starter, autoconfiguration hoặc dependencies khác nhau theo major.

### Gradle

```bash
./gradlew dependencyInsight \
  --dependency amqp-client \
  --configuration runtimeClasspath

./gradlew dependencies \
  --configuration runtimeClasspath
```

**Điểm kiểm tra:** effective resolved artifacts, không chỉ declared versions. Một `dependencyManagement` hoặc Gradle version catalog có thể pin một branch Java client khác; test phải chạy trên đúng resolved artifact.

### Khi nào mới override amqp-client?

Chỉ khi có lý do cụ thể như security bug/feature fix được upstream ghi hỗ trợ, kèm CI tests với Spring AMQP version đang dùng. Nếu override vì “phiên bản Java client mới nhất luôn tốt”, có thể gặp API/behavior incompatibilities mà BOM chưa xác nhận.

## 22. Ma trận Spring Boot ↔ JDK ↔ client cần có ô riêng

Một ví dụ **ma trận quyết định**, không tuyên bố mọi tổ hợp đã qua kiểm thử:

| Application line | JDK | AMQP library | Broker | Quyết định |
| --- | --- | --- | --- | --- |
| Spring Boot 4.2.x | JDK 17 | Boot-managed AMQP 0-9-1 Java client | RabbitMQ 4.4.x | **Candidate**; xác minh BOM, tests và plugins |
| Spring Boot 4.2.x | JDK 21 | Boot-managed AMQP 0-9-1 Java client | RabbitMQ 4.4.x | **Candidate**; xác minh runtime/metrics/TLS |
| Spring Boot 4.2.x | JDK 8 | Bất kỳ | Bất kỳ | **Unsupported** vì Boot 4.2 cần JDK ≥17 |
| Java thuần AMQP 0-9-1 client 5.x | JDK 8 | `amqp-client` 5.x | RabbitMQ 4.x | **Protocol candidate**; còn phải test deployment |
| Stream Java Client 1.x | JDK 8 | Stream client | RabbitMQ Stream protocol | **Unsupported** theo JDK requirement hiện hành |
| Spring Boot 3.x | Theo exact Boot release | BOM-managed Java client | RabbitMQ 4.x | **Review** compatibility docs/target release |

Đừng kết luận dòng đầu “SUPPORTED” chỉ từ ba cột version. Cần kiểm tra RabbitMQ feature/queue semantics, Spring Boot release notes, framework dependency tree và **test suite trong ứng dụng cụ thể**.

### Nên pin gì?

- RabbitMQ exact patch **và image digest/package build**.
- Erlang/OTP exact release/patch và OS/OpenSSL baseline.
- Third-party plugin artifact version/hash.
- JDK vendor, patch và image digest.
- Spring Boot parent/BOM version, Spring AMQP resolved version và AMQP Java client resolved version.
- AMQP protocol và queue types đang dùng.
- Schema converter/Jackson/Protobuf dependencies nếu message body cần parse ổn định.
- Testcontainers/container image của CI nếu dùng.
- Deployment configuration/feature flags snapshot.

**Không thể debug version incompatibility hiệu quả** khi production chỉ ghi `rabbitmq:latest` hoặc `spring-boot:latest`.

## 23. Ma trận tương thích dưới dạng artifact có thể review

Một file dữ liệu **minh họa cho CI**:

```yaml
compatibility_decision:
  review_date: "2026-11-28"
  owner: "platform-messaging"
  stack:
    rabbitmq:
      version: "4.4.1"
      deployment: "cluster"
      metadata_store: "review_actual"
      protocol: "AMQP_0_9_1"
    erlang:
      major: "27"
      exact_patch: "RESOLVE_FROM_PINNED_IMAGE"
    plugins:
      - name: "rabbitmq_management"
        source: "bundled"
        artifact: "same-server-distribution"
      - name: "rabbitmq_prometheus"
        source: "bundled"
        artifact: "same-server-distribution"
      - name: "company_custom_exchange"
        source: "third-party"
        support_status: "UNVERIFIED"
    application:
      framework: "Spring Boot"
      framework_version: "VERIFY_BOM_VERSION"
      jdk: "17"
      amqp_client_branch: "5.x"
  sources:
    erlang_matrix: "https://www.rabbitmq.com/docs/which-erlang"
    upgrade_paths: "https://www.rabbitmq.com/docs/upgrade"
    java_support: "https://www.rabbitmq.com/client-libraries/java-versions"
  gates:
    official_support: "CHECK"
    plugin_compatibility: "BLOCKED_UNTIL_TESTED"
    rolling_upgrade_path: "CHECK_SOURCE_VERSION"
    integration_tests: "NOT_RUN"
    security_review: "NOT_RUN"
    production_approval: "NOT_GRANTED"
```

Những giá trị `VERIFY_...`/**CHECK** là **trạng thái cần thực hiện trong bài tập**, không phải secret hoặc version pin thật. Pipeline production phải từ chối `UNVERIFIED`, `NOT_RUN` và `NOT_GRANTED` trước khi phát traffic.

**Ma trận phải có trường current version**, không chỉ target. Upgrade 4.1 → 4.4 và clean install 4.4 khác nhau dù version cuối giống nhau.

## 24. Tư duy kiểm tra ma trận bằng đồ thị, không chỉ dải số

Một thuật toán CI có thể coi các release series được hỗ trợ là các node và các đường rolling upgrades được upstream công bố là edges:

```text
function approveUpgrade(current, target, stack):
    assert exactRabbitMQArtifactsArePinned(current, target)
    assert currentAndTargetAreNotEOLWithoutApproval()
    path = findSupportedRollingPath(current, target)
    if path is null:
        return BLOCK_WITH_BLUE_GREEN_PLAN

    for each hop in path:
        assert erlangSupportedAtEachHop(hop, exactOtpVersion)
        assert requiredStableFeatureFlagsEnabledBeforeHop(hop)
        assert noKnownKhepriOrMetadataStoreBlocker(hop)
        assert pluginArtifactsVerifiedForHop(hop)
        assert releaseNotesReviewedForHop(hop)

    assert testMatrixPasses(appJdk, springBom, javaClient, protocols)
    assert securityAndDataSafetyTestsPass()
    assert queueQuorumHealthy()
    return READY_FOR_HUMAN_CHANGE_APPROVAL
```

Đây là **pseudocode**, không phải script có thể sử dụng trực tiếp. Một thuật toán “target major >= current major => supported” sẽ chấp thuận sai 4.1 → 4.4 direct rolling và có thể làm cluster không join.

### Những điều pipeline không thể tự suy từ regex

- Plugin `.ez` có thật sự tương thích với target internal APIs không.
- Data migration có thể mất bao lâu.
- Cluster đang dùng Khepri/feature flags gì.
- Consumer business event schema có tương thích không.
- Docker/Kubernetes storage giữ đúng node identity không.
- Downgrade có hợp lệ hay không.
- RPO/RTO của ứng dụng sau failover có đạt không.

Các câu hỏi trên cần evidence từ staging, runtime inventory và review.

## 25. Test compatibility theo lớp, không chỉ kiểm tra cổng AMQP

| Lớp test | Thao tác | PASS khi |
| --- | --- | --- |
| Package/startup | Node boot với exact RabbitMQ/OTP/plugins | Không crash, runtime versions đúng |
| Cluster | Nodes join; metadata/feature flags tương thích | Đủ membership và quorum |
| Authentication/TLS | AMQPS, hostname verification, permissions | Không dùng `trust-all`, không bị ACCESS_REFUSED |
| Plugin availability | Enable/read plugin state và endpoints | Plugin load, config/ports đúng |
| Topology | Declare/passive-check exchange, quorum queue, binding | Resource types/arguments đúng |
| Publisher routing | Publish mandatory, check `basic.return` | Không unroutable ngoài contract |
| Publisher confirms | Positive/negative/in-doubt tests | ACK/NACK/timeout phân loại đúng |
| Consumer ACK | Manual/Spring AUTO, prefetch/concurrency | ACK sau business commit |
| Consumer recovery | Broker node fail, reconnect, cancellation | Consume tiếp tục, không double side effect |
| Retry/DLQ | Permanent/transient error | Retry bounded, DLQ routing đúng |
| Serialization | JSON/schema/message headers, content type | Producer/consumer parse cùng contract |
| Streams/MQTT/STOMP | Dùng đúng protocol-specific client | Reconnect, offsets/session/QoS behavior đúng |
| Performance | Peak/burst tests với payload distribution | p95/p99/throughput/headroom đạt SLO |
| DR | Restore/blue-green cutover | RPO/RTO và event reconciliation đạt |

Lưu ý trong quá trình upgrade, một số tests phải chạy **hai lần**: khi **mixed-version cluster** đang hoạt động và sau khi mọi nodes đã được nâng.

## 26. Java AMQP 0-9-1 smoke test cho client mới với broker mới

Ví dụ sau dùng Java client 5.x, giả định provisioning đã tạo **exchange/queue dành riêng cho test**, không publish lên queue thanh toán hay đơn hàng production.

```java
package com.example.rabbitmq.compat;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public final class CompatibilitySmokeTest {

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("COMPAT_AMQPS_URI");
        if (uri == null || !uri.startsWith("amqps://")) {
            throw new IllegalArgumentException(
                    "Use a secret-backed AMQPS URI, not plaintext credentials");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.enableHostnameVerification();

        try (Connection conn = factory.newConnection("compat-smoke");
             Channel channel = conn.createChannel()) {

            // Vhost/exchange/queue/binding phải tồn tại trước test.
            channel.queueDeclarePassive("compat.smoke.q");
            channel.confirmSelect();

            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(ret -> returned.set(true));

            String id = "compat-" + UUID.randomUUID();
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(id)
                            .contentType("text/plain")
                            .deliveryMode(2)
                            .build();

            channel.basicPublish(
                    "compat.smoke.events",
                    "compat.created",
                    true, // mandatory: phát hiện unroutable message
                    props,
                    id.getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(10_000L);

            if (returned.get()) {
                throw new IllegalStateException(
                        "Publisher confirm arrived but routing was missing");
            }

            System.out.println("Publish and routing smoke PASS");
            // Bằng chứng này chưa bao gồm consumer business COMMIT/ACK.
        }
    }

    private CompatibilitySmokeTest() {
    }
}
```

**Giới hạn và test contract:**

- Exchange/binding/queue đã được provision, secrets không nằm trong source.
- `COMPAT_AMQPS_URI` phải được inject an toàn; không log full URI.
- Certificate trust/CA phải được cấu hình trong Java runtime; `enableHostnameVerification` **không tự tạo truststore đúng**.
- Test dùng một channel, một publish, chờ confirms; production tải cao nên dùng async confirms/bounded in-flight và outbox.
- `basic.return` do `mandatory=true` cho biết routing lỗi; publisher ACK **riêng** không chứng minh message vào queue.
- Smoke test không đọc/ACK message đã publish; dedicated test consumer phải drain queue và commit test event ID.
- Java client `Channel` không chia sẻ để publish đồng thời thiếu đồng bộ giữa threads.
- Khi timeout/connection close trước confirm, kết quả là **IN_DOUBT**, không được giả định message chưa tồn tại.

### Test consumer tiếp theo

Một consumer dedicated test nên:

1. Subscribe với `autoAck=false` trên `compat.smoke.q`.
2. Nhận message có ID test; xác thực body, content type và headers.
3. Ghi một test ledger entry idempotently.
4. Gửi `basicAck` **sau** khi ledger COMMIT.
5. Đo thời gian từ publisher confirm đến commit/ACK.
6. Kill consumer trước ACK để chứng minh redelivery không tạo double ledger entry.

Đừng dùng `basicGet`/auto-ack trong smoke test rồi kết luận production listener có exactly-once.

## 27. Spring AMQP contract tests khi đổi client hoặc Boot

Ví dụ cấu hình cho **AMQP 0-9-1 starter** kiểu Spring Boot; cần xác minh properties của exact Boot release:

```yaml
spring:
  rabbitmq:
    addresses: rmq-a.internal:5671,rmq-b.internal:5671,rmq-c.internal:5671
    virtual-host: orders
    username: orders_service
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 6
        prefetch: 20
        acknowledge-mode: auto
        default-requeue-rejected: false
```

**Các tests bắt buộc:**

- `@RabbitListener` đăng ký đúng queue/vhost, consumer count đúng.
- `AcknowledgeMode.AUTO` của **Spring** ACK sau khi listener đồng bộ hoàn tất; **khác** AMQP `autoAck=true`.
- Nếu `default-requeue-rejected=false`, DLX/DLQ phải tồn tại và test reject behavior.
- `publisher-confirm-type=correlated` không tự có nghĩa application đã xử lý confirm callbacks; kiểm tra actual futures/outcomes.
- `publisher-returns=true` và `mandatory=true` phải được ứng dụng xử lý đúng.
- Message converter nhận được `contentType` và schema headers, tránh `ClassNotFoundException`/serialization confusion.
- Retry policy có bounded attempts; poison messages không quay vòng vô hạn.
- App reconnect khi node rolling upgrade và khi credential/TLS rotation.
- Nếu listener trả về future/async task, ACK semantics phải dùng framework mode đúng thay vì return sớm.
- Metrics/observations và tracing không đổi ý nghĩa business outcomes.

### Hai ví dụ lỗi framework thường gặp

**Lỗi 1:** project Boot 3 dùng `spring-boot-starter-amqp`, developer copy BOM/starter mới của Boot 4 không đọc migration guide. CI phải kiểm tra dependency resolution và compile/integration tests, không chỉ version property.

**Lỗi 2:** application nâng `amqp-client` trực tiếp nhưng Spring AMQP container chưa được test với binary đó; connection open thành công nhưng callback/return/recovery behavior có thể khác. Ưu tiên managed dependency và upgrade theo support matrix của framework.

## 28. Plugins có protocol riêng phải có test khác nhau

| Plugin/feature | Test không thể thay bằng AMQP 0-9-1 publish |
| --- | --- |
| `rabbitmq_mqtt` | MQTT CONNECT, session, QoS1/QoS0, shared subscriptions, reconnect |
| `rabbitmq_stomp` | STOMP handshake, destination mapping, client ACK/NACK |
| `rabbitmq_stream` | Stream producer confirm, offset tracking, retention/replay, filtering |
| `rabbitmq_federation` | Upstream link reconnect, route/fanout, duplicate behavior |
| `rabbitmq_shovel` | Source ACK mode, destination confirm, reconnect-delay, duplicate window |
| `rabbitmq_prometheus` | Endpoint scrape, metrics completeness, versioned metric names |
| `rabbitmq_management` | HTTP API, auth, object metrics, definitions export/import |
| Custom exchange plugins | Routing semantics, binder arguments, error handling và queue targets |

Một plugin enabled chưa chứng minh message semantics đúng. Ví dụ Shovel chuyển message liên cluster có thể duplicate khi destination đã confirm nhưng source ACK bị mất; plugin mới vẫn cần consumer idempotency. Một stream consumer có offset lag riêng, không nên đánh giá bằng AMQP queue consumer count.

### Cần test thay đổi deprecated features

Ví dụ RabbitMQ 4.0 đã **loại bỏ classic queue mirroring**; RabbitMQ 4.3 có những mặc định/giới hạn mới đối với một số deprecated classic queue options. Không mang policies `ha-mode` hoặc queue arguments từ RabbitMQ 3.x sang 4.x rồi hy vọng metadata importer tự “chuyển đổi” sang quorum.

Dùng [Deprecated Features](https://www.rabbitmq.com/docs/deprecated-features) và [List of Deprecated Features](https://www.rabbitmq.com/release-information/deprecated-features-list) như một phần compatibility gate.

## 29. TLS và crypto: đường lỗi nằm giữa OTP và JVM

Nâng Erlang có thể thay TLS/PKI implementation hoặc default certificate verification; nâng JDK cũng có thể thay truststore, enabled cipher suites và certificate chain behavior.

```mermaid
flowchart LR
    J[JDK security providers / truststore] --> TLS1[TLS handshake]
    OTP[Erlang/OTP ssl + crypto] --> TLS1
    TLS1 --> RMQ[RabbitMQ AMQPS listener]
    OTP --> DIST[Erlang distribution TLS if configured]
    CERT[CA + SAN + certificates] --> TLS1
    CERT --> DIST
    TLS1 --> APP[Spring AMQP reconnect]
```

### Những phép thử cần có

1. Server certificate SAN khớp DNS qua LB và direct node endpoints.
2. Java truststore chứa CA phù hợp, không có `trust-all`.
3. TLS protocol/cipher suite có common intersection cho JDK và Erlang đã chọn.
4. mTLS client certificate vẫn được chấp nhận nếu tổ chức dùng `fail_if_no_peer_cert=true`.
5. Certificate rotation theo overlap không làm mọi consumers reconnect thất bại.
6. Shovel/Federation/LDAP TLS links cũng được test sau khi nâng Erlang.
7. Erlang distribution TLS **khác** AMQPS TLS của Java applications.
8. OAuth/JWT/JWKS refresh và token expiry nếu plugin authentication có liên quan.

**Lưu ý lịch sử:** Erlang 26 thay đổi default liên quan TLS peer verification, có thể làm TLS-enabled Shovel/Federation/LDAP cần cấu hình trust/certificate đầy đủ hơn. Vì vậy nâng Erlang nên test cả các đường ngoại vi, không chỉ AMQP producer/consumer.

## 30. Tương thích queue semantics và data features

Một RabbitMQ release mới có thể vẫn cho Java client kết nối nhưng hành vi queue khác:

- Classic queue v1 đã được loại bỏ trong RabbitMQ 4.0; migrate storage implementation theo tài liệu.
- Classic mirrored queues bị loại bỏ từ 4.0; quorum queues/streams thay cho mô hình replicated cũ.
- Quorum queue message delivery limit và dead-lettering có thay đổi theo release.
- Stream offset/replay và consumer coordination có thể phát triển độc lập với AMQP 0-9-1.
- Consumer acknowledgement timeout và prefetch limits có thể đổi theo queue type/version.
- Topic/headers exchange matching và plugin exchange types có compatibility issues riêng.
- Queue arguments bất biến (ví dụ `x-queue-type`) không thể “đổi phiên bản queue” bằng declare lại.
- Policies/direct arguments precedence và deprecated settings phải kiểm tra.

### Ma trận test semantics

| Feature | Expected contract | Acceptance |
| --- | --- | --- |
| Publisher confirms | Broker ACK/NACK per attempt | Test positive, NACK/in-doubt |
| Mandatory returns | Message không route được phải được báo | Test unroutable routing key |
| Consumer manual ACK | ACK sau business COMMIT | Kill-after-commit-before-ACK |
| Quorum durability | Majority replication theo failure model | Kill follower/leader test |
| Dead-lettering | Lỗi permanent đi tới DLQ | Retry limit và DLQ binding |
| TTL/overflow | Retention/byte limits đúng business policy | Expiry and overflow tests |
| SAC/ordering | Chỉ consumer active xử lý đồng thời nếu bật SAC | Active count/failover |
| Streams | Offset/retention và replay đúng contract | Restart/replay tests |
| Authentication | Vhost permissions/TLS/mTLS | Negative auth/routing tests |

Mọi contract phải được đo bằng **event IDs và business outcomes**, không chỉ queue `messages_ready` hoặc node `running`.

## 31. CI matrix: bao phủ rộng nhưng tập trung vào rủi ro

Kiểm thử toàn bộ tổ hợp RabbitMQ × OTP × plugin × JDK × Spring có thể thành hàng trăm runs. Nên phân loại:

- **Production pinned tuple:** bắt buộc đầy đủ regression, performance và failure tests.
- **Next target patch:** dùng để kiểm tra trước khi upgrade.
- **Source→target mixed-version path:** bắt buộc rolling/fault tests khi có upgrade in-place.
- **Supported JDK LTS variants:** smoke/integration subset phù hợp.
- **Third-party plugin builds:** test riêng cho từng target RabbitMQ/OTP.
- **Protocol alternatives:** chỉ test khi thực sự dùng.
- **Legacy/unsupported tuples:** negative tests hoặc không triển khai.

### Ma trận CI minh họa

```yaml
strategy:
  fail-fast: false
  matrix:
    include:
      - scenario: "current"
        rabbitmq: "4.2.9"
        erlang: "27.x-pinned-patch"
        java: "17"
        suite: "smoke-and-fault"
      - scenario: "target"
        rabbitmq: "4.4.1"
        erlang: "27.x-pinned-patch"
        java: "17"
        suite: "smoke-and-fault"
      - scenario: "target-jdk21"
        rabbitmq: "4.4.1"
        erlang: "27.x-pinned-patch"
        java: "21"
        suite: "smoke"
      - scenario: "negative-unsupported"
        rabbitmq: "4.3.5"
        erlang: "29.x"
        java: "17"
        suite: "expect-preflight-rejection"
```

Đây chỉ là **YAML minh họa dữ liệu matrix**, không phải một workflow GitHub Actions chạy được. Erlang phải pin **exact patch**, Docker images phải có artifact digest, và **negative scenario không nên cố khởi động một cluster production**. Case negative phải fail ở bước policy validation trước khi hệ thống bị thay đổi.

### Quy tắc test các cạnh, không chỉ đỉnh

Fresh install RabbitMQ 4.4.1 có thể PASS, nhưng đường 4.2.9 → 4.4.1 có thể fail do feature flags, deprecated queue arguments hoặc plugin đang sử dụng. Vì vậy ngoài test trên từng phiên bản, phải có **upgrade-path tests** tái hiện data-dir/metadata state của source cluster.

## 32. CI gates trước khi mở pull request upgrade

```mermaid
flowchart TD
    PR[Upgrade PR with exact versions] --> S[Check upstream support and EOL]
    S --> ER[Verify Erlang matrix + mixed-version constraints]
    ER --> PATH[Verify rolling edges and feature flag state]
    PATH --> PL[Verify plugin artifacts/maintainers]
    PL --> DEP[Resolve JDK / Spring BOM / Java client versions]
    DEP --> SEC[Security: CVEs, TLS, secrets, OS support]
    SEC --> STAGE[Stage source-to-target upgrade]
    STAGE --> TEST[AMQP/Plugin/Data safety + fault + load tests]
    TEST --> GATE{All gates PASS?}
    GATE -->|No| BLOCK[Block rollout; fix or choose blue-green]
    GATE -->|Yes| APPROVE[Human approval and maintenance plan]
```

**Các tiêu chí chặn:**

- RabbitMQ hoặc Erlang exact version chưa được upstream hỗ trợ.
- Không có rolling edge trực tiếp nhưng pipeline đang làm in-place.
- Feature flags bắt buộc chưa bật; không có bước xử lý an toàn.
- Plugin cộng đồng chưa có binary/source verified cho target.
- Java client hoặc JDK không thỏa requirements của Spring Boot.
- Một queue critical đã mất quorum/đang replica sync hoặc node quorum-critical.
- Mất payload trong replay/DR test hoặc double business effect sau consumer crash.
- Không có rollback/blue-green plan phù hợp dữ liệu.
- Version/container digest không xác định hoặc source artifact không kiểm chứng.
- Release notes có known issue trúng tính năng đang dùng.

Lưu một **report có links tới test run IDs, version snapshots và approvals**, không chỉ một badge “build passed”.


## 33. Tiền kiểm trước rolling upgrade: inventory thực tế

Một kế hoạch nâng cấp phải bắt đầu bằng **trạng thái đang chạy**, không chỉ file manifest trong Git. Trước maintenance:

1. Liệt kê RabbitMQ exact patch, Erlang/OTP exact patch trên **từng node**.
2. Ghi RabbitMQ cluster names, node names, metadata store và feature flags.
3. Kiểm kê plugins enabled/available, binary artifact hashes và dependencies.
4. Ghi Java/JDK/Spring Boot/client dependency tree của từng producer/consumer quan trọng.
5. Kiểm tra queue type, quorum members, leader và node placement.
6. Kiểm tra active disk/memory alarms, partitions, replication catch-up và capacity headroom.
7. Kiểm tra TTL, DLX, max-length/overflow, SAC, retry policies có phụ thuộc feature bị deprecated không.
8. Xác nhận TLS cert/trust, Erlang distribution và secrets rotation không trùng lịch.
9. Có protected pre-change definitions export, data recovery/DR plan và event reconciliation ledger.
10. Có rollback decision tree đúng đường hỗ trợ, không mặc định downgrade.
11. Chạy staging source→target path thành công và ghi build IDs.
12. Xác nhận on-call, maintenance window, escalation và giới hạn tác động.

### Các lệnh chẩn đoán đọc trạng thái

```bash
# Read-only diagnostics. Chạy với đúng node, cookie và quyền.
rabbitmqctl cluster_status
rabbitmq-diagnostics -q status
rabbitmq-diagnostics -q alarms
rabbitmq-diagnostics -q listeners

rabbitmqctl list_feature_flags
rabbitmq-plugins list -e

# Quorum queue riêng của ứng dụng:
rabbitmq-queues quorum_status -p orders orders.created.q

# Kiểm tra trước khi dừng node cụ thể:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

**Không dùng kết quả `check_if_node_is_quorum_critical` làm Kubernetes liveness probe**. Nếu kiểm tra báo node quan trọng cho quorum, hành động đúng là **không dừng node đó** cho tới khi khôi phục đủ members.

### Inventory có thể chứa dữ liệu nhạy cảm

Tránh xuất raw Erlang cookie, TLS private keys, AMQP passwords hoặc toàn bộ definitions chứa password hashes vào ticket/log. Lưu chỉ versions, plugin names, sanitized topology và secret references.

## 34. Quy trình rolling upgrade có checkpoint từng node

```mermaid
flowchart TD
    A[Check supported edge + Erlang overlap] --> B[Cluster healthy + source stable flags enabled]
    B --> C[Verify node safe to stop]
    C --> D[Optional drain / maintenance mode]
    D --> E[Stop one node; deploy pinned RabbitMQ/OTP/plugins]
    E --> F[Start and rejoin node]
    F --> G{Quorum, metrics, plugin, clients healthy?}
    G -->|No| H[Stop progression; investigate/recovery runbook]
    G -->|Yes| I{Nodes remaining?}
    I -->|Yes| C
    I -->|No| J[Full cluster smoke + enable stable target flags]
    J --> K[Business SLO, reconciled events, release close]
```

Theo tài liệu upgrade hiện hành, RabbitMQ cung cấp hỗ trợ maintenance:

```bash
# Kiểm tra node có an toàn để dừng:
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Chờ đủ online quorum members (tool/usage phụ thuộc release):
rabbitmq-upgrade await_online_quorum_plus_one

# Đưa một node vào maintenance/drain theo kế hoạch:
rabbitmq-upgrade drain

# Nếu hủy maintenance trước restart:
rabbitmq-upgrade revive
```

`rabbitmq-upgrade drain` điều hướng kết nối/trách nhiệm của node khỏi traffic theo khả năng hỗ trợ, giúp rolling upgrade ít gián đoạn hơn. Restart node sẽ thoát maintenance mode. **Không thực thi drain tự động trong bài học**, vì đây là lệnh thay đổi trạng thái production.

### Checkpoint sau mỗi node

- RabbitMQ/Erlang target patch của node khớp artifact được pin.
- Node rejoin cluster thành công; không có partition.
- Quorum queue/stream members bắt kịp, majority còn online.
- Plugin enabled và startup logs không lỗi incompatibility.
- AMQPS/TLS handshake và ứng dụng reconnect bình thường.
- Publisher confirms/returns, consumer ACK, retry/DLQ hoạt động.
- Không có bất thường về memory/disk alarms, CPU, disk I/O.
- Business committed event rate và pending age không vượt SLO.

**Chỉ sau khi checkpoint PASS mới sang node kế tiếp.** Nếu không PASS, dừng và xử lý; không “upgrade hết để cluster tự đồng bộ”.

## 35. Trong mixed-version window, bảo vệ quorum và clients

Khi một node restart:

- Clients đang kết nối tới node đó sẽ bị disconnect; Java client/Spring thường có recovery mechanisms nhưng phải cấu hình/test.
- Broker có thể elect queue leader khác, làm confirm latency/ACK flow dao động.
- Quorum queue cần majority của **queue members**, không chỉ đa số cluster nodes về mặt số lượng.
- Một queue ba members còn 2/3 online **không nên** bị mất thêm một member.
- Kết nối TCP mới tới node khác không bảo đảm queue đích đã có majority.
- Consumer crash/reconnect có thể làm redelivery; idempotency vẫn bắt buộc.
- Publisher mất confirm khi network disconnect tạo `IN_DOUBT`; retry cùng event ID.

### Tại sao “nhiều RabbitMQ nodes” chưa chắc bảo đảm HA?

Một cluster ba nodes vẫn có thể có classic queue không replicated. Một quorum queue được đặt một phần ở những nodes đang offline có thể mất majority dù một số nodes khác khỏe. **Phải kiểm tra per-queue membership và placement** theo failure model.

### Canary client trong rolling window

Dùng một producer/consumer thuộc application workload không phá dữ liệu để kiểm tra:

1. Login qua TLS với đúng JDK/truststore.
2. Publish event ID, nhận mandatory return nếu unroutable.
3. Chờ correlated confirm hoặc ghi `IN_DOUBT` nếu timeout.
4. Consumer nhận và ACK sau commit.
5. Simulate connection failover, xem duplicate behavior.
6. Xác nhận không có dead-letter loop, queue type mismatch hoặc permission errors.
7. Traces/metrics mang đúng cluster/environment labels.

## 36. Khi nào nên chọn blue-green thay rolling?

**Blue-green** tạo cluster target độc lập, provision topology và chuyển traffic theo giai đoạn. Phù hợp khi:

- Không có supported direct rolling path hoặc cần tránh nhiều hop rủi ro.
- Plugin cũ không chạy được trên target và cần thay đổi kiến trúc.
- Metadata/Khepri/migration state chặn in-place upgrade.
- Cần thử target ở tải thực, có thể chuyển traffic ngược lại **trước khi tắt old cluster**.
- Có đủ capacity để chạy song song hai clusters trong thời gian chuyển.
- RPO/RTO/ordering/idempotency được định nghĩa cho quá trình chuyển.

```mermaid
flowchart LR
    P[Producers] --> OLD[(Old RabbitMQ cluster)]
    OLD --> C1[Old consumers]
    OLD -.->|Controlled Shovel/Federation/migration| NEW[(New RabbitMQ cluster)]
    P -.->|Cutover controlled| NEW
    NEW --> C2[New consumers]
    C1 --> LEDGER[(Business ledger / dedup)]
    C2 --> LEDGER
```

**Đây không phải “tạo cluster mới rồi copy definitions là xong”.** Definitions chỉ là metadata, không chứa messages. Shovel/Federation hoặc dual-publish có thể có duplicate/partial-success windows; cần outbox, stable event IDs và reconciliation.

### So sánh hai chiến lược

| Tiêu chí | Rolling | Blue-green |
| --- | --- | --- |
| Hạ tầng bổ sung | Thường ít hơn | Cần cluster target song song |
| Phiên bản nguồn/đích | Cần supported rolling edges | Không cần cùng cluster mixed-version |
| Tác động lên data store cũ | Node nâng in-place, metadata migration có thể diễn ra | Old cluster giữ nguyên tới khi cutover |
| Rollback | **Không được mặc định downgrade** | Có thể chuyển traffic về old cluster trước khi đóng migration window |
| Dữ liệu trong quá trình chuyển | Giữ qua queue replicas/storage cũ nếu upgrade thành công | Phải chuyển/đối soát messages riêng |
| Yêu cầu ứng dụng | Client reconnect/failover | Client chuyển endpoint, idempotency/ordering/replay |
| Độ an toàn dữ liệu | Phụ thuộc release path, quorum, DR | Phụ thuộc migration correctness và cutover |
| Test | Upgrade từ state cũ | Fresh target + migration/load/cutover tests |

Với hệ thống thanh toán quan trọng, chọn cách ít rủi ro **dựa trên failure model và tests**, không phải chỉ vì blue-green nhìn “xanh” trên dashboard.

## 37. RabbitMQ downgrade và rollback: ranh giới không đảo ngược

Theo tài liệu [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade), **downgrade không được chính thức hỗ trợ**, không được kiểm thử như một đường vận hành tin cậy.

Một số downgrade giữa các patch **có thể** hoạt động ở trường hợp cụ thể, nhưng không có cam kết. Thậm chí một patch có thể không downgrade an toàn về patch trước. Vì vậy:

- **Không** xây runbook “nâng không được thì hạ image tag lại”.
- **Không** bật target-only feature flags rồi mong node cũ rejoin.
- **Không** xóa RabbitMQ data directory/PVC để khởi động lại với bản cũ.
- **Không** reset/forget node để sửa lỗi version join mà chưa hiểu storage/metadata.
- Bảo vệ source cluster bằng staging, pre-change data/DR plan.
- Nếu cần khả năng quay traffic về phiên bản cũ rõ ràng, cân nhắc blue-green và giữ source cluster còn hoạt động.

### Hành động rollback phải phân loại

| Tình huống | Phương án có thể cân nhắc |
| --- | --- |
| Client new release lỗi, broker không đổi | Rollback application/BOM theo schema compatibility |
| Plugin third-party không load, broker chưa đổi nhiều state | Dừng tiến trình, sửa artifact/build; rollback chỉ nếu path hỗ trợ |
| Một node target không rejoin | Dừng upgrade, chẩn đoán Erlang/cookie/flags/plugin; làm theo recovery docs |
| Feature flags mới đã bật | Không thể vô hiệu flag; cần plan supported path/blue-green |
| Queue type đã migration sang queue mới | Rollback traffic và data migration/reconciliation, không đơn thuần import cũ |
| Blue-green cutover lỗi | Có thể quay traffic về source nếu old cluster vẫn tiếp nhận dữ liệu đúng và đã quản lý in-flight messages |
| Site disaster | DR/restore quy trình đã diễn tập, đo RPO/RTO |

Một sự cố rollback luôn cần **business ledger reconciliation** nếu đã có publisher confirms hoặc consumer commits trước khi dừng.

## 38. Runbook A — Node không khởi động sau khi nâng Erlang

**Tình huống:** node RabbitMQ target bật lên rồi thoát, hoặc không join cluster; các nodes khác vẫn chạy.

### Điều tra theo thứ tự

1. **Dừng các bước nâng node còn lại.**
2. Xác minh exact RabbitMQ/OTP package/image digest đã triển khai.
3. So source/target patch với RabbitMQ–Erlang matrix, đặc biệt OTP major 28/29.
4. Đọc boot logs để phân biệt `unsupported Erlang version`, missing plugin, config syntax, cookie hoặc node name conflict.
5. Kiểm tra Erlang cookie **bằng metadata/ACL**, không in giá trị.
6. Kiểm tra DNS/nodename/EPMD/distribution TLS/ports và firewall.
7. Kiểm tra feature flags đã bật, có flag target-only chặn node cũ không.
8. Xác định metadata store Khepri/Mnesia và known issues trong release notes.
9. Kiểm tra PVC/data directory/permissions và không xóa dữ liệu.
10. Tham khảo recovery docs đúng version; giữ quorum nodes khác an toàn.

### Chẩn đoán minh họa

```text
Node A: RabbitMQ 4.3.5 + Erlang 29.x
Expected: FAIL version support gate before deployment
Reason: OTP29 support starts at RabbitMQ 4.3.7 / 4.4.0

Safe action:
  stop rollout
  choose supported RabbitMQ patch or supported OTP version
  test exact combination in staging
  DO NOT delete node data to hide the mismatch
```

Trường hợp không join cluster có thể do cookie/network, không phải cứ khác Erlang là nguyên nhân. **Đọc logs và lỗi thực** trước khi kết luận.

## 39. Runbook B — Plugin `.ez` không load hoặc exchange type không tồn tại

**Tình huống:** RabbitMQ upgrade xong, `rabbitmq-plugins list` không thấy community plugin hoạt động; app khai báo `x-delayed-message` bị `COMMAND_INVALID` hoặc lỗi exchange type.

### Kiểm tra

1. Xác định plugin là bundled hay third-party.
2. So artifact version/hash với target RabbitMQ/OTP build.
3. Đọc startup logs để tìm missing dependencies, incompatible Beam modules, signature/metadata errors.
4. Kiểm tra `enabled_plugins` và `RABBITMQ_PLUGINS_DIR`, tránh copy vào versioned built-in dir.
5. Kiểm tra maintainer status; `rabbitmq_delayed_message_exchange` hiện không còn được bảo trì.
6. Xác minh plugin enable trên **từng node**, không chỉ một node.
7. Kiểm tra definitions import có exchange type hoặc runtime parameters dựa vào plugin.
8. Đánh giá có messages đang cần delayed/retry; không xóa queue để “cho plugin load lại”.

### Khôi phục an toàn

- Tìm **artifact tương thích được xác nhận** từ maintainer/trusted build, test staging.
- Nếu không có, chuyển sang alternative có contract rõ: bounded retry queues, scheduler/outbox hoặc design khác.
- Nếu tính năng trọng yếu không có thay thế ngay, dừng upgrade/cutover, giữ workload trên supported old cluster hoặc dùng blue-green plan.
- Không chép tùy ý `.ez` từ bản cũ vào RabbitMQ mới.
- Test routing, confirms, DLQ, delay accuracy và business events sau khôi phục.

## 40. Runbook C — Spring AMQP kết nối được nhưng messages không xử lý đúng

**Tình huống:** CI nâng Boot/Java client; connection tới RabbitMQ ổn, nhưng queue có redelivery loop, JSON converter lỗi hoặc consumer ACK trước side effects.

### Phân loại lỗi

| Dấu hiệu | Khả năng nguyên nhân |
| --- | --- |
| `ACCESS_REFUSED` | Credentials/vhost/permission sai; auth plugin behavior |
| `SSLHandshakeException` | CA/cert/SAN/cipher/TLS mismatch |
| `PRECONDITION_FAILED` | Queue/exchange declare arguments không khớp (ví dụ queue type) |
| `NOT_FOUND` khi passive declare | Queue hoặc vhost/routing sai |
| `unknown exchange type` | Plugin không load hoặc plugin incompatibility |
| Java `NoSuchMethodError` | Dependency version conflict giữa libraries |
| JSON deserialize fail | Converter/schema/type headers/Jackson changes |
| Consumer ACK lag cao | Downstream/DB/prefetch or listener processing |
| Redelivery bùng nổ | Requeue loop, consumer crash/recovery, retry config |
| Return/confirm mismatch | Mandatory returns không được xử lý hoặc routing changes |
| Event business bị duplicate | ACK-after-commit gap, thiếu idempotency |

### Bước xử lý

1. Dừng rollout ứng dụng, giữ broker/quorum ổn định.
2. Xác minh effective dependency tree/BOM/JDK của app đang chạy.
3. So listener configuration (type, ack mode, concurrency, prefetch) trước/sau nâng.
4. Test cùng message ID/schema trên môi trường cô lập.
5. Check consumer commit và ACK sequence; không nuốt exception.
6. Kiểm tra outbox/confirm/return semantics và retry policy.
7. Nếu do app library/framework, rollback app khi schema/data compatibility cho phép.
8. Reconcile logical IDs và đo backlog drain, DLQ age trước đóng incident.

**Không sửa bằng việc chuyển `AcknowledgeMode.NONE` để queue nhanh rỗng.** Điều đó có thể làm mất message khi xử lý lỗi.

## 41. Runbook D — Feature flags/mixed versions ngăn node rejoin

**Tình huống:** trong cửa sổ rolling upgrade, một node cũ không join được sau khi flag mới được bật.

### Việc cần làm

- Dừng upgrade các nodes còn lại và giữ majority.
- Thu thập danh sách versions/flags trên các nodes còn hoạt động.
- Kiểm tra có flag nào đã bật **chỉ target mới hỗ trợ** hay không.
- So với supported rolling edge, metadata store và release notes.
- Không thử `disable_feature_flag`: **feature flags không thể tắt sau khi bật**.
- Không đặt lại cookie/cluster membership hoặc reset volume để ép node join.
- Dùng runbook phục hồi từ RabbitMQ release cụ thể, cân nhắc hoàn tất upgrade đúng đường nếu an toàn hoặc blue-green nếu không.
- Sau phục hồi, xây policy CI chặn enabling flags giữa các nodes khác phiên bản.

**Bài học:** thao tác feature flag là thay đổi cluster compatibility dài hạn. Nó cần approval, thời điểm đúng và bằng chứng test.

## 42. Quan sát hệ thống sau nâng cấp: không chỉ version string

Một rollout chỉ được nghiệm thu khi **data plane và business plane** khỏe:

| Layer | Metrics/evidence |
| --- | --- |
| Broker node | RabbitMQ/OTP exact patch, uptime, memory/disk alarms, CPU/disk I/O |
| Cluster | Node membership, partitions, mixed-version duration, feature flags |
| Queue | Queue type, quorum leader/members online, ready/unacked, DLQ/retry |
| Plugins | Enabled state trên mọi nodes, health của Shovel/Federation/Streams |
| Publisher | Confirm ACK/NACK, mandatory returns, confirm p95/p99, `IN_DOUBT` |
| Consumer | Registrations, ACK rate, redeliveries, processing p95/p99 |
| Java/Spring | JDK, resolved dependencies, connection recovery, exceptions |
| Business | Unique event IDs committed/s, oldest pending age, processing SLO |
| Operations | Alertmanager owners/runbooks, upgrade checkpoints, rollback/DR readiness |

### Mốc theo dõi

- Trước nâng: baseline under normal/peak representative load.
- Sau node A: quorum/performance, reconnections và errors.
- Sau node B/C: full cluster metrics và feature flags.
- Sau application rollout: confirms/returns, listener ACK/DB COMMIT, DLQ.
- Sau một khoảng vận hành đủ đại diện: SLO, capacity headroom và stability.

Nếu Management UI bị lỗi JavaScript sau upgrade, tài liệu RabbitMQ gợi ý **clear browser cache/storage/cookies** cho domain Management; điều đó khác sự cố AMQP data plane. Đừng restart broker trước khi xác minh chỉ có vấn đề UI cache.

## 43. Bài thực hành: lập ma trận để nâng từ 4.1 lên 4.4

**Bối cảnh:** staging mô phỏng production:

```text
Current:
  RabbitMQ 4.1.x on 3 nodes
  Erlang 27.x
  Quorum queue orders.created.q with 3 replicas
  rabbitmq_management and rabbitmq_prometheus
  Community delayed-message plugin still enabled
  Spring Boot app with Java 17 and AMQP 0-9-1 Java client
  Publisher confirms + consumer manual/AUTO ACK + DLQ

Goal:
  Upgrade to RabbitMQ 4.4.x
  Preserve business correctness, failover and SLO
```

### Phần A — Đọc ma trận chính thức

1. Xác minh `4.1.x → 4.4.x` không phải supported direct rolling edge.
2. Chọn đường `4.1.x → 4.2.x → 4.4.x`.
3. Xác minh **exact source/target patch** và OTP version ở mỗi hop.
4. Ghi feature flags source cần enabled trước từng hop.
5. Kiểm tra target release notes về deprecated/removed queue features.
6. Kiểm tra Khepri/migration restrictions nếu metadata store được dùng.

### Phần B — Plugin/JDK

1. Inventory enabled plugins trên từng node.
2. Chứng minh bundled plugins tương thích với distribution đích.
3. Với delayed-message plugin: kiểm tra maintainer status, lựa chọn replacement/approved exception.
4. Chạy Maven dependency tree để lấy Java client thực.
5. Kiểm tra Spring Boot starter/BOM và JDK compatibility.
6. Ghi lại actual dependency graph và test identities.

### Phần C — Thực hiện trên cluster staging

1. Dùng snapshot/restore được hỗ trợ để tạo staging state gần source.
2. Test confirms/returns/ACK, retry/DLQ và duplicate idempotency.
3. Chạy preflight: no alarm, quorum members/feature flags khỏe.
4. Upgrade từng node tới 4.2.x, mỗi lần chờ recovery.
5. Khi toàn cluster đã ở 4.2.x, xác minh và enable stable flags của phase theo docs.
6. Upgrade từng node tới 4.4.x, kiểm tra plugins và runtime.
7. Sau khi cả cluster lên 4.4, enable stable flags mới.
8. Chạy full end-to-end test, backlog drain và load tests.

### Phần D — Failure tests

1. Inject 1 node failure **trong lab**, kiểm tra quorum và Java reconnection.
2. Kill consumer sau DB COMMIT nhưng trước ACK, xác minh dedup.
3. Ngắt publisher connection gần confirm, ghi `IN_DOUBT` và retry same event ID.
4. Làm plugin third-party không load trong disposable environment, xác minh preflight chặn.
5. Test TLS certificate chain mismatch, không dùng `trust-all`.
6. Test queue declaration mismatch hoặc removed deprecated feature.
7. Kiểm tra các alerts: no-consumers, DLQ growth, missing majority.

### Phần E — Báo cáo

Báo cáo có:

- Exact versions, artifact digests, JDK vendor/patch, plugin hashes.
- Official source links và ngày kiểm tra.
- Tất cả upgrade edges và flag checkpoints.
- CI integration/fault/performance test run IDs.
- Quorum/leader/member health trước và sau.
- Confirm/return/ACK và unique committed event outcomes.
- Các breaking changes/risks còn tồn đọng.
- Go/no-go decision, owner, rollback/blue-green plan.

Không ghi bài “PASS” nếu chỉ dựng fresh RabbitMQ 4.4 và connect được. **Phải kiểm thử nâng từ trạng thái 4.1 có dữ liệu/messaging topology thực.**

## 44. Mẫu phiếu quyết định phiên bản cho mỗi release

| Trường | Giá trị cần ghi |
| --- | --- |
| Service | `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` |
| Current RabbitMQ/OTP | Exact patch + node-by-node inventory |
| Target RabbitMQ/OTP | Exact patch + artifact digest |
| Upgrade edges | Source→intermediate→target, theo official docs |
| Metadata store | Mnesia/Khepri + known issues |
| Feature flags | Source stable enabled, target post-upgrade plan |
| Plugins | Bundled vs third-party, build hashes + ownership |
| Java app | JDK vendor/patch, Spring Boot/Spring AMQP/Java client effective versions |
| Protocol | AMQP 0-9-1/1.0/Stream/MQTT/STOMP; actual required set |
| Queue/data contract | Quorum/classic/stream, confirms, ACK, retry/DLX, idempotency |
| Security | CVEs, TLS, auth, cert/secret compatibility |
| Capacity | Peak/burst, one-node-down headroom, p99 confirm/processing |
| Tests | Syntax, startup, integration, failover, business reconciliation |
| Approval | Platform, app owner, on-call, security khi cần |
| Fallback | Stop condition, rollback app vs blue-green vs DR |
| Evidence | Logs sanitized, metrics, run IDs, timestamps và release notes |

### Một decision rule

```text
A deployment is GO only when:
  officially supported version/path
  AND all third-party plugins verified or replaced
  AND exact JDK/framework/client dependencies tested
  AND quorum and data-safety tests pass
  AND security and SLO gates pass
  AND approved recovery/cutover plan exists.
Otherwise: NO-GO or formally approved exception.
```

## 45. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “OTP mới nhất luôn chạy với RabbitMQ cũ” | Node không start/join | Dùng exact patch compatibility matrix |
| Ghi `RabbitMQ 4.3 supports OTP 29` cho mọi patch | 4.3.5 bị hiểu sai | OTP29 bắt đầu từ 4.3.7 |
| Dùng Erlang 28 cho mọi 4.2 cluster | Khepri rolling known issue | Kiểm tra new-cluster-only caveat |
| Xem OTP26 còn supported production mới | EOL/security risk | Chọn maintained Erlang theo docs |
| RabbitMQ 4.1 → 4.4 rolling trực tiếp | Unsupported mixed-version | Đi qua 4.2 hoặc blue-green |
| Bỏ qua stable feature flags | Node mới có thể không start | Enable đúng phase theo upgrade docs |
| Enable new flags giữa mixed cluster | Node cũ không rejoin | Chỉ sau all nodes upgraded |
| Tin downgrade luôn được | Data store/metadata incompatibility | Blue-green/DR plan |
| Copy bundled plugin `.ez` từ server cũ | Code mismatch | Lấy bundled plugin cùng distribution |
| Copy community plugin bất kỳ | Startup/routing failure | Verified artifact + tests |
| Phụ thuộc delayed-message plugin unmaintained | Không có security/compat guarantee | Replacement/risk acceptance |
| Bật plugin trên một node là đủ | Behavior khác giữa các nodes | Inventory/validate all nodes |
| Java client version 5.x nghĩa broker phải 5.x | Chọn nhầm versions | Phân biệt client branch/protocol |
| Nhầm AMQP 0-9-1 với AMQP 1.0 | Incompatible APIs/semantics | Chọn đúng starter/client/protocol |
| Vì amqp-client dùng JDK 8 nên Boot 4.2 dùng Java 8 | App không chạy | Lấy maximum của min requirements |
| Chỉnh amqp-client transitive theo cảm tính | Binary/framework behavior break | BOM + integration tests |
| Không pin Docker image digest | Reproducibility kém | Version/digest lock |
| CI chỉ test target fresh install | Không thấy migration failures | Test source-to-target path |
| Chỉ test TCP connection | Không thấy confirm/ACK/DLQ errors | Multi-layer contract tests |
| Restart node quorum-critical | Mất majority | Pre-stop quorum safety check |
| Rollback bằng cách xóa PVC | Mất dữ liệu | Recovery runbook/data protection |
| Một lỗi plugin thì purge queue | Mất business data | Giữ source/cutover đúng |
| Tin publisher confirm = consumer success | Sai business SLO | Unique committed IDs |
| Bỏ qua callback returns | Unroutable được đánh dấu success | Mandatory + return handling |
| Retry publisher timeout bằng event ID mới | Duplicate side effects | Stable ID + outbox/idempotency |
| Không test TLS sau nâng Erlang/JDK | SSLHandshakeException | Full cert/crypto matrix |
| Metric scrape lên không có nghĩa broker khỏe | SLO có thể fail | Synthetic + business metrics |
| Không cập nhật ma trận sau security patches | Knowledge stale | Verified-at + ownership |

## 46. Câu hỏi tự kiểm tra

1. RabbitMQ server version và RabbitMQ Java client version có cần trùng số không?
2. Vì sao cần ma trận **exact RabbitMQ patch ↔ Erlang/OTP**, không chỉ major/minor?
3. RabbitMQ 4.3.5 có nằm trong nhóm hỗ trợ Erlang 29 không?
4. Erlang 29 bắt đầu được RabbitMQ hỗ trợ từ những phiên bản nào tại mốc tài liệu này?
5. Erlang 28 có caveat gì với RabbitMQ 4.2/Khepri rolling upgrades?
6. OTP26 còn là lựa chọn được hỗ trợ lâu dài cho new production không?
7. Cluster mixed OTP major có nên duy trì lâu dài không?
8. Đường rolling từ RabbitMQ 4.1.x lên 4.4.x gồm những hops nào?
9. RabbitMQ 4.2.x có thể rolling trực tiếp lên 4.4.x không?
10. Vì sao không thể dựa vào so sánh số version để chấp thuận rolling?
11. Feature flags phải được bật vào thời điểm nào?
12. Một feature flag sau khi bật có thể tắt lại không?
13. Khi feature flag target-only được bật, node cũ có thể bị gì?
14. Khepri ở RabbitMQ 3.13 ảnh hưởng upgrade lên 4.x thế nào?
15. Plugin bundled và community plugin khác nhau về bảo đảm tương thích?
16. Vì sao `rabbitmq_delayed_message_exchange` cần đánh giá rủi ro riêng?
17. Vì sao copy `.ez` từ RabbitMQ cũ sang bản mới không bảo đảm chạy?
18. JDK tối thiểu của AMQP 0-9-1 Java client 5.x là bao nhiêu?
19. JDK tối thiểu của RabbitMQ Stream Java Client 1.x là bao nhiêu?
20. Vì sao Spring Boot 4.2 không chạy JDK 8 dù amqp-client 5.x hỗ trợ JDK 8?
21. Tại sao nên giữ dependency versions theo BOM của Spring Boot?
22. AMQP 0-9-1 và AMQP 1.0 khác nhau ở những ranh giới nào?
23. Những lớp gì cần test ngoài việc AMQP TCP port mở?
24. `rabbitmqctl list_feature_flags` cho biết gì?
25. Tại sao `check_if_node_is_quorum_critical` không phải Kubernetes liveness check?
26. Trong rolling, khi nào được dừng node thứ hai?
27. RabbitMQ downgrade được officially supported không?
28. Blue-green cần những cơ chế gì để không mất/nhân đôi logical events?
29. Khi Java client reconnect sau broker restart, vì sao có thể redelivery?
30. Publisher confirm timeout có tự chứng minh message chưa được broker nhận không?
31. Khi plugin failed load, tại sao không nên xóa queue/exchange?
32. Một compatibility matrix phải lưu nguồn và `verified_at` để làm gì?
33. CI negative case `4.3.5 + OTP29` phải bị chặn ở bước nào?
34. Tại sao cần stress/fault test trong mixed-version window và full target?
35. Trước khi coi upgrade hoàn tất, cần đối soát loại dữ liệu nào?

## 47. Ghi nhớ

**Ma trận tương thích RabbitMQ là ma trận nhiều chiều: broker exact patch, Erlang/OTP, plugin artifacts, queue/metadata features, Java client branch, Spring Boot/Spring AMQP, JDK và wire protocol.** Tổ hợp “có thể chạy” chưa chắc “được upstream hỗ trợ”; “upstream hỗ trợ” chưa đủ để kết luận ứng dụng đã qua integration/chaos tests; “test PASS” chỉ đủ go-live khi kèm owner, SLO, security và recovery plan.

Theo tài liệu chính thức tại **28/11/2026**, RabbitMQ **4.4.0–4.4.1** hỗ trợ Erlang/OTP **27.0–29.x**; OTP29 chỉ được hỗ trợ trong dòng RabbitMQ 4.3 từ **4.3.7**, OTP28 đầy đủ từ **4.3.6**. **RabbitMQ 4.1.x không có đường rolling trực tiếp lên 4.4.x**; phải đi qua **4.2.x** hoặc chọn migration strategy phù hợp. Những giá trị này **phải được kiểm chứng lại trước khi nâng cấp sau thời điểm bài học**.

Plugin **bundled** được đóng gói tương thích với RabbitMQ release của nó; plugin **community/in-house** cần verified binary, support/maintenance check và tests độc lập. RabbitMQ Java client **AMQP 0-9-1 5.x** có hỗ trợ JDK 8+, nhưng **Spring Boot 4.2** cần JDK 17+ và dependency tree/BOM đúng. AMQP 0-9-1, AMQP 1.0 và Stream protocol không hoán đổi API chỉ bằng cách cập nhật version.

Khi nâng cluster, **bật stable feature flags đúng pha, kiểm tra quorum trước từng node, không giả định downgrade được hỗ trợ, giữ publisher confirms và consumer ACK-after-COMMIT, kiểm thử reconnect/redelivery và đối soát stable event IDs**. Thành công thực sự là RabbitMQ cluster, plugins và Java/Spring applications hoạt động cùng nhau đúng SLO **và đúng ngữ nghĩa nghiệp vụ**, không phải chỉ chạy được lệnh `rabbitmqctl status`.

## Tài liệu tham khảo chính thức

### RabbitMQ server, Erlang và nâng cấp

- [RabbitMQ — Erlang Version Requirements (Compatibility Matrix)](https://www.rabbitmq.com/docs/which-erlang)
- [RabbitMQ — Upgrading RabbitMQ (Supported Paths, Plugins, Downgrades)](https://www.rabbitmq.com/docs/upgrade)
- [RabbitMQ — Rolling (In-place) Upgrade](https://www.rabbitmq.com/docs/rolling-upgrade)
- [RabbitMQ — Feature Flags](https://www.rabbitmq.com/docs/feature-flags)
- [RabbitMQ — Blue-Green Deployment](https://www.rabbitmq.com/docs/blue-green-upgrade)
- [RabbitMQ — Deprecated Features](https://www.rabbitmq.com/docs/deprecated-features)
- [RabbitMQ — Deprecated Features List](https://www.rabbitmq.com/release-information/deprecated-features-list)
- [RabbitMQ — Release Information](https://www.rabbitmq.com/release-information)

### Plugins và protocol

- [RabbitMQ — Plugins](https://www.rabbitmq.com/docs/plugins)
- [RabbitMQ — Community Plugins](https://www.rabbitmq.com/community-plugins)
- [RabbitMQ — Installing Third-party Plugins](https://www.rabbitmq.com/docs/community-plugins)
- [RabbitMQ — AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)

### Java, Spring và dữ liệu nghiệp vụ

- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Java Client Support Timeline](https://www.rabbitmq.com/client-libraries/java-versions)
- [RabbitMQ — Java Client API Reference](https://rabbitmq.github.io/rabbitmq-java-client/api/current/)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring Boot — AMQP/RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html)
- [Spring Boot — Dependency Versions](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
