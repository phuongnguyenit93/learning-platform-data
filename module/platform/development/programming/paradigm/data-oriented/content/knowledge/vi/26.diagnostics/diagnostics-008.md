# Phân biệt nút thắt thuật toán với nút thắt bố trí dữ liệu

## Mục tiêu bài học

Khi một chương trình xử lý dữ liệu chậm, hai giải thích thường được đưa ra là “thuật toán quá tốn công” và “dữ liệu nằm rải rác nên CPU chờ bộ nhớ”. Hai nguyên nhân này có thể cùng xuất hiện, nhưng chúng đòi hỏi **những biện pháp sửa khác nhau**:

- Nếu chương trình đang quét một triệu bản ghi cho **mỗi** yêu cầu trong hàng nghìn yêu cầu, giảm số lượt quét bằng một chỉ mục hoặc tiền tổng hợp có thể quan trọng hơn mọi tối ưu cache.
- Nếu thuật toán đã gần tuyến tính, nhưng mỗi vòng lặp chỉ dùng vài trường trong các object lớn, sắp dữ liệu theo **Structure of Arrays (SoA)** hoặc tách trường *hot/cold* có thể cải thiện tính cục bộ.
- Nếu chương trình tạo projection mới cho mỗi lần đọc, dù vòng tính trên projection rất nhanh, **chi phí dựng/copy và cấp phát** có thể khiến toàn pipeline chậm hơn trước.
- Nếu dữ liệu bị chia sẻ và thay đổi trong lúc xử lý, tăng tốc bằng buffer tái sử dụng mà làm sai snapshot/phiên bản là một thất bại về tính đúng.

Trong chương **Chẩn đoán** của **Data Oriented Programming (DOP)**, ta không chọn giải pháp theo danh tiếng “map nhanh”, “SoA cache-friendly” hay “SIMD luôn tốt”. Ta bắt đầu bằng **hợp đồng dữ liệu, công việc thực sự cần làm, số đo và giả thuyết có thể bác bỏ**. Bài này xây một thí nghiệm **hai chiều độc lập**: thay thuật toán nhưng giữ layout, rồi thay layout nhưng giữ thuật toán, để chỉ ra cách xác định nguồn gây chậm.

Sau bài học, bạn có thể:

1. Phân biệt giới hạn do **độ phức tạp/khối lượng công việc** với giới hạn do **bố trí dữ liệu và hệ phân cấp bộ nhớ**.
2. Đọc biểu hiện qua `N`, `Q`, số lượt truy cập, byte, tỷ lệ chọn lọc, cache miss, CPU cycles, allocation và GC.
3. Dựng **baseline đúng**, có oracle kết quả, workload đại diện và đủ điều kiện lặp lại.
4. Thiết kế ma trận **2×2: scan/index × AoS/SoA**, không đồng thời thay thuật toán và layout rồi gán nhầm nguyên nhân.
5. Viết ví dụ TypeScript/Node có **typed columns, index theo khóa, đối chiếu tính đúng và đo từng giai đoạn**.
6. Phân biệt **query latency**, **thời gian chuẩn bị**, **thông lượng**, **peak RAM**, **p95/p99** và chi phí *end-to-end*.
7. Sử dụng CPU profiler, allocation profiler, counters cache/TLB và thí nghiệm size sweep để kiểm tra giả thuyết.
8. Hiểu khi nào chỉ mục, precomputation, batching, SoA, ECS chunk hoặc SIMD phù hợp và khi nào không.
9. Nhận diện những bẫy: benchmark không cùng công việc, dữ liệu nóng giả, JIT, branch, cache, stale index, overflow và alias.
10. Đưa ra quyết định có bằng chứng, có điều kiện hoàn vốn và kế hoạch xác minh sau thay đổi.

> **Phạm vi:** mã TypeScript mang tính minh họa tự chứa, dành cho Node.js với `performance` từ `node:perf_hooks` và typed arrays chuẩn. Các bảng thời gian trong bài là **mẫu thiết kế phép đo**, không phải kết quả thực nghiệm đã chạy. Những con số byte là payload lý thuyết; bố trí object JavaScript và đặc tính cache thật phụ thuộc runtime/phần cứng. Nội dung QA học thuật chuyên sâu thuộc bước kiểm tra tiếp theo, không phải mục tiêu phép thử kỹ thuật khi ghi bài.

## 1. Hai nút thắt khác nhau nhưng có thể trông giống nhau

Giả sử hệ thống theo dõi hàng triệu mẫu nhiệt độ. Một API được gọi để hỏi “tổng nhiệt độ các mẫu **hợp lệ** của cảm biến 101 là bao nhiêu?”. Ban đầu mọi yêu cầu đều duyệt toàn bộ bản ghi. Sau đó hệ thống nhận thêm khách hàng, số query tăng và thời gian phản hồi vượt mục tiêu.

Có ít nhất hai giả thuyết:

**Giả thuyết A — Thuật toán.** Mỗi câu hỏi duyệt `N` mẫu và có `Q` câu hỏi, nên số phép kiểm tra có cỡ `N×Q`. Tạo một bảng tổng theo cảm biến một lần có thể chuyển sang `O(N+Q)` khi các truy vấn chỉ đọc một snapshot.

**Giả thuyết B — Bố trí dữ liệu.** Mỗi bản ghi chứa cả ID, số đo, cờ hợp lệ, ghi chú và các trường ít dùng. Vòng tính phải đi qua object và các reference trong heap. Chiếu `sensorId`, `valueC`, `valid` thành các mảng số liên tiếp có thể giảm dữ liệu nóng và số lần truy cập gián tiếp, dù vẫn phải quét `N×Q` nếu không thay thuật toán.

Hai thay đổi có thể cùng giúp ích, nhưng **mức lợi ở từng workload không giống nhau**. Đặc biệt, nếu chỉ mục đã đưa chi phí truy vấn về gần `O(1)` trung bình, tăng tốc vòng quét bằng SoA không mang lại lợi ích lớn trên **pha query không còn quét mảng**; lợi ích có thể chỉ ở **pha dựng index**.

| Triệu chứng | Giả thuyết ưu tiên xem xét | Điều cần kiểm tra |
| --- | --- | --- |
| Thời gian tăng gần tuyến tính khi **Q** tăng, N cố định | Quét lại cùng dữ liệu cho mỗi query | Số lượt truy cập `N×Q` và thời gian từng pha |
| Thời gian tăng hơn tuyến tính khi **N** tăng | Độ phức tạp, sort, nested-loop, rehash | Đếm thao tác; thay N nhưng giữ phân bố |
| Cùng `O(N)` nhưng byte được đọc/CPU stall lớn | Locality/bandwidth/cache/TLB | Size sweep, SoA control, profiler/counters |
| CPU thấp nhưng request chậm | Chờ DB/network/lock/queue | Trace end-to-end, I/O, contention |
| GC/cấp phát lớn trong vòng nóng | Thiết kế allocation/ownership | Allocation profiler, live heap, buffer lifecycle |
| Query nhanh nhưng request đầu rất chậm | Xây index/projection đắt | Tách prep/query, tính điểm hòa vốn |
| Tối ưu chỉ nhanh với dữ liệu nhỏ | Fixed overhead hoặc cache residency | Quét nhiều kích thước và phân bố |
| Kết quả nhanh bất thường nhưng sai | Bỏ công việc hoặc lỗi logic | Oracle độc lập và kiểm tra invariants |

**Tỷ lệ tăng không đủ để chứng minh nguyên nhân.** Một thuật toán `O(N)` vẫn có thể chậm vì cache/TLB; ngược lại một thuật toán `O(N log N)` có thể nhanh hơn ở N nhỏ nếu hằng số thấp. Hãy dùng các bảng để tạo giả thuyết, không để chẩn đoán tự động.

## 2. Xác định hợp đồng và đúng phạm vi công việc

Ta có một bản ghi logic:

~~~ts
type Reading = Readonly<{
  sensorId: number;       // số nguyên dương uint32
  valueC: number;         // giá trị đo, phải hữu hạn
  valid: boolean;
  label: string;          // metadata lạnh, không dùng cho phép tổng
  debugNote: string;      // metadata lạnh, không dùng cho phép tổng
}>;
~~~

Một query `sensorId = k` trả:

\[
\operatorname{sumValid}(k)
=
\sum_{\substack{r \in \text{readings}\\
r.sensorId=k\ \land\ r.valid}}
r.valueC.
\]

Các quyết định về ngữ nghĩa:

- Nếu không có mẫu hợp lệ của cảm biến đó, kết quả là **0**.
- `valid = false` nghĩa mẫu không góp vào tổng; nó không có nghĩa `valueC` không được lưu.
- `valueC` phải là số hữu hạn; một `NaN` âm thầm đi vào tổng có thể làm mọi kết quả thành `NaN`.
- `sensorId` là số nguyên trong miền `1…2³²−1`. Không tự ép chuỗi ID thành số.
- Mọi query trong một lần so sánh phải đọc **cùng snapshot** của dữ liệu.
- Nếu dữ liệu cập nhật theo thời gian, chỉ mục phải được **vô hiệu hóa hoặc cập nhật theo revision**, không đọc một bảng tổng cũ như thể còn đúng.
- Trong ví dụ benchmark, dữ liệu phát sinh được chọn **số nguyên nhỏ** để phép cộng chính xác trong giới hạn safe integer và các đường xử lý có thể so bằng giá trị tuyệt đối.

