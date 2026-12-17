# Tách side effect khỏi biến đổi dữ liệu bằng tap

Khi viết luồng RxJS trong Angular, một đoạn xử lý thường phải làm hai việc khác nhau: **biến đổi dữ liệu** để UI sử dụng và **thực hiện tác dụng phụ (side effect)** như ghi log, đo thời gian hoặc gửi một sự kiện giám sát. Nếu trộn cả hai vào callback của `map` hoặc `filter`, rất khó nhận ra dòng dữ liệu nào đi tiếp, công việc nào lặp khi subscribe thêm lần nữa và điều gì xảy ra khi request bị hủy.

Trong chương **Biến đổi và lọc** của module **ANGULAR_REACTIVE_PROGRAMMING**, bài học này tập trung vào cách dùng toán tử `tap` để đặt tác dụng phụ ở một vị trí dễ nhận diện trong pipeline. Phạm vi rộng hơn của module là tổ chức trạng thái và sự kiện Angular bằng **Signals, RxJS và NgRx**; phối hợp dữ liệu đồng bộ và bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. `tap` hữu ích trong toàn bộ quá trình ấy, nhưng phải hiểu giới hạn: nó **không phải toán tử biến đổi dữ liệu**, **không tự thực hiện subscription** và **không phải công cụ điều phối mọi tác vụ bất đồng bộ**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt trách nhiệm của `map`, `filter` và `tap`; dự đoán chính xác giá trị nào tới subscriber.
2. Tách log, đo lường và các thao tác quan sát ra khỏi logic tính dữ liệu, đồng thời giữ phép biến đổi có thể kiểm thử độc lập.
3. Giải thích khi nào callback trong `tap` được gọi, điều gì xảy ra khi có nhiều subscriber, khi lỗi hoặc khi hủy subscription.
4. Tránh những cách dùng `tap` nguy hiểm: thay đổi object tại chỗ, cập nhật lại nguồn đang kích hoạt nó, gọi HTTP mà không điều phối, lồng `subscribe` và nuốt lỗi bằng kỳ vọng sai.
5. Chọn `switchMap`/`concatMap` hoặc action/effect cho công việc bất đồng bộ thực sự cần được chờ và kiểm soát.
6. Tổ chức ví dụ tìm kiếm Angular có trạng thái tải rõ ràng, tự hủy yêu cầu cũ và log thuần quan sát, kèm kiểm thử kết quả và số lần tác dụng phụ.

## 2. `map`, `filter` và `tap` khác nhau ở điều gì?

Trong RxJS, một Observable là chuỗi có thể phát nhiều thông báo `next(value)`, sau đó có thể kết thúc bằng `complete` hoặc `error`. Các toán tử tạo Observable mới có cách xử lý thông báo khác nhau.

| Toán tử | Trách nhiệm chính | Dữ liệu phía sau nhận | Câu hỏi khi review |
| --- | --- | --- | --- |
| `map(project)` | Tính một giá trị mới từ mỗi giá trị đầu vào | **Giá trị trả về** của `project` | Phép tính có đủ đầu vào và không gây tác dụng phụ ngoài ý muốn không? |
| `filter(predicate)` | Quyết định giá trị nào được đi tiếp | **Giá trị gốc** nếu điều kiện đúng; không có `next` khi sai | Điều kiện có chỉ dựa trên dữ liệu và trạng thái được khai báo không? |
| `tap(observerOrNext)` | Quan sát thông báo và thực hiện tác dụng phụ đồng bộ có chủ đích | **Chính giá trị đầu vào** được chuyển tiếp (cùng tham chiếu nếu là object) | Side effect có an toàn khi lặp, hủy, lỗi hoặc nhiều subscriber không? |

Ví dụ:

```ts
import { filter, map, of, tap } from 'rxjs';

const observed: number[] = [];
const received: number[] = [];

of(1, 2, 3, 4).pipe(
  map(value => value * 10),
  tap(value => observed.push(value)),
  filter(value => value >= 30)
).subscribe(value => received.push(value));

console.log(observed); // [10, 20, 30, 40]
console.log(received); // [30, 40]
```

`map` tạo `10, 20, 30, 40`; `tap` ghi nhận bốn giá trị mà không thay chúng; `filter` giữ hai giá trị. Đặt `tap` ở vị trí khác sẽ cho kết quả quan sát khác:

```ts
of(1, 2, 3, 4).pipe(
  filter(value => value % 2 === 0),
  tap(value => console.log('Đã qua bộ lọc:', value)),
  map(value => value * 10)
).subscribe(console.log);

// Log tap: 2, 4
// Subscriber: 20, 40
```

Vị trí `tap` cho biết ta đang đo **giá trị trước hay sau một phép biến đổi**, hoặc **sự kiện đi vào hay thực sự đi qua bộ lọc**. Khi cần đo số request mà UI nhận, hãy đặt vị trí log tương ứng với ranh giới bạn muốn kiểm tra, không đặt tùy tiện.

### 2.1. Vì sao không nên nhét side effect vào `map`?

```ts
// PHẢN VÍ DỤ: dùng map để vừa biến đổi vừa ghi log và cập nhật state.
const viewModels$ = products$.pipe(
  map(products => {
    console.log('Có', products.length, 'sản phẩm');
    loadingSignal.set(false);

    return products.map(product => ({
      id: product.id,
      title: product.name.trim()
    }));
  })
);
```

Đoạn này có ba trách nhiệm: chuẩn hóa dữ liệu, logging và cập nhật trạng thái. `map` vẫn có thể hoạt động, nhưng khó kiểm thử riêng phần biến đổi; mỗi lần source phát lại hoặc có subscriber mới, side effect có thể chạy thêm. Nếu `loadingSignal` lại ảnh hưởng đến `products$`, ta còn có nguy cơ tạo vòng phản hồi.

Tách từng trách nhiệm:

```ts
interface Product {
  id: string;
  name: string;
}

interface ProductVm {
  id: string;
  title: string;
}

function toProductVms(products: readonly Product[]): ProductVm[] {
  return products.map(product => ({
    id: product.id,
    title: product.name.trim()
  }));
}

const viewModels$ = products$.pipe(
  tap(products =>
    console.debug('[products] count:', products.length)
  ),
  map(toProductVms)
);
```

`toProductVms` giờ là hàm thuần: cùng dữ liệu đầu vào sẽ tạo kết quả tương ứng, không tự ghi log hoặc thay đổi trạng thái bên ngoài. `tap` làm hoạt động quan sát hiển lộ, nhưng **việc sử dụng Signal cho `loading` vẫn cần một thiết kế trạng thái riêng**, không chỉ chuyển nguyên câu lệnh `loadingSignal.set(false)` từ `map` sang `tap`.

## 3. Hợp đồng thực sự của `tap`

`tap` tạo một Observable mới giống luồng nguồn về thông báo, đồng thời cho phép thực thi callback quan sát ở từng thời điểm. Với callback thành công và không sửa dữ liệu tham chiếu, nó chuyển cùng giá trị `next` xuống các toán tử sau.

```ts
import { of, tap } from 'rxjs';

const source$ = of({ id: 7, name: 'Signals' });

const traced$ = source$.pipe(
  tap(item => console.log('Đang đi qua pipeline:', item.id))
);

// Chưa có ai subscribe nên không có log nào.
const subscription = traced$.subscribe(item =>
  console.log('Subscriber nhận:', item.name)
);
// Đến đây mới chạy tap rồi subscriber.
```

Ba điều cần ghi nhớ:

- **`tap` không khởi chạy luồng.** Observable lạnh chỉ thực thi khi có subscription, trực tiếp qua `subscribe` hoặc gián tiếp qua `AsyncPipe`, `toSignal`, toán tử kết hợp, v.v.
- **Giá trị trả về của callback `tap` bị bỏ qua.** Không dùng `tap` để tạo payload mới.
- **`tap` không sao chép object.** Cùng object vẫn đi tiếp; nếu callback sửa object đó, downstream sẽ thấy đột biến ngoài ý muốn. “Không đổi giá trị” ở đây là ý định về mặt toán tử, không phải bảo đảm bất biến dữ liệu.

### 3.1. `tap` không dùng giá trị trả về để biến đổi

```ts
const names$ = of('  angular  ').pipe(
  tap(value => value.trim().toUpperCase())
);

names$.subscribe(console.log);
// In "  angular  ", không phải "ANGULAR".
```

Cần `map`:

```ts
const names$ = of('  angular  ').pipe(
  map(value => value.trim().toUpperCase()),
  tap(value => console.debug('Đã chuẩn hóa:', value))
);

names$.subscribe(console.log);
// In "ANGULAR".
```

Dù callback `tap` có `return`, giá trị đó không thay thế thông báo `next` đi tiếp.

### 3.2. Đừng sửa object đầu vào trong `tap`

```ts
interface Item {
  id: number;
  price: number;
}

const items$ = of<Item>({ id: 1, price: 100 }).pipe(
  tap(item => {
    item.price = 0; // PHẢN VÍ DỤ: đột biến object đang đi qua luồng.
  })
);
```

`tap` vẫn chuyển **cùng tham chiếu** tới subscriber; kết quả quan sát bị thay đổi bởi side effect. Điều này có thể làm cache, reducer hoặc nơi khác đang giữ tham chiếu cũ thấy giá trị bị đổi không theo hành động hợp lệ.

Dùng `map` tạo object mới:

```ts
const items$ = of<Item>({ id: 1, price: 100 }).pipe(
  map(item => ({ ...item, price: 0 })),
  tap(item => console.debug('Giá mới:', item.price))
);
```

Với state dùng NgRx hoặc Signals, ưu tiên cấu trúc bất biến và bộ chọn/`computed` cho dữ liệu dẫn xuất, để người đọc lần theo nguồn gốc của mỗi thay đổi.

### 3.3. `tap` có thể quan sát `next`, `error` và `complete`

```ts
import { of, tap } from 'rxjs';

of('A', 'B').pipe(
  tap({
    next: value => console.log('next:', value),
    error: error => console.error('error:', error),
    complete: () => console.log('complete')
  })
).subscribe({
  next: value => console.log('subscriber:', value),
  complete: () => console.log('subscriber complete')
});

// next: A
// subscriber: A
// next: B
// subscriber: B
// complete
// subscriber complete
```

Nhưng `tap({ error })` **không xử lý và khôi phục lỗi**: terminal `error` vẫn truyền xuống downstream, trừ khi một toán tử khác như `catchError` chuyển đổi nó. Callback `complete` cũng **không chạy chỉ vì unsubscribe**; nếu cần dọn tài nguyên trong cả ba trường hợp complete, error và unsubscribe, dùng `finalize` hoặc teardown thích hợp.

```ts
import { finalize, interval, tap } from 'rxjs';

const subscription = interval(1000).pipe(
  tap({ complete: () => console.log('source complete') }),
  finalize(() => console.log('subscription đóng'))
).subscribe();

subscription.unsubscribe();
// In "subscription đóng"; không in "source complete".
```

### 3.4. Nếu callback trong `tap` ném lỗi thì sao?

```ts
import { of, tap } from 'rxjs';

of(1, 2).pipe(
  tap(value => {
    if (value === 2) {
      throw new Error('logger failed');
    }
  })
).subscribe({
  next: value => console.log('next', value),
  error: error => console.log('error', error.message),
  complete: () => console.log('complete')
});

// next 1
// error logger failed
```

Exception trong callback `tap` được RxJS truyền thành `error` của luồng ở vị trí đó. Vậy logging/telemetry vốn chỉ để quan sát có thể khiến chức năng chính thất bại nếu nó ném exception. Side effect phải có chính sách lỗi tương xứng: an toàn, không ném lỗi ngoài ý muốn hoặc được cách ly tại ranh giới thích hợp. Không dùng `tap` để giao cho một dịch vụ bên ngoài kém ổn định quyền làm hỏng pipeline nghiệp vụ.

