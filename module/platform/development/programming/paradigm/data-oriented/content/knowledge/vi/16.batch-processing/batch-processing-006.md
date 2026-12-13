# Nén các phần tử hợp lệ vào vùng kết quả liên tiếp

Trong chương **Xử lý theo lô** của **Data-Oriented Programming (DOP)**, một thao tác xuất hiện rất thường xuyên là: **đọc một tập phần tử, chọn những phần tử đạt điều kiện và đặt chúng sát nhau ở đầu vùng kết quả**. Kỹ thuật này được gọi là *stream compaction*, *data compaction* hoặc *filter-and-pack*.

Ví dụ, một hệ mô phỏng có một triệu thực thể, nhưng trong frame hiện tại chỉ một phần có trạng thái `active`. Một bộ xử lý cảm biến nhận nhiều mẫu, trong đó một số mẫu không thuộc cửa sổ thời gian cần xử lý. Một bộ lọc truy vấn tìm các bản ghi có cờ hợp lệ rồi đưa chúng sang bước tính toán tiếp. Các tác vụ ấy không nhất thiết cần giữ “lỗ trống” của những phần tử bị loại. Chúng cần một đoạn dữ liệu **dày đặc**, có độ dài rõ ràng và có thể duyệt tuần tự.

Đây là một kỹ thuật phù hợp với DOP vì **quy tắc chọn**, **dữ liệu đầu vào**, **trạng thái bộ đệm** và **đầu ra** đều có thể diễn đạt rõ thành hợp đồng. Với Data-Oriented Design (DOD), nó còn tạo điều kiện cho **tính cục bộ theo không gian, xử lý theo lô, ECS và một số cách vector hóa/SIMD**. Tuy nhiên, nén dữ liệu cũng có chi phí: phải đọc nguồn, đánh giá điều kiện, di chuyển phần tử và có thể cấp phát hoặc duy trì ánh xạ chỉ số.

**Mục tiêu học tập:** hiểu stream compaction khác nén byte và sắp xếp thế nào; viết thuật toán hai chỉ số, tại chỗ và không tại chỗ; bảo toàn thứ tự và các cột SoA; sử dụng mask cùng prefix sum; quản lý capacity, aliasing và lifetime; ứng dụng vào ECS, batch và luồng dữ liệu; đồng thời kiểm chứng đúng đắn và hiệu năng.

## 1. Từ dữ liệu có lỗ trống đến vùng kết quả dày đặc

Xét một mảng gồm sáu phần tử. Mỗi phần tử có cờ `keep` xác định có cần đưa sang bước tiếp theo hay không:

```text
Chỉ số nguồn:   0    1    2    3    4    5
Giá trị:       12    8   20    4   15    9
Keep:           1    0    1    0    1    0

Kết quả mong muốn, stable:
Chỉ số đích:    0    1    2
Giá trị:       12   20   15
Số phần tử hợp lệ k = 3
```

Nếu cấp một vùng đích có sức chứa sáu phần tử, chỉ **ba ô đầu** chứa kết quả có nghĩa; các ô còn lại thuộc vùng dư:

```text
Destination capacity = 6
[12, 20, 15, _, _, _]
 |<-- k=3 -->|

Chỉ đọc vùng [0, k); vùng [k, capacity) không thuộc kết quả.
```

Ta cần phân biệt:

- **Filter (lọc):** quyết định phần tử nào được giữ dựa trên một predicate hoặc mask.
- **Compaction (nén dày đặc):** ghi những phần tử được giữ vào các vị trí liên tiếp, không để lỗ.
- **Stable compaction:** thứ tự tương đối của phần tử được giữ giống thứ tự nguồn; kết quả `12, 20, 15`.
- **Unstable compaction:** các phần tử được giữ có thể bị đổi thứ tự để tối ưu việc di chuyển; chỉ phù hợp nếu contract không yêu cầu thứ tự.
- **Capacity:** tổng số ô có thể ghi trong buffer.
- **Count/length:** số phần tử thực sự thuộc kết quả sau khi nén.

*Compaction* ở đây **không phải** nén dữ liệu kiểu ZIP hay thay biểu diễn để giảm số bit mỗi giá trị. Nếu giữ `k` trên `n` phần tử, việc giảm số phần tử phải xử lý về sau mới là lợi ích trực tiếp.

## 2. “Hợp lệ” là một hợp đồng, không phải một khái niệm mơ hồ

Trước khi viết vòng lặp, cần định nghĩa chính xác **điều kiện giữ lại**. Một số ví dụ:

| Bài toán | Điều kiện giữ lại | Khi nào không nên lặng lẽ bỏ? |
|---|---|---|
| Hệ ECS | Entity được đánh dấu `active` và có các component mà system yêu cầu | Dữ liệu component hỏng hoặc mapping ID sai |
| Xử lý sensor | `timestamp` nằm trong cửa sổ đã định, giá trị đã được kiểm tra | Mẫu malformed cần đi tới dead-letter queue/audit |
| Truy vấn kho | `stock > 0` và sản phẩm được phép hiển thị | Lỗi quyền truy cập hoặc tham chiếu dữ liệu không nhất quán |
| Đồ họa | Đối tượng nằm trong vùng nhìn thấy (*visible set*) | Ma trận biến đổi NaN có thể cần báo lỗi |
| Batch dự báo | Bản ghi đủ feature và đã vượt validation | Thiếu feature bắt buộc cần trả nguyên nhân |

Có **hai quyết định khác nhau**:

1. **Dữ liệu có hợp lệ về hợp đồng hay không?** Sai kiểu, ID trùng, NaN không được phép, phiên bản không khớp thường cần báo lỗi hoặc cách ly.
2. **Dữ liệu hợp lệ nhưng có được chọn cho tác vụ này không?** Entity không active, mẫu nằm ngoài cửa sổ thời gian hoặc đối tượng không hiển thị có thể được bỏ qua bình thường.

Đừng biến mọi lỗi dữ liệu thành “predicate trả false” nếu làm thế khiến hệ thống âm thầm mất dữ liệu hoặc làm sai báo cáo. Khi cần, phân luồng thành **accepted**, **rejected có lý do** và **invalid** thay vì chỉ một danh sách output.

### Hợp đồng hình thức

Với dữ liệu đầu vào `x[0..n)` và predicate `keep(x[i], i)`, stable compaction tạo `y[0..k)` sao cho:

\[
k = \sum_{i=0}^{n-1} \mathbf{1}_{\operatorname{keep}(x_i,i)}
\]

Với mọi `j` từ `0` đến `k - 1`, `y[j]` là phần tử được giữ ở vị trí thứ `j` của dãy nguồn. Không có phần tử không được giữ trong đoạn kết quả và không có phần tử được giữ nào bị bỏ sót hay nhân đôi.

Nếu predicate có side effect hoặc phụ thuộc dữ liệu mutable thay đổi trong lúc quét, điều kiện “được giữ” có thể không ổn định. Nên ưu tiên predicate **thuần, xác định được và tính trên một snapshot rõ ràng**.

## 3. Thuật toán hai chỉ số: đọc tới đâu, ghi dồn tới đó

Cách dễ hiểu nhất để tạo kết quả dày đặc là dùng hai chỉ số:

- `read` đi qua mọi phần tử đầu vào.
- `write` trỏ tới ô tiếp theo trong output.
- Chỉ khi phần tử được giữ, ta ghi nó vào `output[write]` rồi tăng `write`.

```text
read:     0  1  2  3  4  5
source:  12  8 20  4 15  9
keep:     Y  N  Y  N  Y  N

read=0 → output[0]=12, write=1
read=1 → bỏ qua,     write=1
read=2 → output[1]=20, write=2
read=3 → bỏ qua,     write=2
read=4 → output[2]=15, write=3
read=5 → bỏ qua,     write=3

Kết quả: output[0..3) = [12, 20, 15]
```

### 3.1. TypeScript: lọc giá trị số theo mask

Ta dùng `Float64Array` làm dữ liệu số và `Uint8Array` làm mask. Quy ước mask **chỉ có 0 hoặc 1**; giá trị khác bị xem là lỗi hợp đồng, không tự động diễn giải theo “truthiness”.

