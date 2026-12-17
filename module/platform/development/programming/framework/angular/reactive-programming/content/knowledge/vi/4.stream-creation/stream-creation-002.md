# Trì hoãn tạo nguồn bằng defer để lấy trạng thái tại thời điểm đăng ký

Trong Angular, trạng thái có thể thay đổi sau khi một Observable được khai báo nhưng trước khi nó được sử dụng. Ví dụ: người dùng đổi bộ lọc từ “Sách” sang “Thiết bị”, rồi mới nhấn “Tải dữ liệu”. Nếu luồng đã **chụp bộ lọc từ lúc được tạo**, lần tải sau có thể vẫn dùng “Sách”. Toán tử tạo nguồn **`defer` của RxJS** giải quyết chính xác vấn đề này: **chờ đến khi có người đăng ký (subscribe) mới gọi hàm tạo nguồn**, từ đó có thể đọc trạng thái hiện tại.

Bài học thuộc chương **Nguồn và tạo luồng** trong module **ANGULAR_REACTIVE_PROGRAMMING**. Trọng tâm là thời điểm tạo nguồn dữ liệu, mối quan hệ giữa state đồng bộ của Angular Signals và luồng bất đồng bộ RxJS, cũng như cách quản lý đăng ký, hủy yêu cầu cũ và kiểm thử hành vi khi state thay đổi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích khác biệt giữa **thời điểm khai báo Observable**, **thời điểm tạo nguồn bên trong factory** và **thời điểm phát dữ liệu**.
- Viết `defer(() => ...)` để lấy state mới nhất tại **mỗi lần đăng ký**, thay vì lấy một ảnh chụp quá sớm.
- Nhận ra `HttpClient.get()` đã là nguồn HTTP *cold*, nhưng tham số truyền cho nó vẫn có thể bị chụp sớm.
- Phân biệt **đăng ký lại** với **state thay đổi**: `defer` không tự theo dõi Signal, không tự tải lại dữ liệu khi Signal đổi.
- Áp dụng `defer` trong luồng tải lại, xử lý bất đồng bộ, đồng thời tránh đăng ký lặp và kiểm thử chính xác số lần chạy factory.

## 1. Vấn đề: tạo Observable sớm, nhưng muốn đọc state muộn

Xét một bộ lọc category là Angular Signal:

~~~ts
import { signal } from '@angular/core';
import { defer, of } from 'rxjs';

const selectedCategory = signal('books');

// Đọc state NGAY khi dòng này chạy:
const captured$ = of(selectedCategory());

// Chưa đọc state; chỉ lưu lại cách tạo Observable:
const deferred$ = defer(() => of(selectedCategory()));

selectedCategory.set('devices');

captured$.subscribe(value => console.log(value)); // books
deferred$.subscribe(value => console.log(value)); // devices

selectedCategory.set('games');
deferred$.subscribe(value => console.log(value)); // games
~~~

Điểm quan trọng nằm ở **vị trí lời gọi** `selectedCategory()`.

- Với `of(selectedCategory())`, biểu thức `selectedCategory()` được tính **trước khi `of` nhận tham số**. Giá trị `'books'` đã được đóng vào Observable `captured$` từ lúc khai báo; bản thân `of` vẫn phát giá trị đó khi subscribe.
- Với `defer(() => of(selectedCategory()))`, đối số của `defer` là **một hàm chưa được gọi**. Mỗi lần subscribe, RxJS gọi factory; factory đọc Signal rồi tạo một Observable mới bằng `of`.
- Hai lần subscribe vào cùng một đối tượng `deferred$` có thể thấy hai giá trị khác nhau, vì factory được chạy lại.

**Kết luận về ngữ nghĩa:** `defer` không “làm giá trị hiện tại luôn cập nhật”; nó **chuyển việc xác định giá trị/nguồn sang thời điểm subscribe**. Sau khi một subscription đã nhận giá trị từ `of` và hoàn tất, việc Signal thay đổi không khiến subscription ấy tự phát thêm giá trị.

### Ba mốc thời gian cần tách biệt

~~~text
t0: selectedCategory() = "books"
    |
    +-- Khai báo captured$ = of(selectedCategory())
    |                        ^ đọc "books" ngay lúc này
    |
    +-- Khai báo deferred$ = defer(() => of(selectedCategory()))
                             ^ chưa đọc category
t1: selectedCategory.set("devices")
    |
