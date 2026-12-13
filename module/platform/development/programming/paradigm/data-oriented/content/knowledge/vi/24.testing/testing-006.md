# Đối chiếu các cách bố trí dữ liệu bằng cùng một bộ kết quả chuẩn

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao đổi từ **Array of Structures (AoS)** sang **Structure of Arrays (SoA)**, sparse set, chunk/archetype ECS hay cách bố trí bộ nhớ khác phải được kiểm tra **tính tương đương quan sát được**, không chỉ đo tốc độ.
2. Phân biệt **đặc tả nghiệp vụ**, **bộ dữ liệu thử cố định (fixture)**, **kết quả chuẩn (golden expected result)**, **reference implementation (oracle)** và **implementation tối ưu**.
3. Xây bộ kiểm thử dùng chung cho nhiều cách bố trí mà không bắt mã kiểm thử phụ thuộc vị trí slot hoặc cấu trúc mảng nội bộ.
4. Đối chiếu đúng **ID, giá trị, số lượng, thứ tự, lỗi, version, trạng thái sau cập nhật, khả năng giữ snapshot** và hợp đồng về ownership.
5. Thiết kế ví dụ Java 17 gồm **mô hình tham chiếu bất biến, RowStore và ColumnStore**, tất cả cho cùng kết quả đã tính thủ công, kể cả phép cập nhật thất bại do overflow.
6. Dùng **differential testing**, **property-based testing**, **metamorphic testing** và **mutation testing** để mở rộng phạm vi vượt khỏi vài ví dụ cố định.
7. Chọn phép so sánh cho **số nguyên, số thực, dữ liệu có thứ tự/không có thứ tự, multiset, JSON và serialization**; tránh bỏ qua lỗi bởi tolerance hoặc chuẩn hóa quá mức.
8. Kiểm tra các trường hợp biên của **SIMD tail, batch boundaries, ECS swap-remove, map/index đồng bộ, xử lý song song và thay đổi thứ tự thực thi**.
9. Phân biệt **test tính đúng** với **benchmark**; kết luận hiệu năng chỉ có ý nghĩa khi mọi ứng viên thực hiện cùng một công việc và vượt qua cùng hợp đồng.
10. Lập kế hoạch kiểm thử chuyển đổi layout có thể lặp lại trong CI, có seed/version rõ và chẩn đoán lỗi theo ID, trường và bước xử lý.

---

## 1. Bài toán: tối ưu layout nhưng không được đổi câu trả lời

Trong một hệ thống mô phỏng, mỗi thực thể có:

- ID định danh bền vững.
- Vị trí `x, y`.
- Vận tốc `vx, vy`.
- Trạng thái `enabled`.

Hệ thống cần cập nhật vị trí các entity được bật, tính thống kê và cho phép tra cứu theo ID. Khi số entity tăng tới hàng triệu, một nhóm muốn thay biểu diễn:

```text
Trước (AoS):
  entities = [
    { id, x, y, vx, vy, enabled },
    { id, x, y, vx, vy, enabled },
    ...
  ]

Sau (SoA):
  ids[]     x[]     y[]     vx[]     vy[]     enabled[]
   |        |       |       |        |          |
   +--------+-------+-------+--------+----------+
                 cùng slot logic
```

SoA có thể giúp quét tuyến tính, giảm pointer chasing hoặc tận dụng cache/SIMD. Nhưng cùng lúc, nó tạo rủi ro mới:

- `x[i]` vô tình ghép với `vy[i+1]`.
- Một cột bị reorder nhưng cột khác không reorder.
- `idToSlot` chưa cập nhật sau `swap-remove`.
- Một phép cập nhật chỉ ghi được một nửa rồi gặp exception.
- Vòng xử lý SIMD đọc/ghi quá phần tử cuối.
- Bản song song thay thứ tự reduce, làm sai kết quả đòi deterministic.
- Snapshot cũ bỗng thay đổi khi cột nội bộ được tái sử dụng.

**Yêu cầu kiểm thử:** với cùng input và cùng chuỗi thao tác, các implementation phải tạo ra **cùng các kết quả hợp đồng đã hứa**.

Bài **“Đối chiếu các cách bố trí dữ liệu bằng cùng một bộ kết quả chuẩn”** thuộc chương **Kiểm thử** của module **DATA_ORIENTED_PROGRAMMING**. Trong tư duy Data-Oriented Programming, chúng ta xác định **hợp đồng và phép biến đổi trên dữ liệu** trước, sau đó để Data-Oriented Design thay layout phục vụ access pattern và hiệu năng. **Tối ưu không phải quyền thay đổi sự thật nghiệp vụ.**

### 1.1. Thử một ví dụ trước khi tối ưu

Dữ liệu mẫu:

| ID | x | y | vx | vy | enabled |
|---:|---:|---:|---:|---:|---|
| 30 | 5 | −2 | 3 | 0 | true |
| 10 | −10 | 4 | −2 | 1 | true |
| 40 | 9 | 9 | 9 | 9 | false |
| 20 | 0 | 0 | 0 | 0 | true |

Quy tắc **đặc tả**: với `ticks = 2`, nếu `enabled=true` thì:

\[
x'=x+vx\cdot ticks,\qquad
y'=y+vy\cdot ticks.
\]

Nếu `enabled=false`, giữ nguyên vị trí. `id`, `vx`, `vy` và `enabled` không đổi. Tính toán trên số nguyên `long` và **báo lỗi khi overflow**, không wrap ngầm.

Kết quả **được tính bằng tay**, sắp theo ID để dễ quan sát:

| ID | x' | y' | Vì sao? |
|---:|---:|---:|---|
| 10 | −14 | 6 | −10 + (−2)×2, 4 + 1×2 |
| 20 | 0 | 0 | Vận tốc bằng 0 |
| 30 | 11 | −2 | 5 + 3×2, −2 + 0×2 |
| 40 | 9 | 9 | Disabled, không cập nhật |

Thống kê chỉ tính entity `enabled`:

\[
count=3,\qquad \sum x=-3,\qquad \sum y=4.
\]

Đây là **golden fixture** đầu tiên. Nếu cả RowStore và ColumnStore đồng thời cho ra `sumX=-2`, so sánh hai bản với nhau vẫn PASS nếu chúng mắc cùng lỗi; nhưng **golden expected** sẽ phát hiện sai.

### 1.2. Tại sao không chỉ kiểm tra checksum?

Một checksum/hash giúp phát hiện khác biệt nhanh khi so dữ liệu lớn, nhưng:

- Có khả năng va chạm (collision).
- Có thể che phần tử bị đổi chỗ nếu cách hash bỏ qua order.
- Không nói field/ID nào sai.
- Có thể thay đổi do serialization canonicalization.

Dùng checksum để **lọc nhanh**, sau đó có cách đối chiếu giá trị cụ thể và cung cấp chẩn đoán theo ID/field. Với bộ kết quả nhỏ hoặc vừa, so trực tiếp là rõ ràng nhất.

## 2. “Giống nhau” phải được định nghĩa trước khi viết assert

Hai biểu diễn có thể đặt dữ liệu khác nhau nhưng cùng ý nghĩa. Hãy phân biệt **cái quan sát được** với **chi tiết nội bộ**.

| Thuộc tính | Có thường thuộc hợp đồng? | Điều cần kiểm tra |
|---|---|---|
| ID và giá trị theo ID | **Có** | `find(id)` và fields khớp |
| Số record | **Có** | Không mất/nhân đôi entity |
| Giá trị tổng hợp | **Có** | Count, sum, min/max đúng |
| Thứ tự API `snapshot()` | Tùy hợp đồng | Nếu hứa thứ tự, so list trực tiếp |
| Thứ tự slot nội bộ | Thường **không** | Được phép thay nếu mapping đúng |
| Kích thước/capacity mảng | Thường không | Chỉ đo hiệu năng/tài nguyên |
| Cách gán task cho thread | Thường không | Không giả định thứ tự chạy |
| Chính sách overflow | **Có** | Lỗi đúng, không partial update |
| Missing/null/duplicate | **Có** | Phân loại lỗi chính xác |
| Version và atomicity | Khi API hứa | Batch thành công tăng version; lỗi giữ nguyên |
| Snapshot cũ | Khi API hứa immutable snapshot | Không bị thay sau update |
| Đồng thời/visibility | Khi API hứa thread-safety | Không quan sát trạng thái nửa batch |
| Giới hạn tài nguyên | Khi API công bố | Max batch/depth/bytes/timeout |
| Serialization và schema | Với consumer bên ngoài | Schema/đơn vị/encoding compatible |

Nếu API trả các bản ghi theo **thứ tự khởi tạo**, thay chúng bằng thứ tự hash map là bug. Nếu API **không hứa thứ tự**, test không được vô tình yêu cầu trùng thứ tự nội bộ, nhưng vẫn phải bảo đảm **đa tập kết quả** và identity được giữ.

### 2.1. Hợp đồng tối thiểu cho ví dụ

- ID là số nguyên dương và duy nhất.
- `Particle` chứa `x, y, vx, vy` dạng `long`; `enabled` là boolean.
- Khi tạo Store, input được kiểm tra ID trùng và giá trị null.
- `step(ticks)` với `ticks >= 0` cập nhật các entity enabled theo phép tính chính xác trong miền `long`.
- `step(0)` là no-op và không tăng version.
- `step(ticks > 0)` thành công tăng version **một lần**, kể cả khi vận tốc bằng 0.
- Nếu bất kỳ phép nhân/cộng nào overflow, toàn batch **không được ghi**, version giữ nguyên.
- `find(id)` không tìm thấy trả `Optional.empty()`; `id <= 0` là input không hợp lệ.
- `snapshot()` trả danh sách theo **thứ tự khởi tạo**, chứa giá trị immutable tại version tương ứng.
- `statistics()` tính count, sumX, sumY cho entity enabled; nếu tổng vượt `long`, báo lỗi thay vì wrap.
- Không cho thêm/xóa entity sau khởi tạo trong demo; ECS structural changes sẽ thảo luận riêng.
- Các lời gọi công khai vào một Store được đồng bộ theo một owner; không hứa transaction xuyên nhiều Store/process.

Đây là một **đặc tả có chủ đích** để kiểm thử. Không phải mọi engine game hay ECS đều phải dùng version semantics như vậy.

### 2.2. Hợp đồng lỗi cũng là kết quả

Trong kiểm thử, “đầu ra” không chỉ là danh sách Particle. Nó có thể là:

```text
OperationResult =
  Success(value, version)
  | InvalidInput(reason)
  | DuplicateId(id)
  | NotFound(id)
  | ArithmeticOverflow
  | ResourceLimitExceeded
```

Ví dụ Java bên dưới dùng exception và `Optional` thay cho kiểu union trên. Dù chọn representation nào, các bên phải **phù hợp cùng chính sách lỗi**. Không cho bản tối ưu trả “kết quả gần đúng” khi bản chuẩn từ chối dữ liệu.

### 2.3. Giữ physical layout private

Một test tốt gọi:

```java
store.step(2);
List<Particle> actual = store.snapshot();
```

không gọi:

```java
// Anti-pattern trong test contract:
assertEquals(expectedX, columnStore.positionsX()[2]);
```

Nếu test phụ thuộc slot 2 hay mảng private, thay layout hợp lệ có thể làm test hỏng dù hành vi không đổi. Cần hai lớp test:

1. **Black-box contract tests**: dùng API/ID, có thể chạy trên nhiều implementation.
2. **White-box representation invariant tests**: kiểm tra mapping/length/capacity/slot nội bộ của từng implementation, khi thực sự cần.

Không dùng kiểm thử private slot để thay thế kiểm thử kết quả nghiệp vụ.

## 3. Bốn loại “chuẩn” phải phân biệt

### 3.1. Golden fixture: input và expected được tính độc lập

```text
Fixture:
  ID 10,20,30,40; position, velocity, enabled
Action:
  step(ticks=2)
Golden:
  ID 10 -> (-14, 6)
  ID 20 -> (0, 0)
  ID 30 -> (11, -2)
  ID 40 -> (9, 9)
  enabled count=3, sumX=-3, sumY=4
```

Giá trị expected cần được **ghi rõ trong test**, không sinh bằng cách gọi chính implementation đang kiểm tra. Nếu làm:

```java
var expected = new OptimizedStore(input)
    .stepAndSnapshot(2);
var actual = new OptimizedStore(input)
    .stepAndSnapshot(2);
```

hai lời gọi chung bug vẫn PASS. Golden phải có nguồn độc lập: tính tay, đặc tả toán hoặc dữ liệu đã được kiểm chứng.

### 3.2. Reference model: một implementation ưu tiên rõ nghĩa

Reference model thường:

- Viết ngắn, trực tiếp, dễ review.
- Không tối ưu SIMD, cache hay song song khi không cần.
- Dùng cấu trúc dữ liệu đơn giản.
- Biểu diễn lỗi/overflow đúng hợp đồng.
- Có golden tests để tránh reference mắc lỗi.

Một reference model **không tự là chân lý**: nếu nó dùng cùng helper sai như bản tối ưu hoặc nó không xử lý một edge case, differential testing vẫn có thể không phát hiện.

### 3.3. Differential testing: so hai hay nhiều implementation

```mermaid
flowchart TD
    I["Input + chuỗi lệnh chung"] --> R["Reference model"]
    I --> A["AoS / RowStore"]
    I --> B["SoA / ColumnStore"]
    I --> C["ECS / chunk store"]
    R --> N["Chuẩn hóa theo hợp đồng"]
    A --> N
    B --> N
    C --> N
    N --> Q["So output, lỗi, version, snapshots"]
    Q --> D["Sai khác => chẩn đoán ID/field/step"]
```

Ưu điểm: khi có nhiều backend, cùng một test suite có thể kiểm tra sự tương đương ở hàng nghìn input/chuỗi lệnh.

Nhược điểm: nếu tất cả backend cùng dùng một hàm tính sai, test có thể vẫn PASS. **Đặt golden fixtures và independent properties cạnh differential testing.**

### 3.4. Metamorphic testing: kiểm tra quan hệ giữa các lần chạy

Khi tính expected cho hàng triệu input là khó, một **metamorphic relation** có thể biết trước.

