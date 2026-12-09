# Đối soát bất biến và chỉ mục trước khi mở lại quyền ghi

Sau một sự cố, việc phát lại journal hoặc chọn lại generation mới chỉ khôi phục cấu trúc lưu trữ đến một trạng thái có thể đọc. Trước khi cho phép ứng dụng ghi tiếp, cần chứng minh trạng thái đó thỏa các bất biến nghiệp vụ và các chỉ mục dẫn xuất phản ánh đúng dữ liệu nguồn. Một record có checksum hợp lệ vẫn có thể vi phạm quan hệ tham chiếu; một index có cấu trúc đúng vẫn có thể trỏ đến record đã bị xóa hoặc bỏ sót record vừa commit.

Quá trình này gọi là **đối soát (reconciliation)**. Nó so sánh trạng thái đã phục hồi với các quy tắc mà kho dữ liệu phải luôn giữ. Chỉ khi các kiểm tra bắt buộc đạt, index được xác minh hoặc dựng lại, generation được công bố và quyền ghi được mở theo một cổng kiểm soát rõ ràng, hệ thống mới được tiếp tục nhận cập nhật.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE, tập trung vào lưu trữ bền vững bằng Java Path, Files, định dạng bản ghi, tổ chức thư mục, ghi nguyên tử, khóa liên tiến trình, kiểm soát toàn vẹn, khôi phục sự cố, backup và kiểm thử. Các ví dụ dùng Java 11 trở lên; codec, schema validator và index implementation là thành phần do ứng dụng cung cấp.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vì sao replay journal thành công chưa đủ để mở lại quyền ghi.
- Phân biệt bất biến dữ liệu nguồn với tính nhất quán của index dẫn xuất.
- Xây dựng bộ kiểm tra structural, referential, uniqueness và sequence invariants.
- Đối soát hai chiều giữa record nguồn và các index.
- Phát hiện index thiếu entry, entry mồ côi, duplicate và offset sai.
- Dựng lại index từ một snapshot nhất quán và gắn nó với source generation.
- Thiết kế write gate với các trạng thái RECOVERING, READ_ONLY, READY và OPEN.
- Ngăn writer cũ hoặc recovery process khác ghi đồng thời bằng lock và fencing.
- Chỉ mở ghi sau khi có bằng chứng validation và publication bền vững.
- Kiểm thử crash recovery, rebuild index và chuyển trạng thái mở ghi.

## 1. Vì sao phải đối soát trước khi mở ghi?

Giả sử ứng dụng lưu đơn hàng trong các record file và có hai index: một index theo mã khách hàng, một index theo trạng thái đơn hàng.

~~~text
orders/
  generations/
    g-000120/
      records/
      indexes/
        by-customer.idx
        by-status.idx
      manifest.json
  CURRENT
  journal/
  locks/
    store.guard
~~~

Sau crash, recovery có thể đã:

- Đọc journal và xác định transaction nào đã commit.
- Bỏ record journal cuối bị cắt.
- Phát lại các transaction có quyết định COMMIT.
- Chọn generation đã được công bố.
- Xác minh checksum của các tệp.

Những bước đó chứng minh dữ liệu có thể được đọc theo format. Chúng chưa chứng minh mọi bất biến nghiệp vụ đều đúng. Ví dụ:

- Một order có customerId không tồn tại.
- Hai record đang hoạt động có cùng orderId.
- Index theo customer còn entry của order đã bị xóa.
- Index bỏ sót order mới được replay.
- Watermark index thấp hơn sequence cuối của journal.
- Sequence counter bị lùi và có thể cấp lại ID đã dùng.
- Manifest trỏ đến index của generation trước.

Nếu mở ghi ngay, các cập nhật mới có thể dựa trên trạng thái sai và làm việc phục hồi về sau khó hơn. Đối soát tạo một cổng xác minh sau recovery và trước khi writer được phép thay đổi dữ liệu.

## 2. Phân biệt ba lớp trạng thái

Không nên gộp recovery, reconciliation và write admission thành một bước.

| Lớp | Câu hỏi cần trả lời | Ví dụ kết quả |
|---|---|---|
| Recovery | Các transaction đã commit/abort được áp dụng đến đâu? | Journal replay hoàn tất, CURRENT trỏ generation hợp lệ. |
| Reconciliation | Dữ liệu nguồn và cấu trúc dẫn xuất có thỏa bất biến không? | Không có duplicate ID, tham chiếu thiếu; index khớp source generation. |
| Write admission | Có đủ điều kiện để cho writer bắt đầu không? | Readiness record hợp lệ, write gate chuyển sang OPEN. |

Recovery sửa trạng thái lưu trữ theo quyết định transaction. Reconciliation kiểm tra kết quả đó theo quy tắc nghiệp vụ. Write admission quyết định ứng dụng có được nhận thay đổi mới hay không.

Một hệ thống có thể ở trạng thái recovery hoàn tất nhưng reconciliation thất bại. Khi đó dữ liệu vẫn có thể được đọc ở chế độ hạn chế, nhưng không nên mở ghi.

## 3. Xác định nguồn có thẩm quyền

Trước khi viết checker, cần xác định dữ liệu nào là nguồn chuẩn cho từng loại thông tin:

- Record hoặc snapshot có thẩm quyền về trạng thái đối tượng.
- Journal có thể là nguồn lịch sử để dựng lại snapshot hoặc kiểm tra thứ tự commit.
- Tombstone có thể là nguồn chuẩn về việc xóa.
- Manifest có thể là commit description cho một generation.
- Index thường là dữ liệu dẫn xuất để tìm kiếm nhanh.
- Cache không quyết định trạng thái nghiệp vụ.

