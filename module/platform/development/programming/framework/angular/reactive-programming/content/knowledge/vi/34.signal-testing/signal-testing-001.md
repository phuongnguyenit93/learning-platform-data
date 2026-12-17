# Kiểm thử giá trị ban đầu và cập nhật writable signal

Một `WritableSignal<T>` trong Angular trông đơn giản: khởi tạo bằng `signal(initialValue)`, đọc bằng `mySignal()`, ghi bằng `set(nextValue)` hoặc `update(current => nextValue)`. Nhưng ở hệ thống thực tế, một test chỉ kiểm tra “sau khi bấm nút, số tăng lên” chưa đủ để bảo vệ dữ liệu. Ta còn cần biết **giá trị ban đầu có đúng hay không**, việc ghi bằng `set` khác `update` như thế nào, những lệnh no-op có thông báo thay đổi thừa không, object/array cũ có bị mutate không, và các giá trị dẫn xuất/template có phản ánh chính xác từng bước cập nhật không.

Bài học thuộc chương **Kiểm thử Signals** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện bằng Angular Signals, RxJS và NgRx; kết hợp đồng bộ/bất đồng bộ, bảo vệ request mới nhất và kiểm thử các chuyển đổi trạng thái. **Đề bài trực tiếp** ở đây là **“Kiểm thử giá trị ban đầu và cập nhật writable signal”**. Vì thế trọng tâm là các phép khẳng định có thể chạy được trên `signal`, `WritableSignal`, `set`, `update` và trạng thái public dẫn xuất; phần RxJS/NgRx chỉ làm rõ trường hợp một luồng bất đồng bộ cuối cùng ghi vào writable state.

Ta sẽ học theo ba vòng: **unit test thuần không cần TestBed**, **test một service stateful có input validation và immutable updates**, rồi **test Angular component `OnPush` để chứng minh người dùng thực sự thấy giá trị ban đầu và thay đổi sau khi tương tác**. Các ví dụ dùng TypeScript và cú pháp kiểm thử Jasmine (`describe/it/expect`); runner khác như Jest/Vitest có thể dùng cùng ý tưởng với matcher tương đương.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Viết test xác minh `signal(initialValue)` với số, chuỗi, boolean, `null`, array, object và state union.
2. Phân biệt phép đọc `value()` với gọi `set(value)` và `update(fn)`.
3. Kiểm thử `set` thay hẳn giá trị, kể cả khi giá trị mới bằng giá trị cũ theo equality function.
4. Kiểm thử `update` nhận giá trị **hiện tại tại lúc gọi**, không phải một snapshot chụp trước đó.
5. Tạo bảng action/expected state để test nhiều lần set/update liên tiếp.
6. Giải thích equality mặc định `Object.is`, `NaN`, `+0/-0` và reference equality với object.
7. Kiểm thử equality tùy chỉnh bằng `signal(value, { equal })`, cả hành vi nên/không nên phát thay đổi.
8. Kiểm tra snapshot cũ không bị mutate khi update mảng, object và nested field.
9. Kiểm tra các nhánh không đổi giữ nguyên reference, tránh recomputation không cần thiết.
10. Xác minh một service phơi bày `Signal<T>` read-only và chỉ cho ghi qua method.
11. Kiểm thử validation/no-op khi ID không tồn tại, số lượng không hợp lệ hoặc yêu cầu trùng.
12. Quan sát `computed` dẫn xuất thay đổi từ writable source mà **không tự tạo writable state thứ hai**.
13. Test component `OnPush` hiển thị giá trị ban đầu và cập nhật qua click/input.
14. Hiểu khi nào dùng `fixture.whenStable()`, `fixture.detectChanges()`, `fakeAsync/tick` hoặc `HttpTestingController`.
15. Phân biệt cập nhật Signal đồng bộ với lịch chạy effect, change detection và Observable.
16. Tổ chức fixture và state factory để tránh test phụ thuộc nhau.
17. Kiểm thử trường hợp kết quả HTTP cũ không được phép ghi đè writable signal mới hơn.
18. Xây checklist kiểm thử thực tế, nhận diện anti-pattern và tự làm bài tập kèm đáp án.

## 1. Cần chứng minh những gì khi kiểm thử WritableSignal?

Một lệnh test tưởng đơn giản:

~~~ts
import { signal } from '@angular/core';

it('tăng bộ đếm', () => {
  const count = signal(0);
  count.update(value => value + 1);

  expect(count()).toBe(1);
});
~~~

Điều này đúng nhưng chưa trả lời:

- Trạng thái trước khi update có đúng `0` không?
- `update` có đọc chính giá trị mới nhất không?
- Khi gọi `set(1)` rồi `update(+1)`, kết quả là bao nhiêu?
- Nếu `set` bằng chính giá trị hiện tại, consumer có cần được thông báo không?
- Với object chứa counter, những nhánh không đổi có bị clone hoặc mutate không?
- Nếu component đọc Signal qua template, DOM có hiển thị đúng sau change detection không?

Bộ test tốt xác minh **hợp đồng của state owner**, không nhất thiết viết lại mọi test cho thư viện Angular.

### 1.1. Bốn tầng quan sát

| Tầng | Nơi assert | Câu hỏi được trả lời |
| --- | --- | --- |
| Giá trị gốc | `expect(count())` | Initial value và state sau thao tác đúng chưa? |
| Chuyển trạng thái | Chuỗi `set/update` | Action nào dẫn đến giá trị nào? |
| Tham chiếu/bất biến | `toBe` / `not.toBe` | State trước có bị mutate không? |
| Người dùng nhìn thấy | DOM trong `TestBed` | Angular template có hiển thị đúng không? |

Với `computed`/effect/RxJS, có thêm tầng **thời điểm thông báo và kết quả bất đồng bộ**. Không trộn việc kiểm tra giá trị đồng bộ của `count()` với việc kỳ vọng DOM hoặc effect đã chạy ngay trong cùng câu lệnh.

### 1.2. Invariant và transition

- **Invariant:** “số lượng item không âm”; “không có hai item trùng ID”; “tổng tiền không âm”.
- **Transition:** “đang ở 2, gọi increment thì thành 3”; “đang ở 3, gọi set(0) thì thành 0”.
- **Boundary:** “đầu vào không hợp lệ không thay đổi state và không làm phát thêm request”.

Một test có ích nên nói rõ ít nhất một invariant hoặc transition mà người dùng/nghiệp vụ cần bảo đảm.

### 1.3. Chọn cấp kiểm thử nhỏ nhất

Để test một `signal(0)` thuần, **không cần** Angular TestBed, HTTP mock, browser hay component fixture. Chỉ dùng TestBed khi có DI, lifecycle, template/change detection hoặc Angular context cần thiết. Unit test nhỏ cho phép phát hiện lỗi logic nhanh, còn test DOM cho biết code thực sự tích hợp với Angular.

## 2. Bản chất `WritableSignal<T>` và các API cần test

~~~ts
import {
  signal,
  Signal,
  WritableSignal,
} from '@angular/core';

const count: WritableSignal<number> = signal(0);

const readOnlyView: Signal<number> = count.asReadonly();

const before = count();       // 0.
count.set(5);                 // Ghi giá trị mới.
count.update(n => n + 1);     // Dựa trên giá trị hiện hành.

const after = readOnlyView(); // 6.
~~~

- `signal(0)` tạo writable signal với giá trị ban đầu.
- `count()` đọc synchronously giá trị hiện tại.
- `count.set(5)` đề nghị thay giá trị hiện hành bằng 5.
- `count.update(fn)` tính next từ giá trị hiện hành tại thời điểm gọi.
- `count.asReadonly()` trả Signal chỉ đọc ở API, phản ánh thay đổi của nguồn gốc.

### 2.1. Đồng bộ của `set/update` không đồng nghĩa effect chạy ngay

~~~ts
const count = signal(0);

count.set(1);

expect(count()).toBe(1); // Đọc ngay được giá trị mới.
~~~

Nếu một Angular `effect` hoặc template đang quan sát `count`, việc chạy callback/render có thể được lên lịch riêng. **Không cần chờ `fixture.whenStable()` để đọc `count()` sau `set`**, nhưng phải đồng bộ lịch khi assert DOM/effect behavior.

### 2.2. `WritableSignal` khác `computed`

~~~ts
import { computed, signal } from '@angular/core';

const count = signal(2);
const double = computed(() => count() * 2);

expect(double()).toBe(4);

count.set(3);
expect(double()).toBe(6);
~~~

`double` là `Signal<number>` read-only được dẫn xuất từ `count`. Nó **không** có `set`/`update`; test nên đổi writable nguồn rồi đọc computed, không ép kiểu để ghi computed.

### 2.3. Không dựa vào phương thức `mutate` từ tutorial cũ

API `WritableSignal` hiện hành tập trung vào `set`, `update`, `asReadonly`. Một số tutorial cũ có nhắc `mutate`; đừng đưa method không có trong interface hiện hành vào snippet mới. Với array/object, `update` phải trả reference mới khi nội dung thay đổi.

## 3. Unit test tối thiểu: initial value trước mọi thao tác

~~~ts
import { signal } from '@angular/core';

describe('WritableSignal<number>', () => {
  it('khởi tạo count bằng 0', () => {
    const count = signal(0);

    expect(count()).toBe(0);
  });
});
~~~

Đây không chỉ là test “cho có”: giá trị ban đầu có thể ảnh hưởng trực tiếp đến hiển thị, điều kiện bật nút, phép tính tiền và logic tải dữ liệu.

### 3.1. Kiểm tra các kiểu dữ liệu khác nhau

~~~ts
it('giá trị ban đầu khớp kiểu miền dữ liệu', () => {
  const enabled = signal(false);
  const query = signal('');
  const selectedId = signal<string | null>(null);
  const tags = signal<readonly string[]>([]);

  expect(enabled()).toBeFalse();
  expect(query()).toBe('');
  expect(selectedId()).toBeNull();
  expect(tags()).toEqual([]);
});
~~~

Chú ý khác nhau giữa `toEqual([])` và `toBe([])`: một array literal `[]` mới không cùng reference với array đang lưu; với array/object, `toEqual` dùng để kiểm tra cấu trúc/value, `toBe` cho reference identity.

### 3.2. Initial value là một object

~~~ts
interface UserPreferences {
  readonly theme: 'light' | 'dark';
  readonly notificationsEnabled: boolean;
}

it('khởi tạo preferences đầy đủ', () => {
  const preferences = signal<UserPreferences>({
    theme: 'light',
    notificationsEnabled: true,
  });

  expect(preferences()).toEqual({
    theme: 'light',
    notificationsEnabled: true,
  });
});
~~~

Test nên assert những field cần thiết cho hợp đồng, không chỉ `expect(preferences()).toBeTruthy()` — một object sai field vẫn truthy.

### 3.3. Không assert implementation detail ngẫu nhiên

Nếu initial value là `new Date()` trong constructor, test chính xác millisecond sẽ rất giòn và không deterministic. Tốt hơn dùng giá trị đầu vào cố định hoặc injectable clock, rồi assert mốc thời gian được định nghĩa rõ.

## 4. Kiểm thử `set`: đặt giá trị mới trực tiếp

~~~ts
it('set thay hẳn giá trị hiện tại', () => {
  const count = signal(0);

  expect(count()).toBe(0);

  count.set(10);
  expect(count()).toBe(10);

  count.set(-2);
  expect(count()).toBe(-2);

  count.set(0);
  expect(count()).toBe(0);
});
~~~

`set` không phải `count += value`; mỗi lần set đưa vào **giá trị đích**, không cộng dồn.

### 4.1. Test kiểu boolean

~~~ts
it('set boolean thể hiện ý định bật/tắt', () => {
  const open = signal(false);

  open.set(true);
  expect(open()).toBeTrue();

  open.set(false);
  expect(open()).toBeFalse();
});
~~~

Nếu action là “mở dialog”, `open.set(true)` thường diễn đạt đúng hơn `open.update(value => !value)` — gọi action hai lần vẫn mở, không tự đóng.

### 4.2. Test giá trị biên

~~~ts
it('signal bản thân không tự validate nghiệp vụ', () => {
  const quantity = signal(1);

  quantity.set(-100);

  // Đây là hành vi Signal hợp lệ về API.
  expect(quantity()).toBe(-100);
});
~~~

Nếu nghiệp vụ yêu cầu quantity không âm hoặc tối thiểu 1, phải viết **method bao quanh** `set` để kiểm tra. Không viết test giả định Angular tự chặn các giá trị không hợp lệ.

### 4.3. Test set chuỗi rỗng và null có chủ đích

~~~ts
it('set null xóa lựa chọn hiện hành', () => {
  const selectedId = signal<string | null>('p1');

  selectedId.set(null);

  expect(selectedId()).toBeNull();
});
~~~

`null` có thể là một state hợp lệ “chưa chọn”; không đồng nghĩa lỗi. Thiết kế union/type rõ rồi test expected value cụ thể.

## 5. Kiểm thử `update`: tính từ giá trị hiện tại

~~~ts
it('update tăng giảm dựa trên trạng thái hiện hành', () => {
  const count = signal(3);

  count.update(value => value + 2);
  expect(count()).toBe(5);

  count.update(value => value * 4);
  expect(count()).toBe(20);

  count.update(value => value - 7);
  expect(count()).toBe(13);
});
~~~

Điểm quan trọng: mỗi `update` nhận **giá trị hiện hành**, không nhận giá trị ban đầu cố định 3.

### 5.1. Test callback nhận đúng giá trị hiện tại

~~~ts
it('updater đọc đúng giá trị trước mỗi lần gọi', () => {
  const count = signal(2);
  const seen: number[] = [];

  count.update(previous => {
    seen.push(previous);
    return previous + 1;
  });

  count.set(10);

  count.update(previous => {
    seen.push(previous);
    return previous * 2;
  });

  expect(seen).toEqual([2, 10]);
  expect(count()).toBe(20);
});
~~~

Dùng biến `seen` để kiểm tra input callback trong test là được; **không** đưa side effect như HTTP/analytics vào production updater. Updater nên thuần.

### 5.2. Không snapshot state trước rồi dùng khi commit

~~~ts
// Sai khi có thao tác khác xen giữa:
const count = signal(1);
const old = count();

count.set(7);
count.set(old + 1); // Ghi 2, mất cập nhật thành 7.
~~~

Thay bằng:

~~~ts
count.update(current => current + 1);

expect(count()).toBe(8);
~~~

Tất nhiên, nếu operation nghiệp vụ yêu cầu “khôi phục về snapshot 1”, set(1) là đúng. Test phải nói rõ lệnh là **reset**, **increment** hay **overwrite**.

