# Chi phí cấp phát đối tượng và lượng dữ liệu cần giữ sống

> **Chương:** Quản lý bộ nhớ  
> **Module:** DATA_ORIENTED_PROGRAMMING — tư duy lập trình lấy dữ liệu làm trung tâm: hợp đồng biểu diễn rõ ràng, giảm trạng thái biến đổi không cần thiết và tách xử lý khỏi mô hình dữ liệu. Bài học đặt quản lý bộ nhớ trong quan hệ với layout, cache locality, ECS, xử lý theo lô và SIMD; mọi lựa chọn phải được đánh giá trên workload thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **chi phí cấp phát đối tượng**, **tốc độ cấp phát**, **lượng dữ liệu sống (live set)**, **dữ liệu còn được giữ tham chiếu (retained set)** và **đỉnh bộ nhớ (peak)**.
2. Nhận diện allocation tạm từ object, array, closure, buffer, phép `map`/`filter` và serialize/deserialize.
3. Giải thích vì sao nhiều object ngắn hạn có thể tạo áp lực cho garbage collector (GC), còn tham chiếu sống lâu có thể giữ dữ liệu không còn cần.
4. Ước lượng lưu lượng cấp phát và live set từ kích thước bản ghi, tốc độ sự kiện và thời gian sống, đồng thời phân biệt giả định với số liệu thực đo.
5. Xác định ownership và vòng đời của dữ liệu theo function, request, batch, frame, session, cache và trạng thái bền vững.
6. Áp dụng projection, streaming, batching, reuse buffer, SoA/typed arrays, giới hạn cache và backpressure.
7. Phân biệt bản sao độc lập, view chia sẻ bộ nhớ, buffer được chuyển quyền sở hữu và shared memory.
8. Thiết kế benchmark đo allocation pressure, heap/RSS, thời gian GC, p95 latency và chi phí đầu cuối.
9. Nhận diện pooling và tối ưu cấp phát gây tăng phức tạp nhưng không đem lại lợi ích rõ.
10. Ra quyết định giữ hoặc loại bỏ tối ưu trên cơ sở tính đúng đắn, budget và workload đại diện.

## 2. Hai câu hỏi: cấp phát bao nhiêu và giữ sống bao lâu?

Trong hệ thống xử lý dữ liệu, cần tách hai câu hỏi:

- **Chương trình tạo ra bao nhiêu dữ liệu hoặc đối tượng mới trong một khoảng thời gian?**
- **Tại một thời điểm, chương trình buộc phải giữ lại bao nhiêu dữ liệu để tiếp tục đúng hợp đồng?**

Giả sử một dịch vụ nhận 50.000 sự kiện mỗi giây. Có hai cách tổ chức:

**Cách A:** Parse sự kiện, tính các chỉ số cần thiết rồi không giữ bản ghi. Nhiều object có thể được tạo, nhưng vòng đời ngắn.

**Cách B:** Parse và lưu mọi bản ghi vào mảng toàn cục không giới hạn. Số object được tạo tương tự, nhưng live set tăng theo thời gian.

Cả hai đều có allocation, nhưng rủi ro khác nhau:

- Cách A có thể tạo **allocation rate** cao và nhiều công việc GC.
- Cách B có thể tạo **retention không giới hạn**, tăng heap và cuối cùng hết bộ nhớ.

Mục tiêu không phải loại bỏ mọi phép cấp phát. Mục tiêu là **chỉ cấp phát những gì cần thiết và giữ sống dữ liệu trong thời gian hợp đồng yêu cầu**.

### 2.1. Ví dụ nhanh

```ts
type Event = Readonly<{
  id: string;
  timestampMs: number;
  amountVnd: number;
}>;

// Không có chính sách giới hạn: giữ tất cả event.
const history: Event[] = [];

function receive(event: Event): void {
  history.push(event);
}
```

Nếu `history` còn sống và chỉ tăng, GC không thể tự biết sự kiện nào đã không còn cần cho nghiệp vụ. Giảm kích thước từng event không làm mất đặc tính tăng không giới hạn này.

## 3. Các khái niệm bộ nhớ cần phân biệt

| Khái niệm | Định nghĩa sử dụng trong bài | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Allocation** | Hành động dành bộ nhớ cho object/cấu trúc | Tạo bao nhiêu mỗi request? |
| **Allocation rate** | Byte hoặc số object được cấp phát trên đơn vị thời gian | Có gây GC pressure không? |
| **Live set nghiệp vụ** | Dữ liệu thật sự còn cần để tạo kết quả đã cam kết | Có thể bỏ trường/event nào? |
| **Reachable/retained set** | Dữ liệu vẫn có đường tham chiếu từ các runtime roots | Ai đang giữ dữ liệu? |
| **Working set** | Dữ liệu thường xuyên được truy cập trong một pha xử lý | Cache/locality có tốt không? |
| **Capacity** | Số phần tử mà buffer có thể chứa trước khi grow | Có dự trữ quá nhiều không? |
| **Peak memory** | Mức bộ nhớ lớn nhất trong khoảng đo | Có vượt hạn mức tiến trình/container? |
| **Memory footprint** | Tổng bộ nhớ chương trình sử dụng theo thước đo đã chọn | Bao gồm những vùng nào? |
| **GC pressure** | Tải công việc quản lý/thu hồi bộ nhớ của GC | Tần suất và chi phí GC ra sao? |

### 3.1. Reachability không đồng nghĩa cần thiết

Một object có thể còn reachable nếu một Map, closure, listener hoặc queue vẫn giữ nó:

```ts
const pending: Array<{ id: string; payload: string }> = [];

function receive(id: string, payload: string): void {
  pending.push({ id, payload });
}
```

Nếu `pending` không bao giờ được dọn, các record vẫn reachable. Dù nghiệp vụ đã xử lý xong, GC vẫn không thể tự thu hồi chúng.

### 3.2. Live set tối thiểu không phải lúc nào cũng nhỏ

Có hệ thống thật sự phải giữ lịch sử vì yêu cầu audit, replay hoặc phục hồi sự cố. Khi đó, thiết kế có thể lưu lịch sử trong storage bền vững và chỉ giữ working set trong RAM. Không được giảm bộ nhớ bằng cách xóa thông tin phải lưu theo hợp đồng.

### 3.3. Peak có thể cao hơn nhiều mức ổn định

Một số thời điểm peak:

- Vừa giữ JSON bytes vừa materialize object tree.
- Chuyển từ AoS sang SoA khi cả hai layout còn sống.
- Grow buffer: bộ nhớ cũ và mới cùng tồn tại trong lúc copy.
- Sort tạo permutation hoặc clone tạm.
- Nhiều request đồng thời cùng giữ buffer riêng.

Quan sát duy nhất bộ nhớ ở cuối tác vụ có thể bỏ lỡ spike gây OOM giữa tác vụ.

## 4. Chi phí của một phép cấp phát

Một phép cấp phát không chỉ có payload:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Xin/chọn vùng chứa | Runtime dành chỗ cho object/buffer | Tạo object hoặc typed array |
| Khởi tạo | Ghi trường, tham chiếu và metadata | Constructor, object literal |
| Overhead cấu trúc | Header, alignment, capacity và chỉ mục nội bộ | Map, object, collection |
| Truy cập/di chuyển | Memory traffic, copy, cache miss | Grow, serialize, clone |
| Công việc GC | Theo dõi và thu hồi vùng không còn reachable | Object tạm qua nhiều request |
| Retention | Dữ liệu vẫn chiếm bộ nhớ | Queue, cache, session |
| Latency đuôi | Allocation hoặc GC ảnh hưởng thời gian đáp ứng | Request p95/p99 |

Đây là các **nguồn chi phí khả dĩ**, không phải quy tắc rằng mỗi object tạo một lần cấp phát hệ điều hành hay mỗi lần tạo object gây một lần GC. Runtime có allocator vùng, heap segments và những tối ưu nội bộ.

### 4.1. Không có kích thước object JavaScript cố định

```ts
const sample = { x: 1, y: 2, vx: 3, vy: 4 };
```

Chuẩn ECMAScript không bảo đảm số byte của object này. Kích thước thực tế có thể phụ thuộc engine, version, hidden classes/shapes, padding, representation của number, cách lưu property và GC.

Không được khẳng định object ở trên “chính xác 32 byte” chỉ vì có bốn số. Nếu cần ước tính, ghi rõ đó là giả định rồi kiểm tra bằng profiler trên runtime mục tiêu.

### 4.2. Tạo object không đồng nghĩa cấp phát vật lý

Engine có thể tối ưu một số object không thoát khỏi phạm vi hàm, hoặc tái sử dụng vùng bộ nhớ theo cách không quan sát được ở JavaScript. Vì vậy, số lần xuất hiện của dấu ngoặc object trong source không phải bộ đếm allocation thực tế.

### 4.3. Tối ưu allocation có thể làm tăng retention

