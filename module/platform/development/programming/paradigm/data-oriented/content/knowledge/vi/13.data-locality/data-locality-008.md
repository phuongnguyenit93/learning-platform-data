# Đánh đổi giữa thêm lượt quét và giảm lượng dữ liệu mỗi lượt

## Mục tiêu bài học

Trong chương **Tính cục bộ** của **Data Oriented Programming**, một trực giác dễ gây nhầm lẫn là: “Duyệt mảng một lượt luôn nhanh hơn duyệt hai lượt”. Điều này đúng trong một số tình huống nhưng không phải quy tắc chung. Nếu một lượt quét phải xử lý rất nhiều bản ghi không liên quan, hoặc cùng dữ liệu được duyệt đi duyệt lại nhiều lần, **thêm một lượt chuẩn bị để tạo vùng dữ liệu nhỏ và liên tiếp** có thể giúp tổng công việc giảm đi.

Ngược lại, thêm lượt quét cũng có thể làm hệ thống chậm hơn do phải đọc nguồn lần nữa, cấp phát bộ đệm, sao chép giá trị, giữ thêm bộ nhớ và đồng bộ dữ liệu dẫn xuất. Bài học này tập trung vào chính sự **đánh đổi giữa số lượt đi qua dữ liệu và lượng dữ liệu/chi phí của mỗi lượt**.

Sau bài học, bạn có thể:

1. Phân biệt **số lượt quét** với **lượng byte, số bản ghi, số phép tính và số truy cập gián tiếp** mà mỗi lượt cần.
2. Viết một xử lý trực tiếp trên bản ghi và một phương án **lọc rồi compact dữ liệu** để phục vụ nhiều phép quét tiếp theo.
3. Xây dựng mô hình chi phí với số phần tử `N`, tỷ lệ lựa chọn `p` và số lượt truy vấn `K`; xác định khi nào chi phí chuẩn bị có cơ hội được hoàn vốn.
4. Liên hệ quyết định này với **cache line, working set, spatial locality, AoS/SoA, batch processing và SIMD**.
5. Bảo vệ tính đúng khi cấu trúc dữ liệu được chiếu thành các cột, chỉ số hoặc batch; kiểm soát snapshot và quyền sở hữu bộ đệm.
6. Thiết kế phép đo công bằng, tính cả bước lọc/chuẩn bị và điều kiện dữ liệu đầu vào thay đổi.

> **Quy ước:** các ví dụ dùng TypeScript/JavaScript và một chỉ số đo lường vô thứ nguyên. Những số đếm lượt truy cập là **ước lượng ở cấp thuật toán**, không phải số cache miss hay byte DRAM đo từ phần cứng. Cache line, hành vi JIT và mức tăng tốc phụ thuộc runtime, CPU và workload thực tế.

## 1. “Một lượt quét” có thể làm bao nhiêu việc?

Xét hai thuật toán đều đọc một tập gồm một triệu bản ghi:

- **A:** trong một lượt, kiểm tra trạng thái từng bản ghi, tìm dữ liệu liên quan, đọc giá trị, tính nhiều chỉ số và xuất kết quả.
- **B:** trong lượt đầu, chỉ kiểm tra trạng thái và chọn bản ghi cần; ở các lượt tiếp theo, chỉ xử lý những giá trị đã chọn trong một vùng số liên tiếp.

Nếu chỉ đếm số vòng `for` thì A “ít vòng lặp hơn”. Nhưng tổng thời gian còn chịu ảnh hưởng bởi nhiều yếu tố:

| Đại lượng | Nó biểu thị điều gì? |
| --- | --- |
| Số lượt quét nguồn | Bao nhiêu lần phải xét lại từng bản ghi của tập ban đầu? |
| Số phần tử mỗi lượt | Một triệu phần tử hay chỉ một trăm nghìn phần tử đã chọn? |
| Lượng dữ liệu mỗi phần tử | Chỉ một số 8 byte hay nhiều trường, chuỗi và tham chiếu? |
| Truy cập tuần tự/gián tiếp | Đọc các cột liên tiếp hay theo chuỗi object/index rời rạc? |
| Số phép tính | Bỏ qua bản ghi không cần thiết hay tính toán rồi mới quyết định bỏ? |
| Cấp phát và sao chép | Có phải tạo bộ đệm mới, chuyển kiểu hoặc lưu kết quả trung gian? |
| Mức tái sử dụng | Tập đã chuẩn bị dùng một lần hay được quét hàng trăm lần? |
| Độ mới dữ liệu | Tập đã chọn còn đúng sau khi nguồn cập nhật không? |

Một thuật toán có thể làm **nhiều lượt quét hơn nhưng ít tổng công việc hơn**. Tuy vậy, điều kiện để thắng phải được chứng minh bằng phép đo; không có bảo đảm rằng thêm lượt nào cũng giúp tối ưu cache.

### Minh họa luồng dữ liệu

~~~mermaid
flowchart TD
    A["N bản ghi nguồn"] --> B["Cách A: mỗi query quét N bản ghi"]
    A --> C["Cách B: quét để chọn những bản ghi hợp lệ"]
    C --> D["Compact m giá trị cần dùng"]
    D --> E["K query quét m giá trị"]
    B --> F["Kết quả"]
    E --> F
~~~

Ở đây, `m` là số phần tử được giữ sau lọc, `m ≤ N`. Nếu `m` nhỏ hơn rất nhiều so với `N`, mỗi lượt làm việc trên tập compact có thể chạm ít dữ liệu hơn. Nhưng cách B còn mang **chi phí xây tập compact**, phải tính vào tổng.

## 2. Lý do phần cứng có thể quan tâm đến việc tách lượt

