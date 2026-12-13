# Kiểm thử dựa trên thuộc tính và sinh dữ liệu

Khi chuyển một hệ thống từ danh sách đối tượng sang các cột dữ liệu, từ một vòng lặp tuần tự sang nhiều worker, hoặc từ mô hình lưu trữ cũ sang bố trí ECS mới, câu hỏi quan trọng không chỉ là **“ví dụ này có chạy đúng không?”**. Câu hỏi bao quát hơn là: **“với mọi đầu vào hợp lệ mà hợp đồng cho phép, những tính chất nào bắt buộc vẫn đúng?”**.

Một bài kiểm thử có ví dụ cụ thể có thể xác nhận rằng ba bản ghi được chuyển sang SoA và đọc ngược lại đúng giá trị. Nhưng lỗi thật có thể chỉ xuất hiện khi tập rỗng, chỉ có một phần tử, nhiều ID trùng, thực thể bị xóa bằng swap-remove, số âm, dữ liệu được sắp lại hoặc hai bước xử lý hoàn thành theo thứ tự khác. **Kiểm thử dựa trên thuộc tính (property-based testing, PBT)** giải quyết một phần vấn đề bằng cách **mô tả quy luật cần đúng**, **sinh nhiều đầu vào** và **thu nhỏ phản ví dụ** khi quy luật bị vi phạm.

Bài thuộc chương **Kiểm thử** của module **DATA_ORIENTED_PROGRAMMING**. Theo định hướng của module, chúng ta đặt hợp đồng dữ liệu lên trước, giảm trạng thái biến đổi không kiểm soát, tách phép xử lý khỏi hình dạng biểu diễn, rồi cân nhắc locality, ECS, batching và SIMD theo số đo. PBT đặc biệt hữu ích để chứng minh rằng **tối ưu biểu diễn hoặc thứ tự xử lý không vô tình đổi ý nghĩa dữ liệu**. Dù vậy, PBT **không phải chứng minh hình thức**: vài nghìn trường hợp ngẫu nhiên không tương đương với kiểm tra toàn bộ không gian đầu vào.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **example-based testing**, PBT, fuzzing, property checking và kiểm chứng hình thức.
2. Chuyển một hợp đồng dữ liệu thành **invariant**, thuộc tính round-trip, luật đại số, quan hệ biến hình (metamorphic) và mô hình tham chiếu.
3. Thiết kế **generator** vừa tạo dữ liệu hợp lệ, vừa chủ động kiểm tra trường hợp sai hợp đồng.
4. Giải thích **seed, replay, shrinking, distribution, precondition** và vì sao generator tốt quan trọng không kém assertion.
5. Viết bộ sinh dữ liệu xác định và test runner TypeScript tối giản để tự thực hành.
6. Kiểm tra **AoS ↔ SoA**, hoán vị hàng, cập nhật cột, chia khoảng chỉ mục và tính tổng theo khóa.
7. Dùng **state-machine/model-based testing** cho cấu trúc thêm/xóa/tra cứu có index thay đổi.
8. Kiểm tra serialization, ID, null/missing, sai số floating-point, chạy theo lô và xử lý đồng thời.
9. Đánh giá **độ bao phủ có ý nghĩa** thay vì chỉ nhìn số lượng trường hợp sinh hoặc một tỷ lệ pass.
10. Lưu lại phản ví dụ tối thiểu và bổ sung regression test sau khi sửa lỗi.

## 2. Từ một ví dụ sang một thuộc tính

Kiểm thử theo ví dụ mô tả những điểm trong không gian đầu vào:

~~~typescript
// Ví dụ đơn lẻ, dễ đọc nhưng không bao quát nhiều tình huống.
const values = [2, 5, 9];
const result = values.map(x => x * 2);
if (JSON.stringify(result) !== JSON.stringify([4, 10, 18])) {
  throw new Error("Kết quả sai");
}
~~~

Một thuộc tính nói về **một tập đầu vào**:

> Với mọi mảng số nguyên an toàn được sinh trong miền đã quy định, nhân đôi từng phần tử **không đổi độ dài**, và phần tử ở vị trí `i` phải bằng hai lần phần tử đầu vào tại `i`, miễn kết quả vẫn thuộc miền số an toàn.

~~~text
Ví dụ:
  input = [2, 5, 9]       → output = [4, 10, 18]

Thuộc tính:
  for all xs trong miền hợp lệ:
      len(mapDouble(xs)) = len(xs)
      với mọi i: out[i] = 2 * xs[i]
~~~

Điểm thay đổi không nằm ở việc thay ba phần tử bằng ba nghìn phần tử. Chúng ta đã chuyển từ **một kết quả ghi nhớ sẵn** sang **quy luật có thể kiểm tra trên nhiều dữ liệu**.

### PBT hoạt động như thế nào?

~~~mermaid
flowchart TD
    A["Hợp đồng và thuộc tính"] --> B["Generator tạo đầu vào"]
    B --> C["Chạy hệ thống cần kiểm tra"]
    C --> D{"Thuộc tính có đúng?"}
    D -->|Đúng| E["Tiếp tục case / thống kê phân bố"]
    D -->|Sai hoặc exception| F["Lưu seed + case"]
    F --> G["Shrinker tìm phản ví dụ nhỏ hơn"]
    G --> H["Regression test và sửa lỗi"]
    E --> I["Kết quả sau số lượt đã chọn"]
~~~

**Sinh ngẫu nhiên không thay cho việc xác định expected behavior.** Generator tạo tình huống; property/oracle mới quyết định đúng sai. Nếu assertion chỉ kiểm tra “không ném exception”, test có thể bỏ qua lỗi mất ID hoặc hoán vị sai hai cột.

## 3. Năm nguồn thuộc tính trong thiết kế hướng dữ liệu

| Nguồn | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Bất biến (invariant)** | Điều gì phải luôn đúng? | Mọi cột SoA có cùng số hàng; ID duy nhất. |
| **Round-trip** | Chuyển đi rồi quay lại có giữ nghĩa không? | `decode(encode(snapshot)) ≡ snapshot`. |
| **Luật đại số** | Hai phép biến đổi có quan hệ nào? | Lọc theo `A AND B` tương đương lọc A rồi lọc B, khi predicate thuần. |
| **Metamorphic relation** | Thay đầu vào theo cách có kiểm soát thì đầu ra phải đổi thế nào? | Hoán vị hàng không đổi tổng theo ID. |
| **Reference/differential model** | Bản tối ưu có giống một mô hình độc lập, dễ tin hơn không? | Sparse set so với `Map<id,value>`. |

Ngoài ra, **state-machine testing** mô tả chuỗi thao tác và bất biến sau **mỗi bước**, thay vì chỉ kiểm tra kết quả cuối. Đây là công cụ rất quan trọng cho ECS, cache, collection và dữ liệu có ownership.

## 4. Xác định miền đầu vào trước khi sinh

Một thuộc tính tốt luôn có **miền áp dụng**. Ví dụ:

\[
\forall x\in D,\quad P(x).
\]

Nếu `D` là “mọi số JavaScript”, thì `NaN`, `Infinity`, `-0`, số vượt giới hạn nguyên an toàn và những giá trị không mong đợi có thể xuất hiện. Nếu hệ thống chỉ nhận **tọa độ hữu hạn** và **ID nguyên dương trong miền 32-bit**, phải ghi rõ:

~~~text
id: integer trong [1, 2^31 - 1]
x: finite binary64
vx: finite binary64
Không có hai phần tử cùng id.
~~~

**Hai nhóm test khác nhau:**

- **Valid input generation:** mọi dữ liệu sinh ra thỏa hợp đồng; hệ phải xử lý đúng.
- **Invalid input generation:** cố ý tạo lỗi cụ thể; boundary validator phải từ chối có kiểm soát.

Không nên sinh dữ liệu tùy ý rồi bỏ 99,99% case bằng một điều kiện `assume(valid(x))`. Test khi đó vừa chậm vừa khó biết đã chạm những vùng dữ liệu quan trọng hay chưa.

### Dựng dữ liệu hợp lệ theo cấu trúc

Muốn sinh danh sách ID duy nhất, cách tốt là tạo `[1,2,...,n]` rồi **hoán vị**, thay vì tạo ngẫu nhiên từng ID và liên tục loại case trùng. Muốn sinh ngày hợp lệ, tạo từ một instant đã kiểm soát, không ghép chuỗi ngày ngẫu nhiên rồi hi vọng parser chấp nhận.

## 5. Generator không chỉ là một hàm gọi `Math.random()`

Một generator có chất lượng cần thể hiện:

1. **Kiểu dữ liệu và miền hợp lệ**: không vô tình sinh trạng thái không có nghĩa.
2. **Phân bố**: không chỉ tạo những giá trị “trung bình”.
3. **Trường hợp biên**: rỗng, một phần tử, kích thước chunk ±1, giá trị nhỏ/lớn.
4. **Tương quan giữa trường**: `entityId` đồng bộ qua các cột; `end ≥ begin`; version liên hệ schema.
5. **Khả năng tái lập**: cùng seed và cấu hình tạo cùng một chuỗi case trong cùng implementation.
6. **Chi phí sinh**: không tạo hàng triệu object cho mỗi test nếu chỉ cần tìm lỗi logic.
7. **Khả năng thu nhỏ**: dữ liệu sinh nên có cách đưa về phản ví dụ dễ hiểu.

### Phân bố không cần hoàn toàn đều

Đối với kiểm thử, đôi khi ta **cố ý thiên lệch** về các trường hợp dễ phát hiện lỗi:

~~~text
Kích thước mảng:
  0, 1, 2, 31, 32, 33, 63, 64, 65, kích thước lớn