## 4. Cách tách side effect theo ranh giới trách nhiệm

Hãy nghĩ về pipeline theo ba nhóm công việc:

1. **Đọc và chuẩn hóa**: `map`, `filter` hoặc các hàm thuần chuyển dữ liệu thành kiểu mà nghiệp vụ cần.
2. **Điều phối bất đồng bộ**: `switchMap`, `concatMap`, `mergeMap`, `exhaustMap` xác định công việc nào được subscribe, hủy hoặc chờ.
3. **Quan sát và tích hợp**: `tap` cho log, phép đo, truy vết đồng bộ ít rủi ro; các hành động có kết quả nghiệp vụ hoặc cần chờ phải có luồng/action riêng.

```mermaid
flowchart LR
  INPUT["Sự kiện input"] --> NORMALIZE["map: chuẩn hóa"]
  NORMALIZE --> VALID["filter: chỉ giữ giá trị hợp lệ"]
  VALID --> TRACE["tap: log sự kiện"]
  TRACE --> IO["switchMap: gọi API"]
  IO --> FORMAT["map: tạo trạng thái hiển thị"]
  FORMAT --> OBSERVE["tap: đo kết quả"]
  OBSERVE --> VIEW["AsyncPipe / toSignal / subscriber"]
```

Khi review, có thể lần theo các cạnh: **payload biến đổi ở đâu? Ai có quyền cập nhật state? Phép đo có ảnh hưởng đến kết quả không?** Nếu một dòng `tap` đang ghi ngược vào nguồn đầu vào, kiến trúc cần được xem lại.

### 4.1. Tách logging theo khả năng quan sát

Một cách tổ chức dễ đọc:

```ts
interface RawCourse {
  id: string;
  name: string;
  enabled: boolean;
}

interface CourseVm {
  id: string;
  title: string;
}

function toCourseVm(course: RawCourse): CourseVm {
  return {
    id: course.id,
    title: course.name.trim()
  };
}

const visibleCourses$ = rawCourses$.pipe(
  tap(courses => console.debug('Nhận bản ghi:', courses.length)),
  map(courses => courses.filter(course => course.enabled)),
  tap(courses => console.debug('Bản ghi hợp lệ:', courses.length)),
  map(courses => courses.map(toCourseVm))
);
```

`console.debug` chỉ quan sát số lượng, không quyết định tính hợp lệ. Việc lọc khóa học bị vô hiệu hóa và tạo view model nằm trong những hàm biến đổi có thể kiểm thử. Khi theo dõi dữ liệu nhạy cảm, log số lượng hoặc mã correlation cần thiết thay vì in toàn bộ hồ sơ người dùng.

### 4.2. `tap` trước hay sau `filter`?

Giả sử muốn đếm số lần API trả kết quả rỗng và số lần danh sách có dữ liệu:

```ts
const nonEmpty$ = apiResults$.pipe(
  tap(items => metrics.recordResponse(items.length)),
  filter(items => items.length > 0),
  tap(items => metrics.recordDisplayed(items.length))
);
```

`recordResponse` được gọi với mọi response; `recordDisplayed` chỉ được gọi khi mảng không rỗng. Đổi vị trí sẽ đổi số liệu đo. **Đừng đặt `tap` theo thói quen ở cuối pipeline**; hãy đặt nó đúng ngay sau sự kiện/tầng dữ liệu cần quan sát.

Lưu ý không nên dùng `filter(items => items.length > 0)` nếu UI cần biết trường hợp “tải thành công nhưng không có kết quả”. Khi lọc mất mảng rỗng, UI chỉ thấy im lặng và có thể kẹt `loading`. Trạng thái `success([])` thường là dữ liệu hợp lệ cần được truyền tới UI.

## 5. Side effect không biến mất chỉ vì được đặt trong `tap`

`tap` làm trách nhiệm dễ thấy hơn nhưng **không khiến side effect tự động an toàn**. Nếu một thao tác thay đổi state hoặc phát lại sự kiện nguồn, người viết vẫn phải phân tích đồ thị phụ thuộc.

### 5.1. Vòng phản hồi khi ghi vào chính nguồn

```ts
import { BehaviorSubject, tap } from 'rxjs';

const query$ = new BehaviorSubject(' angular ');

// PHẢN VÍ DỤ — có nguy cơ phát xạ vô hạn.
query$.pipe(
  tap(query => query$.next(query.trim()))
).subscribe();
```

`BehaviorSubject` phát giá trị hiện tại khi subscribe. `tap` lại gọi `next` vào **chính Subject**; lần phát mới kích hoạt `tap` trước khi lần trước kết thúc. Ngay cả khi chuỗi đã là `'angular'`, `next` vẫn được gọi tiếp. Một vòng phản hồi đồng bộ có thể tạo đệ quy vô hạn.

Thiết kế lại để chuẩn hóa tại **đường ghi**:

```ts
const query$ = new BehaviorSubject('');

function setQuery(raw: string): void {
  const normalized = raw.trim();

  if (normalized !== query$.value) {
    query$.next(normalized);
  }
}

const queryValues$ = query$.asObservable().pipe(
  tap(value => console.debug('Query mới:', value))
);
```

Giờ `tap` chỉ ghi nhận sự kiện. Điều kiện so sánh giảm phát xạ trùng, nhưng sửa chữa cốt lõi là **không có đường “đọc nguồn → ghi lại nguồn” trong pipeline quan sát**. Với Angular Signals, nguyên tắc tương tự: tránh effect hoặc `tap` đọc state rồi gọi `set/update` lại đúng nguồn nếu không có mô hình chuyển trạng thái rõ ràng.

### 5.2. Đồng bộ hai chiều giữa URL và Signal

Một ví dụ khác:

```text
query Signal
   └─ effect / tap → router.navigate(queryParams)
                          └─ ActivatedRoute.queryParamMap
                                  └─ cập nhật query Signal
```

