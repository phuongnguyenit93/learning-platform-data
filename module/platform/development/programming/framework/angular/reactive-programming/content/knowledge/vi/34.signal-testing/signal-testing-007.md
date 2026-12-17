# Kiểm thử toObservable cùng thời điểm ổn định của state

Khi Angular dùng **Signals** để giữ state cục bộ nhưng RxJS để điều phối HTTP, một cách kết nối thường gặp là `toObservable(computedSignal)`. Tưởng chừng đơn giản: thay Signal, Observable phát giá trị mới. Tuy nhiên, **không có quan hệ “một lần `signal.set()` thì lập tức một `next()`”**. `toObservable` theo dõi Signal thông qua Angular `effect`, đẩy giá trị vào `ReplaySubject`, và các lần ghi state liên tiếp có thể được **gom thành một giá trị ở thời điểm state ổn định** (*stabilization*).

Điều này rất quan trọng ở màn hình tìm thiết bị cho thuê. Khi người dùng đổi từ khóa từ `'xe'` sang `'máy'` và đồng thời chọn thành phố `'HN'`, ta không muốn vô tình gửi ba HTTP request với các tổ hợp nửa cũ, nửa mới. Nhưng cũng không được lầm rằng đổi Signal **hủy HTTP đang chạy ngay trong cùng câu lệnh**: nếu cancellation chỉ nằm ở `switchMap` sau `toObservable`, nó diễn ra khi Observable thực sự phát snapshot mới sau stabilization.

Bài thuộc chương **Kiểm thử Signals** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử các chuyển đổi state. Chủ đề trực tiếp là **kiểm thử `toObservable` cùng thời điểm ổn định của state**, không phải bài giới thiệu tổng quát về `TestScheduler` hay thiết kế toàn bộ Store.

Các ID, giá và đường dẫn API trong bài chỉ là **dữ liệu học tập giả lập**, không phải dữ liệu hoặc quy tắc nghiệp vụ thực tế của Rental App. Các ví dụ dựa trên Angular standalone, Angular Signals, RxJS, `TestBed` và `HttpTestingController`; API dùng trong dự án thực cần được đối chiếu với phiên bản Angular/NgRx đã cài.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `toObservable(signal)` dùng `effect` và `ReplaySubject` như thế nào.
2. Phân biệt **giá trị hiện hành khi gọi `signal()`** với **notification đã được phát qua Observable**.
3. Mô tả stabilization: các lần `set()/update()` liên tiếp trước khi effect chạy có thể chỉ tạo **một emission cuối**.
4. Giải thích vì sao **giá trị đầu tiên có thể được replay đồng bộ** sau khi đã có trong subject, còn **các cập nhật mới được effect xử lý bất đồng bộ**.
5. Dùng `TestBed`, `fixture.whenStable()` và, khi phiên bản Angular hỗ trợ, `TestBed.tick()` để kiểm soát lượt đồng bộ hóa.
6. Kiểm thử Signal nguồn, `computed` phụ thuộc nhiều Signal và các tổ hợp state không được phép xuất hiện.
7. Kiểm tra equality mặc định, comparator tùy chỉnh và `distinctUntilChanged` ở ranh giới RxJS.
8. Nhận diện ranh giới subscription/teardown: unsubscribe consumer không đồng nghĩa với hủy effect do `toObservable` tạo.
9. Kiểm thử `toObservable → distinctUntilChanged → switchMap → HttpClient` bằng `HttpTestingController`.
10. Tách kiểm thử stabilization của Angular khỏi marble tests của RxJS và kiểm thử DOM `OnPush`.

## 2. Bản chất của việc chuyển Signal thành Observable

```mermaid
flowchart LR
  U["set/update Signal"] --> S["Signal state hiện hành"]
  S --> E["Angular effect khi đồng bộ hóa"]
  E --> R["ReplaySubject(1) của toObservable"]
  R --> O["Observable subscribers"]
  O --> P["RxJS filter/switchMap/HTTP"]
  S --> C["computed() đọc đồng bộ"]
  C --> T["Angular template"]
```

Ý chính:

- Signal giữ một **giá trị hiện hành**, truy cập đồng bộ bằng `count()`, `query()`.
- `computed` dẫn xuất từ các Signals và cũng được đọc đồng bộ; các tính toán dẫn xuất là lazy/cached theo dependency.
- `toObservable` tạo một `effect` quan sát giá trị Signal và đưa snapshot vào `ReplaySubject`.
- Effect chạy trong cơ chế đồng bộ hóa Angular, không chạy lại đồng bộ ngay giữa từng câu lệnh `set()`.
- Consumer của Observable có thể nhận **giá trị gần nhất được replay**, nhưng đó là **giá trị cuối đã được effect ghi vào subject**, không nhất thiết là lần `set` cuối chưa được xử lý.

| Thao tác | Signal | Observable tạo bởi `toObservable` |
|---|---|---|
| `state.set(1)` | `state()` đọc ngay `1` | Chưa nhất thiết phát `1` |
| `state.set(2)` trong cùng lượt đồng bộ | `state()` đọc ngay `2` | Có thể chưa phát gì mới |
| `state.set(3)` trước khi Angular đồng bộ effect | `state()` đọc ngay `3` | Thường chỉ phát `3` sau stabilization |
| Subscribe sau khi subject đã có `3` | Vẫn đọc `3` | Subscriber mới có thể nhận `3` **ngay khi subscribe** |
| Hủy một subscriber | Signal vẫn sống | Subscriber ấy ngừng nhận; effect có thể vẫn sống theo injector |

**Chú ý cách diễn đạt:** Không phải Angular luôn “đợi một microtask cố định” hay “đợi 0 ms”. Thời điểm effect được xử lý tùy loại effect, cơ chế change detection, injection context và phiên bản framework. Test nên đợi **Angular trở nên ổn định**, thay vì dựa vào một `setTimeout(0)` không được bảo đảm.

## 3. Stabilization không giống debounce theo thời gian

Giả sử:

```ts
import { signal } from '@angular/core';

const text = signal('x');

text.set('xe');
text.set('xe đạp');
text.set('máy');

// Đọc Signal ngay:
console.log(text()); // 'máy'
```

Nếu một `toObservable(text)` đã được tạo và đang theo dõi Signal, những lần ghi này có thể xảy ra **trước lần effect tiếp theo**. Khi effect được chạy, nó đọc **`'máy'`**, nên Observable không nhất thiết phát hai giá trị trung gian `'xe'`, `'xe đạp'`.

Đây là **coalescing theo chu kỳ ổn định của Signals**, không phải `debounceTime(300)`:

| `toObservable` stabilization | RxJS `debounceTime(300)` |
|---|---|
| Theo lịch xử lý effect của Angular | Theo cửa sổ thời gian RxJS 300 ms |
| Gom các thay đổi xảy ra trước lần effect quan sát | Bỏ emissions đến gần nhau trong 300 ms |
| Không bảo đảm “đợi 300 ms sau lần nhập cuối” | Định nghĩa cụ thể khoảng chờ `300 ms` |
| Áp dụng trước khi giá trị tới RxJS pipeline | Áp dụng sau khi Observable đã phát |
| Test với `TestBed` và đồng bộ Angular | Test với `TestScheduler` hoặc timer đã điều khiển |

Người dùng gõ chậm, giữa các ký tự Angular đã có dịp ổn định, thì `toObservable` **vẫn có thể phát từng từ khóa**. Muốn “ngừng gõ 300 ms mới tìm”, phải dùng một chính sách debounce rõ trong pipeline; không lấy stabilization để thay debounce.

## 4. Đọc timeline trước khi viết test

Giả sử `query` ban đầu là `''` và `toObservable(query)` đã chạy một lượt effect để đưa `''` vào subject.

```text
Thời điểm                         Signal query()        toObservable(query)
T0: effect ban đầu đã chạy         ''                    next('')
T1: query.set('xe')                'xe'                  chưa có next mới
T2: query.set('máy')               'máy'                 chưa có next mới
T3: query.set('ống kính')          'ống kính'            chưa có next mới
T4: Angular xử lý effect          'ống kính'            next('ống kính')
T5: subscriber mới đăng ký        'ống kính'            replay('ống kính')
```

**Không suy T1–T4 luôn cách nhau một số mili-giây cố định.** Timeline này nói về **thứ tự logic** giữa ghi Signal và flush effect. Trong test, `T4` được xác lập bằng một bước đồng bộ Angular tường minh.

Nếu bắt đầu subscribe vào Observable **trước lần effect đầu tiên**, không được khẳng định nó nhất thiết phát `''` ngay trong chính lệnh `subscribe()`. Nếu effect đã chạy và `ReplaySubject` có giá trị, **lần subscribe về sau có thể nhận snapshot đó đồng bộ**.

Đây là hai tình huống riêng cần test, thay vì viết một assertion “`toObservable` luôn async” hoặc “luôn sync” đều sai.

## 5. Chuẩn bị môi trường kiểm thử đáng tin cậy

Những ví dụ dưới đây dùng Angular testing utilities và Jasmine-style assertions:

```ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  signal,
} from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { Observable, Subscription } from 'rxjs';

@Component({
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: '<p>Test host</p>',
})
class SignalTestHostComponent {}
```

Để tạo `toObservable` ở nơi hợp lệ, dùng `TestBed.runInInjectionContext`:

```ts
TestBed.configureTestingModule({
  imports: [SignalTestHostComponent],
});

const fixture = TestBed.createComponent(SignalTestHostComponent);
const count = signal(0);

const count$ = TestBed.runInInjectionContext(
  () => toObservable(count)
);

// Chờ Angular hoàn thành các công việc được lên lịch:
fixture.detectChanges();
await fixture.whenStable();
```

**Vì sao cần injection context?** `toObservable` cần context để tạo effect và gắn `DestroyRef` cho cleanup. Gọi nó trong một hàm thường ngoài DI mà không truyền `Injector` có thể dẫn đến lỗi runtime. `runInInjectionContext` cung cấp context hợp lệ trong test. Trong class injectable/component, field initializer hoặc constructor theo đúng DI thường đã có context.

`fixture.whenStable()` cho phép test đợi Angular xử lý tác vụ còn pending của test application. Nó **không phải một timer** và không có nghĩa mọi Observable bất tận đã complete. Nếu code không có fixture, có thể dùng API đồng bộ hóa `TestBed.tick()` ở những phiên bản Angular đã hỗ trợ; nên kiểm tra chính xác public API theo version của dự án.

## 6. Test đầu tiên: giá trị cuối sau nhiều lần ghi liên tiếp

