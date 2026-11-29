# Tránh sửa nguồn hoặc dựa vào tác dụng phụ của peek

Một pipeline **DATA_PROCESSING** đọc sự kiện bán hàng, chuẩn hóa mã danh mục, lọc heartbeat, khử trùng lặp, join bảng tham chiếu và gom nhóm doanh thu. Java Stream API giúp diễn đạt các bước `filter`, `map`, `flatMap`, `distinct` và `collect` khá gọn. Tuy nhiên, một đoạn mã nhìn có vẻ đúng vẫn có thể tạo kết quả sai hoặc mất dữ liệu nếu hàm truyền vào Stream **sửa chính collection nguồn**, thay đổi phần tử đang được sử dụng ở các bước khác, hay dựa vào việc `peek` luôn được gọi để ghi log, cập nhật bộ đếm hoặc ghi database.

Ví dụ một lập trình viên viết:

```java
long count = sales.stream()
    .peek(sale -> writeSaleToDatabase(sale))
    .count();
```

Nhìn qua, họ có thể nghĩ “đã ghi tất cả `sale` rồi mới trả về số lượng”. Nhưng `peek` là **thao tác trung gian dành chủ yếu cho quan sát**, không phải lời hứa mỗi phần tử đều được xử lý bằng tác dụng phụ. Với nguồn có kích thước đã biết và pipeline không đổi số phần tử, `count()` có thể tính trực tiếp kết quả mà **không chạy qua `peek`**. Ngay cả khi callback được gọi, việc ghi database ở đó không có cơ chế commit, idempotency hay retry đúng.

Một ví dụ nguy hiểm khác:

```java
List<String> categories = new ArrayList<>(
    List.of("PHONE", "BOOK", "LAPTOP"));

// SAI: thêm vào chính nguồn khi đang duyệt Stream của nó.
categories.stream().forEach(categories::add);
```

Việc can thiệp cấu trúc nguồn như vậy vi phạm yêu cầu **non-interference** của Stream, có thể gây `ConcurrentModificationException` hoặc kết quả không thể dựa vào. Bài học này hướng dẫn viết pipeline Java 17 sao cho biến đổi và tổng hợp có **ngữ nghĩa rõ ràng**, còn logging, metrics, audit, quarantine và xuất bản được đặt ở **ranh giới thích hợp**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **nguồn Stream**, thao tác trung gian, thao tác kết thúc và cơ chế thực thi **lazy**.
2. Hiểu hợp đồng **non-interference** và **statelessness** đối với hành vi của lambda/behavioral parameters.
3. Nhận diện lỗi sửa collection nguồn bằng `add/remove/clear/sort` hoặc mutate key/element trong khi Stream đang duyệt.
4. Giải thích vì sao `peek` không được dùng để đếm giao dịch, tạo side effect bắt buộc, ghi audit, commit offset hay gọi API.
5. Phân tích sự tối ưu của `count()`, các thao tác ngắn mạch `findFirst/anyMatch/limit` và ảnh hưởng của `parallel()`.
6. Tổ chức pipeline với `filter`, `map`, `mapToLong`, `collect` và immutable result để giảm state/tác dụng phụ không cần thiết.
7. Thiết kế dedup theo ID, nhóm `SUM/COUNT`, xử lý bản ghi sai và xuất bản kết quả mà không dựa vào mutable state bên ngoài Stream.
8. Phân biệt thao tác terminal có side effect **chủ đích** với hiệu lực nghiệp vụ **đúng một lần sau commit**.
9. Áp dụng quy tắc cho batch, streaming, phân tán, cửa sổ, backpressure và retry.
10. Xây dựng test kiểm tra source không đổi, số liệu chính xác, không phụ thuộc số lần gọi callback và có thể chạy song song an toàn.

## 2. Stream API là mô hình khai báo luồng xử lý, không phải vòng lặp có side effect được bảo đảm

Một Stream thường gồm ba thành phần:

```text
Source
  -> Intermediate operations (lazy)
  -> Terminal operation
  -> Result / completion
```

Ví dụ:

```java
Map<String, Long> totals = sales.stream()
    .filter(sale -> sale.valid())
    .map(sale -> normalize(sale))
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.summingLong(Sale::amountCents)));
```

Đây là đoạn minh họa giả định `Sale` có method `valid` và `normalize` được định nghĩa trong một chương trình cụ thể. `filter` và `map` là thao tác trung gian; `collect` là thao tác kết thúc. Chỉ khi kích hoạt terminal operation, Stream mới được đánh giá, nhưng **không có cam kết rằng mỗi intermediate lambda được gọi đúng một lần cho mọi phần tử nguồn**.

### 2.1. Bảng vai trò

| Loại thao tác | Ví dụ | Vai trò | Điều không được giả định |
|---|---|---|---|
| Nguồn | `list.stream()`, `Arrays.stream(array)` | Cung cấp phần tử | Nguồn có thể bị sửa tùy ý lúc duyệt |
| Trung gian stateless | `filter`, `map`, `mapToLong` | Mô tả biến đổi | Lambda được gọi ngay khi pipeline được khai báo |
| Trung gian stateful | `sorted`, `distinct` | Cần phối hợp/trạng thái | Luôn xử lý từng phần tử một cách đơn giản |
| Quan sát trung gian | `peek` | Hỗ trợ debug/quan sát | Sẽ chạy đủ và đúng một lần |
| Ngắn mạch | `limit`, `findFirst`, `anyMatch` | Có thể ngừng sớm | Mọi phần tử đều được thăm |
| Terminal gom dữ liệu | `collect`, `toList`, `reduce` | Tạo kết quả | Có giao dịch với sink ngoài |
| Terminal side effect | `forEach`, `forEachOrdered` | Thực thi action khi duyệt | Action được commit bền vững/exactly-once sau crash |

### 2.2. Tính lazy có thể thấy ngay

```java
Stream<String> pipeline = List.of("A", "B", "C").stream()
    .map(s -> {
        System.out.println("mapping " + s);
        return s.toLowerCase(Locale.ROOT);
    });

// Chưa có terminal operation: thông thường chưa có dòng "mapping".
List<String> result = pipeline.toList();
```

Điểm quan trọng không phải khuyến khích `println` bên trong `map`, mà là phân biệt **khai báo kế hoạch** và **thực thi kế hoạch**. Một Stream **không thể dùng lại** sau terminal operation; tạo Stream mới từ nguồn hoặc giữ kết quả đã materialize nếu cần xử lý tiếp.

## 3. Hợp đồng non-interference: không can thiệp vào nguồn đang được duyệt

Với các nguồn **không hỗ trợ sửa đồng thời**, behavioral parameters thường phải **non-interfering**: không sửa nguồn trong lúc pipeline đang thực thi. Với một `ArrayList`, `HashSet` hoặc `HashMap` thông thường, không được thêm/xóa/chỉnh cấu trúc qua các callback của chính Stream đó.

### 3.1. Anti-pattern: thêm vào nguồn từ `forEach`

```java
List<String> source = new ArrayList<>(
        List.of("PHONE", "BOOK", "LAPTOP"));

// SAI — cập nhật cấu trúc chính collection đang được traverse:
source.stream().forEach(source::add);
```

Có thể có exception do cơ chế fail-fast của iterator/spliterator, nhưng **không được xem fail-fast là bảo đảm phát hiện mọi cuộc can thiệp**. Lỗi chủ yếu là chương trình đã vi phạm giả định về nguồn nên kết quả không đáng tin cậy.

**Cách đúng:** tạo collection đích riêng và chỉ thay nguồn **sau** khi duyệt đã kết thúc.

```java
List<String> expanded = source.stream()
        .map(s -> s + "_NORMALIZED")
        .toList();                 // Java 17: list không sửa được.

// Nếu thực sự cần mutable list cho bước tiếp theo:
List<String> mutableOutput = new ArrayList<>(expanded);
```

### 3.2. Anti-pattern: xóa khỏi nguồn trong `filter`

```java
List<String> rows = new ArrayList<>(
        List.of("PHONE", "", "BOOK"));

// SAI: filter predicate sửa collection đang là nguồn.
List<String> kept = rows.stream()
        .filter(s -> {
            if (s.isBlank()) {
                rows.remove(s);
                return false;
            }
            return true;
        })
        .toList();
```

Mặc dù mục đích là “loại phần tử rỗng”, lambda đã vừa **quyết định lọc** vừa **mutate nguồn**. Nên chọn **một trong hai kiểu rõ ràng**:

```java
// 1. Tạo kết quả mới, không sửa nguồn:
List<String> valid = rows.stream()
        .filter(s -> !s.isBlank())
        .toList();

// 2. Nếu chủ đích sửa List trước/sau khi xử lý Stream:
List<String> mutable = new ArrayList<>(rows);
mutable.removeIf(String::isBlank);
// Sau khi removeIf hoàn tất, mới tạo Stream từ mutable.
```