Một object pool giảm số lần tạo mới nhưng chủ động giữ một lượng object sống lâu. Nếu pool có 50.000 object dự trữ để phục vụ peak chỉ xảy ra hiếm, live memory có thể tăng đáng kể. Hai chiều cần được đo riêng.

## 5. Mô hình ước lượng allocation rate và live set

Đặt:

- `R` = số event/giây.
- `A` = số byte cấp phát trung bình/event.
- `L` = thời gian một event cần giữ sống trung bình, tính theo giây.

Allocation rate sơ bộ:

\[
\text{Allocation rate} \approx R \times A
\]

Nếu hệ thống ở trạng thái ổn định, không có cache phụ và lifetime phân bố đơn giản, live payload sơ bộ:

\[
\text{Live payload} \approx R \times A \times L
\]

Đây là mô hình planning theo giả định, không phải công thức đo heap thực tế. Object overhead, buffer reserve, GC, traffic burst, thời gian sống khác nhau và native memory đều có thể ảnh hưởng số đo.

### 5.1. Ví dụ 50.000 event/giây

Giả sử theo thiết kế, mỗi event tạo 200 byte dữ liệu, **chỉ là giả định, không phải đo kích thước object**:

\[
50{,}000 \times 200 = 10{,}000{,}000\ \text{byte/s}
\]

Tức khoảng 10 MB/s lưu lượng cấp phát giả định.

Nếu dữ liệu sống 0,1 giây, payload đang sống xấp xỉ 1 MB. Nếu cần giữ 60 giây, payload có thể gần 600 MB, chưa kể overhead. Thời gian sống có thể quan trọng hơn việc tiết kiệm một vài byte mỗi object.

### 5.2. Retention tăng theo thời gian

Nếu mỗi giây thêm `R` phần tử và không bao giờ bỏ:

\[
N_{\mathrm{retained}}(T) \approx R \times T
\]

Trong trường hợp đó, cấu trúc lưu trữ có tăng trưởng theo thời gian. GC hoặc heap limit lớn hơn không sửa được đặc tính này; chỉ trì hoãn lúc hết nguồn lực.

### 5.3. Chi phí một yêu cầu và concurrency

Nếu một request tạm giữ 20 MB dữ liệu, 100 request đồng thời có thể giữ khoảng 2 GB payload, ngay cả khi mỗi request cuối cùng đều giải phóng đúng. Không được tính memory budget chỉ theo một request đơn lẻ.

## 6. Phân loại dữ liệu theo vòng đời

Một bài toán data-oriented cần hợp đồng **giá trị nào còn cần ở thời điểm nào**.

| Phạm vi | Ví dụ | Sự kiện kết thúc |
| --- | --- | --- |
| Một lần gọi hàm | Intermediate record | Hàm kết thúc và reference không thoát |
| Một batch | Buffer 1.000 dòng | Batch commit hoặc hủy có kiểm soát |
| Một request | DTO, validation errors | Trả response/abort |
| Một frame | Collision list tạm | Kết thúc frame/barrier |
| Một session | Selection, subscriptions | Logout/timeout |
| Một time window | 60 phút metric gần nhất | Bucket hết hạn |
| Cache | Kết quả truy vấn | Evict/TTL/invalidate |
| Vòng đời ứng dụng | Config, dictionary dùng chung | Reload hoặc shutdown |
| Bền vững | Audit log, order records | Chính sách retention của storage |

Câu hỏi quan trọng: **Ai sở hữu dữ liệu và sự kiện nào chấm dứt quyền giữ dữ liệu đó?**

Nếu câu trả lời là “không có sự kiện nào”, hãy kiểm tra liệu retention vô hạn có thật sự được yêu cầu.

### 6.1. Dữ liệu tạm nên có phạm vi tạm

Nếu một hàm tạo buffer cho transform rồi đưa buffer vào cache toàn cục vô tình, phạm vi sống chuyển từ một request sang toàn ứng dụng. Việc tái cấu trúc code không có giới hạn ownership có thể tạo leak ngay cả khi phép tính đã hoàn thành.

### 6.2. Dữ liệu bền vững không nhất thiết ở RAM

Nếu dữ liệu cần phục hồi sau restart, lưu nó trong database/file/log có hợp đồng. RAM có thể giữ snapshot hoặc index đang dùng, nhưng không mặc nhiên là nguồn sự thật duy nhất.

## 7. Garbage collection: thu hồi được gì?

JavaScript dùng garbage collection để quản lý phần lớn object. Các engine có chiến lược GC khác nhau; cách chia thế hệ, cách compaction và lịch thu gom là đặc điểm implementation, không phải hợp đồng ngôn ngữ.

Ở mức khái niệm:

1. Chương trình tạo object.
2. Khi object còn reachable, nó không được thu hồi chỉ vì nghiệp vụ không còn cần.
3. Khi object không còn reachable, runtime có thể thu hồi sau đó.
4. GC tiêu tốn tài nguyên và có thể ảnh hưởng CPU hoặc latency.
5. Thu hồi object không bảo đảm RSS giảm ngay theo cùng tỷ lệ.

### 7.1. Nhiều object ngắn hạn

Các phép `map`/`filter` hoặc xây DTO tạm có thể tạo nhiều object và array. Runtime thường có tối ưu cho dữ liệu ngắn hạn, nên không có quy tắc “tạo object mới luôn chậm”.

Nhưng nếu profiler cho thấy lượng allocation cao và GC nằm trong hot path, giảm object trung gian hoặc dùng buffer hợp lý có thể có ích.

### 7.2. Dữ liệu sống lâu

Một cache không giới hạn giữ tham chiếu tới dữ liệu, khiến dữ liệu không được giải phóng. Đây là vấn đề thiết kế vòng đời, không chỉ là cấu hình GC.

### 7.3. Memory leak theo nghĩa nghiệp vụ

Trong hệ thống có GC, leak thường là **unintended retention**: vẫn có reference đến dữ liệu không còn cần. Ví dụ một Map tăng mãi theo ID request cũ là ứng viên leak dù mọi object trong Map đều reachable hợp lệ theo runtime.

Một cache giới hạn để đáp ứng yêu cầu sản phẩm không phải leak chỉ vì có dữ liệu sống lâu.

## 8. Một pipeline tạo nhiều object trung gian

Giả sử đầu vào:

```ts
type RawOrder = Readonly<{
  id: string;
  quantity: number;
  priceVnd: number;
}>;

// Phụ thuộc ví dụ: hàm lấy dữ liệu từ nguồn đã xác thực.
declare function fetchOrders(): RawOrder[];

const raw: RawOrder[] = fetchOrders();

const valid = raw.filter((row) =>
  row.quantity > 0 && row.priceVnd >= 0
);

const normalized = valid.map((row) => ({
  id: row.id.trim(),
  amountVnd: row.quantity * row.priceVnd
}));

const total = normalized.reduce(
  (sum, row) => sum + row.amountVnd,
  0
);
```

Pipeline này có thể tạo mảng `valid`, mảng `normalized` và object mới ở mỗi phần tử normalized. Đây có thể là thiết kế rất dễ đọc và đủ nhanh cho workload nhỏ.

### 8.1. Phiên bản một lượt khi chỉ cần tổng

```ts
function totalAmountVnd(
  rows: readonly RawOrder[]
): number {
  let total = 0;

  for (const row of rows) {
    if (row.quantity <= 0 || row.priceVnd < 0) {
      continue;
    }

    const amount = row.quantity * row.priceVnd;
    if (!Number.isSafeInteger(amount)) {
      throw new RangeError("Thành tiền vượt miền an toàn");
    }

    total += amount;
    if (!Number.isSafeInteger(total)) {
      throw new RangeError("Tổng vượt miền an toàn");
    }
  }

  return total;
}
```

Hàm không cấp phát các mảng và record trung gian cho phép tính tổng. Tuy nhiên, nó không còn trả ra danh sách normalized hay xử lý `id`. **Chỉ coi hai cách là tương đương khi hợp đồng của caller thật sự chỉ yêu cầu tổng.**

Nếu cần cả output chi tiết, có thể lưu output vào một buffer/array đã định kích thước rồi tính tổng trong cùng lượt, nhưng vẫn phải bảo toàn dữ liệu cần thiết.

### 8.2. Đánh đổi dễ hiểu và hiệu năng

Với vài trăm record, code khai báo chuỗi `filter`/`map`/`reduce` có thể rõ ràng hơn và đủ nhanh. Với hàng triệu record mỗi giây, intermediate allocations có thể đáng kể. Profiling phải chỉ ra vấn đề trước khi đổi mô hình code.

## 9. Projection: chỉ giữ những trường cần dùng

Một event có thể chứa:

```ts
type EventRecord = Readonly<{
  id: string;
  userId: string;
  timestampMs: number;
  category: string;
  amountVnd: number;
  rawPayload: Record<string, unknown>;
  debugInfo: string;
}>;
```

Nếu dashboard chỉ cần tổng theo category trong 5 phút, cấu trúc nội bộ có thể là:

```ts
type CompactMetric = Readonly<{
  timestampMs: number;
  categoryCode: number;
  amountVnd: number;
}>;
```

