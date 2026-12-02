# Trạng thái nhất quán khi sao lưu dữ liệu đang có thay đổi

Một dịch vụ Java có thể nhận hàng nghìn yêu cầu ghi mỗi giây vào MongoDB, Redis, Cassandra hoặc Neo4j. Trong lúc bản sao lưu được tạo, đơn hàng mới tiếp tục xuất hiện, trạng thái thanh toán thay đổi và các tiến trình đồng bộ vẫn chạy. Nếu chỉ sao chép từng tệp hoặc xuất từng collection lần lượt, bản sao lưu có thể chứa dữ liệu của nhiều thời điểm khác nhau. Khi khôi phục, các tài liệu đều đọc được nhưng quan hệ nghiệp vụ giữa chúng đã sai.

Mục tiêu của bài học là hiểu **một bản sao lưu nhất quán đại diện cho trạng thái nào**, chọn cơ chế sao lưu phù hợp với hệ NoSQL, và chứng minh bằng phục hồi thử rằng dữ liệu sau khôi phục thỏa các ràng buộc nghiệp vụ. Đây là phần quan trọng của vận hành truy cập dữ liệu NoSQL trong ứng dụng Java, bên cạnh thiết kế đọc/ghi, giao dịch, cơ chế nhất quán và xử lý lỗi.

## 1. Hiểu đúng điểm nhất quán

Giả sử hệ thống chuyển 300 đơn vị từ ví A sang ví B. Trước khi chuyển, A có 1.000 và B có 500; sau khi chuyển, A có 700 và B có 800. Một bản sao lưu lấy số dư A **sau** cập nhật nhưng lấy B **trước** cập nhật sẽ cho tổng 1.200 thay vì 1.500. Dù mỗi bản ghi riêng lẻ hợp lệ, toàn bộ trạng thái không hợp lệ.

Có nhiều cấp độ nhất quán cần phân biệt:

| Cấp độ | Ý nghĩa | Giới hạn cần biết |
| --- | --- | --- |
| **Nhất quán tệp / crash-consistent** | Dữ liệu tương đương trạng thái sau một lần máy dừng đột ngột; hệ lưu trữ có thể phải phát lại journal/commit log khi mở. | Không tự bảo đảm giao dịch nghiệp vụ nhiều tài liệu hoặc nhiều hệ thống đã hoàn tất. |
| **Nhất quán giao dịch của một database** | Các giao dịch đã commit trước mốc cắt được nhìn thấy đầy đủ, giao dịch chưa commit không xuất hiện dở dang. | Chỉ áp dụng trong ranh giới giao dịch mà database thực sự hỗ trợ. |
| **Nhất quán ứng dụng** | Những bất biến nghiệp vụ quan trọng (ví dụ tổng số dư, trạng thái đơn và thanh toán) đúng tại mốc khôi phục. | Có thể cần tạm ngừng luồng ghi, quản lý sự kiện đang xử lý hoặc cơ chế bù trừ. |
| **Nhất quán nhiều dịch vụ / nhiều datastore** | Bản sao của các hệ có một mốc logic tương thích; thông điệp và trạng thái tiến trình được tính đến. | Không thể có chỉ nhờ chụp ảnh dữ liệu tuần tự ở nhiều nơi. |

**Mốc cắt nhất quán** (consistent cut) là ranh giới phân chia các thay đổi đã được tính vào bản sao lưu và những thay đổi chưa được tính vào. Với một database có hỗ trợ snapshot theo phiên bản, đây thường là một mốc giao dịch. Với nhiều partition, shard hoặc database, mốc đó có thể phải được biểu diễn bằng nhiều vị trí log/offset và quy tắc quan hệ nhân quả, thay vì một đồng hồ chung.

Ba khái niệm cũng thường bị nhầm:

- **Durability**: một thao tác đã được xác nhận ghi sẽ tồn tại theo cam kết bền vững của hệ lưu trữ.
- **Replication**: dữ liệu được nhân bản để duy trì khả dụng; bản sao có thể cùng nhận lỗi xóa nhầm, ghi sai hoặc bị mã hóa độc hại.
- **Backup consistency**: tập dữ liệu có thể khôi phục về một trạng thái đã xác định và hợp lệ.

Đặt write concern, quorum hay fsync thích hợp giúp giảm mất dữ liệu khi hỏng máy, nhưng tự nó không biến một loạt lệnh xuất dữ liệu đang chạy thành một bản sao lưu ứng dụng nhất quán.

## 2. Vì sao sao lưu khi có ghi đồng thời dễ sai?

Một quy trình xuất dữ liệu kéo dài 20 phút có thể đọc collection `orders` lúc 10:00, `payments` lúc 10:08, và `outbox` lúc 10:19. Một đơn được thanh toán lúc 10:05 có thể xuất hiện trong `payments` mà vắng trong `orders` của bản xuất. Khi có sharding, replica lag và nhiều bộ tiêu thụ sự kiện, các phiên bản còn lệch nhau theo từng nút.

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng Java
    participant DB as Database
    participant Backup as Tiến trình sao lưu
    App->>DB: Ghi đơn hàng O1
    Backup->>DB: Đọc tập đơn hàng (trước commit O1)
    DB-->>Backup: Chưa có O1
    App->>DB: Commit O1 và ghi thanh toán P1
    Backup->>DB: Đọc tập thanh toán (sau commit P1)
    DB-->>Backup: Có P1
    Note over Backup: Bản xuất chứa P1 nhưng thiếu O1
~~~

Ngoài kiểu đọc ở hai thời điểm, một bản sao lưu còn có thể sai do:

- Sao chép trực tiếp các tệp đang bị ghi khiến dữ liệu, chỉ mục và journal không cùng trạng thái.
- Chụp từng node Cassandra hoặc từng volume/shard ở các thời điểm khác nhau.
- Lấy dữ liệu từ replica chưa bắt kịp các bản ghi mà ứng dụng đã xác nhận.
- Ghi lại dữ liệu nhưng bỏ sót transaction log, schema, index definition, TTL, metadata hoặc offset của consumer.
- Dừng ghi API nhưng quên job nền, CDC, worker xử lý hàng đợi hoặc thao tác quản trị vẫn đang cập nhật.

Chỉ nhìn thấy công cụ sao lưu báo “success” chưa chứng minh trạng thái khôi phục hợp lệ.

## 3. Bốn hướng xử lý chính

| Cách làm | Cơ chế | Dùng khi | Đánh đổi |
| --- | --- | --- | --- |
| **Tạm dừng và xả hết ghi** (quiesce) | Ngăn ghi mới, đợi ghi đang chạy hoàn tất, giữ trạng thái ổn định khi lấy mốc snapshot. | Hệ thống nhỏ, cửa sổ bảo trì hoặc cần đồng bộ nhiều hệ không có giao dịch chung. | Tác động độ trễ/khả dụng; phải chặn tất cả nguồn ghi. |
| **Snapshot do database hỗ trợ** | Database hoặc hạ tầng lưu trữ cung cấp ảnh dữ liệu bất biến tại mốc hợp lệ. | Hệ vận hành liên tục, có cơ chế snapshot trực tuyến được hỗ trợ. | Phạm vi nhất quán thường giới hạn trong một database, node hoặc nhóm volume. |
| **Bản nền + log để khôi phục đến mốc** (PITR) | Lấy snapshot nền, lưu liên tục các thay đổi sau đó và phát lại tới vị trí được chọn. | RPO thấp; cần chọn điểm khôi phục sát sự cố. | Cần giữ log đầy đủ, đúng thứ tự, không có khoảng trống và tương thích bản nền. |
| **Mốc logic phối hợp nhiều hệ** | Tạm dừng producer/consumer, hoặc ghi nhận barrier và các vị trí log phù hợp, rồi tái phát dữ liệu có kiểm soát. | Kiến trúc gồm MongoDB, Cassandra, Redis, Neo4j và hàng đợi sự kiện. | Cần giao thức điều phối, xử lý replay/idempotency và kiểm thử bất biến. |

