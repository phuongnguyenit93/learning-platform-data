# Giảm biến đổi lặp bằng cấu trúc dữ liệu và memoization phù hợp

Một màn hình Angular có thể hiển thị đúng nhưng vẫn tốn nhiều công việc không cần thiết: mỗi lần template được kiểm tra lại lọc cả danh sách, mỗi dòng lại gọi `find()` trên cùng một mảng, hoặc nhiều component tự tạo các phép biến đổi giống nhau. Trái lại, một thiết kế “tối ưu” bằng cách giữ quá nhiều cache, `Map` và Signal dẫn xuất cũng có thể làm dữ liệu lỗi thời, khó đồng bộ và khó kiểm thử.

Bài thuộc chương **Giá trị dẫn xuất** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung vào tổ chức trạng thái và luồng sự kiện với **Angular Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Mục tiêu bài này là lựa chọn **cấu trúc dữ liệu và cơ chế memoization vừa đủ** để giảm biến đổi lặp, trong khi vẫn duy trì một nguồn sự thật, trạng thái nhất quán và đồ thị phụ thuộc dễ hiểu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phát hiện các phép `filter`, `map`, `sort`, `find` và tổng hợp bị lặp trong template hoặc nhiều consumer.
2. Giải thích `computed` là **Signal dẫn xuất có ghi nhớ** (*lazy, memoized*), không phải cache tùy ý cho mọi tập tham số.
3. Chọn mảng, `Map`, `Record`, chỉ mục theo ID hoặc các nhóm được lập chỉ mục theo đặc điểm truy cập thực tế.
4. Thiết kế chuỗi `computed` chia nhỏ hợp lý, hạn chế tính lại và giữ trạng thái gốc bất biến.
5. Phân biệt `computed` với `linkedSignal` khi một giá trị vừa phụ thuộc dữ liệu khác vừa được người dùng thay đổi.
6. Nhận biết các bẫy: memoization không kiểm soát side effect, mutation tại chỗ, so sánh bằng tham chiếu, cache không có invalidation và tối ưu sớm.
7. Kiểm thử số lần đánh giá, kết quả cập nhật, quy tắc giữ lựa chọn và vòng đời Angular bằng ví dụ có thể tái sử dụng.

## 1. Điểm khởi đầu: một màn hình lọc dữ liệu quá nhiều lần

Giả sử một trang học tập có danh sách `courses` gồm 2.000 khóa học, mỗi khóa có `teacherId`. Giao diện cần:

- Chỉ hiện những khóa đang hoạt động và khớp từ khóa.
- Hiển thị tên giảng viên dựa trên `teacherId`.
- Đếm tổng khóa đã hoàn thành.
- Sắp xếp theo tiêu đề hoặc thứ tự cấu hình.
- Cho phép người dùng chọn khóa học, tự chọn lại nếu khóa đó không còn hợp lệ.

Một phiên bản đơn giản nhưng dễ tốn tài nguyên:

~~~typescript
// Giả sử các thuộc tính này đã được khởi tạo trong component.
get visibleCourses(): readonly Course[] {
  return this.courses.filter(course =>
    !course.archived &&
    course.title.toLowerCase().includes(this.keyword.toLowerCase())
  ).sort((a, b) => a.title.localeCompare(b.title));
}

teacherName(teacherId: number): string {
  return this.teachers.find(t => t.id === teacherId)?.name ?? 'Chưa rõ';
}
~~~

Và template:

~~~html
<p>Có {{ visibleCourses.length }} khóa học</p>
@for (course of visibleCourses; track course.id) {
  <p>{{ course.title }} — {{ teacherName(course.teacherId) }}</p>
}
~~~

**Các vấn đề có thể phát sinh:**

1. Getter `visibleCourses` tạo kết quả mới mỗi lần được gọi; template có thể đánh giá biểu thức nhiều lần trong các lượt kiểm tra view.
2. `find` tuyến tính trong `teachers` được gọi cho từng khóa học. Nếu có `N` khóa và `M` giảng viên, phần tra cứu là khoảng **O(N × M)** cho một lượt render.
3. `sort` có thể đắt với tập dữ liệu lớn; trong đoạn này `filter` trả mảng mới rồi mới `sort` nên **không** sửa mảng `this.courses`, nhưng vẫn sắp xếp lại lặp đi lặp lại.
4. Nếu các phép dẫn xuất được sao chép vào nhiều component, mỗi nơi có thể tự lặp công việc dù phụ thuộc thực tế chưa thay đổi.
5. Nếu cải thiện bằng cách tự lưu một biến `cachedVisibleCourses` nhưng quên cập nhật khi query hoặc danh sách đổi, UI có thể hiển thị **dữ liệu stale**.

Đây là **khả năng gây tốn công**, không phải kết luận rằng mọi getter đều chậm. Đo đạc thực tế vẫn cần thiết; số lần chạy và độ phức tạp phụ thuộc kích thước dữ liệu, số lần view được kiểm tra và thao tác người dùng.

~~~mermaid
flowchart LR
    A["courses[]"] --> F["filter + sort mỗi lần đọc"]
    Q["keyword"] --> F
    F --> LOOP["@for từng khóa học"]
    LOOP --> FIND["teachers.find(...) mỗi dòng"]
    T["teachers[]"] --> FIND
    FIND --> UI["Tên giảng viên trên UI"]
    F --> UI
~~~

## 2. Trước khi cache: xác định nguồn sự thật và cách đọc

Một thiết kế bền vững bắt đầu từ việc **phân loại state**.

| Dữ liệu | Vai trò | Nên lưu ở đâu? |
| --- | --- | --- |
| Danh sách khóa học từ API | **State nguồn** | Signal, facade hoặc NgRx Store |
| Danh sách giảng viên | **State nguồn** | Signal, facade hoặc Store |
| Từ khóa, chế độ sắp xếp, bộ lọc | **Ý định của người dùng** | Writable Signal/FormControl/Store |
| Danh sách khóa học đang hiển thị | **Giá trị dẫn xuất** | `computed` hoặc selector |
| Chỉ mục giảng viên theo ID | **Cấu trúc tra cứu dẫn xuất** | `computed` hoặc selector có memoization |
| Tổng số khóa hoàn thành | **Giá trị dẫn xuất** | `computed` hoặc selector |
| Khóa hiện được chọn | **Giá trị có thể chỉnh sửa, ràng buộc bởi nguồn** | Thường `linkedSignal`, hoặc state và logic reconcile có chủ đích |
| Đang tải, lỗi mạng, request ID | **Trạng thái quá trình bất đồng bộ** | Service/Store có vòng đời và chính sách cập nhật |

**Nguyên tắc:** đừng lưu hai bản writable của cùng một sự thật nếu bản thứ hai hoàn toàn tính được từ bản đầu. Nếu `completedCount` luôn là số khóa hoàn thành của `courses` thì để `computed` tính từ `courses`; không phải viết một `effect` chỉ để sao chép số đếm sang một writable Signal khác.

~~~mermaid
flowchart TD
    API["API / NgRx Store"] --> SOURCE["courses, teachers"]
    USER["Tương tác người dùng"] --> INTENT["keyword, sort, filter"]
    SOURCE --> COMPUTED["computed: chỉ mục, danh sách, thống kê"]
    INTENT --> COMPUTED
    COMPUTED --> VIEW["Template / UI"]
    COMPUTED --> LINKED["linkedSignal: lựa chọn hợp lệ"]
    USER --> LINKED
    LINKED --> VIEW
~~~

## 3. computed: memoization theo dependency chứ không theo lần gọi hàm

`computed` của Angular tạo một Signal **chỉ đọc**, suy ra giá trị từ các Signal được đọc trong callback. Hai đặc tính quan trọng:

- **Lazy:** callback không nhất thiết chạy ngay khi tạo `computed`; nó chạy khi giá trị được cần đến.
- **Memoized:** khi tập dependency không thay đổi theo cách đòi tính lại, nhiều lần đọc cùng `computed()` có thể sử dụng kết quả được ghi nhớ.

~~~typescript
import { computed, signal } from '@angular/core';

const prices = signal<readonly number[]>([10, 20, 30]);
let evaluations = 0;

const total = computed(() => {
  evaluations++;
  return prices().reduce((sum, value) => sum + value, 0);
});

console.log(evaluations); // 0
console.log(total());      // 60, evaluations = 1
console.log(total());      // 60, evaluations vẫn là 1

prices.set([10, 20, 40]);
console.log(evaluations); // Vẫn là 1 trước lần đọc cần thiết.
console.log(total());      // 70, evaluations = 2
~~~

Khác với một **getter thông thường** chạy code mỗi lần truy cập, một `computed` giữ kết quả dẫn xuất gắn với đồ thị phụ thuộc. Nhưng memoization này **không phải cache theo từng tham số bất kỳ**: một `computed` chỉ giữ giá trị của chính instance đó dựa trên những Signal nó đọc.

### Memoized không có nghĩa “không bao giờ chạy lại”

Khi dependency đổi, `computed` có thể phải đánh giá lại. Nếu callback tạo một mảng mới, object mới hoặc `Map` mới, tham chiếu đầu ra cũng có thể đổi và ảnh hưởng các consumer phía sau.

| Tình huống | Callback có cần đánh giá lại? |
| --- | --- |
| Đọc `total()` lần thứ hai khi input không đổi | Thường không, dùng giá trị đã nhớ |
| Một Signal thực sự được theo dõi thay đổi | Có thể cần đánh giá lại khi kết quả được đọc |
| Một Signal **không** được đọc do nhánh điều kiện | Không phải dependency của nhánh hiện hành |
| Thay object **bên trong mảng tại chỗ** mà không gọi API Signal | Không có thông báo thay đổi hợp lệ |
| Tạo instance `computed(...)` mới mỗi lần gọi helper | Instance mới không tận dụng cache của instance trước |

Đừng gọi `computed(() => ...)` liên tục trong một method phục vụ render. Hãy **khai báo một instance ổn định**, rồi cho template hoặc consumer đọc nó.

## 4. Đổi cấu trúc dữ liệu: từ find lặp sang index theo ID

Giả sử mỗi khóa học tham chiếu giảng viên bằng ID.

~~~typescript
interface Teacher {
  readonly id: number;
  readonly name: string;
}

interface Course {
  readonly id: number;
  readonly title: string;
  readonly teacherId: number;
  readonly archived: boolean;
  readonly completed: boolean;
  readonly rank: number;
}
~~~

Nếu cần tra cứu giảng viên của `N` khóa học và mỗi lần `find` trên `M` giảng viên thì công việc gần **O(N × M)**. Tạo một `Map` một lần là **O(M)** trung bình, sau đó mỗi lượt `get` kỳ vọng gần **O(1)**, đưa tổng chi phí gần **O(M + N)** trong trường hợp tra cứu hash thông thường.

~~~typescript
import { computed, signal } from '@angular/core';

const teachers = signal<readonly Teacher[]>([
  { id: 1, name: 'An' },
  { id: 2, name: 'Bình' }
]);

const teacherById = computed(() => {
  return new Map(teachers().map(t => [t.id, t] as const));
});

console.log(teacherById().get(2)?.name); // Bình
~~~

`teacherById` là **giá trị dẫn xuất** từ `teachers`, không phải nơi writable để sửa hồ sơ giảng viên. Khi `teachers.set(newList)` tạo danh sách khác, lần đọc tiếp theo có thể xây lại `Map`.

### Khi nào nên dùng Map?

| Cấu trúc | Thế mạnh | Đánh đổi |
| --- | --- | --- |
| `readonly Item[]` | Duyệt tuần tự, giữ thứ tự và render danh sách dễ dàng | Tra cứu ID bằng `find` tuyến tính |
| `Map<number, Item>` | `get(id)` nhanh trung bình, key không buộc là chuỗi | Tốn bộ nhớ cho chỉ mục, cần tạo lại khi nguồn đổi |
| `Record<string, Item>` | Lookup theo string key đơn giản, dễ chuẩn hóa và serialize | Cần xử lý khóa, dữ liệu không có mặt và quy tắc bất biến |
| Mảng đã sort + binary search | Có lợi nếu cần truy vấn theo thứ tự trên dữ liệu ít thay đổi | Phải giữ điều kiện luôn được sort; cập nhật có chi phí |

**Không phải lúc nào cũng nên dựng index.** Với 5 giảng viên và 3 khóa học, `find` có thể đơn giản và đủ nhanh. Việc tạo `Map` còn mang overhead bộ nhớ, thời gian dựng và tính nhất quán. Chọn cấu trúc theo **tần suất truy cập** và kích thước dữ liệu đã đo, không theo sở thích cú pháp.

### Chỉ mục phải phản ánh state mới

Một sai lầm:

~~~typescript
const teacherSnapshot = new Map(
  teachers().map(t => [t.id, t] as const)
);
// Chỉ đọc teachers() một lần: Map không tự tái tạo khi teachers đổi.
~~~

Đây chỉ là một **snapshot**. Nếu muốn index tự được tái tạo theo nguồn, đặt phép tạo Map **bên trong `computed`**. Cũng không mutate `teacherById()`:

~~~typescript
// Không đúng mô hình state:
teacherById().set(3, { id: 3, name: 'Chi' });
// Việc mutate Map trả về không kích hoạt dependency tracking.

// Đúng: cập nhật nguồn và để computed tạo index mới.
teachers.update(items => [
  ...items,
  { id: 3, name: 'Chi' }
]);
~~~

`ReadonlyMap` có thể giúp hạn chế mutation tại mức kiểu TypeScript:

~~~typescript
const safeTeacherById = computed<ReadonlyMap<number, Teacher>>(
  () => new Map(teachers().map(t => [t.id, t] as const))
);
~~~

Nhưng `ReadonlyMap` **không deep-freeze** dữ liệu ở runtime. Cần tiếp tục coi cả entry lẫn value là dữ liệu bất biến.

## 5. Chia chuỗi computed theo nguyên nhân thay đổi

Một phép dẫn xuất thường gồm nhiều bước: chuẩn hóa query → lọc → sort → nối metadata → tính tổng. Nếu gom tất cả vào một `computed`, mỗi thay đổi phù hợp có thể làm lặp toàn bộ chuỗi, kể cả bước không liên quan.

Thiết kế tốt hơn là phân tách **theo dependency thực tế**, không phải cứ mỗi dòng lại tạo một computed.

~~~typescript
import { computed, signal } from '@angular/core';

const courses = signal<readonly Course[]>([]);
const keyword = signal('');
const includeArchived = signal(false);
const sortBy = signal<'title' | 'rank'>('rank');
const titleCollator = new Intl.Collator('vi', {
  sensitivity: 'base',
  numeric: true
});

const normalizedKeyword = computed(
  () => keyword().trim().toLocaleLowerCase('vi')
);

const matchingCourses = computed(() => {
  const query = normalizedKeyword();
  const allowArchived = includeArchived();

  return courses().filter(course =>
    (allowArchived || !course.archived) &&
    course.title.toLocaleLowerCase('vi').includes(query)
  );
});

const sortedCourses = computed(() => {
  const mode = sortBy();
  return [...matchingCourses()].sort((a, b) =>
    mode === 'title'
      ? titleCollator.compare(a.title, b.title)
      : a.rank - b.rank
  );
});

const completedCount = computed(
  () => courses().filter(course => course.completed).length
);
~~~

Đọc đồ thị:

~~~mermaid
flowchart LR
    Q[("keyword")] --> N["normalizedKeyword"]
    N --> F["matchingCourses"]
    A[("includeArchived")] --> F
    C[("courses")] --> F
    F --> S["sortedCourses"]
    M[("sortBy")] --> S
    C --> COUNT["completedCount"]
    S --> VIEW["Danh sách trên UI"]
    COUNT --> VIEW
~~~

Với cách phân tách này:

- Đổi `sortBy` chỉ cần tính lại phép sort khi kết quả cần được đọc; **không cần chạy lại filter** nếu dependency của filter không đổi.
- Đổi `keyword` cần tính lại `normalizedKeyword` và có thể cả filter/sort.
- Đổi `courses` có thể tác động cả bộ lọc, sort và số đếm.
- Đổi `includeArchived` không liên quan đến thống kê toàn bộ `completedCount`.

**Lưu ý về equality:** `normalizedKeyword` có thể đánh giá lại sau khi raw query đổi nhưng trả **cùng chuỗi đã chuẩn hóa**. Với semantics equality phù hợp, consumer phụ thuộc vào giá trị chuẩn hóa có thể tránh công việc thừa; việc propagation/tính lại cụ thể phụ thuộc đồ thị và equality, không nên giả định mọi nhánh sẽ luôn bỏ qua hay luôn tính lại.

### Không sort trực tiếp mảng nguồn

~~~typescript
// SAI: ép kiểu để lách readonly, rồi .sort mutate mảng của Signal.
const unsafeSorted = computed(() =>
  (courses() as Course[]).sort(
    (a, b) => a.title.localeCompare(b.title)
  )
);

// Nên: tạo mảng mới trước khi sắp xếp.
const safeSorted = computed(() =>
  [...courses()].sort((a, b) =>
    a.title.localeCompare(b.title)
  )
);
~~~

Với kiểu `readonly Course[]`, TypeScript cũng giúp ngăn gọi `sort` trực tiếp trên giá trị readonly. Trong code thực tế, cần xác định **sắp xếp để hiển thị** hay **thứ tự nghiệp vụ**; nếu sort được chọn là state của người dùng, nên giữ `sortBy` ở writable Signal.

## 6. Tái sử dụng dẫn xuất: một consumer hay nhiều consumer?

Nếu component khai báo:

~~~typescript
// Khai báo một lần trên class có this.courses là Signal.
readonly visibleCourses = computed(() =>
  this.courses().filter(course => !course.archived)
);
~~~

thì chỉ những nơi **đọc cùng instance** `visibleCourses()` mới dùng chung cache của computed đó. Hai component độc lập tự tạo hai instance `computed` cho cùng danh sách không tự hợp nhất memoization giữa chúng.

**Nơi đặt derived state phụ thuộc phạm vi chia sẻ:**

- **Component:** phép dẫn xuất chỉ phục vụ một view, có vòng đời ngắn; dễ hiểu và ít ràng buộc.
- **Feature facade/service:** nhiều component cùng đọc cùng kiểu dẫn xuất, muốn dùng chung một instance; phải xác định scope của service.
- **NgRx selector:** nhiều nơi cần lấy cùng lát cắt từ Store; selector memoized là giải pháp phù hợp với kiến trúc NgRx.

Đừng chuyển mọi phép tính nhỏ vào root service chỉ để “cache một lần”. Một root service giữ toàn bộ derived state lâu hơn route cần thiết có thể làm tăng bộ nhớ và ràng buộc những màn hình không liên quan.

## 7. computed khác linkedSignal: dẫn xuất thuần và dẫn xuất có thể sửa

`computed` trả **Signal chỉ đọc**. Nếu muốn người dùng chọn một khóa học trong danh sách, nhưng lựa chọn đó phải tự **được kiểm tra lại khi danh sách hợp lệ đổi**, không thể giải quyết chỉ bằng một `computed` bất biến.

Ví dụ nghiệp vụ:

1. Ban đầu danh sách có các khóa ID `1, 2, 3`; mặc định chọn ID `1`.
2. Người dùng chủ động chọn ID `2`.
3. Server cập nhật danh sách thành `2, 3, 4`; lựa chọn `2` **vẫn hợp lệ**, nên cần giữ.
4. Danh sách đổi thành `3, 4`; ID `2` biến mất, nên phải chọn ID `3` hoặc `null` tùy chính sách.

Đây là tình huống `linkedSignal` phù hợp: nó là một **writable Signal được liên kết với nguồn**, có thể được `set/update` bởi người dùng, nhưng tính lại giá trị theo `source` khi nguồn thay đổi.

### So sánh các lựa chọn

| Cơ chế | Có thể gọi `set`? | Thay đổi khi dependency đổi? | Dùng khi |
| --- | --- | --- | --- |
| `signal(initial)` | Có | Không tự reconcile với nguồn khác | State độc lập, người dùng sở hữu |
| `computed(() => expression)` | Không | Có, dựa vào Signal được đọc | Tổng, bộ lọc, index, label dẫn xuất thuần |
| `linkedSignal(() => expression)` | Có | Có, có thể reset theo nguồn liên kết | Giá trị mặc định dẫn xuất và có thể sửa |
| `linkedSignal({source, computation})` | Có | Có, có thể dùng `previous` để bảo toàn giá trị hợp lệ | Lựa chọn cần giữ khi source đổi |
| `effect` ghi sang writable Signal | Có trên state đích | Có nhưng có lịch side effect và logic sao chép | Chỉ khi thực sự cần đồng bộ hệ thống ngoài; tránh nếu computed/linkedSignal đủ |

### Ví dụ linkedSignal dạng ngắn

~~~typescript
import { linkedSignal, signal } from '@angular/core';

const options = signal<readonly string[]>(['Cơ bản', 'Nâng cao']);

const selected = linkedSignal(() => options()[0] ?? null);

console.log(selected()); // Cơ bản
selected.set('Nâng cao');
console.log(selected()); // Nâng cao: người dùng được sửa.

options.set(['Chuyên sâu', 'Tổng quan']);
console.log(selected()); // Chuyên sâu: nguồn đổi, linkedSignal tính lại.
~~~

Trong dạng ngắn này, khi `options` đổi, lựa chọn có thể được **reset theo biểu thức**. Nó khác với `signal(options()[0])`: biến sau chỉ lấy một snapshot ban đầu và không tự bám theo options.

### Dạng source/computation để giữ lựa chọn cũ nếu còn hợp lệ

~~~typescript
import { linkedSignal, signal } from '@angular/core';

interface Option {
  readonly id: number;
  readonly label: string;
}

const options = signal<readonly Option[]>([
  { id: 1, label: 'A' },
  { id: 2, label: 'B' }
]);

const selectedId = linkedSignal<readonly Option[], number | null>({
  source: () => options(),
  computation: (items, previous) => {
    const previousId = previous?.value ?? null;
    const stillValid =
      previousId !== null &&
      items.some(item => item.id === previousId);

    return stillValid ? previousId : (items[0]?.id ?? null);
  }
});

console.log(selectedId()); // 1
selectedId.set(2);
options.set([
  { id: 2, label: 'B mới' },
  { id: 3, label: 'C' }
]);
console.log(selectedId()); // 2: lựa chọn của người dùng vẫn hợp lệ.

options.set([{ id: 3, label: 'C' }]);
console.log(selectedId()); // 3: ID 2 đã biến mất.
~~~

Trong callback `computation`, `previous?.value` là **giá trị linkedSignal trước lần tính lại**, bao gồm lựa chọn mà người dùng đã `set` trước đó. Điều kiện kiểm tra ID đang tồn tại quyết định có được giữ không. `previous` có thể chưa có ở lần đánh giá đầu tiên, do vậy phải xử lý trường hợp `undefined`.

**Đừng chọn lại item bằng vị trí nếu nghiệp vụ cần giữ identity.** Với danh sách sắp xếp lại, chỉ số `index = 1` có thể trỏ sang item khác dù item cũ vẫn còn; ID ổn định thích hợp hơn cho quy tắc bảo toàn lựa chọn.