Projection có thể giảm số trường cần giữ và lượng dữ liệu được xử lý trong hot path. Nhưng cần giữ đủ để:

- Tính metric theo hợp đồng.
- Xử lý late event, duplicate hoặc correction nếu được yêu cầu.
- Đối soát/replay khi cần.
- Tuân thủ quy tắc lưu dữ liệu và quyền riêng tư.
- Giải mã category code với schema/version phù hợp.

**Projection là quyết định dữ liệu nào thật sự cần sống; không phải cắt bớt đầu ra cần thiết để benchmark đẹp hơn.**

### 9.1. Dùng mã phân loại

Nếu category có tập giá trị nhỏ, dictionary encoding có thể thay chuỗi lặp bằng mã số. Cần giữ từ điển và version, bảo đảm mã không bị diễn giải khác sau thay đổi schema.

### 9.2. Đẩy projection về sớm

Có thể truy vấn chỉ cột cần thiết ở database hoặc chọn trường ở API. Điều này giảm network bytes, parse và live set. Nhưng decoder vẫn phải validate đúng ranh giới dữ liệu không tin cậy; không bỏ kiểm tra vì muốn giảm cấp phát.

## 10. AoS, SoA, typed arrays và per-entity objects

**AoS — Array of Structures:**

```ts
type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

const particles: Particle[] = [
  { x: 0, y: 0, vx: 1, vy: 2 },
  { x: 5, y: 6, vx: 3, vy: 4 }
];
```

**SoA — Structure of Arrays:**

```ts
type ParticleColumns = {
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
  count: number;
};

const columns: ParticleColumns = {
  x: new Float32Array([0, 5]),
  y: new Float32Array([0, 6]),
  vx: new Float32Array([1, 3]),
  vy: new Float32Array([2, 4]),
  count: 2
};
```

SoA với typed arrays có thể giảm số object theo từng entity và giúp lưu số liên tục. Nó cũng có thể cải thiện spatial locality cho system chỉ đọc một vài cột.

### 10.1. Chi phí bổ sung của SoA

- Các cột phải cùng số phần tử hoạt động và cùng thứ tự entity.
- Thêm/xóa/sort phải cập nhật các cột đồng bộ.
- ID ổn định phải tách khỏi vị trí vật lý khi slot có thể reuse.
- Cột optional cần validity hoặc sentinel có hợp đồng.
- Grow buffer có copy cost và peak memory.
- AoS ↔ SoA conversion có CPU, GC và memory cost.
- Typed arrays có miền số cố định; `Float32Array` có thể làm tròn.

### 10.2. Dung lượng số thô

Bốn cột `Float32Array` cho `N` entity:

\[
M_{\mathrm{numeric}} = 4 \times 4 \times N = 16N\ \text{byte}
\]

Với một triệu entity, bốn backing buffers số dùng khoảng 16.000.000 byte, xấp xỉ 15,26 MiB, chưa tính view objects, ID, index, capacity dư và dữ liệu khác.

Không thể so với một con số kích thước object JavaScript chung mà không đo trên engine thực.

### 10.3. SoA và SIMD

SoA có thể hỗ trợ vòng lặp truy cập tuần tự và tạo điều kiện cho compiler/JIT hoặc thư viện SIMD. Nhưng chỉ dùng `Float32Array` **không chứng minh CPU đang chạy chỉ thị SIMD**. Nếu parse/pack/serialize chiếm đa số thời gian, tối ưu kernel có thể ít tác động đầu cuối.

## 11. Cần tối ưu sự sống của dữ liệu trước số object

Giả sử có hai hướng:

- **Hướng A:** vẫn giữ một triệu event trong RAM, nhưng thay object thành các cột số nhỏ hơn.
- **Hướng B:** chỉ giữ tổng hợp theo phút, raw event được lưu ở storage bền vững khi cần.

Nếu hợp đồng dashboard chỉ cần aggregate, hướng B có thể giảm live set theo nhiều bậc lớn hơn. Hướng A vẫn giữ retention tăng theo thời gian nếu không có eviction.

Đây là thứ tự ưu tiên hữu ích:

1. Xác định dữ liệu thực sự cần giữ sống.
2. Đặt lifetime/retention policy.
3. Giới hạn concurrency và backlog.
4. Chọn layout phù hợp cách truy cập.
5. Chỉ sau đó tối ưu các phép cấp phát tạm trong hot path.

**Việc giảm sống lâu những dữ liệu không cần thiết thường quan trọng hơn đếm từng object tạm; nhưng chỉ profiling mới cho biết nút thắt thực.**


## 12. Cache: giữ dữ liệu có giới hạn và có lý do

Cache đánh đổi bộ nhớ lấy thời gian. Một cache tốt phải có **chính sách giữ gì, giữ tối đa bao nhiêu và khi nào bỏ**.

### 12.1. Cache không giới hạn

```ts
const cache = new Map<string, object>();

function remember(requestId: string, value: object): void {
  cache.set(requestId, value);
}
```

Nếu `requestId` luôn mới, Map tăng theo số request. GC không thu hồi value trong Map vì chúng vẫn reachable.

### 12.2. Cache giới hạn số entry

```ts
class BoundedCache<K, V> {
  private readonly data = new Map<K, V>();

  constructor(private readonly maxEntries: number) {
    if (!Number.isSafeInteger(maxEntries) ||
        maxEntries <= 0) {
      throw new RangeError("maxEntries phải dương");
    }
  }

  get(key: K): V | undefined {
    if (!this.data.has(key)) return undefined;

    const value = this.data.get(key) as V;

    // Di chuyển entry vừa được đọc về cuối Map.
    this.data.delete(key);
    this.data.set(key, value);
    return value;
  }

  set(key: K, value: V): void {
    this.data.delete(key);
    this.data.set(key, value);

    while (this.data.size > this.maxEntries) {
      const oldest = this.data.keys().next().value as K;
      this.data.delete(oldest);
    }
  }

  delete(key: K): boolean {
    return this.data.delete(key);
  }

  clear(): void {
    this.data.clear();
  }

  size(): number {
    return this.data.size;
  }
}
```

Đây là một mô hình LRU dựa trên insertion order của Map. Cache giới hạn số entry nhưng **không giới hạn số byte**, vì một value có thể chứa payload rất lớn.

### 12.3. Byte budget, TTL và invalidation

Một cache production có thể cần:

- `maxEntries` và `maxBytes`.
- Weighted size cho mỗi value, có cách ước lượng được quy định.
- TTL theo nguồn dữ liệu và thời điểm truy cập.
- Invalidation khi config/schema/record thay đổi.
- Phân vùng theo user/session/tenant nếu cần quyền truy cập.
- Metrics hit/miss, eviction, peak retained bytes.

TTL không tự bảo đảm cache nhỏ nếu expired entries không được loại bỏ hoặc lượng key đến nhanh hơn chính sách eviction.

### 12.4. Cache version

Nếu cache lưu dữ liệu đã decode theo schema, key nên có version hoặc phải invalidate khi schema thay đổi. Nếu không, dữ liệu cũ có thể được dùng như dữ liệu mới dù đã tiết kiệm được một số lần parse.

## 13. Closure, event listener và giữ tham chiếu khó nhìn thấy

Không phải mọi reference nằm trong một Map hiển thị rõ ràng. Closure, subscription, timer, queue hoặc callback cũng có thể giữ dữ liệu.

### 13.1. Listener sống lâu giữ object

```ts
type Listener<T> = (value: T) => void;

class Emitter<T> {
  private readonly listeners = new Set<Listener<T>>();

  subscribe(listener: Listener<T>): () => void {
    this.listeners.add(listener);

    return () => {
      this.listeners.delete(listener);
    };
  }

  emit(value: T): void {
    for (const listener of this.listeners) {
      listener(value);
    }
  }
}
```

Caller nên giữ hàm unsubscribe và gọi khi session/component kết thúc:

```ts
const unsubscribe = emitter.subscribe((event) => {
  consume(event);
});

// Khi session hoặc component hết vòng đời:
unsubscribe();
```

Nếu listener đóng trên object lớn, emitter sống lâu có thể giữ object đó. Việc bỏ biến cục bộ ở caller không đủ nếu callback vẫn nằm trong `listeners`.

### 13.2. Timer và Promise pending

Timer, pending Promise và event queue có thể giữ closure và dữ liệu đến khi callback được chạy hoặc bị hủy. Hãy xác định:

- Có API cancel hoặc unsubscribe không?
- Deadline và retry limit là bao nhiêu?
- Dữ liệu trong closure có cần giữ nguyên hay có thể giữ ID?
- Session kết thúc có dọn mọi callback liên quan không?

### 13.3. Retention hợp lệ khác leak

Subscription của một session đang hoạt động là retention hợp lệ. Listener của session đã hết hạn mà vẫn được emitter giữ là unintended retention.

## 14. Sliding window: ring buffer thay vì lưu mọi giá trị

