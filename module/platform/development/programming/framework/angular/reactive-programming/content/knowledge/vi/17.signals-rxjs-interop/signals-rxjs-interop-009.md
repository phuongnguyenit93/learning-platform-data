# Kết hợp `computed` với pipeline RxJS thay vì chuyển đổi qua lại không cần thiết

Trong Angular, cả **Signals** và **RxJS Observable** đều giúp diễn đạt sự thay đổi của dữ liệu, nhưng chúng không giải quyết cùng một bài toán. Một Signal cung cấp **giá trị hiện tại** và quan hệ phụ thuộc đồng bộ; một Observable mô tả **chuỗi thông báo theo thời gian**, có thể bất đồng bộ, hoàn tất hoặc lỗi. Nếu mỗi phép lọc mảng cũng chuyển Signal thành Observable rồi lại thành Signal, ứng dụng sẽ thêm subscription, thay đổi thời điểm cập nhật và phức tạp hóa vòng đời mà không có lợi ích thực tế. Ngược lại, nếu cố dùng `computed` để thay `switchMap` cho HTTP, ứng dụng sẽ thiếu chính sách hủy request cũ và xử lý lỗi theo từng lượt.

Bài thuộc chương **Signals và RxJS** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề trực tiếp là **kết hợp `computed` với pipeline RxJS bằng những ranh giới chuyển đổi có mục đích**, tránh “đi một vòng” chỉ để biến đổi một giá trị mà công cụ hiện tại đã xử lý được.

Ví dụ viết bằng TypeScript `strict`, Angular Signals và RxJS 7, sử dụng cú pháp component standalone. API cho thuê thiết bị chỉ là tình huống học tập: các kiểu, endpoint và kết quả kiểm thử được nêu đủ để có thể áp dụng mà không cần tham khảo bài khác. Khi triển khai, cần cấu hình `provideHttpClient()` nếu dùng `HttpClient`.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt `Signal<T>`, `WritableSignal<T>`, `computed` và `Observable<T>` theo mô hình cập nhật và vòng đời.
2. Chọn `computed` cho lọc/sắp xếp/tính số liệu **đồng bộ**, thay vì tạo pipeline RxJS cho mọi phép tính từ state hiện tại.
3. Chọn RxJS cho `debounceTime`, `switchMap`, `catchError`, retry, hủy request và điều phối các sự kiện bất đồng bộ.
4. Biết khi nào sử dụng `toObservable(signal)` hoặc `toSignal(observable)`, và trường hợp hai phép chuyển đổi liên tiếp là hợp lý vì có **ranh giới bất đồng bộ** thực sự.
5. Giải thích `toSignal` subscribe ngay, `toObservable` phản ánh các giá trị Signal theo cơ chế ổn định của Angular, và vì sao chúng không phải phép đổi kiểu vô hại.
6. Viết một facade tìm kiếm thiết bị cho thuê kết hợp `computed` cho điều kiện/hiển thị với `switchMap` cho HTTP, không tạo bridge trong getter.
7. Phân biệt state đồng bộ và luồng **lệnh bắt buộc ghi nhận từng lần** để không làm mất sự kiện do hợp nhất Signal.
8. Kiểm thử trạng thái dẫn xuất, thời điểm ngắt request, lỗi HTTP và số subscription.

## 2. Hai loại tính toán với trách nhiệm khác nhau

Một Signal có thể đọc bằng cách gọi như hàm: `cityId()`, `items()`, `visibleCount()`. `computed` khai báo một giá trị được **suy ra** từ những Signal đã đọc; kết quả được cache và chỉ tính lại khi cần. Observable có thể phát nhiều `next`, một `error` hoặc `complete`; mỗi `subscribe()` có một vòng đời rõ ràng.

| Tiêu chí | Signals và `computed` | RxJS Observable và pipeline |
|---|---|---|
| Mô hình | Giá trị hiện tại và dependency | Dòng thông báo theo thời gian |
| Đọc | `value()` (đồng bộ) | `subscribe`, `AsyncPipe`, `toSignal` |
| Dẫn xuất thông thường | `computed(() => expression)` | `map`, `filter`, `scan` và operator khác |
| Xử lý async/HTTP | Không tự cung cấp cơ chế hủy request | `switchMap`, `catchError`, `retry`, `takeUntil` |
| Thông báo hoàn tất/lỗi | Không có kênh terminal tương tự Observable | Có `complete`/`error` |
| Vòng đời | Theo đồ thị dependency và injector/consumer | Theo từng `Subscription` và teardown |
| Chia sẻ | Một Signal giữ một giá trị hiện tại | Observable lạnh có thể chạy lại cho mỗi subscriber; chia sẻ bằng `share`/`shareReplay` khi cần |
| Tình huống hợp lý | Bộ lọc đang chọn, số kết quả, trạng thái nút | Sự kiện form theo thời gian, tìm kiếm HTTP, polling, WebSocket |

Đừng diễn giải bảng này thành “không bao giờ dùng `map` với dữ liệu đồng bộ” hoặc “Signals không bao giờ nhận dữ liệu bất đồng bộ”. Một Observable từ HTTP có thể được chuyển sang Signal để template và computed đọc trạng thái mới nhất. **Quy tắc lựa chọn là nơi đang sở hữu dữ liệu và thao tác bạn cần thực hiện**, không phải số dòng code của từng thư viện.

### Ví dụ tối giản: computed không cần chuyển sang Observable

```ts
import { computed, signal } from '@angular/core';

interface Listing {
  readonly id: string;
  readonly title: string;
  readonly cityId: string;
  readonly pricePerDayVnd: number;
}

const listings = signal<readonly Listing[]>([
  { id: 'L-01', title: 'Xe đạp', cityId: 'HCM', pricePerDayVnd: 60_000 },
  { id: 'L-02', title: 'Máy ảnh', cityId: 'HN', pricePerDayVnd: 120_000 },
]);
const cityId = signal<string | null>(null);

const visibleListings = computed(() => {
  const selectedCity = cityId();
  const all = listings();
  return selectedCity === null
    ? all
    : all.filter(item => item.cityId === selectedCity);
});
const count = computed(() => visibleListings().length);

cityId.set('HCM');
console.log(visibleListings().map(item => item.id)); // ['L-01']
console.log(count()); // 1
```

Ở đây toàn bộ dữ liệu và bộ lọc **đã ở dạng Signal**. Viết `toObservable(listings).pipe(map(...))` rồi `toSignal(...)` sẽ không đem lại lợi ích về hủy HTTP, xử lý lỗi hay tác vụ theo thời gian; nó chỉ đưa một phép tính đồng bộ qua subscription và lịch phát Observable.

## 3. Chuyển đổi liên tục có thể tạo những gì?

Hãy quan sát mẫu dễ bị lạm dụng:

```ts
// Minh họa anti-pattern: gọi trong field initializer có injection context.
readonly city$ = toObservable(this.cityId);
readonly citySignal = toSignal(this.city$, {
  initialValue: this.cityId(),
});
readonly cityLabel = computed(() => this.citySignal() ?? 'Tất cả');
```

`cityId` vốn đã là Signal. Việc tạo `city$` rồi `citySignal` để cuối cùng có một computed chỉ đọc nhãn có thể:

- Tạo một cơ chế theo dõi Signal và một Subscription Observable mà phép biến đổi nhãn không cần.
- Làm lịch thông báo qua bridge khác với việc đọc trực tiếp `cityId()`, nhất là với các cập nhật Signal liên tiếp trong cùng lượt đồng bộ.
- Tạo hai nguồn biểu diễn một giá trị hiện tại, khiến debugging khó xác định nguồn sự thật.
- Thêm trách nhiệm tạo bridge trong injection context và quản lý vòng đời.

