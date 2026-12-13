# Đo kích thước tập dữ liệu thực thay vì chỉ đếm số bản ghi

“Ứng dụng chỉ có một triệu bản ghi, sao lại sử dụng gần hết bộ nhớ?” là câu hỏi thường xuất hiện khi dữ liệu tăng nhanh. Vấn đề nằm ở giả định **số bản ghi đủ để dự đoán lượng RAM**. Trên thực tế, một bản ghi có thể chỉ chứa vài số nguyên, hoặc chứa chuỗi dài, danh sách, bản đồ, tham chiếu tới những object khác và nhiều vùng nhớ tạm được tạo trong quá trình xử lý. Ngay cả với cùng một schema, dữ liệu thực tế khác nhau cũng có thể tiêu thụ lượng bộ nhớ rất khác.

Tư duy **Data-Oriented Design** bắt đầu bằng câu hỏi: *phép xử lý nào đọc những trường nào, dữ liệu thực sự chiếm bao nhiêu byte, sống trong bao lâu và được đặt ở đâu?* Thay vì chỉ theo dõi `recordCount`, ta cần phân biệt **logical payload**, **dung lượng giữ sống**, **kích thước các vùng nhớ được cấp phát**, **mức sử dụng đỉnh**, **tốc độ cấp phát**, **working set** và **chi phí di chuyển dữ liệu**.

Bài thuộc chương **Quản lý bộ nhớ** trong module **DATA_ORIENTED_PROGRAMMING**. Theo mục tiêu của module, việc đo dữ liệu thực giúp lựa chọn hợp đồng dữ liệu, kiểm soát mutation, tách xử lý khỏi biểu diễn dữ liệu, đồng thời đánh giá bố trí bộ nhớ, locality, ECS, batching và SIMD dựa trên bằng chứng. **Mục tiêu không phải làm tất cả dữ liệu nhỏ nhất**, mà là chọn biểu diễn đúng, dễ kiểm thử và đáp ứng ngân sách bộ nhớ cùng mục tiêu thời gian.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao hai tập dữ liệu **cùng số bản ghi** có thể khác nhau hàng lần về dung lượng thực.
2. Phân biệt **payload, shallow size, retained size, live set, heap used, RSS, off-heap/native memory, peak memory và working set**.
3. Tính **ngân sách byte sơ bộ** từ trường dữ liệu, độ dài biến thiên, cấu trúc lưu và số bản sao tồn tại đồng thời.
4. Nhận biết chi phí của **object headers, references, padding, collection capacity, encoding, boxing, index và metadata**.
5. Dùng một số phương pháp đo trên **JVM** và **Node.js**, hiểu giới hạn của từng loại phép đo.
6. So sánh **AoS, SoA, packed/columnar, hot/cold split, lazy load, streaming và batching** theo nhu cầu sử dụng.
7. Thiết kế thí nghiệm để tránh ngộ nhận do GC, JIT, cache, kiểu dữ liệu, dữ liệu trùng lặp hoặc bản sao tạm.
8. Bảo vệ tính đúng khi thay layout: ID, đơn vị, `null`, sai số, ownership và lifecycle.

## 2. Vì sao “một triệu bản ghi” là thông tin chưa đủ?

Xét ba tập dữ liệu đều có **1.000.000 bản ghi**:

| Tập dữ liệu | Mỗi bản ghi mô tả | Điều cần biết trước khi ước lượng RAM |
| --- | --- | --- |
| A — cảm biến | `id`, `temperature`, `status` | Kiểu số, bố trí theo mảng hay object, dung lượng phần tử và buffer. |
| B — sản phẩm | `id`, `name`, `description`, danh sách nhãn | Độ dài từng chuỗi, encoding, danh sách, số phần tử, index và chuỗi dùng chung. |
| C — giao dịch | `id`, `timestamp`, `amount`, `metadata`, quan hệ khách hàng | Dữ liệu có được copy không, metadata chứa gì, references, transaction cache và retained graph. |

Tập A có thể được lưu trong vài cột primitive tương đối gọn. Tập B có thể bị chi phối bởi **văn bản có độ dài biến thiên**. Tập C có thể giữ sống những **object graph** lớn hơn dữ liệu riêng từng giao dịch.

Vì vậy hai số nên được phân biệt ngay từ đầu:

\[
\text{Số bản ghi} = N,\qquad
\text{Dung lượng thực tế} \ne N \times \text{một hằng số tùy đoán}.
\]

Ta chỉ có thể dùng một hằng số “byte/bản ghi” sau khi đã **định nghĩa đơn vị cần đo** và kiểm chứng giá trị trung bình trên dữ liệu đại diện.

### Ví dụ cùng schema nhưng nội dung khác nhau

Giả sử mỗi bản ghi có trường `message` và:

- 90% bản ghi có message dài 12 byte khi mã hóa UTF-8.
- 10% bản ghi có message dài 600 byte khi mã hóa UTF-8.

Số byte UTF-8 trung bình cho message là:

\[
\overline{B}_{message}
=0.9\times12+0.1\times600
=70.8\text{ byte/bản ghi}.
\]

Một triệu message như vậy có tổng **70.800.000 byte nội dung mã hóa** (khoảng 67,5 MiB), **chưa gồm** object string trong RAM, tham chiếu, index, list, encoding nội bộ, buffer và các bản sao.

Nếu chỉ lấy “12 byte cho message mẫu” rồi nhân một triệu, dự toán thấp hơn thực tế rất nhiều. Không cần tăng record count để mức sử dụng bộ nhớ tăng mạnh; chỉ cần **phân bố độ dài trường** thay đổi.

## 3. Đầu tiên phải hỏi: đang đo loại “kích thước” nào?

Không có một con số duy nhất gọi là “dung lượng tập dữ liệu” đúng cho mọi câu hỏi.

| Khái niệm | Nó trả lời | Không nên suy ra |
| --- | --- | --- |
| **Logical payload** | Dữ liệu nghiệp vụ thực sự cần biểu diễn chứa bao nhiêu byte theo một định dạng đã quy định? | Không bằng kích thước object trong heap. |
| **Serialized size** | Khi ghi file/gửi mạng, dữ liệu được mã hóa thành bao nhiêu byte? | Không bằng RAM sau khi parse hoặc giải nén. |
| **Shallow size** | Bản thân một object chiếm bao nhiêu byte, không tính các object nó trỏ tới? | Không bằng cả đồ thị dữ liệu. |
| **Retained size** | Bao nhiêu bộ nhớ sẽ trở nên có thể thu hồi nếu một object và phần đồ thị chỉ được giữ qua nó không còn reachable? | Không phải tổng đơn giản của mọi kích thước child. |
| **Live set** | Tại một thời điểm, tập object/buffer còn được giữ sống có quy mô bao nhiêu? | Không phản ánh mọi cấp phát đã xảy ra. |
| **Heap used** | Runtime đang dùng bao nhiêu bộ nhớ trong vùng heap được quản lý? | Không bao gồm đầy đủ bộ nhớ native/direct và RSS. |
| **RSS (resident set size)** | Khoảng bao nhiêu trang bộ nhớ vật lý đang resident thuộc tiến trình? | Không bằng dung lượng dữ liệu logic; có thể gồm trang chia sẻ. |
| **Peak memory** | Mức bộ nhớ cao nhất trong một khoảng hoạt động, ví dụ khi import hoặc compact? | Không bằng số đo sau khi mọi bước đã kết thúc. |
| **Allocation rate** | Chương trình cấp phát bao nhiêu byte trên mỗi giây/tick/request? | Không phải dung lượng giữ sống; có thể tạo áp lực GC dù live set nhỏ. |
| **Working set** | Trong giai đoạn xét, những vùng dữ liệu nào thực sự được truy cập và có ích trong cache/RAM? | Không nhất thiết toàn bộ dữ liệu đã được nạp. |

