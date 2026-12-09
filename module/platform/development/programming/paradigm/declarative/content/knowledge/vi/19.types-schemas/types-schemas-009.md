# Biểu diễn khả năng của bộ thực thi trong hợp đồng ngôn ngữ

Một chương trình khai báo mô tả kết quả, quy tắc hoặc trạng thái mong muốn. Bộ thực thi (*executor*) tiếp nhận mô tả đó, kiểm tra, lập kế hoạch và tạo ra kết quả. Nhưng không phải executor nào cũng hỗ trợ cùng một tập tính năng, kiểu dữ liệu, toán tử, mô hình thực thi hoặc bảo đảm về tác dụng phụ.

Ví dụ, hai SQL engine có thể cùng chấp nhận `SELECT` và `JOIN` nhưng khác nhau ở window function, kiểu JSON, cách so sánh `NULL`, collation, transaction isolation hoặc cú pháp cập nhật dữ liệu. Hai engine cho một DSL có thể cùng hiểu một biểu thức nhưng một engine hỗ trợ streaming, engine kia chỉ xử lý batch. Nếu chương trình chỉ khai báo yêu cầu mà không mô tả khả năng cần có, nó có thể chạy được ở môi trường này nhưng thất bại hoặc cho ngữ nghĩa khác ở môi trường khác.

**Hợp đồng ngôn ngữ** cần biểu diễn rõ khả năng mà executor cung cấp và những yêu cầu mà chương trình cần. Hợp đồng giúp xác định một chương trình có thể được thực thi an toàn ở đâu, cần tính năng nào, giới hạn nào áp dụng và khi không tương thích thì phải báo lỗi hay chuyển đổi theo quy tắc nào.

## 1. Executor capability là gì?

Executor là thành phần thực hiện một mô tả khai báo. Tùy hệ sinh thái, nó có thể là:

- Database engine thực thi SQL.
- Stream runtime thực thi pipeline Java Stream hoặc một API xử lý dữ liệu.
- Logic engine giải các fact và rule.
- Constraint solver tìm nghiệm thỏa tập ràng buộc.
- DSL runtime diễn giải hoặc biên dịch biểu thức miền nghiệp vụ.
- Reconciler áp dụng cấu hình desired state lên tài nguyên thật.

**Executor capability** là khả năng có thể quan sát và dựa vào từ phía chương trình: tập tính năng được hỗ trợ, kiểu dữ liệu có thể xử lý, ngữ nghĩa được bảo đảm, mô hình thực thi, hiệu ứng được phép và giới hạn áp dụng.

Ví dụ:

| Executor | Capability có thể công bố |
|---|---|
| SQL engine | Hỗ trợ recursive CTE, window function, JSON path, transaction isolation cụ thể |
| Stream runtime | Hỗ trợ sequential/parallel execution, ordered stream, short-circuit operation |
| Logic engine | Hỗ trợ recursion, negation, stratification hoặc một lớp rule nhất định |
| Constraint solver | Hỗ trợ integer/real constraints, optimization objective, giới hạn kích thước bài toán |
| Desired-state controller | Hỗ trợ loại resource, patch strategy, reconciliation, status condition |
| DSL runtime | Hỗ trợ operator, function, effect và phiên bản grammar cụ thể |

Capability không đơn thuần là thông tin nội bộ về cách engine được viết. Nó phải mô tả điều mà người viết chương trình có thể dựa vào khi thiết kế, kiểm tra và triển khai chương trình.

## 2. Hợp đồng ngôn ngữ gồm nhiều lớp

Một hợp đồng không nên chỉ liệt kê cú pháp được parser chấp nhận. Một chương trình có thể parse thành công nhưng vẫn không chạy được vì kiểu dữ liệu, toán tử hoặc ngữ nghĩa yêu cầu không được executor hỗ trợ.

Có thể chia hợp đồng thành các lớp:

1. **Syntax/grammar:** cấu trúc biểu thức và câu lệnh nào hợp lệ.
2. **Type contract:** kiểu dữ liệu, miền giá trị, phép chuyển đổi và quy tắc tương thích.
3. **Operator/function contract:** toán tử, hàm dựng sẵn, aggregate, predicate và extension nào tồn tại.
4. **Semantic contract:** quy tắc đánh giá, thứ tự, `NULL`, lỗi, overflow, thời gian và tính xác định.
5. **Execution contract:** batch/stream, sequential/parallel, distributed, cancellation, ordering và backpressure.
6. **Effect contract:** đọc, ghi, transaction, network, file, retry và tác dụng phụ được phép.
7. **Resource contract:** giới hạn kích thước, độ sâu, bộ nhớ, số tham số, thời gian hoặc concurrency.
8. **Compatibility contract:** phiên bản ngôn ngữ, phiên bản capability và quy tắc tương thích.

