# Giảm sao chép, cấp phát đối tượng và biểu diễn trung gian

> **Chương:** Thuật toán và tài nguyên  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Thiết kế luồng xử lý dữ liệu ít cấp phát và ít sao chép không cần thiết, nhưng vẫn giữ hợp đồng nghiệp vụ, tính đúng đắn, khả năng quan sát lỗi và giới hạn tài nguyên khi chạy batch, streaming hoặc phân tán.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **sao chép dữ liệu**, **cấp phát đối tượng**, **boxing**, **materialization** và **giữ tham chiếu làm kéo dài vòng đời đối tượng**.
2. Chỉ ra các điểm tạo dữ liệu trung gian trong pipeline **đọc → chuẩn hóa → lọc → biến đổi → khử trùng lặp → gom nhóm → tổng hợp**.
3. Lựa chọn giữa **vòng lặp một lượt**, **Stream API có các phép toán lười**, **collector**, **primitive stream**, **view** và **buffer tái sử dụng** phù hợp với yêu cầu.
4. Cải thiện việc gom nhóm bằng cách lưu **accumulator gọn** thay vì giữ toàn bộ danh sách bản ghi trong từng nhóm.
5. Nhận diện rủi ro của **zero-copy/shared buffer**, dữ liệu mutable, cache/pooling, parallel stream, backpressure và state retention.
6. Viết ví dụ **Java 17 dùng Collections và Stream API** so sánh phiên bản tạo nhiều danh sách trung gian với phiên bản một lượt, xác minh chúng cho **cùng kết quả**.
7. Đo và đánh giá thay đổi bằng **allocation rate, bộ nhớ sống (live set), GC, CPU, throughput, latency và đối soát**, không dựa vào phỏng đoán.

## 1. Tại sao cấp phát và sao chép lại quan trọng?

Một hệ thống xử lý vài trăm bản ghi thường khó nhận thấy chi phí của việc tạo thêm một `List` hoặc một đối tượng nhỏ. Nhưng khi nguồn gửi **hàng triệu sự kiện**, một thao tác tạo thêm nhiều đối tượng cho **mỗi** bản ghi có thể làm:

- Tăng số byte được cấp phát trên heap và tốc độ tạo rác.
- Tăng chi phí garbage collection (GC), áp lực vùng nhớ và khả năng xuất hiện độ trễ đột biến.
- Tăng bộ nhớ sống khi các danh sách hoặc bản sao được giữ qua nhiều giai đoạn.
- Tăng số byte được truyền giữa các worker, shuffle qua mạng, serialize và deserialize.
- Tăng thời gian chuyển dữ liệu giữa các biểu diễn mà không tạo thêm giá trị nghiệp vụ.
- Kéo dài hàng đợi và tạo **backpressure** khi downstream xử lý chậm.

Ví dụ, nếu có 1 triệu giao dịch và một bước biến đổi tạo thêm đối tượng 80 byte cho **mỗi** giao dịch, riêng các đối tượng đó đã tương ứng khoảng **80 MB dữ liệu đối tượng theo giả định**. Đây **không phải con số cố định của JVM**: kích thước thật thay đổi theo class layout, alignment, compressed references, chuỗi và cấu trúc dữ liệu.

**Vấn đề cốt lõi không phải “tạo ít đối tượng bằng mọi giá”, mà là giảm những lần tạo và sao chép không giúp ích cho kết quả hoặc bảo đảm an toàn.** Một bản sao phòng vệ để tránh dữ liệu nguồn bị sửa có thể hoàn toàn đáng giá; loại bỏ nó một cách mù quáng có thể gây lỗi khó phát hiện.

### 1.1. Pipeline mẫu

~~~mermaid
flowchart LR
    A["Dữ liệu đầu vào"] --> B["Decode / normalize"]
    B --> C["Validate"]
    C --> D["Dedup + business filter"]
    D --> E["Tính đóng góp"]
    E --> F["Group / aggregate"]
    F --> G["Đối soát + sink"]
    C -->|Sai hợp đồng| H["Quarantine"]
    D -->|Replay / ngoài phạm vi| I["Đếm + reason"]
~~~

Điều cần giảm là **dữ liệu trung gian không cần thiết giữa những giai đoạn này**, nhưng **không được giảm khả năng giải thích đường đi của bản ghi**. Một tối ưu khiến sự kiện không hợp lệ biến mất không dấu vết là tối ưu sai.

## 2. Bốn loại chi phí thường bị nhầm lẫn

| Khái niệm | Ví dụ Java | Chi phí chính | Điều cần kiểm tra |
| --- | --- | --- | --- |
| **Cấp phát đối tượng** | `new Sale(...)`, `new ArrayList<>()` | Heap, metadata, GC | Đối tượng có được dùng hoặc có thể loại bỏ? |
| **Sao chép dữ liệu** | `Arrays.copyOf`, `new ArrayList<>(old)` | Đọc/ghi bộ nhớ, dung lượng bản sao | Có cần độc lập quyền sở hữu dữ liệu? |
| **Materialization** | `.toList()`, `.collect(toList())` | Giữ toàn bộ kết quả của một giai đoạn | Có thể xử lý tiếp ngay mà không giữ tập trung gian? |
| **Biểu diễn trung gian** | JSON → `Map<String,Object>` → DTO → record | Parse/convert, boxing, object graph | Có thể giải mã trực tiếp vào kiểu dữ liệu tối thiểu? |
| **Giữ tham chiếu lâu** | Cache, `subList`, callback giữ buffer | Làm bộ nhớ sống lớn | Đối tượng gốc còn được tham chiếu đến bao lâu? |

**Cấp phát không đồng nghĩa sao chép.** `new ArrayList<>(size)` cấp phát mảng nhưng chưa sao chép phần tử. `new ArrayList<>(existingList)` tạo cấu trúc mới và sao chép **tham chiếu đến phần tử**, không tự deep-copy từng đối tượng. Việc tạo đối tượng `record` có thể chỉ chép giá trị trường vào đối tượng mới, không tự chép sâu các đối tượng được tham chiếu.

### 2.1. Bộ nhớ được cấp phát và bộ nhớ đang còn sống

Hai đại lượng khác nhau:

- **Allocated bytes:** tổng lượng bộ nhớ được cấp phát trong một khoảng thời gian, kể cả đối tượng đã hết sử dụng.
- **Live set/retained memory:** bộ nhớ của các đối tượng vẫn còn có thể truy cập từ các GC root tại một thời điểm.

Một pipeline tạo nhiều đối tượng ngắn hạn có thể gây **allocation rate/GC** cao mà live set nhỏ. Ngược lại, một cache giữ tất cả sự kiện từ đầu ngày có thể có **allocation rate thấp hơn nhưng live set tăng liên tục**, dễ gây thiếu RAM.

Vì vậy, chỉ giảm số lần gọi `new` trong mã nguồn **không chứng minh** cải thiện heap hoặc tốc độ. JIT có thể tối ưu một số cấp phát qua **escape analysis/scalar replacement** tùy JVM và trường hợp; các tối ưu đó **không được xem là bảo đảm** ở mọi môi trường.

## 3. Nhận diện biểu diễn trung gian không cần thiết

Một cách tổ chức dễ hiểu nhưng có nhiều điểm materialize:

~~~java
List<Event> normalized = input.stream()
    .map(this::normalize)
    .toList();

List<Event> valid = normalized.stream()
    .filter(this::isValid)
    .toList();

List<Event> selected = valid.stream()
    .filter(this::isSelected)
    .toList();

List<Long> amounts = selected.stream()
    .map(e -> Math.multiplyExact(
        e.quantity(), e.unitPriceVnd()))
    .toList();

long total = amounts.stream()
    .reduce(0L, Math::addExact);
~~~

Đây là **đoạn minh họa**, các phương thức và kiểu được định nghĩa theo ứng dụng. Mỗi `.toList()` tạo một tập kết quả để giữ ở ranh giới giai đoạn. Nó có thể hữu ích khi cần kiểm tra dữ liệu trung gian, tái sử dụng nhiều lần hoặc có giao thức xử lý lô rõ ràng; nhưng không phải lúc nào cũng cần.

### 3.1. Stream API có thể xử lý lười

