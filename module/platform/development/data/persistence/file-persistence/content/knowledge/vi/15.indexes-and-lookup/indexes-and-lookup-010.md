# Đánh đổi giữa kích thước chỉ mục, bộ nhớ và số lần đọc tệp

Chỉ mục (index) giúp ứng dụng tìm record mà không phải đọc tuần tự toàn bộ tệp dữ liệu. Đổi lại, ứng dụng phải lưu thêm metadata, dành bộ nhớ để tra cứu chỉ mục và cập nhật hoặc xây dựng lại chỉ mục khi dữ liệu thay đổi.

Một chỉ mục dày (dense index) có thể lưu offset cho mọi key, giúp tìm nhanh và thường chỉ cần một lần đọc record sau khi tra cứu. Một chỉ mục thưa (sparse index) chỉ lưu một số key đại diện, tiết kiệm bộ nhớ hơn nhưng phải đọc thêm một đoạn dữ liệu để tìm record chính xác. Với dữ liệu lớn hơn RAM, chỉ mục phân trang như B-tree giúp giới hạn số page phải đọc. Bloom filter có thể loại bỏ nhiều lần đọc vô ích khi key không tồn tại.

Không có một loại chỉ mục tốt nhất cho mọi workload. Quyết định phụ thuộc vào số lượng record, kích thước key, tỷ lệ hit/miss, tỷ lệ đọc/ghi, ngân sách RAM, đặc tính lưu trữ và chi phí chấp nhận được cho mỗi lần tra cứu.

## 1. Vì sao cần chỉ mục?

Giả sử ứng dụng lưu một triệu record trong file dữ liệu. Mỗi record có key, payload và độ dài:

~~~text
[data.log]
+----------------+----------------+----------------+----------------+
| record 001     | record 002     | record 003     | ... record N   |
| key + payload  | key + payload  | key + payload  | key + payload  |
+----------------+----------------+----------------+----------------+
~~~

Nếu không có chỉ mục, muốn tìm một key bất kỳ, ứng dụng phải đọc record từ đầu cho tới khi tìm thấy key hoặc tới EOF. Chi phí trung bình có thể gần một nửa số record nếu key phân bố đều; trường hợp không tìm thấy phải đọc toàn bộ file.

Một chỉ mục lưu thông tin giúp nhảy gần tới vị trí cần tìm:

~~~text
[data.log]                       [index]
record 001                       key-A -> offset 0
record 002                       key-B -> offset 128
record 003                       key-C -> offset 256
...                              ...
record N                         key-Z -> offset 999000
~~~

Khi có index, ứng dụng tra cứu key trước, lấy offset rồi đọc record tương ứng bằng FileChannel hoặc cơ chế positional read. Chỉ mục không cần lưu toàn bộ payload; nó có thể chỉ lưu key, offset, length, record ID hoặc metadata cần để tìm đúng dữ liệu.

### Chỉ mục làm thay đổi loại chi phí

Không có index:

- Ít metadata phụ và ít bộ nhớ cho index.
- Ghi record đơn giản hơn vì không cần cập nhật cấu trúc tra cứu.
- Lookup phải đọc nhiều record, thường theo thứ tự tuần tự.

Có index:

- Lookup có thể giảm đáng kể số record phải đọc.
- Cần RAM hoặc thêm page đọc để truy cập index.
- Ghi, xóa, compaction và rebuild phải giữ index nhất quán với dữ liệu.
- Index có thể lớn hơn phần dữ liệu nếu key rất dài hoặc record rất nhỏ.

Chỉ mục chỉ có ích nếu chi phí tạo, lưu và cập nhật nó thấp hơn lợi ích từ các lần tra cứu được tiết kiệm.

## 2. Những đại lượng cần cân nhắc

Trước khi chọn cấu trúc index, hãy ước lượng các đại lượng sau:

| Đại lượng | Ý nghĩa | Ảnh hưởng |
|---|---|---|
| N | Số record hoặc số key phân biệt | Quy mô index |
| K | Kích thước key trung bình | RAM và kích thước index trên đĩa |
| V | Kích thước payload trung bình | Tỷ lệ metadata/data |
| R | Số lookup trong một khoảng thời gian | Lợi ích của index |
| W | Số lần append/update/delete | Chi phí cập nhật index |
| H | Tỷ lệ lookup tìm thấy key (hit rate) | Số lần phải đọc record |
| M | Ngân sách bộ nhớ dành cho index | Chọn dense, sparse, cache hoặc disk index |
| P | Kích thước page/block đọc từ đĩa | Số page và read amplification |
| C | Số segment hoặc generation đang hoạt động | Chi phí fan-out và merge |