`removeIf` là API phù hợp để loại phần tử khỏi collection **như một thao tác riêng**. Không gọi nó trên chính collection trong khi Stream từ collection ấy còn đang duyệt.

### 3.3. Mutate giá trị trong nguồn cũng nguy hiểm

Không chỉ `add/remove` mới gây hại. Nếu phần tử là mutable object:

```java
class MutableSale {
    String category;
    long cents;
}

// NGUY HIỂM: biến đổi in-place những phần tử đang thuộc source:
sales.stream().peek(s -> s.category =
        s.category.trim().toUpperCase(Locale.ROOT)).count();
```

Code này có **hai vấn đề**:

1. `peek` có thể không được gọi, do đó có record được chuẩn hóa, có record không.
2. Việc mutate object đang được nhiều stage/worker khác đọc có thể gây race, thay đổi kết quả grouping hoặc vi phạm giả định của collector/comparator.

**Cách an toàn hơn:** tạo representation đã chuẩn hóa bất biến:

```java
record Sale(String eventId, String category, long amountCents) {}

List<Sale> normalized = rawSales.stream()
        .map(r -> new Sale(
                r.eventId(),
                r.category().trim().toUpperCase(Locale.ROOT),
                r.amountCents()))
        .toList();
```

Những mã minh họa trong mục này giả định biến `rawSales` có các accessor tương ứng. Ví dụ runnable đầy đủ ở mục 11 tự định nghĩa tất cả kiểu cần thiết.

### 3.4. Can thiệp vào key sau khi đưa vào Map/Set

Nếu key nằm trong `HashMap` hoặc `HashSet`, thay đổi field tham gia `equals/hashCode` sau khi insert có thể khiến lookup/dedup bị sai ngay cả khi không có Stream.

```text
key hash lúc insert: A
mutate key
key hash lúc lookup: B
=> Có thể không tìm lại được phần tử đã lưu
```

Với dedup theo event ID, grouping theo category/currency hoặc join theo product ID, nên dùng **immutable key** như `String` đã chuẩn hóa hoặc `record GroupKey(...)`. Nếu logic normalization thay đổi, quản lý bằng `logicVersion`, không sửa key của nhóm đã commit.

## 4. Stateless lambda: kết quả không được phụ thuộc state thay đổi bên ngoài

Một lambda stateless cho cùng input thường cho cùng output trong phạm vi logic và dữ liệu tham chiếu đã chốt.

```java
// Tốt: predicate chỉ kiểm tra chính event, không sửa state.
.filter(event -> "SALE".equals(event.kind()))

// Tốt: tạo object đã chuẩn hóa, không mutate object nguồn.
.map(event -> normalize(event))
```

Ngược lại:

```java
AtomicInteger seen = new AtomicInteger();

// SAI nếu muốn nhận đúng "100 event đầu" theo nguồn:
List<Event> firstHundred = events.parallelStream()
    .filter(e -> seen.incrementAndGet() <= 100)
    .toList();
```

Dù `AtomicInteger` tránh mất cập nhật ở counter, thứ tự các lần gọi `filter` trong parallel Stream **không phải thứ tự encounter của input**. Kết quả phụ thuộc scheduling và không còn là phép lọc theo chính event. Nếu muốn 100 event đầu của nguồn có thứ tự, dùng `events.stream().limit(100).toList()` hoặc một chiến lược chia partition/đánh số theo hợp đồng.

### 4.1. Thread-safe không đồng nghĩa stateless

`AtomicInteger`, `ConcurrentHashMap` hoặc `synchronized` có thể bảo vệ dữ liệu khỏi race ở mức thao tác nhưng **không** chứng minh logic không phụ thuộc lịch thực thi. Nếu predicate dùng số lần được gọi để quyết định nhận record, tối ưu hóa/short-circuit/parallel sẽ thay đổi ý nghĩa.

### 4.2. Những trường hợp cần mutable state

Không phải mọi state đều sai. Collector có thể dùng **container tích lũy mutable thuộc quyền sở hữu của collector** và combiner hợp lệ. Một hash-based `groupingBy` cần Map state. Một pipeline streaming thực tế cần keyed state cho window/join/dedup.

Khác biệt là:

- **State ẩn bên ngoài Stream lambda:** khó chứng minh số lần gọi, thứ tự, concurrency, retry.
- **State qua collector/reducer có hợp đồng:** supplier/accumulator/combiner/finisher có quy tắc, result được lấy ở terminal.
- **State giao dịch hoặc state backend:** có checkpoint, version, source offsets và commit protocol riêng.

Mục tiêu là **kiểm soát rõ sở hữu và vòng đời state**, không cấm mọi cấu trúc mutable trong Java.

## 5. `peek` để quan sát, không để bảo đảm tác dụng phụ

`Stream.peek` trả một Stream gồm các phần tử như trước và định nghĩa action thực hiện khi phần tử đi qua **nếu pipeline thực sự cần duyệt chúng**. Nó phù hợp để quan sát quá trình phát triển pipeline khi debug, chẳng hạn xem biểu diễn ở giữa hai phép biến đổi.

```java
List<String> result = List.of(" a ", " b ").stream()
    .map(String::trim)
    .peek(v -> System.out.println("debug normalized=" + v))
    .map(String::toUpperCase)
    .toList();
```

Đây chỉ là debug cục bộ. `println` không phải output nghiệp vụ; trong code production cần dùng logger có cấu trúc, giới hạn thông tin nhạy cảm và hiểu rằng log từ `peek` có thể thiếu vì cách tối ưu đánh giá pipeline.

### 5.1. Vì sao `peek` không nên thực hiện validation bắt buộc?

```java
// SAI: validate nằm trong peek và count chỉ cần kích thước.
long n = rows.stream()
        .peek(this::validateRequiredFields)
        .count();
```

Nếu cần kiểm tra toàn bộ record, hãy dùng operation và terminal có ngữ nghĩa phù hợp:

```java
// Tạo tập đã validate; validate chạy trong map vì output
// của map thực sự cần được xây dựng.
List<ValidatedRow> checked = rows.stream()
        .map(this::validateAndConvert)
        .toList();

long n = checked.size();
```

Hoặc dùng một vòng lặp rõ ràng/validator độc lập cho dữ liệu bắt buộc. **Đừng chỉ thay `peek` bằng `map` rồi để `map` có side effect khi kết quả của nó không được dùng**; JVM vẫn có quyền tối ưu các thao tác trung gian không ảnh hưởng đến kết quả terminal trong những trường hợp nhất định.

### 5.2. `peek` không phải vị trí commit offset, gửi email hoặc tăng doanh thu

```java
// SAI: hiệu lực bắt buộc bị giấu trong intermediate operation.
List<Sale> output = input.stream()
    .peek(sale -> broker.ack(sale.eventId()))
    .peek(sale -> database.addRevenue(sale.amountCents()))
    .filter(this::isAccepted)
    .toList();
```

Các lỗi gồm:

- Có thể ACK trước khi biết event có được chấp nhận và sink đã commit chưa.
- Một event có thể bị ghi revenue rồi bị filter loại sau.
- Retry/replay có thể gọi lại effect, gây đếm trùng.
- Khi terminal operation không duyệt hết, callback có thể không chạy đủ.
- Các thao tác không bảo đảm transaction chung giữa broker và database.

**Giải pháp:** dùng Stream để **xây dựng và kiểm chứng dữ liệu kết quả**, rồi thực hiện publish/commit ở một bước có giao thức idempotency/transaction. Nếu một effect cần cho mỗi event, hãy định nghĩa ID và lưu nó trong sink để phát lại không áp effect lần hai.

## 6. Trường hợp quan trọng: `count()` có thể không gọi `peek`

Java Stream được phép tối ưu khi có thể xác định số phần tử từ nguồn và các thao tác trung gian không làm đổi số phần tử. Với `List` có kích thước đã biết:

```java
List<Integer> numbers = List.of(10, 20, 30);
AtomicInteger peekCalls = new AtomicInteger();

long counted = numbers.stream()
        .peek(n -> peekCalls.incrementAndGet())
        .count();

System.out.println("count=" + counted);
System.out.println("peekCalls=" + peekCalls.get());
```

`count` là **3**. Trong những triển khai Java 17 thông dụng, `peekCalls` có thể bằng **0**, bởi engine có thể dùng kích thước nguồn mà không đi qua các phần tử. **Không viết test hay nghiệp vụ yêu cầu `peekCalls == 3`**. Cơ chế tối ưu và tác dụng phụ bị lược bỏ được mô tả trong hợp đồng Stream.

### 6.1. Tại sao nhìn thấy log trong `peek` một lần không chứng minh tính đúng?

