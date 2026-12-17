# Kiểm thử toSignal với initial value, nguồn đồng bộ và nguồn lỗi

Một màn hình Angular cần hiển thị sản phẩm từ HTTP, lựa chọn kho hiện hành và trạng thái phiên làm việc. Cả ba nguồn đều là Observable, nhưng hành vi lúc bắt đầu rất khác: HTTP GET chưa có body ngay khi component khởi tạo; `BehaviorSubject` phát **đồng bộ** cho subscriber mới; một nguồn bị lỗi có thể khiến **việc đọc Signal ném lỗi** sau khi chuyển đổi bằng `toSignal`.

Nếu test chỉ kiểm “cuối cùng hiển thị đúng sản phẩm” mà không kiểm **giá trị trước emission đầu tiên**, **khi nào producer phát đồng bộ**, và **cách lỗi lan truyền**, nó có thể che bug nghiêm trọng: UI dùng sản phẩm giả, `requireSync` bị áp sai với HTTP, template lỗi khi đọc Signal, hoặc subscription vẫn chạy sau khi owner bị destroy.

**Mục tiêu bài học:** kiểm thử `toSignal` trong `@angular/core/rxjs-interop` với **initial value, nguồn đồng bộ và nguồn lỗi**, rồi gắn kết luận vào Angular DI, component OnPush, RxJS và NgRx. Bài thuộc chương **Kiểm thử Signals** của module `ANGULAR_REACTIVE_PROGRAMMING`: tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS, NgRx; kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy request lỗi thời và kiểm thử chuyển đổi trạng thái.

Sau bài học, bạn sẽ có thể:

- Nêu contract của `toSignal`: subscribe ngay khi được gọi, cung cấp giá trị đọc đồng bộ, xử lý error/completion và teardown theo owner.
- Test khác biệt giữa **không có `initialValue`**, có fallback ban đầu, và `requireSync: true`.
- Chứng minh nguồn như `of`/`BehaviorSubject` đồng bộ, còn `Subject` chưa seed và HTTP thường không có emission đồng bộ.
- Test Observable phát lỗi và chiến lược đổi lỗi thành **state có cấu trúc** bằng `catchError`.
- Test completion, lần phát đầu, nhiều emissions, eager subscription và cleanup khi component destroy.
- Phân biệt Signal unit tests, HTTP integration tests, OnPush tests và nguồn NgRx selectors.
- Tránh gọi `toSignal` lặp lại, chọn initial value giả, nuốt lỗi thành dữ liệu rỗng hoặc dùng `requireSync` sai contract.

## 1. Observable phát theo thời gian, Signal phải đọc được ngay

Observable có các notifications `next(value)`, `error(error)` và `complete()`. Một Signal là **hàm đọc giá trị hiện tại**. Vấn đề đầu tiên khi chuyển đổi: **vừa subscribe nhưng Observable chưa phát lần nào thì Signal trả gì?**

```mermaid
flowchart TD
  A["Gọi toSignal(source$)"] --> B["toSignal subscribe source$ ngay"]
  B --> C{"Source có next đồng bộ?"}
  C -->|Có| D["Signal giữ giá trị vừa phát"]
  C -->|Chưa| E{"Tùy chọn?"}
  E -->|initialValue| F["Signal trả initialValue"]
  E -->|Mặc định| G["Signal trả undefined"]
  E -->|requireSync true| H["Lỗi do thiếu next đồng bộ"]
  B --> I["Source phát next sau đó"]
  I --> J["Signal cập nhật"]
  B --> K["Source phát error"]
  K --> L["Đọc Signal ném lỗi"]
  B --> M["Source complete"]
  M --> N["Signal giữ giá trị cuối"]
```

**Điểm then chốt:** `initialValue` là **giá trị đọc tạm thời**, không phải một `next` do source đã phát; `requireSync` là **cam kết runtime** rằng source emit đồng bộ tại subscription. Nó không khiến HTTP nhanh hơn hay chạy sync.

| Thuộc tính | Observable | Signal từ `toSignal` |
|---|---|---|
| Giá trị lúc bắt đầu | Chưa có `next` thì chưa có notification | `undefined` hoặc `initialValue` |
| Phát nhiều lần | Từng notification cho subscribers | Giữ giá trị mới nhất |
| Source phát lỗi | Stream error rồi kết thúc | Giá trị Signal **ném lỗi khi đọc** |
| Source complete | Stream kết thúc bình thường | Giữ giá trị cuối; không tự có cờ complete |
| Subscription | Caller thường subscribe | `toSignal` **subscribe ngay** |
| Cleanup | Subscription/teardown | DestroyRef của injector hoặc `manualCleanup` |
| Thời gian | Theo producer/scheduler | Getter đồng bộ, upstream có thể async |

### 1.1. Hai producer thông dụng

Một sản phẩm HTTP:

```ts
const product$ = http.get<Product>('/api/products/P01');

const product = toSignal(product$);
// product() ban đầu có thể là undefined.
```

Một lựa chọn kho được giữ trong `BehaviorSubject`:

```ts
const selectedWarehouse$ = new BehaviorSubject('HCM');

const warehouse = toSignal(selectedWarehouse$, {
  requireSync: true
});
// warehouse() đã là 'HCM' ngay khi toSignal trả về.
```

**Giả định:** snippets nằm trong Angular injection context (field initializer của component/service) hoặc được truyền một `Injector`. Unit tests bên dưới sẽ tạo context bằng `TestBed.runInInjectionContext`.

### 1.2. Khi nào cần dùng state union?

Nếu phải phân biệt `idle/loading/ready/not-found/error`, chỉ đọc `Product | null` hoặc `Product | undefined` là chưa đủ. Chuyển Observable thành **read model** trước `toSignal` và test transitions theo từng nhánh.

## 2. API `toSignal`: import, types và options

```ts
import { toSignal } from '@angular/core/rxjs-interop';
import { Injector, Signal } from '@angular/core';
import { Observable } from 'rxjs';
```

| Tùy chọn | Ý nghĩa | Điều nên kiểm |
|---|---|---|
| Không truyền options | Chưa `next` thì đọc `undefined` | Giá trị trước emission |
| `initialValue: value` | Fallback trước emission | Giá trị đầu và lần thay thế |
| `initialValue: null` | Kiểu kết quả có thể là `Signal<T \| null>` | Xử lý nhánh null |
| `requireSync: true` | Bắt buộc có `next` đồng bộ | Nguồn đồng bộ pass, nguồn không emit fail |
| `equal: (a,b) => ...` | Xác định hai emissions được coi là tương đương | Tránh UI không update khi data thực sự đổi |
| `injector: injector` | Chỉ định injection context/owner | Scope cleanup đúng injector |
| `manualCleanup: true` | Không đăng ký teardown theo DestroyRef | Subscription sống tới khi upstream complete/error hoặc được dọn riêng |

Trong một số phiên bản Angular còn có những tùy chọn chuyên biệt khác; hãy đối chiếu version trước khi sử dụng. Bài tập trung những hành vi có thể kiểm trực tiếp và có ý nghĩa bền vững trong thiết kế.

### 2.1. Ba trường hợp typing

Giả sử `source$: Observable<number>`:

```ts
const maybe = toSignal(source$);
// Signal<number | undefined>

const withInitial = toSignal(source$, {
  initialValue: 0
});
// Signal<number> khi initialValue phù hợp với T

const synchronous = toSignal(source$, {
  requireSync: true
});
// Signal<number>, nhưng source PHẢI emit đồng bộ!
```

Kiểu không có `undefined` không phải đặc quyền được “ép” bằng cast. `requireSync` là **assertion runtime** về source. Nếu dùng nó cho HTTP async, test phải phát hiện lỗi ở lúc tạo Signal.

### 2.2. Không trộn `requireSync` với `initialValue` để “chắc ăn”

`initialValue` chấp nhận trường hợp source **chưa phát**. `requireSync` đòi source **đã phát ngay khi subscribe**. Hai contract khác nhau; overload yêu cầu sync không cần `initialValue`. Chọn cách đúng với producer và kiểm thử producer ấy.

## 3. TestBed injection context là một phần của bài toán

Theo mặc định, `toSignal` cần Angular injection context để đăng ký cleanup với `DestroyRef`. Trong unit test, gọi `toSignal` trực tiếp ở thân `it` có thể gặp lỗi injection context trước khi test được behavior mong muốn.

### 3.1. Dùng `TestBed.runInInjectionContext`

```ts
// to-signal.spec.ts
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';

describe('toSignal basics', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({});
  });

  it('tạo Signal từ Subject trong TestBed context', () => {
    const source = new Subject<number>();

    const value = TestBed.runInInjectionContext(() =>
      toSignal(source, { initialValue: 0 })
    );

    expect(value()).toBe(0);

    source.next(7);
    expect(value()).toBe(7);

    source.complete();
  });
});
```

`TestBed.runInInjectionContext` chạy callback trong **EnvironmentInjector của TestBed**. Context chỉ tồn tại trong **đoạn gọi đồng bộ**; không `await` rồi gọi `inject()` với giả định context còn đó.

### 3.2. Vì sao không cần change detection trong unit test này?

Ta đọc `value()` trực tiếp chứ không render template. Khi `Subject.next(7)` đồng bộ, Signal cập nhật để `value()` đọc ngay. Nếu đang assert text/DOM của component OnPush, cần `fixture.detectChanges()` hoặc quy trình render tương đương.

### 3.3. Owner của test quyết định teardown

`toSignal` tạo trong `runInInjectionContext` trên TestBed có cleanup theo **TestBed injector**, không theo component fixture nào khác. Muốn assert `fixture.destroy()` hủy subscription, phải tạo `toSignal` **bên trong chính component được test**.

## 4. Không truyền `initialValue`: `undefined` là trạng thái hợp lệ

```ts
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';

it('trước first next là undefined, sau đó là giá trị mới', () => {
  TestBed.configureTestingModule({});
  const source = new Subject<string>();

  const value = TestBed.runInInjectionContext(() =>
    toSignal(source)
  );

  expect(value()).toBeUndefined();

  source.next('ready');
  expect(value()).toBe('ready');

  source.complete();
  expect(value()).toBe('ready');
});
```

