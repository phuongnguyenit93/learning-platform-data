# Đánh giá khi độ phức tạp giao dịch vượt phạm vi lưu trữ bằng tệp

Lưu trữ bằng tệp phù hợp khi dữ liệu có cấu trúc đơn giản, số writer ít, thao tác chủ yếu là append hoặc thay thế một file theo cách nguyên tử, và quy trình phục hồi có thể mô tả ngắn gọn. Nhưng khi một nghiệp vụ phải cập nhật nhiều file cùng lúc, giữ invariant giữa các file, cho phép nhiều writer cạnh tranh, hỗ trợ truy vấn liên kết và phục hồi sau mọi điểm crash, ứng dụng có thể đang tự xây một hệ quản trị giao dịch.

Lúc đó cần đánh giá xem phần mềm còn đang dùng file như một định dạng lưu trữ đơn giản hay đã phải tự triển khai transaction manager gồm journal, locking, commit protocol, recovery, index, isolation và garbage collection. Nếu phần lớn công sức phát triển chuyển sang duy trì các cơ chế này, một database phù hợp thường giảm rủi ro và chi phí dài hạn.

Không có một số lượng file hay số transaction cố định để quyết định chuyển đổi. Một file store dùng các generation bất biến và một manifest pointer có thể cập nhật nhiều file trong một commit an toàn. Ngược lại, chỉ hai file mutable cũng đã khó nếu phải bảo đảm cả hai luôn đổi cùng nhau dưới nhiều writer và crash. Quyết định phải dựa trên invariant, failure model, concurrency, query pattern, yêu cầu durability và tổng chi phí vận hành.

## 1. Xác định transaction của nghiệp vụ

Transaction là một nhóm thay đổi phải được xem như một đơn vị logic. Nếu một phần thay đổi thành công nhưng phần còn lại thất bại, trạng thái lưu trữ có thể vi phạm quy tắc nghiệp vụ.

Ví dụ chuyển tiền cần:

1. Trừ 100.00 khỏi tài khoản nguồn.
2. Cộng 100.00 vào tài khoản đích.
3. Ghi một giao dịch ledger.
4. Cập nhật sequence hoặc audit metadata.

Các thay đổi này phải cùng thành công hoặc cùng không có hiệu lực. Nếu chỉ trừ tiền thành công mà cộng tiền thất bại, dữ liệu không còn đúng. Nếu số dư đã đổi nhưng ledger chưa ghi, hệ thống không thể giải thích hoặc đối soát trạng thái.

Trước khi chọn công nghệ, viết rõ:

- **Precondition:** điều kiện phải đúng trước khi bắt đầu.
- **Read set:** dữ liệu transaction đọc.
- **Write set:** file/record mà transaction thay đổi.
- **Invariant:** quan hệ phải luôn đúng sau commit.
- **Commit point:** thời điểm transaction được coi là đã commit.
- **Abort behavior:** cách loại bỏ thay đổi chưa commit.
- **Recovery rule:** cách quyết định kết quả sau crash.

Một transaction tốt có thể được mô tả bằng câu: nếu commit đã xảy ra thì tất cả thay đổi liên quan đều nhìn thấy theo cùng một phiên bản; nếu commit chưa xảy ra thì không thay đổi nào được xem là đã áp dụng.

## 2. Các thuộc tính giao dịch cần đánh giá

ACID là khung hữu ích để đặt câu hỏi:

| Thuộc tính | Câu hỏi cho file store | Dấu hiệu thiếu |
|---|---|---|
| Atomicity | Nhiều file có cùng commit hoặc cùng abort không? | Crash để lại một phần file mới và một phần file cũ |
| Consistency | Invariant có được kiểm tra trước và sau commit không? | Số dư, index hoặc manifest mâu thuẫn |
| Isolation | Hai writer đồng thời có thể đọc/ghi chồng nhau không? | Lost update, duplicate sequence, đọc trạng thái trung gian |
| Durability | Sau khi báo thành công, dữ liệu có còn sau process crash và power loss theo contract không? | Commit đã trả thành công nhưng metadata/file biến mất |

