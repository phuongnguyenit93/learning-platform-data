# Structure of Arrays: tách từng trường thành mảng riêng

> **Chương:** Bố trí bộ nhớ  
> **Module:** DATA_ORIENTED_PROGRAMMING — khám phá cách biểu diễn dữ liệu bằng hợp đồng rõ ràng, giảm trạng thái biến đổi và tách phép xử lý khỏi mô hình dữ liệu. Các lựa chọn về bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD cần được đánh giá theo mẫu truy cập và workload thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **Structure of Arrays (SoA)** là cách lưu mỗi trường dữ liệu trong một mảng riêng, thay vì gom mọi trường của một thực thể vào một bản ghi.
2. So sánh SoA với **Array of Structures (AoS)** và **Array of Structures of Arrays (AoSoA)** theo đường truy cập, tính cục bộ, chi phí chuyển đổi và độ phức tạp cập nhật.
3. Chọn SoA khi workload thường quét một vài trường trên nhiều phần tử; nhận diện khi nào AoS hoặc bố trí lai phù hợp hơn.
4. Thiết kế các cột có cùng số phần tử, cùng thứ tự thực thể và kiểu dữ liệu đủ miền; duy trì những bất biến này khi thêm, sửa, xóa và sắp xếp.
5. Dùng typed arrays trong TypeScript/JavaScript để lưu dữ liệu số liên tục, hiểu ảnh hưởng của độ chính xác và chuyển đổi giá trị.
6. Tách định danh ổn định khỏi vị trí vật lý trong mảng; xây chỉ mục ID → vị trí và cập nhật nó đúng khi di chuyển phần tử.
7. Liên hệ SoA với cache locality, ECS, xử lý theo lô và vectorization/SIMD mà không mặc định rằng đổi cấu trúc sẽ tự động tăng tốc.
8. Thiết kế kiểm thử và benchmark đo cả chi phí chuyển đổi, truy cập, cập nhật, bộ nhớ và kết quả đầu cuối.

## 2. SoA giải quyết vấn đề gì?

Giả sử một mô phỏng có hàng trăm nghìn hạt (*particle*). Mỗi hạt có vị trí và vận tốc hai chiều:

```ts
type Particle = Readonly<{
  id: string;
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;
```

Một cách biểu diễn quen thuộc là một mảng các object:

```ts
const particles: Particle[] = [
  { id: "P-01", x: 1, y: 2, vx: 0.1, vy: 0.2 },
  { id: "P-02", x: 5, y: 6, vx: 0.3, vy: 0.4 },
  { id: "P-03", x: 9, y: 8, vx: 0.0, vy: -0.1 }
];
```

Đây là **Array of Structures (AoS)** ở mức mô hình logic: mỗi phần tử là một bản ghi có nhiều trường.

Nếu một system chỉ cập nhật tọa độ X:

```ts
for (const particle of particles) {
  // Chỉ cần x và vx cho phép tính này.
  const nextX = particle.x + particle.vx;
}
```

Trong một bố trí SoA, ta tách các trường thành những mảng riêng:

```ts
const ids = ["P-01", "P-02", "P-03"];
const x = new Float32Array([1, 5, 9]);
const y = new Float32Array([2, 6, 8]);
const vx = new Float32Array([0.1, 0.3, 0.0]);
const vy = new Float32Array([0.2, 0.4, -0.1]);
```

Vị trí `i` ở tất cả các cột cùng mô tả một hạt. System chỉ cập nhật X có thể đọc hai cột `x` và `vx` liên tục mà không phải truy cập các trường Y, ID hay vận tốc Y.

**SoA không làm thay đổi ý nghĩa của dữ liệu.** Nó thay đổi cách các trường được bố trí và truy cập trong bộ nhớ. Hợp đồng logic vẫn phải nói rõ một hạt có những trường nào, miền giá trị ra sao và các cột liên kết với nhau như thế nào.

### 2.1. Sơ đồ AoS và SoA

```text
AoS — một mảng các bản ghi

index 0: [ id | x | y | vx | vy ]
index 1: [ id | x | y | vx | vy ]
index 2: [ id | x | y | vx | vy ]


SoA — một mảng cho mỗi trường

ids: [ id0 | id1 | id2 | ... ]
x:   [ x0  | x1  | x2  | ... ]
y:   [ y0  | y1  | y2  | ... ]
vx:  [vx0  |vx1  |vx2  | ... ]
vy:  [vy0  |vy1  |vy2  | ... ]

Quy tắc liên kết:
  ids[i], x[i], y[i], vx[i], vy[i]
  cùng thuộc về một thực thể.
```

### 2.2. SoA là một lựa chọn theo workload

Một màn hình chi tiết thường lấy tất cả trường của một thực thể. AoS có thể diễn đạt tự nhiên cho thao tác đó.

Một system mô phỏng có thể quét vị trí và vận tốc của hàng trăm nghìn thực thể. SoA có thể phù hợp hơn vì system chỉ đọc các cột cần thiết.

Không có bố trí tốt nhất cho mọi thao tác. Cần hỏi **dữ liệu được đọc theo hàng hay theo cột**, có bao nhiêu trường được dùng trong mỗi lượt và dữ liệu thay đổi thường xuyên đến đâu.

## 3. Định nghĩa và bất biến của SoA

Với `N` thực thể và các trường `f1`, `f2`, ..., `fk`, SoA lưu:

\[
f_1 = [f_{1,0}, f_{1,1}, \ldots, f_{1,N-1}]
\]

\[
f_2 = [f_{2,0}, f_{2,1}, \ldots, f_{2,N-1}]
\]

và tương tự cho các trường còn lại.

Mỗi chỉ số `i` là vị trí của một thực thể trong snapshot hiện tại. Vì vậy, SoA cần những bất biến:

| Bất biến | Ý nghĩa |
| --- | --- |
| **Equal length** | Các cột cùng số phần tử đang hoạt động |
| **Same row order** | Vị trí `i` ở mọi cột mô tả cùng thực thể |
| **Type/domain validity** | Giá trị ở mỗi cột thỏa kiểu và miền đã công bố |
| **Identity mapping** | Định danh ổn định được ánh xạ đúng tới vị trí hiện tại |
| **Atomic row update** | Khi thay đổi một thực thể, các trường liên quan không bị lệch nhau |
| **Consistent lifecycle** | Thêm/xóa/sắp xếp phải tác động đồng bộ tới mọi cột |

Nếu `x[10]` thuộc hạt P-11 nhưng `vx[10]` lại thuộc P-12, phép tính có thể vẫn chạy mà tạo kết quả sai. Lỗi kiểu này khó nhận ra nếu chỉ kiểm tra từng mảng riêng lẻ.

### 3.1. Cột có thể khác kiểu

SoA không yêu cầu tất cả cột có cùng kiểu:

```ts
type ParticleColumns = {
  ids: string[];
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
  active: Uint8Array;
};
```

Ở đây:

- ID được giữ thành chuỗi.
- Tọa độ và vận tốc dùng số thực 32-bit.
- Cờ hoạt động dùng một byte với quy ước 0 hoặc 1.

Nếu cột `active` có giá trị khác 0/1, hoặc cột số có `NaN`/vô cực ngoài hợp đồng, hệ thống phải xác định rõ có chấp nhận hay từ chối.

## 4. Vì sao SoA có thể cải thiện locality?

CPU thường di chuyển dữ liệu giữa RAM và cache theo các khối (*cache line*). Kích thước cache line tùy kiến trúc; 64 byte là một giá trị phổ biến trên nhiều CPU hiện đại, nhưng không nên coi đó là hằng số của mọi máy.

Nếu system đọc liên tiếp một cột số, các giá trị kế tiếp thường nằm gần nhau trong bộ nhớ. Điều này có thể giúp:

- Tận dụng cache line cho các giá trị sắp được đọc.
- Giảm việc tải các trường không cần thiết.
- Giảm pointer chasing qua nhiều object ở một số runtime/bố trí.
- Tạo điều kiện cho vòng lặp tuyến tính và vectorization.
- Giảm lượng dữ liệu cần đưa vào cache khi chỉ dùng một phần trường.

### 4.1. Đường truy cập AoS

Trong AoS, một bản ghi có `x`, `y`, `vx`, `vy`. Khi quét `x` trên mọi thực thể, khoảng cách giữa hai giá trị `x` phụ thuộc bố trí bản ghi. Nếu các bản ghi vật lý nằm liền nhau như một `struct` trong ngôn ngữ hệ thống, CPU có thể tải cả những trường không cần. Nếu dùng mảng object trong JavaScript, bố trí thực tế do engine quản lý và không thể suy ra chính xác từ cú pháp `Particle[]`.

### 4.2. Đường truy cập SoA

