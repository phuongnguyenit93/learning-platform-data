# Đánh dấu xóa logic trước khi thu hồi vật lý

Trong hệ thống lưu trữ bằng tệp, xóa một bản ghi và thu hồi byte của bản ghi đó là hai việc khác nhau. Khi người dùng xóa một tài khoản, ứng dụng cần ngừng hiển thị và ngừng cho phép cập nhật tài khoản ngay tại một commit point xác định. Nhưng byte cũ có thể vẫn nằm trong journal, snapshot, index, backup hoặc segment đang được reader sử dụng. Xóa ngay file chứa dữ liệu có thể làm hỏng transaction chưa hoàn tất, khiến reader đang chạy lỗi hoặc làm dữ liệu cũ xuất hiện trở lại sau recovery.

Một thiết kế an toàn thường đánh dấu xóa logic trước. Hệ thống ghi tombstone hoặc trạng thái deleted vào nguồn sự thật, commit thay đổi, rồi mọi reader tuân theo trạng thái mới. Sau đó, một tiến trình cleanup kiểm tra retention, snapshot, backup, replica và reader lease để quyết định khi nào dữ liệu không còn cần thiết. Chỉ khi vượt qua các điều kiện đó, hệ thống mới thu hồi vật lý bằng compaction, xóa file hoặc dọn segment cũ.

Bài viết này giải thích vòng đời xóa từ yêu cầu nghiệp vụ đến thu hồi byte trong Java file persistence. Trọng tâm là tombstone, watermark an toàn, reader pin/lease/epoch, cleanup có thể chạy lại sau crash và các giới hạn của việc xóa file trên filesystem.

## 1. Phân biệt xóa logic và xóa vật lý

**Xóa logic (logical delete)** thay đổi trạng thái mà ứng dụng nhìn thấy. Sau khi transaction xóa được commit, truy vấn thông thường coi record là không tồn tại hoặc đã bị xóa. Dữ liệu cũ vẫn có thể còn trong file.

**Thu hồi vật lý (physical reclamation)** giải phóng không gian lưu trữ mà dữ liệu cũ chiếm dụng. Việc này có thể cần merge/compaction để loại record cũ khỏi segment mới, sau đó xóa segment cũ khi không còn reader nào sử dụng.

Hai thao tác có thời điểm hoàn tất khác nhau:

~~~text
Người dùng yêu cầu xóa
        |
        v
Ghi tombstone / deleted state
        |
        v
Commit transaction
        |
        v
Record biến mất khỏi read view mới
        |
        |  Retention, snapshot, backup,
        |  replica và reader lease được kiểm tra
        v
Đủ điều kiện thu hồi
        |
        v
Compaction / unlink file / cleanup
        |
        v
Không còn bản dữ liệu online cần giữ
~~~

API xóa thường nên trả thành công sau khi trạng thái xóa logic đã commit theo durability contract. Không nên chờ toàn bộ byte cũ biến mất khỏi mọi backup hoặc thiết bị lưu trữ trước khi trả kết quả nghiệp vụ; đó là quy trình retention/cleanup riêng.

### 1.1. Vì sao không xóa file ngay khi nhận yêu cầu?

Một file có thể đồng thời chứa:

- Record đang hoạt động của nhiều entity.
- Phiên bản cũ cần cho snapshot reader.
- Journal event đã commit nhưng chưa được checkpoint.
- Index page tham chiếu đến offset trong file.
- Dữ liệu thuộc một transaction nhiều record.
- Byte đang được process khác đọc qua FileChannel hoặc memory mapping.

Nếu xóa file hoặc truncate ngay, có thể làm reader đang chạy mất dữ liệu, index trỏ vào offset không còn hợp lệ hoặc recovery không thể dựng lại trạng thái đã commit. Vì vậy, xóa logic phải được công bố qua protocol của storage; cleanup chỉ xử lý những byte đã được chứng minh là không còn cần.

### 1.2. Các trạng thái vòng đời

Một lifecycle có thể mô hình hóa như sau:

| Trạng thái | Ý nghĩa | Có xuất hiện trong truy vấn thông thường? |
|---|---|---|
| LIVE | Record đang hoạt động. | Có. |
| TOMBSTONED | Xóa logic đã commit. | Không. |
| RETAINED | Đã xóa logic nhưng còn thời hạn lưu hoặc legal hold. | Không. |
| RECLAIMABLE | Đã hết retention và không còn reader/source cần dữ liệu. | Không. |
| RECLAIMING | Cleanup đã nhận quyền xử lý và đang tạo generation/thu hồi file. | Không. |
| RECLAIMED | Các bản online thuộc phạm vi cleanup đã được thu hồi. | Không. |

Không nhất thiết phải ghi mọi trạng thái thành record riêng. Một số trạng thái có thể được suy ra từ tombstone, manifest, retention policy và cleanup checkpoint. Tuy nhiên, ranh giới giữa trạng thái nghiệp vụ và trạng thái cleanup phải rõ ràng.

## 2. Tombstone: bản ghi đánh dấu xóa

Trong append-only journal hoặc LSM-style storage, không sửa record cũ tại chỗ để xóa. Thay vào đó, append một tombstone có key và version/sequence mới hơn.

Ví dụ:

~~~text
PUT customer/42 version=7 payload=...
DELETE customer/42 version=8
~~~

Khi dựng read view, reader so sánh version. Tombstone version 8 thắng record version 7, nên customer/42 được coi là đã xóa. Record cũ vẫn tồn tại trong run nền cho đến khi compaction chứng minh có thể loại bỏ nó.

### 2.1. Nội dung của tombstone

Một tombstone có thể chứa:

| Trường | Mục đích |
|---|---|
| key/entity ID | Xác định đối tượng bị xóa. |
| delete sequence/version | Đảm bảo tombstone thắng các phiên bản trước. |
| transaction ID | Hỗ trợ idempotency và recovery. |
| committed generation | Xác định storage generation chứa tombstone. |
| deletedAt | Hỗ trợ retention theo thời gian nếu policy dùng thời gian. |
| reason/category | Phân loại nghiệp vụ hoặc audit nếu được phép lưu. |
| policy/retention class | Chỉ định thời hạn lưu hoặc nhóm xử lý. |

Không dùng timestamp máy làm thứ tự phiên bản. Sequence/version phải do commit protocol cấp. Timestamp có thể phục vụ retention hoặc audit, nhưng cần nguồn thời gian và quy tắc clock skew rõ ràng nếu nhiều process tham gia.

### 2.2. Tombstone phải được commit như một transaction

Một thao tác xóa có thể cần:

1. Kiểm tra quyền và điều kiện xóa.
2. Kiểm tra version hiện tại để tránh xóa nhầm phiên bản mới hơn.
3. Ghi tombstone cùng transaction ID và sequence.
4. Ghi commit marker theo journal format.
5. Force theo durability policy.
6. Cập nhật read view/index để truy vấn mới không trả record.
7. Chỉ sau commit mới trả kết quả thành công.

Nếu tombstone đã ghi nhưng transaction chưa commit, recovery phải áp dụng quy tắc journal để bỏ phần transaction dở dang. Không coi bất kỳ byte DELETE nào xuất hiện trong file là một delete đã commit.

### 2.3. Xóa phải idempotent

Caller có thể retry sau timeout mà không biết lần xóa trước đã commit hay chưa. Dùng transaction ID hoặc idempotency key ổn định để retry không tạo ra nhiều thao tác xóa độc lập.

Hành vi khi xóa một key đã tombstoned cần được định nghĩa: trả thành công như thao tác idempotent, trả trạng thái already deleted hoặc trả not found. Dù chọn cách nào, không được tạo sequence hoặc side effect khác nhau chỉ vì caller gửi lại cùng request.

### 2.4. Delete và recreate cùng một key

Nếu một key được xóa rồi tạo lại, record mới phải có generation/version lớn hơn tombstone. Ví dụ:

~~~text
PUT customer/42 generation=3 sequence=100
DELETE customer/42 generation=3 sequence=140
PUT customer/42 generation=4 sequence=155
~~~

Tombstone sequence 140 không được xóa nhầm record generation 4. Compaction so sánh version theo cùng một quy tắc và không dùng tên file hoặc mtime để chọn bản mới nhất.

## 3. Xóa logic phải có hiệu lực ngay trong read path

Sau commit, mọi truy vấn thông thường phải coi record là đã xóa. Nếu ứng dụng chỉ ghi tombstone nhưng lookup vẫn trả record cũ từ base snapshot, xóa logic chưa được thực thi đúng.

Các nguồn dữ liệu cần phối hợp:

- Base snapshot hoặc immutable run.
- Journal tail.
- Delta index và base index.
- Cache trong process.
- Cache ở process khác nếu có.
- Read replica hoặc worker nền.

### 3.1. Lookup phải ưu tiên version mới nhất

Với base + delta:

1. Tìm tombstone/update mới nhất trong delta theo key.
2. Nếu có version mới hơn base, dùng delta đó.
3. Nếu delta mới nhất là tombstone, trả not found/deleted.
4. Nếu không có delta, đọc base.

Không dừng lookup ở bản ghi LIVE đầu tiên nếu một tombstone mới hơn có thể nằm trong nguồn khác.

### 3.2. Cache invalidation

Cache cần nhận biết delete sequence hoặc generation. Khi commit tombstone:

- Xóa hoặc thay cache entry bằng tombstone/version marker.
- Reject cache entry có version thấp hơn tombstone.
- Gửi invalidation tới process khác theo cơ chế đã định nghĩa.
- Đặt TTL làm lớp bảo vệ bổ sung, không thay thế commit/version protocol.

Nếu process khác tạm thời mất kết nối, nó không được tiếp tục phục vụ stale data trong tình huống yêu cầu read-after-delete. Có thể yêu cầu đọc manifest/version mới, dùng lease có giới hạn hoặc từ chối request khi không xác minh được freshness.

### 3.3. Index không phải nguồn sự thật

Index có thể còn entry trỏ đến record đã tombstoned. Lookup phải xác minh trạng thái/version từ nguồn dữ liệu có thẩm quyền. Compaction hoặc index rebuild sẽ loại entry đó sau. Nếu index là dữ liệu dẫn xuất, có thể rebuild; không nên xóa journal/snapshot source chỉ vì index đã bỏ entry.

## 4. Khi nào tombstone được phép thu hồi?

Tombstone là bằng chứng cho biết một record cũ đã bị xóa. Nếu xóa tombstone trong khi một run cũ vẫn chứa record LIVE, record đó có thể xuất hiện trở lại sau merge hoặc rebuild index.

Vì vậy, cleanup cần xác định **safe reclamation point**: một watermark mà mọi read view và source còn được phép sử dụng đều đã vượt qua. Với hệ thống có MVCC, snapshot reader có thể cần nhìn thấy phiên bản trước; với hệ thống có backup/replica, các bản lưu đó có thể cần tombstone lâu hơn.

### 4.1. Các điều kiện cần kiểm tra

Trước khi loại một tombstone hoặc version cũ, hãy kiểm tra:

- Mọi run/base file online có thể chứa phiên bản trước đã được compact hoặc loại khỏi manifest hiện hành.
- Không có reader đang pin generation/sequence cũ cần phiên bản đó.
- Không có snapshot transaction còn hoạt động với read timestamp thấp hơn delete sequence.
- Replica/consumer đã nhận tombstone hoặc đã vượt qua replication watermark.
- Backup/restore policy vẫn có đủ thông tin để không hồi sinh record đã xóa.
- Legal hold, retention policy hoặc yêu cầu audit không yêu cầu giữ nội dung.
- Không có transaction đang mở có thể commit một write cũ hơn theo conflict rule.

