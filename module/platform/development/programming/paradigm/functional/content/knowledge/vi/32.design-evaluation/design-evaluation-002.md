# Vẽ luồng biến đổi cùng ranh giới trạng thái và tác dụng phụ

Một sơ đồ nghiệp vụ thường trông rất đơn giản:

```text
Đọc đơn hàng → Tính tổng → Lưu đơn hàng → Gửi thông báo
```

Nhưng từng mũi tên có thể che giấu câu hỏi quan trọng: **ai sở hữu dữ liệu ở mỗi bước; dữ liệu có thay đổi trong khi đang tính không; chỗ nào đọc database, đồng hồ hoặc cache; chỗ nào ghi trạng thái; nếu ghi thành công nhưng gửi thông báo thất bại thì sao?** Những vấn đề này khó phát hiện nếu sơ đồ chỉ liệt kê tên hàm.

Trong lập trình hàm, ta muốn mô tả rõ **luồng biến đổi giá trị**: từ các đầu vào ổn định qua những hàm thuần đến giá trị đầu ra; đồng thời **khoanh vùng tác dụng phụ** ở những nơi được phép tương tác với thế giới bên ngoài. Kỹ thuật vẽ sơ đồ chính là công cụ đánh giá thiết kế: nó làm lộ ra dependency ẩn, aliasing, transaction, thời điểm callback chạy và các trường hợp lỗi.

Bài thuộc chương **Đánh giá thiết kế** của module **FUNCTIONAL_PROGRAMMING**. Người học sẽ vận dụng tư duy **pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, Functor/Monad** và các đánh đổi trong phần mềm Java. Không cần phải sử dụng một framework lập trình hàm chuyên dụng: mục tiêu là **nhìn thấy và giải thích được một ranh giới trạng thái có chủ ý**, kể cả trong hệ thống hướng đối tượng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ một **luồng giá trị** từ nguồn dữ liệu đến kết quả cuối, không đánh đồng nó với thứ tự gọi hàm.
2. Đánh dấu điểm **đọc trạng thái**, **ghi trạng thái**, **I/O**, **xử lý thuần** và **ranh giới sở hữu dữ liệu**.
3. Xác định một biến đổi có thực sự thuần hay chỉ trông thuần vì hiệu ứng nằm trong getter/callback.
4. Chỉ ra rủi ro khi truyền **bean mutable, ORM entity, Date, List mutable hoặc SDK client** xuyên qua các tầng.
5. Thiết kế ranh giới tạo **snapshot/value object bất biến** trước khi vào lõi nghiệp vụ.
6. Thể hiện vai trò khác nhau của **port**, **adapter**, **functional core** và **imperative shell**.
7. Phân biệt luồng mô tả pipeline và thời điểm callback thực thi trong **Stream/lazy evaluation**.
8. Vẽ thứ tự tương tác bằng **sequence diagram** để thể hiện transaction, lỗi, retry và optimistic locking.
9. Tách **quyết định thuần** khỏi **lệnh hiệu ứng** và biểu diễn các nhánh thành công/thất bại.
10. Đánh giá concurrency, idempotency, thứ tự event và lifecycle của tài nguyên qua sơ đồ.
11. Liên hệ từng mũi tên với một **hợp đồng kiểm thử** và bằng chứng quan sát được.
12. So sánh hai phương án thiết kế theo tính đúng, khả năng kiểm thử, coupling, latency và chi phí cấp phát.

## 2. Vì sao cần vẽ sơ đồ trước khi refactor?

Một đoạn mã Java có thể trông như thế này:

```java
orders.stream()
    .map(order -> order.getLines())
    .flatMap(List::stream)
    .mapToLong(line -> line.getPriceCents())
    .sum();
```

Nhìn mã nguồn, ta dễ hình dung ba phép biến đổi dữ liệu. Nhưng nếu `order` là một ORM entity, `getLines()` có thể kích hoạt lazy loading; nếu `getPriceCents()` là getter của SDK có cache, nó có thể đọc giá động hoặc cập nhật state. Cả pipeline khi đó không còn là phép toán thuần trên đầu vào bất biến.

Sơ đồ có ích vì buộc ta trả lời:

- **Đầu vào là giá trị hay tham chiếu tới object đang sống?**
- **Ai có quyền sửa object?**
- **Mũi tên là hàm tính toán hay lời gọi có I/O?**
- **Khi nào việc đọc/ghi xảy ra?**
- **Độ nhất quán giữa các field được đảm bảo ở đâu?**
- **Có lỗi nào có thể phát sinh và ai xử lý?**
- **Kết quả có còn đúng nếu chạy lại, đổi thứ tự hoặc chạy song song?**

Nếu không thể trả lời, sơ đồ chỉ là hình minh họa, **chưa phải bằng chứng đánh giá thiết kế**.

## 3. Ký pháp đề xuất: V, P, R, W, B và C

Để tránh mỗi người dùng một màu hoặc ký hiệu khác nhau, bài này dùng nhãn **chữ** độc lập với màu:

| Nhãn | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `V` (*Value*) | Giá trị ổn định theo hợp đồng | `OrderSnapshot`, `Money`, `SearchCriteria` |
| `P` (*Pure*) | Phép biến đổi không đọc state ẩn, không có side effect quan sát được | `calculateTotal(snapshot)` |
| `R` (*Read*) | Đọc môi trường hoặc state có thể thay đổi | `repository.load`, `Instant.now` |
| `W` (*Write*) | Ghi hoặc phát hiệu ứng ra ngoài | `save`, `sendEmail`, `logger.info` |
| `B` (*Boundary*) | Ranh giới chuyển đổi ownership hoặc tầng có hiệu ứng | `Entity → OrderSnapshot` |
| `C` (*Control*) | Quyết định điều phối, nhánh lỗi, retry, cancellation | `if version conflict` |

Đây là **quy ước của bài học**, không phải ký hiệu chuẩn UML hay một hệ kiểu trong Java.

```mermaid
flowchart LR
  A["[R] Repository.load"] --> B["[B] Snapshot mapper"]
  B --> C["[V] OrderSnapshot"]
  C --> D["[P] calculateTotal"]
  D --> E["[V] Decision"]
  E --> F["[W] saveIfVersionMatches"]
  F --> G{"[C] Thành công?"}
  G -->|Có| H["[W] publish/audit"]
  G -->|Không| I["[C] Conflict handling"]
```

Lưu ý: một mapper đọc bean mutable **không tự thuần** chỉ vì đầu ra là record. Ký hiệu `B` nhấn mạnh ranh giới; ở đó có thể phải dùng lock/transaction để tạo snapshot nhất quán.

## 4. Ba dạng sơ đồ bổ sung cho nhau

Không có một loại biểu đồ duy nhất trả lời mọi câu hỏi.

| Sơ đồ | Trả lời tốt nhất | Không thể hiện đầy đủ nếu đứng một mình |
| --- | --- | --- |
| **Data-flow diagram** | Giá trị nào chảy qua các phép biến đổi nào? | Thời điểm chạy và lỗi |
| **Sequence diagram** | Thành phần nào gọi thành phần nào, khi nào, theo thứ tự nào? | Cấu trúc bất biến của dữ liệu |
| **State/transition diagram** | Điều kiện nào đưa trạng thái từ A sang B? | Ai giữ kết nối hay tạo DTO |
| **Ownership map** | Ai sở hữu object, ai được sửa, ai có thể giữ alias? | Chính sách retry và thời gian |
| **Effect inventory** dạng bảng | Tác dụng phụ cụ thể, nguyên nhân lỗi, người chịu trách nhiệm | Quan hệ hình học giữa các tầng |

Một bài đánh giá tốt thường gồm **ít nhất một data-flow diagram và một bảng hợp đồng**, thêm sequence/state diagram ở đoạn có transaction hoặc bất đồng bộ.

## 5. Phân biệt luồng dữ liệu với luồng điều khiển

Hai câu sau khác nhau:

1. “Giá trị `OrderSnapshot` được truyền vào `calculate`.”
2. “Phương thức `calculate` được thực thi ngay khi tạo một Stream pipeline.”

Câu đầu nói về **quan hệ dữ liệu**. Câu thứ hai nói về **thời điểm thực thi** và có thể sai khi callback được trì hoãn.

```java
java.util.stream.Stream<Integer> pipeline =
    java.util.stream.IntStream.range(0, 100)
        .boxed()
        .map(n -> n * 2);

// Chưa có terminal operation: callback map chưa xử lý phần tử.
long count = pipeline.count();
```

Một Stream có thể tối ưu `count` trên nguồn có kích thước biết trước để không cần chạy một số callback trung gian. Nếu callback `map` có tác dụng phụ, việc suy ra số lần chạy từ sơ đồ dữ liệu sẽ sai.

Vì thế, bên cạnh mỗi pipeline, hãy ghi **trigger** thực thi:

```text
[Data-flow] source --map--> filter --sorted--> result
[Trigger]   terminal operation: toList()
[Effects]   callbacks must be stateless/non-interfering
[Timing]    các bước trung gian lazy; sorted có state nội bộ
```

