# Tách xử lý từng biến thể khỏi vòng lặp có nhiều điều kiện

> **Chương:** Vòng lặp và SIMD  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Trọng tâm:** Nhận diện khi một vòng lặp nóng bị chi phối bởi nhiều nhánh lựa chọn theo loại dữ liệu, rồi tách thành các vòng lặp chuyên biệt hoặc những nhóm dữ liệu đồng nhất mà vẫn giữ định danh, thứ tự quan sát, hợp đồng đầu ra và tính đúng đắn.

Hãy hình dung một hệ thống mô phỏng cập nhật vị trí cho 500.000 thực thể. Có thực thể đứng yên, thực thể di chuyển tuyến tính, thực thể bị giảm tốc. Một hiện thực dễ viết là duyệt mọi thực thể và kiểm tra loại chuyển động trong từng lượt:

```typescript
for (let i = 0; i < count; i++) {
  if (kind[i] === 0) {
    // Đứng yên.
  } else if (kind[i] === 1) {
    // Chuyển động tuyến tính.
  } else if (kind[i] === 2) {
    // Chuyển động có hệ số giảm.
  }
}
```

Cách này **không mặc định sai hay chậm**. Nó giữ thứ tự đầu vào và thường là lựa chọn dễ hiểu nhất. Nhưng nếu đường xử lý này chạy liên tục trên một tập rất lớn, loại chuyển động thay đổi khó dự đoán và mỗi nhánh có công thức khác, vòng lặp có thể tốn chi phí điều kiện, khó tổ chức phép tính đồng nhất cho SIMD và không tận dụng tốt cache.

Một lựa chọn khác là **phân loại dữ liệu trước**, sau đó xử lý riêng:

```text
Vòng lặp hỗn hợp:
  [Static, Linear, Damped, Linear, Static, Damped, ...]
       mỗi phần tử lại chọn một nhánh

Sau phân nhóm:
  Static:  [ ... ]
  Linear:  [ ... ]  → vòng lặp Linear chuyên biệt
  Damped:  [ ... ]  → vòng lặp Damped chuyên biệt
```

Tuy nhiên, việc phân nhóm phải **đọc dữ liệu, tạo index hoặc di chuyển bản ghi**. Nếu nhóm chỉ được sử dụng một lần, chi phí chuẩn bị có thể vượt lợi ích. Nếu nhóm được dùng qua hàng trăm frame, việc sắp layout đồng nhất thường đáng cân nhắc hơn. Và nếu các thao tác phải xảy ra theo đúng thứ tự sự kiện, **đổi thứ tự xử lý có thể làm sai nghiệp vụ** ngay cả khi kết quả của từng phép toán là đúng.

Bài học này phát triển chiến lược tách biến thể thành một quyết định **theo workload**, liên hệ rõ đến hợp đồng dữ liệu của **Data-Oriented Programming (DOP)**, bố trí bộ nhớ AoS/SoA, ECS, locality, xử lý theo lô và SIMD.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt vòng lặp hỗn hợp có nhiều `if/switch` với các **vòng lặp chuyên biệt theo biến thể**.
2. Giải thích ảnh hưởng có thể có của **branch prediction**, locality, instruction footprint, compiler/JIT và SIMD mà không quy mọi nhánh thành một chi phí cố định.
3. Xác định khi nào các phần tử **độc lập**, cho phép xử lý khác thứ tự; khi nào **thứ tự và tác dụng phụ** bắt buộc phải giữ.
4. Viết và kiểm thử hai cách xử lý tương đương trên `TypedArray`: một vòng lặp `switch` và những vòng lặp riêng dựa trên nhóm chỉ số.
5. Xây phép **stable partition/counting scatter** để không làm mất ID/vị trí đầu ra.
6. Phân biệt **phân nhóm chỉ số** với **di chuyển dữ liệu vật lý** sang vùng liên tiếp thực sự.
7. Ước lượng chi phí chuẩn bị nhóm, bộ nhớ phụ, số lượt đọc và lợi ích khi nhóm được tái sử dụng.
8. Liên hệ kỹ thuật này với **ECS archetype/chunk**, thay đổi component, batch, masking và SIMD.
9. Thiết kế benchmark có đối chứng, xác minh đầu ra và quyết định tối ưu dựa trên workload thực.

## 2. “Biến thể” ở đây nghĩa là gì?

**Biến thể** là một trong các trường hợp dữ liệu cần một công thức hoặc quy tắc xử lý khác.

Ví dụ:

| Miền ứng dụng | Biến thể | Đường xử lý tương ứng |
| --- | --- | --- |
| Mô phỏng | Static / Linear / Damped | Không đổi vị trí / di chuyển thường / di chuyển giảm tốc |
| Xử lý ảnh | Grayscale / RGB / RGBA | Kernel theo số kênh |
| Sự kiện | Created / Updated / Deleted | Quy tắc thay đổi state khác nhau |
| Hình học | Circle / Rectangle / Polygon | Tính diện tích, giao cắt theo hình |
| Định giá | Standard / Discounted / Subscription | Công thức và ràng buộc theo chính sách |
| ECS | Có/không có một tập component | System chỉ xử lý entity có signature phù hợp |

Biến thể có thể được mã hóa bằng `enum`, trường phân biệt (*discriminant*), bitset signature, component presence hoặc một lựa chọn policy đã xác thực.

### 2.1. Không dùng giá trị sentinel thay cho contract khi có thể tránh

Ví dụ, `velocity=0` không nhất thiết nghĩa là entity `Static`. Một entity có Velocity bằng 0 vẫn có thể cần tham gia system di chuyển, va chạm hoặc tính toán theo thời gian. **Sự hiện diện của component** và **giá trị của nó** là hai trục khác nhau.

Tương tự, không nên suy loại thanh toán chỉ từ `amount=0`. Đường xử lý phải dựa trên phân loại nghiệp vụ có hợp đồng rõ.

### 2.2. Biến thể ít, nhiều hay thay đổi?

Phân nhóm thường dễ cân nhắc khi số biến thể **ít và ổn định**, chẳng hạn ba đến tám kernel. Nếu có hàng nghìn loại khác nhau và mỗi loại chỉ có một phần tử, sẽ sinh nhiều nhóm rất nhỏ, khiến overhead của dispatch, metadata và cấp phát có thể lớn hơn lợi ích.

## 3. Vòng lặp nhiều điều kiện gây chi phí gì?

Một nhánh `if` không tự động tạo “cache miss”, và CPU hiện đại có thể dự đoán nhánh rất tốt. Vấn đề thường nằm ở **tổng tác động của mẫu truy cập và mã máy**.

### 3.1. Branch prediction

CPU có thể dự đoán hướng nhánh dựa trên lịch sử. Nếu dữ liệu gần như đều là Linear, một nhánh phân loại có thể rất dễ dự đoán. Nếu biến thể thay đổi bất quy tắc giữa các lần lặp, việc dự đoán có thể khó hơn, gây pipeline flush hoặc những chi phí khác tùy vi kiến trúc.

Không có con số “mỗi `if` tốn N chu kỳ” đúng mọi CPU, compiler và dữ liệu. Một nhánh được dự đoán đúng có thể rẻ, còn compiler có thể tối ưu lựa chọn thành dạng không nhánh.

### 3.2. Mã kernel không đồng nhất

Khi một vòng lặp có nhiều đường xử lý, compiler/JIT phải cân nhắc:

- Những biến nào còn sống ở mỗi nhánh.
- Nhánh có đọc/ghi cùng bộ nhớ không.
- Có aliasing hoặc side effect khác nhau không.
- Có thể hoán đổi/thực hiện đồng thời các phép tính không.
- Có thể tạo một vector gồm nhiều phần tử cùng phép toán không.

Một vòng lặp chuyên biệt có thể giúp compiler nhìn thấy một công thức đều đặn hơn. Nhưng **không có bảo đảm** rằng JavaScript/TypeScript tự dùng SIMD khi đổi từ `switch` sang hai vòng lặp.

### 3.3. I-cache và locality

Nếu từng biến thể gọi một khối mã lớn, vòng lặp hỗn hợp có thể luân phiên giữa nhiều đường lệnh. Ngược lại, dữ liệu của từng nhóm có thể nằm rải rác. Tách vòng lặp có thể giảm chuyển đường lệnh, nhưng nếu nó phải truy cập theo **danh sách chỉ số gián tiếp** thì locality dữ liệu lại xấu hơn.

**Tối ưu nhánh và tối ưu bố trí bộ nhớ là hai vấn đề liên quan nhưng không đồng nhất.**

## 4. Ba chiến lược cần phân biệt

```mermaid
flowchart TD
    A["Tập phần tử có nhiều biến thể"] --> B{"Bố trí và thứ tự đã phù hợp?"}
    B -->|Có| C["Giữ một vòng lặp switch/if"]
    B -->|Không| D{"Chỉ xử lý một hoặc vài lượt?"}
    D -->|Ít lượt| E["Phân nhóm chỉ số, gọi kernel theo nhóm nếu đo có lợi"]
    D -->|Nhiều lượt| F["Xem xét lưu vật lý theo nhóm/archetype"]
    E --> G["Kiểm tra đúng kết quả và chi phí index"]
    F --> H["Cập nhật mapping/ownership khi loại thay đổi"]
    G --> I["Benchmark workload thực"]
    H --> I
```

| Chiến lược | Dữ liệu đặt ở đâu? | Điều kiện bên trong kernel | Chi phí chính |
| --- | --- | --- | --- |
| **Mixed loop** | Giữ thứ tự gốc | `switch/if` trên mỗi phần tử | Có thể khó dự đoán nhánh và vector hóa |
| **Grouped indices** | Dữ liệu vẫn ở vị trí gốc, tạo mảng chỉ số nhóm | Kernel có thể bỏ nhánh phân loại | Partition, indirection, scatter |
| **Physically grouped** | Sắp/đóng gói dữ liệu theo biến thể | Kernel chạy trên đoạn liên tiếp | Migration/reorder, mapping ID, dữ liệu dự phòng |

Có thể thêm một lựa chọn thứ tư: **không tách** mà dùng vector mask/branchless select nếu phần cứng và semantics phù hợp. Phần SIMD sẽ giải thích giới hạn của nó.

## 5. Thiết kế dữ liệu ví dụ: ba kiểu chuyển động

Để so sánh công bằng, ta dùng **cùng dữ liệu và cùng công thức** trong tất cả biến thể.

Một frame tính vị trí mới:

- `STATIC = 0`: giữ `x,y`.
- `LINEAR = 1`: `x' = x + vx*dt`, `y' = y + vy*dt`.
- `DAMPED = 2`: `x' = x + (vx*dt)*damping`, `y' = y + (vy*dt)*damping`.

