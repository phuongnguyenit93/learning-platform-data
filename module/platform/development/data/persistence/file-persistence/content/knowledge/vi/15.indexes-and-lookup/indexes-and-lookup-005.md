# Tra cứu theo khóa, theo khoảng và theo thứ tự

Khi dữ liệu được lưu trong tệp, cách đơn giản nhất để tìm một bản ghi là đọc tuần tự từ đầu đến cuối và so sánh khóa. Cách này dễ triển khai nhưng chi phí tăng theo số bản ghi: nếu có hàng triệu record, một lần tìm theo ID có thể phải đọc gần như toàn bộ tệp. Chỉ mục (*index*) bổ sung thông tin về vị trí hoặc thứ tự của record để ứng dụng tìm nhanh hơn mà không phải quét mọi byte.

Ba kiểu truy vấn phổ biến có đặc điểm khác nhau:

- **Tra cứu theo khóa chính xác (*exact-key lookup*):** tìm record có khóa bằng một giá trị, ví dụ `accountId = 42`.
- **Tra cứu theo khoảng (*range lookup*):** tìm các record có khóa nằm trong một khoảng, ví dụ `100 <= timestamp < 200`.
- **Tra cứu theo thứ tự (*ordered traversal*):** duyệt record theo khóa tăng/giảm dần, hoặc theo nhiều trường đã định nghĩa, ví dụ danh sách hóa đơn mới nhất trước.

Một hash index phù hợp với khóa chính xác nhưng không hỗ trợ range hay thứ tự tự nhiên. Một sorted index hoặc B-tree/B+ tree hỗ trợ cả ba kiểu truy vấn. Sparse index có thể giảm bộ nhớ khi dữ liệu đã được sắp xếp và có thể quét block sau khi định vị gần đúng. Chọn cấu trúc dựa trên workload đọc/ghi, kích thước dữ liệu và yêu cầu về thứ tự.

Trong Java, `Path`, `Files` và `FileChannel` đảm nhiệm thao tác tệp; cấu trúc index quyết định cách tìm khóa và offset. Index thường lưu khóa, segment, offset, length, sequence và generation. Khi đọc record, ứng dụng vẫn phải kiểm tra phạm vi offset, framing, checksum và khóa bên trong record để phát hiện index lỗi thời hoặc hỏng.

## 1. Ba kiểu truy vấn và yêu cầu của chúng

| Kiểu truy vấn | Ví dụ | Cấu trúc phù hợp | Điều cần xác định |
|---|---|---|---|
| Khóa chính xác | `id = 42` | Hash index, B-tree, sorted index | Khóa duy nhất hay có nhiều record cùng khóa? |
| Khoảng | `100 <= score < 200` | B-tree/B+ tree, sorted index, sparse index + scan | Biên inclusive/exclusive và comparator |
| Theo thứ tự | `ORDER BY timestamp, id` | B+ tree, sorted index, sorted runs | Thứ tự ổn định và tie-breaker |

Một yêu cầu truy vấn cần mô tả rõ:

- Trường hoặc tuple trường được dùng làm khóa.
- Kiểu dữ liệu và quy tắc so sánh.
- Khóa có duy nhất không.
- Range có bao gồm hai biên hay không.
- Thứ tự tăng dần hay giảm dần.
- Giá trị null, chuỗi Unicode và giá trị trùng được xử lý ra sao.
- Có cần pagination hoặc giới hạn số kết quả không.
- Kết quả phải phản ánh snapshot tại thời điểm nào.

Nếu các quy tắc này không được đặc tả, writer và reader có thể sắp xếp cùng một dữ liệu theo hai cách khác nhau, dẫn đến lookup bỏ sót record hoặc range trả kết quả sai.

## 2. Tra cứu theo khóa chính xác

Exact-key lookup trả về record có khóa bằng giá trị tìm kiếm. Ví dụ, ứng dụng cần tải tài khoản `accountId = 42` mà không quét toàn bộ `accounts.log`.

