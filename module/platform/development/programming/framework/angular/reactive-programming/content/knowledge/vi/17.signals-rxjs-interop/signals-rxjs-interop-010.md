# Thiết kế API service công khai một hoặc cả hai giao diện đọc

Trong Angular, một service có thể cung cấp trạng thái cho component thông qua **Signal** (`Signal<T>`), qua **RxJS Observable** (`Observable<T>`), hoặc qua **cả hai**. Chẳng hạn, header muốn đọc số lượng sản phẩm ngay trong template bằng `count()`, còn một luồng nghiệp vụ cần kết hợp kết quả sản phẩm với route bằng `combineLatest`. Nếu service buộc tất cả consumer dùng một kiểu, có thể phải chuyển đổi nhiều lần. Nhưng nếu công khai hai kiểu mà không có thiết kế, rất dễ tạo **hai nguồn sự thật**, hai subscription HTTP, hoặc hai cách đọc có ngữ nghĩa không nhất quán.

Bài thuộc chương **Signals và RxJS** của module **ANGULAR_REACTIVE_PROGRAMMING**. Trọng tâm là **thiết kế hợp đồng đọc của service**: xác định khi nào nên xuất bản Signal, Observable hay cả hai; giữ quyền ghi tập trung; dùng `toSignal`/`toObservable` đúng vòng đời; kiểm soát tác động bất đồng bộ và kiểm thử các giao diện cung cấp cùng một trạng thái.

> **Nguyên tắc cốt lõi:** Có thể có hai *giao diện đọc*, nhưng chỉ nên có **một nguồn sự thật và một đường xử lý nghiệp vụ có quyền ghi**. “Cả hai” không có nghĩa nhân đôi store, HTTP pipeline hoặc logic cập nhật.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt hợp đồng đọc của `Signal<T>` và `Observable<T>`; biết nhu cầu nào cần giá trị hiện tại và nhu cầu nào cần luồng theo thời gian.
2. Chọn **Signal-first**, **Observable-first** hoặc **dual read API** theo consumer, vòng đời, chi phí chuyển đổi và concurrency.
3. Thiết kế service chỉ lộ `Signal` đọc/`Observable` đọc, giữ `WritableSignal`, `Subject` và các phương thức cập nhật trong phạm vi kiểm soát.
4. Tạo một bridge `toSignal` hoặc `toObservable` **một lần ở injection context thích hợp**, tránh nhiều subscription vào HTTP cold.
5. Hiểu giới hạn scheduling, phát lại, error/completion, cleanup và cache khi đổi qua lại giữa RxJS và Signals.
6. Viết test chứng minh nhiều consumer cùng nhận một trạng thái, không phát HTTP trùng và không nhận kết quả của request đã bị thay thế.

## 2. Định nghĩa “giao diện đọc” cho service

Một API đọc mô tả **consumer được phép lấy dữ liệu như thế nào**, không trao quyền tự ý thay đổi nguồn dữ liệu.

**Signal đọc:**

```ts
import { Signal } from '@angular/core';

interface Profile {
  id: string;
  displayName: string;
}

interface ProfileSignalReader {
  readonly profile: Signal<Profile | null>;
}
```

Consumer gọi `profile()` để lấy **giá trị hiện tại**. Khi gọi trong Angular template hoặc `computed`, Angular theo dõi dependency và biết khi nào giá trị cần được đánh giá lại. `Signal<T>` không cung cấp `subscribe`, `next`, `error` hoặc `complete` như Observable.

**Observable đọc:**

```ts
import { Observable } from 'rxjs';

interface ProfileObservableReader {
  readonly profile$: Observable<Profile | null>;
}
```

Consumer subscribe hoặc dùng `AsyncPipe`/toán tử RxJS. Observable là luồng notification theo thời gian; tùy nguồn, subscription có thể kích hoạt công việc, phát đồng bộ hoặc bất đồng bộ, emit nhiều giá trị, error hoặc complete. **Không được giả định mọi Observable đều lưu sẵn một giá trị hiện tại**.

**Dual read API:**

```ts
import { Signal } from '@angular/core';
import { Observable } from 'rxjs';

interface ProfileReader {
  readonly profile: Signal<Profile | null>;
  readonly profile$: Observable<Profile | null>;
}
```

Hai field phải mô tả **cùng profile** theo một quy tắc nhất quán. Một trong hai nên là nguồn được dẫn xuất từ mô hình còn lại, hoặc cả hai cùng đọc một state lõi duy nhất. API ghi nên là các phương thức có ý nghĩa như `loadProfile()`, `updateDisplayName(name)` hay `reset()` — không lộ raw `subject.next` cho mọi consumer.

### So sánh ngữ nghĩa

| Tiêu chí | `Signal<T>` | `Observable<T>` |
| --- | --- | --- |
| Đọc giá trị | `state()`, đồng bộ | `subscribe`, `AsyncPipe`, operator |
| Giá trị hiện tại | Signal luôn có giá trị khi đọc | Không phải Observable nào cũng phát ngay |
| Dependency của Angular | Tự theo dõi khi đọc trong reactive context | `AsyncPipe` đánh dấu view khi emission tới |
| Luồng theo thời gian | Mô tả **state hiện hành**, không giữ lịch sử event | Có thể biểu diễn event, timing, error/completion |
| Hủy đăng ký | Consumer không cần tự unsubscribe chỉ để gọi `state()` | Subscription phải có vòng đời quản lý |
| Bất đồng bộ/cancellation | Cần kết hợp API/RxJS hoặc resource phù hợp | Có `switchMap`, `mergeMap`, `retry`, `debounceTime`, ... |
| Error/complete | Không có notification error/complete như Observable | Error/completion thuộc giao thức của stream |
| Dẫn xuất | `computed` | `map`, `combineLatest`, `withLatestFrom`, ... |

Vì vậy, câu hỏi kiến trúc không phải "Signal có thay Observable không?", mà là **người đọc cần snapshot hiện tại hay cần xử lý các notification của một luồng?**

## 3. Chọn một, cả hai hoặc không chuyển đổi

Trước khi viết API, lập danh sách consumer:

- **Template Angular** chỉ hiển thị state và derived state: Signal thường ngắn gọn.
- **Một component đang dùng `AsyncPipe`:** Observable có thể đủ; không cần ép chuyển nếu chưa có lợi ích.
- **Service phối hợp route, form và timer:** Observable phù hợp với `switchMap`, `combineLatest` và chính sách hủy.
- **Widget vừa hiển thị state, vừa có pipeline RxJS phụ thuộc vào state đó:** công khai cả hai có thể có ích.
- **Event stream không được bỏ emission** (audit, từng lệnh giao dịch): giữ Observable/event API; không biến nó thành Signal state rồi kỳ vọng mọi event đều đi qua.
- **NgRx Store/SignalStore:** cân nhắc dùng selector/Signal trực tiếp từ store hoặc một facade ổn định; không tạo một store thứ hai chỉ để đổi kiểu hiển thị.