```ts
describe('toObservable stabilization', () => {
  it('chỉ phát trạng thái cuối của nhiều lần set trước khi ổn định',
     async () => {
    TestBed.configureTestingModule({
      imports: [SignalTestHostComponent],
    });
    const fixture = TestBed.createComponent(SignalTestHostComponent);
    const count = signal(0);
    const count$ = TestBed.runInInjectionContext(
      () => toObservable(count)
    );
    const seen: number[] = [];
    const subscription = count$.subscribe(value => seen.push(value));

    fixture.detectChanges();
    await fixture.whenStable();
    expect(seen).toEqual([0]);

    count.set(1);
    count.set(2);
    count.set(3);

    expect(count()).toBe(3); // Signal đọc được ngay.
    expect(seen).toEqual([0]); // Effect chưa chạy trong call stack này.

    await fixture.whenStable();
    expect(seen).toEqual([0, 3]);

    subscription.unsubscribe();
    fixture.destroy();
  });
});
```

Test kiểm tra **hai trạng thái quan sát khác nhau**: sau `set()`, Signal đã bằng `3` nhưng Observable chưa nhất thiết có notification mới; sau khi Angular ổn định, subscriber nhận `3` **một lần**, không nhận `1, 2`.

Không dùng `await Promise.resolve()` một lần như một “bí quyết flush effect”: thứ tự microtask và root/view effect có thể khác theo Angular version, zone/zoneless setup và cấu hình scheduler. Dùng cơ chế đồng bộ hóa của Angular testing framework.

## 7. Test ngược lại: hai lượt ổn định thì có hai emissions

```ts
it('mỗi lượt ổn định có thể tạo một emission riêng', async () => {
  TestBed.configureTestingModule({
    imports: [SignalTestHostComponent],
  });
  const fixture = TestBed.createComponent(SignalTestHostComponent);
  const value = signal('idle');
  const value$ = TestBed.runInInjectionContext(
    () => toObservable(value)
  );
  const seen: string[] = [];
  const subscription = value$.subscribe(x => seen.push(x));

  fixture.detectChanges();
  await fixture.whenStable();

  value.set('loading');
  await fixture.whenStable(); // Lượt đồng bộ thứ nhất.

  value.set('success');
  await fixture.whenStable(); // Lượt đồng bộ thứ hai.

  expect(seen).toEqual(['idle', 'loading', 'success']);
  subscription.unsubscribe();
  fixture.destroy();
});
```

Nếu `loading` và `success` được ghi **trong cùng một lượt đồng bộ**, có thể chỉ thấy `success`. Đó không phải là “mất dữ liệu” từ góc nhìn Signal state: `toObservable` đại diện cho **giá trị state ổn định**, không phải một hàng đợi ghi lại tất cả action.

**Hệ quả thiết kế:** Nếu hệ thống cần bảo toàn **từng event** (click Submit, log kiểm toán, hai command POST liên tiếp), không mã hóa các event ấy như `signal.set(event)` rồi hy vọng `toObservable` phát từng lần. Dùng `Subject`, action stream hoặc Observable nguồn sự kiện thích hợp; Signals lưu **state hiện hành**.

## 8. Test initial emission và replay của subscriber mới

`toObservable` sử dụng một `ReplaySubject` để lưu giá trị gần nhất effect đã phát. Điều cần test là **thời điểm có giá trị để replay**, không phải đoán từ thời điểm vừa tạo Observable.

```ts
it('subscriber đến muộn nhận snapshot đã ổn định ngay khi subscribe',
   async () => {
  TestBed.configureTestingModule({
    imports: [SignalTestHostComponent],
  });
  const fixture = TestBed.createComponent(SignalTestHostComponent);
  const state = signal('A');
  const output$ = TestBed.runInInjectionContext(
    () => toObservable(state)
  );

  const early: string[] = [];
  const earlySub = output$.subscribe(value => early.push(value));
  fixture.detectChanges();
  await fixture.whenStable();
  expect(early).toEqual(['A']);

  state.set('B');
  await fixture.whenStable();
  expect(early).toEqual(['A', 'B']);

  const late: string[] = [];
  const lateSub = output$.subscribe(value => late.push(value));
  // ReplaySubject đã có B, nên late subscriber nhận B đồng bộ.
  expect(late).toEqual(['B']);

  earlySub.unsubscribe();
  lateSub.unsubscribe();
  fixture.destroy();
});
```

Lần subscribe đầu tiên có thể phát đồng bộ **nếu effect đã kịp ghi giá trị trước đó**, hoặc chưa có next cho đến khi Angular đồng bộ. Test trên chỉ khẳng định trạng thái đầu **sau khi ổn định**; nó không dựa vào giả định yếu về lịch effect trước lần `subscribe()` đầu tiên.

## 9. Test `computed` phụ thuộc nhiều Signal: snapshot nhất quán

Hãy xét bộ lọc có hai nguồn đồng bộ: từ khóa và thành phố. Thay vì tạo hai `toObservable` rồi `combineLatest` để ghép lại, ta có thể tạo **một `computed` của toàn bộ query** và chuyển snapshot đó thành Observable:

```ts
interface SearchCriteria {
  readonly text: string;
  readonly cityId: string | null;
}

const text = signal('');
const cityId = signal<string | null>(null);

const criteria = computed<SearchCriteria>(() => ({
  text: text().trim().toLocaleLowerCase('vi'),
  cityId: cityId(),
}));

// Tạo trong Angular injection context:
const criteria$ = TestBed.runInInjectionContext(
  () => toObservable(criteria)
);
```

Test một lượt chỉnh sửa gồm nhiều lần ghi:

```ts
it('không phát query chứa tổ hợp nửa cũ nửa mới', async () => {
  TestBed.configureTestingModule({
    imports: [SignalTestHostComponent],
  });
  const fixture = TestBed.createComponent(SignalTestHostComponent);
  const text = signal('');
  const city = signal<string | null>(null);
  const criteria = computed<SearchCriteria>(() => ({
    text: text().trim().toLocaleLowerCase('vi'),
    cityId: city(),
  }));
  const criteria$ = TestBed.runInInjectionContext(
    () => toObservable(criteria)
  );
  const seen: SearchCriteria[] = [];
  const subscription = criteria$.subscribe(query => seen.push(query));

  fixture.detectChanges();
  await fixture.whenStable();
  expect(seen).toEqual([{ text: '', cityId: null }]);

  text.set(' XE ');
  city.set('HCM');
  text.set('máy');
  // Đồng bộ đọc được tổ hợp cuối:
  expect(criteria()).toEqual({ text: 'máy', cityId: 'HCM' });

  await fixture.whenStable();
  expect(seen).toEqual([
    { text: '', cityId: null },
    { text: 'máy', cityId: 'HCM' },
  ]);

  subscription.unsubscribe();
  fixture.destroy();
});
```

Test chứng minh Observable không phát những tổ hợp trung gian `{text:'xe',cityId:null}` hoặc `{text:'xe',cityId:'HCM'}` **nếu các thay đổi thực sự nằm trước cùng một lần effect ổn định**.

**Ranh giới của bảo đảm:** Nếu giữa hai lệnh `set` có một `await`, event handler khác, change-detection pass hoặc một lệnh test cố tình flush effect, ta đã tạo **hai lượt ổn định**, khi đó hoàn toàn có thể có emission trung gian. Vì thế test phải thể hiện đúng trình tự mà ứng dụng thật có.

## 10. So sánh hai cách ghép nhiều Signal với RxJS

Giả sử một ứng dụng đang viết:

```ts
const city$ = toObservable(city);
const text$ = toObservable(text);

const criteria$ = combineLatest([text$, city$]).pipe(
  map(([rawText, cityId]) => ({
    text: rawText.trim().toLocaleLowerCase('vi'),
    cityId,
  })),
);
```

Đoạn trên là **mảnh code cần đặt trong injection context** và import `combineLatest/map` từ RxJS. Nó có thể hoạt động tốt khi hai nguồn độc lập, nhưng **không đảm bảo tuyệt đối không có snapshot trung gian** khi mỗi `toObservable` có effect riêng và các emissions đến khác lượt hoặc cùng lượt nhưng có thứ tự xử lý. `combineLatest` phát lại mỗi khi một input phát sau khi cả hai đã có giá trị.

Nếu mục tiêu là **một criteria snapshot đồng bộ, nhất quán với state Signals ở cuối lượt thay đổi**, hướng thường đơn giản hơn:

```ts
const criteria = computed(() => ({
  text: text().trim().toLocaleLowerCase('vi'),
  cityId: city(),
}));

const criteria$ = toObservable(criteria);
```

Như vậy Angular `computed` tạo một snapshot từ các giá trị hiện hành, rồi `toObservable` đưa **một dependency** sang RxJS. Điều này không loại bỏ mọi race của HTTP, nhưng làm rõ rằng state query phải ổn định như **một tổ hợp** trước khi đi vào pipeline.

### Khi nào `combineLatest` vẫn thích hợp?

Khi một input thật sự là Observable độc lập (HTTP, FormControl, WebSocket) hoặc bạn muốn kết hợp các luồng đến từ những nguồn có timing khác nhau, `combineLatest` có semantics rõ ràng. Không cần ép mọi thứ vào một `computed` chỉ vì có Signals; chọn ranh giới theo **nguồn dữ liệu thật**.

## 11. Equality mặc định: ghi cùng giá trị không nhất thiết tạo emission

WritableSignal dùng equality mặc định `Object.is` để quyết định giá trị có thay đổi không. Khi cùng primitive được ghi lại, một lần `set` tương đương **không đánh dấu thay đổi mới**:

```ts
it('set cùng primitive không tạo emission mới', async () => {
  TestBed.configureTestingModule({
    imports: [SignalTestHostComponent],
  });
  const fixture = TestBed.createComponent(SignalTestHostComponent);
  const count = signal(5);
  const value$ = TestBed.runInInjectionContext(
    () => toObservable(count)
  );
  const seen: number[] = [];
  const sub = value$.subscribe(x => seen.push(x));

  fixture.detectChanges();
  await fixture.whenStable();
  expect(seen).toEqual([5]);

  count.set(5);
  count.update(value => value);
  await fixture.whenStable();
  expect(seen).toEqual([5]);

  count.set(6);
  await fixture.whenStable();
  expect(seen).toEqual([5, 6]);

  sub.unsubscribe();
  fixture.destroy();
});
```

Không kết luận `toObservable` “bỏ sự kiện không mong muốn”: chính **Signal equality** đã quyết định có invalidation hay không. `toObservable` không phải event journal nên không phát một next cho mỗi lời gọi `set`.

### Object mới có cùng nội dung: khác reference

```ts
interface LocalFilter {
  readonly text: string;
  readonly cityId: string | null;
}

const filter = signal<LocalFilter>({ text: 'xe', cityId: 'HCM' });

filter.set({ text: 'xe', cityId: 'HCM' });
// Object mới khác reference dù các field giống nhau.
```

Với equality mặc định, object mới có thể kích hoạt một lần tính `computed` và một emission `toObservable` sau ổn định. Khi chuyển sang HTTP, nên dùng **comparator theo nội dung có ý nghĩa** hoặc giữ identity ổn định khi state thực sự không đổi.

## 12. `distinctUntilChanged` sau `toObservable`: kiểm thử đúng tầng