CPU thường lấy và lưu dữ liệu qua hệ thống cache, không nhất thiết truy cập DRAM cho từng phần tử. Trên nhiều CPU, một cache line có kích thước 64 byte, nhưng kích thước thực tùy kiến trúc. Các phần tử liên tiếp có thể cùng nằm trong một line, tạo điều kiện tận dụng **tính cục bộ không gian** (*spatial locality*). Dùng lại dữ liệu đã ở gần CPU trong một khoảng thời gian tạo **tính cục bộ thời gian** (*temporal locality*).

Với một `Float64Array`, mỗi phần tử số chiếm 8 byte. Theo giả định line 64 byte và căn chỉnh thuận lợi, một line có thể chứa tám phần tử liên tiếp:

~~~text
line 64 B (minh họa)
┌─────────────────────────────────────────┐
│ v0 │ v1 │ v2 │ v3 │ v4 │ v5 │ v6 │ v7 │
└─────────────────────────────────────────┘
  8 B cho mỗi giá trị Float64
~~~

Nếu một phép quét chỉ cần các phần tử hợp lệ, việc chuyển chúng thành một `Float64Array` compact có thể cho phép đọc tuần tự một vùng nhỏ thay vì liên tục kiểm tra bản ghi ban đầu rồi lấy giá trị tương ứng.

Tuy nhiên:

- **Đọc một object không đồng nghĩa bắt buộc nạp mọi trường của object.** JavaScript engine có cách bố trí và tối ưu riêng; không thể khẳng định chắc chắn mỗi field không dùng đều bị kéo vào cache.
- **Một vòng lọc cũng phải đọc dữ liệu.** Nó có thể tạo cache miss, cấp phát bộ nhớ và làm tăng tổng lưu lượng.
- **Một tập compact nhỏ chỉ đem lại lợi ích khi được sử dụng hữu ích.** Nếu phải compact rồi quét một lần, thường cần kiểm chứng kỹ chi phí chuẩn bị.
- **Độ phức tạp `O(N)` không đủ mô tả tốc độ.** Hai thuật toán đều tuyến tính nhưng số byte, lượng công việc và mức truy cập bộ nhớ có thể khác nhau.
- **Thêm nhiều lượt không đồng nghĩa giảm dữ liệu đọc từ DRAM.** Cache có thể đã giữ nguồn, hoặc ngược lại tập compact quá lớn để vừa cache.

Chính vì vậy, bài toán cần được đặt theo **tổng đường đi dữ liệu**, không chỉ số vòng lặp trong mã nguồn.

## 3. Tình huống xuyên suốt: quét bản ghi quan sát nhiều lần

Giả sử ứng dụng nhận nhiều bản ghi quan sát, mỗi bản có:

- `id`: định danh ổn định.
- `quality`: `"valid"` hoặc `"rejected"`.
- `value`: một chỉ số đo lường số thực.
- `label` và `debugNote`: metadata phục vụ giao diện, không cần cho phép tính tổng.

Hệ thống phân tích cần tính nhiều tổng có hệ số khác nhau trên **chỉ các bản ghi hợp lệ**. Các truy vấn cùng dùng điều kiện lọc `quality === "valid"` nhưng áp dụng những hệ số khác nhau. Không có yêu cầu thay đổi đơn vị hay tính toán kế toán trong ví dụ này.

~~~ts
type Observation = Readonly<{
  id: number;
  quality: "valid" | "rejected";
  value: number;
  label: string;
  debugNote: string;
}>;

type ObservationSnapshot = Readonly<{
  revision: number;
  records: readonly Observation[];
}>;

const snapshot: ObservationSnapshot = {
  revision: 1,
  records: [
    { id: 101, quality: "valid", value: 10,
      label: "Sensor A", debugNote: "Bình thường" },
    { id: 102, quality: "rejected", value: 900,
      label: "Sensor B", debugNote: "Lỗi đọc" },
    { id: 103, quality: "valid", value: 20,
      label: "Sensor C", debugNote: "Bình thường" },
    { id: 104, quality: "valid", value: 30,
      label: "Sensor D", debugNote: "Bình thường" },
    { id: 105, quality: "rejected", value: 800,
      label: "Sensor E", debugNote: "Mất hiệu chuẩn" },
  ],
};

// Chỉ dùng các giá trị hợp lệ: 10, 20, 30.
const weights: readonly number[] = [1, 2, 0.5];
// Ba kết quả mong đợi: 60, 120, 30.
~~~

Trước khi tối ưu, hãy viết các hợp đồng:

1. `revision` là số nguyên dương và biểu thị một snapshot nguồn ổn định.
2. `id` là số nguyên dương an toàn, duy nhất trong tập; hai bản ghi có cùng ID là lỗi.
3. `quality` chỉ nhận hai giá trị đã công bố. Không biến một trạng thái không biết thành `"valid"`.
4. `value` và mọi hệ số `weight` phải hữu hạn (`Number.isFinite`).
5. Kết quả tổng chỉ bao gồm `value` của bản ghi có `quality = "valid"`.
6. Thứ tự các phần tử hợp lệ được giữ nguyên trong phép compact của ví dụ, giúp việc đối chiếu/kiểm thử dễ dàng.
7. Bản snapshot đã công bố không được thay đổi qua một bí danh mutable trong lúc đang xây hoặc sử dụng phép chiếu.

TypeScript `Readonly<T>` thể hiện ý định **chỉ đọc ở thời điểm kiểm tra kiểu**, không tự bảo đảm snapshot bất biến ở runtime. Dữ liệu từ JSON, API hoặc file cần được kiểm tra tại ranh giới trước khi coi là `ObservationSnapshot`.

### Kiểm tra hợp đồng ở ranh giới