Đặt hợp đồng **trước khi tối ưu** là nguyên tắc DOP. Nếu một phương án bỏ mẫu `valid=false` ngay khi chuyển dữ liệu, điều ấy có thể hợp lệ **cho phép tổng này**, nhưng không hợp lệ nếu API khác cần xem mẫu bị từ chối. Phải xác định **biểu diễn dẫn xuất dùng cho mục đích nào**.

### Hai số đo độc lập N và Q

Gọi:

- `N`: số reading trong snapshot.
- `Q`: số query cần trả trên cùng snapshot.
- `S`: số cảm biến phân biệt; tối đa N.
- `p`: tỷ lệ reading hợp lệ.
- `W`: byte nóng mỗi lần quét tùy layout và dữ liệu thực sự được chạm.
- `K`: số lần snapshot/projection được tái sử dụng trước khi thay nguồn.

Nếu một thiết kế trả `Q` query rồi nguồn thay đổi, mức hoàn vốn của index/SoA khác với khi nguồn đứng yên hàng giờ và có hàng triệu query.

## 3. Phân loại chi phí: không chỉ một chữ “nhanh”

Một request có thể đi qua:

~~~mermaid
flowchart LR
    A["Đọc/giải mã dữ liệu"] --> B["Validate + chuẩn hóa"]
    B --> C["AoS / object snapshot"]
    C --> D["Tùy chọn: chiếu SoA"]
    C --> E["Tùy chọn: xây index"]
    D --> E
    E --> F["Truy vấn / batch"]
    F --> G["Kết quả / serialization"]
~~~

Các pha cần tách:

| Chi phí | Ví dụ | Tại sao cần đo |
| --- | --- | --- |
| `T_decode` | Parse JSON/binary, ORM mapping | Có thể chiếm nhiều hơn vòng xử lý |
| `T_validate` | Kiểm tra kiểu, ID, finite number | Không thể loại để đạt tốc độ rồi vẫn coi pipeline tương đương |
| `T_project` | Tạo ba typed columns từ `Reading[]` | Cần một lượt nguồn và cấp phát buffer |
| `T_buildIndex` | Duyệt N reading, cộng vào `Map` | Chi phí trả trước để query nhanh |
| `T_query` | Quét theo khóa hoặc `Map.get` | Phụ thuộc N, Q, phân bố và cache |
| `T_serialize` | Trả kết quả, tạo JSON | Có thể tốn allocation |
| `T_wait` | I/O, lock, queue, contention | CPU profiler có thể không chỉ ra được nguyên nhân |

Khi đo hệ thống thật, ghi rõ cái nào nằm trong **latency của người dùng** và cái nào được trả trước lúc dữ liệu tới. Một index được dựng offline có thể không nằm trên request path, nhưng vẫn tốn CPU, RAM, đồng bộ và có thể gây độ trễ cập nhật.

## 4. Baseline: quét trên mảng bản ghi (AoS logic)

Chưa cần typed array. Vòng tham chiếu:

~~~ts
function scanAoS(
  readings: readonly Reading[],
  sensorId: number
): number {
  let sum = 0;

  for (const r of readings) {
    if (r.valid && r.sensorId === sensorId) {
      sum += r.valueC;
    }
  }
  return sum;
}
~~~

Một query quét **N** phần tử, Q query cần khoảng **NQ lần xét bản ghi**, nên chi phí có thể mô tả `O(NQ)` trong mô hình RAM thông thường.

Nhưng ở cấp CPU, mỗi bước còn có:

- Truy cập một phần tử array và tham chiếu tới object (layout tùy runtime).
- Đọc `valid`, `sensorId` và thỉnh thoảng `valueC`.
- Branch/filter và phép cộng.
- Cache line, TLB, prefetch và khả năng dự đoán nhánh.
- Indirection tới object và metadata của runtime.

Đổi sang SoA **có thể** cải thiện những chi phí trên nhưng không tự đổi **số lần xét mẫu**. Nếu NQ quá lớn, lợi ích constant-factor vẫn có thể không đủ.

### Ví dụ nhỏ có oracle tính tay

~~~ts
const tiny: readonly Reading[] = [
  { sensorId: 1, valueC: 20, valid: true,  label: "A", debugNote: "" },
  { sensorId: 1, valueC: 99, valid: false, label: "B", debugNote: "lỗi" },
  { sensorId: 2, valueC: -5, valid: true,  label: "C", debugNote: "" },
  { sensorId: 1, valueC: 15, valid: true,  label: "D", debugNote: "" },
];

console.log(scanAoS(tiny, 1));   // 35
console.log(scanAoS(tiny, 2));   // -5
console.log(scanAoS(tiny, 999)); // 0
~~~

Với bản ghi này, không cần profiler để biết đáp án **[35, −5, 0]**. Mọi bản tối ưu trong bài phải trả đúng ba giá trị đó.

## 5. Thay thuật toán nhưng giữ nguyên layout: xây index tổng

Nếu nhiều query hỏi cùng một snapshot, có thể duyệt mỗi reading một lần và lưu tổng theo khóa `sensorId`.

~~~ts
function buildIndexAoS(
  readings: readonly Reading[]
): ReadonlyMap<number, number> {
  const sums = new Map<number, number>();

  for (const r of readings) {
    if (!r.valid) continue;
    sums.set(r.sensorId, (sums.get(r.sensorId) ?? 0) + r.valueC);
  }
  return sums;
}

function fromIndex(
  sums: ReadonlyMap<number, number>,
  sensorId: number
): number {
  return sums.get(sensorId) ?? 0;
}

const tinyIndex = buildIndexAoS(tiny);
console.log(fromIndex(tinyIndex, 1));   // 35
console.log(fromIndex(tinyIndex, 2));   // -5
console.log(fromIndex(tinyIndex, 999)); // 0
~~~

Phân tích:

- **Build:** một lượt qua N reading → khoảng `O(N)` trung bình, với chi phí hashing và thao tác Map.
- **Query:** `Map.get` có chi phí trung bình được kỳ vọng gần `O(1)` trên triển khai phù hợp; Q query → khoảng `O(Q)` trung bình.
- **Tổng:** `O(N+Q)` khi không cần xây lại cho mỗi query; cần thêm bộ nhớ tỷ lệ với số khóa `S`.
- **Chi phí vận hành:** phải bảo đảm index có cùng **snapshot revision** với nguồn; thêm reading hoặc thay `valid/valueC` làm kết quả cũ sai nếu không cập nhật.

Đây không chỉ là “đổi vòng lặp thành map”. Ta **tiền tổng hợp câu trả lời theo một loại query**. Nếu query khác cần xem từng mẫu hoặc lọc theo thời gian, bảng tổng `Map<sensorId,sum>` không đủ. Một index phục vụ một hợp đồng truy vấn cụ thể, không thay thế toàn bộ dữ liệu gốc.

### Khi nào thuật toán mới chưa có lợi?

- Chỉ có **Q = 1** và N nhỏ; tạo Map có overhead lớn hơn quét một lần.
- Dữ liệu thay đổi sau mỗi query, khiến luôn phải dựng lại index.
- S quá lớn, Map chiếm đáng kể RAM hoặc gây GC.
- Query cần tiêu chí khác (khoảng thời gian, label, thứ tự, sliding window) khiến phải thiết kế index khác.
- Độ chính xác hoặc thứ tự phép cộng thay đổi làm kết quả không thỏa hợp đồng số học.

Không kết luận chỉ từ Big-O. Điểm hòa vốn phụ thuộc **hằng số**, N, Q, phân bố, môi trường và chi phí duy trì.

## 6. Thay layout nhưng giữ nguyên thuật toán: chiếu SoA và vẫn quét

Ta chuyển phần nóng của mỗi reading thành ba cột:

~~~ts
type HotColumns = Readonly<{
  sensorIds: Uint32Array;
  valuesC: Float64Array;
  valid: Uint8Array;
}>;

function toHotColumns(rows: readonly Reading[]): HotColumns {
  const n = rows.length;
  const sensorIds = new Uint32Array(n);
  const valuesC = new Float64Array(n);
  const valid = new Uint8Array(n);

  for (let i = 0; i < n; i++) {
    const r = rows[i]!;

    if (!Number.isSafeInteger(r.sensorId) ||
        r.sensorId < 1 || r.sensorId > 0xffff_ffff) {
      throw new Error("sensorId không thuộc uint32 dương");
    }
    if (!Number.isFinite(r.valueC) ||
        typeof r.valid !== "boolean") {
      throw new Error("reading không hợp lệ");
    }

    sensorIds[i] = r.sensorId;
    valuesC[i] = r.valueC;
    valid[i] = r.valid ? 1 : 0;
  }

  return { sensorIds, valuesC, valid };
}

