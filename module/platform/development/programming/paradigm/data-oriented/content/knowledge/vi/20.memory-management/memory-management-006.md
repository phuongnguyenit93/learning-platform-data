# Đánh đổi giữa đối tượng bất biến, bản sao và áp lực thu gom rác

Một nguyên tắc hữu ích của **Data Oriented Programming (DOP)** là biểu diễn dữ liệu rõ ràng và biến đổi dữ liệu mà không gây tác dụng phụ khó kiểm soát. Thay vì cho nhiều thành phần sửa cùng một đối tượng, ta có thể xem đầu vào là **bất biến** (*immutable*) và trả về một giá trị mới. Cách này khiến quy tắc nghiệp vụ dễ suy luận, dễ kiểm thử, dễ tái sử dụng và thuận lợi cho những hệ thống có nhiều người đọc cùng một trạng thái.

Tuy nhiên, **bất biến không miễn phí**. Tạo đối tượng mới, sao chép mảng hoặc xây snapshot liên tục sẽ tiêu thụ CPU, bộ nhớ và tạo thêm công việc cho **bộ thu gom rác** (*Garbage Collector – GC*) trong các runtime như JVM hoặc JavaScript. Một pipeline tạo hàng triệu đối tượng trung gian mỗi giây có thể tiêu thụ nhiều bộ nhớ tạm, tăng tần suất GC và ảnh hưởng độ trễ, ngay cả khi thuật toán vẫn chỉ có độ phức tạp O(n).

Trong chương **Quản lý bộ nhớ**, bài học này phân tích sự đánh đổi giữa **đối tượng bất biến, bản sao, chia sẻ cấu trúc và biến đổi cục bộ có kiểm soát**. Ta dùng ví dụ tiến độ học tập bằng TypeScript, liên hệ JVM/JavaScript, rồi xem cách bố trí AoS, SoA, AoSoA, ECS, xử lý theo lô và SIMD làm thay đổi chi phí thực tế.

> **Tư tưởng chính:** Hãy giữ tính bất biến ở những **ranh giới cần bảo vệ hợp đồng và quyền sở hữu dữ liệu**, nhưng không cần cấp phát một cấu trúc mới cho từng phép cộng trong mọi vòng lặp. Có thể dùng vùng làm việc có quyền sở hữu cục bộ, tạo kết quả mới ở ranh giới và công bố nó theo cách phù hợp. Mọi tối ưu phải giữ đúng ngữ nghĩa, được chứng minh bằng phép đo trên workload thực tế.

## 1. Bất biến giải quyết vấn đề gì?

Một đối tượng được xem là bất biến nếu trạng thái có thể quan sát của nó **không thay đổi sau khi được tạo hoặc công bố**. Ví dụ, bản ghi tiến độ của một bài học tại thời điểm t có thể được biểu diễn bằng giá trị:

```ts
type LessonProgress = Readonly<{
  lessonId: string;
  secondsSpent: number; // Giây, số nguyên không âm
  completed: boolean;
}>;

const before: LessonProgress = {
  lessonId: "LESSON-01",
  secondsSpent: 120,
  completed: false
};

const after: LessonProgress = {
  ...before,
  secondsSpent: 180
};

console.log(before.secondsSpent); // 120
console.log(after.secondsSpent);  // 180
```

Thay vì gọi `before.secondsSpent += 60`, chương trình tạo `after` với số giây mới, còn `before` giữ nguyên. Điều đó đem lại các lợi ích cụ thể:

- **Trạng thái đầu vào ổn định:** một hàm khác đang giữ `before` không bất ngờ thấy dữ liệu bị thay đổi.
- **Dễ kiểm thử:** truyền cùng dữ liệu vào một phép biến đổi thuần sẽ nhận cùng kết quả, nếu không có phụ thuộc ẩn.
- **Dễ đối chiếu phiên bản:** giữ `before` và `after` để tính chênh lệch, ghi audit hoặc thực hiện undo.
- **Phân tách trách nhiệm:** hàm tính toán quyết định dữ liệu tiếp theo; lớp lưu trữ/điều phối quyết định lúc nào ghi và công bố dữ liệu đó.
- **Đọc đồng thời thuận tiện:** nhiều reader có thể dùng một phiên bản đã xây xong nếu phiên bản thật sự bất biến và được công bố an toàn.

Điểm quan trọng là **bất biến là một cam kết ngữ nghĩa**, không đơn thuần là tên kiểu. Trong TypeScript, `Readonly<T>` chủ yếu được kiểm tra khi biên dịch; ở runtime, object JavaScript vẫn có thể bị sửa qua tham chiếu khác hoặc phép ép kiểu. Một snapshot chỉ thực sự bất biến khi quyền sở hữu và mọi dữ liệu con liên quan được quản lý phù hợp.

## 2. Phân biệt sao chép nông, sao chép sâu và chia sẻ cấu trúc

Giả sử có một đối tượng học viên chứa nhiều bài học:

```ts
const learner = {
  learnerId: "L-01",
  profile: { displayName: "An" },
  lessons: [
    { lessonId: "A", secondsSpent: 120 },
    { lessonId: "B", secondsSpent: 60 }
  ]
};

const shallow = { ...learner };
console.log(shallow !== learner);                  // true
console.log(shallow.lessons === learner.lessons);  // true
console.log(shallow.profile === learner.profile);  // true
```

Phép spread `{ ...learner }` tạo **đối tượng ngoài mới** nhưng dùng lại các tham chiếu tới `profile` và `lessons`. Đó là **sao chép nông** (*shallow copy*). Nếu sau đó sửa `shallow.lessons[0].secondsSpent`, dữ liệu nhìn qua `learner` cũng thay đổi, vì hai object đang chia sẻ cùng một phần tử lồng nhau.

**Sao chép sâu** (*deep copy*) cố gắng tạo bản sao độc lập của toàn bộ cấu trúc có thể sao chép. Ví dụ với những object và array đơn giản:

```ts
const deep = structuredClone(learner);
console.log(deep !== learner);                  // true
console.log(deep.lessons !== learner.lessons);  // true
console.log(deep.lessons[0] !== learner.lessons[0]); // true
```

`structuredClone` không nhận mọi kiểu giá trị; hàm, một số tài nguyên/runtime handle và các giá trị không được hỗ trợ có thể khiến nó lỗi. Nó cũng không thay thế việc thiết kế quyền sở hữu hay tự tạo một phiên bản bất biến. **Sao chép sâu toàn bộ thường đắt hơn sao chép nông**, đặc biệt khi có nhiều bản ghi không đổi.