## 6. Bắt đầu từ sự kiện và kết quả quan sát được

Giả sử chức năng của ta là **chốt tổng tiền đơn hàng**:

- Đọc đơn hàng hiện hành.
- Tính tổng các dòng tiền theo đơn vị cent.
- Ghi tổng tiền nếu phiên bản đơn hàng vẫn còn đúng.
- Tạo audit record nếu thao tác ghi thành công.
- Trả kết quả cho caller.

Một luồng chỉ ghi tên hành động:

```text
load → calculate → save → audit
```

chưa đủ. Hãy xác định **đầu ra quan sát được**:

| Đầu ra/hiệu ứng | Người quan sát | Trạng thái nào quan trọng? |
| --- | --- | --- |
| Tổng tiền được tính | Caller hoặc domain service | Giá và số lượng tại snapshot |
| Tổng tiền được ghi | Repository/DB | ID và version phải khớp |
| Audit record | Hệ thống vận hành | Có được ghi khi commit chưa? |
| Lỗi không tìm thấy | API caller | Phân biệt absence với lỗi hạ tầng |
| Version conflict | API caller | Có cho retry không? |
| Timeout hoặc cancellation | Caller và hạ tầng | Có thể lệnh đã ghi dù response mất? |

Điều này giúp tránh sơ đồ “chỉ có đường thành công” mà không giải thích vì sao dữ liệu có thể sai dù tính toán đúng.

## 7. Bản vẽ ban đầu: hiệu ứng bị giấu trong lõi

Một triển khai dễ gặp:

```java
long recalculate(OrderEntity order) {
    long total = order.getLines().stream()
        .mapToLong(line ->
            line.getPriceCents() * line.getQuantity()
        )
        .sum();

    auditService.record(order.getId(), total);
    order.setTotalCents(total);
    return total;
}
```

Đây là mã **minh họa**; `OrderEntity` và `auditService` không phải Java SE.

Điểm đáng lo:

1. `getLines` có thể lazy-load từ database.
2. `line.getPriceCents` có thể đọc state có thể thay đổi.
3. Phép nhân và cộng `long` không kiểm tra tràn.
4. `auditService.record` có I/O/side effect.
5. `setTotalCents` sửa entity managed, có thể kích hoạt dirty checking.
6. Audit có thể được ghi **trước** khi transaction lưu thành công.
7. Transaction, version và ranh giới nhất quán **không hiện trong chữ ký**.

### Sơ đồ trước khi sửa

```mermaid
flowchart TD
  A["[R] ORM Entity (mutable)"] --> B["Getter: getLines"]
  B --> C["Stream.mapToLong"]
  C --> D["[?] Getter giá, số lượng"]
  D --> E["[P?] sum"]
  E --> F["[W] auditService.record"]
  F --> G["[W] entity.setTotal"]
  G --> H["Kết quả"]
  B -.-> I["[R] Lazy SQL?"]
  D -.-> J["[R/W] Cache hoặc state?"]
  G -.-> K["[W] Flush lúc nào?"]
```

Dấu `[?]` và mũi tên nét đứt biểu thị **điều chưa được xác minh**, không phải khẳng định mọi ORM getter đều gọi SQL. Một sơ đồ đánh giá thiết kế tốt **đánh dấu bất định thay vì bịa ra bảo đảm**.

## 8. Lập bảng “hành vi ẩn” trước khi vẽ lại

| Biểu thức | Đầu vào thực | Đọc state ẩn? | Ghi ngoài? | Cần kiểm tra |
| --- | --- | --- | --- | --- |
| `order.getLines()` | Entity + persistence context | Có thể | Có thể thay trạng thái ORM cache | Fetch strategy, transaction |
| `line.getPriceCents()` | Bean mutable | Có thể | Tùy implementation | Giá có đổi giữa hai getter? |
| `n * quantity` | Hai số nguyên | Không | Không | Overflow và đơn vị |
| `sum()` | Stream đầu vào | Không nếu callback thuần | Không ngoài accumulator | Overflow, input nhất quán |
| `audit.record` | ID, tổng | Có thể | Có | Retry, idempotency, transaction |
| `order.setTotal` | Entity managed | Đọc/ghi state entity | Có | Dirty checking, version, flush |
| `return total` | Giá trị long | Không | Không | Có phản ánh dữ liệu đã commit? |

Bảng này chính là **effect inventory**. Sau khi kiểm tra hợp đồng thật của repository/ORM/SDK, đánh dấu “có thể” thành “có/không” kèm bằng chứng. Nếu chưa biết, giữ nhãn **chưa xác minh**; không tự xem nó là pure.

## 9. Ranh giới đầu tiên: từ entity/DTO sang snapshot

Để phần tính toán chỉ dựa vào input, chuyển dữ liệu mutable thành giá trị:

```java
record LineValue(long unitPriceCents, int quantity) {
    LineValue {
        if (unitPriceCents < 0 || quantity < 0) {
            throw new IllegalArgumentException("Invalid line");
        }
    }
}

record OrderSnapshot(
        String id,
        long version,
        java.util.List<LineValue> lines) {
    OrderSnapshot {
        if (id == null || id.isBlank() || version < 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        lines = java.util.List.copyOf(lines);
    }
}
```

`LineValue` chứa primitive bất biến. `OrderSnapshot.lines` là một List snapshot không sửa được; vì phần tử là record chỉ có primitive nên **đồ thị giá trị của ví dụ này bất biến theo hợp đồng miền**.

### Sơ đồ ranh giới

```mermaid
flowchart LR
  A["ORM entity / SDK bean mutable"] -->|"[R] đọc dữ liệu trong điều kiện nhất quán"| B["[B] Mapper"]
  B -->|"copy + validate"| C["[V] OrderSnapshot"]
  C -->|"chỉ giá trị"| D["[P] calculate"]
  D --> E["[V] Decision"]
```

**Không suy luận sai:** một `record` bất biến không chứng minh **ảnh chụp được tạo nhất quán**. Nếu thread khác sửa giá và số lượng giữa các lần đọc, snapshot có thể chứa một tổ hợp field chưa từng tồn tại cùng lúc.

Khi nguồn biến động, ranh giới `B` phải có **transaction/isolation**, **lock do cả bên đọc và ghi tuân thủ**, giao thức versioned read hoặc API snapshot thích hợp.

## 10. Bản đồ quyền sở hữu và aliasing

Một kiến trúc sai có thể truyền **cùng tham chiếu mutable** qua nhiều tầng:

```text
Repository.entity ──────────────> Service ──────────> HTTP response
        │                             │                     │
        └── ORM còn được quản lý      └── sửa price?       └── serialize lazy?
```

Tầng service có thể sửa entity, response serializer có thể gọi getter lazy, và ORM có thể cập nhật state khi flush. Cách nhìn này khác data flow theo giá trị: các mũi tên là **chia sẻ alias**, không phải bản sao.

Đề xuất thêm nhãn cho mỗi cạnh:

| Nhãn cạnh | Diễn giải | Rủi ro |
| --- | --- | --- |
| `ref/mutable` | Chia sẻ reference có thể sửa | Caller khác sửa, race, aliasing |
| `copy/value` | Chuyển thành giá trị riêng | Chi phí copy, validate |
| `view/read-only` | Chỉ cho đọc qua một API | Có thể vẫn chia sẻ storage mutable |
| `id/version` | Chỉ chuyển ID và version | Cần tải lại khi dùng |
| `command` | Giá trị mô tả việc cần làm | Chưa thực thi hiệu ứng |

Ví dụ `Collections.unmodifiableList(original)` là một **view không sửa được qua reference ấy**, nhưng `original` vẫn có thể bị sửa từ nơi khác. `List.copyOf(original)` chụp cấu trúc list theo hợp đồng; tuy nhiên, nếu phần tử là JavaBean mutable thì nó không tạo bất biến sâu.

### Khi nào copy là phù hợp?

Copy ở ranh giới khác ownership thường có giá trị nhất; không nhất thiết tạo bản sao cho mỗi phép `map` thuần. Nếu ứng dụng xử lý dữ liệu lớn, hãy tạo snapshot của **những field thực sự cần**, thay vì deep-copy cả ORM graph.

## 11. Ranh giới thứ hai: giá trị quyết định và lệnh hiệu ứng

Một lõi thuần có thể trả **quyết định**:

```java
record TotalDecision(
        String orderId,
        long expectedVersion,
        long totalCents) {}
```

Không nhất thiết gọi repository ngay trong hàm tính toán:

```java
static TotalDecision decideTotal(OrderSnapshot order) {
    long sum = 0L;

    for (LineValue line : order.lines()) {
        long amount = Math.multiplyExact(
            line.unitPriceCents(),
            (long) line.quantity()
        );
        sum = Math.addExact(sum, amount);
    }

    return new TotalDecision(
        order.id(),
        order.version(),
        sum
    );
}
```

`decideTotal`:

- Chỉ nhận `OrderSnapshot` bất biến.
- Tính với `Math.multiplyExact`/`Math.addExact` để phát hiện tràn `long`.
- Không đọc DB, clock, cấu hình động hoặc biến global.
- Không ghi dữ liệu ra hệ thống khác.
- Trả giá trị chứa **ID, phiên bản mong đợi và tổng tiền**.

Tính toán vẫn có miền hợp lệ về số học; exception báo tràn là một nhánh lỗi cần thiết kế ở biên. Nếu cần trả lỗi thành giá trị, có thể dùng `Result/Either` hay một `sealed interface` với nhánh `Success/Failure`.

### Sơ đồ

```text
[V] OrderSnapshot --[P] decideTotal--> [V] TotalDecision
                                           |
                                           v
                                [W] saveIfVersionMatches
                                           |
                                           v
                                  [C] success/conflict
```

Một `TotalDecision` bất biến có thể dễ test, retry hoặc ghi log như **dữ liệu mô tả ý định**. Nó không bảo đảm lệnh sẽ được chạy đúng một lần.

## 12. Ranh giới thứ ba: nơi ghi phải có hợp đồng nguyên tử

Giả sử có hai request cùng đọc version 7:

```text
T1: load version 7 → decide total 1000
T2: load version 7 → decide total 1200
T2: save condition version 7 → success, version mới 8
T1: save condition version 7 → conflict
```

Một phương thức port có thể diễn đạt hợp đồng mong muốn:

```java
interface OrderPort {
    java.util.Optional<OrderSnapshot> load(String id);

    boolean saveTotalIfVersionMatches(
        String id,
        long expectedVersion,
        long totalCents
    );
}
```

Nhưng **chỉ việc khai báo interface không tạo ra atomicity**. Adapter phải thực hiện điều kiện version bằng một transaction hoặc thao tác compare-and-set **nguyên tử ở nơi lưu dữ liệu**. Kiểm tra version rồi gọi `save` không điều kiện trong hai bước là một race.

### Cần ghi gì lên sơ đồ?

- `[W] Atomic conditional update` — nếu adapter thực sự bảo đảm điều đó.
- `[C] 0 rows updated → conflict` — nếu API DB dùng kết quả số dòng.
- `[C] transient failure` — timeout, connection error, deadlock.
- `[C] unknown outcome` — server có thể đã commit trước khi response mất.

Không mặc định version conflict là lỗi hạ tầng có thể retry ngay. Retry thường cần **đọc snapshot mới và tính lại quyết định**; còn lỗi mạng với outcome không biết cần chính sách idempotency/truy vấn trạng thái riêng.

## 13. Ranh giới audit: trước hay sau commit?

Nếu ghi audit **trước** khi lưu thành công, ta có thể ghi nhận một thay đổi **không bao giờ xảy ra**. Nếu ghi audit **sau** khi DB commit, ta có thể gặp tình huống DB thành công nhưng audit thất bại.

```mermaid
sequenceDiagram
  participant A as Application
  participant D as Database
  participant U as Audit sink
  A->>D: saveIfVersionMatches
  alt Commit thành công
    D-->>A: success
    A->>U: recordDecision
    alt Audit thành công
      U-->>A: recorded
    else Audit lỗi
      U--xA: failure
      Note over A,D: DB đã commit; không tự rollback từ xa
    end
  else Conflict
    D-->>A: conflict
    Note over A,U: Không phát audit success
  end
```

Sơ đồ sequence làm rõ một điểm mà flowchart đơn giản thường che: **thứ tự các hiệu ứng và khoảng trống nhất quán**.

Nếu audit bắt buộc phải được ghi **cùng giao dịch** với thay đổi DB, có thể sử dụng **transactional outbox**: lưu bản ghi sự kiện/outbox trong cùng transaction; một cơ chế phát riêng gửi nó ra ngoài, có idempotency/deduplication theo hợp đồng. Sơ đồ phải nói rõ điều gì là **atomic trong DB** và điều gì chỉ là **at-least-once delivery** hoặc một cam kết khác.

## 14. Ranh giới thời gian và số ngẫu nhiên

Hai dependency ẩn phổ biến:

```java
static boolean expired(java.time.Instant deadline) {
    return java.time.Instant.now().isAfter(deadline);
}

static String createCode() {
    return "CODE-" + java.util.concurrent.ThreadLocalRandom
        .current()
        .nextInt(1000, 10_000);
}
```

Cùng đối số, kết quả có thể khác khi thời gian trôi hoặc PRNG tiến trạng thái. Thay đổi sơ đồ:

```mermaid
flowchart LR
  A["[R] Clock.instant()"] --> B["[V] now"]
  C["[V] deadline"] --> D["[P] expired(deadline, now)"]
  B --> D
  E["[R] Random source"] --> F["[V] random value"]
  F --> G["[P] formatCode(value)"]
```

Hàm `expired(deadline, now)` thuần trên hai `Instant`; `formatCode(value)` thuần trên số có miền hợp lệ. Đọc clock và random nằm ngoài ranh giới tính toán.

**Tiêm `Clock` hoặc `Random` không tự làm phép đọc thành pure function.** Nó chỉ làm capability trở nên tường minh, dễ thay thế trong test. Muốn phần lõi thuần theo giá trị, hãy đưa `Instant` hay giá trị random đã sinh vào làm input.

## 15. Ranh giới đọc dữ liệu: “read only” vẫn có hiệu ứng

Một thao tác chỉ đọc database vẫn phụ thuộc trạng thái ngoài:

```java
static long currentPrice(String productId) {
    return repository.loadPrice(productId);
}
```

`repository` trong ví dụ là dependency minh họa, không phải biến Java được khai báo ở đây.

Nếu DB cập nhật giá, cùng `productId` có thể cho hai giá trị khác nhau. Vì vậy:

- **Không ghi** ≠ **thuần**.
- **Không dùng setter** ≠ **thuần**.
- **Có return value** ≠ **thuần**.
- **Getter method reference** ≠ **thuần**.

Khi vẽ, đánh dấu nguồn DB/SDK/ORM bằng `[R]`. Sau khi tạo snapshot ổn định, đánh dấu giá trị bằng `[V]` và những phép thuần theo giá trị bằng `[P]`.

### Nguồn dữ liệu mới nhất không đồng nghĩa snapshot nhất quán

Nếu hệ thống cần xác nhận tồn kho ở thời điểm ghi, snapshot chụp trước đó **có thể đã cũ**. Ranh giới tính toán giúp suy luận, nhưng tầng ghi vẫn phải kiểm tra điều kiện động (version, stock, balance) trong transaction hoặc một giao thức concurrency đúng.

## 16. Ranh giới lỗi: vắng mặt khác với thất bại

Đường xử lý đầu vào của repository có thể có các kết quả:

| Tình huống | Mô hình phù hợp | Vai trò của sơ đồ |
| --- | --- | --- |
| Đơn hàng tìm thấy | `OrderSnapshot` | Đi vào core |
| Không tìm thấy | `Optional.empty` hoặc NotFound | Nhánh riêng |
| Dữ liệu sai bất biến | Validation error | Không đưa vào core |
| Lỗi mạng/DB | Exception/Result thất bại | Retry/fail theo chính sách |
| Tràn số trong core | Domain arithmetic error | Không thử save |
| Version conflict | Conflict có kiểu | Reload/decide again nếu được phép |
| Commit outcome không rõ | Unknown outcome | Tránh retry thiếu idempotency |
| Cancellation/interruption | Hủy hoặc truyền signal | Không nuốt cờ interrupt |

Không nên biến mọi lỗi repository thành `Optional.empty()`, vì như vậy **timeout và không tìm thấy trở thành một**.

```mermaid
flowchart TD
  A["[R] load"] --> B{"[C] Kết quả đọc"}
  B -->|Found| C["[V] Snapshot"]
  B -->|NotFound| D["Trả not-found"]
  B -->|Infrastructure failure| E["Báo lỗi / retry policy"]
  C --> F["[P] decide"]
  F --> G{"[C] Hợp lệ?"}
  G -->|Không| H["Domain failure"]
  G -->|Có| I["[W] Save with expected version"]
  I --> J{"[C] Outcome"}
  J -->|Success| K["Committed"]
  J -->|Conflict| L["Reload hoặc trả conflict"]
  J -->|Unknown| M["Reconcile / idempotency"]
```

Cách này cho thấy **Result/Either/Optional** có thể giúp mô hình hóa nhánh dữ liệu; nhưng bản thân container không tự biến thao tác I/O bên trong thành thuần.

## 17. Callback và Stream: hợp thành không đồng nghĩa không có hiệu ứng

`Predicate`, `Function`, `Consumer` hoặc `Comparator` chỉ là các giao diện chức năng. Callback bên trong có thể đọc network hoặc sửa biến ngoài:

```java
java.util.concurrent.atomic.AtomicInteger calls =
    new java.util.concurrent.atomic.AtomicInteger();

long count = java.util.stream.IntStream.range(0, 100)
    .map(n -> {
        calls.incrementAndGet();
        return n * 2;
    })
    .count();
```