function scanSoA(cols: HotColumns, targetId: number): number {
  const { sensorIds, valuesC, valid } = cols;

  if (sensorIds.length !== valuesC.length ||
      sensorIds.length !== valid.length) {
    throw new Error("Các cột không cùng số phần tử");
  }

  let sum = 0;
  for (let i = 0; i < sensorIds.length; i++) {
    if (valid[i] === 1 && sensorIds[i] === targetId) {
      sum += valuesC[i]!;
    }
  }
  return sum;
}

const tinyColumns = toHotColumns(tiny);
console.log(scanSoA(tinyColumns, 1)); // 35
~~~

**NQ vẫn là NQ.** Mỗi query vẫn kiểm tra tất cả N vị trí. Điều được thay là cách lưu `sensorId, valueC, valid` và việc không chạm tới `label/debugNote`.

Payload ba cột, chưa tính object/backing-store overhead:

\[
W_{\text{SoA,hot}} = N(4+8+1)=13N\ \text{byte}.
\]

Với `N=1.000.000`, payload là **13.000.000 byte ≈ 12,40 MiB**. Nhưng đừng lấy số đó so thẳng với một kích thước AoS “tự đoán”: object layout, hidden class, pointer compression, alignment và GC phụ thuộc JavaScript engine. Và `valid[i]`, `sensorIds[i]`, `valuesC[i]` nằm trong **ba buffer riêng**, không nhất thiết một cache line chứa đủ ba field của cùng reading.

### Ý nghĩa của phép chiếu

- Các cột có cùng **chỉ số i** phải đại diện cho **cùng reading**.
- Nếu sắp `sensorIds` mà không sắp `valuesC/valid` theo cùng phép hoán vị, kết quả sai dù code rất nhanh.
- `Readonly<HotColumns>` không khóa được việc sửa phần tử của `TypedArray`; cần **owner, snapshot, hoặc đồng bộ**.
- `toHotColumns` cấp phát/copy, là **chi phí thực**; không được bỏ ra ngoài phép đo end-to-end khi dữ liệu chỉ dùng một lần.
- Vì `valueC` trong ví dụ là `number`, `Float64Array` giữ cùng độ chính xác nhị phân; nếu dữ liệu ban đầu dùng `BigInt`, ép sang float có thể làm mất chính xác.

## 7. Kết hợp hai chiều: index trên SoA

Ta có thể xây cùng loại index từ dữ liệu cột:

~~~ts
function buildIndexSoA(cols: HotColumns): ReadonlyMap<number, number> {
  const { sensorIds, valuesC, valid } = cols;

  if (sensorIds.length !== valuesC.length ||
      sensorIds.length !== valid.length) {
    throw new Error("Các cột không cùng số phần tử");
  }

  const sums = new Map<number, number>();

  for (let i = 0; i < sensorIds.length; i++) {
    if (valid[i] !== 1) continue;
    const id = sensorIds[i]!;
    sums.set(id, (sums.get(id) ?? 0) + valuesC[i]!);
  }
  return sums;
}

const tinySoAIndex = buildIndexSoA(tinyColumns);
console.log(fromIndex(tinySoAIndex, 1)); // 35
~~~

Giờ ta có **bốn phương án**, mỗi phương án trả cùng câu trả lời:

| | **Thuật toán scan** | **Thuật toán index** |
| --- | --- | --- |
| **AoS** | Quét `Reading[]` mỗi query | Dựng `Map` từ `Reading[]`, tra cứu |
| **SoA** | Chiếu cột, quét typed arrays mỗi query | Chiếu cột, dựng `Map` từ cột, tra cứu |

Ma trận này quan trọng hơn một so sánh “vòng lặp object cũ” với “index trên mảng cột mới”, vì trường hợp sau **đồng thời thay hai nguyên nhân**.

Các dự đoán cần kiểm chứng:

1. Giữ AoS, chuyển scan→index: nếu Q lớn và dữ liệu được dùng lại, tổng số lượt kiểm tra giảm rất mạnh.
2. Giữ scan, chuyển AoS→SoA: độ phức tạp không đổi, có thể có tăng tốc theo **hằng số/locality** nhưng phải bù `T_project`.
3. Giữ index, chuyển AoS→SoA: query phần lớn là `Map.get` ở cả hai; lợi ích layout nếu có chủ yếu tại pha **build index**, không nhất thiết ở query.
4. Khi Q nhỏ hoặc snapshot sống ngắn, **scan AoS** có thể là lựa chọn tốt nhất cả về độ đơn giản lẫn hiệu năng toàn hệ thống.

## 8. Phân tích lý thuyết trước khi đo

Đặt:

- `c_A`: chi phí trung bình xét một reading trên AoS.
- `c_S`: chi phí trung bình xét một phần tử trên SoA.
- `p_S`: chi phí trung bình chiếu một reading sang SoA.
- `b_A, b_S`: chi phí trung bình cập nhật index cho mỗi reading theo layout.
- `h`: chi phí một lookup trong index.
- `N`: số reading, `Q`: số query trong một snapshot.

Một **mô hình chi phí minh họa**, không phải phương trình thời gian chính xác:

\[
\begin{aligned}
T_{\text{scan,AoS}} &\approx QNc_A,\\
T_{\text{scan,SoA}} &\approx Np_S+QNc_S,\\
T_{\text{index,AoS}} &\approx Nb_A+Qh,\\
T_{\text{index,SoA}} &\approx Np_S+Nb_S+Qh.
\end{aligned}
\]

Giả sử `c_A>c_S` và các chi phí khác giữ nguyên, SoA scan chỉ có thể hoàn vốn nếu:

\[
Q > \frac{p_S}{c_A-c_S}.
\]

Tỷ số chỉ có nghĩa khi các đại lượng được đo trên **cùng workload và môi trường**. Nếu `c_A\le c_S`, không có Q dương nào làm SoA nhanh hơn theo mô hình này, dù layout có thể có lợi cho một workload khác.

Với index AoS:

\[
QNc_A > Nb_A+Qh
\quad\Rightarrow\quad
Q > \frac{Nb_A}{Nc_A-h},
\]

khi `Nc_A>h`. Đây là một ngưỡng hoàn vốn **ước lượng**; Map allocation, GC, cache, sự phụ thuộc theo N và các hằng số không thực sự bất biến có thể làm ngưỡng thay đổi.

### Big-O và byte không thay thế nhau

| Phương án | Thời gian gần đúng | Bộ nhớ dẫn xuất | Công việc khi nguồn thay đổi |
| --- | --- | --- | --- |
| AoS scan | `O(NQ)` | Gần `O(1)` cho tổng | Không có index để rebuild |
| SoA scan | `O(N+NQ)` | `O(N)` cho typed columns | Phải refresh hoặc dựng lại projection |
| AoS index | `O(N+Q)` trung bình | `O(S)` cho Map | Cập nhật/rebuild theo revision |
| SoA index | `O(N+N+Q)` trung bình | `O(N+S)` | Refresh columns và index |

Số **Q**, tỷ lệ dữ liệu mới và mẫu truy cập quyết định bài toán. Nếu `Q=1`, độ phức tạp của AoS scan đã là `O(N)` như lúc dựng index; Map có thể chỉ làm tăng hằng số. Nếu `Q=10.000` trên snapshot đứng yên, index có lợi thế cấu trúc rõ ràng.

## 9. Quy tắc suy luận từ N và Q

Đặt hai phép thí nghiệm riêng:

- **Giữ N, tăng Q** từ 1 → 8 → 128 → 2.048. Nếu scan tăng gần theo Q, còn index có phần chuẩn bị cố định và query tăng nhỏ, đây là bằng chứng cho **lặp công việc thuật toán**.
- **Giữ Q, tăng N** từ vài nghìn tới vài trăm nghìn. Nếu thời gian scan/index-build trên mỗi reading đổi theo kích thước working set, có thể có tác động **layout/cache/TLB**, nhưng cũng cần xem runtime, GC, Map growth và phân bố dữ liệu.

Nếu chỉ tăng N **và** Q cùng lúc, thời gian có thể tăng bậc hai ngay cả khi CPU cache vẫn hoạt động như trước. Không được dùng một biểu đồ theo “kích thước dữ liệu” mà không kiểm soát Q để quy kết cho cache.

### Tách số phần tử, byte và phân bố

Giữ rõ những tham số:

| Tham số | Ví dụ mức thử | Lý do |
| --- | --- | --- |
| N | 4.096; 32.768; 131.072 | Size sweep |
| Q | 8; 128 | Phân biệt quét lặp và prep index |
| S (số cảm biến) | 16; 256; xấp xỉ N | Kích thước Map và selectivity |
| p (tỷ lệ valid) | 10%, 75%, 99% | Branch behavior, số phép cộng |
| Thứ tự | Theo sensor; xen kẽ; ngẫu nhiên | Locality và branch |
| Metadata cold | Ngắn; dài; có/không | Object footprint/GC |
| K (tái sử dụng snapshot) | 1; 10; 100 batch query | Hoàn vốn prep |
| Runtime | Cùng Node version và flags | Tránh chênh lệch JIT/GC |

**Phải giữ cấu trúc input tương đương** khi so AoS và SoA. Nếu SoA đã lọc bỏ invalid reading nhưng AoS không lọc, sự khác biệt còn bao gồm **giảm số phần tử N**, không chỉ layout; hãy công bố rõ đó là một **tối ưu khác**.