Lựa chọn thứ ba là **chia sẻ cấu trúc** (*structural sharing*): tạo đối tượng mới ở những đoạn thay đổi, dùng lại những nhánh đã bất biến. Đây là kỹ thuật phổ biến trong các cấu trúc dữ liệu bền vững (*persistent data structures*) và cập nhật trạng thái bất biến.

| Cách xử lý | Tạo mới | Giữ lại | Rủi ro/đánh đổi |
|---|---|---|---|
| Thay đổi tại chỗ | Thường ít hoặc không có object mới | Một object duy nhất | Bên giữ tham chiếu có thể thấy thay đổi không mong muốn; khó giữ snapshot. |
| Sao chép nông | Object hoặc mảng ngoài | Các object con và phần tử | Nếu dữ liệu con còn mutable, việc chia sẻ có thể phá bất biến. |
| Sao chép sâu | Phần lớn hoặc toàn bộ đồ thị dữ liệu | Ít chia sẻ object thông thường | CPU, cấp phát, bộ nhớ đỉnh và GC có thể tăng mạnh. |
| Chia sẻ cấu trúc | Những nhánh thay đổi và các nút đường đi | Những nhánh bất biến không đổi | Cần giữ kỷ luật bất biến; cấu trúc có thể phức tạp hơn. |

## 3. Ví dụ xuyên suốt: cập nhật một bài trong trạng thái học tập

Giả sử hệ thống giữ tiến độ của nhiều học viên, mỗi học viên có nhiều bài. Ta muốn cập nhật một bài nhưng vẫn cho phép code khác sử dụng phiên bản cũ.

```ts
type LearnerProgress = Readonly<{
  learnerId: string;
  lessons: ReadonlyMap<string, LessonProgress>;
}>;

type ProgressState = Readonly<{
  version: number;
  learners: ReadonlyMap<string, LearnerProgress>;
}>;

type StudyCommand = Readonly<{
  learnerId: string;
  lessonId: string;
  addedSeconds: number;
  markComplete: boolean;
}>;

type UpdateResult =
  | Readonly<{ ok: true; state: ProgressState; changed: boolean }>
  | Readonly<{
      ok: false;
      reason:
        | "INVALID_SECONDS"
        | "NOT_FOUND"
        | "DURATION_OVERFLOW"
        | "VERSION_OVERFLOW";
    }>;
```

`ReadonlyMap` mô tả khả năng đọc qua **kiểu TypeScript**. Bản thân `Map` của JavaScript vẫn có thể bị sửa ở runtime nếu có một alias mutable hoặc phép ép kiểu. Trong ví dụ này, quy ước là các `Map` đã đưa vào `ProgressState` **không được sửa sau khi công bố**; mọi cập nhật phải tạo `Map` mới cho những tầng liên quan.

Ta triển khai phép biến đổi một yêu cầu học tập như sau:

```ts
function applyStudy(
  state: ProgressState,
  command: StudyCommand
): UpdateResult {
  if (!Number.isSafeInteger(command.addedSeconds) ||
      command.addedSeconds < 0) {
    return { ok: false, reason: "INVALID_SECONDS" };
  }

  const learner = state.learners.get(command.learnerId);
  const previous = learner?.lessons.get(command.lessonId);
  if (learner === undefined || previous === undefined) {
    return { ok: false, reason: "NOT_FOUND" };
  }

  // Giả định dữ liệu nguồn đã được kiểm tra theo hợp đồng.
  const secondsSpent = previous.secondsSpent + command.addedSeconds;
  if (!Number.isSafeInteger(secondsSpent)) {
    return { ok: false, reason: "DURATION_OVERFLOW" };
  }

  const completed = previous.completed || command.markComplete;

  // Không đổi dữ liệu thì không cần copy hoặc tăng version.
  if (secondsSpent === previous.secondsSpent &&
      completed === previous.completed) {
    return { ok: true, state, changed: false };
  }

  if (!Number.isSafeInteger(state.version + 1)) {
    return { ok: false, reason: "VERSION_OVERFLOW" };
  }

  // Sao chép nông theo đường đi tới bản ghi thay đổi.
  const nextLessons = new Map(learner.lessons);
  nextLessons.set(command.lessonId, {
    ...previous,
    secondsSpent,
    completed
  });

  const nextLearners = new Map(state.learners);
  nextLearners.set(command.learnerId, {
    ...learner,
    lessons: nextLessons
  });

  return {
    ok: true,
    changed: true,
    state: { version: state.version + 1, learners: nextLearners }
  };
}
```

Hàm không sửa `state.learners` hoặc `learner.lessons` của bản cũ. Nó tạo **hai `Map` mới**, một `LessonProgress` mới và một object `LearnerProgress` mới. Các học viên khác cùng bài học không đổi được **dùng lại tham chiếu**; vì thế đây không phải sao chép sâu toàn bộ tiến độ.

```ts
const oldState: ProgressState = {
  version: 1,
  learners: new Map([
    ["L-01", {
      learnerId: "L-01",
      lessons: new Map([
        ["LESSON-01", {
          lessonId: "LESSON-01", secondsSpent: 120, completed: false
        }]
      ])
    }],
    ["L-02", {
      learnerId: "L-02",
      lessons: new Map([
        ["LESSON-02", {
          lessonId: "LESSON-02", secondsSpent: 90, completed: true
        }]
      ])
    }]
  ])
};

const decision = applyStudy(oldState, {
  learnerId: "L-01",
  lessonId: "LESSON-01",
  addedSeconds: 60,
  markComplete: true
});

if (decision.ok) {
  const newState = decision.state;
  console.log(oldState.version); // 1
  console.log(newState.version); // 2
  console.log(oldState.learners.get("L-01")?.lessons.get("LESSON-01")
    ?.secondsSpent); // 120
  console.log(newState.learners.get("L-01")?.lessons.get("LESSON-01")
    ?.secondsSpent); // 180

  // Nhánh học viên L-02 không thay đổi được chia sẻ.
  console.log(
    oldState.learners.get("L-02") === newState.learners.get("L-02")
  ); // true
}
```

### Kết quả đúng chưa đồng nghĩa hiệu năng tối ưu

