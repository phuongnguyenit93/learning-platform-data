# Đối chiếu cấu hình độ bền với mức mất dữ liệu có thể chấp nhận

## 1. Bài toán: lệnh ghi thành công có nghĩa dữ liệu không thể mất?

Một ứng dụng Java vừa xác nhận đơn hàng, trả HTTP 200 và hiển thị **“Đơn đã được ghi nhận”**. Một phút sau, máy chủ lưu trữ mất điện, một node bị thay, vùng triển khai mất kết nối hoặc người vận hành xóa nhầm dữ liệu. Câu hỏi không chỉ là *database đã trả ACK chưa*, mà là:

- Ghi đã đến bộ nhớ RAM, bộ đệm hệ điều hành, transaction/commit log hay thiết bị lưu trữ bền vững?
- Có bao nhiêu bản sao **độc lập về miền lỗi** đã nhận và giữ dữ liệu?
- Khi một node, cả vùng hoặc toàn cụm không còn sẵn sàng, bản ghi cuối cùng có thể khôi phục đến mốc nào?
- Đơn hàng được coi là thành công ở **thời điểm nào**, và tổ chức chấp nhận mất tối đa bao nhiêu dữ liệu đã xác nhận?
- Backup có thực sự phục hồi được không, cần bao lâu và có tạo lại được dữ liệu nhất quán giữa các kho?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, hệ thống Java truy cập MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Chủ đề thuộc chương **Độ bền và vòng đời**, tập trung vào việc biến yêu cầu nghiệp vụ về mất dữ liệu thành **chính sách ghi, replication, persistence, backup, recovery và kiểm thử** phù hợp từng loại datastore.

**Mục tiêu học tập:** người học có thể định nghĩa RPO/RTO theo từng nhóm dữ liệu, phân biệt ghi được xác nhận với dữ liệu bền vững, cấu hình Java driver đúng phạm vi trách nhiệm, nhận diện giới hạn của từng cơ chế và chứng minh khả năng phục hồi bằng các bài thử có bằng chứng.

## 2. Bốn câu hỏi khác nhau về dữ liệu “an toàn”

| Câu hỏi | Khái niệm chính | Ví dụ |
|---|---|---|
| Ghi đã được máy chủ **chấp nhận** chưa? | Write acknowledgment | Client nhận kết quả update thành công |
| Sau lỗi tiến trình/OS/mất điện, dữ liệu có còn không? | Local durability | Log đã được đồng bộ xuống thiết bị lưu trữ bền vững theo cơ chế engine |
| Sau mất một node/zone, còn bản sao dùng được không? | Replication và failure-domain placement | Có bản sao được xác nhận ở những failure domain độc lập |
| Sau thao tác xóa nhầm/ransomware/lỗi phần mềm trên mọi replica, có phục hồi được không? | Backup, PITR, restore | Khôi phục đến thời điểm trước khi xóa |

Các câu trả lời **không thay thế cho nhau**. Ba replica đang giữ cùng một bản ghi không đồng nghĩa có ba bản sao backup. Một thao tác có thể được majority xác nhận nhưng vẫn không bảo vệ khỏi xóa nhầm được nhân bản sang mọi node. Ngược lại, backup đêm qua bảo vệ khỏi thảm họa mất toàn cụm nhưng không chứa những đơn được tạo sau thời điểm backup.

### 2.1. Luồng ghi giản lược

~~~mermaid
flowchart LR
    A[Java caller] --> B[Driver / network]
    B --> C[Coordinator / primary]
    C --> D[Memory / write buffer]
    C --> E[Journal / commit log]
    C --> F[Replica khác]
    E --> G[Durable storage]
    D --> H[Data files / checkpoint]
    G --> I[Snapshot / backup / archive]
    F --> J[Failure domain khác]
~~~

Sơ đồ minh họa các cơ chế thường gặp, **không** phải thứ tự chính xác cho cả bốn công nghệ. MongoDB, Redis, Cassandra và Neo4j dùng các giao thức khác nhau: có hệ ghi log trước khi xác nhận, có hệ replication bất đồng bộ, có hệ cung cấp quyền điều khiển write concern, có hệ do transaction commit quản lý. Phải dựa vào **ngữ nghĩa của phiên bản và cấu hình thực tế**, không suy từ tên tham số chung.

### 2.2. “ACK” không phải một bảo đảm duy nhất

Ba câu trả lời sau có thể hoàn toàn khác nhau:

1. **ACK từ một node:** node nhận và áp dụng lệnh theo chính sách cục bộ.
2. **ACK sau nhiều replica:** đủ các bản sao cần thiết đã xác nhận theo consistency/write concern.
3. **ACK sau log bền vững:** log hoặc dữ liệu đã được đồng bộ theo chính sách lưu trữ.

Một engine có thể kết hợp các bước trên trước khi trả success, nhưng mức độ kết hợp phụ thuộc cấu hình. Cần đọc đúng hợp đồng: replica đã nhận vào bộ nhớ hay fsync? Write timeout xảy ra ở pha nào? Client nhận lỗi có chắc lệnh chưa được áp dụng không?

## 3. RPO và RTO: biến “không muốn mất dữ liệu” thành chỉ tiêu đo được

**Recovery Point Objective (RPO)** là khoảng dữ liệu theo thời gian tối đa có thể chấp nhận mất khi phục hồi từ một sự cố **đã định nghĩa**. **Recovery Time Objective (RTO)** là khoảng thời gian mục tiêu để khôi phục dịch vụ tới trạng thái hoạt động chấp nhận được.

Ví dụ: nếu RPO là 5 phút và chỉ còn backup tại thời điểm 10:00 khi thảm họa xảy ra lúc 10:04, điểm phục hồi có thể thiếu các thay đổi từ sau 10:00. Nếu RTO là 30 phút, kế hoạch phải chứng minh khả năng phục hồi hệ thống phục vụ yêu cầu trong khoảng mục tiêu, không chỉ bắt đầu chạy restore trong 30 phút.

| Đặc tính | RPO | RTO |
|---|---|---|
| Câu hỏi | Có thể mất dữ liệu trong khoảng thời gian bao lâu? | Dịch vụ có thể gián đoạn bao lâu? |
| Đơn vị thường dùng | Giây, phút, giờ; có thể chuyển thành số giao dịch có nguy cơ mất | Giây, phút, giờ |
| Cần gì để đo? | Mốc ghi cuối được xác nhận so với mốc dữ liệu đã khôi phục | Từ khi phát hiện sự cố đến khi dịch vụ đạt điều kiện phục vụ |
| Biện pháp | Replication, journaling/fsync, backup liên tục, PITR, giảm độ trễ nhân bản | Failover, automation, restore drill, hạ tầng dự phòng |
| Câu hỏi về kinh doanh | Mất đơn hàng mới nhất có chấp nhận được không? | Khách có thể chờ hệ thống phục hồi bao lâu? |

### 3.1. RPO = 0 có điều kiện, không phải “bất khả mất dữ liệu”

Yêu cầu **RPO=0** thường có nghĩa không chấp nhận mất **những giao dịch đã được xác nhận thành công trong phạm vi sự cố được nêu**. Không nên suy rằng mọi hệ thống đều có thể chứng minh mất dữ liệu bằng 0 dưới mọi hoàn cảnh: lỗi đồng thời nhiều miền, lỗi firmware/storage, sai cấu hình, thao tác xóa nhầm hoặc thảm họa vượt khỏi miền bảo vệ đều cần phân tích riêng.

Muốn hứa RPO=0 cho một loại sự cố, cần chỉ rõ:

- **Mốc xác nhận thành công** mà client nhìn thấy.
- **Miền lỗi** được thiết kế để chịu đựng (mất tiến trình, node, availability zone, region…).
- **Số bản sao / log bền vững** đã xác nhận trước mốc success.
- **Cơ chế phục hồi** chọn replica nào, tránh rollback dữ liệu đã được xác nhận.
- **Các ngoại lệ** như xóa dữ liệu hợp lệ nhưng sai nghiệp vụ, sự cố nhiều miền hoặc dữ liệu ngoài transaction.

### 3.2. Ước lượng ảnh hưởng của một RPO

Giả sử hệ thống trung bình có 200 sự kiện ghi/giây và các sự kiện phân bố tương đối đều. Với RPO 5 phút, **số sự kiện sinh trong khoảng đó** ước tính là:

\[
200 \times 5 \times 60 = 60\,000
\]

