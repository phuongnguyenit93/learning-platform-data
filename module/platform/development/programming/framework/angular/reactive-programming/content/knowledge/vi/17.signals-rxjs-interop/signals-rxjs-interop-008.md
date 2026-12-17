# Tránh tạo `toSignal` hoặc `toObservable` lặp lại trong đường render

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, chúng ta kết hợp **Angular Signals, RxJS và NgRx** để tổ chức trạng thái, luồng sự kiện, dữ liệu bất đồng bộ, hủy request lỗi thời và kiểm thử chuyển đổi trạng thái. Angular cung cấp hai cầu nối phổ biến từ gói `@angular/core/rxjs-interop`:

- `toSignal(observable$)`: biến một **Observable** thành một **Signal** có thể đọc đồng bộ.
- `toObservable(signal)`: biến một **Signal** thành **Observable** để phối hợp các toán tử RxJS.

Các cầu nối này rất hữu ích nhưng **không phải phép chuyển kiểu không tốn chi phí**. `toSignal` tạo subscription tới Observable khi được gọi; `toObservable` thiết lập cơ chế theo dõi nguồn Signal (thông qua effect và một luồng chuyển tiếp). Nếu tạo lại chúng trong đường render hoặc mỗi lần một hàm được gọi, ứng dụng có thể tạo nhiều subscription, request HTTP trùng, effect dư thừa và vòng đời khó kiểm soát.

Bài học thuộc chương **Signals và RxJS**, tập trung vào đề mục **“Tránh tạo toSignal hoặc toObservable lặp lại trong đường render”**.

Sau bài học, bạn có thể:

1. Giải thích **thời điểm khởi tạo, chi phí và vòng đời** của `toSignal`, `toObservable`.
2. Nhận diện anti-pattern tạo cầu nối trong **getter**, **phương thức được gọi từ template**, **`computed`**, **`effect`** hoặc một callback chạy lặp lại.
3. Thiết kế **một cầu nối ổn định** theo phạm vi component/service và dùng lại kết quả cho nhiều binding hoặc `computed` khác.
4. Phân biệt việc một Observable được **tạo mới** với việc một Observable **được subscribe lại**; hiểu vì sao HTTP cold có thể phát nhiều request.
5. Sử dụng `toSignal` với `initialValue`, cân nhắc `requireSync` và xử lý lỗi trước khi kết nối.
6. Dùng `toObservable` cùng `switchMap` để điều phối HTTP theo Signal hiện tại và tự dọn khi component bị hủy.
7. Kiểm thử số subscription, số HTTP request, hành vi khi input thay đổi và teardown.

## 1. “Đường render” trong Angular là gì?

Khi Angular cập nhật một view, nó đánh giá các biểu thức được sử dụng trong template. Việc này có thể diễn ra nhiều lần trong vòng đời cùng một instance component, kể cả khi người dùng không hề rời trang.

```html
<p>{{ title() }}</p>
<p>{{ courseCount() }}</p>
<button (click)="reload()">Tải lại</button>
```

Ở đây `title()` và `courseCount()` là **các Signal ổn định**, đọc giá trị đồng bộ. Việc gọi chúng trong template là cách sử dụng dự kiến.

Nhưng nếu template gọi một **getter** hoặc method vốn **tạo đối tượng cầu nối mới**, mỗi lần đánh giá biểu thức có thể trở thành một công việc có side effect:

```text
Angular đánh giá template
        │
        ▼
getter / template method
        │
        ▼
gọi toSignal(...) MỚI
        │
        ├── subscription #1 → HTTP #1
        ├── subscription #2 → HTTP #2
        └── subscription #3 → HTTP #3
```

Không có quy tắc “getter sẽ chỉ được gọi một lần”. Một biểu thức xuất hiện ở hai vị trí trong template cũng có thể được đánh giá nhiều lần; số lượt render còn phụ thuộc tương tác, change detection và cấu trúc view.

**Tóm lại:** template nên **đọc một Signal đã có**, không **khởi tạo cầu nối** mỗi lần template cần dữ liệu.

### 1.1. Một cầu nối ổn định là gì?

Một cầu nối ổn định có **danh tính không đổi** trong phạm vi chủ sở hữu:

```ts
@Component({
  selector: 'app-example',
  standalone: true,
  template: `<p>{{ currentCount() }}</p>`
})
export class ExampleComponent {
  private readonly service = inject(StatsService);

  // Tạo một lần theo vòng đời instance component.
  readonly currentCount = toSignal(this.service.count$, {
    initialValue: 0
  });
}
```

`StatsService` và các import Angular là thành phần giả định của ví dụ ngắn. Điều đáng chú ý là `toSignal(...)` nằm ở **field initializer**, không phải getter được tính lại.

Trong template, gọi `currentCount()` bao nhiêu lần cũng chỉ **đọc cùng Signal**; nó không tạo subscription HTTP mới vì việc đọc một Signal không tự gọi lại `toSignal`.

### 1.2. Sơ đồ đúng

```mermaid
flowchart LR
    O["Observable nguồn"] --> T["toSignal tạo MỘT lần"]
    T --> S["Signal ổn định"]
    S --> C1["computed: count"]
    S --> C2["computed: visibleItems"]
    S --> V1["Template binding A"]
    C1 --> V2["Template binding B"]
    C2 --> V3["Template binding C"]
```

Một Observable có thể được kết nối vào Angular bằng một `toSignal` trong phạm vi component. Nhiều nơi tiêu thụ chỉ **đọc** Signal này hoặc dẫn xuất từ nó. Không cần tạo thêm cầu nối cho mỗi thuộc tính hiển thị.

## 2. Hiểu chính xác chi phí của `toSignal`

### 2.1. `toSignal` subscribe ngay khi được tạo

Ví dụ:

```ts
import { inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';

interface Course {
  id: string;
  title: string;
}

// Các dòng sau thuộc field initializer trong một component.
private readonly http = inject(HttpClient);

readonly courses = toSignal(
  this.http.get<readonly Course[]>('/api/courses'),
  { initialValue: [] as readonly Course[] }
);
```

Khi Angular khởi tạo component và chạy `toSignal`, nó **subscribe** vào Observable HTTP. Với `HttpClient.get` thông thường, Observable là **cold**, nên subscription có thể khởi động request ngay cả khi template chưa đọc `courses()`.

Điều này khác với `computed`: `computed` là phép tính lazy và không tự subscribe HTTP.

### 2.2. Hai lời gọi `toSignal` là hai subscription riêng

```ts
// Cố tình minh họa điều không nên làm khi cùng một request.
const courses$ = http.get<readonly Course[]>('/api/courses');

const listSignal = toSignal(courses$, {
  initialValue: [] as readonly Course[]
});

const countSource = toSignal(courses$, {
  initialValue: [] as readonly Course[]
});
```

Mặc dù hai lời gọi dùng **cùng biến `courses$`**, chúng vẫn tạo **hai subscription**. Nếu `courses$` là cold HTTP Observable thông thường, có thể tạo hai request.

Đừng nhầm **cùng reference Observable** với **cùng subscription**. RxJS chỉ chia sẻ thực thi nguồn giữa nhiều subscriber khi nguồn đã có tính multicast hoặc được tổ chức dùng chung bằng `share`/`shareReplay` hay cache khác.

### 2.3. Một lần `toSignal`, nhiều phép dẫn xuất

```ts
import { computed } from '@angular/core';

readonly courses = toSignal(
  this.http.get<readonly Course[]>('/api/courses'),
  { initialValue: [] as readonly Course[] }
);

readonly count = computed(() => this.courses().length);

readonly published = computed(() =>
  this.courses().filter(course => course.published)
);

readonly publishedCount = computed(() =>
  this.published().length
);
```