Nếu hôm nay pipeline có `filter` làm engine phải duyệt, bạn có thể thấy log cho nhiều event. Ngày mai bỏ `filter`, đổi terminal thành `count` hoặc thay nguồn từ iterator sang list có `SIZED`, log có thể ít hơn. **Ngữ nghĩa đếm vẫn đúng** trong khi tác dụng phụ ẩn không được bảo đảm.

### 6.2. Tối ưu còn liên quan đến `map` có side effect

```java
long count = orders.stream()
        .map(order -> {
            externalAudit(order); // SAI: dựa vào side effect.
            return order;
        })
        .count();
```

Đổi tên từ `peek` sang `map` **không giải quyết** vấn đề. Nếu `map` không ảnh hưởng kết quả count và engine xác định size, nó có thể không cần gọi mapper. Khi audit là bắt buộc, phải ghi thông qua transaction/audit sink với bằng chứng commit và nguồn dữ liệu rõ ràng.

### 6.3. `forEach` có thể thực hiện action nhưng không tạo giao dịch

`forEach` là **terminal operation thiết kế để thực hiện action** trên các phần tử được duyệt. Ví dụ:

```java
validatedRows.forEach(row -> logResultForReview(row));
```

Tuy nhiên:

- Với parallel Stream, thứ tự và thread gọi action không cố định.
- Mỗi callback có thể ném exception sau khi các callback trước đã tạo effect.
- Nếu job được chạy lại sau crash, cùng dữ liệu có thể được xử lý lại.
- Gọi HTTP/DB trong `forEach` không tự có atomicity hay exactly-once.

`forEachOrdered` tôn trọng encounter order trên ordered stream nhưng có thể ảnh hưởng performance và **không giải quyết retry/commit/idempotency**.

## 7. Short-circuit: không phải phần tử nào cũng được xử lý

`anyMatch`, `allMatch`, `noneMatch`, `findFirst`, `findAny` và `limit` có thể ngừng sớm khi đủ điều kiện. Ví dụ:

```java
boolean foundInvalid = sales.stream()
        .anyMatch(sale -> !isValid(sale));
```

Nếu tìm được một record sai, không cần kiểm tra hết phần còn lại để trả `true`. Đó là hành vi đúng của `anyMatch` nhưng không phù hợp để “ghi một audit row cho **mọi** record”.

| Terminal/operation | Có thể xử lý ít hơn toàn bộ đầu vào? | Ý nghĩa |
|---|---|---|
| `findFirst` | Có | Tìm phần tử đầu theo encounter order |
| `findAny` | Có | Cho phép chọn bất kỳ phần tử; hữu ích trong parallel |
| `anyMatch` | Có | Dừng khi có match |
| `allMatch` | Có | Dừng khi gặp phần tử sai |
| `limit(n)` | Có | Chỉ cần phần đầu theo quy tắc encounter/order |
| `takeWhile` | Có | Ngừng theo điều kiện prefix trên ordered stream |
| `count` | Có thể không duyệt | Khi biết size và tối ưu hợp lệ |

### 7.1. Sai lầm trong đo lường

```java
AtomicInteger validatedCount = new AtomicInteger();

boolean hasError = events.stream()
        .peek(e -> validatedCount.incrementAndGet())
        .anyMatch(this::invalid);
```

`validatedCount` chỉ có thể phản ánh **một phần đường đánh giá** (và còn phụ thuộc tối ưu/parallel), không thể coi là tổng số event nguồn hoặc số event đã validation. Đếm tập đã commit dựa vào state/ledger hoặc một pipeline xử lý đầy đủ với ranh giới kết quả tường minh.

### 7.2. Xử lý một số event đầu không giống chọn ngẫu nhiên

`limit(100)` với ordered stream lấy prefix theo encounter order. Nếu đổi sang `unordered()` hoặc dùng `findAny` để tối ưu parallel, không còn cam kết chọn đúng 100 event theo thứ tự đầu vào. Khi nghiệp vụ cần “100 giao dịch sớm nhất theo event time”, phải sắp hoặc dùng thuật toán selection có comparator/tie-break được định nghĩa; thứ tự đọc/broker offset không tự động là event-time order toàn cụm.

## 8. Nguyên tắc thiết kế pipeline ít tác dụng phụ

Một pipeline dễ kiểm chứng nên có ba giai đoạn riêng:

```mermaid
flowchart LR
    A[Raw immutable source] --> B[Filter & normalize pure functions]
    B --> C[Collect / dedup / aggregate]
    C --> D[Validated immutable result]
    D --> E[Explicit transactional commit]
    E --> F[Published snapshot / audit]
    B -.-> G[Best-effort debug logs]
    E -.-> H[Commit metrics & tracing]
```

**Giai đoạn 1 — Chuẩn hóa và validation:** chuyển dữ liệu thô thành representation đã xác thực, tốt nhất là immutable record. Validation sai thì trả lỗi có kiểu hoặc dừng/cách ly theo hợp đồng, không mutate raw input.

**Giai đoạn 2 — Tính toán:** dedup đúng ID, join theo key/version, gom nhóm bằng collector có phép merge hợp lệ, tạo kết quả theo group/currency/time. Tránh side effect bên ngoài lambda.

**Giai đoạn 3 — Commit và công bố:** lưu result + progress/marker theo giao thức; nếu có staging, chỉ chuyển publication pointer sau validation/quality gate. Log/metrics/traces giúp theo dõi nhưng không thay thế commit.

### 8.1. Không cần luôn tạo ba list trung gian

```java
List<Event> accepted = raw.stream()
        .filter(this::isSaleOrCorrection)
        .map(this::validateAndNormalize)
        .toList();
```

Đây có thể là một bước rõ ràng để giữ snapshot nhỏ. Với batch rất lớn, việc giữ toàn bộ `List` trong RAM có thể không phù hợp; có thể chunk, partial aggregate hoặc streaming qua iterator. **Tách trách nhiệm không có nghĩa bắt buộc materialize mọi stage**.

### 8.2. Tính toán thuần hàm giúp replay dễ hơn

Nếu `normalize(raw)` chỉ phụ thuộc raw và `mappingVersion` đã chốt, retry cùng raw cho kết quả tương đương. Nếu lambda gọi `Instant.now()`, `random()` hoặc API tỷ giá không version, kết quả có thể đổi giữa các lần replay. Điều đó chưa nhất thiết sai trong mọi bài toán, nhưng phải được **quy định rõ** nếu cần output tái lập và dedup.

## 9. Dedup: tránh đặt `Set.add` trong `filter`

Mẫu mã thường gặp:

```java
Set<String> seen = new HashSet<>();

List<Event> unique = events.stream()
        .filter(event -> seen.add(event.eventId()))
        .toList();
```

Trong một lần duyệt **tuần tự**, code có thể cho kết quả mong muốn trên một số dữ liệu, nhưng predicate **sửa state bên ngoài** và có nhiều vấn đề:

- `parallelStream` với `HashSet` không thread-safe: race/lost update/corruption.
- `ConcurrentHashMap.newKeySet()` chống race mức cấu trúc nhưng “bản nào thắng” với cùng ID có thể phụ thuộc scheduling; nếu nội dung khác nhau thì dữ liệu sẽ sai.
- Callback có thể bị tối ưu, bỏ qua hoặc kết thúc sớm tùy terminal operation.
- `seen` không tồn tại sau restart, không giúp dedup qua checkpoint/replay.
- Nếu input có cùng ID nhưng nội dung khác, việc chỉ dùng `seen.add` **im lặng bỏ mâu thuẫn**.

### 9.1. Collector tạo map theo event ID

Khi nguồn là một batch nhỏ và có identity ổn định:

```java
Map<String, Event> uniqueById = normalized.stream()
    .collect(Collectors.toMap(
        Event::eventId,
        Function.identity(),
        (oldValue, newValue) -> {
            if (!oldValue.equals(newValue)) {
                throw new IllegalStateException(
                        "Same ID but conflicting payload");
            }
            return oldValue;
        },
        LinkedHashMap::new
    ));
```

Điểm tốt:

- State của phép gom nằm trong **collector**, không bị điều khiển qua predicate `filter`.
- Quy tắc trùng ID rõ ràng: cùng nội dung thì giữ một, mâu thuẫn thì lỗi.
- Có thể so với baseline tuần tự và dùng result ở bước tiếp theo.

**Giới hạn:** collector này chỉ dedup trong batch/JVM đang xử lý; không tự có persistence, exactly-once hoặc giữ state xuyên chunk. Với dữ liệu lớn, có thể phải dùng durable dedup state, phân vùng theo ID hoặc transaction trong sink.

### 9.2. Không nhầm event ID với khóa nghiệp vụ