Đây là **ước lượng số sự kiện có nguy cơ thiếu trong cửa sổ phục hồi**, không khẳng định đúng 60.000 sự kiện sẽ mất. Giá trị tiền tệ, mức ưu tiên và khả năng tạo lại mỗi sự kiện có thể khác nhau; không nên chỉ dùng tổng số dòng để đánh giá thiệt hại.

### 3.3. RPO của từng nhóm dữ liệu có thể khác

| Loại dữ liệu | Ví dụ yêu cầu minh họa | Cách tư duy thiết kế |
|---|---|---|
| Ghi nhận đơn hàng đã xác nhận | Không chấp nhận mất đơn đã báo thành công trong lỗi node/zone đã tính | Xác nhận ghi đủ mạnh trong nguồn chính; dự phòng nhiều failure domain và restore/PITR |
| Giao dịch thanh toán / sổ cái | RPO cực thấp, cần đối soát được với cổng thanh toán | Nguồn chính có bất biến, idempotency, audit và phương án reconciliation |
| Redis cache trang sản phẩm | Có thể mất toàn bộ cache, rebuild từ nguồn chính | Không cần áp cùng chuẩn durability với đơn hàng |
| Cassandra activity projection | Có thể chậm vài phút nếu có nguồn event bền vững để replay | Event ID, checkpoint, replay, đối soát |
| Neo4j recommendation graph | Có thể rebuild theo batch, chấp nhận trễ phụ thuộc SLA | Snapshot + source event / job rebuild |
| Cấu hình quyền truy cập | Có thể cần khả năng phục hồi mạnh và audit | Không coi là “cache thông thường” nếu ảnh hưởng an toàn hoặc quyền |

Các mức trên là **ví dụ thảo luận**; sản phẩm thực tế phải quyết định bằng đánh giá tác động kinh doanh, pháp lý và vận hành.

## 4. Xác định failure model trước khi chọn tham số

Cấu hình có thể tốt cho một loại lỗi nhưng không bảo vệ khỏi loại lỗi khác.

| Sự cố | Điều gì có thể mất? | Cơ chế nên kiểm chứng |
|---|---|---|
| Process bị kill nhưng OS còn chạy | Dữ liệu chỉ nằm trong bộ nhớ process, thao tác chưa commit | Transaction/commit semantics, log, restart recovery |
| OS crash, máy mất điện đột ngột | Dữ liệu chưa fsync hoặc lưu trữ không giữ đúng cam kết | Journal/commit log, fsync, storage barrier, UPS |
| Hỏng đĩa hoặc mất VM/node | Bản sao chỉ có trên node đó | Replication ở các host/zone độc lập |
| Mất cả availability zone | Toàn bộ bản sao trong zone đó | Placement đa AZ, failover, quorum còn lại |
| Mất cả region | Các bản sao/backup cùng region có thể mất | Đa region hoặc backup offsite và kế hoạch khôi phục |
| Network partition | Replica nhìn thấy các tập thay đổi khác nhau; timeout | Giao thức nhất quán, quorum, policy đọc/ghi/failover |
| Lỗi triển khai schema/logic | Dữ liệu bị ghi sai hàng loạt và nhân bản tới mọi replica | Khả năng rollback/reprocess và PITR |
| Xóa nhầm hoặc ransomware | Dữ liệu chính và replica đều có thể bị xóa/biến đổi | Backup độc lập, immutable/offline, kiểm thử restore |
| Hết hạn TTL theo chính sách | Dữ liệu bị loại *đúng theo cấu hình* dù vẫn cần nghiệp vụ | Retention contract, TTL audit, backup policy |
| Hỏng dữ liệu âm thầm | Dữ liệu còn file nhưng không đọc/khôi phục đúng | Checksum/integrity checks, scrub, restore verification |

Nếu yêu cầu “không mất sau mất một node”, chỉ một replica trong RAM có thể chưa đủ. Nếu yêu cầu “khôi phục trước lệnh DELETE nhầm ngày hôm qua”, đồng bộ replication nhiều node lại không đủ; cần backup theo thời điểm.

### 4.1. Failure domain quan trọng hơn số replica thuần túy

Ba bản sao đặt trên ba VM cùng một ổ đĩa logic hoặc cùng một availability zone có thể gặp lỗi đồng thời. Khi đánh giá durability phải ghi rõ **node, host, rack, zone, region và hệ thống backup** tách nhau ra sao.

### 4.2. Phần mềm không thể tự bảo đảm phần cứng trung thực

Một lời gọi <code>fsync</code> chỉ có ý nghĩa khi hệ điều hành, tầng filesystem và thiết bị lưu trữ tuân thủ cơ chế bền vững được công bố. Storage có bộ đệm volatile, lỗi controller hoặc mất điện hàng loạt cần được xét riêng. Bài thực hành trong container không chứng minh được mọi bảo đảm của phần cứng production.

## 5. Độ bền của từng thao tác và vòng đời dữ liệu không phải một thứ

**Durability của thao tác** hỏi: sau khi đã xác nhận ghi, thay đổi có sống sót qua một lỗi cụ thể không?

**Lifecycle/retention** hỏi: dữ liệu phải được giữ bao lâu; khi nào được xóa, chuyển sang lưu trữ lạnh, archive, backup và phục hồi?

Ví dụ một đơn đã được ghi bền vững có thể bị xóa sau 30 ngày vì TTL cấu hình sai. Đây không phải thất bại của journaling; đó là sai sót trong **chính sách vòng đời**.

| Cơ chế | Mục đích | Không thể thay thế |
|---|---|---|
| Commit/journal/commit log | Phục hồi ghi sau process/OS crash theo guarantee | Backup dài hạn, nhân bản ra nơi khác |
| Replication | Sống sót trước lỗi node/zone và hỗ trợ đọc | Bản sao độc lập trước xóa nhầm |
| Snapshot | Điểm dữ liệu nền để restore | Mọi thay đổi sau snapshot |
| Incremental backup/log archive | Thu hẹp khoảng mất và phục hồi gần thời điểm mong muốn | Mọi vấn đề consistency giữa nhiều kho |
| Point-in-time recovery (PITR) | Khôi phục tại một mốc trước lỗi logic, theo tính năng và cấu hình | Bảo đảm không mất dữ liệu phát sinh sau mốc khôi phục |
| TTL / expiration | Tự động giảm dữ liệu theo thời gian | Cam kết backup/retention nghiệp vụ |
| Compaction / cleanup | Tối ưu storage và xóa dữ liệu không còn hữu dụng | Bản sao backup độc lập |

Vì vậy, khi đối chiếu mức mất dữ liệu có thể chấp nhận, luôn kết hợp **chính sách ghi** với **khả năng phục hồi** và **chính sách retention**.

## 6. MongoDB: write concern, journaling và ranh giới an toàn

### 6.1. Write concern trả lời câu hỏi nào?

MongoDB cung cấp <code>writeConcern</code> để caller yêu cầu mức xác nhận ghi từ replica set. Các lựa chọn thường gặp:

| Cấu hình khái niệm | Ý nghĩa chính | Giới hạn cần ghi nhận |
|---|---|---|
| <code>w: 1</code> | Đợi primary xác nhận theo ngữ nghĩa cấu hình | Ghi có thể bị rollback khi primary thay đổi trước khi được nhân bản đủ |
| <code>w: "majority"</code> | Đợi ghi được xác nhận theo đa số thành viên phù hợp với replica-set config | Không chống được xóa nhầm, lỗi logic hoặc mất mát vượt miền đa số |
| <code>j: true</code> | Yêu cầu chờ journaling theo cơ chế write concern | Không tự thêm replication sang zone khác |
| <code>wtimeout</code> | Giới hạn thời gian đợi đủ write concern | Timeout không chứng minh server chưa ghi |

Với replica set ba data-bearing voting members, majority thường tương ứng hai thành viên, nhưng quy tắc tính đa số chịu ảnh hưởng cấu hình voting members, arbiters và trạng thái topology. Không lấy “cluster có 3 node” làm bằng chứng hai data copy đã xác nhận trong mọi topology.

Một lựa chọn thực tế cho dữ liệu quan trọng là yêu cầu **majority acknowledgment và journaling** theo cấu hình server, cùng quy hoạch vị trí bản sao và backup. Mức bảo đảm chính xác cần kiểm tra theo phiên bản MongoDB, write-concern defaults và deployment.

### 6.2. Java Sync Driver: chọn mức xác nhận thay vì chỉ dùng default

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;
import java.util.concurrent.TimeUnit;

// database là MongoDatabase được khởi tạo và quản lý trước đó.
WriteConcern concern = WriteConcern.MAJORITY
        .withJournal(true)
        .withWTimeout(3, TimeUnit.SECONDS);