Hai `Map` mới được tạo bằng `new Map(existingMap)` phải duyệt và sao chép các cặp khóa–giá trị của Map nguồn. Nếu có **L học viên** và học viên được sửa có **K bài**, chi phí điển hình cho mỗi lần cập nhật là **O(L + K)** về thời gian lẫn phần bộ nhớ mới chứa các entry tham chiếu, chưa kể những object nhỏ. Đây là **sao chép chọn lọc theo tầng**, nhưng không phải chi phí O(1) hay O(độ sâu) theo số khóa nếu mỗi tầng là `Map` thường phải sao chép toàn bộ.

Nếu L rất lớn, sao chép Map tất cả học viên chỉ để đổi một bài có thể không phù hợp. Khi đó cần cân nhắc cấu trúc dữ liệu persistent có nhánh chia sẻ, chia vùng theo học viên, repository lưu riêng từng học viên hoặc thiết kế buffer với quyền sở hữu độc lập.

## 4. Mô hình chi phí: live set, allocation rate và GC

Khi nói một phiên bản “ngốn bộ nhớ”, cần phân biệt ba đại lượng:

1. **Live set:** lượng dữ liệu vẫn còn được các tham chiếu còn sống giữ lại tại một thời điểm.
2. **Allocation rate:** lượng đối tượng/bộ nhớ mới được cấp phát trong một đơn vị thời gian, ví dụ MB/giây.
3. **Peak memory:** bộ nhớ đỉnh khi dữ liệu cũ, dữ liệu mới, bản sao tạm và cấu trúc phụ trợ cùng tồn tại.

Một chương trình có live set nhỏ nhưng tạo rất nhiều đối tượng ngắn hạn vẫn có thể kích hoạt GC thường xuyên. Ngược lại, chương trình giữ nhiều snapshot lớn có live set cao dù tốc độ cấp phát không lớn. **Tổng cấp phát, bộ nhớ đang sống và thời gian GC không phải một con số**.

Giả sử mỗi giây có `q` bản cập nhật, mỗi lần cần tạo xấp xỉ `b` byte dữ liệu mới. Ước lượng sơ bộ về lưu lượng cấp phát là:

\[
R_{\text{allocation}} \approx q\times b\quad\text{(byte/giây)}.
\]

Nếu `q = 20.000` và mỗi lần cập nhật thực tế cấp phát khoảng `8 KiB`, lưu lượng tạo dữ liệu mới khoảng `160.000 KiB/s`, tức xấp xỉ **156,25 MiB/s**. Đây chỉ là ví dụ tính theo giả định, **không phải kích thước mà JavaScript engine hay JVM bảo đảm**. `Map`, object, chuỗi và bộ đệm có overhead phụ thuộc runtime, cách bố trí và khả năng tối ưu hóa.

| Hiện tượng | Nguyên nhân có thể | Cách quan sát |
|---|---|---|
| Nhiều GC ngắn | Cấp phát đối tượng ngắn hạn nhanh | Allocation profiler, log GC, số lần GC theo khoảng thời gian. |
| Pause kéo dài hoặc dao động độ trễ | Bộ nhớ sống lớn, collector/heap và tải thực thi | Phân bố pause, p95/p99 latency, heap/live size. |
| Bộ nhớ đỉnh tăng khi cập nhật | Nhiều snapshot/buffer cũ và mới cùng tồn tại | Heap dump, memory profiler, RSS và bộ nhớ off-heap. |
| CPU tăng nhưng heap không lớn | Sao chép entry, hash, duyệt dữ liệu, cập nhật metadata | CPU profiler, sampling và benchmark phần biến đổi. |
| Giữ đối tượng không cần thiết | Snapshot cũ còn được cache/reader/closure tham chiếu | Retained object graph, đường tham chiếu đến GC root. |

GC không nhất thiết “quét toàn bộ mọi object ở mỗi lần thu gom”. Nhiều runtime hiện đại sử dụng các chiến lược theo thế hệ, đồng thời hoặc chia vùng. Tuy nhiên, chi phí cấp phát, theo dõi tham chiếu, dọn đối tượng sống/chết và các pause/đoạn CPU phụ trợ **vẫn cần được đo**. Không thể kết luận “GC luôn chậm” hay “object ngắn hạn gần như miễn phí” cho mọi workload.

## 5. Sao chép sâu toàn bộ so với sao chép đường đi

Ta có thể hình dung đồ thị trạng thái:

```text
Phiên bản S0                                 Phiên bản S1

State v1                                    State v2 (mới)
   |                                          |
Learners Map -------------------->          Learners Map (mới)
   |         |                                |         |
L-01       L-02                             L-01'     L-02
   |         |                                |         |
Lessons0  Lessons2                          Lessons1  Lessons2 (chia sẻ)
   |                                          |
Lesson A                                   Lesson A' (mới)

Chỉ những nút trên đường thay đổi được tạo lại;
những nhánh không đổi có thể dùng chung nếu thực sự bất biến.
```

Nếu dùng `structuredClone(oldState)` với ví dụ `Map` hợp lệ và sau đó sửa bản sao, ta sao chép nhiều học viên và bài học **không có thay đổi**. Về mặt chi phí, đây thường là O(N) với N là số đối tượng/entry được duyệt trong đồ thị, đồng thời cần bộ nhớ tương ứng cho bản sao. Sao chép chọn lọc có thể rẻ hơn nếu phần thay đổi nhỏ so với tổng thể.

Nhưng **chia sẻ không đồng nghĩa tự động an toàn**. Nếu một nơi giữ quyền sửa `LearnerProgress` hoặc `LessonProgress` của nhánh dùng chung, việc sửa đó sẽ làm hai phiên bản quan sát khác nhau theo cách khó kiểm soát. Chia sẻ cấu trúc cần **deep immutability theo hợp đồng**, persistent collection thực sự hoặc giới hạn quyền sửa đủ chặt.

### Một tối ưu nhỏ có ý nghĩa: bỏ qua cập nhật không thay đổi

Trong `applyStudy()`, nếu `addedSeconds === 0` và trạng thái `completed` không đổi, hàm trả lại chính `state`, không clone Map nào. Với dữ liệu có nhiều sự kiện trùng hoặc thay đổi vô hiệu, đường **no-op** này có thể giảm đáng kể cấp phát.

Tuy vậy, nếu hợp đồng yêu cầu **mỗi command hợp lệ đều tạo event hoặc tăng version**, không được tự ý bỏ qua cập nhật chỉ vì giá trị nghiệp vụ trông giống nhau. Quy tắc no-op phải được thiết kế theo ngữ nghĩa, không phải chỉ là mẹo hiệu năng.

## 6. Cấu trúc persistent và copy-on-write

