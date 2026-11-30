# Điều kiện để sử dụng một kho trong vai trò lưu trữ dữ liệu gốc

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập bốn mô hình lưu trữ NoSQL: **document** qua MongoDB, **key-value** qua Redis, **wide-column** qua Cassandra và **graph** qua Neo4j. Mỗi hệ đều có thể ghi và đọc dữ liệu, nhưng **lưu được dữ liệu không đồng nghĩa đã đủ điều kiện làm kho dữ liệu gốc** (*system of record*, *authoritative store*, hoặc *source of truth*) cho một nghiệp vụ.

Ví dụ, một hệ thương mại có thể lưu giỏ hàng tạm thời trong Redis, đơn hàng vào MongoDB, lịch sử tương tác trong Cassandra và graph gợi ý trong Neo4j. Nếu một cache giỏ hàng mất key, người dùng có thể phải tạo lại giỏ. Nếu đơn đã thanh toán bị mất mà không có cách khôi phục, hậu quả hoàn toàn khác. Nếu Neo4j lưu quan hệ sở hữu tài sản độc nhất, graph đó lại có yêu cầu độ bền cao hơn graph chỉ dùng để gợi ý.

Đề bài của chương **Độ bền và vòng đời** không phải “cơ sở dữ liệu nào nhanh nhất?”, mà là **khi nào một kho được quyền ra quyết định cuối cùng và phải chịu trách nhiệm lưu giữ trạng thái không thể tái tạo từ nơi khác**.

Sau bài học, bạn cần phân biệt nguồn dữ liệu gốc với cache, replica, projection và backup; giải thích ý nghĩa của ACK khi ghi, RPO/RTO và retention; đánh giá từng loại NoSQL theo bất biến nghiệp vụ và khả năng khôi phục; đồng thời xây dựng ranh giới Java có idempotency và xử lý kết quả ghi chưa xác định.

## 1. Kho dữ liệu gốc là một vai trò, không phải tên một sản phẩm

**Kho dữ liệu gốc** là nơi chứa trạng thái hoặc sự kiện mà hệ thống công nhận là **có thẩm quyền** cho một miền nghiệp vụ. Nếu hai nơi trả dữ liệu mâu thuẫn, kiến trúc phải biết quyết định ở đâu là đúng, thứ tự khôi phục thế nào và bên nào có thể bị xây dựng lại.

~~~text
                        Java Order Service
                                |
                      quyết định đơn hàng
                                |
                                v
                       MongoDB: Order
                     authoritative record
                                |
                      outbox / durable event
                  +-------------+-------------+
                  |             |             |
                  v             v             v
              Redis cache   Cassandra      Neo4j graph
              OrderView     read model      projection
                  |             |             |
                  +---- có thể rebuild từ nguồn ----+
~~~

Sơ đồ trên là **một phương án**, không phải quy tắc bắt buộc. Cassandra có thể giữ sự kiện gốc nếu đó là nguồn không thể tái tạo; Neo4j có thể là nguồn gốc cho quan hệ sở hữu được ghi trực tiếp; Redis có thể làm nguồn của session ngắn hạn nếu mất session là một hậu quả được chấp nhận.

| Vai trò | Nếu dữ liệu ở đó mất | Có phải nơi ra quyết định cuối cùng? |
| --- | --- | --- |
| **Nguồn gốc** | Phải phục hồi từ bản backup/log có thẩm quyền hoặc chịu mất mát đã được phê duyệt | Có, trong phạm vi miền được giao |
| **Replica** | Có thể phục vụ failover nhưng cùng nhận lỗi ghi/xóa; không phải backup độc lập | Tùy giao thức và vai trò replica |
| **Cache** | Thường xóa rồi tạo lại từ nguồn chính | Không, nếu kiến trúc quy định là cache |
| **Projection/read model** | Rebuild từ dữ liệu/sự kiện gốc nếu nguồn còn đầy đủ | Không được tự ghi đè trạng thái gốc |
| **Backup/PITR** | Bản phục hồi tại thời điểm xác định; cần thử restore | Không phải nguồn đang phục vụ |
| **Event log gốc** | Mất event có thể mất khả năng tái dựng toàn bộ trạng thái | Có thể là nguồn, nếu đáp ứng yêu cầu lưu bền và replay |

### 1.1. Quyền sở hữu phải được xác định theo miền dữ liệu

Không nhất thiết toàn ứng dụng chỉ có một kho gốc. **Order Service** có thể quyết định trạng thái đơn hàng, **Inventory Service** quyết định số tồn có thể giữ chỗ và **Identity Service** quyết định quyền truy cập. Mỗi miền có thể chọn kho khác nhau, nhưng **một invariant không nên có hai nguồn quyết định ngang hàng mà thiếu giao thức hòa giải**.

Nếu MongoDB trả `PAID` còn Redis cache trả `NEW`, service phải biết Redis có thể trễ và làm mới từ nguồn chính. Nếu cả hai được phép độc lập xác nhận thanh toán, hệ thống đã tạo ra bài toán nhất quán phân tán khó hơn nhiều so với chỉ chọn database.

### 1.2. Viết hợp đồng trước khi lựa chọn công nghệ

~~~yaml
# Mẫu hồ sơ yêu cầu, không phải cấu hình trực tiếp của database.
data_asset: confirmed_order
owner_service: order-service
identity: "(tenantId, orderId)"
authoritative_command: "confirmOrder(operationId)"
durability_ack: "mức xác nhận ghi đã được phê duyệt"
rpo_target: "mức mất dữ liệu tối đa theo kịch bản lỗi"
rto_target: "thời gian phục hồi dịch vụ mục tiêu"
retention: "thời hạn lưu dữ liệu và ngoại lệ"
deletion: "soft delete, hard delete, legal hold, backup"
recovery_owner: "nhóm chịu trách nhiệm restore"
audit: "truy vết quyết định và người thực hiện"
~~~

Đây là **hợp đồng nghiệp vụ–vận hành**. Nó chỉ thực sự hữu ích khi có người chịu trách nhiệm xác nhận các mục tiêu, chứng cứ thử nghiệm và quy trình theo dõi. Nếu chưa biết owner, mức chịu mất dữ liệu hay cách restore, việc chọn MongoDB/Redis/Cassandra/Neo4j mới chỉ là chọn cách lưu bytes.

## 2. Hiểu đúng ý nghĩa của ACK khi ghi

Một lời gọi Java như `insertOne()`, `SET`, `session.execute()` hay `executeWrite()` trả về thành công theo **ngữ nghĩa xác nhận của server và cấu hình đang dùng**. Không thể suy rằng dữ liệu chắc chắn đã an toàn trước mọi lỗi của đĩa, node, vùng mạng và thao tác nhầm.

~~~text
Java gửi command
       |
       v
Server tiếp nhận và xử lý
       |
       v
Log/journal/WAL/commitlog/AOF (tùy công nghệ)
       |
       v
Mức ghi bền theo cấu hình (tùy thiết bị/fsync)
       |
       v
Replica/quorum/consensus nếu thao tác yêu cầu
       |
       v
ACK quay về Java
       |
       v
API nói "đã xác nhận" với người dùng
~~~

Sơ đồ là **mô hình tư duy**, không phải thứ tự xử lý vật lý cố định cho cả bốn hệ; journal, replication và xác nhận có thể xen kẽ theo thuật toán riêng. Câu hỏi đúng là: **sau khi ACK đã trả, những loại sự cố nào có thể vẫn khiến dữ liệu biến mất?**