~~~ts
function validateSnapshot(data: ObservationSnapshot): void {
  if (!Number.isSafeInteger(data.revision) || data.revision <= 0) {
    throw new Error("Phiên bản snapshot không hợp lệ");
  }

  const seen = new Set<number>();

  for (const item of data.records) {
    if (!Number.isSafeInteger(item.id) || item.id <= 0) {
      throw new Error("ID quan sát không hợp lệ");
    }
    if (seen.has(item.id)) {
      throw new Error("ID trùng: " + item.id);
    }
    seen.add(item.id);

    if (item.quality !== "valid" && item.quality !== "rejected") {
      throw new Error("Trạng thái chất lượng không hợp lệ");
    }
    if (!Number.isFinite(item.value)) {
      throw new Error("Giá trị đo phải hữu hạn");
    }
    if (typeof item.label !== "string" ||
        typeof item.debugNote !== "string") {
      throw new Error("Metadata không hợp lệ");
    }
  }
}

validateSnapshot(snapshot);
~~~

Đây là kiểm tra cho dữ liệu **đã có kiểu TypeScript**. Nếu dữ liệu đến từ nguồn không tin cậy, cần thêm bước parse `unknown` để xác minh đó là object có mảng `records` và đúng kiểu ở từng trường **trước** khi gọi hàm trên. Không nên dùng `as ObservationSnapshot` thay cho kiểm tra runtime.

## 4. Phương án A: quét trực tiếp mỗi lần tính

Hàm sau nhận cùng một snapshot và một hệ số, duyệt tất cả bản ghi rồi chỉ cộng giá trị của những bản ghi hợp lệ:

~~~ts
function weightedDirect(
  records: readonly Observation[],
  weight: number
): number {
  if (!Number.isFinite(weight)) {
    throw new Error("Hệ số phải là số hữu hạn");
  }

  let total = 0;
  for (const item of records) {
    if (item.quality !== "valid") continue;
    total += item.value * weight;
  }
  if (!Number.isFinite(total)) {
    throw new Error("Kết quả vượt miền số hữu hạn");
  }
  return total;
}

const directResults = weights.map(
  (weight) => weightedDirect(snapshot.records, weight)
);

console.log(directResults); // [60, 120, 30]
~~~

Với `N` bản ghi và `K` hệ số, phương án này kiểm tra trạng thái khoảng `K × N` lần và tính cho các bản ghi hợp lệ khoảng `K × m` lần. Nó **không nhất thiết đọc `value` của các bản ghi bị loại**: vòng lặp có thể bỏ qua chúng ngay sau kiểm tra `quality`.

Ưu điểm:

- Không cần bộ đệm trung gian.
- Luôn dùng điều kiện lọc hiện tại của snapshot truyền vào.
- Dễ đọc, dễ kiểm thử, hợp lý với một lượt truy vấn hoặc tập nhỏ.
- Đường đi dữ liệu đơn giản, không có phép chiếu bị lỗi thời cần duy trì.

Nhược điểm có thể xuất hiện khi `K` rất lớn: phải lặp lại việc đi qua và kiểm tra cùng `N` bản ghi cho mỗi hệ số, dù chỉ `m` bản ghi thực sự được tính. Nếu dữ liệu gốc là nhiều object có metadata, việc quét lại còn có thể tạo chi phí truy cập object và cache lớn hơn một mảng số compact.

**Không có cách nào từ mã này suy ra một con số tốc độ tuyệt đối.** Engine có thể tối ưu vòng lặp, dữ liệu có thể còn trong cache, và việc tính toán trên mảng nhỏ không chắc chiếm thời gian đáng kể trong pipeline thực.

## 5. Phương án B: thêm lượt chuẩn bị để mỗi lần sau quét ít hơn

Phương án thứ hai **chiếu** dữ liệu được chọn thành một `Float64Array` liên tiếp và dùng lại nó cho mọi hệ số.

Ta sử dụng **hai lượt đi qua nguồn**:

1. **Lượt đếm:** chỉ kiểm tra `quality` để biết cần bao nhiêu chỗ.
2. **Lượt điền:** kiểm tra `quality` lần nữa và sao chép `value` của bản ghi hợp lệ vào mảng compact đúng kích thước.

Sau đó mỗi truy vấn quét **chỉ `m` phần tử** thay vì `N` bản ghi nguồn.

~~~ts
type CompactValues = Readonly<{
  sourceRevision: number;
  values: Float64Array;
}>;

function selectValidValues(
  data: ObservationSnapshot
): CompactValues {
  let count = 0;
  for (const item of data.records) {
    if (item.quality === "valid") count++;
  }

  const values = new Float64Array(count);
  let i = 0;

  for (const item of data.records) {
    if (item.quality === "valid") {
      values[i] = item.value;
      i++;
    }
  }

  if (i !== count) {
    throw new Error("Nguồn thay đổi trong lúc compact");
  }

  return { sourceRevision: data.revision, values };
}

function weightedCompact(
  values: Float64Array,
  weight: number
): number {
  if (!Number.isFinite(weight)) {
    throw new Error("Hệ số phải là số hữu hạn");
  }

  let total = 0;
  for (let i = 0; i < values.length; i++) {
    total += values[i]! * weight;
  }

  if (!Number.isFinite(total)) {
    throw new Error("Kết quả vượt miền số hữu hạn");
  }
  return total;
}

const compact = selectValidValues(snapshot);
const compactResults = weights.map(
  (weight) => weightedCompact(compact.values, weight)
);

console.log(Array.from(compact.values)); // [10, 20, 30]
console.log(compactResults);             // [60, 120, 30]
console.log(compact.sourceRevision);     // 1
~~~