Không gộp mọi điều kiện thành một khoảng thời gian cố định nếu hệ thống có reader sống lâu hoặc backup giữ nhiều thế hệ. Thời gian chỉ là một tín hiệu; watermark và lease mới chứng minh được consumer đã đi qua một điểm dữ liệu.

### 4.2. Safe watermark

Giả sử storage có sequence toàn cục tăng dần. Có thể định nghĩa low watermark:

\[
W_{safe} = \min(W_{reader}, W_{snapshot}, W_{replica}, W_{backup})
\]

Trong đó mỗi thành phần là sequence thấp nhất còn có thể cần để phục vụ một read view hoặc khôi phục hợp lệ. Chỉ loại version cũ hơn watermark theo quy tắc inclusive/exclusive đã định nghĩa. Công thức này chỉ dùng trực tiếp khi các watermark cùng thuộc một miền sequence; backup không có sequence tương thích thì phải được xử lý bằng restore horizon hoặc deletion ledger riêng. Cách tính chính xác phụ thuộc semantics của snapshot, replication và backup; không lấy giá trị chưa được xác minh hoặc bỏ qua consumer đang offline nhưng vẫn có quyền restore.

Với hệ thống không có một sequence chung, dùng generation/epoch riêng và xác định quan hệ thứ tự tương ứng. Không so sánh sequence từ hai partition độc lập nếu chúng không cùng một miền thứ tự.

### 4.3. Retention theo thời gian và retention theo watermark

Retention theo thời gian có thể quy định tombstone phải tồn tại ít nhất 30 ngày. Nhưng nếu một reader pin snapshot 45 ngày, hết 30 ngày vẫn chưa an toàn để xóa phiên bản cũ. Ngược lại, nếu mọi reader và replica đã vượt watermark, policy vẫn có thể yêu cầu giữ tombstone thêm thời gian cho backup hoặc audit.

Thực tế thường kết hợp:

- Thời hạn tối thiểu: không cleanup trước thời điểm policy cho phép.
- Watermark: mọi consumer liên quan đã vượt qua phiên bản cũ.
- Legal/operational hold: không cleanup khi có hold.
- Backup horizon: restore point còn hiệu lực vẫn có thể cần tombstone hoặc deletion metadata.

## 5. Reader pin, lease và epoch

Cleanup không thể xóa file chỉ vì manifest hiện tại đã trỏ sang generation mới. Reader cũ có thể vẫn đang đọc file cũ.

### 5.1. Pin generation

Khi mở storage, reader đọc manifest một lần và pin generation được tham chiếu. Trong toàn bộ lifetime, reader chỉ dùng file của generation đó. Khi kết thúc, reader nhả pin.

~~~text
Reader A ---- pin generation 10 ---------------- release
Writer    -------- publish generation 11 ----------------
Reader B                    pin generation 11 ---- release
Cleanup                         chờ A release
                                 rồi mới xóa gen 10
~~~

Nếu reader A đang chạy trên generation 10, nó tiếp tục nhìn thấy read view nhất quán của generation 10. Reader B mở sau publish sẽ dùng generation 11. Cleanup đợi A kết thúc trước khi xóa các file chỉ thuộc generation 10.

### 5.2. Reference count trong một JVM

Reference count trong process đơn giản nhưng chỉ đủ khi mọi reader ở cùng JVM và process crash tự giải phóng toàn bộ reader. Nếu có nhiều process, mỗi process phải đăng ký pin theo một cơ chế liên tiến trình.

Không lưu reference count trong một biến Java rồi dùng nó để quyết định xóa file toàn hệ thống.

### 5.3. Lease có heartbeat

Lease cho biết một process đang sử dụng generation đến thời điểm hết hạn. Process gia hạn lease định kỳ. Cleanup chỉ xem lease hết hạn là stale khi có quy tắc xử lý process chết, clock skew và pause dài.

Lease có thể gặp các trường hợp:

- Process tạm dừng lâu do GC hoặc máy sleep rồi tiếp tục sau expiry.
- Heartbeat bị trễ do disk/network congestion.
- Hai process có đồng hồ lệch nhau.
- Lease file được cập nhật không atomic.

Để tránh cleanup xóa file trong khi process cũ tiếp tục chạy, cần fencing token/epoch. Khi lease hết hạn và generation bị thu hồi, process cũ phải bị ngăn truy cập hoặc phải xác minh token trước mọi thao tác có tác động.

### 5.4. Epoch-based reclamation

Mỗi reader đăng ký epoch/generation đang dùng. Cleanup công bố một epoch mới và chờ mọi reader thuộc epoch cũ rời khỏi vùng đọc. Khi không còn reader cũ, file chỉ thuộc epoch đó có thể thu hồi.

Epoch phù hợp khi hệ thống cần nhiều reader và muốn tránh reference count trên từng record. Nhưng phải có cách nhận biết process chết và loại registration stale an toàn.

### 5.5. Memory mapping kéo dài lifetime

Một MappedByteBuffer có thể tiếp tục tham chiếu vùng mapping sau khi FileChannel đã đóng. Vì vậy, đóng channel không chứng minh mapping đã unmap. Với mapping truyền thống, cleanup cần tính đến lifetime của buffer/JVM và hành vi filesystem; trên Windows, file còn được map có thể không xóa hoặc thay thế được.

Nếu cần lifetime xác định trên JDK hỗ trợ Foreign Function & Memory API, MemorySegment gắn với Arena có thể giúp đóng mapping theo scope. Dù vậy, reader lease/generation protocol vẫn cần thiết để không thu hồi file mà process khác còn dùng.

## 6. Xóa record và xóa file là hai mức khác nhau