Trong SoA với `Float32Array`, các giá trị `x` được lưu liên tục trong một vùng backing buffer riêng. Khi system chỉ cần `x`, nó có thể quét vùng đó mà không giải mã hoặc đọc các cột khác.

```mermaid
flowchart TB
    subgraph A["AoS: system đọc x"]
      A1["Bản ghi 0: id, x, y, vx, vy"]
      A2["Bản ghi 1: id, x, y, vx, vy"]
      A3["Bản ghi 2: id, x, y, vx, vy"]
    end
    subgraph S["SoA: system đọc x"]
      S1["x: x0 | x1 | x2 | x3 | ..."]
      S2["vx: vx0 | vx1 | vx2 | vx3 | ..."]
      S3["Các cột khác chỉ đọc khi cần"]
    end
    A --> S
```

Sơ đồ thể hiện cách truy cập logic. Hiệu quả vật lý thực tế còn phụ thuộc engine, compiler, CPU, kích thước dữ liệu và cách viết vòng lặp.

### 4.3. Locality không chỉ là bố trí liên tục

Có hai ý thường được nhắc đến:

- **Spatial locality:** nếu đọc một vị trí bộ nhớ, khả năng cao chương trình sẽ đọc các vị trí lân cận.
- **Temporal locality:** dữ liệu vừa được dùng có khả năng được dùng lại trong thời gian gần.

SoA thường giúp spatial locality khi quét một số cột. AoS có thể thuận lợi khi xử lý tất cả trường của một thực thể trong cùng một lượt. Một thuật toán tra cứu ngẫu nhiên qua Map vẫn có thể mất locality dù dữ liệu số được lưu bằng typed arrays.

## 5. Typed arrays trong JavaScript và TypeScript

JavaScript có các typed arrays dựa trên `ArrayBuffer`, cung cấp vùng lưu trữ số có kiểu và độ rộng phần tử cố định.

| Kiểu | Kích thước mỗi phần tử | Miền/đặc tính |
| --- | ---: | --- |
| `Int8Array` | 1 byte | Số nguyên có dấu 8-bit |
| `Uint8Array` | 1 byte | Số nguyên không dấu 8-bit |
| `Int16Array` | 2 byte | Số nguyên có dấu 16-bit |
| `Uint16Array` | 2 byte | Số nguyên không dấu 16-bit |
| `Int32Array` | 4 byte | Số nguyên có dấu 32-bit |
| `Uint32Array` | 4 byte | Số nguyên không dấu 32-bit |
| `Float32Array` | 4 byte | Số thực IEEE 754 binary32 |
| `Float64Array` | 8 byte | Số thực IEEE 754 binary64 |
| `BigInt64Array` | 8 byte | Số nguyên BigInt có dấu 64-bit |
| `BigUint64Array` | 8 byte | Số nguyên BigInt không dấu 64-bit |

Typed array hữu ích cho SoA vì các phần tử có độ rộng cố định và nằm trong backing buffer liên tục. Tuy nhiên, kiểu chọn phải phù hợp **miền dữ liệu và độ chính xác**.

### 5.1. Không chuyển đổi trước khi kiểm tra miền

Ví dụ `Uint8Array` chỉ biểu diễn số nguyên không dấu từ 0 đến 255. Gán giá trị ngoài miền có thể chuyển đổi theo quy tắc typed array, làm mất ý nghĩa ban đầu:

```ts
const values = new Uint8Array(3);

values[0] = 10;
values[1] = 256;
values[2] = -1;

console.log(Array.from(values));
// [10, 0, 255]
```

Ví dụ cho thấy phép gán không tự ném lỗi để báo miền dữ liệu sai. Nếu 256 hoặc -1 là lỗi nghiệp vụ, phải kiểm tra trước:

```ts
function writeUint8(
  target: Uint8Array,
  index: number,
  value: number
): void {
  if (
    !Number.isInteger(value) ||
    value < 0 ||
    value > 255
  ) {
    throw new RangeError("Giá trị ngoài miền Uint8");
  }

  if (!Number.isSafeInteger(index) ||
      index < 0 || index >= target.length) {
    throw new RangeError("Vị trí không hợp lệ");
  }

  target[index] = value;
}
```

### 5.2. Float32 có thể mất độ chính xác

`Float32Array` dùng số thực 32-bit, ít bit chính xác hơn `Float64Array`/JavaScript `number` thông thường. Nó có thể phù hợp với tọa độ mô phỏng, đồ họa hoặc cảm biến nếu sai số được cho phép.

```ts
const source = 0.1;
const f32 = new Float32Array([source]);
const f64 = new Float64Array([source]);

console.log(f32[0]); // gần 0.1, có làm tròn binary32
console.log(f64[0]); // lưu giá trị number dưới dạng binary64
```

Không nên dùng `Float32Array` cho số tiền, bộ đếm chính xác hoặc định danh số lớn chỉ vì nó tốn ít byte hơn. Với tiền tệ có thể dùng số nguyên theo đơn vị nhỏ nhất hoặc kiểu decimal phù hợp; cần xác định giới hạn tổng và kiểm tra overflow.

### 5.3. Float32 phải được kiểm tra sau khi làm tròn

Một số hữu hạn ở JavaScript `number` có thể vượt miền hữu hạn của binary32. Khi chuyển sang `Float32Array`, kết quả có thể thành vô cực. Có thể kiểm tra giá trị sau `Math.fround`:

```ts
function isFiniteFloat32(value: number): boolean {
  return Number.isFinite(value) &&
    Number.isFinite(Math.fround(value));
}
```

Nếu ứng dụng cho phép `NaN` như sentinel, phải định nghĩa riêng và tránh nhầm nó với dữ liệu số hợp lệ. Sentinel số thực cũng cần được kiểm tra khi serialize hoặc truyền sang ngôn ngữ khác.

### 5.4. Readonly không làm typed array bất biến

Khai báo `Readonly<{ x: Float32Array }>` ngăn thay thế thuộc tính `x` qua một tham chiếu TypeScript, nhưng không ngăn:

```ts
const view: Readonly<{ x: Float32Array }> = {
  x: new Float32Array([1, 2, 3])
};

view.x[0] = 99; // Vẫn sửa được phần tử.
```

Cần quy định ownership: module nào được ghi, module nào chỉ đọc, khi nào tạo snapshot/copy, và liệu buffer có được chia sẻ giữa worker hay không. Không nên dùng từ “immutable” nếu runtime vẫn cho phép mọi nơi sửa buffer.

## 6. Xây SoA từ dữ liệu bản ghi đã xác thực

Đầu vào API hoặc JSON thường thuận tiện ở dạng object. Ta có thể xác thực rồi chuyển sang SoA ở một ranh giới rõ.

### 6.1. Mô hình đầu vào

```ts
type ParticleInput = Readonly<{
  id: string;
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

type ParticleSoA = {
  ids: string[];
  indexById: Map<string, number>;
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
  activeCount: number;
};
```

`ids` và `indexById` phục vụ định danh và tra cứu. Các cột số phục vụ xử lý. `activeCount` là số phần tử đang sử dụng; typed arrays có thể có capacity lớn hơn số thực thể đang hoạt động.

### 6.2. Kiểm tra một bản ghi

```ts
function validateParticle(
  input: ParticleInput
): void {
  if (
    typeof input.id !== "string" ||
    input.id.length === 0 ||
    input.id.length > 64 ||
    input.id !== input.id.trim()
  ) {
    throw new TypeError("id không hợp lệ");
  }

  for (const [name, value] of [
    ["x", input.x],
    ["y", input.y],
    ["vx", input.vx],
    ["vy", input.vy]
  ] as const) {
    if (!isFiniteFloat32(value)) {
      throw new RangeError(
        name + " không biểu diễn được bằng Float32 hữu hạn"
      );
    }
  }
}
```

Hàm này nhận `ParticleInput` đã được decoder runtime tạo ra. Nếu gọi trực tiếp với JSON chưa tin cậy, trước tiên vẫn phải kiểm tra object, kiểu của từng trường và sự hiện diện của khóa; TypeScript type không thực hiện validation lúc chạy.

### 6.3. Tạo store với capacity xác định

```ts
function createParticleStore(capacity: number): ParticleSoA {
  if (!Number.isSafeInteger(capacity) || capacity < 0) {
    throw new RangeError("capacity không hợp lệ");
  }

  return {
    ids: [],
    indexById: new Map<string, number>(),
    x: new Float32Array(capacity),
    y: new Float32Array(capacity),
    vx: new Float32Array(capacity),
    vy: new Float32Array(capacity),
    activeCount: 0
  };
}
```

### 6.4. Chuyển đổi một batch object thành SoA