File API cung cấp primitive như write, force, move và lock. Những primitive này không tự ghép thành một transaction ACID. Ứng dụng phải định nghĩa thứ tự, commit point, lock scope, rollback/recovery và cách kiểm tra dữ liệu.

Phân biệt các failure model:

- **Process crash:** JVM bị kill hoặc exception làm process dừng.
- **OS crash:** kernel dừng trước khi hoàn tất writeback.
- **Power loss:** thiết bị mất điện, dữ liệu hoặc metadata còn trong cache có thể mất.
- **Storage error:** disk full, I/O error, bad sector hoặc filesystem read-only.
- **Concurrent process:** hai instance cùng mở một store.
- **Host/network failure:** client mất kết nối tới SMB/NFS hoặc storage service.

Một protocol chỉ chịu được process crash chưa chắc chịu được power loss. Tài liệu durability phải nói rõ mức nào được hỗ trợ và trên filesystem/provider nào.

## 3. Khi nào file store vẫn là lựa chọn hợp lý?

File store vẫn có ưu thế trong những trường hợp:

- Dữ liệu là blob hoặc document độc lập, mỗi object có một file bất biến.
- Ghi chủ yếu theo kiểu append-only log với một writer được điều phối.
- Snapshot/generation được tạo mới rồi publish qua một pointer duy nhất.
- Số lượng reader/writer và phạm vi lock nhỏ, dễ kiểm soát.
- Truy vấn chủ yếu theo ID hoặc scan tuần tự, không cần join hay nhiều index động.
- Khối lượng dữ liệu và recovery time nằm trong giới hạn đo được.
- Backup/restore có thể thực hiện theo snapshot nhất quán.
- Môi trường triển khai là filesystem đã kiểm chứng, thường trên một host.

Ví dụ phù hợp: cache có thể tái tạo, file upload bất biến kèm metadata đơn giản, snapshot cấu hình, artifact build, journal append-only hoặc một embedded store chuyên biệt có protocol nhỏ và được kiểm thử crash.

File store không mặc nhiên là giải pháp rẻ hơn database. Khi ứng dụng phải tự xây transaction protocol, phần code và công việc vận hành có thể đắt hơn nhiều so với dùng database đã có transaction engine.

## 4. Mẫu nhiều file vẫn có thể quản lý bằng một commit point

Không phải mọi cập nhật nhiều file đều cần database. Một cách thiết kế có thể kiểm soát được là dùng **generation bất biến**:

1. Reader chỉ đọc generation đang được CURRENT tham chiếu.
2. Writer tạo generation mới trong thư mục staging.
3. Writer ghi tất cả file mới, kiểm tra checksum và force nội dung.
4. Writer tạo manifest mô tả trọn bộ file của generation mới.
5. Writer force manifest.
6. Writer publish một pointer CURRENT duy nhất bằng atomic replace đã kiểm chứng.
7. Reader đọc CURRENT đúng một lần, sau đó dùng manifest đó cho toàn bộ thao tác.
8. Generation cũ chỉ được reclaim khi không còn reader hoặc backup nào tham chiếu.

~~~mermaid
flowchart TD
    A[CURRENT points to gen-10] --> B[Reader pins gen-10]
    A --> C[Writer builds gen-11 in staging]
    C --> D[Write and force all immutable files]
    D --> E[Write and verify manifest]
    E --> F[Publish CURRENT to gen-11]
    F --> G[New readers use gen-11]
    B --> H[Old reader finishes]
    H --> I[GC may reclaim gen-10]
~~~

Trong mô hình này, nhiều file được thay đổi về mặt logic nhưng chỉ có một pointer commit. Reader không được mở từng đường dẫn mutable độc lập, vì có thể đọc file A từ generation cũ và file B từ generation mới. Reader phải pin generation hoặc manifest ngay từ đầu transaction.