Ngoài số byte của index, cần tính cả overhead của object, hash table, allocator, alignment, cache line và garbage collection nếu index nằm trên Java heap. Kích thước một entry trong file serialized thường nhỏ hơn đáng kể so với một entry được biểu diễn bằng nhiều object Java.

### Đọc tệp tuần tự và đọc ngẫu nhiên có chi phí khác nhau

Đọc tuần tự thường tận dụng read-ahead và giảm số lần seek. Đọc ngẫu nhiên có thể cần nhiều lần truy cập page hoặc block khác nhau, đặc biệt khi working set lớn hơn page cache. Tuy nhiên, nếu dữ liệu đã nằm trong OS page cache, một positional read không nhất thiết gây truy cập thiết bị vật lý.

Vì vậy, “số lần đọc tệp” nên được hiểu rõ là:

- Số lần gọi read hoặc positional read trong ứng dụng.
- Số page/block mà filesystem phải nạp.
- Số lần truy cập thiết bị vật lý.
- Số record phải parse sau khi đã đọc.

Các đại lượng này có liên quan nhưng không giống nhau. Benchmark chỉ đếm số lần gọi FileChannel.read có thể không phản ánh đúng số I/O vật lý.

## 3. Full scan: không có chỉ mục phụ

Cách đơn giản nhất là đọc record từ đầu file tới khi tìm thấy key:

~~~java
for (long offset = 0; offset < fileSize; ) {
    StoredRecord record = readRecordAt(channel, offset);

    if (record.key().equals(targetKey)) {
        return record;
    }

    offset = record.nextOffset();
}

return null;
~~~

Độ phức tạp theo số record là O(N). Nếu record có độ dài biến đổi, parser cần đọc length prefix hoặc framing để biết offset record tiếp theo.

Full scan phù hợp khi:

- File nhỏ và vừa RAM hoặc cache.
- Lookup ít, chủ yếu đọc tuần tự.
- Dữ liệu được ghi liên tục và index sẽ làm phức tạp đường ghi.
- Ứng dụng thường xử lý cả file theo batch thay vì tìm từng key.
- Có thể chấp nhận latency tăng tuyến tính theo kích thước file.

Không nên kết luận full scan luôn chậm. Một lần đọc tuần tự vài megabyte có thể rẻ hơn việc xây dựng, nạp và cập nhật một index lớn nếu chỉ có rất ít lookup. Với workload thiên về scan, index có thể không mang lại lợi ích.

### Ví dụ tính chi phí đơn giản

Giả sử có 1.000.000 record và mỗi lần lookup cần đọc tuần tự từ đầu file. Nếu key được phân bố đều và record luôn tồn tại, số record phải kiểm tra trung bình xấp xỉ 500.000. Với key không tồn tại, phải kiểm tra đủ 1.000.000 record.

Nếu ứng dụng chỉ thực hiện vài lookup mỗi ngày, chi phí này có thể chấp nhận được. Nếu thực hiện hàng nghìn lookup mỗi giây, một index phù hợp có thể giảm đáng kể CPU parse và I/O.

## 4. Dense index: lưu offset cho mọi key

Dense index lưu một entry cho từng key có thể tra cứu. Một entry cơ bản gồm key và offset; với record độ dài biến đổi, có thể lưu thêm length để tránh đọc header lần nữa.

~~~text
[data.log]                     [dense-index]
record A @ 0                   A -> (offset=0, length=120)
record B @ 120                 B -> (offset=120, length=80)
record C @ 200                 C -> (offset=200, length=300)
record D @ 500                 D -> (offset=500, length=96)
...
~~~

Nếu index nằm trong HashMap, lookup trung bình gần O(1) theo số key; nếu nằm trong mảng đã sắp xếp, binary search có O(log N). Sau khi tìm được entry, ứng dụng đọc record bằng offset.

~~~java
import java.util.Map;

record IndexEntry(long offset, int length) {}

final class DenseIndex {
    private final Map<String, IndexEntry> entries;

    DenseIndex(Map<String, IndexEntry> source) {
        entries = Map.copyOf(source);
    }

    IndexEntry find(String key) {
        return entries.get(key);
    }
}
~~~

Ví dụ trên minh họa cấu trúc API; chi phí bộ nhớ thực tế của Map phụ thuộc implementation, key representation và JVM. Map.copyOf tạo collection không sửa được từ góc nhìn caller nhưng không biến một map rất lớn thành cấu trúc miễn phí.

### Ưu điểm và chi phí