Cách trực tiếp:

```ts
readonly cityLabel = computed(() =>
  this.cityId() === null ? 'Tất cả' : this.cityId()!
);
```

Đây là nguyên tắc **không round-trip khi không có ranh giới cần vượt qua**. Tuy nhiên, một luồng hợp lệ có thể đi `Signal → Observable → HTTP → Signal`: đoạn giữa chứa `switchMap` và nguồn bất đồng bộ thật, nên sự chuyển đổi có mục tiêu và không phải vòng quay dư thừa.

### Quy tắc ba câu hỏi

Trước mỗi phép `toObservable` hoặc `toSignal`, tự hỏi:

1. **Dữ liệu đang nằm ở đâu?** Đã là Signal hay Observable? Nếu chỉ cần tính đồng bộ từ Signal, `computed` thường đủ.
2. **Có thao tác nào buộc phải dùng mô hình thời gian không?** Nếu có HTTP, hủy nguồn, debounce, retry hoặc nhiều event, RxJS pipeline phù hợp.
3. **Đầu ra thực sự được tiêu thụ bằng cách nào?** Nếu template dùng `AsyncPipe`, không nhất thiết phải `toSignal`. Nếu component cần một Signal để kết hợp với computed, `toSignal` có lý do rõ ràng.

Một lần chuyển đổi **mỗi chiều tại ranh giới rõ ràng** có thể hợp lý; chuyển đổi lặp ở từng bước nhỏ hay từng getter thường không hợp lý.

## 4. Bản đồ quyết định: dùng `computed`, operator hay bridge?

| Nhu cầu cụ thể | Ưu tiên | Vì sao |
|---|---|---|
| Tính số tin đang hiển thị từ `items()` | `computed(() => items().length)` | Đã có state Signal đồng bộ |
| Lọc danh sách theo `cityId()` đang giữ trong Signal | `computed` | Không cần subscription mới |
| Biến `state$` của service thành một Signal cho view | `toSignal(state$, { initialValue })` một lần | Ranh giới Observable → template/Signal |
| Template chỉ cần hiển thị `state$` | `AsyncPipe` | Không cần chuyển sang Signal chỉ để hiển thị |
| `FormControl.valueChanges` gõ tìm kiếm + HTTP | RxJS pipeline trực tiếp, rồi `AsyncPipe` hoặc `toSignal` | Nguồn đã là Observable |
| Bộ lọc giữ trong Signals và dùng nó gọi HTTP | `toObservable(criteria) → switchMap(...)` | Có ranh giới Signal → công việc async |
| Nhiều phép map/filter liên tiếp đã ở Observable | Tiếp tục `pipe(...)` | Tránh đi qua Signal giữa pipeline |
| Nút “Lưu” cần xử lý **mỗi lần nhấn** | Luồng lệnh `Subject` hoặc output event rõ ràng | Không dựa vào Signal ổn định để làm hàng đợi sự kiện |
| Lưu cùng một state tại cả facade và Store | Chọn một nguồn sự thật, tạo adapter ở biên khi cần | Tránh đồng bộ hai chiều vô hạn |

Nếu phép dẫn xuất **có kết quả tức thời và không tạo tác dụng phụ**, thường dùng computed ở đầu hoặc cuối pipeline. Nếu tác vụ **có thời gian, có thể kết thúc/lỗi/hủy**, giữ nó trong RxJS cho đến ranh giới hiển thị.

## 5. `computed` cho state/view model thuần

Một màn hình quản lý thiết bị thuê có những dữ liệu đồng bộ: bộ lọc đang chọn, danh sách hiện có và thông tin cần hiển thị. Tất cả có thể đặt trong Signal, còn các giá trị dẫn xuất đặt trong computed.

```ts
import { ChangeDetectionStrategy, Component, computed, signal } from '@angular/core';

type CityId = 'HCM' | 'HN';

interface RentalItem {
  readonly id: string;
  readonly title: string;
  readonly cityId: CityId;
  readonly pricePerDayVnd: number;
}

@Component({
  selector: 'app-rental-summary',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './rental-summary.component.html',
})
export class RentalSummaryComponent {
  readonly items = signal<readonly RentalItem[]>([
    { id: 'E-01', title: 'Xe đạp', cityId: 'HCM', pricePerDayVnd: 60_000 },
    { id: 'E-02', title: 'Máy ảnh', cityId: 'HN', pricePerDayVnd: 120_000 },
    { id: 'E-03', title: 'Ống kính', cityId: 'HCM', pricePerDayVnd: 90_000 },
  ]);
  readonly cityId = signal<CityId | null>(null);

  readonly visibleItems = computed(() => {
    const city = this.cityId();
    return city === null
      ? this.items()
      : this.items().filter(item => item.cityId === city);
  });
  readonly visibleCount = computed(() => this.visibleItems().length);
  readonly totalPerDayVnd = computed(() =>
    this.visibleItems().reduce((sum, item) => sum + item.pricePerDayVnd, 0)
  );

  selectCity(id: CityId | null): void {
    this.cityId.set(id);
  }
}
```

```html
<button type="button" (click)="selectCity(null)">Tất cả</button>
<button type="button" (click)="selectCity('HCM')">TP. Hồ Chí Minh</button>
<button type="button" (click)="selectCity('HN')">Hà Nội</button>

<p>Số thiết bị: {{ visibleCount() }}</p>
<p>Tổng giá/ngày: {{ totalPerDayVnd() }} VND</p>

@for (item of visibleItems(); track item.id) {
  <article>{{ item.title }} — {{ item.pricePerDayVnd }} VND/ngày</article>
} @empty {
  <p>Không có thiết bị phù hợp.</p>
}
```

Khi chọn HCM, `visibleCount()` bằng `2` và `totalPerDayVnd()` bằng `150000`. Khi chọn HN, số lượng bằng `1` và tổng giá là `120000`. Các giá trị ấy không cần Subject, `switchMap`, `AsyncPipe` hay một HTTP request bổ sung.

**Lưu ý về cập nhật bất biến:** với array/object trong Signal, không mutate `items()` trực tiếp. Hãy dùng `items.update(previous => [...previous, newItem])` hoặc sao chép phần object cần sửa. Việc giữ cùng tham chiếu có thể khiến quy tắc equality của Signal không nhận ra thay đổi. `computed` có cache nhưng sẽ tính lại khi một dependency thay đổi và kết quả được cần đến.

## 6. Khi công việc thực sự bất đồng bộ, chuyển ở đúng ranh giới

Giả sử bộ lọc UI được giữ bằng Signal, nhưng kết quả phải lấy từ server. Đây là trường hợp hợp lệ để:

```text
Các Signal của UI
      |
      v
computed(criteria)          ← chuẩn hóa điều kiện đồng bộ
      |
      v
toObservable(criteria)      ← chuyển một lần qua ranh giới RxJS
      |
      v
distinctUntilChanged
      |
      v
switchMap(HTTP) + catchError ← hủy request/biến lỗi thành state
      |
      v
toSignal(state$)            ← chuyển một lần về state cho view
      |
      v
computed(viewLabel/count)   ← dẫn xuất đồng bộ cho template
```