### Ma trận lựa chọn

| Nhu cầu thực tế | API đọc có cơ sở | Lý do |
| --- | --- | --- |
| Dialog với 2–3 biến local và một template | Chỉ `Signal` | Đọc trực tiếp, derived `computed`, ít chuyển đổi |
| Trang cũ đã dùng nhiều `AsyncPipe` và RxJS composition | Chỉ `Observable` hoặc thêm Signal khi thật sự cần | Giữ cấu trúc hiện có, tránh đổi API không cần thiết |
| Feature có thành phần mới dùng Signals và widget cũ dùng RxJS | **Hai giao diện đọc** | Di trú dần mà không tạo hai state |
| Event click phải xử lý đủ từng lần | `Observable` sự kiện hoặc API mệnh lệnh | Signal lưu trạng thái sau cùng, không bảo đảm replay từng event |
| HTTP search latest-wins, template đọc state | RxJS xử lý HTTP + Signal đọc state; có thể lộ thêm Observable | Tách cạnh tranh bất đồng bộ khỏi trình bày đồng bộ |
| Shared feature có nhiều nơi cập nhật | Một store/facade làm nguồn chuẩn, chọn giao diện đọc theo consumer | Quyền ghi và scope quan trọng hơn kiểu đọc |

**Đừng xuất bản cả hai chỉ vì có thể.** Mỗi public API mới có chi phí đặt tên, tài liệu, thử nghiệm, tương thích ngược và hỗ trợ người đọc.

## 4. Quy tắc kiến trúc: một nguồn sự thật, nhiều projection

Một service tốt có **một trung tâm trạng thái** và các giao diện đọc là phép chiếu:

```mermaid
flowchart LR
  E["UI event / route / action"] --> M["Phương thức cập nhật có kiểm soát"]
  M --> S["Một nguồn trạng thái chuẩn"]
  S --> SG["Signal đọc"]
  S --> OB["Observable đọc"]
  SG --> C1["Angular template / computed"]
  OB --> C2["AsyncPipe / RxJS consumer"]
```

Không nên tạo song song:

```ts
// Anti-pattern: hai state co quyen ghi doc lap.
private readonly profileSignal = signal<Profile | null>(null);
private readonly profileSubject =
  new BehaviorSubject<Profile | null>(null);

readonly profile = this.profileSignal.asReadonly();
readonly profile$ = this.profileSubject.asObservable();

// Neu mot nhanh quen update, hai reader nhan gia tri khac nhau.
```

Trường hợp cần hai storage vì lý do tương thích, phải chỉ định **đúng một chiều cập nhật** trong giai đoạn migration và có test đồng bộ. Nhưng nếu có thể, hãy dẫn xuất một giao diện từ giao diện kia.

**Đồ thị đúng:**

```text
Nguồn RxJS chuẩn ───┬──> state$ (Observable đọc)
                    └──> toSignal(state$) ──> state (Signal đọc)

hoặc:

WritableSignal riêng tư ───┬──> state (Signal đọc)
                            └──> toObservable(state) ──> state$ (Observable đọc)
```

Cũng có mô hình cả Signal và Observable cùng dẫn xuất từ một *feature store* được quản lý tập trung. Khi đó store vẫn phải xác định đâu là trạng thái nguồn, đâu là derived state và ai có quyền ghi.

## 5. Hướng 1: Signal-first cho trạng thái đồng bộ

Với một giỏ hàng cục bộ, state thay đổi do các phương thức trong service. Không có nguồn HTTP liên tục; Signal là nguồn sự thật tự nhiên. Nếu một consumer cần phối hợp với Observable khác, ta xuất thêm `toObservable`.

### Ví dụ hoàn chỉnh: CartState

```ts
// cart-state.service.ts
import {
  computed,
  Injectable,
  signal,
} from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

export interface CartLine {
  readonly productId: string;
  readonly quantity: number;
  readonly unitPrice: number;
}

@Injectable()
export class CartState {
  // Nguon su that, khong duoc public writable.
  private readonly _lines = signal<readonly CartLine[]>([]);

  // Giao dien Signal doc; khong co set/update cho caller.
  readonly lines = this._lines.asReadonly();

  readonly total = computed(() =>
    this.lines().reduce(
      (sum, line) => sum + line.quantity * line.unitPrice,
      0,
    ),
  );

  // Giao dien Observable doc, tao mot lan trong injection context.
  readonly lines$ = toObservable(this.lines);
  readonly total$ = toObservable(this.total);

  add(line: CartLine): void {
    this._lines.update(previous => {
      const existing = previous.find(
        item => item.productId === line.productId,
      );

      if (!existing) {
        return [...previous, { ...line }];
      }

      return previous.map(item =>
        item.productId === line.productId
          ? {
              ...item,
              quantity: item.quantity + line.quantity,
            }
          : item,
      );
    });
  }

  remove(productId: string): void {
    this._lines.update(previous =>
      previous.filter(item => item.productId !== productId),
    );
  }

  clear(): void {
    this._lines.set([]);
  }
}
```

Điểm thiết kế:

1. `_lines` là **WritableSignal riêng tư**.
2. `lines` và `total` là Signals chỉ đọc, dùng trực tiếp trong template hoặc `computed`.
3. `lines$` và `total$` là các Observable đọc **cùng state**, không có `Subject` nào được cập nhật độc lập.
4. `add`, `remove` và `clear` là các phương thức ghi có ý nghĩa nghiệp vụ, dễ kiểm thử.
5. Mỗi lần sửa tạo array/object mới; không mutate array mà Signal đang giữ.

Ví dụ consumer:

```ts
@Component({
  selector: 'app-cart-summary',
  standalone: true,
  providers: [CartState],
  template: `
    <p>Tổng tiền: {{ cart.total() }}</p>
    <button type="button" (click)="cart.clear()">Xóa giỏ</button>
  `,
})
export class CartSummaryComponent {
  readonly cart = inject(CartState);
}
```

Đoạn trên giả định import `Component` và `inject` từ `@angular/core` trong file component. Nếu nhiều component phải chia sẻ giỏ hàng, **không** provide `CartState` ở mỗi component một cách độc lập: chọn một scope phù hợp ở component cha/feature hoặc root, kèm chính sách reset khi logout.

### Giới hạn quan trọng của `toObservable`

`toObservable(signal)` dùng cơ chế theo dõi Signal của Angular và phát tới Observable. Một giá trị đầu tiên **có thể** được phát đồng bộ khi đã có sẵn, nhưng các cập nhật tiếp theo được phát sau khi Signal ổn định theo lịch của Angular; không có hợp đồng *mỗi lần `set` tương ứng đúng một `next`*.

```ts
cart.add({ productId: 'p1', quantity: 1, unitPrice: 10 });
cart.add({ productId: 'p2', quantity: 1, unitPrice: 20 });

// total() la 30 khi doc gia tri hien tai.
// Khong duoc gia dinh total$ bat buoc emit lan luot 10 roi 30
// neu hai lan update xay ra gan nhau trong cung mot pha on dinh.
```