Ví dụ: nếu không overflow và không có side effect giữa chừng,

\[
step(a+b)(s) = step(b)(step(a)(s))
\]

về **các vị trí và thuộc tính Particle**, với `a,b >= 0` và một công thức vận tốc cố định.

**Cảnh báo về version:** hai lần `step(a)` rồi `step(b)` có thể tăng version **hai lần**, trong khi một lần `step(a+b)` tăng **một lần**. Relation ở đây áp dụng cho **giá trị entity**, không áp dụng cho version nếu hợp đồng đếm số lần commit.

Các relation hữu ích khác:

- `step(0)` không đổi state/version.
- Một entity disabled giữ nguyên vị trí khi step.
- Tra cùng ID sau khi đổi thứ tự lưu vật lý vẫn trả cùng entity.
- Thêm một entity disabled không ảnh hưởng thống kê của nhóm enabled (ngoại trừ tổng số entity nếu API trả tổng).
- Chia một phép quét tổng exact thành các chunk rồi gộp có cùng kết quả khi miền số thỏa điều kiện.
- Serialization round-trip giữ giá trị, đơn vị và version theo schema.

**Không tự đặt relation sai**: với float, phép cập nhật theo nhiều bước có thể khác bit so với một bước vì rounding; với collision/physics có lực phụ thuộc trạng thái, relation `step(a+b)` có thể không đúng.

## 4. Bộ kết quả chuẩn phải có nguồn gốc và vòng đời rõ

Một test suite đáng tin cần quản trị expected data như một **hợp đồng phiên bản hóa**.

### 4.1. Metadata nên mô tả những gì?

Một golden dataset có thể gắn:

```yaml
fixtureId: movement-small-v1
specVersion: movement-contract-1
unit: integer-position-per-tick
operation: step
ticks: 2
expected:
  enabledCount: 3
  sumX: -3
  sumY: 4
```

Đây là ví dụ nội dung fixture minh họa **trong bài học**, không yêu cầu tạo một tệp YAML mới trong workspace.

Thông tin hữu ích:

- Version của quy tắc và schema.
- Đơn vị đo/số học, overflow policy.
- Input order, ID space, null/duplicate policy.
- Những phép biến đổi đã áp dụng.
- Kết quả expected và cách xác minh thủ công.
- Công cụ/ngôn ngữ nếu có quy tắc serialization đặc biệt.
- Lý do thay expected khi có thay đổi hợp đồng.

### 4.2. Golden không được auto-update trên mỗi test fail

Một lỗi phổ biến: test snapshot fail và người phát triển bấm “update snapshots” để tất cả xanh, dù chưa kiểm tra diff. Nếu code tối ưu có lỗi, golden mới sẽ **hợp thức hóa bug**.

Quy trình:

1. Test phát hiện khác biệt.
2. Chẩn đoán xem hợp đồng đổi hay implementation sai.
3. Nếu thay đổi hợp đồng có chủ đích, tài liệu hóa version/migration.
4. Review diff của expected theo ID/field.
5. Chỉ sau đó mới phê duyệt golden mới.

Không dùng việc “expected được tạo lại” làm điều kiện đủ để tuyên bố tính đúng.

### 4.3. Dữ liệu thử không phải dữ liệu cá nhân thật

Golden fixtures nên nhỏ, có thể công bố trong repository, không chứa token, ID khách hàng thật, tài liệu riêng tư hoặc thông tin nhạy cảm. Nếu cần sự phân bố thực tế để benchmark, dùng dữ liệu đã được phép sử dụng và xử lý bảo mật theo quy trình.

## 5. Chuẩn hóa kết quả: khi nào hợp lý, khi nào nguy hiểm?

### 5.1. So theo ID nếu thứ tự **không** nằm trong hợp đồng

Nếu API trả một tập entity không thứ tự, hai backend có thể trả:

```text
Backend A: [ID 30, ID 10, ID 20]
Backend B: [ID 10, ID 20, ID 30]
```

Các giá trị vẫn có thể giống nhau. Trong trường hợp đó, chuẩn hóa theo ID trước khi so là hợp lý:

```java
List<Particle> canonical = particles.stream()
    .sorted(Comparator.comparingInt(Particle::id))
    .toList();
```

Tuy nhiên còn phải kiểm tra **ID duy nhất**. Nếu một backend trả hai record ID=10 và bỏ ID=30, một phép convert `Map<ID,Particle>` với last-wins có thể che lỗi:

```java
// Không nên dùng làm chuẩn hóa khi chưa kiểm tra duplicate:
map.put(particle.id(), particle); // Có thể ghi đè cùng ID.
```

### 5.2. So danh sách trực tiếp nếu thứ tự **có** nằm trong hợp đồng

Trong ví dụ Java của bài, `snapshot()` **hứa giữ thứ tự khởi tạo**. Vì vậy phải so:

```java
assertEquals(expectedInInputOrder, actualSnapshot);
```

Nếu tùy tiện sort expected và actual trước test, một implementation trả thứ tự sai vẫn PASS. Cùng một bộ test có thể kiểm tra thêm canonical-by-ID cho nội dung, nhưng không được bỏ kiểm tra order khi API hứa order.

### 5.3. Phân biệt set, multiset và list

- **Set:** thứ tự không quan trọng, phần tử trùng không có ý nghĩa/không được cho phép.
- **Multiset:** thứ tự không quan trọng, nhưng **số lần xuất hiện** của mỗi giá trị có ý nghĩa.
- **List:** thường thứ tự và số lần xuất hiện đều có ý nghĩa.

Ví dụ query `SELECT amount_cents FROM orders` không có `ORDER BY` có thể trả nhiều row cùng amount. Chuyển kết quả thành `Set<Long>` sẽ bỏ mất multiplicity và làm test sai. Cần canonical multiset (value → count) hoặc bag comparison, với chính sách NULL và kiểu số đúng.

### 5.4. Đừng làm mất ranh giới ownership khi canonicalize

Một kết quả chứa object mutable có thể bị writer sửa trong lúc test sort/compare, tạo false failure hoặc false pass. Nên lấy **snapshot ổn định**, rồi canonicalize giá trị bất biến. Không dùng live mutable view như một bản golden.

## 6. So sánh số học: exact, tolerance và invariant miền

### 6.1. Số nguyên và fixed-point

Với vị trí tính bằng số nguyên tick và tiền tính bằng cent:

- Kỳ vọng chính xác theo miền `long`.
- Dùng `Math.multiplyExact`, `Math.addExact` khi hợp đồng yêu cầu báo lỗi overflow.
- So bằng equality trực tiếp.
- Không dùng epsilon/tolerance để che sai một đơn vị.

```java
long xNext = Math.addExact(
    x,
    Math.multiplyExact(vx, ticks)
);
```

Nếu một bản tối ưu dùng phép cộng `long` wrap ngầm còn bản chuẩn dùng exact arithmetic, hai bản có thể khác ở biên `Long.MAX_VALUE`. Test phải có trường hợp overflow và **trạng thái sau lỗi**.

### 6.2. Float64: vì sao hai kết quả hợp lệ có thể khác bit?

Với floating-point, `(a+b)+c` không luôn bằng `a+(b+c)` theo bit. Khi thay:

- Thứ tự duyệt.
- Cách chia batch.
- Reduction tree của parallel stream.
- SIMD instruction, FMA và compiler flags.

kết quả có thể thay ở chữ số cuối. Trước khi viết tolerance, hỏi **nghiệp vụ cần dạng đúng nào**:

1. **Bitwise reproducibility:** yêu cầu cùng bit, kể cả quy tắc NaN/signed zero phù hợp.
2. **Absolute tolerance:** \(|a-b|\le\epsilon_{abs}\).
3. **Relative tolerance:** \(|a-b|\le\epsilon_{rel}\cdot\max(|a|,|b|)\).
4. **Kết hợp absolute + relative:** hữu ích khi có cả số gần 0 và số lớn.
5. **ULP bound:** so theo khoảng cách biểu diễn float, khi có kiến thức số học phù hợp.

Không chọn một epsilon lớn tùy tiện rồi “cho qua” sai khác nghiệp vụ.

### 6.3. Công thức tolerance phổ biến

\[
|actual-expected|
\le \epsilon_{abs}
+\epsilon_{rel}\cdot\max(|actual|,|expected|).
\]

Ví dụ helper Java:

```java
static boolean nearlyEqual(
    double actual,
    double expected,
    double absoluteEpsilon,
    double relativeEpsilon
) {
    if (!Double.isFinite(actual)
        || !Double.isFinite(expected)
        || !Double.isFinite(absoluteEpsilon)
        || !Double.isFinite(relativeEpsilon)
        || absoluteEpsilon < 0
        || relativeEpsilon < 0) {
        return false;
    }

    // Theo policy ví dụ, +0.0 và -0.0 được xem là gần nhau.
    if (actual == expected) {
        return true;
    }

    double scale = Math.max(
        Math.abs(actual),
        Math.abs(expected)
    );
    double difference = Math.abs(actual - expected);
    double allowance = absoluteEpsilon
        + relativeEpsilon * scale;

    // Không nhận sai khác vô hạn hoặc ngưỡng lỗi tràn lên Infinity.
    return Double.isFinite(difference)
        && Double.isFinite(allowance)
        && difference <= allowance;
}
```

**Lưu ý:** helper này từ chối NaN/Infinity và epsilon không hữu hạn, coi `+0.0` và `-0.0` là gần nhau, từ chối cả khi phép tính sai khác/ngưỡng lỗi overflow thành Infinity. Đây vẫn chỉ là ví dụ: phải quyết định riêng chính sách signed zero, precision, epsilon quá rộng và các yêu cầu số học của miền dữ liệu. Mệnh đề “đúng gần đúng” **không bắc cầu**: A gần B, B gần C chưa chắc A gần C; không dùng comparator tolerance trực tiếp làm `equals/hashCode` của map/set.

### 6.4. Test quan hệ khác test giá trị đơn

Với vector movement, ngoài expected cụ thể, có thể kiểm tra:

- Disabled không đổi vị trí.
- ID, velocity, enabled không thay trong step.
- Enabled entity nhận đúng phép cộng trong miền.
- Không phát sinh hoặc mất entity.
- Statistics bằng tổng tính trực tiếp từ snapshot.
- Version chỉ đổi theo luật.

Những invariant này phát hiện những lỗi mà một phép so tổng có thể không thấy: hai entity có sai số trái dấu vẫn cho tổng đúng.

## 7. Những trường hợp biên quyết định độ tin cậy của tối ưu layout

### 7.1. Kích thước dữ liệu

Test tối thiểu các \(N\):

- `N=0`, store rỗng.
- `N=1`, record duy nhất.
- `N=W-1`, `N=W`, `N=W+1` với W là độ rộng vector/chunk.
- `N=2W-1`, `N=2W`, `N=2W+1`.
- Một số N ngẫu nhiên không chia hết cho W.
- N đủ lớn để vượt cache và bộ nhớ sản phẩm khi làm benchmark.

Đặc biệt với vector width 8, thử `0,1,7,8,9,15,16,17`. Không chỉ test một triệu phần tử, vì một mảng lớn tình cờ chia hết cho W có thể che lỗi tail.

### 7.2. Tham số cập nhật

- `ticks=0`.
- `ticks=1`.
- Một số ticks lớn nhưng không overflow.
- `ticks<0` theo hợp đồng lỗi.
- Tốc độ bằng 0.
- Vận tốc âm, vị trí âm.
- Giá trị gần `Long.MAX_VALUE`/`Long.MIN_VALUE`.
- Một entity disabled có velocity rất lớn — **không được tính nhầm** làm overflow nếu luật chỉ cập nhật enabled.

### 7.3. Identity và indexing

- ID thưa: `1, 10007, 9000001`.
- ID không theo thứ tự tăng.
- Input đảo thứ tự.
- Trùng ID.
- Missing ID.
- Reorder/chunk compaction, sparse-set swap-remove.
- Entity được xóa rồi ID/slot được tái sử dụng theo generation policy.

### 7.4. Ownership và trạng thái

- Caller sửa input list sau khi Store đã tạo.
- Caller giữ snapshot cũ qua nhiều step.
- Có writer lỗi giữa một batch.
- Reader gọi trước/sau commit.
- Hai worker ghi dữ liệu không chồng lấp.
- Hai worker vô tình ghi cùng field/component.
- Store được chia sẻ sau construction qua cơ chế safe publication.

Bộ kết quả chuẩn cần bao gồm cả **state before/after** khi thực hiện nhiều lệnh, không chỉ response của một lần `step`.

## 8. Test architecture: một đặc tả, nhiều adapter

Để không sao chép test cho từng layout, tạo **contract interface** và factory.

```mermaid
flowchart TD
    C["Contract fixtures + operation traces"] --> H["Test harness"]
    H --> R["ReferenceModel"]
    H --> A["RowStore / AoS"]
    H --> B["ColumnStore / SoA"]
    H --> E["Chunked/ECS store tương lai"]
    R --> V["Value snapshots"]
    A --> V
    B --> V
    E --> V
    V --> K["Compare expected, errors, state, version"]
```

Mô hình test:

```text
Input fixture
    |
    +--> oracle/reference
    +--> row-oriented implementation
    +--> column-oriented implementation
    +--> implementation sau này
    |
Sequence:
    assert initial view
    step(2)
    assert golden fixture
    step(0)
    assert no-op version
    step(invalid)
    assert exception + no mutation
    getById/missing
    assert old snapshot unchanged
```

**Quan trọng:** không để harness gọi trực tiếp `positionsX[]` chỉ vì backend SoA có mảng đó. Chỉ adapter của backend biết cách tìm các component theo ID hoặc tạo typed snapshot.

### 8.1. Test cơ sở và test đặc thù

Một cấu trúc hợp lý:

| Test tầng nào? | Mục đích |
|---|---|
| Contract suite | Mọi implementation trả cùng kết quả nghiệp vụ |
| Oracle/golden suite | Xác minh model chuẩn không sai theo cách triển khai |
| Representation invariant suite | Map ID→slot, độ dài mảng, archetype membership |
| Property/metamorphic suite | Tạo nhiều input và chuỗi thao tác |
| Concurrency stress suite | Ownership, visibility, atomicity theo contract |
| Serialization compatibility suite | Schema/version/encoding và round-trip |
| Benchmark suite | So chi phí khi correctness PASS |