`undefined` lúc đầu **không chứng minh** đã lỗi, đã complete, không tồn tại sản phẩm hoặc chưa subscribe. Nó chỉ có nghĩa chưa có emission theo contract này.

### 4.1. Nếu `undefined` cũng là một giá trị nghiệp vụ?

Nếu `Observable<T | undefined>` có thể phát `undefined` thật, chỉ đọc `value() === undefined` không cho biết đã nhận emission chưa. Cần state union:

```ts
import { map, Observable } from 'rxjs';

type Arrival<T> =
  | { kind: 'waiting' }
  | { kind: 'arrived'; value: T };

const arrivals$: Observable<Arrival<string | undefined>> = source$.pipe(
  map(value => ({
    kind: 'arrived' as const, value
  }))
);

const arrival = toSignal(arrivals$, {
  initialValue: { kind: 'waiting' as const }
});
```

Đây là đoạn minh họa trong **injection context** khi `source$` đã được khai báo. Test nên kiểm riêng hai trường hợp `waiting` và `arrived(value=undefined)` nếu nghiệp vụ cần phân biệt.

### 4.2. Đừng cho `undefined` trở thành một thông báo lỗi giả

UI có thể hiển thị “đang chờ” khi `undefined`, nhưng không nên mặc định biến nó thành “không tìm thấy” hay “lỗi mạng”. Dùng status stream nếu cần thông tin lỗi/404.

## 5. `initialValue`: giá trị khởi tạo và lần phát đầu

```ts
import { Subject } from 'rxjs';
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';

it('initialValue được thay thế bởi emissions', () => {
  TestBed.configureTestingModule({});
  const updates = new Subject<number>();

  const count = TestBed.runInInjectionContext(() =>
    toSignal(updates, { initialValue: 0 })
  );

  expect(count()).toBe(0);
  updates.next(4);
  expect(count()).toBe(4);
  updates.next(0);
  expect(count()).toBe(0);

  updates.complete();
  expect(count()).toBe(0);
});
```

Nếu một emission thật có giá trị `0`, việc đọc `0` không chứng minh stream chưa phát. Nếu phải biết dữ liệu đã tải từ server hay chưa, số đếm đơn thuần không đủ.

### 5.1. Fallback phải có ý nghĩa đúng

| Source | Fallback có thể phù hợp | Rủi ro |
|---|---|---|
| Bộ đếm UI cục bộ | `0` | Nhầm với tổng thật từ server |
| Chi tiết sản phẩm HTTP | `null` / `{kind:'loading'}` | `{} as Product` tạo entity giả |
| Kho hiện hành | `requireSync` trên seeded BehaviorSubject | Default kho giả có thể gửi nhầm request |
| Quyền người dùng | `{kind:'unknown'}` | Cho phép thao tác trước khi quyền xác nhận |
| Lỗi tải dữ liệu | `{kind:'error'}` khi thực sự có lỗi | Nuốt lỗi thành danh sách rỗng |

```ts
interface Product {
  id: string;
  name: string;
}

// Trong component/service với product$: Observable<Product>:
const product = toSignal(product$, {
  initialValue: null
});
// product(): Product | null
```

Trong production, `null` chỉ là fallback. Không dùng `({} as Product)` để né nhánh null: TypeScript có thể im lặng nhưng UI vẫn đọc object chưa đầy đủ.

### 5.2. `initialValue` khác `startWith`

```ts
// A: Observable phát một notification 'loading' ngay khi subscribe.
const a = toSignal(source$.pipe(startWith('loading')), {
  requireSync: true
});

// B: Observable chưa phát gì; Signal chỉ có fallback 'loading'.
const b = toSignal(source$, { initialValue: 'loading' });
```

Trong ví dụ này, cần import `startWith` và chọn union types phù hợp cho `source$`. Cả hai có thể đọc `loading` lúc đầu, nhưng ở A **upstream status$** thực sự phát một `next` đồng bộ, còn ở B không có notification thêm từ source.

## 6. Source phát đồng bộ: `of` và `BehaviorSubject`

Source đồng bộ phát `next` **trong lúc `subscribe` đang chạy**, trước khi `subscribe` trả về.

### 6.1. `of(10, 20, 30)` phát và complete đồng bộ

```ts
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { of } from 'rxjs';

it('of: Signal nhận giá trị cuối ngay sau khi tạo', () => {
  TestBed.configureTestingModule({});

  const value = TestBed.runInInjectionContext(() =>
    toSignal(of(10, 20, 30), { requireSync: true })
  );

  expect(value()).toBe(30);
});
```

Không có trạng thái `10`/`20` mà caller có thể đọc sau khi `toSignal` trả về: Signal giữ **latest value** là `30`. Nếu cần mọi sự kiện, vẫn phải test/xử lý ở Observable.

### 6.2. `BehaviorSubject` có current value ngay

```ts
import { BehaviorSubject } from 'rxjs';
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';

it('BehaviorSubject đáp ứng requireSync', () => {
  TestBed.configureTestingModule({});
  const selectedWarehouse$ = new BehaviorSubject('HCM');

  const warehouse = TestBed.runInInjectionContext(() =>
    toSignal(selectedWarehouse$, { requireSync: true })
  );

  expect(warehouse()).toBe('HCM');

  selectedWarehouse$.next('HN');
  expect(warehouse()).toBe('HN');

  selectedWarehouse$.complete();
  expect(warehouse()).toBe('HN');
});
```

Kiểu trả về của `warehouse` không cần `undefined` vì source phát giá trị ngay khi subscribe. Điều này chỉ đúng nếu upstream thực sự còn giữ current value theo contract.

### 6.3. `ReplaySubject(1)` đã seed và chưa seed

```ts
import { ReplaySubject } from 'rxjs';

const seeded = new ReplaySubject<number>(1);
seeded.next(42);
// Subscriber mới nhận 42 ngay.

const unseeded = new ReplaySubject<number>(1);
// Subscriber mới chưa nhận gì cho tới lần next tiếp theo.
```

Không dùng `requireSync: true` chỉ vì có chữ “Replay” trong tên. `ReplaySubject` chưa được seed **không cam kết emission đồng bộ**.

## 7. `requireSync: true` là phép kiểm contract runtime

`requireSync` bắt buộc có ít nhất một `next` đồng bộ khi subscribe; nếu không, nó ném lỗi **lúc tạo Signal**.

### 7.1. Một test pass và một test fail

```ts
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { BehaviorSubject, EMPTY, of } from 'rxjs';

it('requireSync pass với nguồn có next đồng bộ', () => {
  TestBed.configureTestingModule({});

  const immediate = TestBed.runInInjectionContext(() =>
    toSignal(of('ready'), { requireSync: true })
  );
  expect(immediate()).toBe('ready');

  const state = new BehaviorSubject('guest');
  const current = TestBed.runInInjectionContext(() =>
    toSignal(state, { requireSync: true })
  );
  expect(current()).toBe('guest');
  state.complete();
});

it('requireSync fail nếu source không emit next', () => {
  TestBed.configureTestingModule({});

  expect(() =>
    TestBed.runInInjectionContext(() =>
      toSignal(EMPTY, { requireSync: true })
    )
  ).toThrow();
});
```

`EMPTY` complete đồng bộ nhưng không có `next`. Dùng nó trong test thất bại giúp tránh tạo một timer hoặc subscription vô hạn chỉ để thử yêu cầu sync. Không assert chuỗi thông báo lỗi framework nếu thông báo đó có thể đổi qua version; assert exception hoặc error code contract được tài liệu hóa.

### 7.2. HTTP thông thường không đáp ứng

```ts
const product$ = http.get<Product>('/api/products/P01');

const product = toSignal(product$, {
  requireSync: true // Sai contract với HttpClient GET bình thường.
});
```

Bản thân `HttpClient.get` không đồng bộ trả body ngay khi subscribe. Test có gọi `req.flush(...)` **sau** cũng không làm source có emission sync **trước khi toSignal trả về**.

**Giải pháp:** `initialValue: null`, chấp nhận `undefined`, hoặc map HTTP stream thành status union có `loading` đồng bộ.

### 7.3. `startWith` có thể thỏa requireSync đúng nghĩa

```ts
import { map, startWith } from 'rxjs';

const status$ = http.get<Product>('/api/products/P01').pipe(
  map(product => ({ kind: 'ready' as const, product })),
  startWith({ kind: 'loading' as const })
);

const status = toSignal(status$, { requireSync: true });
// status() là {kind:'loading'}, không phải Product.
```

`startWith` thường phát initial status đồng bộ nếu không đặt scheduler làm delay. Vì thế `requireSync` đúng cho **status stream** nhưng không làm HTTP trả Product đồng bộ. Nếu source cần biểu diễn `idle` trước khi user thao tác, đừng dùng `loading` chỉ để né nhánh `undefined`.

## 8. Test trạng thái ban đầu có cấu trúc bằng `startWith`

Đối với HTTP, thường cần một **discriminated union** thay vì một entity giả:

```ts
interface Product {
  id: string;
  name: string;
}

type ProductStatus =
  | { kind: 'loading' }
  | { kind: 'ready'; product: Product };
```

### 8.1. Test status chuyển từ loading sang ready

```ts
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { Subject, map, startWith } from 'rxjs';

it('startWith phát loading đồng bộ, response đưa thành ready', () => {
  TestBed.configureTestingModule({});
  const results = new Subject<Product>();

  const status$ = results.pipe(
    map(product => ({
      kind: 'ready' as const, product
    })),
    startWith({ kind: 'loading' as const })
  );

  const status = TestBed.runInInjectionContext(() =>
    toSignal(status$, { requireSync: true })
  );

  expect(status()).toEqual({ kind: 'loading' });

  results.next({ id: 'P01', name: 'Bàn phím' });
  expect(status()).toEqual({
    kind: 'ready',
    product: { id: 'P01', name: 'Bàn phím' }
  });

  results.complete();
});
```

`startWith` thuộc **Observable pipeline** nên chính pipeline phát `loading` lúc subscribe. `requireSync` được bảo đảm bởi **status stream**, chứ không bởi HTTP chưa phát body.

### 8.2. Test phân biệt initial fallback với source emission