- Tra cứu key trong RAM nhanh.
- Mỗi key có thể trỏ trực tiếp tới offset của record.
- Dễ biểu diễn unique key hoặc nhiều offset cho duplicate key.
- Index cần O(N) entry.
- Nhiều key dài có thể làm index lớn hơn dữ liệu payload.
- Khởi động có thể tốn thời gian nếu phải rebuild hoặc nạp toàn bộ index.
- Mỗi lần cập nhật record cần cập nhật index tương ứng.

Dense index phù hợp khi số key vừa với ngân sách RAM, lookup nhiều và latency thấp là yêu cầu quan trọng. Với hàng trăm triệu key hoặc key dài, dense index có thể chiếm nhiều heap, tạo áp lực GC và tăng thời gian startup.

### Hash index và sorted index

Dense index có thể được tổ chức theo nhiều cách:

| Cấu trúc | Tra cứu | Điểm mạnh | Giới hạn |
|---|---|---|---|
| HashMap | Trung bình O(1) | Tra cứu equality nhanh | Overhead RAM; không hỗ trợ range scan theo thứ tự |
| Sorted array | O(log N) | Compact hơn object map, hỗ trợ range scan | Chèn/xóa giữa mảng tốn chi phí |
| TreeMap | O(log N) | Có thứ tự, range query | Nhiều object node và pointer |
| Hash table serialized | Trung bình gần O(1) | Có thể lưu index trên đĩa | Cần xử lý resize, collision và crash khi cập nhật |

## 5. Sparse index: lưu một anchor sau mỗi nhóm record

Sparse index chỉ lưu một số key đại diện thay vì mọi key. Một cách phổ biến là lưu key đầu tiên của mỗi block cùng offset của block đó:

~~~text
[data.log]
A B C D E F G H I J K L M N O P Q R S T

[sparse index, stride = 4]
A -> offset(A)
E -> offset(E)
I -> offset(I)
M -> offset(M)
Q -> offset(Q)
~~~

Để tìm key N, ứng dụng tìm anchor lớn nhất không vượt quá N. Anchor gần nhất là M; từ offset của M, reader đọc tuần tự các record tiếp theo cho đến khi tìm thấy N hoặc gặp key lớn hơn N.

Với N record và stride k:

- Số entry index xấp xỉ N/k.
- Tra cứu anchor bằng binary search cần O(log(N/k)).
- Sau đó đọc tuần tự tối đa khoảng k record nếu dữ liệu và index được xây dựng đúng theo block.
- Bộ nhớ index giảm khoảng k lần so với dense index có cùng entry layout.
- Chi phí lookup tăng do phải scan trong block.

### Ví dụ cấu trúc sparse index

~~~java
import java.util.List;
import java.util.Objects;

record SparseEntry(String firstKey, long offset) {
    SparseEntry {
        Objects.requireNonNull(firstKey, "firstKey");
        if (offset < 0) {
            throw new IllegalArgumentException("offset không được âm");
        }
    }
}

final class SparseIndex {
    private final List<SparseEntry> anchors;
    private final int stride;

    SparseIndex(List<SparseEntry> anchors, int stride) {
        if (stride < 1) {
            throw new IllegalArgumentException("stride phải lớn hơn 0");
        }
        this.anchors = List.copyOf(anchors);
        for (int i = 1; i < this.anchors.size(); i++) {
            SparseEntry previous = this.anchors.get(i - 1);
            SparseEntry current = this.anchors.get(i);
            if (previous.firstKey().compareTo(current.firstKey()) >= 0
                    || previous.offset() >= current.offset()) {
                throw new IllegalArgumentException(
                    "anchors phải tăng theo key và offset"
                );
            }
        }
        this.stride = stride;
    }

    int stride() {
        return stride;
    }

    SparseEntry floorAnchor(String key) {
        int low = 0;
        int high = anchors.size() - 1;
        int result = -1;

        while (low <= high) {
            int middle = (low + high) >>> 1;
            int comparison =
                anchors.get(middle).firstKey().compareTo(key);

            if (comparison <= 0) {
                result = middle;
                low = middle + 1;
            } else {
                high = middle - 1;
            }
        }

        return result < 0 ? null : anchors.get(result);
    }
}
~~~

Lookup dùng anchor rồi scan trong block:

~~~java
static StoredRecord findWithSparseIndex(
        FileChannel data,
        SparseIndex index,
        String targetKey) throws IOException {

    SparseEntry anchor = index.floorAnchor(targetKey);
    if (anchor == null) {
        return null;
    }

    long offset = anchor.offset();

    for (int scanned = 0; scanned < index.stride(); scanned++) {
        StoredRecord record = readRecordAt(data, offset);

        int comparison = record.key().compareTo(targetKey);

        if (comparison == 0) {
            return record;
        }

        if (comparison > 0) {
            return null;
        }

        offset = record.nextOffset();
    }

    return null;
}
~~~