MongoCollection<Document> orders = database
        .getCollection("orders")
        .withWriteConcern(concern);

orders.updateOne(
        Filters.eq("_id", "ord-17"),
        Updates.set("status", "CONFIRMED"));
~~~

Cấu hình này áp dụng cho các thao tác qua collection đó, trong phạm vi mà driver và server hỗ trợ. Nếu nghiệp vụ dùng **transaction**, write concern cần được xác định phù hợp cho **transaction commit**, không chỉ ghi đè trên collection rồi giả định transaction tự kế thừa đúng mức mong muốn.

Mã ví dụ không tự giải quyết concurrent update; cần conditional update/version guard nếu không được phép ghi đè trạng thái. Đồng thời, <code>writeConcern</code> của một MongoDB operation **không** cung cấp transaction chung với Redis, Cassandra hoặc Neo4j.

### 6.3. Những tình huống vẫn có thể mất dữ liệu

**Primary crash trước khi majority xác nhận.** Nếu Java dùng <code>w:1</code>, primary có thể đã báo thành công nhưng thay đổi chưa đủ an toàn trong replica set; failover có thể khiến thay đổi đó bị rollback. Cần test chính xác trên topology và write concern đang dùng.

**Write concern timeout.** Nếu đợi majority quá lâu, client có thể nhận lỗi dù một hoặc nhiều node đã áp dụng ghi. Phải đối soát theo operation ID, không retry thao tác không idempotent chỉ vì timeout.

**Xóa nhầm được replicate.** Dùng <code>w:majority</code> không bảo vệ dữ liệu khỏi DELETE hợp lệ về mặt database nhưng sai về nghiệp vụ. Các replica có thể đồng bộ hóa cùng lỗi; cần backup và PITR.

**Mất toàn bộ failure domain.** Đa số node được đặt cùng một miền lỗi không đạt mục tiêu chống mất cả miền đó, dù phép đếm majority vẫn đúng.

### 6.4. Journal và backup khác nhau

Journal hỗ trợ crash recovery của engine; nó không thay thế bản sao lưu độc lập. Backup có thể là snapshot nhất quán theo cơ chế được hỗ trợ hoặc kết hợp dữ liệu nền và oplog/change history để phục hồi đến mốc thời gian nhất định, tùy bản triển khai và công cụ.

Khi thiết kế backup MongoDB, phải chứng minh:

1. Snapshot/backup có tính nhất quán đối với topology và thời điểm chụp.
2. Có thể giải mã/restore đúng phiên bản server, index và dữ liệu.
3. Nếu cần PITR, có đủ dải log và retention để khôi phục tới mốc mục tiêu.
4. Key mã hóa, thông tin cấu hình, quyền và metadata cần thiết cũng được backup an toàn.
5. Restore không phụ thuộc vào chính hệ thống backup đang gặp cùng sự cố.

## 7. Redis: RDB, AOF, replication và cache có thể mất theo thiết kế

Redis thường được dùng làm cache, nhưng cũng có ứng dụng dùng Redis làm hệ lưu trữ có trạng thái. **Hai trường hợp cần chính sách durability rất khác nhau.**

### 7.1. RDB snapshots

RDB ghi snapshot dữ liệu ở các thời điểm do cấu hình/tác vụ quyết định. Nếu chỉ bật snapshot định kỳ và tiến trình gặp sự cố, các ghi sau snapshot cuối có thể không nằm trong bản RDB có thể phục hồi.

Ví dụ nguyên tắc:

~~~text
10:00  Snapshot RDB hoàn tất
10:04  Ứng dụng ghi thêm 1000 key
10:05  Máy mất điện trước snapshot kế tiếp
Restore từ RDB 10:00 -> có thể thiếu ghi sau 10:00
~~~

Mức mất mát phụ thuộc lịch snapshot thực tế, trạng thái file, lỗi và các hình thức persistence khác. Không suy rằng cứ cấu hình snapshot mỗi 5 phút thì RPO được **bảo đảm cứng** đúng 5 phút trong mọi tình huống.

### 7.2. AOF và chiến lược fsync

Append Only File (AOF) lưu chuỗi thao tác để tái tạo trạng thái khi restart. Tùy phiên bản Redis, có thể dùng AOF với cách tổ chức file/rewrite khác nhau. Những lựa chọn <code>appendfsync</code> phổ biến có mục tiêu:

| Chính sách | Trade-off điển hình | Cần lưu ý |
|---|---|---|
| <code>always</code> | Đồng bộ dữ liệu AOF thường xuyên hơn, overhead ghi và latency cao hơn | Không thay thế kiểm thử storage/power failure hoặc backup |
| <code>everysec</code> | Cân bằng throughput và nguy cơ mất phần ghi mới nhất khi power failure | Thường nói đến khoảng một giây ở điều kiện bình thường, **không** là hard upper bound dưới mọi lỗi |
| <code>no</code> | Để hệ điều hành quyết định nhịp flush | Cửa sổ mất dữ liệu phụ thuộc OS/storage và tải |

Ví dụ cấu hình minh họa:

~~~text
appendonly yes
appendfsync everysec
~~~

Nếu Redis chỉ là cache có thể rebuild, có thể đánh giá cấu hình persistence nhẹ hơn hoặc thậm chí không cần lưu dữ liệu, **sau khi** xác minh rằng cache miss không làm mất một bất biến nghiệp vụ. Nếu Redis giữ session quan trọng, hàng đợi hoặc dữ liệu gốc duy nhất, không thể quyết định theo nhãn “Redis là cache” một cách máy móc.

### 7.3. Replication acknowledgement không đồng nghĩa fsync

Ví dụ ở Redis CLI:

~~~text
SET order:ord-17:status CONFIRMED
WAIT 1 1000
~~~

<code>WAIT 1 1000</code> yêu cầu chờ replica xác nhận lượng replication phù hợp cho những ghi trước đó trên **cùng connection**, và trả số replica đã xác nhận theo semantics của Redis. Điều này **không tự chứng minh**:

- Replica đã đồng bộ AOF xuống đĩa.
- Một failover chắc chắn chọn replica đã nhận ghi đó.
- Việc đọc từ mọi replica ngay lập tức có cùng giá trị.
- Đã có một quorum tuyến tính hay transaction xuyên Redis và MongoDB.

Ở những phiên bản triển khai có hỗ trợ, có thể đánh giá cơ chế như <code>WAITAOF</code> để chờ xác nhận persistence AOF theo phạm vi được hỗ trợ; vẫn phải kiểm tra kết quả, cấu hình persistence, khả năng failover và bảo đảm thực tế. Không coi WAIT/WAITAOF là thay thế tổng quát cho transactional data store.

### 7.4. TTL và eviction là mất dữ liệu có chủ đích

~~~java
// Lettuce sync API, connection được quản lý ngoài ví dụ.
redis.setex("cache:product:p-101", 60, "serialized-view");
~~~

Key có TTL và có thể bị loại do memory eviction tùy chính sách. Đây là **vòng đời của cache**, không phải “Redis bị mất durability”. Nếu dữ liệu đó là nguồn duy nhất cho một hành động không thể tạo lại, TTL hoặc eviction chính là rủi ro nghiệp vụ.

Đối với cache, mục tiêu thích hợp thường là **khả năng rebuild, tỷ lệ cache hit sau restart và thời gian phục hồi hiệu năng**, không phải RPO của dữ liệu gốc. Cần bảo vệ datastore nguồn khỏi cache stampede bằng rate limit, request coalescing và warm-up có kiểm soát.

### 7.5. Redis backup có giống RDB đang dùng để restart không?

RDB là một định dạng hữu ích cho snapshot/backup, nhưng bản snapshot chỉ nằm trên cùng node/volume không phải một chiến lược disaster recovery đầy đủ. Cần copy tới nơi độc lập, mã hóa/quản lý quyền, lưu nhiều phiên bản và thử restore. AOF rewrite hoặc replica sync không thay thế chính sách lưu trữ backup nhiều phiên bản để phục hồi trước lỗi logic.

## 8. Cassandra: consistency level và commit log là hai trục khác nhau

### 8.1. Ghi Cassandra diễn ra theo những thành phần nào?

Trong một mô hình write path đơn giản, coordinator đưa mutation tới các replica theo replication strategy; mỗi replica xử lý commit log và memtable theo semantics của engine. Các thành phần dữ liệu sau đó được flush thành SSTable và quản lý qua compaction.