Trên một số pipeline có kích thước biết trước, `count` có thể tính mà không thực hiện `map` trên từng phần tử. Do đó `calls` **không phải số lượt xử lý được bảo đảm**.

Trên sơ đồ cần tách:

```text
[Definition]  xây Stream với map/filter
[Execution]   terminal: count / toList / findFirst
[Callback]    chỉ giá trị thuần hay có side effect?
[Resource]    nguồn có cần close?
[Order]       encounter order, short-circuit, parallel?
```

Với `Optional.map`, mapper chạy ngay khi Optional có giá trị; với `Stream.map`, callback thường lười đến terminal. **Không thể suy cùng một thời điểm đánh giá từ tên `map`**.

Nếu audit là việc bắt buộc, đặt nó vào shell với hợp đồng riêng; đừng giấu vào `peek`/`map`/`filter` rồi dựa vào số lần callback.

## 18. Ranh giới của xử lý song song

Một thiết kế chạy tuần tự có thể vô tình dựa vào thứ tự và mutation:

```java
java.util.List<Integer> shared = new java.util.ArrayList<>();

// Không an toàn khi thêm .parallel():
// IntStream.range(0, 10_000).parallel()
//     .forEach(shared::add);
```

Một `ArrayList` dùng chung không được bảo vệ khi nhiều thread cùng gọi `add`. Đổi sang `AtomicInteger` có thể làm tăng counter thread-safe, nhưng callback vẫn **không thuần**.

Khi vẽ luồng song song:

- Chỉ rõ **phạm vi ownership của mỗi worker/partition**.
- Phân biệt **accumulator cục bộ** và **shared mutable state**.
- Ghi điều kiện **associativity** và identity cho reduce/collector.
- Nêu yêu cầu **encounter order** hoặc chấp nhận kết quả không thứ tự.
- Xác định tác dụng phụ nào có thể chạy nhiều lần hoặc bị hủy.
- Đánh dấu nơi **join/merge** và kiểm tra kết quả tương đương theo hợp đồng.

```mermaid
flowchart TD
  A["[V] N phần tử ổn định"] --> B["Chia partition"]
  B --> C["[P] Worker A: fold local"]
  B --> D["[P] Worker B: fold local"]
  C --> E["[P] combine associatively"]
  D --> E
  E --> F["[V] Result"]
```

Sơ đồ chỉ hợp lệ khi phép gộp có các tính chất cần thiết; ví dụ phép trừ không kết hợp, còn phép cộng `double` không kết hợp bit-for-bit vì làm tròn. Vì vậy, **callback thuần chưa đủ** để khẳng định mọi parallel reduction là tương đương.

## 19. Ranh giới bất đồng bộ: đăng ký khác với thực thi

Một pipeline với `CompletableFuture` có thể làm người đọc tưởng mọi bước chạy tuần tự trên cùng thread:

```java
java.util.concurrent.CompletableFuture<String> result =
    java.util.concurrent.CompletableFuture
        .completedFuture("A")
        .thenApply(String::toLowerCase)
        .thenApply(String::trim);
```

Ở ví dụ này các callback là biến đổi trên `String`. Nhưng nếu thay bằng callback gửi thông báo, cần xác định **thread chạy callback, thời điểm hoàn tất, xử lý exception và cancellation**.

### Sequence diagram cho tác vụ bất đồng bộ

```mermaid
sequenceDiagram
  participant API as API Handler
  participant FUT as CompletableFuture
  participant WRK as Worker/Executor
  participant EXT as External API
  API->>FUT: Register transformation
  Note over API,FUT: Đăng ký callback không đồng nghĩa callback đã chạy
  FUT->>WRK: Schedule/run when prerequisite ready
  WRK->>EXT: [W] send / [R] fetch
  alt External API success
    EXT-->>WRK: Response
    WRK-->>FUT: Complete with value
  else Exception
    EXT--xWRK: Error
    WRK-->>FUT: Complete exceptionally
  end
  FUT-->>API: Observe result/exception
```

Đây là sơ đồ khái niệm, **không khẳng định** `thenApply` luôn lên executor riêng: `thenApply` có thể chạy trên thread làm hoàn tất future hoặc thread gọi tùy trạng thái; `thenApplyAsync` có quy tắc scheduling riêng và có thể nhận executor.

### Thêm điều kiện quan sát

Khi review một flow async, kiểm tra:

- Có quyền hủy không, và hủy được truyền tới I/O thế nào?
- Callback có thể hoàn thành sau khi request ban đầu kết thúc không?
- Có giới hạn thời gian, retry hoặc backpressure không?
- Có đọc state mutable cùng lúc với worker khác không?
- Một lỗi sau khi đã có side effect được thể hiện ra sao?
- Dữ liệu capture trong lambda có giữ cả request/session lâu hơn cần thiết không?

Một hàm thuần trong future dễ thử độc lập; **chuỗi future có I/O vẫn là chương trình effectful**.

## 20. Ranh giới nguồn Stream và tài nguyên

`Stream` có thể nhận nguồn từ collection bất biến hoặc từ file/cursor. Hai tình huống có **ownership tài nguyên** khác nhau:

```java
long countInMemory = java.util.List.of("A", "B")
    .stream()
    .filter(s -> !s.isBlank())
    .count();
```

và:

```java
static long countFromFile(java.nio.file.Path path)
        throws java.io.IOException {
    try (var lines = java.nio.file.Files.lines(path)) {
        return lines.filter(s -> !s.isBlank()).count();
    }
}
```

Pipeline sau có thể lỗi khi đọc file và phải **đóng Stream nguồn**. Nếu gọi `Files.lines` trong `flatMap`, phải xác định rõ lifecycle và bảo đảm nguồn ngoài luôn được đóng, kể cả exception/cancellation.

### Sơ đồ ownership

```text
[B] FileReader/Repository adapter
  ├── [R] mở resource
  ├── [R] duyệt dữ liệu theo chunk
  ├── [P] transform từng value khi đã có snapshot
  └── [W] close resource trong try-with-resources
          |
          v
       [V] Result
```

`close` thường là hiệu ứng quản lý tài nguyên, dù không “thay đổi nghiệp vụ”. Không đưa resource/cursor sống vào value object của pure core rồi mặc định nó có thể được dùng lại nhiều lần.

## 21. Luồng trạng thái hữu hạn: từ Draft sang Committed

Ngoài data flow, dùng **state diagram** khi các trạng thái nghiệp vụ quyết định những bước được phép thực hiện.

```mermaid
stateDiagram-v2
  [*] --> Loaded
  Loaded --> Decided: Pure calculation
  Decided --> Committed: Versioned write success
  Decided --> Conflict: Version mismatch
  Decided --> Failed: Validation or infrastructure failure
  Conflict --> Loaded: Reload if policy allows
  Committed --> AuditPending: Audit not yet delivered
  AuditPending --> Audited: Audit confirmed
  AuditPending --> AuditPending: Retry with deduplication
  Audited --> [*]
  Failed --> [*]
```

**Chú ý:** sơ đồ minh họa trạng thái điều phối, không phải FSM bắt buộc của mọi đơn hàng. `AuditPending` là trạng thái cần quan sát thật nếu thiết kế yêu cầu theo dõi audit/outbox; chỉ vẽ nó mà không lưu/điều phối tương ứng **không biến nó thành cam kết hệ thống**.

### Nhánh “unknown commit outcome”

Nếu kết nối mất ngay sau khi gửi lệnh ghi, caller có thể không biết DB đã commit chưa. Cần biểu diễn riêng một trạng thái **unknown outcome/reconciliation**; không tự gán “Failed” rồi retry lệnh không idempotent.

### State diagram và tác dụng phụ

Một mũi tên “Decided → Committed” có thể yêu cầu:

- Điều kiện version nguyên tử.
- Transaction hoặc API có semantics ghi phù hợp.
- Cơ chế chống lặp lệnh khi retry.
- Event/outbox nếu cần thông báo đáng tin.
- Trả trạng thái xác thực thay vì đoán theo response.

Nó không phải một lời gọi hàm thuần, dù input command là record bất biến.

## 22. Luồng hai pha: tạo quyết định và thực thi quyết định

Một pattern hữu dụng là:

1. **Decide:** dữ liệu → quyết định.
2. **Execute:** quyết định → hiệu ứng / trạng thái lưu trữ.

```text
[V] OrderSnapshot
    |
    v
[P] decideTotal(snapshot)
    |
    v
[V] TotalDecision(orderId, expectedVersion, total)
    |
    v
[W] port.saveIfVersionMatches(...)
    |
    +--> [C] success
    +--> [C] version conflict
    +--> [C] infrastructure error / unknown outcome
```

### Những lợi ích có thể đánh giá

- **Kiểm thử:** `decideTotal` không cần DB/mocking.
- **Tính minh bạch:** giá trị mô tả ý định ghi là dữ liệu có thể log/inspect theo chính sách.
- **Hợp thành:** nhiều hàm thuần có thể biến đổi snapshot trước khi tạo command.
- **Dễ sửa:** business rule thay đổi mà không phải sửa adapter I/O nếu hợp đồng command giữ nguyên.