`damping` là hệ số không âm và không lớn hơn 1 trong mô hình minh họa. Nó chỉ giảm **độ dời của frame**, không tự thay `vx/vy`.

### 5.1. Hợp đồng cột dữ liệu

```typescript
const STATIC = 0;
const LINEAR = 1;
const DAMPED = 2;

type MotionColumns = Readonly<{
  kind: Uint8Array;
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

type Positions = Readonly<{
  x: Float64Array;
  y: Float64Array;
}>;

function validateShape(
  data: MotionColumns,
  dt: number,
  damping: number
): void {
  const n = data.kind.length;

  if (
    data.x.length !== n ||
    data.y.length !== n ||
    data.vx.length !== n ||
    data.vy.length !== n
  ) {
    throw new RangeError("Các cột khác nhau về độ dài");
  }

  // Vị trí trong bảng chỉ số được mã hóa bằng Uint32.
  if (n > 0xffffffff) {
    throw new RangeError("Quá giới hạn chỉ số Uint32");
  }
  if (
    !Number.isFinite(dt) ||
    !Number.isFinite(damping) ||
    dt < 0 ||
    damping < 0 ||
    damping > 1
  ) {
    throw new RangeError("dt/damping không hợp lệ");
  }
}
```

Đây là mô hình **SoA**: `kind` và những trường số được lưu theo cột. Các typed array có layout phần tử xác định, khác với một `Array<object>` của JavaScript.

**Lưu ý về validation:** hàm trên kiểm tra **hình dạng và tham số**; nó chưa xác nhận mọi tọa độ/vận tốc hữu hạn. Dữ liệu từ nguồn không tin cậy phải được kiểm tra miền số và mã biến thể tại biên. Để so sánh hành vi hai thuật toán, cả hai phiên bản đều phải từ chối mã loại không hợp lệ. Các ví dụ giữ input ổn định trong một lời gọi.

### 5.2. Vì sao dùng `Float64Array`?

Mỗi phần tử chiếm 8 byte và có phạm vi số học rõ theo JavaScript. Chọn `Float32Array` có thể tiết kiệm payload nhưng thêm các điểm làm tròn khi ghi. Trong ví dụ này, ta muốn tập trung vào **thứ tự xử lý và bố trí**, không để sai số từ hai cách làm tròn khác nhau che khuất kiểm thử.

Việc chọn float32 hay float64 thật sự phải dựa trên miền dữ liệu và hợp đồng độ chính xác, không chỉ hiệu năng.

## 6. Baseline: một vòng lặp `switch` trên mọi phần tử

```typescript
function moveMixed(
  data: MotionColumns,
  dt: number,
  damping: number
): Positions {
  validateShape(data, dt, damping);

  // Output snapshot mới: không sửa input.
  const outX = data.x.slice();
  const outY = data.y.slice();

  for (let i = 0; i < data.kind.length; i++) {
    switch (data.kind[i]) {
      case STATIC:
        break;

      case LINEAR:
        outX[i] = data.x[i] + data.vx[i] * dt;
        outY[i] = data.y[i] + data.vy[i] * dt;
        break;

      case DAMPED:
        outX[i] =
          data.x[i] + (data.vx[i] * dt) * damping;
        outY[i] =
          data.y[i] + (data.vy[i] * dt) * damping;
        break;

      default:
        throw new RangeError(
          "Mã chuyển động không hợp lệ ở index " + i
        );
    }
  }

  return { x: outX, y: outY };
}
```

Đây là **đường cơ sở tốt** vì:

1. Tính từng entity đúng một lần theo thứ tự index gốc.
2. Không cần cấu trúc phụ để phân nhóm.
3. Dùng `slice` nhằm đảm bảo hàm không sửa input.
4. Giữ giá trị của entity `STATIC` vì output ban đầu là bản sao tọa độ.
5. Từ chối mã `kind` ngoài tập {0,1,2}.

Không nên tự thay baseline bằng một thiết kế phức tạp khi chưa có profiler cho thấy đây là đường nóng hoặc nhánh thực sự góp phần vào chi phí.

### 6.1. Một nhánh theo loại không phải điều kiện nghiệp vụ độc lập

Nếu một item là `DAMPED`, nó không đồng thời được xử lý như `LINEAR` trong ví dụ. Điều này khác với các điều kiện độc lập kiểu:

```typescript
if (isVisible) render();
if (needsAudit) audit();
if (hasDeadline) schedule();
```

Ba điều kiện trên **không loại trừ nhau**. Chuyển chúng thành một `switch` theo một loại duy nhất là thay đổi hành vi. Chỉ tách theo biến thể khi mô hình phân loại và sự giao nhau của điều kiện được định nghĩa rõ.

## 7. Stable grouping: phân nhóm chỉ số nhưng không đụng dữ liệu gốc

Để mỗi kernel không phải kiểm tra lại `kind`, ta tạo **mảng thứ tự index** gồm ba đoạn:

```text
kind:  [1,0,2,1,2,0,1]
index:  0 1 2 3 4 5 6

Group order:
  STATIC: [1,5]
  LINEAR: [0,3,6]
  DAMPED: [2,4]

order:  [1,5, 0,3,6, 2,4]
starts: [0,2,5,7]
```

`starts[k]` là vị trí bắt đầu nhóm `k`; `starts[k+1]` là cận trên không bao gồm phần tử cuối. Ta dùng **stable counting scatter**: trong mỗi nhóm, thứ tự tương đối của các index đầu vào được giữ nguyên.

### 7.1. Hiện thực có hai lượt quét

```typescript
type Grouping = Readonly<{
  order: Uint32Array;
  // [bắt đầu STATIC, LINEAR, DAMPED, kết thúc]
  starts: readonly [number, number, number, number];
}>;

function groupByKind(kind: Uint8Array): Grouping {
  const n = kind.length;
  if (n > 0xffffffff) {
    throw new RangeError("Quá giới hạn chỉ số Uint32");
  }

  const counts = new Uint32Array(3);

  // Pass 1: đếm số phần tử của mỗi biến thể.
  for (let i = 0; i < n; i++) {
    const k = kind[i];
    if (k > DAMPED) {
      throw new RangeError(
        "Mã chuyển động không hợp lệ ở index " + i
      );
    }
    counts[k]++;
  }

  const staticEnd = counts[STATIC];
  const linearEnd = staticEnd + counts[LINEAR];

  const starts = [
    0,
    staticEnd,
    linearEnd,
    n,
  ] as const;

  const cursor = [0, staticEnd, linearEnd];
  const order = new Uint32Array(n);

  // Pass 2: chèn ổn định theo thứ tự gốc.
  for (let i = 0; i < n; i++) {
    const k = kind[i];
    order[cursor[k]++] = i;
  }

  return { order, starts };
}
```

Cách này có chi phí thời gian \(O(N+K)\) với \(K=3\), và một `Uint32Array` dài `N` phần tử, tức **4N byte payload cho mảng index** (chưa tính các wrapper và metadata).

Nó **chỉ phân nhóm chỉ số**, không chuyển `x,y,vx,vy` đến địa chỉ mới. Do đó chưa thể khẳng định các phép đọc dữ liệu của một nhóm trở thành liên tiếp.

### 7.2. Tại sao cần stable?

Với input `[LINEAR(E3), LINEAR(E7)]`, danh sách index nhóm vẫn để E3 trước E7. Điều này hữu ích khi log hoặc test cần thứ tự trong cùng loại có thể dự đoán.

Tuy nhiên, **ổn định trong từng nhóm không đồng nghĩa giữ thứ tự toàn cục**. Một phần tử LINEAR ban đầu đứng trước STATIC nhưng sau grouping sẽ được tính sau STATIC nếu ta xử lý nhóm theo thứ tự mã. Khả năng đổi thứ tự chỉ hợp lệ khi các phần tử độc lập hoặc có hợp đồng xử lý phù hợp.

## 8. Hai vòng lặp kernel chuyên biệt theo nhóm chỉ số

```typescript
function moveGrouped(
  data: MotionColumns,
  dt: number,
  damping: number
): Positions {
  validateShape(data, dt, damping);

  const { order, starts } = groupByKind(data.kind);
  const outX = data.x.slice();
  const outY = data.y.slice();

  // STATIC: không cần tính, do output đã sao chép input.

  // LINEAR: vòng lặp chỉ có một công thức.
  for (let p = starts[1]; p < starts[2]; p++) {
    const i = order[p];
    outX[i] = data.x[i] + data.vx[i] * dt;
    outY[i] = data.y[i] + data.vy[i] * dt;
  }

  // DAMPED: công thức khác nhưng không có switch trong loop.
  for (let p = starts[2]; p < starts[3]; p++) {
    const i = order[p];
    outX[i] =
      data.x[i] + (data.vx[i] * dt) * damping;
    outY[i] =
      data.y[i] + (data.vy[i] * dt) * damping;
  }

  return { x: outX, y: outY };
}
```

Vòng lặp riêng có công thức đồng nhất nhưng truy cập `data.x[i]`, `data.vx[i]` và `outX[i]` qua **index trong `order`**. Nếu các index rải rác, CPU có thể không hưởng lợi từ spatial locality như một vòng quét trực tiếp.

**Không gọi đây là “SIMD tự động”.** Một compiler có thể không vector hóa gather/scatter rải rác; trong JavaScript, khả năng của JIT là chi tiết triển khai. Trường hợp grouped-indices có ý nghĩa khi giảm nhánh/dispatch hoặc khi nhóm được tái sử dụng, nhưng phải đo cả giá index và memory access.

### 8.1. Vòng xử lý STATIC đã biến mất, có phải giảm công việc không?

`moveMixed` đã bỏ qua phép tính cho `STATIC`, chỉ còn chi phí kiểm tra loại. `moveGrouped` vẫn phải **đếm và phân nhóm** STATIC để tạo order, dù không dùng một kernel cho nhóm này. Với nhiều entity STATIC, grouping mỗi frame có thể tốn công hơn việc chỉ `switch` và bỏ qua.

Nếu workload thường xuyên bỏ qua phần lớn entity, có thể cân nhắc lưu một **active set** riêng và duy trì nó khi trạng thái thay đổi, thay vì dựng lại tất cả nhóm mỗi frame.

## 9. Kiểm thử tương đương và mapping index

