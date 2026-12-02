# Nhật ký ghi, snapshot và cơ chế khôi phục ở mức khái niệm

## 1. Vì sao cần hiểu đường đi của một lần ghi?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java đọc/ghi vào các hệ NoSQL: **MongoDB** (document), **Redis** (key-value), **Cassandra** (wide-column) và **Neo4j** (graph). Driver có thể báo thao tác thành công rất nhanh, nhưng dữ liệu sau đó phải sống sót trước những sự cố khác nhau: tiến trình bị dừng đột ngột, mất điện, ổ đĩa hỏng, lỗi thao tác của người quản trị, xóa dữ liệu nhầm hoặc mất toàn vùng triển khai.

**Độ bền (durability)** là khả năng dữ liệu đã được chấp nhận theo một hợp đồng ghi nhất định vẫn tồn tại sau loại sự cố mà hợp đồng đó bao phủ. Không nên hiểu đơn giản “driver trả thành công thì không thể mất dữ liệu trong mọi hoàn cảnh”. Bảo đảm phụ thuộc vào engine, cấu hình journal/flush, cơ chế nhân bản, mức xác nhận ghi, phần cứng và phạm vi lỗi.

Ví dụ một ứng dụng ghi sự kiện đặt hàng:

```text
POST /orders
  -> Java service
  -> MongoDB ghi order
  -> Service trả HTTP 201
  -> Vài mili giây sau: server gặp sự cố
```

Để trả lời “đơn hàng có còn không?”, cần biết **lệnh ghi đã đến giai đoạn nào**, đã được xác nhận theo chính sách nào và bản phục hồi nào tồn tại. Câu trả lời không thể suy ra chỉ từ mã HTTP 201.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích khác nhau giữa **write-ahead log/journal**, **checkpoint**, **snapshot**, **backup**, **replication** và **restore/recovery**.
2. Mô tả luồng ghi và phục hồi tiêu biểu của MongoDB, Redis, Cassandra và Neo4j mà không đồng nhất cơ chế nội bộ của chúng.
3. Phân tích **RPO** (mức mất dữ liệu chấp nhận được) và **RTO** (thời gian phục hồi mục tiêu) cho một dịch vụ Java.
4. Lựa chọn chính sách ghi, backup và kiểm thử phục hồi dựa trên giá trị nghiệp vụ của dữ liệu.
5. Nhận diện các bẫy: replication không phải backup, snapshot không tự là bản sao nhất quán, log không vô hạn, và timeout không chứng minh ghi thất bại.

## 2. Các khái niệm không nên đánh đồng

| Cơ chế | Vai trò chính | Điều **không** tự bảo đảm |
|---|---|---|
| **Write-ahead log (WAL)/journal** | Ghi nhận thay đổi đủ sớm để phục hồi trạng thái sau crash theo thiết kế engine | Tự tồn tại khi mất toàn bộ thiết bị chứa log; giữ lịch sử vô hạn |
| **Checkpoint** | Tạo mốc trạng thái nhất quán theo thiết kế engine, giúp giảm phần log phải replay khi khởi động | Bản backup độc lập để mang sang hạ tầng khác |
| **Snapshot** | Ghi nhận trạng thái dữ liệu tại một thời điểm hoặc mốc logic | Tự nhất quán giữa nhiều kho hoặc đúng ứng dụng nếu chụp file tùy ý |
| **Backup** | Bản sao độc lập có thể dùng phục hồi khi dữ liệu nguồn bị mất/hỏng/xóa nhầm | Khôi phục thành công nếu chưa từng thử restore |
| **Replication** | Duy trì bản sao phục vụ khả dụng và một số bảo đảm về độ bền/đọc | Chống xóa nhầm: thao tác xóa có thể lan sang mọi replica |
| **Restore** | Đưa dữ liệu từ bản lưu về trạng thái sử dụng được | Tự tránh mất dữ liệu phát sinh sau mốc backup |
| **Point-in-time recovery (PITR)** | Phục hồi đến một thời điểm hợp lệ bằng backup + chuỗi log cần thiết | Luôn khả dụng với mọi sản phẩm hoặc chỉ cần một snapshot rời rạc |

Các tên thường bị dùng lẫn nhau. Cần phân biệt **snapshot nội bộ cho engine** với **bản backup được vận hành quản lý và có thể khôi phục**. Ví dụ, một engine có checkpoint mỗi khoảng thời gian để restart nhanh, nhưng doanh nghiệp vẫn cần bản sao backup chống mất ổ đĩa hoặc thao tác xóa nhầm.

### 2.1. Write-ahead log hoạt động ở mức ý tưởng

Một thiết kế thường gặp của engine lưu trữ là ghi **thông tin thay đổi** vào log đủ bền trước khi coi việc cập nhật trang dữ liệu chính đã hoàn tất theo hợp đồng:

```mermaid
flowchart LR
    A[Java driver gửi lệnh ghi] --> B[Engine xác nhận điều kiện]
    B --> C[Append thay đổi vào journal / log]
    C --> D[Flush/sync theo chính sách]
    D --> E[ACK theo cấu hình của kho]
    B --> F[Cập nhật trạng thái trong bộ nhớ]
    F --> G[Trang dữ liệu / cấu trúc lưu trữ]
    G --> H[Checkpoint hoặc flush]
    C -. khởi động sau crash .-> I[Replay phần log cần thiết]
    H -. mốc nền .-> I
```

Đây là **sơ đồ khái niệm**, không phải thứ tự chính xác mọi thao tác của mọi datastore. Có hệ ghi log rồi cập nhật memory, có hệ áp dụng cơ chế đồng thời/tối ưu khác. Một số kho còn có nhiều lớp log khác nhau: ví dụ journal cho storage engine và log replication cho các replica.

Điểm quan trọng: **ghi vào bộ nhớ, ghi vào bộ đệm hệ điều hành, đồng bộ xuống thiết bị và được replica khác xác nhận là những mốc khác nhau**. Mỗi kho định nghĩa thời điểm trả ACK và hành vi sau crash theo cấu hình của nó.

### 2.2. Journal khác replication log

Một journal/storage WAL chủ yếu phục vụ phục hồi của **một bản sao lưu trữ** sau crash. Một replication log hoặc luồng thay đổi có thể phục vụ **truyền, áp dụng và sắp thứ tự các thao tác trên các replica**. Hai loại log có thể liên quan nhưng không cùng mục đích hoặc thời gian lưu.

Ví dụ MongoDB có **WiredTiger journal** phục vụ khôi phục storage và **oplog** phục vụ replication. Cassandra có **commit log** phục vụ khôi phục các write trong memtable. Redis có **AOF** để duy trì khả năng phục hồi từ các thao tác ghi. Neo4j có **transaction log** để khôi phục các giao dịch và hỗ trợ những cơ chế vận hành liên quan. Không lấy lệnh đọc một loại log rồi suy ra có thể thay thế mọi bản backup.

## 3. Timeline: crash, checkpoint và phục hồi

Giả sử sau checkpoint tại thời điểm T0, hệ thống nhận ba thay đổi:

```text
T0   Checkpoint C0: balance = 100
T1   Journal ghi giao dịch G1: -10
T2   Journal ghi giao dịch G2: +5
T3   Trang dữ liệu chính mới chứa một phần thay đổi
T4   Process crash
T5   Restart: mở checkpoint và replay log hợp lệ cần thiết
T6   Trạng thái phục hồi sau khi engine hoàn tất
```

Với engine hỗ trợ WAL, log hợp lệ sau checkpoint có thể giúp đưa dữ liệu về trạng thái phù hợp với những giao dịch được engine coi là đã commit/durable. Nhưng **không được tự tính rằng mọi thao tác ở T1, T2 chắc chắn được khôi phục**: phải xét log đã sync hay chưa, transaction có commit hay không và loại sự cố. Trường hợp file log bị hỏng hoặc ổ lưu log mất hoàn toàn khác với tiến trình chỉ bị kill.

### 3.1. Checkpoint mang lại điều gì?

Checkpoint giúp giới hạn lượng log phải xem lại, kiểm soát kích thước trạng thái chưa ghi xuống file dữ liệu và hỗ trợ thời gian restart. Nó thường là **một phần của vòng đời lưu trữ**, không đồng nghĩa engine đã tạo bản backup trên hạ tầng độc lập.

