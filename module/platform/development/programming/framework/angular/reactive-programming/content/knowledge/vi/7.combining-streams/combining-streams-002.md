# withLatestFrom khi một nguồn chính quyết định thời điểm phát

Trong một ứng dụng Angular, người dùng có thể chỉnh bộ lọc, cách sắp xếp và từ khóa tìm kiếm nhiều lần, nhưng chỉ muốn gửi HTTP request khi nhấn **“Tải lại”**. Khi đó, luồng nhấn nút quyết định **thời điểm thực hiện**, còn những luồng bộ lọc chỉ cung cấp **giá trị gần nhất tại thời điểm nhấn**. Đây là tình huống điển hình của toán tử RxJS `withLatestFrom`.

Bài học thuộc chương **Kết hợp luồng** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức luồng sự kiện và trạng thái trong Angular bằng **RxJS, Signals và NgRx**; kết hợp dữ liệu đồng bộ, bất đồng bộ; kiểm soát đăng ký, hủy request cũ và kiểm thử các lần chuyển trạng thái. Trọng tâm ở đây là **ngữ nghĩa nguồn chính**: chỉ những lần phát từ nguồn chính mới tạo ra một kết quả kết hợp.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Diễn giải `withLatestFrom` theo thứ tự thời gian: **nguồn chính làm trigger**, nguồn phụ cung cấp **giá trị mới nhất đã phát**.
- Giải thích vì sao sự kiện từ nguồn chính có thể **không có output** nếu một nguồn phụ chưa phát lần đầu.
- Phân biệt `withLatestFrom` với `combineLatest`, `zip`, `forkJoin` và đọc trạng thái đồng bộ tại handler.
- Viết một component Angular tải dữ liệu khi nhấn nút với `FormControl.valueChanges`, `withLatestFrom`, `switchMap` và `toSignal`.
- Nhận diện quan hệ giữa `withLatestFrom` và **hủy HTTP**, **lỗi**, **vòng đời subscription**, **Signals**, **NgRx Effects**.
- Kiểm thử giá trị được ghép theo từng trigger, trường hợp chưa đủ dữ liệu và các trạng thái hiển thị.

## 1. Định nghĩa: nguồn chính giữ quyền quyết định lúc phát

Cú pháp phổ biến:

~~~ts
import { withLatestFrom } from 'rxjs';

const combined$ = trigger$.pipe(
  withLatestFrom(stateA$, stateB$),
);
~~~

Với mỗi lần `trigger$` phát một giá trị, `withLatestFrom` thử tạo tuple:

~~~ts
[triggerValue, latestA, latestB]
~~~

Nhưng nó chỉ phát tuple nếu **cả `stateA$` và `stateB$` đã phát ít nhất một giá trị** kể từ khi đăng ký vào pipeline. Sau đó:

- **`trigger$` phát:** pipeline có thể phát tuple mới.
- **`stateA$` hoặc `stateB$` phát:** toán tử cập nhật bộ nhớ về giá trị gần nhất, **không tự phát output**.
- **Một nguồn phụ chưa từng phát:** trigger đến lúc ấy **bị bỏ qua**, không được xếp hàng để chờ ghép về sau.

Vì vậy, `withLatestFrom` biểu diễn một quan hệ không đối xứng. Nguồn chính cung cấp **lịch phát**; nguồn phụ cung cấp **ngữ cảnh mới nhất**.

~~~mermaid
flowchart LR
  A[Trigger: nhấn Tải lại] --> W[withLatestFrom]
  B[State: bộ lọc hiện tại] --> W
  C[State: thứ tự sắp xếp] --> W
  W --> D[Tuple: trigger, filter, sort]
  D --> E[HTTP / xử lý nghiệp vụ]
~~~

Điều quan trọng không phải số lượng nguồn, mà là **bên nào được quyền quyết định lúc công việc bắt đầu**. Nguồn phụ có thể thay đổi liên tục mà không khởi phát yêu cầu.

### 1.1. Ví dụ thời gian cụ thể

Giả sử ứng dụng có hai luồng:

- `refresh$`: mỗi lần người dùng nhấn “Tải lại”.
- `category$`: danh mục hiện tại, ban đầu `'books'`.

| Thời điểm | Điều xảy ra | `category` gần nhất | `withLatestFrom` phát gì? |
| --- | --- | --- | --- |
| t0 | `category$` phát `books` | books | Chưa phát |
| t1 | `refresh$` phát `click-1` | books | `['click-1', 'books']` |
| t2 | `category$` phát `devices` | devices | Chưa phát |
| t3 | `category$` phát `games` | games | Chưa phát |
| t4 | `refresh$` phát `click-2` | games | `['click-2', 'games']` |
| t5 | `category$` phát `books` | books | Chưa phát |

Các thay đổi `devices` và `games` không tự gửi request. Ở t4, chỉ **giá trị mới nhất đã thấy** là `games` được sử dụng.

Có thể hình dung dưới dạng chuỗi:

~~~text
Thời gian      t0       t1       t2       t3       t4       t5
category$      books             devices  games             books
refresh$                click-1                    click-2
output$                 [click-1,books]           [click-2,games]
~~~

**Không có “ghép mọi cặp”** và cũng không có chuyện một thay đổi ở category tự làm output phát. Đây chính là khác biệt lớn nhất giữa `withLatestFrom` và `combineLatest`.

