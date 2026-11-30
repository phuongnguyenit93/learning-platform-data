# Mục tiêu mất dữ liệu và thời gian phục hồi cần đáp ứng

## 1. Vì sao cần đặt mục tiêu phục hồi trước khi chọn công nghệ?

Một ứng dụng Java có thể sử dụng **MongoDB** để lưu đơn hàng (document), **Redis** để cache hoặc lưu phiên (key-value), **Cassandra** để lưu luồng sự kiện (wide-column), và **Neo4j** để lưu quan hệ khách hàng (graph). Khi một node hỏng, dữ liệu bị xóa nhầm, một vùng triển khai gặp sự cố hoặc phần mềm ghi dữ liệu sai, câu hỏi quan trọng không chỉ là “có backup không?” mà còn là:

- Có thể chấp nhận mất **bao nhiêu dữ liệu mới nhất**, kể từ lần lưu bền vững cuối cùng có thể phục hồi?
- Phải khôi phục **dịch vụ nghiệp vụ** trong bao lâu, tính từ khi sự cố ảnh hưởng đến người dùng?
- Sau khi ứng dụng chạy lại, dữ liệu giữa các kho còn **nhất quán với nhau** không?
- Mục tiêu đó đã được **đo bằng diễn tập phục hồi thực tế**, hay mới chỉ là giả định trên tài liệu?

Hai khái niệm cốt lõi là **RPO (Recovery Point Objective)** và **RTO (Recovery Time Objective)**. Chúng tạo ra yêu cầu có thể đo, kiểm thử và dùng để lựa chọn backup, replication, failover, point-in-time recovery, năng lực restore và quy trình vận hành.

Bài học này thuộc chương **Sao lưu và khôi phục** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Phạm vi gắn với ứng dụng Java sử dụng driver MongoDB, Redis, Cassandra và Neo4j, bao gồm giới hạn nhất quán, giao dịch, hiệu năng và cách xử lý lỗi. Các con số trong ví dụ là **mục tiêu giả định để học cách thiết kế**, không phải cam kết mặc định của bất kỳ sản phẩm NoSQL nào.

## 2. RPO và RTO định nghĩa chính xác điều gì?

### 2.1. RPO: mức mất dữ liệu tối đa chấp nhận được

**RPO** là **độ lùi tối đa của thời điểm dữ liệu có thể phục hồi** so với mốc sự cố theo mục tiêu đã thống nhất. Nếu RPO = 5 phút, kiến trúc và quy trình phải có khả năng phục hồi về một điểm dữ liệu đủ mới, thường không cũ hơn 5 phút so với mốc sự cố áp dụng.

Ví dụ: tại `10:00`, hệ thống mất hoàn toàn kho dữ liệu chính. Điểm dữ liệu **nhất quán, phục hồi được** mới nhất là `09:57`. Trong kịch bản giả định không còn nguồn dữ liệu mới hơn, mức mất dữ liệu theo thời gian là khoảng 3 phút. Với RPO mục tiêu 5 phút, sự cố này đạt mục tiêu; với RPO mục tiêu 1 phút, không đạt.

RPO không tự nói được mất **bao nhiêu bản ghi**. Nếu hệ thống nhận 200 giao dịch ghi/giây ổn định, khoảng trống 3 phút có thể tương ứng tối đa khoảng `200 × 180 = 36.000` thao tác ghi được chấp nhận trong khoảng đó. Cần phân biệt các thao tác đã ghi bền vững, đã được ứng dụng xác nhận và có thể phát lại; con số chỉ là minh họa khi workload đều.

### 2.2. RTO: thời gian tối đa để khôi phục dịch vụ

**RTO** là **khoảng thời gian tối đa được chấp nhận để đưa chức năng nghiệp vụ trở lại trạng thái hoạt động theo tiêu chí phục hồi đã định nghĩa** sau sự cố.

Ví dụ: chức năng tra cứu đơn hàng ngừng phục vụ lúc `10:00`; lúc `10:18` API đã nhận request, xác thực thành công, trả dữ liệu hợp lệ ở mức hiệu năng tối thiểu được chấp nhận. Thời gian phục hồi quan sát được là 18 phút. Với RTO 30 phút là đạt, nhưng RTO 10 phút là không đạt.

**Database process chạy lại không đồng nghĩa RTO đã kết thúc.** Để tính thời điểm hoàn tất, cần xác định “dịch vụ phục hồi” bao gồm tối thiểu: endpoint nhận traffic an toàn, xác thực/ủy quyền đúng, truy vấn dữ liệu cần thiết, không còn trạng thái phục hồi dở dang ảnh hưởng chức năng trọng yếu và thực hiện được smoke test nghiệp vụ. Những công việc phục hồi không thiết yếu có thể tiếp tục sau mốc này nếu chính sách cho phép.

### 2.3. Các khái niệm liên quan dễ nhầm

| Khái niệm | Diễn giải | Phân biệt với RPO/RTO |
| --- | --- | --- |
| **RPO** | Độ mất dữ liệu tối đa có thể chấp nhận theo thời gian. | Đo **mức mới của dữ liệu** phục hồi được. |
| **RTO** | Thời gian tối đa để khôi phục chức năng có tiêu chí chấp nhận rõ ràng. | Đo **thời gian gián đoạn**. |
| **Actual recovery point** | Thời điểm dữ liệu nhất quán mới nhất thực tế khôi phục được. | Dùng để đối chiếu với RPO mục tiêu. |
| **Actual recovery time** | Thời gian phục hồi quan sát trong sự cố/diễn tập. | Dùng để đối chiếu với RTO mục tiêu. |
| **MTTR** | Trung bình thời gian sửa chữa/phục hồi trên nhiều sự cố, tùy định nghĩa tổ chức. | Giá trị **trung bình** có thể che những lần vượt RTO. |
| **SLO availability** | Mục tiêu tỷ lệ thời gian/dung lượng yêu cầu dịch vụ phục vụ được. | Không cho biết riêng độ mới dữ liệu có thể phục hồi. |
| **Backup retention** | Khoảng thời gian giữ các bản sao lưu hoặc log. | Giữ 30 ngày backup không đồng nghĩa RPO bằng 30 ngày. |
| **Durability/consistency** | Thuộc tính bảo đảm ghi bền và cách dữ liệu được nhìn thấy giữa node. | Ảnh hưởng đến RPO nhưng không tự thay thế chiến lược khôi phục lỗi logic. |

**RPO = 0** là một yêu cầu nghiêm ngặt: không chấp nhận mất bất kỳ thao tác ghi đã được xác nhận nào trong các kịch bản sự cố đã bao phủ. Không suy ra RPO = 0 chỉ vì có replication, quorum hoặc backup thường xuyên. Cần phân tích điều kiện ghi được ack, khả năng mất đồng thời các replica, lỗi logic và phạm vi thảm họa.

## 3. Trục thời gian: kiểm tra RPO và RTO trên cùng một sự cố