Các lớp này bổ sung cho nhau. JSON Schema có thể xác minh cấu trúc của một descriptor hoặc cấu hình, nhưng không tự chứng minh executor thật sự hỗ trợ một hàm hay thực hiện đúng semantics đã công bố.

## 3. Phân biệt syntax support với semantic support

Parser có thể nhận diện một biểu thức mà executor chưa thể thực hiện. Ví dụ một DSL parser chấp nhận:

```text
orders
  |> groupBy(customerId)
  |> window(orderBy = createdAt, preceding = 7d)
  |> sum(total)
```

Nhưng executor có thể không hỗ trợ window theo khoảng thời gian hoặc không hỗ trợ phép tổng hợp trên kiểu tiền tệ. Khi đó:

- Syntax support: biểu thức có cấu trúc hợp lệ.
- Type support: các giá trị và toán tử có kiểu tương thích.
- Capability support: executor có thực hiện được window và aggregate theo yêu cầu không.
- Semantic support: executor có áp dụng đúng quy tắc khoảng thời gian, timezone, biên cửa sổ và xử lý giá trị thiếu không.

Một hợp đồng đáng tin phải xác minh cả bốn lớp trước khi chấp nhận chương trình chạy. Việc parse thành công chỉ là bước đầu.

## 4. Các nhóm capability nên được mô hình hóa

### 4.1. Capability cú pháp và cấu trúc

Nhóm này mô tả những cấu trúc ngôn ngữ executor hiểu:

- Projection, filtering, join, grouping và ordering.
- Nested expression, lambda, recursion hoặc subquery.
- Pattern matching, rule declaration hoặc constraint block.
- Schema reference, import và module composition.
- Phiên bản cú pháp hoặc dialect.

Không nên dùng một cờ chung như `supportsAdvancedQuery = true`. Hãy chia thành capability có tên ổn định, ví dụ `query.join.left`, `query.window.basic` hoặc `logic.recursion.linear`, để chương trình chỉ yêu cầu những tính năng thực sự cần.

### 4.2. Capability kiểu dữ liệu

Executor có thể hỗ trợ một kiểu nhưng chỉ với miền hoặc độ chính xác nhất định:

- Integer 32-bit hoặc 64-bit.
- Decimal với precision/scale tối đa.
- Timestamp có hoặc không có timezone.
- JSON object, array và path operation.
- Binary, UUID, enum, range hoặc geometry.
- Collection có thứ tự hoặc không có thứ tự.

Capability kiểu nên mô tả miền và semantics, không chỉ tên kiểu. Ví dụ `decimal` có thể được hỗ trợ nhưng giới hạn precision 18; chương trình yêu cầu precision 30 không thể coi là tương thích.

### 4.3. Capability toán tử và hàm

Một engine có thể hỗ trợ `SUM` nhưng không hỗ trợ aggregate tùy chỉnh; hỗ trợ `JOIN` nhưng không hỗ trợ lateral join; hỗ trợ phép so sánh số nhưng không hỗ trợ collation theo locale.

Hãy mô tả hàm theo tên định danh, chữ ký kiểu và ngữ nghĩa:

```text
function: money.add
inputs: [Money(currency), Money(currency)]
output: Money(currency)
semantics:
  currencies_must_match: true
  rounding: none
```

Chữ ký và semantics quan trọng hơn việc chỉ nói “có hàm add”. Hai implementation có thể cùng tên hàm nhưng khác quy tắc làm tròn hoặc xử lý overflow.

### 4.4. Capability mô hình thực thi

Executor có thể cung cấp:

- Batch processing.
- Streaming và bounded buffering.
- Sequential hoặc parallel execution.
- Distributed execution.
- Incremental recomputation.
- Cancellation và timeout.
- Backpressure.
- Deterministic ordering hoặc chỉ bảo đảm thứ tự một phần.

Các capability này ảnh hưởng đến cách chương trình được viết và giới hạn tác dụng phụ. Ví dụ pipeline có side effect không nên được giả định chạy đúng một lần hoặc theo thứ tự encounter khi executor được phép parallelize.

### 4.5. Capability về effects và transaction

Một executor có thể chỉ đọc dữ liệu, hoặc có thể ghi, gọi mạng, phát event và quản lý transaction. Hợp đồng cần mô tả:

- Những effect nào được phép.
- Có transaction hay không.
- Phạm vi transaction và isolation được hỗ trợ.
- Có rollback hay compensation không.
- Operation có idempotent không.
- Có retry tự động không và điều kiện retry là gì.
- Có bảo đảm atomicity qua nhiều resource không.

Không nên suy ra rằng executor hỗ trợ transaction chỉ vì nó hỗ trợ ghi dữ liệu. Ghi một database và gọi một API bên ngoài có thể thuộc hai phạm vi nhất quán khác nhau.