`orderId=O-9` có thể có một sự kiện `OrderCreated` và một `OrderCorrected` hợp lệ. Không được dedup cả hai chỉ vì chung orderId. Nếu một event xuất hiện lại vì broker redelivery, dedup theo **eventId/revision/source identity** của hợp đồng, không theo `category` hay `orderId` đơn lẻ.

## 10. Gom nhóm và tổng hợp bằng collector đúng

Sau khi đã dedup các event hợp lệ, một phép `SUM/COUNT` theo `(currency,category)` có thể dùng collector với state/merge hợp lệ:

```java
record GroupKey(String currency, String category) {}
record Stats(long count, long sumCents) {
    Stats plus(Stats other) {
        return new Stats(
                Math.addExact(count, other.count()),
                Math.addExact(sumCents, other.sumCents()));
    }
}

Map<GroupKey, Stats> totals = uniqueEvents.stream()
    .collect(Collectors.toMap(
        e -> new GroupKey(e.currency(), e.category()),
        e -> new Stats(1L, e.amountCents()),
        Stats::plus
    ));
```

Ở đây `Stats::plus` mô tả phép merge state, không gọi database hay sửa object bên ngoài. `Math.addExact` phát hiện overflow của `long` thay vì silent wrap.

### 10.1. Điều kiện đúng của combiner/reducer

Với parallel collector/reduce, phép kết hợp nên thỏa các tính chất cần thiết:

- **Associative** theo phạm vi số và logic đã chọn (ví dụ cộng số nguyên khi không overflow).
- **Identity** đúng (COUNT/SUM có identity zero).
- **Không phụ thuộc thứ tự áp dụng** nếu kết quả yêu cầu độc lập scheduling; nếu phép toán không giao hoán, cần xem encounter order và collector contract.
- Không sửa state thuộc về một accumulator khác ngoài hợp đồng.
- Không dùng API ngoài trong accumulator để tạo irreversible effects.

### 10.2. AVG không phải trung bình của các AVG cục bộ

Nếu nhóm A có `sum=100,count=2` và B có `sum=900,count=9`:

```text
AVG đúng = (100 + 900) / (2 + 9) = 1000/11
```

Không lấy `(50 + 100)/2 = 75`. Khi kết hợp partial aggregate từ nhiều Stream/chunk/worker, giữ cặp `(sum,count)` và chỉ chia khi xuất final.

### 10.3. Distinct, top-k và median có state riêng

`COUNT(DISTINCT)` không thể lấy tổng distinct count của các partition có overlap. `median`/quantile cần sort hoặc sketch có phép merge phù hợp. `top-k` cần comparator/tie-break và candidate set đủ. Không tùy tiện dùng một mutable global list trong `peek` rồi cho rằng dữ liệu đã được gom đúng.

## 11. Java 17 runnable: normalize, dedup và SUM/COUNT không sửa nguồn

Ví dụ này minh họa một batch hữu hạn trong một JVM. Dữ liệu có tám dòng đầu vào:

- Sáu sự kiện doanh thu hợp lệ có ID riêng, trong đó `CORRECTION` mang delta âm được giả định đã xác minh upstream.
- Một heartbeat cần lọc khỏi báo cáo.
- Một lần gửi lại `E-03` có ID và payload giống hệt sự kiện đã xử lý.

Hợp đồng:

1. Không sửa `List<RawEvent>` hoặc bất kỳ `RawEvent` nào.
2. Normalize category/currency bằng `Locale.ROOT`, tạo `Event` immutable.
3. Heartbeat bị lọc theo loại event đã khai báo, không phải bị bỏ do exception.
4. Trùng `eventId` với payload canonical bằng nhau chỉ được tính một lần; trùng ID nhưng khác payload thì STOP.
5. `SUM/COUNT` theo `(currency,category)` dùng `long` và `Math.addExact`, không cộng hai currency khác nhau.
6. Kết quả được đóng băng bằng `Map.copyOf`; trong demo không có database, broker hoặc commit thực.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;

public class NonInterferingStreamDemo {
    record RawEvent(
            String eventId,
            String kind,
            String currency,
            String category,
            long amountCents
    ) {}

    record Event(
            String eventId,
            String kind,
            String currency,
            String category,
            long amountCents
    ) {}

    record GroupKey(String currency, String category) {}

    record Stats(long count, long sumCents) {
        Stats plus(Stats other) {
            return new Stats(
                    Math.addExact(count, other.count()),
                    Math.addExact(sumCents, other.sumCents()));
        }
    }

    record Report(
            int rawRecords,
            int normalizedRecords,
            int uniqueEvents,
            int duplicateAttempts,
            Map<GroupKey, Stats> totals
    ) {
        Report {
            totals = Map.copyOf(totals);
        }
    }