Tùy engine, checkpoint có thể được tạo định kỳ, khi có ngưỡng dữ liệu hoặc bởi một thao tác chủ động. Trên hệ nhiều node, từng node có checkpoint và log riêng; không tự tạo một ảnh chụp **cùng thời điểm logic** của toàn cluster.

### 3.2. Snapshot tốt phải trả lời bốn câu hỏi

1. **Cái gì được chụp?** File dữ liệu, logical documents, table SSTables, transaction state hay tập ID/read model?
2. **Chụp tại mốc nào?** Từ một trạng thái ứng dụng nhất quán, từ snapshot storage, hay từ checkpoint của engine?
3. **Có những log nào đi kèm?** Muốn PITR có đủ chuỗi log và metadata để phục hồi mốc sau snapshot không?
4. **Đặt bản sao ở đâu?** Ở cùng ổ/zone với dữ liệu chính hay lưu độc lập, được kiểm tra tính toàn vẹn và quyền truy cập?

Ví dụ copy trực tiếp file dữ liệu của một database đang chạy mà không tuân thủ quy trình backup được hỗ trợ có thể thu được tập file **không nhất quán**. Chỉ copy một vài file journal hoặc chỉ copy một snapshot mà không có schema/metadata cần thiết cũng có thể khiến restore không thành công.

## 4. Định nghĩa độ bền bằng RPO và RTO

Hai chỉ tiêu cho phép chuyển yêu cầu “không mất dữ liệu” thành tiêu chí có thể đánh giá:

- **Recovery Point Objective (RPO):** lượng dữ liệu gần thời điểm sự cố tối đa chấp nhận mất, thường biểu diễn bằng thời gian.
- **Recovery Time Objective (RTO):** thời gian mục tiêu để khôi phục khả năng phục vụ phù hợp sau sự cố.

Ví dụ, nếu backup gần nhất lúc 10:00 và sự cố lúc 10:12, chỉ có backup tại 10:00 thì có nguy cơ mất khoảng 12 phút thay đổi (nếu không có log/replica/bản sao khác cho phép phục hồi mốc muộn hơn). RPO mục tiêu 5 phút **không được đáp ứng** chỉ nhờ một backup cứ 15 phút.

| Nhóm dữ liệu | RPO giả định | RTO giả định | Hệ quả thiết kế |
|---|---|---|---|
| Redis cache có thể dựng lại | Có thể mất toàn bộ cache | Vài phút | Chấp nhận warmup và cache miss; không cần restore toàn bộ key |
| Event telemetry | 5 phút | 1 giờ | Thiết kế replication/backup/log archiving theo khả năng replay nguồn event |
| Danh mục sản phẩm | 1 phút | 30 phút | Backup và quy trình khôi phục có kiểm thử; giới hạn thay đổi chưa lưu |
| Đơn hàng đã xác nhận | Gần 0 theo yêu cầu cụ thể | Vài phút đến hàng chục phút | Chọn datastore, write acknowledgment, topology và DR đáp ứng cam kết |

Các con số ở bảng **chỉ minh họa cách xây yêu cầu**, không phải SLA mặc định của từng loại kho. “RPO bằng 0” cho mọi dạng thảm họa là yêu cầu rất mạnh, có thể dẫn đến đánh đổi về latency, availability, chi phí và topology. Phải định nghĩa **loại sự cố đang xét** (một process, một node, một AZ, cả region hay thao tác xóa nhầm) và kiểm chứng theo đó.

### 4.1. Tại sao RPO và RTO cần đo bằng khôi phục thật?

Bạn có thể có backup hằng giờ nhưng quá trình restore kéo dài cả ngày do dung lượng lớn, network chậm, index rebuild hoặc thiếu quy trình triển khai. Khi đó **RPO có thể đạt, RTO vẫn không đạt**. Ngược lại, failover sang replica có thể phục vụ rất nhanh nhưng không chống được thao tác xóa nhầm đã được nhân bản sang các node khác.

RTO nên tính cả thời gian phát hiện sự cố, ra quyết định, cấp hạ tầng, restore, kiểm tra dữ liệu, tái cấu hình client và đưa traffic trở lại. Không chỉ đo lệnh giải nén một file backup.

## 5. Phân loại sự cố để chọn cơ chế phục hồi

| Sự cố | Cơ chế thường có ích | Lưu ý |
|---|---|---|
| Process bị kill nhưng disk còn tốt | Journal/commit log replay, checkpoint | Còn phụ thuộc ACK/durability policy |
| Một node mất ổ đĩa | Replica khác, rebuild node hoặc backup | Replica không loại bỏ nhu cầu backup độc lập |
| Mất cả nhóm node/region | Backup ở fault domain khác, DR replication | Cần kịch bản phục hồi topology và dữ liệu xác thực |
| Xóa nhầm dữ liệu và xóa đã nhân bản | Backup/PITR trước thời điểm xóa | Failover thông thường không quay ngược lệnh xóa |
| Write có ACK nhưng client timeout | Đọc lại kết quả hoặc cơ chế idempotency | Không suy ra write chắc chắn không xảy ra |
| Log đầy, hỏng hoặc lưu trên thiết bị mất | Backup và cơ chế phục hồi riêng | Journal không thể cứu dữ liệu nếu mọi bản log đã mất |
| Backup đã lỗi hoặc không thể đọc | Bản backup khác và restore drill | Có file backup không đồng nghĩa có thể phục hồi |
| Dữ liệu hết TTL đúng chính sách | Không phải lỗi storage | Restore bản cũ có thể làm sống lại dữ liệu đáng lẽ phải hết hạn |

**Quy tắc:** Chọn cơ chế theo **mục tiêu và fault model**, không theo tên sản phẩm. Một loại datastore có thể được dùng cho cache không cần độ bền cao hoặc cho dữ liệu cần khôi phục nghiêm ngặt; vai trò nghiệp vụ quyết định cấu hình vận hành.

## 6. MongoDB: WiredTiger journal, checkpoint và oplog

MongoDB thường sử dụng **WiredTiger** làm storage engine. Với WiredTiger, **journal** hỗ trợ khôi phục sau crash; **checkpoint** đánh dấu một trạng thái dữ liệu mà engine có thể dùng làm điểm bắt đầu phục hồi. Trong replica set, **oplog** lưu chuỗi thao tác replication để secondary bắt kịp primary và phục vụ một số cơ chế backup/khôi phục được hỗ trợ.

```mermaid
flowchart TB
    A[Java MongoDB driver] --> B[MongoDB primary]
    B --> C[WiredTiger cache + journal]
    C --> D[Checkpoint / file dữ liệu]
    B --> E[Replication oplog]
    E --> F[Secondary replica]
    C -. crash recovery .-> G[Phục hồi journal từ checkpoint]
    D -. điểm nền .-> G
```

**Journal và oplog không thay thế nhau.** Journal thuộc cơ chế bền vững của storage, còn oplog mô tả thứ tự thao tác để nhân bản. Oplog có cửa sổ giữ dữ liệu hữu hạn; khi một secondary bỏ lỡ dữ liệu vượt cửa sổ có thể cần tái đồng bộ theo quy trình phù hợp. Không coi oplog là bản backup vô hạn để quay về bất kỳ thời điểm nào.

### 6.1. Ghi có ACK theo chính sách nào?

MongoDB cho phép cấu hình **write concern**, chẳng hạn:

- `w: 1`: yêu cầu ACK từ primary theo ngữ nghĩa của write concern. Bản ghi chưa nhất thiết được các secondary xác nhận.
- `w: "majority"`: yêu cầu mức xác nhận của đa số thành viên có quyền bỏ phiếu theo cơ chế write concern; bảo đảm sau failover khác với `w:1`.
- `j: true`: yêu cầu hành vi xác nhận liên quan đến journal theo khả năng và cấu hình của deployment.
- `wtimeout`: giới hạn thời gian chờ đủ write concern; timeout **không tự nói lệnh ghi chắc chắn thất bại**.