Không có một vòng `Signal → Observable → Signal` chỉ để đổi kiểu: giữa hai bridge là **tác vụ HTTP với vòng đời và lỗi**, nên RxJS có trách nhiệm độc lập. Nếu template không cần Signal, nhánh cuối có thể là `AsyncPipe` thay `toSignal`. Nếu đầu vào đã là `valueChanges`, bỏ bước `toObservable` ở đầu.

### Hợp đồng trạng thái

```ts
interface Equipment {
  readonly id: string;
  readonly title: string;
  readonly cityId: string;
  readonly pricePerDayVnd: number;
}

type SearchCriteria = Readonly<{
  keyword: string;
  cityId: string | null;
}>;

type SearchState =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly criteria: SearchCriteria }
  | {
      readonly kind: 'success';
      readonly criteria: SearchCriteria;
      readonly items: readonly Equipment[];
    }
  | {
      readonly kind: 'failure';
      readonly criteria: SearchCriteria;
      readonly message: string;
    };
```

`SearchCriteria` chỉ mô tả điều kiện; `SearchState` mô tả **pha của một lượt tìm kiếm**. `success` với `items: []` là tìm thành công nhưng không có dữ liệu, không phải `failure`. Khi state có union theo `kind`, template không phải quản lý nhiều cờ có thể mâu thuẫn.

```ts
function normalizeKeyword(raw: string): string {
  return raw.trim().replace(/\s+/g, ' ');
}

function sameCriteria(a: SearchCriteria, b: SearchCriteria): boolean {
  return a.keyword === b.keyword && a.cityId === b.cityId;
}
```

`sameCriteria` trả `true` khi **hai điều kiện tương đương**, để `distinctUntilChanged` bỏ phát lại không cần thiết. Khi có thêm `sortBy`, `page` hay bộ lọc giá, comparator cũng phải xét các trường này. Không lọc trạng thái output chỉ theo `criteria` vì có thể làm mất chuyển pha `loading → success`.

## 7. Facade Angular: `computed` cho điều kiện, RxJS cho HTTP, Signal cho view

Ví dụ sau dùng một facade được cung cấp ở phạm vi component. Nó giữ từ khóa/thành phố bằng Signals, chuẩn hóa điều kiện bằng `computed`, theo dõi điều kiện bằng **một** `toObservable`, dùng `switchMap` cho HTTP và nhận kết quả bằng **một** `toSignal`. Từ đó các thông tin phụ của template được tính trực tiếp bằng `computed`.

```ts
// equipment-search.facade.ts
import { Injectable, computed, inject, signal } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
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

// Equipment, SearchCriteria, SearchState,
// normalizeKeyword và sameCriteria được định nghĩa ở mục 6.
function isEquipment(value: unknown): value is Equipment {
  if (typeof value !== 'object' || value === null) return false;
  const raw = value as Record<string, unknown>;
  const price = raw['pricePerDayVnd'];
  return typeof raw['id'] === 'string'
    && typeof raw['title'] === 'string'
    && typeof raw['cityId'] === 'string'
    && typeof price === 'number'
    && Number.isFinite(price);
}

function decodeEquipment(response: unknown): readonly Equipment[] {
  if (!Array.isArray(response) || !response.every(isEquipment)) {
    throw new Error('Dữ liệu thiết bị không đúng hợp đồng');
  }
  return response;
}

@Injectable()
export class EquipmentSearchFacade {
  private readonly http = inject(HttpClient);

  readonly keyword = signal('');
  readonly cityId = signal<string | null>(null);

  // Phép tính THUẦN: chưa gọi HTTP và không tạo subscription.
  readonly criteria = computed<SearchCriteria>(() => ({
    keyword: normalizeKeyword(this.keyword()),
    cityId: this.cityId(),
  }));

  // Chỉ một bridge từ Signal sang luồng RxJS.
  private readonly criteria$ = toObservable(this.criteria).pipe(
    distinctUntilChanged(sameCriteria),
  );

  private readonly state$: Observable<SearchState> = this.criteria$.pipe(
    switchMap(criteria => {
      if (criteria.keyword === '') {
        return of<SearchState>({ kind: 'idle' });
      }

      let params = new HttpParams().set('q', criteria.keyword);
      if (criteria.cityId !== null) {
        params = params.set('cityId', criteria.cityId);
      }

      const response$: Observable<SearchState> = this.http
        .get<unknown>('/api/equipment', { params })
        .pipe(
          map(decodeEquipment),
          map((items): SearchState => ({
            kind: 'success',
            criteria,
            items,
          })),
          catchError(() => of<SearchState>({
            kind: 'failure',
            criteria,
            message: 'Không thể tải thiết bị. Vui lòng thử lại.',
          })),
        );

      return concat(
        of<SearchState>({ kind: 'loading', criteria }),
        response$,
      );
    }),
  );

  // Chỉ một bridge từ Observable kết quả sang Signal của view.
  // toSignal tạo subscription ngay khi facade được khởi tạo.
  readonly view = toSignal(this.state$, {
    initialValue: { kind: 'idle' } as SearchState,
  });

  // Tiếp tục ở miền Signal: không cần toObservable lần nữa.
  readonly resultCount = computed(() => {
    const current = this.view();
    return current.kind === 'success' ? current.items.length : 0;
  });

  readonly isBusy = computed(() => this.view().kind === 'loading');
  readonly canShowResults = computed(() =>
    this.view().kind === 'success'
  );

  setKeyword(value: string): void {
    this.keyword.set(value);
  }

  setCity(id: string | null): void {
    this.cityId.set(id);
  }
}
```

### Phân tích quyền sở hữu của từng bước

1. `keyword` và `cityId` là **nguồn sự thật đồng bộ** cho điều kiện người dùng đang chọn. Hai Signal này không biết `HttpClient`.
2. `criteria` là computed: mỗi lần cần đọc, nó chuẩn hóa từ khóa và giữ thành phố. Không cần `effect` để sao chép hai giá trị này sang một Signal thứ ba.
3. `toObservable(this.criteria)` là **ranh giới đầu vào** để RxJS quyết định request. Bridge được tạo **một lần**, không nằm trong getter hoặc event handler.
4. `distinctUntilChanged(sameCriteria)` loại hai bộ điều kiện chuẩn hóa liên tiếp giống nhau trước khi gọi HTTP. Một object mới từ computed không bắt buộc tạo request nếu nội dung tương đương.
5. `switchMap` ngắt subscription inner HTTP cũ khi nhận điều kiện mới. Nếu query rỗng, nhánh `idle` vẫn thay inner cũ và không gửi request.
6. `catchError` **ở trong inner HTTP**, biến lỗi mạng hoặc lỗi kiểm tra JSON thành giá trị `failure`; outer tiếp tục nhận điều kiện sau.
7. `toSignal(this.state$)` tạo **một subscription** vào state pipeline trong vòng đời facade. `initialValue` cho view một state đồng bộ trước khi có emission.
8. `resultCount`, `isBusy` và `canShowResults` là **phép dẫn xuất thuần từ `view()`**, không cần thêm RxJS `map`, `toObservable` hay các subscription riêng.

`decodeEquipment` kiểm tra kiểu dữ liệu tại runtime; `http.get<Equipment[]>()` đơn thuần chỉ khai báo TypeScript type, không tự kiểm tra JSON. Việc kiểm tra ở đây được đưa vào facade cho ví dụ dễ theo dõi; ứng dụng nhiều lớp nên đặt parser ở API/data-access service và trả `Observable<readonly Equipment[]>` đã xác thực.