Giá trị:
  0, -1, 1, min/max hợp lệ, các giá trị ngẫu nhiên

Phân bố khóa:
  tất cả giống nhau, tất cả khác nhau, một hot key, gần đều
~~~

Với dữ liệu đã được chứng minh có miền hẹp, distribution tập trung ở biên thường hữu ích hơn việc sinh số thực ngẫu nhiên trải khắp vũ trụ floating-point.

## 6. Seed: tái tạo đúng lần kiểm thử bị lỗi

Để tái lập một phản ví dụ, cần lưu ít nhất:

- **Seed** của generator.
- **Phiên bản code generator/test framework**, vì thuật toán sinh có thể đổi.
- **Chỉ số case hoặc lộ trình replay** nếu runner dùng cùng state PRNG cho nhiều case.
- **Giá trị phản ví dụ đã thu nhỏ** dưới dạng fixture/regression test.
- Các tham số như số lần chạy, giới hạn kích thước và cấu hình runtime.

Hai máy dùng cùng seed nhưng **khác generator hoặc phiên bản runtime** không mặc nhiên sinh đúng cùng tập dữ liệu. Vì vậy **lưu trực tiếp phản ví dụ tối thiểu** vẫn quan trọng hơn chỉ lưu seed.

### Pseudorandom không phải random mật mã

Trong bài, chúng ta sẽ dùng PRNG nhỏ cho test xác định. Nó **không phù hợp sinh token, khóa bí mật hoặc ID bảo mật**. Chất lượng phân bố của generator kiểm thử cần được quan sát, không được suy ra từ tên “random”.

## 7. TypeScript: PRNG xác định cho bài thực hành

Các đoạn mã ở mục 7–19 có thể đặt nối tiếp vào **một tệp `property-demo.ts`**. Ví dụ dùng TypeScript và không phụ thuộc thư viện kiểm thử ngoài. Chúng nhằm minh họa các nguyên tắc; một thư viện PBT chuyên dụng thường có generator, shrinking và báo cáo coverage mạnh hơn.

~~~typescript
class Rng {
  private state: number;

  constructor(seed: number) {
    if (!Number.isSafeInteger(seed)) {
      throw new Error("Seed phải là số nguyên an toàn");
    }
    // Xorshift32 không được khởi tạo trạng thái 0.
    this.state = (seed >>> 0) || 0x9e3779b9;
  }

  nextU32(): number {
    let x = this.state;
    x ^= x << 13;
    x ^= x >>> 17;
    x ^= x << 5;
    this.state = x >>> 0;
    return this.state;
  }

  int(min: number, max: number): number {
    if (!Number.isSafeInteger(min) ||
        !Number.isSafeInteger(max) ||
        min > max || max - min + 1 > 1_000_000) {
      throw new Error("Khoảng sinh số không hợp lệ/quá lớn");
    }
    const width = max - min + 1;
    return min + (this.nextU32() % width);
  }

  shuffle<T>(values: readonly T[]): T[] {
    const out = [...values];
    for (let i = out.length - 1; i > 0; i--) {
      const j = this.int(0, i);
      [out[i], out[j]] = [out[j], out[i]];
    }
    return out;
  }
}

const rngExample = new Rng(12345);
console.log(rngExample.int(0, 10)); // Xác định với code + seed.
~~~

**Giới hạn:** phép lấy `nextU32() % width` có thể gây **modulo bias** khi `width` không chia hết `2^32`. Demo không dựa trên phân bố đồng đều hoàn hảo để chứng minh xác suất; một framework chuyên dụng nên dùng sampling phù hợp và cung cấp thống kê generator. `xorshift32` cũng không là PRNG mật mã.

Không dùng `Math.random()` trong property cần replay nếu không có cơ chế kiểm soát seed; `Math.random()` mặc định không công bố seed có thể điều khiển trong API chuẩn.

## 8. TypeScript: test runner tối giản và cách đọc kết quả

Ta viết một runner kiểm tra nhiều case, dừng ở case sai rồi thử **shrink** nếu được cung cấp. Thuộc tính trả về `true` khi đúng; trả `false` hoặc ném exception được xem là thất bại.

~~~typescript
type Generator<T> = (rng: Rng) => T;
type Property<T> = (value: T) => boolean;
type Shrinker<T> = (value: T) => readonly T[];

function violates<T>(property: Property<T>, value: T): boolean {
  try {
    return property(value) !== true;
  } catch {
    return true;
  }
}

function assertProperty<T>(
  name: string,
  seed: number,
  trials: number,
  generate: Generator<T>,
  property: Property<T>,
  shrink?: Shrinker<T>
): void {
  if (!Number.isSafeInteger(trials) || trials < 1) {
    throw new Error("trials phải dương");
  }
  const rng = new Rng(seed);

  for (let trial = 0; trial < trials; trial++) {
    const value = generate(rng);
    if (!violates(property, value)) continue;

    let counterexample = value;
    if (shrink !== undefined) {
      // Chỉ là shrinking tham lam, không phải tìm cực tiểu toàn cục.
      for (let attempt = 0; attempt < 200; attempt++) {
        const smaller = shrink(counterexample)
          .find(x => violates(property, x));
        if (smaller === undefined) break;
        counterexample = smaller;
      }
    }
    throw new Error(
      name + " FAILED; seed=" + seed +
      "; trial=" + trial +
      "; counterexample=" + JSON.stringify(counterexample)
    );
  }
  console.log(name + ": PASS, trials=" + trials);
}
~~~

**Giới hạn của runner giáo dục:**

- Nó không báo chi tiết exception gốc nếu property ném lỗi; framework chuyên dụng nên giữ stack trace và đường shrink.
- `JSON.stringify` không biểu diễn đầy đủ BigInt, `NaN`, `Infinity`, `-0`, typed arrays chia sẻ buffer hoặc đồ thị có vòng; fixture thật cần serializer phù hợp.
- Shrink được giới hạn 200 bước, chọn candidate đầu tiên vẫn gây lỗi; không bảo đảm tối thiểu tuyệt đối.
- Không hỗ trợ coverage classification, parallel runs, asynchronous properties hoặc timeout.
- Seed và cách chạy có thể tái lập **nếu code generator và thứ tự gọi không đổi**.

**Lưu ý:** một property thất bại có thể là **lỗi phần mềm**, **lỗi trong test oracle**, hoặc **generator vi phạm precondition**. Đừng sửa ngay thuật toán được test khi chưa phân loại nguyên nhân.

## 9. Shrinking: tìm lỗi nhỏ thay vì nhìn 10.000 phần tử

Một phản ví dụ có 600 event với 17 loại lệnh rất khó điều tra. Nếu có thể thu nhỏ thành:

~~~text
insert(id=7)
remove(id=7)
insert(id=9)
~~~

thì lỗi thường rõ ràng hơn. **Shrinking** cố tìm đầu vào **đơn giản hơn nhưng vẫn làm property sai**.

### Chiến lược shrink cho mảng

~~~typescript
function shrinkArrayChunks<T>(
  values: readonly T[]
): readonly (readonly T[])[] {
  if (values.length === 0) return [];
  const candidates: T[][] = [];

  let chunkSize = Math.ceil(values.length / 2);
  while (chunkSize >= 1) {
    for (let start = 0; start < values.length; start += chunkSize) {
      const end = Math.min(values.length, start + chunkSize);
      const candidate = [
        ...values.slice(0, start),
        ...values.slice(end)
      ];
      if (candidate.length < values.length) {
        candidates.push(candidate);
      }
    }
    chunkSize = Math.floor(chunkSize / 2);
  }
  return candidates;
}
~~~

Hàm trên thử **xóa những đoạn liên tiếp**. Nó không sửa giá trị từng phần tử; một shrinker tốt hơn có thể tiếp tục thu nhỏ số về 0, rút ngắn chuỗi, giảm số field và đơn giản hóa thao tác.

**Điều kiện bắt buộc:** shrinker phải giữ đúng miền dữ liệu mà property định kiểm tra. Nếu đang kiểm thử world có ID duy nhất, shrink bằng cách xóa phần tử vẫn giữ tính duy nhất; nhưng đổi một ID tùy tiện có thể tạo bản ghi trùng và biến lỗi của thuật toán thành lỗi của generator.

## 10. Case study: chuyển AoS sang SoA

Ta cần bảo toàn danh tính và giá trị khi chuyển:

~~~text
AoS:
  [{id: 2, x: 1.5, vx: 0.5},
   {id: 1, x: 4.0, vx: -1}]

SoA:
  ids = [2, 1]
  x   = [1.5, 4.0]
  vx  = [0.5, -1.0]
~~~

Các thuộc tính quan trọng:

1. Tất cả cột có **cùng độ dài**.
2. Mỗi row gồm các trường thuộc **cùng ID**.
3. Toàn bộ ID hợp lệ và **không trùng**.
4. Đọc lại từ SoA cho ra **đúng giá trị** của từng bản ghi.
5. Đổi thứ tự hàng đồng bộ không làm đổi trạng thái **theo ID**.
6. Các phép tính thuần trên AoS và SoA tương đương theo miền số đã công bố.

## 11. Mã TypeScript: hai biểu diễn và validator

~~~typescript
type Particle = Readonly<{
  id: number;
  x: number;
  vx: number;
}>;

type Columns = Readonly<{
  ids: Int32Array;
  x: Float64Array;
  vx: Float64Array;
}>;

function checkParticle(p: Particle): void {
  if (!Number.isSafeInteger(p.id) ||
      p.id <= 0 || p.id > 0x7fffffff ||
      !Number.isFinite(p.x) ||
      !Number.isFinite(p.vx)) {
    throw new Error("Particle có ID hoặc số không hợp lệ");
  }
}