Không viết một bảng tuyệt đối rằng `w:majority` luôn đồng nghĩa fsync tại cùng một thời điểm trên mọi deployment. Hành vi gắn với journal, cấu hình replication và cách write concern majority được triển khai có thể phụ thuộc phiên bản/hệ thống. Khi ứng dụng yêu cầu độ bền rất cao, hãy xác định **đúng write concern, journaling và fault model** cùng tài liệu cho phiên bản đang chạy.

Ví dụ Java driver cấu hình write concern cho thao tác có giá trị nghiệp vụ:

```java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import java.util.concurrent.TimeUnit;

MongoCollection<Document> durableOrders =
    database.getCollection("orders").withWriteConcern(
        WriteConcern.MAJORITY
            .withJournal(true)
            .withWTimeout(5, TimeUnit.SECONDS)
    );

durableOrders.insertOne(
    new Document("_id", orderId)
        .append("status", "CREATED")
        .append("requestId", requestId)
);
```

Đây là ví dụ của **MongoDB Sync Java Driver** với `database`, `orderId`, `requestId` đã có trong ứng dụng. Nó không tự đảm bảo giao dịch liên kho, idempotency hay RPO bằng 0. Khi bị timeout, client cần kiểm tra trạng thái theo `requestId`/ID và quy trình retry an toàn. Thiết kế unique constraint thích hợp để một request không tạo hai đơn.

### 6.2. Khôi phục sau crash khác khôi phục từ backup

Khi process MongoDB bị crash nhưng dữ liệu/journal hợp lệ còn trên ổ, MongoDB có thể tự phục hồi trạng thái WiredTiger theo cơ chế startup recovery. Người vận hành thường không nên tự chỉnh các file journal để “replay bằng tay”.

Khi **mất ổ**, **xóa nhầm collection**, **hỏng dữ liệu** hoặc **mất cả replica set**, cần chiến lược khác:

- Backup logic có thể dùng những công cụ như `mongodump`/`mongorestore` khi phù hợp với quy mô và yêu cầu nhất quán.
- Backup ở mức storage hoặc dịch vụ quản lý có thể tạo snapshot nhất quán và kết hợp oplog/change log để hỗ trợ PITR, nếu công cụ và phiên bản hỗ trợ.
- Một backup logic thông thường **không tự là snapshot transactionally consistent của mọi thay đổi liên tục giữa nhiều collection**; phải kiểm tra khả năng snapshot/điều kiện tạo backup cụ thể.
- Phục hồi có thể cần index, user/role, schema validation, collection options và dữ liệu phụ trợ; kế hoạch phải nêu rõ phạm vi backup.

Ví dụ: nếu một script xóa nhầm collection lúc 14:05 và các replica đều nhận lệnh xóa, chọn primary khác sẽ vẫn thấy collection bị xóa. Muốn quay về 14:04 cần **backup trước thời điểm sự cố**, và nếu muốn mốc gần thời gian đó hơn backup cơ sở thì phải có cơ chế PITR và chuỗi log đầy đủ được hỗ trợ.

### 6.3. Replica set không làm mọi ứng dụng Java đọc cùng dữ liệu

Read preference, read concern và session ảnh hưởng dữ liệu mà client quan sát. Một lần ghi được ACK với write concern đã chọn không có nghĩa mọi secondary ngay lập tức đã có cùng kết quả; khi client đọc từ secondary, có thể gặp replica lag. Cũng không nên gộp bảo đảm **read-your-writes** với bảo đảm **khôi phục sau mất ổ** thành một khái niệm.

Kiểm thử cả tình huống: ghi có ACK, process crash, primary failover, client retry sau timeout, và một thao tác xóa được nhân bản đến các replica. Chúng đo những thuộc tính khác nhau.

## 7. Redis: RDB snapshot, AOF và vai trò cache

Redis thường lưu trạng thái làm việc chủ yếu trong bộ nhớ. Tùy cấu hình triển khai, Redis có thể duy trì dữ liệu qua restart bằng:

1. **RDB (Redis Database snapshot):** tạo bản ảnh của dataset tại những mốc cụ thể.
2. **AOF (Append Only File):** ghi lại các thao tác làm thay đổi dữ liệu theo dạng phù hợp để khôi phục.
3. Kết hợp RDB và AOF, hoặc **không bật persistence** nếu Redis chỉ là cache có thể dựng lại.

Hai cơ chế nhằm phục vụ các mục tiêu khác nhau, và lựa chọn phụ thuộc RPO/RTO của workload.

### 7.1. RDB: điểm chụp rời rạc

Giả sử RDB snapshot hoàn tất lúc 10:00, Redis có thêm 200 key từ 10:00 đến 10:04 rồi process crash. Nếu chỉ có snapshot 10:00 còn dùng được, các cập nhật từ 10:00 đến crash có thể không được phục hồi.

Ưu điểm của RDB: bản ảnh thường gọn và có thể thuận tiện để sao lưu/khởi động lại ở một số workload. Đánh đổi: **các thay đổi sau snapshot gần nhất có rủi ro bị mất** nếu không có AOF hoặc cơ chế bền vững khác. Việc tạo snapshot cũng có chi phí CPU, I/O, memory và tương tác với tải ghi.

Các quy tắc kiểu `save 900 1` trong cấu hình Redis diễn tả điều kiện kích hoạt save theo khoảng thời gian và số thay đổi; **không nên hiểu là RPO được bảo đảm chính xác bằng 900 giây**. Thời điểm bắt đầu và hoàn tất snapshot, lỗi ghi file, tải, chính sách cấu hình và sự cố thực tế đều ảnh hưởng.

### 7.2. AOF: thêm lệnh ghi và đồng bộ theo chính sách

AOF lưu thông tin phục vụ tái tạo dataset khi Redis khởi động. Các chính sách đồng bộ thường gặp:

| Chính sách AOF | Ý tưởng | Đánh đổi |
|---|---|---|
| `appendfsync always` | Yêu cầu đồng bộ thường xuyên theo từng thao tác ghi | Chi phí I/O/latency lớn hơn, cần kiểm tra thực tế |
| `appendfsync everysec` | Đồng bộ theo chu kỳ gần mỗi giây | Có thể mất một khoảng cập nhật gần cuối khi crash hoặc mất điện |
| `appendfsync no` | Để hệ điều hành quyết định thời điểm flush | Ít kiểm soát hơn về cửa sổ dữ liệu chưa sync |

Không hứa “`everysec` chắc chắn chỉ mất đúng một giây” cho mọi fault model. Tính bền vững còn phụ thuộc filesystem, thiết bị, thời điểm sync, background rewrite, lỗi I/O và cấu hình triển khai.

AOF có thể được **rewrite** để tạo biểu diễn gọn hơn của trạng thái hiện tại. Trong các phiên bản Redis hiện đại, cơ chế AOF có thể sử dụng nhiều file và manifest, với file base và incremental AOF. Vì vậy **AOF không nên bị coi là event log nghiệp vụ để audit/replay vô hạn**: rewrite có thể loại bỏ lịch sử thao tác trung gian dù trạng thái cuối được giữ.

### 7.3. Restart Redis và khôi phục dữ liệu

Khi có dữ liệu persistence hợp lệ, Redis có thể nạp dữ liệu từ nguồn persistence được cấu hình khi khởi động. Với AOF và RDB cùng bật, việc chọn nguồn dữ liệu khôi phục tuân theo quy tắc phiên bản/kiểu AOF của Redis. Không tự sao chép hoặc sửa tay một vài file AOF/RDB khi process đang chạy rồi coi đó là backup nhất quán.

Cần phân biệt:

- **Restart trên cùng ổ:** đọc lại file persistence còn nguyên.
- **Mất node/ổ:** dùng replica hoặc bản backup độc lập; replication một mình không giải quyết xóa nhầm.
- **Redis chỉ làm cache:** có thể khởi động rỗng và tái tạo từ MongoDB hoặc kho nguồn có thẩm quyền, nếu chấp nhận cache stampede và thời gian warmup.
- **Redis chứa dữ liệu có giá trị gốc:** cần backup, persistence, quyền truy cập và kiểm thử restore nghiêm ngặt hơn nhiều so với một cache thuần túy.

### 7.4. TTL, eviction và dữ liệu được phục hồi

Redis có hai cơ chế khác nhau:

- **Expiration/TTL:** key hết hạn theo chính sách nghiệp vụ.
- **Eviction:** loại key theo chính sách khi bộ nhớ đạt ngưỡng, tùy cấu hình.

Một key từng tồn tại trong RDB/AOF không đồng nghĩa phải được khôi phục mãi mãi: các metadata thời gian hết hạn phải được tôn trọng. Đặc biệt, restore từ một backup cũ có thể khiến ứng dụng nhìn thấy dữ liệu đã stale hoặc đáng lẽ không còn hợp lệ; cần kiểm tra quy tắc khôi phục và purge/rebuild.

Ví dụ session, one-time token hoặc cache phân quyền **không nên được coi là hợp lệ chỉ vì nó xuất hiện trong bản phục hồi cũ**. Có thể cần tham chiếu thời gian hết hạn, phiên bản phân quyền và nguồn xác thực có thẩm quyền.

### 7.5. Redis replication và Sentinel/Cluster

Redis replication giúp nhân bản dữ liệu và hỗ trợ tính khả dụng. Nhưng với cơ chế replication bất đồng bộ thông thường, một lệnh đã được primary xác nhận vẫn có thể chưa tới replica vào thời điểm failover. Tương tự, Sentinel quản lý failover còn Redis Cluster phân tán key theo slot; cả hai không biến một bản replica thành **backup trước lỗi người dùng**.

Đừng gộp các khái niệm:

```text
Availability = có node thay thế để phục vụ.
Durability   = dữ liệu đã được ACK tồn tại sau fault model xác định.
Backup       = có bản sao độc lập để khôi phục sau mất/xóa/hỏng dữ liệu.
```

Trong hệ thống Java, việc Redis đang sẵn sàng sau failover không chứng minh mọi lần cập nhật trên primary cũ đều đã tồn tại trên primary mới.

## 8. Cassandra: commit log, memtable, SSTable và snapshot

Cassandra thường đi theo đường ghi **commit log + memtable**, sau đó **flush** dữ liệu trong bộ nhớ thành **SSTable** bất biến. Những SSTable được xử lý tiếp bằng compaction theo các chính sách cụ thể.

```mermaid
flowchart LR
    A[Java CQL Driver] --> B[Cassandra replica]
    B --> C[Commit log]
    B --> D[Memtable trong bộ nhớ]
    D --> E[Flush]
    E --> F[SSTables trên đĩa]
    F --> G[Compaction]
    C -. restart sau crash .-> H[Replay log cần thiết]
    F -. dữ liệu đã flush .-> H
```

**Commit log** bảo vệ những thay đổi chưa flush khi một node gặp crash theo chính sách sync của Cassandra. **SSTable** là cấu trúc dữ liệu trên đĩa để phục vụ truy vấn/compaction. **Snapshot của Cassandra** thường dựa trên các file SSTable và metadata cần thiết; snapshot khác với commit log và không tự bao gồm mọi write còn nằm trong memtable nếu quy trình tạo snapshot chưa bảo đảm chúng được flush/phối hợp đầy đủ.

### 8.1. Ghi ACK và sync commit log

Cassandra có cấu hình commit log synchronization theo chế độ và phiên bản, ví dụ periodic/batch/group với các đánh đổi khác nhau về độ trễ và khả năng mất dữ liệu chưa được đồng bộ. Cần kiểm tra:

- Commit log được đồng bộ xuống thiết bị theo chính sách nào?
- Một write được xác nhận khi có bao nhiêu replica đáp ứng **consistency level** được yêu cầu?
- Replication factor, datacenter và loại fault model có phù hợp không?
- Khi có lỗi timeout, client có biết write đã được áp dụng trên bao nhiêu replica không, và liệu retry có idempotent không?

Chọn `QUORUM` hay `LOCAL_QUORUM` giúp điều khiển mức xác nhận replica nhưng **không tự thay thế** backup, snapshot hoặc bảo đảm mọi replica đã flush dữ liệu. Mặt khác, commit log trên một node không cứu được dữ liệu khi mất tất cả replica chứa phần cập nhật đó.

### 8.2. Snapshot và backup trong Cassandra

Cassandra hỗ trợ cơ chế snapshot vận hành (ví dụ qua công cụ `nodetool snapshot`, tùy phiên bản). Một snapshot thường giữ liên kết đến các SSTable tại thời điểm phù hợp, thường theo kiểu hard link trong cùng filesystem và các file hỗ trợ cần thiết. Vì vậy:

- Snapshot local **không tự là backup độc lập**: nếu mất ổ chứa SSTable và hard link, có thể mất cả snapshot.
- Phải chuyển dữ liệu snapshot cùng schema/metadata cần thiết sang nơi lưu độc lập theo quy trình được hỗ trợ.
- Khi khôi phục cluster phân tán, cần xét token ranges, partitioning, topology, replication factor, bảng/keyspace và công cụ restore/import SSTable.
- Không ghép file SSTable của nhiều node tùy ý rồi coi đó là một ảnh chụp cùng thời điểm của toàn cluster.

Cassandra còn có thể hỗ trợ **incremental backup** các SSTable mới sau flush và cơ chế lưu trữ/archiving commit log trong những cấu hình nhất định. **PITR** chỉ khả thi nếu chuỗi backup, log, công cụ, mốc khôi phục và giới hạn sản phẩm/phiên bản đã được thiết kế và kiểm chứng; snapshot đơn lẻ không đủ để “quay lại bất kỳ giây nào”.

### 8.3. Compaction, tombstone và dữ liệu bị xóa

Compaction tái tổ chức SSTable để duy trì hiệu năng và vòng đời dữ liệu. Cassandra sử dụng **tombstone** cho xóa/TTL trong nhiều tình huống. Các tham số liên quan đến khoảng thời gian giữ tombstone, repair và compaction ảnh hưởng nguy cơ **dữ liệu đã xóa xuất hiện trở lại** nếu replica cũ quá lâu không nhận xóa hoặc quy trình restore được thực hiện sai.

Ví dụ phục hồi SSTable rất cũ chứa một hàng đã bị xóa không có nghĩa có thể nạp lại vào cluster đang chạy một cách tùy tiện. Cần kế hoạch nhất quán với tombstone, thời gian giữ, repair và các quy tắc restore/refresh của phiên bản sử dụng.

**Không tự đổi các tham số như `gc_grace_seconds` chỉ để tiết kiệm disk** khi chưa đánh giá replica downtime, repair cadence và nguy cơ hồi sinh dữ liệu. TTL/tombstone không phải cơ chế backup hay lưu lịch sử nghiệp vụ.

### 8.4. Tốc độ khôi phục khi dữ liệu lớn

Mặc dù Cassandra được thiết kế mở rộng ngang, restore một cluster lớn có thể tốn nhiều thời gian sao chép SSTable, nạp dữ liệu, rebuild/streaming và repair/validation. Phải đo RTO theo dữ liệu thật, kể cả lúc một node đã khôi phục nhưng chưa phục vụ đầy đủ hoặc có tải lớn.

Nếu chỉ phục hồi một node từ replica khác, đó là quy trình **repair/rebuild** khác với khôi phục dữ liệu bị xóa nhầm trên toàn cluster. Một lần thao tác `DELETE` hợp lệ được nhân bản không tự được hoàn tác nhờ thêm node mới.

## 9. Neo4j: transaction log, checkpoint và backup graph

Neo4j lưu **node, relationship, property và index** theo cấu trúc dữ liệu graph. Các thay đổi được quản lý trong phạm vi transaction. **Transaction log** hỗ trợ phục hồi giao dịch và những chức năng vận hành liên quan; **checkpoint** xác định mốc cần thiết để giảm phần log phải áp dụng khi khởi động sau crash.

```mermaid
flowchart LR
    A[Java Neo4j Driver] --> B[Cypher transaction]
    B --> C[Transaction log]
    B --> D[Graph store và index]
    D --> E[Checkpoint]
    C -. crash recovery .-> F[Replay log cần thiết]
    E -. mốc nền .-> F
```