## 10. Kiểm tra đúng trước khi đo nhanh

Không benchmark hai triển khai cho **hai câu trả lời khác nhau**.

Một helper kiểm tra miền trong ví dụ:

~~~ts
function checkReadings(readings: readonly Reading[]): void {
  for (const r of readings) {
    if (!Number.isSafeInteger(r.sensorId) ||
        r.sensorId <= 0 || r.sensorId > 0xffff_ffff) {
      throw new Error("sensorId sai miền");
    }
    if (!Number.isFinite(r.valueC) ||
        typeof r.valid !== "boolean") {
      throw new Error("valueC/valid sai miền");
    }
  }
}

function assertSame(
  expected: readonly number[],
  actual: readonly number[],
  name: string
): void {
  if (expected.length !== actual.length) {
    throw new Error(name + ": khác số câu trả lời");
  }
  for (let i = 0; i < expected.length; i++) {
    if (!Object.is(expected[i], actual[i])) {
      throw new Error(name + ": sai ở query " + i);
    }
  }
}
~~~

**Giới hạn của `Object.is`:** nó phân biệt `-0` và `0`, trong khi `===` thì không; giá trị mẫu phát sinh ở benchmark phía sau là **số nguyên nhỏ** và tổng trong miền an toàn, nên kết quả không đổi do thứ tự làm tròn. Nếu dữ liệu đo thực là số thực bất kỳ, có thể cần so với dung sai và quy tắc cộng chính xác (`Kahan`, thứ tự ổn định, đơn vị), thay vì tuyên bố hai kết quả luôn giống bit. Chính sách so sánh phải thuộc **hợp đồng ngữ nghĩa**, không được nới lỏng tùy tiện để một phép tối ưu sai vẫn PASS.

### Test bất biến quan trọng

~~~ts
const expected = [35, -5, 0];
const queryIds = [1, 2, 999];

assertSame(expected, queryIds.map(id => scanAoS(tiny, id)), "AoS scan");
assertSame(expected, queryIds.map(id => scanSoA(tinyColumns, id)), "SoA scan");
assertSame(expected, queryIds.map(id => fromIndex(tinyIndex, id)), "AoS index");
assertSame(expected, queryIds.map(id => fromIndex(tinySoAIndex, id)), "SoA index");
~~~

Ngoài kết quả số, phải kiểm tra rằng **source snapshot không bị sửa**, các cột cùng chiều dài/slot, index tương ứng đúng revision, không query nào bị bỏ qua và kết quả vắng cảm biến đúng bằng 0.

## 11. Đặt câu hỏi đúng trước khi bật profiler

Một profiler rất hữu ích nhưng không thay thế việc lập bảng truy cập và đếm công việc.

~~~mermaid
flowchart TD
    A["Request chậm"] --> B{"CPU đang làm việc hay chờ?"}
    B -->|"CPU lớn"| C["CPU flame graph + đếm thao tác"]
    B -->|"Chờ"| D["Trace I/O, queue, lock, DB, network"]
    C --> E{"Có vòng lặp lặp lại theo Q?"}
    E -->|"Có"| F["Thử index/precompute; giữ AoS"]
    E -->|"Không rõ"| G["Size sweep + layout/branch/GC"]
    G --> H{"Nút thắt locality/bytes?"}
    H -->|"Có bằng chứng"| I["Thử SoA/hot-cold; giữ thuật toán"]
    H -->|"Không"| J["Kiểm tra JIT/alloc/contention và giả thuyết khác"]
    F --> K["Đối chiếu correctness + end-to-end"]
    I --> K
    D --> K
~~~

**CPU flame graph** biểu diễn mẫu thời gian CPU theo stack, giúp biết phần nào chiếm CPU. Nhưng nó không tự nói một phép load có trượt cache hay một vòng lặp có độ phức tạp chưa phù hợp. Muốn phân biệt, kết hợp **số lần gọi/query**, **số vòng lặp**, **allocation** và **memory counters**.

Ở phần sau ta xây một mini-lab Node có bốn phương án cùng input/output, rồi diễn giải kết quả theo từng pha thay vì chỉ báo một con số “nhanh hơn X lần”.

## 12. Mini-lab chạy được: bốn phương án, cùng một phép tính

Các đoạn TypeScript ở mục 4–7 trình bày cấu trúc miền và từng hàm. Để người học có thể chạy một thí nghiệm mà **không cần build TypeScript**, đoạn sau là file **JavaScript ESM** tự chứa `diagnose.mjs` cho Node.js hiện đại. Nó triển khai lại cùng bốn phương án theo một hợp đồng duy nhất.

Điểm chủ đích:

- `N` và `Q` được thay độc lập theo một ma trận kích cỡ.
- Mỗi reading có metadata `label/debugNote` nhưng phép query chỉ dùng ba trường nóng.
- Sinh dữ liệu có giá trị **số nguyên nhỏ**; phép tổng trong bài không vượt giới hạn an toàn của JavaScript `number`.
- Bộ query có cả ID tồn tại và ID vắng mặt.
- Các pha **chiếu cột**, **dựng index**, **chạy query** được đo riêng.
- Kết quả cả bốn phương án phải bằng tham chiếu **từng query**, không chỉ bằng một checksum tổng bị triệt tiêu.
- Một vòng đo đầu chỉ để warm-up. Báo cáo median của các vòng tiếp theo.
- Không khẳng định kết quả sẽ có thứ hạng nhất định; **chưa chạy benchmark trong bài**.

### Mã hoàn chỉnh: `diagnose.mjs`

~~~js
import { performance } from "node:perf_hooks";

const SIZES = [4096, 32768, 131072];
const QUERY_COUNTS = [8, 128];
const SENSOR_COUNT = 256;
const TRIALS = 5;

function generateReadings(n) {
  return Array.from({ length: n }, (_, i) => ({
    sensorId: (i % SENSOR_COUNT) + 1,
    valueC: (i % 23) - 11,       // Số nguyên nhỏ, tổng chính xác.
    valid: (i % 4) !== 0,
    label: "sensor-label",
    debugNote: "cold diagnostic metadata",
  }));
}

function generateQueries(q) {
  return Array.from({ length: q }, (_, i) =>
    i % 17 === 0 ? 999999 : ((i * 73) % SENSOR_COUNT) + 1
  );
}

function validateRows(rows) {
  for (const row of rows) {
    if (
      !Number.isSafeInteger(row.sensorId) ||
      row.sensorId < 1 || row.sensorId > 0xffff_ffff ||
      !Number.isFinite(row.valueC) ||
      typeof row.valid !== "boolean"
    ) {
      throw new Error("Input không hợp lệ");
    }
  }
}

function projectSoA(rows) {
  const n = rows.length;
  const ids = new Uint32Array(n);
  const values = new Float64Array(n);
  const valid = new Uint8Array(n);

  for (let i = 0; i < n; i++) {
    const r = rows[i];
    ids[i] = r.sensorId;
    values[i] = r.valueC;
    valid[i] = r.valid ? 1 : 0;
  }
  return { ids, values, valid };
}

function scanAoS(rows, id) {
  let sum = 0;
  for (const r of rows) {
    if (r.valid && r.sensorId === id) {
      sum += r.valueC;
    }
  }
  return sum;
}

function scanSoA(cols, id) {
  const { ids, values, valid } = cols;
  if (ids.length !== values.length || ids.length !== valid.length) {
    throw new Error("Các cột lệch chiều dài");
  }
  let sum = 0;
  for (let i = 0; i < ids.length; i++) {
    if (valid[i] === 1 && ids[i] === id) {
      sum += values[i];
    }
  }
  return sum;
}

function indexAoS(rows) {
  const totals = new Map();
  for (const r of rows) {
    if (!r.valid) continue;
    totals.set(r.sensorId, (totals.get(r.sensorId) ?? 0) + r.valueC);
  }
  return totals;
}

function indexSoA(cols) {
  const { ids, values, valid } = cols;
  const totals = new Map();
  for (let i = 0; i < ids.length; i++) {
    if (valid[i] !== 1) continue;
    const id = ids[i];
    totals.set(id, (totals.get(id) ?? 0) + values[i]);
  }
  return totals;
}

function answer(queries, lookup) {
  return queries.map(id => lookup(id));
}

function timed(fn) {
  const start = performance.now();
  const value = fn();
  return { value, ms: performance.now() - start };
}

function equalResults(expected, actual, label) {
  if (expected.length !== actual.length) {
    throw new Error(label + ": sai số lượng query");
  }
  for (let i = 0; i < expected.length; i++) {
    if (!Object.is(expected[i], actual[i])) {
      throw new Error(label + ": sai ở vị trí " + i);
    }
  }
}

function median(values) {
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.floor(sorted.length / 2)];
}