```typescript
import { strict as assert } from "node:assert";

const sample: MotionColumns = {
  kind: new Uint8Array([
    LINEAR, STATIC, DAMPED, LINEAR,
    DAMPED, STATIC, LINEAR,
  ]),
  x: new Float64Array([0, 10, 20, 30, 40, 50, 60]),
  y: new Float64Array([1, 11, 21, 31, 41, 51, 61]),
  vx: new Float64Array([1, 9, 2, -1, 4, 8, 3]),
  vy: new Float64Array([2, 9, -3, 5, -2, 8, 1]),
};

const grouping = groupByKind(sample.kind);
assert.deepEqual(Array.from(grouping.order), [
  1, 5, 0, 3, 6, 2, 4,
]);
assert.deepEqual(grouping.starts, [0, 2, 5, 7]);

const mixed = moveMixed(sample, 0.5, 0.25);
const grouped = moveGrouped(sample, 0.5, 0.25);

assert.deepEqual(
  Array.from(grouped.x),
  Array.from(mixed.x)
);
assert.deepEqual(
  Array.from(grouped.y),
  Array.from(mixed.y)
);

// STATIC giữ nguyên tọa độ.
assert.equal(grouped.x[1], 10);
assert.equal(grouped.y[5], 51);

// Công thức từng phần tử không bị trộn chỉ số.
assert.equal(grouped.x[0], 0.5);  // LINEAR
assert.equal(grouped.x[2], 20.25); // DAMPED: 2*0.5*0.25

// Input không bị sửa.
assert.equal(sample.x[0], 0);
assert.equal(sample.kind[2], DAMPED);
```

Phép kiểm thử trên dùng cùng công thức và thứ tự toán tử cho mỗi entity, không reduction trên toàn tập. Vì vậy, với những số nhỏ trong ví dụ, kết quả khớp hoàn toàn.

Với các kernel khác, đặc biệt khi đổi thứ tự reduction hoặc mức chính xác số thực, cần định nghĩa **sai số chấp nhận** thay vì mặc định bit-for-bit. Kiểm thử còn cần trường hợp dữ liệu rỗng, toàn một loại, mã loại không hợp lệ, cột khác độ dài và input có giá trị ngoài miền nghiệp vụ.

## 10. Chứng minh khi nào được đổi thứ tự xử lý

Tách theo biến thể thường **thay thứ tự toàn cục**:

```text
Thứ tự gốc:
  A(LINEAR), B(DAMPED), C(LINEAR), D(STATIC)

Thứ tự sau nhóm:
  D(STATIC), A(LINEAR), C(LINEAR), B(DAMPED)
```

Khi thao tác tính `out[i]` **chỉ đọc input ổn định** và **chỉ ghi vị trí output của chính i**, những phép tính cho các i khác nhau độc lập. Ta có thể tính theo thứ tự khác rồi ghi kết quả về index gốc, miễn:

- Mỗi index thuộc đúng một nhóm.
- Không có phần tử nào đọc output của phần tử khác trong cùng pha.
- Không có side effect phụ thuộc thứ tự.
- Không có callback, exception hoặc quyết định nghiệp vụ quan sát thứ tự thực thi.
- Việc làm tròn và công thức cho mỗi phần tử giữ nguyên.

### 10.1. Một phản ví dụ: giao dịch tài chính

```text
Sự kiện trên một tài khoản:
1. Nạp +100
2. Trừ phí -30
3. Rút -80 (có quy tắc từ chối nếu thiếu tiền)
```

Nếu nhóm “nạp” rồi “trừ phí” rồi “rút” mà đổi thứ tự, số dư trung gian và kết quả từ chối có thể khác. Dù cùng những con số cuối, **không thể tách theo loại sự kiện và reorder tự do**.

### 10.2. Một phản ví dụ: tác dụng phụ

```typescript
for (const command of commands) {
  if (command.type === "create") {
    await save(command);
  } else if (command.type === "notify") {
    await sendNotification(command);
  }
}
```

Nếu `notify` phụ thuộc `create` đã commit, đưa mọi `notify` vào vòng riêng có thể gửi thông báo trước dữ liệu tồn tại. Tách nhánh phải đi kèm mô hình transaction/outbox, dependency và barrier, không chỉ chia array.

### 10.3. Chỉ số đầu ra phải bảo toàn định danh

`order[p] = i` nghĩa là phần tử ở vị trí `p` của danh sách nhóm **đến từ vị trí `i` trong input**. Không được giả định `p` là entity ID. Trong ECS, khi row thay đổi do swap/compaction, mapping từ entity handle sang dense row còn cần cập nhật theo thế hệ/vòng đời riêng.

## 11. Mô hình chi phí: tiết kiệm nhánh chưa chắc bù được partition

Đặt:

- \(N\): số phần tử đầu vào.
- \(K\): số biến thể.
- \(P(N,K)\): thời gian đếm, phân nhóm và tạo index.
- \(M(N)\): thời gian vòng lặp hỗn hợp thực hiện một lượt tính.
- \(G(N)\): thời gian các kernel nhóm thực hiện một lượt tính **sau khi đã có index**.
- \(F\): số lượt/frame chạy trên cùng phân nhóm.

Mô hình thời gian:

\[
T_{\mathrm{mixed}}\approx F\cdot M(N)
\]

\[
T_{\mathrm{grouped}}\approx P(N,K)+F\cdot G(N)
\]

Việc phân nhóm có lợi **trong mô hình này** khi:

\[
P(N,K)<F\big(M(N)-G(N)\big)
\]

Nếu \(G(N)\ge M(N)\), phân nhóm không sinh lợi về thời gian theo mô hình, dù có thể vẫn cần vì tổ chức logic hoặc lập lịch riêng.

Nếu \(M(N)>G(N)\), điểm hoàn vốn sơ bộ:

\[
F_{\mathrm{break-even}}>
\frac{P(N,K)}{M(N)-G(N)}.
\]

**Không dùng các công thức này để dự đoán tốc độ chính xác**: cache, allocator, JIT, branch prediction, concurrency và kiểu truy cập có thể làm các đại lượng thay đổi theo \(N\), phân bố loại và môi trường.

### 11.1. Bộ nhớ phụ của grouped indices

`groupByKind` tạo `Uint32Array(N)`. Với \(N=1\,000\,000\), payload index là khoảng **4 MB thập phân**. Nó còn đọc `kind` hai lượt và vòng kernel tiếp tục đọc mảng index. Trong ví dụ `moveGrouped`, output `x,y` là hai bản sao Float64Array, cần thêm khoảng \(16N\) byte payload như baseline.

Nếu nhiều loại cùng giữ một bản sao index của toàn bộ tập, memory có thể tăng nhiều hơn dự kiến. Tốt hơn nên quản lý một **permutation/index registry** chia sẻ, có version khi phân loại thay đổi.

### 11.2. Ba trường hợp định tính

| Phân bố | Khả năng hiệu quả của mixed loop | Lợi ích grouped cần chứng minh |
| --- | --- | --- |
| 99% Linear, 1% khác | Nhánh thường dễ dự đoán | Grouping mỗi frame có thể quá đắt |
| Ba loại xen kẽ khó dự đoán | Nhánh có thể khó dự đoán hơn | Kernel riêng có thể giúp nếu chi phí index không quá lớn |
| Loại ổn định qua 1.000 frame | Mixed phải chọn loại mỗi frame | Grouping/physical packing một lần có thể được tái sử dụng |
| Loại thay đổi mỗi frame | Grouping phải dựng lại | Migration/partition có thể phá lợi ích |
| Mỗi loại chỉ vài phần tử | Vòng lặp nhỏ, dễ nằm cache | Nhiều nhóm gây overhead dispatch |
| Dữ liệu đã được sắp theo loại | Các nhánh dự đoán tốt, dữ liệu liên tiếp | Chỉ cần chạy các đoạn chuyên biệt, không cần tạo thêm order |

## 12. Khi nào cần di chuyển dữ liệu vật lý, không chỉ gom index?

Grouped indices tạo ra:

```text
Dữ liệu gốc:
  x:  [x0 x1 x2 x3 x4 x5 ...]
  vx: [v0 v1 v2 v3 v4 v5 ...]

Danh sách LINEAR:
  [0,3,6,8,...]

Kernel:
  x[0], x[3], x[6], x[8], ...
```

Các giá trị `x[0], x[3], x[6]` **không tự trở thành liên tiếp**. Chúng có thể nằm cách nhau nhiều cache line. Một kernel SIMD muốn nạp hàng loạt giá trị liên tiếp vẫn có thể gặp gather/scatter.

**Physically grouped data** tạo các cột đã sắp theo loại:

```text
Packed x:
  [x_static..., x_linear..., x_damped...]

Packed vx:
  [v_static..., v_linear..., v_damped...]

Packed sourceIndex:
  [index gốc của từng hàng packed]
```

Lúc này kernel LINEAR chạy trên một **đoạn liên tục của packed arrays**, thuận lợi cho stride, prefetch và khả năng vector hóa. Nhưng hệ thống phải trả chi phí:

- Sao chép/sắp lại dữ liệu ban đầu.
- Duy trì mapping index hoặc entity ID.
- Di chuyển dữ liệu khi một phần tử đổi loại.
- Chuyển kết quả về thứ tự API gốc nếu client cần.
- Quản lý một **nguồn sự thật** để tránh hai bản cùng mutable mà không đồng bộ.

Đây là cầu nối giữa xử lý vòng lặp theo biến thể với **archetype/chunk của ECS**.

## 13. Đóng gói theo biến thể một lần thành SoA liên tiếp

Dùng kết quả `groupByKind` để sao chép từng cột theo thứ tự mới. Mọi hàm ở phần này dùng lại `MotionColumns`, `Positions`, `Grouping` và hằng `STATIC/LINEAR/DAMPED` đã định nghĩa.

### 13.1. Dữ liệu packed và nguồn gốc từng hàng

```typescript
type PackedMotion = {
  sourceIndex: Uint32Array;
  starts: readonly [number, number, number, number];
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
};

function packByKind(data: MotionColumns): PackedMotion {
  // Kiểm tra hình dạng, dùng tham số hợp lệ làm placeholder.
  // Giá trị số đầu vào phải đã qua biên validation.
  validateShape(data, 0, 1);

  const { order, starts } = groupByKind(data.kind);
  const n = order.length;

  const packed: PackedMotion = {
    sourceIndex: order,
    starts,
    x: new Float64Array(n),
    y: new Float64Array(n),
    vx: new Float64Array(n),
    vy: new Float64Array(n),
  };

  for (let p = 0; p < n; p++) {
    const i = order[p];

    packed.x[p] = data.x[i];
    packed.y[p] = data.y[i];
    packed.vx[p] = data.vx[i];
    packed.vy[p] = data.vy[i];
  }

  return packed;
}
```