    static String normalizeText(String text, String field) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Missing " + field);
        }
        return text.strip().toUpperCase(Locale.ROOT);
    }

    static Event validateAndNormalize(RawEvent raw) {
        if (raw == null
                || raw.eventId() == null
                || raw.eventId().isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }

        String kind = normalizeText(raw.kind(), "kind");
        if (!kind.equals("SALE") && !kind.equals("CORRECTION")) {
            throw new IllegalArgumentException(
                    "Unexpected kind: " + kind);
        }

        String currency = normalizeText(raw.currency(), "currency");
        String category = normalizeText(raw.category(), "category");
        if (kind.equals("SALE") && raw.amountCents() < 0L) {
            throw new IllegalArgumentException(
                    "Negative SALE outside contract");
        }

        return new Event(
                raw.eventId().strip(),
                kind,
                currency,
                category,
                raw.amountCents());
    }

    static Report process(List<RawEvent> raw) {
        // Stage 1: thuần hàm; không sửa raw/source.
        List<Event> normalized = raw.stream()
                .filter(e -> e != null
                        && !"HEARTBEAT".equalsIgnoreCase(e.kind()))
                .map(NonInterferingStreamDemo::validateAndNormalize)
                .toList();

        // Stage 2: collector sở hữu map theo event identity.
        Map<String, Event> uniqueById = normalized.stream()
                .collect(Collectors.toMap(
                        Event::eventId,
                        Function.identity(),
                        (older, newer) -> {
                            if (!older.equals(newer)) {
                                throw new IllegalStateException(
                                        "Conflicting eventId: "
                                        + older.eventId());
                            }
                            return older;
                        },
                        LinkedHashMap::new
                ));

        // Stage 3: partial accumulator do collector quản lý.
        Map<GroupKey, Stats> totals = uniqueById.values().stream()
                .collect(Collectors.toMap(
                        e -> new GroupKey(e.currency(), e.category()),
                        e -> new Stats(1L, e.amountCents()),
                        Stats::plus,
                        LinkedHashMap::new
                ));

        return new Report(
                raw.size(),
                normalized.size(),
                uniqueById.size(),
                normalized.size() - uniqueById.size(),
                totals);
    }

    static long checkedTotal(Map<GroupKey, Stats> totals) {
        return totals.values().stream()
                .mapToLong(Stats::sumCents)
                .reduce(0L, Math::addExact);
    }

    public static void main(String[] args) {
        List<RawEvent> source = List.of(
                new RawEvent("E-01", "SALE", "usd",
                        " PHONE ", 1200L),
                new RawEvent("E-02", "SALE", "USD",
                        "BOOK", 500L),
                new RawEvent("H-01", "HEARTBEAT", "-",
                        "-", 0L),
                new RawEvent("E-03", "SALE", "USD",
                        "PHONE", 300L),
                new RawEvent("E-04", "SALE", "USD",
                        "LAPTOP", 2500L),
                new RawEvent("E-05", "CORRECTION", "USD",
                        "PHONE", -100L),
                new RawEvent("E-03", "SALE", "USD",
                        "PHONE", 300L),
                new RawEvent("E-06", "SALE", "USD",
                        "book", 200L)
        );

        // Shallow copy là đủ vì RawEvent record chỉ chứa
        // field primitive và String bất biến.
        List<RawEvent> before = List.copyOf(source);
        Report report = process(source);

        if (!source.equals(before)) {
            throw new AssertionError("Source was modified");
        }
        if (report.rawRecords() != 8
                || report.normalizedRecords() != 7
                || report.uniqueEvents() != 6
                || report.duplicateAttempts() != 1
                || checkedTotal(report.totals()) != 4600L) {
            throw new AssertionError("Unexpected report");
        }

        Comparator<GroupKey> keyOrder =
                Comparator.comparing(GroupKey::currency)
                        .thenComparing(GroupKey::category);
        Map<GroupKey, Stats> ordered = new TreeMap<>(keyOrder);
        ordered.putAll(report.totals());

        System.out.println("sourceUnchanged="
                + source.equals(before));
        System.out.println("rawRecords=" + report.rawRecords());
        System.out.println("normalizedRecords="
                + report.normalizedRecords());
        System.out.println("uniqueEvents="
                + report.uniqueEvents());
        System.out.println("duplicateAttempts="
                + report.duplicateAttempts());
        System.out.println("totalCents="
                + checkedTotal(report.totals()));
        ordered.forEach((key, stats) ->
                System.out.println(
                        key.currency() + "/" + key.category()
                        + " count=" + stats.count()
                        + " cents=" + stats.sumCents()));

        // Demo còn có thể tạo bản sao mutable ĐỘC LẬP:
        List<RawEvent> independentCopy =
                new ArrayList<>(source);
        independentCopy.removeIf(e ->
                "HEARTBEAT".equalsIgnoreCase(e.kind()));
        System.out.println("independentCopySize="
                + independentCopy.size());
        System.out.println("originalSize=" + source.size());
    }
}
```

Kết quả kỳ vọng:

```text
sourceUnchanged=true
rawRecords=8
normalizedRecords=7
uniqueEvents=6
duplicateAttempts=1
totalCents=4600
USD/BOOK count=2 cents=700
USD/LAPTOP count=1 cents=2500
USD/PHONE count=3 cents=1400
independentCopySize=7
originalSize=8
```

Tổng `700 + 2500 + 1400 = 4600` cent. `RawEvent` đầu vào không bị mutate; `map` tạo `Event` mới và `toList` tạo kết quả không sửa được ở Java 17. `Collectors.toMap` cung cấp state nội bộ để nhận diện duplicate và nhóm, nhưng chương trình **không dựa vào `peek` hay counter bên ngoài** để tính doanh thu.

### 11.1. Vì sao code này không có hidden side effects?

- `filter` chỉ quyết định heartbeat có thuộc luồng sale/correction không; không xóa record khỏi `source`.
- `validateAndNormalize` kiểm tra đầu vào và **trả record mới**, không sửa raw.
- Dedup logic nằm trong merge function của collector, trả một trong hai giá trị hoặc ném exception nếu dữ liệu mâu thuẫn.
- `Stats::plus` trả một value mới; không ghi global map hoặc database.
- `Report` giữ immutable map theo các `record` bất biến; consumer không thể thay số tổng qua map API.
- `main` chỉ in **sau khi terminal đã hoàn tất**, không sử dụng `peek` để xuất bản.

### 11.2. Giới hạn của demo

1. Đây là **batch trong một JVM**, không có Kafka/source offset, checkpoint, transaction, distributed shuffle hoặc công bố thật.
2. Dedup chỉ diễn ra trong lần gọi `process`; nếu crash/restart rồi replay, phải dùng durable dedup state hoặc idempotent sink.
3. Nếu input rất lớn, materialize toàn bộ `normalized` trong RAM không tối ưu; có thể chunk hoặc tạo collector tổng hợp có trách nhiệm rõ ràng.
4. Event correction âm được coi là delta hợp lệ đã được xác minh upstream; production cần revision, link tới fact cũ và policy retraction.
5. ID và category được giả định tuân chuẩn đã quy định. Cùng ID nhưng payload canonical khác sẽ STOP; cần sửa nguồn hoặc mô hình hóa revision đúng.
6. `Math.addExact` phát hiện overflow; nếu phạm vi tiền vượt `long`, cần `BigInteger/BigDecimal` hoặc mô hình số thích hợp theo contract.
7. `Map.copyOf` bảo vệ map structure, không tự clone sâu đối tượng mutable; ví dụ an toàn vì key/value là record bất biến.
8. Một Stream không tự tạo **exactly-once effect** ở external sink; không gắn output “FINAL” trước khi kiểm chứng source completeness và commit.
9. Mã dùng `toList` của Java 17 (không sửa được), khác `Collectors.toList` vốn không cam kết loại list hay tính mutable.
10. Không đo throughput/heap/GC; correctness output không chứng minh collector này tối ưu performance trên dữ liệu production.

## 12. Phân biệt `map`, `peek`, `forEach` và một bước xử lý có tên

| Cách viết | Ngữ nghĩa chính | Có phù hợp với effect nghiệp vụ bắt buộc? |
|---|---|---|
| `map(x -> f(x))` | Chuyển mỗi input thành output được downstream dùng | **Phù hợp để tạo value**, không nên giấu ghi DB |
| `filter(x -> p(x))` | Chọn input theo predicate | Predicate cần stateless/non-interfering |
| `peek(x -> debug(x))` | Quan sát phần tử khi traversal cần | **Không** |
| `forEach(x -> action(x))` | Terminal chủ đích thực hiện action | Chỉ phù hợp khi action có giao thức an toàn theo yêu cầu |
| `collect(collector)` | Tích lũy theo hợp đồng collector | Phù hợp với mutable state do collector quản lý |
| `reduce(identity, accumulator)` | Kết hợp theo phép toán được mô tả | Cần identity và tính kết hợp phù hợp |
| Vòng `for` rõ ràng | Kiểm soát từng bước/điểm lỗi | Có thể phù hợp hơn khi xử lý I/O/transaction/phức tạp |

Không cần “dùng Stream bằng mọi giá”. Nếu nhiệm vụ là poll broker, gọi database, nhận ACK, flush từng batch và xử lý backpressure, một vòng lặp hoặc pipeline state machine rõ ràng có thể dễ đúng hơn việc ghép một chuỗi `peek`.

### 12.1. Debug bằng `peek` khi nào được?

Trong môi trường thử nghiệm:

```java
List<String> cleaned = input.stream()
        .map(String::trim)
        .peek(s -> debugLogger.fine("normalized=" + s))
        .filter(s -> !s.isBlank())
        .toList();
```

Khi dùng debug:

- Không tính `peek` là bằng chứng mọi record đã đi qua.
- Không ghi raw payload chứa PII/secret.
- Không dựa vào thứ tự log nếu dùng parallel.
- Không để debug log thay business audit/metrics commit.
- Nếu logging có side effect không mong muốn, có thể tắt hoặc đổi công cụ quan sát mà **không làm đổi kết quả**.

### 12.2. Khi effect là mục đích chính

Ví dụ gửi từng result đã được dựng:

```java
for (ValidatedOutput output : outputs) {
    sink.upsert(output.idempotencyKey(), output);
}
```

Đây là **mã giả minh họa** vì `ValidatedOutput`/`sink` thuộc hệ thực tế. Vòng lặp rõ ràng làm điểm I/O dễ quan sát, nhưng **không tự bảo đảm** các upsert được commit nguyên tử: vẫn cần idempotency, transaction/manifest, xử lý lỗi bất định, source progress và retry đúng hợp đồng.

## 13. Side effect nào có thể chấp nhận được?

Đừng hiểu bài này là cấm mọi side effect trong một chương trình Java. Một số tác dụng phụ là mục đích của ứng dụng: gửi response, ghi database, publish snapshot, thu thập telemetry. Vấn đề là **đặt chúng ở vị trí có ngữ nghĩa và bảo đảm phù hợp**.

| Tác dụng phụ | Ranh giới nên đặt | Có thể dựa vào `peek`? |
|---|---|---|
| Cộng doanh thu bền vững | Transaction/sink có event ID | Không |
| Ghi audit đã commit | Cùng transaction hoặc outbox/ledger phù hợp | Không |
| ACK/commit source offset | Sau durable effect/quarantine/skip | Không |
| Ghi quarantine/DLQ | Durable sink có identity và replay policy | Không |
| Đếm số attempt để debug | Logger/metrics tại ranh giới attempt | Không nên phụ thuộc `peek` |
| Đo độ trễ của stage | Wrapper đo trước/sau operation hoặc instrumentation phù hợp | Không dùng `peek` làm bằng chứng đủ |
| In kết quả cuối | Sau terminal, khi output đã có | Không cần |
| Xuất bản snapshot | Sau quality gate và atomic publish | Không |

### 13.1. Số lần chạy callback khác số hiệu lực đã commit

```text
Attempt 1:
  đọc E-17 -> map -> write sink COMMIT
  mất ACK nguồn

Attempt 2:
  đọc lại E-17 -> map -> sink nhận thấy E-17 đã commit
  bỏ qua hiệu lực trùng
