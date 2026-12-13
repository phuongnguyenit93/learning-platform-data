# Xác định giả thuyết, chỉ số và đường cơ sở trước khi đo

Trong một hệ thống xử lý dữ liệu, thay `Array.filter()` bằng vòng `for`, chuyển dữ liệu từ **AoS** sang **SoA**, gộp nhiều vòng lặp, dùng ECS hay viết SIMD có thể là những hướng tối ưu hấp dẫn. Tuy nhiên, việc mã nguồn *trông* đơn giản hơn hoặc dùng ít lệnh hơn không tự chứng minh ứng dụng nhanh hơn. Cùng một thay đổi có thể giảm thời gian tính toán nhưng tăng chi phí cấp phát, chuyển đổi layout, truy cập bộ nhớ hoặc đồng bộ giữa các luồng.

Để tối ưu có cơ sở, trước mỗi phép đo cần xác định ba điều: **giả thuyết nào đang được kiểm chứng, chỉ số nào phản ánh kết quả cần cải thiện và đường cơ sở (*baseline*) là gì**. Nếu thiếu một trong ba, benchmark dễ trở thành cuộc chạy đua tìm con số đẹp nhưng không trả lời được câu hỏi sản phẩm hoặc kỹ thuật ban đầu.

Trong **Data Oriented Programming (DOP)**, hợp đồng dữ liệu rõ ràng, việc giảm trạng thái biến đổi và tách xử lý khỏi mô hình dữ liệu giúp kiểm soát thí nghiệm tốt hơn. Ta có thể giữ cùng một tập đầu vào và cùng một hợp đồng đầu ra, rồi thay đúng một yếu tố như đường duyệt dữ liệu, bố trí bộ nhớ hoặc kích thước batch. Bài thuộc chương **Đo hiệu năng**, trình bày phương pháp từ việc đặt giả thuyết tới thiết kế baseline, thực hiện thí nghiệm, đọc kết quả và quyết định có nên giữ tối ưu.

> **Nguyên tắc:** Đo hiệu năng không bắt đầu từ đồng hồ bấm giờ. Nó bắt đầu từ câu hỏi **“điều gì đang chậm, vì sao có thể chậm và cải thiện nào đủ đáng giá mà vẫn đúng hợp đồng?”**. Một giả thuyết tốt phải có khả năng bị dữ liệu bác bỏ; một baseline tốt phải đủ rõ để người khác tái hiện.

## 1. Tách mục tiêu sản phẩm, vấn đề quan sát và giả thuyết kỹ thuật

Ba tầng này thường bị trộn lẫn:

| Tầng | Ví dụ trong nền tảng học tập | Cần trả lời |
|---|---|---|
| **Mục tiêu sản phẩm** | Trang báo cáo tiến độ phản hồi nhanh trong giờ cao điểm. | Người dùng cần trải nghiệm gì, trong điều kiện nào? |
| **Hiện tượng quan sát** | Độ trễ p95 của API tăng khi số bản ghi đạt hàng triệu. | Chỉ số nào đang xấu, ở đâu và từ khi nào? |
| **Giả thuyết kỹ thuật** | Pipeline quét dữ liệu ba lượt và tạo mảng trung gian, gây cấp phát và GC không cần thiết. | Nếu thay đổi một cơ chế cụ thể, kết quả nào có thể cải thiện? |

“Dùng SIMD để tăng hiệu năng” là **ý định thực hiện**, chưa phải giả thuyết. “Chuyển sang SoA chắc chắn nhanh hơn” là **khẳng định chưa được kiểm chứng**. Trái lại, câu sau có thể thử nghiệm:

> Với cùng 300.000 bản ghi và truy vấn lọc theo khóa học, thay pipeline `filter → filter → reduce` bằng một vòng quét sẽ giảm số mảng trung gian và có khả năng giảm thời gian xử lý phần tổng hợp. Ta so sánh hai phiên bản trên cùng dữ liệu, xác minh cùng kết quả, đo phân bố thời gian và lưu lượng cấp phát; nếu chênh lệch không ổn định hoặc độ trễ đầu cuối không cải thiện đủ ngưỡng, không xem giả thuyết được ủng hộ.

Giả thuyết trên nêu **nguyên nhân có thể**, **can thiệp**, **đầu ra quan sát được** và **điều kiện bác bỏ**. Nó không tự tuyên bố phiên bản mới sẽ thắng mọi kích thước và mọi tỷ lệ bản ghi khớp.

## 2. Viết giả thuyết có thể bác bỏ

Một khuôn mẫu thực dụng:

```text
Với [workload, dữ liệu, cấu hình cụ thể],
chúng tôi quan sát [chỉ số và hiện tượng tại baseline].
Vì [cơ chế nghi ngờ / bằng chứng profile],
nếu đổi [một biến kỹ thuật],
thì [chỉ số chính] sẽ cải thiện ít nhất [ngưỡng],
trong khi [tính đúng và guardrails] vẫn được giữ.
Nếu [điều kiện không đạt], bác bỏ hoặc điều chỉnh giả thuyết.
```

Ví dụ một đề xuất cụ thể, với các ngưỡng **minh họa để lập kế hoạch, không phải kết quả đo**:

| Thành phần thí nghiệm | Nội dung dự kiến |
|---|---|
| Đối tượng | Kernel tổng hợp `matched`, `completed`, `totalSeconds` theo `courseId`. |
| Workload | 300.000 bản ghi, 10% cùng `courseId`, Node.js trên cùng máy và cùng dữ liệu. |
| Baseline | Ba bước `filter`, `filter`, `reduce` theo mô hình hiện tại. |
| Can thiệp | Một vòng quét `for`, không tạo hai mảng lọc trung gian. |
| Chỉ số chính | Thời gian mỗi lần tổng hợp sau warm-up, đánh giá trung vị qua nhiều lượt. |
| Chỉ số giải thích | Allocation/operation, thời gian GC, CPU nếu profiler đo được. |
| Guardrails | Kết quả cùng giá trị, không mất bản ghi; bộ nhớ đỉnh và độ trễ API không xấu quá ngân sách đã đặt. |
| Tiêu chí chấp nhận thí điểm | Ví dụ giảm trung vị ít nhất 15%, lặp lại ổn định qua các lần chạy độc lập. |
| Điều kiện bác bỏ | Không tái hiện được mức cải thiện, kết quả sai hoặc overhead khác làm tổng thể xấu đi. |