Vì vậy, `total$` rất phù hợp để consumer biết **tổng tiền hiện hành**, nhưng không phù hợp làm nhật ký mỗi lần người dùng thêm hàng. Nếu consumer cần *mọi thao tác*, nên có một Observable sự kiện riêng, hoặc phát command vào cơ chế ghi event có thứ tự. Đó là **event API**, không chỉ là giao diện đọc của một state.

### Readonly không đồng nghĩa deep immutable

`asReadonly()` ngăn consumer gọi `lines.set(...)`, nhưng không đóng băng object lồng bên trong. Vì `CartLine` sử dụng các field `readonly` và store cập nhật bất biến, hợp đồng rõ hơn. Đối với dữ liệu động phức tạp, cần thêm quy ước immutable hoặc bảo vệ dữ liệu ở ranh giới API.

## 6. Hướng 2: Observable-first cho luồng HTTP và điều phối bất đồng bộ

Với tìm kiếm, luồng có debounce, huỷ yêu cầu cũ và xử lý lỗi. Có thể cho **Observable là nguồn state chuẩn**, rồi tạo một Signal đọc duy nhất từ luồng đó.

### Hợp đồng API của ví dụ

Giả sử backend cung cấp:

- `GET /api/products?q=angular` trả danh sách sản phẩm.
- Một HTTP GET mới có thể thay thế request đang chờ của từ khóa cũ.
- Dữ liệu UI được mô tả bằng trạng thái phân biệt `idle/loading/success/error`.
- Cả consumer Signal và consumer Observable phải nhìn thấy **cùng query và cùng kết quả**.

#### ProductApi chỉ làm HTTP

```ts
// product.api.ts
import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

export interface Product {
  readonly id: number;
  readonly name: string;
}

@Injectable({ providedIn: 'root' })
export class ProductApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<Product[]> {
    return this.http.get<Product[]>('/api/products', {
      params: new HttpParams().set('q', query),
    });
  }
}
```

#### State của một lần tìm kiếm

```ts
// search-state.ts
import { Product } from './product.api';

export type SearchState =
  | {
      kind: 'idle';
      query: '';
      items: readonly Product[];
      message: null;
    }
  | {
      kind: 'loading' | 'success';
      query: string;
      items: readonly Product[];
      message: null;
    }
  | {
      kind: 'error';
      query: string;
      items: readonly Product[];
      message: string;
    };

export const initialSearchState: SearchState = {
  kind: 'idle',
  query: '',
  items: [],
  message: null,
};
```

Việc biểu diễn error như **dữ liệu trong state** giúp consumer Signal và Observable có hành vi dự đoán được. Nếu để HTTP error chảy thẳng lên `state$`, Observable có thể kết thúc bằng error và Signal tạo từ nó có thể ném lỗi lúc đọc; đó thường không phải hợp đồng mong muốn cho UI tìm kiếm có thể thử lại.

### Service công khai cả `state$` và `state` từ một pipeline

```ts
// product-search.facade.ts
import { computed, inject, Injectable } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  BehaviorSubject,
  catchError,
  concat,
  distinctUntilChanged,
  map,
  of,
  shareReplay,
  switchMap,
} from 'rxjs';
import { ProductApi } from './product.api';
import {
  SearchState,
  initialSearchState,
} from './search-state';

@Injectable()
export class ProductSearchFacade {
  private readonly api = inject(ProductApi);

  // Nguon su that cua query; caller khong duoc goi next().
  private readonly input = new BehaviorSubject<string>('');

  // Observable state la pipeline duy nhat xu ly HTTP.
  readonly state$ = this.input.pipe(
    map(value => value.trim()),
    distinctUntilChanged(),

    switchMap(query => {
      if (!query) {
        return of<SearchState>(initialSearchState);
      }

      return concat(
        of<SearchState>({
          kind: 'loading',
          query,
          items: [],
          message: null,
        }),
        this.api.search(query).pipe(
          map((items): SearchState => ({
            kind: 'success',
            query,
            items,
            message: null,
          })),
          catchError(() =>
            of<SearchState>({
              kind: 'error',
              query,
              items: [],
              message: 'Không tải được sản phẩm',
            }),
          ),
        ),
      );
    }),

    // Tat ca consumer nhan cung mot nguon va response.
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  // Tao bridge duy nhat; toSignal subscribe ngay khi khoi tao.
  readonly state = toSignal(this.state$, {
    initialValue: initialSearchState,
  });

  // Derived Signal, khong tao HTTP subscription moi.
  readonly items = computed(() => this.state().items);
  readonly loading = computed(
    () => this.state().kind === 'loading',
  );
  readonly count = computed(() => this.state().items.length);

  setQuery(query: string): void {
    this.input.next(query);
  }
}
```

Trong service này, **`state$` là hợp đồng state chuẩn**: nó phát loading, success, error theo kết quả của một pipeline. `state` chỉ phản ánh giá trị gần nhất từ `state$`. Không có `set` công khai trên `state`, cũng không có hai nơi gọi API độc lập.

`switchMap` unsubscribe HTTP của truy vấn A khi B tới được nó. `concat` phát `loading(B)` trước khi subscribe HTTP B, do đó màn hình không chờ đến response mới biết đang tải. `catchError` nằm trong inner để lỗi một HTTP không làm luồng nhận query ngừng hoạt động.

**Lưu ý về `distinctUntilChanged`:** nếu gọi `setQuery('angular')` hai lần liên tiếp, lần thứ hai có thể bị bỏ qua. Tính năng *Làm mới* nên có một trigger `refresh` riêng, thay vì trông chờ gửi cùng query sẽ tự phát HTTP mới. Khi chỉ cần tìm kiếm và không có refresh, quy tắc này hợp lý.

### Consumer Signal và Observable dùng chung

Một component mới có thể chỉ đọc Signal:

```ts
// search-page.component.ts
import { Component, inject } from '@angular/core';
import { ProductSearchFacade } from './product-search.facade';

@Component({
  selector: 'app-search-page',
  standalone: true,
  providers: [ProductSearchFacade],
  template: `
    <input
      aria-label="Tìm sản phẩm"
      (input)="facade.setQuery($any($event.target).value)"
    />

    @if (facade.state(); as state) {
      @switch (state.kind) {
        @case ('idle') {
          <p>Nhập từ khóa.</p>
        }
        @case ('loading') {
          <p role="status">Đang tìm "{{ state.query }}"...</p>
        }
        @case ('error') {
          <p role="alert">{{ state.message }}</p>
        }
        @case ('success') {
          <p>Tìm thấy {{ state.items.length }} sản phẩm.</p>
        }
      }
    }
  `,
})
export class SearchPageComponent {
  readonly facade = inject(ProductSearchFacade);
}
```