Nếu cả hai chiều đều được phép ghi, người dùng gõ một lần có thể tạo nhiều lượt cập nhật hoặc điều hướng không cần thiết. Cách xử lý là xác định nguồn chính: nếu URL quyết định từ khóa, input phát **ý định điều hướng**, còn Signal đọc từ route; không cần một `tap`/effect đồng bộ ngược vô điều kiện. `distinctUntilChanged` có thể giảm phát xạ dư, nhưng không thay thế quyết định về quyền ghi.

### 5.3. Dùng `tap` để ghi vào Signal: khi nào hợp lệ?

Một callback `tap(value => state.set(value))` là một side effect thật. Nó có thể phù hợp tại **ranh giới tích hợp có chủ đích**, chẳng hạn chuyển một luồng bất đồng bộ thành state phục vụ UI. Tuy nhiên, trong Angular hiện đại, thường có lựa chọn rõ nghĩa hơn:

```ts
import { toSignal } from '@angular/core/rxjs-interop';
import { map } from 'rxjs';

// Trong injection context của component/service:
readonly count = toSignal(
  this.products$.pipe(
    map(products => products.length)
  ),
  { initialValue: 0 }
);
```

Ở đây `count` được dẫn xuất từ Observable, không cần tạo Signal rồi cập nhật nó bằng `tap` và `subscribe` thủ công. Nếu toàn bộ đầu vào là Signals, ưu tiên `computed(() => this.products().length)`.

Khi buộc phải ghi vào state qua `tap`, hãy làm rõ **ai sở hữu subscription, state nào được phép ghi, khi nào hủy và việc ghi có thể kích hoạt ngược nguồn hay không**.

## 6. `tap` không phải toán tử điều phối công việc bất đồng bộ

Một lỗi rất phổ biến là gọi hàm trả Promise trong `tap` và nghĩ rằng pipeline sẽ đợi:

```ts
// PHẢN VÍ DỤ: tap không đợi Promise từ saveAudit.
const update$ = actions$.pipe(
  tap(async action => {
    await auditService.saveAudit(action);
  }),
  map(action => ({ kind: 'processed', action }))
);
```

`tap` không dùng giá trị trả về của callback, kể cả khi đó là Promise. `map` có thể chạy ngay, trước khi `saveAudit` hoàn thành. Rejection từ Promise ấy không tự trở thành `error` của Observable, nên có thể tạo rejection không được xử lý.

Nếu nghiệp vụ yêu cầu **hoàn tất audit trước khi xử lý tiếp**, hãy biến audit thành một bước bất đồng bộ được theo dõi:

```ts
import { concatMap, from, map } from 'rxjs';

const update$ = actions$.pipe(
  concatMap(action =>
    from(auditService.saveAudit(action)).pipe(
      map(() => ({ kind: 'processed' as const, action }))
    )
  )
);
```

`concatMap` chờ tác vụ con hiện hành hoàn tất trước khi xử lý action tiếp theo. Nếu `saveAudit` thất bại, luồng có thể nhận `error`; hãy đặt chính sách xử lý lỗi tương ứng yêu cầu. Ví dụ dùng `from(Promise)` điều phối thời điểm phát dữ liệu, nhưng unsubscribe khỏi Observable **không tự hủy một Promise đã chạy**. Với IO cần hủy thật sự, API phải có cơ chế cancel/abort ở lớp nguồn.

Nếu audit chỉ là telemetry **không được phép ảnh hưởng tác vụ chính**, không để callback `tap` gọi một Promise dễ thất bại mà không có chiến lược: có thể dùng kênh ghi sự kiện độc lập, được giám sát lỗi và có chính sách hàng đợi, retry phù hợp. Lựa chọn đó thuộc kiến trúc vận hành, không chỉ là cú pháp toán tử.

### 6.1. Không lồng `subscribe` trong `tap`

```ts
// PHẢN VÍ DỤ:
query$.pipe(
  tap(query => {
    api.search(query).subscribe(items => resultSignal.set(items));
  })
).subscribe();
```

Mỗi lần query đổi sẽ tạo thêm subscription con không gắn vào vòng đời của outer. Request cũ có thể trả muộn và ghi đè kết quả mới. Hủy outer chưa chắc hủy các subscription con tự tạo này.

Tổ chức đúng quan hệ bằng flattening operator:

```ts
const results$ = query$.pipe(
  tap(query => console.debug('Đang tìm:', query)),
  switchMap(query => api.search(query)),
  tap(items => console.debug('Kết quả:', items.length))
);
```

`switchMap` unsubscribe request cũ khi query mới đến; `tap` chỉ theo dõi sự kiện. Nếu mọi tác vụ phải được thực hiện theo thứ tự, dùng `concatMap`; nếu bỏ lượt mới khi tác vụ đang chạy, xem xét `exhaustMap`; nếu tác vụ độc lập và có thể đồng thời, cân nhắc `mergeMap`. Hãy quyết định theo nghiệp vụ, không dùng `tap` như một cách “chạy thêm công việc” thiếu quan hệ thời gian.

## 7. `tap` và vòng đời subscription

**Mỗi subscription là một lần chạy pipeline** đối với Observable lạnh. Side effect trong `tap` có thể diễn ra nhiều lần nếu tạo nhiều subscription.

```ts
import { defer, of, tap } from 'rxjs';

let executions = 0;

const values$ = defer(() => {
  executions++;
  return of(1, 2);
}).pipe(
  tap(value => console.log('observed', value))
);

values$.subscribe();
values$.subscribe();

console.log(executions); // 2
// Log "observed" xuất hiện 4 lần (mỗi subscription nhận 1 và 2).
```

Trong Angular, vấn đề này có thể xuất hiện khi cùng một Observable lạnh được bind bằng nhiều `AsyncPipe`, chuyển riêng qua `toSignal` và vẫn `subscribe` thủ công, hoặc được nhiều service sử dụng mà chưa có chủ ý chia sẻ.

### 7.1. Đặt `tap` trước hay sau `shareReplay`?