Ngưỡng 15% **không phải định luật kỹ thuật**. Nhóm cần chọn ngưỡng theo giá trị sản phẩm, sai số phép đo, chi phí triển khai và độ phức tạp bảo trì. Một cải thiện 3% có thể rất quan trọng ở tuyến xử lý chiếm hàng nghìn CPU-giờ mỗi ngày, nhưng không đáng đánh đổi tính rõ ràng ở một chức năng chỉ chạy vài lần.

## 3. Xác định đơn vị công việc và hợp đồng tính đúng trước khi tính thời gian

Không thể so sánh tốc độ công bằng khi hai implementation giải quyết **hai bài toán khác nhau**. Ví dụ, với dữ liệu tiến độ:

```ts
type ProgressRow = Readonly<{
  id: number;
  courseId: string;
  completed: boolean;
  secondsSpent: number;
}>;

type Summary = Readonly<{
  matched: number;
  completed: number;
  totalSeconds: number;
}>;
```

Giả sử yêu cầu là lọc những dòng có `courseId === "DOP"`, sau đó đếm tổng dòng khớp, số dòng được đánh dấu hoàn thành và tổng giây học. Khi đó **một operation** là “nhận toàn bộ tập `ProgressRow[]`, trả một `Summary` cho khóa học DOP”. Mỗi operation phải xử lý cùng số dòng, cùng điều kiện, cùng miền số và cùng quy tắc lỗi.

Phân biệt một số đơn vị thường gặp:

- **Một record:** một bản ghi vật lý hoặc một entity logic; cần nêu rõ vì có thể có bản ghi trùng trong event log.
- **Một operation/request:** một lời gọi nghiệp vụ hoàn chỉnh, có thể xử lý nhiều record và nhiều bước I/O.
- **Một batch:** một tập record được xử lý trong một lượt; phải ghi kích thước batch và số batch/operation.
- **Một event:** một thay đổi nghiệp vụ, có thể khác một bản ghi trạng thái hiện tại.
- **Một byte:** số byte payload hay cả metadata/framing? Phải nêu rõ loại nào.

Nếu phiên bản mới bỏ kiểm tra dữ liệu lỗi mà phiên bản cũ thực hiện, hoặc chỉ đếm event `completed` thay vì học viên/bài hoàn thành duy nhất, nó có thể nhanh hơn nhưng **không tương đương về hợp đồng**. Phép đối chiếu tính đúng phải thực hiện *trước* khi lấy thời gian làm căn cứ quyết định.

## 4. Workload đại diện quan trọng hơn một mảng thử nghiệm đẹp

Một benchmark phải mô tả **phân bố đầu vào**, không chỉ số lượng phần tử. Với cùng n = 1 triệu dòng, chi phí lọc có thể khác khi 1%, 10% hay 90% dòng khớp; nhánh, cache, số phần tử được copy và lượng dữ liệu kết quả đều thay đổi.

| Kích thước/tính chất | Giá trị nên thử | Vì sao quan trọng |
|---|---|---|
| **Quy mô n** | Ví dụ 1.000, 100.000, 1.000.000 bản ghi | Dữ liệu nhỏ thường nằm trong cache; dữ liệu lớn có thể bị giới hạn băng thông RAM. |
| **Tỷ lệ chọn** | 1%, 10%, 50%, 90% | Kiểm tra nhánh, lượng dữ liệu trung gian và độ chọn lọc. |
| **Độ rộng bản ghi** | Ít cột số so với object có chuỗi và metadata | Số byte tải và số lần truy cập gián tiếp khác nhau. |
| **Thứ tự dữ liệu** | Theo nhóm, xen kẽ, ngẫu nhiên có seed | Ảnh hưởng dự đoán nhánh và locality. |
| **Tần suất đọc/ghi** | 95/5 hoặc 50/50 nếu đúng tải thật | Index, snapshot và bộ nhớ dùng chung chịu chi phí khác nhau. |
| **Kích thước batch** | 1, 100, 10.000 hay theo tải thật | Phân bổ overhead I/O, bộ nhớ đỉnh và độ trễ công bố. |
| **Mức đồng thời** | 1, 8, 32 client hoặc theo vận hành | Contention, queueing, GC và thông lượng có thể thay đổi mạnh. |
| **Trạng thái cache** | Cold, warmed cache, dữ liệu có/không nằm trong RAM | Không trộn cold start và steady-state vào cùng một kết luận. |

Nếu người dùng chủ yếu xem **tiến độ một học viên**, benchmark quét toàn bộ dữ liệu là không đủ; phải so với đường tra chỉ mục theo học viên. Nếu hệ thống chủ yếu chạy báo cáo hàng đêm trên gần toàn bộ dữ liệu, full scan theo SoA hoặc xử lý theo lô có thể quan trọng hơn index cho một khóa hiếm.

**Workload tổng hợp (*synthetic*)** phù hợp để cô lập một cơ chế nhưng thường không đại diện tất cả tính chất dữ liệu thật. Khi có thể, hãy dùng một tập được ẩn danh hoặc sinh dữ liệu theo **phân bố đã đo** từ sản xuất, với seed, phiên bản generator và quy tắc khử thông tin nhạy cảm được quản lý rõ ràng.

## 5. Đường cơ sở là cả một hồ sơ, không phải một con số

**Baseline** là phiên bản tham chiếu của mã, dữ liệu và môi trường đo, cùng các chỉ số được quan sát. Chỉ ghi “baseline = 32 ms” là thiếu: 32 ms cho bao nhiêu dòng, thực hiện công việc gì, trên CPU nào, lúc warm hay cold, ở lần chạy thứ mấy?

Một hồ sơ baseline tối thiểu nên có:

1. **Phiên bản thực thi:** commit/build, cờ tối ưu, runtime và các biến cấu hình ảnh hưởng thuật toán.
2. **Dữ liệu:** nguồn dữ liệu hoặc seed generator, số record, schema, phân bố khóa, tỷ lệ kết quả khớp, kích thước byte thực tế.
3. **Môi trường:** CPU, số lõi, RAM, hệ điều hành, phiên bản Node/JDK/compiler, GC và giới hạn tài nguyên/container.
4. **Điều kiện chạy:** cold/warm, số lần warm-up, số lượt đo, concurrency, tải nền, cache và trạng thái I/O.
5. **Kết quả đúng:** checksum hoặc expected output, số trường hợp bị từ chối và quy tắc sai số.
6. **Phân bố kết quả:** ít nhất số lần đo, trung vị, p95/p99 nếu mẫu đủ lớn, min/max và biến thiên giữa các lần chạy độc lập.
7. **Chi phí tài nguyên:** CPU, cấp phát, GC, bộ nhớ đỉnh, băng thông/đọc đĩa hoặc chỉ số profile liên quan.