Nếu `criteria` được dẫn xuất thành object mới, ta muốn không gửi HTTP lại khi normalized text và cityId **vẫn như cũ**:

```ts
import { distinctUntilChanged } from 'rxjs';

function sameSearchCriteria(
  a: SearchCriteria,
  b: SearchCriteria,
): boolean {
  return a.text === b.text && a.cityId === b.cityId;
}

const criteria$ = toObservable(criteria).pipe(
  distinctUntilChanged(sameSearchCriteria),
);
```

Ở đây `criteria` là computed Signal trong injection context hợp lệ. `distinctUntilChanged` chỉ so **những giá trị đã đến Observable**, không khiến `effect` chạy đồng bộ hay thay đổi semantics stabilization.

Test đầy đủ hai lượt ổn định có cùng nội dung:

```ts
it('comparator RxJS bỏ snapshot nội dung trùng', async () => {
  TestBed.configureTestingModule({
    imports: [SignalTestHostComponent],
  });
  const fixture = TestBed.createComponent(SignalTestHostComponent);
  const raw = signal('  XE  ');
  const city = signal<string | null>('HCM');
  const criteria = computed<SearchCriteria>(() => ({
    text: raw().trim().toLocaleLowerCase('vi'),
    cityId: city(),
  }));
  const criteria$ = TestBed.runInInjectionContext(() =>
    toObservable(criteria).pipe(
      distinctUntilChanged(sameSearchCriteria)
    )
  );
  const seen: SearchCriteria[] = [];
  const sub = criteria$.subscribe(value => seen.push(value));

  fixture.detectChanges();
  await fixture.whenStable();
  expect(seen).toEqual([{ text: 'xe', cityId: 'HCM' }]);

  raw.set('xe');
  await fixture.whenStable();
  // Computed tạo object mới, nhưng comparator giữ output yên.
  expect(seen).toEqual([{ text: 'xe', cityId: 'HCM' }]);

  raw.set('máy');
  await fixture.whenStable();
  expect(seen).toEqual([
    { text: 'xe', cityId: 'HCM' },
    { text: 'máy', cityId: 'HCM' },
  ]);

  sub.unsubscribe();
  fixture.destroy();
});
```

**Phải so đủ field ảnh hưởng API.** Nếu query có thêm `sortOrder`, `page`, `pageSize` hoặc quyền/scope, comparator chỉ so `text` sẽ chặn request hợp lệ khi field khác đổi. Comparator đúng là một phần của **hợp đồng nghiệp vụ**, không chỉ một mẹo tối ưu.

## 13. Equality ngay ở Signal và comparator ở RxJS khác nhau

Angular Signals có thể được khai báo với `equal` tùy chỉnh:

```ts
const filters = signal<SearchCriteria>(
  { text: 'xe', cityId: 'HCM' },
  { equal: sameSearchCriteria }
);

filters.set({ text: 'xe', cityId: 'HCM' });
// Vì comparator trả true, Signal không thay đổi theo quan sát.
```

Hai nơi này kiểm soát **hai giai đoạn khác nhau**:

| Đặt comparator ở đâu? | Tác dụng | Không tự làm được |
|---|---|---|
| `signal(...,{equal})` | Chặn invalidation của chính Signal khi hai giá trị được xem là bằng | Không so sánh dữ liệu đến từ Observable ngoài Signal |
| `computed(...,{equal})` ở phiên bản hỗ trợ | Chặn thông báo downstream khi computed output tương đương | Không ghi nhận từng event bị bỏ |
| `distinctUntilChanged` sau `toObservable` | Chặn emissions tới operators phía sau | Không ngăn effect của `toObservable` đọc Signal |

Không “tối ưu” bằng một comparator thiếu field hoặc bỏ qua đổi scope. Trong hệ thống nhiều tenant, hai query có cùng `text/cityId` nhưng **khác session** không nhất thiết tương đương: phải có chính sách reset/cancel và/hoặc key theo scope ở tầng truy cập dữ liệu.

## 14. Subscription và vòng đời: unsubscribe consumer khác destroy effect

`toObservable` tạo một effect gắn với **injection context**, thông thường được dọn khi context bị hủy. Trong khi đó, một consumer có thể subscribe/unsubscribe nhiều lần vào Observable trả về:

```text
Injector của feature
  └─ toObservable(criteria) tạo effect + ReplaySubject
        ├─ Subscriber A (AsyncPipe) ─ unsubscribe khi view hủy
        └─ Subscriber B (logic test) ─ unsubscribe khi test kết thúc

Hủy Subscriber A:
  A không nhận giá trị mới.
  Không tự suy effect bên trong toObservable đã bị destroy.

Hủy injector:
  Angular dọn effect gắn với context.
```

Test việc dừng nhận next cho **một subscription**:

```ts
it('unsubscribed consumer không nhận emissions tiếp theo', async () => {
  TestBed.configureTestingModule({
    imports: [SignalTestHostComponent],
  });
  const fixture = TestBed.createComponent(SignalTestHostComponent);
  const count = signal(0);
  const count$ = TestBed.runInInjectionContext(
    () => toObservable(count)
  );
  const seen: number[] = [];
  const sub = count$.subscribe(value => seen.push(value));

  fixture.detectChanges();
  await fixture.whenStable();
  sub.unsubscribe();

  count.set(1);
  await fixture.whenStable();
  expect(seen).toEqual([0]);

  fixture.destroy();
});
```

Test này **chỉ chứng minh consumer đã unsubscribed**. Nó không khẳng định effect đã bị hủy khi subscriber cuối cùng unsubscribe, cũng không khẳng định nguồn HTTP đã được cancel. Hủy một RxJS subscription **downstream của `switchMap/HttpClient`** có thể cancel HTTP client tương ứng; hủy riêng subscriber của `toObservable` không phải cơ chế chung để dừng các side effects khác.

### Không giả định Observable tự complete khi injector bị hủy

Một `DestroyRef` dọn effect không đồng nghĩa một yêu cầu nghiệp vụ phải nhận `complete`. Đừng viết logic quan trọng như “chỉ logout khi `toObservable(state)` complete”. Logout phải là **event/hành động rõ** trong layer auth; không dựa vào completion ngầm định của adapter.

## 15. `TestBed.tick()`, `whenStable()`, `fakeAsync` và marble test khác gì nhau?

| Công cụ | Mục tiêu | Điều cần tránh |
|---|---|---|
| `fixture.detectChanges()` | Chạy change detection cho fixture | Cho rằng tự động flush mọi tác vụ async bên ngoài |
| `await fixture.whenStable()` | Đợi các công việc Angular đang theo dõi được đồng bộ | Dùng với nguồn vô hạn/ngoài Angular mà chờ complete |
| `TestBed.tick()` nếu version hỗ trợ | Đồng bộ ApplicationRef/test effects theo public testing API | Gọi trên version không có method |
| `fakeAsync/tick()/flushMicrotasks()` | Điều khiển timer/microtask theo fakeAsync zone | Coi một lần `tick(0)` luôn tương đương Angular stabilization mọi cấu hình |
| `TestScheduler.run()` | Virtual time cho toán tử RxJS hỗ trợ scheduler | Coi `run()` tự flush Angular Signal effects |
| `HttpTestingController.flush()` | Chủ động phát HTTP response giả tới subscriber | Coi việc flush tự bảo đảm view `OnPush` đã render |

Một lựa chọn thực dụng trong Angular TestBed integration tests là:

```ts
fixture.detectChanges();
await fixture.whenStable();

state.set(newValue);
await fixture.whenStable();

fixture.detectChanges(); // Nếu cần assert HTML sau đồng bộ.
```

Ở Angular phiên bản có `TestBed.tick()`, bạn có thể dùng lệnh đồng bộ hóa tường minh phù hợp:

```ts
// Biến thể cho những Angular version có API này:
state.set(newValue);
TestBed.tick();
expect(seen.at(-1)).toEqual(newValue);
```

Đây là **biến thể API theo phiên bản**, không phải lời gọi cần dùng đồng thời với `await fixture.whenStable()` trong mọi test. Chọn một cơ chế đồng bộ hóa đáng tin và dùng nhất quán.

### Vì sao `TestScheduler` đơn thuần không đủ?

`TestScheduler` điều khiển thời gian ảo của các RxJS operators như `debounceTime`. Còn **lịch chạy của `effect` Angular** không phải mặc nhiên là một marble scheduler. Đưa một `toObservable(signal)` vào `expectObservable` mà không chủ động đồng bộ Angular có thể khiến test fail/hang hoặc ghi sai thời điểm, dù toán tử RxJS không sai.

Tách:

1. **Test bridge**: Signal writes → Angular stabilization → `toObservable` emissions, dùng TestBed.
2. **Test operator**: Observable giả → RxJS map/filter/debounce/switchMap, dùng TestScheduler.
3. **Test integration**: Signal → Observable → HttpClient → UI, dùng TestBed + HttpTestingController.

Ba test ngắn thường rõ nguồn lỗi hơn một test vừa chạy marble scheduler, `fakeAsync` và DOM.

## 16. Case study: bộ lọc thiết bị và HTTP request từ một snapshot ổn định

Một trang tìm thiết bị có hai field `text`, `cityId` và một bộ lọc cục bộ `onlyAvailable`. Chúng ta muốn:

1. `text` và `cityId` là **state đồng bộ** của UI.
2. `criteria = computed(...)` tạo một **snapshot** gồm hai field.
3. `toObservable(criteria)` chuyển snapshot ổn định sang RxJS.
4. `distinctUntilChanged(sameSearchCriteria)` bỏ những query không đổi về nghĩa.
5. `switchMap` hủy GET cũ **khi nhận query mới từ Observable**.
6. Khi response về, `toSignal(remote$)` giữ trạng thái I/O hiện hành.
7. `computed(vm)` lọc available cục bộ **không gọi API lần nữa**.

```mermaid
flowchart TD
  T["text Signal"] --> C["computed criteria"]
  L["cityId Signal"] --> C
  C --> O["toObservable sau stabilization"]
  O --> D["distinctUntilChanged"]
  D --> S["switchMap"]
  S --> H["HttpClient GET"]
  H --> R["RemoteState Observable"]
  R --> TS["toSignal remote"]
  TS --> VM["computed view model"]
  A["onlyAvailable Signal"] --> VM
  VM --> UI["OnPush template"]
```

### Dataset minh họa

| ID | Tên | Thành phố | Available | Giá VND/ngày |
|---|---|---|---|---:|
| `E-14` | Xe đạp địa hình | `HCM` | Có | 60.000 |
| `E-27` | Máy ảnh | `HN` | Có | 120.000 |
| `E-31` | Ống kính | `HCM` | Không | 45.000 |
| `E-42` | Máy khoan | `HCM` | Có | 85.000 |

Hợp đồng ví dụ: backend lọc theo `text/cityId` đã nhận, còn `onlyAvailable` được áp dụng ở client sau HTTP. Vì các response được giả lập trong test, **test tự quyết định server trả những item nào**; không suy từ `flush()` rằng server thật đã lọc hay cấp quyền đúng.