### 4.6. Giới hạn tài nguyên và quy mô

Capability cũng có thể có tham số giới hạn:

- Số lượng bind parameter tối đa.
- Độ sâu expression hoặc recursion.
- Kích thước batch.
- Số partition hoặc worker tối đa.
- Precision/scale tối đa.
- Thời gian thực thi hoặc giới hạn bộ nhớ.
- Kích thước payload hoặc schema.

Phân biệt giới hạn cố định của engine với quota động của một lần chạy. `maxParameters = 65535` có thể là giới hạn kỹ thuật; `availableWorkers = 4` có thể thay đổi theo thời điểm hoặc tenant.

## 5. Biểu diễn capability bằng descriptor có cấu trúc

Một capability descriptor có thể dùng YAML hoặc JSON để công bố hồ sơ của executor. Ví dụ dưới đây là schema minh họa cho một DSL truy vấn, không phải chuẩn bắt buộc của một framework cụ thể:

```yaml
language:
  id: report-query
  contract-version: 2

executor:
  id: analytics-engine
  version: 5.4.1

capabilities:
  features:
    - query.projection
    - query.filter
    - query.join.inner
    - query.join.left
    - query.window.basic
    - aggregate.sum
    - aggregate.count

  types:
    decimal:
      max-precision: 38
      max-scale: 18
    timestamp:
      timezone-aware: true
    json:
      path-query: true

  execution:
    modes: [batch, streaming]
    parallel: true
    cancellation: true

  effects:
    allowed: [read]
    transaction: false

  limits:
    max-parameters: 10000
    max-expression-depth: 64
```

Descriptor này cho biết engine hỗ trợ những feature nào, giới hạn của kiểu, execution mode, effect và resource. Một chương trình có thể so sánh yêu cầu của mình với descriptor trước khi gửi đến executor.

### 5.1. Feature ID cần ổn định

Tên capability nên có namespace và ý nghĩa rõ:

- `query.join.left` thay vì `advancedJoin`.
- `type.decimal.precision-38` hoặc tham số `maxPrecision: 38`.
- `execution.streaming` thay vì `fastMode`.
- `effect.database.write` thay vì `fullAccess`.

Không gắn capability với tên class nội bộ hoặc tên implementation có thể thay đổi. ID phải phản ánh hợp đồng quan sát được và có quy tắc versioning.

### 5.2. Boolean hay capability có tham số?

Boolean phù hợp với feature đơn giản: có hỗ trợ cancellation hay không. Nhưng nhiều khả năng có mức độ hoặc cấu hình:

```yaml
decimal:
  supported: true
  max-precision: 38
  max-scale: 18

window:
  supported: true
  frame-types: [rows, range]
  max-partition-keys: 8
```

Nếu chỉ ghi `window: true`, chương trình không biết engine hỗ trợ loại frame nào hoặc có giới hạn gì. Descriptor nên đủ cụ thể để quyết định tương thích.

## 6. Tách capability của engine khỏi cấu hình của một lần chạy

Không phải mọi giá trị runtime đều là capability. Hãy phân biệt:

| Loại thông tin | Ví dụ | Tính chất |
|---|---|---|
| Capability | Engine hỗ trợ streaming | Tương đối ổn định theo phiên bản/implementation |
| Limit | Tối đa 10.000 parameters | Giới hạn hợp đồng của engine hoặc deployment |
| Runtime configuration | Parallelism được đặt là 4 | Có thể thay đổi theo cấu hình |
| Runtime availability | Hiện còn 2 worker rảnh | Thay đổi liên tục |
| Execution result | Query bị timeout | Kết quả của một lần chạy |

Một executor có capability parallel execution nhưng deployment có thể đặt parallelism bằng 1. Ngược lại, cấu hình `parallelism = 8` không có nghĩa engine hỗ trợ parallel execution đúng ngữ nghĩa cho mọi operator.

Descriptor có thể công bố cả capability lẫn effective configuration, nhưng phải gắn nhãn khác nhau để caller không coi trạng thái tạm thời là bảo đảm lâu dài.

## 7. Type capability và quy tắc chuyển đổi

Kiểu dữ liệu là một phần quan trọng của hợp đồng vì executor có thể chuyển đổi, làm tròn hoặc từ chối giá trị theo quy tắc khác nhau.

Ví dụ hai engine cùng nhận `DECIMAL` nhưng khác giới hạn precision:

```text
Program requires:
  decimal precision >= 28
  scale >= 4

Executor A:
  max precision = 38
  max scale = 18
  compatible = yes

Executor B:
  max precision = 18
  max scale = 6
  compatible = no
```

Ngoài miền giá trị, hợp đồng cần làm rõ:

- Overflow gây lỗi, saturate hay wrap-around?
- Chuyển decimal sang integer có truncate hay round?
- Timestamp lưu UTC hay giữ offset?
- So sánh string theo binary collation hay locale?
- `NULL` có tuân theo three-valued logic không?
- JSON number có giữ precision hay chuyển sang floating point?
- Collection có giữ thứ tự không?

Nếu các quy tắc này khác nhau, chương trình có thể cho kết quả khác dù cả hai executor đều tuyên bố hỗ trợ cùng tên kiểu. Capability contract cần công bố semantics có ảnh hưởng đến kết quả.

## 8. Capability của operator và function signature

Một DSL có thể cho phép người dùng gọi hàm dựng sẵn hoặc extension. Hợp đồng cần xác định hàm theo tên, kiểu input/output, nullability và semantics.

Ví dụ:

```yaml
functions:
  - id: aggregate.sum
    signatures:
      - inputs: [Integer]
        output: Integer
      - inputs: [Decimal]
        output: Decimal
    semantics:
      null-inputs: ignored
      empty-input: null

  - id: string.normalize
    signatures:
      - inputs: [String, Locale]
        output: String
    semantics:
      unicode-normalization: NFC
```

`SUM` có thể có overload cho integer và decimal, nhưng kết quả của tổng rỗng, xử lý null và overflow phải được định nghĩa. Hàm normalize chuỗi cần nêu rõ Unicode normalization form và locale behavior nếu kết quả được dùng làm key hoặc so sánh.

### 8.1. Overload resolution

Nếu một lời gọi có thể khớp nhiều chữ ký, hợp đồng cần quy tắc chọn overload: exact match, widening conversion, numeric promotion hoặc từ chối khi mơ hồ. Không nên để engine tự chọn một overload không được đặc tả vì điều đó làm giảm tính portable.

### 8.2. User-defined function

Một executor có thể cho phép đăng ký function do người dùng định nghĩa. Khi đó cần mô tả:

- Function ID và version.
- Chữ ký kiểu.
- Tính thuần hoặc effect.
- Determinism.
- Khả năng vectorize/parallelize nếu có liên quan.
- Runtime artifact hoặc module cần cài đặt.

Hai engine chỉ tương thích nếu có implementation tương đương cho function mà chương trình yêu cầu, không chỉ vì cả hai chấp nhận cùng tên.

## 9. Execution capability và bảo đảm về thứ tự

Executor có thể thực thi cùng biểu thức theo cách khác nhau:

- Tuần tự hoặc song song.
- Eager hoặc lazy.
- Batch hoặc streaming.
- Local hoặc distributed.
- Materialize toàn bộ kết quả hoặc phát từng phần.

Các chế độ này ảnh hưởng thứ tự, thời điểm đánh giá, khả năng hủy và tác dụng phụ.

### 9.1. Ordering guarantee

Một pipeline có thể bảo đảm giữ encounter order hoặc chỉ trả về tập kết quả không có thứ tự. Nếu chương trình yêu cầu kết quả theo thời gian tạo, capability cần nói rõ engine có hỗ trợ ordering và phép sort tương ứng không.

Đừng coi thứ tự quan sát được trong một lần chạy là bảo đảm nếu contract không công bố nó. Parallel execution có thể làm thứ tự hoàn thành khác thứ tự đầu vào.

### 9.2. Streaming và backpressure

Một executor hỗ trợ streaming có thể phát kết quả trước khi đọc hết input. Nhưng capability streaming cần đi kèm các điều kiện như bounded buffering, backpressure, ordering và cancellation. Chỉ ghi `streaming: true` chưa đủ nếu runtime có thể buffer toàn bộ dữ liệu trong bộ nhớ.

### 9.3. Parallel execution và side effect

Nếu operator được parallelize, các action có side effect có thể chạy đồng thời hoặc theo thứ tự không xác định. Contract cần xác định effect nào được phép trong parallel pipeline, hoặc từ chối chương trình có effect không an toàn.

## 10. Effect capability: đọc, ghi và tác dụng phụ

Một language contract có thể mô tả effect mà chương trình yêu cầu:

```yaml
program:
  effects:
    requires:
      - database.read
      - database.write
      - event.publish
```

Executor có thể công bố:

```yaml
executor:
  effects:
    supports:
      - database.read
      - database.write
    guarantees:
      database.write:
        transaction: local
        rollback: true
      event.publish:
        transactionally-atomic-with-database: false
```

Trong ví dụ này, executor không đáp ứng `event.publish` nên chương trình không tương thích. Nếu engine có thể ghi database nhưng không thể publish event, không nên tự động coi hai effect tương đương.

### 10.1. Read-only là một capability có ý nghĩa bảo mật

Một executor có thể chạy trong read-only profile, nơi chương trình chỉ được đọc. Đây không chỉ là tối ưu; nó là giới hạn effect. Cần bảo đảm cả planner và runtime đều thực thi policy, không chỉ tin vào khai báo trong source.