Đừng thay đổi baseline trong lúc thí nghiệm rồi dùng kết quả cũ để so: khi runtime, dữ liệu, cấu hình CPU hoặc logic nghiệp vụ thay đổi, phép đo cũ có thể không còn cùng điều kiện. Có thể lưu baseline qua mỗi phát hành, nhưng khi báo cáo **cải thiện của một thay đổi**, cần giữ so sánh cùng môi trường hoặc nêu rõ các yếu tố đã thay đổi.

## 6. Chọn chỉ số chính và chỉ số bảo vệ

Chỉ số đo phải phản ánh câu hỏi. Một số khái niệm dễ nhầm:

| Chỉ số | Đơn vị thông dụng | Ý nghĩa | Rủi ro diễn giải |
|---|---|---|---|
| **Latency** | ms/request, ms/batch | Thời gian hoàn thành một operation. | Một giá trị trung bình có thể che tail latency. |
| **Throughput** | request/s, record/s, MiB/s | Lượng công việc hoàn thành mỗi đơn vị thời gian. | Đếm request không cùng khối lượng sẽ gây hiểu nhầm. |
| **CPU time/utilization** | CPU-ms, % mỗi lõi | Tài nguyên tính toán tiêu thụ. | CPU cao có thể do công việc hữu ích hoặc busy wait/GC. |
| **Allocation rate** | MB/s hoặc byte/operation | Tốc độ cấp phát dữ liệu mới. | Không bằng live set và không tự kết luận về GC pause. |
| **Heap/RSS/peak** | MiB | Dung lượng đang dùng hoặc bộ nhớ đỉnh. | RSS, heap used và off-heap là các phạm vi khác nhau. |
| **GC** | số lần, ms pause, % CPU | Công việc thu gom rác. | Thấp hơn không nhất thiết nhanh hơn nếu thuật toán tốn CPU hơn. |
| **Cache miss / bandwidth** | miss, %, GiB/s | Dấu hiệu locality và áp lực bộ nhớ. | Cần đọc kèm số phép truy cập và đặc điểm phần cứng. |
| **I/O** | bytes/s, số read/write, thời gian chờ | Chi phí truy xuất lưu trữ/mạng. | Byte truyền nhỏ hơn chưa chắc latency nhỏ hơn. |
| **Correctness** | lỗi/operation, sai khác output | Đảm bảo phép tối ưu vẫn làm đúng công việc. | Không phải chỉ số được phép hy sinh để đạt tốc độ. |

Một thí nghiệm nên chọn **một chỉ số thành công chính** (*primary metric*) phù hợp mục tiêu, cùng vài chỉ số phụ giải thích cơ chế và **guardrails** bảo vệ tính đúng, bộ nhớ, độ trễ hoặc chi phí.

Ví dụ, với API đọc tiến độ, chỉ số chính có thể là **p95 latency đầu cuối dưới mức tải mục tiêu**; throughput và p99 là guardrails. Với job tính toán ban đêm, chỉ số chính có thể là **thời gian hoàn thành job** hoặc **record/s**, còn peak memory là giới hạn để không bị OOM. Với kernel SIMD, có thể đo `ns/element`, nhưng cần kiểm tra xem cải thiện này có thực sự tác động tới job hoặc API hay không.

## 7. Hiểu trung bình, trung vị, p95 và p99

Với một tập n phép đo thời gian đã **sắp xếp tăng dần**, percentile theo quy ước *nearest rank* tại tỷ lệ q có thể lấy phần tử thứ `ceil(q × n)` (đếm từ 1). Ví dụ, với 100 phép đo, p95 là giá trị thứ 95 của dãy đã sắp xếp theo quy ước này.

```text
10 lần đo (ms), đã sắp xếp:
  8, 8, 9, 9, 10, 10, 11, 12, 14, 45

Trung bình = (8+8+9+9+10+10+11+12+14+45)/10 = 13,6 ms
Trung vị   = (10+10)/2 = 10 ms
p90 theo nearest-rank = phần tử thứ 9 = 14 ms
p95 theo nearest-rank = phần tử thứ 10 = 45 ms
```

Số `45 ms` là một giá trị đuôi lớn; dùng **trung bình 13,6 ms** một mình có thể che sự thật rằng đa số lần chạy gần 8–12 ms nhưng có một lần chậm đáng kể. Ngược lại, với **chỉ 10 mẫu**, ước lượng p95 rất thiếu ổn định; không nên suy đoán p99 đáng tin từ vài chục request. Các thư viện thống kê có thể dùng nhiều cách nội suy percentile khác nhau, nên báo cáo cần ghi **quy ước và số mẫu**.

Đặc biệt quan trọng:

- **Không cộng các percentile:** p95 của bước A cộng p95 bước B **không nhất thiết bằng** p95 của toàn request. Phải đo trực tiếp latency đầu cuối.
- **Không lấy trung bình các p95 của từng nhóm** rồi gọi đó là p95 của toàn bộ traffic nếu số mẫu và phân bố khác nhau.
- **Latency theo request** khác thời gian CPU của một hàm; request có thể chờ queue, mutex, GC, đĩa hoặc mạng.
- **Thông lượng và latency** có thể cùng xấu đi khi hệ thống bị bão hòa; phải ghi mức tải và số request đang đồng thời.

Nếu nghiên cứu regression nhỏ, hãy dùng nhiều lượt chạy độc lập và khoảng biến thiên/độ tin cậy phù hợp, thay vì coi chênh lệch dưới nhiễu đo là bằng chứng chắc chắn.

## 8. Ví dụ xuyên suốt: baseline lọc và tổng hợp nhiều lượt

Ta cần đếm số dòng thuộc khóa học `DOP`, số dòng `completed` và tổng số giây học. Một implementation rõ ràng nhưng tạo mảng trung gian là:

```js
function summarizeBaseline(rows) {
  const selected = rows.filter(row => row.courseId === "DOP");
  return {
    matched: selected.length,
    completed: selected.filter(row => row.completed).length,
    totalSeconds: selected.reduce(
      (sum, row) => sum + row.secondsSpent, 0
    )
  };
}
```

Phiên bản ứng viên thực hiện một vòng lặp và dùng accumulator cục bộ:

```js
function summarizeOnePass(rows) {
  let matched = 0;
  let completed = 0;
  let totalSeconds = 0;

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    if (row.courseId !== "DOP") continue;
    matched++;
    if (row.completed) completed++;
    totalSeconds += row.secondsSpent;
  }
  return { matched, completed, totalSeconds };
}
```