## 17. Định nghĩa kiểu và parser dùng trong bài tích hợp

```ts
// equipment-search.models.ts
export interface Equipment {
  readonly id: string;
  readonly title: string;
  readonly cityId: string;
  readonly available: boolean;
  readonly pricePerDayVnd: number;
}

export interface SearchCriteria {
  readonly text: string;
  readonly cityId: string | null;
}

export type SearchErrorCode = 'NETWORK_OR_SERVER' | 'INVALID_RESPONSE';

export type RemoteState =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly criteria: SearchCriteria }
  | {
      readonly kind: 'success';
      readonly criteria: SearchCriteria;
      readonly items: readonly Equipment[];
    }
  | {
      readonly kind: 'error';
      readonly criteria: SearchCriteria;
      readonly code: SearchErrorCode;
    };

export interface EquipmentSearchVm {
  readonly phase: RemoteState['kind'];
  readonly rows: readonly Equipment[];
  readonly count: number;
  readonly applied: SearchCriteria | null;
  readonly errorCode: SearchErrorCode | null;
}

export function sameSearchCriteria(
  a: SearchCriteria,
  b: SearchCriteria,
): boolean {
  return a.text === b.text && a.cityId === b.cityId;
}

export function sortedVisible(
  items: readonly Equipment[],
  onlyAvailable: boolean,
): readonly Equipment[] {
  return items
    .filter(item => !onlyAvailable || item.available)
    .sort((a, b) =>
      a.pricePerDayVnd - b.pricePerDayVnd
      || a.id.localeCompare(b.id)
    );
}
```

`sortedVisible` không mutate `items` vì `filter` luôn trả một mảng mới trước `sort`. Việc sort theo giá và ID là quy tắc minh họa; dự án thật có thể cần locale/numeric/secondary sort khác nhưng vẫn phải giữ phép tính thuần.

Service nhận criteria và trả một Observable HTTP, có runtime validation:

```ts
// equipment-search-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable, map } from 'rxjs';

export class EquipmentContractError extends Error {
  constructor() {
    super('HTTP response không đúng định dạng thiết bị');
    this.name = 'EquipmentContractError';
  }
}

function parseEquipmentList(value: unknown): readonly Equipment[] {
  if (!Array.isArray(value)) throw new EquipmentContractError();

  return value.map((raw: unknown): Equipment => {
    if (typeof raw !== 'object' || raw === null) {
      throw new EquipmentContractError();
    }
    const item = raw as Record<string, unknown>;
    const id = item['id'];
    const title = item['title'];
    const cityId = item['cityId'];
    const available = item['available'];
    const price = item['pricePerDayVnd'];

    if (typeof id !== 'string' || id.trim().length === 0
      || typeof title !== 'string'
      || typeof cityId !== 'string'
      || typeof available !== 'boolean'
      || typeof price !== 'number'
      || !Number.isFinite(price)
      || !Number.isInteger(price)
      || price < 0) {
      throw new EquipmentContractError();
    }

    return {
      id, title, cityId, available,
      pricePerDayVnd: price,
    };
  });
}

@Injectable({ providedIn: 'root' })
export class EquipmentSearchApiService {
  private readonly http = inject(HttpClient);

  search(criteria: SearchCriteria): Observable<readonly Equipment[]> {
    let params = new HttpParams().set('q', criteria.text);
    if (criteria.cityId !== null) {
      params = params.set('city', criteria.cityId);
    }

    return this.http.get<unknown>('/api/equipment/search', {
      params,
    }).pipe(map(parseEquipmentList));
  }
}
```

`HttpParams` là bất biến; `params.set(...)` trả đối tượng params mới nên phải gán lại. `HttpClient.get<unknown>` kết hợp parser tránh nhầm generic TypeScript với xác thực JSON runtime. Server vẫn phải xác thực người dùng, tenant và quyền truy cập; parser phía client chỉ kiểm tra cấu trúc dữ liệu.

## 18. Facade dùng `toObservable` tại ranh giới state → I/O

```ts
// equipment-search.facade.ts
import { Injectable, computed, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  Observable,
  catchError,
  concat,
  distinctUntilChanged,
  map,
  of,
  switchMap,
} from 'rxjs';

@Injectable()
export class EquipmentSearchFacade {
  private readonly api = inject(EquipmentSearchApiService);
  private readonly _text = signal('');
  private readonly _cityId = signal<string | null>(null);
  private readonly _onlyAvailable = signal(false);

  readonly text = this._text.asReadonly();
  readonly cityId = this._cityId.asReadonly();
  readonly onlyAvailable = this._onlyAvailable.asReadonly();

  readonly criteria = computed<SearchCriteria>(() => ({
    text: this._text().trim().toLocaleLowerCase('vi'),
    cityId: this._cityId(),
  }));

  private readonly remote$ = toObservable(this.criteria).pipe(
    distinctUntilChanged(sameSearchCriteria),
    switchMap(criteria => {
      if (criteria.text.length === 0) {
        // Query rỗng là một state hợp lệ: hủy GET cũ, về idle.
        return of<RemoteState>({ kind: 'idle' });
      }

      return concat(
        of<RemoteState>({ kind: 'loading', criteria }),
        this.api.search(criteria).pipe(
          map((items): RemoteState => ({
            kind: 'success',
            criteria,
            items,
          })),
          catchError((error: unknown) => of<RemoteState>({
            kind: 'error',
            criteria,
            code: error instanceof EquipmentContractError
              ? 'INVALID_RESPONSE'
              : 'NETWORK_OR_SERVER',
          })),
        ),
      );
    }),
  );

  // Một subscription có chủ sở hữu, theo vòng đời injection context.
  readonly remote = toSignal(this.remote$, {
    initialValue: { kind: 'idle' } as RemoteState,
  });

  readonly vm = computed<EquipmentSearchVm>(() => {
    const remote = this.remote();

    if (remote.kind !== 'success') {
      return {
        phase: remote.kind,
        rows: [],
        count: 0,
        applied: remote.kind === 'idle' ? null : remote.criteria,
        errorCode: remote.kind === 'error' ? remote.code : null,
      };
    }

    const rows = sortedVisible(
      remote.items,
      this._onlyAvailable()
    );

    return {
      phase: 'success',
      rows,
      count: rows.length,
      applied: remote.criteria,
      errorCode: null,
    };
  });

  setText(text: string): void {
    this._text.set(text);
  }

  setCity(cityId: string | null): void {
    this._cityId.set(cityId);
  }

  setOnlyAvailable(value: boolean): void {
    this._onlyAvailable.set(value);
  }
}
```

**Những điểm đáng kiểm thử riêng:**

1. `setText('xe')`, `setCity('HCM')`, `setText('máy')` trước khi Angular ổn định chỉ nên tạo **một search request** cuối cùng với `q=máy&city=HCM`.
2. Một query normalized bằng query đã phát thì `distinctUntilChanged` không tạo GET mới.
3. Khi `onlyAvailable` đổi, `vm` tính lại từ dữ liệu có sẵn và **không tạo GET**.
4. Khi query mới thực sự phát từ `toObservable`, `switchMap` unsubscribe HTTP cũ.
5. Khi query rỗng, nhánh `of({kind:'idle'})` **vẫn đi qua `switchMap`**, nhờ đó cancel GET trước; đặt `filter(criteria.text.length>0)` bên ngoài `switchMap` có thể để GET cũ tiếp tục chạy.
6. HTTP lỗi được `catchError` trong **inner** thành state error, cho phép lần query sau tiếp tục hoạt động.

**Không kết luận quá mức:** `switchMap` ở đây chỉ hủy request cũ **khi effect của `toObservable` đã phát query mới**. Nếu sản phẩm yêu cầu **hủy GET ngay tại thời điểm người dùng chỉnh input**, ngay trước Angular stabilization, cần notifier riêng hoặc một đường invalidation chủ động (mục 23).

## 19. Component OnPush đọc VM Signal và hiển thị pha tải

```ts
// equipment-search-preview.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';

@Component({
  selector: 'app-equipment-search-preview',
  standalone: true,
  providers: [EquipmentSearchFacade],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="query">Tìm thiết bị</label>
    <input #query id="query" type="search"
           [value]="facade.text()"
           (input)="facade.setText(query.value)" />

    <label for="city">Thành phố</label>
    <select #city id="city"
            [value]="facade.cityId() ?? ''"
            (change)="facade.setCity(city.value || null)">
      <option value="">Tất cả</option>
      <option value="HCM">TP. Hồ Chí Minh</option>
      <option value="HN">Hà Nội</option>
    </select>

    <label>
      <input #available type="checkbox"
             [checked]="facade.onlyAvailable()"
             (change)="facade.setOnlyAvailable(available.checked)" />
      Chỉ thiết bị sẵn sàng
    </label>

    @if (facade.vm(); as vm) {
      @switch (vm.phase) {
        @case ('idle') {
          <p>Chưa có từ khóa tìm kiếm.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải thiết bị...</p>
        }
        @case ('error') {
          <p role="alert">Không tải được ({{ vm.errorCode }}).</p>
        }
        @case ('success') {
          <p>{{ vm.count }} thiết bị phù hợp.</p>
          @if (vm.count === 0) {
            <p>Không có thiết bị phù hợp.</p>
          } @else {
            @for (item of vm.rows; track item.id) {
              <article>{{ item.title }}</article>
            }
          }
        }
      }
    }
  `,
})
export class EquipmentSearchPreviewComponent {
  readonly facade = inject(EquipmentSearchFacade);
}
```

`providers: [EquipmentSearchFacade]` tạo **một owner theo instance component**. Nếu một feature có ba child filters/results/summary cần cùng state, nên provide facade tại **shell chung**, không từng child. Khi component này bị hủy, `toSignal` subscription và `toObservable` effect được cleanup theo context sở hữu tương ứng.

`OnPush` không cản cập nhật khi template đọc Signals. Nhưng **test DOM phải cho Angular đồng bộ/render** trước khi assert text; ghi Signal xong không chứng minh HTML đã đổi ngay trong cùng call stack.

## 20. Dữ liệu fixture và thiết lập `TestBed` cho các test tích hợp

```ts
// equipment-search.fixtures.ts — dữ liệu chỉ dùng trong tests
export const e14: Equipment = {
  id: 'E-14',
  title: 'Xe đạp địa hình',
  cityId: 'HCM',
  available: true,
  pricePerDayVnd: 60000,
};

export const e27: Equipment = {
  id: 'E-27',
  title: 'Máy ảnh',
  cityId: 'HN',
  available: true,
  pricePerDayVnd: 120000,
};

export const e31: Equipment = {
  id: 'E-31',
  title: 'Ống kính',
  cityId: 'HCM',
  available: false,
  pricePerDayVnd: 45000,
};