Hai phương án có cùng đầu ra với bộ dữ liệu minh họa. `selectValidValues` giữ nguyên thứ tự các phần tử được chọn. Tuy nhiên, nếu bản ghi nguồn bị sửa giữa lượt đếm và lượt điền, có thể xảy ra sai lệch: `count` chưa chắc còn đúng, hoặc cùng số lượng nhưng giá trị đã đổi. Kiểm tra `i === count` **không phát hiện mọi thay đổi**; điều kiện bắt buộc là snapshot có nội dung ổn định trong toàn bộ phép chuyển.

Đổi lại, phương án B có **một lần cấp phát `Float64Array`** và ghi `m` giá trị. Nếu `m = 0`, bộ đệm rỗng và tổng bằng 0. Nếu tất cả bản ghi hợp lệ, `m = N`; khi đó ta đã thêm hai lượt xét nguồn mà không giảm số phần tử ở các lượt tính sau.

### Đếm trước hay gom vào mảng động?

Một cách khác là duyệt nguồn **một lượt**, `push` các giá trị hợp lệ vào `number[]` rồi chuyển thành `Float64Array`:

~~~ts
function selectValidInOneSourcePass(
  data: ObservationSnapshot
): CompactValues {
  const temporary: number[] = [];

  for (const item of data.records) {
    if (item.quality === "valid") {
      temporary.push(item.value);
    }
  }

  return {
    sourceRevision: data.revision,
    values: Float64Array.from(temporary),
  };
}
~~~

Cách này ít lượt đọc nguồn hơn nhưng có **mảng động tạm** và một bước sao chép sang typed array; các lần tăng kích thước hoặc chi phí object của mảng JS tùy engine. Hai lượt đếm/điền cho phép cấp phát buffer đích đúng kích thước ngay từ đầu. Không có phương án nào luôn nhanh hơn: hãy đo trên tỷ lệ lựa chọn và quy mô thật.

## 6. Mô hình chi phí N – m – K

Gọi:

- `N`: số bản ghi nguồn.
- `m`: số bản ghi được chọn.
- `p = m/N`: **tỷ lệ chọn lọc** (*selectivity*), với `0 ≤ p ≤ 1`.
- `K`: số phép tính/truy vấn khác nhau dùng **cùng điều kiện lọc** trong thời gian snapshot còn hiệu lực.
- `C_check`: chi phí kiểm tra một bản ghi nguồn và quyết định giữ/bỏ.
- `C_copy`: chi phí lấy và sao chép một giá trị được chọn.
- `C_direct`: chi phí trung bình cho mỗi lượt quét nguồn của phương án trực tiếp (gồm kiểm tra và thao tác cần thiết).
- `C_compact`: chi phí trung bình cho mỗi giá trị của một lượt quét buffer compact.

Mô hình rất đơn giản, chỉ để lập giả thuyết:

\[
T_A \approx K \times N \times C_{\text{direct}}
\]

\[
T_B \approx 2N \times C_{\text{check}}
+ m \times C_{\text{copy}}
+ K \times m \times C_{\text{compact}}.
\]

Trong thực tế, `C_direct` có thể phụ thuộc `p` vì các bản ghi bị loại không thực hiện phép tính. Những hằng số trên cũng **không cố định** khi tăng kích thước: cache, JIT, branch prediction, GC, bandwidth và allocation đều có thể thay đổi.

### Ví dụ số đếm, không phải kết quả đo

Giả sử `N = 1.000.000`, `p = 10%`, tức `m = 100.000`.

| Tình huống | Phương án A: kiểm tra nguồn | Phương án B: kiểm tra nguồn | Phương án B: duyệt compact |
| --- | ---: | ---: | ---: |
| `K = 1` | 1.000.000 lượt xét | 2.000.000 lượt xét + 100.000 giá trị sao chép | 100.000 phần tử |
| `K = 5` | 5.000.000 lượt xét | 2.000.000 lượt xét + 100.000 giá trị sao chép | 500.000 phần tử |
| `K = 20` | 20.000.000 lượt xét | 2.000.000 lượt xét + 100.000 giá trị sao chép | 2.000.000 phần tử |

Ở cả hai phương án, các phép cộng có ý nghĩa vẫn chạy trên khoảng `K × m` giá trị hợp lệ. Sự khác biệt là **có lặp việc duyệt và kiểm tra cả nguồn không**, và **những giá trị hợp lệ nằm ở đâu khi đọc lại**.

Với `m = 100.000`, bộ đệm giá trị compact dùng khoảng:

\[
100{,}000 \times 8
= 800{,}000\ \text{byte}
\approx 0{,}76\ \text{MiB}.
\]

Đây chỉ là **payload số của buffer**, chưa tính dữ liệu nguồn vẫn tồn tại, object của typed array và metadata. Nếu cần cả ID, phải giữ thêm dữ liệu ánh xạ; nếu không cần giữ nguồn, có thể giải phóng nó theo vòng đời ứng dụng, nhưng không thể mặc nhiên coi bộ nhớ gốc đã được thu hồi.

### Điểm hòa vốn phụ thuộc việc tái sử dụng

Một cách diễn đạt điều kiện đáng thử:

\[
K \times \bigl(\text{chi phí quét nguồn mỗi lần}
- \text{chi phí quét compact mỗi lần}\bigr)
> \text{chi phí tạo compact}.
\]

Đây là **bất đẳng thức quyết định ở cấp mô hình**, không phải công thức tính ngưỡng `K` chính xác nếu chưa đo các chi phí thực tế. Với `K = 1`, phương án A có thể tốt hơn nhiều. Khi `K` lớn và `p` nhỏ, phương án B đáng thử hơn. Nếu `p` gần 1 hoặc nguồn thay đổi liên tục khiến phải xây lại compact, lợi ích có thể biến mất.