## 2. Thí nghiệm nhỏ bằng RxJS thuần

Dùng `Subject` làm nguồn event và `BehaviorSubject` làm nguồn state có giá trị khởi tạo:

~~~ts
import {
  BehaviorSubject,
  Subject,
  withLatestFrom,
} from 'rxjs';

const refresh$ = new Subject<string>();
const category$ = new BehaviorSubject('books');

const received: Array<[string, string]> = [];

const subscription = refresh$.pipe(
  withLatestFrom(category$),
).subscribe(tuple => received.push(tuple));

refresh$.next('click-1');

category$.next('devices');
category$.next('games'); // Không phát tuple.

refresh$.next('click-2');

expect(received).toEqual([
  ['click-1', 'books'],
  ['click-2', 'games'],
]);

subscription.unsubscribe();
~~~

Ở đây `BehaviorSubject` rất thuận tiện vì nó có giá trị `books` ngay khi `withLatestFrom` đăng ký nguồn phụ. **Không phải** dùng `BehaviorSubject` là điều kiện bắt buộc: bất kỳ Observable nào đã phát giá trị đầu tiên cũng có thể làm nguồn phụ.

### 2.1. Nguồn phụ chưa phát: trigger đầu tiên bị mất

~~~ts
import { Subject, withLatestFrom } from 'rxjs';

const submit$ = new Subject<string>();
const userId$ = new Subject<number>();
const received: Array<[string, number]> = [];

const subscription = submit$.pipe(
  withLatestFrom(userId$),
).subscribe(value => received.push(value));

submit$.next('submit-before-user'); // Chưa có userId => bỏ qua.
userId$.next(42);                   // Chỉ cập nhật latest.
submit$.next('submit-after-user');  // Có thể ghép.

expect(received).toEqual([
  ['submit-after-user', 42],
]);

subscription.unsubscribe();
~~~

Sự kiện `submit-before-user` **không được giữ lại** để đợi `userId$`. Nếu đó là command nghiệp vụ bắt buộc phải xử lý, việc bỏ qua có thể là lỗi nghiêm trọng. Cần quy định rõ lúc nào button được phép kích hoạt, hoặc dùng chiến lược **chờ dữ liệu**, **xếp hàng command**, **validate điều kiện sẵn sàng** riêng.

### 2.2. Bảo đảm nguồn phụ có giá trị ban đầu

Với các nguồn chỉ phát khi giá trị thay đổi (như `FormControl.valueChanges`), có thể bổ sung giá trị khởi tạo bằng `startWith`:

~~~ts
import { startWith, withLatestFrom } from 'rxjs';

const category$ = categoryControl.valueChanges.pipe(
  startWith(categoryControl.value),
);

const submitWithCategory$ = submit$.pipe(
  withLatestFrom(category$),
);
~~~

Vì `FormControl.valueChanges` **không tự phát giá trị đầu khi subscribe**, `startWith` giúp click đầu tiên có category để ghép. Đoạn này giả định `categoryControl` đã được khởi tạo trước khi tạo luồng.

**Chi tiết thời điểm:** Biểu thức `categoryControl.value` truyền vào `startWith(...)` được đánh giá lúc **xây pipeline**, không được đọc lại tự động ở mọi subscription. Trong component khởi tạo `toSignal` ngay sau đó, đây thường là lựa chọn rõ ràng. Nếu pipeline được tạo sớm nhưng đăng ký muộn hoặc có nhiều đợt subscribe lại, có thể dùng:

~~~ts
import { defer, startWith } from 'rxjs';

const category$ = defer(() =>
  categoryControl.valueChanges.pipe(
    startWith(categoryControl.value),
  ),
);
~~~

Khi đó giá trị khởi tạo được đọc lại tại **mỗi lần đăng ký** vào `category$`. Mục đích vẫn là cung cấp một giá trị ban đầu hợp lệ, không phải tự phát output cho `withLatestFrom`.

### 2.3. Trường hợp nguồn phụ là HTTP

~~~ts
const clickWithConfig$ = refresh$.pipe(
  withLatestFrom(http.get<AppConfig>('/api/config')),
);
~~~

Vì `withLatestFrom` đăng ký vào nguồn phụ khi pipeline được subscribe, lời gọi `http.get` này có thể khởi động **request cấu hình ngay cả khi chưa có click**. Trước khi HTTP trả dữ liệu, click bị bỏ qua; sau khi có response, giá trị cấu hình mới nhất có thể được dùng cho những click tiếp theo. Nếu config request lỗi, toàn bộ pipeline kết hợp cũng có thể lỗi nếu không xử lý.

Nếu mục tiêu là **“mỗi click mới gọi HTTP”**, thường nên đặt request trong `switchMap` hoặc toán tử flatten phù hợp, thay vì đưa HTTP vào `withLatestFrom` như một state source. Dùng `withLatestFrom` để lấy **ngữ cảnh đã có**, không mặc định biến nó thành cơ chế trì hoãn tất cả request đến click.

## 3. So sánh các toán tử kết hợp luồng

