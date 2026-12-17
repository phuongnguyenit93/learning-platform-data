# Kiểm tra equality và việc không phát hiện mutation sai cách

Trong **Angular Reactive Programming**, Signals quản lý trạng thái đồng bộ và thông báo cho các phần phụ thuộc khi giá trị được xem là đã thay đổi. Một lỗi khó phát hiện là object/array bên trong signal đã bị sửa nhưng `computed` hoặc giao diện vẫn giữ kết quả cũ. Nguyên nhân thường là **quy tắc equality** kết hợp với **mutation tại chỗ** (in-place mutation).

Bài học thuộc chương **Kiểm thử Signals**, tập trung vào cách kiểm tra equality, phát hiện mutation sai cách, viết cập nhật immutable và xác minh từ `computed` tới component `OnPush`. Ví dụ dùng TypeScript, Jasmine và Angular `TestBed`; tư duy về ranh giới thông báo thay đổi cũng áp dụng khi kết hợp RxJS và NgRx.

## Mục tiêu

Sau bài học, bạn có thể:

1. Giải thích được `Object.is()`, so sánh theo tham chiếu và so sánh theo nội dung.
2. Kiểm thử tình huống `set/update` bị bỏ qua hoặc được chấp nhận bằng cách quan sát `computed`.
3. Tái hiện lỗi do `push`, `sort` hoặc sửa property lồng nhau mà không tạo tham chiếu mới.
4. Dùng immutable update và chứng minh snapshot cũ không bị sửa.
5. Viết test cho custom `equal`, gồm cả trường hợp comparator vô tình bỏ qua thay đổi quan trọng.
6. Xác nhận trạng thái cập nhật đúng trên giao diện Angular `OnPush`.

## 1. Equality thực sự quyết định điều gì?

Writable signal được tạo bằng `signal(initialValue)`. Khi gọi `set(newValue)` hoặc `update(updater)`, Angular so sánh giá trị cũ với giá trị mới qua hàm equality. **Nếu bằng nhau, các consumer không được báo một thay đổi mới**.

Mặc định Signals dùng `Object.is()`. Với number/string/boolean, so sánh chủ yếu dựa trên giá trị; với object/array, hai đối tượng có nội dung giống nhau vẫn khác nếu chúng có tham chiếu khác. `Object.is` còn có hai điểm đáng nhớ: `Object.is(NaN, NaN)` là `true`, còn `Object.is(-0, +0)` là `false`.

| Tình huống với equality mặc định | Kết quả so sánh | Hệ quả |
| --- | --- | --- |
| `count.set(5)` khi `count()` đã là `5` | Bằng | Không thông báo |
| `count.set(NaN)` khi giá trị cũ là `NaN` | Bằng | Không thông báo |
| Chuyển từ `-0` sang `+0` | Khác | Có thay đổi |
| `user.set(user())` | Cùng tham chiếu | Không thông báo |
| `user.set({ ...user() })` | Tham chiếu mới | Có thay đổi dù nội dung giống |
| `items.update(xs => [...xs, newItem])` | Array mới | Có thay đổi |
| `items.update(xs => { xs.push(newItem); return xs; })` | Array cũ | Không thông báo |

Cần phân biệt **dữ liệu trong bộ nhớ** với **thông báo phản ứng**. Khi sửa `items()[0].done`, đọc trực tiếp signal có thể thấy giá trị mới vì object đã bị mutate. Nhưng `computed` vốn lưu kết quả có thể vẫn trả cache cũ vì không có lần thay đổi signal nào được nhận diện.

`computed` được tính lười (lazy): lần đầu đọc thì tính; các lần đọc sau dùng cache nếu dependency không đổi; khi dependency đổi, kết quả được tính lại lúc cần. Vì vậy, để kiểm thử invalidation, phải **đọc `computed()` trước**, rồi thay đổi trạng thái và kiểm tra cả kết quả lẫn số lần chạy hàm tính.

## 2. Test equality mặc định của Signals

Không cần dựng component cho loại test này. Dùng một biến đếm để phân biệt việc `computed` trả cùng kết quả với việc nó thực sự tính lại.