Sau bước này, các cột packed là **những buffer mới**, không alias với các cột nguồn. `sourceIndex` lưu mapping để trả kết quả theo thứ tự ban đầu.

Nếu đây là engine lâu sống, có thể lưu **entity ID/handle** thay vì index nguồn vốn thay đổi khi tập entity được sắp, xóa hoặc compact. Index nguồn trong ví dụ chỉ hợp lệ trong vòng đời snapshot đầu vào cố định.

### 13.2. Kernel chuyên biệt đọc/ghi liên tiếp

```typescript
function advancePackedInPlace(
  packed: PackedMotion,
  dt: number,
  damping: number
): void {
  if (
    !Number.isFinite(dt) ||
    !Number.isFinite(damping) ||
    dt < 0 ||
    damping < 0 ||
    damping > 1
  ) {
    throw new RangeError("dt/damping không hợp lệ");
  }

  const { x, y, vx, vy, starts } = packed;

  // STATIC [starts[0], starts[1]): giữ nguyên tọa độ.

  // LINEAR [starts[1], starts[2]): dữ liệu liên tiếp.
  for (let p = starts[1]; p < starts[2]; p++) {
    x[p] = x[p] + vx[p] * dt;
    y[p] = y[p] + vy[p] * dt;
  }

  // DAMPED [starts[2], starts[3]).
  for (let p = starts[2]; p < starts[3]; p++) {
    x[p] = x[p] + (vx[p] * dt) * damping;
    y[p] = y[p] + (vy[p] * dt) * damping;
  }
}

function unpackPositions(packed: PackedMotion): Positions {
  const n = packed.sourceIndex.length;
  const x = new Float64Array(n);
  const y = new Float64Array(n);

  for (let p = 0; p < n; p++) {
    const i = packed.sourceIndex[p];
    x[i] = packed.x[p];
    y[i] = packed.y[p];
  }

  return { x, y };
}
```

Ở đây `advancePackedInPlace` **cố ý mutable** và chỉ phù hợp khi một chủ sở hữu có quyền ghi buffer packed. Nó cập nhật tọa độ qua nhiều frame. Không được đồng thời gọi một hàm khác ghi những cột này mà không có quy tắc đồng bộ.

### 13.3. Kiểm chứng một frame với baseline

```typescript
const packed = packByKind(sample);
advancePackedInPlace(packed, 0.5, 0.25);

const restored = unpackPositions(packed);
const reference = moveMixed(sample, 0.5, 0.25);

assert.deepEqual(
  Array.from(restored.x),
  Array.from(reference.x)
);
assert.deepEqual(
  Array.from(restored.y),
  Array.from(reference.y)
);
```

Để so nhiều frame, phiên bản baseline cũng phải bắt đầu frame kế từ **tọa độ mới** của frame trước, giữ các cột vận tốc/loại và thực hiện cùng số bước. Không được so một packed workspace đã tiến 100 frame với một baseline luôn tính từ vị trí ban đầu.

### 13.4. Điểm mạnh và cái giá của packed storage

| Khía cạnh | Grouped indices | Physically packed SoA |
| --- | --- | --- |
| Đọc dữ liệu nguồn | Gián tiếp qua index | Liên tiếp trong đoạn nhóm |
| Chi phí xây ban đầu | Đếm + phân chỉ số | Đếm + phân chỉ số + copy các cột |
| Bộ nhớ thêm | Mảng index khoảng 4N byte | Index + nhiều bản sao cột |
| Kết quả đúng thứ tự nguồn | Ghi ngay về index gốc | Cần unpack/scatter hoặc mapping |
| Chạy nhiều frame | Có thể tái dùng index nếu loại không đổi | Có thể giữ packed làm nguồn sự thật |
| Đổi loại một entity | Sửa/rebuild nhóm index | Di chuyển hàng/chunk và mapping |
| Khả năng nạp vector liên tiếp | Bị hạn chế bởi gather/scatter | Thường thuận lợi hơn |
| Tính đúng đắn | Mỗi index xuất hiện đúng một lần | Mapping và mọi cột phải nhất quán |

Nếu chỉ có một phép tính rất nhẹ, **copy để pack có thể tốn hơn chính phép tính**. Nếu cùng layout được quét hàng trăm lượt, đầu tư vào packed storage có thể được bù lại.

## 14. Khi loại thay đổi: phân nhóm không còn là snapshot vĩnh viễn

Giả sử `entity E5` trước thuộc `LINEAR`, sau đó chịu ma sát và chuyển sang `DAMPED`.

Trong một danh sách chỉ số được xây từ frame trước, E5 vẫn nằm trong nhóm LINEAR. Nếu code chỉ sửa `kind[E5] = DAMPED` nhưng không rebuild/reindex, kernel sẽ áp dụng **sai công thức**.

Tùy cấu trúc:

- **Grouped index per frame:** rebuild sau khi loại thay đổi; dễ đúng nhưng tốn pass.
- **Danh sách nhóm duy trì incremental:** remove E5 khỏi nhóm LINEAR, add vào DAMPED; cần quản lý thứ tự, index và việc xóa.
- **Packed SoA:** di chuyển các cột của E5 sang vùng DAMPED, cập nhật mapping; có thể dùng swap-and-pop.
- **ECS archetype:** đổi tập component/signature, chuyển entity giữa archetype/chunk rồi cập nhật location.
- **Giữ cả hai loại trong một storage:** phân nhánh theo trạng thái động trong kernel; chấp nhận một phần nhánh để tránh migration quá thường xuyên.

### 14.1. Thay đổi giá trị khác thay đổi biến thể

Nếu một hạt `DAMPED` có vận tốc mới nhưng vẫn thuộc DAMPED, ta chỉ cập nhật dữ liệu `vx/vy` ở đúng vị trí. Không cần chuyển nhóm.

Nếu loại biến thể thay đổi, phải quản lý **cấu trúc phân nhóm**, vì nó quyết định hạt được chạy qua kernel nào. Đây là tương đồng trực tiếp với **value update vs structural change** trong ECS.

### 14.2. Đừng dùng index packed làm business ID

Khi swap-and-pop hoặc repack, vị trí packed của một entity khác có thể đổi. Cần ID ổn định cùng mapping `entityId → (group, row)`; với slot tái sử dụng, handle có generation giúp phát hiện tham chiếu cũ. Bất kỳ API hay database nào cũng không nên phụ thuộc row hiện tại như định danh bền vững.

## 15. Liên hệ ECS: xử lý theo archetype thay vì kiểm tra từng entity

Một hệ thống ECS thường có các component `Position`, `Velocity` và một số tag hoặc trường trạng thái mô tả cách xử lý.

Nếu storage lưu mọi entity vào một bảng chung:

```text
Entity A: Position, Velocity, mode=LINEAR
Entity B: Position, Velocity, mode=DAMPED
Entity C: Position, Velocity, mode=LINEAR
...
```

`MovementSystem` có thể phải đọc `mode` rồi chọn nhánh cho mỗi hàng. Một thiết kế khác là:

```text
Archetype / group LINEAR:
  entityIds[], posX[], posY[], velX[], velY[]

Archetype / group DAMPED:
  entityIds[], posX[], posY[], velX[], velY[]

Static entities:
  không cần có Velocity hoặc không thuộc Movement query
```

System có thể chạy kernel cho từng nhóm đồng nhất, quét các cột liên tiếp. Các lợi ích có thể gồm:

- Ít chọn nhánh theo biến thể bên trong vòng lặp nóng.
- Giảm dữ liệu của entity không thuộc query được đọc.
- Dữ liệu nóng trong chunk có cơ hội vừa cache hơn.
- Phân chia chunk thành batch cho worker dễ hơn.
- Kernel xử lý một công thức có thể thuận lợi cho vectorization.

### 15.1. Nhưng đổi biến thể có thể là structural migration

Nếu `DampedTag` được thêm/bỏ để phân loại, entity có thể chuyển archetype, khiến các component chung phải copy/move; location và entity bị swap phải cập nhật.

Nếu trạng thái Linear ↔ Damped thay đổi hàng nghìn lần mỗi frame, chi phí migration có thể lớn hơn chi phí nhánh ban đầu. Khi đó có thể giữ cùng một archetype và chọn nhánh theo trạng thái, hoặc dùng một pool riêng cho thành phần hay thay đổi.

### 15.2. Đừng tạo archetype cho mọi tổ hợp cờ nhỏ

Nếu có \(m\) tag độc lập, số tổ hợp signature lý thuyết có thể đến \(2^m\). Không phải mọi tổ hợp đều xuất hiện, nhưng nhiều nhóm hiếm có thể làm tăng metadata/chunk fragmentation và chi phí query.

Một lựa chọn hợp lý là **tách những biến thể có kernel nóng và vòng đời tương đối ổn định**, còn các cờ ít quan trọng hoặc thay liên tục vẫn là dữ liệu trong component.

## 16. SIMD cần một kernel đồng nhất và dữ liệu phù hợp

**SIMD (Single Instruction, Multiple Data)** cho phép một lệnh vector thực hiện cùng một loại phép toán trên nhiều lane dữ liệu. Ví dụ minh họa bốn lane `float32`:

```text
Vector X : [x0, x1, x2, x3]
Vector VX: [v0, v1, v2, v3]
dt      : [dt, dt, dt, dt]

Vector result:
  X + VX * dt
```

Một vòng lặp LINEAR quét `x[]` và `vx[]` liên tiếp có hình dạng tự nhiên cho phép toán này. Với AoS chứa `x,y,vx,vy` xen kẽ, compiler có thể cần thao tác tách/shuffle/gather hoặc dùng những cách khác. Với grouped indices, những giá trị `x[order[p]]` cũng có thể không liên tiếp.

**Không suy ra cứ viết hai vòng `for` là phần cứng chắc chắn dùng SIMD.** Cần biết ngôn ngữ, compiler, ISA, alignment, kiểu số, phụ thuộc dữ liệu và chính sách tối ưu của môi trường. JavaScript JIT có thể tối ưu vòng lặp, nhưng người viết TypeScript không có hợp đồng rằng chính mã này sẽ tự phát ra một tập lệnh SIMD nhất định.

### 16.1. Một vòng lặp SIMD có thể xử lý phần dư thế nào?

Nếu vector xử lý \(W\) phần tử mỗi lượt, còn nhóm có \(N\) phần tử, thường có:

- \(\lfloor N/W\rfloor\) lượt xử lý vector đầy đủ.
- \(N\bmod W\) phần tử ở **tail** cần vòng scalar hoặc mask.

Ví dụ với \(N=19\), \(W=8\): hai vector xử lý 16 phần tử và 3 phần tử tail.