Ví dụ một hệ có **300 MiB dữ liệu giữ sống**, nhưng mỗi request chỉ đọc **20 MiB dữ liệu nóng**: tối ưu tính cục bộ có thể tập trung vào 20 MiB, còn yêu cầu tránh hết RAM phải xét cả 300 MiB và những bản sao tạm.

### Cần khai báo đơn vị đo

- `1 KB` thường được dùng theo thang **1.000 byte** trong một số ngữ cảnh.
- `1 KiB = 1.024 byte`.
- `1 MB = 1.000.000 byte`.
- `1 MiB = 1.048.576 byte`.

Khi so biểu đồ hoặc ngân sách, nên ghi rõ **byte**, **MB** hay **MiB**. Một triệu byte không bằng một MiB. Số byte là đơn vị thuận lợi nhất để đo và so sánh bằng chương trình.

## 4. Mô hình bộ nhớ nhiều lớp

Một pipeline thường chứa nhiều dạng biểu diễn của **cùng một dữ liệu**:

~~~mermaid
flowchart LR
    A["Bytes ngoài: JSON, file, message"] --> B["Input buffer"]
    B --> C["Parsed objects / strings"]
    C --> D["Validated domain data"]
    D --> E["Processing batch / columns"]
    E --> F["Results / projections"]
    F --> G["Output buffer / storage"]
~~~

Các vùng A–G không nhất thiết cùng tồn tại, nhưng **chúng có thể chồng lấp về vòng đời**. Khi đo ở cuối request, ta có thể không nhìn thấy đỉnh bộ nhớ lúc cả input JSON, object parse, buffer SoA và kết quả đều còn sống.

Một cách phân loại tổng quan:

~~~text
Tiến trình ứng dụng
├── Managed heap
│   ├── domain records / object graph
│   ├── collection internals và index
│   └── object wrapper của buffer
├── Native / off-heap
│   ├── direct buffers / external ArrayBuffers
│   ├── runtime, JIT, stacks, allocator metadata
│   └── các thư viện native
├── File-backed / memory-mapped pages
└── Code, shared libraries, stacks và những vùng khác
~~~

**Không cộng thẳng các số trong sơ đồ** nếu chúng được đo bằng những khái niệm có phần giao nhau. Ví dụ trong Node.js, số byte `arrayBuffers` đã nằm trong phạm vi `external`; cộng cả hai sẽ đếm trùng.

## 5. Mô hình dự toán từ dữ liệu đến RAM

Một ngân sách sơ bộ có thể viết:

\[
B_{\text{tổng}}
\approx
B_{\text{payload}}
+B_{\text{metadata}}
+B_{\text{references/headers}}
+B_{\text{capacity}}
+B_{\text{indexes}}
+B_{\text{temporary}}
+B_{\text{runtime}}.
\]

Đây là **mô hình phân tích**, không phải công thức byte-exact cho mọi ngôn ngữ. Một số khoản có thể trùng nhau tùy cách định nghĩa; khi lập bảng dự toán phải tách các khoản sao cho **không đếm hai lần**.

### 5.1. Payload cố định

Nếu một cột có `N` phần tử và mỗi phần tử `w` byte theo định dạng đã chọn:

\[
B_{\text{cột thô}}=N\times w.
\]

Ví dụ một triệu giá trị `float32` chiếm `4.000.000 byte` phần tử (xấp xỉ 3,81 MiB), **không kể** chi phí đối tượng quản lý mảng, căn chỉnh, allocator hay buffer dự phòng.

### 5.2. Trường có độ dài biến thiên

Nếu mỗi bản ghi có message dài `L_i` byte trong định dạng đang đo:

\[
B_{\text{nội dung chuỗi}}=\sum_{i=1}^{N} L_i.
\]

Không nên thay toàn bộ `L_i` bằng độ dài một bản ghi “điển hình”. Phải đo phân bố **trung bình, phân vị cao (p95/p99), giá trị lớn nhất** và tổng. Những bản ghi đuôi dài có thể chi phối memory peak hoặc làm một batch rất lệch kích thước.

### 5.3. Dung lượng được cấp phát khác số phần tử đang dùng

Một collection có **size = 700.000**, nhưng **capacity = 1.000.000** có thể giữ buffer đủ cho một triệu slot. Tỷ lệ `size/capacity` và chính sách tăng dung lượng ảnh hưởng footprint.

Với các container tăng trưởng động, cần biết:

- Phần tử đã sử dụng thực tế.
- Số slot được cấp phát.
- Slot trống có đang giữ tham chiếu tới object cũ không.
- Cơ chế shrink/compact có giải phóng vùng nhớ được mong đợi không.

`clear()` hoặc xóa các phần tử chưa chắc khiến RSS lập tức giảm: runtime/allocator có thể giữ vùng nhớ để tái sử dụng và GC hoạt động theo chính sách riêng.

## 6. Bài toán định lượng: một triệu tác nhân số học

Giả sử mỗi tác nhân có các trường:

| Trường | Biểu diễn vật lý giả định | Byte/phần tử |
| --- | --- | ---: |
| `id` | `uint32` | 4 |
| `x` | `float32` | 4 |
| `y` | `float32` | 4 |
| `vx` | `float32` | 4 |
| `vy` | `float32` | 4 |
| `health` | `uint16` | 2 |
| `mode` | `uint8` | 1 |
| **Tổng phần tử hữu ích** | | **23** |

Nếu dùng **bảy mảng primitive có đúng N phần tử**, payload danh nghĩa cho `N = 1.000.000` là:

\[
1{,}000{,}000\times(4+4+4+4+4+2+1)
=23{,}000{,}000\text{ byte}
\approx21.93\text{ MiB}.
\]

Điều kiện quan trọng: `id` thật sự nằm trong miền 32-bit unsigned; `health` nằm trong miền 0–65535; `mode` nằm trong số nhóm cho phép; **float32** đáp ứng yêu cầu sai số. Nếu các điều kiện đó không đúng, không được tự nén dữ liệu theo bảng.

### So với lưu theo object

Nếu cùng các trường được lưu bằng một object/record riêng cho mỗi tác nhân và một collection chứa một triệu tham chiếu, còn phát sinh:

- Header của mỗi object và căn chỉnh.
- Tham chiếu từ collection tới object.
- Padding nội bộ do cách đặt field.
- Collection backing storage và capacity dự phòng.
- Chi phí boxing nếu dùng wrapper number thay vì primitive trong một số cấu trúc.
- ID/name/metadata ngoài những trường số đã liệt kê.

**Không thể kết luận mỗi object Java chiếm một số byte cố định mà không kiểm tra cấu hình JVM và layout thực tế.** Kích thước header, reference, alignment, compressed pointers và tối ưu runtime có thể khác nhau. So sánh 23 MB payload với một con số object do đo thực nghiệm mới có ý nghĩa.

### Khi nào layout theo cột đáng giá?

Nếu mỗi frame chỉ đọc `x, y, vx, vy`, bốn cột này chứa:

\[
1{,}000{,}000\times4\times4
=16{,}000{,}000\text{ byte}
\approx15.26\text{ MiB}.
\]

Đó là **payload của những cột được đọc**, không phải lượng byte chính xác CPU chắc chắn truyền qua cache/memory. Ghi `x/y`, đường đi cache line, write allocation và những thao tác khác còn tác động tới băng thông thực.

Với `health` và `mode` hiếm đọc, tách dữ liệu nóng/lạnh có thể giảm working set của `MovementSystem` mà vẫn giữ hai trường kia để các system khác dùng khi cần.

## 7. Kích thước logic và kích thước vật lý của chuỗi

Các biểu diễn chuỗi khác nhau có thể tạo những kích thước khác nhau cho **cùng văn bản**.

| Điều đang đo | Ví dụ phương pháp | Ý nghĩa |
| --- | --- | --- |
| Độ dài ký tự theo quy tắc ứng dụng | Đếm code point/grapheme theo nhu cầu | Phục vụ giao diện, giới hạn số ký tự. |
| Dung lượng mã hóa UTF-8 | Đếm byte của chuỗi sau encode UTF-8 | Phục vụ truyền mạng, file, serialization. |
| Dung lượng string trên JVM | Heap profiler/heap dump và layout theo runtime | Bao gồm object/array/encoding nội bộ và mức chia sẻ. |
| Dung lượng string trong JS runtime | Heap snapshot/profiler của engine | Không suy ra trực tiếp từ `string.length` hay UTF-8 bytes. |