Không dùng test benchmark để thay correctness suite; một backend tính sai nhanh hơn vẫn là **FAILED**.

## 9. Ví dụ Java 17: một bộ chuẩn cho ba cách thực hiện

Ví dụ tiếp theo dùng:

- **ReferenceStore**: reference model ưu tiên tính dễ hiểu, dùng danh sách giá trị và lookup tuyến tính.
- **RowStore**: dùng mảng `Particle[]`, tra cứu ID qua Map.
- **ColumnStore**: lưu từng thuộc tính vào mảng primitive, tra cứu cùng một interface.

Cả ba chỉ hiện diện sau **giao diện `Store`**, và được kiểm tra bằng **một bộ golden expected đã tính tay** ở mục 1.

Các đoạn Java từ mục 10 đến 13 được **ghép theo thứ tự vào một file `LayoutContractDemo.java`**. Chúng tạo thành một lớp công khai; chỉ đoạn cuối có dấu `}` đóng toàn bộ lớp.

### 9.1. Vì sao dùng số nguyên vị trí và vận tốc?

Dùng `long` giúp xác định ngay:

- Công thức cập nhật chính xác.
- Kết quả expected bằng số nguyên.
- Overflow policy cụ thể qua `Math.multiplyExact` và `Math.addExact`.
- Kết quả có thể so bằng `equals`, không cần epsilon tùy ý.

Đây là **đơn vị vị trí và vận tốc theo mỗi tick mang tính minh họa**. Nếu sản phẩm dùng mét/giây và delta-time dạng float, bộ chuẩn phải xác định quy tắc rounding/integration riêng.

### 9.2. Phân biệt hai loại thay đổi

**Giữ cùng hợp đồng:**

- `Particle[]` → primitive columns.
- Lookup tuyến tính → Map ID→slot.
- Duyệt theo chunk khác nhau nếu output contract không đổi.
- Dùng SIMD/scalar tail với kết quả chính xác theo quy tắc.

**Có thể là thay đổi hợp đồng:**

- Từ `long` exact sang `double` gần đúng.
- Trả snapshot theo thứ tự slot bất kỳ thay vì input order.
- Bỏ kiểm tra overflow.
- `step(0)` tăng version.
- Không phân biệt ID trùng và ID không tìm thấy.
- Cho phép một phần batch commit khi có lỗi.

Không gọi những thay đổi nhóm hai là “chỉ tối ưu hóa bố cục”.

## 10. Khai báo hợp đồng và các kiểu dữ liệu

Tạo phần mở đầu của `LayoutContractDemo.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;

public final class LayoutContractDemo {
    private LayoutContractDemo() {}

    public record Particle(
        int id,
        long x,
        long y,
        long vx,
        long vy,
        boolean enabled
    ) {
        public Particle {
            if (id <= 0) {
                throw new IllegalArgumentException(
                    "Particle ID phải dương"
                );
            }
        }
    }

    public record Stats(
        long version,
        long enabledCount,
        long sumX,
        long sumY
    ) {}

    public interface Store {
        void step(long ticks);
        Optional<Particle> find(int id);
        List<Particle> snapshot();
        Stats statistics();
        long version();
    }

    // Chỉ phục vụ biên tạo Store, không phải oracle toán học.
    private static List<Particle> checkedInput(
        List<Particle> input
    ) {
        Objects.requireNonNull(input, "input");
        List<Particle> copy = List.copyOf(input);

        Set<Integer> seenIds = new HashSet<>();
        for (Particle particle : copy) {
            if (!seenIds.add(particle.id())) {
                throw new IllegalArgumentException(
                    "ID bị trùng: " + particle.id()
                );
            }
        }
        return copy;
    }

    private static void checkStepArguments(
        long ticks,
        long version
    ) {
        if (ticks < 0) {
            throw new IllegalArgumentException(
                "ticks phải không âm"
            );
        }
        if (ticks > 0 && version == Long.MAX_VALUE) {
            throw new IllegalStateException(
                "Version vượt miền long"
            );
        }
    }

    private static int requirePositiveId(int id) {
        if (id <= 0) {
            throw new IllegalArgumentException(
                "find yêu cầu ID dương"
            );
        }
        return id;
    }
```

### 10.1. Đặc điểm của kiểu miền

- `Particle` là record chỉ chứa primitive nên không lộ array hoặc object mutable.
- Hai Particle cùng các field có `equals` value semantics theo record.
- `Stats` mang version để có thể phát hiện query dựa trên trạng thái không khớp.
- `Optional.empty()` có nghĩa ID hợp lệ nhưng không tồn tại.
- `checkedInput` từ chối list có null qua `List.copyOf` và duplicate IDs qua `Set`.
- `Store` không tiết lộ `x[]`, `rows[]`, capacity, slot hoặc thread scheduling.

### 10.2. Helper dùng chung và tính độc lập của oracle

Các helper kiểm tra **cú pháp input/ID/version** có thể được dùng chung để giữ contract nhất quán. Nhưng nếu cả oracle và implementation tối ưu cùng gọi một hàm `advancePosition(...)` để tính giá trị, sai sót trong hàm đó sẽ **lan sang mọi kết quả**, làm differential test yếu đi.

Vì vậy trong ví dụ:

- ReferenceStore có vòng tính số của riêng nó.
- RowStore có phép tính trực tiếp riêng.
- ColumnStore có phép tính theo cột riêng.
- Golden expected có giá trị **ghi độc lập, tính tay**.

Một ít lặp lại trong code kiểm thử có thể có chủ ý để **tránh common-mode failure**. Khi viết production, không nhất thiết nhân bản mọi quy tắc nghiệp vụ; ở đây mục tiêu là chứng minh tương đương các đường dữ liệu.

## 11. ReferenceStore: mô hình chuẩn đơn giản và bất biến theo snapshot

ReferenceStore giữ danh sách `Particle` bất biến. Mỗi `step` sẽ:

1. Kiểm tra tham số.
2. Tạo danh sách kết quả mới, không sửa danh sách cũ.
3. Tính tất cả enabled particles bằng exact arithmetic.
4. **Chỉ thay `state` khi toàn bộ tính toán thành công**.
5. Tăng version một lần theo hợp đồng.

Đây là mô hình rõ nghĩa; nó không ưu tiên hiệu năng, cache locality hay tránh allocation.

```java
    private static final class ReferenceStore
        implements Store {

        private List<Particle> state;
        private long currentVersion;

        ReferenceStore(List<Particle> input) {
            state = checkedInput(input);
        }

        @Override
        public synchronized void step(long ticks) {
            checkStepArguments(ticks, currentVersion);
            if (ticks == 0) return;

            List<Particle> next = new ArrayList<>(state.size());

            for (Particle old : state) {
                if (!old.enabled()) {
                    next.add(old);
                    continue;
                }

                // Tính theo đặc tả, không tham chiếu layout.
                long dx = Math.multiplyExact(
                    old.vx(), ticks
                );
                long dy = Math.multiplyExact(
                    old.vy(), ticks
                );
                long xNext = Math.addExact(old.x(), dx);
                long yNext = Math.addExact(old.y(), dy);

                next.add(new Particle(
                    old.id(),
                    xNext,
                    yNext,
                    old.vx(),
                    old.vy(),
                    old.enabled()
                ));
            }

            // Commit sau khi mọi phần tử đã hợp lệ.
            state = List.copyOf(next);
            currentVersion++;
        }

        @Override
        public synchronized Optional<Particle> find(int id) {
            requirePositiveId(id);

            // Cố ý tuyến tính, không dùng index tối ưu.
            for (Particle particle : state) {
                if (particle.id() == id) {
                    return Optional.of(particle);
                }
            }
            return Optional.empty();
        }

        @Override
        public synchronized List<Particle> snapshot() {
            // Particle immutable, state cũng không mutable.
            return state;
        }

        @Override
        public synchronized Stats statistics() {
            long count = 0;
            long sumX = 0;
            long sumY = 0;

            for (Particle particle : state) {
                if (!particle.enabled()) continue;

                count = Math.addExact(count, 1L);
                sumX = Math.addExact(
                    sumX, particle.x()
                );
                sumY = Math.addExact(
                    sumY, particle.y()
                );
            }

            return new Stats(
                currentVersion,
                count,
                sumX,
                sumY
            );
        }

        @Override
        public synchronized long version() {
            return currentVersion;
        }
    }
```

### 11.1. Vì sao đây là oracle hữu ích?

- Không có Map ID→slot để sai mapping.
- Không có các cột riêng để sai căn chỉnh.
- Không thay object input sau khi tạo store.
- Tất cả thay đổi được tính trước khi `state` được thay thế.
- `snapshot()` giữ được tham chiếu đến một danh sách cũ bất biến qua các lần update.
- Logic gần công thức trong đặc tả, dễ review.

**Nhưng:** ReferenceStore vẫn là code con người viết, có thể sai. Golden test từ mục 1 là lớp kiểm chứng bên ngoài reference model. Trong production, reference thường chỉ dùng cho dữ liệu nhỏ và test, không phải đường xử lý nóng.

### 11.2. Atomicity theo phạm vi nào?

`synchronized` giúp các lời gọi trên **cùng Store instance** không đọc/ghi chen giữa khi đi qua API. Trước khi commit, vòng xử lý chỉ thao tác trên `next` chưa công bố. Khi overflow, exception làm vòng bị ngắt và `state`/`currentVersion` vẫn giữ nguyên.

Đây là atomicity **trong RAM của một instance**, không phải giao dịch nhiều process, database hoặc event publishing.

### 11.3. Snapshot và ownership

ReferenceStore trả một `List.copyOf` đã được giữ là bất biến về membership; `Particle` là record chỉ chứa primitive. Khi `step` thành công, `state` được thay bằng một list mới, còn snapshot cũ không bị ghi.

Tuy nhiên nếu sau này record chứa `double[]`, `Map` hoặc object mutable, `List.copyOf` chỉ là shallow copy của references; cần thiết kế defensive copy/ownership hoặc giá trị bất biến sâu theo hợp đồng.

## 12. RowStore: AoS với mảng record và Map tra ID

RowStore dùng `Particle[]` để giữ thứ tự khởi tạo. Mỗi phần tử là một giá trị record. ID→slot được xác định một lần ở construction; vì demo không có create/delete, mapping không đổi.

```java
    private static final class RowStore implements Store {
        private Particle[] rows;
        private final Map<Integer, Integer> indexById;
        private long currentVersion;

        RowStore(List<Particle> input) {
            List<Particle> checked = checkedInput(input);
            rows = checked.toArray(Particle[]::new);

            Map<Integer, Integer> map = new HashMap<>();
            for (int i = 0; i < rows.length; i++) {
                map.put(rows[i].id(), i);
            }
            indexById = Map.copyOf(map);
        }

        @Override
        public synchronized void step(long ticks) {
            checkStepArguments(ticks, currentVersion);
            if (ticks == 0) return;

            Particle[] candidate = rows.clone();

            for (int i = 0; i < rows.length; i++) {
                Particle p = rows[i];
                if (!p.enabled()) continue;

                long nextX = Math.addExact(
                    p.x(),
                    Math.multiplyExact(p.vx(), ticks)
                );
                long nextY = Math.addExact(
                    p.y(),
                    Math.multiplyExact(p.vy(), ticks)
                );

                candidate[i] = new Particle(
                    p.id(),
                    nextX,
                    nextY,
                    p.vx(),
                    p.vy(),
                    p.enabled()
                );
            }

            // Chỉ công bố candidate sau khi tính hết.
            rows = candidate;
            currentVersion++;
        }

        @Override
        public synchronized Optional<Particle> find(int id) {
            requirePositiveId(id);
            Integer slot = indexById.get(id);

            return slot == null
                ? Optional.empty()
                : Optional.of(rows[slot]);
        }

        @Override
        public synchronized List<Particle> snapshot() {
            // Không trả array nội bộ mutable.
            return List.copyOf(Arrays.asList(rows));
        }

        @Override
        public synchronized Stats statistics() {
            long enabledCount = 0;
            long sumX = 0;
            long sumY = 0;

            for (Particle particle : rows) {
                if (particle.enabled()) {
                    enabledCount =
                        Math.addExact(enabledCount, 1);
                    sumX = Math.addExact(
                        sumX, particle.x()
                    );
                    sumY = Math.addExact(
                        sumY, particle.y()
                    );
                }
            }

            return new Stats(
                currentVersion,
                enabledCount,
                sumX,
                sumY
            );
        }

        @Override
        public synchronized long version() {
            return currentVersion;
        }
    }
```

### 12.1. So với oracle

- RowStore có `Map<Integer,Integer>` còn reference lookup tuyến tính.
- RowStore giữ mảng `Particle[]` thay vì `List<Particle>`.
- Khi step, RowStore clone mảng rồi thay các phần tử enabled.
- Mỗi read theo ID phải trả **đúng Particle với ID đó**.
- `snapshot` tạo list độc lập từ mảng để không lộ khả năng sửa array gốc.

Mặc dù layout khác, người dùng `Store` không thể phân biệt theo nội dung trả về nếu contract được giữ.

### 12.2. Điểm yếu nếu cập nhật ngay trên mảng cũ

Phản ví dụ:

```java
for (int i = 0; i < rows.length; i++) {
    rows[i] = computeNext(rows[i], ticks);
    // Nếu phần tử sau overflow thì phần trước đã bị ghi!
}
```

`synchronized` không giải quyết **partial commit sau exception**: không thread khác chen vào trong lúc method chạy, nhưng khi exception thoát khỏi method, trạng thái vẫn bị sửa nửa chừng.

Giải pháp của ví dụ là **compute vào candidate rồi commit**. Trong engine lớn, copy cả mảng có thể đắt; có thể dùng two-phase validate/apply, snapshot, command buffer hoặc chiến lược rollback có chứng minh đúng. Nhưng test vẫn phải kiểm tra **hợp đồng all-or-nothing** khi lỗi.

### 12.3. Bản sao snapshot không deep-copy tất cả object