function toColumns(rows: readonly Particle[]): Columns {
  const ids = new Int32Array(rows.length);
  const x = new Float64Array(rows.length);
  const vx = new Float64Array(rows.length);
  const seen = new Set<number>();

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    checkParticle(row);
    if (seen.has(row.id)) throw new Error("ID bị trùng");
    seen.add(row.id);

    ids[i] = row.id;
    x[i] = row.x;
    vx[i] = row.vx;
  }
  return { ids, x, vx };
}

function toRows(cols: Columns): Particle[] {
  const n = cols.ids.length;
  if (cols.x.length !== n || cols.vx.length !== n) {
    throw new Error("Số hàng của các cột không bằng nhau");
  }

  const rows: Particle[] = [];
  const seen = new Set<number>();
  for (let i = 0; i < n; i++) {
    const row = {
      id: cols.ids[i],
      x: cols.x[i],
      vx: cols.vx[i]
    };
    checkParticle(row);
    if (seen.has(row.id)) throw new Error("ID bị trùng");
    seen.add(row.id);
    rows.push(row);
  }
  return rows;
}
~~~

`Int32Array` ở đây chỉ dùng vì hợp đồng ID là nguyên dương **không vượt `2^31−1`**. Nếu ID nghiệp vụ là UUID hoặc 64-bit integer, đổi sang `Int32Array` có thể gây lỗi mất danh tính; phải chọn kiểu biểu diễn thích hợp thay vì ép hẹp để “tối ưu”.

Trong TypeScript, `Readonly<Columns>` chỉ làm các **field references** không được gán lại ở tầng kiểu. Bản thân typed arrays vẫn có thể bị ghi; muốn đồng thời an toàn cần ownership/snapshot ở mức runtime.

## 12. Generator tạo dữ liệu hợp lệ theo cấu trúc

Ta tạo số lượng nhỏ, ID duy nhất, giá trị số có độ chính xác biểu diễn tốt bằng các bội số của `1/4`:

~~~typescript
function genParticles(rng: Rng): readonly Particle[] {
  const n = rng.int(0, 35);
  const ids = rng.shuffle(
    Array.from({ length: n }, (_, i) => i + 1)
  );
  return ids.map(id => ({
    id,
    x: rng.int(-1000, 1000) / 4,
    vx: rng.int(-100, 100) / 4
  }));
}

function sameRows(
  a: readonly Particle[],
  b: readonly Particle[]
): boolean {
  return a.length === b.length &&
    a.every((p, i) =>
      p.id === b[i].id &&
      Object.is(p.x, b[i].x) &&
      Object.is(p.vx, b[i].vx)
    );
}

assertProperty(
  "AoS -> SoA -> AoS giữ nguyên thứ tự và giá trị",
  0x12345678,
  800,
  genParticles,
  rows => sameRows(rows, toRows(toColumns(rows))),
  shrinkArrayChunks
);
~~~

Đây là một **round-trip property**. Nó mạnh hơn một case cố định, nhưng vẫn có giới hạn: nếu hai hàm `toColumns` và `toRows` cùng mắc một lỗi bù trừ nhau, round-trip **có thể vẫn pass**. Cần thêm luật theo ID, mô hình độc lập hoặc golden examples.

### Shrinking có giúp không nếu lỗi liên quan ID cao?

Shrinker `shrinkArrayChunks` chỉ xóa hàng. Nếu một lỗi chỉ xảy ra khi ID rất lớn, việc rút ngắn danh sách không làm ID nhỏ hơn; một shrinker chuyên biệt nên thử giảm ID **mà vẫn duy trì uniqueness**. Do đó thiết kế shrinker phải phản ánh cấu trúc và miền hợp lệ.

## 13. Thuộc tính bất biến khi hoán vị hàng

Trong DOP và ECS, hàng vật lý có thể đổi do sort hoặc swap-remove. Nhưng nếu **tất cả cột được hoán vị cùng nhau**, trạng thái theo ID phải giữ nguyên.

~~~typescript
function canonicalById(rows: readonly Particle[]): string {
  return JSON.stringify(
    [...rows]
      .sort((a, b) => a.id - b.id)
      .map(p => [p.id, p.x, p.vx])
  );
}

assertProperty(
  "Thứ tự vật lý không đổi trạng thái theo ID",
  0x2468ace,
  600,
  genParticles,
  rows => {
    const reordered = [...rows].reverse();
    const left = toRows(toColumns(rows));
    const right = toRows(toColumns(reordered));
    return canonicalById(left) === canonicalById(right);
  },
  shrinkArrayChunks
);
~~~

**Vì sao canonicalById dùng được ở đây?** Generator sinh các số hữu hạn là bội số 1/4 và không tạo giá trị có ý nghĩa khác biệt về representation như `NaN` hay payload bits của số thực. Hàm `JSON.stringify` không phù hợp làm canonical equality tổng quát cho mọi giá trị floating-point hoặc BigInt.

### Biến hình cần điều kiện

“Hoán vị đầu vào không đổi kết quả” đúng với **một tập trạng thái theo ID** hoặc một phép tổng hợp có tính giao hoán phù hợp. Nó **không đúng** cho chuỗi event có thứ tự bắt buộc; ví dụ `Spawn → Damage → Despawn` không thể tự ý đảo thành `Despawn → Spawn → Damage`.

## 14. Thuộc tính tương đương phép xử lý theo biểu diễn

Một kernel chuyển động:

\[
x'_i=x_i+v_{x,i}\Delta t.
\]

Ta triển khai một phiên bản trên records, một phiên bản trên cột:

~~~typescript
function evolveRows(
  rows: readonly Particle[],
  dt: number
): readonly Particle[] {
  if (!Number.isFinite(dt)) throw new Error("dt không hữu hạn");
  return rows.map(p => ({
    id: p.id,
    x: p.x + p.vx * dt,
    vx: p.vx
  }));
}

function evolveColumns(
  source: Columns,
  dt: number
): Columns {
  if (!Number.isFinite(dt)) throw new Error("dt không hữu hạn");
  const x = new Float64Array(source.x.length);
  for (let i = 0; i < x.length; i++) {
    x[i] = source.x[i] + source.vx[i] * dt;
  }
  return {
    ids: source.ids.slice(),
    x,
    vx: source.vx.slice()
  };
}

type MotionCase = Readonly<{
  rows: readonly Particle[];
  dt: number;
}>;

function genMotionCase(rng: Rng): MotionCase {
  return {
    rows: genParticles(rng),
    dt: rng.int(-8, 8) / 4
  };
}

assertProperty(
  "Kết quả kernel AoS và SoA tương đương",
  0x31415926,
  1000,
  genMotionCase,
  ({ rows, dt }) => {
    const expected = evolveRows(rows, dt);
    const actual = toRows(evolveColumns(toColumns(rows), dt));
    return sameRows(expected, actual);
  },
  example => shrinkArrayChunks(example.rows)
    .map(rows => ({ rows, dt: example.dt }))
);
~~~

Ở ví dụ, hai kernel dùng cùng biểu thức số học và cùng kiểu binary64, nên ta có thể so `Object.is` trên giá trị hữu hạn trong miền generator. Nếu một kernel đổi phép tính sang `float32`, dùng SIMD với phép gộp khác thứ tự hoặc compiler dùng fused operations khác, **bitwise equality có thể không còn là hợp đồng đúng**; cần định nghĩa sai số chấp nhận được trước khi đổi assertion.

### Không nhầm “hai implementation giống nhau” với “kết quả đúng”

Nếu cả hai phiên bản cùng quên nhân `dt`, test tương đương vẫn pass. Vì vậy cần thêm những ví dụ có kết quả đã biết, ví dụ `x=2, vx=3, dt=0.5 → x'=3.5`, hoặc một mô hình tham chiếu độc lập.

## 15. Metamorphic testing: không cần biết trước mọi output

Đôi khi không có oracle tính nhanh kết quả chính xác cho một input lớn, nhưng ta biết **mối quan hệ giữa các lần chạy**.

Ví dụ với bộ lọc thuần:

\[
\operatorname{filter}_{A\land B}(X)
=\operatorname{filter}_B(\operatorname{filter}_A(X)).
\]

Trong TypeScript:

~~~typescript
function filterNonnegativeAndEven(
  values: readonly number[]
): number[] {
  return values.filter(x => x >= 0 && x % 2 === 0);
}

function filterInTwoSteps(
  values: readonly number[]
): number[] {
  return values.filter(x => x >= 0)
    .filter(x => x % 2 === 0);
}

assertProperty(
  "Kết hợp hai predicate thuần giữ kết quả",
  0xabcdef,
  700,
  rng => Array.from(
    { length: rng.int(0, 100) },
    () => rng.int(-100, 100)
  ),
  xs =>
    JSON.stringify(filterNonnegativeAndEven(xs)) ===
    JSON.stringify(filterInTwoSteps(xs)),
  shrinkArrayChunks
);
~~~

**Tiền đề:** predicate không có side effect, không thay đổi giá trị input và không phụ thuộc số lần gọi. Nếu một predicate cập nhật biến global, ghi log hay ném lỗi ở trường hợp nhất định, việc đẩy lọc qua những bước khác có thể thay đổi hành vi quan sát được.

### Một số quan hệ metamorphic hữu ích

| Phép xử lý | Quan hệ | Điều kiện |
| --- | --- | --- |
| Sort | `sort(sort(xs)) = sort(xs)` | Comparator xác định, nhất quán. |
| Filter | `filter(P, filter(P, xs)) = filter(P, xs)` | Predicate thuần và không phụ thuộc thời gian. |
| Chuẩn hóa ID | `normalize(normalize(x)) = normalize(x)` | Hàm chuẩn hóa idempotent theo hợp đồng. |
| Encode/decode | `decode(encode(x)) ≡ x` | Miền giá trị được format hỗ trợ. |
| Tổng nhóm | Hoán vị các hàng không đổi tổng. | Phép gộp độc lập thứ tự trong miền đã chọn. |
| Chia batch | Gộp kết quả các batch tương đương xử lý một lượt. | Phép merge đúng và không thiếu/trùng. |
| Reorder SoA | Trạng thái theo persistent ID không đổi. | Hoán vị tất cả cột đồng bộ. |