t2: captured$.subscribe(...)   -> phát "books"
    deferred$.subscribe(...)   -> gọi factory, đọc "devices"
    |
t3: selectedCategory.set("games")
    deferred$.subscribe(...)   -> gọi factory LẦN NỮA, đọc "games"
~~~

**Thời điểm tạo luồng** và **thời điểm công việc thực sự chạy** không phải lúc nào cũng trùng nhau. `defer` cho phép trì hoãn việc chọn nguồn và tính các giá trị đầu vào; nó **không tự thêm một khoảng chờ thời gian** như `timer` hay `delay`.

## 2. Cơ chế của `defer` và hợp đồng của factory

Dạng sử dụng cơ bản:

~~~ts
import { defer, of } from 'rxjs';

const source$ = defer(() => {
  // Chỉ chạy KHI có subscription vào source$.
  return of('hello');
});
~~~

Factory trả về **ObservableInput** (chẳng hạn Observable hoặc Promise), để RxJS chuyển thành luồng và đăng ký khi cần. Nếu một giá trị đơn lẻ như số hay chuỗi cần được phát ra, hãy bọc bằng `of(value)`; đừng mặc định trả thẳng một giá trị không phải nguồn hợp lệ.

Ví dụ minh họa chính xác **một factory chạy một lần cho mỗi subscription**:

~~~ts
import { defer, of } from 'rxjs';

let factoryCalls = 0;

const sequence$ = defer(() => {
  factoryCalls += 1;
  return of(factoryCalls);
});

console.log(factoryCalls); // 0: chưa subscribe

sequence$.subscribe(value => console.log(value)); // 1
sequence$.subscribe(value => console.log(value)); // 2

console.log(factoryCalls); // 2
~~~

Ở đây, `defer` tạo tính *cold* ở ranh giới factory: mỗi người đăng ký trực tiếp vào nguồn nhận một lần tạo nguồn riêng. Tuy nhiên, nếu factory trả về một nguồn **hot** đã tồn tại (ví dụ cùng một `Subject`), `defer` **không biến Subject đó thành nguồn có dữ liệu riêng cho mỗi người đăng ký**. Nó chỉ trì hoãn việc trả về/chọn nguồn, còn hành vi phát dữ liệu phụ thuộc vào nguồn được trả về.

### Khác biệt với callback chạy khi phát dữ liệu

Factory của `defer` chạy ở **subscription time**. Callback của các toán tử như `map` chạy khi **nguồn phát từng giá trị**.

~~~ts
import { defer, map, of } from 'rxjs';

let snapshot = 'first';

const fromSubscribe$ = defer(() => of(snapshot));
const fromEmission$ = of('trigger').pipe(
  map(() => snapshot),
);

snapshot = 'second';

fromSubscribe$.subscribe(console.log); // second
fromEmission$.subscribe(console.log);   // second
~~~

Hai ví dụ cùng cho kết quả `second` nhưng có **nguyên nhân khác nhau**: `defer` đọc tại lúc tạo nguồn cho subscription; `map` đọc khi có emission `'trigger'`. Nếu emission xảy ra muộn hơn subscription, hai thời điểm này khác nhau. Đối với yêu cầu “lấy giá trị ngay khi xử lý một event”, đọc trong callback của `map` hoặc `switchMap` có thể đủ; không cần ép mọi tác vụ vào `defer`.

## 3. Angular `HttpClient`: cold request vẫn có thể dùng tham số cũ

Observable từ `HttpClient.get()` thông thường là **cold**: khi chưa subscribe, HTTP request chưa được gửi. Nhưng việc **đọc tham số** để gọi `get` có thể đã xảy ra từ trước:

~~~ts
import { HttpClient } from '@angular/common/http';
import { signal } from '@angular/core';
import { defer } from 'rxjs';

// Giả sử các dòng này nằm trong một service đã có HttpClient:
const category = signal('books');

// HttpClient chưa gửi request, nhưng category() đã được đọc:
const capturedRequest$ = http.get<Product[]>('/api/products', {
  params: { category: category() },
});

// Ngay cả tham số category cũng chưa được đọc:
const deferredRequest$ = defer(() =>
  http.get<Product[]>('/api/products', {
    params: { category: category() },
  }),
);
~~~

Giả sử sau khi khai báo hai Observable, `category.set('devices')` chạy rồi mới có người subscribe:

| Nguồn | Lúc khai báo | Khi subscribe sau khi state đổi |
| --- | --- | --- |
| `capturedRequest$` | Đọc `category()` = `books`, tạo Observable HTTP | Gửi HTTP với tham số **books** |
| `deferredRequest$` | Chỉ lưu factory | Gọi factory, đọc `category()` = `devices` rồi gửi HTTP với **devices** |

Vậy lợi ích của `defer` ở ví dụ HTTP **không phải “biến HttpClient thành bất đồng bộ”**: HTTP của Angular vốn được kích hoạt qua subscription. Lợi ích là **trì hoãn cả việc xây dựng request** (bao gồm cách đọc những tham số động) đến lúc subscription xảy ra.

Ví dụ tự chứa hơn trong một Angular service:

~~~ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { defer } from 'rxjs';

interface Product {
  id: number;
  name: string;
}

@Injectable({ providedIn: 'root' })
export class ProductCatalogService {
  private readonly http = inject(HttpClient);

  // Trạng thái được người dùng thay đổi trong lúc chạy ứng dụng.
  private readonly category = signal('books');

  // Cùng một Observable nhưng factory sẽ chạy tại MỖI subscribe.
  readonly loadCurrentCategory$ = defer(() => {
    const selected = this.category(); // snapshot tại subscription
    return this.http.get<Product[]>('/api/products', {
      params: { category: selected },
    });
  });

  selectCategory(nextCategory: string): void {
    this.category.set(nextCategory);
  }
}
~~~

Giả định ứng dụng cấu hình `provideHttpClient()` và API `GET /api/products?category=...` trả về `Product[]`. Đường dẫn API chỉ để minh họa hợp đồng đọc dữ liệu.

Nếu một component gọi `selectCategory('devices')` rồi **tạo subscription mới** đến `loadCurrentCategory$`, request sẽ dùng `devices`. Nếu component **đã subscribe từ trước** và chỉ đổi Signal, request hiện tại **không tự thay đổi**. Để xử lý đổi bộ lọc liên tục, ta cần tạo các lần subscribe mới có chủ đích hoặc xây luồng phản ứng với chính state bộ lọc.

## 4. Dùng `defer` trong một luồng “Tải lại” có thể kiểm soát

Giả sử giao diện hiển thị sản phẩm và có hai thao tác:

1. Chọn danh mục mới (chỉ thay **state bộ lọc**).
2. Nhấn “Tải lại” (phát **event yêu cầu lấy dữ liệu** với danh mục hiện tại).

Ta có thể tổ chức hai trách nhiệm này rõ ràng trong component:

~~~ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { Subject, startWith, switchMap, catchError, of } from 'rxjs';

@Component({
  selector: 'app-catalog-view',
  standalone: true,
  templateUrl: './catalog-view.component.html',
})
export class CatalogViewComponent {
  readonly catalog = inject(ProductCatalogService);
  private readonly reload = new Subject<void>();

  readonly products = toSignal(
    this.reload.pipe(
      startWith(void 0),
      switchMap(() => this.catalog.loadCurrentCategory$.pipe(
        // Giữ luồng reload sống khi một HTTP request lỗi.
        catchError(() => of([] as Product[])),
      )),
    ),
    { initialValue: [] as Product[] },
  );

  chooseCategory(category: string): void {
    this.catalog.selectCategory(category);
  }

  refresh(): void {
    this.reload.next();
  }
}
~~~

Ví dụ template đi kèm (được minh họa trong tài liệu, không cần tạo file riêng):

~~~html
<button (click)="chooseCategory('books')">Sách</button>
<button (click)="chooseCategory('devices')">Thiết bị</button>
<button (click)="refresh()">Tải lại</button>

<p>Số sản phẩm: {{ products().length }}</p>
<ul>
  @for (product of products(); track product.id) {
    <li>{{ product.name }}</li>
  }
</ul>
~~~

Vòng đời vận hành:

1. Component khởi tạo `toSignal(...)`. **toSignal đăng ký ngay** vào Observable đầu vào (trong injection context của component), nên `startWith(void 0)` phát event tải lần đầu.
2. `switchMap` subscribe vào `loadCurrentCategory$`; factory của `defer` đọc danh mục tại **lần subscribe đó** rồi tạo HTTP Observable.
3. Người dùng chọn “Thiết bị”: Signal thay đổi nhưng **chưa có event reload**; việc đổi state tự nó không kích hoạt factory.
4. Người dùng nhấn “Tải lại”: `reload.next()` làm `switchMap` hủy đăng ký HTTP cũ (nếu còn chạy), subscribe mới vào nguồn `defer` và đọc category mới.
5. `toSignal` giữ danh sách kết quả gần nhất cho template. Subscription của `toSignal` được dọn khi component hủy theo ngữ cảnh Angular mặc định.