Đừng đọc/ghi vượt biên để “làm tròn đủ vector”. Tail handling là một phần của hợp đồng bộ nhớ.

### 16.2. SIMD width khác cache line size

Vector width có thể là 128, 256, 512 bit hoặc dạng scalable; cache line có thể có kích thước khác. Không được đồng nhất “một lần SIMD load” với “một cache miss” hoặc “một cache line”. Việc truyền dữ liệu qua các tầng phụ thuộc layout và kiến trúc.

## 17. Mask, predication và branchless không luôn thay thế phân nhóm

Một kỹ thuật khác là tính các lane nhưng chỉ giữ kết quả của lane thuộc loại nào đó.

Mô hình:

```text
kind:        [LINEAR, DAMPED, LINEAR, STATIC]
linearMask:  [true,   false,  true,   false]
dampedMask:  [false,  true,   false,  false]

Tính vector ứng viên LINEAR
Tính vector ứng viên DAMPED
Chọn giá trị theo mask
```

Cách này có thể giúp xử lý tập hỗn hợp bằng SIMD **nếu ISA và kernel cho phép masked execution/select**. Nhưng có các đánh đổi:

1. Có thể phải **tính cả các nhánh** rồi chọn kết quả, tốn thêm phép toán.
2. Một số phép tính không hợp lệ trên lane không được chọn, ví dụ chia cho 0, truy cập địa chỉ không hợp lệ hoặc phát sinh exception.
3. Side effect không được thực hiện trên lane không thuộc loại.
4. Kết hợp nhiều biến thể có thể tăng register pressure và mã phức tạp.
5. Compiler có thể sinh nhánh ngay cả khi source code dùng toán tử điều kiện.

### 17.1. Ví dụ branchless scalar có giới hạn

```typescript
const selected = condition ? candidateA : candidateB;
```

Câu lệnh trên **không bảo đảm không có nhánh máy**. JavaScript chỉ đánh giá nhánh được chọn, còn CPU/JIT quyết định mã thực thi. Không thể thay thế vô điều kiện bằng:

```typescript
// Cẩn thận: tính cả A và B có thể đổi ngữ nghĩa.
const a = calculateA();
const b = calculateB();
const selected = condition ? a : b;
```

Nếu `calculateB()` ném lỗi hoặc ghi dữ liệu khi `condition=true`, hai đoạn không tương đương. **Branchless optimization không được tạo tác dụng phụ ở nhánh vốn không được thực hiện.**

### 17.2. CPU SIMD và GPU divergence

Trên GPU, các nhóm lane/threads thường thực thi theo những cơ chế SIMT, và rẽ nhánh không đồng nhất trong nhóm có thể gây divergence. Điều này có điểm tương đồng với nhu cầu gom các phần tử có cùng kernel, nhưng **không nên đánh đồng** cơ chế divergence GPU với branch prediction của CPU.

Một layout thuận lợi cho SIMD CPU chưa chắc tối ưu GPU, vì GPU còn có memory coalescing, shared memory, occupancy và scheduling đặc thù.

## 18. Dữ liệu đã chia sẵn: dispatch một lần cho cả chunk

Không nhất thiết mỗi frame phải dựng một permutation. Nếu nguồn **đã được lưu thành các chunk có loại đồng nhất**, system có thể gọi kernel một lần cho mỗi chunk.

```typescript
type MotionChunk =
  | Readonly<{
      kind: "linear";
      x: Float64Array;
      y: Float64Array;
      vx: Float64Array;
      vy: Float64Array;
    }>
  | Readonly<{
      kind: "damped";
      x: Float64Array;
      y: Float64Array;
      vx: Float64Array;
      vy: Float64Array;
      damping: number;
    }>
  | Readonly<{
      kind: "static";
      x: Float64Array;
      y: Float64Array;
    }>;

function processChunk(
  chunk: MotionChunk,
  dt: number
): void {
  // Ví dụ minh họa: các mảng thuộc workspace do caller sở hữu.
  switch (chunk.kind) {
    case "static":
      return;

    case "linear": {
      for (let i = 0; i < chunk.x.length; i++) {
        chunk.x[i] += chunk.vx[i] * dt;
        chunk.y[i] += chunk.vy[i] * dt;
      }
      return;
    }

    case "damped": {
      for (let i = 0; i < chunk.x.length; i++) {
        chunk.x[i] +=
          (chunk.vx[i] * dt) * chunk.damping;
        chunk.y[i] +=
          (chunk.vy[i] * dt) * chunk.damping;
      }
      return;
    }
  }
}
```

Mã trên giả định những chunk đã được validate: các mảng có **cùng độ dài**, `dt` và `damping` hữu hạn trong miền, mọi phần tử số hợp lệ, buffer chưa bị thay đổi bởi worker khác. Một implementation production nên kiểm tra các bất biến ấy ở **lúc tạo/nhận chunk**, tránh xử lý một chunk với các cột lệch độ dài.

`Readonly<MotionChunk>` chỉ hạn chế gán lại property ở compile time; typed array bên trong vẫn mutable. Hàm `processChunk` **cố ý sửa buffer tại chỗ**. Cần quyền sở hữu rõ và điểm đồng bộ khi công bố snapshot.

### 18.1. Dispatch một lần không có nghĩa không còn nhánh

Vẫn có `switch(chunk.kind)`, nhưng mỗi chunk có thể chứa hàng trăm hoặc hàng nghìn phần tử. Chi phí chọn nhánh được chia cho **nhiều phần tử**. Mức hiệu quả còn phụ thuộc kích thước chunk, mức đầy, tính cục bộ và scheduler.

### 18.2. Không tạo chunk quá nhỏ

Nếu mỗi chunk chỉ có một phần tử, thực chất ta chuyển chi phí nhánh từ vòng lặp sang một lời gọi hàm/dispatch cho từng phần tử, cộng thêm metadata. Chunk phù hợp nên gắn với:

- Working set/cache budget.
- Số entity có cùng variant.
- Chiều rộng vector và khả năng xử lý tail.
- Granularity của scheduler/worker.
- Chi phí thêm/bỏ/move giữa nhóm.
- Chênh lệch tải giữa các variant.

## 19. Khi các điều kiện không loại trừ nhau

Một sai lầm thường gặp là thấy nhiều `if` và lập tức chuyển thành danh sách `enum` độc quyền.

Ví dụ:

```typescript
if (isVisible[i]) {
  writeRenderData(i);
}
if (needsAudit[i]) {
  writeAuditEvent(i);
}
if (hasAlert[i]) {
  scheduleAlert(i);
}
```

Một entity có thể thỏa **cả ba** điều kiện; đây không phải ba variant độc quyền.

Có thể tách thành ba hệ thống/vòng lặp, nhưng lúc ấy cần hỏi:

- Mỗi hệ thống có được chạy độc lập không?
- Thứ tự render/audit/alert có ý nghĩa không?
- Có dùng chung một output mutable hoặc một resource không?
- Có phải duy trì ba danh sách active riêng không?
- Chi phí xây/đồng bộ những danh sách này là bao nhiêu?

### 19.1. Phân nhóm theo bitmask của tập điều kiện

Nếu các điều kiện độc lập nhưng số lượng nhỏ, một hướng là biểu diễn tập cờ bằng bitmask và nhóm theo chữ ký. Tuy nhiên, \(m\) cờ có thể tạo tối đa \(2^m\) tổ hợp. Việc có quá nhiều nhóm sẽ làm giảm lợi ích batching.

**Chỉ tạo biến thể độc quyền khi hợp đồng thực sự nói rằng mỗi phần tử được xử lý theo đúng một kernel tại pha ấy.**

### 19.2. Tách nhiều pass có thể tăng traffic

Vòng lặp gốc đọc một bản ghi rồi thực hiện ba thao tác. Nếu tách thành ba vòng lặp quét toàn bộ dữ liệu, nó có thể đọc cùng các trường ba lần, tăng chi phí memory. Lợi ích giảm nhánh phải bù được những lần quét đó.

Nếu mỗi biến thể có **danh sách active nhỏ, được duy trì sẵn**, ba vòng có thể chỉ đọc đúng những phần tử liên quan, làm giảm lượng công việc. Ngược lại, nếu phải mỗi frame quét toàn tập ba lần để lọc, có thể không đáng.

## 20. Branch prediction và locality thường tương tác

Tách kernel không chỉ nhằm “giảm `if`”. Một hệ thống tốt có thể cải thiện:

- **Instruction locality:** chạy một đoạn mã chuyên biệt liên tục.
- **Data locality:** lưu những field nóng của nhóm gần nhau.
- **Prefetch:** tạo chuỗi địa chỉ có bước đều.
- **Vectorization:** công thức và kiểu dữ liệu giống nhau qua nhiều phần tử.
- **Working set:** bỏ qua các cột hoặc entity không cần cho một kernel.

Nhưng cũng có mặt trái:

- Dựng lại nhóm làm tăng vòng duyệt và allocation.
- Indirection/gather làm dữ liệu kém tuần tự.
- Di chuyển giữa nhóm có thể phá cache nóng và cập nhật nhiều index.
- Các nhóm nhỏ tạo overhead gọi hàm và tail.
- Sắp xếp hoặc phân loại có thể làm mất thứ tự xử lý quan trọng.
- Bỏ qua việc đo có thể dẫn đến “tối ưu” chậm hơn baseline.

### 20.1. Tránh lập luận chỉ dựa vào số nhánh trong source

Cùng một `if` có thể trở thành branch, conditional move hoặc phép chọn vector tùy compiler/ISA. Phân bố dữ liệu có thể khiến predictor đoán rất tốt. Một hàm đa hình với dispatch theo loại cũng có thể được JIT inline khi hình dạng ổn định.

Điều có giá trị là **đo thời gian, cache metrics, branch events (nếu có) và kết quả**. Đừng giả định thay `switch` bằng một bảng function sẽ nhanh hơn; các lời gọi gián tiếp còn có thể khó inline.

## 21. Duy trì dữ liệu nhóm qua nhiều lượt: nguồn sự thật và version

Một phép phân nhóm được xây tại thời điểm \(t_0\) chỉ đúng nếu:

- Số entity không thay đổi theo cách ảnh hưởng index nguồn.
- Trường `kind` không đổi, hoặc mọi thay đổi đã được đồng bộ vào grouping.
- Mapping source index/ID vẫn còn hiệu lực.
- Dữ liệu packed được cập nhật đúng chỗ.
- Những consumer khác không sửa một bản sao dẫn xuất mà không báo về nguồn sự thật.

Ví dụ:

```text
frame 0:
  kind[E3] = LINEAR
  packed row 17 thuộc LINEAR

frame 1:
  gameplay thay kind[E3] = DAMPED

Nếu packed không chuyển E3:
  kernel LINEAR vẫn xử lý E3 bằng công thức cũ.
```

Một hệ thống có thể giữ:

```text
sourceOfTruth: packed SoA
location[EntityHandle] = (variant, chunk, row)
variantVersion = n
```

Khi thay loại, cập nhật structural mapping tại barrier. Một snapshot UI được tạo từ nguồn dữ liệu sau commit, thay vì giữ một bản `kind[]` riêng có thể bị sửa tự do.

### 21.1. Lưu version cho index nhóm

Nếu grouping được tạo từ một tập entity snapshot, có thể lưu `generation/frameVersion`. Trước khi dùng lại nhóm, kiểm tra version đầu vào còn khớp. Đây là cơ chế phát hiện stale grouping, **không thay thế việc duy trì mapping đúng**.

### 21.2. Không xóa dữ liệu theo index khi entity có vòng đời

Trong ECS, dense row có thể thay đổi do swap-and-pop. Khi enqueue lệnh đổi loại, nên lưu **EntityHandle** có generation thay vì vị trí packed hiện tại. Đến structural barrier, engine resolve handle, validate nó còn sống rồi mới thực hiện migration.

## 22. Giữ đúng thứ tự, lỗi và tính xác định

Có ba khía cạnh khác nhau cần kiểm tra.

### 22.1. Thứ tự kết quả

Ví dụ `moveGrouped` ghi vào `outX[i]` và `outY[i]` theo **vị trí nguồn**, nên dù tính DAMPED sau LINEAR, mảng đầu ra có cùng thứ tự entity như đầu vào. `unpackPositions` cũng dùng `sourceIndex` để khôi phục thứ tự.

Nhưng nếu code chỉ `push` kết quả của từng nhóm vào một array mới, thứ tự sẽ thành `STATIC → LINEAR → DAMPED`. Điều đó chỉ được chấp nhận khi contract đầu ra cho phép sắp theo loại hoặc kèm mapping rõ ràng.

### 22.2. Thứ tự lỗi và callback

Baseline `moveMixed` có thể phát hiện mã loại không hợp lệ khi xử lý đến index đó. `moveGrouped` kiểm tra toàn bộ `kind` ở pass phân nhóm **trước khi thực hiện bất kỳ phép tính nào**.

Nếu hàm thuần không có tác dụng phụ và không công bố output partial, cả hai đều có thể từ chối đầu vào sai, nhưng **thời điểm throw và lượng công việc trước lỗi khác nhau**. Nếu trong kernel có log, callback hay ghi DB, sự khác biệt có thể quan sát được.

Cách thiết kế an toàn là:

1. Xác thực dữ liệu chưa tin cậy ở một **biên riêng**.
2. Phân nhóm chỉ trên dữ liệu đã có hợp đồng.
3. Giữ kernel thuần hoặc mutation cục bộ có owner rõ.
4. Công bố kết quả sau khi mọi nhóm hoàn tất và postcondition đạt.
5. Định nghĩa thứ tự sự kiện/callback, không dựa vào thứ tự ngẫu nhiên của nhóm.

### 22.3. Tính xác định của reduction

Nếu kernel mỗi phần tử độc lập, đổi thứ tự chạy có thể giữ kết quả từng phần tử. Nhưng nếu có tổng hợp:

\[
S=\sum_i x_i
\]

với số thực nhị phân, đổi thứ tự cộng có thể thay kết quả do tính không kết hợp tuyệt đối:

\[
(a+b)+c \ne a+(b+c)
\]

ở mức bit. Chạy reduction theo nhóm cũng có thể thay thứ tự cộng. Nếu yêu cầu tái lập chính xác, cần thiết kế quy tắc reduction, kiểu số và thứ tự merge các partial totals. Với tiền tệ dùng số nguyên/decimal chính xác theo hợp đồng, vẫn phải kiểm tra tràn miền và quy tắc làm tròn.

Không nên tuyên bố “mọi cách grouping tương đương hoàn toàn” khi có reduction hoặc tác dụng phụ.

## 23. Quyền sở hữu buffer và mutation theo pha

Dữ liệu SoA của hàng trăm nghìn entity có thể được cập nhật nhanh bằng các vòng lặp mutable. Nhưng nên **giới hạn quyền ghi**:

```mermaid
flowchart LR
    A["Input snapshot đã validate"] --> B["Pack/lookup thuộc owner của pha"]
    B --> C["Các kernel nhóm đọc/ghi vùng riêng"]
    C --> D["Kiểm tra bất biến và hoàn tất"]
    D --> E["Publish snapshot/DTO"]
```

`moveMixed` và `moveGrouped` trả output mới, không sửa input. `advancePackedInPlace` lại sửa workspace packed để không tạo nhiều output buffer qua các frame. Hai phong cách đều có thể đúng nếu interface nêu rõ:

- Hàm nào tạo bản sao và hàm nào cập nhật tại chỗ.
- Ai là owner duy nhất của vùng mutable.
- Các view/`subarray` có thể alias nhau hay không.
- Khi nào các consumer được đọc snapshot mới.
- Một lần tính thất bại giữa chừng có thể để lại trạng thái partial không.

### 23.1. Mutation nội bộ không tự có tính nguyên tử

Nếu kernel cập nhật 100.000 phần tử nhưng đến phần tử thứ 80.000 gặp lỗi, workspace có thể đã cập nhật phần lớn. Nếu cần all-or-nothing, hãy tính vào output tạm và commit sau validation, hoặc dùng cơ chế rollback phù hợp.

Một vùng tạm trong trường hợp này **không phải bản sao thừa vô nghĩa**: nó bảo vệ hợp đồng trạng thái quan sát được.

### 23.2. Tránh alias giữa input và output ngoài ý muốn

Một `Float64Array.subarray()` chia sẻ buffer với nguồn. Nếu output cần là snapshot độc lập, dùng một buffer mới hoặc `slice()`. Nếu tối ưu zero-copy, phải chuyển giao hoặc giới hạn quyền sở hữu, không chỉ gắn `Readonly` ở TypeScript rồi cho rằng data bất biến.

## 24. Nhiều worker: phân nhóm giúp lập lịch nhưng không tự giải quyết race

Khi đã có những nhóm kernel, hệ thống có thể phân chia các chunk trong mỗi nhóm cho nhiều worker:

```text
LINEAR:
  worker 0 → chunk L0
  worker 1 → chunk L1

DAMPED:
  worker 2 → chunk D0
  worker 3 → chunk D1
```

Điều kiện cần:

- Mỗi worker ghi vào **vùng output riêng** hoặc có đồng bộ theo đúng hợp đồng.
- Input đọc chung phải ổn định trong pha tính.
- Không worker nào đang quét chunk bị di chuyển/reallocate ở nơi khác.
- Structural changes được áp dụng tại barrier sau khi các worker kết thúc.
- Partial reductions được gộp theo thứ tự phù hợp với yêu cầu xác định.

### 24.1. False sharing khác data race

Hai worker có thể sửa hai ô khác nhau nhưng nằm trong cùng cache line, gây coherence traffic gọi là **false sharing**. Nó có thể làm giảm throughput dù về logic hai worker không ghi cùng ô.

Nếu cả hai cùng sửa một ô mà không có đồng bộ phù hợp, đó lại là **data race/vi phạm an toàn đồng thời**. Padding hoặc chia chunk theo cache line có thể giảm false sharing, nhưng không thay thế atomic/locks/ownership khi có data race.

### 24.2. Cân bằng tải giữa các biến thể

Nếu 99% entity thuộc LINEAR, giao cả LINEAR cho một worker còn DAMPED cho một worker có thể mất cân bằng. Có thể chia mỗi nhóm thành **nhiều chunk vừa phải**, phát công việc theo scheduler, đồng thời giữ code kernel chuyên biệt.

Đừng chia nhỏ đến mức mỗi chunk một entity: overhead lịch và đồng bộ có thể vượt lợi ích.

## 25. So sánh theo mô hình chi phí toàn pipeline

Một hệ thống chọn layout nên tính cả ba giai đoạn:

\[
T_{\mathrm{total}}
=
T_{\mathrm{prepare}}
+
T_{\mathrm{process}}
+
T_{\mathrm{publish}}
\]

Với một vòng lặp hỗn hợp, `prepare` có thể gần bằng không. Với phân nhóm chỉ số, `prepare` gồm count/scatter. Với packed storage, nó gồm thêm copy dữ liệu và cập nhật mapping. Với ECS, có thể phát sinh **migration cost** giữa các frame.

`publish` cũng quan trọng: nếu API yêu cầu kết quả theo ID gốc, packed storage phải scatter/unpack hoặc tạo view có mapping.

### 25.1. Một ví dụ hoàn vốn giả định

Giả sử từ **phép đo thực tế trên một máy cụ thể** (các con số dưới đây chỉ là minh họa tính toán, không phải benchmark):

- Xây nhóm tốn 12 ms.
- Mixed kernel tốn 5 ms/frame.
- Grouped kernel sau khi xây nhóm tốn 4 ms/frame.

Nếu nhóm bất biến trong 20 frame:

\[
T_{\mathrm{mixed}}=20\times5=100\ \mathrm{ms}
\]

\[
T_{\mathrm{grouped}}=12+20\times4=92\ \mathrm{ms}
\]

Lợi ích lý thuyết là 8 ms tổng cộng cho 20 frame. Nếu chỉ dùng 5 frame:

\[
T_{\mathrm{mixed}}=25\ \mathrm{ms},\quad
T_{\mathrm{grouped}}=12+20=32\ \mathrm{ms}.
\]

Nhóm lại chậm hơn. Bài học là **cần tính số lần tái sử dụng**, không chỉ so thời gian hai kernel sau khi group đã được xây.

### 25.2. Byte di chuyển và bộ nhớ phụ

Với một triệu entity, bốn cột `Float64Array` `x,y,vx,vy` chiếm khoảng:

\[
4\times 1\,000\,000\times8
=32\,000\,000\ \mathrm{byte}
\]

chưa kể `kind[]`. Pack sang bốn cột mới có thể tạm thời giữ thêm khoảng **32 MB payload**, cộng ít nhất **4 MB** cho mapping index, nếu cả nguồn và bản packed cùng tồn tại.

Nếu packed trở thành nguồn sự thật lâu sống, có thể giải phóng bản gốc khi không còn consumer; nếu cố giữ hai bản mutable song song, chi phí RAM và đồng bộ có thể lớn hơn lợi ích.

**Không quy byte payload thành byte DRAM thực tế**: cache, prefetch, write-allocate/write-back và mức độ tái sử dụng ảnh hưởng lưu lượng ở từng cấp.