Một index entry có thể ánh xạ:

```text
accountId -> segmentId, offset, length, sequence, revision
```

Quy trình tra cứu:

1. Chuẩn hóa khóa đầu vào theo schema.
2. Tìm khóa trong index.
3. Lấy segment, offset và length.
4. Kiểm tra generation/segment identity và giới hạn offset.
5. Đọc record bằng positional I/O.
6. Kiểm tra framing, checksum, khóa và revision bên trong record.
7. Trả kết quả nếu record khớp index entry.

Không trả payload chỉ vì offset đọc được. Nếu index `account-42` trỏ đến record có khóa `account-99`, đó là dấu hiệu index sai hoặc dữ liệu hỏng. Reader cần báo lỗi, đánh dấu index suspect hoặc fallback theo policy.

### Hash index

Hash index tính hash từ khóa rồi tìm bucket tương ứng. Nó thường phù hợp khi workload chủ yếu là `key = value` và không cần sắp xếp theo khóa.

Ưu điểm:

- Tra cứu trung bình gần (O(1)) trong điều kiện hash phân bố tốt.
- Không cần giữ thứ tự giữa các khóa.
- Hợp với lookup theo ID duy nhất.

Hạn chế:

- Không hỗ trợ trực tiếp range query theo thứ tự khóa.
- Không thể duyệt các khóa theo thứ tự tự nhiên nếu không sắp xếp thêm.
- Cần xử lý collision, resize, bucket overflow và cập nhật bền vững.
- Hash function và encoding khóa phải ổn định theo định dạng index.

Không dùng `Object.hashCode()` làm hash bền vững giữa các phiên bản ứng dụng nếu không có đặc tả ổn định. `hashCode()` chủ yếu phục vụ cấu trúc dữ liệu trong JVM; định dạng lưu trữ cần thuật toán và cách mã hóa khóa được chỉ định rõ.

## 3. Chỉ mục có thứ tự

Sorted index lưu entry theo thứ tự khóa. Khi index đã được sắp xếp, ứng dụng có thể tìm điểm bắt đầu bằng binary search rồi đọc tiếp các entry liền kề.

Ví dụ:

```text
accountId    segment    offset
--------------------------------
acct-001     seg-0      1200
acct-004     seg-0      1460
acct-010     seg-1       240
acct-021     seg-1       880
acct-035     seg-2       120
```

Exact lookup dùng binary search để tìm khóa. Range lookup tìm vị trí đầu tiên thỏa lower bound, sau đó đọc cho đến khi vượt upper bound. Ordered traversal bắt đầu ở đầu index hoặc tại một khóa cụ thể và đi theo thứ tự đã lưu.

Ưu điểm:

- Hỗ trợ exact lookup bằng binary search.
- Hỗ trợ range và ordered traversal tự nhiên.
- Có thể lưu thành các block liên tiếp để đọc tuần tự hiệu quả.
- Dễ kiểm tra thứ tự khi rebuild.

Hạn chế:

- Chèn một entry vào mảng đã sắp xếp có thể cần dịch chuyển nhiều entry.
- Cập nhật giữa tệp có thể gây ghi nhiều block hoặc tạo page split nếu cấu trúc phân trang.
- Cần comparator ổn định và quy tắc tie-breaker.

Sorted index phù hợp với dữ liệu ít thay đổi, được tạo theo batch hoặc có thể rebuild định kỳ. Với workload cập nhật ngẫu nhiên liên tục, B-tree/B+ tree thường phù hợp hơn.

## 4. B-tree và B+ tree

B-tree tổ chức khóa thành các node có nhiều nhánh, giúp giảm số lần đọc page so với binary tree thuần. B+ tree thường lưu các khóa và con trỏ đến child page trong node nội bộ; record pointer hoặc data entry nằm ở leaf. Các leaf thường được liên kết để duyệt tuần tự theo thứ tự.

```text
                    [ 20 | 50 ]
                   /     |     \
                  /      |      \
          [5, 10, 15] [25, 30, 40] [55, 70, 90]
                <------ leaf links ------>
```