Mô hình này phù hợp với snapshot, config bundle, index generation hoặc tập dữ liệu đọc nhiều/ghi theo batch. Nó kém phù hợp khi mỗi request cần cập nhật vài record nhỏ trong các file khác nhau với latency thấp, nhiều writer hoặc query tùy ý.

### Những điều kiện để generation publish an toàn

- Tất cả file generation mới là immutable sau khi publish.
- Staging và target nằm trên cùng filesystem nếu cần atomic move.
- File data và manifest được force theo durability contract.
- Pointer có version, generation ID, transaction ID và checksum.
- Atomic replace và directory durability được kiểm chứng trên provider triển khai.
- Writer được serialize hoặc kiểm tra CURRENT vẫn trỏ base generation mà writer đã đọc; nếu không, phải báo conflict/rebase thay vì publish đè update mới hơn.
- Reader đọc pointer một lần và giữ generation pin/lease.
- GC không xóa generation còn reader, backup hoặc transaction tham chiếu.
- Startup recovery có thể reconcile crash trước/sau pointer publish.

Atomic rename chỉ đảm bảo một thay đổi tên trong namespace theo semantics của provider. Nó không tự làm nhiều file mutable thành một transaction và cũng không tự bảo đảm directory entry bền vững qua power loss.

## 5. Dấu hiệu độ phức tạp đã vượt phạm vi file store

### 5.1. Một transaction phải thay đổi nhiều file mutable

Nếu một nghiệp vụ thường xuyên phải ghi nhiều file hiện hành và cần tất cả thay đổi cùng có hiệu lực, file store cần journal hoặc protocol generation. Nếu mỗi lần thêm một file lại phải sửa recovery, rollback và crash matrix, transaction boundary đã trở thành một thành phần lớn của hệ thống.

### 5.2. Có nhiều writer cạnh tranh

Một writer duy nhất với lock rõ ràng dễ kiểm soát hơn nhiều writer cập nhật các partition khác nhau. Khi cần:

- Row-level hoặc key-level locking.
- Optimistic concurrency và compare-and-swap.
- Unique constraint giữa nhiều record.
- Deadlock detection hoặc lock timeout policy.
- Isolation giữa transaction đọc và ghi.
- Nhiều process hoặc nhiều host cùng ghi.

thì tự triển khai lock manager có thể phức tạp và dễ sai. Một file lock toàn store sẽ đơn giản nhưng giới hạn throughput; chia lock theo file/record lại tạo bài toán lock ordering và deadlock.

### 5.3. Query không còn là đọc file theo ID

Các yêu cầu sau là tín hiệu nên xem xét database:

- Tìm theo nhiều field và kết hợp điều kiện.
- Sort, pagination và aggregate trên tập dữ liệu lớn.
- Join nhiều loại entity.
- Secondary index thay đổi thường xuyên.
- Unique constraint hoặc foreign-key-like invariant.
- Truy vấn đồng thời trong khi writer cập nhật.

Một số query có thể phục vụ bằng index file, nhưng index lại phải được commit đồng bộ với data file. Khi có nhiều index, update transaction phải giữ nhất quán giữa tất cả bản sao dẫn xuất. Database đã giải quyết bài toán này ở tầng storage engine.

### 5.4. Recovery protocol trở thành một sản phẩm riêng

Nếu team phải duy trì:

- WAL hoặc undo/redo log.
- Transaction coordinator và transaction ID.
- Prepare/commit/abort state.
- Lock manager, lease và fencing token.
- Checkpoint, snapshot và log truncation.
- Recovery scanner, repair tool và online scrub.
- Index rebuild và consistency checker.
- Reader pin, generation GC và backup coordination.

thì cần tính chi phí xây và kiểm thử những thành phần đó. Nếu các cơ chế này chiếm phần lớn effort của file store, database thường là lựa chọn kinh tế và an toàn hơn.