### 5.3. Update và toán tử nhiều bước

~~~ts
it('set và update có thứ tự xác định', () => {
  const count = signal(1);

  count.update(n => n + 2); // 3
  count.set(5);             // 5
  count.update(n => n * 2); // 10

  expect(count()).toBe(10);
});
~~~

Một cách debug hiệu quả là lập bảng action/state trước khi viết assertion:

| Bước | Hành động | Giá trị mong đợi |
| --- | --- | ---: |
| 0 | Khởi tạo `signal(1)` | 1 |
| 1 | `update(n => n + 2)` | 3 |
| 2 | `set(5)` | 5 |
| 3 | `update(n => n * 2)` | 10 |

## 6. Equality mặc định: `Object.is` và no-op

Writable signals mặc định sử dụng equality theo `Object.is`. Khi giá trị mới được coi là **bằng** giá trị cũ, các consumer phụ thuộc không cần bị invalidated vì một “thay đổi” giả.

~~~ts
import { computed, signal } from '@angular/core';

it('set cùng primitive không làm computed tính lại', () => {
  const count = signal(5);
  let evaluations = 0;

  const doubled = computed(() => {
    evaluations += 1;
    return count() * 2;
  });

  // computed lazy: lần đọc đầu mới tính.
  expect(evaluations).toBe(0);
  expect(doubled()).toBe(10);
  expect(evaluations).toBe(1);

  count.set(5);
  expect(doubled()).toBe(10);
  expect(evaluations).toBe(1);

  count.set(6);
  expect(doubled()).toBe(12);
  expect(evaluations).toBe(2);
});
~~~

Đây là test **hành vi được quan sát của computed khi đọc**, không phải khẳng định Angular không gọi bất cứ logic nội bộ nào.

### 6.1. Những trường hợp thú vị của `Object.is`

~~~ts
it('NaN bằng NaN đối với equality mặc định', () => {
  const value = signal(Number.NaN);

  expect(Number.isNaN(value())).toBeTrue();

  value.set(Number.NaN);

  expect(Number.isNaN(value())).toBeTrue();
});
~~~

`Object.is(Number.NaN, Number.NaN)` là `true`, khác so sánh `NaN === NaN`.

~~~ts
it('+0 và -0 là hai giá trị khác theo Object.is', () => {
  const value = signal(0);

  expect(Object.is(value(), 0)).toBeTrue();

  value.set(-0);

  expect(Object.is(value(), -0)).toBeTrue();
});
~~~

Để chứng minh **invalidation** vì `+0` và `-0`, hãy dùng một computed có counter:

~~~ts
it('set -0 làm invalidated nguồn +0', () => {
  const value = signal(0);
  let runs = 0;
  const reciprocal = computed(() => {
    runs += 1;
    return 1 / value();
  });

  expect(reciprocal()).toBe(Infinity);
  value.set(-0);
  expect(reciprocal()).toBe(-Infinity);
  expect(runs).toBe(2);
});
~~~

### 6.2. `update` callback có thể chạy dù kết quả bằng cũ

~~~ts
it('update callback chạy, nhưng trả cùng giá trị là no-op', () => {
  const count = signal(4);
  let callbackCalls = 0;
  let computedCalls = 0;

  const squared = computed(() => {
    computedCalls++;
    return count() ** 2;
  });

  expect(squared()).toBe(16);

  count.update(previous => {
    callbackCalls++;
    return previous;
  });

  expect(callbackCalls).toBe(1);
  expect(squared()).toBe(16);
  expect(computedCalls).toBe(1);
});
~~~

Đừng coi no-op equality là cơ chế loại bỏ việc **thực thi updater callback**; nó chủ yếu ngăn consumer bị thông báo một giá trị bằng cũ.

## 7. Object/array: giá trị bằng nhau không nhất thiết là cùng reference

~~~ts
it('mảng mới cùng nội dung vẫn là reference khác', () => {
  const tasks = signal<readonly string[]>(['a']);

  const before = tasks();

  tasks.set(['a']);

  const after = tasks();

  expect(after).toEqual(['a']);
  expect(after).not.toBe(before);
});
~~~

Mặc định `Object.is` so identity của object/array. Hai mảng khác reference dù cùng phần tử vẫn được coi là khác.

### 7.1. Test computed invalidation theo reference

~~~ts
it('set object mới làm computed đọc lại', () => {
  const user = signal({ name: 'An' });
  let runs = 0;

  const label = computed(() => {
    runs++;
    return user().name;
  });

  expect(label()).toBe('An');
  expect(runs).toBe(1);

  user.set({ name: 'An' });

  expect(label()).toBe('An');
  expect(runs).toBe(2);
});
~~~

Lưu ý: **label giá trị cuối vẫn là 'An'**; khi đọc, projector có thể chạy lại do object input thay reference. Test này không có nghĩa mọi consumer ngoài cùng sẽ re-render vô ích: equality ở computed/read chain có thể có tác động riêng.

### 7.2. Vì sao mutation tại chỗ là lỗi?

~~~ts
const items = signal<{ id: string; done: boolean }[]>([
  { id: 't1', done: false },
]);

const before = items();

before[0].done = true; // Mutate object đang được state giữ.
items.set(before);      // Cùng reference, có thể không notify!
~~~

Lệnh `set(before)` không tạo object/reference mới. Những consumer theo signal có thể không được invalidated mặc dù bên trong object đã bị sửa; snapshot test cũng bị phá vì state “trước” đã thay đổi.

### 7.3. Sửa đúng bằng immutable update

~~~ts
items.update(current => current.map(item =>
  item.id === 't1'
    ? { ...item, done: true }
    : item,
));

expect(items()[0].done).toBeTrue();
~~~

Một array mới và một object item mới được tạo ở đường dẫn thay đổi. Với code production, nên dùng `readonly` trong model để compiler giúp phát hiện mutation.

## 8. Test equality tùy chỉnh: kiểm tra đúng hợp đồng

Angular hỗ trợ `signal(value, { equal })`. Chỉ dùng custom equality khi có **quy tắc tương đương rõ ràng**, vì equality có thể bỏ qua update mà consumer thực ra quan tâm.

~~~ts
interface SearchFilter {
  readonly term: string;
  readonly page: number;
}

function sameFilter(a: SearchFilter, b: SearchFilter): boolean {
  return a.term === b.term && a.page === b.page;
}

it('custom equal bỏ qua object mới có nội dung tương đương', () => {
  const filter = signal<SearchFilter>(
    { term: 'angular', page: 1 },
    { equal: sameFilter },
  );

  const before = filter();

  filter.set({ term: 'angular', page: 1 });

  // Update bị coi là bằng, source giữ value cũ.
  expect(filter()).toBe(before);

  filter.set({ term: 'angular', page: 2 });

  expect(filter().page).toBe(2);
  expect(filter()).not.toBe(before);
});
~~~

### 8.1. Custom equality không phải deep merge

`equal` trả boolean để quyết định hai giá trị có được xem là khác nhau không. Nó không ghép object, không clone nested field, không giải quyết race từ HTTP.

### 8.2. Test comparer bỏ sót field

~~~ts
interface FilterWithSort {
  readonly term: string;
  readonly sort: 'title' | 'date';
}

// Sai nếu UI cũng quan tâm sort:
const equalOnlyTerm = (
  a: FilterWithSort,
  b: FilterWithSort,
) => a.term === b.term;
~~~

Nếu set `{term:'angular',sort:'date'}` sau `{term:'angular',sort:'title'}`, comparer sai có thể chặn update `sort`. Test phải bao phủ **tất cả trường có nghĩa**:

~~~ts
it('equality không được nuốt thay đổi sort', () => {
  const filter = signal<FilterWithSort>(
    { term: 'angular', sort: 'title' },
    {
      equal: (a, b) =>
        a.term === b.term && a.sort === b.sort,
    },
  );

  filter.set({ term: 'angular', sort: 'date' });

  expect(filter().sort).toBe('date');
});
~~~

### 8.3. Custom equality với dữ liệu mutable có rủi ro lớn

Nếu chính object cũ bị mutate trước khi `set`, comparer sẽ so với **giá trị cũ đã bị sửa**, có thể cho kết quả “bằng” và che lỗi. Vì vậy quy tắc bất biến vẫn áp dụng cho `signal(...,{equal})`.

### 8.4. Chọn điều nên assert

Đừng spy vào implementation nội bộ của Angular. Hãy assert giá trị `signal()`, reference khi có contract, và số lần computed derivation chạy khi bạn muốn kiểm tra tính chất invalidation.

## 9. Khi test chỉ cần Signal thuần, không thêm TestBed

Một bảng ngắn:

| Trường hợp | Dùng TestBed? | Vì sao |
| --- | --- | --- |
| `signal(0)` initial | Không | Đọc đồng bộ |
| `set` / `update` với số | Không | Pure logic |
| Object/array immutable update | Không | So giá trị/reference |
| `computed` lazy/memoization thuần | Không | Đọc trực tiếp |
| Service không có Angular injection | Không bắt buộc | Có thể `new Service()` |
| Service có `inject(HttpClient)` | Có | Cần DI context |
| Component template OnPush | Có | Cần fixture/DOM/change detection |
| Test Angular `effect` scheduling | Thường có | Cần injection/scheduler |
| HttpClient request/cancel | Có | Cần HTTP testing providers |

### 9.1. Tránh test quá rộng

Một test vừa mount component, gửi HTTP, nhập form, thay route, click và assert computed count có thể rất khó debug. Tách tests theo lớp: **Signal update**, **state service**, **component DOM**, **async integration**. Sau đó giữ một hoặc hai integration tests chính để chứng minh toàn luồng.

### 9.2. Không tái sử dụng writable signal ở module scope giữa tests

~~~ts
// Anti-pattern: signal shared có thể giữ value từ test trước.
const sharedCounter = signal(0);
~~~

Khi test A tăng counter, test B kỳ vọng initial 0 có thể fail theo thứ tự chạy. Tạo Signal trong từng `it` hoặc dùng `beforeEach` tạo instance mới.

### 9.3. Factory cho initial state object

~~~ts
interface BoxState {
  readonly items: readonly string[];
  readonly meta: {
    readonly version: number;
  };
}

function makeInitialBoxState(): BoxState {
  return {
    items: [],
    meta: { version: 0 },
  };
}
~~~

Một factory giúp mỗi test nhận object/array ban đầu riêng. Nếu dùng một object literal initial chung chứa nested mutable data, một code lỗi mutation có thể ảnh hưởng nhiều test dù store được tạo mới.


## 10. Ví dụ thực hành: BasketState và các bất biến cần giữ

Giả sử Angular có giỏ hàng cho một phiên đặt thuê. Giỏ chứa danh sách dòng hàng, số tiền vận chuyển theo đơn vị **xu** (integer cents), ID đang chọn và tùy chọn hiển thị.

Quy tắc nghiệp vụ:

- Ban đầu danh sách rỗng, phí vận chuyển 0, không chọn dòng nào, màn hình ở chế độ `compact=false`.
- ID dòng hàng phải không rỗng, duy nhất trong giỏ.
- `unitPriceCents` là số nguyên không âm.
- `quantity` là số nguyên từ 1 đến 99.
- Thêm dòng đã có ID: từ chối, state không đổi.
- Cập nhật cùng quantity: no-op, không clone state.
- Tăng quantity vượt 99: bị từ chối.
- Xóa dòng đang chọn: đồng thời đưa `selectedId` về `null`.
- Sửa flag `giftWrap` hoặc danh sách `labels`: không mutate nested object/array trước đó.
- Tổng trước phí = tổng `quantity * unitPriceCents`; tổng sau phí = subtotal + shipping.
- State chỉ được ghi qua methods public; các Signal public có thể đọc nhưng không có `set/update`.

Đây là các **hợp đồng test được**, không phải các tính năng tự có của `signal`.

### 10.1. Định nghĩa dữ liệu

~~~ts
// basket.models.ts
export interface BasketLine {
  readonly id: string;
  readonly name: string;
  readonly unitPriceCents: number;
  readonly quantity: number;
  readonly options: {
    readonly giftWrap: boolean;
    readonly labels: readonly string[];
  };
}

export interface BasketStateModel {
  readonly lines: readonly BasketLine[];
  readonly shippingCents: number;
  readonly selectedId: string | null;
  readonly display: {
    readonly compact: boolean;
    readonly sortBy: 'name' | 'price';
  };
}

export function makeInitialBasket(): BasketStateModel {
  return {
    lines: [],
    shippingCents: 0,
    selectedId: null,
    display: {
      compact: false,
      sortBy: 'name',
    },
  };
}
~~~

### 10.2. Vì sao dùng factory?

`makeInitialBasket()` tạo array và nested object **mới** cho mỗi instance. Nếu khai báo `const INITIAL = {lines:[], display:{...}}` rồi một đoạn code sai mutate sâu, nhiều test/instance có thể chia sẻ reference bị hỏng.

### 10.3. Vì sao cent thay vì số thực tiền tệ?

Số nguyên cent giúp test có kỳ vọng số học rõ ràng hơn các phép tính floating-point không chính xác. Với tiền tệ nhiều quy tắc quy đổi, rounding và thuế, cần model chuyên dụng; bài này chỉ dùng cent để tập trung vào writable signal.

## 11. Implement BasketState: private writable, public readonly

~~~ts
// basket.state.ts
import {
  Injectable,
  computed,
  signal,
} from '@angular/core';
import {
  BasketLine,
  BasketStateModel,
  makeInitialBasket,
} from './basket.models';

@Injectable()
export class BasketState {
  private readonly _basket = signal<BasketStateModel>(
    makeInitialBasket(),
  );

  // Public Signal<T>: đọc được, không có set/update.
  readonly basket = this._basket.asReadonly();

  readonly lines = computed(() => this.basket().lines);

  readonly lineCount = computed(() =>
    this.lines().length,
  );

  readonly unitCount = computed(() =>
    this.lines().reduce(
      (sum, line) => sum + line.quantity,
      0,
    ),
  );

  readonly subtotalCents = computed(() =>
    this.lines().reduce(
      (sum, line) =>
        sum + line.unitPriceCents * line.quantity,
      0,
    ),
  );

  readonly totalCents = computed(() =>
    this.subtotalCents() + this.basket().shippingCents,
  );

  readonly selectedLine = computed(() => {
    const { lines, selectedId } = this.basket();

    if (selectedId === null) {
      return undefined;
    }

    return lines.find(line => line.id === selectedId);
  });

  readonly visibleLines = computed(() => {
    const { lines, display } = this.basket();
    const copy = [...lines];

    if (display.sortBy === 'price') {
      return copy.sort((a, b) =>
        a.unitPriceCents - b.unitPriceCents ||
        a.id.localeCompare(b.id),
      );
    }

    return copy.sort((a, b) =>
      a.name.localeCompare(b.name) ||
      a.id.localeCompare(b.id),
    );
  });

