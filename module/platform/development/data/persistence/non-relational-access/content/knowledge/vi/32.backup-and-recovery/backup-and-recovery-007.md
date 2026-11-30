# Khôi phục dữ liệu gốc trước rồi tái tạo chỉ mục hoặc mô hình dẫn xuất

## 1. Bài toán: hệ thống hoạt động trở lại nhưng dữ liệu phải đúng

Trong một hệ thống Java truy cập nhiều mô hình NoSQL, dữ liệu nghiệp vụ thường được ghi ở một nơi và được biểu diễn thêm ở nhiều nơi khác để phục vụ truy vấn nhanh: collection MongoDB chứa đơn hàng, Redis giữ trạng thái đơn hàng mới nhất, Cassandra chứa timeline theo khách hàng, Neo4j lưu quan hệ giữa khách hàng với sản phẩm, còn chỉ mục tìm kiếm hỗ trợ lọc theo từ khóa. Những bản sao phục vụ đọc này có thể được cập nhật bằng sự kiện, Change Data Capture (CDC), transactional outbox hoặc một tác vụ định kỳ.

Khi sự cố xảy ra, **không thể chỉ khởi động lại mọi kho cùng lúc và coi như đã phục hồi**. Nếu kho nguồn được đưa về trạng thái lúc 10:00 nhưng Redis hay search index còn chứa cập nhật lúc 10:30, người dùng có thể nhìn thấy dữ liệu chưa tồn tại ở nguồn mới phục hồi. Nếu phục hồi cache cũ sau khi đã phát lại sự kiện mới, cache có thể ghi đè dữ liệu đúng. Nếu xóa khỏi nguồn một dữ liệu theo yêu cầu riêng tư nhưng dựng lại chỉ mục từ snapshot quá cũ, dữ liệu đã xóa có nguy cơ xuất hiện trở lại.

Nguyên tắc xuyên suốt bài học là **xác định và khôi phục nguồn có thẩm quyền trước, sau đó mới xây dựng và công bố các bản dẫn xuất từ một trạng thái nguồn đã được kiểm chứng**. Thứ tự này là một quan hệ phụ thuộc về mặt dữ liệu, không nhất thiết là mệnh lệnh khởi động từng tiến trình theo hàng dọc: có thể chuẩn bị hạ tầng hoặc rebuild độc lập song song, nhưng không cho hệ thống đọc phục vụ người dùng từ bản dẫn xuất trước khi nó khớp với trạng thái nguồn được chấp nhận.

Bài học thuộc chương **Sao lưu và khôi phục** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Trọng tâm là cách ứng dụng Java dùng MongoDB, Redis, Cassandra, Neo4j thực hiện khôi phục có thể kiểm chứng, bao gồm snapshot, backup, nhất quán, giao dịch, chỉ mục, mở rộng và xử lý lỗi.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện **source of truth**, bản sao phục vụ đọc, cache, chỉ mục, event log và những nguồn có thẩm quyền khác nhau theo từng miền dữ liệu.
2. Lập sơ đồ phụ thuộc khôi phục và chọn đúng điểm phục hồi dựa trên RPO, RTO, phiên bản schema, thời điểm commit và yêu cầu giữ/xóa dữ liệu.
3. Phục hồi dữ liệu gốc, xác thực tính toàn vẹn, rồi tái tạo MongoDB index, Redis cache, Cassandra query table, Neo4j graph projection hoặc search index theo đúng phụ thuộc.
4. Kết hợp snapshot/backfill với CDC hoặc outbox để không bỏ sót thay đổi trong thời gian rebuild.
5. Thiết kế checkpoint, version guard, tombstone, idempotency, kiểm tra đối soát và cutover/rollback cho Java service.
6. Viết runbook, bài kiểm thử khôi phục và tiêu chí nghiệm thu định lượng, tránh kết luận thành công chỉ dựa vào việc container chạy lại.

## 2. Phân loại nguồn và dữ liệu dẫn xuất

Một record có mặt trong nhiều database không đồng nghĩa tất cả các bản sao đều là nguồn chuẩn. Cần xác định **ai có quyền quyết định giá trị cuối cùng**, **ai có quyền tạo/xóa bản ghi**, và **có thể dựng lại bản sao đó chỉ bằng nguồn đã được giữ hay không**.

| Thành phần | Vai trò có thể có | Nguồn phục hồi đáng tin cậy | Khi nào cần phục hồi trước |
|---|---|---|---|
| MongoDB collection đơn hàng | Nguồn giao dịch nghiệp vụ | Snapshot/backup hợp lệ, oplog/PITR nếu có, event bù được xác minh | Khi đơn hàng là record có thẩm quyền |
| MongoDB secondary index | Cấu trúc phục vụ truy vấn trên collection | Bản ghi nguồn và đặc tả index: fields, uniqueness, collation, partial filter, TTL | Sau khi dữ liệu gốc và schema đã đúng; riêng unique constraint có thể cần bảo vệ từ lúc import |
| Redis cache trạng thái | Bản dẫn xuất có TTL | Đọc trạng thái hiện tại ở nguồn, hoặc snapshot cộng sự kiện | Sau khi biết nguồn và quy tắc TTL |
| Redis Streams | Có thể là hàng đợi hoặc event log đáng tin cậy | Backup Redis, chính sách retention, đối chiếu producer/consumer checkpoint | **Trước** projection nếu Stream là nguồn sự kiện duy nhất còn lại |
| Cassandra bảng theo truy vấn | Có thể là read model | Nguồn nghiệp vụ cùng key thiết kế, phép biến đổi và sự kiện | Sau nguồn; nếu Cassandra là nguồn ghi chính thì phải phục hồi Cassandra trước |
| Neo4j node/relationship | Có thể là graph gốc hoặc graph projection | Backup graph gốc, hoặc dữ liệu nghiệp vụ và phép tạo graph | Theo vai trò thực tế; không mặc định Neo4j là bản dẫn xuất |
| Search index, vector index | Bản dẫn xuất phục vụ tìm kiếm | Record nguồn, mapping/analyzer, phiên bản embedding model, quyền truy cập | Sau nguồn và định nghĩa chỉ mục |
| Transactional outbox / CDC log | Nhật ký thay đổi, có thể bắt buộc để catch-up | Log giữ được đầy đủ từ watermark đã chốt | Phải có sẵn trước khi bắt đầu replay; không được xóa sớm |
| Audit, payment confirmation | Bằng chứng hoặc hệ thống có thẩm quyền khác | Hệ thống ghi nhận gốc, nhật ký bất biến, chứng từ bên ngoài | Cần đối soát riêng; không được xem là cache có thể dựng lại |

**Quy tắc nhận diện:** nếu xóa toàn bộ một kho và có thể tái tạo đúng mọi bản ghi, quyền truy cập, xóa dữ liệu và thứ tự phiên bản từ các nguồn khác đã giữ, kho đó là **dẫn xuất** đối với phạm vi đang xét. Nếu không thể tái tạo, nó chứa thông tin có thẩm quyền cần backup/khôi phục độc lập.

Ví dụ, nếu hệ thống cho phép nhân viên sửa quan hệ ở Neo4j nhưng sự sửa đổi này không bao giờ được ghi về MongoDB hoặc event log, graph không còn là bản dẫn xuất thuần túy. Khôi phục graph bằng cách dựng lại từ MongoDB sẽ **làm mất** các sửa đổi hợp lệ đó. Phải sửa kiến trúc nguồn hoặc coi Neo4j là một nguồn có thẩm quyền riêng khi lập kế hoạch.

### 2.1. Sơ đồ phụ thuộc của một hệ thống Java

~~~mermaid
flowchart TD
    B[Backup/PITR của nguồn nghiệp vụ] --> S[Khôi phục và kiểm chứng nguồn]
    L[Outbox / event log còn giữ từ watermark] --> C[Phát lại và bắt kịp thay đổi]
    S --> X[Snapshot / backfill tại trạng thái đã chốt]
    X --> RM[Redis cache và materialized view]
    X --> CA[Cassandra read model]
    X --> GR[Neo4j graph projection]
    X --> SI[Search / vector index]
    C --> RM
    C --> CA
    C --> GR
    C --> SI
    RM --> V[Đối soát và xác nhận thế hệ mới]
    CA --> V
    GR --> V
    SI --> V
    V --> P[Chuyển tuyến đọc / công bố phục hồi]
~~~

Hình trên dùng MongoDB đơn hàng làm ví dụ nguồn; với hệ thống khác, đổi node **S** thành Cassandra, Neo4j, Redis hay một dịch vụ khác nếu đó là nơi giữ dữ liệu có thẩm quyền. Nếu có nhiều nguồn gốc, hãy vẽ một đồ thị phụ thuộc theo từng aggregate hoặc miền, xác định điểm khôi phục tương ứng và những ràng buộc liên miền cần đối soát.

### 2.2. Phân biệt bốn loại nhất quán khi phục hồi

| Mức cần bảo đảm | Câu hỏi kiểm chứng | Ví dụ |
|---|---|---|
| **Nguyên vẹn nguồn** | Giao dịch đã commit trước recovery point có được giữ đúng không? | Một đơn hàng và sự kiện outbox cùng tồn tại, không còn bản ghi nửa chừng |
| **Nhất quán phép biến đổi** | Projection có dùng đúng schema và logic mapping không? | Trạng thái PAID ở MongoDB được biểu diễn PAID ở Redis, không phải CREATED |
| **Nhất quán phiên bản/thứ tự** | Sự kiện cũ có thể ghi đè dữ liệu mới không? | Version 41 không bị event version 40 thay thế |
| **Nhất quán khi công bố** | Client có nhìn thấy phối hợp các projection của các thời điểm lệch nhau không? | API tổng hợp không trả search result mới nhưng detail cũ |

Không một thao tác khôi phục single database nào tự động bảo đảm cả bốn mức trên một kiến trúc nhiều kho. Phải thiết kế ranh giới đồng bộ hoặc chấp nhận mức nhất quán cuối cùng có giới hạn và đo được.

## 3. Chọn Recovery Point và tiêu chí RPO/RTO

**RPO (Recovery Point Objective)** là lượng dữ liệu có thể mất tính theo thời gian hoặc số sự kiện tối đa được chấp nhận. **RTO (Recovery Time Objective)** là thời hạn để dịch vụ trở lại mức hoạt động đã cam kết. Hai chỉ tiêu khác nhau: khôi phục nhanh từ backup rất cũ có thể đạt RTO nhưng vi phạm RPO; khôi phục dữ liệu mới nhất quá chậm có thể đạt RPO nhưng vi phạm RTO.

Ví dụ một hệ thống đặt hàng quy định:

- RPO dữ liệu nguồn không quá **5 phút** đối với sự cố được phân loại.
- API chi tiết đơn hàng phải sẵn sàng trước **30 phút**; search và thống kê được phép phục hồi sau, trong **90 phút**, nếu giao diện công bố sự hạn chế rõ ràng.
- Dữ liệu thanh toán phải được đối soát với payment provider vì xác nhận thanh toán ngoài hệ thống không tự đảo ngược khi restore database.
- Xóa dữ liệu theo yêu cầu pháp lý không được tái xuất hiện chỉ vì snapshot cũ còn chứa bản ghi.

Các số ở đây **chỉ là ví dụ về SLO**, cần thay bằng mục tiêu của sản phẩm.

### 3.1. Định nghĩa một mốc khôi phục rõ ràng

Không chỉ ghi "khôi phục từ bản sao lưu tối qua". Hãy ghi một **recovery manifest** có các thông tin:

~~~yaml
recovery_id: order-recovery-2026-example
source_domain: orders
source_store: mongodb
backup_id: snapshot-2026-example
backup_verification: checksum-and-restore-test-passed
recovery_point_utc: "2026-11-28T10:00:00Z"
source_schema_version: 12
projection_schema_version: 8
projection_generation: rebuild-g42
event_log_start: retained-from-or-before-source-watermark
event_log_high_watermarks:
  partition_0: 89310
  partition_1: 52900
restrictions:
  writes: gated-during-restore
  reads: source-only-until-cutover
acceptance:
  no_duplicate_business_ids: true
  no_deleted_record_resurrection: true
  projection_lag_seconds_max: 30
~~~

Manifest minh họa, không phải định dạng do MongoDB hoặc Kafka bắt buộc. **Watermark phải là vị trí có nghĩa trong nguồn sự kiện**: log sequence number, outbox sequence theo đúng phạm vi bảo đảm thứ tự, CDC resume token hợp lệ hoặc offset trên từng partition. Timestamp UTC chỉ là thông tin đối chiếu; hai nguồn ghi song song có thể có clock skew hoặc transaction commit theo thứ tự khác với đồng hồ.

Một topic phân vùng **không có một offset toàn cục**. Nếu các sự kiện được chia cho bốn partition thì checkpoint của lần phục hồi là một **vector gồm bốn offset**, và phải thỏa điều kiện hoàn thành cho từng partition. Nếu phụ thuộc giữa các aggregate trên nhiều partition, cần cơ chế barrier, version nghiệp vụ hoặc đối soát phụ thuộc thay vì suy ra total order từ offset.

### 3.2. Khôi phục nhiều nguồn khác nhau

Một hệ thống có MongoDB đơn hàng, Cassandra ledger và Neo4j quyền truy cập đều là nguồn gốc thì phục hồi từng database về cùng timestamp **chưa chắc** tạo ra một transaction snapshot nhất quán xuyên các hệ. Không có cơ chế transaction liên kho chung, thời điểm quan sát và commit có thể khác nhau.

Các bước hợp lý là:

1. Xác định **nguồn có thẩm quyền theo miền** và các giao dịch bên ngoài (thanh toán, gửi hàng, email) không thể đảo ngược.
2. Chọn điểm khôi phục **có thể chứng minh** cho từng miền, ghi nhận sai lệch và quan hệ phụ thuộc.
3. Nếu một transaction đã thành công ở hệ A nhưng sự kiện sang hệ B bị mất, dùng outbox/audit hoặc reconciliation để bổ sung theo quy tắc nghiệp vụ.
4. Nếu không đủ bằng chứng, đặt giao dịch vào trạng thái cần kiểm tra thủ công thay vì tự suy ra "đã thất bại" rồi tái thực hiện.