### 5.5. Giao dịch cần vượt qua nhiều host hoặc service

File lock trên local filesystem không phải distributed transaction coordinator. SMB/NFS còn phụ thuộc server, client cache, network partition và lock recovery. Nếu nhiều service hoặc nhiều host cần cùng cập nhật một invariant, nên đặt dữ liệu và transaction boundary tại một storage service/database có protocol được hỗ trợ.

### 5.6. Latency, throughput hoặc recovery time không còn đạt

Đo:

- p50/p95/p99 commit latency.
- Lock wait và lock hold duration.
- Bytes/records phải rewrite cho một cập nhật nhỏ.
- Thời gian replay WAL và rebuild index.
- Thời gian backup/restore.
- GC backlog và số generation đang giữ.
- Tỷ lệ lỗi atomic move, force và recovery.

Nếu một thay đổi nhỏ phải rewrite snapshot lớn hoặc chờ lock toàn store, kiến trúc có thể không còn phù hợp với workload. Không quyết định chỉ từ một benchmark; đo trên workload và filesystem gần production.

## 6. Bảng quyết định: file store hay database?

| Nhu cầu | File store có thể phù hợp | Nên đánh giá database khi |
|---|---|---|
| Atomicity | Một file hoặc một immutable generation publish qua pointer | Nhiều mutable record phải commit cùng nhau thường xuyên |
| Writer | Một writer hoặc batch writer được điều phối | Nhiều writer độc lập và contention cao |
| Isolation | Reader pin snapshot; lock scope đơn giản | Cần transaction isolation và concurrent update |
| Query | Lookup theo ID, scan tuần tự | Join, filter, aggregate, nhiều secondary index |
| Constraint | Validate trong một transaction đơn giản | Unique/foreign-key/business constraint giữa nhiều record |
| Recovery | Journal ngắn, crash matrix nhỏ, RTO đạt | Recovery code lớn, khó chứng minh hoặc quá lâu |
| Deployment | Một host, filesystem local đã kiểm chứng | Nhiều host/service hoặc network filesystem |
| Scale | Dataset và write amplification nằm trong budget | Dữ liệu/throughput tăng nhanh, lock toàn store thành bottleneck |
| Operations | Team hiểu protocol, có test và runbook | Cần tooling query, backup, replication, monitoring đã có |

Một hàng ở cột phải không tự động bắt buộc đổi công nghệ. Hãy đánh giá mức độ quan trọng của yêu cầu, tần suất xảy ra và khả năng kiểm chứng. Nhưng nếu nhiều hàng cùng xuất hiện, nên làm prototype database và so sánh tổng chi phí.

## 7. Ví dụ phân tích: cập nhật số dư và ledger

Giả sử hệ thống lưu:

- accounts/A-100.json: số dư tài khoản A.
- accounts/B-200.json: số dư tài khoản B.
- ledger/2026-12.log: lịch sử giao dịch.
- indexes/by-account.idx: index tra cứu giao dịch.

Một lệnh chuyển 100.00 cần cập nhật cả bốn file. Nếu chỉ atomic replace từng file, thứ tự nào cũng có crash window:

| Crash sau bước | Trạng thái có thể còn lại | Vấn đề |
|---|---|---|
| Ghi A mới | A đã trừ, B chưa cộng | Mất tiền |
| Ghi B mới | A và B đổi, ledger cũ | Không có audit record |
| Append ledger | Data đổi, index chưa đổi | Query bỏ sót giao dịch |
| Cập nhật index | Index/data có thể không cùng generation | Kết quả query không nhất quán |

Thêm một lock toàn store giúp tránh hai writer chạy đồng thời, nhưng không tự giải quyết crash giữa các bước. Thêm temp file cho từng file cũng chỉ làm từng lần replace nguyên tử; cả nhóm file vẫn chưa atomic.

### Phương án A: file store với journal và recovery

Protocol có thể:

1. Acquire exclusive transaction lock.
2. Ghi BEGIN cùng transaction ID và expected sequence.
3. Ghi đầy đủ REDO records cho A, B, ledger và index.
4. Force BEGIN và toàn bộ REDO records theo durability policy.
5. Ghi COMMIT marker rồi force journal; đây là commit point của protocol.
6. Apply REDO vào file data/index theo cách idempotent.
7. Force các file đã đổi, ghi và force checkpoint.
8. Release lock sau khi trạng thái đã được áp dụng, hoặc chỉ sớm hơn nếu mọi reader đều đọc qua journal-aware snapshot protocol.

Recovery phải phân biệt transaction có COMMIT với transaction chỉ có BEGIN/REDO. Nếu crash sau COMMIT nhưng trước khi apply hết file, recovery phải redo phần còn thiếu. Nếu crash trước COMMIT, bỏ REDO records chưa commit. Mọi bước apply phải idempotent. Protocol dùng undo logging sẽ có thứ tự force và quy tắc rollback khác; không trộn hai mô hình nếu chưa định nghĩa rõ.

Đây là một transaction engine thu nhỏ. Cần kiểm thử crash tại từng ranh giới write/force/rename, cả process crash và power loss nếu contract yêu cầu. Cũng cần xử lý journal truncation, checksum, sequence gap, lock owner chết, checkpoint và GC.

### Phương án B: immutable generation và một manifest pointer

Writer tạo generation mới chứa cả bốn file, xác minh manifest rồi publish CURRENT một lần. Reader pin generation trước khi đọc. Đây là mô hình tốt nếu chuyển tiền xảy ra theo batch hoặc toàn bộ state có thể snapshot theo chi phí chấp nhận được.

Nếu mỗi giao dịch chỉ thay đổi hai account trong hàng triệu record, phải copy hoặc rebuild quá nhiều dữ liệu cho mỗi transaction. Có thể dùng segment/index delta, nhưng khi delta, compaction, conflict và query tăng lên, protocol lại tiến gần database engine.

### Phương án C: database transaction

Trong database quan hệ, một transaction có thể cập nhật account và ledger cùng một commit:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100.00
WHERE account_id = 'A-100'
  AND balance >= 100.00;

-- Ứng dụng phải xác minh đúng một row đã được cập nhật.

UPDATE accounts
SET balance = balance + 100.00
WHERE account_id = 'B-200';

INSERT INTO ledger (
    transaction_id, source_account, target_account, amount, created_at
) VALUES (
    'TX-9001', 'A-100', 'B-200', 100.00, CURRENT_TIMESTAMP
);

COMMIT;
~~~

Ứng dụng phải kiểm tra cả hai lệnh UPDATE đều ảnh hưởng đúng một row; nếu không thì ROLLBACK. Cột transaction_id của ledger nên có unique constraint để chống ghi trùng khi caller retry sau timeout không rõ kết quả. Ví dụ cũng cần kiểm tra account nguồn và đích khác nhau theo business rule. Điểm chính là data, ledger và constraint nằm trong cùng transaction boundary do database quản lý. Index được cập nhật bởi engine theo commit protocol.

## 8. Ước lượng chi phí của transaction manager tự xây

Không chỉ đếm số dòng code. Hãy ước lượng toàn bộ vòng đời:

| Thành phần | Câu hỏi đánh giá |
|---|---|
| Format và schema | Có version, migration, backward compatibility và validation không? |
| Commit protocol | Có một commit point rõ ràng? Commit point đã được force đúng thứ tự? |
| Journal/WAL | Có framing, checksum, sequence, truncation và checkpoint không? |
| Locking | Có process lock, lock ordering, timeout, owner recovery và fencing không? |
| Isolation | Reader có thấy trạng thái giữa transaction không? Có snapshot pin không? |
| Recovery | Mọi crash point đều có hành động xác định và idempotent không? |
| Index | Index được cập nhật cùng data hay rebuild? Có thể phục hồi khi index hỏng không? |
| Backup | Snapshot có nhất quán với manifest, journal và generation không? |
| GC | Khi nào file cũ được xóa an toàn? Có reader/backup pin không? |
| Operations | Có metrics, alert, repair tool, runbook và diễn tập restore không? |
| Testing | Có process kill, disk full, I/O failure, concurrent writer và power-loss test không? |
| Security | Có path traversal, symlink, ACL, encryption và key rotation policy không? |

