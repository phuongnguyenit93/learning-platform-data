# Giảm phân nhánh dựa trên cách phân nhóm dữ liệu

Trong một vòng lặp xử lý nhiều phần tử, câu lệnh `if` đôi khi không đắt vì bản thân phép so sánh, mà vì CPU phải dự đoán **nhánh nào sẽ được thực thi** và vì các phần tử trong cùng lô phải đi qua **những công thức khác nhau**. Nếu dữ liệu xen kẽ ngẫu nhiên giữa nhiều loại xử lý, bộ xử lý có thể khó dự đoán luồng lệnh; trình biên dịch cũng khó biến vòng lặp thành những phép tính vector đều đặn.

Một kỹ thuật của **Data-Oriented Design** là **phân nhóm những phần tử có cùng cách xử lý**, rồi thực hiện từng phép biến đổi trên một nhóm đồng nhất. Thay vì kiểm tra loại phần tử ở mỗi lượt của vòng lặp nóng, ta kiểm tra ở bước **phân loại**, sau đó chạy một số vòng lặp chuyên biệt. Cách này có thể cải thiện tính dự đoán của nhánh và tạo điều kiện cho batch/SIMD. Nhưng **phân nhóm cũng có chi phí**: quét để phân loại, tạo chỉ mục, sao chép hoặc hoán vị dữ liệu, và phục hồi thứ tự kết quả.

Bài thuộc chương **Vòng lặp và SIMD**, module **DATA_ORIENTED_PROGRAMMING**. Nội dung gắn với mục tiêu của module: xuất phát từ dữ liệu và phép biến đổi, giữ hợp đồng rõ ràng, giới hạn mutation, cân nhắc bố trí bộ nhớ, locality, ECS, xử lý theo lô và SIMD. Trọng tâm không phải “xóa mọi `if`”, mà là **khi nào nên biến một nhánh trên từng phần tử thành một quyết định phân nhóm ở cấp dữ liệu**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **branch prediction**, **branch misprediction** và vì sao phân bố dữ liệu ảnh hưởng hiệu năng vòng lặp.
2. Phân biệt ba cách xử lý: một vòng lặp có nhánh, nhiều vòng lặp theo **danh sách chỉ mục nhóm**, và các **vùng dữ liệu liên tiếp theo nhóm**.
3. Chọn cách phân nhóm theo trường quyết định phép toán: loại, trạng thái, component, miền giá trị hoặc tính hợp lệ.
4. Thiết kế hàm phân loại và cập nhật kết quả **không làm mất ID, đảo thứ tự có ý nghĩa hay thay đổi tác dụng phụ**.
5. Hiểu mối liên hệ với **AoS/SoA, SIMD mask, phần đuôi vector, archetype ECS** và các giới hạn của chúng.
6. Ước lượng chi phí phân loại/hoán vị và nhận biết khi nào **dữ liệu thay đổi quá thường xuyên** khiến tối ưu không đáng.
7. Benchmark trên các phân bố nhóm khác nhau, kiểm tra cả tính đúng và thời gian **end-to-end**.

## 2. Một vòng lặp có nhiều nhánh sẽ làm gì?

Giả sử mô phỏng các tác nhân theo ba chế độ chuyển động:

- `still`: đứng yên, không đổi vị trí và vận tốc.
- `cruise`: chuyển động với vận tốc không đổi.
- `accelerate`: cập nhật vận tốc theo gia tốc, rồi cập nhật vị trí theo vận tốc mới.

Mỗi tác nhân có `id`, `mode`, `x`, `vx` và `ax`. Một vòng lặp trực tiếp có thể viết như sau:

~~~typescript
for (const unit of units) {
  if (unit.mode === "still") {
    // Không thay đổi.
  } else if (unit.mode === "cruise") {
    // x mới = x + vx * dt
  } else {
    // vx mới = vx + ax * dt
    // x mới = x + vx mới * dt
  }
}
~~~

Hàm cập nhật vẫn có thể **đúng và đủ nhanh**. Vấn đề chỉ xuất hiện nếu đây là một vòng lặp rất nóng, số phần tử lớn và những nhánh gây chi phí đáng kể theo profiling.

### Cùng một số phần tử, thứ tự khác nhau

~~~text
Dữ liệu phân tán:
  still, accelerate, cruise, still, cruise, accelerate, ...

Dữ liệu theo nhóm:
  still, still, still, cruise, cruise, cruise,
  accelerate, accelerate, accelerate, ...
~~~

Ở trường hợp nhóm đồng nhất, CPU có thể gặp **những quyết định giống nhau liên tiếp**. Ở trường hợp phân tán khó dự đoán, nhánh có thể liên tục thay đổi hướng; nếu dự đoán sai, CPU phải loại bỏ một phần công việc thực thi suy đoán và nạp lại luồng lệnh phù hợp.

**Không có quy tắc “xen kẽ là chắc chắn chậm”**: bộ dự đoán nhánh hiện đại có thể học những mẫu lặp lại, kể cả một số mẫu xen kẽ. Một phân bố ngẫu nhiên có xác suất gần 50/50 thường khó đoán hơn một nhánh gần như luôn đúng, nhưng kết quả vẫn phụ thuộc CPU, mã máy và dữ liệu.

### Sơ đồ trước và sau

~~~mermaid
flowchart LR
    A["Dữ liệu nhiều chế độ"] --> B["Một vòng lặp"]
    B --> C{"mode?"}
    C --> D["still"]
    C --> E["cruise"]
    C --> F["accelerate"]
    G["Dữ liệu nhiều chế độ"] --> H["Phân loại một lần"]
    H --> I["Nhóm still"]
    H --> J["Nhóm cruise"]
    H --> K["Nhóm accelerate"]
    I --> L["Vòng lặp chuyên biệt"]
    J --> L
    K --> L
~~~

Phương án thứ hai **không xóa bỏ quyết định về loại**; nó **di chuyển quyết định sang bước phân nhóm**, để phần xử lý nóng có thể đều đặn hơn.

## 3. Hiểu đúng về branch prediction

Về mặt mô hình, khi gặp một nhánh điều kiện, CPU có thể đoán hướng thực thi để giữ pipeline bận rộn. Nếu đoán đúng, việc thực thi tiếp diễn thuận lợi. Nếu đoán sai, một phần công việc suy đoán phải bị hủy và pipeline có thể mất thời gian phục hồi.

| Thuật ngữ | Ý nghĩa thực dụng |
| --- | --- |
| **Conditional branch** | Quyết định đổi luồng điều khiển, ví dụ nhảy tới code xử lý `cruise`. |
| **Branch predictor** | Cơ chế phần cứng dự đoán nhánh sẽ rẽ theo hướng nào. |
| **Misprediction** | Dự đoán sai và phải phục hồi luồng thực thi. |
| **Branchless code** | Mã tránh một số nhánh điều khiển, có thể dùng phép chọn, mask hoặc số học. |
| **Batch homogeneous** | Nhóm mà phần lớn phần tử sử dụng cùng một phép tính hoặc cùng đường xử lý. |