Một record đã tombstoned có thể nằm trong segment chung với hàng nghìn record khác. Không thể gọi Files.deleteIfExists cho một record bên trong file. Cần tạo segment mới chỉ chứa record còn sống, publish manifest mới rồi xóa segment cũ.

### 6.1. Record-level reclamation

Với file append-only:

1. Đọc segment và các delta liên quan.
2. Bỏ record đã tombstoned nếu đã vượt safe watermark.
3. Giữ record LIVE mới nhất và các historical version còn cần.
4. Ghi output segment mới.
5. Xây index tương ứng.
6. Verify checksum, key range, sequence và record count.
7. Publish manifest mới.
8. Chờ reader cũ rời generation.
9. Xóa segment cũ.

Đây là compaction có lọc. Xóa logic không trực tiếp giải phóng byte; nó tạo điều kiện để compaction loại byte cũ an toàn.

### 6.2. File-level reclamation

File có thể xóa khi:

- Không còn manifest hiện hành tham chiếu.
- Không có manifest/restore workflow còn hiệu lực cần file đó.
- Không có reader lease hoặc mapping còn sử dụng.
- Không có compaction/backup job đang đọc file.
- Retention và legal hold cho phép.
- Cleanup đã ghi nhận quyết định và có thể recovery sau crash.

Không dùng tên file hoặc tuổi file làm bằng chứng duy nhất. Một file cũ có thể vẫn là thành phần duy nhất của backup hợp lệ.

### 6.3. Directory-level cleanup

Thư mục generation cũ chỉ nên xóa sau khi tất cả file con đã được xác định là không còn tham chiếu. Dùng manifest/catalog để xác định nội dung; không quét rồi xóa mọi thư mục có tên chứa chữ old, temp hoặc backup.

Các file tạm không được tham chiếu có thể là orphan do crash, nhưng cần phân biệt:

- File tạm chưa hoàn tất.
- Output hoàn chỉnh nhưng chưa publish.
- File đã publish nhưng pointer cũ chưa cleanup.
- File được một backup catalog hoặc restore point tham chiếu.

Cleanup orphan phải kiểm tra cả manifest và journal/commit marker trước khi xóa.

## 7. Quy trình cleanup hai pha

Một cleanup worker có thể dùng hai pha: đánh dấu candidate rồi mới thu hồi.

### Pha 1: Mark candidate

1. Chọn generation/segment không còn được manifest hiện hành tham chiếu.
2. Kiểm tra retention, backup, replica và legal hold.
3. Kiểm tra reader lease/epoch.
4. Ghi cleanup intent gồm candidate ID, generation, file list và policy version.
5. Commit intent để cleanup có thể tiếp tục sau restart.

### Pha 2: Reclaim

1. Xác minh intent vẫn hợp lệ và candidate chưa được pin lại.
2. Kiểm tra lại manifest/current generation trước khi xóa.
3. Xóa file theo danh sách đã ghi trong intent.
4. Ghi kết quả từng file hoặc checkpoint để retry idempotent.
5. Xác minh file không còn tồn tại theo quy tắc filesystem.
6. Đánh dấu intent hoàn tất và cập nhật space accounting.

~~~text
Candidate discovered
        |
        v
Retention / backup / lease checks
        |
        +---- chưa an toàn ----> Defer + retry later
        |
        v
Commit cleanup intent
        |
        v
Revalidate generation and references
        |
        v
Delete candidate files
        |
        v
Verify + mark reclaimed
~~~

Tách intent và delete giúp cleanup có thể chạy lại. Nếu process crash sau khi xóa một nửa danh sách, lần chạy sau kiểm tra từng file: file đã mất được coi là hoàn tất; file còn tồn tại được thử xóa lại nếu intent vẫn hợp lệ.

### 7.1. Intent không được vượt qua commit point

Cleanup intent không thay đổi read view. Chỉ khi manifest/generation commit đã loại file khỏi nguồn hiện hành và mọi điều kiện retention/reader đều thỏa, intent mới được phép xóa. Nếu intent được ghi trước khi manifest chuyển generation, recovery có thể nhầm file vẫn đang được dùng.

### 7.2. Revalidation ngay trước khi xóa

Giữa lúc mark candidate và lúc reclaim, trạng thái có thể đổi: một restore job được khởi động, reader mới pin generation cũ hoặc retention hold được đặt. Do đó cần revalidate trước mỗi batch delete hoặc dùng một lock/epoch protocol giữ hiệu lực trong suốt cleanup.

Nếu file được tham chiếu lại bởi manifest mới, hủy intent hoặc chuyển candidate về trạng thái retained. Không cố xóa theo danh sách cũ bất chấp reference mới.

## 8. Java: ghi tombstone và công bố delete

Ví dụ sau minh họa API storage ở mức khái niệm. Journal tự chịu trách nhiệm encode frame, checksum, sequence và commit marker. Hàm appendAndForce trả về chỉ sau khi transaction xóa đã commit bền vững theo durability contract.

~~~java
import java.io.IOException;

final class DeleteCommand {
    final String key;
    final long expectedVersion;
    final String transactionId;

    DeleteCommand(String key, long expectedVersion,
                  String transactionId) {
        this.key = key;
        this.expectedVersion = expectedVersion;
        this.transactionId = transactionId;
    }
}

final class Tombstone {
    final String key;
    final long deleteSequence;
    final String transactionId;
    final long deletedAtEpochMillis;

    Tombstone(String key, long deleteSequence,
              String transactionId, long deletedAtEpochMillis) {
        this.key = key;
        this.deleteSequence = deleteSequence;
        this.transactionId = transactionId;
        this.deletedAtEpochMillis = deletedAtEpochMillis;
    }
}

