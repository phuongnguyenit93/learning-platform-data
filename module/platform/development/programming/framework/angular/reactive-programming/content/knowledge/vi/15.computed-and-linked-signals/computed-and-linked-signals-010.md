# Dùng giá trị trước đó của linkedSignal để chọn lại mục mặc định khi mục cũ bị xóa

Một trang Angular hiển thị danh sách khóa học và cho phép chọn một khóa học để xem chi tiết. Người dùng chọn khóa học **B**, sau đó dữ liệu từ API cập nhật và **B bị xóa**. Nếu chỉ lưu `selectedId` bằng `signal`, giao diện có thể tiếp tục giữ ID của một mục không còn tồn tại. Nếu dùng `computed` luôn chọn mục đầu tiên, lựa chọn thủ công của người dùng lại bị mất sau mỗi lần danh sách thay đổi.

`linkedSignal` giải quyết đúng bài toán nằm giữa hai trường hợp đó: **giá trị lựa chọn có thể được người dùng sửa, nhưng phải được điều chỉnh khi dữ liệu nguồn thay đổi**. Đặc biệt, dạng `linkedSignal({ source, computation })` cung cấp `previous.value` để xem lựa chọn trước đó và `previous.source` để tham chiếu danh sách trước đó. Nhờ vậy ta có thể giữ nguyên lựa chọn còn hợp lệ, hoặc tự động chọn lại mục mặc định khi mục đã chọn bị xóa.

Bài thuộc chương **Giá trị dẫn xuất** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; phối hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Bài này đi từ quy tắc chọn lại thuần túy đến component Angular, nguồn HTTP bất đồng bộ và kiểm thử.

Sau bài học, bạn có thể:

1. Phân biệt `signal`, `computed` và `linkedSignal` trong bài toán giữ lựa chọn người dùng.
2. Dùng đúng API `previous?.value` và `previous?.source` của `linkedSignal`.
3. Thiết kế chính sách **giữ mục hiện tại nếu còn trong danh sách, nếu không chọn mục đầu tiên**.
4. Thay đổi chính sách để chọn mục hàng xóm dựa trên vị trí trước khi xóa.
5. Xử lý danh sách rỗng, thay đổi thứ tự, object mới cùng ID, tải dữ liệu và hủy request cũ.
6. Viết kiểm thử chứng minh lựa chọn luôn hợp lệ và tự phục hồi khi mục cũ biến mất.

## 1. Vấn đề: state lựa chọn phụ thuộc vào danh sách hợp lệ

Giả sử danh sách hiện tại là:

```text
courses = [
  { id: 'A', title: 'Angular' },
  { id: 'B', title: 'RxJS' },
  { id: 'C', title: 'NgRx' }
]

selectedId = 'B'
```

Người dùng chọn **B** vì muốn xem RxJS. Một phản hồi API hoặc thao tác xóa cập nhật danh sách thành:

```text
courses = [
  { id: 'A', title: 'Angular' },
  { id: 'C', title: 'NgRx' }
]

selectedId = 'B'  // Không còn hợp lệ!
```

Nếu UI sử dụng:

```ts
const selectedCourse = computed(
  () => courses().find(course => course.id === selectedId()) ?? null,
);
```

thì `selectedCourse()` trả `null`, dù danh sách vẫn có A và C. Theo chính sách sản phẩm **“luôn có mục mặc định nếu danh sách không rỗng”**, trạng thái này không đúng mong đợi.

Bất biến (*invariant*) mà ta muốn duy trì:

\[
\text{selectedId} =
\begin{cases}
\text{null}, & \text{nếu danh sách trống}\\
\text{ID của một phần tử trong danh sách}, & \text{nếu danh sách không trống}
\end{cases}
\]

Đồng thời, khi B **vẫn còn** trong danh sách, ta phải giữ lựa chọn B thay vì tự động chuyển về A.

### Tình huống cần kiểm tra

| Thao tác | Danh sách sau thao tác | Lựa chọn mong muốn |
| --- | --- | --- |
| Khởi tạo | A, B, C | A (mặc định) |
| Người dùng chọn B | A, B, C | B |
| API trả bản mới, B vẫn còn | A, B, C, D | B |
| Xóa A, B vẫn còn | B, C, D | B |
| Xóa B | C, D | C (mặc định mới) |
| Xóa hết | Rỗng | `null` |
| Thêm E sau khi đã rỗng | E | E |

**Mấu chốt:** đây là **state có thể ghi nhưng bị ràng buộc bởi state khác**. Đó là trường hợp điển hình cho `linkedSignal`.

## 2. Vì sao `signal` và `computed` riêng lẻ chưa đủ?

### `signal`: cho phép sửa nhưng không tự sửa lựa chọn lỗi thời

```ts
import { signal } from '@angular/core';

interface Course {
  readonly id: string;
  readonly title: string;
}

const courses = signal<readonly Course[]>([
  { id: 'A', title: 'Angular' },
  { id: 'B', title: 'RxJS' },
]);

const selectedId = signal<string | null>('A');

selectedId.set('B');
courses.set([{ id: 'A', title: 'Angular' }]);

console.log(selectedId()); // 'B': ID không còn trong courses.
```

Hai Signal độc lập không có cơ chế tự bảo toàn bất biến. Bạn có thể viết nhiều thao tác thủ công sau mỗi lần sửa danh sách, nhưng dễ quên một đường cập nhật: API refresh, filter, xóa, đổi quyền truy cập hoặc kết quả bất đồng bộ.

### `computed`: luôn bám nguồn, nhưng người dùng không sửa trực tiếp được

```ts
import { computed, signal } from '@angular/core';

const courses = signal<readonly Course[]>([
  { id: 'A', title: 'Angular' },
  { id: 'B', title: 'RxJS' },
]);

const selectedId = computed(() => courses()[0]?.id ?? null);

// selectedId.set('B'); // TypeScript báo lỗi: computed là read-only.
```

`computed` hợp lý nếu sản phẩm **luôn chỉ chọn mục đầu tiên** và không có lựa chọn thủ công. Nhưng ở bài toán này người dùng phải chọn được B rồi giữ B khi dữ liệu nguồn biến đổi.

### `linkedSignal`: vừa có mặc định dẫn xuất, vừa sửa được

```ts
import { linkedSignal, signal } from '@angular/core';

const courses = signal<readonly Course[]>([
  { id: 'A', title: 'Angular' },
  { id: 'B', title: 'RxJS' },
]);

const selectedId = linkedSignal(() => courses()[0]?.id ?? null);

console.log(selectedId()); // 'A'
selectedId.set('B');       // Cho phép chọn thủ công.
console.log(selectedId()); // 'B'
```

Tuy nhiên dạng ngắn trên có nhược điểm: khi nguồn `courses` đổi, phép tính lại chọn **mục đầu tiên**, kể cả khi B vẫn còn. Để giữ B nếu hợp lệ, ta cần xem **lựa chọn trước đó** qua dạng `source` + `computation`.

| Công cụ | Đọc giá trị | Ghi thủ công | Tự phản ứng với nguồn | Xem lựa chọn trước trong phép tính |
| --- | --- | --- | --- | --- |
| `signal(initial)` | Có | Có | Không tự liên kết | Chỉ có qua `update` khi ghi |
| `computed(() => ...)` | Có | Không | Có | Không có tham số `previous` như `linkedSignal` |
| `linkedSignal(() => ...)` | Có | Có | Có | Không có tham số `previous` trong dạng ngắn |
| `linkedSignal({ source, computation })` | Có | Có | Có | Có: `previous?.value`, `previous?.source` |

