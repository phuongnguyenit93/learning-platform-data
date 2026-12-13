# Phân chia theo khoảng chỉ mục, khóa hoặc nhóm công việc

Khi một phép xử lý phải chạy trên hàng trăm nghìn hoặc hàng triệu phần tử, câu hỏi “có thể dùng nhiều worker không?” chỉ là điểm khởi đầu. Câu hỏi thiết kế quan trọng hơn là: **mỗi worker được quyền xử lý những dữ liệu nào, phần việc được chia theo tiêu chí nào, các worker có phụ thuộc nhau không và kết quả được ghép lại như thế nào?** Nếu chia việc không có hợp đồng, chương trình có thể nhanh hơn trên dữ liệu thử nhưng lại mất bản ghi, xử lý trùng, vi phạm thứ tự hoặc tạo race condition khi chạy thực tế.

Trong tư duy **Data Oriented Programming (DOP)**, ta bắt đầu từ dữ liệu và các phép biến đổi cần thực hiện. Một tập phần tử có thể được chia thành **khoảng chỉ mục** để duyệt độc lập; các sự kiện có thể được chia theo **khóa nghiệp vụ** nhằm giữ cùng khóa ở cùng nơi xử lý; hoặc các tác vụ có thời gian thực thi không đều có thể được gom thành **nhóm công việc** và giao động cho worker. Mỗi cách giải quyết một loại phụ thuộc và có đánh đổi riêng về locality, độ cân bằng tải, bộ nhớ, thứ tự và chi phí đồng bộ.

Bài thuộc chương **Xử lý đồng thời** trong module **DATA_ORIENTED_PROGRAMMING**. Theo định hướng module, chúng ta cần hợp đồng dữ liệu rõ ràng, kiểm soát mutation và tách xử lý khỏi biểu diễn dữ liệu, đồng thời hiểu tác động của bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD. Chủ đề này tập trung vào việc **chọn ranh giới phân chia công việc** sao cho tính đúng và hiệu năng có thể được kiểm chứng độc lập.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **concurrency**, **parallelism**, xử lý theo lô và **SIMD** mà không đồng nhất chúng.
2. Chia một tập dữ liệu thành các khoảng nửa mở `[begin, end)` không giao nhau và phủ đủ phần tử.
3. Dùng khóa ổn định để định tuyến những bản ghi liên quan tới **cùng một phân vùng**, nêu được điều kiện để giữ thứ tự xử lý theo khóa.
4. Thiết kế nhóm tác vụ và **hàng đợi có giới hạn concurrency** khi chi phí từng công việc không đều.
5. Giải thích **data ownership**, kết quả cục bộ, giai đoạn merge, snapshot, backpressure, retry và idempotency.
6. Nhận ra các vấn đề **skew/hot key**, tranh chấp bộ nhớ, false sharing, thay đổi số worker và phân tán trạng thái.
7. Viết mã TypeScript minh họa phép chia, định tuyến và tổng hợp có kiểm tra; không nhầm `Promise.all` với việc thực thi CPU song song.
8. Đo tốc độ end-to-end và tính đúng trên dữ liệu, phân bố khóa và tần suất cập nhật đại diện.

## 2. Tách bốn khái niệm dễ bị nhầm

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Concurrency — đồng thời** | Nhiều công việc được quản lý sao cho tiến triển xen kẽ hoặc chồng lấp về thời gian. | Xử lý nhiều request I/O bằng bất đồng bộ. |
| **Parallelism — song song thực thi** | Nhiều công việc thật sự chạy đồng thời trên những đơn vị tính toán khác nhau. | Nhiều CPU thread hoặc worker process xử lý các phần mảng. |
| **Batching — xử lý theo lô** | Gom nhiều phần tử/tác vụ để giảm overhead và tận dụng dữ liệu gần nhau. | Một lô 10.000 phần tử thay vì 10.000 lần gọi nhỏ. |
| **SIMD** | Một lệnh vector áp dụng cùng phép toán lên nhiều lane dữ liệu. | Cộng bốn hoặc tám cặp số trong một thao tác vector phù hợp. |

Một chương trình có thể dùng **cả bốn**: tiếp nhận request bất đồng bộ, tách một mảng thành các chunk cho nhiều thread, trong mỗi thread xử lý theo batch và compiler dùng SIMD. Nhưng dùng từ `async` hoặc `Promise.all` trong JavaScript **không tự tạo song song CPU**: các callback tính toán đồng bộ thông thường vẫn chạy trên main JavaScript thread nếu không được chuyển sang worker/thread/process khác.

### Minh họa hai cách tổ chức

~~~mermaid
flowchart TD
    A["Input: tập dữ liệu có hợp đồng"] --> B["Partition / dispatch"]
    B --> C["Worker 0: dữ liệu riêng"]
    B --> D["Worker 1: dữ liệu riêng"]
    B --> E["Worker N: dữ liệu riêng"]
    C --> F["Partial result 0"]
    D --> G["Partial result 1"]
    E --> H["Partial result N"]
    F --> I["Validate + merge + publish"]
    G --> I
    H --> I
~~~

Phần **phân chia** giải quyết ownership và phân bổ; phần **worker** thực hiện phép biến đổi; phần **merge** quyết định kết quả có đúng hợp đồng hay không. Chúng là ba trách nhiệm khác nhau.

## 3. Xác định tính độc lập trước khi chia

Một đơn vị công việc chỉ có thể được thực hiện độc lập khi đã xác định rõ những dữ liệu nó đọc và ghi.

Ví dụ:

~~~text
out[i] = input[i] * gain + bias
~~~

Mỗi `out[i]` chỉ cần `input[i]` và các tham số bất biến. Nếu các worker ghi **những vùng out không chồng lấn**, phép tính có thể chia theo chỉ mục mà không cần mỗi phần tử khóa một lần.

Ngược lại:

~~~text
balance = balance + event.amount
if balance < 0: reject event
~~~

Hai event trên cùng tài khoản có thể **phụ thuộc vào thứ tự** và cùng sửa một số dư. Chia chúng tùy ý cho hai worker mà không có điều phối có thể khiến cả hai thấy cùng số dư cũ và đưa ra quyết định sai.

### Ma trận đọc/ghi làm điểm xuất phát

| Phép xử lý | Đọc | Ghi | Tính độc lập tiềm năng |
| --- | --- | --- | --- |
| Chuẩn hóa số trong mảng | `input[i]`, tham số | `out[i]` | Độc lập theo `i` nếu các vùng ghi khác nhau. |
| Tính tổng theo nhóm | Các hàng thuộc một nhóm | Tổng cục bộ | Có thể chia, nhưng merge phải tuân theo phép tổng hợp. |
| Cập nhật trạng thái thiết bị | Event cùng `deviceId`, state thiết bị | State thiết bị | Độc lập giữa các khóa, thường cần thứ tự trong cùng khóa. |
| Xử lý chuyển tiền | Hai tài khoản và ledger | Trạng thái cả hai tài khoản | Không tự độc lập chỉ vì đã chia theo một khóa. |
| Mô phỏng va chạm | Nhiều entity lân cận | Trạng thái/cặp va chạm | Có tương tác giữa partition, cần pha trao đổi hoặc điều phối. |
| Tạo thumbnail độc lập | Mỗi file và cấu hình | Mỗi file kết quả | Có thể chia thành task; thời gian mỗi task thường khác nhau. |

Một hợp đồng phân chia nên nói rõ **đơn vị sở hữu**, **dữ liệu đầu vào bất biến hay có thể thay đổi**, **các ràng buộc thứ tự** và **cách công bố kết quả**.

## 4. Ba cách phân chia cần so sánh