**Persistent data structure** giữ khả năng truy cập các phiên bản cũ sau khi tạo phiên bản mới. Một cấu trúc cây chia nhánh như hash-array-mapped trie (**HAMT**) hoặc vector trie thường tạo lại các nút trên đường từ gốc tới vị trí thay đổi và dùng lại những nhánh khác. Với nhánh có số phần tử hữu hạn, số tầng có thể tăng cỡ **O(log_B N)** theo số phần tử N và hệ số phân nhánh B; đó là mô hình điển hình, còn chi phí thật phụ thuộc cấu trúc, hash, độ sâu và cách xử lý xung đột.

```text
Persistent tree (khái niệm):

S0 root              S1 root (mới)
  /   \                /   \
 A     B              A     B' (mới)
      / \                  / \
     C   D                C   D' (mới)

A và C được chia sẻ vì không thay đổi.
```

**Copy-on-write (COW)** là chiến lược trì hoãn sao chép tới khi có thao tác ghi vào dữ liệu đang được chia sẻ. COW có nhiều hình thức: sao chép toàn bộ buffer khi ghi lần đầu, sao chép theo trang, theo chunk hoặc theo nút của cấu trúc persistent. Không nên xem COW luôn có O(log N): nếu chỉ chia sẻ một mảng phẳng rồi clone cả mảng khi ghi, lần ghi đầu vẫn có thể tốn O(N).

Đánh đổi của các cấu trúc này:

- Có thể giảm sao chép khi một tỷ lệ nhỏ dữ liệu thay đổi giữa các phiên bản.
- Giữ nhiều phiên bản cũ đồng thời thuận tiện hơn, nhưng các nút dùng chung chỉ được giải phóng khi **không còn phiên bản nào tham chiếu**.
- Có thêm nút/metadata và các bước truy cập gián tiếp; quét tuyến tính trên một mảng liên tục vẫn có thể có lợi thế cache rõ rệt.
- Cần thư viện, cấu trúc hoặc cách dùng đảm bảo không có alias mutable phá bất biến.

Với một backend cập nhật vài khóa trong tập hàng triệu mục, persistent map có thể hợp lý hơn việc tạo `new Map(hugeMap)` cho mọi cập nhật. Ngược lại, một pipeline chỉ xử lý mảng số tuần tự có thể không hưởng lợi từ việc biến mỗi phần tử thành một nút cây.

## 7. Biến đổi cục bộ có kiểm soát: giảm rác mà vẫn rõ hợp đồng

DOP không bắt buộc mọi phép biến đổi **cấp phát một object mới cho mỗi lần cộng**. Ta có thể dùng **trạng thái cục bộ do hàm sở hữu**, cập nhật nó khi duyệt dữ liệu, sau đó xuất ra một kết quả bất biến theo hợp đồng.

Giả sử cần tính tổng thời gian học và số bài hoàn thành theo học viên:

```ts
type ProgressEvent = Readonly<{
  learnerId: string;
  secondsSpent: number;
  completed: boolean;
}>;

type LearnerSummary = Readonly<{
  learnerId: string;
  totalSeconds: number;
  completedLessons: number;
}>;

function summarizeByLearner(
  rows: readonly ProgressEvent[]
): readonly LearnerSummary[] {
  const totals = new Map<string, {
    totalSeconds: number;
    completedLessons: number;
  }>();

  for (const row of rows) {
    if (!row.learnerId.trim() ||
        !Number.isSafeInteger(row.secondsSpent) ||
        row.secondsSpent < 0) {
      throw new Error("Invalid progress row");
    }

    let sum = totals.get(row.learnerId);
    if (sum === undefined) {
      sum = { totalSeconds: 0, completedLessons: 0 };
      totals.set(row.learnerId, sum);
    }

    const nextSeconds = sum.totalSeconds + row.secondsSpent;
    if (!Number.isSafeInteger(nextSeconds)) {
      throw new Error("Total seconds overflow");
    }
    sum.totalSeconds = nextSeconds;
    if (row.completed) sum.completedLessons += 1;
  }

  return [...totals.entries()]
    .map(([learnerId, sum]) => ({ learnerId, ...sum }))
    .sort((a, b) => a.learnerId < b.learnerId ? -1 :
      a.learnerId > b.learnerId ? 1 : 0);
}
```

`totals` và các object bên trong nó **có thể thay đổi**, nhưng chúng chỉ tồn tại trong hàm, không bị công bố cho luồng khác và không sửa dữ liệu đầu vào `rows`. Kết quả công khai là những object mới, và hàm không giữ alias mutable tới accumulator sau khi trả về.

Nếu n là số bản ghi và u là số học viên phân biệt, bộ nhớ cục bộ tăng theo **O(u)** thay vì tạo thêm một object trung gian cho từng dòng. Tổng chi phí thời gian điển hình là O(n) cho cập nhật Map (trung bình), cộng O(u log u) khi sắp xếp kết quả. Nếu yêu cầu thứ tự kết quả không quan trọng, có thể bỏ bước sort. Trước khi làm vậy, phải kiểm tra **hợp đồng đầu ra** có cam kết thứ tự hay không.

**Cẩn trọng về đơn vị thống kê:** mã trên đếm số *bản ghi đánh dấu completed*. Nếu `rows` là luồng sự kiện lịch sử và có nhiều sự kiện completed cùng bài, đó không nhất thiết là số bài hoàn thành phân biệt. Định nghĩa dữ liệu phải đúng trước khi tối ưu cấp phát.

## 8. Vì sao `map/filter/reduce` không luôn miễn phí?

Các phép biến đổi kiểu pipeline rất rõ nghĩa:

```ts
const total = rows
  .filter(row => row.secondsSpent > 0)
  .map(row => row.secondsSpent)
  .reduce((sum, seconds) => sum + seconds, 0);
```

Tuy nhiên, `filter()` và `map()` trên mảng JavaScript thông thường tạo ra **mảng trung gian**. Cách này thường ổn với dữ liệu nhỏ hoặc logic cần minh bạch, nhưng trong đường nóng xử lý hàng triệu phần tử, chúng có thể tạo thêm lượt quét, cấp phát và áp lực GC. Các phần tử object được giữ lại qua `filter()` thường chỉ được **sao chép tham chiếu**, không tự deep clone.

Một phiên bản không tạo mảng trung gian:

```ts
let total = 0;
for (const row of rows) {
  if (row.secondsSpent > 0) {
    total += row.secondsSpent;
  }
}
```