Một **snapshot bất biến** có thể được chụp nhanh rồi sao chép ra nơi lưu trữ trong lúc hệ thống tiếp tục ghi. Chỉ được mở lại luồng ghi khi cơ chế chụp đã xác lập xong mốc bất biến, hoặc khi quy trình sao lưu của nhà cung cấp xác nhận có thể tiếp tục. Việc “bắt đầu copy” một thư mục tệp không đồng nghĩa đã đạt mốc này.

Nếu kết hợp snapshot và log, thời điểm phục hồi phải nằm trong đoạn log có thể phát lại liên tục. Một snapshot lúc 01:00 cùng log bắt đầu từ 01:10 không thể tự khôi phục chính xác đến 01:05.

## 4. Ranh giới nhất quán theo từng hệ NoSQL

### 4.1. MongoDB: snapshot, oplog và sharding

MongoDB có mô hình giao dịch và snapshot ở mức database/cluster tùy cấu hình, nhưng công cụ sao lưu phải thực sự áp dụng cơ chế tương ứng. Với replica set, một số luồng sao lưu logic có thể kết hợp dump và **oplog** để đưa dữ liệu xuất trong thời gian ghi về một mốc phù hợp. Phải tuân thủ điều kiện hỗ trợ của phiên bản, topology và công cụ; không suy rộng rằng chỉ thêm tùy chọn oplog là có ảnh nhất quán của mọi sharded cluster.

Các điểm cần kiểm tra:

1. Xác định phạm vi sao lưu: một replica set, một shard hay toàn bộ sharded cluster. Để khôi phục toàn cluster, cần cơ chế điều phối snapshot và metadata/config phù hợp với topology.
2. Sử dụng công cụ hoặc dịch vụ backup hỗ trợ **point-in-time consistency** cho phạm vi đó. Nếu dùng snapshot cấp volume, các volume chứa data/journal liên quan phải thuộc cùng nhóm nhất quán theo hướng dẫn triển khai.
3. Đảm bảo cửa sổ oplog/change history đủ dài cho thời gian sao lưu và phát lại; nếu log cần thiết bị ghi đè trước khi hoàn tất, bản sao không còn đủ điều kiện PITR.
4. Ghi nhận mốc log/cluster time do giải pháp backup cung cấp và thông tin phiên bản, feature compatibility, khóa mã hóa, cấu hình cần cho restore.
5. Kiểm tra giao dịch nhiều document, quan hệ giữa collections và dữ liệu ngay trước/sau mốc bằng restore thử.

Lưu ý: `readConcern: "majority"` giúp quy định cách đọc dữ liệu đã được xác nhận, nhưng **không khóa một điểm đọc xuyên suốt nhiều truy vấn xuất dữ liệu**. Muốn có snapshot nhất quán phải dùng đúng phiên/giao dịch snapshot hoặc công cụ sao lưu hỗ trợ; ứng dụng Java gọi nhiều lượt `find()` thông thường không tạo ra bảo đảm đó.

### 4.2. Redis: RDB, AOF và dữ liệu có thể tái tạo

Redis thường phục vụ cache, session, rate limit hoặc dữ liệu trạng thái thời gian thực. Với **RDB**, một lần `BGSAVE` thành công tạo ảnh của bộ dữ liệu tại mốc fork/snapshot; những lệnh ghi xảy ra sau mốc đó không nằm trong tệp RDB ấy. **AOF** ghi các thao tác thay đổi để tái dựng trạng thái theo chính sách persistence; mức có thể mất dữ liệu phụ thuộc chế độ đồng bộ và tình huống hỏng máy.