**Vì sao không thêm `shareReplay` mặc định?** Trong ví dụ này chỉ có **một** subscriber do `toSignal` tạo và `state$` là private, nên không cần multicast thêm. Nếu một phần khác cũng subscribe vào `state$` bằng `AsyncPipe`, cùng Observable lạnh có thể tạo **một nhánh HTTP khác**. Khi thật sự có nhiều consumer RxJS, hãy tạo `shareReplay({ bufferSize: 1, refCount: true })` **một lần trên cùng instance state$**, hoặc chỉ cung cấp Signal `view` cho các consumer cùng scope.

`toSignal` **đăng ký ngay** khi tạo facade, kể cả chưa có template đọc `view()`. Nếu service nằm ở root scope, subscription có thể sống lâu theo vòng đời ứng dụng; trong ví dụ này, facade sẽ được cung cấp tại component để có vòng đời nhỏ và rõ ràng.

## 8. Template dùng Signal và computed, không đổi ngược sang RxJS

Component chỉ cung cấp facade và chuyển hành động người dùng thành phương thức gọi; không dựng một Observable mới trong biểu thức template.

```ts
// equipment-search.component.ts
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';

@Component({
  selector: 'app-equipment-search',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [EquipmentSearchFacade],
  templateUrl: './equipment-search.component.html',
})
export class EquipmentSearchComponent {
  readonly facade = inject(EquipmentSearchFacade);
}
```

```html
<!-- equipment-search.component.html -->
<label for="keyword">Từ khóa</label>
<input
  #keyword
  id="keyword"
  type="search"
  [value]="facade.keyword()"
  (input)="facade.setKeyword(keyword.value)"
/>

<label for="city">Thành phố</label>
<select
  #city
  id="city"
  [value]="facade.cityId() ?? ''"
  (change)="facade.setCity(city.value || null)"
>
  <option value="">Tất cả</option>
  <option value="HCM">TP. Hồ Chí Minh</option>
  <option value="HN">Hà Nội</option>
</select>

@if (facade.view(); as state) {
  @if (state.kind === 'idle') {
    <p>Nhập từ khóa để tìm thiết bị.</p>
  } @else if (state.kind === 'loading') {
    <p role="status">Đang tìm “{{ state.criteria.keyword }}”.</p>
  } @else if (state.kind === 'failure') {
    <p role="alert">{{ state.message }}</p>
  } @else if (state.kind === 'success') {
    <p>Đã tìm thấy {{ facade.resultCount() }} thiết bị.</p>
    @for (item of state.items; track item.id) {
      <article>{{ item.title }} — {{ item.pricePerDayVnd }} VND/ngày</article>
    } @empty {
      <p>Không có thiết bị phù hợp.</p>
    }
  }
}
```

Template đọc `facade.view()` và `facade.resultCount()` như các Signal; Angular theo dõi các dependency đó khi render, kể cả khi component dùng `OnPush`. Khi Observable HTTP phát state mới và `toSignal` nhận được, view được đánh dấu cần kiểm tra theo cơ chế Angular. **Giá trị Signal cập nhật đồng bộ sau khi nhận emission nhưng DOM không nhất thiết thay đổi ngay trong cùng call stack**; kiểm thử cần chờ/điều khiển lượt change detection thích hợp.

`@for` dùng `track item.id` để giữ danh tính phần tử DOM. Nó là cơ chế render danh sách, không phải comparator của Signal hay toán tử RxJS. Tránh sửa trực tiếp một item/object và giữ nguyên reference rồi kỳ vọng equality theo dõi được; dữ liệu nên được cập nhật bất biến.

## 9. Hướng ngược lại: dữ liệu ban đầu đã là Observable thì giữ nó ở RxJS

Một ứng dụng dùng **Reactive Forms** có `valueChanges: Observable<string>` ngay từ đầu. Khi đầu vào đã là Observable và cần `debounceTime`, `switchMap`, `catchError`, **không cần đổi thành Signal chỉ để đổi ngược thành Observable trước HTTP**.

```ts
import { Injectable, computed, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  concat,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

@Injectable()
export class FormSearchFacade {
  private readonly http = inject(HttpClient);

  readonly keywordControl = new FormControl('', { nonNullable: true });

  // Input đã là Observable: giữ pipeline RxJS tới hết phần async.
  private readonly state$ = this.keywordControl.valueChanges.pipe(
    startWith(this.keywordControl.value),
    map(normalizeKeyword),
    debounceTime(300),
    distinctUntilChanged(),
    switchMap(query => {
      if (query === '') {
        return of<SearchState>({ kind: 'idle' });
      }

      const criteria: SearchCriteria = { keyword: query, cityId: null };
      const response$ = this.http.get<readonly Equipment[]>(
        '/api/equipment', { params: { q: query } },
      ).pipe(
        map((items): SearchState => ({
          kind: 'success', criteria, items,
        })),
        catchError(() => of<SearchState>({
          kind: 'failure', criteria, message: 'Không thể tải kết quả',
        })),
      );

      return concat(
        of<SearchState>({ kind: 'loading', criteria }),
        response$,
      );
    }),
  );

  // Chỉ đổi một lần khi cần đọc bằng Signal/computed.
  readonly view = toSignal(this.state$, {
    initialValue: { kind: 'idle' } as SearchState,
  });

  readonly resultCount = computed(() => {
    const state = this.view();
    return state.kind === 'success' ? state.items.length : 0;
  });
}
```

Ví dụ này dùng `Equipment`, `SearchCriteria`, `SearchState` và `normalizeKeyword` đã định nghĩa ở mục 6. Để giữ đoạn code ngắn, `HttpClient` được khai báo trả `Equipment[]` theo kiểu TypeScript; trong hệ thống thật cần kiểm tra dữ liệu nhận được hoặc giao việc đó cho data-access service.

Trình tự: **`valueChanges → map/debounce/distinct → switchMap HTTP/catchError → toSignal → computed`**. Không có bước `valueChanges → toSignal → toObservable` dư thừa.

**Đặc tính debounce cần cân nhắc:** khi `debounceTime` đứng trước `switchMap`, request cũ chỉ bị unsubscribe **khi query mới đã đi qua debounce**, không phải ngay lúc người dùng gõ. Nếu UI phải ngăn kết quả cũ ngay khi query mới phát, hãy đặt điều phối hủy trước bước đợi hoặc dùng kiến trúc khác, rồi kiểm thử chính xác thời điểm hủy. Đây là lựa chọn về thời gian, không phải lỗi của `toSignal`.

Nếu template chỉ dùng `state$ | async` và không cần computed Signal, có thể bỏ cả `toSignal` ở cuối; `AsyncPipe` tạo/dọn subscription theo vòng đời view và đánh dấu view khi nhận emission.

## 10. `toSignal` không chỉ là ép kiểu

`toSignal` trong `@angular/core/rxjs-interop` **subscribe ngay** vào Observable đầu vào. Kết quả là một Signal giữ giá trị mới nhất mà Observable đã phát. Hành vi này có hệ quả:

| Tình huống | Hành vi cần biết |
|---|---|
| Observable chưa phát giá trị | Signal có `undefined` nếu không cung cấp `initialValue` và không yêu cầu nguồn đồng bộ |
| Cung cấp `initialValue` | Signal có giá trị ban đầu trước emission đầu tiên |
| `requireSync: true` | Yêu cầu nguồn **phải phát đồng bộ khi subscribe**; sai giả định sẽ gây lỗi runtime |
| Observable phát `next` | Signal nhận giá trị mới nhất, consumer được thông báo theo equality |
| Observable phát `complete` | Signal giữ giá trị cuối; không có thao tác `complete()` trong API Signal |
| Observable phát `error` chưa xử lý | Lỗi sẽ được ném khi Signal kết quả được đọc; thường phải chuyển thành state lỗi trong RxJS |
| Context Angular bị destroy | Subscription mặc định được dọn theo `DestroyRef` của context |
| Gọi `toSignal` nhiều lần cho cùng Observable | Có thể tạo nhiều subscription và làm nguồn lạnh chạy nhiều lần |