```ts
type PackedNumbers = Readonly<{
  storage: Float64Array;
  count: number;
}>;

function packByMask(
  input: Float64Array,
  mask: Uint8Array
): PackedNumbers {
  if (input.length !== mask.length) {
    throw new Error("Data và mask không cùng độ dài");
  }

  // Đọc đủ mask để xác minh hợp đồng trước khi tạo kết quả.
  // Với nguồn nội bộ đáng tin cậy, validation có thể nằm ở
  // ranh giới batch thay vì bên trong đường xử lý nóng.
  for (let i = 0; i < mask.length; i++) {
    if (mask[i] !== 0 && mask[i] !== 1) {
      throw new Error("Mask chỉ được chứa 0 hoặc 1");
    }
  }

  const storage = new Float64Array(input.length);
  let write = 0;
  for (let read = 0; read < input.length; read++) {
    if (mask[read] === 1) {
      storage[write] = input[read];
      write++;
    }
  }
  return { storage, count: write };
}

const values = Float64Array.from([12, 8, 20, 4, 15, 9]);
const mask = Uint8Array.from([1, 0, 1, 0, 1, 0]);
const packed = packByMask(values, mask);

console.log(packed.count); // 3
console.log(Array.from(packed.storage.subarray(0, packed.count)));
// [12, 20, 15]
```

**Lưu ý:** output là `storage` có capacity bằng `input.length`. Chỉ vùng `[0, count)` là kết quả. Trong ví dụ này, các vị trí còn lại của `Float64Array` mới cấp là 0, **không phải dữ liệu hợp lệ được ngầm thêm vào**. Chỉ nên truy cập các vị trí đó theo quy tắc capacity, không đưa toàn bộ `storage` đi serialize như một danh sách `n` phần tử.

### 3.2. Invariant của vòng lặp

Sau khi xử lý `read` phần tử đầu tiên:

1. `0 <= write <= read <= n`.
2. `storage[0..write)` chứa **chính xác những phần tử được chọn** trong `input[0..read)`.
3. Thứ tự các phần tử được giữ được bảo toàn.
4. Không có phần tử bị loại nào nằm trong đoạn `[0, write)`.

Tại cuối vòng, `read = n` nên `write = k`; đoạn `[0, k)` đúng là output mong muốn.

### 3.3. Chi phí cơ bản

Với `n` phần tử và `k` phần tử được giữ:

- Đánh giá mask: `O(n)`.
- Ghi phần tử vào output: **`k` lần**, không phải `n` lần.
- Vòng quét chính: `O(n)` thời gian.
- Bộ đệm output trong cách viết trên: `O(n)` phần tử capacity, dù chỉ `k` phần tử có nghĩa.
- Validation mask riêng: thêm một lượt `O(n)` nhưng không thay đổi bậc độ phức tạp.

Chi phí thực tế còn phụ thuộc vào branch prediction, cache, prefetch, kiểu dữ liệu, lượng cấp phát và mật độ phần tử được giữ.

## 4. Stable compaction tại chỗ: chỉ dùng một mảng

Nếu được phép sửa chính buffer đầu vào, không cần tạo buffer mới. **Stable in-place compaction** vẫn dùng hai chỉ số, nhưng cả hai cùng truy cập một mảng:

```ts
function compactInPlace<T>(
  items: T[],
  keep: (item: T, index: number) => boolean
): number {
  let write = 0;
  for (let read = 0; read < items.length; read++) {
    const item = items[read];
    if (keep(item, read)) {
      items[write] = item;
      write++;
    }
  }
  items.length = write; // Chỉ có Array thường mới thu nhỏ như vậy.
  return write;
}

const samples = [12, 8, 20, 4, 15, 9];
const kept = compactInPlace(samples, (x) => x >= 12);
console.log(kept);    // 3
console.log(samples); // [12, 20, 15]
```

**Vì sao có thể ghi đè an toàn?** Tại mọi thời điểm `write <= read`. Khi đọc phần tử nguồn ở `read`, vị trí đầu ra nằm ở chính `read` hoặc trước nó. Vì vậy việc ghi không ghi đè phần tử **chưa tới lượt đọc**.

Tuy nhiên, lập luận trên giả định predicate đánh giá từ **giá trị phần tử hiện tại và chỉ số**, không âm thầm đọc các phần tử lân cận đã có thể bị ghi đè. Ví dụ “giữ phần tử lớn hơn phần tử trước đó trong mảng gốc” không thể dùng trực tiếp một predicate đọc `items[index-1]` sau khi mảng đã bị nén; phải chụp snapshot hoặc lưu giá trị cần thiết từ nguồn.

### Những trường hợp không nên nén tại chỗ

- Nhiều consumer còn cần **dữ liệu nguồn nguyên vẹn**.
- Dữ liệu là snapshot bất biến hoặc thuộc một transaction chưa commit.
- Có worker khác có thể đang đọc/ghi vùng mảng.
- Cần giữ vị trí nguyên bản của phần tử để tham chiếu bằng index.
- Các phần tử là object và predicate dựa vào trạng thái chung có side effect.
- Muốn giữ thứ tự lẫn phân biệt đầy đủ các phần tử đã loại, chẳng hạn phục vụ audit.

**TypeScript `ReadonlyArray<T>` chỉ ngăn thao tác ghi ở mức kiểu; nó không tự tạo bản sao hoặc bảo vệ bộ nhớ ở runtime.** Hàm tại chỗ nên nhận quyền sở hữu rõ đối với mảng có thể sửa, không ép kiểu để ghi vào một snapshot được hứa là bất biến.

## 5. Stable và unstable: đổi thứ tự để giảm di chuyển?

Đôi khi thứ tự kết quả **không có ý nghĩa nghiệp vụ**. Ví dụ tập các entity đang active có thể được xử lý theo thứ tự bất kỳ, miễn mọi entity được chọn xuất hiện đúng một lần. Khi đó có thể dùng kỹ thuật **swap-with-last**:

```ts
function compactUnstableInPlace<T>(
  items: T[],
  keep: (item: T) => boolean
): number {
  let read = 0;
  let end = items.length;

  while (read < end) {
    if (keep(items[read])) {
      read++;
    } else {
      end--;
      items[read] = items[end];
      // Không tăng read: phần tử chuyển từ cuối vào
      // vị trí hiện tại vẫn cần kiểm tra.
    }
  }
  items.length = end;
  return end;
}

const unordered = [12, 8, 20, 4, 15, 9];
compactUnstableInPlace(unordered, (x) => x >= 12);
console.log(unordered); // Có thể là [12, 15, 20], không ổn định thứ tự.
```

**Đặc điểm:**

- Trong mẫu thuật toán này, mỗi lượt hoặc tăng `read` hoặc giảm `end`, nên có tối đa `n` lượt kiểm tra chính.
- Không cần duy trì thứ tự của những phần tử được giữ.
- Có thể thích hợp với danh sách active nội bộ nếu những phần tử bị đổi vị trí **không có tham chiếu ngoài dựa vào index**.
- Phần tử chuyển từ cuối có thể bị loại; thuật toán phải kiểm tra lại nó, không được tăng `read` ngay sau swap.

Trong ECS, dùng swap-and-remove thường đòi cập nhật `entityId → offset` của entity được chuyển. Nếu một system giữ index cũ và tiếp tục dùng nó sau compaction, system có thể đọc nhầm entity. Đây là **vấn đề nhất quán định danh**, không chỉ là độ đúng của phép lọc.

**Ổn định thứ tự là một phần contract:** danh sách giao dịch, sự kiện theo thứ tự thời gian hoặc dữ liệu cần khớp với index nguồn thường không thể dùng unstable compaction một cách tùy tiện.

## 6. Capacity, count, slice và lifetime của buffer

Một output dày đặc có hai lựa chọn quản lý bộ nhớ phổ biến:

| Chiến lược | Output nhìn thấy | Ưu điểm | Đánh đổi |
|---|---|---|---|
| **Buffer capacity n + count k** | `storage.subarray(0, k)` hoặc `{storage, count}` | Một pass ghi; có thể tái sử dụng buffer | Giữ toàn bộ capacity n dù k nhỏ |
| **Mảng có đúng k phần tử** | `new Float64Array(k)` hoặc bản copy `slice(0,k)` | Không giữ vùng dư lâu dài | Cần đếm trước hoặc sao chép thêm |
| **Array thường + push** | Array dài k | Dễ viết và dùng với object | Allocation và object layout phụ thuộc runtime |
| **Chunk buffer dùng lại** | Nhiều đoạn `[0, count)` | Bounded memory, thuận lợi streaming | Phải quản lý backpressure và lifetime của từng chunk |

### 6.1. `subarray` không sao chép dữ liệu

```ts
const buffer = Float64Array.from([4, 8, 12, 16, 20]);
const view = buffer.subarray(0, 3);
console.log(Array.from(view)); // [4, 8, 12]
buffer[0] = 99;
console.log(view[0]);          // 99: hai view chia sẻ vùng nhớ.
```

`subarray` tạo một **view** tới cùng vùng nhớ. Nó thuận lợi khi consumer xử lý ngay phần kết quả và producer chưa tái sử dụng buffer. Nhưng nếu producer ghi lại `buffer` trong batch sau, consumer đang giữ `view` sẽ thấy dữ liệu bị thay đổi. View có chiều dài nhỏ vẫn có thể giữ **toàn bộ ArrayBuffer phía dưới** trong bộ nhớ.

### 6.2. `slice` tạo bản sao có chiều dài cần thiết

```ts
const buffer2 = Float64Array.from([4, 8, 12, 16, 20]);
const ownedCopy = buffer2.slice(0, 3);
buffer2[0] = 99;
console.log(ownedCopy[0]); // 4: độc lập với buffer2.
```

Nếu muốn biến kết quả của `packByMask` thành một snapshot độc lập đúng `k` phần tử, có thể viết:

```ts
const exact = packed.storage.slice(0, packed.count);
console.log(exact.length); // 3
```

Chi phí là một lần cấp phát và sao chép thêm `k` phần tử. Với dữ liệu lớn hoặc tỷ lệ được giữ thấp, thay vì cấp buffer n rồi slice, có thể dùng **hai pass: đếm trước, cấp đúng k, sau đó ghi**. Phần prefix sum ở mục 10 giúp giải thích cách ấy.

### 6.3. Typed array không tự thu nhỏ

Không thể dùng `values.length = k` để cắt `Float64Array` cố định như Array thường. Nếu dùng typed array cho kết quả, hãy diễn đạt rõ **count** hoặc sử dụng một view/bản sao phù hợp. Khi truyền qua API, không được serialize toàn bộ buffer dư nếu chỉ `k` phần tử hợp lệ.

## 7. Nén nhiều cột SoA: giữ cùng một hàng logic

Trong **Structure of Arrays (SoA)**, một thực thể có thể được biểu diễn bằng các cột `id`, `x`, `y` và `active`. Nếu ta chỉ nén cột `x` mà quên nén `y` và ID tương ứng, hai cột sẽ **mất liên kết hàng**: `x[i]` và `y[i]` không còn thuộc cùng entity.

Vì vậy phải áp dụng **cùng một quyết định keep/drop** tới **mọi cột thuộc cùng một bản ghi**.

```text
Nguồn:
index    ids       x       y     active
  0      "A"      10     100       1
  1      "B"      20     200       0
  2      "C"      30     300       1
  3      "D"      40     400       0

Kết quả:
index    ids       x       y
  0      "A"      10     100
  1      "C"      30     300

sourceIndex: [0, 2]
oldToNew:    [0, -1, 1, -1]
```

`sourceIndex[newIndex]` cho biết hàng đích đến từ hàng nguồn nào. `oldToNew[oldIndex]` cho biết hàng nguồn được giữ đang ở đâu trong kết quả; `-1` nghĩa là bị loại.

### 7.1. Một implementation có kiểm tra hợp đồng và exact output

Đoạn sau dùng mask để ghi nhớ quyết định chọn, sau đó cấp buffer đúng số lượng được giữ. Với entity **active**, tọa độ không hữu hạn được coi là **lỗi dữ liệu**, không tự lặng lẽ bỏ entity đó.

```ts
type PositionColumns = Readonly<{
  ids: ReadonlyArray<string>;
  x: Float64Array;
  y: Float64Array;
  active: Uint8Array;
}>;

type PackedPositions = Readonly<{
  ids: ReadonlyArray<string>;
  x: Float64Array;
  y: Float64Array;
  sourceIndex: Uint32Array;
  oldToNew: Int32Array;
}>;

function packActivePositions(
  source: PositionColumns
): PackedPositions {
  const n = source.ids.length;
  if (source.x.length !== n ||
      source.y.length !== n ||
      source.active.length !== n) {
    throw new Error("Các cột SoA không cùng số hàng");
  }
  // oldToNew dùng Int32 và sourceIndex dùng Uint32.
  // Giới hạn n để mọi index và sentinel -1 được biểu diễn đúng.
  if (n > 0x7fff_ffff) {
    throw new Error("Số hàng vượt giới hạn index của ví dụ");
  }

  const selection = new Uint8Array(n);
  let count = 0;
  for (let i = 0; i < n; i++) {
    const active = source.active[i];
    if (active !== 0 && active !== 1) {
      throw new Error("Cột active chỉ được chứa 0 hoặc 1");
    }
    if (active === 1) {
      if (!Number.isFinite(source.x[i]) ||
          !Number.isFinite(source.y[i])) {
        throw new Error("Tọa độ active entity không hợp lệ");
      }
      selection[i] = 1;
      count++;
    }
  }

  const ids = new Array<string>(count);
  const x = new Float64Array(count);
  const y = new Float64Array(count);
  const sourceIndex = new Uint32Array(count);
  const oldToNew = new Int32Array(n);
  oldToNew.fill(-1);

  let write = 0;
  for (let read = 0; read < n; read++) {
    if (selection[read] === 0) continue;

    ids[write] = source.ids[read];
    x[write] = source.x[read];
    y[write] = source.y[read];
    sourceIndex[write] = read;
    oldToNew[read] = write;
    write++;
  }
  if (write !== count) {
    throw new Error("Selection đã thay đổi trong khi đóng gói");
  }
  return { ids, x, y, sourceIndex, oldToNew };
}
```

### 7.2. Ví dụ kiểm thử

```ts
const positions: PositionColumns = {
  ids: ["A", "B", "C", "D"],
  x: Float64Array.from([10, 20, 30, 40]),
  y: Float64Array.from([100, 200, 300, 400]),
  active: Uint8Array.from([1, 0, 1, 0]),
};

const activePositions = packActivePositions(positions);
console.log(activePositions.ids); // ["A", "C"]
console.log(Array.from(activePositions.x)); // [10, 30]
console.log(Array.from(activePositions.y)); // [100, 300]
console.log(Array.from(activePositions.sourceIndex)); // [0, 2]
console.log(Array.from(activePositions.oldToNew)); // [0, -1, 1, -1]
```

**Tính đúng đắn:** mọi bản ghi được giữ xuất hiện đúng một lần, các cột vẫn thẳng hàng và thứ tự tương đối được giữ nguyên. Việc xuất hai ánh xạ chỉ số là tùy nhu cầu; nếu consumer không cần truy ngược về nguồn thì **không nên cấp phát chúng** trên đường nóng.

**Giới hạn:** đoạn mã giả định dữ liệu nguồn ổn định trong suốt hai lượt quét. Nếu `active` hoặc các cột thay đổi đồng thời, selection có thể không tương ứng với dữ liệu được copy. Cần snapshot, khóa, phiên bản hoặc quyền sở hữu rõ. Ngoài ra, `ids` không được kiểm tra trùng trong ví dụ; nếu ID phải duy nhất, hãy xác thực bất biến này tại ranh giới nhận dữ liệu.

## 8. Phần tử bị loại và định danh: cẩn trọng khi dùng index

Trong nhiều bài toán, vị trí trong buffer chỉ là **chỉ số vật lý**, không phải danh tính lâu dài:

```text
Trước compaction:
  entity C → index 2

Sau stable compaction:
  entity C → index 1

Nếu một task cũ còn giữ index 2,
nó có thể đọc vùng khác hoặc vùng ngoài kết quả.
```

Các cách bảo vệ:

1. **Không xuất raw offset làm ID công khai.** API/queue nên dùng ID miền hoặc generational entity handle.
2. **Cập nhật chỉ mục phụ** nếu cần truy cập điểm theo ID: `entityId → newIndex`.
3. **Giữ `sourceIndex` hoặc `oldToNew`** khi phải ghép kết quả trở về nguồn hoặc ghi ra theo thứ tự cũ.
4. **Gắn phiên bản snapshot:** một offset chỉ có ý nghĩa trong đúng thế hệ/phiên bản buffer đã sinh ra nó.
5. **Không cho system giữ view lâu** nếu buffer có thể compact, swap hoặc giải phóng.

Trong ECS, entity handle có thể vẫn hợp lệ sau khi chuyển vị trí vật lý, nhưng component offset có thể thay đổi. **Compaction không tự động tăng generation của entity nếu entity vẫn còn sống**; thay vào đó phải cập nhật mapping của component. Khi một entity bị hủy, bộ quản lý entity phải xử lý vòng đời/generation theo hợp đồng của nó.

## 9. Một pass, hai pass và mặt trái của cấp phát

Có hai cách thông dụng để quyết định kích thước output:

### Một pass với output capacity n

```text
allocate n slots
read input once
write selected items into [0, k)
return count k
```

Ưu điểm là **một lượt quét chọn/ghi**, có thể tái sử dụng buffer. Nhược điểm là buffer được cấp theo **n**, không phải k; nếu k chỉ chiếm 1% n, phần lớn capacity không dùng.

### Hai pass để tạo output đúng k

```text
pass 1: xác định keep và đếm k
allocate k slots
pass 2: copy selected items vào đúng k slots
```

Ưu điểm là giảm bộ nhớ sống dài hạn của output, tránh một bản copy `slice` cuối. Nhược điểm là phải đọc/mã hóa quyết định ít nhất hai lần; có thể cần lưu mask để **không đánh giá lại predicate tốn kém hoặc có side effect**.

Trong `packActivePositions`, mảng `selection` giữ quyết định từ pass đầu. Vì thế pass thứ hai không đánh giá lại trạng thái active mà chỉ copy các hàng đã được chọn. Nhưng những giá trị `x/y` vẫn phải lấy từ **snapshot ổn định**; lưu mask không tự tạo transaction cho toàn bộ nguồn.

| Mẫu sử dụng | Cách thường đáng thử |
|---|---|
| Dữ liệu nhỏ, cần đơn giản | Một pass + Array push hoặc buffer đủ lớn |
| Batch n lớn, k rất nhỏ, output sống lâu | Đếm và cấp đúng k |
| Nhiều batch cùng kích thước tối đa | Reuse scratch buffer + count |
| Predicate rất đắt | Lưu mask/kết quả predicate một lần |
| Consumer cần xử lý ngay từng chunk | Compact trong buffer theo chunk và phát ra theo count |
| Chỉ nén để làm một phép giảm tổng | Có thể không cần tạo danh sách nén, dùng trực tiếp reduction |

**Không nén chỉ vì có thể nén.** Nếu consumer chỉ cần tổng số lượng hợp lệ, một vòng lặp lọc và cộng trực tiếp có thể bỏ được **toàn bộ output allocation**. Compaction đáng giá khi bước tiếp theo thật sự cần một tập phần tử dày đặc hoặc muốn tái sử dụng nhiều lần.

## 10. Mask và prefix sum: địa chỉ ghi của từng phần tử hợp lệ

Thuật toán hai chỉ số dùng một biến `write` tăng dần. Điều này rất đơn giản trên một luồng CPU, nhưng khó chia các phần tử cho nhiều worker mà không có thêm phối hợp: nếu worker A và B cùng tăng một biến `write`, họ phải đồng bộ quyền ghi.

Một cách tổng quát hóa là dùng **exclusive prefix sum** (*scan*) trên mask. Với mask:

```text
index:           0  1  2  3  4  5
mask:            1  0  1  0  1  0
exclusivePrefix: 0  1  1  2  2  3

Phần tử ở index i được giữ nếu mask[i] = 1.
Địa chỉ đích của nó = exclusivePrefix[i].
Tổng số phần tử được giữ = 3.

index 0 → output[0]
index 2 → output[1]
index 4 → output[2]
```

Định nghĩa:

\[
p_i = \sum_{j=0}^{i-1} m_j, \qquad
k = \sum_{j=0}^{n-1} m_j
\]

Với `m_i` bằng 0 hoặc 1, nếu `m_i = 1` thì ghi `output[p_i] = input[i]`. Vì mỗi phần tử được giữ có một số đếm các phần tử hợp lệ **đứng trước nó**, chỉ số đích của chúng tăng dần và **không trùng nhau**.

### 10.1. TypeScript: prefix + scatter

```ts
function compactByPrefix(
  input: Float64Array,
  mask: Uint8Array
): Float64Array {
  const n = input.length;
  if (mask.length !== n) {
    throw new Error("Mask không cùng độ dài input");
  }
  // Uint32Array chứa offset; khi n vượt giới hạn,
  // implementation phải dùng biểu diễn index khác.
  if (n > 0xffff_ffff) {
    throw new Error("Input quá lớn cho Uint32 offset");
  }

  const offset = new Uint32Array(n);
  let count = 0;
  for (let i = 0; i < n; i++) {
    const bit = mask[i];
    if (bit !== 0 && bit !== 1) {
      throw new Error("Mask không hợp lệ");
    }
    offset[i] = count; // Exclusive prefix.
    count += bit;
  }

  const output = new Float64Array(count);
  for (let i = 0; i < n; i++) {
    if (mask[i] === 1) {
      output[offset[i]] = input[i];
    }
  }
  return output;
}

const result = compactByPrefix(
  Float64Array.from([12, 8, 20, 4, 15, 9]),
  Uint8Array.from([1, 0, 1, 0, 1, 0])
);
console.log(Array.from(result)); // [12, 20, 15]
```

Trên **một luồng**, cách này có thể tốn thêm vùng `offset` và một lượt đọc/ghi so với hai chỉ số đơn giản. Giá trị của nó nằm ở chỗ **địa chỉ output của từng phần tử được tính tường minh**, thích hợp làm nền cho scan song song, xử lý trên GPU hoặc các biến thể SIMD khi nền tảng hỗ trợ.

### 10.2. Vì sao prefix sum giữ ổn định thứ tự?

Nếu `i < j` và cả hai đều được giữ, `p_j >= p_i + 1`. Do đó phần tử ở nguồn trước luôn có địa chỉ đích nhỏ hơn phần tử ở nguồn sau. Không cần sort lại output.

Ở phiên bản song song, cần bảo đảm mỗi worker nhìn thấy **mask nhất quán**, hoàn tất giai đoạn đếm/prefix trước khi ghi scatter, và các vùng output được chia không chồng lấn. Nếu một worker thay mask giữa hai giai đoạn, có thể xảy ra ghi sai hoặc bỏ sót.

## 11. Nén song song theo chunk và tổng tiền tố

Thay vì tính một prefix cho từng phần tử trên một luồng, ta có thể chia input thành nhiều **chunk**:

```text
Nguồn gồm 8 phần tử, chia 2 chunk:

Chunk 0: index 0..3, mask [1,0,1,1] → count 3
Chunk 1: index 4..7, mask [0,1,0,1] → count 2

Count theo chunk: [3, 2]
Exclusive prefix theo chunk: [0, 3]

Chunk 0 ghi vào output[0..3)
Chunk 1 ghi vào output[3..5)

Tổng output length = 5.
```

Quy trình khái quát:

1. Mỗi worker kiểm tra hoặc dùng mask đã kiểm chứng và **đếm số phần tử được giữ trong chunk của mình**.
2. Tính exclusive prefix của các `chunkCount` để xác định **offset bắt đầu** cho từng chunk.
3. Cấp output có kích thước bằng tổng các count.
4. Mỗi worker quét chunk của mình theo thứ tự và ghi liên tiếp từ offset đã cấp.
5. Chỉ công bố output sau khi mọi worker đã hoàn tất và kết quả được xác minh.