Không dùng index để tự sửa dữ liệu nguồn nếu index chỉ là dữ liệu dẫn xuất. Ví dụ, nếu record khách hàng mất nhưng index vẫn có customerId và đường dẫn, index không thể khôi phục toàn bộ nội dung khách hàng. Nếu record nguồn còn nguyên và index bị thiếu entry, có thể rebuild index từ record.

Một số hệ thống dùng journal làm nguồn có thẩm quyền và snapshot chỉ là checkpoint. Khi đó, cần xác định journal sequence nào đã được commit, snapshot nào đã áp dụng đến sequence nào và cách xử lý tombstone. Không giả định mọi file trong thư mục dữ liệu đều có cùng vai trò.

## 4. Xây dựng danh mục bất biến

Bất biến là điều kiện phải đúng đối với mọi trạng thái đã commit. Nên phân loại để checker có thể báo lỗi cụ thể.

### 4.1 Bất biến cấu trúc

- Manifest parse được và có version được hỗ trợ.
- Mỗi record có magic/header/format version hợp lệ.
- Length và offset không âm, không overflow và nằm trong giới hạn.
- Mỗi ID có định dạng chuẩn.
- Không có path trùng sau khi chuẩn hóa.
- Generation trong header khớp generation của manifest.
- Tệp bắt buộc tồn tại và có đúng loại.

### 4.2 Bất biến định danh và duy nhất

- Mỗi record ID chỉ xuất hiện một lần trong tập dữ liệu đang hoạt động.
- Mỗi khóa nghiệp vụ được yêu cầu unique chỉ ánh xạ đến một đối tượng.
- Sequence number không bị trùng trong cùng journal partition.
- ID đã cấp không được cấp lại sau khi phục hồi từ checkpoint cũ.
- Tombstone không được bị bỏ qua khi dựng lại trạng thái.

### 4.3 Bất biến tham chiếu

- Mọi order đang hoạt động phải tham chiếu đến customer tồn tại.
- Mọi attachment reference phải trỏ đến blob có checksum hợp lệ.
- Mọi index entry phải trỏ đến record tồn tại.
- Mọi record cần tra cứu phải có entry trong index tương ứng.
- Không có entry trỏ đến record đã bị tombstone hoặc đã hết hiệu lực.

### 4.4 Bất biến số lượng và thứ tự

- Record count trong manifest khớp số record hợp lệ trong generation.
- Journal watermark không vượt quá commit sequence đã xác minh.
- Index watermark không thấp hơn mức consistency mà ứng dụng yêu cầu.
- Sequence allocator lớn hơn mọi sequence đã sử dụng.
- Các generation có predecessor/commit relation hợp lệ.

### 4.5 Bất biến nghiệp vụ

Ví dụ:

- Số lượng hàng không âm.
- Trạng thái đơn hàng nằm trong tập trạng thái được phép.
- Một đơn hàng đã thanh toán không được quay về trạng thái chưa thanh toán nếu không có sự kiện hoàn tiền hợp lệ.
- Tổng các dòng chi tiết khớp tổng tiền đã lưu theo quy tắc làm tròn.
- Mỗi tài khoản chỉ có một hồ sơ active cho một định danh duy nhất.

Các bất biến nghiệp vụ phải được định nghĩa cùng owner nghiệp vụ. Không tự suy ra quy tắc chỉ từ tên trường hoặc cấu trúc tệp.

## 5. Lập ma trận bất biến và nguồn kiểm chứng

Một ma trận giúp xác định checker cần đọc thành phần nào và cách xử lý khi sai:

| Bất biến | Nguồn có thẩm quyền | Kiểm tra | Nếu thất bại |
|---|---|---|---|
| Record ID duy nhất | Records/snapshot đã commit | Scan ID và phát hiện duplicate | Không mở ghi; cách ly generation hoặc xử lý conflict. |
| Customer reference tồn tại | Customer records | Join/lookup theo customerId | Phục hồi source hoặc sửa bằng nghiệp vụ có kiểm toán. |
| Index bao phủ mọi record active | Records + index | Đối chiếu hai chiều | Rebuild index từ source. |
| Không có index entry cho record đã xóa | Tombstone + records | So sánh ID và trạng thái | Rebuild index, kiểm tra tombstone retention. |
| Index watermark khớp source | Journal checkpoint/manifest | So sánh generation và watermark | Catch-up hoặc rebuild index. |
| Allocator sequence không lùi | Journal và metadata allocator | Tính high-water mark | Nâng allocator an toàn trước khi mở ghi. |
| Attachment checksum đúng | Manifest và blob | Hash nội dung | Khôi phục blob từ backup hoặc giữ hệ thống read-only. |
| Tổng tiền hợp lệ | Record order và dòng chi tiết | Tính lại theo quy tắc nghiệp vụ | Không tự sửa; cách ly và điều tra. |

Mỗi bất biến nên có:

- ID ổn định, ví dụ INV-ORDER-UNIQUE.
- Phạm vi áp dụng và generation.
- Nguồn dữ liệu dùng để kiểm chứng.
- Mức độ: blocking hoặc warning.
- Phương pháp kiểm tra và bằng chứng lưu lại.
- Hành động được phép khi thất bại.

Không đánh dấu warning cho một bất biến mà nếu sai sẽ gây mất dữ liệu hoặc ghi đè nhầm. Các điều kiện bảo vệ tính đúng đắn của write path phải là blocking.