```ts
import { shareReplay, Subject, tap } from 'rxjs';

const source$ = new Subject<string>();
const shared$ = source$.pipe(
  tap(value => console.log('Upstream:', value)),
  shareReplay({ bufferSize: 1, refCount: true })
);

const a = shared$.subscribe(value => console.log('A:', value));
const b = shared$.subscribe(value => console.log('B:', value));
source$.next('data');
// Một log "Upstream: data", nhưng A và B đều nhận "data".
a.unsubscribe();
b.unsubscribe();
```

Khi hai subscription chia sẻ cùng một upstream, `tap` **trước** `shareReplay` quan sát mỗi emission của upstream một lần. Nếu đặt `tap` **sau** `shareReplay`, callback có thể chạy cho **mỗi subscriber**, bao gồm giá trị được replay từ buffer. Với nguồn lạnh như HTTP, số lần gọi nguồn thực tế còn phụ thuộc thời điểm subscribe, cách `shareReplay` giữ cache và vòng đời chia sẻ. Khi kiểm tra số request, hãy đo ở đúng vị trí trước ranh giới chia sẻ và xác minh hành vi khi source complete hoặc refCount về 0.

Một quy tắc thực tế:

- Muốn đếm **lần gọi API upstream**: đặt quan sát gần nguồn HTTP, trước khi chia sẻ.
- Muốn đếm **số lượt người nghe nhận dữ liệu**: đặt `tap` sau ranh giới chia sẻ.
- Muốn đảm bảo một tác vụ nghiệp vụ chỉ xảy ra một lần trên server: thiết kế idempotency/transaction ở tầng nghiệp vụ. Chỉ dùng `shareReplay` không phải cam kết “exactly once” toàn hệ thống.

### 7.2. Hủy subscription không tự gọi callback `complete`

```ts
import { finalize, interval, tap } from 'rxjs';

const sub = interval(1000).pipe(
  tap({
    next: tick => console.log('tick', tick),
    complete: () => console.log('complete')
  }),
  finalize(() => console.log('teardown'))
).subscribe();

sub.unsubscribe();
// "teardown" chạy; "complete" không chạy chỉ vì unsubscribe.
```

Nếu cần dừng timer, dọn tài nguyên hoặc kết thúc trace khi subscription đóng, `finalize` phù hợp hơn `tap({ complete })`. Tuy nhiên, `finalize` cũng chạy khi request bị hủy hoặc lỗi; **không dùng nó để đánh dấu thành công nghiệp vụ**.

### 7.3. Cẩn thận với trạng thái loading dùng chung

```ts
// PHẢN VÍ DỤ: request cũ bị hủy có thể tắt spinner của request mới.
const results$ = query$.pipe(
  switchMap(query => {
    loading.set(true);

    return api.search(query).pipe(
      finalize(() => loading.set(false))
    );
  })
);
```

Khi query mới đến, `switchMap` hủy request cũ (chạy `finalize` của request cũ) rồi theo dõi request mới. Tùy thứ tự và cách tổ chức callback, các hiệu ứng ghi trạng thái loading từ nhiều luồng cũng có thể cạnh tranh. Cách đáng tin cậy hơn là mô hình hóa **trạng thái của truy vấn hiện hành** thành `idle/loading/success/error` và chỉ cập nhật bằng emission thuộc truy vấn đó. Nếu dùng `requestId` khi có nhiều tác vụ độc lập, chỉ request hiện hành được phép đổi trạng thái chung.

## 8. Ví dụ Angular hoàn chỉnh: biến đổi thuần, log bằng `tap`

Xét trang tìm khóa học. Người dùng nhập từ khóa; mỗi lần từ khóa thay đổi, request cũ mất ý nghĩa. UI cần các trạng thái `idle`, `loading`, `success` (kể cả mảng rỗng) và `error`. Log chỉ ghi nhận ranh giới tìm kiếm và số lượng kết quả, không tác động tới dữ liệu.

Ví dụ sử dụng Angular có **Signals**, RxJS interop và template control flow; ứng dụng đã cấu hình `provideHttpClient()`.

```ts
import { Component, inject, Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  Observable,
  of,
  startWith,
  switchMap,
  tap
} from 'rxjs';

interface Course {
  id: string;
  title: string;
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'success'; items: readonly Course[] }
  | { kind: 'error'; message: string };

@Injectable({ providedIn: 'root' })
export class CourseApi {
  private readonly http = inject(HttpClient);

  search(q: string): Observable<Course[]> {
    return this.http.get<Course[]>('/api/courses', {
      params: { q }
    });
  }
}

@Component({
  selector: 'app-course-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <input [formControl]="queryControl" aria-label="Tìm khóa học" />
    @if (state().kind === 'loading') {
      <p>Đang tìm kiếm...</p>
    } @else if (state().kind === 'error') {
      <p>Không thể tải khóa học.</p>
    } @else if (state().kind === 'success') {
      <p>Đã nhận dữ liệu từ API.</p>
    }
  `
})
export class CourseSearchComponent {
  private readonly api = inject(CourseApi);

  readonly queryControl = new FormControl('', { nonNullable: true });

