# Tránh subscription bị tạo lại trong getter hoặc chu kỳ render

Một màn hình Angular hiển thị danh sách thiết bị cho thuê bằng `AsyncPipe`. Lập trình viên viết getter `get listings$()` trả về `http.get(...).pipe(shareReplay(...))` vì trông ngắn gọn. Nhưng chỉ cần Angular kiểm tra giao diện nhiều lần, getter có thể tạo **nhiều đối tượng Observable khác nhau**. `AsyncPipe` phát hiện tham chiếu Observable đổi, hủy đăng ký nguồn cũ và đăng ký lại nguồn mới. Hậu quả là HTTP bị gọi lại hoặc hủy rồi gửi tiếp, trạng thái `loading` nhấp nháy, hay dữ liệu đến lúc có lúc không.

Bài học thuộc chương **Vòng đời đăng ký** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Nội dung dưới đây giải thích một nguyên tắc quan trọng: **ổn định danh tính của luồng trong lúc render và chỉ tạo subscription ở nơi có vòng đời quản lý được**.

Ví dụ áp dụng TypeScript ở chế độ `strict`, RxJS 7 và cú pháp Angular hiện đại. Một getter đồng bộ thuần trả giá trị hoặc trả **cùng tham chiếu Observable** không mặc nhiên là lỗi; vấn đề xuất hiện khi getter, phương thức gọi từ template hay chu kỳ render **tạo lại pipeline/subscription hoặc thực hiện tác dụng phụ**.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **định nghĩa Observable**, **đăng ký (subscribe)**, **hủy đăng ký (unsubscribe)** và **thực thi nguồn**.
2. Giải thích tại sao `get data$() { return ...pipe(...) }` trong template có thể khiến `AsyncPipe` hủy/đăng ký lại.
3. Sửa getter tạo pipeline thành **thuộc tính Observable ổn định**, đồng thời biết khi nào một getter chỉ trả cùng tham chiếu là an toàn.
4. Hiểu vì sao `shareReplay` đặt **bên trong getter tạo Observable mới** không giải quyết được việc tạo nhiều nguồn.
5. Dùng `AsyncPipe`, `toSignal` và `takeUntilDestroyed` đúng vòng đời; tránh `subscribe()` trong getter, `ngDoCheck`, hàm render hoặc `computed`.
6. Cân nhắc các tình huống hợp lệ của nhiều subscription, bao gồm nhiều người đọc một nguồn lạnh hoặc nhiều hành động lưu độc lập.
7. Kiểm thử số lần subscribe, số HTTP request và việc cleanup khi component bị phá hủy.

## 2. Ba tầng cần phân biệt: Observable, Subscription và nguồn thực thi

Đoạn mã `const data$ = http.get('/api/data')` **tạo một Observable**, nhưng `HttpClient` thường chưa gửi HTTP cho tới khi có người đăng ký. Mỗi `subscribe()` vào một Observable lạnh như `HttpClient.get()` có thể tạo **một lần thực thi nguồn mới**. Đối tượng `Subscription` là tay nắm để ngắt việc quan sát và gọi cơ chế teardown của nguồn.

```ts
import { defer, of } from 'rxjs';

let executions = 0;

const cold$ = defer(() => {
  executions++;
  return of('dữ liệu');
});

// Cùng một đối tượng Observable:
const first = cold$.subscribe(console.log);
const second = cold$.subscribe(console.log);

console.log(executions); // 2 lần thực thi nguồn.

first.unsubscribe();
second.unsubscribe();
```

Ở ví dụ này, `of` hoàn tất đồng bộ nên hai subscription đã kết thúc trước khi gọi `unsubscribe()`. Hai lệnh hủy sau đó không gây hại nhưng không cần thiết cho nguồn đã hoàn tất.

**Ba kết luận phải được giữ riêng:**

- **Tạo Observable mới** chưa chắc đã tạo subscription ngay. Một pipeline `source$.pipe(...)` thông thường chỉ tạo mô tả luồng.
- **Subscribe thêm vào một Observable lạnh** có thể làm nguồn chạy thêm, dù tham chiếu Observable không đổi.
- **Subscribe thêm vào một Observable đã multicast** bằng `share` hoặc `shareReplay` có thể dùng chung một subscription tới upstream, tùy thời điểm kết nối và chính sách cache.

Trong Angular, vấn đề thường xuất hiện khi **việc render liên tục tạo Observable mới, sau đó `AsyncPipe` tự tạo subscription mới**. Sự kết hợp này có thể khiến nguồn lạnh bị chạy lại, dù code không có câu lệnh `subscribe()` tường minh.

### Vòng đời của một subscription

```mermaid
flowchart LR
  A[Định nghĩa Observable] --> B[subscribe]
  B --> C[Nhận next]
  C --> C
  C --> D{Kết thúc?}
  D -->|complete hoặc error| E[Teardown]
  D -->|unsubscribe| E
  D -->|chưa| C
```

Sơ đồ là mô hình khái niệm: nguồn có thể phát không giá trị nào rồi kết thúc, cũng có thể tồn tại vô hạn. `unsubscribe` là hành động của người tiêu thụ; nó **không phải** thông báo `complete` và không bảo đảm công việc ở máy chủ được hoàn tác.

## 3. Getter có thể được Angular gọi nhiều lần

Trong template, Angular có thể đánh giá lại biểu thức khi chạy **change detection**. Số lần đánh giá phụ thuộc cơ chế phát hiện thay đổi, sự kiện, Signal, `AsyncPipe`, cấu trúc view và phiên bản Angular. **Không nên thiết kế logic dựa trên giả định getter chỉ chạy một lần khi component được tạo.**

Ví dụ nguy hiểm:

```ts
import { AsyncPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { Component, inject } from '@angular/core';
import { Observable, shareReplay } from 'rxjs';

@Component({
  selector: 'app-unsteady-counter',
  standalone: true,
  imports: [AsyncPipe],
  template: '<p>{{ count$ | async }}</p>',
})
export class UnsteadyCounterComponent {
  private readonly http = inject(HttpClient);

  get count$(): Observable<number> {
    return this.http.get<number>('/api/listings/count').pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );
  }
}
```

Mỗi lần template đánh giá `count$`, getter tạo một đối tượng `http.get(...)` cùng pipeline `shareReplay(...)` **mới**. `AsyncPipe` kiểm tra đối tượng đầu vào. Khi nguồn khác tham chiếu nguồn đang giữ, nó:

1. Hủy subscription tới Observable cũ (nếu còn hoạt động).
2. Đăng ký vào Observable mới.
3. Cập nhật giá trị hiển thị theo nguồn mới nhất.

Nếu HTTP cũ chưa hoàn tất, Angular `HttpClient` thường hủy request ở phía client khi subscription bị ngắt; nguồn mới bắt đầu request mới. Nếu HTTP cũ đã hoàn tất, getter vẫn tạo một Observable/cache hoàn toàn mới để người dùng đăng ký lần nữa.

**`shareReplay` không sửa được lỗi trên**, vì nó đang được tạo **bên trong getter**; mỗi lần gọi có một bộ đệm riêng, không dùng chung với lần gọi trước.

Đây là lỗi **tham chiếu Observable không ổn định** chứ không phải Angular “tự ý subscribe vô hạn”. `AsyncPipe` đang làm đúng trách nhiệm của nó khi biểu thức đầu vào thay đổi.

## 4. Sửa bằng thuộc tính Observable chỉ khởi tạo một lần

Nếu URL và điều kiện tải không đổi trong vòng đời instance component, tạo pipeline ở **thuộc tính**:

```ts
import { AsyncPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { Component, inject } from '@angular/core';
import { shareReplay } from 'rxjs';

@Component({
  selector: 'app-steady-counter',
  standalone: true,
  imports: [AsyncPipe],
  template: '<p>{{ count$ | async }}</p>',
})
export class SteadyCounterComponent {
  private readonly http = inject(HttpClient);

  readonly count$ = this.http.get<number>('/api/listings/count').pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

`count$` được tạo khi instance component được khởi tạo; `AsyncPipe` luôn nhận **cùng tham chiếu** qua các lần change detection bình thường. Angular không cần unsubscribe/resubscribe chỉ vì render lại.

Nếu dữ liệu được nhiều component dùng chung, đặt thuộc tính tại một service được inject với **phạm vi provider thích hợp**:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { shareReplay } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class ListingCatalogService {
  private readonly http = inject(HttpClient);

  readonly listings$ = this.http.get<readonly Listing[]>('/api/listings').pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}

interface Listing {
  readonly id: string;
  readonly title: string;
  readonly pricePerDayVnd: number;
}
```

Hai component cùng inject **cùng instance service** có thể cùng dùng `listings$`. Một Observable lạnh ổn định **không tự chia sẻ** một lần thực thi giữa hai subscriber; chính `shareReplay` cung cấp khả năng chia sẻ upstream và phát lại giá trị đã cache cho người đến muộn.

**Lưu ý:** `shareReplay({ bufferSize: 1, refCount: true })` không tự làm mới dữ liệu khi backend thay đổi. Sau khi một nguồn HTTP đã hoàn tất thành công, kết quả đã cache vẫn có thể được phát lại cho subscriber đến sau. Với nguồn dài hạn chưa hoàn tất, `refCount: true` giúp ngắt upstream khi không còn subscriber. Cần cơ chế **refresh/invalidation** riêng khi dữ liệu phải cập nhật.

### Getter trả cùng tham chiếu có an toàn không?

Có. Vấn đề không nằm ở từ khóa `get` mà ở **hành vi mỗi lần gọi**.

```ts
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

@Injectable({ providedIn: 'root' })
class SafeGetterExample {
  private readonly api = inject(ListingApiService);
  private readonly source$ = this.api.load();

  get data$(): Observable<readonly Listing[]> {
    return this.source$; // Luôn cùng tham chiếu.
  }
}
```

Ở ví dụ này, giả sử `ListingApiService` là service được cung cấp trong Angular DI và phương thức `load()` trả `Observable<readonly Listing[]>`. `SafeGetterExample` cũng là service được Angular khởi tạo trong injection context. Getter không tạo Observable mới, không subscribe và không thực hiện tác dụng phụ; về mặt danh tính đầu vào của `AsyncPipe`, nó ổn định. Dù vậy, thuộc tính `readonly data$` trực tiếp thường rõ ràng hơn khi không có lý do cần getter.

## 5. Đừng gọi `subscribe()` trong getter hoặc phương thức của template

Một lỗi nghiêm trọng hơn là **tạo subscription bên trong biểu thức có thể chạy nhiều lần**:

```ts
// KHÔNG làm như sau:
get selectedCount(): number {
  this.catalog.listings$.subscribe(items => {
    this.count = items.length;
  });

  return this.count;
}
```

Nếu template đọc `{{ selectedCount }}`, mỗi lần getter chạy lại tạo thêm subscription. Với nguồn không hoàn tất như `Subject`, `valueChanges` hay WebSocket, các subscription cũ có thể tiếp tục sống tới khi nguồn hoặc component thực sự được dọn. Với HTTP hữu hạn, không nhất thiết gây **rò rỉ vĩnh viễn**, nhưng vẫn có thể tạo nhiều request, callback trùng và race condition.

Không nên làm tương tự trong:

- Hàm trả dữ liệu gọi từ template, ví dụ `{{ loadTotal() }}`, nếu hàm tự gọi HTTP hoặc subscribe.
- Getter `@Input` có tác dụng phụ, phương thức `ngDoCheck` hoặc logic lặp lại theo một chu kỳ render.
- Hàm `computed(() => ...)` của Signals, nếu bên trong tạo subscription thay vì chỉ tính toán giá trị dẫn xuất.
- Hàm chuyển đổi Observable sang Signal được gọi mỗi khi cần render, thay vì khởi tạo bridge một lần.

Getter đồng bộ **thuần** vẫn hoàn toàn hợp lệ:

```ts
get selectedCount(): number {
  return this.visibleItems.length; // Không subscribe, không ghi state.
}
```

Nếu phép tính tốn công và phụ thuộc Signals, `computed` có thể memoize giá trị dẫn xuất theo dependency; nhưng **không** dùng `computed` làm nơi đăng ký HTTP.

### Kết quả đồng bộ nên xuất phát từ state

Thay vì `subscribe()` trong getter:

```ts
// Định nghĩa một lần:
readonly count$ = this.catalog.listings$.pipe(
  map(items => items.length),
);

// Template: {{ count$ | async }}
```

Trong lớp này, `catalog` là một service được inject đã có `listings$` ổn định và `map` được import từ `rxjs`. Nếu nhiều nơi cùng tiêu thụ `count$`, cân nhắc chia sẻ nguồn tại service hoặc tầng state thay vì tạo nhiều subscription độc lập không cần thiết.

## 6. `AsyncPipe` quản lý đăng ký thế nào?

`AsyncPipe` có hai nhiệm vụ chính: **theo dõi Observable/Promise** để nhận giá trị mới và **tự hủy đăng ký** khi view bị phá hủy hoặc khi biểu thức đưa vào pipe đổi sang một Observable khác.

| Tình huống | `AsyncPipe` làm gì? | Ý nghĩa |
|---|---|---|
| View được tạo lần đầu, đầu vào là Observable | Subscribe vào Observable đó | Bắt đầu nguồn lạnh nếu có |
| Change detection chạy lại, **cùng tham chiếu Observable** | Giữ subscription hiện tại | Không tạo thêm nguồn chỉ vì đánh giá lại |
| Đầu vào đổi sang **Observable mới** | Unsubscribe nguồn cũ, subscribe nguồn mới | Có thể hủy rồi tạo lại HTTP |
| View bị phá hủy do `@if`, điều hướng hoặc component bị loại | Unsubscribe | Teardown theo vòng đời view |
| Observable phát `complete` | Subscription kết thúc | `AsyncPipe` giữ giá trị đã nhận trong view cho tới khi view/đầu vào thay đổi |
| Observable phát `error` chưa xử lý | Subscription kết thúc và lỗi được báo theo cơ chế xử lý lỗi | Cần catch ở đúng cấp để UI còn sống |

Đặc biệt, một expression như:

```html
@if (facade.listings$ | async; as listings) {
  <p>Tổng số tin: {{ listings.length }}</p>
  @for (item of listings; track item.id) {
    <article>{{ item.title }}</article>
  }
}
```

chỉ tạo **một lần dùng `AsyncPipe` trong view này** và sử dụng biến `listings` trong các phần còn lại. Cách này thường tốt hơn viết `facade.listings$ | async` ở nhiều vị trí khi không cần nhiều subscription. Một số nguồn lạnh nếu được nhiều `AsyncPipe` đăng ký độc lập sẽ thực thi nhiều lần ngay cả khi Observable cùng tham chiếu.

Nếu template có nhiều component con cùng cần dữ liệu, nên cung cấp một facade/store chung có luồng chia sẻ thích hợp. Không thể kỳ vọng `AsyncPipe` ở các component khác nhau tự gộp các subscription thành một.

### `@if` có thể tạo lại view dù Observable ổn định

Nếu một nhánh UI bị loại rồi được tạo lại, `AsyncPipe` tương ứng sẽ subscribe lại vào nguồn. Đây là hành vi bình thường. Với HTTP chưa hoàn tất và `shareReplay({ refCount: true })`, ngắt subscriber cuối cùng có thể hủy request; khi view mới xuất hiện, nguồn có thể gọi lại. Với HTTP đã hoàn tất và cache được giữ, subscriber mới có thể nhận cache.

Vì vậy, cần phân biệt:

- **Lỗi getter**: tạo Observable mới theo mỗi lượt render dù view không bị phá hủy.
- **Vòng đời view**: tạo/hủy view có chủ đích làm subscription vào cùng Observable thay đổi.
- **Vòng đời cache**: kết nối và bộ đệm ở upstream có tồn tại qua giai đoạn không còn subscriber hay không.

## 7. Ví dụ Angular đầy đủ: luồng tìm kiếm ổn định, dữ liệu không bị tải lặp

Giả sử màn hình tra cứu thiết bị thuê cần `idle`, `loading`, `success` và `failure`. Mỗi lần gõ một truy vấn mới có ý nghĩa, facade gọi HTTP; khi truy vấn đổi trong lúc request đang chạy, `switchMap` ngắt subscription cũ. Quan trọng: **toàn bộ pipeline được tạo một lần trên thuộc tính `state$`**, không dựng lại từ getter ở template.

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl } from '@angular/forms';
import {
  Observable, catchError, concat, distinctUntilChanged, map,
  of, shareReplay, startWith, switchMap,
} from 'rxjs';

export interface Listing {
  readonly id: string;
  readonly title: string;
  readonly pricePerDayVnd: number;
}

export type SearchState =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly query: string }
  | {
      readonly kind: 'success';
      readonly query: string;
      readonly items: readonly Listing[];
    }
  | {
      readonly kind: 'failure';
      readonly query: string;
      readonly message: string;
    };