## 8. Thiết kế component Angular đầy đủ: lọc, index, đếm và lựa chọn

Ví dụ này đặt các phép biến đổi có thể tái sử dụng vào một component **standalone** dùng Angular Signals. Danh sách minh họa được cấp sẵn để tập trung vào dẫn xuất; với dữ liệu từ HTTP, nên dùng facade/Store kết nối luồng bất đồng bộ riêng.

~~~typescript
import {
  ChangeDetectionStrategy, Component, computed,
  linkedSignal, signal
} from '@angular/core';

interface Course {
  readonly id: number;
  readonly title: string;
  readonly teacherId: number;
  readonly archived: boolean;
  readonly completed: boolean;
  readonly rank: number;
}

interface Teacher {
  readonly id: number;
  readonly name: string;
}

@Component({
  selector: 'app-course-catalog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="keyword">Tìm khóa học</label>
    <input id="keyword" [value]="keyword()"
           (input)="onKeywordChange($event)" />

    <label for="sort">Sắp xếp</label>
    <select id="sort" [value]="sortBy()" (change)="onSortChange($event)">
      <option value="rank">Thứ tự</option>
      <option value="title">Tên khóa học</option>
    </select>

    <label>
      <input type="checkbox"
             [checked]="includeArchived()"
             (change)="onArchiveToggle($event)" />
      Hiện khóa lưu trữ
    </label>

    <p>Đã hoàn thành: {{ completedCount() }}</p>
    <p>Đang hiển thị: {{ visibleCourses().length }}</p>

    <ul>
      @for (course of visibleCourses(); track course.id) {
        <li>
          <button type="button"
                  [disabled]="selectedId() === course.id"
                  (click)="select(course.id)">
            {{ course.title }}
            — {{ teacherName(course.teacherId) }}
            — {{ selectedId() === course.id ? 'Đang chọn' : 'Chọn' }}
          </button>
        </li>
      } @empty {
        <li>Không có khóa học phù hợp.</li>
      }
    </ul>

    @if (selectedCourse(); as current) {
      <p role="status">Đang chọn: {{ current.title }}</p>
    } @else {
      <p>Chưa chọn khóa học.</p>
    }
  `
})
export class CourseCatalogComponent {
  private readonly writableCourses = signal<readonly Course[]>([
    { id: 1, title: 'Angular Signals', teacherId: 1,
      archived: false, completed: true, rank: 2 },
    { id: 2, title: 'RxJS nâng cao', teacherId: 2,
      archived: false, completed: false, rank: 1 },
    { id: 3, title: 'NgRx thực hành', teacherId: 1,
      archived: true, completed: false, rank: 3 }
  ]);

  private readonly writableTeachers = signal<readonly Teacher[]>([
    { id: 1, name: 'An' },
    { id: 2, name: 'Bình' }
  ]);

  readonly courses = this.writableCourses.asReadonly();
  readonly teachers = this.writableTeachers.asReadonly();
  readonly keyword = signal('');
  readonly includeArchived = signal(false);
  readonly sortBy = signal<'rank' | 'title'>('rank');

  private readonly collator = new Intl.Collator('vi', {
    sensitivity: 'base',
    numeric: true
  });

  readonly teacherById = computed<ReadonlyMap<number, Teacher>>(
    () => new Map(this.teachers().map(t => [t.id, t] as const))
  );

  readonly normalizedKeyword = computed(
    () => this.keyword().trim().toLocaleLowerCase('vi')
  );

  readonly matchingCourses = computed(() => {
    const query = this.normalizedKeyword();
    const includeArchived = this.includeArchived();
    return this.courses().filter(course =>
      (includeArchived || !course.archived) &&
      course.title.toLocaleLowerCase('vi').includes(query)
    );
  });

  readonly visibleCourses = computed(() => {
    const mode = this.sortBy();
    return [...this.matchingCourses()].sort((a, b) =>
      mode === 'title'
        ? this.collator.compare(a.title, b.title)
        : a.rank - b.rank
    );
  });

  readonly completedCount = computed(() =>
    this.courses().filter(course => course.completed).length
  );

  private readonly selectedIdWritable =
    linkedSignal<readonly Course[], number | null>({
      source: () => this.visibleCourses(),
      computation: (options, previous) => {
        const id = previous?.value ?? null;
        if (id !== null && options.some(course => course.id === id)) {
          return id;
        }
        return options[0]?.id ?? null;
      }
    });

  readonly selectedId = this.selectedIdWritable.asReadonly();
  readonly selectedCourse = computed(() => {
    const id = this.selectedId();
    if (id === null) return null;
    return this.courses().find(course => course.id === id) ?? null;
  });

  teacherName(id: number): string {
    return this.teacherById().get(id)?.name ?? 'Chưa rõ';
  }

  select(id: number): void {
    // Bảo đảm setter không nhận một ID ngoài danh sách hiện hành.
    if (!this.visibleCourses().some(course => course.id === id)) {
      return;
    }
    this.selectedIdWritable.set(id);
  }

  onKeywordChange(event: Event): void {
    this.keyword.set((event.target as HTMLInputElement).value);
  }

  onArchiveToggle(event: Event): void {
    this.includeArchived.set(
      (event.target as HTMLInputElement).checked
    );
  }

  onSortChange(event: Event): void {
    const raw = (event.target as HTMLSelectElement).value;
    this.sortBy.set(raw === 'title' ? 'title' : 'rank');
  }

  markCompleted(id: number): void {
    this.writableCourses.update(items =>
      items.map(item =>
        item.id === id ? { ...item, completed: true } : item
      )
    );
  }

  replaceCourses(items: readonly Course[]): void {
    // Ví dụ đưa dữ liệu mới từ facade/Store vào nguồn Signal.
    this.writableCourses.set([...items]);
  }
}
~~~

**Cần lưu ý:** ví dụ template gọi `teacherName(id)` để lấy tên giảng viên nhưng hàm này chỉ thực hiện `Map.get` rẻ, không xây lại `Map` trong mỗi dòng. Nếu muốn hạn chế cả lời gọi helper trong template, có thể tạo một view-model `computed` gộp `Course` với `teacherName`, nhất là khi nhiều template cùng cần thông tin đó.

### Điều gì xảy ra khi người dùng tương tác?

| Tác động | Dẫn xuất chịu ảnh hưởng | Dẫn xuất không nhất thiết chịu ảnh hưởng |
| --- | --- | --- |
| Gõ từ khóa | Chuẩn hóa từ khóa → lọc → sort → kiểm tra selection | Index giảng viên, thống kê hoàn thành |
| Đổi chế độ sort | Sắp xếp → kiểm tra selection | Lọc, chuẩn hóa query, index giảng viên |
| Bật hiện khóa lưu trữ | Lọc → sort → selection | Index giảng viên |
| Cập nhật danh sách khóa | Lọc, sort, thống kê, selection nếu nguồn đổi | Index giảng viên nếu `teachers` không đổi |
| Cập nhật tên giảng viên | `teacherById`; template đọc tên mới | Lọc và sort khóa học không phụ thuộc `teachers` |
| Người dùng chọn ID | `selectedId` và `selectedCourse` | Không cần lọc/sort lại chỉ vì selection đổi |

**Tập dependency là động.** Nếu phép tính có `if` hoặc toán tử ngắn mạch, nó chỉ theo dõi các Signal đã thực sự đọc trong lần đánh giá. Thiết kế tách các computed giúp đồ thị dễ đọc, nhưng không bảo đảm mỗi đường cập nhật sẽ có chi phí bằng không.

### Vì sao dùng find ở selectedCourse vẫn hợp lý?

`selectedCourse` chỉ tra cứu **một phần tử** mỗi khi ID được chọn hoặc danh sách nguồn đổi. Nếu danh sách rất lớn hoặc selection thay đổi liên tục, có thể tạo một `courseById` index tương tự `teacherById`:

~~~typescript
readonly courseById = computed<ReadonlyMap<number, Course>>(
  () => new Map(this.courses().map(course => [course.id, course] as const))
);

readonly selectedCourse = computed(() => {
  const id = this.selectedId();
  return id === null ? null : this.courseById().get(id) ?? null;
});
~~~

**Lưu ý:** hai thuộc tính trên là **biến thể thay thế** cho khai báo `selectedCourse` trước đó; không thêm nguyên khối vào cùng class nếu gây trùng tên. Việc xây index O(N) chỉ để thay một `find` O(N) hiếm khi có lợi nếu mỗi cập nhật danh sách chỉ có một lookup. Index đáng giá hơn khi có **nhiều lượt tra cứu cùng một dữ liệu nguồn**.

## 9. Khi linkedSignal giữ lựa chọn quá lâu hoặc reset quá sớm

Liên kết selection với `visibleCourses()` có một hệ quả nghiệp vụ:

> Khi từ khóa đổi làm khóa đang chọn biến khỏi danh sách **đang hiển thị**, selection sẽ chuyển sang mục còn hiển thị hoặc `null`.

Điều này phù hợp nếu yêu cầu là **“chỉ được chọn khóa đang có trên màn hình”**. Nhưng có những giao diện cho phép lựa chọn vẫn còn dù người dùng đang lọc danh sách:

- Người dùng chọn một khóa, sau đó tìm kiếm khóa khác để so sánh.
- Khóa đã chọn chỉ cần tồn tại trong **danh mục gốc**, không nhất thiết phải xuất hiện trong kết quả tìm kiếm hiện tại.
- Đổi sort không nên làm mất lựa chọn.

Với chính sách đó, `linkedSignal` nên liên kết đến `courses()` **đầy đủ** thay vì `visibleCourses()`. Trong `computation`, chỉ reset nếu ID cũ không còn trong danh mục.

~~~typescript
const selection = linkedSignal<readonly Course[], number | null>({
  source: () => courses(),
  computation: (items, previous) => {
    const oldId = previous?.value ?? null;
    if (oldId !== null && items.some(item => item.id === oldId)) {
      return oldId;
    }
    return items[0]?.id ?? null;
  }
});
~~~

Trong snippet độc lập này, `courses` biểu thị **Signal chứa toàn bộ danh mục** đã khai báo ở phạm vi component/service. Quy tắc chọn reset theo **điều kiện dữ liệu hợp lệ của nghiệp vụ**, không theo việc UI có render item hay không. Đây là lý do không nên chỉ “thấy linkedSignal tự reset” rồi chọn source tùy ý.

### Tránh vòng lặp cập nhật qua effect

Một thiết kế dễ rối:

~~~typescript
const selectedId = signal<number | null>(null);
const options = signal<readonly Course[]>([]);

// Trong injection context:
effect(() => {
  const items = options();
  if (!items.some(item => item.id === selectedId())) {
    selectedId.set(items[0]?.id ?? null);
  }
});
~~~

Effect trên vừa đọc `selectedId` vừa ghi lại `selectedId`, và còn có thể phát sinh các lần phản ứng dư thừa. Nó phải xử lý lịch effect, trường hợp empty và thay đổi đồng thời. **`linkedSignal` diễn đạt mối quan hệ có thể chỉnh sửa với nguồn rõ ràng hơn** trong trường hợp selection hợp lệ.

Không phải mọi writable state phụ thuộc nguồn đều cần `linkedSignal`; nếu lựa chọn có quy tắc lưu server, rollback, quyền truy cập hay mutation phức tạp, facade/reducer vẫn có thể là chỗ sở hữu state phù hợp.

## 10. Equality, tham chiếu và structural sharing

Angular Signals mặc định xét thay đổi giá trị theo **`Object.is`**. Với mảng và object, hai instance khác nhau thường được xem là khác dù nội dung giống hệt.

~~~typescript
import { computed, signal } from '@angular/core';

const source = signal<readonly number[]>([1, 2]);
let evaluations = 0;

const doubled = computed(() => {
  evaluations++;
  return source().map(n => n * 2);
});

console.log(doubled()); // [2, 4], evaluations = 1
console.log(doubled()); // Dùng cache, evaluations = 1

source.set([1, 2]);      // Mảng mới dù cùng dữ liệu.
console.log(doubled()); // [2, 4], có thể tính lại.
~~~

**Không mutate tại chỗ:**

~~~typescript
// Sai: mutation không tự thông báo thay đổi.
(source() as number[]).push(3);

// Đúng: cập nhật bằng một tham chiếu mới.
source.update(current => [...current, 3]);
~~~

Với các danh sách object, **structural sharing** nghĩa là khi cập nhật một item, ta tạo mảng mới và chỉ tạo object mới cho item đã đổi; các object không đổi giữ nguyên tham chiếu:

~~~typescript
courses.update(items => items.map(item =>
  item.id === changedId
    ? { ...item, completed: true }
    : item
));
~~~

Trong ví dụ này, `courses` và `changedId` là source/giá trị đã có trong scope tương ứng. Structural sharing hữu ích cho identity và diffing của UI, nhưng **không tự động cho phép một computed đọc cả mảng chỉ chạy lại khi item nhất định thay đổi**. Nếu computed phụ thuộc vào array Signal và array bị thay, computed có thể cần tính lại. Muốn tracking chi tiết tới từng entity, cần cân nhắc mô hình state theo từng Signal/entity hoặc selector và yêu cầu hiệu năng thực tế.

### Custom equal có thể loại bỏ cả thay đổi hợp lệ

~~~typescript
const normalizedQuery = signal('rx', {
  equal: (a, b) =>
    a.trim().toLocaleLowerCase('vi') ===
    b.trim().toLocaleLowerCase('vi')
});
~~~

Với equality này, `normalizedQuery.set(' RX ')` được xem là tương đương; Signal có thể giữ nguyên giá trị cũ. Nếu input thô phải hiển thị đúng từng ký tự người dùng gõ, đây là **sai ngữ nghĩa**. Nên giữ raw query và tạo `computed` chuẩn hóa riêng, thay vì áp dụng equality cho dữ liệu có nhiều mục đích.

### So sánh đầu ra computed khi phép tính trả mảng mới

`computed` cũng cho phép chính sách equality phù hợp:

~~~typescript
const selectedIds = signal<readonly number[]>([1, 2]);

const sortedIds = computed(
  () => [...selectedIds()].sort((a, b) => a - b),
  {
    equal: (a, b) =>
      a.length === b.length &&
      a.every((id, index) => id === b[index])
  }
);
~~~

Nếu input tạo một mảng mới nhưng thứ tự ID đầu ra tương đương, equality có thể giúp **tránh thông báo thay đổi đầu ra không cần thiết**. Tuy nhiên, phép so sánh O(N) cũng có chi phí; callback computed có thể vẫn cần đánh giá trước khi xác định hai kết quả bằng nhau. Đừng cho rằng custom equality luôn làm thuật toán nhanh hơn.

**Quy tắc:** chỉ chọn equality theo ý nghĩa nghiệp vụ và đo đạc. Không dùng một hàm so sánh sâu lớn cho mọi Signal chỉ để tránh vài lượt render.

## 11. Phân biệt computed memoization với RxJS shareReplay và cache server

Ba cơ chế đều được gọi nôm na là “cache”, nhưng chúng phục vụ mục đích khác nhau.

| Cơ chế | Đơn vị được ghi nhớ/chia sẻ | Hết hiệu lực khi nào? | Không giải quyết |
| --- | --- | --- | --- |
| Angular `computed` | Giá trị dẫn xuất của **một instance** | Dependency thay đổi theo equality/tracking | Không hủy HTTP, không làm cache theo mọi tham số tùy ý |
| NgRx memoized selector | Kết quả selector theo inputs/instance selector | Inputs/args tương ứng thay đổi theo chiến lược memoization | Không tự phát HTTP hoặc làm mới dữ liệu server |
| RxJS `shareReplay` | Emission và subscription upstream của **một Observable instance** | Phụ thuộc hoàn tất, refCount và cấu hình replay | Không biết TTL, invalidation nghiệp vụ, phiên người dùng |
| HTTP cache TTL | Snapshot của một key với timestamp và chính sách | TTL/invalidation/context thay đổi | Không tự biết UI đang đọc Signal nào |

Ví dụ RxJS:

~~~typescript
import { shareReplay } from 'rxjs';

// Giả sử http đã được inject.
const request$ = http.get<readonly Course[]>('/api/courses').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
~~~

`shareReplay` giúp nhiều subscriber của cùng `request$` không gửi nhiều request trong thời gian chia sẻ, nhưng không làm biến đổi `filter/sort` ở template tự nhiên được memoize. Ngược lại, `computed` có thể ghi nhớ kết quả lọc nhưng **không tự biến hai HTTP subscription độc lập thành một request**.

### Khi dữ liệu đến từ Observable

Dùng `toSignal` để bridge một Observable state sang Signal một lần:

~~~typescript
import { computed, inject, Injectable } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { CourseFeedService } from './course-feed.service';

@Injectable()
export class CourseProjectionFacade {
  private readonly feed = inject(CourseFeedService);

  readonly courses = toSignal(this.feed.courses$, {
    initialValue: [] as readonly Course[]
  });

  readonly completedCount = computed(() =>
    this.courses().filter(course => course.completed).length
  );
}
~~~

Ví dụ giả định `CourseFeedService` cung cấp `courses$` đã được chia sẻ theo chính sách thích hợp. `toSignal` **tạo một subscription** khi facade được khởi tạo trong injection context; nó không được tạo lặp trong `computed`. Scope của facade quyết định subscription sống lâu tới đâu; khi component không cần nguồn dài hạn nữa, cần đảm bảo owner được dọn hoặc subscription được quản lý đúng.

## 12. NgRx selector: memoization trong kiến trúc Store

NgRx hỗ trợ **selector có memoization** để dẫn xuất state. Nếu state hiện đã nằm trong Store, không cần tạo một writable Signal khác rồi duy trì nó bằng effect chỉ để đếm hoặc lọc.

~~~typescript
import { createSelector } from '@ngrx/store';

interface CourseState {
  readonly courses: readonly Course[];
  readonly keyword: string;
  readonly sortBy: 'title' | 'rank';
}

interface RootState {
  readonly catalog: CourseState;
}

const selectCatalog = (state: RootState) => state.catalog;
const selectCourses = createSelector(
  selectCatalog,
  catalog => catalog.courses
);
const selectKeyword = createSelector(
  selectCatalog,
  catalog => catalog.keyword
);

export const selectVisibleCourses = createSelector(
  selectCourses,
  selectKeyword,
  (courses, keyword) => {
    const query = keyword.trim().toLocaleLowerCase('vi');
    return courses.filter(course =>
      !course.archived &&
      course.title.toLocaleLowerCase('vi').includes(query)
    );
  }
);
~~~

Selector này được đánh giá lại khi các **input selector của chính nó** thay đổi theo chính sách memoization của NgRx. Nếu reducer trả về mảng khóa học mới mỗi lần dù dữ liệu không đổi, selector có thể phải lọc lại; nếu reducer **mutate tại chỗ** và giữ nguyên tham chiếu, selector có thể trả dữ liệu cũ. Cập nhật reducer bất biến là điều kiện quan trọng cho kết quả đúng.

### Đưa selector sang Signal

Tùy phiên bản NgRx, có thể dùng `Store.selectSignal`:

~~~typescript
import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { selectVisibleCourses } from './course.selectors';

@Component({
  selector: 'app-catalog-count',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>Đang hiển thị {{ count() }} khóa học.</p>`
})
export class CatalogCountComponent {
  private readonly store = inject(Store);
  readonly visibleCourses = this.store.selectSignal(selectVisibleCourses);
  readonly count = computed(() => this.visibleCourses().length);
}
~~~