```mermaid
flowchart LR
    A["09:55<br/>Điểm phục hồi nhất quán cuối cùng"] --> B["10:00<br/>Sự cố bắt đầu"]
    B --> C["10:04<br/>Phát hiện, phân loại"]
    C --> D["10:07<br/>Bắt đầu phục hồi"]
    D --> E["10:18<br/>API nghiệp vụ sẵn sàng"]
    A -. "5 phút khoảng dữ liệu cần xem xét" .-> B
    B -. "18 phút gián đoạn thực đo" .-> E
```

Giả sử không có nguồn giao dịch nào mới hơn `09:55` để replay và mọi bản ghi sau đó không thể khôi phục:

```text
RPO_actual = incident_time - latest_consistent_recoverable_point
           = 10:00 - 09:55
           = 5 phút

RTO_actual = business_service_restored_at - incident_start
           = 10:18 - 10:00
           = 18 phút
```

Nếu mục tiêu `RPO ≤ 5 phút` và `RTO ≤ 20 phút`, diễn tập này vừa đạt ngưỡng. Tuy nhiên, **diễn tập chỉ chứng minh kịch bản, workload và điều kiện được kiểm tra**; chưa chứng minh rằng mọi sự cố khác đều đạt.

Trong môi trường bất đồng bộ, “điểm phục hồi cuối cùng” phải là dữ liệu có thể thực sự dùng để khôi phục trạng thái nhất quán, không chỉ timestamp ghi trong file backup. Snapshot có thể chưa tải xong, log còn thiếu đoạn hoặc checksum sai. Thời điểm có file backup mới nhất **không tự bằng thời điểm phục hồi dữ liệu mới nhất**.

## 4. Đặt mục tiêu theo chức năng, dữ liệu và kịch bản lỗi

RPO và RTO nên đi từ **Business Impact Analysis (BIA)**: mức thiệt hại khi dịch vụ dừng hoặc dữ liệu bị mất, tác động tài chính/pháp lý, khả năng tái tạo dữ liệu và ràng buộc người dùng.

### 4.1. Ma trận mục tiêu minh họa

| Chức năng / dữ liệu | Nguồn dữ liệu chính | RPO mục tiêu giả định | RTO mục tiêu giả định | Yêu cầu phục hồi |
| --- | --- | --- | --- | --- |
| Xác nhận đơn hàng đã được chấp nhận | MongoDB | ≤ 1 phút | ≤ 15 phút | Khôi phục giao dịch được xác nhận hoặc phát hiện và đối soát rõ các giao dịch thiếu. |
| Tra cứu lịch sử sự kiện phục vụ vận hành | Cassandra | ≤ 10 phút | ≤ 60 phút | Có thể đọc timeline cần thiết; xử lý event thiếu theo nguồn có thẩm quyền. |
| Graph gợi ý có thể tái dựng từ dữ liệu gốc | Neo4j | ≤ 24 giờ | ≤ 4 giờ | Có thể phục vụ tạm với chức năng giảm cấp, xây dựng lại graph sau. |
| Cache sản phẩm có thể nạp lại | Redis | Không đặt RPO mất cache nếu chấp nhận rebuild | ≤ 10 phút cho chức năng tra cứu đủ phục vụ | Làm ấm cache hoặc fallback có kiểm soát, tránh dội tải DB gốc. |
| Phiên đăng nhập lưu duy nhất ở Redis | Redis | Theo khả năng chấp nhận mất phiên của nghiệp vụ | Theo yêu cầu đăng nhập lại của hệ thống | Quyết định rõ người dùng được yêu cầu đăng nhập lại hay phải phục hồi session. |

Các mục tiêu trên **không phải khuyến nghị số phút chung**. Chúng chỉ dùng để thấy một ứng dụng có nhiều class dữ liệu với nhu cầu khác nhau. Chẳng hạn cache có thể mất toàn bộ mà không mất dữ liệu nghiệp vụ, nhưng Redis chứa dữ liệu phiên, idempotency key hoặc queue nghiệp vụ có thể cần RPO riêng nghiêm ngặt hơn.

### 4.2. Phải ghi rõ phạm vi kịch bản lỗi

“RTO 15 phút” thiếu ý nghĩa nếu không biết áp dụng cho lỗi nào:

| Kịch bản | Dữ liệu/đường phục hồi có thể dùng | Mức khó |
| --- | --- | --- |
| Một process/node chết | Replica lành và tự động failover, có thể không cần restore backup. | Thường dễ hơn nếu topology và client retry phù hợp. |
| Mất một availability zone | Replica ở zone khác, endpoint chuyển vùng, phụ thuộc cấu hình quorum. | Phải thử network partition, độ trễ failover và khả năng ghi. |
| Mất toàn vùng (region) | Bản sao dữ liệu và hạ tầng độc lập ở region khác. | Cần phân tích độ trễ replication, DNS, credential và dịch vụ phụ trợ. |
| Xóa nhầm document/collection hoặc sửa dữ liệu sai | Backup/PITR và khả năng chọn đúng thời điểm trước lỗi. | Replica có thể sao chép thao tác xóa nhầm ngay lập tức. |
| Phần mềm ghi dữ liệu lỗi hàng loạt | Backup sạch + log/event được lọc + đối soát nghiệp vụ. | Không thể replay toàn bộ log nếu log chứa thao tác sai. |
| Ransomware/chiếm quyền quản trị | Backup bất biến/tách quyền và môi trường phục hồi sạch. | Cần phục hồi trust, key, secret và xác minh nguồn backup. |

Với mỗi mục tiêu, ghi rõ **service nào**, **kiểu lỗi nào**, **từ mốc nào bắt đầu đo** và **điều kiện nào được coi là đã phục hồi**. Mục tiêu có thể khác nhau giữa single-node failover và disaster recovery toàn vùng.

## 5. Replication, backup và point-in-time recovery có vai trò khác nhau

- **Replication:** giữ bản sao dữ liệu trên nhiều node/vùng, hỗ trợ availability và failover. Nếu thao tác xóa hoặc ghi sai được nhân bản, dữ liệu sai cũng lan đi. Replication bất đồng bộ có thể có khoảng trống dữ liệu khi failover.
- **Snapshot/backup:** giữ bản sao tại một điểm đã xác định, phục vụ khôi phục dữ liệu sau lỗi logic hoặc mất cụm. Phải kiểm tra khả năng restore, metadata, quyền truy cập và tính nhất quán.
- **Log-based recovery/PITR:** kết hợp snapshot hợp lệ với chuỗi log thay đổi để phục hồi đến thời điểm cụ thể, nếu sản phẩm và cách cấu hình hỗ trợ. Cần log liên tục, đầy đủ, có thứ tự và tương thích.
- **Disaster recovery (DR) environment:** có sẵn hoặc tạo lại compute, network, storage, secret, schema, routing, DNS, ứng dụng và phụ thuộc để phục vụ traffic. Một file backup tốt chưa bảo đảm khôi phục dịch vụ nhanh.
- **Rebuild/replay từ nguồn có thẩm quyền:** tạo lại cache, search index, graph read model hoặc projection từ event/bản ghi gốc; RPO phụ thuộc độ bền và tính đầy đủ của nguồn đó.