Đây là sơ đồ khái niệm; node thực tế chứa page ID, separator keys, checksum, generation và metadata khác.

B+ tree hỗ trợ:

- Exact lookup: đi từ root qua các separator đến leaf chứa khóa.
- Range lookup: tìm leaf đầu tiên rồi đi qua các leaf kế tiếp.
- Ordered traversal: duyệt leaf theo liên kết hoặc thứ tự page.
- Insert/update: sửa leaf và có thể split page khi đầy.
- Delete: xóa entry, có thể merge hoặc rebalance page theo thuật toán.

Độ sâu thường tăng chậm theo số entry vì mỗi node có nhiều child. Với tệp trên đĩa, B+ tree tận dụng page/block để giảm random I/O. Tuy nhiên, tự triển khai B+ tree đòi hỏi xử lý page split, crash giữa cập nhật nhiều page, free list, checksum và recovery. Nếu mục tiêu học tập hoặc dữ liệu nhỏ, sorted index hoặc sparse index dễ triển khai và kiểm thử hơn.

## 5. Sparse index

Sparse index chỉ lưu một số khóa đại diện, thường là khóa đầu tiên của mỗi block dữ liệu đã sắp xếp. Khi tìm khóa, ứng dụng tìm block gần đúng trong sparse index rồi scan trong block đó.

Ví dụ mỗi block có khoảng 100 record:

```text
Data blocks (sorted by key)
  Block 0: key 0001 ... 0098
  Block 1: key 0100 ... 0199
  Block 2: key 0201 ... 0299
  Block 3: key 0300 ... 0399

Sparse index
  0001 -> block 0
  0100 -> block 1
  0201 -> block 2
  0300 -> block 3
```

Để tìm `key = 0240`, tìm khóa đại diện lớn nhất không vượt quá 0240, tức `0201`, rồi scan block 2. Nếu block có giới hạn số byte hoặc record, scan chỉ đọc một vùng nhỏ thay vì toàn bộ data file.

Sparse index giảm kích thước index và phù hợp với data file bất biến hoặc segment đã sắp xếp. Đổi lại, lookup cần thêm một lần scan trong block. Khi block quá lớn, latency tăng; khi block quá nhỏ, sparse index lớn hơn. Kích thước block cần được chọn dựa trên kích thước record, cache và workload.

## 6. Tìm lower bound bằng binary search

Range query cần tìm vị trí đầu tiên có khóa lớn hơn hoặc bằng lower bound (hoặc lớn hơn nếu biên exclusive). Với sorted array, binary search có thể trả về vị trí insertion point.

```java
static int lowerBound(long[] keys, long target) {
    int low = 0;
    int high = keys.length;

    while (low < high) {
        int mid = low + (high - low) / 2;
        if (keys[mid] < target) {
            low = mid + 1;
        } else {
            high = mid;
        }
    }
    return low;
}
```

Kết quả là chỉ số đầu tiên có `keys[index] >= target`, hoặc `keys.length` nếu không có khóa nào đủ lớn. Độ phức tạp tìm điểm bắt đầu là (O(\log n)). Sau đó, nếu có `k` kết quả liên tiếp, việc duyệt tốn (O(k)), tổng cộng (O(\log n + k)) khi đọc index trong bộ nhớ.

Đối với tệp, cùng thuật toán có thể thực hiện trên page hoặc sparse index. Mỗi bước cần đọc page chứa phần tử giữa; B+ tree giảm số page phải truy cập và tận dụng cache.

## 7. Range query và biên inclusive/exclusive

Một range cần mô tả rõ hai biên:

| Biểu thức | Ý nghĩa |
|---|---|
| `[a, b]` | `a <= key <= b` |
| `[a, b)` | `a <= key < b` |
| `(a, b]` | `a < key <= b` |
| `(a, b)` | `a < key < b` |

