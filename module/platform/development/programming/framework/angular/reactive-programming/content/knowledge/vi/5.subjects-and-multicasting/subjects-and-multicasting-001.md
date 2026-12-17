# Subject như nguồn phát sự kiện đến nhiều người quan sát

Trong Angular, một hành động có thể cần nhiều nơi phản ứng: người dùng chọn sản phẩm, phần danh sách đánh dấu dòng đang chọn, thanh thông tin ghi nhận hoạt động, còn thành phần phân tích thống kê tăng bộ đếm. Nếu mỗi nơi đều phải gọi trực tiếp nơi phát, các component dễ phụ thuộc chặt vào nhau.

**RxJS `Subject<T>`** cho phép một nơi **chủ động phát sự kiện** bằng `next(value)` và nhiều nơi cùng **đăng ký quan sát** bằng `subscribe(...)`. Đây là cách tạo một nguồn sự kiện **multicast**: cùng một thông báo được chuyển đến các subscriber đang hoạt động tại thời điểm phát.

Bài học thuộc chương **Subject và multicast** của module `ANGULAR_REACTIVE_PROGRAMMING`. Ta sẽ dùng Subject đúng vai trò bên cạnh **Signals** (giữ giá trị hiện tại), **RxJS** (xử lý luồng theo thời gian, đồng bộ/bất đồng bộ, đăng ký và hủy đăng ký) và **NgRx** (tổ chức action, trạng thái và hiệu ứng theo quy mô ứng dụng).

## 1. Từ Observable và Observer đến Subject

Một `Observable<T>` cung cấp giao diện **đọc luồng**: người dùng `subscribe` để nhận các thông báo `next`, `error`, `complete`. Một `Observer<T>` là đối tượng **nhận** các thông báo đó. Subject kết hợp cả hai khả năng:

- **Vai trò Observable:** cho phép nhiều subscriber quan sát thông qua `subscribe(...)`.
- **Vai trò Observer:** cho phép nơi sở hữu gọi `next(value)`, `error(reason)` và `complete()`.
- **Vai trò multicast:** phát một thông báo đến những subscriber đang đăng ký trên **cùng Subject**, thay vì tạo mỗi nguồn phát độc lập cho mỗi người quan sát.

```ts
import { Subject } from 'rxjs';

const events$ = new Subject<string>();

events$.subscribe(message => console.log('A nhận:', message));
events$.subscribe(message => console.log('B nhận:', message));

events$.next('product-selected');

// A nhận: product-selected
// B nhận: product-selected
```

Hai `subscribe` không tự tạo hai sự kiện. **Chỉ một lần `next`** được gọi, cả A và B nhận cùng thông báo.

### Luồng multicast không phải nơi lưu dữ liệu

```text
               Nơi phát                         Nhiều nơi nhận
       ┌─────────────────────┐
       │ subject.next('A01') │
       └──────────┬──────────┘
                  │ một thông báo
            ┌─────▼─────┐
            │  Subject  │
            └─────┬─────┘
          ┌───────┼────────┐
          ▼       ▼        ▼
     Subscriber A  B        C
       (UI)      (log)   (analytics)
```

Subject thông thường **không lưu giá trị gần nhất để đưa lại cho subscriber đến sau**. Nó không phải một Signal giữ state hiện tại hay một kho lưu nhật ký sự kiện. Điểm này quyết định rất nhiều lỗi thiết kế.

## 2. Thời điểm đăng ký quyết định ai nhận được sự kiện

Ví dụ cùng một Subject nhưng các subscriber xuất hiện ở những thời điểm khác nhau:

```ts
import { Subject } from 'rxjs';

const actions$ = new Subject<string>();

actions$.next('E0'); // Chưa có subscriber nào.

const subA = actions$.subscribe(value => console.log('A:', value));
actions$.next('E1');

const subB = actions$.subscribe(value => console.log('B:', value));
actions$.next('E2');

subA.unsubscribe();
actions$.next('E3');

subB.unsubscribe();
```

Kết quả:

```text
A: E1
A: E2
B: E2
B: E3
```

| Thời điểm | Hoạt động | A nhận? | B nhận? | Giải thích |
|---|---|---|---|---|
| `t0` | Phát `E0` | Không | Không | Chưa ai đăng ký; Subject không phát lại |
| `t1` | A đăng ký, phát `E1` | Có | Không | Chỉ A đang đăng ký |
| `t2` | B đăng ký, phát `E2` | Có | Có | Cả hai nhận cùng sự kiện |
| `t3` | A hủy đăng ký, phát `E3` | Không | Có | Hủy chỉ ảnh hưởng subscription của A |
| `t4` | B hủy đăng ký | — | — | Không còn người quan sát hoạt động |

**Kết luận quan trọng:** multicast nói về **phân phối một thông báo cho nhiều nơi nhận**; nó không có nghĩa “mọi người từng quan tâm đều nhận đủ lịch sử”.