Không nên quy mọi khác biệt tốc độ cho branch prediction. Dữ liệu phân nhóm cũng có thể thay đổi **working set**, truy cập cache, số lần gọi hàm, số lần cấp phát và khả năng tối ưu của compiler.

**Câu hỏi cần trả lời bằng công cụ đo:** sau khi nhóm, chương trình nhanh hơn vì ít branch misses, vì quét bộ nhớ liên tiếp hơn, vì SIMD, hay chỉ vì bộ dữ liệu thử nghiệm nhỏ hơn?

## 4. Nhóm theo điều kiện quyết định phép biến đổi

Để phân nhóm đúng, chọn **khóa nhóm thật sự chi phối việc xử lý**.

| Workload | Khóa nhóm có thể hữu ích | Kernel hoặc phép xử lý |
| --- | --- | --- |
| Mô phỏng chuyển động | `still / cruise / accelerate` | Không cập nhật, cập nhật theo vận tốc, cập nhật theo gia tốc. |
| Render nhiều đối tượng | Loại vật liệu, shader hoặc pipeline | Gửi lệnh render với trạng thái tương đồng. |
| Bộ lọc dữ liệu | Hợp lệ / thiếu / cần kiểm tra đặc biệt | Xử lý phần hợp lệ bằng lô, phần lỗi theo luồng riêng. |
| Giải mã thông điệp | Kiểu message hoặc phiên bản schema | Mỗi decoder xử lý một nhóm định dạng. |
| Xử lý vector | Phần tử có mask giống nhau | Phép tính đều đặn hoặc lệnh chọn theo mask. |
| ECS | Tập component/archetype | System duyệt nhóm có component cần thiết. |

**Không phân nhóm theo mọi trường.** Nhóm quá chi tiết có thể tạo hàng nghìn nhóm nhỏ, làm tăng overhead và khiến mỗi nhóm không còn đủ phần tử để duyệt hiệu quả.

Một trường được dùng để phân nhóm phải có **hợp đồng rõ**: giá trị hợp lệ, nhóm mặc định, hành vi với giá trị không nhận diện và thời điểm nó được phép thay đổi.

## 5. Ba phương án tổ chức: không nhóm, nhóm chỉ mục, nhóm vật lý

### A. Một vòng lặp có nhánh

~~~text
units: [S, A, C, C, S, A, ...]
          ^  ^  ^  ^  ^  ^
Mỗi lượt: kiểm tra mode rồi tính.
~~~

Ưu điểm: code đơn giản, không cấp phát danh sách nhóm, giữ thứ tự tự nhiên. Nhược điểm tiềm năng: mỗi phần tử phải đi qua logic rẽ nhánh; tập dữ liệu nhiều loại có thể gây khó cho auto-vectorization.

### B. Nhóm bằng danh sách chỉ mục

~~~text
units:        [S, A, C, C, S, A]
stillIndices: [0, 4]
cruiseIndices:[2, 3]
accelIndices: [1, 5]
~~~

Ưu điểm: không cần hoán vị bản ghi; có thể giữ nguyên thứ tự kết quả; phân nhóm nhanh bằng một lượt quét. Nhược điểm: sau khi phân nhóm, vòng lặp vẫn phải truy cập `units[index]`, có thể **không liên tiếp** và phải thêm thao tác đọc chỉ mục.

### C. Nhóm vật lý thành những vùng liên tiếp

~~~text
Trước: [S0, A1, C2, C3, S4, A5]
Sau:   [S0, S4 | C2, C3 | A1, A5]
                ^         ^
           ranh giới nhóm
~~~

Ưu điểm: các phần tử trong cùng nhóm nằm gần nhau; vòng lặp chuyên biệt dễ quét tuần tự và có thể thân thiện hơn với cache/SIMD. Nhược điểm: tạo bản sao hoặc hoán vị; **chỉ mục cũ không còn chỉ đúng bản ghi** nếu dùng layout mới mà không có ánh xạ.

Không có phương án nào luôn nhanh hơn. Lựa chọn dựa vào **độ lớn nhóm, số lần tái sử dụng, tính cục bộ, tần suất đổi mode và yêu cầu giữ thứ tự**.

## 6. Ví dụ TypeScript: một vòng lặp có nhánh nhưng hợp đồng tường minh

Ta bắt đầu bằng một phiên bản dễ kiểm chứng làm **baseline**. Công thức dành cho `accelerate` dùng một bước **semi-implicit Euler**: tính vận tốc mới trước, rồi cập nhật vị trí. Đây là quy tắc cố ý, không được tự thay bằng công thức khác trong phiên bản tối ưu.

~~~typescript
type Mode = "still" | "cruise" | "accelerate";

type Unit = Readonly<{
  id: string;
  mode: Mode;
  x: number;
  vx: number;
  ax: number;
}>;

function checkUnits(units: readonly Unit[], dt: number): void {
  if (!Number.isFinite(dt) || dt < 0) {
    throw new Error("dt phải hữu hạn và không âm");
  }
  const seen = new Set<string>();
  for (const u of units) {
    if (u.id.trim() === "" || seen.has(u.id)) {
      throw new Error("ID rỗng hoặc trùng");
    }
    seen.add(u.id);
    if (u.mode !== "still" &&
        u.mode !== "cruise" &&
        u.mode !== "accelerate") {
      throw new Error("Mode không được hỗ trợ");
    }
    if (![u.x, u.vx, u.ax].every(Number.isFinite)) {
      throw new Error("Vị trí, vận tốc hoặc gia tốc không hữu hạn");
    }
  }
}

function ensureFinite(x: number, vx: number): void {
  if (!Number.isFinite(x) || !Number.isFinite(vx)) {
    throw new Error("Kết quả tính toán không hữu hạn");
  }
}

function advanceBaseline(
  units: readonly Unit[],
  dt: number
): readonly Unit[] {
  checkUnits(units, dt);

  return units.map(u => {
    if (u.mode === "still") return u;

    if (u.mode === "cruise") {
      const x = u.x + u.vx * dt;
      ensureFinite(x, u.vx);
      return { ...u, x };
    }

    const vx = u.vx + u.ax * dt;
    const x = u.x + vx * dt;
    ensureFinite(x, vx);
    return { ...u, x, vx };
  });
}

const initial: readonly Unit[] = [
  { id: "A", mode: "cruise",     x: 1,  vx: 2,  ax: 0 },
  { id: "B", mode: "still",      x: 10, vx: 0,  ax: 0 },
  { id: "C", mode: "accelerate", x: 0,  vx: 1,  ax: 2 },
  { id: "D", mode: "cruise",     x: -1, vx: -2, ax: 0 }
];

const expected = advanceBaseline(initial, 0.5);
console.log(expected.map(u => [u.id, u.x, u.vx]));
// A: [2, 2]; B: [10, 0]; C: [1, 2]; D: [-2, -2]
~~~

Các giá trị kiểm tra:

- A chạy với `vx = 2` trong `0.5` giây: `x = 1 + 2 × 0.5 = 2`.
- B đứng yên: `x = 10`.
- C cập nhật `vx = 1 + 2 × 0.5 = 2`, rồi `x = 0 + 2 × 0.5 = 1`.
- D cập nhật `x = -1 + (-2) × 0.5 = -2`.

Phiên bản này cố ý chỉ tính lại các bản ghi cần cập nhật và trả mảng mới, giúp dễ kiểm tra. Trong runtime hiệu năng cao có thể sửa buffer tại chỗ khi **có quyền sở hữu độc quyền**, nhưng điều đó là quyết định riêng về mutation.

## 7. Nhóm chỉ mục trước, rồi xử lý từng loại

Ta phân loại trong một lượt duyệt, sau đó chỉ chạy các phép tính cho từng nhóm:

~~~typescript
type Buckets = Readonly<{
  still: readonly number[];
  cruise: readonly number[];
  accelerate: readonly number[];
}>;

function classifyByMode(units: readonly Unit[]): Buckets {
  const still: number[] = [];
  const cruise: number[] = [];
  const accelerate: number[] = [];

  units.forEach((u, index) => {
    switch (u.mode) {
      case "still":
        still.push(index);
        break;
      case "cruise":
        cruise.push(index);
        break;
      case "accelerate":
        accelerate.push(index);
        break;
      default:
        throw new Error("Mode không được hỗ trợ");
    }
  });

  return { still, cruise, accelerate };
}

function advanceByIndexBuckets(
  units: readonly Unit[],
  dt: number
): readonly Unit[] {
  checkUnits(units, dt);
  const buckets = classifyByMode(units);
  const output: Unit[] = [...units];

  // Nhóm "still" giữ nguyên, không cần vòng lặp tính toán.
  for (const index of buckets.cruise) {
    const u = units[index];
    const x = u.x + u.vx * dt;
    ensureFinite(x, u.vx);
    output[index] = { ...u, x };
  }

  for (const index of buckets.accelerate) {
    const u = units[index];
    const vx = u.vx + u.ax * dt;
    const x = u.x + vx * dt;
    ensureFinite(x, vx);
    output[index] = { ...u, x, vx };
  }

  return output;
}

const grouped = advanceByIndexBuckets(initial, 0.5);
console.log(grouped.map(u => [u.id, u.x, u.vx]));
// Cùng giá trị và thứ tự ID như expected.
~~~

### Điều gì đã thay đổi?

- Phân loại `mode` được thực hiện **một lần trên mỗi phần tử** ở bước xây bucket.
- Trong vòng xử lý `cruise` không có phép kiểm tra “đây là cruise hay accelerate?” cho từng phần tử.
- Trong vòng xử lý `accelerate` áp dụng cùng một công thức cho toàn nhóm.
- `output[index]` ghi về **vị trí ban đầu**, nên thứ tự và ID của mảng đầu ra vẫn được giữ.

### Điều gì chưa chắc được cải thiện?

- Ta vẫn phải quét mảng để phân loại, cấp phát ba danh sách và duyệt lại phần tử cần xử lý.
- `units[index]` có thể truy cập rời rạc, làm giảm tính cục bộ.
- TypeScript và `Array.map` không bảo đảm dùng SIMD. Đây là tối ưu về **cấu trúc luồng xử lý**, không tự là phép vector.
- Với nhóm nhỏ, các vòng lặp riêng, hàm và thao tác cấp phát có thể **chậm hơn baseline**.

### Chi phí thuật toán

Với `n` phần tử và số loại cố định là ba, phân nhóm bằng bucket cần **O(n)** thời gian và **O(n)** chỉ mục phụ. Các vòng lặp xử lý tổng cộng không quá `n` phần tử; toàn lượt vẫn **O(n)**. Đây là cải thiện tiềm năng về **hằng số và tính dự đoán**, không phải đổi từ `O(n²)` xuống `O(n)`.

## 8. Nhóm vật lý: dữ liệu cùng loại nằm liên tiếp

Danh sách chỉ mục không làm các bản ghi nằm gần nhau. Khi vòng lặp nóng chạy lặp lại nhiều lần, ta có thể cân nhắc **compact** những phần tử cùng `mode` thành một dãy mới:

~~~text
Nguồn:
  [cruise A, still B, accelerate C, cruise D]

Packed layout:
  [still B | cruise A, cruise D | accelerate C]

Offsets:
  still       [0, 1)
  cruise      [1, 3)
  accelerate  [3, 4)
~~~

### 8.1. Xây một layout gồm các cột có thứ tự theo nhóm

Đoạn mã sau dùng các kiểu và hàm đã định nghĩa phía trên. Nó tạo **bản sao dữ liệu tính toán**, giữ `sourceIndex` để ghép kết quả về đúng bản ghi nguồn:

~~~typescript
type Packed = Readonly<{
  ids: readonly string[];
  sourceIndex: readonly number[];
  x: Float64Array;
  vx: Float64Array;
  ax: Float64Array;
  cruiseBegin: number;
  accelerateBegin: number;
}>;

function packByMode(units: readonly Unit[]): Packed {
  const still: number[] = [];
  const cruise: number[] = [];
  const accelerate: number[] = [];

  units.forEach((u, i) => {
    if (u.mode === "still") still.push(i);
    else if (u.mode === "cruise") cruise.push(i);
    else if (u.mode === "accelerate") accelerate.push(i);
    else throw new Error("Mode không được hỗ trợ");
  });

  const sourceIndex = [...still, ...cruise, ...accelerate];
  const n = units.length;
  const x = new Float64Array(n);
  const vx = new Float64Array(n);
  const ax = new Float64Array(n);
  const ids: string[] = [];

  for (let packedRow = 0; packedRow < n; packedRow++) {
    const source = units[sourceIndex[packedRow]];
    ids.push(source.id);
    x[packedRow] = source.x;
    vx[packedRow] = source.vx;
    ax[packedRow] = source.ax;
  }

  return {
    ids,
    sourceIndex,
    x, vx, ax,
    cruiseBegin: still.length,
    accelerateBegin: still.length + cruise.length
  };
}
~~~

Vì JavaScript `number` là số thực double (binary64), `Float64Array` là lựa chọn biểu diễn minh họa gần với kiểu đầu vào hơn `Float32Array`. **Nó vẫn không biến JavaScript thành phép số học decimal chính xác**; nếu hợp đồng yêu cầu số nguyên hoặc decimal chính xác, phải chọn biểu diễn khác.

### 8.2. Xử lý theo các vùng liên tiếp và ghép kết quả