**Cẩn thận với số thực:** cộng floating-point không kết hợp chính xác dưới mọi cách nhóm, nên quan hệ “tổng bất biến với mọi hoán vị” chỉ đúng **tương đối** hoặc trong miền đặc biệt được chứng minh.

## 16. Sinh dữ liệu cho kiểm thử chia khoảng chỉ mục

Khi nhiều worker nhận các khoảng nửa mở `[begin,end)`, các bất biến quan trọng là:

1. `0 ≤ begin < end ≤ N` cho từng khoảng không rỗng.
2. Các khoảng **không giao nhau**.
3. Hợp các khoảng phủ **đúng `0..N−1`**.
4. Nếu muốn cân bằng số lượng, độ dài lớn nhất và nhỏ nhất chênh tối đa một.
5. Với `N=0`, kết quả có thể là danh sách khoảng rỗng, không cần worker.

~~~typescript
type Range = Readonly<{ begin: number; end: number }>;

function splitRanges(n: number, requestedWorkers: number): Range[] {
  if (!Number.isSafeInteger(n) || n < 0 ||
      !Number.isSafeInteger(requestedWorkers) ||
      requestedWorkers < 1) {
    throw new Error("Thông số chia khoảng không hợp lệ");
  }
  if (n === 0) return [];
  const k = Math.min(n, requestedWorkers);
  const base = Math.floor(n / k);
  const remainder = n % k;
  const ranges: Range[] = [];
  let cursor = 0;
  for (let worker = 0; worker < k; worker++) {
    const size = base + (worker < remainder ? 1 : 0);
    ranges.push({ begin: cursor, end: cursor + size });
    cursor += size;
  }
  return ranges;
}

function rangesCoverExactly(n: number, ranges: readonly Range[]): boolean {
  const seen = new Uint8Array(n);
  for (const { begin, end } of ranges) {
    if (!Number.isSafeInteger(begin) ||
        !Number.isSafeInteger(end) ||
        begin < 0 || end > n || begin >= end) return false;
    for (let i = begin; i < end; i++) {
      if (seen[i] !== 0) return false;
      seen[i] = 1;
    }
  }
  return seen.every(value => value === 1);
}

assertProperty(
  "Chia khoảng không thiếu/không trùng chỉ mục",
  0x11223344,
  1200,
  rng => ({ n: rng.int(0, 500), workers: rng.int(1, 32) }),
  ({ n, workers }) => {
    const ranges = splitRanges(n, workers);
    if (!rangesCoverExactly(n, ranges)) return false;
    if (ranges.length === 0) return n === 0;
    const sizes = ranges.map(r => r.end - r.begin);
    return Math.max(...sizes) - Math.min(...sizes) <= 1;
  }
);
~~~

Đây là cách test **hợp đồng phân vùng** mà không cần chạy thread thật. Khi dispatch sang worker, còn phải kiểm tra **kết quả đúng chỉ mục gốc, lỗi worker, commit và ownership**.

### Một property mạnh hơn về kết quả

Với mảng **số nguyên nhỏ**, tổng tuần tự phải bằng tổng các tổng cục bộ của mỗi khoảng, nếu cả hai đều không overflow. Không dùng property so tuyệt đối tổng float khi thay thứ tự cộng:

\[
\sum_{i=0}^{N-1}a_i
=\sum_{j=0}^{k-1}\sum_{i=b_j}^{e_j-1}a_i
\]

trong số học nguyên chính xác. Property này đồng thời có thể phát hiện **một chỉ mục được xử lý hai lần hoặc bị bỏ sót**.

## 17. Sinh chuỗi thao tác cho cấu trúc dữ liệu có mutation

Không phải mọi lỗi xuất hiện khi tạo cấu trúc xong rồi đọc. Nhiều lỗi chỉ xuất hiện sau **chuỗi thao tác**:

~~~text
put(A, 5)
put(B, 8)
remove(A)
put(C, 3)
remove(B)
put(A, 7)
~~~

Một ECS sparse-set/dense-store dùng **swap-remove** để xóa nhanh. Sau khi xóa A, hàng của entity cuối có thể chuyển chỗ. Nếu quên cập nhật `id → row`, tra cứu về sau sẽ trả giá trị sai.

### Mô hình tham chiếu đơn giản

Một `Map<id,value>` được dùng làm oracle vì nghĩa của `put/get/remove` dễ thấy hơn cấu trúc dense phức tạp. Đây là **model-based testing**: sinh thao tác, áp vào cả model và implementation, rồi đối chiếu sau mỗi bước.

## 18. TypeScript: dense store có swap-remove

~~~typescript
class DenseStore {
  private ids: number[] = [];
  private values: number[] = [];
  private rowById = new Map<number, number>();

  put(id: number, value: number): void {
    if (!Number.isSafeInteger(id) || id <= 0 ||
        !Number.isSafeInteger(value)) {
      throw new Error("Không hợp lệ");
    }
    const row = this.rowById.get(id);
    if (row !== undefined) {
      this.values[row] = value;
      return;
    }
    this.rowById.set(id, this.ids.length);
    this.ids.push(id);
    this.values.push(value);
  }

  get(id: number): number | undefined {
    const row = this.rowById.get(id);
    return row === undefined ? undefined : this.values[row];
  }

  remove(id: number): boolean {
    const row = this.rowById.get(id);
    if (row === undefined) return false;

    const last = this.ids.length - 1;
    if (row !== last) {
      const movedId = this.ids[last];
      this.ids[row] = movedId;
      this.values[row] = this.values[last];
      this.rowById.set(movedId, row);
    }

    this.ids.pop();
    this.values.pop();
    this.rowById.delete(id);
    return true;
  }

  get size(): number {
    return this.ids.length;
  }

  checkInternal(): void {
    if (this.ids.length !== this.values.length ||
        this.rowById.size !== this.ids.length) {
      throw new Error("Số hàng/index không đồng bộ");
    }
    for (let row = 0; row < this.ids.length; row++) {
      if (this.rowById.get(this.ids[row]) !== row) {
        throw new Error("Mapping id -> row bị lệch");
      }
    }
  }
}
~~~

Đây là mô hình **đơn luồng, synchronous**. Nó minh họa row identity, không có generation handle, lifecycle của component, truy cập đồng thời hoặc snapshot isolation như ECS đầy đủ.

## 19. Sinh thao tác và so với reference model

~~~typescript
type Operation =
  | Readonly<{ kind: "put"; id: number; value: number }>
  | Readonly<{ kind: "remove"; id: number }>;

function genOperations(rng: Rng): readonly Operation[] {
  const n = rng.int(0, 120);
  const ops: Operation[] = [];
  for (let i = 0; i < n; i++) {
    const id = rng.int(1, 12); // Cố ý lặp khóa để gặp update/delete.
    if (rng.int(0, 3) === 0) {
      ops.push({ kind: "remove", id });
    } else {
      ops.push({ kind: "put", id, value: rng.int(-50, 50) });
    }
  }
  return ops;
}

function storeMatchesModel(ops: readonly Operation[]): boolean {
  const model = new Map<number, number>();
  const store = new DenseStore();

  for (const op of ops) {
    if (op.kind === "put") {
      model.set(op.id, op.value);
      store.put(op.id, op.value);
    } else {
      const expectedRemoved = model.delete(op.id);
      const actualRemoved = store.remove(op.id);
      if (expectedRemoved !== actualRemoved) return false;
    }

    store.checkInternal();
    if (store.size !== model.size) return false;
    for (let id = 1; id <= 12; id++) {
      if (store.get(id) !== model.get(id)) return false;
    }
  }
  return true;
}

assertProperty(
  "Swap-remove và lookup giữ đúng model",
  0x3456789,
  1000,
  genOperations,
  storeMatchesModel,
  shrinkArrayChunks
);
~~~

**Tại sao miền ID chỉ 1–12?** Test chủ động tạo **va chạm khóa ở mức nghiệp vụ**: update cùng ID, xóa rồi thêm lại, xóa ID không tồn tại, liên tiếp xóa phần tử đầu/cuối. Nếu ID lấy ngẫu nhiên từ khoảng hàng tỷ giá trị, khả năng lặp lại cùng ID trong 120 thao tác rất thấp; test sẽ ít chạm logic khó.

### Mô hình có thể trở thành sai khi nào?

Nếu hợp đồng production phân biệt entity generation và handle cũ, `Map<id,value>` chưa đủ để kiểm chứng stale handles. Khi đó model phải lưu **generation và trạng thái tồn tại**, cùng rule xóa/tái sử dụng slot. PBT chỉ mạnh bằng mô hình ngữ nghĩa được cung cấp.

## 20. Kiểm thử serialization và đổi layout

Một yêu cầu thường gặp:

\[
\operatorname{decode}(\operatorname{encode}(S))\equiv S.
\]

Ký hiệu `≡` là **tương đương về ý nghĩa**, không nhất thiết bằng byte hoặc cùng thứ tự hàng vật lý.

Ví dụ một snapshot bền vững có thể sắp theo persistent ID:

~~~typescript
type WireV1 = Readonly<{
  schemaVersion: 1;
  entities: readonly Particle[];
}>;