### Cùng payload vẫn là hai sự kiện riêng

```ts
const saveClicks$ = new Subject<void>();

let count = 0;
saveClicks$.subscribe(() => count++);

saveClicks$.next();
saveClicks$.next();

console.log(count); // 2
```

Việc bấm Lưu hai lần có thể quan trọng dù dữ liệu biểu mẫu không đổi. Subject phát **hai lần** vì `next()` được gọi hai lần. Trái lại, dùng một Signal boolean rồi liên tục `set(true)` không phải mô hình tốt để đại diện cho từng sự kiện riêng biệt: thay đổi Signal có ngữ nghĩa của trạng thái, không phải cam kết giữ mọi lần phát.

## 3. Subject là nguồn nóng (hot): so với Observable tạo riêng cho mỗi subscription

Với một Observable được tạo thủ công, logic nguồn thường chạy riêng mỗi khi subscribe. Ví dụ:

```ts
import { Observable, Subject } from 'rxjs';

let activations = 0;

const cold$ = new Observable<number>(subscriber => {
  activations++;
  subscriber.next(activations);
  subscriber.complete();
});

cold$.subscribe(value => console.log('Cold A:', value));
cold$.subscribe(value => console.log('Cold B:', value));

// Cold A: 1
// Cold B: 2
```

Mỗi lần subscribe kích hoạt lại logic tạo dữ liệu của `cold$`. Với Subject:

```ts
const hot$ = new Subject<number>();

hot$.subscribe(value => console.log('Hot A:', value));
hot$.subscribe(value => console.log('Hot B:', value));

hot$.next(7);

// Hot A: 7
// Hot B: 7
```

Cả hai subscriber của `hot$` nhận **cùng sự kiện phát ra ở hiện tại**, không kích hoạt lại nguồn phát nào. Việc không có subscriber không ngăn phía sở hữu Subject gọi `next`; thông báo sẽ không có người nhận.

| Câu hỏi | Observable `cold$` thông thường | `Subject` |
|---|---|---|
| Ai chủ động tạo giá trị? | Logic nguồn khi mỗi subscription bắt đầu | Chủ sở hữu gọi `next`, hoặc nguồn khác đẩy giá trị vào |
| Subscriber thứ hai có khởi động lại nguồn? | Thường có | Không |
| Cùng một lần phát có đến nhiều subscriber? | Không mặc định; mỗi subscription có nguồn riêng | Có, nếu đang đăng ký trên cùng Subject |
| Có phát lại sự kiện cho người đăng ký muộn? | Tùy nguồn cold được xây dựng | Không, với `Subject` thường |
| Có tự hủy công việc ngoài khi tất cả subscriber rời đi? | Tùy teardown của nguồn | Không; Subject không sở hữu teardown cho công việc ngoài một cách tự động |

Hai khái niệm **cold/hot** và **unicast/multicast** có liên hệ nhưng không nên biến thành định nghĩa tuyệt đối cho mọi Observable. Ví dụ nguồn `fromEvent` quan sát một DOM element dùng chung sự kiện, còn `share()` có thể làm một nguồn cold được chia sẻ khi đang có subscriber.

## 4. Giao diện quan sát và quyền phát phải được tách rõ

Nếu đưa nguyên Subject ra công khai:

```ts
class UnsafeEventService {
  readonly events$ = new Subject<string>();
}
```

Bất kỳ nơi nào có tham chiếu `events$` đều có thể `next`, `error` hoặc `complete`. Một consumer vô tình gọi `complete()` có thể kết thúc nguồn phát cho **tất cả** những người khác.

Mẫu an toàn hơn là giữ Subject **private**, chỉ công khai Observable đọc qua `asObservable()`, và cung cấp phương thức phát có tên thể hiện ý nghĩa:

```ts
import { Injectable } from '@angular/core';
import { Observable, Subject } from 'rxjs';

export type CatalogEvent =
  | { type: 'product-selected'; productId: string }
  | { type: 'filters-reset' };

@Injectable({ providedIn: 'root' })
export class CatalogEvents {
  private readonly subject = new Subject<CatalogEvent>();

  readonly events$: Observable<CatalogEvent> = this.subject.asObservable();

  selectProduct(productId: string): void {
    if (!productId.trim()) return;
    this.subject.next({ type: 'product-selected', productId });
  }

  resetFilters(): void {
    this.subject.next({ type: 'filters-reset' });
  }
}
```

Ở đây:

- Consumer chỉ có giao diện `Observable<CatalogEvent>`, nên không thể gọi `events$.next(...)` bằng TypeScript đúng kiểu.
- Service sở hữu quyền **phát** và có thể kiểm tra payload.
- Kiểu union phân biệt sự kiện cho phép xử lý `switch(event.type)` có ý nghĩa.
- `asObservable()` **chỉ che API phát**, không sao chép hay “đóng băng” payload. Với object, consumer vẫn cần tuân thủ quy ước không sửa dữ liệu chia sẻ.
- Cách đặt tên `CatalogEvents` nhấn mạnh sự kiện trong một ngữ cảnh cụ thể; tránh một EventBus toàn ứng dụng nhận mọi loại chuỗi không có cấu trúc.