```

`map` có thể chạy hai lần trong hai lượt xử lý, nhưng doanh thu chỉ được cộng một lần nhờ sink. Nếu ghi vào `peek` bằng `total += amount` rồi tự suy “Stream chạy một lần”, bạn đã bỏ qua fault model của pipeline.

### 13.2. Metrics cũng cần định nghĩa đúng

Phân biệt:

```text
read_attempts_total
validated_records_total
committed_unique_event_count
sink_retry_attempts_total
published_result_revisions_total
```

`read_attempts_total` có thể tăng khi replay; `committed_unique_event_count` cần lấy từ durable state/ledger nếu dùng làm bằng chứng. Gắn `AtomicLong.incrementAndGet()` trong `peek` không biến metric thành sổ cái transaction.

## 14. Lỗi và recovery: không ghi nửa output trong `peek`

Một thao tác `map` có thể ném `NumberFormatException`, `ArithmeticException` hoặc lỗi hợp đồng. Nếu trước đó `peek` đã ghi 100 row vào database, exception ở row 101 khiến bạn còn 100 side effect nhưng không có final result. Khi job retry từ đầu, những row ấy có thể bị ghi lại.

### 14.1. Phân loại lỗi

| Lỗi | Hành vi thường phù hợp | Tác động tới Stream |
|---|---|---|
| Heartbeat/control record hợp lệ | Filter/skip theo contract | Predicate thuần hàm |
| Thiếu event ID/amount | STOP hoặc quarantine bền vững | Không tự coi amount=0 |
| Source schema version chưa hỗ trợ | STOP pipeline/partition | Không đoán conversion |
| Trùng ID với cùng payload | Dedup đúng phạm vi | Collector/ledger |
| Trùng ID khác payload | STOP/conflict | Không im lặng giữ bản đầu |
| Long overflow khi SUM | STOP hoặc đổi kiểu số có kiểm chứng | `Math.addExact` |
| DB/network timeout | Retry I/O có giới hạn, idempotent | Không phân loại record hợp lệ thành dữ liệu xấu |
| Record quá muộn với window | Side output/retraction theo policy | Không bỏ bằng predicate tùy tiện |

### 14.2. Khi validation không thể tính toàn bộ một lần

Một stream lớn có thể cần xử lý theo chunk:

```text
Read bounded chunk
  -> validate + normalize
  -> collect partial results
  -> commit output + progress + quarantine decisions
  -> read next chunk
```

Nếu chunk lỗi, **không** tự ack offset đến cuối chunk chỉ vì một vài `peek` callback đã chạy. Tùy giao thức, rollback cả chunk hoặc chỉ commit prefix đã hoàn tất với dấu vết chính xác.

### 14.3. STOP/SKIP/QUARANTINE không nằm trong exception-swallowing

```java
// SAI:
stream.map(row -> {
    try {
        return parse(row);
    } catch (Exception ignored) {
        return null;
    }
}).filter(Objects::nonNull).toList();
```

Đây là cách **lặng lẽ mất record** nếu hợp đồng không cho phép skip. Nên có `ValidationResult` có kiểu rõ ràng hoặc lưu record vào quarantine bền vững **ngoài pipeline pure** theo transaction/progress policy. Không dùng `peek` để “gửi vào DLQ cho đủ” vì callback không có bảo đảm bao phủ mọi record và DLQ không cùng transaction với nguồn.

## 15. Batch hữu hạn: tránh sửa nguồn và giữ ranh giới unit

Trong batch, nguồn có thể là file snapshot, partition hoặc danh sách object đã đọc:

```text
Read immutable source snapshot
  -> stateless normalize/filter
  -> dedup/join/partial aggregate
  -> verify checksum/count/sum
  -> commit work unit output
```

Nếu một unit đã commit nhưng worker retry:

- Log các attempt có thể tăng hai lần.
- Tập `List<RawEvent>` được đọc lại; pure normalization cho cùng output khi logic/reference version đã chốt.
- Manifest chỉ nhận một committed attempt cho unit.
- Final result gộp mỗi unit đúng một lần.

### 15.1. Không sort trực tiếp shared source khi downstream khác đang đọc

`Collections.sort(source)` thay đổi cấu trúc thứ tự của một list đang được các stage khác dùng. Nếu cần sort:

```java
List<Sale> sorted = source.stream()
        .sorted(Comparator.comparingLong(Sale::amountCents))
        .toList();
```

`sorted` có chi phí state/bộ nhớ và độ phức tạp riêng, nhưng không sửa `source`. Nếu cần sort in-place để giảm memory, thực hiện **như một bước độc lập** với quyền sở hữu riêng, trước khi tạo Stream và không có reader song song.

### 15.2. Snapshot và replay

Pure lambda chỉ tái lập cùng output nếu input và reference data được cố định. Nếu `map` gọi dịch vụ tỷ giá hiện tại, ngày sau replay có thể có tổng khác. Dùng `referenceVersion`, source snapshot, logic version và event time đúng hợp đồng.

## 16. Streaming: Stream API khác hệ xử lý luồng sự kiện liên tục

`java.util.stream.Stream` là abstraction duyệt và biến đổi sequence phần tử; nó **không tự cung cấp** broker offsets, watermark, checkpoint, keyed state, backpressure, exactly-once hoặc distributed shuffle. Một Stream có thể được xây từ nguồn vô hạn, nhưng API Java Stream không tự vận hành như một runtime stream processing phân tán.

Với streaming engine, các nguyên tắc non-interference/stateless vẫn hữu ích cho phần **transform record**:

```text
Kafka/Flink-style source
 -> pure parse/normalize/map
 -> keyed state/window/join
 -> checkpoint + sink protocol
```

### 16.1. Window state là state có hợp đồng, không phải `peek` hack

Một keyed window cần sum/count, timer, watermark và allowed lateness. Không tạo một `HashMap` global rồi cập nhật trong `peek` của một Java Stream và coi đó là keyed state có checkpoint. Khi crash:

- Java Map trong RAM có thể mất.
- Source được replay làm callback chạy lại.
- Window state/timers cần khôi phục cùng source positions.
- Late events có thể tạo revision mới theo hợp đồng.

### 16.2. Không đặt “một event = một lần gọi lambda” làm giả định

Giữa broker delivery, mapper retry, watermark trigger và window publication, một event có thể tạo nhiều lần xử lý hoặc nhiều revision output; số lần gọi callback không thể dùng để quyết định business effect. Khóa output theo `(groupKey,windowStart,windowEnd,logicVersion)` và revision cần được quản lý ở sink/state.

### 16.3. Backpressure không có trong `peek`

Nếu sink chậm hơn nguồn, việc `peek(e -> sendAsync(e))` tạo một `Future`/request cho mỗi event có thể dẫn tới **in-flight không giới hạn**. Hệ thống cần giới hạn số record và byte outstanding, pause/poll có kiểm soát, timeout, retry budget và durable queue khi cần. Stream callback không thay thế một cơ chế backpressure end-to-end.

## 17. Parallel Stream: quan hệ với thứ tự và state

`parallelStream()` chia công việc thành nhiều tác vụ. Một số collector có thể làm tốt trên dữ liệu lớn CPU-bound, nhưng việc dựa vào side effect dễ lộ lỗi.

### 17.1. Shared mutable accumulator

```java
long[] total = {0L};
events.parallelStream().forEach(e -> {
    total[0] += e.amountCents(); // SAI: data race.
});
```

Không giải quyết bằng cách thêm `synchronized` vô điều kiện: lock có thể làm pipeline gần như tuần tự và vẫn không xử lý replay/external commit. Với SUM:

```java
long total = events.parallelStream()
        .mapToLong(Event::amountCents)
        .reduce(0L, Math::addExact);
```

Giới hạn: nếu tổng vượt phạm vi `long`, `Math.addExact` sẽ báo lỗi; thứ tự merge có thể khác nhưng khi không overflow thì cộng số nguyên cho kết quả như nhau. Nếu dùng `double`, rounding phụ thuộc thứ tự và phải có error budget/precision contract.

### 17.2. Thứ tự in log không phải thứ tự input

`forEach` của parallel Stream không bảo đảm encounter order. `forEachOrdered` cung cấp ràng buộc encounter order khi nguồn có thứ tự nhưng có thể giảm performance. **Không dùng thứ tự log** để suy thứ tự commit transaction hoặc event time toàn cụm.

### 17.3. Collector và tính an toàn khi parallel

`Collectors.toMap` tạo các map accumulator riêng rồi merge theo hợp đồng khi chạy parallel; không cần chia sẻ một `HashMap` bên ngoài lambda. Nếu dùng `toConcurrentMap` hay `groupingByConcurrent`, phải hiểu semantics về ordering, combiner và thread-safety của collector/result, không tự suy rằng thứ tự đầu vào được giữ.

### 17.4. Callback có thể chạy trên thread khác

Một logger/tracer gắn context theo `ThreadLocal` ở thread gọi có thể không tự truyền context sang worker của parallel Stream. Nếu cần trace propagation, xử lý theo instrumentation/context model phù hợp; không giả định mọi lambda chạy trên cùng thread.

## 18. Xử lý phân tán: pure transform và shuffle không thay commit protocol

Java Stream thường chạy trong một JVM; một hệ phân tán cần nhiều process/partition, serialization và shuffle để group/join theo key.

```mermaid
flowchart LR
    A[Source partition A] --> P1[Pure normalize/filter]
    B[Source partition B] --> P2[Pure normalize/filter]
    P1 --> S[Shuffle by group key]
    P2 --> S
    S --> R[Partition-local reduce]
    R --> V[Validate / dedup attempt]
    V --> C[Commit + publish]