Một widget dùng Observable vẫn đọc **cùng instance facade**:

```ts
// search-result-counter.component.ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { ProductSearchFacade } from './product-search.facade';

@Component({
  selector: 'app-search-result-counter',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (facade.state$ | async; as state) {
      <p>Kết quả hiện tại: {{ state.items.length }}</p>
    }
  `,
})
export class SearchResultCounterComponent {
  readonly facade = inject(ProductSearchFacade);
}
```

Nếu widget là component con trong cây DI của `SearchPageComponent`, nó có thể inject cùng `ProductSearchFacade` do component cha provide. **Không** đặt `providers: [ProductSearchFacade]` lên widget nếu muốn hai nơi thực sự dùng chung state.

Cả hai consumer không tạo thêm HTTP vì `state$` dùng một pipeline `shareReplay` và `state` là một conversion của pipeline ấy. Đọc `facade.state()` bao nhiêu lần cũng không subscribe thêm `HttpClient`.

## 7. Hướng 3: Signal-first nhưng vẫn có HTTP bất đồng bộ

Không nhất thiết dùng `BehaviorSubject` làm nguồn input. Có thể dùng Signal làm nguồn chuẩn cho query và chuyển nó sang Observable **một lần** để điều phối tìm kiếm.

```ts
import { computed, inject, Injectable, signal } from '@angular/core';
import {
  toObservable,
  toSignal,
} from '@angular/core/rxjs-interop';
import {
  catchError,
  map,
  of,
  shareReplay,
  startWith,
  switchMap,
  timer,
} from 'rxjs';
import { ProductApi } from './product.api';
import { SearchState, initialSearchState } from './search-state';

@Injectable()
export class SignalSearchFacade {
  private readonly api = inject(ProductApi);

  private readonly _query = signal('');
  readonly query = this._query.asReadonly();

  // Signal query la state chuan cua input; tao conversion mot lan.
  private readonly query$ = toObservable(this.query);

  private readonly requestState$ = this.query$.pipe(
    switchMap(query => {
      const normalized = query.trim();

      if (!normalized) {
        return of<SearchState>(initialSearchState);
      }

      // Nhan input moi => huy timer/HTTP cua query cu ngay
      // sau khi query$ phat gia tri moi.
      return timer(200).pipe(
        switchMap(() => this.api.search(normalized)),
        map((items): SearchState => ({
          kind: 'success',
          query: normalized,
          items,
          message: null,
        })),
        catchError(() =>
          of<SearchState>({
            kind: 'error',
            query: normalized,
            items: [],
            message: 'Không tải được sản phẩm',
          }),
        ),
        startWith({
          kind: 'loading',
          query: normalized,
          items: [],
          message: null,
        } as SearchState),
      );
    }),

    shareReplay({ bufferSize: 1, refCount: true }),
  );

  // Cung mot requestState$ se cap nhat Signal va Observable.
  readonly state = toSignal(this.requestState$, {
    initialValue: initialSearchState,
  });

  readonly state$ = this.requestState$;
  readonly count = computed(() => this.state().items.length);

  setQuery(query: string): void {
    this._query.set(query);
  }
}
```

Mô hình này có **hai loại trạng thái với quyền sở hữu rõ ràng**:

- `_query` là nguồn sự thật đồng bộ của input.
- `requestState$` là **một** pipeline bất đồng bộ tạo state cho kết quả query ấy.
- `state`/`state$` cùng đọc state kết quả từ một pipeline, không phải hai HTTP pipeline.

Việc `toObservable(query)` thường phát sau khi Signal ổn định có nghĩa là nhiều thay đổi `set` liên tiếp rất nhanh có thể được gộp. Vì vậy không nên dùng nó để ghi nhật ký chính xác từng phím bấm. Với tìm kiếm theo query hiện tại, đây thường là điều mong muốn.

**Vị trí debounce:** Trong ví dụ, `timer(200)` nằm *trong* nhánh `switchMap`, nên khi `query$` phát B, nhánh A được unsubscribe trước khi tạo timer mới cho B. Nếu đặt `debounceTime(200)` **trước `switchMap`**, A có thể vẫn hoạt động khi B đang chờ debounce. Hai lựa chọn tạo hành vi hủy khác nhau; cần chọn theo UX và kiểm thử, không coi là chi tiết trang trí.

## 8. Chọn nơi đặt bridge và vòng đời của nó

### `toSignal` subscribe ngay

`toSignal(observable)` đăng ký vào Observable **ngay lúc được gọi**, không đợi đến khi template gọi Signal lần đầu. Với HTTP cold, điều này có thể kích hoạt request.

```ts
// SAI neu mong doi chi mot HTTP:
readonly a = toSignal(api.loadProducts(), {
  initialValue: [] as Product[],
});
readonly b = toSignal(api.loadProducts(), {
  initialValue: [] as Product[],
});

// DUNG: chuyen mot lan, roi tao derived Signal.
readonly products = toSignal(api.loadProducts(), {
  initialValue: [] as Product[],
});
readonly count = computed(() => this.products().length);
```

Hai trường hợp trên chỉ là snippet minh họa ở **injection context** hợp lệ, ví dụ field của component/service. Không gọi `toSignal` trong `computed`, getter chạy nhiều lần hoặc template để cố “đọc động” Observable.

### `toObservable` cũng cần injection context

`toObservable(signal)` tạo cơ chế theo dõi giá trị Signal, sử dụng Angular effect và phát qua Observable. Nếu tạo trong field initializer của một service/component được Angular khởi tạo, injection context thường đã có.

```ts
@Injectable()
export class FilterState {
  private readonly _page = signal(1);
  readonly page = this._page.asReadonly();

  // Tao mot lan, khong tao moi khi consumer goi getPage$().
  readonly page$ = toObservable(this.page);