Ví dụ dùng `providedIn: 'root'` để dễ minh họa hai component cùng lấy một instance. Trong dự án thật, nếu sự kiện chỉ có ý nghĩa ở một feature, nên cấp provider ở thành phần gốc của feature và cho các component con cùng inject từ phạm vi đó. **Nơi đặt provider quyết định phạm vi chia sẻ Subject**, không phải bản thân `Subject` tự tìm người nhận trong toàn ứng dụng.

## 5. Angular: một nơi phát, nhiều component lắng nghe

Tiếp tục ví dụ `CatalogEvents`. Một component công bố sự kiện:

```ts
import { Component, inject } from '@angular/core';
import { CatalogEvents } from './catalog-events';

@Component({
  selector: 'app-product-actions',
  standalone: true,
  template: `
    <button type="button" (click)="choose('P01')">
      Chọn sản phẩm P01
    </button>
    <button type="button" (click)="clearFilters()">
      Xóa bộ lọc
    </button>
  `
})
export class ProductActionsComponent {
  private readonly events = inject(CatalogEvents);

  choose(productId: string): void {
    this.events.selectProduct(productId);
  }

  clearFilters(): void {
    this.events.resetFilters();
  }
}
```

Một component khác quan sát cùng luồng để hiển thị hoạt động gần nhất:

```ts
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { CatalogEvents } from './catalog-events';

@Component({
  selector: 'app-catalog-activity',
  standalone: true,
  template: `<p>{{ lastAction() }}</p>`
})
export class CatalogActivityComponent {
  private readonly events = inject(CatalogEvents);
  private readonly destroyRef = inject(DestroyRef);

  readonly lastAction = signal('Chưa có sự kiện');

  constructor() {
    this.events.events$
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(event => {
        switch (event.type) {
          case 'product-selected':
            this.lastAction.set('Đã chọn ' + event.productId);
            break;
          case 'filters-reset':
            this.lastAction.set('Đã xóa bộ lọc');
            break;
        }
      });
  }
}
```

Một component thống kê có thể đăng ký **đồng thời**:

```ts
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { filter } from 'rxjs';
import { CatalogEvents } from './catalog-events';

@Component({
  selector: 'app-selection-counter',
  standalone: true,
  template: `<span>Số lần chọn: {{ selectedCount() }}</span>`
})
export class SelectionCounterComponent {
  private readonly events = inject(CatalogEvents);
  private readonly destroyRef = inject(DestroyRef);

  readonly selectedCount = signal(0);

  constructor() {
    this.events.events$
      .pipe(
        filter(event => event.type === 'product-selected'),
        takeUntilDestroyed(this.destroyRef)
      )
      .subscribe(() => {
        this.selectedCount.update(count => count + 1);
      });
  }
}
```

Khi `ProductActionsComponent` phát một sự kiện `product-selected`, **cả** `CatalogActivityComponent` và `SelectionCounterComponent` đang hiện diện đều nhận nó. Chúng tự lựa chọn cách xử lý phù hợp; nơi phát không phải gọi lần lượt hai component.

Trong cấu hình thật, ba component cần xuất hiện trong cùng cây component hoặc phạm vi dependency injection dùng chung instance `CatalogEvents`. Nếu cấp `providers: [CatalogEvents]` riêng trên từng component thì mỗi component nhận **một Subject khác nhau**, sẽ không giao tiếp được như ví dụ.

### Lưu ý về dữ liệu đầu tiên

Nếu `CatalogActivityComponent` chỉ được tạo sau khi sự kiện `product-selected` đã xảy ra, `lastAction` vẫn bằng `'Chưa có sự kiện'`. Không có lỗi phân phối nào ở đây: **Subject không phát lại** cho subscriber mới. Nếu UI cần biết sản phẩm **đang được chọn**, cần lưu giá trị hiện tại bằng Signal hoặc store; event stream chỉ mô tả **đã có lần chọn**.

## 6. Vòng đời subscription khác với vòng đời Subject

Một subscriber có thể rời đi trong khi Subject vẫn tiếp tục phát cho người khác.

```ts
import { Subject } from 'rxjs';

const updates$ = new Subject<number>();

const a = updates$.subscribe(value => console.log('A', value));
const b = updates$.subscribe(value => console.log('B', value));

updates$.next(1); // A 1, B 1

a.unsubscribe();
updates$.next(2); // Chỉ B 2

b.unsubscribe();
updates$.next(3); // Không có log; Subject vẫn chưa complete.
```

Cần phân biệt ba hành động:

| Hành động | Ai gọi? | Hệ quả |
|---|---|---|
| `subscription.unsubscribe()` | Một consumer | Chỉ subscription đó ngừng nhận; nguồn Subject vẫn có thể hoạt động |
| `subject.complete()` | Chủ sở hữu nguồn | Gửi `complete` cho các subscriber hiện có và kết thúc Subject vĩnh viễn |
| `subject.error(reason)` | Chủ sở hữu nguồn | Gửi lỗi và kết thúc Subject vĩnh viễn |

Trong Angular, với luồng long-lived, dùng `takeUntilDestroyed()` khi đăng ký trong injection context hoặc truyền `DestroyRef` rõ ràng. Điều này giúp một component bị destroy không giữ subscription và các tham chiếu không cần thiết. **Đừng gọi `complete()` lên một Subject dùng chung chỉ vì một consumer bị destroy.**

Nếu một service feature thực sự sở hữu Subject riêng trong đúng vòng đời của feature, service có thể quản lý hoàn tất khi nguồn thực sự kết thúc. Với Subject cấp ứng dụng, việc complete sớm sẽ ảnh hưởng toàn bộ người quan sát.

### Subject phát đồng bộ theo mặc định

```ts
import { Subject } from 'rxjs';

const bus$ = new Subject<number>();

bus$.subscribe(value => console.log('A', value));
bus$.subscribe(value => console.log('B', value));

console.log('Trước');
bus$.next(1);
console.log('Sau');

// Trước
// A 1
// B 1
// Sau
```

`next` thông thường gọi các observer ngay trong cùng luồng thực thi. Nếu một observer làm công việc nặng, nó có thể cản trở nơi phát và các observer khác. Nếu observer lại gọi `next` trên chính Subject trong lúc đang xử lý, còn có thể gây **phát lồng nhau**, thứ tự khó theo dõi hoặc vòng lặp vô hạn.

Cần giữ handler ngắn, tránh tạo vòng phản hồi vô hạn; dùng toán tử RxJS và thiết kế lịch xử lý phù hợp khi cần công việc bất đồng bộ. **Subject không phải hàng đợi có cơ chế backpressure hoặc xử lý bất đồng bộ tự động.**

## 7. `complete`, `error` và subscriber đến muộn

Một Subject thông thường không phát lại `next` cũ nhưng vẫn phản ánh việc **nguồn đã kết thúc** cho subscriber mới:

```ts
import { Subject } from 'rxjs';

const stateChanges$ = new Subject<string>();

stateChanges$.subscribe({
  next: value => console.log('A:', value),
  complete: () => console.log('A hoàn tất')
});

stateChanges$.next('loading');
stateChanges$.complete();

stateChanges$.subscribe({
  next: value => console.log('B:', value),
  complete: () => console.log('B hoàn tất')
});

stateChanges$.next('ready');

// A: loading
// A hoàn tất
// B hoàn tất
// Không ai nhận 'ready' sau complete().
```

`complete()` có nghĩa nguồn **không còn** gửi giá trị. Nơi đến muộn nhận thông báo complete ngay, không được phát lại giá trị `loading`.

Với `error`:

```ts
import { Subject } from 'rxjs';

const notifications$ = new Subject<string>();
const failed = new Error('Nguồn bị lỗi');

notifications$.subscribe({
  next: value => console.log('A:', value),
  error: error => console.log('A lỗi:', error.message)
});

notifications$.error(failed);

notifications$.subscribe({
  next: value => console.log('B:', value),
  error: error => console.log('B lỗi:', error.message)
});

// A lỗi: Nguồn bị lỗi
// B lỗi: Nguồn bị lỗi
```

Nếu một lần gọi HTTP thất bại, điều đó **không nhất thiết đồng nghĩa** cả event bus phải `error()` và chấm dứt vĩnh viễn. Trong nhiều ứng dụng, lỗi HTTP nên được chuyển thành một **sự kiện có kiểu** như `{ type: 'load-failed', message }` hoặc một trạng thái lỗi trong Signal/Store, để những lần thao tác sau tiếp tục được xử lý.

Một khi đã gọi `complete()` hoặc `error()` trên Subject, không có cơ chế `reset` bình thường để dùng lại chính nguồn đó. Nếu cần vòng đời mới, chủ sở hữu phải tạo một nguồn mới có ý nghĩa rõ ràng.

## 8. Subject không giống BehaviorSubject, ReplaySubject hay AsyncSubject

Các biến thể có chính sách lưu/phát lại khác nhau. Không nên thay `Subject` chỉ để “chữa việc subscriber mới không thấy gì” khi bản chất dữ liệu cần một trạng thái hiện tại.

