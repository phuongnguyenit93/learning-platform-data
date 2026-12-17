# Kiểm thử linkedSignal khi giữ, xóa và thay thế mục đang chọn

Một màn hình Angular cho người dùng chọn **nhiệm vụ đang xem** từ danh sách. Người dùng chọn nhiệm vụ B, rồi hệ thống nhận một bản danh sách mới từ HTTP, một thao tác thêm/xóa nhiệm vụ hoặc một bản ghi B đã được cập nhật. Kỳ vọng có vẻ đơn giản: **B vẫn được chọn nếu B còn tồn tại; nếu B bị xóa thì chọn một fallback hợp lệ; nếu B được thay bằng object mới cùng ID thì hiển thị dữ liệu mới chứ không giữ object cũ**. Nhưng một implementation dùng `computed(() => items()[0])` sẽ làm mất lựa chọn thủ công, còn một `signal(selectedItemObject)` tách rời danh sách có thể giữ object đã bị xóa hoặc không còn đồng bộ với bản server mới.

`linkedSignal` của Angular giúp biểu diễn trạng thái **vừa được phép sửa, vừa có quan hệ với nguồn dữ liệu khác**. Điểm quan trọng nhất khi kiểm thử không phải chỉ xem `selectedId()` có giá trị, mà là chứng minh ba điều kiện: **giữ đúng lựa chọn**, **không tham chiếu một mục đã biến mất**, và **áp dụng chính sách thay thế được công bố** khi nguồn danh sách thay đổi.

Bài thuộc chương **Kiểm thử Signals**, chủ đề trực tiếp **“Kiểm thử linkedSignal khi giữ, xóa và thay thế mục đang chọn”**, trong mô-đun **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chúng ta đi từ mô hình Signals thuần đến Jasmine/TestBed, rồi kiểm tra dữ liệu bất đồng bộ và ranh giới phiên người dùng.

Sau khi học, bạn có thể:

- Giải thích khác biệt giữa `signal`, `computed` và `linkedSignal` trong UI có **selection**.
- Dùng `linkedSignal({ source, computation })` và `previous.value` để giữ mục đã chọn khi nguồn thay đổi.
- Xác định chính sách khi **mục đang chọn còn tồn tại, bị xóa, được thay bằng object cùng ID hoặc bị đổi sang ID khác**.
- Kiểm thử **danh sách trống**, khôi phục dữ liệu, thay thứ tự, thêm mục, xóa mục khác và duplicate ID.
- Tách **selected ID** khỏi **selected object** để không hiển thị bản ghi lỗi thời.
- Viết unit tests kiểm tra Signal **đồng bộ khi được đọc**, không dùng timer vô cớ.
- Viết Angular component tests kiểm tra DOM, thao tác click và thay đổi nguồn danh sách.
- Phân biệt kết quả linkedSignal đúng với **response HTTP cũ** hoặc **dữ liệu thuộc tenant/phiên khác**.
- Tạo bộ test bàn giao có khả năng phát hiện cả regression “reset quá mức” và regression “giữ lựa chọn đã mất”.

## 1. Bài toán: có quyền chọn thủ công nhưng phụ thuộc danh sách

Dữ liệu đầu:

~~~typescript
interface TaskOption {
  readonly id: string;
  readonly title: string;
}

const initialOptions: readonly TaskOption[] = [
  { id: 'A', title: 'Thiết kế màn hình' },
  { id: 'B', title: 'Tạo API' },
  { id: 'C', title: 'Viết kiểm thử' },
];
~~~

Ban đầu chọn A. Người dùng chọn B. Khi danh sách đổi, hành vi mong muốn là:

| Biến cố | Danh sách sau biến cố | Lựa chọn sau biến cố |
|---|---|---|
| Khởi tạo | A, B, C | A (fallback mặc định) |
| Người dùng chọn B | A, B, C | B |
| Thêm D | A, B, C, D | **Giữ B** |
| Đổi thứ tự thành C, B, A, D | C, B, A, D | **Giữ B** |
| Đổi tiêu đề B thành “Tạo API v2”, giữ ID B | C, B', A, D | **Giữ ID B**, hiển thị tiêu đề B' |
| Xóa C, không phải mục chọn | B, A, D | **Giữ B** |
| Xóa B, mục đang chọn | A, D | Chọn **A** theo chính sách fallback |
| Xóa tất cả | Danh sách trống | `null` |
| Có dữ liệu trở lại X, Y | X, Y | X |
| Thay B bằng X khác ID và không có mapping nghiệp vụ | A, X, C | Fallback A nếu trước đó chọn B |

Bảng này chính là **test oracle**: sau mỗi thao tác, biết rõ expected state để khẳng định chứ không đoán.

### “Giữ, xóa, thay thế” đang nói về cái gì?

Cần phân biệt ít nhất bốn hành vi:

1. **Giữ selection:** ID được chọn vẫn có trong danh sách mới, nên giữ nguyên.
2. **Xóa item khác:** không liên quan đến lựa chọn, nên không reset.
3. **Xóa item đang chọn:** ID không còn, nên chọn một ID hợp lệ hoặc `null`.
4. **Thay thế:** nếu object mới **cùng ID**, đó là cập nhật dữ liệu của cùng thực thể; nếu **khác ID**, đó là một thực thể mới, có thể cần mapping hoặc fallback theo nghiệp vụ.

**Không được dùng object reference làm identity** nếu backend thường trả bản ghi mới từ GET/NgRx EntityAdapter: cùng `id` có thể xuất hiện dưới reference object mới.

## 2. Vì sao signal và computed đơn thuần dễ làm sai selection?

### 2.1. Chỉ dùng computed thì không cho phép chọn thủ công

~~~typescript
import { computed, signal } from '@angular/core';

const options = signal<readonly TaskOption[]>(initialOptions);

const selected = computed(() => options()[0] ?? null);

// selected.set('B'); // Lỗi: computed không phải WritableSignal.
~~~

`computed` phù hợp cho **derived state chỉ đọc**. Nếu ý nghĩa của selection cho phép người dùng thay đổi, nó không thể chỉ bằng `computed(() => options()[0])`.

### 2.2. Hai WritableSignals độc lập tạo stale selection

~~~typescript
const options = signal<readonly TaskOption[]>(initialOptions);
const selectedId = signal<string | null>('B');

options.set([
  { id: 'A', title: 'Thiết kế màn hình' },
  { id: 'C', title: 'Viết kiểm thử' },
]);

console.log(selectedId()); // "B" — nhưng B đã bị xóa.
~~~

Một WritableSignal không tự biết danh sách nguồn đã bỏ B. Nếu chỉ dùng hai WritableSignals, cần **một reducer/method** bảo đảm invariant sau mọi thao tác thay danh sách; càng nhiều entry points càng dễ quên.

### 2.3. Effect dùng để đồng bộ hai WritableSignals có thể thừa

~~~typescript
// Anti-pattern khi chỉ muốn bảo toàn selection:
effect(() => {
  const current = options();
  const id = selectedId();

  if (!current.some((item) => item.id === id)) {
    selectedId.set(current[0]?.id ?? null);
  }
});
~~~

`effect` chạy theo lịch của Angular và không phải lựa chọn mặc định để truyền state giữa các Signals. Tình huống trên có thể dẫn tới khoảng thời gian quan sát state không nhất quán và khó kiểm thử timing, nhất là khi có những effects khác tương tác với selection. **`linkedSignal` mô hình hóa trực tiếp dependency + khả năng sửa** mà không cần effect đồng bộ thủ công. Dùng effect cho tác động với hệ thống ngoài khi thật sự cần, không để “vá” derived state.

## 3. linkedSignal: một WritableSignal có tính toán lại từ source

API khái niệm:

~~~typescript
import {
  linkedSignal,
  signal,
} from '@angular/core';

const options = signal<readonly TaskOption[]>(initialOptions);

// Dạng ngắn: luôn trở lại phần tử đầu mỗi khi nguồn thay đổi.
const firstOption = linkedSignal(() => options()[0] ?? null);

firstOption.set(options()[1]);
console.log(firstOption()?.id); // B.

options.set([
  { id: 'X', title: 'Xây tài liệu' },
  { id: 'Y', title: 'Bảo trì hệ thống' },
]);

console.log(firstOption()?.id); // X theo phép tính mới.
~~~

Dạng `linkedSignal(() => ...)` dùng tốt nếu **chính sách mong muốn là reset theo source**. Nhưng nếu người dùng chọn B và danh sách mới vẫn có B, reset về phần tử đầu có thể là bug UX.

Để **giữ lựa chọn hợp lệ**, dùng dạng với `source` và `computation`:

~~~typescript
import {
  linkedSignal,
  signal,
} from '@angular/core';

const items = signal<readonly TaskOption[]>(initialOptions);

const selectedId = linkedSignal<
  readonly TaskOption[],
  string | null
>({
  source: items,
  computation: (currentItems, previous) => {
    const previousId = previous?.value ?? null;

    if (
      previousId !== null
      && currentItems.some((item) => item.id === previousId)
    ) {
      return previousId;
    }

    return currentItems[0]?.id ?? null;
  },
});

selectedId.set('B'); // Người dùng chọn B.
items.set([...items(), { id: 'D', title: 'Triển khai' }]);

console.log(selectedId()); // B, vì B vẫn có trong source.
~~~

**Chú ý chữ `previous`:** Angular cung cấp snapshot có `value` trước lần tính lại (và `source` trước đó) để phép tính mới có thể xét lựa chọn đã được chỉnh bằng `set()`. Đây là một **chính sách chuyển trạng thái có ngữ cảnh**, không chỉ lấy item đầu.

### 3.1. Có cần kiểm tra source đã thay gì?

Ví dụ trên chỉ cần biết danh sách hiện tại chứa ID cũ hay không; không cần tự so mọi object với `previous.source`. Với bài toán đổi workspace/tenant, `previous.source` có thể giúp xác định source scope trước để **không giữ ID trùng giữa hai phiên**, được trình bày ở mục 15.

### 3.2. linkedSignal không tải HTTP hoặc tự ngăn stale response

`linkedSignal` phản ứng khi **Signal source** đổi; nó không tự biết HTTP callback nào là cũ và không tự unsubscribe request. Nếu request A trả muộn và cập nhật `items` trong lúc app đang hiển thị tenant B, linkedSignal có thể “giữ lựa chọn hợp lệ” theo danh sách **sai**. Cần request identity và scope guard ở nơi dữ liệu được đưa vào Signal (mục 16).

## 4. Định nghĩa invariant trước khi viết test

Một selection hợp lệ cần thỏa các điều kiện:

~~~text
Invariant S1:
  Nếu items.length === 0, selectedId === null.

Invariant S2:
  Nếu items.length > 0, selectedId thuộc tập ID của items.
  (Giả định mọi thao tác select đều đi qua API kiểm tra hợp lệ.)

Invariant S3:
  Nếu ID trước vẫn tồn tại khi items đổi,
  giữ chính ID đó.

Invariant S4:
  Nếu ID trước biến mất và items không trống,
  chọn fallback = items[0].id (chính sách bài này).

Invariant S5:
  selectedItem luôn đọc object hiện tại trong items
  theo selectedId, không giữ reference object cũ.

Invariant S6:
  Thao tác source của phiên A không được xuất hiện
  trong phiên B; ID trùng chưa đủ để giữ selection khác scope.
~~~

Invariant S3 và S4 có thể thay đổi theo domain. Ví dụ dropdown quốc gia có thể chọn lại `null` khi mục cũ mất, không chọn đầu tiên; một bảng công việc có thể chọn **mục kế tiếp gần vị trí cũ**. Quan trọng là **công bố policy và test theo policy**, không giả định Angular có một fallback tiêu chuẩn cho mọi ứng dụng.