~~~typescript
function advancePacked(
  units: readonly Unit[],
  dt: number
): readonly Unit[] {
  checkUnits(units, dt);
  const p = packByMode(units);
  const nextX = new Float64Array(p.x);
  const nextVx = new Float64Array(p.vx);

  // Phần still ở đầu không cần tính toán.
  for (let i = p.cruiseBegin; i < p.accelerateBegin; i++) {
    const x = p.x[i] + p.vx[i] * dt;
    ensureFinite(x, p.vx[i]);
    nextX[i] = x;
  }

  for (let i = p.accelerateBegin; i < p.x.length; i++) {
    const vx = p.vx[i] + p.ax[i] * dt;
    const x = p.x[i] + vx * dt;
    ensureFinite(x, vx);
    nextVx[i] = vx;
    nextX[i] = x;
  }

  // Ghép dữ liệu theo vị trí nguồn, bảo toàn thứ tự public.
  const output: Unit[] = [...units];
  for (let i = 0; i < p.sourceIndex.length; i++) {
    const original = p.sourceIndex[i];
    output[original] = {
      ...units[original],
      x: nextX[i],
      vx: nextVx[i]
    };
  }
  return output;
}

const packedResult = advancePacked(initial, 0.5);
console.log(packedResult.map(u => [u.id, u.x, u.vx]));
// A: [2, 2]; B: [10, 0]; C: [1, 2]; D: [-2, -2]
~~~

Vòng lặp `cruise` và `accelerate` giờ duyệt **những cột liên tiếp**, không phải tải từng object qua chỉ mục rời. Đây là kiểu dữ liệu phù hợp hơn cho việc thử vectorization.

**Nhưng lưu ý:** ví dụ vẫn cấp phát và copy nhiều bộ đệm; nếu chỉ xử lý một tick rồi bỏ, chi phí `pack + scatter` có thể lớn hơn khoản tiết kiệm trong kernel. Với workload cần xử lý cùng nhóm qua nhiều tick, có thể **giữ packed layout làm storage nội bộ** và chỉ tạo projection kết quả khi thực sự cần.

### Hai lớp ánh xạ không được nhầm

Trong ví dụ, `packedRow` chỉ là vị trí vật lý sau phân nhóm, còn `id` là danh tính logic. `sourceIndex[packedRow]` cho biết vị trí ở mảng nguồn hiện tại, **không phải một ID bền vững**. Nếu mảng nguồn bị chèn, xóa hoặc sắp xếp, phải xây lại hoặc cập nhật phép ánh xạ.

Với ECS, cách làm tương đương là giữ `EntityId → row` trong từng chunk hoặc sparse set, rồi cập nhật đồng bộ khi entity chuyển vị trí.

## 9. Chọn thuật toán phân nhóm theo số loại và yêu cầu thứ tự

| Chiến lược | Phương pháp | Chi phí định hướng | Khi nào cân nhắc |
| --- | --- | --- | --- |
| Một lượt tạo **bucket** | Đưa phần tử/chỉ mục vào nhóm theo khóa | `O(n)` với số loại cố định và phân loại `O(1)` | Ít loại, cần giữ thứ tự trong từng nhóm, dễ triển khai. |
| **In-place partition** | Hoán vị để tách nhóm theo predicate | Thường `O(n)` cho một predicate | Có thể thay đổi thứ tự, muốn giảm cấp phát. |
| **Stable partition** | Tách nhóm và bảo toàn thứ tự trong từng phần | Phụ thuộc thuật toán và bộ nhớ hỗ trợ | Thứ tự tương đối trong nhóm quan trọng. |
| **Counting/bucket offsets** | Đếm số phần tử mỗi nhóm rồi ghi vào vùng dành sẵn | `O(n + k)` với `k` loại hữu hạn | Muốn packed storage và biết tập loại nhỏ. |
| **Sort theo khóa nhóm** | Sắp tất cả phần tử dựa trên khóa | Thường `O(n log n)` với so sánh | Cần thứ tự bổ sung hoặc nhiều khóa có ý nghĩa. |
| **Giữ nhóm từ trước** | Cập nhật chỉ khi membership đổi | Phụ thuộc số lần đổi nhóm | Cùng tập được xử lý nhiều lần. |

**Không cần dùng `sort` chỉ để gom ba trạng thái.** Một hoặc vài lượt bucket/partition thường đủ để tạo nhóm; sort còn có thể làm thay đổi thứ tự nghiệp vụ không cần thiết.

### Stable trong phạm vi nào?

**Stable partition** giữ thứ tự tương đối của các phần tử trong cùng phía của predicate. Một phép nhóm nhiều bucket có thể giữ thứ tự **trong từng bucket**, nhưng vẫn thay đổi **thứ tự toàn cục giữa các bucket**.

Ví dụ:

~~~text
Nguồn:     [A:cruise, B:still, C:cruise, D:still]
Sau nhóm:  [B:still, D:still, A:cruise, C:cruise]
~~~

Thứ tự A trước C và B trước D được giữ; nhưng B đi trước A trong layout mới. Nếu tác vụ cần thứ tự giao dịch hoặc sự kiện như nguồn, việc phân nhóm có thể **không tương đương về ngữ nghĩa**, dù sau cùng ta sắp lại danh sách kết quả.

## 10. Phân nhóm giúp gì cho SIMD và vectorization?

**SIMD** (*Single Instruction, Multiple Data*) thực hiện cùng một phép toán trên nhiều lane dữ liệu. Vòng lặp đồng nhất kiểu:

~~~text
for i in cruiseRange:
    x[i] = x[i] + vx[i] * dt
~~~

có mẫu số học và truy cập đều đặn hơn một vòng lặp liên tục chọn ba công thức khác nhau.

~~~text
Vector bốn lane cho nhóm cruise:

  x:  [x0 | x1 | x2 | x3]
  vx: [v0 | v1 | v2 | v3]
  dt: [dt | dt | dt | dt]

  out = x + vx * dt
~~~

**Lợi ích tiềm năng:**

1. Ít điều kiện phân loại lẫn trong kernel.
2. Các lane làm cùng một phép toán.
3. Các cột liên tiếp dễ load/store theo vector.
4. Compiler dễ nhận ra những phép tính độc lập giữa các lượt hơn.

**Nhưng không được hứa chắc sẽ có SIMD.** Mã máy phụ thuộc compiler/JIT, ISA, aliasing, sự phụ thuộc dữ liệu, kiểm tra lỗi trong vòng lặp và cấu hình tối ưu. Một vòng lặp có lời gọi kiểm tra hoặc nhánh ném lỗi vẫn có thể cản vectorization; có thể cần **kiểm tra toàn bộ đầu vào ở ranh giới**, sau đó kernel chạy trên dữ liệu đã hợp lệ theo quyền sở hữu rõ.

### Nhánh CPU không giống hoàn toàn sự phân kỳ GPU

Trên CPU, chi phí thường liên quan đến branch prediction, frontend, cache và khả năng tối ưu của compiler. Với GPU kiểu SIMT, khi các thread trong một nhóm thực thi theo những nhánh khác nhau có thể phát sinh **divergence** và các đường xử lý phải được điều phối. Trên CPU SIMD, một số lệnh xử lý điều kiện bằng **mask/predication** thay vì nhảy điều khiển từng lane.