```ts
function packParticles(
  inputs: readonly ParticleInput[]
): ParticleSoA {
  const store = createParticleStore(inputs.length);

  for (const input of inputs) {
    validateParticle(input);

    if (store.indexById.has(input.id)) {
      throw new Error("ID hạt bị trùng: " + input.id);
    }

    const i = store.activeCount;
    store.ids[i] = input.id;
    store.x[i] = input.x;
    store.y[i] = input.y;
    store.vx[i] = input.vx;
    store.vy[i] = input.vy;
    store.indexById.set(input.id, i);
    store.activeCount++;
  }

  return store;
}
```

Hàm cấp phát mỗi cột đúng `inputs.length` phần tử. Trong workload streaming, không nên tạo lại toàn bộ store sau mỗi bản ghi; có thể dùng capacity theo chunk hoặc một chiến lược tăng dung lượng có kiểm soát.

### 6.5. Kiểm tra bất biến của store

```ts
function assertParticleStore(store: ParticleSoA): void {
  const n = store.activeCount;

  if (
    !Number.isSafeInteger(n) ||
    n < 0 ||
    n > store.x.length ||
    n > store.y.length ||
    n > store.vx.length ||
    n > store.vy.length ||
    store.x.length !== store.y.length ||
    store.x.length !== store.vx.length ||
    store.x.length !== store.vy.length ||
    n !== store.ids.length
  ) {
    throw new Error("activeCount hoặc capacity không hợp lệ");
  }

  if (store.indexById.size !== n) {
    throw new Error("Số ID không khớp activeCount");
  }

  for (let i = 0; i < n; i++) {
    const id = store.ids[i];

    if (id === undefined || store.indexById.get(id) !== i) {
      throw new Error("ID index không khớp tại vị trí " + i);
    }

    if (
      !Number.isFinite(store.x[i]) ||
      !Number.isFinite(store.y[i]) ||
      !Number.isFinite(store.vx[i]) ||
      !Number.isFinite(store.vy[i])
    ) {
      throw new Error("Cột số có giá trị không hữu hạn tại " + i);
    }
  }
}
```

Hàm này phù hợp cho test/debug/đối soát. Chạy kiểm tra toàn bộ sau mỗi bước cập nhật có thể tốn `O(N)` và làm mất lợi ích hiệu năng. Trong production, có thể dùng kiểm tra biên tại API thay đổi và chạy đối soát toàn cột theo lịch hoặc khi debug.

## 7. Viết system xử lý theo cột

Giả sử mô phỏng dùng bước thời gian `dt` để cập nhật vị trí:

\[
x_{t+1} = x_t + v_x \times dt
\]

\[
y_{t+1} = y_t + v_y \times dt
\]

Với SoA:

```ts
function integratePositions(
  store: ParticleSoA,
  dt: number
): void {
  if (!Number.isFinite(dt) || dt < 0) {
    throw new RangeError("dt phải hữu hạn và không âm");
  }

  const n = store.activeCount;

  for (let i = 0; i < n; i++) {
    store.x[i] = store.x[i] + store.vx[i] * dt;
    store.y[i] = store.y[i] + store.vy[i] * dt;
  }
}
```

System chỉ truy cập bốn cột cần thiết. ID và Map tra cứu không nằm trong vòng lặp nóng.

### 7.1. Kiểm tra giá trị sau phép tính

Đầu vào hữu hạn không bảo đảm kết quả phép tính vẫn hữu hạn. Nếu `dt` hoặc vận tốc quá lớn, phép nhân/cộng có thể tạo vô cực. Với hợp đồng yêu cầu mọi tọa độ phải hữu hạn, có thể kiểm tra trước khi ghi:

```ts
function integratePositionsChecked(
  store: ParticleSoA,
  dt: number
): void {
  if (!Number.isFinite(dt) || dt < 0) {
    throw new RangeError("dt không hợp lệ");
  }

  for (let i = 0; i < store.activeCount; i++) {
    const nextX = store.x[i] + store.vx[i] * dt;
    const nextY = store.y[i] + store.vy[i] * dt;

    if (
      !isFiniteFloat32(nextX) ||
      !isFiniteFloat32(nextY)
    ) {
      throw new RangeError("Tọa độ vượt miền Float32");
    }

    store.x[i] = nextX;
    store.y[i] = nextY;
  }
}
```

Phiên bản này bảo đảm mỗi hàng được kiểm tra trước khi ghi hàng đó, nhưng nếu hàng thứ 500 lỗi thì 499 hàng trước đã được cập nhật. Nếu yêu cầu **toàn bộ bước mô phỏng nguyên tử**, cần hai lượt (tính và xác thực kết quả vào buffer tạm, sau đó commit) hoặc một cơ chế rollback/snapshot phù hợp. Tính nguyên tử là yêu cầu nghiệp vụ/workload riêng, không tự có từ việc dùng SoA.

### 7.2. Khi chỉ cần một cột

Ví dụ đếm số hạt có vận tốc X vượt ngưỡng:

```ts
function countFastParticles(
  store: ParticleSoA,
  minSpeedX: number
): number {
  let count = 0;

  for (let i = 0; i < store.activeCount; i++) {
    if (store.vx[i] >= minSpeedX) {
      count++;
    }
  }

  return count;
}
```

Hàm không cần đọc `x`, `y`, `vy` hay ID. Đây là kiểu workload SoA thường hướng tới: quét trường cần thiết trên nhiều phần tử.

## 8. AoS, SoA và AoSoA: so sánh theo đường truy cập

| Tiêu chí | AoS | SoA | AoSoA |
| --- | --- | --- | --- |
| Hình dạng | Mỗi phần tử là một bản ghi | Mỗi trường là một mảng | Nhóm nhỏ các bản ghi, bên trong tách cột |
| Đọc tất cả trường của một thực thể | Thường thuận tiện | Có thể cần đọc nhiều mảng | Thuận tiện trong một nhóm |
| Quét một trường trên nhiều thực thể | Có thể tải cả trường không dùng | Thường thuận lợi | Thuận lợi trong từng block |
| Thêm một trường | Mở rộng bản ghi | Thêm một cột | Thêm trường trong block |
| Cập nhật một thực thể | Trực quan | Phải cập nhật cùng chỉ số mọi cột | Phải tìm đúng block và lane |
| Vectorization | Tùy compiler/bố trí | Có thể phù hợp với vòng lặp cột | Có thể khớp chiều rộng vector |
| Độ phức tạp quản lý | Thấp đến vừa | Cao hơn khi nhiều cột | Cao hơn, phụ thuộc kích thước block |
| Ví dụ workload | Trang chi tiết, bản ghi nghiệp vụ | Quét số lượng, mô phỏng, phân tích | Mô phỏng/engine cần block dữ liệu |

### 8.1. Khi AoS hợp lý hơn

- Mỗi thao tác thường cần gần như mọi trường của một bản ghi.
- Số thực thể ít hoặc workload chưa bị giới hạn bởi memory bandwidth.
- Bản ghi thường xuyên thêm/bớt trường.
- Tính dễ đọc, dễ sửa và mô hình miền quan trọng hơn lợi ích chưa đo được.
- Runtime/compiler đã tối ưu tốt cho dạng bản ghi đó.

### 8.2. Khi SoA đáng thử

- Có các vòng lặp quét một vài trường trên số lượng lớn phần tử.
- Dữ liệu có kiểu đồng nhất và miền giá trị rõ.
- Phần lớn xử lý diễn ra theo batch.
- Bố trí liên tục giúp giảm cấp phát object hoặc lượng dữ liệu đọc không cần thiết.
- Có thể quản lý ownership và cập nhật mọi cột nhất quán.

### 8.3. AoSoA là phương án trung gian

AoSoA chia dữ liệu thành block cố định, trong mỗi block có các mảng trường:

```text
Block 0:
  x  = [x0, x1, x2, x3]
  y  = [y0, y1, y2, y3]
  vx = [v0, v1, v2, v3]
  vy = [w0, w1, w2, w3]

Block 1:
  x  = [x4, x5, x6, x7]
  y  = [y4, y5, y6, y7]
  ...
```

Kích thước block có thể được chọn để phù hợp cache, SIMD width hoặc cách phân chia công việc. Nó không có một kích thước chuẩn cho mọi CPU. AoSoA thường phức tạp hơn và chỉ nên được cân nhắc khi benchmark cho thấy SoA thuần hoặc AoS chưa phù hợp.

## 9. AoS và SoA trong JavaScript: đừng suy ra layout vật lý từ cú pháp

Trong ngôn ngữ hệ thống như C/C++, một mảng `struct` có thể có bố trí bản ghi khá trực tiếp, chịu ảnh hưởng alignment và padding. Trong JavaScript, `Array<Particle>` là mảng tham chiếu tới object theo mô hình ngôn ngữ; engine có thể dùng nhiều tối ưu nội bộ và thay đổi cách biểu diễn theo hình dạng object, lịch sử ghi và runtime.