```ts
import { Subject } from 'rxjs';

it('initialValue không tạo next mới trên upstream Subject', () => {
  TestBed.configureTestingModule({});
  const source = new Subject<string>();
  const receivedByOtherSubscriber: string[] = [];

  source.subscribe(v => receivedByOtherSubscriber.push(v));

  const value = TestBed.runInInjectionContext(() =>
    toSignal(source, { initialValue: 'waiting' })
  );

  expect(value()).toBe('waiting');
  expect(receivedByOtherSubscriber).toEqual([]);

  source.next('ready');
  expect(value()).toBe('ready');
  expect(receivedByOtherSubscriber).toEqual(['ready']);

  source.complete();
});
```

Nếu dùng `source.pipe(startWith('waiting'))` thì subscriber của **pipeline ấy** nhận notification `waiting`. Subscriber trực tiếp `source` không nhận nó. Phải nói rõ **đang test Observable nào**.

### 8.3. Khi state đúng ban đầu là `idle`

```ts
type CommandState =
  | { kind: 'idle' }
  | { kind: 'saving' }
  | { kind: 'saved'; id: string }
  | { kind: 'error'; message: string };
```

Nếu chưa có ai bấm Lưu, không dùng `startWith({kind:'saving'})` chỉ để thỏa `requireSync`. Giá trị khởi tạo phải phản ánh **trạng thái nghiệp vụ thực**.

## 9. `toSignal` subscribe ngay: test eager side effects

`toSignal` **subscribe khi được gọi**, không đợi có ai đọc `value()`. Vì thế nó có thể kích hoạt request/producer trước lần đọc đầu tiên.

```ts
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { defer, of } from 'rxjs';

it('source đã được subscribe dù Signal chưa được đọc', () => {
  TestBed.configureTestingModule({});
  let subscriptions = 0;

  const source$ = defer(() => {
    subscriptions += 1;
    return of('done');
  });

  const value = TestBed.runInInjectionContext(() =>
    toSignal(source$, { requireSync: true })
  );

  expect(subscriptions).toBe(1);
  expect(value()).toBe('done');
});
```

### 9.1. Tạo `toSignal` lặp lại có thể gây nhiều GET

```ts
// SAI về ownership và performance:
get currentProduct() {
  return toSignal(
    this.http.get<Product>('/api/products/P01')
  );
}
```

Mỗi lần getter chạy có thể tạo một Signal + subscription mới, hoặc gây lỗi injection context. Tạo **một lần** trong injection-context field initializer/service constructor:

```ts
readonly product = toSignal(
  this.http.get<Product>('/api/products/P01'),
  { initialValue: null }
);
```

Nếu ID động, tạo một Observable sử dụng `switchMap` theo ID và dùng **một** `toSignal`, không gọi chuyển đổi liên tục trong template.

### 9.2. Nhiều emissions đồng bộ được rút gọn thành current value

```ts
const last = toSignal(of('A', 'B'), {
  requireSync: true
});
// last() đã là 'B' trước khi caller nhận Signal.
```

Test Observable riêng nếu cần assert **mọi event A/B**. Signal giữ current value, không phải event log.

## 10. Source phát lỗi: đọc Signal ném lỗi

Observable có kênh lỗi riêng. `toSignal` không tự biến `error` thành `null` hay một object `{kind:'error'}`. Khi upstream phát lỗi, **lần đọc Signal** có thể ném lỗi đó.

### 10.1. Lỗi tới sau một giá trị hợp lệ

```ts
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';

it('sau source.error, đọc Signal ném lỗi', () => {
  TestBed.configureTestingModule({});
  const source = new Subject<number>();

  const value = TestBed.runInInjectionContext(() =>
    toSignal(source, { initialValue: 0 })
  );

  expect(value()).toBe(0);
  source.next(10);
  expect(value()).toBe(10);

  source.error(new Error('network lost'));
  expect(() => value()).toThrowError('network lost');
});
```

Test phải **đọc Signal sau khi error**. Chỉ gọi `source.error(...)` mà không đọc không chứng minh hành vi consumer gặp.

### 10.2. Cold source error đồng bộ

```ts
import { throwError } from 'rxjs';

it('throwError làm việc đọc Signal ném lỗi', () => {
  TestBed.configureTestingModule({});

  const value = TestBed.runInInjectionContext(() =>
    toSignal(
      throwError(() => new Error('boom')),
      { initialValue: 'waiting' }
    )
  );

  expect(() => value()).toThrowError('boom');
});
```

Đừng dùng `requireSync: true` trong test này: source chỉ error, **không có next đồng bộ**, nên kết quả kiểm có thể là lỗi thiếu emission thay vì lỗi nghiệp vụ.

### 10.3. Khi template đọc Signal đã lỗi

```ts
// Trong component:
readonly price = toSignal(price$, { initialValue: 0 });

// Trong template:
// <span>{{ price() }}</span>
```

Nếu `price$` error và không có `catchError`, việc evaluate `price()` trong view có thể ném exception. Với API failure dự đoán được, nên chuyển lỗi thành **state renderable**, không bắt lỗi ngẫu nhiên trong template hoặc dùng fallback giả khiến UI hiểu nhầm đã có dữ liệu.

## 11. Chuyển lỗi thành state bằng `catchError` trước `toSignal`

### 11.1. Model loading/ready/error

```ts
interface Product {
  id: string;
  name: string;
}

type ProductViewState =
  | { kind: 'loading' }
  | { kind: 'ready'; product: Product }
  | { kind: 'error'; message: string };
```

```ts
import {
  Observable, Subject, catchError, map, of, startWith
} from 'rxjs';

const raw = new Subject<Product>();

const viewState$: Observable<ProductViewState> = raw.pipe(
  map(product => ({
    kind: 'ready' as const, product
  })),
  catchError(() => of({
    kind: 'error' as const,
    message: 'Không thể tải sản phẩm'
  })),
  startWith({ kind: 'loading' as const })
);
```

### 11.2. Test lỗi thành giá trị, không còn ném

```ts
it('catchError trước toSignal đưa lỗi thành state', () => {
  TestBed.configureTestingModule({});
  const source = new Subject<Product>();

  const viewState$: Observable<ProductViewState> = source.pipe(
    map(product => ({
      kind: 'ready' as const, product
    })),
    catchError(() => of({
      kind: 'error' as const,
      message: 'Không thể tải sản phẩm'
    })),
    startWith({ kind: 'loading' as const })
  );

  const view = TestBed.runInInjectionContext(() =>
    toSignal(viewState$, { requireSync: true })
  );

  expect(view()).toEqual({ kind: 'loading' });

  source.error(new Error('503 upstream failure'));

  expect(view()).toEqual({
    kind: 'error',
    message: 'Không thể tải sản phẩm'
  });
  expect(() => view()).not.toThrow();
});
```

`catchError(() => of(errorState))` phát fallback rồi **complete** pipeline của lần request đó. Điều này ổn với một GET đơn. Với outer stream xử lý nhiều user commands, phải catch đúng cấp để lỗi không kết thúc toàn bộ stream.

### 11.3. Catch trong inner HTTP để tiếp tục xử lý query mới

```ts
import { switchMap } from 'rxjs';

// query$: Observable<string>, api.search(query) trả Observable<Product[]>
const statuses$ = query$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      map(results => ({
        kind: 'ready' as const, query, results
      })),
      catchError(() => of({
        kind: 'error' as const,
        query,
        message: 'Lỗi tìm kiếm'
      }))
    )
  ),
  startWith({ kind: 'idle' as const })
);
```

Khi query A lỗi, outer `query$` vẫn có thể nhận B. Thêm test A error rồi B success để phân biệt với `catchError` đặt ngoài `switchMap`.

### 11.4. `catchError(() => EMPTY)` có thể làm UI kẹt loading

```ts
const value = toSignal(
  api.load().pipe(catchError(() => EMPTY)),
  { initialValue: { kind: 'loading' } }
);
```

Nếu request error, source complete mà không phát state lỗi, `value()` **vẫn là loading**. Chỉ bỏ error bằng `EMPTY` nếu contract thực sự cho phép giữ state trước đó; với loading một lần, nên phát error data hoặc yêu cầu retry rõ ràng.

### 11.5. Chuẩn hóa error, không expose raw HTTP data

`HttpErrorResponse` có thể có URL, response body và thông tin nhạy cảm. Map thành mã/message an toàn cho UI. Backend quyền truy cập vẫn cần được thực thi độc lập, không dựa vào client đã ẩn/hiện nút.

## 12. Completion: giữ last value, không có cờ complete tự động

`toSignal` lưu giá trị cuối đã nhận. Khi Observable complete, Signal **không tự về null/undefined**, cũng không phát một giá trị `completed`.

### 12.1. Có emissions rồi complete

```ts
import { of } from 'rxjs';

it('complete giữ lại giá trị mới nhất', () => {
  TestBed.configureTestingModule({});

  const last = TestBed.runInInjectionContext(() =>
    toSignal(of(1, 2, 3), { requireSync: true })
  );

  expect(last()).toBe(3);
  expect(last()).toBe(3);
});
```

### 12.2. `EMPTY` khác `NEVER` dù đọc Signal giống nhau

```ts
import { EMPTY, NEVER } from 'rxjs';

it('EMPTY không phát gì: fallback vẫn giữ', () => {
  TestBed.configureTestingModule({});
  const value = TestBed.runInInjectionContext(() =>
    toSignal(EMPTY, { initialValue: 'waiting' })
  );
  expect(value()).toBe('waiting');
});

it('NEVER không phát gì: fallback vẫn giữ', () => {
  TestBed.configureTestingModule({});
  const value = TestBed.runInInjectionContext(() =>
    toSignal(NEVER, { initialValue: 'waiting' })
  );
  expect(value()).toBe('waiting');
});
```

`EMPTY` đã complete; `NEVER` vẫn còn subscription nếu owner chưa destroy. Nếu UI phải biết complete/idle, hãy tạo **state union** từ pipeline:

```ts
import { endWith, map } from 'rxjs';

type TaskState =
  | { kind: 'running'; value: number }
  | { kind: 'done' };

const taskStates$ = task$.pipe(
  map(value => ({ kind: 'running' as const, value })),
  endWith({ kind: 'done' as const })
);
```