Với dữ liệu và miền số phù hợp, hai cách tính tổng cùng kết quả nhưng có đặc điểm cấp phát khác nhau. Cũng cần lưu ý số thực có thể bị ảnh hưởng bởi thay đổi thứ tự cộng; trong ví dụ hai phiên bản duyệt cùng thứ tự nên không cố ý tái sắp phép cộng. Nếu số tổng có thể vượt `Number.MAX_SAFE_INTEGER`, phải dùng mô hình số học đúng hợp đồng thay vì chỉ tối ưu vòng lặp.

Không nên biến mọi pipeline thành vòng lặp thủ công vì thành kiến “functional chậm”. Runtime có thể tối ưu một số phép toán, và chi phí thực tế phụ thuộc cỡ dữ liệu, tần suất gọi, loại phần tử và mục tiêu độ trễ. **Hãy profile nơi đáng tối ưu**; giữ mã rõ và tách thành các hàm thuần nếu chi phí không nằm ở đây.

## 9. SoA, TypedArray và chi phí snapshot vùng dữ liệu lớn

Khi xử lý nhiều thực thể có tọa độ hoặc vận tốc, **Array of Structures (AoS)** lưu theo bản ghi còn **Structure of Arrays (SoA)** lưu từng trường thành một cột. SoA với `Float32Array`, `Int32Array` hoặc `Uint8Array` có thể giảm số lượng object nhỏ và làm dữ liệu số nằm trong vùng nhớ liên tiếp, thuận tiện cho quét theo lô và tạo cơ hội SIMD.

```ts
type ParticleColumns = Readonly<{
  x: Float32Array;
  vx: Float32Array;
  active: Uint8Array;
}>;

function advanceSnapshot(
  source: ParticleColumns,
  dtSeconds: number
): ParticleColumns {
  if (source.x.length !== source.vx.length ||
      source.x.length !== source.active.length ||
      !Number.isFinite(dtSeconds) || dtSeconds < 0) {
    throw new Error("Invalid particle input");
  }

  // Tạo x mới; hai cột không đổi được chia sẻ theo hợp đồng read-only.
  const nextX = new Float32Array(source.x.length);
  for (let i = 0; i < nextX.length; i++) {
    nextX[i] = source.active[i] === 0
      ? source.x[i]
      : source.x[i] + source.vx[i] * dtSeconds;
  }
  return { x: nextX, vx: source.vx, active: source.active };
}

const particles: ParticleColumns = {
  x: Float32Array.from([0, 5]),
  vx: Float32Array.from([2, 1]),
  active: Uint8Array.from([1, 0])
};
const moved = advanceSnapshot(particles, 0.5);
console.log([...moved.x]);       // [1, 5]
console.log([...particles.x]);   // [0, 5]
```

`Float32Array` dành **4 byte payload cho mỗi phần tử**; `Uint8Array` dành 1 byte. Nếu có n = 1.000.000 phần tử cho ba cột như trên, payload dữ liệu là `n × (4 + 4 + 1) = 9.000.000 byte`, xấp xỉ **8,58 MiB**. Con số này chưa tính object `TypedArray`, `ArrayBuffer`, thông tin entity, chỉ mục hay vùng cấp phát khác.

Trong hàm `advanceSnapshot`, bản mới chỉ tạo **một cột x** có payload `4n` byte; hai cột `vx` và `active` được dùng chung. Nếu chúng thực sự bất biến và không còn một tác giả nào sửa chúng, đây là dạng **chia sẻ theo cột**. Nhưng `Readonly<ParticleColumns>` **không biến nội dung `Float32Array` thành bất biến** ở runtime. Cần quy tắc sở hữu hoặc sao chép để tránh một nơi sửa `source.vx` sau khi bản mới đã công bố.

Mặt khác, nếu mọi frame đều tạo bản sao `x` mới cho một triệu hạt, tốc độ cấp phát và bộ nhớ đỉnh có thể cao. Một engine hiệu năng cao có thể dùng **double buffering**, cập nhật một buffer riêng rồi công bố khi mọi tác vụ ghi kết thúc; buffer cũ chỉ được tái sử dụng khi không còn reader đang dùng. Đây là lựa chọn khác với snapshot tạo mới ở mỗi frame và đòi hỏi quản lý đồng bộ, quyền sở hữu rõ ràng.

## 10. AoSoA, ECS và quyền sở hữu dữ liệu theo khối

**Array of Structures of Arrays (AoSoA)** chia dữ liệu thành các khối nhỏ, mỗi khối chứa mảng theo trường. **ECS (Entity Component System)** tổ chức entity ID, component dữ liệu và system xử lý; nhiều ECS sử dụng chunk hoặc archetype để gom những entity có cùng loại component.

Thay vì sao chép toàn bộ `Position[]` mỗi khi một entity thay đổi, một hệ thống có thể:

- **Sao chép chunk bị thay đổi:** những chunk không đổi được chia sẻ qua các snapshot, những chunk bị ghi tạo phiên bản mới.
- **Duy trì một vùng làm việc writer-owned:** system cập nhật tại chỗ trong vùng mình sở hữu; tới điểm đồng bộ mới công bố snapshot/phiên bản.
- **Gom nhiều thay đổi theo batch:** áp dụng nhiều command lên một vùng mới trước khi xuất bản, thay vì sao chép từng lần.
- **Lưu thành phần có hot/cold data riêng:** các system quét `Position`/`Velocity` không cần kéo theo chuỗi mô tả, metadata hoặc các trường ít sử dụng.

Ví dụ sơ đồ copy-on-write theo chunk:

```text
Snapshot S0:
    chunk 0  ─────┐
    chunk 1  ─────┼──── dữ liệu immutable đang đọc
    chunk 2  ─────┘

Writer sửa entity thuộc chunk 1:
    tạo chunk 1' và thay dữ liệu trong chunk 1'

Snapshot S1:
    chunk 0  ─────────── chia sẻ S0
    chunk 1' ─────────── riêng S1
    chunk 2  ─────────── chia sẻ S0
```

Phương án này có thể giảm khối lượng sao chép khi thay đổi nằm trong ít chunk. Tuy nhiên, kích thước chunk lớn có thể làm một thay đổi nhỏ kéo theo nhiều dữ liệu; chunk nhỏ làm tăng metadata, chỉ mục và số cấp phát. Cần cân nhắc **tính cục bộ bộ nhớ, chi phí chia sẻ/thu hồi và SIMD** cùng một lúc.