## 4. Trước khi restore: đóng băng đường ghi và giữ bằng chứng

Trình tự trước khi sửa dữ liệu có ý nghĩa quyết định đến khả năng phục hồi và khả năng điều tra.

### 4.1. Tránh lan truyền lỗi qua projection

Khi nghi dữ liệu nguồn bị hỏng hoặc cần phục hồi tới một mốc cũ:

- Ngăn hoặc đặt hàng đợi **đường ghi nghiệp vụ** phù hợp với quyết định vận hành; xác định rõ hành vi với request đang xử lý và event đang bay.
- Tạm ngừng **consumer CDC/outbox và job backfill** có thể đẩy dữ liệu mới hoặc dữ liệu sai vào kho đang dùng; giữ lại vị trí checkpoint và khoảng log cần phát lại.
- Giữ nguyên **backup, log thay đổi, transaction evidence, audit và manifest** dùng cho đối chiếu. Không rút ngắn retention theo thói quen dọn dẹp ngay sau khi restore.
- Công bố trạng thái read-only, degraded hoặc unavailable cho các API phụ thuộc, tránh trả 200 OK với dữ liệu chưa được kiểm chứng.
- Tách tài khoản và môi trường phục hồi khỏi sản xuất nếu cần diễn tập hoặc kiểm tra snapshot, hạn chế khả năng một lệnh nguy hiểm tác động tới kho đang phục vụ người dùng.

Với hệ thống đa tenant, hãy xác định xem lỗi chỉ thuộc một tenant, một partition hay toàn bộ cụm. Phục hồi một tenant từ bản snapshot cũ đòi hỏi đối soát cập nhật và xóa xảy ra sau mốc đó; không được overwrite các tenant khác chỉ vì dùng chung cơ sở dữ liệu.

### 4.2. Đánh giá backup thực sự dùng được

Kiểm tra không chỉ sự tồn tại của file mà còn khả năng sử dụng:

| Kiểm tra | Bằng chứng yêu cầu |
|---|---|
| Backup đầy đủ | Snapshot, incremental, WAL/oplog/commitlog cần thiết còn đủ từ điểm chọn |
| Tính nhất quán | Backup application-consistent hoặc cơ chế phục hồi được hỗ trợ; transaction boundary rõ |
| Toàn vẹn dữ liệu | Checksum, danh sách object, số lượng, kiểm tra thử restore gần đây |
| Phiên bản | Định dạng backup tương thích phiên bản engine, extension, driver, schema/migration |
| Quyền và bí mật | Khóa giải mã KMS, chứng thư TLS, credential, policy, IAM/ACL và quyền restore |
| Địa chỉ và topology | Replica/cluster/shard mapping, tên node, DC, RF, replication và dung lượng |
| Xóa dữ liệu | Tombstone, yêu cầu erasure, danh sách suppression có nguồn đáng tin cậy |
| CDC/catch-up | Log còn giữ từ trước snapshot watermark và không có khoảng trống chưa giải thích |

**Backup có checksum đúng vẫn có thể sai về nghiệp vụ**: một snapshot có thể được tạo sau khi một bug xóa nhầm dữ liệu; một full backup có thể thiếu log cần cho PITR. Bước chọn điểm phục hồi phải dựa vào bằng chứng ứng dụng chứ không chỉ vào tình trạng file.

## 5. Kế hoạch theo giai đoạn với cổng nghiệm thu

| Giai đoạn | Mục đích | Điều kiện được sang bước tiếp theo |
|---|---|---|
| 0. Điều tra và cô lập | Chặn ghi sai, giữ bản sao và log | Phạm vi sự cố, nguồn, RPO/RTO và recovery manifest đã chốt |
| 1. Khôi phục nguồn | Restore vào môi trường cô lập/green; áp dụng PITR và schema thích hợp | Nguồn vượt qua kiểm tra toàn vẹn dữ liệu, quan hệ, ràng buộc nghiệp vụ |
| 2. Đặt lại nền cho projection | Tạo generation mới, cấu hình mapping, index, constraints | Target mới sẵn sàng nhận backfill, chưa công bố cho production read |
| 3. Backfill và CDC catch-up | Dựng dẫn xuất từ nguồn, xử lý thay đổi sau snapshot | Không có gap, checkpoint được xác nhận, độ trễ trong ngưỡng |
| 4. Đối soát | So sánh nguồn với projection, kiểm tra lỗi/xóa/ACL | Ngưỡng lệch và kiểm thử canary đạt theo từng use case |
| 5. Cutover | Chuyển dần tuyến đọc, mở ghi có kiểm soát | API, dữ liệu và monitor đạt tiêu chí; có quyết định rollback |
| 6. Quan sát và kết thúc | Theo dõi stale/duplicate/lag, chốt chứng cứ và hậu kiểm | SLO ổn định; log, checkpoint, phiên bản được lưu theo retention |

Khuyến nghị dùng **blue/green** hoặc **generation-based rebuild** cho bản dẫn xuất: xây dựng thế hệ mới cạnh thế hệ đang phục vụ, xác nhận rồi chuyển pointer/alias. Cách này tránh giai đoạn mà người dùng truy vấn một index mới chỉ chứa 30% dữ liệu. Nếu bộ nhớ/dung lượng không cho phép chạy hai bản, cần cơ chế khóa đọc hoặc chế độ degraded rõ ràng.

### 5.1. Phân biệt hai chiến lược trong thời gian rebuild

**Chiến lược A — Dừng ghi tạm thời:** sau khi phục hồi nguồn, chặn đường ghi nghiệp vụ và giữ trạng thái ổn định đến lúc backfill/validation/cutover. Dễ chứng minh tính nhất quán hơn, nhưng RTO và thời gian tạm ngừng ghi có thể lớn.

**Chiến lược B — Nguồn tiếp tục nhận ghi:** giữ log thay đổi bền vững **từ trước mốc snapshot**, backfill lên generation mới rồi replay/catch-up tới watermark đã chốt. Cần giải quyết concurrency giữa backfill và CDC, xóa dữ liệu, version guard và thứ tự per-key. Chiến lược B mở rộng tốt hơn nhưng có nhiều tiền điều kiện; nếu log bị cắt mất đoạn cần thiết, phải resnapshot hoặc dùng biện pháp đối soát khác có thể chứng minh không mất cập nhật.

## 6. Khôi phục nguồn gốc: dữ liệu trước, tính năng truy vấn sau

### 6.1. Thứ tự logic không đồng nhất với thứ tự thao tác vật lý

Nguyên tắc "nguồn trước, chỉ mục sau" là **thứ tự phụ thuộc tính đúng đắn**. Nhiều công cụ backup engine khôi phục luôn data pages, secondary indexes hoặc metadata như một phần của một backup vật lý; không có yêu cầu chung bắt buộc bỏ index có sẵn rồi xây lại. Với logical restore, có thể cần tạo collection, schema hoặc unique constraint **trước hoặc trong quá trình import** để duy trì ràng buộc dữ liệu.

Điều bắt buộc là **không công bố một chỉ mục hoặc bản dẫn xuất dựa trên nguồn chưa phục hồi/kiểm chứng**, và không dùng kết quả index để "chứng minh" nguồn đã đúng.

### 6.2. Nguồn là MongoDB

Nếu MongoDB là nơi ghi đơn hàng chính:

1. Dựa vào công cụ backup/PITR **phù hợp với kiểu triển khai** (replica set, sharded cluster hoặc dịch vụ quản lý). Không tự ghép file dump từ các shard ở các thời điểm khác nhau rồi xem đó là snapshot xuyên cụm.
2. Kiểm tra trạng thái source collection, document count, unique business key, quyền truy cập, schema validation, transaction invariant và các collection liên quan như outbox.
3. Kiểm tra khả năng khôi phục **đã commit** theo write concern và chính sách journaling/backup đã chọn; transaction không rõ kết quả phải đối soát theo business key.
4. Xác nhận replica set/election, replication lag và read preference nếu hệ thống đọc qua secondary. Đừng coi một secondary chưa bắt kịp là bằng chứng dữ liệu bị mất.
5. Chỉ sau khi nguồn đúng, tái tạo các index bị thiếu/sai bằng manifest versioned hoặc migration đã kiểm duyệt; xác nhận unique, partial filter, collation, TTL, sparse, text/wildcard và các query plan quan trọng tùy ứng dụng.

Ví dụ tạo lại các index phục vụ tìm đơn hàng (MongoDB Sync Driver):

~~~java
MongoCollection<Document> orders = database.getCollection("orders");

// Khóa nghiệp vụ phải thực sự duy nhất trong phạm vi tenant.
orders.createIndex(
    Indexes.ascending("tenantId", "orderId"),
    new IndexOptions().unique(true).name("ux_tenant_order"));

// Đường truy vấn xem lịch sử của một khách hàng.
orders.createIndex(
    Indexes.compoundIndex(
        Indexes.ascending("tenantId", "customerId"),
        Indexes.descending("createdAt")),
    new IndexOptions().name("ix_customer_history"));
~~~

Ví dụ giả định đã import các lớp **Document**, **MongoCollection**, **Indexes**, **IndexOptions**, và biến **database** là một MongoDatabase đã kết nối. Đây là mã dựng **secondary index từ dữ liệu đang có**, không phải mã restore backup. Trước khi tạo unique index, hãy kiểm tra và xử lý dữ liệu trùng lặp theo quyết định nghiệp vụ; nếu tồn tại duplicate, MongoDB có thể từ chối index build. Index lớn có thể làm tăng CPU, I/O và dung lượng tạm; cấu hình thời gian build/traffic theo RTO.

**TTL cần thận trọng:** khi index TTL được khôi phục, dữ liệu có timestamp quá hạn có thể tiếp tục bị xóa bởi cơ chế TTL bất đồng bộ. Nếu đang điều tra hoặc cần giữ dữ liệu để đối soát, phải hiểu tác động của chính sách TTL trước khi bật lại; không coi "chưa biến mất ngay" là dữ liệu vẫn còn hợp lệ.

### 6.3. Nguồn là Cassandra

Nếu Cassandra là nguồn có thẩm quyền, không xóa keyspace rồi nạp đơn giản như một bản projection. Phục hồi cần tuân theo quy trình snapshot/SSTable/commitlog/PITR **được hỗ trợ** ở đúng phiên bản và topology, đồng thời chú ý:

- **Schema trước hoặc phù hợp với data restore:** partition/clustering key, UDT, table options, compaction, TTL, replication strategy và DC phải tương thích.
- **Replication và repair:** xác nhận RF, token ownership, node state, schema agreement và quy trình phục hồi replica. Một node lên trạng thái UN chưa có nghĩa mọi partition đều có đủ replica nhất quán.
- **Tombstone và GC:** nếu resurrect dữ liệu từ snapshot cũ khi delete/tombstone ở replica khác đã được compact hoặc vượt giới hạn bảo đảm, có nguy cơ **zombie data**. Không trộn các snapshot/replica lệch thời điểm tùy tiện; tuân thủ quy trình restore/repair của Cassandra.
- **Timestamp ghi và TTL:** Cassandra dùng cơ chế last-write-wins dựa trên timestamp ghi cho nhiều mutation. Việc backfill với timestamp mới không tự bảo đảm thứ tự phiên bản nghiệp vụ; các sự kiện đến sau nhưng chứa dữ liệu cũ có thể ghi đè.
- **Consistency level:** kiểm thử đọc/ghi theo CL mà sản phẩm dùng (LOCAL_QUORUM, QUORUM...), không thay bằng ONE trong quá trình nghiệm thu mà quên thông báo.

Chỉ sau khi xác định Cassandra đã hồi phục đúng trạng thái nguồn mới dựng các bảng truy vấn khác hoặc pipeline downstream. Nếu một bảng đã được thiết kế là projection và có thể backfill đầy đủ, có thể tái tạo riêng theo cách ở phần 10.

### 6.4. Nguồn là Neo4j

Nếu quan hệ, quyền hoặc topology đồ thị là nghiệp vụ gốc, hãy dùng cơ chế backup/restore hỗ trợ bởi phiên bản và edition đang triển khai. Sau restore:

- Xác nhận node/relationship count theo label/type và các invariants: không có quan hệ quyền trỏ tới node không hợp lệ, khóa nghiệp vụ duy nhất, cardinality đúng.
- Xác nhận schema constraints, indexes, loại bản ghi và thông tin định tuyến/cluster nếu có.
- Dùng transaction và **bookmark** phù hợp khi kiểm tra read-after-write qua Neo4j Java Driver trong cluster; server đã mở cổng Bolt không đồng nghĩa bản đọc đã thấy transaction mới nhất.
- Phục hồi audit hoặc event log liên quan nếu chúng là đầu vào duy nhất có thể giải thích thay đổi quyền đã xảy ra.

Ngược lại, nếu graph chỉ được dựng từ MongoDB/Cassandra thì không cần ưu tiên khôi phục một graph backup cũ; tạo graph thế hệ mới từ nguồn và đối soát có thể an toàn hơn.

### 6.5. Nguồn là Redis

Redis không phải lúc nào cũng là cache. Một hệ thống có thể dùng Redis Streams, sorted set hoặc key-value như kho ghi chính cho một miền. Khi đó phải dùng cơ chế backup phù hợp (RDB/AOF, persistence/replication policy và bản sao dự phòng) để phục hồi **giá trị có thẩm quyền**, trước khi build các bản dẫn xuất.

Nếu Redis chỉ là cache, lựa chọn phổ biến hơn là **làm trống hoặc cô lập namespace cache thế hệ mới** rồi tái sinh từ nguồn; phục hồi cache từ backup cũ thường không giúp xác minh tính đúng đắn và có thể tái tạo dữ liệu hết hạn hoặc đã bị xóa. Không chạy FLUSHALL/FLUSHDB lên Redis chia sẻ nhiều ứng dụng nếu chưa xác định đúng phạm vi: dùng namespace/generation/key prefix hoặc instance riêng.

## 7. Kiểm chứng nguồn trước khi dùng để rebuild