Vì `Particle` immutable, `List.copyOf(Arrays.asList(rows))` cho phép dùng lại các giá trị Particle mà không lộ mutation. Nếu phần tử `Particle` chứa tham chiếu tới một buffer mutable, list copy vẫn giữ alias — test snapshot cũ sẽ cần được mở rộng.

## 13. ColumnStore: SoA với các cột phải đồng bộ theo vị trí

ColumnStore có các mảng `ids[]`, `x[]`, `y[]`, `vx[]`, `vy[]` và `enabled[]`. Nó dùng cùng interface `Store` nhưng representation có **nhiều bất biến hơn**:

\[
|ids|=|x|=|y|=|vx|=|vy|=|enabled|.
\]

Với mỗi `i`:

\[
indexById.get(ids[i])=i.
\]

Một cập nhật đúng phải giữ toàn bộ các cột liên kết với **cùng entity**.

```java
    private static final class ColumnStore implements Store {
        private final int[] ids;
        private long[] xs;
        private long[] ys;
        private final long[] vxs;
        private final long[] vys;
        private final boolean[] enabled;
        private final Map<Integer, Integer> indexById;
        private long currentVersion;

        ColumnStore(List<Particle> input) {
            List<Particle> checked = checkedInput(input);
            int size = checked.size();

            ids = new int[size];
            xs = new long[size];
            ys = new long[size];
            vxs = new long[size];
            vys = new long[size];
            enabled = new boolean[size];

            Map<Integer, Integer> map = new HashMap<>();
            for (int i = 0; i < size; i++) {
                Particle particle = checked.get(i);

                ids[i] = particle.id();
                xs[i] = particle.x();
                ys[i] = particle.y();
                vxs[i] = particle.vx();
                vys[i] = particle.vy();
                enabled[i] = particle.enabled();

                map.put(particle.id(), i);
            }
            indexById = Map.copyOf(map);
        }

        @Override
        public synchronized void step(long ticks) {
            checkStepArguments(ticks, currentVersion);
            if (ticks == 0) return;

            // Hai cột mutable được cập nhật theo candidate.
            long[] candidateX = xs.clone();
            long[] candidateY = ys.clone();

            for (int i = 0; i < ids.length; i++) {
                if (!enabled[i]) continue;

                long dx = Math.multiplyExact(
                    vxs[i], ticks
                );
                long dy = Math.multiplyExact(
                    vys[i], ticks
                );

                candidateX[i] = Math.addExact(
                    xs[i], dx
                );
                candidateY[i] = Math.addExact(
                    ys[i], dy
                );
            }

            // Commit dưới monitor sau toàn bộ validation.
            xs = candidateX;
            ys = candidateY;
            currentVersion++;
        }

        private Particle particleAt(int i) {
            return new Particle(
                ids[i],
                xs[i],
                ys[i],
                vxs[i],
                vys[i],
                enabled[i]
            );
        }

        @Override
        public synchronized Optional<Particle> find(int id) {
            requirePositiveId(id);
            Integer slot = indexById.get(id);

            if (slot == null) {
                return Optional.empty();
            }
            return Optional.of(particleAt(slot));
        }

        @Override
        public synchronized List<Particle> snapshot() {
            List<Particle> output =
                new ArrayList<>(ids.length);

            for (int i = 0; i < ids.length; i++) {
                output.add(particleAt(i));
            }
            return List.copyOf(output);
        }

        @Override
        public synchronized Stats statistics() {
            long count = 0;
            long sumX = 0;
            long sumY = 0;

            for (int i = 0; i < ids.length; i++) {
                if (!enabled[i]) continue;

                count = Math.addExact(count, 1L);
                sumX = Math.addExact(sumX, xs[i]);
                sumY = Math.addExact(sumY, ys[i]);
            }

            return new Stats(
                currentVersion, count, sumX, sumY
            );
        }

        @Override
        public synchronized long version() {
            return currentVersion;
        }
    }
```

### 13.1. Những điểm có thể sai trong code SoA

**Lỗi 1: Lệch index**

```java
// Phản ví dụ: đọc vận tốc của entity khác.
candidateX[i] = Math.addExact(
    xs[i],
    Math.multiplyExact(vxs[i + 1], ticks)
);
```

Một test chỉ so **tổng** có thể tình cờ bỏ sót nếu sai khác triệt tiêu. Phải kiểm tra **từng ID và từng field**.

**Lỗi 2: Bỏ quên trạng thái enabled**

```java
// Phản ví dụ: mọi entity đều được cập nhật, kể cả disabled.
candidateX[i] += vxs[i] * ticks;
```

Nó còn dùng phép cộng/nhân có thể overflow mà không báo. Golden ID=40 disabled với vận tốc khác 0 giúp phát hiện.

**Lỗi 3: Chỉ commit một cột trước khi fail**

```java
// Phản ví dụ:
xs = candidateX;
ys = computeYThatMayThrow(); // Lỗi => xs đã đổi!
```

Bản đúng phải **tính x và y đầy đủ trước**, sau đó công bố dưới một cơ chế owner/lock/snapshot nhất quán.

**Lỗi 4: Trả buffer nội bộ**

```java
// Phản ví dụ:
public long[] positionsX() {
    return xs;
}
```

Caller có thể sửa `xs` mà không qua contract, làm hỏng version và snapshot. Bài demo chỉ trả record `Particle` immutable.

### 13.2. Giới hạn của thiết kế copy-on-update

Mỗi lần `step`, ColumnStore clone hai cột vị trí: với vài triệu entity và frame rate cao, việc này **có thể quá đắt**. Ta dùng nó trong bài để biểu diễn all-or-nothing rõ ràng.

Một engine tối ưu thực có thể:

- Tạo kế hoạch cập nhật và kiểm tra overflow trước rồi ghi in-place dưới owner.
- Dùng double buffering và publish sau barrier.
- Chia theo chunk có version/ownership tường minh.
- Dùng transaction log và rollback có giới hạn.
- Dùng immutable snapshot/copy-on-write có chiến lược reuse.

Không thay đổi hợp đồng test khi tối ưu implementation; nếu một chiến lược không bảo đảm all-or-nothing, đó là **thay đổi semantics** phải được chấp nhận/phiên bản hóa, không phải chỉ thay mảng.

### 13.3. Đồng bộ và safe publication

Các phương thức public được `synchronized` trên cùng instance. Sau khi khởi tạo đúng và object được công bố an toàn cho các thread khác, reader đi qua API không quan sát trạng thái nửa commit.

Điều này **không** cho phép caller truy cập array bằng reflection/native alias rồi sửa ngoài monitor. Cũng không biến một collection nhiều Store thành transaction chung.

## 14. Bộ harness: một tập expected chạy qua cả ba store

Phần cuối của `LayoutContractDemo.java` chứa:

- Input fixture với thứ tự cố ý không tăng ID.
- Golden results sau `step(2)` và sau thêm `step(3)`.
- Test toàn bộ snapshot theo **thứ tự input**.
- So `Stats`, `find(ID)` và version.
- Snapshot cũ không đổi sau bước sau.
- `step(0)` và `step(-1)`.
- Duplicate ID và trạng thái giữ nguyên sau overflow giữa batch.

Đây là **contract test chạy không cần JUnit**; khi dùng sản phẩm, có thể chuyển assertions thành JUnit tests.

### 14.1. Hàm assert và helper expect exception

```java
    private static void require(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void equal(
        Object expected,
        Object actual,
        String message
    ) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                message
                + "\nExpected: " + expected
                + "\nActual:   " + actual
            );
        }
    }

    private static void expectException(
        Class<? extends RuntimeException> type,
        Runnable operation
    ) {
        try {
            operation.run();
        } catch (RuntimeException thrown) {
            if (type.isInstance(thrown)) {
                return;
            }
            throw new AssertionError(
                "Sai loại exception: " + thrown,
                thrown
            );
        }
        throw new AssertionError(
            "Thiếu exception: " + type.getSimpleName()
        );
    }

    private static Store createStore(
        String implementation,
        List<Particle> input
    ) {
        return switch (implementation) {
            case "reference" -> new ReferenceStore(input);
            case "row" -> new RowStore(input);
            case "column" -> new ColumnStore(input);
            default -> throw new IllegalArgumentException(
                "Store không hỗ trợ: " + implementation
            );
        };
    }
```

### 14.2. Fixture và kết quả tính tay độc lập

```java
    private static List<Particle> initialFixture() {
        return List.of(
            new Particle(30, 5, -2, 3, 0, true),
            new Particle(10, -10, 4, -2, 1, true),
            new Particle(40, 9, 9, 9, 9, false),
            new Particle(20, 0, 0, 0, 0, true)
        );
    }

    // Golden sau step(2), thứ tự giống fixture gốc.
    private static List<Particle> expectedAfterTwo() {
        return List.of(
            new Particle(30, 11, -2, 3, 0, true),
            new Particle(10, -14, 6, -2, 1, true),
            new Particle(40, 9, 9, 9, 9, false),
            new Particle(20, 0, 0, 0, 0, true)
        );
    }

    // Golden sau step(2) rồi step(3).
    private static List<Particle> expectedAfterFive() {
        return List.of(
            new Particle(30, 20, -2, 3, 0, true),
            new Particle(10, -20, 9, -2, 1, true),
            new Particle(40, 9, 9, 9, 9, false),
            new Particle(20, 0, 0, 0, 0, true)
        );
    }
```

Ở đây expected được **viết trực tiếp theo phép tính thủ công**, không gọi `ReferenceStore.step(...)` để tự sinh expected. Nếu tất cả implementation cùng mắc lỗi cập nhật disabled, ID=40 trong expected vẫn đứng yên.

### 14.3. Kiểm tra golden, errors và snapshots

```java
    private static void checkGolden(
        String name,
        Store store
    ) {
        List<Particle> initial = initialFixture();
        List<Particle> afterTwo = expectedAfterTwo();
        List<Particle> afterFive = expectedAfterFive();

        equal(initial, store.snapshot(),
            name + ": initial snapshot");
        equal(0L, store.version(),
            name + ": initial version");

        store.step(2);

        equal(afterTwo, store.snapshot(),
            name + ": after step(2)");
        equal(new Stats(1, 3, -3, 4),
            store.statistics(),
            name + ": statistics after step(2)");
        equal(1L, store.version(),
            name + ": version after step(2)");

        for (Particle expected : afterTwo) {
            equal(Optional.of(expected),
                store.find(expected.id()),
                name + ": find ID=" + expected.id());
        }

        equal(Optional.empty(), store.find(999),
            name + ": missing ID");

        List<Particle> oldSnapshot = store.snapshot();

        store.step(0);
        equal(1L, store.version(),
            name + ": step(0) không tăng version");
        equal(afterTwo, store.snapshot(),
            name + ": step(0) không thay state");

        expectException(
            IllegalArgumentException.class,
            () -> store.step(-1)
        );
        equal(afterTwo, store.snapshot(),
            name + ": invalid ticks không đổi state");
        equal(1L, store.version(),
            name + ": invalid ticks không đổi version");

        store.step(3);
        equal(afterFive, store.snapshot(),
            name + ": after step(2)+step(3)");
        equal(new Stats(2, 3, 0, 7),
            store.statistics(),
            name + ": statistics after step(5)");

        equal(afterTwo, oldSnapshot,
            name + ": snapshot cũ bị mutate");

        expectException(
            IllegalArgumentException.class,
            () -> store.find(0)
        );

        // API snapshot phải không sửa được qua List.
        expectException(
            UnsupportedOperationException.class,
            () -> store.snapshot().clear()
        );
    }
```

**Tại sao test cả `oldSnapshot`?** Một backend có thể trả kết quả đúng khi vừa tính xong nhưng giữ list chứa **live mutable references**; một bước cập nhật sau đó làm giá trị snapshot cũ thay đổi. Phải giữ snapshot trước rồi kiểm tra sau nhiều lệnh.

**Tại sao test invalid ticks trước bước tiếp theo?** Nếu lời gọi lỗi làm hỏng một phần state, expected sau đó sẽ chỉ ra sai lệch — nhưng test kiểm tra **ngay sau lỗi** giúp xác định lỗi đúng vị trí hơn.

### 14.4. Kiểm tra overflow, duplicate và store rỗng

```java
    private static void checkEdgeCases(String name) {
        // Một phần tử sẽ cập nhật được trước khi phần tử sau
        // bị overflow: dùng để phát hiện partial commit.
        List<Particle> dangerous = List.of(
            new Particle(1, 0, 0, 1, 1, true),
            new Particle(
                2, Long.MAX_VALUE, 0, 1, 0, true
            )
        );

        Store overflowStore = createStore(name, dangerous);
        List<Particle> before = overflowStore.snapshot();

        expectException(
            ArithmeticException.class,
            () -> overflowStore.step(1)
        );
        equal(before, overflowStore.snapshot(),
            name + ": overflow làm thay đổi một phần");
        equal(0L, overflowStore.version(),
            name + ": overflow vẫn tăng version");

        List<Particle> duplicate = List.of(
            new Particle(7, 1, 1, 0, 0, true),
            new Particle(7, 2, 2, 0, 0, true)
        );
        expectException(
            IllegalArgumentException.class,
            () -> createStore(name, duplicate)
        );

        Store empty = createStore(name, List.of());
        equal(List.of(), empty.snapshot(),
            name + ": empty snapshot");
        equal(new Stats(0, 0, 0, 0),
            empty.statistics(),
            name + ": empty statistics");

        empty.step(0);
        equal(0L, empty.version(),
            name + ": empty step(0)");

        empty.step(1);
        equal(1L, empty.version(),
            name + ": empty positive step commit");
        equal(new Stats(1, 0, 0, 0),
            empty.statistics(),
            name + ": empty after commit");

        Store sumOverflow = createStore(name, List.of(
            new Particle(
                1, Long.MAX_VALUE, 0, 0, 0, true
            ),
            new Particle(2, 1, 0, 0, 0, true)
        ));

        expectException(
            ArithmeticException.class,
            () -> sumOverflow.statistics()
        );
    }

    public static void main(String[] args) {
        for (String name : List.of(
            "reference", "row", "column"
        )) {
            Store store = createStore(
                name, initialFixture()
            );
            checkGolden(name, store);
            checkEdgeCases(name);
            System.out.println(name + ": PASS");
        }

        System.out.println(
            "All layout contract tests: PASS"
        );
    }
}
```