```mermaid
flowchart TD
    I["Input + mask ổn định"] --> C["Chia thành các chunk"]
    C --> N["Count hợp lệ trong từng chunk"]
    N --> P["Exclusive prefix của chunk counts"]
    P --> A["Cấp output đúng tổng count"]
    A --> S["Các worker scatter vào vùng không chồng lấn"]
    S --> V["Hoàn tất, kiểm tra và công bố kết quả"]
```

### Điều gì bảo đảm không đụng độ ghi?

Chunk thứ `c` có vùng output `[base_c, base_c + count_c)`. Từ prefix sum, các vùng này **liền nhau và không giao nhau**. Vì thế worker có thể ghi vào phần riêng mà không cần atomic counter cho từng phần tử, nếu:

- phân hoạch input thành các chunk không chồng lấn;
- `count_c` khớp đúng số phần tử được giữ ở pha scatter;
- output được cấp đủ và không bị worker khác tái sử dụng;
- có cơ chế đồng bộ/barrier trước khi consumer đọc kết quả.

Một cách đơn giản hơn là mỗi worker tạo một buffer riêng, rồi gộp các buffer theo thứ tự chunk. Cách ấy giảm tranh chấp nhưng có thể thêm copy và bộ nhớ tạm. Với batch nhỏ, overhead điều phối nhiều worker thường lớn hơn lợi ích song song.

**Parallel compaction không phải lúc nào cũng nhanh hơn.** Chi phí chia việc, scan, cấp phát, ghi đồng bộ và băng thông RAM có thể chi phối. Phải benchmark trên dữ liệu và phần cứng mục tiêu.

## 12. Batch streaming: buffer đầy thì phát, không giữ toàn bộ dữ liệu

Khi đầu vào là một luồng lớn hoặc vô hạn, ta không thể cấp trước output theo toàn bộ `n`. Một lựa chọn là dùng **buffer nhỏ có capacity cố định**, điền dần các phần tử hợp lệ và phát từng batch:

```text
Input stream → filter
                  |
                  v
            [packed buffer]
                  |
            count == capacity?
                /       \
              Có         Không
              |            |
       flush batch      đọc tiếp
              |
       chuẩn bị buffer
        cho batch sau
```

Trong quy trình này, cần định nghĩa **điều gì được phát khi kết thúc**: nếu buffer còn `count > 0`, phải flush phần cuối; nếu không sẽ mất dữ liệu.

### 12.1. Ví dụ generator theo chunk, không giữ toàn bộ kết quả

```ts
function* compactChunks(
  source: Iterable<number>,
  keep: (value: number) => boolean,
  capacity: number
): IterableIterator<Float64Array> {
  if (!Number.isSafeInteger(capacity) || capacity <= 0) {
    throw new Error("Capacity phải là số nguyên dương");
  }
  let buffer = new Float64Array(capacity);
  let count = 0;

  for (const value of source) {
    if (!keep(value)) continue;
    if (!Number.isFinite(value)) {
      throw new Error("Giá trị được giữ phải hữu hạn");
    }
    buffer[count] = value;
    count++;

    if (count === capacity) {
      // Slice để consumer có snapshot riêng.
      yield buffer.slice(0, count);
      count = 0;
    }
  }
  if (count > 0) {
    yield buffer.slice(0, count);
  }
}

const chunks = [...compactChunks(
  [1, -1, 2, 3, -2, 4, 5],
  (x) => x >= 0,
  2
)];
console.log(chunks.map((chunk) => Array.from(chunk)));
// [[1, 2], [3, 4], [5]]
```

Code sử dụng `slice` để bảo đảm mỗi batch được phát **không chia sẻ vùng nhớ với buffer sẽ bị ghi tiếp**. Có một lần copy cho mỗi chunk; đó là sự đánh đổi để hợp đồng ownership đơn giản. Nếu hệ thống dùng pool để tránh copy, phải bảo đảm consumer trả buffer đúng thời điểm, không đọc view sau khi producer tái sử dụng.

**Lưu ý:** ví dụ này chạy **đồng bộ** với `Iterable`. Với network, database cursor hoặc async stream, cần một API bất đồng bộ và cơ chế **backpressure**: producer không được tiếp tục cấp phát/đẩy vô hạn khi consumer chậm. Không tự giả định generator đồng bộ đã giải quyết I/O hoặc cancellation.

## 13. ECS: từ active mask đến danh sách thực thể cần xử lý

ECS thường chỉ cần xử lý những entity có một tập component và trạng thái phù hợp. Một hệ mô phỏng có thể có:

```text
Position / Velocity columns:
  entity 101   entity 102   entity 103   entity 104
     |            |            |            |
   active        inactive      active       active

Compaction:
  [101, 103, 104] + các cột Position/Velocity tương ứng

MovementSystem chỉ quét danh sách đã đóng gói.
```

Lợi ích tiềm năng:

- Kernel không phải kiểm tra `active` trên từng phần tử ở **mỗi lượt quét về sau**.
- Các component dùng cùng nhau có thể được sắp thành những đoạn liên tục để tăng locality.
- Có thể tái sử dụng tập active qua nhiều bước nếu trạng thái không đổi.
- Dễ chia các đoạn dày đặc cho nhiều worker, miễn lịch xử lý và quyền ghi rõ.

Nhưng **xây danh sách active cũng tốn thời gian và bộ nhớ**. Nếu chỉ chạy một vòng duy nhất và phần lớn entity đang active, quét thẳng với một nhánh có thể nhanh hơn việc tạo buffer nén. Nếu active set được dùng hàng trăm lần mà thay đổi ít, chi phí compaction có thể được khấu hao.

### Không nhầm nén view với hủy entity

Khi tạo danh sách `active` tạm thời, những entity không được chọn **không bị hủy khỏi ECS**. Chúng chỉ không xuất hiện trong **view của tác vụ**. Entity handle, generation và component gốc của chúng vẫn tồn tại.

Nếu compaction thay đổi **kho lưu trữ gốc** của ECS, phải bảo trì sparse index, ánh xạ slot→dense index, archetype/chunk và quyền đọc/ghi. Nếu chỉ tạo một buffer đầu ra riêng, việc cập nhật này có thể không cần, nhưng consumer không được nhầm buffer kết quả với toàn bộ ECS.

### Structural changes có thể cần dời sang cuối pha

Nếu một system đang duyệt một buffer đã compact, rồi một system khác xóa hoặc di chuyển component trong cùng pha, offset có thể hết hiệu lực. Một chiến lược phổ biến là **defer structural changes** tới điểm đồng bộ, xử lý theo batch và xây lại view khi cần. Cách này phải phù hợp với quy tắc thứ tự và tính nhất quán của frame.

## 14. SIMD, branch prediction và mật độ phần tử được giữ

Hai yếu tố cần suy nghĩ là **mẫu bit keep/drop** và **chi phí copy**:

- Nếu gần như tất cả phần tử được giữ, nhánh `if (keep)` thường dễ dự đoán; compaction có thể gần tương đương một bản copy tuần tự.
- Nếu gần như tất cả bị loại, rất ít phần tử được ghi nhưng vẫn phải đọc/kiểm tra điều kiện của `n` phần tử.
- Nếu keep/drop xen kẽ khó đoán, branch prediction có thể kém hiệu quả hơn; đây là giả thuyết cần đo.
- Với một số kiến trúc, bộ lệnh vector có thể hỗ trợ so sánh nhiều lane, tạo mask và **compress-store** hoặc dùng scan/gather/scatter. Không phải runtime nào cũng sinh những lệnh này từ mã TypeScript.
- Nếu phần tử lớn hoặc nhiều cột, chi phí đọc/ghi buffer và băng thông bộ nhớ có thể áp đảo chi phí predicate.

**Phân biệt hai tối ưu:**

1. **Vector hóa predicate**: đánh giá điều kiện cho nhiều phần tử bằng các phép toán vector.
2. **Vector hóa compaction**: đưa những lane được giữ vào các vị trí liên tiếp, vốn khó hơn một phép map độc lập vì số lượng output thay đổi.