Đừng lấy số lượng bản ghi tổng làm oracle duy nhất. Hai trạng thái cùng 1 triệu tài liệu có thể khác hàng chục nghìn nội dung, quyền truy cập và quan hệ.

| Nhóm kiểm chứng | Ví dụ với đơn hàng | Khi thất bại |
|---|---|---|
| Đầy đủ | Tổng số order theo tenant, theo ngày, theo trạng thái so với manifest/sổ đối soát | Dừng publish; truy lại backup và recovery point |
| Không trùng | Duy nhất (tenantId, orderId); duy nhất eventId của outbox | Xác minh restore/replay gây duplicate hay dữ liệu gốc đã lỗi |
| Nguyên tử | Order đã tạo có outbox event bắt buộc; không có partial transaction | Cần phân loại transaction outcome và bản sửa theo nghiệp vụ |
| Quan hệ | Customer tồn tại, foreign reference hợp lệ theo mô hình, quan hệ graph không mồ côi | Phục hồi nguồn phụ thuộc hoặc đánh dấu dữ liệu cần sửa |
| Thời gian/phiên bản | Version, updatedAt, state transition hợp lệ; không nhảy lùi trạng thái | Đối chiếu event/audit để chọn phiên bản đúng |
| Xóa và riêng tư | Tất cả delete/erasure đã xác nhận vẫn được áp dụng; ACL tenant được giữ | Chặn đọc; áp lại deletion/suppression từ nguồn có thẩm quyền |
| Khả năng phục vụ | Health, replica quorum, truy vấn theo access pattern chính, latency trong ngưỡng | Không bắt đầu consumer/backfill khi nguồn chưa ổn định |

Đối soát **có thể dùng hash chuẩn hóa** theo mỗi partition/tenant hoặc tập ID: băm các trường nghiệp vụ sau khi thống nhất thứ tự, định dạng thời gian/decimal, cách biểu diễn null và schema version. Hash các JSON byte thô từ hai driver khác nhau có thể khác dù giá trị tương đương; không lộ PII qua log/hash không được bảo vệ.

Các chỉ tiêu kiểm chứng phải gắn nguồn bằng chứng: backup manifest, audit, ledger, external provider, CDC log hoặc phép tính từ nguồn. Nếu chỉ tính aggregate từ chính bản dữ liệu mới phục hồi rồi so lại với bản ấy, đó là kiểm tra tự nhất quán nội bộ chứ chưa chứng minh RPO hay dữ liệu gốc không bị mất.

## 8. Tái tạo từ snapshot và phát lại thay đổi: chặn khoảng trống dữ liệu

Giả sử database đã được khôi phục tới một trạng thái ổn định **S0** và có thể tiếp tục nhận đơn hàng. Việc quét 20 triệu document vào Redis/Cassandra có thể mất vài giờ. Trong thời gian ấy người dùng vẫn thay đổi trạng thái đơn hàng. Một bản sao đọc chỉ được tạo từ dữ liệu quét ban đầu sẽ **lỗi thời ngay khi rebuild đang chạy**.

Giải pháp thông dụng gồm hai đường:

- **Backfill/snapshot:** đọc đầy đủ trạng thái có thẩm quyền tại một điểm nhất quán và dựng thế hệ projection mới.
- **Change stream/outbox replay:** áp dụng các thay đổi xảy ra sau điểm đó, theo đúng phạm vi thứ tự, khóa nghiệp vụ và quy tắc phiên bản.

Không được mở source cursor xong mới bắt đầu lưu sự kiện mà không có một **ranh giới chung**; thay đổi diễn ra giữa hai thao tác có thể mất vĩnh viễn. Với một CDC pipeline, phải bảo đảm log được giữ **từ trước hoặc tại watermark của snapshot**, và có cách xác định bản ghi nào đã có trong snapshot để replay không bỏ sót.

### 8.1. Chuỗi thời gian an toàn

~~~mermaid
sequenceDiagram
    participant A as Source of truth
    participant L as Durable change log
    participant B as Java backfill worker
    participant P as Projection generation G42
    participant R as Reader
    Note over A,L: Xác lập snapshot S0 tại watermark W0
    A-->>L: Ghi sự kiện sau W0, giữ log
    B->>A: Quét snapshot S0 theo page/partition
    B->>P: Upsert snapshot theo business key/version
    L-->>B: Replay event sau W0, có thể chồng lấp
    B->>P: Apply-if-newer, delete/tombstone, idempotent
    Note over B,P: Chờ checkpoint trên mọi partition bắt kịp barrier W1
    B->>P: Đối soát nguồn và projection, kiểm tra ACL/xóa
    B->>R: Chuyển tuyến đọc sang G42 khi đạt acceptance
    R->>P: Đọc thế hệ đã công bố
~~~

Ví dụ luồng đúng:

1. Xác định **W0** là vị trí log ứng với snapshot được khôi phục, hoặc một barrier có thể chứng minh không bỏ lỡ thay đổi. Bật retention để log không bị xóa trong thời gian rebuild.
2. Tạo target generation **G42** rỗng và đủ schema/constraints, tách biệt G41 đang phục vụ.
3. Backfill trạng thái S0 theo partition hoặc keyset, mỗi record có **businessId**, **version** và trạng thái xóa/hết hạn phù hợp.
4. Replay **mọi sự kiện hợp lệ** từ ranh giới W0, cho phép overlap ở vùng bắt đầu. Mỗi sink phải áp dụng idempotent; sự kiện cũ không được ghi đè record version mới.
5. Khi backfill hoàn thành, chốt **W1** cho từng partition, chờ sink xác nhận đã xử lý mọi event đến W1. Nếu log đang tăng liên tục, có thể dùng cửa sổ chặn ghi rất ngắn hoặc một **barrier event** để cắt tuyến đọc một cách rõ ràng.
6. Đối soát G42 với nguồn và log, sau đó công bố G42. Các event mới tiếp tục cập nhật G42 qua consumer production.

**Nếu đang khôi phục để loại bỏ dữ liệu bị ghi sai**, không tự động replay tất cả sự kiện sau W0. Một số sự kiện trong khoảng lỗi có thể mang chính thao tác đã làm hỏng nguồn. Cần quyết định **tập sự kiện được phép áp dụng** theo căn cứ nghiệp vụ/audit, rồi ghi nhận các event bị loại, được sửa hoặc cần xử lý thủ công. Sự kiện kỹ thuật có thể được giao thành công nhưng không có nghĩa nghiệp vụ của nó vẫn hợp lệ sau khôi phục.

### 8.2. Vì sao snapshot và CDC không dễ ghép chỉ bằng timestamp?

Một transaction có thể bắt đầu lúc 09:59:59 nhưng commit lúc 10:00:03. Nếu snapshot tại 10:00:00 và consumer chỉ lấy event có timestamp lớn hơn 10:00:00 do producer gắn từ lúc bắt đầu, transaction ấy có thể bị bỏ sót. Bên cạnh đó các service có clock skew, sự kiện có thể được publish sau transaction, event retry có thể đến trễ.

**Thứ tự đáng tin** thường được xác định bằng:

- MongoDB change stream token/cluster time trong phạm vi stream và topology phù hợp;
- outbox sequence hoặc version theo aggregate kèm transaction commit boundary;
- vị trí trong một log bền vững, ví dụ offset trên mỗi Kafka partition;
- bookmark/commit reference hoặc cơ chế changelog được nguồn đảm bảo theo tài liệu của engine.

Một change stream resume token **không phải định danh vĩnh viễn và không tự bảo đảm còn sử dụng được sau khi restore lại MongoDB**. Tính hợp lệ phụ thuộc lịch sử oplog, topology, resume history và cách restore. Nếu thực hiện PITR hoặc dựng lại cụm, hãy xác minh token có còn tương ứng với log nguồn hay không; nếu không, cần log thay đổi được lưu bền vững bên ngoài, một cơ chế reconciliation đủ mạnh hoặc resnapshot có rào chắn. Không lấy token của cụm đã bị thay thế rồi mặc định resume trên cụm mới.

### 8.3. Thứ tự theo aggregate khác với thứ tự toàn hệ thống

Một orderId thuộc một aggregate. Nếu luồng thay đổi cho cùng orderId được định tuyến nhất quán về một partition, có thể xử lý tuần tự theo partition và kiểm tra version tăng dần. Tuy nhiên **version 14 của order A không phải mới hơn version 13 của order B** theo nghĩa toàn hệ thống. Không dùng một biến globalVersion cho tất cả order trừ khi nguồn thật sự cung cấp tổng thứ tự toàn cục.

Nếu có event version 17 rồi mới nhận event 16 do retry/rebalance:

~~~text
Nguồn: Order O-1, version 17, status PAID
Event đến G42: 15 (CREATED), 17 (PAID), 16 (CONFIRMED)
Kết quả mong muốn: version 17, PAID
Kết quả sai: version 16, CONFIRMED
~~~

**Full-state event** có thể bị bỏ qua khi version thấp hơn trạng thái đích. **Delta event** (ví dụ tăng balance thêm 10) không thể đơn giản bỏ qua một version bị thiếu rồi áp version sau; phải đợi, phát lại hoặc đối soát trạng thái đầy đủ. Lựa chọn xử lý gap tùy tính chất event. Với tiền và tồn kho, cần thêm sổ cái hoặc nguồn có thẩm quyền thay vì chỉ dựa vào số phiên bản của cache.

### 8.4. Xử lý xóa trong thời gian dựng lại

Giả sử snapshot S0 có customer C1 nhưng sau đó xảy ra event DELETE version 25. Worker backfill chậm có thể ghi bản customer từ snapshot sau khi consumer đã xử lý DELETE. Nếu sink thực hiện upsert vô điều kiện, **bản ghi đã xóa sẽ xuất hiện trở lại**.

Áp dụng cả hai:

1. **Version guard:** thao tác có version thấp hơn version đã xử lý không thay đổi projection; DELETE cũng mang version.
2. **Tombstone hoặc deletion ledger đủ bền:** lưu vết C1 đã bị xóa ở version 25 trong khoảng lâu hơn mọi nguồn sự kiện cũ có thể replay. Không làm mất tombstone trước khi chắc chắn các worker/snapshot cũ không còn cơ hội ghi lại.

Với yêu cầu xóa cá nhân, **ưu tiên tuân thủ chính sách xóa**: bản backup có thể chứa dữ liệu cũ, nhưng trước khi công bố bản restore cần áp dụng deletion suppression và kiểm chứng không còn dữ liệu bị yêu cầu xóa trong bất kỳ bản projection phục vụ đọc nào. Việc giữ bằng chứng tối thiểu về deletion phải tuân theo chính sách bảo vệ dữ liệu của sản phẩm; không biến tombstone thành một bản sao PII đầy đủ mới.

## 9. Hợp đồng dữ liệu cho một projection có thể xây lại

Để bài toán khôi phục giải được về mặt kỹ thuật, mỗi record và event nên có định danh ổn định cùng version có ý nghĩa.

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| tenantId | Ngăn trộn dữ liệu nhiều tenant | shop-01 |
| businessId | Định danh ổn định, là khóa upsert/delete | order-42 |
| aggregateVersion | Thứ tự tăng theo từng aggregate | 17 |
| eventId | Khóa dedup cho lần phát event | evt-8c12 |
| schemaVersion | Quy tắc diễn giải payload | 3 |
| occurredAt / committedAt | Thời gian cho điều tra; không thay thế thứ tự commit | 2026-11-28T10:02:00Z |
| operation | UPSERT, DELETE hoặc kiểu nghiệp vụ rõ ràng | OrderPaid |
| sourcePointer | Tham chiếu nguồn/log phục vụ kiểm tra | partition 2 / offset 1902 |
| generation | Thế hệ materialized view đang dựng | G42 |

Hãy coi **aggregateVersion** là điều kiện trên một khóa nghiệp vụ. Nếu mã nguồn tạo version bằng đồng hồ của nhiều JVM mà không có cơ chế xác nhận thứ tự, đó chưa phải version đáng tin. Với MongoDB, có thể cập nhật record và ghi outbox trong cùng một transaction; với nguồn khác dùng cơ chế ghi có điều kiện/atomic trong phạm vi hỗ trợ.

### 9.1. Ví dụ nguồn đơn hàng và các bản dẫn xuất

~~~json
{
  "_id": {"$oid": "6560e3d3d1a37a392cb01324"},
  "orderId": "order-42",
  "tenantId": "shop-01",
  "customerId": "customer-7",
  "status": "PAID",
  "totalCents": 125000,
  "version": 17,
  "updatedAt": "2026-11-28T10:02:00Z",
  "deleted": false
}
~~~

Các bản dẫn xuất có thể là:

- Redis hash **cache:G42:shop-01:order-42** chứa status, totalCents, version và dấu xóa.
- Cassandra bảng **orders_by_customer_v42**, partition theo tenant/customer để truy vấn lịch sử nhanh.
- Neo4j node **OrderProjection** và cạnh **PLACED_BY** nối tới customer tương ứng.
- Search index **orders_v42** với mapping theo phiên bản, document ID hợp nhất từ tenantId/orderId.
- MongoDB secondary indexes trên collection gốc: theo tenantId/orderId, customerId/createdAt để phục vụ truy vấn nguồn.

Cần thiết kế nguồn đúng trước khi bàn đến cache: nếu trạng thái PAID trong MongoDB chỉ là một phần của giao dịch thanh toán còn ledger bên ngoài chưa khớp, phép rebuild chính xác theo MongoDB vẫn có thể tái hiện **một trạng thái nghiệp vụ chưa được đối soát**.

### 9.2. Snapshot field đầy đủ hay sparse event?

Đối với việc tạo lại từ đầu, snapshot cần đủ các field để dựng tất cả projection bắt buộc, hoặc phải cho phép truy vấn về nguồn trong lúc dựng. Event kiểu "status changed" không chứa customerId/totalCents có thể đủ để cập nhật cache hiện tại nhưng **không đủ tái tạo toàn bộ projection** nếu snapshot thiếu dữ liệu gốc.

Có ba lựa chọn rõ ràng:

1. Từ nguồn chứa **full state**, chạy full backfill rồi dùng delta event cho catch-up.
2. Dùng **event sourcing log** có lịch sử đầy đủ và event schema evolution để dựng trạng thái từ đầu; log phải còn đầy đủ từ inception hoặc từ một snapshot hợp lệ.
3. Dùng snapshot có watermark cùng một đoạn log **đủ liên tục** từ watermark đó trở đi.

Không trộn các lựa chọn tùy hứng. Nếu thiếu log từ W0 đến W1 và source vẫn liên tục thay đổi, không thể tuyên bố projection chính xác chỉ vì một lần quét + vài event gần nhất.

## 10. Java backfill: đọc giới hạn bộ nhớ, checkpoint sau ACK

Ví dụ sau minh họa cách đọc từng page từ **MongoDB nguồn đã được khôi phục và ổn định**, rồi cập nhật projection bằng một sink có khả năng **applyIfNewer**. Mã tập trung vào vòng quét và điểm checkpoint, không gắn chặt vào SDK của một sink; các interface ProjectionSink và CheckpointStore là adapter ứng dụng phải triển khai.

### 10.1. Bản backfill cho nguồn ổn định

~~~java
import com.mongodb.client.FindIterable;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.types.ObjectId;

import java.util.Objects;

record OrderView(
        String tenantId,
        String orderId,
        String customerId,
        String status,
        long version,
        boolean deleted) {}

interface ProjectionSink {
    // Chỉ return khi target đã xác nhận upsert/delete idempotent.
    void applyIfNewer(String generation, OrderView view);
}

interface CheckpointStore {
    ObjectId lastCompletedId(String generation);
    // Phải là lưu bền vững, chỉ gọi sau ACK của tất cả sink bắt buộc.
    void saveCompletedId(String generation, ObjectId id);
}

final class MongoOrderBackfill {
    private static final int PAGE_SIZE = 500;

    private final MongoCollection<Document> source;
    private final ProjectionSink sink;
    private final CheckpointStore checkpoints;

    MongoOrderBackfill(MongoCollection<Document> source,
                       ProjectionSink sink,
                       CheckpointStore checkpoints) {
        this.source = Objects.requireNonNull(source);
        this.sink = Objects.requireNonNull(sink);
        this.checkpoints = Objects.requireNonNull(checkpoints);
    }

    void rebuild(String generation) {
        ObjectId lastId = checkpoints.lastCompletedId(generation);

        while (true) {
            var filter = lastId == null
                    ? new Document()
                    : Filters.gt("_id", lastId);

            FindIterable<Document> page = source.find(filter)
                    .sort(Sorts.ascending("_id"))
                    .limit(PAGE_SIZE)
                    .batchSize(PAGE_SIZE);

            int processed = 0;
            try (MongoCursor<Document> cursor = page.iterator()) {
                while (cursor.hasNext()) {
                    Document doc = cursor.next();
                    ObjectId currentId = doc.getObjectId("_id");
                    OrderView view = new OrderView(
                            doc.getString("tenantId"),
                            doc.getString("orderId"),
                            doc.getString("customerId"),
                            doc.getString("status"),
                            doc.getLong("version"),
                            Boolean.TRUE.equals(doc.getBoolean("deleted")));

                    sink.applyIfNewer(generation, view);
                    checkpoints.saveCompletedId(generation, currentId);
                    lastId = currentId;
                    processed++;
                }
            }
            if (processed == 0) {
                return;
            }
        }
    }
}
~~~

**Tiền điều kiện bắt buộc của ví dụ:**

- Collection sử dụng **ObjectId** cho _id, các field version tồn tại dưới kiểu long và dữ liệu không đổi trong lúc quét; nếu _id là UUID/String, sửa mã tương ứng. Nguồn cần là trạng thái vừa restore đã được cô lập hoặc một snapshot nhất quán thích hợp.
- Checkpoint lưu **sau khi** sink ACK. Nếu tiến trình chết giữa apply và save checkpoint, record được gửi lại và sink **phải idempotent**. Nếu checkpoint lưu trước ACK, crash có thể làm mất record vĩnh viễn.
- Nếu sink ghi vào Redis, Cassandra và Neo4j, chỉ checkpoint tiến độ **của từng target** khi target đó thực sự ACK, hoặc giữ một manifest điều phối phản ánh chính xác các target. Một checkpoint chung trước khi mọi target hoàn tất sẽ gây mất cập nhật ở target chậm.
- Không quét collection đang thay đổi vô hạn bằng điều kiện _id > lastId rồi mặc định đó là snapshot toàn cục. Những update/delete của document có _id thấp hơn cursor có thể không được nhìn thấy; phải dựa vào **CDC từ trước W0** và version guard để xử lý.
- Nếu muốn tối ưu throughput, có thể checkpoint theo page thay vì từng record, với điều kiện ACK toàn page và replay idempotent. Có thể phân vùng quét theo tenant hoặc dải _id nhưng không để các worker chia nhau dải bị overlap/khuyết.

Code trên minh họa **đường backfill**, không tự thực hiện PITR, tạo snapshot, khởi chạy CDC, điều phối cutover hay xác minh chính sách xóa. Những bước này thuộc quy trình ở các phần tiếp theo.

### 10.2. Lập ngân sách bộ nhớ và tốc độ

Giả sử mỗi document sau deserialize trung bình 3 KiB, một page 500 record chiếm tối thiểu xấp xỉ 1,5 MiB cho payload. Bộ nhớ thực tế lớn hơn do Document, String, buffer mạng, cấu trúc phía sink và collector; phải **đo heap/RSS thực tế** thay vì lấy phép nhân này làm giới hạn cứng.

Trong vòng đọc/ghi, kiểm soát:

- Page size, batch write size, số transaction/session mở đồng thời.
- Tổng byte của payload chưa ACK, queue của listener/consumer và thời gian retry.
- Throughput giới hạn theo nguồn, để không làm tăng p99 của API phục vụ người dùng.
- Backpressure: khi sink chậm, giảm nhịp đọc; không giữ toàn bộ kết quả hoặc gom mọi Future vào một danh sách vô hạn.
- Checkpoint của một partition tiến khi **tất cả write đã được xác nhận**, không chỉ khi message vừa được đưa vào queue cục bộ.

Một worker đủ nhỏ, có thể restart và ghi tiến độ có ý nghĩa thường đáng tin hơn một job chạy rất nhanh nhưng mỗi lần lỗi phải làm lại từ đầu.

## 11. Redis: cache generation, phiên bản và tombstone

Đối với Redis là cache, lựa chọn an toàn là tạo namespace thế hệ mới **G42**, để client vẫn đọc generation đang có (nếu chưa bị thu hồi do sai dữ liệu), rồi chuyển pointer sau khi G42 được đối soát. Nếu cache cũ chứa thông tin sai hoặc nhạy cảm, có thể tạm chuyển đọc về source/disable cache trong thời gian xử lý.

### 11.1. Không để sự kiện cũ ghi đè trạng thái mới

Một Redis Lua script cho một hash có thể kiểm tra version và cập nhật trạng thái atomically trên **một key**:

~~~lua
-- KEYS[1]: key đã namespace theo generation và tenant
-- ARGV[1]: aggregateVersion >= 0
-- ARGV[2]: status mới (không dùng khi isDelete = 1)
-- ARGV[3]: "1" nếu DELETE, ngược lại "0"
local key = KEYS[1]
local incoming = tonumber(ARGV[1])
if not incoming then
  return redis.error_reply("INVALID_VERSION")
end

local previous = tonumber(redis.call("HGET", key, "version") or "-1")
if incoming <= previous then
  return 0
end

redis.call("HSET", key, "version", incoming)
if ARGV[3] == "1" then
  redis.call("HDEL", key, "status")
  redis.call("HSET", key, "deleted", "1")
else
  redis.call("HSET", key, "status", ARGV[2], "deleted", "0")
end
return 1
~~~

Ví dụ:

~~~text
cache:G42:shop-01:order-42
  version = 17
  status  = PAID
  deleted = 0

event version 16 -> trả 0, giữ PAID
event version 18 DELETE -> version=18, deleted=1, xóa status
event version 17 UPSERT -> trả 0, giữ tombstone version=18
~~~

Trong Redis Cluster, script trên truy cập một key và không cần transaction nhiều slot; nếu bổ sung khóa version/ledger riêng, phải bảo đảm các key được dùng cùng script nằm **cùng hash slot** hoặc chuyển sang thiết kế khác. Lua bảo đảm tính nguyên tử của thao tác trên Redis trong phạm vi được hỗ trợ, **không** tự cung cấp durability xuyên lần restart hoặc bảo đảm không mất acknowledged writes trong failover bất đồng bộ.

**Cảnh báo quan trọng:** nếu đặt TTL làm hết hạn cả hash chứa version, event cũ sau khi key hết hạn có thể xuất hiện và tạo lại dữ liệu sai. Vì vậy:

1. Khi build generation chưa công bố, có thể giữ version/tombstone đến hết khoảng replay và validation.
2. Nếu phải dùng TTL trên cache value, giữ **version guard/deletion ledger** đủ dài trong một kho bền vững khác hoặc phát hành epoch/generation mới để cô lập toàn bộ event cũ.
3. TTL của bản dẫn xuất phải xuất phát từ **business expiresAt** hoặc chính sách cache có căn cứ, không vô tình reset toàn bộ thời gian sống của dữ liệu khi chạy lại backfill.
4. Khi đọc cache, bản ghi deleted=1 phải được xử lý như **không tồn tại**, dù hash vẫn lưu metadata để chặn resurrection.

### 11.2. Khôi phục TTL theo thời điểm thực

Giả sử session có expiresAt=10:30 UTC, nguồn snapshot ở 10:00 UTC và hệ thống đang rebuild lúc 11:00 UTC. Nếu nạp cache với TTL cố định 30 phút, session đã hết hạn sẽ sống lại thêm nửa giờ.

Tính:

~~~text
remainingTtl = max(0, expiresAt - currentTime)
if remainingTtl == 0:
    không đưa session còn hiệu lực vào cache
else:
    nạp với TTL dựa trên remainingTtl
~~~

Tuy nhiên **không đồng nhất cache TTL với vòng đời nghiệp vụ**: có thể cache trạng thái đơn hàng 5 phút dù đơn hàng tồn tại nhiều năm. Cần tách rõ **business expiry** (được khẳng định ở nguồn) với **cache eviction TTL** (quyết định hiệu năng). Một TTL index MongoDB hoặc TTL của Cassandra cũng có chi tiết xử lý riêng, không phải lúc nào record sẽ biến mất chính xác vào mili giây expiresAt.

### 11.3. Không warm toàn bộ Redis bằng mọi giá

Cache được thiết kế để chấp nhận miss. Nạp trước toàn bộ kho có thể làm lãng phí hàng trăm GiB RAM, đánh sập nguồn hoặc tạo eviction storm sau khi cutover. Thường nên:

- Bật cache-aside an toàn: miss đọc trực tiếp từ nguồn đã được kiểm chứng, rồi nạp lại có version.
- Prewarm các key có độ nóng cao với rate limit, priority và ngưỡng RAM.
- Không đặt tất cả key cùng TTL, gây **cache stampede** theo một thời điểm.
- Theo dõi hit ratio, miss p99, eviction, memory, replication lag; cho phép giảm tốc warm khi nguồn quá tải.
- Giữ cache namespace cũ trong thời gian rollback có kiểm soát nếu nó đủ sạch và chính sách xóa cho phép.

Nếu sử dụng Redis Streams làm log nguồn, không được thay thế thao tác phục hồi event stream bằng cache-aside. Chính sách retention, consumer group, pending entries, acknowledgment và idempotency phải được khôi phục/đối soát như đối với một thành phần có thẩm quyền.

## 12. Cassandra: dựng bảng theo truy vấn từ nguồn, xử lý thứ tự ghi

Mô hình NoSQL thường phi chuẩn hóa dữ liệu để phục vụ một kiểu truy vấn. Ví dụ bảng Cassandra **orders_by_customer** được duy trì từ nguồn đơn hàng nhằm truy vấn lịch sử của mỗi khách hàng theo ngày.

### 12.1. Thiết kế bảng phục hồi

~~~sql
CREATE TABLE orders_by_customer_v42 (
    tenant_id text,
    customer_id text,
    day_bucket date,
    order_id text,
    status text,
    total_cents bigint,
    aggregate_version bigint,
    PRIMARY KEY ((tenant_id, customer_id, day_bucket), order_id)
);
~~~

Thiết kế minh họa: mỗi customer/day_bucket là một partition; sản phẩm thật phải tính số đơn/partition, kích thước dữ liệu, cách truy vấn theo ngày, phân trang và phân bố tải. Không chọn partition key ngẫu nhiên chỉ để dữ liệu phân tán đều nếu ứng dụng cần truy vấn theo tenant/customer.

Một write dựng lại từ nguồn:

~~~sql
INSERT INTO orders_by_customer_v42 (
  tenant_id, customer_id, day_bucket,
  order_id, status, total_cents, aggregate_version
) VALUES (?, ?, ?, ?, ?, ?, ?);
~~~

Lệnh này **không tự chặn** event version thấp hơn ghi đè version cao hơn. Cassandra áp dụng timestamp ở mức cell và không tự hiểu rằng aggregate_version là một ràng buộc causal. Vì vậy cần phân công consumer tuần tự theo aggregate hoặc dùng kiểm tra điều kiện phù hợp, cùng một chiến lược nhất quán cho backfill và replay.

### 12.2. Tránh xung đột do write timestamp

Một lỗi nguy hiểm:

1. Backfill đọc source version 10 vào Cassandra hôm nay, mutation nhận timestamp lớn do đồng hồ ghi.
2. CDC version 11 được phát lại từ log cũ với write timestamp ghi theo **thời điểm sự kiện**, nhỏ hơn mutation backfill.
3. Cassandra có thể giữ giá trị version 10 do timestamp cao hơn, dù version nghiệp vụ 11 mới hơn.

Không được xem **aggregateVersion** được lưu như một cột là cơ chế bảo vệ tự động. Cần chọn một phương án cụ thể:

- Điều phối mọi update của cùng khóa qua một writer/partition có thứ tự và dùng quy tắc timestamp nhất quán;
- Áp version có tính đơn điệu vào timestamp ghi **khi giới hạn biểu diễn và mapping bảo đảm an toàn**, đồng thời xử lý cùng version, delete và TTL đúng cách;
- Dùng LWT/CAS có điều kiện phù hợp đối với thao tác tranh chấp, chấp nhận chi phí; hoặc
- Dựng bảng mới khi nguồn đã tạm dừng ghi, sau đó chỉ mở consumer khi backfill hoàn tất với cơ chế giữ log và replay không chồng lấp.

**LWT không cung cấp transaction ACID nhiều partition tổng quát**, và một logged batch không thay thế cơ chế đồng bộ phiên bản giữa nhiều writer. Các thao tác xóa trong Cassandra tạo tombstone; trộn dữ liệu backup hoặc write timestamp cũ với replica đã compact có thể dẫn đến phục sinh dữ liệu nếu không tuân thủ chiến lược restore/repair.

### 12.3. Bảo đảm throughput và độ nhất quán

Với Java Cassandra Driver, dùng prepared statements, paging/AsyncResultSet hợp lý, local datacenter chính xác, giới hạn số request outstanding và các consistency level được định nghĩa rõ. Không đọc toàn bộ một bảng lớn từ Cassandra chỉ bằng **SELECT * không có giới hạn**; với nguồn lớn cần thiết kế scan theo token range/partition, giới hạn tốc độ, checkpoint và các tác động compaction.

Nếu bảng Cassandra chỉ là projection, hãy dựng bảng **_v42** riêng thay vì sửa trực tiếp bảng v41 đang phục vụ đọc. Sau nghiệm thu, chuyển các truy vấn Java sang thế hệ mới bằng cấu hình có kiểm soát hoặc một lớp repository routing. Cassandra không có thao tác alias swap tương đương search engine; việc thay tên bảng/đổi route cần được thiết kế ở tầng ứng dụng.

## 13. Neo4j: dựng lại node và relationship theo khóa nghiệp vụ

Khi graph là một projection, quá trình rebuild cần quan tâm không chỉ số node, mà cả tính đúng của quan hệ: đúng tenant, đúng loại cạnh, không có cạnh mồ côi về mặt nghiệp vụ, không có quyền truy cập đã bị thu hồi và không tạo nhiều cạnh do replay.

### 13.1. Chuẩn bị constraints trước khi nạp

Với Neo4j 5.x, một ví dụ schema cho graph projection mới:

~~~cypher
CREATE CONSTRAINT order_projection_unique_v42 IF NOT EXISTS
FOR (o:OrderProjectionV42)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;

CREATE CONSTRAINT customer_projection_unique_v42 IF NOT EXISTS
FOR (c:CustomerProjectionV42)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;
~~~

Tên label có thể gắn version hoặc đặt trong database tách biệt tùy chính sách. **Không bắt buộc** dùng label theo version cho mọi hệ; mục tiêu là các bản rebuild không xâm lấn graph đang phục vụ.

Ví dụ upsert một order và nối tới customer:

~~~cypher
MERGE (o:OrderProjectionV42 {
  tenantId: $tenantId,
  orderId: $orderId
})
ON CREATE SET o.version = -1
WITH o
WHERE o.version < $version
SET o.version = $version,
    o.status = $status,
    o.deleted = false
WITH o
MERGE (c:CustomerProjectionV42 {
  tenantId: $tenantId,
  customerId: $customerId
})
MERGE (o)-[:PLACED_BY]->(c);
~~~

Điều kiện **o.version < $version** ngăn ghi chồng phiên bản trong tình huống **một writer theo aggregate** hoặc đã có cơ chế tuần tự hóa thích hợp. **Không suy ra rằng câu Cypher này tự cung cấp compare-and-set tuyệt đối khi nhiều writer cạnh tranh**: cần xác định transaction isolation, tranh chấp lock, retry và cách điều phối writers. Nếu các event có thể đến đồng thời từ nhiều nguồn, cần phép đồng bộ chắc chắn hơn (ví dụ single ordered worker per key hoặc ràng buộc cập nhật có kiểm soát).

Xử lý DELETE có thể giữ node mỏng **(tenantId, orderId, version, deleted=true)** để chặn sự kiện cũ, đồng thời gỡ các cạnh projection theo cùng transaction. Chỉ thực hiện hard delete và loại bỏ tombstone khi toàn bộ lịch sử có thể replay đã được xử lý hoặc có deletion ledger độc lập đủ bền.

### 13.2. Gọi từ Neo4j Java Driver

~~~java
try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    session.executeWrite(tx -> {
        tx.run(
            """
            MERGE (o:OrderProjectionV42 {
              tenantId: $tenantId, orderId: $orderId
            })
            ON CREATE SET o.version = -1
            WITH o WHERE o.version < $version
            SET o.version = $version,
                o.status = $status,
                o.deleted = false
            """,
            Values.parameters(
                "tenantId", view.tenantId(),
                "orderId", view.orderId(),
                "version", view.version(),
                "status", view.status()))
            .consume();
        return null;
    });
}
~~~

Mã minh họa giả định **driver** là org.neo4j.driver.Driver, **view** là OrderView; cần các import cho Session, SessionConfig, Values. Transaction function **executeWrite** có thể được driver retry theo chính sách khi gặp transient failure; vì vậy callback chỉ chứa các thao tác idempotent trong Neo4j. Các tác dụng phụ như publish event hoặc gọi payment API không được đặt trực tiếp vào callback có thể được thực thi nhiều lần.

Khi phục hồi một Neo4j cluster có routing, các Java session đọc/ghi cần đúng URI và metadata routing; dùng bookmark khi ứng dụng yêu cầu causal read-after-write. Khi graph là projection, backfill lớn nên điều tiết số transaction và batch thay vì một transaction duy nhất khóa quá nhiều node.

### 13.3. Đối soát graph đúng quan hệ

Một phép kiểm tra chỉ đếm node không phát hiện trường hợp customer của tenant A bị nối nhầm với order của tenant B. Cần kiểm tra:

- Tổng số order node theo tenant và theo trạng thái, đối chiếu nguồn.
- Số quan hệ PLACED_BY trên mỗi order; có nằm trong cardinality dự kiến hay không.
- Các cạnh có trỏ tới customer cùng tenant và đúng business key không.
- Các quan hệ ACL/quyền đã bị thu hồi trước recovery point có vô tình tái hiện không.
- Hệ thống có thỏa các bất biến graph theo domain (không có cycle bị cấm, không có quan hệ sản phẩm không tồn tại, v.v.) không.

Trong một số mô hình, Neo4j không thể dựng đầy đủ quan hệ chỉ từ order document. Nếu source thiếu dữ liệu relationship, cần xác định event log/nguồn bổ sung trước khi chọn graph làm bản dẫn xuất có thể tái tạo.

## 14. Search index, vector index và chỉ mục nội bộ

Nội dung trong search index thường có thể tái tạo, nhưng để cho kết quả tương đương phải giữ **không chỉ document** mà cả định nghĩa phép biến đổi.

### 14.1. Manifest của index phải có version

Một search index phục hồi đúng cần biết:

| Cấu phần | Vì sao phải giữ |
|---|---|
| Mapping/schema | Kiểu dữ liệu, nested object, keyword/text, range và bộ lọc |
| Analyzer/tokenizer | Quy tắc tách từ, normalizer, stop words, stemming |
| Index template và pipeline | Transform, ingest processor, canonical field |
| Document ID | Định danh ổn định để upsert/delete không tạo trùng |
| Access-filter fields | Tenant, ACL, visibility; thiếu có thể gây lộ dữ liệu |
| Source version / external version | Chặn overwrite bởi event cũ |
| Embedding model version | Vectors từ hai model khác nhau có thể không so sánh tương thích |
| Alias/routing và shard settings | Cách client Java đến đúng index; tài nguyên rebuild |

Nếu dùng Elasticsearch/OpenSearch, một quy trình phổ biến là tạo index **orders_v42**, backfill có bulk rate limit, replay event đến checkpoint chốt, kiểm chứng, rồi **đổi alias** được ứng dụng dùng để đọc. Tính nguyên tử của một thao tác đổi alias trong **cùng search cluster** không đồng nghĩa cutover nguyên tử xuyên Redis, Cassandra, Neo4j và MongoDB. Với nhiều kho, cần một coordinator/feature flag theo generation và thứ tự công bố rõ ràng.

Một phép so sánh cần xác minh cả kết quả **tìm kiếm**:

- Các tài liệu đã xóa hoặc bị thu hồi quyền **không còn xuất hiện**, kể cả trong autocomplete/vectored retrieval.
- Các truy vấn keyword, phrase, filter theo tenant, sort, pagination và facet trả kết quả đúng theo test fixture.
- Analyzer và index mapping phù hợp với ngôn ngữ/sơ đồ dữ liệu sản phẩm.
- Dữ liệu mới sau W0 đã được áp dụng với cùng quy tắc version; không có truy vấn tới index đang build dở.

Với vector index, phải cố định model/tokenization/normalization, chiều vector, tham số ANN và metadata lọc. Khi đổi model embedding, kết quả search có thể khác dù nguồn document như nhau; xem đó là một **migration có đánh giá chất lượng tìm kiếm**, không phải lỗi restore đơn thuần.

### 14.2. MongoDB, Cassandra và Neo4j internal index khác với read model ngoài hệ

MongoDB, Cassandra và Neo4j có cơ chế index riêng được engine duy trì trên dữ liệu cơ sở. Cách khôi phục đúng tùy loại backup và phiên bản. Ví dụ:

- Một physical backup có thể chứa index metadata/data files và khôi phục index cùng cơ sở dữ liệu.
- Một logical export/import có thể yêu cầu chạy lại **createIndex/CREATE INDEX/constraint migration** theo quy định.
- Một tính năng search/vector chuyên biệt có thể dùng dịch vụ index ngoài hoặc metadata index riêng, cần thêm pipeline/tài nguyên rebuild.

**Đừng xóa index gốc hàng loạt chỉ để "làm đúng thứ tự".** Xác minh index nào còn hợp lệ, index nào thiếu hoặc sai mapping rồi lập kế hoạch rebuild với ảnh hưởng CPU/I/O, query latency và dung lượng. Một unique constraint hoặc index phục vụ validation có thể là tiền điều kiện cho import an toàn.

## 15. Checkpoint, retry và hiệu ứng ngoài database

Thành phần thường khó khôi phục nhất là **bộ xử lý đồng bộ hóa**, bởi nó kết nối nhiều hệ thống với semantics khác nhau. Một producer có thể ghi source thành công nhưng publish event thất bại; một consumer có thể ghi projection thành công rồi crash trước khi ACK; một batch write có thể báo timeout dù vài item đã được áp dụng.

### 15.1. Ghi checkpoint ở vị trí nào?

~~~text
Read event e@offset 901
    |
    v
Validate schema, version, tenant, deletion
    |
    v
Apply to projection G42
    |
    +--> ACK thành công và kiểm chứng toàn bộ item
    |        |
    |        v
    |    Persist checkpoint offset 901
    |
    +--> Timeout / unknown outcome
             |
             v
        Read/verify target or retry idempotent
             |
             v
        Only then persist checkpoint
~~~

Nếu **save checkpoint trước projection ACK**, hệ thống có thể mất event khi crash. Nếu **save checkpoint sau ACK**, event có thể lặp lại khi crash trước checkpoint. Vì vậy **at-least-once + idempotency** thường là thiết kế chủ động có thể triển khai trong nhiều kho. "Exactly once" phải nêu rõ phạm vi: một transaction có thể bảo đảm atomic write+offset trong cùng hệ, nhưng không tự có exactly-once xuyên MongoDB, Redis, Cassandra, Neo4j và bên thứ ba.

### 15.2. Retry theo loại lỗi

| Tình huống | Cách xử lý phù hợp |
|---|---|
| Lỗi mạng tạm thời, request idempotent | Backoff có jitter, retry có giới hạn theo deadline |
| Timeout khi ghi projection, outcome không rõ | Đọc đối chiếu bằng business key/version hoặc retry có version guard |
| MongoDB transaction result không rõ | Theo cơ chế retry commit/đối soát của driver và idempotency key |
| Conflict LWT/version | Đọc version hiện tại, bỏ stale update hoặc điều tra gap |
| Event schema không hiểu | Đưa vào hàng lỗi/DLQ có kiểm soát, dừng checkpoint của partition nếu event cần thiết |
| Không đủ quorum/routing unavailable | Báo degraded, chờ cơ chế hồi phục với deadline; không bỏ qua write bắt buộc |
| Sự kiện không tồn tại nguồn sau policy rollback | Cô lập/quarantine, điều tra có được replay hay không |
| Xóa bị từ chối bởi ACL hoặc lỗi quyền | Chặn publish, sửa quyền/đối soát; tránh để dữ liệu đã xóa tiếp tục lộ |

Retry không được phép tự làm tăng hiệu ứng bên ngoài. Nếu callback ghi MongoDB/Neo4j có thể retry, việc gửi email, thu tiền hoặc phát thông báo trong callback có thể chạy nhiều lần. Nên giữ nghiệp vụ có thẩm quyền trong transaction phù hợp và phát hành qua outbox/consumer idempotent, kèm cơ chế đối soát với hệ ngoài.

### 15.3. Poison event và dead-letter queue

Một event bị lỗi schema hoặc thiếu field quan trọng không nên được bỏ qua âm thầm để tăng tiến độ. Cần phân loại:

- **Có thể sửa tự động:** mapper schema version cũ sang mới, field optional có default được kiểm duyệt.
- **Có thể retry:** sự cố mạng/rate limit, khóa tạm thời, chưa tạo dependency node.
- **Không thể xác định an toàn:** payload mâu thuẫn, thiếu nguồn, event sai tenant, delete không có version.