- Không sao chép tùy tiện tệp AOF hoặc bộ tệp AOF đang được rewrite/ghi. Dùng cơ chế backup nhất quán với manifest/các tệp do phiên bản Redis đang chạy quản lý.
- RDB/AOF giải quyết ranh giới nhất quán của **Redis**, không tự đồng bộ với đơn hàng trong MongoDB hay trạng thái worker trong Cassandra.
- Nếu Redis chỉ là cache, thường hợp lý hơn khi khôi phục nguồn dữ liệu chuẩn rồi **xây lại cache**, thay vì cố gắng ghép cache cũ của thời điểm khác.
- Nếu Redis giữ session hoặc dữ liệu nghiệp vụ không thể tái tạo, cần chỉ rõ RPO, TTL, chính sách AOF/RDB và hành vi sau khi restart.

Ví dụ: một `payment-status` trong Redis là bản chiếu từ MongoDB. Phục hồi MongoDB về 10:00 nhưng Redis về 10:15 có thể trả “đã thanh toán” cho giao dịch chưa có trong MongoDB. Phải xóa/xây lại projection hoặc replay sự kiện tới cùng ranh giới logic.

### 4.3. Cassandra: ảnh SSTable cục bộ và tính nhất quán toàn cụm

Cassandra có dữ liệu trải trên nhiều node và replica. `nodetool snapshot` tạo các bản tham chiếu SSTable ổn định trên **node tương ứng** (thường kèm bước flush theo cơ chế lệnh). Chạy snapshot lần lượt trên các node **không mặc nhiên tạo một thời điểm nguyên tử cho toàn cluster**.

Để thiết kế khôi phục đáng tin cậy, cần lưu đủ snapshot của node/vùng token liên quan, schema, topology, replication strategy, thông tin keyspace và các phần incremental/commit log theo quy trình được hỗ trợ. Quá trình snapshot phải xét tới repair, replica chưa đồng bộ, tombstone, TTL và consistency level của các thao tác ứng dụng. Một replica lag có thể không chứa một ghi đã được quorum xác nhận ở các replica khác.

Không diễn giải “đã chạy snapshot trên tất cả node” là bảo đảm mọi hàng trên cluster có cùng global timestamp. Nếu ứng dụng cần bất biến xuyên partition hoặc giữa Cassandra với hệ khác, hãy dùng quiesce ở mức ứng dụng hoặc thiết kế phục hồi bằng event log và phép đối soát. Khi restore, kiểm tra khôi phục schema, cách phân bố token, sstable/commit log hợp lệ và chạy các bước xác minh thích hợp.

### 4.4. Neo4j: giao dịch và transaction logs

Với Neo4j, sao lưu trực tuyến nên dùng **công cụ backup được phiên bản/edition hỗ trợ** thay vì copy thư mục database đang hoạt động. Giải pháp backup phù hợp bảo toàn trạng thái giao dịch của database, và với một số hình thức backup/PITR cần transaction logs liên tục để phục hồi tới mốc chọn.

Cần phân biệt tính nhất quán của **một database graph** với nhất quán giữa graph và nguồn sự thật ở datastore khác. Nếu graph là chỉ mục quan hệ được xây từ sự kiện, có thể phục hồi dữ liệu gốc, phát lại event rồi tái tạo graph đến cùng offset. Kiểm tra số lượng node/relationship, constraint và liên kết nghiệp vụ sau restore; không chỉ kiểm tra rằng database mở thành công.

### Bảng chọn nhanh

| Hệ lưu trữ | Ranh giới snapshot cần xác nhận | Sai lầm thường gặp |
| --- | --- | --- |
| MongoDB | Mốc snapshot/oplog phù hợp với replica set hoặc toàn sharded cluster | Dump collections nối tiếp rồi xem đó là một giao dịch. |
| Redis | Mốc RDB hoặc tập AOF nhất quán theo cách backup được hỗ trợ | Dùng bản cache cũ chung với database nguồn mới. |
| Cassandra | Mỗi node/replica và giao thức phối hợp toàn cluster khi cần | Gọi snapshot tất cả node và mặc định có một global cut. |
| Neo4j | Mốc giao dịch của database và log cần cho restore | Copy tệp đang mở hoặc coi một graph snapshot là đồng bộ với MongoDB. |