Ở đây `count` có thể là một phép dẫn xuất rất nhẹ, nên cũng có thể đơn giản hiển thị `visibleCourses().length` trong template. Không cần thêm tầng computed cho một phép đọc O(1) nếu không cải thiện sự rõ ràng hoặc tái sử dụng.

### Selector có tham số cần quản lý instance

Một lỗi phổ biến là tạo selector factory mới trong template hoặc một getter:

~~~typescript
// Ví dụ anti-pattern:
getSelector(id: number) {
  return createSelector(selectCourses,
    courses => courses.find(course => course.id === id)
  );
}
~~~

Mỗi lần gọi tạo một **selector instance khác** với cache riêng. Hãy tạo selector một lần theo key cần thiết, hoặc với nhiều lookup theo ID, cân nhắc một selector chỉ mục `Map`/dictionary:

~~~typescript
export const selectCourseById = createSelector(
  selectCourses,
  courses => new Map(courses.map(c => [c.id, c] as const))
);
~~~

Sau đó consumer tra cứu `selectCourseById` theo ID. Nếu chỉ có một vài lookup, không cần lập chỉ mục; cần đánh giá tổng chi phí tạo Map và số lần dùng lại.

## 13. Tính toán phức tạp: tối ưu phần thực sự lặp

Giả sử có `N` khóa học và `M` giảng viên:

| Phương án | Chi phí xây dựng | Chi phí cho một lượt render N khóa | Phù hợp |
| --- | --- | --- | --- |
| `teachers.find(...)` mỗi dòng | 0 | O(N × M) | Tập rất nhỏ, logic đơn giản |
| `teacherById = computed(Map)` | O(M) mỗi lần teachers đổi và index được đọc lại | O(N) kỳ vọng cho N lượt `get` | Nhiều lookup, teachers ít thay đổi |
| `visible = computed(filter)` | O(N) khi dependencies đổi và cần tính lại | Đọc cached reference, không chạy lại filter nếu nguồn chưa đổi | Bộ lọc dùng nhiều nơi/được đọc nhiều lần |
| `visible = computed(filter + sort)` | O(N log N) điển hình cho sort sau lọc | Đọc cached array | Danh sách cần sort theo input |
| Tạo view-model `computed(map)` | O(N) để gộp metadata khi phụ thuộc đổi | Template đọc field trực tiếp | Dùng nhiều thuộc tính suy ra mỗi dòng |

Đây là **ước lượng thuật toán**, không phải số mili giây được bảo đảm. Thực tế còn phụ thuộc caching CPU, kích thước dữ liệu, chi phí chuẩn hóa chuỗi, so sánh locale, Angular change detection và DOM rendering.

### Một phép biến đổi nặng có thể được tính lại quá thường xuyên

~~~typescript
const search = signal('');
const rows = signal<readonly Course[]>([]);

const visible = computed(() =>
  rows().filter(c => c.title.includes(search()))
);
~~~

Nếu người dùng nhập từng ký tự, việc lọc lại là **hợp lý** vì kết quả cần đổi. Không có memoization nào “miễn phí” loại được công việc này mà vẫn giữ kết quả đúng. Khi danh sách rất lớn, giải pháp có thể nằm ở:

- Trì hoãn/debounce trước khi cập nhật query dùng cho tìm kiếm hoặc gọi API.
- Phân trang/virtual scrolling để giảm số DOM node.
- Tìm kiếm phía server hoặc index phục vụ truy vấn phức tạp.
- Tách state và dùng các selector có tham chiếu ổn định.

**Memoization không thay thế thuật toán phù hợp.** Với các truy vấn full-text lớn, chỉ thêm `computed` có thể không giải quyết được nút thắt.

## 14. Kiểm thử computed: đếm lần tính và thay dependency