```mermaid
flowchart TD
    A[Ứng dụng Java + NoSQL] --> B[Replica / failover]
    A --> C[Backup nhất quán + metadata]
    A --> D[Log / CDC / event nếu được bảo toàn]
    C --> E[Restore vào môi trường sạch]
    D --> F[Replay có kiểm soát]
    E --> F
    F --> G[Kiểm tra dữ liệu và quyền truy cập]
    B --> H[Chuyển traffic khi đủ điều kiện]
    G --> H
    H --> I[Ứng dụng phục vụ lại theo tiêu chí RTO]
```

**Không phải sự cố nào cũng cần đi qua toàn bộ sơ đồ.** Failover node có thể nhanh hơn restore backup; ngược lại, sau xóa nhầm dữ liệu phải chọn điểm trước sự cố rồi phục hồi/đối soát, không chỉ chuyển sang replica đang chứa bản ghi đã bị xóa.

## 6. MongoDB: bảo đảm điểm khôi phục cho dữ liệu document

### 6.1. Replica set và write concern

MongoDB replica set cung cấp cơ chế nhân bản và bầu primary. Ứng dụng Java sử dụng MongoDB Driver có thể cấu hình **write concern** tương ứng với yêu cầu độ bền, ví dụ `majority`. Điều này thay đổi điều kiện để thao tác ghi được xác nhận, nhưng mức bảo đảm còn phụ thuộc topology, cấu hình journal, trạng thái các node và failure model.

Ví dụ Java rút gọn:

```java
MongoCollection<Document> orders = database
    .getCollection("orders")
    .withWriteConcern(WriteConcern.MAJORITY);

orders.insertOne(new Document("_id", orderId)
    .append("tenantId", trustedTenantId)
    .append("status", "PLACED"));
```

`WriteConcern.MAJORITY` giúp giảm nguy cơ acknowledged write bị rollback khi thay primary trong những điều kiện phù hợp, nhưng không bảo vệ khỏi **xóa nhầm được xác nhận hợp lệ**, mất toàn bộ failure domain, dữ liệu hỏng được sao chép hoặc sai lệch giữa MongoDB và các kho khác.

Đừng sử dụng chỉ `w:1` trên primary rồi khẳng định RPO = 0 trong mọi failover. Đọc và ghi phải có **timeout, retry, idempotency** và xử lý kết quả không rõ ràng (ambiguous outcome) tương ứng với chính sách nghiệp vụ.

### 6.2. Backup/PITR và lỗi logic

Để giảm RPO khi phải restore dữ liệu MongoDB, có thể dùng snapshot được tạo nhất quán kết hợp thay đổi từ oplog/đường PITR **nếu giải pháp backup hỗ trợ**. Một bản copy tùy tiện các file dữ liệu đang thay đổi không bảo đảm có thể restore thành trạng thái hợp lệ.

Đối với hệ sharded cluster, backup cần có **tính nhất quán xuyên shard và metadata cụm** theo phương án nhà cung cấp hỗ trợ; không sao chép từng shard ở các thời điểm tùy ý rồi coi đó là một snapshot toàn cụm. Cần kiểm tra phạm vi hỗ trợ PITR, retention oplog, tính liên tục log và phiên bản MongoDB/backup tooling thực tế.

**Change Streams** hữu ích cho ứng dụng phản ứng với thay đổi, nhưng bản thân luồng change stream hoặc resume token **không tự là backup khôi phục đầy đủ**. Nếu lịch sử thay đổi không còn, resume token có thể hết hiệu lực; replay cũng cần snapshot ban đầu và logic nhất quán.

### 6.3. Khi đo RPO/RTO của MongoDB

Cần biết:

1. Thời điểm bản backup/snapshot **có thể restore** gần nhất và điểm PITR cuối cùng đã được xác minh.
2. Các acknowledged writes nào nằm trong khoảng có nguy cơ mất sau failover/restore.
3. Thời gian dựng cluster, tải dữ liệu, replay thay đổi, khởi tạo index/connection, kiểm tra quyền, driver topology discovery và mở lại traffic.
4. Khả năng API thật sự truy vấn đúng dữ liệu sau khi MongoDB kết nối lại, chứ không chỉ lệnh `ping` thành công.

## 7. Redis: RPO phụ thuộc dữ liệu đang lưu và chính sách persistence

Redis thường được xem như cache có thể tái tạo, nhưng nhiều ứng dụng lưu thêm session, token metadata, counter, khóa idempotency hoặc queue. Vì vậy, trước hết phải phân loại **dữ liệu nào mất được và dữ liệu nào không**.

### 7.1. Các lựa chọn persistence và tác động RPO

| Cơ chế | Tác động tổng quát | Điều không nên suy luận |
| --- | --- | --- |
| **Không persistence** | Restart có thể mất dữ liệu trong bộ nhớ; chấp nhận nếu hoàn toàn là cache tái tạo được. | Không thể dùng cho dữ liệu nghiệp vụ cần phục hồi chỉ nhờ Redis. |
| **RDB snapshot** | Lưu ảnh dữ liệu định kỳ; nếu chỉ có RDB, các thay đổi sau snapshot cuối có thể mất. | Khoảng giữa hai lệnh snapshot không phải bảo đảm chính xác RPO khi backup/restore chưa được thử. |
| **AOF (Append Only File)** | Ghi log thao tác thay đổi theo chính sách fsync/độ bền; có thể giảm khoảng mất dữ liệu so với snapshot thưa. | `appendfsync everysec` không đồng nghĩa mất tối đa đúng 1 giây trong **mọi loại sự cố**. |
| **Replication Redis** | Hỗ trợ failover/availability; replication thông thường là bất đồng bộ. | Không mặc nhiên bảo đảm đã nhân bản mọi write được ack trước sự cố. |
| **Backup độc lập và offsite** | Giúp phục hồi khi mất cả cụm hoặc lỗi logic; cần quy trình tạo và khôi phục phù hợp. | Redis replica hoặc RDB nằm trên cùng host không thay thế backup offsite. |

Redis Cluster chia key theo hash slot; nếu chỉ backup một node sẽ không có toàn bộ dữ liệu. Khi dùng managed Redis, hãy kiểm tra phương thức backup, định dạng, điểm thời gian phục hồi và điều kiện failover của **dịch vụ cụ thể**.

### 7.2. Thiết kế theo loại dữ liệu

- **Cache có thể tái tạo:** RPO có thể không áp dụng với bản ghi cache; RTO của **chức năng dựa vào cache** vẫn phải đo. Cần chuẩn bị warm-up/fallback, rate limit để tránh stampede lên MongoDB/Cassandra.
- **Session:** phải quyết định khi mất Redis có chấp nhận yêu cầu người dùng đăng nhập lại không. Nếu có, RPO/RTO của chức năng đăng nhập và trải nghiệm người dùng khác với dữ liệu giao dịch.
- **Idempotency key hoặc quota counter:** mất key có thể dẫn tới lặp giao dịch hoặc vượt quota. Nếu có ảnh hưởng tài chính/nghiệp vụ, cần nguồn lưu bền vững hoặc phương án đối soát đáng tin cậy, không chỉ Redis replica bất đồng bộ.
- **Queue/stream:** xác định delivery, acknowledgment, retention và việc consumer có thể replay hay không; chỉ bật AOF không tự tạo bảo đảm exactly-once processing.