Mỗi mục cần một owner, test và runbook. Nếu không ai có thể giải thích commit point hoặc chứng minh recovery bằng fault injection, transaction protocol chưa đủ trưởng thành để giữ dữ liệu quan trọng.

### Một thang đánh giá thực dụng

Chấm mỗi chiều từ 0 đến 2:

- **0:** yêu cầu đơn giản, có một cơ chế nhỏ và đã kiểm thử.
- **1:** cần protocol bổ sung nhưng phạm vi rõ và có thể chứng minh.
- **2:** cần nhiều cơ chế phối hợp, nhiều failure mode hoặc khó kiểm thử đầy đủ.

Các chiều có thể chấm:

1. Số file mutable trong một transaction.
2. Số writer và phạm vi lock.
3. Mức isolation cần thiết.
4. Độ phức tạp query/index.
5. Số crash point và recovery action.
6. Yêu cầu multi-host/network storage.
7. Recovery/backup/restore effort.
8. Chi phí vận hành và chuyên môn cần duy trì.

Tổng điểm chỉ dùng để mở cuộc thảo luận và so sánh phương án, không phải ngưỡng kỹ thuật phổ quát. Một yêu cầu quan trọng như multi-host atomic transaction có thể đủ để loại file store dù tổng điểm thấp. Ngược lại, nhiều file bất biến được publish bằng một manifest có thể vẫn đơn giản dù số file lớn.

## 9. Chọn loại database phù hợp

Chuyển khỏi file store không có nghĩa mặc định phải dùng một database server lớn.

| Lựa chọn | Phù hợp khi | Cần lưu ý |
|---|---|---|
| SQLite hoặc embedded relational DB | Một ứng dụng/host cần SQL, transaction và local durability | Một writer tại một thời điểm; kiểm tra workload và filesystem local |
| Relational DB server | Nhiều client/service, concurrent transaction, join và constraint | Vận hành server, connection pool, backup, migration và HA |
| Embedded key-value store | Lookup theo key, transaction theo phạm vi engine hỗ trợ | Query hạn chế; kiểm tra lock, transaction scope và portability |
| Document database | Record linh hoạt, query theo document và scale theo mô hình hỗ trợ | Transaction nhiều document có chi phí/giới hạn riêng |
| Object/blob storage + database metadata | Blob lớn, bất biến; metadata cần transaction và query | Không có atomic transaction chung giữa object store và DB; cần state machine/outbox/compensation |

### Khi SQLite là bước chuyển hợp lý

SQLite có thể phù hợp nếu:

- Ứng dụng chạy trên một host hoặc một instance truy cập file database trên local disk.
- Cần transaction SQL, index và constraint.
- Write concurrency vừa phải và có thể chấp nhận writer được tuần tự hóa.
- Không cần nhiều host cùng mở database file qua network share.

SQLite không nên được coi như một database server phân tán. Đặt database file trên network filesystem hoặc để nhiều host ghi trực tiếp cần đánh giá kỹ locking và durability; thường nên dùng server database khi nhiều host cần truy cập.

### Khi cần database server

Đánh giá server database khi:

- Nhiều service/host cùng ghi.
- Cần nhiều transaction đồng thời.
- Cần isolation, constraints và query phức tạp.
- Cần replication, failover, centralized backup hoặc operational tooling.
- File store bắt đầu có lock manager, WAL, index manager và recovery service riêng.

Chọn công nghệ dựa trên workload, SLA, năng lực vận hành và chi phí; không chọn chỉ vì một công nghệ đang phổ biến.