StoredRecord và readRecordAt là kiểu và hàm parser của định dạng record cụ thể. Parser phải xác thực length, checksum và ranh giới record trước khi trả nextOffset.

Anchor đầu tiên phải trỏ tới record đầu tiên trong phạm vi index. Các anchor phải được sắp xếp theo cùng comparator và collation dùng khi sắp xếp data file; nếu cách chuẩn hóa key khác nhau, binary search có thể chọn sai block.

Đoạn code trên giả định các record được sắp xếp theo cùng thứ tự so sánh với index, mỗi key là duy nhất và anchor được tạo đúng mỗi stride record. Nếu có duplicate key, cần xác định quy tắc tìm record đầu tiên/cuối cùng và chọn anchor sao cho không bỏ qua các duplicate nằm ở ranh giới block.

### Chọn stride

Stride nhỏ:

- Index có nhiều entry hơn.
- Ít record phải scan sau khi tìm anchor.
- RAM và kích thước index tăng.

Stride lớn:

- Index nhỏ hơn.
- Mỗi lookup có thể phải đọc nhiều record hơn.
- Có thể tăng số lần đọc và CPU parse.

Không nên chọn stride chỉ theo số record. Nếu record có kích thước biến đổi lớn, scan 100 record có thể đọc hàng trăm byte hoặc nhiều megabyte. Có thể chọn anchor theo byte interval hoặc page boundary thay vì số lượng record.

## 6. Tính kích thước index và ngân sách bộ nhớ

Giả sử mỗi entry của dense index cần:

- Key: K byte.
- Offset: 8 byte nếu dùng long.
- Record length: 4 byte.
- Metadata khác: M byte.

Kích thước serialized gần đúng:

\[
S_{dense} \approx N \times (K + 8 + 4 + M)
\]

Sparse index với stride k có kích thước gần:

\[
S_{sparse} \approx \frac{N}{k} \times (K + 8 + 4 + M)
\]

Đây chỉ là ước lượng cho bytes được serialize. Nếu dùng HashMap trên Java heap, mỗi entry còn có object header, node, reference, bucket array, padding/alignment và object String. Chi phí thực tế có thể cao hơn nhiều. Hãy đo bằng JOL, profiler hoặc heap dump trên JDK và cấu trúc thật thay vì dùng một con số cố định cho mọi JVM.

### Ví dụ ước lượng

Giả sử:

- 10 triệu key.
- Key UTF-8 trung bình 24 byte.
- Offset 8 byte.
- Length 4 byte.
- Bỏ qua các metadata khác để tính tối thiểu.

Dense index serialized cần khoảng:

\[
10{,}000{,}000 \times (24 + 8 + 4)
= 360{,}000{,}000 \text{ byte}
\]

Tức khoảng 343 MiB theo đơn vị 1 MiB = 1.048.576 byte. Đây chưa tính overhead của hash table hoặc object trên heap.

Nếu dùng sparse index với stride 100, số entry còn khoảng 100.000 và phần key/offset/length ước lượng khoảng 3,6 MB, nhưng lookup phải scan tối đa gần 100 record trong block.

### Heap, off-heap và memory mapping

| Cách lưu index | Ưu điểm | Chi phí/giới hạn |
|---|---|---|
| Java heap (HashMap/TreeMap) | API tiện, lookup trực tiếp, dễ cập nhật | Object overhead, GC và heap pressure |
| Primitive arrays | Compact, locality tốt, ít object | Cần tự quản lý binary search và cập nhật |
| Off-heap buffer | Giảm áp lực heap, layout có thể compact | Quản lý vòng đời, bounds và encoding phức tạp hơn |
| Memory-mapped file | Truy cập page theo offset, không cần đọc toàn bộ index vào heap | Phụ thuộc page cache, page fault, giới hạn mapping và vòng đời mapping |
| Index phân trang trên đĩa | Kích thước có thể lớn hơn RAM | Lookup có nhiều page read; cần cache và quản lý page |

Memory mapping không có nghĩa toàn bộ index miễn phí trong RAM. Các page được truy cập vẫn tiêu thụ page cache hoặc resident memory; mapping lớn có thể gây page fault và cạnh tranh bộ nhớ với data file. Không dùng mapping chỉ vì index lớn; đo working set và hành vi truy cập thực tế.

### Offset 32-bit hay 64-bit?