Do đó:

- Không khẳng định `Particle[]` luôn là một vùng byte AoS cố định.
- Không khẳng định object JavaScript luôn gây một số lần cấp phát cố định cho mỗi bản ghi.
- `Float32Array`/`Float64Array` có backing buffer với phần tử liên tục theo kiểu được định nghĩa.
- Hiệu năng phụ thuộc engine, JIT, GC, cách truy cập, kích thước dữ liệu và thiết bị.
- So sánh AoS/SoA trong JavaScript cần benchmark cùng runtime và cùng ngữ nghĩa.

Nếu cần kiểm soát layout ở mức byte để trao đổi giữa các ngôn ngữ hoặc lưu file nhị phân, có thể dùng `ArrayBuffer` và `DataView` với format có version, endianness, offsets và kiểu rõ ràng. Đây là hợp đồng nhị phân riêng, không thể chỉ dựa vào cấu trúc object trong bộ nhớ.

## 10. Định danh ổn định và vị trí trong SoA

Một lỗi phổ biến là dùng vị trí mảng làm ID:

```ts
const particleIndex = 10;
```

Vị trí 10 chỉ có ý nghĩa trong snapshot hiện tại. Sau khi xóa hoặc sắp xếp, một hạt có thể chuyển sang vị trí khác. Vì vậy:

- `id` là định danh nghiệp vụ/logic ổn định.
- `index` là vị trí vật lý trong các cột hiện tại.
- `indexById` là chỉ mục phụ giúp chuyển ID thành vị trí.
- Mọi thao tác làm di chuyển hàng phải cập nhật chỉ mục.

### 10.1. Tra cứu một hạt theo ID

```ts
function getParticlePosition(
  store: ParticleSoA,
  id: string
): { x: number; y: number } | undefined {
  const index = store.indexById.get(id);

  if (index === undefined) {
    return undefined;
  }

  return {
    x: store.x[index],
    y: store.y[index]
  };
}
```

Phải kiểm tra `index === undefined`, vì vị trí 0 là hợp lệ. Không viết `if (!index)` để xác định khóa không tồn tại.

### 10.2. Xóa bằng swap-remove khi không cần giữ thứ tự

Với các cột có capacity cố định, có thể xóa bằng cách đưa hàng cuối đang hoạt động vào vị trí bị xóa:

1. Tìm vị trí của ID cần xóa.
2. Lấy vị trí cuối đang hoạt động.
3. Nếu hai vị trí khác nhau, chép mọi cột từ hàng cuối sang vị trí bị xóa.
4. Cập nhật ID → vị trí cho thực thể vừa di chuyển.
5. Xóa ID cần xóa khỏi Map và danh sách ID.
6. Giảm `activeCount`; phần tử cuối cũ trở thành vùng không hoạt động.

Ví dụ:

```ts
function removeParticle(
  store: ParticleSoA,
  id: string
): boolean {
  const index = store.indexById.get(id);
  if (index === undefined) return false;

  const last = store.activeCount - 1;
  const lastId = store.ids[last];

  if (lastId === undefined) {
    throw new Error("Store thiếu ID tại vị trí cuối");
  }

  if (index !== last) {
    store.ids[index] = lastId;
    store.x[index] = store.x[last];
    store.y[index] = store.y[last];
    store.vx[index] = store.vx[last];
    store.vy[index] = store.vy[last];

    store.indexById.set(lastId, index);
  }

  store.ids.pop();
  store.indexById.delete(id);
  store.activeCount--;

  return true;
}
```

Typed arrays không có `pop()`; ta giữ nguyên buffer và giảm `activeCount`. Hàng cuối sau khi giảm count nằm ngoài vùng hoạt động. Hàm này không giữ thứ tự. Nếu thứ tự có ý nghĩa, cần dịch chuyển các hàng sau nó hoặc dùng một cấu trúc gián tiếp khác.

### 10.3. Mọi cột phải di chuyển cùng nhau

Nếu quên sao chép `vy` khi swap-remove, các cột sẽ lệch: ID và vị trí thuộc một hạt nhưng vận tốc Y thuộc hạt khác. Đây là lý do thao tác thêm/xóa/sắp xếp nên được đóng gói trong một API duy nhất và được kiểm thử bằng bất biến toàn store.

### 10.4. Stable handle và generation counter

Trong hệ thống có xóa rồi tái sử dụng slot, một handle dạng `(index, generation)` có thể giúp phát hiện tham chiếu cũ. Khi slot được tái sử dụng, tăng generation; handle cũ không còn hợp lệ dù index giống nhau.

Đây là kỹ thuật thường gặp trong ECS/entity manager. Nếu chỉ dùng index mà không có generation, một tham chiếu cũ có thể vô tình trỏ tới thực thể mới chiếm slot đó. Không phải ứng dụng nào cũng cần handle phức tạp; chỉ dùng khi vòng đời và tái sử dụng slot tạo ra rủi ro thật.

## 11. Thêm và cập nhật thực thể an toàn

Một store SoA cần API quản lý vòng đời. Mọi giá trị phải được xác thực trước khi thay đổi bất kỳ cột nào.

### 11.1. Thêm thực thể

```ts
function addParticle(
  store: ParticleSoA,
  particle: ParticleInput
): void {
  validateParticle(particle);

  if (store.indexById.has(particle.id)) {
    throw new Error("ID đã tồn tại");
  }

  if (store.activeCount >= store.x.length) {
    throw new RangeError("Store hết capacity");
  }

  const i = store.activeCount;

  store.ids[i] = particle.id;
  store.x[i] = particle.x;
  store.y[i] = particle.y;
  store.vx[i] = particle.vx;
  store.vy[i] = particle.vy;
  store.indexById.set(particle.id, i);
  store.activeCount++;
}
```

Hàm kiểm tra ID trùng, miền số và capacity trước khi ghi. Với store có nhiều cột hơn, tất cả cột phải được cập nhật tại cùng vị trí trước khi công bố `activeCount` mới.

### 11.2. Cập nhật trường số

```ts
function setVelocity(
  store: ParticleSoA,
  id: string,
  vx: number,
  vy: number
): void {
  if (!isFiniteFloat32(vx) || !isFiniteFloat32(vy)) {
    throw new RangeError("Vận tốc ngoài miền Float32");
  }

  const index = store.indexById.get(id);
  if (index === undefined) {
    throw new Error("Không tìm thấy particle");
  }

  store.vx[index] = vx;
  store.vy[index] = vy;
}
```

Xác thực cả hai giá trị trước khi ghi giúp tránh trường hợp `vx` đã đổi nhưng `vy` không hợp lệ và bị từ chối. Với cập nhật nhiều trường có phụ thuộc, hãy chuẩn bị toàn bộ giá trị mới rồi commit chúng theo một đường đi có kiểm soát.

### 11.3. Capacity tăng trưởng

Typed array có độ dài cố định. Khi hết capacity, có thể cấp buffer mới và chép dữ liệu đang hoạt động:

```ts
function growParticleStore(
  store: ParticleSoA,
  newCapacity: number
): void {
  if (
    !Number.isSafeInteger(newCapacity) ||
    newCapacity <= store.x.length
  ) {
    throw new RangeError("Capacity mới phải lớn hơn capacity cũ");
  }

  const x = new Float32Array(newCapacity);
  const y = new Float32Array(newCapacity);
  const vx = new Float32Array(newCapacity);
  const vy = new Float32Array(newCapacity);

  x.set(store.x.subarray(0, store.activeCount));
  y.set(store.y.subarray(0, store.activeCount));
  vx.set(store.vx.subarray(0, store.activeCount));
  vy.set(store.vy.subarray(0, store.activeCount));

  store.x = x;
  store.y = y;
  store.vx = vx;
  store.vy = vy;
}
```

Hàm này yêu cầu kiểu `ParticleSoA` cho phép thay thế các thuộc tính buffer. Nếu API muốn chỉ cung cấp giao diện đọc, hãy giữ store mutable bên trong module và không công khai quyền ghi cho caller.

Trong một triển khai thực, nên dùng growth factor (ví dụ tăng capacity theo hệ số) thay vì cấp phát đúng thêm một phần tử mỗi lần. Tăng quá lớn lại có thể lãng phí bộ nhớ; cần benchmark theo tốc độ thêm và peak memory.

## 12. Xóa theo thứ tự hay swap-remove?

Có hai lựa chọn phổ biến:

| Cách xóa | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| **Shift-delete** | Dịch các hàng sau về trước; giữ thứ tự | Thứ tự quan trọng và số phần tử không quá lớn |
| **Swap-remove** | Chép hàng cuối vào vị trí xóa; không giữ thứ tự | Thứ tự không quan trọng, cần xóa nhanh |