### Những giới hạn không được che

- Snapshot có thể stale.
- Command có thể bị thực thi nhiều lần nếu retry.
- Có thể lỗi giữa ghi DB và audit.
- I/O cần transaction, idempotency, cancellation và phân quyền.
- Giá trị immutable **không tự khóa tài nguyên hay làm thao tác nguyên tử**.

Sơ đồ nên có **nhánh lỗi bên cạnh nhánh thành công**; nếu không, nó dễ tạo ảo tưởng an toàn.

## 23. Chương trình Java 17+: hiện thực hóa sơ đồ

Chương trình `FlowBoundaryDemo.java` dưới đây có ba phần rõ ràng:

- Model và `decideTotal`: chỉ biến đổi **giá trị**.
- `OrderPort`/`AuditPort`: **hợp đồng có hiệu ứng**.
- `process`: **imperative shell** điều phối load, decide, conditional save, audit.

Để ví dụ chạy độc lập, adapter dùng dữ liệu trong bộ nhớ. **Nó không mô phỏng đầy đủ transaction của DB**. Trong ứng dụng thực, conditional write cần được triển khai bằng thao tác nguyên tử của nơi lưu trữ.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public class FlowBoundaryDemo {

    record OrderLine(long unitPriceCents, int quantity) {
        OrderLine {
            if (unitPriceCents < 0 || quantity < 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }
    }

    record OrderSnapshot(
            String id,
            long version,
            List<OrderLine> lines) {

        OrderSnapshot {
            if (id == null || id.isBlank() || version < 0) {
                throw new IllegalArgumentException("Invalid order");
            }
            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );
        }
    }

    record TotalDecision(
            String orderId,
            long expectedVersion,
            long totalCents) {}

    // [P] Pure core: không đọc DB, clock hay biến global.
    static TotalDecision decideTotal(OrderSnapshot order) {
        Objects.requireNonNull(order, "order");
        long total = 0L;

        for (OrderLine line : order.lines()) {
            long lineTotal = Math.multiplyExact(
                line.unitPriceCents(),
                (long) line.quantity()
            );
            total = Math.addExact(total, lineTotal);
        }

        return new TotalDecision(
            order.id(),
            order.version(),
            total
        );
    }

    // [R/W] Port: có thể truy cập trạng thái/hạ tầng.
    interface OrderPort {
        Optional<OrderSnapshot> load(String id);

        boolean saveIfVersionMatches(
            String id,
            long expectedVersion,
            long totalCents
        );
    }

    // [W] Port: audit được thực thi tại boundary.
    interface AuditPort {
        void record(TotalDecision decision);
    }

    // Giá trị mô tả kết quả điều phối.
    sealed interface Outcome {
        record Committed(TotalDecision decision)
            implements Outcome {}

        record NotFound(String id)
            implements Outcome {}

        record Conflict(String id, long expectedVersion)
            implements Outcome {}
    }

    // [C/R/W] Shell: không thuần, điều phối hiệu ứng.
    static Outcome process(
            String id,
            OrderPort orders,
            AuditPort audit) {

        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(orders, "orders");
        Objects.requireNonNull(audit, "audit");

        Optional<OrderSnapshot> loaded = orders.load(id);

        if (loaded.isEmpty()) {
            return new Outcome.NotFound(id);
        }

        TotalDecision decision = decideTotal(loaded.get());

        boolean saved = orders.saveIfVersionMatches(
            decision.orderId(),
            decision.expectedVersion(),
            decision.totalCents()
        );

        if (!saved) {
            return new Outcome.Conflict(
                id,
                decision.expectedVersion()
            );
        }

        // Cảnh báo: audit ở đây KHÔNG nguyên tử với save.
        audit.record(decision);

        return new Outcome.Committed(decision);
    }

    static final class InMemoryOrderPort implements OrderPort {
        private OrderSnapshot current;
        private long savedTotal;

        InMemoryOrderPort(OrderSnapshot initial) {
            current = Objects.requireNonNull(initial);
        }

        @Override
        public synchronized Optional<OrderSnapshot> load(String id) {
            return current.id().equals(id)
                ? Optional.of(current)
                : Optional.empty();
        }

        @Override
        public synchronized boolean saveIfVersionMatches(
                String id,
                long expectedVersion,
                long totalCents) {

            if (!current.id().equals(id)
                    || current.version() != expectedVersion) {
                return false;
            }

            savedTotal = totalCents;

            current = new OrderSnapshot(
                id,
                Math.addExact(current.version(), 1L),
                current.lines()
            );

            return true;
        }

        synchronized long savedTotal() {
            return savedTotal;
        }
    }

    static final class InMemoryAudit implements AuditPort {
        private final List<TotalDecision> events =
            new ArrayList<>();

        @Override
        public void record(TotalDecision decision) {
            events.add(decision);
        }

        List<TotalDecision> events() {
            return List.copyOf(events);
        }
    }

    public static void main(String[] args) {
        OrderSnapshot initial = new OrderSnapshot(
            "O-1",
            7L,
            List.of(
                new OrderLine(15_000L, 2),
                new OrderLine(10_000L, 1)
            )
        );

        InMemoryOrderPort orders =
            new InMemoryOrderPort(initial);
        InMemoryAudit audit = new InMemoryAudit();

        Outcome outcome = process("O-1", orders, audit);

        System.out.println(
            outcome instanceof Outcome.Committed
        );                                  // true
        System.out.println(orders.savedTotal()); // 40000
        System.out.println(audit.events().size()); // 1

        // Mô phỏng writer cũ còn giữ expectedVersion = 7.
        boolean staleWrite = orders.saveIfVersionMatches(
            "O-1", 7L, 123L
        );

        System.out.println(staleWrite);    // false
    }
}
```

### Phân tích các nhãn của chương trình

| Thành phần | Nhãn | Vì sao? |
| --- | --- | --- |
| `OrderLine`, `OrderSnapshot` | V | Record chứa primitive và List đã copy của record bất biến |
| `TotalDecision` | V | Dữ liệu dự định ghi, không tự thực hiện lệnh |
| `decideTotal` | P | Chỉ tính theo snapshot; biến tổng là cục bộ |
| `OrderPort.load` | R | Đọc trạng thái có thể thay đổi |
| `OrderPort.saveIfVersionMatches` | W | Ghi có điều kiện theo version |
| `AuditPort.record` | W | Phát side effect |
| `process` | C/R/W | Điều phối, có I/O qua port |
| `Outcome` | V | Mô tả kết quả thành công/not-found/conflict |

`InMemoryOrderPort` dùng `synchronized` để bảo vệ những lời gọi trong **instance giả lập**; nó không cung cấp tính bền vững, distributed transaction hay idempotency của DB. `InMemoryAudit` được demo dùng tuần tự, không phải một sink thread-safe.

### Lỗ hổng hiệu ứng có chủ đích trong demo

Nếu `audit.record` ném exception **sau khi** `saveIfVersionMatches` thành công, tổng tiền đã cập nhật và version đã tăng, nhưng `process` không trả `Outcome.Committed`. Người gọi có thể hiểu nhầm là toàn bộ use case thất bại.

Trong hệ thống cần bảo đảm audit, phải thay thiết kế này bằng **giao thức phù hợp**, chẳng hạn outbox lưu cùng transaction hoặc quy trình reconciliation có theo dõi. Chính khả năng chỉ ra lỗ hổng từ sơ đồ là **mục đích học tập** của bài.

## 24. Sequence diagram khớp với chương trình

```mermaid
sequenceDiagram
  participant U as Caller
  participant S as process (shell)
  participant P as OrderPort
  participant C as decideTotal (pure)
  participant A as AuditPort
  U->>S: process(orderId)
  S->>P: load(orderId)
  alt Not found
    P-->>S: Optional.empty
    S-->>U: Outcome.NotFound
  else Found
    P-->>S: OrderSnapshot
    S->>C: decideTotal(snapshot)
    C-->>S: TotalDecision
    S->>P: saveIfVersionMatches(id, version, total)
    alt Version conflict
      P-->>S: false
      S-->>U: Outcome.Conflict
    else Save success
      P-->>S: true
      S->>A: record(decision)
      A-->>S: recorded
      S-->>U: Outcome.Committed
    end
  end
