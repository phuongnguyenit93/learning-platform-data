# Tạo nguồn từ DOM event bằng `fromEvent`

## Mục tiêu bài học

Trong **Angular Reactive Programming**, người dùng tương tác với giao diện bằng cách gõ phím, nhấp chuột, gửi biểu mẫu hoặc cuộn trang. Những tương tác đó có thể trở thành **nguồn sự kiện** cho một pipeline RxJS. Từ pipeline, ứng dụng có thể kết hợp dữ liệu đồng bộ với HTTP bất đồng bộ, điều khiển việc hủy yêu cầu cũ và chuyển kết quả thành trạng thái Angular Signal hoặc trạng thái được quản lý bởi NgRx.

Sau bài này, bạn có thể:

1. Tạo Observable từ sự kiện DOM bằng `fromEvent`, hiểu rõ lúc nào listener được gắn và được gỡ.
2. Chọn đúng loại sự kiện và giá trị cần đọc; phân biệt `input`, `change`, `keydown`, `click` và `submit`.
3. Biến luồng sự kiện thành dữ liệu có ý nghĩa bằng `map`, `filter`, `debounceTime`, `distinctUntilChanged` và các toán tử thích hợp.
4. Dùng `switchMap` để chỉ hiển thị phản hồi HTTP phù hợp với điều kiện hiện tại, đồng thời quản lý đăng ký theo vòng đời Angular.
5. Viết kiểm thử xác nhận luồng chỉ phát khi có sự kiện, dừng sau khi unsubscribe và xử lý được các tình huống nhập nhanh.

## 1. DOM event là nguồn dữ liệu gì?

Trình duyệt phát **DOM event** mỗi khi có hoạt động như người dùng nhập chữ vào `<input>`, bấm nút hoặc gửi biểu mẫu. Với JavaScript thuần, ta đăng ký bằng `addEventListener`:

```ts
const button = document.querySelector<HTMLButtonElement>('#reload');

if (button) {
  const onClick = (event: MouseEvent) => {
    console.log('Nút được bấm', event.clientX, event.clientY);
  };

  button.addEventListener('click', onClick);

  // Khi không còn cần lắng nghe:
  button.removeEventListener('click', onClick);
}
```

RxJS cung cấp `fromEvent` để biểu diễn việc lắng nghe như một **Observable**:

```ts
import { fromEvent } from 'rxjs';

const button = document.querySelector<HTMLButtonElement>('#reload');

if (button) {
  const click$ = fromEvent<MouseEvent>(button, 'click');

  const subscription = click$.subscribe(event => {
    console.log('Nút được bấm', event.clientX, event.clientY);
  });

  // Gỡ listener do subscription này quản lý.
  subscription.unsubscribe();
}
```

Cú pháp cơ bản:

```ts
fromEvent<T>(target, eventName, options?)
```

- **`target`**: một nguồn sự kiện được RxJS hỗ trợ, thường là `HTMLElement`, `document` hoặc `window` có `addEventListener/removeEventListener`.
- **`eventName`**: tên sự kiện dạng chuỗi, ví dụ `'input'`, `'click'`, `'keydown'`.
- **`options`** (tùy chọn): các tùy chọn đăng ký listener phù hợp với DOM EventTarget, chẳng hạn `capture` hoặc `passive`.
- **`T`**: kiểu TypeScript của giá trị sự kiện mà luồng phát; kiểu này **chỉ giúp kiểm tra lúc biên dịch**, không tự xác minh sự kiện tại runtime.

`fromEvent` chuyển sự kiện thành luồng nhưng **không tự chuẩn hóa dữ liệu, gọi HTTP hoặc cập nhật giao diện**. Mọi xử lý đó do các toán tử tiếp theo và nơi tiêu thụ Observable quyết định.

### 1.1. Ba đặc tính dễ nhầm

**Thứ nhất, `fromEvent` tạo nguồn lười (lazy):** việc gọi `fromEvent(...)` mới tạo mô tả luồng. Với DOM EventTarget, listener được gắn khi có subscription. Nếu chưa `subscribe`, sự kiện xảy ra trước đó sẽ không được ghi nhớ cho subscriber tương lai.

**Thứ hai, DOM event là một nguồn không phát lại quá khứ:** người đăng ký chỉ nhìn thấy sự kiện xảy ra trong thời gian mình lắng nghe. Dù Observable của `fromEvent` tạo listener riêng mỗi subscription, sự kiện của trình duyệt vẫn xảy ra độc lập, không được tạo lại cho từng subscriber như `of(1, 2, 3)`.