### `initialValue` so với `requireSync`

```ts
import { BehaviorSubject, of } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

// Ví dụ chạy trong Angular injection context.
const count$ = new BehaviorSubject(0);
const count = toSignal(count$, { requireSync: true });
console.log(count()); // number ngay sau subscribe.

// Một HTTP request không được bảo đảm phát đồng bộ:
// const bad = toSignal(http.get('/api/data'), { requireSync: true });
// => Sai vì HTTP thông thường phát bất đồng bộ.

const plain = toSignal(of(3), { initialValue: 0 });
console.log(plain()); // 3: of() phát đồng bộ khi subscribe.
```

Khi dùng `requireSync` đúng với `BehaviorSubject`, kiểu trả về không có `undefined` và không cần `initialValue`. Khi dùng HTTP, dữ liệu thường đến sau nên hãy dùng union state `idle/loading/success/failure`, hoặc cung cấp một `initialValue` có nghĩa.

**Đừng dùng `toSignal` trong getter, template hay `computed`.** Ví dụ `get value() { return toSignal(this.http.get(...)); }` có thể tạo subscription mới mỗi lần getter được gọi; ngoài ra, getter có thể chạy ngoài injection context và gây lỗi. Tạo bridge **một lần** trong field initializer hoặc constructor/injection context phù hợp, rồi đọc Signal nhiều lần tùy ý.

Với dữ liệu dùng chung ở root service, `toSignal` có thể duy trì subscription suốt vòng đời root injector. Với state chỉ thuộc trang, đặt bridge/facade ở provider của trang để tài nguyên được dọn khi trang mất vòng đời. Không dùng `manualCleanup` của `toSignal` nếu không thật sự muốn thay đổi chính sách hủy mặc định và hiểu nguồn hoàn tất ra sao.

## 11. `toObservable` không bảo đảm phát mọi lần `set()` tức thì

`toObservable(signal)` dùng cơ chế effect của Angular để quan sát Signal rồi đưa các giá trị tới Observable. Nó không phải `Subject` ghi lại từng lệnh `set()` với thời điểm đồng bộ tuyệt đối.

```ts
import { signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

// Trong một Angular injection context:
const selectedId = signal('E-01');
const selectedId$ = toObservable(selectedId);

selectedId$.subscribe(value => console.log('Chọn:', value));

selectedId.set('E-02');
selectedId.set('E-03');
// Không được mặc định mong đợi nhận đủ E-02 và E-03 như hai
// thông báo next riêng; bridge có thể phát giá trị ổn định E-03.
```

Các quy tắc cần nắm:

1. `toObservable` tạo cơ chế theo dõi trong injection context. Không gọi nó ở mỗi lần render để tạo nhiều bridge cùng một Signal.
2. Giá trị đầu tiên **có thể** được phát đồng bộ khi subscribe nếu bridge đã có giá trị. Những thay đổi tiếp theo được quan sát/phát theo lịch effect, không phải `next` ngay cùng stack với `set()`.
3. Nhiều lần `signal.set(...)` liên tiếp đồng bộ có thể được hợp nhất: chỉ giá trị Signal **đã ổn định** được phát tới Observable.
4. Khi không còn listener, cần hiểu vòng đời effect của bridge theo injector. Unsubscribe một subscriber của Observable **không có nghĩa Signal nguồn bị destroy**.
5. Nếu dùng `toObservable` rồi `switchMap`, request cũ bị ngắt khi **Observable outer phát** giá trị mới, không nhất thiết ngay dòng `signal.set(...)`.

Điều này hoàn toàn phù hợp khi điều kiện UI là **state hiện tại**, ví dụ thành phố đang chọn hoặc query đang nhập: giá trị trung gian có thể không cần tạo request. Nhưng nó **không thay thế hàng đợi sự kiện** cho các thao tác mà mỗi lần đều phải được ghi nhận.

## 12. Đừng mô hình hóa mỗi lệnh bằng một giá trị Signal có thể gộp

Một nút “Lưu ghi chú” khác về bản chất với lựa chọn thành phố. Với thành phố, người dùng thường chỉ cần **giá trị hiện tại**; với lệnh lưu, mỗi lần nhấn có thể biểu thị một yêu cầu **phải được xử lý và xác nhận riêng**. Nếu dùng:

```ts
const saveCounter = signal(0);
const save$ = toObservable(saveCounter);

// Hai lần click đồng bộ:
saveCounter.update(n => n + 1);
saveCounter.update(n => n + 1);

// Không được giả định save$ đã phát hai lệnh lưu riêng.
```

thì `toObservable` có thể chỉ phát số đếm ổn định cuối cùng. Ngay cả khi kết quả cuối là `2`, đó vẫn là **một giá trị state**, không phải hai command có payload độc lập. Nếu nghiệp vụ phải xử lý đủ hai lần lưu, dùng output event hoặc một Observable lệnh riêng:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Subject, catchError, concatMap, map, of } from 'rxjs';

type SaveCommand = Readonly<{
  equipmentId: string;
  note: string;
}>;

type SaveOutcome =
  | { readonly kind: 'saved'; readonly equipmentId: string }
  | { readonly kind: 'failure'; readonly equipmentId: string };

@Injectable()
export class SaveNotesService {
  private readonly http = inject(HttpClient);
  private readonly commands = new Subject<SaveCommand>();

  // Hai lệnh đến trong lúc request đầu đang chạy được xếp hàng.
  readonly outcome$ = this.commands.pipe(
    concatMap(command => this.http.post<void>(
      '/api/equipment/' + encodeURIComponent(command.equipmentId) + '/note',
      { note: command.note },
    ).pipe(
      map((): SaveOutcome => ({
        kind: 'saved',
        equipmentId: command.equipmentId,
      })),
      catchError(() => of<SaveOutcome>({
        kind: 'failure',
        equipmentId: command.equipmentId,
      })),
    )),
  );

  save(command: SaveCommand): void {
    this.commands.next(command);
  }
}
```

`concatMap` được chọn vì ví dụ giả định **cần giữ thứ tự và không bỏ lượt lưu**. Nếu công việc độc lập có thể song song, `mergeMap` có thể phù hợp hơn; nếu đang gửi mà cần bỏ các lần nhấn tiếp, cân nhắc `exhaustMap`. Không dùng `switchMap` cho thao tác ghi bắt buộc hoàn tất nếu không có chính sách nghiệp vụ cho việc hủy/đè tác vụ cũ.

**Lưu ý về subscriber:** `Subject` không lưu lệnh khi chưa có subscription vào `outcome$`. Ví dụ này yêu cầu lớp điều phối thực sự **đăng ký theo dõi `outcome$` với vòng đời có quản lý** trước khi gọi `save()`; nếu lệnh phải tồn tại qua offline, reload trang hoặc view bị hủy thì cần hàng đợi bền vững khác. `concatMap` tuần tự hóa subscription ở client, nhưng không tự tạo bảo đảm giao dịch/idempotency ở backend.

Điểm phân biệt: **computed cho điều kiện hiện tại; Subject/action cho lệnh; RxJS cho tác vụ có vòng đời**. Không chuyển một luồng lệnh thành Signal chỉ vì giao diện còn có Signals.

## 13. Equality, dependency động và cập nhật bất biến

`computed` cache giá trị dựa trên những Signal **thực sự được đọc** trong lần tính. Nếu nhánh hiện tại không cần một Signal, Signal đó không nhất thiết là dependency:

```ts
import { computed, signal } from '@angular/core';

