# Đọc một lần và thực hiện nhiều phép tính trên cùng dữ liệu

Trong **Data Oriented Programming (DOP)**, chúng ta thường có một tập dữ liệu dùng chung cho nhiều mục tiêu: đếm phần tử, tính tổng, tìm giá trị lớn nhất, thống kê theo nhóm, xây chỉ mục hoặc chuẩn bị phản hồi API. Một cách làm dễ hiểu là thực hiện một vòng lặp riêng cho mỗi phép tính. Cách khác là **đọc từng phần tử một lần, thực hiện ngay những phép tính cần thiết trên phần tử đó rồi chuyển sang phần tử tiếp theo**.

Chiến lược thứ hai là một dạng **xử lý theo lô kết hợp nhiều phép tổng hợp trong một lượt duyệt** (*single-pass aggregation*, có liên hệ với *loop fusion*). Nó có thể giảm số lần quét nguồn, số lần giải mã bản ghi và lưu lượng đọc dữ liệu trung gian. Nếu nguồn đến từ tệp lớn, cursor cơ sở dữ liệu hay luồng sự kiện, lợi ích quan trọng hơn nữa là **không phải giữ toàn bộ dữ liệu trong RAM** chỉ để tính những thống kê cuối cùng.

Trong chương **Xử lý theo lô**, ta sẽ phân biệt một lượt duyệt logic với một lần I/O vật lý, xây bộ tổng hợp tường minh bằng TypeScript, cân nhắc chi phí trạng thái, phân lô/streaming, tổng hợp song song và các trường hợp gộp phép tính làm giảm hiệu năng hoặc sai ngữ nghĩa. Mục tiêu DOP là giữ **hợp đồng dữ liệu rõ**, tách xử lý khỏi thao tác đọc/ghi và chỉ tối ưu đường dữ liệu sau khi đã xác minh tính đúng.

> **Tư tưởng chính:** Đọc một bản ghi, lấy từ nó tất cả thông tin cần thiết cho các phép tính *có thể tiến hành ngay*, rồi mới bỏ qua bản ghi đó. Nhưng không phải thống kê nào cũng thực hiện được với bộ nhớ hằng số; và không phải mọi truy vấn dữ liệu đều nên được gộp vào một vòng lặp.

## 1. “Đọc một lần” nghĩa là gì?

Trong thực hành, cụm này có thể chỉ nhiều tầng khác nhau:

| Phạm vi | “Một lần” thực sự nghĩa là gì? | Giới hạn cần hiểu |
|---|---|---|
| **Một lượt duyệt trong mã** | Một vòng `for` đọc mỗi bản ghi của tập đầu vào một lần. | Bản ghi có thể nằm sẵn trong RAM; chưa chắc giảm truy cập đĩa. |
| **Một lượt giải mã/parse** | Dữ liệu JSON, CSV hoặc message được giải mã một lần rồi dùng cho nhiều phép tính. | Trạng thái tổng hợp vẫn có thể tiêu tốn bộ nhớ. |
| **Một lượt nhận dữ liệu từ nguồn** | Một cursor hoặc stream phát ra từng hàng/khối để xử lý. | Driver có thể tải trước theo trang; hệ điều hành có thể đọc nhiều cache line. |
| **Một truy vấn tới CSDL** | Các chỉ số được tính bằng một truy vấn/nhóm tổng hợp. | Bộ máy CSDL có thể dùng nhiều pha nội bộ để sort, hash hoặc thực thi kế hoạch truy vấn. |

Vì vậy, **“một vòng lặp” không đồng nghĩa “chắc chắn chỉ có một lần đọc vật lý từ RAM hay ổ đĩa”**. Cách diễn đạt chính xác hơn là *một lượt duyệt logic qua các phần tử được cung cấp*. Muốn khẳng định giảm I/O, cần quan sát kế hoạch truy vấn hoặc đo băng thông, cache miss và thời gian thực thi.

## 2. Tình huống: một tập tiến độ, nhiều chỉ số

Giả sử nền tảng học tập lưu **trạng thái tiến độ hiện tại** của từng `(learnerId, courseId, lessonId)`. Chúng ta muốn lập bảng điều khiển với các chỉ số: số bản ghi, số bài hoàn thành, tổng thời gian học, số học viên khác nhau và thống kê theo khóa học.

```ts
type ProgressStatus = "not_started" | "in_progress" | "completed";

type ProgressRow = Readonly<{
  learnerId: string;
  courseId: string;
  lessonId: string;
  status: ProgressStatus;
  secondsSpent: number; // Giây, số nguyên không âm
}>;

const progressRows: readonly ProgressRow[] = [
  { learnerId: "L-01", courseId: "DOP", lessonId: "A",
    status: "completed", secondsSpent: 300 },
  { learnerId: "L-01", courseId: "DOP", lessonId: "B",
    status: "in_progress", secondsSpent: 120 },
  { learnerId: "L-02", courseId: "DOP", lessonId: "A",
    status: "completed", secondsSpent: 240 },
  { learnerId: "L-01", courseId: "SQL", lessonId: "A",
    status: "completed", secondsSpent: 180 },
  { learnerId: "L-03", courseId: "DOP", lessonId: "A",
    status: "not_started", secondsSpent: 0 }
];
```

