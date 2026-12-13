# SIMD, kiểu dữ liệu đồng nhất và bố trí theo cột

Trong **DATA_ORIENTED_PROGRAMMING**, một vòng lặp xử lý hàng triệu bản ghi có thể tốn nhiều thời gian không phải vì công thức phức tạp, mà vì dữ liệu được đọc qua nhiều object, nhiều nhánh điều kiện hoặc những vùng nhớ không gần nhau. Khi phép toán giống nhau được áp dụng lên nhiều giá trị **đồng nhất về kiểu và cách lưu**, CPU có cơ hội xử lý nhiều phần tử trong một lệnh bằng **SIMD** (*Single Instruction, Multiple Data*).

SIMD không phải lời hứa rằng đổi mảng object sang mảng số thì chương trình tự nhanh lên. Để khai thác nó, cần cùng lúc xét **hợp đồng dữ liệu**, **bố trí bộ nhớ**, **tính độc lập giữa các vòng lặp**, **quy tắc số học** và **khả năng của compiler/runtime**. Đây là trọng tâm bài học thuộc chương **Vòng lặp và SIMD**. Ta sẽ so sánh AoS và SoA, viết vòng lặp theo cột trong TypeScript, xem một ví dụ vector hóa tường minh bằng C#/.NET, rồi phân tích giới hạn và cách đo trên workload thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **SIMD lane**, độ rộng vector và khác biệt giữa xử lý scalar với xử lý nhiều phần tử cùng lúc.
- Chọn kiểu nguyên thủy đồng nhất (chẳng hạn `float32`, `float64`, `int32`) và nêu rõ miền giá trị, chính sách tràn, thiếu dữ liệu và độ chính xác.
- Phân biệt **AoS**, **SoA** và **AoSoA**; hiểu vì sao bố trí theo cột thường thuận lợi cho vòng lặp chỉ đọc một vài trường.
- Nhận diện các trở ngại như phụ thuộc giữa các vòng lặp, aliasing, nhánh không đồng nhất, truy cập có bước nhảy và trạng thái cần cập nhật chung.
- Cài đặt phép biến đổi có dữ liệu theo cột trong TypeScript và đọc được ví dụ `Vector<float>` xử lý vector cùng phần đuôi (*tail*) scalar.
- Phân tích tính đúng khi đổi thứ tự phép cộng, áp dụng SIMD/FMA, sử dụng `NaN`, xử lý overflow và cập nhật tại chỗ.
- Thiết kế benchmark đo **toàn pipeline**, gồm chuẩn bị dữ liệu, chuyển dạng, cấp phát, tính toán và công bố kết quả; không chỉ đếm số lệnh vector.

## 2. Từ scalar tới SIMD: một phép toán trên nhiều lane

Với một dãy giá trị, vòng scalar thực hiện lần lượt:

```text
for i = 0..N-1:
    result[i] = a[i] + b[i]
```

Về mặt khái niệm, một phép cộng vector có thể xử lý một nhóm phần tử trong cùng một lượt:

```text
Scalar:
a[0] + b[0] -> r[0]
a[1] + b[1] -> r[1]
a[2] + b[2] -> r[2]
a[3] + b[3] -> r[3]

SIMD với 4 lane (minh họa):
[a0, a1, a2, a3]
       +
[b0, b1, b2, b3]
       ↓
[r0, r1, r2, r3]
```

**Lane** là vị trí phần tử nằm trong một vector. Số lane trong một vector phụ thuộc vào **độ rộng thanh ghi vector** và **độ rộng từng phần tử**.

| Độ rộng vector minh họa | Phần tử 32 bit | Phần tử 64 bit |
| --- | ---: | ---: |
| 128 bit | 4 lane | 2 lane |
| 256 bit | 8 lane | 4 lane |
| 512 bit | 16 lane | 8 lane |

Đây chỉ là phép chia số bit, không phải cam kết rằng tất cả CPU đều hỗ trợ mọi độ rộng, mọi loại lệnh hoặc có cùng thông lượng. Ví dụ một phép nhân `float32` có thể có lane khác phép xử lý số nguyên byte; runtime còn có thể chia một vector logic thành nhiều phép xử lý trên phần cứng hẹp hơn.

Để so sánh:

- **Scalar:** một thao tác áp dụng lên một phần tử trong mô hình đơn giản.
- **SIMD:** một lệnh hoặc một nhóm thao tác vector cùng thực hiện một phép tính cho nhiều lane.
- **Multithreading:** chia công việc cho nhiều thread/lõi; mỗi thread vẫn có thể dùng SIMD.
- **Loop unrolling:** sao chép thân vòng lặp để giảm overhead điều khiển và tăng độc lập lệnh; unrolling **không tự đồng nghĩa** tạo lệnh SIMD.

SIMD còn đòi hỏi lấy dữ liệu vào vector rồi ghi kết quả ra bộ nhớ. Nếu chương trình đã bị giới hạn bởi băng thông RAM, giảm số lệnh số học chưa chắc giảm thời gian tương ứng. Không nên suy diễn “8 lane → nhanh hơn đúng 8 lần”.

## 3. Kiểu dữ liệu đồng nhất là một điều kiện thuận lợi

Một vòng lặp dễ vector hóa thường làm việc với nhiều phần tử **cùng kiểu**, cùng phép toán và cùng chính sách giải mã:

```text
float32 x[N], vx[N]
float32 y[N], vy[N]

for i:
    x[i] = x[i] + vx[i] * dt
    y[i] = y[i] + vy[i] * dt
```

Ở đây các cột gồm phần tử số có kích thước cố định. Không cần kiểm tra kiểu động `x[i]` có phải object, chuỗi hoặc `null` hay không ở mỗi lượt nếu bước xác thực đã bảo đảm toàn bộ mảng đúng hợp đồng.

**Đồng nhất không chỉ có nghĩa các giá trị đều là số.** Phải quy định cả dạng biểu diễn:

| Biểu diễn | Đặc tính | Điều cần cân nhắc |
| --- | --- | --- |
| `Float32Array` / `float[]` | Phần tử 32 bit dấu phẩy động, liên tiếp trong payload mảng | Phạm vi/độ chính xác thấp hơn float64; làm tròn sau phép tính |
| `Float64Array` / `double[]` | Phần tử 64 bit dấu phẩy động | Ít lane hơn với cùng độ rộng vector; băng thông cao hơn cho cùng số phần tử |
| `Int32Array` / `int[]` | Số nguyên 32 bit | Overflow, dấu và chính sách chuyển kiểu phải rõ |
| `Uint8Array` / `byte[]` | Phần tử 8 bit | Có thể xử lý nhiều lane; phép tính bão hòa hoặc tràn cần quy tắc phù hợp |
| Mảng object `{ x, y }` | Object có tên trường, hữu ích cho nghiệp vụ | Payload các object không được bảo đảm nằm liền nhau trong JavaScript/Java |
| `Array<number>` JavaScript | Mảng tổng quát theo ngữ nghĩa ngôn ngữ | Runtime có thể tối ưu, nhưng không có hợp đồng rằng payload luôn là một mảng float liên tiếp như TypedArray |

Với dữ liệu tiền tệ, chuyển `bigint` chính xác sang `float32` để có nhiều lane hơn có thể **làm sai số tiền**. Với dữ liệu cảm biến, `float32` có thể đủ nếu sai số đã được xác định. Không nên chọn kiểu chỉ dựa trên số lane, mà phải chứng minh nó giữ được bất biến và sai số cho phép.

## 4. Từ AoS sang SoA: đường đi của dữ liệu

Giả sử mỗi thực thể có bốn số `x`, `y`, `vx`, `vy` và các trường không dùng trong phép cập nhật như `displayName` hoặc `metadata`.

**AoS (Array of Structures)** theo mô hình object:

```ts
type Particle = Readonly<{
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  displayName: string;
}>;

const particles: readonly Particle[] = [
  { id: 1, x: 1, y: 2, vx: 0.5, vy: -1, displayName: "A" },
  { id: 2, x: 3, y: 4, vx: 1.0, vy:  0, displayName: "B" },
];
```

Trong JavaScript, `Particle[]` là mảng chứa tham chiếu tới các object; các giá trị `x` của những object khác nhau **không có bảo đảm vật lý** nằm cạnh nhau. Đường xử lý nóng có thể phải đọc tham chiếu, tìm object, lấy từng field rồi ghi kết quả.

**SoA (Structure of Arrays)** theo cột:

```text
entityIds:  [1]   [2]   [3]   [4]   ...
x:         [1]   [3]   [5]   [7]   ...
y:         [2]   [4]   [6]   [8]   ...
vx:        [.5]  [1]   [0]   [.2]  ...
vy:        [-1]  [0]   [.5]  [.1]  ...
              cùng chỉ số i
```

Nếu cập nhật `x += vx * dt`, CPU có thể đọc liên tiếp hai cột `x` và `vx`; không cần chạm tới `displayName`. Những cột số đồng nhất và thứ tự truy cập dễ dự đoán là điều kiện thuận lợi cho cache, prefetch và vectorization.

**Không phải SoA luôn tốt hơn:**

- Nếu tác vụ luôn dùng mọi trường của một bản ghi và số bản ghi ít, AoS có thể đơn giản và phù hợp hơn.
- Với nhiều cột được đọc cùng lúc, SoA vẫn phải tải nhiều vùng nhớ; cache/TLB có thể bị giới hạn theo cách khác.
- Thêm hoặc xóa một entity đòi hỏi cập nhật **tất cả cột** và ánh xạ ID → chỉ số một cách nhất quán.
- Việc chuyển AoS → SoA có chi phí cấp phát, kiểm tra và sao chép; chỉ nên trả khoản chi phí đó khi có lợi ích rõ hoặc khi nó giúp hợp đồng xử lý minh bạch hơn.

## 5. AoSoA: dung hòa xử lý theo hàng và theo cột

**AoSoA (Array of Structures of Arrays)** chia dữ liệu thành các *block/chunk*; trong mỗi block, từng trường được lưu thành mảng ngắn có cùng số vị trí. Có thể hình dung:

```text
Block 0, tối đa 8 thực thể:
  x:   [x0 x1 x2 x3 x4 x5 x6 x7]
  y:   [y0 y1 y2 y3 y4 y5 y6 y7]
  vx:  [v0 v1 v2 v3 v4 v5 v6 v7]
  vy:  [w0 w1 w2 w3 w4 w5 w6 w7]

Block 1:
  x:   [x8 ... x15]
  y:   [y8 ... y15]
  ...
```

Kích thước block có thể liên hệ tới độ rộng vector, cache line hoặc một *chunk* của ECS, nhưng **không cần và không nên** giả định tất cả CPU có cùng độ rộng. Một thư viện có thể dùng block cố định phù hợp nền tảng mục tiêu; thư viện khác chọn kích thước tùy runtime hoặc dựa trên số đo.

Ưu điểm tiềm năng: các trường cần cho một nhóm entity ở gần nhau hơn về phạm vi xử lý, vẫn cho phép chạy vector trên từng cột. Đánh đổi: việc tính vị trí `(blockIndex, offset)` phức tạp hơn, các block cuối có phần tử không dùng, và các thao tác thêm/xóa phải duy trì cấu trúc nhiều cột. **AoSoA không tự bảo đảm vectorization** nếu thuật toán vẫn có nhánh hoặc phụ thuộc chéo không phù hợp.

## 6. Khi nào vòng lặp có thể được vector hóa?

Hãy xem ba dạng:

```text
A. Mỗi phần tử độc lập:
   out[i] = a[i] * scale + bias

B. Phụ thuộc phần tử trước:
   out[i] = out[i - 1] + a[i]

C. Chỉ cộng khi có điều kiện:
   if active[i]: out[i] = a[i] + b[i]
```

**A** thường dễ vector hóa: mỗi `out[i]` phụ thuộc dữ liệu ở cùng chỉ số, không cần kết quả của `out[i - 1]`.

**B** là một dạng *prefix sum* có **phụ thuộc xuyên vòng lặp** (*loop-carried dependency*). Không thể thay trực tiếp từng lượt bằng cùng phép cộng lane độc lập mà giữ nguyên ngữ nghĩa; vẫn có các thuật toán scan song song, nhưng cần chiến lược khác và xét lại thứ tự làm tròn nếu dùng số thực.

**C** có thể xử lý vector hóa theo mask trên nền tảng phù hợp, hoặc gom các phần tử đang hoạt động vào một danh sách chỉ số/khối riêng. Tuy nhiên, nếu mask quá thưa, bước đọc/ghi có thể trở thành gather/scatter và tốc độ bị giới hạn bởi locality. Cần đo thay vì chỉ thấy có `if` rồi kết luận vectorization bất khả thi.