  setShippingCents(value: number): boolean {
    if (
      !Number.isSafeInteger(value) ||
      value < 0 ||
      this.basket().shippingCents === value
    ) {
      return false;
    }

    this._basket.update(current => ({
      ...current,
      shippingCents: value,
    }));

    return true;
  }

  addLine(input: BasketLine): boolean {
    if (
      input.id.trim().length === 0 ||
      input.name.trim().length === 0 ||
      !Number.isSafeInteger(input.unitPriceCents) ||
      input.unitPriceCents < 0 ||
      !Number.isInteger(input.quantity) ||
      input.quantity < 1 ||
      input.quantity > 99 ||
      this.lines().some(line => line.id === input.id)
    ) {
      return false;
    }

    // Snapshot ở ranh giới: không lưu mảng labels mutable
    // mà caller có thể tiếp tục sửa.
    const line: BasketLine = {
      ...input,
      options: {
        ...input.options,
        labels: [...input.options.labels],
      },
    };

    this._basket.update(current => ({
      ...current,
      lines: [...current.lines, line],
    }));

    return true;
  }

  setQuantity(id: string, quantity: number): boolean {
    if (
      !Number.isInteger(quantity) ||
      quantity < 1 ||
      quantity > 99
    ) {
      return false;
    }

    const existing = this.lines().find(line => line.id === id);

    if (!existing || existing.quantity === quantity) {
      return false;
    }

    this._basket.update(current => ({
      ...current,
      lines: current.lines.map(line =>
        line.id === id
          ? { ...line, quantity }
          : line,
      ),
    }));

    return true;
  }

  increaseQuantity(id: string): boolean {
    const existing = this.lines().find(line => line.id === id);

    if (!existing || existing.quantity >= 99) {
      return false;
    }

    return this.setQuantity(id, existing.quantity + 1);
  }

  setGiftWrap(id: string, giftWrap: boolean): boolean {
    const existing = this.lines().find(line => line.id === id);

    if (
      !existing ||
      existing.options.giftWrap === giftWrap
    ) {
      return false;
    }

    this._basket.update(current => ({
      ...current,
      lines: current.lines.map(line =>
        line.id === id
          ? {
              ...line,
              options: {
                ...line.options,
                giftWrap,
              },
            }
          : line,
      ),
    }));

    return true;
  }

  addLabel(id: string, rawLabel: string): boolean {
    const label = rawLabel.trim();
    const existing = this.lines().find(line => line.id === id);

    if (
      !existing ||
      label.length === 0 ||
      existing.options.labels.includes(label)
    ) {
      return false;
    }

    this._basket.update(current => ({
      ...current,
      lines: current.lines.map(line =>
        line.id === id
          ? {
              ...line,
              options: {
                ...line.options,
                labels: [
                  ...line.options.labels,
                  label,
                ],
              },
            }
          : line,
      ),
    }));

    return true;
  }

  selectLine(id: string | null): boolean {
    const current = this.basket();

    if (current.selectedId === id) {
      return false;
    }

    if (
      id !== null &&
      !current.lines.some(line => line.id === id)
    ) {
      return false;
    }

    this._basket.update(state => ({
      ...state,
      selectedId: id,
    }));

    return true;
  }

  removeLine(id: string): boolean {
    if (!this.lines().some(line => line.id === id)) {
      return false;
    }

    // Hai field có quan hệ được đổi trong một update.
    this._basket.update(current => ({
      ...current,
      lines: current.lines.filter(line => line.id !== id),
      selectedId:
        current.selectedId === id
          ? null
          : current.selectedId,
    }));

    return true;
  }

  setCompact(compact: boolean): boolean {
    if (this.basket().display.compact === compact) {
      return false;
    }

    this._basket.update(current => ({
      ...current,
      display: {
        ...current.display,
        compact,
      },
    }));

    return true;
  }

  setSortBy(sortBy: 'name' | 'price'): boolean {
    if (this.basket().display.sortBy === sortBy) {
      return false;
    }

    this._basket.update(current => ({
      ...current,
      display: {
        ...current.display,
        sortBy,
      },
    }));

    return true;
  }

  reset(): void {
    this._basket.set(makeInitialBasket());
  }
}
~~~

### 11.1. Tách quyền đọc và quyền ghi

`_basket` là writable signal **private**. Component/test integration được phép đọc `basket()`, `lines()`, `unitCount()` và gọi các methods như `setQuantity`; không được `basket.set(...)` trực tiếp.

### 11.2. Update bất biến

- `addLine`: tạo `lines` array mới, snapshot nested labels đầu vào.
- `setQuantity`: tạo array mới và object line mới cho ID cần sửa.
- `setGiftWrap`: tạo array → line → options mới.
- `addLabel`: tạo array → line → options → labels mới.
- `removeLine`: cùng một `update` sửa array và ID đang chọn.
- `setCompact`: chỉ copy `display`, giữ reference `lines`.

### 11.3. Ranh giới giả định về input

`addLine` kiểm tra những giá trị thiết yếu, nhưng ứng dụng thật có thể cần validate trùng labels, currency, giá từ server, quyền thêm và giới hạn tổng tiền. Ví dụ tập trung vào nguyên tắc test writable state và **không coi client validation là cơ chế bảo mật**.

### 11.4. Vì sao `reset` dùng `set` còn các method khác dùng `update`?

`reset` thay toàn snapshot bằng một initial snapshot mới: dùng `set` diễn đạt rõ. Các thao tác dựa trên giá trị trước cần `update(current => ...)` để duy trì chuyển trạng thái thuần.

## 12. Test bộ initial state của BasketState

Tạo instance mới trong từng test:

~~~ts
// basket.state.spec.ts
import { BasketState } from './basket.state';
import { BasketLine } from './basket.models';

const laptop: BasketLine = {
  id: 'l1',
  name: 'Laptop',
  unitPriceCents: 12_500,
  quantity: 2,
  options: {
    giftWrap: false,
    labels: ['electronics'],
  },
};

const camera: BasketLine = {
  id: 'c1',
  name: 'Camera',
  unitPriceCents: 8_000,
  quantity: 1,
  options: {
    giftWrap: false,
    labels: [],
  },
};

describe('BasketState - initial', () => {
  it('bắt đầu từ state rỗng đầy đủ', () => {
    const state = new BasketState();

    expect(state.basket()).toEqual({
      lines: [],
      shippingCents: 0,
      selectedId: null,
      display: {
        compact: false,
        sortBy: 'name',
      },
    });

    expect(state.lines()).toEqual([]);
    expect(state.lineCount()).toBe(0);
    expect(state.unitCount()).toBe(0);
    expect(state.subtotalCents()).toBe(0);
    expect(state.totalCents()).toBe(0);
    expect(state.selectedLine()).toBeUndefined();
    expect(state.visibleLines()).toEqual([]);
  });
});
~~~

### 12.1. Kiểm tra toàn state hay từng field?

- `toEqual({...})` cho toàn state: nhanh chóng phát hiện initial thiếu hoặc sai một field thiết yếu.
- Assertions trên computed: chứng minh các giá trị dẫn xuất cũng có initial hợp lệ.
- Với test quy mô lớn, có thể tách test initial model và test derived initial để failure rõ hơn.

Đừng hardcode toàn bộ state trong mọi test update; một test initial chuẩn và các tests transition ngắn giúp giảm duplication.

### 12.2. Hai instances phải không dùng chung nested references

~~~ts
it('mỗi BasketState có initial snapshot riêng', () => {
  const first = new BasketState();
  const second = new BasketState();

  expect(first.basket()).toEqual(second.basket());

  expect(first.basket()).not.toBe(second.basket());
  expect(first.lines()).not.toBe(second.lines());
  expect(first.basket().display)
    .not.toBe(second.basket().display);

  first.setShippingCents(700);
  expect(first.basket().shippingCents).toBe(700);
  expect(second.basket().shippingCents).toBe(0);
});
~~~

Nếu code dùng một initial object dùng chung và update mutation, test cô lập có thể phát hiện. Với immutable model, việc có cùng reference ban đầu không luôn gây lỗi, nhưng mỗi instance độc lập giúp rủi ro thấp hơn và contract rõ hơn.

### 12.3. Không dựa vào thứ tự chạy tests

Không khai báo một `const state = new BasketState()` ngoài `it` rồi các test chia sẻ nếu bạn muốn kiểm thử trạng thái ban đầu. Khi tests chạy ngẫu nhiên hoặc song song, một test thay state có thể khiến test khác thất bại.

## 13. Test `set` bằng method có validation

Bài 4 cho thấy `signal.set` không tự validate. Với BasketState, `setShippingCents` là API nghiệp vụ sử dụng `update`; ta test cả input hợp lệ và không hợp lệ.

~~~ts
it('đặt phí vận chuyển hợp lệ, tổng tăng đúng', () => {
  const state = new BasketState();

  expect(state.setShippingCents(500)).toBeTrue();

  expect(state.basket().shippingCents).toBe(500);
  expect(state.totalCents()).toBe(500);

  expect(state.setShippingCents(0)).toBeTrue();

  expect(state.basket().shippingCents).toBe(0);
  expect(state.totalCents()).toBe(0);
});
~~~

### 13.1. Test validation trả false, state/reference không đổi

~~~ts
it('từ chối phí âm, thập phân, NaN, Infinity', () => {
  const state = new BasketState();
  const before = state.basket();

  for (const value of [
    -1,
    5.5,
    Number.NaN,
    Infinity,
    -Infinity,
  ]) {
    expect(state.setShippingCents(value)).toBeFalse();
    expect(state.basket()).toBe(before);
  }

  expect(state.totalCents()).toBe(0);
});
~~~

`Number.isSafeInteger` ngăn cả số vượt phạm vi integer an toàn; cần điều chỉnh policy theo backend nếu phí có đơn vị khác.

### 13.2. Test set cùng giá trị là no-op

~~~ts
it('đặt cùng shipping không thay state reference', () => {
  const state = new BasketState();

  const before = state.basket();

  expect(state.setShippingCents(0)).toBeFalse();
  expect(state.basket()).toBe(before);

  expect(state.setShippingCents(250)).toBeTrue();
  const next = state.basket();

  expect(state.setShippingCents(250)).toBeFalse();
  expect(state.basket()).toBe(next);
});
~~~

Đây là kiểm thử contract **no-op của method**, không chỉ equality của Signal. Nếu implementation tạo object mới dù phí không đổi, test reference sẽ báo ngay.

## 14. Test `update` trên collection: add, count và total

~~~ts
it('addLine cập nhật lineCount, unitCount và tiền', () => {
  const state = new BasketState();

  expect(state.addLine(laptop)).toBeTrue();

  expect(state.lineCount()).toBe(1);
  expect(state.unitCount()).toBe(2);
  expect(state.subtotalCents()).toBe(25_000);
  expect(state.totalCents()).toBe(25_000);

  expect(state.addLine(camera)).toBeTrue();

  expect(state.lineCount()).toBe(2);
  expect(state.unitCount()).toBe(3);
  expect(state.subtotalCents()).toBe(33_000);
  expect(state.totalCents()).toBe(33_000);
});
~~~

Ở đây:

- Laptop: 12.500 xu × 2 = 25.000 xu.
- Camera: 8.000 xu × 1 = 8.000 xu.
- Tổng: 33.000 xu.

Các số được tính từ giá trị cố định, không dùng dữ liệu HTTP hoặc clock.

### 14.1. Test duplicate ID không ghi thêm dòng

~~~ts
it('addLine trùng ID bị từ chối và không clone state', () => {
  const state = new BasketState();

  expect(state.addLine(laptop)).toBeTrue();

  const before = state.basket();
  const linesBefore = state.lines();

  expect(state.addLine({
    ...laptop,
    name: 'Tên khác cùng ID',
  })).toBeFalse();

  expect(state.lineCount()).toBe(1);
  expect(state.basket()).toBe(before);
  expect(state.lines()).toBe(linesBefore);
});
~~~

### 14.2. Test input sai

~~~ts
it('addLine từ chối ID rỗng, quantity sai và giá âm', () => {
  const state = new BasketState();

  const invalid: BasketLine[] = [
    { ...laptop, id: '   ' },
    { ...laptop, quantity: 0 },
    { ...laptop, quantity: 100 },
    { ...laptop, quantity: 1.25 },
    { ...laptop, unitPriceCents: -1 },
    { ...laptop, unitPriceCents: Number.NaN },
  ];

  const before = state.basket();

  for (const line of invalid) {
    expect(state.addLine(line)).toBeFalse();
    expect(state.basket()).toBe(before);
  }
});
~~~

Test này bảo vệ method và input validation, không kỳ vọng Angular Signal trực tiếp biết quy tắc thương mại.

### 14.3. Snapshot input nested không bị sở hữu chung

~~~ts
it('addLine không giữ chung mảng labels với caller', () => {
  const state = new BasketState();
  const mutableLabels = ['electronics'];

  const input: BasketLine = {
    ...laptop,
    options: {
      ...laptop.options,
      labels: mutableLabels,
    },
  };

  state.addLine(input);

  const stored = state.lines()[0];

  expect(stored.options.labels).toEqual(['electronics']);
  expect(stored.options.labels).not.toBe(mutableLabels);

  mutableLabels.push('changed-by-caller');

  expect(state.lines()[0].options.labels)
    .toEqual(['electronics']);
});
~~~

Nhờ clone ở trust boundary, người gọi không thể mutate labels đã lưu bằng việc giữ reference tới mảng đầu vào. Đừng hiểu `asReadonly()` có thể làm điều này tự động.

## 15. Test setQuantity/increaseQuantity qua nhiều bước

Một test theo chuỗi giúp phát hiện code dùng snapshot cũ khi thay vì `update` từ state hiện tại.

~~~ts
it('quantity theo chuỗi 2 → 3 → 5 → 4', () => {
  const state = new BasketState();
  state.addLine(laptop);

  expect(state.lines()[0].quantity).toBe(2);
  expect(state.subtotalCents()).toBe(25_000);

  expect(state.increaseQuantity('l1')).toBeTrue();
  expect(state.lines()[0].quantity).toBe(3);
  expect(state.subtotalCents()).toBe(37_500);

  expect(state.setQuantity('l1', 5)).toBeTrue();
  expect(state.lines()[0].quantity).toBe(5);
  expect(state.subtotalCents()).toBe(62_500);

  expect(state.setQuantity('l1', 4)).toBeTrue();
  expect(state.lines()[0].quantity).toBe(4);
  expect(state.subtotalCents()).toBe(50_000);
});
~~~