Kết quả mong đợi của bộ dữ liệu này:

| Chỉ số | Giá trị | Ý nghĩa |
|---|---:|---|
| Tổng bản ghi | 5 | Có 5 cặp học viên–khóa–bài đang được ghi nhận. |
| Bản ghi hoàn thành | 3 | Ba trạng thái `completed`. |
| Tổng thời gian | 840 giây | `300 + 120 + 240 + 180 + 0`. |
| Học viên phân biệt | 3 | `L-01`, `L-02`, `L-03`. |
| Khóa DOP | 4 bản ghi; 2 hoàn thành; 660 giây | Chỉ xét `courseId === "DOP"`. |
| Khóa SQL | 1 bản ghi; 1 hoàn thành; 180 giây | Chỉ xét `courseId === "SQL"`. |

**Hợp đồng nguồn là điều kiện tiên quyết.** Mỗi bộ khóa `(learnerId, courseId, lessonId)` phải duy nhất nếu đây là bảng trạng thái hiện tại. Nếu nguồn là **lịch sử sự kiện**, một học viên có thể gửi nhiều sự kiện hoàn thành cùng bài, khiến `completed` đếm *sự kiện* chứ không phải *bài hoàn thành duy nhất*. Việc chọn đơn vị thống kê phải được xác định **trước khi** tối ưu vòng lặp.

## 3. Nhiều lượt quét: dễ viết nhưng có thể lặp công việc

Một cách trực tiếp là tính riêng từng chỉ số:

```ts
const records = progressRows.length;

const completed = progressRows.filter(
  row => row.status === "completed"
).length;

const totalSeconds = progressRows.reduce(
  (sum, row) => sum + row.secondsSpent, 0
);

const uniqueLearners = new Set(
  progressRows.map(row => row.learnerId)
).size;

const dopSeconds = progressRows
  .filter(row => row.courseId === "DOP")
  .reduce((sum, row) => sum + row.secondsSpent, 0);

console.log({ records, completed, totalSeconds, uniqueLearners, dopSeconds });
// { records: 5, completed: 3, totalSeconds: 840,
//   uniqueLearners: 3, dopSeconds: 660 }
```

Mỗi `filter`, `reduce` và `map` thường cần duyệt đầu vào của nó. Nếu mỗi phép tính quét n bản ghi, k phép tính tách rời cần khoảng **k × n lần xem xét**. Với k là một hằng số cố định, Big-O vẫn là **O(n)**; không nên nói các phép tính riêng lẻ nhất thiết là O(n²). Điểm khác biệt là **hằng số chi phí**, việc lặp đọc trường và số mảng tạm được tạo ra.

Ở đây, `filter()` cấp một mảng tham chiếu mới cho các hàng được chọn; `map()` tạo mảng học viên tạm, rồi `Set` phải duyệt và lưu các ID khác nhau. Những cấu trúc này đôi khi nhỏ và hoàn toàn chấp nhận được. Với nguồn lớn hoặc dữ liệu được đọc qua mạng, việc quét lại nhiều lần có thể tốn kém và đôi khi không thể làm nếu nguồn chỉ phát phần tử một lần.

## 4. Một lượt duyệt: giữ trạng thái tổng hợp cục bộ

Để tính nhiều chỉ số trong **cùng vòng lặp**, ta tạo một **accumulator** chứa các giá trị đang được cập nhật: bộ đếm, tổng số giây, tập học viên và thống kê theo khóa học. Đây là *trạng thái cục bộ phục vụ một phép biến đổi*, không phải trạng thái toàn cục chia sẻ tùy tiện.