## 3. API `previous`: chính xác là dữ liệu gì?

Dạng đầy đủ của `linkedSignal`:

```ts
import { linkedSignal } from '@angular/core';

const selectedId = linkedSignal<readonly Course[], string | null>({
  source: courses,
  computation: (newCourses, previous) => {
    // previous có thể undefined ở lần tính đầu.
    const oldSelectedId = previous?.value;

    return oldSelectedId !== null
      && oldSelectedId !== undefined
      && newCourses.some(course => course.id === oldSelectedId)
        ? oldSelectedId
        : (newCourses[0]?.id ?? null);
  },
});
```

Ở đây:

- **`source`** là hàm Signal cung cấp danh sách mới, kiểu `() => readonly Course[]`. Có thể truyền chính `courses` vì Signal là hàm đọc.
- **`newCourses`** là giá trị nguồn của lượt tính hiện tại.
- **`previous?.value`** là giá trị trước đó của **chính `selectedId`**, bao gồm lựa chọn người dùng đã ghi bằng `selectedId.set(...)`.
- **`previous?.source`** là giá trị trước đó của `source` — trong ví dụ là danh sách khóa học cũ.
- **`previous` có thể `undefined` ở lần khởi tạo**, vì khi đó chưa có giá trị trước.

Hai generic trong `linkedSignal<S, D>` lần lượt là kiểu dữ liệu nguồn **S** và kiểu dữ liệu kết quả **D**. Với dạng dùng `previous`, cung cấp rõ cả hai kiểu giúp TypeScript xác định chính xác `previous.source` và `previous.value`.

```ts
type SourceType = readonly Course[];
type SelectedType = string | null;

const currentSelection = linkedSignal<SourceType, SelectedType>({
  source: courses,
  computation: (newList, previous) => {
    const selectedBefore: SelectedType | undefined = previous?.value;
    const oldList: SourceType | undefined = previous?.source;

    // oldList có thể dùng để quyết định mục hàng xóm.
    void oldList;

    return selectedBefore != null
      && newList.some(course => course.id === selectedBefore)
      ? selectedBefore
      : newList[0]?.id ?? null;
  },
});
```

`computation` được thực thi trong ngữ cảnh phản ứng của Angular. Nó được tính lại khi nguồn phụ thuộc thay đổi và kết quả được cần đến; **không dùng nó làm nơi thực hiện side effect** như gửi HTTP, gọi `.set()` trên Signal khác hoặc ghi analytics.

Nếu `computation` còn đọc thêm Signal khác ngoài `source`, thay đổi của Signal đó cũng có thể làm phép tính được đánh giá lại. Chỉ đọc thêm dependency khi nó thực sự thuộc quy tắc lựa chọn, nếu không danh sách có thể bị chọn lại ngoài dự kiến. Vì Signals có thể tính lười và gom những thay đổi đồng bộ trước lượt đọc, `previous.source` biểu thị **snapshot ở lượt tính trước**, không phải nhật ký chắc chắn chứa từng lần xóa/sửa trung gian. Muốn ghi nhận từng thao tác xóa, hãy dùng nguồn event/action riêng.

**Không nhầm `previous.value` với `previous.source`:** khi chọn B rồi API trả danh sách mới, `previous.value` là `'B'`, còn `previous.source` là danh sách A/B/C trước khi cập nhật. Chúng phục vụ hai mục đích khác nhau.

## 4. Thuật toán cơ bản: giữ mục cũ nếu còn, nếu mất chọn mục đầu

Chính sách đơn giản, dễ dự đoán:

1. Nếu danh sách mới rỗng, trả `null`.
2. Nếu ID đang chọn vẫn tồn tại trong danh sách mới, giữ ID đó.
3. Nếu ID cũ đã bị xóa hoặc chưa có lựa chọn, chọn ID của mục đầu tiên trong danh sách mới.

Hàm thuần để diễn đạt chính sách:

```ts
interface Course {
  readonly id: string;
  readonly title: string;
}

function chooseValidId(
  nextCourses: readonly Course[],
  previousId: string | null | undefined,
): string | null {
  if (nextCourses.length === 0) {
    return null;
  }

  if (
    previousId != null &&
    nextCourses.some(course => course.id === previousId)
  ) {
    return previousId;
  }

  return nextCourses[0].id;
}
```

Sau đó dùng lại trong `linkedSignal`:

```ts
import { linkedSignal, signal } from '@angular/core';

const courses = signal<readonly Course[]>([
  { id: 'A', title: 'Angular' },
  { id: 'B', title: 'RxJS' },
  { id: 'C', title: 'NgRx' },
]);

const selectedId = linkedSignal<readonly Course[], string | null>({
  source: courses,
  computation: (nextCourses, previous) =>
    chooseValidId(nextCourses, previous?.value),
});
```

Diễn biến:

```ts
console.log(selectedId()); // 'A' (mặc định khởi tạo)

selectedId.set('B');
console.log(selectedId()); // 'B' (người dùng chọn)

courses.set([
  { id: 'A', title: 'Angular mới' },
  { id: 'B', title: 'RxJS mới' },
  { id: 'C', title: 'NgRx mới' },
]);

console.log(selectedId()); // 'B' (vẫn tồn tại nên giữ)

courses.set([
  { id: 'A', title: 'Angular mới' },
  { id: 'C', title: 'NgRx mới' },
]);

console.log(selectedId()); // 'A' (B bị xóa → chọn mặc định)

courses.set([]);
console.log(selectedId()); // null

courses.set([{ id: 'D', title: 'Signals' }]);
console.log(selectedId()); // 'D'
```

Không có `effect` nào phải sửa lại `selectedId` sau thao tác xóa. Tính hợp lệ của lựa chọn được mô hình hóa **ngay trong định nghĩa** của state phụ thuộc.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["Danh sách courses thay đổi"] --> B{"Danh sách mới rỗng?"}
    B -->|"Có"| C["selectedId = null"]
    B -->|"Không"| D{"previous.value còn trong danh sách mới?"}
    D -->|"Có"| E["Giữ previous.value"]
    D -->|"Không"| F["Chọn courses mới tại index 0"]
    C --> G["Consumer đọc selectedId"]
    E --> G
    F --> G