### 10.2. Transaction scope phải cụ thể

Capability `transaction` quá chung chung. Cần chỉ ra phạm vi: một database connection, nhiều bảng trong cùng database, nhiều resource manager hay distributed transaction. Đồng thời công bố isolation level, rollback behavior và giới hạn của transaction.

## 11. Resource limits là một phần của hợp đồng

Một chương trình có thể hợp lệ về cú pháp và kiểu nhưng vượt giới hạn của executor. Ví dụ truy vấn có 50.000 bind parameters trong khi engine giới hạn 10.000; constraint solver nhận 1 triệu biến trong khi cấu hình chỉ cho phép 100.000.

Capability descriptor nên mô tả giới hạn có thể kiểm tra trước:

```yaml
limits:
  max-parameters: 10000
  max-expression-depth: 64
  max-recursion-depth: 1000
  max-payload-bytes: 1048576
```

Một số giới hạn là cứng, một số phụ thuộc cấu hình hoặc quota. Cần chỉ rõ phạm vi và thời điểm áp dụng:

- Giới hạn cú pháp/compile-time.
- Giới hạn kế hoạch.
- Giới hạn một request.
- Giới hạn theo tenant.
- Giới hạn toàn cluster.
- Giới hạn runtime thay đổi theo tải.

Nếu một giới hạn động không thể biết trước, executor vẫn nên công bố loại giới hạn và cách báo lỗi khi vượt quá.

## 12. Yêu cầu capability từ phía chương trình

Chương trình cũng có thể khai báo capability tối thiểu cần thiết. Ví dụ:

```yaml
program:
  language: report-query
  contract-version: 2
  requires:
    features:
      - query.join.left
      - query.window.basic
      - aggregate.sum
    types:
      decimal:
        min-precision: 28
        min-scale: 4
    execution:
      modes: [batch]
      ordering: stable
    effects:
      allowed: [read]
```

Executor chỉ được chọn nếu đáp ứng mọi yêu cầu bắt buộc. Nếu một feature chỉ là optional, cần khai báo rõ fallback hoặc cách chương trình giảm chức năng. Không nên biến mọi feature thành optional rồi để engine tự bỏ qua những phần quan trọng.

### 12.1. Required và optional capability

Có thể phân biệt:

- **Required:** thiếu capability thì từ chối chương trình.
- **Optional:** chương trình có đường xử lý thay thế hoặc có thể bỏ chức năng.
- **Preferred:** không bắt buộc, nhưng executor hỗ trợ sẽ được ưu tiên.

Ví dụ parallel execution có thể là preferred để tăng tốc, nhưng `decimal.precision >= 28` có thể là required để bảo đảm kết quả tiền tệ.

### 12.2. Capability không nên chỉ được kiểm tra ở client

Client có thể kiểm tra descriptor để chọn executor, nhưng executor phải tự xác minh yêu cầu khi nhận chương trình. Nếu chỉ tin vào client, một request được gửi trực tiếp hoặc một descriptor cũ có thể vượt qua kiểm tra.

## 13. Capability negotiation giữa chương trình và executor

Capability negotiation là quá trình hai phía trao đổi hợp đồng để xác định có thể thực thi hay không.

Một luồng khái quát:

```mermaid
sequenceDiagram
    participant P as Program
    participant C as Capability registry
    participant E as Executor
    P->>C: Yêu cầu executor cho contract v2
    C-->>P: Descriptor và capability profile
    P->>P: So sánh requires với supports
    P->>E: Gửi program + requirements
    E->>E: Kiểm tra lại capability và policy
    alt Tương thích
        E-->>P: Accepted + execution plan
    else Không tương thích
        E-->>P: Unsupported capability diagnostic
    end
```

Negotiation có thể diễn ra khi compile, deploy, kết nối runtime hoặc ngay trước khi chạy. Thời điểm phù hợp phụ thuộc mức ổn định của executor và việc capability có thay đổi theo tenant hoặc cấu hình không.

### 13.1. So sánh tập yêu cầu với tập hỗ trợ

Với feature dạng boolean, điều kiện cơ bản là:

\[
RequiredFeatures \subseteq SupportedFeatures
\]

Với capability có tham số, cần kiểm tra quan hệ miền. Ví dụ chương trình yêu cầu `minPrecision = 28`; executor có `maxPrecision = 38`, nên đáp ứng. Nếu executor chỉ có 18 thì không.

Với execution mode, chương trình yêu cầu `streaming`; executor chỉ hỗ trợ `batch` thì không tương thích trừ khi có phép chuyển đổi được đặc tả và chấp nhận.

### 13.2. Negotiation phải kiểm tra semantics