~~~java
long total = input.stream()
    .map(this::normalize)
    .filter(this::isValid)
    .filter(this::isSelected)
    .mapToLong(e -> Math.multiplyExact(
        e.quantity(), e.unitPriceVnd()))
    .reduce(0L, Math::addExact);
~~~

`map()` và `filter()` là **intermediate operations lười**: với phần lớn pipeline tuần tự, phần tử có thể đi qua các giai đoạn trước khi phần tử tiếp theo được xử lý. Không có ba `List` ở giữa chỉ vì chuỗi có ba lần gọi `map/filter`.

Tuy nhiên, **không được suy rằng mọi Stream đều không giữ dữ liệu**:

- `sorted()` có thể cần lưu nhiều hoặc tất cả phần tử để sắp xếp.
- `distinct()` có trạng thái để nhớ các phần tử đã thấy.
- `groupingBy(..., toList())` giữ các phần tử trong nhóm.
- `toList()`, `collect(toList())` materialize kết quả.
- `limit()` trong pipeline song song có thứ tự có thể kéo theo cơ chế phối hợp và chi phí khác với pipeline tuần tự.

**Đừng cắt bỏ bước validation, dedup hoặc phân tuyến lỗi chỉ để ghép được một chuỗi Stream ngắn.** Ví dụ trên cố ý chưa mô hình hóa duplicate/conflict/quarantine, nên **không thay thế trực tiếp** một pipeline doanh thu có các yêu cầu đó.

### 3.2. Fusion và duyệt một lượt

**Fusion** là kết hợp các bước tương thích để tránh:

1. Ghi kết quả tạm vào danh sách.
2. Đọc lại danh sách đó ở giai đoạn tiếp theo.
3. Cấp phát một số đối tượng chỉ phục vụ truyền dữ liệu qua các bước.

Một vòng lặp có thể thực hiện **normalize → validate → dedup → filter → aggregate** trên từng bản ghi rồi giải phóng các giá trị tạm ngay khi không cần. Nhưng sự hợp nhất này phải giữ:

- **Cùng thứ tự quyết định nghiệp vụ** khi thứ tự có ảnh hưởng.
- **Cùng chính sách lỗi**, reason code và đối soát.
- **Cùng hành vi đối với replay/conflict**.
- **Cùng kiểu số và kiểm tra tràn số**.
- **Cùng định nghĩa aggregate**, kể cả khi source rỗng.

Không có yêu cầu rằng mọi bước **phải** được hợp nhất. Khi một giai đoạn cần snapshot cố định, sort, repartition, join state hoặc kiểm tra/quarantining có giao dịch riêng, một ranh giới materialization có thể cần thiết.

## 4. Lọc và chiếu cột sớm: giảm cả CPU, heap lẫn mạng

Trong pipeline lớn, **lọc (filter pushdown)** và **chiếu cột (projection pushdown)** thường có tác động lớn hơn việc thay đổi một vài lệnh `new`.

### 4.1. Projection pushdown

Giả sử một bản ghi nguồn có 35 trường, nhưng báo cáo theo SKU chỉ cần:

~~~text
eventId, sku, quantity, unitPriceVnd, eventType, occurredAt
~~~

Nếu connector/nguồn hỗ trợ, hãy chỉ đọc các trường đó:

~~~sql
SELECT event_id, sku, quantity, unit_price_vnd,
       event_type, occurred_at
FROM sale_events;
~~~

**Lợi ích:** giảm bytes đọc, parse, serialize và truyền qua các giai đoạn; giảm số object field phải dựng.

**Ranh giới:** Không được bỏ các trường cần cho:

- Dedup và phát hiện conflict.
- Xác minh trạng thái/currency/đơn vị hoặc điều kiện nghiệp vụ.
- Xử lý sửa/xóa khi cần before-image.
- Truy vết/quarantine được hợp đồng yêu cầu.

Đọc ít cột hơn chỉ đúng nếu những cột bỏ đi **không ảnh hưởng** tới quyết định hoặc nghĩa vụ kiểm toán.

### 4.2. Filter pushdown

Nếu nguồn hỗ trợ lọc `eventType='SALE'` và chỉ cần sự kiện loại đó, đẩy lọc gần nguồn có thể giảm lượng dữ liệu downstream.

Nhưng nếu yêu cầu **đối soát toàn nguồn** hoặc phân loại mọi sự kiện thành `SELECTED / OUT_OF_SCOPE / INVALID / DUPLICATE`, pushdown bỏ hẳn bản ghi ngoài phạm vi sẽ khiến các bộ đếm downstream **không còn phản ánh số lượng ban đầu**. Cần phân biệt:

- **Nguồn đã định nghĩa chỉ phát phần dữ liệu đủ điều kiện** và báo count theo phạm vi đó.
- **Nguồn phát đủ**, pipeline tự phân loại và lưu reason/đối soát.

Đặc biệt, việc lọc trước validation có thể làm một bản ghi sai không đi qua đường quarantine. Chỉ thay đổi thứ tự khi có **chứng minh ngữ nghĩa tương đương** với hợp đồng.

### 4.3. Chỉ giữ dữ liệu đã chọn hay chỉ giữ state?

Nếu mục tiêu cuối là `count/sum` theo SKU, không nhất thiết giữ `List<Sale>` của mọi SKU. Có thể giữ:

~~~text
Map<SKU, (count, totalUnits, totalRevenue)>
~~~

Số lượng accumulator tăng theo **số khóa nhóm K**, không theo số bản ghi được chấp nhận N. Nhưng nếu phải khử trùng lặp chính xác trong toàn batch, vẫn có thể cần **Set/Map của U event ID duy nhất**. Không được tuyên bố một pipeline cần dedup toàn lịch sử có thể dùng **O(K) bộ nhớ tổng cộng** chỉ vì phần aggregate nhỏ.

## 5. Chọn biểu diễn dữ liệu tối thiểu nhưng đúng ngữ nghĩa

| Biểu diễn | Khi có ích | Rủi ro |
| --- | --- | --- |
| **`record` typed** | Hợp đồng rõ, bất biến ở cấp trường tham chiếu, code dễ đọc | Đối tượng vẫn có chi phí; record chứa mảng không tự deep-immutable |
| **`Map<String,Object>` cho mọi record** | Dữ liệu động, schema chưa ổn định | Tra cứu/ép kiểu, boxing, overhead nhiều entry |
| **Primitive `long/int`** | Count, quantity, money minor units, timestamp đã kiểm tra | Overflow, nhầm đơn vị, null không biểu diễn trực tiếp |
| **`LongStream`/`IntStream`** | Tính tổng/so sánh trên kiểu nguyên thủy | Không thay thế grouping phức tạp; `sum()` không tự kiểm overflow |
| **`BigInteger`/`BigDecimal`** | Miền lớn, số thập phân tiền cần chính xác | Tăng cấp phát/chi phí phép toán; phải thống nhất scale |
| **Mảng primitive** | Dữ liệu có schema cố định, xử lý vector/batch | Quản lý index/độ dài khó, nguy cơ sai cột |
| **Columnar batch** | Đọc vài cột, scan/aggregate lớn, SIMD/vector hóa tùy engine | Chuyển đổi row/column có chi phí; không phù hợp mọi thuật toán |
| **ByteBuffer/view** | Giảm sao chép buffer ở boundary phù hợp | Shared lifetime, mutation, thread-safety, ownership |

### 5.1. Tránh boxing khi làm phép tính lớn

~~~java
List<Long> boxed = List.of(100L, 200L, 300L);
long resultA = boxed.stream()
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact);

long[] primitive = {100L, 200L, 300L};
long resultB = Arrays.stream(primitive)
    .reduce(0L, Math::addExact);
~~~

Khi nguồn đã ở dạng `long[]`, xử lý trên primitive tránh việc tạo `Long` cho **mỗi giá trị** chỉ để tính tổng. Không nên chuyển một `List<Long>` thành mảng primitive trong mọi trường hợp: chính thao tác chuyển đổi cũng đọc/cấp phát dữ liệu; cần xét nơi dữ liệu xuất phát và số lần dùng.

**Chú ý:** `LongStream.sum()` không mặc nhiên kiểm tra overflow; dùng `reduce(0L, Math::addExact)` khi hợp đồng yêu cầu phát hiện số nguyên vượt miền. Nếu tổng hợp lệ có thể vượt `long`, chọn kiểu rộng hơn thay vì bỏ kiểm tra.