```

Lưu ý `linkedSignal` chỉ có thể bảo vệ bất biến nếu **mọi thao tác ghi thủ công** cũng hợp lệ. Vì `selectedId` là writable, caller hoàn toàn có thể gọi `selectedId.set('KHONG_TON_TAI')` nếu bạn công khai nó không kiểm soát. Ở component/service thực tế, hãy **giữ writable signal ở `private`** và công khai một lệnh chọn đã kiểm tra dữ liệu.

## 5. Hiểu chính xác vòng đời của `previous.value`

Một hiểu lầm phổ biến là `previous.value` luôn là kết quả tính toán mặc định của lượt trước. Không đúng: nó có thể là **giá trị đã được người dùng chọn bằng `.set()`**.

Ví dụ chuỗi thao tác:

| Bước | `courses()` | `selectedId()` trước thay đổi | Thao tác | `selectedId()` sau |
| --- | --- | --- | --- | --- |
| 1 | A, B, C | Chưa có | Tạo linkedSignal | A |
| 2 | A, B, C | A | Người dùng chọn C bằng `.set('C')` | C |
| 3 | A, B, C | C | API trả A, B, C, D | C |
| 4 | A, B, C, D | C | Xóa A | C |
| 5 | B, C, D | C | Xóa C | B |
| 6 | B, D | B | Xóa hết | `null` |
| 7 | Rỗng | `null` | Thêm E, F | E |

Trong bước 3, phép tính sử dụng `previous.value === 'C'`, vì C là lựa chọn thủ công vừa được ghi. Trong bước 5, previous value vẫn là C nhưng **không còn hợp lệ** nên trả B, mục đầu tiên của danh sách mới.

### Không biến `previous` thành lịch sử vô hạn

`previous.value` chỉ là **giá trị trước của linkedSignal**, không phải mảng mọi lựa chọn từng có. `previous.source` chỉ là **giá trị nguồn trước**. Nếu người dùng muốn “quay lại khóa học đã xem trước nữa”, hãy mô hình hóa history riêng với event/action hoặc state stack; đừng kỳ vọng `linkedSignal` giữ toàn bộ nhật ký.

### Lần đầu không có previous

```ts
const selected = linkedSignal<readonly Course[], string | null>({
  source: courses,
  computation: (items, previous) =>
    chooseValidId(items, previous?.value),
});
```

Dùng `previous?.value`, không dùng `previous.value` trực tiếp trong lần tính đầu. Với danh sách `[A, B]`, khi `previous` chưa có, hàm chọn mặc định A. Với danh sách rỗng, chọn `null`.

## 6. Nâng cao: dùng `previous.source` chọn mục gần vị trí cũ

Không phải sản phẩm nào cũng muốn quay về mục đầu tiên khi xóa lựa chọn. Trong bảng danh sách, người dùng có thể kỳ vọng **chọn mục kế tiếp ở cùng vị trí**, hoặc mục cuối nếu xóa dòng cuối. `previous.source` cung cấp danh sách trước để xác định vị trí của mục bị xóa.

Giả sử đang có:

```text
Danh sách cũ:  [ A, B, C, D ]
Lựa chọn cũ:         C    (index = 2)
Xóa C:
Danh sách mới: [ A, B, D ]
Chọn lại:            D    (index = 2)
```

Hàm chọn có chính sách **giữ vị trí cũ nếu có thể**:

```ts
interface Course {
  readonly id: string;
  readonly title: string;
}

function chooseByOldPosition(
  nextItems: readonly Course[],
  previous?: {
    source: readonly Course[];
    value: string | null;
  },
): string | null {
  if (nextItems.length === 0) {
    return null;
  }

  const oldId = previous?.value;

  // Mục cũ còn tồn tại: giữ lựa chọn của người dùng.
  if (oldId != null && nextItems.some(item => item.id === oldId)) {
    return oldId;
  }

  // Mục bị xóa: tìm vị trí nó đã đứng ở danh sách trước.
  const oldIndex = previous && oldId != null
    ? previous.source.findIndex(item => item.id === oldId)
    : -1;

  // Nếu không tìm được vị trí trước, dùng mục đầu.
  if (oldIndex < 0) {
    return nextItems[0].id;
  }

  // Chọn mục ở cùng chỉ số, hoặc mục cuối nếu chỉ số vượt giới hạn.
  return nextItems[Math.min(oldIndex, nextItems.length - 1)].id;
}
```

Đưa vào `linkedSignal`:

```ts
import { linkedSignal, signal } from '@angular/core';

const courses = signal<readonly Course[]>([
  { id: 'A', title: 'Angular' },
  { id: 'B', title: 'RxJS' },
  { id: 'C', title: 'NgRx' },
  { id: 'D', title: 'Signals' },
]);

const selectedId = linkedSignal<readonly Course[], string | null>({
  source: courses,
  computation: (nextItems, previous) =>
    chooseByOldPosition(nextItems, previous),
});

selectedId.set('C');

courses.set([
  { id: 'A', title: 'Angular' },
  { id: 'B', title: 'RxJS' },
  { id: 'D', title: 'Signals' },
]);

console.log(selectedId()); // 'D'
```

Bảng kiểm tra:

| Danh sách cũ | Mục đang chọn | Danh sách mới | Kết quả giữ vị trí |
| --- | --- | --- | --- |
| A, B, C, D | C | A, B, D | D |
| A, B, C, D | D | A, B, C | C |
| A, B, C, D | B | A, C, D | C |
| A, B, C, D | B | A, B, C, D, E | B |
| A, B, C | B | Rỗng | `null` |
| Rỗng | `null` | X, Y | X |

**Giới hạn:** cách chọn theo chỉ số phù hợp khi việc cập nhật chủ yếu là **xóa một mục và giữ tương đối thứ tự các mục còn lại**. Nếu danh sách mới đồng thời bị sắp xếp lại, lọc mạnh hoặc phân trang, cùng chỉ số có thể trỏ đến mục không liên quan. Khi đó chọn mục đầu hợp lệ hoặc định nghĩa quy tắc “mục hàng xóm theo thứ tự cũ còn tồn tại” cụ thể hơn.

### Chọn hàng xóm cũ còn tồn tại thay vì chỉ số mới

Để xử lý trường hợp API đảo thứ tự nhưng vẫn muốn chọn một mục **gần lựa chọn cũ** trong thứ tự cũ:

```ts
function chooseSurvivingNeighbor(
  nextItems: readonly Course[],
  previous?: {
    source: readonly Course[];
    value: string | null;
  },
): string | null {
  if (nextItems.length === 0) {
    return null;
  }

  const oldId = previous?.value;
  const nextIds = new Set(nextItems.map(item => item.id));

  if (oldId != null && nextIds.has(oldId)) {
    return oldId;
  }

  if (!previous || oldId == null) {
    return nextItems[0].id;
  }

  const oldIndex = previous.source.findIndex(item => item.id === oldId);
  if (oldIndex === -1) {
    return nextItems[0].id;
  }

  // Ưu tiên mục đứng sau cũ, rồi mới tìm mục đứng trước.
  for (let i = oldIndex + 1; i < previous.source.length; i++) {
    const candidate = previous.source[i].id;
    if (nextIds.has(candidate)) {
      return candidate;
    }
  }

  for (let i = oldIndex - 1; i >= 0; i--) {
    const candidate = previous.source[i].id;
    if (nextIds.has(candidate)) {
      return candidate;
    }
  }

  return nextItems[0].id;
}
```

Hàm này dùng **hai snapshot**: `previous.source` để suy ra hàng xóm theo thứ tự cũ, và `nextItems` để xác nhận hàng xóm còn hợp lệ. Nó không đảm bảo “gần về vị trí mới” sau khi sắp xếp lại; chỉ bảo đảm một chính sách được định nghĩa rõ và có thể kiểm thử.

## 7. Lựa chọn chính sách mặc định là quyết định nghiệp vụ

Cùng một API `linkedSignal` có thể hiện thực nhiều chính sách. Đừng mặc định “mục đầu tiên” là đáp án duy nhất.

| Bối cảnh | Chính sách khi mục đang chọn biến mất | Ưu điểm | Lưu ý |
| --- | --- | --- | --- |
| Tab danh mục đơn giản | Chọn mục đầu tiên còn hợp lệ | Dễ hiểu, ổn định | Có thể đưa người dùng về đầu xa vị trí cũ |
| Bảng có thao tác xóa từng dòng | Chọn mục cùng vị trí, nếu không có chọn dòng cuối | Ít đổi vị trí mắt nhìn | Không phù hợp nếu thay đổi thứ tự đồng thời |
| Danh sách có quan hệ điều hướng | Chọn hàng xóm cũ vẫn tồn tại | Duy trì ngữ cảnh điều hướng | Cần `previous.source` và quy tắc rõ |
| Danh sách không bắt buộc có lựa chọn | Đặt `null` và chờ người dùng chọn | Không tự quyết định thay người dùng | UI cần hiển thị trạng thái chưa chọn |
| Danh sách do quyền truy cập quyết định | Chọn mục đầu tiên **được phép truy cập** | Không giữ lựa chọn hết quyền | Quyền thực sự vẫn phải được kiểm tra ở backend |
| Danh sách có ID trong URL | Ưu tiên ID hợp lệ trong URL, rồi fallback | Đồng bộ deep link | Cần định nghĩa ưu tiên nguồn URL và lựa chọn tay |

**Điều bắt buộc:** kết quả của `computation` phải phù hợp với hợp đồng của sản phẩm. Nếu lựa chọn bắt buộc nằm trong danh sách nguồn, mọi đường trả về phải là ID hợp lệ hoặc `null` khi không có mục.

### Không tự chọn mục đầu khi nghiệp vụ yêu cầu không có lựa chọn

Có những màn hình, xóa mục đang chọn phải mở trạng thái **“Chưa chọn”**. Khi đó:

```ts
const selectedId = linkedSignal<readonly Course[], string | null>({
  source: courses,
  computation: (items, previous) => {
    const oldId = previous?.value;

    return oldId != null && items.some(item => item.id === oldId)
      ? oldId
      : null;
  },
});
```

Phiên bản này hợp lý khi **chủ động chọn** là yêu cầu sản phẩm. Không dùng nó cho một sidebar bắt buộc phải có mục hiển thị khi còn danh sách.

## 8. Angular component hoàn chỉnh: xóa mục cũ và chọn lại mặc định

Ví dụ này tự chứa, không cần HTTP, để tập trung vào cơ chế `linkedSignal`. Nó mô phỏng danh sách khóa học và thao tác chọn/xóa.

```ts
import {
  Component, computed, linkedSignal, signal,
} from '@angular/core';