`endWith` phát khi source complete bình thường, không tự phát sau error chưa được recover. Không thêm complete marker vào UI nếu business không cần nó.

## 13. Teardown: `toSignal` gắn subscription với injector owner

Theo mặc định, `toSignal` dùng `DestroyRef` từ injection context để hủy subscription khi **owner đó** bị destroy. Không phải khi một component bất kỳ bị destroy.

### 13.1. Test teardown qua `finalize` và fixture

```ts
// component-teardown.spec.ts
import {
  ChangeDetectionStrategy, Component, Injectable, inject
} from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { Subject, finalize } from 'rxjs';

@Injectable()
class ValueBus {
  readonly events = new Subject<string>();
  finalized = 0;

  readonly values$ = this.events.pipe(
    finalize(() => { this.finalized += 1; })
  );
}

@Component({
  selector: 'app-signal-probe',
  standalone: true,
  providers: [ValueBus],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>{{ value() }}</p>`
})
class ToSignalProbeComponent {
  readonly bus = inject(ValueBus);
  readonly value = toSignal(this.bus.values$, {
    initialValue: 'pending'
  });
}

it('destroy component hủy subscription của toSignal', () => {
  TestBed.configureTestingModule({
    imports: [ToSignalProbeComponent]
  });

  const fixture = TestBed.createComponent(ToSignalProbeComponent);
  const component = fixture.componentInstance;
  const bus = component.bus;

  fixture.detectChanges();
  expect(fixture.nativeElement.textContent).toContain('pending');

  bus.events.next('ready');
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent).toContain('ready');
  expect(bus.finalized).toBe(0);

  fixture.destroy();

  expect(bus.finalized).toBe(1);
});
```

`toSignal` được tạo trong field initializer của `ToSignalProbeComponent` nên cleanup thuộc **DestroyRef của component instance**. `fixture.destroy()` hủy đúng owner đó. `finalize` cho biết subscription upstream đã kết thúc.

### 13.2. Phân biệt destroy với source complete

`finalize` chạy khi Observable complete, error hoặc unsubscribe. Test trên không gọi `bus.events.complete()`/`error()` trước khi destroy, nên `finalized` đổi từ 0 sang 1 là bằng chứng **destroy gây teardown**. Nếu source đã complete trước đó, chỉ assert `finalized===1` sau destroy là **không đủ** để chứng minh lifecycle cleanup.

### 13.3. `runInInjectionContext` của TestBed không phải component owner

```ts
const value = TestBed.runInInjectionContext(() =>
  toSignal(source$, { initialValue: 0 })
);
```

Owner ở đây là **TestBed environment injector**; `fixture.destroy()` của một component khác không tự hủy `value`. Muốn test component-specific cleanup, tạo Signal trong component hoặc một service thực sự được cung cấp ở component injector.

## 14. `manualCleanup` và `injector`: hai lựa chọn có rủi ro khác nhau

### 14.1. Truyền `Injector` tường minh

```ts
import { Injector } from '@angular/core';
import { TestBed } from '@angular/core/testing';

const injector = TestBed.inject(Injector);

const value = toSignal(source$, {
  injector,
  initialValue: 0
});
```

Snippet trên giả định `source$: Observable<number>` đã được khai báo. Khi cung cấp injector, `toSignal` có thể lấy DestroyRef từ injector ấy dù caller không trực tiếp nằm trong `runInInjectionContext`. Subscription **thuộc injector được cấp**, không tự gắn với component đang đọc Signal.

### 14.2. `manualCleanup: true`: không auto unsubscribe theo DI

```ts
import { toSignal } from '@angular/core/rxjs-interop';
import { Subject, finalize } from 'rxjs';

it('manualCleanup tồn tại tới khi source complete', () => {
  const source = new Subject<number>();
  let finalized = 0;

  // manualCleanup không đòi injection context
  // chỉ để đăng ký auto teardown.
  const value = toSignal(
    source.pipe(
      finalize(() => { finalized += 1; })
    ),
    { initialValue: 0, manualCleanup: true }
  );

  expect(value()).toBe(0);
  source.next(5);
  expect(value()).toBe(5);
  expect(finalized).toBe(0);

  source.complete();
  expect(finalized).toBe(1);
  expect(value()).toBe(5);
});
```

**Cảnh báo:** nếu source là WebSocket/`NEVER` không bao giờ complete, chỉ bật `manualCleanup` để “né lỗi injection context” có thể khiến subscription sống lâu hơn UI. Tốt hơn là tạo Signal trong đúng owner hoặc sử dụng operator có lifecycle policy.

### 14.3. Signal không expose `unsubscribe()` công khai

`toSignal` trả về một **Signal đọc**, không trả `Subscription` để caller gọi `value.unsubscribe()`. Nếu cần một nút Cancel, hãy thiết kế source có `takeUntil`/request cancellation và trigger có ý nghĩa; nếu cần lifetime khác, chọn provider/injector đúng.

### 14.4. So sánh owner trong Angular

| Nơi tạo `toSignal` | Owner teardown thường gặp | Điểm cần test |
|---|---|---|
| Field initializer của component | Component instance | `fixture.destroy()` |
| Service provided ở component | Injector cung cấp service | Destroy component owner |
| Root service | Root injector | Rời child route không auto teardown |
| Route-scoped service | Route `EnvironmentInjector` | Router reuse/cleanup policy |
| `TestBed.runInInjectionContext` | TestBed injector | TestBed teardown |
| `manualCleanup:true` | Không auto gắn DI | Source completion/explicit external policy |

**Rời URL không đồng nghĩa route injector bị destroy ngay.** Khi yêu cầu dừng GET vì view không còn active, hãy thiết kế cancellation theo view/session; không dựa duy nhất vào provider lifetime nếu scope quá dài.

## 15. Angular `HttpClient`: cold async source và test initial value

`HttpClient.get` thường là cold Observable: subscription tạo HTTP request, response đến sau. `toSignal` subscribe ngay, nên HTTP request có thể xuất hiện trước khi bạn gọi `value()` lần đầu.

### 15.1. HTTP testing setup

```ts
// to-signal-http.spec.ts
import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { toSignal } from '@angular/core/rxjs-interop';

interface Product {
  id: string;
  name: string;
}

describe('toSignal + HttpClient', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  afterEach(() => {
    TestBed.inject(HttpTestingController).verify();
  });

  // Các test sau thuộc describe này.
});
```

`provideHttpClientTesting()` đứng sau `provideHttpClient()` để backend giả thay HTTP backend thực trong TestBed.

### 15.2. HTTP chưa flush → Signal vẫn là `null`

```ts
it('GET bắt đầu ngay và response thay initial null', () => {
  const http = TestBed.inject(HttpClient);
  const controller = TestBed.inject(HttpTestingController);

  const product = TestBed.runInInjectionContext(() =>
    toSignal(
      http.get<Product>('/api/products/P01'),
      { initialValue: null }
    )
  );

  expect(product()).toBeNull();

  // toSignal đã subscribe nên request đã được tạo.
  const request = controller.expectOne('/api/products/P01');
  expect(request.request.method).toBe('GET');

  request.flush({ id: 'P01', name: 'Bàn phím' });

  expect(product()).toEqual({
    id: 'P01', name: 'Bàn phím'
  });
});
```

Không dùng `tick(100)` hoặc `sleep`: `HttpTestingController.flush` mô phỏng HTTP response một cách điều khiển được.

### 15.3. Test HTTP error làm lần đọc Signal ném lỗi

```ts
import { HttpErrorResponse } from '@angular/common/http';