| Loại | Giá trị lúc tạo | Người đăng ký mới nhận gì? | Trường hợp phù hợp |
|---|---|---|---|
| `Subject<T>` | Không cần | Chỉ những `next` **sau lúc đăng ký** | Sự kiện thoáng qua, thông báo theo thời gian |
| `BehaviorSubject<T>` | **Bắt buộc** giá trị ban đầu | Giá trị hiện tại ngay khi subscribe (trong khi chưa kết thúc) | Nguồn state cần đọc/phát giá trị hiện tại |
| `ReplaySubject<T>` | Không bắt buộc | Một số giá trị quá khứ theo bộ đệm `bufferSize`/`windowTime` | Khi subscriber muộn có chủ đích nhận lại lịch sử |
| `AsyncSubject<T>` | Không cần | **Giá trị cuối** khi nguồn complete thành công; nếu không có `next` thì không có giá trị | Một kết quả cuối cùng chỉ có ý nghĩa sau khi công việc kết thúc |

Ví dụ `BehaviorSubject`:

```ts
import { BehaviorSubject } from 'rxjs';

const selectedId$ = new BehaviorSubject<string | null>(null);

selectedId$.next('P01');

selectedId$.subscribe(value => {
  console.log('Đang chọn:', value);
});

// Đang chọn: P01
```

Consumer đăng ký muộn vẫn nhận `'P01'` vì `BehaviorSubject` lưu **giá trị gần nhất**. Trong Angular, nếu chỉ cần trạng thái local đồng bộ và giá trị suy ra, `signal`/`computed` thường trực tiếp hơn.

Ví dụ `ReplaySubject`:

```ts
import { ReplaySubject } from 'rxjs';

const history$ = new ReplaySubject<string>(2);
history$.next('E1');
history$.next('E2');
history$.next('E3');

history$.subscribe(value => console.log(value));

// E2
// E3
```

Việc phát lại event cũ **không phải lúc nào cũng an toàn**. Nếu mỗi `next` đại diện cho lệnh `createOrder` hoặc `chargePayment`, subscriber mới có thể vô tình xử lý lại hành động nếu được nối vào nguồn replay. Cần phân biệt **event quan sát**, **state có thể khôi phục**, và **command gây tác dụng phụ**.

`AsyncSubject` khác với Promise ở chỗ nó là một loại Subject có nhiều subscriber, chỉ phát giá trị cuối khi nguồn `complete`; còn Promise có cơ chế settlement riêng và không mặc nhiên có API `next`.

## 9. Multicasting một Observable bằng `share`: khi nào cần Subject, khi nào không?

Có một nhầm lẫn phổ biến: “Muốn nhiều subscriber dùng chung nguồn thì phải tạo Subject thủ công.” Trong RxJS, toán tử `share()` có thể chia sẻ **một subscription tới nguồn** cho những subscriber đang hoạt động, và quản lý việc nối/ngắt theo cơ chế tham chiếu.

Ví dụ một bộ đếm thời gian:

```ts
import { interval, share, tap } from 'rxjs';

const sharedTicks$ = interval(1000).pipe(
  tap(value => console.log('Nguồn tick:', value)),
  share()
);

const subA = sharedTicks$.subscribe(value => console.log('A:', value));
const subB = sharedTicks$.subscribe(value => console.log('B:', value));

// Khi cùng đang đăng ký, cả A và B nhận các tick giống nhau;
// tap ở phía trước share chỉ chạy một lần trên mỗi tick của nguồn.

subA.unsubscribe();
subB.unsubscribe();
```

Ở đây, `share()` quản lý việc chia sẻ nguồn giữa nhiều observer. Khi toàn bộ subscriber rời đi, theo cấu hình mặc định, nó hủy subscription tới nguồn; một đợt subscriber mới có thể kích hoạt lại nguồn từ đầu. **Đây không phải cơ chế giữ lịch sử hoặc cache lâu dài**.

So sánh:

| Mục tiêu | Ưu tiên cân nhắc |
|---|---|
| Chính ứng dụng cần chủ động phát mỗi sự kiện bằng phương thức | `Subject` với quyền `next` private trong service |
| Đã có một Observable nguồn, cần chia sẻ công việc cho nhiều subscriber | `source$.pipe(share())` |
| Nhiều subscriber cần dùng lại kết quả gần nhất | Cân nhắc `shareReplay(...)` hoặc tầng cache/state phù hợp |
| UI cần đọc trạng thái hiện tại | Signal, selector/Store hoặc mô hình state có lưu giá trị |
| Cần lịch sử sự kiện có bảo đảm lưu giữ/khôi phục | Cơ chế lưu trữ/log rõ ràng; không dựa vào Subject mặc định |

### Chú ý với `shareReplay`

`shareReplay({ bufferSize: 1, refCount: true })` có thể chia sẻ nguồn và phát lại giá trị gần nhất tùy vòng đời subscription, nhưng **không đồng nghĩa với cache đúng mọi nghiệp vụ**. Cần cân nhắc hủy upstream, invalidation, quyền truy cập, làm mới dữ liệu lỗi/cũ và vòng đời subscriber. Không nên thêm `shareReplay(1)` vào mọi HTTP Observable chỉ vì thấy gọi API lặp lại.