Offset 32-bit chỉ biểu diễn được một phạm vi byte hữu hạn. Nếu file có thể vượt 2 GiB, dùng long cho offset để tránh tràn. Offset serialized 64-bit tốn thêm 4 byte so với 32-bit, nhưng an toàn hơn cho file lớn.

Nếu hệ thống biết chắc mỗi segment có giới hạn kích thước nhỏ, có thể dùng offset tương đối 32-bit bên trong segment và lưu segment ID riêng. Cách này giảm byte mỗi entry nhưng làm lookup cần giải quyết cả segment ID và offset.

## 7. Bloom filter: tránh đọc tệp khi key chắc chắn không tồn tại

Bloom filter là cấu trúc xác suất trả lời câu hỏi “key có thể tồn tại không?”. Nó có hai kết quả:

- **Definitely absent:** key chắc chắn không có trong tập đã thêm; có thể bỏ qua việc đọc data file.
- **Possibly present:** key có thể tồn tại; vẫn phải tra index hoặc đọc record để xác minh.

Bloom filter không có false negative nếu được xây dựng và dùng đúng cùng một hash scheme, nhưng có false positive. Vì vậy nó không thay thế index chính xác.

Ví dụ với log segment bất biến:

~~~text
lookup(key)
   |
   v
Bloom filter
   | definitely absent
   +--------------------> trả về không tìm thấy
   |
   | possibly present
   v
Dense/sparse index
   |
   v
Đọc record và xác minh key
~~~

Bloom filter hữu ích khi có nhiều lookup miss, ví dụ tìm key trong các segment log cũ. Nếu hầu hết key đều tồn tại, filter có thể thêm CPU và RAM nhưng không giảm được nhiều I/O.

### Ước lượng kích thước Bloom filter

Với n phần tử và xác suất false positive mục tiêu p, số bit gần tối ưu:

\[
m = -\frac{n \ln p}{(\ln 2)^2}
\]

Số hàm băm tối ưu gần:

\[
k = \frac{m}{n}\ln 2
\]

Ví dụ, với 1 triệu key và false positive khoảng 1%, cần xấp xỉ 9,6 bit mỗi key, tương đương khoảng 1,2 MB và 7 hash probes cho mỗi lookup. Đây là ước lượng lý thuyết; implementation cần xét hash quality, alignment và cách lưu filter.

Bloom filter thường được tạo cho từng immutable segment. Khi tạo segment mới, xây filter từ các key của segment đó. Khi compaction hợp nhất segment, tạo filter mới tương ứng với dữ liệu sau compaction. Không tái sử dụng filter cũ sau khi tập key đã thay đổi theo cách có thể tạo false negative.

## 8. Page index và B-tree khi index lớn hơn RAM

Khi index không thể nằm hoàn toàn trong heap, lưu index thành các page trên đĩa. Một B-tree hoặc B+ tree giữ các key phân cách và pointer tới page con. Mỗi lần đi xuống cây, ứng dụng đọc một page; các page ở tầng trên thường được giữ trong cache vì được truy cập thường xuyên.

~~~text
                  [root page]
                 /           \
          [internal A]      [internal B]
           /      \           /      \
       [leaf]   [leaf]     [leaf]   [leaf]
          |        |          |        |
       data      data       data      data
~~~

Nếu mỗi page có fan-out B và cây có N key, số tầng gần O(log_B N). Với fan-out lớn, một cây có thể tìm key qua ít page read hơn nhiều so với một cây nhị phân thuần túy.

B+ tree thường đặt toàn bộ key và record pointer ở leaf, còn internal page giữ separator và child pointer. Các leaf có thể liên kết với nhau để hỗ trợ range scan theo thứ tự.

### Đổi lại

- Cần đọc page trên đĩa khi page chưa có trong cache.
- Cần cache page và có chính sách eviction.
- Insert có thể gây page split; delete có thể gây merge hoặc rebalance.
- Cập nhật page tại chỗ cần xử lý crash và write ordering.
- Page size, fill factor và key size ảnh hưởng fan-out.
- Nếu key dài, mỗi page chứa ít entry hơn và cây có thể sâu hơn.

Để cập nhật B-tree an toàn, có thể dùng write-ahead log (WAL), copy-on-write page hoặc cơ chế journal. Không ghi đè page index rồi giả định một lần write luôn nguyên tử. Index phải có cách phục hồi nếu crash giữa lúc cập nhật node, separator và pointer.

### Cache tầng trên

Root và internal pages thường được đọc ở mọi lookup. Giữ các page này trong RAM có thể giảm số lần truy cập đĩa cho mỗi lookup. Cache chỉ là bản sao tăng tốc; cần biết cách xác minh version và reload page khi index được thay thế hoặc compaction tạo generation mới.