Nếu chỉ cần 60 mẫu gần nhất, giữ toàn bộ lịch sử không phục vụ hợp đồng.

```ts
class RingOfSamples {
  private readonly values: Float64Array;
  private next = 0;
  private used = 0;

  constructor(capacity: number) {
    if (!Number.isSafeInteger(capacity) || capacity <= 0) {
      throw new RangeError("capacity phải dương");
    }
    this.values = new Float64Array(capacity);
  }

  push(value: number): void {
    if (!Number.isFinite(value)) {
      throw new RangeError("Giá trị phải hữu hạn");
    }

    this.values[this.next] = value;
    this.next = (this.next + 1) % this.values.length;
    this.used = Math.min(this.used + 1, this.values.length);
  }

  snapshotOldestFirst(): number[] {
    const result: number[] = [];
    const start = (
      this.next - this.used + this.values.length
    ) % this.values.length;

    for (let i = 0; i < this.used; i++) {
      result.push(
        this.values[(start + i) % this.values.length]
      );
    }
    return result;
  }

  size(): number {
    return this.used;
  }
}
```

Đặc tính:

- Bộ nhớ backing buffer là `O(capacity)`, không phụ thuộc tổng số lần `push`.
- Thêm một giá trị có thời gian `O(1)`.
- Snapshot tạo mảng mới với các giá trị có ý nghĩa.
- Khi đầy, giá trị cũ nhất được ghi đè.

Nếu yêu cầu cửa sổ theo **thời gian** chứ không theo số lượng, cần thêm timestamp và chính sách loại bỏ mẫu ngoài cửa sổ. Ring buffer đếm mẫu không tự làm việc đó.

### 14.1. Ring buffer còn cần memory budget

Đừng dùng capacity không tin cậy từ request để cấp buffer khổng lồ. Cần validation theo giới hạn sản phẩm, ví dụ max samples cho mỗi session và max concurrent sessions.

## 15. Streaming và xử lý theo lô có backpressure

Một cách dễ gây peak cao:

```ts
async function collectBeforePersist<T>(
  source: AsyncIterable<T>,
  persistRows: (rows: readonly T[]) => Promise<void>
): Promise<void> {
  const allRows: T[] = [];

  for await (const row of source) {
    allRows.push(row);
  }

  await persistRows(allRows);
}
```

Nếu nguồn lớn hoặc vô hạn, `allRows` tăng không giới hạn.

### 15.1. Xử lý từng batch

```ts
async function processInBatches<T>(
  source: AsyncIterable<T>,
  batchSize: number,
  persist: (batch: readonly T[]) => Promise<void>
): Promise<void> {
  if (!Number.isSafeInteger(batchSize) || batchSize <= 0) {
    throw new RangeError("batchSize không hợp lệ");
  }

  let batch: T[] = [];

  for await (const item of source) {
    batch.push(item);

    if (batch.length === batchSize) {
      const ready = batch;
      batch = [];
      await persist(ready);
    }
  }

  if (batch.length > 0) {
    await persist(batch);
  }
}
```

Cách này:

- Chỉ chủ động nhận thêm từ iterator sau khi `await persist` hoàn tất ở điểm full batch.
- Không cần materialize toàn bộ stream thành mảng.
- Giữ mỗi batch consumer tối đa `batchSize` phần tử, cộng các dữ liệu khác đã có reference.

Nhưng **không bảo đảm toàn pipeline dùng bộ nhớ hằng số**. Upstream, thư viện network, queue trung gian và sink vẫn có thể buffer vô hạn. Phải kiểm tra end-to-end.

### 15.2. Batch size và đánh đổi

| Batch nhỏ | Batch lớn |
| --- | --- |
| Working set nhỏ | Có thể tăng throughput |
| Phản hồi/abort nhanh hơn | Ít overhead gọi hàm/transaction hơn |
| Nhiều lời gọi I/O hơn | Peak và latency batch cao hơn |
| Có thể tốn phí điều phối | Có thể gặp GC spike hoặc OOM |

Không có batch size mặc định tốt nhất. Đo throughput, p95 latency, peak heap/RSS và recovery khi sink chậm.

### 15.3. Retry phải có quota

Nếu `persist` thất bại, cần quy định:

- Có giữ batch trong RAM khi retry không?
- Số batch pending tối đa?
- Số lần retry, deadline và backoff?
- Có idempotency key để retry không ghi trùng không?
- Khi shutdown, dữ liệu chưa commit được xử lý ra sao?

Retry queue không giới hạn có thể phá hỏng lợi ích của streaming.

### 15.4. Backpressure và admission control

Khi tốc độ vào cao hơn tốc độ xử lý lâu dài, queue tăng. Các hướng:

- Dừng/giảm tốc độ đọc upstream.
- Giới hạn concurrent consumers.
- Trả overload/retry-after theo hợp đồng API.
- Chuyển pending sang storage có quota.
- Lấy mẫu hoặc bỏ dữ liệu theo chính sách nếu nghiệp vụ cho phép.

Không sửa overload bằng một mảng pending không giới hạn.

## 16. Ownership: ai được giữ, sửa và giải phóng buffer?

Một thiết kế quản lý bộ nhớ cần trả lời:

1. Ai tạo buffer?
2. Ai có quyền đọc, ai có quyền ghi?
3. Caller có được giữ view sau callback không?
4. Khi nào buffer bị recycle, detach hoặc grow?
5. Khi nào cần bản sao độc lập?
6. Có được chuyển quyền sở hữu qua worker không?

### 16.1. `subarray` và `slice`

```ts
const bytes = new Uint8Array([10, 20, 30, 40]);

const view = bytes.subarray(1, 3);
const copy = bytes.slice(1, 3);

view[0] = 99;

console.log(bytes[1]); // 99: cùng backing buffer
console.log(copy[0]);  // 20: bản sao độc lập
```

- `subarray` tạo view dùng chung backing buffer, không copy payload.
- `slice` sao chép dữ liệu phần tử sang một buffer riêng.
- View có thể đọc dữ liệu bị ghi đè nếu workspace reuse buffer.
- Snapshot cần giữ lâu nên copy hoặc có hợp đồng ownership đảm bảo dữ liệu không đổi.

### 16.2. `Readonly` không làm typed array bất biến

```ts
const state: Readonly<{ values: Float32Array }> = {
  values: new Float32Array([1, 2])
};

state.values[0] = 7; // Vẫn sửa được phần tử.
```

`Readonly` giới hạn thay thế thuộc tính qua type, không tự cấm mutation phần tử typed array. Cần encapsulation, copy hoặc ownership protocol rõ.

### 16.3. Xác định thời điểm release

Một số event kết thúc hợp lệ:

- Batch persist thành công.
- Request hoàn tất hoặc bị abort.
- Frame render kết thúc và barrier đã qua.
- Session logout/timeout.
- Job hoàn tất hoặc bị hủy.
- Cache entry hết hạn/invalidate.

Nếu không có điểm kết thúc, retention có thể âm thầm kéo dài.

## 17. Buffer reuse, preallocation và capacity

Nếu một system cần buffer cùng dạng qua nhiều frame, có thể giữ workspace và dùng lại.

```ts
class SumWorkspace {
  private scratch = new Float64Array(0);

  ensureCapacity(size: number): Float64Array {
    if (!Number.isSafeInteger(size) || size < 0) {
      throw new RangeError("size không hợp lệ");
    }

    if (this.scratch.length < size) {
      const capacity = Math.max(
        size,
        this.scratch.length * 2,
        4
      );
      this.scratch = new Float64Array(capacity);
    }

    return this.scratch.subarray(0, size);
  }
}
```

Lợi ích: khi `size` nhỏ hơn capacity, có thể tránh cấp backing buffer mới. Đổi lại:

- Buffer lớn được giữ lâu giữa các lượt dù không dùng.
- Caller giữ view quá lâu có thể đọc dữ liệu đã bị thay đổi.
- Hai tác vụ đồng thời có thể ghi đè workspace của nhau.
- Grow tạo buffer mới, trong khi view cũ vẫn trỏ buffer cũ.

**Hợp đồng:** view từ workspace chỉ có hiệu lực trong pha tính toán đã công bố; caller muốn giữ lâu phải copy.

### 17.1. Capacity khác active length

\[
\text{utilization} =
\frac{\text{active elements}}{\text{capacity}}
\]

Một store có capacity một triệu nhưng active chỉ 100.000 phần tử có thể vẫn giữ backing buffer theo capacity. Dự trữ giúp tránh grow nhưng tiêu thụ RAM; cần đo peak active count và tần suất tăng.

### 17.2. Grow có peak memory

Khi grow typed array:

1. Cấp backing buffer mới.
2. Copy dữ liệu cũ.
3. Cập nhật reference active.
4. Buffer cũ chỉ được thu hồi khi không còn reachable.

Nếu buffer cũ 200 MB và mới 400 MB, trong lúc copy có thể cần ít nhất 600 MB cho hai buffers, chưa tính dữ liệu khác. Peak có thể gây OOM dù dung lượng ổn định sau grow chỉ 400 MB.