## 10. Đừng bỏ qua transaction giữa database và file/object storage

Ngay cả khi chuyển metadata sang database, ứng dụng có thể vẫn lưu blob trong filesystem hoặc object storage. Database transaction không tự bao gồm file bên ngoài.

Ví dụ upload:

1. Ghi blob vào object store dưới key staging.
2. Xác minh blob và checksum.
3. Trong một database transaction, insert metadata ở trạng thái PENDING cùng idempotency key.
4. Sau khi blob đã sẵn sàng, cập nhật metadata thành READY trong một transaction.

Nếu upload thành công nhưng metadata insert thất bại, blob mồ côi. Nếu metadata được đánh dấu READY trước khi blob bền vững, reader thấy object không tồn tại.

Các cách xử lý:

- Upload blob vào key staging, xác minh checksum, sau đó đánh dấu ready bằng transaction metadata.
- Dùng trạng thái PENDING/READY/FAILED và một worker reconcile.
- Dùng outbox để phát event sau commit database.
- Dọn blob mồ côi bằng GC có grace period và reference check.
- Dùng idempotency key để retry không tạo object trùng.

Nếu cần xóa blob và cập nhật database, dùng tombstone/state machine rồi cleanup bất đồng bộ. Không giả định transaction SQL có thể rollback một thao tác đã xảy ra trên filesystem hoặc object store.

Tương tự, một transaction SQL chỉ bảo đảm atomicity trong phạm vi database transaction đó. Nếu một nghiệp vụ cập nhật nhiều database hoặc gọi service bên ngoài, cần cân nhắc transactional outbox, saga với compensation/idempotency hoặc distributed transaction coordinator nếu các hệ thống đều hỗ trợ. Đổi file store sang database không tự giải quyết mọi distributed transaction.

## 11. Kế hoạch chuyển đổi từ file store

Chuyển đổi nên diễn ra theo các bước có thể kiểm chứng:

1. **Inventory:** liệt kê record, file, manifest, index, journal và dependency.
2. **Define source of truth:** xác định file nào là dữ liệu chính, file nào là cache/index dẫn xuất.
3. **Map schema:** định nghĩa bảng, key, constraint, decimal precision, timestamp/timezone và version.
4. **Build importer:** đọc file bằng parser strict, kiểm tra checksum và từ chối dữ liệu lỗi.
5. **Backfill:** import vào database staging hoặc schema riêng; ghi checkpoint để tiếp tục được.
6. **Reconcile:** so sánh record count, key set, aggregate, sequence range và digest theo partition.
7. **Choose cutover:** maintenance window hoặc cơ chế change capture/outbox phù hợp.
8. **Freeze old writer:** dừng mọi writer cũ trước khi chốt watermark cuối.
9. **Final sync:** import delta đến watermark, xác minh và chuyển read/write traffic.
10. **Observe:** theo dõi error rate, latency, constraint violation và reconciliation.
11. **Retain rollback window:** giữ file store ở trạng thái read-only, có backup và policy quay lui rõ.
12. **Retire:** chỉ xóa dữ liệu cũ sau khi restore test và retention policy cho phép.

Không dual-write hai hệ thống độc lập rồi giả định cả hai luôn cùng commit. Nếu cần chạy song song, phải có một source of truth và cơ chế reconcile idempotent. Dual-write không có coordinator có thể tạo trạng thái một bên thành công, bên kia thất bại.

### Cutover có watermark

Một cách đơn giản:

~~~text
T0: file store is authoritative
T1: stop accepting new writes
T2: wait for active transaction and force final journal
T3: record final committed sequence = W
T4: import/replay records through W into database
T5: verify count, digest, invariants and indexes
T6: switch application to database
T7: keep file store read-only for rollback window
~~~

Nếu không thể dừng ghi, cần change capture có sequence bền vững và quy trình cutover được thiết kế riêng. Không dùng mtime hoặc thứ tự tên file làm watermark nếu chúng không phản ánh commit order.