Một số trở ngại khác:

- **Aliasing:** nếu `a` và `out` cùng trỏ vào vùng nhớ hoặc chồng lấp bất ngờ, compiler có thể không thể chứng minh các phép đọc/ghi giữa những lượt là độc lập.
- **Truy cập có bước nhảy (stride):** `a[i * 100]` không khai thác vùng nhớ liên tiếp giống `a[i]`, dù dùng cùng một kiểu số.
- **Tra hash/con trỏ:** mỗi lượt phải lấy địa chỉ tiếp theo từ một khóa hoặc object, khiến việc tập hợp lane có ích khó hơn.
- **Ngoại lệ/tràn số:** một API đòi hỏi trả lỗi ở đúng phần tử đầu tiên có thể cần xử lý riêng; vector hóa phải giữ hành vi lỗi được cam kết.
- **Lời gọi hàm/nhánh phức tạp:** nếu compiler không inline hoặc xác định được tính độc lập, vòng lặp có thể tiếp tục chạy scalar.

Vì thế, trước khi dùng chỉ thị SIMD, hãy xác định **một phần tử nghĩa là gì**, các lượt có độc lập không và có thể biểu diễn nhánh/điều kiện dưới dạng dữ liệu hay không.

## 7. TypeScript: tạo dữ liệu theo cột có hợp đồng rõ ràng

Trong ví dụ này, mỗi particle là một thực thể có ID không dấu 32 bit và bốn trường số hữu hạn. Ta biến dãy object thành các cột `Float32Array`. Các cột cùng chỉ số `i` phải thuộc **cùng entity**; đó là bất biến cần kiểm tra, không phải chi tiết trang trí.

### 7.1. Xác thực và cấp phát các cột

```ts
type ParticleRow = Readonly<{
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

type MotionColumns = Readonly<{
  ids: Uint32Array;
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
}>;

function toMotionColumns(rows: readonly ParticleRow[]): MotionColumns {
  const n = rows.length;
  const ids = new Uint32Array(n);
  const x = new Float32Array(n);
  const y = new Float32Array(n);
  const vx = new Float32Array(n);
  const vy = new Float32Array(n);
  const seen = new Set<number>();

  for (let i = 0; i < n; i++) {
    const row = rows[i];
    if (!Number.isSafeInteger(row.id) ||
        row.id < 0 || row.id > 0xFFFF_FFFF ||
        seen.has(row.id)) {
      throw new Error("Entity ID không hợp lệ hoặc bị trùng");
    }
    seen.add(row.id);

    for (const value of [row.x, row.y, row.vx, row.vy]) {
      if (!Number.isFinite(value) ||
          !Number.isFinite(Math.fround(value))) {
        throw new Error("Giá trị không biểu diễn được bằng float32");
      }
    }

    ids[i] = row.id;
    x[i] = row.x;
    y[i] = row.y;
    vx[i] = row.vx;
    vy[i] = row.vy;
  }

  return { ids, x, y, vx, vy };
}
```

Hàm chỉ giữ các giá trị nguyên thủy, không giữ object gốc. `ids` là một dãy ID phù hợp cho **snapshot minh họa**; trong ECS thực, một ID có thể gồm `index` và `generation`. Nếu tái sử dụng slot, không được chỉ so sánh mỗi index rồi coi entity mới là entity cũ.

TypeScript `Readonly<MotionColumns>` chỉ ngăn **gán lại thuộc tính** ở thời điểm kiểm tra kiểu, không làm `Float32Array` bất biến tại runtime. Sau khi hàm trả về, caller có thể sửa phần tử của các cột. Hợp đồng nên quy định rõ quyền sở hữu: **một chủ sở hữu được ghi trong một pha**, các consumer khác cần snapshot mới hoặc quyền đọc có kiểm soát.

### 7.2. Vòng lặp scalar trên dữ liệu SoA, trả cột kết quả mới

```ts
function advanceScalar(
  input: MotionColumns,
  dt: number
): MotionColumns {
  if (!Number.isFinite(dt)) {
    throw new RangeError("dt phải hữu hạn");
  }
  const n = input.ids.length;
  if ([input.x, input.y, input.vx, input.vy]
      .some((column) => column.length !== n)) {
    throw new Error("Các cột không cùng độ dài");
  }

  const nextX = new Float32Array(n);
  const nextY = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    // JS thực hiện phép số học number, rồi Math.fround về float32.
    const nx = Math.fround(input.x[i] + input.vx[i] * dt);
    const ny = Math.fround(input.y[i] + input.vy[i] * dt);
    if (!Number.isFinite(nx) || !Number.isFinite(ny)) {
      throw new RangeError("Kết quả vượt miền float32 ở i=" + i);
    }
    nextX[i] = nx;
    nextY[i] = ny;
  }

  // Chỉ tạo lại các cột thay đổi; không sửa input.x hoặc input.y.
  // Cột IDs/Velocity được chia sẻ: caller không được sửa chúng
  // nếu kết quả cần là một snapshot bất biến thực sự.
  return {
    ids: input.ids,
    x: nextX,
    y: nextY,
    vx: input.vx,
    vy: input.vy,
  };
}

const rows: readonly ParticleRow[] = [
  { id: 1, x: 1, y: 2, vx: 0.5, vy: -1 },
  { id: 2, x: 3, y: 4, vx: 1,   vy:  0 },
  { id: 3, x: 5, y: 6, vx: 0,   vy:  2 },
];
const before = toMotionColumns(rows);
const after = advanceScalar(before, 0.5);
console.log([...after.x]);  // [1.25, 3.5, 5]
console.log([...after.y]);  // [1.5, 4, 7]
console.log([...before.x]); // [1, 3, 5] — đầu vào không đổi
```

Đây là một **vòng scalar với layout thuận lợi cho vector hóa**, chưa phải ví dụ chứng minh V8/JIT đã sinh lệnh SIMD. JavaScript chuẩn không cam kết rằng `for` trên `Float32Array` được tự vector hóa. Vấn đề có thể được giải quyết bằng WebAssembly SIMD, API vector của một ngôn ngữ/runtime khác hoặc compiler hỗ trợ, nhưng phải kiểm tra nền tảng chạy thực tế.