### 2.1. Năm mức bằng chứng không được nhầm lẫn

| Trạng thái | Biết chắc điều gì? | Điều chưa chứng minh |
| --- | --- | --- |
| **Request đã gửi** | Java đã truyền lệnh | Server nhận/commit hay chưa |
| **Server đã tiếp nhận** | Lệnh hợp lệ đến server | Đã bền hoặc replicate hay chưa |
| **ACK theo policy** | Được xác nhận đúng write concern/consistency/transaction policy | Khả năng phục hồi ngoài failure model |
| **Có backup** | Có một điểm phục hồi theo quy trình | Các ghi sau điểm đó có thể khôi phục hay không |
| **Restore được kiểm thử** | Một quy trình phục hồi cụ thể đã hoạt động với dữ liệu thử | Không còn bất kỳ rủi ro mất dữ liệu tương lai nào |

**Replication không thay thế backup**. Lệnh xóa nhầm có thể được phân phối đến mọi replica nhanh chóng. Một replica khỏe có thể chỉ là một bản sao rất chính xác của dữ liệu đã bị xóa sai.

### 2.2. Mất phản hồi sau commit

~~~text
Java client                          Data store
    |         WRITE order#91            |
    | --------------------------------> |
    |                                    | commit thành công
    |               ACK                  |
    | <---------------- X mất mạng ------ |
    |
    | Timeout: không biết commit đã xảy ra chưa.
~~~

Đây là **kết quả chưa xác định** (*indeterminate outcome*), không mặc nhiên là ghi thất bại. Nếu Java tạo ID mới khi retry, có thể tạo hai đơn. Nguồn gốc phải có cách tra cứu quyết định theo `operationId` hoặc khóa nghiệp vụ ổn định, và cơ chế ngăn ghi trùng trong cùng ranh giới phù hợp.

Một API xác nhận thanh toán nên phân biệt **`Committed`, `Rejected` và `Indeterminate`** thay vì ép mọi timeout về `false`, `Optional.empty()` hoặc HTTP 404.

## 3. RPO, RTO: mục tiêu phải gắn với kịch bản lỗi

- **RPO — Recovery Point Objective:** mức mất dữ liệu tối đa chấp nhận được khi phục hồi, thường biểu diễn theo khoảng thời gian từ điểm dữ liệu phục hồi được tới lúc sự cố.
- **RTO — Recovery Time Objective:** thời gian mục tiêu để khôi phục dịch vụ/khả năng nghiệp vụ sau sự cố.

~~~text
14:00                         14:05                         14:20
backup/recovery point         xảy ra sự cố                  phục vụ trở lại
     |<--- 5 phút ghi có thể cần tái dựng --->|
                                   |<------- 15 phút ------->|
~~~

Trong ví dụ, nếu chỉ khôi phục được backup tại 14:00 và không có log nào khác, các ghi từ 14:00–14:05 có nguy cơ mất, còn downtime 15 phút. Nếu backup cũng nằm trong vùng bị mất, hậu quả lớn hơn. Vì thế không viết “RPO bằng 0” mà **không nêu phạm vi sự cố**.

### 3.1. “Không mất ghi đã ACK” cần điều kiện nào?

Để đặt mục tiêu không mất các quyết định đã xác nhận trước **một tập sự cố xác định**, cần chứng minh:

1. **Acknowledgement policy**: ghi journal/log, số replica hoặc quorum tham gia.
2. **Failure domains độc lập**: process, node, đĩa, availability zone, region, tài khoản cloud.
3. **Replication và failover**: election, rollback, async replication gap và những trường hợp thiếu quorum.
4. **Backup/PITR**: điểm phục hồi, cửa sổ log, checksum, quyền/khóa giải mã và restore.
5. **Thử nghiệm dữ liệu**: sau khi gây lỗi, đối chiếu tất cả command ID đã trả `Committed`.

Không suy `RF=3 ⇒ RPO=0 trong mọi trường hợp` hay `w=majority ⇒ không mất dữ liệu trước mọi lỗi`. Mọi cam kết đều chỉ đúng theo cấu hình, phiên bản, storage và failure model.

### 3.2. Phân loại dữ liệu theo hậu quả

| Dữ liệu | Nếu mất hoặc sai | Yêu cầu đối với nguồn gốc |
| --- | --- | --- |
| Đơn hàng đã thanh toán | Mất nghĩa vụ và lịch sử giao dịch | Quyết định bền, unique/idempotency, backup, đối soát |
| Số lượng tồn đã giữ chỗ | Oversell, giữ chỗ lặp | Conditional write/transaction, recovery invariant |
| Giỏ hàng tạm | Người dùng phải tạo lại | Mức mất dữ liệu có thể được chấp nhận theo hợp đồng |
| Nội dung gợi ý | Chất lượng hiển thị giảm | Có thể tái dựng projection từ sự kiện nguồn |
| Nhật ký kiểm toán bắt buộc | Thiếu bằng chứng pháp lý/vận hành | Retention, audit, archive, bảo vệ khỏi sửa/xóa và phục hồi |

Những mục tiêu RPO/RTO cụ thể không nên bịa từ tên công nghệ. Chúng cần được thống nhất với chủ sở hữu dữ liệu, nghiệp vụ và nhóm vận hành.

## 4. Tiêu chuẩn phê duyệt một kho làm nguồn dữ liệu gốc

Một datastore cần vượt qua **điều kiện kiểm chứng được** chứ không chỉ có biểu đồ throughput đẹp.

| Nhóm điều kiện | Câu hỏi cần trả lời | Bằng chứng yêu cầu |
| --- | --- | --- |
| **Owner và quyền quyết định** | Ai được tạo/sửa/xóa, ai thắng khi hai nơi mâu thuẫn? | Domain contract, owner, ranh giới command |
| **Độ bền của ACK** | Sau success, mất node/vùng có thể mất bao nhiêu ghi? | Write policy, thử crash/failover |
| **Backup độc lập** | Có thể phục hồi trước lỗi logic hoặc mất toàn cluster? | Backup policy, PITR khi hỗ trợ, restore drill |
| **RPO/RTO** | Đạt mục tiêu cho từng failure scenario không? | Thời gian và số liệu restore thực đo |
| **Bất biến** | Có chặn trùng ID, mất cập nhật, oversell không? | Unique/CAS/transaction/LWT test |
| **Retention/lifecycle** | Có TTL, eviction hoặc purge ngoài ý muốn không? | Chính sách và cấu hình đã xác minh |
| **Tương thích lâu dài** | Thay JDK, driver, schema, serializer có đọc dữ liệu cũ được không? | Migration và round-trip tests |
| **Bảo mật và tuân thủ** | Tenant isolation, ACL, encryption, deletion, audit? | IAM/KMS/audit, kiểm thử phân quyền |
| **Vận hành** | Ai cảnh báo disk, replication lag, backup age và repair? | Dashboard, on-call, runbook |
| **Quy mô và chi phí** | Giữ dữ liệu tới hết hạn có vượt khả năng storage/tải không? | Benchmark, capacity và cost model |

Nếu một mục bắt buộc chưa có đáp án, kho đó **chưa được phê duyệt làm nguồn gốc** cho loại dữ liệu quan trọng tương ứng, dù tất cả thao tác đọc/ghi hiện tại đều chạy được.

### 4.1. Những câu hỏi thực tiễn