### 15.1. Test đúng state trước và sau

~~~ts
it('setQuantity không mutate line cũ', () => {
  const state = new BasketState();
  state.addLine(laptop);

  const beforeState = state.basket();
  const beforeLines = beforeState.lines;
  const beforeLine = beforeLines[0];

  state.setQuantity('l1', 7);

  const afterState = state.basket();
  const afterLine = afterState.lines[0];

  expect(afterState).not.toBe(beforeState);
  expect(afterState.lines).not.toBe(beforeLines);
  expect(afterLine).not.toBe(beforeLine);

  expect(afterLine.quantity).toBe(7);
  expect(beforeLine.quantity).toBe(2);
  expect(beforeState.lines[0].quantity).toBe(2);
});
~~~

Test chỉ kiểm tra `afterLine.quantity===7` không phát hiện một implementation sai kiểu `beforeLine.quantity = 7; state.set(beforeState)`.

### 15.2. Các nhánh không đổi phải giữ reference

~~~ts
it('quantity chỉ clone line bị cập nhật', () => {
  const state = new BasketState();
  state.addLine(laptop);
  state.addLine(camera);

  const before = state.basket();
  const cameraBefore = before.lines.find(
    line => line.id === 'c1',
  );

  state.setQuantity('l1', 9);

  const after = state.basket();

  expect(after.lines.find(line => line.id === 'c1'))
    .toBe(cameraBefore);

  expect(after.display).toBe(before.display);
  expect(after.shippingCents).toBe(before.shippingCents);
});
~~~

### 15.3. Giá trị không đổi và ID không tồn tại

~~~ts
it('setQuantity no-op không thay reference', () => {
  const state = new BasketState();
  state.addLine(laptop);

  const before = state.basket();

  expect(state.setQuantity('l1', 2)).toBeFalse();
  expect(state.setQuantity('unknown', 4)).toBeFalse();
  expect(state.setQuantity('l1', 0)).toBeFalse();
  expect(state.setQuantity('l1', 100)).toBeFalse();

  expect(state.basket()).toBe(before);
});
~~~

### 15.4. Tăng ở biên lớn nhất

~~~ts
it('increaseQuantity không vượt giới hạn 99', () => {
  const state = new BasketState();

  state.addLine({
    ...laptop,
    quantity: 99,
  });

  const before = state.basket();

  expect(state.increaseQuantity('l1')).toBeFalse();
  expect(state.basket()).toBe(before);
  expect(state.lines()[0].quantity).toBe(99);
});
~~~

Không phải mọi domain có giới hạn 99; ở đây đó là invariant **đã công bố** trong model ví dụ, nên test là hợp lệ.

## 16. Test nested update và structural sharing

Bật gói quà trên một dòng:

~~~ts
it('setGiftWrap clone đúng các cấp thay đổi', () => {
  const state = new BasketState();

  state.addLine(laptop);
  state.addLine(camera);

  const beforeState = state.basket();
  const beforeLines = beforeState.lines;
  const beforeLaptop = beforeLines[0];
  const beforeOptions = beforeLaptop.options;
  const beforeLabels = beforeOptions.labels;
  const beforeCamera = beforeLines[1];

  expect(state.setGiftWrap('l1', true)).toBeTrue();

  const afterState = state.basket();
  const afterLaptop = afterState.lines[0];

  expect(afterState).not.toBe(beforeState);
  expect(afterState.lines).not.toBe(beforeLines);
  expect(afterLaptop).not.toBe(beforeLaptop);
  expect(afterLaptop.options).not.toBe(beforeOptions);

  // Labels không đổi: giữ đúng mảng tham chiếu cũ.
  expect(afterLaptop.options.labels).toBe(beforeLabels);

  // Dòng camera và display không bị clone vô cớ.
  expect(afterState.lines[1]).toBe(beforeCamera);
  expect(afterState.display).toBe(beforeState.display);

  expect(afterLaptop.options.giftWrap).toBeTrue();
  expect(beforeOptions.giftWrap).toBeFalse();
});
~~~

### 16.1. Test addLabel clone cả nested array

~~~ts
it('addLabel clone root → lines → line → options → labels', () => {
  const state = new BasketState();
  state.addLine(laptop);

  const before = state.basket();
  const oldLine = before.lines[0];
  const oldOptions = oldLine.options;
  const oldLabels = oldOptions.labels;

  expect(state.addLabel('l1', 'urgent')).toBeTrue();

  const after = state.basket();
  const nextLine = after.lines[0];

  expect(after).not.toBe(before);
  expect(after.lines).not.toBe(before.lines);
  expect(nextLine).not.toBe(oldLine);
  expect(nextLine.options).not.toBe(oldOptions);
  expect(nextLine.options.labels).not.toBe(oldLabels);

  expect(nextLine.options.labels)
    .toEqual(['electronics', 'urgent']);
  expect(oldLabels).toEqual(['electronics']);
});
~~~

### 16.2. No-op khi label trùng hoặc rỗng

~~~ts
it('addLabel trùng, rỗng hoặc ID sai không patch', () => {
  const state = new BasketState();
  state.addLine(laptop);

  const before = state.basket();

  expect(state.addLabel('l1', 'electronics')).toBeFalse();
  expect(state.addLabel('l1', '   ')).toBeFalse();
  expect(state.addLabel('unknown', 'new')).toBeFalse();

  expect(state.basket()).toBe(before);
});
~~~

### 16.3. Vì sao `ReadonlyArray` chưa đủ?

`readonly string[]` ngăn `push` ở type level nhưng không deep-freeze object runtime. Nếu ép kiểu `as string[]` và mutate, bạn vẫn có thể phá bất biến. Test giữ old references và so snapshot để phát hiện hành vi sai.

## 17. Test các transition liên quan selection và removal

~~~ts
it('chọn line rồi xóa line đang chọn', () => {
  const state = new BasketState();
  state.addLine(laptop);
  state.addLine(camera);

  expect(state.selectLine('l1')).toBeTrue();
  expect(state.basket().selectedId).toBe('l1');
  expect(state.selectedLine()?.name).toBe('Laptop');

  const before = state.basket();

  expect(state.removeLine('l1')).toBeTrue();

  expect(state.lines().map(line => line.id))
    .toEqual(['c1']);
  expect(state.basket().selectedId).toBeNull();
  expect(state.selectedLine()).toBeUndefined();

  // State trước vẫn nguyên vẹn.
  expect(before.selectedId).toBe('l1');
  expect(before.lines.map(line => line.id))
    .toEqual(['l1', 'c1']);
});
~~~

### 17.1. Vì sao xóa và bỏ selection trong một update?

Nếu xóa line trước rồi vài tick sau mới dọn `selectedId`, một consumer có thể thấy ID được chọn mà không còn entity tương ứng. Cập nhật `lines` và `selectedId` trong một `_basket.update` biểu diễn một transition nhất quán.

### 17.2. Chọn ID không tồn tại là no-op

~~~ts
it('selectLine chỉ nhận ID tồn tại hoặc null', () => {
  const state = new BasketState();
  state.addLine(laptop);

  const before = state.basket();

  expect(state.selectLine('missing')).toBeFalse();
  expect(state.basket()).toBe(before);

  expect(state.selectLine('l1')).toBeTrue();
  expect(state.selectLine('l1')).toBeFalse();

  expect(state.selectLine(null)).toBeTrue();
  expect(state.basket().selectedId).toBeNull();
});
~~~

### 17.3. Xóa ID không tồn tại không clone mảng

~~~ts
it('removeLine unknown không đổi state', () => {
  const state = new BasketState();
  state.addLine(laptop);

  const before = state.basket();
  const beforeLines = state.lines();

  expect(state.removeLine('missing')).toBeFalse();

  expect(state.basket()).toBe(before);
  expect(state.lines()).toBe(beforeLines);
});
~~~

## 18. Test reset: sau nhiều cập nhật quay về initial state

~~~ts
it('reset trả lại toàn bộ giá trị ban đầu', () => {
  const state = new BasketState();

  state.addLine(laptop);
  state.setShippingCents(450);
  state.selectLine('l1');
  state.setCompact(true);
  state.setSortBy('price');
  state.addLabel('l1', 'urgent');

  expect(state.lineCount()).toBe(1);
  expect(state.totalCents()).toBe(25_450);

  state.reset();

  expect(state.basket()).toEqual({
    lines: [],
    shippingCents: 0,
    selectedId: null,
    display: {
      compact: false,
      sortBy: 'name',
    },
  });

  expect(state.lineCount()).toBe(0);
  expect(state.totalCents()).toBe(0);
  expect(state.selectedLine()).toBeUndefined();
});
~~~

### 18.1. Reset là command, có thể tạo reference mới

`reset` trong demo luôn gọi `_basket.set(makeInitialBasket())`. Nếu state đã initial rồi, nó vẫn tạo object mới và theo reference equality có thể invalidated consumers. Đây **không phải lỗi dữ liệu**, vì reset là một command có nghĩa; nếu performance yêu cầu reset no-op khi đã initial, thêm guard và test riêng.

### 18.2. Không tái sử dụng một initial mutable object chia sẻ

~~~ts
// Không khuyến nghị nếu bên trong còn mutable shared refs:
const INITIAL = {
  lines: [],
  display: { compact: false, sortBy: 'name' },
};
~~~

Factory `makeInitialBasket` giúp snapshot mới độc lập. Nếu reset phải giữ một phần preference (ví dụ sort mode), test cần mô tả chính sách khác: “clear items but keep display”, không đổi ngầm ý nghĩa `reset`.

## 19. Test `asReadonly()` và giới hạn deep mutation

~~~ts
import { signal, Signal } from '@angular/core';

it('readonly view phản ánh nguồn sau set/update', () => {
  const source = signal(10);
  const publicValue: Signal<number> = source.asReadonly();

  expect(publicValue()).toBe(10);

  source.set(20);
  expect(publicValue()).toBe(20);

  source.update(n => n + 5);
  expect(publicValue()).toBe(25);
});
~~~

### 19.1. Chặn ghi ở compile time, không dùng test runtime giả

`Signal<T>` không có `set`/`update` trong type. Có thể đưa một type-level assertion vào unit test type-checking:

~~~ts
const source = signal(0);
const readonlyValue: Signal<number> = source.asReadonly();

// @ts-expect-error: Signal<T> không có method set.
readonlyValue.set(5);

// @ts-expect-error: Signal<T> không có method update.
readonlyValue.update(n => n + 1);
~~~

**Đây là đoạn kiểm tra compile-time, không chạy trong Jasmine runtime.** Nếu đặt trong một file được runtime thực thi, nó có thể ném lỗi. Hãy để trong file type-test riêng được `tsc --noEmit` kiểm tra, hoặc chỉ dùng để giải thích contract type.

### 19.2. `asReadonly` không khóa sâu object

~~~ts
const source = signal({
  details: { name: 'A' },
});

const view = source.asReadonly();

// Không làm trong ứng dụng:
view().details.name = 'B';
~~~

Type `Signal<{details:{name:string}}>` là read-only ở **phương thức signal**, không tự động chuyển mọi nested property thành `readonly`. Nếu object còn mutable, consumer vẫn có thể thay bên trong và làm state bị sửa ngoài ý muốn.

### 19.3. Bảo vệ ranh giới public bằng model và API

~~~ts
interface ReadonlyDetails {
  readonly name: string;
}

interface ReadonlyRecord {
  readonly details: ReadonlyDetails;
}

const source = signal<ReadonlyRecord>({
  details: { name: 'A' },
});

const view: Signal<ReadonlyRecord> = source.asReadonly();
~~~

Type `readonly` giúp compiler ngăn assignment trực tiếp. Muốn bảo vệ runtime trước input không tin cậy, cần copy/freeze có chủ đích. Không coi `asReadonly` là deep immutability hoặc security boundary.

### 19.4. Không expose writable Signal công khai từ service

~~~ts
// Anti-pattern: bất kỳ component nào cũng set được.
class ExposedState {
  readonly count = signal(0);
}
~~~

Nếu domain cần validation, ưu tiên private `_count` và public `count = _count.asReadonly()` với methods `increment()/reset()`. Test method để bảo vệ hành vi nghiệp vụ, không gọi private field qua `as any` để chỉnh bừa.


## 20. Test computed từ writable sources: initial và từng lần cập nhật

Các derived signals trong `BasketState` là read-only: `lineCount`, `unitCount`, `subtotalCents`, `totalCents`, `visibleLines`. Test của chúng phải thay **writable state qua methods**, rồi đọc kết quả dẫn xuất.

~~~ts
it('derived values cập nhật khi nhiều nguồn thay đổi', () => {
  const state = new BasketState();

  expect(state.subtotalCents()).toBe(0);
  expect(state.totalCents()).toBe(0);

  state.addLine(laptop);

  expect(state.subtotalCents()).toBe(25_000);
  expect(state.totalCents()).toBe(25_000);

  state.setShippingCents(500);

  expect(state.subtotalCents()).toBe(25_000);
  expect(state.totalCents()).toBe(25_500);

  state.setQuantity('l1', 3);

  expect(state.subtotalCents()).toBe(37_500);
  expect(state.totalCents()).toBe(38_000);

  state.removeLine('l1');

  expect(state.subtotalCents()).toBe(0);
  expect(state.totalCents()).toBe(500);
});
~~~

### 20.1. Đừng duy trì tổng tiền writable nếu có thể derive

~~~ts
// Anti-pattern:
const lines = signal<readonly BasketLine[]>([]);
const total = signal(0);

// Mỗi method phải nhớ sửa cả lines và total.
~~~

Nếu một method quên cập nhật `total`, test có thể phát hiện nhưng kiến trúc vẫn có hai nguồn sự thật. Dùng `computed` giúp tổng luôn được tính từ lines và shipping; test verify những transition thực sự có ý nghĩa.

### 20.2. Giá trị trước và sau không nói hết về cache của computed

Một computed **lazy** (chưa được đọc thì chưa tính) và **memoized** (được đọc lại khi dependencies không đổi thì dùng giá trị đã tính). Test có thể đếm projector calls nếu performance/lazy behavior là hợp đồng quan trọng:

~~~ts
it('computed chỉ tính khi đọc và có cache', () => {
  const base = signal(10);
  let runs = 0;

  const doubled = computed(() => {
    runs += 1;
    return base() * 2;
  });

  expect(runs).toBe(0);

  expect(doubled()).toBe(20);
  expect(doubled()).toBe(20);
  expect(runs).toBe(1);

  base.set(15);

  // set invalidates; projector chờ tới khi đọc.
  expect(runs).toBe(1);
  expect(doubled()).toBe(30);
  expect(runs).toBe(2);
});
~~~