```

Đây là sơ đồ của đường chạy **không phát sinh exception ở audit hoặc port**. Những nhánh exception/unknown outcome phải được thêm khi xây contract production. Không vẽ mũi tên `Committed` từ shell về caller để khẳng định transaction/audit nguyên tử nếu nó chưa được thiết kế như vậy.

### Lợi ích của đối chiếu code–diagram

Mỗi mũi tên có thể chỉ ra:

- Phương thức thực thi và hợp đồng.
- Payload chuyển qua ranh giới.
- Side effect tương ứng.
- Cơ chế lỗi/cancellation.
- Test kiểm chứng tương ứng.

Nếu sơ đồ mô tả một bước không tồn tại trong code, hoặc code có side effect chưa xuất hiện trên sơ đồ, bản đánh giá **chưa hoàn chỉnh**.

## 25. Kiểm thử thuần và kiểm thử biên hiệu ứng phải tách nhau

Trong chương trình trên, có hai cấp:

**Cấp P — Kiểm thử tính toán:** `decideTotal` phải trả cùng giá trị với cùng `OrderSnapshot`, không sửa đầu vào và phát hiện tràn số đúng hợp đồng.

**Cấp R/W — Kiểm thử điều phối:** `process` có gọi port đúng trình tự, không audit khi not-found/conflict, báo lỗi I/O ra sao và làm gì khi audit lỗi sau commit?

### JUnit 5: kiểm tra pure core

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class FlowBoundaryDemoTest {
    @Test
    void sameSnapshotProducesSameDecision() {
        var order = new FlowBoundaryDemo.OrderSnapshot(
            "O-1",
            7L,
            List.of(
                new FlowBoundaryDemo.OrderLine(150L, 2),
                new FlowBoundaryDemo.OrderLine(200L, 1)
            )
        );

        var before = List.copyOf(order.lines());

        var first = FlowBoundaryDemo.decideTotal(order);
        var again = FlowBoundaryDemo.decideTotal(order);

        assertEquals(first, again);
        assertEquals(500L, first.totalCents());
        assertEquals(before, order.lines());
    }

    @Test
    void rejectsArithmeticOverflow() {
        var order = new FlowBoundaryDemo.OrderSnapshot(
            "O-2",
            0L,
            List.of(
                new FlowBoundaryDemo.OrderLine(
                    Long.MAX_VALUE, 2
                )
            )
        );

        assertThrows(
            ArithmeticException.class,
            () -> FlowBoundaryDemo.decideTotal(order)
        );
    }
}
```

JUnit 5 là dependency ngoài Java SE. Các nested record/method trong ví dụ có mức truy cập package-private; test cần ở cùng package hoặc điều chỉnh API/visibility theo dự án.

### Test không phát audit khi conflict

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class FlowBoundaryShellTest {
    @Test
    void conflictDoesNotWriteSuccessAudit() {
        FlowBoundaryDemo.OrderPort fake =
            new FlowBoundaryDemo.OrderPort() {
                @Override
                public Optional<FlowBoundaryDemo.OrderSnapshot>
                        load(String id) {
                    return Optional.of(
                        new FlowBoundaryDemo.OrderSnapshot(
                            id, 3L,
                            List.of(new FlowBoundaryDemo.OrderLine(
                                100L, 1
                            ))
                        )
                    );
                }

                @Override
                public boolean saveIfVersionMatches(
                        String id, long expected, long total) {
                    return false;
                }
            };

        var audit = new FlowBoundaryDemo.InMemoryAudit();

        var outcome = FlowBoundaryDemo.process(
            "O-1", fake, audit
        );

        assertTrue(
            outcome instanceof FlowBoundaryDemo.Outcome.Conflict
        );
        assertTrue(audit.events().isEmpty());
    }
}
```

### Test lỗ hổng audit sau commit

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class FlowBoundaryAuditFailureTest {
    @Test
    void auditFailureDoesNotUndoEarlierSave() {
        var initial = new FlowBoundaryDemo.OrderSnapshot(
            "O-1", 0L,
            List.of(new FlowBoundaryDemo.OrderLine(
                200L, 2
            ))
        );

        var port = new FlowBoundaryDemo.InMemoryOrderPort(
            initial
        );

        FlowBoundaryDemo.AuditPort brokenAudit = decision -> {
            throw new IllegalStateException("Audit sink is down");
        };

        assertThrows(
            IllegalStateException.class,
            () -> FlowBoundaryDemo.process(
                "O-1", port, brokenAudit
            )
        );

        // Hiệu ứng ghi đã xảy ra trước exception audit.
        assertEquals(400L, port.savedTotal());
    }
}
```

Test cuối không “sửa” được kiến trúc; nó cung cấp **bằng chứng rằng boundary hiện có không nguyên tử**. Sử dụng nó để thảo luận outbox, transaction hoặc trạng thái audit-pending.

## 26. Đánh giá các luồng trạng thái đồng thời

Một snapshot bất biến có thể được tạo **không nhất quán** nếu nguồn vừa bị sửa. Ví dụ thread A cập nhật giá rồi số lượng, trong khi thread B đọc xen kẽ để dựng `OrderSnapshot`.

```text
Thread A: price <- 1000
Thread B: read price = 1000
Thread B: read quantity = 3   (giá trị cũ hoặc mới)
Thread A: quantity <- 4
```

Kết quả có thể là một bản ghi **bất biến nhưng không phản ánh trạng thái nguyên tử** của nguồn.

### Bản vẽ cần thể hiện

- **Nguồn**: có nhiều writer không?
- **Read boundary**: transaction isolation, shared lock hay snapshot API?
- **Validation**: được thực hiện trên phiên bản dữ liệu nào?
- **Write boundary**: CAS/version check nguyên tử ở đâu?
- **Failure branch**: khi version mismatch thì xử lý thế nào?

```mermaid
flowchart LR
  A["[R] Live mutable state"] --> B["[B] Consistent read"]
  B --> C["[V] Snapshot + Version"]
  C --> D["[P] Decision"]
  D --> E["[W] Atomic versioned write"]
  E --> F{"[C] Check"}
  F -->|Matched| G["Committed"]
  F -->|Mismatch| H["Conflict / reload"]
```

Một lock tự đặt trong mapper **không đủ** nếu writer của SDK/DB không dùng cùng lock. Cần xem nơi dữ liệu được sở hữu và bảo đảm tính nhất quán ở cấp thật.

## 27. Kiểm thử luồng theo các luật đại số

Khi pure core có phép `map`, `flatMap` hoặc `reduce`, không chỉ test một input–output. Hãy thử các **luật hợp thành** phù hợp.

### Luật của `map`

Với một functor hợp lệ và các hàm thuần thích hợp:

\[
map(id,fa)\equiv fa
\]

\[
map(g,map(f,fa))\equiv map(g\circ f,fa).
\]

Trong Java `List`, có thể thu thập hai Stream độc lập vào List và so sánh `equals`.

### Luật của phép gộp

Với phép toán `combine` của Semigroup:

\[
combine(combine(a,b),c)=combine(a,combine(b,c)).
\]

Với Monoid còn cần phần tử đơn vị `e` hai phía.

Đây là điều kiện thiết kế quan trọng cho các luồng chia nhỏ/ghép ở `reduce` hoặc Collector. Phép trừ không kết hợp; phép cộng `double` có sai số làm tròn và không kết hợp chính xác.

### Luật của `flatMap`

Với `Optional` và các hàm thuần trả Optional hợp lệ, có thể kiểm tra đơn vị trái, đơn vị phải và kết hợp của bind. Nhưng `Optional.map` có cách xử lý null đặc thù, vì vậy điều kiện các mapper không trả null phải được xác định khi kiểm thử luật composition tương ứng.

**Mối liên hệ với sơ đồ:** luật đại số giúp xem có thể **đổi cách nhóm hoặc hợp thành** các bước P mà vẫn giữ nghĩa không. Luật không cho phép đổi thứ tự bất kỳ của các bước có hiệu ứng R/W.

## 28. Truy tìm luồng không thuần bằng “effect trace”

Một cách đọc sơ đồ là ghi lại trace các tương tác:

```text
load(orderId)               [R]
mapper(entity -> snapshot)   [B; có thể cần R/consistency]
calculate(snapshot)          [P]
saveIfVersion(...)           [W]
audit(decision)              [W]
```

Giả sử đổi vị trí `audit` lên trước `save`. Giá trị tính toán có thể không đổi, nhưng **trace hiệu ứng đã khác** và audit có thể ghi sai sự kiện. Tính thuần của `calculate` không chứng minh hai trace tương đương.

### So sánh trace trước và sau refactor

| Tiêu chí | Trước | Sau |
| --- | --- | --- |
| Đọc ORM/SDK | Có thể ẩn trong mapper/getter | Được đặt tại adapter |
| Phép tính tiền | Trộn với entity và audit | `decideTotal(snapshot)` |
| Ghi tổng | Có thể dùng setter không rõ flush | Port ghi có điều kiện version |
| Audit | Có thể ghi trước DB | Nêu rõ sau save/outbox policy |
| Lỗi tràn số | Im lặng tràn hoặc sai tổng | `Math.*Exact` báo lỗi |
| Test nghiệp vụ | Cần ORM/DB hoặc nhiều mock | Tạo `OrderSnapshot` trực tiếp |
| Test consistency | Khó xác định nơi chịu trách nhiệm | Tập trung tại adapter/transaction |

“Sau” không nhất thiết có ít bước hơn. Nó tốt hơn **nếu các ranh giới và failure modes trở nên rõ, kiểm chứng được**, chứ không chỉ vì dùng nhiều class hơn.