@Injectable({ providedIn: 'root' })
export class ListingSearchFacade {
  private readonly http = inject(HttpClient);

  readonly queryControl = new FormControl('', { nonNullable: true });

  // Khởi tạo đúng một lần cho mỗi instance facade.
  readonly state$: Observable<SearchState> = this.queryControl.valueChanges.pipe(
    startWith(this.queryControl.value),
    map(value => value.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (query === '') {
        return of<SearchState>({ kind: 'idle' });
      }

      const response$: Observable<SearchState> = this.http
        .get<readonly Listing[]>('/api/listings', {
          params: { q: query },
        })
        .pipe(
          map((items): SearchState => ({
            kind: 'success',
            query,
            items,
          })),
          catchError(() => of<SearchState>({
            kind: 'failure',
            query,
            message: 'Không thể tải danh sách. Hãy thử lại.',
          })),
        );

      return concat(
        of<SearchState>({ kind: 'loading', query }),
        response$,
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

Trong facade này:

1. `valueChanges` là luồng dài hạn; bản thân định nghĩa `state$` chưa tạo subscription.
2. `startWith` phát giá trị form ban đầu cho mỗi **lần subscription upstream**; với chuỗi rỗng, state ban đầu là `idle`.
3. `distinctUntilChanged` tránh xử lý lại chuỗi được chuẩn hóa nhưng trùng liên tiếp.
4. `switchMap` chuyển sang HTTP theo query; `catchError` **bên trong inner** biến lỗi một request thành state `failure` để lần gõ sau vẫn hoạt động.
5. `shareReplay` ở cuối giúp các subscriber cùng đọc **một instance `state$`** chia sẻ pipeline và nhận state gần nhất.

**Ghi chú về HTTP:** `HttpClient.get<readonly Listing[]>` chỉ khai báo kiểu TypeScript; nó không xác thực JSON lúc chạy. Với API không đáng tin, có thể lấy `unknown` và parse/validate trước khi tạo state `success`.

Template chỉ đọc thuộc tính ổn định:

```ts
import { Component, inject } from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { ReactiveFormsModule } from '@angular/forms';

@Component({
  selector: 'app-listing-search',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  templateUrl: './listing-search.component.html',
})
export class ListingSearchComponent {
  readonly facade = inject(ListingSearchFacade);
}
```

```html
<input
  type="search"
  aria-label="Tìm tin cho thuê"
  [formControl]="facade.queryControl"
/>

@if (facade.state$ | async; as state) {
  @if (state.kind === 'idle') {
    <p>Nhập từ khóa để bắt đầu.</p>
  } @else if (state.kind === 'loading') {
    <p role="status">Đang tìm: {{ state.query }}</p>
  } @else if (state.kind === 'failure') {
    <p role="alert">{{ state.message }}</p>
  } @else if (state.kind === 'success') {
    @if (state.items.length === 0) {
      <p>Không có tin phù hợp.</p>
    } @else {
      @for (item of state.items; track item.id) {
        <article>{{ item.title }} — {{ item.pricePerDayVnd }} VND/ngày</article>
      }
    }
  }
}
```

Change detection có thể đánh giá lại `facade.state$` nhiều lần, nhưng luôn nhận **cùng Observable** vì đây là thuộc tính, nên `AsyncPipe` không tự resubscribe chỉ vì render lại. HTTP mới xảy ra khi **query thay đổi thực sự**, khi subscriber upstream được tạo lại theo vòng đời hoặc khi logic ứng dụng có trigger tải mới.

## 8. Nếu ID, bộ lọc hoặc input thay đổi thì sao?

Không nên “sửa” lỗi getter bằng cách tạo pipeline một lần nhưng **đóng cứng ID ban đầu**, nếu ID còn thay đổi trong vòng đời component.

Ví dụ không phù hợp:

```ts
// Giả sử initialId có thể được thay đổi từ bên ngoài sau khi khởi tạo.
readonly details$ = this.api.loadDetails(this.initialId);
// Biểu thức chỉ nhìn thấy ID tại lúc tạo details$.
```

Thay vào đó, giữ một **luồng đầu vào ổn định** và để các giá trị đi qua nó:

```ts
import { Component, inject, input } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, switchMap, shareReplay } from 'rxjs';

@Component({
  standalone: true,
  selector: 'app-listing-details',
  template: '...',
})
export class ListingDetailsComponent {
  private readonly api = inject(ListingApiService);

  readonly listingId = input.required<string>();
  private readonly listingId$ = toObservable(this.listingId);

  readonly details$ = this.listingId$.pipe(
    distinctUntilChanged(),
    switchMap(id => this.api.loadDetails(id)),
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

Trong ví dụ này `ListingApiService` là service Angular có `loadDetails(id: string): Observable<ListingDetail>`. `toObservable` biến Signal input thành Observable, nhưng bridge được **tạo một lần** ở thuộc tính. Khi giá trị input thay đổi, luồng bên trong phát sự kiện theo cơ chế ổn định của Signals; `switchMap` điều phối subscription của request mới nhất. Không gọi `toObservable(this.listingId)` trong getter hay trong template để tạo nhiều bridge.

**Lưu ý về thời điểm:** `toObservable` phản ánh các giá trị Signal sau cơ chế ổn định/thông báo của Angular; nhiều thay đổi đồng bộ có thể được gộp thành giá trị ổn định mới nhất. Nếu ứng dụng cần ghi nhận **từng sự kiện** nhập độc lập, phải dùng luồng sự kiện tương ứng thay vì cho rằng bridge Signal luôn phát từng lệnh trung gian.

Nếu ứng dụng chưa dùng Signal input, có thể dùng `@Input` với `Subject` hoặc điều phối `ngOnChanges` qua một nguồn duy nhất. Cách nào cũng cần tránh mỗi thay đổi tạo thêm subscription HTTP tồn tại song song ngoài sự kiểm soát.

### Phản ví dụ: subscribe mỗi lần `ngOnChanges`

```ts
// Không nên làm thế này với request đang có thể chồng lấn:
ngOnChanges(): void {
  this.api.loadDetails(this.listingId).subscribe(value => {
    this.details = value;
  });
}
```

Mỗi lần input thay đổi tạo subscription mới. Với HTTP hữu hạn, từng subscription thường tự hoàn tất nên đây không nhất thiết là rò rỉ vĩnh viễn, nhưng phản hồi cũ có thể đến sau và ghi đè dữ liệu mới. `takeUntilDestroyed` chỉ dọn khi component bị phá hủy; nó **không tự hủy request A ngay lúc ID đổi sang B**. Nếu nghiệp vụ chỉ cần ID mới nhất, hãy dùng `switchMap` trên luồng ID.

## 9. `toSignal` cũng có subscription: tạo một lần, không gọi trong getter

`toSignal` từ `@angular/core/rxjs-interop` subscribe vào Observable **ngay khi được gọi**, sau đó cung cấp một Signal để Angular đọc đồng bộ. Mặc định, Angular dùng injection context để quản lý việc dọn subscription theo vòng đời.

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  standalone: true,
  selector: 'app-listings-signal',
  template: '<p>{{ state().kind }}</p>',
})
export class ListingsSignalComponent {
  private readonly facade = inject(ListingSearchFacade);
  private readonly initialState: SearchState = { kind: 'idle' };

  readonly state = toSignal(this.facade.state$, {
    initialValue: this.initialState,
  });
}
```

`state()` có kiểu `SearchState` ngay từ đầu nhờ `initialValue`, không phải `SearchState | undefined`. Mỗi lần template gọi `state()` chỉ **đọc Signal hiện tại**; nó không tạo subscription mới. Chỉ một subscription được tạo ở lúc khởi tạo trường `state`.

Không nên:

```ts
// Không dùng:
get state() {
  return toSignal(this.facade.state$, {
    initialValue: { kind: 'idle' } as SearchState,
  });
}
```

Getter này có thể chạy ngoài injection context và gây lỗi runtime; nếu vô tình chạy trong context hợp lệ nhiều lần, nó vẫn tạo **nhiều subscription/Signal mới**, không phải chỉ đọc state. `toSignal` phải được gọi một lần cho mỗi nguồn ở scope thích hợp. Khi nhiều nơi cần state, hãy dùng cùng một Signal hoặc một Observable được chia sẻ, tùy kiến trúc.

`requireSync: true` của `toSignal` chỉ nên dùng khi nguồn **bảo đảm phát đồng bộ khi subscribe**; không mặc định đặt cho HTTP hoặc nguồn bất đồng bộ. Với các nguồn như `HttpClient`, dùng `initialValue` hoặc chấp nhận trạng thái có `undefined` trước emission đầu.

### `computed` không phải nơi đăng ký Observable

```ts
import { computed, signal } from '@angular/core';

const items = signal<readonly Listing[]>([]);
const count = computed(() => items().length);
```

`computed` là phép tính **thuần** từ các Signal, có thể được cache và tính lại theo dependency. Nếu trong `computed` gọi `subscribe()` hoặc `toSignal()` để tạo thêm nguồn, mỗi lần recompute có thể tạo tài nguyên không được quản lý đúng mục tiêu. Hãy chuyển Observable thành Signal **một lần** ở ranh giới, rồi dùng `computed` để tạo các giá trị dẫn xuất.

## 10. Khi bắt buộc phải subscribe thủ công: quản lý vòng đời rõ ràng

`AsyncPipe` hoặc `toSignal` thường là lựa chọn gọn cho dữ liệu hiển thị. Nhưng một số luồng cần tác dụng phụ như gửi thông báo, cập nhật API không liên quan trực tiếp tới template hoặc tích hợp thư viện khác. Khi đó `subscribe()` thủ công có thể hợp lệ, miễn là subscription được **tạo ở vị trí có chủ đích** và được dọn đúng vòng đời.

```ts
import { Component, DestroyRef, OnInit, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-notification-listener',
  standalone: true,
  template: '<p>Đang lắng nghe thông báo.</p>',
})
export class NotificationListenerComponent implements OnInit {
  private readonly notifications = inject(NotificationService);
  private readonly destroyRef = inject(DestroyRef);

  ngOnInit(): void {
    this.notifications.messages$.pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(message => {
      console.log('Thông báo:', message);
    });
  }
}
```

Trong ví dụ, `NotificationService.messages$` là `Observable<string>` dài hạn được service cung cấp. `DestroyRef` được lấy ở **field initializer** là injection context; khi gọi `takeUntilDestroyed` trong `ngOnInit`, ta truyền rõ `this.destroyRef`. Điều này quan trọng vì `ngOnInit` thông thường **không phải injection context** để gọi `takeUntilDestroyed()` không tham số.

Không nên:

```ts
ngOnInit(): void {
  // Dễ lỗi vì thiếu injection context khi lấy DestroyRef ngầm:
  this.notifications.messages$.pipe(
    takeUntilDestroyed(),
  ).subscribe();
}
```

Ngoài ra, không lặp `ngOnInit` hoặc đăng ký mới trong `ngDoCheck` để “đảm bảo đã theo dõi”. Các lifecycle hook phục vụ các mục đích khác nhau, và subscription cần được gắn với thời điểm/ngữ nghĩa mong muốn.

**Giới hạn cần hiểu:** `takeUntilDestroyed` dọn các subscription khi component bị phá hủy; nó **không tự ngắt một request cũ khi điều kiện thay đổi trong lúc component còn sống**. Kết hợp `switchMap` hoặc một phương thức hủy phù hợp nếu phải thay tác vụ đang chạy.

## 11. Khi nào dùng `shareReplay`, khi nào không?

Việc giữ tham chiếu Observable ổn định và việc chia sẻ thực thi nguồn là **hai quyết định khác nhau**.

| Cấu trúc | Danh tính đầu vào ổn định? | Nhiều subscriber có thể làm nguồn chạy nhiều lần? |
|---|---|---|
| `get data$() { return http.get(url) }` | Không | Có; mỗi lần getter có nguồn riêng |
| `readonly data$ = http.get(url)` | Có | Có, vì HTTP lạnh |
| `readonly data$ = http.get(url).pipe(shareReplay(...))` | Có | Khi subscription chồng lấn, thường cùng một nguồn |
| Getter trả `this.data$` được khởi tạo sẵn | Có | Phụ thuộc pipeline được lưu trong `data$` |
| Getter gọi `http.get(...).pipe(shareReplay(...))` | Không | Có; mỗi lần getter là một cache riêng |
| `readonly state = toSignal(data$, ... )` | Signal ổn định | Một subscription `toSignal` cho mỗi lần khởi tạo trường |

`shareReplay({ bufferSize: 1, refCount: true })` thường hữu ích khi nhiều view cùng đọc một nguồn HTTP hoặc state. Nó không phải công cụ chữa mọi dạng rò rỉ:

- Nếu đặt ở trong getter tạo Observable mới, không có đối tượng chia sẻ chung.
- Nếu đặt `shareReplay(1)` trên nguồn vô hạn mà để `refCount` mặc định `false`, upstream có thể tiếp tục hoạt động sau khi các view đã unsubscribe.
- Với `refCount: true`, subscriber cuối rời đi trước khi một HTTP hoàn tất có thể hủy request; lần subscribe sau chạy lại nguồn.
- Sau khi HTTP hoàn tất thành công, `shareReplay` thường vẫn giữ kết quả/cache để phát lại cho người đến muộn, dù `refCount: true`. Nếu cần tự làm mới, phải thiết kế trigger hoặc invalidation.
- Nếu lỗi được `catchError` biến thành giá trị `failure` và nguồn hữu hạn hoàn tất, giá trị failure có thể bị cache như một giá trị khác. Cần cân nhắc chính sách retry và refresh.

Với **một** subscriber và không cần phát lại, giữ một Observable thuộc tính ổn định là đủ để sửa lỗi getter; không nhất thiết thêm `shareReplay` vào mọi luồng.

## 12. NgRx Store: selector cũng nên có danh tính hợp lý

NgRx Store đã là nơi quản lý trạng thái ứng dụng. `store.select(...)` trả Observable cho selector; việc gọi lại `store.select(...)` trong getter có thể tạo một đối tượng Observable wrapper mới mỗi lần, khiến `AsyncPipe` unsubscribe/resubscribe. Điều đó **không đồng nghĩa** mỗi lần sẽ tạo HTTP request, vì Store không phải HTTP lạnh, nhưng vẫn làm churn subscription và có thể làm mất lợi ích memoization ở các selector được tạo lại.

```ts
import { Component, inject } from '@angular/core';
import { Store, createSelector } from '@ngrx/store';

// Tên selector nền được import từ store của ứng dụng:
const selectSearchVm = createSelector(
  selectListings,
  selectSearchStatus,
  (items, status) => ({ items, status }),
);

@Component({
  selector: 'app-ngrx-listings',
  standalone: true,
  template: '...',
})
export class NgRxListingsComponent {
  private readonly store = inject(Store);

  readonly vm$ = this.store.select(selectSearchVm);
  readonly vm = this.store.selectSignal(selectSearchVm);
}
```

Trong ví dụ, `selectListings` và `selectSearchStatus` là selector có kiểu được định nghĩa ở store của ứng dụng. `selectSearchVm` tạo **một lần ở cấp module**, không dựng selector mới trong getter. Thuộc tính `vm$` và `vm` được tạo một lần trên mỗi instance component. Việc đọc `vm()` từ Signal hoặc `vm$ | async` trong template không tạo lại selector theo mỗi lần render.

Selector memoization, immutable update và `distinctUntilChanged` có thể giảm giá trị dẫn xuất lặp; nhưng chúng giải quyết vấn đề **tính toán/phát state** chứ không thay thế nguyên tắc **không dựng subscription theo mỗi lần template được đánh giá**.

## 13. Kiểm thử: đếm số lần subscribe qua các lượt change detection

Một test có thể chứng minh trực tiếp rằng **cùng template nhưng danh tính Observable khác nhau** dẫn đến nhiều subscription. Dùng `defer` để tăng bộ đếm mỗi khi một nguồn lạnh thực sự được subscribe; không đoán từ số lần getter được gọi.

```ts
import { AsyncPipe } from '@angular/common';
import { Component, Injectable, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Observable, defer, of } from 'rxjs';

@Injectable()
class CountingSource {
  subscriptions = 0;

  create$(): Observable<string> {
    return defer(() => {
      this.subscriptions++;
      return of('ready');
    });
  }
}

@Component({
  standalone: true,
  imports: [AsyncPipe],
  template: '<span>{{ data$ | async }}</span>',
})
class UnstableProbeComponent {
  private readonly source = inject(CountingSource);

  get data$(): Observable<string> {
    return this.source.create$(); // Observable mới mỗi lần đánh giá.
  }
}

@Component({
  standalone: true,
  imports: [AsyncPipe],
  template: '<span>{{ data$ | async }}</span>',
})
class StableProbeComponent {
  private readonly source = inject(CountingSource);

  readonly data$ = this.source.create$(); // Giữ tham chiếu.
}

describe('Observable identity trong template', () => {
  it('getter tạo Observable mới dẫn tới subscribe lặp', () => {
    TestBed.configureTestingModule({
      imports: [UnstableProbeComponent],
      providers: [CountingSource],
    });
    const source = TestBed.inject(CountingSource);
    const fixture = TestBed.createComponent(UnstableProbeComponent);

    fixture.detectChanges();
    fixture.detectChanges();
    fixture.detectChanges();

    expect(source.subscriptions).toBeGreaterThan(1);
    fixture.destroy();
  });

  it('thuộc tính Observable ổn định chỉ subscribe một lần', () => {
    TestBed.configureTestingModule({
      imports: [StableProbeComponent],
      providers: [CountingSource],
    });
    const source = TestBed.inject(CountingSource);
    const fixture = TestBed.createComponent(StableProbeComponent);

    fixture.detectChanges();
    fixture.detectChanges();
    fixture.detectChanges();

    expect(source.subscriptions).toBe(1);
    fixture.destroy();
  });
});
```

`of('ready')` hoàn tất đồng bộ, nên test này tập trung vào **số lần thực thi nguồn lạnh** khi input của `AsyncPipe` đổi. Trong ứng dụng thực, nguồn HTTP còn có thể bị hủy giữa chừng hoặc đổi kết quả theo thời gian. Vì không gọi HTTP ở đây, test không cần `HttpTestingController`; nó cô lập đúng nguyên nhân của lỗi getter.

Nếu muốn kiểm tra thời điểm cleanup, tạo một `Observable` không tự hoàn tất có teardown:

```ts
import { Observable } from 'rxjs';

let active = 0;

const longLived$ = new Observable<number>(subscriber => {
  active++;
  subscriber.next(active);
  return () => { active--; };
});

const subscription = longLived$.subscribe();
console.log(active); // 1.
subscription.unsubscribe();
console.log(active); // 0.
```

Cách đếm này minh họa trách nhiệm của subscription và teardown. Đừng dùng bộ đếm hoạt động làm phép đo chung cho mọi Observable nếu nguồn của chúng có chính sách chia sẻ/hủy khác nhau.

## 14. Kiểm thử HTTP: cùng instance thì dùng chung nguồn

Với HTTP, mục tiêu có hai phần: **pipeline chỉ được tạo một lần** và **các subscriber chồng lấn dùng chung một request**, nếu nghiệp vụ muốn chia sẻ.

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('ListingCatalogService', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        ListingCatalogService,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('hai subscriber dùng chung HTTP và người đến muộn nhận cache', () => {
    const service = TestBed.inject(ListingCatalogService);
    const httpMock = TestBed.inject(HttpTestingController);
    const resultA: (readonly Listing[])[] = [];
    const resultB: (readonly Listing[])[] = [];
    const resultLate: (readonly Listing[])[] = [];

    const subA = service.listings$.subscribe(value => resultA.push(value));
    const subB = service.listings$.subscribe(value => resultB.push(value));

    const request = httpMock.expectOne('/api/listings');
    request.flush([{
      id: 'L-11',
      title: 'Máy ảnh',
      pricePerDayVnd: 150_000,
    }]);

    const subLate = service.listings$.subscribe(value => resultLate.push(value));
    httpMock.expectNone('/api/listings'); // Không phát sinh request mới.

    expect(resultA).toEqual(resultB);
    expect(resultLate).toEqual(resultA);

    subA.unsubscribe();
    subB.unsubscribe();
    subLate.unsubscribe();
    httpMock.verify();
  });
});
```

Test này chỉ hợp lý khi service cung cấp **cùng thuộc tính `listings$`**. Nếu service có `getListings()` và mỗi lần gọi method lại dựng `http.get(...).pipe(shareReplay(...))`, hai component gọi method riêng sẽ nhận **hai bộ cache và hai nguồn khác nhau**. Chạy test số lần HTTP khi refactor để phát hiện hồi quy.

Một test vòng đời nữa nên có: subscribe vào HTTP, sau đó hủy subscriber cuối cùng **trước khi server trả**; xác nhận request được hủy ở client khi dùng `refCount: true`. Đừng suy ra việc unsubscribe đồng nghĩa máy chủ chưa xử lý request.

## 15. Chẩn đoán và sửa nhanh một component bị tải lặp

Khi thấy HTTP liên tục bị gửi lại trong lúc người dùng chưa làm gì, kiểm tra lần lượt:

| Dấu hiệu | Câu hỏi kiểm tra | Cách xử lý |
|---|---|---|
| Mỗi lần change detection có request mới | Template có gọi getter/method trả Observable mới không? | Dùng thuộc tính Observable ổn định |
| Đã thêm `shareReplay` vẫn có request trùng | `shareReplay` có bị đặt trong getter hoặc method tạo mới mỗi lần không? | Đưa cache ra ngoài, dùng chung instance |
| Hai component đọc cùng data nhưng có hai HTTP | Mỗi component có subscribe nguồn lạnh riêng không? | Chia sẻ nguồn ở facade/service phù hợp |
| Dữ liệu biến mất khi mở/đóng `@if` | View bị hủy/tạo lại có làm nguồn resubscribe không? | Xem lại vòng đời view, cache/refCount |
| Signal tạo nhiều request | `toSignal` có bị gọi trong getter/hàm lặp không? | Khởi tạo `toSignal` một lần trong injection context |
| Giao diện rò rỉ listener/timer | Có `subscribe()` trong getter/`ngDoCheck` không? | Loại side effect khỏi render; dùng `AsyncPipe` hoặc dọn đúng vòng đời |
| Thay ID vẫn hiện kết quả cũ | Đăng ký HTTP theo từng `ngOnChanges` mà không hủy cũ? | Tạo luồng ID ổn định, dùng `switchMap` |
| Tạo property một lần nhưng không cập nhật ID mới | Property chụp giá trị ID khởi tạo thay vì theo dõi thay đổi | Dùng `input` Signal + `toObservable` hoặc một nguồn ID |
| Toàn app đọc Store nhưng bị subscribe churn | `store.select(...)` hoặc selector có bị tạo lại trong getter không? | Giữ selector và Observable ở nơi ổn định |

`tap` và `finalize` có thể hỗ trợ chẩn đoán, nhưng phải biết chúng chạy **theo subscription**:

```ts
const debug$ = source$.pipe(
  tap({ next: value => console.log('next:', value) }),
  finalize(() => console.log('subscription kết thúc hoặc bị hủy')),
);
```

`source$` trong ví dụ là Observable của nghiệp vụ, `tap` và `finalize` được import từ `rxjs`. `finalize` không chỉ chạy khi HTTP thành công: nó chạy khi `complete`, `error` hoặc `unsubscribe`. Vì vậy, log nhiều lần không tự nói được nguyên nhân; đối chiếu với thời điểm component tạo/hủy, danh tính Observable và số request thật.

## 16. Bài tập thực hành

Một màn hình “Danh sách yêu cầu thuê” dùng hai component con: **bảng danh sách** và **thẻ thống kê**. Cả hai cần dữ liệu từ `GET /api/rental-requests`. Người dùng có thể đổi `statusFilter` giữa `'all'`, `'pending'` và `'approved'`. Giao diện có thể mở/đóng một nhánh bằng `@if`.

Mã ban đầu:

```ts
class RentalRequestsComponent {
  private readonly http = inject(HttpClient);

  get requests$() {
    return this.http.get<readonly RentalRequest[]>('/api/rental-requests').pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );
  }
}
```

Giả sử `RentalRequest` có `id: string`, `status: 'pending' | 'approved'` và `amountVnd: number`. Hai component con dùng `requests$ | async`, còn template cha có các nút đổi bộ lọc.

**Yêu cầu:**

1. Giải thích vì sao getter trên có thể dẫn tới HTTP lặp khi change detection chạy lại, dù đã dùng `shareReplay`.
2. Nếu yêu cầu chỉ là tải danh sách một lần cho hai component cùng đọc, sửa thành một thuộc tính Observable trong service được cung cấp chung; giải thích vì sao **giữ cùng tham chiếu** và **share upstream** là hai việc khác nhau.
3. Nếu API nhận `statusFilter` để lọc ở server, thiết kế `FormControl` hoặc Signal input làm nguồn điều kiện và tạo `readonly requests$` **một lần**, dùng `distinctUntilChanged` và `switchMap` để chỉ theo dõi HTTP mới nhất.
4. Cho biết khi `@if` hủy component con, `AsyncPipe` làm gì. Nếu subscriber cuối cùng rời đi lúc HTTP đang chờ, `refCount: true` ảnh hưởng thế nào? Nếu HTTP đã complete thành công, subscriber đến muộn có thể nhận gì?
5. Viết một test dùng `defer` đếm số lần subscribe qua ba lượt `fixture.detectChanges()`; so sánh getter tạo Observable với thuộc tính ổn định.
6. Viết test dùng `HttpTestingController` chứng minh hai subscriber vào cùng `requests$` chỉ tạo một request. Sau khi flush dữ liệu, đăng ký subscriber thứ ba và kiểm tra cache.
7. Nếu một hành động cần lưu ghi chú hợp đồng qua HTTP POST, giải thích vì sao việc subscribe theo mỗi lần render là sai; chọn nơi xử lý lệnh nhấn lưu có chủ đích và quy tắc chống thao tác ghi lặp.

**Gợi ý tự đối chiếu:** Getter tạo một nguồn và bộ `shareReplay` mới mỗi lần; thuộc tính `readonly requests$` giữ danh tính ổn định. Khi filter thay đổi, một luồng điều kiện đi qua `switchMap` giúp hủy subscription của yêu cầu không còn phù hợp. `AsyncPipe` tự dọn theo vòng đời view, nhưng nó sẽ subscribe lại nếu view được tạo mới. Hai subscriber vào Observable lạnh không tự chia sẻ upstream nếu chưa multicast; với `shareReplay` được tạo **một lần**, họ có thể dùng chung request và giá trị cache theo chính sách đã chọn.

## 17. Ghi nhớ

**Getter và template được phép chạy nhiều lần; subscription không nên vô tình được tạo mới vì render.** Việc tạo Observable trong getter không tự gửi HTTP, nhưng nếu getter trả Observable mới cho `AsyncPipe`, pipe sẽ hủy nguồn cũ và subscribe nguồn mới. Khi getter còn gọi `subscribe()` trực tiếp, mỗi lần render có nguy cơ tạo thêm một subscription không được quản lý.

Trong Angular, hãy **giữ cùng tham chiếu Observable/Signal trong vòng đời phù hợp**, dùng `AsyncPipe` hoặc `toSignal` cho dữ liệu hiển thị, chỉ `subscribe()` thủ công ở nơi có chủ đích và dọn bằng `DestroyRef/takeUntilDestroyed` khi cần. `shareReplay` giải quyết bài toán **nhiều subscriber cùng dùng một nguồn**, chứ không sửa được việc tạo pipeline mới liên tục. Với dữ liệu đầu vào thay đổi, giữ **pipeline ổn định nhưng cho giá trị đi qua `switchMap`**; kiểm thử số lần subscribe, số HTTP request và thời điểm cleanup để chắc chắn vòng đời thực tế đúng với thiết kế.