### 5.2. Tránh xây cây đối tượng động khi không cần

Một cách parse tổng quát:

~~~text
JSON bytes → Map<String,Object> → DTO → normalized record → aggregate
~~~

Có thể thay bằng:

~~~text
JSON bytes → validated typed fields → aggregate
~~~

**Chỉ làm khi parser/connector hỗ trợ và hợp đồng đã rõ.** Một biểu diễn typed vẫn cần kiểm tra schema, null, miền số, encoding và trường bắt buộc. Không được dùng truy cập byte trực tiếp thiếu kiểm tra chỉ để tránh cấp phát `Map`.

Khi nguồn là CSV rất lớn, có thể parse số nguyên ngay vào `long` từ vùng ký tự có kiểm soát thay vì tạo nhiều chuỗi con; nhưng phải xử lý dấu âm, giá trị rỗng, overflow và escape/quote theo đúng chuẩn dữ liệu. Sai một trường số sẽ nguy hiểm hơn nhiều so với tiết kiệm vài MB bộ nhớ.

## 6. View, copy, zero-copy và quyền sở hữu bộ nhớ

**Zero-copy** thường là cách nói về việc **tránh một hoặc nhiều lần sao chép bytes** tại một ranh giới. Nó không phải cam kết rằng toàn pipeline không cấp phát đối tượng, không có chi phí CPU hoặc không copy ở driver, kernel, serializer hay network.

### 6.1. Sao chép và chia sẻ tham chiếu

~~~java
List<String> source = new ArrayList<>(
    List.of("PEN", "BOOK", "USB")
);

List<String> copiedReferences = new ArrayList<>(source);
List<String> view = source.subList(0, 2);
~~~

`copiedReferences` có cấu trúc danh sách độc lập nhưng vẫn giữ tham chiếu tới **cùng các đối tượng String**. `view` là một phần nhìn vào **danh sách gốc**, có quan hệ vòng đời và sửa đổi với nguồn; với các implementation như `ArrayList`, giữ sublist có thể tiếp tục giữ cả backing storage.

**Không trả view vào dữ liệu mutable của upstream** nếu downstream cần sở hữu một snapshot không đổi qua nhiều lần xử lý. Một lần copy phòng vệ có thể là ranh giới an toàn bắt buộc.

### 6.2. `ByteBuffer.slice()` tạo view chia sẻ storage

~~~java
ByteBuffer parent = ByteBuffer.wrap(
    new byte[] {10, 20, 30, 40}
);
parent.position(1);
parent.limit(3);

ByteBuffer view = parent.slice();
view.put(0, (byte) 99);

if (parent.get(1) != 99) {
    throw new IllegalStateException("NOT_SHARED_STORAGE");
}
~~~

Đoạn trên tạo view của vùng chứa bytes 20 và 30, nên sửa thông qua `view` cũng thay bytes trong storage của `parent`. Muốn dùng đoạn mã độc lập, cần `import java.nio.ByteBuffer;`.

**Đây là lợi ích và rủi ro của zero-copy**:

- Lợi ích: không phải sao chép toàn bộ bytes để tạo một vùng nhìn mới.
- Rủi ro: downstream có thể thấy dữ liệu bị upstream ghi đè.
- Rủi ro: vùng nhớ gốc có thể phải sống lâu hơn vì còn view tham chiếu.
- Rủi ro: phân phối cho nhiều thread mà không có quy tắc quyền sở hữu/synchronization có thể tạo race condition.

`asReadOnlyBuffer()` ngăn sửa **qua view đó** nhưng không bảo đảm không có luồng khác sửa backing storage. Cần hợp đồng ownership rõ ràng, đặc biệt với buffer được **pool/tái sử dụng**.

### 6.3. Tránh nhầm với `String.substring()` hoặc `Arrays.copyOf()`

Không nên khẳng định mọi API tên “slice/substring” đều zero-copy. Hành vi lưu trữ phụ thuộc **kiểu dữ liệu, Java version và implementation**. Chẳng hạn `Arrays.copyOf(...)` được thiết kế để copy; còn `ByteBuffer.slice()` là view chia sẻ dữ liệu.

Nếu cần một chuỗi đầu ra sống độc lập với buffer parse lớn, **việc tạo chuỗi/bản sao cần thiết** có thể là quyết định hợp lý. Tối ưu phải dựa trên phép đo vòng đời dữ liệu, không phải chỉ đếm số dòng code.

## 7. Tái sử dụng buffer và object pooling: không phải lúc nào cũng tốt

Một buffer có thể được tái sử dụng qua nhiều bản ghi:

~~~java
StringBuilder builder = new StringBuilder(256);
for (Event event : events) {
    builder.setLength(0);
    builder.append(event.eventId())
           .append(',')
           .append(event.sku());
    emit(builder.toString());
}
~~~

Đây là **minh họa tuần tự**. `StringBuilder` được tái sử dụng phần buffer ký tự, nhưng **`toString()` vẫn tạo giá trị String** cho kết quả xuất bản. Điều đó có thể cần thiết: `emit()` có thể dùng kết quả bất đồng bộ, và truyền builder mutable cho nó là không an toàn.

**Không chia sẻ một `StringBuilder` mutable giữa các thread** nếu không có cơ chế đồng bộ/ownership. Nếu dữ liệu từng bản ghi có thể rất lớn, một builder giữ lại capacity cực lớn có thể làm live set tăng dù phần lớn bản ghi nhỏ. Cần quy tắc đặt giới hạn, trim hoặc thay mới khi cần.

### 7.1. Object pooling có thể phản tác dụng

Việc đặt tất cả DTO vào một pool riêng không luôn hiệu quả hơn để GC xử lý đối tượng sống ngắn:

| Lợi ích tiềm năng | Chi phí/rủi ro |
| --- | --- |
| Giảm cấp phát buffer lớn hoặc đối tượng khởi tạo đắt | Quản lý acquire/release, reset state |
| Kiểm soát số buffer in-flight | Block khi pool hết, gây backpressure |
| Tránh lặp tạo vùng nhớ đặc biệt | Rò rỉ pool, dùng đối tượng sau khi release |
| Giới hạn chi phí off-heap | Khó xác định ownership, race và lifetime |

Pooling có thể phù hợp với **buffer lớn, kết nối hoặc tài nguyên có chi phí thiết lập cao**. Với những object Java nhỏ, ngắn hạn, JVM thường đã tối ưu cấp phát; chỉ thêm pool khi benchmark cho thấy lợi ích thực trên workload mục tiêu.

### 7.2. Chuỗi, định dạng và logging

Trong đường nóng của pipeline, việc tạo `String.format(...)`, `String.split(...)`, regex/serializer hay log payload của **mọi bản ghi** có thể tốn nhiều allocation hơn phép cộng. Hãy:

- Chỉ tạo thông điệp lỗi **khi thật sự lỗi** nếu framework hỗ trợ lazy formatting.
- Tránh log toàn bộ bản ghi nhạy cảm hoặc dữ liệu cardinality cao.
- Tái sử dụng cấu hình parser, `Pattern` đã compile khi phù hợp và thread-safe.
- Quan sát tỷ lệ lỗi, vì tối ưu đường happy path có thể vô ích nếu 40% dữ liệu đang đi qua nhánh quarantine tạo nhiều object.

Không bỏ mã lỗi/lineage để tăng throughput. Cần ghi đủ thông tin có kiểm soát nhằm **đối soát và xử lý lại**.

## 8. Bài toán thực hành: hai cách tính cùng một báo cáo

**Yêu cầu nghiệp vụ:** từ một batch sự kiện bán hàng đã parse thành Java, tính doanh thu, số sự kiện và tổng số lượng theo SKU. Đồng thời:

1. Chuẩn hóa `sku` bằng `trim()` và `toUpperCase(Locale.ROOT)`.
2. Kiểm tra `eventId` không rỗng; SKU chỉ thuộc `PEN`, `BOOK`, `USB`.
3. Yêu cầu `quantity > 0`, `unitPriceVnd > 0` và số tiền từng dòng phải vừa `long`.
4. Loại replay theo `eventId` và **payload chuẩn hóa**, phát hiện conflict nếu cùng ID nhưng khác payload.
5. Những sự kiện hợp lệ nhưng `reportable=false` được đếm là **FILTERED**, không đưa vào báo cáo.
6. Chỉ những sự kiện `ACCEPTED` được cộng bằng `Math.addExact`.
7. Đối soát mọi lần nhận: `ACCEPTED + FILTERED + INVALID + DUPLICATE + CONFLICT`.