Đó là các cơ chế liên quan nhưng **không phải một**. Phân nhóm dữ liệu có thể có ích trên cả CPU và GPU, song chi phí và lợi ích phải đo theo kiến trúc cụ thể.

### Mask cũng là một lựa chọn

Giả sử chỉ cần giữ số dương:

~~~text
values: [-3, 5, -1, 8]
mask:   [ 0, 1,  0, 1]
result: [ 0, 5,  0, 8]
~~~

Một phép so sánh và chọn theo mask có thể tránh nhánh điều khiển ở từng phần tử, nhưng có thể vẫn **tính hoặc tải dữ liệu cho những lane không được chọn**. Nếu các nhánh có phép tính đắt hoặc truy cập bộ nhớ đặc biệt, tách nhóm lại có lợi hơn; ngược lại, nếu mỗi nhánh chỉ có một phép toán đơn giản, phân nhóm có thể tốn hơn dùng mask ngay trong một lượt.

### Xử lý phần đuôi

Nếu một vector xử lý tám `float32` nhưng nhóm chỉ có 19 phần tử, có thể thực hiện hai lượt vector và xử lý ba phần tử còn lại bằng scalar hoặc masked operations phù hợp. **Không được đọc vượt khỏi buffer** chỉ để làm đủ vector.

Nhóm quá nhỏ có thể lãng phí nhiều lane hoặc phần lớn thời gian ở phần tail. Vì vậy có khi **gom các batch nhỏ thành batch lớn** trước khi gọi kernel hữu ích hơn việc tạo hàng trăm nhóm siêu nhỏ.

## 11. Branchless có phải luôn tốt hơn phân nhóm?

Không. Một biểu thức “không có `if`” có thể vẫn phải tính cả hai nhánh, tạo thêm truy cập hoặc làm thay đổi hành vi với dữ liệu lỗi.

Ví dụ ý tưởng branchless:

~~~text
result = condition ? calculationA : calculationB
~~~

Compiler có thể dùng một lệnh chọn hoặc một nhánh điều khiển; mã nguồn dùng toán tử ba ngôi **không chứng minh mã máy không có branch**.

Nguy hiểm hơn là kiểu:

~~~text
result = mask * calculationA + (1-mask) * calculationB
~~~

Cách này **không tương đương một cách tổng quát**:

- Có thể tính cả hai phép chia dù một nhánh không được phép chia cho 0.
- `0 × Infinity` hoặc `0 × NaN` vẫn có thể sinh `NaN` theo số học dấu phẩy động.
- Truy cập mảng vượt biên ở nhánh “không chọn” vẫn là lỗi.
- Các nhánh có I/O, cập nhật trạng thái hoặc sự kiện không thể thay bằng phép nhân mask.
- Đổi thứ tự phép cộng floating-point có thể làm khác kết quả vì làm tròn.

Chọn **branch, mask hoặc grouping** theo tính đúng và số liệu, không theo giả định rằng càng ít ký tự `if` thì càng nhanh.

## 12. Chi phí phân nhóm có được khấu hao hay không?

Gọi:

- `T_classify`: thời gian quét dữ liệu và xác định nhóm.
- `T_pack`: thời gian sao chép hoặc hoán vị sang layout mới (nếu có).
- `T_grouped`: thời gian chạy kernel trên các nhóm.
- `T_scatter`: thời gian ghép kết quả về thứ tự/ID công bố.
- `T_baseline`: thời gian chạy trực tiếp một lượt có nhánh.

Phân nhóm **một lần rồi xử lý một lần** chỉ có lợi nếu:

\[
T_{\text{classify}} + T_{\text{pack}} +
T_{\text{grouped}} + T_{\text{scatter}}
< T_{\text{baseline}}.
\]

Trong một số workload, nhóm được giữ để xử lý lại nhiều lần. Nếu có `K` lượt xử lý trên cùng bố trí, mô hình đơn giản:

\[
T_{\text{group}}(K) =
T_{\text{build}} + K\,T_{\text{grouped-pass}}
+ T_{\text{maintenance}},
\]

so với:

\[
T_{\text{baseline}}(K) = K\,T_{\text{baseline-pass}}.
\]

Ở đây `T_build` gồm phân loại và pack; `T_maintenance` gồm cập nhật nhóm khi entity thêm, xóa hoặc đổi chế độ, cùng chi phí xuất dữ liệu khi cần. Phân nhóm có lợi khi **tổng lợi ích qua nhiều lượt vượt chi phí xây và duy trì**.

### Tình huống minh họa

**Tập ổn định trong 500 tick:** nhiều entity giữ nguyên mode; packed layout được dùng lại, mỗi tick quét những nhóm lớn. Đây là ứng viên tốt hơn cho việc khấu hao chi phí phân loại.

**Mọi entity đổi mode mỗi tick:** phải chuyển nhiều entity giữa các nhóm hoặc xây lại toàn bộ layout. Chi phí duy trì có thể lấn át lợi ích kernel.

**Chỉ 200 phần tử mỗi request:** overhead tạo nhóm, cấp phát và ghép kết quả có thể lớn hơn thời gian của một vòng lặp `if`.

**Một phần trăm phần tử hoạt động:** duyệt toàn bộ dữ liệu có thể lãng phí; có thể duy trì active list, nhưng truy cập qua index lại rời rạc. Đo lựa chọn quét với mask, gather theo index hoặc compact active batch.

Không có một ngưỡng phần tử/tỷ lệ thay đổi chung cho mọi CPU và runtime.

## 13. Khi dữ liệu thay đổi nhóm: giữ membership đúng

Sau khi phân loại, tập nhóm là một **snapshot của trạng thái ở thời điểm phân loại**. Nếu `mode` của entity thay đổi nhưng cấu trúc nhóm không được cập nhật, kernel có thể dùng sai công thức.

~~~text
Tick 10:
  E-A thuộc nhóm cruise.

Giữa hai tick:
  E-A đổi sang accelerate.

Tick 11:
  Nếu E-A vẫn nằm trong nhóm cruise, hệ tính sai.
~~~

Ba chiến lược:

1. **Rebuild mỗi lượt:** đơn giản và dễ đúng; tốn `O(n)` cho phân nhóm.
2. **Cập nhật gia tăng:** chuyển entity từ nhóm cũ sang nhóm mới, cập nhật mọi bảng tra; phù hợp khi chỉ ít entity đổi nhóm.
3. **Command buffer tại điểm đồng bộ:** system phát lệnh đổi mode; áp dụng sau khi kết thúc lượt duyệt rồi cập nhật chỉ mục/layout trước lượt tiếp theo.

Ở ECS dùng archetype, một component `Paused` được thêm hoặc bỏ có thể làm entity **chuyển chunk/archetype**, gây chi phí sao chép/hoán vị. Nếu `Paused` thay đổi rất thường xuyên, có thể cần cân nhắc **bitmask/trạng thái** thay vì structural change, nhưng chỉ khi ngữ nghĩa nghiệp vụ cho phép.