function encodeSnapshot(rows: readonly Particle[]): string {
  // toColumns/toRows validate ID và giá trị trước khi mã hóa.
  const verified = toRows(toColumns(rows));
  const wire: WireV1 = {
    schemaVersion: 1,
    entities: [...verified].sort((a, b) => a.id - b.id)
  };
  return JSON.stringify(wire);
}

function decodeSnapshot(text: string): Particle[] {
  const raw: unknown = JSON.parse(text);
  if (typeof raw !== "object" || raw === null ||
      Array.isArray(raw)) {
    throw new Error("Snapshot không phải object");
  }
  const root = raw as Record<string, unknown>;
  if (root.schemaVersion !== 1 || !Array.isArray(root.entities) ||
      root.entities.length > 10_000) {
    throw new Error("Schema hoặc số hàng không hỗ trợ");
  }
  const rows = root.entities.map((value: unknown) => {
    if (typeof value !== "object" ||
        value === null || Array.isArray(value)) {
      throw new Error("Entity không hợp lệ");
    }
    const o = value as Record<string, unknown>;
    if (typeof o.id !== "number" ||
        typeof o.x !== "number" ||
        typeof o.vx !== "number") {
      throw new Error("Sai kiểu entity");
    }
    const row: Particle = { id: o.id, x: o.x, vx: o.vx };
    checkParticle(row);
    return row;
  });
  return toRows(toColumns(rows)); // Kiểm tra cả ID trùng.
}

assertProperty(
  "Round-trip snapshot bảo toàn trạng thái theo ID",
  0x55667788,
  650,
  genParticles,
  rows => {
    const restored = decodeSnapshot(encodeSnapshot(rows));
    return canonicalById(restored) === canonicalById(rows);
  },
  shrinkArrayChunks
);
~~~

**Giới hạn:** decoder minh họa có cận **số entity**, nhưng phải đặt **giới hạn byte, độ sâu và tài nguyên parse trước khi nhận toàn bộ input không tin cậy** trong hệ thực. Nó chưa phải thư viện serialization có threat model đầy đủ.

### Những thuộc tính bổ sung

- **Layout independence:** hoán vị hàng rồi encode phải ra cùng snapshot canonical.
- **Schema rejection:** version không hỗ trợ phải bị từ chối.
- **No silent coercion:** chuỗi `"3"` không được tự biến thành number `3` nếu schema không cho phép.
- **Uniqueness:** ID trùng phải bị từ chối ngay cả khi JSON hợp cú pháp.
- **Stable meaning:** đơn vị, timezone và ý nghĩa null phải được bảo toàn qua version.
- **Migration properties:** file V1 đã validate khi migrate sang V2 phải giữ những trường chung và chỉ thêm giá trị mặc định có ý nghĩa miền.

**Đừng chỉ kiểm tra `JSON.stringify(JSON.parse(text))`** rồi kết luận domain round-trip đúng. Cần đưa dữ liệu đi qua **adapter và validation của hệ thật**.

## 21. Kiểm thử miền dữ liệu không hợp lệ

Một generator valid chỉ chứng minh được hành vi trên miền hợp lệ được sinh. Boundary decoder còn phải từ chối:

~~~text
id = 0, -1, fractional, quá lớn
x = NaN, Infinity, -Infinity
vx = NaN
hai bản ghi cùng id
thiếu cột, mảng không cùng length
schemaVersion lạ, dữ liệu JSON bị cắt
giá trị string thay cho number
~~~

Ví dụ test rejection:

~~~typescript
function rejects(work: () => unknown): boolean {
  try {
    work();
    return false;
  } catch {
    return true;
  }
}

const invalidParticles: unknown[] = [
  { id: 0, x: 1, vx: 1 },
  { id: -1, x: 1, vx: 1 },
  { id: 1.5, x: 1, vx: 1 },
  { id: 1, x: Number.NaN, vx: 1 },
  { id: 1, x: Number.POSITIVE_INFINITY, vx: 1 },
  { id: 1, x: "1", vx: 1 }
];

for (const item of invalidParticles) {
  if (!rejects(() => toColumns([item as Particle]))) {
    throw new Error("Boundary chấp nhận dữ liệu sai");
  }
}

if (!rejects(() => toColumns([
    { id: 7, x: 1, vx: 1 },
    { id: 7, x: 2, vx: 2 }
  ]))) {
  throw new Error("Phải từ chối ID trùng");
}
~~~

**Cảnh báo TypeScript:** `as Particle` chỉ ép kiểu cho compiler, **không đổi giá trị lúc chạy**. Test invalid dùng type assertion có chủ đích để đưa dữ liệu sai tới runtime validator. Application không nên dùng assertion này làm cách bỏ qua kiểm tra schema.

### Sinh lỗi theo từng loại

Một chiến lược hiệu quả hơn “random JSON” đơn thuần:

1. Sinh một object hợp lệ.
2. Chọn đúng một ràng buộc cần phá.
3. Thay một trường hoặc thao tác cho thành lỗi có tên.
4. Kiểm tra decoder báo lỗi, và lỗi không làm thay đổi state đã commit.

Ví dụ sinh ID trùng từ một danh sách đã hợp lệ bằng cách copy một ID; sinh số không hữu hạn ở trường vị trí; hoặc cắt byte của file snapshot ở vị trí ngẫu nhiên.

Đây gọi là **mutation-based invalid input generation** (sinh dữ liệu sai bằng đột biến input); phân biệt với **mutation testing**, nơi ta cố ý tạo lỗi trong **implementation** để xem test suite có phát hiện không.

## 22. Generator không được làm mất phân bố trường hợp hiếm

Giả sử một phép xử lý chỉ lỗi khi:

~~~text
chunk size = 64
N = 65
phần tử thứ 65 có velocity âm
system xử lý tail sai
~~~

Nếu generator luôn chọn `N` trong khoảng 0–20, property chạy một triệu lần vẫn **không thể phát hiện lỗi**. Tăng số lượt mà không mở rộng miền sinh là vô ích.

Một chiến lược kết hợp:

| Nhóm | Các giá trị ưu tiên |
| --- | --- |
| Kích thước | 0, 1, 2, 31, 32, 33, 63, 64, 65, 127, 128, 129. |
| Giá trị số | 0, ±1, min/max hợp lệ, số rất gần biên. |
| Tần suất khóa | Duy nhất, một hot key, nhiều ID lặp, khóa được xóa rồi thêm. |
| Dữ liệu tùy chọn | Tất cả present, tất cả absent, null và missing phân biệt. |
| Phân vùng | 1 worker, nhiều worker hơn phần tử, số lẻ, task nặng không đều. |
| Kích thước buffer | 0, đúng cap, cap−1, cap+1, phần tử quá lớn. |
| Thứ tự hoàn thành | Tuần tự, đảo thứ tự, worker chậm, retry và hủy. |

**Gắn nhãn và đếm** số case theo từng nhóm giúp biết generator có thực sự chạm điều mình quan tâm hay không. 10.000 case có thể trông thuyết phục nhưng đều là “mảng 10 phần tử, giá trị dương”.

## 23. Điều kiện tiên quyết và tránh test “pass rỗng”

Ví dụ một property:

~~~text
Nếu mảng có ít nhất 2 phần tử và có giá trị âm,
thuật toán X phải giữ tổng bằng Y.
~~~

Nếu generator sinh 99,9% mảng rỗng hoặc toàn số dương, một test thực thi:

~~~typescript
if (xs.length < 2 || !xs.some(x => x < 0)) {
  return true; // Bỏ qua case.
}
~~~

có thể báo PASS dù gần như **không kiểm tra tính chất thực sự**.

Giải pháp:

- **Sinh trực tiếp** các case có ít nhất hai phần tử và một giá trị âm.
- Dùng `assume/precondition` có thống kê tỷ lệ loại và giới hạn số loại.
- Chia property thành nhiều property nhỏ với miền sinh riêng.
- Theo dõi distribution để xác minh không bị lệch nghiêm trọng.

**Không giảm validation** chỉ để tăng số case accepted: nếu miền có ràng buộc, generator phải thể hiện ràng buộc đó.

## 24. Kiểm thử dữ liệu theo khóa và phép tổng hợp

Một nghiệp vụ phổ biến là tính tổng theo khách hàng/ID. Với số nguyên nhỏ:

\[
\operatorname{sumByKey}(\operatorname{permute}(E))
=\operatorname{sumByKey}(E)
\]

về bản đồ tổng theo key, vì thứ tự đầu vào không thay đổi tổng số học nguyên khi không tràn.

~~~typescript
type Event = Readonly<{ key: string; amount: number }>;

function sumByKey(events: readonly Event[]): Map<string, number> {
  const result = new Map<string, number>();
  for (const e of events) {
    const next = (result.get(e.key) ?? 0) + e.amount;
    if (!Number.isSafeInteger(next)) {
      throw new Error("Tổng vượt miền nguyên an toàn");
    }
    result.set(e.key, next);
  }
  return result;
}

function normalizedTotals(m: ReadonlyMap<string, number>): string {
  return JSON.stringify(
    [...m.entries()].sort(([a], [b]) =>
      a < b ? -1 : a > b ? 1 : 0
    )
  );
}

function genEvents(rng: Rng): readonly Event[] {
  const n = rng.int(0, 100);
  return Array.from({ length: n }, () => ({
    key: "customer-" + rng.int(1, 8),
    amount: rng.int(-100, 100)
  }));
}

assertProperty(
  "Gộp số nguyên theo key không phụ thuộc thứ tự",
  0x10203040,
  700,
  genEvents,
  events =>
    normalizedTotals(sumByKey(events)) ===
    normalizedTotals(sumByKey([...events].reverse())),
  shrinkArrayChunks
);
~~~