Ở snippet này, giả định kiểu `Course` có thuộc tính `published: boolean`. Cả `count`, `published` và `publishedCount` đều đọc từ **một Signal `courses`**, không tạo thêm HTTP.

Phép dẫn xuất thuộc về `computed`, không phải một `toSignal` mới cho từng phép tính.

### 2.4. Vòng đời của subscription do `toSignal` sở hữu

Thông thường `toSignal` được tạo trong **injection context** của component/service. Angular sử dụng phạm vi DI tương ứng để dọn subscription khi chủ sở hữu bị hủy.

- Tạo trong **component**: thường dọn cùng component.
- Tạo trong **service phạm vi component/route**: theo vòng đời injector/service phù hợp.
- Tạo trong **singleton service ở root**: subscription có thể tồn tại đến khi scope root kết thúc, lâu hơn một màn hình.

Tùy chọn `manualCleanup` tồn tại cho trường hợp muốn tự kiểm soát thời điểm hoàn tất/hủy, nhưng không nên bật vô điều kiện để “tránh lỗi injection context”. Một luồng vô hạn với vòng đời không rõ có thể giữ tài nguyên rất lâu.

**Quan trọng:** `toSignal` không trả về một Subscription để bạn gọi `unsubscribe()` mỗi khi đọc xong; nó trả **Signal ổn định** để dùng xuyên suốt phạm vi sở hữu.

## 3. Hiểu chính xác chi phí của `toObservable`

`toObservable` biến việc **thay đổi một Signal** thành các emission của Observable. Bên trong, Angular dùng cơ chế theo dõi Signal bằng **effect** và một luồng có khả năng chuyển giá trị mới nhất đến subscriber.

```ts
import { signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, map } from 'rxjs';

// Đặt trong field initializer của component/service có injection context.
readonly keyword = signal('');

private readonly keyword$ = toObservable(this.keyword).pipe(
  map(value => value.trim()),
  distinctUntilChanged()
);
```

Ở đây:

- `keyword` là **nguồn sự thật** có thể ghi.
- `toObservable(this.keyword)` tạo cầu nối **một lần**.
- Các toán tử RxJS xử lý emission mà cầu nối tạo ra.
- Nhiều subscriber cùng dùng `keyword$` không cần tạo một `toObservable` khác.

### 3.1. Tạo lại `toObservable` không nhất thiết tạo HTTP ngay

Cần phân biệt chính xác:

| Hành động | Điều có thể xảy ra |
| --- | --- |
| Gọi `toObservable(signal)` một lần | Thiết lập một effect theo dõi Signal và Observable chuyển tiếp |
| Gọi `toObservable(signal)` nhiều lần | Tạo nhiều cầu nối/effect độc lập, tốn tài nguyên và khó theo dõi vòng đời |
| Subscribe một `toObservable(signal)` | Nhận emission từ cầu nối đó |
| Dùng cầu nối làm nguồn trước `switchMap(http.get)` rồi subscribe | Các emission có thể tạo HTTP |
| Dùng nhiều cầu nối riêng biệt làm nguồn cho nhiều pipeline HTTP | Có thể tạo nhiều request trùng khi nguồn thay đổi |

Bản thân việc tạo `toObservable` **không đồng nghĩa mỗi lần tạo đều gửi HTTP**. HTTP chỉ phát sinh khi có pipeline/consumer thực sự thực thi yêu cầu. Tuy nhiên tạo nhiều cầu nối là thừa, đặc biệt nếu các cầu nối đó đều được subscribe về sau.

### 3.2. `toObservable` không phát mọi lần `set` một cách đồng bộ

Ví dụ:

```ts
readonly query = signal('');
readonly query$ = toObservable(this.query);

changeQuery(): void {
  this.query.set('a');
  this.query.set('an');
  this.query.set('angular');
}
```

Đừng giả định `query$` chắc chắn phát tuần tự `'a'`, `'an'`, `'angular'` trong cùng call stack. `toObservable` cập nhật theo cơ chế ổn định/lập lịch Signal của Angular; nhiều lần thay đổi đồng bộ có thể được gom, và consumer chỉ nhìn thấy giá trị cuối.

Lần phát đầu, **nếu giá trị đã được cầu nối ghi nhận**, có thể được chuyển cho subscriber theo cách đồng bộ; những emission tiếp theo liên quan lần thay đổi Signal phụ thuộc quá trình ổn định, không được cam kết đồng bộ với `set`.

Nếu nghiệp vụ phải ghi nhận **mọi lần bấm** hoặc **mọi lệnh ghi**, luồng sự kiện/action mới là nơi phù hợp; không dùng `toObservable(signal)` như nhật ký chắc chắn chứa mọi giá trị trung gian.

### 3.3. Vòng đời của effect bên trong `toObservable`

Cầu nối thường được gắn với injection context mà nó được tạo. Nếu tạo `toObservable` nhiều lần ở scope sống lâu, các effect theo dõi có thể tồn tại lâu hơn mức cần thiết dù UI đã không còn subscribe ở một thời điểm nào đó.

Khác với `toSignal` vốn tạo **subscription tới nguồn Observable**, `toObservable` tạo **cơ chế theo dõi Signal**. Đây là hai loại chi phí khác nhau, và là lý do không nên coi hai API như hàm chuyển đổi thuần có thể gọi tùy ý trong template.

## 4. Anti-pattern: tạo `toSignal` trong getter hoặc hàm template

### 4.1. Getter không phải nơi khởi tạo subscription

```ts
import { Component, Injector, Signal, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';

interface Product {
  id: string;
  name: string;
}

@Component({
  selector: 'app-bad-products',
  standalone: true,
  template: `<p>{{ products().length }} sản phẩm</p>`
})
export class BadProductsComponent {
  private readonly http = inject(HttpClient);
  private readonly injector = inject(Injector);

  // SAI: getter được template đọc nhiều lần.
  get products(): Signal<readonly Product[]> {
    return toSignal(
      this.http.get<readonly Product[]>('/api/products'),
      {
        initialValue: [] as readonly Product[],
        injector: this.injector
      }
    );
  }
}
```

Mỗi lần `products` getter chạy, nó tạo một Observable HTTP mới và cố khởi tạo `toSignal` mới. Việc truyền `injector` làm rõ ngữ cảnh DI **không sửa vấn đề cấu trúc**: các cầu nối/subscription vẫn bị tạo lại. Trong một số ngữ cảnh render/reactive, việc gọi API tạo cầu nối có thể còn bị Angular từ chối.

**Vì sao có `products().length`?** Getter trả một Signal, rồi template gọi Signal đó. Về cú pháp có thể trông giống một field Signal thông thường, nhưng identity của Signal **không ổn định**.

### 4.2. Cách đúng: tạo một lần tại field initializer

```ts
import { Component, computed, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-products',
  standalone: true,
  template: `
    <p>{{ count() }} sản phẩm</p>
    @for (product of products(); track product.id) {
      <p>{{ product.name }}</p>
    }
  `
})
export class ProductsComponent {
  private readonly http = inject(HttpClient);

  readonly products = toSignal(
    this.http.get<readonly Product[]>('/api/products'),
    { initialValue: [] as readonly Product[] }
  );

  readonly count = computed(() => this.products().length);
}
```

Ở đây `products` được tạo **một lần mỗi component instance**. Những lần đọc `products()` hoặc `count()` là đọc Signal, không subscribe HTTP mới.

### 4.3. “Chuyển sang method” không giải quyết được

```ts
// Vẫn sai nếu template gọi method này:
makeProductsSignal() {
  return toSignal(this.http.get('/api/products'), {
    initialValue: []
  });
}
```