### 4.1. Phân biệt null, undefined và ID không hợp lệ

- `null`: **không có item được chọn** theo contract bài này.
- `undefined`: có thể được dùng ở tầng API/input chưa tải; không tự đồng nhất với một ID hợp lệ.
- ID không có trong `items`: nếu được gán thủ công qua `selectedId.set('missing')`, có thể gây trạng thái bất hợp lệ **cho đến lần source đổi tiếp theo**. Vì vậy UI nên gọi method `select(id)` có validation, thay vì công khai writable signal cho mọi nơi viết tùy ý.
- Mảng trống: `items[0]?.id ?? null` cho kết quả null, không `selectedId='A'` lỗi thời.

### 4.2. Bất biến danh sách và uniqueness

Mô hình này giả định **mỗi item ID là duy nhất trong một scope**. Nếu có hai object cùng `id='B'`, `selectedId='B'` vẫn là một giá trị nhưng `selectedItem` có thể chọn object đầu tiên một cách bất định theo thứ tự array. Với dữ liệu API, nên kiểm tra uniqueness ở boundary.

## 5. Mô hình đầy đủ, tự chứa để kiểm thử

Ta tạo một factory thuần dùng Angular Signals. Nó không phụ thuộc DOM, Router hay backend; vì vậy có thể test hành vi Selection bằng Jasmine mà **không cần dựng TestBed**. Trong ứng dụng thực, có thể đặt model vào component, service theo scope hoặc SignalStore feature tùy ai sở hữu trạng thái.

~~~typescript
// task-selection.model.ts
import {
  computed,
  linkedSignal,
  signal,
} from '@angular/core';

export interface TaskOption {
  readonly id: string;
  readonly title: string;
}

export const INITIAL_TASKS: readonly TaskOption[] = [
  { id: 'A', title: 'Thiết kế màn hình' },
  { id: 'B', title: 'Tạo API' },
  { id: 'C', title: 'Viết kiểm thử' },
];

function assertUniqueIds(items: readonly TaskOption[]): void {
  const ids = new Set(items.map((item) => item.id));

  if (ids.size !== items.length) {
    throw new Error('Danh sách có ID trùng lặp.');
  }
}

export function createTaskSelectionModel(
  initialItems: readonly TaskOption[],
) {
  assertUniqueIds(initialItems);

  // Snapshot mới của danh sách luôn dùng array reference mới.
  const items = signal<readonly TaskOption[]>([...initialItems]);

  const selectedId = linkedSignal<
    readonly TaskOption[],
    string | null
  >({
    source: items,
    computation: (currentItems, previous) => {
      const previousId = previous?.value ?? null;

      if (
        previousId !== null
        && currentItems.some((item) => item.id === previousId)
      ) {
        return previousId;
      }

      return currentItems[0]?.id ?? null;
    },
  });

  // Không giữ object tách rời; luôn join từ source hiện tại.
  const selectedItem = computed<TaskOption | null>(() =>
    items().find((item) => item.id === selectedId()) ?? null
  );

  function setItems(next: readonly TaskOption[]): void {
    assertUniqueIds(next);
    items.set([...next]);
  }

  function select(id: string): boolean {
    if (!items().some((item) => item.id === id)) {
      return false;
    }

    selectedId.set(id);
    return true;
  }

  function replaceItem(
    oldId: string,
    replacement: TaskOption,
    transferSelection = false,
  ): boolean {
    const before = items();

    if (!before.some((item) => item.id === oldId)) {
      return false;
    }

    const replacingSelected = selectedId() === oldId;
    const next = before.map((item) =>
      item.id === oldId ? replacement : item
    );

    assertUniqueIds(next);
    items.set(next);

    // Chỉ chuyển lựa chọn sang ID mới khi có intent rõ.
    // Nếu không transfer: linkedSignal tự giữ hoặc fallback.
    if (transferSelection && replacingSelected) {
      selectedId.set(replacement.id);
    }

    return true;
  }

  return {
    items: items.asReadonly(),
    selectedId: selectedId.asReadonly(),
    selectedItem,
    select,
    setItems,
    replaceItem,
  };
}

export type TaskSelectionModel =
  ReturnType<typeof createTaskSelectionModel>;
~~~

**Tại sao API công khai `items` và `selectedId` dưới dạng readonly?**

- Consumer/template có thể đọc Signals, nhưng không thể gọi `model.selectedId.set('missing')` để phá invariant.
- Mọi thay đổi danh sách đi qua `setItems` để kiểm tra duplicate ID và tạo array mới.
- Mọi lựa chọn thủ công đi qua `select` để kiểm tra ID đang tồn tại.
- `replaceItem` mô tả rõ hai nghĩa của “thay thế”: **giữ identity cùng ID** hoặc **chuyển identity bằng intent có chủ đích**.

**Lưu ý:** `asReadonly()` bảo vệ API ghi của Signal, **không deep-freeze các object/array bên trong**. Không mutate `model.items()[0].title` hoặc `model.items().push(...)`; dùng source update bất biến. Nếu payload đến từ HTTP, nên validate schema và scope ở data boundary trước khi gọi `setItems`.

### 5.1. Phân tích policy trong replaceItem

Giả sử B đang được chọn.

- `replaceItem('B', {id:'B', title:'Tạo API v2'})`: ID không đổi, selectedId vẫn B; selectedItem trỏ đến object mới.
- `replaceItem('B', {id:'X', title:'Dịch vụ mới'})`: không chuyển lựa chọn, B biến mất nên fallback về item đầu A.
- `replaceItem('B', {id:'X', title:'Dịch vụ mới'}, true)`: domain tuyên bố X là thực thể kế thừa ý định chọn B, nên chuyển selection sang X.

Tùy nghiệp vụ, `transferSelection=true` có thể **không phù hợp**: khi B bị xóa và X là một nhiệm vụ hoàn toàn khác, tự chuyển từ B sang X chỉ vì X thay vị trí B có thể làm người dùng thao tác nhầm.

## 6. Tại sao nên lưu selectedId thay vì selectedItem object?

Ví dụ server trả object B mới sau mỗi lần GET:

~~~typescript
const b1 = { id: 'B', title: 'Tạo API' };
const b2 = { id: 'B', title: 'Tạo API v2' };

console.log(b1 === b2);      // false
console.log(b1.id === b2.id); // true
~~~

Nếu selection giữ `b1` bằng reference, sau khi cập nhật source thành `b2` có thể:

- Mất lựa chọn vì `items.includes(b1)` trả false.
- Vẫn “chọn B” nhưng UI hiển thị title cũ từ object b1.
- Gửi lệnh dựa trên version/metadata cũ nếu selected object còn được dùng làm payload.

Khi selection giữ **ID B** và selectedItem là `computed` join trên danh sách mới:

~~~typescript
const model = createTaskSelectionModel(INITIAL_TASKS);

model.select('B');

const updatedB: TaskOption = {
  id: 'B',
  title: 'Tạo API v2',
};

model.setItems([
  INITIAL_TASKS[0],
  updatedB,
  INITIAL_TASKS[2],
]);

console.log(model.selectedId());           // B
console.log(model.selectedItem() === updatedB); // true
~~~

Tách ID khỏi object giúp test rõ **identity** và **dữ liệu trình bày**. Không coi selectedItem object là một writable source song song với `items`.

## 7. Đặc điểm kiểm thử Signal: đồng bộ, lazy và dependency tracking

`signal.set`/`update` đánh dấu giá trị phụ thuộc cần tính lại, và khi test **đọc** `linkedSignal()` hoặc `computed()`, chúng trả kết quả mới theo dependency graph. Với **unit test trực tiếp** không có Angular template/effect, thường không cần `fakeAsync`, `tick` hoặc `fixture.detectChanges` để kiểm tra các giá trị đó.

~~~typescript
const model = createTaskSelectionModel(INITIAL_TASKS);

expect(model.selectedId()).toBe('A'); // Init.
model.select('B');
expect(model.selectedId()).toBe('B'); // Manual write.

model.setItems([
  { id: 'A', title: 'Thiết kế màn hình' },
  { id: 'C', title: 'Viết kiểm thử' },
]);

expect(model.selectedId()).toBe('A'); // Recomputed fallback.
~~~

**Tuy nhiên:** nếu một Angular component đọc Signals trong template, cần cho Angular thực hiện change detection khi kiểm tra DOM: `fixture.detectChanges()` hoặc `await fixture.whenStable()` theo cách test hiện tại đang tổ chức. Các `effect` được scheduling theo Angular runtime, **không được giả định chạy tức thì như đọc một computed Signal**. Tách unit logic khỏi DOM/effect timing sẽ làm test chính xác và ít flakiness hơn.

## 8. Chuẩn bị Jasmine unit tests cho một selection model

Các test dưới đây dùng factory ở mục 5, không cần TestBed vì chúng chỉ đọc/ghi Angular Signals thuần. Mỗi `beforeEach` tạo **một model mới** để test không chia sẻ lựa chọn của nhau.

~~~typescript
// task-selection.model.spec.ts
import {
  createTaskSelectionModel,
  INITIAL_TASKS,
  TaskOption,
  TaskSelectionModel,
} from './task-selection.model';

describe('Task selection linkedSignal', () => {
  let model: TaskSelectionModel;

  const A: TaskOption = {
    id: 'A',
    title: 'Thiết kế màn hình',
  };
  const B: TaskOption = {
    id: 'B',
    title: 'Tạo API',
  };
  const C: TaskOption = {
    id: 'C',
    title: 'Viết kiểm thử',
  };

  beforeEach(() => {
    model = createTaskSelectionModel(INITIAL_TASKS);
  });

  // Các test từ mục 9–12 được đặt trong describe này.
});
~~~

**Mỗi test phải xác định ít nhất một hậu điều kiện quan sát được** qua `selectedId()` hoặc `selectedItem()`. Với các ca thay object, nên assert **cùng reference của object mới** khi test mô hình giữ object của danh sách, thay vì chỉ assert chuỗi title rồi bỏ qua stale reference.

### 8.1. Tách arrange/act/assert

~~~typescript
it('ban đầu chọn phần tử đầu', () => {
  // Arrange đã thực hiện trong beforeEach.

  // Act: khởi tạo xong, chưa có thao tác chọn.
  const selected = model.selectedItem();

  // Assert: chính sách fallback.
  expect(model.selectedId()).toBe('A');
  expect(selected?.id).toBe('A');
  expect(selected?.title).toBe('Thiết kế màn hình');
});
~~~

Test trên cũng làm rõ rằng **trạng thái khởi tạo là A**, không phải `null` nếu danh sách ban đầu không rỗng. Ở một sản phẩm bắt buộc người dùng chọn thủ công, fallback ban đầu có thể là null; khi đó cần thay policy source và kỳ vọng test, không chấp nhận test pass bằng cách bỏ assertion này.

## 9. Nhóm test 1: Giữ mục chọn khi danh sách vẫn chứa ID đó

Đây là nhóm test ngăn regression “người dùng vừa chọn B nhưng bất kỳ refresh nào cũng đưa về A”.

### 9.1. Chọn thủ công, sau đó thêm một item

~~~typescript
it('giữ B khi thêm D vào danh sách', () => {
  expect(model.select('B')).toBeTrue();
  expect(model.selectedId()).toBe('B');

  model.setItems([
    A,
    B,
    C,
    { id: 'D', title: 'Triển khai' },
  ]);

  expect(model.selectedId()).toBe('B');
  expect(model.selectedItem()?.title).toBe('Tạo API');
});
~~~

`model.select('B')` không nên bị mất chỉ vì nguồn mảng đổi reference. Test này sẽ **fail** nếu vô tình đổi implementation thành `linkedSignal(() => items()[0]?.id ?? null)` vì kiểu đó reset về A mỗi lần source đổi.