  readonly state = toSignal(
    this.queryControl.valueChanges.pipe(
      startWith(this.queryControl.value),
      debounceTime(250),
      map(raw => raw.trim()),
      distinctUntilChanged(),

      // Tác dụng phụ quan sát, không sửa query hay phát action:
      tap(query => console.debug('[search] chars:', query.length)),

      switchMap(query => {
        if (!query) {
          return of<SearchState>({ kind: 'idle' });
        }

        return this.api.search(query).pipe(
          // Biến response thành trạng thái nghiệp vụ bằng map:
          map(items => ({ kind: 'success', items } as const)),

          // Chỉ quan sát số lượng, không sửa kết quả:
          tap(result =>
            console.debug('[search] items:', result.items.length)
          ),

          // Luồng con trả một trạng thái loading trước khi có response:
          startWith({ kind: 'loading' } as const),

          // Lỗi của một HTTP request không kết thúc luồng nhập:
          catchError(() =>
            of<SearchState>({
              kind: 'error',
              message: 'Không thể tải khóa học'
            })
          )
        );
      })
    ),
    { initialValue: { kind: 'idle' } as SearchState }
  );
}
```

Ở đây:

1. `FormControl.valueChanges` là nguồn sự kiện đầu vào. `debounceTime` gom các thay đổi gần nhau; `map` chuẩn hóa chuỗi; `distinctUntilChanged` tránh truy vấn lặp khi chuỗi chuẩn hóa không đổi.
2. `tap` đầu tiên quan sát **từ khóa đã chuẩn hóa**. Nó không sửa form, không gọi API và không dispatch action.
3. `switchMap` quản lý các subscription HTTP; khi có query mới, request cũ bị unsubscribe và response cũ không đi tới UI qua pipeline này.
4. `map` trong HTTP chuyển kết quả thành state `success`; `tap` chỉ đọc `items.length` để log, không thay state.
5. `startWith` phát `loading` cho request hợp lệ. Nếu không có từ khóa, luồng phát `idle`. `catchError` chuyển lỗi thành state và giữ luồng input có thể xử lý lượt tiếp.
6. `toSignal` chuyển Observable state sang Signal. Nó quản lý subscription theo injection context mặc định; không cần gọi `subscribe` thủ công trong component. `initialValue` giúp template có trạng thái ngay trước lần phát đầu tiên.

Với ứng dụng thực tế, đừng log toàn bộ từ khóa hoặc payload nhạy cảm nếu không có yêu cầu và quyền truy cập tương ứng. Nếu metrics là tính năng bắt buộc, nên định nghĩa một service quan sát riêng và bảo đảm callback không làm đứt luồng UI.

### 8.1. Vị trí của `tap` khi request bị hủy

Trong ví dụ trên, `tap(result => ...)` chỉ chạy khi HTTP trả một response thành công cho subscription **còn hiệu lực**. Request đã bị `switchMap` hủy sẽ không chuyển response tới `tap` downstream của request đó. Tuy vậy, phía server vẫn có thể tiếp tục xử lý request sau khi client ngắt.

Nếu muốn đo **số request đã bắt đầu**, đặt `tap` trước `switchMap` hoặc tại ranh giới bắt đầu request. Nếu muốn đo **request kết thúc do complete/error/unsubscribe**, dùng `finalize` trong inner và gắn mã tương ứng; không suy diễn log `finalize` là thành công.

### 8.2. Angular Signals: nên đặt logic dẫn xuất ở đâu?

Với dữ liệu đồng bộ, một giá trị như số khóa học nên được tính bằng `computed`:

```ts
import { computed, signal } from '@angular/core';

readonly courses = signal<readonly Course[]>([]);
readonly totalCourses = computed(() => this.courses().length);
```

Không cần một effect hoặc pipeline `tap` đọc `courses` rồi ghi lại `totalCourses` bằng `set`. Khi có nhiều nguồn bất đồng bộ, giữ quan hệ đó trong Observable/selector và dùng `toSignal` khi muốn template đọc như Signal. `tap` còn nguyên giá trị ở ranh giới quan sát hoặc tích hợp; không nên dùng nó để tạo các bản sao trạng thái dẫn xuất phải đồng bộ bằng tay.

## 9. NgRx: tách telemetry khỏi reducer và effect IO

Với NgRx, reducer là nơi **biến đổi state thuần** từ `(state, action)`. Telemetry/log không thuộc reducer. Effect xử lý IO rồi phát action kết quả; `tap` có thể quan sát action hoặc response ở ranh giới effect.

Ví dụ minh họa:

```ts
import { inject, Injectable } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap, tap } from 'rxjs';

@Injectable()
export class CourseEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(CourseApi);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(CourseActions.searchRequested),

      // Quan sát action; không dispatch lại action trong tap:
      tap(({ query }) =>
        console.debug('[ngrx] search requested:', query.length)
      ),

      switchMap(({ query }) =>
        this.api.search(query).pipe(
          map(items =>
            CourseActions.searchSucceeded({ query, items })
          ),
          catchError(() =>
            of(
              CourseActions.searchFailed({
                query,
                message: 'Không thể tải khóa học'
              })
            )
          )
        )
      )
    )
  );
}
```

Giả định `CourseActions` đã được tạo bằng `createActionGroup` hoặc `createAction`, với payload phù hợp. `tap` chỉ quan sát action; `switchMap` thực hiện HTTP; `map` chuyển response thành action thành công; `catchError` chuyển lỗi thành action thất bại.

Cần tránh:

```ts
// PHẢN VÍ DỤ: effect/tap có thể kích hoạt chính action nó đang nghe.
this.actions$.pipe(
  ofType(CourseActions.searchRequested),
  tap(action => this.store.dispatch(
    CourseActions.searchRequested(action)
  ))
);
```

Luồng action tự phản hồi có thể khiến HTTP chạy lặp hoặc effect không dừng. Nếu có logic tự làm mới, hãy mô hình hóa một action riêng và điều kiện kích hoạt có thể kiểm tra. Trong trường hợp telemetry là công việc bất đồng bộ bắt buộc, thiết kế effect riêng hoặc điều phối bằng flattening operator và chiến lược lỗi rõ ràng.

### 9.1. Đừng dùng `tap` để “trả” kết quả cho reducer

Reducer chỉ nhận các action đã dispatch; nó không nhận giá trị mà callback `tap` trả về:

```ts
// PHẢN VÍ DỤ: action mới không tự được phát đi.
this.api.search(query).pipe(
  tap(items => CourseActions.searchSucceeded({ query, items }))
);
```

`tap` bỏ qua return value. Muốn effect dispatch một action kết quả, dùng `map(items => CourseActions.searchSucceeded(...))`. Nếu effect chỉ làm side effect độc lập mà không dispatch, NgRx có cách cấu hình effect phi dispatch; khi đó vẫn cần quản lý lỗi và quyền sở hữu hành động, không đưa tác dụng phụ vào reducer.

## 10. Kiểm thử: xác nhận dữ liệu không đổi và tác dụng phụ xảy ra đúng lúc

Một bài kiểm thử tốt không chỉ khẳng định UI hiển thị đúng, mà còn chứng minh **`tap` không biến đổi payload**, **log/metrics chạy đúng số lần** và **luồng lỗi hoặc hủy không kích hoạt callback sai**. Các ví dụ dưới đây có thể chạy trong Jasmine/Jest với RxJS.

### 10.1. `tap` quan sát nhưng không đổi giá trị

```ts
import { of, map, tap, filter } from 'rxjs';