Ví dụ một giao dịch tạo node `Order` và quan hệ với `Customer`. Nếu transaction commit thành công theo hợp đồng của Neo4j, recovery không chỉ cần khôi phục thuộc tính của một node mà phải đưa toàn bộ phần thay đổi **trong phạm vi giao dịch graph đó** về trạng thái hợp lệ. Tuy nhiên, một callback Java bị chạy lại hoặc một transaction ở Neo4j không bao trùm lệnh ở Redis/MongoDB.

### 9.1. Commit, bookmark và failover

Trong cluster, Neo4j có cơ chế routing, replication/consensus và đọc sau ghi theo khả năng của phiên bản/triển khai. **Bookmark** do Neo4j driver sử dụng có thể giúp duy trì quan hệ nhân quả giữa các phiên làm việc trong phạm vi được hỗ trợ. Bookmark **không phải backup**, không cung cấp một bản copy dữ liệu và không tự tạo transaction xuyên các datastore.

Không khẳng định Neo4j có cùng bảo đảm về replication, checkpoint hay dữ liệu đã commit trên mọi phiên bản/edition. Cần thiết kế dựa trên loại triển khai đang dùng và kiểm tra xử lý transaction retry/commit timeout của driver.

### 9.2. Backup và restore phải phù hợp edition/version

Neo4j có công cụ backup/restore và các khả năng khôi phục cụ thể **phụ thuộc phiên bản, edition và cấu hình**. Một số môi trường có thể thực hiện online backup; những môi trường khác cần chế độ offline hoặc dịch vụ quản lý tương ứng. Khi viết runbook cần xác nhận:

- Có thể chụp dữ liệu khi database đang phục vụ traffic hay phải tạm dừng?
- Backup có bao gồm graph store, transaction log cần thiết, index, metadata và database/schema liên quan không?
- Công cụ restore có yêu cầu database dừng, có thể ghi đè database đích, hoặc cần cập nhật cấu hình cluster không?
- Khi nào có thể PITR và bộ transaction logs cần giữ bao lâu?
- Sau phục hồi, constraints, user/roles, ứng dụng và các projection ngoài Neo4j còn khớp không?

**Không sao chép ngẫu nhiên các file của Neo4j đang chạy** và gọi đó là backup hợp lệ. Một graph với nhiều cấu trúc node/relationship/index phải được chụp theo công cụ/quy trình nhất quán của engine hoặc dịch vụ cung cấp.

### 9.3. Khôi phục logic graph và dữ liệu dẫn xuất

Nếu Neo4j là **nguồn có thẩm quyền** cho quan hệ theo dõi, backup graph rất quan trọng. Nếu Neo4j chỉ là **read model** được dựng từ event ở datastore khác, có thể cân nhắc tái tạo graph từ event/snapshot nguồn thay vì khôi phục toàn bộ graph. Khi đó RTO gồm cả thời gian replay, rebuild index và kiểm tra số node/relationship.

Đặc biệt cần kiểm tra việc replay event **idempotent**: cùng sự kiện `FOLLOW` được chạy hai lần không được tạo hai quan hệ ngoài ý muốn. Dùng constraint, khóa nghiệp vụ hoặc logic `MERGE` đúng phạm vi, đồng thời xử lý event sai thứ tự và hành vi của managed transaction callback khi retry.

## 10. Bảng so sánh bốn kho: nhật ký, snapshot, bản sao và phục hồi

| Chủ đề | MongoDB | Redis | Cassandra | Neo4j |
|---|---|---|---|---|
| Đường ghi đặc trưng | Document update; WiredTiger journal và checkpoint | Lệnh trên cấu trúc trong memory; tùy chọn RDB/AOF | Commit log + memtable → flush SSTable | Transaction graph → transaction log và store |
| Phục hồi khi process crash | Recovery từ checkpoint/journal khi storage hợp lệ | Nạp RDB/AOF hoặc bắt đầu cache rỗng theo cấu hình | Replay commit log chưa flush và đọc SSTable | Recovery transaction log từ mốc checkpoint phù hợp |
| Nhân bản/phân tán | Replica set và oplog | Replica/Sentinel/Cluster theo topology | Partition replication và consistency level | Cluster replication/routing theo edition/version |
| Ảnh chụp/bản backup | Logical backup, snapshot/managed backup, PITR nếu hỗ trợ | RDB, bản backup AOF/RDB độc lập | SSTable snapshot, incremental backup, log archiving khi thiết kế | Công cụ backup/restore theo edition/version |
| Yếu tố quyết định mất dữ liệu | Write concern, journal, trạng thái replica, thời điểm backup | RDB/AOF sync, replication lag, chính sách persistence | Commit log sync, consistency level, replica và tình trạng backup | Transaction commit/replication, tx log, checkpoint và backup |
| Rủi ro dễ hiểu nhầm | Oplog là journal hoặc backup vô hạn | Replica/AOF đồng nghĩa không thể mất dữ liệu | CL QUORUM là PITR hoặc snapshot toàn cluster | Bookmark là backup hoặc transaction bao trùm Redis |
| Khôi phục dữ liệu xóa nhầm | Backup/PITR trước xóa | Backup trước xóa hoặc tái dựng từ nguồn | Backup/snapshot phù hợp, rất thận trọng với tombstone/repair | Backup/restore hoặc replay event từ nguồn |

Bảng là **bản đồ khái niệm**, không thay thế runbook theo phiên bản, edition, công cụ và topology. Cùng một kho có thể được triển khai ở chế độ managed service, self-hosted single node hoặc cluster với những khả năng backup/DR khác nhau.

### 10.1. Không suy diễn độ bền chỉ từ “có journal”

Để đánh giá một yêu cầu ghi, cần nối bốn tầng:

```text
1. Ứng dụng Java/driver yêu cầu loại ACK nào?
2. Server đã ghi/sync những gì trước khi gửi ACK?
3. Có bao nhiêu bản sao đủ điều kiện tồn tại ngoài fault domain gặp sự cố?
4. Khi toàn bộ những bản sao đó mất, backup/log ở đâu và restore đến mốc nào?
```

Một hệ có journal rất tốt nhưng chỉ lưu trên một disk vẫn có thể mất dữ liệu khi disk hỏng hoàn toàn. Một hệ có ba replica nhưng tự động nhân bản xóa nhầm vẫn cần backup lịch sử. Một hệ có backup đầy đủ nhưng không có quy trình khôi phục sẽ khó đáp ứng RTO.

### 10.2. Tần suất backup phải liên hệ với churn

Thời gian giữa các snapshot chỉ là một phần của RPO. Nếu có snapshot mỗi giờ và log lưu liên tục với cơ chế khôi phục được hỗ trợ, RPO có thể thấp hơn một giờ. Ngược lại, nếu log bị thiếu/không bền vững hoặc thao tác backup thường xuyên thất bại, RPO thực tế có thể cao hơn mục tiêu.

Hãy theo dõi **mốc backup có thể restore thành công gần nhất**, không chỉ “job backup đã chạy lúc nào”. Trạng thái `SUCCESS` của một workflow upload file cũng không thay cho việc kiểm tra tính đầy đủ của schema, metadata, log chain và khả năng nạp dữ liệu.

## 11. Runbook khôi phục: từ sự cố đến dịch vụ hoạt động lại

Một tài liệu vận hành tốt phải mô tả các bước thực tế, điểm kiểm tra và vai trò chịu trách nhiệm. Ví dụ tình huống sản phẩm ở MongoDB bị xóa nhầm, trong khi Redis cache, Cassandra event và Neo4j graph còn tồn tại.

```mermaid
flowchart TD
    A[Phát hiện sự cố và xác định phạm vi] --> B[Ngăn tiếp tục làm sai: hạn chế writer cần thiết]
    B --> C[Xác định nguồn có thẩm quyền và mốc khôi phục]
    C --> D[Chọn backup/snapshot và chuỗi log hợp lệ]
    D --> E[Restore ở môi trường cô lập]
    E --> F[Kiểm tra schema, số liệu và bất biến nghiệp vụ]
    F --> G{Đạt yêu cầu?}
    G -->|Không| H[Chọn mốc khác hoặc phân tích dữ liệu]
    H --> D
    G -->|Có| I[Chuyển traffic / thay endpoint có kiểm soát]
    I --> J[Rebuild cache, projection và chạy reconciliation]
    J --> K[Theo dõi, đối chiếu RPO/RTO, đóng sự cố]
```