### 9.2. Giữ B khi xóa C, không phải item đang chọn

~~~typescript
it('xóa item không liên quan không đổi lựa chọn B', () => {
  model.select('B');

  model.setItems([A, B]); // Xóa C.

  expect(model.selectedId()).toBe('B');
  expect(model.selectedItem()?.id).toBe('B');
});
~~~

Bài toán chọn item không phải “một index”. Nếu trước đó B ở index 1, xóa A sẽ làm B về index 0; **identity B vẫn phải được giữ**, không phải chuyển sang item mới ở index 1.

### 9.3. Giữ B khi đảo thứ tự

~~~typescript
it('reorder không làm lựa chọn chạy theo index', () => {
  model.select('B');

  model.setItems([C, B, A]);
  expect(model.selectedId()).toBe('B');
  expect(model.selectedItem()?.title).toBe('Tạo API');

  model.setItems([B, A, C]);
  expect(model.selectedId()).toBe('B');
});
~~~

Một phép lựa chọn theo `selectedIndex=1` sẽ sai khi B chuyển về index 0. Test này ngăn lỗi giữ số thứ tự nhưng không giữ thực thể.

### 9.4. Giữ B qua hai đợt refresh dữ liệu khác nhau

~~~typescript
it('nhiều refresh có cùng B vẫn giữ lựa chọn', () => {
  model.select('B');

  model.setItems([
    { id: 'A', title: 'Thiết kế màn hình v2' },
    { id: 'B', title: 'Tạo API v2' },
  ]);
  expect(model.selectedId()).toBe('B');
  expect(model.selectedItem()?.title).toBe('Tạo API v2');

  model.setItems([
    { id: 'B', title: 'Tạo API v3' },
    { id: 'A', title: 'Thiết kế màn hình v3' },
  ]);
  expect(model.selectedId()).toBe('B');
  expect(model.selectedItem()?.title).toBe('Tạo API v3');
});
~~~

Một chi tiết quan trọng: test không dùng lại object `B` cũ nên chứng minh selection dựa trên **ID**, không phải `===` của object.

### 9.5. Không tự chọn giá trị sai

~~~typescript
it('từ chối chọn một ID không có trong danh sách', () => {
  model.select('B');

  const accepted = model.select('MISSING');

  expect(accepted).toBeFalse();
  expect(model.selectedId()).toBe('B');
});
~~~

Đây là test cho **command boundary**, không phải `linkedSignal` tự cấm mọi lần `set` sai. Nếu public API để consumer viết trực tiếp `selectedId.set('MISSING')`, phải test/cài thêm invariant validation của boundary đó.

## 10. Nhóm test 2: Xóa mục đang chọn và fallback

Nhóm này ngăn regression ngược: “B đã không còn trong danh sách nhưng selectedId vẫn là B”.

### 10.1. Xóa B, chọn item đầu còn lại

~~~typescript
it('xóa B đang chọn thì fallback về A', () => {
  model.select('B');
  expect(model.selectedId()).toBe('B');

  model.setItems([A, C]);

  expect(model.selectedId()).toBe('A');
  expect(model.selectedItem()).toEqual(A);
});
~~~

Với policy của bài, fallback là **phần tử đầu của danh sách mới**, không phải “vị trí bên phải B” hay “mục đầu của danh sách cũ”. Nếu team đổi UX policy sang “mục gần nhất”, phải cập nhật cả `computation` và test.

### 10.2. Xóa item đầu trong khi B đang chọn

~~~typescript
it('xóa A nhưng giữ B đang chọn', () => {
  model.select('B');

  model.setItems([B, C]);

  expect(model.selectedId()).toBe('B');
  expect(model.selectedItem()).toEqual(B);
});
~~~

Test 10.1 và 10.2 phải cùng tồn tại: nếu chỉ test 10.1, implementation sai kiểu “bất cứ lần xóa nào cũng reset về item đầu” vẫn có thể pass.

### 10.3. Xóa tất cả: không giữ ID treo

~~~typescript
it('nguồn trống thì selection và selectedItem đều null', () => {
  model.select('B');

  model.setItems([]);

  expect(model.items()).toEqual([]);
  expect(model.selectedId()).toBeNull();
  expect(model.selectedItem()).toBeNull();
  expect(model.select('B')).toBeFalse();
});
~~~

Đừng test mỗi `items().length===0` rồi bỏ qua `selectedId`: một UI có thể không render option nhưng vẫn gửi command `deleteSelected('B')` từ state cũ nếu selectedId không được sửa.

### 10.4. Dữ liệu trở lại sau khi từng trống

~~~typescript
it('trống rồi có X,Y trở lại thì chọn X', () => {
  model.select('B');
  model.setItems([]);

  expect(model.selectedId()).toBeNull();

  model.setItems([
    { id: 'X', title: 'Nhiệm vụ mới X' },
    { id: 'Y', title: 'Nhiệm vụ mới Y' },
  ]);

  expect(model.selectedId()).toBe('X');
  expect(model.selectedItem()?.title).toBe('Nhiệm vụ mới X');
});
~~~

Selection B cũ **không được tự hồi sinh** khi một ID cùng tên xuất hiện lại sau đó, trừ khi sản phẩm có chính sách lưu “requested selection” qua vòng tải tạm thời. Bài này quy định đã xóa/hết dữ liệu thì fallback theo danh sách mới.

### 10.5. Xóa B rồi B xuất hiện lại không tự phục hồi B

~~~typescript
it('sau khi B đã bị xóa, B xuất hiện lại không chiếm selection', () => {
  model.select('B');
  model.setItems([A, C]);

  expect(model.selectedId()).toBe('A');

  model.setItems([A, B, C]);

  expect(model.selectedId()).toBe('A');
});
~~~

Kết quả này giúp người học hiểu `previous.value` trong computation là **selection đã được chấp nhận hiện hành**, không phải “ghi nhớ vĩnh viễn lựa chọn đầu tiên của user”.

## 11. Nhóm test 3: Thay thế mục đang chọn

Chữ “thay thế” có hai nghĩa rất khác về identity. Test phải bao phủ cả hai.

### 11.1. Thay object B nhưng giữ ID B

~~~typescript
it('thay B bằng object mới cùng ID thì giữ B và đọc dữ liệu mới', () => {
  model.select('B');

  const replacement: TaskOption = {
    id: 'B',
    title: 'Tạo API phiên bản 2',
  };

  expect(model.replaceItem('B', replacement)).toBeTrue();

  expect(model.selectedId()).toBe('B');
  expect(model.selectedItem()).toBe(replacement);
  expect(model.selectedItem()?.title).toBe('Tạo API phiên bản 2');
});
~~~

`toBe(replacement)` (reference equality) ở đây có chủ đích: `selectedItem` phải đến từ **source mới**, không giữ lại object B cũ ở một writable state song song. Trong production có thể không cần assert reference ở mọi test, nhưng nó là tín hiệu mạnh cho lỗi stale object.

### 11.2. Thay B bằng X khác ID: không tự gắn identity

~~~typescript
it('thay B bằng X khác ID thì fallback về A theo policy', () => {
  model.select('B');

  const accepted = model.replaceItem('B', {
    id: 'X',
    title: 'Nhiệm vụ thay thế',
  });

  expect(accepted).toBeTrue();
  expect(model.items().map((item) => item.id)).toEqual([
    'A',
    'X',
    'C',
  ]);
  expect(model.selectedId()).toBe('A');
  expect(model.selectedItem()?.id).toBe('A');
});
~~~

Đổi ID có thể đại diện cho **một thực thể khác**. Nếu không có contract “X là thực thể kế thừa B”, giữ selection B là sai, và tự chọn X cũng có thể sai.

### 11.3. Thay B bằng X và domain yêu cầu chuyển selection

~~~typescript
it('có transferSelection thì lựa chọn chuyển từ B sang X', () => {
  model.select('B');

  expect(model.replaceItem('B', {
    id: 'X',
    title: 'B được chuyển thành X',
  }, true)).toBeTrue();

  expect(model.selectedId()).toBe('X');
  expect(model.selectedItem()?.title).toBe('B được chuyển thành X');
});
~~~

Đây là **transition do ứng dụng yêu cầu**, không phải hành vi mặc định của `linkedSignal` khi ID biến mất. Không lạm dụng `transferSelection=true` cho thao tác “server trả page khác” hoặc “user xóa B” khi không có nghiệp vụ kế thừa identity.

### 11.4. Khi B không phải item đang chọn, thay B không chuyển A

~~~typescript
it('thay item không được chọn không cướp selection', () => {
  expect(model.selectedId()).toBe('A');

  model.replaceItem('B', {
    id: 'X',
    title: 'Thay thế B',
  }, true);

  expect(model.selectedId()).toBe('A');
});
~~~

Flag transfer chỉ có hiệu lực nếu **mục cũ đúng là selection hiện hành**. Test này ngăn việc thay một object bất kỳ trong list vô tình đổi selection của user.

### 11.5. Không chấp nhận replacement tạo ID trùng

~~~typescript
it('từ chối replace B thành ID đã tồn tại là A', () => {
  model.select('B');

  expect(() =>
    model.replaceItem('B', {
      id: 'A',
      title: 'ID bị trùng',
    })
  ).toThrowError('Danh sách có ID trùng lặp.');

  expect(model.selectedId()).toBe('B');
  expect(model.items().map((item) => item.id)).toEqual([
    'A', 'B', 'C',
  ]);
});
~~~

Việc `assertUniqueIds(next)` chạy **trước `items.set(next)`** bảo đảm một thao tác replace sai không để lại danh sách nửa cập nhật rồi ném lỗi.

## 12. Nhóm test 4: Boundary dữ liệu và thứ tự cập nhật

### 12.1. setItems không làm mất state khi dữ liệu trùng ID

~~~typescript
it('setItems có ID trùng thì throw và giữ danh sách cũ', () => {
  model.select('B');

  expect(() => model.setItems([
    { id: 'A', title: 'Một' },
    { id: 'A', title: 'Hai' },
  ])).toThrowError('Danh sách có ID trùng lặp.');

  expect(model.items().map((item) => item.id)).toEqual([
    'A', 'B', 'C',
  ]);
  expect(model.selectedId()).toBe('B');
});
~~~

Trong API thực, ID có thể chỉ unique **trong workspace/tenant**. Khi cache đồng thời nhiều workspace, cần partition/source key theo scope; kiểm tra duplicate chỉ trong một danh sách chưa bảo vệ cross-tenant.

### 12.2. Cập nhật nhiều lần trong cùng một thao tác đồng bộ

~~~typescript
it('lần đọc cuối phản ánh source mới nhất', () => {
  model.select('B');

  model.setItems([A, B, C]);
  model.setItems([C, B, A]);
  model.setItems([C, A]); // Xóa B ở lần cuối.

  expect(model.selectedId()).toBe('C');
  expect(model.selectedItem()).toEqual(C);
});
~~~

Bởi linked/computed Signals được tính theo dependencies khi đọc, không cần test từng intermediate state nếu user chỉ quan tâm state sau chuỗi cập nhật đồng bộ. Nhưng **nếu các lần set gắn với response HTTP khác nhau**, không được bỏ qua chính sách request identity ở boundary; “lần đến cuối” không nhất thiết là “response hợp lệ mới nhất”.

### 12.3. So sánh object bằng reference là cách làm sai

~~~typescript
// PHẢN VÍ DỤ: "giữ B" theo object identity.
const oldB = { id: 'B', title: 'Tạo API' };
const refreshedB = { id: 'B', title: 'Tạo API' };

console.log(oldB === refreshedB); // false.