~~~mermaid
flowchart TD
    A[Java CqlSession] --> B[Coordinator]
    B --> R1[Replica 1]
    B --> R2[Replica 2]
    B --> R3[Replica 3]
    R1 --> L1[Commit log + memtable]
    R2 --> L2[Commit log + memtable]
    R3 --> L3[Commit log + memtable]
    L1 --> S1[SSTables sau flush]
    L2 --> S2[SSTables sau flush]
    L3 --> S3[SSTables sau flush]
~~~

Commit log giúp phục hồi dữ liệu từ những thay đổi chưa flush thành SSTable. Nhưng **việc mutation được một replica chấp nhận** và **commit log đã được fsync xuống durable media** là hai mức khác nhau, phụ thuộc cấu hình.

### 8.2. Consistency level xác định bao nhiêu replica cần xác nhận

Với replication factor ba trong một datacenter, <code>LOCAL_QUORUM</code> thường yêu cầu hai replica phù hợp xác nhận trước khi báo success. Điều này tăng khả năng chịu lỗi node và lựa chọn consistency so với <code>ONE</code>, nhưng không trực tiếp điều khiển thời điểm fsync commit log.

Ví dụ Apache Cassandra Java Driver 4.x:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

// session được tạo một lần với đúng local datacenter và keyspace.
PreparedStatement insert = session.prepare(
    "INSERT INTO order_activity " +
    "(order_id, event_id, kind) VALUES (?, ?, ?)");

session.execute(insert.bind(
        "ord-17",
        java.util.UUID.fromString(
            "550e8400-e29b-41d4-a716-446655440000"),
        "CONFIRMED")
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM));
~~~

Cấu hình của driver ở đây quyết định **consistency level yêu cầu**, không tự đặt <code>commitlog_sync</code> ở các node Cassandra. Phải xem cả server-side commit log configuration và môi trường lưu trữ.

### 8.3. Commit log sync và độ bền sau mất điện

Cassandra có các chế độ đồng bộ commit log, thường gặp như <code>periodic</code>, <code>batch</code> và các lựa chọn tùy phiên bản (ví dụ group sync). Chi tiết tham số và default phụ thuộc major version, nên cần kiểm tra đúng tài liệu cho server đang dùng.

| Cơ chế khái niệm | Mục tiêu | Trade-off |
|---|---|---|
| Đồng bộ commit log theo chu kỳ | Tối ưu throughput; không chờ fsync cho từng mutation | Các ghi gần thời điểm power failure có nguy cơ chưa durable trên media |
| Chờ đồng bộ commit log trước xác nhận theo chế độ batch/group | Thu hẹp khoảng chưa được fsync theo semantics cấu hình | Tăng latency, I/O và độ nhạy với storage chậm |
| Nhân bản thêm replica | Giảm rủi ro lỗi độc lập của một node | Không thay nghĩa của fsync cục bộ hay bảo vệ toàn AZ nếu placement sai |

**Không có một công thức RPO đơn giản bằng đúng commitlog_sync_period.** Power loss, lỗi storage, tắc I/O, khả năng đồng bộ ở các replica và logic phục hồi đều ảnh hưởng dữ liệu được giữ lại. Tham số chu kỳ không thay thế fault-injection test.

### 8.4. Replication factor, topology và repair

Khi keyspace dùng <code>NetworkTopologyStrategy</code>, phải xác định replication factor **theo từng datacenter** và cách đặt replica trên rack/zone. <code>LOCAL_QUORUM</code> chỉ có ý nghĩa trong DC địa phương; không thể suy cùng một write đã có bản sao bền vững ở DC khác.

Cassandra repair/anti-entropy, hinted handoff và lifecycle của tombstone cần vận hành riêng. Chúng giúp hội tụ dữ liệu sau lỗi hoặc thiếu replica, nhưng **không phải bản backup bất biến**. Nếu một mutation xóa sai được đồng bộ tới các replica, quorum và repair có thể khiến xóa sai được lan rộng.

### 8.5. Snapshot, incremental backup và PITR

Cassandra có cơ chế snapshot dựa trên SSTable và công cụ incremental backup phù hợp; để khôi phục tới thời điểm chính xác hơn có thể cần thêm chiến lược lưu giữ commit log/archive và quy trình replay theo thiết kế hệ thống. Không mặc định chỉ bật incremental backup là có PITR tự động cho mọi phiên bản/cụm.

Trước khi dùng backup Cassandra để đáp ứng RPO, cần kiểm thử: snapshot nhất quán theo phạm vi nào, dữ liệu flush tới đâu, cách khôi phục schema/keyspace, token range/placement, commit log archive, tombstone và đối soát sau restore. Khôi phục đủ file không tự bảo đảm dữ liệu từ một batch nghiệp vụ xuyên nhiều partition là một transaction SQL nhất quán.

## 9. Neo4j: transaction log, cluster commit và khả năng khôi phục graph

Neo4j quản lý transaction của graph; những thay đổi đã commit phải được phục hồi dựa trên cơ chế lưu trữ/transaction log của deployment. Trong cluster, commit và replication/leadership có thêm ngữ nghĩa quorum theo phiên bản và topology.

### 9.1. Java Driver: commit một giao dịch có ý nghĩa trong Neo4j

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

final class GraphOrderWriter {
    private final Driver driver;

    GraphOrderWriter(Driver driver) {
        this.driver = driver;
    }

    void linkOrder(String orderId, String customerId) {
        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            session.executeWrite(tx -> {
                tx.run(
                    "MERGE (c:Customer {id: $customerId}) " +
                    "MERGE (o:Order {id: $orderId}) " +
                    "MERGE (c)-[:PLACED]->(o)",
                    Map.of(
                        "customerId", customerId,
                        "orderId", orderId
                    )).consume();
                return null;
            });
        }
    }
}
~~~

Ví dụ minh họa managed transaction của Neo4j Java Driver dòng 5.x. Cần đặt uniqueness constraints cho business ID để tránh duplicate khi nhiều writer chạy đồng thời. Driver có thể retry callback với một số lỗi transient; vì vậy callback không nên gọi dịch vụ thanh toán hay cập nhật Redis/Cassandra không có biện pháp idempotency.

Mã này chỉ đảm bảo theo phạm vi Neo4j; nó **không** commit đồng thời MongoDB, Redis và Cassandra. Cơ chế durability cụ thể của transaction log/cluster được cấu hình **trên server/deployment**, không suy từ việc <code>executeWrite</code> trả về.

### 9.2. Cluster replication không phải backup

Nếu đa số thành viên cần thiết trong cluster còn hoạt động, Neo4j có thể tiếp tục phục vụ theo topology và chế độ deployment. Nhưng một script Cypher xóa sai toàn bộ mối quan hệ có thể được commit và replicate như một thay đổi hợp lệ. Cần backup snapshot, transaction-log retention/restore khả dụng, kiểm soát quyền vận hành và thử phục hồi graph, index/constraint.

Khả năng backup online, hỗ trợ PITR và các tiện ích phục hồi phụ thuộc edition/version và cấu hình. Không thiết kế RPO dựa trên một chức năng mà bản triển khai hiện tại chưa được xác minh là hỗ trợ.

### 9.3. Chi phí khôi phục graph lớn

Neo4j không chỉ chứa node và property; các mối quan hệ, index và constraint cũng quyết định việc ứng dụng có truy vấn đúng sau restore. RTO có thể bị chi phối bởi thời gian tải dữ liệu, xác minh store, khởi động cluster, rebuild index và chạy smoke test. Phải đo toàn bộ các bước đó, không chỉ thời gian giải nén backup.

## 10. Đối chiếu cấu hình theo lớp bảo vệ

| Lớp / câu hỏi | MongoDB | Redis | Cassandra | Neo4j |
|---|---|---|---|---|
| **ACK ghi** | Write concern (w, journal, timeout) | ACK lệnh; WAIT/WAITAOF nếu phù hợp | Consistency level trên request | Transaction commit qua driver |
| **Crash recovery cục bộ** | Journal, data files | RDB/AOF tùy config | Commit log + SSTables | Transaction log + store files |
| **Chịu lỗi node** | Replica set và write concern/topology | Replication/failover, nhưng không mạnh như quorum tuyến tính mặc định | RF, replica placement và consistency level | Cluster replication/leadership |
| **Chịu mất AZ/region** | Placement đa failure domain / DR | Thiết kế replica, persistence, backup/offsite | NetworkTopologyStrategy và DC/backup | Cluster placement và DR/backup |
| **Khôi phục xóa nhầm** | Versioned backup/PITR khi được hỗ trợ | Snapshot/AOF archive/backup độc lập | Snapshot và archive/restore | Backup/restore graph + log khi hỗ trợ |
| **Mất dữ liệu có chủ đích** | TTL index/cleanup | TTL/eviction | TTL/tombstone | Job/retention được triển khai |
| **Driver Java trực tiếp quyết định tất cả?** | Không | Không | Không | Không |