### 14.5. Chạy kiểm thử trên JDK 17+

Ghép các đoạn code từ mục 10–14 vào một file theo thứ tự, sử dụng những import đầu mục 10:

```bash
javac --release 17 LayoutContractDemo.java
java LayoutContractDemo
```

Khi mọi assertion đúng, chương trình dự kiến in:

```text
reference: PASS
row: PASS
column: PASS
All layout contract tests: PASS
```

**Phạm vi xác minh:** những dòng trên là **kết quả mong đợi**, không phải log từ lần biên dịch đã thực hiện trong bài. Không giả định ví dụ đã được chạy trên máy người đọc hay CI. Nếu code không compile trên JDK mục tiêu, phải sửa lỗi trước khi đưa vào test suite sản phẩm.

### 14.6. Vì sao test golden chưa phải full QA?

Bốn entity và vài bước xử lý giúp bắt nhiều lỗi điển hình, nhưng vẫn thiếu:

- Randomized traces và stress test số lượng lớn.
- Entity add/remove/swap-remove.
- Concurrency nhiều reader/writer.
- Serialization/backward compatibility.
- SIMD vector tails và masked loads.
- Ràng buộc của storage engine ngoài JVM.
- Performance/GC/load tests trên hardware thật.

Bộ golden là **điểm neo của tính đúng**, không phải tất cả bằng chứng cần thiết.

## 15. Differential testing trên nhiều input ngẫu nhiên có thể tái hiện

Golden fixtures giúp neo nghĩa của thuật toán, nhưng các bug index/capacity/tail có thể chỉ xuất hiện với một kích thước hoặc thứ tự cụ thể. **Differential testing** mở rộng bằng cách chạy cùng một chuỗi lệnh trên nhiều implementation rồi so kết quả quan sát được.

### 15.1. Sinh dữ liệu có giới hạn và seed cố định

Mẫu Java sau có thể **đặt bên trong `LayoutContractDemo` trước `main`**, thêm import `java.util.SplittableRandom` và gọi `runRandomDifferential(20261213L)` trong `main`. Đây là phần mở rộng tùy chọn cho demo, không phải tệp/command đã được thực thi.

```java
    private static void runRandomDifferential(long seed) {
        java.util.SplittableRandom random =
            new java.util.SplittableRandom(seed);

        for (int trial = 0; trial < 100; trial++) {
            int n = random.nextInt(0, 251);
            List<Particle> source = new ArrayList<>(n);

            for (int i = 0; i < n; i++) {
                source.add(new Particle(
                    101 + 13 * i, // ID thưa nhưng duy nhất.
                    random.nextLong(-10_000, 10_001),
                    random.nextLong(-10_000, 10_001),
                    random.nextLong(-20, 21),
                    random.nextLong(-20, 21),
                    random.nextBoolean()
                ));
            }

            Store reference = new ReferenceStore(source);
            Store rows = new RowStore(source);
            Store columns = new ColumnStore(source);

            for (int stepIndex = 0; stepIndex < 100;
                 stepIndex++) {
                long ticks = random.nextLong(0, 101);

                reference.step(ticks);
                rows.step(ticks);
                columns.step(ticks);

                equal(reference.snapshot(), rows.snapshot(),
                    "seed=" + seed + " trial=" + trial
                        + " step=" + stepIndex + " Row");
                equal(reference.snapshot(), columns.snapshot(),
                    "seed=" + seed + " trial=" + trial
                        + " step=" + stepIndex + " Column");

                equal(reference.statistics(), rows.statistics(),
                    "Row stats mismatch");
                equal(reference.statistics(), columns.statistics(),
                    "Column stats mismatch");

                equal(reference.version(), rows.version(),
                    "Row version mismatch");
                equal(reference.version(), columns.version(),
                    "Column version mismatch");
            }
        }
    }
```

**Vì sao test này có thể lặp lại?**

- Seed cố định.
- Miền giá trị đủ nhỏ để không tạo overflow bất ngờ trong 100 bước minh họa.
- ID được sinh duy nhất, không phụ thuộc thứ tự Map iteration.
- Dữ liệu và chuỗi `ticks` giống nhau cho cả ba backend.
- Sai khác được in kèm seed, trial và step để tái hiện.

**Nhưng:** chỉ chạy một seed cố định mãi mãi không khám phá hết không gian. CI có thể chạy một vài seed ổn định và thêm seed ngẫu nhiên trong các lượt fuzz/soak test; mỗi failure phải **lưu seed và chuỗi thao tác**.

### 15.2. Đừng chỉ sinh input “đẹp”

Generator trên cố ý giữ miền số nhỏ để kiểm tra update bình thường. Ngoài ra cần những generator chuyên biệt:

- Giá trị ở biên `Long.MAX_VALUE`/`Long.MIN_VALUE` để ép overflow.
- Dữ liệu trùng ID, null, missing.
- N ngay dưới/trên chunk size/SIMD width.
- enabled toàn false, toàn true hoặc xen kẽ.
- ID thưa/cực lớn nhưng vẫn hợp lệ.
- Sort order/physical layout khác nhau.
- Sequence create/remove/swap-remove với generation (nếu engine hỗ trợ).
- Group cardinality lớn, empty groups và duplicate values.

Một generator không tạo input invalid thì **không thể chứng minh chính sách lỗi** đúng.

### 15.3. Shrinking: thu nhỏ ca lỗi

Nếu một bộ kiểm thử tìm ra lỗi với 10.000 entity và 50 bước, input quá lớn để debug. Property-based frameworks có thể giúp **shrink**:

1. Giảm số entity nhưng vẫn tái hiện lỗi.
2. Giảm số bước trước failure.
3. Đưa giá trị gần 0 hoặc miền biên gây lỗi.
4. Giảm chiều sâu chunk/archetype.
5. Giữ seed và phiên bản generator trong báo cáo.

Ví dụ lỗi ban đầu “sai sau 8.192 entity, 37 tick” có thể thu nhỏ thành **9 entity với W=8 và một phần tử tail**, giúp thấy vòng lặp bỏ sót phần tử cuối.

Đừng bỏ qua failure khi generator thay đổi sau một lần refactor. Hãy lưu **minimal reproducer** thành regression test độc lập.

## 16. Metamorphic properties khi không muốn viết golden cho mọi trường hợp

Có thể thử tính chất được suy từ **đặc tả**, thay vì tính expected dài cho từng input.

### 16.1. Identity của step 0

\[
step(0,s)=s
\]

cả về snapshot, version và statistics theo contract ví dụ.

Test:

```java
var before = store.snapshot();
long versionBefore = store.version();
store.step(0);

equal(before, store.snapshot(), "step(0) thay data");
equal(versionBefore, store.version(),
      "step(0) thay version");
```

### 16.2. Composition property, với điều kiện rõ

Với enabled particles có vận tốc cố định và mọi phép toán hợp lệ:

\[
value(step(a+b,s))=
value(step(b,step(a,s))).
\]

Nhưng version **khác** giữa một commit và hai commit. Ngoài ra, nếu toán học dùng `long` exact với phép tính trung gian có overflow, hai chuỗi có thể có **điểm lỗi khác nhau** dù kết quả toán học cuối theo số nguyên vô hạn giống nhau. Chỉ áp property với miền tránh overflow ở mọi bước hoặc định nghĩa hành vi lỗi cụ thể.

### 16.3. Permutation invariance theo identity

Nếu thứ tự **không** ảnh hưởng tính toán và API quan sát theo ID:

1. Sinh input.
2. Hoán vị thứ tự input.
3. Tạo store khác.
4. Áp cùng chuỗi `step`.
5. So canonical theo ID.

Với `snapshot()` của ví dụ **hứa thứ tự khởi tạo**, hai danh sách output có thể khác thứ tự; relation hợp lệ chỉ so **mapping ID→Particle** hoặc thống kê, không ép list trực tiếp bằng nhau.

### 16.4. Tính chất không phụ thuộc chunking

Với phép toán độc lập theo entity:

- Chia input thành các chunk size 3, 8, 32.
- Áp cùng phép biến đổi trên từng chunk.
- Ghép lại theo contract output.
- So với xử lý tuần tự không chia chunk.

Cần kiểm tra chunk cuối không đầy và khi `N=0`. Với phép reduce, còn phải xét **tính kết hợp và overflow/float policy**.

### 16.5. Tính chất giữ nguyên disabled

Một entity có `enabled=false` phải giữ `x,y,vx,vy,enabled,id` qua bất kỳ số bước hợp lệ nào. Đây là property có phạm vi hẹp, dễ kiểm tra; nó phát hiện bug mà thống kê enabled có thể không nhìn thấy.

### 16.6. Tính chất conservation trong các hệ khác

Đối với mô hình phân phối số lượng hàng giữa các kho, tổng số lượng có thể được giữ nếu không có nhập/xuất:

\[
\sum_i inventory_i' = \sum_i inventory_i.
\]

Đó là **invariant nghiệp vụ** có giá trị hơn việc so output của hai layout. Nhưng chỉ áp khi mô hình/logic thực sự bảo toàn số lượng; không tự đưa conservation vào bài toán có thất thoát hoặc phí.

## 17. Mutation testing: một test suite mạnh phải bắt được lỗi cố ý

Một câu hỏi quan trọng: “Nếu thay sai một phép toán, test có đỏ không?”

Ví dụ tạo các mutation có chủ đích:

| Mutation | Bug mô phỏng | Test nên bắt |
|---|---|---|
| `i < N` → `i < N-1` | Bỏ phần tử cuối | Fixture cuối enabled, N=1/W±1 |
| `enabled[i]` → `true` | Cập nhật entity disabled | Golden ID=40 |
| `vxs[i]` → `vxs[i+1]` | Lệch cột | Golden theo ID, boundary |
| `+` → `-` ở x | Sai phép biến đổi | Golden x của ID=30/10 |
| `version++` ở `step(0)` | Sai no-op semantics | Golden version |
| Ghi `xs` trước tính `ys` | Partial commit | Overflow ở phần tử sau |
| Bỏ kiểm tra ID trùng | Mapping sai | Duplicate fixture |
| Bỏ `Math.addExact` | Overflow wrap | Overflow test |
| Trả live mutable view | Snapshot cũ đổi | Snapshot lifetime test |
| Bỏ một chunk tail | Lost rows | N=W±1, random N |
| Chuyển List thành Set | Mất duplicate row | Multiset/output contract tests |

**Mutation testing** có thể tự động thay những toán tử/dòng trong production code và đo tỷ lệ mutation bị test phát hiện. Nhưng “tỷ lệ mutation score cao” không bảo đảm mọi lỗi đã bị bắt; mutation không đại diện cho toàn bộ space lỗi thực, và một số mutation tương đương về hành vi không thể bị kill.

### 17.1. Mutation không được tự biến thành expected

Nếu một mutation khiến kết quả sai, test phải fail. Không “sửa” expected để chạy theo implementation biến đổi. Chỉ đổi golden khi **đặc tả nghiệp vụ thật sự đổi** và được review.

## 18. ECS: kiểm thử mapping ID, sparse set và thay đổi cấu trúc

Trong ECS, entity có thể được lưu trong:

- Sparse set ID→dense index.
- Archetype chứa các chunk với cùng tập component.
- SoA columns cho Position, Velocity, Health.
- Bộ đệm structural commands được commit ở cuối frame.

Các cấu trúc này có thể có thứ tự vật lý không ổn định. Vì vậy phải so **theo entity identity và component schema**, không theo index sau compaction.

### 18.1. Swap-remove là nguồn lỗi điển hình

Trước khi xóa B:

```text
denseIds:  [A, B, C, D]
posX:      [1, 2, 3, 4]
velX:      [5, 6, 7, 8]
index:     A→0, B→1, C→2, D→3
```

Xóa B bằng cách đưa D vào slot 1:

```text
denseIds:  [A, D, C]
posX:      [1, 4, 3]
velX:      [5, 8, 7]
index:     A→0, D→1, C→2
```

Nếu `posX` đã chuyển mà `velX` chưa, hệ thống có thể trả một entity D với vị trí đúng nhưng vận tốc của B. Nếu index của D còn trỏ slot 3, lookup có thể out-of-bounds.

### 18.2. Test cần thực hiện

Sau mỗi add/remove/move archetype:

1. Tập entity IDs bằng reference model.
2. Không ID trùng hoặc mất ngoài lệnh hợp lệ.
3. Mỗi ID có đúng component set và giá trị theo schema.
4. Lookup bằng ID/generation không trả nhầm entity.
5. Dense/sparse maps hai chiều nhất quán.
6. Không có entry vượt bounds hoặc tombstone bị quên.
7. Một handle cũ theo generation policy **không** trỏ nhầm entity mới.
8. Các iterator/view cũ bị invalidation hoặc giữ snapshot đúng hợp đồng.
9. Structural changes không xảy ra giữa một hệ đang iteration nếu scheduler cấm.

### 18.3. Structural command buffer

Ví dụ:

```text
Read phase:
    detect entities to remove
    emit Remove(id) commands

Barrier:
    validate and deduplicate commands

Commit phase:
    apply remove/swap mapping for all columns
    publish new component layout/version
```

Test không chỉ “số entity giảm một”. Phải so **component values của những entity còn lại**, nhất là entity bị chuyển slot cuối.

### 18.4. ID, handle và generation

Một `EntityHandle(slot,generation)` có thể vô hiệu khi slot được tái sử dụng. **Domain ID** như `OrderId` hoặc `PlayerId` có semantics khác. Test cần phân biệt:

- Handle tạm của ECS.
- Entity index nội bộ.
- Domain identity bền vững.
- Snapshot version.
- Trường hợp xóa và tạo lại cùng slot.

Bộ chuẩn theo ID không được dùng key chỉ có `slot` nếu slot có thể tái sử dụng.

## 19. SIMD và phần dư: test đúng từng lane trước khi đo tốc độ

Khi đổi một vòng scalar sang SIMD:

```text
N=19, W=8
Vector 1:  0..7
Vector 2:  8..15
Tail:     16..18
```