## 6. Thứ tự đối soát sau recovery

Một trình tự tổng quát:

1. Đóng write gate và chặn mọi writer mới.
2. Lấy maintenance/recovery lock độc quyền.
3. Xác định journal tail hợp lệ và replay transaction theo protocol.
4. Chọn generation đã commit và xác minh manifest/checksum.
5. Kiểm tra bất biến cấu trúc và định danh của dữ liệu nguồn.
6. Kiểm tra quan hệ tham chiếu và bất biến nghiệp vụ bắt buộc.
7. Đối soát index với snapshot nguồn.
8. Rebuild hoặc catch-up index nếu cần.
9. Force và công bố index generation mới.
10. Chạy lại các kiểm tra phụ thuộc index trên generation đã công bố.
11. Ghi readiness evidence gắn với generation, journal watermark và index versions.
12. Chuyển write gate sang READY rồi OPEN theo protocol.

Thứ tự này tránh trường hợp index được xây dựng từ dữ liệu nguồn còn đang replay hoặc từ một generation chưa được chọn chính thức.

~~~mermaid
flowchart TD
    A[Đóng write gate] --> B[Lấy maintenance lock]
    B --> C[Replay journal và chọn committed generation]
    C --> D[Kiểm tra source invariants]
    D --> E{Source hợp lệ?}
    E -- Không --> X[Giữ read-only hoặc blocked]
    E -- Có --> F[Đối soát index]
    F --> G{Index hợp lệ?}
    G -- Không --> H[Rebuild hoặc catch-up index]
    H --> I[Force và publish index]
    G -- Có --> J[Kiểm tra cuối]
    I --> J
    J --> K{Mọi gate bắt buộc PASS?}
    K -- Không --> X
    K -- Có --> L[Ghi readiness evidence]
    L --> M[READY rồi OPEN]
~~~

Nếu source invariant thất bại, không cố rebuild index để che lỗi nguồn. Index chỉ có thể được sửa sau khi nguồn đã được xác minh.

## 7. Đối soát index theo hai chiều

Giả sử record nguồn chứa:

~~~text
orderId=O-1001
customerId=C-42
status=PAID
generation=120
~~~

Index theo customer ánh xạ customerId sang tập orderId. Kiểm tra hai chiều gồm:

**Từ source sang index**

- Với mỗi order active, index có entry tương ứng không?
- Entry có trỏ đúng customerId không?
- Entry có mang đúng generation hoặc version không?

**Từ index về source**

- Mỗi orderId trong index có record nguồn không?
- Record còn active hay đã tombstone?
- Khóa customer trong index có khớp trường customerId trong record không?
- Entry có trùng hoặc trỏ đến offset ngoài file không?

Chỉ scan từ source sang index sẽ phát hiện entry thiếu nhưng bỏ sót entry mồ côi. Chỉ scan index sang source sẽ phát hiện entry sai nhưng có thể không phát hiện record bị bỏ sót hoàn toàn. Với index quan trọng, cần kiểm tra cả hai hướng.

### Ma trận kết quả

| Source record | Index entry | Kết luận |
|---|---|---|
| Có và active | Có, trỏ đúng | Khớp. |
| Có và active | Không có | Index thiếu entry. |
| Có và active | Có nhưng khóa/offset sai | Index entry sai. |
| Không có hoặc tombstone | Có | Entry mồ côi/stale. |
| Không có | Không có | Không có sai lệch trong cặp này. |
| Có nhiều record cùng khóa unique | Index chọn một record | Source invariant đã vi phạm; không thể sửa bằng rebuild đơn thuần. |

## 8. Index generation và watermark

Mỗi index cần metadata để chứng minh nó đại diện cho dữ liệu nguồn nào:

~~~text
indexFormatVersion=4
sourceGeneration=120
sourceCommitSequence=84510
indexWatermark=84510
recordCount=250000
buildAlgorithmVersion=3
checksum=sha256:...
~~~

Không chỉ so sánh timestamp. Một index mới được copy từ backup có thể có timestamp mới nhưng vẫn thuộc generation cũ.

Các trường quan trọng:

- sourceGeneration: snapshot/generation của source.
- sourceCommitSequence: commit watermark của journal đã được phản ánh.
- indexWatermark: sequence cuối đã được index xử lý.
- indexFormatVersion: phiên bản layout của index.
- buildAlgorithmVersion: phiên bản quy tắc normalize/extract.
- recordCount: số entry hoặc record đã xử lý, theo định nghĩa rõ ràng.
- checksum: xác minh byte của index.

Nếu source generation là 120 nhưng index generation là 119, index không được dùng làm index hiện hành. Có thể catch-up từ journal nếu log đầy đủ và thuật toán replay còn tương thích; nếu không, rebuild từ snapshot generation 120.

Với journal nhiều partition, watermark có thể là vector theo từng partition thay vì một số duy nhất. Chỉ dùng một số tổng hợp khi thứ tự commit toàn cục được định nghĩa rõ.

## 9. Kiểm tra high-water mark trước khi mở ghi

Một lỗi nguy hiểm sau restore là allocator hoặc sequence counter bị lùi. Nếu hệ thống cấp lại ID đã dùng, record mới có thể ghi đè hoặc xung đột với record cũ.

Ví dụ:

- Journal đã commit đến sequence 84510.
- Metadata allocator trong snapshot chỉ ghi nextSequence=84000.
- Recovery chọn snapshot cũ nhưng replay journal không cập nhật allocator.
- Writer mới cấp sequence 84000 và tạo ID trùng.