### 17.3. Tăng capacity theo hệ số

Nếu cấp đúng thêm một phần tử sau mỗi lần hết chỗ, tổng số byte copy có thể rất lớn. Growth factor có thể giảm tần suất copy nhưng làm tăng bộ nhớ dự trữ. Chọn hệ số theo mô hình tăng và memory budget thực, không mặc định một con số tối ưu.

## 18. Object pooling: cần bằng chứng, không phải phản xạ

Object pool giữ object để tái sử dụng thay vì tạo mới. Nó có thể giảm allocation rate nhưng làm tăng live set và phức tạp hóa vòng đời.

### 18.1. Khi pooling có thể hữu ích

- Hệ thống tạo/hủy rất nhiều object có shape đồng nhất.
- Profiler cho thấy allocation hoặc GC thật sự là bottleneck.
- State reset đơn giản, có kiểm thử.
- Không có reference thoát khỏi lease sau release.
- Pool có giới hạn capacity.
- Không có vấn đề isolation khi dữ liệu thuộc người dùng/tenant khác nhau.

### 18.2. Khi pooling có thể hại

- Object nhỏ, vòng đời ngắn đã được GC xử lý hiệu quả.
- Pool giữ nhiều object sau peak hiếm gặp.
- Reset thiếu trường tham chiếu.
- Callback async giữ reference đến object đã release.
- Pool bị dùng đồng thời mà không có synchronization.
- Object còn dữ liệu nhạy cảm từ request trước.

### 18.3. Truyền scratch output thay vì tạo object tạm

```ts
type Vec2 = { x: number; y: number };

function scaleInto(
  input: Readonly<Vec2>,
  factor: number,
  output: Vec2
): void {
  output.x = input.x * factor;
  output.y = input.y * factor;
}

const scratch: Vec2 = { x: 0, y: 0 };

scaleInto({ x: 2, y: 3 }, 5, scratch);
console.log(scratch); // { x: 10, y: 15 }
```

Ví dụ minh họa API nhận output buffer do caller sở hữu. Nó không chứng minh tăng tốc nếu chưa đo; hơn nữa, object input literal vẫn được tạo trong ví dụ. Hot loop có thể nhận hai cột số thay vì tạo object per-element.

### 18.4. Stale references khi pool reuse

Nếu callback giữ reference tới object đã release và pool cấp nó cho request mới, callback cũ có thể đọc dữ liệu mới. Đây là lỗi lifetime tương tự reuse slot trong ECS.

Giải pháp: giới hạn lease, không để reference thoát phạm vi, dùng handle + generation, copy khi cần giữ lâu hoặc bỏ pooling nếu không kiểm soát được.

## 19. ECS và vòng đời slot/entity

ECS có thể dùng handle gồm `index` và `generation` để phân biệt hai vòng đời sử dụng cùng slot.

```text
T1: entity A = (index=12, generation=4)
T2: destroy A, dọn component/index
T3: slot 12 được tái sử dụng
T4: entity B = (index=12, generation=5)

Handle A cũ không hợp lệ với entity B.
```

Khi reuse slot:

- Component cũ phải được dọn.
- Sparse/dense index và mapping của entity di chuyển phải cập nhật.
- Free list chỉ chứa slot đã hoàn tất cleanup.
- Command buffer phải giữ full handle, không chỉ index.
- Không giữ view component qua structural change nếu storage có thể di chuyển.
- Nếu generation có giới hạn số bit, cần chiến lược wrap/retire/epoch.

Tái sử dụng slot giúp hạn chế tạo cấu trúc mới, nhưng không thể bỏ lifecycle invariants chỉ để giảm allocation.

## 20. Copy, transfer và shared memory

Khi đưa buffer qua worker hoặc subsystem, ba mô hình có ý nghĩa khác nhau:

| Mô hình | Dữ liệu có được sao chép? | Ownership |
| --- | --- | --- |
| **Copy** | Bản sao có backing memory riêng | Hai bên độc lập |
| **Transfer ArrayBuffer** | Có thể chuyển backing store mà không copy payload | Bên gửi bị detach sau transfer thành công |
| **SharedArrayBuffer** | Nhiều bên truy cập chung | Cần giao thức đồng bộ và memory ordering |

### 20.1. Transfer ArrayBuffer

Trong môi trường có API worker:

```ts
const buffer = new ArrayBuffer(1024);
const values = new Float32Array(buffer);

worker.postMessage({ buffer }, [buffer]);

// Sau khi transfer thành công, buffer bên gửi bị detach.
// Không tiếp tục dùng values như vùng dữ liệu còn hợp lệ.
```

Metadata khác trong message có thể vẫn chịu structured clone. Transfer buffer không tự biến toàn bộ payload thành zero-copy nếu có các object khác hoặc xử lý trung gian.

### 20.2. SharedArrayBuffer không tự an toàn

Để chia sẻ bộ nhớ giữa worker, cần:

- Quyền ghi theo phase/partition hoặc khóa.
- Atomic operations/barrier khi cần.
- Thông báo dữ liệu đã sẵn sàng.
- Format dữ liệu/version.
- Quy tắc lifetime và xử lý worker chết.
- Phân vùng tránh contention nếu workload cho phép.

Không chọn shared memory chỉ vì giảm copy; synchronization có thể tốn hơn copy ở kích thước nhỏ.

## 21. Case study: tổng hợp sự kiện theo phút

Yêu cầu: hiển thị số lượng và tổng tiền theo category cho **60 phút gần nhất**, có chính sách sự kiện đến trễ và chống trùng đã được quy định riêng.

Dữ liệu đầu vào:

```ts
type MetricEvent = Readonly<{
  id: string;
  timestampMs: number;
  category: string;
  amountVnd: number;
  rawPayload: unknown;
}>;
```

### 21.1. Giữ toàn bộ lịch sử

```ts
const history: MetricEvent[] = [];

function onMetricEvent(event: MetricEvent): void {
  history.push(event);
}
```

Vấn đề:

- `history` không có eviction.
- Giữ `rawPayload` dù dashboard có thể chỉ cần tổng.
- Truy vấn dễ phải quét lại toàn bộ lịch sử.
- Chưa có chính sách cho timestamp tương lai, late event hoặc duplicate.

### 21.2. Aggregate theo bucket

```ts
type Bucket = {
  count: number;
  totalAmountVnd: number;
};

type MinuteIndex = Map<string, Bucket>;
const buckets = new Map<number, MinuteIndex>();

const MILLIS_PER_MINUTE = 60_000;

function addMetricEvent(event: MetricEvent): void {
  if (
    !Number.isSafeInteger(event.timestampMs) ||
    !Number.isSafeInteger(event.amountVnd) ||
    event.amountVnd < 0 ||
    typeof event.category !== "string" ||
    event.category.length === 0
  ) {
    throw new RangeError("Metric không hợp lệ");
  }

  const minute = Math.floor(
    event.timestampMs / MILLIS_PER_MINUTE
  );

  let byCategory = buckets.get(minute);

  if (byCategory === undefined) {
    byCategory = new Map<string, Bucket>();
    buckets.set(minute, byCategory);
  }

  const current = byCategory.get(event.category) ?? {
    count: 0,
    totalAmountVnd: 0
  };

  const nextCount = current.count + 1;
  const nextTotal =
    current.totalAmountVnd + event.amountVnd;

  if (!Number.isSafeInteger(nextCount) ||
      !Number.isSafeInteger(nextTotal)) {
    throw new RangeError("Bucket vượt miền an toàn");
  }

  byCategory.set(event.category, {
    count: nextCount,
    totalAmountVnd: nextTotal
  });
}
```

Đây là ví dụ khái niệm. Production cần bổ sung **validation timestamp theo cửa sổ hiện tại và thời gian đến trễ**, deduplication theo ID nếu hợp đồng yêu cầu, version category và xử lý các phép cập nhật nhiều bucket nếu cần transaction.

### 21.3. Evict bucket hết hạn

```ts
function evictOldMinutes(nowMs: number): void {
  if (!Number.isSafeInteger(nowMs)) {
    throw new RangeError("Thời gian không hợp lệ");
  }

  const currentMinute = Math.floor(
    nowMs / MILLIS_PER_MINUTE
  );
  const oldestAllowed = currentMinute - 59;

  for (const minute of buckets.keys()) {
    if (minute < oldestAllowed) {
      buckets.delete(minute);
    }
  }
}
```

Hàm phải được gọi theo lịch hoặc tại boundary phù hợp; nếu nguồn được phép gửi thời gian tương lai tùy ý, Map vẫn có thể tăng vô hạn. Cần validate thời gian trước khi insert và giới hạn số category/bucket.

### 21.4. Dữ liệu nào phải tồn tại ngoài RAM?

Nếu cần audit/replay hoặc sửa event cũ, chỉ lưu aggregate trong RAM không đủ. Có thể ghi raw event vào storage bền vững theo retention policy, còn heap chỉ giữ bucket phục vụ truy vấn hiện tại. Khi đó xác định source of truth và cơ chế backfill/reconciliation.