Về thuật toán, cả hai đều xét n dòng và có thời gian **O(n)**; phiên bản baseline tạo mảng `selected` và một mảng thứ hai khi lọc trạng thái hoàn thành, còn one-pass không tạo hai mảng trung gian đó. Tuy nhiên, **ít mảng hơn không bảo đảm nhanh hơn trong mọi runtime**: JIT, cache, tỷ lệ dữ liệu khớp, branch prediction và overhead lệnh đều góp phần quyết định.

Với những dòng đầu vào có `secondsSpent` là số nguyên không âm, tổng nằm trong `Number.MAX_SAFE_INTEGER`, và `completed` là boolean hợp lệ, hai hàm có cùng kết quả cho phép toán này. Một pipeline sản xuất cần **xác thực hợp đồng đầu vào ở ranh giới**; việc ví dụ benchmark giả định dữ liệu đã hợp lệ không cho phép bỏ validation khỏi hệ thống mà vẫn gọi là cùng công việc.

## 9. Chương trình đo tối thiểu có thể chạy với Node.js

Ví dụ sau tự chứa, dùng Node.js 20+ và thư viện chuẩn. Dữ liệu được tạo **một lần ngoài đoạn đo**, có phân bố xác định, hai hàm được làm nóng trước, thứ tự chạy A/B được luân phiên để giảm một phần sai lệch do vị trí chạy, và kết quả được kiểm tra bằng `assert`.

```js
// measure.mjs — chạy với Node.js 20+.
import assert from "node:assert/strict";
import { performance } from "node:perf_hooks";

const count = Number(process.argv[2] ?? 300_000);
const matchPercent = Number(process.argv[3] ?? 10);

if (!Number.isSafeInteger(count) || count < 1_000 ||
    count > 5_000_000 || !Number.isInteger(matchPercent) ||
    matchPercent < 0 || matchPercent > 100) {
  throw new Error("Dùng: node measure.mjs <count> <matchPercent 0..100>");
}

function makeRows(n, percent) {
  const data = new Array(n);
  for (let i = 0; i < n; i++) {
    data[i] = {
      id: i,
      learnerId: "L-" + (i % 10_000),
      courseId: i % 100 < percent ? "DOP" : "OTHER",
      completed: i % 3 === 0,
      secondsSpent: i % 17
    };
  }
  return data;
}

function summarizeBaseline(rows) {
  const selected = rows.filter(row => row.courseId === "DOP");
  return {
    matched: selected.length,
    completed: selected.filter(row => row.completed).length,
    totalSeconds: selected.reduce((s, row) => s + row.secondsSpent, 0)
  };
}

function summarizeOnePass(rows) {
  let matched = 0;
  let completed = 0;
  let totalSeconds = 0;
  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    if (row.courseId !== "DOP") continue;
    matched++;
    if (row.completed) completed++;
    totalSeconds += row.secondsSpent;
  }
  return { matched, completed, totalSeconds };
}

function percentile(sorted, q) {
  const index = Math.max(0, Math.ceil(q * sorted.length) - 1);
  return sorted[index]; // nearest-rank, đã sắp xếp tăng dần.
}

function summarizeTimes(values) {
  const sorted = [...values].sort((a, b) => a - b);
  return {
    count: sorted.length,
    medianMs: percentile(sorted, 0.5).toFixed(3),
    p95Ms: percentile(sorted, 0.95).toFixed(3),
    minMs: sorted[0].toFixed(3),
    maxMs: sorted[sorted.length - 1].toFixed(3)
  };
}

const rows = makeRows(count, matchPercent);
const expected = summarizeBaseline(rows);
assert.deepStrictEqual(summarizeOnePass(rows), expected);

const algorithms = {
  baseline: summarizeBaseline,
  onePass: summarizeOnePass
};

// Warm-up nằm ngoài khoảng đo chính.
for (let i = 0; i < 15; i++) {
  for (const fn of Object.values(algorithms)) fn(rows);
}

const times = { baseline: [], onePass: [] };
let checksum = 0; // Tiêu thụ kết quả để tránh benchmark rỗng.

for (let round = 0; round < 40; round++) {
  const order = round % 2 === 0
    ? ["baseline", "onePass"]
    : ["onePass", "baseline"];

  for (const name of order) {
    const start = performance.now();
    const result = algorithms[name](rows);
    const elapsed = performance.now() - start;

    assert.deepStrictEqual(result, expected); // Ngoài đoạn đo thời gian.
    times[name].push(elapsed);
    checksum += result.completed + result.totalSeconds;
  }
}

console.log(JSON.stringify({
  count, matchPercent, expected,
  baseline: summarizeTimes(times.baseline),
  onePass: summarizeTimes(times.onePass),
  checksum
}, null, 2));
```

Chạy trong thư mục chứa file minh họa:

```text
node measure.mjs 300000 10
node measure.mjs 300000 90
node measure.mjs 1000000 10
```

Chương trình **in ra số đo thực tế của máy đang chạy**, không gắn trước kết luận thắng/thua. `checksum` giúp bảo đảm kết quả được tiêu thụ và quan sát được, nhưng trong benchmark phức tạp hơn nên dùng công cụ chuyên dụng để kiểm soát tối ưu hóa, tập kết quả và overhead. Đối với Java, có thể dùng **JMH**; đối với Node.js, có thể dùng các công cụ benchmark/profiler tương ứng.

**Giới hạn của ví dụ:** 40 lượt trong cùng một process chưa cung cấp độ tin cậy thống kê cao cho mọi workload; `performance.now()` có độ phân giải và overhead riêng; GC, CPU scaling, JIT và cache có thể làm nhiễu kết quả. Không coi các con số này là chuẩn sản phẩm. Nên lặp lại theo nhiều **process độc lập**, đo allocation/GC bằng công cụ phù hợp và kiểm chứng trên dữ liệu/phần cứng đại diện.

## 10. Đọc kết quả: chênh lệch, speedup và ý nghĩa thực tế

Nếu phiên bản cơ sở có thời gian `T_base` và bản ứng viên có `T_new`, thường tính:

```text
Tỷ lệ giảm thời gian (%) = (T_base - T_new) / T_base × 100
Speedup (lần)           = T_base / T_new
```

Ví dụ **giả định minh họa**, không phải số liệu của chương trình trên: `T_base = 120 ms`, `T_new = 90 ms` thì thời gian giảm **25%**, speedup khoảng **1,33×**. Đây là giảm thời gian của **operation đã đo**, không tự chuyển thành giảm 25% độ trễ toàn API.