### 11.1. Các bước thực hiện ở mức khái niệm

**Bước 1 — Xác định sự cố.** Crash process, mất node, lỗi ứng dụng, xóa nhầm hay dữ liệu bị sửa sai? Nếu thao tác sai vẫn đang được phát qua event bus, phục hồi xong có thể bị xóa lại ngay.

**Bước 2 — Giới hạn sự lan truyền.** Tạm dừng những writer/consumer phù hợp, chặn job đã gây lỗi, bảo toàn audit logs và bản backup hiện có. Không chạy restore đè database đang phục vụ trước khi đánh giá những thay đổi hợp lệ cần giữ.

**Bước 3 — Chọn mốc và bản sao.** Gắn thời điểm sự cố với thời điểm bản backup, độ trễ log shipping, độ trễ replication và yêu cầu RPO. Nếu có PITR, đảm bảo chuỗi log liên tục đến mốc được chọn.

**Bước 4 — Khôi phục vào môi trường cô lập.** Khôi phục dữ liệu, cấu hình, schema, role/permission và các thành phần cần thiết, rồi đo thời gian. Môi trường cô lập giúp kiểm tra trước khi ảnh hưởng production.

**Bước 5 — Xác minh tính đúng.** Không chỉ kiểm tra process có thể khởi động: chạy các truy vấn đại diện, tổng số bản ghi, giá trị tổng hợp, khóa duy nhất, ràng buộc, thời gian sự kiện cuối và invariant nghiệp vụ.

**Bước 6 — Chuyển dịch vụ trở lại.** Xác định cách chuyển endpoint/routing, dọn connection pool cũ, cập nhật application configuration, xử lý những request đã timeout, và theo dõi lỗi đọc/ghi.

**Bước 7 — Tái đồng bộ bản sao.** Invalidate Redis cache, replay những event bị thiếu cho Cassandra/Neo4j nếu chúng là projection, đồng thời ngăn event cũ cập nhật ngược dữ liệu mới.

**Bước 8 — Ghi nhận kết quả.** Đo **RPO thực tế** bằng mốc sự kiện đã khôi phục; đo **RTO thực tế** từ lúc xảy ra/phát hiện sự cố theo hợp đồng cho đến khi dịch vụ được phục hồi; cập nhật runbook.

### 11.2. Phục hồi khác failover

**Failover** chuyển workload sang một replica/node đã tồn tại, chủ yếu để giảm thời gian ngừng phục vụ. **Restore** đưa trạng thái từ backup/archived logs trở lại. Có thể cần cả hai, nhưng mục tiêu khác nhau:

- Primary MongoDB gặp sự cố nhưng secondary đủ điều kiện còn dữ liệu: failover có thể cho phép tiếp tục phục vụ.
- Một lệnh xóa document hợp lệ được nhân bản tới mọi member: failover không hoàn tác lệnh xóa; phải khôi phục từ lịch sử độc lập.
- Redis cache mất toàn bộ dữ liệu: có thể khởi động rỗng và warmup, không nhất thiết phải restore RDB.
- Neo4j projection bị mất nhưng event nguồn còn đủ: rebuild projection có thể an toàn hơn khôi phục một bản graph rất cũ.
- Cassandra một node mất disk: rebuild node bằng dữ liệu replica khác là một quy trình khác với khôi phục snapshot cũ cho toàn bộ tập dữ liệu đã bị xóa nhầm.

### 11.3. Metadata và tính tương thích khi restore

Ngay cả khi file backup còn nguyên, restore có thể không thành công vì thiếu thông tin bổ sung:

- Phiên bản database/driver khác với bản backup; migration dữ liệu chưa tương thích.
- Schema, index, constraints, keyspace/collection settings không được lưu hoặc không được tạo lại.
- Tài khoản, khóa mã hóa, CA, keystore, KMS key hoặc role cần thiết không còn truy cập được.
- Cluster name, topology, replication factor, token/partition hoặc domain name đã thay đổi.
- Tệp AOF/RDB/SSTable/transaction log không cùng trạng thái hợp lệ hoặc bị copy thiếu.
- Chính sách TTL và xóa khiến dữ liệu khôi phục trở thành một trạng thái không được phép phục vụ.

**Backup phải có danh mục phụ thuộc phục hồi**, không chỉ tên file và timestamp. Nếu dữ liệu backup được mã hóa, mất khóa giải mã tương đương không còn khả năng sử dụng bản backup đó.

## 12. Khôi phục nhiều kho: không có “snapshot chung” mặc định

Một hệ Java có thể ghi một order vào MongoDB, ghi dấu cache vào Redis, phát sự kiện sang Cassandra và cập nhật quan hệ trong Neo4j. Nếu khôi phục mỗi kho đến một thời điểm khác nhau, hệ thống có thể ở trạng thái hợp lệ riêng lẻ nhưng **không hợp lệ khi kết hợp**.

Ví dụ:

```text
10:00  MongoDB order o-42 = CREATED
10:01  MongoDB order o-42 = PAID, revision = 8
10:02  Event "OrderPaid, revision 8" được phát
10:03  Redis cache và Neo4j projection áp dụng event
10:04  Cassandra lưu event audit

Sự cố lúc 10:10:
- MongoDB phục hồi từ snapshot 10:00
- Redis giữ cache đến 10:09
- Neo4j khôi phục backup 10:03
- Cassandra còn sự kiện đến 10:04
```

Khi đó Redis/Neo4j có thể cho thấy trạng thái PAID nhưng MongoDB nguồn chính chỉ còn CREATED. Nếu ứng dụng chấp nhận mọi bản sao là nguồn chuẩn, luồng đặt hàng có thể đưa ra quyết định sai.

### 12.1. Dùng source of truth và replay/reconciliation

Một chiến lược thường dùng:

1. **Chọn datastore có thẩm quyền** cho từng aggregate. Ví dụ MongoDB sở hữu `Order`, Cassandra sở hữu event telemetry, Neo4j sở hữu quan hệ người dùng; Redis chỉ là cache.
2. **Khôi phục nguồn có thẩm quyền trước.** Xác định revision/sequence cuối cùng và những operation nào được xác nhận.
3. **Xử lý side effect đã phát sinh sau mốc phục hồi.** Ví dụ thanh toán đã xảy ra ngoài database: không được chỉ xóa bản ghi `PAID` rồi coi tiền chưa bị thu. Cần reconciliation với payment provider/audit.
4. **Cố định hoặc tái tạo projection.** Invalidate cache cũ, rebuild graph/read model theo snapshot nguồn và event đủ điều kiện; không để event cũ ghi đè phiên bản mới.
5. **Ghi lại mốc dữ liệu có thẩm quyền** và theo dõi chênh lệch revision/sequence giữa các kho.

Nếu event bus/outbox là nguồn để tái dựng projection, cần đảm bảo **retention** của event dài hơn cửa sổ mất mát/phục hồi mong muốn. Event đã hết hạn khỏi broker hoặc đã bị xóa khỏi outbox có thể khiến rebuild không thể hoàn tất nếu không có snapshot nền khác.

### 12.2. Outbox giúp tránh mất dấu thay đổi, nhưng cũng cần backup

Trong một transaction phù hợp, lưu business mutation và outbox event ở cùng một kho có thể tránh tình huống database commit mà event chưa được ghi nhận. Publisher sau đó chuyển outbox sang broker và consumer cập nhật Redis/Cassandra/Neo4j.

Tuy nhiên:

- Backup của nguồn cần bao gồm outbox hoặc dữ liệu đủ để tái tạo event, nếu đó là thành phần cần cho DR.
- Publisher có thể phát lại message sau recovery; consumer phải **idempotent**.
- Event đến sai thứ tự cần được kiểm soát bằng revision/sequence hoặc cơ chế merge đúng nghiệp vụ.
- Backup MongoDB ở mốc trước một giao dịch không tự hoàn tác email đã gửi hoặc khoản thanh toán ở hệ ngoài.

**Độ bền nội bộ database không đồng nghĩa nhất quán nghiệp vụ xuyên nhiều hệ thống.** Quy trình DR phải bao gồm cả cơ chế phát lại, idempotency và reconciliation.

## 13. Java: xử lý kết quả ghi chưa rõ sau timeout