Trước khi mở ghi:

1. Tính sequence lớn nhất trong journal commit hợp lệ.
2. Tính sequence lớn nhất trong snapshot/records đã xác minh.
3. Đọc allocator metadata.
4. Xác định high-water mark lớn nhất theo quy tắc ID.
5. Cập nhật allocator thành giá trị an toàn lớn hơn mọi giá trị đã dùng.
6. Force metadata allocator trước khi write gate OPEN.

Nếu ID có nhiều partition hoặc namespace, tính high-water mark riêng cho từng namespace. Không so sánh ID dạng chuỗi nếu thứ tự của nó không tương ứng thứ tự cấp phát.

## 10. Tombstone và xóa dữ liệu

Tombstone là dấu hiệu có thẩm quyền rằng một đối tượng đã bị xóa. Khi rebuild index, cần áp dụng tombstone để record cũ không xuất hiện trở lại.

Ví dụ journal:

~~~text
sequence=84501 UPSERT order=O-1001
sequence=84510 DELETE order=O-1001
~~~

Nếu snapshot chỉ có UPSERT và tombstone đã bị compact quá sớm, rebuild từ snapshot cũ có thể đưa O-1001 trở lại index. Do đó:

- Tombstone retention phải đủ dài cho backup, restore và rebuild window.
- Snapshot cần phản ánh trạng thái xóa đến watermark của nó.
- Index rebuild phải bỏ qua record có tombstone mới hơn.
- Cleanup tombstone chỉ được thực hiện sau khi mọi generation/backup cũ có thể phục hồi đã hết hiệu lực theo policy.

Đừng coi file record vắng mặt là bằng chứng duy nhất về xóa. Nó cũng có thể bị mất do corruption hoặc lỗi copy. Cần đối chiếu journal, tombstone và manifest.

## 11. Rebuild index trên một snapshot nhất quán

Index phải được dựng từ cùng một source generation. Không quét thư mục mutable trong lúc writer vẫn đang thay record:

- Rebuilder có thể đọc record A trước update và record B sau update.
- Record mới có thể xuất hiện sau khi checker đã quét qua thư mục.
- Một file bị xóa giữa lúc scan có thể làm kết quả thiếu.
- Index có thể chứa cả trạng thái trước và sau cùng một transaction.

Các chiến lược:

### Generation bất biến

Chọn một source generation đã công bố và không sửa tại chỗ. Rebuild index trong staging, gắn sourceGeneration và watermark, sau đó publish index generation.

### Khóa đọc cấp dataset

Lấy shared/read lock trong suốt quá trình scan. Writer phải lấy exclusive lock. Cách này dễ hiểu nhưng có thể kéo dài thời gian chặn writer.

### Snapshot cộng catch-up

1. Ghi nhận source watermark W.
2. Build index từ snapshot đến W.
3. Replay các event W+1 đến watermark mới N.
4. Force và publish index tại N.
5. Xác minh không còn gap trước khi mở ghi.

Replay phải idempotent và event phải có sequence/ID ổn định. Nếu journal đã bị compact mất đoạn cần catch-up, rebuild từ snapshot mới.

## 12. Ví dụ Java: đối chiếu source và index

Ví dụ sau dùng các interface do ứng dụng định nghĩa. Source scan trả về record đã được parse và xác thực; index reader trả về ID mà index lưu cho một khóa. Code minh họa logic kiểm tra hai chiều, không định nghĩa một định dạng index cụ thể.

~~~java
import java.io.IOException;
import java.util.HashMap;
import java.util.Map;

final class OrderRecord {
    private final String orderId;
    private final String customerId;
    private final boolean active;

    OrderRecord(String orderId, String customerId, boolean active) {
        this.orderId = orderId;
        this.customerId = customerId;
        this.active = active;
    }

    String orderId() { return orderId; }
    String customerId() { return customerId; }
    boolean active() { return active; }
}

interface SourceScanner {
    Iterable<OrderRecord> scanCommittedGeneration() throws IOException;
}

interface CustomerIndex {
    Iterable<IndexEntry> allEntries() throws IOException;
}

final class IndexEntry {
    private final String orderId;
    private final String customerId;

    IndexEntry(String orderId, String customerId) {
        this.orderId = orderId;
        this.customerId = customerId;
    }

    String orderId() { return orderId; }
    String customerId() { return customerId; }
}

interface AuditReporter {
    void issue(String code, String subject, String detail);
}

void reconcileCustomerIndex(SourceScanner source,
                            CustomerIndex index,
                            AuditReporter report) throws IOException {
    Map<String, String> expectedCustomerByOrder = new HashMap<>();

    for (OrderRecord order : source.scanCommittedGeneration()) {
        if (!order.active()) {
            continue;
        }
        if (order.orderId() == null || order.customerId() == null) {
            report.issue("INVALID_SOURCE_RECORD", "unknown",
                    "Order ID or customer ID is missing");
            continue;
        }
        String previous = expectedCustomerByOrder.putIfAbsent(
                order.orderId(), order.customerId());
        if (previous != null) {
            report.issue("DUPLICATE_ORDER_ID", order.orderId(),
                    "Order ID occurs more than once in source");
        }
    }

    Map<String, String> actualCustomerByOrder = new HashMap<>();
    for (IndexEntry entry : index.allEntries()) {
        String previous = actualCustomerByOrder.putIfAbsent(
                entry.orderId(), entry.customerId());
        if (previous != null) {
            report.issue("DUPLICATE_INDEX_ENTRY", entry.orderId(),
                    "Order occurs more than once in customer index");
        }
    }

    // Source -> index: every active order must have the expected customer key.
    for (Map.Entry<String, String> expected : expectedCustomerByOrder.entrySet()) {
        String actualCustomer = actualCustomerByOrder.get(expected.getKey());
        if (actualCustomer == null) {
            report.issue("INDEX_ENTRY_MISSING", expected.getKey(),
                    "Order is absent from customer index");
        } else if (!actualCustomer.equals(expected.getValue())) {
            report.issue("INDEX_KEY_MISMATCH", expected.getKey(),
                    "Index maps order to a different customer");
        }
    }

    // Index -> source: every indexed order must exist and be active.
    for (String indexedOrderId : actualCustomerByOrder.keySet()) {
        if (!expectedCustomerByOrder.containsKey(indexedOrderId)) {
            report.issue("INDEX_ENTRY_ORPHAN", indexedOrderId,
                    "Index points to an absent or inactive order");
        }
    }
}
~~~