Với thời gian, khoảng nửa mở `[start, end)` thường dễ ghép liên tiếp: một ngày là từ đầu ngày đến trước đầu ngày kế tiếp, không cần tính “giây cuối cùng” của ngày. Với số nguyên hoặc ID, lựa chọn biên phụ thuộc API nhưng phải nhất quán.

Nếu index có nhiều record cùng một khóa, lower bound phải tìm record đầu tiên trong nhóm đó. Upper bound phải dừng sau record cuối thuộc khoảng. Có thể dùng composite key `(businessKey, sequence)` để phân biệt các phiên bản cùng khóa.

## 8. Ví dụ Java với `NavigableMap`

`NavigableMap` minh họa rõ các thao tác exact, range và ordered traversal trong bộ nhớ. Nó không phải index bền vững trên đĩa, nhưng giúp kiểm tra semantics trước khi triển khai cấu trúc file-backed.

```java
import java.util.List;
import java.util.NavigableMap;
import java.util.TreeMap;

record IndexEntry(String segment, long offset, int length,
                  long sequence, long revision) {}

NavigableMap<String, List<IndexEntry>> index = new TreeMap<>();

// Exact-key lookup
List<IndexEntry> exact = index.get("acct-010");

// Range [acct-010, acct-030)
NavigableMap<String, List<IndexEntry>> range =
        index.subMap("acct-010", true, "acct-030", false);

// Ordered traversal, descending
for (var entry : index.descendingMap().entrySet()) {
    System.out.println(entry.getKey() + " -> " + entry.getValue());
}
```

`TreeMap` giữ thứ tự theo comparator và hỗ trợ range view. Range view phản ánh map gốc; nếu map bị cập nhật đồng thời, cần đồng bộ hoặc dùng snapshot phù hợp. Trong file store, cấu trúc tương đương có thể là B+ tree hoặc sorted pages; không thể dùng `TreeMap` như bằng chứng rằng dữ liệu trên đĩa đã bền vững.

## 9. Composite key cho truy vấn nhiều trường

Một index có thể sắp xếp theo nhiều trường, ví dụ:

```sql
ORDER BY customerId ASC, createdAt DESC, invoiceId ASC
```

Composite key cần quy định thứ tự từng thành phần và tie-breaker. Ví dụ tuple:

```text
(customerId, createdAtDescending, invoiceId)
```

Nếu chỉ index `customerId`, ứng dụng vẫn phải sort các invoice của từng customer theo `createdAt`. Nếu index composite đúng thứ tự, có thể tìm range của một customer rồi duyệt sẵn theo thời gian.

Một composite key trên đĩa cần encoding không nhập nhằng. Không nên nối chuỗi tùy tiện bằng dấu `|` nếu thành phần có thể chứa ký tự đó. Có thể dùng length-prefix, escaping có đặc tả hoặc binary tuple với trường độ dài cố định/biến đổi.

Comparator của composite key phải xử lý null, kiểu dữ liệu, chiều tăng/giảm và tie-breaker. Nếu comparator không tạo ra thứ tự toàn phần, các record có thể đổi thứ tự giữa các lần rebuild.

## 10. Quy tắc sắp xếp chuỗi và Unicode

Sắp xếp chuỗi không đơn giản là so sánh byte tùy ý. Có nhiều khái niệm:

- So sánh theo mã Unicode/code unit.
- So sánh theo locale, ví dụ thứ tự chữ cái tiếng Việt.
- So sánh không phân biệt hoa/thường.
- Chuẩn hóa Unicode trước khi so sánh.
- So sánh byte UTF-8 theo thứ tự unsigned lexicographic.

Các cách này có thể cho kết quả khác nhau. `String.compareTo()` của Java so sánh chuỗi theo giá trị UTF-16 code unit; nó không phải collation theo ngôn ngữ. Nếu ứng dụng cần thứ tự theo locale, phải chọn `Collator` và phiên bản/quy tắc collation cụ thể. Lưu ý `Collator` có thể phụ thuộc JDK/locale data; index đã tạo có thể cần rebuild khi quy tắc collation thay đổi.