Đây là ví dụ chủ đích **tách sự kiện tải lại khỏi giá trị danh mục**. Trong ứng dụng thực tế, có thể dùng một Signal riêng cho `loading/error`. Ví dụ trên trả về mảng rỗng khi lỗi để tập trung vào thời điểm đăng ký; lỗi HTTP không có cùng ý nghĩa với “không có sản phẩm”, nên khi làm sản phẩm thật cần phân biệt.

> **Điểm tinh tế:** `toSignal` không “để Observable chờ đến khi template gọi `products()`” mới subscribe. Nó **subscribe ngay khi được tạo**, vì vậy `defer` trong luồng này chạy ngay ở bước khởi tạo component; các lần tiếp theo đến từ event reload qua `switchMap`.

### Nếu muốn tự động tải lại khi Signal thay đổi

`defer` không phải cầu nối tự động từ Signal sang Observable. Nếu danh mục đổi là phải tải lại ngay, có thể dùng `toObservable` để chuyển các cập nhật Signal thành luồng rồi tạo HTTP request cho từng giá trị được phát:

~~~ts
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { catchError, of, switchMap } from 'rxjs';

// Bên trong component có injection context.
// Giả sử category là một Signal<string> công khai:
readonly products = toSignal(
  toObservable(this.catalog.selectedCategory).pipe(
    switchMap(category =>
      this.http.get<Product[]>('/api/products', {
        params: { category },
      }).pipe(
        catchError(() => of([] as Product[])),
      ),
    ),
  ),
  { initialValue: [] as Product[] },
);
~~~

Đoạn trên minh họa **phương án khác**, giả định service phơi bày `selectedCategory` là Signal đọc được và component có `this.http` đã inject. Nó **không thể dán nguyên vào service của ví dụ trước** nếu chưa bổ sung API công khai cho Signal. Trường hợp này callback `switchMap(category => ...)` đã có giá trị danh mục đúng tại mỗi emission, vì thế **không cần `defer`** ở bên trong callback. `toObservable` phát theo cơ chế ổn định của Signal nên các lần cập nhật đồng bộ quá sát có thể được gộp, phù hợp với “đổi state thì lấy dữ liệu mới nhất”, không phù hợp để đếm từng thao tác nghiệp vụ.

## 5. `defer` với Promise: trì hoãn lời gọi tạo Promise

Một Promise thường bắt đầu tác vụ khi **hàm tạo Promise được gọi**. Chuyển Promise đã có sang Observable bằng `from` không làm tác vụ đó chạy muộn hơn.

~~~ts
import { defer, from } from 'rxjs';

function loadProfile(): Promise<Profile> {
  return fetch('/api/profile').then(response => {
    if (!response.ok) {
      throw new Error('Không tải được hồ sơ');
    }
    return response.json() as Promise<Profile>;
  });
}

// loadProfile() chạy ngay ở thời điểm khai báo:
const eagerPromise$ = from(loadProfile());

// loadProfile() chỉ được gọi khi subscribe:
const deferredPromise$ = defer(() => from(loadProfile()));
~~~

Ở đây, kiểu `Profile` là giao diện dữ liệu do ứng dụng định nghĩa. Cách viết trên chỉ minh họa cơ chế tạo nguồn, không phải khuôn mẫu bắt buộc cho HTTP trong Angular; với ứng dụng Angular, thường ưu tiên `HttpClient` để tận dụng cơ chế interceptors, xử lý lỗi và hủy theo Observable.

**Giới hạn về hủy:** `unsubscribe()` khỏi Observable bọc Promise có thể làm ngừng nhận kết quả tại subscriber, nhưng **không mặc nhiên hủy tác vụ Promise đã bắt đầu**. Ví dụ nếu dùng `fetch` thì muốn hủy yêu cầu mạng cần tích hợp `AbortController` hoặc một cơ chế hủy thích hợp. `defer` chỉ trì hoãn *việc khởi động*, không cung cấp cơ chế hủy Promise đang chạy.

### Đừng nhầm `defer` với “delay”