Ngược lại, nối thủ công `source$.subscribe(subject)` làm xuất hiện **một subscription cầu nối** mà chủ sở hữu phải quản lý vòng đời, hoàn tất và lỗi. Nếu chỉ muốn chia sẻ một Observable, `share` thường rõ và ít trách nhiệm hơn.

## 10. Subject có thể đi vào pipeline RxJS mà không thành state store

Một Subject có thể là **đầu vào mệnh lệnh** cho pipeline. Ví dụ tính năng tìm kiếm nhận các từ khóa từ một API imperative của component:

```ts
import { HttpClient } from '@angular/common/http';
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Subject, catchError, debounceTime, distinctUntilChanged,
  map, of, switchMap
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

@Component({
  selector: 'app-product-search',
  standalone: true,
  template: `
    <input #searchBox (input)="queryChanged(searchBox.value)" />
    <ul>
      @for (product of products(); track product.id) {
        <li>{{ product.name }}</li>
      }
    </ul>
  `
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly queries = new Subject<string>();

  readonly products = signal<readonly Product[]>([]);

  constructor() {
    this.queries.pipe(
      map(value => value.trim()),
      debounceTime(300),
      distinctUntilChanged(),
      switchMap(query =>
        query
          ? this.http.get<Product[]>('/api/products', {
              params: { q: query }
            }).pipe(catchError(() => of([] as Product[])))
          : of([] as Product[])
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(results => this.products.set(results));
  }

  queryChanged(query: string): void {
    this.queries.next(query);
  }
}
```

Giả định ứng dụng đã cấu hình `provideHttpClient()` và API trả đúng mảng `Product[]` minh họa.

Trình tự trách nhiệm:

1. DOM `input` tạo **sự kiện**; `queries.next(query)` phát sự kiện/giá trị đầu vào.
2. `map` chuẩn hóa; `debounceTime` trì hoãn khi gõ liên tục; `distinctUntilChanged` bỏ từ khóa liên tiếp giống nhau.
3. `switchMap` hủy subscription HTTP trước **khi một từ khóa mới đã qua các bước trên đến nó**. Kết quả của request cũ không tiếp tục ghi vào `products` sau thời điểm hủy.
4. `catchError` xử lý lỗi **bên trong** từng HTTP Observable, nên một lần HTTP lỗi không làm chết toàn bộ stream tìm kiếm.
5. `products` giữ **danh sách mới nhất** cho template, thay vì Subject cố đóng vai kho trạng thái.
6. `takeUntilDestroyed` hủy subscription của component khi bị destroy.

Trong khoảng thời gian `debounceTime` chờ, request cũ vẫn có thể phát. Nếu yêu cầu giao diện phải luôn khớp hoàn toàn với ký tự vừa nhập, cần điều chỉnh chính sách hủy hoặc ghép kết quả với truy vấn đã phát. `switchMap` đảm bảo thứ tự tại đầu vào của nó, không tự đảm bảo mọi trạng thái của UI khi còn một khoảng debounce.

**Không nên tạo Subject cho mọi nguồn có sẵn.** Nếu đã dùng `FormControl`, `control.valueChanges` vốn là Observable và có thể đi trực tiếp qua pipeline trên. Nếu đã có `HttpClient.get(...)` hoặc `fromEvent(...)`, ưu tiên dùng nguồn Observable đó. Subject có giá trị nhất khi bạn thực sự **sở hữu điểm phát sự kiện** và muốn nhiều người cùng quan sát một nguồn do ứng dụng điều khiển.

## 11. Một Subject không tự đảm bảo xử lý mọi sự kiện nghiệp vụ

Đối với sự kiện quan sát như “đã chọn tab”, bỏ một sự kiện khi màn hình nhận bị hủy có thể hợp lý. Nhưng với **lệnh tạo đơn hàng hoặc thanh toán**, mất subscriber hay hủy subscription có thể khiến luồng xử lý ứng dụng bỏ qua kết quả cần thiết, trong khi backend vẫn hoàn thành thao tác.

Các toán tử xử lý concurrency có ý nghĩa nghiệp vụ khác nhau:

| Toán tử | Khi nguồn phát thêm sự kiện lúc tác vụ cũ chưa xong | Tình huống gợi ý |
|---|---|---|
| `switchMap` | Chuyển sang tác vụ mới, hủy subscription cũ | Tìm kiếm muốn kết quả mới nhất |
| `concatMap` | Xếp hàng, xử lý lần lượt | Các lệnh bắt buộc theo thứ tự |
| `mergeMap` | Cho phép nhiều tác vụ hoạt động đồng thời | Công việc độc lập, chấp nhận kết quả xen kẽ |
| `exhaustMap` | Bỏ qua sự kiện mới khi tác vụ hiện tại đang chạy | Chặn lặp nút Gửi trong thời gian xử lý |