Hai engine cùng công bố `query.window.basic` nhưng khác quy tắc frame boundary có thể không tương thích. Descriptor cần gắn semantics version hoặc profile để caller biết chính xác bảo đảm nào được cung cấp.

## 14. Capability versioning và compatibility

Có ít nhất ba loại version nên phân biệt:

1. **Language contract version:** phiên bản đặc tả cú pháp và ngữ nghĩa.
2. **Executor version:** phiên bản triển khai engine.
3. **Capability version:** phiên bản của một capability hoặc semantics cụ thể.

Executor có thể nâng version mà vẫn giữ capability contract cũ. Ngược lại, một capability có thể thay đổi semantics mà không làm đổi cú pháp tổng thể; thay đổi đó cần versioning riêng hoặc language contract version mới.

### 14.1. Thêm capability mới

Thêm feature optional thường có thể tương thích ngược nếu chương trình cũ không yêu cầu feature đó và semantics cũ không đổi. Nhưng thêm một overload có thể làm lời gọi cũ trở nên mơ hồ nếu overload resolution thay đổi.

### 14.2. Bỏ capability hoặc thu hẹp giới hạn

Loại bỏ function, giảm precision tối đa hoặc đổi semantics null handling có thể làm chương trình hiện tại không còn tương thích. Cần deprecation window, thông báo capability bị thay thế và công cụ kiểm tra chương trình phụ thuộc.

### 14.3. Semantic versioning không đủ nếu feature không có ID

Chỉ công bố engine version `5.4.1` không cho biết feature cụ thể nào có sẵn hoặc semantics nào được bật. Capability ID và contract version giúp mô tả chính xác hơn, đặc biệt khi cùng engine có plugin, extension hoặc profile khác nhau.

## 15. Validation theo nhiều giai đoạn

Một pipeline thực thi tốt kiểm tra hợp đồng trước khi chạy tác vụ tốn tài nguyên hoặc có side effect.

1. **Parse:** kiểm tra grammar và cấu trúc.
2. **Schema validation:** kiểm tra descriptor và cấu hình đúng shape, field, type và required property.
3. **Type checking:** kiểm tra kiểu biểu thức, overload và chuyển đổi.
4. **Capability checking:** đối chiếu feature, type, effect và limits với executor.
5. **Semantic validation:** kiểm tra quan hệ và quy tắc ngữ nghĩa có thể xác minh trước khi chạy.
6. **Planning:** tạo execution plan phù hợp với capability đã xác nhận.
7. **Runtime enforcement:** kiểm tra quota, authorization và điều kiện động khi thực thi.

Schema validation và capability checking giải quyết hai câu hỏi khác nhau. Schema hỏi “descriptor có cấu trúc đúng không?”; capability checker hỏi “executor này có thực hiện được yêu cầu của chương trình theo đúng semantics không?”.

## 16. Fallback, lowering và giới hạn của chuyển đổi

Nếu executor không hỗ trợ một feature, hệ thống có thể:

- Từ chối với diagnostic rõ ràng.
- Chọn executor khác có capability phù hợp.
- Chuyển chương trình sang một tập primitive thấp hơn (*lowering*).
- Dùng implementation thay thế có semantics tương đương.
- Bỏ qua một feature optional nếu hợp đồng cho phép.

Ví dụ một DSL có `window.basic` nhưng executor chỉ hỗ trợ `groupBy` và `sort`. Compiler có thể hạ window thành group, sort và scan nếu chứng minh được cùng semantics. Nếu không thể bảo toàn thứ tự, frame boundary hoặc null handling, phải từ chối thay vì âm thầm đổi kết quả.

### 16.1. Fallback không được làm yếu hợp đồng âm thầm

Nếu chương trình yêu cầu transaction atomic nhưng executor chỉ có eventual consistency, không thể coi đó là fallback tương đương. Nếu chương trình yêu cầu stable ordering nhưng executor trả unordered result, không thể chỉ sắp xếp sau đó nếu ordering ban đầu ảnh hưởng đến phép tính hoặc side effect.

Mỗi phép lowering cần có điều kiện áp dụng, chứng minh hoặc test tương đương, và giới hạn được công bố.

### 16.2. Chọn executor thay vì chuyển đổi

Khi có nhiều executor, capability descriptor có thể giúp scheduler chọn engine phù hợp. Việc chọn cần xét cả capability bắt buộc, version, security policy, dữ liệu sẵn có, vùng triển khai và quota. Không nên chọn engine chỉ vì nó có nhiều feature hơn nếu nó không được phép truy cập dữ liệu hoặc không đáp ứng yêu cầu vận hành.

## 17. Portability profile và common subset

Một ngôn ngữ có thể chạy trên nhiều executor nếu xác định một tập capability chung (*common subset*). Chương trình chỉ dùng tập chung sẽ dễ di chuyển hơn; chương trình dùng extension riêng phải khai báo phụ thuộc.