| Biểu thức | Điều gì được trì hoãn? |
| --- | --- |
| `of(value)` | Không trì hoãn tạo Observable; giá trị đã có; `of` thường phát đồng bộ lúc subscribe |
| `of(readState())` | **Không** trì hoãn việc gọi `readState()`; lời gọi chạy lúc định nghĩa |
| `defer(() => of(readState()))` | Trì hoãn việc gọi `readState()` đến lúc subscribe; `of` vẫn có thể phát đồng bộ |
| `timer(1000)` | Phát giá trị sau khoảng chờ theo scheduler |
| `source$.pipe(delay(1000))` | Trì hoãn các thông báo `next`/`complete` theo ngữ nghĩa toán tử; không tự trì hoãn việc tạo nguồn đầu vào |
| `from(startPromise())` | Promise bắt đầu khi gọi `startPromise()` |
| `defer(() => from(startPromise()))` | Gọi `startPromise()` tại subscription |

## 6. Ngữ nghĩa “mỗi lần subscribe”: retry, nhiều subscriber và chia sẻ nguồn

Khi dùng `defer`, phải quyết định **một lượt thực thi** nghĩa là gì. Mỗi subscription trực tiếp có thể khởi tạo một request mới, nhưng khi gắn các toán tử như `retry` hoặc `shareReplay`, số lần factory chạy có thể thay đổi.

### 6.1. `retry` có thể gọi lại factory

~~~ts
import { defer, of, retry, throwError } from 'rxjs';

let attempts = 0;

const flaky$ = defer(() => {
  attempts += 1;
  return attempts < 3
    ? throwError(() => new Error('Lỗi tạm thời'))
    : of('OK');
});

flaky$.pipe(
  retry({ count: 2 }),
).subscribe({
  next: value => console.log(value), // OK
  error: error => console.error(error),
});

console.log(attempts); // 3
~~~

`retry({ count: 2 })` cho phép tối đa **hai lần đăng ký lại sau lần đầu thất bại**. Vì nguồn `defer` được đặt trước `retry`, mỗi lần retry sẽ gọi lại factory. Nếu factory đọc state có thể đổi trong thời gian giữa các lần thử, lần retry có thể dùng giá trị khác ban đầu.

Điều đó đôi khi là ý định đúng, ví dụ cập nhật token đã làm mới. Nhưng nếu đang retry một thao tác cần giữ **đúng snapshot yêu cầu đầu tiên**, hãy chụp tham số trước chuỗi retry và dùng lại nó:

~~~ts
const requestForCategory = (category: string) =>
  http.get<Product[]>('/api/products', {
    params: { category },
  });

const result$ = reload$.pipe(
  switchMap(() => {
    const categoryAtRequest = selectedCategory();
    return requestForCategory(categoryAtRequest).pipe(
      retry({ count: 2 }),
    );
  }),
);
~~~

Trong ví dụ thứ hai, mỗi event reload lấy một snapshot category; các lần retry của event ấy tiếp tục dùng cùng category. Ở đây **không cần `defer`**, vì callback `switchMap` đã được chạy ngay khi có event và đã chủ động chụp state đúng thời điểm.

### 6.2. Nhiều subscriber có thể làm nhiều request

~~~ts
const products$ = defer(() =>
  http.get<Product[]>('/api/products', {
    params: { category: selectedCategory() },
  }),
);

const first = products$.subscribe();
const second = products$.subscribe();

// Nếu cả hai subscription được khởi tạo, factory chạy hai lần,
// thường dẫn đến hai HTTP request.
~~~

Điều này có thể là mong muốn nếu mỗi subscriber cần dữ liệu độc lập. Nếu nhiều phần UI cần **chia sẻ cùng một kết quả tải**, hãy cân nhắc một luồng được chia sẻ:

~~~ts
import { defer, shareReplay } from 'rxjs';

const sharedProducts$ = defer(() =>
  http.get<Product[]>('/api/products', {
    params: { category: selectedCategory() },
  }),
).pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
~~~

`shareReplay` cho phép các subscriber dùng chung một lần đăng ký upstream khi luồng được chia sẻ đang hoạt động, đồng thời có thể nhận lại giá trị gần nhất trong bộ đệm. Với nguồn HTTP hoàn tất, kết quả có thể được cache cho subscriber đến sau. **Chia sẻ/caching có thể làm factory không chạy lại ở lần subscribe sau**, nên không được giả định mọi subscriber của `sharedProducts$` đều đọc category mới tại lúc đăng ký.