`Math.fround` làm tròn kết quả cuối về float32, không làm tất cả phép toán trung gian theo float32. Vì vậy không được coi kết quả của TypeScript này nhất thiết **trùng từng bit** với phiên bản chạy phép nhân và cộng float32 trên CPU, nhất là khi phần cứng sử dụng FMA (*fused multiply-add*). Hợp đồng so sánh nên dùng dung sai phù hợp, hoặc thuật toán/quy tắc làm tròn chi tiết khi yêu cầu tái lập bit.

## 8. Ví dụ SIMD tường minh bằng C#/.NET

Để thấy một API vector có ý nghĩa thực tế, ta dùng `System.Numerics.Vector<float>` của .NET 8. `Vector<float>.Count` cho số phần tử mà một vector logic chứa trên runtime hiện tại, còn `Vector.IsHardwareAccelerated` phản ánh hỗ trợ tăng tốc ở cấp thư viện/runtime tương ứng. **Không cố định Count = 4 hay Count = 8** trong chương trình.

Ví dụ cập nhật trực tiếp cột `x` và `y` của một lô entity. Hợp đồng:

1. Năm đối số `x`, `y`, `vx`, `vy`, `dt` có kiểu thích hợp; các mảng số cùng độ dài.
2. `x` và `y` là buffer **do caller cấp quyền ghi độc quyền**; `vx`, `vy` chỉ đọc.
3. Các mảng đích không được trùng tham chiếu với nhau hoặc với mảng nguồn vận tốc. Hai nguồn `vx`, `vy` có thể cùng mảng nếu nghiệp vụ cho phép.
4. `dt` hữu hạn. Ví dụ không tự xác thực lại từng giá trị input; nếu dữ liệu có thể chứa `NaN`, `Infinity` hoặc tính toán gây overflow, kết quả có thể chứa giá trị không hữu hạn. Muốn cam kết không sửa khi gặp dữ liệu sai, phải bổ sung pha xác thực trước ghi hoặc tính vào buffer tạm.

```csharp
using System;
using System.Numerics;

public static class MotionDemo
{
    static void AdvanceInPlace(
        float[] x, float[] y,
        float[] vx, float[] vy,
        float dt)
    {
        ArgumentNullException.ThrowIfNull(x);
        ArgumentNullException.ThrowIfNull(y);
        ArgumentNullException.ThrowIfNull(vx);
        ArgumentNullException.ThrowIfNull(vy);

        int n = x.Length;
        if (y.Length != n || vx.Length != n || vy.Length != n)
            throw new ArgumentException("Column lengths differ");
        if (!float.IsFinite(dt))
            throw new ArgumentOutOfRangeException(nameof(dt));

        // Loại bỏ alias có thể làm thay đổi dữ liệu nguồn/đích.
        if (ReferenceEquals(x, y) ||
            ReferenceEquals(x, vx) || ReferenceEquals(x, vy) ||
            ReferenceEquals(y, vx) || ReferenceEquals(y, vy))
            throw new ArgumentException("Unexpected array alias");

        int width = Vector<float>.Count;
        Vector<float> timeStep = new Vector<float>(dt);
        int i = 0;

        // Xử lý nguyên nhóm width phần tử.
        for (; i <= n - width; i += width)
        {
            Vector<float> px = new Vector<float>(x, i);
            Vector<float> py = new Vector<float>(y, i);
            Vector<float> svx = new Vector<float>(vx, i);
            Vector<float> svy = new Vector<float>(vy, i);

            Vector<float> nx = px + svx * timeStep;
            Vector<float> ny = py + svy * timeStep;
            nx.CopyTo(x, i);
            ny.CopyTo(y, i);
        }

        // Tail: các phần tử cuối chưa đủ một vector.
        for (; i < n; i++)
        {
            x[i] += vx[i] * dt;
            y[i] += vy[i] * dt;
        }
    }

    public static void Main()
    {
        float[] x  = { 1f, 3f, 5f, 7f, 9f };
        float[] y  = { 2f, 4f, 6f, 8f, 10f };
        float[] vx = { .5f, 1f, 0f, .5f, 1f };
        float[] vy = { -1f, 0f, 2f, -1f, 0f };

        AdvanceInPlace(x, y, vx, vy, .5f);
        Console.WriteLine(string.Join(", ", x));
        // 1.25, 3.5, 5, 7.25, 9.5
        Console.WriteLine(string.Join(", ", y));
        // 1.5, 4, 7, 7.5, 10
        Console.WriteLine(
            "Hardware accelerated: " + Vector.IsHardwareAccelerated
        );
    }
}
```

Trong đoạn mã, mỗi vector được nạp từ một mảng `float[]` bắt đầu ở cùng chỉ số `i`. Việc xử lý `Position` và `Velocity` ở **hai cột có chung thứ tự entity** là điều kiện ngữ nghĩa; nếu hai cột đã bị thêm/xóa khác nhau, phép tính sẽ chạy nhanh nhưng **ghép nhầm dữ liệu**.

Ví dụ không yêu cầu thao tác bằng intrinsics kiến trúc cụ thể. Nó dùng API vector được .NET hỗ trợ, có thể được runtime ánh xạ tới chỉ thị SIMD phù hợp với nền tảng hoặc thực hiện bằng cách khác khi không có phần cứng tăng tốc. Do đó **mã nguồn chứa `Vector<float>` không bảo đảm đạt thông lượng cao** trên mọi máy. Kiểm tra `Vector.IsHardwareAccelerated` và benchmark thực tế là hai bước độc lập.

### Tại sao vẫn cần vòng tail?

Nếu `N = 19` và `Vector<float>.Count = 8`, hai lượt vector xử lý `0..15`, vòng tail xử lý `16..18`. Không được truy cập `new Vector<float>(array, 16)` với 8 lane vì sẽ vượt biên. Một số API vector hỗ trợ **masked load/store** cho lane còn lại; đoạn mã chọn vòng scalar đơn giản để giữ phạm vi chỉ số rõ ràng và hoạt động trên nhiều nền tảng.

## 9. Tail, mask và các lô không chia hết cho số lane

Một tập dữ liệu bất kỳ hiếm khi có số phần tử đúng bội số của chiều rộng vector. Với `N` phần tử và `W` lane:

```text
fullVectors = floor(N / W)
tail        = N mod W
```

Ví dụ `N = 1003`, `W = 8`:

- `125` vector đầy đủ xử lý `1000` phần tử.
- `3` phần tử cuối là tail.
- Không được nạp/ghi vượt 1003 phần tử chỉ vì vector tiếp theo có 8 lane.

Ba chiến lược thường gặp:

1. **Scalar tail:** dùng một vòng scalar cho `N mod W` phần tử cuối; đơn giản, dễ giữ đúng hợp đồng.
2. **Masked vector:** dùng mặt nạ lane hợp lệ nếu API/phần cứng hỗ trợ; những lane không hợp lệ không được ghi ngoài vùng nhớ.
3. **Padding:** cấp thêm chỗ rồi điền giá trị trung tính; chỉ hợp lệ nếu có quy tắc bỏ phần padding trong kết quả và phép tính không gây tác dụng ngoài ý muốn trên phần tử giả.

Một phép kiểm thử rất hữu ích là chạy các độ dài `0`, `1`, `W - 1`, `W`, `W + 1`, `2W - 1`, `2W` và `2W + 1`. Test không chỉ kiểm tra kết quả mà còn kiểm tra không đọc/ghi ngoài biên và không bỏ sót phần tử.

## 10. Nhánh, mask và lọc phần tử trước khi tính

Trong mô phỏng, có thể chỉ cập nhật những entity đang hoạt động:

```text
if active[i]:
    x[i] += vx[i] * dt
```

Khi đa số phần tử đều hoạt động, mask vector có thể giúp xử lý nhiều lane cùng lúc. Khi chỉ 1% hoạt động, việc đọc toàn bộ `x`, `vx` và tính rồi bỏ 99% kết quả có thể lãng phí băng thông. Những chiến lược khác:

| Chiến lược | Hữu ích khi | Đánh đổi |
| --- | --- | --- |
| Duyệt toàn bộ và kiểm tra `active[i]` | Miền nhỏ hoặc phần lớn entity hoạt động | Nhánh/kiểm tra theo phần tử; quét cả phần không dùng |
| Masked vector | CPU/API hỗ trợ và mật độ hoạt động tương đối cao | Có thể vẫn nạp dữ liệu của nhiều lane; hiệu quả tùy loại lệnh |
| Danh sách chỉ số đang hoạt động | Miền rất thưa, chỉ cần xử lý ít entity | Truy cập gather/scatter có thể kém liên tiếp |
| Gom active entity vào chunk/archetype riêng | Duyệt đi duyệt lại, cấu trúc ít thay đổi | Phải chuyển dữ liệu khi trạng thái active thay đổi |

Đây là nơi **biểu diễn dữ liệu quyết định cách vòng lặp được viết**. Một cờ `Active` trong ECS có thể được lưu dưới dạng component/tag để query chỉ lấy entity đang hoạt động, hoặc làm bitmap để lọc; mỗi lựa chọn có chi phí cập nhật cấu trúc và cache khác nhau.

Không nên đổi thứ tự entity một cách tùy tiện nếu đầu ra yêu cầu ổn định theo `entityId`. Nếu gom theo trạng thái rồi sắp lại, hãy xác định khóa đầu ra hoặc giữ mapping ngược về chỉ số nguồn.

## 11. Độ chính xác của số học và tính đúng khi vector hóa

**Phép toán dấu phẩy động không có đầy đủ tính kết hợp như toán học số thực**. Ví dụ:

```text
(a + b) + c
 a + (b + c)
```

Hai cách có thể làm tròn khác nhau, ngay cả khi `a`, `b`, `c` đều hữu hạn. Khi vector hóa phép tổng `sum += a[i]`, compiler có thể dùng nhiều tổng con theo lane rồi gộp; kết quả không nhất thiết trùng từng bit với vòng cộng lần lượt theo thứ tự `i`. Còn **FMA** tính `a * b + c` với một lần làm tròn theo ngữ nghĩa lệnh phù hợp, có thể khác phép nhân rồi cộng với hai lần làm tròn.

Hợp đồng số học nên nêu rõ:

- **Kiểu lưu trữ** (`float32`, `float64`, số nguyên có đơn vị cố định...) và kiểu trung gian.
- **Giới hạn miền** để tránh tràn, `NaN`, `Infinity` hoặc mất độ chính xác.
- **Quy tắc so sánh**: cần đúng từng bit hay cho phép sai số tuyệt đối/tương đối.
- **Thứ tự tổng hợp** nếu yêu cầu kết quả có thể tái lập giữa các máy/runtime.
- **Chính sách lỗi** nếu dữ liệu chứa giá trị không hợp lệ, và liệu được phép ghi dở dang hay không.

Ví dụ, phép tổng doanh thu theo đơn vị tiền nhỏ nhất có thể yêu cầu số nguyên chính xác; khi đó dùng `BigInt` hoặc số nguyên đủ rộng với kiểm tra tràn, **không** thay bằng `float32` chỉ vì vector lane nhiều hơn. Ngược lại, tính vị trí trong mô phỏng có thể chấp nhận dung sai đã được định nghĩa.

Với số nguyên, cũng phải kiểm tra ngữ nghĩa overflow. Một số phép toán SIMD hỗ trợ **wraparound**, một số cung cấp **saturating arithmetic**; chúng không tương đương nhau. Nếu quy tắc nghiệp vụ yêu cầu ném lỗi khi tràn, phải giữ quy tắc đó ở mức thuật toán và không âm thầm đổi sang cuộn vòng.

### Đừng dùng tolerance mà không có hợp đồng

Khi kiểm thử `float32`, quy tắc như `abs(actual - expected) <= 1e-5` chỉ hợp lý nếu cỡ dữ liệu và sai số cho phép tương ứng. Có thể dùng cả sai số tuyệt đối và tương đối:

```text
abs(actual - expected) <= absTolerance
                       + relTolerance * abs(expected)
```

Nhưng công thức này không tự xử lý `NaN`, `Infinity` hoặc những giá trị quá gần 0 theo chính sách nghiệp vụ. Cần thử dữ liệu biên và ghi rõ vì sao chọn các ngưỡng.

## 12. Aliasing, quyền sở hữu và dữ liệu bất biến

Truy cập liên tiếp chỉ an toàn khi biết **ai được ghi vào vùng dữ liệu**. Với vòng `x[i] += vx[i] * dt`, có khác biệt lớn giữa:

- `x` là một buffer chỉ một system sở hữu, `vx` không đổi trong pha hiện tại.
- `x` và `vx` thực ra là hai view trỏ vào một vùng `ArrayBuffer` **chồng lấp**.
- Một worker khác đồng thời sửa `vx` hoặc đọc `x` giữa lúc một lô đang cập nhật.