**Thứ ba, listener được gỡ khi unsubscribe:** nguồn sự kiện DOM có thể phát liên tục và thường không tự `complete`. Nếu component Angular bị hủy nhưng đăng ký vẫn còn, callback có thể tiếp tục chạy, giữ tham chiếu đến phần tử và tiêu tốn tài nguyên.

```mermaid
flowchart LR
    E["DOM EventTarget"] --> F["fromEvent: Event Observable"]
    F --> P["map / filter / debounce"]
    P --> Q["Giá trị đầu vào"]
    Q --> H["switchMap: HTTP"]
    H --> S["Signal / trạng thái UI"]
    D["Hủy component"] -. "unsubscribe" .-> F
    D -. "hủy HTTP còn chờ" .-> H
```

## 2. Chọn loại sự kiện và trích xuất giá trị

| Sự kiện | Target thường gặp | Luồng phát cái gì? | Khi nào dùng |
| --- | --- | --- | --- |
| `input` | `HTMLInputElement`, `HTMLTextAreaElement` | `Event` khi giá trị nhập thay đổi | Tìm kiếm theo chữ đang gõ, hiển thị bộ đếm ký tự |
| `change` | `input`, `select` | `Event` khi thay đổi được xác nhận theo quy tắc của phần tử | Chọn tùy chọn, xử lý lúc ô nhập hoàn tất thay đổi |
| `keydown` | Phần tử nhận bàn phím, `document` | `KeyboardEvent` có `key`, `ctrlKey`, v.v. | Phím tắt, thao tác Enter/Escape |
| `click` | `button`, phần tử tương tác | `MouseEvent` | Tải lại, mở menu, thao tác người dùng |
| `submit` | `HTMLFormElement` | `SubmitEvent` | Xử lý gửi biểu mẫu |
| `scroll` | Phần tử cuộn hoặc `window` | `Event` lặp với tần suất có thể cao | Theo dõi vị trí cuộn, tải tiếp dữ liệu |

### 2.1. Lắng nghe `input`: lấy giá trị chuỗi thay vì truyền Event đi khắp ứng dụng

`fromEvent` phát **đối tượng sự kiện**, nhưng mô hình tìm kiếm thường cần **chuỗi ký tự**. Hãy chuyển ngay ở ranh giới DOM:

```ts
import { fromEvent, map } from 'rxjs';

const input = document.querySelector<HTMLInputElement>('#keyword');

if (input) {
  const text$ = fromEvent<Event>(input, 'input').pipe(
    map(() => input.value.trim())
  );

  const subscription = text$.subscribe(term => console.log(term));

  // Giữ subscription để hủy khi không cần nữa.
  // subscription.unsubscribe();
}
```

Trong ví dụ, `input` được tham chiếu trực tiếp nên có thể đọc `input.value` an toàn theo kiểu `HTMLInputElement`. Cách này cũng tránh phải ép `event.target` thành `HTMLInputElement` ở nhiều nơi. Nếu lắng nghe sự kiện theo kiểu **ủy quyền** trên phần tử cha, cần kiểm tra `event.target` có đúng loại phần tử và thuộc vùng cần xử lý trước khi truy cập `value`.

Đọc `input.value` trong `map` ngay khi sự kiện đến giúp lưu **giá trị tại thời điểm nhận sự kiện**. Nếu hoãn việc đọc DOM đến sau `debounceTime` hoặc tác vụ bất đồng bộ, giá trị thực tế có thể đã thay đổi.

### 2.2. Lắng nghe bàn phím với `KeyboardEvent`

```ts
import { fromEvent, filter, map } from 'rxjs';

const input = document.querySelector<HTMLInputElement>('#keyword');

if (input) {
  const enterTerm$ = fromEvent<KeyboardEvent>(input, 'keydown').pipe(
    filter(event => event.key === 'Enter' && !event.isComposing),
    map(() => input.value.trim())
  );

  const subscription = enterTerm$.subscribe(term => console.log(term));
}
```

`event.key` biểu diễn tên phím theo ý nghĩa, chẳng hạn `'Enter'`, thay vì dựa vào mã phím cũ. Kiểm tra `isComposing` giúp tránh xử lý Enter được dùng trong quá trình nhập bằng bộ gõ. Với yêu cầu người dùng nhập ngôn ngữ có IME, kiểm tra sự kiện thích hợp và hành vi thực tế của trình duyệt luôn cần thiết.

### 2.3. Ngăn submit mặc định đúng thời điểm

`submit` có hành vi mặc định có thể dẫn đến điều hướng/tải lại trang. Nếu ứng dụng xử lý form bằng Ajax, có thể chặn hành vi mặc định **ngay khi sự kiện xảy ra**:

```ts
import { fromEvent, map, tap } from 'rxjs';

const form = document.querySelector<HTMLFormElement>('#search-form');
const input = document.querySelector<HTMLInputElement>('#keyword');

if (form && input) {
  const submitTerm$ = fromEvent<SubmitEvent>(form, 'submit').pipe(
    tap(event => event.preventDefault()), // side effect đồng bộ
    map(() => input.value.trim())
  );

  const subscription = submitTerm$.subscribe(term => console.log(term));
}
```

Đặt `preventDefault()` **trước** các toán tử làm trễ như `debounceTime` hoặc `delay`, vì sau khi trình duyệt đã xử lý mặc định thì lời gọi có thể không còn hiệu lực. Nếu listener được đăng ký `passive: true`, không nên kỳ vọng `preventDefault()` chặn hành vi mặc định. Trong Angular, với biểu mẫu Reactive Forms, thường nên dùng `(ngSubmit)` theo cơ chế form của Angular thay cho listener thủ công.

## 3. Biến sự kiện thành một pipeline RxJS hữu ích

### 3.1. Tìm kiếm: chuẩn hóa, giảm số lần phát và bỏ giá trị trùng

Người dùng gõ nhanh `a → an → angular`; nếu mỗi `input` đều lập tức gọi HTTP, ứng dụng có thể gửi nhiều request không cần thiết.

```ts
import {
  fromEvent,
  map,
  debounceTime,
  distinctUntilChanged
} from 'rxjs';

const input = document.querySelector<HTMLInputElement>('#keyword');

if (input) {
  const term$ = fromEvent<Event>(input, 'input').pipe(
    map(() => input.value.trim().toLowerCase()),
    debounceTime(300),
    distinctUntilChanged()
  );

  const subscription = term$.subscribe(term => {
    console.log('Từ khóa ổn định:', term);
  });
}
```

Ý nghĩa từng bước:

1. **`fromEvent`** tạo luồng từ sự kiện nhập.
2. **`map`** thay đối tượng `Event` bằng từ khóa đã chuẩn hóa.
3. **`debounceTime(300)`** chỉ phát sau khi không có giá trị mới trong 300 ms; phù hợp tìm kiếm khi gõ.
4. **`distinctUntilChanged`** bỏ hai giá trị *liên tiếp* bằng nhau, chẳng hạn khi người dùng thêm rồi xóa khoảng trắng sau khi đã chuẩn hóa.

`debounceTime` không bảo đảm “chỉ một lần mãi mãi”; sau mỗi khoảng ngừng nhập, nó có thể phát một giá trị. `distinctUntilChanged` cũng chỉ so sánh **giá trị phát liền trước**, không nhớ toàn bộ lịch sử.

### 3.2. Không phải mọi event đều cần debounce

| Nhu cầu | Toán tử thường phù hợp | Lý do |
| --- | --- | --- |
| Tìm kiếm theo từ khóa | `debounceTime` | Chờ người dùng ngừng nhập |
| Xử lý cuộn liên tục | `auditTime` hoặc `throttleTime` | Giới hạn tần suất cập nhật trong khi sự kiện vẫn đến |
| Nút gửi biểu mẫu đang xử lý | `exhaustMap` | Bỏ click mới trong lúc một lần gửi đang chạy |
| Tải kết quả mới nhất khi bộ lọc đổi | `switchMap` | Hủy đăng ký tác vụ trước khi tham số thay đổi |
| Tác vụ ghi cần giữ thứ tự | `concatMap` | Xếp hàng các thao tác phải chạy lần lượt |

Chọn toán tử dựa trên **ngữ nghĩa nghiệp vụ**. Không mặc định `switchMap` cho yêu cầu thanh toán hoặc ghi dữ liệu quan trọng, vì việc hủy subscription không bảo đảm server hủy công việc đã nhận.

### 3.3. Event stream không có giá trị ban đầu

Một điểm quan trọng: `fromEvent(input, 'input')` sẽ **không phát chỉ vì input đang có sẵn giá trị**. Nếu màn hình cần tải theo giá trị hiện tại ngay khi khởi tạo, thêm `startWith`:

```ts
import { fromEvent, map, startWith } from 'rxjs';

const input = document.querySelector<HTMLInputElement>('#keyword');

if (input) {
  const term$ = fromEvent<Event>(input, 'input').pipe(
    map(() => input.value),
    startWith(input.value)
  );
}
```

Vị trí của `startWith` so với `debounceTime` quyết định lần tải ban đầu có bị trì hoãn hay không:

```ts
// Giá trị ban đầu cũng trải qua debounce.
const delayedInitial$ = fromEvent<Event>(input, 'input').pipe(
  map(() => input.value),
  startWith(input.value),
  debounceTime(300)
);

// Giá trị ban đầu được phát ngay; các event mới mới bị debounce.
const immediateInitial$ = fromEvent<Event>(input, 'input').pipe(
  map(() => input.value),
  debounceTime(300),
  startWith(input.value)
);
```

*Đoạn mã này giả định `input` đã được xác nhận tồn tại và có kiểu `HTMLInputElement`.* Ở biến thể thứ hai, `distinctUntilChanged` đặt sau `startWith` nếu muốn loại cả giá trị lặp với giá trị ban đầu.

## 4. Vòng đời và số lượng listener

### 4.1. Mỗi subscription có thể gắn một listener riêng

```ts
import { fromEvent } from 'rxjs';

const button = document.createElement('button');
const clicks$ = fromEvent<MouseEvent>(button, 'click');

const subA = clicks$.subscribe(() => console.log('A'));
const subB = clicks$.subscribe(() => console.log('B'));

button.click(); // A và B đều nhận sự kiện

subA.unsubscribe();
button.click(); // Chỉ B nhận sự kiện

subB.unsubscribe(); // Không còn listener do hai subscription này tạo.
```

Đối với một DOM event, cả hai subscription cùng quan sát **một lần nhấp thực tế**; đây không phải hai lần người dùng nhấp. Nếu nhiều phần của mã cần chia sẻ một pipeline đã biến đổi mà không muốn gắn listener trùng, cân nhắc `share()` với chính sách vòng đời phù hợp:

```ts
import { fromEvent, map, share } from 'rxjs';

const sharedClicks$ = fromEvent<MouseEvent>(button, 'click').pipe(
  map(event => ({ x: event.clientX, y: event.clientY })),
  share()
);
```

`share()` có thể dùng chung subscription tới nguồn khi có nhiều subscriber cùng lúc. Nó không phát lại các click xảy ra trước khi một subscriber đến. `shareReplay` chỉ nên dùng khi thật sự cần phát lại **trạng thái cuối**, vì “click cuối” thường không phải trạng thái mà người đăng ký mới cần nhận.

### 4.2. Angular: hủy đăng ký tự động khi component bị hủy

Trong Angular, để tránh đăng ký DOM listener tồn tại sau khi component bị hủy, có thể kết hợp `takeUntilDestroyed` từ `@angular/core/rxjs-interop` với `DestroyRef`:

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { fromEvent } from 'rxjs';

const destroyRef = inject(DestroyRef); // Trong injection context.

fromEvent<MouseEvent>(button, 'click')
  .pipe(takeUntilDestroyed(destroyRef))
  .subscribe(event => console.log(event));