Ví dụ Redis dùng `SET` cache có TTL:

```java
String cacheKey = "catalog:tenant:" + trustedTenantId + ":item:" + itemId;
redisTemplate.opsForValue().set(
    cacheKey, serializedView, Duration.ofMinutes(10));
```

Đoạn mã chỉ là cache khi `serializedView` có thể tái dựng từ nguồn bền vững. Nếu mất toàn bộ Redis, hệ thống cần chính sách đọc từ source-of-truth, làm ấm cache và giới hạn tải. RTO phải đo từ lúc mất Redis tới lúc endpoint có thể phục vụ lại ở mức đã định, kể cả khi cache đang trống.

## 8. Cassandra: replication, commit log và snapshot không thay thế nhau

Cassandra được thiết kế để phân phối dữ liệu theo partition key và replication factor. Mỗi ghi đi qua coordinator, nhiều replica theo chính sách consistency, và phần lưu trữ liên quan commit log/memtable/SSTable. Độ bền của ghi phụ thuộc **consistency level**, topology, replication factor, trạng thái replica và điều kiện lỗi.

### 8.1. Local quorum không tự đồng nghĩa chịu được mất toàn region

Ví dụ keyspace dùng chiến lược `NetworkTopologyStrategy` và đặt số replica theo datacenter. Ứng dụng ghi với `LOCAL_QUORUM` có thể đạt yêu cầu xác nhận trong datacenter cục bộ, nhưng **không mặc nhiên xác nhận mọi thay đổi đã đến datacenter dự phòng**. Nếu mục tiêu RPO cho mất toàn region rất nhỏ, phải phân tích replication liên vùng, trạng thái các replica và acknowledgment policy thực tế.

Ví dụ CQL minh họa cấu hình **trong môi trường test**, không phải cấu hình production tối ưu mặc định:

```sql
CREATE KEYSPACE demo_orders
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3,
  'dc2': 3
};
```

Chỉ định replication factor, datacenter name và consistency level phải phù hợp topology. Thêm bản sao hoặc tăng consistency có chi phí latency, availability và vận hành; mục tiêu RPO cần được định nghĩa theo failure domain.

### 8.2. Khôi phục sau xóa nhầm hoặc mất dữ liệu

- **Node repair và replication** giúp duy trì tính nhất quán bản sao theo cơ chế của Cassandra; chúng không phải cơ chế quay về trước thao tác xóa nhầm.
- **SSTable snapshots** cung cấp nền tảng backup tại một thời điểm của bảng/node. Khôi phục cả cụm/keyspace phải giữ đủ phạm vi, token ranges, schema và trạng thái nhất quán theo phương án được hỗ trợ.
- **Incremental backup và commitlog archiving** có thể hỗ trợ các chiến lược khôi phục bổ sung theo cấu hình/công cụ, nhưng không tự tạo PITR chính xác nếu thiếu log hoặc thiếu quy trình replay tương thích.
- **Tombstones, TTL và compaction** ảnh hưởng việc khôi phục các bản ghi đã xóa/hết hạn; cần hiểu retention, gc_grace và quy trình restore để tránh dữ liệu cũ tái xuất hiện hoặc mất sự kiện mong đợi.

Ví dụ một bảng lịch sử sự kiện dùng partition theo tenant và ngày:

```sql
CREATE TABLE demo_orders.events_by_tenant_day (
    tenant_id text,
    day_bucket date,
    event_id timeuuid,
    status text,
    PRIMARY KEY ((tenant_id, day_bucket), event_id)
);
```

Khi diễn tập khôi phục, không chỉ đếm row: kiểm tra các partition quan trọng, sắp xếp theo clustering key, quyền truy cập và trạng thái các sự kiện có liên quan. RTO còn phụ thuộc thời gian phục hồi SSTable, schema, bootstrap/streaming, repair cần thiết và ứng dụng Java kết nối lại.

## 9. Neo4j: backup nhất quán cho dữ liệu graph và transaction logs

Neo4j lưu node, relationship, property, index, constraint và transaction log. Nếu graph được cập nhật trực tiếp bởi nghiệp vụ, phải coi nó là nguồn dữ liệu cần RPO/RTO tương ứng. Nếu graph chỉ là **read model được tạo lại từ nguồn khác**, chiến lược có thể ưu tiên khôi phục nguồn chính trước rồi rebuild graph.

Các phương án backup/restore phụ thuộc **phiên bản, edition và topology Neo4j**. Chẳng hạn các tính năng online backup hoặc point-in-time recovery có giới hạn edition/công cụ; không giả định mọi môi trường đều hỗ trợ cùng một lệnh. Cần kiểm tra tài liệu và license của bản đang vận hành, tạo backup theo cơ chế được hỗ trợ để giữ trạng thái nhất quán.

Điểm đặc thù graph:

1. **Tính toàn vẹn quan hệ:** chỉ khôi phục một phần node mà thiếu relationship có thể khiến các truy vấn traversal trả kết quả sai dù node count có vẻ hợp lý.
2. **Schema và index:** cần có constraints/index cần thiết; một số bước restore/rebuild index có thể kéo dài RTO.
3. **Routing/cluster:** Java driver có thể kết nối qua URI routing; sau failover, cần kiểm tra driver khám phá endpoint mới và transaction hoạt động bình thường.
4. **Dữ liệu dẫn xuất:** nếu graph được dựng từ event/MongoDB, phải biết checkpoint cuối đã nạp, offset còn thiếu, quy tắc idempotency và thời gian rebuild.

Ví dụ tiêu chí smoke test đơn giản sau restore:

```cypher
MATCH (u:User {id: $knownUserId})
      -[:BELONGS_TO]->
      (p:Project {id: $knownProjectId})
RETURN count(p) AS membershipCount;
```

Kết quả kỳ vọng phải dựa trên **fixture/đối soát đã biết trước**, không chỉ “query không lỗi”. Cần kiểm tra vài traversal, index/constraint và khả năng ghi theo quyền tương ứng nếu dịch vụ yêu cầu. Không chạy xóa/rebuild graph production chỉ để thử RTO; diễn tập trên môi trường cô lập hoặc theo runbook được phê duyệt.

## 10. Dữ liệu ở nhiều kho: RPO từng nơi chưa đủ bảo đảm nhất quán nghiệp vụ

Một request có thể tạo đơn trong MongoDB, gửi sự kiện sang Cassandra, cập nhật cache Redis và cập nhật Neo4j. Những thao tác đó **không tạo thành một giao dịch ACID xuyên bốn kho** chỉ vì chúng nằm trong cùng một method Java.

```mermaid
sequenceDiagram
    participant A as Java Order Service
    participant M as MongoDB - nguồn đơn hàng
    participant C as Cassandra - sự kiện
    participant G as Neo4j - projection
    participant R as Redis - cache
    A->>M: Ghi order + outbox (cùng transaction nếu hỗ trợ)
    M-->>A: Ack sau commit
    A->>C: Đồng bộ sự kiện theo checkpoint
    A->>G: Dựng graph từ event
    A->>R: Invalidate / cập nhật cache
```