interface Course {
  readonly id: string;
  readonly title: string;
}

@Component({
  selector: 'app-course-picker',
  standalone: true,
  template: `
    <h2>Khóa học</h2>

    @if (courses().length === 0) {
      <p>Chưa có khóa học.</p>
    } @else {
      <ul>
        @for (course of courses(); track course.id) {
          <li>
            <button
              type="button"
              [attr.aria-pressed]="selectedCourseId() === course.id"
              (click)="selectCourse(course.id)"
            >
              {{ course.title }}
            </button>

            <button
              type="button"
              [attr.aria-label]="'Xóa ' + course.title"
              (click)="removeCourse(course.id)"
            >
              Xóa
            </button>
          </li>
        }
      </ul>
    }

    @if (selectedCourse(); as course) {
      <p>Đang xem: {{ course.title }}</p>
    } @else {
      <p>Chưa có mục hợp lệ để hiển thị.</p>
    }
  `,
})
export class CoursePickerComponent {
  readonly courses = signal<readonly Course[]>([
    { id: 'A', title: 'Angular căn bản' },
    { id: 'B', title: 'RxJS thực hành' },
    { id: 'C', title: 'NgRx State' },
  ]);

  private readonly selectedIdWritable =
    linkedSignal<readonly Course[], string | null>({
      source: this.courses,
      computation: (items, previous) =>
        chooseValidId(items, previous?.value),
    });

  // Bên ngoài component chỉ đọc được.
  readonly selectedCourseId = this.selectedIdWritable.asReadonly();

  readonly selectedCourse = computed(
    () => this.courses().find(
      course => course.id === this.selectedCourseId(),
    ) ?? null,
  );

  selectCourse(id: string): void {
    // Không cho ghi ID không còn trong danh sách.
    if (!this.courses().some(course => course.id === id)) {
      return;
    }

    this.selectedIdWritable.set(id);
  }

  removeCourse(id: string): void {
    // Tạo array mới: không mutate danh sách cũ.
    this.courses.update(items =>
      items.filter(course => course.id !== id),
    );
  }
}

// Hàm thuần nằm cùng module hoặc import từ utility tương ứng.
function chooseValidId(
  items: readonly Course[],
  previousId: string | null | undefined,
): string | null {
  if (items.length === 0) {
    return null;
  }

  return previousId != null
    && items.some(course => course.id === previousId)
      ? previousId
      : items[0].id;
}
```

**Tại sao cần cả `selectedCourseId` và `selectedCourse`?**

- `selectedCourseId` là **state lựa chọn có thể ghi** bên trong component, nhưng phụ thuộc danh sách nguồn.
- `selectedCourse` là **giá trị dẫn xuất thuần, chỉ đọc**: tra chi tiết mới nhất theo ID. Nếu tên khóa học thay đổi còn ID giữ nguyên, `selectedCourse` vẫn đọc được object mới từ `courses`.
- Template chỉ gọi lệnh `selectCourse` và `removeCourse`; không có quyền gọi `.set()` tùy tiện lên state lựa chọn.

Nếu dùng trực tiếp `Course` object làm giá trị của `linkedSignal`, hãy so sánh theo **ID** thay vì tham chiếu. Một lần tải HTTP thường tạo object mới dù là cùng khóa học; tham chiếu mới không có nghĩa lựa chọn cũ đã biến mất.

### Ví dụ thao tác

1. UI mở với A được chọn.
2. Người dùng bấm chọn B → `selectedIdWritable.set('B')`.
3. Bấm xóa A → `courses` thành B/C, B vẫn còn → giữ B.
4. Bấm xóa B → `courses` thành C, B không còn → chọn C.
5. Bấm xóa C → danh sách rỗng, `selectedCourseId()` trở thành `null`; panel hiển thị “Chưa có mục hợp lệ”.

`linkedSignal` cập nhật lựa chọn theo danh sách; không cần gọi `selectCourse(...)` hoặc một `effect` sau mỗi lần xóa.

## 9. Khi nguồn thay đổi từ HTTP: hủy request cũ và đừng nhầm “loading” với “rỗng”

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, dữ liệu nguồn thường đến từ RxJS/HTTP. Hãy phân biệt ba sự kiện:

- **Danh sách thực sự đổi**: mục bị xóa hoặc được thêm.
- **Đang tải danh sách mới**: chưa biết kết quả tiếp theo.
- **Tải thất bại**: không có bằng chứng rằng tất cả khóa học đã bị xóa.

Nếu mỗi lần bắt đầu request bạn `courses.set([])` để hiển thị spinner, `linkedSignal` sẽ hợp lệ hóa trạng thái thành `null`. Khi request thành công trở lại, lựa chọn trước của người dùng đã mất dù ID ấy có thể vẫn tồn tại. Do đó, **không tự xem `loading` là một danh sách rỗng hợp lệ** nếu sản phẩm muốn giữ lựa chọn trong lúc refresh.

### Mẫu tích hợp Angular Reactive Forms, RxJS và Signals

Ví dụ component sau lưu **danh sách gần nhất đã tải thành công** trong `courses`, còn trạng thái request nằm ở Signal riêng. Khi tìm kiếm mới đến, `switchMap` hủy request cũ; `catchError` đổi lỗi thành state để luồng input vẫn sống.

```ts
import { HttpClient } from '@angular/common/http';
import {
  Component, DestroyRef, computed, inject,
  linkedSignal, signal,
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  catchError, distinctUntilChanged, map,
  of, startWith, switchMap,
} from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
}