Hãy làm rõ chính sách **cache, hết hạn, làm mới và chia sẻ** trước khi thêm `shareReplay`. Nếu cần refresh theo event, tạo luồng refresh và đặt việc chia sẻ ở cấp thích hợp, thay vì trông chờ một subscription mới sẽ luôn kích hoạt nguồn.

### 6.3. Đừng đặt tác động phụ không an toàn trong factory

Factory có thể chạy nhiều lần: từ hai subscriber, từ `retry` hoặc từ cơ chế khởi tạo lại luồng. Vì thế không nên dùng `defer` để thực hiện **ghi giao dịch**, **thanh toán** hoặc **ghi nhận sự kiện bắt buộc đúng một lần** nếu không có cơ chế kiểm soát.

- Với **đọc dữ liệu** hoặc tạo nguồn dựa trên state, factory theo subscription thường phù hợp.
- Với **ghi dữ liệu**, mỗi lần đăng ký lại có thể lặp thao tác. Cần xác định idempotency, transaction ID, xác nhận kết quả và chính sách retry phía máy chủ.
- Với sự kiện **phải xử lý mọi lần**, mô hình hóa event stream và chọn `concatMap`/`mergeMap` theo nghiệp vụ; `defer` không thay cho hàng đợi event.

## 7. Vòng đời subscription và hủy yêu cầu trong Angular

`defer` chỉ có ý nghĩa tại thời điểm **có subscriber**. Do đó cần biết chính xác ai là người subscribe và khi nào subscription kết thúc.

| Cách tiêu thụ | Thời điểm bắt đầu | Hủy / kết thúc |
| --- | --- | --- |
| Gọi `observable$.subscribe(...)` | Ngay khi câu lệnh subscribe chạy | Do bạn quản lý hoặc nguồn hoàn tất |
| `AsyncPipe` trong template | Khi view có pipe và Angular đăng ký nguồn | Angular tự quản lý khi view/pipe hủy hoặc nguồn đổi |
| `toSignal(observable$)` | **Ngay khi `toSignal` được gọi** | Mặc định được dọn theo injection context tạo Signal |
| `takeUntilDestroyed(destroyRef)` | Khi có subscription vào pipeline | Hoàn tất subscription khi `DestroyRef` bị hủy |
| `switchMap(() => deferred$)` | Mỗi khi outer phát và `switchMap` đăng ký vào inner | Inner trước bị unsubscribe khi outer phát giá trị mới |

Ví dụ nếu người dùng thay đổi truy vấn liên tục:

~~~ts
import { defer, switchMap } from 'rxjs';

const results$ = searchTerms$.pipe(
  switchMap(query =>
    defer(() =>
      http.get<Product[]>('/api/search', {
        params: { q: query },
      }),
    ),
  ),
);
~~~

Trong đoạn này, giá trị `query` là payload của **event truy vấn đã phát**. `switchMap` tạo và subscribe inner mới, đồng thời unsubscribe inner cũ. `defer` ở đây **không bắt buộc**, vì `http.get()` vốn cold và callback `switchMap` chạy khi mỗi truy vấn đến:

~~~ts
const equivalentForThisCase$ = searchTerms$.pipe(
  switchMap(query =>
    http.get<Product[]>('/api/search', {
      params: { q: query },
    }),
  ),
);
~~~

Với `HttpClient`, unsubscribe thường hủy request đang tiến hành ở client. Nó không thể bảo đảm máy chủ chưa xử lý request trước đó. Nếu người dùng nhập quá nhanh, có thể kết hợp `debounceTime` và `distinctUntilChanged` trước `switchMap` để giảm request. Các toán tử ấy xử lý **luồng theo thời gian**, còn `defer` xử lý **thời điểm tạo nguồn**.

**Lưu ý:** `defer` không phải lựa chọn để tự động xử lý mọi lần Signal thay đổi. Phản ứng với Signal đòi hỏi liên kết rõ ràng như `computed` cho state đồng bộ hoặc `toObservable(signal)` rồi sử dụng toán tử RxJS cho luồng.

## 8. Kiểm thử: quan sát đúng thời điểm và đúng số lần gọi

Với `defer`, kiểm thử nên chứng minh ba điều: **factory chưa chạy khi khai báo**, **chạy khi subscribe**, và **đọc lại state trên lần subscribe tiếp theo**.

### 8.1. Kiểm thử có thể chạy đồng bộ, không cần HTTP

~~~ts
import { defer, of } from 'rxjs';

// Trong một test case (Jasmine/Jest):
let selectedCategory = 'books';
let factoryCalls = 0;
const received: string[] = [];