Ví dụ:

| Capability | Engine A | Engine B | Portable profile |
|---|---:|---:|---:|
| Projection/filter | Có | Có | Có |
| Inner join | Có | Có | Có |
| Left join | Có | Có | Có |
| Recursive query | Có | Không | Không |
| Window range frame | Có | Có giới hạn | Có điều kiện |
| Decimal precision 38 | Có | Tối đa 18 | Không |
| Streaming | Có | Không | Không |

Common subset không có nghĩa chọn giao của các tên feature rồi bỏ qua semantics. Cần so sánh cả kiểu, null handling, collation, timezone, ordering và transaction behavior.

### 17.1. Profile chuẩn và extension riêng

Có thể định nghĩa:

- `core`: tính năng tối thiểu phải có ở mọi executor.
- `portable`: tính năng chung được kiểm thử trên các implementation được hỗ trợ.
- `extension.vendorX`: capability riêng của một engine.

Chương trình có thể yêu cầu `core` và thêm extension tùy chọn. Cách tổ chức này giúp phân biệt phần portable với phần gắn vào vendor.

## 18. Ví dụ capability contract trong SQL và Java Stream

### 18.1. SQL dialect

Một chương trình SQL có thể cần:

```yaml
requires:
  features:
    - sql.window.row_number
    - sql.cte.recursive
    - sql.json.path
  semantics:
    null-comparison: three-valued
    timestamp: timezone-aware
  transaction:
    isolation: repeatable-read
```

Executor cần công bố dialect và mức hỗ trợ tương ứng. Việc cả hai engine đều hiểu `SELECT` không chứng minh chúng hỗ trợ recursive CTE, JSON path hoặc cùng transaction isolation semantics.

### 18.2. Java Stream pipeline

Một pipeline có thể yêu cầu:

```java
long count = orders.parallelStream()
    .filter(Order::isPaid)
    .count();
```

Nếu một DSL mô tả pipeline này cho nhiều runtime, contract cần phân biệt:

- Runtime có hỗ trợ parallel execution không?
- Source có characteristic `SIZED`, `ORDERED` hoặc `CONCURRENT` phù hợp không?
- Predicate có thuần và thread-safe không?
- Reduction có associative để parallelize đúng không?
- Kết quả có cần giữ encounter order không?

Không phải mọi pipeline đều có thể parallelize an toàn. Capability `parallel` chỉ nói runtime có cơ chế chạy song song; contract của operator và effect vẫn phải xác định điều kiện để kết quả tương đương.

## 19. Capability trong logic, constraint và desired state

### 19.1. Logic engine

Logic engine có thể công bố hỗ trợ recursion, negation, stratified rules, incremental evaluation hoặc một dialect rule language. Nếu chương trình cần recursion nhưng engine chỉ hỗ trợ rule không đệ quy, phải từ chối hoặc chuyển đổi theo semantics được chứng minh.

### 19.2. Constraint solver

Solver có thể hỗ trợ integer arithmetic, linear constraints, nonlinear constraints, optimization objective và loại chứng minh cụ thể. Khả năng tìm nghiệm có thể đi kèm giới hạn thời gian, số biến hoặc mức hoàn chỉnh của thuật toán. Cần phân biệt `SAT`, `UNSAT` và `UNKNOWN`/timeout; timeout không phải bằng chứng bài toán vô nghiệm.

### 19.3. Desired-state controller

Controller có thể công bố resource kind, API version, patch strategy, reconciliation mode, finalizer hoặc status condition. Manifest có thể hợp lệ theo schema nhưng controller không hỗ trợ resource version hoặc field được yêu cầu. Vì vậy, API schema và capability profile của controller phải được kiểm tra cùng nhau.

## 20. Error model khi capability không đáp ứng

Thông báo lỗi nên nêu:

- Feature hoặc type capability bị thiếu.
- Chương trình yêu cầu giá trị nào.
- Executor hỗ trợ giá trị nào.
- Vị trí biểu thức hoặc resource liên quan.
- Phiên bản contract/executor đã dùng để kiểm tra.
- Có fallback hoặc executor thay thế hay không.

Ví dụ:

```text
UNSUPPORTED_CAPABILITY
feature: query.window.range
required: frame = RANGE, interval = 7 days
available: ROWS frame only
executor: analytics-engine 5.4.1
location: report.dailyRevenue.window
suggestion: select an executor with query.window.range
```

Lỗi capability nên được phân biệt với lỗi cú pháp, lỗi kiểu, lỗi authorization, lỗi quota và lỗi runtime. Việc phân loại rõ giúp caller biết nên sửa chương trình, đổi executor, xin quyền hay giảm tải.

## 21. Kiểm thử conformance cho executor