Không phải mọi thuật toán có mask đều tự nhiên biến thành SIMD. Một giải pháp trên GPU có thể dùng prefix-sum song song; một kernel CPU có thể dùng write-pointer scalar; một thư viện tối ưu có thể chọn các biến thể khác theo kích thước, mật độ và ISA. **Hãy đo** thay vì khẳng định một phương án nhanh nhất ở mọi môi trường.

## 15. Compaction so với fusion: có cần tạo output trung gian?

Giả sử bước tiếp theo tính tổng giá trị từ các phần tử hợp lệ. Ta có hai cách:

**A. Nén rồi tính:**

```text
input → compact → packed output → sum
```

**B. Hợp nhất lọc với tính:**

```text
input → if kept then accumulate sum
```

Nếu chỉ cần một tổng và không dùng lại output, cách B có thể tránh buffer trung gian:

```ts
function sumMasked(
  input: Float64Array,
  mask: Uint8Array
): number {
  if (input.length !== mask.length) {
    throw new Error("Data và mask không cùng độ dài");
  }
  let total = 0;
  for (let i = 0; i < input.length; i++) {
    if (mask[i] !== 0 && mask[i] !== 1) {
      throw new Error("Mask không hợp lệ");
    }
    if (mask[i] === 1) {
      total += input[i];
    }
  }
  return total;
}
```

Với tổng số thực, phép cộng có thể khác ở vài bit nếu ta thay đổi thứ tự reduction để song song hóa; cần tiêu chí số học rõ. Nếu dữ liệu có NaN/Infinity, phải áp dụng chính sách validation tương ứng.

**Khi nào output nén vẫn có ích?** Khi có nhiều bước xử lý sau đó dùng lại cùng tập đã lọc; khi cần xuất danh sách; khi kernel downstream được thiết kế nhận các buffer liên tục; hoặc khi số phần tử được giữ nhỏ so với n, giảm tổng công việc các lượt sau.

Một quy tắc thực hành: **đừng nén chỉ để ngay lập tức duyệt một lần rồi bỏ** nếu có thể gộp điều kiện và phép tính mà không thay đổi hợp đồng.

## 16. Mô hình chi phí và cách quyết định có nên compact

Giả sử:

- `n`: số phần tử nguồn;
- `k`: số phần tử được giữ;
- `T_select(n)`: chi phí đánh giá điều kiện và tạo packed output;
- `T_full(n)`: thời gian của một pass downstream quét n phần tử;
- `T_packed(k)`: thời gian của một pass downstream quét k phần tử;
- `R`: số lần downstream tái sử dụng tập được chọn.

Một mô hình so sánh khái quát:

\[
T_{\mathrm{without}} \approx R \cdot T_{\mathrm{full}}(n)
\]

\[
T_{\mathrm{with}} \approx T_{\mathrm{select}}(n)
  + R \cdot T_{\mathrm{packed}}(k)
  + T_{\mathrm{sync}}
\]

`T_sync` đại diện cho công việc đồng bộ, ánh xạ index, copy hoặc làm mới view khi dữ liệu nguồn thay đổi. Mô hình chỉ hữu ích nếu **hai đường thực hiện cùng một nhiệm vụ và cho kết quả tương đương**. Một đường quét n phần tử nhưng bỏ qua inactive, đường kia quét k phần tử đã compact; cần tính cả chi phí kiểm tra active trên đường đầu, và không được bỏ qua chi phí tạo buffer trên đường sau.

### Ví dụ số học để hình dung ngưỡng hòa vốn

Giả sử một workload có số đo **giả định**:

| Hoạt động | Chi phí giả định |
|---|---:|
| Lọc và compact n phần tử | 4 ms |
| Một pass trên toàn bộ n phần tử | 2 ms |
| Một pass trên k phần tử packed | 0,4 ms |
| Đồng bộ/chuyển kết quả | 0,5 ms mỗi lần xây view |

Với một pass, dùng compaction tốn `4 + 0,4 + 0,5 = 4,9 ms`, còn quét trực tiếp tốn `2 ms`. Với mười pass dùng lại **cùng một view ổn định**, compaction tốn `4 + 10 × 0,4 + 0,5 = 8,5 ms`, còn quét trực tiếp tốn `20 ms`.

Các con số **chỉ minh họa cách suy luận**, không phải benchmark thật. Khi active set đổi sau mỗi pass, view phải được làm mới và phép tính thay đổi. Khi n nhỏ hoặc k gần n, chi phí compact có thể không đáng. **Dữ liệu càng thay đổi thường xuyên, việc tái sử dụng view càng khó khấu hao.**

### Tính byte trước khi tối ưu

Giả sử `n = 1.000.000`, hai cột `x` và `y` là `Float64Array`, cờ `active` là `Uint8Array`:

- Cột `x/y` gốc: `2 × 8 × n = 16.000.000 byte` (~15,26 MiB).
- Mask/active gốc: `1 × n = 1.000.000 byte` (~0,95 MiB).
- Nếu giữ `k = 250.000`, output `x/y` có `4.000.000 byte` (~3,81 MiB).
- `sourceIndex` kiểu `Uint32Array` cho k phần tử: `1.000.000 byte`.
- `oldToNew` kiểu `Int32Array` cho n phần tử: `4.000.000 byte`.
- Mask lựa chọn riêng cho n phần tử: `1.000.000 byte` nếu cần lưu.

Đây là **dung lượng dữ liệu số thô**, chưa tính ID, metadata, alignment, GC, buffer phụ hoặc copy do serializer. Nếu downstream không cần ánh xạ chỉ số, bỏ `sourceIndex` và `oldToNew` tiết kiệm đáng kể bộ nhớ.

## 17. Benchmark đúng: mật độ, phân bố và toàn bộ vòng đời

Một phép thử chỉ đo `packByMask` trên mảng vài trăm phần tử không phản ánh đầy đủ hoạt động trên một triệu phần tử. Các trục cần thử:

| Trục | Trường hợp | Ý nghĩa |
|---|---|---|
| **Mật độ giữ** | 1%, 10%, 50%, 90%, 100% | Số lần ghi và kích thước output |
| **Mẫu phân bố** | Các block liên tiếp, xen kẽ, giả ngẫu nhiên | Nhánh và cache/prefetch khác nhau |
| **Kích thước n** | Nhỏ, vừa, lớn hơn cache | Overhead cấp phát so với băng thông |
| **Số lần tái sử dụng R** | 1, 10, 100 | Compaction có được khấu hao không? |
| **Representation** | Array, TypedArray, AoS, SoA/chunk | Phân biệt layout với thuật toán |
| **Allocation** | Cấp mới, reuse, 1-pass + slice, 2-pass exact | Peak RAM, allocation và GC |
| **Tính ổn định** | Stable/unstable | Chỉ so sánh khi nghiệp vụ cho phép |
| **Thời gian** | p50, p95/p99, throughput | Độ trễ đuôi có thể quan trọng |
| **End-to-end** | Select + kernel downstream + export | Xác định lợi ích thật của sản phẩm |

### 17.1. Khung benchmark TypeScript minh họa

Đoạn sau dùng hai hàm ở mục 3 và mục 10. Với mỗi phép thử, hai phiên bản phải cho **cùng output**. Kết quả không được đo hoặc khẳng định sẵn trong tài liệu.