Điểm dễ bỏ sót: driver có thể yêu cầu write concern/consistency, nhưng **không có nghĩa một cấu hình Java kiểm soát toàn bộ server filesystem, replica placement, snapshot, backup hoặc thao tác khôi phục**. Trách nhiệm được chia giữa application, DBA/platform, hạ tầng và quản trị rủi ro.

## 11. Một thang đánh giá độ bền có thể kiểm chứng

Thay vì đánh giá “MongoDB chắc chắn bền hơn Redis” theo thương hiệu, hãy lập thang mức bảo vệ cho **đúng loại sự cố**:

| Cấp đánh giá minh họa | Bằng chứng tối thiểu | Chưa đủ để kết luận |
|---|---|---|
| Ghi được chấp nhận | Lệnh trả ACK theo cấu hình | Sống sót sau power failure |
| Phục hồi process restart | Ghi rồi kill process, restart và đối chiếu | Sống sót sau mất điện/OS crash |
| Phục hồi power loss của node | Test kiểm soát power/VM failure trên storage đại diện | Mất cả zone/region |
| Chịu mất một node/zone | Replica ở failure domain độc lập, failover test và đối chiếu | Chống xóa nhầm hợp lệ được replicate |
| Restore từ backup | Backup độc lập + restore drill + kiểm tra dữ liệu | RPO/RTO nếu chưa đo thời điểm/độ trễ |
| Restore có mốc thời gian | PITR/log archive được kiểm chứng tới mốc hợp lệ | Mọi trạng thái của nhiều datastore tự nhất quán |
| Vận hành liên tục | Alert, runbook, quyền, retention, tập dượt định kỳ | Không có rủi ro ngoài mô hình đã kiểm thử |

Đây là **thang bằng chứng**, không phải chứng nhận do hệ quản trị nào phát hành. Mỗi mức phải kèm phiên bản, topology, cấu hình và kết quả thử.

## 12. Chọn chính sách durability cho một hệ thống nhiều kho

Xét kiến trúc ví dụ:

~~~mermaid
flowchart TB
    U[Order API - Java] --> M[(MongoDB Order + Outbox)]
    M --> E[Outbox relay / event stream]
    E --> R[(Redis cache)]
    E --> C[(Cassandra activity read model)]
    E --> N[(Neo4j relationship graph)]
    B[Backup + restore procedures] -.-> M
    B -.-> C
    B -.-> N
~~~

Giả sử MongoDB là **nguồn sự thật**, outbox event được ghi trong cùng transaction với Order, Redis/Cassandra/Neo4j là projection có thể dựng lại.

### 12.1. Yêu cầu của đơn hàng khác của cache

- **MongoDB Order + Outbox:** trước khi API trả success, transaction phải đạt chính sách write concern/durability đủ mạnh theo failure model. Cần đảm bảo outbox không bị thiếu nếu Order đã commit.
- **Redis:** nếu chỉ lưu cache, được phép mất dữ liệu vì có thể đọc lại từ MongoDB; ưu tiên cache rebuild và khả năng chịu stampede khi restart.
- **Cassandra:** nếu activity projection có thể replay từ event stream/outbox còn giữ, có thể cho phép độ trễ hoặc rebuild; phải quyết định retention source event dài hơn mọi thời gian outage có thể xảy ra.
- **Neo4j:** graph có thể rebuild từ source/event khi index, constraint và schema được bảo toàn; cần đánh giá thời gian rebuild so với RTO.
- **Nếu một projection chứa dữ liệu độc nhất không thể tái tạo**, nó không còn là projection đơn thuần. RPO của riêng kho đó cần được định nghĩa và bảo vệ tương ứng.

### 12.2. “RPO=0 của source” không tự suy ra RPO=0 của mọi projection

Nếu outbox nằm trong MongoDB và được bảo vệ đủ mạnh, **ý định phát sự kiện** có thể còn sau failover. Nhưng nếu Cassandra/Neo4j bị xóa và event log chỉ giữ 24 giờ, trong khi lỗi không được phát hiện suốt bảy ngày, ta không thể chắc chắn rebuild đầy đủ projection chỉ từ 24 giờ event.

Muốn tuyên bố projection “có thể tạo lại”, cần bảo toàn **dữ liệu gốc và lịch sử cần thiết** cho đủ thời gian, hoặc có snapshot projection và một dải event replay không đứt.

### 12.3. Số liệu ví dụ theo từng kho

| Kho / loại dữ liệu | RPO mục tiêu minh họa | RTO mục tiêu minh họa | Điều kiện chứng minh |
|---|---|---|---|
| MongoDB Order + Outbox | Không mất giao dịch đã ACK dưới lỗi một node/AZ trong phạm vi thiết kế | 15 phút cho failover hoặc 2 giờ cho restore lớn | Write concern, journal, placement, failover/restore drill |
| Redis cache | Có thể mất 100% cache | 10 phút để API ổn định sau warm-up | Fallback, rate limit, tránh cache stampede |
| Cassandra activity | Được phép chậm 5 phút và rebuild trong 2 giờ | 2 giờ cho một sự cố projection | Source event đủ retention, replay/idempotency |
| Neo4j graph | Được phép lùi 15 phút hoặc rebuild từ nguồn | 4 giờ phục hồi graph | Snapshot, log/replay, index/constraint và benchmark rebuild |

Các số chỉ là **đầu bài giả định**, không phải đặc tính mặc định của sản phẩm. Mỗi nhóm cần tách *RPO do mất dữ liệu* khỏi *độ trễ cập nhật projection khi hệ vẫn hoạt động*: một projection chậm 5 phút nhưng có thể replay đủ không nhất thiết có mất dữ liệu vĩnh viễn.

## 13. Độ bền phụ thuộc việc xác định thời điểm “success” ở API

Giả sử một lệnh ghi MongoDB được ACK với mức write concern yếu rồi API trả success, sau đó failover rollback lệnh. Từ góc nhìn khách hàng, dữ liệu đã “mất” vì họ đã được hứa thành công.

Ngược lại, nếu API chỉ trả <code>202 Accepted</code> kèm operation ID và ghi vào một hàng đợi durable đã được xác nhận, hợp đồng có thể là “yêu cầu đã được tiếp nhận để xử lý”, **không** phải “đơn đã hoàn thành”. Cần đảm bảo bước tiếp nhận ấy cũng có durability tương ứng.

### 13.1. Phân biệt ba trạng thái phản hồi

| Phản hồi | Khẳng định được phép đưa ra | Không nên ngầm hứa |
|---|---|---|
| <code>200/201</code> sau transaction commit | Nghiệp vụ đã hoàn tất ở phạm vi nguồn dữ liệu theo mức bảo đảm chọn | Mọi cache/projection đã cập nhật nếu không có bằng chứng |
| <code>202 Accepted</code> + operation ID | Yêu cầu đã được nhận theo hợp đồng hàng đợi/nguồn | Hiệu ứng nghiệp vụ đã xảy ra |
| Timeout / connection lost | Client không nhận được kết quả chắc chắn | Database nhất định chưa ghi hoặc đã rollback |

Nếu timeout ở thời điểm server đã commit nhưng phản hồi mất, retry không idempotent có thể sinh thao tác nghiệp vụ trùng. Cần idempotency key, version guard và truy vấn đối soát theo operation ID.

### 13.2. Mã Java định nghĩa ranh giới thành công

~~~java
record ConfirmResult(
        String orderId,
        long version,
        boolean committedInSource,
        boolean projectionsCaughtUp) {}

// Chỉ là contract minh họa.
// Nếu MongoDB đã commit nhưng projection chưa bắt kịp,
// trả committedInSource=true, projectionsCaughtUp=false.
// Không lấy Redis cache hit làm bằng chứng commit nguồn.
~~~

Trong API thực tế, có thể không cần expose hai boolean; nhưng **ý nghĩa của status code và field trả về** phải nhất quán với thời điểm và phạm vi durability đã cam kết.

## 14. RPO với backup và PITR: tính từ điểm phục hồi thực

Giả sử có full backup lúc 00:00 mỗi ngày và differential/incremental backup vào các mốc khác. Không thể chỉ lấy “backup chạy mỗi 24 giờ” để kết luận RPO production luôn 24 giờ vì backup có thể thất bại hoặc không restore được.