function trial(rows, queries) {
  // Dữ liệu AoS đã được tạo ngoài thời gian đo.
  const project = timed(() => projectSoA(rows));
  const buildA = timed(() => indexAoS(rows));
  const buildS = timed(() => indexSoA(project.value));

  const queryA = timed(() =>
    answer(queries, id => scanAoS(rows, id))
  );
  const queryS = timed(() =>
    answer(queries, id => scanSoA(project.value, id))
  );
  const lookupA = timed(() =>
    answer(queries, id => buildA.value.get(id) ?? 0)
  );
  const lookupS = timed(() =>
    answer(queries, id => buildS.value.get(id) ?? 0)
  );

  // Ở ngoài vùng thời gian: kiểm tra từng kết quả.
  equalResults(queryA.value, queryS.value, "SoA scan");
  equalResults(queryA.value, lookupA.value, "AoS index");
  equalResults(queryA.value, lookupS.value, "SoA index");

  return {
    projectMs: project.ms,
    buildAoSMs: buildA.ms,
    buildSoAMs: buildS.ms,
    scanAoSMs: queryA.ms,
    scanSoAMs: queryS.ms,
    lookupAoSMs: lookupA.ms,
    lookupSoAMs: lookupS.ms,
    endAoSMs: queryA.ms,
    endSoAScanMs: project.ms + queryS.ms,
    endAoSIndexMs: buildA.ms + lookupA.ms,
    endSoAIndexMs: project.ms + buildS.ms + lookupS.ms,
  };
}

// Kiểm tra oracle độc lập trước khi benchmark lớn.
const tiny = [
  { sensorId: 1, valueC: 20, valid: true },
  { sensorId: 1, valueC: 99, valid: false },
  { sensorId: 2, valueC: -5, valid: true },
  { sensorId: 1, valueC: 15, valid: true },
];
equalResults(
  [35, -5, 0],
  answer([1, 2, 999], id => scanAoS(tiny, id)),
  "oracle tính tay"
);

for (const n of SIZES) {
  const rows = generateReadings(n);
  validateRows(rows);

  for (const q of QUERY_COUNTS) {
    const queries = generateQueries(q);
    trial(rows, queries); // Warm-up, không ghi vào kết quả.

    const observations = [];
    for (let k = 0; k < TRIALS; k++) {
      observations.push(trial(rows, queries));
    }

    const metrics = Object.keys(observations[0]);
    const report = { n, q };
    for (const key of metrics) {
      report[key] = median(observations.map(item => item[key]));
    }
    console.log(report);
  }
}
~~~

Chạy bằng Node trong môi trường phù hợp:

~~~text
node diagnose.mjs
~~~

**Không chỉnh thời gian thử cho đến khi một phương án chắc chắn chiến thắng.** Hãy chạy nhiều process/đổi thứ tự phương án và ghi seed cùng cấu hình máy trước khi rút kết luận.

### Phương pháp tính end-to-end trong mini-lab

| Phương án | Gồm các pha |
| --- | --- |
| **AoS scan** | `scanAoSMs` |
| **SoA scan** | `projectMs + scanSoAMs` |
| **AoS index** | `buildAoSMs + lookupAoSMs` |
| **SoA index** | `projectMs + buildSoAMs + lookupSoAMs` |

Các tổng trong mã là một phép **phân rã thời gian tại cùng một trial**, không phải wall-clock chính xác khi thực thi pipeline bất đồng bộ hoặc nhiều worker đồng thời. Khi báo median, tính median từng metric rồi cộng **không nhất thiết bằng median tổng**; để báo median end-to-end chính xác, dùng chính các trường `end...Ms` đã tính cho từng trial.

**Quan trọng về công bằng:** cả bốn đường đều nhận cùng rows và queries. `projectSoA` cấp phát buffer mới trong mỗi trial; cả hai index cũng được dựng lại trong mỗi trial. Điều này mô tả **một snapshot mới / một batch query**. Nếu thực tế projection và index được giữ qua nhiều batch, cần đo mô hình khác: **dựng một lần rồi tái sử dụng K batch**, với chi phí invalidation/refresh tương ứng.

### Những hạn chế chủ ý của mini-lab

- Nó dùng **một process** và chạy các phương án theo thứ tự cố định trong từng trial. Cache/JIT/cấu hình CPU có thể ưu ái phương án chạy sau; hãy **đảo thứ tự** trong phép đo nghiêm túc.
- `Array.from` và metadata được dựng ngoài thời gian mỗi trial; kết quả không tính ingest/parse/source allocation. Muốn đo từ đầu tới cuối request thật, phải cộng chúng vào.
- Thứ tự sensorId được tạo tuần hoàn; valid có mẫu đều đặn. Đây là workload cố định để học cách suy luận, **không đại diện** mọi phân bố thực. Hãy thử xáo trộn nguồn, nhiều ít key, valid sparse/dense.
- Bốn phép `answer` tạo mảng kết quả Q phần tử; đó là output cần có ở mọi phương án. Validation sau query không nằm trong timed region, nhưng validation là yêu cầu correctness chung.
- Thời gian đo `Map.get` cho Q rất nhỏ có thể ở mức nhiễu đồng hồ; nên tăng số lần lặp bên ngoài mà **không đổi output/khối lượng được báo cáo**, hoặc dùng công cụ benchmarking chuyên biệt.
- `Uint8Array` và `Float64Array` có overhead cấp phát và nguồn AoS vẫn còn sống, vì vậy peak RAM tăng. Mức RAM không thể suy chỉ từ `13N` byte.
- So sánh số thực bằng `Object.is` chỉ thích hợp vì dữ liệu sinh là **số nguyên có tổng nhỏ, cộng theo thứ tự ổn định**. Không dùng điều này làm quy tắc tổng quát cho số đo floating point tùy ý.

## 13. Cách đọc kết quả 2×2: phép thay đổi nào đã tác động?

Một bảng phân tích nên tập trung vào **chênh lệch có kiểm soát**, không chỉ xếp hạng bốn tổng thời gian.

| So sánh | Giữ nguyên | Điều thay đổi | Câu hỏi |
| --- | --- | --- | --- |
| AoS scan ↔ AoS index | Layout AoS | Scan lặp Q lần ↔ build + lookup | Có lặp công việc thuật toán không? |
| SoA scan ↔ SoA index | Layout SoA | Scan lặp Q lần ↔ build + lookup | Kết luận về thuật toán có lặp lại không? |
| AoS scan ↔ SoA scan | Thuật toán `O(NQ)` | Object ↔ typed columns | Có lợi locality đủ trả `T_project` không? |
| AoS index ↔ SoA index | Thuật toán build + lookup | Dữ liệu nguồn của build | Có lợi khi xây index không? |

**Ví dụ suy luận không dựa trên số liệu bịa:**

1. Nếu khi `Q` tăng từ 8 lên 128, scan cần thêm khoảng 16 lần số lượt xét reading, còn phần build index không đổi, đó là dấu hiệu mạnh về **chi phí lặp việc**. Thời gian có thể không tăng đúng 16 lần vì cache, JIT và fixed overhead.
2. Nếu `Q=8`, SoA scan có queryMs thấp hơn nhưng `projectMs` lớn hơn phần tiết kiệm, phương án **AoS scan toàn pipeline** vẫn có thể thắng.
3. Nếu `Q=128`, AoS index đã cho queryMs rất nhỏ, giảm `scanSoAMs` không còn ảnh hưởng đến đường query của index. Việc thêm SoA chỉ đáng làm nếu build/projection có lợi ở **nhiều hệ thống sử dụng lại** hoặc các phép tính khác.
4. Nếu tăng N làm `ns/element` của **cùng phép quét** đổi đột ngột, đó có thể liên quan memory hierarchy; phải kiểm tra thêm phân bố, allocations và counters.
5. Nếu cả AoS và SoA đều chậm bất thường ở một N, xem khả năng **GC, tần số CPU, scheduling, thuật toán Map resize hoặc pressure của hệ thống** thay vì tự kết luận layout.

### Các tương tác quan trọng

Không phải tác động của layout và thuật toán có thể cộng độc lập như hai con số phần trăm cố định. Ví dụ:

- SoA có thể tăng tốc **scan**, nhưng gần như không đổi latency `Map.get`.
- Index có thể giảm số phần tử được chạm lúc query từ N xuống gần 1 entry, khiến locality của nguồn không còn là nút thắt của query.
- Map chiếm RAM và có pattern truy cập rải rác; nếu `S` rất lớn, index có thể gặp cache/TLB miss riêng.
- Dữ liệu cực nhỏ có thể fit cache ở cả hai layout, làm overhead projection/Map chiếm ưu thế.

Đó là lý do thiết kế **factorial** tốt hơn việc lần lượt thêm nhiều tối ưu rồi đo “bản cuối cùng nhanh hơn bản đầu”.

## 14. CPU profiler, tracing và allocation profiler: xem đúng nơi tốn thời gian

Trước khi thử SoA hoặc index trên code thực, cần thu bằng chứng phần nào đang chiếm thời gian.

### CPU-bound và waiting không giống nhau

Một request mất 300 ms có thể bao gồm:

~~~text
Network/DB waiting:       220 ms
JSON decode + validation:  30 ms
Build index:               20 ms
Query compute:             10 ms
Serialization + other:     20 ms
~~~