```ts
import { performance } from "node:perf_hooks";

function makeMask(n: number, keepRate: number): Uint8Array {
  if (!Number.isSafeInteger(n) || n < 0 ||
      keepRate < 0 || keepRate > 1 ||
      !Number.isFinite(keepRate)) {
    throw new Error("Tham số benchmark không hợp lệ");
  }
  const mask = new Uint8Array(n);
  // PRNG xorshift32 có seed cố định để tái lập phân bố.
  // Không dùng cho bảo mật.
  let seed = 0x12345678;
  for (let i = 0; i < n; i++) {
    seed ^= seed << 13;
    seed ^= seed >>> 17;
    seed ^= seed << 5;
    const sample = (seed >>> 0) / 0x1_0000_0000;
    mask[i] = sample < keepRate ? 1 : 0;
  }
  return mask;
}

function median(values: ReadonlyArray<number>): number {
  if (values.length === 0) throw new Error("Không có số đo");
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 1
    ? sorted[mid]
    : (sorted[mid - 1] + sorted[mid]) / 2;
}

function benchmarkCompaction(n: number, rate: number) {
  const input = new Float64Array(n);
  for (let i = 0; i < n; i++) input[i] = i % 1_003;
  const mask = makeMask(n, rate);

  const methodA = () => {
    const result = packByMask(input, mask);
    return result.storage.slice(0, result.count);
  };
  const methodB = () => compactByPrefix(input, mask);

  const baseline = methodA();
  const alternative = methodB();
  if (baseline.length !== alternative.length) {
    throw new Error("Khác số phần tử hợp lệ");
  }
  for (let i = 0; i < baseline.length; i++) {
    if (!Object.is(baseline[i], alternative[i])) {
      throw new Error("Output không tương đương");
    }
  }

  let checksum = 0;
  function measure(operation: () => Float64Array): number {
    const start = performance.now();
    const result = operation();
    checksum += result.length;
    if (result.length > 0) checksum += result[result.length - 1];
    return performance.now() - start;
  }

  for (let i = 0; i < 10; i++) {
    measure(methodA);
    measure(methodB);
  }

  const timesA: number[] = [];
  const timesB: number[] = [];
  for (let i = 0; i < 24; i++) {
    if (i % 2 === 0) {
      timesA.push(measure(methodA));
      timesB.push(measure(methodB));
    } else {
      timesB.push(measure(methodB));
      timesA.push(measure(methodA));
    }
  }
  return {
    n,
    rate,
    kept: baseline.length,
    onePassThenCopyMs: median(timesA),
    prefixThenScatterMs: median(timesB),
    checksum,
  };
}

console.log(benchmarkCompaction(100_000, 0.1));
console.log(benchmarkCompaction(100_000, 0.5));
console.log(benchmarkCompaction(100_000, 0.9));
```

**Giải thích phạm vi đo:** `methodA` cấp buffer `n` rồi copy `k` bằng `slice` để cả hai cách cùng trả output có độ dài chính xác; `methodB` cấp output `k` nhưng dùng thêm mảng offset và hai pass. Phép thử đo **cả các chi phí ấy**. Nó **không** trả lời riêng câu hỏi “write-pointer có nhanh hơn prefix-sum thuần hay không”; muốn cô lập thuật toán, cần đo các thành phần trên cùng mô hình bộ nhớ và cùng hợp đồng output.

Để kết luận có căn cứ, phải chạy nhiều lần độc lập, warm-up phù hợp với runtime, xem biến thiên, GC/peak memory và so sánh cả end-to-end. Trong Node.js, JIT có thể thay đổi code path; `performance.now()` và một lần đo ngắn không đủ cho kết luận vững chắc.

### 17.2. Ba lỗi đo phổ biến

1. **So sánh khác nhiệm vụ:** một cách giữ thứ tự, cách kia đổi thứ tự; một cách xuất ID, cách kia chỉ xuất số.
2. **Không tính chi phí xây view:** đo downstream quét k phần tử nhưng bỏ toàn bộ thời gian compact n phần tử dù view được tạo mỗi lần.
3. **Không tính lifetime:** buffer `subarray` được tái sử dụng quá sớm, gây dữ liệu sai nhưng phép đo báo tốc độ rất cao.

Hiệu năng chỉ có ý nghĩa khi đầu ra đúng và quyền sở hữu dữ liệu được bảo toàn.

## 18. Kiểm thử bất biến cho stream compaction

Các ca kiểm thử nên bao gồm:

| Nhóm | Dữ liệu thử | Điều cần bảo đảm |
|---|---|---|
| Rỗng | `n = 0` | Output có count 0, không truy cập ngoài |
| Giữ hết | Mọi mask bằng 1 | `k = n`, đúng thứ tự và giá trị |
| Loại hết | Mọi mask bằng 0 | `k = 0`, không có phần tử giả |
| Một phần tử | Mask 0 và mask 1 | Không lệch chỉ số |
| Xen kẽ | `1,0,1,0...` | Dữ liệu được giữ liên tiếp, ổn định |
| Nhóm dài | `0,0,0,1,1...` | Đếm và ghi chính xác |
| Mask sai | Giá trị 2, 255, sai độ dài | Từ chối ở ranh giới |
| Nhiều cột | SoA x/y/ID | Các hàng không bị lệch |
| Input bất biến | Source typed array | Không bị thay đổi khi compact out-of-place |
| In-place | Giữ thứ tự nguồn | Mảng thu nhỏ đúng, không bỏ sót |
| Unstable | Không yêu cầu thứ tự | Đúng tập phần tử và số lượng |
| Offset | `sourceIndex`, `oldToNew` | Hai mapping nhất quán |
| Streaming | Đủ chunk và chunk cuối chưa đầy | Không mất hoặc lặp phần tử |
| Đa luồng | Chunk counts/prefix | Vùng ghi không chồng lấn, barrier đúng |

### 18.1. Kiểm thử property đơn giản

Với một mảng số và mask bất kỳ chỉ chứa 0/1, kết quả phải bằng filter tham chiếu:

```ts
function assertSameValues(
  actual: ArrayLike<number>,
  expected: ReadonlyArray<number>
): void {
  if (actual.length !== expected.length) {
    throw new Error("Độ dài không khớp");
  }
  for (let i = 0; i < expected.length; i++) {
    if (!Object.is(actual[i], expected[i])) {
      throw new Error("Giá trị hoặc thứ tự không khớp");
    }
  }
}

for (let n = 0; n < 200; n++) {
  const input = new Float64Array(n);
  const mask = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    input[i] = (i * 37) % 109;
    mask[i] = (i * 19 + n) % 3 === 0 ? 1 : 0;
  }
  const reference = Array.from(input)
    .filter((_, i) => mask[i] === 1);

  const onePass = packByMask(input, mask);
  assertSameValues(
    onePass.storage.subarray(0, onePass.count),
    reference
  );

  assertSameValues(compactByPrefix(input, mask), reference);

  const inPlace = Array.from(input);
  compactInPlace(inPlace, (_, i) => mask[i] === 1);
  assertSameValues(inPlace, reference);
}
```

Đoạn kiểm thử bao gồm mảng rỗng và nhiều kích thước, nhưng mới dùng một kiểu phân bố mặt nạ. Với property-based testing thực tế, hãy sinh nhiều seed, mật độ, phân bố và dữ liệu biên, đồng thời lưu seed khi phát hiện lỗi để tái lập. Kiểm thử đơn vị không thay thế đo tích hợp hoặc kiểm thử đồng thời.

## 19. Những nhầm lẫn thường gặp

**“Compaction nghĩa là dữ liệu chắc chắn nhỏ hơn trong RAM.”** Không. Nếu trả `subarray` trên buffer capacity n, nó vẫn có thể giữ toàn bộ vùng nhớ n; nếu tạo mask, offset và map chỉ số, tổng bộ nhớ tạm có thể tăng.

**“Nén chỉ là gọi `filter`.”** `filter` có thể đáp ứng chức năng nhưng không tự bảo đảm layout, ownership và cách quản lý buffer giống typed array/SoA mà kernel cần.

**“Cứ nén tại chỗ là không có rủi ro.”** Không. Mutation có thể làm hỏng snapshot đang được consumer khác dùng, hoặc predicate phụ thuộc các phần tử đã bị ghi đè.

**“Đổi thứ tự phần tử được giữ không quan trọng.”** Sai nếu dữ liệu gắn với thứ tự thời gian, ID, vị trí nguồn hoặc quan hệ giữa các cột.

**“Chỉ cần compact một cột SoA.”** Sai nếu các cột khác vẫn cần cùng hàng logic. Phải áp dụng cùng selection và quản lý ánh xạ.

**“Có `count` thì có thể đọc tất cả capacity.”** Không. Chỉ `[0, count)` thuộc kết quả; phần còn lại là vùng dư hoặc dữ liệu cũ.

**“`subarray` cho phép consumer giữ dữ liệu vĩnh viễn.”** Không nếu producer tái sử dụng cùng underlying buffer. Cần clone, chuyển ownership hoặc giao thức lifetime.

**“Prefix sum luôn nhanh hơn write-pointer.”** Không. Prefix sum thêm bộ nhớ và công việc ở trường hợp đơn luồng; lợi ích phụ thuộc parallelism, GPU/CPU và workload.