Nếu lưu khóa UTF-8 trong index nhị phân, đừng giả định thứ tự byte luôn giống `String.compareTo()` hoặc thứ tự locale. Hãy chọn một comparator duy nhất, triển khai tương đương ở writer và reader, rồi kiểm thử các trường hợp Unicode, dấu tiếng Việt, chữ hoa/thường và dạng Unicode tổ hợp.

## 11. Encoding số để giữ thứ tự trên byte

Nếu index so sánh byte trực tiếp, cách encode số phải bảo toàn thứ tự số học. Với số nguyên không âm big-endian có độ dài cố định, thứ tự byte lexicographic tương ứng thứ tự số. Nhưng với số nguyên signed, byte biểu diễn hai bù không tự giữ thứ tự số học khi so sánh unsigned byte.

Với `long` signed, một cách biến đổi để sắp xếp byte big-endian là đảo bit dấu trước khi ghi:

```java
static long sortableLong(long value) {
    return value ^ Long.MIN_VALUE;
}
```

Sau đó ghi giá trị đã biến đổi thành 8 byte big-endian và so sánh byte theo unsigned lexicographic. Reader phải đảo phép biến đổi bằng XOR với `Long.MIN_VALUE`. Writer và reader phải dùng cùng quy tắc.

Với số thực, thứ tự IEEE 754 chứa các trường hợp như số âm, `-0.0`, `+0.0`, NaN và nhiều biểu diễn NaN. Không nên dùng raw bit làm sortable key nếu chưa đặc tả phép biến đổi và cách xử lý các giá trị đặc biệt. Với dữ liệu cần thứ tự chính xác, cân nhắc số nguyên theo đơn vị nhỏ nhất hoặc một encoding sortable đã được kiểm thử.

## 12. Duplicate key và non-unique index

Không phải mọi index đều ánh xạ một khóa đến đúng một record. Ví dụ nhiều đơn hàng có cùng `customerId`. Có vài cách biểu diễn:

- `key -> list of record pointers`.
- Composite key `(customerId, orderId)`.
- Một posting list chứa các offset đã sắp xếp.
- B+ tree cho phép duplicate key với tie-breaker nội bộ.

Nếu dùng `key -> list`, list cần thứ tự ổn định, ví dụ sequence tăng dần. Nếu list lớn, không lưu toàn bộ trong một entry; dùng posting pages hoặc continuation blocks.

Exact lookup khi đó trả về tất cả record cùng key hoặc một record theo quy tắc cụ thể như revision mới nhất. Range query phải xác định thứ tự trong nhóm duplicate. Không để kết quả phụ thuộc thứ tự insert ngẫu nhiên của map.

## 13. Đọc record theo offset an toàn

Index thường lưu `offset` và `length`. Trước khi đọc, phải xác minh:

- `offset >= 0` và `length` nằm trong giới hạn schema.
- `offset <= fileSize`.
- `length <= fileSize - offset` để tránh overflow.
- Segment ID/generation khớp với index entry.
- Record framing và checksum hợp lệ.
- Key và sequence trong record khớp entry.