## 7. Ít byte mỗi lượt không nhất thiết đồng nghĩa ít tổng byte

Một lời giải đúng cần phân biệt hai mục tiêu:

- **Giảm lượng dữ liệu của mỗi lượt xử lý lặp lại.** Compact loại bỏ các phần tử không dùng và các trường cold ra khỏi đường nóng.
- **Giảm tổng lưu lượng từ lúc nhận nguồn đến lúc trả kết quả.** Muốn đạt điều này, phải cộng cả việc đọc nguồn lúc lọc, sao chép, ghi bộ đệm, các lượt tính toán và cập nhật projection.

Ví dụ, nếu chỉ cần tính **một tổng duy nhất** trên một tập số, quét trực tiếp một lượt thường là baseline rất mạnh. Việc đếm, cấp phát và compact trước khi cộng lại có thể làm tăng công việc.

Ngược lại, nếu có 100 truy vấn trên cùng tập hợp đã lọc, một vùng compact nhỏ có thể được dùng liên tục và có cơ hội ở gần CPU hơn. Nhưng vẫn cần đo: một vòng lặp chỉ nhân số với một hằng có thể bị giới hạn bởi phép cộng phụ thuộc hoặc runtime thay vì băng thông bộ nhớ.

**Tránh suy luận “64 byte cache line ⇒ đọc 8 số thì luôn đúng một cache miss”.** Việc căn chỉnh, eviction, cache cấp trên/dưới, prefetch và chia sẻ nhiều lõi đều ảnh hưởng. Cũng không nên gán một con số tăng tốc cho SoA hoặc compact khi chưa có benchmark.

## 8. Ngoài compact giá trị: chỉ số, phân nhóm và xử lý nhiều pha

Compact thành một buffer số không phải lựa chọn duy nhất. Có những cách thay đổi lượng dữ liệu mỗi lượt mà giữ chi phí khác nhau.

### 8.1. Chỉ giữ index các phần tử được chọn

Nếu phép tính sau còn cần nhiều trường của bản ghi nguồn, có thể lưu **chỉ số** thay vì sao chép mỗi trường:

~~~ts
function selectValidIndices(
  records: readonly Observation[]
): number[] {
  const indices: number[] = [];
  for (let i = 0; i < records.length; i++) {
    if (records[i]!.quality === "valid") {
      indices.push(i);
    }
  }
  return indices;
}

function weightedByIndices(
  records: readonly Observation[],
  indices: readonly number[],
  weight: number
): number {
  if (!Number.isFinite(weight)) {
    throw new Error("Hệ số không hợp lệ");
  }

  let total = 0;
  for (const i of indices) {
    const item = records[i];
    if (!item) throw new Error("Index không còn hợp lệ");
    total += item.value * weight;
  }

  if (!Number.isFinite(total)) {
    throw new Error("Kết quả không hữu hạn");
  }
  return total;
}

const indices = selectValidIndices(snapshot.records);
console.log(indices); // [0, 2, 3]
console.log(weightedByIndices(snapshot.records, indices, 2)); // 120
~~~

Cách này giảm việc kiểm tra lại `quality` cho từng truy vấn và không cần copy `value` vào buffer riêng, nhưng vẫn phải **truy cập gián tiếp vào bản ghi nguồn**. Nếu phần tử được chọn nằm rải rác, locality có thể kém hơn compact giá trị. `number[]` trong JS cũng không có cùng cấu trúc byte như một `Uint32Array`; nếu cần index số cố định, phải chọn kiểu phù hợp với kích thước tập và đo.

Quan trọng hơn, index theo **vị trí** có thể bị lỗi thời nếu dữ liệu bị chèn, xóa hoặc sắp xếp. Nếu yêu cầu theo danh tính, lưu `id` ổn định và index `id → slot` được cập nhật theo phiên bản; chi phí tra cứu này phải được tính.

### 8.2. Phân nhóm trước khi chạy nhiều phép xử lý

Nếu các bước xử lý khác nhau cần các nhóm khác nhau, có thể **partition** dữ liệu theo trạng thái hoặc loại. Một lượt phân nhóm làm tăng chi phí ban đầu nhưng các lượt sau quét nhóm nhỏ hơn, có thể ít nhánh hơn. Tuy nhiên, phân nhóm phải giữ đúng quy tắc về thứ tự nếu output phụ thuộc thứ tự.

~~~text
Nguồn: valid, rejected, valid, valid, rejected
                         ↓ phân nhóm
Nhóm valid:    [v0, v2, v3]
Nhóm rejected: [v1, v4]

Thống kê hợp lệ: chỉ quét nhóm valid
Thống kê lỗi:   chỉ quét nhóm rejected
~~~

Nếu hệ thống luôn phải xử lý **tất cả nhóm đúng một lần**, phân nhóm trước có thể chỉ thêm công việc. Nó đáng thử khi mỗi nhóm có thuật toán riêng, được dùng nhiều lần, hoặc có lợi thế đo được về locality và predictability.

### 8.3. Hai pha để biết thông tin toàn cục

Một bài toán khác buộc phải cân nhắc nhiều pha là chuẩn hóa theo trung bình hoặc min/max toàn tập: lượt đầu tìm tham số thống kê, lượt sau áp dụng cho từng phần tử. Có những thuật toán online một lượt cho các mục tiêu nhất định; vì vậy không nên tuyên bố mọi phép chuẩn hóa phải hai lượt.

Ví dụ tính min/max trên phần tử hợp lệ rồi chuẩn hóa chỉ những giá trị được chọn có thể gồm:

1. Lượt đầu chọn và tìm min/max.
2. Lượt sau chỉ chuẩn hóa phần tử được giữ, không đọc lại metadata lạnh.
3. Nếu nhiều chức năng cần dữ liệu chuẩn hóa, có thể dùng chung kết quả.

Cần xử lý tập rỗng và trường hợp `min = max` theo hợp đồng. Cũng phải xác định sai số số thực và thứ tự thao tác; đổi thứ tự cộng số thực có thể thay đổi kết quả ở những bit cuối.

## 9. AoS, SoA, ECS, batch và SIMD liên quan thế nào?

**Array of Structures (AoS)** nhóm các trường theo từng bản ghi. **Structure of Arrays (SoA)** nhóm các giá trị của cùng một trường trong các cột. Trong TypeScript, `Observation[]` là AoS ở cấp **logic**; JavaScript không bảo đảm các object được bố trí như một mảng C struct liên tiếp. `Float64Array` bảo đảm các phần tử số liên tiếp trong buffer riêng.

| Yêu cầu | Biểu diễn đáng cân nhắc | Chi phí phải để ý |
| --- | --- | --- |
| Xem đầy đủ một observation theo ID | Object/bản ghi gốc | Truy cập một object hoặc index |
| Tính một tổng đơn giản một lần | Quét nguồn trực tiếp | Không cấp phát projection |
| Nhiều query dùng chung điều kiện lọc | Compact giá trị được chọn | Chi phí lọc và tái dựng khi nguồn đổi |
| Nhiều query cần nhiều field khác nhau | Index chọn lọc hoặc các cột SoA | Đọc gián tiếp, căn chỉnh cột |
| Chạy các thuật toán khác nhau theo nhóm | Partition/batch theo nhóm | Chi phí phân nhóm, thứ tự kết quả |
| Quét một vài component của nhiều entity | ECS với component layout phù hợp | Quản lý entity, archetype và mapping |

**ECS (Entity–Component–System)** dùng cùng tư duy: một system có thể chỉ cần các component `Position` và `Velocity` thay vì toàn bộ thuộc tính của entity. Với entity bị loại khỏi system theo điều kiện, xây một tập thực thể phù hợp trước khi quét lặp lại có thể giảm đường đọc. Nhưng nhóm component, lọc và cập nhật archetype cũng có chi phí; “dùng ECS” không tự đảm bảo cache locality.

**Batch processing** có thể chia vùng compact thành các dải chỉ số liên tiếp để xử lý theo lô, giúp tránh lấy lại metadata mỗi bước. Nếu nhiều worker cùng ghi vào bộ nhớ chia sẻ, cần phân vùng không chồng lấn, cơ chế đồng bộ và quy tắc công bố kết quả. Tránh nhầm chia lô với khả năng tự động an toàn đồng thời.

**SIMD (Single Instruction, Multiple Data)** có thể tính cùng phép toán trên nhiều phần tử số qua các lane vector. Một cột số đồng nhất, liên tiếp thường thuận lợi cho một số kiểu vector hóa. Nhưng dùng `TypedArray` **không bảo đảm** JavaScript engine phát lệnh SIMD; phép giảm tổng có phụ thuộc và quy tắc làm tròn cần được kiểm chứng khi thay thuật toán.

Chọn cấu trúc theo phép tính và mẫu truy cập thực tế, không chọn vì tên công nghệ.

## 10. Dữ liệu chiếu, snapshot và quyền sở hữu

Một buffer compact không tự biết nguồn đã thay đổi. Khi `quality` hoặc `value` được cập nhật, mọi phép chiếu dựa trên chúng có thể **lỗi thời**.

### Kiểm soát phiên bản ở ranh giới đọc

~~~ts
function requireCurrent(
  source: ObservationSnapshot,
  selected: CompactValues
): void {
  if (source.revision !== selected.sourceRevision) {
    throw new Error("Projection đã cũ, cần dựng lại");
  }
}

requireCurrent(snapshot, compact);
~~~

Đây là kiểm tra **phiên bản theo quy ước**. Nó chỉ đáng tin nếu mỗi thay đổi liên quan đến snapshot đều được ghi nhận bằng revision mới và không ai sửa lén dữ liệu qua tham chiếu mutable. Nếu nguồn và projection được lưu ở hai dịch vụ, còn phải quan tâm đến commit, sự kiện trễ, retry và quy tắc nhất quán giữa các nơi lưu.

Một số quy tắc nên ghi rõ:

- Nếu `value` hoặc `quality` thay đổi, projection compact cần cập nhật hoặc xây lại trước những query đòi hỏi dữ liệu mới nhất.
- Nếu chỉ `label`/`debugNote` thay đổi và projection không dùng chúng, về mặt phụ thuộc dữ liệu có thể **không cần** xây lại; revision toàn cục là chính sách vô hiệu hóa bảo thủ, có thể thay bằng version riêng theo dependency khi cần.
- `Float64Array` **có thể bị sửa ở runtime**. `Readonly<CompactValues>` không bảo vệ phần tử buffer. Giữ buffer trong module có quyền sở hữu và chỉ công bố read-only API hoặc bản sao khi qua ranh giới không tin cậy.
- `subarray()` tạo view cùng bộ nhớ; `slice()` tạo bản sao phần tử. Không chia view có vùng ghi chồng lấn cho hai tác vụ không phối hợp.
- Một phép lọc gồm hai lượt nguồn chỉ đúng nếu hai lượt quan sát **cùng snapshot nhất quán**. Kiểm tra số lượng đơn thuần không phát hiện được việc giá trị thay đổi mà số phần tử hợp lệ vẫn giữ nguyên.
- Nếu giữ cả nguồn và projection, tính cả dung lượng sống và vòng đời giải phóng của hai bên.