| Tình huống kết quả | Cách diễn giải ban đầu | Hành động tiếp theo |
|---|---|---|
| Thời gian kernel giảm rõ, allocation giảm, kết quả đúng | Phù hợp cơ chế dự đoán | Lặp trên nhiều process và đo API/job đầu cuối. |
| Thời gian hai bản gần nhau trong vùng nhiễu | Chưa có bằng chứng cải thiện đáng tin | Tăng số lượt đo, xem profile, cân nhắc giữ bản dễ hiểu. |
| Kernel giảm nhưng API không đổi | Kernel có thể không phải bottleneck chính | Đo thời gian I/O, parse, queue, DB và serialization. |
| Trung vị tốt lên, p99 xấu đi | Có thể xuất hiện tail latency/GC hoặc contention | Xem mẫu đủ lớn, trace và guardrail p99. |
| Một kích thước thắng, kích thước khác thua | Tối ưu phụ thuộc cache, nhánh hoặc overhead | Xác định workload mục tiêu; cân nhắc rẽ nhánh theo kích thước nếu đáng. |
| Kết quả khác nhau | Thí nghiệm chưa hợp lệ | Sửa tính đúng hoặc cập nhật hợp đồng trước khi nói tới speedup. |

**Không nên so tỷ lệ giảm của hai percentile như thể mỗi request đều nhanh đúng tỷ lệ đó**. Percentile phản ánh phân bố; những request ở p95 của hai phiên bản chưa chắc là cùng một tập request. Với hệ thống phục vụ người dùng, đo trực tiếp phân bố latency trên tải thật quan trọng hơn một tỷ lệ cải thiện duy nhất.

## 11. Tránh nhiễu: warm-up, GC, CPU, cache và thứ tự chạy

Một benchmark là một **thí nghiệm có biến gây nhiễu** (*confounders*). Mỗi biến có thể tạo ra chênh lệch không đến từ thuật toán:

| Nguồn nhiễu | Tác động có thể có | Cách hạn chế |
|---|---|---|
| **JIT warm-up** | Code mới chạy lần đầu chậm hơn code đã biên dịch tối ưu. | Phân biệt cold/steady-state, warm-up hai biến thể theo quy trình nhất quán. |
| **GC** | Một lần thu gom chen vào một mẫu latency. | Ghi log/profile GC, đo nhiều lượt; không ép GC tùy tiện để làm đẹp kết quả. |
| **CPU frequency/thermal** | Turbo, nhiệt độ và nguồn điện làm nhịp CPU thay đổi. | Chạy trên máy ổn định, ghi chính sách nguồn/nhiệt nếu có. |
| **Cache và page cache** | Bản chạy sau được hưởng dữ liệu đang nóng trong cache. | Luân phiên thứ tự A/B, thử cả cold/warm khi có ý nghĩa. |
| **Tải nền và lịch hệ điều hành** | Thread bị ngắt hoặc tranh CPU, RAM, I/O. | Giảm tải nền, dùng môi trường đo tương đối ổn định, lặp nhiều lần. |
| **Cấp phát và heap size** | Khác cỡ heap hoặc trạng thái sống/chết tạo pause khác. | Giữ cấu hình runtime tương đương, đo peak heap và allocation. |
| **Dữ liệu khác nhau** | Tỷ lệ nhánh/khớp khác khiến thao tác khác công việc. | Giữ input và phân bố giống hệt, seed rõ ràng. |
| **Dead-code elimination** | JIT bỏ tính toán vì kết quả không được dùng. | Tiêu thụ và xác minh output, dùng harness chuyên dụng khi cần. |

Một phương pháp phổ biến là **chạy theo cặp A/B trên cùng dữ liệu**, luân phiên thứ tự, lặp qua các process độc lập và báo cáo biến thiên giữa lần chạy. Điều này giảm một số sai lệch nhưng **không loại hết phụ thuộc thời gian**; chẳng hạn cơ chế GC có thể bị kích hoạt không đối xứng vì một implementation cấp phát nhiều hơn — và đó có thể chính là ảnh hưởng cần quan sát, không phải luôn là nhiễu cần xóa.

### Warm-up và cold start trả lời hai câu hỏi khác nhau

Một dịch vụ sống hàng ngày có thể ưu tiên steady-state sau khi JIT đã hoạt động. Một CLI chạy vài trăm mili giây rồi thoát lại cần đo thời gian khởi động lạnh. **Không được tự xóa thời gian khởi động** nếu sản phẩm quan tâm đến nó, và cũng không nên trộn lần đầu chậm do JIT vào phép đo steady-state rồi kết luận kernel vốn chậm.

Trong JVM và V8, mã máy được tối ưu theo profile và có thể bị deoptimize khi dạng dữ liệu thay đổi. Dataset chỉ có một kiểu object, ít nhánh hoặc giá trị rất đồng nhất có thể tạo kết quả không đại diện dữ liệu thật. Đây là lý do nên đo trên nhiều phân bố, không chỉ mảng sinh bằng một mẫu quá dễ đoán.

## 12. Dùng profile để kiểm tra nguyên nhân trước khi tối ưu

Benchmark trả lời câu hỏi **“bao nhiêu”**; profile giúp tìm **“ở đâu và vì sao”**. Nếu giả thuyết cho rằng mảng trung gian gây GC, nên tìm bằng chứng allocation hotspot và thời gian GC thay vì chỉ quan sát kernel nhanh hơn.

Một số dấu hiệu hữu ích:

- **CPU profile:** phần trăm thời gian nằm trong phép tổng hợp, deserialization, truy vấn, hash lookup hay xử lý layout.
- **Allocation profile:** hàm nào tạo nhiều object/array, byte/operation và tuổi thọ điển hình nếu công cụ hỗ trợ.
- **GC events:** tần suất, thời lượng pause, live set trước/sau GC, CPU dành cho collector.
- **Hardware counters:** cache miss, branch miss, cycles, instructions và băng thông (nếu có công cụ/quyền truy cập).
- **I/O tracing:** thời gian chờ DB, đọc file, mạng, queue và số byte di chuyển.

**Không quy trực tiếp một counter thành nguyên nhân** nếu chưa có bối cảnh. Ví dụ cache miss cao không chắc do AoS; có thể là truy vấn ngẫu nhiên qua index, dữ liệu quá lớn hoặc số worker vượt băng thông bộ nhớ. Tương tự, CPU utilization thấp không chứng minh CPU nhanh: ứng dụng có thể đang chờ I/O hoặc bị giới hạn concurrency.