Method có thể chạy mỗi lần view đánh giá `makeProductsSignal()`. Ngoài nguy cơ tạo nhiều subscription, gọi `toSignal` ngoài injection context hợp lệ có thể gây lỗi nếu không truyền `Injector`.

**Không nên** giải quyết bằng cách tiêm một Injector rồi tiếp tục gọi `makeProductsSignal()` liên tục. Giải pháp là **chuyển thời điểm tạo cầu nối ra khỏi đường render**, giữ kết quả ở field/service có chủ sở hữu rõ ràng.

## 5. Anti-pattern: tạo `toObservable` trong getter, `computed` hoặc `effect`

### 5.1. Getter trả Observable mới từ cùng một Signal

```ts
import { Injector, inject, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

readonly query = signal('');
private readonly injector = inject(Injector);

// Không nên:
get query$() {
  return toObservable(this.query, {
    injector: this.injector
  });
}
```

Nếu template dùng `query$ | async` hoặc service khác đọc getter nhiều lần, mỗi lần lại tạo một Observable và **một effect cầu nối mới**. `AsyncPipe` còn có thể gặp các identity khác nhau và phải unsubscribe/resubscribe không cần thiết.

Cách đúng:

```ts
readonly query = signal('');

// Tạo cầu nối MỘT lần.
readonly query$ = toObservable(this.query);
```

### 5.2. Không tạo `toSignal` trong `computed`

```ts
// Anti-pattern và có thể bị Angular báo lỗi reactive context:
const data = computed(() =>
  toSignal(loadData$(selectedId()), {
    initialValue: null
  })()
);
```

Hàm `computed` phải là phép **dẫn xuất thuần**, không được tạo subscription mới mỗi lần dependency thay đổi. Angular có kiểm tra việc tạo cầu nối trong reactive context; trường hợp như `toSignal` trong `computed` có thể bị báo lỗi **NG0602**.

Ngoài lỗi ngữ cảnh, thiết kế trên còn không có một vùng sở hữu rõ ràng cho các subscription được tạo mỗi lần ID thay đổi.

Cách đúng là chuyển dependency trước khi tạo cầu nối, chỉ khởi tạo cầu nối ở một nơi:

```ts
readonly selectedId = signal('p1');

private readonly selectedId$ = toObservable(this.selectedId);

readonly data = toSignal(
  this.selectedId$.pipe(
    switchMap(id => loadData$(id))
  ),
  { initialValue: null }
);
```

`loadData$(id)` là hàm giả định trả `Observable<Data>`. `switchMap` quản lý inner Observable theo ID mới; `toSignal` chỉ được tạo một lần.

### 5.3. Không tạo `toObservable` trong `computed`

```ts
// Không nên: mỗi lần tính dẫn xuất lại cố tạo effect mới.
const request$ = computed(() =>
  toObservable(query)
);
```

`computed` không phải nơi tạo cầu nối theo dõi mới; `toObservable` cần injection context và dùng effect nội bộ, nên việc gọi trong một reactive context có thể bị cấm. Thậm chí nếu có cách “ép” qua Injector thì đây vẫn là thiết kế thừa.

Nếu chỉ cần dẫn xuất đồng bộ từ `query`:

```ts
const normalizedQuery = computed(() =>
  query().trim().toLowerCase()
);
```

Nếu cần RxJS, chuyển **chính Signal đã tạo** thành Observable **một lần**:

```ts
const normalizedQuery$ = toObservable(normalizedQuery);
```

### 5.4. Không tạo `toObservable` trong mỗi lần `effect` chạy

```ts
// Không nên: khi userId đổi sẽ tạo thêm cầu nối theo dõi.
effect(() => {
  const id = userId();
  const id$ = toObservable(userId);
  id$.subscribe(...);
});
```

Đoạn này còn có subscription thủ công không có teardown. Những lần effect chạy tiếp theo có thể tạo nhiều subscription và cầu nối mới.

Thay bằng một luồng duy nhất:

```ts
readonly userId = signal('u1');

private readonly userId$ = toObservable(this.userId);

readonly profile = toSignal(
  this.userId$.pipe(
    switchMap(id =>
      this.api.getProfile(id).pipe(
        catchError(() => of(null))
      )
    )
  ),
  { initialValue: null }
);
```

Trong phiên bản này, `catchError` ở **bên trong từng inner HTTP**: một lần tải profile thất bại phát `null` nhưng không chấm dứt luồng `userId$`. Nếu đặt `catchError` ra ngoài `switchMap` và trả `of(null)`, toàn bộ pipeline có thể hoàn tất sau một lỗi, khiến ID mới không còn được tải.

## 6. Vị trí tạo cầu nối theo phạm vi sở hữu

Không có một vị trí duy nhất đúng cho mọi ứng dụng. Quan trọng là **mỗi cầu nối được tạo có chủ sở hữu**, được tạo ở thời điểm hợp lý và không nhân lên chỉ vì render.

| Vị trí | Phù hợp khi | Cảnh báo |
| --- | --- | --- |
| Field initializer của component | Cần một nguồn hoặc Signal dùng suốt đời component | Tạo một lần cho mỗi component instance |
| Constructor trong injection context | Cần điều kiện setup ban đầu, tài nguyên hoặc logic DI | Không đặt setup trong method gọi từ template |
| Service `providedIn: 'root'` | Cần chia sẻ nguồn thật sự cho toàn ứng dụng | Scope sống lâu; dữ liệu riêng tư cần khóa/phân quyền/xóa cache |
| Service cung cấp tại component/route | Cần chia sẻ trong một feature có vòng đời giới hạn | Các component khác scope có thể vẫn có instance riêng |
| Method xử lý sự kiện | Gọi action hoặc thay đổi Signal nguồn | Không tạo `toSignal` mới cho mỗi click nếu cần một luồng lâu dài |
| Getter/template expression | Chỉ đọc Signal đã có, phép tính rẻ | Không tạo cầu nối hoặc subscription |
| Hàm `computed` | Dẫn xuất thuần từ Signals | Không subscribe HTTP, không tạo `toSignal/toObservable` |
| `ngOnChanges` | Có thể cập nhật một nguồn/Signal hoặc kiểm tra input | Không tạo cầu nối mới mỗi lần input thay đổi |

### 6.1. Không hiểu “tạo một lần” là singleton toàn ứng dụng

Một field initializer được chạy **mỗi khi Angular tạo một component instance**. Nếu có ba instance `<app-product-card>`, mỗi instance sẽ có state và subscription của riêng nó — đó có thể là điều đúng.

Nếu cả ba card cần **cùng một HTTP response**, đưa nguồn dùng chung lên một service/facade có phạm vi thích hợp hoặc một cache theo khóa; không phải chỉ dựa vào việc từng component đều có một field `toSignal`.

Ví dụ một trang dùng chung dữ liệu đã tải:

```ts
@Injectable({ providedIn: 'root' })
export class CatalogFacade {
  private readonly http = inject(HttpClient);

  readonly courses = toSignal(
    this.http.get<readonly Course[]>('/api/courses'),
    { initialValue: [] as readonly Course[] }
  );
}
```

`@Injectable`, `inject`, `HttpClient`, `toSignal` và kiểu `Course` cần được import trong file thực tế. Facade trên tạo một Signal theo vòng đời instance service.

**Đánh đổi:** singleton root có thể giữ dữ liệu lâu hơn màn hình, và quá trình subscribe có thể bắt đầu ngay khi service được tạo. Nó không tự có TTL, refetch, cache theo tham số hoặc cơ chế xử lý lỗi. Nếu dữ liệu phụ thuộc người dùng/tenant, cache phải được phân vùng hoặc xóa khi danh tính thay đổi.

### 6.2. Khi người dùng chưa mở vùng giao diện có cần fetch không?