  goToPage(next: number): void {
    this._page.set(Math.max(1, next));
  }
}
```

Nếu code cần tạo conversion ngoài injection context, dùng `Injector` thích hợp theo API `toSignal`/`toObservable`. Đừng tạo conversion mới mỗi lần gọi phương thức đọc.

### Phạm vi DI tác động đến tài nguyên

| Cách provide | Ý nghĩa | Điều phải xem xét |
| --- | --- | --- |
| `providers: [FeatureFacade]` tại component | Mỗi instance component có facade riêng | Tài nguyên dọn cùng component; không chia sẻ giữa các instance |
| Provide ở component cha/route | Các consumer trong cùng phạm vi có thể dùng chung facade | Sự kiện hủy và vòng đời route |
| `providedIn: 'root'` | Thường một instance trong root injector | State/cache và subscription có thể sống suốt phiên ứng dụng |

Theo mặc định, `toSignal` dùng vòng đời injection context để dọn subscription. Tuy nhiên, nếu tạo trong một service root sống rất lâu thì subscription cũng có thể sống lâu. `refCount: true` không tự làm ngắt upstream khi service vẫn giữ một subscriber từ `toSignal`. Đó không hẳn là leak nếu feature cần hoạt động toàn ứng dụng, nhưng phải là quyết định có chủ đích.

**Không dùng `manualCleanup` để né lỗi vòng đời.** Tùy chọn này thay đổi cách cleanup; chỉ dùng khi thật sự có yêu cầu nguồn tự complete và vòng đời được kiểm soát rõ. Với stream vô hạn, một subscription không được hủy có thể tiếp tục giữ network, CPU hoặc memory.

## 9. Công khai API mà không để consumer ghi bừa

Cách đặt tên hữu ích:

| Giao diện | Tên khuyến nghị | Quyền |
| --- | --- | --- |
| Signal chứa state | `state`, `profile`, `items` | Chỉ đọc |
| Observable chứa cùng state | `state$`, `profile$`, `items$` | Chỉ subscribe |
| Derived Signal | `loading`, `count`, `canSave` | Chỉ đọc |
| Lệnh cập nhật | `setQuery(value)`, `refresh()`, `save()` | Có điều kiện nghiệp vụ |
| Stream sự kiện không phải state | `savedEvents$`, `notifications$` | Luồng sự kiện riêng, định nghĩa rõ |

Không công khai:

```ts
// Khong nen la public API:
readonly state = signal(...);             // WritableSignal
readonly stateSubject = new BehaviorSubject(...); // next() cong khai
```

Thay bằng:

```ts
private readonly _state = signal<State>(initialState);

readonly state = this._state.asReadonly();
readonly state$ = toObservable(this.state);

updateFromUser(command: UserCommand): void {
  // Validate; ap dung quy tac; update state tai mot noi.
}
```

Đây là một *mẫu rút gọn*; `State`, `initialState` và `UserCommand` phải được định nghĩa theo nghiệp vụ. Đặc biệt, method ghi không nên chỉ là `setState(arbitrary)` công khai cho mọi component nếu như vậy phá bỏ các bất biến.

### API có hai kiểu đọc nên ghi rõ điều gì?

Một hợp đồng tốt giải thích:

1. **Giá trị khởi đầu** của Signal và behavior của Observable trước lần phát đầu.
2. Dữ liệu là **state hiện tại** hay mọi sự kiện theo thời gian.
3. Ai sở hữu **lifetime**: component, feature hay root.
4. Khi nào **request được kích hoạt**: tạo facade, gọi `load()`, hay subscriber đầu tiên.
5. Lỗi hiển thị qua **state** hay qua Observable error channel.
6. Completion có nghĩa gì, và làm sao **refresh/reset**.
7. Có cache hoặc multicast không, TTL/invalidation thế nào.
8. Có đảm bảo **một HTTP cho nhiều consumer** hay chỉ đảm bảo cùng state logic.

Không nên hứa hai giao diện phát notification đồng thời tới từng microtask. Nên hứa rằng sau khi trạng thái ổn định, chúng phản ánh **cùng một nội dung nghiệp vụ** theo lịch và vòng đời đã công bố.

## 10. Chú ý `requireSync`, `initialValue` và kết thúc luồng

Khi chuyển Observable sang Signal, Signal phải có giá trị khi đọc. Với nguồn chưa emit, `toSignal` cần giá trị khởi đầu hoặc chấp nhận `undefined`.

```ts
// HTTP thuong bat dong bo: khai bao trang thai ban dau.
readonly products = toSignal(api.loadProducts(), {
  initialValue: [] as Product[],
});

// Khong initialValue: kiểu thường bao gồm undefined
readonly maybeProducts = toSignal(api.loadProducts());

// requireSync chi khi nguon dam bao emit dong bo ngay khi subscribe.
readonly currentValue = toSignal(
  new BehaviorSubject<number>(0),
  { requireSync: true },
);
```

**Không đặt `requireSync: true` cho HTTP** hoặc nguồn phát bất đồng bộ không bảo đảm emit ngay. `requireSync` kiểm tra nguồn có emit đồng bộ lúc subscribe; vi phạm làm runtime báo lỗi. Nó không biến một Observable bất đồng bộ thành đồng bộ.

Nếu Observable nguồn **error**, Signal được tạo bằng `toSignal` có thể ném lỗi khi đọc. Nếu nguồn **complete**, Signal giữ giá trị cuối; việc đọc Signal không tự subscribe lại nguồn. Đối với API UI, một union state như `idle/loading/success/error` thường giúp cả hai consumer xử lý lỗi mà không làm hỏng luồng tìm kiếm.

`toObservable(signal)` không cung cấp giao thức complete/error theo cách một HTTP Observable có thể làm; nó mô tả các thay đổi state cho tới khi cơ chế theo dõi bị hủy. Nếu consumer cần biết **sự kiện đã lưu hoàn tất** hoặc **yêu cầu thất bại**, phải biểu diễn trạng thái tương ứng hoặc công khai một stream sự kiện phù hợp, không dựa vào việc Signal có thể complete.

## 11. Bẫy nhân đôi HTTP khi mở cả hai giao diện

### Bẫy A — hai pipeline riêng

```ts
// SAI: hai nguon HTTP doc lap.
readonly products = toSignal(
  this.api.list(),
  { initialValue: [] as Product[] },
);

readonly products$ = this.api.list();
// Consumer products$ subscribe => HTTP khac.
```

Cách sửa: dùng **cùng một Observable instance đã chia sẻ** hoặc một Signal chuẩn rồi `toObservable` từ Signal đó.

```ts
// Observable-first, chia se nguon:
private readonly source$ = this.api.list().pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);

readonly products$ = this.source$;
readonly products = toSignal(this.source$, {
  initialValue: [] as Product[],
});
```

Đây là ví dụ GET một lần. Cần thiết kế riêng khi có **refresh**, stale data, lỗi hoặc nhiều khóa truy vấn. `shareReplay` chỉ chia sẻ nếu các consumer dùng cùng `source$`; nếu tạo `source$` mới trong mỗi lời gọi `getProducts()` thì vẫn có thể bị HTTP trùng.

### Bẫy B — đọc Signal từ một pipeline và Observable từ pipeline khác

```ts
// SAI: hai state khac nguon va khac quy tac.
readonly state = toSignal(this.searchV1$);
readonly state$ = this.searchV2$;
```

Ngay cả khi cả hai cùng tới một endpoint, chúng có thể dùng debounce, cache, error hoặc request cancellation khác nhau. API có tên như nhau nhưng **ngữ nghĩa khác nhau** là lỗi hợp đồng nghiêm trọng hơn một vài dòng code lặp.

### Bẫy C — bridge trong getter

```ts
// Khong nen:
get products$() {
  return toObservable(this.products);
}
```

Mỗi lần getter chạy có thể tạo thêm conversion/effect, thậm chí không có injection context phù hợp. Tạo `readonly products$ = toObservable(this.products)` một lần khi service được khởi tạo.

### Bẫy D — đưa event qua Signal rồi đòi đủ mọi emission

```ts
const latestEvent = toSignal(events$, {
  initialValue: null as EventPayload | null,
});
const eventsAgain$ = toObservable(latestEvent);
```

Ở đây `eventsAgain$` **không nhất thiết phát lại mọi event ban đầu** nếu nhiều sự kiện đến trước khi Signal ổn định. Phù hợp để xem *sự kiện mới nhất*; không phù hợp để làm audit log hay xử lý từng message chính xác một lần.

## 12. Tính đồng nhất, scheduling và test

Hai giao diện có thể không cập nhật subscriber **trong cùng call stack**. Cần phân biệt:

- **Đúng dữ liệu:** Sau khi công việc đã ổn định, hai consumer cùng đại diện một state logic.
- **Đúng thời điểm:** Khi người dùng cập nhật liên tiếp, Observable có thể phát theo lịch khác Signal.
- **Đúng số emission:** Signal không phải nhật ký toàn bộ state transition; conversion có thể gộp những cập nhật đồng bộ gần nhau.

Ví dụ:

```ts
const counter = signal(0);
const counter$ = toObservable(counter);