```

Đây là minh họa cho phần **quản lý vòng đời**, giả định `button` đã tồn tại và đoạn mã đang ở injection context thích hợp. Trong component hoàn chỉnh bên dưới, ta dùng `afterNextRender` để truy cập phần tử DOM, `DestroyRef` để quản lý hủy, nên không cần tự lưu subscription rồi gọi `unsubscribe` trong `ngOnDestroy`.

Đối với template Angular, cú pháp `(click)="refresh()"` hoặc Reactive Forms `valueChanges` thường là cách ngắn gọn, hợp với framework. `fromEvent` đặc biệt hữu ích khi cần điều phối sự kiện thành pipeline RxJS, tích hợp API DOM bên ngoài hoặc muốn dùng các toán tử thời gian và hủy yêu cầu trực tiếp.

## 5. Ví dụ Angular hoàn chỉnh: ô tìm kiếm và nút làm mới

Giả sử backend hỗ trợ `GET /api/products?q=<term>` trả mảng sản phẩm `{ id, name }`. Khi người dùng nhập từ khóa, ứng dụng:

- Chờ 300 ms không có ký tự mới và bỏ từ khóa trùng.
- Gửi HTTP cho từ khóa hiện tại; khi từ khóa mới có hiệu lực thì bỏ kết quả request cũ.
- Cho phép người dùng bấm **Tải lại** mà không đổi từ khóa.
- Cập nhật `loading / loaded / error` vào Angular Signal để template hiển thị.
- Gỡ listener của ô nhập, nút tải lại và hủy subscription HTTP khi component không còn tồn tại.

Ví dụ sử dụng Angular 17+ với standalone component, Signals, RxJS, `HttpClient` và cú pháp template control flow `@if`/`@for`. Ứng dụng cần cấu hình `provideHttpClient()`; đường dẫn API là giả định minh họa.

```ts
import {
  afterNextRender,
  Component,
  DestroyRef,
  ElementRef,
  inject,
  signal,
  ViewChild
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  fromEvent,
  map,
  merge,
  of,
  startWith,
  switchMap
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

type LoadState = {
  status: 'idle' | 'loading' | 'loaded' | 'error';
  products: Product[];
  message: string | null;
};

@Component({
  selector: 'app-product-search',
  standalone: true,
  template: `
    <label for="keyword">Tìm sản phẩm</label>
    <input id="keyword" #keywordInput autocomplete="off" />
    <button type="button" #reloadButton>Tải lại</button>

    @if (view().status === 'loading') {
      <p>Đang tải...</p>
    }
    @if (view().status === 'error') {
      <p role="alert">{{ view().message }}</p>
    }
    @if (view().status === 'loaded') {
      <ul>
        @for (product of view().products; track product.id) {
          <li>{{ product.name }}</li>
        } @empty {
          <li>Không có sản phẩm phù hợp.</li>
        }
      </ul>
    }
  `
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  @ViewChild('keywordInput')
  private keywordInput!: ElementRef<HTMLInputElement>;

  @ViewChild('reloadButton')
  private reloadButton!: ElementRef<HTMLButtonElement>;

  readonly view = signal<LoadState>({
    status: 'idle',
    products: [],
    message: null
  });

  constructor() {
    // afterNextRender chỉ chạy sau render ở môi trường trình duyệt.
    afterNextRender(() => {
      const input = this.keywordInput.nativeElement;
      const reload = this.reloadButton.nativeElement;

      // Nguồn 1: DOM input -> chuỗi giá trị đã chuẩn hóa.
      const term$ = fromEvent<Event>(input, 'input').pipe(
        map(() => input.value.trim()),
        startWith(input.value.trim()),
        debounceTime(300),
        distinctUntilChanged()
      );

      const state$ = term$.pipe(
        // Từ khóa mới hủy chu kỳ tải lại của từ khóa cũ.
        switchMap(term =>
          // Nguồn 2: một nhịp khởi đầu + click tải lại.
          merge(
            of(null),
            fromEvent<MouseEvent>(reload, 'click')
          ).pipe(
            // Click mới thay thế request cùng từ khóa đang chờ.
            switchMap(() =>
              this.http.get<Product[]>('/api/products', {
                params: { q: term }
              }).pipe(
                map((products): LoadState => ({
                  status: 'loaded',
                  products,
                  message: null
                })),
                startWith({
                  status: 'loading',
                  products: [],
                  message: null
                } as LoadState),
                catchError(() => of<LoadState>({
                  status: 'error',
                  products: [],
                  message: 'Không tải được sản phẩm. Hãy thử lại.'
                }))
              )
            )
          )
        )
      );

      state$
        .pipe(takeUntilDestroyed(this.destroyRef))
        .subscribe(state => this.view.set(state));
    });
  }
}
```

### 5.1. Tại sao pipeline dùng hai `switchMap`?

- **`switchMap` ngoài** nhận từ khóa. Khi từ khóa mới đến, nó dừng lắng nghe nút **Tải lại** trong chu kỳ cũ, đồng thời hủy subscription HTTP còn chờ.
- **`switchMap` trong** nhận tín hiệu “tải ngay” hoặc click. Nếu người dùng bấm **Tải lại** khi request trước vẫn chưa hoàn tất, nó hủy request cũ để chỉ giữ kết quả mới nhất.

`merge(of(null), fromEvent(...))` phát một tín hiệu đầu ngay khi chu kỳ mới bắt đầu, rồi tiếp tục quan sát click. Nó không biến click thành tham số tìm kiếm; tham số `term` vẫn được lấy từ luồng từ khóa ở ngoài.

`catchError` nằm **trong mỗi HTTP Observable**. Khi server trả lỗi, pipeline phát `LoadState` có `status: 'error'`; lần click hoặc lần nhập tiếp theo vẫn có thể gửi request. Nếu bắt lỗi ngoài cả chuỗi rồi trả `of(errorState)`, luồng input có thể kết thúc sau một lỗi.

### 5.2. Vì sao dùng `afterNextRender`?

`@ViewChild` lấy tham chiếu phần tử trong template. Việc truy cập DOM nên diễn ra sau khi Angular render xong; `afterNextRender` giúp đăng ký callback cho lần render tiếp theo trong browser. Callback này không chạy trong SSR/prerender, nên ví dụ tránh phải truy cập `document/window` ở thời điểm server dựng component.

Khi gọi `takeUntilDestroyed(this.destroyRef)`, subscription thuộc vòng đời của component. Khi component bị hủy, RxJS unsubscribe toàn chuỗi, gỡ cả hai listener `input/click` và hủy đăng ký HTTP đang chạy. Việc hủy request phía client không bảo đảm công việc đã khởi chạy phía server được hoàn tác.

Nếu màn hình có nhiều tương tác, cần cân nhắc viết facade/service để giữ pipeline dễ kiểm thử; code ở đây cố ý đặt cùng nơi để minh họa rõ nguồn DOM và vòng đời.

### 5.3. Trình tự thay đổi trạng thái

| Thời điểm | Nguồn | Kết quả mong đợi |
| --- | --- | --- |
| Render đầu tiên | `startWith(input.value)` | Sau 300 ms debounce, gửi HTTP cho giá trị ban đầu |
| Nhập `a` rồi `an` nhanh | `fromEvent(input, 'input')` | Chưa gửi từng request nếu chưa qua 300 ms |
| Dừng ở `angular` | `term$` | Gửi HTTP với `q=angular`, phát `loading` |
| Đổi thành `rxjs` trong khi request cũ chờ | `term$` | Sau debounce, hủy đăng ký request `angular`; chỉ nhận kết quả còn hiệu lực |
| Bấm **Tải lại** | `fromEvent(button, 'click')` | Gửi lại với từ khóa hiện tại; request trước nếu còn chờ bị thay thế |
| HTTP lỗi | `catchError` | Phát `error` nhưng click hoặc nhập sau vẫn hoạt động |
| Component bị hủy | `DestroyRef` | Unsubscribe toàn pipeline, không còn listener của component |

**Độ trễ có chủ đích:** nếu HTTP cho `angular` đang chờ và người dùng vừa gõ ký tự mới, việc hủy chỉ xảy ra khi từ khóa mới vượt qua `debounceTime(300)`. Trong khoảng chờ đó, phản hồi cũ vẫn có thể đến. Với sản phẩm yêu cầu ẩn kết quả cũ ngay khi phím đầu tiên thay đổi, cần bổ sung cơ chế đánh dấu kết quả hết hiệu lực hoặc hủy theo sự kiện thô.

## 6. Kết hợp `fromEvent` với Signals, Reactive Forms và NgRx

### 6.1. Khi nào nên dùng `fromEvent`, khi nào nên dùng `valueChanges`?

| Tình huống | Điểm khởi đầu nên cân nhắc |
| --- | --- |
| Angular Reactive Form đã có `FormControl` | `control.valueChanges` |
| Một phần tử DOM bên ngoài form, cần luồng sự kiện | `fromEvent(element, eventName)` |
| Nút có handler ngắn, không cần phối hợp nhiều luồng | `(click)="handler()"` |
| Cuộn trang, bàn phím, sự kiện thư viện DOM bên ngoài | `fromEvent` với xử lý vòng đời |
| Trạng thái dùng chung nhiều màn hình | Signal Store hoặc NgRx Store, hành động cập nhật có chủ sở hữu rõ ràng |

`fromEvent` không thay thế cơ chế form của Angular: `FormControl.valueChanges` đã phản ánh giá trị và trạng thái của điều khiển, thường dễ kiểm thử và xử lý validation hơn cho biểu mẫu. Trong template, event binding như `(click)` cũng có cơ chế quản lý listener của Angular; đừng chuyển mọi handler đơn giản sang RxJS chỉ vì có thể.

### 6.2. Nối nguồn sự kiện sang trạng thái Signal

Có hai cách phổ biến:

1. **Observable tạo ở injection context**, dùng `toSignal(source$, { initialValue })` để nhận giá trị hiện tại; Angular tự quản lý subscription theo vòng đời phù hợp.
2. **DOM chỉ sẵn sau render**, tạo Observable trong callback sau render rồi `subscribe` có `takeUntilDestroyed(destroyRef)` để ghi vào Signal, như ví dụ ở trên.

Chỉ nên có **một nguồn sự thật** cho mỗi khía cạnh trạng thái. Chẳng hạn `view` là trạng thái HTTP hiện tại; đừng tạo thêm một Signal thứ hai chứa cùng `products` rồi đồng bộ thủ công qua nhiều nơi. Từ một Signal gốc, có thể suy ra hiển thị bằng `computed()`:

```ts
import { computed, signal } from '@angular/core';

const names = signal(['Angular', 'RxJS', 'NgRx']);
const count = computed(() => names().length); // 3

names.set(['Angular', 'Signals']);             // count() = 2
```

`computed` dành cho tính toán đồng bộ và không nên gọi HTTP bên trong hàm suy ra.

### 6.3. NgRx: sự kiện DOM khác trạng thái lưu trữ

Trong ứng dụng có NgRx, một lần click là **sự kiện**; action như `refreshRequested` là cách diễn đạt sự kiện trong kiến trúc store. Reducer có trách nhiệm cập nhật trạng thái đồng bộ; Effect điều phối HTTP khi cần, selector đọc trạng thái.

Một pipeline sự kiện DOM có thể dispatch action tại ranh giới:

```ts
const refreshClick$ = fromEvent<MouseEvent>(reloadButton, 'click');

refreshClick$
  .pipe(takeUntilDestroyed(destroyRef))
  .subscribe(() => store.dispatch(refreshRequested()));
```

Ở ví dụ này, `reloadButton`, `destroyRef`, `store` và action `refreshRequested` được giả định đã định nghĩa/cung cấp trong component hoặc facade. Không dùng selector đọc store rồi dispatch cùng action cập nhật selector trong một vòng lặp. Nếu cần HTTP chia sẻ giữa nhiều màn hình, hãy chuyển việc điều phối sang NgRx Effect thay vì mỗi component tự tạo request.

## 7. Những sai lầm thường gặp

1. **Quên subscribe.** `const clicks$ = fromEvent(button, 'click')` chỉ tạo Observable. Nếu không có subscriber (hoặc cơ chế như `toSignal` / `async` pipe đăng ký), logic xử lý không chạy.
2. **Quên unsubscribe.** `fromEvent` trên DOM EventTarget thường không tự hoàn tất. Trong Angular, gắn vòng đời bằng `takeUntilDestroyed` hoặc cơ chế tương đương.
3. **Lấy nhầm kiểu dữ liệu.** `fromEvent` phát `Event`, không tự phát chuỗi `input.value`. Dùng `map` để chuyển đổi; chỉ đọc thuộc tính khi target phù hợp.
4. **Dùng `keydown` làm nguồn duy nhất để theo dõi văn bản.** Dán nội dung, tự động điền và một số phương thức nhập có thể không phù hợp với suy luận “mỗi phím là một ký tự”; dùng `input` cho thay đổi giá trị văn bản.
5. **Đọc DOM sau một bước bất đồng bộ mà tưởng là giá trị cũ.** Trích xuất giá trị ngay khi event được nhận, rồi mới `debounceTime`, `switchMap`.
6. **Đặt `preventDefault()` sau bước trì hoãn.** Trình duyệt có thể đã thực thi hành vi mặc định; xử lý đồng bộ khi event đến.
7. **Tạo `subscribe` lồng nhau trong `tap`.** Khi sự kiện mới đến, subscription HTTP cũ vẫn còn khó kiểm soát; thay bằng `switchMap`, `concatMap`, `exhaustMap` tùy nghiệp vụ.
8. **Dùng `fromEvent(document, ...)` trong code chạy khi SSR.** `document` hoặc `window` không phải lúc nào cũng tồn tại. Chỉ truy cập DOM trong ngữ cảnh trình duyệt phù hợp, chẳng hạn `afterNextRender`.
9. **Kỳ vọng event đầu vào có sẵn khi mới subscribe.** `fromEvent` không lưu lịch sử; thêm `startWith(input.value)` nếu cần giá trị hiện tại.
10. **Tạo quá nhiều listener từ nhiều subscription.** Xem xét một pipeline dùng chung với `share()` hoặc thiết kế lại phạm vi quan sát; không dùng cơ chế cache/replay sự kiện một cách tùy tiện.

## 8. Kiểm thử nguồn DOM và xử lý bất đồng bộ

### 8.1. Kiểm tra sự kiện chỉ được nhận khi đang subscribe

Ví dụ Jasmine chạy trong môi trường có DOM như Karma:

```ts
import { fromEvent, map } from 'rxjs';

describe('fromEvent input', () => {
  it('phát giá trị khi có input và ngừng sau unsubscribe', () => {
    const input = document.createElement('input');
    const observed: string[] = [];

    const subscription = fromEvent<Event>(input, 'input').pipe(
      map(() => input.value)
    ).subscribe(value => observed.push(value));

    input.value = 'angular';
    input.dispatchEvent(new Event('input'));

    expect(observed).toEqual(['angular']);

    subscription.unsubscribe();
    input.value = 'rxjs';
    input.dispatchEvent(new Event('input'));

    expect(observed).toEqual(['angular']); // không có lần phát mới
  });
});
```

Đây là kiểm thử thực sự về **hợp đồng listener**: lắng nghe khi subscription hoạt động và gỡ listener khi hủy. Nó không cần quan sát cấu trúc nội bộ của RxJS.

### 8.2. Kiểm thử debounce bằng thời gian giả

```ts
import { fakeAsync, tick } from '@angular/core/testing';
import {
  fromEvent,
  map,
  debounceTime,
  distinctUntilChanged
} from 'rxjs';

it('chỉ phát giá trị cuối khi người dùng nhập nhanh', fakeAsync(() => {
  const input = document.createElement('input');
  const observed: string[] = [];

  const subscription = fromEvent<Event>(input, 'input').pipe(
    map(() => input.value),
    debounceTime(200),
    distinctUntilChanged()
  ).subscribe(value => observed.push(value));

  input.value = 'a';
  input.dispatchEvent(new Event('input'));
  tick(100);

  input.value = 'angular';
  input.dispatchEvent(new Event('input'));
  tick(199);

  expect(observed).toEqual([]);

  tick(1);
  expect(observed).toEqual(['angular']);

  subscription.unsubscribe();
}));
```

Với bài kiểm thử tích hợp HTTP, có thể dùng `HttpTestingController` để xác nhận đúng tham số `q`, phản hồi thành công/lỗi, và trạng thái request cũ bị hủy. Nếu dùng timer hay debounce, luôn kiểm soát thời gian giả; không chờ thời gian thực.

### 8.3. Checklist hành vi cần kiểm tra

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Chưa subscribe vào `fromEvent` | Không có callback của subscriber |
| Dispatch một sự kiện `input` | Luồng phát giá trị được ánh xạ |
| Nhập liên tục trong khoảng debounce | Chỉ giá trị cuối được phát sau khi đủ thời gian |
| Nhập lại đúng chuỗi đã chuẩn hóa | `distinctUntilChanged` có thể bỏ lần phát trùng liên tiếp |
| Đổi truy vấn trong lúc HTTP chờ | Kết quả cũ không ghi đè kết quả mới sau khi thay thế |
| HTTP trả lỗi rồi người dùng nhập tiếp | Luồng tiếp tục hoạt động và có thể tải lại |
| Nhấn **Tải lại** | HTTP dùng tham số truy vấn hiện tại |
| Hủy component | Không còn listener hoặc cập nhật trạng thái từ subscription cũ |
| Gửi form được xử lý bằng JavaScript | `preventDefault` được gọi đồng bộ nếu cần |

## 9. Bài tập thực hành

Xây dựng hộp tìm kiếm khóa học với các yêu cầu:

- Ô `#courseKeyword` phát sự kiện `input`; chỉ giữ từ khóa đã `trim()` và chuyển sang chữ thường.
- Nút `#reload` yêu cầu tải lại danh sách theo từ khóa hiện tại.
- Endpoint giả định `GET /api/courses?q=<term>` trả `Course[]`.
- Sau khi người dùng ngừng nhập 250 ms, gửi HTTP; khi từ khóa mới có hiệu lực, không để phản hồi của truy vấn cũ ghi đè danh sách.
- Hiển thị `loading`, `loaded`, `error` bằng Signal; khi component bị hủy, mọi listener phải được dọn.
- Nếu bổ sung tính năng yêu thích chia sẻ nhiều màn hình, cân nhắc để ID yêu thích trong NgRx Store và giữ HTTP search là luồng riêng.

**Yêu cầu:** (1) vẽ sơ đồ nguồn và phép biến đổi; (2) viết pipeline `fromEvent` cho input và click; (3) nêu vị trí `debounceTime`, `startWith` và hai `switchMap`; (4) viết một test bảo đảm `unsubscribe` ngừng nhận DOM event, một test nhập nhanh và một test request cũ bị thay thế; (5) giải thích khi nào Reactive Forms `valueChanges` thuận tiện hơn `fromEvent`.

**Gợi ý tự đối chiếu:** `fromEvent` phát Event của DOM; `map` trích xuất từ khóa trước khi làm trễ; `debounceTime` giảm số yêu cầu khi gõ; `distinctUntilChanged` bỏ giá trị trùng; `startWith` xử lý giá trị ban đầu nếu cần; `merge(of(null), reloadClick$)` tạo lần tải đầu và các lần tải lại; `switchMap` điều phối yêu cầu mới nhất; `takeUntilDestroyed` gỡ subscription; `catchError` trong từng request cho phép tương tác tiếp tục sau lỗi.

## Ghi nhớ

`fromEvent` là cầu nối từ **DOM event** sang **Observable**, giúp các tương tác của người dùng tham gia chung mô hình Reactive Programming với HTTP, timer, router và trạng thái ứng dụng. Tạo luồng chỉ là bước đầu: cần xác định dữ liệu đầu vào, toán tử phù hợp, cách xử lý bất đồng bộ và vòng đời đăng ký. Khi chuyển kết quả vào Signals hoặc NgRx theo quyền sở hữu rõ ràng, ứng dụng Angular tránh được listener tồn tại quá lâu, HTTP lỗi thời và trạng thái hiển thị không nhất quán.