Ta có thể kiểm tra memoization thuần bằng Jasmine mà không cần chờ timer.

~~~typescript
import { computed, signal } from '@angular/core';

describe('computed memoization', () => {
  it('không lọc lại nếu dependency chưa đổi', () => {
    const courses = signal<readonly string[]>([
      'Angular', 'RxJS', 'NgRx'
    ]);
    const query = signal('ng');
    let evaluations = 0;

    const visible = computed(() => {
      evaluations++;
      return courses().filter(item =>
        item.toLowerCase().includes(query())
      );
    });

    expect(evaluations).toBe(0);
    expect(visible()).toEqual(['Angular', 'NgRx']);
    expect(evaluations).toBe(1);

    expect(visible()).toEqual(['Angular', 'NgRx']);
    expect(evaluations).toBe(1);

    query.set('rx');
    expect(visible()).toEqual(['RxJS']);
    expect(evaluations).toBe(2);
  });
});
~~~

Lưu ý chuỗi `'Angular'` sau khi chuyển thành chữ thường chứa `'ng'`; vì vậy test cố ý kiểm tra cả `'Angular'` và `'NgRx'` khi query là `ng`. Việc test nêu cụ thể expected value giúp tránh suy luận sai về phép lọc.

### Test: sort thay đổi không ép filter tính lại

~~~typescript
import { computed, signal } from '@angular/core';

it('phân tách filter và sort theo dependency', () => {
  const rows = signal<readonly number[]>([3, 1, 2]);
  const threshold = signal(1);
  const ascending = signal(true);
  let filterRuns = 0;
  let sortRuns = 0;

  const filtered = computed(() => {
    filterRuns++;
    return rows().filter(n => n >= threshold());
  });

  const sorted = computed(() => {
    sortRuns++;
    const asc = ascending();
    return [...filtered()].sort((a, b) =>
      asc ? a - b : b - a
    );
  });

  expect(sorted()).toEqual([1, 2, 3]);
  expect(filterRuns).toBe(1);
  expect(sortRuns).toBe(1);

  ascending.set(false);
  expect(sorted()).toEqual([3, 2, 1]);
  expect(filterRuns).toBe(1);
  expect(sortRuns).toBe(2);

  threshold.set(2);
  expect(sorted()).toEqual([3, 2]);
  expect(filterRuns).toBe(2);
  expect(sortRuns).toBe(3);
});
~~~

Ở đây sự đổi `ascending` không làm thay đổi `rows` hoặc `threshold`, nên cached result của `filtered` có thể được dùng lại. Ví dụ là một phép thử **đúng mục tiêu** cho việc tách đồ thị dẫn xuất.

## 15. Kiểm thử linkedSignal: mặc định, bảo toàn, reset

`linkedSignal` đặc biệt cần test cả **thay đổi từ người dùng** và **thay đổi từ source**:

~~~typescript
import { linkedSignal, signal } from '@angular/core';

describe('linkedSignal selection', () => {
  it('giữ lựa chọn hợp lệ và reset khi item biến mất', () => {
    type Option = { id: number; name: string };
    const options = signal<readonly Option[]>([
      { id: 10, name: 'A' },
      { id: 20, name: 'B' }
    ]);

    const selectedId = linkedSignal<readonly Option[], number | null>({
      source: () => options(),
      computation: (items, previous) => {
        const oldId = previous?.value ?? null;
        if (oldId !== null && items.some(i => i.id === oldId)) {
          return oldId;
        }
        return items[0]?.id ?? null;
      }
    });

    expect(selectedId()).toBe(10);

    selectedId.set(20);
    expect(selectedId()).toBe(20);

    options.set([{ id: 20, name: 'B mới' }, { id: 30, name: 'C' }]);
    expect(selectedId()).toBe(20); // Còn hợp lệ.

    options.set([{ id: 30, name: 'C' }]);
    expect(selectedId()).toBe(30); // Cần fallback.

    options.set([]);
    expect(selectedId()).toBeNull();
  });
});
~~~

**Thử thêm:** nếu source chỉ thay đổi thứ tự `[20,30]` thành `[30,20]` mà ID `20` còn hợp lệ, computation phải giữ `20`; không chọn `30` chỉ vì nó đứng đầu. Nếu component cho phép gọi `selectedId.set(999)` tùy ý, validation ở method `select` hoặc domain facade vẫn cần để ngăn state không hợp lệ.

## 16. Kiểm thử view Angular OnPush

Test toán tử thuần chứng minh phép tính. Test component kiểm tra việc binding hiển thị đúng khi Signal đổi:

~~~typescript
import { TestBed } from '@angular/core/testing';
import { CourseCatalogComponent } from './course-catalog.component';

describe('CourseCatalogComponent', () => {
  it('lọc và giữ selection hợp lệ sau dữ liệu mới', () => {
    const fixture = TestBed.createComponent(CourseCatalogComponent);
    const c = fixture.componentInstance;

    fixture.detectChanges();
    expect(c.visibleCourses().map(course => course.id)).toEqual([2, 1]);
    expect(c.selectedId()).toBe(2);

    c.select(1);
    expect(c.selectedId()).toBe(1);

    // Lọc ẩn tất cả trừ khóa RxJS.
    c.keyword.set('RxJS');
    fixture.detectChanges();
    expect(c.visibleCourses().map(course => course.id)).toEqual([2]);
    expect(c.selectedId()).toBe(2);
    expect(fixture.nativeElement.textContent).toContain('RxJS nâng cao');

    // Dữ liệu nguồn mới vẫn chứa ID 2, nên lựa chọn được giữ.
    c.replaceCourses([{
      id: 2, title: 'RxJS nâng cao 2026', teacherId: 2,
      archived: false, completed: true, rank: 1
    }]);
    fixture.detectChanges();
    expect(c.selectedId()).toBe(2);
    expect(c.completedCount()).toBe(1);

    fixture.destroy();
  });
});
~~~

Trên môi trường Angular có lịch kiểm tra view bất đồng bộ, test có thể cần `await fixture.whenStable()` tương ứng; mục đích là xác minh DOM **sau khi change detection ổn định**, không cho rằng lệnh `signal.set` tự cập nhật DOM ngay lập tức.

### Tách kiểm thử hiệu năng logic khỏi benchmark thực tế

Đếm `filterRuns` hoặc `sortRuns` giúp xác minh **đồ thị dependency có cache hoạt động theo kỳ vọng**, nhưng **không đo trực tiếp tốc độ**. Để quyết định nên lập chỉ mục giảng viên, có thể đo bằng profiler của browser/Angular DevTools trên dữ liệu kích thước thực, số lần render và số lượng subscriber tương ứng. Một bài test đúng không có nghĩa ứng dụng đã tối ưu toàn diện.

## 17. Những sai lầm thường gặp