| Toán tử | Khi nào phát output? | Điều kiện cần | Trường hợp thích hợp |
| --- | --- | --- | --- |
| `withLatestFrom` | **Nguồn chính** phát | Mỗi nguồn phụ đã phát ≥ 1 lần | Click + bộ lọc mới nhất; command + quyền/ngữ cảnh hiện tại |
| `combineLatest` | **Bất kỳ nguồn nào** phát sau khi tất cả đã có giá trị | Mọi nguồn đã phát ≥ 1 lần | UI được tính lại khi bất kỳ state nguồn nào đổi |
| `zip` | Khi có đủ **phần tử cùng vị trí trong hàng chờ** của các nguồn | Mỗi nguồn có giá trị chưa ghép | Ghép event thứ n của từng nguồn khi đúng nghiệp vụ |
| `forkJoin` | Một lần khi **tất cả nguồn hoàn tất** và có giá trị cuối | Mỗi nguồn hoàn tất với ≥ 1 giá trị | Gom nhiều HTTP request hữu hạn thành một kết quả |
| `sample` / `sampleTime` | Theo notifier hoặc mốc thời gian lấy mẫu | Nguồn được lấy mẫu phải có giá trị phù hợp | Lấy snapshot định kỳ hoặc khi nguồn báo lấy mẫu |

### 3.1. `combineLatest`: mọi thay đổi đều có quyền kích hoạt

~~~ts
import { combineLatest, map } from 'rxjs';

const formState$ = combineLatest([
  category$,
  sort$,
]).pipe(
  map(([category, sort]) => ({ category, sort })),
);
~~~

Sau khi hai nguồn có giá trị đầu, thay đổi category **hoặc** sort đều khiến `formState$` phát lại. Điều này phù hợp để tính **state giao diện liên tục** như tiêu đề “Đang xem sách, sắp xếp theo giá”.

Nếu thay `withLatestFrom` bằng `combineLatest([refresh$, category$, sort$])` để tải dữ liệu, sau click đầu tiên, mỗi lần đổi category/sort sẽ phát thêm tuple và có thể gọi API, dù người dùng **chưa bấm Tải lại lần nữa**. Đây có thể là UX khác hẳn yêu cầu.

### 3.2. `zip`: ghép theo thứ tự lần phát, không lấy latest

~~~ts
import { of, zip } from 'rxjs';

zip(
  of('click-1', 'click-2'),
  of('books', 'games'),
).subscribe(console.log);

// ['click-1', 'books']
// ['click-2', 'games']
~~~

`zip` ghép **giá trị thứ nhất với thứ nhất**, **thứ hai với thứ hai**. Nó không tự cập nhật theo state gần nhất: nếu filter phát 10 giá trị và click chỉ 1 lần, `zip` lấy **filter đầu tiên chưa ghép** chứ không lấy filter mới nhất. Vì vậy `zip` thường sai cho “nút bấm + bộ lọc hiện tại”.

### 3.3. `forkJoin`: chờ hoàn tất

~~~ts
import { forkJoin } from 'rxjs';

const pageData$ = forkJoin({
  profile: http.get<User>('/api/me'),
  settings: http.get<Settings>('/api/settings'),
});
~~~

`forkJoin` phù hợp để thu **kết quả cuối** của nhiều nguồn hữu hạn. Nguồn trạng thái như `FormControl.valueChanges` thường **không tự hoàn tất trong lúc view tồn tại**, nên `forkJoin` không phải công cụ lấy bộ lọc hiện tại theo click.

## 4. Ví dụ Angular thực tế: nút “Tải lại” quyết định thời điểm gọi API

Yêu cầu của giao diện:

1. Người dùng có thể đổi **từ khóa** và **thứ tự sắp xếp** mà chưa gọi API.
2. Chỉ khi bấm **“Tải lại”**, ứng dụng lấy **cặp giá trị mới nhất** và gọi `GET /api/products`.
3. Nếu người dùng bấm lần nữa trong khi request cũ chưa hoàn tất, chỉ **request mới nhất** còn cần kết quả.
4. Hiển thị rõ trạng thái `idle/loading/success/error`, tránh coi lỗi mạng là “không có sản phẩm”.

Có thể dùng một `Subject<void>` làm **nguồn chính**, còn `FormControl.valueChanges` là các nguồn phụ:

~~~ts
import { HttpClient } from '@angular/common/http';
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError,
  map,
  of,
  startWith,
  Subject,
  switchMap,
  withLatestFrom,
} from 'rxjs';

interface Product {
  id: number;
  name: string;
}

type Sort = 'name' | 'price';

interface CatalogState {
  status: 'idle' | 'loading' | 'success' | 'error';
  items: Product[];
  error: string | null;
}