| Tiêu chí | **Khoảng chỉ mục** | **Theo khóa** | **Nhóm công việc** |
| --- | --- | --- | --- |
| Đơn vị phân chia | Các vị trí trong tập có thứ tự. | Mọi bản ghi cùng khóa logic. | Các task/batch có chi phí thực thi riêng. |
| Mục tiêu chính | Quét tuần tự và ghi vùng kết quả riêng. | Giữ dữ liệu/trạng thái của cùng khóa cùng nơi. | Cân bằng tải, giới hạn lượng công việc đang chạy. |
| Phù hợp | Mảng, tensor, cột, chunk ECS đồng nhất. | Event theo tài khoản/thiết bị, state per key. | File, request I/O, job không đồng đều. |
| Rủi ro nổi bật | Lệch tải nếu phần tử có chi phí khác nhau. | Hot key, rebalancing, thứ tự theo khóa. | Overhead queue, retry, task trùng, kết quả đến không theo thứ tự. |
| Cách merge | Ghép theo khoảng hoặc chỉ mục gốc. | Gộp các partition/ghi state theo khóa. | Kết quả theo task ID, kiểm tra lỗi và commit. |
| Locality | Thường tốt khi dữ liệu liên tiếp. | Tùy key hashing và bố trí state. | Tùy kích thước và locality của từng task. |

Đây là ba **chiến lược phân việc**, không phải ba mẫu loại trừ hoàn toàn: có thể **hash theo khóa → chia hàng đợi thành batch → cấp batch cho worker**, hoặc chia một chunk ECS theo khoảng chỉ mục bên trong một worker.

## 5. Cách 1 — Chia theo khoảng chỉ mục nửa mở

Với tập có `n` phần tử đánh số `0..n-1`, ta tạo các khoảng:

\[
[b_0,e_0),\ [b_1,e_1),\ldots,[b_{k-1},e_{k-1}).
\]

**Khoảng nửa mở** `[begin, end)` bao gồm `begin` nhưng **không bao gồm `end`**. Nó giảm nguy cơ sai `+1/-1` và phù hợp cách duyệt mảng thông thường:

~~~typescript
for (let i = begin; i < end; i++) {
  // Xử lý phần tử i.
}
~~~

### Bốn bất biến của phép chia

1. **Trong phạm vi:** `0 <= begin <= end <= n`.
2. **Không chồng lấn:** mỗi chỉ mục thuộc không quá một khoảng.
3. **Phủ đủ:** mỗi chỉ mục từ `0` đến `n-1` thuộc một khoảng (trừ khi hợp đồng cố ý lọc).
4. **Thứ tự rõ:** nếu cần kết quả theo chỉ mục, merge dùng đúng `begin` hoặc vị trí gốc, không phụ thuộc thời điểm worker hoàn thành.

Ví dụ `n=10` và ba worker:

~~~text
Worker 0: [0, 4)  -> 0,1,2,3
Worker 1: [4, 7)  -> 4,5,6
Worker 2: [7,10)  -> 7,8,9
~~~

Không có khoảng trống hoặc trùng chỉ mục; độ dài các khoảng chênh nhau tối đa một phần tử.

### Công thức chia cân bằng theo số lượng phần tử

Với `k = min(n, số worker yêu cầu)` (khi `n > 0`):

\[
q=\left\lfloor\frac{n}{k}\right\rfloor,\quad
r=n\bmod k.
\]

`r` khoảng đầu có độ dài `q+1`, các khoảng còn lại dài `q`. Công thức chỉ cân bằng **số phần tử**, chưa chắc cân bằng **thời gian tính toán**.

## 6. TypeScript: lập kế hoạch khoảng chỉ mục và kiểm tra độ phủ

Các ví dụ trong mục này chỉ tạo **kế hoạch chia dữ liệu** và kết quả mẫu. Chúng **không tự tạo thread**; một runtime thực tế phải chuyển các khoảng cho worker tương ứng.

~~~typescript
type IndexRange = Readonly<{
  begin: number;
  end: number;
}>;

function splitIndexRanges(
  count: number,
  requestedWorkers: number
): readonly IndexRange[] {
  if (!Number.isSafeInteger(count) || count < 0) {
    throw new Error("count phải là số nguyên an toàn, không âm");
  }
  if (!Number.isSafeInteger(requestedWorkers) ||
      requestedWorkers < 1) {
    throw new Error("requestedWorkers phải là số nguyên dương");
  }
  if (count === 0) return [];

  const k = Math.min(count, requestedWorkers);
  const base = Math.floor(count / k);
  const remainder = count % k;
  const ranges: IndexRange[] = [];
  let cursor = 0;

  for (let worker = 0; worker < k; worker++) {
    const size = base + (worker < remainder ? 1 : 0);
    ranges.push({ begin: cursor, end: cursor + size });
    cursor += size;
  }
  return ranges;
}

console.log(splitIndexRanges(10, 3));
// [{begin:0,end:4}, {begin:4,end:7}, {begin:7,end:10}]
console.log(splitIndexRanges(2, 5));
// [{begin:0,end:1}, {begin:1,end:2}]
console.log(splitIndexRanges(0, 4)); // []
~~~

### Xác minh toàn bộ vùng được phân chia

~~~typescript
function checkRangeCoverage(
  count: number,
  ranges: readonly IndexRange[]
): void {
  let cursor = 0;
  for (const range of ranges) {
    if (!Number.isSafeInteger(range.begin) ||
        !Number.isSafeInteger(range.end) ||
        range.begin !== cursor ||
        range.end <= range.begin ||
        range.end > count) {
      throw new Error("Khoảng không hợp lệ, trùng hoặc hở");
    }
    cursor = range.end;
  }
  if (cursor !== count) {
    throw new Error("Dữ liệu chưa được phủ đủ");
  }
}

checkRangeCoverage(10, splitIndexRanges(10, 3));
checkRangeCoverage(0, []);
~~~

Hàm này yêu cầu khoảng được **sắp theo thứ tự bắt đầu liên tiếp**, phù hợp kế hoạch được tạo bởi `splitIndexRanges`. Nếu nhận các khoảng không theo thứ tự, cần chuẩn hóa và kiểm tra chồng lấn trước khi dùng.

### Vì sao `workers > n` không nhất thiết tạo khoảng rỗng?

Ví dụ hai phần tử và tám worker: chỉ tạo hai khoảng có dữ liệu rồi để các worker còn lại không nhận nhiệm vụ. Một triệu worker rỗng không giúp tính toán nhanh hơn; chúng chỉ gây overhead nếu thực sự được khởi tạo.

Khi `n=0`, kết quả là danh sách khoảng rỗng và không cần khởi chạy worker cho việc xử lý các phần tử không tồn tại.

## 7. Xử lý từng khoảng và ghép kết quả đúng thứ tự

Với công thức:

\[
\operatorname{out}[i]=\operatorname{input}[i]\cdot a+b,
\]

mỗi worker có thể tạo một đoạn đầu ra độc lập. Dưới đây là **kernel đồng bộ** dùng để minh họa giao diện công việc; nó có thể được chuyển vào worker thực tế bằng một cơ chế dispatch riêng.

~~~typescript
type RangeResult = Readonly<{
  range: IndexRange;
  values: Float64Array;
}>;

function calculateRange(
  input: Float64Array,
  range: IndexRange,
  gain: number,
  bias: number
): RangeResult {
  if (!Number.isFinite(gain) || !Number.isFinite(bias) ||
      !Number.isSafeInteger(range.begin) ||
      !Number.isSafeInteger(range.end) ||
      range.begin < 0 ||
      range.end > input.length ||
      range.end <= range.begin) {
    throw new Error("Đầu vào hoặc khoảng không hợp lệ");
  }

  const values = new Float64Array(range.end - range.begin);
  for (let i = range.begin; i < range.end; i++) {
    const value = input[i];
    if (!Number.isFinite(value)) {
      throw new Error("Giá trị input không hữu hạn");
    }
    const computed = value * gain + bias;
    if (!Number.isFinite(computed)) {
      throw new Error("Giá trị output không hữu hạn");
    }
    values[i - range.begin] = computed;
  }
  return { range, values };
}