**Phạm vi:** minh họa **batch hữu hạn** có event ID duy nhất toàn batch. Nguồn và sink thực tế có thể cần khóa ghép `(source,eventId)`, state dedup xuyên batch, checkpoint, điều chỉnh/hoàn tiền, và chính sách retry.

### 8.1. Bộ dữ liệu gồm 13 lần nhận

| Dòng | ID | SKU | Lượng | Đơn giá VND | Reportable | Phân loại |
| ---: | --- | --- | ---: | ---: | --- | --- |
| R-01 | E-01 | ` pen ` | 2 | 5.000 | Có | ACCEPTED |
| R-02 | E-02 | BOOK | 1 | 20.000 | Có | ACCEPTED |
| R-03 | E-03 | PEN | 3 | 5.000 | Có | ACCEPTED |
| R-04 | E-04 | BOOK | 2 | 20.000 | Có | ACCEPTED |
| R-05 | E-05 | USB | 1 | 75.000 | Có | ACCEPTED |
| R-06 | E-06 | PEN | 1 | 5.000 | Có | ACCEPTED |
| R-07 | E-02 | BOOK | 1 | 20.000 | Có | DUPLICATE của R-02 |
| R-08 | E-07 | PEN | **0** | 5.000 | Có | INVALID_QUANTITY |
| R-09 | E-08 | BOOK | 1 | **−2** | Có | INVALID_PRICE |
| R-10 | E-09 | BOOK | 1 | 20.000 | Không | FILTERED |
| R-11 | E-10 | USB | 2 | 75.000 | Không | FILTERED |
| R-12 | E-01 | PEN | **4** | 5.000 | Có | CONFLICT với R-01 |
| R-13 | E-11 | BOOK | 3 | 20.000 | Có | ACCEPTED |

**Kết quả đúng:**

| Nhánh | Số lần nhận |
| --- | ---: |
| ACCEPTED | **7** |
| FILTERED | **2** |
| INVALID | **2** |
| DUPLICATE | **1** |
| CONFLICT | **1** |
| **INPUT** | **13** |

Đối soát:

\[
13=7+2+2+1+1
\]

Tổng theo SKU:

| SKU | Sự kiện accepted | Tổng sản phẩm | Tổng doanh thu |
| --- | ---: | ---: | ---: |
| BOOK | 3 | 6 | **120.000 VND** |
| PEN | 3 | 6 | **30.000 VND** |
| USB | 1 | 1 | **75.000 VND** |
| **Tổng** | **7** | **13** | **225.000 VND** |

Trong phần thực hành, hai cách triển khai phải tạo ra **cùng bảng kết quả trên**, kể cả khi một cách tạo các danh sách/record trung gian còn cách kia tránh phần lớn những biểu diễn ấy.

## 9. Java 17: phiên bản materialized và phiên bản one-pass

Mã đầy đủ dưới đây chủ ý giữ nghiệp vụ giống nhau để so sánh **cấu trúc dữ liệu cần cấp phát**, không khẳng định mức tăng tốc bằng một tỷ lệ chưa đo.

**Phiên bản A – materialized:**

~~~text
input
→ List đã chuẩn hóa (tạo Event mới)
→ List hợp lệ
→ Map dedup + List duy nhất
→ List selected
→ Map<SKU, Metric record> bằng Stream collector
~~~

**Phiên bản B – one-pass:**

~~~text
input → chuẩn hóa các giá trị cục bộ
      → validate / tra Map dedup
      → tăng bộ đếm nhánh
      → cập nhật MutableMetric theo SKU
      → đóng băng kết quả Metric để xuất
~~~

### 9.1. Chương trình hoàn chỉnh

Lưu thành **AllocationAwarePipelineDemo.java**, chạy với **Java 17 trở lên**:

~~~java
import java.util.*;
import java.util.stream.Collectors;

public class AllocationAwarePipelineDemo {
    record Event(
        String eventId,
        String sku,
        long quantity,
        long unitPriceVnd,
        boolean reportable
    ) {}

    record Payload(
        String sku,
        long quantity,
        long unitPriceVnd,
        boolean reportable
    ) {}

    record Metric(long events, long units, long revenueVnd) {
        static Metric from(Event e) {
            return new Metric(
                1L, e.quantity(),
                Math.multiplyExact(e.quantity(), e.unitPriceVnd())
            );
        }

        Metric plus(Metric other) {
            return new Metric(
                Math.addExact(events, other.events),
                Math.addExact(units, other.units),
                Math.addExact(revenueVnd, other.revenueVnd)
            );
        }
    }

    record Report(
        long input,
        long accepted,
        long filtered,
        long invalid,
        long duplicate,
        long conflict,
        Map<String, Metric> bySku
    ) {
        long totalRevenue() {
            return bySku.values().stream()
                .map(Metric::revenueVnd)
                .reduce(0L, Math::addExact);
        }
    }

    static String canonicalId(String id) {
        return id == null ? null : id.trim();
    }

    static String canonicalSku(String sku) {
        return sku == null ? null :
            sku.trim().toUpperCase(Locale.ROOT);
    }

    static Event normalize(Event e) {
        return new Event(
            canonicalId(e.eventId()),
            canonicalSku(e.sku()),
            e.quantity(), e.unitPriceVnd(), e.reportable()
        );
    }

    static String validationError(
        String id, String sku, long qty, long price
    ) {
        if (id == null || id.isBlank()) return "MISSING_ID";
        if (sku == null ||
            !(sku.equals("PEN") || sku.equals("BOOK")
                || sku.equals("USB"))) {
            return "INVALID_SKU";
        }
        if (qty <= 0L) return "INVALID_QUANTITY";
        if (price <= 0L) return "INVALID_PRICE";
        try {
            Math.multiplyExact(qty, price);
        } catch (ArithmeticException ex) {
            return "AMOUNT_OVERFLOW";
        }
        return null;
    }

    static Payload payload(Event e) {
        return new Payload(
            e.sku(), e.quantity(),
            e.unitPriceVnd(), e.reportable()
        );
    }

    // A: minh hoa nhieu danh sach va object trung gian.
    static Report materialized(List<Event> input) {
        List<Event> normalized = input.stream()
            .map(AllocationAwarePipelineDemo::normalize)
            .toList();

        List<Event> valid = new ArrayList<>();
        long invalid = 0L;
        for (Event e : normalized) {
            if (validationError(
                    e.eventId(), e.sku(),
                    e.quantity(), e.unitPriceVnd()) != null) {
                invalid++;
            } else {
                valid.add(e);
            }
        }

        Map<String, Payload> firstById = new HashMap<>();
        List<Event> unique = new ArrayList<>();
        long duplicate = 0L;
        long conflict = 0L;
        for (Event e : valid) {
            Payload proposed = payload(e);
            Payload first = firstById.putIfAbsent(
                e.eventId(), proposed
            );
            if (first == null) unique.add(e);
            else if (first.equals(proposed)) duplicate++;
            else conflict++;
        }

        List<Event> selected = unique.stream()
            .filter(Event::reportable)
            .toList();
        long filtered = unique.size() - selected.size();

        Map<String, Metric> bySku = selected.stream()
            .collect(Collectors.toMap(
                Event::sku,
                Metric::from,
                Metric::plus,
                TreeMap::new
            ));
        return new Report(
            input.size(), selected.size(), filtered,
            invalid, duplicate, conflict, bySku
        );
    }

    // State mutable duoc so huu boi DUY NHAT mot luong xu ly.
    static final class MutableMetric {
        private long events;
        private long units;
        private long revenueVnd;

        void add(long quantity, long unitPriceVnd) {
            // Tinh het gia tri moi truoc khi mutate state.
            long amount = Math.multiplyExact(
                quantity, unitPriceVnd
            );
            long nextEvents = Math.addExact(events, 1L);
            long nextUnits = Math.addExact(units, quantity);
            long nextRevenue = Math.addExact(
                revenueVnd, amount
            );
            events = nextEvents;
            units = nextUnits;
            revenueVnd = nextRevenue;
        }