Khi nhiều system đọc/ghi dữ liệu trong ECS, mọi cách dùng chung chunk phải tuân thủ lịch thực thi, ranh giới đọc/ghi và thời điểm công bố. **Chia sẻ cấu trúc không tự bảo đảm an toàn luồng** nếu dữ liệu bên trong còn bị sửa đồng thời.

## 11. Tính bất biến, đa luồng và vòng đời phiên bản

Ảnh chụp bất biến đặc biệt hữu ích trong mô hình **nhiều reader, ít writer**. Một writer có thể xây bản mới, kiểm tra bất biến rồi công bố qua primitive đồng bộ; các reader giữ phiên bản hiện có và không phải chờ writer sửa từng trường.

```mermaid
flowchart LR
    S0[Snapshot S0 bất biến] --> R1[Reader 1 giữ S0]
    S0 --> W[Writer tính S1 riêng]
    W --> V[Kiểm tra bất biến S1]
    V --> P[Công bố S1 an toàn]
    P --> R2[Reader 2 giữ S1]
    R1 --> END[Đọc xong rồi thả S0]
```

Nhưng phải đáp ứng cả ba điều kiện:

1. **Bản đã công bố không còn bị sửa**, kể cả vùng con được chia sẻ.
2. **Công bố an toàn** tạo quan hệ đồng bộ phù hợp giữa người ghi và người đọc; không dùng một biến con trỏ/biến toàn cục không được bảo vệ rồi giả định mọi CPU sẽ nhìn thấy trạng thái hoàn chỉnh.
3. **Quản lý vòng đời** giữ snapshot cũ còn sống khi reader đang sử dụng. `shared_ptr`, quản lý epoch, phiên bản hoặc GC của runtime có thể giải quyết một phần vòng đời, nhưng vẫn cần hợp đồng nhất quán.

Hai writer có thể cùng tính từ một bản cũ rồi công bố hai bản khác nhau, gây **lost update** dù mỗi bản đều bất biến. Cần mutex writer, compare-and-swap với bước tính lại, hàng đợi single-writer hoặc một giao thức phù hợp. **Bất biến không thay thế đồng bộ**.

Trong JavaScript trên một luồng sự kiện thông thường, các callback không đồng thời chạy mã JavaScript trên cùng một agent, nhưng `await` có thể làm tác vụ bị xen kẽ theo thời gian và trạng thái logic trở nên cũ. Với `Worker`/`SharedArrayBuffer` còn có trường hợp bộ nhớ thật sự được chia sẻ; khi đó cần cơ chế đồng bộ của nền tảng. Đừng suy luận “đang dùng JavaScript nên không bao giờ có vấn đề cạnh tranh”.

## 12. GC trên JVM và JavaScript: những điều có thể và không thể giả định

**Trên JVM**, nhiều đối tượng mới thường được cấp phát vào các vùng quản lý theo cách hỗ trợ cấp phát nhanh trong trường hợp thông dụng. Một số collector có chiến lược theo thế hệ, song song hoặc đồng thời; thời gian tạm dừng và lượng công việc GC phụ thuộc thuật toán, cấu hình heap, đối tượng sống và tải ứng dụng. Không nên mặc định mọi object ngắn hạn đều được dọn với cùng chi phí.

**HotSpot JIT** cũng có thể thực hiện *escape analysis* hoặc *scalar replacement*: nếu chứng minh một object cục bộ không cần tồn tại dưới dạng cấp phát heap quan sát được, một số cấp phát có thể được loại bỏ hoặc các trường được lưu tạm trong thanh ghi/stack theo tối ưu máy. Nhưng không có cam kết rằng mọi `new` trong mã Java đều biến mất; object đưa vào collection, thoát ra ngoài hàm hoặc liên quan tới tính đa hình/phụ thuộc phức tạp có thể làm tối ưu khó hơn.

```java
record Point(int x, int y) {}

static int sumCoordinates(int x, int y) {
    Point p = new Point(x, y);
    return p.x() + p.y();
}
```

Đây là ví dụ **ứng viên** cho tối ưu cấp phát nếu JIT chứng minh được điều kiện phù hợp; không phải bảo đảm máy luôn loại object. `record` trong Java làm các trường thành giá trị final theo thiết kế, nhưng **bất biến chỉ nông** nếu một thành phần của record là mảng hoặc tham chiếu tới object mutable.

**Trên JavaScript**, các engine có nhiều tối ưu về hình dạng object, cấp phát và GC; song hành vi cụ thể phụ thuộc trình duyệt hoặc Node.js, phiên bản engine và workload. `Object.freeze()` chặn thay đổi thuộc tính trực tiếp ở mức object được freeze nhưng mặc định **không đóng băng sâu các object con**; nó không biến một `Map` hoặc `TypedArray` thành persistent collection.

```ts
const outer = Object.freeze({
  metadata: { label: "v1" }
});

// Property outer.metadata không thể bị gán lại qua object đã freeze,
// nhưng object con ban đầu vẫn có thể bị sửa nếu không freeze riêng.
outer.metadata.label = "v2";
```

Điểm chung giữa JVM và JavaScript: **không ước lượng chi phí chỉ bằng số dòng chứa `new` hoặc số dấu spread**. Tối ưu của JIT, lifetime, heap configuration và tỷ lệ object còn sống ảnh hưởng kết quả. Hãy đo chính application, phiên bản runtime và dạng dữ liệu đã chọn.

## 13. Bộ nhớ đỉnh, thế hệ dữ liệu và giữ snapshot quá lâu

Một vấn đề của immutable state là **nhiều phiên bản cùng tồn tại**:

```text
Thời điểm t0: reader A giữ S0
Thời điểm t1: writer công bố S1; reader B giữ S1
Thời điểm t2: writer công bố S2; reader C giữ S2

S0, S1, S2 đều có thể còn sống vì vẫn có nơi tham chiếu.
```

Ngay cả khi phần lớn cấu trúc được chia sẻ, những nút thuộc phiên bản cũ chưa được giải phóng khi vẫn được tham chiếu từ reader hoặc cache. Nếu một tác vụ nền giữ một snapshot lớn trong closure, hàng đợi hoặc biến toàn cục, live set có thể tăng lâu hơn dự kiến. GC chỉ thu hồi dữ liệu không còn reachable theo cơ chế của runtime; nó không thể tự giải phóng bản cũ mà ứng dụng vẫn có lý do giữ lại.

Điều này dẫn tới các lựa chọn thiết kế:

- Giới hạn **thời gian giữ snapshot** ở reader khi hợp đồng cho phép.
- Giới hạn số phiên bản hoặc chính sách cache, có quan sát bộ nhớ đỉnh.
- Dùng cấu trúc chia sẻ hoặc copy-on-write để giảm dữ liệu khác biệt giữa các phiên bản.
- Dùng batch/điểm commit thay vì công bố một snapshot sau từng sự kiện nhỏ.
- Với yêu cầu độ mới nghiêm ngặt, xác định version và ranh giới đồng bộ thay vì giữ mọi phiên bản vô hạn.

Với stream hay API xử lý dữ liệu lớn, cần cân nhắc **backpressure**: nếu tốc độ tạo object/batch cao hơn tốc độ tiêu thụ, hàng đợi giữ các bản ghi chưa xử lý và khiến bộ nhớ tăng, dù thuật toán mỗi batch có bộ nhớ nhỏ. Quản lý vòng đời và nhịp sản xuất–tiêu thụ quan trọng không kém cách chọn immutable hay mutable.

## 14. Ước lượng chi phí trước khi benchmark

Các mô hình đơn giản giúp nhận ra thiết kế có nguy cơ đắt, dù chưa phải số liệu thực tế:

| Thiết kế | Thời gian mỗi cập nhật (mô hình) | Bộ nhớ mới mỗi cập nhật | Ghi chú |
|---|---|---|---|
| Sửa một trường trong object do một writer sở hữu | Thường O(1) | Thường O(1) | Cần quản lý người đọc và lịch ghi. |
| Sao chép sâu toàn đồ thị N phần tử | O(N) | O(N) | Dễ có bản độc lập nhưng rất tốn cho thay đổi nhỏ. |
| `new Map()` từ Map L mục rồi cập nhật một khóa | O(L) | O(L) entry tham chiếu | Cần tính cả các tầng Map phải sao chép. |
| Persistent trie cập nhật một khóa | Thường theo độ sâu cấu trúc, có thể O(log_B N) | Các nút đường đi | Phụ thuộc cấu trúc và hashing thực tế. |
| Copy-on-write nguyên chunk B phần tử | O(B) khi chunk cần copy | O(B) payload + metadata | Tiết kiệm nếu số chunk đổi nhỏ; đắt nếu B quá lớn. |
| Gom k thay đổi rồi tạo một snapshot | Phụ thuộc tổng thay đổi và cách gom | Có thể ít hơn k lần copy | Đổi lấy độ trễ công bố theo batch. |

Ví dụ với một triệu phần tử số có ba cột `float32`, `float32`, `uint8`, **payload** là 9 triệu byte. Sao chép toàn bộ các cột để tạo snapshot thứ hai cần **ít nhất** lượng payload đó cho bản mới, trước overhead. Sao chép riêng một cột `float32` cần **4 triệu byte payload**, còn các cột khác dùng chung nếu an toàn. Với hai phiên bản đầy đủ đang sống, tổng payload tối thiểu là 18 triệu byte nếu không chia sẻ gì. Con số này chưa phản ánh bộ nhớ của container, heap, chỉ mục, padding hay các buffer tạm.

Một hệ thống cũng có thể giảm cấp phát bằng **buffer pool**, nhưng tái sử dụng buffer cần quy tắc vòng đời rất chặt: không được đưa buffer vào pool khi còn reader giữ tham chiếu. “Reuse” không an toàn là nguồn lỗi dữ liệu và cạnh tranh khó kiểm tra, đặc biệt khi nhiều luồng cùng xử lý theo lô.

## 15. Đo hiệu năng và áp lực GC đúng cách

Trước khi thay cấu trúc, hãy mô tả workload: **bao nhiêu đối tượng, bao nhiêu cập nhật/giây, tỷ lệ đọc/ghi, tỷ lệ thay đổi, số reader và thời gian giữ phiên bản**. Sau đó so sánh phương án trên cùng đầu vào và cùng hợp đồng đầu ra.

Một quy trình đo có kiểm soát:

1. **Kiểm tra tính đúng trước:** bản cũ không đổi, bản mới có đúng các giá trị, không có nhánh dùng chung còn bị sửa và tất cả phép tổng hợp giữ nguyên ngữ nghĩa.
2. **Tạo dữ liệu đại diện:** số học viên, số bài trên học viên, phần trăm command no-op, phân bố nhóm, tần suất batch, kích thước typed array.
3. **Khởi động runtime hợp lý:** phân biệt thời gian khởi động, warm-up JIT và trạng thái tải ổn định. Dùng JMH cho microbenchmark JVM khi phù hợp; Node.js/JavaScript cũng cần nhiều lượt đo và profiler tương ứng.
4. **Đo đầu cuối:** không chỉ tính thời gian `applyStudy()`, mà cả đọc, tạo bản mới, validation, serialize JSON, ghi/publish và giải phóng bản cũ theo vòng đời ứng dụng.
5. **Theo dõi allocation:** số byte cấp phát/giây, object count nếu công cụ hỗ trợ, heap used/live size, tần suất và thời lượng GC, RSS/bộ nhớ vùng buffer.
6. **Đo phân bố độ trễ:** xem p50, p95/p99 và throughput; GC hoặc việc copy lớn có thể ảnh hưởng tail latency nhiều hơn median.
7. **Thử nhiều chiến lược:** deep copy, shallow/path copy, persistent map, local mutable accumulator, batch, COW chunk và buffer theo pha nếu workload cần.
8. **Ghi nhận môi trường:** CPU, RAM, phiên bản JVM/Node, heap flags, garbage collector, số thread và cơ chế cấp phát.

| Phương án | Đúng hợp đồng? | Allocation/giây | Heap/live size | GC pause | p95/p99 | Chi phí bảo trì |
|---|---|---|---|---|---|---|
| Deep copy | Kiểm tra | Đo | Đo | Đo | Đo | Thường đơn giản về cô lập |
| Shallow copy + kỷ luật bất biến | Kiểm tra | Đo | Đo | Đo | Đo | Cần kiểm soát alias |
| Persistent data structure | Kiểm tra | Đo | Đo | Đo | Đo | Cần hiểu cấu trúc và thư viện |
| Mutable accumulator cục bộ | Kiểm tra | Đo | Đo | Đo | Đo | Rõ quyền sở hữu |
| COW chunk / double buffer | Kiểm tra | Đo | Đo | Đo | Đo | Phức tạp về đồng bộ và vòng đời |