interface DeleteStore {
    long currentVersion(String key) throws IOException;
    Tombstone committedTombstone(String transactionId) throws IOException;
    long nextSequence() throws IOException;
    void appendAndForce(Tombstone tombstone) throws IOException;
    void publishDeleteToReadView(Tombstone tombstone) throws IOException;
}

static Tombstone delete(DeleteStore store, DeleteCommand command)
        throws IOException {
    Tombstone previous = store.committedTombstone(command.transactionId);
    if (previous != null) {
        return previous;
    }

    long current = store.currentVersion(command.key);
    if (current != command.expectedVersion) {
        throw new IOException("Version conflict");
    }

    long sequence = store.nextSequence();
    Tombstone tombstone = new Tombstone(
            command.key,
            sequence,
            command.transactionId,
            System.currentTimeMillis());

    store.appendAndForce(tombstone);
    store.publishDeleteToReadView(tombstone);
    return tombstone;
}
~~~

Đây là ví dụ phác thảo interface, không phải implementation transaction hoàn chỉnh. Việc cấp sequence, kiểm tra expectedVersion và append tombstone phải nằm trong cùng critical section/transaction protocol để không có writer khác cập nhật record giữa bước kiểm tra và commit. committedTombstone trả lại tombstone đã commit cho transaction ID cũ, giúp retry trả cùng kết quả mà không tạo sequence mới.

Nếu publishDeleteToReadView là thao tác cập nhật cache/index dẫn xuất và process crash sau appendAndForce, recovery phải dựng lại read view từ journal trước khi phục vụ request. Không được báo xóa thất bại rồi cho phép một retry tạo transaction mới không idempotent.

## 9. Java: kiểm tra và xóa file dưới storage root

Cleanup thường lấy đường dẫn tương đối từ manifest. Không ghép một chuỗi tùy ý từ request người dùng vào đường dẫn file. Hãy chuẩn hóa path, từ chối path tuyệt đối và traversal, kiểm tra parent thực tế nằm dưới storage root, rồi xóa đúng file candidate.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static Path resolveCandidate(Path storageRoot, String relativeName)
        throws IOException {
    Path root = storageRoot.toRealPath();
    Path relative = Path.of(relativeName);

    if (relative.isAbsolute()) {
        throw new IOException("Absolute cleanup path is forbidden");
    }

    Path candidate = root.resolve(relative).normalize();
    if (!candidate.startsWith(root) || candidate.equals(root)) {
        throw new IOException("Cleanup path escapes storage root");
    }

    Path parent = candidate.getParent();
    if (parent == null) {
        throw new IOException("Candidate has no parent");
    }

    Path realParent = parent.toRealPath();
    if (!realParent.startsWith(root)) {
        throw new IOException("Candidate parent escapes storage root");
    }

    return candidate;
}