export const e42: Equipment = {
  id: 'E-42',
  title: 'Máy khoan',
  cityId: 'HCM',
  available: true,
  pricePerDayVnd: 85000,
};
```

Trong các test sau, API giả được yêu cầu trả dữ liệu cụ thể. **Không cộng số lượng của các response riêng** hoặc suy backend đã lọc đúng query; test operator/bridge tập trung vào **thời điểm phát và kết quả hiển thị**.

```ts
// equipment-search-preview.spec.ts — khung dùng chung
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('Signal → toObservable → HTTP → toSignal', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [EquipmentSearchPreviewComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    }).compileComponents();
  });

  // Đưa từng it(...) ở mục 21–25 vào trong describe này.
});
```

`EquipmentSearchPreviewComponent` provide `EquipmentSearchFacade`, nên test cần lấy facade từ **injector của fixture**:

```ts
const fixture = TestBed.createComponent(EquipmentSearchPreviewComponent);
const facade = fixture.debugElement.injector.get(EquipmentSearchFacade);
const http = TestBed.inject(HttpTestingController);

fixture.detectChanges();
await fixture.whenStable();
```

Đây là **mảnh setup nằm trong một `it(..., async () => {...})`**, không phải code top-level chạy độc lập. `fixture.detectChanges()` khởi tạo view, còn `whenStable()` xác lập lượt đồng bộ trước khi kiểm tra output của `toObservable`.

## 21. Test quan trọng nhất: ba lần ghi chỉ tạo một HTTP GET

Test kiểm tra điều người dùng thật sự quan tâm: nhiều lần sửa Signal **trước lượt ổn định** không gây request cho từng snapshot trung gian.

```ts
it('chỉ GET theo query cuối của một lượt thay đổi Signals',
   async () => {
  const fixture = TestBed.createComponent(EquipmentSearchPreviewComponent);
  const facade = fixture.debugElement.injector.get(EquipmentSearchFacade);
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();
  await fixture.whenStable();
  http.expectNone(req => req.url === '/api/equipment/search');

  facade.setText('xe');
  facade.setCity('HCM');
  facade.setText('máy');

  // Signal và computed đã có giá trị cuối ngay.
  expect(facade.criteria()).toEqual({
    text: 'máy',
    cityId: 'HCM',
  });
  // Chưa đồng bộ Angular nên chưa có lệnh GET cho query này.
  http.expectNone(req => req.url === '/api/equipment/search');

  await fixture.whenStable();
  const requests = http.match(req =>
    req.method === 'GET'
    && req.url === '/api/equipment/search'
  );
  expect(requests.length).toBe(1);
  expect(requests[0].request.params.get('q')).toBe('máy');
  expect(requests[0].request.params.get('city')).toBe('HCM');
  expect(facade.remote().kind).toBe('loading');

  // Response giả chỉ chứa E-42, thuộc HCM và tên có chữ Máy.
  requests[0].flush([e42]);
  expect(facade.vm().phase).toBe('success');
  expect(facade.vm().rows.map(item => item.id)).toEqual(['E-42']);

  fixture.destroy();
  http.verify();
});
```

**Kết luận hợp lệ của test:** `toObservable` đã phát một criteria cuối cùng **trong lịch đồng bộ của lần test này**, pipeline tạo đúng một GET và nhận response mới. Test không chứng minh **mọi thay đổi từ UI ngoài đời luôn được gom**: nếu giữa các event có lượt change detection riêng, chúng có thể phát thành nhiều requests, khi ấy cần `debounceTime` hoặc chính sách khác.

## 22. Test không GET lại khi query chỉ đổi cách viết và khi filter cục bộ đổi

```ts
it('chuẩn hóa text, deduplicate và không gọi API cho onlyAvailable',
   async () => {
  const fixture = TestBed.createComponent(EquipmentSearchPreviewComponent);
  const facade = fixture.debugElement.injector.get(EquipmentSearchFacade);
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();
  await fixture.whenStable();
  facade.setText('  XE  ');
  facade.setCity('HCM');
  await fixture.whenStable();

  const first = http.expectOne(req =>
    req.url === '/api/equipment/search'
    && req.params.get('q') === 'xe'
    && req.params.get('city') === 'HCM'
  );
  // Giả lập API trả ba thiết bị của HCM.
  first.flush([e14, e31, e42]);
  expect(facade.vm().count).toBe(3);

  facade.setText('xe');
  await fixture.whenStable();
  http.expectNone(req => req.url === '/api/equipment/search');
  expect(facade.vm().count).toBe(3);

  facade.setOnlyAvailable(true);
  // Đây là phép computed thuần, không phải query HTTP mới.
  expect(facade.vm().rows.map(item => item.id))
    .toEqual(['E-14', 'E-42']);
  expect(facade.vm().count).toBe(2);
  http.expectNone(req => req.url === '/api/equipment/search');

  fixture.destroy();
  http.verify();
});
```

`text='  XE  '` và `'xe'` cho cùng normalized query. Nếu một implementation không có comparator thích hợp, có thể tạo Observable object mới và phát HTTP thừa. Ở đây, `distinctUntilChanged(sameSearchCriteria)` chặn request trùng.

Khi `onlyAvailable` đổi, `computed(vm)` phụ thuộc vào local Signal nên được invalidated; nó dẫn xuất lại rows từ **response đang giữ**, không đi qua `toObservable(criteria)` và không gọi API. Đây là lý do tách **query server** khỏi **filter chỉ dùng trong UI**.

## 23. Test thời điểm hủy HTTP: sau stabilization, không phải ngay sau `set`

`switchMap` hủy GET trước **khi nó nhận một criteria mới**. Với `toObservable`, tiêu chí ấy có thể chỉ được phát **sau khi Angular đồng bộ effect**.

```ts
it('switchMap hủy request cũ khi snapshot mới thực sự được phát',
   async () => {
  const fixture = TestBed.createComponent(EquipmentSearchPreviewComponent);
  const facade = fixture.debugElement.injector.get(EquipmentSearchFacade);
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();
  await fixture.whenStable();

  facade.setText('xe');
  await fixture.whenStable();
  const first = http.expectOne(req =>
    req.url === '/api/equipment/search'
    && req.params.get('q') === 'xe'
  );
  expect(first.cancelled).toBeFalse();

  facade.setText('máy');
  // Chỉ ghi Signal không đồng nghĩa đã chạy effect/switchMap.
  expect(first.cancelled).toBeFalse();
  await fixture.whenStable();

  expect(first.cancelled).toBeTrue();
  const second = http.expectOne(req =>
    req.url === '/api/equipment/search'
    && req.params.get('q') === 'máy'
  );
  expect(facade.remote().kind).toBe('loading');
  second.flush([e27, e42]);
  expect(facade.vm().phase).toBe('success');
  expect(facade.vm().rows.map(item => item.id))
    .toEqual(['E-42', 'E-27']); // Giá tăng dần.

  fixture.destroy();
  http.verify({ ignoreCancelled: true });
});
```

**Kết quả:** lần ghi `setText('máy')` chưa cancel GET tại đúng dòng đó; sau stabilization, `toObservable` phát criteria mới, `switchMap` unsub GET `xe` và subscribe GET `máy`. Nếu GET cũ hoàn tất trước khi effect được xử lý, nó có thể kịp cập nhật RemoteState cũ; phải thiết kế guard/invalidation nếu UX hoặc bảo mật không cho phép điều này.

### Nếu cần cancel NGAY trong method đổi criteria

Có thể bổ sung một notifier đồng bộ vào facade và dùng `takeUntil` ở inner HTTP:

```ts
// Biến thể kiến trúc: thay methods setText/setCity của facade
// bằng một method tập trung, và bổ sung notifier vào inner request.
import { Subject, takeUntil } from 'rxjs';

private readonly invalidated$ = new Subject<void>();

setCriteria(value: SearchCriteria): void {
  const next: SearchCriteria = {
    text: value.text.trim().toLocaleLowerCase('vi'),
    cityId: value.cityId,
  };

  if (!sameSearchCriteria(this.criteria(), next)) {
    this.invalidated$.next(); // Hủy request thuộc criteria cũ.
  }

  this._text.set(value.text);
  this._cityId.set(value.cityId);
}