**Tiền đề:** phép tổng hợp này là cộng số nguyên có kiểm tra miền; lượng tiền/số lượng tùy nghiệp vụ có thể không cho phép âm. Với event có side effect, tính số dư kèm **chặn không cho âm ở từng bước** sẽ phụ thuộc thứ tự; lúc đó property hoán vị **không đúng** và không nên dùng.

### Quan hệ batch/partition

Khi xử lý một danh sách event thành nhiều batch, tổng của mỗi key sau khi **merge tất cả partial maps** phải bằng tổng tuần tự nếu dữ liệu được phân **đủ và không trùng**. Các bug cần tìm:

- Một event bị bỏ tại ranh giới chunk.
- Một event được tính hai lần khi retry.
- Hash partition gửi cùng key tới nhiều owner và merge sai.
- Dùng thứ tự hoàn thành làm thứ tự log nghiệp vụ.

## 25. Số thực: “bằng nhau” cần định nghĩa hợp đồng

Trong IEEE 754, phép cộng số thực không kết hợp tuyệt đối:

~~~text
(1e16 + -1e16) + 1 = 1
(1e16 + 1) + -1e16 = 0
~~~

Vì vậy nếu chia một phép `SUM` sang nhiều worker rồi gộp khác thứ tự, property đòi **bitwise equal cho mọi float** có thể sai dù thuật toán hợp lệ trong miền **cho phép sai số**.

### Ba mức so sánh

1. **Exact/bitwise:** dùng khi hợp đồng yêu cầu, ví dụ integer an toàn hoặc một round-trip binary64 không chuyển kiểu.
2. **Sai số tuyệt đối:** phù hợp khi giá trị gần 0 và đã có ngân sách sai số.
3. **Sai số tương đối + tuyệt đối:** phù hợp khi miền giá trị rộng, có quy tắc xử lý các giá trị rất nhỏ.

~~~typescript
function nearlyEqual(
  a: number,
  b: number,
  absTol: number,
  relTol: number
): boolean {
  if (!Number.isFinite(a) || !Number.isFinite(b) ||
      absTol < 0 || relTol < 0 ||
      !Number.isFinite(absTol) || !Number.isFinite(relTol)) {
    return false;
  }
  const error = Math.abs(a - b);
  return error <= Math.max(
    absTol,
    relTol * Math.max(Math.abs(a), Math.abs(b))
  );
}
~~~

Không chọn `absTol=1e-6` hoặc `relTol=1e-5` như hằng số thần kỳ cho mọi ứng dụng. Cần căn cứ vào **đơn vị đo, số bước, miền giá trị, thuật toán và hậu quả khi sai số quá lớn**. Với tiền hoặc ID, thường phải dùng integer/decimal chính xác thay vì áp tolerance.

### `NaN`, `Infinity` và `-0`

- Nếu domain **cấm** `NaN`/`Infinity`, validator phải từ chối; property valid không sinh chúng, property invalid phải thử chúng.
- `Number.NaN === Number.NaN` là false. Không dùng comparator tùy tiện khi cần kiểm tra representation.
- `Object.is(-0, 0)` là false, trong khi `-0 === 0` là true. Nếu signed zero có ý nghĩa, serializer và equality phải giữ rõ điều đó.
- `Float32Array` có thể làm tròn giá trị từ binary64; round-trip phải so theo **hợp đồng sai số**, không mặc định exact.

## 26. Test quyền sở hữu và mutation isolation

Một lời hứa thường gặp của adapter:

> `toColumns(rows)` tạo buffer mới; thay đổi buffer kết quả **không được làm thay đổi các records gốc**.

Ta có thể kiểm tra:

~~~typescript
assertProperty(
  "Adapter không alias nguồn",
  0x6789abcd,
  600,
  genParticles,
  rows => {
    const before = rows.map(p => ({ ...p }));
    const cols = toColumns(rows);
    if (cols.x.length > 0) {
      cols.x[0] = cols.x[0] + 1000;
    }
    return sameRows(rows, before);
  },
  shrinkArrayChunks
);
~~~

Test này có thể phát hiện aliasing nếu adapter trả về một view chia sẻ với nguồn mutable có representation tương ứng. Nhưng **không chứng minh thread safety**: nếu nhiều worker dùng `SharedArrayBuffer`, cần mô hình ownership và đồng bộ thực; mutation isolation ở một luồng chưa đủ.

### Snapshot và dữ liệu cũ

Một property khác: tạo snapshot `S0`, áp update để thành `S1`, sau đó kiểm tra giá trị S0 **không bị thay đổi** nếu API hứa snapshot bất biến. Với ECS, structural changes không được làm iterator hay handle từ snapshot cũ vô tình trỏ sang entity khác.

Nếu API công bố in-place mutation là hợp lệ, property phải đổi sang **quy tắc quyền ghi** chứ không giả định mọi phiên bản cũ vẫn tồn tại.

## 27. Concurrency: property nào còn đúng khi đổi lịch chạy?

Một phép toán độc lập theo hàng có thể được chạy theo nhiều thứ tự; nếu mỗi worker **chỉ ghi vùng output riêng** và gộp theo chỉ mục gốc, kết quả nên không phụ thuộc lịch hoàn thành.

~~~text
Input [0..99]
  → Worker A [0..40)
  → Worker B [40..80)
  → Worker C [80..100)

Thứ tự hoàn thành:
  B, C, A  hoặc  A, B, C

Ghép theo [begin,end), không theo thời điểm finish.
~~~

### Các property nên kiểm tra

1. **Coverage:** mỗi index nhận đúng một kết quả.
2. **No overlap:** không hai worker cùng ghi một vùng nếu hợp đồng yêu cầu single writer.
3. **Order-independent merge:** khi kết quả riêng có vị trí gốc, tráo thứ tự trả về không đổi output.
4. **Version check:** kết quả từ snapshot cũ không được ghi đè state mới khi có ràng buộc version.
5. **Retry safety:** cùng task ID được retry không làm nhân đôi side effect khi giao thức cam kết idempotency.
6. **Cancellation cleanup:** permit/buffer được trả khi task bị hủy thực sự.
7. **Backpressure bounds:** số item và byte đang chờ không vượt cận được định nghĩa.

### Không dùng `Promise.all` làm bằng chứng CPU song song

`Promise.all` cho phép phối hợp nhiều Promise, nhưng **không tự tạo nhiều CPU thread** cho một hàm tính toán đồng bộ. Nếu kiểm tra race condition, cần harness thực sự sử dụng worker/thread/process hoặc scheduler có khả năng tạo interleavings, cùng instrumentation phù hợp.

PBT đơn luồng chỉ kiểm tra được **mô hình logic các lịch**. Data race do shared memory còn phụ thuộc runtime, memory model, atomic operations và thời điểm chạy thật.

## 28. Determinism, schedule generation và linearizability

Với một hệ xử lý đồng thời có state, ta cần phân biệt:

- **Deterministic replay:** cùng snapshot, log/seed và lịch/ordering đã quy định thì nhận cùng trạng thái cuối.
- **Serializability:** một tập transaction đồng thời có hiệu ứng tương đương một thứ tự tuần tự được phép.
- **Linearizability:** mỗi thao tác trông như xảy ra nguyên tử ở một thời điểm giữa lúc gọi và lúc trả lời, phù hợp real-time order.
- **Eventual consistency:** bản sao cuối cùng hội tụ theo những giả định mạng, retry và giao thức.

Không phải ứng dụng nào cũng cần tất cả. Một cache đọc gần đúng có thể có hợp đồng khác một hệ chuyển tiền.

### Sinh lịch thao tác

Ví dụ mô phỏng các lịch hợp lệ cho hai client:

~~~text
Client A: write(A,1) → read(A)
Client B: write(B,2) → read(B)
~~~

Các lịch có thể xen kẽ, nhưng vẫn phải giữ **thứ tự trong từng client**. Generator không nên tráo `read(A)` trước `write(A,1)` nếu đó không phải lịch có thể xảy ra trong hợp đồng.

Khi một phản ví dụ xuất hiện, shrinker cần rút ngắn **lịch vẫn hợp lệ**, không tạo ra lịch vi phạm ràng buộc happens-before từ đầu.

### Có thể kiểm tra linearizability bằng PBT không?

Có thể sinh nhiều lịch, ghi lịch sử invocation/response và chạy một checker đối chiếu với **mô hình tuần tự**. Nhưng không được gọi một test tự viết “tráo ngẫu nhiên các thao tác” là đã chứng minh linearizability. Checker phải xét các thứ tự phù hợp real-time constraints và semantics của operation.

## 29. Property cho cache, buffer pool và giới hạn bộ nhớ

Với một cache theo ngân sách, những invariant điển hình:

\[
0\le\text{usedBytes}\le\text{maxBytes},
\quad
0\le\text{entryCount}\le\text{maxEntries}.
\]

Sau mỗi thao tác ngẫu nhiên `put/get/remove/evict`:

- Bộ đếm bằng **tổng trọng lượng các mục đang giữ** theo cách tính đã công bố.
- Không có entry bị đếm hai lần khi update cùng key.
- Entry quá lớn bị từ chối đúng chính sách.
- `get` không trả dữ liệu đã bị eviction.
- Borrowed buffer không được cấp cho hai borrower cùng lúc.
- Release hai lần bị từ chối hoặc xử lý theo giao thức, không làm counter âm.
- Nếu `get` làm thay đổi LRU order, eviction sau đó phải phản ánh access order.

### Bộ nhớ logic khác RSS

Property `usedBytes <= maxBytes` chỉ chứng minh một **bộ đếm logical payload** theo cách tính của cache. Nó không chứng minh tiến trình có RSS dưới maxBytes; còn object headers, map entries, allocator, buffer tạm, JIT và các hệ thống khác.