```ts
type CourseSummary = Readonly<{
  courseId: string;
  records: number;
  completed: number;
  secondsSpent: number;
}>;

type ProgressDashboard = Readonly<{
  records: number;
  completed: number;
  secondsSpent: number;
  uniqueLearners: number;
  courses: readonly CourseSummary[];
}>;

type MutableCourseTotals = {
  records: number;
  completed: number;
  secondsSpent: number;
};

type WorkingTotals = {
  records: number;
  completed: number;
  secondsSpent: number;
  learners: Set<string>;
  courses: Map<string, MutableCourseTotals>;
};

function newWorkingTotals(): WorkingTotals {
  return {
    records: 0,
    completed: 0,
    secondsSpent: 0,
    learners: new Set(),
    courses: new Map()
  };
}

function addProgress(state: WorkingTotals, row: ProgressRow): void {
  // Các kiểm tra thiết yếu; đầu vào mạng vẫn cần bộ xác thực riêng.
  if (typeof row.learnerId !== "string" || !row.learnerId.trim() ||
      typeof row.courseId !== "string" || !row.courseId.trim() ||
      typeof row.lessonId !== "string" || !row.lessonId.trim() ||
      !["not_started", "in_progress", "completed"].includes(row.status) ||
      !Number.isSafeInteger(row.secondsSpent) || row.secondsSpent < 0) {
    throw new Error("Bản ghi tiến độ không hợp lệ");
  }

  const previous = state.courses.get(row.courseId) ?? {
    records: 0, completed: 0, secondsSpent: 0
  };
  const nextGlobalSeconds = state.secondsSpent + row.secondsSpent;
  const nextCourseSeconds = previous.secondsSpent + row.secondsSpent;
  const nextGlobalRows = state.records + 1;
  const nextCourseRows = previous.records + 1;

  if (![nextGlobalSeconds, nextCourseSeconds,
        nextGlobalRows, nextCourseRows].every(Number.isSafeInteger)) {
    throw new Error("Bộ đếm hoặc tổng vượt số nguyên an toàn");
  }

  const isComplete = row.status === "completed";
  state.records = nextGlobalRows;
  state.completed += isComplete ? 1 : 0;
  state.secondsSpent = nextGlobalSeconds;
  state.learners.add(row.learnerId);
  state.courses.set(row.courseId, {
    records: nextCourseRows,
    completed: previous.completed + (isComplete ? 1 : 0),
    secondsSpent: nextCourseSeconds
  });
}

function finishDashboard(state: WorkingTotals): ProgressDashboard {
  const courses = [...state.courses.entries()]
    .map(([courseId, totals]) => ({ courseId, ...totals }))
    .sort((a, b) => a.courseId < b.courseId ? -1 :
      a.courseId > b.courseId ? 1 : 0);

  return {
    records: state.records,
    completed: state.completed,
    secondsSpent: state.secondsSpent,
    uniqueLearners: state.learners.size,
    courses
  };
}

function summarizeOnce(
  rows: readonly ProgressRow[]
): ProgressDashboard {
  const state = newWorkingTotals();
  for (const row of rows) {
    addProgress(state, row);
  }
  return finishDashboard(state);
}

const dashboard = summarizeOnce(progressRows);
console.log(dashboard.records); // 5
console.log(dashboard.completed); // 3
console.log(dashboard.secondsSpent); // 840
console.log(dashboard.uniqueLearners); // 3
console.log(dashboard.courses);
// [
//   { courseId: "DOP", records: 4, completed: 2, secondsSpent: 660 },
//   { courseId: "SQL", records: 1, completed: 1, secondsSpent: 180 }
// ]
```

**Mỗi bản ghi nguồn chỉ được duyệt một lần** trong vòng `for`. Khi gặp một dòng, ta cập nhật ngay tất cả chỉ số có thể tính từ dòng ấy. Các cấu trúc `Set`/`Map` được giữ **bên trong** phép tổng hợp và không bị công khai trực tiếp. Kết quả trả về là một **mô hình dữ liệu riêng** mà giao diện/API có thể tiêu thụ; nó không chứa chi tiết của việc tích lũy.

`finishDashboard()` sắp xếp các khóa học để đầu ra có thứ tự ổn định. Vì vậy, phần **duyệt nguồn** là O(n) trung bình với các thao tác bảng băm, nhưng toàn hàm còn chi phí **O(g log g)** để sắp xếp g khóa học khác nhau. Việc trình bày “một lượt đọc” **không ngụ ý mọi thao tác phụ trợ có độ phức tạp O(1)**.

### Trạng thái biến đổi cục bộ có trái với DOP không?

`addProgress()` cập nhật `WorkingTotals`, nên **không phải hàm thuần độc lập**. Nhưng sự biến đổi này nằm trong accumulator do lần gọi `summarizeOnce()` tạo và sở hữu; dữ liệu `rows` không bị sửa, không có SQL hay I/O ẩn, và kết quả được trả tường minh. Đây là sự đánh đổi thường hợp lý khi muốn tránh tạo nhiều cấu trúc trung gian.

Nếu cần phong cách hoàn toàn bất biến, ta có thể viết `reduce` trả về một accumulator mới ở mỗi bước. Tuy nhiên, sao chép một `Set` hay `Map` lớn mỗi bản ghi có thể tốn nhiều thời gian/bộ nhớ; không nên áp dụng chỉ để đạt bề ngoài “không có phép gán”. Tư duy DOP nhấn mạnh **giới hạn quyền sở hữu và phạm vi thay đổi trạng thái**, không bắt buộc mọi vòng lặp hiệu năng cao đều cấp phát một đối tượng mới trên mỗi phần tử.

## 5. Chi phí thời gian và bộ nhớ: đọc một lần không phải miễn phí

Giả sử n là số bản ghi, u là số học viên phân biệt và g là số khóa học. Với mã tổng hợp trên:

| Thành phần | Chi phí điển hình | Lý do |
|---|---|---|
| Duyệt n bản ghi | O(n) | Mỗi dòng được xử lý một lần. |
| Tra cứu/cập nhật `Set`, `Map` | O(1) trung bình mỗi thao tác | Phụ thuộc bảng băm và độ dài khóa; không bảo đảm mọi trường hợp. |
| Lưu học viên phân biệt | O(u) bộ nhớ | `Set` cần ghi nhớ ID đã gặp để đếm chính xác. |
| Lưu thống kê theo khóa | O(g) bộ nhớ | Một bộ tích lũy cho mỗi khóa học. |
| Sắp xếp kết quả g khóa học | O(g log g) thời gian | Chỉ diễn ra khi hoàn tất, nếu API yêu cầu thứ tự. |