Một phép đo tại thời điểm drill:

~~~text
Disaster simulated at:       2026-11-29 10:00:00 UTC
Latest recoverable point:    2026-11-29 09:56:30 UTC
Data recovery gap observed:  3 phút 30 giây

Service ready for requests:  2026-11-29 10:28:00 UTC
Observed restoration time:   28 phút
~~~

Nếu mục tiêu RPO=2 phút và RTO=30 phút, bài thử này **không đạt RPO**, dù đạt RTO. Mọi timestamp dùng để đo phải được lấy từ cùng một quy chiếu đáng tin; với clock skew, cần log/sequence hoặc watermark có thể xác minh.

### 14.1. PITR cần cả điểm nền và chuỗi thay đổi

Để phục hồi tới T, thường cần:

1. Một **backup nền** nhất quán với yêu cầu công nghệ.
2. Các **log/change records** từ điểm nền đến T, liên tục và không bị đứt retention.
3. Công cụ có thể replay đúng thứ tự và giải quyết metadata/transaction phù hợp.
4. Phiên bản server/driver, khóa giải mã, schema/constraint và cấu hình cần thiết.
5. Thao tác **kiểm tra dữ liệu sau restore** và quy trình chuyển traffic.

Không mặc định mọi datastore hỗ trợ PITR với cùng mức độ tinh vi hay cùng công cụ. Khi không có PITR phù hợp, mục tiêu RPO phải dựa trên snapshot/backup hoặc source event có thể replay được.

### 14.2. Khôi phục nhiều datastore không có một snapshot nguyên tử tự nhiên

Một restore tại “10:00” cho MongoDB, Cassandra và Neo4j không tự bảo đảm ba nơi ở **cùng một version nghiệp vụ**. Mỗi hệ có mốc backup và độ trễ projection khác nhau.

Nếu MongoDB chứa Order version 10 và Neo4j backup chỉ có version 8, nên replay các event 9–10 (nếu giữ được), hoặc rebuild projection từ nguồn. Nếu Cassandra có event mà MongoDB đã rollback về version thấp hơn, cần quy tắc đối soát rõ ràng. Điều này củng cố vai trò của **nguồn sự thật và event ID/version ổn định**.

## 15. Chính sách retention, TTL và trách nhiệm xóa dữ liệu

Trong chương **Độ bền và vòng đời**, yêu cầu giữ dữ liệu phải đi cùng yêu cầu xóa dữ liệu hợp lệ. Một hệ có backup bất biến rất tốt vẫn có thể vi phạm chính sách retention hoặc quyền riêng tư nếu giữ dữ liệu không cần thiết quá lâu.

### 15.1. Lifecycle của bản ghi nghiệp vụ

~~~mermaid
flowchart LR
    A[Created] --> B[Active]
    B --> C[Archived]
    C --> D[Retention expired]
    D --> E[Delete / anonymize]
    E --> F[Backup expiry / purge policy]
~~~

Đây là sơ đồ khái niệm; quy tắc thực tế có thể yêu cầu legal hold, xóa mềm, khôi phục trước hạn hoặc xóa có xác minh.

| Khái niệm | Vai trò | Rủi ro nếu hiểu sai |
|---|---|---|
| <code>expiresAt</code> nghiệp vụ | Xác định từ khi nào dữ liệu không còn hiệu lực | Dữ liệu còn trong DB vẫn được dùng sai |
| TTL database | Cơ chế dọn dữ liệu tự động | Dọn sớm hoặc dọn cả dữ liệu cần giữ |
| Retention | Khoảng thời gian tổ chức phải/được giữ | Backup bị xóa trước khi cần khôi phục |
| Backup retention | Thời gian giữ phiên bản để restore | Không thể phục hồi trước lỗi xóa nhầm |
| Legal hold / compliance | Tạm dừng xóa theo yêu cầu hợp pháp | Xóa nhầm chứng cứ, hoặc giữ dữ liệu trái chính sách |
| Secure deletion | Đảm bảo xóa khỏi hệ thống theo quy trình và giới hạn công nghệ | Dữ liệu còn trên replica/backup ngoài dự kiến |

### 15.2. TTL không phải công cụ bảo đảm đúng thời điểm hết hiệu lực

MongoDB TTL index, Redis key expiration và Cassandra TTL có những cơ chế xóa/ẩn dữ liệu khác nhau. Nhiều cơ chế cleanup chạy bất đồng bộ hoặc liên quan tombstone/compaction. Nếu token hết hạn lúc 10:00, ứng dụng phải kiểm tra <code>now >= expiresAt</code> theo nghiệp vụ; không đơn giản dựa vào “bản ghi đã bị xóa vật lý hay chưa”.

### 15.3. Backup có thể xung đột với yêu cầu xóa

Nếu ứng dụng xóa dữ liệu cá nhân ở nguồn nhưng backup bất biến giữ thêm 90 ngày, phải có chính sách xử lý phù hợp với nghĩa vụ lưu giữ/xóa, cơ chế kiểm soát truy cập và thời gian hết hạn backup. Không biến “durability cao nhất có thể” thành việc giữ mọi bản sao mãi mãi.

## 16. Kế hoạch kiểm thử durability theo từng cấp độ sự cố

### 16.1. Unit test không chứng minh power-loss durability

Mock <code>MongoCollection.updateOne()</code> trả success không chứng minh MongoDB đã journaled dữ liệu. Tương tự, test Redis <code>SET</code> rồi <code>GET</code> trên cùng process chỉ xác nhận đường đọc/ghi đang hoạt động.

Nên tổ chức một test ladder:

1. **Contract/adapter tests:** driver dùng write concern/consistency đã chọn.
2. **Restart tests:** process bị kill rồi restart; xác minh dữ liệu theo expected outcome.
3. **Node failure tests:** mất node đang ghi, failover, đối chiếu tập operation đã ACK.
4. **Power/storage tests:** mô phỏng sự cố ở mức tương ứng với mục tiêu (trên hạ tầng test an toàn, không dùng dữ liệu production).
5. **AZ/region drills:** mất failure domain theo phương án DR, đo RPO/RTO.
6. **Backup/restore drills:** thử dữ liệu thật đã làm sạch, phục hồi ra hệ cô lập và kiểm tra integrity.
7. **Logic-corruption drills:** xóa hoặc cập nhật nhầm dữ liệu test, PITR về trước lỗi, xác minh không lẫn dữ liệu sau mốc.
8. **Multi-store reconciliation:** rebuild cache/projection sau khi restore nguồn chính.

### 16.2. Ma trận sự cố và kỳ vọng

| Kịch bản | MongoDB | Redis | Cassandra | Neo4j | Bằng chứng |
|---|---|---|---|---|---|
| Kill process sau ACK | Đọc lại Order với write concern đã chọn | RDB/AOF cho thấy kết quả theo config | Replay commit log/memtable | Restore transaction log | Event IDs tồn tại sau restart |
| Mất điện node | Kiểm chứng journal + replica | So sánh AOF fsync policy | Kiểm chứng commitlog_sync + RF | Transaction log/cluster | Khoảng dữ liệu còn/mất |
| Mất một node | Failover và kiểm tra rollback | Replica failover và potential lost writes | Quorum phù hợp và placement | Cluster failover | ACKed writes đối chiếu |
| Mất AZ | Kiểm chứng replica/backup ngoài AZ | Khả năng rebuild hoặc restore | RF và node ở DC/zone khác | Cluster/DR placement | RPO và RTO thực tế |
| Xóa nhầm được nhân bản | Restore PITR/snapshot | Restore backup độc lập | Snapshot/log/nguồn event | Restore backup/log | Có thể quay lại mốc trước DELETE |
| Projection mất dữ liệu | Outbox còn đủ event | Rebuild cache | Replay activity | Rebuild graph | Version/watermark sau đối soát |
| Backup hỏng/thiếu khóa | Restore sẽ thất bại | Restore sẽ thất bại | Restore sẽ thất bại | Restore sẽ thất bại | Alert, bản backup thay thế và runbook |

Cần tách **test một tiến trình chết** khỏi **test máy mất điện**: kill process có thể để OS flush buffer bình thường; nó không tái hiện hoàn toàn mất điện hoặc storage controller lỗi.

### 16.3. Thuật toán đối chiếu “ACK nhưng mất”

Trong môi trường thử nghiệm an toàn, tạo tập operation ID và ghi lại mốc ACK **ngoài** hệ đang được test, rồi sau sự cố so sánh:

~~~text
ACKED_OPERATION_IDS = các ID đã được client nhận success
RECOVERED_OPERATION_IDS = các ID tìm thấy sau restore

POTENTIAL_LOSS = ACKED_OPERATION_IDS - RECOVERED_OPERATION_IDS
UNEXPECTED_EXTRA = RECOVERED_OPERATION_IDS - ACKED_OPERATION_IDS
~~~

<code>UNEXPECTED_EXTRA</code> chưa chắc là lỗi: thao tác có thể commit nhưng phản hồi bị mất; đây là **unknown outcome**. <code>POTENTIAL_LOSS</code> cần xác minh với replica, log, idempotency và thời điểm lỗi; không kết luận vội từ một lần đọc stale ở replica khác.

Không ghi bộ ID đối chiếu chỉ vào cùng datastore bị phá hủy trong bài thử, nếu không sẽ mất cả bằng chứng cần kiểm tra. Dùng log/test controller độc lập hoặc kênh giám sát bền vững riêng.

### 16.4. Recovery drill phải có tiêu chí chấp nhận

Ví dụ:

~~~text
Given:
  MongoDB Order version 8 đã nhận ACK với majority+journaling
  Outbox event E8 cùng transaction
  Redis/Cassandra/Neo4j có thể chậm

When:
  mất một data-bearing node trong failure model đã thiết kế

Then:
  Order và E8 được đọc lại từ nguồn phục hồi đúng version
  không mất các operation ACKed thuộc phạm vi cam kết
  cache có thể miss nhưng API không coi cache là source of truth
  activity/graph có thể replay theo event ID
  thời gian hoàn tất failover/restore đáp ứng RTO
~~~

Kết quả phải dựa trên cấu hình thật, log, transaction IDs, consistency settings, health metrics và dữ liệu được đọc lại, không chỉ “cluster đã lên xanh”.

## 17. Theo dõi hệ thống và cảnh báo suy giảm độ bền

| Nhóm | Dấu hiệu nên quan sát | Quyết định vận hành |
|---|---|---|
| MongoDB | Majority write latency, write concern timeout, journal/checkpoint, replication lag, node/primary changes | Có đang trả ACK theo mức yêu cầu? Replica ở đâu? |
| Redis | Last successful RDB save, AOF errors/fsync latency, replication offsets, restart duration, eviction | Redis đang là cache tái tạo hay nguồn dữ liệu cần giữ? |
| Cassandra | Commit log sync latency, write latency, dropped mutations/timeouts, replica availability, hints/repair, disk health | CL được đáp ứng? Có rủi ro commit log/replica hỏng? |
| Neo4j | Transaction commit errors, tx log/storage, cluster membership, checkpoint/backup status | Có thể commit/restore đúng graph và index không? |
| Backup system | Backup job failures, tuổi backup cuối **restore được**, log archive gap, kiểm tra integrity | RPO còn đạt được nếu sự cố xảy ra ngay lúc này không? |
| Recovery operations | Restore duration, số dữ liệu khôi phục, validation errors, failover time | RTO/RPO quan sát được so với mục tiêu |
| Application | ACKed operations, unknown outcomes, event backlog, projection lag, idempotency conflicts | Dữ liệu được hứa với người dùng có bảo toàn không? |

Một backup job trả status SUCCESS không đồng nghĩa backup đã được restore thành công. Chỉ số có ý nghĩa hơn là **last verified restorable recovery point**, kèm thời điểm drill gần nhất và khoảng dữ liệu có thể mất nếu phải phục hồi ngay lúc đó.

### 17.1. SLO về recoverability

Một số mục tiêu vận hành có thể biểu diễn như:

- Không có backup nào vượt quá tuổi dữ liệu có thể chấp nhận mất trong failure model tương ứng.
- Thời gian kể từ lần restore drill thành công không vượt giới hạn quản trị.
- Không có outbox event cũ hơn giới hạn replay/retention mà vẫn chưa được xử lý.
- Ít nhất một bản backup đủ khóa giải mã và schema/metadata để phục hồi được.
- Các replica được bố trí ở failure domain phù hợp với kiến trúc DR.

SLO cần định nghĩa cách đo cụ thể, không dùng câu mơ hồ “backup luôn hoạt động tốt”.

## 18. Những lựa chọn sai nhưng rất phổ biến

| Phát biểu dễ mắc | Vì sao sai hoặc thiếu | Cách thay thế |
|---|---|---|
| “Có 3 replica nên không thể mất dữ liệu.” | Có thể cùng AZ, cùng bị xóa nhầm hoặc chưa fsync | Xác định failure domain, ACK, persistence, backup |
| “MongoDB writeConcern majority = backup.” | Replication của cùng trạng thái, bao gồm lỗi logic | Có backup/PITR độc lập |
| “Redis WAIT đã xác nhận một replica, vậy chắc chắn survive failover.” | Replication ack không đồng nhất durability/failover selection | Đo và kiểm chứng persistence/failover thực |
| “Redis AOF everysec bảo đảm mất tối đa đúng một giây.” | Điều kiện lỗi và storage có thể khác giả định bình thường | Nêu cửa sổ dự kiến, đo failure cases, tránh hứa hard bound |
| “Cassandra LOCAL_QUORUM đã fsync ở hai replica.” | Consistency level và commitlog_sync là hai trục | Kiểm tra cả cấu hình server và driver |
| “Logged BATCH Cassandra tương đương ACID transaction SQL.” | Không có isolation nhiều partition như RDBMS | Chọn cơ chế đúng cho bất biến nghiệp vụ |
| “Neo4j commit là tất cả hệ thống cùng commit.” | Transaction chỉ trong phạm vi Neo4j | Outbox/saga hoặc thiết kế lại ownership |
| “Snapshot mỗi đêm là đủ vì service có replica.” | Replica không cứu khỏi xóa nhầm; backup đêm có thể mất gần một ngày | RPO theo dữ liệu và PITR/backup phù hợp |
| “Restore thành công vì file đã copy xong.” | Chưa chắc database boot, index đúng, ứng dụng đọc được | End-to-end restore validation |
| “Kill container test tương đương cắt điện server.” | OS/storage vẫn có thể flush bình thường | Phân cấp các loại fault injection |
| “Cache mất là mất đơn hàng.” | Nếu MongoDB là nguồn thật, cache rebuild được | Công bố vai trò và chiến lược rebuild |
| “TTL giúp xóa đúng lúc hết hiệu lực.” | Cleanup thường không đồng bộ/khác ngữ nghĩa | Kiểm tra expiresAt ở nghiệp vụ |
| “RPO của mọi kho phải bằng nhau.” | Projection tái tạo được có thể chấp nhận độ trễ | Phân loại dữ liệu theo giá trị và khả năng replay |
| “RPO=0 không cần nói về loại thảm họa.” | Không thể bảo đảm tuyệt đối dưới mọi lỗi | Nêu failure model và giới hạn bảo đảm |

## 19. Quy trình chọn cấu hình dựa trên mức mất dữ liệu chấp nhận

Bắt đầu từ nghiệp vụ, không bắt đầu bằng tên tham số driver:

1. **Phân loại dữ liệu:** bản ghi gốc, cache, projection, log/audit, dữ liệu có thể tái tạo hay không.
2. **Định nghĩa sự kiện thành công:** HTTP success nghĩa là commit gì, theo write concern/transaction nào?
3. **Đặt RPO và RTO:** riêng cho từng nhóm dữ liệu và từng failure scenario.
4. **Liệt kê failure domain:** process, OS, disk, node, AZ, region, lỗi logic và xóa nhầm.
5. **Chọn local persistence:** MongoDB journal; Redis RDB/AOF; Cassandra commit log; Neo4j transaction log.
6. **Chọn replication/placement:** bảo vệ đúng miền lỗi và rõ điều kiện tiếp tục ghi khi node vắng mặt.
7. **Thiết kế backup/PITR:** backup độc lập, retention, archive, encryption keys, immutable version và restore path.
8. **Thiết kế recovery đa kho:** source-of-truth, outbox, replay projection, reconciliation và version watermark.
9. **Kiểm thử sự cố:** giữ bằng chứng của các operation đã ACK, mô phỏng lỗi theo cấp, đo RPO/RTO.
10. **Giám sát và điều chỉnh:** theo dõi backup age, fsync/replication lag, lỗi write concern, restore drill và chi phí.

### 19.1. Cân bằng latency, throughput và độ bền