Đây là checker minh họa, không phải transaction writer. Index interface trả về cả khóa và ID để checker có thể phát hiện entry được đặt dưới sai customer, không chỉ phát hiện ID tồn tại. Với dữ liệu lớn, không nên giữ toàn bộ source trong HashMap nếu vượt giới hạn heap; có thể partition theo khóa, sort/merge hai luồng hoặc dùng external sort. Checker production còn cần xác minh generation/watermark, checksum, offset và xử lý lỗi đọc từng partition.

Đặc biệt, không mở quyền ghi chỉ vì hàm không ném exception. AuditReporter phải có bộ đếm issue và kết quả cuối rõ ràng. Một checker phát hiện lỗi nhưng chỉ log warning có thể vô tình cho write gate đi tiếp.

## 13. Kiểm tra uniqueness và referential integrity

### Unique key

Với email khách hàng cần unique:

1. Chuẩn hóa email theo một thuật toán đã version hóa.
2. Scan toàn bộ customer source active.
3. Dùng map/sort để phát hiện cùng normalized key thuộc nhiều ID.
4. Đối chiếu index email với mapping đã tính.
5. Nếu source có duplicate, dừng mở ghi; không để index tự chọn một record.

Nếu thuật toán normalize thay đổi, index cũ có thể có key khác. Rebuild phải dùng đúng buildAlgorithmVersion hoặc migrate theo một generation mới.

### Referential integrity

Với order.customerId:

- Mọi customerId phải tồn tại trong customer source hoặc thuộc trạng thái được phép.
- Nếu customer đã xóa, cần policy cascade/reassign/tombstone rõ ràng.
- Index theo customer không được chứa order thuộc customer khác.
- Attachment/blob reference phải kiểm tra cả tồn tại và checksum.

Nếu checker không đọc được customer file vì permission hoặc storage outage, kết quả là UNVERIFIABLE chứ không phải NOT_FOUND. Không tự tạo customer rỗng để thỏa tham chiếu.

## 14. Kiểm tra count và checksum có giới hạn gì?

Record count và checksum là bằng chứng hữu ích nhưng không chứng minh mọi bất biến:

- Hai tập dữ liệu khác nhau có thể có cùng record count.
- Một index có thể có đúng số entry nhưng ánh xạ sai ID.
- Checksum đúng chỉ chứng minh byte khớp với checksum đã ghi.
- Nếu cả payload và manifest cùng bị thay đổi, checksum không xác thực nguồn gốc.
- Checksum toàn tệp không kiểm tra uniqueness hoặc referential integrity.

Kết hợp nhiều lớp:

1. Hash và size để phát hiện thay đổi byte.
2. Parse/schema validation để kiểm tra cấu trúc.
3. ID/count/sequence checks để kiểm tra định danh và số lượng.
4. Referential/uniqueness checks để kiểm tra quan hệ.
5. Business invariants để kiểm tra ý nghĩa.
6. Index bidirectional audit để xác minh lookup.

Với kho lớn, có thể dùng Merkle tree hoặc hash theo partition để khoanh vùng sai lệch. Nhưng hash tree vẫn không thay thế kiểm tra nghiệp vụ.

## 15. Kết quả validation và mức độ cho phép hoạt động

Không nên chỉ có true/false cho toàn bộ checker. Mỗi issue cần mức độ và trạng thái:

| Kết quả | Ý nghĩa | Write gate |
|---|---|---|
| PASS | Mọi kiểm tra bắt buộc đạt trên generation đã xác định | Có thể tiếp tục các bước readiness. |
| DEGRADED | Chỉ có lỗi không ảnh hưởng tính đúng đắn và được policy cho phép | Chỉ mở nếu policy nêu rõ điều kiện. |
| FAIL | Bất biến blocking bị vi phạm | Giữ write gate đóng. |
| UNVERIFIABLE | Không thể kiểm tra do storage, permission hoặc dependency không sẵn sàng | Giữ write gate đóng. |
| REBUILD_REQUIRED | Source hợp lệ nhưng index thiếu/stale/hỏng | Giữ write gate đóng cho đến khi rebuild và verify xong. |

Ví dụ:

- Index bị thiếu nhưng source đầy đủ: REBUILD_REQUIRED.
- Source có duplicate orderId: FAIL.
- Blob không đọc được do storage timeout: UNVERIFIABLE.
- Một cache không bắt buộc bị mất: DEGRADED nếu policy cho phép.
- Index generation 119 trong khi source là 120: REBUILD_REQUIRED.