it('tap chỉ quan sát, map mới biến đổi', () => {
  const sideEffects: number[] = [];
  const received: number[] = [];

  of(1, 2, 3).pipe(
    map(value => value * 2),
    tap(value => sideEffects.push(value)),
    filter(value => value > 2)
  ).subscribe(value => received.push(value));

  expect(sideEffects).toEqual([2, 4, 6]);
  expect(received).toEqual([4, 6]);
});
```

Ở đây `sideEffects` nhận cả giá trị `2` vì `tap` nằm trước `filter`; subscriber không nhận `2` vì predicate loại bỏ. Nếu mục đích là log dữ liệu *hiển thị thực tế*, hãy chuyển `tap` xuống sau `filter`.

### 10.2. Không subscribe thì `tap` chưa chạy; subscribe lại thì chạy lại

```ts
import { defer, of, tap } from 'rxjs';

it('tap chạy trên mỗi subscription của observable lạnh', () => {
  const logs: number[] = [];
  let executions = 0;

  const stream$ = defer(() => {
    executions++;
    return of(10);
  }).pipe(
    tap(value => logs.push(value))
  );

  expect(executions).toBe(0);
  expect(logs).toEqual([]);

  stream$.subscribe();
  stream$.subscribe();

  expect(executions).toBe(2);
  expect(logs).toEqual([10, 10]);
});
```

Test này bảo vệ nhóm phát triển khỏi giả định “side effect chỉ chạy một lần vì pipeline được khai báo một lần”.

### 10.3. `tap.complete` khác `finalize` khi hủy

```ts
import { Subject, finalize, tap } from 'rxjs';

it('unsubscribe chỉ kích hoạt finalize, không kích hoạt complete', () => {
  const source$ = new Subject<number>();
  let completeCount = 0;
  let finalizeCount = 0;
  const received: number[] = [];

  const subscription = source$.pipe(
    tap({ complete: () => completeCount++ }),
    finalize(() => finalizeCount++)
  ).subscribe(value => received.push(value));

  source$.next(1);
  subscription.unsubscribe();
  source$.next(2);

  expect(received).toEqual([1]);
  expect(completeCount).toBe(0);
  expect(finalizeCount).toBe(1);
});
```

### 10.4. Lỗi trong `tap` lan theo kênh `error`

```ts
import { of, tap } from 'rxjs';

it('callback tap ném lỗi sẽ kết thúc pipeline bằng error', () => {
  const received: number[] = [];
  const errors: string[] = [];

  of(1, 2, 3).pipe(
    tap(value => {
      if (value === 2) throw new Error('observer failed');
    })
  ).subscribe({
    next: value => received.push(value),
    error: error => errors.push(error.message)
  });

  expect(received).toEqual([1]);
  expect(errors).toEqual(['observer failed']);
});
```

Nếu hệ thống logging không được phép ảnh hưởng nghiệp vụ, hãy cách ly lỗi **tại ranh giới logger**, đừng để callback `tap` ném exception. Không dùng `catchError` bao cả pipeline rồi trả `EMPTY` một cách máy móc: cách đó có thể làm luồng UI ngừng nhận những sự kiện tiếp theo.

### 10.5. `switchMap` hủy request cũ, `tap` không thấy response cũ

```ts
import { Subject, switchMap, tap } from 'rxjs';

it('tap chỉ thấy kết quả thuộc request còn hiệu lực', () => {
  const query$ = new Subject<'old' | 'new'>();
  const oldResponse$ = new Subject<string>();
  const newResponse$ = new Subject<string>();
  const observed: string[] = [];
  const received: string[] = [];

  const subscription = query$.pipe(
    switchMap(query =>
      query === 'old' ? oldResponse$ : newResponse$
    ),
    tap(value => observed.push(value))
  ).subscribe(value => received.push(value));

  query$.next('old');
  query$.next('new');

  oldResponse$.next('stale');
  newResponse$.next('fresh');

  expect(observed).toEqual(['fresh']);
  expect(received).toEqual(['fresh']);

  subscription.unsubscribe();
});
```

Không nhầm việc `tap` không log response cũ với chứng cứ rằng server chưa hề thực hiện request đó. Test chỉ xác nhận ranh giới **subscription của client** không nhận giá trị của inner đã hủy.

### 10.6. Nên kiểm thử thêm những gì?

| Tình huống | Kỳ vọng |
| --- | --- |
| API trả `[]` | State nhận `success([])`, không bị `filter` loại mất và kẹt `loading` |
| Request lỗi | `catchError` ở phạm vi inner cho phép nhập từ khóa mới vẫn hoạt động |
| Component destroy | Không còn callback tác động UI sau khi subscription được dọn |
| Nhiều subscriber | Biết chính xác log nằm trước hay sau ranh giới `shareReplay` |
| Telemetry ném exception | Luồng nghiệp vụ được cách ly theo chính sách; không dừng ngoài dự kiến |
| Callback `tap` thay đổi object | Test bất biến phát hiện đột biến nếu có |
| Query thay đổi liên tiếp | Chỉ response của query đang có hiệu lực cập nhật view |
| NgRx dispatch action | Không có chu trình `requested → requested` tự kích hoạt |
| Hủy request | `finalize` có thể chạy; callback `complete` không được suy diễn là đã chạy |

## 11. Bài thực hành: refactor pipeline tìm kiếm có side effect

Đây là code của một trang khóa học. `query$` là luồng từ khóa; API trả Observable mảng khóa học. Giao diện có `loading` và `resultSignal`:

```ts
const result$ = query$.pipe(
  map(query => {
    loading.set(true);
    console.log('Searching', query);
    return query.trim();
  }),
  map(query => {
    api.search(query).subscribe(items => {
      loading.set(false);
      resultSignal.set(items);
    });
    return query;
  })
);
```

**Yêu cầu:**

1. Chỉ ra side effect đang lẫn vào `map` và tác hại của việc gọi `subscribe` trong phép biến đổi.
2. Viết một luồng mà `map` chỉ chuẩn hóa từ khóa, `tap` chỉ quan sát metadata an toàn, và `switchMap` quản lý request HTTP.
3. Thay `loading` và `resultSignal` đang được ghi ở nhiều thời điểm bằng một luồng `SearchState = idle | loading | success | error`.
4. Đảm bảo query mới không bị response của query cũ ghi đè; một request lỗi không làm luồng input ngừng hoạt động.
5. Trình bày cách đưa Observable state vào Angular bằng `toSignal` hoặc `AsyncPipe`.
6. Nêu ít nhất ba kiểm thử: response đảo thứ tự, danh sách rỗng, và hủy component.

Giả định `api.search(query)` trả `Observable<readonly Course[]>`; `query$` đã tồn tại và không tự complete khi người dùng dừng gõ.

### Tự đối chiếu

Một hướng sửa:

```ts
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
  tap
} from 'rxjs';

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'success'; items: readonly Course[] }
  | { kind: 'error'; message: string };