### 21.5. Ý nghĩa về quản lý bộ nhớ

Cách aggregate có thể vẫn tạo object bucket mới ở mỗi lần cập nhật, nhưng retained set phụ thuộc số phút × số category thay vì tổng event từng nhận. Đây có thể là cải thiện lớn về **dữ liệu cần giữ sống**, ngay cả trước khi tối ưu object tạm.

## 22. Memory budget cho queue, cache và concurrent requests

Giả sử:

- `C`: số request đồng thời.
- `Q`: số batch pending tối đa mỗi request.
- `B`: byte payload tối đa mỗi batch.
- `K`: cache byte budget.
- `H`: bộ nhớ nền và dữ liệu shared.

Một ước lượng payload theo giả định:

\[
M_{\mathrm{payload}} \approx C \times Q \times B + K + H
\]

Phải cộng headroom cho parse, clone, GC, native/external buffers, batch spikes và fragmentations. Công thức không tự tạo upper bound nếu input và queue không có quota thực thi.

### 22.1. Giới hạn có ích

- Max request bytes và nesting depth.
- Max rows mỗi batch.
- Max concurrent in-flight requests.
- Max queue length/bytes.
- Max retry attempts và backlog.
- Max cache entries/bytes/TTL.
- Max số entity/component trong World.
- Max buffer capacity sau preallocation.

### 22.2. Admission control

Khi vượt quota, hệ thống có thể từ chối request, giảm concurrency, phát backpressure hoặc đẩy sang storage có kiểm soát. Việc từ chối/giảm tốc độ phải nằm trong hợp đồng API và giám sát, không trở thành silent data loss.

**Một cấu hình ghi trong tài liệu mà không được enforce tại ranh giới nhận dữ liệu không tạo ra giới hạn bộ nhớ.**


## 23. Đo bộ nhớ đúng loại: heap, external và RSS

Các chỉ số khác nhau trả lời những câu hỏi khác nhau:

- **Heap used:** số byte runtime báo đang dùng trong managed heap của nó.
- **Heap total/capacity:** managed heap runtime đã dành hoặc đang quản lý.
- **External/ArrayBuffer:** bộ nhớ backing buffers hoặc tài nguyên bên ngoài managed heap theo cách runtime thống kê.
- **RSS (resident set size):** các trang bộ nhớ của tiến trình đang cư trú trong RAM; không đồng nghĩa riêng live JavaScript objects.
- **Peak:** giá trị cao nhất trong khoảng đo; quan trọng khi container hoặc tiến trình có memory limit.

Với Node.js, `process.memoryUsage()` thường trả các trường `rss`, `heapTotal`, `heapUsed`, `external` và `arrayBuffers`. Nội dung chính xác phụ thuộc runtime/version; nó không phải API đếm số object được cấp phát.

### 23.1. Ví dụ lấy mẫu Node.js

```ts
type MemorySnapshot = Readonly<{
  label: string;
  timestampMs: number;
  rssBytes: number;
  heapUsedBytes: number;
  heapTotalBytes: number;
  externalBytes: number;
  arrayBufferBytes: number;
}>;

function memorySnapshot(label: string): MemorySnapshot {
  const memory = process.memoryUsage();

  return {
    label,
    timestampMs: performance.now(),
    rssBytes: memory.rss,
    heapUsedBytes: memory.heapUsed,
    heapTotalBytes: memory.heapTotal,
    externalBytes: memory.external,
    arrayBufferBytes: memory.arrayBuffers
  };
}
```

Ví dụ dành cho Node.js, không phải TypeScript chạy trực tiếp trong mọi browser. Nếu dự án cần type definitions, dùng typings của môi trường đích. `performance.now()` phù hợp cho đo thời gian đơn điệu, không phải timestamp đồng hồ hệ thống.

### 23.2. Vì sao heapUsed không đủ?

Một chương trình có thể cấp backing buffers lớn cho typed arrays hoặc module native. Phần dung lượng đó không nhất thiết được phản ánh như JavaScript object payload trong heapUsed. Tùy runtime, external/arrayBuffers và RSS có thể cho bức tranh khác.

### 23.3. Vì sao snapshot trước/sau không phải allocation rate?

Một object có thể được cấp phát, sử dụng rồi thu hồi giữa hai snapshot. Chênh lệch heapUsed gần 0 không chứng minh chương trình không cấp phát. Muốn đo allocation rate cần allocation profiler, instrumentation hoặc bộ đếm phù hợp runtime.

### 23.4. Vì sao RSS không giảm sau GC?

Runtime hoặc allocator có thể giữ memory đã reserve để tái sử dụng; GC cũng không luôn trả trang cho hệ điều hành ngay. Không xem một lần RSS không giảm là bằng chứng duy nhất của leak.

## 24. Đọc đồ thị bộ nhớ theo thời gian

### 24.1. Dạng sawtooth quanh mức nền

```text
Bộ nhớ
   |
   |     /\       /\       /\
   |    /  \     /  \     /  \
   |___/    \___/    \___/    \___
   +--------------------------------> thời gian
```

Đây có thể là hành vi bình thường khi allocation tăng heap rồi GC thu hồi. Chưa đủ để kết luận GC quá nhiều hoặc không có vấn đề.

### 24.2. Mức nền tăng dần

```text
Bộ nhớ
   |
   |                  /\   /\
   |              /\ /  \_/  \
   |         /\  /  \
   |    /\  /  \/
   |___/  \/
   +--------------------------------> thời gian
```

Nếu mức đáy sau collection tăng theo số request đã hoàn thành, cần kiểm tra unintended retention. Tuy nhiên, cache warming, JIT hoặc một workload thay đổi cũng có thể làm baseline tăng một thời gian rồi đạt plateau.

### 24.3. Spike giữa tác vụ

```text
Bộ nhớ
   |
   |          /\
   |         /  \
   |________/    \___________________
   +--------------------------------> thời gian
```

Spike có thể đến từ một batch lớn, clone, sort, buffer grow hoặc concurrency tăng. Live memory sau đó nhỏ không làm spike trở nên an toàn nếu vượt container limit.

### 24.4. Quy trình tìm nguyên nhân

1. Ghi kích thước workload và concurrency theo thời gian.
2. Phân biệt heap, RSS và external.
3. Xác định object/type nào tăng.
4. Tìm root/reference path khiến object còn reachable.
5. Xác nhận dữ liệu đó có thật sự còn cần theo hợp đồng.
6. Tìm allocation burst, grow hoặc copy khi peak xảy ra.
7. Kiểm chứng lại sau khi sửa bằng cùng workload.

## 25. Benchmark allocation và retention có kiểm chứng

Một benchmark có ích phải so cùng semantics và cùng dữ liệu.

### 25.1. Các biến thể nên thử

| Biến thể | Giả thuyết |
| --- | --- |
| A: `filter → map → reduce` | Baseline dễ hiểu |
| B: Một vòng quét | Giảm mảng/object trung gian |
| C: SoA cho các cột số | Giảm per-entity object và cải thiện locality |
| D: Reuse workspace | Giảm allocation rate |
| E: Batch nhỏ/lớn | Đánh đổi throughput, latency và peak |
| F: Bounded cache | Giới hạn retention |
| G: Ring buffer | Live set không tăng theo lịch sử |
| H: Streaming | Peak phụ thuộc batch/queue quota |

Các biến thể không phải lúc nào cũng thay thế nhau. Cache tối ưu truy vấn lặp; streaming xử lý nguồn lớn; SoA phù hợp vòng lặp cột. Benchmark chỉ có nghĩa khi so cùng hợp đồng sản phẩm.

### 25.2. Các mốc đo

1. Parse và validate.
2. Pack/allocate/grow buffers.
3. Compute.
4. Serialize/output/commit.
5. GC activity và allocation rate nếu profiler hỗ trợ.
6. Peak heap/RSS/external.
7. End-to-end p50/p95/p99 và throughput.
8. Retained memory sau khi workload hoàn tất.
9. Kết quả và các bất biến nghiệp vụ.

### 25.3. Đo thời gian và memory trước/sau

```ts
async function measureEndToEnd(
  task: () => Promise<number>
) {
  const before = memorySnapshot("before");

  const startMs = performance.now();
  const checksum = await task();
  const elapsedMs = performance.now() - startMs;

  const after = memorySnapshot("after");

  return {
    elapsedMs,
    checksum,
    before,
    after
  };
}
```

Đây là mẫu **đo hai snapshot**, không đo peak chính xác hay tổng byte allocated. Muốn đo peak, cần lấy mẫu trong suốt task hoặc dùng profiler/telemetry chuyên dụng.

### 25.4. Correctness gate trước timing

Trước khi đo tốc độ:

- Xác nhận output hai biến thể giống nhau theo hợp đồng.
- So kết quả aggregate, count, IDs và thứ tự khi thứ tự có ý nghĩa.
- Kiểm tra overflow, null/missing và partial failure.
- Kiểm tra không có dữ liệu bị reuse ngoài phạm vi.
- Nếu đổi `Float64` sang `Float32`, chọn tolerance theo yêu cầu nghiệp vụ.
- Không bỏ validation/serialization khỏi production chỉ để benchmark đẹp.

Một biến thể “nhanh” vì âm thầm bỏ qua event hoặc trường dữ liệu không phải tối ưu tương đương.

### 25.5. Warm-up và nhiều sample

JIT, GC, CPU scaling, cache và scheduler có thể gây nhiễu. Cần:

- Warm-up cùng kiểu và phân bố dữ liệu.
- Chạy nhiều sample, không kết luận từ một lần.
- Báo median và phân vị phù hợp mục tiêu.
- Luân phiên thứ tự baseline/optimized khi có thể.
- Đo trên runtime/hardware gần production.
- Ghi commit, runtime version, dataset size và seed.
- Tách cold-start và steady-state nếu ứng dụng cần cả hai.

### 25.6. Lưu ý về GC cưỡng bức

Một số môi trường cho phép ép GC để thử nghiệm. Đây là thí nghiệm chẩn đoán riêng có thể làm thay đổi timing; không dùng kết quả ép GC như mô hình latency production. Không có API GC thủ công chuẩn chung cho mọi JavaScript runtime.

### 25.7. Test stream dài

Một pipeline streaming có thể trông ổn sau 30 giây nhưng tăng memory sau nhiều giờ do retry hoặc listener không dọn. Chạy workload đủ dài, với sink chậm và failure, để kiểm tra liệu memory có đạt plateau trong quota.

## 26. Kiểm thử memory lifecycle và retention

| Tình huống | Kỳ vọng |
| --- | --- |
| Input rỗng | Không tạo vùng memory lớn vô cớ |
| Batch nhỏ | Output đúng; batch không bị giữ sau commit |
| Batch vượt quota | Bị từ chối trước khi allocation nguy hiểm |
| Stream dài | Backlog đạt giới hạn, memory không tăng vô hạn |
| Cache toàn key mới | Eviction đúng capacity/byte budget |
| Session kết thúc | Listener/timer/state được cleanup |
| View của buffer | `subarray` không bị nhầm thành snapshot |
| Grow buffer | Không dùng stale view ngoài lifetime |
| Pool reuse | Không đọc data từ lease đã release |
| Nhiều tenant | Không lẫn dữ liệu cũ sang tenant/request mới |
| ECS destroy/reuse | Generation và component cleanup đúng |
| Retry queue | Có quota, deadline và idempotency |
| Concurrent tasks | Scratch buffer không bị ghi đồng thời trái hợp đồng |
| Overflow | Giá trị ngoài miền được xử lý đúng |
| End-to-end | Baseline và optimized tương đương |

### 26.1. Property-based test

Với cache/pool/ECS, sinh chuỗi thao tác add, get, update, delete, release, reuse, expire. Sau mỗi thao tác kiểm tra:

- Số entry không vượt quota đã công bố.
- ID đã xóa không còn truy cập được.
- Dữ liệu đã release không bị đọc như dữ liệu sống.
- Snapshot độc lập không đổi sau khi buffer nguồn bị ghi.
- Mọi Map/index phụ nhất quán với tập đang sống.
- Kết quả truy vấn bằng oracle/reference.

Lưu seed và chuỗi thao tác khi lỗi để tái hiện.

### 26.2. Mô hình tham chiếu

Dùng một implementation đơn giản làm oracle, rồi so cùng tập sự kiện qua baseline và optimized. Ví dụ một Map đếm có thể làm oracle cho ring buffer/SoA tổng hợp; đừng quên tính cả sự kiện đến trễ hoặc duplicate nếu hợp đồng có.

### 26.3. Kiểm thử retention theo thời gian

Chạy workload lặp với seed cố định, định kỳ ghi số entity/record logic còn cần, số entry cache/queue và memory snapshot. Nếu số record logic luôn giới hạn mà live heap tiếp tục tăng không ổn định, dùng heap snapshot để tìm reference path.

Không kết luận có leak chỉ từ một lần tăng heap, cũng không kết luận không leak chỉ vì một lần GC làm heapUsed giảm.

## 27. Ma trận quyết định: tối ưu thế nào?

| Hiện tượng đã đo | Hướng ưu tiên | Rủi ro cần kiểm tra |
| --- | --- | --- |
| GC time cao do intermediate objects | Giảm mảng/object tạm, fusion, reuse | Thay đổi semantics/aliasing |
| Heap tăng theo request đã xong | Kiểm tra Map, listener, queue, snapshot | Unintended retention |
| Peak cao lúc parse/convert | Streaming/chunking, giảm concurrency | Backpressure, retry |
| SoA compute nhanh nhưng pack chậm | Giữ SoA qua nhiều system hoặc không convert | Layout/copy cost |
| Cache hit thấp nhưng memory lớn | Giảm size, TTL, thay policy | Cache miss latency |
| Typed array grow liên tục | Preallocate/growth factor | Peak copy, capacity rỗi |
| Pool giảm GC nhưng tăng live set | Thu nhỏ pool hoặc bỏ pooling | Stale references |
| Subscription cũ còn giữ data | Unsubscribe theo lifecycle | Có thể mất event cần thiết |
| Worker copy buffer lớn | Xem transfer hoặc partition | Buffer detachment/races |
| ECS tạo/hủy entity dày đặc | Free list, batch structural changes | Generation và cleanup |
| CPU profiler cho thấy bottleneck I/O | Tối ưu I/O/pipeline | Micro-allocation vô ích |

Một tối ưu có thể tăng throughput nhưng xấu hơn p95, tăng peak hoặc làm code khó bảo trì. Quyết định cần dựa trên budget sản phẩm, không chỉ một con số.

## 28. Những quan niệm sai cần tránh

1. **“Không có allocation là chắc chắn nhanh.”** Sai: reuse có thể tăng nhánh, đồng bộ và cache miss.
2. **“GC sẽ giải quyết Map ngày càng lớn.”** Sai nếu Map giữ reference và không có eviction.
3. **“Typed array luôn nhỏ hơn mọi object.”** Không có kết luận chung mà không xét engine, layout và capacity.
4. **“Object JavaScript có kích thước cố định.”** Chuẩn ngôn ngữ không bảo đảm điều đó.
5. **“HeapUsed giảm là RSS phải giảm.”** Hai thước đo khác nhau.
6. **“Snapshot trước/sau cho biết peak.”** Peak có thể xuất hiện ở giữa.
7. **“View không copy đồng nghĩa an toàn.”** Aliasing và reuse có thể làm dữ liệu thay đổi ngoài ý muốn.
8. **“Object pooling luôn tốt hơn object mới.”** Pool giữ data lâu hơn và tăng rủi ro lifetime.
9. **“Streaming luôn dùng bộ nhớ hằng số.”** Upstream, retry queue hoặc sink có thể buffer vô hạn.
10. **“Cache có TTL không thể leak.”** TTL không thay quota và expiry/invalidation thật.
11. **“Một vòng lặp luôn tương đương map/filter.”** Chỉ đúng khi giữ tất cả semantics và output.
12. **“SoA có nghĩa đã bật SIMD.”** Không tự động.
13. **“Tăng heap limit sửa lỗi retention.”** Chỉ trì hoãn nếu dữ liệu tăng không giới hạn.
14. **“Số object ít là kết quả tối ưu.”** Cần đo CPU, GC, memory và kết quả.
15. **“Average memory thấp là đủ.”** Peak và tail latency có thể mới là giới hạn sản phẩm.

## 29. Bài tập thực hành

### Bài 1 — Allocation rate

Pipeline xử lý 80.000 event/s. Mỗi event theo giả định tạo 160 byte object và 40 byte metadata. Ước lượng byte/s. Nếu tốc độ gấp đôi, bậc độ lớn thay đổi thế nào? Vì sao đây chưa phải số đo thực?

### Bài 2 — Live set theo thời gian

Event được giữ trung bình 3 giây tại 20.000 event/s, payload giả định 128 byte/event. Ước lượng payload sống, nêu overhead chưa tính.

### Bài 3 — Tìm retention qua closure

```ts
const listeners: Array<() => void> = [];

function startSession(data: object): void {
  listeners.push(() => console.log(data));
}
```

Vì sao data có thể không được thu hồi sau session? Thiết kế unsubscribe.

### Bài 4 — Projection

Record có 18 trường nhưng dashboard chỉ hiển thị số đơn hàng và tổng tiền theo ngày. Những trường tối thiểu nào có thể cần để aggregate đúng? Khi nào vẫn phải giữ raw record ở storage bền vững?

### Bài 5 — View hay copy?

So sánh `subarray` và `slice` của typed array về allocation, chia sẻ backing buffer và an toàn khi caller giữ dữ liệu qua nhiều batch.

### Bài 6 — Ring buffer