**“SIMD tự động nén mọi mask.”** Không. Compaction gồm chọn lane và sắp xếp output liên tiếp; compiler/runtime/ISA quyết định tối ưu thực sự.

**“Entity không xuất hiện trong active view nghĩa là entity đã bị xóa.”** Không. Đó có thể chỉ là một projection tạm thời của ECS.

**“Benchmark chỉ cần đo thời gian kernel sau khi compact.”** Không. Phải tính chi phí tạo view, chuyển dữ liệu, mapping ID, cấp phát và đồng bộ nếu thuộc đường tác vụ thật.

**“Bỏ bản ghi sai hợp đồng là cách xử lý dữ liệu lỗi hợp lý mặc định.”** Không. Cần chính sách báo lỗi, cách ly hoặc audit phù hợp, tránh làm mất dữ liệu âm thầm.

## 20. Bài tập và tình huống áp dụng

### Tình huống A — Lọc cảm biến nhưng phải bảo toàn thứ tự

Một batch chứa mẫu theo thứ tự thời gian. Hệ thống chỉ giữ mẫu có `quality = "good"` để xuất báo cáo, nhưng downstream dựa vào thứ tự thời gian. Chọn stable hay unstable?

> **Gợi ý:** Stable compaction. Nếu cần loại mẫu malformed, hãy quy định luồng rejected riêng; không nhầm lọc theo quality với bỏ im lặng mọi dữ liệu lỗi.

### Tình huống B — Cấp phát n dù k chỉ bằng 1% n

Một batch có một triệu phần tử nhưng trung bình giữ 10.000. `packByMask` cấp buffer có capacity một triệu, sau đó consumer giữ view của 10.000 phần tử nhiều phút. Cần điều chỉnh gì?

> **Gợi ý:** `subarray` vẫn giữ underlying buffer lớn. Cân nhắc đếm trước, cấp đúng k, hoặc tạo bản copy `slice(0,k)` rồi không giữ buffer n. Đo thêm chi phí pass/copy và peak memory.

### Tình huống C — Xử lý vị trí và vận tốc trong ECS

ECS lưu `x/y/vx/vy/active` theo từng cột. Người viết compact chỉ `x` và `y` nhưng kernel chuyển động vẫn lấy `vx/vy` theo index cũ.

> **Gợi ý:** Các cột đã mất quan hệ hàng. Áp dụng cùng mask cho mọi cột kernel cần, hoặc dùng ánh xạ `sourceIndex` để lấy vận tốc đúng entity. Kiểm tra ID và mapping sau mọi thay đổi cấu trúc.

### Tình huống D — Lọc trên GPU bằng nhiều worker

Một triệu phần tử được chia thành các chunk chạy song song. Nếu worker nào cũng dùng một atomic counter để lấy ô output, có thể xảy ra điều gì và prefix sum giúp ra sao?

> **Gợi ý:** Atomic counter có thể gây contention và thứ tự output có thể phụ thuộc lịch chạy. Đếm theo chunk rồi prefix sum để phân vùng output không chồng lấn, sau đó mỗi worker ghi vào vùng của mình; nếu ổn định thứ tự là yêu cầu, giữ thứ tự trong từng chunk và thứ tự chunk.

### Tình huống E — Predicate phụ thuộc hàng trước

Muốn giữ `values[i]` nếu lớn hơn `values[i-1]` trong **mảng nguồn ban đầu**. Có thể gọi `compactInPlace(values, (x,i) => x > values[i-1])` không?

> **Gợi ý:** Không an toàn vì `values[i-1]` có thể đã bị ghi đè trong quá trình nén. Dùng snapshot nguồn, lưu giá trị trước từ bản gốc hoặc tính mask trước khi ghi.

### Tình huống F — Nhiều lượt xử lý trên cùng tập active

Một hệ mô phỏng chạy 200 kernel trên một tập active ổn định nhưng chỉ 15% entity active. Có nên xây active buffer một lần để dùng lại?

> **Gợi ý:** Đây là ứng viên tốt. So sánh chi phí compact + các kernel trên k phần tử với chi phí mỗi kernel quét n phần tử; cộng thêm việc cập nhật view khi active thay đổi, memory và mapping.

### Tình huống G — Luồng đầu vào có consumer chậm

Producer đọc sự kiện nhanh và liên tục xuất các chunk đã compact, nhưng consumer phía sau xử lý chậm. RAM bắt đầu tăng không giới hạn.

> **Gợi ý:** Thiết kế bounded queue và backpressure/cancellation, không tiếp tục giữ vô hạn batch chờ. Làm rõ producer có được tái sử dụng buffer hay không; nếu có phải có giao thức trả quyền sở hữu.

### Tình huống H — Nén chỉ để đếm

Một dashboard chỉ cần số sản phẩm còn hàng. Code tạo mảng sản phẩm hợp lệ rồi đọc `length` của mảng đó.

> **Gợi ý:** Nếu không consumer nào dùng danh sách đã nén, có thể chỉ cần đếm trong một pass, tránh cấp phát và copy. Cần giữ cùng điều kiện và phân quyền như truy vấn gốc.

## 21. Quy trình triển khai stream compaction an toàn

1. **Xác định mục đích:** downstream cần danh sách packed hay chỉ cần tổng/đếm?
2. **Viết predicate/hợp đồng:** phân biệt bản ghi không được chọn và dữ liệu sai cấu trúc cần báo lỗi.
3. **Chọn tính ổn định:** thứ tự tương đối có phải một phần contract không?
4. **Chọn ownership:** nén tại chỗ được phép sửa nguồn, hay cần output độc lập?
5. **Chọn layout:** Array, TypedArray, AoS, SoA, ECS chunk; những cột nào phải giữ cùng hàng?
6. **Chọn chiến lược bộ nhớ:** buffer n + count, exact k, pool/chunk, hoặc streaming.
7. **Xác định index mapping:** nếu vị trí thay đổi, consumer có cần `sourceIndex`, `oldToNew` hoặc ID ổn định?
8. **Viết phiên bản đơn giản:** write-pointer stable là baseline dễ kiểm thử.
9. **Chứng minh invariant:** mọi phần tử giữ xuất hiện đúng một lần; output trong `[0,k)`, không ghi ngoài.
10. **Kiểm tra đầu vào và điều kiện biên:** n = 0, mask sai, all keep, all reject, data malformed.
11. **Thử hai pass/prefix/parallel nếu có lý do:** chỉ thêm độ phức tạp khi workload cho thấy lợi ích.
12. **Định nghĩa snapshot và đồng bộ:** không đổi mask hay component nguồn giữa pha count/scatter.
13. **Đo end-to-end:** tính cả lọc, copy, buffer, mapping, GC, downstream và lifetime.
14. **Giữ lựa chọn đơn giản nhất đáp ứng SLO:** đừng biến một bài toán lọc vài trăm phần tử thành hệ prefix scan phức tạp nếu không cần.

## Kết luận

**Nén các phần tử hợp lệ vào vùng kết quả liên tiếp** là phép biến đổi từ một tập có những vị trí không được chọn sang **một đoạn kết quả dày đặc có độ dài chính xác**. Thuật toán hai chỉ số cung cấp baseline stable, dễ hiểu và dễ kiểm chứng. Compaction tại chỗ tiết kiệm buffer nhưng đòi quyền sửa rõ; unstable compaction có thể đổi thứ tự và yêu cầu cập nhật index; mask với prefix sum tạo địa chỉ ghi tường minh, thuận lợi cho chia chunk và xử lý song song.

Trong DOP, hãy làm rõ **quy tắc chọn, lỗi dữ liệu, hợp đồng output, count/capacity, ID và ownership**. Trong DOD, hãy cân nhắc **SoA, ECS, tính cục bộ, batching, SIMD và chi phí chuyển bộ nhớ**. Tập dữ liệu packed thường giúp giảm công việc của các bước sau, nhất là khi phần tử được giữ ít và view được dùng nhiều lần. Nhưng **compaction có chi phí riêng**: chỉ nên áp dụng khi lợi ích trên toàn bộ đường xử lý lớn hơn chi phí lọc, di chuyển, cấp phát và duy trì tính nhất quán.