### Xóa và swap-remove

~~~text
Trước:
  entityIds: [A, B, C]
  x:         [1, 4, 7]
  vx:        [3,-2, 0]

Xóa B theo swap-remove:
  entityIds: [A, C]
  x:         [1, 7]
  vx:        [3, 0]
~~~

Tất cả cột cần di chuyển **đồng bộ**; ánh xạ `EntityId → row` phải cập nhật khi C chuyển từ hàng 2 sang hàng 1. Nếu giữ chỉ mục cũ ở những nơi khác, chương trình có thể gán vận tốc của B cho C mà không ném lỗi.

**Vị trí trong group không phải danh tính logic.** Giữ ID hoặc handle có khả năng kiểm tra vòng đời, đặc biệt khi slot được tái sử dụng.

## 14. Hợp đồng thứ tự và tác dụng phụ: không được tự ý đảo

Phân nhóm làm thay đổi **thứ tự tính toán**. Nếu mỗi phần tử độc lập và đầu ra được ghép theo ID, thay đổi thứ tự có thể an toàn. Nhưng nếu có quan hệ phụ thuộc, nó có thể làm thay đổi nghiệp vụ:

| Tình huống | Có thể nhóm/đảo thứ tự không? | Lý do |
| --- | --- | --- |
| Tính vị trí độc lập từng entity từ cùng snapshot | Thường có thể | Không cần kết quả của entity khác trong cùng lượt. |
| Phát sự kiện theo đúng thứ tự nhận | Không tự ý đảo | Thứ tự sự kiện có thể là một phần hợp đồng. |
| Trừ tiền từ một số dư chung | Không tự ý đảo | Kết quả có thể phụ thuộc trình tự giao dịch. |
| Tổng floating-point | Cần quy tắc sai số | Phép cộng số thực máy không kết hợp tuyệt đối. |
| Ghi log theo sequence ID | Chỉ khi tái dựng thứ tự đúng | Log cần giữ quan hệ trước–sau theo hợp đồng. |
| Xử lý va chạm có cập nhật tức thời | Phụ thuộc thuật toán | Tác động của cặp trước có thể đổi kết quả cặp sau. |
| Bỏ qua bản ghi không hợp lệ rồi thu lỗi | Có thể phân luồng, nhưng phải giữ báo cáo lỗi | Không được làm mất ID, chỉ mục và nguyên nhân. |

### Scatter kết quả không hoàn nguyên tác dụng phụ

Nếu nhóm làm system chạy B trước A, rồi cuối cùng `output[]` được sắp lại theo thứ tự A, B, ta mới chỉ **phục hồi thứ tự hiển thị dữ liệu**. Những sự kiện đã phát ra, side effect đã thực hiện hoặc số ngẫu nhiên đã rút **không tự trở về thứ tự cũ**.

Một cách thiết kế an toàn hơn là:

1. **Tính kết quả cục bộ** trên snapshot bằng các batch độc lập.
2. Ghi kết quả tạm kèm **ID và thứ tự nguồn**.
3. **Sắp và áp dụng các side effect** ở một pha có thứ tự rõ nếu hợp đồng đòi hỏi.

Nếu cần transaction hoặc đồng thời nhiều nguồn ghi, còn phải có cơ chế commit/khóa/version chứ không thể chỉ dựa vào mảng kết quả.

## 15. AoS, SoA và ECS hỗ trợ phân nhóm ra sao?

### AoS: bản ghi đầy đủ

~~~text
[{id, mode, x, vx, ax, name},
 {id, mode, x, vx, ax, name},
 ...]
~~~

Nếu loop chỉ cần `x, vx, ax`, trường `name` có thể chiếm working set mà không được dùng. Tuy nhiên AoS tiện khi xử lý đầy đủ một bản ghi; cấu trúc object JavaScript không nên được đồng nhất với bố trí vật lý của `struct` trong C++.

### SoA: cột số liên tiếp

~~~text
mode: [C, A, S, C, A]
x:    [1, 0, 8, 4, 2]
vx:   [2, 1, 0,-2, 4]
ax:   [0, 2, 0, 0,-1]
~~~

SoA có thể giúp chỉ đọc những cột cần thiết. Nếu vẫn phải kiểm tra `mode[i]` ở mỗi hàng, vòng lặp còn nhánh. Có thể tiếp tục **group theo mode** để mỗi đoạn cột cùng sử dụng một công thức.

### ECS: nhóm theo thành phần hoặc trạng thái

Một system `Movement` yêu cầu `Position + Velocity`. ECS có thể cung cấp chunk gồm những entity đã có cả hai component; nhờ vậy không phải kiểm tra sự hiện diện của `Velocity` cho từng entity.

Nhưng phân loại theo **archetype** và theo **giá trị mode** không giống nhau:

- Archetype thường được xác định bởi **tập loại component**.
- Hai entity trong cùng archetype vẫn có thể có `mode` khác nhau.
- Nếu muốn loại bỏ nhánh `mode`, có thể cần thêm nhóm theo giá trị hoặc chọn mô hình component khác.
- Đổi tag component chỉ để phân nhóm có thể tạo **structural change** đắt hơn việc kiểm tra một boolean.

**ECS không tự xóa branch và không mặc nhiên là SIMD.** Nó cung cấp một nền tảng tổ chức dữ liệu; hiệu quả còn phụ thuộc cách query, layout, cập nhật nhóm và scheduling.

## 16. Cùng loại phép tính nhưng vẫn cần kiểm tra dữ liệu

Một cách tối ưu nguy hiểm là chuyển **mọi kiểm tra** ra khỏi vòng lặp mà không bảo đảm dữ liệu đã hợp lệ. Ví dụ với tọa độ:

- `x`, `vx`, `ax` phải ở miền số chấp nhận được.
- `dt` hữu hạn, không âm và có đơn vị được quy định.
- Kết quả không được `Infinity` hoặc `NaN` nếu hợp đồng cấm.
- ID phải duy nhất để ghép kết quả.
- Phần tử bị xóa trong quá trình cập nhật không được âm thầm nhận kết quả cũ.

Có thể đặt validation **tại ranh giới batch**, nhưng một số kiểm tra như **tràn sau phép nhân/cộng** vẫn có thể phụ thuộc giá trị kết quả và phải được giữ lại hoặc chứng minh không thể xảy ra bằng ràng buộc đầu vào.

**Đừng khẳng định vòng lặp không có nhánh chỉ vì đã phân nhóm mode.** Các kiểm tra kết quả, loop bounds và điều kiện khác vẫn tồn tại. Mục tiêu là giảm **nhánh phân loại lặp lại không cần thiết**, giữ nguyên những nhánh cần để bảo vệ hợp đồng.

## 17. Benchmark phân nhánh và phân nhóm một cách công bằng

Để biết grouping có ích không, cần đo ít nhất ba phương án:

1. **Baseline:** một vòng lặp `if/switch` trực tiếp.
2. **Index buckets:** phân nhóm danh sách chỉ mục, duyệt theo loại và scatter.
3. **Packed layout:** nhóm vật lý thành vùng liên tiếp, chạy kernel rồi công bố kết quả.