const source$ = defer(() => {
  factoryCalls += 1;
  return of(selectedCategory);
});

expect(factoryCalls).toBe(0); // khai báo chưa gọi factory

selectedCategory = 'devices';
source$.subscribe(value => received.push(value));

expect(factoryCalls).toBe(1);
expect(received).toEqual(['devices']);

selectedCategory = 'games';
source$.subscribe(value => received.push(value));

expect(factoryCalls).toBe(2);
expect(received).toEqual(['devices', 'games']);
~~~

Test này cũng kiểm tra một thực tế quan trọng: `of` phát đồng bộ trong thời gian subscribe. Thời điểm “trì hoãn đến subscribe” **không đồng nghĩa** “phát bất đồng bộ”.

### 8.2. Kiểm tra rằng state đổi không tự tạo subscription mới

~~~ts
import { defer, of } from 'rxjs';

let state = 1;
let calls = 0;
const source$ = defer(() => {
  calls += 1;
  return of(state);
});

const results: number[] = [];
source$.subscribe(value => results.push(value));

state = 2;

expect(results).toEqual([1]);
expect(calls).toBe(1);

source$.subscribe(value => results.push(value));
expect(results).toEqual([1, 2]);
expect(calls).toBe(2);
~~~

Nếu một bài toán đòi tự cập nhật khi state thay đổi, test này sẽ phát hiện **thiếu nguồn event/luồng state**. Sửa bằng cách mô hình hóa luồng thay đổi state, không phải mong `defer` tự phát thêm giá trị.

### 8.3. Kiểm thử request bằng công cụ HTTP của Angular

Với Angular `HttpTestingController`, có thể kiểm tra **tham số của request được tạo khi subscribe**:

~~~ts
import { TestBed } from '@angular/core/testing';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { provideHttpClient } from '@angular/common/http';

TestBed.configureTestingModule({
  providers: [
    ProductCatalogService,
    provideHttpClient(),
    provideHttpClientTesting(),
  ],
});

const catalog = TestBed.inject(ProductCatalogService);
const httpMock = TestBed.inject(HttpTestingController);

// Chưa subscribe => chưa có HTTP request.
httpMock.expectNone('/api/products');

catalog.selectCategory('devices');
catalog.loadCurrentCategory$.subscribe();

const request = httpMock.expectOne(req =>
  req.url === '/api/products' &&
  req.params.get('category') === 'devices',
);
request.flush([]);

httpMock.verify();
~~~

Điểm cần chú ý: ví dụ test trên không dùng `toSignal`, nên không có đăng ký tự động từ component. Nó kiểm tra ranh giới factory ở service. Khi kiểm thử component sử dụng `toSignal`, việc tạo component có thể kích hoạt subscription và request đầu tiên ngay trong quá trình khởi tạo.

Nếu nhiều subscriber hoặc retry cùng tham gia, nên bổ sung assertion về **số request**, **subscription cleanup** và **hành vi khi refresh**; không chỉ kiểm tra giá trị cuối.

## 9. Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Đăng ký sau khi đổi bộ lọc nhưng API vẫn dùng bộ lọc cũ | Giá trị đã được đọc trước khi tạo Observable | Dùng `defer` để đọc state tại subscribe, hoặc tạo request mới khi phát event |
| Đổi Signal nhưng dữ liệu không tải lại | `defer` không tự lắng nghe Signal | Sử dụng `toObservable(signal)` + `switchMap` hoặc phát event reload rõ ràng |
| Trang tạo hai request giống nhau | Có hai subscription độc lập vào nguồn cold/deferred | Dùng một `toSignal`/`AsyncPipe` phù hợp hoặc chia sẻ bằng chính sách `shareReplay` |
| Đăng ký lại nhưng không thấy category mới | Nguồn đã `shareReplay` cache, subscription không tạo upstream mới | Thiết kế refresh/cache invalidation rõ ràng |
| Retry vô tình dùng tham số mới | Factory `defer` đọc lại state ở mỗi retry | Chụp tham số cho từng nghiệp vụ trước đoạn `retry` nếu phải giữ một snapshot |
| Promise chạy trước lúc subscribe | Đã gọi hàm trả Promise khi khai báo `from` | Dùng `defer(() => from(createPromise()))` |
| Nhầm `defer` với debounce hoặc hủy | `defer` chỉ dời lúc tạo nguồn | Dùng `debounceTime`, `switchMap`, cơ chế unsubscribe đúng nhu cầu |
| Factory chạy nhiều lần gây ghi trùng | Nhiều subscriber hoặc retry khởi chạy tác động phụ | Tách event/command, kiểm soát idempotency và vòng đời |