**Các số trên chỉ là ví dụ phân rã giả định.** Nếu tối ưu query compute nhanh gấp hai, tổng request lý thuyết chỉ giảm 5 ms, từ 300 xuống 295 ms, nếu các chi phí khác không đổi. Đây là ứng dụng tư duy **Amdahl's law**: tốc độ toàn hệ bị giới hạn bởi phần **không được tăng tốc**.

Nếu `f` là tỷ lệ thời gian của phần cần tối ưu và `s` là hệ số tăng tốc của phần ấy:

\[
\text{Speedup}_{\text{overall}}
\approx
\frac{1}{(1-f)+f/s}.
\]

Với `f=10/300` và `s=2`, speedup tổng chỉ khoảng `1,017` lần. Cải thiện **vòng nóng** không mặc nhiên tạo cải thiện có ý nghĩa cho request.

### Công cụ và câu hỏi

| Công cụ/kỹ thuật | Hỏi được điều gì? | Giới hạn |
| --- | --- | --- |
| Request tracing/span timing | Mất thời gian ở parse, DB, queue, build, query hay response? | Timer đo chồng lấn async cần hiểu đúng |
| CPU sampling profiler/flame graph | Hàm/vòng nào chiếm CPU khi chương trình đang chạy? | Không tự phân biệt cache miss với instruction count |
| Allocation profiler | Object/buffer tạm được tạo ở đâu, GC có tăng? | Profiler thêm overhead |
| JMH cho Java hot loop | Thời gian microbenchmark có warm-up/fork | Không thay thế latency production |
| JFR/JVM profiler | Allocation, GC, thread states và nhiều sự kiện runtime | Cần cấu hình và diễn giải thích hợp |
| Linux `perf` / CPU PMU | Misses, cycles, instructions, cache/TLB events khi được hỗ trợ | Counter không đồng nhất giữa CPU/ảo hóa |
| DB `EXPLAIN` / slow query tracing | Có scan bảng, JOIN, sort hay wait DB? | Phụ thuộc DB statistics/isolation |
| Heap/RSS monitor | Peak memory khi giữ đồng thời AoS + SoA + index | `heapUsed` của Node không bằng tổng process memory |

Khi đề xuất “bottleneck là cache”, tốt hơn nên có **cả CPU profiler và counter/bằng chứng layout**. Nếu CPU thấp và trace cho thấy chờ database, chuyển `Reading[]` sang `Float64Array` trong một hàm chỉ chiếm 1% thời gian gần như không thể chữa nguyên nhân chính.

### Dấu hiệu do GC và allocation

Nếu tạo `new Map` hoặc `new Float64Array` ở mỗi request:

- Memory live có thể tăng khi nhiều request cùng lúc.
- Allocation throughput có thể tăng dù mỗi lần query nhanh.
- GC pauses hoặc RSS có thể gây tail latency.
- Pooling/ghi đè buffer có thể giảm allocation, nhưng phải bảo vệ ownership.

**Không nên tối ưu GC bằng cách chia sẻ một typed buffer mutable không có snapshot** giữa worker; kết quả sai không được bù bởi giảm pause.

## 15. Khi nào bằng chứng ủng hộ nút thắt bố trí dữ liệu?

Sau khi loại trừ việc quét thừa, hãy kiểm tra:

**1. Working set theo byte.** Tính dữ liệu được chạm trong vòng nóng, không lấy toàn bộ heap. Với 3 typed columns trong ví dụ, payload khoảng `13N` byte. Với object AoS, **đo/quan sát thực tế**, không bịa kích thước object cố định.

**2. Size sweep.** Giữ thuật toán quét, tăng `N` trong khi cố định tỷ lệ valid, số key và `Q`. Vẽ `ns/reading` hoặc `ns/query` đã chuẩn hóa. Vùng chuyển tiếp lặp lại có thể gợi ý cache/TLB/bandwidth.

**3. Thay pattern truy cập.** Quét tuần tự, duyệt thứ tự ngẫu nhiên, stride, pointer chase (nếu phù hợp). Sequential thường thiên về thông lượng; dependent chase thiên về latency. Tránh so các phép làm **số việc khác nhau**.

**4. Counters.** Nếu có công cụ, kiểm tra cache misses, LLC, dTLB, memory stalls, bandwidth. Tên và ý nghĩa counter phụ thuộc CPU; không có “tỷ lệ miss hoàn hảo” áp dụng mọi hệ.

**5. Kiểm tra branch.** SoA có thể thay chi phí branch prediction; valid sparse/dense ảnh hưởng số phép cộng và đường truy cập. Nếu SoA và AoS khác về cách lọc hoặc số field được đọc, ghi rõ đó không chỉ là layout.

**6. Cân nhắc cold fields.** Khi metadata lạnh không được truy cập trong vòng nóng, tách nó khỏi hot columns là một giả thuyết locality có cơ sở. Nhưng khi UI cần metadata ngay sau mỗi tick, phải đo thêm chi phí lookup/ghép kết quả.

Một bằng chứng khá thuyết phục là: **cùng thuật toán, cùng input, output đúng**, thay layout có lợi qua nhiều lần chạy; cải thiện liên hệ được với việc giảm bytes/indirection/cache stalls và không bị chi phí projection phá ở pipeline thực.

### Cache line, TLB và xung đột có thể tạo điểm gãy

Một đường cong tăng tại 512 KiB **không chứng minh** cache L2 đúng 512 KiB. TLB page walks, cache associativity, memory prefetcher, NUMA, JIT tiering hoặc CPU throttling cũng có thể đổi theo N. Cần thử nhiều kích thước gần điểm gãy, chạy lại với các seed/offset và kiểm tra counters nếu có.

## 16. Khi nào bằng chứng ủng hộ nút thắt thuật toán?

Các tín hiệu thường mạnh hơn một câu nói “CPU cache chậm”:

- **Đếm thao tác:** 1.000 query × 1.000.000 reading nghĩa khoảng 1 tỷ lần xét reading nếu mỗi query quét hết. Điều này đúng bất kể layout.
- **Tăng Q:** runtime scan tăng theo Q ở N cố định, trong khi build index gần cố định.
- **Tăng N:** nếu có sort/map/join hay vòng lặp lồng nhau, đo số lần gọi; không chỉ nhìn thời gian.
- **Phân bố:** khi tất cả query hỏi cùng sensorId, cache kết quả cũng có thể hiệu quả; nhưng phải bảo vệ invalidation theo revision.
- **Query cần nhiều khóa:** index theo sensorId có thể giúp, nhưng nếu query lọc theo thời gian nữa thì cần range index, prefix sums hoặc bảng tổng có định nghĩa khác.
- **Chi phí update:** nếu mỗi reading mới làm phải xây lại toàn bộ index, mô hình `O(N+Q)` cho snapshot cũ không nói hết chi phí streaming.

### Chỉ mục không phải luôn là Map

| Dạng yêu cầu | Cấu trúc thuật toán đáng thử | Điều phải bảo vệ |
| --- | --- | --- |
| Tổng theo sensorId trên snapshot | Hash map preaggregation | Version và dữ liệu mới |
| Truy vấn một khóa đơn theo ID | Map/dictionary | Memory, quyền truy cập và lifetime |
| Truy vấn đoạn theo thời gian | Sorted array, binary search, prefix sums | Sortedness, phạm vi, thay đổi nguồn |
| Top K | Heap/select thay vì sort toàn bộ | Định nghĩa tie và thứ tự ổn định |
| Nối dữ liệu theo khóa | Hash join hoặc sort-merge join | Khóa, duplicates, NULL và cardinality |
| Lọc các giá trị valid dùng lặp lại | Compact selection/index array | Chi phí build, snapshot và thứ tự |
| Truy vấn tổng của mọi cảm biến | Một lần group/reduce | Kiểu số, duplicate và điều kiện filter |

Đổi từ hai vòng lặp lồng nhau `O(NM)` sang hash join trung bình gần `O(N+M)` có thể là biện pháp lớn hơn thay AoS thành SoA nhưng giữ nested loop. Ngược lại, hash join với bảng quá lớn có thể tạo pressure cache/GC và không phải lúc nào cũng thắng một merge join trên dữ liệu đã sắp.

## 17. Một phép thử nữa: thêm hoặc bớt công việc có kiểm soát

Để tách hai loại chi phí, đôi khi thử **giữ output đúng nhưng làm đường dữ liệu khác**:

### Giữ thuật toán, đổi layout

Thử `scanAoS` và `scanSoA` với cùng N/Q, cùng tỷ lệ valid và cùng query. Khi đo tổng thời gian trên snapshot mới, tính cả projection. Nếu chỉ muốn đo vòng quét steady-state, có thể tạo SoA **một lần trước benchmark**, nhưng phải ghi rõ không tính chi phí chuẩn bị.

### Giữ layout, đổi thuật toán

Thử `scanAoS` và `indexAoS` trên chính `Reading[]`. Thay `Q` nhưng giữ N và dữ liệu; nếu index thắng khi Q lớn còn scan thắng khi Q nhỏ, đó là **điểm hòa vốn có thể đo**.

### Giữ N, đổi số key S