        Metric snapshot() {
            return new Metric(events, units, revenueVnd);
        }
    }

    // B: khong can Event chuan hoa, valid/unique/selected List.
    static Report onePass(List<Event> input) {
        Map<String, Payload> firstById = new HashMap<>();
        Map<String, MutableMetric> stateBySku =
            new HashMap<>();

        long accepted = 0L;
        long filtered = 0L;
        long invalid = 0L;
        long duplicate = 0L;
        long conflict = 0L;

        for (Event raw : input) {
            String id = canonicalId(raw.eventId());
            String sku = canonicalSku(raw.sku());
            long quantity = raw.quantity();
            long price = raw.unitPriceVnd();
            boolean reportable = raw.reportable();

            if (validationError(
                    id, sku, quantity, price) != null) {
                invalid++;
                continue;
            }

            // Khong tao Payload moi khi key da ton tai.
            Payload first = firstById.get(id);
            if (first != null) {
                if (first.sku().equals(sku)
                    && first.quantity() == quantity
                    && first.unitPriceVnd() == price
                    && first.reportable() == reportable) {
                    duplicate++;
                } else {
                    conflict++;
                }
                continue;
            }

            firstById.put(
                id, new Payload(
                    sku, quantity, price, reportable)
            );
            if (!reportable) {
                filtered++;
                continue;
            }

            MutableMetric state = stateBySku.get(sku);
            if (state == null) {
                state = new MutableMetric();
                stateBySku.put(sku, state);
            }
            state.add(quantity, price);
            accepted++;
        }

        // Materialize CHI ket qua cuoi theo so SKU, khong theo N.
        Map<String, Metric> bySku = new TreeMap<>();
        stateBySku.forEach((sku, state) ->
            bySku.put(sku, state.snapshot()));
        return new Report(
            input.size(), accepted, filtered, invalid,
            duplicate, conflict, bySku
        );
    }

    static Event e(
        String id, String sku, long quantity,
        long unitPrice, boolean reportable
    ) {
        return new Event(
            id, sku, quantity, unitPrice, reportable
        );
    }

    public static void main(String[] args) {
        List<Event> input = List.of(
            e("E-01", " pen ", 2, 5_000, true),
            e("E-02", "BOOK", 1, 20_000, true),
            e("E-03", "PEN", 3, 5_000, true),
            e("E-04", "BOOK", 2, 20_000, true),
            e("E-05", "USB", 1, 75_000, true),
            e("E-06", "PEN", 1, 5_000, true),
            e("E-02", "BOOK", 1, 20_000, true),
            e("E-07", "PEN", 0, 5_000, true),
            e("E-08", "BOOK", 1, -2, true),
            e("E-09", "BOOK", 1, 20_000, false),
            e("E-10", "USB", 2, 75_000, false),
            e("E-01", "PEN", 4, 5_000, true),
            e("E-11", "BOOK", 3, 20_000, true)
        );

        Report baseline = materialized(input);
        Report fused = onePass(input);

        if (!baseline.equals(fused)
            || baseline.input() !=
                baseline.accepted() + baseline.filtered()
                + baseline.invalid() + baseline.duplicate()
                + baseline.conflict()
            || baseline.input() != 13L
            || baseline.accepted() != 7L
            || baseline.filtered() != 2L
            || baseline.invalid() != 2L
            || baseline.duplicate() != 1L
            || baseline.conflict() != 1L
            || !new Metric(3, 6, 120_000)
                .equals(baseline.bySku().get("BOOK"))
            || !new Metric(3, 6, 30_000)
                .equals(baseline.bySku().get("PEN"))
            || !new Metric(1, 1, 75_000)
                .equals(baseline.bySku().get("USB"))
            || baseline.totalRevenue() != 225_000L) {
            throw new IllegalStateException(
                "RECONCILIATION_FAILED"
            );
        }

        System.out.printf(
            Locale.ROOT,
            "input=%d accepted=%d filtered=%d"
                + " invalid=%d duplicate=%d conflict=%d%n",
            baseline.input(), baseline.accepted(),
            baseline.filtered(), baseline.invalid(),
            baseline.duplicate(), baseline.conflict()
        );
        baseline.bySku().forEach((sku, metric) ->
            System.out.printf(
                Locale.ROOT,
                "%s events=%d units=%d revenueVnd=%d%n",
                sku, metric.events(),
                metric.units(), metric.revenueVnd()
            )
        );
        System.out.println(
            "grandTotalVnd=" + baseline.totalRevenue()
        );
        System.out.println("baselineEqualsFused=true");
    }
}
~~~

Chạy:

~~~bash
javac AllocationAwarePipelineDemo.java
java AllocationAwarePipelineDemo
~~~

Đầu ra dự kiến:

~~~text
input=13 accepted=7 filtered=2 invalid=2 duplicate=1 conflict=1
BOOK events=3 units=6 revenueVnd=120000
PEN events=3 units=6 revenueVnd=30000
USB events=1 units=1 revenueVnd=75000
grandTotalVnd=225000
baselineEqualsFused=true
~~~

### 9.2. Vì sao one-pass tiết kiệm hơn về cấu trúc?

| Thành phần | Materialized | One-pass |
| --- | --- | --- |
| `Event` chuẩn hóa mới | Có thể tạo **một record cho mỗi input** | Dùng các giá trị cục bộ, không tạo record chuẩn hóa |
| `List<Event>` hợp lệ | Có | Không |
| `List<Event>` duy nhất | Có | Không |
| `List<Event>` selected | Có | Không |
| `Payload` cho dedup | Tạo trước `putIfAbsent`, kể cả lần nhận trùng | Chỉ tạo khi ID mới |
| Trạng thái nhóm | Immutable `Metric` từ mỗi event và kết quả merge | Một `MutableMetric` cho mỗi SKU |
| Kết quả cuối | `Map<SKU,Metric>` | Cũng `Map<SKU,Metric>` |
| Kiểm tra overflow | `Math.multiplyExact/addExact` | Cùng chính sách |
| Bất biến đầu ra | 13 = 7 + 2 + 2 + 1 + 1 | Cùng bất biến |

**Điểm đáng chú ý:** One-pass **vẫn cần** `Map<eventId,Payload>` để khử trùng lặp chính xác trong toàn batch. Tối ưu không thể xóa đi dữ liệu cần thiết cho hợp đồng.

Nếu \(N\) là số bản ghi nguồn, \(U\) là số ID hợp lệ duy nhất và \(K\) là số SKU:

- Bản materialized giữ thêm các danh sách trung gian có tổng số tham chiếu **tỷ lệ với \(N\)**; state dedup giữ **\(O(U)\)** phần tử; aggregate giữ **\(O(K)\)**.
- Bản one-pass không giữ các danh sách trung gian, nhưng vẫn có **\(O(U+K)\)** state.
- Trong ví dụ, **danh sách `input` đã nằm sẵn trong RAM**, nên tổng bộ nhớ chương trình vẫn có thành phần **\(O(N)\)** ở **cả hai cách**. Lợi ích one-pass rõ hơn khi dữ liệu được đọc **từng bản ghi từ nguồn** thay vì pre-load toàn bộ.

**Không kết luận one-pass luôn nhanh hơn:** vòng lặp có nhiều nhánh, `HashMap` lookup và thay đổi locality; Stream collector có thể được JIT tối ưu tốt. Phải **benchmark** đúng workload, dữ liệu và phiên bản JVM trước khi công bố kết quả hiệu năng.

### 9.3. Một khác biệt quan trọng: quyền sở hữu mutable state

`MutableMetric` trong one-pass **chỉ được một luồng cập nhật**. Không dùng nguyên trạng nó với:

~~~java
input.parallelStream().forEach(e -> {
    // KHONG cap nhat chung HashMap<String, MutableMetric>
    // trong nhieu thread ma khong co thiet ke dong bo.
});
~~~

Trong xử lý song song, có thể:

- Dùng accumulator **cục bộ mỗi partition/thread**, sau đó merge bằng phép toán hợp lệ.
- Dùng collector có **supplier, accumulator, combiner** phù hợp và không chia sẻ mutable container sai cách.
- Giữ keyed state trong một worker theo khóa hoặc dùng state backend có cơ chế đồng bộ.