Với SoA, shift-delete phải dịch **mọi cột**. Nếu có `k` cột và `N` hàng, xóa một hàng giữa mảng có thể phải di chuyển xấp xỉ `k × N` giá trị (tùy vị trí). Swap-remove chỉ cần chép một hàng từ cuối, tức số phép chép tỷ lệ với số cột, rồi cập nhật index.

Không được dùng swap-remove nếu consumer dựa vào thứ tự ổn định mà không có khóa thứ tự riêng. Nếu cần sort theo một trường, có thể tạo permutation/index view thay vì di chuyển tất cả cột ngay; nhưng view gián tiếp có chi phí truy cập và cần version để không dùng sau khi store thay đổi.

## 13. SoA và ECS

ECS (Entity–Component–System) tổ chức dữ liệu theo thực thể, component và system:

- **Entity:** định danh, thường không chứa nhiều dữ liệu nghiệp vụ.
- **Component:** nhóm trường dữ liệu như Position, Velocity, Health, Name.
- **System:** phép xử lý trên các entity có tập component phù hợp.

Một ECS có thể dùng archetype table, sparse set hoặc cách lưu trữ khác. Nhiều triển khai bố trí component theo cột hoặc block để system quét dữ liệu đồng nhất.

### 13.1. Ví dụ component theo cột

```text
Entity IDs: [E1, E2, E3, E4]

Position:
  x: [1, 5, 9, 3]
  y: [2, 6, 8, 7]

Velocity:
  vx: [0.1, 0.3, 0.0, -0.2]
  vy: [0.2, 0.4, -0.1, 0.0]

Health:
  value: [100, 80, 50, 100]
```

System di chuyển chỉ cần Position và Velocity. System chiến đấu có thể chỉ cần Health và một số component khác. Nếu các component được bố trí để truy vấn theo archetype, system có thể duyệt vùng liên tục.

### 13.2. Archetype và thay đổi component

Archetype thường nhóm các entity có cùng tập component. Khi thêm/bớt component, entity có thể chuyển sang archetype khác; dữ liệu của nó phải được chuyển sang vùng lưu trữ tương ứng và các index/handle được cập nhật.

Lợi ích của việc duyệt theo nhóm có thể đi kèm chi phí di chuyển khi cấu trúc component biến đổi thường xuyên. Nếu mỗi frame nhiều entity liên tục đổi archetype, overhead có thể đáng kể.

### 13.3. Không phải mọi mô hình miền cần ECS

ECS thường đáng cân nhắc khi:

- Có nhiều entity đồng nhất.
- Nhiều system xử lý theo nhóm component.
- Workload có vòng lặp nóng trên số lượng lớn dữ liệu.
- Có lợi ích rõ khi tổ chức component theo layout.
- Đội ngũ có thể quản lý vòng đời và query model phức tạp hơn.

Một ứng dụng CRUD, API quản trị hoặc dịch vụ giao dịch thường không cần ECS chỉ vì có nhiều bản ghi. Mô hình object/quan hệ và index database có thể rõ ràng, phù hợp hơn.

## 14. SoA và xử lý theo lô

SoA phù hợp với phép biến đổi lặp lại trên một tập phần tử. Có thể kết hợp với chunking để giới hạn bộ nhớ và thời gian xử lý.

Ví dụ, cập nhật 5 triệu vị trí theo từng chunk:

```ts
function integrateChunk(
  x: Float32Array,
  y: Float32Array,
  vx: Float32Array,
  vy: Float32Array,
  start: number,
  end: number,
  dt: number
): void {
  if (
    !Number.isSafeInteger(start) ||
    !Number.isSafeInteger(end) ||
    start < 0 ||
    end < start ||
    end > x.length ||
    end > y.length ||
    end > vx.length ||
    end > vy.length
  ) {
    throw new RangeError("Phạm vi chunk không hợp lệ");
  }

  if (!Number.isFinite(dt) || dt < 0) {
    throw new RangeError("dt không hợp lệ");
  }

  for (let i = start; i < end; i++) {
    x[i] += vx[i] * dt;
    y[i] += vy[i] * dt;
  }
}
```

Cần xác minh các cột đồng bộ và các kết quả nằm trong miền trước khi gọi. Nếu mỗi chunk được ghi ra nơi lưu trữ, checkpoint phải được commit theo cùng quy tắc để retry không cập nhật trùng.

### 14.1. Kích thước chunk

Chunk nhỏ:

- Giảm bộ đệm đang hoạt động.
- Có thể giảm độ trễ trước kết quả đầu tiên.
- Tăng overhead điều phối và số lần gọi hàm.

Chunk lớn:

- Có thể tận dụng vòng lặp dài và giảm overhead.
- Tăng working set và bộ nhớ tạm.
- Có thể làm chậm phản hồi/hủy và tăng thời gian giữ tài nguyên.

Không có con số mặc định tối ưu. Hãy thử nhiều kích thước và đo throughput, latency, peak memory và độ trễ xử lý.

## 15. SoA và SIMD: có điều kiện, không tự động

SIMD (Single Instruction, Multiple Data) cho phép một lệnh xử lý nhiều lane dữ liệu cùng kiểu. Một phép cộng nhiều tọa độ có thể là ứng viên:

```text
[x0, x1, x2, x3] + [vx0, vx1, vx2, vx3]
              ↓
[x0+vx0, x1+vx1, x2+vx2, x3+vx3]
```

SoA giúp các giá trị cùng trường nằm liên tục, có thể tạo điều kiện cho vectorization. Tuy nhiên:

- SoA không bảo đảm compiler/runtime vector hóa vòng lặp.
- JavaScript engine có thể tối ưu hoặc không tùy code, kiểu và phiên bản.
- WebAssembly SIMD có API/kiểu và quy tắc riêng; cần chuyển dữ liệu và gọi module phù hợp.
- Độ dài không chia hết số lane cần xử lý phần tử còn lại (*tail loop*).
- Float32/Float64 có sai số khác nhau và cần kiểm tra kết quả.
- Nếu dữ liệu phải pack/unpack mỗi frame, chi phí chuyển đổi có thể lớn hơn lợi ích.

### 15.1. Khi vectorization có cơ hội tốt

- Các phần tử độc lập hoặc ít phụ thuộc lẫn nhau.
- Cùng kiểu dữ liệu, cùng phép tính.
- Dữ liệu nằm liên tục, ít nhánh rẽ phức tạp.
- Working set đủ lớn để chi phí vector hóa có ý nghĩa.
- Không phải truy cập ngẫu nhiên quá nhiều qua Map/object.

### 15.2. Khi SIMD khó phát huy

- Mỗi phần tử đi qua nhiều nhánh khác nhau.
- Có tra cứu ngẫu nhiên theo ID.
- Mỗi phần tử cần một lượng I/O riêng.
- Dữ liệu phải chuyển đổi thường xuyên.
- Tập quá nhỏ so với overhead.
- Kết quả yêu cầu độ chính xác/ngữ nghĩa không phù hợp với phép vector hóa được chọn.

Phải đo trên runtime, trình duyệt/Node.js, CPU và workload triển khai. Không tuyên bố đã dùng SIMD chỉ vì code sử dụng `Float32Array`.

## 16. SoA và thao tác dữ liệu không đồng nhất

Một thực thể có thể có nhiều trường optional, biến thể hoặc payload văn bản. Không phải mọi thứ đều phù hợp nhét vào một cột số cố định.

Ví dụ:

```ts
type Entity = Readonly<{
  id: string;
  kind: "player" | "npc" | "projectile";
  x: number;
  y: number;
  health?: number;
  displayName?: string;
}>;
```

Có thể bố trí:

- Cột `kindCode`, `x`, `y` cho mọi entity.
- Cột `health` cùng validity bitmap cho entity có Health.
- Bảng ID → vị trí hoặc bảng theo archetype.
- Text pool/ID tham chiếu cho `displayName`.

Nếu một trường không có ở mọi hàng, cần biểu diễn null/missing rõ. Dùng số 0 làm “không có” chỉ an toàn nếu 0 không phải giá trị hợp lệ và hợp đồng quy định sentinel đó.

### 16.1. Bảng validity

Ví dụ `health` có thể bằng 0 hợp lệ; vì vậy không dùng 0 làm sentinel cho “không có health”:

```ts
type OptionalNumberColumn = Readonly<{
  values: Float32Array;
  valid: Uint8Array;
}>;

function readOptionalNumber(
  column: OptionalNumberColumn,
  index: number
): number | undefined {
  const flag = column.valid[index];

  if (flag === 0) return undefined;
  if (flag !== 1) throw new Error("Validity flag không hợp lệ");

  const value = column.values[index];
  if (value === undefined) {
    throw new Error("Index ngoài miền");
  }

  return value;
}
```