Ví dụ một chuỗi `"A"` dùng một byte khi mã hóa UTF-8, còn một emoji có thể dùng nhiều byte. Trong JavaScript, `"😀".length` là **2 UTF-16 code units**, không phải hai ký tự hiển thị độc lập hay hai byte UTF-8.

### Java: đo độ dài UTF-8, không nhầm với heap usage

~~~java
import java.nio.charset.StandardCharsets;

final class Utf8SizeDemo {
    static int wireSize(String value) {
        return value.getBytes(StandardCharsets.UTF_8).length;
    }

    public static void main(String[] args) {
        System.out.println(wireSize("A"));    // 1
        System.out.println(wireSize("😀"));   // 4
    }
}
~~~

`getBytes` tạo dữ liệu mã hóa và có thể cấp phát mảng mới; nếu cần thống kê khối lượng lớn, không nên đo từng chuỗi trong vòng nóng mà không tính overhead phép đo.

**Đây là số byte UTF-8**, không phải kích thước `String` trong heap. JVM hiện đại có nhiều cơ chế lưu String, chẳng hạn compact strings trong các triển khai phù hợp; chi phí thực phải được đo trên JVM đang chạy. Không có công thức “số ký tự nhân hai” đúng cho mọi trường hợp.

### JavaScript: đo kích thước mã hóa UTF-8

~~~javascript
const encoder = new TextEncoder();

function utf8Bytes(value) {
  return encoder.encode(value).byteLength;
}

console.log("A".length);           // 1 code unit
console.log(utf8Bytes("A"));       // 1 byte
console.log("😀".length);          // 2 code units
console.log(utf8Bytes("😀"));      // 4 byte
~~~

Trong quá trình phân tích dữ liệu, **đo các phân vị và tổng số byte mã hóa** có thể rất hữu ích cho ngân sách truyền dữ liệu. Nhưng không dùng nó như số byte chính xác của chuỗi khi đã được runtime parse và lưu trong heap.

## 8. Object graph: tính cùng dữ liệu nhiều lần hay bỏ sót?

Một bản ghi có thể tham chiếu tới các object khác:

~~~text
Root dataset
   ├── Order A ───> Customer 7 ───> Address
   ├── Order B ───> Customer 7 ───> Address
   └── Order C ───> Customer 8 ───> Address
~~~

Order A và Order B cùng tham chiếu **một Customer 7**. Nếu “đo sâu từng Order” bằng cách cộng mọi object reachable không xét chia sẻ, ta có thể **đếm Customer 7 hai lần**. Nếu chỉ cộng shallow size của Order, lại **bỏ sót** Customer, Address và các backing arrays.

### Ba góc nhìn khác nhau

**Shallow size:** chỉ bản thân Order A, không tính Customer.

**Reachable graph size:** tổng những object duy nhất có thể đi đến từ một root, tránh tính object chung hai lần khi duyệt toàn tập.

**Retained size:** bộ nhớ của các object mà một root đang **giữ sống độc quyền** qua quan hệ dominator. Nếu Customer 7 còn được giữ bởi một cache khác, xóa Order A không làm Customer 7 được thu hồi.

### Ví dụ vì sao retained size không cộng tuyến tính

Giả sử hai root đều trỏ tới cùng một object lớn `sharedCache`. Khi xóa riêng một root, `sharedCache` vẫn còn sống; khi xóa **cả hai**, cache có thể trở nên có thể thu hồi. Vì vậy:

\[
\operatorname{retained}(A)+\operatorname{retained}(B)
\ne\operatorname{retained}(\{A,B\})
\]

trong trường hợp tổng quát.

Heap snapshot kèm **dominator tree** thường có ích để trả lời “vì sao dữ liệu vẫn còn được giữ?” hơn là chỉ đếm số lượng object thuộc một lớp.

## 9. Các khoản overhead dễ bị bỏ qua

| Khoản | Minh họa | Cách kiểm tra |
| --- | --- | --- |
| **Header/căn chỉnh** | Một triệu object nhỏ có một triệu object headers. | Profiler/JOL/heap snapshot phù hợp với runtime. |
| **Reference** | Một container chứa pointer tới mỗi object thay vì chứa primitive trực tiếp. | Đo backing array và object được tham chiếu. |
| **Boxing** | `List<Integer>` trong Java chứa tham chiếu tới các `Integer` thay vì `int[]`. | So sánh với primitive array; xét caching và phân bố giá trị. |
| **Capacity dự phòng** | Hash table hoặc array lớn hơn số phần tử đang dùng. | Theo dõi size/capacity/load factor thực. |
| **Index** | `Map<id,record>`, B-tree, inverted index, lookup table. | Đo riêng index, tránh coi chỉ data payload. |
| **Chuỗi và metadata** | Name, description, tags, locale và timestamp. | Đo phân bố độ dài và object graph. |
| **Buffer tạm** | Parse JSON, sort, compact, encode, xây batch. | Theo dõi peak trong từng pha. |
| **Bản sao dữ liệu** | DTO, domain object, cache, processing view cùng lúc. | Theo dõi vòng đời và ownership. |
| **Native/direct memory** | Buffer trực tiếp, thư viện nén hoặc ảnh giải mã. | Native memory profiler, RSS và runtime metrics. |
| **Per-thread stack/JIT/runtime** | Stack, code cache, VM metadata và GC structures. | Đo tại cấp tiến trình, không chỉ heap. |

Không có tối ưu nào miễn phí. Ví dụ chuyển sang SoA giúp giảm object overhead nhưng có thể cần **bảng ID → row**, buffer cho cột tùy chọn và logic cập nhật đồng bộ khi xóa/sắp xếp.

## 10. Java và JVM: record không tự là buffer liên tiếp

Xét:

~~~java
record Reading(long id, double value, String label) {}

Reading[] readings = new Reading[1_000_000];
~~~

`readings` là **mảng tham chiếu** tới các `Reading` object, không phải một khối gồm một triệu record value được chèn sát nhau như các `struct` trong C++. Mỗi object Reading có thể được cấp phát ở những vị trí khác nhau; `label` lại tham chiếu tới dữ liệu chuỗi khác.

Ngược lại:

~~~java
long[] ids = new long[1_000_000];
double[] values = new double[1_000_000];
~~~

chứa **primitive elements liên tiếp bên trong từng mảng**. Chi phí còn gồm header của hai mảng và những khoản khác, nhưng vùng phần tử của chúng có thể tính sơ bộ:

\[
B_{\text{elements}} =
N\times(\operatorname{sizeof}(long)+
\operatorname{sizeof}(double))
=N\times16.
\]

Với một triệu phần tử: `16.000.000 byte` payload phần tử. Không có `label` ở layout này; nếu ứng dụng vẫn cần label, phải tính vùng lưu label và phép ánh xạ tương ứng.

### Một số điều kiện của JVM ảnh hưởng footprint

- Chế độ nén tham chiếu và class pointer nếu runtime hỗ trợ và bật.
- Căn chỉnh object/array và kích thước header của runtime.
- Kiểu primitive so với kiểu wrapper và collection implementation.
- String encoding thực tế, sự lặp lại của string hoặc việc chia sẻ tham chiếu.
- Độ đầy của backing arrays và hash tables.
- Công việc JIT/escape analysis/scalar replacement: các object ngắn hạn có thể được tối ưu trong những ngữ cảnh nhất định, không nên mặc định mọi cấp phát đều còn trong heap.

**Không hard-code “Java object = 16 byte” hoặc “reference = 8 byte” như định luật chung**. Những con số xuất hiện trong ví dụ đo layout chỉ có nghĩa với cấu hình cụ thể.

## 11. Java: một phép đo heap used và giới hạn của nó