### Đánh đổi khi dữ liệu thay đổi thường xuyên

Giả sử một loạt query dùng chung projection nhưng cứ sau mỗi query thì một phần tử lại đổi `quality`. Khi đó phải dựng lại hoặc cập nhật tập compact liên tục. Chi phí duy trì có thể lớn hơn lợi ích tiết kiệm khi đọc.

Nếu yêu cầu giao diện luôn phản ánh giá trị mới ngay sau cập nhật, một query trực tiếp hoặc projection cập nhật nguyên tử có thể phù hợp hơn. Nếu dashboard cho phép nhất quán cuối cùng, projection có thể được làm mới theo batch, nhưng **phải công bố thời điểm/phiên bản** và không dùng bản cũ cho những quyết định cần dữ liệu chính xác mới nhất.

## 11. Benchmark công bằng: so cùng phép tính, đo cả chuẩn bị

Một benchmark chỉ đo `weightedCompact` sau khi đã có buffer sẽ bỏ qua chi phí quan trọng nhất của phương án B. Ngược lại, đo xây compact rồi chạy đúng một query trong khi ứng dụng thật chạy hàng trăm query sẽ không phản ánh lợi ích tái sử dụng.

### Hai pipeline để đối chiếu

~~~ts
function directQueries(
  source: ObservationSnapshot,
  queryWeights: readonly number[]
): number[] {
  return queryWeights.map((w) => weightedDirect(source.records, w));
}

function compactQueries(
  source: ObservationSnapshot,
  queryWeights: readonly number[]
): number[] {
  const prepared = selectValidValues(source);
  return queryWeights.map((w) => weightedCompact(prepared.values, w));
}

function assertSameValues(a: readonly number[], b: readonly number[]): void {
  if (a.length !== b.length) {
    throw new Error("Kết quả khác số phần tử");
  }

  for (let i = 0; i < a.length; i++) {
    const x = a[i]!, y = b[i]!;
    const tolerance = 1e-12 * Math.max(1, Math.abs(x), Math.abs(y));
    if (!Number.isFinite(x) || !Number.isFinite(y) ||
        Math.abs(x - y) > tolerance) {
      throw new Error("Hai phương án không tương đương tại index " + i);
    }
  }
}

const baseline = directQueries(snapshot, weights);
const optimized = compactQueries(snapshot, weights);
assertSameValues(baseline, optimized);
console.log(optimized); // [60, 120, 30]
~~~

Cùng hàm ở trên có thể được dùng để thiết kế benchmark. Một phép đo thử (chưa phải benchmark khoa học) ở môi trường có `performance.now()`:

~~~ts
// Khởi động trước một vài lượt để giảm nhiễu JIT.
for (let i = 0; i < 10; i++) {
  directQueries(snapshot, weights);
  compactQueries(snapshot, weights);
}

const start = performance.now();
const resultA = directQueries(snapshot, weights);
const afterA = performance.now();
const resultB = compactQueries(snapshot, weights);
const afterB = performance.now();

assertSameValues(resultA, resultB);
console.log({
  directMs: afterA - start,
  compactIncludingBuildMs: afterB - afterA,
});
~~~

**Không kết luận hiệu năng từ ba dòng dữ liệu mẫu!** Ở quy mô bé, chi phí đo thời gian, JIT và cấp phát áp đảo. Muốn kiểm chứng nghiêm túc, phải chạy nhiều lượt trên dữ liệu đủ lớn, ghi median/phân vị, đổi thứ tự chạy để giảm thiên lệch và kiểm tra những chỉ số khác như bộ nhớ, GC, cache misses nếu có profiler.

### Ma trận thí nghiệm nên có

| Chiều thí nghiệm | Các trường hợp đáng thử | Mục tiêu |
| --- | --- | --- |
| Quy mô `N` | 1.000; 100.000; 1.000.000; nhiều hơn nếu phù hợp | Xác định bước ngoặt theo working set |
| Tỷ lệ `p` | 1%; 10%; 50%; 100% | Phép compact có thật sự làm nhỏ tập không? |
| Số query `K` | 1; 5; 20; 100 | Xác định mức tái sử dụng cần để hoàn vốn |
| Độ rộng bản ghi | Ít metadata hoặc nhiều metadata | Có thay đổi đặc tính truy cập object không? |
| Tốc độ cập nhật nguồn | Gần như không đổi; thay sau mỗi 10 query; mỗi query | Chi phí rebuild/invalidation |
| Dạng lưu trữ nguồn | Object[]; các cột số đã chuẩn hóa | Tránh đo nhầm lợi ích chỉ vì chuyển kiểu |
| Chiến lược chuẩn bị | Đếm+điền; gom mảng rồi chuyển; lưu chỉ số | So sánh allocation và locality |
| Chính sách số học | Cùng công thức và thứ tự cộng | Bảo đảm kết quả so sánh có nghĩa |

Giữ **cùng kết quả nghiệp vụ**, cùng số lượng query và cùng dữ liệu đầu vào ở cả hai phương án. Nếu cho phép chênh lệch số thực, công bố dung sai và giải thích vì sao.

### Những phần thời gian cần tách ra khi báo cáo

- Thời gian kiểm tra/chuẩn hóa nguồn (nếu cả hai phương án đều bắt buộc).
- Thời gian chọn và cấp phát compact.
- Thời gian thực hiện `K` query.
- Thời gian dựng lại compact sau cập nhật.
- Tổng thời gian end-to-end và bộ nhớ sống.

Khi chỉ so sánh các phần riêng, hãy ghi rõ chúng có được tính vào tổng không. Không nên lấy một vòng quét trên buffer đã dựng để đối chiếu với toàn bộ pipeline từ JSON của phương án khác.