## 29. Ranh giới bảo mật và dữ liệu nhạy cảm

Sơ đồ effect nên ghi **loại dữ liệu đi qua cạnh**, không nhất thiết ghi nội dung thật.

Ví dụ:

```text
[External API] --raw customer PII--> [Adapter]
[Adapter] --validated minimal value--> [Pure core]
[Pure core] --decision without secrets--> [Persistence command]
[Shell] --audit with redacted fields--> [Audit sink]
```

Một số quy tắc thiết kế:

- Không đưa token/session/SDK client vào `OrderSnapshot` chỉ vì muốn “truyền hết context”.
- Hạn chế log toàn bộ object nếu chứa PII.
- Xác thực input ngoài trước khi đưa vào phép tính thuần.
- Quyền thực thi lệnh ghi phải được kiểm tra ở tầng có đủ user/request context.
- Snapshot bất biến không đồng nghĩa dữ liệu **được phép công bố**.
- Việc cache snapshot vẫn cần TTL, invalidation và quyền truy cập phù hợp.

Ranh giới thuần là ranh giới **tính toán**, không thay thế hoàn toàn ranh giới **tin cậy, phân quyền và bảo mật**.

## 30. Chi phí của ranh giới: đừng tối ưu mù quáng

Việc đưa dữ liệu từ bean mutable sang snapshot có thể tăng allocation, đặc biệt với tập dữ liệu lớn:

| Lựa chọn | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| Truyền entity trực tiếp vào core | Ít chuyển đổi ban đầu | Lazy I/O, aliasing, coupling |
| Sao chép toàn bộ graph | Tách biệt state dễ hiểu | Copy tốn RAM, N+1, graph vòng |
| Snapshot đúng field cần tính | Giảm coupling và dữ liệu thừa | Cần mapper/validation |
| Xử lý theo chunk ở boundary | Hạn chế peak memory | Cần quản lý resource/điều phối |
| Dùng immutable persistent structures | Có thể chia sẻ cấu trúc tốt | Dependency và overhead |
| Đưa query/filter/sort vào DB | Có thể tận dụng index và phân trang | Semantics DB phải khớp business rules |

Đánh giá bằng:

- **Tính đúng:** dữ liệu có nhất quán, version ghi có atomic không?
- **Độ phức tạp:** có thêm abstraction nhưng giảm state ẩn?
- **Khả năng kiểm thử:** có thể test pure core không cần I/O?
- **Latency:** có thêm query/chuyến mạng nào?
- **Throughput và allocation:** có copy lớn hoặc collector giữ nhiều object?
- **Vận hành:** lỗi audit/retry có đường khắc phục rõ?

Đừng cố biến cả hệ thống thành một sơ đồ `P → P → P` nếu thực tế phải đọc/ghi state. Sự trung thực về hiệu ứng là giá trị thiết kế.

## 31. Cách dùng sơ đồ trong buổi review thiết kế

Một buổi review hữu ích có thể đi theo trình tự:

1. **Kể một luồng nghiệp vụ** với đầu vào và đầu ra cụ thể.
2. **Vẽ data flow hiện tại**, không che các lời gọi có I/O.
3. **Gán nhãn V/P/R/W/B/C** cho từng nút.
4. **Ghi nguồn trạng thái**: DB, cache, clock, SDK, biến global, session.
5. **Vẽ ownership/alias** của bean, collection, resource.
6. **Chọn đoạn nghi vấn** và mở source getter/callback (đừng đoán).
7. **Vẽ sequence diagram** cho transaction, audit, retry và bất đồng bộ.
8. **Thêm nhánh lỗi** not-found, invalid, conflict, timeout, unknown.
9. **Đề xuất ranh giới mới** và nêu công việc adapter cần thực hiện.
10. **Nối mỗi giả định với một kiểm thử hoặc bằng chứng hạ tầng**.
11. **So sánh trade-off** về hiệu năng, bảo trì và consistency.
12. **Ghi lại điều chưa chứng minh** và giao người chịu trách nhiệm xác minh.

Sơ đồ chỉ là **một mô hình**. Nó phải được cập nhật khi implementation hoặc hợp đồng bên ngoài thay đổi; không xem một bản vẽ đẹp là bằng chứng implementation luôn đúng.

## 32. Checklist kiểm tra mỗi ranh giới

### Bên dữ liệu đầu vào

- [ ] Đã xác định nguồn là value, mutable bean, ORM proxy, SDK hay file stream?
- [ ] Ai sở hữu nguồn, ai có quyền sửa và những thread nào có thể truy cập?
- [ ] Mapping có tạo snapshot sâu đủ đến những phần tử mutable quan trọng?
- [ ] Có transaction, lock dùng chung hoặc API nhất quán khi đọc không?
- [ ] Input không hợp lệ, thiếu dữ liệu hoặc null đi theo nhánh nào?

### Bên pure core

- [ ] Hàm chỉ dùng giá trị được cung cấp, không đọc clock/DB/random/global state?
- [ ] Hàm không sửa đầu vào hoặc cập nhật shared state?
- [ ] Cách dùng `map`/`flatMap`/`reduce` tuân luật liên quan?
- [ ] Có kiểm soát overflow, precision, null, thời gian và domain invariant?
- [ ] Có thể kiểm thử với value object mà không cần mock hạ tầng?

### Bên điều phối/hiệu ứng

- [ ] Ghi có điều kiện nguyên tử tại nơi lưu trữ thật?
- [ ] Đã phân biệt not-found/conflict/timeout/unknown outcome?
- [ ] Retry có idempotency và điều kiện dừng?
- [ ] Audit/event có thứ tự và giao thức nhất quán phù hợp?
- [ ] Resource được đóng và cancellation được xử lý?
- [ ] Callback async có thread và lifecycle rõ?
- [ ] Cạnh chứa secret/PII có được tối thiểu hóa và bảo vệ?
- [ ] Test đã quan sát cả state cuối và failure path?

## 33. Những ngộ nhận thường gặp khi vẽ luồng hàm

| Ngộ nhận | Vì sao nguy hiểm | Hướng sửa |
| --- | --- | --- |
| “Tên `map` nghĩa là thuần” | Callback có thể I/O | Mở implementation callback |
| “Getter chỉ là đọc RAM” | ORM lazy load/SDK network | Đánh dấu R và hợp đồng nguồn |
| “Record bảo đảm snapshot nhất quán” | Nguồn có thể race khi đọc | Transaction/ownership |
| “`List.copyOf` sao chép sâu bean” | Alias của phần tử mutable còn đó | Chuyển từng bean thành value |
| “Phép tính thuần nên cả service thuần” | Shell vẫn load/save/audit | Nhãn riêng P và R/W |
| “Version check bằng Java if là atomic” | Race giữa đọc và ghi | Conditional write tại DB |
| “Gửi audit sau save là atomic” | Audit có thể fail sau commit | Outbox/reconciliation |
| “Retry lệnh immutable không gửi trùng” | Retry có thể nhân đôi hiệu ứng | Idempotency key/giao thức |
| “Không lỗi khi test happy path là đủ” | Conflict và unknown outcome chưa được thử | Sequence/failure testing |
| “Parallel Stream tự giữ thứ tự” | Lịch chạy và callback side effect | Hợp đồng order/collector |
| “Đổi nhóm các tác dụng phụ như hàm thuần” | Thay đổi trace I/O | Chỉ áp luật đại số cho P |
| “Snapshot luôn là dữ liệu mới nhất” | Nguồn có thể đổi ngay sau chụp | Version/validation tại ghi |
| “Mọi exception đều là không tìm thấy” | Mất nguyên nhân lỗi | Nhánh lỗi riêng |
| “Chia flow thành nhiều box là thiết kế tốt” | Không nói ownership/atomicity | Gắn hợp đồng mỗi cạnh |
| “Dùng nhiều design pattern là đủ” | Pattern không tạo purity/transaction | Đo tính đúng và trách nhiệm |
| “Sơ đồ đã ghi nguyên tử nghĩa là thật” | Code/DB có thể chưa hỗ trợ | Test tích hợp và xác minh |
| “Cứ copy tất cả là nhanh/an toàn” | N+1 query và allocation | Snapshot đúng phạm vi |
| “Một sơ đồ thay mọi loại kiểm thử” | Không kiểm tra runtime thực | Test core, adapter, integration |

## 34. Bài tập phân tích và vẽ luồng

### Bài 1 — Phân loại hàm

Phân loại các lời gọi dưới đây theo `P`, `R`, `W` hoặc kết hợp:

```java
Math.abs(-10);
Instant.now();
repository.load("O-1");
logger.info("saved");
discount(snapshot, 10);
```

**Yêu cầu:** giải thích vì sao tên API hoặc có return value không quyết định tính thuần.

### Bài 2 — Chuyển getter ORM thành ranh giới

Vẽ luồng hiện tại:

```text
OrderEntity.getLines -> mapToLong -> sum
```

Thêm các bước để phần tính toán không phụ thuộc một live ORM entity.