Đo `MemoryMXBean.getHeapMemoryUsage().getUsed()` giúp quan sát **heap used của JVM tại thời điểm lấy mẫu**. Đây là tín hiệu hữu ích, nhưng phép lấy chênh lệch trước–sau **không phải phép đo chính xác retained size của riêng dataset**.

~~~java
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;

public final class DatasetMemoryProbe {
    record Reading(long id, double value, String label) {}

    // Giữ một tham chiếu để tránh dữ liệu hết vòng đời quá sớm.
    private static volatile List<Reading> retained;

    static long usedHeap() {
        return ManagementFactory
            .getMemoryMXBean()
            .getHeapMemoryUsage()
            .getUsed();
    }

    public static void main(String[] args) {
        final int n = 200_000;
        long before = usedHeap();

        List<Reading> data = new ArrayList<>(n);
        for (int i = 0; i < n; i++) {
            data.add(new Reading(
                i, i * 0.125, "sensor-" + i
            ));
        }
        retained = data;

        long after = usedHeap();
        System.out.println("Records: " + retained.size());
        System.out.println("Heap before: " + before);
        System.out.println("Heap after: " + after);
        System.out.println("Observed delta: " + (after - before));
    }
}
~~~

Chạy trên JDK phù hợp:

~~~bash
javac DatasetMemoryProbe.java
java DatasetMemoryProbe
~~~

**Đọc kết quả đúng cách:** `after - before` là biến động heap used quan sát được **trong khoảng đo**, không phải “mỗi Reading chiếm bao nhiêu byte”. Có thể có GC giữa hai mẫu, JIT, class loading, allocation khác hoặc buffer runtime. Chênh lệch thậm chí có thể âm trong những tình huống nhất định.

### Không dùng `System.gc()` như thước đo chính xác

Gọi `System.gc()` là một **yêu cầu/gợi ý** cho runtime, không bảo đảm GC đã diễn ra theo cách mong đợi hay tại thời điểm tuyệt đối xác định. Nó cũng có thể thay đổi hành vi của workload và gây pause. Không nên ép GC trong luồng sản xuất chỉ để “lấy con số đẹp”.

Trong một thí nghiệm cô lập có kiểm soát, người đo có thể so nhiều trạng thái sau giai đoạn ổn định và GC, nhưng vẫn phải diễn giải kết quả theo collector/cấu hình cụ thể, không xem một sample là chân lý tuyệt đối.

## 12. JVM: chọn công cụ theo câu hỏi

| Công cụ/cơ chế | Câu hỏi phù hợp | Giới hạn |
| --- | --- | --- |
| `MemoryMXBean` / JMX | Heap used/committed/max biến động ra sao? | Tổng heap, không tự quy bộ nhớ cho một dataset. |
| **JFR — Java Flight Recorder** | Tốc độ cấp phát, GC, pause và hành vi trong thời gian chạy? | Cần cấu hình ghi và phân tích; mức chi tiết tùy sự kiện được bật. |
| **Heap dump + heap analyzer** | Những object nào giữ nhiều bộ nhớ và ai đang retain chúng? | Snapshot lớn, có thể tốn thời gian/tạm bộ nhớ và chứa dữ liệu nhạy cảm. |
| **JOL — Java Object Layout** | Layout object/array trong cấu hình JVM cụ thể ra sao? | Kết quả phụ thuộc JVM và quyền truy cập/runtime; không phải chuẩn layout cố định của Java. |
| **Native Memory Tracking (nếu được bật)** | Bộ nhớ native của các phần JVM được theo dõi nằm ở đâu? | Không phải công cụ cấp phát chính xác mọi thư viện native, có overhead và phạm vi riêng. |
| **OS RSS/PSS/process metrics** | Tiến trình và những trang cư trú chiếm bao nhiêu RAM? | Có memory sharing, file-backed pages và cache; khó quy riêng cho dataset. |

Một cách tiếp cận thực dụng:

1. Theo dõi heap used, committed và GC ở giai đoạn **idle, load, steady-state, peak**.
2. Nếu tăng liên tục không giải thích được, lấy heap snapshot/dump để xác định root và retained objects.
3. Nếu có nhiều cấp phát nhưng live set ổn định, phân tích allocation rate và GC thay vì chỉ tìm leak.
4. Nếu RSS cao hơn heap rất nhiều, kiểm tra native/direct buffers, stacks, code cache, mappings và thư viện native.
5. Chỉ dùng kết quả shallow layout để ước lượng thành phần cụ thể, không coi nó thay cho tổng footprint của đồ thị.

**Bảo mật:** heap dump có thể chứa token, dữ liệu khách hàng và thông tin nhạy cảm. Cần kiểm soát nơi tạo, quyền truy cập, thời hạn lưu, mã hóa và xóa dữ liệu chẩn đoán theo chính sách.

## 13. Node.js: heapUsed, external, arrayBuffers và RSS

Trong Node.js, `process.memoryUsage()` cung cấp các trường như:

- `rss`: lượng bộ nhớ resident của tiến trình theo cách runtime báo cáo.
- `heapTotal`: tổng vùng heap V8 đã được cấp phát ở thời điểm đo.
- `heapUsed`: phần heap V8 được sử dụng.
- `external`: bộ nhớ của các đối tượng gắn với JavaScript nhưng được quản lý ngoài V8 heap, gồm các nguồn bên ngoài tương ứng.
- `arrayBuffers`: bộ nhớ dành cho `ArrayBuffer`/`SharedArrayBuffer` (bao gồm Node `Buffer` theo cơ chế phù hợp); giá trị này **được tính trong `external`**, không cộng chồng.

Các chỉ số có thể khác nhau về cách phân loại giữa phiên bản runtime hoặc nền tảng; hãy đối chiếu tài liệu và kiểm chứng trên môi trường cần đo.

### Ví dụ JavaScript có thể chạy trong Node

~~~javascript
function memorySnapshot() {
  const m = process.memoryUsage();
  return {
    rss: m.rss,
    heapUsed: m.heapUsed,
    heapTotal: m.heapTotal,
    external: m.external,
    arrayBuffers: m.arrayBuffers
  };
}

function rawBufferBytes(columns) {
  return Object.values(columns)
    .reduce((sum, arr) => sum + arr.byteLength, 0);
}

const before = memorySnapshot();
const n = 1_000_000;
const columns = {
  id: new Uint32Array(n),
  x: new Float32Array(n),
  y: new Float32Array(n),
  vx: new Float32Array(n),
  vy: new Float32Array(n),
  health: new Uint16Array(n),
  mode: new Uint8Array(n)
};

for (let i = 0; i < n; i++) {
  columns.id[i] = i;
  columns.x[i] = i * 0.01;
  columns.y[i] = i * 0.02;
  columns.vx[i] = 1;
  columns.vy[i] = -1;
  columns.health[i] = 100;
  columns.mode[i] = i % 3;
}

const after = memorySnapshot();
console.log("Logical rows:", n);
console.log("Typed-array payload bytes:", rawBufferBytes(columns));
console.log("Before:", before);
console.log("After:", after);
// Payload theo cột: 23_000_000 byte.
// Các số process memory thực tế tùy môi trường và GC.
~~~

Ở đây `byteLength` là số byte của vùng phần tử typed array đang được xem, và các mảng được tạo độc lập nên phép cộng không đếm trùng. Với nhiều **view cùng trỏ một ArrayBuffer**, cộng `byteLength` của các view **có thể đếm trùng vùng backing buffer**; lúc đó cần kiểm tra identity/range của buffer.

### Vì sao RSS không tăng đúng 23 MB?

RSS không phải phép cộng đơn giản của tất cả typed arrays:

- Allocator và runtime có overhead hoặc giữ lại vùng nhớ.
- Một số trang được commit/touch theo thời điểm khác nhau.
- GC hoặc những cấp phát khác có thể diễn ra giữa hai mẫu.
- Thư viện và V8 heap đã tồn tại trước thí nghiệm.
- Hệ điều hành quản lý trang cư trú, memory mapping và chia sẻ ở cấp trang.