**Đừng đổi tính đúng đắn concurrency để đổi lấy ít allocation.** Tối ưu chỉ được chấp nhận khi cả phép gộp, đếm replay và sink vẫn đúng.

## 10. Độ phức tạp và chi phí tài nguyên cần đánh giá

| Thao tác | Chi phí điển hình | Điểm cần lưu ý |
| --- | --- | --- |
| Quét \(N\) sự kiện | \(O(N)\) | Còn chi phí parse và đọc I/O |
| `HashMap.get/put` | Gần \(O(1)\) trung bình | Phụ thuộc hash, tải, collision, resize |
| `TreeMap.get/put` | \(O(\log K)\) | Duy trì thứ tự khóa, có chi phí nút |
| Giữ toàn bộ `List<Event>` | \(O(N)\) tham chiếu + đối tượng | Có thể kéo dài live set |
| Aggregate gọn theo SKU | \(O(K)\) state | Một số khóa nóng vẫn nghẽn |
| Exact dedup theo event ID | \(O(U)\) state | Luồng vô hạn cần retention/persistent state |
| Sort \(N\) sự kiện | \(O(N\log N)\) thời gian | Thường cần buffer tạm và giữ dữ liệu |
| Giữ top-k bằng heap | \(O(k)\) state, \(O(N\log k)\) điển hình | Khóa, tie-break và ordering phải cố định |
| Serialize lại toàn bộ object graph | Phụ thuộc số bytes và cấu trúc | Có thể chiếm nhiều CPU/network |

Không được lấy **Big-O** làm số đo thời gian thật. Hai phương án đều \(O(N)\) nhưng khác **số lần quét, số bytes chép, loại đối tượng, branch prediction, locality và hành vi GC**.

### 10.1. Cấp phát lại `HashMap` và `ArrayList`

`ArrayList` và `HashMap` có thể phải tăng capacity khi số phần tử tăng, gây cấp phát/copy/rehash. Khi biết trước **ước lượng kích thước đáng tin**, tạo capacity phù hợp có thể giảm lần mở rộng:

~~~java
List<Event> batch = new ArrayList<>(expectedBatchSize);
Map<String, Payload> dedup = new HashMap<>(estimatedUniqueKeys);
~~~

`estimatedUniqueKeys` là **gợi ý capacity**, không phải cam kết số phần tử thực tế hoặc số bucket chính xác. Đặt capacity quá lớn có thể làm phí heap và tăng chi phí khởi tạo; đừng cấp phát cho peak giả định rất xa nếu workload thường nhỏ.

Trong bài toán streaming, một bảng dedup không hết hạn vẫn sẽ tăng theo số ID mới. Pre-size không giải quyết **giới hạn bộ nhớ về lâu dài**.

## 11. Tối ưu các điểm shuffle, join và serialization

Giảm allocation trong một JVM chưa đủ nếu pipeline phân tán vẫn gửi quá nhiều dữ liệu qua mạng.

### 11.1. Giảm bytes trước shuffle

Ví dụ pipeline muốn tổng doanh thu theo SKU:

~~~text
Raw events  → parse/validate/dedup → (sku, amount)
                                     ↓
                                  shuffle
                                     ↓
                              group / aggregate
~~~

Chỉ shuffle **khóa SKU và amount cần thiết** thay vì cả JSON payload lớn sẽ giảm bytes truyền. Khi phép gộp phù hợp và các partition không chồng lấn, có thể **partial aggregate** trước shuffle:

~~~text
Worker A: (PEN, 10.000), (PEN, 15.000) → (PEN, 25.000)
Worker B: (PEN,  5.000), (BOOK,20.000) → (PEN,5.000),(BOOK,20.000)
Fan-in: PEN=30.000, BOOK=20.000
~~~

**Điều kiện:** cùng đơn vị VND, cùng cửa sổ/rule version, dedup đúng phạm vi và phép merge bảo toàn bất biến. Không được partial aggregate trước một phép join/filter có thể thay đổi tập đóng góp, trừ khi chứng minh được ngữ nghĩa tương đương.

### 11.2. Join và biểu diễn trung gian

Khi join dữ liệu đơn hàng với danh mục sản phẩm:

- Chỉ giữ các trường tham chiếu mà phép join và kết quả thật sự cần.
- Tránh **join ra object đầy đủ**, rồi lọc bỏ hầu hết các cột ngay sau đó.
- Nếu dùng lookup cache, xác định version/TTL và khi nào được phép dùng giá trị cũ.
- Khi cùng khóa xuất hiện ở nhiều nguồn, phân biệt join key với event dedup key.
- Nếu thực hiện batch hash join, giữ bảng nhỏ ở bộ nhớ có thể giảm shuffle; nhưng sai ước lượng kích thước có thể gây OOM.

### 11.3. Serialization có thể triệt tiêu lợi ích

Một object Java nhỏ không đồng nghĩa message truyền qua mạng nhỏ nếu serializer thêm metadata, field name, schema, framing hoặc encode dữ liệu nhiều lần. Chọn định dạng:

- Có schema rõ và version phù hợp.
- Không mang các trường không dùng.
- Có khả năng phân biệt null, missing, delete/tombstone.
- Có chi phí CPU/GC/bytes phù hợp.
- Không làm mất độ chính xác tiền, timestamp hoặc ID.

**Tối ưu size không được tự thay đổi định nghĩa dữ liệu**: giảm số chữ số tiền, cast timestamp hoặc lược bỏ before-image có thể khiến downstream sai ngay cả khi tốc độ tăng.

## 12. Batch, streaming và xử lý phân tán

### 12.1. Batch hữu hạn

Ở batch, có thể cân bằng tốc độ và bộ nhớ bằng:

1. Đọc dữ liệu theo chunk phù hợp, tránh load toàn bộ nếu không cần.
2. Chỉ parse trường cần thiết và ghi lỗi có đủ lineage.
3. Duyệt một lượt những phép toán tương thích.
4. Tích lũy theo khóa thay vì giữ list trong group khi chỉ cần count/sum.
5. Khi cần sort/join, đặt buffer/memory budget và spill ra đĩa nếu engine hỗ trợ.
6. Đối soát tổng input, accepted, filtered, invalid, duplicate, conflict và kết quả tổng hợp.

Một batch phải cần **kết quả cuối chính xác** có thể chọn fail-fast khi phép tổng tràn số hoặc dữ liệu trọng yếu thiếu. Không bỏ bản ghi lỗi để đạt KPI throughput đẹp rồi công bố tổng thiếu.

### 12.2. Streaming liên tục

Streaming có **nguồn không kết thúc**, nên “ít allocation mỗi bản ghi” chưa đủ. Cần giới hạn **số bản ghi đang đồng thời chờ xử lý** và **state được giữ**:

| Câu hỏi | Thiết kế cần chốt |
| --- | --- |
| **Đọc nguồn** | Bao nhiêu message/batch, buffer tối đa bao nhiêu? |
| **Giải mã** | Buffer nào có thể tái sử dụng và khi nào downstream đã đọc xong? |
| **Dedup** | Giữ key bao lâu, theo event time hay processing time? |
| **Window** | Tumbling/sliding/session, số window đang mở và allowed lateness? |
| **State** | Số key, state size và backend RAM/disk phân tầng? |
| **Backpressure** | Downstream chậm thì điều tiết, queue hoặc tạm dừng nguồn ra sao? |
| **Retry** | Có replay vượt thời hạn giữ state không? |
| **Checkpoint** | State, offset và sink được khôi phục nhất quán không? |

Một buffer tái sử dụng chỉ an toàn khi người nhận **không còn giữ tham chiếu** khi buffer được ghi đè. Nếu pipeline bất đồng bộ, cần cơ chế reference counting/ownership, copy phòng vệ hoặc buffer pool có hợp đồng release rõ ràng.

### 12.3. Phân tán và chi phí mạng

Khi chia cho nhiều worker:

- Projection và filter trước shuffle có thể giảm lượng bytes truyền.
- Partial aggregation có thể giảm số bản ghi fan-in nếu phép gộp hợp lệ.
- Mỗi worker cần quản lý **đỉnh bộ nhớ**, không chỉ mức trung bình.
- Hot keys và partition skew có thể gây nghẽn một worker dù tổng cluster còn nhiều RAM.
- Nhiều worker dùng chung mutable state không có đồng bộ có thể gây race và sai số liệu.
- Chuyển partition/rebalance cần migration state; không tự xóa dedup để tiết kiệm RAM nếu sẽ cho replay lọt.
- Checkpoint, serialization state và lưu bản sao cũng tiêu tốn tài nguyên; giảm object trên hot path có thể chuyển áp lực sang backend hoặc network.

**Không phải giảm copy ở mọi nơi**: một bản sao qua ranh giới process/thread giúp độc lập ownership và failure domain. Đôi khi một copy đúng chỗ vừa an toàn vừa nhanh hơn việc đồng bộ nhiều đối tượng mutable chia sẻ.

## 13. Đo thay vì đoán: phân tích hiệu năng và tính đúng

### 13.1. Đặt mục tiêu đo cụ thể

Một thay đổi nên trả lời:

- Giảm **bytes cấp phát trên mỗi sự kiện** bao nhiêu?
- Giảm **peak heap/live set** hay chỉ giảm số object ngắn hạn?
- Thay đổi **throughput (events/s)** và **end-to-end p95/p99 latency** thế nào?
- Có giảm **GC pause**, số lần GC hoặc mức sử dụng CPU không?
- Có tăng chi phí lookup, branch, contention hoặc serialize ở một điểm khác không?
- Khi tải tăng đột biến, **backpressure** và memory budget có còn ổn định?
- Kết quả nghiệp vụ và phân loại lỗi có **giống phiên bản trước** không?

### 13.2. Công cụ và cách kiểm chứng trên JVM

| Công cụ/kỹ thuật | Điều có thể quan sát | Lưu ý |
| --- | --- | --- |
| **JDK Flight Recorder (JFR)** | Allocation hotspots, CPU, GC, object statistics tùy event được bật | Cần cấu hình phù hợp; ghi đo cũng có overhead |
| **JVM GC logs** | Số lần GC, pause, heap usage trước/sau GC | Không cho biết trực tiếp nguyên nhân nghiệp vụ |
| **Heap dump/profiler** | Retained objects, đường giữ tham chiếu | Có thể nặng và chứa dữ liệu nhạy cảm |
| **JMH benchmark** | Throughput, average time, sample time, allocation khi có profiler phù hợp | Cần warmup, fork, tránh dead-code elimination |
| **Load test end-to-end** | Lag, p95/p99, network, backpressure, sink | Phản ánh cả connector/state/sink |
| **Differential/property tests** | Tính đúng giữa hai thuật toán | Không thay thế benchmark, nhưng bắt buộc trước tối ưu |

Ví dụ bật JFR cho một **ứng dụng Java thật** theo cấu hình môi trường:

~~~bash
java -XX:StartFlightRecording=filename=processing.jfr,dumponexit=true -jar processing-app.jar
~~~

Đây chỉ là **lệnh minh họa**; bài tập không yêu cầu thực thi hay tạo file JFR. Chạy profiling trong môi trường có quyền và dữ liệu phù hợp, không công bố heap dump chứa payload nhạy cảm.

### 13.3. Thử nghiệm công bằng

Để so hai cách materialized/one-pass:

1. Giữ cùng tập dữ liệu, schema, số lượng group, tỷ lệ lỗi, tỷ lệ duplicate và kích thước payload.
2. Giữ cùng JDK, GC, cấu hình heap, CPU và nguồn/sink.
3. Warm up đủ để JIT có cơ hội tối ưu.
4. Chạy nhiều lần độc lập, thu cả throughput và phân bố latency; không chỉ một thời gian đơn lẻ.
5. Không tính tạo input vào một bên nhưng không tính vào bên kia nếu đang đo riêng thuật toán.
6. Tránh loại bỏ kết quả tính toán hoặc để benchmark bị tối ưu toàn bộ vì không sử dụng đầu ra.
7. Xác minh **bằng đối soát đầu ra trước và sau mỗi đợt đo**.

Mục tiêu có thể là giảm **allocation rate/GC pause** trong khi throughput giữ nguyên; không phải mọi cải tiến đều thể hiện ở thời gian chạy một batch rất nhỏ.

## 14. Các lỗi tối ưu thường gặp

| Cách làm dễ sai | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Gọi `.toList()` sau mọi `map/filter` | Tạo nhiều danh sách trung gian | Nối các bước lười hoặc gộp vòng lặp khi ngữ nghĩa cho phép |
| Dùng `groupingBy(..., toList())` chỉ để tính `sum` | Giữ toàn bộ bản ghi trong mỗi nhóm | Aggregate trực tiếp theo khóa |
| Giữ object graph JSON đầy đủ suốt pipeline | Tăng parse, boxing, memory retention | Projection/typed decode khi đủ hợp đồng |
| Dùng `List<Long>` cho số đo đã có `long[]` | Boxing và chi phí object | Primitive arrays/streams khi hợp lý |
| Tạo `new Random/Pattern/formatter` trên hot path | Chi phí không cần thiết hoặc sai hành vi | Quản lý trạng thái, cache cấu hình an toàn |
| Tạo `new StringBuilder()` cho mỗi bản ghi | Có thể tạo buffer ngắn hạn quá nhiều | Tái sử dụng có ownership và capacity giới hạn |
| Dùng mutable object chung giữa thread | Race và state sai | Partition-local state hoặc đồng bộ phù hợp |
| Reuse buffer trước khi sink đọc xong | Payload bị thay đổi, dữ liệu hỏng | Ownership, copy phòng vệ hoặc release protocol |
| Giữ `subList` của list khổng lồ trong cache | Có thể giữ cả backing storage sống lâu | Copy đúng phần cần giữ nếu lifetime dài |
| Tự dùng zero-copy vì “luôn nhanh hơn” | Shared lifetime, pinning, GC/race | Đo bytes copy và rủi ro ownership |
| Pre-size hash table quá lớn | Lãng phí heap | Đo cardinality và giới hạn capacity |
| Chuyển `long` tiền thành `double` để giảm object | Mất chính xác tài chính | Giữ minor units hoặc decimal theo hợp đồng |
| Bỏ validation/quarantine vì “ít allocation hơn” | Dữ liệu lỗi lẫn vào hoặc biến mất | Giữ phân loại, tối ưu cách tạo thông tin lỗi |
| Dùng `parallelStream` và cập nhật `HashMap` chung | Không thread-safe | Collector đúng hoặc state theo partition |
| Dùng `Math.addExact` ở tổng nhưng nhân `int * int` trước | Tràn số ở phép trung gian | `Math.multiplyExact` trên kiểu được nâng đúng |
| Chỉ quan sát số object được tạo | Không thấy live set, network, CPU, GC | Đo nhiều chiều và end-to-end |

## 15. Hợp đồng kiểm thử tính tương đương khi tối ưu

**Tối ưu tài nguyên phải giữ nguyên kết quả nghiệp vụ** trừ khi thay đổi hợp đồng đã được phê duyệt. Một bộ test nên bao gồm:

| Tình huống | Điều phải giữ |
| --- | --- |
| Tập đầu vào rỗng | Không lỗi chia 0; report count/total đúng theo contract |
| Một bản ghi hợp lệ | Cùng SKU và amount ở hai cách |
| Nhiều SKU xen kẽ | Không trộn state giữa khóa |
| Cùng ID/payload | Duplicate không làm tăng aggregate |
| Cùng ID, payload khác | Conflict, không tự chọn giá trị mới |
| Null/missing/unknown SKU | Invalid với reason tương đương |
| Quantity/price âm hoặc 0 | Không cộng vào báo cáo |
| Nhân hoặc cộng vượt `long` | Đều phát hiện overflow, không công bố kết quả sai |
| Bản ghi hợp lệ nhưng ngoài phạm vi | FILTERED, không làm biến mất bộ đếm |
| Đảo thứ tự sự kiện độc lập | Final aggregate bằng nhau |
| Đảo thứ tự có conflict ID | Cần chính sách giữ bản/chọn version rõ, không giả định độc lập |
| Rerun sau crash | State/sink idempotent, không nhân đôi tác động |
| Ghi buffer bất đồng bộ | Không dùng lại buffer trước release |
| Dữ liệu đến muộn trong streaming | Tuân thủ window và revision policy |
| Thay partition khi phân tán | Gộp đúng theo khóa, không mất state |