Chỉ issue có mã và policy rõ ràng mới được xem là non-blocking. Không cho operator tùy ý đánh dấu PASS mà không lưu resolution/audit evidence.

## 16. Write gate và trạng thái khởi động

Một state machine đơn giản:

~~~text
STOPPED
   |
   v
RECOVERING
   |
   v
RECONCILING
   | \
   |  \ blocking issue
   |   v
   |  READ_ONLY / RECOVERY_BLOCKED
   |
   v
READY
   |
   v
OPEN
~~~

Ý nghĩa:

- STOPPED: process chưa sẵn sàng phục vụ.
- RECOVERING: replay journal, chọn generation và xử lý transaction chưa kết thúc.
- RECONCILING: kiểm tra source invariants và index.
- READ_ONLY: cho phép đọc theo policy nhưng không nhận ghi.
- RECOVERY_BLOCKED: lỗi cần can thiệp hoặc storage chưa thể xác minh.
- READY: mọi gate bắt buộc đã đạt, readiness evidence được tạo.
- OPEN: writer được phép lấy quyền cập nhật.

Không chuyển thẳng RECOVERING sang OPEN. READY là điểm kiểm tra cuối giữa validation và admission.

### Readiness evidence

Có thể ghi một readiness record chứa:

~~~text
recoveryEpoch=57
sourceGeneration=120
journalWatermark=84510
manifestHash=sha256:...
indexVersion=4
indexWatermark=84510
invariantSuiteVersion=6
result=PASS
validatedAt=2026-12-09T04:00:00Z
~~~

Record này giúp chẩn đoán process nào đã xác minh generation nào. Nó không phải giấy phép vĩnh viễn: nếu source generation, journal watermark, index version hoặc invariant suite thay đổi, evidence có thể hết hiệu lực.

Với nhiều instance, mỗi instance phải xác minh readiness epoch hiện hành hoặc nhận một lease/fencing token từ coordinator. Một file READY cũ còn sót sau crash không đủ để cho phép process mới ghi.

## 17. Giữ writer ngoài cuộc trong suốt reconciliation

Trong lúc scan và rebuild, source phải ổn định. Các lựa chọn:

### Maintenance lock độc quyền

Tất cả writer lấy cùng một FileLock/guard lock trước khi cập nhật. Recovery lấy exclusive lock và giữ trong suốt replay, reconciliation và publication. Cách này đơn giản nhưng có thể kéo dài downtime.

### Read-only gate cộng generation bất biến

Chặn write admission, chọn source generation bất biến, rebuild index ở generation riêng và publish index generation. Reader có thể tiếp tục dùng generation cũ nếu policy cho phép.

### Snapshot cộng catch-up

Rebuild index từ snapshot đến watermark W, sau đó replay journal đến watermark N. Trước publication, khóa writer ngắn hạn, xác minh không có gap và publish index tại N. Cách này giảm thời gian chặn nhưng yêu cầu replay idempotent.

FileLock thường là advisory và phụ thuộc provider/filesystem. Mọi writer, recovery process và công cụ bảo trì phải tuân thủ cùng protocol. Với nhiều host, cần fencing token được kiểm tra tại điểm commit; chỉ dùng heartbeat hoặc timestamp không đủ để thu hồi quyền của owner cũ.

## 18. Không mở ghi giữa lúc rebuild index

Nếu source đã hợp lệ nhưng index chưa đồng bộ, một writer mới có thể:

- Tìm kiếm theo index và không thấy record vừa tạo.
- Cập nhật một index đã stale, làm mất entry mới.
- Tính uniqueness dựa trên tập khóa không đầy đủ.
- Ghi offset vào file index đã được rebuild một phần.

Vì vậy, nếu write path phụ thuộc index để kiểm tra uniqueness, cấp ID hoặc định vị record, index phải được rebuild và xác minh trước khi mở ghi.

Một số hệ thống có thể mở một phần write path mà không phụ thuộc index, ví dụ append event vào journal rồi index hóa bất đồng bộ. Chỉ làm vậy khi kiến trúc đã định nghĩa rõ consistency model, journal là nguồn có thẩm quyền và mọi writer không dựa vào index stale để quyết định. Đây là chế độ hoạt động riêng, không phải mặc định sau recovery.

## 19. Công bố index đã rebuild

Không rebuild trực tiếp lên index active. Quy trình:

1. Chọn source generation bất biến.
2. Build index vào staging/generation mới.
3. Kiểm tra unique keys, count, references và watermark.
4. Tính checksum và ghi index metadata.
5. Force index và manifest.
6. Đọc lại/validate index từ disk.
7. Publish một pointer/manifest mới bằng atomic move theo khả năng provider.
8. Đọc lại pointer và xác minh nó trỏ đúng source generation.
9. Chạy một lượt kiểm tra sau publication.
10. Chỉ khi đạt mới ghi readiness evidence.

Nếu index là nhiều file, gom chúng vào một generation directory và chỉ publish một pointer. Nhiều atomic move riêng lẻ không tạo publication nguyên tử cho toàn bộ index set.

## 20. Ví dụ Java: cổng mở ghi

Ví dụ dưới đây minh họa write gate trong một process. Nó không thay thế FileLock liên tiến trình hoặc fencing cho nhiều host; các lớp đó phải được giữ trong lifecycle của recovery coordinator.

~~~java
import java.io.IOException;
import java.util.concurrent.atomic.AtomicReference;

enum StoreMode {
    STOPPED,
    RECOVERING,
    RECONCILING,
    READ_ONLY,
    RECOVERY_BLOCKED,
    READY,
    OPEN
}