Vì `toSignal` subscribe ngay khi được tạo, một field trong component cha có thể fetch dù vùng dữ liệu đang ẩn. Nếu yêu cầu là **chỉ tải khi thực sự mở panel**, có thể:

- Đặt cầu nối trong **component con** chỉ được tạo khi `@if (open())` hiển thị panel.
- Dùng **`AsyncPipe`** tại view có lifecycle rõ ràng để subscribe khi view tồn tại.
- Dùng một **luồng kích hoạt tải** để mở/đóng inner Observable qua RxJS.
- Dùng cơ chế resource hoặc facade với chủ sở hữu và điều kiện kích hoạt rõ.

Không đặt `toSignal` bên trong nhánh `@if` dưới dạng method gọi từ template để “lười tải”: việc tạo lại cầu nối theo mỗi lần đánh giá template vẫn là anti-pattern.

## 7. Ví dụ Angular hoàn chỉnh: một pipeline cho tìm kiếm khóa học

Giả sử màn hình tìm kiếm có nguồn `query` do người dùng nhập. Backend giả định:

```text
GET /api/courses?q=<keyword>
Response: Course[]
```

Yêu cầu:

- Người dùng gõ → cập nhật Signal nguồn.
- Đợi 250 ms rồi tìm kiếm; bỏ chuỗi trùng.
- HTTP cho từ khóa mới thay thế subscription của từ khóa cũ.
- Hiển thị `idle / loading / ready / error`.
- Mỗi component tạo **một `toObservable` cho query** và **một `toSignal` cho kết quả**.
- Template đọc `state()`, `visibleCourses()`, `resultCount()` mà **không tạo thêm request**.
- Khi component bị hủy, subscription của pipeline được dọn.

Ví dụ dùng Angular 19+ standalone component, Signals, RxJS và `HttpClient`. Ứng dụng cần cấu hình `provideHttpClient()`; endpoint và model là minh họa.

### 7.1. Sơ đồ luồng

```mermaid
flowchart LR
    Q["query: writable Signal"] --> A["toObservable(query) - MỘT lần"]
    A --> N["trim / debounce / distinct"]
    N --> S["switchMap"]
    S --> H["HttpClient GET"]
    H --> ST["Observable<LoadState>"]
    ST --> T["toSignal - MỘT lần"]
    T --> C1["computed: visibleCourses"]
    T --> C2["computed: resultCount"]
    T --> U["Template: state()"]
    C1 --> U
    C2 --> U
```

### 7.2. Component

```ts
import { Component, computed, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
  readonly published: boolean;
}

type LoadState =
  | { kind: 'idle'; query: string; courses: readonly Course[] }
  | { kind: 'loading'; query: string; courses: readonly Course[] }
  | { kind: 'ready'; query: string; courses: readonly Course[] }
  | { kind: 'error'; query: string; courses: readonly Course[]; message: string };

const INITIAL_STATE: LoadState = {
  kind: 'idle',
  query: '',
  courses: []
};

@Component({
  selector: 'app-course-search',
  standalone: true,
  template: `
    <label>
      Tìm khóa học
      <input
        #searchBox
        [value]="query()"
        (input)="query.set(searchBox.value)"
        placeholder="Nhập tên khóa học"
      />
    </label>

    @if (state(); as current) {
      @if (current.kind === 'idle') {
        <p>Nhập từ khóa để bắt đầu.</p>
      } @else if (current.kind === 'loading') {
        <p>Đang tìm "{{ current.query }}"...</p>
      } @else if (current.kind === 'error') {
        <p role="alert">{{ current.message }}</p>
      } @else {
        <p>{{ resultCount() }} khóa học đã xuất bản.</p>
        <ul>
          @for (course of visibleCourses(); track course.id) {
            <li>{{ course.title }}</li>
          } @empty {
            <li>Không có khóa học phù hợp.</li>
          }
        </ul>
      }
    }
  `
})
export class CourseSearchComponent {
  private readonly http = inject(HttpClient);

  // 1. Nguồn sự thật duy nhất cho input.
  readonly query = signal('');

  // 2. Cầu nối Signal -> RxJS ổn định, tạo một lần.
  private readonly query$ = toObservable(this.query);

  // 3. Observable điều phối một cách tường minh.
  private readonly loadState$ = this.query$.pipe(
    map(value => value.trim()),
    debounceTime(250),
    distinctUntilChanged(),
    switchMap(query => {
      if (!query) {
        return of<LoadState>({
          kind: 'idle',
          query,
          courses: []
        });
      }

      return this.http.get<readonly Course[]>('/api/courses', {
        params: { q: query }
      }).pipe(
        map((courses): LoadState => ({
          kind: 'ready',
          query,
          courses
        })),
        startWith({
          kind: 'loading',
          query,
          courses: []
        } as LoadState),
        // Lỗi của một request không kết thúc luồng query dài hạn.
        catchError(() => of<LoadState>({
          kind: 'error',
          query,
          courses: [],
          message: 'Không thể tải khóa học. Hãy thử lại.'
        }))
      );
    })
  );

  // 4. Cầu nối RxJS -> Signal ổn định, tạo một lần.
  readonly state = toSignal(this.loadState$, {
    initialValue: INITIAL_STATE
  });

  // 5. Giá trị dẫn xuất thuần từ Signal kết quả.
  readonly visibleCourses = computed(() => {
    const current = this.state();

    return current.kind === 'ready'
      ? current.courses.filter(course => course.published)
      : [];
  });

  readonly resultCount = computed(() =>
    this.visibleCourses().length
  );
}
```

### 7.3. Tại sao đây là thiết kế đúng?

- **Hai cầu nối có identity ổn định.** `query$` và `state` được tạo một lần trong field initializer, không được khởi tạo khi template chạy.
- **Một chủ sở hữu nguồn.** `query` là Signal ghi; kết quả HTTP đi vào `state`. Các dẫn xuất chỉ đọc `state()`.
- **Một cây subscription.** `toSignal` subscribe `loadState$`, vốn dùng `query$` và `switchMap` để quản lý inner HTTP.
- **Không có `subscribe` lồng nhau.** Các operator quản lý hủy/complete/error theo một pipeline.
- **Không nhân bản trạng thái.** `visibleCourses` và `resultCount` là `computed`, nên không cần `effect` hoặc `BehaviorSubject` để đồng bộ dữ liệu.
- **Template chỉ đọc.** Mỗi lượt render chỉ đọc các Signal đã được tạo.

**Lưu ý về thời gian:** `toObservable` có thể phát sau khi Signal ổn định; `debounceTime(250)` tiếp tục đợi. Một request cũ có thể hoàn tất trong lúc người dùng vừa bắt đầu gõ từ khóa mới **nhưng giá trị mới chưa vào `switchMap`**. Với UX cần vô hiệu hóa kết quả cũ ngay khi gõ, đánh dấu truy vấn hiện tại là stale từ nguồn input thô hoặc thêm tín hiệu hủy phù hợp.

### 7.4. Khi kết quả HTTP trả `[]`

`GET` thành công nhưng không tìm được khóa học có thể trả mảng rỗng. Đây là trạng thái `ready` với `courses: []`, **không phải lỗi**. Trong template, `@empty` xử lý trường hợp này.

`catchError` được đặt bên trong mỗi HTTP inner nên nếu request cho `angular` lỗi, luồng query vẫn sống và người dùng có thể nhập `rxjs` để thử lại theo truy vấn mới. Nếu đặt `catchError` bên ngoài `switchMap` và chuyển lỗi thành một `of(errorState)`, pipeline dài hạn có thể hoàn tất sau lỗi đầu.

### 7.5. Ngăn request cũ ghi đè kết quả mới

`switchMap` unsubscribe inner cũ khi query mới được phát; phản hồi từ subscription cũ đã bị hủy không được chuyển tiếp vào `state$`.