counter.set(1);
counter.set(2);

// Doc counter() co gia tri 2.
// Khong tu dong ket luan subscriber counter$ phai nhan du [1, 2].
```

Khi test `toObservable`, sử dụng môi trường có injection context và cơ chế ổn định của Angular, chẳng hạn `TestBed`/`fixture.whenStable()` hoặc cách điều khiển effect phù hợp với phiên bản Angular dự án. Nếu test ngay sau `signal.set` rồi assert emission synchronous, test có thể fail dù logic đúng.

Ngược lại, trong mô hình **Observable-first với `BehaviorSubject` và `toSignal`**, emission đồng bộ từ `BehaviorSubject` và `of(loading)` thường cập nhật Signal ngay khi source subscribe/phát. Nhưng nếu thêm `debounceTime`, `observeOn` hoặc một HTTP bất đồng bộ, phải dùng thời gian ảo hoặc kiểm tra tại điểm hoàn thành phù hợp.

## 13. Kiểm thử HTTP không trùng giữa hai consumer

Test tối thiểu phải chứng minh **state có hai reader, nhưng một HTTP**. Chúng ta dùng `ProductSearchFacade` ở phần 6 và `HttpTestingController` để kiểm tra tại tầng Angular HTTP, không chỉ xem hai widget đều hiển thị dữ liệu.

```ts
// product-search.facade.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ProductApi } from './product.api';
import { ProductSearchFacade } from './product-search.facade';
import { SearchState } from './search-state';

describe('ProductSearchFacade - dual read API', () => {
  let facade: ProductSearchFacade;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        ProductApi,
        ProductSearchFacade,
      ],
    });

    facade = TestBed.inject(ProductSearchFacade);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('Signal va Observable dung chung mot HTTP', () => {
    const seen: SearchState[] = [];
    const sub = facade.state$.subscribe(state => seen.push(state));

    facade.setQuery('angular');
    expect(facade.loading()).toBeTrue();

    // Neu co hai HTTP trung URL thi expectOne se fail.
    const req = httpMock.expectOne(request =>
      request.url === '/api/products' &&
      request.params.get('q') === 'angular',
    );
    expect(req.request.method).toBe('GET');

    req.flush([{ id: 1, name: 'Signals' }]);

    expect(facade.state().kind).toBe('success');
    expect(facade.state().items).toEqual([
      { id: 1, name: 'Signals' },
    ]);
    expect(facade.count()).toBe(1);

    const last = seen[seen.length - 1];
    expect(last.kind).toBe('success');
    expect(last.items).toEqual(facade.state().items);

    sub.unsubscribe();
  });

  it('A bi huy khi B toi, ca hai reader thay B', () => {
    const seen: SearchState[] = [];
    const sub = facade.state$.subscribe(state => seen.push(state));

    facade.setQuery('an');
    const reqA = httpMock.expectOne(request =>
      request.url === '/api/products' &&
      request.params.get('q') === 'an',
    );

    facade.setQuery('angular');
    const reqB = httpMock.expectOne(request =>
      request.url === '/api/products' &&
      request.params.get('q') === 'angular',
    );

    expect(reqA.cancelled).toBeTrue();
    expect(reqB.cancelled).toBeFalse();
    expect(facade.state().kind).toBe('loading');
    expect(facade.state().query).toBe('angular');

    reqB.flush([{ id: 2, name: 'RxJS' }]);

    expect(facade.state().kind).toBe('success');
    expect(facade.state().query).toBe('angular');
    expect(facade.state().items).toEqual([
      { id: 2, name: 'RxJS' },
    ]);
    expect(seen[seen.length - 1]).toEqual(facade.state());

    sub.unsubscribe();
  });

  it('loi HTTP tro thanh error state, luong van tim tiep duoc', () => {
    const seen: SearchState[] = [];
    const sub = facade.state$.subscribe(state => seen.push(state));

    facade.setQuery('a');
    httpMock.expectOne(request =>
      request.url === '/api/products' &&
      request.params.get('q') === 'a',
    ).flush(
      { message: 'Server unavailable' },
      { status: 503, statusText: 'Service Unavailable' },
    );

    expect(facade.state().kind).toBe('error');
    expect(seen[seen.length - 1].kind).toBe('error');

    facade.setQuery('angular');
    httpMock.expectOne(request =>
      request.url === '/api/products' &&
      request.params.get('q') === 'angular',
    ).flush([{ id: 3, name: 'Retry works' }]);

    expect(facade.state().kind).toBe('success');
    expect(facade.count()).toBe(1);

    sub.unsubscribe();
  });

  it('query rong dua ca hai reader ve idle, khong tao HTTP', () => {
    const seen: SearchState[] = [];
    const sub = facade.state$.subscribe(state => seen.push(state));

    facade.setQuery('angular');
    httpMock.expectOne(request =>
      request.url === '/api/products' &&
      request.params.get('q') === 'angular',
    ).flush([{ id: 4, name: 'Product' }]);

    facade.setQuery('  ');
    expect(facade.state().kind).toBe('idle');
    expect(facade.count()).toBe(0);
    expect(seen[seen.length - 1].kind).toBe('idle');

    httpMock.expectNone(request => request.url === '/api/products');
    sub.unsubscribe();
  });
});
```

Những test này xác minh:

- `facade.state` và `facade.state$` được dùng **đồng thời**, không nhân đôi request.
- `switchMap` unsubscribe request A khi B tới trong mô hình không debounce của phần 6.
- Loading được biểu diễn bằng state của B, không bị `finalize` của A tắt sai.
- HTTP error được chuyển thành **error state**, không chấm dứt toàn bộ luồng query.
- Query rỗng có một behavior cụ thể và không phát thêm HTTP.

Test trên minh họa **hành vi của implementation đã chọn**, không áp dụng nguyên xi cho service có debounce hoặc refresh. Nếu service dùng `timer` hoặc `debounceTime`, phải điều khiển thời gian ảo và xác minh thời điểm cancel tương ứng.

## 14. Kiểm thử Signal-first và giới hạn emission

Với `CartState` ở phần 5, điều quan trọng nhất là test **giá trị cuối nhất quán** chứ không đếm số emission bằng số lần gọi `add`.

Test Signal đồng bộ:

```ts
import { TestBed } from '@angular/core/testing';
import { CartState } from './cart-state.service';