const useRemote = signal(false);
const localItems = signal<readonly string[]>(['Xe đạp']);
const remoteItems = signal<readonly string[]>([]);

const visible = computed(() =>
  useRemote() ? remoteItems() : localItems()
);

// Khi useRemote() === false, visible() chỉ cần localItems().
// remoteItems thay đổi chưa làm nhánh hiện hành cần tính lại.
```

Không tạo hai pipeline `toObservable(localItems)` và `toObservable(remoteItems)` rồi `combineLatest` chỉ để chọn một mảng theo điều kiện đồng bộ. `computed` giải quyết trực tiếp và không làm tăng số subscription.

### Equality ở các tầng khác nhau

| Tầng | Cơ chế | Khi nào dùng |
|---|---|---|
| `signal(value, { equal })` | Quyết định giá trị mới có khác giá trị Signal cũ không | Tránh thông báo cho state tương đương |
| `computed(fn, { equal })` | Có thể so sánh kết quả dẫn xuất | Tránh consumer nhận thay đổi không có ý nghĩa |
| `distinctUntilChanged(compare)` | Lọc các emission **liên tiếp** của Observable | Tránh request/transform lặp trong pipeline |
| `@for (...; track item.id)` | Khóa của phần tử DOM | Tái sử dụng view phần tử khi danh sách thay đổi |

Đừng nhầm các cơ chế này. Chỉ đặt `equal` trên Signal kết quả **không ngăn** request HTTP được gửi trước đó. Nếu mục tiêu giảm request, hãy so sánh **điều kiện trước `switchMap`**. Đừng dùng comparator bỏ qua một trường có ảnh hưởng đến request, như `cityId`, `sortBy` hoặc trang đang xem.

Một chú ý riêng cho object/array:

```ts
interface Filters {
  readonly keyword: string;
  readonly cityId: string | null;
}

const filters = signal<Filters>({ keyword: '', cityId: null });

// Đúng: cập nhật bất biến, tạo object mới.
filters.update(current => ({ ...current, keyword: 'máy ảnh' }));

// Không mutate trực tiếp:
// (filters() as { keyword: string }).keyword = 'máy ảnh';
```

Signals mặc định so sánh theo quy tắc tương đương `Object.is`. Mutate cùng object mà không phát một lần cập nhật Signal hợp lệ có thể làm computed và template không biết state đã đổi. Cập nhật bất biến còn giúp NgRx selectors và các tầng memoization khác hoạt động dễ dự đoán.

## 14. `effect` không phải cầu nối để chép state

Một thiết kế thường thấy:

```ts
// Anti-pattern: chép Signal sang Signal thông qua effect.
effect(() => {
  this.total.set(this.items().length);
});

// Chỉ là dữ liệu dẫn xuất: nên dùng computed.
readonly total = computed(() => this.items().length);
```

Ở mẫu minh họa, `items` là Signal danh sách. `effect` chạy theo lịch Angular, vì vậy hai state có thể tạm lệch nhau; callback còn tạo tác dụng phụ ghi state mà phép tính `length` không cần. `computed` cung cấp quan hệ phụ thuộc trực tiếp, có cache và dễ kiểm thử.

Tương tự, tránh tự `subscribe()` vào Observable rồi gán kết quả sang một Signal nếu `toSignal` đã làm đúng nhu cầu và vòng đời:

```ts
// Tránh khi chỉ muốn đọc state Observable trong view:
const state = signal<SearchState>({ kind: 'idle' });
const subscription = state$.subscribe(value => state.set(value));
// Bạn phải tự quản lý subscription, lỗi, destroy và khởi tạo state.

// Rõ ràng hơn trong injection context:
const stateSignal = toSignal(state$, {
  initialValue: { kind: 'idle' } as SearchState,
});
```

Ngược lại, nếu cần **đồng bộ một thư viện imperative bên ngoài** (ví dụ cập nhật biểu đồ không đọc Signal), `effect` có thể là công cụ phù hợp. Khi effect tạo timer, listener, kết nối hoặc subscription, đăng ký `onCleanup` để dọn tài nguyên của lượt cũ và khi effect bị hủy. Không dùng effect để thay RxJS khi công việc chính là chuyển qua lại các HTTP Observable với chính sách hủy/catchError.

## 15. Chia sẻ state, vòng đời và NgRx

### Một nguồn sự thật, một ranh giới chuyển đổi có chủ đích

Một dạng lỗi kiến trúc là lưu cùng danh sách vào ba nơi:

```text
API response
  ├─ BehaviorSubject trong service
  ├─ signal(items) trong component
  └─ NgRx Store của feature
```

Nếu cả ba nơi đều được cập nhật độc lập, thứ tự phản hồi và vòng đời subscription có thể khiến chúng lệch nhau. Nên chọn **một nguồn sự thật** rồi xuất các giá trị chỉ đọc phù hợp:

- Nếu state chỉ thuộc một component/facade, giữ Signal hoặc Observable ở scope đó, dùng computed cho dữ liệu dẫn xuất.
- Nếu phần lớn state được cung cấp bởi NgRx Store, đọc từ `store.selectSignal(selector)` khi component muốn Signals; dùng `computed` cho trình bày đồng bộ.
- Nếu đang có `store.select(selector)` trả Observable, dùng `AsyncPipe` hoặc `toSignal` **một lần** nếu thật sự muốn giao diện Signal.
- NgRx Effect thường dùng `Actions` Observable + `switchMap`/`concatMap` để điều phối API. Đừng đưa action qua Signal rồi quay lại Observable chỉ để dùng một operator đã có sẵn.

Một ví dụ khái niệm với Store:

```ts
import { Component, computed, inject } from '@angular/core';
import { Store } from '@ngrx/store';

// selectEquipments là selector trả readonly Equipment[]
// đã được định nghĩa trong feature Store.
@Component({
  selector: 'app-ngrx-equipment-summary',
  standalone: true,
  template: '<p>Tổng số thiết bị: {{ count() }}</p>',
})
export class NgRxEquipmentSummaryComponent {
  private readonly store = inject(Store);
  readonly items = this.store.selectSignal(selectEquipments);
  readonly count = computed(() => this.items().length);
}
```

`store.selectSignal` đã trả Signal; không cần `toObservable(items) → map(length) → toSignal`. Nếu component lại cần stream để thực hiện một tác vụ async theo bộ lọc, có thể tạo **một bridge có mục đích** tại biên. Không tự khởi tạo selector, effect và subscription mới ở mỗi lần template được đánh giá.

### Quyết định `shareReplay` theo subscriber thực

| Thiết kế | Có cần multicast thêm không? |
|---|---|
| Một `state$` private, chỉ có một `toSignal` subscribe | Thường không |
| Một `state$` lạnh được nhiều `AsyncPipe` subscribe độc lập | Có thể cần `shareReplay` để tránh tạo nhiều HTTP |
| Hai component cùng đọc một Signal do facade chung cung cấp | Đọc Signal không tự subscribe HTTP thêm |
| Mỗi component inject một facade riêng theo `providers` | Mỗi facade có state/luồng riêng; chia sẻ hay không tùy nghiệp vụ |
| Root service giữ Signal và HTTP cho dữ liệu theo phiên người dùng | Phải tính tới logout, quyền và chính sách làm mới cache |

`shareReplay({ bufferSize: 1, refCount: true })` **chia sẻ một instance pipeline**, không gộp những pipeline mới được tạo trong getter khác nhau. Với HTTP đã hoàn tất, replay có thể giữ giá trị cũ cho subscriber đến muộn; nó không tự có TTL hoặc invalidation. Nếu cache phụ thuộc tài khoản/tenant, cần xóa hoặc tách cache theo đúng phạm vi khi người dùng thay đổi.

**Vòng đời của bridge** cũng là vòng đời công việc. `toSignal` được tạo ở injection context của component/facade và mặc định dọn subscription theo context đó. Nếu đặt trong singleton root, subscription có thể kéo dài suốt phiên ứng dụng; nếu chỉ là dữ liệu của một màn hình, nên tạo ở scope của màn hình. `AsyncPipe` theo vòng đời view và có thể subscribe lại khi nhánh `@if` bị phá hủy rồi tạo lại.

## 16. Kiểm thử đúng ranh giới

### 16.1. `computed` là phép tính thuần, test không cần HTTP

```ts
import { computed, signal } from '@angular/core';