## 26. Benchmark có đối chứng: so cùng dữ liệu, cùng kết quả

Để biết tách variant có lợi, benchmark cần so:

1. `moveMixed`: chọn loại trong một vòng lặp.
2. `moveGrouped`: dựng nhóm mỗi lượt rồi chạy các kernel theo index.
3. `packByKind` + `advancePackedInPlace`: trả chi phí pack một lần, dùng nhiều frame, rồi unpack nếu cần.

Không được chỉ đo `advancePackedInPlace` mà bỏ chi phí pack, rồi kết luận toàn hệ thống nhanh hơn nếu thực tế phải pack mỗi frame.

### 26.1. Tạo dữ liệu có thể tái lập

```typescript
type Distribution =
  | "random"
  | "blocks"
  | "mostly-linear";

function makeWorkload(
  n: number,
  distribution: Distribution
): MotionColumns {
  if (
    !Number.isSafeInteger(n) ||
    n < 0 ||
    n > 0xffffffff
  ) {
    throw new RangeError("n không hợp lệ");
  }

  const kind = new Uint8Array(n);
  const x = new Float64Array(n);
  const y = new Float64Array(n);
  const vx = new Float64Array(n);
  const vy = new Float64Array(n);

  let state = 123456789;

  for (let i = 0; i < n; i++) {
    // PRNG đơn giản phục vụ benchmark có thể tái lập,
    // không dùng cho mật mã hoặc bảo mật.
    state =
      (Math.imul(state, 1664525) + 1013904223) >>> 0;

    if (distribution === "random") {
      kind[i] = state % 3;
    } else if (distribution === "blocks") {
      kind[i] = Math.floor(i / 512) % 3;
    } else {
      kind[i] = state % 100 < 98
        ? LINEAR
        : state % 2 === 0
          ? STATIC
          : DAMPED;
    }

    x[i] = i % 101;
    y[i] = i % 67;
    vx[i] = (i % 11) - 5;
    vy[i] = (i % 7) - 3;
  }

  return { kind, x, y, vx, vy };
}
```

Các phân bố giúp kiểm tra ba giả thuyết:

- **Random:** loại xen kẽ khó dự đoán hơn (nhưng không có gì bảo đảm mức branch miss của CPU).
- **Blocks:** nhiều entity liền nhau cùng loại, branch predictor có thể hoạt động tốt và dữ liệu gốc có locality tốt.
- **Mostly-linear:** gần như mọi entity đi qua cùng kernel; grouping có thể không cần thiết.

### 26.2. Xác minh kết quả trước khi đo

```typescript
const input = makeWorkload(4097, "random");

const expected = moveMixed(input, 0.25, 0.8);
const actual = moveGrouped(input, 0.25, 0.8);

assert.deepEqual(
  Array.from(actual.x),
  Array.from(expected.x)
);
assert.deepEqual(
  Array.from(actual.y),
  Array.from(expected.y)
);

const workspace = packByKind(input);
advancePackedInPlace(workspace, 0.25, 0.8);
const unpacked = unpackPositions(workspace);

assert.deepEqual(
  Array.from(unpacked.x),
  Array.from(expected.x)
);
assert.deepEqual(
  Array.from(unpacked.y),
  Array.from(expected.y)
);
```

`4097` là kích thước cố ý **không chia hết** cho nhiều chiều vector/chunk thường gặp. Nó giúp kiểm tra index cuối/tail bên cạnh các trường hợp rỗng và một loại duy nhất.

### 26.3. Đo grouped và mixed end-to-end cho một lượt

```typescript
function timePositions(
  label: string,
  run: () => Positions,
  repetitions: number
): void {
  if (
    !Number.isSafeInteger(repetitions) ||
    repetitions < 1
  ) {
    throw new RangeError("repetitions không hợp lệ");
  }

  let checksum = 0;

  // Warm-up sơ bộ, không phải quy trình benchmark hoàn chỉnh.
  for (let i = 0; i < 3; i++) {
    const r = run();
    checksum += r.x[0] ?? 0;
  }

  const started = performance.now();

  for (let i = 0; i < repetitions; i++) {
    const r = run();
    checksum += r.x[0] ?? 0;
    checksum += r.y[r.y.length - 1] ?? 0;
  }

  const elapsedMs = performance.now() - started;

  console.log({
    label,
    elapsedMs,
    perRunMs: elapsedMs / repetitions,
    checksum,
  });
}

const benchInput = makeWorkload(200_000, "random");

timePositions(
  "mixed",
  () => moveMixed(benchInput, 0.25, 0.8),
  15
);

timePositions(
  "grouped (including grouping)",
  () => moveGrouped(benchInput, 0.25, 0.8),
  15
);
```

Mã đo dùng `performance.now()` ở môi trường hỗ trợ API này, và chỉ là **khung benchmark minh họa**. Kết quả không dự đoán được nếu chưa chạy trên máy thực. Nó đo cả việc tạo output; với `moveGrouped` còn đo cả việc dựng `order`. Đây là cách so phù hợp với tình huống **phân nhóm lại mỗi lần**.

### 26.4. So nhiều frame đúng cách

```typescript
function simulateMixedFrames(
  initial: MotionColumns,
  frames: number,
  dt: number,
  damping: number
): Positions {
  let currentX = initial.x;
  let currentY = initial.y;

  for (let frame = 0; frame < frames; frame++) {
    const next = moveMixed(
      {
        kind: initial.kind,
        x: currentX,
        y: currentY,
        vx: initial.vx,
        vy: initial.vy,
      },
      dt,
      damping
    );
    currentX = next.x;
    currentY = next.y;
  }

  return { x: currentX, y: currentY };
}

function simulatePackedFrames(
  initial: MotionColumns,
  frames: number,
  dt: number,
  damping: number
): Positions {
  const packed = packByKind(initial);

  for (let frame = 0; frame < frames; frame++) {
    advancePackedInPlace(packed, dt, damping);
  }

  return unpackPositions(packed);
}

const sharedInput = makeWorkload(1024, "blocks");
const byMixed = simulateMixedFrames(
  sharedInput, 10, 0.125, 0.75
);
const byPacked = simulatePackedFrames(
  sharedInput, 10, 0.125, 0.75
);

assert.deepEqual(
  Array.from(byMixed.x),
  Array.from(byPacked.x)
);
assert.deepEqual(
  Array.from(byMixed.y),
  Array.from(byPacked.y)
);
```

Hai hàm mô phỏng từ **cùng snapshot ban đầu**, qua cùng số frame, dùng cùng tham số. `simulatePackedFrames` bao gồm pack và unpack; nếu ứng dụng thật giữ packed làm nguồn sự thật và chỉ publish sau nhiều frame, có thể đo tách các giai đoạn để thấy chỗ nào tốn chi phí.

Trong sản phẩm, số frame, phân bố loại và trường vận tốc có thể thay đổi, nên bài đo cần bao gồm cả **chi phí migration khi loại đổi**, không chỉ trạng thái ổn định.

### 26.5. Chỉ số nên đo

| Chỉ số | Câu hỏi |
| --- | --- |
| End-to-end latency | Toàn pha/khung hình có nhanh hơn không? |
| Throughput | Số entity thực sự xử lý/giây? |
| Branch mispredictions | Nhánh khó đoán có phải nút thắt? (nếu profiler hỗ trợ) |
| Instructions/cycles | Kernel chuyên biệt có ít chi phí thực thi hơn? |
| L1/LLC misses | Grouping có làm tăng lookup gián tiếp không? |
| Memory bandwidth | Dữ liệu copy/pack có gây thêm traffic? |
| Peak memory/allocations | Buffer nhóm có vượt ngân sách? |
| Query/migration cost | Loại thay đổi gây bao nhiêu chuyển cấu trúc? |
| Worker utilization | Chia nhóm có tạo mất cân bằng tải? |
| Correctness | Tất cả ID, giá trị và thứ tự theo hợp đồng có đúng? |

**L1 miss không đồng nghĩa một lần truy cập DRAM**; phải dùng counter ở tầng thích hợp nếu muốn suy ra lưu lượng bộ nhớ ngoài.

## 27. Những ngộ nhận thường gặp

**“Vòng lặp có `if` chắc chắn chậm.”** Không. Nhánh có thể dễ dự đoán hoặc được compiler tối ưu. Với dữ liệu nhỏ, mixed loop thường đơn giản và hiệu quả.

**“Tách thành nhiều vòng lặp sẽ tự động SIMD.”** Không. Cần layout thuận lợi, compiler/ISA hỗ trợ và không có phụ thuộc cản trở vectorization.

**“Có mảng chỉ số theo loại thì các phần tử của loại ấy nằm cạnh nhau trong RAM.”** Không. Grouped indices vẫn đọc dữ liệu gốc gián tiếp; cần packed storage để tạo cột liên tiếp thực sự.

**“Partition chỉ có lợi mà không tốn gì.”** Không. Nó đọc dữ liệu, tạo index, cấp phát và có thể phải cập nhật mỗi frame.

**“Stable grouping giữ nguyên thứ tự thực thi toàn cục.”** Không. Nó chỉ giữ thứ tự tương đối **trong từng nhóm**. Thứ tự giữa các nhóm thay đổi.

**“Mọi phép tính từng item đều được reorder tùy ý.”** Không nếu có shared state, side effect, exception order, reduction hoặc giao dịch phụ thuộc thứ tự.

**“Một SIMD mask luôn rẻ hơn một nhánh.”** Không. Mask có thể tính cả đường không được chọn, dùng thêm tài nguyên và không loại được mọi lỗi/side effect.

**“Đổi loại chỉ cần sửa byte `kind`.”** Không nếu grouping/index/archetype đã được xây từ loại cũ; phải cập nhật cấu trúc phân loại tương ứng.

**“Mỗi entity luôn có đúng một loại biến thể.”** Chỉ khi domain contract xác định như vậy; nhiều điều kiện có thể đồng thời đúng.

**“Bỏ `STATIC` khỏi kernel nghĩa là không cần duyệt chúng.”** Không nếu mỗi frame vẫn quét toàn bộ để xây lại danh sách nhóm; muốn tránh, cần active set được duy trì.

**“Có SoA là CPU chắc chắn không bao giờ cache miss.”** Không. Dữ liệu có thể vượt cache và chịu prefetch/TLB/bandwidth constraints.

**“Grouped code nhanh hơn trong microbenchmark nghĩa là toàn sản phẩm nhanh hơn.”** Không. Cần tính pack/migrate, output mapping, scheduler, I/O và chi phí bảo trì.