static boolean deleteCandidate(Path storageRoot, String relativeName)
        throws IOException {
    Path candidate = resolveCandidate(storageRoot, relativeName);

    // Không đi theo symlink: nếu candidate là symlink, xóa chính link đó.
    if (Files.isSymbolicLink(candidate)) {
        return Files.deleteIfExists(candidate);
    }

    if (Files.isDirectory(candidate, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Directory requires a separate cleanup policy");
    }

    return Files.deleteIfExists(candidate);
}
~~~

Ví dụ này cần được gọi trong một cleanup protocol đã kiểm tra manifest/lease. Kiểm tra path không chứng minh file có thể xóa về mặt lifecycle. Trong môi trường có process khác có thể thay đổi thư mục đồng thời, cần khóa/permission phù hợp để tránh TOCTOU giữa kiểm tra parent và delete. Storage root nên được bảo vệ để chỉ thành phần storage được phép tạo hoặc thay thế entry.

### 9.1. Symlink và path traversal

Không dùng đường dẫn do client cung cấp trực tiếp cho Files.delete. Một giá trị như ../../important-file có thể thoát khỏi storage root. Symlink bên trong storage root cũng có thể trỏ ra ngoài. Chỉ normalize rồi startsWith là chưa đủ nếu thư mục cha có thể bị thay bằng symlink giữa lúc kiểm tra và lúc xóa.

Các biện pháp:

- Manifest lưu relative path do storage tự sinh.
- Từ chối absolute path và thành phần traversal.
- Kiểm tra real path của parent.
- Không follow symbolic link khi dọn cây thư mục.
- Giới hạn quyền ghi vào storage root.
- Dùng SecureDirectoryStream nếu provider hỗ trợ và cần thao tác tương đối an toàn trước race thay đổi directory entry.
- Revalidate candidate và generation dưới cùng lock/lease protocol.

### 9.2. Xóa thư mục đệ quy

Khi cần xóa generation directory, dùng walkFileTree mặc định không follow symbolic links. Xóa file/symlink ở visitFile và xóa directory sau khi đã xử lý hết con. Nếu gặp lỗi ở một file, ghi lại lỗi và giữ cleanup intent để retry; không đánh dấu cả generation đã reclaimed khi vẫn còn file.

Không dùng recursive delete trên một path chưa được xác minh từ storage root hoặc trên directory có thể bị process khác thay đổi.

## 10. File bị xóa chưa chắc byte đã biến mất ngay

Lệnh xóa file thường loại directory entry. Cách filesystem xử lý file đang mở khác nhau:

- Trên Unix-like systems, unlink có thể thành công khi file còn open; byte được giữ đến khi mọi file descriptor/mapping liên quan đóng.
- Trên Windows, thao tác xóa/replace có thể thất bại nếu handle hoặc mapping đang mở mà sharing mode không cho phép.
- Với memory mapping, vùng mapping có thể tồn tại sau khi channel đóng.
- Filesystem snapshot, copy-on-write, backup hoặc volume snapshot có thể còn giữ block cũ.

Do đó, Files.deleteIfExists trả true chỉ xác nhận directory entry đã được xóa theo provider; nó không chứng minh mọi bản sao vật lý đã bị ghi đè hoặc block đã bị xóa khỏi mọi snapshot.

### 10.1. Không truncate file đang được reader dùng

Truncate file để giải phóng chỗ có thể khiến reader hiện tại đọc thiếu dữ liệu hoặc mapping chạm vùng vượt EOF. Dùng generation bất biến: publish generation mới, đợi reader cũ release rồi xóa file cũ.

### 10.2. Delete failure cần retry có kiểm soát

Lỗi AccessDenied, sharing violation hoặc file đang được dùng có thể là lỗi tạm thời. Cleanup worker nên:

- Ghi trạng thái pending/retry và nguyên nhân.
- Retry với backoff có giới hạn.
- Không spin liên tục.
- Phân biệt lỗi permission/path invalid với lỗi transient.
- Báo metric tuổi candidate và số lần retry.
- Không đánh dấu RECLAIMED trước khi xác minh file không còn tồn tại.

Nếu file đã bị xóa bởi lần chạy trước nhưng cleanup worker crash trước khi cập nhật metadata, lần chạy sau deleteIfExists trả false có thể được coi là đã hoàn tất sau khi xác minh candidate không còn được tham chiếu.

## 11. Retention, backup, replica và legal hold

Xóa logic khỏi ứng dụng online không tự động có nghĩa xóa ngay khỏi mọi backup. Cần tách các chính sách:

| Phạm vi | Câu hỏi cần trả lời |
|---|---|
| Online read view | Từ commit nào record không còn được truy vấn? |
| Snapshot/journal | Khi nào phiên bản cũ được compaction loại bỏ? |
| Replica | Replica nào đã nhận tombstone hoặc vượt delete watermark? |
| Backup | Backup còn hạn có thể restore record cũ không? |
| Export/cache | Có bản sao ở file export, cache hoặc staging không? |
| Audit | Có cần giữ metadata về sự kiện xóa mà không giữ payload không? |
| Legal hold | Có yêu cầu tạm dừng thu hồi vật lý không? |

### 11.1. Backup có thể hồi sinh dữ liệu đã xóa

Giả sử backup được tạo trước khi tombstone commit. Nếu restore backup đó mà không replay deletion metadata hoặc journal sau backup, record đã xóa có thể xuất hiện lại.

Quy trình restore cần một trong các cách:

- Restore backup rồi replay journal/tombstone đến một watermark phù hợp.
- Restore catalog chứa deletion ledger độc lập.
- Áp dụng deletion manifest sau khi kiểm tra generation và sequence.
- Không cho backup cũ trở thành current nếu thiếu deletion history bắt buộc.

Không xóa tombstone online chỉ vì snapshot mới đã compact nếu backup retention vẫn có thể restore một snapshot cũ không biết về delete.

### 11.2. Deletion ledger

Trong một số hệ thống, giữ metadata xóa lâu hơn payload có ích. Deletion ledger có thể chứa key hash/identifier theo policy, delete sequence và transaction ID. Nó giúp ngăn restore/import làm sống lại dữ liệu đã xóa.

Ledger cũng là dữ liệu nhạy cảm: identifier có thể vẫn là dữ liệu cá nhân. Chỉ giữ trường tối thiểu, giới hạn truy cập và retention riêng. Không mặc định rằng giữ hash luôn vô danh; hash có thể dò ngược nếu miền ID nhỏ.

### 11.3. Legal hold và retention policy

Cleanup phải kiểm tra hold trước khi đánh dấu RECLAIMABLE. Hold có thể áp dụng cho entity, file generation hoặc khoảng thời gian. Khi hold được đặt, cleanup đang chờ phải revalidate và dừng trước khi xóa.

Nếu yêu cầu xóa và legal hold xung đột, policy nghiệp vụ/pháp lý cần quyết định rõ trạng thái; code cleanup không tự suy luận. Ghi audit metadata về việc trì hoãn cleanup mà không sao chép payload không cần thiết.

## 12. Secure deletion và giới hạn của filesystem

Xóa directory entry không tương đương xóa an toàn nội dung trên thiết bị. Ghi đè file nhiều lần không bảo đảm xóa được dữ liệu cũ trên SSD, filesystem copy-on-write, thin provisioning, snapshot hoặc backup.

Các lý do:

- SSD có wear leveling và flash translation layer; logical overwrite có thể ghi sang block vật lý khác.
- Filesystem có thể giữ bản cũ trong journal, snapshot hoặc copy-on-write extent.
- Backup/replica có retention độc lập.
- File có thể đã được copy sang temp, export hoặc crash dump.
- Block đã giải phóng có thể còn dữ liệu cho đến khi được tái sử dụng/trim.

Nếu yêu cầu là xóa an toàn nội dung, cần xác định threat model và chính sách lưu trữ ngay từ thiết kế. Một chiến lược có thể là mã hóa dữ liệu bằng data encryption key riêng cho từng tenant/object/group, sau đó hủy key theo quy trình crypto-erasure đã được kiểm chứng. Cách này chỉ hiệu quả nếu mọi bản sao ciphertext đều dùng key đó và không còn bản sao key ở backup, log, cache hoặc key escrow. Hủy key không xóa metadata/identifier còn lưu ở nơi khác.

Không tuyên bố secure erase chỉ vì Files.deleteIfExists hoặc ghi đè bằng zero đã thành công. Hãy phân biệt:

- Logical deletion: record không còn xuất hiện trong ứng dụng.
- Online physical reclamation: file/segment online không còn được storage quản lý.
- Cryptographic erasure: key cần để giải mã ciphertext đã bị hủy theo policy.
- Media sanitization: xử lý thiết bị theo quy trình của nhà cung cấp/chuẩn tổ chức.

## 13. Recovery khi delete hoặc cleanup bị crash

Mỗi giai đoạn cần có kết quả recovery xác định:

| Điểm crash | Trạng thái có thể còn lại | Cách recovery |
|---|---|---|
| Trước khi ghi tombstone | Record vẫn LIVE. | Caller có thể retry request. |
| Sau ghi tombstone, trước commit marker | Transaction chưa chắc đã commit. | Journal scanner bỏ transaction dở dang theo framing/commit protocol. |
| Sau commit, trước cache invalidation | Tombstone đã là nguồn sự thật. | Startup/refresh dựng read view và invalidate cache theo sequence. |
| Sau mark candidate, trước delete | Intent còn pending. | Revalidate retention/lease rồi tiếp tục hoặc hủy intent. |
| Đang xóa nhiều file | Một phần file đã mất. | Retry idempotent từng file; giữ intent cho phần còn lại. |
| Sau delete, trước ghi RECLAIMED | File có thể đã mất nhưng metadata chưa cập nhật. | Kiểm tra reference và tồn tại; hoàn tất trạng thái. |
| Sau publish generation mới, trước cleanup old | Cả generation mới và cũ còn trên đĩa. | Dùng manifest mới; cleanup old sau reader grace period. |
| Cleanup khi restore/hold vừa xuất hiện | Candidate có thể không còn đủ điều kiện. | Revalidate; dừng xóa và chuyển về retained nếu cần. |

### 13.1. Startup recovery

Khi khởi động:

1. Đọc manifest hiện hành và xác minh checksum/generation.
2. Replay journal đến committed watermark.
3. Khôi phục tombstone và deletion ledger.
4. Đọc cleanup intents chưa hoàn tất.
5. Kiểm tra file nào được manifest/backup/reader lease tham chiếu.
6. Đánh dấu orphan hoặc candidate để xử lý sau khi storage sẵn sàng.

Không chạy cleanup đệ quy trên toàn storage root trước khi xác định current manifest và recovery state. Một file không được manifest hiện tại tham chiếu có thể vẫn thuộc backup/restore point.

### 13.2. Cleanup phải idempotent

Mỗi bước cần có thể chạy lại:

- Ghi intent với ID ổn định.
- Xóa file bằng thao tác idempotent.
- Ghi checkpoint theo file hoặc batch.
- Kiểm tra lại reference trước khi tiếp tục.
- Chỉ chuyển sang RECLAIMED khi toàn bộ điều kiện hoàn tất.

Nếu retry có thể xóa nhầm file mới được tạo lại cùng tên, tên file phải chứa generation/unique ID và manifest phải tham chiếu đúng identity, không chỉ dựa vào path.

## 14. Java: cleanup worker với intent và retry

Ví dụ sau minh họa cách xử lý từng candidate. Repository chịu trách nhiệm lưu intent bền vững và kiểm tra reference/retention/lease. Hàm delete chỉ được gọi sau khi repository xác nhận candidate vẫn an toàn.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

enum CleanupState {
    PENDING,
    RECLAIMING,
    RECLAIMED,
    DEFERRED
}

final class CleanupCandidate {
    final String id;
    final List<String> relativeFiles;

    CleanupCandidate(String id, List<String> relativeFiles) {
        this.id = id;
        this.relativeFiles = List.copyOf(relativeFiles);
    }
}

interface CleanupRepository {
    boolean stillSafeToReclaim(String candidateId) throws IOException;
    void markReclaiming(String candidateId) throws IOException;
    void markFileDeleted(String candidateId, String relativeFile)
            throws IOException;
    void markReclaimed(String candidateId) throws IOException;
    void defer(String candidateId, String reason) throws IOException;
}

static void reclaim(CleanupCandidate candidate,
                    Path storageRoot,
                    CleanupRepository repository) throws IOException {
    if (!repository.stillSafeToReclaim(candidate.id)) {
        repository.defer(candidate.id, "Retention or reader reference remains");
        return;
    }

    repository.markReclaiming(candidate.id);

    for (String relativeFile : candidate.relativeFiles) {
        // Recheck ngay trước mỗi delete vì trạng thái reference có thể đổi.
        if (!repository.stillSafeToReclaim(candidate.id)) {
            repository.defer(candidate.id, "Candidate became referenced");
            return;
        }

        Path file = resolveCandidate(storageRoot, relativeFile);
        Files.deleteIfExists(file);
        repository.markFileDeleted(candidate.id, relativeFile);
    }

    repository.markReclaimed(candidate.id);
}
~~~

Ví dụ giả định candidate chứa file immutable có identity riêng và repository bảo đảm một cleanup lock/epoch ngăn reference mới xuất hiện sau lần revalidation. Nếu không có barrier đó, kiểm tra rồi xóa vẫn có race. Một protocol tốt sẽ khóa generation hoặc đánh dấu retiring để reader mới không thể pin candidate trong khi cleanup đang chạy.

Nếu một lần delete ném IOException, không chuyển candidate sang RECLAIMED. Ghi lỗi và để worker retry theo backoff. Với hệ thống nhiều process, intent/state transition cần được commit liên tiến trình bằng lock hoặc compare-and-set generation.

## 15. Kiểm thử delete lifecycle

Kiểm thử không chỉ xác minh API trả not found. Cần chứng minh byte cũ được giữ đủ lâu, không bị hồi sinh và cuối cùng có thể thu hồi.

| Tình huống | Kết quả cần xác minh |
|---|---|
| Delete transaction commit | Read view mới không trả record. |
| Delete bị crash trước commit | Record vẫn LIVE sau recovery. |
| Delete bị crash sau commit | Record vẫn deleted sau recovery. |
| Gửi lại cùng idempotency key | Không tạo delete side effect thứ hai. |
| Delete rồi recreate cùng key | Bản mới không bị tombstone cũ che. |
| Base có record cũ, delta có tombstone | Lookup trả deleted. |
| Reader pin generation cũ | Cleanup đợi reader release. |
| Reader lease hết hạn khi process pause | Fencing ngăn process cũ tiếp tục dùng file đã reclaim. |
| Snapshot/MVCC reader cũ còn hoạt động | Historical version vẫn được giữ. |
| Replica chưa nhận tombstone | Cleanup giữ deletion metadata cần thiết. |
| Backup cũ được restore | Record đã xóa không tự xuất hiện lại. |
| Legal hold được đặt trước reclaim | Candidate chuyển về deferred/retained. |
| Crash giữa nhiều file delete | Retry hoàn tất phần còn lại. |
| File đang open hoặc mapped | Xử lý đúng platform-specific delete failure/lifetime. |
| Candidate là symlink/path traversal | Cleanup từ chối hoặc chỉ xóa symlink an toàn theo policy. |
| Orphan file không thuộc manifest | Chỉ dọn sau khi kiểm tra backup/restore references. |

### 15.1. Fault injection

Chèn điểm crash giả lập:

- Sau append tombstone.
- Sau commit marker.
- Sau force.
- Sau manifest switch.
- Sau cleanup intent.
- Sau khi xóa file đầu tiên trong batch.
- Sau delete cuối cùng nhưng trước mark RECLAIMED.

Sau mỗi lần restart, kiểm tra read view, manifest, file references và cleanup state. Test phải xác minh không mất dữ liệu LIVE và không hồi sinh record đã xóa.

### 15.2. Kiểm thử trên filesystem triển khai

Hành vi unlink file đang mở, rename, directory durability và memory mapping khác nhau theo OS/filesystem. Chạy integration test trên môi trường gần production, đặc biệt nếu ứng dụng chạy trên Windows, network filesystem hoặc volume có snapshot.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Xóa file ngay khi nhận request | Reader/recovery có thể mất source. | Commit tombstone trước, cleanup sau. |
| Tombstone chỉ tồn tại trong cache | Restart có thể làm record sống lại. | Ghi tombstone vào nguồn sự thật bền vững. |
| Lookup dừng ở base record đầu tiên | Bỏ qua tombstone mới hơn. | Resolve version mới nhất trên mọi nguồn. |
| Xóa tombstone khi vừa compact một run | Record cũ trong run khác có thể sống lại. | Dùng safe watermark và retention horizon. |
| Chỉ dùng TTL để quyết định cleanup | Reader/backup lâu hơn TTL có thể cần dữ liệu. | Kết hợp thời hạn, watermark, lease và hold. |
| Đếm reader trong một JVM | Process khác vẫn đang dùng file. | Lease/epoch liên tiến trình. |
| Đóng FileChannel rồi xóa ngay | Mapping vẫn có thể sống. | Quản lý mapping lifetime và generation pin. |
| Xóa file không được current manifest tham chiếu | Có thể phá backup/restore point. | Kiểm tra mọi catalog/retention reference. |
| Cleanup intent không lưu bền vững | Crash làm trạng thái xóa không thể tiếp tục. | Commit intent và checkpoint idempotent. |
| Dùng path từ người dùng để delete | Path traversal hoặc symlink escape. | Manifest-relative path và kiểm tra storage root. |
| Ghi đè zero rồi tuyên bố secure erase | SSD/COW/backup vẫn có bản sao. | Phân biệt logical delete, reclaim và sanitization. |

## 17. Checklist đánh dấu xóa logic trước thu hồi vật lý

- [ ] Xóa logic và thu hồi vật lý có hai trạng thái/thời điểm riêng.
- [ ] Tombstone được ghi vào nguồn sự thật và commit theo durability contract.
- [ ] Delete có transaction ID/idempotency key và conflict version.
- [ ] Recreate cùng key dùng generation/version mới hơn tombstone.
- [ ] Mọi read path, index và cache đều tôn trọng delete sequence.
- [ ] Có safe watermark cho reader, snapshot, replica và backup.
- [ ] Retention policy, legal hold và audit được kiểm tra trước reclaim.
- [ ] Reader pin generation; cleanup không xóa file đang được sử dụng.
- [ ] Lease có heartbeat và fencing/epoch chống process cũ sống lại.
- [ ] Compaction loại record cũ nhưng giữ historical version còn cần.
- [ ] Manifest mới được verify và commit trước khi xóa source generation.
- [ ] Cleanup intent bền vững và retry idempotent sau crash.
- [ ] Revalidate reference ngay trước khi xóa từng batch/file.
- [ ] Path lấy từ manifest, không nhận tùy ý từ client.
- [ ] Symlink, traversal và TOCTOU được kiểm soát.
- [ ] Delete failure có backoff, metric và trạng thái pending.
- [ ] Backup/restore không làm sống lại dữ liệu đã xóa.
- [ ] Không tuyên bố Files.deleteIfExists là secure erase.
- [ ] Có fault injection và integration test trên filesystem triển khai.

## Kết luận

Đánh dấu xóa logic trước khi thu hồi vật lý giúp ứng dụng công bố trạng thái deleted tại một commit point rõ ràng, trong khi vẫn giữ các byte cũ cho reader, snapshot, replica và backup còn cần chúng. Tombstone phải là dữ liệu bền vững, có sequence/version và được mọi read path ưu tiên hơn phiên bản cũ. Cleanup chỉ được loại tombstone hoặc file khi retention, watermark, reader lease/epoch, backup và legal hold đều cho phép.

Với file persistence, thu hồi record thường cần compaction tạo generation mới; thu hồi file cần manifest commit, chờ reader cũ rời generation rồi mới unlink. Cleanup intent phải bền vững, idempotent và có thể tiếp tục sau crash. Cuối cùng, xóa directory entry không chứng minh byte đã biến mất khỏi mapping, snapshot, backup hoặc thiết bị. Hãy tách rõ logical deletion, online physical reclamation và secure erasure để thiết kế đúng vòng đời dữ liệu.