```ts
// equality-default.spec.ts
import { computed, signal } from '@angular/core';

describe('Signal - default equality', () => {
  it('bo qua cung primitive va tinh lai khi gia tri khac', () => {
    const count = signal(2);
    let executions = 0;
    const doubled = computed(() => {
      executions++;
      return count() * 2;
    });

    expect(doubled()).toBe(4);
    expect(executions).toBe(1);

    count.set(2);
    expect(doubled()).toBe(4);
    expect(executions).toBe(1);

    count.update(n => n + 1);
    expect(doubled()).toBe(6);
    expect(executions).toBe(2);
  });

  it('phan biet cung object va object moi', () => {
    const user = signal({ id: 1, name: 'An' });
    let executions = 0;
    const name = computed(() => {
      executions++;
      return user().name;
    });

    expect(name()).toBe('An');
    const original = user();

    user.set(original);
    expect(name()).toBe('An');
    expect(executions).toBe(1);

    user.set({ ...original, name: 'Binh' });
    expect(name()).toBe('Binh');
    expect(executions).toBe(2);
  });

  it('phan biet NaN va signed zero dung theo Object.is', () => {
    const value = signal(NaN);
    let executions = 0;
    const negativeZero = computed(() => {
      executions++;
      return Object.is(value(), -0);
    });

    expect(negativeZero()).toBeFalse();
    expect(executions).toBe(1);

    value.set(NaN);
    expect(negativeZero()).toBeFalse();
    expect(executions).toBe(1);

    value.set(-0);
    expect(negativeZero()).toBeTrue();
    expect(executions).toBe(2);

    value.set(+0);
    expect(negativeZero()).toBeFalse();
    expect(executions).toBe(3);
  });
});
```

Các assert về `executions` chứng minh cache không bị invalidated khi ghi cùng giá trị. Nếu chỉ assert kết quả `doubled() === 4`, test chưa phân biệt được việc tính lại cho cùng kết quả. Ngược lại, một `computed` chưa được đọc có thể chưa thực thi, nên không giả định mọi `set` khiến nó chạy tức thì.

## 3. Tái hiện mutation khiến `computed` giữ cache cũ

Giả sử danh sách công việc có số lượng đã hoàn thành:

```ts
interface Task {
  id: number;
  done: boolean;
}

const tasks = signal<Task[]>([{ id: 1, done: false }]);
const completedCount = computed(
  () => tasks().filter(task => task.done).length,
);
```

Cách sửa sai thường gặp:

```ts
tasks()[0]!.done = true; // Sua object cu
tasks.set(tasks());      // Truyen lai dung array cu
```

Giá trị nguồn đã đổi, nhưng `tasks.set(tasks())` bị xem là ghi cùng tham chiếu nên không có invalidation. Ta kiểm tra điều đó bằng một test mô tả lỗi:

```ts
// mutation-bug.spec.ts
import { computed, signal } from '@angular/core';

interface Task {
  id: number;
  done: boolean;
}

describe('Signal - silent mutation', () => {
  it('khong invalidates computed khi mutate object tai cho', () => {
    const tasks = signal<Task[]>([{ id: 1, done: false }]);
    let executions = 0;
    const completedCount = computed(() => {
      executions++;
      return tasks().filter(task => task.done).length;
    });

    expect(completedCount()).toBe(0);
    expect(executions).toBe(1);

    tasks()[0]!.done = true;
    tasks.set(tasks());

    expect(tasks()[0]!.done).toBeTrue(); // Nguon da bi sua
    expect(completedCount()).toBe(0);   // Cache van cu
    expect(executions).toBe(1);
  });

  it('update tra ve cung array khong bao thay doi', () => {
    const tasks = signal<Task[]>([{ id: 1, done: false }]);
    let executions = 0;
    const count = computed(() => {
      executions++;
      return tasks().length;
    });

    expect(count()).toBe(1);

    tasks.update(current => {
      current.push({ id: 2, done: false });
      return current; // Sai: van dung array cu
    });

    expect(tasks().length).toBe(2);
    expect(count()).toBe(1); // Dang la ket qua cached
    expect(executions).toBe(1);
  });
});
```

Các assertion `completedCount() === 0` sau khi `done` đã thành `true` là **bằng chứng lỗi**, không phải yêu cầu nghiệp vụ. Test hồi quy cho sản phẩm phải kỳ vọng phép cập nhật đúng khiến kết quả thành `1`.

Các biến thể gây lỗi tương tự:

```ts
items().push(newItem);                         // Mutate array
items().splice(0, 1);                          // Mutate array
items.update(xs => xs.sort(compareItems));     // sort mutate va tra lai xs
profile().address.city = 'Ha Noi';            // Mutate object long nhau
profile.update(p => { p.name = 'An'; return p; }); // Tra cung object
```

`asReadonly()` chỉ giới hạn API ghi của signal, **không** tự động làm object/array bên trong bất biến sâu.

## 4. Immutable update và cách kiểm thử đúng

Khi cần thay đổi collection, tạo array mới. Khi cần thay đổi một item, tạo object mới cho item đó. Với object lồng nhau, tạo mới trên toàn bộ đường dẫn dẫn tới field cần sửa.