Ở đây `undefined` biểu diễn thiếu trong mô hình API nội bộ; nếu cần phân biệt null với missing, phải dùng kiểu/flag riêng. Cờ validity cũng phải cùng chiều dài và cùng thứ tự với các cột giá trị.

### 16.2. Union có tag có thể cần nhiều bảng

Nếu mỗi entity có nhiều trường khác nhau theo `kind`, có thể dùng:

- Một cột tag.
- Các cột chung.
- Cột riêng theo archetype/biến thể.
- Index để tra entity và nơi lưu component.

Cách này tránh một bản ghi “phình to” với nhiều trường null, nhưng làm truy vấn và di chuyển dữ liệu phức tạp hơn. Hãy chọn theo tần suất từng biến thể và các system thường đọc.

## 17. Sắp xếp và lọc SoA

Nếu cần sắp xếp thực thể theo `x`, không thể chỉ sort cột `x` rồi để nguyên các cột khác; hàng sẽ bị lệch.

Có hai cách thường gặp:

### 17.1. Tính permutation rồi áp dụng lên tất cả cột

Tạo một mảng vị trí theo thứ tự mong muốn, sau đó xây các cột mới theo permutation. Cách này dễ giữ bất biến nhưng cần bộ nhớ tạm.

```ts
function sortedPermutationByX(
  x: Float32Array,
  count: number
): number[] {
  const order = Array.from(
    { length: count },
    (_, index) => index
  );

  order.sort((a, b) => x[a] - x[b]);
  return order;
}
```

Sau đó áp dụng `order` đồng nhất cho ID, x, y, vx và vy. Nếu cần thứ tự xác định khi hai x bằng nhau, thêm tie-breaker ổn định như ID.

### 17.2. Duy trì một index view

Thay vì di chuyển toàn bộ dữ liệu, giữ mảng thứ tự `order[]` trỏ tới vị trí vật lý. Consumer duyệt theo order view:

```ts
for (const physicalIndex of order) {
  // Đọc các cột theo physicalIndex.
}
```

Ưu điểm là không phải chép tất cả cột ngay. Nhược điểm là truy cập gián tiếp có thể kém locality, và view phải được làm mới khi dữ liệu thêm/xóa hoặc khóa sort thay đổi.

### 17.3. Lọc bằng danh sách vị trí

Một phép lọc có thể trả `number[]` vị trí thay vì sao chép tất cả cột. Đây là một view nhẹ nếu kết quả chỉ là một phần nhỏ và cần truy cập nhiều trường sau đó.

Tuy nhiên, vị trí có thể trở nên lỗi thời sau khi store compact hoặc swap-remove. Nếu view tồn tại lâu, cần version/generation hoặc giữ ID ổn định thay cho physical index.

## 18. Chuyển đổi giữa AoS và SoA

API/JSON thường dễ dùng AoS. Một system tính toán có thể cần SoA. Có thể chuyển đổi ở ranh giới:

```mermaid
flowchart LR
    A["JSON / DTO (AoS)"] --> B["Parse + validate"]
    B --> C["Domain records"]
    C --> D["Pack thành SoA"]
    D --> E["System xử lý theo cột"]
    E --> F["Chọn kết quả cần thiết"]
    F --> G["DTO / JSON"]
```

### 18.1. Chi phí chuyển đổi

Một lần chuyển đổi có thể gồm:

- Duyệt mọi bản ghi.
- Validate kiểu và miền.
- Cấp phát từng buffer.
- Sao chép số vào các cột.
- Xây ID index/dictionary.
- Khi xuất, tạo object/DTO và serialize lại.

Nếu chỉ chạy một phép tính nhỏ, chi phí pack/unpack có thể lớn hơn phần xử lý. Nếu một snapshot được quét nhiều lần, chi phí chuyển đổi có thể được phân bổ qua nhiều lượt.

### 18.2. Không chuyển mọi dữ liệu sang SoA

Chỉ chuyển những trường nằm trong đường truy cập nóng. Ví dụ một hệ thống chỉ tính `x`, `y`, `vx`, `vy` có thể giữ metadata văn bản ở dạng object/ID riêng. Việc chuyển tất cả trường sang typed arrays có thể làm code phức tạp mà không giúp workload.

### 18.3. Tạo snapshot theo batch

Một cách tổ chức:

1. Nhận và xác thực batch.
2. Tạo SoA snapshot cho các trường cần tính.
3. Chạy các system trên snapshot.
4. Tạo kết quả/command.
5. Áp dụng command vào nguồn có thẩm quyền theo transaction hoặc bước commit.
6. Xây lại/đồng bộ index và snapshot tiếp theo.

Điều này tách phép tính khỏi trạng thái lưu trữ, nhưng phải xác định cách giải quyết xung đột nếu nguồn thay đổi trong khi snapshot đang được xử lý.

## 19. Bộ nhớ, dung lượng và chi phí truy cập

Với bốn cột `Float32Array` (`x`, `y`, `vx`, `vy`) cho `N` thực thể:

\[
M_{\mathrm{columns}} = 4 \times 4 \times N = 16N\ \text{byte}
\]

Với một triệu thực thể, riêng bốn cột số cần khoảng 16.000.000 byte, tương đương khoảng 15,3 MiB theo cách tính 1 MiB = 1.048.576 byte.

Chưa tính:

- Mảng ID dạng chuỗi.
- Map ID → vị trí.
- Các cột phụ, validity và metadata.
- Buffer tạm khi pack, sort, grow hoặc snapshot.
- Overhead của runtime và backing stores.

### 19.1. AoS không có một con số cố định để so sánh trong JavaScript

Không thể so 16 MB với một con số object JavaScript chung. Kích thước object phụ thuộc engine, hidden classes/shapes, tham chiếu, string, GC và các tối ưu nội bộ. Cần đo heap/RSS bằng công cụ của runtime trên dữ liệu đại diện.

### 19.2. Working set và cache

Một vòng lặp chỉ đọc `x` và `vx` có working set nhỏ hơn việc đọc mọi trường. Với SoA, system có thể bỏ qua các cột không liên quan. Tuy nhiên, nếu system tiếp tục tra `ids` hoặc Map trong mỗi vòng, truy cập ngẫu nhiên đó có thể làm mất lợi ích locality.

Hãy chuyển các tra cứu cần thiết ra ngoài vòng lặp nóng, dùng chỉ số liên tục nếu phù hợp, và tránh cấp phát object cho từng phần tử nếu benchmark cho thấy GC là nút thắt.

### 19.3. Tính cục bộ và bộ nhớ đệm không bảo đảm tốc độ

Kết quả còn phụ thuộc:

- CPU cache, memory bandwidth và TLB.
- Trình biên dịch/JIT có tối ưu vòng lặp hay không.
- Số nhánh và độ phân bố dữ liệu.
- Số cột đọc cùng lúc.
- Working set có vừa cache hay không.
- Mức song song và tranh chấp ghi.
- Chi phí cấp phát và chuyển đổi.

SoA là một cách tổ chức tạo cơ hội cho locality; benchmark mới xác định lợi ích thực.

## 20. Đo và so sánh AoS/SoA công bằng

Một benchmark tốt cần dùng cùng dữ liệu, cùng phép tính, cùng độ chính xác và cùng kết quả kiểm tra.

### 20.1. Các workload nên thử

| Workload | Câu hỏi |
| --- | --- |
| W1: chỉ quét `x` và `vx` | SoA có giảm thời gian đọc trường cần thiết không? |
| W2: đọc tất cả trường của mỗi thực thể | AoS có thuận lợi hơn không? |
| W3: cập nhật mọi vị trí mỗi frame | Chi phí ghi cột và cache ra sao? |
| W4: tra cứu ngẫu nhiên theo ID | Map + SoA có tốn pointer chasing không? |
| W5: thêm/xóa 10% thực thể | Chi phí duy trì cột và index thế nào? |
| W6: sort theo một trường | Copy mọi cột hay dùng permutation tốt hơn? |
| W7: pack/unpack mỗi request | Chuyển đổi có ăn hết lợi ích không? |
| W8: chạy nhiều system liên tiếp | Lợi ích có tích lũy qua nhiều lượt quét không? |
| W9: chunk nhỏ/lớn | Throughput và latency thay đổi thế nào? |
| W10: dữ liệu lệch và nhánh | Vectorization có còn hiệu quả không? |

### 20.2. Chỉ số cần ghi

- Thời gian chạy p50/p95/p99 nếu workload có độ trễ.
- Throughput: thực thể/giây hoặc byte/giây.
- Peak heap/RSS và dung lượng sau khi ổn định.
- Số lần cấp phát và thời gian GC nếu có công cụ đo.
- Chi phí pack/unpack, grow, sort, update và delete.
- Số lần tra Map/ID trong vòng lặp nóng.
- Độ chính xác/sai số kết quả.
- Phiên bản runtime, CPU, hệ điều hành, kích thước dữ liệu và seed.