// Sai nếu dùng:
// currentItems.includes(previous?.value)
//
// Đúng với entity identity:
// currentItems.some((item) => item.id === previousId)
~~~

NgRx EntityAdapter và API mapping thường tạo object/collection mới khi cập nhật bất biến. Test bảo toàn selection phải **giữ theo khóa định danh**, không ép giữ object cũ để “làm cho reference equal”.

### 12.4. Không mutate array tại chỗ

~~~typescript
// PHẢN VÍ DỤ:
// const current = model.items();
// (current as TaskOption[]).splice(1, 1);
// Không có set/update Signal: dependency tracking không biết.

// ĐÚNG:
model.setItems(
  model.items().filter((item) => item.id !== 'B')
);
~~~

Với Signals, việc source báo đổi là điều kiện để linkedSignal tính lại. Một phép mutation sâu trên array mà không phát một **reference mới** có thể để lại UI/cached computation lỗi thời dù TypeScript đã bị ép kiểu.

## 13. Test có khả năng bắt regression: đối chiếu một matrix

| Kịch bản | Source mới | ID được chọn trước | Expected ID | Expected object |
|---|---|---|---|---|
| Init | A B C | Chưa có | A | Object A hiện hành |
| Chọn thủ công | A B C | A → B | B | Object B hiện hành |
| Thêm D | A B C D | B | B | Object B hiện hành |
| Reorder | C B A | B | B | Object B hiện hành |
| Xóa C | A B | B | B | Object B hiện hành |
| Xóa B | A C | B | A | Object A hiện hành |
| Xóa tất cả | (trống) | B | null | null |
| Populate lại | X Y | null | X | Object X |
| Refresh B cùng ID | A B' C | B | B | **Object B'** |
| Replace B → X, không chuyển | A X C | B | A | Object A |
| Replace B → X, có chuyển | A X C | B | X | Object X |
| Replace B → A trùng ID | Không chấp nhận | B | B | Object B trước lỗi |
| B bị xóa rồi xuất hiện lại | A C → A B C | A sau lần xóa | A | Object A |

Cột **ID** và cột **object** là hai assertions độc lập. Test chỉ đọc `selectedId()` có thể vẫn PASS nếu template dùng một `selectedItemObject` cũ. Test chỉ đọc `selectedItem()?.title` có thể PASS nhờ cùng title dù **ID đã đổi**. Vì vậy cả hai đều cần trong những tình huống thay thế.

## 14. Angular component: nối linkedSignal với danh sách và template

Các unit tests ở trên chứng minh **model** đúng. Nhưng một bug khác vẫn có thể xảy ra: component dùng `@for(...; track index)` không phù hợp, template đọc object cũ, hoặc click handler không gọi `select`. Vì vậy cần **component integration test** cho hành vi mà người dùng thật sự nhìn thấy.

### 14.1. Component standalone tối giản

~~~typescript
// task-picker.component.ts
import {
  ChangeDetectionStrategy,
  Component,
} from '@angular/core';

import {
  createTaskSelectionModel,
  INITIAL_TASKS,
} from './task-selection.model';