**Sơ đồ là một kiến trúc ví dụ**, không phải đặc tính tích hợp tự động của các driver. Nếu dùng transactional outbox, chỉ bảo đảm atomicity giữa bản ghi nghiệp vụ và outbox khi chúng được ghi bằng cùng transaction được database hỗ trợ. Việc phát tới Cassandra/Neo4j/Redis vẫn có thể bị lặp, chậm hoặc thất bại; consumer cần idempotency, checkpoint và cơ chế replay.

### 10.1. Chọn nguồn có thẩm quyền (source of truth)

Ví dụ một chính sách phục hồi:

| Thành phần | Vai trò | Phục hồi theo thứ tự |
| --- | --- | --- |
| MongoDB | Nguồn đơn hàng được xác nhận. | Phục hồi dữ liệu và outbox tới điểm nhất quán đã chọn. |
| Cassandra | Lịch sử sự kiện đồng bộ được tạo từ outbox (giả định có thể replay). | Đối soát offset/checkpoint; replay sự kiện thiếu. |
| Neo4j | Graph phân tích/quan hệ dẫn xuất có thể tái tạo (nếu thiết kế như vậy). | Rebuild hoặc bổ sung các sự kiện còn thiếu. |
| Redis | Cache dữ liệu truy vấn, không phải nguồn dữ liệu gốc (nếu thiết kế như vậy). | Flush **chỉ namespace cache thuộc ứng dụng** hoặc invalidate phiên bản cũ rồi warm-up. |

Bảng chỉ đúng **khi quyền sở hữu và khả năng replay thực sự được thiết kế như mô tả**. Nếu Cassandra lưu sự kiện duy nhất không có ở MongoDB, hoặc Neo4j chứa quan hệ tạo thủ công không thể tái dựng, chúng có RPO độc lập và phải phục hồi riêng.

### 10.2. Recovery point phải nhất quán theo nghiệp vụ

Giả sử MongoDB được restore tới `10:00`, Cassandra chỉ có events tới `09:50`, còn Redis cache chứa trạng thái từ `10:05`. Nếu mở traffic ngay:

- Cassandra có thể thiếu lịch sử cho những đơn hàng đã được MongoDB khôi phục.
- Redis có thể trả trạng thái **mới hơn** state mà MongoDB hiện có sau restore.
- Neo4j có thể phản ánh quan hệ của những đơn chưa còn tồn tại tại recovery point.

Cần chọn một **mốc nghiệp vụ nhất quán**, replay/rebuild dữ liệu dẫn xuất theo checkpoint, xóa hoặc đổi namespace cache cũ, rồi mới bật các luồng đọc phụ thuộc. RTO tính đến thời điểm chức năng quan trọng đạt tiêu chí; nếu chỉ mở HTTP nhưng trả dữ liệu sai, chưa đạt RTO.

Đối với các thao tác đã gửi phản hồi thành công cho người dùng nhưng về sau bị mất khi restore, cần phương án **đối soát giao dịch, deduplication và thông báo** theo mức độ nghiệp vụ. Phục hồi kỹ thuật không tự xóa trách nhiệm với những giao dịch đã xác nhận.

## 11. Từ mục tiêu RPO đến chu kỳ backup và yêu cầu log

Giả sử một tập dữ liệu chỉ có full snapshot cứ 30 phút/lần và không có log phục hồi. Nếu sự cố xảy ra ngay trước snapshot tiếp theo, độ mới dữ liệu phục hồi có thể kém hơn 30 phút khi tính thêm thời gian snapshot tạo/đẩy/lưu xác nhận và chênh lệch thời điểm nhất quán. Cần xây dựng ngân sách thay vì đồng nhất:

```text
RPO_actual = incident_time - latest_proven_recoverable_data_time

RPO_budget phải bao quát:
- khoảng thời gian giữa các điểm dữ liệu nhất quán có thể phục hồi
- độ trễ đưa backup/log tới nơi sống sót sau sự cố
- độ trễ/thiếu hụt log hoặc replication theo failure domain
- khả năng điểm mới nhất không dùng được vì backup lỗi/corrupt
```

Để đạt RPO ngắn, có thể kết hợp snapshot theo lịch và **chuỗi log tăng dần liên tục**, hoặc một bản sao độc lập có xác nhận độ bền phù hợp. Bản sao ở cùng fault domain không giải quyết mất toàn vùng; backup xa nhưng chuyển dữ liệu chậm cũng có thể không đạt mục tiêu.

### 11.1. Ví dụ tính toán

Giả định yêu cầu RPO ≤ 10 phút, tốc độ ghi 100 sự kiện/giây, backup dữ liệu đầy đủ mỗi 60 phút.

- Chỉ snapshot hàng giờ không đủ cơ sở để cam kết RPO 10 phút.
- Nếu công cụ hỗ trợ PITR, có thể tạo snapshot mỗi giờ và chuyển log thường xuyên để điểm phục hồi tiến sát sự cố.
- Cần kiểm tra **độ trễ log thực nhận ở vị trí DR**, tính liên tục và khả năng replay, không chỉ nhìn “backup job SUCCESS”.
- Nếu điểm dữ liệu có thể phục hồi cuối cùng lùi 6 phút, khoảng mất có thể tương ứng khoảng 36.000 sự kiện ở tải giả định, trước khi xét replay từ nguồn khác.

Một hệ thống có RPO 10 phút nên có cảnh báo khi **recovery-point lag** tiến tới ngưỡng, và cần phương án hành động khi backup/log pipeline bị gián đoạn. Nên đặt ngưỡng cảnh báo **sớm hơn** RPO để còn thời gian xử lý.

### 11.2. Phân biệt khả năng khôi phục và độ trễ sao chép

Replication lag nhỏ không chứng minh backup có thể restore, và backup mới không bảo đảm event replay không bị hổng. Đối với mục tiêu bảo vệ lỗi logic hoặc ransomware, điểm phục hồi phải nằm ở kho backup độc lập, có quyền tối thiểu, có retention và khả năng xác minh tính toàn vẹn.

Nếu công cụ ghi “latest backup 10:00”, hãy làm rõ đó là **thời gian bắt đầu chụp**, **kết thúc upload**, **timestamp snapshot nhất quán** hay **thời điểm log cuối đã được lưu**. Chỉ loại timestamp phù hợp mới dùng để tính RPO.

## 12. Từ mục tiêu RTO đến ngân sách thời gian cho từng bước

RTO là **thời gian đầu-cuối của chức năng**, vì vậy phải tính cả phát hiện sự cố, kích hoạt runbook, phục hồi dữ liệu, cấu hình ứng dụng, đối soát và chuyển traffic.

Một mô hình tuần tự để lập ngân sách:

```text
RTO_budget >=
  T_detect
+ T_decide_and_authorize
+ T_provision
+ T_restore_data
+ T_replay_or_reconcile
+ T_verify
+ T_switch_traffic
+ T_warmup_to_minimum_service
```

Công thức trên chỉ là xấp xỉ khi các bước thực hiện nối tiếp; nhiều bước có thể chạy song song, còn bước fail/retry có thể tăng đáng kể thời gian. Phải đo **đường găng (critical path)** của runbook trong diễn tập.

### 12.1. Ví dụ ước lượng restore 90 GB