Không toán tử nào tự tạo **đảm bảo giao dịch** ở server. Với thanh toán/tạo đơn, còn cần xác định idempotency key, trạng thái giao dịch, chính sách retry và cách đối chiếu kết quả khi mất mạng.

### Phân biệt Subject event bus và NgRx

Trong ứng dụng có **NgRx**:

- `Action` mô tả thông điệp có kiểu (ví dụ `checkoutSubmitRequested`, `checkoutSubmitSucceeded`) đi qua cơ chế dispatch.
- `Reducer` xử lý chuyển đổi state đồng bộ, thuần.
- `Effect` quan sát action phù hợp và điều phối HTTP bằng RxJS.
- `Selector` hoặc `selectSignal` trả trạng thái hiện tại/suy ra cho UI.

Nếu sự kiện cần tác động tới trạng thái chia sẻ hoặc quy trình nghiệp vụ xuyên nhiều feature, dùng NgRx action/effect có thể minh bạch hơn một EventBus tùy ý. Subject vẫn phù hợp cho kênh thông báo ngắn hạn thuộc sở hữu rõ ràng. Tránh tạo **hai hệ thống sự kiện toàn ứng dụng** cùng phát một thông điệp mà không có quy tắc trách nhiệm.

## 12. Kiểm thử multicast và vòng đời

Vì Subject đồng bộ theo mặc định, có thể kiểm trực tiếp thông báo nào tới subscriber nào:

```ts
import { Subject } from 'rxjs';

describe('Subject multicast', () => {
  it('gửi cùng sự kiện đến người đang quan sát, không phát lại cho người đến sau', () => {
    const events$ = new Subject<string>();
    const receivedA: string[] = [];
    const receivedB: string[] = [];

    events$.next('E0');
    const subA = events$.subscribe(value => receivedA.push(value));

    events$.next('E1');
    const subB = events$.subscribe(value => receivedB.push(value));

    events$.next('E2');
    subA.unsubscribe();
    events$.next('E3');

    expect(receivedA).toEqual(['E1', 'E2']);
    expect(receivedB).toEqual(['E2', 'E3']);

    subB.unsubscribe();
  });

  it('chỉ hoàn tất một lần và không tiếp tục phát giá trị', () => {
    const subject = new Subject<number>();
    const values: number[] = [];
    let completed = 0;

    subject.subscribe({
      next: value => values.push(value),
      complete: () => completed++
    });

    subject.next(1);
    subject.complete();
    subject.next(2);

    expect(values).toEqual([1]);
    expect(completed).toBe(1);
  });
});
```

Kiểm thêm quyền sở hữu và vòng đời khi triển khai thật:

1. Hai component inject **cùng** service có nhận cùng thông báo không? Nếu cấp provider nhầm ở từng component, test cần phát hiện chúng là hai Subject khác nhau.
2. Component bị destroy có ngừng xử lý event không, còn component khác vẫn tiếp tục nhận không?
3. Subscriber được tạo sau `next` có không nhận lại event cũ như yêu cầu của Subject thường không?
4. Nếu một HTTP request lỗi, service có vô tình gọi `subject.error(...)` khiến event bus chết luôn không?
5. Với sự kiện nghiệp vụ quan trọng, việc gửi lặp, thất bại và đến muộn có được kiểm tra ở tầng nghiệp vụ/server không?

Không cần kiểm thử bản thân RxJS làm đúng `Subject.next`; mục tiêu ở dự án là kiểm **ràng buộc giữa các component, quy tắc vòng đời và ý nghĩa sự kiện**.

## 13. Bài tập thực hành và tự đối chiếu

### Bài A — Theo dõi ba người quan sát

Cho đoạn code:

```ts
import { Subject } from 'rxjs';

const bus$ = new Subject<number>();
const a: number[] = [];
const b: number[] = [];
const c: number[] = [];

const sa = bus$.subscribe(value => a.push(value));
bus$.next(10);

const sb = bus$.subscribe(value => b.push(value));
bus$.next(20);

sa.unsubscribe();
const sc = bus$.subscribe(value => c.push(value));
bus$.next(30);

sb.unsubscribe();
sc.unsubscribe();
```

Hãy dự đoán ba mảng `a`, `b`, `c`.

<details>
<summary>Đáp án bài A</summary>

`a = [10, 20]`, `b = [20, 30]`, `c = [30]`. Subscriber chỉ nhận các giá trị được phát sau lúc mình đăng ký và trước lúc unsubscribe.

</details>

### Bài B — Phát sự kiện hay giữ trạng thái?

Tính năng giỏ hàng yêu cầu:

- Mỗi lần người dùng bấm “Thêm sản phẩm” phải ghi nhận một lần click.
- Nhãn “Số lượng hiện tại” phải hiển thị đúng ngay khi một component mới xuất hiện.
- Khi component bị hủy, không để lại subscription sống.