## 10. Bài tập tự luyện

**Bài 1 — Dự đoán kết quả.** Cho đoạn mã sau. Hãy dự đoán ba giá trị được in ra, rồi giải thích từng thời điểm đọc state.

~~~ts
import { defer, of } from 'rxjs';

let mode = 'light';
const immediate$ = of(mode);
const delayed$ = defer(() => of(mode));

mode = 'dark';

immediate$.subscribe(console.log);
delayed$.subscribe(console.log);

mode = 'system';
delayed$.subscribe(console.log);
~~~

**Bài 2 — Chẩn đoán HTTP.** Một service khởi tạo `readonly users$ = this.http.get('/api/users', { params: { team: this.team() } });`. Sau đó người dùng đổi team nhưng bấm tải vẫn nhận dữ liệu team cũ. Hãy nêu vì sao request chưa gửi lúc khai báo vẫn giữ team cũ và sửa bằng `defer`.

**Bài 3 — Lựa chọn công cụ.** Xem ba yêu cầu:

1. Chọn danh mục mới nhưng **chỉ tải khi nhấn “Tải lại”**.
2. Chọn danh mục mới và **tải ngay**; request cũ có thể hủy.
3. Gửi ba bản ghi đã được chấp nhận và **phải xử lý đủ ba theo thứ tự**.

Hãy chọn mô hình `defer`, `toObservable` + `switchMap`, hoặc event stream + `concatMap` phù hợp; giải thích vì sao dùng `switchMap` không phù hợp với yêu cầu thứ ba.

**Bài 4 — Kiểm thử factory.** Tạo một nguồn `defer` có bộ đếm `calls`. Chứng minh rằng khi chưa subscribe thì `calls = 0`; sau hai subscription trực tiếp, `calls = 2`. Sau đó thêm `shareReplay` và thảo luận vì sao số lần factory chạy có thể khác khi hai subscriber dùng chung subscription upstream.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Kết quả: `light`, `dark`, `system`. `immediate$` lưu giá trị tại lúc gọi `of`; `delayed$` đọc biến mỗi lần subscribe.
2. `this.team()` được gọi khi biểu thức tạo `HttpClient.get` chạy; giá trị tham số đã được xây dựng trước subscription. Sửa bằng `readonly users$ = defer(() => this.http.get('/api/users', { params: { team: this.team() } }));`.
3. (1) Event reload + `switchMap` vào Observable `defer` dùng category hiện tại. (2) `toObservable(category)` + `switchMap` HTTP. (3) Event stream + `concatMap`, vì `switchMap` có thể hủy request đã được chấp nhận.
4. Nguồn `defer` đơn thuần gọi factory mỗi subscription. Khi dùng `shareReplay`, các subscription có thể được gộp vào một nguồn upstream chung hoặc nhận giá trị cache, tùy vòng đời và cấu hình chia sẻ.

</details>

## Ghi nhớ

- **`defer(factory)` gọi factory khi có subscription**, và gọi lại mỗi lần nguồn chưa bị chia sẻ được subscribe.
- **Trì hoãn tạo nguồn** khác với **trì hoãn phát giá trị**. Với `defer(() => of(value))`, `of` vẫn có thể phát đồng bộ ngay lúc subscribe.
- **Angular `HttpClient` đã cold** ở khía cạnh request, nhưng các tham số truyền vào `get` có thể được đọc quá sớm. `defer` giúp đọc lại chúng tại lúc tạo request.
- **`defer` không tự theo dõi Signal**. Muốn cập nhật theo state, phải nối nguồn biến đổi state; muốn chỉ tải khi bấm nút, phải nối nguồn event reload.
- **Mỗi subscription, retry và cơ chế share/cache** ảnh hưởng đến số lần factory chạy. Cần kiểm thử cùng chính sách vòng đời, hủy request và tác động phụ.

Khi thiết kế luồng trong Angular, hãy hỏi: **“Dữ liệu này cần được chụp lúc khai báo, lúc có event, hay lúc subscribe?”** Nếu câu trả lời là **lúc subscribe**, `defer` là công cụ phù hợp để giữ trạng thái đầu vào nhất quán với thời điểm nguồn thực sự được sử dụng.