Ở trường hợp đầu, các lượt theo `i` thường độc lập theo hợp đồng. Ở trường hợp thứ hai, cập nhật một lane có thể ảnh hưởng giá trị mà lane sau còn phải đọc; **compiler không được phép** coi chúng độc lập nếu điều đó làm đổi ngữ nghĩa. Ở trường hợp thứ ba, phải có đồng bộ hoặc công bố snapshot, không chỉ tối ưu vòng lặp.

**API trả giá trị mới** như `advanceScalar` giúp giữ `x/y` cũ, thuận lợi cho undo/redo hoặc consumer đang dùng snapshot. **API in-place** như `AdvanceInPlace` tránh cấp phát buffer kết quả nhưng caller phải cấp quyền ghi và chấp nhận các reader cùng buffer có thể thấy cập nhật nếu không có đồng bộ.

Nếu dùng `SharedArrayBuffer` hoặc bộ nhớ native chia sẻ, đọc-ghi số thông thường không tự cung cấp giao thức nhất quán cho toàn bộ batch. Một thao tác nguyên tử trên một phần tử cũng không tự làm cả dãy trở thành một snapshot nguyên tử.

## 13. Liên hệ cache, băng thông và kích thước working set

Đối với công thức cập nhật vị trí ở mỗi phần tử:

```text
read  x[i], y[i], vx[i], vy[i]   (4 giá trị float32)
write x[i], y[i]                (2 giá trị float32)
```

Phép tính ghi nhận **tối thiểu 16 byte payload đọc và 8 byte payload ghi cho mỗi phần tử** ở mức dữ liệu logic, tức **24 byte/phần tử**. Với 1.000.000 phần tử là 24 MB dữ liệu logic được thao tác trong một lượt. Lưu lượng thực giữa CPU và RAM còn phụ thuộc cache line, write-allocate, bộ nhớ đệm đã nóng, SIMD, tải lại và các tối ưu khác; không thể coi con số 24 MB là số byte DRAM được đo.

Nếu băng thông hữu hiệu giả định là **40 GB/s** và toàn bộ 24 MB đều phải chuyển từ/tới RAM, phép chia `24 MB / 40 GB/s = 0,6 ms` chỉ cho một **ước lượng sàn lý tưởng theo băng thông** trong mô hình đó. Nó không tính độ trễ, cache write-back, CPU overhead, các core cùng dùng RAM hoặc thao tác khác. Không nên báo `0,6 ms` như kết quả benchmark.

| Mẫu truy cập | Tác động có thể có |
| --- | --- |
| Duyệt tuần tự từng cột | Có cơ hội prefetch, giảm tải object không dùng |
| Nhảy bước lớn giữa các chỉ số | Có thể tăng cache/TLB pressure, giảm hiệu quả vector load |
| Nhiều cột rất lớn, mỗi cột quét một lần | Có thể bị giới hạn bởi bandwidth, không phải số phép cộng |
| Lặp nhiều lượt trên cùng vùng nhỏ vừa cache | Lợi ích SIMD có thể rõ hơn nếu phép tính CPU-bound |
| Nhiều worker ghi gần nhau | Có thể gây cạnh tranh cache line hoặc **false sharing** nếu các vùng ghi thuộc cùng cache line |

**False sharing** xảy ra khi hai worker sửa những dữ liệu khác nhau nhưng chia sẻ một cache line, khiến giao thức coherence phải trao đổi quyền sở hữu dòng cache. Trong pipeline song song, chia dữ liệu thành những khối ghi độc lập và cân nhắc ranh giới cache line có thể quan trọng hơn việc chỉ tăng số lane SIMD.

## 14. Xử lý theo lô, ECS và SIMD cùng nhau

Trong **ECS (Entity Component System)**, các system thường chỉ dùng vài component thay vì toàn bộ dữ liệu entity. Ví dụ Movement đọc `Velocity` và ghi `Position`. Nếu dùng bảng archetype có các cột component cùng chỉ số, hệ thống có thể:

1. Chọn những archetype/chunk có `Position` và `Velocity`.
2. Xác định quyền đọc/ghi, bảo đảm không thay đổi cấu trúc làm mất hiệu lực iterator.
3. Duyệt các cột số theo từng khối, dùng vòng scalar/vector tùy runtime.
4. Hoàn tất pha, công bố kết quả hoặc áp dụng command buffer tại điểm đồng bộ.

Khi một entity được thêm/xóa component, archetype có thể chuyển hàng, làm **rowIndex cũ mất hiệu lực**. Không được giữ index đó xuyên qua thay đổi cấu trúc rồi giả định các cột vẫn đúng entity. Tương tự, trong sparse set, thứ tự dense của `Position` có thể khác thứ tự dense của `Velocity`: không thể ghép hai cột theo chỉ số `i` nếu chưa join/align chúng theo entity.

Một sơ đồ xử lý:

```mermaid
flowchart LR
    A["Dữ liệu nghiệp vụ / component"] --> B["Kiểm tra hợp đồng<br/>ID, kiểu số, quyền ghi"]
    B --> C["Chọn batch/chunk<br/>cột đồng hàng"]
    C --> D["Vòng scalar / SIMD<br/>và xử lý tail"]
    D --> E["Kiểm tra kết quả<br/>ghi/công bố snapshot"]
    E --> F["Pha tiếp theo"]
```

Một batch quá nhỏ có thể mất nhiều thời gian điều phối hơn tính toán; batch quá lớn có thể vượt cache hoặc làm tăng bộ nhớ đỉnh. Kích thước batch cần chọn theo **mẫu truy cập, số cột, độ rộng vector, cache và đo đạc**, không mặc định bằng một con số cố định cho mọi ứng dụng.

## 15. Tự vector hóa và vectorization tường minh

Có ba tầng quyết định:

| Cách tiếp cận | Người lập trình kiểm soát | Giới hạn |
| --- | --- | --- |
| Vòng scalar trên mảng nguyên thủy | Hợp đồng và layout; code đơn giản | Compiler có thể hoặc không tự vector hóa |
| API vector mức cao | Thể hiện ý định dùng vector và xử lý lane/tail | Phụ thuộc runtime, kiểu hỗ trợ và hardware acceleration |
| Intrinsics theo kiến trúc CPU | Có thể điều khiển các lệnh cụ thể và mask/gather | Khó portable, cần kiểm tra tính năng CPU, fallback và kiểm thử kỹ |