Khi S tăng từ vài chục tới gần N, index Map có nhiều entry hơn. Memory footprint, hashing và cache locality của index thay đổi; nếu trước đó index rất nhanh mà sau này chậm, có thể chính **read model của thuật toán mới** trở thành nguồn pressure bộ nhớ.

### Giữ Q, đổi tỷ lệ valid p

Nếu p nhỏ, vòng scan vẫn xét N reading nhưng ít phép cộng hơn. Nếu chỉ index **valid readings**, chi phí lưu Map có thể giảm. Đồng thời branch prediction có thể tốt hoặc xấu hơn tùy pattern; không chỉ tỷ lệ mà **thứ tự valid/invalid** cũng quan trọng.

### Đổi số lần dùng lại projection

Với `K` batch query trên cùng snapshot:

\[
T_{\text{scan,SoA}} \approx
T_{\text{project}} + K T_{\text{scanQueries,SoA}},
\]

\[
T_{\text{index,AoS}} \approx
T_{\text{indexBuild}} + K T_{\text{lookupQueries}}.
\]

Với K lớn, chi phí chuẩn bị được chia cho nhiều batch; với K=1, nó có thể quyết định phương án thắng. Nếu snapshot thay đổi giữa mỗi batch, phép tính dùng lại không còn hợp lệ mà không có cơ chế refresh.

## 18. Quyền sở hữu và nhất quán: nhanh hơn nhưng stale là sai

Trong một hệ thực, reading có thể tiếp tục được nhận trong lúc request chạy. Một index đã được dựng khi `revision = 12` không nên được trả như thể chứa dữ liệu mới ở `revision = 13`.

Một hợp đồng dữ liệu phù hợp:

~~~ts
type ReadingSnapshot = Readonly<{
  revision: number;
  readings: readonly Reading[];
}>;

type IndexedSums = Readonly<{
  revision: number;
  sums: ReadonlyMap<number, number>;
}>;

function buildForSnapshot(snapshot: ReadingSnapshot): IndexedSums {
  return {
    revision: snapshot.revision,
    sums: buildIndexAoS(snapshot.readings),
  };
}

function requireIndexCurrent(
  snapshot: ReadingSnapshot,
  index: IndexedSums
): void {
  if (snapshot.revision !== index.revision) {
    throw new Error("STALE_INDEX");
  }
}
~~~

**Caveat:** so revision chỉ hữu ích nếu writer **thực sự tăng revision nguyên tử** cho mọi thay đổi ảnh hưởng phép tổng. `ReadonlyMap` không ngăn việc sửa `Map` gốc thông qua một alias; trong hệ có nhiều owner, cần thiết kế API chỉ đọc có giới hạn, snapshot bất biến, copy-on-write hoặc quy tắc quyền ghi rõ ràng.

### Rủi ro với typed arrays và buffer pool

~~~text
Worker A đọc cols.valuesC trên buffer X.
Worker B hoàn trả buffer X về pool.
Producer ghi dữ liệu mới lên buffer X.
Worker A tiếp tục tính → kết quả trộn hai phiên bản.
~~~

Chống lỗi bằng **ownership/lease**, copy hoặc transfer đúng công cụ và thời điểm. `Readonly<Uint8Array>` không đảm bảo byte không bị ghi từ alias khác. Khi dùng `SharedArrayBuffer`, cần quy tắc đồng bộ/snapshot, không chỉ chia các index khác nhau rồi cho rằng không có vấn đề.

### Chuẩn hóa kết quả nghiệp vụ

Với `valueC` là floating point thực tế, việc đổi thứ tự tổng hợp (batch, parallel reduce, SIMD) có thể thay bit kết quả do phép cộng không kết hợp chính xác. Cần quy định **dung sai**, phép tính ổn định, đơn vị và hành vi overflow/NaN phù hợp. Đừng nới dung sai tùy tiện để một phép tối ưu trả sai vẫn được coi là đúng.

## 19. Liên hệ ECS, batch, SIMD và data locality

Trong ECS, một `MovementSystem` chỉ cần `Position` và `Velocity` của các entity phù hợp. Nếu vòng lặp có complexity phù hợp nhưng truy cập qua object graph nhiều lớp, thử archetype/chunk và hot columns là hợp lý. Tuy nhiên:

- Nếu mỗi tick tìm entity bằng cách quét toàn bộ world cho từng yêu cầu, cần xem lại **truy vấn/chỉ mục/partition** trước.
- Nếu chỉ có vài nghìn entity, overhead chuyển archetype, duy trì sparse set hoặc scheduler có thể lớn hơn lợi ích locality.
- Nếu phân nhóm entity khiến các system chạm ít cột hơn, đo **bytes thực đọc** và chi phí di chuyển entity giữa chunk.
- Nếu hệ thống trả dữ liệu cho renderer, cần đảm bảo snapshot cùng revision giữa `Position` và `Velocity`.
- Batch tạo nhiều phép tính giống nhau có thể giảm overhead function call/I/O, nhưng không tự loại thuật toán `O(NQ)`.
- SIMD có thể tăng throughput trên dãy số đồng nhất; nó không tự sửa một thuật toán quét lại N lần và không được đảm bảo chỉ vì dùng `Float32Array`.
- Khi tăng nhiều worker, LLC và RAM bandwidth có thể thành nút thắt chung; một benchmark một thread không dự đoán chính xác scaling 8 worker.

### Một thứ tự ưu tiên để không tối ưu nhầm tầng

1. **Bảo toàn đúng đầu ra và hợp đồng.**
2. **Loại công việc lặp hoặc độ phức tạp không cần thiết**: index, batch một lượt, cache có invalidation, thuật toán phù hợp.
3. **Giảm bytes và indirection trên đường nóng**: hot/cold, SoA, chọn cột, compact selection.
4. **Tối ưu cách CPU thực thi**: vectorization, branch, prefetch khi có bằng chứng.
5. **Đo cả pipeline, memory footprint và độ trễ tail**, không chỉ microbenchmark.

Đây là **thứ tự kiểm tra giả thuyết**, không phải quy tắc rằng thuật toán phải luôn được tối ưu trước layout. Một ứng dụng vốn đã có giải thuật tuyến tính có thể cần ưu tiên locality ngay từ đầu.

## 20. Báo cáo chẩn đoán: từ dữ liệu đến quyết định

Một bản báo cáo kỹ thuật hữu ích tách rõ **quan sát**, **giả thuyết**, **thí nghiệm kiểm chứng** và **quyết định**.

| Trường báo cáo | Cần ghi |
| --- | --- |
| Workload | Endpoint/job, N, Q, S, p, K, mức cập nhật nguồn |
| Hợp đồng | Query trả gì, vắng ID, NaN, phiên bản, thứ tự và sai số |
| Baseline | Cùng input/output, checksum, thời gian từng pha |
| Môi trường | Node/JVM version, CPU, RAM, GC/flags, số worker |
| Thử nghiệm | Ma trận scan/index × AoS/SoA, lặp/đảo thứ tự |
| Metrics | p50/p95/p99, throughput, alloc, GC, peak RSS, build/query |
| Profiler | CPU hotspots, I/O waits, cache/TLB counters nếu có |
| Giả thuyết | Vấn đề do NQ, bytes/indirection, GC hay contention? |
| Rủi ro | Stale index, ảnh hưởng writer, tăng RAM, alias buffer |
| Quyết định | Chọn thay đổi nào, điều kiện hoàn vốn, rollback |
| Theo dõi | Metric nào phải được kiểm tra sau triển khai |

### Kết luận mẫu có mức tin cậy phù hợp

> “Trong workload đọc cùng một snapshot với Q lớn, số lần xét reading của bản scan tăng theo NQ; chuyển sang index dự kiến giảm số lượt xét xuống một lần build N cộng Q lookup. Cần đo lại chi phí xây index, peak RAM và invalidation trước khi triển khai.”

> “Trong benchmark giữ nguyên thuật toán scan và số query, SoA có thể giảm chi phí truy cập dữ liệu nóng. Cần đo riêng projection, GC, locality và đường xử lý thật; từ một điểm tăng ns/element chưa thể khẳng định kích thước cache của CPU.”

Hai câu trên khác nhau ở **nguyên nhân cần kiểm chứng**. Không kết luận “nút thắt là cache” chỉ vì thấy mức CPU cao hoặc không chứng minh đã loại bỏ vòng quét lặp chỉ vì vòng lặp chạy nhanh hơn.

### Tránh tối ưu không quan trọng trong tổng thời gian

Nếu request 300 ms mà pha query chỉ 10 ms, kể cả làm query gần tức thời, latency vẫn khoảng 290 ms nếu mọi thành phần khác không đổi. Nếu p95 chủ yếu bị queue/GC, tối ưu một vòng số nhanh hơn có thể không cải thiện p95. Hãy đọc trace và phân bố theo request, không chỉ thời gian trung bình trong lab.

## 21. Những lỗi chẩn đoán phổ biến