function mergeRangeResults(
  count: number,
  parts: readonly RangeResult[]
): Float64Array {
  if (!Number.isSafeInteger(count) || count < 0) {
    throw new Error("count không hợp lệ");
  }
  const output = new Float64Array(count);
  const written = new Uint8Array(count);

  for (const part of parts) {
    const { begin, end } = part.range;
    if (!Number.isSafeInteger(begin) ||
        !Number.isSafeInteger(end) ||
        begin < 0 || end > count ||
        end <= begin || part.values.length !== end - begin) {
      throw new Error("RangeResult không hợp lệ");
    }
    for (let i = begin; i < end; i++) {
      if (written[i]) {
        throw new Error("Hai kết quả ghi trùng chỉ mục");
      }
      output[i] = part.values[i - begin];
      written[i] = 1;
    }
  }

  for (let i = 0; i < count; i++) {
    if (!written[i]) throw new Error("Thiếu kết quả tại " + i);
  }
  return output;
}

const input = new Float64Array([1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
const ranges = splitIndexRanges(input.length, 3);
const parts = ranges.map(r => calculateRange(input, r, 2, 1));
const result = mergeRangeResults(input.length, parts);
console.log(Array.from(result));
// [3,5,7,9,11,13,15,17,19,21]
~~~

`ranges.map(...)` ở ví dụ này **chạy đồng bộ trên cùng luồng JavaScript**, không phải ba CPU worker. Phần quan trọng là **kế hoạch phân vùng, phép tính thuần trên từng khoảng và phép merge có kiểm tra** đã được tách riêng; runtime có thể thay bước dispatch mà không thay hợp đồng đầu ra.

### Ghi vào buffer chung hay trả kết quả cục bộ?

Hai chiến lược đều có thể đúng:

- **Kết quả riêng:** mỗi worker sở hữu một buffer đoạn, sau đó controller copy đúng vào `[begin,end)`. Dễ kiểm tra, nhưng tốn copy và bộ nhớ tạm.
- **Buffer đầu ra chung:** worker `j` chỉ được ghi `out[begin_j..end_j)`, hoàn toàn không đụng vùng khác. Giảm copy, nhưng cần cơ chế chia sẻ bộ nhớ và đồng bộ công bố đúng môi trường.

Với JavaScript, `ArrayBuffer` được **transfer** có thể chuyển quyền sở hữu và làm buffer phía gửi bị detach; `SharedArrayBuffer` cho phép nhiều worker truy cập cùng vùng nhớ, nhưng cần thiết kế ranh giới ghi, thứ tự công bố và kiểm tra hỗ trợ của môi trường. Trong trình duyệt, việc dùng `SharedArrayBuffer` còn phụ thuộc các điều kiện bảo mật/cross-origin isolation. Không được xem việc cùng nhìn thấy một buffer là bảo đảm mọi cập nhật đồng thời đều an toàn.

## 8. Khi nào chia theo chỉ mục là lựa chọn tốt?

**Ứng viên thuận lợi** thường có:

- Dữ liệu chứa trong mảng/cột liên tiếp.
- Công việc mỗi phần tử tương đối đồng đều.
- Mỗi lượt xử lý độc lập hoặc chỉ đọc snapshot bất biến.
- Mỗi worker ghi vào một vùng kết quả không chồng lấn.
- Cách ghép kết quả theo chỉ mục đơn giản, không có tác dụng phụ theo thứ tự.

Ví dụ: biến đổi ảnh theo tile, lọc cột số, tính tọa độ theo vận tốc cho các entity độc lập, tính đặc trưng vector và nhiều phép chuẩn hóa theo mảng.

### Khi số phần tử bằng nhau nhưng công việc không bằng nhau

~~~text
10.000 phần tử:
  9.999 phần tử cần 1 đơn vị công việc
  1 phần tử đặc biệt cần 10.000 đơn vị công việc
~~~

Nếu chia bốn khoảng bằng nhau theo **số phần tử**, khoảng chứa phần tử đặc biệt vẫn có thể mất lâu hơn các khoảng khác. Tổng thời gian thường bị quyết định bởi worker chậm nhất. Giải pháp có thể là **chunk nhỏ hơn hoặc hàng đợi động**, thay vì tăng số worker hay giữ nguyên vài khoảng lớn.

## 9. Cách 2 — Phân chia theo khóa logic

Với luồng sự kiện, các bản ghi liên quan cùng một thực thể thường cần **đọc/ghi chung một trạng thái**.

~~~text
device-01: event seq=101, 102, 103
device-02: event seq=8, 9
device-03: event seq=27
~~~

Nếu tất cả sự kiện của `device-01` được đưa đến **cùng một partition**, một worker sở hữu partition đó có thể xử lý state của thiết bị mà không cần các worker khác cùng ghi.

Mục tiêu của phân chia theo khóa là một **ràng buộc placement**:

\[
\operatorname{partition}(key) =
\operatorname{hash}(key)\bmod P.
\]

Với `P` cố định và hàm hash ổn định, những bản ghi có cùng khóa nhận cùng chỉ số partition.

**Cùng partition không tự bảo đảm đúng thứ tự.** Thứ tự phải được bảo toàn từ nguồn vào hàng đợi của partition và thông qua worker; nếu sự kiện tới mạng không theo thứ tự, hệ thống còn cần sequence, buffer hoặc quy tắc giải quyết trễ.

### Khóa phải phản ánh phạm vi bất biến

| Khóa | Phép xử lý phù hợp | Trường hợp không đủ |
| --- | --- | --- |
| `deviceId` | Cập nhật state độc lập từng thiết bị. | Luật liên quan đồng thời nhiều thiết bị. |
| `accountId` | Xử lý lần lượt các lệnh thuộc một tài khoản. | Chuyển tiền giữa hai tài khoản cần nhất quán xuyên khóa. |
| `customerId` | Xây profile và thống kê từng khách hàng. | Hạn mức chung của cả tổ chức. |
| `sessionId` | Giữ thứ tự sự kiện trong phiên. | Ràng buộc toàn cục giữa các phiên. |

**Đừng chọn khóa chỉ vì nó có sẵn trong JSON.** Hãy hỏi “phần trạng thái nào cần được sở hữu và cập nhật một cách nhất quán?”.

## 10. TypeScript: định tuyến theo hash ổn định

Ví dụ sau minh họa **phân vùng logic**, chưa thực thi worker song song. Hash dùng các code unit của chuỗi theo một thuật toán xác định để có cùng kết quả với cùng khóa/phiên bản code; đây **không phải hash bảo mật**.

~~~typescript
type DeviceEvent = Readonly<{
  deviceId: string;
  sequence: number;
  temperatureC: number;
}>;

function hashDeviceKey(key: string): number {
  // FNV-1a kiểu 32 bit trên UTF-16 code units của JS string.
  let hash = 2166136261;
  for (let i = 0; i < key.length; i++) {
    hash ^= key.charCodeAt(i);
    hash = Math.imul(hash, 16777619) >>> 0;
  }
  return hash >>> 0;
}

function partitionDeviceEvents(
  events: readonly DeviceEvent[],
  partitionCount: number
): readonly (readonly DeviceEvent[])[] {
  if (!Number.isSafeInteger(partitionCount) ||
      partitionCount < 1) {
    throw new Error("partitionCount phải là số nguyên dương");
  }
  const queues: DeviceEvent[][] = Array.from(
    { length: partitionCount },
    () => []
  );

  for (const event of events) {
    if (event.deviceId.trim() === "" ||
        !Number.isSafeInteger(event.sequence) ||
        event.sequence < 0 ||
        !Number.isFinite(event.temperatureC)) {
      throw new Error("Sự kiện thiết bị không hợp lệ");
    }
    const partition = hashDeviceKey(event.deviceId) % partitionCount;
    queues[partition].push(event);
  }
  return queues;
}

const events: readonly DeviceEvent[] = [
  { deviceId: "D-A", sequence: 1, temperatureC: 21 },
  { deviceId: "D-B", sequence: 7, temperatureC: 19 },
  { deviceId: "D-A", sequence: 2, temperatureC: 22 },
  { deviceId: "D-C", sequence: 3, temperatureC: 25 },
  { deviceId: "D-B", sequence: 8, temperatureC: 20 }
];

const queues = partitionDeviceEvents(events, 4);
console.log(queues.reduce((n, q) => n + q.length, 0)); // 5
~~~

Nếu định tuyến tất cả sự kiện của một thiết bị bằng cùng `deviceId`, chúng luôn vào cùng hàng đợi khi `partitionCount` và thuật toán hash không đổi. Hash collision có thể đưa **nhiều deviceId khác nhau** vào cùng partition; điều đó **không làm hai khóa thành một** vì state vẫn được giữ theo ID riêng.

**Hợp đồng chuẩn hóa khóa:** `"D-A"` và `"d-a"` chỉ được xem là cùng thiết bị nếu decoder/domain đã quy định quy tắc canonicalization. Nếu thay đổi quy tắc mã hóa chuỗi hoặc thuật toán hash, mapping có thể đổi. Không dùng hash ví dụ này để chống dữ liệu thù địch cố tình gây va chạm; một hệ thực tế cần đánh giá rủi ro DoS và chính sách hash phù hợp.

## 11. State per key, thứ tự và sự kiện đến muộn

Một cách tổng hợp đơn giản là giữ **giá trị mới nhất theo sequence** cho mỗi thiết bị:

~~~typescript
type LatestDevice = Readonly<{
  sequence: number;
  temperatureC: number;
}>;

function latestPerPartition(
  queue: readonly DeviceEvent[]
): ReadonlyMap<string, LatestDevice> {
  const latest = new Map<string, LatestDevice>();
  for (const e of queue) {
    const old = latest.get(e.deviceId);
    if (old === undefined || e.sequence > old.sequence) {
      latest.set(e.deviceId, {
        sequence: e.sequence,
        temperatureC: e.temperatureC
      });
    } else if (e.sequence === old.sequence &&
               e.temperatureC !== old.temperatureC) {
      throw new Error("Cùng sequence nhưng khác nội dung");
    }
  }
  return latest;
}

function mergeDistinctDevicePartitions(
  partials: readonly ReadonlyMap<string, LatestDevice>[]
): ReadonlyMap<string, LatestDevice> {
  const all = new Map<string, LatestDevice>();
  for (const partial of partials) {
    for (const [id, state] of partial) {
      if (all.has(id)) {
        throw new Error("Một deviceId xuất hiện ở nhiều partition");
      }
      all.set(id, state);
    }
  }
  return all;
}

const latestByDevice = mergeDistinctDevicePartitions(
  queues.map(latestPerPartition)
);
console.log(latestByDevice.get("D-A"));
// {sequence: 2, temperatureC: 22}
~~~

Ví dụ có thể chấp nhận sự kiện cũ tới sau nếu hợp đồng chỉ cần **giá trị có sequence lớn nhất**. Đây **không** là thuật toán tổng quát cho mọi loại state:

- Một state machine có lệnh `open → close → reopen` có thể cần xử lý đúng **thứ tự từng sự kiện**, không được chỉ giữ giá trị có sequence lớn nhất.
- Nếu sequence thiếu hoặc trùng với nội dung mâu thuẫn, cần chính sách từ chối, chờ hoặc truy vấn lại nguồn.
- Nếu dữ liệu trải qua nhiều nguồn tạo event, phải xác định nơi cấp sequence và phạm vi duy nhất.
- Một hàng đợi giữ FIFO theo partition vẫn không sửa được **thứ tự đã sai trước khi event đi vào hàng đợi**.

### Giữ một khóa trên một worker, nhưng đừng nhầm với exactly-once

Việc mọi sự kiện cùng khóa được chuyển tới một partition giúp kiểm soát sở hữu state. Nó **không bảo đảm** sự kiện chỉ xuất hiện đúng một lần: retry, replay hoặc lỗi khi commit có thể gây xử lý trùng. Nếu tác vụ có tác dụng phụ, cần ID sự kiện, idempotency và checkpoint/transaction phù hợp.

## 12. Hot key, skew và thay đổi số phân vùng

Phân chia theo khóa không bảo đảm tải đồng đều. Ví dụ:

~~~text
D-A: 2.000.000 sự kiện/phút
D-B:       500 sự kiện/phút
D-C:       200 sự kiện/phút
...
~~~

Nếu toàn bộ `D-A` phải do một worker duy nhất xử lý tuần tự, worker đó có thể trở thành điểm nghẽn dù các worker khác rảnh. Đây là **hot key**.

### Các cách ứng phó tùy ngữ nghĩa

1. **Tối ưu kernel của hot key:** xử lý batch, giảm cấp phát, lưu state gần worker.
2. **Tăng năng lực worker sở hữu khóa:** nếu bottleneck là một chuỗi cập nhật tuần tự không thể chia, tăng worker khác không giải quyết.
3. **Tách phép biến đổi có tính gộp:** nếu kết quả là tổng/đếm giao hoán, có thể dùng các shard con và gộp cuối; phải kiểm tra deduplication và thứ tự không quan trọng.
4. **Tách các loại công việc:** giữ cập nhật state theo khóa ở một nơi, đẩy phần tính toán thuần độc lập ra nhiều worker.
5. **Định nghĩa lại phạm vi khóa khi nghiệp vụ cho phép:** chỉ được làm nếu không phá ràng buộc nhất quán.

**Không tự “salt” khóa rồi chia ngẫu nhiên một tài khoản thành nhiều worker** nếu quy tắc số dư, thứ tự hoặc transaction đòi hỏi cập nhật tuần tự. Có thể giải quyết skew ở tầng kết quả có phép gộp, nhưng không được phá bất biến vì mục tiêu throughput.

### Số partition và số worker là hai khái niệm khác nhau

Thay vì `hash(key) % sốWorker`, có thể dùng **P phân vùng logic ổn định** rồi ánh xạ các phân vùng ấy lên **W worker vật lý**:

~~~text
Key --hash--> 32 logical partitions
                 |
                 +--> Worker 0: partitions 0..7
                 +--> Worker 1: partitions 8..15
                 +--> Worker 2: partitions 16..23
                 +--> Worker 3: partitions 24..31
~~~

Khi đổi `W`, hệ có thể chuyển **quyền sở hữu partition** mà không đổi trực tiếp hash key → logical partition. Tuy nhiên rebalancing state vẫn cần:

- Dừng hoặc điều phối cập nhật ở nguồn cũ.
- Chuyển snapshot/checkpoint và phần event chưa xử lý.
- Bảo đảm chỉ **một chủ sở hữu hợp lệ** có quyền commit tại một thời điểm, ví dụ bằng epoch/fencing token.
- Tiếp tục từ offset/sequence đã xác nhận, xử lý retry và trùng lặp.

Đổi `P` hoặc thuật toán hash sẽ khiến nhiều khóa đổi partition; consistent hashing hay rendezvous hashing có thể giảm số khóa phải chuyển trong một số thiết kế, nhưng **không tự giải quyết trạng thái đang cập nhật hoặc giao dịch**.

## 13. Cách 3 — Phân chia theo nhóm công việc

Không phải mọi công việc đều là phần tử của một mảng lớn hoặc sự kiện có khóa. Giả sử cần tạo thumbnail cho 200 tệp, mỗi tệp có kích thước, định dạng và độ phức tạp khác nhau.

~~~text
Task 1: tệp nhỏ   ->  10 ms
Task 2: tệp lớn   -> 800 ms
Task 3: tệp vừa   ->  60 ms
Task 4: tệp lỗi   -> xử lý thất bại
...
~~~

Nếu chia mỗi worker một danh sách tệp cố định bằng nhau về số lượng, một worker có thể nhận toàn tác vụ nặng và làm cả batch bị chậm. **Dynamic work queue** hoặc nhóm task theo ước tính chi phí thường hiệu quả hơn.

### Hai phương án scheduling

**Static assignment:** tạo sẵn các nhóm cho worker. Đơn giản, ít tranh chấp khi chạy, dễ tận dụng locality của bộ dữ liệu cố định; nhưng dễ lệch tải nếu thời gian task chênh lệch.

**Dynamic assignment:** worker rảnh lấy task tiếp theo từ hàng đợi. Có thể cân bằng khi thời lượng không đều, nhưng phát sinh chi phí điều phối, đồng bộ và có thể làm kém locality của dữ liệu.

~~~mermaid
flowchart LR
    Q["Task queue / backlog"] --> A["Worker 0: lấy task"]
    Q --> B["Worker 1: lấy task"]
    Q --> C["Worker 2: lấy task"]
    A --> O["Results kèm taskId"]
    B --> O
    C --> O
    O --> M["Validate + commit + metrics"]
~~~

Nhóm công việc nên đủ lớn để **chi phí dispatch thấp so với thời gian xử lý**, nhưng không quá lớn khiến một nhóm nặng giữ worker bận trong khi các worker khác đã xong.

## 14. TypeScript: giới hạn số tác vụ bất đồng bộ đang chạy

Ví dụ sau cho phép tối đa `limit` lời gọi bất đồng bộ đang xử lý; nó giữ kết quả theo **chỉ mục đầu vào**. Đây là một giải pháp cho concurrency kiểu I/O (gọi mạng, đọc dữ liệu bất đồng bộ). **Nó không tự tạo CPU parallelism** nếu `work` chỉ tính toán đồng bộ trên cùng JavaScript thread.

~~~typescript
async function mapBounded<T, R>(
  items: readonly T[],
  limit: number,
  work: (item: T, index: number) => Promise<R>
): Promise<readonly R[]> {
  if (!Number.isSafeInteger(limit) || limit < 1) {
    throw new Error("limit phải là số nguyên dương");
  }

  const result = new Array<R>(items.length);
  const failures: Array<{ index: number; error: unknown }> = [];
  let nextIndex = 0;

  async function lane(): Promise<void> {
    while (true) {
      // Trong một JS event loop, đoạn này chạy đồng bộ
      // cho đến khi gặp await; mỗi item có một index riêng.
      const index = nextIndex++;
      if (index >= items.length) return;

      try {
        result[index] = await work(items[index], index);
      } catch (error) {
        failures.push({ index, error });
      }
    }
  }

  const active = Math.min(limit, items.length);
  await Promise.all(
    Array.from({ length: active }, () => lane())
  );

  if (failures.length > 0) {
    throw new Error(
      "Có task thất bại ở chỉ mục: " +
      failures.map(f => f.index).join(",")
    );
  }
  return result;
}

// Minh họa với thao tác I/O bất đồng bộ có API giả lập.
async function mockLookup(id: string): Promise<string> {
  return "result:" + id;
}

const ids = ["A", "B", "C", "D", "E"];
// Trong tệp TS chạy với top-level await hoặc bọc trong async function:
async function demoBounded(): Promise<void> {
  const output = await mapBounded(
    ids, 2, async id => mockLookup(id)
  );
  console.log(output);
  // ["result:A", "result:B", "result:C", "result:D", "result:E"]
}
~~~

**Điều được bảo đảm trong ví dụ:** có tối đa hai lời gọi `work` đang chờ hoàn thành từ hàm này và `result[index]` được gán theo đúng input index, không theo thời điểm hoàn thành.

**Điều không được bảo đảm:**

- Không có cơ chế timeout, hủy task hay bảo vệ khỏi `work` không bao giờ hoàn tất.
- Nếu `work` có tác dụng phụ, một task thất bại **không tự rollback** các tác vụ đã thành công.
- Các task vẫn có thể đọc/ghi state chung ở bên ngoài hàm; `mapBounded` không tự tạo lock hoặc transaction.
- Kết quả được trả sau khi toàn bộ task đã kết thúc, nhưng lỗi được báo dưới dạng danh sách chỉ mục; muốn xử lý riêng từng lỗi cần mở rộng kiểu kết quả.
- `Promise` giúp quản lý tác vụ bất đồng bộ, **không chuyển phép tính CPU sang worker thread**.

Đối với CPU-bound work thực sự song song trong JavaScript, cần cơ chế như **Web Workers**, **Node.js worker_threads**, tiến trình riêng hoặc dịch vụ xử lý phân tán. Controller gửi mô tả task và dữ liệu phù hợp đến worker; phần code ở trên có thể dùng để giới hạn số request đến một executor nhưng bản thân nó không phải executor đa luồng.

## 15. Work stealing và nhóm việc theo trọng lượng

Nếu từng task có ước tính thời gian hoặc chi phí, ta có thể phân nhóm dựa trên **trọng lượng** thay vì số lượng task.

Ví dụ:

~~~text
Tasks:
  A(9), B(8), C(2), D(2), E(1), F(1)

Chia số lượng đều:
  Worker 0: A, B, C -> tổng 19
  Worker 1: D, E, F -> tổng 4

Chia dựa trên ước tính:
  Worker 0: A, C, D -> tổng 13
  Worker 1: B, E, F -> tổng 10
~~~

Đây là ví dụ minh họa, không phải thuật toán tối ưu. Một phương pháp thực dụng là **xếp task có ước tính nặng trước**, lần lượt đưa vào nhóm đang có tổng tải nhỏ nhất. Nếu ước tính sai, dynamic queue hoặc **work stealing** (worker rảnh nhận phần việc từ worker bận, khi runtime cho phép) có thể thích hợp hơn.

**Nhưng chia lại tùy ý có thể phá locality và thứ tự.** Nếu một task đọc một chunk lớn đang ở cache của worker, chuyển nó sang worker khác có thể phát sinh chi phí. Nếu task mang state theo khóa, chuyển giữa worker còn phải chuyển ownership và checkpoint an toàn. Work stealing chỉ nên áp dụng với **đơn vị công việc độc lập hoặc có cơ chế chuyển giao đầy đủ**.

### Không tạo một task cho mỗi phép cộng

Nếu cần cộng một triệu cặp số, không nên mặc định tạo một triệu task scheduler. Chi phí queue, dispatch, allocation và synchronization có thể vượt quá thời gian một phép cộng. Thông thường nên **chunk nhiều phần tử thành một task**; kích thước chunk được chọn qua benchmark.

## 16. Phối hợp ba kiểu phân chia trong một pipeline

Một hệ xử lý dữ liệu có thể có các bước:

~~~mermaid
flowchart TD
    A["Sự kiện ngoài: decode / validate"] --> B["Định tuyến theo deviceId"]
    B --> C["Logical partitions + state riêng"]
    C --> D["Tách bước tính toán thuần thành batch"]
    D --> E["Chia batch theo khoảng chỉ mục"]
    E --> F["CPU workers / SIMD kernel"]
    F --> G["Trả kết quả kèm deviceId và version"]
    G --> H["Owner partition kiểm tra và commit"]
    H --> I["Projection / output"]
~~~

Trong thiết kế này:

1. **Theo khóa:** giữ quyền cập nhật state từng thiết bị ở một nơi.
2. **Theo nhóm công việc:** gom nhiều sự kiện hoặc tác vụ để giới hạn số in-flight và cải thiện throughput.
3. **Theo khoảng chỉ mục:** tính toán thuần trên các cột số liên tiếp, dễ chia cho nhiều CPU worker.
4. **Commit về owner:** so version và xác nhận kết quả không stale trước khi cập nhật state có thẩm quyền.

Đây là một phương án có thể dùng, không phải kiến trúc bắt buộc. Nếu phép tính quá rẻ hoặc dữ liệu nhỏ, chi phí chuyển giao hai chiều có thể lớn hơn lợi ích song song.

## 17. Data ownership: phần nào được ghi, phần nào chỉ đọc?

Trước khi chạy nhiều worker, hãy phân loại dữ liệu:

| Loại dữ liệu | Quy tắc sở hữu gợi ý |
| --- | --- |
| Snapshot chỉ đọc | Có thể chia sẻ hoặc sao chép; không được thay đổi giữa lúc worker dùng nếu không có giao thức phiên bản. |
| Vùng output riêng theo `[begin,end)` | Chỉ worker chủ vùng được ghi đến khi công bố. |
| State theo khóa | Một owner có quyền commit tại một thời điểm; những worker khác gửi lệnh/kết quả. |
| Hàng đợi task | Dispatcher cấp task theo định danh; retry/dedup phải có chính sách. |
| Aggregation cục bộ | Worker giữ accumulator riêng; gộp tại một pha có quy tắc. |
| Tài nguyên ngoài như DB/file/network | Phải có transaction, idempotency, lock hoặc giới hạn kết nối phù hợp. |

**Giảm shared mutable state** thường làm bài toán song song dễ suy luận hơn. Nhưng nó không có nghĩa mọi byte đều phải bất biến: worker có thể cập nhật **buffer riêng** hoặc vùng được cấp quyền độc quyền mà vẫn giữ hợp đồng rõ.

### Snapshot và phiên bản

Giả sử worker nhận dữ liệu Position ở phiên bản `v=10`, trong lúc đó world đã cập nhật đến `v=11`. Kết quả tính từ `v=10` không tự có quyền ghi đè `v=11`. Có thể dùng:

- **Version check** khi commit.
- **Double-buffer** cho tick/frame.
- **Command/result có snapshot ID**.
- **Compare-and-set hoặc transaction** nếu nhiều nguồn cập nhật state.

Không có một giao thức duy nhất cho mọi hệ; phải quyết định rõ tính nhất quán cần đạt và cách xử lý kết quả đến muộn.

## 18. Merge, reduction và tính xác định của kết quả

Chia việc chỉ giải quyết phần thực thi. **Gộp kết quả** là một phép biến đổi khác cần hợp đồng riêng.

### 18.1. Ghép theo chỉ mục

Nếu mỗi worker tạo đầu ra cho một khoảng chỉ mục, ghép theo `begin` sẽ giữ đúng thứ tự. Thời điểm worker xong trước hay sau **không được ảnh hưởng vị trí kết quả**.

### 18.2. Gộp trạng thái theo khóa

Nếu mọi khóa chỉ ở một partition, có thể hợp nhất các map theo khóa và **từ chối key trùng ngoài dự kiến**. Nếu cho phép nhiều partition tạo partial aggregate cho cùng khóa, phải định nghĩa phép gộp đúng.

### 18.3. Reduction phải xét tính kết hợp

Với số nguyên toán học, phép cộng có tính kết hợp. Nhưng trong hệ máy, kiểu số nguyên cố định có thể tràn; còn **floating-point** không bảo đảm kết quả giống hệt khi thay thứ tự cộng.

~~~text
Thứ tự 1: (1e16 + -1e16) + 1 = 1
Thứ tự 2: (1e16 + 1) + -1e16 = 0  (do làm tròn)
~~~

Nếu thứ tự merge tùy theo worker hoàn thành, số thực cuối cùng có thể dao động theo lịch chạy. Với yêu cầu reproducible/bitwise-identical, phải chỉ định **thứ tự reduction cố định** hoặc thuật toán số học thích hợp. Với tiền hoặc định mức chính xác, cần dùng kiểu số và đơn vị theo hợp đồng, không tùy tiện đổi sang `float32` chỉ để SIMD.

### Một bảng quyết định merge

| Kết quả | Merge phù hợp | Cảnh báo |
| --- | --- | --- |
| Vector cùng chiều dài | Ghép bằng `begin/end` | Không để hai worker ghi cùng index hoặc bỏ sót index. |
| `count` / tổng nguyên chính xác | Gộp partial counts/sums | Kiểm tra overflow, dedup và phạm vi khóa. |
| Tổng floating-point | Quy định thứ tự và sai số | Thứ tự cộng đổi kết quả làm tròn. |
| Top-K | Gộp candidate rồi chọn lại Top-K | Phải quy định tie-break ổn định. |
| Log/event | Ghép theo sequence có thẩm quyền | Thời gian hoàn thành không phải thứ tự nghiệp vụ. |
| State nhiều khóa có giao dịch chung | Commit qua cơ chế transaction | Chia theo khóa đơn không bảo đảm nguyên tử xuyên khóa. |

## 19. Backpressure, queue và giới hạn tài nguyên

Giả sử input tạo **10.000 task mỗi giây** nhưng worker chỉ hoàn tất **8.000 task mỗi giây**. Nếu không giới hạn, backlog tăng khoảng 2.000 task mỗi giây, kéo theo bộ nhớ, latency và nguy cơ lỗi.

**Bounded concurrency** giới hạn số tác vụ đang chạy nhưng **không tự giới hạn số task đang chờ trong hàng đợi**. Một pipeline thực tế còn cần:

1. **Bounded queue:** kích thước hàng đợi tối đa và chính sách khi đầy.
2. **Backpressure:** yêu cầu producer chậm lại, tạm dừng đọc hoặc điều chỉnh tốc độ.
3. **Timeout/cancellation:** xử lý task treo và kết quả đến muộn.
4. **Retry có chính sách:** backoff, số lần thử và phân biệt lỗi tạm thời/lỗi dữ liệu.
5. **Idempotency:** tránh làm lại side effect không an toàn khi retry.
6. **Dead-letter/quarantine:** lưu task không thể xử lý theo quy tắc vận hành.
7. **Metrics:** queue depth, wait time, processing time, error rate và tuổi dữ liệu.

Không nên xử lý tràn bằng cách âm thầm bỏ dữ liệu nếu hợp đồng yêu cầu không mất bản ghi; cũng không nên retry vô hạn những sự kiện sai schema.

### Chính sách khi có lỗi giữa batch

Một batch có 100 tác vụ: 99 thành công, một thất bại. Hệ thống phải chọn rõ:

- Trả **partial results** kèm danh sách lỗi, nếu consumer chấp nhận.
- Chỉ **publish toàn bộ** sau khi tất cả thành công (tính nguyên tử cần cơ chế phù hợp).
- Retry task lỗi với ID ổn định và bảo vệ tác dụng phụ đã xảy ra.
- Dừng, quarantine hoặc chờ can thiệp theo mức nghiêm trọng.

`Promise.all`, worker pool hay việc chia chỉ mục **không tự bảo đảm rollback**. “Chạy đồng thời” là cơ chế thực thi; “commit toàn phần hay một phần” là hợp đồng dữ liệu/nghiệp vụ.

## 20. ECS, cache và false sharing

### Phân chia chunk ECS

Trong ECS, một system xử lý những entity có `Position` và `Velocity` có thể nhận các chunk chứa cùng tập component. Nếu mỗi chunk chỉ được một worker ghi trong một giai đoạn, quyền sở hữu tương đối rõ.

Nhưng khi entity **thêm/xóa component**, chuyển archetype hoặc bị swap-remove, vị trí vật lý có thể đổi. Không được thay đổi cấu trúc đang được worker duyệt nếu không có hợp đồng đồng bộ; nên áp dụng structural changes tại **điểm an toàn** hoặc dùng một phiên bản/snapshot khác.

### Cache locality

Chia mảng theo `[begin,end)` thường giúp mỗi worker đọc một vùng liên tiếp. Với SoA, mỗi worker có thể quét `x[]` và `vx[]` trong khoảng của mình; compiler có cơ hội dùng SIMD bên trong mỗi worker.

Tuy nhiên nhiều worker đồng thời đọc các mảng lớn có thể cùng bị giới hạn bởi **băng thông RAM**, nên thêm CPU core không đem lại tốc độ tăng tuyến tính.

### False sharing

**False sharing** xảy ra khi các worker ghi vào những biến/vị trí **khác nhau** nhưng nằm trên cùng một cache line. Cache coherence có thể khiến những line đó liên tục chuyển quyền giữa core, làm giảm hiệu năng dù không có tranh chấp logic trên cùng phần tử.

Ví dụ:

~~~text
Cache line chứa out[14], out[15], out[16], out[17], ...

Worker 0 chỉ ghi out[0..15]
Worker 1 chỉ ghi out[16..31]

Hai worker không ghi trùng phần tử, nhưng ranh giới có thể
nằm trong cùng cache line tùy kích thước phần tử/căn chỉnh.
~~~

Với `float64`, một cache line 64 byte chứa tám phần tử nếu nằm đúng ranh giới; kích thước cache line và căn chỉnh tùy phần cứng. Chọn ranh giới chunk hợp lý, tách các bộ đếm thường xuyên được ghi hoặc padding cấu trúc đôi khi giảm false sharing; phải benchmark trước khi phức tạp hóa layout.

**False sharing là vấn đề hiệu năng**, khác với **data race**: race khiến tính đúng/đồng bộ bị vi phạm khi nhiều bên truy cập xung đột thiếu quy tắc; false sharing vẫn có thể xảy ra khi logic ghi hoàn toàn không chồng lấn.

## 21. Tính tải và tốc độ tăng kỳ vọng

Một mô hình chi phí đơn giản:

\[
T_{\text{total}}
\approx T_{\text{partition}}
+ \max_j(T_{\text{worker},j})
+ T_{\text{merge}}
+ T_{\text{sync}}.
\]

Thời gian bị ảnh hưởng bởi **worker chậm nhất**, cộng chi phí phân chia, chuyển dữ liệu, chờ đồng bộ và ghép kết quả. Đây chỉ là mô hình lý tưởng hóa; trên thực tế phần giao tiếp, chờ I/O và thực thi worker có thể chồng lấp.

### Ví dụ cân bằng tải

Hai worker nhận tải có thời gian dự tính:

~~~text
Cách 1:
  Worker 0: 90 ms
  Worker 1: 10 ms
  Makespan: 90 ms (chưa kể overhead)

Cách 2:
  Worker 0: 50 ms
  Worker 1: 50 ms
  Makespan: 50 ms (chưa kể overhead)
~~~

Vì vậy **chia đều số lượng task** không đồng nghĩa **chia đều chi phí thực hiện**. Nhưng tái cân bằng cũng phải giữ các ràng buộc về locality, thứ tự và ownership.

### Amdahl

Nếu một chương trình có 80% thời gian có thể song song hóa hoàn hảo trên bốn worker, phần còn lại không đổi:

\[
S=\frac{1}{(1-0.8)+0.8/4}
=\frac{1}{0.4}=2.5.
\]

Tăng tốc tối đa theo mô hình Amdahl là khoảng **2,5 lần**, không phải bốn lần; thực tế thường thấp hơn do overhead, contention, băng thông và lệch tải.

## 22. Benchmark đúng cả hiệu năng lẫn tính đúng

Một thí nghiệm nên so:

- **Baseline một luồng:** cùng phép xử lý và hợp đồng.
- **Khoảng chỉ mục tĩnh:** dữ liệu đồng đều, ít phụ thuộc.
- **Theo khóa:** phân bố khóa đều và lệch, có hot key.
- **Task queue động:** task ngắn/dài xen kẽ, giới hạn số in-flight.
- **Phương án lai:** partition theo khóa, batch và tách tính toán thuần theo khoảng nếu cần.

### Những biến phải cố định hoặc ghi rõ

| Biến | Vì sao quan trọng |
| --- | --- |
| Số phần tử và kích thước mỗi phần tử | Working set và lượng byte di chuyển thay đổi. |
| Số worker/partition | Tác động đến scheduling, queue và cache. |
| Phân bố chi phí công việc | Lệch tải ảnh hưởng worker chậm nhất. |
| Phân bố khóa | Hot key và collisions có thể gây queue dài. |
| Kích thước batch/chunk | Dispatch quá nhỏ hoặc locality kém khi quá lớn. |
| Tỷ lệ lỗi/retry | Chi phí idempotency, backoff, state thay đổi. |
| Độ chính xác số và thứ tự | Merge khác có thể tạo kết quả khác. |
| Cách truyền/chép buffer | Copy, transfer hoặc shared memory có chi phí khác nhau. |
| Runtime/CPU và môi trường | Số core, băng thông, NUMA, JIT, GC ảnh hưởng kết quả. |

### Chỉ số nên đo

| Metric | Ý nghĩa |
| --- | --- |
| Throughput, phần tử hoặc task/giây | Năng lực xử lý ổn định. |
| End-to-end latency p50/p95/p99 | Thời gian từ nhận đến công bố kết quả. |
| Worker utilization và idle time | Worker có cân bằng tải hay đang chờ? |
| Queue depth và queue wait | Input có vượt khả năng xử lý không? |
| Thời gian partition/merge | Overhead của tổ chức và tổng hợp. |
| Cache misses / bandwidth | Locality và giới hạn phần cứng. |
| Allocations, GC, memory peak | Chi phí copy/buffer/queue. |
| Duplicate/missing results | Hợp đồng tính đúng của partition và retry. |
| Độ lệch kết quả, thứ tự sự kiện | Tính xác định và nhất quán. |

**Đừng chỉ benchmark kernel.** Nếu tính toán trong worker nhanh gấp đôi nhưng phải copy dữ liệu qua lại lâu hơn, toàn pipeline có thể chậm hơn. Với task quá ngắn, chi phí dispatch còn có thể chiếm phần lớn tổng thời gian.

## 23. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `Promise.all` rồi gọi đó là nhiều CPU thread | Hiểu sai khả năng song song | Phân biệt I/O concurrency với worker/thread thực. |
| Chia khoảng có end inclusive không thống nhất | Trùng hoặc mất phần tử | Dùng `[begin,end)` và kiểm tra độ phủ. |
| Chia đều số phần tử nhưng có một task quá nặng | Một worker chậm quyết định makespan | Chunk nhỏ hơn hoặc queue động khi có thể. |
| Cùng khóa xuất hiện trên nhiều owner ghi | Race và vi phạm thứ tự/state | Định tuyến ổn định, một owner commit theo chính sách. |
| Dùng khóa không phản ánh bất biến | Không giữ được nhất quán xuyên thực thể | Chọn phạm vi ownership hoặc transaction phù hợp. |
| Tăng số worker mà quên hot key | Hot key vẫn là điểm nghẽn | Đo skew, tối ưu/separate phần có thể chia. |
| Thay số partition mà không migrate state | Khóa đổi owner, mất/trùng sự kiện | Logical shards, checkpoint, fencing và rebalancing. |
| Retry side effect mà thiếu idempotency | Ghi trùng, gửi thông báo/trừ tiền hai lần | Task ID/event ID và commit có quy tắc. |
| Merge theo thứ tự hoàn thành | Thứ tự đầu ra/số thực không xác định | Merge theo index/sequence và chính sách số học. |
| Shared buffer không phân quyền ghi | Data race hoặc trạng thái nửa chừng | Vùng ghi riêng, snapshot và đồng bộ công bố. |
| Cho rằng hết data race thì không có false sharing | Cache contention vẫn làm chậm | Đo theo cache line, chọn chunk/padding khi cần. |
| Không giới hạn backlog | Bộ nhớ tăng và latency kéo dài | Backpressure, bounded queue và giám sát. |
| Coi command buffer hoặc Promise là transaction | Partial side effects không rollback | Thiết kế transaction, checkpoint hoặc compensation. |
| Chỉ so thời gian worker | Bỏ copy, queue, partition, merge và retry | Đo end-to-end trên workload đại diện. |

## 24. Bài tập và lời giải định hướng

### Bài tập 1 — Chia mảng không trùng

Cho `n=11` phần tử và `k=4` worker. Dùng cách chia cân bằng theo số phần tử trong mục 5. Hãy liệt kê các khoảng nửa mở.

**Đáp án:** `q=2`, `r=3`, nên ba khoảng đầu dài 3 và khoảng cuối dài 2:

~~~text
[0,3), [3,6), [6,9), [9,11)
~~~

Mỗi chỉ mục `0..10` xuất hiện đúng một lần.

### Bài tập 2 — Nhiều worker hơn phần tử

Có ba bản ghi và mười worker yêu cầu. Tại sao không cần tạo mười task rỗng?

**Định hướng:** Chỉ ba khoảng có việc, các worker còn lại không được giao. Overhead khởi tạo/dispatch task rỗng không làm phép tính nhanh hơn; có thể dùng `splitIndexRanges(3,10)` để lấy ba khoảng.

### Bài tập 3 — Chọn khóa partition

Một hệ nhận sự kiện nhiệt độ từ thiết bị, cần giữ trạng thái cuối cùng theo `deviceId`. Chọn phân chia theo `eventId` hay `deviceId`?

**Đáp án:** `deviceId` phù hợp với ownership của state. Chọn `eventId` khiến các sự kiện cùng thiết bị có thể đến nhiều owner. Tuy nhiên still phải quy định sequence, retry và event đến muộn.

### Bài tập 4 — Chuyển tiền giữa hai tài khoản

Hệ phân chia mỗi event theo `accountId`, nhưng một giao dịch chuyển tiền liên quan tới cả tài khoản A và B. Định tuyến riêng từng phần của giao dịch có đảm bảo nguyên tử không?

**Đáp án:** Không. Bất biến liên quan **hai khóa** cần điều phối/transaction hoặc mô hình ledger, idempotency và giao thức commit phù hợp. Không được coi single-owner-per-key là transaction xuyên khóa.

### Bài tập 5 — Một key nóng

90% sự kiện thuộc cùng `deviceId`; 10% còn lại phân tán đều giữa 99 khóa khác. Tăng worker từ 4 lên 16 có chắc tăng throughput theo bốn lần?

**Định hướng:** Không. Khóa nóng vẫn có thể nằm ở một partition tuần tự, trong khi các worker khác rảnh. Cân nhắc batching, tối ưu state owner hoặc tách phép tính thuần có thể song song; không phá thứ tự cập nhật state của key.

### Bài tập 6 — Task không đồng đều

Có sáu task với thời gian ước lượng `[9,8,2,2,1,1]` đơn vị và hai worker. Vì sao chia ba task đầu cho worker 0, ba task cuối cho worker 1 thường kém?

**Đáp án:** Tổng tải là 19 và 4, makespan theo mô hình tĩnh là 19. Một cách phân công gần cân bằng hơn có tổng khoảng 12 và 11 hoặc 13 và 10, tùy chia nhóm. Chỉ số thực tế còn có scheduling overhead và locality.

### Bài tập 7 — Kết quả đến đảo thứ tự

Hai worker tính các khoảng `[0,5)` và `[5,10)`. Worker xử lý khoảng sau hoàn thành trước. Ghép kết quả bằng cách `append` theo thời điểm hoàn thành có đúng không?

**Đáp án:** Không nếu output cần giữ thứ tự chỉ mục. Phải ghép theo `begin/end`; kết quả tới trước hay sau không được thay vị trí đầu ra.

### Bài tập 8 — Floating-point reduction

Một worker tính tổng phần đầu, worker khác tính tổng phần sau của mảng chứa `[1e16, 1, -1e16]`. Vì sao thứ tự gộp partial sums có thể cho kết quả khác scalar?

**Định hướng:** Floating-point bị làm tròn và không kết hợp tuyệt đối. Nếu cần tái lập bitwise, phải định nghĩa thứ tự reduction hoặc thuật toán số phù hợp; nếu dùng dung sai phải công bố mức sai số.

### Bài tập 9 — Concurrency giới hạn và backlog

Mỗi giây producer tạo 1.200 task, worker pool hoàn thành 1.000 task và không có giới hạn queue. Sau 60 giây, backlog tăng xấp xỉ bao nhiêu task nếu tốc độ không đổi?

**Đáp án:** Khoảng `(1200 - 1000) × 60 = 12.000` task. Giới hạn số worker đang chạy không đủ; cần backpressure, bounded queue hoặc tăng năng lực xử lý.

### Bài tập 10 — Phân chia ECS theo chunk

Một system ECS xử lý `Position + Velocity` theo các chunk. Trong lúc worker đang duyệt, system khác thực hiện swap-remove và chuyển entity giữa archetype. Điều gì có thể sai?

**Định hướng:** Row/index có thể đổi, iterator/span mất hiệu lực, Position và Velocity bị lệch entity hoặc worker dùng snapshot không nhất quán. Cần pha structural change, ownership chunk, snapshot/version và cập nhật mọi ánh xạ.

## 25. Checklist trước khi triển khai

1. **Đầu vào có hợp đồng gì?** Kiểu số, ID, khóa, thứ tự, dữ liệu thiếu, số phần tử và đơn vị.
2. **Đơn vị xử lý độc lập là gì?** Chỉ mục, key, task hay một nhóm có phụ thuộc?
3. **Mỗi worker được đọc/ghi gì?** Có buffer riêng, snapshot hay single owner per key không?
4. **Phép chia có phủ đủ không?** Chỉ mục/khóa/task có bị mất hoặc trùng?
5. **Thứ tự nào quan trọng?** Thứ tự theo index, theo key, theo event hay hoàn toàn độc lập?
6. **Chi phí từng phần có đều không?** Có hot key hoặc task rất dài khiến worker khác rảnh không?
7. **Khi worker/partition thay đổi thì sao?** State migration, checkpoint, epoch và retry có được định nghĩa không?
8. **Lỗi/timeout được xử lý thế nào?** Retry, idempotency, partial results, dead-letter và backpressure.
9. **Merge có giữ đúng nghĩa không?** Tính xác định, sai số floating-point, tràn số và transaction xuyên khóa.
10. **Đã benchmark end-to-end chưa?** Bao gồm partition, copy, queue, kernel, sync, merge và output.

Nếu chưa trả lời được các câu hỏi này, **đừng tăng số worker trước khi định nghĩa ownership và phép ghép kết quả**. Một phiên bản tuần tự rõ ràng thường là baseline tốt nhất để kiểm chứng tính đúng.

## 26. Tổng kết

- **Phân chia theo khoảng chỉ mục** phù hợp với dữ liệu có thứ tự và phép tính độc lập theo phần tử. Dùng khoảng nửa mở, kiểm tra không trùng/không thiếu và ghép kết quả theo vị trí gốc.
- **Phân chia theo khóa** phù hợp khi state có **chủ sở hữu theo entity hoặc khóa nghiệp vụ**. Cùng khóa cần cùng partition, nhưng thứ tự, retry, idempotency và rebalancing vẫn cần hợp đồng riêng.
- **Phân chia theo nhóm công việc** hữu ích khi các task có thời lượng khác nhau. Dynamic scheduling và bounded concurrency giúp cân bằng tải, nhưng không tự tạo CPU parallelism hay transaction.
- **Có thể phối hợp ba cách:** hash theo key, gom batch, rồi chia kernel số học thành các khoảng cho CPU workers; commit về owner sau khi kiểm tra version.
- **Quyền sở hữu và ranh giới mutation quyết định tính đúng.** Buffer riêng, single writer, snapshot và giai đoạn merge thường dễ lý giải hơn nhiều worker cùng sửa một object graph.
- **Cân bằng tải không chỉ là chia đều số bản ghi.** Hot key, task nặng, cache locality, false sharing, băng thông và overhead truyền dữ liệu giới hạn tốc độ.
- **Đúng trước, đo sau:** đảm bảo độ phủ, thứ tự, ID, kết quả và chính sách lỗi; chỉ giữ chiến lược phân chia có lợi khi benchmark toàn pipeline.

**Câu hỏi chốt:** Với một công việc muốn chạy trên nhiều worker, bạn có thể chỉ ra **đơn vị dữ liệu nào thực sự độc lập, vì sao nên chia theo chỉ mục/khóa/nhóm công việc, ai sở hữu trạng thái, cách merge giữ đúng kết quả và phép đo nào chứng minh việc phân chia có lợi** hay không?