Không nên tự viết intrinsics cho mọi vòng lặp. Trước tiên thử layout tốt và thuật toán đơn giản; compiler hoặc thư viện số có thể đã làm tốt. Nếu dùng API vector, cần giữ một **phiên bản tham chiếu scalar** để kiểm thử tính đúng và làm fallback khi môi trường không hỗ trợ tính năng mong muốn.

Để biết runtime có vector hóa thật không, có thể dùng khả năng xem mã máy/diagnostic của công cụ phù hợp, nhưng nên xác thực bằng **benchmark hiệu năng và tài nguyên**. Một vòng có lệnh vector vẫn có thể chậm hơn vì phải chuyển dạng, copy, gather/scatter hoặc gặp bandwidth bottleneck.

## 16. Đo đạc: tách lợi ích layout khỏi lợi ích SIMD

Một phép thử công bằng nên so sánh các biến thể **trên cùng dữ liệu và cùng hợp đồng**:

| Biến thể | Dữ liệu | Phép tính | Mục tiêu so sánh |
| --- | --- | --- | --- |
| A | AoS object | Scalar | Baseline nghiệp vụ |
| B | SoA primitive columns | Scalar | Lợi ích layout và ít giải tham chiếu |
| C | SoA primitive columns | Vector API | Lợi ích vector hóa trên cùng layout |
| D | SoA theo chunk / AoSoA | Vector + batch | Lợi ích locality, chunk và vector kết hợp |

Khi đo:

1. **Kiểm tra kết quả trước:** cùng ID, thứ tự, miền dữ liệu và sai số; phát hiện tail và alias.
2. **Đo cả bước chuẩn bị:** `AoS → SoA`, validate, copy và cấp phát có thể chiếm phần lớn chi phí nếu chỉ chạy một lượt.
3. **Lặp đủ:** dùng framework benchmark như BenchmarkDotNet cho .NET hoặc JMH cho JVM; làm nóng runtime và tránh tối ưu loại bỏ kết quả.
4. **Ghi kích thước dữ liệu:** nhỏ hơn cache, xấp xỉ cache và lớn hơn nhiều lần cache để xem điểm giới hạn.
5. **Theo dõi môi trường:** CPU, loại SIMD hỗ trợ, JDK/.NET/JS runtime, tùy chọn JIT, số worker, nhiệt độ/throttling và trạng thái máy.
6. **Đo nhiều chỉ số:** throughput, ns/element, bộ nhớ cấp phát, peak RSS/heap, GC, cache/TLB misses và băng thông nếu công cụ cho phép.
7. **Thử đầu vào đặc biệt:** hầu hết active, rất thưa active, kích thước không chia hết cho lane, kết quả gần giới hạn số.

Không kết luận “SIMD nhanh hơn X lần” khi chỉ benchmark một vector loop trên dữ liệu đã nằm sẵn trong cache và bỏ qua chuyển đổi/sao chép. Nếu toàn pipeline gồm đọc file, JSON parse, tra khóa, đổi layout, tính vector và xuất JSON, chi phí I/O hoặc parse có thể lấn át phần tăng tốc của vòng nóng.

### Bảng số đo cần điền bằng dữ liệu thực

| Workload | AoS scalar | SoA scalar | SoA vector | Tổng pipeline |
| --- | --- | --- | --- | --- |
| 1.000 entity, chỉ một lượt | Đo | Đo | Đo | Đo |
| 1.000.000 entity, 100 lượt | Đo | Đo | Đo | Đo |
| 10% active, nhiều nhánh | Đo | Đo | Đo | Đo |
| 95% active, số liệu liên tiếp | Đo | Đo | Đo | Đo |

Không điền số liệu ước đoán vào bảng kết quả. Sự khác biệt giữa các biến thể phải được quan sát trên workload và phần cứng mục tiêu.

## 17. Kiểm thử đúng kiểu và đúng ranh giới

| Tình huống | Điều cần xác nhận |
| --- | --- |
| Số phần tử `N = 0` | Không truy cập ngoài mảng, kết quả rỗng |
| `N < W`, `N = W`, `N = W + 1` | Không bỏ phần tử đầu/cuối; tail đúng |
| `N` không chia hết cho `W` | Mọi phần tử được xử lý đúng một lần |
| Các cột có độ dài khác nhau | Báo lỗi trước khi đọc/ghi |
| ID trùng hoặc ánh xạ index sai | Bị từ chối/được sửa theo hợp đồng, không ghép sai component |
| Hai buffer đầu vào/đầu ra chồng lấp | Từ chối hoặc có thuật toán bảo đảm alias an toàn |
| Dữ liệu `NaN`, `Infinity`, overflow float32 | Hành vi theo hợp đồng, không âm thầm coi là hợp lệ |
| Scalar và vector cho số thực | So sánh bằng chính sách sai số đã xác định; không đòi bitwise equality khi không được cam kết |
| Tác vụ cần giá trị cũ sau cập nhật | API tạo mới giữ snapshot cũ; API in-place được caller cấp quyền sửa |
| Có mask active | Chỉ entity được phép cập nhật thay đổi |
| Tái sắp xếp entity/chunk | ID và toàn bộ cột vẫn tương ứng đúng hàng |
| Chạy nhiều worker | Không có data race/false sharing nghiêm trọng ngoài hợp đồng |

Ví dụ kiểm thử ngắn cho hàm TypeScript ở mục 7:

```ts
function assert(ok: boolean, message: string): void {
  if (!ok) throw new Error(message);
}

const source = toMotionColumns(rows);
const originalX = [...source.x];
const output = advanceScalar(source, 0.5);
assert(output.x.length === source.x.length, "Sai độ dài");
assert(source.x.every((value, i) => value === originalX[i]),
  "API trả mới không được sửa cột x đầu vào");
assert(output.x[0] === 1.25 && output.y[2] === 7,
  "Kết quả tính sai");

const empty = toMotionColumns([]);
assert(advanceScalar(empty, 1).x.length === 0,
  "Mảng rỗng phải được hỗ trợ");

let rejected = false;
try {
  toMotionColumns([
    { id: 1, x: 0, y: 0, vx: 1, vy: 1 },
    { id: 1, x: 0, y: 0, vx: 1, vy: 1 },
  ]);
} catch {
  rejected = true;
}
assert(rejected, "Phải phát hiện ID trùng");
```