Giả định cần tải 90 GB dữ liệu từ backup; **throughput hữu hiệu đo được** là khoảng 150 MB/giây. Nếu dùng đơn vị thập phân, thời gian truyền lý thuyết:

```text
T_copy ≈ 90.000 MB / 150 MB/s = 600 giây = 10 phút
```

Nếu thêm 3 phút phát hiện, 5 phút cấp hạ tầng, 8 phút replay và kiểm tra, 4 phút chuyển traffic/warm-up, tổng xấp xỉ **30 phút**, chưa kể checkpoint, retries, giới hạn IOPS, decompress, index rebuild hoặc chênh lệch hiệu năng khi có tải thực. Với RTO 15 phút, kế hoạch đó **không đạt** dù RPO có thể rất tốt.

Không lấy băng thông mạng danh nghĩa làm tốc độ restore. Đo throughput đến datastore đích gồm download, giải mã, giải nén, ghi đĩa, rebuild index, replay log và xác minh. Restore 90 GB thành công trong một môi trường nhỏ chưa chứng minh khả năng restore kho dữ liệu production lớn hơn.

### 12.2. Chiến lược rút ngắn RTO

- **Warm standby/hot standby:** chuẩn bị hạ tầng/replica hoặc môi trường DR trước khi lỗi; giảm thời gian provision và restore.
- **Infrastructure as Code:** có thể dựng lại network, cluster, secret bindings, application config đã được quản lý và kiểm thử.
- **Dữ liệu phân lớp:** ưu tiên phục hồi collection/keyspace/graph projection thiết yếu để mở một phần chức năng; cần điều kiện nhất quán và quyền rõ ràng.
- **Đa vùng:** có thể giảm thời gian mất một vùng, nhưng tăng chi phí và yêu cầu thiết kế failover/data replication.
- **Tự động smoke test và traffic switch:** giảm các thao tác thủ công chậm; cần cơ chế rollback khi dữ liệu/ứng dụng không đạt.
- **Đường phục hồi cache:** có fallback/read-through giới hạn tải để Redis trống không biến thành sự cố thứ cấp cho MongoDB/Cassandra.

Không hy sinh các kiểm tra về tính toàn vẹn, quyền truy cập và sự phù hợp của dữ liệu chỉ để công bố RTO nhanh hơn. Mở traffic vào cơ sở dữ liệu bị lệch phục hồi có thể gây sự cố nghiêm trọng hơn.

## 13. Kế hoạch khôi phục có thể thực hiện: runbook và ownership

Một **runbook** phải viết cho người trực vận hành có thể thực hiện trong áp lực sự cố, không phụ thuộc hoàn toàn vào tác giả kiến trúc. Mẫu tối thiểu:

1. **Xác định kích hoạt:** service/region nào hỏng, mức ảnh hưởng, kịch bản nằm trong runbook nào và tiêu chí ra quyết định phục hồi.
2. **Khoanh vùng lỗi:** chặn ghi sai, cô lập credential bị lộ hoặc dừng pipeline phát tán dữ liệu hỏng trước khi restore.
3. **Chọn recovery point:** liệt kê backup/log hiện có và chọn điểm **sạch, nhất quán** trước lỗi, ghi nhận mức mất dữ liệu dự kiến.
4. **Chuẩn bị môi trường:** kiểm tra quyền truy cập backup, khóa giải mã, hạ tầng, phiên bản database, cấu hình cluster, mạng và chính sách TLS.
5. **Phục hồi dữ liệu:** chạy quy trình backup tool được hỗ trợ, theo dõi checksum/restore errors, thời gian và kích thước.
6. **Đối soát liên kho:** replay events theo checkpoint, kiểm tra idempotency, rebuild projection/cache phụ thuộc, tránh giữ cache từ timeline cũ.
7. **Smoke test nghiệp vụ:** kiểm tra đọc/ghi được phép, sample record/relationship, consistency, khả năng xác thực và hiệu năng cơ bản.
8. **Mở lại traffic có kiểm soát:** theo dõi lỗi, latency và tải; có tiêu chí rollback hoặc giữ chức năng giảm cấp.
9. **Ghi thời gian thực tế:** mốc bắt đầu sự cố, điểm dữ liệu khôi phục, thời điểm chức năng đạt tiêu chí, dữ liệu đã mất/khôi phục bằng replay.
10. **Hậu kiểm:** xác định nguyên nhân và cải tiến backup schedule, RTO path, quyền, công cụ và runbook.

Ở bước 4, phải xác nhận **backup còn có thể giải mã**: backup mã hóa không giúp được nếu khóa KMS hoặc chính sách IAM cần thiết cùng mất với vùng chính. Backup bất biến hoặc ngoài vùng cũng cần được bảo vệ khỏi xóa/sửa trái phép.

### 13.1. Chia trách nhiệm

| Vai trò | Công việc chính khi DR |
| --- | --- |
| Incident commander/on-call lead | Quyết định mức ảnh hưởng, kích hoạt DR, phối hợp mốc thời gian và thông báo. |
| DBA/platform operator | Định danh backup sạch, dựng lại MongoDB/Redis/Cassandra/Neo4j và theo dõi restore. |
| Java service owner | Chuyển cấu hình endpoint, kiểm tra client driver, timeout, retry, idempotency và smoke test chức năng. |
| Data owner/business representative | Xác nhận điểm khôi phục, mức dữ liệu mất được, thứ tự ưu tiên và tính đúng đắn nghiệp vụ. |
| Security/identity owner | Xác minh credential, secret/KMS, network/TLS và giới hạn truy cập backup/restore. |

Trong tổ chức nhỏ một người có thể kiêm nhiều vai trò, nhưng owner và quyền quyết định vẫn phải rõ. Không thiết kế quy trình yêu cầu truy cập thủ công bằng một credential không ai biết dùng hoặc không có người được ủy quyền lúc ngoài giờ.

## 14. Kiểm tra điều kiện “đã phục hồi” bằng ứng dụng Java

Một lệnh kết nối được tới MongoDB/Redis/Cassandra/Neo4j chỉ là **readiness kỹ thuật**, chưa đủ cho RTO chức năng. Sau restore cần smoke test bằng chính đường truy cập Java mà người dùng sẽ đi qua.

| Mục tiêu kiểm tra | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Connectivity** | Driver có thể bắt tay TLS, xác thực và ping/query tối thiểu. | Xác nhận đường mạng, credential, endpoint đúng. |
| **Read correctness** | Đọc một đơn đã biết qua repository với tenant/owner hợp lệ. | Kiểm tra schema, index, phân quyền và recovery point. |
| **Write correctness** | Ghi bản ghi thử có namespace riêng, đọc lại rồi dọn. | Kiểm tra khả năng ghi sau failover và cấu hình write concern/consistency. |
| **Cross-store consistency** | Đối soát MongoDB order với Cassandra event và Neo4j relationship cần có. | Phát hiện projection/event bị thiếu hoặc “đi trước” snapshot chính. |
| **Cache state** | Cache Redis được invalidate/warm-up, không trả dữ liệu từ timeline cũ. | Tránh trả trạng thái sai sau restore. |
| **Operational readiness** | Error rate, latency, pool saturation, replica lag, job replay backlog dưới ngưỡng. | Xác định có thể nhận traffic với tải tối thiểu yêu cầu. |