Ví dụ positional read đầy đủ:

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void readFullyAt(FileChannel channel, ByteBuffer buffer, long offset)
        throws IOException {
    if (offset < 0) {
        throw new IllegalArgumentException("Negative offset");
    }

    long position = offset;
    int zeroReads = 0;
    while (buffer.hasRemaining()) {
        int count = channel.read(buffer, position);
        if (count < 0) {
            throw new EOFException("Record is truncated");
        }
        if (count == 0) {
            if (++zeroReads > 16) {
                throw new IOException("Read made no progress");
            }
            Thread.yield();
            continue;
        }
        zeroReads = 0;
        position += count;
    }
}
```

`FileChannel.read(buffer, position)` không thay đổi vị trí dùng chung của channel. Điều này hữu ích khi nhiều reader đọc các offset khác nhau, nhưng không tự tạo snapshot nhất quán nếu writer đang thay đổi tệp. Cần khóa, immutable segment hoặc generation/manifest để đảm bảo reader nhìn một phiên bản ổn định.

## 14. Range query trên sparse index

Giả sử sparse index chứa khóa đầu mỗi block và offset của block. Để tìm lower bound `target`:

1. Binary search sparse keys.
2. Chọn entry có key lớn nhất không vượt quá target.
3. Nếu target nhỏ hơn key đầu tiên, bắt đầu từ block đầu.
4. Đọc block và scan record đến khi gặp key thỏa lower bound.
5. Tiếp tục sang block kế tiếp cho đến khi vượt upper bound.

Ví dụ tìm `[K120, K175)`:

```text
Sparse keys: K000 -> block 0
             K050 -> block 1
             K100 -> block 2
             K150 -> block 3
             K200 -> block 4

Start at block 2 (K100), scan from K120,
continue through block 3, stop before K175.
```

Chi phí xấp xỉ (O(\log m + b + k)), trong đó `m` là số sparse entry, `b` là số record phải scan để đến lower bound và `k` là số kết quả. Sparse index hoạt động tốt khi block có kích thước tương đối ổn định và dữ liệu được sắp xếp theo đúng comparator.

## 15. Pagination theo thứ tự

Với ordered query, có hai cách pagination thường gặp:

### Offset pagination

Bỏ qua `offset` record đầu rồi lấy `limit` record tiếp theo. Cách này dễ hiểu nhưng trang sâu có thể phải duyệt nhiều entry. Nếu dữ liệu thay đổi giữa hai request, record có thể bị lặp hoặc bỏ qua vì vị trí thứ tự đã dịch chuyển.

### Keyset pagination

Lưu khóa cuối của trang trước làm cursor. Trang kế tiếp tìm record lớn hơn cursor theo comparator và tiếp tục lấy `limit` record.

Ví dụ query theo `(createdAt, invoiceId)`:

```text
WHERE (createdAt, invoiceId) > (lastCreatedAt, lastInvoiceId)
ORDER BY createdAt ASC, invoiceId ASC
LIMIT 50
```

Keyset pagination hiệu quả hơn với index có thứ tự và ít bị ảnh hưởng bởi việc chèn record trước cursor. Cursor phải chứa toàn bộ composite key để xử lý trường hợp nhiều record có cùng `createdAt`. Nếu cần pagination nhất quán qua nhiều request khi dữ liệu thay đổi, cursor còn phải gắn với snapshot/generation hoặc sequence watermark.

## 16. Duyệt tăng dần và giảm dần

Ordered traversal có thể đi theo chiều tăng hoặc giảm:

- B+ tree: tìm leaf đầu/cuối rồi đi theo leaf links theo chiều phù hợp.
- Sorted index: đọc entry từ đầu đến cuối hoặc cuối về đầu nếu layout hỗ trợ.
- Sparse index: tìm block bắt đầu rồi scan các block theo chiều tăng; chiều giảm cần entry và offset trong block để tìm điểm bắt đầu phù hợp.

Nếu cần duyệt giảm dần thường xuyên, hãy thiết kế leaf links hai chiều hoặc giữ cách tìm predecessor hiệu quả. Nếu chỉ có forward links, duyệt ngược có thể phải đọc lại từ đầu hoặc giữ stack đường đi trong cây.

Thứ tự kết quả cần ổn định. Nếu hai record có cùng khóa sắp xếp, thêm tie-breaker như primary key hoặc sequence. Nếu không, thứ tự của các record bằng nhau có thể thay đổi giữa lần rebuild và pagination.

## 17. Chọn cấu trúc index theo workload

| Workload | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Exact lookup, ít range | Hash index | Tìm khóa nhanh, không cần thứ tự |
| Exact + range + ordered traversal | B+ tree hoặc sorted index | Một cấu trúc phục vụ cả ba |
| Data segment bất biến, tạo theo batch | Sorted index + binary search | Dễ tạo và đọc, không cần insert ngẫu nhiên |
| Segment lớn, muốn index nhỏ | Sparse index | Chỉ lưu key đại diện theo block |
| Nhiều cập nhật ngẫu nhiên | B+ tree hoặc LSM-style structure | Hỗ trợ update và page/block management |
| Nhiều duplicate theo một khóa | Posting list hoặc composite key | Biểu diễn nhóm record rõ ràng |
| Duyệt theo nhiều trường | Composite ordered index | Hạn chế sort lại ở runtime |

Không có một index tối ưu cho mọi workload. Có thể duy trì nhiều index nếu mỗi index phục vụ truy vấn quan trọng, nhưng mỗi index bổ sung làm tăng chi phí ghi, dung lượng, compaction và recovery.

## 18. Index và data phải cùng generation

Offset chỉ có ý nghĩa trong segment/generation đã tạo ra nó. Khi compaction di chuyển record sang segment mới, offset thay đổi. Index cũ có thể trỏ đến một record khác hoặc vượt EOF.

Một index entry nên gắn `segmentId` hoặc `generation`. Manifest có thể công bố cặp data/index tương ứng:

```text
CURRENT:
  generation = 12
  data = data-12.seg
  index = index-12.idx
  lastSequence = 9800