@Component({
  selector: 'app-product-catalog',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label for="search">Từ khóa</label>
    <input id="search" [formControl]="queryControl" />

    <label for="sort">Sắp xếp</label>
    <select id="sort" [formControl]="sortControl">
      <option value="name">Theo tên</option>
      <option value="price">Theo giá</option>
    </select>

    <button (click)="refresh()">Tải lại</button>

    @if (state().status === 'loading') {
      <p>Đang tải dữ liệu...</p>
    }
    @if (state().status === 'error') {
      <p role="alert">{{ state().error }}</p>
    }
    @if (state().status === 'success') {
      <ul>
        @for (item of state().items; track item.id) {
          <li>{{ item.name }}</li>
        } @empty {
          <li>Không có kết quả</li>
        }
      </ul>
    }
  `,
})
export class ProductCatalogComponent {
  private readonly http = inject(HttpClient);
  private readonly refreshClicks = new Subject<void>();

  readonly queryControl = new FormControl('', {
    nonNullable: true,
  });
  readonly sortControl = new FormControl<Sort>('name', {
    nonNullable: true,
  });

  private readonly query$ = this.queryControl.valueChanges.pipe(
    startWith(this.queryControl.value),
    map(value => value.trim()),
  );
  private readonly sort$ = this.sortControl.valueChanges.pipe(
    startWith(this.sortControl.value),
  );

  readonly state = toSignal(
    this.refreshClicks.pipe(
      withLatestFrom(this.query$, this.sort$),
      switchMap(([_click, query, sort]) =>
        this.http.get<Product[]>('/api/products', {
          params: { q: query, sort },
        }).pipe(
          map((items): CatalogState => ({
            status: 'success',
            items,
            error: null,
          })),
          catchError(() => of<CatalogState>({
            status: 'error',
            items: [],
            error: 'Không tải được danh sách sản phẩm.',
          })),
          startWith({
            status: 'loading' as const,
            items: [] as Product[],
            error: null,
          }),
        ),
      ),
    ),
    {
      initialValue: {
        status: 'idle',
        items: [],
        error: null,
      } as CatalogState,
    },
  );

  refresh(): void {
    this.refreshClicks.next();
  }
}
~~~

Ví dụ giả định ứng dụng cấu hình `provideHttpClient()`; API `GET /api/products?q=...&sort=...` trả `Product[]`. Đây là một component độc lập cho mục đích học tập; mã mẫu sử dụng cú pháp template control flow `@if` và `@for` của Angular hiện đại.

### 4.1. Theo dõi luồng từng bước

1. Component khởi tạo các `FormControl` và hai Observable `query$`, `sort$`.
2. `toSignal` **subscribe ngay khi được tạo** trong injection context của component. `withLatestFrom` đăng ký vào hai nguồn phụ; nhờ `startWith`, chúng có giá trị ban đầu `''` và `'name'`.
3. Khi người dùng gõ từ khóa hoặc đổi sort, nguồn phụ cập nhật giá trị được ghi nhớ. **Chưa có HTTP request**.
4. Người dùng nhấn **Tải lại** → `refreshClicks.next()` → `withLatestFrom` phát tuple chứa `void 0`, từ khóa mới nhất đã trim và sort mới nhất.
5. `switchMap` đăng ký vào `HttpClient.get(...)`. Inner phát state `loading` trước, rồi `success` hoặc `error`. Nếu click mới đến, `switchMap` hủy đăng ký inner HTTP trước đó.
6. `toSignal` giữ `CatalogState` mới nhất cho template. Angular tự dọn subscription được `toSignal` quản lý khi component bị hủy theo ngữ cảnh mặc định.

Việc gọi `state()` trong template **chỉ đọc state**; không tạo subscription mới trên mỗi lượt render.

### 4.2. Vì sao phải có `startWith`?

`FormControl.valueChanges` phát khi control thay đổi, nhưng không tự gửi giá trị ban đầu chỉ vì có subscriber. Nếu người dùng **chưa đụng vào input** mà bấm Tải lại, một hoặc cả hai nguồn phụ chưa có emission; `withLatestFrom` sẽ **bỏ qua click đầu**. `startWith(this.queryControl.value)` và `startWith(this.sortControl.value)` đặt dữ liệu đầu vào ở trạng thái sẵn sàng.

Nếu người dùng nhập dấu cách, `map(value => value.trim())` chuẩn hóa truy vấn. Với yêu cầu thực tế, có thể bổ sung validate độ dài tối thiểu, quy tắc phân trang hoặc chính sách không gọi API khi từ khóa rỗng. Những quy tắc ấy phải được quyết định tại **ranh giới nghiệp vụ** chứ không nên che giấu bằng việc thiếu emission ở nguồn phụ.

### 4.3. Vai trò chính xác của `switchMap`

`withLatestFrom` **không hủy HTTP**. Nó chỉ ghép event với latest values. Chính `switchMap` quyết định **bỏ kết quả của request trước khi trigger mới đến**; với Angular `HttpClient`, unsubscribe thường hủy request ở phía client, nhưng máy chủ có thể đã xử lý yêu cầu.

Nếu nghiệp vụ là **gửi giao dịch hoặc lưu bản ghi**, hủy request cũ chỉ vì có click mới có thể làm mất công việc quan trọng. Khi đó, chọn cách điều phối khác theo yêu cầu:

| Toán tử sau `withLatestFrom` | Hành vi khi trigger mới xuất hiện |
| --- | --- |
| `switchMap` | Hủy đăng ký request cũ; quan tâm request mới nhất |
| `concatMap` | Xếp hàng và xử lý từng công việc lần lượt |
| `mergeMap` | Cho phép nhiều công việc chạy song song |
| `exhaustMap` | Bỏ trigger mới khi inner trước còn đang chạy |

Phân biệt rõ hai quyết định: **`withLatestFrom` chọn dữ liệu tại mỗi trigger; toán tử flatten chọn cách xử lý các công việc bất đồng bộ phát sinh từ trigger**.

### 4.4. Bộ lọc đổi nhưng request cũ đang chạy

Trong yêu cầu “chỉ tải khi bấm”, nếu người dùng đổi từ khóa trong lúc HTTP đang chạy nhưng **không bấm lại**, request đang chạy vẫn được xử lý theo snapshot lúc click trước. Đây là hành vi hợp lệ nếu UX đã quy định rõ.

Nếu muốn giao diện đánh dấu “bộ lọc đã thay đổi, kết quả chưa được áp dụng”, cần state riêng như `isDirty` hoặc `appliedQuery` để tránh người dùng hiểu danh sách cũ tương ứng với bộ lọc mới. Nếu yêu cầu mới là “đổi bộ lọc thì tự tải ngay”, mô hình nguồn chính sẽ thay đổi; khi đó có thể dùng `combineLatest` hoặc luồng thay đổi filter, `debounceTime` và `switchMap`.

## 5. Angular Signals: khi nào đọc trực tiếp, khi nào dùng `toObservable`?

Angular Signal là một primitive biểu diễn **trạng thái đồng bộ có thể đọc hiện tại** bằng cách gọi `selectedCategory()`. Observable là luồng giá trị theo thời gian; `withLatestFrom` cần **Observable phụ** đã phát giá trị.

Có hai cách kết hợp khi category đang là Signal.

### 5.1. Đọc Signal đồng bộ ngay khi trigger phát

Nếu chỉ cần chụp Signal tại thời điểm click, cách đơn giản và rõ ràng là đọc trong callback `map`:

~~~ts
import { signal } from '@angular/core';
import { map, Subject } from 'rxjs';

const category = signal('books');
const refresh$ = new Subject<void>();

const requestContext$ = refresh$.pipe(
  map(() => ({ category: category() })),
);

const subscription = requestContext$.subscribe(console.log);

category.set('devices');  // Không tạo output.
refresh$.next();          // { category: 'devices' }

subscription.unsubscribe();
~~~

Cách này có đúng ngữ nghĩa **nguồn chính quyết định thời điểm**, dù không cần `withLatestFrom`. Với state có sẵn dưới dạng Signal, không nhất thiết phải chuyển nó thành Observable chỉ để lấy ảnh chụp lúc click.

Nếu cần kết hợp cả **Observable phụ khác** lẫn Signal, có thể dùng `withLatestFrom` cho Observable phụ rồi đọc thêm Signal trong `map` sau đó.

### 5.2. Chuyển Signal thành Observable để dùng `withLatestFrom`

~~~ts
import { toObservable } from '@angular/core/rxjs-interop';
import { withLatestFrom } from 'rxjs';

// Trong Angular injection context:
readonly category$ = toObservable(this.category);

readonly refreshWithCategory$ = this.refreshClicks.pipe(
  withLatestFrom(this.category$),
);
~~~

`toObservable` dùng cơ chế phản ứng của Angular để phát giá trị Signal sang Observable. Cần nắm hai điểm:

- Giá trị đầu có thể được phát đồng bộ nếu `toObservable` đã có giá trị sẵn; các cập nhật về sau được phát qua cơ chế effect và có thể **bất đồng bộ sau khi Signal ổn định**.
- Khi có nhiều lần `set` liên tiếp trong cùng một lượt xử lý, các trạng thái trung gian có thể không được phát từng lần. `toObservable` thích hợp để biểu diễn **thay đổi state đã ổn định**, không phải nhật ký từng lần gọi `set`.

Điều này tạo một **race về thời điểm** nếu code vừa gọi `category.set('devices')` rồi lập tức `refreshClicks.next()` trong cùng một lượt thực thi: Observable chuyển từ Signal có thể chưa kịp phát giá trị mới, khiến `withLatestFrom` nhận **giá trị đã phát trước đó**.

Nếu yêu cầu chính xác là **“snapshot Signal ngay tại thời điểm click”**, hãy ưu tiên đọc `category()` đồng bộ trong handler hoặc `map` như mục 5.1. Nếu muốn phản ứng theo những lần cập nhật state đã ổn định, `toObservable` và các toán tử RxJS là lựa chọn phù hợp.

## 6. Nguồn chính quyết định thời điểm phát không có nghĩa là mọi trigger đều có kết quả

Ba nhóm tình huống cần dự kiến:

### 6.1. Chưa đủ dữ liệu từ nguồn phụ

`withLatestFrom` chỉ có thể ghép sau khi **mỗi nguồn phụ đã có ít nhất một emission**. Nó không phát lại trigger cũ khi nguồn phụ sau đó mới sẵn sàng. Dùng `startWith`, `BehaviorSubject` hoặc một nguồn state đã có giá trị nếu điều đó phù hợp với yêu cầu; nếu “chưa tải cấu hình” là trạng thái không hợp lệ, hãy hiển thị disabled/loading thay vì ngầm bỏ sự kiện.

### 6.2. Nguồn phụ hoàn tất hoặc lỗi

Sau khi nguồn phụ đã phát một giá trị rồi hoàn tất, `withLatestFrom` có thể tiếp tục dùng **giá trị cuối đã lưu** cho các trigger sau, miễn nguồn chính còn hoạt động. Nếu nguồn phụ hoàn tất **mà chưa từng phát**, điều kiện sẵn sàng sẽ không được đáp ứng.

Nếu nguồn phụ phát **error**, lỗi có thể lan tới luồng kết hợp và làm subscription kết thúc. Nên đặt `catchError` theo chính sách lỗi thực tế và xác định có cần fallback value hay không. Ví dụ một cấu hình bắt buộc lỗi tải không nên bị thay bằng object rỗng vô nghĩa.

### 6.3. Nguồn chính hoàn tất

Khi nguồn chính hoàn tất, `withLatestFrom` hoàn tất mà không cần đợi các nguồn phụ kết thúc. Bởi nguồn chính quyết định thời điểm phát, việc nguồn phụ tiếp tục cập nhật sau khi nguồn chính hoàn tất không thể tạo thêm output.

**Chú ý vòng đời:** `withLatestFrom` đăng ký vào các nguồn phụ khi **luồng kết hợp được subscribe**, không chỉ khi nguồn chính phát lần đầu. Nguồn phụ là WebSocket, interval hoặc HTTP có thể đã hoạt động trước click. Đọc đúng ngữ nghĩa subscription sẽ tránh ngộ nhận “không bấm thì mọi công việc đều chưa chạy”.

## 7. Dùng trong NgRx Effects: action chính, state phụ

NgRx giúp tổ chức state dùng chung bằng **action, reducer, selector, effect**. Một effect có thể lấy action “làm mới danh sách” làm nguồn chính và lấy selector store làm ngữ cảnh. Ví dụ dạng RxJS:

~~~ts
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { Store } from '@ngrx/store';
import { inject, Injectable } from '@angular/core';
import { catchError, map, of, switchMap, withLatestFrom } from 'rxjs';

@Injectable()
export class CatalogEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(CatalogApi);

  readonly refresh$ = createEffect(() =>
    this.actions$.pipe(
      ofType(CatalogActions.refreshRequested),
      withLatestFrom(this.store.select(CatalogSelectors.selectFilters)),
      switchMap(([_action, filters]) =>
        this.api.load(filters).pipe(
          map(items => CatalogActions.refreshSucceeded({ items })),
          catchError(() => of(
            CatalogActions.refreshFailed({
              message: 'Không tải được danh sách.',
            }),
          )),
        ),
      ),
    ),
  );
}
~~~

Đây là đoạn minh họa **cấu trúc effect**. Giả định `CatalogActions`, `CatalogSelectors` và `CatalogApi` đã được khai báo và đăng ký trong feature; `error` không được sử dụng trong nhánh thông báo lỗi mẫu. Khi action `refreshRequested` đến, effect ghép nó với state bộ lọc mới nhất do selector phát, sau đó mới gọi API.

**Ngữ nghĩa chính** giống ví dụ click: state filter thay đổi không tự gọi API; action refresh mới làm điều đó. Trong NgRx, cần xác định thứ tự action/reducer/effect khi có nhiều action liên quan.

NgRx cũng cung cấp `concatLatestFrom` trong `@ngrx/effects`. Toán tử này nhận một **factory Observable theo action**, ví dụ `concatLatestFrom(() => this.store.select(...))`, và thường được khuyên dùng trong effect để lấy store selector theo từng action với cách đăng ký có chủ ý. Không thay thế máy móc `withLatestFrom` bằng `concatLatestFrom` cho **HTTP phụ chưa có dữ liệu tức thì**: cả hai đều có yêu cầu sẵn sàng của nguồn phụ khi ghép, và nguồn cold bất đồng bộ có thể chưa kịp phát ở thời điểm action đến. Chọn ngữ nghĩa phù hợp với observable thực sự, đồng thời kiểm thử trường hợp chưa có dữ liệu.

### Khi nào nên tránh lấy state phụ trong effect?

Nếu action đã mang **snapshot bất biến của bộ lọc tại lúc người dùng xác nhận**, ví dụ `refreshRequested({ filter })`, việc effect đọc lại state hiện tại có thể không cần thiết và thậm chí tạo lệch thời điểm khi state đổi sau action. Khi command cần xử lý chính xác theo snapshot, mang dữ liệu trong action là cách thể hiện hợp đồng rõ.

Ngược lại, nếu nghiệp vụ quy định “tại lúc action xử lý, dùng quyền hoặc lựa chọn hiện tại”, một selector đi kèm như nguồn phụ có thể phù hợp. **Thời điểm chụp dữ liệu là quyết định nghiệp vụ** trước khi là quyết định về operator.

## 8. Vòng đời và xử lý lỗi trong Angular

RxJS tạo chuỗi xử lý khi có **subscription**. `withLatestFrom` không tự quản lý vòng đời của component. Với Angular, ưu tiên cơ chế khép kín:

| Cách tiêu thụ | Vòng đời |
| --- | --- |
| `toSignal(observable$, { initialValue })` | Subscribe ngay khi tạo; mặc định dọn theo injection context |
| `AsyncPipe` | Angular quản lý subscription theo view |
| `subscribe()` với `takeUntilDestroyed(destroyRef)` | Hủy theo `DestroyRef` đã chọn |
| `subscribe()` thủ công | Chủ sở hữu phải gọi `unsubscribe()` đúng lúc hoặc dùng cơ chế kết thúc rõ ràng |

Ví dụ cho một tác động phụ một lần trên từng tuple:

~~~ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { withLatestFrom } from 'rxjs';

// Ví dụ là các thành viên/phương thức trong một component Angular:
private readonly destroyRef = inject(DestroyRef);

startLogging(): void {
  this.refreshClicks.pipe(
    withLatestFrom(this.query$, this.sort$),
    takeUntilDestroyed(this.destroyRef),
  ).subscribe(([_click, query, sort]) => {
    this.logRequestContext(query, sort);
  });
}
~~~

Đoạn này giả định các thành viên `refreshClicks`, `query$`, `sort$` và method `logRequestContext` đã tồn tại; nó minh họa lifecycle. Nếu gọi `startLogging()` nhiều lần, sẽ tạo **nhiều subscription**, nên một click có thể bị log nhiều lần trong cùng vòng đời. Hãy chỉ thiết lập subscription đúng một lần, hoặc bảo đảm hủy subscription cũ trước khi tạo mới.

Trong ví dụ component hoàn chỉnh ở mục 4, `toSignal` đã quản lý subscription nên không cần thêm `takeUntilDestroyed` chỉ để bảo vệ cùng pipeline. Ngoài ra, `catchError` được đặt **trong inner HTTP** để một request lỗi không làm chết cả luồng lắng nghe nút Tải lại.

Nếu bộ lọc là state cần hiển thị, `computed` hay selector NgRx phù hợp với giá trị suy diễn. Nếu cần một hành động theo từng click, phải giữ click làm **nguồn sự kiện chính**, không dùng `effect` dựa vào state để giả lập mọi lượt click.

## 9. Kiểm thử ngữ nghĩa trigger và latest value

Một kiểm thử đúng cần phân biệt ít nhất ba điều: **thay đổi nguồn phụ không tạo output**, **click dùng giá trị gần nhất**, và **trigger trước khi nguồn phụ sẵn sàng không có output**.

### 9.1. Nguồn phụ đổi ba lần, chỉ một trigger phát kết quả

~~~ts
import { BehaviorSubject, Subject, withLatestFrom } from 'rxjs';

const click$ = new Subject<string>();
const category$ = new BehaviorSubject('books');
const result: Array<[string, string]> = [];

const subscription = click$.pipe(
  withLatestFrom(category$),
).subscribe(tuple => result.push(tuple));

category$.next('devices');
category$.next('games');

expect(result).toEqual([]); // Chỉ secondary phát.

click$.next('refresh-1');
expect(result).toEqual([['refresh-1', 'games']]);

category$.next('books');
expect(result).toEqual([['refresh-1', 'games']]);

click$.next('refresh-2');
expect(result).toEqual([
  ['refresh-1', 'games'],
  ['refresh-2', 'books'],
]);

subscription.unsubscribe();
~~~

Test này kiểm tra **điểm kích hoạt output**, không chỉ kết quả cuối cùng.

### 9.2. Thiếu emission ban đầu làm bỏ qua click

~~~ts
import { Subject, withLatestFrom } from 'rxjs';

const submit$ = new Subject<number>();
const userId$ = new Subject<string>();
const result: Array<[number, string]> = [];

const subscription = submit$.pipe(
  withLatestFrom(userId$),
).subscribe(tuple => result.push(tuple));

submit$.next(1);
expect(result).toEqual([]);

userId$.next('u-42');
submit$.next(2);

expect(result).toEqual([[2, 'u-42']]);

subscription.unsubscribe();
~~~

Với hệ thống thực tế, hãy kiểm thử cách ứng dụng **ngăn submit khi chưa có dữ liệu bắt buộc**; đừng chấp nhận âm thầm mất một thao tác quan trọng.

### 9.3. Kiểm thử thời gian và kết hợp HTTP

Một bộ kiểm thử có thể dùng **TestScheduler** của RxJS để tạo các emission có kiểm soát theo trục thời gian. Với Angular, dùng `HttpTestingController` để xác minh:

1. Gõ bộ lọc và thay sort **chưa tạo HTTP request**.
2. Sau khi click, request có `q` và `sort` đúng tại thời điểm đó.
3. Click mới khi request cũ đang chạy khiến request cũ bị unsubscribe/hủy theo chính sách `switchMap`.
4. Response thành công chuyển `loading → success`; response lỗi chuyển `loading → error` mà click kế tiếp vẫn hoạt động.
5. Khi component hủy, các subscription do `toSignal` quản lý cũng kết thúc.

Khi dùng `toObservable` cho Signal phụ, thêm ca **đổi Signal rồi phát click ngay trong cùng lượt xử lý**, vì thời điểm effect phát Observable có thể làm kết quả khác với đọc Signal trực tiếp.

## 10. Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| Nhấn lần đầu không có gì xảy ra | Nguồn phụ chưa từng phát | `startWith`/`BehaviorSubject` hoặc trạng thái readiness tường minh |
| Đổi bộ lọc tự gửi request dù chưa bấm Tải lại | Dùng `combineLatest` với click đã phát trước đó | Dùng click làm nguồn chính với `withLatestFrom` |
| Click mới nhưng request cũ vẫn còn ghi đè kết quả | Kết hợp tuple xong dùng `mergeMap` hoặc subscribe riêng | Dùng `switchMap` nếu chỉ cần kết quả mới nhất |
| Request bị hủy dù nghiệp vụ cần giữ mọi lần | Dùng `switchMap` cho command ghi | Chọn `concatMap`/`mergeMap` theo hợp đồng và có idempotency |
| Click ngay sau `signal.set` nhưng nhận giá trị cũ | `toObservable` chưa phát trạng thái mới qua effect | Đọc Signal đồng bộ tại handler nếu cần snapshot tức thời |
| Có request dù chưa click | Nguồn phụ là Observable HTTP được subscribe sớm | Đưa HTTP vào nhánh xử lý trigger nếu đúng yêu cầu |
| Một request lỗi làm nút Tải lại không hoạt động nữa | Lỗi thoát ra làm kết thúc subscription | Bắt lỗi trong inner HTTP và biểu diễn state lỗi |
| Component bị hủy nhưng callback vẫn chạy | Subscription không gắn lifecycle | `toSignal`, `AsyncPipe` hoặc `takeUntilDestroyed` |
| Có nhiều request mỗi lần click | Nhiều subscription độc lập cùng lắng nghe click | Xác định một owner, tránh gọi subscribe lặp và chia sẻ theo chủ ý |

## 11. Bài tập thực hành

**Bài 1 — Dự đoán output.** Với `category$` ban đầu là `books` và `refresh$` là `Subject`, hãy dự đoán tuple sau chuỗi thao tác:

1. `category$.next('devices')`.
2. `refresh$.next('R1')`.
3. `category$.next('games')`.
4. `category$.next('books')`.
5. `refresh$.next('R2')`.

Sau đó giải thích tại sao bước 3 và 4 không tạo output.

**Bài 2 — Sửa lỗi click đầu bị bỏ qua.** Một form chỉ sử dụng `categoryControl.valueChanges` làm nguồn phụ. Người dùng chưa thay category nhưng bấm **Tải lại**, không có request. Viết cách tạo `category$` để click đầu nhận giá trị ban đầu; nêu khác biệt giữa `startWith(categoryControl.value)` và `defer(() => ...)` khi đăng ký muộn.

**Bài 3 — Chọn toán tử.** Với các yêu cầu: (a) chỉ reload khi nhấn nút; (b) tự reload nếu category hoặc sort đổi; (c) gom kết quả của ba HTTP request hữu hạn rồi chỉ phát một lần; (d) ghép mỗi sự kiện thứ n của hai nguồn — hãy chọn giữa `withLatestFrom`, `combineLatest`, `forkJoin` và `zip`.

**Bài 4 — State và request.** Xây component có state `idle/loading/success/error`. Sau hai lần bấm Tải lại liên tiếp, request thứ nhất bị chậm, request thứ hai trả trước. Kiểm tra UI dùng kết quả của request nào nếu sử dụng `switchMap`. Giải thích vì sao `withLatestFrom` một mình không bảo đảm điều đó.

**Bài 5 — Signal đồng bộ.** Trong cùng một hàm, code gọi `category.set('devices')` rồi `refreshClicks.next()`. Nếu dùng `withLatestFrom(toObservable(category))`, có luôn bảo đảm lấy `devices` không? Hãy đề xuất phương án chụp giá trị đồng bộ đúng lúc trigger.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Output là `['R1', 'devices']` và `['R2', 'books']`. Hai emission từ category chỉ cập nhật cache latest.
2. Dùng `categoryControl.valueChanges.pipe(startWith(categoryControl.value))`. Nếu cần đọc lại giá trị tại từng subscription sau khi pipeline đã tạo trước đó, dùng `defer(() => categoryControl.valueChanges.pipe(startWith(categoryControl.value)))`.
3. (a) `withLatestFrom`; (b) `combineLatest` (thường kết hợp debounce và switchMap khi gọi HTTP); (c) `forkJoin`; (d) `zip`.
4. `switchMap` hủy theo dõi request đầu khi click thứ hai đến, vì vậy kết quả request cũ không được cập nhật vào state sau đó. `withLatestFrom` chỉ ghép dữ liệu, không điều phối hủy.
5. Không bảo đảm, vì `toObservable` có thể phát sau khi Signal ổn định. Đọc `category()` trong callback `map(() => category())` hoặc handler click để lấy snapshot đồng bộ.

</details>

## Ghi nhớ

- **`withLatestFrom` là toán tử bất đối xứng**: chỉ nguồn chính có quyền quyết định thời điểm output.
- **Mỗi nguồn phụ phải có emission đầu tiên** trước khi output có thể được phát; trigger đến sớm bị bỏ qua, không được đợi để ghép lại.
- **Thay đổi nguồn phụ chỉ cập nhật latest**, không khởi phát output. `combineLatest` mới phát khi một nguồn bất kỳ thay đổi sau khi tất cả đã sẵn sàng.
- **`withLatestFrom` không tự hủy HTTP**. Dùng `switchMap`, `concatMap`, `mergeMap` hoặc `exhaustMap` dựa trên ý nghĩa nghiệp vụ của trigger.
- **Signal có thể đọc đồng bộ ngay tại click**; dùng `toObservable` cần hiểu thời điểm effect phát và sự ổn định của state.
- **Vòng đời, lỗi và kiểm thử** là một phần của hợp đồng luồng: seed state hợp lệ, dọn subscription, tách trạng thái lỗi và xác minh trigger nào thực sự tạo output.

Khi thiết kế luồng Angular, hãy hỏi **“nguồn nào có quyền ra lệnh xử lý, các nguồn còn lại chỉ cung cấp thông tin tại thời điểm ấy hay cũng được phép khởi phát công việc?”** Nếu quyền quyết định thuộc về **một nguồn chính**, `withLatestFrom` thường giúp mô tả ý định đó rõ ràng và dễ kiểm thử.