Khi Java driver gửi một lệnh và nhận timeout, có hai khả năng:

1. Lệnh **chưa được thực hiện**, hoặc đã bị từ chối.
2. Lệnh **đã được commit/ACK ở server**, nhưng response không đến client.

Vì thế không thể viết:

```java
// SAI với thao tác không idempotent:
try {
    inventory.decrement(productId);
} catch (Exception error) {
    inventory.decrement(productId); // Có thể trừ hai lần!
}
```

Để phục hồi an toàn, dùng **operation ID** và một quy trình xử lý kết quả rõ ràng:

```java
import java.util.Optional;

enum OperationStatus {
    APPLIED, REJECTED, UNKNOWN
}

interface DurableOrderStore {
    OperationStatus submit(
        String tenantId, String orderId,
        String operationId, long expectedRevision);

    Optional<OperationStatus> findResult(
        String tenantId, String operationId);
}
```

Đây là hợp đồng kiến trúc, không phải adapter hoàn chỉnh. Triển khai đúng yêu cầu **đánh dấu operation ID và mutation được phối hợp atomically trong phạm vi datastore có thẩm quyền**. Nếu chỉ lưu operation ID ở Redis cache mà order ở MongoDB, một crash giữa hai thao tác vẫn có thể khiến hệ thống nhầm một yêu cầu là chưa xử lý hoặc đã xử lý.

### 13.1. Phân biệt kết quả với mức ACK

| Tín hiệu Java quan sát được | Ý nghĩa nên hiểu |
|---|---|
| Lệnh trả thành công | Server/driver đã báo đạt hợp đồng ACK đã cấu hình |
| CAS không khớp | Điều kiện ghi thất bại theo trạng thái được kiểm tra; không phải lỗi mạng |
| Unique constraint thất bại | Đụng khóa duy nhất; có thể là request lặp hoặc xung đột nghiệp vụ |
| Timeout/connection reset | Kết quả có thể **chưa xác định**; cần đọc lại trạng thái/idempotency |
| Session/transaction bị retry | Code callback có thể chạy lại theo cơ chế driver/framework |
| Failover ngay sau khi write | Dữ liệu giữ được đến đâu phụ thuộc chính sách ACK, journal/replication và topology |

Việc bật retry của driver, đặt `@Transactional` hoặc chuyển từ API sync sang reactive **không làm thao tác nghiệp vụ trở nên tự động idempotent**. Mỗi lớp phải xử lý theo đúng phạm vi bảo đảm của nó.

### 13.2. Gợi ý quan sát thay vì log dữ liệu nhạy cảm

Ứng dụng nên ghi các thông tin được phép: logical datastore name, operation ID, loại lỗi đã phân loại, loại thao tác, write concern/consistency policy (nếu không nhạy cảm), thời gian và trace ID. Không in connection URI có mật khẩu, token, toàn bộ document, Redis payload, CQL/Cypher bind values hay object cấu hình chứa secret.

Khi phục hồi, có thể tra audit bằng operation ID để xác định request nào đã được xác nhận với người dùng nhưng không xuất hiện ở bản khôi phục. Không sử dụng hệ thống log nghiệp vụ như **backup duy nhất** nếu retention, tính toàn vẹn hoặc khả năng replay chưa được thiết kế.

## 14. Bảo vệ bản backup và quản lý vòng đời dữ liệu

Backup giúp khôi phục dữ liệu nhưng đồng thời tạo **một bản sao dữ liệu nhạy cảm mới**. Nếu bản sao này bị truy cập trái phép, mức độ thiệt hại có thể lớn hơn một lỗ hổng ở API vì backup thường chứa cả những trường bị che bởi projection hoặc không còn hiển thị trên ứng dụng.

### 14.1. Bảo mật backup

| Biện pháp | Mục tiêu |
|---|---|
| Mã hóa khi truyền và khi lưu | Giảm nguy cơ lộ dữ liệu khi chuyển/đặt backup |
| KMS/secret management và quyền giải mã riêng | Không đặt khóa giải mã cạnh file backup ở nơi mọi operator đều đọc được |
| RBAC và tài khoản backup chuyên biệt | Giới hạn quyền tạo, đọc, xóa, restore backup |
| Lưu tại fault domain độc lập | Không mất cả dữ liệu và backup khi một disk/zone/region gặp sự cố |
| Immutable/versioned backup khi phù hợp | Chống xóa hoặc sửa backup trái phép và ransomware |
| Checksum và kiểm thử restore định kỳ | Phát hiện backup thiếu/hỏng trước lúc khẩn cấp |
| Audit và retention theo quy định | Biết ai tạo/tải/khôi phục bản sao; không giữ dữ liệu vô hạn |

Không nêu một chính sách “giữ backup càng lâu càng tốt” chung cho mọi doanh nghiệp. **Retention và xóa dữ liệu** có thể chịu yêu cầu pháp lý, chính sách nội bộ, cam kết với người dùng và chi phí. Quy trình khôi phục cần nhận diện dữ liệu đã bị xóa theo yêu cầu hợp lệ sau ngày backup; không âm thầm tái xuất bản dữ liệu đó chỉ vì bản cũ vẫn còn.

### 14.2. Kiểm tra restore, không chỉ backup job

Một quy trình tự động có thể:

1. Xác minh file và metadata backup đã xuất hiện ở nơi lưu độc lập.
2. Thử khôi phục vào môi trường cô lập theo lịch.
3. Khởi động database với đúng phiên bản/cấu hình.
4. Chạy một bộ truy vấn và kiểm tra số lượng, unique constraints, transaction invariants.
5. Ghi thời gian từng giai đoạn và kết luận RTO/RPO thực tế.
6. Xóa dữ liệu test theo quy trình và ghi audit của lần restore.

Không nên thử phục hồi bằng cách ghi đè production. Nếu có dữ liệu nhạy cảm, môi trường thử restore phải được bảo vệ như production hoặc có quy trình khử nhận diện đúng yêu cầu.

## 15. Ma trận kiểm thử sự cố và chỉ số vận hành

Đối với từng kho, cần ít nhất một lần thử **khởi động lại có kiểm soát**, một kịch bản mất node và một kịch bản khôi phục dữ liệu logic từ backup. Kiểm thử quan trọng nhất là **bảo toàn các bất biến nghiệp vụ**, không chỉ kiểm tra port database mở.

| Kịch bản kiểm thử | Điều phải xác minh |
|---|---|
| Kill process ngay sau các lệnh ghi | Những write nào được ACK, những write nào sống sót theo chính sách durability? |
| Mất một node có replica | Dịch vụ failover được không? Client reconnect, retry và đọc sau ghi có đúng hợp đồng? |
| Xóa nhầm một tập dữ liệu | Có thể chọn mốc backup trước sự cố và phục hồi đúng không? |
| Mất ổ dữ liệu và journal cùng nhau | Có bản backup độc lập hoặc replica đủ điều kiện không? |
| Redis chạy với RDB-only rồi crash trước snapshot kế | Có chấp nhận cửa sổ mất dữ liệu không? Cache có thể warmup? |
| Redis chạy AOF với các chính sách fsync | Đo độ trễ ghi và cửa sổ dữ liệu mất trên môi trường test |
| Cassandra restore snapshot SSTable cũ | Có tránh lỗi schema/topology và xử lý tombstone/repair đúng quy trình không? |
| Neo4j khôi phục graph | Constraints, node/relationship counts, pattern traversal và transaction có đúng không? |
| Restore nguồn chính về thời điểm T nhưng projection ở T+5 | Invalidation/reconciliation có tránh giữ lại trạng thái trái nguồn không? |
| Replay cùng outbox event hai lần | Consumer không tạo tác dụng kép |
| Backup không có khóa giải mã hoặc thiếu log chain | Quy trình phát hiện và báo lỗi từ trước, không đến ngày sự cố mới biết |
| Dữ liệu có TTL/đã yêu cầu xóa | Không phục hồi và phục vụ trái chính sách vòng đời dữ liệu |

### 15.1. Các metrics nên theo dõi