// Khi ghép vào this.api.search(criteria) trong switchMap:
this.api.search(criteria).pipe(
  takeUntil(this.invalidated$),
  // map + catchError như phiên bản chính
);
```

Đây là **mảnh minh họa thay thế**, không copy trực tiếp cạnh các methods cũ trong cùng class: cần đặt khai báo notifier và thay đoạn inner HTTP tương ứng. Nếu cancel cả khi query chuẩn hóa không đổi nhưng `distinctUntilChanged` bỏ query mới, có thể vô tình để VM **kẹt loading**; vì vậy chỉ invalidate khi criteria thực sự thay đổi.

**Lưu ý về transition:** Notifier dừng request cũ ngay nhưng `remote` có thể vẫn ở `loading` cho đến khi snapshot mới được effect xử lý. Nếu UX cần bỏ loading ngay, thêm một state `invalidated/pending` có hợp đồng rõ hoặc model request ID/scope. Với dữ liệu gắn quyền, kiểm tra **generation/tenant epoch** trước khi commit là lớp bảo vệ bổ sung; cancellation client không thay thế authorization backend.

## 24. Test query rỗng: `switchMap` phải hủy nguồn cũ

Một cách viết dễ sai:

```ts
// Chống mẫu:
toObservable(criteria).pipe(
  filter(query => query.text.length > 0),
  switchMap(query => api.search(query)),
);
```

Khi query chuyển từ `'xe'` về `''`, `filter` bỏ criteria rỗng **trước khi tới `switchMap`**, vì vậy không có inner mới để thay inner cũ; GET `xe` có thể tiếp tục pending, dù UI đang hiển thị query rỗng.

Facade ở mục 18 đưa criteria rỗng **vào `switchMap`** rồi trả `of({kind:'idle'})`, nên yêu cầu trước bị unsubscribe:

```ts
it('clear query hủy GET và trở về idle', async () => {
  const fixture = TestBed.createComponent(EquipmentSearchPreviewComponent);
  const facade = fixture.debugElement.injector.get(EquipmentSearchFacade);
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();
  await fixture.whenStable();

  facade.setText('xe');
  await fixture.whenStable();
  const pending = http.expectOne(req =>
    req.url === '/api/equipment/search'
    && req.params.get('q') === 'xe'
  );

  facade.setText('');
  await fixture.whenStable();

  expect(pending.cancelled).toBeTrue();
  expect(facade.vm().phase).toBe('idle');
  expect(facade.vm().rows).toEqual([]);
  http.expectNone(req => req.url === '/api/equipment/search');

  fixture.destroy();
  http.verify({ ignoreCancelled: true });
});
```

Khi test cancellation với `HttpTestingController`, `TestRequest.cancelled` xác nhận **unsubscribe client**. Nó không chứng minh request chưa tới backend hoặc backend đã rollback công việc. Đặc biệt với POST/PATCH, không được áp dụng máy móc logic “clear query thì hủy giao dịch ghi”.

## 25. Test HTTP error, sau đó phục hồi bằng query khác

```ts
it('lỗi một request không làm chết toàn bộ đường Observable', async () => {
  const fixture = TestBed.createComponent(EquipmentSearchPreviewComponent);
  const facade = fixture.debugElement.injector.get(EquipmentSearchFacade);
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();
  await fixture.whenStable();

  facade.setText('xe');
  await fixture.whenStable();
  http.expectOne(req =>
    req.url === '/api/equipment/search'
    && req.params.get('q') === 'xe'
  ).flush(
    { message: 'Dịch vụ tạm lỗi' },
    { status: 503, statusText: 'Service Unavailable' },
  );
  expect(facade.vm().phase).toBe('error');
  expect(facade.vm().errorCode).toBe('NETWORK_OR_SERVER');

  facade.setText('máy');
  await fixture.whenStable();
  http.expectOne(req =>
    req.url === '/api/equipment/search'
    && req.params.get('q') === 'máy'
  ).flush([e27, e42]);

  expect(facade.vm().phase).toBe('success');
  expect(facade.vm().rows.map(item => item.id))
    .toEqual(['E-42', 'E-27']);

  fixture.destroy();
  http.verify();
});
```

`catchError` nằm **bên trong observable của GET**, không nằm ngoài stream `toObservable(criteria)`. Nó chuyển lỗi thành `RemoteState` với `kind:'error'` và cho phép criteria mới tiếp tục mở request khác. Nếu để lỗi thoát ra `toSignal(remote$)`, việc đọc Signal có thể ném lỗi tại UI thay vì render error state.

**Một tình huống khác:** cùng query `'xe'` sau lỗi nhưng người dùng nhấn “Thử lại”. `distinctUntilChanged` sẽ chặn criteria trùng, vì vậy muốn hỗ trợ retry **cùng query** phải có một lệnh reload riêng (Subject trigger, request nonce hoặc model command) để phát lại ngay cả khi giá trị query không đổi. Không dùng Signal state như nhật ký của click.

## 26. Kiểm thử `OnPush` DOM: khi nào view thực sự đổi?

Một phép đọc `facade.vm()` trong test là kiểm tra state. Muốn biết người dùng nhìn thấy gì, phải kiểm tra **DOM sau lượt change detection**:

```ts
it('DOM OnPush cập nhật sau khi HTTP và local computed ổn định',
   async () => {
  const fixture = TestBed.createComponent(EquipmentSearchPreviewComponent);
  const facade = fixture.debugElement.injector.get(EquipmentSearchFacade);
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();
  await fixture.whenStable();

  facade.setText('thiết bị');
  facade.setCity('HCM');
  await fixture.whenStable();

  const request = http.expectOne(req =>
    req.url === '/api/equipment/search'
    && req.params.get('q') === 'thiết bị'
    && req.params.get('city') === 'HCM'
  );
  request.flush([e14, e31, e42]);
  await fixture.whenStable();
  fixture.detectChanges();

  const text = () =>
    (fixture.nativeElement as HTMLElement).textContent ?? '';
  expect(text()).toContain('3 thiết bị phù hợp');
  expect(text()).toContain('Xe đạp địa hình');
  expect(text()).toContain('Ống kính');
  expect(text()).toContain('Máy khoan');

  facade.setOnlyAvailable(true);
  await fixture.whenStable();
  fixture.detectChanges();

  expect(text()).toContain('2 thiết bị phù hợp');
  expect(text()).toContain('Xe đạp địa hình');
  expect(text()).toContain('Máy khoan');
  expect(text()).not.toContain('Ống kính');
  http.expectNone(req => req.url === '/api/equipment/search');

  fixture.destroy();
  http.verify();
});
```

Trong ví dụ, `HTTP` được flush **một lần**; bật `onlyAvailable` chỉ tính lại VM từ mảng đã tải. Không kiểm tra `textContent` ngay sau `facade.setOnlyAvailable(true)` và suy rằng Angular không re-render nếu DOM chưa đổi: view `OnPush` được cập nhật theo lịch change detection.

**Giới hạn test:** Giá trị query `'thiết bị'` và danh sách response được giả lập độc lập, để test tập trung vào signal-state flow. Kiểm tra backend thật có lọc theo từ khóa/city đúng là trách nhiệm kiểm thử API server, không suy từ `request.flush(...)`.

## 27. Destroy component khi GET pending: hai chiều teardown

Component-scoped facade tạo `toObservable` và `toSignal` trong cùng context. Khi component bị hủy, subscription do `toSignal` quản lý phải unsubscribe pipeline, làm `HttpClient` cancel yêu cầu GET còn pending:

```ts
it('destroy component dọn subscription GET đang hoạt động', async () => {
  const fixture = TestBed.createComponent(EquipmentSearchPreviewComponent);
  const facade = fixture.debugElement.injector.get(EquipmentSearchFacade);
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();
  await fixture.whenStable();

  facade.setText('xe');
  await fixture.whenStable();
  const pending = http.expectOne(req =>
    req.url === '/api/equipment/search'
    && req.params.get('q') === 'xe'
  );
  expect(pending.cancelled).toBeFalse();

  fixture.destroy();

  expect(pending.cancelled).toBeTrue();
  http.verify({ ignoreCancelled: true });
});
```

Đây là **test tích hợp về subscription**, khác với test unsubscribe consumer của `toObservable` ở mục 14:

- Ở mục 14, một subscription vào `toObservable` dừng, nhưng effect vẫn gắn với injector.
- Ở đây, **component injector bị hủy**, `toSignal` unsubscribe `remote$` và inner `switchMap/HttpClient` không còn subscriber, do đó GET bị hủy.
- Khi facade được provide `in root`, destroy một component con **không nhất thiết hủy facade và GET**; đó là khác biệt kiến trúc cần quyết định trước khi migration/provider refactor.

`TestRequest.cancelled` chỉ xác nhận hủy client-side. Không được coi đó là chứng minh backend chưa xử lý yêu cầu, nhất là với thao tác ghi.

## 28. Test dựa trên virtual time: chỉ thử phần RxJS **sau** bridge

`TestScheduler` rất hữu ích cho `debounceTime`, `distinctUntilChanged`, `switchMap` và tương tác giữa nhiều nguồn. Nhưng hãy cho scheduler **một Observable giả**; kiểm thử Angular `effect/toObservable` ở bộ TestBed riêng.

Ví dụ tạo một pipeline thuần của từ khóa đã phát ra Observable:

```ts
// stable-query.pipeline.ts
import {
  Observable,
  debounceTime,
  distinctUntilChanged,
  map,
} from 'rxjs';

export function autoSearchText$(
  input$: Observable<string>,
  waitMs: number,
): Observable<string> {
  return input$.pipe(
    map(value => value.trim().toLocaleLowerCase('vi')),
    debounceTime(waitMs),
    distinctUntilChanged(),
  );
}
```

Và test với virtual time:

```ts
import { TestScheduler } from 'rxjs/testing';

it('debounce và distinct từ luồng Observable đã phát', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, expectObservable }) => {
    const keys$ = hot('-a-b-----c-------|', {
      a: ' XE ',
      b: 'xe',
      c: 'MÁY',
    });

    expectObservable(autoSearchText$(keys$, 3))
      .toBe('------x-----y----|', {
        x: 'xe',
        y: 'máy',
      });
  });
});
```

Trong `run()` mode, thời gian ảo được điều khiển bởi TestScheduler. Trong timeline này, a ở frame 1 bị b ở frame 3 thay thế; b phát sau ba frame yên lặng (frame 6), c ở frame 9 phát ở frame 12, complete frame 17. Test chứng minh **operator RxJS** hoạt động đúng với emissions đã cho; nó **không chứng minh Signal tạo những emissions đó ngay sau từng `set()`**.

### Hai bộ test không nên “đá” nhau

Nếu cùng test trực tiếp `toObservable(signal)` qua `TestScheduler.run()` rồi mong scheduler phát giá trị ngay khi gọi `signal.set()`, bạn có thể đang đo **lịch Angular effect** bằng công cụ **không sở hữu lịch đó**. Kết quả có thể thiếu emission hoặc phụ thuộc việc bạn đã `fixture.detectChanges()/TestBed.tick()` ở đâu.

Cách phân tách giúp xác định nguyên nhân:

```text
Test A (Angular stabilization):
  signal.set('xe'); set('máy'); flush Angular
  → toObservable phát 'máy'

Test B (RxJS virtual time):
  hot('-a---b-|') → debounce/distinct
  → expectObservable theo frame

Test C (integration):
  Signal criteria → toObservable → switchMap → HttpClient
  → expectOne URL + cancellation + VM/DOM
```

Đây là ba hợp đồng **bổ sung**, không thể thay thế nhau hoàn toàn.

## 29. Reactive Forms và Signals: phân biệt input event với state snapshot

`FormControl.valueChanges` là **Observable nguồn sự kiện thay đổi form**, không tự phát giá trị ban đầu khi một người mới subscribe. Nếu `toSignal(valueChanges)` rồi lại `toObservable(signal)` mà không có lý do, pipeline có thể đổi timing (và coalesce các form events) ngoài dự kiến.

Ví dụ một input có default và ý nghĩa **state hiện hành**:

```ts
import { FormControl } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';