## 12. Các anti-pattern cần tránh

- Dùng nhiều file mutable và hy vọng thứ tự write sẽ đủ an toàn.
- Cho rằng atomic move của từng file đồng nghĩa atomicity của cả transaction.
- Ghi COMMIT log sau khi đã trả thành công cho caller.
- Force checkpoint trước data mà checkpoint xác nhận.
- Dùng một lock file nhưng có writer khác không tuân thủ protocol.
- Dùng lock toàn store để che vấn đề concurrency mà không đo throughput.
- Tự thêm index nhưng không có cơ chế rebuild và consistency check.
- Bỏ qua recovery test vì process crash hiếm xảy ra.
- Xóa generation cũ ngay sau publish mà không pin reader/backup.
- Dùng file store trên network share mà chưa kiểm tra lock/rename/force.
- Dual-write file và database không có idempotency hoặc reconciliation.
- Chuyển sang database nhưng không xác định schema, source of truth và rollback plan.

## 13. Quy trình đánh giá trong một buổi design review

Đưa một transaction thực tế vào review và trả lời theo thứ tự:

1. Viết invariant bằng câu kiểm chứng được.
2. Liệt kê read set và write set.
3. Vẽ timeline từ BEGIN đến COMMIT.
4. Đánh dấu mọi syscall có thể crash hoặc trả lỗi.
5. Với mỗi crash point, xác định recovery action.
6. Xác định lock owner, lock scope và reader visibility.
7. Đo write amplification, lock wait, commit latency và recovery time.
8. Xác định query/index requirements hiện tại và 12 tháng tới.
9. Đánh giá filesystem/provider và deployment topology.
10. So sánh chi phí file protocol với embedded DB và server DB.
11. Chọn phương án, nêu giới hạn và tiêu chí xem xét lại.

Design review không kết thúc bằng câu “file vẫn chạy được”. Cần có bằng chứng rằng protocol đáp ứng invariant, failure model và workload mục tiêu.

## 14. Checklist quyết định

- [ ] Transaction boundary và invariant được viết rõ.
- [ ] Read set/write set của transaction đã biết.
- [ ] Có một commit point duy nhất hoặc protocol commit được chứng minh.
- [ ] Mọi crash point có recovery action xác định.
- [ ] Recovery idempotent và có fault-injection test.
- [ ] Concurrent writer không tạo lost update hoặc sequence conflict.
- [ ] Reader không thấy trạng thái giữa transaction.
- [ ] Index có thể rebuild hoặc commit đồng bộ với data.
- [ ] Backup/restore giữ cùng generation và commit boundary.
- [ ] Filesystem/provider đáp ứng atomicity và durability contract.
- [ ] Lock và fencing phù hợp topology triển khai.
- [ ] Latency, throughput, write amplification và RTO đạt mục tiêu.
- [ ] Team có thể vận hành, repair và diễn tập restore.
- [ ] Đã so sánh tổng chi phí với embedded/database server.
- [ ] Migration có source of truth, watermark, reconciliation và rollback.

Nếu không thể đánh dấu các mục quan trọng, hãy giảm scope transaction hoặc chuyển sang storage engine có transaction support phù hợp.

## Kết luận

File store phù hợp khi transaction đơn giản, writer được kiểm soát, dữ liệu bất biến hoặc có thể publish theo một manifest pointer, query hạn chế và recovery protocol nhỏ. Khi nghiệp vụ thường xuyên cập nhật nhiều file mutable, cần isolation cho nhiều writer, constraint giữa record, query/index phức tạp, nhiều host hoặc recovery manager ngày càng lớn, ứng dụng có thể đang tự xây database engine. Hãy so sánh chi phí duy trì protocol đó với SQLite/embedded store hoặc database server theo workload thật. Quyết định tốt dựa trên invariant, failure model, benchmark, recovery test và năng lực vận hành; không dựa riêng vào số file hay xu hướng công nghệ.