- Sau ACK, bao nhiêu bản sao và thiết bị đã có bằng chứng ghi theo chính sách?
- Client timeout sau commit thì dùng **operation ID** nào để tra lại?
- Nếu người vận hành xóa nhầm collection/keyspace/graph, phục hồi trước điểm xóa bằng cách nào?
- Backup có tách failure domain và quyền quản trị khỏi cluster chính không?
- Khi khôi phục snapshot cũ, những yêu cầu xóa hợp lệ sau snapshot được áp dụng trở lại thế nào?
- Nếu ứng dụng Java mới không đọc được dữ liệu do codec cũ ghi, kế hoạch chuyển đổi là gì?

## 5. Nhân bản, backup, snapshot và PITR là những lớp khác nhau

~~~text
                   Lệnh xóa nhầm
                          |
                          v
                    Primary/Leader
                     /          \
                    v            v
                Replica A    Replica B
                     \          /
                    đều có thể đã nhận xóa

                   Backup độc lập
                          |
                          v
                 phục hồi trước khi xóa
~~~

**Replication** giúp chịu một số lỗi node và phục vụ failover; nó thường nhân bản luôn những lỗi logic hợp lệ về cú pháp. **Backup** lưu trạng thái ở một mốc; **PITR** có thể phục hồi tới mốc chi tiết hơn nếu sản phẩm/cấu hình và log cho phép. Không mặc định mọi NoSQL đều có cùng cơ chế PITR hay hỗ trợ ở mọi edition.

Một chiến lược backup cho kho gốc cần:

1. Lịch backup tự động và cảnh báo khi thất bại/quá tuổi.
2. Dữ liệu backup tách khỏi failure domain chính, có chính sách bảo vệ xóa.
3. Mã hóa, quản lý và **khả năng khôi phục khóa giải mã**.
4. Metadata, schema, index/constraint, log và cấu hình cần thiết để restore.
5. Diễn tập restore vào môi trường sạch, đo RPO/RTO và xác minh dữ liệu **theo ID/decision**.
6. Chính sách lưu giữ và xóa backup phù hợp pháp lý, privacy và recovery.

### 5.1. Backup “đã tạo xong” chưa đủ

Snapshot có thể thiếu log, schema, mật khẩu giải mã hoặc cấu hình replica. Một restore có thể khởi động được database nhưng thiếu constraint hay khiến Java driver mới không đọc được kiểu dữ liệu cũ. Phải thử:

- ID đã được xác nhận gần thời điểm lỗi có xuất hiện sau restore không?
- Có giữ invariant không trùng `orderId`, không mất lịch sử thanh toán không?
- Index/constraint và version server/JDK/driver dùng để phục hồi có tương thích không?
- Khi phát lại outbox, consumer có **dedupe** để tránh gửi email/thu tiền hai lần không?
- Các quyết định xóa hợp lệ có được phát lại để không hồi sinh dữ liệu cá nhân không?

## 6. Vòng đời: tạo, cập nhật, archive, hết hạn và xóa

Kho dữ liệu gốc có thể cần lưu vài phút hoặc nhiều năm. “Nguồn gốc” không đồng nghĩa “giữ vĩnh viễn”: quan trọng là **dữ liệu chỉ được loại bỏ theo chính sách có chủ đích và có bằng chứng**.

~~~text
CREATE --> ACTIVE --> UPDATED --> CLOSED --> ARCHIVED --> PURGED
               |                    |          |
               |                    v          v
          Version/audit         Legal hold?   Backup/log policy
                                   |
                              tạm dừng xóa
~~~

### 6.1. TTL có thể làm mất dữ liệu gốc

- **Redis:** key có thể hết TTL; policy eviction có thể loại key khi áp lực bộ nhớ, đôi khi trước TTL.
- **MongoDB:** TTL index có thể tự dọn document sau thời hạn; việc xóa không chính xác tuyệt đối tại đúng giây hết hạn.
- **Cassandra:** TTL làm giá trị hết hiệu lực và tạo tombstones; dọn vật lý liên quan compaction/repair.
- **Neo4j:** property `expiresAt` không đồng nghĩa node/relationship tự biến mất; cần quy trình xóa theo hợp đồng ứng dụng.

TTL phù hợp cho session/cached data nếu mất key là hành vi được phép. Không nên cho một collection đơn hàng nguồn gốc kế thừa TTL “7 ngày” từ một ví dụ cache hoặc một cấu hình định dạng chung mà không đánh giá retention.

### 6.2. Soft delete, hard delete và archive

| Trạng thái | Ý nghĩa | Điều phải xử lý |
| --- | --- | --- |
| **Active** | Dữ liệu hiện hành | Quyền sửa, version, audit |
| **Soft-deleted** | Không phục vụ bình thường nhưng còn record | Có cho phục hồi không, query/index có loại ra không |
| **Archived** | Chuyển lưu trữ lâu dài/ít truy cập | Định dạng, khóa giải mã, khả năng đối chiếu |
| **Purged** | Xóa khỏi kho theo chính sách | Replica, cache, projection, backup và restore |
| **Legal hold** | Tạm dừng xóa theo căn cứ hợp lệ | Phê duyệt, thời hạn, kiểm toán |

Không được tuyên bố “đã xóa dữ liệu hoàn toàn” chỉ vì `DELETE` thành công ở nguồn chính. Backup và projection có thể vẫn chứa thông tin cũ; nếu restore backup cũ, phải áp dụng lại các quyết định xóa hoặc cơ chế kiểm soát tương đương.

Với Cassandra, cần quản lý **tombstone và repair** trước khi điều chỉnh thời gian giữ tombstone; nếu một replica offline lâu và tombstone bị loại quá sớm, dữ liệu đã xóa có thể xuất hiện trở lại. Không tự giảm `gc_grace_seconds` khi chưa có kế hoạch repair được kiểm chứng.

### 6.3. Bytes còn trên đĩa nhưng không đọc được vẫn là rủi ro mất dữ liệu

Nguồn gốc dài hạn phải có quy ước ổn định cho UUID, money/`BigDecimal`, timestamp, timezone, enum và serializer. Khi đổi Java class, dependency, JDK hoặc driver, phải có migration plan và round-trip tests với **dữ liệu từ những phiên bản cũ**.

Một backup chỉ giải mã bằng codec đã bị xóa khỏi hệ thống có thể không phục vụ được mục tiêu khôi phục. Cần lưu thông tin phiên bản/schema và kiểm thử restore bằng runtime thực tế sẽ sử dụng.

## 7. Độ bền không sửa được một invariant nghiệp vụ bị vi phạm

Một datastore có thể replicate và backup chính xác **một trạng thái sai**. Ví dụ:

~~~text
Client A đọc available = 1
Client B đọc available = 1

A ghi available = 0 và xác nhận một đơn.
B ghi available = 0 và xác nhận một đơn.

Nguồn lưu bền available = 0, nhưng đã bán 2 đơn cho 1 món.
~~~

Điều kiện làm nguồn gốc cần có **unique constraints, conditional write/CAS, transaction hoặc LWT** theo phạm vi hỗ trợ, kết hợp idempotency. Cần phân biệt:

- **Không có dữ liệu**: NotFound theo kết quả đọc phù hợp.
- **Có dữ liệu nhưng version khác**: conflict, có thể cần đọc lại và đánh giá business rule.
- **Đã có chính operation ID trước đó**: trả lại quyết định đã commit, không thực hiện lần hai.
- **Timeout hoặc không đủ quorum**: có thể là `Indeterminate`, không tự biến thành `Rejected`.