Đừng chỉ so một tổng cuối; nếu lane 17 bị ghi vào index 18 và một lane khác bị bỏ, phép tổng có thể tình cờ giống nhau.

### 19.1. Ma trận kích thước cần kiểm tra

Với vector width `W`, thử:

| N | Mục đích |
|---:|---|
| 0 | Không được đọc buffer |
| 1 | Scalar/short input |
| W−1 | Tail chỉ có W−1 phần tử |
| W | Một vector đầy |
| W+1 | Một vector + 1 tail |
| 2W−1 | Gần hai vector |
| 2W | Hai vector đầy |
| 2W+1 | Hai vector + tail |
| 3W+5 | Nhiều vòng + tail không tròn |

Nếu có loop unrolling theo `U` vectors, kiểm tra thêm `U×W-1`, `U×W` và `U×W+1`.

### 19.2. Guard vùng nhớ và masked load/store

Một kỹ thuật test C/C++ hoặc native buffer là đặt canary ở trước/sau vùng output:

```text
[GUARD][output values 0..N-1][GUARD]
```

Sau kernel, guard phải nguyên vẹn. Với Java primitive arrays, đọc/ghi out-of-bounds thường ném exception trước khi chạm vùng khác, nhưng test vẫn cần kiểm tra **không bỏ sót phần tử cuối** và phần tử sau `N` trong buffer có capacity lớn hơn logical length không bị đổi.

Khi dùng masked SIMD, phải kiểm tra mask lane còn hợp lệ. Không suy “mask store” tự bảo vệ những phép **load hoặc gather** khác không được mask.

### 19.3. Padding và dữ liệu giả

Nếu implementation cấp buffer được làm tròn lên bội `W`:

- Tách `logicalCount` khỏi `capacity`.
- Không đưa padding vào count/sum/serialization.
- Với reduction, padding zero có thể không vô hại cho mọi phép toán (min/max, NaN, product, strict ordered comparisons).
- Không giả định mọi padding đã được khởi tạo nếu allocator/runtime không bảo đảm.

Test phải so **đúng N phần tử logic** và kiểm tra phần dư, không cho implementation “được phép tính cả capacity”.

### 19.4. SIMD và số thực

Hai kernel scalar/SIMD có thể dùng FMA hoặc reduction order khác. Nếu yêu cầu bitwise same, test strict equality; nếu hợp đồng cho phép tolerance, dùng ngưỡng được thiết kế dựa trên phân tích sai số và miền dữ liệu.

**Không nâng tolerance cho tới khi test xanh** mà không biết lý do lệch.

## 20. Parallel/chunk layout: kiểm thử trạng thái cuối và lịch sử lỗi

Khi nhiều worker xử lý các chunk:

- Mỗi output slot phải có writer duy nhất hoặc giao thức reduce/atomic rõ.
- Chia chunk khác nhau không được làm mất/nhân đôi record.
- Đồng bộ ở barrier trước khi consumer đọc kết quả.
- Nếu một task lỗi, contract all-or-nothing cần staging/rollback.
- Snapshot và version cần nghĩa rõ.
- Không dùng thứ tự hoàn tất của worker như thứ tự input nếu API không cho phép.

### 20.1. Những thông số nên biến thiên

- Số worker: 1, 2, 4, 8 theo môi trường.
- Kích thước chunk: 1, 3, W, W+1, 1024, lớn hơn N.
- N không chia hết chunk.
- Phân bố workload đồng đều/heavy-tail.
- Fail ở chunk đầu, giữa và cuối.
- Worker bị hủy/timeout giữa pha compute và commit.
- Các tác vụ chia sẻ output/counter hot vs accumulator cục bộ.

Đừng đặt test chỉ trên nhiều thread rồi hy vọng race chắc chắn xảy ra. Stress test hữu ích, nhưng phải có **invariant rõ và kiểm thử deterministic theo lịch xen kẽ** khi khả thi.

### 20.2. Linearizability và snapshot consistency

Nếu `step` được công bố như một thao tác nguyên khối trên cùng Store, một lời gọi `statistics()` thực hiện trước hoặc sau commit có thể thấy **một trong hai trạng thái hợp lệ**, không được thấy tổng trộn nửa cũ/nửa mới.

Tuy nhiên nếu test gọi:

```java
List<Particle> s = store.snapshot();
long version = store.version();
```

trong khi thread khác đang cập nhật, hai lời gọi **riêng biệt** có thể quan sát hai version khác nhau dù từng lời gọi tự nó linearizable. Không được viết test mặc định rằng hai lời gọi này luôn thuộc **cùng thời điểm**.

Nếu consumer cần snapshot + version nguyên khối, API nên cung cấp một thao tác typed như:

```java
record VersionedSnapshot(
    long version,
    List<Particle> particles
) {}
```

và lấy cả hai dưới cùng lock/snapshot protocol. Đây là **gợi ý mở rộng interface**, không phải phương thức đã có trong `Store` demo.

### 20.3. Happens-before và visibility

Nếu worker ghi mảng rồi caller đọc ngay trước khi task hoàn tất, test có thể thấy dữ liệu cũ hoặc partial state. Completion barrier như `Future.get()` trong Java có các bảo đảm memory consistency phù hợp; hoặc dùng khóa, volatile publication, atomic references và các primitive đồng bộ đúng.

Đừng dùng `Thread.sleep(50)` như “đồng bộ đủ lâu”. Time delay không định nghĩa quan hệ happens-before.

### 20.4. False sharing là lỗi hiệu năng, không nhất thiết lỗi giá trị

Hai thread ghi các vị trí khác nhau trên cùng cache line có thể tạo contention dù kết quả vẫn đúng. Contract tests có thể PASS nhưng benchmark xấu. Đây là lý do tách **tính đúng** khỏi **đặc tính hiệu năng**: cùng output không có nghĩa mọi layout đều hiệu quả.

## 21. Serialization và schema: cùng dữ liệu không đồng nghĩa cùng bytes

Một backend có thể giữ dữ liệu trong `Particle[]`, backend khác trong cột primitive. Nếu kết quả công khai là JSON hoặc binary file, tính tương đương phải xét **schema và ý nghĩa**, không phải so trực tiếp bytes của biểu diễn nội bộ.

### 21.1. Canonical output ở ranh giới API

Ví dụ response JSON có contract:

```json
{
  "schemaVersion": 1,
  "particles": [
    {
      "id": 10,
      "x": -14,
      "y": 6,
      "vx": -2,
      "vy": 1,
      "enabled": true
    }
  ]
}
```

Khi so, phải quyết định:

- **JSON object key order** có nằm trong hợp đồng không? JSON object thông thường không yêu cầu thứ tự key có ý nghĩa.
- **Array element order** có nằm trong hợp đồng không? Trong ví dụ `snapshot()` có.
- Số nguyên có được serialize chính xác hay bị chuyển qua float với mất precision?
- Missing vs `null` có ý nghĩa khác nhau không?
- Schema version, default và unknown fields có chính sách gì?
- Chuỗi có normalization/case/encoding contract không?
- Tên trường, đơn vị và ID type có ổn định không?

Dùng một **typed DTO/schema adapter** để tách định dạng public khỏi `rows[]`/`xs[]`. Không serialize private storage layout rồi coi nó mặc nhiên là API.

### 21.2. Byte equality chỉ hợp lệ khi format canonical

Hai JSON có thể có các key theo thứ tự khác nhau nhưng cùng nội dung logic. Nếu test yêu cầu byte-for-byte equality, cần một định dạng canonical xác định key ordering, whitespace, encoding và number formatting.

Ngược lại, với một binary protocol có checksum/magic/version và wire canonicalization yêu cầu chính xác, **byte equality** có thể thuộc hợp đồng. Đừng chuẩn hóa quá mức tới mức một field sai bị xóa khỏi kết quả so.

### 21.3. Round-trip không tự chứng minh đúng schema

```text
encode_A(decode_A(bytes)) == bytes
```

không chứng minh decoder đúng. Encoder và decoder có thể cùng hiểu sai định dạng và vẫn round-trip. Cần:

- Golden bytes được tạo/kiểm chứng độc lập.
- Cross-implementation decoding.
- Invalid/truncated input tests.
- Schema evolution tests (reader cũ/writer mới và ngược lại nếu được hỗ trợ).
- Giới hạn bytes, nesting, length và checksum policy.

### 21.4. Projection và mất thông tin có chủ ý

Nếu một phép query chỉ trả `id, x, y`, nó không giữ `vx, vy, enabled`. Không so projected output với full snapshot một cách máy móc. Thay vào đó:

\[
project(fullExpected) = projectedActual.
\]

Nhưng trước khi projection, vẫn cần xác minh các field phục vụ **authorization, validation, identity và lọc** được xử lý đúng. Một projection bỏ `tenantId` có thể tạo kết quả sai quyền dù các tọa độ được so chính xác.

## 22. Storage row/column và truy vấn: so bag, NULL, group và snapshot

Khái niệm **bộ kết quả chuẩn** cũng áp dụng khi chuyển một truy vấn từ row-oriented database sang column-oriented storage hoặc tạo analytical read model.

### 22.1. Bản chuẩn phải ghi rõ SQL semantics

Giả sử ba đơn:

| id | country | status | amount_cents |
|---:|---|---|---:|
| 1 | VN | paid | 10 |
| 2 | VN | paid | NULL |
| 3 | VN | pending | 20 |

Query:

```sql
SELECT COUNT(*) AS row_count,
       COUNT(amount_cents) AS nonnull_count,
       SUM(amount_cents) AS sum_cents
FROM orders
WHERE country = 'VN';
```

Kết quả theo ngữ nghĩa SQL phổ biến:

```text
row_count     = 3
nonnull_count = 2
sum_cents     = 30
```

Một backend cột bỏ qua null bitmap rồi coi NULL là 0 có thể vẫn trả `SUM=30`, nhưng làm sai `COUNT(amount_cents)`. Vì thế chỉ test tổng là **không đủ**.

### 22.2. Không có ORDER BY thì sao?

Một truy vấn SQL không có `ORDER BY` thường không hứa thứ tự row output. Hai engine có thể trả thứ tự khác nhau. Khi đó:

- So **bag/multiset** các row, không sort rồi loại duplicate.
- Giữ số lượng row trùng và NULL đúng semantics.
- Nếu có `ORDER BY`, phải so thứ tự theo điều kiện/tie-break quy định.
- Nếu sắp theo một khóa không duy nhất, thứ tự giữa các row đồng hạng có thể không được xác định trừ khi thêm tie-break.

Đừng dùng `Set<Row>` làm oracle cho một query hợp lệ có duplicate rows.

### 22.3. Predicate và collation

Khi chuyển từ SQL engine sang vòng Java trên cột string, phép so:

```java
"VN".equals(country)
```

không tự tương đương với mọi collation SQL (case-insensitive, locale, Unicode normalization). Cũng phải xét timezone, kiểu timestamp, precision decimal và `NULL` ba giá trị.

Một phép benchmark đúng cần **cùng predicate semantics**; không chỉ cùng tên cột.

### 22.4. Snapshot version và replica lag

Một analytical replica có thể chậm hơn transactional source. So hai query tại hai thời điểm khác nhau không chứng minh layout sai. Cần:

- Ghi source offset/version/watermark.
- Chọn **cùng snapshot logic** hoặc áp cùng tập thay đổi.
- Định nghĩa eventual-consistency window nếu được phép.
- So aggregates và identity sau khi replica đã bắt kịp phiên bản yêu cầu.

Nếu query nghiệp vụ đòi read-after-write mà replica không đáp ứng, đó là **khác hợp đồng**, không được “tăng tolerance về thời gian” để bỏ qua.

## 23. Benchmark chỉ được chạy sau khi đạt tính đúng

Một lỗi đánh giá rất phổ biến:

> “ColumnStore chạy nhanh hơn RowStore 3 lần, vậy ta triển khai.”

Nếu ColumnStore bỏ sót tail, không kiểm tra overflow hoặc trả thiếu field, phép đo đang so **hai tác vụ khác nhau**.

### 23.1. Tách hai cổng kiểm tra

```mermaid
flowchart TD
    A["Implementations cùng contract"] --> B["Golden + property + differential tests"]
    B --> C{"Correctness PASS?"}
    C -->|Không| D["Sửa lỗi, không kết luận hiệu năng"]
    C -->|Có| E["Microbenchmarks + load tests"]
    E --> F["CPU / bytes / GC / memory / latency"]
    F --> G["Quyết định theo workload & SLA"]
```

Một backend chỉ được vào **vòng đánh giá hiệu năng** khi thỏa bộ contract tests phù hợp.

### 23.2. Đo cả thời gian chuyển đổi layout

Giả sử dữ liệu ban đầu là `List<Particle>`:

- RowStore tạo `Particle[]`.
- ColumnStore cấp phát và điền sáu mảng primitive.
- Nếu chỉ query một lần, conversion cost có thể lấn át lợi ích scan.
- Nếu query hàng nghìn lần, chi phí conversion có thể được amortize.

Mô hình đơn giản:

\[
T_{\mathrm{total}}
= T_{\mathrm{build}}
+ Q\cdot T_{\mathrm{query}}
+ U\cdot T_{\mathrm{update}}
+ T_{\mathrm{output}}
+ T_{\mathrm{GC}}.
\]

Ở đây \(Q,U\) là số lượt query/update; các thành phần có thể phụ thuộc nhau và không thực sự là hằng số.

### 23.3. Microbenchmark nào có ý nghĩa?

| Phép đo | Cần so cùng điều gì |
|---|---|
| `snapshot()` | Cùng số record, order và độ bất biến |
| `statistics()` | Cùng filter, numeric/overflow semantics |
| `find(id)` | Cùng tỷ lệ hit/miss, kiểu ID, index policy |
| `step(ticks)` | Cùng all-or-nothing, version và output |
| Build Store | Cùng input, validation và memory constraints |
| Serialize output | Cùng schema, fields, encoding |
| ECS remove | Cùng ID/component/generation invariants |
| SIMD transform | Cùng logical length, tails và numeric policy |
| Batch pipeline | Cùng count, errors, ownership và commit |
| Parallel processing | Cùng kết quả, resource limits, ordering |