Một vòng điều tra tốt là: **đo baseline → tìm hotspot → nêu cơ chế nghi ngờ → đổi một yếu tố → so phép đo và profile → quyết định**. Nếu profile cho thấy phần tổng hợp chỉ chiếm 2% thời gian API, tối ưu vòng lặp này dù đạt speedup lớn cũng khó làm trải nghiệm cuối cải thiện nhiều.

## 13. Định luật Amdahl: kernel nhanh chưa chắc hệ thống nhanh

Giả sử một thành phần chiếm tỷ lệ `f` của tổng thời gian, và ta tăng tốc nó `s` lần, còn phần khác không đổi. Speedup toàn hệ thống theo mô hình Amdahl là:

```text
Speedup_total = 1 / ((1 - f) + f / s)
```

Ví dụ **giả định**, nếu tổng hợp dữ liệu chiếm **30%** độ trễ request và nhanh **2×** (phần còn lại không đổi), speedup tổng chỉ là:

```text
Speedup_total = 1 / (0,70 + 0,30 / 2)
              = 1 / 0,85
              ≈ 1,176×

Tức thời gian tổng giảm khoảng 15%, không phải 50%.
```

Mô hình này là xấp xỉ: trên hệ thống thật, cache, queueing, concurrency và tài nguyên chia sẻ có thể làm các thành phần ảnh hưởng lẫn nhau. Tuy nhiên, nó nhắc một điều quan trọng: **phải biết tỷ lệ thời gian của hotspot trong toàn hệ thống trước khi đặt kỳ vọng cho tốc độ cuối**.

Trong DOP, đổi từ AoS sang SoA có thể làm kernel số học nhanh hơn nhưng mất thời gian chuyển đổi dữ liệu. Nếu trước khi chuyển đổi kernel chỉ chiếm phần nhỏ, tổng lợi ích có thể âm. Vì vậy, cần đo **cả chi phí chuẩn bị layout và thời gian kết thúc nghiệp vụ**.

## 14. Giả thuyết cho AoS, SoA, AoSoA và ECS

Các biểu diễn dữ liệu khác nhau tối ưu những đường truy cập khác nhau. Hãy đặt giả thuyết theo **cách thực sự dùng dữ liệu**, không theo tên mô hình.

| Biểu diễn/thao tác | Giả thuyết có thể kiểm chứng | Metrics phù hợp |
|---|---|---|
| **AoS: Array of Structures** | Đọc gần như mọi trường của một entity trong một lượt sẽ thuận tiện và tránh một số truy cập cột riêng. | Latency/entity, cache, allocation, total pipeline. |
| **SoA: Structure of Arrays** | Quét hai cột số liên tục thay vì object graph sẽ giảm dữ liệu vô ích và có thể tăng vectorization. | ns/element, MiB/s, cache miss, SIMD, end-to-end. |
| **AoSoA: theo khối** | Chunk cỡ B giúp working set phù hợp cache và giảm traffic khi xử lý lặp trên nhiều trường. | Thời gian theo block size, peak memory, tail lane. |
| **ECS query theo component** | Chỉ duyệt component cần thiết sẽ tránh kéo theo dữ liệu cold, nhưng query/archetype có overhead. | Thành phần phải quét, thời gian query, update/move entity, GC. |
| **Đổi từ array sang index** | Lookup theo khóa hiếm giảm số dòng duyệt; index làm mỗi update đắt hơn. | Query p95, update p95, index size, write amplification. |

Những giả thuyết này có **đầu vào tối ưu khác nhau**. Với SoA, cần đảm bảo các cột `x[i]` và `vx[i]` cùng entity; với ECS cần phân biệt **ID logic** và slot vật lý có thể di chuyển; với AoSoA cần test phần khối cuối không đủ lane. Nếu biến đổi làm ghép sai ID hoặc bỏ phần tử, mọi cải thiện thời gian đều không hợp lệ.

**Chi phí bố trí** cũng phải được đo: chuyển object từ API/JSON sang SoA, phân nhóm archetype, cấp phát buffers và chuyển ngược kết quả. Nếu luồng dữ liệu gốc đã ở dạng cột, chi phí khác hẳn trường hợp phải chuyển đổi mỗi request.

## 15. SIMD, vectorization và giả thuyết bị giới hạn băng thông

Một vòng lặp xử lý mảng số có thể là ứng viên cho **SIMD**, nhưng không phải mọi vòng lặp đều độc lập. Nếu iteration i dùng kết quả từ iteration i−1, compiler phải bảo toàn phụ thuộc hoặc tìm một thuật toán tương đương. Việc dùng `float[]`, `Float32Array` hoặc SoA **không tự chứng minh đã vector hóa**.

Khi kiểm thử giả thuyết SIMD, nên ghi rõ:

1. **Kiểu số và độ chính xác:** `float32`, `float64` hay số nguyên; cho phép sai số nào nếu thay đổi thứ tự cộng/FMA?
2. **Truy cập và alignment:** dữ liệu liên tục hay gather/scatter; bao nhiêu byte đọc/ghi mỗi phần tử?
3. **Phụ thuộc:** reduction, aliasing, histogram trùng chỉ số hoặc nhánh có tác dụng phụ có ngăn vector hóa không?
4. **Phần đuôi (*tail*):** khi n không chia hết bề rộng vector, có xử lý đầy đủ các phần tử cuối không?
5. **Bằng chứng compiler/runtime:** báo cáo vectorization, mã máy, counters hoặc profiler phù hợp.
6. **Giới hạn phần cứng:** kernel đang bị nghẽn ALU, băng thông bộ nhớ, cache miss hay branch?

Một mô hình sơ bộ cho phép quét một cột `float32` và ghi một cột kết quả `float32` là **ít nhất** 4 byte đọc + 4 byte ghi payload cho mỗi phần tử, nếu không tính các phép tải khác, cache-line, write-allocate và metadata. Với 10 triệu phần tử, tải payload ở mức khái niệm là 80 triệu byte. **Đây không đồng nghĩa chính xác số byte di chuyển qua DRAM**, vì cache, vector write, bố trí và cơ chế ghi có thể thay đổi lưu lượng thật.

Nếu dữ liệu đã tiêu thụ gần tối đa băng thông bộ nhớ, tăng số phép toán SIMD thực hiện mỗi chu kỳ có thể không cải thiện nhiều. Ngược lại, khi kernel compute-bound, vectorization hợp lệ có thể tăng thông lượng rõ rệt. **Không nên đặt giả thuyết “SIMD nhanh hơn 8 lần” chỉ vì một thanh ghi chứa tám lane.**

## 16. Batch processing và điểm đo đầu cuối