**Đếm phân biệt chính xác không có bộ nhớ O(1) trong trường hợp tổng quát** nếu số định danh có thể tăng tùy ý và không có cấu trúc giới hạn miền. `Set` đổi số lượt quét lấy bộ nhớ O(u). Nếu chỉ cần các tổng đơn giản như đếm/tổng toàn bộ, trạng thái có thể là vài con số O(1); nếu cần giữ mọi ID hoặc nhóm, bộ nhớ tăng theo số khóa riêng.

Một nguồn có n rất lớn nhưng chỉ vài khóa học có thể được tổng hợp thành số ít bộ đếm. Ngược lại, nếu mỗi bản ghi có một `courseId` khác nhau, `Map` sẽ có gần n mục; kết quả không còn là trạng thái nhỏ. **Một lượt quét không đồng nghĩa bộ nhớ nhỏ** — phải phân tích kích thước kết quả và trạng thái trung gian.

### Ước lượng băng thông không phải kết quả benchmark

Giả sử một biểu diễn vật lý có **64 byte dữ liệu hữu ích mỗi bản ghi** và n = 10 triệu. Một lượt quét toàn bộ có payload logic khoảng `640 MB`; bốn lượt quét là khoảng `2,56 GB` dữ liệu đi qua các phép duyệt. Nếu dữ liệu lớn hơn cache, việc tránh ba lượt quét có *tiềm năng* giảm tải bộ nhớ đáng kể.

Nhưng đây **không phải** số byte DRAM chắc chắn phải đọc. Dữ liệu có thể nằm trong cache, bộ biên dịch có thể loại các lần đọc thừa, cấu trúc AoS có thể làm truy cập không liên tục, còn cập nhật bảng băm có thể gây cache miss riêng. Chỉ phép đo trên phần cứng và workload thực tế mới cho biết fusion nhanh hơn bao nhiêu.

## 6. Xử lý một nguồn theo từng batch mà vẫn chỉ duyệt một lượt

Đọc một lần đặc biệt hữu ích khi đầu vào được cung cấp theo **các lô nhỏ** (*batch/chunk*) thay vì nạp toàn bộ vào bộ nhớ. Chẳng hạn, một driver CSDL có thể phát từng trang bản ghi hoặc một pipeline có thể nhận từng khối từ tệp. Ta có thể tái sử dụng đúng accumulator đã định nghĩa:

```ts
async function summarizeBatches(
  source: AsyncIterable<readonly ProgressRow[]>
): Promise<ProgressDashboard> {
  const state = newWorkingTotals();

  for await (const batch of source) {
    for (const row of batch) {
      addProgress(state, row);
    }
    // Sau lượt này, batch có thể không cần giữ trong RAM nữa.
  }

  return finishDashboard(state);
}

async function* sampleSource(): AsyncGenerator<readonly ProgressRow[]> {
  yield progressRows.slice(0, 2);
  yield progressRows.slice(2, 4);
  yield progressRows.slice(4);
}

// Trong một hàm async của ứng dụng:
// const streamed = await summarizeBatches(sampleSource());
```

Mỗi `batch` được xử lý ngay và chỉ **trạng thái tổng hợp** được giữ giữa các lô. Khi dùng source thật, việc giải mã JSON/CSV, xác thực trường và kiểm tra quyền có thể diễn ra trước `addProgress()`; driver có thể cần giới hạn số trang tải trước để tránh áp lực bộ nhớ.

Khác với vòng lặp đồng bộ trên mảng cố định, `summarizeBatches()` **có I/O bất đồng bộ qua nguồn**, nên toàn bộ hàm không thuần; phần cập nhật chỉ số vẫn được cô lập trong `addProgress`. Cách tách này giúp thử các quy tắc tổng hợp bằng dữ liệu mẫu, sau đó thay nguồn thành tệp, cơ sở dữ liệu hoặc hàng đợi mà không đổi định nghĩa chỉ số.

### Lô không phải giao dịch

Batch kích thước 1.000 chỉ là đơn vị vận chuyển/xử lý; không tự bảo đảm 1.000 dòng được nhận đúng một lần. Nếu nguồn phát lại lô do retry, mọi bộ đếm đều có thể bị cộng hai lần. Cần hợp đồng về **khóa bản ghi**, checkpoint, giao dịch hoặc xử lý trùng theo ID nếu pipeline yêu cầu kết quả chính xác khi thử lại. Đối với bảng trạng thái hiện tại, nguồn cần cung cấp snapshot hoặc chính sách nhất quán để dữ liệu không thay đổi giữa các trang; nếu không, một hàng có thể bị bỏ hoặc đọc lặp khi phân trang dựa vào offset.

## 7. Gộp những phép tính có thể làm độc lập trên cùng bản ghi

Có nhiều chỉ số phù hợp với kiểu cập nhật từng phần tử:

| Loại phép tính | Trạng thái giữ giữa các bản ghi | Có thể tính một lượt? |
|---|---|---|
| `COUNT(*)` | Bộ đếm | Có. |
| `SUM(secondsSpent)` | Tổng | Có, cần kiểm tra miền số. |
| `MIN`, `MAX` | Giá trị nhỏ/lớn nhất đã gặp | Có. |
| Trung bình cộng | Tổng + số phần tử, hoặc trung bình cập nhật dần | Có, nhưng phải định nghĩa trọng số. |
| Phân bố theo trạng thái | Một bộ đếm cho từng trạng thái | Có. |
| Tổng theo khóa học | `Map<courseId, totals>` | Có; bộ nhớ tăng theo số nhóm. |
| Số học viên phân biệt chính xác | `Set<learnerId>` | Có; bộ nhớ tăng theo số ID. |
| Top-K theo điểm | Heap/nhóm K phần tử | Có nếu K cố định và thứ tự so sánh được xác định. |
| Trung vị chính xác của mọi giá trị tùy ý | Thường phải giữ nhiều thông tin hoặc dùng cấu trúc thứ tự | Không mặc nhiên có bộ nhớ O(1). |
| Chuẩn hóa *mỗi dòng* theo trung bình của **toàn tập** rồi xuất ngay | Cần biết trung bình cuối cùng trước khi xuất | Thường cần thêm lượt đọc, bộ đệm hoặc thuật toán khác với hợp đồng đầu ra phù hợp. |

Điểm mấu chốt là xác định **trạng thái đủ** (*sufficient state*) cho mỗi phép tính. `SUM` chỉ cần một số; `COUNT DISTINCT` thường cần ghi nhớ những ID đã gặp; phép chuyển đổi từng dòng phụ thuộc vào thống kê toàn bộ dữ liệu có thể không xuất được kết quả ngay ở lượt đọc đầu tiên.

### Ví dụ nâng cao: trung bình và phương sai trực tuyến

Phương sai có thể tính trong một lượt mà không cần giữ toàn bộ các số bằng thuật toán **Welford**. Với mỗi giá trị mới `x`, giữ số quan sát `n`, trung bình `mean` và tổng bình phương độ lệch tích lũy `m2`:

```ts
type VarianceState = {
  count: number;
  mean: number;
  m2: number;
};

function addVariance(state: VarianceState, x: number): void {
  if (!Number.isFinite(x)) throw new Error("Giá trị không hữu hạn");
  state.count += 1;
  const delta = x - state.mean;
  state.mean += delta / state.count;
  const deltaAfter = x - state.mean;
  state.m2 += delta * deltaAfter;
}

const variance: VarianceState = { count: 0, mean: 0, m2: 0 };
for (const row of progressRows) {
  addVariance(variance, row.secondsSpent);
}
const populationVariance = variance.count === 0
  ? null : variance.m2 / variance.count;
console.log(variance.mean); // 168
```

Đây là **phương sai tổng thể** (`m2 / count`). Nếu cần phương sai mẫu, thường dùng `m2 / (count - 1)` khi có từ hai quan sát. Thuật toán giảm nhu cầu giữ mọi giá trị đầu vào nhưng vẫn chịu giới hạn chính xác số thực dấu phẩy động. Việc tính phương sai theo *bản ghi tiến độ* khác với phương sai theo *học viên*: cần xác định đúng đơn vị thống kê để tránh học viên có nhiều bài bị tính trọng số lớn hơn.

## 8. Khi cần nhiều lượt đọc hoặc nhiều giai đoạn, hãy nói rõ lý do

Không nên ép mọi yêu cầu vào một lượt duyệt. Một số thuật toán cần tri thức về toàn bộ tập dữ liệu trước khi quyết định đầu ra:

- **Chuẩn hóa theo trung bình toàn tập:** `normalized[i] = x[i] - mean(all x)`. Muốn phát `normalized[i]` ngay mà không giữ x hoặc đọc lại, ta chưa biết `mean` cuối cùng. Có thể tính trung bình lượt đầu rồi đọc lại lượt hai, hoặc giữ các giá trị để phát sau; mỗi cách có đánh đổi.
- **Sắp xếp đầy đủ:** muốn xuất dữ liệu theo thứ tự toàn cục, thường phải giữ đủ thông tin hoặc dùng external sort với nhiều pha I/O.
- **Phép biến đổi phụ thuộc tương lai:** một cửa sổ lấy giá trị hai phía có thể cần look-ahead hoặc bộ đệm biên, không đơn giản phát kết quả ngay khi gặp phần tử đầu tiên.
- **Nhiều thuật toán trên trường hoàn toàn khác nhau:** gộp chúng có thể khiến một vòng lặp phải đọc nhiều cột không liên quan, làm giảm tính cục bộ hoặc cơ hội SIMD.
- **Quy tắc có tác dụng phụ:** ghi từng kết quả ra CSDL hoặc phát thông điệp trong lúc quét phải có chiến lược lỗi, retry, commit và idempotency; gộp vòng lặp không tự tạo tính nguyên tử.