Tuy nhiên:

- Giá trị cũ **đã phát trước** khi query mới tới vẫn có thể đã được hiển thị.
- Hủy HTTP ở client không bảo đảm server ngừng xử lý hoặc hoàn tác side effect.
- Với lệnh ghi cần hoàn thành, không chọn `switchMap` chỉ vì nó giải quyết tốt tìm kiếm; cân nhắc `concatMap`/`mergeMap`/`exhaustMap` theo nghiệp vụ.

## 8. Nhiều binding và nhiều component: khi nào cần chia sẻ?

### 8.1. Nhiều binding trong một component

Một component có:

```html
<p>{{ state().kind }}</p>
<p>{{ resultCount() }}</p>
@for (item of visibleCourses(); track item.id) {
  <p>{{ item.title }}</p>
}
```

không tạo ra ba HTTP chỉ vì có ba binding. Cả ba đọc **cùng cây Signal đã được tạo**, và các `computed` chỉ dẫn xuất đồng bộ.

Ngược lại, nếu `resultCount` là getter tạo `toSignal(http.get(...))`, mỗi lượt render có thể tạo HTTP mới. Sự khác biệt là **đọc một cầu nối** so với **tạo một cầu nối**.

### 8.2. Nhiều component instance

Ba instance `CourseSearchComponent` độc lập đương nhiên có thể có ba `query`, ba `toObservable` và ba `toSignal`. Đây không nhất thiết là lỗi: mỗi instance có bộ lọc riêng.

Nếu cả ba cần **cùng tài nguyên backend**, một facade/service hoặc cache theo khóa giúp gộp nguồn thích hợp. Không nên “sửa” bằng cách chuyển mọi Signal sang singleton root khi các instance cần giữ state riêng.

### 8.3. `shareReplay` có thể tránh HTTP trùng, nhưng không thay kỷ luật cầu nối

```ts
import { shareReplay } from 'rxjs';

const sharedCourses$ = http.get<Course[]>('/api/courses').pipe(
  shareReplay({
    bufferSize: 1,
    refCount: true
  })
);
```

Nhiều subscription vào **cùng Observable `sharedCourses$`** có thể dùng chung request và nhận replay kết quả. Nhưng:

1. Nếu mỗi method tạo `http.get(...).pipe(shareReplay(...))` **mới** thì hai lần gọi vẫn có hai Observable chia sẻ **khác nhau**, không tự gộp theo khóa.
2. Nhiều lời gọi `toSignal(sharedCourses$)` vẫn tạo nhiều Signal và subscription tới nguồn chia sẻ, dù nguồn có thể chỉ thực thi HTTP một lần.
3. Nếu HTTP phụ thuộc `q`, cần cache `Map<Key, Entry>` hoặc mô hình dữ liệu theo key; `shareReplay(1)` của một luồng tìm kiếm không giữ mọi query.
4. `refCount: true` không có nghĩa tự có TTL/invalidation hoặc bảo đảm dữ liệu luôn mới.

**Ưu tiên:** nếu một component chỉ cần một trạng thái kết quả, hãy tạo **một `toSignal`** rồi dùng lại. Dùng `shareReplay` khi thực sự có nhiều consumer Observable; dùng keyed cache khi thật sự cần tái sử dụng nhiều truy vấn.

### 8.4. `AsyncPipe` có phải giải pháp thay thế?

Nếu chỉ cần đọc **Observable** trong template, `AsyncPipe` có thể phù hợp và tự quản lý subscription theo view:

```ts
import { AsyncPipe } from '@angular/common';

@Component({
  selector: 'app-course-list',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (courses$ | async; as courses) {
      <p>Có {{ courses.length }} khóa học.</p>
    }
  `
})
export class CourseListComponent {
  private readonly http = inject(HttpClient);

  // Observable cũng nên có identity ổn định.
  readonly courses$ = this.http.get<Course[]>('/api/courses');
}
```

`AsyncPipe` không bắt buộc bạn tạo `toSignal` nếu view chỉ cần Observable. Nhưng vẫn nên tránh getter trả **Observable mới** ở mỗi lượt render, vì `AsyncPipe` có thể unsubscribe/resubscribe khi đầu vào đổi identity.

`AsyncPipe` còn phụ thuộc lifecycle của view: nếu view bị phá hủy và tạo lại, cold HTTP có thể được subscribe lại. Khi cần cache hoặc chia sẻ request bền hơn một view, hãy đặt nguồn ở scope phù hợp và chọn chiến lược chia sẻ có chủ đích.

## 9. Đặt cầu nối trong `@for` hoặc mỗi dòng dữ liệu: cân nhắc phạm vi

Một lỗi hay xảy ra trong bảng nhiều hàng:

```ts
// Không nên nếu gọi từ template cho mọi row/render.
detailsFor(rowId: string) {
  return toSignal(
    this.http.get('/api/items/' + encodeURIComponent(rowId)),
    {
      injector: this.injector,
      initialValue: null
    }
  );
}
```

Mỗi dòng và mỗi lượt đánh giá biểu thức có thể tạo cầu nối mới. Nếu bảng có 200 dòng, chi phí request/subscription có thể tăng nhanh.

### 9.1. Tách trách nhiệm theo component con

Một thiết kế hợp lý nếu mỗi hàng thật sự cần tải riêng là có **component con với input ID**, tự tạo một pipeline ổn định trong vòng đời của từng hàng:

```ts
import { Component, inject, input } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { catchError, of, switchMap } from 'rxjs';

interface ItemDetails {
  id: string;
  description: string;
}

@Component({
  selector: 'app-item-row',
  standalone: true,
  template: `
    @if (details(); as data) {
      <p>{{ data.description }}</p>
    } @else {
      <p>Chưa có thông tin.</p>
    }
  `
})
export class ItemRowComponent {
  private readonly http = inject(HttpClient);

  readonly itemId = input.required<string>();

  // Một cầu nối cho một instance row.
  private readonly itemId$ = toObservable(this.itemId);

  readonly details = toSignal(
    this.itemId$.pipe(
      switchMap(id =>
        this.http.get<ItemDetails>(
          '/api/items/' + encodeURIComponent(id)
        ).pipe(
          catchError(() => of<ItemDetails | null>(null))
        )
      )
    ),
    { initialValue: null as ItemDetails | null }
  );
}
```

Trong component cha:

```html
@for (item of items(); track item.id) {
  <app-item-row [itemId]="item.id" />
}
```

Với cách này, mỗi **row component** có một cầu nối theo lifecycle riêng. Khi Angular tái sử dụng instance row và input ID đổi, `toObservable` phát ID mới, `switchMap` thay inner HTTP.

**Lưu ý:** nhiều hàng vẫn có thể tạo **nhiều request độc lập hợp lệ**. Nếu muốn giới hạn concurrency, lazy-load theo viewport hoặc dùng cache theo ID, phải thiết kế ở cấp danh sách/facade. “Không tạo trong render” không đồng nghĩa “chỉ được có một request trong cả ứng dụng”.

### 9.2. Cân nhắc không fetch cho mỗi hàng nếu có API batch

Khi có hàng trăm item và backend hỗ trợ `GET /api/items?ids=...`, một request batch hoặc cache theo ID có thể phù hợp hơn việc tạo HTTP cho từng hàng. Chọn kiến trúc theo số lượng dữ liệu, giới hạn mạng và cách component thực sự được dùng.

### 9.3. Input `required` và thời điểm đọc

Trong row component, `itemId = input.required<string>()` có thể chưa được Angular gán trong constructor/field initializer. Đừng chụp `const initialId = this.itemId()` khi khởi tạo. `toObservable(this.itemId)` thiết lập việc theo dõi và giá trị được đọc khi hiệu ứng cập nhật thích hợp đã có input; đây là một lý do chuyển input động thành Observable, thay vì giữ snapshot ban đầu.

## 10. `initialValue`, `requireSync` và xử lý lỗi của `toSignal`

### 10.1. Observable bất đồng bộ chưa có giá trị tại lúc tạo

HTTP không trả dữ liệu ngay tại thời điểm subscribe. Vì thế:

```ts
const courses = toSignal(
  http.get<readonly Course[]>('/api/courses')
);
// Kiểu thường là Signal<readonly Course[] | undefined>.
// courses() có thể là undefined trước khi response đến.
```

Nếu dùng:

```ts
const courses = toSignal(
  http.get<readonly Course[]>('/api/courses'),
  { initialValue: [] as readonly Course[] }
);
// Template có thể đọc courses() ngay; lúc đầu là [].
```

**Đánh đổi:** `initialValue: []` khiến UI không tự phân biệt “chưa tải” với “đã tải và không có kết quả”. Khi cần hiển thị loading/error, nên dùng union trạng thái như `idle / loading / ready / error`, không chỉ một mảng trống.

### 10.2. `requireSync: true` dành cho nguồn phát đồng bộ

```ts
import { BehaviorSubject } from 'rxjs';