**“Cứ có nhiều variant thì phải tạo nhiều archetype.”** Không. Quá nhiều nhóm nhỏ có thể tăng fragmentation, metadata và structural churn.

## 28. Checklist trước khi tách vòng lặp

| Câu hỏi | Điều cần xác minh |
| --- | --- |
| **Dữ liệu** | Biến thể có discriminant hợp lệ, rõ ràng không? Các điều kiện có thực sự loại trừ nhau? |
| **Workload** | Có bao nhiêu entity, bao nhiêu variant, mỗi variant chiếm tỷ lệ nào? |
| **Độc lập** | Có được đổi thứ tự phần tử không? Có reduction/side effect/shared state không? |
| **Thứ tự kết quả** | Cần output theo input index, entity ID hay theo nhóm? |
| **Chuẩn bị nhóm** | Phải rebuild mỗi frame hay có thể duy trì lâu dài? |
| **Layout** | Mảng index gián tiếp hay packed SoA liên tiếp? |
| **Thay đổi loại** | Có mapping/version/structural barrier khi biến thể đổi? |
| **SIMD** | Kernel có công thức đồng nhất, dữ liệu contiguous, tail handling và ngữ nghĩa số phù hợp? |
| **Ownership** | Ai được sửa buffer, ai giữ snapshot, có alias writable không? |
| **Đồng thời** | Chunk/worker nào được ghi những vùng nào? Có false sharing không? |
| **Lỗi** | Error order/partial outputs có giữ đúng contract không? |
| **Hiệu năng** | Có đo cả partition, migration, xử lý, publish và memory peak không? |
| **Đúng đắn** | Có so kết quả qua nhiều phân bố loại và số frame không? |

Nếu phần lớn phần tử chỉ cần một công thức ngắn, variant tương đối đồng nhất và không có bằng chứng nhánh là nút thắt, **giữ một vòng lặp đơn giản là lựa chọn hoàn toàn hợp lý**.

## 29. Bài tập thực hành

### Bài tập 1: Xác định biến thể thật sự

Một engine có ba trường boolean: `visible`, `auditable`, `alerting`. Một entity có thể bật đồng thời cả ba.

**Yêu cầu:** Có thể biến chúng thành một enum ba giá trị độc quyền để tách vòng lặp không? Nếu không, đề xuất cách tổ chức các pass và những điều kiện về thứ tự phải kiểm tra.

**Gợi ý:** Ba cờ độc lập không tạo một lựa chọn duy nhất; có thể có nhiều system riêng hoặc bitmask nhóm, nhưng cần giữ mọi thao tác hợp lệ.

### Bài tập 2: Stable grouping bằng tay

Cho:

```text
kind: [2,1,0,2,1,0,2,1]
index: 0 1 2 3 4 5 6 7
```

**Yêu cầu:** Viết `order` và `starts` khi nhóm theo STATIC, LINEAR, DAMPED, giữ thứ tự gốc trong nhóm.

**Gợi ý:** STATIC có index 2,5; LINEAR có 1,4,7; DAMPED có 0,3,6. `order=[2,5,1,4,7,0,3,6]` và `starts=[0,2,5,8]`.

### Bài tập 3: Chi phí byte nhóm chỉ số

Một triệu entity, mỗi index dùng `Uint32Array`.

**Yêu cầu:** Tính payload của bảng index, chưa kể metadata; giải thích vì sao grouped indices chưa làm `x[]` trở thành contiguous theo loại.

**Gợi ý:** \(1\,000\,000\times4=4\,000\,000\) byte (4 MB thập phân). Bảng chứa địa chỉ logic tới dữ liệu vẫn ở vị trí cũ.

### Bài tập 4: Kiểm tra công thức và output mapping

Với `x=10`, `vx=4`, `dt=0,5` và `damping=0,25`:

**Yêu cầu:** Tính `x'` của LINEAR và DAMPED; giải thích vì sao kết quả phải được ghi về **index gốc** khi dùng grouped indices.

**Gợi ý:** LINEAR: \(10+4\times0,5=12\). DAMPED: \(10+(4\times0,5)\times0,25=10,5\).

### Bài tập 5: Chứng minh reorder nguy hiểm

Một tài khoản có các sự kiện nạp tiền, rút tiền và thu phí với quy tắc từ chối nếu thiếu số dư.

**Yêu cầu:** Nêu phản ví dụ mà nhóm sự kiện theo loại làm đổi kết quả so với thứ tự gốc; đề xuất cách tối ưu mà không đảo thứ tự phụ thuộc.

**Gợi ý:** Cần xử lý theo thứ tự của **cùng tài khoản** hoặc lập dependency/transaction rõ. Có thể partition theo tài khoản nếu các tài khoản độc lập, nhưng vẫn giữ thứ tự trong mỗi tài khoản.

### Bài tập 6: Phân biệt grouped indices và packed SoA

Một danh sách LINEAR có index `[0,100,200,300]` trên mảng `Float64Array`.

**Yêu cầu:** Vì sao vòng kernel vẫn có thể chịu nhiều cache miss? Nếu pack bốn phần tử, phải giữ mapping nào để trả output đúng vị trí?

**Gợi ý:** Các địa chỉ cách xa nhau, có thể nằm trong những cache line khác. Giữ `sourceIndex` hoặc entity ID → packed row.

### Bài tập 7: Tính điểm hoàn vốn

Một bước phân nhóm tốn 8 ms. Kernel mixed tốn 4 ms/lượt; kernel grouped sau phân nhóm tốn 3 ms/lượt. Nhóm không đổi qua nhiều lượt.

**Yêu cầu:** Ít nhất bao nhiêu lượt để grouped có thời gian **nhỏ hơn** mixed?

**Gợi ý:** \(8+3F<4F\) nên \(F>8\); cần ít nhất 9 lượt, giả định các số đo ổn định và không có chi phí publish thêm.

### Bài tập 8: SIMD tail

Một kernel dùng vector 8 lane và có 27 phần tử cùng loại.

**Yêu cầu:** Bao nhiêu vector đầy đủ và bao nhiêu phần tử tail? Nêu hai chiến lược xử lý tail.

**Gợi ý:** Ba vector xử lý 24 phần tử, còn ba phần tử; dùng scalar loop hoặc mask nếu ISA hỗ trợ và an toàn.

### Bài tập 9: Chuyển variant trong ECS

E5 đang thuộc archetype LINEAR. Một sự kiện làm E5 chuyển DAMPED giữa frame.

**Yêu cầu:** Liệt kê những ánh xạ và vùng dữ liệu phải cập nhật; giải thích vì sao không chỉ sửa `kind[E5]`.

**Gợi ý:** Chuyển component/chunk, cập nhật location E5 và entity bị swap, bảo toàn dữ liệu chung; chỉ công bố tại barrier.

### Bài tập 10: Branch prediction không phải câu trả lời duy nhất

Hai dataset có cùng một triệu phần tử: A có 99% LINEAR, B có phân bố gần đều ba loại.

**Yêu cầu:** Đặt giả thuyết hiệu năng cho mixed/grouped và đề xuất những chỉ số đo để phân biệt ảnh hưởng branch với memory locality.

**Gợi ý:** Đo thời gian end-to-end, branch events, cache misses, memory bandwidth, số allocation, có kiểm chứng cùng kết quả.

### Bài tập 11: Nhiều worker và quyền ghi

Hai worker được giao những index output khác nhau nhưng địa chỉ kết quả nằm trên cùng cache line.

**Yêu cầu:** Phân biệt data race và false sharing; đề xuất cách chia chunk và cơ chế sync trước publish.

**Gợi ý:** Không ghi trùng ô tránh một loại xung đột logic, nhưng cache line vẫn có thể tranh coherence; chia vùng lớn và barrier, đo trước khi padding.

### Bài tập 12: Thiết kế benchmark đúng

Bạn có ba hàm `moveMixed`, `moveGrouped` và `advancePackedInPlace`.

**Yêu cầu:** Lập kế hoạch đo trường hợp nhóm tạo mỗi frame và nhóm giữ suốt 1.000 frame. Nêu điều gì cần đưa vào tổng thời gian và cách đảm bảo kết quả đồng nhất.

**Gợi ý:** Bao gồm count/scatter/pack, kernel, migration nếu loại đổi, unpack/publish khi cần; so kết quả theo ID qua cùng số frame và cùng dữ liệu ban đầu.

## 30. Ghi nhớ

**Tách xử lý từng biến thể khỏi vòng lặp nhiều điều kiện** là một kỹ thuật tổ chức dữ liệu và tác vụ: thay vì chọn kernel cho từng phần tử, ta có thể nhóm các phần tử có cùng hợp đồng xử lý và chạy kernel chuyên biệt trên từng nhóm.

Ba quyết định phải tách bạch:

1. **Giữ mixed loop** khi công việc nhỏ, nhánh dễ dự đoán, biến thể đổi thường xuyên, thứ tự quan sát bắt buộc hoặc chi phí chuẩn bị nhóm không đáng.
2. **Phân nhóm chỉ số** khi có thể reorder những phần tử độc lập và muốn tránh dispatch lặp lại, nhưng cần biết dữ liệu vẫn có thể được đọc gián tiếp, không liền nhau.
3. **Bố trí vật lý theo nhóm** khi dữ liệu được dùng qua nhiều lượt và kernel nóng cần locality/SIMD; đổi lại là chi phí pack, migration, mapping ID và ownership.

Các điểm không được đánh đổi:

- **Hợp đồng biến thể:** loại phải rõ ràng, không lẫn điều kiện độc lập với enum độc quyền.
- **Định danh:** group index/dense row không phải entity ID; output phải khôi phục đúng thứ tự/khóa người nhận cần.
- **Tính đúng đắn:** reorder chỉ khi độc lập; giữ side effect order, xử lý lỗi, reduction và sai số số học.
- **Quyền sở hữu:** dùng buffer mutable có owner rõ; structural changes tại barrier nếu có iterator/worker khác.
- **Hiệu năng thật:** đo cả chuẩn bị nhóm, kernel, cập nhật nhóm và công bố kết quả; không đo riêng một đoạn đẹp rồi suy ra toàn hệ thống nhanh hơn.

Đây là cách tư duy của **DATA_ORIENTED_PROGRAMMING**: xuất phát từ dữ liệu và hợp đồng, chọn đúng đơn vị công việc, rồi tổ chức vòng lặp, SoA, ECS, batch và SIMD quanh **những trường hợp có phép tính đồng nhất**. Kết quả tốt không chỉ là ít nhánh hơn, mà là một hệ thống **đúng định danh, rõ quyền sở hữu, dễ kiểm thử và thực sự hiệu quả trên workload được đo**.