Ví dụ một smoke test Java mức ứng dụng (hợp đồng do service định nghĩa):

```java
record RecoveryCheckResult(
    boolean repositoryReadable,
    boolean writeProbeSucceeded,
    boolean projectionsConsistent,
    boolean safeToServeTraffic
) {}

RecoveryCheckResult checkRecovery(
        OrderRepository orders,
        RecoveryProbeStore probeStore,
        ProjectionVerifier projections,
        String trustedTenantId,
        String knownOrderId) {

    boolean found = orders.findByIdAndTenantId(
        knownOrderId, trustedTenantId).isPresent();

    boolean writable = probeStore.writeReadAndDeleteIsolatedProbe();
    boolean consistent = projections.verifyRequiredCheckpoints();

    return new RecoveryCheckResult(
        found, writable, consistent,
        found && writable && consistent
    );
}
```

Mã minh họa use case, chưa có import/implementation của các interface. `writeReadAndDeleteIsolatedProbe()` phải thao tác trên tài nguyên test riêng được phép xóa; không tạo hoặc xóa ngẫu nhiên dữ liệu nghiệp vụ production. Không để readiness probe liên tục ghi nặng hoặc chạy các query scan toàn bộ.

Trong tình huống doanh nghiệp cho phép **degraded mode**, `safeToServeTraffic` có thể được định nghĩa theo tập tính năng bắt buộc, ví dụ cho phép đọc đơn hàng nhưng chưa cho chỉnh sửa và recommendation. Khi ấy báo cáo RTO phải nói rõ **chức năng nào** đã phục hồi; không công bố toàn hệ thống hồi phục đầy đủ nếu mới mở read-only mode.

## 15. Diễn tập phục hồi và đo RPO/RTO thực tế

Để chứng minh mục tiêu, cần thực hiện **recovery drill** định kỳ trên môi trường tách biệt hoặc theo kế hoạch có kiểm soát. Chọn các failure mode phù hợp với BIA, không chỉ thử một kịch bản thuận tiện.

### 15.1. Bộ ca diễn tập gợi ý

| Ca diễn tập | Điểm cần đo | Điều kiện đạt |
| --- | --- | --- |
| Kill một node MongoDB trong replica set test | Failover, acknowledged writes, Java retry/reconnect. | API phục vụ lại trong RTO cho lỗi node; không vượt RPO đã thỏa thuận. |
| Mất Redis cache test | Thời gian fallback và warm-up, tải trên source-of-truth. | Dịch vụ đạt mức phục vụ tối thiểu; không mất dữ liệu nghiệp vụ nguồn. |
| Khôi phục Cassandra keyspace từ snapshot được hỗ trợ | Dung lượng/restore time, schema, partition, event checkpoint. | Dữ liệu đúng, tối thiểu theo RPO và service timeline đạt RTO. |
| Restore Neo4j ở môi trường cô lập | Graph integrity, constraint/index, driver routing và truy vấn nghiệp vụ. | Node/relationship đúng; graph service sẵn sàng theo tiêu chí. |
| Xóa nhầm dữ liệu trong môi trường DR thử nghiệm | Chọn recovery point trước lỗi, replay có lọc và đối soát. | Không phát lại thao tác sai; phục hồi trong ngân sách. |
| Mất toàn vùng giả lập | KMS/secret, backup location, IaC, DNS, endpoint client. | Hệ DR tự chạy từ nguồn độc lập; đạt RPO/RTO tương ứng. |
| Backup mới nhất bị hỏng/thiếu log | Fallback sang điểm cũ hơn, phát hiện lỗi checksum/chain. | Biết chính xác mức RPO vi phạm, báo cáo và áp dụng phương án xử lý. |
| Consumer chạy trễ khi khôi phục đa kho | Thời gian replay, idempotency và cache invalidation. | Dữ liệu liên kho nhất quán trước khi mở tính năng cần phụ thuộc. |

**Không thử xóa dữ liệu thật để “kiểm tra RPO”** khi chưa có phạm vi và kế hoạch DR riêng được phê duyệt. Có thể tạo dữ liệu tổng hợp, đánh dấu write sequence hoặc timestamp trong môi trường diễn tập để đo chính xác.

### 15.2. Phương pháp đo bằng canary record có thứ tự

Trong môi trường thử nghiệm, ứng dụng ghi các canary records với sequence tăng dần:

```json
{
  "recoveryTestRunId": "dr-2026-11-29-a",
  "sequence": 1042,
  "createdAt": "2026-11-29T10:00:00Z",
  "source": "mongo-orders"
}
```

Sau restore, tìm `sequence` lớn nhất có mặt và kiểm tra không có khoảng trống bất hợp lệ trong chuỗi theo cơ chế ghi; so sánh với chuỗi đã được **ack** ở nguồn trước sự cố. Nếu có đồng bộ sự kiện sang Cassandra/Neo4j, xác định checkpoint tương ứng. Dựa vào event timestamp được chuẩn hóa và thứ tự ghi thực tế để ước lượng mất dữ liệu; không tin mù quáng đồng hồ của nhiều node nếu chúng chưa đồng bộ.

Với giao dịch song song, sequence không nhất thiết đồng nghĩa commit order. Có thể dùng marker ghi tuần tự phục vụ thử nghiệm hoặc event ID/checkpoint gắn với log có tính thứ tự đủ rõ. Mục tiêu là đo được **dữ liệu đã được xác nhận nhưng không còn sau restore**, không chỉ đếm bản ghi.

### 15.3. Báo cáo sau diễn tập

Một biên bản tối thiểu nên có:

```text
Scenario: region-primary-unavailable
Protected function: order.read + order.create
Target RPO: 5 min
Target RTO: 30 min

Incident start: 10:00
Last proven consistent recovery point: 09:56
Business smoke test passed: 10:24

Observed data-age gap: 4 min  (RPO PASS)
Observed service downtime: 24 min (RTO PASS)

Notes:
- Cache was invalidated and warmed from restored source of truth
- Event projection replay completed before write operations reopened
- 2 retry-related errors were observed during traffic switch
```

Ghi thêm phiên bản database/driver, khối lượng dữ liệu, topology, tốc độ load, RPO lag trước sự cố, danh sách bước thủ công, độ trễ từng giai đoạn và bằng chứng kiểm chứng. Diễn tập trên dữ liệu 1 GB không đủ chứng minh RTO restore 2 TB của production.

## 16. Quan sát vận hành: phát hiện sớm nguy cơ không đạt RPO/RTO

Sự cố không phải lúc nào cũng xuất hiện bất ngờ. Pipeline backup/log/replication có thể chậm nhiều giờ trước khi cần restore. Nên theo dõi ít nhất:

- **Recovery-point lag:** thời gian kể từ điểm dữ liệu nhất quán mới nhất có thể phục hồi, theo **kho backup/DR độc lập** khi failure domain yêu cầu.
- **Backup success và restore verification:** tỷ lệ job thành công, độ dài chain log, checksum, test restore gần nhất, backup bị thiếu/quá hạn.
- **Replication/failover readiness:** replica lag, node health, quorum/capacity, coordinator/primary availability, endpoint discovery.
- **Restore capacity:** throughput download và ghi đĩa, lượng dữ liệu, thời gian index/replay, sức tải của DR environment.
- **Ứng dụng Java:** p95/p99 của giao dịch chính, lỗi kết nối, retry, thời gian chờ pool, backlog event và mức tải fallback từ cache.
- **Bảo mật backup:** tình trạng mã hóa, khả dụng của KMS/secret, kiểm soát quyền và cảnh báo xóa/sửa backup bất thường.

Một dashboard có thể có các chỉ báo:

```text
recovery_point_lag_seconds{dataset="orders"} = 120
backup_last_verified_age_seconds{dataset="orders"} = 86400
replication_lag_seconds{store="mongo",region="dr"} = 45
recovery_drill_rto_seconds{scenario="region_loss"} = 1440
projection_replay_backlog{store="graph"} = 850
```

Tên metric và con số chỉ là **minh họa thiết kế**. Cần tránh gắn tenant ID, document ID hoặc backup path có độ phân biệt cao vào nhãn metric; dùng phạm vi service/dataset đã chuẩn hóa. Metric `backup job succeeded` không có nghĩa nội dung backup đã restore được: nên có kiểm chứng checksum và restore thử theo lịch.

**Ngưỡng cảnh báo:** nếu RPO 5 phút, nên cảnh báo khi lag tăng gần 5 phút, ví dụ từ 2–3 phút tùy biến động, và có escalation trước khi vượt mục tiêu. Chọn ngưỡng theo lịch sử độ trễ, độ tin cậy của phép đo và thời gian cần để xử lý; không dùng một ngưỡng chung cho mọi dataset.

## 17. Các sai lầm phổ biến khi đặt và chứng minh RPO/RTO

1. **“Có ba replica nên RPO = 0.”** Replication có thể bất đồng bộ hoặc cùng fault domain; xóa nhầm vẫn được nhân bản.
2. **“Backup mỗi 5 phút nên RPO = 5 phút.”** Backup có thể chưa nhất quán, upload chưa xong, bị hỏng hoặc điểm phục hồi không mới như thời điểm job bắt đầu.
3. **“RTO tính từ lúc on-call bắt đầu xử lý.”** Nếu nghiệp vụ đo từ thời điểm gián đoạn, thời gian phát hiện và quyết định cũng nằm trong RTO.
4. **“Database đã lên là hoàn thành RTO.”** Driver, schema/index, API, quyền, cache, read model và smoke test vẫn có thể chưa sẵn sàng.
5. **“Backup Redis không cần vì Redis là cache.”** Điều này chỉ đúng nếu **tất cả dữ liệu Redis thực sự tái tạo được** và chức năng fallback có năng lực đáp ứng.
6. **“Cassandra có nhiều replica thì không cần backup.”** Repair và replica không quay về trước dữ liệu bị xóa hoặc thao tác ghi sai.
7. **“Neo4j graph có thể dựng lại nên không cần đo RTO.”** Rebuild từ nguồn đúng có thể mất nhiều giờ/ngày và ảnh hưởng chức năng đang phụ thuộc graph.
8. **“Mỗi kho đạt RPO thì trạng thái toàn ứng dụng đúng.”** Recovery points khác nhau có thể tạo lệch order, event, graph và cache.
9. **“Chỉ đo restore trên dữ liệu nhỏ.”** Kết quả không đại diện thời gian khôi phục với dữ liệu thực, index lớn và peak workload.
10. **“Backup có mã hóa là đủ.”** Cần kiểm tra key/KMS còn dùng được ở môi trường DR, tính bất biến, quyền phục hồi và lưu trữ ngoài failure domain.
11. **“Có một diễn tập PASS thì mọi sự cố đều PASS.”** RPO/RTO là mục tiêu theo kịch bản; phải thử lỗi node, region, logic, backup corrupt và restore nhiều hệ.
12. **“RPO thấp tự động đồng nghĩa RTO thấp.”** Log đủ mới nhưng tải/replay dữ liệu lớn có thể khiến restore kéo dài; phải thiết kế hai ngân sách độc lập.

## 18. Bài tập thực hành và tiêu chí hoàn thành

**Bối cảnh:** ứng dụng Java lưu đơn hàng tại MongoDB, cache tại Redis, log sự kiện tại Cassandra và graph quan hệ ở Neo4j. Business owner yêu cầu đơn hàng mới nhất không mất quá 5 phút khi mất cả vùng chính, endpoint tra cứu đơn hàng hoạt động lại trong 30 phút và graph recommendation có thể phục hồi sau 4 giờ.

Thực hiện:

1. **Lập ma trận RPO/RTO** cho bốn kho và các chức năng `orders.create`, `orders.read`, `timeline.read`, `recommendations`. Xác định kho nào là source of truth, kho nào có thể rebuild, và cách đối soát đơn hàng đã được ack.
2. **Vẽ hai dòng thời gian:** sự cố mất một MongoDB node và sự cố xóa nhầm collection. Chỉ ra khi nào replication/failover đủ, khi nào phải restore backup/PITR và lựa chọn điểm trước lỗi.
3. **Thiết kế ngân sách RPO:** đề xuất backup cadence, log/PITR hoặc nguồn replay tương ứng. Giải thích cách xác minh điểm dữ liệu cuối cùng thực sự phục hồi được; phân biệt với timestamp job “SUCCESS”.
4. **Thiết kế ngân sách RTO:** ước lượng thời gian detect, provision, copy, replay, kiểm tra và switch. Nếu restore 90 GB với tốc độ hữu hiệu 150 MB/s, tính thời gian copy tối thiểu và phần thời gian còn lại dành cho các bước khác.
5. **Diễn tập trên môi trường cô lập:** tạo canary/order records và checkpoints có sequence, thử failover, giả lập mất một vùng hoặc mất database test; restore vào môi trường sạch và xác nhận bằng repository Java.
6. **Khôi phục đa kho:** đưa MongoDB về điểm nhất quán; xác định event Cassandra còn thiếu, graph Neo4j cần rebuild và Redis key nào cần invalidation; kiểm tra idempotency khi replay.
7. **Viết smoke test nghiệp vụ:** xác thực, kiểm tra quyền tenant, đọc đơn đã biết, ghi/readback một bản ghi test, kiểm tra timeline và graph với các điều kiện chấp nhận cụ thể.
8. **Viết báo cáo diễn tập:** ghi mốc sự cố, điểm phục hồi, thời gian phục vụ lại, thao tác đã được ack nhưng bị mất (nếu có), các bước có độ trễ lớn nhất và mức PASS/FAIL cho từng mục tiêu.

**Tiêu chí hoàn thành:** phân biệt đúng RPO, RTO và khả năng chịu lỗi; đặt mục tiêu theo chức năng và failure scenario; chọn giải pháp backup/replication/PITR/replay phù hợp đặc tính MongoDB, Redis, Cassandra, Neo4j; chứng minh bằng restore và smoke test thực tế rằng dữ liệu nhất quán, ứng dụng phục vụ lại trong thời gian mục tiêu và các giới hạn còn lại được ghi nhận rõ.