1. **Chỉ xem Big-O, không đo hằng số và RAM.** Map `O(1)` trung bình vẫn có hashing, allocation và cache misses.
2. **Chỉ xem cache misses, không đếm số vòng quét.** Thuật toán `NQ` có thể tạo nhiều miss đơn giản vì làm quá nhiều việc.
3. **Đổi thuật toán và layout cùng lúc.** Không biết nguyên nhân tạo tăng tốc.
4. **Chỉ đo query của index, giấu chi phí xây index.** Nói toàn pipeline nhanh hơn khi thực ra Q quá nhỏ để hoàn vốn.
5. **So AoS có validation với SoA đã được lọc/cached.** Hai bên không làm cùng công việc.
6. **Quên đối chiếu kết quả từng query.** Hai tổng sai có thể vô tình bằng nhau khi gộp checksum.
7. **Dữ liệu benchmark quá nhỏ và luôn hot.** Không đại diện working set production.
8. **Chọn một lần chạy có lợi nhất.** Bỏ qua nhiễu JIT/GC và thứ tự phép đo.
9. **Cho rằng `Readonly` khóa được `TypedArray`.** Alias mutable vẫn có thể sửa buffer.
10. **Không xét phân bố khóa S.** Map với 16 khóa khác Map với hàng triệu khóa.
11. **Không xét valid ratio/branch predictability.** Hai tập cùng N có work mỗi phần tử khác nhau.
12. **Đồng nhất CPU cao với cache miss.** Có thể là vòng lặp thừa hoặc serialize/parse.
13. **Đồng nhất CPU thấp với thuật toán nhanh.** Có thể đang chờ DB/lock/network.
14. **Gán điểm gãy của size sweep cho L1/L2/L3 chắc chắn.** TLB, associativity và bandwidth cũng ảnh hưởng.
15. **Thay xử lý serial bằng parallel mà không kiểm tra thứ tự.** Tổng float có thể khác, buffer có thể race.
16. **Tạo index xong quên invalidation.** Kết quả rất nhanh nhưng stale.
17. **Đo một thread rồi dùng kết quả suy ra throughput nhiều worker.** LLC, NUMA và băng thông bị chia sẻ.
18. **Bỏ qua chi phí projection và GC.** SoA có thể tăng live heap khi AoS chưa giải phóng.
19. **Coi auto-SIMD là chắc chắn.** Typed arrays không đảm bảo vector instructions.
20. **Tối ưu trước khi xác định mục tiêu.** Pha nhỏ được cải thiện nhưng latency end-to-end không thay đổi đáng kể.

## 22. Bài tập vận dụng

**Bài 1 — Nhận diện N×Q.** Một API có N = 500.000 reading và Q = 2.000 query. Nếu mỗi query quét toàn bộ N, số lần xét bản ghi khoảng bao nhiêu? Nếu xây một index trong một lượt rồi lookup 2.000 lần, độ phức tạp dự kiến thay đổi thế nào? Vì sao chưa thể tính tốc độ thực từ Big-O?

**Bài 2 — Oracle bằng tay.** Với bốn reading ở mục 4, tính `sumValid(1)`, `sumValid(2)` và `sumValid(999)`. Thay `valid=false` của mẫu 99 thành true thì kết quả nào đổi? Kiểm tra cả bốn implementation cho cùng đáp án.

**Bài 3 — Ma trận 2×2.** Lập bảng bốn phương án scan/index × AoS/SoA. Nêu chính xác hai cặp so sánh chỉ đổi **thuật toán**, hai cặp chỉ đổi **layout**. Vì sao so riêng AoS scan với SoA index không xác định được nguyên nhân?

**Bài 4 — Byte nóng.** Với N = 1.000.000, tính payload ba cột `Uint32Array`, `Float64Array` và `Uint8Array`. Đáp án đối chiếu: **13.000.000 byte ≈ 12,40 MiB**. Tại sao không thể khẳng định `Reading[]` tương ứng chắc chắn chiếm bao nhiêu byte chỉ từ số này?

**Bài 5 — Điểm hòa vốn.** Giả sử trong một môi trường đo, `T_project=8 ms`, query AoS scan mỗi lượt 2 ms, query SoA scan mỗi lượt 1,5 ms. Tính Q nhỏ nhất để tổng SoA scan thấp hơn AoS scan theo mô hình đơn giản. *Gợi ý:* `8 + 1,5Q < 2Q`, nên phải có **Q > 16**.

**Bài 6 — Chi phí build index.** Cho `T_buildIndex=15 ms`, mỗi AoS scan 2 ms/query, mỗi lookup 0,01 ms/query. Tính Q cần để index hoàn vốn theo giả định các thời gian không đổi. Tại sao kết quả sẽ khác nếu cập nhật nguồn và phải build lại sau mỗi query?

**Bài 7 — Mở rộng N và Q độc lập.** Thiết kế hai biểu đồ: giữ N cố định, tăng Q; giữ Q cố định, tăng N. Trục X/Y và chỉ số nào giúp phân biệt quét lặp với thay đổi cache locality?

**Bài 8 — Tìm lỗi đo không công bằng.** Một nhóm đo `scanAoS` trên 100.000 bản ghi thô, đo `scanSoA` sau khi loại bỏ 90% bản ghi `invalid`, rồi nói “SoA nhanh gấp 10 lần do cache”. Hãy chỉ ra biến nào đã thay đổi và đề xuất thí nghiệm kiểm soát.

**Bài 9 — Profiling.** Trong một request 300 ms, network/DB chờ 220 ms, decode 30 ms, build 20 ms, query 10 ms, còn lại 20 ms. Nếu query tăng tốc gấp đôi, latency tốt nhất theo mô hình đơn giản còn bao nhiêu? Tại sao không nên bắt đầu bằng tinh chỉnh SIMD của query nếu mục tiêu là giảm p95 request?

**Bài 10 — Phân bố khóa.** Giữ N/Q nhưng tăng S từ 16 lên 256 rồi xấp xỉ N. Phỏng đoán memory/Map traffic của index thay đổi thế nào. Thiết kế phép đo để kiểm tra giả thuyết mà không đổi thuật toán hoặc số query.

**Bài 11 — Stale index.** Snapshot nguồn ở revision 12 có tổng 35, rồi nhận thêm một reading hợp lệ +5 ở revision 13. Index từ revision 12 còn trả 35. Đề xuất cách trả lỗi, refresh index hoặc dùng snapshot token; tại sao chỉ so timestamp không đảm bảo chính xác?

**Bài 12 — Ownership.** Một worker đọc `Float64Array` trong khi producer trả buffer vào pool rồi ghi lại. Vẽ thứ tự bước gây dữ liệu bị trộn. Hãy thiết kế lease/copy/transfer để tránh lỗi; giải thích vì sao TypeScript `Readonly<HotColumns>` không đủ.

**Bài 13 — TLB hay thuật toán?** Khi N tăng đến một mức nhất định, `ns/element` của cả hai scan tăng, nhưng số phép xét reading giữ đúng NQ. Nêu ba cơ chế phần cứng/runtime khác nhau có thể giải thích và công cụ/phép thử nào có thể tách chúng.

**Bài 14 — SoA trong ECS.** Với MovementSystem cần `Position` và `Velocity`, dựa trên cùng công thức update hãy so AoS với SoA chunk. Nêu chi phí chuyển entity giữa archetype, bảo toàn ID/slot, snapshot renderer và trường hợp N không chia hết vector width.

**Bài 15 — Chẩn đoán từ dữ liệu đo.** Lấy kết quả thật từ `diagnose.mjs` trên máy được phép. Báo median từng pha và median end-to-end của bốn phương án, chạy lại khi đảo thứ tự các phép thử. Viết riêng **quan sát**, **giả thuyết**, **bằng chứng còn thiếu** và **khuyến nghị có điều kiện**.

**Bài 16 — Bài toán thực tế nhiều bộ lọc.** API trước đây chỉ hỏi tổng theo `sensorId`, nay cần khoảng thời gian, quality, tenant và phân trang. Map tổng theo sensorId còn đáp ứng câu hỏi nào? Đề xuất cấu trúc khác (sorted index, prefix sums, database query plan hoặc một read model mới) và các bất biến bảo mật/tính đúng cần duy trì.

## Ghi nhớ

**Nút thắt thuật toán** thường liên quan số công việc không cần thiết, ví dụ quét `N` bản ghi cho từng `Q` query; **nút thắt bố trí dữ liệu** liên quan cách truy cập byte, indirection, locality, cache/TLB/bandwidth và chi phí cấp phát. Chúng có thể xuất hiện đồng thời, nhưng phải được đo bằng **các thay đổi độc lập trên cùng dữ liệu và cùng hợp đồng kết quả**.

Cách chẩn đoán theo Data Oriented Programming là **định nghĩa oracle và snapshot → đo baseline end-to-end → phân rã số lượt và byte → lập ma trận scan/index × AoS/SoA → kiểm chứng bằng profiler và phép thử N/Q → tính chi phí dựng, duy trì, GC và quyền sở hữu → chỉ triển khai tối ưu có lợi ích đo được**. Khi cần ECS, batch hoặc SIMD, hãy giữ nguyên tính đúng và công bố rõ điều gì đã thay đổi. **Một thuật toán ít thao tác nhưng truy cập bộ nhớ kém vẫn có thể chậm; một layout rất cục bộ nhưng lặp công việc hàng tỷ lần cũng không phải thiết kế tốt.**