Không có transaction ACID mặc định xuyên MongoDB, Redis, Cassandra và Neo4j chỉ vì Java gọi các repository trong cùng method. Quyền quyết định cuối cùng cần nằm tại **một ranh giới atomic hoặc cơ chế phối hợp có thể chứng minh được**.

## 8. MongoDB trong vai trò nguồn document/aggregate

MongoDB có BSON document, index, unique constraints, replica set, sharded cluster và transaction trong phạm vi tính năng/cấu hình được hỗ trợ. Nó có thể phù hợp làm nguồn đơn hàng nếu được vận hành theo yêu cầu độ bền, không chỉ dùng một connection string hợp lệ.

### 8.1. Write concern, journal và read concern

Những điều cần xác minh:

1. Deployment là standalone, replica set hay sharded; số voting members, failure domains và trạng thái của primary.
2. **Write concern** cho quyết định quan trọng; `w: "majority"` cho mức xác nhận majority theo semantics MongoDB.
3. **Journal/storage** và các tùy chọn liên quan đến mức bền majority acknowledgement trong phiên bản và cấu hình thực tế.
4. **Read preference/read concern** cho yêu cầu đọc sau ghi; `majority` read concern không tự đồng nghĩa mọi đọc linearizable.
5. Backup/PITR, oplog retention, restore indexes và nhất quán của toàn deployment khi sharding.

Java Sync Driver ví dụ:

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

// baseOrders là MongoCollection<Document> được cấu hình sẵn.
MongoCollection<Document> durableOrders =
    baseOrders.withWriteConcern(
        WriteConcern.MAJORITY.withJournal(true));

// Chỉ là chính sách ACK minh họa; phải xác minh tính khả dụng,
// hiệu lực của journal và failure model trên server thực.
~~~

Write concern mạnh hơn có thể làm tăng độ trễ hoặc tạm không ghi được khi thiếu majority. `j: true` và cách server xử lý journal cần đối chiếu phiên bản/storage; đoạn code **không chứng minh RPO=0 dưới mọi sự cố**.

### 8.2. Unique identity và idempotency

~~~javascript
db.orders.createIndex(
  { tenantId: 1, orderId: 1 },
  { unique: true, name: "order_identity" }
);
~~~

Java có thể ghi:

~~~java
import org.bson.Document;

Document order = new Document("tenantId", command.tenantId())
    .append("orderId", command.orderId().toString())
    .append("operationId", command.operationId().toString())
    .append("status", "CONFIRMED")
    .append("version", 1L);

durableOrders.insertOne(order);
~~~

`command` là DTO do ứng dụng định nghĩa. Nếu nhận **duplicate key**, phải đọc lại và so sánh quyết định hiện hữu, **không tự cho rằng đó là thành công của chính request**. Nếu operation ID cần duy nhất trên nhiều order ID, unique index `(tenantId, orderId)` chưa bảo vệ được điều đó; cần thêm unique constraint/ledger quyết định theo operation ID trong đúng scope.

Nếu mất ACK sau commit, không tạo ID mới. Đối soát theo cùng operation ID với mức đọc thích hợp. Với workflow nhiều document, transaction chỉ bảo vệ những thao tác MongoDB nằm **trong transaction**, không tự bảo vệ ghi Redis hoặc gọi payment gateway bên ngoài.

### 8.3. Hệ quả vòng đời và phục hồi

Replica set không bảo vệ đủ trước lệnh xóa nhầm đã replicate. Nguồn gốc MongoDB cần backup snapshot/PITR theo khả năng triển khai và **restore drill**; trong sharded cluster cần xét metadata và consistency giữa các shard. TTL index phù hợp với tài liệu hết hạn có chủ đích, không tự áp dụng cho mọi document gốc. **Oplog có cửa sổ lưu giữ hữu hạn**, không phải backup vĩnh viễn.

Kết luận: MongoDB có thể là nguồn phù hợp cho document/aggregate khi **ACK, invariant, topology, backup và restore** đáp ứng hợp đồng, nhưng không mặc định an toàn tuyệt đối chỉ vì bật replication.

## 9. Redis: từ cache đến nguồn gốc có điều kiện

Redis hỗ trợ String, Hash, List, Set, Sorted Set và Stream. Nó đặc biệt thuận tiện cho cache/session, nhưng **có thể làm nguồn có thẩm quyền cho dữ liệu vòng đời phù hợp** nếu mức mất dữ liệu, persistence, memory và failover được kiểm chứng.

### 9.1. RDB, AOF, replication và cửa sổ mất dữ liệu

| Cơ chế | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| **RDB snapshot** | Lưu trạng thái theo mốc | Ghi sau snapshot có thể mất nếu không có nguồn recovery khác |
| **AOF** | Nhật ký thao tác có thể replay | Fsync/rewrite và failure model quyết định mức bền |
| `appendfsync everysec` | Thường cân bằng I/O với tần suất sync | Không hứa chính xác tối đa 1 giây mất dữ liệu trước mọi sự cố |
| `appendfsync always` | Yêu cầu sync thường xuyên hơn | Tăng latency; không tự tạo quorum/consensus |
| **Primary–replica async** | Giúp failover và khả năng đọc ở bản sao | Một số ghi đã ACK vẫn có thể mất khi failover |
| **Sentinel/Cluster** | Quản lý topology, failover, hash slot | Không biến các lệnh multi-key thành transaction bền xuyên mọi node |
| `WAIT` / cơ chế xác nhận replica | Có thể tăng bằng chứng replica đã nhận ghi | Không tạo bảo đảm consensus không thể mất ghi |

Redis có thể đạt mục tiêu của một **session có thể mất và yêu cầu đăng nhập lại**, nhưng không mặc nhiên đạt yêu cầu “mọi lệnh thanh toán ACK phải được khôi phục sau mất cả AZ”.

### 9.2. TTL và memory eviction là điều kiện loại trừ quan trọng

Nếu Redis áp dụng policy **eviction**, key có thể bị loại vì áp lực RAM. Nếu dùng `noeviction`, server không tự loại key theo chính sách đó, **nhưng lệnh ghi có thể thất bại khi hết bộ nhớ**. Key có TTL cũng tự hết hiệu lực theo chính sách đã đặt.

Các phép kiểm tra vận hành minh họa:

~~~text
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET maxmemory-policy
INFO persistence
INFO replication
~~~

Một số managed service hạn chế những lệnh này; khi đó cần lấy thông tin từ control plane hoặc metric tương ứng. Các lệnh trên chỉ để **xem cấu hình**, không phải lời khuyên thay đổi production trực tiếp.

Redis có thể được xét làm nguồn nếu: mất dữ liệu trong phạm vi đã chấp nhận; AOF/RDB/backup được thử restore; TTL/eviction đúng hợp đồng; atomic operations/idempotency bảo vệ invariant; topology failover được kiểm thử; capacity đủ đáp ứng vòng đời dữ liệu.

Nếu dữ liệu gốc **không được phép biến mất sau ACK** nhưng replication/persistence đang dùng không chứng minh được điều đó trong failure scenario yêu cầu, nên giữ Redis là **cache/projection** và chọn nguồn gốc đáp ứng điều kiện.

## 10. Cassandra: commit log, replica, consistency và vòng đời tombstone

Cassandra tổ chức dữ liệu theo partition, phân bố replica theo replication strategy, và cho phép chọn **consistency level** theo statement. Đường ghi đi qua cơ chế **commit log và memtable**, sau đó dữ liệu được flush thành SSTables. Điều kiện ghi bền thực tế còn phụ thuộc cấu hình đồng bộ commit log, số replica xác nhận, topology, thiết bị lưu trữ và failure model.