Trong DOP, **tính đúng và hợp đồng đầu ra quan trọng hơn số lượt quét**. Đôi khi hai lượt đọc tuần tự và một cấu trúc đơn giản dễ bảo trì hơn việc viết thuật toán một lượt phức tạp, cấp nhiều bộ nhớ hoặc làm mất khả năng song song hóa.

## 9. Một lượt quét nguồn không đồng nghĩa nhiều phép tính luôn nhanh hơn

Gộp các thao tác có liên hệ với **loop fusion**, nhưng kết quả hiệu năng phụ thuộc cách bố trí bộ nhớ và mã máy:

- Với **AoS (Array of Structures)**, một bản ghi có nhiều trường có thể được nạp vào cache; thực hiện các phép tính cùng dùng bản ghi đó gần nhau có thể tận dụng tính cục bộ thời gian.
- Với **SoA (Structure of Arrays)**, mỗi cột liên tiếp trong bộ nhớ; nếu chỉ đếm `status`, một vòng quét riêng trên cột trạng thái có thể truyền ít byte hơn việc gộp với các phép tính phải đọc thêm `secondsSpent`, `learnerId` và `courseId`.
- Với **AoSoA**, có thể xử lý nhiều chỉ số cho một block trước khi chuyển block, nhưng phải giữ các lane/column thẳng hàng và tránh các block quá lớn.
- Với **ECS**, một system có thể đọc một tập component và thực hiện nhiều phép tính trên các entity đó. Gộp các system khác pha không được làm đổi thứ tự đọc/ghi hay phá quyền sở hữu component.
- Với **SIMD**, các vòng lặp đơn giản trên dãy số đồng dạng dễ có cơ hội vector hóa hơn; một vòng lặp gộp chứa nhiều `Map`, nhánh động và chuỗi có thể khó vector hóa. Tách một số phép tính (*loop fission*) đôi khi tốt hơn.

Tham số cần đo không chỉ là số lượt `for`, mà còn là **số byte thực đọc/ghi, cache miss, thời gian giải mã, số lần cấp phát, áp lực thanh ghi và độ trễ đầu cuối**. Nếu tính phân biệt qua `Set` chiếm phần lớn thời gian, giảm một lượt quét mảng chưa chắc tạo khác biệt lớn.

## 10. Một truy vấn SQL có thể tính nhiều chỉ số cùng lúc

Nếu dữ liệu gốc nằm trong cơ sở dữ liệu quan hệ và chỉ cần thống kê, không nhất thiết tải mọi hàng vào ứng dụng. Nhiều bộ máy SQL hỗ trợ **tổng hợp có điều kiện** và **gom nhóm** trong một truy vấn:

```sql
SELECT
    course_id,
    COUNT(*) AS record_count,
    SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END)
        AS completed_count,
    SUM(seconds_spent) AS total_seconds,
    COUNT(DISTINCT learner_id) AS unique_learners
FROM lesson_progress
WHERE course_id IN ('DOP', 'SQL')
GROUP BY course_id
ORDER BY course_id;
```

Truy vấn trả mỗi khóa học một hàng thống kê và có thể tránh truyền toàn bộ bản ghi tiến độ qua mạng. Nó tính `unique_learners` **trong từng khóa học**; số này không được cộng trực tiếp giữa các khóa để suy ra học viên duy nhất của toàn hệ thống, vì một học viên có thể thuộc nhiều khóa. Hợp đồng thời gian `seconds_spent` và trạng thái `completed` phải giống với cách tính ở ứng dụng.

Đây là **một câu lệnh SQL**, nhưng CSDL có thể dùng hash aggregation, sort, index scan hoặc nhiều giai đoạn tùy kế hoạch. `COUNT(DISTINCT ...)` có chi phí riêng, và chỉ mục có thể giúp hoặc không tùy dữ liệu. Hãy xem `EXPLAIN`/kế hoạch thực thi và đo trên tập đại diện, không khẳng định một câu SQL luôn tương đương một lượt đọc đĩa.

Với lượng dữ liệu lớn, cần cân nhắc nơi tính toán tốt nhất: ở CSDL, ở dịch vụ batch, hay trong một hệ thống xử lý luồng. DOP khuyến khích **tách hợp đồng và phép biến đổi khỏi lựa chọn hạ tầng**, không bắt buộc mọi phép tính phải chạy trong một vòng lặp JavaScript.

## 11. Tổng hợp song song: kết quả một lượt phải hợp nhất được

Xử lý theo lô có thể chia tập dữ liệu thành nhiều phần để các worker tính các thống kê cục bộ. Nếu mỗi worker chỉ trả số dòng, số hoàn thành và tổng thời gian, kết quả có thể **hợp nhất bằng phép cộng**:

```ts
type AdditiveTotals = Readonly<{
  records: number;
  completed: number;
  secondsSpent: number;
}>;

function mergeTotals(
  a: AdditiveTotals, b: AdditiveTotals
): AdditiveTotals {
  return {
    records: a.records + b.records,
    completed: a.completed + b.completed,
    secondsSpent: a.secondsSpent + b.secondsSpent
  };
}

console.log(mergeTotals(
  { records: 2, completed: 1, secondsSpent: 420 },
  { records: 3, completed: 2, secondsSpent: 420 }
));
// { records: 5, completed: 3, secondsSpent: 840 }
```