Với B+ tree, range scan thường hiệu quả hơn hash index vì leaf chứa key theo thứ tự và có thể duyệt liên tiếp. Với workload chỉ equality lookup, hash index có thể có ít bước hơn, nhưng hash không tự hỗ trợ range query.

## 9. Nhiều segment và chi phí fan-out

Trong hệ thống append-only, dữ liệu có thể được chia thành nhiều segment bất biến. Mỗi segment có index riêng:

~~~text
store/
├── segment-0001.data
├── segment-0001.index
├── segment-0002.data
├── segment-0002.index
├── segment-0003.data
└── segment-0003.index
~~~

Khi lookup key, ứng dụng có thể phải kiểm tra nhiều segment vì key có thể nằm ở segment cũ. Nếu có S segment, chi phí lookup phụ thuộc vào số segment cần xét và loại index của từng segment.

Các cách giảm fan-out:

- Giữ metadata minKey/maxKey để loại segment không thể chứa key.
- Dùng Bloom filter cho từng segment để loại lookup miss.
- Giữ sparse hoặc dense index cho các segment còn lại.
- Dùng manifest để biết thứ tự, generation và trạng thái của segment.
- Compaction để hợp nhất nhiều segment nhỏ thành ít segment lớn hơn.

Compaction giảm số segment cần kiểm tra nhưng phải đọc nhiều dữ liệu, ghi segment mới và xây lại index. Đây là write amplification: một record có thể được ghi lại nhiều lần qua các lần merge.

### Lookup nhiều segment

Với mỗi segment, có thể thực hiện theo thứ tự:

1. Kiểm tra min/max key.
2. Nếu segment nằm trong khoảng, kiểm tra Bloom filter nếu có.
3. Nếu filter trả definitely absent, bỏ qua segment.
4. Nếu possibly present, tra sparse/dense/page index.
5. Đọc record và xác minh key cùng version.
6. Áp dụng quy tắc precedence hoặc tombstone nếu key xuất hiện ở nhiều segment.

Với log có update/delete, key mới nhất có thể nằm ở segment mới hơn. Nếu nhiều bản ghi cùng key, lookup cần chọn record theo sequence hoặc timestamp đã được định nghĩa, không lấy record đầu tiên tìm thấy một cách tùy ý.

## 10. Giữ index nhất quán với data file

Index chỉ hữu ích khi offset trỏ tới đúng record của đúng generation. Khi data file thay đổi, index có thể trở nên stale hoặc dangling.

### Thứ tự ghi

Một quy trình append có thể:

1. Ghi record vào data log.
2. Force record theo durability policy.
3. Cập nhật index hoặc ghi một index delta.
4. Force index delta hoặc WAL tương ứng.
5. Công bố index version mới cho reader.

Nếu crash sau bước 2 nhưng trước bước 3, data đã có record nhưng index chưa có entry. Recovery có thể rebuild hoặc replay delta để bổ sung. Nếu index được công bố trước khi record bền vững, reader có thể tìm được offset trỏ tới record không tồn tại sau crash.

### Version và generation

Nên gắn index với generation hoặc segment ID:

~~~text
manifest:
  generation = 42
  dataFile = segment-0042.data
  indexFile = segment-0042.index
  recordCount = 120000
  checksum = ...
~~~

Khi reader mở index, nó phải xác nhận index và data thuộc cùng generation. Không ghép index của generation 41 với data generation 42 chỉ vì tên file hoặc số lượng record trông tương tự.

Khi compaction tạo data file mới, offset cũ không còn đúng. Phải tạo index mới dựa trên offset của file mới rồi công bố manifest mới. Reader đang dùng generation cũ có thể tiếp tục đọc generation cũ trong thời gian retention/lease cho phép.

### Xây lại index

Nếu index là dữ liệu dẫn xuất từ log, có thể rebuild bằng cách scan data file và ghi key-offset entries. Rebuild tốn thời gian O(N) và đọc tuần tự toàn bộ file, nhưng có thể đơn giản hóa tính đúng đắn.

Các metadata giúp phát hiện index cần rebuild:

- Data generation hoặc segment ID.
- Record count hoặc last sequence.
- Kích thước data file tại thời điểm index hoàn tất.
- Checksum của index header hoặc manifest.
- Version của schema và comparator dùng để sắp xếp key.

Không chỉ dựa vào timestamp sửa file để xác định index còn mới; timestamp có thể có độ phân giải thấp hoặc bị thay đổi khi copy/restore.

## 11. Mô hình chi phí để chọn index

Có thể mô tả latency lookup gần đúng bằng:

\[
T_{lookup} = T_{index} + T_{data} + T_{decode}
\]