- Thời điểm **backup hợp lệ gần nhất** và lần restore drill thành công gần nhất.
- Backup job duration, kích thước file, tốc độ upload, tỷ lệ lỗi và kiểm tra checksum.
- Thời gian khởi động phục hồi, restore dữ liệu, rebuild index, đưa traffic trở lại.
- Replication lag, replica health, failover duration và số request gặp timeout.
- Lỗi disk/fsync/journal, dung lượng log còn lại, thời gian checkpoint/flush/compaction.
- Redis AOF rewrite failures, RDB snapshot failures, memory pressure, cache hit/miss khi warmup.
- Cassandra pending compactions, commit log pressure, backup age, read/write timeouts.
- Neo4j checkpoint/transaction log health, transaction errors, backup success và độ trễ projection.
- Độ trễ event/outbox, số event chưa được áp dụng, số lần replay và số lỗi reconciliation.

Không nên so sánh các metrics như “journal bytes” giữa các kho như thể chúng có cùng ý nghĩa. Hãy dùng chúng để xác minh từng hợp đồng độ bền và phục hồi đã công bố.

## 16. Những hiểu nhầm phổ biến

| Nhận định sai | Vì sao sai? | Cách hiểu đúng |
|---|---|---|
| “Có replica nên không cần backup” | Lệnh xóa nhầm/corruption có thể lan sang replica | Replication phục vụ khả dụng và một số bảo đảm dữ liệu; backup phục vụ lịch sử độc lập |
| “Journal là bản ghi mọi sự kiện nghiệp vụ mãi mãi” | Journal phục vụ recovery, có retention/rewrite và nội dung engine-specific | Audit/event log là một thiết kế dữ liệu riêng |
| “Checkpoint là PITR” | Checkpoint chỉ là mốc trạng thái engine | PITR cần backup, chuỗi log và công cụ hỗ trợ |
| “Driver trả ACK thì không thể mất dữ liệu” | ACK có nhiều mức; lỗi lớn hơn fault model vẫn có thể phá dữ liệu | Cấu hình và kiểm chứng write concern/sync/replication |
| “Redis AOF everysec tuyệt đối mất tối đa 1 giây” | Flush, hệ điều hành, phần cứng và fault model phức tạp hơn | Coi là mục tiêu/chính sách có rủi ro và kiểm thử |
| “Cassandra QUORUM = backup của nhiều node” | Replica cùng chứa các xóa/cập nhật và không cung cấp lịch sử độc lập | Thiết kế backup/snapshot riêng |
| “Copy file database đang chạy là snapshot tốt” | File có thể không cùng một mốc nhất quán | Dùng công cụ/quy trình backup chính thức |
| “Neo4j bookmark là mốc để restore” | Bookmark chủ yếu phục vụ quan hệ nhân quả của phiên đọc/ghi | Backup/transaction logs mới liên quan khôi phục |
| “Restore thành công nghĩa là dữ liệu ứng dụng đúng” | Cache/projection hoặc dịch vụ ngoài có thể đang ở revision khác | Reconciliation và kiểm thử bất biến nghiệp vụ |
| “Chỉ cần restore nhanh là đạt RPO” | RTO và RPO đo hai khía cạnh khác nhau | Đo riêng lượng dữ liệu mất và thời gian phục vụ trở lại |
| “Timeout tức là lệnh chưa ghi” | Response có thể mất sau khi commit | Idempotency và kiểm tra lại operation ID |
| “Dữ liệu backup cũ luôn có thể trả ra cho client” | TTL, revocation và yêu cầu xóa có thể đã thay đổi | Phục hồi kèm kiểm tra chính sách vòng đời |

## 17. Tình huống thực hành tổng hợp

Một ứng dụng thương mại điện tử có kiến trúc:

```mermaid
flowchart LR
    J[Java application] --> M[(MongoDB: products và orders)]
    J --> R[(Redis: cache)]
    J --> C[(Cassandra: audit events)]
    J --> N[(Neo4j: recommendation graph)]
    M --> O[Outbox / event publisher]
    O --> R
    O --> C
    O --> N
```

Giả định:

- MongoDB là nguồn có thẩm quyền cho order, với yêu cầu **RPO mục tiêu 1 phút** khi mất node và **RTO 30 phút** khi phải restore.
- Redis cache được phép mất hoàn toàn nhưng cần phục hồi khả năng đọc trong vài phút.
- Cassandra phải giữ event audit trong phạm vi retention; việc rebuild tùy thuộc event nguồn còn tồn tại.
- Neo4j là read model có thể dựng lại từ dữ liệu và sự kiện nguồn khi đủ khả năng replay.

### 17.1. Bài tập thiết kế chính sách

1. Với mỗi kho, phân biệt cơ chế **restart/crash recovery**, **failover** và **restore từ backup**.
2. Thiết kế một lịch backup cho MongoDB và cơ chế bảo vệ log/snapshot cần thiết để đạt yêu cầu RPO. Nêu rõ **cần kiểm tra topology/phiên bản** chứ không chỉ đặt lịch backup.
3. Giải thích khi nào Redis không cần restore RDB/AOF và cách hạn chế cache stampede khi khởi động rỗng.
4. Mô tả vì sao snapshot SSTable của Cassandra trên cùng ổ không bảo vệ trước mất ổ; các thành phần cần lưu ngoài node là gì?
5. Nếu Neo4j bị mất graph nhưng order vẫn nằm ở MongoDB, điều kiện nào phải có để rebuild recommendation graph từ event?
6. Khi một bản backup MongoDB khôi phục đến 10:00 nhưng Redis cache phản ánh thay đổi đến 10:10, luồng đọc và reconcile phải làm gì?
7. Nếu một khoản thanh toán đã được xác nhận lúc 10:08 và nguồn order phải restore tới 10:00, **những thông tin bên ngoài database nào** cần đối chiếu để tránh thu tiền hai lần?
8. Đề xuất một restore drill có thể đo độc lập RPO và RTO, và mô tả cách báo cáo kết quả.

### 17.2. Câu hỏi tự kiểm tra

1. Journal và checkpoint phối hợp thế nào để giảm thời gian phục hồi sau crash?
2. Vì sao snapshot nội bộ của engine không tự là backup độc lập?
3. Oplog MongoDB khác WiredTiger journal ở mục đích sử dụng nào?
4. `w:1` và `w:"majority"` diễn đạt khác nhau về điều kiện ACK ra sao?
5. Redis RDB khác AOF về cách lưu thay đổi và nguy cơ mất dữ liệu thế nào?
6. Vì sao AOF rewrite không đồng nghĩa dữ liệu audit của từng lệnh được giữ mãi?
7. Cassandra commit log, memtable, SSTable và compaction khác nhau ở vai trò nào?
8. Vì sao backup SSTable cũ và tombstone cần được xử lý thận trọng?
9. Transaction log/checkpoint của Neo4j liên quan thế nào tới crash recovery? Bookmark có phải backup không?
10. RPO và RTO khác nhau thế nào trong trường hợp có backup mỗi giờ nhưng restore mất bốn giờ?
11. Tại sao replica không giúp “undo” một thao tác xóa nhầm đã được nhân bản?
12. Nếu timeout xuất hiện sau lệnh ghi, vì sao retry không có operation ID có thể nguy hiểm?
13. Restore các kho tới những thời điểm khác nhau gây ra kiểu sai lệch nào?
14. Vì sao một ứng dụng có TTL/retention không thể phục hồi backup cũ rồi coi toàn bộ dữ liệu cũ là hợp lệ?

**Ghi nhớ:** **Journal/WAL** chủ yếu giúp engine phục hồi sau crash; **checkpoint** giảm khối lượng log phải xử lý; **snapshot/backup** tạo những mốc để khôi phục dữ liệu; **replication** hỗ trợ khả dụng và một số mức độ bền, nhưng không thay thế backup lịch sử. MongoDB có WiredTiger journal cùng oplog replication; Redis có RDB/AOF theo chính sách persistence; Cassandra có commit log, memtable, SSTable và snapshot; Neo4j có transaction log, checkpoint và công cụ backup tương ứng. Ứng dụng Java phải hiểu hợp đồng ACK, xử lý timeout/idempotency, đặt mục tiêu RPO/RTO và **thử phục hồi thực tế**, đặc biệt khi dữ liệu được sao chép và đồng bộ giữa nhiều kho.