### Thiết lập dữ liệu thử nghiệm

| Biến số | Những tình huống cần thử |
| --- | --- |
| Quy mô `n` | Nhỏ, vừa, lớn; có tập nằm gọn trong cache và tập vượt cache. |
| Số nhóm | 2, 3, nhiều nhóm nhỏ; nhóm không có phần tử. |
| Tỷ lệ nhóm | 100% một nhóm; 90/10; gần đều; nhóm hiếm 1%. |
| Thứ tự nhóm | Đã gom, xen kẽ có quy luật, phân bố ngẫu nhiên cố định seed. |
| Độ nặng kernel | Một phép cộng, nhiều phép số học, truy cập dữ liệu khác. |
| Tỷ lệ đổi nhóm | Không đổi; thỉnh thoảng; gần như mỗi tick. |
| Kiểu layout | AoS, chỉ mục gián tiếp, packed SoA. |
| Yêu cầu đầu ra | Không cần giữ thứ tự, cần scatter theo ID, cần side effect có thứ tự. |

**Mẫu phân bố rất quan trọng.** Nếu tập thử đã được sắp theo loại trước, baseline có thể cũng có branch prediction tốt. Nếu mode ngẫu nhiên và kernel rất ngắn, chi phí branch có thể nổi bật hơn. Nếu kernel nặng hoặc truy cập RAM mới là bottleneck, lợi ích từ grouping có thể nhỏ hơn kỳ vọng.

### Đo metric nào?

| Metric | Nó trả lời |
| --- | --- |
| Thời gian kernel | Phần xử lý đồng nhất có chạy nhanh hơn không? |
| Thời gian phân nhóm/pack/scatter | Overhead trước/sau kernel là bao nhiêu? |
| Thời gian end-to-end | Cách mới có thật sự nhanh cho người dùng không? |
| Branch misses (nếu công cụ hỗ trợ) | Dự đoán nhánh có cải thiện không? |
| Cache misses/bandwidth | Nhóm có tăng/giảm tính cục bộ không? |
| Allocations và memory peak | Danh sách bucket/buffer tạo thêm bao nhiêu bộ nhớ? |
| SIMD/auto-vectorization report | Compiler có tạo lệnh vector cho kernel không? |
| Sai khác kết quả và thứ tự sự kiện | Tối ưu có giữ hợp đồng không? |

Không nên điền thời gian hay tỷ lệ tăng tốc giả định vào báo cáo như thể đã đo. Trên máy mục tiêu, hãy chạy nhiều lần, dùng dữ liệu đại diện, ghi compiler/runtime, phiên bản CPU và kiểm tra biến động do cache, nhiệt độ, JIT warm-up hoặc load nền.

### Phân tích bằng hai câu hỏi

**Câu hỏi 1:** Tách nhóm có cải thiện **thời gian riêng của phép xử lý** không?

**Câu hỏi 2:** Lợi ích đó có lớn hơn **chi phí phân nhóm và duy trì** trong toàn hệ thống không?

Nếu câu 1 đúng nhưng câu 2 sai, một tối ưu “trông rất nhanh” trong microbenchmark vẫn làm sản phẩm chậm hơn.

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Cho rằng mọi `if` đều gây chậm | Tối ưu không có bottleneck, làm code khó hiểu hơn | Profile và xác định nhánh thực sự quan trọng. |
| Phân nhóm mỗi lượt khi mode hiếm đổi mà không giữ kết quả | Trả chi phí phân loại nhiều lần | Tái sử dụng nhóm có phiên bản nếu quyền sở hữu cho phép. |
| Giữ nhóm cũ khi mode đổi | Dùng sai công thức cho entity | Rebuild hoặc cập nhật membership tại điểm đồng bộ. |
| Gom bằng sort cho vài loại nhỏ | Tốn `O(n log n)` và có thể đổi thứ tự | Thử bucket/partition `O(n)`. |
| Chỉ tạo index buckets rồi khẳng định locality tốt | Truy cập dữ liệu vẫn rời rạc | Đo; cân nhắc packed/chunk nếu đáng. |
| Hoán vị dữ liệu nhưng vẫn dùng index cũ làm ID | Kết quả gán nhầm entity | ID bền vững, mapping và scatter đúng. |
| Gom dữ liệu có side effect phụ thuộc thứ tự | Thay đổi kết quả nghiệp vụ | Tách tính toán và commit theo thứ tự có hợp đồng. |
| Thay branch bằng phép tính cả hai nhánh | Lỗi NaN, truy cập sai, thêm công việc vô ích | Dùng mask có kiểm soát hoặc giữ branch. |
| Coi ECS, SoA hoặc TypedArray bảo đảm SIMD | Đánh giá sai tốc độ | Kiểm tra mã máy/optimizer và benchmark. |
| Chỉ đo kernel không tính phân nhóm | Kết luận tăng tốc không đúng end-to-end | Đo phân loại, pack, scatter, maintenance. |
| Nhóm quá nhỏ hoặc quá nhiều | Chi phí điều phối, tail và cấp phát tăng | Gộp theo phép tính thực sự khác nhau, đo kích thước batch. |
| Bỏ validation để “không có nhánh” | Tính nhanh trên dữ liệu sai hoặc không an toàn | Giữ hợp đồng và các kiểm tra bắt buộc. |

## 19. Bài tập vận dụng

### Bài tập 1 — Đếm nhóm

Cho dữ liệu:

~~~text
[cruise:A, still:B, accelerate:C, cruise:D,
 still:E, accelerate:F, cruise:G]
~~~

**Yêu cầu:** Tạo ba bucket giữ thứ tự tương đối ban đầu trong từng bucket.

**Đáp án:** `still=[B,E]`, `cruise=[A,D,G]`, `accelerate=[C,F]`. Nếu ghép theo thứ tự nhóm `still → cruise → accelerate`, layout mới là `[B,E,A,D,G,C,F]`; thứ tự toàn cục đã thay đổi.

### Bài tập 2 — Phân nhóm có làm mất nhánh không?

Hệ thống phân nhóm thành `valid` và `invalid`, sau đó chạy vòng xử lý trên nhóm hợp lệ. Tại sao nói “không còn nhánh nào” là thiếu chính xác?

**Định hướng:** Phép phân loại vẫn cần quyết định; trong kernel vẫn có điều kiện vòng lặp, kiểm tra tràn hoặc các kiểm tra hợp đồng khác. Chỉ loại bỏ được **nhánh phân loại thường xuyên lặp lại** khỏi kernel.

### Bài tập 3 — Index buckets hay packed layout?

Một triệu phần tử có mode gần như không đổi trong 1.000 tick; mỗi tick chỉ đọc `x` và `vx`. So sánh:

1. Truy cập qua chỉ mục `units[index]`.
2. Pack hai cột thành những vùng liên tiếp theo mode.