Trong đó:

- T_index là thời gian tìm entry trong index, có thể gồm CPU, RAM access và page read.
- T_data là thời gian đọc record từ data file.
- T_decode là thời gian parse và xác minh record.

Mô hình gần đúng theo cấu trúc:

| Cấu trúc | RAM index | Số bước tra cứu | Đọc data sau khi tìm |
|---|---:|---|---|
| Full scan | Gần 0 | O(N) record scan | Có thể đã đọc record trong scan |
| Dense HashMap | O(N) | Trung bình gần O(1) | Thường 1 record read |
| Dense sorted array | O(N) | O(log N) | Thường 1 record read |
| Sparse index stride k | O(N/k) | O(log(N/k)) + scan block | Tối đa khoảng k record |
| B-tree/B+ tree trên đĩa | Cache page + O(N) trên đĩa | O(log_B N) page lookup | Thường 1 data record/page read |
| Bloom + sparse/dense | O(N) bit filter + index | Filter trước, rồi index nếu possibly present | Miss có thể không đọc data |

Đây là mô hình định hướng, không thay thế benchmark. Số read thực tế còn phụ thuộc page cache, page size, record layout, locality, filesystem, batching và số segment.

### Cân bằng bộ nhớ và read amplification

Read amplification là lượng dữ liệu phải đọc so với payload mà caller thực sự cần. Một sparse index stride quá lớn có thể tiết kiệm RAM nhưng khiến mỗi lookup scan nhiều record không liên quan. Một dense index có thể giảm read amplification nhưng chiếm nhiều bộ nhớ và tăng chi phí rebuild.

Write amplification là lượng dữ liệu phải ghi so với thay đổi logic của ứng dụng. B-tree page split, index rewrite, compaction và rebuild đều có thể làm write amplification tăng.

Khi tối ưu, hãy xem cả hai phía:

- Giảm read amplification có thể tăng RAM hoặc write amplification.
- Giảm RAM có thể tăng scan và random read.
- Giảm write amplification có thể làm index cũ tồn tại lâu hơn và lookup phải xét nhiều segment.
- Cache lớn hơn có thể giảm physical I/O nhưng lấy RAM khỏi application heap hoặc OS page cache.

## 12. Chọn cấu trúc theo workload

| Workload | Lựa chọn khởi đầu | Lý do |
|---|---|---|
| File nhỏ, lookup thưa | Full scan | Không cần chi phí index |
| Nhiều equality lookup, key vừa RAM | Dense HashMap | Tra cứu nhanh |
| Key có thứ tự, cần range scan | Sorted index hoặc B+ tree | Hỗ trợ tìm theo khoảng |
| Dataset lớn hơn RAM, record sắp xếp | Sparse index | Giảm RAM, scan block nhỏ |
| Dataset lớn, cần random lookup ổn định | B-tree/B+ tree | Index phân trang |
| Nhiều lookup miss qua nhiều segment | Bloom filter + index mỗi segment | Bỏ qua segment chắc chắn không có key |
| Append nhiều, đọc theo key ít | Sparse hoặc index delta theo batch | Giảm chi phí cập nhật mỗi record |
| Segment bất biến, compaction định kỳ | Index riêng theo segment | Dễ xây và thay generation |

### Quy trình quyết định

1. Đo số record, key size và payload size.
2. Xác định tỷ lệ hit/miss, lookup/second và range query.
3. Xác định ngân sách RAM thực sự dành cho index.
4. Đo chi phí full scan để có baseline.
5. Thử dense index hoặc sparse index với nhiều stride.
6. Nếu index vượt RAM, thử page index hoặc memory-mapped layout.
7. Nếu có nhiều segment và miss cao, thử Bloom filter.
8. Đo lại sau compaction, restart và cache lạnh.
9. Chọn cấu trúc có latency và throughput phù hợp với ngân sách bộ nhớ và chi phí cập nhật.

## 13. Benchmark và số liệu cần theo dõi

Benchmark index cần mô phỏng đúng pattern truy cập. Một test chỉ lặp lại cùng một key có thể đo cache hit mà không đại diện cho workload production.

Nên đo:

- Lookup hit và miss riêng.
- Phân bố key đều và phân bố lệch (hot keys).
- Random lookup và range scan.
- Cache nóng và cache lạnh.
- p50, p95, p99 latency.
- Số record/page đọc trên mỗi lookup.
- Byte đọc từ data và index.
- CPU time dành cho hash, binary search và decode.
- Heap used, off-heap, GC pause và page cache pressure.
- Thời gian startup và rebuild index.
- Write throughput, compaction time và write amplification.
- Kích thước index sau nhiều lần cập nhật.