Với kiểm thử tính chất (*property-based testing*), có thể sinh `N` ngẫu nhiên, bao gồm những `N` nằm ngay trước/sau bội số của độ rộng vector. So sánh kết quả từ triển khai vector với tham chiếu scalar; thêm trường hợp chia lô nhỏ rồi ghép lại, kiểm tra giá trị và ánh xạ entity. Nếu có nhiều thread, kiểm thử thêm điều kiện cập nhật chéo và điểm công bố snapshot.

## 18. Những nhầm lẫn thường gặp

1. **Tưởng mảng object đã là các giá trị số liên tiếp:** mảng tham chiếu liền nhau không đồng nghĩa các field của object nằm liền nhau.
2. **Tưởng typed array tự chạy SIMD:** `Float32Array` tạo layout phù hợp, nhưng JavaScript không cam kết vector hóa mọi vòng lặp.
3. **Đánh đồng loop unrolling và SIMD:** nhiều phép scalar được viết liên tiếp chưa chắc là một lệnh vector.
4. **Đo tốc độ lý thuyết theo số lane:** băng thông, tải dữ liệu, tail và overhead có thể giới hạn lợi ích.
5. **Cho rằng mọi vòng lặp đều độc lập:** prefix sum, trạng thái tích lũy hoặc alias có thể tạo phụ thuộc giữa các lượt.
6. **Ép số tiền sang float32 để tăng số lane:** có thể làm mất số nguyên và sai kết quả nghiệp vụ.
7. **Bỏ qua phần tail:** ghi/đọc ngoài mảng hoặc bỏ sót phần tử cuối.
8. **Dùng mask nhưng vẫn đọc lượng dữ liệu khổng lồ không dùng:** masked vector chưa chắc tốt cho tập quá thưa.
9. **Ghép hai component stores theo cùng dense index:** sparse set khác nhau có thể có thứ tự khác nhau; phải join theo entity hoặc bảo đảm cùng bảng archetype.
10. **Chia sẻ buffer mutable mà không đồng bộ:** SIMD không bảo đảm thread safety hay snapshot nguyên tử.
11. **Thay đổi thứ tự tổng dấu phẩy động mà không kiểm thử:** phép cộng float có thể khác kết quả sau khi vector reduction.
12. **Chỉ benchmark vòng SIMD:** chi phí chuyển AoS → SoA, chuẩn hóa, cấp phát và chuyển ngược output có thể lớn hơn lợi ích.
13. **Tưởng cột nào cũng nên tách riêng:** nếu ứng dụng luôn đọc toàn bộ trường cùng bản ghi, AoS hoặc AoSoA có thể hợp hơn.
14. **Coi API vector là chỉ thị CPU cố định:** runtime có thể dùng độ rộng khác hoặc fallback; phải xác minh hỗ trợ trên nền tảng mục tiêu.

## 19. Bài tập vận dụng

Một ứng dụng mô phỏng có **2.000.003 entity**. Mỗi entity có `Position(x,y)`, `Velocity(vx,vy)`, mã entity và cờ active. Movement được gọi hàng trăm lần mỗi giây; dashboard chỉ cần hiển thị một phần nhỏ các entity.

1. Mô tả hai cách lưu dữ liệu: `Entity[]` chứa object đầy đủ và SoA gồm các cột số; cho biết phần nào cần thiết cho Movement, phần nào chỉ phục vụ UI.
2. Thiết kế hợp đồng cho một `MotionBatch`: cùng độ dài, ánh xạ ID, loại số, đơn vị `dt`, điều kiện active, quyền ghi và hành vi khi dữ liệu không hợp lệ.
3. Viết phiên bản scalar theo SoA cho phép tính `x += vx * dt`, `y += vy * dt`; chọn rõ **trả giá trị mới** hay **sửa tại chỗ**. Kiểm thử với `N = 0, 1, 7, 8, 9`.
4. Giả sử vector có 256 bit và phần tử `float32`, hãy tính số lane và số phần tử tail của 2.000.003 entity; mô tả cách xử lý phần dư mà không đọc ngoài biên.
5. Khi chỉ 1% entity active, so sánh quét toàn bộ theo mask với gom active entity vào một tập chỉ số hoặc chunk riêng. Dự đoán chi phí chuẩn bị, cập nhật cấu trúc và tác động locality.
6. Tính payload số cần đọc/ghi cho một lượt Movement với bốn cột float32, hai cột được cập nhật; giải thích vì sao số byte tính được không nhất thiết bằng lượng byte truyền trên DRAM.
7. Viết một kiểm thử so sánh vòng scalar và vector theo sai số đã định nghĩa; thêm dữ liệu gần giới hạn float32, `NaN` và các mảng có độ dài khác nhau.
8. Thiết kế một benchmark có bốn biến thể AoS scalar, SoA scalar, SoA SIMD và AoSoA/chunk SIMD; đo cả chi phí chuyển dạng và cập nhật hàng trăm lượt.
9. Nếu hệ thống có nhiều worker, hãy đưa ra cách chia vùng ghi cho Movement và thời điểm dashboard nhận một snapshot nhất quán. Liên hệ với ECS read/write set và deferred structural changes.

**Gợi ý tự kiểm tra:** vector 256 bit với float32 có `256 / 32 = 8` lane; `2.000.003 = 250.000 × 8 + 3`, nên có **250.000 lượt vector đầy đủ** và **3 phần tử tail**. Trong mô hình truy cập bốn cột `float32` và ghi hai cột, payload logic của một lượt là `2.000.003 × 24 = 48.000.072 byte`, chưa tính cache line, write-allocate hay dữ liệu ID/active.

**Ghi nhớ:** SIMD giúp thực hiện một phép tính trên nhiều phần tử đồng nhất, nhưng hiệu quả phụ thuộc rất mạnh vào **bố trí dữ liệu và tính độc lập của vòng lặp**. SoA/AoSoA, kiểu số phù hợp, batch và cột component cùng thứ tự có thể làm đường xử lý thuận lợi cho vectorization; chúng không tự bảo đảm tăng tốc. Hãy bảo vệ ngữ nghĩa dữ liệu, xử lý tail, sai số và quyền sở hữu đúng cách, rồi đo toàn bộ pipeline để quyết định mức tối ưu cần thiết.