// Trong một component có injection context:
readonly control = new FormControl('xe', { nonNullable: true });
readonly currentText = toSignal(this.control.valueChanges, {
  initialValue: this.control.value,
});
```

`currentText()` có thể dùng để tính view cục bộ. Nếu cần **gửi từng event của form** vào RxJS xử lý autosave/command, dùng trực tiếp `valueChanges` hoặc một event stream phù hợp, không chuyển vòng qua `toSignal → toObservable` và mong mọi event được giữ nguyên.

### Khi muốn tìm kiếm sau 300 ms người dùng ngừng gõ

```ts
// Trong component/facade phù hợp:
readonly queries$ = this.control.valueChanges.pipe(
  map(value => value.trim().toLocaleLowerCase('vi')),
  debounceTime(300),
  distinctUntilChanged(),
);
```

Đây là **mảnh code cần import operators RxJS và khai báo trong class**. Test `queries$` có thể dùng TestScheduler vì input đã là Observable. Nếu muốn filter mặc định là `'xe'` được xử lý ngay lúc mở trang, cân nhắc `startWith(this.control.value)` ở một vị trí có chủ đích; không giả định `valueChanges` đã phát lần đầu.

Một form có validation/touched/dirty phức tạp vẫn nên để Reactive Forms sở hữu các trạng thái đó; không copy toàn bộ vào SignalStore chỉ để làm ví dụ `toObservable`.

## 30. State thay đổi qua NgRx: Signal selector và Observable event stream

Trong ứng dụng có NgRx Store, state nguồn có thể được đọc dưới dạng Signal nếu package/API hỗ trợ `selectSignal`, hoặc dưới dạng Observable qua `store.select(...)`:

```ts
// Hai lựa chọn minh họa; chọn một phù hợp kiến trúc.
// readonly filtersSignal = ngrxStore.selectSignal(selectFilters);
// readonly filters$ = ngrxStore.select(selectFilters);
```

Nếu một selector đã là Observable được dùng để tạo command/Effect, **không cần ép nó thành Signal rồi quay lại Observable** chỉ để dùng `toObservable`. Ngược lại, khi state đã thực sự là Signal vì nhiều computed ở UI, `toObservable` là bridge phù hợp cho một phần RxJS cần input ổn định.

**Lưu ý hành vi:** NgRx action stream biểu diễn **các sự kiện** theo thứ tự; NgRx Signal selector/Angular Signal biểu diễn **giá trị state đã cập nhật**. Hai action được dispatch liên tiếp trước khi hiệu ứng Angular chạy có thể dẫn đến **một snapshot state cuối** khi đọc qua `toObservable(signal)`. Nếu nghiệp vụ yêu cầu xử lý **mỗi action**, dùng Actions/Effects hoặc event stream, không hy vọng Signal ghi lại từng action.

## 31. SSR, quyền truy cập và dữ liệu đúng phiên

Trong môi trường server-side rendering và hydration:

- `toObservable` cần Angular injection context; timing effect có thể phụ thuộc môi trường server/browser.
- Tạo `toSignal(remote$)` thường dẫn đến **subscription ngay khi facade được khởi tạo**; nếu query ban đầu không rỗng, có thể tự kích hoạt HTTP ngay trong SSR.
- Khi hydrate client, phải xem xét có tạo request trùng hay không và dữ liệu có được truyền/đồng bộ đúng không.
- Cache root-scoped như `shareReplay` không được dùng chung dữ liệu nhạy cảm giữa user/tenant nếu không có phân vùng/reset tương ứng.
- `scopeEpoch`, token request hoặc cancellation ở client không thay thế **backend authorization**.

### Điểm race mà test stabilization không thay thế được

Giả sử GET tenant A đang chạy. Người dùng chuyển sang tenant B và một Signal `tenantId` được đổi. Nếu pipeline chỉ hủy GET A **sau khi `toObservable(tenantId)` phát**, response A có thể đến trong khoảng trước stabilization. Với các luồng mang dữ liệu theo quyền, cần **hủy ngay khi auth adapter xác nhận đổi phiên**, xóa dữ liệu A trong state và kiểm tra **request ID/scope epoch trước commit**.

Một test đạt về coalescing `set()` không chứng minh dữ liệu tenant cũ không xuất hiện. Phải có **test lifecycle/security boundary riêng** cho sự kiện đổi phiên khi GET pending, đặc biệt với Promise hoặc SDK không có cancellation thực sự.

## 32. Những sai lầm thường gặp khi test `toObservable`

| Triệu chứng | Suy luận hoặc cách làm sai | Hướng sửa |
|---|---|---|
| Test mong `[0,1,2,3]` sau ba lần set đồng bộ | Coi Signal như event stream | Mong `[0,3]` sau một lượt ổn định nếu effect chưa xen giữa |
| Test khẳng định subscribe luôn phát ngay | Quên effect có thể chưa chạy lần đầu | Đợi ổn định trước assertion giá trị ban đầu |
| Test khẳng định mọi emission đều async | Quên ReplaySubject có thể replay đồng bộ | Test subscriber đến muộn riêng |
| `count()` đã bằng 3 nhưng `seen` chưa có 3 | Nhầm đọc Signal đồng bộ với Observable notification | Flush Angular effects rồi mới assert `seen` |
| Thử `setTimeout(0)` để flush effect | Phụ thuộc timing framework/môi trường | Dùng `fixture.whenStable()`/`TestBed.tick()` phù hợp |
| Chỉ `TestScheduler.run()` mà không đồng bộ Angular | Marble clock không sở hữu lịch Angular effect | Tách test bridge và test operators |
| Viết `fakeAsync/tick` và `async/await` lẫn nhau | Trộn cơ chế thời gian và zone | Chọn một test strategy nhất quán |
| Dùng `toObservable` trong getter/template | Tạo effect/Observable mới không cần thiết, sai injection context | Khai báo một lần ở class field/constructor |
| Tạo `toObservable` trong `computed()` | Tạo effect có side effect trong phép dẫn xuất | Dùng computed Signal thuần rồi bridge một lần |
| Viết `toSignal(toObservable(state))` cho state thuần | Chuyển vòng không đem lại lợi ích | Đọc `state()` trực tiếp |
| Hai `toObservable` và `combineLatest` phát snapshot trung gian | Mỗi nguồn có timing/effect riêng | Nếu cần atomic snapshot, tạo `computed` chung rồi bridge |
| Có 2 Signal values nhưng test chỉ assert cuối | Bỏ qua giá trị trung gian sau từng stabilization | Test một lượt và hai lượt ổn định riêng |
| Hai query object như nhau gây GET thừa | Equality so reference | Dùng normalized comparator hoặc equality đúng ở nguồn |
| Comparator chỉ so `text`, quên `cityId` | Bỏ request có nghĩa khác | So đủ field ảnh hưởng dữ liệu |
| Set object tại chỗ rồi không thấy emission | Mutate cùng reference, Signal không được notify | Cập nhật bất biến qua `set/update` trả object mới |
| Cùng `set('xe')` nhưng click Reload không gửi HTTP | State không đổi nên không có event mới | Dùng command/reload trigger riêng |
| Dùng `filter(nonEmpty)` trước `switchMap` | Query rỗng không hủy GET cũ | Cho query rỗng đi qua switchMap và trả idle |
| GET cũ chỉ hủy khi Angular ổn định | Nhầm `switchMap` với hủy ngay lúc set | Thêm invalidation đồng bộ và guard nếu UX yêu cầu |
| Một GET lỗi làm UI Signal ném exception | Lỗi thoát khỏi Observable vào `toSignal` | Catch trong inner request thành error state |
| `onlyAvailable` thay đổi lại mở HTTP | Trộn filter client vào criteria server | Dẫn xuất local bằng computed từ kết quả đã tải |
| Destroy component không hủy request | Facade có root scope hoặc subscribe ngoài owner | Kiểm tra providers, DestroyRef, subscriptions |
| Unsubscribe một observer rồi cho rằng effect đã destroy | Nhầm consumer lifecycle với injector lifecycle | Test teardown từng tầng |
| DOM chưa đổi ngay sau set | `OnPush` chưa được kiểm tra | Chờ ổn định, `detectChanges` rồi assert |
| Tự động GET ngay khi tạo store không mong muốn | `toSignal(remote$)` subscribe eager | Chọn trigger explicit hoặc idle gate |
| Mọi state update bị đồng nhất với event audit | Signals lưu latest state, không phát từng command | Giữ Subject/Actions cho events quan trọng |
| Unsubscribe GET được hiểu là rollback POST | Nhầm cancel client với kết quả server | Kiểm tra idempotency/trạng thái backend riêng |
| Dữ liệu tenant cũ quay lại sau logout | Cancellation đến muộn hoặc cache root không reset | Cancel, invalidate cache, guard scope trước commit |

### Một mẫu lỗi đáng kiểm tra trong code review

```ts
// Chống mẫu: tạo bridge trong method gọi lặp lại.
function onFilterChanged(): void {
  const criteria$ = toObservable(criteria);
  criteria$.subscribe(query => sendRequest(query));
}
```

Không chỉ tạo effect mới không cần thiết, `toObservable` còn có thể được gọi ngoài Angular injection context hợp lệ khi handler chạy. `subscribe()` thủ công không gắn lifecycle rõ. Giải pháp: **tạo một bridge ổn định trong class có DI**, dùng một pipeline RxJS có chủ sở hữu và không subscribe lại mỗi event.

## 33. Ma trận test cho một feature sử dụng `toObservable`

| Nhóm | Kịch bản | Assertion tối thiểu |
|---|---|---|
| Initial | Subscribe trước khi effect có giá trị | Sau ổn định nhận state ban đầu |
| Replay | Subscribe sau khi effect đã phát | Nhận giá trị mới nhất được replay |
| Coalescing | `set(1), set(2), set(3)` cùng lượt | Sau ổn định chỉ nhận `3` |
| Separate passes | Set loading, flush, set success, flush | Nhận cả loading và success |
| Multi-dependency | Text/city đổi trước flush | Chỉ phát criteria cuối nhất quán |
| Equal primitive | `set(5)` khi đang là 5 | Không có next mới |
| New object same content | Hai objects khác reference | Equality/comparator theo contract |
| Extra dependency | Signal không thuộc computed thay đổi | Không trigger criteria |
| Multiple subscribers | New subscriber đến muộn | Replay state cuối; không tạo bridge mới |
| Consumer unsubscribe | Observer tự hủy | Không nhận emission sau đó |
| Component destroy | GET đang pending | Client HTTP bị unsubscribe nếu owner scoped tại component |
| HTTP coalescing | Ba lần sửa trước ổn định | Chỉ GET criteria cuối |
| HTTP correlation | GET A pending → criteria B | A bị cancel sau B emission |
| Immediate invalidation | A pending → set B trước flush | Nếu yêu cầu, cancel ngay trong method |
| Empty criteria | Bỏ text trong khi GET chờ | Hủy GET, VM về idle |
| HTTP error | GET 503 rồi query khác | Error state, sau đó success |
| Client-only filter | Bật onlyAvailable sau success | VM đổi, không có GET |
| UI | Thay Signal và HTTP flush | DOM `OnPush` phản ánh state đúng |
| Auth scope | Tenant A → B giữa GET | Dữ liệu A không được commit trong scope B |
| SSR | Server render + client hydrate | Không duplicate hoặc leak dữ liệu |

Ma trận trên là **bộ tiêu chí chọn test**, không phải yêu cầu viết một test hàng nghìn dòng. Một test bridge đơn vị không cần biết backend, và một test HTTP không nên tự khẳng định lịch Angular effect nếu chưa sync fixture.

### Thiết kế test sao cho dễ biết lỗi ở đâu

- Nếu **giá trị `criteria()` sai**, xem lại `signal/computed` và logic normalize.
- Nếu `criteria()` đúng nhưng **Observable không phát đúng**, kiểm tra injection context, stabilization và equality.
- Nếu Observable đúng nhưng **HTTP request sai hoặc nhiều lần**, xem `distinctUntilChanged`, `switchMap` và nơi subscription được tạo.
- Nếu HTTP đúng nhưng **VM sai**, kiểm tra parser, `toSignal(remote$)` và computed local filter.
- Nếu VM đúng nhưng **DOM sai**, kiểm tra `OnPush`, template binding và change detection.
- Nếu mọi test đều xanh nhưng **đổi phiên lỗi**, cần test auth epoch/cancellation/cache ở đúng layer.

## 34. Bài tập thực hành: chứng minh thời điểm ổn định của state

Một trang Angular dùng Signals lưu filter `text`, `cityId`; một `computed` tạo criteria, sau đó `toObservable(criteria)` cấp input cho `switchMap` gọi API GET. Dữ liệu giả của bài:

| ID | Tên | Thành phố | Available | Giá (VND/ngày) |
|---|---|---|---|---:|
| `E-14` | Xe đạp địa hình | HCM | Có | 60.000 |
| `E-27` | Máy ảnh | HN | Có | 120.000 |
| `E-31` | Ống kính | HCM | Không | 45.000 |
| `E-42` | Máy khoan | HCM | Có | 85.000 |

Giả sử app có `TestBed` và `HttpTestingController` cấu hình như mục 20. Mỗi tình huống là một lượt kiểm thử độc lập; không cộng các snapshot hoặc giá thiết bị thành một yêu cầu thuê.

### Phần A — Signal và Observable timing

1. Tạo `signal(0)` và `toObservable(count)` trong injection context. Vì sao `count()` đọc đồng bộ còn subscriber Observable có thể chưa nhận giá trị mới ngay sau `set`?
2. Sau khi initial value 0 đã ổn định, gọi `set(1), set(2), set(3)` liên tiếp, **không có flush xen giữa**. Mong danh sách emission sau flush là gì?
3. Nếu làm `set(1) → whenStable → set(2) → whenStable → set(3) → whenStable`, danh sách emission khác câu 2 ra sao?
4. Một subscriber đăng ký **sau** khi giá trị 3 đã được effect ghi vào ReplaySubject. Nó có thể nhận 3 ngay trong lệnh subscribe không?
5. Nếu subscriber đăng ký ngay khi `toObservable` vừa được tạo và effect chưa chạy, tại sao không nên test `expect(seen).toEqual([initial])` ngay sau lệnh subscribe?
6. Viết test `TestBed.runInInjectionContext` + `fixture.whenStable()` cho câu 2, có cleanup subscription.
7. Nếu chỉ dùng `TestScheduler.run()`, vì sao không thể mặc định điều khiển lịch effect của Angular?

### Phần B — Multi-Signal, equality, event semantics

8. `text='xe'` và `cityId=null` ban đầu. Trong một lượt, gọi `setText('  XE  ')`, `setCity('HCM')`, `setText('máy')`. Nếu `criteria` normalize text, Observable phải phát snapshot nào sau ổn định?
9. So sánh tạo `computed({text,cityId}) → toObservable` với `combineLatest([toObservable(text),toObservable(cityId)])`. Khi nào cách thứ hai có thể có snapshot trung gian?
10. `signal(5)` bị `set(5)` rồi `update(x=>x)`. Có emission mới không? Vì sao?
11. Signal giữ object `{text:'xe',cityId:'HCM'}`, rồi được set bằng **object mới cùng field**. Tại sao equality mặc định có thể coi là thay đổi?
12. Viết `sameSearchCriteria` để bỏ các query tương đương về text/cityId. Nếu API còn dùng sort/page/tenant, comparator cần được sửa thế nào?
13. Nếu click “Tải lại” hai lần cùng query, `distinctUntilChanged` trên Signal criteria có phát hai command không? Nên dùng luồng nào cho click?

### Phần C — HTTP và cancellation

14. Trong một lượt đồng bộ, gọi `setText('xe')`, `setCity('HCM')`, `setText('máy')`. Dùng `HttpTestingController` xác minh có mấy GET và `q/city` cuối là gì.
15. GET `q=xe` còn pending; gọi `setText('máy')` rồi **chưa flush Angular**. `switchMap` đã chắc chắn unsubscribe GET cũ chưa?
16. Sau khi Angular ổn định và criteria `'máy'` được phát, làm sao test GET `xe` đã bị cancel?
17. Khi xóa query về rỗng, vì sao không nên đặt `filter(nonEmpty)` **trước** `switchMap` nếu phải hủy GET đang chờ?
18. Nếu sản phẩm cần cancel GET ngay khi input đổi (trước stabilization), đề xuất notifier đồng bộ và tránh trường hợp `distinctUntilChanged` khiến loading kẹt.
19. Giả lập HTTP 503, rồi user nhập query khác. Error state và success state của VM lần lượt là gì? Vì sao `catchError` cần ở inner?
20. Bật `onlyAvailable` sau khi nhận `[E-14,E-31,E-42]`. Những ID nào còn trong rows, count bằng bao nhiêu và số GET có thay đổi không?

### Phần D — Angular view và lifecycle

21. Viết test `OnPush` cho `EquipmentSearchPreviewComponent`: flush ba thiết bị HCM, đợi ổn định, kiểm tra DOM có E-31; bật onlyAvailable, kiểm tra E-31 biến mất.
22. Destroy component khi GET pending. `TestRequest.cancelled` phải thế nào nếu facade scoped tại component?
23. Nếu facade chuyển sang `providedIn:'root'`, vì sao không thể mặc định expect destroy child component sẽ cancel GET?
24. Unsubscribe consumer của `toObservable` nhưng injection context vẫn sống. Điều gì được bảo đảm, điều gì **không** được bảo đảm?
25. Với FormControl, `valueChanges` có tự phát initial value khi subscribe không? Khi nào dùng `startWith(control.value)` và khi nào cần giữ form event stream trực tiếp?
26. Trong SSR, một `toSignal(remote$)` subscribe ngay khi service tạo và mở GET. Cần kiểm tra những điều gì khi hydrate client?
27. Tenant đổi từ A sang B giữa GET. Vì sao stabilization/cancellation không thay thế request ID/epoch guard và backend authorization?

### Phần E — Phân biệt test của bridge với test của RxJS

28. Với các input đã phát `'-a-b-----c-------|'`, viết test `debounceTime(3)`. Những frame nào có giá trị và giá trị nào bị bỏ?
29. Giải thích vì sao test `autoSearchText$` bằng marble có thể xanh nhưng integration test với `toObservable(criteria)` vẫn phát số GET sai.
30. Thiết kế bộ test ngắn gồm một test Signal/computed, một test bridge stabilization, một test HTTP cancellation và một test DOM, không gộp hết vào một hàm.

## 35. Đáp án tự đối chiếu

**Timing (1–7):** `signal()` đọc ngay state mới; `toObservable` nhận notification từ Angular effect, nên không phải event stream phát sync mỗi lần `set()`. Sau initial 0, ba lần `set(1),set(2),set(3)` trước cùng stabilization thường cho **`[0,3]`**. Nếu flush giữa từng set thì thấy **`[0,1,2,3]`**. Subscriber đến muộn có thể nhận snapshot **3 đồng bộ** do ReplaySubject đã có dữ liệu. Subscriber đầu tiên trước effect không được mặc định có initial emission ngay. Test bridge dùng **TestBed/whenStable**, không phải chỉ TestScheduler.

**State và criteria (8–13):** Sau `setText('xe')`, `setCity('HCM')`, `setText('máy')` trong một lượt, criteria cuối là **`{text:'máy',cityId:'HCM'}`**. `computed` chung tạo snapshot nhất quán trước bridge; hai `toObservable` riêng ghép bằng `combineLatest` có thể phát các tổ hợp trung gian tùy thứ tự emission. `set(5)` khi đang là 5 không tạo invalidation mới theo `Object.is`; object mới cùng field thì khác reference nên có thể phát. Comparator phải xét **mọi field ảnh hưởng API**. Reload cùng query là **event riêng**: cần trigger Subject/command thay vì trông chờ `distinctUntilChanged` phát lại state không đổi.

**HTTP (14–20):** Khi ba thay đổi được gom trước Angular stabilization, gửi đúng **một GET `q=máy&city=HCM`**. GET `xe` chưa chắc bị hủy ngay sau `setText('máy')`; sau criteria mới phát, `switchMap` hủy HTTP trước, và `TestRequest.cancelled` là `true`. Query rỗng phải tới `switchMap` để chuyển sang `idle` và hủy request trước. Nếu cần cancel tức thì, phát notifier đồng bộ từ method và chỉ invalidate khi **normalized criteria thực sự khác**; không quên reset loading/guard kết quả. HTTP 503 tạo `RemoteState.error` nhưng không kết thúc command stream nếu bắt lỗi inner. Từ `[E-14,E-31,E-42]`, bật onlyAvailable cho **E-14, E-42**, `count=2`, **không có GET mới**.

**UI/lifecycle (21–27):** Test DOM phải đợi Angular ổn định rồi `fixture.detectChanges()`; `OnPush` cập nhật theo Signals khi view được kiểm tra. Destroy component-scoped facade sẽ unsubscribe GET đang pending của pipeline `toSignal`. Nếu facade root-scoped, destroy child không nhất thiết hủy facade. Unsubscribe một consumer chỉ ngăn consumer ấy nhận emissions; effect do `toObservable` tạo có vòng đời **injection context**, không tự bị destroy theo subscriber. `valueChanges` của FormControl không tự phát initial value. SSR cần kiểm tra requests trùng, cache theo user, thời điểm fetch và hydration. Đổi tenant đòi hỏi cancel/reset/guard và xác thực backend riêng.

**Marble/kiến trúc (28–30):** `'-a-b-----c-------|'` với `debounceTime(3)` phát b tại frame **6**, c tại frame **12**, complete frame **17**; a bị b thay thế. Marble test chứng minh toán tử trên emissions đầu vào đã cho, **không tự chứng minh khi nào Angular `effect` phát emissions đó**. Bộ test tốt nên tách **Signal/computed**, **toObservable stabilization**, **RxJS/HTTP cancellation** và **Angular DOM** để lỗi ở một tầng không bị che bởi test quá rộng.

## 36. Ghi nhớ

**`toObservable` biến giá trị Signal đã được Angular effect quan sát thành một Observable có replay**, không biến mỗi lời gọi `signal.set()/update()` thành một event. Nhiều lần ghi trước stabilization có thể chỉ phát **giá trị cuối**; một subscriber đến muộn lại có thể nhận **giá trị đã được replay đồng bộ**. Hai hành vi đó cùng đúng và cần test ở các tình huống khác nhau.

Khi dùng `computed` gom nhiều Signals thành query, hãy kiểm thử **snapshot nhất quán**, comparator và số request thực. `switchMap` chỉ hủy GET cũ **sau khi Observable phát criteria mới**; nếu phải hủy ngay lúc thay đổi input hoặc đổi session, thiết kế invalidation và request/scope guard tường minh. Đừng dùng state Signal như nhật ký mọi click/command hoặc coi stabilization là `debounceTime(300)`.

Cuối cùng, **dùng đúng công cụ cho đúng lịch chạy**: `TestBed/whenStable` hoặc `TestBed.tick` phù hợp để kiểm tra Angular effects; `TestScheduler` cho timing RxJS; `HttpTestingController` cho HTTP request/cancel; `TestBed` cùng `OnPush` cho DOM/lifecycle. Bài kiểm thử đạt chỉ có ý nghĩa khi nó khẳng định đúng **giá trị, thời điểm và chủ sở hữu state**, chứ không chỉ một snapshot tình cờ đúng.