Để ghép kết quả **theo khóa học**, ta cộng từng khóa tương ứng; để tính `uniqueLearners` chính xác trên hai phần, **không được cộng hai giá trị đếm riêng** vì cùng ID có thể xuất hiện trong cả hai phần. Cần hợp nhất **tập ID**, hoặc sử dụng phương pháp distinct phân tán có hợp đồng rõ. Các kỹ thuật xấp xỉ như HyperLogLog có thể giảm bộ nhớ nếu sai số thống kê được chấp nhận và công bố; không nên dùng chúng như thay thế chính xác mà không báo người tiêu thụ.

Tương tự, hai giá trị **trung bình cộng** không thể cộng rồi chia 2 nếu hai nhóm có số phần tử khác nhau. Phải giữ `(sum, count)` hoặc các thống kê đủ để hợp nhất theo trọng số. Với phương sai theo Welford, cần kết hợp `(count, mean, m2)` bằng công thức hợp nhất đúng; chỉ cộng hai phương sai riêng sẽ sai.

### Lưu ý tính đúng khi thử lại hoặc chia nhỏ lô

Một lô được tính lại do sự cố có thể bị cộng hai lần nếu reducer tổng hợp không có khóa định danh cho lần xử lý. Khi chạy song song trên một snapshot, phải bảo đảm **mỗi bản ghi logic thuộc đúng một phân vùng** hoặc có phép loại trùng ở điểm hợp nhất. Tính kết hợp của phép cộng không sửa được lỗi phân vùng chồng lấn; quản lý idempotency và checkpoint vẫn là trách nhiệm của lớp điều phối.

## 12. Kiểm thử: cùng một kết quả bất kể chia lô ra sao

Với ví dụ tiến độ, những bất biến kiểm thử nên có:

| Tình huống | Kết quả mong đợi |
|---|---|
| Dữ liệu mẫu 5 bản ghi | `records=5`, `completed=3`, `secondsSpent=840`, `uniqueLearners=3`. |
| Chia dữ liệu thành batch 2–2–1 | Kết quả tổng hợp bằng một mảng duy nhất. |
| Mảng đầu vào rỗng | Bộ đếm/tổng bằng 0; `courses=[]`; số học viên bằng 0. |
| Có thời gian bằng 0 | Vẫn được tính vào số bản ghi; không bị loại vì kiểm tra truthy. |
| Nguồn có `secondsSpent=-2` hoặc `NaN` | Bị từ chối trước khi cộng dồn. |
| Cùng học viên xuất hiện trong hai khóa | `uniqueLearners` toàn tập đếm một lần, không cộng số riêng của hai khóa. |
| Một bản ghi trạng thái hiện tại bị lặp | Hợp đồng nguồn phải phát hiện/khử trùng; tổng hợp thuần túy sẽ đếm hai lần. |
| Đổi thứ tự bản ghi | Các tổng và số đếm giữ nguyên; danh sách khóa được sắp xếp ổn định ở đầu ra. |

Có thể kiểm tra **tương đương giữa nhiều lượt và một lượt** trên cùng snapshot dữ liệu đã xác thực:

```ts
const baselineCompleted = progressRows.filter(
  r => r.status === "completed"
).length;
const baselineSeconds = progressRows.reduce(
  (sum, r) => sum + r.secondsSpent, 0
);

const combined = summarizeOnce(progressRows);
console.assert(combined.completed === baselineCompleted);
console.assert(combined.secondsSpent === baselineSeconds);
console.assert(combined.courses.reduce(
  (sum, course) => sum + course.records, 0
) === combined.records);
```

Đây là kiểm tra minh họa, không thay thế bộ kiểm thử tự động. Đối với dữ liệu số thực hoặc tính toán song song, thay đổi thứ tự cộng có thể khiến kết quả khác ở các bit thấp; khi đó cần kiểm tra theo dung sai được công bố hoặc dùng cách tích lũy có độ chính xác phù hợp. Với tiền tệ, nên dùng số nguyên/decimal theo hợp đồng để tránh mất chính xác không mong muốn.

## 13. Cách chọn một hay nhiều lượt xử lý

Một quy trình thực dụng khi thiết kế pipeline:

1. **Xác định đơn vị dữ liệu và ngữ nghĩa:** đây là bản ghi trạng thái, sự kiện, giao dịch hay phần tử vật lý? Các phép đếm và tổng có cần khử trùng không?
2. **Liệt kê phép tính và trạng thái đủ:** đếm, tổng, cực trị, thống kê theo nhóm, distinct, top-K, phân vị hay phép biến đổi cần dữ liệu toàn cục.
3. **Phân loại phụ thuộc:** phép nào tính ngay từ một hàng, phép nào cần hàng trước/sau, phép nào cần kết quả tổng hợp cuối cùng?
4. **Chọn ranh giới I/O:** tổng hợp trong SQL, đọc cursor, stream theo batch hay xử lý trên mảng đã nằm trong bộ nhớ; không tải mọi dữ liệu chỉ để gọi `filter()` nếu nguồn hỗ trợ tổng hợp hiệu quả.
5. **Thiết kế accumulator có quyền sở hữu rõ:** giữ trạng thái cục bộ, tránh lộ `Set`/`Map` có thể bị sửa từ ngoài và định nghĩa kết quả đầu ra ổn định.
6. **Tính chi phí thời gian và bộ nhớ:** O(n) không đủ; cần biết số nhóm, số ID phân biệt, dung lượng mảng, số lần cấp phát và chi phí chuyển đổi.
7. **Xử lý lỗi và retry:** xác định snapshot, checkpoint, idempotency và cách ghép kết quả khi nguồn hoặc worker chạy lại.
8. **Benchmark đúng workload:** so sánh đa lượt, một lượt, batching và SQL; đo CPU, bộ nhớ đỉnh, số lần truy cập nguồn, cache miss, p95 và thông lượng khi phù hợp.

### Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều cần hiểu đúng |
|---|---|
| “Năm lần `filter` là O(n²).” | Với năm phép quét độc lập, đó là O(5n), tức O(n) theo n; hằng số vẫn có thể đáng kể. |
| “Một vòng `for` chỉ dùng O(1) RAM.” | `Set`, `Map` hoặc kết quả giữ nhiều khóa có thể cần O(n) bộ nhớ. |
| “Một truy vấn SQL chắc chắn đọc một lần từ đĩa.” | Kế hoạch truy vấn và hoạt động cache/hash/sort quyết định số lượt thực thi vật lý. |
| “Gộp mọi phép tính luôn nhanh hơn.” | Vòng lặp phức tạp có thể tăng nhánh, cache miss hoặc cản trở SIMD. |
| “Đếm distinct của hai batch thì cứ cộng.” | Trùng ID ở nhiều batch khiến kết quả bị đếm lặp. |
| “Đọc streaming là tự động exactly-once.” | Retry, phân trang và đồng thời có thể làm bản ghi xuất hiện lặp hoặc thiếu. |
| “Tính một lượt nghĩa là không cần kiểm thử.” | Càng gộp nhiều chỉ số càng phải kiểm tra bất biến và kết quả so với baseline. |

## 14. Bài tập vận dụng

Một hệ thống có **5 triệu** bản ghi tiến độ, mỗi bản ghi chứa `learnerId`, `courseId`, `lessonId`, `status`, `secondsSpent`, `scorePercent`. Nhóm phân tích cần số học viên phân biệt, số bài hoàn thành, tổng thời gian, thời gian tối đa, trung bình điểm và thống kê theo khóa.

1. Hãy liệt kê trạng thái đủ cho từng phép tính. Trạng thái nào O(1), trạng thái nào tăng theo số học viên hoặc số khóa học?
2. Viết một accumulator cập nhật tối đa `secondsSpent` và trung bình `scorePercent` từ các bản ghi hợp lệ. Cần quy định điều gì với điểm thiếu hoặc `null`?
3. Nếu nguồn phát 10.000 bản ghi mỗi batch, hãy thiết kế cách cập nhật accumulator và chỉ giữ một batch tại một thời điểm. Điều gì sẽ xảy ra nếu batch bị phát lại?
4. Hai worker xử lý hai nửa dữ liệu. Có thể hợp nhất `COUNT`, `SUM`, trung bình và số học viên phân biệt ra sao? Phép hợp nhất nào không được thực hiện bằng cộng đơn thuần?
5. Nếu dashboard cần xuất từng bản ghi đã chuẩn hóa theo **trung bình toàn bộ dữ liệu**, có thể phát kết quả chính xác ngay trong một lượt stream không giữ dữ liệu không? Đề xuất phương án hai lượt, buffer hoặc thay đổi yêu cầu.
6. Với dữ liệu được lưu trong SQL, so sánh một câu `GROUP BY` với việc tải toàn bộ bản ghi rồi tính ở TypeScript. Cần đo những chi phí nào để chọn phương án?
7. Khi đã chuyển sang SoA để quét cột số bằng SIMD, bạn có nên gộp phép `COUNT DISTINCT learnerId` vào vòng quét số hay giữ các bước riêng? Hãy nêu giả thuyết và cách kiểm chứng bằng benchmark.

**Ghi nhớ:** **Đọc một lượt, tính nhiều chỉ số** giúp tái sử dụng dữ liệu đang được xử lý, hạn chế quét lại và có thể giảm I/O, mảng tạm và bộ nhớ đỉnh. Nhưng số lượt duyệt chỉ là một phần của bài toán. Trong DOP, hãy xác định hợp đồng và đơn vị thống kê, giữ accumulator cục bộ, phân biệt tổng hợp chính xác với xấp xỉ, bảo đảm tính nhất quán khi streaming/retry và đo đạc trước khi quyết định gộp vòng lặp, chia batch hay giao việc cho cơ sở dữ liệu.