Để phân tích dataset, hãy dùng **payload byteLength như cận dữ liệu phần tử**, heap snapshot để hiểu object graph, runtime metrics để thấy biến động bộ nhớ và OS metrics để biết tiến trình có nằm trong giới hạn triển khai hay không.

## 14. Allocated bytes, live bytes và GC pressure

Một bộ xử lý request có thể tạo 200 MB object tạm mỗi giây, nhưng tại bất kỳ thời điểm nào chỉ giữ 20 MB object sống. Đó là hai đại lượng khác nhau.

~~~text
Allocation rate cao:
  tạo DTO -> parse -> map -> filter -> copy -> serialize
       \__ nhiều object ngắn hạn __/

Live set nhỏ:
  sau khi request xong chỉ còn cache và state thực sự cần.
~~~

Khi allocation rate cao:

- Collector phải theo dõi/thu hồi nhiều object.
- GC có thể tiêu thụ CPU và gây độ trễ đuôi.
- Những bản sao tạm làm tăng peak, đặc biệt khi nhiều request đồng thời.
- Đôi khi tối ưu hợp lý là **streaming, dùng buffer tái sử dụng hoặc giảm chuyển đổi trung gian**, không phải nén dữ liệu giữ sống.

### Đừng tối ưu bằng cách giữ mọi buffer mãi mãi

Tái sử dụng buffer giảm cấp phát nhưng có thể **tăng live set** và giữ những vùng quá lớn khi workload sau nhỏ hơn. Cần có chính sách capacity, vòng đời, giới hạn pool và làm sạch dữ liệu nếu có nguy cơ lộ thông tin giữa các lần dùng.

**Điều cần cân bằng:** giảm allocation rate mà không tạo một cache/buffer pool giữ sống không giới hạn.

## 15. Peak memory: thời điểm nguy hiểm nhất có thể là chuyển đổi layout

Giả sử hệ đọc một tập từ JSON rồi tạo các cột SoA:

~~~mermaid
flowchart TD
    A["Raw input buffer"] --> B["JSON parse: object graph"]
    B --> C["Validate domain records"]
    C --> D["Build SoA columns"]
    D --> E["Publish SoA snapshot"]
    E --> F["Release old references"]
~~~

Ở pha D, có thể tồn tại đồng thời:

- Input bytes chưa được giải phóng.
- Các object từ JSON parse.
- Domain records hoặc projection.
- Các cột mới được cấp phát.
- Index và buffer kết quả.

Ngay cả khi SoA cuối cùng **nhỏ hơn** AoS, quá trình chuyển đổi có thể làm **peak memory cao hơn trước tối ưu**.

### Ví dụ ngân sách minh họa

Giả sử đã đo được:

| Khoản đang còn sống | Dung lượng minh họa |
| --- | ---: |
| Parsed/domain objects đang giữ | 80 MiB |
| Input buffer chưa được giải phóng | 30 MiB |
| Cột mới | 22 MiB |
| Index và vùng tạm | 14 MiB |
| **Tổng các khoản độc lập giả định** | **146 MiB** |

Tổng trên chỉ là **ngân sách ví dụ**; trong triển khai thật phải kiểm tra phạm vi đo có chồng lấp và có các khoản runtime khác chưa liệt kê. Đừng coi 146 MiB là số đo đã quan sát của một JVM/Node cụ thể.

### Chuyển theo chunk để kiểm soát đỉnh

Nếu không cần đồng thời giữ tất cả object nguồn, có thể:

1. Đọc/giải mã một chunk.
2. Validate theo hợp đồng.
3. Ghi sang representation đích.
4. Công bố chunk hoàn chỉnh.
5. Bỏ các tham chiếu tới chunk nguồn khi an toàn.

Đây là **streaming/partitioned conversion**; có thể giảm số dữ liệu cùng sống, nhưng thêm yêu cầu về thứ tự, xử lý lỗi, checkpoint và rollback khi một chunk thất bại.

## 16. Working set quan trọng hơn số bản ghi đối với cache

**Working set** là những vùng dữ liệu thực sự được truy cập trong một giai đoạn. Không nên đồng nhất nó với số phần tử trong dataset.

Ví dụ một triệu tác nhân có:

~~~text
Movement mỗi frame:
  x, y, vx, vy       (dữ liệu nóng)

Damage khi có event:
  health, armor      (dữ liệu ít dùng)

UI khi mở màn chi tiết:
  displayName, bio   (dữ liệu lạnh)
~~~

Nếu vòng lặp Movement chỉ đọc bốn cột số, việc kéo tên và tiểu sử vào cùng bố trí không đem giá trị. **Hot/cold split** có thể giúp giảm băng thông đọc, working set và cache pressure.

### Phân biệt hai kiểu locality

**Spatial locality:** các giá trị liên tiếp được dùng gần nhau theo địa chỉ. SoA/chunk có thể hỗ trợ nếu system quét nhiều giá trị cùng trường.

**Temporal locality:** dữ liệu được dùng lại sớm trước khi rời cache. Một thuật toán theo tile/chunk có thể tính nhiều bước trên cùng tập nhỏ thay vì quét toàn bộ dữ liệu nhiều lần.

Lợi ích phụ thuộc kích thước cache, mức đồng thời, cách các system tương tác và thuật toán. **Không thể suy ra tốc độ tăng từ tỷ lệ byte payload giảm** vì cache-line transfer, write traffic, JIT và phần khác của pipeline còn ảnh hưởng.

## 17. AoS, SoA và object graph: lựa chọn theo truy cập

| Bố trí | Hình dung | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| **AoS** | `[{x,y,vx,vy,...}, ...]` | Dễ làm việc với toàn bộ một bản ghi, các trường đi cùng nhau. | Loop chỉ cần ít trường có thể đọc/carry nhiều dữ liệu thừa. |
| **SoA** | `x[], y[], vx[], vy[]` | Quét từng cột liên tiếp, có thể giảm working set. | Cần đồng bộ row, thêm/xóa/hoán vị và ánh xạ ID. |
| **AoSoA/chunk** | Nhiều chunk, mỗi chunk chứa các cột nhỏ. | Batch, locality và phân công worker theo chunk. | Quản lý chunk/tail, entity migration và capacity. |
| **Object graph** | Object tham chiếu tới danh sách, map, object khác. | Giữ quan hệ nghiệp vụ trực tiếp và dễ mở rộng. | Header, references, locality không chắc, retained graph có thể lớn. |
| **Columnar/dictionary** | Cột số, offset và từ điển chuỗi. | Nén/khai thác độ lặp, truy vấn ít cột. | Decode, index, update và chuyển đổi phức tạp hơn. |

**SoA không tự đồng nghĩa SIMD**. Dữ liệu liên tiếp và phép toán độc lập chỉ là điều kiện thuận lợi. SIMD phụ thuộc compiler/runtime và cách dữ liệu được dùng, kể cả aliasing, nhánh, tail và độ chính xác.

### ID vẫn là hợp đồng

~~~text
id: [A, B, C]
x:  [1, 4, 7]
vx: [3,-2, 0]
~~~

Nếu xóa B bằng swap-remove rồi chuyển C vào hàng 1, phải di chuyển **cùng hoán vị** cho `id`, `x`, `vx` và mọi cột liên quan. Row 1 không còn là B. **Không được giữ row index như ID nghiệp vụ lâu dài** nếu layout có thể thay đổi.

Giảm dung lượng bộ nhớ mà làm sai ánh xạ entity là một tối ưu thất bại.

## 18. Dữ liệu tùy chọn: `null`, bitmap và giá trị mặc định

Giả sử một triệu bản ghi có `lastErrorCode`, nhưng chỉ 2% bản ghi thực sự có lỗi. Có nhiều cách biểu diễn:

1. Mỗi object có trường nullable hoặc wrapper.
2. Một cột `int32` với sentinel đặc biệt, nếu sentinel **không trùng** giá trị hợp lệ.
3. Một cột số và **validity bitmap**.
4. Sparse map chỉ chứa những bản ghi có lỗi.