```

Reader đọc manifest một lần, mở đúng cặp tệp và giữ cùng generation trong suốt truy vấn. Không đọc manifest hai lần rồi trộn data generation 12 với index generation 13.

Quy trình compaction tạo data và index generation mới, xác minh mọi entry, force và publish manifest. Chỉ xóa generation cũ khi không còn reader, backup hoặc recovery cần dùng.

## 19. Đồng bộ index và dữ liệu khi ghi

Nếu data log là nguồn chuẩn, thứ tự thường là:

1. Append record vào data log.
2. Ghi đủ framing/payload/checksum.
3. Commit và force theo durability policy.
4. Cập nhật index delta với cùng sequence và offset.
5. Force index delta hoặc công bố index snapshot.
6. Tiến `indexAppliedSequence` sau khi entry đã được xác minh.

Nếu crash sau bước 3, data đã commit nhưng index có thể stale. Startup replay data sau watermark của index. Nếu crash giữa index delta và checkpoint, delta có thể được áp dụng lại; thao tác apply cần idempotent theo sequence/revision.

Không ghi index trước data commit nếu điều đó có thể làm index trỏ đến record chưa tồn tại. Nếu index được cập nhật trước trong bộ nhớ, entry chỉ được coi là pending và không phục vụ reader cho đến khi data commit.

## 20. Đọc nhất quán khi có writer đồng thời

Reader có thể lấy index entry trong khi writer đang append record mới hoặc compaction đang thay generation. Một số chính sách:

- **Immutable segments:** writer chỉ append segment hiện tại; segment đã đóng không đổi.
- **Snapshot/generation pinning:** reader chọn generation tại đầu truy vấn và dùng đến hết.
- **Read lock:** reader giữ shared coordination lock trong lúc lấy entry và đọc record.
- **Optimistic validation:** đọc generation/version trước và sau lookup; nếu thay đổi thì retry.

Với snapshot/manifest, cách dễ kiểm soát là pin generation: reader mở manifest một lần, sau đó không trộn tệp từ generation khác. Nếu tệp có thể bị xóa khi reader đang mở, cần reference count/lease hoặc retention đủ dài để bảo vệ reader đang hoạt động.

`FileChannel` positional read hỗ trợ nhiều reader đọc các vùng khác nhau mà không tranh chấp vị trí chung, nhưng không thay thế khóa hoặc generation protocol.

## 21. Kiểm thử exact, range và ordered lookup

Kiểm thử cần xác minh cả kết quả lẫn ranh giới:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Exact key tồn tại | Trả đúng record, key trong payload khớp index |
| Exact key không tồn tại | Trả not found, không đọc offset mặc định |
| Duplicate key | Trả đủ nhóm hoặc record theo policy đã định |
| Lower bound inclusive | Bao gồm record có key bằng lower bound |
| Lower bound exclusive | Bỏ record bằng lower bound |
| Upper bound inclusive/exclusive | Dừng đúng tại biên |
| Range rỗng | Trả danh sách rỗng |
| Range không có lower/upper | Xử lý unbounded theo API |
| Ordered ascending/descending | Thứ tự ổn định, có tie-breaker |
| Unicode và case | Comparator nhất quán với index đã lưu |
| Signed numeric key | Thứ tự byte khớp thứ tự số theo encoding |
| Offset vượt EOF hoặc length tràn | Từ chối trước khi đọc |
| Index trỏ sai key | Báo corruption hoặc fallback theo policy |
| Generation mismatch | Không trộn data và index khác generation |
| Pagination khi có insert | Cursor/snapshot cho kết quả theo hợp đồng |
| Compaction | Index mới trỏ đúng record ở generation mới |

Nên có test đối chiếu: tạo tập dữ liệu chuẩn trong bộ nhớ, sort bằng comparator chuẩn, chạy exact/range/ordered query qua index file-backed rồi so sánh kết quả. Với range, sinh ngẫu nhiên lower/upper bounds và kiểm tra cả biên inclusive/exclusive.

## 22. Đo hiệu năng đúng cách

Đo riêng từng loại truy vấn:

- Exact lookup: hit/miss, random key và hot key.
- Range lookup: khoảng hẹp/rộng, ít/nhiều kết quả.
- Ordered traversal: đọc một phần hay toàn bộ index.
- Pagination: trang đầu và trang sâu.
- Cold cache và warm cache.
- Chi phí cập nhật index khi append/compaction.

Ghi nhận latency p50/p95/p99, số page/block đọc, số random I/O, byte đọc, CPU parse, cache hit rate và chi phí duy trì index. Một hash index có thể nhanh với exact lookup nhưng không đáp ứng range. B+ tree có thể chậm hơn hash ở một lookup đơn nhưng tổng thể tốt hơn khi ứng dụng thường xuyên range và ordered traversal.

Không chỉ đo trên index đã nằm trong RAM. Với file persistence, mục tiêu là hiểu số lần truy cập storage và hành vi cache khi dữ liệu lớn hơn bộ nhớ.

## 23. Checklist thiết kế

Trước khi triển khai index, hãy xác nhận:

- Workload cần exact, range, ordered hay kết hợp?
- Khóa duy nhất hay có duplicate?
- Comparator, collation, null và tie-breaker đã được đặc tả chưa?
- Encoding byte có giữ thứ tự của kiểu dữ liệu không?
- Range dùng biên inclusive/exclusive nào?
- Index entry có segment, offset, length, sequence và generation không?
- Reader có kiểm tra offset/length trước khi cấp phát hoặc đọc không?
- Record payload có được xác minh key và checksum sau lookup không?
- Data và index có cùng generation không?
- Index stale/ahead được phát hiện và phục hồi thế nào?
- Pagination có cursor ổn định và snapshot watermark khi cần không?
- Compaction có tạo lại offset và publish index cùng manifest không?
- Có kiểm thử Unicode, duplicate, range boundary và crash không?
- Có benchmark theo I/O thực tế và workload production không?

Exact-key lookup cần một cấu trúc ánh xạ khóa đến record pointer; hash index thường phù hợp khi không cần thứ tự. Range query và ordered traversal cần index có thứ tự như sorted index hoặc B+ tree; sparse index giảm kích thước bằng cách định vị block rồi scan. Dù chọn cấu trúc nào, comparator và encoding phải ổn định, offset phải gắn với generation, và reader phải xác minh record thực tế. Khi các quy tắc đó được thiết kế cùng giao thức ghi, checkpoint và compaction, index có thể tăng tốc truy vấn mà vẫn phục hồi được khi dữ liệu hoặc chỉ mục bị cập nhật dở.