PBT hữu ích để kiểm tra **cận logic**; load/stress testing và profiling cần thiết để xác nhận **cận bộ nhớ thực và latency**.

## 30. PBT và differential testing cho tối ưu DOP

Một phương pháp thực dụng khi refactor thuật toán:

~~~mermaid
flowchart LR
    A["Sinh dữ liệu hợp lệ"] --> B["Reference implementation dễ hiểu"]
    A --> C["Candidate AoS / SoA / SIMD / ECS"]
    B --> D["Normalize theo hợp đồng"]
    C --> E["Normalize theo hợp đồng"]
    D --> F{"So semantic results"}
    E --> F
    F -->|Khác| G["Shrink + regression"]
    F -->|Bằng| H["Benchmark riêng"]
~~~

**Reference implementation** ưu tiên tính đơn giản và rõ nghĩa, không nhất thiết nhanh. Candidate có thể tổ chức theo batch, SoA, vectorization hoặc tối ưu đa luồng.

### Tránh lỗi “cùng một bug ở hai nhánh”

Nếu reference và candidate cùng gọi một hàm sai để tính tiền, chúng có thể cùng trả kết quả sai. Nên kết hợp:

- **Golden examples** với expected do hợp đồng xác định độc lập.
- **Invariant** không phụ thuộc implementation.
- **Metamorphic properties** như idempotence hoặc reorder invariance trong miền phù hợp.
- **State-machine model** với cách biểu diễn đơn giản.
- **Differential comparison** giữa hai đường xử lý.

Không xem bất kỳ một phương pháp đơn lẻ nào là oracle tuyệt đối.

## 31. Property tốt có thể thất bại vì chính assertion sai

Một số assertion nguy hiểm:

| Assertion sai | Vấn đề | Phiên bản hợp lý hơn |
| --- | --- | --- |
| `result.length > 0` cho mọi input | Tập rỗng hợp lệ có kết quả rỗng. | Định nghĩa rõ quan hệ kích thước. |
| Mọi tổng float bằng nhau chính xác | Thứ tự cộng làm tròn khác. | Tolerance/thuật toán chính xác theo miền. |
| Đảo thứ tự log không đổi state | Event thường có thứ tự nghiệp vụ. | Chỉ thử các thao tác được chứng minh giao hoán. |
| `JSON.stringify(a) === JSON.stringify(b)` | Thứ tự key/row, `NaN`, BigInt, signed zero. | So giá trị miền hoặc canonicalization có đặc tả. |
| Sau `remove`, mọi row index cũ còn ổn định | Swap-remove cho phép thay vị trí. | Kiểm tra ID → value và mapping mới. |
| Không exception là đúng | Có thể mất/trùng bản ghi âm thầm. | Kiểm tra coverage, identity, totals và invariant. |
| Property pass 1.000 lần nghĩa là đúng với mọi input | Không gian đầu vào thường vô hạn. | Theo dõi miền/coverage, regression, review và kiểm chứng khác. |

Một property phải **có khả năng thất bại** khi implementation bị thay thành một phiên bản cố tình sai. Nếu thay hàm đang test bằng một stub trả mảng rỗng mà property vẫn pass, oracle quá yếu.

## 32. Mutation testing: kiểm tra độ nhạy của bộ property

**Mutation testing** cố ý sửa implementation, ví dụ:

~~~text
Vòng lặp đúng: i < end
Mutant:        i <= end

Phép lọc đúng: amount >= threshold
Mutant:        amount > threshold

Swap-remove đúng: update rowById[movedId]
Mutant:        bỏ cập nhật mapping
~~~

Một property suite tốt nên **phát hiện** những mutant có thể quan sát được. Nếu không phát hiện, ta cần hỏi:

- Generator có chạm `end`, phần tử tại ngưỡng hoặc xóa row không phải cuối không?
- Assertion có kiểm tra giá trị/ID sau thao tác hay chỉ kiểm tra không crash?
- Có một đoạn code khác sửa hộ hoặc che mất lỗi không?
- Mutant có thật sự làm thay đổi hành vi trên miền được cam kết không?

Mutation testing không thay thế PBT; nó giúp đo **độ nhạy của bộ test với những sai lầm cụ thể**.

## 33. Kỹ thuật đo độ bao phủ của generator

Chỉ số `trials=10.000` nói số case đã chạy, **không nói phân bố**. Nên ghi nhãn các nhóm:

~~~text
Input size:
  empty       5%
  singleton  10%
  small      40%
  chunk edge 30%
  large      15%

ID distribution:
  unique    45%
  hot key   30%
  reused    25%
~~~

Các tỷ lệ là **ví dụ thiết kế mục tiêu**, không phải số đo của generator ở mục 12. Muốn biết tỷ lệ thực phải ghi thống kê từ các case đã sinh.

### Những metrics có thể quan sát

- Tần suất mảng rỗng, một phần tử, nhiều phần tử.
- Phần trăm case chạm ranh giới batch/chunk.
- Tỷ lệ khóa lặp, xóa ID không tồn tại, update cùng ID.
- Số trường hợp vượt/đúng/dưới cap.
- Số case invalid theo từng loại lỗi.
- Phân vị kích thước input và thời gian xử lý.
- Số precondition bị loại, tỉ lệ shrink thành công.

**Code coverage** (branch/line coverage) hữu ích nhưng không đủ; 100% branch coverage có thể vẫn bỏ sót một tổ hợp dữ liệu gây lệch ID giữa hai cột.

## 34. Tối ưu thời gian chạy của bộ property mà không làm yếu test

PBT có thể tốn thời gian nếu mỗi case có hàng triệu phần tử hoặc gọi storage thật. Chiến lược hợp lý là chia tầng:

1. **Unit properties nhanh:** mảng nhỏ, một thread, hàng nghìn case, chạy mỗi lần commit.
2. **State-machine properties:** hàng trăm chuỗi thao tác, shrink sâu, chạy thường xuyên.
3. **Integration properties:** database/files/worker thật, số lượt ít hơn và dữ liệu có kiểm soát.
4. **Stress/soak:** tải lớn, phân bố production và runtime metrics, chạy theo lịch phù hợp.
5. **Regression fixtures:** phản ví dụ từng gây lỗi luôn chạy ở build thông thường.

### Kích thước lớn không phải lúc nào cũng có giá trị hơn

Lỗi off-by-one ở ranh giới chunk 64 thường được phát hiện với **65 phần tử**, không cần một triệu. Một test với 5 triệu phần tử có thể làm chậm CI và khó shrink, trong khi ít thông tin mới.

Ngược lại, fragmentation, OOM, GC, false sharing và contention thường chỉ lộ rõ dưới tải lớn/đa luồng; PBT quy mô nhỏ không thay thế benchmark và stress test.

### Kiểm soát tác dụng phụ của test

Generator cần có **giới hạn byte, số phần tử, độ sâu và thời gian**, nhất là khi fuzz input không tin cậy. Không cho một case rác cấp phát nhiều GiB hoặc tạo một Promise không bao giờ hoàn tất trong CI.

## 35. Quy trình xử lý một phản ví dụ

Khi test báo:

~~~text
Swap-remove model FAILED
seed=..., trial=...
counterexample=[
  {"kind":"put","id":2,"value":9},
  {"kind":"put","id":7,"value":4},
  {"kind":"remove","id":2},
  {"kind":"put","id":7,"value":8}
]
~~~

Quy trình nên làm:

1. **Replay nguyên trạng** bằng seed, trial và phiên bản code tương ứng.
2. **Đọc phản ví dụ đã shrink**, phân biệt lỗi ở generator/oracle/implementation.
3. **Diễn giải bất biến bị phá**: ID nào trỏ sai hàng, bộ đếm nào âm, snapshot nào bị mutate?
4. Tạo **regression test cố định** dùng phản ví dụ tối thiểu.
5. Sửa thuật toán, giữ nguyên property và regression.
6. Chạy lại các property với **seed cũ và seed khác** để tránh overfit một case.
7. Nếu thay hợp đồng có chủ đích, cập nhật spec và test đồng bộ; không âm thầm nới assertion.

**Đừng xóa seed hoặc tăng timeout để làm CI xanh** khi chưa biết lỗi thuộc kiểu nào. Một failure gián đoạn có thể là race, time dependence, tài nguyên chung hoặc generator không xác định; cần thu thập đúng bằng chứng.

## 36. Bài tập vận dụng

### Bài tập 1 — Từ ví dụ sang property

Một hàm `reverse(xs)` trả mảng đảo ngược. Viết ít nhất hai property và cho biết điều kiện về mutation.

**Gợi ý/đáp án:**

- `reverse(reverse(xs))` bằng `xs` theo thứ tự và giá trị.
- `reverse(xs).length = xs.length`.
- Nếu API hứa không sửa input, cần snapshot/copy để xác nhận `xs` không đổi sau lời gọi.

Lưu ý: hai lần reverse cùng có lỗi bù trừ có thể pass; thêm ví dụ cố định và so đầu/cuối khi mảng không rỗng.

### Bài tập 2 — Generator ID duy nhất

Hãy tạo một generator cho 0–100 entity có ID nguyên dương không trùng, vị trí trong [-100,100], với tỷ lệ case rỗng và singleton được đặt chủ đích.

**Định hướng:** Chọn `n` trước, sinh ID từ một dãy duy nhất và hoán vị; sinh tọa độ theo miền. Không sinh ID ngẫu nhiên rồi bỏ phần lớn case trùng.

### Bài tập 3 — Phản ví dụ tối thiểu cho partition

Một hàm chia khoảng trả `[0,3)` và `[2,5)`. Property nào thất bại?

**Đáp án:** **Không chồng lấn**: chỉ mục 2 được cấp cho hai khoảng. Với một input đủ ngắn, shrinker nên tìm được tập/ranges nhỏ nhất vẫn gây duplicate.