const state$ = new BehaviorSubject(42);

const value = toSignal(state$, {
  requireSync: true
});

// value() có kiểu number, vì state$ phát đồng bộ khi subscribe.
```

`requireSync: true` là một **khẳng định hợp đồng nguồn Observable**: phải có giá trị đồng bộ trong lúc subscribe. Nếu nguồn không đáp ứng (ví dụ HTTP hoặc một pipeline có `debounceTime`), có thể phát sinh lỗi runtime. Không dùng `requireSync` để “ép HTTP nhanh hơn” hoặc để né `initialValue`.

Đặc biệt, nguồn `toObservable(signal)` không phải lúc nào cũng phát đồng bộ ngay khi bạn subscribe, vì emission của Signal liên quan lịch ổn định. Không mặc định ghép `toSignal(toObservable(signal), { requireSync: true })`.

### 10.3. Lỗi Observable khi đi vào `toSignal`

Nếu Observable nguồn phát `error` không được xử lý, việc đọc Signal kết quả có thể throw lỗi đó. Với UI dài hạn, tốt hơn là chuyển lỗi thành **giá trị trạng thái** trước `toSignal`:

```ts
import { catchError, map, of } from 'rxjs';

type ResultState<T> =
  | { kind: 'loaded'; data: T }
  | { kind: 'error'; message: string };

const state = toSignal(
  http.get<Course[]>('/api/courses').pipe(
    map((data): ResultState<Course[]> => ({
      kind: 'loaded',
      data
    })),
    catchError(() => of<ResultState<Course[]>>({
      kind: 'error',
      message: 'Không tải được khóa học'
    }))
  ),
  { initialValue: { kind: 'loading' } as
      ResultState<Course[]> | { kind: 'loading' } }
);
```

Ở code production, nên định nghĩa chung union `LoadState` có cả `loading` để tránh kiểu ép thủ công, như ví dụ chính ở mục 7. Quan trọng là **không để mỗi lần đọc `state()` vô tình trở thành một nơi phát lỗi chưa được mô hình hóa**.

### 10.4. Phân biệt completion và hủy

- Một HTTP Observable hoàn tất bình thường sau khi phát response. `toSignal` giữ giá trị gần nhất mà nó đã nhận.
- Khi component bị hủy, Angular dọn subscription mà `toSignal` sở hữu; đối với HTTP còn chờ, việc hủy phía client thường ngăn callback nhận response.
- Hủy subscription không đồng nghĩa backend đã hủy một lệnh ghi.
- `toObservable` gắn cơ chế theo dõi với injection context; khi scope đó bị hủy, bridge được dọn.
- Nếu một service root tạo bridge, hủy một component khác không tự hủy bridge thuộc service root.

## 11. So sánh ba kiến trúc cho cùng một UI

Giả sử cần hiển thị `Course[]`, bộ lọc theo từ khóa và số kết quả:

| Kiến trúc | Khi nào hợp lý | Điều cần tránh |
| --- | --- | --- |
| `Observable + AsyncPipe` | UI chủ yếu tiêu thụ Observable, không cần Signal dẫn xuất phức tạp | Getter tạo Observable cold mới mỗi render; nhiều async pipe trên nhiều nguồn cold độc lập |
| `toSignal` một lần + `computed` | UI thiên về Signals, cần nhiều giá trị dẫn xuất đồng bộ | Tạo toSignal riêng cho count, list, empty, selected |
| `Signal input + toObservable + switchMap + toSignal` | Truy vấn đổi theo Signal, cần HTTP/cancellation | Tạo cầu nối trong template hoặc trong computed |
| NgRx Store `selectSignal` + `computed` | State dùng chung đã nằm trong Store | Tạo thêm toSignal và subscribe cùng selector nếu không cần |
| Service có keyed cache + Signal VM | Nhiều component cần response theo cùng key | Xem mỗi `shareReplay(1)` là cache có TTL tự động |

Nếu có NgRx:

```ts
import { computed, inject } from '@angular/core';
import { Store } from '@ngrx/store';

// Giả định selectCourses là selector NgRx đã được định nghĩa.
private readonly store = inject(Store);

readonly courses = this.store.selectSignal(selectCourses);

readonly publishedCount = computed(() =>
  this.courses().filter(course => course.published).length
);
```

Không cần tạo `toSignal(this.store.select(selectCourses))` nếu API `selectSignal` đã cung cấp Signal trực tiếp cho selector đang dùng. Trong ứng dụng thực tế, chọn một đường đọc state rõ ràng để tránh subscription và các bản sao state không cần thiết.

## 12. Kiểm thử: mỗi cầu nối ổn định chỉ có một subscription dự kiến

### 12.1. Kiểm thử `toSignal` với Observable cold

`defer` giúp đếm số lần nguồn được subscribe:

```ts
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { defer, of } from 'rxjs';

describe('toSignal subscription ownership', () => {
  it('đọc Signal nhiều lần không subscribe lại Observable', () => {
    TestBed.configureTestingModule({});

    let subscriptions = 0;

    const cold$ = defer(() => {
      subscriptions++;
      return of(7);
    });

    const value = TestBed.runInInjectionContext(() =>
      toSignal(cold$, { initialValue: 0 })
    );

    expect(value()).toBe(7);
    expect(value()).toBe(7);
    expect(value()).toBe(7);
    expect(subscriptions).toBe(1);
  });
});
```

Bài test không dựa vào thời gian thực. Nó chứng minh **đọc cùng Signal nhiều lần không tạo thêm subscription**.

### 12.2. Kiểm thử một HTTP cho nhiều binding của một component

Ví dụ test host sau cố ý dùng cả `items()`, `count()` và `firstTitle()` trong cùng template:

```ts
import { Component, computed, inject } from '@angular/core';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';

interface Course {
  id: string;
  title: string;
}

@Component({
  selector: 'app-once-test-host',
  standalone: true,
  template: `
    <p>{{ count() }}</p>
    <p>{{ firstTitle() }}</p>
    <p>{{ items().length }}</p>
  `
})
class OnceTestHost {
  private readonly http = inject(HttpClient);

  readonly items = toSignal(
    this.http.get<readonly Course[]>('/api/courses'),
    { initialValue: [] as readonly Course[] }
  );

  readonly count = computed(() => this.items().length);

  readonly firstTitle = computed(() =>
    this.items()[0]?.title ?? 'Chưa có'
  );
}