Xử lý theo batch có thể giảm overhead gọi hàm, cấp phát, I/O hoặc đồng bộ; nhưng batch lớn hơn có thể làm tăng **độ trễ chờ**, bộ nhớ đỉnh và thời gian xử lý trước khi một phần tử được công bố.

```text
Batch nhỏ:
  nhận 10 bản ghi -> xử lý -> công bố
  ưu điểm: kết quả sớm
  rủi ro: nhiều lần gọi/ghi/khóa

Batch lớn:
  nhận 10.000 bản ghi -> xử lý -> công bố
  ưu điểm: dễ khấu hao overhead, quét liên tục
  rủi ro: chờ tích lũy, bộ nhớ lớn, tail latency
```

Đặt giả thuyết rõ: “Tăng batch size từ B1 lên B2 **trong cùng tải và cùng SLO** làm tăng record/s, nhưng p95 latency từ lúc nhận sự kiện tới lúc công bố không vượt ngân sách”. Nếu chỉ đo **thời gian CPU xử lý một batch** mà không tính thời gian chờ gom batch, ta có thể chọn cấu hình throughput đẹp nhưng trải nghiệm người dùng xấu.

Các phép đo nên tách ít nhất **queue wait**, **decode/validate**, **transform**, **storage commit**, **serialization/network** và **latency đầu cuối**; đồng thời ghi kích thước batch thực tế, độ dài hàng đợi, tốc độ đến/tiêu thụ và backpressure. Với pipeline theo lô, không được nhầm **record/s** với **batch/s** khi batch size thay đổi.

## 17. Đồng thời, tải đỉnh và hiện tượng bỏ sót độ trễ hàng đợi

Benchmark đơn luồng trả lời câu hỏi về **chi phí một operation trong điều kiện ít cạnh tranh**, không cho biết hệ thống xử lý được bao nhiêu request đồng thời. Với nhiều worker hoặc client, cần ghi **mức tải đến**, số request đang thực thi, hàng đợi, CPU và chính sách backpressure.

Ví dụ hai mô hình tạo tải:

- **Closed-loop:** một client gửi yêu cầu mới sau khi nhận phản hồi của yêu cầu trước. Khi hệ thống chậm, tốc độ phát yêu cầu tự giảm; phép đo có thể bỏ sót mức tải cố định mà người dùng thực sự tạo ra.
- **Open-loop:** yêu cầu đến theo lịch/tốc độ mục tiêu tương đối độc lập với thời gian hoàn thành. Mô hình này giúp quan sát queueing và quá tải, nhưng cần ghi nhận request thất bại, bị bỏ, timeout và chi phí của trình phát tải.

Hiện tượng **coordinated omission** xảy ra khi bộ phát tải hoặc bộ đo ngừng tạo/ghi nhận các yêu cầu trong khoảng hệ thống bị chậm, dẫn đến số đo latency có thể đẹp hơn trải nghiệm dưới tải thực. Cần chọn công cụ và mô hình tạo tải phù hợp, ghi nhận **thời gian chờ từ mốc yêu cầu dự kiến/đến thực tế tới hoàn thành** khi cần, không chỉ đo service time của những request đã được xử lý thành công.

Đặc biệt với ECS đa luồng hoặc snapshot bất biến, một phiên bản có thể tăng throughput nhưng tăng độ trễ do tranh chấp hoặc giữ snapshot cũ. **Tính đúng và nhất quán vẫn là guardrail**: nhiều reader/writer không được mất cập nhật, đọc dữ liệu nửa xây dựng hoặc tái sử dụng buffer khi reader còn giữ nó.

## 18. Bảng lỗi thiết kế thí nghiệm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Bắt đầu đo mà không có giả thuyết | Khó biết dữ liệu đo trả lời câu hỏi gì. | Viết workload, cơ chế, chỉ số và ngưỡng trước. |
| Chỉ ghi một con số “nhanh hơn 40%” | Không rõ đơn vị, môi trường, biến thiên và tính đúng. | Báo cáo baseline/candidate đầy đủ, phân bố và phiên bản. |
| Hai phương án không làm cùng công việc | Kết quả tốc độ không công bằng. | So đầu ra, schema, validation và số record trước khi đo. |
| Đưa tạo dữ liệu vào thời gian đo chỉ ở một bên | Đo thêm chi phí không tương đương. | Tách setup; hoặc đưa setup vào cả hai nếu thuộc operation thật. |
| Chỉ dùng dữ liệu nhỏ nằm trong cache | Không đại diện workload lớn bị nghẽn RAM. | Thử nhiều quy mô, cold/warm và phân bố. |
| Lấy một lần đo làm kết luận | Có thể do JIT, GC, tải nền hoặc CPU scaling. | Lặp nhiều lượt, nhiều process, ghi biến thiên. |
| Không tiêu thụ kết quả | Compiler/JIT có thể bỏ phép tính trong benchmark. | Dùng output thật, kiểm tra checksum/expected result. |
| So p95 của từng bước rồi cộng lại | Không đại diện p95 end-to-end. | Đo latency toàn operation/request. |
| Tối ưu kernel chỉ chiếm 1% API | Lợi ích sản phẩm rất nhỏ. | Profile và dùng Amdahl để ưu tiên đúng hotspot. |
| Chỉ nhìn throughput, bỏ qua latency hàng đợi | Batch lớn hoặc overload khiến người dùng chờ lâu. | Đo queue wait, tail latency và lỗi ở mức tải mục tiêu. |
| Bỏ qua allocation/GC | Kernel có vẻ nhanh nhưng p99/heap xấu đi. | Đo tài nguyên và guardrails. |
| Chạy index/SoA/SIMD nhưng bỏ test tính đúng | Có thể đọc sai ID, thiếu tail lane hoặc sai số học. | Giữ golden fixtures và differential testing. |

## 19. Mẫu phiếu thí nghiệm có thể dùng lại

Một phiếu ngắn, điền **trước khi chạy đo**, giúp nhóm tránh điều chỉnh mục tiêu sau khi xem kết quả:

```text
EXPERIMENT ID:
Vấn đề người dùng / SLO:
Quy mô và tần suất workload:
Hợp đồng đầu vào/đầu ra và cách kiểm tra đúng:
Giả thuyết cơ chế (vì sao có thể nhanh hơn):
Biến được thay đổi (chỉ một yếu tố chính):

BASELINE:
  Commit / build / runtime / flags:
  CPU / RAM / OS / giới hạn tài nguyên:
  Dataset ID / seed / n / phân bố:
  Warm-up / số lượt / số process / tải nền:
  Thời gian p50/p95/p99, throughput, allocation, peak memory:

CANDIDATE:
  Thay đổi cụ thể:
  Cùng dữ liệu và môi trường? Nếu khác, khác chỗ nào:
  Kết quả kiểm tra tính đúng:
  Phân bố thời gian và tài nguyên:

QUY TẮC QUYẾT ĐỊNH (đã định nghĩa trước):
  Chỉ số chính và ngưỡng thành công:
  Guardrails (correctness, p99, memory, chi phí vận hành):
  Điều kiện bác bỏ / không đủ bằng chứng:

KẾT LUẬN SAU ĐO:
  Quan sát thực tế, khác biệt so baseline:
  Biến thiên và độ tin cậy của kết quả:
  Giải thích phù hợp/không phù hợp với profile:
  Giữ, bỏ, hoặc thiết kế thí nghiệm tiếp theo:
```

Khi ghi kết quả, phân biệt **số đã đo**, **giả thuyết suy diễn** và **hành động đề xuất**. Ví dụ “allocation/operation giảm” là quan sát; “vì vậy p99 giảm do GC” chỉ là giải thích nếu log/profile GC và dữ liệu latency ủng hộ. Một báo cáo tốt không cần luôn kết thúc bằng thành công: bác bỏ một hướng tối ưu yếu cũng tiết kiệm thời gian và giảm phức tạp không cần thiết.

## 20. Checklist trước khi bấm chạy benchmark

1. **Câu hỏi rõ chưa?** Điều gì đang gây vấn đề và tối ưu giúp người dùng/chi phí ra sao?
2. **Giả thuyết có thể bác bỏ không?** Đã ghi cơ chế nghi ngờ, can thiệp và điều kiện thất bại?
3. **Operation có cùng nghĩa không?** Hai implementation có cùng dữ liệu, số record và đầu ra?
4. **Dataset đại diện không?** Kích thước, tỷ lệ chọn, phân bố khóa, batch và trường hợp biên đã được định nghĩa?
5. **Baseline đã được lưu chưa?** Commit, môi trường, seed, flags, JIT warm-up và lịch chạy?
6. **Chọn đúng metric chưa?** Kernel, request, job, throughput, p50/p95/p99 hay byte/record?
7. **Có guardrail chưa?** Tính đúng, sai số số học, allocation/GC, bộ nhớ, lỗi và độ trễ đuôi?
8. **Giảm nhiễu chưa?** Thứ tự A/B, số process, nền CPU/GC/cache và kết quả được tiêu thụ?
9. **Có bằng chứng hotspot không?** CPU/allocation profile, queue, DB, I/O hoặc giới hạn RAM?
10. **Đo end-to-end chưa?** Có bao gồm dữ liệu chuẩn bị, chuyển layout, commit và serialize khi thuộc workload thật?
11. **Đã kiểm tra chiều ngược không?** Thử dataset nhỏ/lớn, chọn ít/nhiều và tỷ lệ đọc/ghi khác nhau?
12. **Kết luận có thể tái hiện không?** Có script, tham số, môi trường, kết quả và giới hạn suy luận?

## 21. Bài tập vận dụng

Một nhóm phát triển đang tối ưu API phân tích tiến độ cho **1 triệu bản ghi**. Phiên bản hiện tại dùng object AoS và ba vòng lọc/tổng hợp; phiên bản đề xuất dùng một lượt quét rồi cân nhắc chuyển sang SoA để hỗ trợ SIMD. API còn phải kiểm tra quyền truy cập, đọc cơ sở dữ liệu và serialize JSON.

1. **Viết giả thuyết:** nêu một giả thuyết có thể bác bỏ về loop fusion và một giả thuyết riêng về SoA. Mỗi giả thuyết phải có workload, metric chính, guardrail và ngưỡng thành công do nhóm lựa chọn.
2. **Thiết kế baseline:** liệt kê thông tin cần giữ để hai người khác nhau có thể chạy lại phép đo và hiểu vì sao kết quả có thể khác.
3. **Chọn metric:** với API có SLO p95 dưới 200 ms, bạn sẽ đo kernel, p95 request, throughput, allocation và GC như thế nào? Chỉ số nào quyết định thành công sản phẩm?
4. **Tạo dataset:** chọn ba quy mô và ba tỷ lệ `courseId` khớp. Tại sao dữ liệu mọi `courseId` giống nhau có thể làm sai lệch kết luận về branch prediction?
5. **Chạy ví dụ Node.js:** kiểm tra cùng `expected` khi `matchPercent` bằng 0%, 10% và 90%; chạy nhiều process và ghi nhận trung vị/p95, không ghi tốc độ giả định trước khi đo.
6. **Đọc số liệu giả định:** nếu baseline = 120 ms và candidate = 90 ms, tính tỷ lệ giảm thời gian và speedup; giải thích vì sao không được suy ra API cũng giảm 25%.
7. **Áp dụng Amdahl:** giả sử transform chiếm 30% request và được tăng tốc gấp đôi. Hãy tính speedup tổng theo mô hình lý tưởng và nêu những yếu tố thực tế khiến kết quả khác mô hình.
8. **Batch và độ trễ:** khi tăng batch size từ 100 lên 10.000, throughput tăng nhưng người dùng phải chờ lâu hơn. Chỉ số nào cần thêm để quyết định cấu hình có đạt mục tiêu?
9. **Tính đúng khi tối ưu:** nếu SoA bị lệch `learnerId[i]` so với `secondsSpent[i]`, phép benchmark có thể vẫn nhanh. Thiết kế test nào phát hiện lỗi trước khi đo tốc độ?
10. **Lập phiếu thí nghiệm:** điền mẫu ở mục 19 cho một thay đổi được chọn, ghi rõ dữ liệu nào là quan sát, dữ liệu nào chỉ là giả thuyết và điều kiện dừng thử nghiệm.

**Ghi nhớ:** **Xác định giả thuyết, chỉ số và đường cơ sở trước khi đo** là bước đầu của mọi tối ưu hiệu năng có trách nhiệm. Trong DOP, hãy giữ hợp đồng đầu vào/đầu ra tường minh, chọn workload đại diện và baseline có thể tái hiện, đo đúng metric gắn với trải nghiệm hoặc chi phí, bảo vệ tính đúng và tài nguyên bằng guardrails, rồi mới đánh giá thay đổi về vòng lặp, layout AoS/SoA/AoSoA, ECS, batch hay SIMD. Một kết quả hữu ích không nhất thiết là “nhanh hơn”: biết rõ **khi nào, vì sao và với điều kiện nào** một tối ưu có lợi mới là nền tảng cho quyết định kỹ thuật vững chắc.