const state$ = query$.pipe(
  map(raw => raw.trim()),
  distinctUntilChanged(),
  tap(query => console.debug('query length:', query.length)),
  switchMap(query => {
    if (!query) {
      return of<SearchState>({ kind: 'idle' });
    }

    return api.search(query).pipe(
      map(items => ({ kind: 'success', items } as const)),
      startWith({ kind: 'loading' } as const),
      catchError(() =>
        of<SearchState>({
          kind: 'error',
          message: 'Không thể tải khóa học'
        })
      )
    );
  })
);
```

Trong cách sửa, giá trị của `map` là payload mới, giá trị qua `tap` không đổi, `switchMap` sở hữu vòng đời request và `catchError` chuyển lỗi HTTP thành dữ liệu trạng thái. Thành công với mảng rỗng vẫn là `success([])`. Giao diện có thể tạo Signal từ `state$` trong injection context:

```ts
readonly state = toSignal(state$, {
  initialValue: { kind: 'idle' } as SearchState
});
```

Hoặc sử dụng `state$ | async` trong template; cách nào cũng tránh tự subscribe ở nhiều nơi nếu không có yêu cầu cụ thể. Nếu dùng `subscribe` thủ công trong component, quản lý vòng đời bằng `takeUntilDestroyed` ở sau `switchMap` để hủy cả inner khi destroy.

Gợi ý kiểm thử:

- Phát query A rồi B, cho response B tới trước A: state cuối thuộc B; callback `tap` quan sát kết quả sau `switchMap` không nhận response A đã bị hủy.
- Với API trả `[]`, state cuối là `{kind: 'success', items: []}`, không bị mất vì một `filter` loại mảng rỗng.
- Destroy component khi request còn chạy: subscription bị dọn, response đến muộn không cập nhật UI.
- Một request lỗi rồi nhập lại: luồng input vẫn sống vì `catchError` nằm trong inner.
- Hai subscriber không khiến telemetry “nhân đôi” ngoài chủ đích; nếu cần chia sẻ, xác định ranh giới `shareReplay`.

## 12. Checklist khi review `tap` trong RxJS/Angular

Trước khi chấp nhận một pipeline, hãy tự kiểm tra:

- `map` có thực sự chỉ tạo giá trị mới? `filter` có thực sự chỉ quyết định đi tiếp? `tap` có đang được dùng để quan sát thay vì cố gắng thay giá trị bằng `return` không?
- Callback `tap` có đang **sửa object gốc**, `Subject.next` lại vào cùng nguồn, `Signal.set` gây vòng phản hồi hoặc dispatch lại action đang nghe không?
- Nếu callback cần đợi Promise/HTTP, đã dùng `switchMap`/`concatMap` hoặc cơ chế effect tương ứng, thay vì `tap(async ...)` chưa?
- Có `subscribe` lồng trong `tap`/`map` làm request mất chủ sở hữu và không được hủy khi outer đóng không?
- Log/telemetry có an toàn trước lỗi và không ghi dữ liệu nhạy cảm không? Nếu callback ném lỗi, pipeline chịu tác động gì?
- `tap` nằm trước hay sau `filter`, `map` và `shareReplay`? Các vị trí đó có khớp đúng điều cần đo không?
- Có nhiều subscriber vào Observable lạnh khiến side effect thực thi nhiều lần ngoài dự kiến không?
- Dữ liệu được dẫn xuất có thể dùng `computed`/selector/`toSignal` thay cho tự ghi Signal bằng `tap` không?
- Với HTTP, request cũ có được `switchMap` hủy khi query mới tới? Lỗi có được bắt ở inner để lượt tiếp theo tiếp tục không?
- `tap({ complete })` có bị dùng để dọn tài nguyên khi unsubscribe không? `finalize` đã được đặt đúng mục đích và không đánh dấu thành công giả chưa?
- Test đã xác minh **giá trị đi qua không đổi**, vị trí ghi log, số lần side effect, tình huống lỗi, hủy và cập nhật đảo thứ tự chưa?

**Nguyên tắc ghi nhớ:** `map` **biến đổi**, `filter` **chọn**, `tap` **quan sát và thực hiện side effect có chủ đích**. Tách side effect khỏi phép tính bằng `tap` giúp luồng rõ ràng và dễ kiểm thử, nhưng tính an toàn vẫn phụ thuộc vào quyền ghi trạng thái, vòng đời subscription và cách điều phối bất đồng bộ. Với Angular, hãy để Signals/selector biểu diễn dữ liệu dẫn xuất, để toán tử flattening quản lý request và dùng `tap` ở những ranh giới quan sát xác định được.