```

Những quy tắc từ bài vẫn áp dụng:

- Một stage transform **không tự mutate source snapshot**.
- Hash key/normalization phải nhất quán giữa worker.
- Không sử dụng side effect trong `peek` làm marker đã shuffle/commit.
- Mapper retry có thể gửi lại partial; reducer phải chỉ nhận **committed attempt** hoặc dedup đúng source identity.
- Với join fanout, số output row có thể lớn hơn số input event, không dùng `peek` counter để suy cardinality thật.
- Khi tăng/giảm worker, cần quản lý keyed state, timer, checkpoint và ownership/fencing nếu có.

Một parallel Stream trong một JVM **không phải** hệ phân tán. Không lấy benchmark `parallelStream` để kết luận về chi phí cross-node network, spill hoặc source replay trong cụm.

## 19. Khi nào nên dùng một vòng lặp rõ ràng hơn Stream?

Stream rất hợp với:

- Chuyển một collection/snapshot thành result mới.
- Lọc và chuẩn hóa theo hàm đơn giản.
- Tính `SUM/COUNT/MIN/MAX` hoặc nhóm bằng collector đúng.
- Chọn/sort dữ liệu theo comparator.
- Viết code pure transform dễ test.

Vòng lặp/state machine thường rõ hơn khi:

- Cần poll broker và ACK theo transaction.
- Xử lý lỗi STOP/SKIP/QUARANTINE từng record với durable marker.
- Có backpressure, retry timeout, circuit breaker và bounded inflight.
- Phải commit prefix liên tiếp của source offsets.
- Có nhiều sink với giao thức outbox/inbox.
- Cần quản lý lock, lease, fencing hoặc checkpoint.

Không có yêu cầu “mọi xử lý dữ liệu phải bằng Stream”. **Chọn công cụ theo ranh giới ngữ nghĩa** thay vì tạo một pipeline dài có nhiều `peek` để giấu tất cả thao tác bên ngoài.

## 20. Kiểm thử non-interference và tác dụng phụ

### 20.1. Kiểm tra source không đổi

Với một danh sách chứa immutable record:

```java
List<RawEvent> before = List.copyOf(source);
Report result = process(source);
if (!source.equals(before)) {
    throw new AssertionError("Source mutated");
}
```

Với mutable object, `List.copyOf` chỉ là **shallow copy**, không bảo vệ các field bên trong. Khi cần test sâu, có thể tạo immutable DTO/snapshot hoặc so các field quan trọng trước/sau.

### 20.2. Kiểm tra đúng kết quả khi thứ tự thay đổi

Chạy cùng dataset theo:

- Thứ tự gốc.
- Thứ tự đảo hoặc shuffle (nếu nghiệp vụ cho phép độc lập thứ tự).
- Chia chunk rồi merge partial.
- `stream()` và `parallelStream()` khi collector hỗ trợ.

Kết quả `SUM/COUNT` cùng key/currency phải tương đương trong phạm vi `long` không overflow. Với phép phụ thuộc thứ tự, như `FIRST/LAST`, phải quy định comparator và tie-break.

### 20.3. Kiểm tra duplicate và input conflict

Thêm cùng event ID/payload nhiều lần; dedup phải giữ một business effect. Thêm cùng ID nhưng payload khác; pipeline phải báo conflict hoặc dùng revision/correction policy rõ. Nếu chỉ dùng `Set.add` trong `filter`, test có thể không phát hiện nếu thứ tự và scheduling không đủ đa dạng.

### 20.4. Kiểm tra không phụ thuộc `peek`

Tắt/debug code trong `peek` và thay terminal `toList` bằng một terminal phù hợp khác, hoặc áp dụng `count` trên nguồn `SIZED`. Business output phải **không thay đổi** chỉ vì debug callback không chạy. Không viết test “peek được gọi đúng N lần” để bảo vệ logic commit.

### 20.5. Kiểm tra hậu quả khi exception xuất hiện muộn

Tạo record thứ 100 có `amount` sai hoặc làm `Math.addExact` overflow:

- Source không được mutate.
- Không có side effect đã công bố nửa chừng.
- Nếu batch commit theo unit, transaction phải rollback hoặc dừng trước publish.
- Nếu policy quarantine được phép, record phải được lưu bền vững kèm reason/source offset trước khi ACK.

## 21. Bảng test theo điểm lỗi

| Kịch bản | Lỗi dễ mắc khi lạm dụng `peek` | Điều cần bảo đảm |
|---|---|---|
| `stream().peek(write).count()` trên List | `write` có thể không chạy | Không ghi bằng `peek` |
| `findFirst` trước source lớn | Chỉ vài phần tử được duyệt | Không dùng để audit toàn nguồn |
| Predicate gọi `seen.add` | Phụ thuộc state/parallel | Dedup trong collector/ledger |
| `forEach(source::add)` | Sửa nguồn đang duyệt | Collection đích riêng |
| `peek(s -> s.setCategory(...))` | Mutate object gốc | `map` sang immutable record |
| `parallelStream` cộng vào `long[]` | Data race | Primitive reduce/collector hợp lệ |
| `peek` gọi API ngoài | Retry/partial effect | I/O rõ ràng + idempotency |
| Sink commit rồi mất ACK | Reprocess | Dedup/transaction, không đếm hai lần |
| Worker retry mapper shuffle | Partial lặp | Attempt marker/fencing |
| Watermark/window cập nhật | Revision nhiều lần | Không cộng các full-value UPSERT |
| DLQ async chưa commit | ACK có thể mất event | Durable quarantine trước progress |
| Metric `processed_total` trong `peek` | Counter có thể thiếu/đếm attempt | Định nghĩa ranh giới đo riêng |

## 22. Những sai lầm thường gặp

1. **Dùng `peek` để gọi `save`/`send`/`ack`.** Không có bảo đảm callback chạy đủ hay có transaction.
2. **Tin rằng `count()` luôn duyệt hết các phần tử.** Nguồn có size đã biết có thể được tối ưu.
3. **Đổi `peek` sang `map` nhưng giữ side effect không dùng result.** Vẫn không có hợp đồng effect đúng một lần.
4. **Gọi `source.add/remove/clear` trong lambda của chính source.** Vi phạm non-interference.
5. **Mutate object/key đang được groupBy/dedup/sort.** Làm identity/hash/comparator không ổn định.
6. **Dùng `HashSet.add` trong `filter` làm dedup bền vững.** Không có checkpoint; nguy hiểm khi parallel.
7. **Cho rằng `AtomicInteger` làm predicate phụ thuộc state thành stateless.** Thứ tự/scheduling vẫn làm đổi kết quả.
8. **Dựa vào số log từ `peek` để đếm record.** Debug log có thể thiếu/lặp.
9. **Gọi `forEachOrdered` rồi tưởng có exactly-once.** Ordering không bảo đảm durable commit.
10. **Dùng `parallelStream().forEach` cập nhật shared `HashMap`.** Có thể data race/lost update.
11. **Tạo Stream rồi dùng lại sau terminal operation.** Stream không được reuse.
12. **Dùng `findAny` thay `findFirst` khi nghiệp vụ đòi vị trí đầu.** Không bảo toàn encounter order.
13. **Dùng `unordered()` để nhanh hơn nhưng bỏ hợp đồng thứ tự.** Có thể chọn sai record.
14. **Coi `Stream.toList` là mutable.** Từ Java 16, result list không cho sửa qua API.
15. **Coi mọi intermediate Stream operation đều tạo List.** Nhiều bước lazy/fused; chỉ một số cần giữ state/materialize.
16. **Coi Java Stream tự có backpressure/Kafka checkpoint/watermark.** Đây là runtime protocol riêng.
17. **Xử lý exception bằng `catch(Exception) -> null` rồi filter.** Có thể mất giao dịch.
18. **Đếm heartbeat/quarantine là doanh thu 0 mà không theo contract.** Làm sai ngữ nghĩa số liệu.
19. **Nhầm order ID với event ID trong dedup.** Có thể bỏ correction hợp lệ.
20. **Tính AVG bằng trung bình các AVG partial.** Không merge đúng sum/count.
21. **Dùng `double` tính tiền để tối ưu.** Phụ thuộc precision và rounding.
22. **Không giữ reference/schema version khi replay.** Pure mapper có thể cho output khác vì lookup ngoài đổi.
23. **Dùng log/debug làm commit proof.** Log có thể xuất hiện trước khi transaction rollback hoặc mất sau commit.
24. **Tối ưu throughput bằng phát request async trong `peek` không giới hạn.** Gây backlog/OOM.
25. **Test chỉ với input tuần tự không lỗi.** Không lộ race, replay và short-circuit.
26. **Coi một callback chạy là bằng chứng record đã publish FINAL.** Cần completeness/quality/commit.

## 23. Bài tập vận dụng

**Bài 1 — Lazy evaluation.** Tạo Stream có `map` in log nhưng chưa có terminal operation. Điều gì xảy ra? Sau `toList`, tại sao việc có log không nên là điều kiện thành công nghiệp vụ?

**Bài 2 — Non-interference.** Chỉ ra sai ở `list.stream().forEach(list::add)`. Viết hai cách an toàn để tạo list mới hoặc sửa list trước khi tạo Stream.

**Bài 3 — Filter side effect.** Một predicate xóa phần tử rỗng khỏi source ngay trong `filter`. Hãy sửa bằng `removeIf` riêng hoặc `filter(...).toList()` và nêu khác biệt về mutability.

**Bài 4 — Mutate object.** Dùng `peek` để `sale.setCategory("PHONE")`. Tại sao ngay cả khi không thấy `ConcurrentModificationException` vẫn nguy hiểm? Thay bằng immutable record như thế nào?

**Bài 5 — `count()` và `peek`.** Trên `List.of(1,2,3)`, viết code tăng `AtomicInteger` trong `peek` rồi gọi `count()`. Có được kỳ vọng counter bằng 3 không? Giải thích tối ưu `SIZED`.

**Bài 6 — `map` có side effect.** Nếu `map` gọi audit API rồi trả nguyên object và terminal chỉ là `count()`, điều gì có thể xảy ra? Đề xuất ranh giới audit đúng.

**Bài 7 — Short-circuit.** Với `anyMatch` gặp bản ghi sai ngay từ đầu, có phải `peek`/`map` đã chạy trên mọi bản ghi không? Vì sao không thể dùng nó để validate toàn bộ nguồn?

**Bài 8 — Thứ tự.** So `findFirst`, `findAny` và `limit` trên ordered/parallel Stream. Khi nào việc thay thế để tối ưu sẽ làm đổi business semantics?

**Bài 9 — Statelessness.** `filter(e -> counter.incrementAndGet() <= 100)` trên parallel Stream có trả 100 event đầu theo thứ tự nguồn không? Thay bằng cách nào?

**Bài 10 — Dedup.** Vì sao `filter(e -> seen.add(e.id()))` nguy hiểm khi parallel và khi replay? Viết `Collectors.toMap` để giữ một event theo ID và phát hiện conflict.

**Bài 11 — Business key.** Hai event cùng `orderId` nhưng một là correction hợp lệ. Tại sao dedup theo `orderId` sai? Xác định event ID/revision phù hợp.

**Bài 12 — Collector.** Viết `Collectors.toMap` cho `SUM/COUNT` theo `(currency,category)` với `Math.addExact`. Tại sao merge function không nên gọi database?

**Bài 13 — AVG.** Hai mapper có `sum=100,count=2` và `sum=900,count=9`. Tính AVG đúng và giải thích tại sao không lấy trung bình hai average.

**Bài 14 — Java demo.** Chạy `NonInterferingStreamDemo` và xác minh `rawRecords=8`, `normalizedRecords=7`, `uniqueEvents=6`, `duplicateAttempts=1`, `totalCents=4600`.

**Bài 15 — Source unchanged.** Thêm assertion rằng source giống snapshot ban đầu. Với source chứa mutable object, tại sao `List.copyOf` chưa đủ để phát hiện field bị sửa?

**Bài 16 — Conflict.** Sửa lần replay `E-03` trong demo thành 400 cent. Exception nào được kỳ vọng? Vì sao không được chọn ngẫu nhiên bản đầu/cuối?

**Bài 17 — Parallel aggregation.** Chạy cùng tập events với `parallelStream` cho `SUM` primitive. So kết quả với baseline và nêu điều kiện associative/overflow.

**Bài 18 — forEach.** Giải thích khác biệt giữa `forEach` và `forEachOrdered`, nhưng tại sao cả hai không tạo exactly-once transaction cho HTTP/DB?

**Bài 19 — Batch commit.** Một job stage 100 result, record thứ 101 parse sai. Nếu 100 record đầu đã được ghi DB trong `peek`, retry sẽ gặp nguy cơ gì? Thiết kế atomic unit hoặc committed prefix.

**Bài 20 — Streaming.** Một source liên tục có windowed aggregate, watermark và allowed lateness. Vì sao `Stream.peek` cộng vào `HashMap` toàn cục không thay được keyed state checkpoint?

**Bài 21 — Retry.** Event E-17 được commit vào sink nhưng mất ACK. Trong lần replay, những tác vụ map/log nào có thể chạy lại, còn business effect phải thế nào?

**Bài 22 — Metrics.** Bộ đếm `processed_total` trong `peek` có đáng tin cho số unique committed records không? Thiết kế bộ metric tách attempt, accepted, committed và published.

**Bài 23 — Quarantine.** Một record thiếu amount được `catch` và trả `null` rồi lọc bỏ. Điều gì sai? Viết sơ đồ xử lý STOP/SKIP/QUARANTINE với durable progress.

**Bài 24 — Backpressure.** Một lambda `peek` gửi async API cho mỗi event nhưng không chờ kết quả. Phân tích nguy cơ memory và sai commit; đề xuất bounded in-flight bytes/requests.

**Bài 25 — Distributed shuffle.** Một mapper chạy lại và gửi cùng partial SUM hai lần. Vì sao collector có tính associative chưa đủ để bảo đảm tổng cuối đúng? Cần thêm ID/commit protocol nào?

**Bài 26 — Testing.** Thiết kế bộ test chạy cùng input theo thứ tự đảo, parallel, duplicate, overflow, conflict, crash sau sink commit và validation failure. Nêu bất biến result/currency/window và source.

**Bài 27 — Code review.** Tìm ba điểm dễ sai trong:

```java
AtomicInteger count = new AtomicInteger();
List<Sale> result = source.parallelStream()
    .peek(x -> source.remove(x))
    .filter(x -> count.incrementAndGet() < 100)
    .peek(x -> database.insert(x))
    .toList();