Không cần viết kiểu test đếm runs cho mọi computed; dùng khi muốn phân biệt no-op, dependency hoặc một thay đổi reference khiến tính lại thừa.

### 20.3. Test select/view sort không mutate source array

~~~ts
it('sort hiển thị không thay thứ tự lines nguồn', () => {
  const state = new BasketState();

  state.addLine(laptop);
  state.addLine(camera);

  const source = state.lines();
  const sourceIds = source.map(line => line.id);

  state.setSortBy('name');

  expect(state.visibleLines().map(line => line.id))
    .toEqual(['c1', 'l1']);

  state.setSortBy('price');

  expect(state.visibleLines().map(line => line.id))
    .toEqual(['c1', 'l1']);

  expect(state.lines()).toBe(source);
  expect(state.lines().map(line => line.id))
    .toEqual(sourceIds);
});
~~~

Trong dữ liệu minh họa, Camera có tên và giá nhỏ hơn Laptop, nên cả hai sort modes cho cùng thứ tự. Để chứng minh **hai chế độ sort thực sự có khác biệt**, phải chọn một fixture có thứ tự tên và thứ tự giá đối nghịch (xem mục sau).

### 20.4. Cải tiến fixture để phát hiện sort mode bị bỏ qua

~~~ts
it('sort mode khác nhau tạo thứ tự visible khác', () => {
  const state = new BasketState();

  state.addLine({
    ...laptop,
    name: 'A - Laptop',
    unitPriceCents: 12_500,
  });

  state.addLine({
    ...camera,
    name: 'Z - Camera',
    unitPriceCents: 8_000,
  });

  const originalIds = state.lines().map(line => line.id);

  state.setSortBy('name');
  expect(state.visibleLines().map(line => line.id))
    .toEqual(['l1', 'c1']);

  state.setSortBy('price');
  expect(state.visibleLines().map(line => line.id))
    .toEqual(['c1', 'l1']);

  expect(state.lines().map(line => line.id))
    .toEqual(originalIds);
});
~~~

Một test nên chọn dữ liệu khiến **hai implementation khác nhau cho kết quả khác nhau**. Nếu fixture ngẫu nhiên cho cùng thứ tự ở mọi sort, test có thể “pass” dù code luôn sort theo tên.

## 21. Dynamic dependency: kiểm tra đúng nhánh được đọc

Đây là mở rộng ngắn của bài về writable signal: một computed chỉ phụ thuộc vào những Signals **được đọc trong lần evaluate gần nhất**.

~~~ts
it('computed thêm phụ thuộc bonus chỉ ở nhánh bật', () => {
  const base = signal(10);
  const bonus = signal(3);
  const showBonus = signal(false);
  let runs = 0;

  const total = computed(() => {
    runs++;

    return base() + (
      showBonus() ? bonus() : 0
    );
  });

  expect(total()).toBe(10);
  expect(runs).toBe(1);

  bonus.set(8);

  // showBonus=false: bonus chưa phải dependency.
  expect(total()).toBe(10);
  expect(runs).toBe(1);

  showBonus.set(true);
  expect(total()).toBe(18);
  expect(runs).toBe(2);

  bonus.set(9);
  expect(total()).toBe(19);
  expect(runs).toBe(3);

  showBonus.set(false);
  expect(total()).toBe(10);
  expect(runs).toBe(4);

  bonus.set(99);
  expect(total()).toBe(10);
  expect(runs).toBe(4);
});
~~~

### 21.1. Điều gì cần test ở đây?

- Initial `base`, `bonus`, `showBonus` được đọc đúng.
- Toggle writable `showBonus` làm computed chuyển nhánh.
- Update `bonus` **trong nhánh không đọc** không gây projector chạy lại.
- Toggle bật lại khiến computed lấy bonus hiện tại.

Không trộn testcase này vào logic domain giỏ hàng nếu không có nhánh điều kiện; dùng test độc lập cho một tính chất framework cần nắm.

### 21.2. Một computed không phải effect

`computed` không phù hợp để gọi HTTP, gửi analytics hoặc cập nhật Signal khác. Khi test computed, assert **giá trị dẫn xuất**; khi test side effect, chờ đúng scheduling và quan sát output side-effect có chủ đích.

## 22. Component OnPush: đọc initial state trong template

Một unit test `state.basket()` không chứng minh người dùng nhìn thấy con số trong DOM. Ta cần một component standalone với provider cục bộ.

~~~ts
// basket-panel.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { BasketState } from './basket.state';