Hãy chọn cách biểu diễn giữa `Subject`, `signal` và `takeUntilDestroyed`. Nếu hai click có cùng `productId`, điều gì xảy ra?

<details>
<summary>Gợi ý bài B</summary>

Dùng `Subject<{ productId: string }>` khi thực sự cần một nguồn event do feature sở hữu; gọi `next` mỗi click để giữ **hai lần xảy ra riêng biệt**. Domain/cart service áp dụng quy tắc cập nhật giỏ; dùng `signal`/`computed` hoặc selector cho **số lượng hiện tại** để component mới đọc được. Consumer có subscription dài hạn dùng `takeUntilDestroyed` theo vòng đời.

Không lấy `Subject` thường làm nguồn duy nhất cho số lượng hiện tại, vì component đến sau có thể đã bỏ lỡ những lần thêm trước đó.

</details>

### Bài C — Phát lại lịch sử có an toàn không?

Một service `new ReplaySubject<OrderCommand>(3)` phát ba yêu cầu thanh toán. Component xử lý được tạo sau và tự động gọi API mỗi khi nhận event. Hãy chỉ ra nguy cơ, rồi đề xuất hướng xử lý.

<details>
<summary>Gợi ý bài C</summary>

`ReplaySubject(3)` phát lại ba command cũ cho subscriber mới; nếu handler gửi thanh toán mỗi lần nhận, nó có thể vô tình tạo **nhiều yêu cầu thanh toán lặp**. Cần thiết kế một nơi sở hữu xử lý command có vòng đời rõ ràng, dựa vào idempotency và kiểm tra trạng thái giao dịch; không dùng replay event như một queue bền vững. UI hiển thị trạng thái thanh toán từ store/server state thay vì phát lại command để “khôi phục trạng thái”.

</details>

### Bài D — Sửa đường biên quyền phát

Đoạn service sau cho consumer quyền kết thúc event bus:

```ts
import { Subject } from 'rxjs';

class DialogEvents {
  readonly changed$ = new Subject<string>();
}
```

Hãy sửa để component chỉ có thể `subscribe`; bản thân service có phương thức `notifyOpened(id: string)`.

<details>
<summary>Gợi ý bài D</summary>

```ts
import { Subject } from 'rxjs';

class DialogEvents {
  private readonly changedSubject = new Subject<string>();
  readonly changed$ = this.changedSubject.asObservable();

  notifyOpened(id: string): void {
    this.changedSubject.next(id);
  }
}
```

Phương thức `notifyOpened` diễn đạt ý định, còn `changed$` chỉ là quyền quan sát. Nên đặt tên và kiểu payload đủ rõ khi có nhiều loại sự kiện.

</details>

## 14. Checklist trước khi đưa Subject vào ứng dụng

- [ ] Có thực sự cần **chủ động phát sự kiện**, hay nguồn Observable như `valueChanges`, `fromEvent`, `HttpClient` đã đủ?
- [ ] Sự kiện có ý nghĩa theo từng **lần xảy ra**, kể cả cùng payload, hay thực chất cần đọc **giá trị hiện tại**?
- [ ] Ai sở hữu `next`, `error`, `complete`? Subject đã được che sau `asObservable()` chưa?
- [ ] Provider Angular đặt ở đâu để những consumer cần chia sẻ nhận **đúng cùng một instance**?
- [ ] Có chấp nhận subscriber đến muộn **bỏ lỡ** event cũ hay phải có state/replay được thiết kế rõ?
- [ ] Subscription ở component đã có cơ chế dọn như `takeUntilDestroyed` chưa?
- [ ] Có tránh `complete` hoặc `error` nhầm lên event bus dùng chung vì một tác vụ HTTP lỗi không?
- [ ] Handler có thể phát lồng nhau hoặc tạo vòng lặp, làm UI bị chặn do xử lý đồng bộ không?
- [ ] Nếu nguồn đã là Observable và chỉ cần multicast, `share` có phù hợp hơn Subject thủ công không?
- [ ] Nếu sự kiện gây tác dụng phụ quan trọng, concurrency, retry và idempotency đã được quyết định rõ chưa?
- [ ] Có đang trùng vai trò giữa Subject event bus, Signal lưu trạng thái và NgRx Store/actions không?
- [ ] Đã kiểm thử hai subscriber, subscriber đến muộn, unsubscribe, destroy và thông điệp phát lặp chưa?

**Ghi nhớ:** `Subject` là điểm phát **một sự kiện tới nhiều subscriber đang quan sát**. Nó phát đồng bộ theo mặc định, không tự phát lại lịch sử và không tự giữ state hiện tại. Thiết kế Angular bền vững cần giới hạn quyền phát, định rõ phạm vi provider và vòng đời subscription; đưa giá trị hiện tại vào Signals/Store, còn công việc bất đồng bộ và các quy tắc hủy hay xếp hàng được điều phối tường minh bằng RxJS/NgRx.