### Bitmap làm gì?

Một bitmap chỉ cần một bit để biểu thị trạng thái có/không cho mỗi hàng. Với một triệu hàng, bitmap **tối thiểu 125.000 byte** phần bit thô (chưa kể căn chỉnh, header và metadata).

Nếu cũng lưu một cột `int32` đủ một triệu phần tử, tổng payload cột + bitmap xấp xỉ:

\[
4{,}000{,}000+125{,}000
=4{,}125{,}000\text{ byte}.
\]

Nếu chỉ 20.000 hàng có lỗi, một sparse representation có thể lưu giá trị + ID chỉ những hàng đó; nhưng cần tính **overhead index, hash map, load factor** và chi phí truy cập ngẫu nhiên, không chỉ `20.000 × 4`.

### Không đồng nhất “không có” và “bằng 0”

Nếu `0` là mã lỗi hợp lệ, dùng sentinel `0` làm “không có” sẽ gây mất thông tin. Nếu `null`, missing, unknown và default có nghĩa khác nhau, representation phải giữ được sự khác biệt; có thể cần nhiều trạng thái hoặc mask.

**Chọn representation theo hợp đồng**, rồi mới so byte và hiệu năng. Một layout nhỏ hơn nhưng trộn lẫn nghĩa dữ liệu là không đúng.

## 19. Dữ liệu trùng lặp và dictionary encoding

Giả sử một triệu giao dịch đều có `regionName` nhưng chỉ có 20 vùng khác nhau. Lưu chuỗi vùng ở mỗi bản ghi có thể tạo nhiều reference hoặc bản sao chuỗi, tùy decoder/runtime.

Một biểu diễn thay thế:

~~~text
Dictionary:
  0 -> "north"
  1 -> "south"
  2 -> "central"
  ...

regionCode:
  [0, 0, 2, 1, 2, 0, ...]
~~~

Nếu các mã vùng vừa trong `uint8`, cột code cho một triệu hàng cần khoảng **1.000.000 byte** payload. Dictionary có 20 chuỗi và index phụ riêng; phải đo chúng. Nhưng:

- Nếu dictionary thay đổi động, phải kiểm soát phiên bản và bảng ánh xạ.
- Nếu code được gửi ra API, phải giải mã đúng nghĩa hoặc công bố schema code.
- Nếu dữ liệu có hàng triệu giá trị gần như duy nhất, dictionary có thể **tốn hơn** do overhead.
- Nếu runtime đã chia sẻ cùng String object, mức tiết kiệm trong heap có thể khác dự đoán.

**Không dùng `String.intern()` như cách nén mặc định** mà không hiểu vòng đời string pool và tác động đến bộ nhớ/GC. Dictionary encoding là một quyết định về biểu diễn và quản lý từ điển, không phải chỉ đổi một API Java.

## 20. Đo capacity, fragmentation và vùng nhớ chưa sử dụng

Hai tập dữ liệu cùng có 400.000 phần tử nhưng một tập vừa tăng từ 300.000, tập kia vừa xóa từ 2 triệu xuống có thể có **capacity hoặc fragmentation khác nhau**.

~~~text
Dataset A:
  size = 400.000
  capacity ≈ 500.000

Dataset B:
  size = 400.000
  capacity ≈ 2.000.000
~~~

Các giá trị minh họa cho thấy **đếm size không diễn tả buffer backing thực tế**. Hãy kiểm tra:

- Backing capacity của container có thể quan sát được không?
- Slot đã xóa có còn giữ reference không?
- Có quá nhiều chunk trống một phần không?
- Runtime có giữ những page/arena từng được cấp phát để tái dùng không?
- Có cần rebuild/compact theo ngưỡng và tại thời điểm an toàn không?

### Fragmentation có nhiều tầng

**Fragmentation ở cấp container:** nhiều slot trống, chunk chưa đầy, hash table thưa.

**Fragmentation ở allocator/heap:** những vùng trống không nhất thiết gộp lại được theo kỳ vọng, đặc biệt với native allocations.

**Fragmentation ảnh hưởng locality:** dữ liệu liên quan nằm rải trên nhiều vùng, dù tổng byte payload không đổi.

Compact có thể giảm footprint hoặc tăng locality nhưng cần thời gian và **bộ nhớ tạm**, có thể làm peak cao trong khi thực hiện. Đừng chạy compact trong một giai đoạn yêu cầu latency rất thấp khi chưa đo.

## 21. Dùng budget thay vì suy luận từ một giá trị trung bình

Một service thường có giới hạn bộ nhớ cứng hoặc mềm. Thay vì “đủ cho 10 triệu bản ghi”, nên chia ngân sách:

~~~text
Budget bộ nhớ của tiến trình
├── Runtime/JIT/threads/native allocations
├── Dataset có thẩm quyền
├── Indexes và cache
├── Temporary buffers khi import/serialize
├── In-flight requests / batches
└── Khoảng dự phòng cho đỉnh và biến động
~~~

### Mô hình với số request đồng thời

Nếu mỗi request giữ trung bình `B_r` byte tạm và có `C` request cùng đang xử lý, dự toán sơ bộ là:

\[
B_{\text{in-flight}}\approx C\times B_r.
\]

Nhưng đây chỉ là ước lượng. Phân bố kích thước request có đuôi dài, các pha khác nhau có mức dùng RAM khác nhau và GC có thể giữ vùng nhớ lâu hơn vòng đời logic của request.

Ví dụ nếu mỗi request có thể tạm giữ tới **8 MiB**, và hệ cho phép **40 request** cùng giữ buffer đỉnh, riêng các buffer ấy có thể cần tới:

\[
40\times8=320\text{ MiB}.
\]

Nếu dữ liệu có thể rất lớn, nên hạn chế **kích thước tối đa**, số request đồng thời, buffer pool và độ sâu hàng đợi. Một service throughput cao nhưng không có backpressure có thể hết RAM ngay cả khi dataset có thẩm quyền không tăng.

### Ghi rõ “định mức” và “cận đỉnh”

Không chỉ dùng giá trị trung bình: cần đo **p95/p99 độ dài trường, kích thước batch, thời gian giữ buffer** và kịch bản stress để xây cận đỉnh có cơ sở. Cũng cần tránh dùng p99 từng trường rồi cộng như thể chúng luôn cùng xuất hiện; để dự toán rủi ro thực tế, phải xét **tương quan và tập dữ liệu đại diện**.

## 22. Quy trình đo thực nghiệm có thể lặp lại

### Bước 1 — Viết câu hỏi đo thành một câu rõ nghĩa

Ví dụ:

> “Một triệu tác nhân trong trạng thái ổn định chiếm bao nhiêu MiB ở JVM heap và toàn tiến trình? Khi nạp từ JSON sang SoA, peak tăng tới đâu? Một frame đọc bao nhiêu cột dữ liệu nóng?”

Câu hỏi này rõ hơn “dataset có nặng không?” vì chỉ ra **phạm vi, trạng thái hoạt động và đại lượng**.

### Bước 2 — Chốt cấu hình

Ghi phiên bản runtime, CPU, OS, giới hạn container, heap max, GC, số worker/threads, cấu hình debug/profiler và cách truyền dữ liệu. Những điều đó có thể thay đổi footprint.

### Bước 3 — Dùng dữ liệu đại diện

Không chỉ tạo một triệu bản ghi với tên `"abc"` giống hệt nhau. Hãy mô phỏng hoặc lấy mẫu có kiểm soát những phân bố:

- Độ dài string: ngắn, dài, đuôi dài.
- Tỷ lệ null/optional.
- Mức trùng lặp các giá trị.
- Số phần tử trong list/map lồng nhau.
- Số biến thể/schema.
- Mức độ truy cập hot/cold.
- Tỷ lệ thêm/xóa/chuyển layout.

### Bước 4 — Phân biệt các pha thời gian