Descriptor chỉ là lời công bố. Muốn tin cậy, cần kiểm tra implementation có thực hiện đúng capability đã công bố.

Một bộ conformance test có thể gồm:

1. **Feature tests:** chạy chương trình tối thiểu cho từng capability.
2. **Type tests:** kiểm tra biên precision, scale, overflow, nullability và coercion.
3. **Semantic tests:** xác minh ordering, null behavior, timezone, collation và error semantics.
4. **Effect tests:** xác minh read-only, transaction, rollback và side effect policy.
5. **Limit tests:** kiểm tra sát giới hạn và vượt giới hạn.
6. **Compatibility tests:** chạy fixture của contract version cũ trên executor mới.
7. **Negative tests:** xác minh feature không hỗ trợ bị từ chối trước khi có side effect.
8. **Cross-engine tests:** so sánh kết quả giữa các executor trong portability profile.
9. **Fault tests:** timeout, cancellation, mất kết nối và resource exhaustion.

### 21.1. Golden tests và property-based tests

Golden test lưu input và kết quả mong đợi cho các trường hợp semantics quan trọng. Property-based test sinh nhiều đầu vào và kiểm tra invariant như tính bảo toàn số lượng, tính đơn điệu hoặc tính tương đương giữa sequential và parallel execution.

Không nên chỉ test happy path. Các khác biệt về `NULL`, overflow, ranh giới cửa sổ, thứ tự và lỗi thường xuất hiện ở giá trị biên.

### 21.2. Descriptor và implementation phải được phát hành cùng nhau

Capability descriptor nên được version hóa, kiểm thử và phát hành cùng executor artifact hoặc API endpoint cung cấp nó. Nếu descriptor nói hỗ trợ feature mới nhưng binary runtime chưa có implementation, negotiation sẽ chấp nhận một chương trình không thể chạy.

## 22. Security và trust boundary của capability

Capability descriptor có thể ảnh hưởng đến quyết định chọn executor và cho phép chương trình dùng effect. Vì vậy, không nên tin descriptor từ nguồn không xác thực nếu nó quyết định quyền truy cập dữ liệu hoặc tác động hệ thống.

Các nguyên tắc:

- Xác thực nguồn cung cấp descriptor và phiên bản.
- Executor tự kiểm tra lại requirement ở phía server.
- Capability không thay thế authorization; hỗ trợ `database.write` không có nghĩa caller được phép ghi mọi bảng.
- Giới hạn tài nguyên cần được thực thi tại runtime, không chỉ mô tả trong metadata.
- Extension hoặc plugin cần được kiểm soát quyền và phiên bản.
- Không công bố thông tin nội bộ nhạy cảm trong descriptor công khai.

Capability trả lời “executor có thể làm gì”; authorization trả lời “chủ thể này được phép làm gì trong ngữ cảnh hiện tại”. Hai câu hỏi phải được kiểm tra riêng.

## 23. Checklist thiết kế hợp đồng capability

1. Ngôn ngữ và contract version nào đang được dùng?
2. Executor công bố feature ID ổn định và có namespace chưa?
3. Đã mô tả riêng syntax, type, operator và semantic support chưa?
4. Các kiểu có công bố miền, precision, scale và conversion semantics không?
5. Hàm có chữ ký, overload resolution, null và error behavior rõ không?
6. Execution mode có nêu ordering, parallelism, streaming, cancellation và backpressure không?
7. Effect có phân biệt read/write/network/event và transaction scope không?
8. Resource limit có đơn vị, phạm vi và thời điểm áp dụng không?
9. Đã phân biệt capability, configuration và runtime availability chưa?
10. Chương trình có khai báo required, optional và preferred capability không?
11. Negotiation có kiểm tra semantics và tham số capability không?
12. Executor có tự kiểm tra requirement trước khi thực thi không?
13. Fallback/lowering có bảo toàn semantics và được kiểm thử không?
14. Common subset và vendor extension có được phân biệt không?
15. Descriptor có version và phát hành đồng bộ với implementation không?
16. Có conformance test, negative test và cross-engine test không?
17. Capability và authorization có được kiểm tra riêng không?
18. Có diagnostic đủ rõ khi một capability không đáp ứng không?

Hợp đồng ngôn ngữ không chỉ mô tả chương trình được viết bằng cú pháp nào; nó còn xác định executor phải có khả năng gì để thực hiện chương trình với đúng kiểu, semantics, effect và giới hạn. Descriptor có cấu trúc giúp công bố capability; yêu cầu từ chương trình giúp xác định điều kiện tối thiểu; negotiation và validation phát hiện không tương thích trước khi chạy; conformance test kiểm tra lời công bố có đúng với implementation. Khi các phần này được version hóa và kiểm thử, chương trình khai báo có thể di chuyển giữa nhiều executor mà vẫn giữ được ngữ nghĩa đã cam kết.