### Bài 3 — Dữ liệu mutable

Giả sử `OrderSnapshot` giữ `List<MutableLine>` rồi gọi `List.copyOf`. Có thể coi toàn bộ graph bất biến không? Hãy sửa sơ đồ ownership.

### Bài 4 — Nguồn đổi đồng thời

Thread A sửa giá/số lượng, thread B tạo snapshot. Sơ đồ cần thêm nút gì để thể hiện tính nhất quán?

### Bài 5 — Version mismatch

Vẽ hai nhánh sau `saveIfVersionMatches`: success và conflict. Conflict có được phát audit “đã lưu thành công” không?

### Bài 6 — Audit sau commit

Sơ đồ nào giúp giải thích DB đã commit nhưng audit chưa được gửi? Nêu một cách thiết kế lại khi cần audit đáng tin.

### Bài 7 — Không tìm thấy hay mất mạng

`load` trả `Optional.empty()` khi không tìm thấy, nhưng ném exception khi timeout. Vẽ hai nhánh này và giải thích vì sao không nhập chúng thành một.

### Bài 8 — Đồng hồ trong pure core

Một hàm `isExpired(deadline)` gọi `Instant.now`. Hãy vẽ lại để `isExpired` thành pure function theo giá trị.

### Bài 9 — Count và side effect

Vì sao không được vẽ “`map` gọi callback đúng N lần” chỉ vì phía sau có `count`?

### Bài 10 — Parallel reduction

Vẽ hai partition, một combiner và giá trị cuối. Phép gộp phải thỏa những luật nào để có kết quả tương đương?

### Bài 11 — Bất đồng bộ

Một callback `thenApply` gọi audit service. Cần bổ sung các nhãn về thread, lỗi và cancellation nào?

### Bài 12 — Tài nguyên

`Files.lines(path)` xuất hiện trong `flatMap`. Ai chịu trách nhiệm đóng tài nguyên? Hãy đánh dấu điểm mở/đóng trong sơ đồ.

### Bài 13 — Security boundary

Dữ liệu từ SDK chứa token và PII. Sơ đồ chuyển vào pure core có cần giữ tất cả field không?

### Bài 14 — Mức độ hoàn thiện

Một flowchart có các box Load → Compute → Save nhưng không ghi version, error hoặc ownership. Nó đã đủ để ký duyệt thiết kế concurrency chưa?

### Bài 15 — So sánh trước và sau

Chọn một service thực tế. Viết một bảng có bốn cột `Step`, `Effect`, `Owner`, `Verification` rồi vẽ ranh giới thuần theo yêu cầu.

## 35. Hướng dẫn giải bài tập

**Bài 1.** `Math.abs(-10)` là P trên giá trị int; `Instant.now()` là R (clock); `repository.load` là R; `logger.info` là W; `discount(snapshot,10)` có thể là P **nếu implementation chỉ dùng snapshot ổn định và không có hiệu ứng**. Chỉ tên `discount` chưa đủ chứng minh.

**Bài 2.** Thêm `[R] repository.load/projection` → `[B] mapper trong transaction phù hợp` → `[V] OrderSnapshot` → `[P] calculateTotal`. Lõi không nhận entity/proxy.

**Bài 3.** `List.copyOf` không sao chép sâu `MutableLine`. Cần `[B] map từng MutableLine thành LineValue bất biến` trước khi dựng List snapshot.

**Bài 4.** Vẽ `[B] consistent read` với contract transaction/shared lock/atomic snapshot API, và kèm version nếu dùng optimistic concurrency. Không chỉ bọc `new OrderSnapshot(...)` là đủ.

**Bài 5.** Success mới chuyển sang audit thành công theo hợp đồng. Conflict trả nhánh Conflict hoặc reload+tính lại nếu policy cho phép; không phát audit commit success.

**Bài 6.** Sequence diagram làm rõ thứ tự và điểm thất bại. Khi audit phải đáng tin, cân nhắc outbox trong transaction và worker delivery có idempotency, hoặc một cơ chế nhất quán khác được hạ tầng bảo đảm.

**Bài 7.** `Optional.empty` là NotFound theo hợp đồng, timeout là infrastructure failure. Tách để caller có xử lý khác nhau; không nuốt exception thành empty.

**Bài 8.** `[R] Clock.instant()` → `[V] now`, rồi `[P] isExpired(deadline,now)`. Tiêm `Clock` là cải thiện dependency, nhưng đọc clock vẫn nằm ở R.

**Bài 9.** Stream intermediate operations lười; `count` có thể tối ưu bỏ qua mapper khi đếm được kích thước từ nguồn. Nếu callback có side effect, số lần chạy không phải hợp đồng của `count`.

**Bài 10.** Các worker dùng accumulator cục bộ; phép gộp cần tính kết hợp và identity đúng theo dạng reduce/collector đang dùng. Với `double` có sai số nên không suy tính kết hợp bit-for-bit; muốn tái lập cần chính sách riêng.

**Bài 11.** Thêm thời điểm đăng ký/chạy callback, executor/thread, exception completion, cancellation/timeout và xử lý audit đã thực hiện khi có retry. Callback bất đồng bộ có hiệu ứng vẫn thuộc shell.

**Bài 12.** Boundary sở hữu resource phải dùng `try-with-resources`/close phù hợp. Không đưa stream tài nguyên ra ngoài mà quên lifecycle; với `flatMap`, còn phải xem việc đóng stream con và stream ngoài theo contract API.

**Bài 13.** Không. Snapshot chỉ mang field nghiệp vụ cần thiết và được quyền xử lý; token/session phải ở adapter có bảo vệ, audit/log phải redacted theo chính sách.

**Bài 14.** Chưa. Thiếu snapshot consistency, optimistic write, conflict/unknown outcome và ownership; cần xác minh hợp đồng repository/DB và kiểm thử concurrency.

**Bài 15.** Một đáp án tốt chỉ rõ từng step thuộc P/R/W/B/C, mỗi state owner, transaction boundary, exception/retry policy và test hoặc bằng chứng hạ tầng. Không cần một hình đẹp, cần **mô hình có thể kiểm chứng**.

## 36. Mẫu bảng bàn giao thiết kế

Khi đánh giá một luồng mới, có thể điền bảng:

| Step | Input → Output | Nhãn | Owner | Hợp đồng quan trọng | Xác minh |
| --- | --- | --- | --- | --- | --- |
| Load | ID → Entity/DTO | R | Repository | NotFound ≠ Timeout | Integration test |
| Snapshot | Entity → immutable value | B | Adapter | Consistent read, validate | Mutation/concurrency test |
| Decide | Snapshot → Decision | P | Domain | Same input → same value | Unit/property test |
| Save | Decision → result | W | Repository | Atomic version check | DB integration test |
| Audit | Committed decision → event | W | Event/Outbox | Consistency/idempotency | Failure/retry test |
| Respond | Outcome → HTTP response | C | Controller | Status/error mapping | API test |

**Đánh giá thiết kế hoàn thành khi mỗi hàng có người chịu trách nhiệm và bằng chứng**, không phải khi tất cả các ô đều được gắn nhãn “pure”.

## 37. Tổng kết

**Vẽ luồng biến đổi cùng ranh giới trạng thái và tác dụng phụ** là cách chuyển tư duy lập trình hàm thành một công cụ đánh giá kiến trúc thực tế. Sơ đồ data flow cho biết dữ liệu đi từ đâu đến đâu; ownership map cho biết ai có quyền sửa; sequence diagram cho biết tác dụng phụ diễn ra khi nào; state diagram cho biết điều kiện chuyển trạng thái. Bảng effect inventory kết nối những hình vẽ ấy với hợp đồng có thể kiểm thử.

Hãy đánh dấu rõ **V (value), P (pure transformation), R (read external state), W (write effect), B (boundary), C (control)**. Đưa live DTO/ORM bean vào adapter để chuyển thành snapshot đủ bất biến và nhất quán, đặt tính toán miền trong pure core, rồi điều phối ghi, audit, retry và cancellation tại imperative shell. Một mapper/record không tự bảo đảm consistency; một port không tự tạo transaction; một command bất biến không tự chống retry trùng; một pipeline lazy không tự cam kết callback chạy bao nhiêu lần.

Các luật Functor/Monad, associativity của reduce/collector và tính thuần giúp suy luận về **những bước P**. Chúng không thể áp dụng tùy tiện lên trace I/O **R/W**. Đánh đổi về hiệu năng, chi phí copy, concurrency, bảo mật, cache và tài nguyên vẫn cần được đo hoặc xác minh độc lập.

**Nguyên tắc cốt lõi:** một sơ đồ tốt phải cho người review biết **giá trị nào được biến đổi, state nào có thể thay đổi, hiệu ứng nào xảy ra, ai sở hữu từng ranh giới, và điều gì sẽ diễn ra khi một bước thất bại**. Khi trả lời được năm câu hỏi ấy và gắn chúng với code/test, sơ đồ trở thành bằng chứng thiết kế hữu ích chứ không chỉ là hình trang trí.