@Component({
  selector: 'app-task-picker',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section aria-label="Chọn nhiệm vụ">
      @for (task of model.items(); track task.id) {
        <button
          type="button"
          [attr.data-testid]="'choose-' + task.id"
          [attr.aria-pressed]="model.selectedId() === task.id"
          (click)="model.select(task.id)"
        >
          {{ task.title }}
        </button>
      } @empty {
        <p data-testid="no-options">Danh sách trống.</p>
      }
    </section>

    @if (model.selectedItem(); as current) {
      <p data-testid="selected-id">
        Đang chọn: {{ current.id }}
      </p>
      <p data-testid="selected-title">{{ current.title }}</p>
    } @else {
      <p data-testid="no-selection">Chưa chọn nhiệm vụ.</p>
    }
  `,
})
export class TaskPickerComponent {
  readonly model = createTaskSelectionModel(INITIAL_TASKS);
}
~~~

Các chi tiết cần chú ý:

- `@for(...; track task.id)` theo **identity ổn định**, không theo index; điều này tránh reuse sai DOM khi reorder.
- `model.selectedId()` dùng cho trạng thái nút; `model.selectedItem()` dùng để render object mới nhất của ID đó.
- Không có `effect` sao chép `selectedItem` sang biến khác; template đọc Signals trực tiếp.
- `aria-pressed` phản ánh trạng thái chọn cho từng nút. Nếu xây listbox/radiogroup thực sự, cần thêm quản lý bàn phím/focus và semantics tương ứng; linkedSignal chỉ quản lý **state**, không tự làm accessibility.

### 14.2. Component test: click B rồi refresh cùng ID

~~~typescript
// task-picker.component.spec.ts
import { TestBed } from '@angular/core/testing';

import { TaskPickerComponent } from './task-picker.component';
import { TaskOption } from './task-selection.model';

describe('TaskPickerComponent', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [TaskPickerComponent],
    });
  });

  it('click B, refresh B cùng ID thì DOM giữ chọn và hiển thị title mới', () => {
    const fixture = TestBed.createComponent(
      TaskPickerComponent
    );
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const buttonB = root.querySelector<HTMLButtonElement>(
      '[data-testid="choose-B"]'
    );

    expect(buttonB).not.toBeNull();
    buttonB!.click();
    fixture.detectChanges();

    expect(
      fixture.componentInstance.model.selectedId()
    ).toBe('B');

    const updatedB: TaskOption = {
      id: 'B',
      title: 'Tạo API phiên bản 2',
    };

    fixture.componentInstance.model.setItems([
      { id: 'A', title: 'Thiết kế màn hình' },
      updatedB,
      { id: 'C', title: 'Viết kiểm thử' },
    ]);

    fixture.detectChanges();

    expect(
      root.querySelector('[data-testid="selected-title"]')
        ?.textContent?.trim()
    ).toBe('Tạo API phiên bản 2');

    expect(
      root.querySelector('[data-testid="choose-B"]')
        ?.getAttribute('aria-pressed')
    ).toBe('true');
  });
});
~~~

Test này xác nhận **cả signal state lẫn DOM**. Nếu chỉ assert `model.selectedId()==='B'`, một template vô tình render `oldSelectedTask.title` vẫn có thể vượt qua unit test.

### 14.3. Component test: xóa B đang chọn

~~~typescript
it('xóa B làm DOM chuyển sang fallback A', () => {
  const fixture = TestBed.createComponent(TaskPickerComponent);
  fixture.detectChanges();

  const root = fixture.nativeElement as HTMLElement;
  root.querySelector<HTMLButtonElement>(
    '[data-testid="choose-B"]'
  )!.click();

  fixture.detectChanges();
  expect(fixture.componentInstance.model.selectedId()).toBe('B');

  fixture.componentInstance.model.setItems([
    { id: 'A', title: 'Thiết kế màn hình' },
    { id: 'C', title: 'Viết kiểm thử' },
  ]);

  fixture.detectChanges();

  expect(fixture.componentInstance.model.selectedId()).toBe('A');
  expect(root.querySelector('[data-testid="choose-B"]'))
    .toBeNull();

  expect(
    root.querySelector('[data-testid="selected-title"]')
      ?.textContent?.trim()
  ).toBe('Thiết kế màn hình');

  expect(
    root.querySelector('[data-testid="choose-A"]')
      ?.getAttribute('aria-pressed')
  ).toBe('true');
});
~~~

### 14.4. Component test: danh sách trống

~~~typescript
it('xóa hết danh sách thì hiển thị empty và no-selection', () => {
  const fixture = TestBed.createComponent(TaskPickerComponent);
  fixture.detectChanges();

  fixture.componentInstance.model.setItems([]);
  fixture.detectChanges();

  const root = fixture.nativeElement as HTMLElement;

  expect(
    root.querySelector('[data-testid="no-options"]')
      ?.textContent
  ).toContain('Danh sách trống');

  expect(
    root.querySelector('[data-testid="no-selection"]')
      ?.textContent
  ).toContain('Chưa chọn nhiệm vụ');

  expect(
    root.querySelector('[data-testid="selected-title"]')
  ).toBeNull();
});
~~~

**Khi nào dùng `fixture.whenStable()`?** Nếu test có asynchronous scheduling, render effects, HTTP responses hoặc host bindings cần ổn định, dùng `await fixture.whenStable()` hoặc công cụ đồng bộ hóa phù hợp phiên bản Angular. Trong ví dụ này, tất cả thao tác `select`/`setItems` là đồng bộ; `fixture.detectChanges()` đủ để kiểm tra DOM sau update.

### 14.5. Sự kiện click không thay thế test command validation

Button trong template chỉ có mặt với các ID hiện có, nên người dùng bình thường không bấm được item đã mất. Nhưng code khác vẫn có thể gọi `model.select('MISSING')`; unit test mục 9.5 kiểm tra command boundary này. Không chỉ dựa vào việc ẩn nút trên DOM để xem state đã an toàn.

## 15. Thay scope: cùng ID nhưng không phải cùng lựa chọn

Trong ứng dụng quản lý nhiều workspace hoặc nhiều tài khoản, ID như `'B'` có thể trùng giữa hai danh sách khác scope. Nếu `linkedSignal` chỉ so ID, khi đổi tenant Alpha → Beta, lựa chọn B của Alpha có thể bị “giữ” thành B của Beta dù user chưa chọn nó trong phiên Beta.

Cần thêm **scope identity** vào `source` và chỉ giữ lựa chọn khi scope không đổi.

### 15.1. Mô hình scope-aware

~~~typescript
// scoped-task-selection.model.ts
import { computed, linkedSignal, signal } from '@angular/core';

import { TaskOption } from './task-selection.model';

export interface ScopedOptions {
  readonly scopeKey: string;
  readonly tasks: readonly TaskOption[];
}

export function createScopedSelectionModel(
  initialSource: ScopedOptions,
) {
  const source = signal<ScopedOptions>({
    scopeKey: initialSource.scopeKey,
    tasks: [...initialSource.tasks],
  });

  const selectedId = linkedSignal<ScopedOptions, string | null>({
    source,
    computation: (current, previous) => {
      const sameScope =
        previous !== undefined
        && previous.source.scopeKey === current.scopeKey;

      const oldId = sameScope ? previous!.value : null;

      if (
        oldId !== null
        && current.tasks.some((item) => item.id === oldId)
      ) {
        return oldId;
      }

      // Scope mới hoặc ID biến mất: chọn fallback mới.
      return current.tasks[0]?.id ?? null;
    },
  });

  const selectedItem = computed(() =>
    source().tasks.find((task) =>
      task.id === selectedId()
    ) ?? null
  );

  function setSource(next: ScopedOptions): void {
    const ids = new Set(next.tasks.map((task) => task.id));
    if (ids.size !== next.tasks.length) {
      throw new Error('Danh sách có ID trùng lặp.');
    }

    source.set({
      scopeKey: next.scopeKey,
      tasks: [...next.tasks],
    });
  }

  function select(id: string): boolean {
    if (!source().tasks.some((item) => item.id === id)) {
      return false;
    }

    selectedId.set(id);
    return true;
  }

  return {
    source: source.asReadonly(),
    selectedId: selectedId.asReadonly(),
    selectedItem,
    setSource,
    select,
  };
}
~~~

**Ý nghĩa `previous.source`:** ngoài `previous.value` (ID đang chọn), còn có **source snapshot trước đó** để biết danh sách mới là refresh **cùng scope** hay dữ liệu của scope mới. Với scope mới, bỏ ý định giữ selection cũ dù ID vẫn xuất hiện.

`scopeKey` phải thể hiện phạm vi thật, ví dụ tuple `tenantId/userId/sessionEpoch` do auth coordinator đã xác minh. Nếu user A logout rồi đăng nhập lại **cùng workspace**, epoch khác cần làm scopeKey khác. Đừng dùng chỉ `workspaceId` khi session isolation là yêu cầu.

### 15.2. Unit test: refresh cùng scope giữ B

~~~typescript
it('scope không đổi thì vẫn giữ B qua refresh', () => {
  const model = createScopedSelectionModel({
    scopeKey: 'alpha@session-12',
    tasks: [
      { id: 'A', title: 'Alpha A' },
      { id: 'B', title: 'Alpha B' },
    ],
  });

  model.select('B');

  model.setSource({
    scopeKey: 'alpha@session-12',
    tasks: [
      { id: 'B', title: 'Alpha B v2' },
      { id: 'A', title: 'Alpha A' },
    ],
  });

  expect(model.selectedId()).toBe('B');
  expect(model.selectedItem()?.title).toBe('Alpha B v2');
});
~~~

### 15.3. Unit test: scope khác, trùng ID B nhưng không giữ B

~~~typescript
it('đổi scope làm reset selection dù có ID trùng', () => {
  const model = createScopedSelectionModel({
    scopeKey: 'alpha@session-12',
    tasks: [
      { id: 'A', title: 'Alpha A' },
      { id: 'B', title: 'Alpha B' },
    ],
  });

  model.select('B');

  model.setSource({
    scopeKey: 'beta@session-13',
    tasks: [
      { id: 'X', title: 'Beta X' },
      { id: 'B', title: 'Beta B khác Alpha B' },
    ],
  });

  expect(model.selectedId()).toBe('X');
  expect(model.selectedItem()?.title).toBe('Beta X');
});
~~~

Đây là điều kiện **không được bỏ** khi test selection trong app có dữ liệu riêng tư. Tuy nhiên, guard này chỉ đảm bảo consistency phía UI; backend vẫn phải kiểm tra quyền trên mọi request.

### 15.4. Unit test: logout rồi đăng nhập lại cùng scope name

~~~typescript
it('session epoch mới reset selection dù workspace giống nhau', () => {
  const model = createScopedSelectionModel({
    scopeKey: 'alpha@session-12',
    tasks: [
      { id: 'A', title: 'A' },
      { id: 'B', title: 'B' },
    ],
  });
  model.select('B');

  model.setSource({
    scopeKey: 'alpha@session-14',
    tasks: [
      { id: 'A', title: 'A mới' },
      { id: 'B', title: 'B mới' },
    ],
  });

  expect(model.selectedId()).toBe('A');
});
~~~

Nếu dữ liệu không có ranh giới phiên hoặc selection có tính toàn cục **thật sự được phép persist qua login**, policy có thể khác. Bài này chọn **reset theo phiên** để ngăn trạng thái private của user trước lọt sang user sau.

## 16. Kết hợp dữ liệu async: linkedSignal không tự bỏ HTTP response cũ

Người học đôi khi viết:

~~~typescript
api.loadTasks(workspaceId).subscribe((tasks) => {
  model.setItems(tasks);
});
~~~

Nếu user chuyển workspace khi request cũ còn pending, response của workspace A có thể tới **sau** response workspace B. `linkedSignal` sẽ xử lý dữ liệu A như source mới, nhưng nó **không biết A đã lỗi thời**. Vì vậy cần hai lớp:

1. **Trước `setSource/setItems`:** kiểm tra request/session/scope identity và hủy request cũ nếu có thể.
2. **Trong `linkedSignal.computation`:** xác định selection còn hợp lệ trong source đã được chấp nhận, giữ theo ID hoặc fallback.

### 16.1. Mô hình dùng switchMap cho GET theo scope

~~~typescript
// Phác thảo integration: cần provider cho api, route, destroyRef.
scopeChanges$.pipe(
  tap((scope) => {
    // Chuyển scope: invalidate dữ liệu cũ NGAY, trước HTTP.
    // Refresh cùng scope: không xóa selection chỉ vì loading.
    if (selection.source().scopeKey !== scope.key) {
      selection.setSource({ scopeKey: scope.key, tasks: [] });
    }
  }),
  switchMap((scope) =>
    api.loadTasks(scope).pipe(
      map((tasks) => ({ scope, tasks }))
    )
  ),
  takeUntilDestroyed(destroyRef)
).subscribe(({ scope, tasks }) => {
  selection.setSource({
    scopeKey: scope.key,
    tasks,
  });
});
~~~

Đoạn này minh họa `scopeChanges$`, `api`, `selection` và `destroyRef` được ứng dụng khai báo. `switchMap` unsubscribe GET cũ khi scope mới tới; `takeUntilDestroyed` phải bám vào đúng DI owner.

**Cần reset scope ngay khi chuyển**, không chờ GET xong nếu tenant/session thay đổi. Nếu panel vẫn hiển thị object Alpha trong thời gian Beta loading, dùng method chuyển scope/reset ngay lúc auth/route đổi, sau đó mới nhận response của Beta. Trong thực tế, có thể thêm `loading`/`error` riêng để phân biệt “chưa tải” với danh sách thật sự rỗng.

### 16.2. Đừng xóa selection khi chỉ bắt đầu refresh cùng scope

Nếu sản phẩm muốn giữ B qua refresh và không có yêu cầu xóa dữ liệu nhạy cảm, đừng gọi `setItems([])` ngay khi bắt đầu mọi GET; điều đó sẽ làm selection B chuyển thành null rồi fallback A sau khi GET B trả về. Thay vào đó:

~~~text
Refresh cùng scope alpha:
  items vẫn A B C, selectedId = B
  loading = true
  response mới A' B' C'
  items <- A' B' C'
  linkedSignal vẫn giữ selectedId = B
  loading = false

Đổi scope alpha -> beta:
  invalid scope Alpha ngay
  reset/partition source với scopeKey beta
  selectedId tạm null (đang tải)
  response Beta -> chọn fallback của Beta
~~~

Đây là sự khác nhau giữa **refresh cùng nguồn danh tính** và **đổi nguồn danh tính**; linkedSignal chỉ thực hiện chính sách mà ứng dụng mô hình hóa.

### 16.3. Guard response ở boundary

~~~typescript
// Mẫu đơn giản cho Promise API, không phụ thuộc RxJS.
// Chỉ minh họa: API phải verify auth và schema thật.
let generation = 0;
let activeScopeKey = '';

async function loadScopedTasks(
  nextScopeKey: string,
  request: () => Promise<readonly TaskOption[]>,
): Promise<void> {
  const ownGeneration = ++generation;
  activeScopeKey = nextScopeKey;

  // Invalidate selection ngay khi scope đổi.
  if (selection.source().scopeKey !== nextScopeKey) {
    selection.setSource({
      scopeKey: nextScopeKey,
      tasks: [],
    });
  }

  try {
    const tasks = await request();

    if (
      ownGeneration !== generation
      || activeScopeKey !== nextScopeKey
    ) {
      return; // Response cũ không được làm đổi source.
    }

    selection.setSource({
      scopeKey: nextScopeKey,
      tasks,
    });
  } catch (_error: unknown) {
    if (ownGeneration !== generation) return;
    // Update error/loading state ở chủ sở hữu,
    // không âm thầm coi lỗi mạng là "không có task".
  }
}
~~~

Một Promise đã chạy có thể không cancel được; `generation` và `scopeKey` guard ngăn callback cũ ghi state. Với `fetch` hỗ trợ `AbortSignal`, có thể abort thêm để tiết kiệm tài nguyên, nhưng vẫn giữ guard vì cancellation không phải bảo đảm mọi adapter đều tuân thủ.

### 16.4. Test Promise A trả về sau B

~~~typescript
// Trong test scoped model, dùng fake deferred Promise.
function deferred<T>() {
  let resolve!: (value: T) => void;

  const promise = new Promise<T>((ok) => {
    resolve = ok;
  });

  return { promise, resolve };
}

it('không nhận danh sách A về muộn sau khi chuyển B', async () => {
  const selection = createScopedSelectionModel({
    scopeKey: 'alpha@12',
    tasks: [
      { id: 'A', title: 'Alpha task' },
    ],
  });

  let generation = 0;
  let activeScopeKey = 'alpha@12';

  async function runLoad(
    key: string,
    pending: Promise<readonly TaskOption[]>,
  ): Promise<void> {
    const own = ++generation;
    activeScopeKey = key;

    if (selection.source().scopeKey !== key) {
      selection.setSource({ scopeKey: key, tasks: [] });
    }

    const tasks = await pending;

    if (own !== generation || key !== activeScopeKey) return;

    selection.setSource({
      scopeKey: key,
      tasks,
    });
  }

  const oldA = deferred<readonly TaskOption[]>();
  const newB = deferred<readonly TaskOption[]>();

  const pendingA = runLoad('alpha@12', oldA.promise);
  const pendingB = runLoad('beta@13', newB.promise);

  newB.resolve([
    { id: 'X', title: 'Beta task X' },
  ]);
  await pendingB;

  expect(selection.source().scopeKey).toBe('beta@13');
  expect(selection.selectedId()).toBe('X');

  oldA.resolve([
    { id: 'B', title: 'Alpha task B' },
  ]);
  await pendingA;

  expect(selection.source().scopeKey).toBe('beta@13');
  expect(selection.selectedItem()?.title).toBe('Beta task X');
});
~~~

Test không sử dụng đồng hồ thật hoặc `setTimeout`. Nó cố tình cho B resolve trước A, rồi kiểm tra **source của Beta vẫn nguyên**. Một test chỉ kiểm tra linkedSignal fallback nhưng không guard tại HTTP boundary sẽ không phát hiện việc source A đè B.

### 16.5. Vòng đời subscription và yêu cầu server

Unsubscribe một GET RxJS có thể hủy request pending ở transport; với `PATCH/POST`, unsubscribe client **không đảm bảo server rollback**. Bài này kiểm tra **selection UI**; thao tác xóa nhiệm vụ trên backend cần version/ETag, quyền, confirmation và xử lý conflict riêng. Đừng suy `selectedId===null` là nhiệm vụ đã bị xóa thành công trên server.

## 17. Mô hình loading/error: không đồng nhất “chưa có dữ liệu” với “rỗng”

Một danh sách từ API có thể ở các trạng thái:

| Trạng thái | Có biết item đang tồn tại không? | Hành vi UI/selection |
|---|---|---|
| Chưa tải `idle` | Chưa | Có thể null, chưa kết luận “không có task” |
| Đang tải lần đầu `loading` | Chưa | Hiển thị loading; không gán default từ snapshot giả |
| Đã tải `ready` với A B C | Có | Giữ ID nếu hợp lệ hoặc fallback A |
| Đã tải `ready` với [] | Có: danh sách thật sự trống | `selectedId=null` |
| Refresh cùng scope, dữ liệu cũ vẫn được giữ | Chỉ biết dữ liệu cũ, có thể stale | Chính sách stale-while-revalidate; giữ B có chủ đích |
| Lỗi `error` | Không xác nhận danh sách mới | Báo lỗi; không tự biến lỗi thành [] |
| Đổi tenant/session | Dữ liệu trước không còn thuộc scope | Reset/partition trước khi tải scope mới |

### 17.1. Test invariant ở ranh giới trạng thái

~~~typescript
interface LoadState {
  readonly status: 'idle' | 'loading' | 'ready' | 'error';
  readonly tasks: readonly TaskOption[] | null;
  readonly error: string | null;
}

function shouldShowEmpty(state: LoadState): boolean {
  return state.status === 'ready'
    && state.tasks !== null
    && state.tasks.length === 0;
}

expect(shouldShowEmpty({
  status: 'loading',
  tasks: null,
  error: null,
})).toBeFalse();

expect(shouldShowEmpty({
  status: 'ready',
  tasks: [],
  error: null,
})).toBeTrue();
~~~

`linkedSignal` không có trách nhiệm tự dựng loading/error state. Nó tính selection từ source **mà data owner đã cho là hợp lệ**. Khi có dữ liệu bất đồng bộ, tách resource/request state khỏi selection policy sẽ tránh các bug “404 giả” hoặc lựa chọn chớp nháy qua mỗi refresh.

## 18. Khi nguồn từ NgRx hoặc một SignalStore khác

Trong ứng dụng lớn, `TaskOption[]` có thể xuất phát từ NgRx Store selector hoặc NgRx SignalStore, thay vì `signal` local:

~~~typescript
import { inject, linkedSignal } from '@angular/core';
import { Store } from '@ngrx/store';
import type { TaskOption } from './task-selection.model';

// selectVisibleTaskOptions là selector được ứng dụng định nghĩa.
// Class được tạo trong Angular DI context.
export class TaskSelectionFacade {
  private readonly globalStore = inject(Store);

  readonly options = this.globalStore.selectSignal(
    selectVisibleTaskOptions
  );

  readonly selectedId = linkedSignal<
    readonly TaskOption[],
    string | null
  >({
    source: this.options,
    computation: (items, previous) => {
      const id = previous?.value ?? null;
      return id !== null && items.some((item) => item.id === id)
        ? id
        : items[0]?.id ?? null;
    },
  });
}
~~~

`Store.selectSignal` (trong các phiên bản NgRx hỗ trợ) trả Signal đọc từ global Store; `linkedSignal` vẫn dùng được với nó vì `source` chỉ cần một hàm đọc reactive. Nếu lựa chọn chỉ phục vụ một panel, có thể giữ `selectedId` local. Nếu nhiều màn hình phải **chia sẻ cùng selection**, cần quyết định một owner chung (NgRx feature state hoặc SignalStore) và kiểm thử transition ở scope đó; không tạo các writable bản sao cạnh tranh.

### 18.1. Khi dùng NgRx Entity State

Nếu danh sách được derive từ `entities/ids`, object B thường có reference mới sau update bất biến. `selectedId='B'` vẫn giữ ổn định, còn `selectedItem` nên join lại object theo ID. Có thể tạo computed derived view từ selectors; không đặt cả `selectedId` và `selectedTaskObject` làm hai nguồn writable.

### 18.2. Khi dùng Signals với RxJS interop

Nếu cần biến một Observable thành Signal bằng `toSignal`, phải xem:

- Observable có phát giá trị đầu chưa? `initialValue` hoặc `requireSync` theo contract có ý nghĩa gì?
- Subscription của `toSignal` do injection owner nào quản lý?
- Dữ liệu lấy từ cùng tenant/session hay là cache dùng chung?
- Có cần `switchMap`/takeUntilDestroyed` trước chuyển đổi không?
- Nếu Observable phát lại snapshot cũ từ `shareReplay`, có guard scope không?

Dù source đến từ đâu, **unit test selection vẫn phải giữ đúng bốn nhóm**: còn ID thì giữ; mất ID thì fallback; cùng ID/object mới thì hiển thị mới; đổi scope thì không giữ nhầm.

## 19. Kiểm thử chuỗi thay đổi: invariant phải đúng sau **mỗi** bước

Các unit test độc lập dễ đọc và xác định nguyên nhân lỗi. Tuy nhiên, một bug khác có thể chỉ xuất hiện sau **chuỗi mutation**: chọn B, refresh, xóa B, thêm B lại, xóa toàn bộ rồi nạp dữ liệu. Hãy giữ một test theo trình tự để xác nhận selection không bất ngờ “phục hồi” ID đã mất.

### 19.1. Helper kiểm tra invariant chung

~~~typescript
// Thêm vào task-selection.model.spec.ts
function expectValidSelection(model: TaskSelectionModel): void {
  const items = model.items();
  const id = model.selectedId();
  const chosen = model.selectedItem();

  if (items.length === 0) {
    expect(id).toBeNull();
    expect(chosen).toBeNull();
    return;
  }

  expect(id).not.toBeNull();
  expect(items.some((item) => item.id === id)).toBeTrue();
  expect(chosen?.id).toBe(id);
  expect(items.includes(chosen!)).toBeTrue();
}
~~~

Assertion `items.includes(chosen!)` rất hữu ích khi đang kiểm thử **không giữ object đã được thay thế**. Nó yêu cầu `selectedItem` thực sự thuộc danh sách hiện tại bằng reference. Với test khi item null, helper đã return sớm.

### 19.2. Một chuỗi mutation có oracle chính xác

~~~typescript
it('giữ invariant qua refresh, xóa, thêm lại, empty', () => {
  model.select('B');
  expect(model.selectedId()).toBe('B');
  expectValidSelection(model);

  // B còn tồn tại, dù reorder.
  model.setItems([C, B, A]);
  expect(model.selectedId()).toBe('B');
  expectValidSelection(model);

  // B bị xóa: fallback C vì C đứng đầu danh sách mới.
  model.setItems([C, A]);
  expect(model.selectedId()).toBe('C');
  expectValidSelection(model);

  // B xuất hiện lại: KHÔNG tự chiếm selection C.
  model.setItems([C, A, B]);
  expect(model.selectedId()).toBe('C');
  expectValidSelection(model);

  // Xóa hết: null.
  model.setItems([]);
  expect(model.selectedId()).toBeNull();
  expectValidSelection(model);

  // Dữ liệu mới hoàn toàn: fallback X.
  model.setItems([
    { id: 'X', title: 'Nhiệm vụ X' },
    { id: 'Y', title: 'Nhiệm vụ Y' },
  ]);
  expect(model.selectedId()).toBe('X');
  expectValidSelection(model);
});
~~~

Không cần `setTimeout`, fake clock hoặc marble để kiểm tra chuỗi **signal writes đồng bộ** này. Mục đích test là invariants sau mỗi read, không phải hiệu ứng UI scheduling.

### 19.3. Bài test phát hiện implementation sai như thế nào?

Hãy thử thay implementation `selectedId` bằng từng cách dưới đây trong nhánh thử nghiệm:

- `linkedSignal(() => items()[0]?.id ?? null)`: test giữ B qua refresh sẽ **fail**.
- `signal<string|null>('B')` không nối source: test xóa B/danh sách trống sẽ **fail**.
- Lưu `selectedTask = signal<TaskOption>(oldB)`: test thay object cùng ID và `items.includes(chosen)` sẽ **fail**.
- Fallback bằng index cũ: test reorder/xóa item đầu sẽ **fail**.
- Bỏ validation duplicate ID: test `setItems` với hai A sẽ **fail**.
- Giữ ID B qua mọi scope: test Alpha → Beta có ID B trùng sẽ **fail**.
- Nhận response A trả muộn vào source Beta: test deferred Promise sẽ **fail**.

Một bộ test tốt không chỉ PASS với implementation hiện tại; **nó phải FAIL khi ta cố tình đưa một lỗi có liên quan vào**. Đây là cách kiểm tra chất lượng test quan trọng, nhưng chưa cần triển khai công cụ mutation testing riêng trong bài này.

## 20. Các quyết định nghiệp vụ khác về fallback: test phải đổi theo contract

Mô hình chính chọn **item đầu tiên hợp lệ**. Tuy nhiên có ít nhất ba policy khác thường gặp:

| Chính sách | Ví dụ xóa B khỏi A B C | Expected |
|---|---|---|
| Chọn phần tử đầu mới | A C | A |
| Chọn mục kế bên gần vị trí B | A C | C |
| Không tự chọn | A C | null |
| Giữ “requestedId=B” để chờ danh sách tiếp | A C tạm thời | UI chưa chọn item, có thể khôi phục B theo contract tải dữ liệu |

Không có chính sách nào “luôn đúng”. Nếu user vừa xóa B trong danh sách nhiệm vụ, chọn C gần vị trí cũ có thể là UX phù hợp. Nếu đang chọn phương thức thanh toán, **tự chọn** phương thức khác có thể rủi ro hơn giữ null và yêu cầu user xác nhận.

### 20.1. Ví dụ fallback về null khi mục đã chọn biến mất

~~~typescript
const selectedId = linkedSignal<
  readonly TaskOption[],
  string | null
>({
  source: items,
  computation: (current, previous) => {
    const id = previous?.value ?? null;

    if (
      id !== null
      && current.some((item) => item.id === id)
    ) {
      return id;
    }

    return null;
  },
});
~~~

Trong policy này, danh sách A B C ban đầu cũng trả **null** vì chưa có lựa chọn trước. Test khởi tạo phải đổi tương ứng, không tiếp tục mong A. Nếu muốn **ban đầu auto-pick A nhưng khi B bị xóa thì null**, cần phân biệt `previous === undefined` với `previous.value===null`:

~~~typescript
const selectedId = linkedSignal<
  readonly TaskOption[],
  string | null
>({
  source: items,
  computation: (current, previous) => {
    if (previous === undefined) {
      return current[0]?.id ?? null;
    }

    const id = previous.value;

    if (
      id !== null
      && current.some((item) => item.id === id)
    ) {
      return id;
    }

    return null;
  },
});
~~~

Một mặt trái của policy này: sau khi selection về null, nguồn thêm item mới vẫn có thể giữ null mãi vì `previous` đã tồn tại. Điều đó có thể **đúng** nếu yêu cầu “user phải chọn lại”; ngược lại, nếu muốn auto-pick khi danh sách từ rỗng thành không rỗng, cần thêm thông tin về `previous.source.length` vào computation.

### 20.2. Fallback theo vị trí trước đó

Nếu xóa B khỏi A B C, có thể chọn C, tức item gần vị trí cũ. Khi đó có thể dùng `previous.source` để tìm index trước khi xóa:

~~~typescript
const selectedId = linkedSignal<
  readonly TaskOption[],
  string | null
>({
  source: items,
  computation: (current, previous) => {
    const oldId = previous?.value ?? null;

    if (
      oldId !== null
      && current.some((item) => item.id === oldId)
    ) {
      return oldId;
    }

    if (!current.length) return null;
    if (!previous || oldId === null) return current[0].id;

    const oldIndex = previous.source.findIndex(
      (item) => item.id === oldId
    );

    if (oldIndex < 0) return current[0].id;

    // Ưu tiên item tại vị trí cũ nếu vẫn có,
    // nếu ở cuối thì chọn mục liền trước.
    const candidateIndex = Math.min(
      oldIndex,
      current.length - 1
    );

    return current[candidateIndex].id;
  },
});
~~~

Đây chỉ là ví dụ policy theo **vị trí trong hai mảng**; khi đồng thời reorder nhiều item và xóa B, index cũ có thể không đại diện cho “hàng xóm” ý nghĩa nghiệp vụ. Với sort/filter phức tạp, dùng domain rank/adjacency nếu cần. Test phải có cả trường hợp xóa B khi nó ở giữa và khi nó ở cuối.

### 20.3. Test theo hành vi thay vì cố định cách implement

Một test nên đặt tên kiểu:

- “Giữ B khi refresh cùng scope và B còn tồn tại”.
- “Sau khi xóa B, fallback theo chính sách đã công bố”.
- “Thay B bằng object B mới phải hiển thị title mới”.
- “Nếu chuyển tenant, không giữ selection cũ”.

Không đặt tên “`computation` gọi `Array.some` bao nhiêu lần”, vì đó là chi tiết implementation có thể được tối ưu mà không thay UX. **Test contract, không test nội bộ vô nghĩa.**

## 21. Bài thực hành: giữ, xóa, thay thế một nhiệm vụ đang chọn

Dữ liệu học tập của phần này độc lập với các test scope ở mục 15–16. Một component dùng **`createTaskSelectionModel` ở mục 5**, chính sách fallback chọn item đầu. Danh sách ban đầu:

~~~typescript
const tasks: readonly TaskOption[] = [
  { id: 'A', title: 'Thiết kế màn hình' },
  { id: 'B', title: 'Tạo API' },
  { id: 'C', title: 'Viết kiểm thử' },
];
~~~

**Giả định bắt buộc:** mọi lần đổi danh sách dùng `setItems`/`replaceItem` bất biến, ID unique; mọi lựa chọn đi qua `select`; bản ghi B' có cùng ID B nhưng title mới; thao tác B → X **không** dùng `transferSelection` trừ khi đề nói rõ. Không có HTTP hoặc writer ngoài các bước được liệt kê.

### Phần A — Chuỗi 8 bước cộng dồn

| Bước | Thao tác | Dữ liệu sau thao tác |
|---:|---|---|
| 0 | Tạo model, user chọn B | A B C |
| 1 | Reorder thành C, B, A | C B A |
| 2 | Refresh B thành B' cùng ID, title `Tạo API v2` | C B' A |
| 3 | Thêm D ở cuối, title `Triển khai` | C B' A D |
| 4 | Xóa A, không phải mục đang chọn | C B' D |
| 5 | Thay B' bằng X khác ID, không transfer | C X D |
| 6 | Xóa C (lúc này C đang là selection) | X D |
| 7 | Xóa hết | (trống) |
| 8 | Nạp mới Y, Z | Y Z |

Câu hỏi:

1. `selectedId()` sau **từng bước 0→8** là gì?
2. Sau bước 2, `selectedItem()?.title` là gì? Có được giữ reference object B cũ không?
3. Sau bước 4, xóa A có khiến selection đổi không? Vì sao?
4. Sau bước 5, selection có tự chuyển sang X không? Vì sao?
5. Sau bước 6, fallback là X hay D?
6. Sau bước 7, `selectedItem()` là `undefined` hay `null`?
7. Bước 8 có tự chọn lại B không, dù từng chọn B lúc đầu?
8. Viết ít nhất ba `expect(...)` để test: (a) giữ B khi thay object, (b) fallback khi đổi ID, (c) empty state.
9. Nếu implementation đổi thành `linkedSignal(() => items()[0]?.id ?? null)`, bước nào sẽ sai so với kỳ vọng?

### Phần B — Hai cách thay thế, **hai ca độc lập**

Bắt đầu lại từ snapshot **A B C, selected=B** cho mỗi ca.

**Ca B1:** `replaceItem('B', {id:'X',title:'API thay thế'})`, không transfer.

**Ca B2:** `replaceItem('B', {id:'X',title:'API thay thế'}, true)`, có transfer rõ.

Câu hỏi: cả hai ca có cùng danh sách mới không? Lựa chọn cuối có giống nhau không? Vì sao test phải có hai assertions riêng?

### Phần C — Scope mới có ID trùng, **không cộng vào Phần A**

Bắt đầu từ `createScopedSelectionModel`:

~~~text
Scope đầu: alpha@session-12
Danh sách: A="Alpha A", B="Alpha B"
User chọn B.

Chuyển tới scope: beta@session-13
Danh sách: X="Beta X", B="Beta B"
(same ID B, nhưng B thuộc scope khác).
~~~

Câu hỏi:

1. Vì sao không thể chỉ xét `current.tasks.some(item.id==='B')`?
2. `previous.source.scopeKey` và `current.scopeKey` khác nhau như thế nào?
3. Với chính sách reset scope, `selectedId` cuối là B hay X?
4. Nếu quay lại alpha@session-14 (session mới), có nên giữ B của alpha@session-12 không?
5. Guard scope ở frontend có thay thế backend authorization không?

### Phần D — Response bất đồng bộ đảo thứ tự, **ca độc lập**

Tại t=0 một request A thuộc scope alpha@12 đang chờ. t=20 user chuyển sang beta@13; t=50 request B trả danh sách X,Y; t=100 request A cũ trả danh sách A,B.

Hãy trả lời:

1. Nếu cứ `setSource` theo thứ tự response về, source cuối sai như thế nào?
2. Dùng `switchMap` cho GET có giúp xử lý lượt request A cũ không? Giới hạn của cancellation là gì?
3. Nếu API trả Promise không hỗ trợ abort, nên guard bằng thông tin gì?
4. Có được coi danh sách `[]` do lỗi mạng là “không còn nhiệm vụ” rồi fallback null không?
5. Viết một test deferred Promise xác nhận source vẫn là beta@13 sau khi A resolve muộn.

### Phần E — Kiểm thử DOM và regression

1. Dùng TestBed tạo `TaskPickerComponent`.
2. Click B và assert `selectedId==='B'`, nút B có `aria-pressed='true'`.
3. Thay object B title mới nhưng cùng ID; `fixture.detectChanges()`; assert text UI mới.
4. Xóa B khỏi danh sách, assert nút B biến mất, selectedId fallback và title UI đổi.
5. Xóa hết và assert cả empty-state/no-selection.
6. Thử cố tình thay logic bằng computed “luôn chọn item đầu”; test nào fail?
7. Thử dùng object reference làm selection; test nào fail?
8. Giải thích vì sao không cần `fakeAsync/tick` cho những thay đổi Signals đồng bộ, nhưng có thể cần ổn định Angular template/effect hoặc HTTP test bằng công cụ khác.

### Tiêu chí hoàn thành

Người học cần nộp **kết quả từng bước**, **một implementation linkedSignal có previous.value**, **unit tests** cho giữ/xóa/thay và **ít nhất một component test**. Phần scope/async được tách thành ca riêng để chứng minh không giữ nhầm dữ liệu cũ.

## 22. Đáp án tự đối chiếu cho bài thực hành

### 22.1. Phần A — chuỗi 8 bước cộng dồn

| Bước | Danh sách | Selected ID | Selected title |
|---:|---|---|---|
| 0 | A B C | **B** | Tạo API |
| 1 | C B A | **B** | Tạo API |
| 2 | C B' A | **B** | **Tạo API v2** |
| 3 | C B' A D | **B** | Tạo API v2 |
| 4 | C B' D | **B** | Tạo API v2 |
| 5 | C X D | **C** | Viết kiểm thử |
| 6 | X D | **X** | Theo title của X trong dữ liệu nguồn |
| 7 | (trống) | **null** | null |
| 8 | Y Z | **Y** | Theo title của Y |

Ở bước 5, B biến mất và **không có transferSelection**, nên fallback về **C**, phần tử đầu. Bước 6 xóa chính C; fallback về X. Bước 7 danh sách trống → selectedId/selectedItem đều null. Bước 8 dùng danh sách mới → mặc định Y, không hồi sinh B.

**Lưu ý dữ kiện:** Phần A chỉ chỉ định ID X ở bước 5 mà không ấn định title X, nên **chỉ khẳng định chính xác selectedId='X'** ở bước 6; title được đọc từ object X thực tế. Ca B1/B2 ở Phần B là tình huống riêng, có title X cụ thể là “API thay thế” và không được tự cộng dồn vào Phần A.

Sau bước 2, selectedItem phải là **object B' từ danh sách mới**, không phải object B trước refresh. Sau bước 4, vì B còn tồn tại nên xóa A **không thay đổi** selection. Nếu dùng `linkedSignal(() => items()[0])`, bước 1 (reorder đưa C lên đầu) đã reset selection thành C, sai hợp đồng.

Một số assertions tối thiểu:

~~~typescript
model.select('B');
model.setItems([
  C,
  { id: 'B', title: 'Tạo API v2' },
  A,
]);

expect(model.selectedId()).toBe('B');
expect(model.selectedItem()?.title).toBe('Tạo API v2');

model.setItems([
  C,
  { id: 'X', title: 'Nhiệm vụ X' },
  A,
]);

expect(model.selectedId()).toBe('C');

model.setItems([]);

expect(model.selectedId()).toBeNull();
expect(model.selectedItem()).toBeNull();
~~~

### 22.2. Phần B — replacement identity khác nhau

| Ca | Danh sách cuối | Selected ID | Lý do |
|---|---|---|---|
| B1 (không transfer) | A X C | **A** | B mất, fallback A |
| B2 (có transfer) | A X C | **X** | Command tuyên bố X kế thừa lựa chọn B |

Hai ca có thể tạo **mảng cuối giống nhau** nhưng selection khác nhau vì **ý định nghiệp vụ khác**. Test chỉ assert danh sách sẽ không phát hiện bug trong selection policy.

### 22.3. Phần C — đổi scope

- `previous.source.scopeKey='alpha@session-12'` khác `current.scopeKey='beta@session-13'`.
- Dù Beta cũng có ID B, B của Beta **không phải lựa chọn mà user đã thực hiện trong Alpha**.
- Selection reset về **X**, item đầu của Beta.
- Đăng nhập lại alpha@session-14 là một scope mới khác epoch 12; theo policy bảo vệ phiên, không tự giữ B cũ.
- Frontend guard chỉ bảo vệ state consistency; **backend** vẫn kiểm tra auth/tenant/permissions.

### 22.4. Phần D — response đảo thứ tự

- Nếu set source theo thứ tự response không guard: B tới trước và A tới sau, source cuối có thể bị ghi đè thành **alpha@12**, dù user đang ở beta@13.
- `switchMap` unsubscribe GET A khi scope beta đến nếu requests ở cùng outer pipeline và source tuân thủ RxJS teardown. Nhưng một Promise/adapter không cancel được vẫn có thể resolve.
- Guard bằng `generation/requestId + user/tenant/sessionEpoch/scopeKey` trước khi commit dữ liệu. Đổi scope phải invalidate source private ngay, không chờ response.
- Network error không đồng nghĩa ready-empty; giữ `loading/error` riêng.
- Test deferred Promise ở mục 16.4 giải hoàn chỉnh ca này, không dùng đồng hồ thật.

### 22.5. Phần E — DOM và regression

- Click B → `model.selectedId()==='B'` và `aria-pressed='true'` trên nút B.
- Refresh B cùng ID → selection B, title DOM mới.
- Xóa B → fallback theo danh sách mới, DOM không còn nút B.
- Danh sách rỗng → DOM hiện empty/no-selection, không hiển thị dữ liệu cũ.
- Computed luôn chọn đầu bị test giữ B qua reorder/refresh bắt lỗi.
- Object reference cũ bị test `selectedItem() === newB` hoặc `items.includes(selectedItem())` bắt lỗi.
- Logic Signals thuần cập nhật khi đọc nên unit tests đồng bộ; Angular component render cần `fixture.detectChanges()`/stability tương ứng.

## 23. Lỗi thường gặp khi kiểm thử linkedSignal selection

| Triệu chứng | Nguyên nhân thường gặp | Kiểm thử hoặc sửa |
|---|---|---|
| User chọn B rồi refresh lại chọn A | Dùng `linkedSignal(() => items()[0])` reset theo nguồn | Test giữ B qua thêm D/refresh cùng scope |
| Xóa B nhưng UI vẫn đang chọn B | `signal(selectedId)` độc lập, không tính lại từ source | Test xóa B → fallback A |
| Xóa hết danh sách nhưng vẫn có action nhắm B | Giữ selectedId cũ sau khi nguồn trống | Test `selectedId=null` và `selectedItem=null` |
| Xóa A làm lựa chọn đổi dù B vẫn tồn tại | Giữ selectedIndex thay vì ID | Test reorder/xóa mục khác vẫn giữ B |
| B có title mới nhưng UI vẫn hiện title cũ | Giữ selectedTask object reference cũ | Test `selectedItem()` trỏ object mới |
| Thay B bằng X nhưng selectedId vẫn là B | Không kiểm tra ID còn tồn tại trong source | Test replace không transfer → fallback |
| Thay B bằng X tự chọn X ngoài ý muốn | Ngầm xem mọi replacement là kế thừa identity | Test hai chính sách transfer=false/true |
| Thay B bằng X có transfer nhưng không chọn X | Command chỉ đổi source, không cập nhật selection | Test `replaceItem(...,true)` |
| Replace item không chọn làm selection thay đổi | Thiếu kiểm tra item đang chọn | Test replace B khi chọn A |
| Hai items có ID B giống nhau | Thiếu validation uniqueness | Assert duplicate rejection trước source update |
| Chuyển tenant nhưng giữ B từ tenant trước | Chỉ so ID, không so scope | Dùng `previous.source.scopeKey` |
| Logout rồi login cùng tenant vẫn giữ selection private | Scope key thiếu session epoch | Test epoch cũ → epoch mới |
| GET Alpha trả muộn và đè danh sách Beta | Không có request/generation guard | Test fake Promise B resolve trước A |
| Refresh làm selection về null rồi A | Gọi `setItems([])` khi bắt đầu mọi loading | Tách refresh cùng scope và đổi scope |
| Network error bị hiểu thành danh sách trống | Catch error bằng `[]` không phân biệt ready | Test error khác successful-empty |
| Unit test PASS nhưng DOM vẫn hiện title cũ | Test chỉ đọc Signals, template dùng biến cũ | Test click, refresh, `fixture.detectChanges()` |
| Nút sau reorder hiển thị trạng thái sai | Track index hoặc selection bằng index | `@for(...; track task.id)` |
| Test Signals thuần phải dùng `tick` để PASS | Trộn effect/HTTP timing với derived Signal | Test bằng đọc Signal trực tiếp |
| Test chỉ kiểm tra selectedId | Không biết object render từ source mới chưa | Assert `selectedItem() === newB` |
| Test chỉ kiểm tra title | Hai item khác ID nhưng cùng title | Assert cả selected ID và selected item ID |
| Xóa B rồi thêm lại B bị nhảy chọn B | Lưu requested ID vĩnh viễn trái policy | Test trạng thái sau fallback rồi repopulate |
| `linkedSignal` không cập nhật sau `splice` | Mutate array tại chỗ mà không set ref mới | Dùng `setItems` bất biến |
| Có thể chọn ID không tồn tại | Consumer được viết trực tiếp lên WritableSignal | Public readonly Signal + `select(id)` |
| Scope route đổi mà selection không reset | Component được reuse, source thiếu scope | Test route/scope change cùng instance |
| Root SignalStore còn data private sau logout | Lầm DI destroy với auth reset | Explicit invalidate/reset khi auth đổi |
| Optimistic delete B bị server từ chối | Mutation chưa confirmed đã được xem là canonical | Confirmed/pending hoặc optimistic overlay |
| NgRx UI vừa có selectedId vừa có selectedObject writable | Hai nguồn state cạnh tranh | Object nên là derived join từ ID |
| Dùng effect copy source sang selection | Scheduling và vòng phản hồi không cần thiết | Ưu tiên linkedSignal cho derived-writable state |
| Hai panels có selection khác dù cần chia sẻ | Mỗi panel tạo model riêng | Dùng feature/facade owner chung |
| Hai panels ảnh hưởng nhau dù cần độc lập | Model đặt quá cao ở root | Component-local model |
| Backend trả item không thuộc user | Chỉ tin ID phía client | Backend auth/permission và scope validation |

### 23.1. Quy trình gỡ lỗi theo mười bước

1. **Xác định owner:** selection thuộc component, route, feature hay root?
2. **Xác định identity:** ID unique trong phạm vi nào; có tenant/session không?
3. **Kiểm tra source:** dữ liệu đã được xác nhận từ request đúng chưa, có ID trùng không?
4. **Kiểm tra manual intent:** lựa chọn đi qua `select(id)` hay có code gọi `.set` tùy ý?
5. **Kiểm tra transition:** ID trước còn trong source mới không; fallback là gì?
6. **Kiểm tra object projection:** `selectedItem` có phải object trong source mới không?
7. **Kiểm tra async guard:** callback của request cũ có thể thay source mới không?
8. **Kiểm tra UI:** component đã render lại, template có track theo ID chưa?
9. **Kiểm tra test:** các implementation sai có làm test FAIL hay không?
10. **Kiểm tra backend:** quyền và kết quả ghi/xóa có được xác nhận độc lập không?

Nếu unit test giữ B PASS nhưng component vẫn hiển thị A, vấn đề có thể ở template hoặc parent input lifecycle. Nếu component test PASS nhưng dữ liệu Alpha đôi khi xuất hiện trong Beta, lỗi thường nằm ở request/cache scope. Không sửa bằng cách thay fallback ngẫu nhiên.

### 23.2. Bốn regression cần có test bắt được

**Regression 1 — reset quá mức.** Dữ liệu cùng ID đổi reference nhưng mất lựa chọn thủ công. Test giữ B qua refresh/reorder phải FAIL nếu có lỗi.

**Regression 2 — giữ quá mức.** B đã bị xóa nhưng selection vẫn là B. Test fallback và empty phải FAIL.

**Regression 3 — identity sai.** Object B mới không được hiển thị hoặc X khác ID bị hiểu là B. Test cùng-ID/khác-ID và object reference phải FAIL.

**Regression 4 — scope sai.** Selection hoặc response của tenant/phiên cũ lọt vào tenant/phiên mới. Test `previous.source.scopeKey` và deferred Promise guard phải FAIL.

Không nhất thiết cần hàng chục test trùng lặp cho mỗi nhóm, nhưng cần ít nhất **một test thực sự phát hiện được regression** đã xác định.

## 24. Checklist kiểm thử linkedSignal trước khi bàn giao

- [ ] Đã xác định selection lưu **ID** hay object và giới hạn identity của dữ liệu?
- [ ] `linkedSignal` dùng dạng ngắn hay dạng `source/computation` đúng với ý nghĩa UX?
- [ ] Dạng giữ lựa chọn có dùng `previous.value` và chỉ giữ nếu ID vẫn tồn tại?
- [ ] Fallback khi mất ID đã được công bố: phần tử đầu, null, hàng xóm hay domain mapping?
- [ ] Có test selection **ban đầu** khi danh sách không rỗng?
- [ ] Có test người dùng chọn B bằng API `select('B')`?
- [ ] Có test giữ B khi thêm D và B vẫn tồn tại?
- [ ] Có test giữ B khi xóa C (mục khác) và khi xóa A?
- [ ] Có test giữ B khi reorder khiến B đổi index?
- [ ] Có test liên tiếp hai refresh cùng scope, object B mới nhưng cùng ID?
- [ ] Có test thay B bằng object cùng ID với title mới được hiển thị?
- [ ] Có assert `selectedItem()` là object thuộc source hiện tại, không phải reference cũ?
- [ ] Có test xóa B đang chọn và chọn fallback chính xác?
- [ ] Có test xóa hết cho `selectedId=null` và `selectedItem=null`?
- [ ] Có test nạp dữ liệu sau empty đúng policy?
- [ ] Có test B bị xóa rồi xuất hiện lại nhưng không tự chiếm selection trái policy?
- [ ] Có test replace B→X **không** transfer và **có** transfer?
- [ ] Có test thay item không được chọn không làm mất selection đang có?
- [ ] Có validate/reject duplicate ID trước khi gọi `items.set`?
- [ ] Có test reject lựa chọn ID không tồn tại?
- [ ] Update danh sách có tạo reference mới thay vì mutate array tại chỗ?
- [ ] Có phân biệt `null` là không chọn với loading/error khi dữ liệu từ HTTP?
- [ ] Có giữ selection qua refresh **cùng scope** nếu đó là hợp đồng UX?
- [ ] Có reset/partition selection ngay khi **đổi scope** hoặc logout?
- [ ] `previous.source` có được dùng để phát hiện tenant/session khác nếu cần?
- [ ] Nếu ID B trùng ở hai tenant, có test không giữ nhầm B của tenant trước?
- [ ] Có test session epoch mới không dùng selection/private cache của epoch cũ?
- [ ] Có hủy GET cũ bằng `switchMap`/teardown khi context đổi?
- [ ] Với Promise không abort được, có generation/request identity guard trước commit?
- [ ] Có test response A về sau B mà source Beta vẫn nguyên?
- [ ] Có phân biệt GET lỗi với successful-empty, không xóa selection vì lỗi tạm thời?
- [ ] Component đọc trực tiếp `selectedItem()` thay vì một writable object mirror?
- [ ] Template `@for` track ID, không track index cho thực thể có identity?
- [ ] Component test có click B, selected ID và `aria-pressed` đúng?
- [ ] Component test có refresh object cùng ID, title UI thay đổi?
- [ ] Component test có xóa B và nút B không còn trên DOM?
- [ ] Component test có empty-state không render nội dung item cũ?
- [ ] Unit Signals thuần không dùng fake timer khi không cần?
- [ ] Asynchronous test dùng deferred Promise hoặc HttpTestingController kiểm soát response?
- [ ] Nếu Router reuse component, có test đổi scope ngay trên cùng component instance?
- [ ] Nếu dữ liệu từ NgRx Store/SignalStore, selection có đúng owner và không trùng nguồn writable?
- [ ] Backend có xác thực quyền/xác nhận xóa hoặc cập nhật entity độc lập với selection UI?
- [ ] Test giữ B có FAIL khi implementation bị đổi thành “luôn chọn item đầu”?
- [ ] Test xóa B có FAIL nếu thay linkedSignal bằng writable signal không liên kết?
- [ ] Test replace có FAIL nếu UI tiếp tục dùng object B cũ?
- [ ] Test scope có FAIL nếu implementation chỉ so ID và bỏ qua tenant/session?

**Kết luận:** Kiểm thử `linkedSignal` cần mô tả rõ **source list**, **lựa chọn người dùng đã thực hiện**, và **quy tắc xử lý khi source đổi**. Khi item cùng ID còn tồn tại, giữ ID; khi item bị xóa, áp fallback được công bố; khi object cùng ID được thay mới, vẫn chọn cùng thực thể nhưng hiển thị object mới. Khi ID mới biểu diễn thực thể khác, chỉ chuyển selection nếu command nghiệp vụ yêu cầu. Trong Angular dùng RxJS/NgRx, còn phải kiểm soát response đến muộn và tenant/session scope để không biến dữ liệu cũ thành source hợp lệ. Bộ test tốt kiểm tra **Signal ID, object hiện hành, DOM và ranh giới bất đồng bộ**, không chỉ một chuỗi text cuối cùng.

## 25. Tài liệu tham khảo

- [Angular — Dependent state with linkedSignal](https://angular.dev/guide/signals/linked-signal)
- [Angular — linkedSignal API](https://angular.dev/api/core/linkedSignal)
- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — computed API](https://angular.dev/api/core/computed)
- [Angular — signal API](https://angular.dev/api/core/signal)
- [Angular — WritableSignal](https://angular.dev/api/core/WritableSignal)
- [Angular — Component testing](https://angular.dev/guide/testing/components-basics)
- [Angular — TestBed API](https://angular.dev/api/core/testing/TestBed)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [Angular — Dependency injection](https://angular.dev/guide/di)
- [Angular — Template control flow](https://angular.dev/guide/templates/control-flow)
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — takeUntilDestroyed](https://angular.dev/api/core/rxjs-interop/takeUntilDestroyed)
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)
- [NgRx — Store selectors](https://ngrx.io/guide/store/selectors)
- [NgRx — Store testing](https://ngrx.io/guide/store/testing)
- [NgRx — Entity](https://ngrx.io/guide/entity)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — Observable](https://rxjs.dev/guide/observable)