describe('stable bridge in rendering', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [OnceTestHost],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('không gửi lại request chỉ vì template được kiểm tra nhiều lần', () => {
    const fixture = TestBed.createComponent(OnceTestHost);
    const httpMock = TestBed.inject(HttpTestingController);

    fixture.detectChanges();
    const request = httpMock.expectOne('/api/courses');

    // Những lần render tiếp theo không tạo bridge mới.
    fixture.detectChanges();
    fixture.detectChanges();
    httpMock.expectNone('/api/courses');

    request.flush([{ id: 'c1', title: 'Reactive Angular' }]);

    fixture.detectChanges();

    expect(fixture.componentInstance.count()).toBe(1);
    expect(fixture.componentInstance.firstTitle()).toBe('Reactive Angular');
    expect(fixture.nativeElement.textContent)
      .toContain('Reactive Angular');

    fixture.destroy();
    httpMock.verify();
  });
});
```

Nếu viết `get items() { return toSignal(http.get(...)); }`, cùng kiểu test này có nguy cơ ghi nhận request trùng hoặc lỗi reactive context. Trong ví dụ đúng, `toSignal` chỉ chạy ở bước tạo component.

### 12.3. Kiểm tra input đổi mà không tạo lại cầu nối

Ví dụ sau minh họa ý tưởng dùng Signal input `productId` trong component con:

```ts
readonly productId = input.required<string>();

private readonly productId$ = toObservable(this.productId);