type LoadResult =
  | { readonly kind: 'loaded'; readonly items: readonly Course[] }
  | { readonly kind: 'error'; readonly message: string };

@Component({
  selector: 'app-remote-course-picker',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label for="search">Từ khóa</label>
    <input id="search" [formControl]="query" />

    @if (loading()) {
      <p>Đang cập nhật...</p>
    }
    @if (errorMessage(); as message) {
      <p role="alert">{{ message }}</p>
    }

    <ul>
      @for (item of courses(); track item.id) {
        <li>
          <button type="button" (click)="choose(item.id)">
            {{ item.title }}
          </button>
        </li>
      }
    </ul>

    @if (selectedCourse(); as course) {
      <p>Đang chọn: {{ course.title }}</p>
    }
  `,
})
export class RemoteCoursePickerComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  readonly query = new FormControl('', { nonNullable: true });
  readonly courses = signal<readonly Course[]>([]);
  readonly loading = signal(false);
  readonly errorMessage = signal<string | null>(null);

  private readonly selectionWritable =
    linkedSignal<readonly Course[], string | null>({
      source: this.courses,
      computation: (items, previous) =>
        chooseValidId(items, previous?.value),
    });

  readonly selectedId = this.selectionWritable.asReadonly();
  readonly selectedCourse = computed(() =>
    this.courses().find(item => item.id === this.selectedId()) ?? null,
  );

  constructor() {
    this.query.valueChanges.pipe(
      startWith(this.query.value),
      map(value => value.trim()),
      distinctUntilChanged(),
      switchMap(query => {
        // Một lượt mới bắt đầu; giữ danh sách cũ trong lúc tải.
        this.loading.set(true);
        this.errorMessage.set(null);

        return this.http.get<readonly Course[]>('/api/courses', {
          params: { q: query },
        }).pipe(
          map((items): LoadResult => ({ kind: 'loaded', items })),
          catchError(() => of<LoadResult>({
            kind: 'error',
            message: 'Không thể tải danh sách khóa học',
          })),
        );
      }),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(result => {
      this.loading.set(false);

      if (result.kind === 'loaded') {
        // Chỉ response thành công mới được coi là danh sách mới.
        this.courses.set(result.items);
      } else {
        // Lỗi không chứng minh mục cũ đã bị xóa.
        this.errorMessage.set(result.message);
      }
    });
  }

  choose(id: string): void {
    if (this.courses().some(item => item.id === id)) {
      this.selectionWritable.set(id);
    }
  }
}

function chooseValidId(
  items: readonly Course[],
  previousId: string | null | undefined,
): string | null {
  if (items.length === 0) return null;

  return previousId != null
    && items.some(item => item.id === previousId)
    ? previousId
    : items[0].id;
}
```

### Ranh giới trách nhiệm

- `switchMap` quản lý **yêu cầu bất đồng bộ đang hoạt động**; query mới dừng subscription HTTP cũ, nên response cũ không cập nhật danh sách.
- `catchError` xử lý lỗi **theo request**, không kết thúc luồng `valueChanges`.
- `courses` lưu **snapshot danh sách hợp lệ gần nhất**, không bị xóa chỉ vì request mới bắt đầu.
- `linkedSignal` quyết định **lựa chọn hợp lệ** mỗi khi snapshot danh sách được thay bằng dữ liệu thực.
- `computed(selectedCourse)` cung cấp **object mới nhất** theo ID.
- `takeUntilDestroyed` dọn subscription khi component bị hủy.

**Giới hạn phải quyết định theo sản phẩm:** trong lúc đang tải query mới, ví dụ vẫn hiển thị danh sách cũ. Nếu không muốn hiển thị dữ liệu cũ dưới bộ lọc mới, có thể làm mờ/kèm nhãn “Kết quả trước đó”, hoặc dùng mô hình state/phạm vi lựa chọn theo query. Nhưng không nên xóa lựa chọn chỉ để phục vụ spinner rồi vô tình làm mất ý định người dùng.

### Khi danh sách rỗng là phản hồi thành công

Nếu HTTP **thành công** và trả `[]`, điều đó có thể thật sự có nghĩa không còn lựa chọn hợp lệ dưới bộ lọc hiện tại. Khi ấy `courses.set([])` là đúng, `linkedSignal` trả `null`. Phân biệt điều này với lỗi HTTP hoặc trạng thái chưa có phản hồi.

## 10. Các trường hợp biên rất dễ bỏ qua

### 10.1. Đổi tên/giá nhưng giữ cùng ID

Giả sử đang chọn A, API gửi object mới:

```ts
courses.set([
  { id: 'A', title: 'Angular nâng cao' },
  { id: 'B', title: 'RxJS thực hành' },
]);
```

Comparator theo ID giữ `selectedId === 'A'` vì A vẫn tồn tại. `selectedCourse` đọc lại theo `courses()` sẽ lấy tiêu đề **mới**, tránh giữ object cũ từ snapshot trước.

Nếu `linkedSignal` trực tiếp giữ cả `Course` object, khi cần giữ lựa chọn theo ID hãy **trả object trong danh sách mới**, không trả `previous.value` object cũ. Nếu không, UI có thể giữ tiêu đề cũ dù bản ghi cùng ID còn tồn tại.

```ts
const selectedCourse = linkedSignal<readonly Course[], Course | null>({
  source: courses,
  computation: (nextItems, previous) => {
    const oldId = previous?.value?.id;

    return nextItems.find(item => item.id === oldId)
      ?? nextItems[0]
      ?? null;
  },
});
```

Tuy nhiên, lưu **ID** thường đơn giản hơn và tránh giữ bản sao object không cần thiết.

### 10.2. ID trùng nhau

Nếu trong một danh sách có hai object cùng `id`, `.find()` trả **mục đầu**. `@for (...; track item.id)` cũng cần khóa ổn định, duy nhất để Angular cập nhật đúng. Dữ liệu domain nên bảo đảm **ID duy nhất**; nếu API không bảo đảm, chuẩn hóa/kiểm tra ở ranh giới dữ liệu trước khi sử dụng làm khóa lựa chọn.

### 10.3. Sắp xếp lại danh sách

Nếu chọn B và danh sách chuyển từ `[A,B,C]` sang `[C,B,A]`, B vẫn còn nên phải giữ B. Chỉ khi B biến mất chính sách mới xét mục đầu hoặc vị trí cũ. Không dùng **chỉ số** làm định danh nếu mục có ID ổn định; thay đổi thứ tự sẽ đổi ý nghĩa của chỉ số.

### 10.4. Danh sách rỗng rồi có dữ liệu mới

Khi danh sách chuyển thành `[]`, lựa chọn trở thành `null`. Khi danh sách mới xuất hiện, `previous.value` là `null`, nên mặc định chọn phần tử đầu. Bản thân `linkedSignal` **không tự nhớ lại ID đã từng chọn trước khi rỗng**; nếu sản phẩm muốn giữ “sở thích cuối cùng” qua những lần rỗng tạm thời, phải mô hình hóa sở thích đó ở một state riêng.

### 10.5. Filter làm mục biến mất khỏi danh sách đang hiển thị

Giả sử danh sách tổng có B, nhưng filter tạm thời chỉ hiển thị A/C. Nếu `source` của `linkedSignal` là **danh sách đã lọc**, B được coi là không hợp lệ và selection có thể reset. Nếu muốn giữ B qua filter, hãy liên kết lựa chọn với **danh sách gốc có thể chọn**, rồi để UI quyết định hiển thị “Mục đang chọn nằm ngoài bộ lọc”. Đây là lựa chọn về **tập hợp hợp lệ**, không phải lỗi của `linkedSignal`.

### 10.6. Nguồn được mutate tại chỗ

```ts
// SAI:
const current = courses();
(current as Course[]).splice(1, 1);
courses.set(current); // Vẫn cùng tham chiếu.
```

Signal dùng equality mặc định dựa trên `Object.is` nên cùng tham chiếu có thể không được đánh dấu thay đổi. Hơn nữa, `previous.source` cũng trỏ đến object/array đã bị mutate, không còn snapshot thực sự của danh sách trước. Luôn dùng cập nhật bất biến:

```ts
courses.update(items => items.filter(item => item.id !== 'B'));
```

Điều này đặc biệt quan trọng nếu chính sách chọn mục hàng xóm cần **`previous.source`** để tìm vị trí cũ.

### 10.7. Custom equality chặn thay đổi danh sách

Nếu tạo `courses` với comparator chỉ so sánh `length`, xóa B rồi thêm D có thể làm số phần tử không đổi và bị coi là “bằng nhau”, khiến linkedSignal không thấy B đã biến mất. Tránh đặt equality quá lỏng ở **nguồn dữ liệu gốc**; mặc định `Object.is` cùng immutable update thường dễ dự đoán hơn.

## 11. Khác biệt với RxJS và NgRx: đừng nhân bản hai nguồn chân lý

`linkedSignal` là state đồng bộ có thể ghi theo ngữ cảnh nguồn. RxJS Observable là **luồng thông báo**; NgRx Store thường giữ state ứng dụng và có selector/reducer/action để quản lý cập nhật.

### Signals và RxJS

```text
FormControl.valueChanges (Observable)
      │
      ▼
   switchMap → HTTP (Observable, hủy request cũ)
      │
      ▼
   courses.set(items) (Signal snapshot)
      │
      ▼
   linkedSignal(selectedId) (giữ hoặc chọn lại hợp lệ)
      │
      ▼
   computed(selectedCourse) → template
```

Một lỗi thiết kế là tạo **hai subscription riêng** cùng cập nhật `selectedId`: một `effect` khi `courses` đổi và một `linkedSignal` cùng mục đích. Điều này nhân đôi nguồn quyền ghi, tạo race hoặc khiến một cập nhật đè cập nhật khác. Nếu lựa chọn được xác định bởi chính sách rõ ràng từ danh sách và ý định chọn tay, **một `linkedSignal` là đủ**.

### NgRx Store

Nếu lựa chọn là state chung toàn ứng dụng, được lưu trong URL, backend hoặc NgRx Store, hãy xác định **nguồn chân lý** rõ ràng. Ví dụ reducer có thể xử lý `coursesLoaded` và điều chỉnh `selectedId`:

```ts
interface CatalogState {
  readonly courses: readonly Course[];
  readonly selectedId: string | null;
}

function applyLoadedCourses(
  previous: CatalogState,
  nextCourses: readonly Course[],
): CatalogState {
  return {
    ...previous,
    courses: nextCourses,
    selectedId: chooseValidId(nextCourses, previous.selectedId),
  };
}
```

Đây là **hàm reducer thuần minh họa**, không phải một reducer NgRx đầy đủ. Nếu `selectedId` đã thuộc Store và được cập nhật bằng action, component thường nên đọc selector hoặc Signal từ Store thay vì tạo thêm `linkedSignal` writable thứ hai rồi đồng bộ hai chiều bằng effect.

`linkedSignal` đặc biệt phù hợp với **local UI selection** chịu ràng buộc bởi một Signal nguồn trong component/facade. Còn với trạng thái ứng dụng cần đồng bộ nhiều nơi, reducer/action có thể là nơi phù hợp hơn để bảo toàn invariant.

### Không đếm sự kiện bằng giá trị lựa chọn

Nếu người dùng chọn B hai lần, `selectedId` vẫn là `'B'`. Một Signal chỉ biểu diễn **giá trị lựa chọn hiện tại**, không cam kết phát thông báo riêng cho mỗi click. Nếu nghiệp vụ cần analytics cho từng lần click, dùng event stream/action và logging theo sự kiện, không dựa vào việc Signal đổi giá trị.

## 12. Kiểm thử quy tắc cơ bản bằng tín hiệu đồng bộ

Hàm `linkedSignal` cho phép kiểm thử trực tiếp ở lớp logic, không cần HTTP. Nên đọc kết quả **sau từng thao tác** để quan sát rõ chuỗi lựa chọn.

### 12.1. Khởi tạo, chọn thủ công, giữ, xóa và rỗng

```ts
import { linkedSignal, signal } from '@angular/core';

interface Course {
  readonly id: string;
  readonly title: string;
}

const A: Course = { id: 'A', title: 'Angular' };
const B: Course = { id: 'B', title: 'RxJS' };
const C: Course = { id: 'C', title: 'NgRx' };

function createPicker(initial: readonly Course[]) {
  const courses = signal<readonly Course[]>(initial);

  const selectedId = linkedSignal<readonly Course[], string | null>({
    source: courses,
    computation: (items, previous) =>
      chooseValidId(items, previous?.value),
  });

  return { courses, selectedId };
}

describe('linkedSignal selection', () => {
  it('chọn mục đầu và giữ lựa chọn tay khi vẫn hợp lệ', () => {
    const { courses, selectedId } = createPicker([A, B, C]);

    expect(selectedId()).toBe('A');

    selectedId.set('B');
    expect(selectedId()).toBe('B');

    courses.set([
      { id: 'A', title: 'Angular mới' },
      { id: 'B', title: 'RxJS mới' },
      { id: 'C', title: 'NgRx mới' },
    ]);

    expect(selectedId()).toBe('B');
  });

  it('xóa mục đang chọn thì fallback về mục đầu', () => {
    const { courses, selectedId } = createPicker([A, B, C]);

    selectedId.set('B');
    courses.set([A, C]);

    expect(selectedId()).toBe('A');
  });

  it('xóa mục không được chọn thì giữ nguyên lựa chọn', () => {
    const { courses, selectedId } = createPicker([A, B, C]);

    selectedId.set('C');
    courses.set([B, C]);

    expect(selectedId()).toBe('C');
  });

  it('danh sách rỗng → null; có dữ liệu lại → mục đầu', () => {
    const { courses, selectedId } = createPicker([A]);

    courses.set([]);
    expect(selectedId()).toBeNull();

    courses.set([B, C]);
    expect(selectedId()).toBe('B');
  });
});
```

`chooseValidId` là hàm thuần đã định nghĩa ở phần 4. Trong dự án thật, import nó từ module dùng chung cho bài test, hoặc khai báo trong cùng file kiểm thử để ví dụ tự chạy được.

### 12.2. Kiểm thử bất biến với mọi chuỗi xóa

Ngoài các ca cụ thể, cần khẳng định invariant:

```ts
it('không bao giờ giữ ID không tồn tại sau mỗi lần xóa', () => {
  const { courses, selectedId } = createPicker([A, B, C]);

  selectedId.set('B');

  for (const removedId of ['A', 'B', 'C']) {
    courses.update(items => items.filter(item => item.id !== removedId));

    const id = selectedId();
    const items = courses();

    if (items.length === 0) {
      expect(id).toBeNull();
    } else {
      expect(items.some(item => item.id === id)).toBeTrue();
    }
  }
});
```

Ca này đặc biệt hữu ích nếu có nhiều đường xóa (nút UI, API xóa thành công, cập nhật WebSocket): mỗi đường đều phải đưa dữ liệu qua cùng một nguồn Signal với immutable update.

## 13. Kiểm thử `previous.source`: mục hàng xóm và cập nhật thứ tự

Để kiểm thử lựa chọn theo vị trí cũ, thay hàm tính bằng `chooseByOldPosition`:

```ts
const courses = signal<readonly Course[]>([A, B, C, {
  id: 'D', title: 'Signals',
}]);

const selectedId = linkedSignal<readonly Course[], string | null>({
  source: courses,
  computation: (items, previous) =>
    chooseByOldPosition(items, previous),
});

expect(selectedId()).toBe('A');

selectedId.set('C');
courses.set([A, B, { id: 'D', title: 'Signals' }]);

expect(selectedId()).toBe('D'); // Mục cùng index với C cũ.
```

Bổ sung test xóa mục cuối:

```ts
selectedId.set('D');
courses.set([A, B]);

expect(selectedId()).toBe('B'); // Vị trí cũ vượt giới hạn mới.
```

**Cẩn thận về thứ tự thao tác trong bài test:** sau khi đã xóa C, danh sách ở đây là `[A,B,D]`; xóa D dẫn đến `[A,B]`, nên kết quả B là đúng. Nếu test dựa trên một snapshot cũ khác, cần khởi tạo lại `courses`/`selectedId` cho ca riêng để tránh phụ thuộc giữa các bài test.

### Kiểm thử khi API reorder

```ts
const courses = signal<readonly Course[]>([A, B, C]);

const selectedId = linkedSignal<readonly Course[], string | null>({
  source: courses,
  computation: (items, previous) =>
    chooseValidId(items, previous?.value),
});

selectedId.set('B');
courses.set([C, B, A]);

expect(selectedId()).toBe('B');
```

Đây là bằng chứng rằng ID, không phải chỉ số, là định danh lựa chọn. Nếu chọn mục theo `previous.source`, kiểm thử thêm trường hợp reorder và xóa cùng lúc để bảo đảm chính sách của bạn vẫn đúng như được mô tả.

## 14. Kiểm thử Angular: click, xóa, API và cancellation

Các test thuần khẳng định thuật toán. Kiểm thử Angular kiểm tra thêm binding, quyền ghi và lifecycle.

### 14.1. Test UI bằng `TestBed`

Một kịch bản kiểm thử cho `CoursePickerComponent` ở phần 8:

1. Tạo component bằng `TestBed.createComponent(CoursePickerComponent)` và chạy `fixture.detectChanges()`.
2. Xác nhận UI hiển thị **“Đang xem: Angular căn bản”**.
3. Click nút chọn B, chạy change detection và xác nhận **“Đang xem: RxJS thực hành”**.
4. Click nút xóa A, xác nhận lựa chọn B **vẫn được giữ**.
5. Click nút xóa B, xác nhận UI chọn lại **NgRx State**.
6. Click nút xóa C, xác nhận thông báo **chưa có mục hợp lệ**.
7. Xác nhận không có lỗi template hoặc tham chiếu `undefined` khi danh sách rỗng.

Với unit test thao tác trực tiếp, có thể gọi `component.selectCourse('B')` rồi `component.removeCourse('B')`; nhưng test click thực chứng minh template gọi đúng command.

### 14.2. Test hủy HTTP cũ bằng `HttpTestingController`

Với `RemoteCoursePickerComponent` ở phần 9, có thể sử dụng:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

// Trong TestBed.configureTestingModule:
providers: [provideHttpClient(), provideHttpClientTesting()]
```

Kịch bản:

1. Tạo component; request ban đầu cho query `''` có thể được kích hoạt bởi `startWith`.
2. Gửi `requestA.flush([{id:'A', title:'Angular'}, {id:'B', title:'RxJS'}])`.
3. Chọn B và xác nhận `selectedId() === 'B'`.
4. Phát query mới `'signals'`; lấy `requestB` và xác nhận API bắt đầu.
5. Trước khi `requestB` hoàn thành, phát query khác `'ngrx'`; lấy `requestC`, assert **`requestB.cancelled === true`** vì `switchMap` đã hủy request B.
6. `requestC.flush([{id:'A', title:'Angular'}])`; xác nhận B không còn trong danh sách và `selectedId()` fallback về A.
7. Gửi một lỗi HTTP ở lượt sau; xác nhận UI hiển thị lỗi nhưng **giữ danh sách gần nhất**, nên không mất lựa chọn chỉ vì request lỗi.
8. Hủy component và kiểm tra request đang chờ được hủy, không có cập nhật muộn.

Kiểm thử này xác nhận hai invariant độc lập:

- **Dữ liệu/lựa chọn:** linkedSignal chỉ trả ID hợp lệ sau thay đổi danh sách.
- **Vòng đời:** RxJS `switchMap` và `takeUntilDestroyed` dọn request cũ; state không bị cập nhật bởi kết quả hết hạn.

**Lưu ý:** hủy đăng ký HTTP ở phía client không bảo đảm máy chủ hoàn tác các thao tác đã thực hiện. Đừng dùng linkedSignal để giải quyết bài toán idempotency của API.

## 15. Lỗi thường gặp và cách xử lý

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| `selectedId = signal(firstId)` tách rời danh sách | Giữ ID đã bị xóa | `linkedSignal` ràng buộc lựa chọn với danh sách |
| `computed(() => courses()[0]?.id)` cho lựa chọn có thể click | Không thể chọn thủ công | Dùng `linkedSignal` hoặc state lựa chọn có command |
| `linkedSignal(() => courses()[0]?.id)` khi cần giữ lựa chọn cũ | Mất lựa chọn sau mọi lần nguồn đổi | Dạng `{ source, computation }` với `previous?.value` |
| Dùng `previous.value` ngay lần tính đầu | `previous` có thể `undefined` | Dùng optional chaining và fallback |
| So sánh object bằng `===` sau HTTP | Object mới cùng ID bị coi là mục khác | Dùng ID ổn định để nhận diện |
| Giữ `previous.value` object cũ | Có thể hiển thị tiêu đề/giá cũ | Lấy object tương ứng từ danh sách **mới** |
| Chọn fallback khi danh sách `loading` bị set `[]` | Mất lựa chọn dù dữ liệu chỉ tạm chờ | Tách loading khỏi snapshot danh sách đã tải |
| Dùng `previous.source` sau mutation tại chỗ | Danh sách “trước” đã bị sửa, sai vị trí | Immutable update bằng `set`/`update` |
| Chọn mục theo index mà không xét reorder | Chọn nhầm mục khác | Dùng ID làm định danh, chỉ dùng index cho chính sách fallback |
| Cho component khác `.set` ID bất kỳ | Có thể tạo lựa chọn không hợp lệ | `asReadonly()` và command kiểm tra ID |
| Dùng `effect` để tự sửa Signal được đọc trong effect | Dễ tạo vòng lặp/race và state trung gian | Đưa quy tắc vào `linkedSignal` thuần |
| Đặt comparator ở source chỉ xét số mục | Không nhận ra ID đã xóa khi độ dài bằng nhau | Dùng equality đúng ngữ nghĩa và immutable state |
| Dùng selection local trong khi Store/URL mới là nguồn chân lý | Hai state khác nhau có thể lệch | Đặt logic chọn lại ở reducer/facade chủ sở hữu |
| Test chỉ kiểm tra kết quả `selectedCourse()` sau một click | Không chứng minh fallback và cancellation | Test xóa mục, rỗng, reorder và HTTP unsubscribe |

### Quy tắc thực hành

- Chọn **một owner** cho danh sách hợp lệ, **một owner** cho trạng thái lựa chọn.
- Xác định rõ lựa chọn có bắt buộc không và fallback về **mục đầu**, **hàng xóm**, hay `null`.
- Dùng `linkedSignal<S,D>` với `previous?.value` để giữ lựa chọn người dùng.
- Chỉ dùng `previous?.source` khi chính sách fallback thực sự cần dữ liệu nguồn trước đó.
- So sánh theo **ID ổn định**, không so object HTTP bằng tham chiếu.
- Cập nhật danh sách bất biến, tránh mutation làm sai snapshot cũ.
- Không xem `loading/error` là danh sách rỗng nếu điều đó không đúng nghiệp vụ.
- Đọc chi tiết bằng `computed` từ **snapshot mới và ID**.
- Gắn RxJS HTTP với `switchMap`, `catchError` và `takeUntilDestroyed` theo đúng vòng đời.
- Kiểm thử cả tính đúng lựa chọn và teardown của request cũ.

## 16. Bài tập thực hành: chọn lại mục mặc định khi xóa khóa học

Một ứng dụng học tập có danh sách khóa học ban đầu:

```ts
const initialCourses = [
  { id: 'A', title: 'Angular' },
  { id: 'B', title: 'RxJS' },
  { id: 'C', title: 'NgRx' },
  { id: 'D', title: 'Signals' },
];
```

Người dùng chọn **C**. Sau đó xảy ra các tình huống **độc lập** (khởi tạo lại từ danh sách và lựa chọn ban đầu cho từng tình huống):

| Tình huống | Danh sách mới | Câu hỏi |
| --- | --- | --- |
| 1 | A, B, C, D (object được tạo lại) | Có nên giữ C? |
| 2 | A, B, D | Nếu fallback là **mục đầu**, chọn gì? |
| 3 | A, B, D | Nếu fallback là **vị trí cũ**, chọn gì? |
| 4 | D, B, A | Nếu fallback là **hàng xóm cũ còn tồn tại**, chọn gì? |
| 5 | Rỗng | Giá trị lựa chọn nên là gì? |
| 6 | A, B, C, D nhưng C đổi tiêu đề | Có nên reset lựa chọn không? |
| 7 | Không có response, chỉ bắt đầu loading | Có nên xóa danh sách và lựa chọn ngay? |

**Yêu cầu:**

1. Viết `linkedSignal<readonly Course[], string | null>` dùng `previous?.value` để giữ C khi C còn hợp lệ, nếu không thì chọn mục đầu.
2. Viết hàm fallback dùng `previous?.source` để chọn mục ở **vị trí cũ**.
3. Nêu điều kiện khi hai chính sách cho kết quả khác nhau.
4. Giải thích vì sao để state `selectedId = 'C'` sau khi C bị xóa là một trạng thái không hợp lệ trong bài toán này.
5. Viết unit test khởi tạo, chọn tay, xóa mục đang chọn và danh sách rỗng.
6. Viết test dùng một danh sách object **được API tạo lại** nhưng giữ cùng ID để bảo đảm không mất lựa chọn.
7. Mô tả thiết kế HTTP với `switchMap` để response truy vấn cũ không được phép ghi đè snapshot mới.
8. Nếu toàn bộ state đang nằm trong NgRx Store, nên đặt chính sách sửa `selectedId` ở đâu để tránh hai nguồn chân lý?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `computation: (items, previous) => chooseValidId(items, previous?.value)`.
2. Dùng `previous.source.findIndex(item => item.id === previous.value)`; sau khi mục cũ bị xóa, chọn `items[Math.min(oldIndex, items.length - 1)]?.id ?? null`.
3. Khi xóa C khỏi `[A,B,C,D]`, mặc định đầu chọn **A**, chính sách vị trí cũ chọn **D**.
4. Vì C không còn nằm trong tập mục hợp lệ; `selectedCourse()` sẽ `null` dù danh sách vẫn còn mục khác.
5. Test các chuyển đổi A → C (chọn tay), C còn hợp lệ → C, C bị xóa → A hoặc D theo chính sách, danh sách rỗng → `null`.
6. So sánh **ID**, không dùng tham chiếu object. Khi C vẫn còn dù object mới, giữ C.
7. `query$.pipe(switchMap(query => http.get(...)), takeUntilDestroyed(...))`; chỉ phản hồi hợp lệ đang hoạt động mới gọi `courses.set`.
8. Đặt quy tắc trong reducer/feature owner hoặc facade sở hữu state, không tạo linkedSignal writable thứ hai tự đồng bộ hai chiều với Store.

</details>

## Ghi nhớ

`linkedSignal` thích hợp khi một giá trị **phải phụ thuộc nguồn** nhưng người dùng vẫn được **ghi lựa chọn thủ công**. Với dạng `{ source, computation }`, `previous.value` cung cấp lựa chọn trước và `previous.source` cung cấp snapshot danh sách trước. Khi danh sách mới xuất hiện, hãy **giữ ID cũ nếu còn hợp lệ**; nếu không, chọn fallback theo chính sách sản phẩm — mục đầu, mục hàng xóm hoặc `null`. Dùng ID ổn định, immutable update, tách loading/error khỏi việc xóa thật dữ liệu và kiểm thử cả khi mục bị xóa, danh sách rỗng, object được tạo lại và HTTP bị hủy. Khi kết hợp Angular Signals với RxJS hay NgRx, mỗi cơ chế nên giữ đúng một vai trò: **RxJS quản lý luồng bất đồng bộ, linkedSignal bảo toàn lựa chọn phụ thuộc, computed dẫn xuất chi tiết, và Store/command bảo vệ ranh giới quyền ghi**.

## Tham khảo chính thức

- [Angular: Dependent state with linkedSignal](https://angular.dev/guide/signals/linked-signal) — hướng dẫn về `source`, `computation`, `previous.value` và `previous.source`.
- [Angular: API linkedSignal](https://angular.dev/api/core/linkedSignal) — kiểu hàm, generic `<S, D>`, `equal` và kết quả `WritableSignal`.
- [Angular: Signals overview](https://angular.dev/guide/signals) — sự khác nhau giữa writable Signal và computed Signal.