it('Signal doc ra tong duoc suy ra tu mot state chuan', () => {
  TestBed.configureTestingModule({
    providers: [CartState],
  });

  const cart = TestBed.inject(CartState);

  cart.add({
    productId: 'p1',
    quantity: 2,
    unitPrice: 15,
  });

  expect(cart.lines()).toEqual([
    { productId: 'p1', quantity: 2, unitPrice: 15 },
  ]);
  expect(cart.total()).toBe(30);

  cart.remove('p1');
  expect(cart.lines()).toEqual([]);
  expect(cart.total()).toBe(0);
});
```

Để kiểm tra `lines$` và `total$`, subscribe trong injection context của test, làm thay đổi bằng phương thức service, rồi **đợi Angular ổn định** trước khi assert giá trị Observable cuối. Không áp đặt số emission phải bằng số lần `add` — `toObservable` có thể gộp cập nhật liên tiếp trong cùng một pha ổn định.

Ví dụ skeleton:

```ts
import { TestBed } from '@angular/core/testing';
import { CartState } from './cart-state.service';

it('Observable doc cung gia tri hien hanh sau khi on dinh', async () => {
  TestBed.configureTestingModule({ providers: [CartState] });
  const cart = TestBed.inject(CartState);

  const seenTotals: number[] = [];
  const sub = cart.total$.subscribe(value => seenTotals.push(value));

  cart.add({ productId: 'p1', quantity: 1, unitPrice: 10 });
  cart.add({ productId: 'p2', quantity: 1, unitPrice: 20 });

  await TestBed.inject(ApplicationRef).whenStable();

  expect(cart.total()).toBe(30);
  expect(seenTotals[seenTotals.length - 1]).toBe(30);

  sub.unsubscribe();
});
```

Ở snippet test này, thêm `import { ApplicationRef } from '@angular/core'`. `whenStable()` kiểm tra ứng dụng ổn định theo Angular; trong một số cấu hình test cần dùng `fixture.whenStable()` hoặc cơ chế flush effect được hỗ trợ bởi đúng phiên bản. Điều cần giữ là **assert giá trị sau ổn định**, không giả định mọi notification từ `toObservable` đều đồng bộ.

## 15. Migration: thêm giao diện đọc thứ hai mà không phá API cũ

Một service cũ chỉ có Observable:

```ts
readonly profile$: Observable<Profile | null>;
```

Nếu một feature mới cần Signal, bạn có thể **thêm**:

```ts
readonly profile = toSignal(this.profile$, {
  initialValue: null,
});
```

Thực hiện ở **cùng service instance**. Đừng copy `profile$` sang một HTTP pipeline thứ hai. Đồng thời xem liệu `profile$` đã được chia sẻ đúng cách chưa; nếu nó trỏ trực tiếp đến HTTP cold và consumer cũ cũng subscribe, thêm `toSignal` sẽ tạo thêm subscription. Hãy bảo đảm `shareReplay` trên một Observable instance ở phạm vi phù hợp trước khi công khai hai reader.

Chiều ngược lại, một service mới chỉ có Signal:

```ts
private readonly _profile = signal<Profile | null>(null);
readonly profile = this._profile.asReadonly();