Không điền số benchmark tưởng tượng. Một phiên bản tạo ít object hơn vẫn có thể chậm hơn do cache locality kém hoặc thao tác Map phức tạp. Ngược lại, một phiên bản nhiều cấp phát ngắn hạn đôi khi vẫn đạt mục tiêu nhờ runtime tối ưu. **Giảm GC chỉ có giá trị khi nó cải thiện chỉ số sản phẩm hoặc giới hạn tài nguyên thực tế**.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều cần hiểu đúng |
|---|---|
| “Immutable luôn nhanh hơn vì không cần khóa.” | Có thể tăng chi phí sao chép, cấp phát và giữ phiên bản; an toàn luồng vẫn cần công bố và vòng đời đúng. |
| “Dùng `Readonly` là dữ liệu đã đóng băng.” | TypeScript kiểm tra tĩnh; object, Map và TypedArray vẫn có thể bị sửa ở runtime qua alias. |
| “Spread một object là sao chép sâu.” | Spread chỉ sao chép các thuộc tính ngoài và chia sẻ object con. |
| “Copy-on-write luôn O(1).” | COW trên mảng phẳng có thể copy O(n) ở lần ghi đầu; chi phí phụ thuộc đơn vị sao chép. |
| “GC chỉ phụ thuộc số object đang sống.” | Tốc độ cấp phát, tuổi thọ, đồ thị tham chiếu và collector cũng ảnh hưởng. |
| “Hàm nào dùng `let` hoặc `Map.set()` đều trái DOP.” | Biến đổi cục bộ có quyền sở hữu rõ có thể là lựa chọn hiệu quả; cần giữ hợp đồng tại ranh giới. |
| “SoA/TypedArray tự bất biến.” | Vùng nhớ số vẫn có thể bị ghi; cần snapshot, ownership, buffer khác hoặc cơ chế đồng bộ. |
| “Hai phiên bản cùng chia sẻ dữ liệu chắc chắn tiết kiệm RAM.” | Chỉ khi những phần chia sẻ thật sự không thay đổi; các snapshot lâu sống vẫn giữ nhiều nhánh cũ. |
| “Ít GC hơn chắc chắn nhanh hơn.” | CPU, allocation, truy cập cache, serialization và I/O cũng quyết định thời gian đầu cuối. |
| “Một lần cập nhật không đổi giá trị vẫn phải tạo object mới.” | Có thể trả lại giá trị cũ nếu hợp đồng cho phép no-op; phải cân nhắc version và sự kiện. |

## 17. Checklist chọn chiến lược quản lý bộ nhớ

Trước khi tối ưu một phép biến đổi dữ liệu, hãy trả lời:

1. **Ai sở hữu dữ liệu?** Có bên nào khác giữ tham chiếu và có quyền sửa không?
2. **Có cần giữ phiên bản cũ?** Undo, audit, nhiều reader, retry hoặc lịch sử có cần snapshot?
3. **Thay đổi có phạm vi nào?** Một trường, một nhánh, một chunk hay toàn bộ tập dữ liệu?
4. **Dữ liệu lớn tới đâu?** Bao nhiêu entry, string, object, cột số và chỉ mục?
5. **Cập nhật thường xuyên thế nào?** Vài lần mỗi phút hay hàng triệu phép biến đổi mỗi giây?
6. **Cấu trúc nào phải chia sẻ?** Chia sẻ qua mutable alias có phá bất biến không?
7. **Có thể gom batch hoặc dùng bộ đệm cục bộ?** Khi nào bắt buộc công bố giá trị mới?
8. **Có ràng buộc đồng thời?** Reader và writer cần snapshot, khóa, CAS hoặc double buffering?
9. **GC và bộ nhớ đỉnh ra sao?** Thời gian giữ phiên bản cũ, allocation rate và queue backlog có bị bỏ quên không?
10. **Đã đo đúng mục tiêu chưa?** Kiểm thử tính đúng, bộ nhớ, GC, p95/p99 và toàn pipeline trên dữ liệu đại diện.

## 18. Bài tập vận dụng

Một nền tảng học tập lưu **200.000 học viên**, mỗi học viên có trung bình **50 bản ghi bài học**. Dịch vụ nhận hàng nghìn cập nhật tiến độ mỗi giây và có nhiều API đọc danh sách bài theo học viên. Đội phát triển định sử dụng `structuredClone(allState)` trước mọi cập nhật “để bảo đảm bất biến”.

1. Hãy chỉ ra những chi phí có thể xuất hiện khi deep clone toàn bộ trạng thái sau mỗi yêu cầu. Vì sao Big-O và bộ nhớ đỉnh cần được xem xét trước khi áp dụng?
2. Với ví dụ `applyStudy()`, giả sử có L học viên và K bài của học viên đang cập nhật, việc sao chép hai Map có chi phí xấp xỉ bao nhiêu? Vì sao không thể gọi đây là cập nhật O(1)?
3. Hãy thiết kế một phương án **phân vùng theo học viên** hoặc persistent map để tránh sao chép entry của 200.000 học viên chỉ nhằm sửa một bài.
4. Nếu một command thêm `0` giây và không đổi `completed`, có thể trả chính snapshot cũ không? Điều gì thay đổi nếu mỗi command vẫn bắt buộc tăng version hoặc phát sự kiện?
5. Nếu hệ thống chuyển tọa độ của một triệu entity sang `Float32Array`, hãy tính payload của ba cột `x`, `vx` và `active` như ví dụ. Sao chép chỉ cột `x` khác gì sao chép cả ba cột?
6. Một reader giữ snapshot S10 trong khi writer đã công bố S20. Ai chịu trách nhiệm bảo đảm S10 còn sống? Vì sao GC không thể thu hồi một object vẫn được tham chiếu?
7. Viết một benchmark so sánh deep copy, path copy, persistent collection và batch cập nhật cục bộ. Cần đo allocation rate, bộ nhớ đỉnh, p95 và thời gian GC như thế nào để tránh kết luận sai?

**Ghi nhớ:** **Đối tượng bất biến bảo vệ tính ổn định của dữ liệu**, nhưng bản sao và phiên bản cũ có chi phí cấp phát, lưu trữ và thu gom rác. Không phải mọi thay đổi đều cần deep copy; có thể dùng sao chép nông có kỷ luật, structural sharing, COW, batch, buffer theo pha hoặc biến đổi cục bộ có quyền sở hữu rõ. Trong DOP, hãy chọn ranh giới bất biến theo hợp đồng, giữ đúng ngữ nghĩa và dùng phép đo GC, bộ nhớ cùng độ trễ thực tế để cân bằng thiết kế dễ hiểu với hiệu năng.