## 5. Phối hợp nhiều datastore: trường hợp đơn hàng

Giả sử ứng dụng Java có các vai trò:

- **MongoDB** lưu đơn hàng và transactional outbox.
- **Cassandra** lưu lịch sử xử lý giao hàng.
- **Neo4j** lưu graph gợi ý quan hệ giữa khách hàng và sản phẩm.
- **Redis** lưu cache trạng thái đơn.

Một giao dịch MongoDB ghi đơn hàng `PAID` và sự kiện `OrderPaid` trong outbox. Worker nhận sự kiện, ghi vào Cassandra, cập nhật Neo4j rồi làm mới Redis. Đây là chuỗi cập nhật **bất đồng bộ**, không có một giao dịch ACID chung cho cả bốn hệ. Snapshot của MongoDB lúc 10:00 và Cassandra lúc 09:59 có thể thấy đơn đã thanh toán nhưng lịch sử giao hàng chưa xuất hiện. Điều này có thể là trạng thái *hợp lệ để phục hồi* nếu hệ thống giữ được sự kiện chưa xử lý và biết phát lại idempotent; nếu không, có nguy cơ mất cập nhật.

~~~mermaid
flowchart TD
    A[Ứng dụng Java ghi MongoDB] --> B[Đơn hàng + Outbox cùng transaction]
    B --> C[Luồng sự kiện có vị trí offset]
    C --> D[Cassandra - lịch sử]
    C --> E[Neo4j - graph]
    C --> F[Redis - cache]
    G[Snapshot MongoDB tại mốc M] --> H[Restore dữ liệu gốc]
    H --> I[Replay sự kiện từ offset phù hợp]
    I --> J[Đối soát các projection]
    D -. phục hồi/đối soát .-> J
    E -. phục hồi/đối soát .-> J
    F -. làm mới .-> J
~~~

Có hai chiến lược phù hợp, tùy cam kết ứng dụng:

**A. Tạm dừng ở mức ứng dụng (quiescence):**

1. Đặt hệ thống vào chế độ không tiếp nhận ghi mới; quản lý retry và thông báo lỗi tạm thời hợp lý.
2. Chặn mọi tác nhân ghi khác: API, scheduled job, CDC consumer, event worker, công cụ quản trị. Đợi các transaction/operation đang chạy hoàn tất hoặc được hủy và giải quyết an toàn.
3. Đợi các hàng đợi trung gian đạt mốc đã chọn (hoặc lưu rõ các thông điệp chưa xử lý), kiểm tra không còn tác vụ ghi đang bay.
4. Kích hoạt các snapshot bất biến/backup checkpoint được hỗ trợ cho từng datastore trong lúc trạng thái ổn định; lưu mốc và metadata của từng nơi.
5. Khi **mốc** đã được chụp an toàn ở tất cả hệ, mới mở lại ghi. Có thể chuyển bản snapshot bất biến sang object storage sau đó.

Cách A giảm độ phức tạp khôi phục nhưng có tác động lên dịch vụ. Trong hệ nhiều instance, mọi writer phải tham gia cùng một giao thức; việc khóa một process Java không chặn được các process khác, thao tác trực tiếp hoặc TTL/worker nền.

**B. Sao lưu trực tuyến dựa trên log và replay:**