### 10.1. Đừng coi replication factor là bằng chứng đầy đủ

Ví dụ một keyspace có replication factor `RF = 3` và thao tác ghi dùng `LOCAL_QUORUM`. Điều này không trả lời hết:

- Ba bản sao nằm trong datacenter/availability zone nào, mức độc lập failure domain ra sao?
- Driver có cấu hình **local datacenter** đúng với cách đặt replica không?
- Cơ chế đồng bộ commit log, lưu bền xuống thiết bị và phục hồi node được vận hành như thế nào?
- Replica bị offline lâu có được repair trước khi tombstone hết thời gian bảo vệ không?
- Cùng một partition có nhiều writer đồng thời thì dữ liệu hội tụ theo quy tắc nào?
- Nếu client timeout, có biết ghi đã được replica nào nhận hay không?

`QUORUM` của Cassandra cho các ghi/đọc thường **không đồng nghĩa linearizable transaction tổng quát**. Dù quorums giao nhau, thao tác **read–modify–write** vẫn có race nếu ứng dụng tự đọc giá trị rồi ghi đè mà không dùng điều kiện phù hợp.

### 10.2. LWT cho một quyết định có điều kiện

Ví dụ CQL cho decision record:

~~~sql
CREATE TABLE order_decision_by_id (
    tenant_id    text,
    order_id     uuid,
    operation_id uuid,
    status       text,
    created_at   timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Để tránh hai request cùng tạo một quyết định theo `(tenantId, orderId)`, có thể dùng:

~~~sql
INSERT INTO order_decision_by_id
  (tenant_id, order_id, operation_id, status, created_at)
VALUES (?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

Java Driver dòng 4.x minh họa:

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

// session: CqlSession đã cấu hình đúng keyspace và local DC.
PreparedStatement insertDecision = session.prepare(
    "INSERT INTO order_decision_by_id " +
    "(tenant_id, order_id, operation_id, status, created_at) " +
    "VALUES (?, ?, ?, ?, ?) IF NOT EXISTS"
);

var statement = insertDecision.bind(
    command.tenantId(),
    command.orderId(),
    command.operationId(),
    "CONFIRMED",
    command.createdAt()
).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
 .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

Row result = session.execute(statement).one();
if (result == null) {
    throw new IllegalStateException("Missing conditional-write result");
}
boolean applied = result.getBoolean("[applied]");
if (!applied) {
    // Bản ghi đã có hoặc điều kiện không còn đúng.
    // Đọc/đối soát operationId, không tự coi đây là thành công.
}
~~~

`command` là DTO của ứng dụng. `LOCAL_QUORUM` và `LOCAL_SERIAL` chỉ là lựa chọn minh họa; phải chọn theo topology, replica placement và ranh giới nhất quán yêu cầu. LWT có thêm chi phí phối hợp/latency, nên không dùng vô điều kiện cho mọi event append.

**Giới hạn của ví dụ:** khóa chính trên `(tenant_id, order_id)` không ngăn một `operationId` bị dùng cho hai order khác nhau. Nếu invariant yêu cầu operation ID duy nhất theo tenant, cần một thiết kế decision ledger/khóa khác và ranh giới ghi được chứng minh. Nếu LWT timeout, kết quả có thể **chưa xác định với client**; không gửi một command mới với UUID khác chỉ vì chưa thấy ACK.

### 10.3. Tombstone, TTL, repair và restore

Trong Cassandra, TTL và xóa tạo tombstones để các replica biết dữ liệu đã hết hiệu lực. Compaction, repair, thời gian giữ tombstone và node bị cô lập tương tác với nhau. Nếu replica không nhận xóa rồi quay lại sau khi dấu xóa đã bị loại không an toàn, dữ liệu có thể **xuất hiện lại**.

Một kho Cassandra làm nguồn gốc cần:

1. Thiết kế **partition key, clustering và kích thước partition** theo access pattern, tránh hot/wide partitions.
2. Xác định **retention và TTL** trước khi chọn cách partition dữ liệu sự kiện.
3. Theo dõi commit log, disk, compaction, tombstone, repair, replication health và các lỗi `Unavailable`/timeout.
4. Lập kế hoạch backup/snapshot phân tán và khả năng khôi phục schema/keyspace/SSTables, metadata cần thiết, không coi một snapshot của một node là toàn bộ backup nhất quán.
5. Thử mất node, mất availability zone, phục hồi cluster và kiểm tra command IDs đã được xác nhận.
6. Xác định rõ invariant nào cần LWT và invariant nào nằm ngoài phạm vi một partition cần một nguồn quyết định khác.

**Kết luận:** Cassandra có thể làm nguồn cho lượng lớn event/dữ liệu phân tán khi consistency level, commit-log durability, repair, retention và restore được kiểm chứng. Nếu nghiệp vụ cần transaction phức tạp xuyên nhiều partition, không thể khắc phục chỉ bằng việc tăng replication factor.

## 11. Neo4j: khi quan hệ đồ thị là dữ liệu có thẩm quyền

Neo4j lưu **node, relationship và property**. Nếu graph chỉ được tạo từ MongoDB/Cassandra events để phục vụ đề xuất sản phẩm, nó là **projection có thể rebuild**. Nếu quan hệ `OWNS` giữa một tài khoản và tài sản chỉ được ghi tại Neo4j và có hiệu lực pháp lý/nghiệp vụ, graph có thể là **nguồn gốc** nhưng phải đáp ứng yêu cầu transaction, phục hồi và audit tương ứng.

### 11.1. Ranh giới transaction và constraint

Cần đối chiếu theo phiên bản, edition và topology:

- Transaction commit và transaction logs bảo vệ dữ liệu như thế nào khi crash?
- Nếu chạy cluster, nhóm node nào có quyền xác nhận ghi khi mạng bị chia cắt?
- Unique constraints bảo vệ định danh node hay quyền sở hữu nào?
- Một thao tác sửa node và relationship cần nằm trong **cùng transaction** hay nhiều workflow?
- Backup và restore có phục hồi cả schema, index/constraint, node và relationship không?
- Xóa node làm thay đổi những quan hệ nào, có cần tombstone nghiệp vụ hoặc audit không?

Ví dụ unique constraint cho `Order`:

~~~cypher
CREATE CONSTRAINT order_key_unique IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.id) IS UNIQUE;
~~~

Constraint bảo vệ tính duy nhất của định danh theo phạm vi thuộc tính, **không tự bảo đảm tất cả bất biến liên quan tới nhiều node/relationship**. Các bất biến phức tạp cần transaction/Cypher và kiểm thử cạnh tranh phù hợp.

### 11.2. Java Driver và callback có thể chạy lại

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Values;
import java.util.UUID;

String createOrderNode(Driver driver, String tenantId, UUID orderId) {
    try (var session = driver.session()) {
        return session.executeWrite(tx -> {
            var record = tx.run(
                "MERGE (o:Order {tenantId: $tenantId, id: $orderId}) " +
                "ON CREATE SET o.status = 'CONFIRMED' " +
                "RETURN o.id AS id",
                Values.parameters(
                    "tenantId", tenantId,
                    "orderId", orderId.toString()
                )
            ).single();
            return record.get("id").asString();
        });
    }
}
~~~

`driver` đã được khởi tạo và quản lý vòng đời; đoạn mã chỉ minh họa một node quyết định. `executeWrite` là managed transaction; với lỗi transient được driver coi là retryable, **transaction callback có thể được thực thi lại**. Không thực hiện gọi thanh toán, gửi email hoặc cập nhật kho khác bên trong callback nếu không có cơ chế chống lặp.

`MERGE` cộng constraint có thể hỗ trợ tìm/tạo một node theo định danh, nhưng không đồng nghĩa logic create-only được bảo đảm cho mọi trạng thái. Phải kiểm tra dữ liệu đã có và `operationId` nếu request được replay. Nếu response bị mất sau commit, cần hỏi lại theo khóa/decision record, không tạo node bằng ID mới.

### 11.3. Backup graph phải kiểm tra cả quan hệ

Graph đã replicate vẫn có thể bị xóa sai trên các bản sao. Một bản backup có node count gần đúng nhưng mất `[:OWNS]` hoặc sai constraint **không khôi phục được invariant nghiệp vụ**. Restore drill cần kiểm tra:

- Node và relationship có cardinality, thuộc tính, direction và định danh đúng.
- Unique constraints, indexes và các truy vấn traversal thiết yếu hoạt động lại.
- Version Neo4j/driver, transaction logs và tài nguyên vận hành phù hợp.
- Các event bị phát lại từ graph sau phục hồi không tạo side effect trùng.

Bookmarks hỗ trợ một số yêu cầu **causal consistency/read-your-writes** nhưng **không thay thế backup, write durability hoặc transaction**. Chúng cũng không tự bảo đảm Cassandra/Redis projection đã theo kịp graph.

## 12. Ma trận so sánh để chọn vai trò nguồn dữ liệu

| Tiêu chí | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| **Mô hình tự nhiên** | Document/aggregate | Key-value và cấu trúc trong bộ nhớ | Wide-column theo partition/access pattern | Node/relationship |
| **Cơ chế durability cần xem** | Write concern, journal, replica set, shard | RDB, AOF, fsync, replication, failover | Commit log, consistency level, replica, repair | Transaction log, commit, cluster/consensus |
| **Bảo vệ invariant** | Unique index, CAS, transaction | Atomic commands, Lua, WATCH; scope hạn chế | LWT/IF, thiết kế khóa; giới hạn transaction | Constraints, transaction, conditional Cypher |
| **Rủi ro tự mất dữ liệu** | TTL index khi được cấu hình | TTL, eviction, async failover và persistence policy | TTL/tombstones/repair, cấu hình retention | Quy trình xóa/backup/retention của ứng dụng |
| **Khôi phục** | Snapshot/PITR theo triển khai, restore index/metadata | AOF/RDB/backup độc lập, thử khôi phục | Backup phân tán, schema và dữ liệu/repair | Restore node/relationship/schema/transaction log |
| **Giới hạn nổi bật** | Document size, shard key, transaction cost | Memory, eviction, failover data loss | Hot partition, LWT scope, repair | Graph traversal/supernode, cluster và transaction scope |
| **Có thể là nguồn khi...** | Aggregate có decision/backup được kiểm chứng | Dữ liệu chịu được mức mất đã xác định và policy được chứng minh | Dữ liệu phân tán lớn với CL/repair/restore phù hợp | Quan hệ graph thực sự có thẩm quyền, transaction/backup đáp ứng |

Không có nhãn tuyệt đối **“MongoDB/Neo4j luôn durable”, “Redis chỉ là cache”, “Cassandra luôn eventually consistent”**. Từng hệ có nhiều cấu hình và failure modes. **Cùng một kho** có thể đủ điều kiện giữ session nhưng không đủ điều kiện giữ quyết định chuyển tiền.

### 12.1. Phép thử nhận diện nguồn gốc

Hãy hỏi:

> Nếu xóa sạch kho này ngay sau khi người dùng nhận thông báo “đã thành công”, ta có thể khôi phục đúng quyết định từ **một nguồn khác đã được xác định và kiểm thử** không?

- **Có, đã test rebuild:** kho đang xét có thể là cache hoặc projection.
- **Không:** nó là ứng viên nguồn gốc, cần tất cả tiêu chí về durability, retention, invariant và recovery.
- **Không rõ:** kiến trúc chưa xác định ownership; chưa nên tuyên bố kho nào là nguồn có thẩm quyền.

Nếu event log giữ sự kiện có thẩm quyền và MongoDB chứa current-state projection có thể rebuild, thì **event log mới có thể là nguồn dữ liệu gốc**; MongoDB vẫn nên backup để giảm RTO nhưng vai trò đã khác.

## 13. Java: hợp đồng command cho một nguồn dữ liệu gốc

Một repository cho quyết định quan trọng không nên gom **thành công, từ chối nghiệp vụ và lỗi kết nối** thành một Boolean. Ví dụ:

~~~java
import java.util.UUID;

record ConfirmOrderCommand(
    UUID operationId,
    UUID orderId,
    String tenantId
) {}

sealed interface ConfirmOutcome
    permits ConfirmOutcome.Committed,
            ConfirmOutcome.Rejected,
            ConfirmOutcome.Indeterminate {

    record Committed(UUID operationId) implements ConfirmOutcome {}
    record Rejected(String reason) implements ConfirmOutcome {}
    record Indeterminate(UUID operationId) implements ConfirmOutcome {}
}

interface AuthoritativeOrderStore {
    ConfirmOutcome confirm(ConfirmOrderCommand command);
    ConfirmOutcome lookupDecision(UUID operationId);
}
~~~

`operationId` phải **giữ nguyên qua mọi retry**. Việc có UUID trong DTO **không tự tạo idempotency**: backend phải lưu được operation ID cùng tác động nghiệp vụ trong ranh giới nhất quán/atomic thích hợp, bảo vệ race giữa hai caller dùng cùng ID và so sánh payload để phát hiện tái sử dụng key với ý định khác.

### 13.1. Quy trình quyết định và đối soát

~~~text
POST /orders/confirm với operationId
             |
             v
Validate actor, tenant, payload, business rules
             |
             v
Tra decision record hiện hữu?
    | Có                      | Chưa có
    v                         v
Trả lại quyết định     Ghi có điều kiện tại nguồn gốc
                                    |
                       +------------+-----------+
                       |                        |
                    Committed                Timeout/Unknown
                       |                        |
                       v                        v
                 Trả kết quả          Reconcile cùng operationId
                                     hoặc trả Indeterminate
~~~

Tra `operationId` trước khi ghi là **chưa đủ** nếu hai request cùng đọc “chưa có”. Cần unique constraint, CAS, transaction hay một cơ chế quyết định tương đương để loại trừ race ở chính điểm ghi.

Khi client gửi lại cùng `operationId` nhưng payload khác, không được tự biến nó thành lệnh mới hợp lệ. Nếu operation ID hết thời hạn dedupe trước khi caller hết khả năng retry, hệ thống có nguy cơ xử lý lần nữa; retention của decision ledger phải khớp vòng đời workflow.

### 13.2. Outbox và các projection từ nguồn có thẩm quyền

~~~text
Transaction ở kho gốc
  +-- cập nhật quyết định Order
  +-- lưu outbox event nếu cùng transaction được hỗ trợ
COMMIT
   |
   v
Outbox publisher (eventId ổn định, có thể retry)
   |
   +--> Redis cache/OrderView
   +--> Cassandra read model
   +--> Neo4j graph projection
   |
   v
Consumer dedupe, có thể replay
~~~

Nếu kho được chọn **không hỗ trợ lưu quyết định và outbox trong cùng ranh giới transaction cần thiết**, phải thiết kế một cơ chế phục hồi khác, ví dụ event log có thẩm quyền, saga hoặc command journal. Không thể gọi bốn API database trong cùng method Java rồi tuyên bố có transaction xuyên kho.

Projection lag không phải mất đơn tại nguồn. Service không nên trả 404 chỉ vì Redis/Cassandra/Neo4j chưa cập nhật, nếu nguồn MongoDB đã xác nhận. Một số API có thể chấp nhận dữ liệu trễ và hiển thị trạng thái “đang đồng bộ”; những API cần quyết định cuối cùng phải hỏi nguồn thẩm quyền.

## 14. Migration và thay đổi kho gốc an toàn

Đổi nguồn có thẩm quyền rủi ro hơn đổi cache: một lỗi có thể tạo hai nguồn cùng ra quyết định mâu thuẫn hoặc làm mất dữ liệu duy nhất.

### 14.1. Các bước expand – migrate – cut over – contract

1. **Expand:** triển khai schema/reader mới có thể đọc dữ liệu cũ nếu cần; xác định rõ cách serialize UUID, thời gian và tiền.
2. **Backfill:** copy dữ liệu lịch sử với checkpoint, checksum và số lượng theo khóa; không chặn hoặc bỏ quên những ghi mới đang đến.
3. **Theo dõi thay đổi sau snapshot:** dùng CDC, event stream, watermark/sequence hoặc tạm đóng băng ghi theo runbook để không mất dữ liệu T+1.
4. **Verify:** đối chiếu tập operation ID, business decisions, tổng dữ liệu, ràng buộc quan hệ và hành vi truy vấn.
5. **Cut over có kiểm soát:** quy định thời điểm writer mới có quyền quyết định; tránh trạng thái hai kho đều nhận quyết định độc lập.
6. **Rollback window:** nếu cần quay lại, kiểm tra dữ liệu/format mới có đọc được bởi code/nguồn cũ không; không giả định rollback server luôn khả thi.
7. **Contract:** chỉ loại nguồn cũ khi đã phê duyệt recovery, retention, backup và đường đối soát.

**Dual write** trực tiếp `write MongoDB; write Neo4j` không tự nguyên tử. Nếu bước một thành công và bước hai lỗi, nguồn gốc phải được xác định rõ để biết sẽ retry bước nào; không được chấp nhận hai kết quả trái ngược một cách ngẫu nhiên.

### 14.2. Restore có thể phát lại side effect

Sau khi khôi phục snapshot, outbox cũ có thể chứa event đã được publish và xử lý trước sự cố. Consumer cần dedupe bằng event ID và có retention đủ dài; thanh toán ngoài hệ thống phải được đối soát theo idempotency key phía provider. **Rollback database không rollback một giao dịch ngân hàng đã hoàn tất.**

Ngoài ra, backup cũ có thể chứa dữ liệu người dùng đã được xóa hợp lệ sau mốc snapshot. Khôi phục phải áp dụng lại quyết định xóa hoặc cơ chế kiểm soát tương đương trước khi đưa bản dữ liệu hồi sinh vào phục vụ.

## 15. Bảo mật và tuân thủ là một phần của độ bền

Nếu backup được lưu bền nhưng không còn khóa giải mã, tổ chức vẫn **không khôi phục được dữ liệu**. Nếu tài khoản vận hành có quyền xóa toàn bộ cluster và backup, nguy cơ mất dữ liệu vượt quá failure model chỉ xét ổ đĩa.

Các yêu cầu:

- **Least privilege**: Java service có quyền đúng collection/keyspace/database/key cần thiết; quyền restore/backup tách biệt khi phù hợp.
- **Encryption**: TLS trên đường truyền, mã hóa dữ liệu và bản sao lưu, quản lý khóa qua KMS/keystore với quy trình phục hồi khóa đã kiểm thử.
- **Tenant isolation**: tenant ID nằm trong key/query/constraint theo mô hình; không chỉ dựa vào UI lọc danh sách.
- **Audit trail**: lưu ai đưa ra quyết định, operation ID, version, thời điểm và lý do, nhưng không log bí mật hay payload nhạy cảm quá mức.
- **Data residency và deletion**: dữ liệu nguồn, backup, archive, log và projection tuân thủ thời hạn/vùng lưu trữ được phê duyệt.
- **Bảo vệ lỗi con người**: cảnh báo xóa hàng loạt, backup chống xóa, phê duyệt migration nguy hiểm, kiểm tra restore định kỳ.
- **Ứng phó sự cố**: khả năng thu hồi credential, thay key, khôi phục từ bản sạch và đối soát những command chưa rõ kết quả.

Một hệ được quảng cáo “durable” về mặt storage nhưng không có chính sách IAM, backup độc lập hoặc khả năng giải mã khi DR có thể **không đạt điều kiện vận hành** để lưu dữ liệu gốc.

## 16. Đo lường và thử nghiệm độ bền

Nên có **ma trận lỗi có kiểm soát** trong staging/topology tương tự production. Không thử cắt mạng, xóa dữ liệu hoặc làm mất quorum ở production khi chưa có phê duyệt, backup và runbook.

| Kịch bản | Điều cần kiểm chứng | Dấu hiệu thất bại |
| --- | --- | --- |
| Crash process ngay sau ACK | Decision đã xác nhận có được khôi phục không? | Đơn “thành công” biến mất |
| Mất một node chứa ghi mới | Failover giữ dữ liệu theo policy? | Rollback vượt RPO đã cam kết |
| Network partition 2+1 | Nhóm nào được xác nhận ghi? | Hai phía cùng xác nhận invariant loại trừ |
| Response mất sau commit | Retry cùng operation ID có chống lặp không? | Tạo hai đơn hoặc thu tiền hai lần |
| Xóa nhầm dữ liệu logic | Restore trước lỗi có thực hiện được không? | Replica khỏe nhưng dữ liệu vẫn bị xóa |
| Backup hỏng/mất quyền | Hệ thống có phát hiện và có dự phòng không? | Chỉ biết lỗi khi thật sự cần restore |
| Restore môi trường sạch | Schema/index/codec/keys có đầy đủ không? | Server chạy nhưng Java không đọc được dữ liệu |
| Redis hết RAM/TTL | Có mất key gốc ngoài chủ ý không? | Record tự biến mất hoặc bị eviction |
| Cassandra replica trở lại muộn | Tombstone/repair có ngăn hồi sinh dữ liệu xóa không? | Record đã xóa xuất hiện lại |
| Neo4j restore graph | Quan hệ/constraint còn đúng không? | Node còn nhưng quan hệ quyền sở hữu sai |
| Schema migration | Dữ liệu cũ còn đọc đúng tiền/ID/thời gian? | Mất precision hoặc không giải mã được |
| Backfill khi vẫn có ghi | Có nhận đủ phần dữ liệu sau watermark không? | Mất order T+1 ở nguồn mới |
| Outbox replay sau restore | Consumer chống event/side effect trùng? | Gửi email/thu tiền lần hai |

### 16.1. Metrics cần có

~~~text
durable_write_latency_p95_p99
write_ack_failures_by_reason
indeterminate_write_total
replication_lag_and_quorum_health
backup_last_success_age
backup_integrity_failures
restore_drill_rpo_rto_observed
outbox_pending_and_oldest_event_age
projection_lag_by_consumer
ttl_expired_and_unexpected_evictions
disk_free_bytes_and_growth_rate
cassandra_repair_and_tombstone_health
mongodb_oplog_window_and_replica_lag
neo4j_transaction_log_and_cluster_health
~~~

Tên metric trên là **mô hình đề xuất**, không phải metric API được mọi sản phẩm cung cấp nguyên văn. Cần map sang server/driver/observability stack đang dùng. Không gắn order ID hay tenant ID thô thành metric label có cardinality rất lớn; dùng trace/log với quyền truy cập và retention phù hợp.

### 16.2. Một bản ghi thử nghiệm có thể kiểm chứng

~~~text
Failure scenario: mất một availability zone
Expected: các command đã ACK theo write policy X còn tồn tại
Observed: số command ID trước/sau + kiểm tra quyết định
Integrity: unique ID, status transition, monetary totals
Recovery: thời gian trở lại phục vụ đọc/ghi
Side effects: không phát sinh payment/email/event trùng
Evidence: cluster config, build/driver, test ID, thời điểm test
Conclusion: PASS hoặc FAIL, với giới hạn đã quan sát
~~~

Diễn tập thành công **không chỉ là các pod chuyển màu xanh**. Phải chứng minh tập quyết định đã được xác nhận **không bị biến mất hoặc đổi nghĩa**, và RPO/RTO thực đo nằm trong mục tiêu.

## 17. Ví dụ quyết định cho một hệ Java nhiều NoSQL

| Dữ liệu | Bất biến/vòng đời | Lựa chọn có điều kiện | Điều cần xác minh |
| --- | --- | --- | --- |
| **Order đã thanh toán** | Không trùng, giữ dài hạn, phục hồi được | MongoDB làm nguồn; Redis cache | Unique/operation ID, write concern, backup/PITR, restore |
| **Phiên đăng nhập** | Tự hết hạn, mất có thể yêu cầu đăng nhập lại | Redis làm nguồn của session | TTL, auth/security, persistence và mức mất chấp nhận |
| **Lịch sử event không thể tái tạo** | Lưu bền, truy xuất dài hạn | Cassandra hoặc log sự kiện gốc phù hợp | RF/CL, commit log, retention, repair/restore |
| **Quan hệ recommendation** | Có thể tạo lại từ event | Neo4j làm projection | Ingestion idempotent, rebuild, độ trễ projection |
| **Quan hệ sở hữu tài sản** | Không được tự biến mất, có audit | Neo4j có thể làm nguồn | Transaction/constraint, backup, audit, migration, DR |

Đây là **đề xuất minh họa**, không yêu cầu mọi hệ thống sử dụng cả bốn database. Một event log đầy đủ có thể là nguồn gốc còn document/graph chỉ là projection; ngược lại khi event log không giữ dữ liệu lâu dài và Cassandra là bản duy nhất thì Cassandra phải đáp ứng tiêu chuẩn nguồn gốc.

### 17.1. Khi nào phải từ chối giao vai trò nguồn?

1. Không giải thích được **ACK bảo đảm gì** sau node crash, failover hoặc mất vùng.
2. Không có backup có thể **restore được**, chỉ có replica.
3. TTL/eviction hoặc thao tác purge có thể xóa dữ liệu ngoài policy.
4. Không có cơ chế bảo vệ **invariant** khi hai writer cạnh tranh.
5. Không có cách xử lý timeout **sau commit** và chống lặp.
6. Hai nơi đều được phép ghi **quyết định cuối cùng** mà không có ownership.
7. Không có người chịu trách nhiệm và runbook cho backup, repair, migration, audit và khóa giải mã.

Trong những trường hợp này, có thể **hạ vai trò xuống cache/projection**, thay cấu hình, bổ sung cơ chế nguồn có thẩm quyền hoặc chọn công nghệ khác. Không nên xóa dấu hiệu rủi ro bằng một câu “database đã bật replication”.

## 18. Bài tập thực hành

Ứng dụng Java nhận `POST /checkout`, trả `orderId` sau khi xác nhận đơn. MongoDB giữ đơn, Redis lưu giỏ hàng/tồn kho hiển thị, Cassandra lưu lịch sử sự kiện và Neo4j giữ quan hệ khách–đơn. Người dùng có thể thanh toán qua dịch vụ bên ngoài.

1. Xác định **nguồn có thẩm quyền** của Order, Inventory, Payment Decision, lịch sử sự kiện và graph. Đánh dấu dữ liệu nào rebuild được.
2. Viết hợp đồng **ACK** của `confirmOrder(operationId)`: khi nào trả `Committed`, khi nào `Indeterminate`, điều kiện replication/transaction nào cần thử.
3. Lập **ma trận RPO/RTO** cho process crash, mất AZ và xóa nhầm collection. Phân biệt failover nhờ replica với PITR trước lỗi logic.
4. Đánh giá Redis làm nguồn tồn kho khi bật eviction và chỉ có RDB snapshot theo giờ. Đề xuất cách tránh oversell và giới hạn mất dữ liệu.
5. Đánh giá Cassandra làm event store gốc: partitioning, CL, commitlog, LWT khi cần, repair, TTL và backup.
6. Đánh giá Neo4j làm nguồn quan hệ sở hữu: constraints, transaction, quyền xóa node/relationship, restore graph và kiểm toán.
7. Thiết kế `operationId` và decision ledger: nếu MongoDB commit rồi response mất, service và payment gateway phải đối soát ra sao?
8. Lập lộ trình migration từ MongoDB sang nguồn mới khi vẫn có ghi: snapshot, backfill, CDC/watermark, cutover và rollback.
9. Tạo 1.000 command ID thử nghiệm, backup, ghi thêm một tập mới, gây lỗi có kiểm soát, phục hồi và so sánh IDs/quyết định trước–sau. Đo RPO/RTO, số event/email/payment trùng.
10. Đề xuất dashboard có backup age, restore drill, unknown commit, replica lag, projection lag và unexpected eviction.

Một lời giải tốt cần giải thích **tại sao** một kho được giao quyền quyết định, **cách nào chứng minh ACK bền** trong failure model đã chọn và **kịch bản nào không đạt yêu cầu phải từ chối hoặc thiết kế lại**.

## 19. Nguyên tắc cần ghi nhớ

Một kho đủ điều kiện làm **nguồn dữ liệu gốc** khi tổ chức **định nghĩa và kiểm chứng được**: ai sở hữu quyết định, sau ACK dữ liệu bền đến mức nào, các invariant được bảo vệ ra sao, có thể mất bao nhiêu dữ liệu trong từng sự cố, mất bao lâu để restore và dữ liệu được giữ/xóa như thế nào.

Với **MongoDB**, xem write concern/journal, unique constraint/transaction và backup/PITR. Với **Redis**, xem AOF/RDB, replication bất đồng bộ, TTL/eviction và giới hạn dữ liệu có thể mất. Với **Cassandra**, xem commit log, consistency level, repair, tombstone và backup phân tán. Với **Neo4j**, xem transaction/constraint, cluster, graph restore và audit. **Không hệ nào được miễn kiểm thử restore chỉ vì đã có replication.**

Trong Java, cần giữ `operationId`, cập nhật có điều kiện khi cần, phân biệt `Committed`, `Rejected` và `Indeterminate`, và đồng bộ cache/projection từ nguồn bằng outbox/event replay có idempotency. **Nguồn gốc không đơn giản là nơi dữ liệu được viết đầu tiên; đó là nơi hệ thống có thể chứng minh và khôi phục quyết định đúng xuyên suốt sự cố và vòng đời dữ liệu.**