### 20.3. Mẫu benchmark tối thiểu

```ts
function sumXAoS(rows: readonly Particle[]): number {
  let total = 0;
  for (let i = 0; i < rows.length; i++) {
    total += rows[i].x + rows[i].vx;
  }
  return total;
}

function sumXSoA(store: ParticleSoA): number {
  let total = 0;
  for (let i = 0; i < store.activeCount; i++) {
    total += store.x[i] + store.vx[i];
  }
  return total;
}

function measure(
  name: string,
  run: () => number,
  rounds: number
): void {
  let checksum = 0;
  for (let i = 0; i < 5; i++) checksum += run();

  const start = performance.now();
  for (let i = 0; i < rounds; i++) checksum += run();
  const elapsed = performance.now() - start;

  console.log(name, elapsed, checksum);
}
```

Đây chỉ là khung minh họa. Benchmark đáng tin cậy cần nhiều lần chạy độc lập, dữ liệu đủ lớn, thứ tự thử nghiệm được đảo hoặc kiểm soát, thống kê phân vị và tránh chạy đồng thời workload gây nhiễu. Không kết luận chỉ từ một con số hoặc một lần chạy.

### 20.4. Không benchmark sai ngữ nghĩa

Nếu AoS dùng Float64 và SoA dùng Float32, hai kết quả có thể khác do độ chính xác. Nếu AoS đo cả object creation còn SoA chỉ đo vòng lặp, phép so sánh không công bằng. Hãy đo riêng:

1. Parse/validate.
2. Pack.
3. System computation.
4. Unpack/serialize.
5. End-to-end.

## 21. Kiểm thử các bất biến SoA

### 21.1. Ma trận kiểm thử

| Tình huống | Kỳ vọng |
| --- | --- |
| Không có thực thể | `activeCount=0`, các cột hợp lệ |
| Một thực thể | Mọi cột tại index 0 mô tả cùng ID |
| Thêm ID trùng | Từ chối, store không đổi |
| Capacity đầy | Không ghi vượt buffer |
| Số NaN/vô cực | Từ chối nếu hợp đồng yêu cầu hữu hạn |
| Giá trị vượt Float32 | Từ chối trước khi ghi |
| Cập nhật nhiều trường | Hoặc tất cả hợp lệ rồi ghi, hoặc không đổi |
| Xóa phần tử cuối | Giảm count, không sửa hàng khác |
| Xóa phần tử giữa | Swap-remove cập nhật mọi cột và ID index |
| Xóa ID không có | Trả false, store không đổi |
| Grow | Dữ liệu active được giữ nguyên |
| Sort | Mọi cột cùng permutation |
| View cũ sau compact | Phát hiện stale index hoặc dùng ID/generation |
| Snapshot copy | Thay đổi nguồn không làm thay đổi snapshot nếu yêu cầu copy |
| Buffer chia sẻ | Đồng bộ theo hợp đồng, không đọc dữ liệu nửa cập nhật |

### 21.2. So sánh lại với mô hình AoS tham chiếu

Trong test, giữ một bản mô hình tham chiếu đơn giản và so sánh sau các thao tác:

1. Tạo một danh sách `Particle[]` làm oracle.
2. Pack sang SoA.
3. Chạy cùng phép cập nhật trên cả hai mô hình.
4. Xóa/thêm theo cùng ID.
5. Đọc SoA trở lại thành bản ghi.
6. So sánh ID và giá trị theo sai số cho phép.
7. Chạy `assertParticleStore` để kiểm tra index và độ dài.

Nếu dùng `Float32Array`, không so sánh số thực bằng `===` với kết quả `number` gốc; cần xác định tolerance hoặc so sánh với giá trị đã làm tròn bằng `Math.fround`.

### 21.3. Kiểm thử property-based

Có thể sinh chuỗi thao tác add/update/remove với seed cố định. Sau mỗi thao tác:

- Số ID duy nhất bằng `activeCount`.
- Mọi ID trong `ids` ánh xạ về đúng index.
- Không có ID mồ côi trong Map.
- Các cột có cùng capacity đủ lớn và cùng thứ tự active.
- Các giá trị số hữu hạn theo hợp đồng.
- Kết quả truy vấn theo ID bằng mô hình tham chiếu.

Khi lỗi, lưu seed và chuỗi thao tác để tái hiện. Một bug do swap-remove thường chỉ xuất hiện sau một chuỗi thêm/xóa nhất định, không phải ở một trạng thái ban đầu đơn giản.

## 22. Lỗi thường gặp khi áp dụng SoA

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Tách cột nhưng không giữ cùng thứ tự | Giá trị của các thực thể bị trộn | Một API duy nhất quản lý row lifecycle |
| Dùng index làm định danh ổn định | Sau xóa/sort, tham chiếu trỏ sai | ID riêng và index map |
| Chỉ sort một cột | Cột khác không còn cùng thực thể | Áp dụng permutation cho mọi cột |
| Swap-remove nhưng quên cột | Dữ liệu hàng bị lệch | Test tất cả trường trong thao tác remove |
| Chọn Float32 mà không đo sai số | Mất độ chính xác hoặc overflow | Xác định miền và tolerance |
| Gán giá trị ngoài miền typed array | Wrap/clamp hoặc chuyển đổi không mong muốn | Validate trước khi ghi |
| Cho rằng Readonly khóa buffer | Nơi khác vẫn sửa typed array | Ownership, snapshot, copy |
| Tạo SoA rồi vẫn tạo object mỗi phần tử trong loop | Tăng allocation/GC | Giữ phép tính trên cột nếu phù hợp |
| Pack/unpack mỗi lần gọi | Chi phí chuyển đổi vượt lợi ích | Giữ snapshot và tái sử dụng khi hợp lệ |
| Chuyển mọi trường sang SoA | Tăng độ phức tạp không cần thiết | Chỉ tách các trường ở đường truy cập nóng |
| Dùng SoA để khẳng định đã có SIMD | Hiệu năng không như dự kiến | Profile runtime và kiểm chứng code path |
| Dùng buffer cũ sau grow | View/index có thể không còn đúng | Quản lý version và ownership |
| Xóa hàng nhưng không cập nhật ID map | Tra cứu trả vị trí sai | Đối soát index sau lifecycle operations |
| Dùng SharedArrayBuffer mà không đồng bộ | Race condition và dữ liệu không nhất quán | Giao thức đồng bộ rõ, chỉ chia sẻ khi cần |

## 23. Bài tập thực hành

### Bài 1 — Vẽ lại AoS và SoA

Một bản ghi cảm biến gồm `sensorId`, `timestamp`, `temperature`, `humidity`, `batteryLevel`. Hãy vẽ AoS và SoA cho 4 cảm biến. Một system chỉ tính trung bình nhiệt độ sẽ đọc cột nào? Khi UI hiển thị một cảm biến, nó cần những trường nào?

### Bài 2 — Chọn typed array

Một hệ thống lưu:
- trạng thái có 5 giá trị,
- số lần retry tối đa 200,
- nhiệt độ cần độ chính xác đến 0,01 độ,
- ID là UUID.

Chọn kiểu biểu diễn cho từng trường. Giải thích vì sao không chuyển UUID thành số nhỏ chỉ để tiết kiệm bộ nhớ.

### Bài 3 — Tính dung lượng

Có 2 triệu thực thể với bốn cột Float32 `x`, `y`, `vx`, `vy`. Tính số byte của bốn cột và xấp xỉ MiB. Những cấu trúc nào chưa được tính trong kết quả?

### Bài 4 — Phát hiện lỗi lệch cột

Sau swap-remove tại index 4, code chỉ chép `x`, `y`, `vx`, quên `vy`. Viết test nào phát hiện lỗi này? Vì sao kiểm tra riêng từng cột vẫn có thể không tìm ra?

### Bài 5 — Giữ ID ổn định

Một entity ID `E-10` đang ở index 2. Sau khi xóa entity ở index 2 bằng swap-remove, entity cuối chuyển vào vị trí này. `indexById` cần thay đổi thế nào? Vì sao client không nên giữ index 2 làm tham chiếu lâu dài?

### Bài 6 — SoA hay AoS?

Một hệ thống có hai system:
- System A quét `x`, `y`, `vx`, `vy` của mọi entity mỗi frame.
- System B lấy một entity theo ID rồi đọc 20 trường của nó.

Đề xuất bố trí và cách đánh giá liệu một cấu trúc lai có tốt hơn không.

### Bài 7 — Float32 và sai số