Hệ thống chỉ cần 500 mẫu nhiệt độ mới nhất. Thiết kế cấu trúc giới hạn và giải thích vì sao active memory không tăng theo tổng số mẫu. Nếu truy vấn theo timestamp, cần thêm gì?

### Bài 7 — Byte budget cho cache

Cache có 100 entry nhưng một entry có thể từ 1 KB đến 20 MB. Vì sao giới hạn 100 entry chưa đủ? Đề xuất byte budget và xử lý một entry lớn hơn toàn budget.

### Bài 8 — Pool và stale reference

Object pool cấp lại object ngay sau release. Một callback async vẫn giữ object đó. Mô tả lỗi và hai cách phòng tránh.

### Bài 9 — Peak khi grow

Buffer đang dùng 240 MB, cần grow lên 480 MB. Ước lượng peak tối thiểu cho hai buffers cùng sống lúc copy, chưa tính overhead. Cách giảm nguy cơ OOM?

### Bài 10 — Benchmark end-to-end

So sánh `filter → map → reduce` và một vòng lặp. Thiết kế input cố định, correctness gate, warm-up, sample count, GC/heap/RSS metrics và cách đo chi phí parse/serialize công bằng.

### Bài 11 — Streaming và retry

Consumer dùng batch 1.000 record. Sink mất kết nối 10 phút còn producer tiếp tục đẩy dữ liệu. Vì sao consumer có thể OOM dù thiết kế streaming? Đề xuất backpressure, quota và retry policy.

### Bài 12 — Quyết định tối ưu

Biến thể mới giảm số object tạm 40%, nhưng tăng live heap 30%, p95 không cải thiện và code phức tạp hơn. Có nên giữ không? Nêu thông tin còn thiếu để quyết định.

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** 200 byte/event × 80.000 event/s = 16.000.000 byte/s (~16 MB/s), tăng gấp đôi thành ~32 MB/s. Con số dựa trên kích thước giả định; không phản ánh allocation behavior và overhead thực của engine.

**Bài 2.** 20.000 × 3 × 128 = 7.680.000 byte payload, khoảng 7,32 MiB. Chưa tính object headers, references, capacity, Map/index, buffer tạm và runtime memory.

**Bài 3.** Mảng toàn cục giữ closure, closure giữ data. Hàm đăng ký nên trả unsubscribe hoặc có session registry để dọn đúng callback khi session hết hạn.

**Bài 4.** Có thể cần ngày/timestamp với timezone, amount, status, currency và quy tắc deduplicate. Raw record cần trong storage nếu audit, correction, drill-down, reconciliation hoặc retention bắt buộc.

**Bài 5.** `subarray` tạo view chia sẻ backing buffer mà không copy payload; `slice` copy phần tử vào buffer độc lập. Caller giữ lâu nên copy hoặc theo ownership contract không cho reuse vùng gốc.

**Bài 6.** Dùng ring capacity 500, ghi đè phần tử cũ khi đầy; bộ nhớ `O(500)`. Nếu truy vấn theo timestamp, lưu timestamp kèm value và evict theo thời gian hoặc dùng time-bucket.

**Bài 7.** 100 × 20 MB có thể lên ~2 GB payload. Cần max bytes/weighted size, evict khi vượt budget; không cache entry lớn hơn ngân sách hoặc dùng storage khác.

**Bài 8.** Callback cũ có thể nhìn dữ liệu request mới. Giới hạn lease, cấm reference thoát phạm vi, dùng handle+generation, copy dữ liệu cần giữ hoặc bỏ pooling.

**Bài 9.** Hai buffers chiếm ít nhất 720 MB trong lúc copy, chưa tính overhead. Có thể chunk/stream, hạn chế concurrency và growth policy, preallocate có kiểm soát, tránh giữ view cũ.

**Bài 10.** Dùng cùng input và output contract, so output/overflow trước; warm-up, nhiều sample, đo compute-only và end-to-end, GC/peak RSS/heap. Parse/serialize phải được tính đối xứng.

**Bài 11.** Nếu upstream/retry queue giữ pending batch không giới hạn, memory tăng. Dừng đọc khi sink nghẽn, giới hạn backlog và concurrency, lưu pending vào storage có quota, đặt deadline và idempotency.

**Bài 12.** Chưa nên giữ chỉ vì ít object tạm. Cần throughput, GC time, peak RSS, p95/p99, workload thực, memory budget và chi phí bảo trì. Nếu không có lợi ích hữu hình, giữ baseline dễ hiểu hơn.

</details>

## 30. Checklist trước khi thay đổi chiến lược bộ nhớ

### Hợp đồng dữ liệu

- [ ] Xác định dữ liệu nào cần sống, ai sở hữu và khi nào kết thúc.
- [ ] Cache, queue, buffer và subscription có retention policy.
- [ ] Có giới hạn số phần tử, byte hoặc thời gian khi cần.
- [ ] Phân biệt dữ liệu có thể tái tạo và dữ liệu cần lưu bền vững.
- [ ] Correctness/ordering/overflow được kiểm tra sau projection/batching.
- [ ] Copy, view, transfer, shared memory có ownership rõ.

### Đường cấp phát

- [ ] Đã profile object/array/buffer tạm thật sự.
- [ ] Có baseline cùng semantics.
- [ ] Không bỏ đầu ra bắt buộc để giảm allocation.
- [ ] Không giữ buffer tạm lâu hơn cần.
- [ ] Pool/workspace có giới hạn và reuse policy.
- [ ] Test stale references, double-release, use-after-reuse.

### Quan sát vận hành

- [ ] Đo heap used, RSS và external/ArrayBuffer khi phù hợp.
- [ ] Có peak memory và headroom cho container.
- [ ] Có allocation profile hoặc metrics tương đương.
- [ ] Có GC time và p50/p95/p99 latency.
- [ ] Có test stream dài, sink chậm và backlog.
- [ ] Có quota concurrency, batch, cache và retry.
- [ ] So compute-only với end-to-end.

### Quyết định

- [ ] Lợi ích đủ rõ trên runtime/hardware mục tiêu.
- [ ] Độ phức tạp và nguy cơ lifetime bug được chấp nhận.
- [ ] Có regression test cho memory lifecycle.
- [ ] Tài liệu nêu khi nào buffer/view hết hiệu lực.
- [ ] Biến thể không có lợi ích đã được loại bỏ.

## 31. Thuật ngữ và tổng kết

- **Allocation:** cấp phát bộ nhớ cho object hoặc cấu trúc mới.
- **Allocation rate:** lượng bộ nhớ được cấp phát mỗi đơn vị thời gian.
- **Live set:** tập dữ liệu còn cần/đang sống theo phạm vi xác định.
- **Retained set:** dữ liệu còn được tham chiếu và giữ lại.
- **Reachability:** khả năng truy đến object từ các gốc của runtime.
- **Garbage collection (GC):** cơ chế thu hồi object không còn reachable.
- **Memory pressure:** áp lực bộ nhớ/GC do allocation, retention hoặc peak.
- **Heap used:** phần managed heap runtime báo đang dùng.
- **RSS:** resident set size, không đồng nghĩa riêng live JS heap.
- **External memory:** vùng dữ liệu ngoài managed heap.
- **Peak memory:** mức bộ nhớ lớn nhất trong khoảng quan sát.
- **Capacity:** số phần tử cấu trúc có thể chứa trước khi grow.
- **Active length:** số phần tử đang có ý nghĩa trong capacity.
- **Object pool:** kho object tái sử dụng theo lifecycle.
- **Scratch buffer:** vùng nhớ tạm cho phép tính.
- **Copy:** bản sao trong vùng memory độc lập.
- **View:** cách nhìn vào vùng memory có thể được chia sẻ.
- **Transfer:** chuyển quyền sở hữu backing buffer.
- **Backpressure:** điều tiết tốc độ nguồn khi downstream chậm.
- **Retention policy:** quy tắc giới hạn dữ liệu phải giữ.
- **Projection:** chỉ giữ những trường cần cho hợp đồng.
- **SoA:** Structure of Arrays, lưu các trường thành cột riêng.
- **ECS:** Entity–Component–System.
- **SIMD:** xử lý nhiều lane dữ liệu cùng kiểu qua một chỉ thị.
- **Lifetime contract:** hợp đồng về phạm vi một giá trị, view hoặc handle còn hợp lệ.

**Kết luận:** Chi phí cấp phát đối tượng và lượng dữ liệu cần giữ sống là hai trục riêng của quản lý bộ nhớ. Giảm object tạm có thể giảm GC pressure, nhưng không sửa một cache hoặc queue tăng vô hạn. Ngược lại, projection, retention policy và streaming có thể giảm mạnh live set dù mỗi event vẫn tạo object. Hãy định nghĩa vòng đời và ownership, giới hạn dữ liệu đang giữ, kiểm tra output rồi đo allocation rate, heap, RSS, peak và latency đầu cuối. Chỉ giữ các tối ưu như SoA, buffer reuse hoặc pooling khi lợi ích được kiểm chứng và không làm tăng rủi ro đúng đắn hay độ phức tạp không cần thiết.