```ts
// Them phan tu
tasks.update(current => [...current, { id: 2, done: false }]);

// Sua phan tu
tasks.update(current =>
  current.map(task =>
    task.id === 1 ? { ...task, done: true } : task,
  ),
);

// Xoa phan tu
tasks.update(current => current.filter(task => task.id !== 2));
```

Test nên khóa cả giá trị mới và tính bất biến của snapshot trước:

```ts
// immutable-update.spec.ts
import { computed, signal } from '@angular/core';

interface Task {
  id: number;
  done: boolean;
}

describe('Signal - immutable update', () => {
  it('thong bao state moi ma khong mutate snapshot cu', () => {
    const tasks = signal<Task[]>([{ id: 1, done: false }]);
    const before = tasks();
    let executions = 0;
    const completed = computed(() => {
      executions++;
      return tasks().filter(task => task.done).length;
    });

    expect(completed()).toBe(0);

    tasks.update(current =>
      current.map(task =>
        task.id === 1 ? { ...task, done: true } : task,
      ),
    );

    expect(tasks()).not.toBe(before);
    expect(tasks()[0]).not.toBe(before[0]);
    expect(before[0]!.done).toBeFalse();
    expect(tasks()[0]!.done).toBeTrue();
    expect(completed()).toBe(1);
    expect(executions).toBe(2);
  });
});
```

Với object lồng nhau, việc mutate field con rồi mới spread lớp ngoài có thể khiến snapshot cũ bị sửa và thậm chí custom comparator loại bỏ update:

```ts
interface AppState {
  profile: { name: string; city: string };
  roles: string[];
}

const state = signal<AppState>({
  profile: { name: 'An', city: 'Hue' },
  roles: ['reader'],
});

// SAI: sua profile cu truoc khi copy state
state().profile.name = 'Binh';
state.set({ ...state() });

// DUNG: tu trang thai ban dau, copy tren duong dan thay doi
state.update(current => ({
  ...current,
  profile: { ...current.profile, name: 'Binh' },
}));
```

Hai đoạn trên chỉ dùng để so sánh; **không chạy liên tiếp cả hai trong mã sản phẩm**. Test đúng phải bắt đầu từ trạng thái chưa mutate:

```ts
import { signal } from '@angular/core';

it('khong sua profile truoc khi cap nhat', () => {
  const state = signal({
    profile: { name: 'An', city: 'Hue' },
    roles: ['reader'],
  });
  const before = state();

  state.update(current => ({
    ...current,
    profile: { ...current.profile, name: 'Binh' },
  }));

  expect(before.profile.name).toBe('An');
  expect(state().profile.name).toBe('Binh');
  expect(state().profile).not.toBe(before.profile);
  expect(state().roles).toBe(before.roles); // Co the giu phan khong doi
});
```

## 5. Kiểm thử hàm `equal` tùy chỉnh

Cả `signal` và `computed` đều hỗ trợ tùy chọn `{ equal: (previous, next) => boolean }`. Khi hàm trả `true`, hai giá trị được coi là bằng nhau dù tham chiếu khác. Hữu ích khi một trạng thái thường được nhận dưới dạng object mới nhưng có nội dung tương đương.

```ts
import { computed, signal } from '@angular/core';

interface Filter {
  query: string;
  page: number;
}

const filter = signal<Filter>(
  { query: 'angular', page: 1 },
  { equal: (a, b) => a.query === b.query && a.page === b.page },
);

let executions = 0;
const requestKey = computed(() => {
  executions++;
  return filter().query + ':' + filter().page;
});

expect(requestKey()).toBe('angular:1');

filter.set({ query: 'angular', page: 1 }); // Object moi, noi dung bang
expect(requestKey()).toBe('angular:1');
expect(executions).toBe(1);

filter.set({ query: 'signals', page: 1 });
expect(requestKey()).toBe('signals:1');
expect(executions).toBe(2);
```

Comparator phải xét mọi field mà consumer quan tâm. Nếu bỏ sót một field, lần ghi mới có thể bị **loại bỏ hoàn toàn**:

```ts
const viewState = signal(
  { id: 1, mode: 'preview' },
  { equal: (a, b) => a.id === b.id }, // Sai neu mode quan trong
);

viewState.set({ id: 1, mode: 'edit' });

expect(viewState().mode).toBe('preview');
// Gia tri moi khong duoc luu vi comparator tra true.
```

Một bẫy sâu hơn là **mutate trước khi so sánh**. Ngay cả comparator kiểm tra thuộc tính cũng không cứu được trường hợp giá trị cũ đã bị sửa:

```ts
import { computed, signal } from '@angular/core';

it('equal theo field khong sua duoc mutation xay ra truoc set', () => {
  const state = signal(
    { profile: { name: 'An' } },
    { equal: (a, b) => a.profile.name === b.profile.name },
  );

  let executions = 0;
  const greeting = computed(() => {
    executions++;
    return 'Chao ' + state().profile.name;
  });

  expect(greeting()).toBe('Chao An');

  state().profile.name = 'Binh'; // Da sua "gia tri cu"
  state.set({ profile: { ...state().profile } });

  expect(state().profile.name).toBe('Binh');
  expect(greeting()).toBe('Chao An'); // Cache van cu
  expect(executions).toBe(1);
});
```

Ở thời điểm so sánh, `a.profile.name` và `b.profile.name` đều là `'Binh'` nên comparator trả về `true`. Muốn làm đúng, hãy tạo object mới từ **snapshot chưa bị mutate**.

Không mặc định cần deep equality cho mọi signal: comparator sâu có chi phí tính toán, đòi hỏi kiểm thử nhiều trường hợp, và dễ che khuất thay đổi ở một field không được so sánh.

## 6. Test ở tầng component `OnPush`

Test thuần về `computed` giải thích cơ chế. Test component bảo đảm màn hình hiển thị đúng sau khi trạng thái thay đổi. Trong template `OnPush`, Angular theo dõi signal được đọc và đánh dấu component khi signal thông báo thay đổi.

```ts
// task-counter.component.spec.ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  signal,
} from '@angular/core';
import { TestBed } from '@angular/core/testing';

interface Task {
  id: number;
  done: boolean;
}

@Component({
  selector: 'app-task-counter',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: '<output data-testid="completed">{{ completed() }}</output>',
})
class TaskCounterComponent {
  readonly tasks = signal<Task[]>([{ id: 1, done: false }]);
  readonly completed = computed(
    () => this.tasks().filter(task => task.done).length,
  );

  complete(id: number): void {
    this.tasks.update(current =>
      current.map(task =>
        task.id === id ? { ...task, done: true } : task,
      ),
    );
  }
}

describe('TaskCounterComponent', () => {
  it('hien thi gia tri moi sau immutable update', async () => {
    const fixture = TestBed.createComponent(TaskCounterComponent);
    await fixture.whenStable();

    const visibleCount = () =>
      (fixture.nativeElement as HTMLElement)
        .querySelector('output')!
        .textContent!
        .trim();

    expect(visibleCount()).toBe('0');

    fixture.componentInstance.complete(1);
    await fixture.whenStable();

    expect(visibleCount()).toBe('1');
  });

  it('minh hoa bug: mutation khong cap nhat computed va DOM', async () => {
    const fixture = TestBed.createComponent(TaskCounterComponent);
    await fixture.whenStable();

    fixture.componentInstance.tasks()[0]!.done = true;
    fixture.componentInstance.tasks.set(
      fixture.componentInstance.tasks(),
    );
    await fixture.whenStable();

    expect(fixture.componentInstance.tasks()[0]!.done).toBeTrue();
    expect(fixture.componentInstance.completed()).toBe(0);
    expect(
      (fixture.nativeElement as HTMLElement)
        .querySelector('output')!
        .textContent!
        .trim(),
    ).toBe('0');
  });
});
```

`fixture.whenStable()` chờ vòng change detection đã được lên lịch kết thúc; nó **không** khiến một mutation im lặng trở thành signal notification. Nếu UI đôi lúc tình cờ đổi do một sự kiện khác kích hoạt change detection, đó cũng không chứng minh mutation đã được theo dõi đúng. Vì vậy, luôn kiểm thử cả nguồn, consumer và DOM thay vì chỉ nhìn ảnh chụp giao diện.

Với `effect`, tránh giả định số lần chạy sẽ cập nhật ngay trong cùng call stack với `set`: effect được Angular lên lịch theo cơ chế thực thi riêng. Test equality thuần nên dùng `computed` để có điểm kiểm tra đồng bộ rõ ràng; khi test effect, sử dụng cơ chế ổn định/đồng bộ hóa của Angular TestBed đúng phiên bản thay vì chờ tùy ý bằng `setTimeout`.

## 7. Ma trận kiểm thử chống hồi quy