### 15.1. Các bất biến hữu ích

Với 13 lần nhận từ ví dụ:

\[
N_{\mathrm{input}}=
N_{\mathrm{accepted}}+
N_{\mathrm{filtered}}+
N_{\mathrm{invalid}}+
N_{\mathrm{duplicate}}+
N_{\mathrm{conflict}}
\]

\[
13=7+2+2+1+1
\]

Và với 7 sự kiện accepted:

\[
\operatorname{sum}(\mathrm{lineAmount})
=\operatorname{sum}(\mathrm{revenueBySku})
=225000\ \text{VND}
\]

**Điều kiện so sánh:** cả hai phiên bản phải dùng cùng tập input, cùng cách chuẩn hóa, cùng thứ tự xét validation/dedup/filter, cùng phạm vi duy nhất của `eventId`, cùng chính sách overflow và cùng phiên bản quy tắc.

### 15.2. Đo được gì, chưa đo được gì?

Chương trình Java ở trên **kiểm tra tính tương đương kết quả**, nhưng **không đo**:

- Số byte cấp phát thực sự sau tối ưu JIT.
- Thời gian xử lý trên một triệu sự kiện.
- Tốc độ GC, tần suất safepoint và pause.
- Ảnh hưởng của input không vừa RAM, I/O hoặc network.
- Chi phí của dedup state khi tăng số ID duy nhất.
- Hiệu quả khi chạy multi-thread/distributed.

Vì vậy, không được ghi một con số “nhanh hơn 50%”, “ít RAM hơn 80%” hay “zero allocation” chỉ từ việc đọc code. Tính đúng có thể kiểm tra bằng bất biến, nhưng **hiệu năng phải đo**.

## 16. Tự kiểm tra

### Câu hỏi

1. Vì sao `.map().filter().toList()` thường ít materialization hơn `.map().toList()` rồi `.filter().toList()`?
2. `new ArrayList<>(existingList)` có deep-copy từng đối tượng trong list không?
3. Một cache giữ `subList(0,10)` của danh sách có một triệu phần tử có thể gây rủi ro bộ nhớ nào?
4. Vì sao `ByteBuffer.slice()` giúp tránh sao chép nhưng vẫn có nguy cơ dữ liệu hỏng?
5. Nếu pipeline chỉ cần `sum` theo SKU, vì sao `groupingBy(..., toList())` có thể tốn bộ nhớ hơn `Map<SKU,Accumulator>`?
6. Với 13 bản ghi mẫu, các nhánh accepted, filtered, invalid, duplicate và conflict có số lượng bao nhiêu?
7. Tổng doanh thu của PEN, BOOK và USB lần lượt là bao nhiêu VND?
8. Tối ưu one-pass có thể tự bỏ `Map<eventId,Payload>` nếu phải khử trùng lặp chính xác trong toàn batch không?
9. Tại sao dùng một `MutableMetric` chung trong `parallelStream().forEach()` không an toàn?
10. Tại sao `LongStream.sum()` không thay thế hoàn toàn `reduce(0L, Math::addExact)` nếu nghiệp vụ yêu cầu kiểm tra overflow?
11. Projection pushdown có thể nguy hiểm thế nào nếu bỏ cột cần phát hiện event ID conflict?
12. Một buffer được dùng lại ngay sau khi gọi `sendAsync(buffer)`. Khi nào có thể xảy ra lỗi?
13. Nếu phiên bản one-pass tạo ít đối tượng hơn trong mã nguồn, có thể khẳng định nó nhanh hơn trên mọi JVM không?
14. Những chỉ số nào cần đo để đánh giá tối ưu nếu throughput tăng nhưng p99 latency xấu đi?
15. Tại sao giữ nguyên `count` và `sum` chưa đủ nếu pipeline còn cần thống kê `min/max` có hỗ trợ DELETE?
16. Khi partial aggregate trước shuffle, điều kiện nào bảo đảm gộp các tổng từ nhiều worker là đúng?

### Gợi ý trả lời

1. Vì `map/filter` là thao tác lười, thường đi qua các bước mà không tạo danh sách giữa chúng; chỉ `.toList()` cuối materialize tập kết quả.
2. **Không.** Nó tạo cấu trúc danh sách mới nhưng các phần tử được tham chiếu vẫn là những object cũ.
3. View có thể giữ liên hệ với backing list/array, khiến vùng nhớ lớn không được giải phóng khi đáng ra có thể bỏ.
4. Vì view và parent dùng chung storage; upstream ghi lại buffer trước khi downstream dùng xong sẽ thay đổi bytes được quan sát.
5. `toList()` giữ các phần tử theo nhóm, còn accumulator chỉ giữ state cần thiết cho sum/count theo khóa.
6. **7 ACCEPTED, 2 FILTERED, 2 INVALID, 1 DUPLICATE, 1 CONFLICT**, tổng 13.
7. **PEN=30.000**, **BOOK=120.000**, **USB=75.000**, tổng **225.000 VND**.
8. **Không**, nếu không có cơ chế dedup tương đương khác; phạm vi chính xác theo ID cần lưu hoặc tra cứu trạng thái.
9. Vì `HashMap`/state mutable không thread-safe, có thể lost update hoặc làm hỏng invariant khi nhiều luồng ghi cùng khóa.
10. Vì `sum()` không tự ném khi tràn số nguyên; `Math.addExact` phát hiện overflow trong phép cộng.
11. Một bản ghi cùng ID nhưng payload khác có thể bị xem là replay hoặc biến mất; cần giữ thông tin đủ cho kiểm tra hợp đồng.
12. Khi việc gửi bất đồng bộ chưa hoàn tất và serializer/network vẫn đọc vùng nhớ ấy. Cần ownership/release hoặc copy an toàn.
13. **Không.** JIT, locality, branch, GC, nguồn/sink và kích thước tập ảnh hưởng; cần benchmark cùng workload.
14. Đo **allocation bytes/event, live set, GC pauses, p95/p99 latency, throughput, CPU, lag/backpressure**, cùng đối soát kết quả.
15. Vì khi xóa bản ghi tạo giá trị nhỏ nhất/lớn nhất, một số min/max đơn lẻ không đủ tìm cực trị kế tiếp; cần thêm state hoặc tái tính.
16. Các partial phải dùng cùng key/window/version/đơn vị, đại diện tập đóng góp không chồng lấn, có phép merge kết hợp phù hợp và sink chống retry trùng.

## Ghi nhớ

- **Giảm biểu diễn trung gian** có thể giảm số lượt quét, sao chép tham chiếu, object tạm và bộ nhớ sống, nhưng **không được thay đổi ngữ nghĩa** pipeline.
- **Stream API không tự materialize sau mỗi `map/filter`**; chính `toList`, `sorted`, `distinct`, collector và ranh giới lưu state mới quyết định nhiều loại chi phí.
- **Projection/filter pushdown và partial aggregation** có thể giảm nhiều bytes hơn tối ưu nhỏ ở cấp đối tượng, nhưng phải giữ validation, dedup và các điều kiện nghiệp vụ.
- **Accumulator theo khóa** tiết kiệm hơn việc giữ mọi phần tử khi chỉ cần `count/sum`, nhưng exact dedup vẫn có chi phí state theo khóa sự kiện.
- **Zero-copy là chia sẻ dữ liệu có kiểm soát**, không đồng nghĩa zero allocation; view, buffer pool và mutable state đều cần hợp đồng ownership/lifetime/thread-safety.
- **Batch, streaming và phân tán** có các chi phí khác nhau: heap, GC, state, checkpoint, network, shuffle, backpressure và retry.
- **Không tự tuyên bố nhanh hơn hoặc dùng ít RAM hơn khi chưa đo**; phải đo hiệu năng end-to-end và đối soát cùng kết quả trước/sau tối ưu.

Trong **DATA_PROCESSING**, mục tiêu cuối không phải tạo ít object nhất mà là tạo một pipeline **đúng dữ liệu, đúng kết quả, dễ khôi phục và sử dụng tài nguyên có kiểm soát**. Chỉ loại bỏ những bản sao, lần cấp phát hoặc biểu diễn trung gian **không cần cho hợp đồng, an toàn hay khả năng kiểm chứng** của các bước chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp.