final class WriteGate {
    private final AtomicReference<StoreMode> mode =
            new AtomicReference<>(StoreMode.STOPPED);

    void beginRecovery() {
        if (!mode.compareAndSet(StoreMode.STOPPED, StoreMode.RECOVERING)) {
            throw new IllegalStateException("Store is already starting or active");
        }
    }

    void beginReconciliation() {
        if (!mode.compareAndSet(StoreMode.RECOVERING, StoreMode.RECONCILING)) {
            throw new IllegalStateException("Recovery has not completed");
        }
    }

    void markReadOnly() {
        mode.set(StoreMode.READ_ONLY);
    }

    void markBlocked() {
        mode.set(StoreMode.RECOVERY_BLOCKED);
    }

    void markReady() {
        if (!mode.compareAndSet(StoreMode.RECONCILING, StoreMode.READY)) {
            throw new IllegalStateException("Reconciliation has not passed");
        }
    }

    void openWrites() {
        if (!mode.compareAndSet(StoreMode.READY, StoreMode.OPEN)) {
            throw new IllegalStateException("Store is not ready for writes");
        }
    }

    void requireWriteAllowed() throws IOException {
        if (mode.get() != StoreMode.OPEN) {
            throw new IOException("Store is not accepting writes: " + mode.get());
        }
    }

    StoreMode currentMode() {
        return mode.get();
    }
}
~~~

WriteGate chỉ là cổng trong JVM. Mỗi đường ghi phải gọi kiểm tra này hoặc đi qua một service duy nhất có kiểm soát. Nếu một code path ghi trực tiếp bằng Files mà bỏ qua gate, state machine không bảo vệ được dữ liệu.

Trong hệ thống nhiều process, mỗi process cần kiểm tra fencing/recovery epoch trước khi ghi. Một biến AtomicReference không phối hợp giữa các JVM.

## 21. Chuyển READY sang OPEN an toàn

Trình tự chuyển trạng thái cần loại bỏ cửa sổ mà writer bắt đầu trước khi readiness được công bố:

1. Giữ maintenance lock hoặc write-admission lock.
2. Hoàn tất source validation và index validation.
3. Publish index generation.
4. Ghi readiness evidence gắn generation/watermark và force theo durability contract.
5. Kiểm tra lại CURRENT, manifest và index pointer sau publication.
6. Chuyển coordinator sang READY.
7. Mở writer admission theo một thao tác được serialize.
8. Nhả maintenance lock theo thứ tự đã định.

Thiết kế thực tế cần xác định một điểm tuyến tính hóa (linearization point) cho quyền ghi. Ví dụ, coordinator có thể chuyển epoch sang OPEN trong khi vẫn giữ admission lock; writer chỉ được lấy lock sau khi thấy epoch OPEN. Nếu release lock trước khi cập nhật trạng thái, writer có thể đi vào khi gate còn đóng; nếu cập nhật OPEN quá sớm, writer có thể chạy trước khi lock được giải phóng hoặc trước khi readiness bền vững.

Với nhiều host, readiness record cần epoch/fencing token mới. Writer phải gửi token đó đến điểm commit và storage protocol phải từ chối token cũ. Không dựa vào một file tên READY mà mọi process có thể đọc nhưng không kiểm soát được owner.

## 22. Khi reconciliation thất bại

Không phải mọi lỗi đều có cùng cách xử lý:

| Tình huống | Hành động |
|---|---|
| Source record thiếu nhưng backup hợp lệ | Khôi phục vào staging, kiểm tra hash/schema/reference rồi publish generation phục hồi. |
| Source duplicate ID | Giữ write gate đóng; xác định transaction/backup có thẩm quyền, không chọn ngẫu nhiên một record. |
| Index thiếu hoặc stale, source hợp lệ | Rebuild index từ source snapshot, validate rồi publish. |
| Index entry mồ côi | Rebuild từ source hoặc loại entry trong index mới; giữ index cũ để điều tra. |
| Index generation không khớp | Không dùng index; rebuild/catch-up đúng source generation. |
| Journal watermark không xác định | Dừng; cần phục hồi journal/checkpoint trước khi kết luận index. |
| Storage không đọc được | UNVERIFIABLE; giữ read-only/blocked và thử lại theo policy. |
| Business invariant vi phạm | Cần quyết định nghiệp vụ có audit; không tự sửa theo suy đoán kỹ thuật. |

Nếu chỉ index bị lỗi, không rollback source transaction đã commit chỉ để làm index khớp. Hãy giữ source làm chuẩn và rebuild index. Nếu source invariant bị lỗi, rebuild index chỉ làm cho một trạng thái sai trở nên dễ tra cứu hơn.

## 23. Kiểm thử trước khi mở lại quyền ghi

Các kiểm thử bắt buộc nên có:

1. Replay journal thành công nhưng index thiếu một entry; write gate phải giữ đóng cho đến khi rebuild xong.
2. Index có entry trỏ đến tombstone; checker phải báo orphan.
3. Source có duplicate unique key; rebuild không được âm thầm chọn một record.
4. Index watermark thấp hơn source watermark; trạng thái phải là REBUILD_REQUIRED.
5. Allocator sequence thấp hơn high-water mark; gate không mở trước khi sửa và force allocator.
6. Manifest generation và index generation khác nhau; reader không được dùng cặp dữ liệu trộn.
7. Source reference đến attachment mất; không thể coi đây là lỗi index.
8. Checker bị dừng giữa scan; không tạo readiness evidence PASS.
9. Writer cố ghi trong RECOVERING/RECONCILING; request phải bị từ chối hoặc chờ theo policy.
10. Hai recovery process cùng chạy; maintenance lock/fencing chỉ cho một owner.
11. Crash sau khi publish index nhưng trước readiness record; lần khởi động sau phải xác minh lại.
12. Crash sau khi ghi readiness nhưng trước OPEN; process mới không được tin readiness cũ nếu epoch không còn hợp lệ.
13. Crash ngay sau OPEN; lần khởi động lại phải chạy recovery/reconciliation theo startup protocol.
14. Một index partition không đọc được do permission; kết quả là UNVERIFIABLE và gate vẫn đóng.
15. Đọc liên tục trong lúc rebuild/publish; reader chỉ thấy index generation hợp lệ.

Kiểm thử fault injection nên dừng process tại mỗi ranh giới. Kill process không mô phỏng mất điện; durability của journal, index và readiness evidence cần được kiểm thử trên filesystem/storage triển khai.

## 24. Báo cáo reconciliation

Một báo cáo nên chứa:

- Recovery epoch và transaction journal watermark.
- Source generation, manifest hash và record count.
- Phiên bản bộ invariant checks.
- Số lượng kiểm tra PASS, WARNING, FAIL và UNVERIFIABLE.
- Index format/build version, source generation và watermark.
- Số entry thiếu, mồ côi, duplicate hoặc trỏ sai.
- High-water mark đã quan sát và giá trị allocator sau khi xác minh.
- Hành động rebuild/catch-up và checksum của index mới.
- Readiness decision và lý do write gate mở hoặc giữ đóng.
- Thời gian, process/host identity và audit ID.

Không ghi payload nhạy cảm vào báo cáo. Dùng ID/path tương đối và hash để điều tra. Giữ báo cáo cùng generation hoặc recovery catalog để có thể giải thích tại sao hệ thống đã mở ghi.

## 25. Những lỗi thường gặp

### Mở ghi ngay sau khi replay journal

Replay thành công không chứng minh uniqueness, reference integrity hay index freshness. Chạy reconciliation trước.

### Dùng index để sửa source

Index có thể bỏ payload hoặc đã stale. Chỉ rebuild index từ nguồn có thẩm quyền; source hỏng cần backup hoặc quyết định nghiệp vụ.

### Chỉ kiểm tra index từ source sang index

Bạn sẽ không phát hiện entry mồ côi. Kiểm tra cả source-to-index và index-to-source.

### Dùng timestamp để xác định generation mới nhất

Timestamp có thể lệch hoặc generation mới chỉ là staging. Dựa vào commit pointer, manifest và watermark.

### Bỏ qua tombstone

Record đã xóa có thể xuất hiện lại khi rebuild. Giữ tombstone đến khi mọi snapshot/backup cũ không còn được dùng.

### Mở ghi khi index còn đang rebuild

Writer có thể dùng index thiếu để kiểm tra uniqueness hoặc cập nhật. Giữ gate đóng nếu write path phụ thuộc index.

### Chỉ dùng biến trạng thái trong một JVM

Process khác vẫn có thể ghi. Kết hợp gate với FileLock/coordination và fencing theo môi trường.

### Tin readiness file cũ

Readiness evidence phải gắn recovery epoch, source generation và index watermark. Startup mới phải xác minh lại.

### Tự sửa business invariant

Checker kỹ thuật không có thẩm quyền chọn dữ liệu đúng khi hai record xung đột. Cách ly và yêu cầu xử lý có audit.

## 26. Quy trình triển khai

1. Đóng write gate và lấy maintenance lock.
2. Hoàn tất journal replay, xác định commit watermark và source generation.
3. Xác minh manifest, checksum, schema, ID và sequence của source.
4. Chạy structural, uniqueness, referential và business invariants.
5. Xác minh tombstone và allocator high-water mark.
6. Đối soát index theo hai chiều.
7. Rebuild/catch-up index từ snapshot nhất quán nếu cần.
8. Force, validate và publish index generation.
9. Chạy lại các kiểm tra phụ thuộc index.
10. Tạo readiness evidence gắn epoch/generation/watermark.
11. Chuyển READY sang OPEN qua một admission protocol được serialize.
12. Theo dõi write errors và index lag ngay sau khi mở.

## Bài tập thực hành

Tạo kho đơn hàng gồm record nguồn, tombstone, journal và index theo customer. Viết một bộ invariant checker kiểm tra orderId duy nhất, customer reference tồn tại, status hợp lệ, sequence không trùng và allocator lớn hơn high-water mark. Checker phải xuất mã issue và phân biệt FAIL với UNVERIFIABLE.

Tiếp theo, cố ý làm index thiếu một order, thêm entry trỏ đến order đã xóa và hạ watermark index xuống một sequence cũ. Chạy đối soát hai chiều, rebuild index vào generation mới, force, kiểm tra checksum/count/watermark rồi publish pointer. Xác minh record nguồn không bị thay đổi trong quá trình rebuild.

Cuối cùng, triển khai WriteGate với RECOVERING, RECONCILING, READ_ONLY, READY và OPEN. Chạy một writer thử ghi ở từng trạng thái. Chèn crash sau publish index, sau khi ghi readiness evidence và ngay sau OPEN. Khởi động lại, xác minh process mới luôn chạy recovery/reconciliation theo epoch hiện hành và không tin một readiness record cũ. Viết báo cáo cho biết điều kiện nào cho phép mở ghi và bằng chứng nào được lưu lại.