~~~text
T0: runtime đã khởi động, chưa nạp dataset
T1: nhận/đọc input buffer
T2: parse và validate
T3: xây index và processing layout
T4: steady state, sau khi bỏ reference không cần
T5: xử lý nhiều request/batch cùng lúc
T6: compact hoặc reload dataset
~~~

Quan sát bộ nhớ theo thời gian, không chỉ lấy một sample ở T4. Peak thường nằm ở T2, T3, T5 hoặc T6.

### Bước 5 — Đo các lớp phù hợp

| Câu hỏi | Số đo/công cụ phù hợp |
| --- | --- |
| Nội dung dữ liệu cần bao nhiêu byte? | Đếm raw primitive bytes, UTF-8 bytes, số slot và offsets. |
| Object nào giữ sống bộ nhớ? | Heap dump/snapshot, dominator tree, retained size. |
| Runtime có cấp phát quá nhiều? | Allocation profiling, GC metrics, allocation rate. |
| Tiến trình có vượt giới hạn OS/container? | RSS/PSS, cgroup/container metrics và native memory. |
| Kernel cần dữ liệu nào? | Access matrix, working set, cache/bandwidth profiling. |
| Có peak trong quá trình convert? | Memory timeline ở từng pha và stress in-flight requests. |

### Bước 6 — Thử một thay đổi tại một thời điểm

Ví dụ baseline object graph → tách hot/cold, nhưng giữ nguyên thuật toán tính toán. Hoặc giữ schema/layout, chỉ thay từ eager load sang streaming. Đừng đổi đồng thời cả kiểu số, nén, cấu trúc và thuật toán rồi quy mọi lợi ích cho một nguyên nhân.

### Bước 7 — Kiểm tra tính đúng sau thay đổi

Chạy những invariant tests về ID, giá trị, null/missing, thứ tự, số thực, duplicate và lifecycle. Tối ưu bộ nhớ không được làm mất thông tin hoặc thay đổi kết quả nghiệp vụ.

### Bước 8 — Ghi cả lợi ích và chi phí

Một đề xuất tối ưu nên nêu: giảm bao nhiêu heap/RSS/peak; tăng hay giảm bao nhiêu thời gian xử lý; đổi allocation rate/GC như thế nào; thêm bao nhiêu complexity cho kiểm thử và bảo trì.

## 23. Dùng “byte/bản ghi” đúng cách

**Byte/bản ghi** có thể là metric hữu ích nếu định nghĩa rõ:

\[
\text{Bytes per record (đo được)}
=\frac{\text{tổng byte theo phạm vi đã chọn}}{N}.
\]

Nhưng phải ghi:

- Tử số là **serialized bytes**, **heap retained**, **data buffers**, **RSS chênh lệch**, hay **disk storage**?
- N có bao gồm bản ghi lỗi, bản ghi đã xóa, phần tử trong cache hoặc entity không hoạt động không?
- Có shared objects/indexes được tính chung không?
- Có bao gồm buffer tạm và capacity dư không?
- Bộ dữ liệu có phân bố tương đương production không?

Một giá trị `64 bytes/record` đo ở tập mẫu không thể dùng để khẳng định một triệu giao dịch production luôn chiếm đúng `64 MiB`. Nếu trường văn bản có phân bố thay đổi, footprint không tăng tuyến tính theo count với cùng hệ số.

### So sánh hai phiên bản đúng phạm vi

| Metric | Baseline | Candidate | Cách đọc |
| --- | ---: | ---: | --- |
| Raw payload | Theo dữ liệu được đo | Theo dữ liệu được đo | Phân biệt nén payload và overhead. |
| Heap retained | Snapshot cùng pha | Snapshot cùng pha | So object graph độc quyền, tránh đếm shared hai lần. |
| Native/external | Runtime metrics | Runtime metrics | Không cộng trùng với heap hoặc các nhóm con. |
| Peak RSS | Cùng kịch bản load/stress | Cùng kịch bản | Đánh giá giới hạn triển khai. |
| Allocation rate | Cùng workload | Cùng workload | Đánh giá GC/latency. |
| End-to-end latency | Cùng tính năng | Cùng tính năng | Bộ nhớ nhỏ hơn nhưng chậm hơn có đáng không? |

Khi dùng chênh lệch heap hoặc RSS, cần nhiều lần lặp/kiểm soát cấu hình và báo cáo độ dao động. Một giá trị duy nhất không phải bằng chứng chắc chắn rằng một layout nhỏ hơn bao nhiêu byte trong mọi điều kiện.

## 24. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Chỉ báo “có N bản ghi” | Không dự đoán được RAM khi schema/nội dung khác nhau. | Đo byte theo field và distribution thực tế. |
| Lấy sizeof của một struct làm kích thước toàn dataset | Quên padding, references, capacity, metadata và bản sao. | Tính nhiều lớp và kiểm chứng bằng profiler. |
| Dùng `String.length` làm bytes | Sai với Unicode/encoding và bộ nhớ runtime. | Chọn rõ UTF-8 serialized hay in-memory heap. |
| Cộng shallow sizes của object nhưng quên children | Đánh giá thấp object graph. | Heap dump, reachable/retained analysis. |
| Cộng deep sizes của nhiều root có shared object | Đếm một object nhiều lần. | Duyệt theo identity hoặc dùng retained/dominator. |
| Cộng `external + arrayBuffers` trong Node | Đếm trùng subset. | Hiểu phạm vi các runtime metrics. |
| Coi `heapUsed` bằng RAM tiến trình | Bỏ native/direct memory và các trang khác. | Theo dõi RSS và các khoản ngoài heap. |
| Chỉ đo sau khi import xong | Bỏ qua peak khi parse, copy, compact. | Lấy memory timeline xuyên các pha. |
| Đo một lần rồi kết luận byte-exact | GC/JIT/allocator gây nhiễu. | Nhiều lượt đo, dataset đại diện, profiler. |
| Chuyển `double` sang `float` chỉ để giảm RAM | Mất chính xác, tràn hoặc thay nghĩa dữ liệu. | Kiểm tra miền, đơn vị và sai số theo hợp đồng. |
| Bỏ giá trị null bằng 0 | Không phân biệt “không có” với giá trị hợp lệ. | Dùng tag, bitmap hay sparse representation. |
| Nén dictionary khi gần như mọi giá trị duy nhất | Index và từ điển có thể làm tốn hơn. | Đo cardinality, compression ratio, decode cost. |
| Chỉ tối ưu heap, không xét allocation rate | Live set nhỏ nhưng GC/latency vẫn cao. | Profile cấp phát và vòng đời object. |
| Giữ buffer pool không giới hạn | Allocation giảm nhưng live set tăng đến OOM. | Capacity budget, eviction và giới hạn pool. |
| SoA giảm bytes nhưng làm lệch row | Gán dữ liệu nhầm thực thể. | Giữ ID/hoán vị đồng bộ và property tests. |
| Dùng heap dump sản xuất thiếu kiểm soát | Lộ dữ liệu nhạy cảm hoặc gây pause/disk pressure. | Chính sách bảo mật và lấy mẫu có kiểm soát. |

## 25. Bài tập vận dụng

### Bài tập 1 — Tính payload theo cột

Một triệu tác nhân có bốn `float32`, một `uint32`, một `uint16` và một `uint8`. Tính payload danh nghĩa và đổi sang MiB.

**Đáp án:**

\[
B = 1{,}000{,}000\times(4\times4+4+2+1)
=23{,}000{,}000\text{ byte}
\approx21.93\text{ MiB}.
\]

Không cộng thêm một triệu “headers” nếu đây là **bảy mảng primitive**, nhưng vẫn phải đo headers của chính các mảng và các khoản runtime khác khi quan tâm đến RAM thực.

### Bài tập 2 — Đuôi dài của chuỗi

Một tập gồm 100.000 bản ghi; 95% có mô tả 20 byte UTF-8, 5% có mô tả 1.000 byte. Tính tổng byte mã hóa và byte trung bình mỗi bản ghi.

**Đáp án:**