@Component({
  selector: 'app-basket-panel',
  standalone: true,
  providers: [BasketState],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section>
      <h2>Giỏ hàng</h2>

      <p data-testid="line-count">
        Số dòng: {{ basket.lineCount() }}
      </p>

      <p data-testid="unit-count">
        Số món: {{ basket.unitCount() }}
      </p>

      <p data-testid="total-cents">
        Tổng xu: {{ basket.totalCents() }}
      </p>

      <button
        type="button"
        data-testid="add-line"
        (click)="addLaptop()"
      >
        Thêm Laptop
      </button>

      <ul>
        @for (line of basket.visibleLines(); track line.id) {
          <li>
            <span>
              {{ line.name }} – {{ line.quantity }}
            </span>

            <button
              type="button"
              [attr.data-testid]="'increase-' + line.id"
              (click)="basket.increaseQuantity(line.id)"
            >
              Tăng số lượng
            </button>

            <button
              type="button"
              [attr.data-testid]="'remove-' + line.id"
              (click)="basket.removeLine(line.id)"
            >
              Xóa
            </button>
          </li>
        } @empty {
          <li data-testid="empty">
            Giỏ đang rỗng.
          </li>
        }
      </ul>
    </section>
  `,
})
export class BasketPanelComponent {
  readonly basket = inject(BasketState);

  addLaptop(): void {
    this.basket.addLine({
      id: 'l1',
      name: 'Laptop',
      unitPriceCents: 12_500,
      quantity: 2,
      options: {
        giftWrap: false,
        labels: ['electronics'],
      },
    });
  }
}
~~~

### 22.1. Tại sao provider ở component?

Mỗi instance `BasketPanelComponent` có một `BasketState` riêng, không vô tình dùng chung giỏ test khác. Nếu sản phẩm cần giỏ hàng shared giữa các route, có thể move provider lên feature/service owner; khi đó tests phải xét shared lifetime.

### 22.2. `OnPush` và Signal tracking

Khi template đọc `basket.lineCount()` hoặc `basket.totalCents()`, Angular nhận biết các Signal dependencies của component và lập lịch cập nhật khi chúng đổi. Nhưng **đọc Signal trong code test** và **đợi DOM render** là hai tầng khác nhau.

### 22.3. Không lưu lại số tổng trong component

~~~ts
// Anti-pattern:
total = 0;

ngOnInit() {
  this.total = this.basket.totalCents();
}
~~~

Cách này lấy snapshot một lần và không tự cập nhật khi giỏ đổi. Template nên gọi `basket.totalCents()` hoặc một `computed` nếu có phép dẫn xuất UI riêng.

## 23. DOM test initial bằng `TestBed` và `whenStable`

Angular hiện đại có lịch change detection được điều phối; dùng `fixture.whenStable()` giúp test đợi Angular xử lý các cập nhật đã được lập lịch. Với dự án cũ vẫn dùng `fixture.detectChanges()` để khởi tạo có thể hợp lệ, nhưng nên phân biệt việc **ép một vòng CD** với việc **để Angular tự lên lịch**.

~~~ts
// basket-panel.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { BasketPanelComponent } from './basket-panel.component';
import { BasketState } from './basket.state';

function byTestId(
  root: HTMLElement,
  testId: string,
): HTMLElement {
  const element = root.querySelector<HTMLElement>(
    '[data-testid="' + testId + '"]',
  );

  if (!element) {
    throw new Error('Không tìm thấy ' + testId);
  }

  return element;
}

it('hiển thị đúng giá trị Signal ban đầu', async () => {
  TestBed.configureTestingModule({
    imports: [BasketPanelComponent],
  });

  const fixture = TestBed.createComponent(
    BasketPanelComponent,
  );

  await fixture.whenStable();

  const root = fixture.nativeElement as HTMLElement;
  const state = fixture.debugElement.injector.get(BasketState);

  expect(state.basket().lines).toEqual([]);
  expect(state.totalCents()).toBe(0);

  expect(byTestId(root, 'line-count').textContent)
    .toContain('Số dòng: 0');

  expect(byTestId(root, 'unit-count').textContent)
    .toContain('Số món: 0');

  expect(byTestId(root, 'total-cents').textContent)
    .toContain('Tổng xu: 0');

  expect(byTestId(root, 'empty').textContent)
    .toContain('Giỏ đang rỗng.');

  fixture.destroy();
});
~~~

### 23.1. Vì sao không assert DOM ngay khi `createComponent` trả về?

`TestBed.createComponent` tạo component/fixture nhưng không bảo đảm template bindings đã được đồng bộ **ngay trong cùng bước tạo**. Chờ `whenStable` hoặc dùng `detectChanges` để khởi tạo đúng phiên bản testing setup trước khi assert DOM.

### 23.2. Đọc đúng provider instance

Vì `BasketState` được provide ở component:

~~~ts
const state = fixture.debugElement.injector.get(BasketState);
~~~

Đừng gọi `TestBed.inject(BasketState)` nếu TestBed root injector không cung cấp service. Lấy nhầm instance có thể khiến test sửa state A rồi assert DOM của component đang dùng state B.

### 23.3. Không dùng private field trong component test

Không cần ép `(state as any)._basket.set(...)` để khởi tạo. Hãy gọi methods public hoặc provide một fake/test double đúng hợp đồng. Test initial nên kiểm tra state mặc định thật; test input khác có thể chuẩn bị state qua `addLine`.

## 24. DOM test thay đổi sau click và sau update trực tiếp từ service

### 24.1. Người dùng bấm Thêm Laptop

~~~ts
it('click cập nhật writable state và DOM OnPush', async () => {
  TestBed.configureTestingModule({
    imports: [BasketPanelComponent],
  });

  const fixture = TestBed.createComponent(
    BasketPanelComponent,
  );

  await fixture.whenStable();

  const root = fixture.nativeElement as HTMLElement;

  byTestId(root, 'add-line').click();

  await fixture.whenStable();

  const state = fixture.debugElement.injector.get(BasketState);

  expect(state.lineCount()).toBe(1);
  expect(state.unitCount()).toBe(2);
  expect(state.totalCents()).toBe(25_000);

  expect(byTestId(root, 'line-count').textContent)
    .toContain('Số dòng: 1');

  expect(byTestId(root, 'total-cents').textContent)
    .toContain('Tổng xu: 25000');

  expect(root.querySelector('[data-testid="empty"]'))
    .toBeNull();

  fixture.destroy();
});
~~~

Test assert **cả state lẫn DOM** sau khi Angular cập nhật view. Nếu test chỉ kiểm tra `state.totalCents()` thì không chứng minh template thực sự đọc Signal đúng.

### 24.2. Tăng số lượng qua click

~~~ts
it('click tăng số lượng hiển thị tổng mới', async () => {
  TestBed.configureTestingModule({
    imports: [BasketPanelComponent],
  });

  const fixture = TestBed.createComponent(
    BasketPanelComponent,
  );

  await fixture.whenStable();

  const root = fixture.nativeElement as HTMLElement;

  byTestId(root, 'add-line').click();
  await fixture.whenStable();

  byTestId(root, 'increase-l1').click();
  await fixture.whenStable();

  const state = fixture.debugElement.injector.get(BasketState);

  expect(state.lines()[0].quantity).toBe(3);
  expect(state.totalCents()).toBe(37_500);

  expect(byTestId(root, 'total-cents').textContent)
    .toContain('Tổng xu: 37500');

  fixture.destroy();
});
~~~

### 24.3. Gọi method service ngoài click nhưng template vẫn cập nhật

~~~ts
it('update state qua service cũng cập nhật OnPush view', async () => {
  TestBed.configureTestingModule({
    imports: [BasketPanelComponent],
  });

  const fixture = TestBed.createComponent(
    BasketPanelComponent,
  );

  await fixture.whenStable();

  const state = fixture.debugElement.injector.get(BasketState);
  const root = fixture.nativeElement as HTMLElement;

  state.addLine(camera);

  // Chờ Angular xử lý notification từ Signal.
  await fixture.whenStable();

  expect(state.lineCount()).toBe(1);
  expect(byTestId(root, 'line-count').textContent)
    .toContain('Số dòng: 1');

  fixture.destroy();
});
~~~

Test này quan trọng hơn việc gọi `fixture.detectChanges()` ngay sau method: ta muốn chứng minh Signal update **đã lên lịch view update**, không phải test tự ép CD để che lỗi kết nối reactive.

### 24.4. Xóa qua click và quay về empty UI

~~~ts
it('xóa dòng cuối hiển thị lại trạng thái rỗng', async () => {
  TestBed.configureTestingModule({
    imports: [BasketPanelComponent],
  });

  const fixture = TestBed.createComponent(
    BasketPanelComponent,
  );

  await fixture.whenStable();
  const root = fixture.nativeElement as HTMLElement;

  byTestId(root, 'add-line').click();
  await fixture.whenStable();

  byTestId(root, 'remove-l1').click();
  await fixture.whenStable();

  const state = fixture.debugElement.injector.get(BasketState);

  expect(state.lineCount()).toBe(0);
  expect(state.totalCents()).toBe(0);

  expect(byTestId(root, 'empty').textContent)
    .toContain('Giỏ đang rỗng.');

  fixture.destroy();
});
~~~

## 25. Test hai component instances và vòng đời provider

Một state service chỉ đúng khi state thuộc owner phù hợp. Với `providers:[BasketState]` trong component, hai component instances không được chia sẻ giỏ.

~~~ts
it('hai components có state độc lập', async () => {
  TestBed.configureTestingModule({
    imports: [BasketPanelComponent],
  });

  const first = TestBed.createComponent(BasketPanelComponent);
  const second = TestBed.createComponent(BasketPanelComponent);

  await Promise.all([
    first.whenStable(),
    second.whenStable(),
  ]);

  const a = first.debugElement.injector.get(BasketState);
  const b = second.debugElement.injector.get(BasketState);

  expect(a).not.toBe(b);
  expect(a.basket()).toEqual(b.basket());

  a.addLine(laptop);

  await Promise.all([
    first.whenStable(),
    second.whenStable(),
  ]);

  expect(a.lineCount()).toBe(1);
  expect(b.lineCount()).toBe(0);

  const secondRoot = second.nativeElement as HTMLElement;
  expect(byTestId(secondRoot, 'empty')).toBeTruthy();

  first.destroy();
  second.destroy();
});
~~~

### 25.1. Nếu state được provide ở root?

Hai components inject cùng `BasketState` root có thể cố ý chia sẻ state. Khi đó test phải phản ánh **shared contract** thay vì mong độc lập. Nếu test chạy nhiều lần, dùng `TestBed.resetTestingModule` theo runner và tạo provider fresh giữa test cases.

### 25.2. Destroy view không đồng nghĩa mọi state root bị reset

Nếu BasketState là root singleton, `fixture.destroy()` không tự xóa nội dung giỏ. Nếu provider ở component, instance bị destroy theo component. Test lifecycle phải **biết scope của provider** thay vì suy từ tên class.

## 26. Khi nào cần `detectChanges`, `whenStable`, `fakeAsync`?

| Mục tiêu | Cách thường phù hợp | Lưu ý |
| --- | --- | --- |
| Đọc `count()` sau `set` | Assert ngay | Đồng bộ |
| Test logic `update` thuần | Assert ngay | Không cần TestBed |
| Khởi tạo template trong test cũ | `fixture.detectChanges()` | Ép một vòng CD |
| Kiểm tra Angular tự cập nhật DOM | `await fixture.whenStable()` | Phù hợp lịch CD hiện đại |
| Timer/debounce RxJS | `fakeAsync` + `tick(ms)` | Đúng scheduler/setup |
| HTTP GET/PATCH | `HttpTestingController` | Flush/verify requests |
| Angular effect dependency | Đợi CD/flush lịch đúng version | Không mặc định chạy ngay |
| Promise/async events | `await fixture.whenStable()` hoặc `fakeAsync/flushMicrotasks` | Chọn một chiến lược rõ |

### 26.1. Tránh “test pass vì force detectChanges”

Một test:

~~~ts
state.setShippingCents(200);
fixture.detectChanges();
expect(dom.textContent).toContain('200');
~~~

có thể chứng minh **khi ép change detection**, template đọc giá trị mới. Nếu mục tiêu kiểm tra notification của Signal trong một app zoneless/OnPush, ưu tiên test để Angular tự lên lịch rồi `await fixture.whenStable()`.

### 26.2. `detectChanges` không phải bị cấm

Trong một suite đã có Zone-based change detection hoặc cần kiểm soát lifecycle sync, `fixture.detectChanges()` là API hợp lệ. Quan trọng là **biết test đang khẳng định điều gì** và không dùng force CD để che bug thiếu reactive notification trong production.

### 26.3. Đừng trộn `fakeAsync` với `await` vô tình

Trong Jasmine:

~~~ts
it('timer', fakeAsync(() => {
  // ...
  tick(300);
  // ...
}));
~~~

khác:

~~~ts
it('DOM Signal', async () => {
  // ...
  await fixture.whenStable();
}));
~~~

Trộn `fakeAsync` callback với `await` trong cùng kiểu test khi chưa nắm microtask/timer semantics có thể khiến test treo hoặc false positives. Tách test timer và test DOM nếu đó là hai điều kiện độc lập.

### 26.4. Không assert chính xác số lần change detection nếu không có contract

Angular có thể gộp nhiều notifications thành một lần render, và phiên bản testing environment có thể thay lịch. Nên assert **giá trị hiển thị cuối** hoặc transitions theo action; chỉ đếm callback/evaluation khi đó thật sự là hành vi cần xác minh.

## 27. Angular `effect`: test lịch chạy khác với test `set/update`

Ví dụ một component có Angular `effect` ghi lịch sử quan sát:

~~~ts
import {
  Component,
  effect,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-signal-observer',
  standalone: true,
  template: `<p>{{ count() }}</p>`,
})
export class SignalObserverComponent {
  readonly count = signal(0);
  readonly observed: number[] = [];

  constructor() {
    effect(() => {
      this.observed.push(this.count());
    });
  }
}
~~~

### 27.1. Không mặc định effect đã chạy ngay sau `set`

~~~ts
it('effect quan sát giá trị mới sau khi lịch ổn định', async () => {
  TestBed.configureTestingModule({
    imports: [SignalObserverComponent],
  });

  const fixture = TestBed.createComponent(
    SignalObserverComponent,
  );

  await fixture.whenStable();

  const component = fixture.componentInstance;

  expect(component.observed.at(-1)).toBe(0);

  component.count.set(1);
  component.count.set(2);

  // Không assert đồng bộ rằng observed đã là [0,1,2].
  await fixture.whenStable();

  expect(component.count()).toBe(2);
  expect(component.observed.at(-1)).toBe(2);

  fixture.destroy();
});
~~~

### 27.2. Vì sao không assert mỗi `set` tạo một callback effect?

Effects có thể được lập lịch/batch; hai lần set liên tiếp có thể được quan sát dưới dạng trạng thái cuối nếu không có cơ hội chạy ở giữa. Dùng `observed.at(-1)` hoặc assert kết quả đã ổn định phù hợp hơn việc dựa vào exact call count không được yêu cầu.

### 27.3. Khi cần kiểm tra mọi sự kiện, dùng event stream có semantics rõ

Writable Signal biểu diễn **giá trị hiện tại**. Nếu một click cần phát analytics **mỗi lần**, ngay cả khi state không đổi, đừng dùng “Signal set cùng value” làm event bus. Dùng command handler/Observable event stream và kiểm thử số lần xử lý event riêng.

### 27.4. Production code nên tránh dùng effect để copy state dẫn xuất

~~~ts
// Anti-pattern:
effect(() => {
  totalWritable.set(items().reduce(sumPrice, 0));
});
~~~

Nếu `total` luôn suy từ items, dùng `computed`. Một test có thể pass nhưng kiến trúc tạo thêm writable nguồn và vòng cập nhật không cần thiết.


## 28. Khi HTTP ghi vào WritableSignal: cần test quyền chấp nhận kết quả

Ở các mục trước, `set` và `update` đều xảy ra đồng bộ. Nhưng trong ứng dụng Angular, một HTTP response có thể đến sau khi query, route hoặc user selection đã thay đổi.

Giả sử người dùng tìm kiếm:

~~~text
t0: search('angular') -> GET A pending
t1: search('rxjs')    -> GET B pending, A phải bị hủy
t2: GET B trả [RxJS]  -> state items = [RxJS]
t3: GET A có thể về muộn từ nguồn khác
    -> không được ghi [Angular] vào state hiện tại
~~~

### 28.1. Hai câu hỏi kiểm thử độc lập

1. **Cơ chế cancel:** một request HTTP cũ do `switchMap` quản lý có bị unsubscribe khi input mới tới không?
2. **Quyền commit:** nếu một kết quả lỗi thời vẫn được dispatch từ một nguồn khác, state owner có kiểm tra operation identity trước khi `set` không?

Không chỉ kiểm tra `items()` cuối cùng rồi kết luận “mọi request đã bị hủy đúng”.

### 28.2. Ví dụ service async có WritableSignals

~~~ts
// catalog-signal.state.ts
import {
  DestroyRef,
  Injectable,
  inject,
  signal,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  takeUntilDestroyed,
} from '@angular/core/rxjs-interop';
import {
  EMPTY,
  Subject,
  catchError,
  map,
  of,
  switchMap,
} from 'rxjs';

export interface CatalogEntry {
  readonly id: string;
  readonly title: string;
}

export type CatalogLoadStatus =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly requestId: number }
  | { readonly kind: 'ready'; readonly requestId: number }
  | { readonly kind: 'error'; readonly requestId: number };

interface SearchRequest {
  readonly term: string;
  readonly requestId: number;
}

type SearchOutcome =
  | {
      readonly kind: 'success';
      readonly requestId: number;
      readonly items: readonly CatalogEntry[];
    }
  | {
      readonly kind: 'error';
      readonly requestId: number;
    };

@Injectable()
export class CatalogSignalState {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly requests = new Subject<SearchRequest>();
  private nextRequestId = 0;

  private readonly _query = signal('');
  private readonly _items = signal<readonly CatalogEntry[]>([]);
  private readonly _load = signal<CatalogLoadStatus>({
    kind: 'idle',
  });

  readonly query = this._query.asReadonly();
  readonly items = this._items.asReadonly();
  readonly load = this._load.asReadonly();

  constructor() {
    this.requests.pipe(
      switchMap(({ term, requestId }) => {
        if (!term) {
          return EMPTY;
        }

        return this.http.get<readonly CatalogEntry[]>(
          '/api/catalog',
          { params: { q: term } },
        ).pipe(
          map((items): SearchOutcome => ({
            kind: 'success',
            requestId,
            items,
          })),
          catchError(() =>
            of<SearchOutcome>({
              kind: 'error',
              requestId,
            }),
          ),
        );
      }),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(outcome => {
      const active = this._load();

      // Guard khi một outcome không còn thuộc lượt hiện hành.
      if (
        active.kind !== 'loading' ||
        active.requestId !== outcome.requestId
      ) {
        return;
      }

      if (outcome.kind === 'success') {
        // Copy nếu API adapter/caller có thể giữ mutable reference.
        this._items.set(outcome.items.map(item => ({ ...item })));

        this._load.set({
          kind: 'ready',
          requestId: outcome.requestId,
        });
      } else {
        // Policy demo: giữ danh sách cũ nhưng báo error.
        this._load.set({
          kind: 'error',
          requestId: outcome.requestId,
        });
      }
    });
  }

  search(rawTerm: string): void {
    const term = rawTerm.trim();
    const requestId = ++this.nextRequestId;

    this._query.set(term);

    if (!term) {
      this._items.set([]);
      this._load.set({ kind: 'idle' });

      // Phát command rỗng để switchMap hủy GET cũ.
      this.requests.next({ term: '', requestId });
      return;
    }

    this._load.set({
      kind: 'loading',
      requestId,
    });

    this.requests.next({ term, requestId });
  }
}
~~~

### 28.3. Giải thích thứ tự trong method `search`

- `_query.set(term)` thay giá trị người dùng vừa chọn.
- `_load.set({kind:'loading',requestId})` đánh dấu lượt mới.
- `requests.next(...)` đưa command vào RxJS, `switchMap` unsubscribe inner trước và gửi GET mới.
- Response HTTP chỉ được apply nếu `requestId` còn hiệu lực.
- `_items.set(...)` ghi mảng mới và `_load.set(ready)` ghi outcome.

Hai writable signals tách riêng có thể tạo **trạng thái trung gian** nếu một consumer đồng bộ quan sát từng bước cập nhật. Nếu một business invariant yêu cầu `items` và `load` luôn được nhìn như một snapshot nguyên tử, hãy dùng **một** writable state object và một `update` duy nhất cho cả hai fields.

### 28.4. Vì sao không dùng chỉ `_items.set(...)` trong HTTP callback?

Nếu không có `_load`, user khó phân biệt “chưa tải”, “đang tải”, “kết quả rỗng” và “HTTP lỗi”. Hơn nữa correlation ID giúp kiểm tra outcome hợp lệ khi kết hợp nhiều sources, không chỉ một `switchMap`.

### 28.5. Bản sao response không thay server authority

Clone object ở boundary giúp giảm nguy cơ một caller mutate response object đã được store lưu. Nó không xác nhận giá trị API đáng tin cậy, không kiểm tra quyền backend và không ngăn version cũ từ nhiều devices.

### 28.6. Tại sao ví dụ dùng `Subject` thay vì `toObservable(signal)`?

Mục tiêu chính là test **WritableSignal nhận kết quả HTTP**. `Subject` diễn đạt rõ command “mỗi lần search user yêu cầu”, còn `_query` là state hiện hành. `toObservable(signal)` có lịch emission/batching phụ thuộc stabilization; nó phù hợp khi muốn luồng phản ánh **giá trị đã ổn định**, nhưng không nhất thiết đại diện từng lần bấm Refresh giống event stream.

## 29. HTTP TestBed: test initial, update và cancel

~~~ts
// catalog-signal.state.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { CatalogSignalState } from './catalog-signal.state';

function setupCatalog() {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      CatalogSignalState,
    ],
  });

  return {
    state: TestBed.inject(CatalogSignalState),
    http: TestBed.inject(HttpTestingController),
  };
}
~~~

### 29.1. Test initial state trước mọi request

~~~ts
it('CatalogSignalState ban đầu rỗng và idle', () => {
  const { state, http } = setupCatalog();

  expect(state.query()).toBe('');
  expect(state.items()).toEqual([]);
  expect(state.load()).toEqual({ kind: 'idle' });

  http.expectNone(req => req.url === '/api/catalog');
  http.verify();
});
~~~

Không giả định service constructor tự gửi HTTP nếu thiết kế chỉ tìm sau khi user gọi `search`. Test `expectNone` giúp bắt code “auto-fetch” ngoài hợp đồng.

### 29.2. Test status loading ngay sau command và ready sau response

~~~ts
it('search cập nhật query/loading, rồi items/ready', () => {
  const { state, http } = setupCatalog();

  state.search(' angular ');

  expect(state.query()).toBe('angular');
  expect(state.load().kind).toBe('loading');
  expect(state.items()).toEqual([]);

  const request = http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/catalog' &&
    req.params.get('q') === 'angular',
  );

  request.flush([
    { id: 'p1', title: 'Angular Signals' },
  ]);

  expect(state.items()).toEqual([
    { id: 'p1', title: 'Angular Signals' },
  ]);

  expect(state.load().kind).toBe('ready');
  http.verify();
});
~~~

### 29.3. Test GET cũ bị unsubscribe khi query mới tới

~~~ts
it('GET A bị hủy, chỉ GET B được apply', () => {
  const { state, http } = setupCatalog();

  state.search('angular');

  const requestA = http.expectOne(req =>
    req.url === '/api/catalog' &&
    req.params.get('q') === 'angular',
  );

  state.search('rxjs');

  expect(requestA.cancelled).toBeTrue();

  const requestB = http.expectOne(req =>
    req.url === '/api/catalog' &&
    req.params.get('q') === 'rxjs',
  );

  requestB.flush([
    { id: 'p2', title: 'RxJS Operators' },
  ]);

  expect(state.query()).toBe('rxjs');
  expect(state.load().kind).toBe('ready');
  expect(state.items().map(item => item.id))
    .toEqual(['p2']);

  http.verify({ ignoreCancelled: true });
});
~~~

Test này kiểm tra **unsubscribe ở phía Angular HttpClient**, không chứng minh server không nhận GET A. Nếu có một đường callback riêng bên ngoài `switchMap`, phải test thêm correlation guard của đường đó.

### 29.4. Test xóa query trong khi HTTP pending

~~~ts
it('search rỗng hủy HTTP, reset query/items/status', () => {
  const { state, http } = setupCatalog();

  state.search('angular');

  const requestA = http.expectOne(req =>
    req.url === '/api/catalog' &&
    req.params.get('q') === 'angular',
  );

  state.search('   ');

  expect(requestA.cancelled).toBeTrue();
  expect(state.query()).toBe('');
  expect(state.items()).toEqual([]);
  expect(state.load()).toEqual({ kind: 'idle' });

  http.verify({ ignoreCancelled: true });
});
~~~

### 29.5. HTTP lỗi phải hiển thị status error nhưng cho thử lại

~~~ts
it('lỗi HTTP không phá subscription của search stream', () => {
  const { state, http } = setupCatalog();

  state.search('angular');

  http.expectOne('/api/catalog?q=angular')
    .flush('Unavailable', {
      status: 503,
      statusText: 'Service Unavailable',
    });

  expect(state.load().kind).toBe('error');

  state.search('angular');

  http.expectOne('/api/catalog?q=angular')
    .flush([]);

  expect(state.load().kind).toBe('ready');
  expect(state.items()).toEqual([]);

  http.verify();
});
~~~

Ở test này kết quả rỗng sau retry là **thành công**, không được hiểu là error. `catchError` nằm trong inner HTTP của `switchMap` để outer stream tiếp tục nhận command mới.

### 29.6. Đừng viết test phụ thuộc URL serialization quá nhiều

`HttpClient` có thể encode query params. `expectOne('/api/catalog?q=angular')` là cách ngắn cho ví dụ này, nhưng khi query có dấu/space, chọn predicate `req.url==='/api/catalog' && req.params.get('q')===expected` để tránh thất bại giả do encoding.

## 30. Bảo vệ initial state trong NgRx SignalStore và global Store

Module học bao gồm NgRx; khi state nằm ở NgRx SignalStore, bên ngoài cũng đọc bằng Signal nhưng không phải mọi field đều là `WritableSignal` công khai.

~~~ts
import {
  patchState,
  signalStore,
  withMethods,
  withState,
} from '@ngrx/signals';

export const CounterSignalStore = signalStore(
  { providedIn: 'root' },

  withState({
    count: 0,
    enabled: true,
  }),

  withMethods(store => ({
    increment(): void {
      patchState(store, state => ({
        count: state.count + 1,
      }));
    },

    reset(): void {
      patchState(store, { count: 0 });
    },
  })),
);
~~~

### 30.1. Test hợp đồng state qua methods

~~~ts
import { TestBed } from '@angular/core/testing';

it('NgRx SignalStore có initial count và update đúng', () => {
  TestBed.configureTestingModule({});

  const store = TestBed.inject(CounterSignalStore);

  expect(store.count()).toBe(0);
  expect(store.enabled()).toBeTrue();

  store.increment();

  expect(store.count()).toBe(1);
  expect(store.enabled()).toBeTrue();

  store.reset();

  expect(store.count()).toBe(0);
});
~~~

Điều quan trọng ở đây là ý tưởng test **initial rồi update qua public API**, tương tự giỏ hàng. Với NgRx SignalStore, `patchState` là API cập nhật state store, không đồng nghĩa caller được gọi `store.count.set(...)`.

### 30.2. Nếu dùng NgRx Store `selectSignal`

~~~ts
// NgRx Store khác Angular WritableSignal nguyên thủy:
readonly count = this.store.selectSignal(selectCount);
~~~

Signal selector chỉ để đọc state từ reducers. Khi muốn update, component dispatch action, reducer xử lý. Test reducer/action là test nguyên nhân của state; không ép kiểu `selectSignal` thành WritableSignal rồi gọi `set`.

### 30.3. Không thay thế bài test writable signal bằng test NgRx đầy đủ

Đề bài trực tiếp ở đây là **giá trị ban đầu và cập nhật writable signal**. Ví dụ NgRx chỉ cho thấy cùng hợp đồng trạng thái có thể được trình bày qua một owner khác; không phải lời mời tự bổ sung Actions/Reducers/Effects lớn khi không cần thiết.


## 31. Test theo bảng hành động: tránh chỉ kiểm tra trạng thái cuối

Khi có nhiều lần `set`/`update`, test chỉ assert ở cuối có thể bỏ sót trạng thái trung gian sai. Dùng bảng hành động và expected value sau **mỗi bước** giúp failure chỉ đúng đoạn.

### 31.1. Bảng kiểm thử Signal số

~~~ts
type CounterAction =
  | { readonly kind: 'set'; readonly value: number }
  | { readonly kind: 'add'; readonly value: number }
  | { readonly kind: 'multiply'; readonly value: number };

interface CounterStep {
  readonly action: CounterAction;
  readonly expected: number;
}

const steps: readonly CounterStep[] = [
  { action: { kind: 'add', value: 2 }, expected: 3 },
  { action: { kind: 'set', value: 7 }, expected: 7 },
  { action: { kind: 'multiply', value: 3 }, expected: 21 },
  { action: { kind: 'add', value: -1 }, expected: 20 },
  { action: { kind: 'set', value: 0 }, expected: 0 },
];
~~~

~~~ts
it('cập nhật từng bước giữ đúng expected state', () => {
  const count = signal(1);
  expect(count()).toBe(1);

  steps.forEach(({ action, expected }, index) => {
    switch (action.kind) {
      case 'set':
        count.set(action.value);
        break;

      case 'add':
        count.update(n => n + action.value);
        break;

      case 'multiply':
        count.update(n => n * action.value);
        break;
    }

    expect(count())
      .withContext('bước ' + (index + 1))
      .toBe(expected);
  });
});
~~~

Đây là một unit test thuần, không cần TestBed. `withContext` thuộc Jasmine; nếu runner khác, dùng message/assertion API tương đương.

### 31.2. Bảng trạng thái giỏ hàng có nhiều fields

| Bước | Lệnh | Lines | Units | Subtotal xu | Shipping xu | Total xu |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 0 | Khởi tạo | 0 | 0 | 0 | 0 | 0 |
| 1 | Thêm Laptop qty 2 × 12.500 | 1 | 2 | 25.000 | 0 | 25.000 |
| 2 | Thêm Camera qty 1 × 8.000 | 2 | 3 | 33.000 | 0 | 33.000 |
| 3 | Shipping 500 | 2 | 3 | 33.000 | 500 | 33.500 |
| 4 | Laptop qty 4 | 2 | 5 | 58.000 | 500 | 58.500 |
| 5 | Xóa Camera | 1 | 4 | 50.000 | 500 | 50.500 |
| 6 | Reset | 0 | 0 | 0 | 0 | 0 |

### 31.3. Test đúng từng checkpoint

~~~ts
it('chuỗi thao tác giỏ hàng qua các checkpoint', () => {
  const basket = new BasketState();

  function assertTotals(
    lines: number,
    units: number,
    subtotal: number,
    total: number,
  ): void {
    expect(basket.lineCount()).toBe(lines);
    expect(basket.unitCount()).toBe(units);
    expect(basket.subtotalCents()).toBe(subtotal);
    expect(basket.totalCents()).toBe(total);
  }

  assertTotals(0, 0, 0, 0);

  basket.addLine(laptop);
  assertTotals(1, 2, 25_000, 25_000);

  basket.addLine(camera);
  assertTotals(2, 3, 33_000, 33_000);

  basket.setShippingCents(500);
  assertTotals(2, 3, 33_000, 33_500);

  basket.setQuantity('l1', 4);
  assertTotals(2, 5, 58_000, 58_500);

  basket.removeLine('c1');
  assertTotals(1, 4, 50_000, 50_500);

  basket.reset();
  assertTotals(0, 0, 0, 0);
});
~~~

Nếu code vô tình giữ giá trị cũ của subtotal sau một update, assertion tại checkpoint tương ứng sẽ chỉ rõ lỗi, thay vì chờ đến cuối rồi thấy giỏ đã reset và test vẫn pass.

### 31.4. Khi nào kiểm thử table-driven?

Hợp lý khi có **nhiều chuỗi cùng operator** hoặc các edge cases lặp lại. Không cần đưa mọi test initial 3 dòng thành một test data-driven phức tạp khó đọc. Ưu tiên test biểu đạt nghiệp vụ rõ ràng.

## 32. Anti-pattern khi kiểm thử giá trị ban đầu và cập nhật WritableSignal

| Anti-pattern | Vấn đề | Cách sửa |
| --- | --- | --- |
| Chỉ test sau `set`, không test initial | Không phát hiện sai trạng thái khởi tạo | Assert initial trước thao tác |
| Chỉ `expect(signal).toBeTruthy()` | Kiểm tra hàm Signal, không phải giá trị | `expect(signal()).toBe(expected)` |
| Dùng `toBe([])` cho array mới | So reference khác | `toEqual([])` cho cấu trúc |
| Chỉ assert state cuối sau nhiều bước | Bỏ sót trạng thái trung gian | Checkpoint sau mỗi action |
| Giả định `set` tự validate số âm | Hiểu sai API | Test method validation riêng |
| Dùng `set(snapshot + 1)` khi muốn increment hiện tại | Có thể mất cập nhật xen giữa | `update(current => current + 1)` |
| Mutate array rồi `set(sameArray)` | Không tạo identity change, phá snapshot | Clone array/item trước |
| Clone outer nhưng mutate nested object | State cũ bị thay ngầm | Copy đủ đường dẫn nested |
| Custom equal chỉ so một field khi UI cần nhiều field | Nuốt thay đổi hợp lệ | Test mọi field có nghĩa |
| Coi `asReadonly` là deep freeze | Consumer vẫn có thể mutate object runtime | Readonly model + immutable boundary |
| Test dùng shared Signal ngoài `it` | Phụ thuộc thứ tự test | New Signal/instance mỗi test |
| Test ép `(state as any)._basket.set` | Bypass validation và public contract | Gọi methods public |
| Assert computed trước khi đọc mà đã chạy | Bỏ qua tính lazy | Khởi tạo counter, đọc rồi assert |
| Đếm exact Angular effect callbacks sau mọi set | Lịch chạy/batching có thể khác | Chờ ổn định, assert output cuối |
| Assert DOM ngay sau `createComponent` | Binding có thể chưa chạy | `whenStable` hoặc initial detectChanges |
| Luôn ép `fixture.detectChanges` và coi đó là notification test | Có thể che lỗi reactive scheduling | Chờ Angular tự đồng bộ khi cần |
| Test sửa root-injected state, assert component-scoped state | Hai instances khác nhau | Lấy provider từ fixture injector |
| Dùng `fakeAsync` lẫn `await` không kiểm soát | Timer/microtask khó xác định | Chọn một chiến lược |
| HTTP test chỉ check `items()` cuối | Không phát hiện GET dư hoặc không cancel | `expectOne/expectNone/cancelled` |
| Cho HTTP error tương đương kết quả `[]` | UI báo nhầm “không có kết quả” | Status union idle/loading/ready/error |
| Dùng Signal để đại diện mọi event click | Set cùng value có thể bị gộp | Event handler/command/Observable |
| Không dọn provider trong test | Test ảnh hưởng nhau | TestBed teardown, component destroy |
| Test cụ thể milliseconds của `Date.now` | Không deterministic | Clock mock/fixed timestamp |
| Coi client cancel là backend rollback | Sai với lệnh ghi | Server version/idempotency/confirmation |
| Test code có `@ts-expect-error` như Jasmine runtime | Gọi method không có thật | Đưa vào type-check test riêng |
| Dùng fixture mà mọi sort mode cho cùng thứ tự | Không phát hiện sort mode sai | Chọn fixture phân biệt expected outputs |

### 32.1. Một test có thể pass mà code vẫn sai

~~~ts
it('kiểm tra sai kiểu: chỉ nhìn giá trị cuối', () => {
  const state = signal({ count: 0 });
  const before = state();

  // Anti-pattern: mutate object cũ.
  before.count = 1;

  state.set(before);

  // Test này pass nhưng bỏ sót lỗi mutation.
  expect(state().count).toBe(1);
});
~~~

Test tốt hơn phải giữ snapshot trước, kiểm tra reference mới, hoặc dùng model `readonly` rồi cập nhật theo spread:

~~~ts
it('cập nhật bất biến không sửa snapshot cũ', () => {
  const state = signal<{
    readonly count: number;
  }>({ count: 0 });

  const before = state();

  state.update(current => ({
    ...current,
    count: current.count + 1,
  }));

  expect(state().count).toBe(1);
  expect(state()).not.toBe(before);
  expect(before.count).toBe(0);
});
~~~

### 32.2. Đừng test implementation chi tiết thay vì contract

Nếu service chuyển từ một Signal root object sang nhiều WritableSignals nhỏ nhưng vẫn giữ public API `addLine` và `totalCents`, tests dựa trên business values/DOM vẫn có giá trị. Test quá phụ thuộc private implementation (ví dụ tên field `_basket` hoặc số lần internal signal được update) sẽ vỡ dù behavior đúng.

## 33. Checklist khi review test của writable signal

1. **Initial value có được assert trước mọi update không?**
2. **Test gọi `signal()` để đọc giá trị, không assert chính hàm Signal?**
3. **Primitive có dùng `toBe`, object/array có dùng `toEqual` đúng lúc?**
4. **Giá trị ban đầu gồm đủ fields và trạng thái idle/rỗng hợp đồng không?**
5. **`set` có được test với nhiều giá trị, kể cả reset về ban đầu?**
6. **`update` có được test với nhiều bước và state hiện hành?**
7. **Có phân biệt set đích với update cộng dồn không?**
8. **Có kiểm thử no-op khi set cùng value không?**
9. **Có hiểu equality mặc định `Object.is` không?**
10. **Nếu custom equal, có test các field thực sự ảnh hưởng UI không?**
11. **Nếu state là object/array, có assert snapshot cũ không bị mutate không?**
12. **Có clone đủ nested array/object trên đường dẫn thay đổi không?**
13. **Các phần tử/nhánh không đổi có giữ reference nếu contract yêu cầu không?**
14. **Method validation có test input âm, 0, NaN, Infinity, missing ID không?**
15. **Command duplicate/no-op có giữ state reference hoặc trả kết quả rõ ràng không?**
16. **Có test invariant ID duy nhất, quantity trong range không?**
17. **Nhiều field liên quan có cập nhật cùng một transition không?**
18. **Có test reset sau nhiều cập nhật không?**
19. **Có test instance/test isolation không?**
20. **`asReadonly` có được hiểu là chặn method ghi chứ không phải deep freeze không?**
21. **Derived state có đọc qua `computed` và test expected values không?**
22. **Computed lazy/dynamic dependency có cần test không?**
23. **Component OnPush có test initial DOM không?**
24. **Có test DOM sau click và sau service update không?**
25. **Test có dùng fixture provider đúng instance không?**
26. **Có chọn `whenStable/detectChanges` đúng loại assertion không?**
27. **Có tránh assert exact effect callback timing không được bảo đảm không?**
28. **Nếu RxJS/HTTP ghi Signal, đã test status loading/success/error chưa?**
29. **Có kiểm tra request cũ bị cancel và outcome lỗi thời không được commit không?**
30. **GET trả `[]` được phân biệt với HTTP error không?**
31. **Subscription/DI owner được dọn đúng vòng đời không?**
32. **Test dùng dữ liệu và tiền tệ cố định/deterministic không?**
33. **Có tránh test implementation private hoặc code legacy không?**
34. **Có ranh giới rõ giữa unit tests Signal thuần và integration tests Angular/HTTP không?**

### 33.1. Ma trận test tối thiểu

| Tình huống | Giá trị mong đợi | Tham chiếu/luồng cần kiểm tra |
| --- | --- | --- |
| `signal(0)` ban đầu | 0 | Không cần fixture |
| `set(5)` | 5 | Đọc đồng bộ |
| `update(n=>n+2)` sau 5 | 7 | Đọc state hiện hành |
| `set(7)` lại | 7 | Computed không chạy lại nếu equal |
| `signal({a:1})` set object mới | {a:1} | Object reference mới |
| Custom equal coi hai objects tương đương | Giữ value trước | Không invalidated |
| Add line ID mới | Count/total tăng | Array mới |
| Add ID trùng | Không đổi state | Reference giữ nguyên |
| Set quantity cùng số | No-op | State reference giữ nguyên |
| Set quantity hợp lệ | Unit/total mới | Line mục tiêu clone |
| Set giftWrap | Flag mới | Clone line/options, giữ labels |
| Add label | Nhãn mới | Clone cả labels |
| Remove selected line | Selection null | Update hai fields nhất quán |
| Reset sau nhiều thao tác | Initial đầy đủ | New initial snapshot |
| DOM OnPush initial | Số dòng 0, tiền 0 | Đợi render |
| DOM sau click | Giá trị mới | Đợi notification/change detection |
| HTTP GET A rồi B | Items từ B | A bị unsubscribe |
| HTTP 503 rồi retry | Error rồi ready | Effect/stream còn sống |


## 34. Bài tập thực hành

**Bài 1 — Initial primitives.** Tạo bốn writable signals: `count=0`, `open=false`, `query=''`, `selectedId=null`. Viết test đọc đúng mỗi giá trị trước khi gọi `set`.

**Bài 2 — Set theo giá trị đích.** Cho `quantity=signal(3)`. Gọi `set(8)`, `set(1)`, `set(8)`. Viết assertion sau mỗi bước và giải thích vì sao `set` không giống cộng dồn.

**Bài 3 — Update theo giá trị hiện hành.** Cho `count=signal(2)`, thực hiện `update(+3)`, `set(10)`, `update(*2)`. Lập bảng giá trị từng bước và viết test chứng minh kết quả cuối 20.

**Bài 4 — Snapshot stale.** Một hàm đọc `old = count()`, sau đó callback khác gọi `count.set(12)`, rồi hàm đầu ghi `count.set(old+1)`. Giải thích lost update và sửa bằng `update`.

**Bài 5 — No-op và computed.** Viết một computed `doubled` có evaluation counter. Khởi tạo `count=5`, đọc computed, `set(5)` rồi đọc lại. Test mong đợi bao nhiêu lần computed tính? Tiếp tục `set(6)`.

**Bài 6 — Equality nguyên thủy.** Viết test với `NaN` và `+0/-0` dùng `Object.is`. Những trường hợp nào được coi bằng theo mặc định?

**Bài 7 — Reference equality.** Khởi tạo `signal(['A'])`, `set(['A'])`. Vì sao `toEqual(['A'])` pass nhưng `toBe(before)` không pass?

**Bài 8 — Nested immutable.** State là `{user:{name:'An',roles:['reader']},enabled:true}`. Đổi `roles` bằng cách thêm `'admin'` mà không mutate snapshot. Viết assertions cho root, user, roles mới và field enabled cũ.

**Bài 9 — Custom equal.** Filter có `term` và `sortBy`. Viết comparer đúng và test rằng cùng term nhưng khác sortBy **phải** được cập nhật.

**Bài 10 — Initial BasketState.** Tạo `new BasketState()`, assert tất cả fields initial, `lineCount/unitCount/subtotalCents/totalCents` và `selectedLine`.

**Bài 11 — Boundary numbers.** Test `setShippingCents` nhận 0, số nguyên dương, và từ chối `-1`, `NaN`, `Infinity`, `1.5`. Khi từ chối, reference có thay đổi không?

**Bài 12 — Duplicate ID.** Thêm hai `BasketLine` cùng `id='l1'`. Test số dòng, tổng và reference sau lần thêm thứ hai.

**Bài 13 — Nested labels.** Test `addLabel('l1','urgent')` phải clone bao nhiêu tầng? Viết `toBe/not.toBe` cho array, object phần tử, options và labels.

**Bài 14 — Selected removal.** Thêm hai dòng, chọn l1, xóa l1. Test selection, remaining IDs và snapshot trước khi xóa.

**Bài 15 — Reset nhiều bước.** Thêm Laptop, phí shipping 500, set quantity 4, chỉnh display, reset. Test tất cả giá trị ban đầu chứ không chỉ `lines=[]`.

**Bài 16 — Test fixture phân biệt hai sort modes.** Tạo hai dòng sao cho sort theo tên và sort theo giá cho **thứ tự ngược nhau**. Verify cả hai outputs và source array không bị sort trực tiếp.

**Bài 17 — DOM initial OnPush.** Dùng `TestBed.createComponent(BasketPanelComponent)` và `await fixture.whenStable()`. Assert DOM hiển thị đúng số dòng, tổng và empty state trước click.

**Bài 18 — DOM after click.** Bấm nút Thêm Laptop, đợi ổn định rồi test state và DOM. Nếu chỉ gọi `fixture.detectChanges()` cưỡng bức, bạn đang kiểm tra điều gì khác?

**Bài 19 — Type-level readonly.** Viết `Signal<number>` từ `WritableSignal<number>.asReadonly()`. Giải thích vì sao `readonlyValue.set(1)` là lỗi compile-time và vì sao `asReadonly` không khóa nested object.

**Bài 20 — Effect scheduling.** Một Angular `effect` ghi `count()` vào array. Gọi `set(1)` và `set(2)` liên tiếp. Vì sao không nên assert effect đã ghi chính xác `[0,1,2]` ngay lập tức?

**Bài 21 — HTTP latest-only.** `CatalogSignalState.search('angular')` rồi `search('rxjs')` trước khi GET A trả. Viết `HttpTestingController` test kiểm tra `requestA.cancelled` và state chỉ chứa kết quả B.

**Bài 22 — Error khác empty.** GET thất bại 503, sau đó thử lại trả `[]` thành công. Test sự khác biệt `load.kind='error'` và `load.kind='ready'`.

**Bài 23 — NgRx SignalStore.** Tạo store với `withState({count:0})` và method `increment` dùng `patchState`. Viết test initial và update, giải thích vì sao không gọi `store.count.set(5)`.

**Bài 24 — Bảng transitions.** Viết test theo bảng cho chuỗi giỏ hàng 0 → Laptop 2 → Camera 1 → shipping 500 → Laptop 4 → xóa Camera → reset. Assert count, units, subtotal và total sau từng bước.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Dùng `expect(count()).toBe(0)`, `expect(open()).toBeFalse()`, `expect(query()).toBe('')`, `expect(selectedId()).toBeNull()`.
2. Kết quả sau ba set: 8, 1, 8. `set` thay value đích, không cộng với hiện tại.
3. Sau update +3: 5; set 10: 10; update ×2: 20. Assert sau từng action.
4. Snapshot cũ có thể làm ghi lùi giá trị 12. Dùng `count.update(n=>n+1)` tại lúc commit.
5. Đọc lần đầu projector chạy 1; set(5) equal không chạy lại; set(6) rồi đọc thì projector chạy lần 2.
6. `Object.is(NaN,NaN)` true; `Object.is(0,-0)` false.
7. Hai array khác reference dù cùng cấu trúc; `toEqual` so nội dung, `toBe` so identity.
8. Tạo root mới, user mới, roles mới; giữ `enabled` và các nhánh không đổi. Snapshot trước có roles chỉ reader.
9. `equal:(a,b)=>a.term===b.term&&a.sortBy===b.sortBy`. Đổi sortBy phải làm source có value mới.
10. Giỏ rỗng, shipping 0, selectedId null, display compact false/sort name; counts/totals 0 và selectedLine undefined.
11. Input sai trả false và không đổi `basket()` reference; positive integer hợp lệ ghi được.
12. Lần add thứ hai trả false, lineCount=1, total không tăng, state/lines reference không đổi.
13. Clone root state, lines array, line object, options object, labels array; các line khác giữ reference.
14. Sau remove l1: selectedId null, chỉ còn c1. Snapshot trước vẫn có cả hai và selectedId l1.
15. Reset trả đủ initial fields, count/totals 0, selection null, options hiển thị mặc định.
16. Tạo tên A giá cao, tên Z giá thấp; sort name A→Z, sort price Z→A; source giữ thứ tự thêm.
17. Chờ fixture ổn định trước khi đọc DOM; kiểm tra thông báo giỏ rỗng và các giá trị 0.
18. Test auto notification nên chờ `whenStable()`; ép CD chỉ chứng minh giá trị hiển thị khi CD được gọi.
19. `Signal<T>` không có method ghi; readonly API không tự `Object.freeze` giá trị nested.
20. Angular effect scheduling có thể gộp updates; chờ stable, assert giá trị cuối/side effect sau đồng bộ lịch.
21. `switchMap` unsubscribe GET A khi B tới; `cancelled===true`, state cuối chỉ theo B.
22. Error 503 làm load error, còn response `[]` thành công làm load ready với items rỗng.
23. NgRx SignalStore phơi bày state Signals đọc và cho ghi qua methods/patchState; không biến field thành WritableSignal public.
24. Sau từng bước: (lines,units,subtotal,total) = (0,0,0,0); (1,2,25000,25000); (2,3,33000,33000); (2,3,33000,33500); (2,5,58000,58500); (1,4,50000,50500); (0,0,0,0).

</details>

## 35. Tài liệu tham khảo và phạm vi áp dụng

- [Angular Signals – Overview](https://angular.dev/guide/signals): `signal`, `WritableSignal.set/update`, `computed`, equality mặc định `Object.is`, `asReadonly`.
- [Angular WritableSignal API](https://angular.dev/api/core/WritableSignal): các phương thức và type của writable signal.
- [Angular Testing – Component scenarios](https://angular.dev/guide/testing/components-scenarios): `TestBed`, lifecycle fixture và chờ render ổn định.
- [Angular Testing – Utility APIs](https://angular.dev/guide/testing/utility-apis): `ComponentFixture`, `detectChanges`, `whenStable` và các test helpers.
- [Angular Zoneless testing](https://angular.dev/guide/zoneless): khác biệt giữa ép change detection và kiểm thử notification tự nhiên.
- [Angular HTTP testing](https://angular.dev/guide/http/testing): `provideHttpClientTesting`, `HttpTestingController`, `TestRequest.cancelled`.
- [NgRx Signals](https://ngrx.io/guide/signals/signal-store): so sánh public state Signals với state methods/patch updaters.

**Giả định:** ví dụ BasketState là mô hình học tập, không phải logic tính tiền/hợp đồng giá thuê thực tế; phí và giá được biểu diễn bằng số nguyên cents để dễ test. API `/api/catalog` là endpoint giả định. Các code snippets rời có thể cần import types và providers từ các phần liên quan khi ghép thành ứng dụng. Cần đối chiếu Angular/NgRx major version đã cài trước khi chạy bộ test trong repo; vòng Content QA/refactor chuyên môn và build/test thực tế thuộc giai đoạn riêng theo quy trình.

## 36. Tổng kết

- **Bắt đầu bằng initial value.** `signal(initial)` phải trả đúng giá trị trước mọi thao tác, kể cả empty/null và cấu trúc state phức tạp.
- **Kiểm thử `set` và `update` theo ý nghĩa khác nhau.** `set` đặt giá trị đích; `update` lấy giá trị hiện hành lúc thực thi và tạo next value.
- **Test từng bước, không chỉ trạng thái cuối.** Một bảng action–expected value giúp thấy chính xác transition nào sai.
- **Mặc định Angular dùng `Object.is`.** Primitive cùng giá trị có thể là no-op; object/array mới là reference khác dù cùng nội dung.
- **Custom equality phải được kiểm thử trên mọi field quan trọng.** So thiếu field có thể nuốt update hợp lệ.
- **Bất biến là hợp đồng của state owner.** Khi sửa nested array/object, tạo reference mới đủ đường dẫn; snapshot cũ phải nguyên vẹn.
- **`asReadonly()` bảo vệ API ghi, không deep-freeze runtime object.** Dùng types readonly, methods và copy tại boundary phù hợp.
- **No-op/validation phải có tests.** ID sai, số lượng ngoài range, giá trị trùng không nên sửa state không cần thiết.
- **Đừng duy trì writable bản sao cho giá trị có thể dẫn xuất.** Dùng `computed` cho counts, totals, lựa chọn và danh sách hiển thị.
- **Tách unit test Signal khỏi Angular integration test.** Đọc Signal đồng bộ sau set/update; DOM cần change detection/`whenStable`.
- **Test OnPush theo hành vi người dùng.** Cần kiểm tra cả state và nội dung DOM sau click/service method, đồng thời lấy đúng provider instance.
- **Angular `effect` và HTTP có lịch riêng.** Không giả định mỗi set đều lập tức chạy effect hay request; với RxJS kiểm tra cancel/status và quyền commit kết quả.
- **Không nhầm thành công rỗng với lỗi.** `ready+[]` và `error` là hai outcome cần được test.
- **Giữ test cô lập và deterministic.** Tạo Signal/state instance mới, dữ liệu cố định, clock có thể mock và cleanup fixture.

Một test tốt cho writable signal không chỉ chứng minh “giá trị cuối đúng”. Nó chứng minh **đúng initial state, đúng từng lần ghi, không làm hỏng snapshot cũ, không tạo thay đổi thừa và thể hiện chính xác giá trị mà Angular đang cho người dùng nhìn thấy**. Đó là nền tảng để kết hợp Signals với RxJS và NgRx mà vẫn kiểm soát được các chuyển đổi trạng thái đồng bộ lẫn bất đồng bộ.