### 23.4. Không đo bằng cách in kết quả mỗi iteration

```java
// Phản ví dụ benchmark:
long start = System.nanoTime();
for (int i = 0; i < 10_000; i++) {
    System.out.println(store.statistics());
}
long elapsed = System.nanoTime() - start;
```

Thời gian có thể bị chi phối bởi I/O terminal, synchronization và scheduling, không phải layout. Với JVM, nên dùng **JMH** cho microbenchmark và load test end-to-end cho production, có warm-up, nhiều forks và input đại diện.

### 23.5. Những chỉ số cần ghi

- Thời gian/op, throughput và độ phân tán kết quả.
- CPU cycles, cache misses, memory stalls và memory bandwidth khi công cụ cho phép.
- Allocation bytes/op, GC rate, pause và peak heap/RSS.
- Build/conversion time, memory peak khi chuyển đổi.
- Cache cold/warm và footprint lớn hơn RAM.
- p50/p95/p99 dưới workload nhiều request.
- Chênh lệch output/exception/version so với golden.
- Error rate, queue depth, write amplification nếu có storage.

Một layout có `statistics()` nhanh hơn nhưng khiến `find(id)` hoặc `step` chậm đến mức vi phạm SLA có thể không phải phương án tốt nhất.

### 23.6. Khác biệt giữa Java in-memory và DBMS

AoS/SoA Java giúp đo locality của primitive arrays so với object references. Nó **không mô phỏng đầy đủ** query engine row/column của database:

- DB có pages, index, WAL, MVCC và compression.
- Có storage I/O, network, buffer cache, optimizer và concurrency.
- Data layout không tự quyết định query plan.
- Một index phù hợp có thể nhanh hơn full column scan khi selectivity cao.

Nếu quyết định đổi database/Parquet engine, phải kiểm thử **DBMS và truy vấn thật**, không lấy microbenchmark Java làm bằng chứng cuối.

## 24. Khi nào expected là một khoảng chấp nhận thay vì một giá trị?

Đôi khi yêu cầu nghiệp vụ không cần bitwise determinism mà cần đáp ứng **ràng buộc định lượng**.

Ví dụ thuật toán xấp xỉ dự báo vị trí hoặc bộ lọc tín hiệu. Hợp đồng có thể ghi:

```text
abs(error_x) <= 0.001 meter
abs(error_y) <= 0.001 meter
latency <= budget
NaN/Infinity: forbidden
all IDs and counts: exact
```

Nhưng có những chi tiết quan trọng:

- Dung sai tính theo **đơn vị** và domain, không theo cảm tính.
- Count/ID/state-machine transitions thường phải **exact**, dù tọa độ gần đúng.
- Không thay đổi hàm phân loại ở biên threshold trừ khi policy đã cho phép.
- Dung sai một điểm không bảo đảm sai số toàn chuỗi theo thời gian.
- Kết quả giữa các core/compiler có thể khác khi dùng floating-point/FMA.
- Tích lũy sai số dài hạn cần test nhiều bước, không chỉ một tick.

### 24.1. Ví dụ sai số phá quyết định nhị phân

Một thực thể có khoảng cách tới ngưỡng đúng bằng 100,0000. Hai layout cho 99,9999 và 100,0001, đều gần nhau trong epsilon 0,001. Nhưng nếu logic collision là:

```text
collides = distance <= 100
```

thì chúng cho **hai quyết định nghiệp vụ khác nhau**. Test phải kiểm tra **cả khoảng sai số và quyết định collision**, không chỉ `nearlyEqual(distance)`.

### 24.2. Precision và overflow là hợp đồng, không phải tối ưu

Nếu một bản vectorized dùng float32 thay float64 hoặc dùng saturating addition thay exact integer addition, đó có thể là **thay đổi thuật toán/miền số**, không đơn thuần thay layout. Muốn áp dụng phải:

1. Định nghĩa chất lượng chấp nhận được.
2. Cập nhật đặc tả/version nếu cần.
3. Tạo golden/reference phù hợp.
4. Chạy regression và benchmark.
5. Chỉ công bố sau khi vượt qua các acceptance criteria.

## 25. CI, version hóa và chẩn đoán sai khác

### 25.1. Phân tầng pipeline kiểm thử

Một pipeline CI có thể làm:

1. **Build/type check** cho các implementation.
2. **Golden smoke**: vài fixture nhỏ, deterministic, chạy nhanh.
3. **Contract suite** cho mọi backend/adapter.
4. **Property/differential tests** với seed cố định, thời gian giới hạn.
5. **Regression fixtures** từ bug đã từng được tìm thấy.
6. **Serialization/schema compatibility**.
7. **Concurrency/model tests** chuyên biệt.
8. **Performance baseline** trên môi trường kiểm soát hoặc lịch chạy riêng.
9. **Production canary/observability** nếu migration ảnh hưởng storage thật.

Không cần chạy fuzz/benchmark 30 phút trên mỗi commit khi chi phí quá lớn; nhưng phải có lịch và điều kiện release rõ cho những kiểm thử sâu.

### 25.2. Mỗi failure cần một bản báo cáo có thể tái hiện

Một báo cáo hữu ích:

```text
Spec: movement-contract-v1
Implementation: ColumnStore
Seed: 20261213
Trial: 37
Operation index: 12
Command: step(3)
Entity ID: 1027
Field: x
Expected: -47
Actual: -44
Before state: (x=-50, vx=1, enabled=true)
After state: ...
N: 17
Chunk width: 8
JDK: 17.x
Relevant code revision: ...
```

Các giá trị **chỉ là báo cáo ví dụ**, không phải lỗi đã xảy ra. Điểm quan trọng là giữ đủ dữ liệu để một người khác chạy lại thất bại, không chỉ ghi “assert false”.

### 25.3. Test name cần mô tả hợp đồng

Thay vì:

```text
testStore1()
testStore2()
```

dùng:

```text
step_zero_does_not_increment_version
step_overflow_preserves_all_entities
snapshot_keeps_insertion_order
snapshot_is_immutable_across_updates
lookup_by_id_survives_dense_reordering
simd_tail_updates_exactly_logical_length
```

Tên test thể hiện **lý do thất bại**, giúp phát hiện khi ai đó vô tình sửa expected để chạy theo layout mới.

### 25.4. Release gate và rollback

Khi triển khai SoA/ECS optimized path:

- Bật feature flag ở tỷ lệ nhỏ nếu kiến trúc hỗ trợ.
- So golden/reference trong môi trường test.
- Có thể shadow-run hai đường trên một sample không có side effect hoặc có isolation.
- So output/metrics theo version và ID; không lấy hai snapshot khác thời điểm.
- Dừng rollout và rollback khi có mismatch hoặc tài nguyên vượt ngân sách.
- Lưu minimal reproducer mà không lộ dữ liệu nhạy cảm.

Không chạy hai đường production cùng tạo thanh toán/ghi DB để “đối chiếu” nếu không có cơ chế tránh double side effect.

## 26. Case study: chuyển Movement System từ object graph sang ECS chunks

### 26.1. Trước tối ưu

Một game server lưu:

```text
Map<EntityId, EntityObject>
  EntityObject:
    Position
    Velocity
    Health
    Inventory
    RenderingMetadata
```

Movement System chạy mỗi tick và chỉ cần Position/Velocity/Enabled. Profile cho thấy nhiều pointer chasing, GC hoặc cache misses ở đường quét.

### 26.2. Đề xuất mới

Lưu Position và Velocity thành các cột theo chunk:

```text
Chunk 0:
  entityIds[0..C)
  posX[0..C)    posY[0..C)
  velX[0..C)    velY[0..C)
  enabled[0..C)

Chunk 1:
  ...
```

Các chunk cho phép batch processing và có thể hỗ trợ SIMD nếu compiler/engine và semantics cho phép. Rendering/Inventory có thể được tách khỏi đường quét nóng.

### 26.3. Bộ chuẩn theo từng giai đoạn

**Giai đoạn 1 — Golden fixtures.** Xác nhận một vài entity có vị trí/vận tốc/disabled khác nhau; mọi chunk size và scalar/SIMD route phải tạo cùng giá trị.

**Giai đoạn 2 — Differential traces.** Sinh nhiều chuỗi spawn, move, disable, destroy theo policy; so reference model với ECS theo entity ID/generation.

**Giai đoạn 3 — Structural invariants.** Sau swap-remove và archetype move, kiểm tra mapping sparse↔dense, component alignment và entity membership.

**Giai đoạn 4 — Concurrency.** Kiểm tra scheduler không để hai system ghi Position trái phép, có barrier trước publication, không trả snapshot nửa frame.

**Giai đoạn 5 — Performance.** Đo frame time p95/p99, throughput, allocation, GC, bandwidth và ảnh hưởng tới các system khác.

### 26.4. Một sai lầm khó thấy

Một test chỉ kiểm tra:

```text
totalPosX_before == totalPosX_after
```

có thể PASS dù hai entity tráo Position: tổng không đổi nhưng gameplay sai. Hãy so **mapping entityId → component values**, không chỉ tổng hợp.

### 26.5. Tiêu chí chấp nhận

- Kết quả movement đúng theo ID trên golden, random và metamorphic tests.
- Bất kỳ entity nào không còn tồn tại không được trả lại qua stale handle.
- Không duplicate/missing entity sau structural changes.
- Query version/snapshot nhất quán.
- Fail/overflow policy không gây partial commit.
- SIMD tail/last chunk xử lý đủ đúng logical count.
- Có cải thiện hiệu năng trên workload thực với chi phí bộ nhớ/CPU được chấp nhận.

Nếu một layout mới nhanh nhưng không vượt bộ chuẩn, **không triển khai** chỉ vì số benchmark đẹp.

## 27. Các anti-pattern thường gặp khi đối chiếu layout

| Anti-pattern | Vì sao sai hoặc yếu | Cách cải thiện |
|---|---|---|
| Dùng optimized implementation sinh expected | Bug chung vẫn PASS | Golden tính tay/đặc tả độc lập |
| Chỉ so RowStore với ColumnStore | Hai bản có thể cùng sai | Thêm golden và invariants |
| Chỉ so tổng các giá trị | Sai mapping triệt tiêu nhau | So từng ID/field và count |
| Chuyển output sang `Set` trước khi so | Mất multiplicity và thứ tự | Dùng list, bag hoặc map theo contract |
| Sort snapshot dù API hứa order | Che regression thứ tự | So list trực tiếp |
| So vị trí slot thay vì ID | Compaction hợp lệ bị báo lỗi hoặc nhầm entity | Dùng domain identity/handle đúng |
| Đánh giá chỉ happy path | Bỏ lỗi boundary và overflow | N=0/1/W±1, invalid input, lỗi giữa batch |
| Chỉ kiểm tra exception class | Không phát hiện state đã bị ghi dở | So state/version trước và sau lỗi |
| Dùng `Math.abs(actual-expected) < 1` cho tiền | Che sai một cent | Exact integer/fixed-point policy |
| Dung sai float quá rộng | Che sai thuật toán | Precision spec và domain invariants |
| Coi record/list là deep immutable | Alias sửa snapshot cũ | Ownership/defensive copy test |
| Chỉ đo test đơn luồng | Không phát hiện race/visibility | Deterministic concurrency + stress |
| Dùng `Thread.sleep` làm barrier | Không tạo happens-before | Synchronization primitives đúng |
| Dùng input N chia hết W | Bỏ sót vector tail | Test quanh W và logical capacity |
| Dùng dữ liệu ID liên tiếp duy nhất | Không thấy sparse index lỗi | ID thưa, reorder, reuse |
| Auto-update golden khi test fail | Hợp thức hóa bug | Review diff theo spec version |
| Dùng hash duy nhất làm proof | Collision, không biết trường sai | So giá trị khi mismatch |
| Dùng một RNG seed rồi quên | Coverage hạn chế | Nhiều seed, lưu reproducer, shrinking |
| Test phụ thuộc implementation private fields | Refactor hợp lệ làm test hỏng | Contract API + test invariant riêng |
| Thêm backend mới rồi chỉ benchmark | Có thể nhanh vì làm thiếu việc | Correctness gate trước |
| So row và column từ hai snapshot khác nhau | Mismatch giả do data lag | Version/watermark và cùng input |
| Parse/serialize lại mà bỏ null/duplicate | Thay semantics dữ liệu | Schema + compatibility fixtures |
| Chạy shadow path có side effect thật | Có thể ghi/charge hai lần | Isolated read-only/shadow outputs |
| Coi microbenchmark là SLA production | Không xét GC/concurrency/I/O | Load test end-to-end |
| Thay expected khi compiler/CPU đổi | Có thể che precision regression | Rõ numeric contract và review |

### 27.1. Dấu hiệu test không đủ mạnh

Nếu bạn cố ý đưa một bug rõ ràng như “không cập nhật entity cuối” và mọi test vẫn PASS, vấn đề trước tiên là **test coverage**, không phải JIT hay compiler.

Một phép đánh giá hữu ích:

- Thay sai một toán tử ở phép biến đổi.
- Đảo một ID/slot.
- Bỏ qua một phần tử tail.
- Cắt bỏ một trường trong serialization.
- Làm version tăng sai.
- Ép overflow thành wrap.

Mỗi mutation cần có ít nhất một test phù hợp **phát hiện được**. Nếu không, bổ sung test trước khi tiến hành thêm tối ưu.

## 28. Bài tập thực hành

### Bài 1 — tính golden thủ công

Với fixture sau:

```text
ID=1: x=7, y=-3, vx=2, vy=1, enabled=true
ID=2: x=9, y=4,  vx=7, vy=7, enabled=false
ID=3: x=-2,y=5,  vx=-1,vy=0, enabled=true
```

**Yêu cầu:** tính `step(3)`, tạo bảng golden theo ID và thống kê chỉ các entity enabled.

**Gợi ý:** ID 1 → (13,0); ID 2 giữ (9,4); ID 3 → (−5,5). Enabled count=2, sumX=8, sumY=5.

### Bài 2 — so trực tiếp hay canonical?

Một API `snapshot()` hứa giữ insertion order, trong khi một API `allEntitiesAsSet()` không hứa thứ tự.