// Chỉ thêm khi consumer RxJS có nhu cầu thật:
readonly profile$ = toObservable(this.profile);
```

Phương thức update vẫn là nơi duy nhất gọi `_profile.set`.

### Lộ trình di trú gọn

1. **Khảo sát consumer hiện có**: có bao nhiêu `AsyncPipe`, `computed`, `toSignal` cục bộ, `subscribe` thủ công?
2. **Xác định nguồn chuẩn** và chính sách async: state nào có quyền ghi, HTTP có cache chưa, khi nào request được kích hoạt?
3. **Định nghĩa API mới**: `state`, `state$` và phương thức ghi tên rõ nghĩa. Tài liệu hóa giá trị khởi đầu/lifetime/error.
4. **Đặt một bridge ở service/feature boundary**, không ở từng component.
5. **Viết test hai reader cùng hoạt động**: số HTTP, state ổn định, A/B cancel, error rồi retry.
6. **Chuyển consumer từng phần**, không để hai đường ghi độc lập tồn tại lâu dài.
7. **Đo tác động thật**: Network, số subscription, thời điểm hiển thị, vòng đời và dữ liệu stale.
8. **Chỉ bỏ API cũ khi không còn consumer cần** và có kế hoạch tương thích ngược thích hợp.

Không cần đưa toàn bộ service sang Signal-first chỉ vì một component muốn đọc Signal. Đôi khi giữ Observable là nguồn chuẩn và thêm một `toSignal` duy nhất ở facade mang lại lợi ích lớn nhất với thay đổi nhỏ nhất.

## 16. Các trường hợp không nên công khai cả hai

**Luồng sự kiện nghiệp vụ:** `orderSubmitted$`, `auditEvents$` hoặc `websocketMessages$` mang ý nghĩa *mọi event*. Chuyển chúng sang Signal có thể làm mất thông tin về số lần hoặc thứ tự emission khi đọc lại dưới dạng state. Nếu cần “event mới nhất”, hãy đặt tên API khác như `latestMessage` thay vì ngầm đồng nhất với event stream.

**Luồng một lần có semantics hoàn tất:** Một thao tác upload hoặc job cần progress, error và completion. Nếu chỉ expose một Signal chứa phần trăm, consumer có thể mất ý nghĩa task đã complete hay bị cancel; cần mô hình state đầy đủ hoặc Observable có contract rõ.

**API nhỏ chỉ có một loại consumer:** Nếu mọi nơi đọc `isOpen()` trong template, thêm `isOpen$` chưa mang lại giá trị. Ngược lại, nếu toàn bộ logic dùng `combineLatest` và `switchMap` mà template có một `AsyncPipe`, thêm Signal không phải mục tiêu tự thân.

**Thư viện public nhiều phiên bản:** Mỗi giao diện công khai là cam kết tương thích. Chỉ thêm khi có use case ổn định và khả năng duy trì tài liệu/test.

## 17. Những lỗi thiết kế thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Hai `http.get` cho `state` và `state$` | Tạo hai nguồn bất đồng bộ khác nhau | Một shared pipeline + một bridge |
| Trả `WritableSignal` hoặc raw `Subject` | Consumer ghi state ngoài quy tắc nghiệp vụ | Trả `Signal` readonly/`Observable` và methods |
| Tạo `toSignal` trong getter | Có thể nhiều subscribe, lỗi injection context | Tạo một lần trong injection context |
| Tạo `toObservable` trong getter | Có thể nhiều effect/bridge | Tạo một field và chia sẻ |
| Dùng `requireSync` trên HTTP | HTTP không đảm bảo emit đồng bộ | Dùng `initialValue` hoặc xử lý `undefined` |
| Dùng `toObservable(signal)` làm audit event | Có thể không phát mọi trạng thái trung gian | Giữ event stream riêng |
| Dùng `shareReplay` không có cache policy | Có thể replay response HTTP cũ vô hạn theo lifetime | TTL/refresh/invalidation rõ |
| Đưa `catchError` ngoài `switchMap` tìm kiếm | Lỗi có thể kết thúc outer stream | Chuyển lỗi thành state trong inner |
| Provide facade hai lần | Hai state/service instance, có thể hai HTTP | Đặt đúng DI scope và chia sẻ instance |
| Chỉ test UI cuối cùng | Không phát hiện HTTP trùng hoặc cancel sai | Test `HttpTestingController` và timing |
| Hai reader có logic lọc khác nhau | API không còn tương đương | Một state nguồn, adapter chỉ đổi cách đọc |

## 18. Bài tập ứng dụng

Một nhóm đang phát triển màn hình giỏ hàng và màn hình tìm kiếm. Các tình huống dưới đây **độc lập**, không cộng dồn yêu cầu.

**Ca A — Giỏ hàng cục bộ.** State là `CartLine[]`, tổng tiền suy ra từ các dòng. Ba component Angular cùng một feature đọc tổng tiền, và một pipeline RxJS cần ghép tổng tiền với giá vận chuyển. Tất cả thao tác thêm/xóa do một facade xử lý.

**Ca B — Search API HTTP.** Hai widget dùng `AsyncPipe`, một component mới muốn `state()`. Mỗi `http.get` là cold. Khi query B thay A, chỉ kết quả B được hiển thị; lỗi HTTP không ngừng tính năng tìm kiếm.

**Ca C — Audit events.** Mỗi thao tác đặt hàng phát một event, mọi event phải được ghi nhận theo thứ tự, kể cả khi nhiều thao tác xảy ra nhanh trong một lượt đồng bộ.

**Ca D — Public library.** Một package Angular chỉ có Observable API, phần lớn consumer đã ổn định. Một nhóm muốn thêm Signal read API để làm giao diện mới, nhưng package phải hỗ trợ nhiều phiên bản Angular.

Trả lời cho từng ca:

1. Nguồn sự thật nên ở đâu?
2. Nên expose Signal, Observable hay cả hai? Vì sao?
3. Nếu cần bridge, đặt ở đâu và tạo bao nhiêu lần?
4. Test nào chứng minh thiết kế không tạo state trùng hoặc HTTP thừa?
5. Rủi ro về vòng đời, lịch emission hoặc tương thích là gì?

### Đáp án tự đối chiếu

**Ca A:** Signal-first ở một `CartState` scoped theo feature có cơ sở: `lines` và `total` là read-only Signals; thêm `total$ = toObservable(total)` một lần để consumer RxJS phối hợp. Các component dùng chung một service instance qua DI. Test snapshot hiện tại và giá trị cuối của `total$` sau ổn định.

**Ca B:** Observable-first với **một pipeline** `switchMap` và `shareReplay`, thêm `state = toSignal(state$, {initialValue: idle})` một lần. `catchError` ở inner, loading/error biểu diễn bằng state, không nhân đôi GET. Test hai `AsyncPipe`/một Signal cùng đọc, `expectOne` cho query, request A canceled khi B tới và B được hiển thị.

**Ca C:** Giữ Observable/event API hoặc một cơ chế ghi event bền vững; **không** dùng `toObservable(toSignal(events$))` để đảm bảo đủ từng event. Signal có thể biểu diễn `latestEvent` như projection phụ, nhưng không thay thế sự kiện gốc. Test danh sách event và thứ tự emission.

**Ca D:** Có thể cung cấp adapter Signal tùy chọn hoặc expose API Signal khi peer dependency/version thật sự hỗ trợ. Hạn chế breaking change, xem injection context và lifecycle, viết compatibility tests; **không ép mọi consumer đổi API** khi chưa có lợi ích cụ thể.

## 19. Checklist khi review một read API

- [ ] Nhu cầu được mô tả rõ: state hiện tại, event theo thời gian hay cả hai.
- [ ] Có đúng **một source of truth** và nơi cập nhật được kiểm soát.
- [ ] `WritableSignal`, `Subject` và internal state không được lộ quyền ghi tùy tiện.
- [ ] `state` và `state$` phản ánh cùng nội dung nghiệp vụ theo contract.
- [ ] Bridge `toSignal`/`toObservable` được tạo **một lần** trong injection context phù hợp.
- [ ] Không gọi hai HTTP cold độc lập chỉ để cung cấp hai reader.
- [ ] Nếu đa consumer, nguồn cold đã được chia sẻ ở **đúng một Observable instance**.
- [ ] Đã quyết định initial value, loading/error, completion và refresh.
- [ ] Tài liệu API nói rõ Signal là snapshot, Observable có ngữ nghĩa emission/scheduling riêng.
- [ ] Không dùng Signal conversion như event log cần bảo toàn mọi emission.
- [ ] DI scope và cleanup phù hợp với vòng đời component/feature/session.
- [ ] Có test hai reader, số HTTP, request cancellation và hồi phục sau error.
- [ ] Cache, refCount, retry và invalidation đã được xác định theo nghiệp vụ.
- [ ] API public chỉ rộng tới mức consumer thật sự cần; các thay đổi có kế hoạch tương thích.

## Kết luận

Một Angular service có thể công khai **Signal**, **Observable**, hoặc **hai giao diện đọc** mà vẫn giữ kiến trúc rõ ràng. Khi state đồng bộ là trung tâm, **Signal-first** với `toObservable` là lựa chọn tự nhiên. Khi luồng bất đồng bộ có HTTP, debounce, cancellation và error handling là trung tâm, **Observable-first** với một `toSignal` được tạo đúng chỗ thường dễ kiểm soát hơn.

Điều quyết định chất lượng không phải số lượng API, mà là **một nguồn sự thật, một đường quyền ghi, một pipeline side effect được chia sẻ đúng phạm vi và một hợp đồng đọc có thể kiểm thử**. Nếu hai giao diện thực sự giúp các consumer dùng RxJS và Signals phối hợp hoặc hỗ trợ migration, hãy cung cấp cả hai; nếu không, chỉ công khai một giao diện đơn giản, ổn định và đủ nhu cầu.

**Tài liệu tham khảo chính thức:**

- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [Angular — Dependency injection](https://angular.dev/guide/di)
- [RxJS — shareReplay](https://rxjs.dev/api/operators/shareReplay)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)