| Giả định hoặc cách làm | Rủi ro | Giải pháp |
| --- | --- | --- |
| “`computed` tạo cache cho mọi lời gọi khác nhau.” | Hiểu nhầm cache theo key/parameter | Mỗi instance ghi nhớ giá trị theo dependency; thiết kế cache theo key riêng nếu cần |
| Dùng getter `filter().sort()` từ nhiều nơi trong template | Lặp xử lý và tạo array mới | Một `computed` ổn định, test số lần đánh giá |
| Dùng `find` trong mỗi dòng khi danh sách lookup rất lớn | Chi phí O(N × M) | `computed` index Map/Record nếu số lượt lookup đủ lớn |
| Tạo Map mới ở mỗi lần gọi method lookup | Mất lợi ích lập chỉ mục | Khai báo index `computed` và đọc lại cùng instance |
| Mutate `computedMap().set(...)` | Cache không được thông báo, dữ liệu lệch nguồn | Chỉ cập nhật nguồn theo immutable update |
| Sort mảng nguồn tại chỗ | Sửa state ngoài API Signal | Copy mảng trước `sort` |
| Lưu cả `courses` và `visibleCourses` làm writable Signal | Hai nguồn sự thật, cần đồng bộ thủ công | Dẫn xuất `visibleCourses` bằng `computed` |
| Dùng effect sao chép selection sang writable | Khó kiểm soát lịch chạy và dependency vòng | Cân nhắc `linkedSignal` |
| `linkedSignal` dùng source là danh sách đang lọc khi selection phải sống qua filter | Selection bị reset ngoài ý định | Liên kết với danh mục nguồn theo chính sách hợp lệ |
| Chọn theo index thay vì ID | Sort/filter làm đổi item được chọn | ID ổn định, xác thực khi source đổi |
| `equal` so sánh quá sâu hoặc bỏ qua trường quan trọng | Tốn CPU hoặc che thay đổi hợp lệ | Equality theo nghiệp vụ, đo đạc |
| Dùng `shareReplay(1)` thay cho memoized derived state | Sharing stream không tối ưu các phép tính template | Phân biệt subscription sharing và computed memoization |
| Tạo selector factory mỗi lần render | Mỗi instance có cache riêng, không được tái sử dụng | Tạo selector một lần hoặc dùng chỉ mục |
| Giả định `computed` hủy HTTP | Request cũ vẫn có thể chạy, state stale | `switchMap`, teardown và request ID ở điểm commit |
| Tối ưu trước khi đo | Code phức tạp mà không nhanh hơn | Đo số lần gọi, profiler, dữ liệu đại diện |

## 18. Quy trình lựa chọn giải pháp

Khi thấy biến đổi lặp trên một màn hình Angular:

1. **Chỉ ra phép lặp cụ thể:** gọi từ template, từ nhiều component, từ event hay trong subscription RxJS?
2. **Xác định nguồn sự thật:** input nào thực sự có thể thay đổi và ai sở hữu nó?
3. **Chọn cấu trúc dữ liệu:** duyệt tuần tự bằng array hay tra cứu nhiều lần theo ID bằng Map/dictionary?
4. **Đặt derived state ở cấp phù hợp:** component, feature facade, NgRx selector; tránh tạo lại instance liên tục.
5. **Tách dependency:** phân nhánh filter/sort/thống kê khi chúng có nguyên nhân cập nhật khác nhau.
6. **Chọn `computed` hay `linkedSignal`:** kết quả thuần chỉ đọc hay lựa chọn có thể sửa và cần reconcile?
7. **Giữ immutable update:** không mutate array/Map/object đã đọc từ Signal hoặc Store.
8. **Định nghĩa equality có chủ đích:** thay đổi nào thực sự cần phát hiện?
9. **Thiết kế lifecycle async riêng:** HTTP/Observable dùng `switchMap`/Store/effect có teardown, không giấu side effect trong computed.
10. **Kiểm thử và đo:** counter đánh giá, selection reset, màn hình OnPush, rồi mới benchmark trên dữ liệu thực.

## 19. Bài tập thực hành: tối ưu bảng khóa học

**Tình huống:** ứng dụng Angular có danh sách **4.000 khóa học** và **200 giảng viên**. Mỗi khóa có `id`, `teacherId`, `title`, `completed`, `archived`, `rank`. Người dùng có thể:

- Nhập từ khóa tìm tiêu đề.
- Hiển thị hoặc ẩn khóa archived.
- Sắp xếp theo title hoặc rank.
- Chọn một khóa trong danh sách đang hiển thị.
- Cập nhật `completed` cho một khóa.

**Quy tắc chọn:** lựa chọn được giữ nếu ID còn trong danh sách **đang hiển thị**; khi ID biến mất, chọn khóa đầu tiên còn hợp lệ; nếu danh sách rỗng, chọn `null`.

### Yêu cầu

1. Chỉ ra phép biến đổi có nguy cơ O(N × M) nếu dùng `teachers.find` trong mỗi dòng.
2. Xây `teacherById` dạng `computed<ReadonlyMap<number, Teacher>>`.
3. Tách `normalizedKeyword`, `matchingCourses`, `sortedCourses`, `completedCount` và giải thích dependency của mỗi phép.
4. Dùng `linkedSignal({source, computation})` để giữ/chuyển lựa chọn theo quy tắc trên.
5. Viết cập nhật bất biến khi đánh dấu một khóa hoàn thành.
6. Viết test chứng minh đổi sort không làm `matchingCourses` chạy lại, nhưng thay keyword thì có.
7. Viết test thứ tự: chọn ID 7 → sort lại vẫn còn ID 7 → filter loại ID 7 → fallback sang ID hợp lệ → danh sách trống thì selection null.
8. Đề xuất cách đo thực tế trước khi quyết định cần `Map` hay chưa, và cách tránh root-level cache phát triển vô hạn.

### Gợi ý tự đối chiếu

Đồ thị dẫn xuất hợp lệ:

~~~mermaid
flowchart TD
    COURSES[("courses[]")] --> FILTER["matchingCourses computed"]
    KEYWORD[("keyword")] --> NORMAL["normalizedKeyword"]
    NORMAL --> FILTER
    ARCHIVED[("includeArchived")] --> FILTER
    FILTER --> SORT["sortedCourses computed"]
    MODE[("sortBy")] --> SORT
    SORT --> SELECTION["linkedSignal selectedId"]
    USER["User chọn ID"] --> SELECTION
    COURSES --> COUNT["completedCount"]
    TEACHERS[("teachers[]")] --> INDEX["teacherById computed"]
    INDEX --> VIEW["Template"]
    SORT --> VIEW
    COUNT --> VIEW
    SELECTION --> VIEW
~~~

Gợi ý code cốt lõi:

~~~typescript
import { computed, linkedSignal, signal } from '@angular/core';

interface Item {
  readonly id: number;
  readonly title: string;
  readonly done: boolean;
}

const items = signal<readonly Item[]>([
  { id: 7, title: 'A', done: false },
  { id: 9, title: 'B', done: true }
]);
const query = signal('');

const visible = computed(() => items().filter(item =>
  item.title.toLowerCase().includes(query().toLowerCase())
));

const selectedId = linkedSignal<readonly Item[], number | null>({
  source: () => visible(),
  computation: (list, previous) => {
    const oldId = previous?.value ?? null;
    return oldId !== null && list.some(item => item.id === oldId)
      ? oldId
      : (list[0]?.id ?? null);
  }
});

selectedId.set(9);

items.update(current => current.map(item =>
  item.id === 7 ? { ...item, done: true } : item
));
~~~

Trong bài tập, dùng `computed` để dẫn xuất dữ liệu chứ không sao chép sang writable state, sử dụng index cho lookup lặp và đặt `linkedSignal` đúng ở điểm người dùng có quyền chọn. Các test phải kiểm tra **cả kết quả lẫn các lần đánh giá không cần thiết**; đừng đánh đồng một test counter đúng với benchmark hiệu năng hoàn chỉnh.

## Tổng kết

Giảm biến đổi lặp không chỉ là thêm cache vào code. Trước hết cần **chọn cấu trúc dữ liệu phù hợp với cách truy cập**: duyệt dùng array, tra cứu lặp theo ID có thể dùng `Map` hoặc dictionary. Sau đó, dùng **`computed` để ghi nhớ giá trị dẫn xuất** theo dependency, tách filter/sort/thống kê hợp lý và cập nhật state gốc một cách bất biến. Khi giá trị vừa phụ thuộc nguồn vừa do người dùng chỉnh sửa, **`linkedSignal`** giúp thể hiện quy tắc giữ/reset lựa chọn mà không cần hiệu ứng sao chép state. Cuối cùng, phân biệt memoization của Signals với selector NgRx, sharing của RxJS và cache HTTP; **kiểm thử tính đúng đắn rồi đo hiệu năng thực tế** trước khi đưa thêm lớp cache hoặc tối ưu cấu trúc dữ liệu.