| Tình huống | Điều nên assert | Lỗi tìm được |
| --- | --- | --- |
| `set` cùng primitive/cùng tham chiếu | Không tính lại `computed` | Thông báo thừa |
| `set` object mới khác nội dung | Giá trị mới và consumer được tính lại | Bỏ qua thay đổi |
| `push/splice/sort` tại chỗ | Nguồn đã đổi nhưng cache vẫn cũ | Mutation im lặng |
| `update` immutable | Tham chiếu mới, kết quả đúng, snapshot cũ giữ nguyên | Mutate snapshot |
| Custom `equal` với bản sao tương đương | Không tính lại, giữ giá trị hiện tại | Comparator không hoạt động |
| Custom `equal` khi một field quan trọng khác | Giá trị mới được lưu | Comparator bỏ sót field |
| Component `OnPush` sau immutable update | DOM phản ánh giá trị mới | Kết nối state → UI sai |

Quy trình kiểm thử đáng tin cậy:

1. **Arrange:** Khởi tạo signal và consumer quan sát được.
2. **Baseline:** Đọc consumer trước để tạo cache/DOM ban đầu.
3. **Act:** Thực hiện lệnh `set/update` giống code sản xuất.
4. **Assert:** Kiểm tra nguồn, computed, lần tính, snapshot và DOM tùy phạm vi.
5. **Regression:** Giữ test mô tả mutation sai cách riêng với test khẳng định cập nhật đúng.

Khi ứng dụng sử dụng RxJS và NgRx cùng với Signals, hãy kiểm tra **mỗi ranh giới thay đổi**. Signal mặc định so sánh bằng `Object.is`, trong khi RxJS `distinctUntilChanged()` mặc định dùng `===` và có thể nhận comparator riêng. Một `Subject.next(value)` có thể phát event với cùng tham chiếu, nhưng consumer hoặc bộ lọc phía sau vẫn có thể chặn cập nhật. Tư duy immutable cũng giúp NgRx reducers và selectors làm việc nhất quán. Không đồng nhất "Observable đã emit" với "mọi Signal và view đều bắt buộc phải cập nhật".

## 8. Bài tự luyện: dự đoán kết quả

Cho đoạn mã ban đầu:

```ts
const cart = signal([
  { sku: 'A', quantity: 1 },
  { sku: 'B', quantity: 2 },
]);

let calculations = 0;
const totalQuantity = computed(() => {
  calculations++;
  return cart().reduce((sum, item) => sum + item.quantity, 0);
});

console.log(totalQuantity()); // 3; calculations = 1
```

Dự đoán `totalQuantity()` và `calculations` sau từng ca dưới đây. **Mỗi ca được chạy độc lập từ trạng thái ban đầu**.

**Ca A — mutation tại chỗ:**

```ts
cart()[0]!.quantity = 5;
cart.set(cart());
console.log(totalQuantity(), calculations);
```

**Ca B — cập nhật immutable:**

```ts
cart.update(items =>
  items.map(item =>
    item.sku === 'A' ? { ...item, quantity: 5 } : item,
  ),
);
console.log(totalQuantity(), calculations);
```

**Ca C — clone array, không thay nội dung:**

```ts
cart.update(items => [...items]);
console.log(totalQuantity(), calculations);
```

### Đáp án tự đối chiếu

- **A:** `3` và `1`. Giá trị nguồn của sản phẩm A đã thành `5`, nhưng array không có tham chiếu mới nên `computed` không được invalidated.
- **B:** `7` và `2`. Array và item A có tham chiếu mới; tổng bằng `5 + 2`. Snapshot trước đó vẫn có `quantity: 1`.
- **C:** `3` và `2`. Dù nội dung giống nhau, array mới khác theo `Object.is` nên consumer tính lại khi đọc.

**Bài mở rộng:** Thêm comparator cho `cart` so sánh từng `sku` và `quantity`, sau đó chứng minh bằng test rằng ca C không tính lại còn ca B vẫn tính lại. Thêm field `price` và một `computed` tính tổng tiền; nếu comparator bỏ qua `price` thì test nào cần thất bại để phát hiện nguy cơ?

## Ghi nhớ

- Equality quyết định **thông báo phản ứng**, không theo dõi sâu mọi mutation.
- Cùng tham chiếu sau mutation có thể tạo ra **nguồn mới nhưng cache/UI cũ**.
- Immutable update giữ snapshot trước ổn định và giúp consumer nhận diện thay đổi.
- Test nên có **giá trị, số lần tính, tham chiếu và DOM** theo cấp độ cần kiểm chứng.
- Custom `equal` chỉ an toàn khi được định nghĩa dựa trên toàn bộ dữ liệu có ý nghĩa với consumer.

**Tham khảo:** [Angular Signals — Signal equality functions](https://angular.dev/guide/signals#signal-equality-functions) và [Angular Component testing scenarios](https://angular.dev/guide/testing/components-scenarios).