Một giá trị tọa độ 1.23456789 được chuyển vào Float32Array. Giải thích vì sao giá trị đọc ra không nhất thiết bằng số đầu vào. Hãy đề xuất test với tolerance phù hợp cho mô phỏng.

### Bài 8 — Sắp xếp theo X

Có SoA gồm `ids`, `x`, `y`, `vx`, `vy`. Bạn muốn sắp xếp theo X. Viết thuật toán permutation hoặc giải thích cách áp dụng cùng thứ tự cho mọi cột. Khi nào giữ một `order[]` view tốt hơn copy tất cả cột?

### Bài 9 — ECS và archetype

Một entity chuyển từ archetype `(Position, Velocity)` sang `(Position, Velocity, Health)`. Liệt kê dữ liệu phải di chuyển, index/handle cần cập nhật và cách tránh tham chiếu cũ trỏ tới slot đã tái sử dụng.

### Bài 10 — Benchmark công bằng

Hãy thiết kế benchmark so sánh AoS và SoA cho 1 triệu hạt. Chỉ số nào cần tách riêng cho pack, compute, update, delete, GC và end-to-end? Vì sao cần nhiều lần warm-up/chạy?

### Bài 11 — Chọn AoSoA

Một thuật toán xử lý vector 4 lane trên các hạt nhưng cũng thường truy cập tất cả trường của một nhóm nhỏ. Khi nào AoSoA có thể phù hợp? Cần đo kích thước block và tail processing như thế nào?

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** AoS là mảng bốn bản ghi cảm biến, mỗi bản ghi có năm trường. SoA có năm cột riêng. System trung bình chỉ cần `temperature`; UI chi tiết có thể đọc các trường của một ID. Cần giữ ID → vị trí.

**Bài 2.** Trạng thái có thể dùng mã cố định `Uint8Array`; retry dùng `Uint8Array` nếu miền 0..200; nhiệt độ có thể dùng `Float32Array` nếu sai số được kiểm chứng hoặc `Float64Array` nếu cần độ chính xác cao hơn; UUID giữ chuỗi hoặc dạng byte 128-bit theo một format có version. Không tự rút gọn định danh.

**Bài 3.** `2.000.000 × 4 cột × 4 byte = 32.000.000 byte`, xấp xỉ 30,5 MiB. Chưa tính ID, Map, buffer tạm, cột phụ, validity, object và runtime overhead.

**Bài 4.** Tạo các entity có `vy` khác nhau; xóa phần tử giữa; đọc lại toàn bộ entity theo ID và xác minh `vy` của entity cuối đã chuyển đúng. Test toàn hàng phát hiện lệch, trong khi từng cột có thể vẫn chứa các số hợp lệ nên không báo lỗi riêng.

**Bài 5.** Gỡ ID bị xóa; nếu hàng cuối chuyển vào index 2 thì cập nhật `indexById` của ID hàng cuối thành 2; giảm activeCount. Index là vị trí vật lý dễ đổi, không phải ID ổn định.

**Bài 6.** System A phù hợp SoA; System B có thể thích AoS hoặc một API tra ID tạo view/record. Có thể dùng mô hình miền AoS bên ngoài và SoA cho snapshot tính toán. Benchmark cả hai system và chi phí chuyển đổi.

**Bài 7.** Float32 có 24 bit chính xác significand (bao gồm bit ẩn) nên làm tròn giá trị thập phân không biểu diễn chính xác trong nhị phân. Test so sánh sai số tuyệt đối/tương đối theo miền mô phỏng, không đòi `===` nếu không phải bit-exact.

**Bài 8.** Tạo `order = [0..N-1]`, sort theo `x[order[i]]` kèm tie-breaker ổn định, rồi dùng cùng permutation cho mọi cột hoặc giữ `order` làm view. View hợp lý khi cần đọc theo một thứ tự phụ nhưng không muốn chép cột; cần xử lý stale view sau cập nhật.

**Bài 9.** Chuyển entity cùng Position/Velocity sang vùng/archetype mới, khởi tạo Health, gỡ slot cũ và cập nhật entity→archetype/slot mapping. Dùng generation counter nếu slot có thể tái sử dụng.

**Bài 10.** Đo parse/validate/pack, vòng compute, truy cập ngẫu nhiên, update/remove, peak memory, allocations/GC và serialize. Warm-up để JIT ổn định; nhiều lần chạy để giảm nhiễu và báo phân vị/thống kê.

**Bài 11.** AoSoA có thể hữu ích khi block chứa một số lane phù hợp phép vector và system thường xử lý các trường của nhóm nhỏ. Benchmark vài kích thước block, đo cache/throughput/latency và xử lý phần tử cuối không đủ lane; không suy ra kích thước tối ưu chỉ từ độ rộng SIMD lý thuyết.

</details>

## 24. Bảng kiểm trước khi đưa SoA vào hệ thống

- [ ] Workload nóng và các trường thường đọc đã được xác định.
- [ ] SoA có lợi ích cụ thể so với AoS được đo hoặc có giả thuyết kiểm chứng được.
- [ ] Mọi cột có cùng số phần tử hoạt động và cùng thứ tự hàng.
- [ ] Kiểu số phù hợp miền, độ chính xác và giới hạn.
- [ ] Đầu vào được validate trước khi chuyển vào typed arrays.
- [ ] ID ổn định tách khỏi vị trí vật lý.
- [ ] Add/update/remove/sort/grow được đóng gói trong API sở hữu store.
- [ ] Swap-remove cập nhật mọi cột và ID index.
- [ ] Các view, snapshot và buffer có ownership/version rõ.
- [ ] Cột optional có validity/nullable semantics rõ.
- [ ] Chi phí pack/unpack, allocation và GC đã được đo.
- [ ] SIMD chỉ được tuyên bố khi đã xác minh trên runtime đích.
- [ ] Có test đối chiếu với mô hình AoS tham chiếu.
- [ ] Có test chuỗi thao tác và trường hợp xóa/thêm/sắp xếp.
- [ ] Đã đánh giá liệu SoA, AoS hay AoSoA phù hợp hơn cho từng system.

## 25. Thuật ngữ và kết luận

- **AoS (Array of Structures):** mảng các bản ghi, mỗi phần tử gom nhiều trường.
- **SoA (Structure of Arrays):** mỗi trường được lưu trong một mảng riêng; các phần tử cùng index tạo thành một thực thể logic.
- **AoSoA (Array of Structures of Arrays):** chia thành block; trong mỗi block, từng trường có mảng riêng.
- **Typed array:** mảng số có kiểu và độ rộng cố định, dùng backing buffer.
- **ArrayBuffer:** vùng bộ nhớ thô đứng sau typed arrays/DataView.
- **Cache line:** khối dữ liệu CPU di chuyển giữa các mức cache và bộ nhớ.
- **Spatial locality:** xu hướng truy cập các địa chỉ gần nhau.
- **Temporal locality:** xu hướng dùng lại dữ liệu gần thời điểm vừa truy cập.
- **Working set:** tập dữ liệu một đoạn workload thường xuyên truy cập.
- **Vectorization:** biến phép tính tuần tự thành xử lý trên nhiều phần tử trong một thao tác khi compiler/runtime hỗ trợ.
- **SIMD:** một chỉ thị thao tác trên nhiều lane dữ liệu cùng kiểu.
- **ECS:** Entity–Component–System, mô hình tổ chức dữ liệu thực thể theo component và system xử lý.
- **Archetype:** nhóm entity có cùng tập component trong một số kiến trúc ECS.
- **Stable ID:** định danh không phụ thuộc vị trí vật lý hiện tại.
- **Swap-remove:** xóa bằng cách đưa phần tử cuối vào vị trí bị xóa, thường không giữ thứ tự.
- **Generation counter:** số thế hệ giúp phân biệt slot hiện tại với tham chiếu cũ.
- **Ownership:** quy tắc module nào được đọc, sửa, chia sẻ hoặc thay thế buffer.
- **Backpressure/batch:** điều tiết tốc độ xử lý và chia công việc thành các phần có giới hạn.

**Kết luận:** SoA tách từng trường thành mảng riêng để phục vụ các system đọc hoặc cập nhật cùng một trường trên nhiều thực thể. Bố trí này có thể giảm lượng dữ liệu không cần đọc, tăng tính liên tục của truy cập và tạo điều kiện cho xử lý theo lô hoặc vectorization. Đổi lại, mọi cột phải giữ cùng số phần tử, cùng thứ tự và cùng vòng đời; định danh ổn định phải được tách khỏi vị trí vật lý. Hãy giữ mô hình logic rõ ràng, đóng gói các thao tác thay đổi store và chỉ chuyển sang SoA/AoSoA khi benchmark đầu cuối chứng minh lợi ích trên workload thực.