Dùng dữ liệu đủ lớn để vượt cache nếu muốn đo hành vi khi working set lớn hơn RAM. Chạy nhiều vòng, warm-up JVM, tách thời gian tạo index khỏi thời gian lookup và tránh benchmark đồng thời với tác vụ I/O không liên quan.

Nếu cần so sánh chính xác các implementation Java, dùng JMH cho phần CPU/heap và một bài benchmark tích hợp riêng cho filesystem. Không dùng kết quả JMH thuần heap để suy ra latency của ổ đĩa.

## 14. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Tạo dense index cho mọi file dù chỉ lookup hiếm | Tốn RAM và thời gian startup | Đo baseline full scan trước |
| Dùng sparse stride quá lớn | Lookup scan nhiều record | Thử nhiều stride và đo read amplification |
| Lưu offset bằng int cho file lớn | Tràn offset, đọc sai record | Dùng long hoặc offset tương đối theo segment có giới hạn |
| Dùng HashMap khi cần range query | Không có thứ tự key | Dùng sorted index hoặc B+ tree |
| Chỉ đo hit, không đo miss | Bỏ qua chi phí tìm key không tồn tại | Benchmark cả hit/miss |
| Tin Bloom filter là index chính xác | False positive làm kết quả lookup sai nếu không xác minh | Dùng filter để loại miss, sau đó tra index chính xác |
| Giữ index sau compaction | Offset cũ trỏ sai dữ liệu | Rebuild index cho generation mới |
| Công bố index trước khi data durable | Có entry trỏ tới record không tồn tại | Xác định write ordering và recovery |
| Đo số lần read nhưng không đo byte/page | Hiểu sai physical I/O | Đo page fault, bytes và cache behavior |
| Không giới hạn payload/record length khi scan | Header lỗi có thể gây cấp phát lớn | Validate length trước khi allocate |
| Dùng String/object cho mọi entry ở quy mô rất lớn | Heap overhead và GC cao | Cân nhắc primitive arrays hoặc serialized page |

## 15. Nguyên tắc cần nhớ

- Index là metadata bổ sung để giảm số record hoặc page phải đọc.
- Full scan phù hợp khi file nhỏ hoặc lookup ít.
- Dense index nhanh nhưng cần O(N) entry và có thể tiêu thụ nhiều RAM.
- Sparse index giảm kích thước gần theo stride nhưng phải scan trong block.
- Hash index phù hợp equality lookup; sorted index và B+ tree phù hợp range query.
- Bloom filter chỉ xác định chắc chắn một số key không tồn tại; kết quả possibly present cần xác minh.
- Index lớn hơn RAM cần page layout, cache hoặc memory mapping có đo lường.
- Dùng long cho offset của file có thể vượt phạm vi 32-bit.
- Offset phải gắn với segment/generation; compaction làm offset cũ mất hiệu lực.
- Data và index cần write ordering, version và recovery nhất quán.
- Đánh giá cả read amplification, write amplification, heap overhead và startup rebuild.
- Benchmark hit/miss, cache nóng/lạnh, p95/p99, byte/page đọc và chi phí cập nhật.

## Bài tập tự kiểm tra

1. Vì sao full scan có thể là lựa chọn hợp lý với file nhỏ và lookup ít?
2. Dense index lưu thông tin gì và vì sao nó cần O(N) entry?
3. Sparse index với stride k giảm kích thước index và tăng chi phí lookup như thế nào?
4. Vì sao HashMap không phù hợp nếu cần range query theo thứ tự key?
5. Khi nào B+ tree phù hợp hơn dense index trên heap?
6. Bloom filter có false positive và false negative khác nhau thế nào?
7. Vì sao Bloom filter hữu ích khi lookup miss qua nhiều segment?
8. Tại sao offset 32-bit có thể gây lỗi với file lớn?
9. Compaction ảnh hưởng đến offset và index ra sao?
10. Vì sao index cần generation ID hoặc manifest?
11. Read amplification và write amplification mô tả điều gì?
12. Những metric nào cần đo để chọn stride cho sparse index?
13. Vì sao số lần gọi read không tương đương số lần truy cập thiết bị vật lý?
14. Khi nào memory mapping giúp ích và khi nào nó gây áp lực page cache?
15. Vì sao phải đo cả hit, miss, cache nóng và cache lạnh?

Khi chọn index, hãy bắt đầu từ pattern tra cứu và giới hạn bộ nhớ. Từ đó chọn mức metadata cần lưu, số record có thể chấp nhận phải scan và cách giữ index khớp với generation dữ liệu trên đĩa.