### Bài tập 4 — Swap-remove

Trong `DenseStore.remove`, hãy cố ý bỏ dòng cập nhật `rowById.set(movedId, row)`. Chạy property model-based và mô tả một chuỗi thao tác gây lỗi.

**Định hướng:** Thêm A rồi B, xóa A khi A không phải row cuối. B được chuyển về hàng của A, nhưng map của B còn trỏ sang hàng cũ.

### Bài tập 5 — SoA và ID bị lệch

Một hàm sort chỉ sắp `ids[]` mà quên hoán vị `x[]/vx[]`. Property nào phát hiện, property nào có thể bỏ sót?

**Định hướng:** Property so **trạng thái theo ID** phát hiện. Property chỉ kiểm tra cột dài bằng nhau hoặc mọi giá trị hữu hạn có thể pass.

### Bài tập 6 — Round-trip qua float32

Một serializer lưu tọa độ `float64` vào `float32`. Có nên đòi `decode(encode(x)) === x` cho mọi số thực hữu hạn?

**Đáp án:** Không, vì có làm tròn. Cần miền/sai số được công bố; vẫn phải test `NaN/Infinity` theo chính sách và các giá trị gần overflow/underflow.

### Bài tập 7 — Hoán vị event log

Log chứa `Spawn(A)`, `Damage(A,10)`, `Despawn(A)`. Có thể dùng property “mọi hoán vị log cho cùng trạng thái cuối” không?

**Đáp án:** Không. Thứ tự có thể quyết định lệnh nào hợp lệ hoặc tác dụng phụ nào xảy ra. Chỉ dùng quan hệ hoán vị cho các phép thật sự độc lập/giao hoán.

### Bài tập 8 — Sinh dữ liệu invalid có chủ đích

Viết generator cho những record `Position{x,y}` hợp lệ rồi tạo một lỗi duy nhất trong mỗi case: thiếu `x`, `x=NaN`, `y="2"` hoặc thêm một field không được schema cho phép.

**Định hướng:** Mỗi loại lỗi có nhãn. Reader phải từ chối **nếu schema quy định từ chối unknown fields**; nếu schema cho phép bỏ qua field lạ, trường hợp thứ tư không phải invalid và property phải phản ánh hợp đồng.

### Bài tập 9 — Nhận diện property yếu

Một test PBT chỉ viết:

~~~typescript
assertProperty(
  "sort works",
  42,
  1000,
  rng => Array.from(
    { length: rng.int(0, 50) },
    () => rng.int(-10, 10)
  ),
  xs => xs.slice().sort((a, b) => a - b).length === xs.length
);
~~~

**Câu hỏi:** Nó bỏ qua điều gì?

**Đáp án:** Không kiểm tra thứ tự tăng dần, không kiểm tra **đa tập phần tử được bảo toàn**, không kiểm tra tính bất biến của input; thậm chí một hàm sort trả mảng cùng độ dài nhưng toàn số 0 vẫn pass.

### Bài tập 10 — Shrinking theo nghiệp vụ

Một lỗi xảy ra khi hai sự kiện có cùng `accountId` và thứ tự `withdraw → deposit` làm số dư tạm âm. Vì sao shrinker không thể tự do xóa/reorder mọi event?

**Định hướng:** Phải giữ ràng buộc của generator và ngữ nghĩa lịch sử event; có thể rút ngắn số event hoặc giảm số tiền nhưng không tạo ra lịch vô nghĩa hoặc đổi kết quả kiểm tra một cách không hợp lệ.

### Bài tập 11 — Cache logical cap

Một cache có `maxPayloadBytes=100` và cập nhật entry A từ 30 lên 90 byte, còn B đang 20 byte. Property nào cần kiểm tra?

**Định hướng:** Sau update/eviction, tổng trọng lượng các entry hiện có không vượt 100 và bằng counter; không tính A hai lần. Chính sách eviction/admission phải được xác định để expected result là chính xác.

### Bài tập 12 — Top-K và tie-break

Một hệ xuất 5 khách hàng có tổng chi tiêu cao nhất, nhưng nhiều khách hàng cùng tổng. Hãy đề xuất generator và property để phát hiện Top-K không ổn định khi thay thứ tự dữ liệu đầu vào.

**Định hướng:** Chủ động sinh nhiều **tie**; so kết quả theo tổng giảm dần rồi ID tăng dần. Thử hoán vị input và chia batch, không dựa vào thứ tự Map hay lịch hoàn thành.

### Bài tập 13 — Chính sách số thực

Hai implementation tính tổng `[1e16, 1, -1e16]` theo hai thứ tự khác nhau. Lựa chọn property nào phù hợp nếu yêu cầu là **bitwise reproducible**? Nếu yêu cầu chỉ là sai số có giới hạn?

**Định hướng:** Với bitwise reproducible, phải quy định cùng thứ tự reduction/thuật toán và test exact. Với sai số cho phép, dùng comparator và ngân sách sai số phù hợp; không dùng tolerance tùy tiện để che lỗi lớn.

### Bài tập 14 — Coverage vs số lượt

Generator sinh 100.000 mảng, nhưng mọi mảng dài từ 1 đến 10. Bài toán có chunk size 64. Có thể báo đã kiểm thử ranh giới chunk chưa?

**Đáp án:** Không. Cần sinh có chủ đích kích thước 63, 64, 65, 127, 128, 129 và theo dõi tỷ lệ. Số lượt lớn không thay thế thiết kế miền sinh tốt.

### Bài tập 15 — Tính đúng với dữ liệu đã bị lọc

Một pipeline thực hiện `filter(status === paid)` rồi mới kiểm tra ID trùng. So với pipeline kiểm tra ID trùng trên toàn bộ input trước lọc, kết quả nào có thể khác?

**Định hướng:** Dữ liệu lỗi ở bản ghi không paid có thể bị bỏ qua. Hai cách có thể tạo **hành vi validation khác nhau** ngay cả khi tổng paid giống nhau. Phải xác định hợp đồng: dữ liệu ở nguồn đã được tin cậy hay mọi input phải được kiểm tra?

## 37. Checklist thiết kế một bộ PBT có giá trị

1. **Đề bài/hợp đồng rõ chưa?** Xác định miền ID, số học, thứ tự, null, ownership và lỗi.
2. **Có nhiều loại property chưa?** Invariant, round-trip, metamorphic, model và examples.
3. **Generator sinh đúng miền không?** Có cần test valid và invalid riêng?
4. **Phân bố có chủ đích không?** Rỗng, singleton, biên chunk, hot key, state changes?
5. **Seed và case index có được lưu không?** Có fixture tái lập độc lập generator không?
6. **Shrinker giữ tính hợp lệ không?** Có rút gọn thao tác, số và graph mà không phá precondition?
7. **Oracle có đủ độc lập không?** Hai implementation có thể cùng lỗi không?
8. **Thuộc tính có quá yếu không?** Chỉ “không crash” có bỏ qua mất/trùng dữ liệu?
9. **Số học có đúng hợp đồng không?** Int overflow, float rounding, NaN, signed zero?
10. **Có kiểm tra tất cả cột và ID không?** Sort/swap-remove/compaction có thể làm lệch mapping?
11. **Có kiểm tra chuỗi thao tác không?** Put/update/remove/reinsert, eviction, retry và hủy?
12. **Có giới hạn tài nguyên test không?** Size, bytes, timeout, số worker và lỗi gây OOM?
13. **Có thu thập coverage của generator không?** Số trials có thật sự đi vào các nhánh khó?
14. **Có regression cho lỗi đã gặp không?** Không chỉ dựa seed hoặc random runs.
15. **Performance đo riêng chưa?** Property pass không có nghĩa tối ưu nhanh, RAM nhỏ hoặc race-free.

## 38. Tổng kết

- **PBT xuất phát từ thuộc tính của dữ liệu**, không chỉ sinh thật nhiều ví dụ ngẫu nhiên. Generator, property và shrinker có ba trách nhiệm khác nhau.
- **Thuộc tính mạnh** kết hợp invariant, round-trip, luật đại số, metamorphic relations và reference model; không chỉ hỏi chương trình có ném exception hay không.
- **Sinh theo hợp đồng** giúp kiểm thử hiệu quả. Dữ liệu valid phải thực sự valid, dữ liệu invalid phải có loại lỗi và expected rejection rõ.
- **Seed, replay và shrinking** biến lỗi khó lặp thành phản ví dụ nhỏ, dễ hiểu và có thể lưu thành regression fixture.
- **DOP có những property đặc biệt quan trọng:** giữ đúng persistent ID khi thay layout, mọi cột cùng hàng, hoán vị vật lý không đổi nghĩa, chia batch không thiếu/trùng và kết quả tối ưu tương đương mô hình đơn giản.
- **ECS và cấu trúc mutable cần state-machine tests:** nhiều lỗi chỉ xuất hiện sau chuỗi insert, update, swap-remove, delete và reinsert.
- **Số học và thứ tự là phần của hợp đồng:** float reduction, event log, concurrency và side effects không thể tự ý giả định giao hoán.
- **Không đánh đồng tính đúng với hiệu năng:** PBT xác minh quy tắc trên những trường hợp đã kiểm tra; benchmark, profiling, stress và kiểm thử đồng thời tiếp tục đánh giá RAM, throughput, race và độ trễ.

**Câu hỏi chốt:** Khi đổi từ AoS sang SoA/ECS hoặc chia một vòng lặp thành nhiều batch/worker, bạn có thể chỉ ra **những bất biến phải giữ, generator nào tạo được trường hợp biên, oracle nào độc lập với mã tối ưu, cách thu nhỏ phản ví dụ và cách replay lỗi** hay không?