\[
\overline{B}=0.95\times20+0.05\times1000=69.
\]

Tổng là `100.000 × 69 = 6.900.000 byte`, chưa gồm overhead của chuỗi trong heap.

### Bài tập 3 — Dung lượng giữ sống và chia sẻ

Hai Order cùng tham chiếu một Customer; Customer còn được một global cache giữ. Xóa một Order có chắc giải phóng toàn bộ Customer không?

**Đáp án:** Không. Customer vẫn reachable qua Order còn lại và cache. Muốn biết bộ nhớ nào được giải phóng do bỏ root cụ thể, cần xét **retained size** và các đường tham chiếu.

### Bài tập 4 — Dự toán peak

Trong lúc chuyển layout, có 60 MiB object nguồn, 25 MiB input buffer và 20 MiB cột đích, ba khoản độc lập đều sống cùng thời điểm. Chưa tính runtime, dự toán ít nhất bao nhiêu?

**Đáp án:** Ít nhất `60 + 25 + 20 = 105 MiB` theo giả thiết các khoản không trùng nhau. Heap/RSS thực có thể cao hơn; nếu bản copy không cùng tồn tại thì peak khác.

### Bài tập 5 — Giải thích `heapUsed` và `arrayBuffers`

Sau khi tạo typed arrays trong Node.js, `heapUsed` tăng ít nhưng `arrayBuffers` tăng rõ. Vì sao không có nghĩa dữ liệu “không chiếm RAM”?

**Định hướng:** Typed-array backing stores có thể nằm ngoài V8 managed heap; `arrayBuffers` phản ánh vùng đó, còn RSS cho biết tiến trình resident bao nhiêu trang. Phải đọc nhiều metric đúng phạm vi và tránh cộng `external` với `arrayBuffers`.

### Bài tập 6 — Null và số 0

Một triệu sensor có `errorCode` tùy chọn, chỉ 2% có lỗi; code 0 là giá trị hợp lệ. Nên dùng mảng code với sentinel 0 không?

**Đáp án:** Không, vì xóa mất sự khác biệt giữa “không có code” và “có code 0”. Có thể dùng bitmap/tag đi kèm cột hoặc sparse map, rồi đo chi phí thực của từng cách.

### Bài tập 7 — Bộ nhớ nhỏ hơn nhưng bị chậm

Sau khi chuyển sang dictionary encoding, dữ liệu giảm 30% nhưng mọi request phải giải mã chuỗi và p95 latency tăng mạnh. Có nên giữ tối ưu?

**Định hướng:** Phụ thuộc ngân sách RAM và mục tiêu độ trễ. Có thể chỉ dictionary-encode trường lạnh hoặc thêm projection/cache có giới hạn; cần benchmark toàn pipeline và đo retained/peak memory, không chọn chỉ vì tỷ lệ nén.

### Bài tập 8 — Record count giữ nguyên nhưng RAM tăng

Số bản ghi và schema không đổi, nhưng RSS tăng sau một đợt import. Nêu ít nhất năm giả thuyết có thể kiểm chứng.

**Định hướng:** Message dài hơn; batch/in-flight cao hơn; capacity chưa shrink; cache/index tăng; buffer tạm còn sống; native/direct memory tăng; GC chưa thu hồi; allocator giữ pages; nhiều bản sao parse/domain/SoA; memory-mapped pages được chạm thêm.

### Bài tập 9 — Chọn metric theo câu hỏi

Chọn phép đo phù hợp cho từng tình huống:

1. Hàng triệu object bị giữ vì một cache khó thấy.
2. Service bị OOM dù heap used chưa sát giới hạn.
3. Hệ có nhiều GC pause sau khi thêm bước map/filter.
4. Kernel SIMD chỉ quét hai trong mười trường.

**Đáp án:** (1) heap dump và dominator/retained analysis; (2) RSS, native/direct memory và giới hạn tiến trình/container; (3) allocation profiler/JFR/GC metrics; (4) working set, byte traffic, locality và benchmark kernel/end-to-end.

### Bài tập 10 — Viết một bảng memory budget

Bạn quản lý một pipeline xử lý 5 triệu bản ghi với `id`, `timestamp`, `value`, `name` và nhiều metadata tùy chọn. Hãy lập bảng gồm:

- Kích thước/encoding của từng trường và tổng byte dữ liệu.
- Phân bố độ dài `name` và số phần tử metadata.
- Backing capacities, object graph và index.
- Peak khi parse và xây layout tính toán.
- Số batch đồng thời, số bản sao và vòng đời.
- Các metric heap, RSS, allocation rate, p95/p99 latency cần đo.

*Gợi ý:* Bắt đầu từ một mẫu dữ liệu đại diện, ghi rõ assumptions và giữ phân biệt **ước lượng** với **số đo**. Đừng chỉ tạo cột `recordCount`.

## 26. Checklist trước khi quyết định tối ưu bộ nhớ

1. **Đã chỉ rõ đối tượng đo?** Payload, serialized bytes, heap retained, native memory, RSS hay working set?
2. **Dữ liệu đại diện chưa?** Độ dài chuỗi, null rate, distribution và outliers có giống production?
3. **Đã tính object graph và chia sẻ?** Có child objects, index, cache hoặc các root giữ chung?
4. **Đã tính capacity chưa?** Bao nhiêu slot/cột được cấp phát nhưng chưa dùng?
5. **Đã đo peak theo pha chưa?** Parse, validate, convert, compact và concurrent requests có chồng lấp?
6. **Đã đo allocation rate và GC?** Live set nhỏ chưa chắc ít GC pressure.
7. **Đã phân biệt heap với ngoài heap?** Direct/typed-array buffers, native libraries và RSS đã được xét?
8. **Đã xác định working set của phép xử lý nóng?** Có đọc nhiều trường không cần thiết không?
9. **Giữ hợp đồng dữ liệu chưa?** ID, null, số thực, đơn vị, range và quyền sở hữu không bị đổi?
10. **Đã đo end-to-end?** Giảm RAM có làm tăng CPU, copy, decode, latency hoặc phức tạp vận hành không?

Nếu chưa trả lời được các câu hỏi này, **đếm số bản ghi chưa đủ để kết luận cấu trúc bộ nhớ đang tốt hay xấu**.

## 27. Tổng kết

- **Số bản ghi không phải kích thước dữ liệu.** Cần đo byte thật của trường dữ liệu, phân bố độ dài, số object, tham chiếu, capacity, index và bản sao.
- **Chọn đúng đại lượng:** logical payload khác serialized size, shallow size khác retained size; heap used khác RSS và live set khác allocation rate.
- **Dữ liệu nhiều biến thể hoặc văn bản dài** có thể khiến byte/bản ghi thay đổi đáng kể dù schema và record count không đổi.
- **Memory peak thường xuất hiện trong quá trình chuyển đổi, xử lý đồng thời hoặc compact**, không nhất thiết ở steady state.
- **Working set quyết định tính cục bộ**; hot/cold split, SoA/chunk, batching và SIMD có thể cải thiện throughput nếu chỉ đọc những trường thật sự cần.
- **Mọi tối ưu đều có giá:** dictionary, sparse map, buffer pool, SoA và streaming đổi lấy index, decode, đồng bộ, memory tạm hoặc complexity.
- **JVM và Node.js cần đo đúng lớp bộ nhớ**; không gán một con số từ `sizeof`, `String.length` hoặc một lần đọc heap used cho toàn bộ dữ liệu.
- **Giữ tính đúng rồi mới giữ tối ưu:** bảo vệ ID, null, kiểu số, ownership, lifecycle; đo cả bộ nhớ và latency end-to-end bằng workload đại diện.

**Câu hỏi chốt:** Khi một nhóm báo “dataset chỉ có một triệu bản ghi”, bạn có thể yêu cầu họ chỉ ra **tổng byte dữ liệu thật, chi phí object graph/index/capacity, mức giữ sống và mức đỉnh, working set của vòng lặp nóng cùng cách đo trên runtime thực** hay không?