**Yêu cầu:** chọn comparator cho mỗi API, giải thích vì sao sort cả hai output có thể che bug.

**Gợi ý:** snapshot cần list equality; set có thể canonical theo ID sau khi bảo đảm uniqueness.

### Bài 3 — duplicate bị che bởi Map

Output A có `[(10, x=1), (20, x=2)]`; output B có `[(10, x=1), (10, x=1)]`.

**Yêu cầu:** chỉ ra lỗi khi convert hai output thành Map với last-wins rồi chỉ so giá trị hiện có. Đề xuất comparator phát hiện row thiếu/trùng.

**Gợi ý:** kiểm tra size, uniqueness và tập IDs trước khi so từng field.

### Bài 4 — update thất bại ở phần tử cuối

Store có hai entity enabled. Phần tử đầu cập nhật được, phần tử sau `x=Long.MAX_VALUE` và `vx=1`, `ticks=1`.

**Yêu cầu:** viết test kiểm tra exception, snapshot và version sau lỗi. Vì sao `synchronized` đơn thuần không đủ?

**Gợi ý:** mutation in-place trước khi ném lỗi vẫn còn lại sau khi method thoát.

### Bài 5 — snapshot lifecycle

Lấy `old = store.snapshot()`, thực hiện 10 lần `step(1)`, rồi kiểm tra `old`.

**Yêu cầu:** phát hiện một implementation trả live view qua mutable array/list như thế nào?

**Gợi ý:** so old với expected tại version cũ sau tất cả updates.

### Bài 6 — boolean disabled

Một implementation SoA cập nhật tất cả các vị trí bất kể `enabled`.

**Yêu cầu:** fixture có đặc điểm nào giúp phát hiện bug? Vì sao một entity disabled với velocity=0 là test yếu?

**Gợi ý:** cho disabled velocity khác 0 và kiểm tra ID/position.

### Bài 7 — vector tail

Giả sử W=8. Một kernel chỉ xử lý `(N/W)*W` phần tử và bỏ tail.

**Yêu cầu:** chọn ít nhất tám giá trị N để phát hiện. Làm thế nào dùng canary để kiểm tra store out-of-bounds?

**Gợi ý:** 0,1,7,8,9,15,16,17; guard vùng sau output, logical length khác capacity.

### Bài 8 — phép reduce không kết hợp

Một engine song song dùng `reduce(0, (a,b)->a-b)`.

**Yêu cầu:** giải thích vì sao kết quả theo chunk có thể khác xử lý tuần tự. Đề xuất test và phép gộp đúng.

**Gợi ý:** phép trừ không associative; nếu nghiệp vụ cần tổng, dùng addition với overflow policy.

### Bài 9 — float tolerance

Hai backend cho khoảng cách 99,9999 và 100,0001, ngưỡng collision là 100.

**Yêu cầu:** tại sao epsilon 0,001 chưa đủ chứng minh behavior tương đương? Phải kiểm tra thêm gì?

**Gợi ý:** quyết định `distance <= 100` có thể đổi.

### Bài 10 — cùng tổng nhưng sai identity

Sau một bước, hai entity đổi chỗ giá trị Position của nhau; tổng x vẫn như cũ.

**Yêu cầu:** thiết kế test phát hiện. Có thể dùng `Map<ID,Position>` làm oracle thế nào để không che duplicate?

**Gợi ý:** kiểm tra số lượng/ID unique trước khi xây Map, rồi so từng ID.

### Bài 11 — property phân tách bước

Với vận tốc cố định, xét `step(2)` rồi `step(3)` so với `step(5)`.

**Yêu cầu:** đại lượng nào nên bằng và đại lượng nào có thể khác theo contract của bài?

**Gợi ý:** Position/Velocity/Enabled bằng khi không overflow, nhưng version tăng hai lần vs một.

### Bài 12 — property hoán vị input

Cùng tập Particle nhưng thứ tự khởi tạo khác nhau.

**Yêu cầu:** so theo ID và thống kê thế nào mà không đánh đồng với yêu cầu `snapshot()` giữ insertion order?

**Gợi ý:** canonical theo ID cho property giá trị, nhưng test order riêng với từng input.

### Bài 13 — shrink một lỗi random

Một seed sinh N=3000, 70 bước và phát hiện ColumnStore sai ở tick cuối.

**Yêu cầu:** trình bày chiến lược giảm N, giảm trace và thu hẹp miền giá trị để tạo minimal reproducer.

**Gợi ý:** giữ bước lỗi, binary-search prefix hoặc delta-debugging, thử N quanh chunk boundary.

### Bài 14 — ECS swap-remove

`denseIds=[A,B,C,D]`, `posX=[1,2,3,4]`, `velX=[5,6,7,8]`. Xóa B bằng swap D.

**Yêu cầu:** viết expected cho tất cả mảng và index, kiểm tra stale handle.

**Gợi ý:** `denseIds=[A,D,C]`, `posX=[1,4,3]`, `velX=[5,8,7]`, index D→1.

### Bài 15 — batch all-or-nothing và ownership

Một worker đang ghi trực tiếp vào output array trong lúc worker khác đọc `snapshot()`.

**Yêu cầu:** đề xuất giao thức compute/commit/barrier và ba assertion về dữ liệu được công bố.

**Gợi ý:** stage trước, hoàn thành mọi task, validate, rồi publish version/snapshot dưới cơ chế đồng bộ.

### Bài 16 — SQL bag semantics

Query không có `ORDER BY` trả `[10,10,20]` từ row store và `[10,20,20]` từ column store.

**Yêu cầu:** `Set` comparator có phát hiện sai không? Tạo một multiset comparator thích hợp.

**Gợi ý:** frequency map 10→2,20→1 khác 10→1,20→2.

### Bài 17 — SQL NULL

Ba row có amount 10, NULL, 20.

**Yêu cầu:** xác định `SUM`, `COUNT(*)` và `COUNT(amount)`; nêu bug nếu SoA không giữ validity bitmap.

**Gợi ý:** 30,3,2. Cột amount chỉ chứa số mà không có null indicator là representation thiếu.

### Bài 18 — schema compatibility

Một backend serialize `amountCents` dưới dạng số nguyên, backend khác xuất `amount` dưới dạng double.

**Yêu cầu:** chỉ ra những lớp tương thích có thể bị phá và các test schema cần thiết.

**Gợi ý:** tên field, đơn vị, precision, nullability, consumer compatibility.

### Bài 19 — row replica vs column replica

Bản row source có version 900, column read model mới tới version 892.

**Yêu cầu:** có nên so kết quả trực tiếp và báo layout sai không? Thiết kế watermark/checkpoint test.

**Gợi ý:** phải căn cùng logical snapshot hoặc chờ replica bắt kịp, sau đó mới so.

### Bài 20 — microbenchmark công bằng

RowStore đo `find` cho 1 ID, ColumnStore đo `statistics` cho 1 triệu entity.

**Yêu cầu:** nêu ít nhất năm điều kiện benchmark cần giống nhau trước khi kết luận.

**Gợi ý:** cùng thao tác, input/size, kết quả, validation, cold/warm cache, build cost và concurrency.

### Bài 21 — kiểm thử mutation

Cố ý đổi `i < N` thành `i < N-1` trong vòng SoA. Một test chỉ dùng N=16 và W=8 có phát hiện không?

**Yêu cầu:** thiết kế test N và expected độc lập phát hiện phần tử cuối bị bỏ qua.

**Gợi ý:** N=1,7,8,9,17; cuối input enabled có velocity khác 0.

### Bài 22 — kiểm thử tại ranh giới nhóm dữ liệu

Một batch size=64, N=130. Engine xử lý hai batch đủ nhưng không flush phần dư cuối.

**Yêu cầu:** xác định kết quả thiếu bao nhiêu record, đề xuất test với nhiều N quanh bội 64.

**Gợi ý:** thiếu 2 record; thử N=0,1,63,64,65,127,128,129,130.

### Bài 23 — concurrency và version

Thread A gọi `snapshot()`, thread B cập nhật `step(1)`, sau đó A gọi `version()`.

**Yêu cầu:** vì sao không thể khẳng định hai kết quả của A cùng version dù mỗi method được `synchronized`?

**Gợi ý:** hai lời gọi tách biệt có thể nằm hai phía của commit; cần API VersionedSnapshot nguyên khối.

### Bài 24 — tài nguyên kiểm thử

Một test property tạo 100.000 entity, mỗi entity có 10 KiB metadata và giữ 100 snapshots cũ.

**Yêu cầu:** ước lượng payload giữ trong RAM nếu snapshots không chia sẻ gì, và đề xuất chiến lược kiểm thử giới hạn bộ nhớ.

**Gợi ý:** payload cực lớn (xấp xỉ 100 GB thập phân) nếu sao chép đầy đủ; dùng fixture nhỏ, chunk, giới hạn retained snapshots và test vòng đời.

### Bài 25 — golden sai ngay từ đầu

Reference, RowStore và ColumnStore đều trả cùng kết quả, nhưng một golden fixture tính tay cho biết một ID bị sai tọa độ.

**Yêu cầu:** quy trình điều tra nào chứng minh lỗi thuộc spec, reference hay mã dùng chung? Khi nào được cập nhật golden?

**Gợi ý:** xem công thức, expected độc lập, tối giản reproducer; chỉ đổi golden khi đặc tả được thay có chủ đích và review.

## 29. Checklist cho một bộ kết quả chuẩn đáng tin cậy

- [ ] Đã viết rõ đặc tả nghiệp vụ và đơn vị đo.
- [ ] Đã tách public API/hợp đồng khỏi physical storage/index.
- [ ] Đã có ít nhất một golden fixture nhỏ, **tính độc lập** với optimized code.
- [ ] Đã kiểm tra correctness của reference model bằng golden.
- [ ] Mọi backend nhận **cùng input và cùng operation trace**.
- [ ] Đã so ID, field, count, aggregates và lỗi theo contract.
- [ ] Đã định nghĩa thứ tự là bắt buộc hay tùy ý.
- [ ] Đã phân biệt list, set, multiset; không làm mất duplicate.
- [ ] Đã bảo vệ duplicate ID và mapping ID→slot.
- [ ] Đã so state và version **sau exception** để phát hiện partial commit.
- [ ] Đã test `step(0)`, no-op, invalid input và overflow.
- [ ] Đã test snapshot cũ không thay đổi sau update.
- [ ] Đã test N=0/1, N quanh vector width/chunk size và tail.
- [ ] Đã test disabled/enabled, velocity âm và dữ liệu biên.
- [ ] Đã test swap-remove, stale handle và generation nếu dùng ECS.
- [ ] Đã test atomicity/ownership, safe publication và scheduler nếu có concurrency.
- [ ] Đã định nghĩa numeric equality: exact/tolerance/bitwise, NaN/Infinity/signed zero.
- [ ] Đã kiểm tra serialized schema, nullability và version khi có I/O.
- [ ] Đã có randomized/differential tests với seed được lưu.
- [ ] Đã có metamorphic properties dựa trên đặc tả, không suy tùy tiện.
- [ ] Đã lưu minimal reproducer của những lỗi ngẫu nhiên.
- [ ] Đã thử mutation kiểm tra test có thể phát hiện lỗi được cố ý tạo.
- [ ] Đã phân tách reference/golden khỏi helper của optimized path khi cần tránh common-mode bugs.
- [ ] Đã bảo vệ tài nguyên test: N, memory, timeout, worker count và log không chứa dữ liệu nhạy cảm.
- [ ] Đã chạy correctness gate **trước** microbenchmark.
- [ ] Benchmark làm cùng việc, có tính build/convert/output khi phù hợp.
- [ ] Đã xem p95/p99, GC, cache, memory bandwidth và workload đồng thời.
- [ ] Khi đổi layout production, đã có feature flag/rollback hoặc chiến lược an toàn tương đương.
- [ ] Mọi thay đổi golden được review với lý do thuộc đặc tả/version.

## 30. Ghi nhớ

- **Đối chiếu layout là đối chiếu hợp đồng, không đối chiếu vị trí vật lý**. AoS, SoA, ECS, row/column storage hay SIMD có thể đặt bytes khác nhau nhưng phải giữ giá trị nghiệp vụ theo ID.
- **Golden fixture tính độc lập** ngăn cả reference và optimized implementation cùng sai mà differential test vẫn PASS.
- **Reference model ưu tiên rõ nghĩa**, kết hợp differential, property-based và metamorphic testing để bao phủ nhiều input/chuỗi lệnh hơn một ví dụ cố định.
- **Chuẩn hóa đúng mục đích**: so list trực tiếp nếu order có nghĩa; canonical theo ID hoặc multiset nếu order không có nghĩa nhưng multiplicity cần giữ.
- **Test cả lỗi và trạng thái sau lỗi**: overflow, duplicate, invalid input phải không gây partial commit khi contract đòi all-or-nothing.
- **Snapshot, version và ownership** là một phần tính đúng: giá trị hiện tại đúng nhưng snapshot cũ thay đổi vẫn là bug.
- **Lỗi layout thường nằm ở ranh giới**: ID→slot, swap-remove, chunk cuối, vector tail, padding, null bitmap, serialization và split/merge đồng thời.
- **Số thực cần chính sách so sánh có cơ sở**, không dùng epsilon để che thay đổi decision/threshold hay mất tiền.
- **Một bộ test tốt phải kill được bug điển hình**, không tự động cập nhật golden mỗi khi mã thay đổi.
- **Tối ưu chỉ có ý nghĩa sau correctness PASS**, rồi mới đánh giá CPU, bytes, allocation, memory, throughput và p99 với workload tương ứng.

Khi xây dựng phần mềm theo Data-Oriented Programming, hãy **cố định điều người dùng hệ thống có quyền quan sát** — dữ liệu theo ID, phép biến đổi, kết quả tổng hợp, lỗi, version và snapshot — rồi để representation phát triển phía sau hợp đồng ấy. Một bộ kết quả chuẩn rõ ràng, có oracle độc lập, kiểm thử các tình huống biên và báo cáo tái hiện được giúp bạn đổi từ object graph sang SoA, từ row sang column, từ scalar sang SIMD hoặc sang ECS chunks **mà không đánh đổi tính đúng để lấy hiệu năng**.