**Định hướng:** Phương án (2) có thể thuận lợi cho locality/SIMD và khấu hao chi phí pack qua nhiều tick. Cần đo cả chi phí cập nhật nhóm, giữ ID và các bước khác, không kết luận chỉ từ kiểu dữ liệu.

### Bài tập 4 — Khi thứ tự là hợp đồng

Hai sự kiện `A` và `B` cùng thay đổi một số dư. Phân nhóm theo loại sự kiện khiến `B` chạy trước `A`, sau đó chỉ sắp kết quả hiển thị lại.

**Câu hỏi:** Tại sao cách này có thể sai?

**Định hướng:** Thứ tự thay đổi trạng thái đã đảo; scatter kết quả không hoàn nguyên side effect. Cần giữ thứ tự có thẩm quyền hoặc thiết kế một phép xử lý giao hoán/transaction có chứng minh đúng.

### Bài tập 5 — Tính ngưỡng lợi ích

Giả sử phân nhóm một lần tốn 18 ms; mỗi lượt baseline tốn 5 ms; mỗi lượt sau khi nhóm tốn 3 ms; không có chi phí bảo trì/scatter khác. Sau bao nhiêu lượt xử lý việc nhóm mới có lợi?

**Lời giải:** Với `K` lượt, tổng nhóm là `18 + 3K`, baseline là `5K`. Cần `18 + 3K < 5K`, hay `K > 9`. Từ **10 lượt trở lên** nhóm mới thắng theo những con số giả định này. Ví dụ chỉ để luyện mô hình chi phí, **không phải benchmark thực tế**.

### Bài tập 6 — Nhóm và SIMD

Một vector xử lý tám phần tử, nhưng nhóm `accelerate` chỉ có 19 phần tử. Hãy giải thích phần tail và vì sao vẫn có thể cần vòng scalar.

**Định hướng:** Hai lượt vector xử lý 16 phần tử, ba phần tử còn lại cần masked operations có bảo đảm phù hợp hoặc vòng scalar; không được tải ngoài phạm vi buffer.

### Bài tập 7 — ECS và tag đổi liên tục

Một hệ ECS thêm/gỡ `Paused` cho 70% entity mỗi frame. Query `Position + Velocity + NOT Paused` chạy rất nhanh, nhưng thời gian cả frame tăng.

**Định hướng:** Structural changes, di chuyển archetype, cập nhật ánh xạ và command buffer có thể đắt. Hãy đo tổng chi phí, so sánh phương án flag/mask theo đúng ngữ nghĩa thay vì chỉ đo query.

### Bài tập 8 — Kiểm thử tính tương đương

Viết thêm kiểm thử cho `advanceBaseline`, `advanceByIndexBuckets` và `advancePacked` với:

- Mảng rỗng, chỉ có một mode, mode xen kẽ và các nhóm có kích thước rất khác nhau.
- `dt = 0`, số âm ở `vx`/`ax` và kết quả chạm giới hạn biểu diễn.
- ID trùng và dữ liệu không hữu hạn (phải báo lỗi).
- So sánh **theo ID** và xác minh thứ tự đầu ra không đổi.

**Định hướng:** Hai bản tối ưu phải khớp quy tắc semi-implicit Euler của baseline, không chỉ khớp số lượng hàng. Nếu chuyển sang `float32` hoặc đổi thứ tự phép tính, cần tiêu chí sai số phù hợp.

## 20. Checklist quyết định trước khi phân nhóm

Trước khi thay một vòng lặp `if` bằng các nhóm dữ liệu, tự kiểm tra:

1. **Đã có số liệu?** Branch miss hoặc chi phí xử lý dị loại thật sự là bottleneck?
2. **Đã chốt hợp đồng?** Mỗi nhóm áp dụng công thức nào, xử lý mode lạ ra sao?
3. **Thứ tự có ý nghĩa không?** Có giao dịch, sự kiện, random number, reduction hay phụ thuộc giữa các entity?
4. **Group key ổn định không?** Cần rebuild hoặc migrate mỗi tick hay chỉ thỉnh thoảng?
5. **Layout sau nhóm như thế nào?** Chỉ là index buckets hay đã compact thành vùng liên tiếp?
6. **Dữ liệu có đồng bộ không?** ID và các cột còn khớp sau sort/swap-remove/chuyển chunk?
7. **Có dễ vector hóa hơn không?** Nhóm đủ lớn, phép toán độc lập, tail và aliasing được xử lý?
8. **Chi phí end-to-end có giảm không?** Đã tính classify, pack, scatter, memory và maintenance?
9. **Có đường quay lại không?** Baseline và kiểm thử vẫn tồn tại, tối ưu không ràng buộc API vào slot vật lý?

Nếu không trả lời được những câu hỏi này, **giữ một vòng lặp rõ ràng có `if`** thường an toàn và dễ bảo trì hơn một phép phân nhóm chưa có bằng chứng.

## 21. Tổng kết

- **Phân nhóm dữ liệu không xóa phép kiểm tra điều kiện**; nó **chuyển quyết định phân loại ra khỏi vòng lặp nóng**, giúp mỗi kernel xử lý tập phần tử có cùng công thức.
- **Branch prediction phụ thuộc phân bố dữ liệu và CPU**. Không thể kết luận một nhánh luôn chậm hoặc nhóm luôn nhanh khi chưa đo.
- **Index buckets** dễ triển khai và giữ thứ tự kết quả, nhưng truy cập qua chỉ mục có thể vẫn rời rạc; **packed layout** tạo các vùng liên tiếp thuận lợi hơn cho cache và khả năng vector hóa, đổi lại có chi phí sao chép/hoán vị.
- **Bucket/partition** thường hợp lý hơn sort khi chỉ cần tách một số ít loại; vẫn phải bảo vệ ID, các cột và hợp đồng thứ tự.
- **SIMD, mask và branchless** là những công cụ khác nhau. Chúng không thay thế validation, không tự an toàn với mọi nhánh và không bảo đảm tăng tốc tuyến tính.
- **Lợi ích phụ thuộc chi phí xây và duy trì nhóm**. Nhóm ổn định qua nhiều lượt có thể khấu hao tốt; nhóm đổi liên tục có thể làm giải pháp kém hơn baseline.
- **ECS có thể nhóm theo component/archetype**, nhưng không tự nhóm theo mọi giá trị dữ liệu và không tự bảo đảm locality hoặc SIMD.
- **Đúng trước, nhanh sau:** kiểm thử tính tương đương, giữ ý nghĩa của sự kiện và trạng thái, rồi benchmark cả classify, kernel, scatter, đồng bộ và kết quả end-to-end.

**Câu hỏi chốt:** Với một vòng lặp chứa nhiều `if`, bạn có thể chứng minh **điều kiện nào thực sự làm phép xử lý khác nhau, việc phân nhóm có giữ nguyên ngữ nghĩa hay không, dữ liệu sau nhóm nằm ở đâu và lợi ích đo được có vượt chi phí phân loại/di chuyển** không?