## 12. Những tình huống thêm lượt quét không đáng làm

| Tình huống | Tại sao nên ưu tiên phương án đơn giản hoặc đo kỹ? |
| --- | --- |
| Chỉ cần một tổng duy nhất | Lọc rồi compact có thể thêm đọc, cấp phát và copy vô ích |
| Tỷ lệ chọn gần 100% | Buffer compact gần bằng nguồn về số phần tử |
| Nguồn rất nhỏ, đã vừa cache | Chi phí tạo projection có thể áp đảo |
| Mỗi query dùng điều kiện lọc khác nhau | Không tái sử dụng được cùng tập đã chọn |
| Giá trị/trạng thái thay đổi sau mỗi query | Rebuild hoặc cập nhật projection liên tục |
| Tác vụ cần toàn bộ metadata từng bản ghi | Compact một cột số không đáp ứng đủ dữ liệu |
| Truy cập theo ID ngẫu nhiên, ít phần tử | Index và truy vấn trực tiếp có thể hợp lý hơn |
| Đang bị giới hạn bởi mạng/DB hoặc thuật toán khác | Tối ưu bộ nhớ CPU chưa chắc cải thiện end-to-end |
| Khó bảo đảm snapshot nhất quán | Projection sai có thể gây lỗi lớn hơn lợi ích tốc độ |

Nếu phần mềm cần duy trì khả năng giải thích kết quả theo từng bản ghi, việc bỏ ID trong compact cũng làm mất khả năng lần ngược. Khi ấy phải lưu mapping, dùng chỉ số hoặc thiết kế API chỉ trả thống kê tổng — những quyết định về hợp đồng không thể tùy tiện bỏ để tăng tốc.

## 13. Bài tập vận dụng

**Bài 1 — Đếm công việc, không chỉ đếm vòng lặp.** Với `N = 1.000.000`, `p = 10%` và `K = 20`, hãy tính số lần kiểm tra `quality` của cách quét trực tiếp và cách đếm+điền. Tính số phần tử compact được duyệt trong 20 query. *Đáp án đối chiếu:* 20 triệu kiểm tra nguồn so với 2 triệu kiểm tra nguồn cộng 100 nghìn lần copy; 2 triệu lượt đọc phần tử compact. Đây không phải số cache miss.

**Bài 2 — Một query duy nhất.** Nếu `K = 1` và `p = 100%`, đề xuất chọn phương án nào làm baseline. Nêu ít nhất ba loại chi phí phương án compact phải trả thêm và trường hợp hiếm nào khiến bạn vẫn cân nhắc nó.

**Bài 3 — So sánh ba chiến lược.** Với dữ liệu `Observation` ở mục 3, viết ba phiên bản: quét trực tiếp, lọc thành `Float64Array`, lọc thành index. Tính các kết quả cho hệ số `1`, `2`, `0.5` và xác nhận đều trả `[60, 120, 30]`.

**Bài 4 — Khi metadata trở nên cần thiết.** Nếu query mới phải trả cả `id` của những quan sát đóng góp lớn nhất, buffer chỉ gồm `value` có đủ không? Hãy chọn giữa thêm một cột ID thẳng hàng hoặc lưu chỉ số tham chiếu vào snapshot; giải thích chi phí bộ nhớ và nguy cơ stale index.

**Bài 5 — Nguồn đổi giữa hai lượt.** Trong lúc `selectValidValues` đếm xong, một luồng khác chuyển bản ghi `id=102` từ rejected sang valid. Hãy mô tả các kết quả lỗi có thể xảy ra, vì sao kiểm tra số lượng cuối hàm không đủ và cách thiết kế snapshot hoặc quyền sở hữu để ngăn lỗi.

**Bài 6 — Thiết kế benchmark hòa vốn.** Đo `K = 1, 5, 20, 100` với các tỷ lệ chọn 1%, 10%, 50%, 100%, giữ nguyên đầu vào và công thức. Hãy báo thời gian xây compact, thời gian query, thời gian tổng, bộ nhớ và mức biến động. Kết quả nào khiến bạn quyết định không dùng compact?

**Bài 7 — ECS và batch.** Một MovementSystem chỉ xử lý các entity `active` với hai cột Position/Velocity. Hãy so sánh cách kiểm tra `active` trong mỗi tick với cách duy trì danh sách entity active để quét. Phân tích chi phí khi một entity đổi active/inactive liên tục và cách cập nhật mapping để tránh ghi nhầm thực thể.

## Ghi nhớ

**Nhiều lượt quét hơn không tự động chậm hơn, và mỗi lượt quét nhỏ hơn không tự động nhanh hơn.** Điều cần tối ưu là **tổng chi phí đọc, tính toán, cấp phát, chuyển đổi và đồng bộ dữ liệu** của workload thực tế. Khi một điều kiện lọc được tái sử dụng cho nhiều phép xử lý và tỷ lệ chọn thấp, thêm lượt chuẩn bị có thể tạo một working set nhỏ, liên tiếp, thuận lợi cho cache, batch hoặc phép toán SIMD trong môi trường phù hợp.

Hãy bắt đầu bằng cách **viết hợp đồng và giữ kết quả đúng**, rồi so sánh baseline một lượt với phương án nhiều pha trên cùng dữ liệu. Chỉ giữ các phép chiếu compact khi lợi ích đo được vượt chi phí dựng, duy trì và nguy cơ dữ liệu cũ. Đây là tư duy Data Oriented Programming: tổ chức dữ liệu theo cách nó **được dùng**, không tối ưu theo số dòng hoặc số vòng lặp trong mã nguồn.