it('HTTP 503 không tự thành null', () => {
  const http = TestBed.inject(HttpClient);
  const controller = TestBed.inject(HttpTestingController);

  const product = TestBed.runInInjectionContext(() =>
    toSignal(
      http.get<Product>('/api/products/P01'),
      { initialValue: null }
    )
  );

  controller.expectOne('/api/products/P01').flush(
    { code: 'UNAVAILABLE' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  let captured: unknown;
  try {
    product();
  } catch (error) {
    captured = error;
  }

  expect(captured instanceof HttpErrorResponse).toBeTrue();
  expect((captured as HttpErrorResponse).status).toBe(503);
});
```

Nếu template cần phản hồi 503 có thể phục hồi, map stream thành `{kind:'error'}` **trước** `toSignal` thay vì để view đọc và throw.

### 15.4. Test HTTP status union có fallback rõ ràng

```ts
import { Observable, catchError, map, of, startWith } from 'rxjs';

type LoadState =
  | { kind: 'loading' }
  | { kind: 'ready'; product: Product }
  | { kind: 'error'; message: string };

it('HTTP 503 được map thành error state', () => {
  const http = TestBed.inject(HttpClient);
  const controller = TestBed.inject(HttpTestingController);

  const state$: Observable<LoadState> =
    http.get<Product>('/api/products/P01').pipe(
      map(product => ({
        kind: 'ready' as const,
        product
      })),
      catchError(() => of({
        kind: 'error' as const,
        message: 'Không thể tải sản phẩm'
      })),
      startWith({ kind: 'loading' as const })
    );

  const state = TestBed.runInInjectionContext(() =>
    toSignal(state$, { requireSync: true })
  );

  expect(state()).toEqual({ kind: 'loading' });

  controller.expectOne('/api/products/P01').flush(
    { code: 'UNAVAILABLE' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(state()).toEqual({
    kind: 'error', message: 'Không thể tải sản phẩm'
  });
});
```

**Một stream, một `toSignal`, một request**: tránh gọi `toSignal` hai lần trên cùng cold HTTP Observable chỉ để lấy `isLoading` và `product` riêng. Nên derive các giá trị từ một status Signal bằng `computed` hoặc dùng một state machine như ví dụ.

## 16. Test component owner destroy hủy HTTP còn pending

Bài test HTTP trước tạo Signal trong TestBed injector nên `fixture.destroy()` của một component khác không phải owner. Ta cần một component thực sự sở hữu `toSignal`.

```ts
// component-http-cancel.spec.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import {
  HttpClient, provideHttpClient
} from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';

interface Product {
  id: string;
  name: string;
}

@Component({
  selector: 'app-product-card-probe',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (product(); as item) {
      <p>{{ item.name }}</p>
    } @else {
      <p>Đang tải...</p>
    }
  `
})
class ProductCardProbe {
  private readonly http = inject(HttpClient);
  readonly product = toSignal(
    this.http.get<Product>('/api/products/P01'),
    { initialValue: null }
  );
}

describe('component ownership for HTTP', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ProductCardProbe],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  afterEach(() => {
    TestBed.inject(HttpTestingController).verify({
      ignoreCancelled: true
    });
  });

  it('destroy component dừng GET đang pending', () => {
    const fixture = TestBed.createComponent(ProductCardProbe);
    const controller = TestBed.inject(HttpTestingController);

    fixture.detectChanges();
    expect(fixture.nativeElement.textContent)
      .toContain('Đang tải');

    const request = controller.expectOne('/api/products/P01');
    expect(request.cancelled).toBeFalse();

    fixture.destroy();

    expect(request.cancelled).toBeTrue();
  });
});
```

**Giới hạn kết luận:** `request.cancelled` chứng minh HTTP subscription trên **client** đã bị hủy. Nó không chứng minh server đã rollback một thao tác ghi; với POST/PUT cần thêm idempotency/correlation/reconcile theo nghiệp vụ.

## 17. ID thay đổi: `switchMap` cancel nguồn HTTP trước khi đưa vào Signal

Một component detail có ID đến từ route, input hoặc Signal khác. Nếu tạo lại `toSignal` mỗi lần ID đổi, ta dễ phát sinh subscriptions thừa và owner mơ hồ. Thay vào đó, tạo **một pipeline Observable** rồi chuyển đổi thành Signal **một lần**.

### 17.1. Tạo state theo từng query ID

```ts
// product-selection.store.ts
import { Injectable } from '@angular/core';
import { Subject } from 'rxjs';

@Injectable()
export class ProductSelection {
  private readonly idsSubject = new Subject<string>();
  readonly ids$ = this.idsSubject.asObservable();

  select(id: string): void {
    this.idsSubject.next(id);
  }
}
```

### 17.2. Component dùng một `toSignal`

```ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  Observable, catchError, map, of, startWith, switchMap
} from 'rxjs';
import { ProductSelection } from './product-selection.store';

interface Product {
  id: string;
  name: string;
}

type DetailState =
  | { kind: 'idle' }
  | { kind: 'loading'; id: string }
  | { kind: 'ready'; id: string; product: Product }
  | { kind: 'error'; id: string; message: string };

@Component({
  standalone: true,
  selector: 'app-product-detail-probe',
  providers: [ProductSelection],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (state(); as value) {
      @switch (value.kind) {
        @case ('idle') { <p>Chưa chọn sản phẩm</p> }
        @case ('loading') { <p>Đang tải {{ value.id }}</p> }
        @case ('ready') { <p>{{ value.product.name }}</p> }
        @case ('error') { <p role="alert">{{ value.message }}</p> }
      }
    }
  `
})
export class ProductDetailProbe {
  private readonly http = inject(HttpClient);
  readonly selection = inject(ProductSelection);

  private readonly states$: Observable<DetailState> =
    this.selection.ids$.pipe(
      switchMap(id =>
        this.http.get<Product>(
          '/api/products/' + encodeURIComponent(id)
        ).pipe(
          map(product => ({
            kind: 'ready' as const, id, product
          })),
          catchError(() => of({
            kind: 'error' as const,
            id, message: 'Không thể tải'
          })),
          startWith({ kind: 'loading' as const, id })
        )
      )
    );

  readonly state = toSignal(this.states$, {
    initialValue: { kind: 'idle' as const }
  });
}
```

Ở đây source `ids$` là **event stream**, HTTP mỗi ID là **cold request**. `switchMap` subscribe inner mới khi ID đến và unsubscribe inner cũ. `startWith` nằm trong inner để mỗi ID chuyển sang loading **ngay khi trigger**. `toSignal` chỉ được tạo một lần và thuộc component owner.

### 17.3. Test A→B và lỗi→retry cùng ID

```ts
it('B hủy GET A và chỉ hiển thị B', () => {
  TestBed.configureTestingModule({
    imports: [ProductDetailProbe],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const fixture = TestBed.createComponent(ProductDetailProbe);
  const controller = TestBed.inject(HttpTestingController);
  const component = fixture.componentInstance;

  expect(component.state()).toEqual({ kind: 'idle' });

  component.selection.select('A');
  const reqA = controller.expectOne('/api/products/A');
  expect(component.state()).toEqual({
    kind: 'loading', id: 'A'
  });

  component.selection.select('B');
  expect(reqA.cancelled).toBeTrue();

  const reqB = controller.expectOne('/api/products/B');
  reqB.flush({ id: 'B', name: 'Bàn phím' });

  expect(component.state()).toEqual({
    kind: 'ready',
    id: 'B',
    product: { id: 'B', name: 'Bàn phím' }
  });

  component.selection.select('B'); // Cùng ID vẫn trigger lại.
  controller.expectOne('/api/products/B').flush(
    { code: 'UNAVAILABLE' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(component.state()).toEqual({
    kind: 'error', id: 'B', message: 'Không thể tải'
  });

  // Retry B vẫn hợp lệ, do không distinctUntilChanged trên command.
  component.selection.select('B');
  controller.expectOne('/api/products/B').flush({
    id: 'B', name: 'Bản mới'
  });

  expect(component.state().kind).toBe('ready');

  fixture.destroy();
  controller.verify({ ignoreCancelled: true });
});
```

**Chú ý:** ví dụ `ProductDetailProbe` có hai vai trò trong bài: minh họa owner scope và cancellation. Ứng dụng thật cần nhận ID từ `ActivatedRoute.paramMap` hoặc view command và xác nhận quyền/tenant. Nếu UI cho phép user clear ID, thêm nhánh `null` đi vào `switchMap` để hủy request cũ và đưa state về `idle` — đừng lọc `null` trước `switchMap` rồi để GET cũ hoàn tất.

### 17.4. `switchMap` không tự đảm bảo backend rollback

Với GET detail, kết quả A đã lỗi thời có thể bỏ qua. Với mutation POST/PUT, unsubscribe phía client không chứng minh transaction backend đã dừng; phải có operation ID, idempotency và reconciliation phù hợp. Test phần RxJS cancellation **không** thay được contract test backend.

## 18. `equal`: kiểm khi nào update bị bỏ qua

`toSignal` hỗ trợ tùy chọn `equal` để xem hai emissions có **bằng nhau theo domain** hay không. Nếu được xem là bằng nhau, việc cập nhật Signal có thể bị bỏ qua, giúp giảm tính toán/render dẫn xuất không cần thiết.

### 18.1. Test một `computed` không chạy lại với dữ liệu tương đương

```ts
import { computed } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';

type Card = { id: string; title: string };

it('equal chặn recompute với giá trị tương đương', () => {
  TestBed.configureTestingModule({});
  const updates = new Subject<Card>();

  const card = TestBed.runInInjectionContext(() =>
    toSignal(updates, {
      initialValue: { id: '-', title: 'none' },
      equal: (a, b) =>
        a.id === b.id && a.title === b.title
    })
  );

  let runs = 0;
  const title = computed(() => {
    runs += 1;
    return card().title;
  });

  expect(title()).toBe('none');
  expect(runs).toBe(1);

  updates.next({ id: 'P01', title: 'Keyboard' });
  expect(title()).toBe('Keyboard');
  expect(runs).toBe(2);

  // Object reference mới, nhưng giá trị được xem là tương đương.
  updates.next({ id: 'P01', title: 'Keyboard' });
  expect(title()).toBe('Keyboard');
  expect(runs).toBe(2);

  updates.next({ id: 'P01', title: 'Mechanical Keyboard' });
  expect(title()).toBe('Mechanical Keyboard');
  expect(runs).toBe(3);

  updates.complete();
});
```

Test quan trọng là **số lần computed được đánh giá sau mỗi lần đọc**. `computed` là lazy/memoized; không đọc nó sau emission thì không thể diễn giải số lần chạy như một bộ đếm notification.

### 18.2. Bộ so sánh quá rộng sẽ giấu thay đổi hợp lệ

Nếu `equal` chỉ so `id`, sản phẩm có ID giữ nguyên nhưng `title` thay đổi sẽ không làm Signal update. Test nên có case:

```text
S0: {id:'P01', title:'Keyboard'}
S1: {id:'P01', title:'Mechanical Keyboard'}
Expected: UI phải hiển thị title mới.
```

Không chọn equality chỉ để “tối ưu” khi nó thay đổi semantics đúng của UI. So sánh chi tiết các fields thực sự thuộc read model.

### 18.3. `equal` không thay thế bất biến của source

Sai:

```ts
const card = { id: 'P01', title: 'Keyboard' };
subject.next(card);
card.title = 'New';     // Mutation shared object.
subject.next(card);
```

Nếu cùng object reference được mutate, nhiều hệ thống memoization/selector sẽ không biết nội dung đã đổi, và `equal` có thể so chính cùng object đã biến đổi. Dùng immutable snapshot:

```ts
subject.next({ id: 'P01', title: 'Keyboard' });
subject.next({ id: 'P01', title: 'New' });
```

Khi test Signals, luôn kiểm data owner có phát **references mới cho nội dung mới**, thay vì cố chữa mutation bằng `fixture.detectChanges()`.

## 19. NgRx: đừng dùng `toSignal` vô cớ khi đã có Signal read API

Angular có thể dùng đồng thời NgRx Store action-based, ComponentStore và SignalStore. Chọn đúng API để tránh nhiều bridge và subscriptions không cần.

### 19.1. NgRx Store `selectSignal`

```ts
import { Store } from '@ngrx/store';
import { Injectable, inject } from '@angular/core';

@Injectable({ providedIn: 'root' })
class CartView {
  private readonly store = inject(Store);

  // Giả định selectCartTotal là NgRx selector đã khai báo.
  readonly total = this.store.selectSignal(selectCartTotal);
}
```

Với NgRx Store, `selectSignal` đã trả Signal đọc trực tiếp; không cần:

```ts
// Thường là bridge không cần thiết nếu đã có selectSignal.
readonly total = toSignal(
  this.store.select(selectCartTotal),
  { initialValue: 0 }
);
```

Nếu `0` là fallback giả cho server total chưa nạp, bridge này còn có nguy cơ biểu diễn sai trạng thái. Đọc qua selector hiện hành hoặc state model phân biệt loading/ready.

### 19.2. ComponentStore và NgRx SignalStore

- `ComponentStore.selectSignal(...)` expose current state qua Signal.
- NgRx SignalStore thường có native Signals từ `withState`/`withComputed`.
- `toSignal` hữu ích khi nguồn sẵn có là **RxJS Observable** như HTTP, WebSocket, valueChanges hoặc một API không có Signal form.
- `toObservable` là chiều ngược: từ Signal tới Observable; nó có cơ chế effect/stabilization riêng, không nên suy rằng mọi `signal.set` liên tiếp sẽ phát từng event đồng bộ như `Subject.next`.

**Không dựng hai writable sources độc lập** cho cùng state. Nếu root NgRx Store đã là source của giỏ hàng, tránh copy sang `signal()` cục bộ rồi cập nhật hai nơi. `toSignal` dùng để có read model từ Observable, không cấp quyền sở hữu một bản state mới cho component.

### 19.3. Test NgRx selectors/Signals theo đúng tầng

| Vấn đề | Kiểm thử phù hợp |
|---|---|
| Reducer nhận action tạo state mới? | Pure reducer test |
| Selector trả đúng data? | Selector projector/Store TestBed |
| `store.selectSignal` phản ánh state? | Test Store + Signal read |
| Effect HTTP lỗi rồi retry? | Actions stream + mock API/HTTP testing |
| `toSignal` trên Observable đã có? | Test source initial/sync/error/lifecycle |
| OnPush hiển thị? | Component fixture/DOM test |

Đừng cố buộc `TestScheduler` xử lý mọi Angular Signal read. Marble testing hợp với luồng RxJS/timing; Signal getter assertions thích hợp với TestBed hoặc unit tests thuần.

## 20. Async sources và scheduling: đừng nhầm “đọc đồng bộ” với “nguồn đồng bộ”

`toSignal` luôn cung cấp **hàm đọc đồng bộ**, nhưng Observable nguồn có thể phát **sau** một microtask, timer, HTTP hoặc nhiều event loop turns.

### 20.1. `from(Promise.resolve(...))` không phải nguồn sync

```ts
import { from } from 'rxjs';

const asyncValue$ = from(Promise.resolve('ready'));

// Không dùng requireSync:true chỉ vì Promise đã resolved.
// Emission của Promise được xử lý bất đồng bộ.
```

`Promise.resolve` đã resolved khác với `of('ready')`: `from(Promise)` vẫn phát theo microtask khi Promise handler chạy, không phải một `next` đồng bộ trong `subscribe`.

### 20.2. `observeOn` có thể làm nguồn vốn sync thành async

```ts
import { asyncScheduler, observeOn, of } from 'rxjs';

const delayedDelivery$ = of(42).pipe(
  observeOn(asyncScheduler)
);

// of(42) gốc phát sync, nhưng observable qua observeOn(asyncScheduler)
// không còn đảm bảo nhận 42 đồng bộ tại subscriber.
```

Nếu code production thêm scheduling operator, test `requireSync` từng pass có thể bắt đầu fail. Đừng dựa vào “source được khai báo bằng of” mà bỏ qua toàn pipeline giữa producer và `toSignal`.

### 20.3. Test deterministic với `Subject` thay vì sleep

Khi mục đích là assert “trước khi phản hồi” và “sau khi phản hồi”, dùng `Subject`:

```ts
const source = new Subject<number>();
const value = TestBed.runInInjectionContext(() =>
  toSignal(source, { initialValue: -1 })
);

expect(value()).toBe(-1);
source.next(99);
expect(value()).toBe(99);
```

Không cần `setTimeout(10)`. Khi cần test HTTP, dùng `HttpTestingController.flush`. Khi thật sự cần kiểm `debounceTime`/`delay` của RxJS, dùng `TestScheduler.run` hoặc một clock giả nhất quán.

### 20.4. `fakeAsync/tick` và `TestScheduler.run` là hai cơ chế khác nhau

- `fakeAsync/tick` trong Angular testing (môi trường hỗ trợ) kiểm soát async tasks của Zone test.
- `TestScheduler.run` kiểm soát virtual time của RxJS schedulers mà nó sở hữu.
- `HttpTestingController.flush` chủ động phát response HTTP, không cần sleep thật.
- `fixture.detectChanges()`/`whenStable()` xử lý công việc render/test fixture theo Angular.

Không trộn tất cả chỉ để “đợi cho chắc”. Một test nên có **một cơ chế điều khiển rõ** cho từng loại async source, nếu không expected timing khó review.

### 20.5. Nếu test yêu cầu “đến muộn sau destroy”?

Tách hai câu hỏi:

1. Producer/HTTP có bị hủy khi owner destroy? Dùng `finalize` hoặc `HttpTestingController.cancelled`.
2. State UI có bị cập nhật sau destroy không? Vì fixture không còn render, cần kiểm **teardown và data owner** thay vì đọc DOM đã destroy.

Nếu store nằm ở root còn component nằm ở child, destroy child không hủy root request. Chọn đúng owner trước khi viết test.

## 21. Ma trận các ca bắt buộc cho `toSignal`

| Ca | Source/mô hình | Cấu hình `toSignal` | Expected |
|---|---|---|---|
| Chưa có emission | `Subject<number>` | Không initial | `undefined` |
| Chưa có emission | `Subject<number>` | `initialValue: 0` | `0` |
| Phát một giá trị sau đó | `Subject.next(7)` | `initialValue: 0` | `7` |
| Phát `0` sau initial `0` | `Subject.next(0)` | `initialValue:0` | Value giống trước; chưa chứng minh có emit |
| Nhiều `next` đồng bộ | `of(1,2,3)` | `requireSync:true` | `3` ngay khi tạo |
| Current value | `BehaviorSubject('guest')` | `requireSync:true` | `guest` |
| Replay có seed | `ReplaySubject(1)` đã next | `requireSync:true` | Giá trị buffered |
| Source không `next` | `EMPTY` | `requireSync:true` | Ném lỗi lúc tạo |
| HTTP GET chưa flush | `HttpClient.get` | `initialValue:null` | `null` |
| HTTP success | GET + `flush(product)` | `initialValue:null` | Product canonical |
| Source error | `Subject.error(new Error(...))` | Initial bất kỳ | Đọc Signal ném |
| Có `catchError` | Stream ánh xạ error state | `requireSync` với `startWith` | Value có `kind:'error'` |
| Source complete | `of(1)` hoặc Subject complete | Initial phù hợp | Giữ last value |
| Không bao giờ emit | `NEVER` | Initial phù hợp | Giữ initial tới teardown |
| Owner destroy | Subject + `finalize` | Component context | Cleanup một lần |
| Manual cleanup | Subject tự complete | `manualCleanup:true` | Source complete mới finalize |
| Equality | Emit hai snapshots bằng nhau | `equal` hợp lệ | Derived không tính lại không cần thiết |
| A→B latest-wins | ID events + cold HTTP | Một `toSignal` của `switchMap` | A cancelled, B hiển thị |
| HTTP lỗi rồi retry B | Inner `catchError` | Status union | Error rồi success mới |
| NgRx selector có Signal API | `store.selectSignal` | Không cần bridge | Đọc selector trực tiếp |

Không nhất thiết gộp hết vào một `it`. Test độc lập, tên rõ ràng và source điều khiển được giúp dễ tìm sai sót về contract.

## 22. Những lỗi thiết kế dễ tạo test “pass giả”

### 22.1. Chỉ assert kết quả cuối, bỏ trạng thái đầu

```ts
// Chưa đủ:
source.next(10);
expect(value()).toBe(10);
```

Nếu bỏ `expect(value()).toBe(initial)` trước `next`, test không chứng minh initialValue đúng; nhiều bug “UI flash data giả” vẫn pass.

### 22.2. Chỉ test BehaviorSubject mà kết luận HTTP cũng sync

`BehaviorSubject` phát current value đồng bộ. HTTP không phát body đồng bộ. `requireSync` phải được chứng minh **cho từng loại source**, không áp từ một nguồn sang nguồn khác.

### 22.3. Dùng `as Product` cho initial empty object

`({} as Product)` qua được TypeScript nhưng vi phạm domain: Signal đã có object không phải Product hợp lệ. Nên dùng `null`, `undefined` hoặc state union, và test template không truy cập `product.name` trước `ready`.

### 22.4. Mock HTTP bằng `of(data)` rồi bỏ qua loading

```ts
apiSpy.getById.and.returnValue(of(p01));
```

`of(p01)` trả đồng bộ. Nếu production source là `HttpClient.get` async, test không quan sát được trạng thái pending hay request cancellation. Để kiểm loading, dùng `Subject` kiểm soát emission hoặc `HttpTestingController`; `of` phù hợp với test đã **cố ý** mô hình nguồn sync.

### 22.5. Một lần tạo `toSignal` cho mỗi lần change detection

Nếu code gọi `toSignal` trong getter, template hoặc một method render thường xuyên, test có thể pass khi chạy một lượt nhưng production tạo nhiều subscriptions. Dùng spy số lần subscribe/request và tạo Signal ở owner cố định.

### 22.6. Bắt lỗi quá muộn

Nếu upstream error và template đọc Signal trước khi `catchError` ở chỗ khác xử lý, exception đã đi qua biên đọc. Ánh xạ lỗi thành data **trong Observable được truyền vào `toSignal`**, hoặc có error boundary rõ.

### 22.7. Giữ Signal nhưng unsubscribe owner khác

Một Signal tạo trong root service sẽ không tự dừng chỉ vì component view bị hủy. Test teardown phải tạo Signal ở **cùng scope production**. Không lấy test component-scoped pass để kết luận root-scoped service sẽ hủy sớm.

### 22.8. Nhầm source completion với successful response

`EMPTY` complete mà không emit; `toSignal(EMPTY,{initialValue:'loading'})` vẫn giữ loading. Nếu hệ thống phải biểu diễn “không tìm thấy”, “không có dữ liệu” hoặc “đã hoàn tất”, cần state tường minh, không suy từ completion mà Signal không expose.

### 22.9. Mutation shared object làm equality sai

Nếu cùng object bị mutate rồi phát lại, `equal` và `computed` có thể không detect. NgRx/Signals cần immutable updates và tests kiểm references khi có data change.

### 22.10. Test lỗi chỉ gọi `source.error`

Đọc Signal **sau** error để assert throw, hoặc nếu đã có `catchError` thì assert status error. Nếu không, test không bảo vệ hành vi consumer.

## 23. Debug từng trường hợp thường gặp

| Triệu chứng | Khả năng | Cách xác minh |
|---|---|---|
| `NG0203` hoặc lỗi injection context | Gọi `toSignal` ngoài context | Dùng field initializer hoặc `runInInjectionContext`/injector |
| Lỗi lúc tạo với `requireSync` | Source chưa có `next` đồng bộ | Thử `of`/seeded BehaviorSubject vs EMPTY/HTTP |
| Signal ban đầu `undefined` | Chưa initial value và chưa emit | Assert before-next, chọn fallback phù hợp |
| Signal ban đầu đã là giá trị cuối | Source emits đồng bộ | `of(1,2,3)` đưa ngay `3` |
| HTTP test không có request | Chưa subscribe, hoặc đã mock sai adapter | Nhớ `toSignal` subscribe eager; kiểm provider và URL |
| Hai GET ngoài ý muốn | Gọi `toSignal` nhiều lần trên cold source | Spy subscriptions, tạo Signal một lần |
| Template ném lỗi sau HTTP 503 | Error từ Observable truyền qua Signal read | `catchError` trước `toSignal` và state union |
| UI đứng mãi ở loading | `catchError(() => EMPTY)` hoặc source complete không emit | Assert error transition |
| `requireSync` pass với mock nhưng production fail | Mock dùng `of` còn production HTTP async | Dùng `HttpTestingController` |
| Fixture destroy nhưng request chưa cancelled | Signal có owner root/TestBed hoặc manualCleanup | Kiểm injector tạo Signal |
| Fixture destroy rồi finalize vẫn 0 | Không teardown được nguồn hoặc owner sai | Test source lifecycle và `DestroyRef` |
| Derived Signal không đổi sau emission | `equal` so quá rộng hoặc mutation object | Test new references và fields changed |
| Snapshot A ghi đè B | Không có `switchMap`/request guard | Kiểm A cancellation và B success |
| Retry cùng ID không chạy | Dedup command bằng `distinctUntilChanged` | Test error→retry cùng ID |
| Source complete nhưng UI vẫn hiện value | Hành vi bình thường của `toSignal` | Nếu cần complete status, model thành state |
| Test đôi khi pass đôi khi fail | Real timers/Promise/fake clocks lẫn nhau | Điều khiển emission bằng Subject/flush |
| NgRx Store có hai state owners | Copy selector sang writable Signal khác | Dùng `selectSignal` hoặc một read model |
| Route rời nhưng polling tiếp tục | Route/root owner còn sống | View-level start/stop và teardown integration test |

**Quy trình chẩn đoán ngắn:** trước tiên hỏi “source có `next` đồng bộ không?”, sau đó “Signal có fallback gì?”, rồi “ai sở hữu subscription?”, cuối cùng “source có thể `error` hoặc `complete` lúc nào?”. Chỉ sau bốn câu hỏi ấy mới xem đây là vấn đề rendering/OnPush.

## 24. Bài tập thực hành

### Bài A — Initial value và `undefined` có ý nghĩa gì?

Một component nhận `Observable<number>` từ stream đo số sản phẩm trong giỏ hàng. Source là một `Subject<number>` chưa emit. Viết test chứng minh:

1. Không có `initialValue`, `toSignal(source)()` là gì trước emission?
2. Với `initialValue: 0`, giá trị ban đầu là gì?
3. Khi source phát lần lượt `5` và `0`, hai Signals đọc được gì?
4. Khi source complete, Signal có trở lại `undefined`/`0` theo trạng thái khởi tạo không?
5. Nếu `0` chỉ có nghĩa “giỏ hàng rỗng”, làm thế nào để phân biệt **chưa tải** với **đã tải và rỗng**?

Yêu cầu test dùng `TestBed.runInInjectionContext` và không dùng `sleep`.

<details>
<summary>Đáp án bài A</summary>

Hai `toSignal` cùng subscribe một `Subject` hot. Chúng có **fallback khác nhau** nhưng cùng nhận emissions tương lai. Sau complete, cả hai giữ giá trị cuối đã nhận, không tự reset.

```ts
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';

it('initialValue và completion giữ đúng hợp đồng', () => {
  TestBed.configureTestingModule({});
  const counts$ = new Subject<number>();

  const unknown = TestBed.runInInjectionContext(() =>
    toSignal(counts$)
  );
  const zero = TestBed.runInInjectionContext(() =>
    toSignal(counts$, { initialValue: 0 })
  );

  expect(unknown()).toBeUndefined();
  expect(zero()).toBe(0);

  counts$.next(5);
  expect(unknown()).toBe(5);
  expect(zero()).toBe(5);

  counts$.next(0);
  expect(unknown()).toBe(0);
  expect(zero()).toBe(0);

  counts$.complete();
  expect(unknown()).toBe(0);
  expect(zero()).toBe(0);
});
```

Nếu `0` là một kết quả server có ý nghĩa, đừng dùng nó để giả “đã tải”. Dùng state union:

```ts
type CartCountState =
  | { kind: 'loading' }
  | { kind: 'ready'; count: number }
  | { kind: 'error'; message: string };
```

Trong test trạng thái, assert `loading` trước emission và `ready,count:0` sau emission `0`. Như vậy không nhập nhằng “đã tải và rỗng” với “chưa nhận dữ liệu”.

</details>

### Bài B — Nguồn nào đáp ứng `requireSync`?

Có bốn sources:

```ts
const a$ = of(10, 20);
const b$ = new BehaviorSubject(7);
const c$ = new Subject<number>();
const d$ = EMPTY;
```

1. Nguồn nào **đảm bảo phát ít nhất một `next` đồng bộ khi subscribe ngay lúc này**?
2. Với `requireSync: true`, dự đoán giá trị hoặc lỗi cho từng source.
3. Vì sao `BehaviorSubject(7)` khác `Subject<number>` dù cả hai đều là Subjects?
4. Sửa cách chuyển `c$` thành Signal khi emission sau này vẫn hợp lệ.
5. Sửa `c$` để tạo một **status stream** đáp ứng `requireSync` mà không giả vờ c$ tự emit dữ liệu thật.

<details>
<summary>Đáp án bài B</summary>

- `a$` phát 10 rồi 20 đồng bộ; `toSignal(a$,{requireSync:true})()` đọc `20`.
- `b$` có current value 7, phát 7 ngay khi subscriber đến; `toSignal(b$,{requireSync:true})()` đọc 7.
- `c$` là `Subject` chưa phát; nó không replay giá trị trước đó và không tự phát khi subscribe, nên **requireSync fail**.
- `d$` là `EMPTY` complete ngay nhưng **không có next**; `requireSync` cũng fail.

```ts
import {
  BehaviorSubject, EMPTY, Subject, map, of, startWith
} from 'rxjs';

it('kiểm nguồn sync và non-sync', () => {
  TestBed.configureTestingModule({});

  const immediate = TestBed.runInInjectionContext(() =>
    toSignal(of(10, 20), { requireSync: true })
  );
  expect(immediate()).toBe(20);

  const state = new BehaviorSubject(7);
  const current = TestBed.runInInjectionContext(() =>
    toSignal(state, { requireSync: true })
  );
  expect(current()).toBe(7);

  const events = new Subject<number>();

  // Cách 1: chấp nhận fallback trước khi events next.
  const later = TestBed.runInInjectionContext(() =>
    toSignal(events, { initialValue: null })
  );
  expect(later()).toBeNull();

  // Cách 2: status$ có emission loading đồng bộ.
  const status$ = events.pipe(
    map(value => ({ kind: 'ready' as const, value })),
    startWith({ kind: 'loading' as const })
  );
  const status = TestBed.runInInjectionContext(() =>
    toSignal(status$, { requireSync: true })
  );
  expect(status()).toEqual({ kind: 'loading' });

  events.next(9);
  expect(later()).toBe(9);
  expect(status()).toEqual({ kind: 'ready', value: 9 });

  expect(() =>
    TestBed.runInInjectionContext(() =>
      toSignal(EMPTY, { requireSync: true })
    )
  ).toThrow();

  events.complete();
  state.complete();
});
```

Không bắt buộc viết test thực tế `requireSync` với một `Subject` chưa seed, vì nó có thể để lại source chưa complete sau khi constructor throw tùy triển khai. `EMPTY` là source an toàn để khẳng định contract fail mà không tạo pending timer. Nếu test với `Subject`, tự quản lý teardown rõ và không che exception.

</details>

### Bài C — Lỗi từ Observable có được xem là giá trị không?

Một API trả `Observable<Product>`. Test bắt đầu với Signal initial `null`. Sau đó source phát một Product, rồi lỗi `new Error('503')`.

1. Với `toSignal(source$, {initialValue:null})` trực tiếp, việc đọc sau `error` xảy ra điều gì?
2. Với pipeline `map(ready)`, `catchError(of(error))`, `startWith(loading)` rồi `toSignal(requireSync:true)`, kết quả đọc sau lỗi là gì?
3. Vì sao không nên dùng `catchError(() => EMPTY)` cho trang đang loading?
4. Với outer stream nhận nhiều lần “Load”, đặt `catchError` ở đâu để lần lỗi đầu không làm stream chết và lần thứ hai vẫn retry được?

<details>
<summary>Đáp án bài C</summary>

Ở cách 1, `toSignal` giữ lỗi và **ném lỗi khi đọc**, không tự trả `null` hoặc `Product` cuối. Cách 2 biến lỗi thành **dữ liệu có `kind:'error'`**, giúp template render thông báo và user thử lại.

```ts
import {
  Observable, Subject, catchError, map, of, startWith
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

type LoadState =
  | { kind: 'loading' }
  | { kind: 'ready'; product: Product }
  | { kind: 'error'; message: string };

it('phân biệt throw ở Signal và error state', () => {
  TestBed.configureTestingModule({});

  const directSource = new Subject<Product>();
  const direct = TestBed.runInInjectionContext(() =>
    toSignal(directSource, { initialValue: null })
  );

  directSource.next({ id: 'P01', name: 'A' });
  expect(direct()?.id).toBe('P01');

  directSource.error(new Error('503'));
  expect(() => direct()).toThrowError('503');

  const handledSource = new Subject<Product>();
  const handled$: Observable<LoadState> = handledSource.pipe(
    map(product => ({
      kind: 'ready' as const, product
    })),
    catchError(() => of({
      kind: 'error' as const,
      message: 'Thử lại sau'
    })),
    startWith({ kind: 'loading' as const })
  );

  const state = TestBed.runInInjectionContext(() =>
    toSignal(handled$, { requireSync: true })
  );

  expect(state()).toEqual({ kind: 'loading' });
  handledSource.error(new Error('503'));
  expect(state()).toEqual({
    kind: 'error', message: 'Thử lại sau'
  });
});
```

`catchError(() => EMPTY)` làm stream complete không phát error state, nên initial loading có thể tồn tại mãi. Với outer `requests$` cần retry, đặt catch **trong** `switchMap`:

```ts
const state$ = requests$.pipe(
  switchMap(request =>
    api.load(request).pipe(
      map(product => ({
        kind: 'ready' as const, product
      })),
      catchError(() => of({
        kind: 'error' as const,
        message: 'Lỗi tải'
      }))
    )
  )
);
```

Khi command thứ nhất lỗi, inner được xử lý và outer vẫn nhận command thứ hai. Test thêm chuỗi **error → request mới → success** để chứng minh behavior, không chỉ assert error state.

</details>

### Bài D — Angular HTTP, component destroy và race A→B

Một component xem sản phẩm có `selectId(id)`, một Observable IDs và một `toSignal` duy nhất đọc status. Người dùng chọn A rồi B trước khi GET A xong.

1. Mô hình source IDs là hot hay cold? GET cho mỗi ID là hot hay cold?
2. Làm sao assert GET A bị hủy khi B đến?
3. Cần initial value nào trước khi chọn ID?
4. Sau HTTP 503, Signal nên hiển thị state nào thay vì ném lỗi?
5. Khi component destroy lúc GET B pending, làm sao chứng minh subscription HTTP bị hủy?
6. Vì sao `toSignal(...,{requireSync:true})` không phù hợp nếu truyền trực tiếp HTTP GET chưa có `startWith`?

<details>
<summary>Đáp án bài D</summary>

Source user ID selections là **event stream hot**; mỗi HTTP GET là **cold**. Một pipeline `ids$.pipe(switchMap(id => http.get(...).pipe(...)))` đảm bảo ID B thay A. `toSignal` gọi **một lần** ở component, với `initialValue: {kind:'idle'}`.

Test dưới là một **khung integration tự chứa** để kiểm cancellation và error state; trong dự án hãy dùng component `ProductDetailProbe` từ phần 17 và cấu hình `TestBed` đúng như mô tả.

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { ProductDetailProbe } from './product-detail-probe';

it('B thay A và lỗi B thành state có thể render', () => {
  TestBed.configureTestingModule({
    imports: [ProductDetailProbe],
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });

  const fixture = TestBed.createComponent(ProductDetailProbe);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  expect(component.state()).toEqual({ kind: 'idle' });

  component.selection.select('A');
  const reqA = http.expectOne('/api/products/A');
  expect(component.state()).toEqual({
    kind: 'loading', id: 'A'
  });

  component.selection.select('B');
  expect(reqA.cancelled).toBeTrue();

  const reqB = http.expectOne('/api/products/B');
  reqB.flush(
    { message: 'Unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(component.state()).toEqual({
    kind: 'error', id: 'B', message: 'Không thể tải'
  });

  fixture.destroy();
  http.verify({ ignoreCancelled: true });
});
```

Để test **destroy khi HTTP vẫn pending**, tạo fixture thứ hai/test độc lập, gọi `selection.select('C')`, giữ `reqC` **không flush**, destroy fixture rồi assert `reqC.cancelled === true`. Không gọi `reqB.flush(...)` trước rồi mong destroy cũng đánh dấu B cancelled: request B đã hoàn tất.

`requireSync: true` trên HTTP raw sẽ fail ngay khi `toSignal` subscribe vì body chưa được phát đồng bộ. `startWith({kind:'loading'})` có thể tạo emission đồng bộ cho **status stream**, hoặc dùng initialValue tương ứng nếu không yêu cầu requireSync.

</details>

## 25. Checklist kiểm thử `toSignal`

**Khởi tạo và kiểu giá trị**

- [ ] Đã biết source có phát giá trị đồng bộ khi subscribe hay không?
- [ ] Nếu không có `initialValue`, test `undefined` trước first emission?
- [ ] Nếu dùng `initialValue`, fallback có đúng ý nghĩa nghiệp vụ không?
- [ ] `null`/`undefined` có được phân biệt với not-found/error?
- [ ] Đã test source phát giá trị đầu, các emissions sau và giá trị cuối?
- [ ] Với `requireSync:true`, đã test nguồn **thực sự** emit sync, không chỉ mock `of` thay HTTP?
- [ ] Có test source không emit `next`, ví dụ `EMPTY`, làm `requireSync` throw?
- [ ] Có tránh dùng `{} as Product` làm fake initial state?

**Lỗi, completion và recovery**

- [ ] Đã test đọc Signal **sau** khi source phát error?
- [ ] Có chọn rõ lỗi được throw hay chuyển sang `{kind:'error'}`?
- [ ] `catchError` được đặt **trước `toSignal`** khi UI cần data error?
- [ ] Với outer stream nhiều lệnh, catch nằm trong inner request?
- [ ] Test lỗi rồi retry cùng ID/command vẫn được chạy?
- [ ] Có tránh `catchError(() => EMPTY)` khiến loading kẹt?
- [ ] Đã test source complete mà Signal giữ last value?
- [ ] Nếu UI cần completion state, đã mô hình bằng data thay vì suy từ Signal?

**Injection context và lifetime**

- [ ] `toSignal` được gọi trong context hợp lệ hoặc truyền `Injector` rõ?
- [ ] Biết `TestBed.runInInjectionContext` gắn cleanup với TestBed injector?
- [ ] Với component-scoped Signal, test `fixture.destroy()` và upstream teardown?
- [ ] Với HTTP pending, đã assert `HttpTestingController.cancelled` khi owner destroy?
- [ ] Không dùng `manualCleanup` chỉ để né injection-context error?
- [ ] Có phân biệt component, root và route injector lifetime?
- [ ] Không tạo Signal mới trong template/getter hoặc nhiều lần cho cùng HTTP source?

**Tính toán và hiển thị**

- [ ] `equal` không che những thay đổi legitimate của read model?
- [ ] Source có giữ immutable snapshots, không mutate cùng object?
- [ ] Derived `computed` được test bằng các lần đọc sau update?
- [ ] Template OnPush được test bằng fixture và state branches phù hợp?
- [ ] Có tránh copy Observable state sang writable Signal khác khi không cần?
- [ ] Nếu NgRx đã có `selectSignal`, đã cân nhắc dùng trực tiếp?

**HTTP, Router và RxJS**

- [ ] HTTP test dùng `provideHttpClient()` rồi `provideHttpClientTesting()`?
- [ ] `toSignal` subscribe eager đã được test qua `expectOne` hoặc subscription spy?
- [ ] GET A bị `switchMap` hủy khi ID B đến?
- [ ] Error được map thành state, GET mới vẫn chạy sau error?
- [ ] Nếu input clear/null, pipeline có hủy GET cũ và đưa UI về idle?
- [ ] Có phân biệt HTTP client abort với backend transaction rollback?
- [ ] Không trộn real timers/Promise/`fakeAsync`/`TestScheduler.run` mà thiếu một clock policy?
- [ ] Có test với nguồn production cùng semantics, không chỉ `of(...)` thuận tiện?

**Ghi nhớ:** `toSignal` **subscribe ngay** và cung cấp **giá trị đọc đồng bộ**, nhưng không biến Observable async thành nguồn đồng bộ. Không có `initialValue` thì trước first emission thường là `undefined`; có `initialValue` thì fallback tồn tại tới lần `next`; `requireSync: true` chỉ phù hợp với producer thực sự phát ngay khi subscribe. Nguồn `error` có thể khiến **đọc Signal ném lỗi** — muốn UI hiển thị error state thì `catchError` và map lỗi trước khi chuyển đổi. Source `complete` không tự xóa last value. Cuối cùng, teardown phụ thuộc **injector owner**, còn kết quả HTTP cũ phải được xử lý bằng chính sách RxJS/identity phù hợp. Kiểm các contract này bằng `TestBed`, `Subject`, `HttpTestingController` và fixture giúp phát hiện cả lỗi state ban đầu, lỗi nguồn bất đồng bộ và leak subscription.

---

### Tài liệu tham khảo

- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, injection context, initial value, `requireSync`, error/completion và equality.
- [Angular — toSignal API](https://angular.dev/api/core/rxjs-interop/toSignal): overload, types và options của `toSignal`.
- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `computed`, OnPush và thay đổi giá trị.
- [Angular — TestBed](https://angular.dev/api/core/testing/TestBed): `runInInjectionContext` và test environment.
- [Angular — Component testing](https://angular.dev/guide/testing/components-basics): fixture và change detection.
- [Angular — HttpClient](https://angular.dev/guide/http): HTTP cold Observable và lifecycle.
- [Angular — Testing HTTP](https://angular.dev/guide/http/testing): `provideHttpClientTesting`, `HttpTestingController`, cancellation.
- [RxJS — Observable](https://rxjs.dev/guide/observable): subscription, notifications và teardown.
- [RxJS — Subject](https://rxjs.dev/guide/subject): `Subject`, `BehaviorSubject`, `ReplaySubject`.
- [RxJS — Operators](https://rxjs.dev/guide/operators): `switchMap`, `catchError`, `startWith` và scheduling.
- [NgRx — Store](https://ngrx.io/guide/store): selectors và data ownership.
- [NgRx — Signals](https://ngrx.io/guide/signals): Signal-native state và cách phối hợp với RxJS.