readonly product = toSignal(
  this.productId$.pipe(
    distinctUntilChanged(),
    switchMap(id =>
      this.http.get<Product>(
        '/api/products/' + encodeURIComponent(id)
      ).pipe(
        catchError(() => of<Product | null>(null))
      )
    )
  ),
  { initialValue: null as Product | null }
);
```

Khi viết test tích hợp Angular, nên:

1. Tạo đúng **một instance component**.
2. Cấp input `p1` qua `fixture.componentRef.setInput(...)`.
3. Chạy change detection và xử lý lượt ổn định Signal theo cơ chế của Angular phiên bản dự án.
4. Xác nhận HTTP `p1` được tạo.
5. Cấp `p2` cho **cùng instance** và xử lý lượt cập nhật.
6. Xác nhận request `p1` còn chờ bị hủy và `p2` được tạo.
7. Flush response `p2`; xác nhận Signal kết quả là dữ liệu của `p2`.
8. Destroy component; xác nhận không có subscription HTTP nào còn cần hoạt động.

Đừng tạo lại component để “mô phỏng input đổi”: làm như vậy sẽ không kiểm tra được chuyện **giữ một cầu nối ổn định trong cùng instance khi dependency thay đổi**.

### 12.4. Kiểm thử `toObservable` và việc ổn định Signal

`toObservable` có thể phát sau khi Angular ổn định các thay đổi Signal. Không nên viết test cứng rằng mỗi lần `signal.set` được theo sau bởi một `next` **ngay trong cùng call stack**.

Ví dụ khung test:

```ts
import { Component, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { TestBed } from '@angular/core/testing';

@Component({
  standalone: true,
  template: `<p>{{ mirrored() }}</p>`
})
class BridgeTestHost {
  readonly source = signal('ban đầu');

  // Tạo một lần trong injection context.
  readonly source$ = toObservable(this.source);

  readonly mirrored = toSignal(this.source$, {
    initialValue: 'chưa sẵn sàng'
  });
}

it('bridge phản ánh giá trị hiện tại sau khi Angular ổn định', async () => {
  const fixture = TestBed.createComponent(BridgeTestHost);

  fixture.detectChanges();
  await fixture.whenStable();

  expect(fixture.componentInstance.mirrored()).toBe('ban đầu');

  fixture.componentInstance.source.set('mới');
  fixture.detectChanges();
  await fixture.whenStable();

  expect(fixture.componentInstance.mirrored()).toBe('mới');

  fixture.destroy();
});
```

`TestBed.configureTestingModule` và import cho test host cần được khai báo trong file test thực tế theo phiên bản Angular. Test này khẳng định **giá trị cuối** sau khi Angular xử lý lượt cập nhật, không đếm từng emission trung gian nếu nhiều lần `set` được gộp.

### 12.5. Kiểm thử hủy HTTP khi component bị destroy

Trong một component có `toSignal(http.get(...))`, `HttpTestingController` có thể giữ request đang chờ rồi phá hủy fixture:

```ts
const fixture = TestBed.createComponent(OnceTestHost);
const httpMock = TestBed.inject(HttpTestingController);

fixture.detectChanges();

const pending = httpMock.expectOne('/api/courses');

fixture.destroy();

expect(pending.cancelled).toBeTrue();
httpMock.verify({ ignoreCancelled: true });
```

Đây là hành vi hủy subscription ở **HTTP testing backend**, không chứng minh backend thật đã rollback hoặc dừng công việc. Nếu cầu nối được tạo trong service singleton root thay vì component, hủy component **không nhất thiết** hủy subscription do service sở hữu.

### 12.6. Ma trận tình huống cần kiểm thử

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Đọc cùng `toSignal` trong nhiều binding | Không tăng số subscription |
| Gọi lại `computed` dẫn xuất từ cùng Signal | Không tạo HTTP mới |
| Component re-render nhiều lần | Không tạo thêm cầu nối |
| Nguyên một component instance thay input ID | Cầu nối giữ nguyên identity; pipeline xử lý ID mới |
| HTTP cũ còn chờ khi ID mới phát | `switchMap` hủy subscription cũ |
| HTTP trả lỗi | UI có state lỗi, input mới vẫn hoạt động |
| `toSignal` có `initialValue` | Template đọc được giá trị ban đầu trước response |
| `toSignal` có `requireSync` trên nguồn HTTP | Không giả định hợp đồng phát đồng bộ |
| `toObservable` sau nhiều lần `set` liên tiếp | Test trạng thái cuối sau khi ổn định, không ép mọi emission trung gian |
| Hủy component | Subscription/effect thuộc scope component được dọn |
| Nhiều component dùng cùng một service root | Kiểm tra chính sách chia sẻ và phạm vi sống chủ ý |
| Template dùng getter trả Observable mới | Nhận diện resubscription churn hoặc request trùng |
| Một query được cache theo key | Xác nhận cùng key dùng lại entry, key khác không lẫn dữ liệu |

## 13. Những sai lầm dễ gặp

### 13.1. Gọi `toSignal` trong getter được template đọc

Getter có thể bị gọi nhiều lần. Mỗi lần tạo bridge mới có thể subscribe thêm HTTP, gây request trùng và tốn bộ nhớ. **Lưu Signal vào field**.

### 13.2. Tạo `toObservable` mỗi lần một method chạy

Mỗi cầu nối mới có cơ chế theo dõi riêng; nếu tất cả được subscribe trước HTTP, các luồng có thể cùng kích hoạt request. **Lưu Observable bridge vào field**.

### 13.3. Dùng `computed` làm nơi tạo `toSignal`

`computed` phải thuần và là nơi **đọc** Signal, không tạo subscription. Angular có thể phát hiện và từ chối lời gọi tạo bridge trong reactive context. **Đưa `toSignal` ra ngoài, đặt `switchMap` ở pipeline**.

### 13.4. Nghĩ rằng `Injector` giải quyết việc tạo lặp

Truyền `{ injector }` chỉ cung cấp DI context; nó không biến một lời gọi `toSignal` lặp lại thành một subscription duy nhất. Cần **ổn định identity** bằng cách tạo một lần.

### 13.5. Nghĩ rằng `shareReplay` luôn đủ

`shareReplay` dùng chung một Observable nguồn **đã được tạo**, không tự cache dữ liệu theo mọi khóa truy vấn. Nhiều `toSignal` vẫn là nhiều bridge dù có thể chia sẻ HTTP phía dưới.

### 13.6. Dùng `toSignal` mà không định nghĩa trạng thái khởi tạo

HTTP chưa có response lúc render đầu. Nếu không có `initialValue`, Signal có thể là `undefined`; nếu chọn `[]` thì phải phân biệt loading với kết quả rỗng khi UI cần. Union trạng thái rõ ràng thường dễ kiểm thử hơn.

### 13.7. Dùng `requireSync: true` cho HTTP

`requireSync` cần emission đồng bộ khi subscribe. HTTP không cung cấp bảo đảm đó. Không dùng tùy chọn này để ép kiểu hoặc bỏ `initialValue` bằng mọi giá.

### 13.8. Bắt lỗi sau `switchMap` và làm chết luồng query

Nếu lỗi được chuyển thành một `of(errorState)` ở **ngoài** cả pipeline, nguồn query có thể kết thúc. Khi cần lắng nghe truy vấn tiếp theo, đặt `catchError` trong inner HTTP.

### 13.9. Nhầm `toObservable` với một stream phát từng lần ghi Signal

Các lần `set` liên tiếp có thể được coalesced theo thời điểm ổn định. Để ghi nhận mọi lệnh người dùng, dùng action/event stream thay vì một Signal giá trị hiện tại.

### 13.10. Không hiểu phạm vi của service root

Một Signal tạo từ `toSignal` trong singleton root có thể sống rất lâu, kể cả khi component đọc nó đã bị hủy. Phạm vi root phải là quyết định chia sẻ có chủ đích, không phải cách mặc định để “né unsubscribe”.

### 13.11. Tạo `toSignal` trong `@for` thay vì tách row component

Mỗi lượt render của mỗi dòng có thể tạo thêm cầu nối. Nếu mỗi row phải có state riêng, tạo trong instance component con; nếu có nhiều row, cân nhắc API batch/cache và giới hạn HTTP.

### 13.12. Dùng Signal dẫn xuất nhưng vẫn copy sang `BehaviorSubject`

Nếu đã có `state = toSignal(...)`, các giá trị `count`, `isEmpty`, `selected` nên là `computed` khi tính được. Tạo subscription để copy sang `BehaviorSubject` tạo thêm nguồn sự thật và vòng đời không cần thiết.

## 14. Bài tập thực hành

Xây dựng màn hình **Danh mục khóa học** trong Angular. Backend giả định:

```text
GET /api/courses?q=<keyword>&level=<level>

Response:
[
  { "id": "c1", "title": "Angular Signals", "level": "basic", "published": true },
  { "id": "c2", "title": "RxJS nâng cao", "level": "advanced", "published": true }
]
```

Component có hai Signal nguồn:

- `keyword = signal('')`.
- `level = signal<'all' | 'basic' | 'advanced'>('all')`.

Yêu cầu:

- Khi từ khóa/level đổi, tạo yêu cầu mới cho cặp tham số hiện tại.
- Không để response cũ ghi đè kết quả thuộc cặp tham số mới.
- Có trạng thái `idle / loading / ready / error`.
- Template hiển thị danh sách đã xuất bản và số kết quả; số kết quả phải là phép dẫn xuất.
- Render nhiều lần **không** làm tăng số subscription hoặc HTTP request.
- Component bị hủy thì luồng do nó sở hữu được dọn.
- Có một nút **Tải lại** vẫn gọi API dù query không đổi, nhưng **không** tạo cầu nối mới trong click handler.

### 14.1. Yêu cầu thực hiện

1. Chỉ ra hai anti-pattern: getter trả `toSignal(http.get(...))` và getter trả `toObservable(keyword)`.
2. Dùng `computed` tạo query object từ `keyword` và `level`, hoặc dùng `combineLatest` của hai Observable; giải thích vì sao query phải có đủ hai trường.
3. Tạo **một `toObservable(query)`** ở field initializer, không tạo trong template.
4. Dùng comparator/khóa chuẩn hóa với `distinctUntilChanged` để không gọi HTTP do object query mới có nội dung tương đương.
5. Kết hợp query hiện tại với một nguồn **refresh event**; một lần bấm refresh phải tải lại cùng query mà không tạo thêm bridge. Gợi ý `combineLatest([query$, refresh$.pipe(startWith(undefined))])`.
6. Dùng `switchMap` gọi HTTP, đặt `catchError` trong inner và `toSignal` **một lần** để đưa `LoadState` lên UI.
7. Dùng `computed` từ `state()` để lấy danh sách `publishedCourses` và `resultCount`.
8. Viết test với `HttpTestingController`: nhiều binding/re-render không tạo request mới; query đổi hủy request cũ; refresh cùng query tạo request mới; component destroy hủy request còn chờ.
9. Giải thích khi nào dùng `AsyncPipe` thay vì `toSignal` và khi nào nên dùng keyed cache/service để chia sẻ giữa nhiều component.
10. Nêu vì sao `toSignal(toObservable(query), { requireSync: true })` không phải giải pháp chung cho mọi nguồn Signal.

### 14.2. Gợi ý tự đối chiếu

Một kiến trúc phù hợp:

```text
keyword: Signal<string> ─┐
                         ├── computed(query)
level: Signal<Level> ─────┘
                                  |
                                  ▼
                         toObservable(query)  ← tạo 1 lần
                                  |
                         distinctUntilChanged(key)
                                  |
refresh$: Subject<void> ──────────┤
                                  ▼
                       query / refresh trigger
                                  |
                             switchMap
                                  |
                      GET /api/courses
                                  |
                         LoadState Observable
                                  |
                             toSignal          ← tạo 1 lần
                                  |
                      computed(list / count)
                                  |
                         Angular template
```

Với hai bộ lọc `keyword = 'rxjs'` và `level = 'advanced'`, request phải dùng cả hai tham số. Khi đổi level trong lúc request cũ chưa xong, `switchMap` ngừng chuyển kết quả cũ. Bấm **Tải lại** chỉ phát event, không tạo thêm `toSignal` hoặc `toObservable`. Nhiều phép đọc `state()`/`resultCount()` không tăng số subscription. Nếu có nhiều component cùng chia sẻ dữ liệu theo từng khóa query, chính sách cache cần tồn tại **ngoài việc tạo cầu nối ổn định trong một component**.

## Ghi nhớ

- **`toSignal` subscribe ngay khi tạo; `toObservable` thiết lập theo dõi Signal.** Chúng không phải phép chuyển đổi thuần có thể gọi lại tùy ý trong render.
- **Tạo cầu nối một lần theo phạm vi sở hữu**, thường ở field initializer hoặc constructor có injection context, rồi **đọc lại Signal/Observable đã có**.
- **Không đặt `toSignal/toObservable` trong getter template, `computed`, hoặc callback chạy lặp**. `Injector` chỉ xử lý DI context chứ không triệt tiêu chi phí cầu nối.
- **Dùng `computed` cho dẫn xuất đồng bộ**, `switchMap` cho request lỗi thời, `toSignal` cho kết quả HTTP cần đọc đồng bộ và `AsyncPipe` nếu view chỉ cần Observable.
- **Vòng đời và timing khác nhau:** `toSignal` theo subscription, `toObservable` theo hiệu ứng theo dõi; Signal có thể ổn định/gộp cập nhật, HTTP chưa có giá trị lúc subscribe.
- **Đọc cùng Signal nhiều lần không phải tạo nhiều subscription.** Kiểm thử số HTTP/request và teardown, không chỉ so sánh kết quả cuối.
- **Chia sẻ giữa nhiều component là bài toán riêng**: cân nhắc scope service, `shareReplay` hoặc cache theo khóa, đồng thời bảo vệ dữ liệu theo người dùng và quy tắc invalidation.