```

Hãy viết lại theo hướng snapshot immutable → pure filter/map → collector/result → explicit commit.

### Gợi ý bài 14

```text
Input source        : 8 record
Loại heartbeat      : 1
Normalized records  : 7
Gửi lại E-03        : 1
Unique business ID  : 6

PHONE  = 1200 + 300 - 100 = 1400 cent
BOOK   = 500 + 200        = 700 cent
LAPTOP = 2500             = 2500 cent
TOTAL  = 4600 cent
```

### Gợi ý bài 27

Có ít nhất ba vấn đề độc lập:

1. `source.remove(x)` can thiệp nguồn đang được duyệt, đặc biệt nguy hiểm trong parallel Stream.
2. `count.incrementAndGet() < 100` khiến predicate phụ thuộc lịch thực thi, không chọn prefix xác định.
3. `database.insert(x)` trong `peek` không có bảo đảm được gọi đủ, commit an toàn hay idempotent khi retry.

Chỉ sửa một trong ba dòng mà giữ hai dòng còn lại **chưa** tạo pipeline đáng tin.

## 24. Ghi nhớ

**Không sửa nguồn đang được Stream duyệt và không dựa vào tác dụng phụ của `peek` để đạt kết quả nghiệp vụ.** Stream API ưu tiên hàm **non-interfering** và thường **stateless**; thao tác trung gian là lazy, một số phần xử lý có thể được lược bỏ hoặc chạy trên các thread khác nhau, và short-circuit chỉ thăm một phần input. `peek` hữu ích cho debug, không phải ranh giới commit, audit, ACK hoặc công bố.

Trong **DATA_PROCESSING**, hãy tách **biến đổi thuần hàm** (`filter/map/normalize`), **tích lũy theo collector/state có hợp đồng** (`dedup/groupBy/SUM/COUNT`) và **ghi hiệu lực ngoài** bằng transaction/idempotency/publish protocol rõ ràng. Với batch, không mutate source snapshot khi đọc; với streaming, keyed state và checkpoint thuộc runtime riêng; với phân tán, retry/shuffle cần attempt identity và commit marker; với parallel Stream, không dùng shared mutable state không được kiểm soát. Cuối cùng, kiểm chứng source không đổi, output đúng theo event ID/currency/window và kết quả giữ nguyên khi debug `peek` bị loại bỏ. **Một pipeline đáng tin phải đúng vì dữ liệu, hàm biến đổi và commit protocol — không phải vì một callback quan sát tình cờ đã chạy.**