describe('computed filters', () => {
  it('lọc danh sách và tính tổng theo thành phố', () => {
    const city = signal<string | null>(null);
    const items = signal<readonly Equipment[]>([
      { id: 'E-01', title: 'Xe đạp', cityId: 'HCM', pricePerDayVnd: 60000 },
      { id: 'E-02', title: 'Máy ảnh', cityId: 'HN', pricePerDayVnd: 120000 },
      { id: 'E-03', title: 'Ống kính', cityId: 'HCM', pricePerDayVnd: 90000 },
    ]);

    const visible = computed(() => city() === null
      ? items()
      : items().filter(item => item.cityId === city())
    );
    const total = computed(() =>
      visible().reduce((sum, item) => sum + item.pricePerDayVnd, 0)
    );

    expect(total()).toBe(270000);
    city.set('HCM');
    expect(visible().map(item => item.id)).toEqual(['E-01', 'E-03']);
    expect(total()).toBe(150000);

    items.update(current => [
      ...current,
      { id: 'E-04', title: 'Bàn làm việc', cityId: 'HCM',
        pricePerDayVnd: 50000 },
    ]);
    expect(total()).toBe(200000);
  });
});
```

Test không cần `toObservable`, `toSignal`, `fakeAsync` hay DI, vì toàn bộ logic là đồng bộ. Nếu test chỉ kiểm tra lọc/số liệu, thêm bridge sẽ làm bài test phức tạp mà không nâng độ tin cậy.

### 16.2. Test HTTP và bridge trong Angular

Ở facade mục 7, `toSignal` subscribe ngay khi component tạo facade; `toObservable` phát đầu vào theo lịch effect của Angular. Khi kiểm thử, phải cho Angular xử lý lượt đồng bộ/effect trước khi kỳ vọng có HTTP request. Ví dụ dùng môi trường kiểm thử Angular có `fakeAsync`:

```ts
import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('EquipmentSearchComponent', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [EquipmentSearchComponent],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();
  });

  it('hủy request cũ, nhận kết quả mới rồi phục hồi sau lỗi', fakeAsync(() => {
    const fixture = TestBed.createComponent(EquipmentSearchComponent);
    const facade = fixture.componentInstance.facade;
    const http = TestBed.inject(HttpTestingController);

    fixture.detectChanges();
    tick(); // Cho bridge/effect xử lý điều kiện ban đầu.
    http.expectNone('/api/equipment'); // Query ban đầu rỗng.

    facade.setKeyword('xe');
    fixture.detectChanges();
    tick();
    const old = http.expectOne(req =>
      req.url === '/api/equipment' && req.params.get('q') === 'xe'
    );

    facade.setKeyword('máy ảnh');
    fixture.detectChanges();
    tick();
    expect(old.cancelled).toBeTrue();

    const failed = http.expectOne(req =>
      req.url === '/api/equipment' && req.params.get('q') === 'máy ảnh'
    );
    failed.flush(
      { message: 'Tạm thời lỗi' },
      { status: 503, statusText: 'Service Unavailable' },
    );
    expect(facade.view().kind).toBe('failure');

    facade.setKeyword('ống kính');
    fixture.detectChanges();
    tick();
    const recovered = http.expectOne(req =>
      req.url === '/api/equipment' && req.params.get('q') === 'ống kính'
    );
    recovered.flush([{
      id: 'E-03', title: 'Ống kính',
      cityId: 'HCM', pricePerDayVnd: 90000,
    }]);
    fixture.detectChanges();
    expect(facade.view().kind).toBe('success');
    expect(facade.resultCount()).toBe(1);

    fixture.destroy();
    http.verify({ ignoreCancelled: true });
  }));
});
```

Điểm cần chú ý: test **không giả định `toObservable` phát ngay cùng dòng với `setKeyword()`**; nó chủ động xử lý lượt effect/change detection trước khi gọi `expectOne`. Với phiên bản Angular hoặc cấu hình kiểm thử có cơ chế scheduling khác, hãy dùng các API đồng bộ fixture phù hợp (`whenStable`, `detectChanges`, scheduler test), không làm test phụ thuộc timeout ngẫu nhiên. Kịch bản lỗi → request mới thành công cũng chứng minh `catchError` được đặt ở trong từng HTTP inner.

### 16.3. Test chính sách `switchMap` bằng thời gian ảo

Để kiểm tra **toán tử điều phối** mà không cần Angular template hoặc bridge, dùng marble test thuần RxJS:

```ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('switchMap policy', () => {
  it('ngắt nguồn A khi điều kiện B đến', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
      // A ở frame 0, B ở frame 4, outer hoàn tất ở frame 11.
      const criteria = hot('a---b------|', { a: 'A', b: 'B' });
      const innerA = cold('------x|', { x: 'old' });
      const innerB = cold('--y|', { y: 'new' });

      const result = criteria.pipe(
        switchMap(value => value === 'A' ? innerA : innerB),
      );

      expectObservable(result).toBe('------n----|', { n: 'new' });
      expectSubscriptions(innerA.subscriptions).toBe('^---!');
      expectSubscriptions(innerB.subscriptions).toBe('----^--!');
    });
  });
});
```

Test này không kiểm tra bridge Angular; nó chứng minh **khi outer đã phát B**, inner A bị unsubscribe và dữ liệu A đến muộn không xuất hiện. Tách hai lớp test giúp xác định lỗi thuộc **scheduling của bridge** hay **chính sách flatten của RxJS**.

## 17. Dấu hiệu chuyển đổi không cần thiết

| Mùi thiết kế | Vì sao có vấn đề? | Cách sửa |
|---|---|---|
| `toSignal(toObservable(signal))` chỉ để render lại cùng giá trị | Một round-trip và subscription không có tác vụ mới | Dùng chính Signal ban đầu |
| Lọc mảng từ `items()` bằng `toObservable` + `map` + `toSignal` | Phép tính thuần bị chuyển sang luồng bất đồng bộ | Dùng `computed` |
| Trong `computed`, tạo `toSignal(http.get(...))` | Tạo subscription qua lần tính và có thể thiếu injection context | Tạo pipeline HTTP và bridge một lần ở lớp điều phối |
| Gọi `toObservable` trong getter cho `AsyncPipe` | Tạo bridge mới theo render, churn subscription | Giữ Observable trong thuộc tính, tạo một lần |
| `valueChanges → toSignal → toObservable → switchMap` | Đầu vào đã là Observable | Giữ `valueChanges.pipe(...)` |
| `state$ → toSignal → toObservable → map` chỉ để lấy số lượng | Tạo lại Observable cho phép tính đồng bộ | `computed(() => view().items.length)` với kiểm tra union |
| Dùng Signal làm bộ đếm lệnh rồi bridge để gửi từng POST | Các lần `set` đồng bộ có thể được hợp nhất | Dùng luồng action/Subject cho từng lệnh |
| Gắn `distinctUntilChanged` lên cả state `loading/success` chỉ theo query | Mất chuyển pha trạng thái | Chỉ so sánh đầu vào truy vấn trước HTTP |
| `toSignal` HTTP không có `initialValue` nhưng template giả định luôn có dữ liệu | Giá trị ban đầu có thể là `undefined` | Dùng union state và initialValue hợp lý |
| Dùng `requireSync: true` cho HTTP | Nguồn không phát ngay khi subscribe | Dùng `initialValue` hoặc xử lý `undefined` |
| Nhiều component cùng đọc nguồn lạnh bằng các bridge riêng | Có thể tạo nhiều HTTP request | Chia sẻ một instance/source hoặc một Signal facade chung |
| `effect` sao chép mọi giá trị computed sang Signal khác | Trạng thái phụ tách nguồn sự thật, lịch cập nhật phức tạp | Dùng `computed` trực tiếp |
| Chỉ lọc equality ở Signal kết quả để giảm request | HTTP đã được gửi trước đó | Lọc điều kiện bằng RxJS comparator trước `switchMap` |
| Mong `toObservable` ngắt request đồng bộ ngay tại `signal.set()` | Bridge phát theo lịch effect/stabilization | Kiểm thử thời điểm, chọn nguồn sự kiện khác nếu cần hủy tức thì |

## 18. Bài tập thực hành: tìm thiết bị theo thành phố

Một ứng dụng quản lý **thiết bị cho thuê** dùng bộ lọc `keyword` và `cityId`. Người dùng nhập hoặc chọn điều kiện đồng bộ; API `GET /api/equipment?q=...&cityId=...` trả một trong ba kết quả: danh sách thành công, danh sách rỗng hoặc lỗi HTTP.

Dữ liệu minh họa:

| ID | Tên thiết bị | `cityId` | Giá/ngày |
|---|---|---|---:|
| `E-01` | Xe đạp | `HCM` | 60.000 VND |
| `E-02` | Máy ảnh | `HN` | 120.000 VND |
| `E-03` | Ống kính | `HCM` | 90.000 VND |

Người dùng có thể gõ “xe”, đổi thành “máy ảnh” trước khi request đầu hoàn tất, xóa query và chọn `HCM`. Một nút **“Lưu ghi chú”** phải được xử lý riêng cho mỗi lần nhấn; không được mất lệnh chỉ vì hai lần nhấn diễn ra liên tiếp.

### Yêu cầu

1. Viết `keyword = signal('')`, `cityId = signal<string | null>(null)` và `criteria = computed(...)` để chuẩn hóa từ khóa. Không đưa hai Signal nguồn qua RxJS chỉ để tạo `criteria`.
2. Dùng **một** `toObservable(criteria)` và `distinctUntilChanged(sameCriteria)` làm đầu vào cho HTTP. Giải thích vì sao comparator cần so cả từ khóa và thành phố.
3. Dùng `switchMap` để nhận query mới và ngắt HTTP cũ; query rỗng phải phát `idle`. `catchError` bên trong inner biến lỗi thành `failure` mà outer vẫn nghe lần tìm tiếp.
4. Chuyển Observable trạng thái thành Signal với `toSignal(..., { initialValue: ... })` **một lần**. Dùng `computed` để tính `resultCount` và thông điệp “Có N thiết bị”.
5. Viết template `@if` cho `idle/loading/failure/success` và `@for (...; track item.id)` cho kết quả, không dùng `toObservable` trong template.
6. Giải thích vì sao hai lần `keyword.set(...)` liên tiếp có thể không tạo hai lần phát trên `toObservable`. Điều đó có được chấp nhận cho tìm kiếm “chỉ điều kiện mới nhất” không?
7. Chuyển sang một phiên bản có `FormControl.valueChanges`. Bỏ bridge nào ở đầu pipeline và vì sao? Nếu chỉ dùng `AsyncPipe`, có cần bridge ở cuối không?
8. Thiết kế luồng lệnh riêng cho **hai lần nhấn “Lưu ghi chú”**. Chọn `concatMap` nếu phải giữ thứ tự; giải thích vì sao không dùng giá trị Signal được hợp nhất để biểu diễn hai lệnh.
9. Viết unit test cho computed: với `cityId = null`, tổng giá là `270000`; với `HCM`, tổng giá là `150000`. Viết test HTTP chứng minh query A bị hủy khi B thực sự đi tới `switchMap` và lỗi của B không cản trở C.
10. Một đồng nghiệp thêm `shareReplay` vào mỗi getter tạo HTTP mới. Giải thích vì sao vẫn có thể có request trùng và nên đặt multicast ở đâu.

### Tự đối chiếu

Kiến trúc gợi ý: **Signal điều kiện → computed chuẩn hóa → một `toObservable` → RxJS `switchMap/catchError` → một `toSignal` → computed cho view**. Hai bridge có tác dụng vì **HTTP bất đồng bộ nằm ở giữa**. Nếu chỉ tính giá/số lượng từ một Signal đã có sẵn, dùng computed trực tiếp. Nếu nguồn đã là `valueChanges`, tiếp tục RxJS đến ranh giới UI; nếu template dùng `AsyncPipe`, có thể không cần Signal đầu ra.

Với dữ liệu bảng, tổng giá ba thiết bị là `60000 + 120000 + 90000 = 270000` VND/ngày; lọc `HCM` còn `E-01` và `E-03`, tổng `150000`. Một lệnh lưu là **sự kiện**, không phải snapshot bộ lọc; nó phải có luồng/lifecycle riêng, bắt lỗi từng lượt và có chính sách ghi rõ ràng.

## 19. Ghi nhớ

**`computed` giữ các phép biến đổi đồng bộ trong miền Signal; RxJS giữ các chuỗi sự kiện và tác vụ bất đồng bộ trong miền Observable.** Chỉ dùng `toObservable` hoặc `toSignal` khi cần vượt qua ranh giới đó để thực hiện thao tác mà công cụ phía hiện tại không giải quyết hợp lý. Một pipeline có HTTP ở giữa hai bridge là hoàn toàn có mục đích; một round-trip để tính số lượng hay nhãn hiển thị thường là không cần thiết.

Trong Angular, hãy tạo bridge **một lần**, xác định rõ chủ sở hữu subscription và phạm vi DI, dùng `initialValue` hoặc `requireSync` đúng với nguồn, bắt lỗi HTTP trong từng inner, và hiểu rằng `toObservable` có thể gộp các lần cập nhật đồng bộ của Signal. Với lệnh cần xử lý từng lần, dùng luồng sự kiện riêng. Cuối cùng, kiểm thử **giá trị computed, thời điểm Observable phát, việc hủy request và trạng thái render** ở những lớp phù hợp, thay vì thêm chuyển đổi chỉ để làm một thư viện trông giống thư viện kia.