1. Chọn hệ dữ liệu chuẩn (system of record) cùng một mốc commit/snapshot được backup tool hỗ trợ.
2. Lưu liên tục log/outbox từ mốc đó; ghi nhận offset của từng partition/consumer và tiến độ các projection. Offset là vector nhiều thành phần nếu có nhiều partition.
3. Backup những datastore dẫn xuất theo công cụ riêng, đồng thời giữ đủ sự kiện và metadata để **tái tạo hoặc đối soát** chúng về mốc đích.
4. Khi restore, xác lập mốc phục hồi đích, phát lại sự kiện theo thứ tự phù hợp với từng khóa nghiệp vụ và cơ chế chống xử lý trùng (idempotency).
5. Chỉ mở ghi thật sau khi consumer, projection và đối soát đạt trạng thái được chấp nhận.

Hai ảnh chụp có cùng nhãn thời gian như “10:00” **chưa đủ** để chứng minh đồng bộ. Đồng hồ trên máy, thứ tự commit và thời điểm một sự kiện đi vào consumer là những ranh giới khác nhau. Nếu hệ thống không có protocol để xác lập điểm nhất quán xuyên datastore, phải mô tả rõ chính sách chấp nhận trạng thái trung gian và cách replay/bù trừ.

## 6. Điều phối luồng ghi từ ứng dụng Java

Trong phạm vi **một JVM**, có thể dùng cổng truy cập có khóa đọc/ghi để đợi các luồng ghi đang xử lý trước khi bắt đầu tạo snapshot. Mỗi hoạt động thay đổi trạng thái phải giữ quyền ghi logic cho đến khi thao tác bền vững hoàn tất:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public final class LocalBackupGate {
    private final ReentrantReadWriteLock gate = new ReentrantReadWriteLock(true);

    // Bao gồm cả transaction/commit, không chỉ thao tác chuẩn bị request.
    public void executeWrite(Runnable databaseWrite) {
        Lock permit = gate.readLock();
        permit.lock();
        try {
            databaseWrite.run();
        } finally {
            permit.unlock();
        }
    }

    // Giữ trạng thái ổn định cho đến khi tất cả snapshot đã có mốc bất biến.
    public void captureSnapshotPoints(Runnable snapshotTriggers) {
        Lock exclusive = gate.writeLock();
        exclusive.lock(); // Chờ toàn bộ executeWrite đang chạy thoát.
        try {
            snapshotTriggers.run();
        } finally {
            exclusive.unlock();
        }
    }
}
~~~

Ví dụ sử dụng mang tính minh họa:

~~~java
gate.executeWrite(() -> orderRepository.save(order));

gate.captureSnapshotPoints(() -> {
    // Gọi orchestrator/công cụ backup tạo mốc snapshot bất biến
    // cho mọi datastore đã được điều phối.
    // Chỉ trả về sau khi các mốc đều được xác nhận.
    backupCoordinator.captureImmutableSnapshots();
});
~~~

**Giới hạn bắt buộc:** đoạn mã chỉ điều phối những đường ghi trong cùng một JVM đi qua `LocalBackupGate`. Nó không khóa được nhiều pod, external client, background writer hay quá trình expire TTL. Trong hệ phân tán, cần coordinator có lease/fencing token, thông báo đến mọi writer, xác nhận đã drain và cơ chế fail-closed nếu có writer không thể tham gia. Không dựa vào một boolean “backupMode” kiểm tra trước khi ghi: ghi có thể vượt qua kiểm tra rồi commit sau lúc bắt đầu snapshot.

## 7. Ghi manifest cho bộ bản sao lưu

Một bản sao lưu thực tế là **tập artifact + thông tin ranh giới + quy trình restore**. Manifest nên ghi nguồn, thời điểm bắt đầu/kết thúc, phạm vi, phiên bản hệ lưu trữ, công cụ dùng, ID artifact, checksum, cách mã hóa, vị trí log/offset và kết quả kiểm tra.

Ví dụ *minh họa cấu trúc*, các mốc dưới đây là giá trị giả lập; khi triển khai phải thay bằng token/position thực do từng công cụ cung cấp:

~~~yaml
backupSet: "orders-cut-042"
strategy: "quiesced-multi-store"
barrierEpoch: 42
capturedAtUtc: "2026-11-29T03:00:00Z"
applicationVersion: "orders-service-example"
scope:
  - "mongodb:orders"
  - "cassandra:shipping"
  - "neo4j:recommendations"
redisPolicy: "rebuild-cache-from-source"
artifacts:
  mongodb:
    id: "mongo-snapshot-042"
    restoreBoundary: "backup-tool-recorded-position"
  cassandra:
    id: "cassandra-snapshots-042"
    nodesCovered: "all-required-token-ranges"
  neo4j:
    id: "neo4j-backup-042"
    restoreBoundary: "backup-tool-recorded-position"
events:
  partitionOffsets: "saved-in-separate-verified-manifest"
validation:
  checksums: "verified"
  restoreDrill: "pending"
~~~

Thông tin `restoreBoundary` cần chứa dữ liệu có thể dùng được trong quy trình khôi phục (ví dụ vị trí log thật), không giữ nguyên chuỗi mô tả như trên. Trong hệ nhiều partition, cần lưu **offset cụ thể của từng partition**. Manifest và log cũng phải được giữ ở vị trí tách biệt, bảo vệ truy cập, kiểm chứng checksum và quản lý vòng đời theo chính sách backup.

## 8. Kiểm chứng bằng phục hồi thử

Đánh giá bản sao lưu bằng cách khôi phục lên **môi trường cô lập**, không được làm ảnh hưởng database đang chạy. Quy trình kiểm chứng:

1. Chọn một bộ backup đã hoàn tất và xác minh đầy đủ file, checksum, key giải mã, snapshot nền, log liên tục và manifest.
2. Dựng môi trường restore tương thích; khôi phục schema, index, constraint, cấu hình và dữ liệu theo hướng dẫn riêng của hệ lưu trữ.
3. Nếu có PITR, đưa mỗi datastore về ranh giới đã định; khôi phục outbox/message log và vị trí consumer cần thiết. Hạn chế kết nối từ môi trường phục hồi tới các dịch vụ production.
4. Chạy kiểm tra kỹ thuật: database start thành công, không thiếu SSTable/collection/relationship, chỉ mục hợp lệ, truy vấn Java hoạt động.
5. Chạy kiểm tra nghiệp vụ: đơn hàng có thanh toán tương ứng; tổng tiền cân bằng; sự kiện xử lý không mất hoặc bị áp dụng hai lần; cache/projection đúng sau rebuild.
6. Đối chiếu timestamp/offset cuối cùng đã phục hồi, đo thời gian từ bắt đầu restore đến khi hệ sẵn sàng phục vụ; lưu kết quả và nguyên nhân sai lệch.

Ví dụ với đơn hàng, có thể dùng truy vấn đối soát để bảo đảm mỗi `orderId` ở trạng thái `PAID` có một payment đã xác nhận; kiểm tra idempotency key để không ghi hai lần sau replay. Với Cassandra, kiểm tra dữ liệu ở các token range bắt buộc; với Neo4j, kiểm tra constraint và quan hệ; với Redis, kiểm tra cache được tái tạo sau mốc phục hồi.

Hai chỉ tiêu phải đo:

- **RPO (Recovery Point Objective)**: khoảng mất dữ liệu tối đa chấp nhận được tính từ thời điểm sự cố về mốc phục hồi. Ví dụ RPO 5 phút đòi hỏi snapshot/log có thể khôi phục đến một mốc đủ gần, không phải chỉ chạy một job backup mỗi 5 phút.
- **RTO (Recovery Time Objective)**: khoảng thời gian tối đa để phục hồi dịch vụ. Restore bản nền, replay log, rebuild index/cache và đối soát đều làm tăng RTO.

Nếu sự cố xảy ra lúc 12:00, snapshot cuối cùng là 10:00 và log đầy đủ liên tục đến 11:58, có thể **hướng tới** mốc 11:58 nếu công cụ hỗ trợ PITR và log không bị thiếu; RPO thực tế khi ấy khoảng 2 phút. Nếu log mất đoạn 11:15–11:16, không thể giả định vẫn khôi phục nhất quán tới 11:58.