Một write cần chờ thêm replica/journal/fsync thường có thể tăng latency hoặc giảm throughput so với ghi chỉ cần ít xác nhận hơn. Đặt cấu hình nghiêm ngặt nhất cho **mọi** thao tác có thể gây tải không cần thiết; đặt cấu hình quá yếu cho lệnh thanh toán lại gây rủi ro lớn.

Hãy xác định **mục tiêu độ bền theo loại dữ liệu**, đánh giá trade-off về latency, tính sẵn sàng và chi phí, rồi đo trên workload đại diện. Không kết luận chỉ dựa trên benchmark ghi đơn luồng trong môi trường local.

### 19.2. Đừng trộn sự cố có thể chịu với sự cố cần backup

Mất một node trong cluster khỏe có thể được giải quyết bằng failover, không phải restore từ backup. Xóa nhầm toàn bộ dữ liệu lại đòi PITR/snapshot độc lập. Nếu thiết kế chỉ có replication mà không có backup, nó chưa bảo vệ trước lỗi logic; nếu chỉ có backup đêm mà không có replication, nó có thể không đạt yêu cầu availability sau lỗi một node.

## 20. Bài tập thực hành: chứng minh RPO/RTO trên bốn kho

**Bối cảnh:** Java Order Service dùng MongoDB lưu Order + Outbox; Redis cache Order View; Cassandra lưu lịch sử hoạt động; Neo4j lưu quan hệ khách–sản phẩm. Bạn được giao thiết kế durability cho ba nhóm dữ liệu: (a) đơn đã xác nhận, (b) cache, (c) projections có thể replay.

### Phần A — Bảng yêu cầu

Lập bảng cho mỗi nhóm:

| Trường | Câu hỏi phải trả lời |
|---|---|
| Data owner | Kho nào là nguồn sự thật? |
| Acknowledgment contract | Khi nào API báo success? |
| Tolerable loss | Có thể mất dữ liệu đã ACK không, trong failure model nào? |
| RPO / RTO | Mục tiêu bao nhiêu và đo bằng cách nào? |
| Failure domains | Process, node, AZ, region, logical delete? |
| Server durability | Journal, AOF/RDB, commit log hoặc transaction log? |
| Replication | Số và vị trí replica, ngữ nghĩa ACK |
| Backup strategy | Full/incremental/PITR, retention, offsite |
| Recovery verification | Kiểm tra ID/version, checksum, consistency và restore duration |

### Phần B — Java và cấu hình

1. Tạo MongoDB writer sử dụng write concern phù hợp để ghi Order, khi dùng outbox phải commit cả Order + event trong cùng transaction MongoDB.
2. Tạo Redis cache writer với TTL công bố; thử restart Redis với các chính sách persistence khác nhau trong môi trường kiểm thử độc lập.
3. Tạo Cassandra writer với <code>LOCAL_QUORUM</code>, đồng thời ghi nhận server commitlog_sync và replica placement; nêu vì sao CL không tự đặt fsync.
4. Tạo Neo4j writer bằng managed transaction; ghi rõ kiến trúc cluster, transaction log, backup và hạn chế phạm vi commit.
5. Dùng stable operation IDs/event IDs để có thể so sánh những thao tác được client ACK với những thao tác còn lại sau sự cố.

### Phần C — Fault injection

- **Process crash:** kill process/database instance trong môi trường test sau khi nhận một loạt ACK, restart và đối chiếu.
- **Node loss:** làm mất node đang giữ dữ liệu, chờ failover, so kết quả và độ trễ.
- **Persistence gap:** thay đổi cấu hình RDB/AOF hoặc commit log trong **môi trường test**, thử khác biệt theo tình huống lỗi; không phá production.
- **Replica/zone isolation:** cô lập node/zone để kiểm tra write availability và sự an toàn của các write đã ACK.
- **Logical delete:** xóa một tập dữ liệu thử, restore từ snapshot/PITR đã công bố rồi kiểm tra tính toàn vẹn.
- **Projection rebuild:** xóa cache và projection thử nghiệm, replay từ MongoDB/outbox, so version/ID.
- **Backup unusable:** giả lập backup thiếu file/khóa giải mã, quan sát hệ thống cảnh báo và khả năng dùng bản backup thay thế.

### Phần D — Báo cáo

| Tiêu chí | Bằng chứng cần nộp |
|---|---|
| RPO thực đo | ACKed operation IDs so với recovered IDs; last recoverable point |
| RTO thực đo | Mốc phát hiện, phục hồi, smoke test và mở traffic |
| Durability config | Driver + server config đã xác minh theo phiên bản |
| Failure domains | Sơ đồ placement, điều kiện quorum/failover |
| Backup | Backup manifest, archive gap, restore drill, khóa giải mã |
| Multi-store consistency | Outbox, replay và kết quả đối soát projection |
| Vòng đời | TTL, retention, policy xóa, thời gian giữ backup |
| Giới hạn bảo đảm | Những lỗi đã kiểm thử, chưa kiểm thử và ngoại lệ |

**Tiêu chí đạt:** chứng minh bằng test và số liệu rằng chính sách ghi/backup phù hợp RPO/RTO đã chọn trong failure model; phân biệt durability với replication và backup; biết khi nào Redis/graph/activity có thể rebuild; không quảng cáo tính bền vững vượt phạm vi thực tế của driver và hạ tầng.

## 21. Câu hỏi tự đánh giá

1. Một lệnh ghi được ACK từ một node có bảo đảm sống sót sau mất điện node đó không? Cần biết thêm gì?
2. RPO và RTO khác nhau ở câu hỏi nào?
3. Vì sao RPO=0 phải kèm failure model, không nên hiểu là không thể mất dữ liệu trong bất kỳ tình huống nào?
4. Majority write concern của MongoDB giúp giải quyết rủi ro nào và không thay thế được backup ở đâu?
5. Cấu hình <code>j: true</code> có tự nhân bản ghi sang AZ khác không?
6. <code>wtimeout</code> ở MongoDB có chứng minh bản ghi chưa được áp dụng không?
7. Redis RDB snapshot, AOF và replication bảo vệ những loại lỗi nào khác nhau?
8. Tại sao <code>appendfsync everysec</code> không phải bảo đảm cứng “mất tối đa một giây”?
9. <code>WAIT</code> trong Redis khác chờ replica fsync như thế nào?
10. Vì sao Cassandra <code>LOCAL_QUORUM</code> không đồng nghĩa commit log đã fsync ở hai replica?
11. Logged batch, LWT và commitlog_sync của Cassandra phục vụ những yêu cầu khác nhau ra sao?
12. Khi Neo4j transaction đã commit, vì sao vẫn cần backup và kiểm tra restore?
13. Nếu có ba replica cùng một AZ, điều đó chứng minh chịu được mất AZ chưa?
14. Một DELETE nhầm được replicate tới mọi node cần cơ chế nào để khôi phục?
15. Nếu MongoDB là nguồn sự thật và Redis là cache, RPO của Redis cần giống RPO của MongoDB không?
16. Vì sao Cassandra/Neo4j projection có thể phục hồi bằng replay **chỉ khi** nguồn event và checkpoint đủ retention?
17. Một restore gồm nhiều datastore tại cùng giờ UTC có tạo snapshot nghiệp vụ nhất quán không?
18. Vì sao kill một process không mô phỏng đầy đủ mất điện thiết bị lưu trữ?
19. Làm sao kiểm chứng những operation đã được ACK nhưng không còn trong dữ liệu phục hồi?
20. Tại sao backup retention và yêu cầu xóa dữ liệu cá nhân có thể xung đột?
21. Metric “last backup job successful” có đủ chứng minh RPO thực tế không?
22. Nếu RPO đã đạt nhưng mất ba giờ mới khôi phục được API trong khi RTO là 30 phút, hệ thống đạt SLA phục hồi chưa?

**Kết luận:** đối chiếu cấu hình độ bền với mức mất dữ liệu có thể chấp nhận phải bắt đầu từ **dữ liệu nào không được mất, lỗi nào cần chịu, khi nào hệ thống tuyên bố ghi thành công và có thể phục hồi đến đâu**. MongoDB write concern/journal, Redis RDB/AOF, Cassandra consistency/commit log và Neo4j transaction log/cluster giải các phần khác nhau của bài toán. Replication và transaction không thay backup; backup không thay failover; TTL không thay chính sách hiệu lực nghiệp vụ. Một cam kết durability chỉ đáng tin khi có **cấu hình đúng, placement đúng, restore được, dữ liệu đã ACK được đối chiếu và RPO/RTO được đo trong failure model cụ thể**.