Event loại cuối có thể được đưa vào DLQ cùng metadata kỹ thuật tối thiểu; **checkpoint tiến qua event đó chỉ khi quy trình đã có chính sách chấp nhận mất/quarantine có điều kiện và trạng thái projection không bị công bố sai**. Nếu event cần thiết cho tính đúng đắn, phải dừng partition/generation liên quan và báo lỗi nghiệm thu. Không được biến "DLQ tăng" thành một lỗi chỉ số nhỏ bỏ qua trong báo cáo cutover.

### 15.4. Thay đổi schema trong thời gian khôi phục

Một snapshot từ phiên bản schema 9 có thể được replay bằng service phiên bản 12. Nếu payload version 1 có field total là decimal string, trong khi version 3 dùng totalCents là integer, chỉ parse JSON thành Document rồi ghi sang Redis có thể làm sai số tiền.

Quy trình an toàn:

1. Giữ **mã/schema của các phiên bản đã phát** hoặc migration đã được kiểm thử.
2. Chuyển về một **canonical domain representation** theo chính sách rounding, timezone, null/default và Unicode rõ ràng.
3. Đảm bảo code projection phiên bản G42 có thể đọc tất cả sự kiện từ W0 và dữ liệu source snapshot đã chọn.
4. Kiểm thử chuyển schema bằng tập golden records, đặc biệt đối với money, permission, identity, enum và delete.
5. Ghi **schemaVersion của generation** trong manifest; khi mapping thay đổi đáng kể, tạo generation mới và đối soát lại.

## 16. Cắt tuyến đọc (cutover) mà không công bố dữ liệu nửa vời

Mục tiêu của cutover là chuyển client từ projection cũ **G41** sang bản mới **G42** sau khi chứng minh G42 đủ dữ liệu và đủ mới. Trong giai đoạn này có thể tồn tại những request đang chạy với G41 và những request mới với G42; thiết kế phải xác định hành vi chấp nhận được.

### 16.1. Cổng chuyển đổi bắt buộc

Một gate gợi ý:

~~~text
SOURCE_RESTORED
    -> SOURCE_VALIDATED
    -> PROJECTIONS_CREATED
    -> BACKFILL_COMPLETE
    -> CDC_CATCHUP_COMPLETE
    -> SOURCE_VS_PROJECTIONS_RECONCILED
    -> PRIVACY_AND_ACL_VALIDATED
    -> CANARY_READ_PASSED
    -> CUTOVER_APPROVED
    -> GENERATION_ACTIVE
    -> OBSERVABILITY_STABLE
~~~

Không chuyển từ BACKFILL_COMPLETE thẳng sang GENERATION_ACTIVE. **Backfill đủ dữ liệu tại W0** khác với **bản đã theo kịp nguồn tại W1**. Nếu nguồn đang nhận ghi, phải có watermark/checkpoint và tiêu chí lag.

### 16.2. Cắt tuyến đọc theo use case

| Luồng | Phụ thuộc | Cách công bố gợi ý |
|---|---|---|
| Get order by ID | MongoDB nguồn | Có thể mở sớm sau source validation, kèm guard về quyền và trạng thái |
| Get recent orders | Cassandra read model | Chỉ mở sau khi bảng mới đầy đủ và catch-up; có fallback nguồn nếu thiết kế cho phép |
| Search orders | Search index | Giữ alias/route tạm ngừng hoặc old-index chỉ khi an toàn; đổi alias sau nghiệm thu |
| Recent order status | Redis cache | Cache miss đọc nguồn; bật G42 sau kiểm tra TTL/version và tenant |
| Customer relationship view | Neo4j graph | Chỉ bật sau kiểm chứng node, cạnh và ACL |
| Dashboard tổng hợp từ nhiều kho | Redis + Cassandra + search + graph | Cần chính sách generation phối hợp hoặc ghi rõ phần dữ liệu đang degraded |

Một **read gateway/repository router** có thể đọc generation trong config versioned. Để tránh request tổng hợp lẫn G41/G42, lấy **một generation snapshot ở đầu request** và truyền xuống các repository, hoặc bật chế độ đọc nguồn/hạn chế endpoint trong lúc các kho chưa sẵn sàng. Điều này là trách nhiệm tầng ứng dụng: không có thao tác đổi alias chung, nguyên tử, trên cả Redis, Cassandra, Neo4j và search engine.

### 16.3. Cơ chế chuyển an toàn

1. Cố định các checkpoint/barrier W1 cần đạt của từng log partition và xác nhận event đã ACK tới đó.
2. Kiểm tra số lượng, ID, hash canonical, delete/ACL và kết quả truy vấn mẫu trên generation G42.
3. Chạy **canary read** hoặc shadow compare với một tập request/tenant đã xác định, không ghi kết quả thử vào dữ liệu nghiệp vụ.
4. Ghi cấu hình generation/alias mới bằng một thay đổi có kiểm soát; client Java refresh route theo chiến lược và không cache pointer vô hạn.
5. Giám sát 4xx/5xx, stale read, số lỗi projection, p95/p99, dữ liệu lộ sai tenant và độ trễ event.
6. Khi ổn định, mới cho phép dọn thế hệ cũ theo chính sách retention và xóa dữ liệu.

Nếu nguồn được restore về trước thời điểm của G41, **G41 có thể chứa dữ liệu chưa được chấp thuận hoặc sai nguồn**. Không mặc định tiếp tục sử dụng G41 trong khi rebuild. Đối với sự cố khôi phục dữ liệu gốc, khả năng tắt một số truy vấn hoặc đọc trực tiếp nguồn thường an toàn hơn công bố projection cũ.

### 16.4. Rollback sau cutover

Rollback một pointer G42 → G41 chỉ an toàn nếu G41 vẫn đúng và đã bắt kịp các sự kiện mới. Nếu từ lúc bật G42, G41 không còn được cập nhật, G41 có thể quá cũ và vi phạm dữ liệu xóa/ACL mới. Cần có một trong các phương án:

- Giữ G41 tiếp tục đồng bộ trong thời gian rollback, đồng thời xác minh G41 không chứa dữ liệu đã bị thu hồi; hoặc
- Chuyển API sang đọc trực tiếp từ nguồn/đặt chế độ degraded, rồi rebuild bản khác; hoặc
- Tạm dừng ghi và áp một quy trình catch-up có kiểm chứng trước khi đổi lại.

Rollback projection **không đồng nghĩa rollback nguồn nghiệp vụ**. Nếu nguồn đã nhận giao dịch mới sau recovery point, không được đưa nguồn trở lại snapshot cũ chỉ để sửa một bug của index. Cần phân loại hành động theo ranh giới dữ liệu gốc.

### 16.5. Độ mới tại cutover

Giả sử log partition A đã xử lý đến 10:04 và B chỉ đến 10:01. Việc nói "rebuild xong lúc 10:04" là sai nếu có order thuộc partition B bị thiếu. Ghi các vị trí cụ thể trong manifest:

~~~yaml
generation: G42
backfill_completed: true
required_barrier:
  partition_A: 10200
  partition_B: 20500
acked_checkpoint:
  partition_A: 10204
  partition_B: 20503
pending_required_events: 0
validation:
  source_sample_mismatch: 0
  duplicate_business_keys: 0
  forbidden_deleted_records: 0
cutover_state: READY
~~~

Nếu log nguồn không có cơ chế đảm bảo offset đến đủ tất cả partition, phải xác định một signal hoàn tất khác, ví dụ barrier event có acknowledgement từng partition. Không tự lấy offset lớn nhất của một partition để đại diện cho toàn log.

## 17. Lập ngân sách RTO và công suất rebuild

Việc khôi phục có thể thất bại mục tiêu thời gian dù mọi câu lệnh đều đúng. Nếu phục hồi 12 triệu document và pipeline xử lý hiệu dụng 4.000 document/giây, riêng đường quét lý tưởng đã cần khoảng **3.000 giây, tức 50 phút**, chưa tính truy vấn nguồn, chuyển mạng, retry, ghi nhiều sink, xây index, catch-up, validation và cutover. Khi source/sink dùng chung I/O hoặc cluster vừa phục hồi đang replication, throughput có thể giảm mạnh.

Lập ngân sách thời gian theo từng giai đoạn:

~~~text
T_ready_critical =
    T_detect_and_isolate
  + T_restore_source
  + T_validate_source
  + T_enable_safe_critical_reads

T_ready_all =
    T_detect_and_isolate
  + T_restore_source
  + T_validate_source
  + T_prepare_generations
  + T_backfill_dependent_projections
  + T_catchup_and_reconcile
  + T_cutover
~~~

Nếu các projection không phụ thuộc lẫn nhau và có đủ tài nguyên, thời gian backfill tổng thể có thể gần **max(thời gian từng sink)** hơn là tổng thời gian. Tuy vậy, chạy chúng song song có thể tranh nguồn đọc, mạng và CPU, khiến từng sink chậm hơn. Cần benchmark cùng topology, dữ liệu và giới hạn tải gần thực tế.

### 17.1. Ưu tiên đường phục vụ thiết yếu

Không phải lúc nào search, recommendation và dashboard đều cần trở lại cùng lúc. Chẳng hạn:

| Dịch vụ | Nguồn phục vụ sau restore | Ưu tiên | Điều kiện tối thiểu |
|---|---|---|---|
| Xem đơn hàng theo ID | MongoDB nguồn đã kiểm chứng | Cao | Giao dịch và ACL đúng, latency chấp nhận được |
| Trạng thái đơn hàng | MongoDB nguồn hoặc Redis cache mới | Cao | Không trả stale status đã bị hủy/sửa |
| Danh sách đơn theo khách hàng | Cassandra read model mới hoặc truy vấn nguồn có giới hạn | Trung bình | Phân trang đúng, catch-up và đối soát hoàn tất |
| Search toàn văn | Search index thế hệ mới | Trung bình | Đủ mapping, ACL và delete, index hoàn chỉnh |
| Đồ thị gợi ý | Neo4j projection mới | Thấp hoặc tùy nghiệp vụ | Quan hệ đúng, không lộ liên kết đã bị thu hồi |
| Dashboard thống kê | Projection tổng hợp hoặc tính lại từ nguồn | Tùy SLO | Có nhãn độ mới và mức dữ liệu bao phủ |

Các mức ưu tiên chỉ là ví dụ; hệ thống phát hiện gian lận có thể cần graph trở lại trước khi chấp nhận thanh toán. Điều quan trọng là **tách mốc khôi phục khả năng phục vụ tối thiểu khỏi mốc khôi phục đầy đủ mọi bản dẫn xuất**.

### 17.2. Tối ưu có điều kiện

- **Phân vùng công việc** theo tenant, ngày, khoảng khóa hoặc token range; phân công worker có checkpoint riêng và giới hạn độ song song.
- **Batching** nhiều upsert vào Redis/Cassandra/search/Neo4j khi SDK và semantics phù hợp, nhưng phải đọc kết quả từng item của bulk nếu API có partial failure.
- **Projection chuyên biệt:** chỉ đọc những field cần cho phép dựng, tránh kéo blob lớn hoặc field nhạy cảm không dùng.
- **Thứ tự dựng index:** nếu cho phép, cân nhắc bulk load rồi build index lớn; ngược lại phải giữ constraint quan trọng trong suốt quá trình load. Quyết định theo engine, phiên bản và thử nghiệm I/O.
- **Đặt rate limit theo SLO nguồn:** source vừa restore có thể đang phục hồi replica, warm filesystem cache hoặc làm repair; backfill không được phá vỡ dịch vụ thiết yếu.
- **Dùng incremental rebuild** nếu có đủ baseline và log liên tục; không dùng incremental khi chưa thể chứng minh không có gap.
- **Lưu manifest và checkpoint bền vững** để chạy tiếp từ điểm đã ACK khi job bị restart; tránh phải quét lại toàn bộ.

Không rút ngắn công đoạn kiểm chứng nguồn hoặc kiểm tra deletion chỉ để đạt chỉ tiêu thời gian. Nếu không thể đáp ứng cả tính đúng đắn và RTO bằng kiến trúc hiện tại, báo rõ hạn chế và thay đổi chiến lược backup/projection trước sự cố tiếp theo.

## 18. Runbook vận hành: từ phát hiện tới công bố phục hồi

Runbook là trình tự hành động có thể thực thi lại với thông tin cụ thể: phiên bản, target, người chịu trách nhiệm, deadline và bằng chứng. Không nên dựa vào việc một kỹ sư nhớ các lệnh trong lúc sự cố.

| Bước | Người/nhóm phụ trách | Việc làm | Bằng chứng và cổng quyết định |
|---|---|---|---|
| 01. Xác nhận phạm vi | Incident commander + domain owner | Nhận diện hệ nguồn, miền dữ liệu, thời gian lỗi, tenant bị ảnh hưởng | Incident ID, phạm vi ảnh hưởng, dữ liệu nào có thẩm quyền |
| 02. Cô lập | Application/SRE | Gating writes/consumer và công bố degraded mode | Không còn đường ghi không kiểm soát vào kho cần restore |
| 03. Giữ bằng chứng | SRE/DBA/Security | Giữ backup, change log, audit, keys, schema và trạng thái lỗi | Manifest, retention bảo đảm qua hết rebuild |
| 04. Chọn recovery point | Domain owner + DBA | So sánh RPO, giao dịch thật, external side effects, thời điểm lỗi | Recovery point được phê duyệt theo nghiệp vụ |
| 05. Chuẩn bị target | DBA/Platform | Dựng storage, topology, network, KMS, volume, permissions | Restore target cô lập, đủ dung lượng và quyền |
| 06. Restore nguồn | DBA | Restore backup, áp PITR theo công cụ hỗ trợ | Restore task hoàn tất, lỗi engine bằng 0 |
| 07. Kiểm chứng nguồn | Domain + SRE | Kiểm tra transaction, unique keys, count/hash, xóa, ACL, replica | Biên bản source validation đạt; nếu lỗi phải dừng |
| 08. Tạo generation | Data/Java team | Tạo schema, index, constraints ở target dẫn xuất mới | Schema/mapping version và generation ID được ghi |
| 09. Backfill | Data/Java team | Quét nguồn ổn định theo page/partition; ghi idempotent | Tiến độ, checkpoint sau sink ACK, lỗi từng sink |
| 10. CDC catch-up | Data/Java team | Replay các event hợp lệ từ W0 đến barrier W1 | Không còn gap, DLQ bắt buộc được giải quyết |
| 11. Reconciliation | Domain + QA | Đối chiếu ID, nội dung, quan hệ, TTL, delete, ACL, query | Biên bản mismatch và tiêu chí nghiệm thu đạt |
| 12. Cutover | SRE + service owner | Bật generation đã duyệt cho từng API | Routing thực tế, canary pass, monitoring ổn định |
| 13. Mở ghi/khôi phục đầy đủ | Service owner | Gỡ write gate có kiểm soát; giám sát event mới | Source/projections tiếp tục hội tụ; SLO đạt |
| 14. Kết thúc incident | Incident commander | Bảo lưu bằng chứng và kết quả diễn tập, đánh giá RTO/RPO | Postmortem, bản nâng cấp backup/rebuild backlog |