## 9. Tình huống lỗi thường gặp và cách xử lý

| Tình huống | Nguyên nhân | Hành động đúng |
| --- | --- | --- |
| Backup báo thành công nhưng thiếu giao dịch liên quan | Dữ liệu được xuất tuần tự trong lúc ghi, không có consistent cut | Chuyển sang snapshot/backup hỗ trợ giao dịch hoặc phối hợp quiesce và replay. |
| Khôi phục MongoDB đúng nhưng Redis hiển thị trạng thái tương lai | Cache và nguồn chuẩn được sao lưu tại hai mốc | Loại bỏ và tái tạo cache/projection theo nguồn chuẩn. |
| Bản backup Cassandra giữa các node khác nhau | Snapshot mỗi node không có điều phối toàn cụm | Xác định lại ranh giới ứng dụng, đối soát replica và dùng quy trình backup phân tán phù hợp. |
| Không thể phát lại đến thời điểm muốn chọn | Oplog/AOF/commit log/event log không đầy đủ hoặc đã hết retention | Dừng khẳng định PITR cho mốc đó; khôi phục từ mốc hợp lệ cuối và sửa chính sách lưu log. |
| Ghi xảy ra sau khi “đã dừng” hệ thống | Worker nền, job, pod khác hoặc race qua cờ kiểm tra | Dùng barrier có xác nhận từ mọi writer và đợi in-flight writes hoàn tất. |
| Database mở được nhưng nghiệp vụ sai | Chỉ kiểm tra tệp và checksum, chưa kiểm tra bất biến | Thêm restore drill, truy vấn đối soát và kiểm thử luồng nghiệp vụ. |

## 10. Bài thực hành gợi ý

Tạo một ứng dụng Java thử nghiệm có MongoDB làm nguồn dữ liệu đơn hàng và Redis làm cache trạng thái. Một luồng liên tục tạo đơn và cập nhật trạng thái; luồng khác tạo backup bằng phương pháp được hỗ trợ.

1. Tạo ít nhất vài nghìn đơn hàng và ghi một `operationId` duy nhất cho mỗi giao dịch. Ở MongoDB, ghi đơn cùng outbox event trong cùng giao dịch nếu topology hỗ trợ.
2. Chạy luồng ghi, thực hiện một lần export tuần tự thiếu bảo đảm snapshot để nhận diện rủi ro, sau đó dùng quy trình snapshot/backup nhất quán đúng với cấu hình đang chạy.
3. Ghi manifest, ranh giới log và số lượng sự kiện; phục hồi hai bộ backup vào các môi trường cô lập.
4. Xóa/tái tạo Redis từ MongoDB và outbox; so sánh tỷ lệ đơn có payment hợp lệ, số sự kiện bị thiếu/trùng, RPO và RTO quan sát được.
5. Thử thêm tình huống mất một đoạn log hoặc consumer dừng giữa chừng. Ghi rõ trường hợp nào không thể đạt mốc phục hồi mong muốn.

**Tiêu chí đạt:** có thể nêu chính xác phạm vi của consistent cut; không thấy giao dịch dở dang trong ranh giới được cam kết; giải thích được trạng thái bất đồng bộ cần replay; manifest khớp artifact thật; và kết quả phục hồi thử chứng minh được các bất biến đã chọn.

Khi thiết kế backup cho MongoDB, Redis, Cassandra và Neo4j, câu hỏi quan trọng nhất luôn là: **“Nếu phục hồi bộ dữ liệu này, ứng dụng sẽ đứng ở mốc logic nào, và bằng chứng nào cho thấy các thay đổi liên quan không bị thiếu hoặc chồng chéo?”** Trả lời được câu hỏi đó mới có thể coi bản sao lưu là một phần hữu ích của kế hoạch phục hồi.