Trong incident thật, một số bước có thể gộp hoặc chạy song song, nhưng **cổng nguồn đúng, log đầy đủ, dữ liệu dẫn xuất đúng** không được bỏ qua. Bất kỳ trường hợp không đủ bằng chứng đều phải có trạng thái riêng như **BLOCKED**, **NEEDS_RECONCILIATION** hoặc **DEGRADED**, thay vì ghi PASS giả.

### 18.1. Bảng quyết định khi không thể hoàn thành

| Triệu chứng | Hành động an toàn | Không nên làm |
|---|---|---|
| Backup nguồn lỗi checksum | Thử backup khác/đường PITR được xác minh, điều tra | Cố phục hồi rồi công bố dữ liệu không kiểm chứng |
| Thiếu log W0 → W1 | Ngừng cutover, resnapshot hoặc đối soát đủ bằng chứng | Bỏ qua đoạn gap để dashboard hiển thị "xanh" |
| Source còn lệch ledger thanh toán | Giữ giao dịch cần reconciliation, phối hợp payment owner | Gửi lại yêu cầu thu tiền chỉ vì DB thiếu bản ghi |
| Index build sai mapping | Bỏ generation lỗi, rebuild đúng schema | Đổi alias rồi chờ người dùng báo sai |
| Redis cache xuất hiện stale delete | Tắt/cache bypass, kiểm tra tombstone/version và retention | FLUSHALL trên instance chia sẻ |
| Cassandra read model sai thứ tự | Dừng consumer, xác minh timestamp/version và rebuild target | Retry write cũ vô hạn |
| Graph sai tenant/ACL | Chặn route ngay, sửa từ nguồn đúng, audit dữ liệu lộ | Giữ hoạt động vì node count vẫn khớp |
| Validation kéo dài vượt RTO | Mở API đọc nguồn thiết yếu nếu an toàn, công bố degraded | Bỏ kiểm tra xóa/ACL để đạt SLA trên giấy |

## 19. Đo lường, giám sát và kiểm toán quá trình khôi phục

Để biết rebuild đang đạt tiến độ hay đang âm thầm mất dữ liệu, cần đo ít nhất bốn nhóm: **nguồn**, **tiến độ dẫn xuất**, **tính đúng đắn**, **tác động tới dịch vụ**.

### 19.1. Các chỉ số nên có

| Nhóm | Chỉ số/thuộc tính | Ý nghĩa |
|---|---|---|
| Nguồn | source_restore_duration_seconds | Thời gian restore nguồn gốc |
| Nguồn | source_validation_failed_total | Bất biến nguồn chưa đạt |
| Tiến độ | projection_processed_total theo target/generation | Số event/record đã xử lý |
| Tiến độ | projection_successful_writes_total | Số write đã ACK thành công |
| Tiến độ | checkpoint_offset / checkpoint_age | Vị trí và độ mới của tiến độ thực |
| Tiến độ | event_lag_seconds hoặc event_lag_records | Khoảng cách với nguồn |
| Dữ liệu | projection_mismatch_total | Số record không khớp nguồn theo tiêu chí đối soát |
| Dữ liệu | stale_event_dropped_total | Số event cũ được guard bỏ qua |
| Dữ liệu | deleted_record_resurrection_total | Mọi trường hợp delete bị tái hiện; phải điều tra nghiêm trọng |
| Dữ liệu | cross_tenant_violation_total | Phát hiện sai tenant/ACL; phải chặn công bố |
| Lỗi | projection_retry_total, dlq_event_total | Khả năng mất tiến độ, loại lỗi |
| Tác động | db_cpu/io, heap, gc_pause, pool_wait, p99 | Backfill có gây quá tải nguồn/sink không |
| Dịch vụ | read_fallback_total, stale_response_total | Khách hàng có bị đọc sai hoặc giảm chất lượng |
| Điều phối | active_generation / generation_cutover_epoch | Client đang truy cập thế hệ nào |

Chỉ dùng label có cardinality kiểm soát như **service, environment, target, generation, partition nhóm**. Không đưa orderId, customerId, email, token hoặc full payload vào metric label/log. Log kỹ thuật cần có **recoveryId**, **sourceWatermark**, **generation**, **tenant scope an toàn**, **eventId đã pseudonymize nếu cần**, trạng thái ACK và nguyên nhân lỗi.

### 19.2. Quan sát phải gắn với quyết định

Ví dụ:

- **ALERT:** event log retention còn 1 giờ nhưng ước tính catch-up mất 3 giờ → cần giữ log dài hơn/ngừng công bố trước khi log biến mất.
- **BLOCKER:** found 1 record vi phạm deletion suppression → không chuyển route của miền bị ảnh hưởng.
- **WARNING:** Redis cache hit ratio thấp trong 30 phút đầu → có thể chấp nhận nếu source fallback vẫn đáp ứng SLO.
- **BLOCKER:** consumer checkpoint của partition 4 chưa vượt barrier trong khi các partition khác đã vượt → chưa cutover dữ liệu toàn miền.
- **WARNING:** số lượng bản ghi projection bằng nguồn nhưng p99 search gấp đôi → đánh giá index/mapping/capacity trước khi tăng tỷ lệ canary.

Việc xác định severity và threshold cần được chốt trước diễn tập; những số liệu trên chỉ minh họa cách dùng chỉ số thành cổng quyết định.

### 19.3. Lưu bằng chứng sau khôi phục

Biên bản nên giữ:

~~~yaml
recovery_id: order-recovery-2026-example
incident_id: INC-example
source:
  store: mongo-replica-set
  restore_point: "2026-11-28T10:00:00Z"
  validation: PASS
  actual_rpo_seconds: measured-not-estimated
projections:
  redis:
    generation: G42
    backfill: PASS
    cdc: PASS
  cassandra:
    generation: G42
    backfill: PASS
    cdc: PASS
  neo4j:
    generation: G42
    backfill: PASS
    cdc: PASS
  search:
    generation: G42
    backfill: PASS
    cdc: PASS
cutover:
  validation: PASS
  canary: PASS
  actual_rto_seconds: measured-not-estimated
open_followups:
  - Reconcile external side effects for ambiguous commits
~~~

Các trường **measured-not-estimated** cần được thay bằng dữ liệu đo thật trong incident; để nguyên placeholder là **chưa nghiệm thu**. Tùy hệ thống, phải ghi phiên bản snapshot/log/schema/driver và kết quả chi tiết trên object storage hoặc hệ thống incident audit được phân quyền.

## 20. Kiểm thử khôi phục trước khi cần khôi phục thật

Một backup chưa được restore thử chỉ là **ứng viên để khôi phục**. Diễn tập theo lịch là cách biết liệu bản sao lưu, khóa giải mã, công cụ restore, thời gian, event log retention và code rebuild có còn hoạt động cùng nhau hay không.

### 20.1. Ma trận kiểm thử end-to-end

| Mã | Điều kiện đầu vào | Kịch bản gây lỗi hoặc thay đổi | Oracle bắt buộc |
|---|---|---|---|
| B01 | Source snapshot có order version 10 | Khôi phục MongoDB, dựng index | Không mất order, unique constraint đúng, truy vấn theo customer dùng index dự kiến |
| B02 | Source order + outbox cùng transaction | Cắt kết nối gần commit rồi restore từ điểm hợp lệ | Không có order/outbox nửa chừng; ambiguous commit được đối soát theo key |
| B03 | Snapshot ở W0, event v11, v12 sau W0 | Backfill trong khi CDC tiếp tục | Projection có v12; không bỏ sót sự kiện |
| B04 | Backfill đã ghi record rồi worker crash trước checkpoint | Restart worker từ checkpoint cũ | Replay tạo tối đa một record nghiệp vụ, không tăng version sai |
| B05 | Event v13 đến trước v12 | Phát lại lệch thứ tự | Kết quả v13, không bị ghi đè v12 |
| B06 | Snapshot v20 còn record, event DELETE v22 | Delete đến trước worker backfill chậm | Không tái hiện record sau cutover; version guard/tombstone giữ v22 |
| B07 | Session hết hạn trước thời điểm rebuild | Rebuild Redis và test TTL | Không hồi sinh session hết hạn |
| B08 | Event log thiếu một đoạn từ W0 | Giả lập retention ngắn hoặc mất partition checkpoint | Cổng CDC catch-up báo lỗi, cutover bị chặn |
| B09 | Cassandra target có bản v11, log phát v10 | Replay với write timestamp có thể sai | Không để v10 ghi đè; kiểm tra version và kết quả truy vấn |
| B10 | Source có 100 order, graph chỉ tạo 99 quan hệ | Gây lỗi partial batch Neo4j | Graph validation fail, không công bố generation |
| B11 | Search index mới thiếu ACL filter | Chạy canary search nhiều tenant | Không lộ tenant; thiếu ACL phải chặn cutover |
| B12 | Consumer gặp unknown outcome khi ghi sink | Timeout sau khi sink đã nhận write | Retry/reconciliation idempotent, checkpoint sau ACK |
| B13 | Source restore về thời điểm trước payment callback | Đối soát với external ledger | Không tự thu tiền lại; business state được hòa giải theo chứng cứ |
| B14 | Nhiều source miền phục hồi điểm khác nhau | Restore hai kho rồi dựng dashboard | Ghi rõ quan hệ chưa nhất quán; không tuyên bố transaction đa kho được giữ |
| B15 | Rebuild G42 mất điện giữa chừng | Restart với manifest/checkpoint còn nguyên | Tiếp tục an toàn, không reset tiến độ hoặc tạo bản trùng |
| B16 | Redis/Neo4j/Cassandra target chậm | Giới hạn băng thông hoặc tăng latency | Worker giữ giới hạn bộ nhớ, backpressure và timeout có kiểm soát |
| B17 | Đang cutover có request kéo dài | Chuyển generation trong lúc request xử lý | Một request không trộn nguồn/generation theo quy tắc API đã định |
| B18 | Xóa dữ liệu cá nhân đã có hiệu lực sau snapshot | Restore từ backup cũ | Suppression/deletion tiếp tục có hiệu lực trước khi public |

**Lưu ý về oracle:** B01 chỉ kiểm tra secondary index nếu engine/restore workflow yêu cầu dựng lại. B09 phải có kiểm tra qua Cassandra driver thật, vì chỉ quan sát cột aggregate_version mà không kiểm tra status/value có thể bỏ sót overwrite sai.

### 20.2. Ví dụ bài kiểm thử có cấu trúc (JUnit 5)

Đoạn dưới mô tả contract test cho một **recovery harness** do dự án cung cấp. RecoveryHarness và ProjectionSnapshot là interface/fixture minh họa, không phải lớp thư viện Java có sẵn. Mục tiêu của test là kiểm tra tình huống xảy ra trong thực tế: delete đến trước backfill cũ.

~~~java
@Test
void deletedOrderMustNotReappearWhenOldSnapshotIsBackfilledLate() {
    String businessKey = "shop-01/order-42";
    RecoveryHarness harness = testFixture.newIsolatedRecovery("G42");

    // Consumer xử lý DELETE mới hơn trước khi backfill chậm đến.
    harness.replayDelete(businessKey, 22L);
    harness.backfillUpsert(businessKey, 20L, "PAID");

    ProjectionSnapshot result = harness.readProjection(businessKey);
    assertTrue(result.isDeleted());
    assertEquals(22L, result.version());
    assertFalse(harness.readPublicOrder(businessKey).isPresent());
}
~~~

Kiểm thử ở mức model này chỉ chứng minh contract của adapter. Cần chạy một bài **integration test với Redis Lua/version ledger thực**, một bài với Cassandra thật và một bài với Neo4j thật để phát hiện khác biệt do write timestamp, TTL, transaction và locking. Chạy với Testcontainers, Docker Compose hoặc cluster staging tùy công nghệ và tài nguyên. Không dùng mock để kết luận đã thử được durability, CDC retention, topology/replica election hay cutover.

### 20.3. Thử lại sự cố ở những mốc thời gian khác nhau

Không chỉ kill worker một lần. Với mỗi pipeline:

1. Dừng trước khi đọc snapshot: có tạo generation hỏng không?
2. Dừng sau khi đọc nhưng trước khi ghi sink: replay có an toàn không?
3. Dừng sau khi sink ACK nhưng trước checkpoint: có tạo duplicate hay resurrect dữ liệu không?
4. Dừng khi checkpoint đang được lưu: restart có đọc được trạng thái hợp lệ cuối cùng không?
5. Dừng sau khi báo backfill complete nhưng trước khi CDC bắt kịp: cutover có bị chặn không?
6. Dừng lúc đổi alias/config và mở lại: route có xác định, retry có an toàn không?
7. Dừng một target khi các target khác vẫn chạy: checkpoint độc lập và trạng thái nghiệm thu có chính xác không?

Với network fault, mô phỏng thêm **timeout có unknown outcome** thay vì chỉ kill container; khác biệt này rất quan trọng vì timeout không chứng minh write đã thất bại.

### 20.4. Thế nào là PASS?

Một bài diễn tập chỉ PASS nếu có:

- Recovery point, source version, log watermark và generation ID có thể truy vết.
- Source validation đạt các bất biến quan trọng và deletion/ACL check.
- Target projection chạy qua full backfill, catch-up và so sánh với nguồn với sai lệch được giải thích.
- Mọi event bị DLQ hoặc thiếu log đã được xử lý theo quy định, không có pending blocking event.
- Client Java đọc đúng generation, query đúng, chịu được retry/timeout cần thiết.
- RPO/RTO **đo được** và nằm trong mục tiêu đã công bố (hoặc có báo cáo vi phạm rõ ràng).
- Có bằng chứng chạy lại từ giữa quá trình mà không ghi trùng hoặc làm sống lại dữ liệu cũ.

Một kết quả "Docker Compose đã up và tất cả container healthy" không đủ để đánh dấu PASS.

## 21. Các lỗi kiến trúc và vận hành dễ mắc

| Dấu hiệu sai | Hậu quả | Cách khắc phục |
|---|---|---|
| Restore search index từ backup mới hơn MongoDB nguồn | Search hiển thị order không tồn tại hoặc trạng thái không khớp | Phục hồi/cố định nguồn, rebuild search từ source có thẩm quyền |
| Dùng cache để phục hồi nguồn đã mất | Biến dữ liệu có thể thiếu/TTL thành dữ liệu nghiệp vụ | Đánh giá cache chỉ là bằng chứng hỗ trợ; khôi phục từ backup/log nguồn |
| Dừng toàn bộ CDC khi bắt đầu backfill nhưng không giữ log | Mất các cập nhật xảy ra trong thời gian rebuild | Giữ log liên tục từ W0 hoặc chặn ghi và tái snapshot hợp lệ |
| Replay mọi event sau snapshot để "bù dữ liệu" | Phát lại chính thao tác hỏng dữ liệu hoặc giao dịch bị đảo | Phân loại sự kiện hợp lệ theo thời gian lỗi và nguồn nghiệp vụ |
| Ghi event cũ vô điều kiện | Trạng thái mới bị ghi đè, delete bị hồi sinh | Version guard và tombstone/deletion ledger |
| Đặt TTL trên version guard quá ngắn | Sau khi version key biến mất, event cũ được chấp nhận | Giữ guard theo replay horizon hoặc generation cô lập |
| Lấy một offset đại diện nhiều partition | Bỏ sót event ở partition chậm | Barrier/checkpoint theo từng partition |
| Save checkpoint trước ACK target | Crash làm mất event chưa thực ghi | Save sau ACK; replay phải idempotent |
| Xem MongoDB change-stream token luôn hợp lệ sau restore | Resume thất bại hoặc tạo gap | Kiểm chứng token/log retention, dùng durable CDC log hoặc resnapshot |
| Dùng Cassandra write timestamp tùy ý trong backfill | Event version mới có thể bị mutation cũ hơn đè | Thống nhất timestamp/ordering, LWT hoặc rebuild có rào chắn |
| Bỏ qua Neo4j relationship/ACL khi so node count | Quan hệ nghiệp vụ sai và rò rỉ quyền | Đối soát cạnh, cardinality, tenant, quyền |
| Đổi search alias ngay khi bulk job chạy xong | Partial errors hoặc CDC lag chưa được phát hiện | Kiểm tra lỗi từng item, catch-up, shadow compare, canary |
| Xóa G41 ngay sau đổi pointer | Không còn cách fallback an toàn nếu G42 lỗi | Giữ generation có kiểm soát tới hết thời hạn rollback/retention |
| Rollback về G41 không còn bắt kịp | Dữ liệu mới mất khỏi bản đọc | Re-catch-up G41 hoặc fallback nguồn |
| Dùng một checkpoint chung cho nhiều target bất đồng bộ | Target chậm có thể bỏ lỡ event | Checkpoint độc lập hoặc ACK barrier trên mọi target |
| Khôi phục từ snapshot cũ mà bỏ qua chính sách xóa | Dữ liệu cá nhân đã xóa tái xuất hiện | Deletion suppression, audit và validation bắt buộc trước công bố |
| Mở traffic khi source chưa được kiểm chứng | Cả hệ dẫn xuất được dựng từ dữ liệu sai | Source gate trước, sau đó mới materialization |
| Đẩy backfill full-speed vào cluster vừa phục hồi | Gây overload, tăng latency và kéo dài RTO | Đặt rate limit theo SLO, ưu tiên API thiết yếu |

## 22. Bài thực hành ứng dụng và câu hỏi tự đánh giá

### Thực hành A: MongoDB nguồn → Redis cache

**Đầu bài:** MongoDB giữ đơn hàng, Redis chỉ giữ status theo orderId. Backup MongoDB tại W0 chứa order-42 version 10. Trong event log còn sự kiện PAID version 11 và DELETE version 12.

**Yêu cầu:**

1. Khôi phục MongoDB từ backup/PITR được phép, kiểm chứng order-42 ở version 10.
2. Khởi tạo namespace Redis G42 và lưu snapshot version 10.
3. Phát lại version 11 và DELETE version 12 rồi thử replay lại version 11.
4. Chứng minh API không trả lại order đã bị xóa; version guard còn lưu đủ để chặn event cũ.
5. Đo thời gian và số lần replay, so kết quả với Redis cache-aside chỉ prewarm key nóng.

**Tiêu chí đạt:** không resurrect sau DELETE, record version đúng, checkpoint phát lại được sau restart, G42 chỉ được công bố khi tất cả test pass.

### Thực hành B: MongoDB nguồn → Cassandra timeline

**Đầu bài:** service Java lưu bản đơn gốc trong MongoDB và dựng bảng Cassandra theo tenant/customer/day. Recovery point nằm giữa lúc 100.000 đơn được cập nhật đồng thời.

**Yêu cầu:** lập recovery manifest, chọn ranh giới W0, thiết kế partition key và page/batch read phù hợp; chạy thử hai chiến lược (freeze writes hoặc CDC catch-up); gây trễ event của cùng order và kiểm chứng version; đối chiếu count/hash từng tenant/day.

**Tiêu chí đạt:** không mất order khi worker crash, không overwrite do timestamp, xác nhận bằng truy vấn Cassandra ở consistency level mà ứng dụng sử dụng.

### Thực hành C: nguồn đơn hàng → Neo4j graph và search index

**Đầu bài:** MongoDB là nguồn đơn hàng; Neo4j dựng quan hệ khách hàng-đơn hàng; search index tìm kiếm theo từ khóa và tenant.

**Yêu cầu:** tạo Neo4j constraint và generation G42, dựng node/cạnh idempotent; tạo search index mapping G42; phát lại delete/ACL revocation; thực hiện shadow compare và canary trước cutover.

**Tiêu chí đạt:** graph không có quan hệ sai tenant, search không lộ bản ghi bị thu hồi, request tổng hợp không trộn generation chưa sẵn sàng, có khả năng fallback nguồn.

### Thực hành D: diễn tập khôi phục có giới hạn thời gian

**Đầu bài:** RPO mục tiêu 5 phút, API chính cần hoạt động trong 30 phút, dashboard có thể trở lại trong 90 phút.

**Yêu cầu:** chạy một bài restore trên staging với dataset gần kích thước thật, đo thời gian theo giai đoạn, chèn fault giữa sink ACK và checkpoint, ghi lại mọi DLQ/retry, lập biên bản RPO/RTO thực tế và kế hoạch cải thiện.

**Tiêu chí đạt:** người đánh giá đọc log/manifest và tái hiện được quyết định recovery point, thứ tự khôi phục, lý do cutover và dữ liệu chứng minh PASS/FAIL.

### Câu hỏi nhanh

1. **Tại sao không nên phục hồi Redis cache cũ rồi dùng nó để cập nhật MongoDB nguồn?** Vì cache có thể thiếu key, hết hạn, bị eviction hoặc lạc hậu; nếu cache là dẫn xuất, nó không có thẩm quyền quyết định nguồn.
2. **Nếu MongoDB vật lý restore kèm index thì có phải xóa index rồi rebuild không?** Không. Xác nhận index theo manifest, chỉ tái tạo index thiếu/sai hoặc khi workflow/engine yêu cầu.
3. **Có thể cutover khi backfill 100% nhưng CDC lag còn 3 giờ?** Chỉ nếu một phạm vi use case được công bố rõ ràng là stale và được sản phẩm cho phép; với cam kết dữ liệu mới, phải chặn tới khi bắt kịp barrier.
4. **Vì sao save checkpoint sau ACK lại có khả năng nhận event lặp?** Worker có thể crash giữa target ACK và checkpoint, vì thế cần idempotent apply.
5. **Tại sao hash count giống nhau chưa đủ?** Count không phát hiện sai giá trị, quan hệ, quyền truy cập hoặc bản ghi khác ID; cần đối soát nội dung và invariant.
6. **Lệnh xóa một record có cần version không?** Cần guard hoặc tombstone/ledger để các event/snapshot cũ không tạo lại record.
7. **Có thể hồi phục dữ liệu đã bị xóa theo chính sách riêng tư từ snapshot cũ rồi cho người dùng đọc ngay?** Không. Phải áp deletion/suppression và kiểm tra trước khi công bố.
8. **Tại sao Cassandra bảng projection không tự bảo đảm phiên bản mới nhất chỉ vì có cột version?** Cột version là dữ liệu thường; engine không tự kiểm soát thứ tự nghiệp vụ khi upsert, và write timestamp có thể gây overwrite.
9. **Neo4j graph có luôn là dẫn xuất từ MongoDB không?** Không; nếu graph giữ những chỉnh sửa duy nhất thì nó có thẩm quyền riêng.
10. **Khi thiếu một đoạn log CDC trong lúc source tiếp tục ghi phải làm gì?** Dừng công bố; tìm log backup, tạo snapshot mới với ranh giới hợp lệ hoặc đối soát đủ bằng chứng để không mất update.

## 23. Checklist trước khi công bố hệ thống đã phục hồi

- [ ] Xác nhận nguồn có thẩm quyền cho từng aggregate/miền; không coi mọi bản sao NoSQL là nguồn ngang nhau.
- [ ] Recovery point và phạm vi RPO được chọn từ backup/log và chứng cứ nghiệp vụ.
- [ ] Có kế hoạch với giao dịch ngoài nguồn như payment, vận chuyển, notification.
- [ ] Backup/PITR, khóa giải mã, topology, schema và log CDC đã qua kiểm tra.
- [ ] Không còn đường ghi hoặc consumer nào có thể ghi dữ liệu ngoài kế hoạch.
- [ ] Source sau restore vượt qua kiểm tra transaction, count, unique key, quan hệ và tính đúng đắn.
- [ ] Chính sách deletion/ACL được áp lại, kiểm chứng không làm sống lại PII.
- [ ] Index nội bộ hiện có được xác nhận hoặc rebuild theo manifest đúng engine.
- [ ] Mỗi projection có target generation rõ ràng, không ghi lên thế hệ production chưa được bảo vệ.
- [ ] Snapshot/backfill có watermark liên hệ được với event log liên tục.
- [ ] Worker đọc/ghi giới hạn bộ nhớ, có backpressure và checkpoint bền vững sau ACK.
- [ ] Sự kiện trùng, lệch thứ tự, unknown outcome, delete/tombstone được xử lý an toàn.
- [ ] Cassandra timestamp/LWT, Neo4j relationship/ACL, Redis TTL/version, search mapping đều được kiểm thử theo đặc tính riêng.
- [ ] Checkpoint của mọi partition và mọi target đạt barrier cần thiết.
- [ ] Không còn DLQ/gap ảnh hưởng tới kết quả được công bố.
- [ ] Đối soát có cả nội dung/ID/version/quan hệ/quyền, không chỉ total count.
- [ ] Canary và shadow read so với nguồn cho các truy vấn thiết yếu đã pass.
- [ ] Cutover có một generation policy rõ ràng, có phương án fallback/rollback thực sự an toàn.
- [ ] Metrics và log có recovery ID/epoch nhưng không chứa PII hoặc secret.
- [ ] RTO/RPO được đo bằng số thực tế, các vi phạm có ghi nhận và người phụ trách.
- [ ] Đã diễn tập mất kết nối, crash sau ACK và restart từ checkpoint.
- [ ] Thế hệ cũ, log và backup chỉ được dọn khi hết nhu cầu rollback/đối soát và đáp ứng chính sách lưu giữ.

## 24. Ghi nhớ và tài liệu tham khảo

Thứ tự đúng trong khôi phục đa kho NoSQL là **xác định nguồn có thẩm quyền → restore/validate nguồn → dựng projection tách biệt → replay thay đổi còn thiếu → đối soát → công bố**. Nó bảo vệ ba điều cốt lõi: nguồn được khôi phục có căn cứ; các bản dẫn xuất được dựng từ cùng một trạng thái logic đã được chấp nhận; client Java chỉ đọc dữ liệu đã vượt qua cổng nghiệm thu.

Không có một công thức duy nhất áp cho MongoDB, Redis, Cassandra và Neo4j. Mỗi hệ có cách backup, transaction, replication, consistency, TTL và index riêng. Vì vậy người thiết kế hệ thống cần liên kết **đặc tính storage engine**, **hợp đồng dữ liệu của ứng dụng** và **khả năng replay/audit**. Những ràng buộc ấy mới quyết định liệu dữ liệu dẫn xuất có thực sự tái tạo được sau sự cố.

Tài liệu chính thức để xem yêu cầu theo phiên bản đang triển khai:

- MongoDB Manual — Backup Methods, Restore, Transactions, Change Streams và Indexes: https://www.mongodb.com/docs/manual/
- Redis Documentation — Persistence, Replication, Sentinel, Cluster và Key Expiration: https://redis.io/docs/latest/
- Apache Cassandra Documentation — Backup/Restore, Replication, Consistency, Tombstones và CQL: https://cassandra.apache.org/doc/
- Neo4j Operations Manual và Java Driver Manual — Backup/Restore, Cluster, Constraints, Routing và Bookmarks: https://neo4j.com/docs/
- Elasticsearch Reference — Index aliases, mappings, bulk indexing và external versioning: https://www.elastic.co/guide/en/elasticsearch/reference/current/
- Testcontainers for Java — Dựng môi trường kiểm thử tích hợp cô lập: https://java.testcontainers.org/
